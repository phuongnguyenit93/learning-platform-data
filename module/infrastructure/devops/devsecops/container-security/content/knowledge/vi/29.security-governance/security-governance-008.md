# Rà soát định kỳ mô hình đe dọa cùng chuẩn gia cố

## 1. Tại sao một threat model được duyệt năm trước có thể không còn đúng?

Một nền tảng thanh toán sử dụng Docker để build image và Kubernetes để chạy các dịch vụ web, API, database. Cuối quý trước, nhóm bảo mật đã duyệt mô hình đe dọa với nhận định: API chỉ truy cập được database nội bộ, Pod chạy non-root, image được quét CVE trước phát hành, không có hostPath và ServiceAccount không được cấp quyền cluster-wide. Sau đó nhóm Platform nâng cấp CNI, bổ sung egress gateway, bật service mesh, thay cách cấp secrets, thêm một sidecar quan sát và chuyển một node pool sang ARM64. Các thay đổi đều có ticket riêng nhưng chưa ai cập nhật mô hình luồng dữ liệu, asset inventory hoặc chuẩn gia cố đã duyệt.

Khi kiểm toán, bảng đánh giá vẫn ghi “Đã hoàn thành hardening”; tuy nhiên thực tế có thể xuất hiện luồng egress mới, token được mount lại, image sidecar dùng mutable tag, chính sách Pod chỉ ở chế độ `warn`, hoặc Node mới chạy runtime config khác baseline. Những sai lệch này không nhất thiết là sự cố đã xảy ra; nhưng **mô hình đe dọa cũ không còn mô tả đầy đủ hệ thống** và kết luận kiểm soát trước đó không tự chuyển sang kiến trúc mới.

Bài thuộc chương **Quản trị bảo mật** của module **DEVSECOPS_CONTAINER_SECURITY**: bảo vệ container xuyên suốt build, image scanning/SBOM, registry và distribution, giới hạn đặc quyền Linux, secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố. Chủ đề trực tiếp là **“Rà soát định kỳ mô hình đe dọa cùng chuẩn gia cố”**—biến các biện pháp kỹ thuật rời rạc thành một chu trình quản trị có owner, mốc kiểm, rủi ro tồn đọng và bằng chứng kiểm toán.

> **Nguyên tắc cốt lõi:** Threat model và hardening baseline là **giả thuyết có phiên bản** về hệ thống và rủi ro, không phải chứng chỉ an toàn vĩnh viễn. Mọi thay đổi quan trọng phải kích hoạt đánh giá tác động; mỗi kiểm soát cần trạng thái, phạm vi, bằng chứng, owner, ngày hết hạn và điều kiện kiểm lại.

### 1.1. Kết quả học tập

Sau bài, học viên có thể:

1. Xây dựng inventory đúng phạm vi cho container image, registry, CI, Kubernetes workloads, nodes, cluster control plane và external integrations.
2. Mô tả luồng dữ liệu, trust boundaries, tác nhân, tài sản nhạy cảm, entry points và các giả định bảo mật.
3. Áp dụng STRIDE và lối tư duy attack-path để tạo các threat statements kiểm chứng được mà không đồng nhất threat modeling với pentest.
4. Thiết lập cadence và sự kiện kích hoạt review như CVE mới, đổi CNI/PSA/CRI, onboarding tenant, credential compromise hay thay supply-chain.
5. Mapping các đe dọa tới control objectives và chuẩn tham chiếu như NIST SP 800-190, CIS Benchmarks theo version, Kubernetes Pod Security Standards và security guidance của tổ chức.
6. Phân biệt baseline **desired**, cấu hình **observed**, **effective enforcement** và **evidence freshness**.
7. Phân loại rủi ro theo likelihood/impact, confidence, blast radius và hiệu quả kiểm soát; ghi risk acceptance có expiry rõ.
8. Thiết kế hardening review cho Dockerfile/image, runtime Linux capabilities/seccomp, namespaces/PSA, RBAC/secrets, registry admission, NetworkPolicy và monitoring.
9. Thực hiện lab mô phỏng bằng Python standard library, kiểm YAML mẫu, quan sát metadata Kubernetes chỉ đọc hoặc dry-run trên lab được cấp phép.
10. Viết biên bản review có threat register, control mapping, gaps, actions, test evidence, owner, deadline, approval và điều kiện tái đánh giá.

## 2. Phân biệt mô hình đe dọa, baseline gia cố, kiểm thử và quản trị

| Khái niệm | Câu hỏi chính | Đầu ra | Không tự chứng minh |
|---|---|---|---|
| **Threat modeling** | Điều gì cần bảo vệ, ai/cái gì có thể tác động, đường tấn công nào có thể xảy ra? | DFD/trust boundaries, attack paths, threat register | Một cuộc tấn công đã xảy ra |
| **Hardening baseline** | Cấu hình tối thiểu được phê duyệt là gì? | Policy profiles, controls, phiên bản, ngoại lệ | Cấu hình đang được enforce |
| **Configuration assessment** | Trạng thái thực tế khác baseline ở đâu? | Findings/diffs theo asset/time | Runtime không còn bypass |
| **Security validation** | Biện pháp có thực sự chặn hành vi bị cấm? | Positive/negative tests, flow/admission/verifier evidence | Mọi đường tấn công đều bị loại |
| **Continuous monitoring** | Drift và sự kiện bất thường có xuất hiện? | Runtime alerts, SIEM, policy violations | Không có alert = an toàn |
| **Governance review** | Rủi ro còn lại do ai sở hữu, chấp nhận hay sửa, khi nào kiểm lại? | Decisions, owners, approvals, exception expiry | Rủi ro đã biến mất |

Một control có thể đạt **CONFIG_PASS** nhưng không đạt **ENFORCEMENT_VERIFIED**. Ví dụ Kubernetes API lưu `NetworkPolicy` nhưng CNI không hỗ trợ; một Deployment pin `seccompProfile: RuntimeDefault` nhưng Pod đặc quyền khác vẫn có khả năng host compromise; một chữ ký image hợp lệ nhưng signer không nằm trong allowlist production.

### 2.1. Gắn bài vào vòng đời DevSecOps

~~~mermaid
flowchart TD
  A["Inventory and architecture snapshot"] --> B["DFD, trust boundaries, assumptions"]
  B --> C["Threat scenarios and risk ranking"]
  C --> D["Versioned hardening baseline and control mapping"]
  D --> E["Evidence: config, admission, runtime and tests"]
  E --> F{"Controls effective and residual risk accepted?"}
  F -->|"No"| G["Remediate / mitigate / explicit exception"]
  G --> E
  F -->|"Yes"| H["Approved review snapshot and next due date"]
  H --> I["Monitor drift, CVEs, release and architecture triggers"]
  I --> B
~~~

**Vòng lặp có tính thời gian:** Review định kỳ không đợi tới ngày họp mới phản ứng trước CVE critical hoặc exploit đang hoạt động. Cadence chỉ là mốc tối thiểu; thay đổi kiến trúc và sự cố là trigger độc lập.

## 3. Phạm vi của một lần review container/Kubernetes

### 3.1. Bản đồ phạm vi

| Lớp | Những đối tượng phải xem xét | Ví dụ đổi mô hình |
|---|---|---|
| Source/CI | Repo, build runners, workflows, dependencies | Runner chuyển sang shared/untrusted pool |
| Build image | Dockerfile, base digest, build tools, packages | Base image update và new compiler |
| Artifact evidence | SBOM, signatures, provenance, CVE database | Đổi registry/attestation format |
| Registry/promotion | Repos, RBAC, TLS, replication, immutable tags | Mirror sang region/registry mới |
| Kubernetes control plane | API, admission, RBAC, audit, etcd, upgrades | Upgrade minor version; PSA labels đổi |
| Pod/runtime | SecurityContext, ServiceAccount, seccomp, LSM, volumes | Thêm privileged sidecar/hostPath |
| Node/host | OS/kernel, kubelet/CRI, runtimeClass, device mounts | Chuyển node OS hoặc rootless runtime |
| Network | CNI, ingress, Service, east-west, egress, mesh | Bật hostNetwork/dual-stack/egress proxy |
| Data/identities | Secrets, workload/cloud identity, DB, KMS | Token audience/TTL hoặc Secret provider đổi |
| Monitoring/IR | Logs, flow verdicts, runtime alerts, evidence retention | SIEM chuyển pipeline hoặc sampling mới |

### 3.2. Asset inventory cần độ chính xác vừa đủ

~~~text
Asset ID:
Owner / business criticality:
Environment / cluster / namespace:
Workload type (Deployment, StatefulSet, Job, DaemonSet):
Image references and immutable digests:
ServiceAccount / cloud identity / secrets exposure:
Trust zone and ingress/egress/dependency flows:
Node / runtime / architecture and host attachments:
Security policy sources and exceptions:
Data classification / retention / residency:
Last configuration and runtime evidence date:
Review trigger / next review due date:
~~~

Không nhập token, password, customer payload hoặc private keys vào inventory. Đối với image dùng chung nhiều workloads, cần mapping **digest→running deployment(s)**; đối với Deployment dùng nhiều containers, ghi mọi app/init/sidecar image digest.

### 3.3. Những gì có thể nằm ngoài phạm vi

Managed control plane hoặc host node do cloud provider quản lý không có nghĩa “không còn rủi ro”; cần ghi **shared responsibility**: provider thực hiện phần nào, doanh nghiệp kiểm namespace/RBAC/workloads/network nào, bằng chứng nào được provider cung cấp. Không tuyên bố đã kiểm toàn bộ etcd/kernel khi nhóm không có quyền quan sát.

## 4. Luồng dữ liệu và ranh giới tin cậy

### 4.1. DFD cấp cao

~~~mermaid
flowchart LR
  DEV["Developer / source control"] --> CI["Protected CI runner"]
  CI --> REG["OCI registry + signatures/SBOM"]
  REG --> K["Kubernetes cluster"]
  C["External client"] --> GW["Ingress / API Gateway"]
  GW --> W["Frontend Pod"]
  W --> API["Payment API Pod"]
  API --> DB["Payment DB / data zone"]
  API --> KMS["KMS / secret provider"]
  API --> OUT["Approved egress gateway"]
  SOC["SOC / SIEM"] -.-> K
  SOC -.-> GW
  subgraph Z["Workload trust zone"]
    W
    API
  end
~~~

Sơ đồ là mô hình giả, không phải cấu trúc của người dùng. Trong một review thật, ghi giao thức, credentials, data classes, mTLS/auth boundary, expected source/target identity và điểm enforcement trên từng edge. Một mũi tên thiếu trong DFD có thể che khuất đường tấn công quan trọng.

### 4.2. Ranh giới cần xác minh

- Developer/laptop ↔ protected CI runner ↔ registry signing identity.
- Candidate OCI artifact ↔ verified/promoted artifact ↔ production admission.
- Client Internet ↔ edge gateway ↔ private cluster Services.
- Namespace tenant A ↔ namespace tenant B ↔ shared database.
- Pod namespace ↔ node host namespace, kubelet, CRI/containerd.
- Pod ServiceAccount ↔ Kubernetes API/cloud IAM/workload identity.
- Container writable layer/PVC ↔ KMS, secrets manager và backups.
- Runtime telemetry ↔ centralized logging, incident storage và retention.

### 4.3. Đừng nhầm tên namespace với boundary mạng

Namespace không tự tách network; `NetworkPolicy` phụ thuộc CNI enforcement, matching policy union và node/host exceptions. Khi DFD đặt “tenant boundary” ở namespace, phải ghi chứng cứ về RBAC, data isolation, NetworkPolicy/mesh/backend authorization. Chỉ vẽ đường nét đứt trên diagram không chứng minh được ranh giới.

## 5. Tác nhân và mục tiêu đe dọa

| Tác nhân/vấn đề | Năng lực giả định | Tài sản nhắm đến | Vùng kiểm |
|---|---|---|---|
| Internet attacker | Khai thác lỗi app/Ingress, không có cluster account | Data/API/availability | WAF, app auth, network, runtime |
| Malicious dependency | Code được build/pull từ nguồn không tin | Build runner, image integrity, secrets | SBOM, provenance, dependency controls |
| Leaked CI token | Push/rewrite artifacts nếu quyền rộng | Registry/release trust | CI IAM, signing, immutable digest |
| Compromised workload | Code chạy trong Pod, có token/mount/network hiện tại | Secrets, API, east-west endpoints | PSA, seccomp/caps, RBAC, NetworkPolicy |
| Misconfigured admin | Thay cluster policies/labels không review | Multi-tenant isolation | Change control, RBAC, audit |
| Compromised node | Có quyền host/kernel/container runtime | Pods cùng node, kubelet credentials | Node trust, scheduling, response |
| Supply-chain builder compromise | Điều khiển build outputs/signatures theo quyền | Tất cả deployments dùng image | Protected runners, provenance, separation |
| Availability failures | Wrong deny policy, rollout/registry failure | SLO, quorum, incident readiness | Positive controls, rollback, observability |

Threat model không nhất thiết phải mô tả thủ thuật khai thác chi tiết. Để quản trị, cần **khả năng tấn công, điều kiện, tác động, control và test hypothesis** có thể theo dõi.

## 6. STRIDE và lối tư duy attack-path

### 6.1. Áp STRIDE theo tài sản/luồng, không theo danh sách chung

| STRIDE | Ví dụ container/Kubernetes | Câu hỏi review |
|---|---|---|
| **Spoofing** | Token ServiceAccount bị dùng từ nơi khác; registry signer không đáng tin | Identity/issuer/binding/audience có được verify? |
| **Tampering** | Thay image tag/manifest, sửa NetworkPolicy hoặc Pod labels | Có immutable digest, authorization/audit/drift? |
| **Repudiation** | CI push image nhưng log thiếu principal và timestamp | Có signed provenance/API audit và retention? |
| **Information Disclosure** | Secret trong env/image layers; egress ra Internet | Quyền đọc, encryption, logging/egress controls? |
| **Denial of Service** | Broad deny làm hỏng DNS/quorum, registry outage | Positive controls, PDB, redundancy và rollback? |
| **Elevation of Privilege** | Privileged container, hostPath, hostNetwork hoặc excess capabilities | PSS/PSA, seccomp/LSM, RBAC và node isolation? |

### 6.2. Viết threat statement tốt

> **TH-007:** Nếu process trong Pod `payments-api` bị chiếm và Pod có token Kubernetes API rộng, đối thủ có thể list Secrets ngoài phạm vi namespace, dẫn tới lộ credentials và lateral movement. Boundary: workload→API server. Control kỳ vọng: least-privilege RBAC, projected/bound token, no automatic mount nếu không cần, audit. Verification: RBAC review + authorized `kubectl auth can-i`/policy tests, không đọc Secrets thật.

Threat statement tốt có **precondition → attack path → asset impact → control → test/evidence → owner**. Nó không cần khai thác token thật để được xem là hợp lệ; nếu không thể test live thì giữ trạng thái `NOT_VERIFIED` với evidence limitation.

### 6.3. Attack path không phải chỉ một kết nối

Ví dụ frontend bị RCE → dùng backend API hợp pháp nhưng thiếu authorization → truy cập data zone; dù NetworkPolicy đã chặn frontend→database trực tiếp, đường qua proxy/backend vẫn tồn tại. Mô hình cần cả L3/L4 connectivity, L7 identity, database permissions và shared tokens.

### 6.4. Tránh khẳng định bằng việc vắng cảnh báo

Không thấy network flow, seccomp alert hoặc audit event có thể do chính sách thật sự chặn, sensor không bật, sampling drop hoặc attacker chưa thử đường đó. Muốn đóng threat phải có evidence control effectiveness/attack-path coverage, không chỉ “chưa gặp sự cố”.

## 7. Chu kỳ rà soát: lịch định kỳ và trigger theo sự kiện

### 7.1. Mô hình cadence mang tính tham khảo

| Nhóm tài sản | Cadence ví dụ | Khi nào phải review sớm |
|---|---|---|
| Workloads xử lý dữ liệu nhạy cảm/Internet-facing | Hàng quý hoặc nhanh hơn theo rủi ro | RCE, auth bypass, runtime exploit, change lớn |
| CI/registry/build signing infrastructure | Hàng quý; health/permissions giám sát liên tục | CI identity compromise, signer/key rotation, new provenance system |
| Cluster và node baseline | Theo mỗi minor upgrade/OS patch và review định kỳ | Đổi CNI, CRI, PSA, kernel/LSM/runtime, cloud IAM |
| Standard application workloads | Theo kỳ phát hành trọng yếu và review định kỳ | Onboard tenant, expose new endpoint, secrets/identity change |
| Security controls và ngoại lệ | Theo hạn exception/continuous detection | Exception expires, unapproved drift, CVE advisory mới |
| Incident response runbooks | Tabletop theo kế hoạch và sau incident | Mất observability, IR exercise findings, provider outage |

**Các mốc trên là ví dụ, không phải nghĩa vụ pháp lý chung.** Tổ chức chọn cadence theo SLA, phân loại dữ liệu, rủi ro, khuôn khổ quản trị và khả năng chứng minh enforcement. Luồng review sau critical event thường phải nhanh hơn lịch hàng quý.

### 7.2. Triggers không thể chờ cuộc họp định kỳ

1. New critical exploitable CVE trong image/base OS/kernel/CRI/CNI hoặc dependency.
2. Public service, API port, ingress route hoặc egress path mới.
3. Đổi image signing, registry replication, CI runner quyền ghi production.
4. Chuyển PSA namespace từ `enforce` sang `audit/warn`, thay RBAC hoặc Pod securityContext.
5. Thêm privileged workload, hostPath, hostNetwork, device access, RuntimeClass hoặc user namespaces.
6. Chuyển secrets từ K8s Secret sang external manager hoặc thay audience/token TTL.
7. Onboard tenant, dữ liệu PII/PCI hoặc trust zone mới.
8. Nâng cấp Kubernetes/CNI/kernel/container runtime, bật dual-stack/Multus/service mesh.
9. Chuyển cluster, node pool, cloud region hoặc provider-managed control boundaries.
10. Incident, near miss, failed penetration/security validation, lost SIEM telemetry hoặc break-glass.

### 7.3. Review delta thay vì làm lại tất cả vô điều kiện

