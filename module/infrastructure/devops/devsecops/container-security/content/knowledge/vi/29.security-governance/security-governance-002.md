# Xác định chủ sở hữu image, workload và biện pháp kiểm soát

> **Chương:** Quản trị bảo mật  
> **Bài học:** Xác định chủ sở hữu image, workload và biện pháp kiểm soát  
> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — bảo mật container xuyên suốt thiết kế và build image, quét CVE/SBOM, provenance, registry, Linux privileges, Secrets, Pod/Kubernetes policies, runtime monitoring và ứng phó sự cố.

## 1. Vì sao bảo mật container cần chủ sở hữu được xác định rõ?

Một image `registry.example.invalid/platform/orders@sha256:...` được build bởi nhóm nền tảng, triển khai bởi GitOps và chạy thành ba Deployment ở các namespace khác nhau. Scanner báo có lỗ hổng nghiêm trọng, nhưng registry không có người chịu trách nhiệm cập nhật base image, Deployment mang label `team=devops` không rõ là nhóm vận hành hay nhóm sản phẩm, và NetworkPolicy bị tắt qua ngoại lệ không có ngày hết hạn. Ai sửa? Ai chấp nhận rủi ro tạm thời? Ai chứng minh rằng cả ba workload đã chuyển sang digest mới?

Câu trả lời không thể dựa vào người cuối cùng chạy `kubectl apply`. **Quản trị bảo mật** cần một chuỗi trách nhiệm có thể lần theo từ **nguồn/build → image digest → workload instance → control → bằng chứng tuân thủ → ứng phó và khắc phục**.

Bài này tập trung vào ba đối tượng khác nhau:

- **Image:** artifact cung cấp bytes phần mềm đã được build và phân phối; có người bảo trì, người phê duyệt phát hành và những nhóm tiêu thụ.
- **Workload:** ứng dụng thực thi image trong Docker/Kubernetes ở một môi trường cụ thể; có service owner chịu trách nhiệm tính năng, dữ liệu, uptime và blast radius.
- **Biện pháp kiểm soát (control):** yêu cầu và cơ chế ngăn ngừa, phát hiện, ứng phó như image signature verification, Pod Security Admission, RBAC, NetworkPolicy, Secret rotation hoặc runtime detections; có control owner chịu trách nhiệm thiết kế, triển khai, vận hành và kiểm chứng.

**Kết luận mở đầu:** chủ sở hữu image, workload và control **có thể là các nhóm khác nhau**. Một bản inventory hữu ích phải chỉ rõ phạm vi và khả năng liên hệ của từng nhóm; không ép mọi thứ thành một nhãn `owner` thiếu định nghĩa.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt accountable owner, implementer/operator, approver, incident on-call, consumer và reviewer độc lập.
2. Thiết lập RACI cho image, workload, control và ngoại lệ bảo mật với một đầu mối accountable rõ.
3. Truy vết image tag/digest, CI provenance, registry records, deployment template và actual Pod/container imageID.
4. Truy vết Pod UID, ownerReferences, ReplicaSet/Deployment, namespace, ServiceAccount, node và service catalog entry **mà không nhầm ownerReferences với người sở hữu**.
5. Thiết kế metadata ownership đáng tin cậy, tránh tin label tự khai báo chưa được admission/CI kiểm chứng.
6. Gán từng control cho owner thiết kế, operator thực thi, người giám sát, approver ngoại lệ và evidence reviewer.
7. Phát hiện orphan images, orphan workloads, stale owners, shared-base-image blast radius và controls “không ai chịu trách nhiệm”.
8. Kiểm thử positive/negative/edge cases bằng manifest mẫu, inventory giả, truy vấn chỉ đọc và admission server dry-run.
9. Lưu bằng chứng owner-to-asset/control mapping có timestamps, immutable IDs, provenance, approval và trạng thái remediation.
10. Xây chỉ số quản trị, chuyển giao khi thay nhân sự, xử lý drift và closure conditions sau security incident.

**Phạm vi thực hành:** các lab chỉ dùng nội dung tổng hợp, Docker host hoặc Kubernetes test cluster được phép; không đọc Secret production, không tạo privileged Pod, không sửa webhook/ClusterRole/NetworkPolicy đang phục vụ người dùng. Tài liệu là hướng dẫn, không tuyên bố đã chạy các lệnh thực tế.

## 2. Thuật ngữ quản trị: ownership không phải quyền truy cập

| Thuật ngữ | Ý nghĩa thực hành | Không đồng nghĩa |
| --- | --- | --- |
| **Asset owner** | Nhóm chịu trách nhiệm về vòng đời và trạng thái rủi ro của image/workload | Người có quyền root trong container |
| **Accountable (A)** | Đầu mối cuối cùng chịu trách nhiệm quyết định, xử lý/escalate rủi ro | Người tự làm tất cả thao tác kỹ thuật |
| **Responsible (R)** | Người/nhóm thực hiện công việc cụ thể: patch, deploy, review | Tự động có quyền chấp nhận rủi ro |
| **Consulted (C)** | Bên cung cấp chuyên môn: AppSec, Platform, Data Protection, SRE | Chủ sở hữu chính |
| **Informed (I)** | Bên cần nhận kết quả/trạng thái | Người phê duyệt |
| **Operator/custodian** | Vận hành registry/cluster/collector/Secret backend | Sở hữu code và lỗi nghiệp vụ của mọi ứng dụng |
| **Control owner** | Chịu trách nhiệm mục tiêu, phạm vi, thiết kế và hiệu lực kiểm soát | Người viết ra một file policy lần đầu |
| **Control operator** | Vận hành enforcement point, log pipeline, CI gate | Có thể tự duyệt mọi ngoại lệ |
| **Evidence owner** | Quản lý nguồn, lưu trữ, tính toàn vẹn và truy xuất bằng chứng | Người sở hữu hệ thống được kiểm tra |
| **Risk acceptance authority** | Vai trò được ủy quyền chấp nhận rủi ro có thời hạn | Người tạo ticket ngoại lệ |
| **Incident commander** | Điều phối quyết định ứng phó theo quy trình tổ chức | Owner mặc định của mọi image/Pod |

**Nguyên tắc RACI:** mỗi *quyết định hoặc outcome* nên có **một accountable rõ ràng**, dù nhiều bên thực hiện. Nếu có hai owner ngang nhau nhưng không có quyền ra quyết định cuối, cần cơ chế phân xử/escalation. Danh sách team/role **không tự cấp quyền hệ thống**; việc thực thi phụ thuộc IAM/RBAC, change control và audit riêng.

## 3. Ba lớp trách nhiệm không thể gộp làm một

| Đối tượng | Owner chính cần trả lời | Nguồn xác nhận | Các bên liên quan |
| --- | --- | --- | --- |
| Dockerfile/app image | Ai sửa source, dependencies và base version? | Service catalog, repository ownership, CI build config | AppSec, base-image team, CI |
| Base image dùng chung | Ai phát hành bản vá base và thông báo consumers? | Registry catalog, repo, versioned advisory | Các app teams đang dùng |
| Published image digest | Ai ký/phê duyệt promotion, retention và patch SLA? | CI/SLSA provenance, registry records, approvals | Registry operator, release manager |
| Deployment/Job/Pod | Ai quyết định release, bảo trì, SLO và data sensitivity? | GitOps desired state + service catalog | SRE, product owner, on-call |
| Namespace/cluster | Ai vận hành admission, node, CNI/CRI/CSI, RBAC default? | Platform inventory + access policies | Security/platform |
| NetworkPolicy | Ai định nghĩa allowed flows và kiểm tra enforcement? | Service owner dependency map + Network team | CNI operator, AppSec |
| Secret/IAM identity | Ai xác định scope, vòng đời, rotate/revoke? | Vault/IAM catalog, issuance logs | Service owner, Identity team |
| Runtime rule/SIEM alert | Ai định nghĩa detection, ai trực tiếp nhận alert? | Detection repository, sensor inventory, paging route | SOC, app on-call |
| Control exception | Ai duyệt residual risk, ai gỡ khi hết hạn? | Exception register, approval, expiry | Control owner, service owner |

Ví dụ image `base/python@sha256:...` do Platform duy trì; Deployment `billing-api` do nhóm Billing chịu trách nhiệm. Khi base image có CVE, Platform xây base đã vá, Billing rebuild ứng dụng và deploy, AppSec/Security kiểm chứng control theo thỏa thuận; không thể đóng ticket chỉ vì Platform đã push base mới.

## 4. Ownership là quan hệ theo thời gian, không phải một trường tĩnh

Một asset có thể thay owner khi tái cấu trúc team, chuyển product, di dời cluster hoặc ngừng vận hành. Một image digest có thể tồn tại lâu hơn repository ban đầu; một Deployment có thể bị GitOps xóa và tạo mới; Pod UID và container ID thay liên tục.

Inventory cần lưu:

- **Asset ID:** repository ID, OCI digest, cluster ID, workload namespace/name + controller UID, Pod UID, control/policy ID.
- **Vai trò:** image publisher, source maintainer, runtime consumer, service owner, platform operator, control owner, exception approver.
- **Danh tính owner:** team/service catalog ID ổn định; không nên chỉ ghi người cá nhân.
- **Tuyến liên hệ:** on-call route hoặc nhóm ứng cứu có backup, không nhét số điện thoại riêng vào public labels.
- **Thời gian hiệu lực:** `valid_from`, `valid_until` hoặc phiên bản catalog/change ticket.
- **Mức xác minh:** provenance attested, GitOps-approved, catalog-linked, observed runtime hoặc self-declared.
- **Trạng thái:** ACTIVE, DEPRECATED, TRANSFER_PENDING, ORPHAN_CANDIDATE, RETIRED.
- **Scope:** registry/repository/digest, environment, namespace/controller, vùng dữ liệu và control enforcement point.
- **Evidence:** kết quả kiểm tra, ID phê duyệt, review timestamp và owner của action tiếp theo.

Một trường `owner=team-x` từ ảnh chụp ba tháng trước có thể đúng ở thời điểm cũ nhưng **không chứng minh** team-x vẫn là người trực hiện tại. Vì vậy cần version/timestamp, authority và quy trình chuyển giao.

## 5. Nguồn sự thật: đâu là authoritative và đâu chỉ là gợi ý?

### 5.1. Hệ thống được phép định nghĩa ownership

Mô hình triển khai điển hình:

- **Service catalog** (ví dụ một hệ thống nội bộ có service ID): nơi định nghĩa owner team, tech lead role, on-call route, data classification, SLO và dependencies.
- **Repository ownership rules** như CODEOWNERS: nơi định nghĩa ai cần review code/build configuration; không thay service ownership ngoài repo.
- **CI/CD và artifact attestation:** chứng minh ai/build system nào tạo image, source commit/builder identity, loại artifact được promotion.
- **Registry catalog/audit:** lưu digest, signer identity, publish/retention, access và promotion rights.
- **GitOps/IaC:** khai báo ai phê duyệt triển khai, môi trường/namespace, controller/workload và image đã chọn.
- **IAM/RBAC policy store:** nguồn thực thi quyền tạo/sửa/đọc các đối tượng, tách khỏi trường owner mang tính quản trị.
- **Control inventory:** mapping security requirements → policy ID/enforcement point → owner → evidence và exception register.

**Không có nguồn duy nhất cho tất cả thứ.** Registry biết artifact nào được push nhưng không tự biết ai nhận rủi ro business; kube-apiserver biết người tạo/patch resource nhưng không tự định nghĩa chủ dịch vụ; service catalog biết team nhưng cần reconcile với runtime thực.

### 5.2. Thứ tự tin cậy đề xuất

1. Approved service/control catalog entry có owner còn hiệu lực và record phê duyệt.
2. GitOps/CI record với identity có thẩm quyền, signed provenance và immutable revision.
3. Kubernetes actual status/ownerReferences, runtime digest/IDs để xác minh **đang chạy gì**.
4. Labels/annotations do admission pipeline đáng tin gắn và xác thực.
5. Labels tự nhập, tên namespace, email trong Dockerfile, tác giả commit, last updater — **chỉ là gợi ý**.

Không tự tin tuyệt đối ở thứ tự này: nếu CI runner/signing key bị compromise hoặc service catalog stale, phải chuyển sang kiểm tra forensic/incident, không “verify owner” bằng một chữ ký bất kỳ.

## 6. Kubernetes ownerReferences **không phải** chủ sở hữu con người

Trong Kubernetes, trường `metadata.ownerReferences` lưu quan hệ **controller/garbage collection** giữa API objects. Ví dụ:

```text
Deployment (service workload)
  └── ReplicaSet (do Deployment quản lý)
       └── Pod (do ReplicaSet quản lý)
            ├── app container (image digest A)
            └── sidecar container (image digest B)
```

Đây là hướng dẫn truy ra workload parent, **không nói nhóm on-call hoặc người chấp nhận rủi ro**. Với StatefulSet, Job, CronJob, DaemonSet và standalone Pod, chuỗi ownerReferences khác nhau.

Phân biệt:

- `ownerReferences[*].uid` = UID của Kubernetes parent object; dùng cho controller relationship.
- `metadata.labels[".../owner-team"]` = team metadata **có thể bị sai/spoof**.
- `spec.serviceAccountName` = identity workload khi gọi Kubernetes API; không phải người chịu trách nhiệm bảo mật.
- `metadata.managedFields[*].manager` = tên field manager của server-side apply; không là accountability owner.
- Kubernetes audit `user.username` = principal gọi API; không xác minh team sở hữu nghiệp vụ.
- `imagePullSecrets` = thông tin xác thực registry, không chứng minh ai quản trị image.
- Pod UID/container ID = danh tính runtime instance; không phải asset identity dùng xuyên deployment revisions.

**Quy trình hợp lý:** tìm parent controller, xác định catalog service ID từ manifest/GitOps, đối chiếu team owner có phê duyệt, rồi nối tới actual image digests và control inventory.

