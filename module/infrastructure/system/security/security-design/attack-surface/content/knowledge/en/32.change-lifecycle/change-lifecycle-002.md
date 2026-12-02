# Change impact review: đánh giá tác động bảo mật trước khi thay đổi hệ thống

**Change impact review** là quá trình xác định thành phần, luồng dữ liệu, ranh giới tin cậy, quyền truy cập và bề mặt tấn công có thể thay đổi khi triển khai một thay đổi. Mục tiêu là phát hiện sớm rủi ro bảo mật, phụ thuộc bị ảnh hưởng, đường truy cập mới và khả năng suy giảm của control trước khi thay đổi đi vào môi trường thực tế.

Một thay đổi có vẻ nhỏ vẫn có thể mở rộng attack surface. Ví dụ, thêm một hostname có thể tạo public endpoint; đổi security group có thể cho phép workload mới kết nối database; nâng cấp thư viện có thể thay đổi parser hoặc authentication behavior; thêm service account có thể mở quyền đọc secret; thay pipeline có thể làm thay đổi nguồn artifact và quyền ký.

Change impact review đặt thay đổi trong bối cảnh kiến trúc và vận hành thực tế. Review cần trả lời: điều gì thay đổi, ai có thể truy cập sau thay đổi, dữ liệu đi qua đâu, quyền nào được cấp, control nào bị tác động, failure/rollback sẽ tạo trạng thái gì và bằng chứng nào xác nhận triển khai an toàn.

## 1. Vai trò của change impact review trong attack surface management

Attack surface thay đổi theo deployment, configuration, cloud resource, network route, identity, integration và dependency. Vì vậy, change management là một nguồn quan trọng để phát hiện drift và kiểm soát bề mặt tấn công.

Change impact review giúp:

- Phát hiện endpoint, listener, hostname hoặc service mới.
- Xác định quyền mới và thay đổi trust relationship.
- Đánh giá data flow và nơi lưu trữ dữ liệu.
- Phát hiện network path hoặc gateway bypass.
- Kiểm tra dependency, artifact và software supply chain.
- Đánh giá tác động đến logging, monitoring và incident response.
- Xác định blast radius và rollback risk.
- Đưa security control vào thiết kế trước khi triển khai.
- Lưu evidence cho approval, audit và post-change verification.

Review không chỉ áp dụng cho thay đổi code. Nó áp dụng cho infrastructure, cloud, identity, network, certificate, DNS, data store, third-party integration, CI/CD, policy và operational process.

### 1.1. Change impact khác với change description

Change description nói nhóm triển khai dự định làm gì. Change impact review xác định hậu quả có thể xảy ra với hệ thống và security posture.

Ví dụ:

- Change description: thêm ingress route cho service mới.
- Impact review: route tạo hostname public, mở thêm HTTP path, chuyển traffic đến backend có quyền đọc dữ liệu tenant, cần authentication, WAF, rate limit, logging và kiểm tra direct backend path.

Một change ticket chỉ có câu “deploy service mới” chưa đủ evidence để phê duyệt.

### 1.2. Security impact và operational impact

Hai loại impact có quan hệ nhưng cần đánh giá riêng:

| Loại impact | Câu hỏi |
|---|---|
| Security | Có mở rộng exposure, privilege hoặc data access không? |
| Availability | Có ảnh hưởng uptime, capacity hoặc recovery không? |
| Integrity | Có thay đổi validation, signing hoặc write path không? |
| Confidentiality | Có thêm data consumer, log hoặc export path không? |
| Privacy | Có thay đổi mục đích, retention hoặc vùng xử lý dữ liệu không? |
| Compliance | Có ảnh hưởng control hoặc nghĩa vụ hợp đồng/pháp lý không? |
| Operational | Có thay đổi monitoring, support, rollback hoặc ownership không? |

## 2. Xác định phạm vi và loại change

Bắt đầu bằng việc xác định change ID, owner, service, environment, thời gian và các thành phần liên quan.

Thông tin cần có:

- Mục đích và lý do thay đổi.
- System/service và asset ID.
- Source repository, artifact và version.
- Environment, region, tenant và deployment scope.
- Thành phần trước/sau thay đổi.
- Data classification và data owner.
- Identity/role/service account liên quan.
- Network path và endpoint.
- Dependency/upstream/downstream service.
- Change window và expected duration.
- Rollback/forward-fix plan.
- Test evidence và approver.