Khi chỉ đổi CNI, ưu tiên DFD network, DNS/Service/NAT, pod/network policies, hostNetwork exceptions, flow telemetry và lateral movement threat cases. Nhưng phải kiểm liệu thay đổi mạng có ảnh hưởng identities/Secrets/API availability hay không. Một review delta cần ghi rõ **những phần không kiểm lại và lý do**; không để “đã review” trở thành ngụ ý toàn bộ kiến trúc đã được kiểm từ đầu.

## 8. Vai trò, RACI và cổng phê duyệt

### 8.1. Tổ chức trách nhiệm

| Hoạt động | Accountable (A) | Responsible (R) | Consulted/Inform |
|---|---|---|---|
| Asset/DFD inventory | Service owner | App/Platform teams | Security, data owner |
| Threat identification/ranking | Security risk owner | Threat modeling facilitator + service team | SOC, Platform, privacy |
| Container/Pod hardening baseline | Platform security owner | Platform/DevSecOps | Service teams |
| Image signing/SBOM/CVE review | Supply-chain security owner | CI/Security engineers | Registry owner |
| Runtime/network validation | Platform/network owner | SRE/Network/Security validation | SOC, app owners |
| Risk acceptance | Authorized business/security risk owner | Requester documents compensating controls | Compliance/legal as relevant |
| Remediation implementation | Product/Platform owner | Feature/infra engineers | Security validates |
| Review closure/exception tracking | Governance owner | Reviewer/auditor | Incident commander if needed |

Đây là bảng phân quyền ví dụ; **A không đồng nghĩa có quyền Kubernetes cluster-admin**. Quyền kỹ thuật tuân RBAC/IAM, còn thẩm quyền chấp nhận rủi ro tuân quy chế của tổ chức.

### 8.2. Một người không tự duyệt mọi thứ

Người xây image không nên tự phát hành chữ ký approval production cho một digest chưa test; người sửa namespace labels không nên tự chấm evidence NetworkPolicy; người xin ngoại lệ thường không là người duy nhất phê duyệt. Separation of duties và independent review giảm khả năng che giấu drift. Trong đội nhỏ có thể dùng compensating audit và approver từ bộ phận độc lập.

### 8.3. Cổng quyết định

~~~text
Review opened:
System inventory and DFD revision:
Applicable baseline version and policy owners:
Threat register updates:
Observed configuration and data-plane evidence:
Critical/high findings and expiration:
Exception decisions/compensating controls:
Remediation PR/change tickets and dates:
Residual risk accepted by authorized owner?:
Review status: APPROVED / APPROVED_WITH_EXCEPTION / HOLD / NEED_EVIDENCE
Next scheduled review and event triggers:
~~~

Không cho phép trường `APPROVED` do developer tự thêm vào ConfigMap thay approved governance record. Những quyết định cần account identity, time, reason và audit log độc lập.

## 9. Risk register: tách rủi ro gốc, mức còn lại và confidence

### 9.1. Mẫu dữ liệu

| Trường | Ý nghĩa |
|---|---|
| Threat ID, asset/owner | Liên kết kịch bản với người chịu trách nhiệm |
| Asset/data classification | Độ nhạy cảm, criticality, compliance impacts |
| Attack preconditions/path | Điều kiện và luồng để đe dọa xảy ra |
| Inherent impact/likelihood | Mức rủi ro trước khi xét controls |
| Current controls + evidence | Các cơ chế thực sự đang có, hạn của evidence |
| Control effectiveness/confidence | Có test runtime hay chỉ config khai báo? |
| Residual risk | Mức còn lại sau controls được xác minh |
| Action/risk decision | Mitigate, avoid, transfer, accept theo policy |
| Owner, due date, expiry | Trách nhiệm và thời gian kiểm lại |
| Linked controls | Baseline control IDs và test case IDs |
| Review timestamp/approval | Ai đánh giá, trên phiên bản cấu hình nào |

### 9.2. Ví dụ điểm số chỉ để ưu tiên

~~~text
Threat TH-007: Pod API token allows broad list Secrets
Inherent likelihood (1..5): 4
Inherent impact (1..5): 5
Inherent score: 20
Control(s): Namespace RBAC + disable automount where unnecessary
Evidence: RoleBindings diff, can-i policy result, token audience review
Control confidence: medium until verified on exact ServiceAccount
Residual likelihood (example): 2
Residual impact (example): 5
Residual score: 10
Decision: MITIGATE with RBAC PR, due date and retest
~~~

Likelihood×impact là **thang nội bộ minh họa**, không phải công thức NIST/ISO bắt buộc. Không lấy số “10” là an toàn ở mọi môi trường; tính đến distribution, tail risks, exposure và data class. Control effectiveness phải được chứng minh, không tự giảm score vì một Jira ticket đã tạo.

### 9.3. Rủi ro đôi khi không thể chấp nhận bằng điểm trung bình

Một privileged Pod có host root access trong cluster multi-tenant, secret bị lộ hoặc encryption/key governance thiếu có thể bị chính sách tổ chức chặn tuyệt đối, dù phép nhân score “medium”. Define non-negotiable guardrails và escalation thay vì biến số liệu thành giấy phép bỏ kiểm soát.

### 9.4. Confidence là biến quan trọng

Nếu reviewer không có quyền xem CNI global policies, kết luận “namespace đã cô lập” phải ghi `NOT_VERIFIED` hoặc confidence thấp, không tùy tiện hạ residual likelihood. Nếu secret scan có blind spots, ghi phạm vi scanning và tool/database version.

## 10. Threat register: ví dụ có thể kiểm chứng

| ID | Threat statement rút gọn | Ranh giới | Control objective | Kiểm chứng an toàn |
|---|---|---|---|---|
| TH-01 | Image tag mutable bị thay sau staging | Registry→prod | Pin exact digest, approved signer | Read manifests/releases, no push |
| TH-02 | Untrusted CI runner lấy signing credentials | CI→artifact trust | Protected runner, keyless/identity scoping | CI IAM/provenance audit |
| TH-03 | Pod chạy root hoặc privileged và chạm host | Pod→node | Restricted PSS/PSA, seccomp, caps, no hostPath | PodSpec/admission review |
| TH-04 | Token ServiceAccount rộng bị lộ | Pod→API | Least privilege/short-lived audience bound | Authorized RBAC review |
| TH-05 | Tenant A tới DB tenant B | Cross-namespace network | NetPol CNI + app auth | Flow matrix/allowed controls |
| TH-06 | DNS/egress gateway mở exfil path | Pod→external | Egress boundary and logging | Passive flow verdicts |
| TH-07 | Secret lộ qua image layer/env/log | Build/runtime→observer | Secret manager, masking and rotation | Synthetic scans/control review |
| TH-08 | Old CVE scan pass vượt policy freshness | Scanner→promotion | Re-evaluate image digest at gate | Compare DB snapshot timestamps |
| TH-09 | HostNetwork node agent bypass PodNetPol | Pod→host network | Host policies, node controls | Inventory and platform validation |
| TH-10 | Incident telemetry missing after upgrade | Runtime→SIEM | Audit, log pipeline health | Collector heartbeat and data gap check |

### 10.1. Liên kết chéo không được bỏ

Mỗi threat ID liên kết với một hoặc nhiều control IDs và test IDs. Một control `PSA Restricted` có thể hỗ trợ TH-03 nhưng không giải quyết TH-04 (RBAC) hoặc TH-05 (network). Một test YAML lint PASS không thay runtime flow test; cả hai có thể được liên kết cùng control với evidence tier khác nhau.

### 10.2. Điều kiện “đóng” threat

Không xóa threat vì đã được mitigated. Đánh dấu `MITIGATED_VERIFIED` khi control phù hợp được triển khai và kiểm theo version/time/asset scope; sau review tiếp theo nếu architecture đổi có thể trở thành `REOPENED`. Giữ lịch sử immutable/auditable để chứng minh thay đổi rủi ro.

## 11. Chuẩn tham chiếu và chuẩn gia cố nội bộ

### 11.1. Không trộn một chuẩn chung với một lệnh áp cho mọi cluster

- **NIST SP 800-190:** ứng dụng container security ở các giai đoạn image, registry, orchestrator, runtime, host.
- **CIS Docker Benchmark và CIS Kubernetes Benchmark:** tập kiểm có phiên bản, applicability và phân chia manual/automated khác nhau. Cần chọn đúng benchmark/profile/OS/distribution/managed-service scope; không copy commands mù quáng.
- **Kubernetes Pod Security Standards (PSS):** các mức `Privileged`, `Baseline`, `Restricted` với nội dung phụ thuộc version Kubernetes; Pod Security Admission (PSA) có `enforce`, `audit` và `warn`.
- **NIST SP 800-53, SP 800-218 SSDF, NIST CSF 2.0:** governance/control/risk management và secure development context; không cung cấp một Pod YAML duy nhất áp khắp nơi.
- **MITRE ATT&CK for Containers và OWASP Kubernetes guidance:** threat/attack-path vocabulary và hardening examples; không là chứng chỉ kiểm soát.
- **Vendor-specific guides:** EKS/AKS/GKE, OpenShift, Cilium, Calico, containerd, Docker/rootless có settings và shared responsibilities riêng.

### 11.2. Xây bản đồ controls có phiên bản

~~~text
Control ID: K8S-PS-004
Threat IDs: TH-03, TH-09
Objective: No unnecessary privilege or host namespace access
Baseline source/version: Internal Baseline v2 + Kubernetes PSS Restricted v<cluster minor>
Applicable assets: product namespaces excluding documented system exemptions
Expected settings: non-root, seccomp, drop caps, no privilege escalation...
Implementation point: PodSpec, PSA/admission, deployment pipeline
Evidence: rendered PodSpec, namespace labels, dry-run verdict and runtime config
Exception: approved UID/namespace scope and expiry, if any
Responsible owner/reviewer:
Last validated, next due, trigger:
~~~

Không ghi “CIS compliant” nếu mới chạy một script trên một namespace; phải biết đúng benchmark release, điều khoản có/không áp dụng và test evidence theo từng control.

### 11.3. Desired, observed và effective state

| Tầng | Ví dụ | Kết luận |
|---|---|---|
| **Desired** | GitOps đặt `runAsNonRoot: true` | Ý định cấu hình |
| **Observed API** | PodSpec/namespace PSA labels đọc được | Cấu hình mà API đang giữ |
| **Effective runtime** | Container process UID/caps/LSM/NetPol verdict có chứng cứ | Cơ chế thực thi ở điểm liên quan |
| **Outcome** | Privilege escalation attempt bị chặn; traffic deny vẫn bảo vệ allowed flows | Kiểm effectiveness cụ thể |

Không giả định `runAsNonRoot: true` chứng minh host kernel không có privilege escalation vulnerability; container security cần nhiều lớp.

## 12. Version pinning, applicability và chuẩn hóa bằng chứng

### 12.1. Thay version là một thay đổi chính sách

PSS `Restricted` có thể bổ sung/điều chỉnh điều kiện theo Kubernetes release; PSA namespace labels `pod-security.kubernetes.io/enforce-version` có thể pin version cụ thể hoặc dùng `latest` (semantics biến theo cluster upgrade). Với review có thể tái lập, lưu **cluster version và phiên bản PSS đang được đánh giá**, không chỉ từ “restricted”.

### 12.2. Managed cluster không giống kubeadm

Một CIS check về control-plane file permissions/etcd flags có thể do provider chịu trách nhiệm khi dùng managed Kubernetes, khác self-managed cluster. Đánh giá phải ghi `PROVIDER_MANAGED/NOT_APPLICABLE` có cơ sở và bằng chứng shared-responsibility; không chấm FAIL chỉ vì người dùng không ssh được control plane.

### 12.3. Profile, target và evidence ID

~~~text
Benchmark / version / profile:
Kubernetes distribution and minor version:
Node OS/kernel/CRI/CNI:
Target cluster/node/namespace/Pod UID:
Control ID and severity:
Automated/manual/provider-managed classification:
Observed config/reference:
Runtime test outcome and limitations:
Reviewer/approval:
Review time, expiry and evidence retention:
~~~

### 12.4. Evidence freshness phải gắn với sự kiện

Một screenshot `kubectl get nodes` sau lần upgrade trước không xác nhận hiện trạng. Nếu namespace labels hoặc image digest đã đổi, evidence ứng với object cũ phải được đánh dấu stale dù thời gian còn trong “90 ngày” do lịch định kỳ. Evidence validity = **time + matching object/version + no invalidating trigger**, không chỉ số ngày tuổi.

## 13. Baseline secure image build và artifact integrity

### 13.1. Những control cần có

| Control | Mục đích | Review evidence |
|---|---|---|
| Pin base image bằng digest | Tránh drift do mutable tags | Dockerfile build args và resolved OCI digest |
| Multi-stage, minimal runtime image | Giảm compiler/shell/tools không cần thiết | Runtime layers/packages/SBOM |
| Dependency lock/checksum | Hạn uncontrolled package resolution | Lockfile, provenance materials |
| Không ghi Secret vào ARG/ENV/layers | Giảm lộ credentials trong image/history | Dockerfile scan, secret scan, BuildKit policy |
| Build runner least privilege | Giảm build infrastructure compromise | CI IAM, runner isolation, branch protections |
| SBOM SPDX/CycloneDX | Inventory thành phần để theo CVE | Subject binding, generator/coverage |
| Provenance và artifact signing | Kiểm builder/source/subject integrity | Signed statement, allowed signer/issuer |
| Registry immutability/digest pin | Ngăn tag swap giữa test và production | Actual index/manifest digest, registry audit |
| Vulnerability re-evaluation | Nhận CVE mới dù image bytes không đổi | Scanner/DB timestamp, policy verdict |
| Admission/approval | Chặn unverified image trước runtime | Policy engine test, effective PodSpec |

### 13.2. Reference Dockerfile chỉ để review

~~~dockerfile
# SYNTHETIC REFERENCE ONLY — thay base digest bằng digest đã kiểm thực.
# Không build từ placeholder này.
FROM registry.example.invalid/base/minimal@sha256:VERIFIED_DIGEST_PLACEHOLDER
WORKDIR /app
COPY --chown=10001:10001 ./dist/app /app/app
USER 10001:10001
ENTRYPOINT ["/app/app"]
~~~

Mẫu không chứa build secrets và chạy bằng UID non-root. Tuy nhiên `USER 10001` **không thay** runtime Kubernetes `runAsNonRoot`, read-only filesystem, Linux capabilities, seccomp, LSM và container admission. Không thể suy runtime image minimal là an toàn vì không có shell; vẫn cần CVE scans, provenance, behavior/permissions validation.

### 13.3. Cách đánh giá false PASS

Một `trivy image` hay scanner trả “0 critical” chỉ phản ánh coverage và vulnerability DB snapshot hiện có. Không loại trừ app logic bug, credential leak, malicious package không được nhận diện hoặc zero-day. Ghi exact digest, scanner/plugin version, package DB age, test date và exception policy. Nếu cần vá image, tạo digest **mới** và promote lại; không sửa package thủ công trong Pod production.

### 13.4. Không tự chạy script từ Internet để “kiểm an ninh”

Review build pipeline không dùng `curl ... | sh` từ nguồn chưa phê duyệt hoặc chạy scanner privileged ngoài quyền. Với build output có bí mật, không gửi raw image layers/CI logs tới public scanning service. Dùng repository/artifact trust và sandbox thích hợp.

## 14. Baseline Registry, ký image và promotion

### 14.1. Trust boundary của registry

CI có thể push candidate images, nhưng production registry/repo cần write authorization riêng. Release manager/automation được phép quảng bá **chính xác OCI digest đã kiểm**; GitOps dùng `repo@sha256:...` thay vì chỉ tag. Registry TLS/CA, credential scopes và retention phải đúng; không tắt `--tls-verify` để vượt lỗi certificate.

### 14.2. Các câu hỏi review

1. Ai có quyền push/overwrite tags, delete blobs hoặc thay signing keys?
2. Signature có ràng buộc đúng OCI root index hay platform child digest? Có trust roots/identity allowlist không?
3. SBOM/provenance/OCI referrers có được copy cùng image khi registry mirror không?
4. Destination root digest có được đọc lại, child platform descriptors và blobs có đầy đủ không?
5. Một tag được reuse có thể làm staging và prod pull image khác nhau không?
6. Signer bị thu hồi hay CVE mới có chặn promotion sau staging pass không?
7. Rollback digest và signatures/referrers có được giữ khỏi garbage collection không?

### 14.3. Kiểm “cùng digest” không có nghĩa “cùng sự tin cậy”

Content-addressed hash chỉ xác định bytes, không xác định ai xây hoặc artifact có sạch không. Verify signature **và signer authorization**, provenance subject, promotion approvals theo environment và CVE freshness. Một key tự tạo cũng ký được image độc hại; điều quyết định là trust policy độc lập.

### 14.4. Audit trail

~~~text
Release ID / source commit:
CI builder identity:
Root OCI manifest/index digest:
Multi-platform children and blobs:
SBOM signature/provenance subject:
Scanner DB snapshot and risk exceptions:
Destination registry digest and evidence:
Approver/approval scope/expiry:
Production GitOps commit and runtime image IDs:
Last reviewer/next due:
~~~

## 15. Baseline Linux/runtime: bề mặt kernel và đặc quyền

### 15.1. Các thiết lập có tác động lớn

| Baseline objective | Kubernetes/container example | Giới hạn/điều kiện |
|---|---|---|
| Non-root process | `runAsNonRoot: true`, UID nonzero | Image/process runtime UID cần kiểm |
| Không tăng quyền | `allowPrivilegeEscalation: false` | Một số trường hợp privileged/CAP_SYS_ADMIN ảnh hưởng semantics |
| Giảm capabilities | `capabilities.drop: ["ALL"]` | Chỉ add capability cần thiết và được approve |
| Giảm system calls | `seccompProfile.type: RuntimeDefault` | Profile thực phụ thuộc runtime/node; Localhost cần phân phối profile |
| Filesystem immutable tối đa | `readOnlyRootFilesystem: true` | Cần volumes cho scratch và runtime writes |
| Không privileged/host access | `privileged: false`, không hostPID/IPC/Network, hạn hostPath | PSS/PSA version and exceptions |
| LSM confinement | AppArmor/SELinux theo node OS | Không phải cluster nào có cùng LSM; labels/profiles phải tồn tại |
| Giới hạn resources | CPU/memory requests/limits, quotas | Availability/DoS resilience, không phải security sandbox độc lập |
| Node trust boundary | Kernel patching, kubelet/CRI isolation | Pod securityContext không thay host security |
| Rootless/user namespace | Nếu runtime/OS hỗ trợ và phù hợp | Không tự bảo đảm mọi attack path bị chặn |

