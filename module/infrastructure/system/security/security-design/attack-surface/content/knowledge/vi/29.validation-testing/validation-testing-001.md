# Attack surface review

Attack surface review là hoạt động đánh giá có hệ thống các tài sản, điểm vào, luồng dữ liệu, identity, trust boundary, cấu hình và quan hệ phụ thuộc để xác định nơi hệ thống có thể bị tiếp cận hoặc bị tác động. Review kết hợp inventory, discovery, kiến trúc, threat modeling, kiểm tra cấu hình, bằng chứng vận hành và kiểm thử có phạm vi để đánh giá bề mặt tấn công thực tế.

Một lần review không chỉ hỏi “có lỗ hổng nào?” mà còn hỏi “những gì đang được expose, ai có thể truy cập, đường đi tới tài nguyên quan trọng là gì, kiểm soát nào đang bảo vệ từng boundary và thay đổi nào làm rủi ro tăng lên?”. Kết quả cần chỉ ra tài sản chưa được quản lý, exposure ngoài dự kiến, quyền quá rộng, luồng dữ liệu không được bảo vệ, control không hoạt động và những điểm chưa có bằng chứng.

Mục tiêu là tạo một bức tranh có thể kiểm chứng về attack surface tại một thời điểm, xác định ưu tiên theo tác động và khả năng khai thác, giao owner khắc phục, kiểm tra lại và cập nhật inventory. Review phải lặp lại theo lịch và được kích hoạt bởi thay đổi kiến trúc, deployment, identity, network, cloud, đối tác hoặc sự cố.

## 1. Attack surface review là gì?

Attack surface review là quy trình xem xét phạm vi hệ thống từ góc nhìn của các đường mà attacker có thể dùng để tiếp cận, đọc, thay đổi hoặc làm gián đoạn tài sản. Nó bao gồm cả tài sản public và internal, control plane và data plane, human identity và workload, ứng dụng và hạ tầng.

Một review cần trả lời:

- Tài sản nào đang tồn tại và ai sở hữu?
- Tài sản được truy cập qua endpoint, protocol, identity hoặc network path nào?
- Dữ liệu nào đi qua từng trust boundary?
- Principal nào có thể thực hiện action trên resource?
- Có đường gián tiếp để nâng quyền hoặc di chuyển ngang không?
- Kiểm soát nào đang ngăn hoặc phát hiện từng đường?
- Bằng chứng nào xác nhận cấu hình và hành vi runtime?
- Thay đổi nào đã xảy ra kể từ lần review trước?

Review là hoạt động đánh giá và quản lý rủi ro liên tục. Một bản scan hoặc một lần penetration test chỉ cung cấp một phần bằng chứng cho review.

## 2. Mục tiêu và đầu ra

Đầu ra hữu ích của attack surface review gồm:

- Inventory tài sản có owner và trạng thái xác minh.
- Danh sách entry point, exposure và endpoint.
- Sơ đồ data flow, trust boundary và control plane.
- Danh sách identity, role, service account và external trust.
- Attack path có evidence và điều kiện thực tế.
- Finding được ưu tiên theo risk và blast radius.
- Remediation plan có owner, deadline và verification.
- Exception có compensating control, expiry và approver.
- Coverage gap và kế hoạch bổ sung telemetry/discovery.

Không đo thành công bằng số lượng finding. Một review tốt giúp hiểu phần nào đã được kiểm tra, phần nào chưa có bằng chứng và rủi ro nào cần xử lý trước.

## 3. Phân biệt review, discovery, vulnerability scan và penetration test

| Hoạt động | Câu hỏi chính | Đầu ra |
|---|---|---|
| Asset discovery | Những tài sản nào tồn tại? | Inventory và coverage gap |
| Attack surface review | Các đường tiếp cận và kiểm soát đang ra sao? | Risk assessment, attack path, remediation |
| Vulnerability scanning | Có dấu hiệu lỗ hổng đã biết không? | Scan finding và evidence |
| Configuration review | Cấu hình có theo baseline không? | Drift, misconfiguration và exception |
| Penetration test | Trong scope được phép, có thể khai thác đường nào? | Exploit validation và impact |
| Architecture/threat review | Thiết kế có trust boundary và control phù hợp không? | Threat scenario và design action |