### 2.1. Loại change

| Loại | Ví dụ | Trọng tâm review |
|---|---|---|
| Application | Code, API, framework, feature flag | Auth, validation, endpoint, data flow |
| Infrastructure | VM, container, cluster, storage | Exposure, hardening, identity, segmentation |
| Network | Firewall, route, DNS, proxy | Reachability, trust boundary, bypass |
| Identity | Role, federation, service account | Privilege, authentication, delegation |
| Data | Schema, export, replication, retention | Classification, access, integrity |
| Certificate/key | Rotation, CA, trust store | Trust chain, binding, identity |
| CI/CD | Build, deploy, runner, signing | Provenance, secret, artifact integrity |
| Third-party | SaaS, webhook, vendor connector | Data sharing, token, callback |
| Operational | Logging, monitoring, backup | Detection, recovery, evidence |
| Emergency | Hotfix, containment, urgent config | Scope, verification, post-change review |

### 2.2. Standard, normal và emergency change

Phân loại change theo quy trình tổ chức:

- Standard change: thay đổi lặp lại, đã được đánh giá và có runbook.
- Normal change: cần impact review, approval và kế hoạch triển khai riêng.
- Emergency change: xử lý incident hoặc rủi ro khẩn cấp, có thể rút gọn thời gian phê duyệt nhưng vẫn cần audit, scope, verification và review sau triển khai.

Một change được gọi là standard không có nghĩa mọi lần thực hiện đều an toàn. Nếu scope, version, environment hoặc dependency thay đổi, cần đánh giá lại.

## 3. Xây dựng baseline trước và sau thay đổi

Impact review cần biết trạng thái hiện tại để xác định delta.

Baseline có thể gồm:

- Asset inventory và owner.
- Endpoint/hostname/port/protocol.
- Network flow và security group.
- API route/method/version.
- Identity, role, permission và trust relationship.
- Data flow, storage và consumer.
- Dependency và SBOM.
- Certificate, key và trust store.
- Logging, monitoring và alert.
- Backup, recovery và failover.
- Configuration/IaC version.
- Existing exception và compensating control.

### 3.1. Delta review

So sánh before/after:

| Thành phần | Trước change | Sau change | Câu hỏi bảo mật |
|---|---|---|---|
| Endpoint | Internal route | Public hostname | Có auth/WAF/rate limit không? |
| Identity | Read-only role | Read-write role | Có cần quyền mới không? |
| Data flow | Service A → DB | Service A → DB → vendor | Có data sharing mới không? |
| Network | One subnet | Cross-zone route | Trust boundary có đổi không? |
| Dependency | Library v1 | Library v2 | Có CVE/API behavior mới không? |
| Logging | Audit enabled | Partial logging | Detection coverage có giảm không? |
| Certificate | Existing CA | New intermediate CA | Trust chain có được duyệt không? |

### 3.2. Effective state

Source code hoặc IaC mô tả trạng thái mong muốn. Runtime có thể khác do manual change, controller, policy inheritance, feature flag hoặc cloud default. Review cần phân biệt desired state với effective state.

## 4. Asset và ownership impact

Một change có thể tạo asset mới, thay owner, chuyển environment hoặc làm thay đổi criticality.

Kiểm tra:

- Asset mới được tạo hoặc asset cũ bị thay thế.
- Service có owner và business owner chưa.
- Asset có được đưa vào CMDB/inventory không.
- Data classification và criticality có thay đổi không.
- Shared service có thêm tenant/consumer không.
- DR/standby và backup asset có được cập nhật không.
- Asset cũ có bị retire và xóa endpoint/credential không.
- Support team có khả năng vận hành và patch không.

### 4.1. Orphan asset

Nếu change tạo resource nhưng không có owner, monitoring hoặc lifecycle, resource có thể trở thành shadow asset. Đặt owner và review date trước khi production deployment.

### 4.2. Shared infrastructure

Thay đổi một gateway, identity provider, DNS, cluster hoặc secrets manager có thể ảnh hưởng nhiều service. Xác định consumer và blast radius trước khi approval.

## 5. Endpoint và network exposure impact

Thay đổi network hoặc deployment thường tạo ra đường truy cập mới.

Kiểm tra:

- Public/private hostname.
- DNS record, CNAME và wildcard.
- Public IP và listener.
- Port/protocol và HTTP method.
- Ingress, load balancer và reverse proxy.
- API gateway route và upstream.
- Firewall/security group/ACL.
- IPv4/IPv6 và private endpoint.
- VPN, partner và peering path.
- Direct backend access.
- Management interface.
- Service discovery và east-west route.

### 5.1. New endpoint

Endpoint mới cần owner, purpose, authentication, authorization, input validation, rate limit, logging và lifecycle. Xác minh nó có được thêm vào endpoint inventory và API catalog.

### 5.2. Gateway bypass

Nếu change tạo backend mới hoặc đổi route, kiểm tra backend có thể bị gọi trực tiếp không. WAF, authentication hoặc rate limit ở gateway không có tác dụng nếu request có thể đi thẳng vào backend.

### 5.3. Network rule broadening

Một rule từ subnet nhỏ sang CIDR rộng có thể mở đường cho nhiều caller. Ghi rõ source, destination, port, protocol, purpose, owner và expiry. Không dùng any/any nếu không có lý do được phê duyệt và biện pháp bù đắp.

## 6. Identity và privilege impact

Change có thể tạo identity mới hoặc mở rộng quyền của principal hiện tại.

Kiểm tra:

- User/service account/managed identity mới.
- Role, group và permission thay đổi.
- Scope, audience và token lifetime.
- Federation trust và external identity.
- Impersonation/delegation.
- Secret access và key operation.
- Admin/management permission.
- Break-glass và emergency account.
- Role inheritance và privilege escalation path.
- Credential provisioning, rotation và revocation.

### 6.1. Least privilege

Mỗi permission mới cần gắn với operation và resource cụ thể. Tránh cấp admin để giải quyết một thao tác hẹp. Kiểm tra quyền hiệu lực sau khi áp dụng inheritance và policy combination.

### 6.2. Workload identity

Service mới cần identity riêng phù hợp workload. Không dùng chung credential giữa môi trường hoặc service không liên quan. Xác định ai có thể mint, rotate và revoke identity.

### 6.3. Trust relationship

Federation, cross-account role, workload identity federation hoặc mTLS trust có thể mở rộng tập principal được chấp nhận. Xác minh issuer, audience, subject constraint, certificate authority và condition.

## 7. Data flow và privacy impact

Change có thể tạo data flow mới, thay đổi mục đích xử lý hoặc đưa dữ liệu đến consumer mới.

Đánh giá:

- Data source và classification.
- Field được thu thập hoặc truyền.
- Data owner và lawful/business purpose.
- Processing location và region.
- Consumer/internal/external recipient.
- Encryption in transit/at rest.
- Key ownership và access.
- Retention, backup và deletion.
- Logging, analytics và observability.
- Export, replication và cache.
- Tenant isolation.
- Data minimization.

### 7.1. New data destination

Nếu change gửi dữ liệu đến SaaS/vendor hoặc region mới, xác minh contract, access control, encryption, retention và deletion. Cập nhật data flow diagram và vendor inventory.

### 7.2. Logging impact

Log có thể vô tình chứa token, personal data, request body hoặc secret sau khi schema thay đổi. Kiểm tra redaction, access control, retention và export path.

### 7.3. Data integrity

Migration, schema change, queue consumer hoặc retry behavior có thể làm mất, nhân đôi hoặc thay đổi dữ liệu. Kiểm tra transaction, idempotency, backup và reconciliation.

## 8. Trust boundary và architecture impact

Trust boundary thay đổi khi một component bắt đầu nhận input từ zone mới, dùng identity khác hoặc truyền dữ liệu qua service mới.

Xác định:

- Internet ↔ edge.
- Edge ↔ application.
- Application ↔ database.
- Workload ↔ management plane.
- Internal ↔ partner/vendor.
- Tenant ↔ tenant.
- Build system ↔ artifact registry.
- Deployment controller ↔ production.
- Service identity ↔ external identity provider.

~~~mermaid
flowchart LR
    U[User or partner] --> E[Edge and gateway]
    E --> A[Application service]
    A --> D[Data store]
    A --> X[External integration]
    I[Identity provider] --> E
    I --> A
    C[CI/CD and artifact registry] --> A
    M[Monitoring and audit] --- E
    M --- A
    M --- D
~~~