### 15.2. Linux capabilities không phải “root hoặc non-root” đơn giản

Root process trong container có thể bị giảm capabilities nhưng vẫn có bề mặt nguy hiểm; non-root process có thể được cấp `CAP_NET_ADMIN` hoặc host access nếu policy lỏng. Review **effective UID, capability bounding/permitted/effective sets và privileged flags** theo platform. Không yêu cầu người học chạy `capsh`/`nsenter` ở production để kiểm; dùng sanitized runtime evidence từ Platform.

### 15.3. Seccomp và AppArmor/SELinux độc lập

Seccomp lọc syscalls, AppArmor/SELinux kiểm access theo LSM rules. `RuntimeDefault` không đồng nghĩa một profile AppArmor tùy chỉnh; hệ thống có thể thiếu AppArmor hoặc chạy SELinux. Review phải chỉ rõ profile hỗ trợ bởi node/runtime, chính sách enforcement và cơ chế xử lý false positives. Không chuyển LSM sang permissive để “làm pass test” ngoài change-control.

### 15.4. Read-only rootfs không cấm mọi ghi dữ liệu

`readOnlyRootFilesystem: true` chặn ghi phần root filesystem được mount read-only, nhưng ứng dụng vẫn có thể ghi vào volume/PVC/emptyDir theo quyền. Một container compromise có thể sửa DB hoặc exfil qua network; vẫn cần least-privilege storage, data authorization, egress segmentation và runtime monitoring.

## 16. Pod Security Standards và Pod Security Admission

### 16.1. Ba mức và ba chế độ

| Khái niệm | Ý nghĩa | Rà soát |
|---|---|---|
| PSS `Privileged` | Ít hạn chế nhất | Chỉ cho trường hợp rất đặc biệt có phê duyệt |
| PSS `Baseline` | Ngăn các cấu hình đặc biệt nguy hiểm phổ biến | Cần xem có đủ cho loại workload/data không |
| PSS `Restricted` | Gia cố nghiêm hơn theo security best practices | Không tự bảo đảm app/cấp quyền/network an toàn |
| PSA `enforce` | API admission có thể từ chối Pod vi phạm | Có policy/version đúng namespace, exemptions? |
| PSA `audit` | Ghi audit annotations cho vi phạm theo cấu hình | Không tự chặn admission |
| PSA `warn` | Cảnh báo cho request vi phạm | Không tự chặn admission |

**PSA không là một runtime enforcer cho Pods đã chạy:** việc đổi namespace label có thể kiểm các controller templates/requests nhưng không tự evict hoặc sửa các Pods cũ. Đánh giá cả **hiện trạng Pods** và **admission requests mới**, kể cả PodTemplate của controller, Job, CronJob, static pods và exemptions theo chính sách.

### 16.2. Mẫu namespace labels chỉ để review

~~~yaml
# REVIEW ONLY, không apply lên production hay kube-system.
apiVersion: v1
kind: Namespace
metadata:
  name: security-review-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: v1.31
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: v1.31
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: v1.31
~~~

`v1.31` chỉ là **ví dụ version đã chọn**, không phải đề xuất áp dụng mọi cluster vào năm hiện tại; nếu cluster version không phù hợp, chọn policy/version theo version support chính thức. Nếu dùng `latest`, behavior có thể đổi khi cluster nâng cấp; ghi rõ quyết định và regression.

### 16.3. Exemptions nguy hiểm

PSA có thể cấu hình exemptions cho namespaces, usernames và RuntimeClasses ở admission plugin. Một exemption cho identity dùng bởi controller hoặc namespace rộng có thể bypass guardrails, cần audit effective scope. Không chỉ nhìn namespace labels và kết luận mọi Pod bị enforce Restricted.

### 16.4. PSS không thay network/registry policy

Một Pod Restricted vẫn có thể truy cập Secrets qua RBAC hoặc gọi Internet nếu không có network controls. PSS không kiểm signature/SBOM/CI provenance và không đảm bảo business logic. Dùng control mapping, không lấy một chữ “Restricted” làm dấu hoàn thành mọi mối đe dọa.

## 17. Pod manifest mẫu và cách review đúng phạm vi

### 17.1. Mẫu Pod hardened chỉ để đánh giá

~~~yaml
# TRAINING FIXTURE ONLY: image digest toàn 'a' là giả, image không tồn tại.
# Không triển khai; chỉ dùng cho static review hoặc API server dry-run
# trên namespace lab đã được cấp phép nếu policy cho phép.
apiVersion: v1
kind: Pod
metadata:
  name: hardened-review-example
  namespace: security-review-lab
  labels:
    app: review-example
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/training/app@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
      imagePullPolicy: IfNotPresent
      ports:
        - containerPort: 8080
          name: http
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 100m
          memory: 128Mi
        limits:
          cpu: "500m"
          memory: 256Mi
      volumeMounts:
        - name: scratch
          mountPath: /tmp
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 64Mi
~~~

Mẫu minh họa nhiều yêu cầu của PSS Restricted nhưng **không phải chứng nhận PSS Restricted**: Kubernetes PSS versions, OS-specific controls, init/ephemeral containers, volume types và runtime behaviors cần kiểm đầy đủ theo tài liệu tương ứng. Image digest là fixture và private registry không tồn tại; Pod không được dùng làm deployment thật. `emptyDir` cho phép ghi ở `/tmp` và cần giới hạn theo application workload. Resource limits giúp hạn DoS nhưng cần SLO/availability review.

### 17.2. Checklist review theo PodSpec thực

1. Đọc **effective** PodSpec sau admission/mutating webhooks, không chỉ Helm values.
2. Kiểm cả `containers[]`, `initContainers[]` và `ephemeralContainers[]` (khi hiện diện).
3. Tách Pod-level và container-level `securityContext`; container-level fields có thể override những phần cho phép override.
4. Xem ServiceAccount, token automount, host namespace flags, hostPath/PVC/Secret mounts, capabilities, seccomp/LSM profiles.
5. Ghi rõ owner, namespace labels, PSA version, exemptions và control ID.
6. Nếu Pod đã có trước khi policy enforce, kiểm trạng thái running riêng; PSA không retroactively evict.
7. Dùng authorized runtime telemetry nếu cần chứng minh effective UID/privileges; không đo bằng image spec đơn thuần.

### 17.3. Không dùng default settings làm sự thật tuyệt đối

Docker/Kubernetes/CRI defaults khác nhau theo release và node OS. Nếu `seccompProfile` không được khai báo, runtime có thể dùng default khác; review cần kiểm cluster/runtime configuration thực và baseline, không nói “mặc định luôn RuntimeDefault” trên mọi platform.

## 18. RBAC, ServiceAccount và workload identity

### 18.1. Từ threat model tới control

Nếu một Pod bị RCE, quyền Kubernetes API của ServiceAccount quyết định khả năng lateral movement/data read. Một role cho phép `list secrets` trong namespace sản phẩm có thể không tương thích risk appetite, nhất là nếu app không dùng K8s API. Tách runtime identity khỏi deployer/CI identity và tránh reuse một ServiceAccount đặc quyền cho nhiều apps.

### 18.2. Kiểm gì trong review

| Kiểm soát | Evidence cần | Lỗi điển hình |
|---|---|---|
| Dedicated ServiceAccount | PodSpec, SA name, owner | Mọi Pod dùng `default` |
| Token automount khi cần thiết | `automountServiceAccountToken`, app API use | Pod không cần API nhưng token luôn mount |
| Short-lived bound token | Projected tokens/audience/expiration | Legacy long-lived token không scope |
| Least-privilege RBAC | Roles/RoleBindings/ClusterRoles/ClusterRoleBindings | `cluster-admin` hoặc secrets wildcard |
| Cloud IAM/workload identity | SA→IAM mapping, policy logs | Shared static cloud access key trong Secret |
| Access review | Last-used/effective rights, expiry | Principal nghỉ việc/retired namespace còn quyền |
| Admission governance | Quyền patch Pod/Deployment/labels | App owner bỏ quarantine labels |

### 18.3. `kubectl auth can-i` là kiểm quyền được phép, không là pentest

~~~bash
# READ-ONLY AUTHORIZATION QUERY — only on an authorized lab cluster.
kubectl config current-context
kubectl -n security-review-lab auth can-i get pods
kubectl -n security-review-lab auth can-i list secrets

# Impersonation is permitted only if reviewer is explicitly authorized:
# kubectl -n security-review-lab auth can-i list secrets \
#   --as=system:serviceaccount:security-review-lab:sample-app
~~~

`kubectl auth can-i` trả lời có/không theo authorization rules cho principal đang được kiểm và hoàn cảnh request; nó không đọc nội dung `Secret`. Impersonation thường cần quyền riêng; không dùng `--as` để giả mạo identity không được cấp phép. Câu trả lời `no` đối với một verb chưa chứng minh hết quyền cấp qua external IAM/backend APIs.

### 18.4. Secrets bị lộ không được “thu hồi” chỉ bằng xóa Pod

Token/API key đã copy có thể còn hợp lệ từ host khác. Bài toán đòi revoke/rotate tại issuer, invalidate sessions, kiểm audit downstream và remove excess permissions; Pod isolation chỉ giảm một số network paths. Đưa identity exposure vào threat register và IR runbook, không chỉ Pod hardening spreadsheet.

## 19. Quản trị Secrets, KMS và dữ liệu

### 19.1. Phân biệt storage, delivery và authorization

Kubernetes Secret là object có cách truyền/mount và RBAC riêng; **base64 không phải encryption**. Cấu hình encryption at rest cho etcd, KMS/provider key management, access logging và backup/restore phải được review. Secret lưu qua external secrets provider không mặc định an toàn: cần review external credential permissions, CSI driver/sidecar exposure, network path và rotation.

### 19.2. Các câu hỏi buộc cập nhật threat model

- App có từ chỗ không cần secret trở thành cần DB password/registry token?
- Secret được mount volume hay env? Có được in vào process env/log/crash dumps?
- Token được tự động mount hay projected theo `audience`/`expirationSeconds`?
- Secret/credential có bị shared giữa dev/staging/prod hoặc tenants?
- Quy trình revoke/rotate có chạy được khi một Pod/node bị compromise?
- KMS issuer/region, network path, TLS, IAM owner và audit có thay đổi?
- Snapshot/PVC/backups có chứa secrets và retention/identity access tương ứng?

### 19.3. Không dump Secrets để lấy bằng chứng

Tránh `kubectl get secret -o yaml` trong report học viên vì giá trị base64 có thể decode. Ghi metadata như Secret name/UID, type, age, RBAC và access logs đã redacted; nội dung secret được xử lý theo luồng IR có quyền và encryption. Tương tự không in toàn bộ Docker `inspect Config.Env` vào ticket.

### 19.4. Kiểm effectiveness

Một Secret rotation ticket đã đóng **không chứng minh key cũ bị thu hồi**. Cần issuer-side revocation result, negative authorization checks trong phạm vi test, application reload/rollout và downstream service logs. Khi không thể test live, ghi `CONTROL_CONFIGURED, EFFECTIVENESS_UNVERIFIED` thay vì “secret safe”.

## 20. Network segmentation và egress governance

### 20.1. NetworkPolicy chuẩn là additive allow

Kubernetes `networking.k8s.io/v1/NetworkPolicy` tạo isolation theo ingress/egress đối với matching Pods; các allow rules từ nhiều policies **hợp lại**. Không có deny precedence trong NetworkPolicy chuẩn. Vì vậy một policy `egress: []` **không ghi đè** một policy allow-all egress khác chọn cùng Pod. CNI plugin phải hỗ trợ enforcement; API object tồn tại không đủ.

### 20.2. Mẫu default-deny chỉ để review

~~~yaml
# DANGEROUS TO APPLY to existing workloads; REVIEW/DRY-RUN ONLY.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: review-default-deny
  namespace: security-review-lab
spec:
  podSelector: {}
  policyTypes: [Ingress, Egress]
  ingress: []
  egress: []
~~~

`podSelector: {}` chọn toàn bộ Pods trong namespace policy. Nếu CNI thực thi và không có matching allow khác, một Pod có thể mất DNS/DB/network service; do đó đừng apply lên production hoặc namespace hệ thống. Dù policy được server dry-run chấp nhận, điều đó **không** chứng minh packet drop.

### 20.3. Những đường phụ cần review

- DNS/CoreDNS/NodeLocal DNSCache; UDP/TCP 53, alternate resolvers/DoH.
- Service ClusterIP vs actual backend Pod IP, SNAT/NAT/kube-proxy hoặc eBPF routing.
- Direct Pod IP, cross-namespace east-west traffic, egress gateway/proxy.
- Dual-stack IPv4/IPv6, secondary interfaces/Multus.
- `hostNetwork` workloads, kubelet/node-to-Pod traffic và host firewall.
- Service mesh L7 authorization/mTLS so với NetworkPolicy L3/L4.
- Connections đã mở trước policy change (conntrack), flow sampling và telemetry gaps.

### 20.4. Threat test phải có positive control

Ví dụ yêu cầu DENY frontend→DB 5432 và ALLOW API→DB 5432. Nếu cả hai timeout do DB listener tắt thì kết luận `INCONCLUSIVE`, không phải network DENY PASS. Cần kiểm đúng CNI policy IDs/verdicts, controlled targets, existing/new connections và service availability. Không dùng C2 thật hoặc scan tenants không thuộc quyền.

## 21. Node, control plane, CI và trách nhiệm nhà cung cấp

### 21.1. Node baseline

Kubelet/CRI/containerd, host OS/kernel, host filesystem/socket permissions, LSM, audit/log shipping, patch SLA, control-plane/node network paths, cloud IAM identities và image/runtime caches đều ảnh hưởng mức cô lập. Một privileged DaemonSet có thể cần cho CNI/CSI/security agent nhưng phải được review dưới exception chính xác, không coi mọi DaemonSet privileged là hợp lệ.

### 21.2. Privileged node agents và scope

Các node agents có hostPath/kubelet/CRI sockets cần phê duyệt theo vendor/namespace/ServiceAccount/image digest, mục đích, kernel APIs, read-only mounts khi có thể và rollback. Không cho một app team mượn `/var/run/docker.sock` hoặc `/run/containerd/containerd.sock` để “debug security” vì quyền host rất cao.

### 21.3. Managed control plane

Nếu provider quản lý API server/etcd, doanh nghiệp vẫn có trách nhiệm RBAC, webhook policies, workload admission, KMS configuration theo service, networking/security groups, monitoring và credential/IAM. Review ghi provider evidence hoặc trách nhiệm không quan sát được, không dựng bằng chứng giả kiểu `etcd flags checked`.

### 21.4. Upgrade = trigger review

Thay Kubernetes minor version, node image, CRI, CNI hoặc cloud service version có thể đổi PSS defaults, APIs, image pull behavior, policy enforcement, seccomp/LSM availability và audit semantics. Lưu pre/post config+runtime test matrix và rollback; không coi “upgrade green” là chứng minh tất cả controls vẫn hiệu quả.

## 22. Observability, SIEM và incident-response readiness

### 22.1. Các nguồn evidence

| Nguồn | Có thể chứng minh | Khoảng trống |
|---|---|---|
| Kubernetes API audit | Ai gọi resource/verb/object, thời điểm và kết quả API | Không cho biết packet được CNI drop |
| Admission policy verdicts | Pod/image request được accept/deny/warn | Pod cũ có thể vẫn chạy; runtime khác |
| CNI/egress gateway flow logs | Luồng, policy hit, allow/drop theo khả năng plugin | Sampling/drop, NAT, host bypass |
| Runtime syscall/process alerts | Process/capability/sensitive host activity | Missing sensors, encrypted/data context |
| Registry/CI provenance logs | Build/source/artifact signer và promotion | Không chứng minh workload không lỗi |
| Cloud IAM/KMS audit | Ai dùng token/key, allowed/denied API | Token dùng từ nơi khác khó map về Pod |
| App/database logs | Business operations và authorization outcomes | Không tự chứng minh host/kernel an toàn |

### 22.2. Coverage quan trọng hơn số lượng alerts

Một dashboard nhiều alerts không thay thế kiểm rằng critical Pods/nodes có log collectors hoạt động, timestamps đồng bộ, audit policy đủ events và retention đáp ứng incident response. Nếu sensor lỗi sau upgrade, đánh dấu `EVIDENCE_GAP`; không hạ risk vì “không phát hiện thêm”.

### 22.3. Evidence privacy và bảo quản

Không thu raw process env, JWT, payment payload hay customer records chỉ để hoàn thiện checklist. Khi cần forensic, dùng approved scope, encryption, ACL, retention, timestamp và hash/custody. Một SHA-256 của log sau khi thu chứng minh tính toàn vẹn **từ lúc thu** nếu hash record đáng tin, không bảo đảm log trước đó chưa bị chỉnh sửa.

### 22.4. IR drill là phép thử của governance

Tabletop: Pod bị phát hiện tạo outbound connection trái policy; ai có quyền áp containment, ai lưu evidence, token nào cần revoke, controller có tạo lại image bị nhiễm không? Nếu nhóm không biết owner của CNI/registry/admission hoặc không có rollback plan, hardening controls chưa sẵn sàng vận hành.

## 23. Thiết kế evidence: liên kết version và mức độ chứng minh

### 23.1. Evidence envelope

~~~text
Evidence ID: EVD-K8S-001
Control ID: K8S-PS-004
Threat ID: TH-03
Asset ID and immutable object UID/digest:
Environment / cluster / namespace:
Policy baseline revision:
Kubernetes/CRI/CNI/OS version:
Collection method and authorization:
Collected at UTC / retention and storage:
Observed configuration:
Runtime/negative/positive test verdict:
Known blind spots:
Result: CONFIG_PASS / VERIFIED / FAIL / INCONCLUSIVE / NOT_EXECUTED
Reviewer/owner and expiry:
Invalidating events:
~~~

