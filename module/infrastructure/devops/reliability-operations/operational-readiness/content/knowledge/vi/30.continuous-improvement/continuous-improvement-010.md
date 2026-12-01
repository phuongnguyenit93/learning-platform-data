# Quản lý sẵn sàng vận hành khi ngừng dịch vụ hoặc chuyển sang hệ thống khác

Ngừng một dịch vụ production hoặc chuyển chức năng của nó sang hệ thống thay thế là một thay đổi vòng đời có rủi ro cao. Service cũ có thể vẫn nhận traffic từ một consumer ít được biết đến, chạy scheduled job theo lịch thưa, giữ dữ liệu cần lưu theo hợp đồng hoặc quy định, sở hữu credential được hệ thống khác sử dụng, hoặc là một mắt xích trong quy trình phục hồi. Tắt compute hay xóa repository không chứng minh dịch vụ đã được ngừng an toàn.

Operational readiness cho service retirement và service transition xác minh rằng tổ chức hiểu đầy đủ phạm vi bị ảnh hưởng, đã chuyển trách nhiệm và dữ liệu cần thiết, bảo vệ người dùng trong giai đoạn chuyển tiếp, thu hồi quyền đúng lúc, duy trì khả năng kiểm tra và phục hồi theo yêu cầu, đồng thời có bằng chứng cho quyết định decommission. Nếu chức năng được chuyển sang hệ thống khác, cả hệ thống cũ và mới phải được quản lý trong giai đoạn coexistence, cutover và acceptance.

Trong module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, việc chuẩn bị ngừng dịch vụ hoặc chuyển sang hệ thống khác là một phần của readiness xuyên suốt vòng đời. Service owner, business owner, technical owner, data owner, security, operations và các bên liên quan cần thống nhất điều kiện dừng, mốc chuyển đổi, nghĩa vụ còn tồn tại, người nhận ownership và tiêu chí xác nhận cuối cùng. Mục tiêu là không để việc đóng một service tạo ra outage, mất dữ liệu, quyền truy cập mồ côi hoặc khoảng trống hỗ trợ ở những hệ thống còn hoạt động.

## 1. Phân biệt service retirement, decommission và service transition

Các thuật ngữ có thể khác nhau giữa tổ chức, nhưng nên xác định rõ trạng thái và kết quả mong đợi.

| Khái niệm | Ý nghĩa | Kết quả cần xác nhận |
|---|---|---|
| Service retirement | Quyết định kết thúc vòng đời service hoặc capability | Business owner chấp thuận ngừng cung cấp |
| Decommission | Tháo bỏ thành phần kỹ thuật, account, resource hoặc môi trường | Resource không còn hoạt động hoặc được tái sử dụng có kiểm soát |
| Service transition | Chuyển capability, dữ liệu hoặc trách nhiệm sang service khác | Service đích nhận và vận hành được scope đã chuyển |
| Migration | Di chuyển dữ liệu, workload, endpoint hoặc consumer | Dữ liệu/workload ở đích đúng và được đối soát |
| Cutover | Chuyển luồng hoạt động chính từ nguồn sang đích | Traffic/write path/ownership chuyển theo kế hoạch |
| Shutdown | Dừng process, worker, endpoint hoặc service | Không còn hoạt động ngoài phạm vi cho phép |
| Archive | Lưu giữ dữ liệu hoặc artifact theo retention requirement | Dữ liệu được bảo vệ và có thể truy xuất khi được phép |
| Data deletion | Xóa dữ liệu theo policy và nghĩa vụ áp dụng | Xóa đúng scope, có approval và bằng chứng |
| Contract termination | Kết thúc hợp đồng, subscription hoặc entitlement | Nghĩa vụ, billing, data handling và support được đóng |
| Handover | Chuyển quyền sở hữu hoặc trách nhiệm vận hành | Bên nhận chấp thuận scope, quyền, tài liệu và support |

Một service có thể được retire nhưng một số dữ liệu vẫn phải archive. Một ứng dụng có thể decommission nhưng domain, DNS record hoặc legal hold vẫn cần được quản lý. Một capability có thể chuyển sang nền tảng mới trong khi endpoint cũ còn được duy trì read-only trong thời gian đối soát.

Không dùng trạng thái “retired” như một nhãn duy nhất cho mọi phần việc. Theo dõi riêng service, component, data, account, contract và support lifecycle để biết phần nào đã kết thúc, phần nào còn nghĩa vụ.

## 2. Mục tiêu readiness khi ngừng hoặc chuyển service

Một kế hoạch retirement/transition đạt yêu cầu cần chứng minh:

- Business purpose, scope và quyết định ngừng/chuyển đã được phê duyệt.
- Consumer, dependency, integration và owner liên quan đã được nhận diện.
- Người dùng biết thay đổi, thời điểm, tác động và phương án hỗ trợ.
- Service thay thế đáp ứng capability, capacity, security và support requirement nếu có migration.
- Dữ liệu được phân loại, chuyển, archive hoặc xóa theo quyết định có thẩm quyền.
- Traffic, scheduled job, queue, webhook và integration được chuyển hoặc dừng đúng thứ tự.
- Monitoring, alert, incident routing và recovery coverage được duy trì trong giai đoạn chuyển tiếp.
- Credential, certificate, access, network path và vendor account được thu hồi đúng thời điểm.
- Contract, license, subscription và chi phí được xử lý.
- Bên nhận ownership có đủ quyền, kiến thức, công cụ và năng lực hỗ trợ.
- Rollback, contingency và data reconciliation được xác định theo từng boundary.
- Bằng chứng cho từng gate, sign-off và decommission được lưu trữ.

### Hai loại readiness cần phân biệt

**Readiness của hệ thống đích:** service mới đã có khả năng nhận traffic, dữ liệu, workload, support và incident responsibility.

**Readiness để ngừng hệ thống nguồn:** đã xác minh không còn consumer cần dùng, không còn nghĩa vụ chưa xử lý và các resource có thể được tắt/thu hồi an toàn.

Hai readiness này liên quan nhưng không đồng nghĩa. Service mới healthy không chứng minh mọi consumer đã rời service cũ; service cũ không còn traffic trong một giờ không chứng minh không có batch job chạy theo tháng.

## 3. Xác định lý do và phạm vi quyết định

Trước khi lập kế hoạch kỹ thuật, ghi rõ lý do ngừng hoặc chuyển:

- Capability được thay thế bởi sản phẩm/service mới.
- Hợp nhất nền tảng hoặc giảm số lượng hệ thống.
- Vendor kết thúc sản phẩm, API hoặc support.
- Service không còn business owner hoặc không còn người dùng.
- Rủi ro bảo mật, compliance hoặc chi phí không còn chấp nhận được.
- Kiến trúc thay đổi, workload được chuyển sang managed service.
- Hợp đồng/subscription kết thúc.
- Công nghệ không còn được hỗ trợ.
- Tổ chức thay đổi mô hình vận hành hoặc ownership.

### Scope statement

Một scope statement cần nêu:

- Service/component được retire hoặc transition.
- Capability và business process liên quan.
- Environment, region, tenant và customer scope.
- Endpoint, API, queue, job, database và integration.
- Dữ liệu cần chuyển, giữ, archive hoặc xóa.
- Resource/account/license/contract bị ảnh hưởng.
- Service thay thế và owner nhận.
- Phần nằm ngoài scope.
- Ngày hiệu lực và thời gian coexistence.
- Điều kiện kết thúc và authority sign-off.

Không sử dụng tên service chung chung nếu nhiều instance hoặc tenant có lifecycle khác nhau. Dùng asset/service ID và environment cụ thể để tránh tắt nhầm.

## 4. Thiết lập governance và quyền quyết định

Retirement có thể ảnh hưởng doanh thu, hợp đồng, dữ liệu, khách hàng, security và các service khác. Cần xác định ai được quyết định và ai xác nhận từng loại nghĩa vụ.

| Vai trò | Trách nhiệm |
|---|---|
| Executive/business sponsor | Phê duyệt mục tiêu, phạm vi và business impact |
| Business owner | Xác nhận capability không còn cần hoặc đã có thay thế |
| Service owner | Chịu trách nhiệm readiness tổng thể và quyết định vận hành trong phạm vi |
| Transition/retirement lead | Điều phối timeline, dependency, task và gate |
| Technical owner | Xác minh component, runtime, endpoint và decommission |
| Data owner | Quyết định data migration, retention, archive và deletion |
| Security/IAM | Review access, credential, data protection và revocation |
| Privacy/legal/compliance | Xác minh nghĩa vụ, legal hold, retention và contract |
| Operations/SRE | Monitoring, incident coverage, runbook và handover |
| Receiving service owner | Chấp nhận capability, data, dependency và support |
| Procurement/vendor manager | Contract, subscription, license và provider coordination |
| Finance | Xác nhận cost termination, asset disposal và billing |
| Support/customer success | Customer communication và ticket routing |
| Scribe/auditor | Ghi quyết định, evidence và sign-off |

### Decision rights

Cần xác định ai có quyền:
- Phê duyệt service retirement.
- Chấp thuận data deletion hoặc archive.
- Chấp thuận migration và cutover.
- Tắt endpoint hoặc write path.
- Revoke credential và vendor access.
- Terminate contract/license.
- Chấp nhận residual risk.
- Cho phép decommission resource cuối cùng.

Người điều phối không mặc nhiên có quyền chấp thuận mọi loại rủi ro. Nếu data owner, legal hoặc security authority chưa xác nhận nghĩa vụ thuộc phạm vi của họ, gate liên quan phải hold.

## 5. Lập inventory consumer và dependency trước khi tắt

Một nguyên nhân phổ biến gây sự cố sau retirement là consumer ít được biết đến vẫn gọi endpoint cũ. Inventory cần kết hợp service catalog, telemetry, code/config discovery và xác nhận từ owner.

### Consumer cần tìm

- Web/mobile application và frontend.
- Internal API client và service-to-service call.
- Batch, scheduled job và cron.
- Message producer/consumer, topic và queue.
- Webhook sender/receiver.
- ETL, analytics, BI và reporting.
- Data export/import và reconciliation.
- Identity provider, SSO, federation và provisioning.
- Vendor/partner integration.
- Support, finance, audit và compliance workflow.
- Disaster recovery, backup và monitoring agent.
- Legacy client, script, admin tool và manual operator process.

### Dependency cần tìm

- Database, cache, broker, object storage.
- DNS, certificate, load balancer, gateway và network route.
- KMS/HSM, secret manager và identity platform.
- Shared library, runtime, container image và base image.
- Monitoring, logging, tracing và paging integration.
- License server, subscription và vendor support.
- Backup catalog, restore tooling và archive repository.
- CI/CD, artifact registry, IaC state và deployment automation.

### Phương pháp discovery

1. Query service catalog/CMDB và dependency map.
2. Phân tích logs/traces/network flow trong một khoảng thời gian đủ đại diện.
3. Kiểm tra API gateway, DNS, firewall và identity audit.
4. Tìm references trong repository, config, IaC và deployment manifests.
5. Kiểm tra scheduled job, consumer group, webhook registry và integration portal.
6. Hỏi từng owner của consumer/dependency để xác nhận.
7. Đối chiếu với business process, support ticket và incident history.
8. Thực hiện controlled disable/monitoring window nếu phù hợp.
9. Ghi confidence và giới hạn của discovery.

Không coi “không thấy traffic” là bằng chứng duy nhất. Workload chạy hàng quý, annual reporting, emergency recovery hoặc manual process có thể không xuất hiện trong cửa sổ telemetry ngắn.

## 6. Phân loại dependency và mức độ ảnh hưởng

Mỗi consumer/dependency cần được phân loại theo hành vi khi service nguồn ngừng.

| Loại | Hành vi | Quyết định |
|---|---|---|
| Critical consumer | Không thể hoạt động nếu service nguồn ngừng | Phải migrate, replace hoặc có business decision dừng |
| Active but replaceable | Đang dùng nhưng có service đích | Lập migration/cutover và acceptance |
| Dormant/periodic | Chỉ gọi theo lịch thưa hoặc dịp đặc biệt | Xác minh owner, lịch và thời gian quan sát |
| Optional | Chức năng phụ có thể tắt | Thông báo và xác nhận impact |
| Unknown | Chưa xác định owner hoặc purpose | Điều tra; không tắt khi chưa đánh giá |
| Retained for recovery | Chỉ dùng trong backup/DR/audit | Chuyển recovery dependency hoặc giữ có kiểm soát |
| External/vendor | Consumer hoặc provider ngoài tổ chức | Xác nhận hợp đồng, contact và cutover |

### Dependency graph

Ghi chiều phụ thuộc và quan hệ nhiều-nhiều. Một service có thể phục vụ nhiều consumer; một consumer có thể dùng nhiều endpoint. Với mỗi edge, lưu:
- Source và target service/asset ID.
- Protocol/API/topic/database.
- Purpose và data classification.
- Frequency/volume hoặc schedule.
- Owner hai phía.
- Criticality và failure impact.
- Cutover action và target endpoint.
- Last observed/verified.
- Evidence và confidence.

Một dependency chưa rõ owner là blocker cần xử lý trước decommission.

## 7. Xác nhận service thay thế sẵn sàng

Nếu chức năng chuyển sang hệ thống khác, không chỉ xác nhận hệ thống đích đã được deploy. Cần chứng minh nó đáp ứng capability và vận hành trong phạm vi được chuyển.

### Capability equivalence

- Business workflow và feature parity.
- API contract, schema và protocol.
- Data model, identity mapping và authorization.
- Error handling, retry và idempotency.
- Performance, capacity và quota.
- Availability, SLI/SLO và support hours.
- Security/privacy và data residency.
- Audit, reporting và compliance.
- Backup/restore, RTO/RPO và incident response.
- Accessibility và user experience khi có liên quan.

Không yêu cầu service mới phải giống hoàn toàn service cũ nếu business đã chấp thuận thay đổi. Nhưng mọi capability bị bỏ hoặc thay đổi phải được ghi, có owner và được business chấp nhận.