## 7. Image identity: tag, digest, image index và artifact provenance

### 7.1. Vì sao tag không đủ?

Tên như `registry.example.invalid/orders:stable` là **tham chiếu theo tag có thể thay đổi**, không xác định duy nhất bytes suốt thời gian. Một reference có digest `repository@sha256:...` cố định hơn; tuy nhiên vẫn cần kiểm tra repository, manifest type, registry policy và signer.

- OCI image có thể có **manifest cho một nền tảng** hoặc **multi-platform image index**; digest ở hai tầng có thể khác.
- Actual Pod `status.containerStatuses[*].imageID` có thể là digest/reference do runtime/CRI báo theo format riêng; ghi đúng bytes và giải thích scope, không giả định mọi engine trả cùng cú pháp.
- Image config/layers, SBOM, provenance attestation và signature có IDs/subjects riêng; nối theo digest chính xác.
- Digest chứng minh nội dung theo thuật toán, **không tự chứng minh** signer đáng tin, CVE-free, đúng source hoặc app runtime an toàn.
- Chữ ký/provenance chứng minh những tuyên bố theo trust policy nếu identity/key/builder đúng; cần đánh giá key compromise và trust root.
- Local image ID ở Docker daemon có thể là digest config image và khác manifest digest từ registry.
- Trong Kubernetes một Deployment có thể chứa nhiều containers và **mỗi image cần mapping publisher và consumer**.

### 7.2. Ví dụ inventory với artifact ID giả

```yaml
asset_type: OCI_IMAGE
registry_repository: registry.example.invalid/learning/orders
artifact_ref: registry.example.invalid/learning/orders@sha256:REPLACE_WITH_64_HEX_CHARS
publisher_team_id: team-build-platform
source_repository_id: repo-orders-demo
source_commit: SYNTHETIC_COMMIT_ID
builder_identity: approved-ci-builder
release_approver_role: image-release-approver
consumer_service_ids:
  - svc-orders-lab
sbom_ref: SBOM_DOC_REFERENCE
provenance_ref: ATTESTATION_REFERENCE
last_owner_review_utc: REPLACE_WITH_REAL_UTC
```

**Đây là mẫu quản trị**, không phải manifest OCI thật hay Kubernetes API object. Placeholder `sha256:REPLACE...` không phải digest hợp lệ để deploy; không dùng như image pin thực.

## 8. Image ownership có thể là nhiều-một hoặc một-nhiều

**Tình huống A: một base image, nhiều apps.** Platform owner vá base, nhưng các app teams phải rebuild/publish/rollout sản phẩm sử dụng base mới. Ticket ownership nên tách **remediation base** và **rollout consumers** với deadline độc lập.

**Tình huống B: một app, nhiều images.** Pod có app, sidecar, init container; owner của image sidecar có thể là vendor/platform, nhưng service owner chịu trách nhiệm quyết định có chạy sidecar đó và ảnh hưởng SLO/Secret/network.

**Tình huống C: một digest triển khai nhiều environments.** Consumer ở staging và production có owner/SLA/exception khác nhau; không gán một approval staging cho production.

**Tình huống D: team đã rời tổ chức.** Image và Deployment còn hoạt động, team ID bị xóa; phải đánh dấu orphan/transfer, không tự quy mọi asset cho platform.

**Tình huống E: image signed nhưng registry repository owner khác người ký.** Publisher/custodian, signing identity, workload consumer và risk approver phải được liên kết nhưng **không đồng nhất**.

## 9. Workload ownership: điểm neo phù hợp là service, không phải Pod

Một workload có thể là Deployment, StatefulSet, DaemonSet, Job/CronJob hoặc Docker Compose service. Service catalog entry thường ổn định hơn Pod UID.

Inventory ứng dụng nên chứa:

| Trường | Ví dụ | Lý do |
| --- | --- | --- |
| `service_id` | `svc-orders-lab` | Khóa duy nhất của dịch vụ |
| `owner_team_id` | `team-orders-lab` | Accountable cho runtime/app risk |
| `operating_team_id` | `team-platform-lab` | Operator có trách nhiệm rõ |
| `oncall_route_id` | `pager-route-orders-lab` | Escalation khi alert/CVE |
| `criticality` | `LOW_LAB` | SLA và remediation priority |
| `data_classification` | `SYNTHETIC_ONLY` | Điều khiển Secret/storage/log |
| `environment` | `dedicated-sandbox` | Không nhầm production |
| `cluster_id` | `sandbox-cluster-id` | Tránh trùng context/cluster name |
| `namespace` | `gov002-lab` | Kubernetes scope |
| `controller_kind/name/uid` | `Deployment/gov002-demo/<UID>` | Workload thực trên API |
| `desired_image_digest` | artifact digest theo GitOps | Source-of-truth desired |
| `observed_image_ids` | Actual CRI status imageID | Phát hiện drift |
| `controls_required` | `CTRL-PSA-001, CTRL-IMG-001` | Control coverage |
| `last_verified_utc` | timestamp collection | Đánh giá độ mới dữ liệu |

**Không đặt số điện thoại/email cá nhân và thông tin khách hàng vào public Pod label.** Dùng team slug/coded catalog ID và truy route trong hệ thống phân quyền.

## 10. Control ownership: thiết kế, thực thi, giám sát, kiểm chứng và ngoại lệ

Một control phải có **mục tiêu**, **đối tượng áp dụng**, **enforcement point**, **operator**, **evidence** và **đường xử lý khi thất bại**.

Ví dụ:

| Control ID | Mục tiêu | Accountability | Enforcement / operator | Validation & escalation |
| --- | --- | --- | --- | --- |
| `CTRL-IMG-001` | Chỉ deploy image theo digest/signature/provenance đã duyệt | Supply-chain Security | CI/Admission do Platform vận hành | Policy denial tests + registry audit; alert AppSec |
| `CTRL-VULN-001` | Cảnh báo/vá CVE theo rủi ro | Service owner cho artifact của mình; baseline owner cho base | Image scanner + CI team | Scan/SBOM digest + remediation tickets |
| `CTRL-PSA-001` | PSS Restricted ở namespace phù hợp | Cluster Security owner | Kube admission/namespace owner | Server dry-run positive/negative và exemptions |
| `CTRL-RBAC-001` | Least privilege cho human/workload identity | Identity Governance | IAM/Kubernetes RBAC operators | Effective permission tests + audit |
| `CTRL-SEC-001` | Secret rotation và hạn chế mounts | Service owner / Identity owner theo scope | Vault/External Secrets operators | Issuer revoke, mount/permission checks |
| `CTRL-NET-001` | Chặn egress ngoài dependencies | Service owner xác định flows; Network Security accountable cho network baseline | CNI/VPC policy operator | Allowed/denied dataplane tests |
| `CTRL-RUN-001` | Phát hiện runtime process/file drift | SOC Detection Engineering | EDR/Falco DaemonSet operator | Benign E2E signal + dropped-event metric |
| `CTRL-IR-001` | Containment, evidence và recovery có phê duyệt | Incident Response owner | SOC/SRE/Platform | Diễn tập runbook, signoff và postmortem |
| `CTRL-BACKUP-001` | Restore data đúng RPO/RTO và integrity | Data service owner | DBA/CSI/Backup team | Restore rehearsal và checksum/integrity |

Trong tổ chức thực tế, responsibility có thể chia khác. Bảng trên là **mô hình ví dụ**, không tạo quyền IAM/RBAC, không phải bằng chứng control đã enforce.

## 11. RACI: kiểm soát trách nhiệm mà không bỏ quên người quyết định

RACI (Responsible / Accountable / Consulted / Informed) phải gắn vào **outcome** chứ không chỉ gắn nhãn cho nhóm.

| Công việc/Quyết định | App/service team | Base/Build team | Platform/SRE | Security/AppSec | Identity/IR |
| --- | --- | --- | --- | --- | --- |
| Vá code/dependency app | **A/R** | C | C | C | I |
| Phát hành base image đã vá | C | **A/R** | C | C | I |
| Rebuild/rollout app digest mới | **A** | C | **R** | C | I |
| Thiết kế cluster PSA baseline | C | I | R | **A** | C |
| Kiểm chứng network policy theo dependency | **A** | I | R | C | C |
| RBAC workload/service credential scope | **A** | I | R | C | **R** |
| Vận hành runtime sensor pipeline | C | I | R | **A** | C |
| Chấp nhận ngoại lệ security control | C | C | C | **A** theo ủy quyền | C |
| Chỉ huy sự cố lớn và containment | R | C | R | C | **A** |
| Kiểm chứng restore dữ liệu app | **A** | I | R | C | C |

Đây là phân vai giả định. **Một công việc có thể có nhiều R nhưng nên chỉ có một A**; nếu “RBAC scope” thuộc Identity Governance theo chính sách doanh nghiệp, đổi RACI rõ ràng thay vì giữ bảng ví dụ làm mặc định. Việc mô hình hóa A/R không có nghĩa một team được tự vượt quy trình phân quyền/phê duyệt.

### 11.1. Quyết định ngoại lệ không tự động thuộc service owner

Service owner chịu trách nhiệm nghiệp vụ, nhưng quyền chấp nhận rủi ro của một control do tổ chức phân cấp. Ví dụ miễn áp image signature có thể cần Security risk approver, Platform và Data Protection consulted, expiry và compensating controls. **Không cho bất kỳ app team nào tự gắn label “exception=true” rồi bypass admission.**

## 12. Chu trình xây dựng một ownership record đáng tin

```mermaid
flowchart TD
  A["Service catalog: owner team + service ID"] --> B["Repository/build pipeline + CODEOWNERS"]
  B --> C["OCI image digest + SBOM/provenance/registry"]
  C --> D["GitOps desired workload + image refs"]
  D --> E["Admission: kiểm owner metadata và policy"]
  E --> F["K8s API/CRI: controller UID, Pod UID, imageID"]
  F --> G["Control inventory + evidence + runtime telemetry"]
  G --> H{"Mapping & owner còn hiệu lực?"}
  H -->|"Đúng"| I["Monitor, review, renew ownership"]
  H -->|"Không"| J["Orphan/drift ticket, escalation, SLA"]
  J --> A
```

**Lưu ý:** sơ đồ chỉ là luồng thông tin, không mặc định Kubernetes webhook/CI đã cài sẵn. Mọi bước được chấp nhận phải có source, timestamp, identity được ủy quyền và mapping từ desired tới observed.

## 13. Bộ câu hỏi trước khi gán owner

1. Ai quyết định thay đổi image/artifact? Ai có quyền ký/promotion?
2. Ai chịu trách nhiệm khi CVE phát hiện trên base image, khi app chưa rebuild và khi workload production chưa rollout?
3. Team nào sở hữu service catalog entry, SLO, dữ liệu và incident on-call?
4. Deployment đang được quản lý bởi controller/GitOps nào; ai có quyền review thay đổi?
5. Pod nào thật đang dùng digest cũ? Có init/sidecar images khác cần kiểm tra không?
6. Control bắt buộc nào áp theo environment, data classification, runtime/OS?
7. Ai định nghĩa network dependencies và ai vận hành CNI enforcement?
8. Ai sở hữu ServiceAccount scope và external cloud IAM roles, rotation/incident access?
9. Ai tạo control exceptions, ai phê duyệt, hạn và evidence kiểm chứng ra sao?
10. Nếu owner team bị xóa/không có on-call, escalation thuộc tuyến nào và ai tiếp nhận tạm thời?
11. Dữ liệu ownership do hệ thống đáng tin tạo hay chỉ do actor tự sửa annotation?
12. Review gần nhất lúc nào? Có commit/approval/attestation gắn với record không?
13. Ai xác minh action đã hoàn thành trên **actual runtime**, không chỉ merge PR?
14. Khi xảy ra incident ngoài giờ, ai được gọi trước và ai được phép ra quyết định containment?

Nếu không trả lời được các câu quan trọng, asset cần trạng thái **UNKNOWN/ORPHAN_CANDIDATE** và một escalation owner, không điền “platform” tự động để dashboard có vẻ đầy đủ.


## 14. Chuẩn metadata: tên, khóa, nguồn và giá trị có kiểm soát

Để truy vấn được bằng công cụ, cần schema thống nhất; đồng thời đừng biến Kubernetes labels thành một CMDB hoàn chỉnh.

Một convention minh họa trên workload lab:

| Trường | Chức năng | Nguồn được phép |
| --- | --- | --- |
| `app.kubernetes.io/name` | Tên logic của app | Manifest/GitOps đã review |
| `app.kubernetes.io/part-of` | Ứng dụng/hệ thống lớn hơn | Service catalog + GitOps |
| `app.kubernetes.io/managed-by` | Công cụ áp dụng (ví dụ GitOps) | Deployment pipeline được ủy quyền |
| `governance.example.invalid/service-id` | Service catalog lookup key | Catalog sync từ pipeline tin cậy |
| `governance.example.invalid/owner-team` | Team slug ổn định | Catalog mapping được kiểm tra |
| `governance.example.invalid/criticality` | Mức ưu tiên phục vụ risk policy | Service owner/risk registry |
| `governance.example.invalid/environment` | sandbox/staging/prod | Cluster/environment policy |
| `governance.example.invalid/change-id` | Tham chiếu change approval | GitOps/CI run metadata (annotation nếu dài) |
| `governance.example.invalid/control-profile` | Profile controls theo môi trường | Platform/Security policy catalog |

**Các tiền tố `governance.example.invalid/*` chỉ là ví dụ hợp lệ về cú pháp DNS-subdomain của Kubernetes label keys**, không là dịch vụ DNS tồn tại, và không được tự giả là Kubernetes built-in labels. Labels có giới hạn chiều dài/charset; các chuỗi dài, URI/ticket/context phức tạp nên lưu vào catalog hoặc annotation có chính sách, không nhồi vào label.

### 14.1. Label/annotation không tự mang quyền