### 23.2. Mức bằng chứng

| Tầng | Ví dụ | Kết luận hợp lệ |
|---|---|---|
| E0 — tài liệu | SOP nói cần Restricted PSS | `POLICY_DOCUMENTED` |
| E1 — cấu hình tĩnh | Rendered Deployment có fields gia cố | `DESIRED_CONFIG_PASS` |
| E2 — API/admission | Namespace PSA labels, dry-run request verdict | `API_POLICY_CHECKED` |
| E3 — runtime dataplane | PodSpec/runtime profile/flow verdict/test có quyền | `CONTROL_EFFECTIVE_FOR_TEST_SCOPE` |
| E4 — vận hành liên tục | Drift monitoring, incident test và SLO regression | `ONGOING_ASSURANCE_WITH_GAPS` |

Đây là **thang nội bộ minh họa**, không phải một chuẩn chứng nhận. Không tự động suy E3/E4 cho mọi sản phẩm khi chỉ có E1. Một container image signature valid cũng không cho quyền deploy nếu signer chưa được phê duyệt.

### 23.3. Evidence expiry theo event và thời gian

~~~text
valid = time_window_ok
        AND asset_identity_unchanged
        AND policy_revision_unchanged
        AND platform_semantics_unchanged
        AND no_open_invalidation_event
~~~

Một chứng cứ có thể mất hiệu lực ngay sau khi Pod đổi UID/image digest, CNI upgrade, namespace label thay hoặc trust root bị revoke—không chờ đủ 90 ngày. Với baseline document, cập nhật version và kiểm các controls bị ảnh hưởng.

### 23.4. Phân biệt thiếu bằng chứng và vi phạm thật

`NOT_VERIFIED` nghĩa chưa đủ dữ liệu; `FAIL` nghĩa chứng cứ đáng tin cho thấy sai kỳ vọng; `NOT_APPLICABLE` cần lý do scope rõ; `EXEMPTED` cần approval và expiry; `PASS` chỉ trong phạm vi test. Dashboard không nên gộp tất cả trạng thái khác FAIL thành PASS.

## 24. Quản trị ngoại lệ: không biến “tạm thời” thành vĩnh viễn

### 24.1. Ví dụ cần exception

Một DaemonSet của CNI cần privileged/host access để cài dataplane. Việc này có thể được chấp nhận trong `kube-system` theo vendor guidance, nhưng phải giới hạn image digest/ServiceAccount/namespace/node, hardening thay thế, supply-chain trust, monitoring và thời hạn review. Không dùng exception chung “all system namespaces” để bao che workloads không liên quan.

### 24.2. Schema tối thiểu

~~~text
Exception ID:
Exact control and benchmark version:
Asset UID / namespace / component image digest:
Business function requiring deviation:
Threat scenario and residual risk:
Compensating controls and validation:
Requested-by and independent approver:
Start time / expiration:
Conditions that immediately revoke:
Remediation plan and due date:
Reassessment cadence:
Evidence/ticket and audit link:
~~~

### 24.3. Các tình huống không thể xin ngoại lệ tự động

Không dùng quy trình tự approve để bỏ audit, tắt admission, cho secrets không mã hóa hoặc chặn alert cho production trên diện rộng. Mỗi tổ chức có non-negotiable guardrails; khi mức rủi ro vượt thẩm quyền approver, phải escalate thay vì “giảm điểm risk” trong spreadsheet.

### 24.4. “Compensating control” cần kiểm hiệu lực

Ví dụ app chưa thể chạy read-only rootfs vì cần ghi temporary files: giải pháp là thiết kế `emptyDir` giới hạn và least privilege mount nếu phù hợp, có backlog sửa app, không chỉ đánh dấu “monitoring in place”. Một compensating NetworkPolicy muốn giảm lateral movement cần kiểm CNI thực thi và rule union, không chỉ YAML.

### 24.5. Exception hết hạn khi nào?

Hết hạn do **thời gian** hoặc **event**: CVE mới, ownership đổi, image digest đổi, PSS version mới, network trust boundary mở rộng, evidence mất, approval revoked. Hệ thống governance phải phát hiện sớm, tạo escalation và ngăn release theo chính sách, không lặng lẽ gia hạn tự động.

## 25. Remediation planning: ưu tiên rủi ro và khả năng triển khai

### 25.1. Lập kế hoạch thay vì chỉ sinh cảnh báo

| Finding | Phạm vi | Thao tác khắc phục | Verification | Rủi ro triển khai |
|---|---|---|---|---|
| Image tag-only ở prod | Deployment/release | Build/promote approved `@digest` | Registry digest, admission, PodSpec | Registry/pull availability |
| Unnecessary root/privileged | Pod/DaemonSet | Non-root, least caps, PSS, profile | Admission + runtime permissions | App có thể fail startup |
| SA list Secrets quá rộng | RBAC/identity | Dedicated SA và scope verbs/resources | Authorized RBAC diff/can-i | App có thể cần quyền API |
| Egress allow-all | NetPol/CNI | Segment theo destinations/identities | Positive+negative flow matrix | DNS/DB/SLO bị cắt |
| Secret hardcoded trong image | Build/runtime | Rotate, rebuild, secret manager | Secret source/issuer audit | Credential rollout |
| CVE critical trong image | Supply chain | Patch dependency/base, rebuild new digest | New SBOM/scan/provenance | Compatibility regression |
| Missing runtime logs | Node/workloads | Repair collector and retention | Heartbeat/test events | Log volume/perf |

### 25.2. Priority không chỉ là CVSS

Một CVE có severity cao nhưng code path không reachable có risk khác exploit đang được sử dụng trong Internet-exposed workload. Dùng exploit intelligence, exposure, privileges, data class, business criticality, compensating controls, confidence, patch feasibility và SLA. CVSS/EPSS là inputs, không thay quyết định governance.

### 25.3. Remediation evidence phải khớp artifact mới

Khi sửa Dockerfile/base image/Pod template, Pod UID, image digest hoặc deployment revision có thể thay. Không dùng scan/review cũ như bằng chứng cho artifact mới nếu subject khác. Tạo new signed SBOM/provenance, retest policies và link old/new findings.

### 25.4. Milestone quản trị

~~~text
Finding identified and triaged:
Risk owner and deadline assigned:
Remediation PR and test plan:
Dry-run/CI/static validation:
Approved canary/test-cluster rollout:
Positive+negative security and availability evidence:
Production change approval:
Observed runtime state and release digest:
Residual risk/exception updated:
Finding closed with evidence, not with “PR merged” alone:
~~~

## 26. Runbook tổ chức buổi review định kỳ

### 26.1. Trước review

1. Chốt service/cluster/tenant scope, business owner, reviewers, asset IDs, data classes và period.
2. Xuất **metadata được phân quyền**: workloads/images, policy revisions, namespace PSA labels, RBAC/identities, approved exceptions, CI/registry signature status, last CNI/runtime validation.
3. So DFD cũ với architecture changes: new ingress, egress, sidecar, node pool, CI builder, KMS provider.
4. Nêu những evidence không thể thu, shared responsibility gaps và invalidation triggers.
5. Mang findings/CVEs/IR incidents từ kỳ trước và trạng thái remediation.

### 26.2. Trong review

1. Xác minh điều gì đã thay đổi kể từ snapshot trước và ai approve.
2. Duyệt trust boundaries theo data flow, cập nhật entry points/attack preconditions.
3. Đánh giá lại STRIDE threats và phát hiện attack paths mới.
4. Map threat IDs→control IDs→exact versions/applicability.
5. Phân loại controls: `VERIFIED/CONFIG_ONLY/FAIL/INCONCLUSIVE/EXEMPTED/N/A`.
6. Ưu tiên residual risk theo asset criticality và exploitability; gán owner/due date.
7. Quyết định exceptions mới/gia hạn có compensating controls và expiry.
8. Approve/HOLD với chữ ký và ghi review version; không tự tạo trạng thái giả.

### 26.3. Sau review

- Đưa remediation tickets/PRs vào sprint/operational backlog với acceptance criteria có thể test.
- Lưu threat register, DFD, baseline revision, evidence references và decision/audit.
- Cập nhật CI/admission/drift monitoring cho những controls đã thay đổi.
- Lập lịch next periodic review và event-driven triggers.
- Chuyển threat nghi đang active cho SOC/IR ngay; không chờ kết luận committee.

### 26.4. Mẫu quyết định

~~~text
Decision: APPROVED_WITH_CONDITIONS
Scope: payments-api and dependent worker services
Review baseline: INTERNAL-CONTAINER-SEC-v2.3
Major change: service mesh egress gateway introduced
Threats reopened: TH-05, TH-06
Verified: image digest pinning, Restricted admission, CI signer
Not verified: multi-zone egress enforcement after CNI change
Risk owner: assigned Platform + Security approvers
Action: test matrix, approval required before production exposure
Exception: none or explicit expiry
Next review: policy-defined date OR any invalidating trigger
~~~

## 27. Runbook: review sau incident hoặc exploit mới

### 27.1. Đầu vào

SOC thấy một Pod gửi egress bất thường và token ServiceAccount có thể đã bị lộ. Incident team cô lập Pod theo approved procedure. Review governance cần phân biệt **đối phó sự cố tức thời** với **cải tiến mô hình đe dọa/hardening lâu dài**.

### 27.2. Các bước

1. Ghi incident ID, timeline, affected Pods/UIDs/image digests, nodes, data/tenant scope và evidence retention.
2. Đánh giá threat assumptions sai: token automount, allow-all egress, overly broad SA RBAC, missing runtime alerts.
3. Kiểm root cause và containment thực tế: CNI policy union, established network sessions, secrets issuer-side revoke, controller recreation.
4. Mở lại tất cả threat IDs/control IDs chịu ảnh hưởng, không chỉ threat xuất phát alert.
5. Cập nhật DFD, token/egress path và data classification nếu phát hiện trust boundary mới.
6. Xác định preventive/detective/response controls nào FAIL và vì sao CI/periodic review trước đó không nhận ra.
7. Đưa tasks vào baseline/CI/admission, dashboard và IR playbooks; test trước thay đổi production.
8. Thu hồi exceptions không còn hợp lệ, risk approve mới có thời hạn, lưu audit.
9. Chốt điều kiện kiểm lại, không tuyên bố threat closed khi chỉ dừng alert.

### 27.3. Mối liên hệ với Pod deletion

Xóa Pod để chặn sự cố có thể làm mất volatile evidence và ReplicaSet có thể tạo lại từ image digest nguy hiểm. Đối với governance, cần đánh giá release admission/registry block, credential rotation, Pod/network isolation và node trust; đừng lấy thao tác `kubectl delete pod` làm bằng chứng eradication.

### 27.4. Không tạo bài lab IR ngoài quyền

Tài liệu chỉ mô phỏng playbook; không chạy Docker stop/kill, node drain, NetworkPolicy quarantine trên production để “thu evidence”. Trong sự cố thật, authorized incident commander quyết định mức cô lập và forensic priorities.

## 28. Anti-patterns: dấu tích xanh nhưng thiếu bảo mật thật

| Anti-pattern | Vì sao sai | Cách sửa |
|---|---|---|
| “CIS 100%” không ghi version/profile | Controls có thể không áp dụng hoặc đã đổi | Versioned applicability + evidence per control |
| Dashboard tự đánh PASS nếu data missing | Không có evidence thành bằng chứng tuân thủ | `INCONCLUSIVE/NOT_EXECUTED` rõ |
| Review một lần vào đầu dự án | Kiến trúc và exploit landscape thay đổi | Cadence + event-driven triggers |
| Container `USER 10001` nên mặc định an toàn | Node/hostPath/caps/LSM/SA vẫn rủi ro | Defense-in-depth runtime |
| Namespace có Restricted `warn` | Warn không chặn Pod requests | Enforce tùy scope, audit, exceptions |
| NetworkPolicy “deny-all” đã apply | Existing allow union/CNI support không chắc | Data-plane negative+positive tests |
| Scan image từ một `:latest` | Tag có thể đổi và scanner DB stale | Pin digest, signed evidence, freshness |
| Signing key tồn tại = signer trusted | Unauthorized signer cũng tạo valid signature | Identity allowlist và promotion approval |
| Xóa `Secret` nghĩa token vô hiệu | Token đã copy vẫn dùng được | Revoke/rotate tại issuer/backends |
| Bỏ tất cả false-positive alerts | Có thể mất sensor/coverage | Tune/monitor evidence gaps có owner |
| Risk acceptance không hết hạn | Ngoại lệ thành policy thực tế không được review | Scope + expiry + revalidation |
| “PR merged” = remediation complete | Admission/runtime/rollback có thể fail | Effective-state verification |
| Test một API path rồi đóng STRIDE threat | Attacker có paths khác | Boundary-aware attack graph |
| Review chỉ của Security | Platform/App/Data owner không xác nhận dependencies | Joint review với RACI |
| Thay control để compliance report xanh | Control có thể mở access/vulnerabilities | Independent approval và intended-risk validation |

## 29. KPI/KRI và báo cáo có thể chống “tô xanh”

### 29.1. Gợi ý chỉ số

| Chỉ số | Định nghĩa ví dụ | Lưu ý |
|---|---|---|
| Threat coverage | % critical flows có threat IDs và owners | Không lấy số lượng threats làm chất lượng |
| Evidence coverage | % mandatory controls có E2/E3 evidence đúng hạn | Báo riêng no-access/provider-managed |
| Drift frequency | Số thay đổi unauthorized theo asset/time | Quyền theo team/criticality |
| Exception overdue | # ngoại lệ quá hạn chưa review | Đừng tự gia hạn |
| Security remediation lead time | P50/P90 ngày từ finding→verified fix | Tách theo severity và nguồn |
| Critical image freshness | % running digests được scan DB snapshot đạt policy | Include sidecars/init images |
| PSA enforcement coverage | % eligible namespaces đúng enforce/version | Không bỏ exemptions khỏi mẫu số mù quáng |
| Runtime least privilege | % workloads không privileged, seccomp/caps đúng | Must consider legitimate system agents |
| Network test coverage | % mandatory deny+allow flow cases verified | Không dùng YAML lint thay dataplane |
| IR readiness | % scenarios có runbook owner và drill evidence | Không chỉ document exists |

Các số này là **định nghĩa nội bộ đề xuất**, không phải Prometheus metric names chuẩn. Cần định nghĩa denominators, sampling và telemetry completeness rõ; tỉ lệ PASS có thể tăng giả tạo nếu loại mọi workload không có quyền quan sát.

### 29.2. Rủi ro của điểm trung bình

“90% controls PASS” có thể che giấu 10% FAIL gồm registry signing key hoặc privileged container trên node chứa PII. Báo cáo cần hiển thị **high-consequence failures** riêng và ưu tiên non-negotiable controls, không chỉ tổng phần trăm.

### 29.3. Không biến governance thành công việc chép bảng

Mỗi meeting phải tạo **thay đổi tri thức hoặc quyết định**: threat mới, assumption được xác nhận/bác bỏ, evidence gap, exception, control update, remediation hoặc “no material change” có bằng chứng. Họp không có owner/date/evidence không chứng minh review đã xảy ra.

### 29.4. Dashboard có audit trail

Giữ baseline version, scope, automation/scanner versions, timestamps, control owners, approved changes và prior results. Một script lint không được tự tăng compliance status khi test run bị skip. Mọi change scope/definition phải có phiên bản để so trend.

## 30. Quy tắc thực hành an toàn và giới hạn của lab

### 30.1. Hình thức

Labs **A–H** sử dụng Python 3 standard library, chỉ xử lý dictionaries/bytes giả **trong bộ nhớ**, không mở kết nối mạng, không truy cập Docker daemon, không đọc Secrets hay file ngoài. Lab **I** review YAML trên giấy, lab **J** là Kubernetes metadata chỉ đọc trên namespace lab có quyền, lab **K** là server-side dry-run có điều kiện, lab **L** là tabletop threat-model review. Không cần cluster để học phần cốt lõi.

### 30.2. Không được làm

- Không apply PSA/NetworkPolicy/RoleBinding/quarantine vào namespace production hoặc `kube-system`.
- Không dùng privileged Pod, hostPID/hostNetwork, `NET_ADMIN`, hostPath mount hoặc Docker/CRI socket để kiểm lab.
- Không xem hoặc in raw Secret data, ServiceAccount JWT, KMS private key, CI signing key, registry password.
- Không tạo traffic đến Internet/C2 thật, scan tenant hoặc thử privilege escalation trên workloads ngoài quyền.
- Không chạy `kubectl drain`, `cordon`, `scale`, `delete --all`, `docker stop/kill` để “chứng minh hardening”.
- Không tắt audit/CNI/PSA admission hoặc hạ TLS verification để làm giả PASS.
- Không yêu cầu kubeconfig cluster-admin hoặc quyền sửa production vì lab.
- Không chạy Gradle/Python test ngoài yêu cầu worker; code dưới đây là **nội dung học**, không được thực thi ở lượt viết này.

### 30.3. Trạng thái kết quả

Mỗi bài nộp ghi `PASS`/`FAIL`/`INCONCLUSIVE`/`NOT_EXECUTED`/`NOT_APPLICABLE`, lý do và phạm vi evidence. Python fixture chỉ xác minh **logic mô phỏng**, không là chứng nhận security posture thực. Nếu không có Kubernetes test context được cấp quyền, bỏ Lab J/K ở trạng thái `NOT_EXECUTED`; đây là lựa chọn đúng, không phải thiếu cố gắng.

### 30.4. Vệ sinh bằng chứng

Dùng example.invalid, fake Pod UIDs, image digests giả và sanitized artifacts. Không trộn dữ liệu thực của tổ chức với tài liệu lớp học, không gửi logs/credentials lên Internet và không làm thay đổi trạng thái host/cluster. Cuối lab Python chỉ có outputs trong terminal; không cần tạo/xóa project files.

## 31. Lab A — Phát hiện delta kiến trúc làm mất hiệu lực threat model

### 31.1. Mục tiêu

So inventory `before/after` để tạo danh sách triggers. Bài chỉ dùng Python dictionaries/sets, không gọi Kubernetes API. Mỗi delta nên dẫn đến review cụ thể, không tự quy mọi thay đổi là compromise.