### Operational acceptance của hệ thống đích

- Có service owner, on-call và backup.
- Monitoring/alert và dashboard hoạt động.
- Runbook và escalation được kiểm chứng.
- Capacity và dependency đã được thử.
- Vendor support và entitlement hợp lệ.
- Access/security review đạt.
- Backup/restore và recovery evidence đạt.
- Open risk và exception có quyết định.
- Support desk biết cách xử lý.

Receiving service owner cần ký nhận capability và trách nhiệm trước khi service nguồn bị tắt vĩnh viễn.

## 8. Lập chiến lược transition và coexistence

Chọn cách chuyển theo khả năng tương thích, data consistency và thời gian cho phép.

| Chiến lược | Mô tả | Rủi ro cần kiểm soát |
|---|---|---|
| Big-bang cutover | Chuyển tất cả consumer cùng thời điểm | Blast radius lớn, rollback window ngắn |
| Phased migration | Chuyển từng tenant, region hoặc consumer | Trạng thái hỗn hợp kéo dài |
| Parallel run | Hai hệ thống cùng xử lý và đối chiếu | Duplicate side effect, conflict |
| Read-only source | Giữ nguồn cũ để tra cứu trong khi đích nhận write | Consumer có thể tiếp tục dựa vào nguồn |
| Strangler migration | Chuyển dần capability/route sang đích | Cần routing và ownership rõ |
| Data-first migration | Chuyển và xác minh dữ liệu trước traffic | Replication lag và reconciliation |
| Consumer-by-consumer | Mỗi client/integration được chuyển và xác nhận riêng | Khó theo dõi khi inventory không đầy đủ |

### Coexistence plan

Nếu hai hệ thống cùng tồn tại, cần định nghĩa:
- Hệ thống nào là source of truth cho từng loại dữ liệu.
- Write path ở từng phase.
- Read path và fallback.
- Schema/API compatibility.
- Event ordering và duplicate handling.
- Identity/authorization mapping.
- Sync frequency và acceptable lag.
- Cách xử lý conflict.
- Thời gian tối đa giữ trạng thái hỗn hợp.
- Điều kiện ngừng hệ thống nguồn.

Không để hai hệ thống cùng nhận write cho cùng entity nếu chưa có conflict resolution và idempotency được thiết kế, kiểm thử.

## 9. Kế hoạch dữ liệu: migrate, archive, retain hoặc delete

Data disposition là một phần trọng yếu của retirement. Mỗi dataset cần quyết định riêng theo purpose, classification, retention, legal obligation và business requirement.

### Các lựa chọn

- **Migrate:** chuyển dữ liệu đang cần dùng sang service đích.
- **Archive:** lưu dữ liệu ít truy cập nhưng cần giữ.
- **Retain in place:** giữ dữ liệu trong hệ thống nguồn ở chế độ giới hạn trong thời gian cụ thể.
- **Export:** tạo bản xuất có cấu trúc để phục vụ analytics/audit hoặc hệ thống khác.
- **Delete:** xóa dữ liệu khi đã hết mục đích và được phép.
- **Anonymize/pseudonymize:** giảm khả năng nhận diện theo policy và mục đích được phép.
- **Legal hold:** bảo toàn dữ liệu liên quan nghĩa vụ pháp lý/điều tra.
- **Destroy cryptographic keys:** chỉ khi policy và nghĩa vụ cho phép, sau đánh giá ảnh hưởng.

### Data inventory

Với mỗi dataset:
- Dataset/table/bucket/topic ID.
- Owner và business purpose.
- Data classification và personal/sensitive data status.
- Source, target và consumer.
- Volume, format, schema và encoding.
- Retention period và trigger bắt đầu tính.
- Legal hold/contract/regulatory constraints.
- Encryption key và access policy.
- Backup/archive location.
- Migration/export/deletion method.
- Validation/reconciliation criteria.
- Approval và evidence.
- Planned/actual completion date.

Không dùng một quyết định chung “xóa database” cho toàn bộ dữ liệu nếu dataset có retention hoặc legal hold khác nhau.

## 10. Kiểm soát migration và data reconciliation

Migration phải chứng minh dữ liệu ở đích đúng, đầy đủ và có thể sử dụng.

### Trước migration

- Xác nhận source of truth và snapshot/checkpoint.
- Chốt schema mapping và transformation.
- Kiểm tra encoding, timezone, precision và null semantics.
- Xác định record bị loại, biến đổi hoặc không migrate.
- Xác định incremental change/CDC và write freeze.
- Kiểm tra encryption và access.
- Thử migration với volume đại diện.
- Định nghĩa RPO, downtime và recovery strategy.

### Sau migration

- So sánh row/object/event counts.
- Checksum hoặc hash theo batch khi phù hợp.
- Reconcile totals và business invariant.
- Kiểm tra foreign key/reference và orphan.
- Kiểm tra duplicate, missing và invalid record.
- Xác minh permission và audit.
- Chạy business workflow trên dữ liệu đã chuyển.
- Ghi exception, owner và resolution.
- Data owner ký xác nhận.

Không chỉ so sánh tổng số record. Ví dụ, số order bằng nhau nhưng amount hoặc status khác vẫn là lỗi integrity.

### Data rollback và source preservation

Trước khi chuyển write, có thể giữ source làm authoritative. Sau khi target nhận write, quay về source có thể mất dữ liệu. Kế hoạch cần xác định reverse sync, replay, compensation hoặc forward fix. Giữ backup/checkpoint và source theo thời gian được phê duyệt trước khi decommission.

## 11. Retention, legal hold và nghĩa vụ dữ liệu

Data owner cùng privacy/legal/compliance xác định:
- Thời hạn lưu theo mục đích, hợp đồng và quy định áp dụng.
- Thời điểm bắt đầu tính retention.
- Dataset phải giữ và dataset phải xóa.
- Legal hold hoặc investigation hold.
- Quyền truy cập archive.
- Khả năng truy xuất và thời gian đáp ứng yêu cầu.
- Encryption/key retention.
- Backup retention và deletion propagation.
- Data residency và subprocessor.
- Bằng chứng deletion/retention.

Không tự suy ra thời hạn pháp lý. Xác minh với policy và người có thẩm quyền. Legal hold có thể ngăn xóa một phần dữ liệu dù service đã ngừng.

### Archive readiness

Archive cần:
- Owner và purpose.
- Storage location/region.
- Encryption và key lifecycle.
- Access approval/audit.
- Format/schema documentation.
- Integrity check.
- Retrieval procedure và test.
- Retention expiry.
- Deletion process.
- Cost và support responsibility.

Một file export không có schema, catalog, key hoặc người quản lý có thể trở thành dữ liệu không thể sử dụng hoặc không thể xóa đúng hạn.

## 12. Xác định thứ tự shutdown và decommission

Tắt các thành phần sai thứ tự có thể làm mất dữ liệu, mất telemetry hoặc khóa đường phục hồi.

Một trình tự tổng quát:

1. Xác nhận business decision và retirement scope.
2. Xác nhận service đích và consumer đã chuyển.
3. Chốt dữ liệu, source of truth và checkpoint.
4. Dừng onboarding consumer mới vào service cũ.
5. Chuyển traffic, job, webhook và integration.
6. Chuyển write path hoặc đưa nguồn cũ sang read-only.
7. Xác minh không còn transaction/queue đang xử lý.
8. Tắt scheduled job/worker/producer theo thứ tự.
9. Drain request, queue và background work.
10. Đóng listener/endpoint và route sau khi xác nhận consumer.
11. Archive hoặc giữ data theo policy.
12. Thu hồi credential, certificate và access không còn cần.
13. Hủy resource compute/network/storage sau gate.
14. Đóng contract/license và vendor access theo thời điểm.
15. Cập nhật catalog, dependency map, monitoring và runbook.
16. Xác minh không còn traffic, cost hoặc resource ngoài dự kiến.
17. Sign-off decommission và theo dõi hậu kiểm.

Trình tự thực tế phụ thuộc kiến trúc. Ví dụ không xóa database trước khi hoàn tất export/restore validation; không tắt monitoring trước khi hết thời gian quan sát và audit; không thu hồi credential trước khi consumer cuối cùng đã chuyển.

## 13. Ngừng traffic, endpoint và scheduled workload

Service có thể không còn request web nhưng vẫn nhận workload qua các đường khác.

Kiểm tra:
- DNS record và TTL.
- API gateway/ingress/load balancer.
- Public/private endpoint.
- Webhook callback và retry queue.
- Cron, scheduler và batch.
- Message producer/consumer.
- Event subscription.
- Mobile/desktop/legacy client.
- Vendor callback và allowlist.
- Admin/maintenance endpoint.
- Synthetic monitor và DR process.

### Controlled shutdown

- Thông báo deprecation trước.
- Có thể trả response chỉ dẫn migration hoặc sunset header nếu phù hợp.
- Theo dõi usage theo client/tenant.
- Chuyển consumer từng nhóm.
- Tắt write hoặc route theo gate.
- Giữ telemetry để phát hiện caller còn sót.
- Trả lỗi có chủ đích hoặc route đến service thay thế theo policy.
- Chỉ remove DNS/firewall/resource sau khi xác minh.

Không để endpoint cũ âm thầm phục vụ một số consumer sau khi service được công bố retired; điều đó tạo trạng thái không được hỗ trợ và khó kiểm soát bảo mật.

## 14. Quản lý API, contract và deprecation

Nếu service cũ cung cấp API hoặc event contract:
- Lập danh sách version và consumer.
- Xác định deprecation/sunset date.
- Thông báo breaking change và migration guide.
- Theo dõi usage theo client ID/version.
- Có test contract ở service đích.
- Xác định compatibility window.
- Xử lý webhook retry và event replay.
- Cập nhật schema registry/documentation.
- Thu hồi client registration sau cutover.
- Xác nhận không còn traffic trước khi remove endpoint.

Với consumer bên ngoài, cần thông báo theo contract và support agreement. Không tự cắt endpoint khi chưa đáp ứng notice period hoặc obligation.

## 15. Security, identity và credential retirement

Khi service ngừng, các principal và credential liên quan có thể trở thành access path mồ côi.

### Inventory security asset

- Service account và workload identity.
- API key, OAuth client, secret và refresh token.
- SSH key, deploy key và certificate.
- KMS/HSM key, encryption key và signing key.
- IAM role, policy, group và federation trust.
- Firewall rule, security group và private endpoint.
- Vendor account, support user và remote access.
- CI/CD credential, runner và artifact permission.

### Thứ tự thu hồi

1. Xác định consumer cuối cùng và dependency.
2. Chuyển workload sang identity/credential của đích.
3. Xác minh request và audit bằng principal mới.
4. Disable hoặc revoke credential cũ theo kế hoạch.
5. Theo dõi authentication failure và caller còn sót.
6. Remove role/policy/network rule không còn dùng.
7. Rotate shared secret nếu có nguy cơ exposure.
8. Retain audit evidence theo policy.
9. Xác nhận không còn privileged access hoặc orphan identity.

Không revoke shared credential trước khi biết service khác có dùng hay không. Ngược lại, không giữ credential cũ vô thời hạn chỉ vì chưa có inventory đầy đủ.

### Key và dữ liệu mã hóa

Nếu archive cần decrypt trong tương lai, key phải được giữ theo key management policy và retention. Hủy key có thể làm dữ liệu không thể truy xuất; giữ key không kiểm soát lại tạo rủi ro. Data owner, security và legal cần thống nhất trước key destruction.

## 16. Vendor, contract, license và subscription exit

Retirement có thể tạo nghĩa vụ thanh toán, notice period, data export, deletion certificate hoặc support transition.

Xác minh:
- Contract owner và termination clause.
- Notice period và renewal date.
- Data export format và deadline.
- Subprocessor và data deletion confirmation.
- Support entitlement và case retention.
- License seat/node/usage reconciliation.
- Auto-renewal và billing.
- Vendor account, API credential và remote access.
- Equipment return/disposal.
- Exit assistance và transition service.
- Outstanding invoice, credit và liability.

Không hủy subscription trước khi export, archive hoặc migration hoàn tất. Không giả định vendor đã xóa dữ liệu chỉ vì account bị đóng; cần xác nhận theo hợp đồng và yêu cầu pháp lý.

### Vendor exit evidence

- Termination notice và acknowledgment.
- Data export manifest/checksum.
- Deletion/retention confirmation.
- Access revocation record.
- Final invoice/entitlement status.
- Support handover/case closure.
- Residual obligation và owner.

## 17. Monitoring và incident coverage trong transition

Trong giai đoạn coexistence, cần giám sát cả service cũ lẫn mới. Không tắt alert nguồn chỉ vì traffic đã giảm.

Theo dõi:
- Traffic theo endpoint, client, tenant và version.
- Request còn gọi endpoint cũ.
- Queue, retry, webhook và scheduled job.
- Migration lag và reconciliation mismatch.
- Error rate, latency và business success ở đích.
- Authentication attempt bằng credential cũ.
- DNS lookup và TLS handshake.
- Resource, cost và orphan asset.
- Support ticket và user impact.
- Archive access và restore/retrieval.

### Alert trong giai đoạn retirement

- Consumer còn gọi service cũ sau cutoff.
- Data sync lag hoặc mismatch.
- Old credential còn usage.
- Legacy job tiếp tục chạy.
- New service SLI/SLO suy giảm.
- Vendor support hoặc export thất bại.
- Archive access hoặc retention violation.
- Resource bị xóa trước gate.

Incident routing phải chỉ rõ ai xử lý service cũ trong transition và ai xử lý hệ thống đích. Nếu hai team cùng cho rằng bên kia chịu trách nhiệm, incident có thể bị bỏ sót.

## 18. Runbook cho shutdown và decommission

Runbook cần mô tả từng thao tác với precondition, expected result và stop condition.

### Pre-check