Label có ích cho search và policy selection, nhưng có thể bị bất kỳ principal nào có `update/patch` resource tương ứng thay đổi nếu thiếu bảo vệ bổ sung. Một annotation như `security-approved=true` do client viết **không chứng minh** đã được Security duyệt. Enforcement cần:

- kiểm nguồn catalog có quyền và mã dịch vụ hợp lệ;
- chỉ role/deployer được ủy quyền viết metadata quyết định policy;
- admission validation/immutable metadata rules hoặc GitOps reconciliation theo thiết kế;
- audit identity, change record và time;
- không để một exception gắn label tự động bỏ qua các policy quan trọng.

### 14.2. Ví dụ PodSpec ghi metadata để truy vết

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: governance-orders-lab
  namespace: gov002-lab
  labels:
    app.kubernetes.io/name: governance-orders-lab
    app.kubernetes.io/part-of: learning-commerce
    governance.example.invalid/service-id: svc-orders-lab
    governance.example.invalid/owner-team: team-orders-lab
    governance.example.invalid/environment: sandbox
spec:
  replicas: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: governance-orders-lab
  template:
    metadata:
      labels:
        app.kubernetes.io/name: governance-orders-lab
        governance.example.invalid/service-id: svc-orders-lab
        governance.example.invalid/owner-team: team-orders-lab
        governance.example.invalid/environment: sandbox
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
          image: busybox:1.36.1
          command: ["/bin/sh", "-ec"]
          args: ["echo GOV002_LAB_READY; exec sleep 900"]
          resources:
            requests: {cpu: 25m, memory: 16Mi}
            limits: {cpu: 100m, memory: 64Mi}
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
```

**Lưu ý:** label chứa giá trị giả để dạy truy vết, không đủ chứng minh đã được catalog xác nhận. `busybox:1.36.1` là tag phục vụ demo, không phải image trust pin; trong pipeline thật cần immutable digest với signature/provenance verified. Manifest trên không cấp quyền RBAC hoặc bảo đảm network isolation; người học chỉ apply trong namespace test được phê duyệt.

## 15. Phân biệt metadata khai báo với dữ liệu từ runtime

Một manifest có thể ghi đúng owner/team, nhưng Pod thực tế chạy trên cluster khác, imageID khác hoặc bị controller thay đổi.

| Nguồn | Nói được điều gì | Chưa xác minh điều gì |
| --- | --- | --- |
| Repository file | Chủ đích Git revision | Cluster đã apply đúng? |
| GitOps desired state | Version/revision mong muốn | Có drift, manual hotfix hay policy mutation không? |
| Deployment metadata | Controller fields hiện có | Có mapping thực tới service catalog không? |
| Pod metadata/ownerReferences | Pod instance, controller parent | Owner team/on-call/risk authority |
| Pod `status.containerStatuses[*].imageID` | Image thực được CRI báo | Signature, sạch malware, provenance |
| Registry signature/SBOM | Attested artifact theo digest | Pod nào tiêu thụ, service data/risk |
| API audit | Principal gọi API và thời điểm | Principal là accountable owner không? |
| Docker inspect | Image ID, mount, env/config, container state | Catalog ownership hoặc release approval |
| EDR/Falco logs | Runtime behavior theo sensor scope | Không có event = không có compromise? |
| Ticket/exception register | Thông tin approval/budget/expiry | Control thực đã enforce hay chưa? |

Một quy trình kiểm chứng hữu ích luôn có ít nhất hai chiều: **desired → observed** để phát hiện drift; **observed → authoritative owner** để phát hiện workload vô chủ. Hai chiều phải gắn timestamp, scope và identity.

## 16. Đảm bảo khóa mapping chính xác khi môi trường thay đổi

### 16.1. Không dùng tên Pod làm khóa dài hạn

Pod của Deployment thường được thay khi rollout; Pod name/UID và container ID thay, nhưng service catalog ID và workload owner có thể ổn định. Đừng ghi ticket CVE cho “Pod abc-xyz” làm đối tượng cuối cùng; dùng service/environment/controller/digest, liên kết Pod instances làm bằng chứng.

### 16.2. Docker container labels cần ngữ cảnh

Docker hỗ trợ container labels; có thể gán `--label governance.example.invalid/service-id=...` khi tạo. Nhưng label tự khai qua CLI không có trust mạnh: cần container orchestrator/approved provisioning identity và registry metadata đối chiếu.

### 16.3. CronJob/Job và workload ngắn hạn

Với Jobs/CronJobs, Pod có thể không còn lúc scanner quét. Owner là **job template, CI pipeline, schedule, namespace và image digests**, đồng thời cần retention hợp lý của API/audit logs. Không bỏ qua workloads ngắn hạn trong coverage denominator.

### 16.4. Helm, Operators và CRDs

Với chart/operator-generated Deployments, owner của CRD/operator không nhất thiết owner nghiệp vụ của workload được sinh. Cần link custom resource → generated Deployment/Pod → service catalog, và ghi controller-generated defaults/admission mutations. Xóa hoặc sửa trực tiếp object được operator quản lý có thể bị reconcile lại; patch source ở tầng đúng.

## 17. Chủ sở hữu được gắn ở đâu trong GitOps?

GitOps có thể là nơi triển khai **desired state**, nhưng quyền quyết định security requirement vẫn cần tách:

- **Repository reviewer:** duyệt kustomize/Helm values, image reference, resource/label, securityContext.
- **Service owner:** xác nhận release, dependencies, data classification và risk.
- **Platform owner:** quản lý namespace, image registry policy, admission, CNI và Kubernetes controllers.
- **Security control owner:** quản lý policy-as-code, yêu cầu nào bắt buộc và cách test.
- **CI/GitOps operator:** xác nhận identity pipeline, commit/revision signed, approver và actual sync result.
- **Auditor/reviewer:** kiểm evidence, owner stale/unknown, exceptions và drift.

### 17.1. Trạng thái cần đối chiếu

```text
Approved Git commit & catalog service_id
          ↓
Rendered manifests (Helm/Kustomize)
          ↓
Admission decisions + mutation record
          ↓
Deployment/StatefulSet/Job desired spec
          ↓
Actual Pods/containerIDs/imageIDs
          ↓
Runtime/security telemetry & control evidence
          ↓
Owner dashboard: mapping and drift
```

Không coi `git blame` tác giả cuối cùng là người chịu trách nhiệm thực chất. Người đổi YAML có thể là CI bot, dependency update automation hoặc SRE đang xử lý incident.

## 18. Tách quyền viết metadata, quyền chấp nhận rủi ro và quyền bypass

Một nguyên tắc governance quan trọng là **separation of duties**:

| Quyền | Nên thuộc | Rủi ro nếu gộp |
| --- | --- | --- |
| Đăng ký service/team owner | Catalog maintainer + service approver | Tự khai owner giả để né risk |
| Commit Deployment | App/GitOps contributor được review | Tự triển khai image chưa xét |
| Ký/promote image | Release automation được kiểm soát | Key compromise, self-approval |
| Thay admission exemptions | Security/Platform theo change control | Tắt toàn bộ controls |
| Tạo scoped exceptions | Requester đề xuất, risk authority duyệt | “Exception=true” do người dùng tự ghi |
| Revoke credentials | Identity operator có approval/log | Incident response không thể kiểm chứng old token |
| Sửa detection rules | SOC detection team theo review | Mute alert để né ticket |
| Xác minh fix | Independent reviewer hoặc owner được ủy quyền | Self-certify không có test |

RBAC/ABAC/IAM trong hệ thống cần phản ánh các ranh giới này. **Owner label là dữ liệu quản trị, không phải authorization grant**, và không thay review/quyền của Kubernetes API server.

## 19. Mô hình trạng thái ownership và chuyển giao

Một asset ownership record có thể theo state machine:

```mermaid
stateDiagram-v2
  [*] --> PROPOSED
  PROPOSED --> VERIFIED: owner + authoritative source confirmed
  VERIFIED --> ACTIVE: asset deployed/published
  ACTIVE --> REVALIDATE: review due / team changed / drift
  REVALIDATE --> ACTIVE: fresh approval and evidence
  REVALIDATE --> TRANSFER_PENDING: team reorg
  TRANSFER_PENDING --> ACTIVE: new owner accepts
  ACTIVE --> ORPHAN_CANDIDATE: missing/invalid owner
  ORPHAN_CANDIDATE --> ACTIVE: owner found + verified
  ORPHAN_CANDIDATE --> RETIRE_REVIEW: asset not needed
  ACTIVE --> RETIRE_REVIEW: decommission proposed
  RETIRE_REVIEW --> RETIRED: no consumers + cleanup verified
```

Các state là convention minh họa; triển khai thực phải có approval/identity audit và nghĩa vụ lưu trữ. **Không xóa artifact đang được tải hoặc workload còn xử lý dữ liệu chỉ vì record chuyển thành ORPHAN_CANDIDATE.** Đánh giá blast radius và retention trước cleanup.

### 19.1. Khi nhóm cũ giải thể

1. Inventory image repositories/digests, workloads, Secrets, service accounts, dashboards/alerts và controls do team cũ đứng tên.
2. Xác định business owner hiện tại và người tiếp nhận tạm thời; ghi exception nếu chưa tìm được.
3. Chuyển ownership bằng ticket được hai bên/authority phê duyệt.
4. Kiểm quyền CI/registry/namespace/backup/incident routes; revoke identities cũ hợp lệ.
5. Verify actual running workloads, remediations còn mở và on-call route.
6. Không tự đổi label bằng account admin rồi tuyên bố chuyển giao xong nếu catalog/permissions vẫn cũ.

## 20. Quản lý image vulnerability: owner theo tầng

Khi CVE được báo cho một digest:

```text
Scanner finding for OCI digest X
  ├── Base image owner: publishes patched digest Y
  ├── App image publisher: rebuilds X → Z using Y
  ├── Registry/release owner: verifies signature/provenance and promotion
  ├── Workload owners: update desired image ref and rollout Z
  ├── Platform: observes actual Pod imageIDs, admission policy
  └── Security: validates exploitability, exception, SLA and evidence
```

**Đừng đóng finding của workload chỉ vì base digest mới đã có.** Phải chứng minh mỗi running workload đã dùng bản app phù hợp (hoặc đã decommission), kèm exceptions còn hiệu lực và test liên quan.

### 20.1. SLA khắc phục gắn risk và environment

Ví dụ **không phải tiêu chuẩn bắt buộc**:

| Tình huống | Định hướng ưu tiên | Người chịu trách nhiệm |
| --- | --- | --- |
| Active exploitation + exposed critical service | Incident response khẩn theo tình huống | Incident commander + service owner |
| Critical CVE, exploitable path và privileged workload | Ưu tiên cao, scope node/secrets | Service/AppSec/Platform |
| High CVE ở library không được gọi | Xem context/exploitability, vẫn track remediation | App owner + AppSec |
| Base image CVE ảnh hưởng hàng trăm consumers | Base owner fix + fanout rebuild/rollout tickets | Base owner + service owners |
| False-positive scanner/CVE not applicable | Ghi evidence và thời hạn review | Security reviewer + service owner |
| End-of-life image/repository | Migration/decommission theo risk | Publisher + consumers |

Con số “24 giờ/7 ngày/30 ngày” phải đến từ chính sách tổ chức và risk tier, không tự coi một SLA phổ quát áp mọi CVE. Dù đặt SLA nào, owner dashboard phải theo dõi **thời điểm first detected, due, fix artifact và actual deployed evidence**.

## 21. SBOM, license, provenance và signing: mỗi item có owner riêng

- **SBOM producer:** build/publisher team, chịu trách nhiệm completeness/format và gắn đúng artifact digest.
- **SBOM consumer:** AppSec/scanner service dùng SBOM đánh giá CVE/license, kiểm freshness và mapping.
- **Provenance signer/CI owner:** bảo vệ builder identity, keys, attestations và trusted release workflow.
- **Image release authority:** duyệt promotion vào staging/production, pin digest và registry allowlist.
- **License/compliance owner:** rà điều kiện sử dụng và nguồn package theo chính sách pháp lý/tổ chức.
- **Workload owner:** chấp nhận bản triển khai dùng artifact đã duyệt, vá/rollout theo risk.
- **Control owner:** xác minh gate (SBOM required, signature required, provenance subject matched) bằng test và evidence.

### 21.1. Các kiểm tra tuyệt đối không hoán đổi

“Có SBOM” không chứng minh không có CVE. “Image ký hợp lệ” không chứng minh signer/builder được ủy quyền. “Scan xanh” không chứng minh runtime không bị chỉnh. “Provenance tồn tại” không chứng minh Pod thực sự sử dụng digest đó. **Mỗi assertion phải có oracle và owner của control**.

## 22. Workload identity, Secrets và dữ liệu nhạy cảm

Service owner có thể sở hữu business data, nhưng cấp/thu hồi quyền cloud/DB/Kubernetes API là công việc liên nhóm:

| Đối tượng | Ai định nghĩa scope? | Ai vận hành cơ chế? | Bằng chứng |
| --- | --- | --- | --- |
| Kubernetes ServiceAccount | App service owner + Platform/IAM review | Kubernetes RBAC operator | SA ref, RoleBindings, SubjectAccessReview |
| Cloud workload identity | Service owner nêu use case | Cloud/IAM security | Role trust policy, token issuance/denial logs |
| Database credential | DB data owner + service owner | DB/Secret vault operator | Issuer rotate/revoke, consumer tests |
| Registry pull identity | Registry/Platform + service owner | Registry/CI operators | Access audit, scope of token |
| TLS/PKI key | PKI policy owner + app owner | CA/mesh/Secrets operators | Certificate issuance/expiry/revocation |
| Backup encryption keys | Data governance + Security | KMS/backup operators | Access logs, rotation and restore tests |

**Không nhầm:** `automountServiceAccountToken: false` loại bỏ việc tự động mount projected Kubernetes API token theo cấu hình, **không** tự chặn metadata service/cloud IAM nếu node/platform cho phép, không chứng minh không có Secret qua `env`/volume. Ownership phải bao phủ mọi đường identity chính.

### 22.1. Ai được xem Secret để điều tra?

Người “sở hữu” workload **không mặc nhiên có quyền đọc tất cả Secret values**. RBAC/approval, break-glass audit, data sensitivity và least privilege vẫn có hiệu lực. Bảng owner/report chỉ lưu Secret **reference, issuer/role, classification, expiry**; không in token, password hoặc private key.

## 23. Control catalog: mỗi kiểm soát phải có vòng đời và kết quả kiểm thử

Một control inventory record chuẩn:

```yaml
control_id: CTRL-PSA-001
control_name: restrict_privileged_pods
objective: deny privileged workload submissions
scope:
  environment: sandbox
  namespaces_selected_by: platform_policy_inventory
  node_os: linux