Các hoạt động bổ trợ nhau. Scan không phát hiện mọi lỗi logic hoặc quyền gián tiếp; penetration test không chứng minh toàn bộ inventory đã được bao phủ; architecture review không chứng minh cấu hình runtime đúng.

## 4. Xác định scope và boundary

Scope cần mô tả rõ:

- Module, application, service, tenant, account và environment.
- Domain, hostname, IP range, API và network zone.
- Cloud project/subscription/account và cluster.
- Repository, pipeline, registry và deployment system.
- Identity provider, federation và third-party integration.
- Data class, business process và resource quan trọng.
- Hành động read-only, kiểm tra chủ động hoặc thay đổi được phép.
- Thời gian, giới hạn tải, điều kiện dừng và contact.

Ghi rõ cả phần nằm ngoài scope và lý do. Nếu một service ngoài scope là dependency của tài sản trong scope, ghi nhận quan hệ và giới hạn kiểm tra; không tự mở rộng sang hệ thống khác.

## 5. Xác định crown jewel và business impact

Trước khi đánh giá exposure, xác định tài sản có giá trị cao:

- Identity provider, IAM, signing key và secret manager.
- Production database, object storage và backup.
- Payment, payroll, customer data hoặc business-critical record.
- Source repository, build system và artifact signing.
- Cloud management plane, Kubernetes control plane và audit platform.
- DNS, network control và certificate authority.

Với mỗi tài sản, ghi confidentiality, integrity, availability, regulatory/business impact, owner và recovery objective. Attack path tới tài sản có blast radius lớn cần ưu tiên hơn endpoint ít nhạy cảm dù cả hai đều có finding.

## 6. Asset inventory và ownership

Inventory nên bao gồm:

- Host, VM, container, cluster, serverless function và appliance.
- Web app, API, mobile app, admin portal và endpoint.
- Database, cache, broker, storage, queue và data pipeline.
- Domain, DNS zone, certificate, public IP và load balancer.
- User, group, service account, workload identity và vendor principal.
- Repository, package, image, pipeline, runner và integration.
- SaaS tenant, OAuth app, webhook và external connection.

Mỗi asset cần unique ID, owner, environment, location, purpose, exposure, data classification, dependencies, lifecycle state và last verified. Asset không owner hoặc không biết trạng thái cần được đánh dấu là coverage gap.

## 7. Discovery và đối chiếu nhiều nguồn

Không dựa vào một nguồn duy nhất. Kết hợp:

- CMDB/asset inventory và cloud resource API.
- DNS, certificate transparency và domain registry trong phạm vi được phép.
- Network flow, firewall, load balancer và gateway configuration.
- Kubernetes API, container registry và orchestration metadata.
- Repository, IaC, pipeline và deployment manifest.
- Identity directory, IAM export và SaaS admin inventory.
- Vulnerability scanner và endpoint management.
- Logs, telemetry, service catalog và owner attestation.

So sánh desired state với runtime state. Nguồn khác nhau có thể chậm đồng bộ hoặc dùng identifier khác nhau; ghi timestamp, confidence và cách reconcile.

## 8. Entry point và exposed service

Liệt kê điểm có thể nhận request hoặc kết nối:

- Public web/API endpoint.
- Admin console, management API và remote access.
- VPN, SSH, RDP, database listener và broker listener.
- Webhook, callback, file upload và import endpoint.
- Email gateway, identity endpoint và federation callback.
- Cloud metadata/service endpoint.
- Partner integration, vendor access và support channel.

Với mỗi entry point, ghi protocol, port, authentication, authorization, rate limit, TLS, owner, network source và data handled. Xác minh endpoint thực tế, không chỉ dựa vào cấu hình source.