- Service ID, environment, region và scope chính xác.
- Retirement approval và change record.
- Consumer/dependency inventory đã xác nhận.
- Receiving service acceptance nếu có.
- Data disposition và legal hold đã duyệt.
- Backup/archive và recovery evidence đạt.
- On-call, business và vendor contact sẵn sàng.
- Credential/access inventory đã lập.
- Monitoring và telemetry còn hoạt động.
- Rollback/contingency và authority được xác nhận.

### Shutdown

- Dừng nhận consumer mới.
- Chuyển traffic và workload theo phase.
- Drain in-flight request/job.
- Dừng scheduler/worker theo thứ tự.
- Kiểm tra queue và transaction.
- Đưa source read-only hoặc disable write theo gate.
- Theo dõi caller còn sót.
- Giữ telemetry trong observation window.

### Decommission

- Export/archive/delete theo disposition.
- Revoke credential/role/network access.
- Xóa resource theo inventory và approval.
- Đóng license/contract/vendor account đúng thời điểm.
- Cập nhật DNS, catalog, CMDB, architecture và runbook.
- Kiểm tra backup/DR reference.
- Đối chiếu cost và resource inventory.
- Lưu evidence và sign-off.

### Stop condition

Dừng nếu:
- Có consumer critical chưa chuyển.
- Không xác định được owner hoặc data purpose.
- Data reconciliation không đạt.
- Legal hold/retention chưa được xác nhận.
- Service đích chưa đạt readiness.
- Credential được phát hiện dùng chung chưa phân tích.
- Monitoring/incident coverage bị mất.
- Không có quyền hoặc approval hợp lệ.
- Rollback/recovery không còn khả thi mà chưa có contingency.

## 19. Rollback, contingency và rollback boundary

Trong service transition, rollback có thể là route traffic về service cũ, restore data, reverse sync hoặc giữ trạng thái coexistence. Nhưng sau khi nguồn bị decommission, rollback có thể không còn khả thi.

Ghi rõ theo từng phase:
- Service nào là source of truth.
- Write path và read path.
- Data checkpoint và replication position.
- Consumer đã chuyển.
- External side effect đã phát sinh.
- Credential/endpoint nào đã revoke.
- Resource nào đã xóa.
- Thời gian và điều kiện phục hồi.
- Người có quyền quyết định.

### Rollback trước và sau decommission

**Trước decommission:** có thể route về nguồn cũ nếu schema, data và credential còn tương thích.

**Sau khi nguồn read-only:** cần xác định reverse sync hoặc replay nếu đích đã nhận write.

**Sau khi resource/credential bị xóa:** có thể cần restore/reprovision và cấp lại identity; thời gian có thể vượt maintenance window.

**Sau khi contract/vendor access kết thúc:** có thể không lấy lại được data hoặc support trong thời gian cần thiết.

Không đánh dấu rollback available nếu chỉ còn backup nhưng chưa có cách restore, key, license và dependency để chạy lại.

### Contingency nếu migration thất bại

- Hold decommission.
- Giữ nguồn ở trạng thái an toàn và được giám sát.
- Khoanh vùng consumer chưa chuyển.
- Reconcile dữ liệu và xử lý unknown transaction.
- Sửa đích hoặc reschedule.
- Thông báo stakeholder.
- Cập nhật risk và timeline.
- Chỉ tiếp tục khi gate được xác minh lại.

## 20. Handover và ownership sau transition

Sau transition, phải rõ ai sở hữu:
- Service đích và capability mới.
- Data archive và retrieval request.
- Contract/retention obligation còn lại.
- Legacy endpoint trong sunset window.
- Residual risk và known issue.
- Audit/log retention.
- Vendor exit case.
- Resource chưa thể decommission.
- Cost và license reconciliation.

### Acceptance của bên nhận

Receiving owner xác nhận:
- Capability và scope đã nhận.
- Architecture/dependency và data mapping.
- SLI/SLO, monitoring và alert.
- Runbook, incident, on-call và escalation.
- Access và quyền cần thiết.
- Capacity, backup/restore và recovery.
- Vendor support và contract.
- Open risk/action và deadline.
- Hypercare/transition support.
- Điều kiện kết thúc coexistence.

Không coi một email “đã nhận bàn giao” là đủ nếu bên nhận chưa có quyền, dashboard hoặc runbook để thực hiện trách nhiệm.

## 21. Quản lý service cũ trong read-only hoặc archive mode

Có thể cần giữ service cũ tạm thời để tra cứu, audit hoặc phục hồi.

### Read-only mode

- Chặn write và side effect.
- Giới hạn principal được đọc.
- Tắt scheduler/consumer không cần.
- Giữ log/audit.
- Theo dõi access và query.
- Định nghĩa sunset date.
- Có owner và support model.
- Xác định cách chuyển yêu cầu tra cứu.

### Archive mode

- Dữ liệu được export theo format đã tài liệu hóa.
- Có index/catalog và schema.
- Encryption/key được quản lý.
- Access theo approval.
- Retrieval/restore được thử.
- Retention/deletion date rõ.
- Storage integrity và availability được theo dõi.
- Có cost owner và service contact.

Read-only không đồng nghĩa không có rủi ro. Endpoint cũ vẫn có thể chứa dữ liệu nhạy cảm, credential hoặc vulnerability. Cần patch/security posture và access review trong suốt thời gian giữ.

## 22. Quản lý backup, recovery và DR sau retirement

Backup của service cũ có thể còn trong retention window sau khi runtime đã tắt. Cần biết cách xử lý bản backup và khả năng khôi phục.

Xác định:
- Backup nào cần giữ theo policy.
- Backup nào chứa data thuộc legal hold.
- Encryption key nào cần giữ.
- Restore tool/runtime dependency còn được hỗ trợ không.
- Có cần giữ license hoặc image để đọc backup không.
- Archive retrieval test và owner.
- RTO/RPO cho việc truy xuất dữ liệu cũ.
- Ngày hết retention và deletion workflow.
- Cách xử lý request audit/legal sau decommission.

Không xóa backup ngay khi service tắt nếu retention chưa hết. Cũng không giữ backup vô thời hạn mà không có owner, key lifecycle và kế hoạch xóa.

## 23. Quản lý resource, cost và asset disposal

Decommission cần xác nhận cả tài nguyên cloud/on-premise và chi phí liên quan.

Kiểm tra:
- Compute, VM, container, cluster và autoscaling group.
- Database, storage, snapshot và backup.
- IP, DNS, load balancer, firewall và certificate.
- Queue, topic, cache và object bucket.
- Monitoring/logging/trace subscription.
- CI/CD runner, repository, artifact và deployment key.
- License, SaaS seat, support plan và reserved capacity.
- Hardware, HSM, network device và physical media.
- Cost allocation tag, budget, billing và chargeback.

### Disposal

Với hardware/media:
- Data sanitization theo policy.
- Chain of custody.
- Approved disposal/reuse.
- Asset inventory update.
- Certificate of destruction nếu yêu cầu.

Với cloud resource:
- Xác nhận resource ID và dependency.
- Snapshot/export theo retention.
- Remove routing/access.
- Delete resource sau approval.
- Verify không còn billable resource ngoài dự kiến.
- Cập nhật IaC/state và inventory để tránh tự tạo lại.