accountable_team_id: team-security-platform
operator_team_id: team-kubernetes-platform
verifier_team_id: team-appsec-review
evidence_owner_team_id: team-security-telemetry
enforcement_point: kubernetes_pod_security_admission
expected_positive_test: restricted-compliant-pod-allowed
expected_negative_test: privileged-pod-denied-by-psa
exception_policy_id: EXCEPTION_POLICY_REFERENCE
last_verified_utc: REPLACE_WITH_REAL_UTC
status: PROPOSED_NOT_PRODUCTION_VERIFIED
```

Đây là **mẫu dữ liệu quản trị**, không phải CRD hoặc chứng nhận compliance. `status` trong ví dụ thuộc catalog mẫu, **không liên quan YAML metadata của bài học**. Phải ghi evidence từng test trên cluster thật, phân biệt fail do RBAC/webhook timeout/scheduler với deny đúng Pod Security Admission.

## 24. Ai sở hữu một NetworkPolicy?

NetworkPolicy có thể được tạo bởi app team, GitOps platform hoặc network security controller; nhưng ba mục tiêu khác nhau cần định rõ:

1. **Dependency decision:** service owner biết app cần kết nối DNS, DB, queue và API nào.
2. **Policy intent/baseline:** Network Security owner định nghĩa boundary egress/ingress và các ngoại lệ.
3. **Dataplane operation:** CNI/platform owner bảo đảm plugin thực thi; theo dõi policy additive, node OS và dropped flow events.
4. **Validation:** người kiểm chứng dùng allowed/denied test endpoints thật đang khỏe và network telemetry.
5. **Incident response:** ai có quyền chặn egress ngay, ai phê duyệt phục hồi, ai giữ flow logs.

Một Kubernetes NetworkPolicy object đã tồn tại **không chứng minh** traffic đã bị deny; cần test positive/negative và CNI evidence. Và không thể giả định “policy deny của AppSec thắng mọi allow khác” vì NetworkPolicy thường có tính **additive**.

## 25. Ownership theo môi trường và dữ liệu: không sao chép approval

Cùng một service:

- **Sandbox:** dữ liệu giả, rủi ro thấp, team có thể thử PSS/admission, CI policy fixtures.
- **Staging:** test identity/network giống production một phần nhưng không dùng real secrets/customer exports tùy tiện.
- **Production:** approvals, data classification, rollback/incident playbook, SLO, PagerDuty/on-call, retention và risk signoff nghiêm ngặt hơn.
- **Shared base/cluster components:** system DaemonSets, ingress/CSI/CNI/EDR thuộc platform, không tự gán cho mọi application team.
- **Ephemeral CI Jobs:** có thể chạy vài phút nhưng vẫn cần image owner, pipeline identity, permissions và logs/retention.

Việc thêm `environment=staging` vào label **không làm workload thực thuộc staging** nếu API context là cluster production. Phải đối chiếu cluster identity, namespace policy, GitOps target và actual node/CRI.


## 26. Quy trình inventory: từ nguồn khai báo tới runtime và ngược lại

### 26.1. Đi xuôi: catalog → build → runtime

1. Lấy danh sách service IDs và owner teams còn hiệu lực từ catalog được cấp quyền.
2. Liên kết repository/build pipeline và các image digests được phát hành; giữ bản ghi source/builder attestation và registry.
3. Lấy desired workload manifests/GitOps targets, namespace, cluster và image reference.
4. Tra actual Kubernetes controllers, Pod UIDs/containerIDs/imageIDs và labels/annotations hiện tại.
5. Join theo **service ID + scope environment + approved controller mapping**, không theo tên Pod ngắn hạn.
6. So image digests: desired vs observed; phân loại rollout đang diễn ra, image index/platform differences, hoặc drift.
7. Join required controls theo criticality/data classification; đối chiếu policy/gate/telemetry evidence.
8. Xuất các cases unmatched, stale, conflicting owner hoặc control unavailable để review.

### 26.2. Đi ngược: runtime → catalog

1. Lấy tất cả controller-managed workloads/Jobs/DaemonSets trong cluster theo quyền kiểm kê.
2. Chỉ giữ metadata cần thiết; **không** dump toàn bộ Secret objects hay .env của containers.
3. Truy Pod → ownerReferences → controller/Job/CRD, environment/namespace.
4. Dò `service-id` khai báo, nhưng bắt buộc kiểm mapping catalog và trusted source.
5. Workload không có mapping hoặc owner invalid = **ORPHAN_CANDIDATE**; chưa tự xóa.
6. Image digest không thuộc approved publisher hoặc không thấy provenance = **ARTIFACT_UNVERIFIED**.
7. Control không có owner/telemetry hoặc exemption hết hạn = **CONTROL_GAP**.
8. Phát ticket với evidence (IDs/timestamps), tuyến tạm để nhận alert và người phê duyệt xử lý.

**Một inventory chỉ đi xuôi sẽ bỏ sót shadow workloads. Một inventory chỉ đi ngược có thể không thấy image ở registry chưa deploy hoặc CI Jobs đã hoàn tất.** Dùng cả hai và thời điểm chụp nhất quán.

## 27. Ma trận tình huống owner thiếu, sai và mâu thuẫn

| Trường hợp | Dấu hiệu | Phản ứng phù hợp |
| --- | --- | --- |
| Không có `service-id` | Deployment không label | Đối chiếu GitOps/catalog; khi chưa rõ, orphan candidate |
| `service-id` không tồn tại | Label trỏ mã đã xóa | Block promotion theo policy nếu áp dụng; escalation |
| `owner-team` không khớp catalog | Manifest khai team-B, catalog ghi team-A | Không tự chọn một; review change/provenance |
| Owner team tồn tại nhưng không có on-call | Alert route trống/stale | Thiết lập temporary routing + transfer ticket |
| Base image owner còn nhưng app team mất | Artifact xây được, runtime thiếu người nhận CVE | App ownership reassign trước “remediated” |
| Có nhiều service IDs trên một image | Shared library/base image | Publisher owner chung + consumers owner riêng |
| Có nhiều owners ngang nhau nhưng không A | Ticket bị “ping-pong” | Tổ chức chỉ định accountable per decision |
| User tự thêm `approved=true` | Self-declared exception | Không chấp nhận, cần risk authority verified |
| Audit principal là bot | CI bot patch Deployment | Tra change approval/GitOps, không gán bot làm owner |
| Pod UID đổi sau rollout | Controller tạo Pod mới | Liên kết service/controller, lưu UID lịch sử |
| Control owner không biết sensor bị lỗi | Không có event nhưng dashboard xanh | Fail coverage, owner vận hành và owner control phối hợp |
| Team bàn giao nhưng quyền cũ còn | GitOps/catalog mới, RBAC/registry vẫn cũ | Chặn/rotate grant cũ và kiểm tra quyền hiệu lực |

**Chọn mức nghiêm trọng theo hậu quả:** một orphan Pod chứa Secret và mở egress ở production quan trọng hơn một demo image chưa được deploy. Không dùng một điểm số duy nhất thay đánh giá data classification và exposure.

## 28. Ngoại lệ control: không có owner thì không có chấp nhận rủi ro hợp lệ

Một exception request cần:

```yaml
exception_id: EX-GOV002-LAB-001
requested_by_team: team-orders-lab
scope:
  environment: sandbox
  service_id: svc-orders-lab
  control_id: CTRL-IMG-001
  workload_ref: governance-orders-lab
reason: TEST_ONLY_FOR_DOCUMENTATION
risk_assessment_ref: RISK-TICKET-REFERENCE
compensating_controls:
  - dedicated_lab_no_prod_network
  - time_bounded_review
approver_role: authorized-security-risk-owner
approval_record: PENDING_APPROVAL
expires_utc: REPLACE_WITH_APPROVED_TIME
verification_owner_team: team-appsec-review
state: PROPOSED_NOT_APPROVED
```

Đây là request giả, **không tự bypass** control. Bản exception hợp lệ phải xác định control đang bị miễn, scope hẹp tới image digest/workload/namespace/environment và tác động dữ liệu; không dùng wildcard toàn cluster. Thời điểm hết hạn được **hệ thống enforce/monitor**, không chỉ ghi ngày vào ticket.

### 28.1. Vòng đời exception

1. Owner asset đề nghị và chỉ ra lý do không thể khắc phục ngay.
2. Control owner đánh giá ảnh hưởng/compensating controls.
3. Risk acceptance authority được ủy quyền duyệt hoặc từ chối.
4. Platform thực thi exception theo scope **đúng với approval**, trong nguồn tin cậy.
5. CI/admission/sensor lưu evidence về rule, exception ID, các resources bị ảnh hưởng.
6. Theo dõi expiry, reminders và yêu cầu khắc phục.
7. Thu hồi exception khi fix hoàn tất hoặc hết hạn; negative test chứng minh policy lại deny.
8. Audit mọi lần gia hạn và owner của quyết định.

**Chú ý:** policy exceptions có thể bị exploit như một “cửa hậu” nếu service owner có quyền tự tạo/đổi label kích hoạt bypass. Validation phải kiểm identity/approval provenance, không chỉ tên label.

## 29. Mô hình hóa nghĩa vụ kiểm chứng theo criticality

Một workload prod lưu PII, app sandbox chứa dữ liệu giả và CI Job ephemeral không cần cùng checklist chi tiết, nhưng **đều cần owner**.

| Thuộc tính rủi ro | Thay đổi yêu cầu kiểm soát | Ví dụ evidence |
| --- | --- | --- |
| Internet exposure | Chặt ingress/egress, runtime detections, WAF/API auth | Route inventory + E2E allow/deny |
| Production data | Secret/DB/backup encryption, data access, retention | IAM reviews, restore/rotation logs |
| Privileged/host access | Tăng đánh giá threat boundary và node scope | Admission review, node policy/sandbox evidence |
| Shared base image | Fanout CVE patch và consumer inventory | Digest graph, rebuild/rollout status |
| Runtime critical SLO | Canary, incident route, backup owner | Readiness/availability, recovery drills |
| Regulated data | Privacy/legal/control reporting và access minimization | Approval/retention attestation |
| Short-lived Job | CI/pipeline ownership, logs/artifact retention | Source commit, job UID, audit evidence |
| Deprecated workload | Decommission, revoke identity và archive proof | Cleanup/owner signoff |

Không hardcode “criticality=HIGH” trong chính Pod để tự cấp exception/giảm controls; classification phải đến từ catalog/risk authority được duyệt.

## 30. Quy trình điều chỉnh khi phát hiện drift

Drift có thể là:

- desired image digest khác actual Pod imageID;
- owner label trên Pod khác Deployment template hoặc catalog;
- ServiceAccount/RoleBinding hoặc egress policy rộng hơn baseline;
- control bị disabled/exception hết hạn;
- registry publisher/release identity thay không có approval;
- controller mới sinh trong cluster không khớp GitOps registry.

### 30.1. Phân loại drift

| Loại | Ví dụ | Action |
| --- | --- | --- |
| **Expected transient** | RollingUpdate có Pods chạy digest cũ/mới trong cửa sổ được duyệt | Theo dõi deadline, không báo lỗi vĩnh viễn |
| **Data formatting** | Label team slug đổi qua transfer có ticket | Đồng bộ catalog + manifests, ghi version |
| **Configuration drift** | Human patch trực tiếp rồi GitOps không biết | Diff, revert/approve theo policy |
| **Unauthorized change** | Image/SA/policy khác desired, audit không có approval | Containment/incident triage nếu rủi ro cao |
| **Stale owner** | On-call route không còn team hợp lệ | Governance escalation |
| **Telemetry gap** | Sensor mất events/control evidence cũ | Không PASS, owner control/operator điều tra |

Đừng tự rollback Pod khi còn evidence volatile hoặc khi GitOps desired state cũng đã bị chiếm; phối hợp IR. Một drift detector **không** có quyền xóa workload production mặc định.

## 31. Tổ chức phản hồi CVE và Security Incident bằng ownership graph

Trong một incident:

```text
Alert: suspicious process on Pod UID P
    ↓
P → owner ReplicaSet R → Deployment D → service ID S
    ↓
S → accountable owner team + oncall route
    ↓
Pod actual imageID I → OCI digest + image publisher
    ↓
S/I → required controls + exemptions + status
    ↓
Incident commander coordinates app, platform, IAM, SOC
    ↓