~~~python
# Python 3 standard library, SYNTHETIC inventory only.
before = {
    "clusterVersion": "v1.31",
    "cni": "network-plugin-v1",
    "workloads": {"frontend", "payments-api", "payments-db"},
    "externalRoutes": {"gateway/payments"},
    "secretsProvider": "internal-kms-v1",
    "namespaces": {"web", "payments", "data"},
}
after = {
    "clusterVersion": "v1.32",
    "cni": "network-plugin-v2",
    "workloads": {"frontend", "payments-api", "payments-db", "telemetry-sidecar"},
    "externalRoutes": {"gateway/payments", "gateway/payments-admin"},
    "secretsProvider": "internal-kms-v1",
    "namespaces": {"web", "payments", "data"},
}

def inventory_changes(old, new):
    events = []
    if old["clusterVersion"] != new["clusterVersion"]:
        events.append("K8S_UPGRADE")
    if old["cni"] != new["cni"]:
        events.append("CNI_UPGRADE")
    if old["secretsProvider"] != new["secretsProvider"]:
        events.append("SECRET_PROVIDER_CHANGE")
    for item in sorted(new["workloads"] - old["workloads"]):
        events.append("NEW_WORKLOAD:" + item)
    for item in sorted(new["externalRoutes"] - old["externalRoutes"]):
        events.append("NEW_EXTERNAL_ROUTE:" + item)
    for item in sorted(old["workloads"] - new["workloads"]):
        events.append("REMOVED_WORKLOAD:" + item)
    return events

events = inventory_changes(before, after)
assert events == [
    "K8S_UPGRADE",
    "CNI_UPGRADE",
    "NEW_WORKLOAD:telemetry-sidecar",
    "NEW_EXTERNAL_ROUTE:gateway/payments-admin",
]
print("LAB_A_PASS_ARCHITECTURE_DELTA", events)
~~~

### 31.2. Phân tích

`K8S_UPGRADE` kích hoạt review PSS/PSA version, APIs và admission behavior. `CNI_UPGRADE` kích hoạt regression NetworkPolicy, DNS/NAT/IPv6 và flow telemetry. Sidecar mới kích hoạt image digest, signature, RBAC, network/host mount review; admin ingress mới kích hoạt auth/data exposure. Một job so diff không chứng minh những đường mới an toàn.

### 31.3. Mở rộng

Nếu `secretsProvider` đổi, thêm review KMS IAM/TLS/CSI, rotation, availability và logging. Nếu một workload **bị xóa**, vẫn phải xem data/credential/registry retention và mạng đã được deprovision hay chưa; “không còn deployment” không tự thu hồi key.

### 31.4. Giới hạn

Fixture so các field được khai, không đọc architecture thật, không phân tích DFD edges hoặc hidden dependencies. Trong hệ thực, event bus/CMDB/GitOps/registry và service ownership phải có provenance và access controls.

## 32. Lab B — DFD trust boundary và đường vượt qua vùng dữ liệu

### 32.1. Mục tiêu

Phân tích một graph giả để xác định paths tới dữ liệu nhạy cảm. Lab dùng BFS trên directed edges, **không scan network hay gọi service thật**. Reachability chỉ là giả định về đường logic, chưa chứng minh API permissions.

~~~python
from collections import deque

graph = {
    "internet": {"public-gateway"},
    "public-gateway": {"frontend"},
    "frontend": {"payments-api"},
    "payments-api": {"payments-db", "audit-service"},
    "audit-service": {"payments-db"},
    "payments-db": set(),
}
zones = {
    "internet": "untrusted",
    "public-gateway": "edge",
    "frontend": "workload",
    "payments-api": "workload",
    "audit-service": "security",
    "payments-db": "data",
}

def path_to(graph, start, destination):
    queue = deque([(start, [start])])
    visited = {start}
    while queue:
        node, path = queue.popleft()
        if node == destination:
            return path
        for peer in sorted(graph.get(node, set())):
            if peer not in visited:
                visited.add(peer)
                queue.append((peer, path + [peer]))
    return None

path = path_to(graph, "internet", "payments-db")
assert path == ["internet", "public-gateway",
                "frontend", "payments-api", "payments-db"]
boundaries = [
    (a, b) for a, b in zip(path, path[1:])
    if zones[a] != zones[b]
]
assert boundaries == [
    ("internet", "public-gateway"),
    ("public-gateway", "frontend"),
    ("payments-api", "payments-db"),
]
print("LAB_B_PASS_TRUST_BOUNDARY_PATH", boundaries)
~~~

### 32.2. Ý nghĩa

Đường đến database từ Internet không đồng nghĩa Internet được phép truy vấn DB; một chuỗi API có auth/authorization có thể ngăn hành vi trái phép. Nhưng DFD cho biết **nơi cần đặt và kiểm controls**: edge auth, frontend→API identity, API→DB permissions, data audit. Nếu attack path thay đổi qua `audit-service`, cần kiểm alternate paths, không chỉ đường BFS ngắn nhất.

### 32.3. Bài tập

Thêm edge `frontend→audit-service` trong bản mô phỏng và thảo luận vì sao một proxy/sidecar có đường tới dữ liệu cần L7 auth, không chỉ NetworkPolicy. Không tạo network requests, không thử endpoint thật.

### 32.4. Giới hạn

Graph không biểu diễn exploit preconditions, token reuse, port/protocol, NAT, policy priorities hay tenant identity. Nó tạo **câu hỏi đánh giá**, không kết luận một lỗ hổng thực tế đã tồn tại.

## 33. Lab C — Tạo threat register có liên kết STRIDE, control và test

### 33.1. Mục tiêu

Đảm bảo mỗi threat có ID duy nhất, STRIDE category, owner, asset, control và evidence/test. Fixture chỉ kiểm completeness, không đánh giá thực tế hiệu quả của controls.

~~~python
threats = [
    {
        "id": "TH-IMAGE-01", "stride": "Tampering",
        "asset": "image-release", "owner": "supply-chain-team",
        "control": "OCI-DIGEST-PIN", "test": "TST-REGISTRY-DIGEST",
    },
    {
        "id": "TH-RBAC-02", "stride": "Elevation of Privilege",
        "asset": "serviceaccount-api", "owner": "platform-security",
        "control": "RBAC-LEAST-PRIVILEGE", "test": "TST-AUTHZ-SCOPE",
    },
    {
        "id": "TH-NET-03", "stride": "Information Disclosure",
        "asset": "payment-data-zone", "owner": "network-team",
        "control": "NETWORK-SEGMENTATION", "test": "TST-ALLOW-DENY",
    },
]
known_strides = {
    "Spoofing", "Tampering", "Repudiation",
    "Information Disclosure", "Denial of Service",
    "Elevation of Privilege",
}
required = {"id", "stride", "asset", "owner", "control", "test"}

def register_findings(items):
    errors = []
    ids = [x.get("id") for x in items]
    if len(ids) != len(set(ids)):
        errors.append("DUPLICATE_THREAT_ID")
    for index, item in enumerate(items):
        if not required.issubset(item) or any(not item.get(k) for k in required):
            errors.append("MISSING_REQUIRED_FIELD:" + str(index))
        if item.get("stride") not in known_strides:
            errors.append("INVALID_STRIDE:" + str(index))
    return errors

assert register_findings(threats) == []
broken = threats + [{**threats[0], "owner": ""}]
assert "DUPLICATE_THREAT_ID" in register_findings(broken)
assert "MISSING_REQUIRED_FIELD:3" in register_findings(broken)
print("LAB_C_PASS_THREAT_REGISTER_SCHEMA")
~~~

### 33.2. Kết quả đúng

Trong governance thật cần thêm attack precondition/path, data impact, inherent/residual risk, evidence date/status, exception expiry và approval. Có đủ fields không chứng minh threat model quality; nó chỉ ngăn thiếu thông tin cơ bản và giúp traceability.

### 33.3. Không tự động giảm risk theo số control

Một threat có ba controls khai báo nhưng không được enforce có thể rủi ro hơn threat chỉ có một control kiểm tốt. Không chấm điểm dựa trên số lượng entries trong dictionary; người review cần bằng chứng độc lập về effectiveness và gaps.

## 34. Lab D — Baseline applicability và control coverage

### 34.1. Mục tiêu

Không chấm sai một rule chỉ dành cho Kubernetes vào Docker host độc lập; cũng không tự báo `NOT_APPLICABLE` khi workload thực sự thuộc phạm vi. Mọi trạng thái và applicability trong fixture là **giả lập**, không phải CIS/PSS evaluator chuẩn.

~~~python
baseline = {
    "OCI-DIGEST-PIN": {"appliesTo": {"k8s-app", "docker-app"}},
    "PSA-RESTRICTED": {"appliesTo": {"k8s-app"}},
    "DOCKER-DAEMON-ACCESS": {"appliesTo": {"docker-host"}},
    "RUNTIME-SECURITY-CONFIG": {"appliesTo": {"k8s-app", "docker-app"}},
}
assets = [
    {"id": "payments-api", "type": "k8s-app",
     "observed": {"OCI-DIGEST-PIN": True,
                  "PSA-RESTRICTED": True,
                  "RUNTIME-SECURITY-CONFIG": False}},
    {"id": "build-host-1", "type": "docker-host",
     "observed": {"DOCKER-DAEMON-ACCESS": True}},
]

def evaluate(asset, controls):
    report = {}
    for control, rule in controls.items():
        if asset["type"] not in rule["appliesTo"]:
            report[control] = "NOT_APPLICABLE_BY_SYNTHETIC_SCOPE"
        elif control not in asset["observed"]:
            report[control] = "NOT_VERIFIED_NO_DATA"
        elif asset["observed"][control] is True:
            report[control] = "CONFIG_PASS_FIXTURE"
        else:
            report[control] = "CONFIG_FAIL_FIXTURE"
    return report

app_result = evaluate(assets[0], baseline)
host_result = evaluate(assets[1], baseline)
assert app_result["RUNTIME-SECURITY-CONFIG"] == "CONFIG_FAIL_FIXTURE"
assert app_result["DOCKER-DAEMON-ACCESS"].startswith("NOT_APPLICABLE")
assert host_result["PSA-RESTRICTED"].startswith("NOT_APPLICABLE")
assert host_result["DOCKER-DAEMON-ACCESS"] == "CONFIG_PASS_FIXTURE"
print("LAB_D_PASS_BASELINE_SCOPE")
~~~

### 34.2. Không dùng rule list quá trừu tượng ở production

`OCI-DIGEST-PIN`, `PSA-RESTRICTED` là control IDs minh họa, **không phải mapping chính thức tới CIS Benchmark**. Muốn chấm production phải biết Kubernetes/CIS/PSS version, profile, managed responsibility, concrete asset configuration và reviewer; không tự biến các Boolean `observed=True` thành bằng chứng enforcement.

### 34.3. Kết quả mong đợi

Control không áp dụng có lý do. Control thiếu evidence là `NOT_VERIFIED`, không được PASS. Control fail tạo ticket remediation. Mẫu số báo cáo cần bao gồm các assets thuộc phạm vi nhưng không thể quan sát, tránh tăng compliance score bằng cách loại chúng khỏi danh sách.

## 35. Lab E — PSA enforce khác warn/audit: đánh giá label

### 35.1. Mục tiêu

Nhìn namespace PSA labels và nhận diện lỗi “có Restricted nhưng chỉ warn”, hoặc thiếu pin version. Lab kiểm dictionary giả, không tạo namespace hoặc thay admission policy.

~~~python
PREFIX = "pod-security.kubernetes.io/"
good_labels = {
    PREFIX + "enforce": "restricted",
    PREFIX + "enforce-version": "v1.31",
    PREFIX + "audit": "restricted",
    PREFIX + "audit-version": "v1.31",
    PREFIX + "warn": "restricted",
    PREFIX + "warn-version": "v1.31",
}

def psa_review(labels, required_version="v1.31"):
    findings = []
    if labels.get(PREFIX + "enforce") != "restricted":
        findings.append("NOT_ENFORCING_RESTRICTED")
    if labels.get(PREFIX + "enforce-version") != required_version:
        findings.append("VERSION_NOT_PINNED_TO_REVIEW")
    for mode in ("audit", "warn"):
        if labels.get(PREFIX + mode) != "restricted":
            findings.append("MODE_NOT_RESTRICTED:" + mode)
        if labels.get(PREFIX + mode + "-version") != required_version:
            findings.append("MODE_VERSION_DIFFERS:" + mode)
    return findings

assert psa_review(good_labels) == []
warn_only = {k: v for k, v in good_labels.items()
             if not k.endswith("enforce")
             and not k.endswith("enforce-version")}
assert "NOT_ENFORCING_RESTRICTED" in psa_review(warn_only)
using_latest = {**good_labels,
                PREFIX + "enforce-version": "latest"}
assert "VERSION_NOT_PINNED_TO_REVIEW" in psa_review(using_latest)
print("LAB_E_PASS_PSA_LABEL_REVIEW")
~~~

### 35.2. Giới hạn quan trọng

Việc dùng `latest` **không tự sai**; lab cố ý đòi **fixed version được review** để so lần kiểm. Tổ chức có thể chọn `latest` với upgrade regression policy khác, nhưng phải ghi rationale. PSS Restricted varies by Kubernetes release; `v1.31` chỉ là fixture có ngữ cảnh, không phải version bắt buộc cho mọi cụm.

### 35.3. PSA mode chưa là hiệu lực thực

Even `enforce: restricted` không chứng minh mọi running Pod hợp chuẩn: có Pod cũ, exemptions và admission paths khác. Review cần inspected PodSpec/runtime và plugin exemptions do administrator cấu hình; static label check chỉ là một phần.

## 36. Lab F — Evidence hết hạn vì thay đổi cấu hình dù chưa đủ 30 ngày

### 36.1. Mục tiêu

Thiết kế bộ quyết định evidence freshness theo cả **age và invalidating events**. Dùng một mốc UTC cố định để mã có thể tái lập ở bất cứ ngày học viên chạy.

~~~python
from datetime import datetime, timezone, timedelta

now = datetime(2026, 12, 14, 0, 0, tzinfo=timezone.utc)
evidence = {
    "id": "EVD-NET-001",
    "control": "NETWORK-SEGMENTATION",
    "assetUID": "pod-uid-synthetic-001",
    "policyRevision": "netpol-rev4",
    "capturedAt": datetime(2026, 12, 10, 0, 0, tzinfo=timezone.utc),
}
current = {"assetUID": "pod-uid-synthetic-001",
           "policyRevision": "netpol-rev4"}
events = [
    {"control": "NETWORK-SEGMENTATION", "kind": "CNI_UPGRADE",
     "at": datetime(2026, 12, 12, 0, 0, tzinfo=timezone.utc)},
]

def evidence_status(record, state, changes, at=now, max_age_days=30):
    age = at - record["capturedAt"]
    if age < timedelta(0):
        return "REVIEW_FUTURE_TIMESTAMP"
    if age > timedelta(days=max_age_days):
        return "STALE_AGE"
    if (record["assetUID"] != state["assetUID"]
            or record["policyRevision"] != state["policyRevision"]):
        return "STALE_ASSET_OR_POLICY_CHANGE"
    if any(event["control"] == record["control"]
           and record["capturedAt"] < event["at"] <= at
           for event in changes):
        return "STALE_INVALIDATING_EVENT"
    return "CURRENT_BY_FIXTURE_RULES"

assert evidence_status(evidence, current, events) == (
    "STALE_INVALIDATING_EVENT")
assert evidence_status(evidence, current, []) == (
    "CURRENT_BY_FIXTURE_RULES")
changed = {**current, "assetUID": "new-synthetic-pod-uid"}
assert evidence_status(evidence, changed, []) == (
    "STALE_ASSET_OR_POLICY_CHANGE")
print("LAB_F_PASS_EVIDENCE_INVALIDATION")
~~~

### 36.2. Ý nghĩa

Evidence flow CNI thu ngày 10/12 không còn đủ sau upgrade ngày 12/12, dù chưa đến lịch 30 ngày; cần chạy lại test quan trọng. Tương tự Pod UID/image digest hoặc policy revision đổi khiến test cũ không tương đương asset mới. Không thể suy một evidence still valid chỉ vì file không bị sửa.

### 36.3. Hạn chế

Trong thực tế control dependencies phức tạp hơn tên `control` trong fixture: CNI upgrade còn có thể tác động DNS, API/Service, runtime sensor. Trigger mapping cần do reviewer duy trì và audit; code không tự phát hiện mọi changes ẩn.

## 37. Lab G — Ưu tiên remediation và non-negotiable guardrail

### 37.1. Mục tiêu

Phân loại triage bằng risk score **minh họa** và quy tắc escalation khi một control bắt buộc FAIL. Không coi phép nhân likelihood×impact là xếp hạng chung cho mọi tổ chức.

~~~python
findings = [
    {"id": "F-CVE", "likelihood": 4, "impact": 4,
     "knownExploitation": True, "nonNegotiable": False},
    {"id": "F-ROOT", "likelihood": 2, "impact": 5,
     "knownExploitation": False, "nonNegotiable": True},
    {"id": "F-LOG", "likelihood": 3, "impact": 2,
     "knownExploitation": False, "nonNegotiable": False},
]

def triage(item):
    if item["nonNegotiable"]:
        return "ESCALATE_MANDATORY_CONTROL"
    score = item["likelihood"] * item["impact"]
    if item["knownExploitation"] and score >= 12:
        return "URGENT_REMEDIATION"
    if score >= 12:
        return "HIGH_PRIORITY_REMEDIATION"
    return "SCHEDULED_REMEDIATION"

result = {item["id"]: triage(item) for item in findings}
assert result == {
    "F-CVE": "URGENT_REMEDIATION",
    "F-ROOT": "ESCALATE_MANDATORY_CONTROL",
    "F-LOG": "SCHEDULED_REMEDIATION",
}
assert findings[1]["likelihood"] * findings[1]["impact"] == 10
print("LAB_G_PASS_RISK_TRIAGE_MODEL", result)
~~~

### 37.2. Cần viết trong báo cáo

Một privileged container `F-ROOT` có điểm số 10 vẫn bị escalation do non-negotiable guardrail. Điều đó cho thấy không nên chỉ sắp theo score rồi chấp nhận mọi items dưới threshold. `knownExploitation=True` phải dựa vào nguồn threat intelligence và asset exposure được phép, không tự khai từ user request.

