# Đối chiếu cấu hình với CIS Benchmarks phù hợp nền tảng

> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — Bảo mật container xuyên suốt build, phân phối và vận hành.  
> **Chương:** Kiểm chứng bảo mật  
> **Trọng tâm:** Chọn **đúng CIS Benchmark, phiên bản, profile, phạm vi tài nguyên và bên chịu trách nhiệm**; thu bằng chứng cấu hình có nguồn, đối chiếu theo từng recommendation, xác nhận sai lệch, khắc phục an toàn và kiểm chứng lại.  
> **Đối tượng:** App/DevSecOps, Kubernetes Platform/SRE, Cloud Security, hệ thống đánh giá kiểm soát, SOC và nhóm vận hành có quyền truy cập đọc.

## 1. Mục tiêu học tập và tình huống dẫn nhập

Sau bài này, người học có thể:

1. Giải thích **CIS Benchmarks** là tập khuyến nghị cấu hình an toàn theo sản phẩm/phiên bản, không phải scanner lỗ hổng CVE, tiêu chuẩn chứng nhận tự động hay bản thay thế threat modeling.
2. Chọn phạm vi đánh giá cho **Docker Engine, Linux host, Kubernetes tự quản, Kubernetes managed (EKS/GKE/AKS/OpenShift nếu có profile phù hợp), containerd/CRI-O, Windows nodes và serverless containers** mà không dùng sai benchmark.
3. Phân biệt **control plane, worker node, container runtime, Kubernetes API resources, workload/Pod security, registry và cloud IAM**, đồng thời xác định phần do provider quản và phần người dùng cấu hình.
4. Xây **benchmark applicability matrix** gồm phiên bản tài liệu, recommendation ID chính xác từ bản tổ chức đã cấp phép/duyệt, asset, phương pháp kiểm, người chịu trách nhiệm và tính áp dụng.
5. Thu bằng chứng **chỉ đọc** qua Kubernetes API, PodSpec, RBAC, NetworkPolicy, ServiceAccount, workload identities và cloud configuration snapshots; biết điều gì **không thể** chứng minh từ API nếu thiếu quyền node/control plane.
6. Diễn giải kết quả công cụ audit như `kube-bench` hoặc công cụ tương đương, phân biệt **PASS/FAIL/WARN/MANUAL/NOT_APPLICABLE/INHERITED/UNKNOWN** và tránh xem “không thể kiểm” là PASS.
7. Đối chiếu policy Pod/Kubernetes bằng các trường chính xác: `runAsNonRoot`, `allowPrivilegeEscalation`, Linux capabilities, `seccompProfile`, `privileged`, `hostNetwork`, `hostPID`, `hostPath` và Pod Security Admission; nắm rõ PSS không đồng nghĩa CIS.
8. Đánh giá an toàn các điểm Docker/host như Docker daemon exposure, TLS, rootless/user namespace, daemon logging, socket access, image content trust và bản vá host.
9. Phân loại finding theo exploitability/impact, đưa ra bản sửa ở **đúng lớp sở hữu** và kiểm chứng lại cả cấu hình lẫn tác động vận hành.
10. Thực hành nhiều bài lab **offline/chỉ đọc** trên manifest và namespace được cấp phép, cùng checklist, mẫu evidence và runbook cho môi trường production.
11. Hiểu giới hạn của điểm số compliance: có thể đạt nhiều recommendations nhưng vẫn có CVE mới, supply-chain compromise, IAM quá rộng hoặc runtime exploit; cần kiểm soát nhiều lớp.
12. Tạo hồ sơ chứng minh trạng thái “đạt” hoặc “chưa xác minh” **tại thời điểm và phạm vi cụ thể**, không báo cáo toàn cluster đã an toàn chỉ từ một lệnh audit.

**Tình huống:** một nhóm vận hành chạy `kube-bench` bằng profile dành cho Kubernetes tự quản trên một cluster managed. Tool đánh dấu nhiều kiểm tra file cấu hình `kube-apiserver` là FAIL hoặc không thể đọc. Nhóm định tạo Pod đặc quyền, mount host root để truy cấu hình control plane — nhưng máy chủ control plane thuộc quản lý của cloud provider. Đồng thời audit dashboard hiển thị “80% PASS”, dù một namespace production có Pod cho phép `privileged: true` và ServiceAccount cấp quyền cluster-wide.

Sai ở đây không nhất thiết là cloud provider “không đạt CIS”. Trước tiên phải hỏi: **profile/benchmark có phù hợp nền tảng không; control có khả năng áp dụng và ai sở hữu; có bằng chứng provider-managed nào; các cấu hình khách hàng kiểm soát đã được kiểm chưa?**

**Nguyên tắc:** *Benchmark đúng trước, bằng chứng đúng sau, kết luận đúng phạm vi cuối cùng.* Không tăng quyền/đưa Pod đặc quyền lên cluster chỉ để làm đẹp tỷ lệ kiểm thử.

## 2. CIS Benchmarks là gì và không phải là gì?

### 2.1. Định nghĩa có tính vận hành

Center for Internet Security (CIS) công bố **CIS Benchmarks** cho các nền tảng và sản phẩm cụ thể. Một benchmark thường gồm khuyến nghị cấu hình, lý do, tác động, cách audit và cách remediation, đôi khi có phân loại profile, phương pháp chấm điểm hay đánh giá thủ công. **Cấu trúc, control IDs, câu chữ, profile và cách test phụ thuộc bản phát hành chính xác**.

CIS Benchmarks có thể dùng cho:

- Baseline hardening trước vận hành.
- Kiểm chứng cấu hình sau khi cluster/runtime/upgrades thay đổi.
- Continuous compliance drift detection.
- Bằng chứng cho kiểm toán nội bộ/khách hàng.
- Phân tích gap giữa policy đã duyệt và cấu hình thực.
- Ưu tiên remediation trên cùng môi trường và risk tier.

CIS Benchmarks **không tự thay thế**:

- Vulnerability scanning của image/host/kubelet/CNI/runtime và SBOM/provenance.
- Pentest, kiểm tra bảo mật application, bảo vệ secrets/IAM.
- Kernel/runtime behavioral detection, CNI flow monitoring và incident response.
- Phân tích threat model và kiến trúc đa tenant.
- Security certification/compliance chính thức nếu chỉ có một báo cáo của công cụ tự động.

### 2.2. Recommendation, profile, scored/manual và exception

| Khái niệm | Ý nghĩa cần giữ | Sai lầm |
|---|---|---|
| Benchmark release/version | Bản tài liệu cho một product/platform và thời điểm | Chỉ ghi “CIS Kubernetes” không có version |
| Recommendation/control ID | Mục tiêu cấu hình và audit/remediation tương ứng của bản cụ thể | Tự bịa ID hoặc copy ID giữa versions |
| Profile/level | Tập khuyến nghị theo mức siết chặt/môi trường, nếu benchmark có | Áp một profile cứng cho mọi workload |
| Automated audit | Có phép kiểm máy móc cho một phần trạng thái | Coi `kube-bench PASS` là toàn bộ kiểm soát |
| Manual audit | Cần người kiểm chứng evidence/process/config | Tự đóng PASS vì tool không kiểm |
| Scored/assessment | Cách đánh giá tùy recommendation/profile/tool/version | So “% PASS” giữa hai profile khác nhau |
| Applicability | Control thực sự áp vào asset/node/runtime/managed service hay không | N/A tất cả findings khó sửa |
| Inherited control | Nhà cung cấp quản phần đó, cần provider attestation/evidence | Đánh đồng inaccessible với PASS |
| Compensating control | Biện pháp đạt mục tiêu tương đương/giảm rủi ro, theo governance | Dùng để giấu một FAIL vô thời hạn |
| Exception | Ngoại lệ có risk owner, bằng chứng, scope/expiry | Gắn exception với toàn bộ cluster tùy tiện |

**Không tái bản các khuyến nghị CIS có bản quyền trong tài liệu này.** Các tên lĩnh vực bên dưới là diễn giải mục tiêu cấu hình phổ biến. Muốn đối chiếu và báo audit **phải tham chiếu recommendation ID, profile, audit/remediation text từ bản benchmark được tổ chức truy cập hợp pháp**, kèm ngày kiểm.

### 2.3. “CIS compliant” cần có định nghĩa kiểm toán

Một báo cáo phù hợp nên nêu: “Đã kiểm các controls áp dụng trong benchmark X version Y, profile Z cho tập assets A tại timestamp T; có PASS n mục, FAIL m mục, MANUAL/UNKNOWN k mục và exceptions đã phê duyệt; xem evidence refs.”

Không kết luận “Kubernetes đã được CIS chứng nhận” chỉ từ công cụ cộng đồng; **tool không phải certification body**. Không gộp status “NOT TESTED”, “MANUAL”, “NOT APPLICABLE” vào PASS để đẩy compliance score.

## 3. Chọn benchmark phù hợp nền tảng trước khi đánh giá

### 3.1. Ma trận chọn nguồn

| Môi trường thực tế | Baseline cần xem xét | Những điều tránh nhầm |
|---|---|---|
| **Docker Engine** trên Linux VM | CIS Docker Benchmark phù hợp phiên bản/sản phẩm + CIS Linux OS Benchmark tương ứng | Không áp nguyên bộ Docker daemon checks lên containerd-only node |
| **Docker rootless** hoặc Docker Desktop | Docker-related controls áp dụng + host/Desktop/OS-specific guidance | Một số daemon/root paths/permissions khác rootful Linux daemon |
| **Kubernetes self-managed** (control plane và worker do tổ chức quản) | CIS Kubernetes Benchmark phù hợp release/distribution + node OS/runtime controls | Không giả định mọi distro cùng file paths/flags |
| **EKS** managed control plane và EC2 worker nodes | CIS benchmark/profile cho EKS nếu có phiên bản phù hợp + AWS/EKS controls + Linux/node/runtime | Không SSH hay mount host filesystem control plane AWS quản |
| **EKS Fargate** | EKS-specific applicable controls + workload/IAM/network/audit + provider responsibility | Không yêu cầu customer chạy kube-bench host-level bên trong Fargate |
| **GKE Standard** | GKE-specific profile/benchmark nếu phù hợp + node pool/cloud IAM/network/PSS | Một số master/control plane settings provider-managed |
| **GKE Autopilot** | GKE Autopilot applicability + policy/workload controls và provider evidence | Không giả định truy node SSH/kubelet flags theo cách Standard |
| **AKS** | AKS-specific CIS profile nếu có và đúng phiên bản + Azure controls/managed node options | Cấu hình control plane Microsoft quản không thể sửa như bare-metal |
| **OpenShift** | Benchmark/hardening guide phù hợp OpenShift version + SCC/security operator | Không áp Kubernetes upstream file-path assumptions nguyên xi |
| **Kubernetes với containerd/CRI-O** | Kubernetes/distribution + host OS/runtime-specific controls | Docker daemon absent không phải FAIL cho Docker daemon item |
| **Windows container nodes** | Windows Server/Windows container/K8s controls tương ứng | Không áp Linux seccomp/capabilities như đang chạy Linux node |
| **Cloud Run / Azure Container Apps / ECS Fargate** | Provider-specific security configuration guidance + CIS benchmark của underlying service/cloud nếu có | Không đánh giá product như thể nó cho quyền quản host Docker/kubelet |
| **Registry, CI/CD, image build** | CIS profile thích hợp cho platform dùng (cloud account/registry/OS...) + supply-chain policy | Đừng coi host/cluster CIS là đã kiểm SBOM/signatures |

**Điều kiện quan trọng:** tên benchmark trong CIS catalog và availability có thể thay đổi. **Không giả định luôn có một CIS Benchmark chính thức dành riêng cho mọi bản EKS/GKE/AKS/Autopilot/managed runtime.** Kiểm tra catalog công khai/tài liệu được cấp phép để xác nhận **product name, latest applicable version, profile và support scope** trước khi chọn.

### 3.2. Kiểm phiên bản thật

Các thông tin ít nhất cần có:

- Kubernetes **server version**, distribution, release channel và API compatibility.
- Cụ thể **EKS/GKE/AKS/OpenShift** hoặc upstream/kubeadm/k0s/k3s/RKE2; không coi mọi distro là upstream.
- Node OS image/generation, architecture và support window.
- CRI runtime engine/version (Docker Engine/containerd/CRI-O) và rootless/rootful mô hình.
- Cloud account/project/subscription/region và managed service mode.
- Cluster/node pool classes (Linux/Windows, GPU, Fargate, Autopilot, sandbox runtime).
- Benchmark **official release/version + exact profile** được phê duyệt.
- Tool version, benchmark mapping/config version và audit permissions.
- Loại asset thật sự được đánh giá; control-plane components có thể không hiện ra từ customer API.

**Không copy `--benchmark version-x` từ một blog khi version máy chủ khác**. Lệnh cho scanner phải phù hợp benchmark/config/mapping mà tool hỗ trợ, không chỉ là gần giống số phiên bản Kubernetes.

### 3.3. Hai ví dụ sai và cách sửa

**Sai:** cluster dùng containerd-only nhưng team đánh giá “Docker daemon TLS không cấu hình” là FAIL.  
**Đúng:** chứng minh không có Docker Engine trong asset scope; mục Docker daemon đó là **NOT_APPLICABLE** (có source và reason). Đánh giá containerd/CRI/K8s host theo baseline thực, không kết luận runtime an toàn từ việc Docker absent.

**Sai:** EKS managed control plane không có file `/etc/kubernetes/manifests/kube-apiserver.yaml` trong customer node; team gắn FAIL.  
**Đúng:** chọn EKS-specific applicable scope, phân loại provider-managed control, tra **provider documentation, independent attestations/certifications nếu có và các cấu hình khách hàng kiểm soát**, ghi INHERITED/UNKNOWN với evidence. Không tự ghi PASS chỉ vì không có quyền xem.

## 4. Scope và tài sản: một cluster không phải một cấu hình đồng nhất

### 4.1. Ranh giới lớp kỹ thuật

```mermaid
flowchart TD
  A["CIS product/version/profile selection"] --> B["Cloud account / managed service config"]
  A --> C["Kubernetes control plane"]
  A --> D["Worker node OS / Kubelet / CRI"]
  A --> E["K8s API: RBAC, admission, audit, namespaces"]
  A --> F["Pod/workload: privileges, identity, storage, network"]
  A --> G["Image registry / build provenance"]
  B --> OWN["Owner + applicability + evidence"]
  C --> OWN
  D --> OWN
  E --> OWN
  F --> OWN
  G --> OWN
  OWN --> REM["Risk / remediation / validation"]
```

Một cluster có thể cùng lúc có:

- Managed control plane và self-managed node groups.
- Linux amd64, Linux arm64, Windows hoặc GPU node pools.
- Node pool chạy containerd, sandbox runtime như gVisor hoặc VM-backed Kata.
- Tenant namespaces có exposure/PSA policy khác nhau.
- Production và dev khác nhau về data classification/SLO.
- Operator-generated Pods, ephemeral debug containers, Job/CronJob.
- Các regions/clusters với CIS policy versions khác nhau.

Vì vậy không thể đánh giá tất cả bằng **một Pod test, một node SSH hay một manifest duy nhất**.

### 4.2. Mẫu asset/benchmark record

```yaml
# Hồ sơ đánh giá, KHÔNG PHẢI Kubernetes resource.
assessment:
  id: CIS-LAB-2026-001
  environment: production
  clusterIdentity: "org/project/cluster-immutable-id"
  clusterProvider: "managed-kubernetes-provider"
  distributionAndVersion: "verify-from-platform-inventory"
  kubernetesVersion: "read-server-version"
  benchmarkName: "approved-benchmark-title"
  benchmarkRelease: "exact-approved-release"
  profile: "approved-profile"
  approvalSource: "security-baseline-policy-id"
  assessmentTimeUtc: "2026-12-14T09:00:00Z"
  scope:
    controlPlane: "provider-managed"
    nodePools: ["linux-pool-A", "windows-pool-B"]
    namespaces: ["payments", "platform-monitoring"]
    containerRuntime: "discover-per-node"
  evidence:
    benchmarkDocument: "restricted-reference-id"
    apiSnapshot: "restricted-evidence-store-ref"
    providerAttestation: "UNKNOWN"
    nodeLevelEvidence: "NOT_COLLECTED"
  accountableOwner: "platform-security-owner"
```

Mọi identifiers là **ví dụ giả**. Ngày và verdict không phải kết quả đã kiểm production. Với asset có dữ liệu nhạy cảm, không xuất full kubeconfig, API tokens hoặc raw Secret manifests vào evidence ticket.

### 4.3. Bản đồ “ai có quyền thay đổi?”