## 9. External và internal attack surface

External attack surface gồm tài sản có thể tiếp cận từ Internet hoặc đối tác ngoài trust boundary. Internal attack surface gồm service, port, control plane, identity và data path có thể tiếp cận sau khi attacker có foothold.

Rà soát cả hai:

- Public exposure ngoài dự kiến.
- Private service có thể truy cập từ nhiều subnet/tenant.
- Lateral movement giữa workload.
- Management port hoặc metadata endpoint.
- Shared cluster và shared identity.
- Partner/VPN route và cross-account trust.
- Internal DNS và service discovery.

Không bỏ qua internal exposure chỉ vì firewall perimeter tồn tại. Một workload bị compromise có thể tận dụng service nội bộ và quyền được cấp sẵn.

## 10. Data flow và trust boundary

Vẽ đường dữ liệu từ source tới destination, bao gồm:

- Producer, consumer, API, broker và storage.
- Proxy, gateway, service mesh và connector.
- Encryption termination và plaintext processing point.
- Tenant, account, region và external organization.
- Retry, DLQ, cache, archive, backup và export.
- Identity/authorization decision ở từng hop.

Ghi dữ liệu nhạy cảm, purpose, retention, encryption, owner và access control. Đánh dấu boundary nơi dữ liệu chuyển sang trust domain khác hoặc nơi một service có thể đọc plaintext.

## 11. Identity và access review

Rà soát human, workload, service, device và external identity:

- Principal nào có quyền truy cập tài sản?
- Role assignment trực tiếp hay qua group/inheritance?
- Có nested group hoặc federation không?
- Scope có rộng hơn nhu cầu?
- Có quyền tạo role, credential hoặc policy mới?
- Token, session và key có expiry/revocation?
- Service account có owner và consumer?
- Vendor/support access có JIT, approval và expiry?

Tính effective access thay vì chỉ đọc direct assignment. Tìm đường privilege escalation qua group membership, role assignment, impersonation, token exchange và secret access.

## 12. Web, API và application review

Kiểm tra:

- Hostname, route, endpoint và version đang exposed.
- Authentication, session, authorization và tenant binding.
- Input validation, upload, parser và deserialization.
- CORS, CSRF, security header và redirect.
- API schema, rate limit, object-level access và error handling.
- Admin/debug endpoint, health check và feature flag.
- Secret, token và PII trong URL, log, trace hoặc response.
- Dependency, framework, runtime và build artifact.

Review logic nghiệp vụ và object ownership bên cạnh scan kỹ thuật. Một endpoint có TLS và authentication vẫn có thể cho phép truy cập object của tenant khác nếu authorization sai.

## 13. Network và remote access review

Rà soát:

- Public IP, listener, port và route.
- Firewall/security group/network policy.
- VPN, bastion, ZTNA và remote administration.
- DNS zone, record, resolver và split-horizon.
- Peering, transit gateway, NAT và egress.
- Management network và data network separation.
- Plaintext protocol và TLS termination.
- Rule tạm thời hoặc exception hết hạn.

Đối chiếu flow thực tế với intended path. Một firewall rule có thể được tạo bởi automation hoặc inherited từ scope cha; cần biết actor và nguồn policy.

## 14. Cloud, container và orchestration review

Kiểm tra:

- Public storage, snapshot, image và backup.
- IAM role, trust policy, managed identity và metadata access.
- Cloud management API và delegated admin.
- Kubernetes RBAC, service account, Secret và admission policy.
- Pod security, host network, privileged container và volume mount.
- Registry permission, image provenance và digest pinning.
- Controller/operator và cluster-wide permission.
- Multi-region replication và cross-account sharing.

Review cả control plane lẫn data plane. Một quyền tạo Pod hoặc sửa deployment có thể mở đường tới Secret hoặc workload identity nếu các boundary liên quan không được giới hạn.

## 15. Supply chain và CI/CD review

Rà soát:

- Source repository, protected branch và code owner.
- Build runner, workflow permission và secret exposure.
- Dependency, package registry và container registry.
- Artifact signing, provenance và deployment source.
- Environment approval và production promotion.
- OIDC federation, client secret và deploy role.
- Plugin/action/connector bên thứ ba.
- IaC state, plan output và configuration artifact.

Xác định code không tin cậy có thể chạy ở đâu và identity nào được cấp cho job. Tách build/test khỏi publish/sign/deploy và kiểm tra trust condition của workload federation.

## 16. Configuration và hardening review

So sánh cấu hình runtime với baseline:

- Default account và default credential.
- TLS, certificate, cipher và plaintext fallback.
- Security header, CORS và debug mode.
- IAM policy, wildcard permission và public access.
- Logging, audit retention và alert.
- Secret reference, key storage và rotation.
- Backup, restore, replication và encryption.
- Unused service, listener, plugin và feature.

Mỗi exception cần owner, lý do, compensating control và expiry. Không coi một baseline chung là phù hợp mọi loại endpoint; profile phải theo chức năng và trust boundary.

## 17. Attack path và relationship analysis

Attack path là chuỗi quan hệ cho phép một principal đi từ entry point tới tài sản mục tiêu. Review cần nối:

- Initial access và session.
- Identity/group/role assignment.
- Secret/key access.
- API, controller và management action.
- Network route và service reachability.
- Deployment/artifact trust.
- Data access hoặc control plane change.

Với mỗi edge, ghi precondition, permission, scope, condition, evidence và owner. Phân loại confirmed, inferred hoặc unknown; không coi node tồn tại là bằng chứng đường tấn công khả thi.

## 18. Control effectiveness và defense in depth

Đánh giá control ở nhiều lớp:

- Prevent: MFA, least privilege, segmentation, validation, encryption.
- Detect: audit, alert, anomaly detection, configuration drift.
- Respond: revoke, isolate, rollback, rotate.
- Recover: restore, rebuild, verify, post-incident review.

Kiểm tra control đang hoạt động ở runtime và có thể bị bypass qua path khác không. Ví dụ, MFA ở admin portal không bảo vệ API key cũ; TLS ở gateway không bảo vệ backend plaintext; deny policy không giúp nếu principal có quyền sửa policy.

## 19. Review theo thay đổi và theo lịch

Attack surface thay đổi khi:

- Thêm domain, endpoint, service hoặc tenant.
- Mở listener, route hoặc external integration.
- Thay IdP, role, group, federation hoặc service account.
- Deploy image, pipeline, controller hoặc plugin mới.
- Thay schema, data flow, broker hoặc storage.
- Nâng cấp firmware, runtime hoặc platform.
- M&A, vendor onboarding hoặc chuyển region.
- Incident, credential compromise hoặc policy exception.

Review định kỳ giúp tìm drift; review theo change giúp phát hiện rủi ro trước khi thay đổi đi production. Tần suất phụ thuộc criticality, exposure và tốc độ thay đổi.

## 20. Continuous discovery và drift detection

Continuous discovery so sánh inventory và runtime state theo chu kỳ hoặc event. Theo dõi:

- Asset mới, asset mất và owner thay đổi.
- Domain/certificate/IP mới.
- Listener/public access mới.
- Role, policy, group và federation change.
- Service account/key/secret mới.
- Connector, webhook và cross-account trust.
- Runtime image, deployment và network path.

Không tự động coi mọi drift là malicious. Gắn change record, actor và context; ưu tiên xác minh drift ảnh hưởng public exposure, identity, data hoặc control plane.

## 21. Evidence và confidence

Mỗi finding cần evidence đủ để người khác tái kiểm tra:

- Source và timestamp.
- Asset ID, endpoint hoặc principal.
- Cấu hình hoặc log liên quan.
- Test method và expected/observed result.
- Environment và scope.
- Confidence: confirmed, likely hoặc unknown.
- Owner xác nhận và limitation.