Preserve → contain → remediate → validate → evidence → CAPA
```

**Lưu ý:** Pod ownerRefs có thể đã biến mất nếu Pod bị xóa/GC; duy trì inventory lịch sử có retention phù hợp. API audit principal/EDR user không tự là service owner. Nếu endpoint chứa credentials, gán Identity owner/Secret issuer vào graph để xác định ai revoke token, không chỉ ai restart Deployment.

### 31.1. Quy tắc xử lý orphan khẩn

Nếu thấy một workload không owner đang dùng hostPath/privileged, token rộng, image lạ hoặc customer data, không gán cho team ngẫu nhiên. Escalate tới incident commander và platform on-call theo urgency, giữ evidence Pod UID/container ID/image digest/audit trước khi containment nếu an toàn. Quyền ownership transfer và điều tra compromise là hai quy trình liên quan nhưng tách biệt.

## 32. Các KPI quản trị bảo mật có ích

| Metric | Cách tính khái niệm | Dễ bị làm sai |
| --- | --- | --- |
| Image ownership coverage | Verified active artifact digests / active digests tổng | Đếm tag thay digest; bỏ image chưa deploy |
| Workload ownership coverage | Verified service mappings / workloads đang hoạt động | Bỏ CronJob/daemon/short-lived Jobs |
| Control ownership coverage | Controls có A/R/verifier/evidence route / controls bắt buộc | Đếm control chỉ có người viết YAML |
| On-call coverage | Active services có route được test / tổng | Team slug tồn tại nhưng pager không hoạt động |
| Orphan dwell time | Thời gian từ phát hiện orphan đến accepted owner | Tự gán platform và coi như xong |
| Stale owner rate | Owner records quá review/invalid | Không đo hiệu lực permissions thực |
| Image CVE remediation lead time | Từ first detection đến **actual workload** dùng fixed image | Đóng ticket khi base image push |
| Exception overdue rate | Exceptions hết hạn mà control chưa được khôi phục | Ghi expiry trong file nhưng không enforce |
| Policy test coverage | Verified allow+deny cases / required control cases | Coi schema/RBAC deny là policy PASS |
| Signature/provenance coverage | Actual deployed digests được verify / all deployed | Chỉ kiểm build-stage tag |
| Drift resolution time | Detection tới restored approved state | Không tách transient rollouts |
| Evidence freshness | Khi control evidence được kiểm gần nhất | Dùng dữ liệu sáu tháng trước vẫn PASS |

Mỗi metric cần owner, numerator/denominator và sampling window. **Không dùng 100% coverage** nếu chỉ kiểm workloads có nhãn owner sẵn, vì chính workloads vô nhãn bị bỏ qua.

## 33. Quy trình review định kỳ và chứng minh hiệu lực

Một chu kỳ governance có thể:

1. Inventory active images và observed workloads theo cluster/environment.
2. Reconcile authoritative service/control catalog; ghi version và snapshot time.
3. Kiểm tra owner team còn tồn tại, on-call route hoạt động, transfer pending và exceptions expiring.
4. Chạy CI policy unit tests; admission dry-run cho positive/negative fixtures trên cluster lab.
5. Kiểm tra runtime CNI/PSA/RBAC/Secret/EDR evidence theo control scope.
6. Gắn findings với owner/priority/deadline; không chỉ gửi dashboard.
7. Review closure evidence: actual image digest, control behavior, owner acceptance.
8. Lưu audit trail và data retention, redacted outputs nếu dùng dashboard chia sẻ.
9. Cập nhật playbook theo hậu kiểm sự cố và thay đổi infrastructure/runtime version.
10. Cân nhắc risk/rate-limit thay vì dồn mọi check vào peak business hours.

**Người sở hữu control chịu trách nhiệm đảm bảo control được kiểm**; người vận hành cung cấp logs/metrics, service owner phối hợp sửa workload; độc lập reviewer xác minh kết quả khi risk cao.

## 34. Chuẩn bị lab: không cần secret hay cluster production

Bộ lab A–I sau đây dùng các team/service/control IDs **giả**, dữ liệu không nhạy cảm và image BusyBox chỉ để minh họa. Không tạo ClusterRoles/admission webhooks hoặc privileged Pods. Có hai nhánh:

- **Offline/Docker:** có thể thực hành inventory metadata giả và lệnh read-only/benign trong Docker host riêng với `--network none`.
- **Kubernetes:** chỉ dùng namespace trên **dedicated test cluster** đã được cấp quyền, có Pod Security Admission Restricted và Linux workers; lệnh server dry-run giúp review policy nếu admission hiện hữu.

### 34.1. Preflight bắt buộc

```bash
# Docker: chỉ dùng daemon/VM test được cấp phép.
docker context show
docker version
docker info --format '{{.OSType}} {{.ServerVersion}}'

# Kubernetes: nếu có dedicated lab cluster.
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
kubectl get nodes -L kubernetes.io/os
```

Nếu context trỏ production/shared cluster, hoặc chưa xác minh quyền và ownership, **dừng trước khi chạy bất kỳ lệnh tạo/xóa**. Không tự thêm quyền docker group hay xin cluster-admin để vượt policy. Image pull từ registry là hành động của Docker daemon/kubelet, khác egress của container dùng `--network none`.

### 34.2. Kết quả test phải có đủ trạng thái

| Result | Ý nghĩa |
| --- | --- |
| **PASS** | Oracle đúng, owner/asset/control mapping có evidence |
| **FAIL** | Behavior trái kỳ vọng trong môi trường đã xác minh |
| **NOT_RUN** | Thiếu test cluster, permission, tool hoặc approved image |
| **INCONCLUSIVE** | Lỗi RBAC/schema/network/driver khác mục tiêu; không đủ attribution |
| **UNVERIFIED_OWNER** | Owner khai báo chưa nối với authoritative catalog |
| **ORPHAN_CANDIDATE** | Thiếu/mâu thuẫn owner cần review; chưa kết luận vô chủ hoàn toàn |
| **CLEANUP_PENDING** | Đã thu evidence nhưng còn resources thuộc lab cần xử lý |

Không biến `NOT_RUN` thành PASS bằng việc đã có tài liệu lệnh. Với production, kết quả cần có risk authority đánh giá scope, không dựa một ví dụ lab nhỏ.


## 35. Lab A — Tạo catalog owner và dữ liệu giả có thể kiểm chứng

**Mục tiêu:** một nguồn mapping owner-team rõ ràng cho các test; tuyệt đối không dùng tên cá nhân, client secrets hay dữ liệu production.

Trên máy học viên, tạo file `gov002-catalog.json` với nội dung:

```json
{
  "catalog": {
    "teams": {
      "team-orders-lab": {
        "active": true,
        "oncall_route_id": "pager-sandbox-orders"
      },
      "team-platform-lab": {
        "active": true,
        "oncall_route_id": "pager-sandbox-platform"
      }
    },
    "services": {
      "svc-orders-lab": {
        "owner_team_id": "team-orders-lab",
        "environment": "sandbox",
        "status": "ACTIVE",
        "criticality": "LOW_LAB",
        "required_controls": [
          "CTRL-IMG-001",
          "CTRL-PSA-001",
          "CTRL-RBAC-001"
        ]
      }
    },
    "controls": {
      "CTRL-IMG-001": {
        "owner_team_id": "team-platform-lab",
        "evidence_required": "verified-image-digest"
      },
      "CTRL-PSA-001": {
        "owner_team_id": "team-platform-lab",
        "evidence_required": "admission-good-and-bad-test"
      },
      "CTRL-RBAC-001": {
        "owner_team_id": "team-platform-lab",
        "evidence_required": "effective-permission-review"
      }
    }
  }
}
```

**Định nghĩa:** `services` là danh sách mã dịch vụ hợp lệ; `teams[*].active` quyết định team còn nhận trách nhiệm; `controls` nối tới owner và evidence cần thu. Đây **chỉ là catalog synthetic**, không tự trở thành authoritative production catalog, và các route `pager-sandbox-*` không trỏ hệ thống phân trang thật.

### 35.1. Ca kiểm tra catalog

| Case | Input | Expected |
| --- | --- | --- |
| CAT-P-01 | `svc-orders-lab` → `team-orders-lab` | VALID_MAPPING |
| CAT-N-01 | Service không có trong `services` | UNKNOWN_SERVICE |
| CAT-N-02 | Service tồn tại, label owner khác catalog | OWNER_MISMATCH |
| CAT-N-03 | Owner team `active=false` | STALE_OWNER, cần chuyển giao |
| CAT-B-01 | Service có owner nhưng không có oncall route | INCOMPLETE_CONTACT |
| CAT-B-02 | Control ID không có owner | CONTROL_GAP |
| CAT-B-03 | Consumer workload không có image provenance | UNVERIFIED_ARTIFACT |

Các case N/B cần được kiểm thử bằng fixtures tương ứng; bảng khai báo chỉ là **test oracle**, chưa phải output đã quan sát. Để tái lập, version-control schema/cases theo quy trình an toàn, không lưu credentials vào test data.

## 36. Lab B — Docker offline: container gắn service/team metadata

**Chỉ chạy trên Docker host/VM lab riêng đã được phê duyệt.** Container không có network, không mount host paths, không có credential thật. Dùng image BusyBox trong ví dụ; image pull của daemon vẫn có thể cần registry/mirror và là hoạt động **ngoài container**.

### 36.1. Tạo object lab có nhãn owner

```bash
# Xác minh context trước khi tạo.
docker context show
docker info --format '{{.OSType}} {{.ServerVersion}}'

# Chỉ khi tên gov002-owner-demo chưa thuộc container khác.
docker run -d \
  --name gov002-owner-demo \
  --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --read-only \
  --pids-limit 32 \
  --memory 128m \
  --cpus 0.5 \
  --label governance.example.invalid/service-id=svc-orders-lab \
  --label governance.example.invalid/owner-team=team-orders-lab \
  --label governance.example.invalid/environment=sandbox \
  busybox:1.36.1 \
  sh -c 'echo GOV002_OWNER_DEMO_READY; exec sleep 900'
```

**Kỳ vọng:** container đang chạy trong Docker context lab, `--network none`, UID 10001 và labels được Docker engine lưu. Không có lệnh chạy shell từ nguồn bên ngoài, không tạo listener/public port.

### 36.2. Đọc runtime metadata và phân biệt claim với verification

```bash
docker ps --no-trunc --filter name=gov002-owner-demo

docker inspect --format '{{.Id}} {{.Image}} {{.State.Status}}' \
  gov002-owner-demo

docker inspect --format '{{index .Config.Labels "governance.example.invalid/service-id"}}' \
  gov002-owner-demo

docker inspect --format '{{index .Config.Labels "governance.example.invalid/owner-team"}}' \
  gov002-owner-demo

docker logs --timestamps gov002-owner-demo
```

**Kỳ vọng:** `svc-orders-lab`, `team-orders-lab` và marker `GOV002_OWNER_DEMO_READY`. Kiểm tra catalog `gov002-catalog.json` xác nhận mapping này hợp lệ **trong bộ dữ liệu mẫu**.

**Chưa chứng minh:** người tạo container được ủy quyền; owner labels không bị sửa; image đã ký; owner hiện có on-call route thật. Nếu policy cần trust, metadata phải do deployment pipeline có quyền ghi và đối chiếu với service catalog.

## 37. Lab C — Docker: kiểm tra actual image và trách nhiệm publisher

Đọc thêm image object ID và repository metadata trên Docker daemon lab:

```bash
docker inspect --format '{{.Image}}' gov002-owner-demo

docker image inspect busybox:1.36.1 \
  --format '{{.Id}} {{json .RepoDigests}}'
```

**Điểm cần ghi trong báo cáo:**

- Container image reference được khai báo là `busybox:1.36.1` trong lệnh học; đây là **tag mutable**, không là nguồn trust production.
- Image ID của Docker là đối tượng daemon biết; `RepoDigests` nếu có có thể nối tới registry manifest digest, nhưng format/khả dụng phụ thuộc daemon/cache.
- Team `team-orders-lab` trong catalog lab là **consumer workload owner**; không phải owner chính thức của BusyBox upstream image.
- Nếu image release policy bắt buộc digest/signer/provenance, lab này chỉ đạt **owner metadata example**, không đạt image-trust gate. Ghi `ARTIFACT_UNVERIFIED_FOR_PRODUCTION`.
- Không suy license, CVE status, builder identity hoặc signing approval từ một `docker image inspect`.

### 37.1. Không dùng Docker labels làm bằng chứng strong authorization

Docker CLI caller có thể tạo bất kỳ container label nào nếu họ có quyền điều khiển daemon. **Không cấp quyền Docker socket cho người học trên production host.** Một trường owner tự khai không phải một ACL và không cấp quyền patch/revoke secrets.

## 38. Lab D — Ma trận kiểm tra owner sai mà không tạo workload độc hại

Không cần sửa container đã chạy hay thêm quyền cao để kiểm thử case âm. Dùng **ba bản JSON ngắn** trên máy học viên làm đầu vào của validator ở Lab H:

| Case | Labels hoặc catalog dữ liệu thử | Expected |
| --- | --- | --- |
| OWNER-P-01 | service=`svc-orders-lab`, team=`team-orders-lab` | 0 policy deny |
| OWNER-N-01 | Không có `service-id` | Deny missing service ID |
| OWNER-N-02 | service=`svc-unknown-lab` | Deny unknown service |
| OWNER-N-03 | service đúng, team=`team-other-lab` | Deny owner mismatch |
| OWNER-B-01 | team owner còn đúng nhưng không có contact | Review contact evidence (ngoài rule mẫu) |
| OWNER-B-02 | image tag mutable, thiếu digest | Không đạt image-trust gate riêng |
| OWNER-B-03 | team có label đúng nhưng không có approved GitOps mapping | `SELF_DECLARED_UNVERIFIED`, chưa PASS governance |

**Không** đánh đồng “0 deny từ validator owner” với ứng dụng an toàn. Nó chỉ chứng minh đúng **các điều kiện owner metadata** mà validator đang mô hình hóa; securityContext, image trust, runtime privileges, RBAC, egress, CVEs và data privacy phải có controls khác.

## 39. Lab E — Kubernetes: namespace Restricted và Deployment owned

**Chỉ trên dedicated Kubernetes lab cluster có Linux worker**, namespace mới do học viên sở hữu. Không tự dùng shared production cluster hoặc sửa namespace người khác.

### 39.1. Preflight và namespace

```bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces

kubectl create namespace gov002-lab