| Lớp | Owner thường gặp khi self-managed | Owner thường gặp khi managed |
|---|---|---|
| API server flags/control-plane host files | Kubernetes Platform | Cloud provider cho hạ tầng/flags không lộ; khách hàng cho exposed knobs |
| Control-plane audit sink/retention | Platform/Security | Customer config + provider service theo sản phẩm |
| Worker OS/kubelet config | Node Platform | Customer-managed nodes: khách hàng; managed/Fargate/Autopilot: phụ thuộc sản phẩm |
| Kubernetes RBAC/admission policies | Platform/Security/App | Khách hàng, trong giới hạn managed service |
| Pod templates/securityContext | App/Platform policy | Khách hàng, subject to provider restrictions |
| Container images/SBOM/signing | App/CI/Registry | Khách hàng |
| Node network/CNI/NetworkPolicy | Network/Platform | Shared responsibility theo CNI/provider mode |
| Cloud IAM/KMS/private API endpoints | Cloud Platform/Security | Khách hàng cấu hình exposed options, provider vận hành backend |
| Secrets/app logging/data classification | App/Platform/Security | Khách hàng theo product contract |

**INHERITED không đồng nghĩa VERIFIED.** Một số mục yêu cầu bằng chứng cấu hình backend từ provider; có thể chỉ có tài liệu trách nhiệm chung và không đủ để khẳng định control đã đạt. Ghi confidence và yêu cầu evidence phù hợp.

## 5. Chuẩn hóa trạng thái kết quả: không được “đếm thiếu thành đạt”

### 5.1. Mô hình trạng thái đề xuất

| State | Cách dùng | Bằng chứng đi kèm |
|---|---|---|
| **PASS** | Đã kiểm một yêu cầu áp dụng và đúng theo benchmark version/profile | Raw config/API output, evaluator method, time |
| **FAIL** | Kiểm chứng yêu cầu áp dụng nhưng sai | Giá trị quan sát + expected condition + owner |
| **MANUAL_REVIEW** | Không có phép kiểm tự động đủ, cần human reviewer | Checklist/screenshot/log/approval |
| **NOT_APPLICABLE** | Control không áp vào asset theo logic benchmark, có reason | Product/runtime evidence, scope và sign-off |
| **INHERITED** | Provider/managed operator thực hiện control | Provider documentation/attestation + applicability decision; không tự coi PASS |
| **UNKNOWN** | Thiếu quyền, nguồn, tool coverage, mapping hoặc dữ liệu | Missing fields, reason, owner, deadline |
| **CONFLICT** | Các nguồn khác nhau hoặc kết quả manual/automation bất đồng | Cả raw sources, versions, follow-up |
| **EXCEPTION** | Finding vẫn fail nhưng risk owner chấp thuận bù trừ/giới hạn có hạn | Exact assets/control ID, compensating controls, expiry |
| **RETEST_PENDING** | Đã gửi remediation nhưng chưa thu bằng chứng sau thay đổi | Change ID, test plan, deadline |

Một benchmark/tool có thể dùng các từ riêng như `PASS`, `FAIL`, `WARN`, `INFO`. **Adapter phải ánh xạ một cách có kiểm toán**, không biến mọi `WARN` thành FAIL hoặc PASS. Với `kube-bench`, kết quả `WARN` thường phản ánh kiểm tra thủ công hoặc ngữ cảnh chưa tự xác minh được; đọc đúng output/test config và bản benchmark được dùng.

### 5.2. Quy tắc N/A, inherited và unknown

- **NOT_APPLICABLE:** có reason dựa vào loại platform và control; ví dụ không tồn tại Docker daemon trên node containerd-only. Ghi evidence kết quả kiểm asset/runtime.
- **INHERITED:** nhà cung cấp chịu trách nhiệm, nhưng cần **nguồn evidence và cách đánh giá trách nhiệm**. Tách “provider controls” khỏi “customer knobs”.
- **UNKNOWN:** không có access/file/raw evidence hoặc scanner không support platform. **Không tự đổi thành N/A** vì phải dễ dàng báo cáo.
- **EXCEPTION:** control áp dụng và fail hoặc khác baseline nhưng có risk acceptance; **không coi PASS**.
- **MANUAL_REVIEW:** người kiểm phải ghi kết luận PASS/FAIL/UNKNOWN sau review, không “bỏ qua vì thủ công”.

### 5.3. Điểm số: mẫu tính minh bạch

Giả sử profile có 20 khuyến nghị trong scope, sau phân loại:

```text
PASS = 9
FAIL = 4
MANUAL_REVIEW = 3
UNKNOWN = 2
NOT_APPLICABLE = 1
INHERITED = 1
TOTAL = 20
```

Không được công bố “9/9 = 100%” chỉ vì chỉ chọn controls có PASS. Tỷ lệ trong danh sách áp dụng tự động có thể là một chỉ báo, nhưng **phải công bố cả 4 FAIL, 3 MANUAL, 2 UNKNOWN, 1 INHERITED và logic denominator**. Nếu benchmark có scoring riêng, dùng scoring method chính thức theo đúng profile và minh bạch những items không tính điểm.

## 6. Ma trận map mục tiêu CIS vào kỹ thuật bảo mật container

Các ví dụ dưới đây **không trích nguyên văn yêu cầu CIS** và không tuyên bố control ID cụ thể. Mỗi hàng là một **security objective** thường gặp để học viên tự gắn vào recommendation chính xác của bản đã duyệt.

| Mục tiêu | Asset/nguồn cấu hình | Phép kiểm chỉ đọc hoặc evidence | Chủ chịu trách nhiệm |
|---|---|---|---|
| Không expose Docker daemon TCP không bảo vệ | Docker Engine host/daemon | Daemon launch options + socket/TLS firewall config theo quyền | Host/Platform |
| Phân quyền Docker/containerd socket | Host filesystem/systemd | File permissions/group/socket API security evidence | Host/Platform |
| Docker daemon logging/audit | Daemon + host logs | Logging config + log retention/transport | Platform/SOC |
| Worker host patch/support | Node OS/runtime/kubelet | Inventory, package advisory/version evidence | Node Platform |
| API server authn/authz | K8s control plane | Self-managed flags hoặc managed provider evidence + actual RBAC tests | K8s/Cloud Platform |
| API audit enabled and retained | K8s audit/cloud log sink | Audit policy/config, sample safe events, retention | Platform/SOC |
| etcd access/encryption in transit/at rest | etcd/control plane/cloud | TLS/config/keys/provider attestation where available | Platform/Provider |
| Secrets encryption at rest | API server encryption config/KMS | Config evidence/provider feature flag + accepted threat model | Platform/Cloud |
| Kubelet protected endpoints | Worker Kubelet | Node-specific kubelet config/port auth/TLS evidence | Node Platform |
| Kubernetes RBAC least privilege | Roles/Bindings/ServiceAccounts | API snapshots + effective permission probes | Platform/App |
| Block privileged/host namespaces | PodSpec/admission policy | PSA/PSS policies + actual PodSpec/readback | App/Security |
| Non-root, no privilege escalation, capabilities | Pod securityContext | Regular/init/ephemeral containers + runtime compatibility | App/Platform |
| Seccomp/apparmor/SELinux appropriate | Linux node/runtime + PodSpec | Profile fields, RuntimeClass/platform support, host evidence | App/Platform |
| Limit hostPath/device/runtime socket | Pod volumes/Pod specs/admission | Host access inventory and exceptions | App/Platform |
| Network segmentation and egress | CNI/NetworkPolicy/cloud firewall | Policies + CNI implementation + traffic tests | Network/Platform |
| Image provenance and registry access | Registry/CI/admission | Immutable digests, signing/SBOM/push IAM/audit | App/Security/Registry |
| Reduce service token exposure | PodSpec/ServiceAccount/RBAC | Automount setting + actual RBAC + token exposure | App/Platform |
| Resilient workload/config updates | Controllers/rollout/CI/CD | Versioned templates, change logs, canary and readback | SRE/App |

**Cần phân biệt:** nhiều hàng như image signing, SBOM, workload egress posture là **kiểm soát bổ sung của chương trình DevSecOps**, không thể khẳng định tất cả đều là scored recommendations trong mọi CIS Kubernetes/Docker Benchmark. Học viên phải gắn **đúng tài liệu** thay vì “cộng điểm CIS” cho các controls không thuộc benchmark.

## 7. Thiết kế evidence record có thể audit được

### 7.1. Schema kết quả đánh giá (minh họa)

```json
{
  "assessmentId": "cis-lab-2026-001",
  "benchmark": {
    "publisher": "CIS",
    "product": "selected-product-and-distribution",
    "release": "approved-benchmark-release",
    "profile": "approved-profile",
    "recommendationId": "COPY-FROM-APPROVED-DOCUMENT"
  },
  "asset": {
    "environment": "lab",
    "clusterId": "cluster-lab-01",
    "kind": "Namespace",
    "namespace": "payments",
    "name": "payments",
    "uid": "object-uid-placeholder"
  },
  "ownership": {
    "controller": "platform-security",
    "serviceOwner": "payments-service-owner",
    "providerResponsibility": "customer"
  },
  "check": {
    "method": "kubernetes-api-readonly",
    "tool": "kubectl",
    "toolVersion": "record-version",
    "runAtUtc": "2026-12-14T09:00:00Z"
  },
  "result": {
    "state": "MANUAL_REVIEW",
    "observed": "namespace has enforce=baseline",
    "expected": "determined-from-approved-benchmark-and-policy",
    "applicable": true,
    "confidence": "PARTIAL"
  },
  "evidence": {
    "rawRef": "secure-evidence-store://assessment/item-id",
    "sourceSystem": "kubernetes-api",
    "collectedAtUtc": "2026-12-14T09:00:01Z",
    "integrityDigest": "NOT_CALCULATED",
    "redaction": "names-and-labels-only"
  },
  "remediation": {
    "owner": "platform-security",
    "ticket": "LAB-CONTROL-001",
    "status": "PENDING_REVIEW"
  }
}
```

Tất cả IDs, status và đường dẫn trong record là **dữ liệu giả**. Không ghi `integrityDigest` giả như thể đã tính trên raw evidence. Một Kubernetes `uid` chỉ tồn tại cho object thật; nếu chưa lấy được thì field phải `UNKNOWN`, không lấp bằng name.

### 7.2. Bằng chứng tốt có những thuộc tính nào?

- **Đúng nguồn:** raw Kubernetes API/host configuration/provider service audit, không chỉ screenshot “green”.
- **Đúng asset:** cluster identity, node pool/namespace/workload UID, version và environment.
- **Đúng thời điểm:** timestamp UTC và freshness; Pod/config có thể thay đổi sau đánh giá.
- **Đúng benchmark:** release/profile/recommendation ID/mapping version có thể kiểm lại.
- **Đúng phương pháp:** tool version, quyền chạy, API/flag/profile và giới hạn.
- **Có expected/observed:** bản gốc hoặc snapshot có provenance; không chỉ boolean.
- **Có ownership:** ai xử lý và ai phê duyệt ngoại lệ.
- **Được bảo vệ:** ACL, retention, redaction, checksums/immutable storage nếu quy trình yêu cầu.
- **Có phạm vi chưa kiểm:** manual/unknown/inherited và lý do.

### 7.3. Bảo vệ audit evidence khỏi lộ dữ liệu

Không xuất `kubectl get secrets -o yaml`, `kubectl config view --raw`, KMS material, CI private keys hoặc environment chứa tokens vào báo cáo. Với Kubernetes Audit mức `RequestResponse`, logs có thể chứa nội dung nhạy cảm; Security/Platform quyết định policy và redaction. Nếu cần lưu manifests chứa config nội bộ, dùng restricted evidence store; ticket chung chỉ giữ sanitized summary + reference.

## 8. Quy trình assessment định kỳ và khi có thay đổi

### 8.1. Mười bước

1. **Inventory:** ghi toàn bộ clusters/nodes/runtimes, cloud modes, namespace classes và owners.
2. **Select:** lấy benchmark bản được phê duyệt, đúng release/profile cho từng product.
3. **Scope:** áp từng recommendation vào tài sản thực; phân loại customer/provider/shared/N/A.
4. **Plan evidence:** map raw sources, phương pháp tự động vs thủ công, quyền read-only cần thiết.
5. **Collect:** chụp cấu hình và timestamps, tránh thay đổi hệ thống chỉ để test.
6. **Evaluate:** expected vs observed, ghi PASS/FAIL/MANUAL/UNKNOWN/INHERITED/CONFLICT.
7. **Risk-prioritize:** đặt critical threats, public exposure, IAM, secret/data access và confidence trước.
8. **Remediate:** thay đổi bằng GitOps/IaC/chính sách được duyệt; canary/rollback và impact review.
9. **Retest:** chụp lại đúng asset/recommendation theo benchmark version sau change, kiểm runtime behavior khi cần.
10. **Report/monitor:** trích compliance coverage và unresolved gap/expiry; kích hoạt re-check khi drift/upgrade.

### 8.2. Khi nào re-assessment?

- Kubernetes minor upgrade, node OS/AMI image refresh, CRI/runtime migration.
- Chuyển self-managed → managed hoặc chuyển managed node type (EC2 → Fargate/Autopilot).
- Thay benchmark release/profile hoặc security baseline.
- Thêm Windows/GPU/arm64/sandbox node pools.
- Admission/PSA/RBAC/NetworkPolicy/ServiceAccount/IAM changes.
- Cloud API public endpoint/network/audit/KMS key policy changes.
- Incident phát hiện misconfiguration hoặc một exception sắp hết hạn.
- Periodic reviews theo cadence rủi ro được phê duyệt, không chỉ mỗi lần audit bên ngoài.

**Kết quả kỳ vọng:** một đánh giá tốt ghi rõ **những gì đã xác minh, những gì chưa thể xác minh và ai xử lý**, không tạo Pod đặc quyền để chạy tool không phù hợp trên managed service.

## 9. Kubernetes API authorization và RBAC: kiểm quyền thực, không chỉ tên Role

### 9.1. Các câu hỏi kiểm chứng

- API server xác thực user/service identity bằng cơ chế nào? Có yêu cầu client certificate/OIDC phù hợp không?
- Authorization mode/chain và admission mechanisms có đáp ứng baseline theo distribution/version không?
- Các `ClusterRoleBinding` nào gán `cluster-admin` hoặc quyền rộng cho nhóm/user/ServiceAccount?
- Có Role/ClusterRole wildcard `*` trên resources/verbs, `escalate`, `bind`, `impersonate` hoặc `pods/exec`?
- Namespace tenants có phân quyền riêng không? ServiceAccounts của apps có thực sự cần Kubernetes API?
- Có policy về `anonymous-auth`, API endpoint access và audit không? Với managed control plane phải xác định **knobs khách hàng được phép cấu hình**.
- Có credentials được sử dụng trong container image/CI thay vì projected service account tokens/managed workload identity không?
- Các aggregated ClusterRoles/role bindings có làm effective privileges khác dữ liệu nhìn từ một Role không?

### 9.2. Đọc cấu hình, không suy chỉ từ tên role

Một Pod có `serviceAccountName: default` không tự chứng minh có hoặc không có quyền; ServiceAccount có thể bị bind qua RoleBinding/ClusterRoleBinding. Việc tên Role là `viewer` cũng không bảo đảm quyền ít nếu rules có wildcard. Phải đọc **rules, bindings, scope và subjects**.

Ví dụ bảng mapping:

| Mục tiêu | Bằng chứng | Điểm dễ sai |
|---|---|---|
| Least-privilege workload identities | ServiceAccount → RoleBinding/ClusterRoleBinding → rules | Không bỏ sót ClusterRoleBindings cluster-wide |
| Giới hạn API access | `automountServiceAccountToken` và effective RBAC | Automount false không làm SA biến mất hoặc xóa cloud IAM |
| Cluster-admin restrictions | Subjects của ClusterRoleBindings tới cluster-admin và tương đương | Roles khác có escalation/wildcards |
| API request audit | API audit sink enabled, policy/filter/retention evidence | `kubectl get events` không phải Kubernetes Audit |
| Authentication boundary | API server / cloud identity config và authorized networks | Không chứng minh từ một Pod manifest |

### 9.3. Vì sao `kubectl auth can-i` có giới hạn?

`kubectl auth can-i` kiểm quyền của identity hiện tại đối với API action, hữu ích cho **kiểm thử có chủ đích**. Nó không đại diện mọi user/ServiceAccount và không cho toàn bộ policy history. Các tùy chọn impersonation như `--as` chỉ dùng khi người đánh giá **được cấp quyền impersonate và có phê duyệt**, không giả danh users để khám phá quyền trái phép.