Không đưa secret, token hoặc dữ liệu cá nhân không cần thiết vào evidence. Mask giá trị nhạy cảm nhưng giữ identifier đủ để liên kết.

## 22. Risk scoring và prioritization

Ưu tiên không chỉ dựa trên severity của scanner. Xét:

- Exposure: public, partner, internal hoặc isolated.
- Asset criticality và data classification.
- Exploitability và điều kiện cần.
- Privilege và blast radius.
- Attack path tới crown jewel.
- Control effectiveness và detection.
- Age, exploit evidence và change context.
- Recovery difficulty và business impact.

Finding trên tài sản critical hoặc có đường privilege escalation có thể cần ưu tiên cao dù scanner đánh giá medium. Ghi rõ lý do và nguồn dữ liệu cho quyết định.

## 23. Remediation và verification

Remediation cần:

- Mô tả root cause và behavior mong muốn.
- Owner chịu trách nhiệm và deadline.
- Control thay thế hoặc thay đổi cấu hình.
- Dependency và impact analysis.
- Rollback/recovery plan.
- Evidence sau khi triển khai.
- Retest cùng điều kiện ban đầu.
- Cập nhật inventory và attack path.

Đóng finding khi có bằng chứng control hoạt động. Nếu chỉ sửa một endpoint nhưng image, template hoặc automation vẫn tạo lại cấu hình cũ, remediation chưa bền vững.

## 24. Exception và risk acceptance

Exception cần được quản trị khi không thể khắc phục ngay:

- Asset, flow hoặc control cụ thể.
- Lý do kỹ thuật/nghiệp vụ.
- Risk owner và approver.
- Compensating control.
- Giới hạn exposure và dữ liệu.
- Expiry/review date.
- Remediation roadmap.
- Trigger thu hồi exception.

Không dùng exception để thay thế inventory hoặc review. Exception hết hạn phải được đánh giá lại, không tự động gia hạn.

## 25. Review governance và stakeholder

Attack surface review thường cần phối hợp:

- Application/service owner.
- Security architecture và AppSec.
- IAM/identity platform.
- Cloud/platform/network team.
- DevOps/CI/CD và supply chain.
- Data owner và privacy.
- Operations/SRE và incident response.
- Vendor/partner owner khi có external trust.

Mỗi finding cần một owner duy nhất chịu trách nhiệm remediation. Security team điều phối và xác minh, nhưng owner của tài sản phải xác nhận purpose, dependency và business impact.

## 26. Review workflow

```mermaid
flowchart TD
    A[Define scope and objectives] --> B[Discover and reconcile assets]
    B --> C[Map entry points and data flows]
    C --> D[Review identity, config and trust]
    D --> E[Build attack paths and validate evidence]
    E --> F[Prioritize risks]
    F --> G[Assign remediation and exceptions]
    G --> H[Retest and verify]
    H --> I[Update inventory and schedule next review]
```

Nếu phát hiện scope thiếu hoặc asset không có owner, ghi thành coverage gap và xin điều chỉnh scope qua quy trình quản trị. Không tự chuyển sang hệ thống ngoài phạm vi.

## 27. Kiểm thử attack surface review có phạm vi

Review có thể dùng read-only inspection, policy simulation, config scan và test chủ động trong phạm vi được phép.

Kế hoạch nên ghi:

- Module, tenant, account, cluster, domain và environment.
- Asset, endpoint, identity và data flow trong scope.
- Phương pháp: inventory, config review, scan, policy simulation hoặc test.
- Giới hạn tải, thời gian và request.
- Thao tác có thể thay đổi trạng thái.
- Không truy cập dữ liệu ngoài scope hoặc tạo persistence.
- Điều kiện dừng và contact.
- Evidence và cách bảo vệ dữ liệu.

Các bước:

1. Xác nhận scope và owner.
2. Đối chiếu asset inventory với runtime.
3. Kiểm tra entry point và exposure.
4. Review identity, effective permission và external trust.
5. Trace data flow và trust boundary.
6. Xây dựng attack path dựa trên permission/evidence.
7. Kiểm tra control bằng test an toàn hoặc simulator.
8. Ghi finding, confidence và business impact.
9. Retest sau remediation.
10. Cập nhật inventory, exception và review date.

Không quét hoặc khai thác hệ thống ngoài scope. Mọi test gây tải, thay đổi policy hoặc có side effect cần approval riêng.

## 28. Báo cáo review

Một báo cáo review nên có:

- Executive summary và scope.
- Assets/entry points đã xác minh.
- Coverage gap và limitation.
- Data flow/trust boundary.
- Identity và attack path đáng chú ý.
- Findings có evidence, impact và confidence.
- Prioritized remediation.
- Exception và risk acceptance.
- Owner, deadline và retest criteria.
- Inventory snapshot và review date.

Phân biệt finding đã xác minh với giả định hoặc đề xuất. Không gộp nhiều nguyên nhân khác nhau thành một finding khó giao owner.

## 29. Inventory cho attack surface review

| Nhóm trường | Trường gợi ý | Mục đích |
|---|---|---|
| Review | Review ID, date, scope, reviewer | Nhận diện lần review |
| Asset | ID, type, owner, environment, criticality | Tài sản |
| Exposure | Endpoint, protocol, network, public/internal | Điểm vào |
| Data | Classification, source, destination, retention | Luồng dữ liệu |
| Identity | Principal, role, scope, external trust | Quyền |
| Control | MFA, TLS, ACL, logging, segmentation | Bảo vệ |
| Attack path | Entry, edge, target, precondition | Đường tấn công |
| Finding | Risk, evidence, confidence, status | Kết quả |
| Remediation | Owner, action, deadline, retest | Khắc phục |
| Exception | Reason, approver, control, expiry | Chấp nhận rủi ro |
| Coverage | Source, last observed, unknown area | Mức bao phủ |
| Governance | Change reference, next review | Vòng đời |

Ví dụ bản ghi:

```yaml
review_id: orders-production-surface-review
scope:
  application: orders-platform
  environment: production
  domains:
    - api.example.invalid
  cloud_scope: approved-production-account
review:
  date: recorded-in-evidence
  owner: orders-platform
coverage:
  sources:
    - cloud-inventory
    - dns-and-certificate
    - iam-export
    - deployment-config
  last_reconciled: recorded-in-evidence
findings:
  - id: finding-backend-transport
    asset: orders-api-backend
    risk: medium
    confidence: confirmed
    owner: platform-network
    status: remediation-planned
exceptions: []
next_review:
  trigger: major-network-or-identity-change
```

Các giá trị chỉ minh họa. Không lưu credential hoặc payload nhạy cảm vào review inventory; dùng reference và evidence đã mask.

## 30. Metrics và coverage

Chỉ số có thể theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ asset có owner và last verified | Đo inventory quality |
| Tỷ lệ public endpoint đã được review | Đo external coverage |
| Tỷ lệ data flow có owner và classification | Đo flow coverage |
| Số asset không owner hoặc không nguồn xác minh | Đo blind spot |
| Số attack path tới crown jewel đã xác minh | Đo path visibility |
| Tỷ lệ finding có evidence và retest | Đo quality |
| Tỷ lệ remediation đúng hạn | Đo execution |
| Số exception quá hạn | Theo dõi accepted risk |
| Thời gian từ change tới review | Đo change responsiveness |
| Số drift ngoài workflow | Đo continuous monitoring |

Mỗi metric cần định nghĩa mẫu số, nguồn dữ liệu, owner và chu kỳ. Coverage cao không tự động đồng nghĩa an toàn; cần đánh giá chất lượng evidence và control effectiveness.

## 31. Ví dụ thực hành: review attack surface của một API platform

Một nền tảng API có public gateway, hai backend service, database, message broker và CI/CD pipeline. Inventory cũ chỉ liệt kê gateway và database; không có service identity, broker consumer, pipeline runner hoặc backend hop.