kubectl label namespace gov002-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/enforce-version=latest \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl auth can-i create deployments.apps -n gov002-lab
kubectl auth can-i get pods -n gov002-lab
```

Nếu namespace trùng tên đã tồn tại, **không sửa labels hoặc xóa**; chọn tên mới và cập nhật mọi manifest/commands. Trong production nên pin version Pod Security Standards đã kiểm thử, không dùng `latest` làm policy chuẩn toàn hệ thống.

### 39.2. Positive fixture

Lưu Deployment mẫu ở mục 14 vào file `gov002-good.yaml` trên máy học viên, giữ namespace `gov002-lab` và service/team IDs giả. Không chứa Secret, hostPath, privileged container hoặc network listener.

```bash
kubectl apply --dry-run=server -f gov002-good.yaml

# Chỉ apply thật trên dedicated namespace lab sau khi dry-run pass.
kubectl apply -f gov002-good.yaml

kubectl -n gov002-lab rollout status \
  deployment/governance-orders-lab --timeout=120s

kubectl -n gov002-lab get deployment governance-orders-lab -o wide
kubectl -n gov002-lab get pods \
  -l app.kubernetes.io/name=governance-orders-lab -o wide
```

**Kỳ vọng:** API server chấp nhận manifest Restricted, Deployment có một Pod Ready; workload phát marker text và giữ process ngắn hạn. Khi `sleep 900` kết thúc, Deployment có thể restart container theo policy mặc định, ảnh hưởng trạng thái thực. Nếu image pull/scheduling/quota hoặc admission custom policy lỗi, phân loại đúng và **không hạ PSS**.

### 39.3. Đọc các ID và metadata cần nối

```bash
kubectl -n gov002-lab get deployment governance-orders-lab \
  -o jsonpath='{.metadata.uid}{"\n"}{.metadata.labels.governance\.example\.invalid/service-id}{"\n"}'
```

**Lưu ý về JSONPath:** Kubernetes extended JSONPath với keys chứa `.` hoặc `/` cần cú pháp escape phù hợp với shell/client version. Nếu biểu thức trên bị lỗi hoặc ra rỗng, **không kết luận nhãn thiếu**; dùng cách lấy toàn bộ labels an toàn hơn:

```bash
kubectl -n gov002-lab get deployment governance-orders-lab \
  -o jsonpath='{.metadata.labels}{"\n"}'

kubectl -n gov002-lab get pods \
  -l app.kubernetes.io/name=governance-orders-lab -o json
```

Raw Pod JSON có thể chứa fields nhạy cảm trên môi trường thật. Lab này chỉ dùng metadata giả; production phải redaction và access control.

## 40. Lab F — Phân biệt controller ownerReferences với team ownership

### 40.1. Truy vết Pod → ReplicaSet

```bash
kubectl -n gov002-lab get pods \
  -l app.kubernetes.io/name=governance-orders-lab \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,OWNER_KIND:.metadata.ownerReferences[0].kind,OWNER_NAME:.metadata.ownerReferences[0].name,IMAGE:.status.containerStatuses[0].imageID'

kubectl -n gov002-lab get replicasets \
  -l app.kubernetes.io/name=governance-orders-lab \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,OWNER_KIND:.metadata.ownerReferences[0].kind,OWNER_NAME:.metadata.ownerReferences[0].name'
```

**Kỳ vọng:** Pod thường có ownerReferences trỏ ReplicaSet, ReplicaSet trỏ Deployment. Trường `ownerReferences` ở đây **không** hiển thị `team-orders-lab`; đó là quan hệ Kubernetes controller/GC. Các trường có thể null nếu workload chưa được tạo hoặc cluster policy/operator khác; không giả dữ liệu thiếu.

### 40.2. Liên kết service owner với actual image

```bash
kubectl -n gov002-lab get deployment governance-orders-lab \
  -o jsonpath='{.spec.template.spec.containers[*].name}{"\n"}{.spec.template.spec.containers[*].image}{"\n"}'

kubectl -n gov002-lab get pods \
  -l app.kubernetes.io/name=governance-orders-lab \
  -o jsonpath='{range .items[*]}{.metadata.uid}{"\t"}{.status.containerStatuses[0].containerID}{"\t"}{.status.containerStatuses[0].imageID}{"\n"}{end}'
```

**Kỳ vọng:** đọc desired image từ Pod template, actual imageID từ Pod status, Pod UID/container ID để truy vết phiên bản. Actual imageID có thể khác cách biểu diễn image digest upstream; cần xem source registry/CRI format trước khi quyết định drift.

### 40.3. Không dùng Pod name để kết luận owner vĩnh viễn

Deployment rollout hoặc Job restart có thể tạo Pod UID mới. Sau thay đổi, giữ service catalog ID và controller relationship làm khóa service; Pod UID/container IDs là evidence theo thời điểm. Không gán ticket “fix CVE xong” chỉ vì Pod cũ bị xóa: phải nhìn actual digest của Pod mới.

## 41. Lab G — Negative ownership fixture: chỉ kiểm tra, không deploy

Nếu **chưa triển khai một custom ownership admission policy**, Kubernetes không có built-in rule yêu cầu `governance.example.invalid/owner-team`. Vì vậy:

- Missing owner **có thể vẫn ALLOW** ở server dry-run, dù namespace PSS Restricted đã enforce.
- Nếu bị deny, phải đọc rõ reason: RBAC, PSA, signature webhook, custom ownership policy, quota hay schema.
- Không tính “deny bất kỳ lý do” là ownership validation PASS.
- Quy tắc governance cần được thi hành bởi CI policy gate, ValidatingAdmissionPolicy/webhook/Policy Engine **đã được operator duyệt**; bài không yêu cầu thay admission cluster.

Ví dụ fixture thiếu owner, **chỉ gửi dry-run**:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: gov002-missing-owner
  namespace: gov002-lab
  labels:
    app: gov002-missing-owner
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36.1
      command: ["/bin/sh", "-c", "echo DRY_RUN_ONLY"]
      resources:
        requests: {cpu: 25m, memory: 16Mi}
        limits: {cpu: 100m, memory: 64Mi}
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

Lưu `gov002-missing-owner.yaml`, chạy:

```bash
kubectl apply --dry-run=server -f gov002-missing-owner.yaml
```

**Kỳ vọng có điều kiện:** nếu có ownership admission rule bắt buộc owner, phải DENY đúng rule; nếu không cài rule, ACCEPT không phải PSS lỗi. **Không apply thật** negative fixture này. Kết quả `INCONCLUSIVE` nếu không rõ webhook/RBAC source.

### 41.1. Negative kiểm soát PSS là bài test **khác**

Một privileged Pod sẽ bị PSS Restricted từ chối khi cấu hình enforce đúng. Điều đó chỉ chứng minh **privilege control**, không kiểm chứng owner mapping. Không trộn policy IDs hoặc kết luận “owner metadata protected” chỉ từ một PSA deny.


## 42. Lab H — Kiểm thử ownership policy-as-code bằng OPA/Rego v1

**Mục tiêu:** đối chiếu metadata của Kubernetes object với service catalog **synthetic** và từ chối service ID thiếu/không có thật, team mismatch hoặc team đã ngừng hoạt động. Đây là lab **offline**, không thay admission controllers trên cluster.

**Prerequisite:** OPA CLI được platform/đơn vị học duyệt, hỗ trợ `import rego.v1`. Không tải binary từ URL lạ, không nâng quyền host, không chạy mã policy lấy từ nguồn không tin cậy. Rego files dưới đây chỉ là ví dụ người học tự tạo trong thư mục riêng của họ; worker **không tạo thêm file trong repository**.

### 42.1. Dữ liệu nguồn

Dùng `gov002-catalog.json` ở mục 35. Vì JSON chứa object gốc `catalog`, khi dùng `opa eval -d gov002-catalog.json`, dữ liệu có thể truy cập theo `data.catalog.services` và `data.catalog.teams`.

### 42.2. Rule file `ownership.rego`

```rego
package gov.ownership

import rego.v1

labels := object.get(object.get(input, "metadata", {}), "labels", {})

service_id := object.get(labels, "governance.example.invalid/service-id", "")

declared_team := object.get(labels, "governance.example.invalid/owner-team", "")

deny contains msg if {
  service_id == ""
  msg := "MISSING_SERVICE_ID"
}

deny contains msg if {
  service_id != ""
  object.get(data.catalog.services, service_id, null) == null
  msg := sprintf("UNKNOWN_SERVICE_ID:%s", [service_id])
}

deny contains msg if {
  service_id != ""
  record := object.get(data.catalog.services, service_id, null)
  record != null
  declared_team != record.owner_team_id
  msg := sprintf("OWNER_MISMATCH:expected=%s", [record.owner_team_id])
}

deny contains msg if {
  service_id != ""
  record := object.get(data.catalog.services, service_id, null)
  record != null
  team := object.get(data.catalog.teams, record.owner_team_id, null)
  team == null
  msg := "OWNER_TEAM_NOT_IN_CATALOG"
}

deny contains msg if {
  service_id != ""
  record := object.get(data.catalog.services, service_id, null)
  record != null
  team := object.get(data.catalog.teams, record.owner_team_id, null)
  team != null
  team.active != true
  msg := "OWNER_TEAM_INACTIVE"
}
```

**Đọc đúng scope:** rule này chỉ kiểm **Kubernetes object `metadata.labels`**, không tự xác minh Kubernetes ownerReferences, image signature, identity của caller, ServiceAccount rights, exception approval hay data classification. Object có nhãn đúng vẫn có thể do actor không được ủy quyền tạo; nên cần CI/GitOps trust, RBAC và admission identity validation khác.

### 42.3. Rego unit tests

Tạo file `ownership_test.rego` trong thư mục lab:

```rego
package gov.ownership

import rego.v1

test_good_mapping if {
  count(deny with input as {
    "metadata": {
      "labels": {
        "governance.example.invalid/service-id": "svc-orders-lab",
        "governance.example.invalid/owner-team": "team-orders-lab"
      }
    }
  }) == 0
}

test_missing_service_id if {
  count(deny with input as {
    "metadata": {
      "labels": {
        "governance.example.invalid/owner-team": "team-orders-lab"
      }
    }
  }) > 0
}

test_unknown_service if {
  count(deny with input as {
    "metadata": {
      "labels": {
        "governance.example.invalid/service-id": "svc-unknown-lab",
        "governance.example.invalid/owner-team": "team-orders-lab"
      }
    }
  }) > 0
}

test_mismatched_team if {
  count(deny with input as {
    "metadata": {
      "labels": {
        "governance.example.invalid/service-id": "svc-orders-lab",
        "governance.example.invalid/owner-team": "team-other-lab"
      }
    }
  }) > 0
}
```

Chạy trên máy học viên **nếu đã có OPA CLI được duyệt**:

```bash
opa version
opa fmt --list ownership.rego ownership_test.rego
opa test ownership.rego ownership_test.rego gov002-catalog.json -v
```

**Kỳ vọng có điều kiện:** parser/rego version tương thích; bốn unit tests PASS khi catalog đúng bản mẫu. Nếu `opa fmt --list` báo còn định dạng cần sửa, dùng `opa fmt` qua code review trong thư mục lab; không format file điều khiển production. Nếu OPA cũ không hỗ trợ `rego.v1`, ghi **NOT_RUN/INCONCLUSIVE** và dùng version được operator phê duyệt, không sửa policy v1 thành rule chưa hiểu semantics.

### 42.4. Tự kiểm tra actual decision

Tạo `gov002-good-input.json` với labels đúng; `gov002-bad-input.json` chứa labels thiếu/khác chủ sở hữu. Ví dụ file tốt:

```json
{
  "kind": "Deployment",
  "metadata": {
    "name": "governance-orders-lab",
    "namespace": "gov002-lab",
    "labels": {
      "governance.example.invalid/service-id": "svc-orders-lab",
      "governance.example.invalid/owner-team": "team-orders-lab"
    }
  }
}
```

Kiểm tra:

```bash
opa eval --format pretty \
  --data ownership.rego \
  --data gov002-catalog.json \
  --input gov002-good-input.json \
  'data.gov.ownership.deny'
```

**Kỳ vọng:** tập `deny` rỗng với input tốt. Một case thiếu service ID nên trả `MISSING_SERVICE_ID`; owner mismatch nên trả `OWNER_MISMATCH`. Không dùng `opa eval` với empty deny set như bằng chứng policy admission thực đang bật trên Kubernetes: đây là **offline decision**.

### 42.5. Khi chuyển rule vào CI/admission

Cần kiểm thêm:

- Rendered manifests sau Helm/Kustomize/mutation, không chỉ file template chưa render.
- Catalog integrity: CI read-only từ approved source; không cho PR sửa đồng thời cả owner mapping và rule để tự bypass.
- Workflow identity/provenance, branch protection, approvals và environment scope.
- Cách lấy owner từ Pod template **và** controller metadata; rule mẫu chỉ nhìn `input.metadata.labels`.
- Kết hợp mã lỗi/denial reason từ đúng policy, không đánh đồng PSA/RBAC denial.
- Handling cluster-scoped or generated resources, init/sidecar image owners và controller mappings.
- Failure mode khi catalog không khả dụng: policy fail-open hay fail-closed theo risk approval, monitor drift.
- Exceptions có TTL/approver và regression tests riêng; không đặt `ignore-owner=true` client-supplied.

**Không triển khai rule mẫu trực tiếp thành cluster-wide validating webhook.** Nó chưa xử lý đầy đủ authorization, controller relationships, catalog availability và exceptions của môi trường thật.

## 43. Lab I — Xác minh quyền và trạng thái control liên quan owner

Dưới đây là các lệnh **đọc-only** để chứng minh workload đang dùng security context và namespace policy nào, không cần đọc Kubernetes Secrets:

```bash
kubectl -n gov002-lab get deployment governance-orders-lab \
  -o jsonpath='{.spec.template.spec.securityContext.runAsUser}{"\n"}{.spec.template.spec.securityContext.seccompProfile.type}{"\n"}'