Một lệnh `kubectl auth can-i --list -n lab` có thể dùng như **hint theo effective authorizer**, nhưng có caveats về non-resource URLs/authorization mechanisms và context; đối chiếu với bindings, policy và test case rõ.

## 10. Pod Security Standards/Admission và CIS: giao nhau nhưng không thay nhau

### 10.1. Ba mức PSS theo Kubernetes

- **Privileged:** tập chính sách rộng, cho phép workload có nhiều cấu hình đặc quyền.
- **Baseline:** ngăn các dạng privilege escalation phổ biến và các chức năng host-level rủi ro theo phiên bản chuẩn.
- **Restricted:** siết mạnh hơn theo các yêu cầu cấu hình bảo mật Pod.
- **Pod Security Admission (PSA):** cơ chế admission tiêu chuẩn thực thi namespace labels `enforce`, `audit`, `warn` theo profile/version.
- Có thể có chính sách khác như Kyverno/Gatekeeper/OPA, cloud admission controls hoặc OpenShift SCC; chúng có semantics/phạm vi khác.

**Không đồng nhất:** namespace `enforce=restricted` không tự chứng minh mọi CIS Kubernetes recommendation khác đã PASS (RBAC, audit, encryption, kubelet, registry...). Ngược lại, một benchmark không thay PSS version-specific checks.

### 10.2. Các nhãn Pod Security Admission

Ví dụ **chỉ minh họa**:

```yaml
metadata:
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: v1.30
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
```

**Giới hạn quan trọng:**

- Version `v1.30` trên chỉ là **giá trị ví dụ**, **không** phải khuyến nghị dùng cố định; chọn version phù hợp Kubernetes/PSS đang vận hành. Khi đổi versions, field và requirements có thể khác.
- `enforce` mới quyết định chặn API create/update thuộc phạm vi admission; `audit` và `warn` **không ngăn deploy**.
- Namespace không có label PSS không có nghĩa không có policy khác; nhưng cũng không được báo “Restricted enforced” nếu chỉ thấy namespace label `audit`.
- Existing Pods có thể vẫn vi phạm sau khi namespace chuyển chính sách; audit hiện tại và workload inventory vẫn cần.
- Exemptions, service accounts/users/runtimeClass/namespace exceptions và controller behavior phụ thuộc cấu hình/phiên bản.
- Windows Pod security semantics khác Linux; không áp `seccomp`/Linux capabilities theo cách tương tự cho Windows containers.

### 10.3. PSS Restricted không yêu cầu mọi tùy chọn hardening

Một số khuyến nghị DevSecOps như `readOnlyRootFilesystem: true` là kiểm soát hữu ích nhưng **không được mặc định coi là requirement bắt buộc của PSS Restricted ở mọi Kubernetes release**. Cần tách:

1. Requirement từ PSS version đang dùng.
2. Requirement từ CIS Benchmark/version/profile chính xác.
3. Requirement từ security baseline riêng của tổ chức.
4. Vendor/operator workload exceptions được phê duyệt.

Một report có thể ghi: “PSS Restricted PASS nhưng organization hardening policy về read-only rootfs FAIL”. Đó là kết quả hợp lệ khi mỗi finding có **source policy khác nhau**.

## 11. Linux Pod securityContext: cách đọc chính xác và cấu hình an toàn

### 11.1. Các field thường được xem xét

| Field | Vị trí thường gặp | Ý nghĩa / caveat |
|---|---|---|
| `runAsNonRoot` | Pod hoặc container securityContext | Yêu cầu non-root; image USER và runtime override phải phù hợp |
| `runAsUser` | Pod/container securityContext | UID cụ thể; UID nonzero không tự chứng minh host policy đầy đủ |
| `allowPrivilegeEscalation` | **Container** securityContext | Linux no_new_privs, có ngoại lệ/behavior liên quan privileged/host context |
| `capabilities.drop` | **Container** securityContext | Giảm Linux capabilities, ví dụ `ALL`; xem needed adds/exceptions |
| `privileged` | Container securityContext | Đặc quyền rộng; không tự suy từ tên image hoặc namespace |
| `seccompProfile.type` | Pod/container securityContext | `RuntimeDefault`/`Localhost` theo runtime; `Unconfined` giảm bảo vệ |
| `readOnlyRootFilesystem` | Container securityContext | Hardening hữu ích; app cần write path riêng khi cần |
| `hostNetwork`/`hostPID`/`hostIPC` | PodSpec | Chia sẻ host namespaces; có use cases hệ thống cần review |
| `hostPath` | Pod volume | Host filesystem exposure; không đủ nhìn mount readOnly là an toàn |
| `procMount` | Container securityContext | Nondefault proc mounts có thể mở rộng visibility |
| `hostPort` | Container ports | Port binding trên node; kiểm exposure/NetworkPolicy/risk |
| `serviceAccountName` | PodSpec | K8s API identity; cần kiểm quyền và automount |
| `automountServiceAccountToken` | PodSpec/ServiceAccount | Tắt API token mount khi app không cần; cloud workload identity có nuances |

**Nếu một field không hiện:** Kubernetes/defaulting/runtime behavior có thể xác định giá trị hiệu dụng. Không kết luận “fail” hoặc “pass” từ việc field null nếu benchmark đang yêu cầu trạng thái **effective runtime**, trừ khi chính policy quy định **explicit value**. Ghi nguồn/defaulting/version và kiểm ở đúng lớp.

### 11.2. Manifest minh họa cho Linux workload ít quyền

```yaml
# CHỈ MẪU, KHÔNG kubectl apply nguyên văn.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-restricted
  namespace: security-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: demo-restricted
  template:
    metadata:
      labels:
        app: demo-restricted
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
          image: registry.example.invalid/demo/app@sha256:<approved-64-hex-digest>
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: scratch
              mountPath: /tmp
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: 64Mi
```

**Giải thích:**

- Image digest là placeholder và repo `example.invalid` không tồn tại để triển khai; đây là **đầu bài thiết kế**, không runbook deploy thực.
- App phải thực sự chạy được dưới UID 10001; kiểm file ownership/read-write paths và readiness/liveness để tránh outage.
- `readOnlyRootFilesystem` không làm `emptyDir` tự read-only; cần giới hạn storage/permissions.
- `automountServiceAccountToken: false` có thể làm hỏng workload cần Kubernetes API; thiết kế workload identity đúng yêu cầu.
- `seccompProfile: RuntimeDefault` tùy container runtime/OS/kernel; default profile không giống mọi node.
- Cài `capabilities.drop: ALL` và `allowPrivilegeEscalation: false` cần review chức năng cần syscalls/capabilities của app và các init containers.
- Kubernetes admission kiểm policy trong API request; trạng thái hiện tại của một Pod đang chạy có thể khác trạng thái của template sau rollback/change.
- Pod template chỉ gồm một container trong ví dụ; production phải xét **mọi init/sidecar/ephemeral containers**.

### 11.3. So với những cấu hình nguy hiểm

Một Pod có thể vi phạm nhiều mục tiêu nếu chứa:

```yaml
# ANTI-PATTERN để nhận diện, KHÔNG deploy.
spec:
  hostPID: true
  hostNetwork: true
  containers:
    - name: demo
      image: registry.example.invalid/demo/unsafe:example
      securityContext:
        privileged: true
        allowPrivilegeEscalation: true
      volumeMounts:
        - name: host-root
          mountPath: /host
  volumes:
    - name: host-root
      hostPath:
        path: /
```

Không chạy manifest nguy hiểm để “test” benchmark. Dùng **offline static review** và policy validation cho lab; production finding dựa vào PodSpec snapshot và threat model/approved exceptions.

## 12. Kubelet, control plane, etcd và host: đừng đoán từ Kubernetes API

### 12.1. Các lớp thường cần host/provider evidence

| Lớp | Ví dụ yêu cầu đánh giá | Nguồn evidence thích hợp |
|---|---|---|
| API server | Authn/authz, API audit, admission, TLS, endpoint exposure | Self-managed flags/manifests; managed exposed settings + provider docs/evidence |
| Controller manager | Leader election, service account/token signing và runtime flags liên quan | Node/control-plane config self-managed hoặc managed provider |
| Scheduler | Host/control-plane secure communication/config | Self-managed component config hoặc provider evidence |
| etcd | TLS/client certs, etcd peer/client endpoints và data protection | etcd config/host evidence nếu self-managed; provider-managed controls nếu managed |
| Kubelet | Authentication/authorization, read-only port, webhook, TLS, certificate rotation | Node kubelet config/host or node image/managed service evidence |
| Container runtime | Socket/file permissions, daemon config, namespaces, logging | Host runtime config with node access authorization |
| Worker OS | CIS OS Benchmark, patch level, filesystem/SSH/network/host audit | Node OS baseline report, agent/secure management API |
| Cloud integration | API endpoint visibility, IAM/KMS/audit logs/network | Provider APIs/config and documentation |

**Không truy các file control-plane host của EKS/GKE/AKS như thể cluster tự quản.** Nếu control-plane do provider vận hành, lập responsibility matrix, kiểm exposed customer controls và tài liệu/attestation chính thức, ghi phần evidence chưa có.

### 12.2. Cẩn trọng với kubelet

- Kubelet chạy trên worker nodes; có các API/cổng không dành cho truy cập công khai.
- Cấu hình authn/authz/transport và host access phải được kiểm theo node OS/distribution/runtime/version.
- Không mở kubelet port, tắt certificate verification, dùng unauthenticated curl vào kubelet hoặc cấp cluster-admin chỉ để chạy audit.
- Một số managed nodes không cho SSH; dùng node image baseline/managed config và hỗ trợ provider đúng phạm vi.
- Kubelet read-only port hoặc flag names có thể bị thay, mặc định đổi qua Kubernetes releases; **không sử dụng lệnh kiểm hard-coded của benchmark version cũ**.
- ServiceAccount/RBAC bảo mật Kubernetes API **không** thay bảo mật kubelet endpoint.

### 12.3. etcd và Secrets encryption at rest

Dữ liệu Kubernetes Secrets trong etcd có thể được bảo vệ ở rest bằng API server encryption configuration/KMS hoặc cloud provider configuration, tùy mô hình. **Base64 encoding của Secret YAML không phải encryption.**

Câu hỏi cần trả lời:

1. Cluster control plane self-managed hay provider-managed?
2. Có encryption-at-rest feature/policy/KMS key được bật cho đúng resource class không?
3. Những keys/providers nào có quyền đọc/chỉnh, và có rotation/backup/recovery plan không?
4. K8s RBAC cho phép ai đọc/list/watch Secrets?
5. Application secret management có lưu secrets trong env/logs/PodSpec hoặc external vault không?
6. Có ghi raw evidence về encryption config nhưng **không ghi secret data/key material** không?
7. Nếu provider nói storage encrypted by default, điều đó có tương đương requirement/customer-managed key trong benchmark/profile đang dùng không?

Một cluster mã hóa etcd vẫn có thể rò secrets qua API RBAC quá rộng hoặc application logs.

## 13. NetworkPolicy và network isolation: YAML không đủ nếu CNI không thực thi

### 13.1. Những yếu tố cần kiểm

- NetworkPolicy API objects và **CNI plugin thật** có hỗ trợ/thực thi đầy đủ semantics không?
- Namespace áp default deny, exceptions ingress/egress và DNS/service mesh paths thế nào?
- Có hostNetwork Pods, node-local services, load balancers hoặc cloud firewall bypass không?
- NetworkPolicy có enforce egress cho runtime/environment đó không?
- Có kiểm policy order/selector/endpoints theo đúng namespace/pod labels thực không?
- Một policy có tồn tại nhưng `podSelector` không match workload thì không bảo vệ workload đó.
- Rules có allow-all `0.0.0.0/0` hoặc IPBlock exceptions cần threat review không?
- IPv6, NodeLocal DNSCache và service mesh/eBPF datapath có ảnh hưởng kết quả không?

### 13.2. YAML default-deny để phân tích offline

```yaml
# CHỈ ĐỂ REVIEW, KHÔNG ÁP DỤNG LÊN PRODUCTION.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: security-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

**Hệ quả:** nếu CNI hỗ trợ NetworkPolicy, policy này chặn ingress và egress cho Pods thuộc namespace đó, có thể chặn **DNS, storage, metrics, health probes và API calls**, tùy đường đi. Không apply trên namespace production nếu chưa thiết kế allow rules và rollout strategy.

Trong lab **chỉ đọc**, dùng manifest như dữ liệu tĩnh để nhận diện scope. Kiểm trạng thái enforcement thật phải có **authorized traffic test trong staging**, không chỉ đọc YAML.

### 13.3. N/A phải có lý do

Nếu một managed platform không dùng Kubernetes NetworkPolicy API hoặc serverless service có cloud network controls khác, recommendation cần mapping sang product-specific controls theo bản benchmark phù hợp, không “tự tạo Kubernetes NetworkPolicy” ở nền tảng không hỗ trợ.

## 14. Audit logging, host protection và runtime observability

### 14.1. Đối chiếu kiểm soát logging ở ba tầng

| Tầng | Nguồn | Điều cần xác minh |
|---|---|---|
| Kubernetes control-plane audit | API audit policy/sink/provider service | Có bật, event levels/stages, tamper protection, retention, access |
| Node/host logs | Kubelet/CRI/system journal/host audit | Forwarder health, time synchronization, privileged access |
| Workload/runtime security | Process/network/Falco/Tetragon/eBPF/app logs | ContainerID→Pod UID mapping, sensor coverage, event drops |

**Kubernetes Events** (Pod `BackOff`, `Pulled`...) **không phải** API Audit, và API Audit **không tự ghi mọi syscall**. Không tuyên bố event visibility đã kiểm nếu chỉ thấy dashboard log ingestion.

### 14.2. Bảo vệ dữ liệu trong audit

- Audit policy `RequestResponse` trên Secrets hoặc objects có token payload có thể ghi dữ liệu nhạy cảm.
- Retention/immutable storage/role permissions phải phù hợp data classification.
- Correlation theo UTC/eventTime, Pod UID/full container ID và policy version.
- SIEM ticket nên chứa sanitized summary, còn raw evidence giữ trong restricted store.
- Không bật quá mức logs trong production để “PASS” một CIS item mà chưa tính storage costs/PII exposure hoặc provider quotas.
- Cloud-managed control-plane logs cần đúng feature/sink/retention mà khách hàng có quyền cấu hình; provider’s internal logs không mặc định customer-accessible.

### 14.3. Host/Runtime audit là các controls riêng

Docker security options, kernel audit, seccomp, AppArmor/SELinux, cgroups, containerd/Kubelet config và host OS patch state là các lớp khác nhau. Một Docker Engine benchmark không đủ để xác minh Kubernetes RBAC; một namespace PSA policy không đủ để xác minh kubelet network API hay host SSH hardening.

## 15. Docker Engine: chọn đúng phiên bản và phân biệt read-only check với nguy cơ daemon access

### 15.1. Những mục tiêu thường gặp

- Docker daemon socket/TCP exposure không cho phép clients trái phép.
- Nếu daemon remote API được expose, phải có authentication/TLS/network controls đúng policy; tránh unauthenticated TCP endpoints.
- Giới hạn nhóm/users có quyền Docker socket — trên Linux, daemon socket có thể cấp host-level privileges.
- Docker daemon/rootless/userns-remap chính sách phù hợp app/host model.
- Security profiles (seccomp/AppArmor/SELinux) và không bật `privileged` theo mặc định.
- Log driver/retention và host-level audit events.
- Container filesystem/capabilities/ulimits/resource restrictions theo threat model.
- Secrets management, image trust/source, vulnerability/publisher metadata.
- Host OS/systemd/daemon binary/file permissions/patch cadence.
- Không mount host root hoặc Docker socket vào application containers.

**Lưu ý:** không phải mọi hàng trên đều là một CIS Docker Benchmark recommendation trong **mọi version/profile**. Kiểm document chính thức trước khi gắn ID/scored status.

### 15.2. Đọc Docker configuration an toàn

Trên **máy Docker lab được phép**, có thể kiểm:

```bash
# KHÔNG dùng trên Docker daemon không được cấp quyền.
docker context show
docker version
docker info --format '{{json .SecurityOptions}}'