Sau change, cập nhật trust boundary diagram và xác minh control tại mỗi crossing: authentication, authorization, validation, encryption, logging và policy enforcement.

### 8.1. New trust relationship

Một integration mới có thể khiến service tin certificate, token issuer, webhook signer hoặc callback sender khác. Xác định trust anchor và quy trình revoke.

### 8.2. Shared responsibility

Với cloud/third-party, xác định control nào do provider vận hành và control nào do tổ chức chịu trách nhiệm. Không giả định managed service tự xử lý mọi cấu hình hoặc data access.

## 9. Dependency và software supply chain impact

Change dependency có thể đưa vulnerability mới vào hoặc làm thay đổi behavior.

Kiểm tra:

- Direct/transitive dependency.
- Package source và registry.
- Version pinning/lockfile.
- SBOM trước/sau.
- Known vulnerability và license.
- Maintainer/publisher identity.
- Build script và install hook.
- Artifact signature/digest.
- Provenance/attestation.
- Runtime package thực tế.
- Base image và system package.
- Plugin/extension và dynamic loading.

### 9.1. Dependency update

Đánh giá security advisory, breaking change, default config và new permission. Một minor/major update có thể thay parser, TLS default, authentication flow hoặc network behavior.

### 9.2. Artifact provenance

Đảm bảo artifact được build từ source đã review, pipeline được kiểm soát và signing identity hợp lệ. Không chỉ tin tên tag hoặc image label.

### 9.3. Rollback dependency

Rollback có thể đưa lại package vulnerable hoặc artifact đã bị thu hồi. Xác định version được phép rollback và cách ngăn deployment tái sử dụng artifact cũ.

## 10. Configuration và secure default impact

Thay đổi config có thể bật feature, mở listener hoặc nới policy.

Kiểm tra:

- Default value mới.
- Environment override.
- Feature flag và targeting rule.
- Debug/diagnostic setting.
- TLS/protocol/cipher policy.
- CORS, CSP và cookie/session setting.
- Upload/file parser behavior.
- Authentication fallback.
- Error detail và logging.
- Secret/config source.
- Admin endpoint.
- Auto-discovery và plugin loading.

### 10.1. Config drift

So sánh desired state với runtime. Kiểm tra deployment, autoscaling và controller có tái áp dụng config cũ hay không.

### 10.2. Secure defaults

Nếu change thêm feature mới, xác định trạng thái mặc định an toàn. Feature nhạy cảm cần explicit enablement, owner và audit.

## 11. Certificate, key và cryptographic impact

Certificate/key change có thể thay đổi identity và trust chain.

Review:

- Certificate fingerprint, SAN và issuer.
- Root/intermediate CA và trust store.
- Key algorithm, size/curve và usage.
- Private key storage/exportability.
- HSM/KMS permission.
- mTLS client CA list.
- TLS termination point và SNI mapping.
- Rotation/renewal/revocation.
- Key reuse giữa service/environment.
- Certificate binding sau deploy.

Một certificate mới có thể hợp lệ về kỹ thuật nhưng không được phê duyệt cho hostname hoặc service identity. Xác minh cả CA issuance và endpoint thực tế.

## 12. Logging, monitoring và detection impact

Một change có thể làm giảm visibility dù business function vẫn hoạt động.

Kiểm tra:

- Event schema và correlation ID.
- Authentication/authorization audit.
- Admin action log.
- API request/response metadata.
- EDR/runtime telemetry.
- WAF/IDS/NDR signal.
- Cloud audit event.
- Alert threshold và routing.
- Log retention và access control.
- Redaction và sensitive data filtering.
- Time synchronization.
- Dashboard/runbook.

### 12.1. Alert continuity

Đảm bảo thay đổi route, service name, namespace hoặc event field không làm alert rule mất coverage. Kiểm tra log source sau rollout.

### 12.2. Detection gap

Nếu telemetry tạm thời không khả dụng, ghi rõ blind spot, thời gian khôi phục và control bù đắp. Change có risk cao không nên đi vào production khi không có phương án quan sát phù hợp.

## 13. Availability, resilience và recovery impact

Security change có thể ảnh hưởng availability; ngược lại, availability change có thể làm giảm security control.

Đánh giá:

- Capacity và scaling.
- Timeout/retry/circuit breaker.
- Queue/backpressure.
- High availability/failover.
- Backup/restore.
- RTO/RPO.
- Data consistency.
- Dependency outage.
- Certificate expiry/rotation.
- Rate limit và admission control.
- Monitoring/health check.
- Rollback and forward-fix.