kubectl -n gov002-lab get deployment governance-orders-lab \
  -o jsonpath='{.spec.template.spec.containers[0].securityContext.allowPrivilegeEscalation}{"\n"}{.spec.template.spec.containers[0].securityContext.capabilities.drop}{"\n"}'

kubectl get namespace gov002-lab --show-labels

kubectl auth can-i get secrets -n gov002-lab
kubectl auth can-i create pods/exec -n gov002-lab
```

**Kỳ vọng:** manifest mẫu khai UID 10001, seccomp RuntimeDefault, APE false, drop ALL. Hai lệnh `kubectl auth can-i` cuối kiểm **quyền caller hiện tại**, không phải quyền ServiceAccount mà Pod dùng. `automountServiceAccountToken:false` không tự chứng minh cloud metadata/IAM không thể truy cập.

Control inventory phải map:

- PSA rule/namespace labels → `CTRL-PSA-001` → control owner và operator;
- RBAC/SA effective permissions → `CTRL-RBAC-001` → IAM/Platform owner;
- Actual imageID/signed digest → `CTRL-IMG-001` → Publisher/Supply-chain owner;
- Runtime telemetry/CNI/Secret policy → control IDs tương ứng nếu hệ thống có triển khai.

**Không ghi PASS** cho image signature, CNI egress hoặc runtime detection chỉ từ PodSpec. Mỗi control cần evidence của enforcement point riêng với version/scope.

## 44. Lập bằng chứng ownership và kiểm tra toàn vẹn

### 44.1. Evidence package tối thiểu

Trên máy học viên/đơn vị học có quyền; dữ liệu bài này hoàn toàn giả:

```bash
umask 077
CASE_DIR="$HOME/gov002-owner-evidence"
mkdir -p "$CASE_DIR"
chmod 700 "$CASE_DIR"

date -u '+%Y-%m-%dT%H:%M:%SZ' \
  > "$CASE_DIR/collection-start-utc.txt"

docker context show > "$CASE_DIR/docker-context.txt"
docker inspect gov002-owner-demo \
  > "$CASE_DIR/docker-inspect.raw.json"

kubectl config current-context > "$CASE_DIR/kube-context.txt"
kubectl -n gov002-lab get deployment governance-orders-lab \
  -o json > "$CASE_DIR/deployment.raw.json"

kubectl -n gov002-lab get pods \
  -l app.kubernetes.io/name=governance-orders-lab \
  -o json > "$CASE_DIR/pods.raw.json"

kubectl get namespace gov002-lab -o json \
  > "$CASE_DIR/namespace.raw.json"

date -u '+%Y-%m-%dT%H:%M:%SZ' \
  > "$CASE_DIR/collection-end-utc.txt"
```

**Điều kiện:** chỉ chạy phần Docker hoặc Kubernetes thực sự đã thực hành và được phép xem. Nếu một môi trường không tồn tại, ghi NOT_RUN; không trộn giả outputs vào một package và gọi đầy đủ. Raw inspect/Pod JSON trên hệ thống thật có thể chứa Env/Secret references/metadata nhạy cảm — phải lưu ở evidence store mã hóa, phân quyền và redaction bản chia sẻ.

### 44.2. Hash index

```bash
(
  cd "$CASE_DIR" || exit 1
  find . -type f ! -name SHA256SUMS \
    -exec sha256sum {} \; | LC_ALL=C sort > SHA256SUMS
  sha256sum --check SHA256SUMS
)
```

**Kỳ vọng:** các artifacts có `OK`. SHA-256 giúp so bytes với checksum sau khi thu nhưng không tự chứng minh source/controller đúng hoặc identity người thu được ủy quyền. Ghi case/run ID, thời gian UTC, operator, tool versions, catalog revision, policy version, **từng evidence item thuộc control nào** và gaps.

### 44.3. Mẫu mapping evidence

```text
RUN_ID: GOV002-LAB-EXAMPLE
ENVIRONMENT: dedicated-sandbox
CATALOG_REVISION: STATIC_SYNTHETIC_V1
SERVICE_ID: svc-orders-lab
DECLARED_OWNER_TEAM: team-orders-lab
OWNER_VERIFICATION: MATCHED_SYNTHETIC_CATALOG
WORKLOAD_CONTROLLER: Deployment/governance-orders-lab
CONTROLLER_UID: OBSERVED_FROM_K8S
POD_UIDS: OBSERVED_FROM_K8S
CONTAINER_IDS: OBSERVED_FROM_RUNTIME
IMAGE_ID_DIGESTS: OBSERVED_FROM_RUNTIME
IMAGE_PUBLISHER: NOT_VERIFIED_IN_THIS_LAB
CONTROLS:
  CTRL-PSA-001: ADMISSION_ONLY_IF_VERIFIED
  CTRL-RBAC-001: PRINCIPAL_SCOPE_MUST_BE_IDENTIFIED
  CTRL-IMG-001: NOT_RUN_UNLESS_DIGEST_SIGNER_VERIFIED
RUNTIME_NETWORK_MONITORING: NOT_RUN_UNLESS_SENSOR_DATA_EXISTS
EVIDENCE_HASH_INDEX: SHA256SUMS
REVIEWER_AND_TIMESTAMP: TO_BE_FILLED_BY_OPERATOR
```

**Không sửa evidence gốc sau khi hash.** Khi có thêm file, tạo revision của manifest/index để giữ chain of custody, không lặng lẽ ghi đè bản đã niêm phong.


## 45. Lab J — Cleanup có owner, không dùng lệnh xóa diện rộng

**Không cleanup trước khi thu và hash evidence.** Bước xóa cuối chỉ áp vào resources được tạo trong dedicated lab bởi chính người học; nếu tồn tại resource trùng tên không rõ ownership, dừng và yêu cầu operator kiểm tra.

### 45.1. Docker lab

```bash
docker context show
docker ps -a --no-trunc --filter name=gov002-owner-demo

# Chỉ khi xác minh đúng container ID và bạn là người tạo:
docker stop gov002-owner-demo
docker rm gov002-owner-demo

docker ps -a --filter name=gov002-owner-demo
```

**Không** dùng `docker rm -f`, `docker system prune`, xóa volumes hoặc images của host chia sẻ. Evidence folder chỉ chứa marker/metadata giả; giữ theo lab retention rồi dọn đúng quy trình.

### 45.2. Kubernetes lab

```bash
kubectl config current-context
kubectl -n gov002-lab get deployments,pods -o wide
kubectl get namespace gov002-lab --show-labels

# Chỉ khi chính bạn tạo deployment này và evidence đã được giữ:
kubectl -n gov002-lab delete deployment \
  governance-orders-lab --ignore-not-found