### 37.3. Giới hạn

Trong production risk analysis, tính đến data sensitivity, regulatory obligations, availability, exploit preconditions, control confidence và aggregation; thang điểm 1–5 tùy tổ chức. Code không ra quyết định thay risk owner, cũng không sửa workloads.

## 38. Lab H — Ngoại lệ có expiry, phạm vi và người duyệt

### 38.1. Mục tiêu

Mô phỏng kiểm một exception trước khi dùng để nới hardening control. Missing approval/expiry/scope phải HOLD, kể cả khi exception đã được ghi vào file JSON/YAML.

~~~python
from datetime import date

review_day = date(2026, 12, 14)
exception = {
    "id": "EX-DAEMON-001",
    "control": "NO_PRIVILEGED_WORKLOAD",
    "namespace": "platform-agents",
    "workload": "vendor-cni-agent",
    "approvedBy": "approved-risk-owner-fixture",
    "compensatingControlsVerified": True,  # MOCK
    "expiresOn": date(2027, 1, 15),
    "revoked": False,
}

def exception_verdict(record, namespace, workload, today=review_day):
    if record.get("revoked") is True:
        return "REJECT_REVOKED"
    if record.get("expiresOn") is None or today > record["expiresOn"]:
        return "REJECT_EXPIRED"
    if not record.get("approvedBy"):
        return "REJECT_NO_INDEPENDENT_APPROVAL"
    if record.get("compensatingControlsVerified") is not True:
        return "REJECT_UNVERIFIED_COMPENSATING_CONTROL"
    if (record.get("namespace") != namespace
            or record.get("workload") != workload):
        return "REJECT_OUT_OF_SCOPE"
    return "ACCEPT_FIXTURE_EXCEPTION_ONLY"

assert exception_verdict(
    exception, "platform-agents", "vendor-cni-agent"
) == "ACCEPT_FIXTURE_EXCEPTION_ONLY"
assert exception_verdict(
    exception, "customer-prod", "unrelated-app"
) == "REJECT_OUT_OF_SCOPE"
assert exception_verdict(
    {**exception, "expiresOn": date(2026, 12, 1)},
    "platform-agents", "vendor-cni-agent"
) == "REJECT_EXPIRED"
assert exception_verdict(
    {**exception, "approvedBy": ""},
    "platform-agents", "vendor-cni-agent"
) == "REJECT_NO_INDEPENDENT_APPROVAL"
print("LAB_H_PASS_EXCEPTION_LIFECYCLE")
~~~

### 38.2. Giải thích

Một exception dành cho CNI agent không cho phép unrelated app trong `customer-prod` chạy privileged. `approvedBy` chỉ là chuỗi giả; trong hệ thật cần identity/authorization of approver, signed/auditable decision, exact image digest/SA/node scope, risk register và expiry. Không tự động chấp nhận exception hết hạn khi vẫn còn trên wiki.

### 38.3. Event-driven revoke

Khi vendor image digest đổi, CVE exploit được công bố, signer bị revoke hoặc telemetry mất, exception có thể bị vô hiệu sớm hơn ngày `expiresOn`. Lab cố ý đơn giản, governance tool thật cần event-triggered invalidations cùng current asset identity.

## 39. Lab I — Review manifest có dấu hiệu vi phạm hardening

### 39.1. Mục tiêu

Phát hiện những setting nguy hiểm trên giấy, map vào threat/control IDs và đề xuất bằng chứng cần kiểm tiếp. **Không apply manifest**; đây là một trường hợp `BAD_CONFIG_FIXTURE`, không là mẫu triển khai.

~~~yaml
# INTENTIONALLY UNSAFE TRAINING SAMPLE.
# DO NOT APPLY / DEPLOY / DRY-RUN AGAINST PRODUCTION.
apiVersion: v1
kind: Pod
metadata:
  name: review-unsafe-example
  namespace: security-review-lab
spec:
  hostNetwork: true
  automountServiceAccountToken: true
  containers:
    - name: legacy-worker
      image: registry.example.invalid/legacy/worker:latest
      securityContext:
        privileged: true
        allowPrivilegeEscalation: true
        runAsUser: 0
      resources: {}
~~~

### 39.2. Bảng rà soát

| Chi tiết | Threat/control liên quan | Đề xuất |
|---|---|---|
| `image: ...:latest` | Supply-chain tag drift TH-01 | Pin approved immutable digest; verify signing/SBOM |
| `hostNetwork: true` | Pod→node network TH-03/TH-09 | Dùng normal Pod network trừ exception thật sự |
| `privileged: true` | Node/host privilege escalation | Loại bỏ và dùng min caps, no host mounts |
| `runAsUser: 0` | Chạy root trong container | Non-root image/runtime UID, kiểm file ownership |
| `allowPrivilegeEscalation: true` | Process có thể tăng quyền | false khi app không cần; review runtime |
| Token automount true | ServiceAccount API exposure | Tắt khi không cần; least RBAC nếu cần |
| Không có seccomp profile | Syscall boundary chưa khai | RuntimeDefault hoặc profile được duyệt |
| Không giới hạn resources | DoS/resource exhaustion | Requests/limits phù hợp SLO |
| Không có controls ingress/egress trong snippet | Network posture chưa kiểm | Inventory real CNI policies/paths; không suy DENY |

### 39.3. Bài nộp

~~~text
Selected threat IDs and attack preconditions:
Desired baseline/benchmark versions:
Violations observed in YAML fixture:
Controls that cannot be evaluated from PodSpec:
PSA mode/version and exemptions needed:
Proposed remediation PR and owner:
Runtime/authorization/network evidence needed:
Result: CONFIG_FAIL_FIXTURE; LIVE_EFFECTIVENESS_NOT_TESTED
~~~

### 39.4. Giới hạn

Một PodSpec không đủ chứng minh host kernel vulnerability, signing trust, RBAC permissions hoặc policy enforcement. Không có namespace labels/cluster version nên không khẳng định exact PSA rejection; có thể mô tả nó vi phạm các guardrails quan trọng và cần versioned PSS check. Không biến lab thành thao tác tạo privileged workload.

## 40. Lab J — Quan sát Kubernetes metadata chỉ đọc

### 40.1. Điều kiện

Chỉ chạy trên cluster test có kubeconfig/phân quyền `get/list` đúng phạm vi và namespace `security-review-lab` đã tồn tại. Nếu không có quyền, ghi `NOT_EXECUTED`; không tạo namespace, Pod, Secret hoặc RoleBinding và không dùng cluster-admin.

~~~bash
# AUTHORIZED TEST CLUSTER ONLY. READ-ONLY API requests.
kubectl config current-context
kubectl version --client

# Namespace labels, including any PSA modes and pinned versions:
kubectl get namespace security-review-lab --show-labels

# List only metadata for owned lab resources:
kubectl -n security-review-lab get pods -o wide
kubectl -n security-review-lab get deployments
kubectl -n security-review-lab get networkpolicies
kubectl -n security-review-lab get serviceaccounts

# Observe a lab-owned Pod identity and selected security fields:
kubectl -n security-review-lab get pod LAB_POD \
  -o jsonpath='{.metadata.uid}{" "}{.spec.serviceAccountName}{"\n"}'
kubectl -n security-review-lab get pod LAB_POD \
  -o jsonpath='{range .spec.containers[*]}{.name}{" "}{.image}{"\n"}{end}'

# Check current authorized reviewer's RBAC decision, not Secret contents:
kubectl -n security-review-lab auth can-i list secrets
~~~

### 40.2. Đọc đúng kết quả

`get pods`/`get networkpolicies` cho metadata/control-plane state, **không kiểm CNI packet enforcement hoặc OCI signature provenance**. `auth can-i list secrets` không tiết lộ Secret data; kết quả đúng của reviewer phụ thuộc quyền được cấp, không tự đòi kết quả `no` trong mọi môi trường. Image spec references không tự chứng minh image runtime bytes/chữ ký. Với kiểm chuyên sâu, Platform/Security có thể cung cấp sanitized runtime evidence.

### 40.3. Không dùng các lệnh đọc quá rộng

Không `kubectl get secrets -A -o yaml`, không `kubectl describe secret` với quyền ngoài phạm vi hoặc chạy `kubectl exec` vào Pod để đọc environment. Đừng copy IPs/node hostnames nội bộ vào nơi công khai. Nếu RBAC trả Forbidden, dừng và ghi evidence gap thay vì tự nâng quyền.

### 40.4. Phiếu quan sát

~~~text
Context/namespace authorized:
Kubernetes client/server version known:
Namespace PSS/PSA labels observed:
Pod owner/UID/image references:
Declared ServiceAccount and token setting:
NetworkPolicy metadata observed:
CNI enforcement/global policies: NOT_VERIFIED
Effective runtime caps/seccomp/UID: NOT_VERIFIED_BY_API_ONLY
Secrets content retrieved: NO
Reviewer account, time, evidence redaction:
~~~

## 41. Lab K — Server-side dry-run để kiểm admission, không triển khai

### 41.1. Điều kiện

**Chỉ sử dụng** trên cluster/namespace lab có quyền `create pods` cho server dry-run, sau khi Platform xác nhận các admission webhooks có khai báo `sideEffects` tương thích. Nếu chưa được phê duyệt hoặc webhook có side effects ngoài dự kiến, ghi `NOT_EXECUTED`. Đây không phải phép thử Dataplane, image pull hay signer verification.

### 41.2. Pod fixture Restricted-oriented

~~~bash
# POSIX shell / Bash, AUTHORIZED TEST CLUSTER ONLY.
kubectl config current-context

# Server-side dry-run: API validates/admission-handles request without
# persisting Pod when the API/webhooks support dry-run correctly.
kubectl -n security-review-lab create --dry-run=server -f - <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: review-pod-dryrun
  namespace: security-review-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/training/app@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 100m
          memory: 64Mi
        limits:
          cpu: 200m
          memory: 128Mi
YAML
~~~

Image digest `sha256:aaaaaaaa...` là **64-hex fixture**, hostname là miền ví dụ và image không tồn tại; dry-run không tạo container hay tải image. Nếu admission có signature verifier/registry policy, request có thể bị từ chối do image không có thật—đó không phải lỗi của PSA. Không sửa policy thành fail-open chỉ để fixture chạy.

### 41.3. Đọc kết quả đúng

| Kết quả API | Ý nghĩa | Không được kết luận |
|---|---|---|
| Request accepted (dry-run) | Schema/admission theo pipeline hiện tại chấp nhận PodSpec | Image có thể pull, workload đạt runtime security |
| PSA restricted violation | Admission chính sách từ chối fields cụ thể | Mọi running Pods đều Restricted |
| RBAC Forbidden | Principal không có quyền gửi request | Pod vi phạm security controls |
| Webhook dry-run sideEffect/error | Admission compatibility cần xem lại | CNI/NetworkPolicy không enforce |
| Timeout | Control-plane/connectivity issue | Runtime sẽ thất bại hoặc thành công |

### 41.4. Hậu kiểm

Dry-run đúng nghĩa không lưu resource, không cần `kubectl delete`. Có thể quan sát read-only tên `review-pod-dryrun` nếu cần; nếu có object sẵn từ trước thì không mặc định do dry-run tạo. Không tự dọn object không sở hữu.

### 41.5. Kết luận

~~~text
Lab K: PASS / FAIL / INCONCLUSIVE / NOT_EXECUTED
Authorized context/namespace:
PSA mode/version and exemptions:
Admission webhook dry-run compatibility:
Dry-run request result:
Persisted resources changed: NO (expected)
Actual runtime UID/caps/LSM: NOT_TESTED
Registry signature/SBOM/CVE: NOT_VERIFIED
CNI/network effects: NOT_TESTED
Required further integration evidence:
~~~

## 42. Lab L — Tabletop: kỳ rà soát chậm phát hiện hardening drift

### 42.1. Kịch bản giả định

~~~text
QUARTERLY-REVIEW-TRAINING-042
Day 01: Threat model v1.2 approved; payments API has restricted PSA, no external egress.
Day 18: CNI upgraded; rollout succeeded but no NetworkPolicy flow regression.
Day 26: New "support-exporter" sidecar introduced with image :latest and mounted token.
Day 30: PSA namespace changed from enforce=restricted to warn=restricted for troubleshooting.
Day 34: An allow-all egress policy was added to resolve a DNS timeout.
Day 38: Vulnerability DB scan report from Day 01 is reused for prod approval.
Day 43: Security incident reports outbound flow to an unapproved destination.
Day 44: Service owner says "last month's CIS review was green".
Day 45: Governance committee must decide closure, containment and remediation.
~~~

Đây là tabletop trên giấy. **Không** cần tạo Pod với token, không mở proxy/Internet hoặc dùng cluster production để mô phỏng rò rỉ.

### 42.2. Câu hỏi theo vai trò

| Vai trò | Phải trả lời |
|---|---|
| Service owner | Luồng outbound mới do feature nào? Data/access nào bị ảnh hưởng? |
| Platform/CNI owner | Upgrade có làm đổi policy enforcement? Có allow rules nào chọn Pods? |
| Security reviewer | Threat IDs nào stale? PSA warn có chặn Pod không? |
| Supply-chain owner | Sidecar digest/signing/provenance? CVE DB freshness? |
| SOC/IR | Active exfil hay benign flow? Evidence/process/token scope? |
| Risk owner | Có exception/approval hợp lệ cho deny bypass, thời hạn? |
| SRE | Containment/rollback ảnh hưởng DNS, DB, SLO và customer traffic ra sao? |
| Auditor | Kết quả nào VERIFIED, FAIL, CONFIG_ONLY, NOT_VERIFIED? |

### 42.3. Đáp án mong đợi

1. **Review cũ không còn hiệu lực nguyên vẹn**: CNI/PSA/egress/sidecar/scan DB changes là triggers. Không nói “CIS green” tức hiện trạng green.
2. `warn=restricted` **không từ chối** Pods vi phạm; kiểm `enforce` labels/exemptions và running Pods. Không tùy tiện switch production ngay khi chưa có readiness/rollout plan.
3. Allow-all egress có thể làm NetworkPolicy default-deny rỗng không còn bảo vệ; phân tích **union of allow rules**, CNI-specific controls và measured flows.
4. Sidecar `:latest` cần resolve digest, signer/attestation, token SA/mount và RBAC/egress path; thay tag hoặc rebuild tạo artifact identity mới.
5. Vulnerability DB report cũ không chứng minh posture hiện tại; re-evaluate exact digests và advisory/exploitability/exception policy.
6. Nếu active harm, chuyển sang IR containment theo authorization, giữ forensic evidence/Pod UID/process timelines, revoke compromised credentials; không chờ quarterly committee.
7. Create/update threat register: TH-03 privileged/PSA, TH-04 token, TH-05/TH-06 network, TH-08 scan freshness, TH-10 monitoring; ghi owner, impact, tests.
8. Đề xuất remediation: restore approved PSA enforce, pin/verify sidecar digest, scope token/SA, sửa egress allow chính xác, test positive/negative flows và watch SLO.
9. Exception cần independent risk owner, exact scope, compensating control và expiry; không dùng “troubleshooting” vô thời hạn.
10. Kết luận `HOLD/NEED_EVIDENCE` cho những controls chưa được xác minh; không tự đóng incident khi alert biến mất.

### 42.4. Phiếu nộp

~~~text
Current review baseline / applicable benchmark versions:
Material changes since last reviewed snapshot:
Threat assumptions invalidated:
Critical assets and data/trust boundaries:
Matching control IDs and current evidence levels:
PSA enforcement reality and any exemptions:
NetworkPolicy additive-allow and CNI verification:
Sidecar provenance, image digest, token/RBAC:
CVE scan freshness and risk:
Active IR containment / credential actions, if required:
RACI owners / approval / remediation deadlines:
Positive and negative verification plan:
Risk exceptions and expiry:
Decision: APPROVED / HOLD / APPROVED_WITH_EXCEPTION / NEED_EVIDENCE:
Next review date plus event triggers:
~~~

### 42.5. Tiêu chí chấm

PASS nếu nhóm nhận ra review invalidation, phân biệt intended/configured/enforced, ưu tiên IR khi active harm, không chạy thay đổi production trong lớp, và lập action owners/evidence checks có thời hạn. FAIL nếu chỉ đề nghị “scan lại, ghi compliant” hoặc xóa policies/Pods hàng loạt để dashboard trở lại xanh.

## 43. Checklist quản trị cho mỗi kỳ rà soát threat model và hardening

### A. Phạm vi và trách nhiệm

- [ ] Có service/module/cluster/tenant scope chính xác và business owner.
- [ ] Có data classification, Internet exposure, criticality và availability requirements.
- [ ] Có architecture version, DFD/trust-boundary snapshot và change history.
- [ ] Có inventory tất cả app/init/sidecar images, workloads, namespaces, nodes, identities.
- [ ] Đã xác định cả outsourced/managed control-plane responsibility và provider evidence.
- [ ] Thống nhất RACI: owner kỹ thuật, risk owner, verifier, approver, auditor.
- [ ] Không để người viết control tự làm reviewer duy nhất nếu yêu cầu độc lập.
- [ ] Chọn benchmark/profile/version phù hợp distribution/kernel/CNI/CRI.
- [ ] Mọi `NOT_APPLICABLE` hoặc provider-managed check có lý do/evidence.
- [ ] Lịch review định kỳ có ngày cụ thể và trigger theo sự kiện.
- [ ] Không dùng Kubernetes cluster-admin để làm lab hoặc review phổ thông.
- [ ] Không chia sẻ token, private key hoặc dữ liệu khách hàng trong biên bản.

### B. Threat model và risk register

- [ ] Đã rà lại entry points, ingress routes, egress paths, data flows và sensitive data.
- [ ] Biết luồng CI→registry→GitOps→admission→runtime và trust boundaries.
- [ ] Đã kiểm namespace/tenant boundary là network/auth boundary thật, không chỉ tên.
- [ ] Có STRIDE analysis theo từng asset/flow thay vì danh sách đe dọa chung.
- [ ] Mỗi threat có ID, owner, precondition/path, impacted asset, control objective.
- [ ] Có các đường gián tiếp qua proxy/service mesh/backend/token reuse khi phù hợp.
- [ ] Đã đánh giá compromise của builder, signer, registry và cloud IAM.
- [ ] Có host/node/CRI/kernel trust scenarios, privileged node agents và exception paths.
- [ ] Có data exposure, availability, insider misuse và missing observability scenarios.
- [ ] Threats đang mitigate vẫn giữ lịch sử và có điều kiện reopen.
- [ ] Những giả định cũ bị thay đổi đều có decision và evidence xác minh.
- [ ] Inherent risk, residual risk và confidence tách biệt, không chỉ một score.
- [ ] Non-negotiable controls có escalation không bị ẩn trong tổng điểm trung bình.