Không xóa resource chỉ dựa vào tên hoặc tag. Xác minh ID, account, region và owner để tránh ảnh hưởng service khác.

## 24. Truyền thông deprecation và service retirement

Thông báo phải đủ sớm và đúng audience.

### Audience

- Internal consumer owner.
- Business unit và end user.
- Customer success/service desk.
- Vendor/partner.
- Data/privacy/legal/compliance.
- Security/IAM.
- Operations/on-call.
- Finance/procurement.
- Executive stakeholder.

### Nội dung

- Service/capability bị retire hoặc chuyển.
- Lý do và scope.
- Timeline: announcement, deprecation, read-only, cutoff, deletion.
- Service đích và migration guide.
- Thay đổi API/endpoint/credential.
- Hành động cần từ consumer.
- Data export/retention/deletion information.
- Downtime/degraded period.
- Support contact và escalation.
- Ngày cập nhật tiếp theo.

Với API, dùng deprecation/sunset communication theo contract và version policy. Theo dõi acknowledgment hoặc migration progress của consumer quan trọng. Không công bố thông tin security-sensitive hoặc chi tiết nội bộ không cần thiết.

## 25. Theo dõi consumer còn sót và xác minh không còn usage

Trước khi tắt vĩnh viễn, cần một observation window phù hợp với tần suất sử dụng.

Phương pháp:
- Metric theo client ID/endpoint/version.
- Gateway/access log.
- DNS query và network flow.
- IAM audit và credential usage.
- Queue/topic subscription.
- Scheduler/job execution.
- Vendor callback/webhook.
- Support/business process confirmation.
- Synthetic probe có kiểm soát.
- Controlled disable hoặc response deprecation.

### Xác định observation window

Dựa trên:
- Job chạy ngày/tuần/tháng/quý/năm.
- Business seasonality.
- Billing/settlement cycle.
- DR/failover exercise frequency.
- Audit/reporting cycle.
- Partner schedule.
- Retention/export process.

Không chọn cửa sổ 24 giờ nếu service có job hàng tháng. Nếu không thể quan sát hết chu kỳ, cần owner attestation, code/config discovery và risk acceptance phù hợp.

### Consumer shutdown verification

- Không còn successful request trong window.
- Không có job/consumer còn đăng ký.
- Không có caller từ vendor/partner chưa xử lý.
- Business owner xác nhận quy trình đã chuyển hoặc ngừng.
- Alert cho legacy usage đã được kiểm tra.
- Có kế hoạch xử lý nếu caller xuất hiện sau cutoff.

## 26. Kế hoạch timeline và decision gates

Một timeline có thể chia thành:

| Phase | Hoạt động | Gate |
|---|---|---|
| P0 – Decision | Business case, scope, owner và authority | Retirement/transition approved |
| P1 – Discovery | Consumer, dependency, data, contract và asset inventory | Inventory reviewed |
| P2 – Target readiness | Service đích, support, security, data và capacity | Receiving service accepted |
| P3 – Preparation | Migration rehearsal, communication, access và runbook | Pre-cutover checks passed |
| P4 – Transition | Data/capability/traffic migration theo phase | Cutover validation passed |
| P5 – Coexistence | Theo dõi legacy usage, reconciliation và support | No critical consumer remaining |
| P6 – Shutdown | Stop write/job/endpoint và archive data | Shutdown verification passed |
| P7 – Decommission | Revoke access, delete resource, terminate contract | Decommission approval |
| P8 – Closure | Final evidence, ownership và residual obligation | Retirement sign-off |

Mỗi task có ID, owner, backup, start/end, predecessor, precondition, expected result, evidence và status. Dùng một timeline và timezone chung.

### Decision gate phải có authority

Gate cần:
- Evidence provider.
- Reviewer.
- Người quyết định.
- Pass/fail criteria.
- Hold/abort condition.
- Decision timestamp.
- Open risk và action.
- Communication requirement.

Không cho phép bước decommission irreversible chạy chỉ vì các task trước đã được đánh dấu Done.

## 27. RTO/RPO và continuity trong giai đoạn transition

Trong coexistence hoặc migration, service cũ và mới có thể cùng là một phần của business continuity plan. Cần xác định service nào chịu trách nhiệm nếu transition bị dừng.

Ghi:
- RTO/RPO hiện tại và của service đích.
- Downtime được phép.
- Data lag và write freeze.
- Recovery order.
- Dependency cần để chạy lại service cũ.
- Backup/checkpoint và restore path.
- Vendor support window.
- Rollback time và validation time.
- Người có quyền kích hoạt continuity plan.

Nếu service cũ là fallback trong thời gian transition, phải giữ license, capacity, credential, monitoring và operator coverage. Không decommission những dependency cần thiết cho fallback trước khi receiving service được chấp nhận.

## 28. Xử lý incident trong giai đoạn retirement

Retirement không làm giảm nghĩa vụ phản ứng incident khi service còn traffic, data hoặc endpoint hoạt động.

Cần định nghĩa:
- Incident severity và routing trong transition.
- Owner của legacy service và receiving service.
- Người điều phối khi lỗi nằm giữa hai hệ thống.
- Data integrity/unknown transaction handling.
- Security incident và credential compromise path.
- Vendor escalation.
- Customer/business communication.
- Incident record liên kết cutover/retirement plan.
- Recovery và stop authority.

Nếu service cũ đã read-only nhưng vẫn được dùng cho audit, incident liên quan archive access hoặc data corruption vẫn cần owner. Không đóng paging trước khi hết support obligation và transition acceptance.

## 29. Bằng chứng và sign-off decommission

Decommission là quyết định có thể khó đảo ngược; evidence cần chứng minh từng điều kiện đã đạt.

### Evidence package

- Retirement/transition approval và scope.
- Consumer/dependency inventory và owner confirmation.
- Receiving service readiness/acceptance.
- Migration plan, run result và reconciliation.
- Data disposition matrix và legal/privacy approval.
- Archive retrieval/integrity test.
- Consumer usage observation report.
- Endpoint/DNS/job/queue shutdown verification.
- Credential/access/network revocation evidence.
- Vendor/contract/license closure.
- Resource deletion/disposal record.
- Monitoring/incident coverage trong transition.
- Runbook, service catalog và architecture update.
- Residual risk, exception và obligation owner.
- Final decision log và sign-off.

### Sign-off theo lĩnh vực

| Sign-off | Xác nhận |
|---|---|
| Business owner | Capability đã ngừng hoặc được thay thế theo quyết định |
| Service owner | Scope và trách nhiệm vận hành đã được xử lý |
| Receiving owner | Capability/dữ liệu/ownership đã được chấp nhận |
| Data owner | Migration, archive, retention và deletion đạt |
| Security/IAM | Credential, access và network control được xử lý |
| Legal/privacy/compliance | Nghĩa vụ và legal hold được xác nhận |
| Operations/SRE | Monitoring, incident và runbook coverage hợp lệ |
| Vendor/procurement | Contract, entitlement và support exit hoàn tất |
| Finance/asset owner | Cost/resource/asset disposition hoàn tất |
| Retirement authority | Cho phép decommission cuối cùng |