Review phát hiện:

| Quan sát | Rủi ro | Hướng xử lý |
|---|---|---|
| Backend service không có owner trong inventory | Không rõ trách nhiệm và exposure | Bổ sung owner và dependency |
| Gateway-to-backend dùng HTTP | Payload plaintext trong subnet | Bật TLS re-encryption |
| Broker ACL dùng shared principal | Consumer compromise mở rộng phạm vi đọc | Tách identity và topic ACL |
| CI runner có deploy role rộng | Pipeline compromise có thể thay workload | Giới hạn federation và deploy scope |
| Không có review trigger khi thêm API | Endpoint mới có thể không được đánh giá | Gắn review vào change workflow |

Nhóm bổ sung asset/flow inventory, tách principal, bật TLS backend, thu hẹp deploy role và yêu cầu review trước khi public API mới. Retest xác nhận các edge đã được giới hạn và evidence được lưu theo asset.

Ví dụ cho thấy attack surface review cần bao gồm tài sản trung gian và control plane, không chỉ endpoint người dùng nhìn thấy.

## 32. Sai lầm thường gặp

- **Chỉ dùng scanner:** bỏ sót identity, logic, trust và dependency.
- **Chỉ review public asset:** bỏ qua internal lateral movement.
- **Inventory không có owner:** finding không thể được xử lý bền vững.
- **Chỉ xem desired state:** runtime có thể đã drift.
- **Chỉ kiểm tra direct permission:** bỏ sót group, federation và delegation.
- **Không vẽ retry/DLQ/archive:** bỏ sót bản sao dữ liệu.
- **Đóng finding sau khi sửa config source:** runtime hoặc template vẫn sai.
- **Không ghi limitation:** tạo cảm giác coverage đầy đủ giả tạo.
- **Dùng severity scanner làm thứ tự duy nhất:** bỏ qua business impact và blast radius.
- **Exception không expiry:** rủi ro tồn tại vô thời hạn.
- **Không retest:** không biết control đã hoạt động chưa.
- **Không gắn review với change:** attack surface nhanh chóng lỗi thời.

## 33. Checklist attack surface review

- [ ] Scope, owner, environment và hành động được phép được xác định.
- [ ] Crown jewel và business impact được ghi.
- [ ] Inventory có asset ID, owner, criticality và last verified.
- [ ] Discovery đối chiếu nhiều nguồn và desired/runtime state.
- [ ] Entry point, protocol, exposure và authentication được kiểm tra.
- [ ] External và internal attack surface được xem xét.
- [ ] Data flow và trust boundary được vẽ, bao gồm các hop phụ.
- [ ] Identity, effective permission và external trust được review.
- [ ] Web/API, network, cloud, container và supply chain được xem xét.
- [ ] Configuration baseline, default account và exception được kiểm tra.
- [ ] Attack path có precondition, edge, evidence và confidence.
- [ ] Control effectiveness được xác minh, không chỉ ghi theo cấu hình.
- [ ] Findings có risk, owner, deadline và remediation.
- [ ] Exception có approver, compensating control và expiry.
- [ ] Kiểm thử có scope và không tạo tác động ngoài phép.
- [ ] Báo cáo nêu coverage gap và limitation.
- [ ] Retest xác nhận remediation.
- [ ] Inventory và review date được cập nhật.
- [ ] Change trigger và continuous discovery được thiết lập.
- [ ] Metrics có nguồn, mẫu số, owner và chu kỳ.

Attack surface review tạo ra bức tranh có thể kiểm chứng về tài sản, điểm vào, identity, data flow, trust boundary và đường tấn công của hệ thống. Khi review kết hợp discovery nhiều nguồn, evidence runtime, attack path analysis, risk prioritization, remediation ownership và retest, tổ chức có thể phát hiện thay đổi làm tăng exposure trước khi chúng trở thành đường khai thác thực tế.