### C. Supply chain, image và registry

- [ ] Dockerfile/base image pin digest, CI source commit/builders được kiểm.
- [ ] Không dùng build args/env để nhúng Secrets vào layer hoặc history.
- [ ] Runtime image tối giản, dependency lockfile và package update policy phù hợp.
- [ ] OCI root manifest/index digest và child platform digests được ghi.
- [ ] Release promotion không rebuild image ở mỗi environment.
- [ ] SBOM SPDX/CycloneDX có coverage/subject và signed evidence khi policy yêu cầu.
- [ ] Provenance builder/CI/workflow được verify với allowlist identity, không tin signer bất kỳ.
- [ ] Image signature valid **và** signer có quyền target repository/environment.
- [ ] Scanner CVE DB snapshot/version và exception/VEX freshness đáp ứng policy.
- [ ] New exploited advisory trigger re-evaluation dù image digest không đổi.
- [ ] Registry RBAC/TLS/audit, tag immutability và retention/garbage collection đã review.
- [ ] OCI referrers/signatures/SBOM được copy/verify tại destination nếu registry mirror.
- [ ] Admission production chặn untrusted/unapproved image digest theo phiên bản policy.
- [ ] Rollback approved digest còn đủ blob, signature và current risk status.

### D. Runtime, Pod security và node

- [ ] PSS Baseline/Restricted applicability và PSA enforce/audit/warn đúng theo namespace.
- [ ] Namespace PSA versions được pin/đánh giá theo cluster upgrade policy.
- [ ] Không nhầm PSA warn/audit với enforce; audit annotations được thu khi cần.
- [ ] PSA exemptions user/runtimeClass/namespace được kiểm với scope thực.
- [ ] Có review Pods cũ đang chạy trước/không chịu retroactive admission eviction.
- [ ] Các app/init/ephemeral containers không chạy privileged trừ exception có duyệt.
- [ ] HostPID/hostIPC/hostNetwork/hostPath/device mounts hạn theo trust boundary.
- [ ] Non-root UID/GID, no privilege escalation và drop capabilities khi có thể.
- [ ] Seccomp RuntimeDefault/Localhost profile đúng runtime/node; không chỉ Pod YAML.
- [ ] AppArmor/SELinux mode và profile availability đúng kernel/OS.
- [ ] Read-only rootfs, writable scratch/volumes và file permissions được test.
- [ ] Requests/limits, resource quotas, PDB/availability được review trước thay đổi.
- [ ] Node OS/kernel/kubelet/CRI/CNI patch state và hardening owner rõ.
- [ ] Privileged platform agents có exact component/image/SA/node scope và expiry.
- [ ] Không gắn Docker/CRI socket vào app workloads để hỗ trợ “quan sát bảo mật”.

### E. RBAC, Secrets và data access

- [ ] Workload dùng dedicated ServiceAccount hoặc giải thích vì sao không cần.
- [ ] `automountServiceAccountToken` false khi app không cần Kubernetes API.
- [ ] Nếu cần token, kiểm issuer, audience, TTL, bound object và rotation.
- [ ] Role/RoleBinding/ClusterRole/ClusterRoleBinding không dư verbs/resources/secrets.
- [ ] Cloud IAM/workload identity mapping và cross-account permissions được review.
- [ ] Quyền sửa Pod/Deployment/namespace labels và NetworkPolicies không cho bypass.
- [ ] Secret không nằm trong source, image layer, Docker history hoặc public logs.
- [ ] Kubernetes Secret base64 không bị xem là encryption; KMS/etcd at-rest controls rõ.
- [ ] External secret provider/CSI mounts có IAM, TLS, logging và availability plan.
- [ ] Credentials shared giữa tenants/environments có được tách và rotate theo policy.
- [ ] Có revocation test/issuer audit, không chỉ xóa Secret resource.
- [ ] PV/PVC/backup snapshots/residency/retention và data deletion được xét.

### F. Network segmentation, DNS, proxy và host

- [ ] Có ma trận source–destination–protocol–port–direction ALLOW/DENY được phê duyệt.
- [ ] CNI version/NetworkPolicy enforcement thực được xác minh; API object chưa đủ.
- [ ] Xem **mọi matching NetworkPolicies**, biết allow union và policyTypes direction.
- [ ] Peer namespaceSelector+podSelector trong cùng object là AND; các peers khác nhau là OR.
- [ ] Namespaces không tự là firewall, ServiceAccount không tự giới hạn network.
- [ ] Review Service VIP/Pod IP/backend, direct-IP, NodePort/Ingress/Gateway paths.
- [ ] DNS/CoreDNS/NodeLocal DNSCache/DoH và proxy bypass paths có scope.
- [ ] IPv4/IPv6, named ports, TCP/UDP/SCTP và IPBlock/NAT behavior được xét.
- [ ] HostNetwork/kubelet/node exceptions và secondary CNI/Multus có control plane riêng.
- [ ] Service mesh mTLS/L7 authorization được kiểm khác NetworkPolicy L4.
- [ ] Existing sessions/conntrack được tính khi kiểm containment.
- [ ] Negative tests có positive controls, target healthy và CNI/firewall verdict.
- [ ] Không mở `0.0.0.0/0` chỉ để sửa lỗi DNS hoặc khiến test xanh.
- [ ] Khi không thể test live, trạng thái `INCONCLUSIVE/NOT_EXECUTED` chứ không PASS.

### G. Runtime evidence, monitoring và incident readiness

- [ ] Kubernetes audit, CNI flow, runtime logs và backend/IAM telemetry có owner/retention.
- [ ] Health/drops/sampling của collectors được đo, không suy absence-of-events = safe.
- [ ] Logs/snapshots có UTC, correlation IDs, source identity và custody rules.
- [ ] Security/IR có quyền thu bằng chứng riêng, không cần mở privileges cho app Pods.
- [ ] Có runbook revoke/rotate token và contain Pod/network/node theo severity.
- [ ] Không xóa Pod/drain node trước khi đánh giá volatile evidence và controller recreation.
- [ ] Có test phản ứng sự cố/tabletop theo kế hoạch và sau near miss/incident.
- [ ] Admission policy failures có fail behavior và change-control được review.
- [ ] Khi sensor fail, threat/control liên quan được mở lại và re-evaluate risk.
- [ ] Không đưa raw PII/credentials/proprietary payload vào báo cáo học viên.

### H. Risk, exception và remediation

- [ ] Inherent/residual risk và control confidence được ghi theo từng threat.
- [ ] Risk owner có thẩm quyền, không đồng nhất người đề xuất với người duyệt.
- [ ] Exception có scope asset/identity/image digest/control version và justification.
- [ ] Compensating controls được **kiểm chứng**, không chỉ mô tả trên giấy.
- [ ] Expiry/time và invalidating events được giám sát, không auto-renew vô điều kiện.
- [ ] Critical/non-negotiable findings được escalated ngay, không ẩn trong KPI tổng.
- [ ] Findings có owner/due date/PR/change ticket và acceptance tests rõ.
- [ ] Chỉ đóng finding sau khi effective runtime/security tests phù hợp PASS.
- [ ] Remediation tạo image digest/revision mới thì evidence được cập nhật.
- [ ] CI/admission/regression gates được cập nhật để ngăn drift tái diễn.
- [ ] Post-change health/SLO và khả năng rollback được xác minh.
- [ ] Các khoảng trống do provider-managed/no-access được nêu rõ và có plan.

### I. Biên bản và lịch xem lại

- [ ] Snapshot có baseline version, affected assets, team owners và review date.
- [ ] DFD/threat register/control mapping thay đổi có version/audit.
- [ ] Evidence có exact object UID/digest, method, timestamp và hạn hiệu lực.
- [ ] Có `VERIFIED`, `CONFIG_ONLY`, `FAIL`, `INCONCLUSIVE`, `EXEMPTED`, `N/A` rõ.
- [ ] Có quyết định `APPROVE/HOLD/APPROVED_WITH_CONDITION` bởi đúng authority.
- [ ] Có deadline, triggers và next periodic review date.
- [ ] Đã gửi findings liên quan cho App, Platform, SOC/SRE, Security và data owner.
- [ ] Không gọi việc gắn một badge `compliant` là review đã hoàn thành.

## 44. Ba mươi tình huống thường gặp và đáp án phân tích

### Tình huống 1 — Threat model chưa được sửa sau khi thêm API mới

Một public endpoint `/export` được mở nhưng DFD vẫn chỉ có private API. **Xử lý:** trigger review sớm, bổ sung Internet→Gateway→API→data paths, auth/data exposure threats, rate limiting, egress/PII controls và tests. Không chờ kỳ quarterly.

### Tình huống 2 — Sidecar telemetry mới cần token và hostPath

Team thêm sidecar image `:latest`, mount ServiceAccount token và host filesystem vì “chỉ là observability”. **Xử lý:** xem đây là privileged trust boundary mới, inventory image digest/owner/hostPath/token/RBAC, alternatives và approval; không mặc định system agents an toàn.

### Tình huống 3 — CI pipeline chạy runner chung

Build từ protected branch nhưng runner có quyền ghi production registry với shared signing credentials. **Xử lý:** update supply-chain threat, runner isolation, key management, signer allowlist, promote authority separation và audit.

### Tình huống 4 — Cùng tag `release` ở staging/prod

Tag đã được repush nhưng CI report “same version”. **Xử lý:** so exact raw OCI root digest, multiarch children, signatures/referrers và deployment references; build-once/promote immutable digest là control.

### Tình huống 5 — SBOM không khớp image digest

Security đính kèm SBOM của D0 cho Deployment D1. **Xử lý:** evidence subject mismatch; cần SBOM/provenance/scan đúng D1, không sửa signed subject bằng tay. Finding `NOT_VERIFIED` cho tới khi có evidence mới.

### Tình huống 6 — CIS Benchmark version không khớp managed Kubernetes

Một checker tự dựng chấm FAIL vì không xem được etcd/control-plane flags trong managed cluster. **Xử lý:** xác định profile/version/provider shared responsibility, ghi provider-managed với bằng chứng hoặc gap; không giả mạo host output.

### Tình huống 7 — PSA có Restricted nhưng chỉ `warn`

Namespace labels cho warn/audit Restricted, enforce không bật. **Xử lý:** warn và audit không deny admission; đánh giá ảnh hưởng workloads rồi thiết kế migration tới enforce có phê duyệt/rollback.

### Tình huống 8 — Đổi PSA enforce nhưng Pods cũ vẫn privileged

Policy mới đã `enforce: restricted`, một Pod cũ vẫn Running. **Xử lý:** PSA không retroactively evict; inventory running Pods, owners/rollout windows và exemptions; đừng báo toàn namespace compliant từ labels.

### Tình huống 9 — Namespace PSA dùng `latest` sau cluster upgrade

Upgrade thay version semantics và một số PodTemplate bị reject. **Xử lý:** version pin hoặc `latest` phải là decision có test regression, ảnh hưởng rollout và remediation; không ép downgrade policy không review để phục hồi availability.

### Tình huống 10 — Privileged CNI DaemonSet có exception quá rộng

Một ngoại lệ áp mọi namespace vì vendor agent cần host networking. **Xử lý:** giới hạn exact service component, image digest, namespace/SA/node/time, compensating controls và independent approval; không cho application Pod thừa hưởng.

### Tình huống 11 — ServiceAccount được bind cluster-admin

Developer nói Pod không dùng Kubernetes API nên không cần sửa. **Xử lý:** token automount có thể expose credential khi RCE; least privilege, dedicated SA, review bindings và tắt token mount nếu không cần.

### Tình huống 12 — Xóa Secret object sau khi rò rỉ token

Token/API key vẫn được backend chấp nhận từ nơi khác. **Xử lý:** revoke/rotate tại issuer, invalidate sessions, review IAM/RBAC và audit access; xóa Secret/Pod không tự vô hiệu credential đã copy.

### Tình huống 13 — NetworkPolicy deny-all không chặn egress

Policy `egress: []` tồn tại, nhưng một allow-any egress cũ cùng chọn Pod. **Xử lý:** standard NetworkPolicy union cho phép traffic theo allow cũ; kiểm CNI, sửa allow rules hoặc vendor-specific deny có semantics/approval.

### Tình huống 14 — Network segmentation “PASS” vì `curl` timeout

Target Pod không Ready hoặc DNS sai. **Xử lý:** positive control với healthy test listener, CNI flow verdict, per-protocol/IP-family; kết quả thiếu evidence là `INCONCLUSIVE`.

### Tình huống 15 — CNI đã nâng cấp mà không retest

Policy YAML không đổi nhưng eBPF dataplane và NodeLocal DNS handling thay. **Xử lý:** invalidating trigger; rerun flow matrix, CNI/global policies, IPv6/host paths và observability, cập nhật network threat assumptions.

### Tình huống 16 — Workload chuyển sang `hostNetwork: true`

NetworkPolicy vẫn được dashboard chấm PASS. **Xử lý:** host network là boundary khác, plugin enforcement có exceptions; bổ sung host firewall/node segment, service identity và thực tế dataplane validation.

### Tình huống 17 — Docker rootless được xem là chống mọi escape

Team chạy Docker rootless nhưng app vẫn mount volumes nhạy cảm và dùng registry key rộng. **Xử lý:** rootless giảm một số host privilege risks, không thay data authorization, secrets/network/CI trust; review attack-path còn lại.

### Tình huống 18 — Root filesystem read-only nhưng database bị sửa

`readOnlyRootFilesystem: true` được bật, Pod vẫn có quyền ghi PVC/DB. **Xử lý:** rootfs readonly chỉ là một lớp; kiểm volume permissions, ServiceAccount/backend auth và monitoring.

### Tình huống 19 — Seccomp `RuntimeDefault` bị hiểu là mọi syscall bị cấm

Runtime default profile cho phép nhiều syscalls cần thiết và khác theo runtime. **Xử lý:** xác minh profile/version/node config, test hành vi trong authorized sandbox và dùng least privilege/LSM bổ sung, không hứa tuyệt đối.

### Tình huống 20 — AppArmor profile không được nạp trên node mới

Pod annotation/profile reference vẫn tồn tại nhưng node OS/LSM khác. **Xử lý:** kiểm AppArmor/SELinux availability và effective profile enforcement theo supported node; `CONFIG_PASS` chưa là runtime PASS.

### Tình huống 21 — Không có alert mới sau khi ngừng collector

Dashboard “incident-free 30 days”, nhưng SIEM ingest lỗi từ tuần trước. **Xử lý:** sensor health/retention gaps làm evidence stale; mở lại coverage/control risk, sửa collector và test pipelines.

### Tình huống 22 — Bằng chứng compliance là screenshot sáu tháng trước

Screenshot không gắn Pod UID/image digest/policy revision. **Xử lý:** không đủ traceability hoặc freshness; thu metadata mới có quyền và runtime/negative tests thích hợp, ghi previous evidence history.

### Tình huống 23 — Điểm residual risk nhỏ nhưng control bị cấm

Một privileged customer Pod có likelihood 2 và impact 5 nên score 10, nằm dưới ngưỡng 12. **Xử lý:** non-negotiable guardrail buộc escalation, không tự chấp nhận theo threshold chung.

### Tình huống 24 — Provider-managed được dùng để né mọi trách nhiệm

Team nói “cloud provider quản Kubernetes” nên bỏ RBAC, audit và network review. **Xử lý:** shared responsibility phải liệt kê provider-managed vs customer-configured controls; có bằng chứng/owner từng phần.

### Tình huống 25 — Patch kernel nhưng chưa rolling restart nodes

Scanner báo OS package patched, node kernel đang chạy vẫn version cũ. **Xử lý:** phân biệt package installed với active runtime kernel; Platform theo rollout/maintenance procedure và verify live node kernel/version, SLO/rollback.

### Tình huống 26 — CVE mới có active exploitation

Image digest không đổi, last scanner PASS tuần trước. **Xử lý:** event-driven vulnerability review ngay, cập nhật DB/advisory/exposure/VEX và remediation/exception; không chờ quarterly cadence.

### Tình huống 27 — Canary config ít quyền hơn production

Staging/canary dùng ServiceAccount scoped, production dùng SA shared với quyền rộng. **Xử lý:** image cùng digest không làm quyền giống nhau; threat model cần environmental identity diff và production authorization tests.

### Tình huống 28 — Rollback tới image D0 đã bị revoke

SRE muốn quay phiên bản cũ vì D1 crash loop, nhưng signer D0 bị compromise. **Xử lý:** rollback chỉ dùng previously approved **và còn được phép hiện tại**; đánh giá forward-fix/containment, schema compatibility và runtime rollout.

### Tình huống 29 — Cô lập Pod trước khi thu bằng chứng

Operator xóa ngay Pod bị nghi C2, ReplicaSet tái tạo cùng image. **Xử lý:** incident commander cân bằng active harm và forensic, kiểm controller/image/identity/release, chỉ làm containment có quyền; đưa thiếu sót vào updated IR runbook.

### Tình huống 30 — Review đóng dù exception hết hạn và evidence gap

Risk owner ký `APPROVED` dù CNI flow tests `NOT_EXECUTED` và privileged exception đã hết hạn. **Xử lý:** review `HOLD/NEED_EVIDENCE` hoặc phê duyệt có điều kiện đúng thẩm quyền/policy, gán owner/deadline và escalation; không xóa các gaps khỏi dashboard.

### Câu hỏi tự đánh giá