Một chữ ký chung không thay thế xác nhận chuyên môn khi có nghĩa vụ riêng. Nếu một nhóm chưa thể sign-off, ghi rõ blocker và quyết định hold/risk authority.

## 30. Quản lý residual risk và nghĩa vụ còn lại

Sau decommission, có thể vẫn còn:
- Archive cần truy xuất.
- Backup trong retention period.
- Contract/legal obligation.
- DNS/domain cần giữ.
- Credential shared chưa thể revoke ngay.
- Legacy consumer chưa migrate.
- Vendor support case mở.
- Audit log và evidence retention.
- Resource không thể xóa vì dependency.
- Security patch hoặc vulnerability trong read-only system.

Mỗi nghĩa vụ cần:
- ID và mô tả.
- Owner và backup.
- Reason và scope.
- Control/guardrail.
- Due date/expiry/review date.
- Approval/risk acceptance.
- Monitoring/alert.
- Exit criteria.

Không để các asset “tạm giữ” vô thời hạn. Nếu cần giữ read-only environment, quản lý nó như một service có owner, security posture, support model và cost.

## 31. Runbook xử lý consumer xuất hiện sau cutoff

Một consumer có thể xuất hiện sau khi service cũ được tuyên bố ngừng.

Quy trình:
1. Xác định caller, principal, source IP/client ID và endpoint.
2. Kiểm tra business purpose và owner.
3. Không mở lại service rộng rãi ngay.
4. Đánh giá data/security impact và request semantics.
5. Xác định consumer đã có service đích hay chưa.
6. Nếu hợp lệ, hướng dẫn migration hoặc dùng route tạm có kiểm soát.
7. Nếu không hợp lệ, chặn theo policy và thông báo owner/security.
8. Ghi finding, exception nếu có và thời hạn.
9. Cập nhật consumer inventory và communication.
10. Đánh giá có cần mở lại retirement gate hay không.

Không bật lại credential hoặc resource đã thu hồi nếu chưa có approval và đánh giá security. Legacy usage có thể là lỗi cấu hình hoặc hành vi bất thường cần điều tra.

## 32. Mẫu retirement readiness record

Một record có thể quản lý bằng YAML hoặc hệ thống ticket tương đương.

~~~yaml
retirement:
  id: RET-ORDER-001
  service: legacy-order-api
  decision:
    status: approved
    authority: business-technology-board
    approved_at: "2026-11-20T10:00:00+07:00"
  scope:
    environments:
      - production
    regions:
      - ap-southeast-1
    capability: "Legacy order query API"
  target:
    service: order-platform-v2
    owner: order-platform-owner
    acceptance_reference: "ORR-ORDER-V2"
  timeline:
    deprecation_at: "2026-12-01"
    read_only_at: "2026-12-15"
    cutoff_at: "2026-12-22"
    decommission_after: "2027-01-15"
  dependencies:
    - id: billing-export
      owner: finance-platform-owner
      status: migrated
      evidence: "evidence://migration/billing-export"
    - id: monthly-reconciliation
      owner: finance-operations
      status: pending-validation
  data:
    disposition: archive
    owner: order-data-owner
    retention_reference: "DATA-RETENTION-POLICY"
    legal_hold: false
    archive_test: pending
  security:
    credential_revocation: pending
    access_review: complete
  operations:
    legacy_usage_window_days: 45
    incident_owner_until_cutoff: legacy-service-owner
    runbook: "runbook://legacy-order-retirement"
  gates:
    receiving_service_accepted: true
    data_reconciled: false
    no_consumer_remaining: false
    final_decommission_approved: false
  residual_risks:
    - id: RISK-RET-003
      owner: finance-operations
      review_date: "2027-01-10"
  status: transition-in-progress
~~~

Ví dụ minh họa; ngày, region, retention reference và trạng thái phải dựa trên quyết định thực tế. Không ghi secret hoặc dữ liệu cá nhân vào record.

## 33. Ví dụ: chuyển hệ thống quản lý đơn hàng cũ sang nền tảng mới

Một tổ chức thay legacy order API và database bằng Order Platform v2. Nhiều consumer gồm storefront, finance reconciliation, warehouse integration và report batch đang sử dụng service cũ.

### Discovery

- API gateway cho thấy storefront gọi thường xuyên.
- Finance batch chỉ chạy vào ngày đầu tháng.
- Warehouse consumer dùng webhook retry.
- Một dashboard cũ query database trực tiếp.
- DR runbook vẫn tham chiếu database cũ.

### Kế hoạch

1. Gắn owner cho từng consumer và xác nhận business purpose.
2. Receiving owner xác nhận API, data model, SLI/SLO, support và recovery.
3. Migrate storefront theo canary.
4. Chuyển warehouse webhook và kiểm tra duplicate/idempotency.
5. Chạy finance reconciliation qua một chu kỳ đầy đủ.
6. Chuyển dashboard sang data mart mới.
7. Cập nhật DR runbook và archive access.
8. Đưa database cũ sang read-only.
9. Theo dõi traffic, query, scheduled job và credential usage.
10. Data owner xác nhận archive và retention.
11. Thu hồi credential, endpoint và resource theo từng gate.
12. Final sign-off sau khi không còn consumer và obligations đã có owner.

### Điều kiện chưa được decommission

Nếu finance batch chưa chạy qua chu kỳ hoặc DR runbook chưa được cập nhật, không đủ bằng chứng để xóa database cũ. Có thể giữ read-only trong thời gian có giới hạn, với owner, access control, monitoring và expiry date.

## 34. Ví dụ: retire một SaaS integration

Một dịch vụ nội bộ ngừng sử dụng SaaS ticketing cũ và chuyển sang nền tảng mới. SaaS cũ giữ ticket history, attachment, API token, webhook và support contract.

Cần:
- Export ticket và attachment theo schema/metadata.
- Kiểm tra checksum, count và khả năng search.
- Xác định record cần giữ theo retention/legal hold.
- Chuyển user/group/role và audit history.
- Migrate webhook, notification và integration.
- Xác minh support desk dùng nền tảng mới.
- Thu hồi API token và webhook secret cũ sau khi consumer chuyển.
- Đóng user/vendor access.
- Yêu cầu vendor xác nhận data deletion/retention theo contract.
- Hủy subscription sau khi export và approval.
- Lưu evidence và owner cho archive.

Không đóng tenant trước khi data export được kiểm chứng và contract owner xác nhận nghĩa vụ.

## 35. Những sai lầm thường gặp