### 13.1. Fail-open và fail-closed

Khi identity, policy engine, WAF hoặc control plane lỗi, xác định hành vi fallback. Fail-open có thể mở đường truy cập; fail-closed có thể làm gián đoạn business. Chọn theo risk của operation và ghi rõ.

### 13.2. Recovery path

Kiểm tra backup, DR và break-glass. Recovery image hoặc standby environment phải được cập nhật cùng baseline bảo mật, nếu không failover có thể tái tạo vulnerability hoặc policy yếu.

## 14. Blast radius và dependency graph

Đánh giá blast radius theo số lượng asset, tenant, user, data store, service và trust relationship bị ảnh hưởng.

Các câu hỏi:

- Change có áp dụng toàn bộ region hay chỉ một cluster?
- Service nào phụ thuộc component này?
- Có shared identity, secret hoặc database không?
- Có partner hoặc vendor integration nào bị ảnh hưởng?
- Một lỗi có thể lan sang tenant khác không?
- Có thể rollback độc lập từng thành phần không?
- Có thể cô lập một phần khi xảy ra sự cố không?

~~~mermaid
flowchart TD
    C[Proposed change] --> A[Changed component]
    A --> B[Direct dependents]
    B --> D[Shared identity or data]
    B --> E[External integrations]
    D --> F[Business services]
    E --> F
    F --> G[Customers and operations]
    H[Rollback boundary] -. limits .-> B
~~~

### 14.1. Change graph

Mô hình hóa dependency theo upstream/downstream, shared service, identity và data. Nếu không có graph, phỏng vấn owner và dùng telemetry để xác định consumer.

### 14.2. Tenant impact

Với multi-tenant system, xác định scope theo tenant và kiểm tra isolation. Một policy hoặc schema thay đổi toàn cục có thể ảnh hưởng mọi tenant.

## 15. Threat modeling cho change

Đối với thay đổi lớn, tạo threat model hoặc cập nhật model hiện tại.

Xác định:

- Tài sản và security objective.
- Actor và capability.
- Entry point mới.
- Trust boundary thay đổi.
- Data flow mới.
- Privilege transition.
- Abuse case.
- Failure mode.
- Control và residual risk.

Ví dụ abuse case:

- Caller mới có thể gọi endpoint mà không có role.
- Service account mới có thể đọc secret ngoài scope.
- Backend route có thể bypass gateway.
- Webhook mới chấp nhận event không verify signature.
- Build pipeline mới cho phép artifact không có provenance.
- Logging change làm mất dấu admin operation.

Threat model cần gắn với design decision và test case; không chỉ lưu sơ đồ mà không có action.

## 16. Security review gate và approval

Change cần gate phù hợp với mức risk và phạm vi.

Các điểm kiểm tra:

- Scope và asset owner đã rõ.
- Security impact được ghi nhận.
- High-risk control đã được review.
- Test evidence đầy đủ.
- Dependency/third-party impact đã được đánh giá.
- Rollback và recovery được kiểm tra.
- Exception có approver và expiry.
- Monitoring/alert có owner.
- Deployment plan có canary hoặc staged rollout khi cần.

### 16.1. Risk-based approval

Change ảnh hưởng identity, public exposure, trust anchor, data export hoặc management plane cần reviewer có chuyên môn tương ứng. Change nhỏ và lặp lại có thể dùng standard workflow đã được phê duyệt.

### 16.2. Approval không thay verification

Approval xác nhận kế hoạch và risk được chấp nhận tại thời điểm review. Sau deployment cần kiểm tra effective state và xử lý drift hoặc unexpected behavior.

## 17. Test plan và pre-deployment validation

Test plan phải chứng minh cả chức năng và security control.

Các loại test:

- Unit/integration/regression test.
- Authentication/authorization test.
- API contract và schema test.
- Network reachability test.
- Negative access test.
- Tenant isolation test.
- Data integrity/privacy test.
- Dependency/SBOM scan.
- IaC/configuration policy test.
- Container/image scan.
- Certificate/trust validation.
- Logging/alert test.
- Backup/restore/failover test.
- Performance/capacity test.

### 17.1. Negative test