1. Một threat model đã ký có tự còn đúng sau CNI upgrade? **Không.**
2. Mô hình đe dọa có thay pentest hoặc kiểm runtime không? **Không.**
3. Một control có thể CONFIG_PASS nhưng ENFORCEMENT_NOT_VERIFIED? **Có.**
4. PSA `warn` có từ chối Pod không? **Không.**
5. PSA `enforce` có tự evict mọi Pod cũ không? **Không.**
6. PSS Restricted có tự bảo vệ registry signing và RBAC không? **Không.**
7. NetworkPolicy standard có explicit deny priority không? **Không.**
8. Namespace Kubernetes tự là network firewall? **Không.**
9. Docker image hash có chứng minh signer được phép không? **Không.**
10. SBOM từ digest D0 chứng minh packages của D1? **Không.**
11. CVE DB có cần đánh giá freshness khi promote? **Có.**
12. Token đã sao chép có tự mất hiệu lực khi Pod bị xóa? **Không.**
13. `readOnlyRootFilesystem` có chặn viết PVC? **Không.**
14. `kubectl auth can-i` có tự đọc nội dung Secret? **Không.**
15. `--dry-run=server` có kiểm process runtime seccomp thực? **Không.**
16. Evidence có thể stale trước kỳ hạn vì version/UID đổi? **Có.**
17. `NOT_APPLICABLE` có cần lý do? **Có.**
18. Exception có cần time/event expiry và independent approver? **Có.**
19. Không có SIEM alerts có chứng minh không có tấn công? **Không.**
20. Một remediation PR merged đã đủ đóng finding? **Chưa, cần effective-state verification.**

## 45. Rubric đánh giá và mẫu biên bản quản trị có thể kiểm toán

### 45.1. Rubric theo năng lực

| Tiêu chí | PASS nếu | Chưa đạt hoặc FAIL nếu |
|---|---|---|
| Scope xác định | Có asset/owner/environment/data class | Chỉ nói “toàn Kubernetes” không boundary |
| Shared responsibility | Provider và customer controls rõ | Provider-managed = mọi control N/A |
| DFD/version | Luồng mới/trust boundaries phản ánh thực tế | DFD không đổi dù API/CNI thay |
| Threat statements | Precondition→path→impact→control→test | Chỉ có “hacker có thể tấn công” |
| STRIDE phù hợp | Áp từng asset/flow có rationale | Chép checklist chung không liên hệ kiến trúc |
| Attack paths | Cân nhắc proxy/backend/token reuse | Chỉ nghĩ về một Pod IP |
| Cadence | Lịch phù hợp risk và event triggers | Chờ quarterly dù có active exploit |
| RACI | Risk owner/verifier/approver khác nhau phù hợp | Người sửa policy tự approve hoàn toàn |
| Risk score | Likelihood/impact/confidence và guardrails | Tự coi risk score là chứng nhận |
| Benchmark selection | CIS/NIST/PSS exact version/applicability | Gọi CIS 100% không version/profile |
| PSA modes | Phân biệt enforce/audit/warn | Tin warn chặn Pod |
| PSA lifecycle | Hiểu exemptions/old Pods/controller | Nói enforce làm mọi Pod cũ Restricted |
| Runtime security | UID/caps/seccomp/LSM/host access đúng | Tin `USER` một mình chống host escape |
| Image trust | Digest/signature/provenance/approval | Tag-only hoặc valid signature từ any key |
| CVE freshness | Scan DB/tool/date/subject/VEX verified | Dùng scan cũ vĩnh viễn |
| RBAC/SA | Dedicated identities, least privilege, token scope | Reuse cluster-admin/default token vô lý do |
| Secrets/KMS | Không dump; rotate/revoke tại issuer | Chỉ xóa Secret object để thu hồi key |
| Network segmentation | CNI enforcement, additive allow union, positive/negative tests | Gọi deny YAML là packet drop |
| Host/node security | OS/kernel/CRI/CNI và vendor exceptions | Pod policy = host firewall |
| Evidence levels | Phân biệt document/config/API/runtime | E1 tự chấm E4 verified |
| Evidence freshness | Event/time/version/UID invalidation | Screenshot cũ vẫn PASS sau upgrade |
| Monitoring | Sensor health/log retention và blind spots | Không alert = an toàn |
| Exception | Scope, independent approval, expiry, compensating tests | “Tạm thời” không thời hạn |
| Remediation | Owner/due/change plus effective-state retest | PR merged tự đóng finding |
| Lab A/B | Inventory delta/DFD graph đúng và có giới hạn | Gọi graph là pentest |
| Lab C/D | Threat register và baseline applicability đúng | Bỏ control thiếu evidence khỏi mẫu số |
| Lab E/F | PSA modes, version và invalidation logic đúng | Không thấy warn-only/upgrade |
| Lab G/H | Risk guardrail, exception scope/expiry đúng | Auto approve ngoại lệ |
| Lab I | Phát hiện hostNetwork/privileged/tag/token risks | Apply mẫu unsafe vào cluster |
| Lab J | Read-only, không lấy Secret contents | Yêu cầu cluster-admin/exec |
| Lab K | Dry-run hiểu giới hạn API/admission | Báo runtime verified từ dry-run |
| Lab L | Tabletop xử lý trigger/CNI/PSA/CVE/IR | Kết luận “CIS green” đủ |
| Review closure | Evidence, residual risk, approver/next due đầy đủ | Badge compliant mà thiếu ownership |

### 45.2. Mẫu báo cáo kết quả học viên

~~~text
Module: DEVSECOPS_CONTAINER_SECURITY
Chapter: Quản trị bảo mật
Lesson: security-governance-008
Topic: Rà soát định kỳ mô hình đe dọa cùng chuẩn gia cố
Mode: synthetic Python fixtures / optional authorized read-only Kubernetes
Production Docker/Kubernetes/registry mutations: NONE

Scope:
  Service and business owner:
  Security/Platform/Data risk owners:
  Environment/cluster/namespace:
  Data sensitivity and criticality:
  Inventory/architecture revision:
  Review window/timezone:
  Benchmark(s)/version/profile/managed responsibility:

Threat model:
  DFD/trust boundaries and new entry points:
  Changed identities/image digests/node/CNI/PSA versions:
  Invalidation events since previous review:
  Threat IDs, STRIDE categories and paths:
  Inherent risk and confidence:
  Control IDs and applicable baselines:
  Residual risk and impact to data/availability:

Evidence:
  Intended baseline versus observed API state:
  Runtime/dataplane proof, positive+negative controls:
  Signature/SBOM/provenance/CVE DB dates:
  ServiceAccount/RBAC/Secret/KMS audit evidence:
  PSA modes/versions/exemptions and old Pod status:
  NetworkPolicy additive-allow and CNI test verdict:
  Runtime logs/audit/flow collector health:
  Evidence IDs/asset UIDs/UTC timestamps and expiry:
  Missing evidence, provider scope and blind spots:

Lab outcomes:
  A Architecture delta: PASS / FAIL / NOT_EXECUTED
  B DFD trust boundaries: PASS / FAIL / NOT_EXECUTED
  C Threat register schema: PASS / FAIL / NOT_EXECUTED
  D Applicability/coverage: PASS / FAIL / NOT_EXECUTED
  E PSA labels/modes: PASS / FAIL / NOT_EXECUTED
  F Evidence invalidation: PASS / FAIL / NOT_EXECUTED
  G Risk triage: PASS / FAIL / NOT_EXECUTED
  H Exception lifecycle: PASS / FAIL / NOT_EXECUTED
  I Unsafe manifest review: PASS / FAIL / NOT_EXECUTED
  J Kubernetes read-only: PASS / FAIL / NOT_EXECUTED
  K Admission server dry-run: PASS / FAIL / NOT_EXECUTED
  L Governance tabletop: PASS / FAIL / NOT_EXECUTED

Decisions:
  Control/config result: PASS / FAIL / INCONCLUSIVE / NOT_VERIFIED
  Runtime effectiveness: VERIFIED / PARTIAL / NOT_VERIFIED
  Critical/non-negotiable findings:
  New/remediated/reopened threats:
  Exceptions and expiry:
  Remediation tickets, owners, deadlines:
  Risk acceptance by authorized approver:
  Approval/HOLD/NEED_EVIDENCE outcome:
  Re-test window and next scheduled review:
  Event-driven triggers and incident escalation:
~~~

### 45.3. Cách chấm honesty của evidence

Một học viên không có Kubernetes cluster vẫn có thể PASS các lab offline A–I/L và ghi J/K `NOT_EXECUTED`. Không yêu cầu nâng quyền hoặc chụp data production để có điểm. **Không bịa** CNI flow logs, signer attestation, privileged host configuration hoặc API decisions; phiếu có những `NOT_VERIFIED` đúng là bằng chứng tư duy quản trị trưởng thành.

### 45.4. Handoff ra quy trình phát hành và incident response

Nếu finding mở ra một threat có active harm, đội SOC/IR xử lý trước theo authority; bài học không dùng checklist để trì hoãn containment. Nếu risk chưa active nhưng control vi phạm production admission, đưa vào change/CI gates với SLO/rollback. Kết quả review học thuật không là lệnh auto-deploy hoặc auto-deny.

### 45.5. Cleanup

Lab Python chỉ xử lý dữ liệu trong bộ nhớ, Lab I review fixture, Lab J read-only metadata, Lab K dry-run không lưu tài nguyên, Lab L tabletop. Không chạy `kubectl delete --all`, `docker system prune`, registry garbage collection hay xóa log/secret trên production để dọn. Với test cluster riêng đã được phê duyệt, Platform chỉ dọn resources do lab sở hữu, giữ evidence theo retention.

## 46. Tài liệu tham khảo và cách dùng đúng theo phiên bản

Các nguồn sau là tài liệu kỹ thuật/guidance để xây dựng controls, **không** tuyên bố một tổ chức đạt chứng chỉ ISO/CIS/NIST chỉ vì áp mẫu. Khi dùng cho hạ tầng thật, phải chọn đúng release, distribution, managed-service responsibility, control applicability và licensed benchmark profile. Các URLs được liệt kê như nguồn tham khảo học thuật; kiểm lại nội dung phiên bản tại thời điểm triển khai.

### 46.1. Quản trị rủi ro, threat modeling và kiểm chứng

1. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final) — security considerations cho image, registry, orchestrator, container và host.
2. [NIST Cybersecurity Framework](https://www.nist.gov/cyberframework) — Govern, Identify, Protect, Detect, Respond, Recover.
3. [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — security/privacy controls và governance context.
4. [NIST SP 800-30 Rev. 1 — Guide for Conducting Risk Assessments](https://csrc.nist.gov/pubs/sp/800/30/r1/final) — lập luận về threat, likelihood, impact, uncertainty.
5. [NIST SP 800-218 — Secure Software Development Framework](https://csrc.nist.gov/pubs/sp/800/218/final) — security practices trong SDLC/build/release.
6. [NIST SP 800-137 — Information Security Continuous Monitoring](https://csrc.nist.gov/pubs/sp/800/137/final) — chương trình giám sát và đánh giá liên tục.
7. [NIST SP 800-61 Rev. 3 — Incident Response](https://csrc.nist.gov/pubs/sp/800/61/r3/final) — security incident response trong risk management.
8. [CIS Benchmarks](https://www.cisecurity.org/cis-benchmarks) — chọn benchmark Docker/Kubernetes/OS/provider theo exact version/profile và các điều kiện sử dụng.
9. [OWASP Threat Modeling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html) — phương pháp, phạm vi và thực hành mô hình đe dọa.
10. [MITRE ATT&CK Enterprise Matrix](https://attack.mitre.org/matrices/enterprise/) — tham chiếu kỹ thuật/tactics/techniques để thảo luận attack paths, không là checklist compliance.

### 46.2. Kubernetes security và platform admission

11. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/Restricted version-sensitive requirements.
12. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — namespace labels, `enforce`/`audit`/`warn`, versions và exemptions.
13. [Kubernetes — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — UID/GID, capabilities, seccomp, privilege escalation.
14. [Kubernetes — Restrict a Container's Syscalls with seccomp](https://kubernetes.io/docs/tutorials/security/seccomp/) — seccomp profiles, runtime defaults và testing.
15. [Kubernetes — Restrict a Container's Access with AppArmor](https://kubernetes.io/docs/tutorials/security/apparmor/) — LSM profiles theo node support.
16. [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Roles/Bindings, verb/resource scopes.
17. [Kubernetes — ServiceAccounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — identities, tokens và binding.
18. [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — security considerations, lifecycle và delivery.
19. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — additive allow, ingress/egress isolation, selectors, CNI support.
20. [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — API audit policies, backends và event records.
21. [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/) — admission webhooks, dry-run side effects, failure modes.
22. [Kubernetes — Container Runtime Interface](https://kubernetes.io/docs/concepts/architecture/cri/) — runtime boundaries và kubelet/CRI.
23. [Kubernetes — Security Checklist](https://kubernetes.io/docs/concepts/security/security-checklist/) — checklist tổng quát có applicability cần review.

### 46.3. Container build, supply chain và runtime

24. [Docker Engine Security](https://docs.docker.com/engine/security/) — daemon/host and container security controls.
25. [Docker Rootless Mode](https://docs.docker.com/engine/security/rootless/) — runtime rootless capabilities and caveats.
26. [OCI Image Specification](https://github.com/opencontainers/image-spec) — manifest/index/config/layer digests.
27. [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — registry and descriptor/referrer interfaces.
28. [SPDX](https://spdx.dev/) — Software Bill of Materials.
29. [CycloneDX](https://cyclonedx.org/) — component inventory/SBOM schema.
30. [SLSA](https://slsa.dev/) — provenance và build integrity framework.
31. [in-toto](https://in-toto.io/) — signed supply-chain statements.
32. [Sigstore Documentation](https://docs.sigstore.dev/) — signing, identity-based verification and trust model.
33. [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — defense-in-depth implementation guidance.
34. [OWASP Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html) — Docker hardening references.
35. [Cilium Documentation](https://docs.cilium.io/) — plugin-specific policy and observability khi hệ thống dùng Cilium.
36. [Calico Documentation](https://docs.tigera.io/calico/latest/network-policy/) — Calico-specific network policies và precedence theo product version.

### 46.4. Quy tắc kiểm nguồn trước khi dùng làm benchmark

~~~text
Official document link and publication/revision:
Control/benchmark ID, version and profile:
Applicability to managed vs self-managed Kubernetes:
Cluster minor, CNI/CRI/kernel/OS versions:
Control objective, exact evidence method:
Threat IDs and data/classification/identity scope:
Owner and independent reviewer:
Expected PASS/FAIL/INCONCLUSIVE criteria:
Exception and expiry:
Last reviewed, next due, invalidation triggers:
~~~

Không sao chép nguyên các đoạn benchmark có quyền sử dụng hạn chế hoặc chạy các remediation scripts từ nguồn không tin. Khi một hướng dẫn public đã thay đổi, governance owner phải ghi policy version nội bộ và đánh giá migration impact trước khi áp controls mới.

## 47. Tổng kết: review có giá trị khi rủi ro và bằng chứng còn đúng với hệ thống

Rà soát định kỳ mô hình đe dọa và chuẩn gia cố không chỉ là một cuộc họp compliance. Đó là quá trình đồng bộ **kiến trúc hiện tại → luồng dữ liệu/trust boundaries → các threat scenarios → control objectives và baseline có phiên bản → bằng chứng cấu hình/runtime → residual risk → quyết định khắc phục hoặc chấp nhận có thời hạn**. Trong hệ sinh thái Docker/Kubernetes, chuỗi này thay đổi mỗi khi CI, registry, image digest, Pod/ServiceAccount, CNI, node/CRI, admission hoặc Secrets thay.

Mười điều thực hành cần ghi nhớ:

1. **Threat model là tài liệu sống.** DFD, inventory và assumptions phải cập nhật khi mở public route, thêm sidecar, nâng CNI, thay identity hoặc có incident; lịch quarterly không thay event-driven review.
2. **Benchmark có phiên bản và phạm vi.** CIS, NIST, PSS/PSA cùng vendor guides cung cấp mục tiêu/cách kiểm; không áp một profile kubeadm lên mọi managed cluster hoặc coi `latest` mặc định luôn phù hợp.
3. **Threat statement phải kiểm chứng được.** Mỗi threat có asset, preconditions, boundary, impact, owner, control và test; không xóa lịch sử sau mitigation.
4. **Đừng nhầm ý định và hiệu lực.** GitOps YAML, API label, admission verdict và runtime evidence là những tầng khác nhau; config PASS không tự chứng minh không có đường bypass.
5. **Image/CI/registry là một chuỗi tin cậy.** Pin immutable OCI digest, xác minh authorized signer, provenance, SBOM và CVE DB freshness; build-once promotion không thay risk assessment mới.
6. **Runtime defense-in-depth:** non-root, drop caps, no privilege escalation, seccomp/LSM, least mounts, PSA Restricted và node trust cần phối hợp, không có một field loại bỏ mọi host risk.
7. **Identity, Secrets và network là các controls riêng.** NetworkPolicy additive allow, PSA không quản RBAC, xóa Pod không revoke token, read-only rootfs không chặn DB writes.
8. **Không có bằng chứng không phải PASS.** Audit/CNI/runtime telemetry có thể thiếu hoặc stale; ghi confidence, exact version/UID, positive/negative tests và gaps trung thực.
9. **Ngoại lệ phải được quản trị như rủi ro.** Scope cụ thể, người duyệt độc lập, compensating controls có test, expiry/time/event trigger; không tạo đặc quyền vĩnh viễn vì “tạm thời”.
10. **Đóng vòng bằng remediation và kiểm lại.** Finding có owner/deadline, PR/change-control, test effective-state, incident/rollback readiness và next review date; không đóng chỉ vì scanner green hay ticket merged.

Trong module **DEVSECOPS_CONTAINER_SECURITY**, mọi kỹ thuật từ secure image build, SBOM/CVE scanning, bảo vệ registry, Linux privileges, Pod security, network controls, runtime monitoring đến ứng phó sự cố đều cần chương trình quản trị kết nối chúng lại. Trước khi ký biên bản review, hãy đặt câu hỏi:

**“Threat model này có còn phản ánh đúng kiến trúc và ranh giới tin cậy hiện tại không; baseline có đúng phiên bản và phạm vi không; mỗi kiểm soát đã được chứng minh ở mức cấu hình hay thực thi, bằng chứng có còn hiệu lực không; và ai chịu trách nhiệm với những rủi ro chưa được khắc phục cho đến lần kiểm tiếp theo?”**
