# Chỉ liệt kê containers đã có trên Docker lab.
docker ps --format '{{.ID}} {{.Image}} {{.Names}}'
```

**Bảo mật:** truy cập Docker daemon API/socket thường là quyền mạnh. Một lệnh `docker info` có tính read-only nhưng **quyền dùng daemon** không phải là read-only ở mức ủy quyền. Không bổ sung user vào docker group hoặc gắn `/var/run/docker.sock` vào Pod/app chỉ để audit.

### 15.3. Không tự ghi daemon.json “chuẩn CIS” cho mọi host

Các cài đặt `userns-remap`, rootless mode, log driver, live restore, IP tables, inter-container communication, TLS và defaults có dependency/compatibility riêng. Một cấu hình có thể tốt với standalone Docker Engine nhưng **không áp** cho node Kubernetes dùng containerd hoặc gây lỗi service mesh/storage. Tài liệu/bản audit chính thức + change review + rollback là bắt buộc.

**Anti-pattern:** thấy scanner báo “daemon TLS FAIL” rồi mở Docker TCP API trên port không mã hóa để test. Việc mở port có thể tăng attack surface nghiêm trọng; kiểm từ host config và network policy đã cấp quyền.

## 16. Dùng `kube-bench` và các công cụ đánh giá như thế nào?

### 16.1. Khả năng và giới hạn của kube-bench

`kube-bench` là một công cụ cộng đồng để chạy một tập kiểm tra bảo mật Kubernetes dựa trên các CIS Benchmark controls và configuration test mappings có phiên bản. **Không phải CIS certification**, không tự kiểm tất cả controls/manual items, và kết quả phụ thuộc:

- Benchmark version/profile được chọn.
- Kubernetes distribution/runtime, component paths/flags và version.
- Quyền đọc config host/control-plane/worker.
- Tool version/config YAML test definitions.
- Node role/control-plane access.
- Managed provider restrictions.
- Có items phải đánh giá thủ công/có điều kiện.

Trên cluster managed, việc chạy một Job/Pod có `hostPath: /` hay privileged mount chỉ để kube-bench đọc host files **không phải mặc định được phép**; cần security review, blast-radius analysis và môi trường kiểm thử thích hợp. Không triển khai audit agent với cluster-admin hoặc host mount trong namespace production chỉ để lấy dashboard đẹp.

### 16.2. Lệnh chỉ xem help/version trong máy lab có tool đã cài

```bash
# Trên máy LAB đã cài công cụ đúng nguồn/phiên bản.
kube-bench version
kube-bench --help

# KHÔNG copy một kube-bench run command ngẫu nhiên từ Internet
# lên cluster production. Cần chọn benchmark mapping và scope phù hợp.
```

Các flag và lựa chọn benchmark khác nhau theo tool version. Đừng dùng `--benchmark <version>` trong tài liệu làm lệnh production nếu chưa xác minh benchmark config/local tool support; cũng không sửa filesystem path config để tạo PASS giả.

### 16.3. So sánh lớp công cụ

| Công cụ/lớp | Thích hợp | Không thay thế |
|---|---|---|
| CIS benchmark document + đánh giá manual | Normative recommendation, profile/scoping | Runtime truth, bằng chứng tự động |
| kube-bench hoặc audit runner tương đương | Cấu hình K8s/node/control-plane theo test definitions hỗ trợ | Benchmark hợp đồng + tất cả manual/managed controls |
| CIS-CAT/công cụ vendor có license | Đánh giá theo profile/asset supported | Review N/A/inherited và business risk |
| Static manifest linters/kube-score/kube-linter | Pod/workload design trước deploy | Host/Kubelet/control plane actual state |
| Kyverno/Gatekeeper/OPA policy tests | Admission rules và cluster/workload policy-as-code | Toàn bộ CIS scoped compliance |
| Pod Security Admission | Baseline/Restricted namespace policy enforce/audit/warn | RBAC, encryption, registry, host hardening |
| Container image scanner/SBOM/signing | CVE/provenance của image | Kubernetes configuration benchmark |
| CSPM/KSPM/cloud security posture | Provider IAM/network/audit và managed config | Exact benchmark version/legal audit scope |
| Runtime Falco/Tetragon/CNI logs | Behavioral anomaly/incident evidence | Static config baseline compliance |

**Cần hai nguồn:** (1) kiểm **đúng recommendation** của CIS version/profile và (2) quan sát **config thật** của sản phẩm. Tool PASS chỉ có ý nghĩa nếu profile và check implementation thật sự tương ứng.

## 17. Thực hành A — Kiểm cluster và quyết định benchmark phù hợp (chỉ đọc)

**Mục tiêu:** tạo một hồ sơ platform trước khi chọn CIS Benchmark, thay vì chạy bộ test bất kỳ.

**Điều kiện:** có `kubectl` được tổ chức cho phép dùng với **cluster lab** hoặc dùng bảng inventory mẫu để làm offline. Không cần quyền sửa resources. Nếu không có quyền `list nodes`, ghi `UNKNOWN_NODE_INVENTORY`, không xin cluster-admin.

### 17.1. Preflight context và phiên bản

```bash
# Chỉ chạy với kubeconfig và cluster mà bạn được phép truy cập.
kubectl config current-context

# Hiển thị client/server version theo chức năng phiên bản kubectl.
kubectl version -o yaml