Xác nhận principal không đủ quyền bị từ chối, endpoint ngoài scope không truy cập được, data không rò giữa tenant và policy không bị bypass.

### 17.2. Positive test

Xác nhận caller hợp lệ và business flow cần thiết vẫn hoạt động. Security review không được tạo ra control gây outage không có phương án.

### 17.3. Test coverage

Ghi rõ environment, test identity, version, data fixture, result và limitation. Không suy rộng staging test sang production nếu config/runtime khác nhau.

## 18. Rollout, canary và change window

Rollout cần giới hạn blast radius và quan sát được.

Kế hoạch gồm:

- Deployment order và dependency.
- Canary group/region/tenant.
- Health check và success criteria.
- Error/latency/security metrics.
- Stop condition.
- Rollback trigger.
- Owner on-call.
- Communication nội bộ.
- Data migration checkpoint.
- Post-deploy verification.

### 18.1. Stop condition

Dừng rollout nếu xuất hiện authentication failure bất thường, privilege drift, data integrity issue, public endpoint ngoài dự kiến, logging gap hoặc health regression vượt ngưỡng.

### 18.2. Emergency change

Với incident hoặc security fix khẩn cấp, rút ngắn thời gian nhưng vẫn xác định scope, integrity của artifact, approver, rollback và post-change review. Ghi lại lý do không thể hoàn tất gate thông thường.

## 19. Rollback và forward-fix impact

Rollback có thể đưa lại vulnerability, credential cũ hoặc configuration không an toàn.

Đánh giá:

- Rollback version có chứa CVE đã vá không.
- IaC rollback có mở lại port/route không.
- Database migration có thể đảo ngược không.
- Secret/certificate đã rotate có tương thích không.
- Token/session cũ còn hiệu lực không.
- Feature flag có thể bật lại không.
- Artifact đã bị revoke có bị deploy lại không.
- Data đã export hoặc replicate có thể thu hồi không.
- Logging/monitoring có được phục hồi không.

### 19.1. Rollback guardrail

Chỉ cho phép rollback về artifact/config đã được kiểm tra. Nếu bản cũ vulnerable, cân nhắc forward-fix, traffic failover hoặc rollback có mitigation bổ sung và approval.

### 19.2. Rollback rehearsal

Với change critical, diễn tập rollback hoặc restore trong staging. Ghi thời gian, dependency, data consistency và owner.

## 20. Post-change verification

Sau deployment, so sánh actual state với approved change.

Kiểm tra:

- Asset và endpoint inventory.
- Public/private exposure.
- Listener, route, method và DNS.
- Identity/role/permission.
- Data flow và destination.
- Certificate/key/trust store.
- Dependency và artifact digest.
- Runtime config và feature flag.
- Logging, monitoring và alert.
- Backup/DR và failover.
- Exception và residual risk.

### 20.1. Unexpected change

Nếu xuất hiện endpoint, permission hoặc data flow ngoài scope, ghi finding và đánh giá có cần containment/rollback không. Không tự coi thay đổi phát sinh là expected chỉ vì deploy thành công.

### 20.2. Close change

Đóng change khi verification pass, evidence lưu đủ, owner nhận bàn giao và tài liệu/inventory đã cập nhật. Nếu còn residual risk, tạo action/exception riêng với deadline.

## 21. Emergency change và post-implementation review

Emergency change có thể được thực hiện trước khi mọi tài liệu hoàn chỉnh, nhưng cần review sau triển khai.

Post-implementation review ghi:

- Trigger và lý do emergency.
- Scope thực tế.
- Người phê duyệt và triển khai.
- Security control đã thay đổi.
- Test/verification evidence.
- Unexpected behavior.
- Rollback/containment event.
- Residual risk và follow-up.
- Tài liệu/inventory cần cập nhật.

Không để emergency change trở thành cách thường xuyên bỏ qua review. Theo dõi tỷ lệ emergency, root cause và việc hoàn tất follow-up.

## 22. Ví dụ change impact record