kubectl -n gov002-lab get deployments,pods
```

Chỉ khi namespace **do bạn tạo**, không có resource của người khác và owner cho phép, có thể dọn namespace:

```bash
# Để an toàn, không thực thi tự động:
# kubectl delete namespace gov002-lab
```

Xác minh tiếp registry artifacts, IAM grants, PVC/PV, cloud load balancers, CI runner logs hoặc control exceptions nếu lab thực tế có tạo. Không suy xóa namespace cũng xóa mọi cloud resource/registry cache. Không xóa evidence thuộc legal hold.

### 45.3. Chính bài cleanup cũng có RACI

- **Operator:** thực hiện xóa đúng scope sau khi approval/owner verified.
- **Service owner:** xác nhận app workload/fixture không còn cần thiết.
- **Platform:** xác nhận không sót cloud/storage/namespace-level artifacts.
- **Security reviewer:** xác nhận không còn unapproved exception, credentials hoặc access grant.
- **Evidence owner:** lưu hash/catalog và retention records.

**Bài học:** governance ownership không kết thúc tại deployment; cleanup và decommission cũng cần người chịu trách nhiệm và bằng chứng.

## 46. Ma trận kiểm thử end-to-end theo trách nhiệm

| ID | Kiểm chứng | Stimulus/input | Oracle hợp lệ | Nhận định sai cần tránh |
| --- | --- | --- | --- | --- |
| GOV-P-01 | Catalog owner tồn tại | `svc-orders-lab` | Team active và matching owner | Team name chỉ xuất hiện trong text |
| GOV-P-02 | Docker metadata | Container gov002 | Đọc được owner/team labels | Tự khai = trusted owner |
| GOV-P-03 | K8s desired owner | Deployment có team/service labels | Giống approved manifest | Label nghĩa là được IAM ủy quyền |
| GOV-P-04 | Controller mapping | Pod → ReplicaSet → Deployment | OwnerReferences UID chain đúng | OwnerRefs là tên người |
| GOV-P-05 | Image runtime | Pod/container imageID | Actual ID được ghi đúng | Tag là digest và signer |
| GOV-P-06 | Offline OPA good | Catalog + correct labels | Empty deny set | Admission live được kiểm chứng |
| GOV-N-01 | Thiếu service ID | Object không có service label | `MISSING_SERVICE_ID` | Một lỗi parse/permission bất kỳ |
| GOV-N-02 | Không tồn tại service ID | Unknown catalog key | `UNKNOWN_SERVICE_ID` | Dùng owner default platform |
| GOV-N-03 | Mismatch owner | Claimed team ≠ catalog | `OWNER_MISMATCH` | Cho phép self-approval |
| GOV-N-04 | Team inactive | Catalog marked inactive | `OWNER_TEAM_INACTIVE` | Team vẫn là on-call active |
| GOV-N-05 | Missing owner admission | Bad fixture server dry-run | Deny **nếu** policy thực được cài/enforce | PSA deny = owner deny |
| GOV-B-01 | Shared image | Base + nhiều app consumers | Fanout task per app | Base mới = mọi workload đã vá |
| GOV-B-02 | Control orphan | Control không có accountable/operator | Control gap ticket | Có YAML rule = có owner |
| GOV-B-03 | Transfer pending | Owner team bị giải thể | Có temporary escalation + accepted transfer | Dashboard 100% vì tự gán team |
| GOV-B-04 | Exception expired | Policy exception hết hạn | Restore enforcement + negative test | Chỉ có expiry text là đủ |
| GOV-B-05 | CI/GitOps drift | Desired ≠ actual | Reasoned diff, change/approval trace | Mọi khác biệt là tấn công |
| GOV-E-01 | Evidence integrity | Hash index | Mọi original item `OK` | Hash chứng minh publisher trusted |
| GOV-C-01 | Cleanup scope | Named test resources | Owned resources không còn | Dùng prune/delete-all |
| GOV-F-01 | Không có cluster/OPA | Tool unavailable | NOT_RUN với lý do | Tự đánh dấu PASS |

**Đóng một test** chỉ khi input, output, scope, source, thời điểm và người xác minh được ghi. Với các case policy deny, cần **đúng thông báo/quy tắc được dự kiến**; một HTTP timeout, RBAC Forbidden hoặc schema error không chứng minh ownership gate.

## 47. Runbook quản trị: phát hiện image/workload vô chủ

### 47.1. Triage trong lúc chưa tìm được owner

1. Ghi case ID và asset scope (cluster/repository/digest/namespace/controller UID), thời điểm UTC.
2. Bảo toàn metadata cần thiết; không thu Secret values hoặc personal data không cần thiết.
3. Truy GitOps/Catalog/CI registry/audit provenance, Pod ownerReferences và actual imageID.
4. Phân loại: unknown owner, stale owner, conflicting owner, unverified artifact, missing control owner.
5. Xác định rủi ro: internet exposure, production data, privileged mounts/host access, unpatched CVE, active exfiltration.
6. Đặt **temporary escalation route** theo platform/Security incident procedure, không tự tuyên bố họ là service owner vĩnh viễn.
7. Yêu cầu service/business authority xác nhận owner hoặc khởi động decommission review.
8. Với dấu hiệu compromise, chuyển sang incident response playbook; containment khẩn có thể cần trước ownership transfer.
9. Cập nhật catalog/manifest qua change control, chuyển quyền IAM/registry/on-call và yêu cầu team mới **chấp nhận** trách nhiệm.
10. Test actual workload/control và theo dõi closure evidence; không đóng ticket chỉ vì label được sửa.

### 47.2. Trường hợp đã xác định owner nhưng không được phép xử lý

Service owner biết app bị CVE nhưng không có quyền deploy production; Platform có quyền deploy nhưng không chịu trách nhiệm code. Thay vì nâng quyền owner không cần thiết, tạo coordinated change: app publisher rebuild, release manager approve, Platform/GitOps rollout, Security verify digest/admission và service owner signoff. RACI giúp xử lý chậm do quyền tách biệt chứ không khuyến nghị gom toàn bộ quyền vào một account.

### 47.3. Một câu chuyện sự cố

Sensor phát hiện shell lạ trong `payments-api` Pod; Pod label ghi `team-platform` nhưng GitOps/service catalog ghi `team-payments`. Operator thấy audit principal là CI bot, image digest được build bởi team shared-build. Thứ tự hợp lý:

- Xác minh Pod UID, ownerReferences và service ID theo source đã phê duyệt.
- Không quy lỗi cho bot hoặc Platform chỉ vì labels/process creator.
- Định tuyến alert tới Payments service on-call và Security/IR; Platform hỗ trợ node/CRI/CNI evidence.
- Supply-chain owner xác minh provenance/digest nếu image bị nghi tamper.
- Identity owner kiểm scope/rotation credential nếu Pod có mounts/DB access.
- Sau containment và RCA, sửa catalog/labels/GitOps mapping hoặc revoke quyền người dùng cập nhật owner metadata trái phép.
- Mỗi remediation có owner, deadline và actual runtime negative tests.

Tình huống hoàn toàn giả định, không phải sự cố đã xảy ra; mục tiêu là xác định đúng người chịu trách nhiệm thay vì đoán từ resource label.

## 48. Troubleshooting khi ownership evidence không nhất quán

| Hiện tượng | Nguyên nhân khả dĩ | Xử lý đúng |
| --- | --- | --- |
| `kubectl get ... -L owner` ra trống | Không có label/khóa sai/cú pháp dấu `.` | Đọc metadata.labels dạng JSON, đối chiếu schema |
| Pod ownerRefs chỉ thấy ReplicaSet | Đây là controller GC relationship | Truy tiếp ReplicaSet → Deployment → catalog |
| Deployment ghi đúng team nhưng catalog không có | Team/service bị rename/xóa | Tạo conflict ticket, không tự điền |
| Docker inspect có label đúng | Caller tự gắn nhãn khi tạo container | Cần approved provisioning/provenance |
| Image tag giống nhau nhưng imageID khác | Tag mutable, nền tảng image index khác, registry update | So immutable digest/platform/time |
| Registry không có RepoDigests | Local image cache/offline build/unpushed image | Ghi unverified, đối chiếu build/provenance |
| Pod actual imageID khác GitOps | RollingUpdate, mutation, cache hoặc unauthorized change | Kiểm rollout window/audit, đánh giá drift |
| ServiceAccount name đúng owner | SA là runtime identity, không phải human team | Dùng catalog và on-call, review RBAC riêng |
| `kubectl auth can-i` trả yes | CLI caller có quyền | Không suy Pod SA có quyền tương tự |
| Policy deny owner missing | Có thể do webhook khác/RBAC/schema | Kiểm đúng deny reason/policy ID |
| OPA rule good case fail | Catalog path, package, Rego version/JSON schema sai | Đọc syntax/data path; không sửa catalog thật để pass |
| Team inactive nhưng on-call vẫn có route | Catalog trạng thái stale hoặc chuyển giao chưa xong | Xác minh thực tế, audit transfer |
| Exception đã hết hạn nhưng workload vẫn chạy | Runtime/admission policy chỉ áp tạo mới hoặc enforcement không hồi tố | Control owner đánh giá remediation, không chỉ xóa label |
| DaemonSet image không thuộc app service | System/platform component | Gắn cluster/control owner phù hợp |
| Job kết thúc trước khi inventory | Short-lived Pods garbage collected | Dùng template/source/run history và audit |
| Dashboards báo 100% owner | Denominator chỉ gồm resources có label | Inventory observed resources từ API/registry |
| No runtime alerts | Sensor off, driver incompatible hoặc drop events | Record coverage gap, không kết luận workload an toàn |
| RACI có nhiều A | Quyền quyết định cuối chưa rõ | Governance authority phân giải |
| Change approval không đúng scope | Staging signoff được dùng cho prod | Tách môi trường và risk authority |
| Evidence hash mismatch | File bị thay sau acquisition hoặc copy incomplete | Revision chain, không sửa original |
| Cleanup lỡ gặp resource trùng tên | Môi trường shared, ownership không rõ | Dừng, xác minh UID/creator; không prune |

## 49. Checklist cho chương trình ownership governance

### Image và supply chain

- [ ] Mỗi active image/repository có publisher/build owner, owner của source và on-call/escalation.
- [ ] Base images dùng chung có danh sách consumers và quy trình fanout CVE fix.
- [ ] Artifact inventory phân biệt image tag, manifest digest, image index/config ID và actual runtime imageID.
- [ ] SBOM, provenance, signature, scan và registry records gắn đúng digest/source/CI identity.
- [ ] Image release/promotion authority không đồng nhất với người được phép sửa policy bypass.
- [ ] CVE remediation được kiểm tra trên **workloads đang chạy**, không chỉ trên registry.
- [ ] Artifact thiếu owner/trust có review ticket và risk-based deadline.

### Workload và identity

- [ ] Mỗi active workload/Job/sidecar/system component có service hoặc platform owner phù hợp.
- [ ] Catalog mapping và owner labels được kiểm theo nguồn có thẩm quyền.
- [ ] Pod UID/container ID/imageID/controller UID được thu để truy theo thời gian, không dùng Pod name duy nhất.
- [ ] Labels/annotations quyết định security policy không thể bị actor tự sửa để bypass.
- [ ] Owner team còn hiệu lực, có backup on-call route và transfer procedure.
- [ ] ServiceAccount, cloud IAM, Secrets, PVC/data classification có operator/issuer/owner rõ.
- [ ] Desired GitOps/IaC và actual runtime được reconcile; drift/retired assets được quản lý.

### Control và exceptions

- [ ] Từng control ID có mục tiêu, scope, accountable owner, operator, verifier và evidence source.
- [ ] PSA, RBAC, image signature, egress, Secret rotation, EDR, backup/IR được kiểm theo enforcement point riêng.
- [ ] Positive/negative policy tests có oracle đúng; không đếm mọi denial là policy PASS.
- [ ] Exceptions có approver, duration, scope, compensating controls, expiry enforcement và audit.
- [ ] Không có policy bypass client-supplied hoặc unauthenticated catalog changes.
- [ ] Có kế hoạch xử lý orphan/CONTROL_GAP, đội nhận escalation tạm và quyền risk signoff.
- [ ] Có review process khi team reorganize, build key compromise, cluster upgrade và incident.

### Evidence, metric và decommission

- [ ] Dashboard denominator bao gồm workloads không label, short-lived Jobs và unused active images.
- [ ] Owner evidence có timestamp/source/catalog revision/change approvals.
- [ ] Raw logs/PodSpec/Docker inspect/registry audit được bảo vệ theo sensitivity.
- [ ] Fix closure chứng minh actual digest/permissions/control behavior chứ không chỉ PR merge.
- [ ] Evidence hashes và chain of custody/retention phù hợp với yêu cầu tổ chức.
- [ ] Docker/namespace cleanup đúng scope, không dùng delete-all/prune shared infrastructure.
- [ ] Owner signoff và quyền IAM/registry/on-call được thu hồi khi retire resource.


## 50. Câu hỏi tự kiểm tra và đáp án định hướng

1. Vì sao owner của image chưa chắc là owner của workload dùng image đó?
2. Ba danh tính owner cần phân biệt đối với shared base image là gì?
3. Kubernetes `ownerReferences` thể hiện điều gì và không thể hiện điều gì?
4. Vì sao người chạy `kubectl apply` hoặc CI bot không tự là service owner?
5. Vì sao `spec.serviceAccountName` không phải tên team chịu trách nhiệm nghiệp vụ?
6. Tag `:stable` khác immutable digest ra sao?
7. Image index digest và actual runtime imageID có thể khác vì những nguyên nhân nào?
8. Có thể kết luận image an toàn vì chữ ký hợp lệ không?
9. Vì sao `kubectl get pods -l owner=team-a` chưa đủ tìm workload vô chủ?
10. Inventory phải đi xuôi và đi ngược theo hai hướng nào?
11. Một owner label không tồn tại trong catalog cần xử lý thế nào?
12. Nếu team owner bị giải thể, có nên gán toàn bộ workloads của họ cho Platform không?
13. Ai chịu trách nhiệm vá base image và ai phải rollout ứng dụng tiêu thụ base đó?
14. Khi scanner báo CVE, đóng ticket lúc base image mới được push có đủ không?
15. Điều kiện nào cần cho một quyết định chấp nhận ngoại lệ có giá trị?
16. Tại sao nhãn `security-approved=true` do user tự gắn có thể nguy hiểm?
17. RACI nên có bao nhiêu accountable cho một outcome?
18. App owner và operator CNI khác nhau về trách nhiệm NetworkPolicy ra sao?
19. Có thể coi PodSecurity Restricted deny privileged Pod là ownership validation PASS không?
20. Nếu validator OPA offline pass, Kubernetes admission có tự enforce owner rule không?
21. Khi server-side dry-run missing-owner Pod được chấp nhận, đã chứng minh PSA bị tắt chưa?
22. `kubectl auth can-i get secrets` kiểm tra quyền của ai khi không dùng `--as`?
23. Vì sao việc khai `automountServiceAccountToken:false` không chứng minh không có quyền cloud?
24. Metrics ownership coverage có nguy cơ bị thổi phồng theo cách nào?
25. Khi Pod mới có UID khác nhưng cùng Deployment, ai là owner cần duy trì qua rollout?
26. Hash evidence giúp điều gì, và chưa giúp điều gì?
27. Để decommission image/repository, ngoài xóa Pod cần kiểm những gì?
28. Khi control owner và operator mâu thuẫn về việc một sensor có hoạt động, dùng evidence nào?
29. Vì sao CI pull request không nên được phép sửa cả trusted catalog và ownership policy để tự pass?
30. Nếu workload không owner có quyền host/runtime socket, hành động đầu tiên nên là gì?

**Gợi ý đáp án:** (1) publisher/maintainer khác service consumer; (2) base publisher, app image publisher và runtime consumer; (3) API controller/GC parent, không human/team owner; (4) principal thực hiện thay đổi ≠ accountable risk owner; (5) runtime identity khác governance; (6) tag có thể thay, digest định danh content; (7) OCI index/manifest/config IDs, platform/CRI reporting; (8) không, phải verify trust root/provenance/code/runtime controls; (9) query chỉ Pods có label sẽ bỏ các Pods vô nhãn; (10) catalog→runtime và runtime→catalog; (11) orphan/conflict ticket, review authoritative source; (12) không, cần risk authority/transfer accepted; (13) base team phát hành base, app owners rebuild/rollout; (14) không, phải chứng minh actual workloads đã dùng fix; (15) scope, approver, compensating controls, expiry/enforcement, audit; (16) có thể tự bypass nếu tin label; (17) thường một A rõ cho mỗi outcome; (18) app quyết dependencies, CNI operator enforce, control owner verify; (19) không; (20) không; (21) không, built-in PSA không bắt owner label; (22) current kubectl caller; (23) cloud metadata/other creds là lớp khác; (24) denominator chỉ tính asset đã có label; (25) service owner/catalog/controller mapping, UID là instance; (26) bytes integrity, không tự source/authority; (27) consumers, snapshots, registry retention, CI, IAM, audit, owner signoff; (28) sensor health/coverage/event tests, không dựa “0 alerts”; (29) self-approval/poisoning trust source; (30) triage/escalate Security IR và bảo toàn evidence/containment theo rủi ro, không xóa bừa bãi.

## 51. Tài liệu tham khảo chuẩn

Các nguồn sau giúp kiểm tra khái niệm theo phiên bản Docker, Kubernetes, OCI/OPA và quy trình nội bộ đang dùng; không coi ví dụ trong bài là policy đã deploy:

- [Kubernetes — Owners and Dependents](https://kubernetes.io/docs/concepts/overview/working-with-objects/owners-dependents/) — `ownerReferences`, garbage collection và controller relationships.
- [Kubernetes — Recommended Labels](https://kubernetes.io/docs/concepts/overview/working-with-objects/common-labels/) — cấu trúc nhãn ứng dụng và quản trị.
- [Kubernetes — Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/) — cú pháp, selector và giới hạn metadata.
- [Kubernetes — Object Names and IDs](https://kubernetes.io/docs/concepts/overview/working-with-objects/names/) — tên/UID trong vòng đời API objects.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — ReplicaSet/Pod, rollout và revisions.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline và Restricted.
- [Kubernetes — Enforce Pod Security Standards](https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-namespace-labels/) — namespace labels, enforce/warn/audit.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Roles, bindings, authorization boundaries.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — workload identity và projected token.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — API user/action evidence và audit policy.
- [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) — thứ tự admission và enforcement scope.
- [Kubernetes — Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/) — CEL rules/bindings và admission semantics.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — CNI/egress/ingress dataplane.
- [Docker — Docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/) — labels, image IDs, runtime metadata.
- [Docker — Docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/) — image metadata/config và RepoDigests.
- [OCI Image Specification](https://github.com/opencontainers/image-spec) — image manifest/index/config/digests.
- [SLSA Specification](https://slsa.dev/spec/) — build provenance và software supply chain levels.
- [Open Policy Agent — Policy Language](https://www.openpolicyagent.org/docs/policy-language) — Rego, data/input và unit evaluation.
- [Open Policy Agent — Policy Testing](https://www.openpolicyagent.org/docs/policy-testing) — `opa test`, assertions và test coverage.
- [NIST Cybersecurity Framework 2.0](https://www.nist.gov/cyberframework) — Govern, Identify, Protect, Detect, Respond, Recover.
- [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — security control governance, configuration/asset inventory, identity, audit và risk management.
- [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final) — incident response và cải tiến liên tục.

**Giới hạn kiểm chứng:** owner mapping, policy syntax, admission behavior, CNI/RBAC/CRI version và registry signatures phụ thuộc môi trường. Lab trong bài chỉ là hướng dẫn dữ liệu giả, **chưa được chạy thực tế**; không đánh đồng bản viết xong với Content QA chuyên môn hoặc published course.

## 52. Ghi nhớ

**Xác định chủ sở hữu image, workload và biện pháp kiểm soát là thiết kế một đồ thị trách nhiệm có thể kiểm chứng, không phải thêm nhãn `owner` cho đẹp dashboard.** Mỗi image digest có publisher/build/release accountability và những workload consumers; mỗi workload có service owner, on-call, dữ liệu và runtime identities; mỗi control có accountable owner, operator, verifier, enforcement point, test oracle và exception authority. Dữ liệu ownership phải được nối với catalog/GitOps/CI được tin cậy, actual Pod UID/container ID/imageID và evidence theo thời gian. Một owner label tự khai, Kubernetes ownerReferences, image signature hay audit principal đều **không thay thế** xác minh trách nhiệm. Phát hiện orphan/drift, làm positive/negative tests đúng nguồn, giải quyết exceptions có thời hạn và chuyển giao trách nhiệm trước khi decommission. Chỉ đóng rủi ro khi người có trách nhiệm đã xác nhận **trạng thái thực đang chạy và các controls thực sự hoạt động**, không chỉ khi một ticket hoặc PR đổi trạng thái.