# Nếu được cấp quyền list nodes, xem OS/CRI/Kubelet từng node.
kubectl get nodes -o json |
jq -r '
  .items[]
  | [
      .metadata.name,
      (.status.nodeInfo.operatingSystem // "UNKNOWN"),
      (.status.nodeInfo.architecture // "UNKNOWN"),
      (.status.nodeInfo.osImage // "UNKNOWN"),
      (.status.nodeInfo.kubeletVersion // "UNKNOWN"),
      (.status.nodeInfo.containerRuntimeVersion // "UNKNOWN")
    ] | @tsv
'
```

Trường `containerRuntimeVersion` thường chứa `containerd://...` hoặc `cri-o://...`, không nhất thiết chỉ định đầy đủ node OS support/config. Windows/Linux cluster hỗn hợp phải tách đánh giá.

### 17.2. Chọn profile bằng bảng quyết định

| Input lab | Ví dụ đầu vào | Quyết định |
|---|---|---|
| Kubernetes API server | v1.x.y theo output thực | Tra CIS benchmark được duyệt hỗ trợ version/distribution nào |
| Distribution | EKS/GKE/AKS/OpenShift/upstream | Ưu tiên đúng product-specific assessment scope khi có |
| Node runtime | containerd | Không áp Docker Engine daemon test nếu Docker absent |
| Worker OS | Linux distro A và Windows Server | Tách host OS/PSS checks theo platform |
| Control-plane owner | Managed provider | Phân chia inherited vs exposed customer config |
| Namespace type | production payments | Có owner/risk tier để chọn priority |
| Tool | kube-bench version + mapping release | Verify mapping compatibility; không chọn theo guess |

### 17.3. Hồ sơ nộp bài

```text
Cluster identity/owner: ...
Kubernetes server version: ...
Distribution/product/mode: ...
Linux/Windows node pools and runtimes: ...
Control-plane responsibility: self-managed/managed/hybrid
Benchmark product/release/profile from approved document: ...
Applicability decision source: ...
Manual/provider evidence needed: ...
Tools tested, versions and privileges: ...
Assessment date UTC: ...
State: READY_FOR_ASSESSMENT / PROFILE_NOT_VERIFIED
```

**PASS:** chọn đúng loại benchmark và nêu các thông tin còn thiếu. Một máy không có Docker daemon **không** tự bị đánh FAIL theo kiểm soát Docker daemon.

## 18. Thực hành B — Namespace Pod Security Admission labels (chỉ đọc)

**Mục tiêu:** đánh giá **cấu hình PSA được khai báo** theo namespace, phân biệt enforce/audit/warn và version pin. Chưa kết luận tất cả Pods an toàn.

### 18.1. Đọc nhãn của namespace được phép

```bash
ns="security-lab"

kubectl get namespace "$ns" -o json |
jq '{
  namespace: .metadata.name,
  uid: .metadata.uid,
  enforce: (.metadata.labels["pod-security.kubernetes.io/enforce"] // "UNSET"),
  enforceVersion: (.metadata.labels["pod-security.kubernetes.io/enforce-version"] // "UNSET"),
  audit: (.metadata.labels["pod-security.kubernetes.io/audit"] // "UNSET"),
  auditVersion: (.metadata.labels["pod-security.kubernetes.io/audit-version"] // "UNSET"),
  warn: (.metadata.labels["pod-security.kubernetes.io/warn"] // "UNSET"),
  warnVersion: (.metadata.labels["pod-security.kubernetes.io/warn-version"] // "UNSET")
}'
```

Đây là lệnh chỉ đọc. Nếu namespace không tồn tại hoặc RBAC từ chối, ghi `UNKNOWN`. Không tạo namespace hoặc sửa labels trong production để bài lab “đạt”.

### 18.2. Diễn giải các trường hợp

| Quan sát | Có thể khẳng định | Không thể suy |
|---|---|---|
| `enforce=restricted` | Namespace khai báo enforcement Restricted theo PSA/version, nếu PSA active | Mọi Pods hiện tồn tại và mọi CIS controls đều PASS |
| `audit=restricted`, enforce unset | Có cấu hình audit-level feedback, nếu PSA active | Admission sẽ chặn Pod không hợp lệ |
| `warn=restricted` | Có user warning behavior khi admission hỗ trợ | Workload bị reject |
| Labels unset | Không có explicit PSA namespace label trong snapshot | Không có policy khác/provider default nào |
| `enforce=baseline` | Baseline enforcement được khai báo | Restricted enforcement đã được áp |
| `enforce-version=latest` | Chọn policy của Kubernetes PSS phiên bản mới nhất server hỗ trợ | Requirements cố định qua upgrades |
| `enforce-version=v1.x` | PSS evaluation pinned theo version đó nếu supported | Version này đúng với CIS Benchmark version theo mặc định |

### 18.3. Negative tests chỉ trên giấy

1. Namespace có `audit=restricted` và `enforce=baseline`: nên ghi **enforce Baseline, audit Restricted**, không phải Restricted enforced.
2. Namespace enforce Restricted nhưng Pod cũ `privileged` vẫn tồn tại: đánh giá **existing state** riêng; PSS enforcement không nhất thiết retroactively xóa Pods.
3. PSA được configured exemption cho certain usernames/RuntimeClass/namespaces: không thể chỉ nhìn label để chứng minh mọi API request bị chặn.
4. Một cluster managed có policy engine khác ngoài PSA: cần liệt kê policy sources và precedence.

**PASS:** phân biệt declared enforcement với effective enforcement và có evidence còn thiếu.

## 19. Thực hành C — Đọc securityContext của mọi container (chỉ đọc)

**Mục tiêu:** chụp chính xác PodSpec của regular/init/ephemeral containers, giữ giá trị `false` thay vì mất do jq `//`. Phần này giúp tạo finding evidence chứ **không thay CIS audit implementation chính thức**.

### 19.1. Lệnh trích dữ liệu

```bash
ns="security-lab"

kubectl -n "$ns" get pods -o json |
jq '
  .items[] as $p
  | (
      (($p.spec.containers // [])
        | map(. + {"_kind": "regular"}))
      + (($p.spec.initContainers // [])
        | map(. + {"_kind": "init"}))
      + (($p.spec.ephemeralContainers // [])
        | map(. + {"_kind": "ephemeral"}))
    )[] as $c
  | {
      namespace: $p.metadata.namespace,
      podName: $p.metadata.name,
      podUid: $p.metadata.uid,
      node: ($p.spec.nodeName // "UNSCHEDULED"),
      containerKind: $c._kind,
      containerName: $c.name,
      image: $c.image,
      privileged: (
        $c.securityContext.privileged
        | if . == null then "UNSET" else . end
      ),
      allowPrivilegeEscalation: (
        $c.securityContext.allowPrivilegeEscalation
        | if . == null then "UNSET" else . end
      ),
      readOnlyRootFilesystem: (
        $c.securityContext.readOnlyRootFilesystem
        | if . == null then "UNSET" else . end
      ),
      runAsNonRootContainer: (
        $c.securityContext.runAsNonRoot
        | if . == null then "UNSET" else . end
      ),
      runAsNonRootPod: (
        $p.spec.securityContext.runAsNonRoot
        | if . == null then "UNSET" else . end
      ),
      droppedCapabilities: ($c.securityContext.capabilities.drop // []),
      addedCapabilities: ($c.securityContext.capabilities.add // []),
      seccompAtPod: ($p.spec.securityContext.seccompProfile.type // "UNSET"),
      seccompAtContainer: ($c.securityContext.seccompProfile.type // "UNSET"),
      hostNetwork: (
        $p.spec.hostNetwork
        | if . == null then "UNSET" else . end
      ),
      hostPID: (
        $p.spec.hostPID
        | if . == null then "UNSET" else . end
      ),
      hostIPC: (
        $p.spec.hostIPC
        | if . == null then "UNSET" else . end
      ),
      hostPaths: [
        $p.spec.volumes[]?
        | select(.hostPath != null)
        | {name, hostPath: .hostPath.path}
      ]
    }
'
```

**Lý do dùng `if . == null`:** trong jq, biểu thức `false // "UNSET"` trả `"UNSET"` vì `//` coi false như giá trị thay thế. Đây là lỗi rất dễ dẫn tới **đánh giá nhầm `privileged:false` thành chưa cấu hình**. Với booleans security-critical phải giữ true/false/null chính xác.

### 19.2. Cách đọc và hạn chế

- Có thể có nhiều containers một Pod; **không** kiểm chỉ `containers[0]`.
- Pod-level và container-level securityContext có precedence; report raw cả hai, evaluator phải tính hiệu lực theo đúng field semantics.
- `UNSET` chưa tự là FAIL/PASS; kiểm Kubernetes defaults, RuntimeClass, policy và benchmark exact requirement.
- HostPath là exposure rủi ro; `readOnly: true` trên volume mount không làm host socket API an toàn nếu container có quyền tương ứng.
- Một số Linux fields không có semantics trên Windows; cần node OS and workload spec scope.
- Pod imageID/status thực để đánh giá provenance thuộc **bài bảo mật image**, không thể suy chỉ từ PodSpec.
- Ghi snapshot time/cluster identity và không phổ biến host paths hoặc nội bộ volumes ngoài IR/audit scope.

### 19.3. Kết quả kiểm

| Tình trạng | Ví dụ | Status học viên |
|---|---|---|
| Container có `privileged:true` | Unapproved app | Candidate FAIL/critical review |
| Container có `allowPrivilegeEscalation:false` | Regular app | Observed explicit false, đối chiếu policy |
| Container có `seccompProfile.type=RuntimeDefault` | Linux | Observed, cần runtime support/benchmark context |
| RunAsNonRoot ở Pod true, container unset | Inherits Pod setting where applicable | Không tự đánh unset=FAIL |
| Pod có hostPID true | Host sharing | Needs exception/owner if workload system agent |
| Windows container, seccomp unset | Different OS semantics | N/A for Linux-only check with OS evidence |

**PASS:** snapshot bảo toàn giá trị booleans và nêu được candidate findings không bịa recommendation IDs.

## 20. Thực hành D — Static review hai Pod mẫu bằng JSON offline

**Mục tiêu:** luyện suy luận từ cấu hình bất thường mà không deploy Pod đặc quyền. Dữ liệu dưới đây chỉ ở **máy học viên**, không gửi vào Kubernetes.

### 20.1. File `pods-offline.json`

```json
[
  {
    "metadata": {"namespace": "lab", "name": "web-safe", "uid": "LAB-UID-1"},
    "spec": {
      "securityContext": {
        "runAsNonRoot": true,
        "seccompProfile": {"type": "RuntimeDefault"}
      },
      "containers": [
        {
          "name": "web",
          "image": "registry.example.invalid/web@sha256:SYMBOLIC",
          "securityContext": {
            "allowPrivilegeEscalation": false,
            "privileged": false,
            "readOnlyRootFilesystem": true,
            "capabilities": {"drop": ["ALL"]}
          }
        }
      ]
    }
  },
  {
    "metadata": {"namespace": "lab", "name": "host-agent-unsafe", "uid": "LAB-UID-2"},
    "spec": {
      "hostPID": true,
      "hostNetwork": true,
      "volumes": [{"name": "host-root", "hostPath": {"path": "/"}}],
      "containers": [
        {
          "name": "agent",
          "image": "registry.example.invalid/agent:untrusted",
          "securityContext": {"privileged": true, "allowPrivilegeEscalation": true},
          "volumeMounts": [{"name": "host-root", "mountPath": "/host"}]
        }
      ]
    }
  }
]
```

`SYMBOLIC` không phải digest OCI hợp lệ. Hai objects là **input minh họa**, không phải manifest để apply.

### 20.2. Kiểm một tập dấu hiệu rủi ro

```bash
jq -r '
  .[]
  | . as $p
  | [
      ($p.spec.hostPID == true),
      ($p.spec.hostNetwork == true),
      ([$p.spec.volumes[]? | select(.hostPath != null)] | length > 0),
      ([($p.spec.containers // [])[] |
        select(.securityContext.privileged == true)] | length > 0)
    ] as $risk
  | [
      $p.metadata.name,
      (if any($risk[]; .) then "REVIEW_RISK" else "NO_SELECTED_RISKS" end)
    ] | @tsv
' pods-offline.json
```

**Kỳ vọng:** `web-safe → NO_SELECTED_RISKS` và `host-agent-unsafe → REVIEW_RISK`. Đây chỉ là **linter demo cho bốn dấu hiệu**; `NO_SELECTED_RISKS` **không chứng minh** PSS Restricted hoặc CIS compliance. Ví dụ web-safe cũng chưa có mọi fields, policies và runtime evidence cần kiểm.

### 20.3. Negative tests

- Thêm init container `privileged:true` nhưng giữ app safe → lệnh demo chỉ kiểm regular containers nên có thể **bỏ sót**; nâng checker hoặc ghi coverage gap. Production evaluator phải xét init/ephemeral.
- Đặt `hostPID:false` và `hostNetwork:false`, nhưng `hostIPC:true` → lệnh demo không kiểm hostIPC, không chứng minh policy PASS.
- Khai image bằng tag mutable nhưng ít quyền → vẫn cần image signing/scanning policy riêng.
- Windows node + Linux-only seccomp requirement → không đánh như Linux node.

**PASS:** người học giải thích vì sao một scanner/test đơn lẻ chỉ chứng minh **những rule nó thực sự kiểm**, không chứng minh “không có rủi ro còn lại”.

## 21. Thực hành E — Kiểm RBAC/ServiceAccount trong phạm vi quyền của mình

**Mục tiêu:** tạo bằng chứng về các quyền có thể quan sát mà không đọc nội dung Secrets hoặc impersonate một người khác.

### 21.1. Quyền thực của user hiện tại

```bash
ns="security-lab"

# Check quyền của chính identity đang dùng, không impersonate.
kubectl auth can-i get pods -n "$ns"
kubectl auth can-i get secrets -n "$ns"
kubectl auth can-i create pods --subresource=exec -n "$ns"

# Hữu ích để review, nhưng output có thể thiếu/khác khi authorizer không liệt kê hết.
kubectl auth can-i --list -n "$ns"
```

Các lệnh trên là kiểm tra quyền/authorization, **không lấy Secret data hoặc exec vào Pod**. Nếu bản `kubectl` cũ không hỗ trợ `--subresource`, xem `kubectl auth can-i --help` và áp cú pháp phù hợp; không tự thử API thực để chứng minh quyền.

### 21.2. Đọc ServiceAccounts metadata

```bash
kubectl -n "$ns" get serviceaccounts -o json |
jq -r '
  .items[]
  | [
      .metadata.name,
      .metadata.uid,
      (
        .automountServiceAccountToken
        | if . == null then "UNSET" else tostring end
      )
    ] | @tsv
'
```

`UNSET` nghĩa SA không explicit option; Pod-level setting có thể override, và effective token mount còn phụ thuộc Kubernetes/service config. Không kết luận API token đã bị lộ chỉ vì automount unset.

### 21.3. Đọc bindings nếu RBAC cho phép

```bash
# Lệnh chỉ đọc. Nếu không được list, ghi UNKNOWN, không xin quyền cao hơn.
kubectl -n "$ns" get rolebindings -o json |
jq -r '
  .items[]
  | . as $b
  | ($b.subjects // [])[]
  | [
      $b.metadata.name,
      $b.roleRef.kind,
      $b.roleRef.name,
      .kind,
      (.namespace // "-"),
      .name
    ] | @tsv
'
```

**Hạn chế:** `RoleBinding` có thể tham chiếu `ClusterRole`, và một ServiceAccount còn có `ClusterRoleBinding` cấp quyền. Chỉ đọc RoleBindings trong namespace chưa đủ để tuyên bố effective least privilege. Với privileged accounts hoặc impersonation risk, cần review bởi owner có quyền theo approved audit procedure.

### 21.4. Bảng đánh giá

| Dữ kiện | Kết luận hợp lệ |
|---|---|
| User hiện tại can-i get secrets = yes | Quyền đó được authorizer cấp cho identity hiện tại, cần review nếu ngoài nhiệm vụ |
| Can-i = no | Không có quyền trong context hiện tại, nhưng chưa kiểm mọi user |
| ServiceAccount automount=false | SA-level explicit token mount restriction; cần xem Pod override |
| RoleBinding chỉ gắn read-only Role | Candidate least privilege; phải kiểm ClusterRoleBindings/effective permissions |
| RBAC list bị Forbidden | UNKNOWN/permission gap, không tự đánh compliance PASS hoặc FAIL |

**PASS:** không dùng `--as` impersonation, không export secrets và không suy cluster-wide state từ một user’s permissions.

## 22. Thực hành F — NetworkPolicy selector/effectiveness chỉ đọc

**Mục tiêu:** biết policy có bao phủ Pods hay không và phân biệt **YAML tồn tại** với **CNI thực thi được**.

### 22.1. Liệt kê policies và selectors

```bash
ns="security-lab"

kubectl -n "$ns" get networkpolicies -o json |
jq -r '
  .items[]
  | [
      .metadata.name,
      .metadata.uid,
      (.spec.podSelector | tojson),
      ((.spec.policyTypes // []) | join(",")),
      ((.spec.ingress // []) | length | tostring),
      ((.spec.egress // []) | length | tostring)
    ] | @tsv
'
```

Nếu `kubectl get networkpolicies` không có policy: **không tự kết luận** mọi traffic bị cho phép; có thể CNI/cloud firewall/service mesh controls khác, nhưng kiểm Kubernetes NetworkPolicy coverage vẫn là một gap cần xem.

### 22.2. Dựa vào labels để xét phạm vi

```bash
kubectl -n "$ns" get pods \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,LABELS:.metadata.labels'
```

Cần so selector của policy với labels thực của Pod, chú ý `matchExpressions` và namespaceSelector trong peer rules. Một simple policy label có thể chọn 0 Pods. Tool có thể liệt kê policies nhưng **không kiểm CNI enforcement**; staging traffic tests nên được thiết kế/phê duyệt bởi Network/Platform team.

### 22.3. Phản ví dụ

```yaml
# CHỈ REVIEW, không apply.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-app
  namespace: security-lab
spec:
  podSelector:
    matchLabels:
      app: checkout
  policyTypes:
    - Ingress
  ingress: []
```

Policy trên cô lập **Ingress** của các Pods match `app=checkout` khi CNI hỗ trợ NetworkPolicy; nó **không** tự chặn Egress. Cần xem các policies khác cộng dồn (Kubernetes NetworkPolicy additive semantics). Cấu hình traffic thực cần test, không suy từ một document.

**PASS:** có selector, policyTypes, môi trường CNI và evidence/UNKNOWN cho enforcement.

## 23. Thực hành G — Mapping control-plane/etcd/host với trách nhiệm managed provider

**Mục tiêu:** luyện phân loại **NOT_APPLICABLE / INHERITED / UNKNOWN / CUSTOMER_CONFIG** cho những kiểm soát không thể kiểm bằng Kubernetes API thông thường.

### 23.1. Tập tình huống giả lập

| Asset | Bối cảnh | Quyết định minh họa |
|---|---|---|
| Self-managed kubeadm control plane | Platform quản host/manifests | Host/config audit **có thể áp**, cần quyền/hướng dẫn phù hợp |
| EKS managed API server host filesystem | AWS quản control-plane host | **INHERITED/provider evidence needed**, không tự gán FAIL |
| EKS public API endpoint access | Customer config exposed options | **CUSTOMER_CONFIG**: cần kiểm endpoint access/network settings |
| GKE Autopilot node Kubelet flags | Node management do provider hạn chế | Xác định provider responsibility/evidence; **UNKNOWN** nếu chưa có |
| Docker daemon test trên containerd-only node | Không có Docker Engine daemon | **NOT_APPLICABLE** có evidence runtime inventory |
| Kubernetes RBAC trong managed cluster | Customer quản Roles/Bindings | **CUSTOMER_CONFIG**, không phải inherited hoàn toàn |
| Secrets KMS encryption requirement | Managed service có feature và policy | Kiểm **actual configured state** + provider docs, không tự PASS |
| Windows node với Linux seccomp | Không có Linux seccomp semantics | **NOT_APPLICABLE** cho Linux-only check, cần Windows hardening tương ứng |

### 23.2. Mẫu bảng applicability

```text
Benchmark and release: ...
Exact recommendation ID: ...
Asset/cluster/node pool: ...
Managed service mode: ...
Who can configure? Provider / Customer / Shared / Unknown
Is the control applicable? YES / NO / PARTIAL / UNKNOWN
Required evidence source: ...
Observed evidence: ...
State: PASS / FAIL / INHERITED / NOT_APPLICABLE / UNKNOWN
Reason and supporting link/version: ...
Owner and follow-up by date: ...
```

**PASS:** không tạo privileged DaemonSet/hostPath Pod chỉ vì muốn thu provider control-plane flags và không đánh INHERITED thành PASS nếu không có supporting evidence.

## 24. Thực hành H — Docker Engine security review không thay daemon config

**Mục tiêu:** phân biệt Docker runtime metadata, cấu hình daemon và quyền socket. Không triển khai một daemon TCP endpoint hoặc thay `daemon.json` để “test”.

### 24.1. Trên Docker lab được phép

```bash
# Lệnh đọc thông tin. Docker socket access vẫn là quyền mạnh.
docker context show
docker version
docker info --format '{{json .SecurityOptions}}'
docker info --format '{{.ServerVersion}}'

# Không đăng nhập registry, không docker run, không docker exec.
```

Nếu không có Docker Engine, không cài mới Docker/khởi động daemon chỉ để chạy CIS Docker Benchmark. Nếu node Kubernetes dùng containerd/CRI-O, đổi benchmark scope.

### 24.2. Ví dụ cấu hình Docker daemon mang tính minh họa

```json
{
  "hosts": ["fd://"],
  "log-driver": "local",
  "live-restore": true
}
```

Đây là **ví dụ JSON độc lập**, không phải “daemon.json CIS-compliant” và không áp dụng cho mọi host. `fd://` phụ thuộc systemd socket activation hoặc cơ chế startup phù hợp; cấu hình `log-driver`/`live-restore` có thể không được hỗ trợ/tương thích mọi deployment. Không chép vào `/etc/docker/daemon.json` hoặc reload Docker production.

### 24.3. Các tình huống đánh giá

| Case | Điều biết được | Việc phải kiểm thêm |
|---|---|---|
| Docker daemon không expose TCP trong static config | Có bằng chứng declared config | Effective systemd launch args, socket activation, firewall/network |
| Docker `SecurityOptions` có seccomp | Runtime có báo security option | Mọi containers có bị chạy `--security-opt seccomp=unconfined` không |
| Rootless Docker | Giảm một số host privilege assumptions | Compatibility, user namespaces, daemon socket/access, network and app constraints |
| Container uses `--privileged` | Rủi ro host isolation nghiêm trọng | Inventory container args, user exception, business need |
| Docker socket mount vào container | Container có access đến daemon API trong phạm vi token/permissions | Không coi readOnly mount là API read-only |
| Daemon host logs enabled | Có source logs | Retention, tamper resistance, ingestion, drops |
| Docker absent / containerd-only | Không thuộc Docker daemon scope | Kubernetes/OS/containerd benchmark mapping |

### 24.4. Bài học về quyền đọc

Một user được truy Docker daemon có thể thực hiện nhiều API thay đổi với tác động host. **Lệnh đọc không đồng nghĩa quyền được cấp là chỉ đọc.** Nếu học viên không có Docker lab được cấp phép, ghi các câu hỏi bằng dữ liệu offline và state UNKNOWN thay vì mở daemon socket.

**PASS:** nêu đúng source cần kiểm cho mỗi mục, không chấm PASS chỉ bằng một field trong `docker info`.

## 25. Thực hành I — Phân tích báo cáo công cụ audit giả lập

**Mục tiêu:** đọc trạng thái một tập kiểm thử CIS mà **không chạy kube-bench ở node thật**. Dữ liệu dưới đây là schema **tự tạo cho lab**, KHÔNG phải output JSON thực của kube-bench hay CIS-CAT.

### 25.1. File `audit-lab.json`

```json
{
  "benchmark": "approved-kubernetes-or-provider-benchmark",
  "version": "organization-approved-release",
  "profile": "approved-profile",
  "asset": "lab-cluster",
  "checks": [
    {"id": "LAB-001", "control": "workload privilege restriction", "state": "PASS"},
    {"id": "LAB-002", "control": "rbac least privilege", "state": "FAIL"},
    {"id": "LAB-003", "control": "network isolation", "state": "MANUAL_REVIEW"},
    {"id": "LAB-004", "control": "managed control-plane config", "state": "INHERITED"},
    {"id": "LAB-005", "control": "docker daemon on containerd node", "state": "NOT_APPLICABLE"},
    {"id": "LAB-006", "control": "etcd encryption proof", "state": "UNKNOWN"},
    {"id": "LAB-007", "control": "audit log retention", "state": "FAIL"},
    {"id": "LAB-008", "control": "service token management", "state": "PASS"}
  ]
}
```

Các ID `LAB-...` là giả lập để **tránh gán sai số recommendation CIS**.

### 25.2. Đếm trạng thái mà không giấu unknown

```bash
jq '
  .checks
  | group_by(.state)
  | map({state: .[0].state, count: length})
' audit-lab.json
```

**Kỳ vọng:** PASS 2, FAIL 2, MANUAL_REVIEW 1, INHERITED 1, NOT_APPLICABLE 1, UNKNOWN 1. **Tổng = 8**. Không được tính `PASS/(PASS+FAIL)=2/4=50%` như “50% toàn cluster đã đạt” nếu bỏ qua manual/inherited/unknown và benchmark profile chưa xác minh.

### 25.3. Trích findings cần follow-up

```bash
jq -r '
  .checks[]
  | select(
      .state == "FAIL"
      or .state == "UNKNOWN"
      or .state == "MANUAL_REVIEW"
    )
  | [.id, .state, .control] | @tsv
' audit-lab.json
```

Kỳ vọng LAB-002, LAB-003, LAB-006, LAB-007. Với LAB-004 INHERITED còn cần provider evidence; không được ẩn khỏi báo cáo chỉ vì nó không phải FAIL.

### 25.4. Tính đầy đủ hồ sơ

- Có chính xác benchmark release/profile/asset scope chưa? Bản lab ghi placeholder → **CHƯA ĐỦ** để audit production.
- Có raw evidence method/tool version/time không? **CHƯA**; phải bổ sung.
- Có mapping real recommendation IDs chưa? **CHƯA**; đừng báo CIS certification.
- Có validation chính xác Kubernetes/provider mode không? **CHƯA**; cần platform inventory.
- Có reviewer và owner cho manual/inherited/unknown chưa? **CHƯA**; bổ sung trong ticket.

**PASS:** kết quả offline chỉ là **bài tập phân loại report**, không bị nâng thành kết luận về cluster thật.

## 26. Thực hành J — Offline map recommendation tới asset và owner

**Mục tiêu:** tránh hai lỗi phổ biến: áp Docker daemon item lên containerd host và coi provider-managed control-plane item là customer FAIL.

### 26.1. Tập dữ liệu lab

```json
[
  {
    "id": "LAB-DOCKER-1",
    "objective": "Docker daemon remote API protection",
    "asset": "node-a",
    "runtime": "containerd",
    "controlPlane": false,
    "providerManaged": false
  },
  {
    "id": "LAB-K8S-1",
    "objective": "API server backend protection",
    "asset": "managed-api-server",
    "runtime": "not-a-worker",
    "controlPlane": true,
    "providerManaged": true
  },
  {
    "id": "LAB-K8S-2",
    "objective": "Kubernetes namespace RBAC",
    "asset": "namespace-payments",
    "runtime": "containerd",
    "controlPlane": false,
    "providerManaged": false
  }
]
```

Lưu thành `applicability-lab.json` trên máy lab cá nhân.

### 26.2. Phép phân loại chỉ mang tính giáo dục

```bash
jq -r '
  .[]
  | [
      .id,
      .asset,
      (
        if (.id | startswith("LAB-DOCKER")) and .runtime != "docker"
        then "NOT_APPLICABLE_CANDIDATE"
        elif .controlPlane and .providerManaged
        then "INHERITED_NEEDS_PROVIDER_EVIDENCE"
        else "CUSTOMER_EVALUATION_NEEDED"
        end
      )
    ] | @tsv
' applicability-lab.json
```

**Kỳ vọng:** LAB-DOCKER-1 → NOT_APPLICABLE_CANDIDATE; LAB-K8S-1 → INHERITED_NEEDS_PROVIDER_EVIDENCE; LAB-K8S-2 → CUSTOMER_EVALUATION_NEEDED.

**Quan trọng:** IDs/rules ở đây **do bài lab tự đặt**. CIS recommendation thực có scope cụ thể và tình huống shared responsibility tinh tế hơn. Một label “managed” **không làm mọi control plane hoặc RBAC tự đạt**. Production kết luận cần official benchmark text, distribution/vendor responsibilities, cloud settings, evidence và reviewer.

### 26.3. Negative tests

- Đổi runtime node-a thành `docker`: item Docker có thể áp dụng, nhưng **chưa PASS**; cần kiểm daemon thật.
- Đổi providerManaged=false cho API server: yêu cầu thu self-managed control plane evidence.
- Namespace RBAC đặt providerManaged=true: **vẫn phải review customer effective RBAC**; không dùng classifier đơn giản đó cho production.
- Nếu asset là Windows node, Linux seccomp requirement phải có OS-aware applicability, không dùng “Kubernetes cluster” làm bằng chứng áp mọi thứ.
- Nếu không xác định được product/runtime: `UNKNOWN`, không phải `NOT_APPLICABLE`.

## 27. Thực hành K — Manual evidence cho audit, encryption và provider-managed control

**Mục tiêu:** biết cách ghi **MANUAL_REVIEW**, **INHERITED** hoặc **UNKNOWN** đúng, không cần đọc Secrets hoặc SSH node.

### 27.1. Bảng thu chứng cứ

| Objective | Nguồn đề xuất | Bằng chứng tối thiểu | Lý do chưa đủ |
|---|---|---|---|
| Kubernetes API Audit | Cloud provider audit config hoặc self-managed policy/sink | Status enabled, policy/scope, retention, sample event metadata | `kubectl get events` không phải Audit |
| Secrets encryption-at-rest | Cloud KMS feature/config hoặc self-managed EncryptionConfiguration | Feature/algorithm/key policy, resource scope, provider assurance | Secret YAML chỉ có base64 |
| Kubelet auth/transport | Node config/image and Platform/Provider report | Node pool/version/config and secure effective behavior | Pod securityContext không chứng minh kubelet |
| etcd TLS | Self-managed etcd/API config hoặc provider assurance | Endpoint/cert config, provider-owned feature evidence | Không có host access là không có evidence |
| Docker socket permissions | Host/systemd permissions theo authorized asset report | Owner/group/access and daemon exposure | `kubectl get pods` không kiểm host file perms |
| Audit retention | SIEM/log bucket retention/IAM settings | Days, access, tamper protections and delivery health | Có agent DaemonSet chưa đủ |
| API endpoint restriction | Cloud API exposed setting, firewall/IP allowlist | Endpoint mode/authorized networks and effective rules | Cluster running không chứng minh endpoint private |

### 27.2. Mẫu evidence request để gửi Platform/Cloud

```text
Benchmark product/release/profile: ...
Exact recommendation ID from approved document: ...
Asset/cluster/node pool: ...
Control ownership: Provider / Platform / Cloud team / App team
Required evidence: config snapshot / API response / attestation
Requested time window UTC: ...
Evidence classification: internal-restricted
Requested provider assurance source: ...
Allowed data fields: config metadata only, no secrets/tokens
Evidence received/time: ...
Reviewer decision: PASS / FAIL / INHERITED / UNKNOWN
Confidence and residual risk: ...
Remediation / next review owner: ...
```

**Không yêu cầu** người quản trị gửi private key, raw kubeconfig, etcd snapshot/Secret payload vào ticket. Mẫu này đủ để xin **kết quả/metadata cấu hình** qua kênh an toàn.

### 27.3. Điều kiện kết thúc bài

Khi provider chưa xác nhận, trạng thái có thể là **INHERITED_WITH_GAP** trong mô hình báo cáo nội bộ, hoặc INHERITED kèm confidence thấp và pending evidence. Không khẳng định PASS nếu chỉ có marketing documentation chung chung.

## 28. Thực hành L — Kiểm drift và retest trước/sau remediation bằng JSON offline

**Mục tiêu:** chứng minh một change cần **kết quả retest cùng asset/benchmark**, đồng thời phải ghi effects và evidence.

### 28.1. File `before.json` và `after.json`

```json
{
  "snapshot": "before",
  "benchmarkVersion": "approved-profile-v1",
  "assetUid": "pod-uid-lab",
  "checks": {
    "noPrivilegeEscalation": false,
    "nonRoot": false,
    "seccompRuntimeDefault": false,
    "noHostPID": true
  }
}
```

```json
{
  "snapshot": "after",
  "benchmarkVersion": "approved-profile-v1",
  "assetUid": "pod-uid-lab",
  "checks": {
    "noPrivilegeEscalation": true,
    "nonRoot": true,
    "seccompRuntimeDefault": true,
    "noHostPID": true
  }
}
```

**Đây là checks giả lập** không mang recommendation IDs CIS và **không chứng minh** effective kubelet runtime behavior. Hai JSON minh họa cách xem thay đổi state.

### 28.2. Tạo bảng diff bằng jq

```bash
jq -n \
  --slurpfile before before.json \
  --slurpfile after after.json '
  ($before[0]) as $b
  | ($after[0]) as $a
  | ($b.checks | keys[]) as $k
  | {
      control: $k,
      before: $b.checks[$k],
      after: $a.checks[$k],
      changed: ($b.checks[$k] != $a.checks[$k]),
      sameAsset: ($b.assetUid == $a.assetUid),
      sameBaseline: ($b.benchmarkVersion == $a.benchmarkVersion)
    }
'
```

Kỳ vọng ba controls chuyển false → true, `noHostPID` giữ true; sameAsset/sameBaseline đều true.

### 28.3. Rủi ro giả định có cùng assetUID

Trong Kubernetes, thay đổi Pod template của Deployment **thường tạo Pod mới với Pod UID mới**. Do đó assessment trước/sau **không** buộc phải cùng Pod UID. So sánh đúng ở hai tầng:

- **Controller/workload identity:** service/controller UID/release ID/scope qua thời gian.
- **Container instance:** Pod UID/containerID mới, observation window và image digest thực.

Trường `sameAsset` trong bài offline chỉ để dạy so **cùng snapshot target**. Production retest cần xác định **đúng lineage của workload thay thế**, không gán vào Pod cũ đã xóa.

### 28.4. Một remediation chỉ thành công khi

- Đúng finding/control và baseline version được kiểm lại.
- Bản sửa được deploy theo GitOps/IaC/change ID.
- Expected effective config được quan sát trên workloads mới.
- App vẫn healthy; probes, network, storage, permissions và startup tests PASS.
- Không mở thêm IAM, disable audit hoặc thay policy lỏng hơn để vượt lỗi.
- Đã rà Pod/Job/controller/revision cũ và exceptions còn áp.
- Evidence/timestamps/phân quyền được ghi và risk owner xác nhận.

**PASS:** người học giải thích được **static diff không phải runtime attestation**, đồng thời biết cách mở retest ticket cho Pod mới.

## 29. Diễn tập sự cố A — Chạy sai CIS profile trên cluster managed

### 29.1. Bối cảnh giả định

Một cluster managed có control plane do cloud provider vận hành, các EC2/VM worker nodes dùng containerd. Đội đánh giá lấy bộ check kubeadm/upstream self-managed và thực thi trên một worker, sau đó thấy:

- Kiểm `kube-apiserver manifest file` không tìm thấy.
- Kiểm `etcd process flags` không thể đọc.
- Kiểm Docker daemon socket báo missing.
- Một số kiểm RBAC/Pod Security lại PASS theo API.
- Dashboard tự tính “67% FAIL” và yêu cầu Platform bật privileged DaemonSet để mount toàn bộ host root nhằm truy cấu hình.

### 29.2. Điểm sai về kỹ thuật

| Quan sát | Không được suy | Hướng xác minh |
|---|---|---|
| Không có control-plane file ở worker | API server không được cấu hình an toàn | Chọn managed product benchmark + provider control evidence |
| Không đọc được etcd process flags | Provider để etcd insecure | Xác định responsibility, attestation và exposed KMS/endpoint knobs |
| Docker socket không tồn tại | Docker Benchmark FAIL | Node dùng containerd, Docker daemon recommendation có thể N/A |
| RBAC tool PASS | Tất cả service identities least-privilege | Xem Role/ClusterRole bindings/actual subjects |
| PSA label có `warn=restricted` | Pods bị enforcement chặn | Kiểm `enforce` và effective admission |
| Tool không thấy SecurityContext của một operator Pod | Pod chắc safe | Scope missing/unknown, bổ sung inventory |

### 29.3. Runbook của đội

1. **Dừng sử dụng báo cáo làm kết luận compliance**, không xóa nguyên bản audit logs.
2. Xác định managed product/mode và node runtime, benchmark catalog/release/profile hiện dùng.
3. Tạo bản `re-scoped assessment`; map từng item sang customer/inherited/N/A/manual với reasons.
4. Với provider-owned controls, lấy tài liệu/attestation đủ cho objective hoặc báo UNKNOWN; không ép host-level access.
5. Với customer-owned controls (RBAC, admission/PSA, audit sinks, networking, IAM, PodSpecs), thu API/cloud evidence thực.
6. Không tạo privileged/hostPath Pod để workaround permission boundary nếu chưa qua security approval.
7. Giữ **raw initial report và correction trail** để biết vì sao dashboard trước đó sai.
8. Report mới có denominator/scoring method và tất cả manual/unknown/inherited counts.
9. Tạo backlog khách hàng có thể sửa và requests tới provider/team tương ứng.
10. Sau khi re-run đúng benchmark mapping, chỉ close từng recommendation khi evidence đủ.

**Kết quả đúng:** một kết luận “profile mismatch đã được sửa; item A N/A, item B INHERITED/needs attestation, item C CUSTOMER FAIL” có giá trị hơn một tỷ lệ PASS giả.

## 30. Diễn tập sự cố B — Pod đặc quyền và RBAC quá rộng trong namespace production

### 30.1. Bối cảnh

Một namespace production có một operator/agent cần quan sát node, khai báo:

```yaml
# ANTI-PATTERN CHỈ ĐỂ NHẬN DIỆN, KHÔNG DEPLOY.
apiVersion: v1
kind: Pod
metadata:
  name: privileged-agent-demo
  namespace: app-production
spec:
  serviceAccountName: app-agent
  hostPID: true
  containers:
    - name: agent
      image: registry.example.invalid/agent:example
      securityContext:
        privileged: true
      volumeMounts:
        - name: host-root
          mountPath: /host
  volumes:
    - name: host-root
      hostPath:
        path: /
```

Một RoleBinding khác có thể gán ClusterRole quyền rộng cho `app-agent`. Công cụ phát hiện host access, nhưng App team nói “đây là agent từ vendor, nên auto-exception”. Security thấy Pod nằm trên node có workloads khác.

### 30.2. Các câu hỏi cần tách

- Đây là official vendor component hay custom Pod giả mạo tên?
- Có evidence signature/SBOM/image provenance của agent không?
- Privileged, hostPID, hostPath có thật sự cần hoặc có chế độ không đặc quyền/sandboxed không?
- Agent cần quyền Kubernetes API nào? Có Role/ClusterRole phù hợp scope không?
- DaemonSet/nodes nào sẽ chạy agent, blast radius có sang tenant khác không?
- Có restricted ServiceAccount, admission exceptions và maintenance ownership không?
- Nếu policy chặn, có thể thay kiến trúc dùng node agent/platform-integrated telemetry thay vì bypass toàn bộ không?
- Có compliance finding cụ thể nào từ đúng CIS version/profile, có risk owner và expiry không?

### 30.3. Các quyết định không được tự động hóa mù quáng

**Không tự xóa Pod/DaemonSet** trước khi owner/incident commander đánh giá ảnh hưởng logging/network/storage; cũng không bật `privileged` cho mọi Pod để agent chạy. Nếu có suspicious runtime activity, có thể cần containment theo IR runbook, bảo tồn evidence và phối hợp node Platform.

Một hướng khắc phục có kiểm soát:

1. Thu PodSpec, Role/ClusterRoleBinding, ServiceAccount, node placement, registry image digest và owner.
2. So threat model/khả năng vendor agent; phân tích quyền host/API thực sự cần.
3. Tìm configuration tối thiểu đáp ứng chức năng; tách namespace/node pool/system workload.
4. Đưa policy/as-code test vào CI và admission, không sửa trực tiếp để qua scanner.
5. Lập ngoại lệ chính xác cho workload/subject nếu bắt buộc và có phê duyệt; giới hạn thời gian.
6. Canary sau khi hạ quyền, kiểm sensor còn hoạt động và event drops không tăng.
7. Readback Pod mới, SA bindings, host mounts; close finding bằng config + compatibility evidence.
8. Kiểm operator có reconcile lại Pod đặc quyền ngoài GitOps không; xử lý root cause ở source.

### 30.4. Lỗi dễ gặp

Một Pod không privileged nhưng có mount Docker/containerd socket vẫn có thể tạo rủi ro host rất lớn. Ngược lại, chỉ kiểm flag `privileged` mà không kiểm `hostPath`/capabilities/RBAC là sai. Benchmark mapping cần **tập kiểm soát nhiều lớp**, không chỉ một boolean.

## 31. Diễn tập sự cố C — NetworkPolicy tồn tại nhưng ingress vẫn mở, audit thiếu dữ liệu

### 31.1. Bối cảnh giả

- Kubernetes API có `NetworkPolicy name=default-deny`.
- CNI trong môi trường lab chưa thực thi NetworkPolicy (hoặc chỉ một số policy semantics).
- Một service có LoadBalancer public và cấu hình cloud firewall không giới hạn đúng yêu cầu.
- Dashboard CIS ghi NetworkPolicy “PASS” vì policy object tồn tại.
- K8s control-plane Audit log sink ngừng gửi dữ liệu sau cloud configuration change; dashboard vẫn “PASS” vì namespace còn Events.

### 31.2. Phân tích sai lệch

| Mục | Declared state | Effective evidence cần |
|---|---|---|
| NetworkPolicy object | API trả YAML có policyTypes Ingress/Egress | CNI support/config, selector match và authorized staging traffic tests |
| Public endpoint | Service/Ingress resource và cloud LB settings | Internet exposure, cloud firewall/security group routing, service mesh |
| DNS/eDNS | Policy có Egress deny | DNS resolver behavior, NodeLocal DNS, allow rules |
| Kubernetes Events | Có reasons Pulled/BackOff | Không thay API Audit logs |
| API Audit | Config status enabled | Sink delivery/retention/sample event timestamps |
| Control-plane ownership | Managed provider | Customer audit log knobs + provider assurance |
| Incident visibility | Falco/Tetragon agent có Pod | Runtime sensor coverage/drops; event correlation proof |

Không nên mở public port để “kiểm test reachability” khi chưa có authorization; dùng **staging traffic tests có phê duyệt** và cloud config/effective firewall evidence. Không bật RequestResponse audit cho mọi secrets để ép compliance PASS.

### 31.3. Hướng khắc phục

1. Khẳng định network policy requirement của benchmark version cụ thể, CNI và scope.
2. Kiểm hiệu lực policy trong staging bằng controlled endpoints, logging, không phá traffic production.
3. Cấu hình cloud firewall/ingress với Infrastructure-as-Code đã duyệt; review shared responsibility.
4. Khôi phục audit sink/retention, xác minh có events mới ở kênh API Audit.
5. Lưu khoảng thiếu log và đánh dấu **FORENSIC_VISIBILITY_GAP**, không backfill bằng Kubernetes Events giả.
6. Rà lại dashboard detector: một API object tồn tại không chứng minh enforcement.
7. Retest theo đúng policy và asset, có evidence/source/timestamp, cập nhật risk owner.

**Bài học:** config presence là **một dữ kiện**, còn effective enforcement và log delivery là **đối tượng kiểm chứng riêng**.

## 32. Quản trị và RACI: ai chấm, ai sửa và ai được miễn trừ?

### 32.1. Ma trận trách nhiệm đề xuất

| Hoạt động | Responsible | Accountable | Consulted |
|---|---|---|---|
| Chọn CIS Benchmark release/profile | Security/GRC + Platform | Security owner | Cloud/App |
| Inventory Kubernetes/Docker/runtime | Platform/Cloud | Platform owner | App |
| Bằng chứng managed control plane | Cloud Platform/Provider liaison | Cloud Security | Provider/GRC |
| Node OS/Kubelet/runtime hardening | Node Platform | Platform owner | SRE/Security |
| API RBAC/admission/PSA | Kubernetes Platform/Security | Security owner | App |
| Workload securityContext và templates | App/Release | Service owner | Platform |
| NetworkPolicy/CNI/cloud ingress | Network/Cloud Platform | Network owner | App/Security |
| Audit/Log pipeline/retention | SOC/Platform | Security operations owner | Privacy/Cloud |
| Secrets/KMS/RBAC | IAM/Cloud Security | Data/Security owner | App |
| Container images/signatures/SBOM | App/CI/Registry | Release owner | Security |
| Benchmark tool configuration/mapping | Security Validation/Platform | Security/GRC | Tool vendor |
| Manual/inherited evidence review | Control owner/GRC | Security/GRC | Provider |
| Remediation and retest | Asset owner + independent reviewer | Service/Platform owner | SRE/Security |
| Risk acceptance/exception | Risk owner/GRC | Authorized risk approver | Security/App |
| Incident-level containment | IR/SRE/SOC | Incident commander | All affected owners |

**Kubernetes ownerReferences không có nghĩa business owner.** Map controller UID/service ID sang service catalog, on-call, data owner và environment. Nếu `team` label do Pod tự khai và không được bảo vệ, cần nguồn quản trị đáng tin.

### 32.2. Một exemption hợp lệ phải có phạm vi

```yaml
# Mẫu hồ sơ nội bộ; KHÔNG phải Kubernetes policy resource.
cisControlException:
  exceptionId: CIS-EXC-LAB-001
  benchmarkProduct: "approved-k8s-distribution"
  benchmarkRelease: "exact-document-release"
  profile: "approved-profile"
  recommendationId: "from-approved-benchmark"
  assetScope:
    cluster: "lab-cluster"
    namespace: "security-system"
    controllerUid: "approved-controller-uid"
  finding: "privileged workload needed for supported node operation"
  evidenceRef: "restricted-evidence-reference"
  compensatingControls:
    - "Dedicated node placement"
    - "Tightly scoped ServiceAccount and node access"
    - "Signed agent image and runtime monitoring"
  riskOwner: "platform-security-owner"
  approver: "authorized-risk-approver"
  expiresAt: "2027-01-31"
  reopenIf:
    - "Agent version or image digest changes"
    - "New policy/profile/version available"
    - "Node placement or privileges change"
  exceptionStatus: "APPROVAL_REQUIRED"
```

**Đây là ví dụ giả**, `APPROVAL_REQUIRED` nhấn mạnh chưa có phê duyệt. Không dùng một exemption toàn cluster cho privileged DaemonSet ở mọi namespace/node pool. Exception **không làm FAIL thành PASS**; nó ghi cách xử lý rủi ro có thời hạn.

### 32.3. Khi nào phải đánh giá lại exception?

- CIS document/profile hoặc Kubernetes runtime release thay đổi.
- Vendor phát một cấu hình ít quyền hơn.
- Service/app/Pod image digest hoặc CI provenance thay đổi.
- RBAC/hostPath/device/capabilities/RuntimeClass thay đổi.
- Cluster chuyển sang môi trường đa tenant hoặc public exposure mới.
- Compensating control bị hỏng/không còn được enforce.
- Kết quả incident/reliability cho thấy rủi ro cao hơn.
- Đến expiry hoặc có audit finding mới.

Ngoại lệ hết hạn cần được reopen và xử lý, không “vĩnh viễn bỏ qua” chỉ vì owner không trả lời.

## 33. CI/CD và policy-as-code cho kiểm chứng cấu hình liên tục

### 33.1. Vị trí đặt kiểm soát

```mermaid
flowchart LR
  S["Git source: Helm/Kustomize/Manifests"] --> R["Render templates"]
  R --> L["Static policy lint + test cases"]
  L --> G["CI gate + exception approval"]
  G --> A["Admission policy and PSA"]
  A --> D["Kubernetes/managed deployment"]
  D --> O["Read-only runtime/config inventory"]
  O --> C["CIS mapping and evidence correlation"]
  C --> F{"Mismatch or drift?"}
  F -- "Yes" --> T["Ticket + owner + deadline"]
  F -- "No" --> P["Verified state for covered controls"]
  T --> S
```

### 33.2. Không tự động hóa sai baseline

- CI biết **workload config intent**, nhưng không biết đầy đủ kubelet/API server/etcd/backend provider config.
- Admission kiểm các API requests thuộc scope; nó không tự phát hiện cluster control-plane drift hoặc mọi existing Pods.
- `kube-linter`/`kube-score` hoặc policy checks không được báo “CIS Kubernetes PASS” nếu không có mapping exact recommendations.
- Một policy deny privileged có thể là high-value control, nhưng không thay image signing, network enforcement hay Audit.
- Công cụ scan cluster định kỳ phải có RBAC tối thiểu, và host-level agent cần security review rõ.
- Test policies với positive/negative cases (Pod hợp lệ, privileged, hostPath, init/sidecar, Windows, sandbox) tránh false positives và blind spots.
- Run workload compatibility tests trước khi enforce stricter policy; staged audit/warn → controlled enforce tùy risk.
- Không tắt admission/webhooks để vượt CI, không thay policy scope ngẫu nhiên trên production.
- Dashboard phải chỉ rõ **CIS controls vs organization-specific controls** để không gộp nhầm số liệu.

### 33.3. Bảng xác minh theo các giai đoạn

| Giai đoạn | Bằng chứng | Chưa đủ để kết luận |
|---|---|---|
| Git PR | Source/owner/review và manifest diff | Runtime đã thay |
| CI render | PodSpec template theo version Helm/Kustomize | Controller đã deploy thành công |
| Offline policy tests | Positive/negative scenarios | Effective Kubernetes admission rules hiện tại |
| Admission | Request accepted/denied by policy | Existing resources đã an toàn |
| Post-deploy | Pod UID, securityContext, ServiceAccount/RBAC, NetworkPolicy | Host control plane/kubelet/CRI hardening |
| Runtime | ContainerID/imageID, CNI enforcement/agent telemetry | CIS score nếu thiếu benchmark mapping |
| Managed cloud | Provider config/attestation, cloud audit | Tự động PASS customer-owned RBAC |
| Retest | Same control/profile + new effective evidence | Không còn vulnerability hoặc incident risk khác |

### 33.4. Negative test matrix

| Scenario | Expected validation |
|---|---|
| Deployment app has `privileged: true` | Detect privilege risk; allow only if audited exception |
| Init container adds dangerous Linux capability | Detect **init** as well as regular |
| Ephemeral container added via debug | Review API audit and Pod inventory |
| `runAsNonRoot` at Pod level, container unset | Preserve inherited effective semantics |
| `allowPrivilegeEscalation:false` | Keep false value, no jq null-coalesce loss |
| Linux seccomp unset on Windows Pod | N/A Linux-only check with OS evidence |
| No Docker daemon on containerd node | Do not report Docker Engine FAIL |
| Provider-managed control-plane file unavailable | INHERITED/UNKNOWN with provider evidence request |
| NetworkPolicy exists but CNI does not enforce | Do not mark effective isolation PASS |
| Controller rolled out but old Pods exist | Post-deploy retest PARTIAL |
| Cluster upgrade changes PSS semantics | Revalidate policy version and exemptions |
| RBAC role name looks read-only but rules wildcard | Effective permission review finds gap |

**PASS:** mỗi regression test có expected result, actual observation, benchmark/policy reference và owner; không chỉ có “CI xanh”.

## 34. Checklist production: chọn, đánh giá, khắc phục, báo cáo

### 34.1. Benchmark và scope

- [ ] Xác nhận product/distribution, runtime/CRI, Kubernetes server version và node OS.
- [ ] CIS Benchmark release/profile chính xác được phê duyệt và truy cập hợp pháp.
- [ ] Control/recommendation IDs được lấy từ **đúng bản tài liệu**; không copy ID từ blog hoặc product khác.
- [ ] Đã tách Docker Engine, containerd/CRI-O, Kubernetes host/control-plane và cloud platform controls.
- [ ] Đã phân nhóm managed/self-managed, EKS/GKE/AKS/OpenShift/Autopilot/Fargate nếu có.
- [ ] Node pools Linux/Windows, architecture và RuntimeClass khác nhau được phân loại.
- [ ] Provider/customer/shared responsibility matrix có owner và evidence source.
- [ ] Có danh sách assets bị loại khỏi scope, lý do và approval; không bỏ im lặng.
- [ ] Manual/inherited/N/A/unknown không bị tính là PASS.
- [ ] Tool version/config/benchmark mapping hỗ trợ platform/version thật.
- [ ] Đã ghi assessment timestamp, benchmark version và chính sách scoring.

### 34.2. Kubernetes identity, API và node

- [ ] RBAC effective privileges được review, đặc biệt ClusterRoleBindings và wildcards.
- [ ] ServiceAccounts và automount token phù hợp chức năng, không lộ credentials trong image.
- [ ] API authentication/authorization và endpoint exposure được đánh giá theo ownership.
- [ ] Kubernetes API Audit config/sink/retention được kiểm thực, không nhầm Events.
- [ ] Secrets encryption-at-rest và KMS/provider configuration có evidence đủ.
- [ ] Kubelet auth/transport/port controls được kiểm bằng node/provider evidence khi áp dụng.
- [ ] etcd TLS/availability/access được phân chia trách nhiệm đúng.
- [ ] Host OS/CRI/kubelet patch & support windows có inventory.
- [ ] Không yêu cầu privileged hostPath Pods chỉ để xem managed control-plane files.
- [ ] Docker daemon controls chỉ áp cho actual Docker Engine assets.
- [ ] Docker socket/TCP exposure có quyền và network restrictions đã xác minh.

### 34.3. Pod/workload và network

- [ ] Đã kiểm tất cả regular/init/restartable sidecars/ephemeral containers.
- [ ] RunAsNonRoot, allowPrivilegeEscalation, privileged, capabilities, seccomp và defaults được đánh giá đúng.
- [ ] Container-level overrides và Pod-level inheritance được xử lý đúng, không để `UNSET` thành PASS tự động.
- [ ] Host namespaces, hostPath, hostPort, device/runtime socket mounts được review/exception.
- [ ] ReadOnlyRootFilesystem và storage write paths được cân nhắc theo policy riêng.
- [ ] PSA labels enforce/audit/warn và profile/version/exemptions được phân biệt.
- [ ] Admission policies bao phủ controller templates và existing resources khi cần.
- [ ] NetworkPolicy selectors/policyTypes và CNI implementation được verify.
- [ ] Cloud ingress/firewall/IAM/network egress được kiểm cùng NetworkPolicy.
- [ ] Workload images có digest, signature/provenance/SBOM và scanner status theo riêng release policy.
- [ ] Multiarch, Windows/Linux differences và node sandbox runtimes không bị đánh bằng Linux-only assumptions.

### 34.4. Bằng chứng, remediation và retest

- [ ] Raw evidence có source, asset UID, collection timestamp UTC và tool/config version.
- [ ] Expected vs observed bám recommendation exact ID/version/profile.
- [ ] Không lưu Secret values, private keys, kubeconfig tokens hoặc PII dư thừa trong report.
- [ ] PASS/FAIL/MANUAL/NOT_APPLICABLE/INHERITED/UNKNOWN/EXCEPTION được công bố riêng.
- [ ] Inherited/provider controls có evidence source hoặc pending evidence ticket.
- [ ] Findings được ưu tiên theo exploitability, privilege, IAM, data exposure và business risk.
- [ ] Remediation đi qua GitOps/IaC/change approval, có canary/rollback và tests.
- [ ] Sau change có retest cùng benchmark/control/asset lineage và bằng chứng runtime hiệu lực.
- [ ] Service health, ingress/egress/DNS/storage/logging sau hardening không bị phá.
- [ ] Existing old Pods/Jobs/revisions/operator reconciliation được xem xét.
- [ ] Exceptions có exact scope/reason/owner/approver/expiry/compensating controls.
- [ ] UNKNOWN/MANUAL và failed evidence collection có deadline và owner giải quyết.
- [ ] Dashboard không công bố tỷ lệ “PASS toàn cluster” khi profile không tương thích.
- [ ] Có re-assessment trigger cho cluster upgrade, cloud mode, new node pool và benchmark update.
- [ ] Critical controls không bị bỏ qua chỉ để đạt benchmark score đẹp.
- [ ] Các rủi ro ngoài benchmark (CVE/provenance/runtime detection/incident impact) vẫn được theo dõi riêng.

## 35. Các hiểu lầm phổ biến khi dùng CIS Benchmarks

Những ngộ nhận sau thường tạo compliance score sai hoặc làm tăng attack surface khi kiểm toán.

- **“Một CIS Kubernetes Benchmark áp cho mọi cluster.”** Sai: product/distribution/version/managed mode/profile quyết định applicability.
- **“kube-bench PASS là CIS certification.”** Sai: tool coverage không thay kiểm toán theo benchmark được duyệt.
- **“Không có kube-apiserver host file nghĩa control plane FAIL.”** Có thể do provider-managed; cần chọn benchmark và nguồn evidence đúng.
- **“Provider-managed tự động PASS.”** Sai: INHERITED vẫn cần assurance hoặc báo UNKNOWN.
- **“Containerd-only node cần cài Docker để chạy CIS Docker Benchmark.”** Sai: kiểm benchmark theo runtime thật.
- **“Read-only mount của Docker socket không thể thay host.”** Sai: client vẫn có thể gọi mutating daemon APIs.
- **“Benchmark cấu hình thay image CVE scan/SBOM/signature.”** Sai: các lớp giải quyết rủi ro khác nhau.
- **“Namespace warn/audit Restricted là enforcement.”** Sai: mode enforce mới chặn theo PSA scope và exemptions.
- **“PSA Restricted nghĩa CIS toàn cluster PASS.”** Sai: còn RBAC, audit, kubelet, etcd, OS, network và IAM.
- **“PSS Restricted luôn yêu cầu readOnlyRootFilesystem.”** Không được mặc định; cần kiểm PSS version và nguồn policy.
- **“runAsNonRoot unset chắc chắn chạy root.”** Chưa chắc: xét Pod-level inheritance, image USER/defaulting và effective state.
- **“privileged:false chứng minh non-root.”** Sai: hai thuộc tính khác nhau.
- **“App container an toàn nghĩa init/sidecar/debug cũng an toàn.”** Sai: chúng có securityContext và image riêng.
- **“Không khai capabilities.add nghĩa mọi capabilities đã bị drop.”** Sai: runtime có default set.
- **“RuntimeDefault seccomp giống nhau trên mọi node.”** Sai: kernel/runtime profiles có thể khác.
- **“Linux seccomp yêu cầu giống hệt trên Windows Pod.”** Sai: OS-specific security semantics.
- **“HostPath readOnly luôn an toàn.”** Sai: quyền host/socket vẫn cần review.
- **“ServiceAccount default luôn ít quyền.”** Sai: RBAC bindings có thể gán quyền rộng.
- **“Tên Role viewer đủ chứng minh read-only.”** Sai: kiểm rules/bindings/aggregation và effective permissions.
- **“kubectl auth can-i --list đánh giá mọi ServiceAccounts.”** Sai: phản ánh một identity/context và có caveats.
- **“NetworkPolicy tồn tại là CNI đã chặn traffic.”** Sai: selector/effective enforcement có thể khác.
- **“Apply default-deny lên production không ảnh hưởng service.”** Sai: có thể chặn DNS/API/metrics/storage.
- **“Kubernetes Events chính là API Audit.”** Sai: hai nguồn khác chức năng.
- **“Audit sink enabled bảo đảm không mất logs.”** Sai: cần kiểm delivery/retention/drops và quyền truy cập.
- **“Secret YAML base64 nghĩa encrypted at rest.”** Sai: base64 chỉ là encoding.
- **“Managed cloud thì customer không cần kiểm RBAC.”** Sai: customer thường quản Kubernetes API permissions/workloads.
- **“N/A và UNKNOWN giống nhau.”** Sai: N/A có chứng cứ không áp dụng; UNKNOWN là thiếu dữ liệu.
- **“Manual review có thể bỏ khỏi report.”** Sai: phải có reviewer/evidence và outcome.
- **“Exception là PASS.”** Sai: là risk acceptance có scope/expiry, không sửa cấu hình thật.
- **“100% automatic PASS nghĩa cluster an toàn tuyệt đối.”** Sai: manual/unknown/coverage gaps và rủi ro ngoài benchmark còn.
- **“Sửa Deployment template là đủ, không retest Pods.”** Sai: có old Pods/Jobs/operators/canary.
- **“Các benchmark profiles/versions có score so trực tiếp.”** Sai: denominator và rule semantics có thể khác.
- **“Privileged DaemonSet là cách duy nhất thu CIS evidence.”** Sai: cần xem provider, API/host alternatives và approval.

## 36. Câu hỏi tự kiểm tra và đáp án

1. **CIS Benchmark dùng để làm gì?** Đối chiếu cấu hình với khuyến nghị theo đúng sản phẩm/version/profile.
2. **Vì sao chọn benchmark trước khi scan?** Các loại cluster, managed service và runtime có control scope khác nhau.
3. **Benchmark có thay image CVE scanner không?** Không; CVE/SBOM/provenance là các kiểm soát bổ sung.
4. **kube-bench có cấp chứng nhận CIS không?** Không; nó thực hiện các automated checks được mapping.
5. **Docker Benchmark có áp cho node chỉ dùng containerd không?** Docker-daemon-specific controls có thể N/A khi Docker không tồn tại.
6. **Không xem được control-plane host là FAIL?** Chưa chắc; cần xét provider ownership/applicable evidence.
7. **INHERITED khác PASS?** INHERITED là phân công trách nhiệm, vẫn cần evidence/assurance.
8. **UNKNOWN khác NOT_APPLICABLE thế nào?** UNKNOWN thiếu bằng chứng; N/A được chứng minh control không áp.
9. **Manual item có cần evidence không?** Có; phải review và ghi kết luận.
10. **Benchmark ID/version cần ghi đâu?** Trong finding, evidence mapping, tool config và report.
11. **Có thể dùng ID từ release khác?** Không khi chưa xác minh mapping chính thức.
12. **PSA có những mode nào?** `enforce`, `audit` và `warn`.
13. **Mode nào chặn workload?** `enforce`, theo PSS version/exemptions.
14. **PSS Restricted có thay CIS Benchmark không?** Không; nó chỉ là một lớp Pod security.
15. **Namespace warn Restricted có bị chặn không?** Không bởi warn.
16. **runAsNonRoot có thể ở đâu?** Pod-level và container-level securityContext.
17. **privileged:false có chứng minh non-root không?** Không; là hai fields khác nhau.
18. **allowPrivilegeEscalation:false liên quan gì?** Giới hạn một cơ chế privilege escalation ở Linux khi semantics áp.
19. **capabilities.drop: ALL nghĩa gì?** Yêu cầu drop Linux capabilities, phải kiểm runtime/functional exceptions.
20. **Vì sao unset securityContext chưa luôn FAIL?** Phụ thuộc defaults/inheritance và exact requirement.
21. **Pod nhiều containers thì kiểm gì?** Regular, init, sidecar, ephemeral khi có.
22. **Có thể suy kubelet config từ PodSpec?** Không; cần node/provider evidence.
23. **Kubernetes Secrets base64 là mã hóa at-rest?** Không.
24. **Kubernetes Events là API Audit?** Không, hai nguồn/semantics khác.
25. **NetworkPolicy tồn tại là enforced?** Không; cần CNI/selector/traffic evidence.
26. **Docker socket read-only mount đủ an toàn?** Không, daemon API có thể cấp host-level quyền.
27. **kubectl auth can-i đánh giá mọi users?** Không; kiểm context/identity hiện tại hoặc authorized test.
28. **Vì sao RoleBindings namespace chưa đủ?** Có ClusterRoleBindings/aggregated roles tác động.
29. **Score của hai benchmarks khác profile so trực tiếp được không?** Không thiếu common mapping/scoring.
30. **Manual/unknown có được ẩn khỏi report?** Không, chúng là findings cần owner/coverage review.
31. **Exception có làm FAIL thành PASS?** Không; đây là chấp thuận rủi ro trong scope/thời hạn.
32. **Sau sửa Pod securityContext cần kiểm gì?** Effective Pods, functionality, policies, init/sidecars và rollout.
33. **Vì sao kiểm old ReplicaSets/CronJobs?** Chúng có thể còn chạy/tái tạo cấu hình cũ.
34. **Bằng chứng nào không được gửi rộng?** Secrets, tokens, raw kubeconfig, sensitive audit payloads, private keys.
35. **Nếu công cụ không hỗ trợ managed service phải làm sao?** Chọn profile phù hợp, xin provider evidence, đánh dấu gaps.
36. **Đích cuối cùng của CIS assessment có bằng chứng?** Chứng minh *control nào*, *asset nào*, *benchmark version nào*, *thời điểm nào*, *observed state và owner nào*.

### 36.1. Ba câu phản biện mở rộng

**Câu A:** một GKE Autopilot namespace có `enforce=restricted` nhưng ServiceAccount gắn ClusterRoleBinding wildcard. Có thể báo “PASS all CIS Kubernetes”? **Không.** PSA là Pod admission layer; RBAC là lớp authorization cần đánh giá độc lập, và Autopilot/provider controls cần riêng.

**Câu B:** một kube-bench tool báo `WARN` cho managed etcd, reviewer chọn NOT_APPLICABLE để giảm số lỗi. Đúng chưa? **Chưa có đủ căn cứ.** Phải xác định control ownership, điều kiện benchmark, provider assurance và status INHERITED/UNKNOWN thích hợp; N/A chỉ khi chứng minh không áp dụng.

**Câu C:** một Deployment đã sửa `privileged:false` và app phục vụ 200 OK; nhưng init container còn privileged và CronJob vẫn khai image cũ. Đã remediation complete chưa? **Chưa.** Retest cần toàn bộ containers/controllers thuộc scope, evidence effective runtime và các exceptions.

## 37. Tài liệu tham khảo và nguồn đối chiếu

> **Lưu ý sử dụng:** Những liên kết dưới đây là nguồn tra cứu phương pháp. Kiểm toán production phải dùng đúng **bản CIS Benchmark được tổ chức phê duyệt**; phiên bản, recommendation ID, profile và cách audit có thể thay đổi. Không gắn CIS PASS chỉ vì một website giải thích security feature.

### 37.1. CIS chính thức

- [Center for Internet Security — CIS Benchmarks](https://www.cisecurity.org/cis-benchmarks) — Danh mục và thông tin truy cập benchmarks.
- [CIS Kubernetes Benchmark](https://www.cisecurity.org/benchmark/kubernetes) — Điểm khởi đầu tìm các benchmark thuộc Kubernetes.
- [CIS Docker Benchmark](https://www.cisecurity.org/benchmark/docker) — Điểm khởi đầu tìm benchmark Docker.
- [CIS WorkBench](https://workbench.cisecurity.org/) — Truy cập/đóng góp benchmark theo tài khoản/quyền.
- [CIS Controls](https://www.cisecurity.org/controls) — Security safeguards cấp tổ chức, **khác** product-specific CIS Benchmarks.

Bài học **không trích lại các recommendation IDs/commands chi tiết** hoặc đặt version giả như thể là bản chính thức. Muốn map control thực, người đánh giá phải xem document đúng release và ghi source reference.

### 37.2. Kubernetes và Pod Security

- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Privileged/Baseline/Restricted theo OS/version.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — enforce/audit/warn, namespace policy/exemptions.
- [Kubernetes — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — Pod/container security fields.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Roles, bindings và authorization.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — Selectors, ingress/egress và CNI.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — Audit policies/logs và thông tin nhạy cảm.
- [Kubernetes — Encrypting Secret Data at Rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/) — Encryption providers và KMS.
- [Kubernetes — Kubelet Configuration](https://kubernetes.io/docs/tasks/administer-cluster/kubelet-config-file/) — Node Kubelet config.
- [Kubernetes — Container Runtime Interface](https://kubernetes.io/docs/concepts/architecture/cri/) — Kubelet/CRI integration.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — Workload identities.

### 37.3. Công cụ hỗ trợ, không đồng nghĩa certification

- [Aqua Security kube-bench](https://github.com/aquasecurity/kube-bench) — Tool version, supported configs/benchmark mapping.
- [Kubescape](https://github.com/kubescape/kubescape) — Kubernetes posture assessment.
- [KubeLinter](https://github.com/stackrox/kube-linter) — Manifest linting.
- [Kube-score](https://github.com/zegl/kube-score) — Workload checks.
- [Kyverno](https://kyverno.io/docs/) — Policy-as-code.
- [OPA Gatekeeper](https://open-policy-agent.github.io/gatekeeper/website/docs/) — Admission constraints.
- [Trivy Misconfiguration](https://trivy.dev/latest/docs/scanner/misconfiguration/) — Config scanning với phạm vi cụ thể.

### 37.4. Docker và managed Kubernetes

- [Docker Engine Security](https://docs.docker.com/engine/security/) — Daemon/socket isolation/security model.
- [Docker Rootless Mode](https://docs.docker.com/engine/security/rootless/) — Rootless model/caveats.
- [AWS EKS Security Best Practices](https://aws.github.io/aws-eks-best-practices/security/docs/) — EKS shared responsibility.
- [Google Kubernetes Engine Security](https://cloud.google.com/kubernetes-engine/docs/concepts/security-overview) — GKE concepts.
- [Azure Kubernetes Service Security](https://learn.microsoft.com/en-us/azure/aks/concepts-security) — AKS security concepts.
- [Red Hat OpenShift Documentation](https://docs.redhat.com/en/documentation/openshift_container_platform/) — SCC/security per release.
- [NIST SP 800-190](https://csrc.nist.gov/pubs/sp/800/190/final) — Application Container Security Guide.
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — Defense in depth.

**Không xem provider overview là bằng chứng tất cả controls đã PASS**. Kiểm feature/setting/effective state theo account/cluster/node pool/time.

## 38. Bài tập tổng hợp — CIS assessment cho cluster hỗn hợp

### 38.1. Tình huống

Tổ chức có cluster `prod-managed-a` với control plane provider-managed, hai Linux/containerd node pools và một Windows node pool. Namespace `payments` có Deployment public và CronJob xử lý dữ liệu; namespace `platform-observability` chạy DaemonSet. Một Pod được tạo ngoài GitOps bằng ServiceAccount `default`. Audit sink chưa xác minh delivery sau cloud config change. Ngoại lệ hostPath của monitoring agent sắp hết hạn.

Học viên **chỉ được đọc trong namespace lab**, không có SSH/control-plane host access hoặc cloud admin. Phần chưa lấy được dữ liệu phải ghi `UNKNOWN/PROVIDER_EVIDENCE_PENDING`.

### 38.2. Các controls cần phân loại

| Lĩnh vực | Câu hỏi | Evidence source |
|---|---|---|
| Product/benchmark scope | Chọn đúng managed cluster release/profile? | CIS catalog + inventory |
| Node runtime | Docker hay containerd/CRI-O? | NodeInfo + Platform |
| OS-specific | Linux vs Windows applicability? | Node OS và benchmark |
| API RBAC | Có bindings quyền rộng? | RBAC rules/bindings |
| PSA/admission | Namespace enforce, audit hay warn? | Labels/policy config |
| Workload privileges | privileged/hostPath/hostPID? | PodSpec mọi containers |
| ServiceAccount | Token mount/API permissions? | Pod/SA/RBAC |
| Network isolation | CNI thực thi NetworkPolicy? | Policy API + staging tests |
| Secrets at rest | KMS/encryption? | Provider/cloud config |
| Kubelet/control plane | Customer hay provider owner? | Responsibility/attestation |
| API Audit | Sink delivery/retention? | Audit config + safe sample |
| Deployment history | Old Pods/Jobs/operator reconciliation? | Controllers/Pod UIDs |
| Exception | HostPath exception có còn hiệu lực? | Risk ticket/expiry |
| Ownership | Team nào sửa configuration? | Service catalog/RACI |

### 38.3. Mẫu hồ sơ nộp

```text
Asset / cluster identity / environment / UTC: ...
Benchmark product/release/profile/official recommendation ID: ...
Control objective and applicability rationale: ...
Configured by: Customer / Provider / Shared / Unknown
Observed state and secure evidence reference: ...
Expected condition from approved benchmark: ...
Source/tool/version/permission boundary: ...
Status: PASS / FAIL / MANUAL / N/A / INHERITED / UNKNOWN / CONFLICT
Confidence, gaps and next evidence: ...
Service/Platform owner: ...
Risk priority and change plan: ...
Retest method + accepted functional/security outcome: ...
Exception ID, approval and expiry if any: ...
```

Nếu học viên **không được xem bản CIS document có quyền**, ghi `MAPPING_PENDING`, không bịa recommendation number. Bài tập đánh giá năng lực lý luận, **không phải chứng nhận CIS cho một cluster thật**.

### 38.4. Các lập luận bắt buộc

- Containerd-only không FAIL Docker daemon item.
- Managed control-plane không tự PASS/FAIL khi thiếu evidence.
- Windows node không được chấm Linux seccomp như Linux node.
- `warn/audit=restricted` không phải enforcement.
- HostPath exception phải có exact workload/scope/approval/expiry.
- ServiceAccount default không tự đồng nghĩa least privilege.
- NetworkPolicy hiện diện không xác nhận CNI enforcement.
- Kubernetes Events không thay Kubernetes API Audit.
- Sau sửa Deployment phải kiểm new Pods/old ReplicaSets/CronJobs.
- Không đưa raw Secrets/tokens/keys vào báo cáo.

## 39. Rubric và tiêu chí nghiệm thu

| Năng lực | Trọng số gợi ý | Điều kiện đạt |
|---|---:|---|
| Chọn benchmark/platform/version | 20% | Đúng product, distribution, runtime và managed mode |
| Applicability/responsibility | 15% | N/A/INHERITED/UNKNOWN có reason/evidence |
| Technical configuration review | 20% | RBAC, PSS, PodSpec, network, node/cloud xét đúng scope |
| Evidence traceability | 15% | Raw source/asset UID/benchmark ID/UTC/tool version |
| Risk-prioritized remediation | 10% | Owner/change plan/canary/rollback/exception |
| Retest/functional validation | 10% | Readback effective state, health, old workloads |
| Báo cáo minh bạch và bảo mật | 10% | Không giấu manual/unknown hoặc tiết lộ secrets |

Trọng số chỉ là **rubric bài học**, không phải scoring method của CIS. Người học đạt khi một reviewer khác có thể tái dựng **benchmark version, asset, observed/expected, thời điểm và evidence** của mỗi kết luận.

### 39.1. Chứng cứ tối thiểu khi bàn giao

```text
ASSESSMENT_ID: ...
Environment / cluster identity / time UTC: ...
Platform/managed mode/CRI/node OS: ...
Approved CIS Benchmark release/profile: ...
Exact recommendation ID and applicability: ...
Asset namespace/UID/controller/node pool: ...
Observed configuration and restricted evidence reference: ...
Expected condition from approved document: ...
Assessment tool/version/permissions: ...
Status: PASS / FAIL / MANUAL / N/A / INHERITED / UNKNOWN / CONFLICT
Risk tier/priority and confidence: ...
Platform/service owner: ...
Remediation change ID and approval: ...
Compatibility tests, rollback and runtime validation: ...
Exception and expiry if relevant: ...
Missing evidence and next action/deadline: ...
Reviewer and decision date: ...
```

Không báo “CIS-compliant toàn cluster” khi một phần control plane/Windows nodes/managed instances chưa được đánh giá. **Đạt học thuật** khác **được tổ chức chấp thuận audit production**.

## 40. Kết luận: CIS validation đúng là kiểm chứng có bằng chứng theo từng nền tảng

Một chương trình đánh giá cấu hình container/Kubernetes phải thực hiện đúng ba quyết định:

1. **Đúng chuẩn tham chiếu:** CIS Benchmark/product/version/profile phù hợp Docker Engine, Kubernetes distribution, host OS, CRI và cloud managed responsibility.
2. **Đúng chứng cứ:** có raw state và hiệu lực của RBAC, admission/Pod Security, kubelet/CRI, host/node, NetworkPolicy/CNI, API Audit, Secrets/KMS và cloud settings; UNKNOWN, MANUAL, INHERITED không được biến thành PASS.
3. **Đúng khắc phục:** finding có owner/risk, xử lý qua IaC/GitOps có tests/canary/rollback, retest đúng asset lineage và giữ ngoại lệ/coverage gaps minh bạch.

**Thông điệp chính:** *Benchmark đúng → tài sản đúng → kiểm soát áp dụng → nguồn đo đúng → kết luận đúng → người chịu trách nhiệm → sửa và xác minh lại.* Khi kết hợp với image scanning/SBOM/signatures, secrets/IAM, chính sách Pod, runtime monitoring và incident response của **DEVSECOPS_CONTAINER_SECURITY**, việc đối chiếu CIS mới trở thành quá trình bảo mật liên tục có thể kiểm toán, chứ không chỉ là một tỷ lệ compliance.