~~~yaml
change_impact:
  change_id: CHG-EXAMPLE-204
  title: add customer export service
  owner: data-platform
  environment:
    - production
  scope:
    services:
      - customer-api
      - export-worker
    regions:
      - region-a

  changes:
    endpoints:
      added:
        - host: export.example.internal
          path: /v1/exports
          exposure: private
    identities:
      added:
        - export-worker-identity
    data_flows:
      added:
        - source: customer-database
          destination: export-storage
          classification: confidential

  security_impact:
    trust_boundaries_changed: true
    privilege_changed: true
    data_destination_changed: true
    attack_surface_review_required: true
    threat_model_reference: TM-EXAMPLE-204

  controls:
    authentication: oauth2-workload-identity
    authorization: tenant-scoped-export
    network: private-endpoint
    encryption: approved-kms-key
    logging: export-audit
    rate_limit: export-job-budget

  validation:
    tenant_isolation: pending
    direct_backend_access: pending
    data_retention: pending
    alert_test: pending

  rollout:
    strategy: canary
    rollback: approved
    change_window: organization-defined
~~~

Các trường chỉ minh họa. Record thực tế cần tham chiếu asset, endpoint, identity, data classification và test result đã xác minh.

## 23. Ví dụ change risk decision

~~~yaml
change_risk_decision:
  change_id: CHG-EXAMPLE-204
  decision: conditional_approval
  risk_level: high
  rationale:
    - new_confidential_data_flow
    - new_workload_identity
    - new_export_endpoint

  required_actions:
    - verify_tenant_scoped_authorization
    - confirm_private_endpoint_only
    - validate_export_audit_event
    - test_data_retention_and_deletion

  owners:
    implementation: data-platform
    security_review: application-security
    business_approval: data-owner

  residual_risk: medium
  review_after_deploy: required
~~~

Conditional approval cần ghi rõ điều kiện và ai xác minh. Nếu một điều kiện chưa hoàn thành, change không được chuyển sang production theo approval đó.

## 24. Metrics cho change impact review

Theo dõi:

- Percentage of changes with security review.
- Time from change request to security decision.
- Changes introducing new public endpoints.
- Changes adding privilege or trust relationships.
- Changes with new data destinations.
- Security test pass rate.
- Rollback rate and reason.
- Emergency change percentage.
- Post-change finding count.
- Unexpected exposure/permission drift.
- Review exception age.
- Inventory update completion.
- Reopened change due to missed impact.

Không tối ưu chỉ theo thời gian approval. Chất lượng review, detection của unexpected impact và tỷ lệ finding sau deploy cũng cần được đo.

## 25. Checklist Change impact review

- [ ] Change ID, owner, purpose và scope rõ ràng.
- [ ] Asset/service và business owner được xác định.
- [ ] Baseline before/after được đối chiếu.
- [ ] Endpoint, DNS, port, protocol và network route được review.
- [ ] Direct backend và gateway bypass được kiểm tra.
- [ ] Identity, role, permission và trust relationship được review.
- [ ] Data flow, classification, destination và retention được đánh giá.
- [ ] Trust boundary và attack path được cập nhật.
- [ ] Dependency, SBOM, artifact và provenance được kiểm tra.
- [ ] Configuration, feature flag và secure default được review.
- [ ] Certificate, key và trust store được đánh giá khi liên quan.
- [ ] Logging, monitoring, alert và runbook còn coverage.
- [ ] Blast radius, availability, backup và DR được đánh giá.
- [ ] Threat model và abuse case được cập nhật khi cần.
- [ ] Test plan có positive, negative và regression case.
- [ ] Approval đúng vai trò và exception có expiry.
- [ ] Rollout có canary, stop condition và owner.
- [ ] Rollback không tái tạo vulnerability hoặc exposure.
- [ ] Post-change verification so sánh actual với approved state.
- [ ] Inventory, data flow và documentation được cập nhật.
- [ ] Unexpected impact có owner và remediation action.

## Kết luận

Change impact review giúp phát hiện rủi ro bảo mật trước khi thay đổi làm mở rộng bề mặt tấn công hoặc phá vỡ control hiện tại. Review cần so sánh baseline trước/sau, xác định tác động lên asset, endpoint, network, identity, data flow, trust boundary, dependency, certificate và monitoring. Đánh giá blast radius, threat path, test plan, rollout và rollback theo mức rủi ro. Approval phải gắn với evidence và điều kiện rõ ràng; sau deployment cần xác minh effective state, xử lý unexpected drift và cập nhật inventory. Khi change lifecycle tích hợp security impact review từ đầu đến cuối, tổ chức có thể triển khai nhanh hơn mà vẫn kiểm soát được những đường truy cập, quyền và luồng dữ liệu mới.