- **Chỉ tắt compute:** DNS, job, queue, credential hoặc consumer vẫn hoạt động.
- **Không discovery consumer thưa:** job tháng/quý hoặc DR process bị bỏ sót.
- **Coi hệ thống mới healthy là đủ:** capability, data và support chưa được nhận.
- **Xóa source ngay sau cutover:** mất đường rollback hoặc reconciliation.
- **Không phân loại data disposition:** retention/legal hold bị vi phạm.
- **Thu hồi shared credential quá sớm:** service khác bị gián đoạn.
- **Giữ credential cũ vô thời hạn:** tạo access path mồ côi.
- **Tắt monitoring cùng lúc với service:** không phát hiện caller hoặc lỗi archive.
- **Đóng contract trước data export:** mất khả năng truy xuất dữ liệu.
- **Không cập nhật DR runbook:** recovery vẫn phụ thuộc service đã retire.
- **Không có owner cho archive:** dữ liệu còn nhưng không ai quản lý.
- **Dựa vào cửa sổ không có traffic ngắn:** bỏ sót consumer theo lịch.
- **Không xử lý webhook/retry:** event tiếp tục đến endpoint cũ.
- **Không xác định rollback boundary:** route về source sau khi target nhận write gây split-brain.
- **Không sign-off theo lĩnh vực:** data, security hoặc legal obligation bị bỏ sót.
- **Coi resource deletion là hoàn tất:** billing, DNS, backup và license vẫn tồn tại.
- **Không quản lý residual obligation:** tài sản tạm giữ tồn tại vô thời hạn.

## 36. Bằng chứng cần có trong Operational Readiness Review

ORR cần xác nhận service nguồn có thể được ngừng hoặc chuyển mà không tạo khoảng trống vận hành, dữ liệu, bảo mật hoặc hỗ trợ.

| Nhóm bằng chứng | Nội dung | Câu hỏi review |
|---|---|---|
| Retirement decision | Business rationale, authority, scope và date | Quyết định ngừng/chuyển có đúng thẩm quyền không? |
| Consumer inventory | Client, job, webhook, vendor, report và owner | Có biết ai còn dùng service không? |
| Dependency map | Upstream/downstream, data flow, failure domain | Có dependency nào bị bỏ sót không? |
| Receiving service readiness | Capability, SLI/SLO, capacity, support và recovery | Hệ thống đích có thể nhận trách nhiệm không? |
| Migration/reconciliation | Plan, result, count/checksum và business invariant | Dữ liệu có đầy đủ và đúng không? |
| Data disposition | Migrate/archive/retain/delete, retention và legal hold | Nghĩa vụ dữ liệu có được đáp ứng không? |
| Cutover/coexistence | Write path, source of truth, phases và rollback boundary | Trạng thái hỗn hợp có được kiểm soát không? |
| Traffic shutdown | Endpoint, DNS, job, queue, webhook và usage window | Không còn caller cần thiết trước khi tắt chưa? |
| Security/access | Credential, IAM, certificate, network và audit revocation | Access cũ được thu hồi đúng thời điểm không? |
| Vendor/contract | Notice, export, deletion, support và billing closure | Nghĩa vụ với vendor đã hoàn tất chưa? |
| Monitoring/incident | Legacy/new service alert, routing và owner | Ai nhận incident trong transition? |
| Archive/recovery | Retrieval test, key, retention, backup và owner | Dữ liệu cũ còn truy xuất được theo yêu cầu không? |
| Decommission | Resource inventory, deletion/disposal và verification | Resource đúng đã được xóa và không ảnh hưởng hệ thống khác chưa? |
| Handover/residual risk | Receiving sign-off, archive owner, open obligation | Ai chịu trách nhiệm phần còn tồn tại? |
| Final approval | Evidence index, sign-off và decision log | Có đủ bằng chứng cho phép decommission cuối cùng không? |

### Câu hỏi review trước khi ngừng service

- Business owner đã phê duyệt scope và thời điểm retirement chưa?
- Consumer/dependency inventory có bao phủ batch, webhook, vendor và DR không?
- Có xác nhận từ owner của các consumer quan trọng không?
- Receiving service đã đạt readiness và nhận ownership chưa?
- Data disposition, retention và legal hold đã được phê duyệt chưa?
- Migration/reconciliation đã kiểm tra business invariant chưa?
- Source of truth và rollback boundary có rõ sau mỗi phase không?
- Có observation window đủ bao phủ workload định kỳ không?
- Endpoint, DNS, queue, scheduler và webhook đã được xử lý chưa?
- Credential, shared identity, certificate và vendor access đã được phân tích trước revoke chưa?
- Monitoring và incident coverage còn hiệu lực trong coexistence không?
- Contract/license/subscription có notice và exit obligation nào chưa hoàn tất không?
- Archive có owner, key, access, retrieval test và deletion date không?
- Resource deletion có xác minh account/region/ID và dependency không?
- Receiving owner, data owner, security, legal và operations đã sign-off theo phạm vi chưa?
- Residual obligation có owner, expiry/review date và guardrail không?

## 37. Checklist readiness khi ngừng hoặc chuyển service

1. Business rationale, scope, target state và retirement authority đã rõ chưa?
2. Service/component/environment/region/tenant được định danh chính xác chưa?
3. Consumer và dependency inventory có nguồn discovery, owner và confidence không?
4. Batch, periodic job, webhook, vendor, reporting và DR dependency đã được kiểm tra chưa?
5. Receiving service có capability, capacity, SLI/SLO, security, support và recovery evidence không?
6. Receiving owner đã chấp nhận responsibility và open risk chưa?
7. Data inventory có classification, purpose, retention, legal hold và owner không?
8. Mỗi dataset có quyết định migrate/archive/retain/delete rõ ràng không?
9. Migration có checkpoint, schema mapping, integrity test và business reconciliation không?
10. Coexistence có source of truth, write path, conflict và duplicate handling không?
11. Rollback boundary có xét đến write mới, external side effect và credential/resource revocation không?
12. Traffic, DNS, API, scheduler, queue, webhook và consumer đã được chuyển/tắt theo phase chưa?
13. Observation window có bao phủ chu kỳ sử dụng thưa và business calendar không?
14. Monitoring/alert/incident routing còn hoạt động cho cả nguồn và đích trong transition không?
15. Credential, role, certificate, network rule và vendor access có kế hoạch revoke được xác minh không?
16. Contract, license, subscription, data export và deletion obligation đã được xử lý chưa?
17. Archive có owner, encryption key, access, retrieval test, retention và deletion workflow không?
18. Backup/DR runbook và recovery dependency đã được cập nhật chưa?
19. Resource/asset deletion có approval, exact ID và post-check không?
20. Communications, support và customer migration guide đã được phát hành chưa?
21. Runbook có precondition, stop condition, contingency và evidence không?
22. Sign-off theo business, data, security, legal, operations, vendor và receiving owner đã đủ chưa?
23. Residual risk/obligation có owner, guardrail và review/expiry date không?
24. Final decommission decision có evidence index và audit trail không?

Quản lý sẵn sàng vận hành khi ngừng dịch vụ hoặc chuyển sang hệ thống khác giúp tổ chức kết thúc một vòng đời mà vẫn duy trì kiểm soát trên dữ liệu, người dùng, dependency và trách nhiệm hỗ trợ. Khi consumer được nhận diện, hệ thống đích được chấp nhận, dữ liệu có disposition hợp lệ, traffic và access được chuyển theo gate, monitoring còn hoạt động trong giai đoạn chuyển tiếp và từng nghĩa vụ còn lại có owner, tổ chức có thể decommission dựa trên bằng chứng thay vì chỉ dựa vào việc tài nguyên đã tắt.

