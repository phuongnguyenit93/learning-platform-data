# Xây dựng chuẩn tối thiểu theo loại container và môi trường

> **Học phần:** `DEVSECOPS_CONTAINER_SECURITY` — bảo mật container từ thiết kế image, build/registry/SBOM và quét lỗ hổng đến giới hạn đặc quyền Linux, secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố.  
> **Chương:** Quản trị bảo mật.  
> **Mục tiêu:** Xây dựng một **security baseline có thể giải thích, thực thi, kiểm chứng và theo dõi** cho các loại container khác nhau ở môi trường development, test, staging và production, thay vì áp một tập cờ bảo mật không phù hợp cho tất cả workload.  
> **Quy ước an toàn:** Tên registry `registry.example.invalid`, namespace `baseline-lab`, image digests `sha256:<64-hex-hop-le>`, tỷ lệ/SLO và tên policy trong bài đều là dữ liệu minh họa. Các lệnh thay đổi trạng thái chỉ dùng trong sandbox được cấp quyền; không tự nới RBAC, cấp `privileged`, mount host socket, sửa production hoặc vô hiệu admission để vượt lab. Các lệnh read-only cũng cần chọn đúng Kubernetes context.

## 1. Vì sao cần chuẩn tối thiểu theo loại container và môi trường?

Một tổ chức triển khai đồng thời nhiều workload: API nhận dữ liệu người dùng, batch ETL, CI builders, sidecars, telemetry DaemonSets, database StatefulSets và GPU inference workers. Nếu áp cùng một mẫu Pod cho tất cả, thường xuất hiện hai lỗi đối nghịch:

- **Quá lỏng:** ứng dụng thông thường mặc định chạy root, giữ toàn Linux capabilities, tự mount ServiceAccount token, cho phép network egress mọi nơi và dùng image tag mutable.
- **Quá cứng nhưng thiếu phân loại:** ép một node security sensor cần host-specific access chạy như application Pod Restricted; nhóm vận hành có thể phải tạo exception rộng hoặc tắt policy, làm rủi ro lớn hơn.

Chuẩn tối thiểu tốt phải trả lời **đối tượng nào, ở đâu, bị đe dọa bởi ai, kiểm soát nào là bắt buộc, chứng cứ đạt là gì, ngoại lệ xử lý ra sao**.

### 1.1. Vấn đề thường gặp

Một nhóm viết chính sách “mọi container đều phải non-root”, nhưng chưa biết init container có cần điều chỉnh quyền volume hay không; một nhóm khác dán nhãn PSS `privileged` cho cả namespace ứng dụng vì agent quản trị host nằm chung namespace. Cả hai thiếu **boundary theo loại workload và trust tier**.

### 1.2. Mục tiêu quản trị

- Có baseline tối thiểu bất biến cho phần lớn application containers.
- Có profile riêng cho loại workload và môi trường, theo thứ tự rủi ro.
- Định nghĩa điều kiện `MUST`, `SHOULD`, `CONDITIONAL` và `EXCEPTION`.
- Tự kiểm ở source, CI, admission và runtime.
- Tách yêu cầu **phòng ngừa** khỏi yêu cầu **phát hiện và ứng phó**.
- Không coi dashboard 100% “Pod Ready” là 100% bảo mật.
- Gắn mọi kiểm soát với owner, cách kiểm và evidence.
- Có quy trình thay đổi/ngoại lệ có hạn, không tạo wildcard bypass.
- Có review sau khi Kubernetes, kernel, image baseline hoặc threat model đổi.
- Cho phép phát triển nhanh nhưng không ngầm cấp host-level privileges.

## 2. Kết quả đầu ra: chuẩn tối thiểu là một hệ thống, không chỉ một YAML

Một baseline hoàn chỉnh có ít nhất sáu thành phần:

| Thành phần | Đầu ra | Ai dùng |
|---|---|---|
| **Phân loại workload** | Workload type, trust tier, data sensitivity, môi trường | App owner, platform, security |
| **Bảng kiểm soát** | ID, điều kiện áp dụng, mức bắt buộc, tiêu chí đạt | Dev, reviewer, auditor |
| **Reference implementations** | Dockerfile, Pod/Namespace manifests, CI security gates | Dev, platform |
| **Policy enforcement** | CI, admission, RBAC, NetworkPolicy, registry, runtime | Platform/security |
| **Bằng chứng kiểm chứng** | Manifest tests, scanner/SBOM, Pod effective state, runtime signals | SOC/SRE/compliance |
| **Exception lifecycle** | Owner, reason, scoped deviation, expiry, mitigation, review | Risk owner, incident commander |

### 2.1. “Chuẩn tối thiểu” không nghĩa là chuẩn thấp

Một workload chứa dữ liệu thanh toán có thể cần thêm xác thực workload identity, egress allowlist và auditing chặt hơn baseline ứng dụng. Baseline là **điểm sàn**, không phải mức trần; risk-specific requirements được kế thừa phía trên.

### 2.2. Các trạng thái đúng

- `COMPLIANT`: bằng chứng kiểm soát đạt theo profile/version được duyệt.
- `NON_COMPLIANT`: có bằng chứng vi phạm.
- `EXCEPTION_ACCEPTED`: có vi phạm nhưng ngoại lệ được phê duyệt trong scope/time.
- `NOT_TESTED`: chưa chạy test.
- `UNKNOWN`: telemetry/configuration hoặc artifact identity không xác minh được.
- `NOT_APPLICABLE`: control có logic điều kiện không áp dụng, có lý do và reviewer.

**Không tự tính UNKNOWN hoặc EXCEPTION_ACCEPTED thành COMPLIANT.**

## 3. Khái niệm phân lớp: universal baseline, workload profile, environment overlay

```mermaid
flowchart TD
    U["Universal controls: identity, image, least privilege, evidence"]
    T["Workload profile: API, batch, stateful, CI, agent, GPU, Windows"]
    E["Environment overlay: dev, test, staging, production"]
    R["Risk overlay: internet-facing, secrets, tenant isolation, compliance"]
    X["Approved narrow exception, owner and expiry"]
    P["Rendered requirements: CI, admission, runtime tests"]
    U --> T --> E --> R --> P
    X --> P
```

### 3.1. Một policy không nên được chọn chỉ theo namespace name

`namespace: production` có thể chứa Pod low-risk và high-risk; `staging` có thể chứa production-like data hay public endpoints. Môi trường là một tín hiệu, không thay phân loại dữ liệu, blast radius và workload behavior.

### 3.2. Ví dụ

Một API stateless ở prod: universal baseline + `web-api` profile + `prod` overlay + `internet-facing` overlay. Một node security DaemonSet ở prod: universal supply-chain/observability controls + `privileged-platform-agent` profile + `prod` overlay; nó có permission exception hẹp nhưng không được “miễn trừ mọi bảo mật”.

### 3.3. Precedence

Nếu control ở lớp trên mạnh hơn lớp dưới, áp yêu cầu mạnh hơn. Nếu có mâu thuẫn (ví dụ Restricted PSS và sensor cần hostPID), **không tự xóa control**: tách workload/namespace và mở exception chỉ cho class được duyệt; giữ các control bù khác.

## 4. Thuộc tính phân loại tối thiểu

Một inventory record nên có:

```yaml
# DATA RECORD minh họa; không phải Kubernetes resource.
workload_id: ORDERS-API-PROD
owner_team: orders-team
criticality: high
environment: production
workload_type: stateless-api
runtime_os: linux
cluster_trust_tier: application
internet_exposure: true
data_classification: confidential
needs_kubernetes_api: false
needs_persistent_storage: false
needs_host_access: false
needs_gpu: false
uses_service_mesh: true
image_policy: signed-and-digest-pinned
baseline_profile: app-restricted-v1
risk_overlays:
  - public-ingress
  - confidential-data
exception_ids: []
last_reviewed_at: "2026-12-14T00:00:00Z"
```

### 4.1. Không dùng labels làm bằng chứng độc lập

Labels như `security-tier=high` có thể do team ứng dụng tự điền; một hệ thống governance nên có trust source/approval để ngăn workload tự khai “low-risk” rồi được bỏ kiểm soát. Policy mappings cần được phê duyệt và reconcile với inventory/owners.

### 4.2. Tách OS và runtime

Linux-only controls như Linux capabilities, seccomp và Linux user/group không có semantics tương tự trên Windows containers. Sandbox runtimes (Kata/gVisor-like), managed/virtual nodes và GPU pools có khả năng áp instrumentation khác; baseline phải có điều kiện, không đánh `FAIL` vì control không tồn tại trên platform rồi tắt toàn bộ test.

### 4.3. Unknown không đồng nghĩa low

Nếu workload không rõ owner, image digest, node platform hoặc data classification, mặc định xử lý theo review/containment policy, **không tự gán profile rủi ro thấp**.

## 5. Các vai trò và quyền sở hữu chuẩn

| Vai trò | Trách nhiệm tối thiểu |
|---|---|
| Security governance | Ban hành controls, exception rules, metrics và review cadence |
| Platform engineering | Reference manifests, cluster policy, namespace tiers, inventory |
| DevSecOps/build platform | Trusted builders, SBOM, scanners, provenance, registry policy |
| Application owner | Correct workload classification, patch, functional tests, remediation |
| SRE | Availability, rollout/rollback, capacity, live state verification |
| IAM/data owner | Workload identity, secret scope, retention và data boundary |
| SOC/incident response | Runtime detections, investigation và containment runbooks |
| Risk approver | Chấp nhận residual risk có điều kiện, phạm vi và expiry |
| Auditor/QA | Kiểm evidence độc lập, không sửa source-of-truth của người khác |

### 5.1. Người tạo workload không nên tự duyệt ngoại lệ của mình

Một ngoại lệ cho `privileged: true`, registry unsigned image hay hostPath phải qua reviewer được ủy quyền ngoài tác giả thay đổi, theo severity. Tránh “self-attested compliance” không có kỹ thuật kiểm.

### 5.2. Baseline-as-code

Định nghĩa controls/versions trong protected source control, peer review, test fixtures, changelog, rollout/rollback plan và release approvals. Không chỉ duy trì checklist trong spreadsheet mà không gắn với manifest/policy thực.

### 5.3. Kiểm xung đột chính sách

Security owner cần biết quy định nào áp cho workload nào, ai có authority đổi policy và reviewer nào xử lý false positives. Nếu hai admission policies mâu thuẫn, behavior phải được test, không hy vọng thứ tự admission sửa tình huống.

## 6. Phân loại workload: đừng trộn agent đặc quyền với ứng dụng

| Workload type | Ví dụ | Đặc tính | Default profile |
|---|---|---|---|
| **Stateless API/web** | HTTP service, gateway app | Nhận traffic và request data | `app-restricted` |
| **Worker/batch** | Job, CronJob, ETL | Chạy ngắn/dài, có thể ghi files | `batch-restricted` |
| **Stateful application** | Database, queue | PVC, stable identity, data durability | `stateful-hardened` |
| **Init container** | Set up files/config | Chạy trước app, có volume | `init-limited` |
| **Sidecar/proxy** | Service mesh, exporter | Network/identity cross-container | `sidecar-verified` |
| **Build/CI container** | BuildKit/job runner | Chạy untrusted scripts/deps | `isolated-build` |
| **Node security/observability agent** | eBPF sensor/collector | Có thể cần host access | `platform-agent-exception` |
| **CNI/CSI/device plugin** | Networking/storage/GPU | Host capability cao, tính sẵn sàng | `node-system-agent` |
| **GPU/ML workload** | Inference/training | Device access, model/data artifacts | `accelerator-workload` |
| **Windows container** | Windows app | OS-specific isolation/identity | `windows-platform` |
| **Sandboxed tenant workload** | Kata/gVisor-like | Ranh giới sandbox/runtime đặc biệt | `untrusted-sandbox` |

### 6.1. Phân loại theo mục đích chứ không theo tên image

Một image chạy làm app có thể bị dùng lại trong CI hoặc debug, nhưng trust profile khác. Không cho phép cùng image identity tự quyết định cấp privileged hay cluster API permissions.

### 6.2. Sidecar có thể mang rủi ro ngang app

Một mesh sidecar có thể truy cập traffic/identity trong Pod; một log collector sidecar có thể đọc logs chứa PII. Không bỏ qua sidecars vì “do platform tự inject”; vẫn phải verify source, privileges, token mounts và version.

### 6.3. Init container chỉ chạy ngắn không có nghĩa ít rủi ro

Init container có thể tạo files hoặc đọc secrets trước app start; nó vẫn chạy trong Pod security boundary và có thể để lại thay đổi trên shared volume. Cần giới hạn UID/capabilities, image trust, volume permissions và audit phù hợp.

## 7. Ma trận môi trường: dev, test, staging, production

| Khía cạnh | Dev cá nhân/cô lập | Test/CI | Staging | Production |
|---|---|---|---|---|
| Image trust | Approved registry; local experiments ở sandbox riêng | Scan/SBOM cho candidate | Signed candidate, digest pin | Signed approved digest + provenance |
| Container privileges | App non-root, no privileged mặc định | Strict isolation of untrusted code | Production-equivalent PSS | Restricted apps + exception hẹp |
| Secrets | Fake/test credentials, short-lived | CI secret brokering, no prod secrets | Non-prod secrets, prod-like mechanism | Scoped workload identity, rotation/audit |
| Network | Default limited egress theo tier | Isolated test networks | Production-representative policy | Explicit ingress/egress policy, segmentation |
| Data | Synthetic/sanitized | Synthetic | Sanitized; prod-like only via approval | Classified production data controls |
| Admission | Warn/audit kèm enforce floor | Fail test on violations | Enforce prod gates trước promotion | Enforce + runtime drift monitoring |
| Runtime monitoring | Basic sensor health | Test capture, fixtures | End-to-end canaries | Continuous coverage/alerting/on-call |
| Vulnerability handling | Remediate before promotion | CI gate on rules | No unreviewed critical findings | Deadline/exception per risk |
| Change approval | Peer review tùy scope | Protected pipeline | Release candidate approval | Separation of duties/emergency path |
| Evidence retention | Lightweight, no sensitive logs | CI artifacts traceable | Release evidence | Compliance/incident policy |

### 7.1. Không hạ chuẩn dev thành “mọi thứ được root”

Nếu dev cluster kết nối nội bộ hoặc dùng shared registry, một container untrusted chạy privileged vẫn có thể gây host compromise. Local container build thử nghiệm đặc quyền phải có **isolated lab owner** và hạn quyền; không biến thành default cho mọi dev workloads.

### 7.2. Staging phải đủ giống production

Nếu staging cho phép root/anonymous registry nhưng prod chặn, việc test deployment dễ tạo false confidence. Với critical apps, align securityContext, PSS, image admission, NetworkPolicy, secrets interface, node architecture và resource quotas. Không dùng production credentials để đạt parity.

### 7.3. Prod có nhiều tier

Prod low-data batch và prod public payment API không cùng risk. `prod` là overlay tối thiểu; internet-facing/confidential/regulated/tenant-shared overlays thêm yêu cầu theo threat model.

## 8. Universal baseline: các kiểm soát cho mọi container image

Những nguyên tắc hầu như luôn áp dụng, kể cả workloads cần privileged exceptions:

| Control ID | Yêu cầu | Evidence |
|---|---|---|
| U-01 | Có owner và môi trường/trust tier rõ | Inventory + approved metadata |
| U-02 | Image từ registry/source được duyệt | Admission/release metadata |
| U-03 | Exact digest được ghi cho production release | Rendered manifest + registry subject |
| U-04 | Scan final artifact + vulnerability triage | Scanner report, DB timestamp |
| U-05 | SBOM gắn output digest, có coverage review | SBOM, subject digest |
| U-06 | Trusted build provenance/signature theo tier | Verification result, CI identity |
| U-07 | Không nhúng live secrets trong image/layers/logs | Secret scans, Dockerfile tests |
| U-08 | ServiceAccount/RBAC theo nhu cầu tối thiểu | Policy/role review |
| U-09 | Không mặc định host access, privileged, host namespaces | PodSpec + exceptions |
| U-10 | Có resource/capacity ownership và health policy | PodSpec, workload measurements |
| U-11 | Logs/metrics không chứa dữ liệu vượt data policy | Redaction/evidence review |
| U-12 | Có patch/incident/rollback owner và lifecycle | Runbook, SLA, recent drill |

### 8.1. Universal không nghĩa mọi cờ Pod giống nhau

`runAsNonRoot`, `seccompProfile`, `readOnlyRootFilesystem` và `capabilities.drop` là default rất tốt cho Linux application containers; nhưng Windows semantics, host sensors và một số databases cần điều kiện thực. Baseline chỉ có exception khi risk review chấp thuận và có compensating controls, không bỏ hết.

### 8.2. Dùng control ID bất biến qua phiên bản

Ví dụ `U-09-v1` có thể được nâng lên `U-09-v2` sau thay đổi Kubernetes. Giữ ID/definition/versions để reports có thể so qua thời gian mà không tráo ý nghĩa “compliant”.

## 9. Chuẩn Linux application: giảm quyền process và filesystem

### 9.1. SecurityContext mục tiêu

- `runAsNonRoot: true` và UID numeric không đặc quyền phù hợp image.
- `allowPrivilegeEscalation: false`.
- `capabilities.drop: ["ALL"]`, chỉ add capability tối thiểu qua exception.
- `seccompProfile.type: RuntimeDefault` hoặc profile được phê duyệt.
- `privileged: false`, không `hostPID`/`hostIPC`/`hostNetwork` cho app mặc định.
- `readOnlyRootFilesystem: true` nếu app hỗ trợ, dùng `emptyDir` có quota cho writable paths.
- Không hostPath mount; dùng PVC/CSI được duyệt khi cần.
- Hạn `procMount`, unsafe sysctls và device access.
- Không cho container tự mount Kubernetes ServiceAccount token nếu không cần API.
- Bảo vệ namespaces/ServiceAccounts bằng RBAC, NetworkPolicy và admission controls.

### 9.2. Read-only filesystem không phải điều kiện PSS Restricted mặc định

Pod Security Standards (PSS) Restricted không bao gồm mọi hardening item mà tổ chức muốn. Ví dụ `readOnlyRootFilesystem` là **baseline bổ sung của tổ chức** có thể enforce bằng policy khác; không tuyên bố đây là yêu cầu tất yếu của PSS Restricted.

### 9.3. Non-root và Linux groups

Một application ghi PVC có thể cần `fsGroup`/volume permission strategy. Không tự biến init container thành root/privileged để chạy `chmod -R 777`. Test UID/GID, Kubernetes volume ownership semantics, CSI driver support và cross-pod access với data policy.

### 9.4. “No escalation” không vô hiệu mọi đường tấn công

`allowPrivilegeEscalation: false` kiểm một phần exec privilege elevation behavior; nó không thay code patch, app sandbox, kernel security hoặc token scoping. Cần nhiều lớp defense in depth.

## 10. Manifest tham chiếu: API Linux ít quyền

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: baseline-web
  namespace: baseline-lab
  labels:
    app: baseline-web
    security.example.invalid/profile: app-restricted-v1
spec:
  replicas: 2
  selector:
    matchLabels:
      app: baseline-web
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: baseline-web
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.example.invalid/app/web@sha256:<approved-digest>
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 256Mi
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
            readOnlyRootFilesystem: true
          volumeMounts:
            - name: tmp
              mountPath: /tmp
          startupProbe:
            httpGet:
              path: /health/startup
              port: 8080
            failureThreshold: 20
            periodSeconds: 3
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8080
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /health/live
              port: 8080
            periodSeconds: 15
      volumes:
        - name: tmp
          emptyDir:
            sizeLimit: 64Mi
```

**Đây là mẫu đào tạo, chưa deploy được nguyên trạng:** registry `example.invalid`, `<approved-digest>`, endpoints và namespace phải thay bằng artifact/thiết lập lab thật. Một số ứng dụng cần writable cache, CA bundle hoặc file ownership riêng; kiểm startup trong staging thay vì xóa hardening để app chạy.

### 10.1. Kỳ vọng đánh giá

Có image digest, non-root, no escalation, drop capabilities, seccomp, read-only root, volume tạm giới hạn, resource budget và probes. `automountServiceAccountToken: false` hợp lý vì app không gọi Kubernetes API. Policy bổ sung phải kiểm egress, registry trust và log privacy.

### 10.2. Không nhầm baseline với “đã an toàn”

Một PodSpec chặt chưa đủ nếu image chứa CVE, binary tải code từ Internet khi start, ServiceAccount identity rò rỉ hoặc egress không được giới hạn. Phải xem toàn supply chain và runtime evidence.
## 11. Pod Security Standards: Privileged, Baseline, Restricted và PSA

Kubernetes **Pod Security Standards (PSS)** định nghĩa ba profile nhằm hạn chế các cấu hình Pod rủi ro, còn **Pod Security Admission (PSA)** là một cơ chế admission tích hợp áp dụng các profile ở mức namespace theo chế độ enforce/warn/audit. Chúng không phải công cụ quét image CVE hoặc network firewall.

| PSS level | Tư duy áp dụng | Workload phù hợp theo nguyên tắc |
|---|---|---|
| `Privileged` | Gần như không đặt hạn chế theo tập PSS | Chỉ dùng cho namespaces hệ thống có quản trị chặt nếu cần |
| `Baseline` | Chặn các cấu hình đặc quyền đã biết rủi ro cao, tương thích rộng | Transitional workloads và nhóm chưa đạt Restricted |
| `Restricted` | Hardening mạnh hơn theo thực hành Pod hiện đại | Linux application Pods thông thường, khi tương thích |

### 11.1. Phân biệt `Restricted` với hardening toàn diện

Một Pod đạt PSS Restricted vẫn có thể pull image unsigned, có CVE nghiêm trọng, ServiceAccount quá quyền hoặc egress không được kiểm. PSS chỉ bao phủ những fields trong tiêu chuẩn; phải kết hợp supply-chain, RBAC, NetworkPolicy, secret controls, runtime monitoring và patch lifecycle.

### 11.2. Các điểm Linux quan trọng trong Restricted

Theo phiên bản PSS hiện hành của cluster, các controls quan trọng thường gồm cấm privilege escalation, drop all capabilities với giới hạn cho phép add `NET_BIND_SERVICE`, seccomp `RuntimeDefault`/`Localhost`, chạy non-root, hạn host namespaces/hostPath và loại volume. **Hãy kiểm tài liệu đúng phiên bản Kubernetes và OS** vì điều kiện chi tiết thay đổi theo phiên bản/Windows applicability.

### 11.3. Admission theo namespace, không theo Pod label

PSA sử dụng namespace labels để xác định policy; một Pod đặt label `profile=restricted` không tự trở thành Restricted nếu namespace không enforce. Tổ chức có thể bổ sung Kyverno/Gatekeeper/ValidatingAdmissionPolicy hoặc custom checks để enforce control theo workload, nhưng phải phân biệt với PSA native.

### 11.4. Các trường hợp exempt

Admission configuration có thể miễn một số users, namespaces hoặc runtimeClasses tùy setup, nhưng exemption mạnh cần platform ownership và audit. **Không** chuyển cả namespace ứng dụng sang PSS Privileged để thuận tiện cho một agent host-level.

## 12. Namespace baseline: enforce/warn/audit và version pinning

### 12.1. Mẫu Namespace cho ứng dụng đã tương thích

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: baseline-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: v1.32
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: v1.32
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: v1.32
```

**Phiên bản `v1.32` chỉ minh họa**, phải chọn phiên bản Kubernetes thực tế có hỗ trợ và chính sách upgrade. Không apply manifest này vào namespace production hiện hữu mà không kiểm impact lên Pods mới, Deployments, DaemonSets và operators.

### 12.2. Enforce, warn và audit khác gì?

- **Enforce:** từ chối API requests tạo/cập nhật Pods vi phạm scope tiêu chuẩn, theo semantics admission.
- **Warn:** đưa warning tới client đối với requests liên quan; người dùng có thể bỏ qua warning nếu không có enforce.
- **Audit:** đưa thông tin violation vào audit annotations/logs khi audit logging được cấu hình; nó không tự làm SIEM giữ bản ghi.
- **Version pin:** giúp ổn định semantics trong chu kỳ nâng Kubernetes, nhưng cần review để nâng chuẩn sau test tương thích.

### 12.3. Từ audit tới enforce

1. Inventory workloads, namespace trust tiers, PodSpecs hiện tại.
2. Triển khai warn/audit với compatible version.
3. Phân loại violations theo workload owners và severity.
4. Cập nhật images/securityContexts hoặc tách namespaces.
5. Chạy server dry-run/admission tests, negative tests cho privileged/hostPath.
6. Bật enforce theo nhóm/canary.
7. Kiểm controllers còn tạo Pods, Jobs/CronJobs hoạt động, alert denial.
8. Nâng version pin có kế hoạch sau mỗi supported Kubernetes upgrade.

### 12.4. Không xem existing Pods là được kiểm lại

Admission thường tác động lúc API request, không tự sửa/terminate mọi Pods cũ. Phải **inventory và đánh giá runtime Pods đang chạy** để phát hiện drift và instances chưa đáp ứng baseline.

## 13. Network baseline: cô lập theo mục tiêu, không tuyên bố mặc định đã có firewall

Kubernetes NetworkPolicy mô tả giao tiếp Ingress/Egress ở cấp IP/port theo Pod selectors; hành vi enforce phụ thuộc vào CNI/network implementation. Network policies có tính cộng gộp: nhiều policies có thể cùng cho phép traffic, và một policy deny không tự ghi đè mọi rule allow.

### 13.1. Default-deny policy tham khảo

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: baseline-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

Policy này **chặn cả DNS và service dependency traffic** nếu CNI enforce và chưa có allow policies phù hợp. Không áp dụng đột ngột vào production. Trong lab, thử deny và add allow rules tương ứng với đúng DNS/Ingress/Egress targets.

### 13.2. Lý do NetworkPolicy không thay identity

Allow traffic từ namespace/Pod selector không chứng minh service identity khi labels có thể bị sửa. Với sensitive workloads, kết hợp mTLS/workload identity, authorization ở app/service mesh và API gateway policy.

### 13.3. Mẫu allow egress cần được kiểm

Một API có thể cần DNS, database, payment gateway. Kiểm hướng traffic, protocol/port, Kubernetes namespaces và egress NAT; không mở `0.0.0.0/0` chỉ vì thiếu allowlist mà chưa đánh giá data exfiltration. Nếu business dependency không có stable IP, cần egress gateway/FQDN-aware mechanism do platform kiểm soát thay vì giả rằng NetworkPolicy vanilla hỗ trợ mọi FQDN rule.

### 13.4. Ràng buộc của default-deny

NetworkPolicy có thể không cô lập hostNetwork Pods hoặc traffic xử lý đặc biệt theo CNI. Nó không kiểm nội dung TLS hay bảo đảm chặn traffic giữa mọi node components. Đánh giá thực bằng connectivity tests và CNI documentation.

## 14. Identity baseline: ServiceAccount và Kubernetes RBAC

### 14.1. Nguyên tắc

Một app không cần gọi Kubernetes API nên đặt `automountServiceAccountToken: false`. App cần API thì dùng ServiceAccount riêng, roles chỉ verbs/resources cần, namespace scope tối thiểu; tránh `cluster-admin`, `secrets/*` và `pods/exec` mặc định.

### 14.2. Mẫu Role chỉ đọc ConfigMap cụ thể

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: config-reader
  namespace: baseline-lab
automountServiceAccountToken: true
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-specific-config
  namespace: baseline-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["app-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: config-reader-binding
  namespace: baseline-lab
subjects:
  - kind: ServiceAccount
    name: config-reader
    namespace: baseline-lab
roleRef:
  kind: Role
  name: read-specific-config
  apiGroup: rbac.authorization.k8s.io
```

**Lưu ý:** `automountServiceAccountToken` trong ServiceAccount chỉ là mặc định nếu Pod không override; PodSpec có thể đặt true/false. Role này minh họa get **một ConfigMap**, không cấp quyền Secrets hay list/watch toàn namespace.

### 14.3. API token trong Pod là capability thực

Nếu workload có token mount, cần đánh giá Kubernetes API permissions, audience/expiration, cloud workload identity và khả năng attacker sử dụng khi app compromise. Đừng gắn token vào mọi Pod chỉ vì template cũ mặc định như vậy.

### 14.4. Kiểm permission đúng ngữ cảnh

```bash
# Chỉ read-only self-check; tên namespace/SA là mẫu lab.
kubectl auth can-i get configmaps/app-settings \
  --as=system:serviceaccount:baseline-lab:config-reader \
  -n baseline-lab

kubectl auth can-i list secrets \
  --as=system:serviceaccount:baseline-lab:config-reader \
  -n baseline-lab
```

**Yêu cầu quyền:** `--as` impersonation thường cần RBAC riêng; nếu không được phép, hãy kiểm từ approved authorization review/test service hoặc yêu cầu owner, **không tự cấp quyền impersonate**. Kỳ vọng ở lab: get configmap có thể ALLOW, list secrets DENY.

## 15. Secret baseline: không có “một cách inject” dùng chung cho tất cả

### 15.1. Sources và threat model

- Kubernetes Secrets hỗ trợ nhiều cách mount/resolve, nhưng cần encryption at rest/config kiểm và RBAC giới hạn.
- External secret managers có thể cung cấp short-lived credentials và rotation.
- Workload identity có thể thay static cloud keys.
- Secret trong environment variables có thể bị lộ qua debug/diagnostics và không tự cập nhật trong process khi Secret được đổi.
- Secret mount dạng volume có cơ chế cập nhật theo kubelet và điều kiện cụ thể; **không** giả định mọi loại mount (như `subPath`) tự refresh.
- Secret embedded trong Dockerfile `ARG/ENV/RUN` hoặc image layers có thể tồn tại trong build history/cache; không chọn cách này.

### 15.2. Ma trận secrets theo environment

| Môi trường | Chính sách |
|---|---|
| Dev | Synthetic/fake credentials, sandbox-only scopes |
| CI test | Ephemeral identity/token broker, không dùng production secrets |
| Staging | Non-prod credentials, cùng interface/rotation với prod khi có thể |
| Prod | Short-lived/scoped workload credentials, audit reads/rotation, no secrets in image |

### 15.3. Dùng Kubernetes Secret không làm image trở nên vô hại

Nếu service bị CVE RCE, attacker có thể đọc data/credentials mà process có quyền. IAM minimization, egress limits, monitoring và patching vẫn là điều kiện bắt buộc.

### 15.4. Tránh “in ra để test”

Không chạy `kubectl get secrets -o yaml`, `env` trong production container hay dump `/proc/*/environ` để chứng minh rotation. Thiết kế tests dựa app authentication outcome, secret reference metadata và audit logs được bảo vệ.

## 16. Image supply-chain baseline: build đến registry

### 16.1. Một image reference hợp lệ chưa đủ

Production release phải liên kết nguồn source commit, builder identity, base image/dependency inputs, output digest, SBOM, scanner result, signer/provenance và promotion record. Việc chỉ pin digest ngăn một phần tag mutation nhưng không bảo đảm không có CVE/malicious code.

### 16.2. Control matrix

| ID | Mục tiêu | Kiểm bằng gì |
|---|---|---|
| I-01 | Approved registry/repository | Manifest policy, registry IAM |
| I-02 | Immutable output digest | CI push result + registry manifest |
| I-03 | Base image/version pinned & reviewed | Dockerfile + provenance |
| I-04 | Lockfile/dependency integrity | Build CI, dependency audit |
| I-05 | Final image SBOM | SPDX/CycloneDX subject digest |
| I-06 | Scan image/package findings | Scanner DB/version, fixed-version policy |
| I-07 | Trusted signature/provenance | Verify signer/issuer/source/builder |
| I-08 | Secret-free image/layers | Dockerfile/layer/repo secret scanners |
| I-09 | Multi-arch scan/test when used | OCI index + child manifest matrix |
| I-10 | Periodic re-scan deployed digests | Registry/workload inventory scheduler |

### 16.3. Không dùng image tag làm duy nhất release identity

`:stable` hoặc `:latest` có thể chuyển digest. Scan/ký/publish/deploy **exact digest** và giữ mapping index→platform child. Nếu image tag cũ chuyển hướng, Pod đang chạy không tự thay bytes chỉ vì tag đổi.

### 16.4. CVE exceptions phải có phạm vi

Dùng package/CVE, advisory, subject digest, environment, owner, justification, expiry và compensating controls. Không dùng `ignore all CRITICAL for repository X` hay scan output rỗng để tuyên bố 0 vulnerabilities.

## 17. Dockerfile baseline: giảm attack surface mà vẫn rebuild được

```dockerfile
# MẪU GIẢNG DẠY; mọi digest là placeholder.
FROM registry.example.invalid/build/go@sha256:<approved-builder> AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -o /out/app ./cmd/server

FROM registry.example.invalid/runtime/minimal@sha256:<approved-runtime>
COPY --from=build /out/app /app
USER 10001:10001
ENTRYPOINT ["/app"]
```

### 17.1. Điều cần hiểu

- Image final chỉ chứa artifact cần chạy nếu Dockerfile/base được thiết kế phù hợp, nhưng **static Go binary vẫn mang code dependencies**.
- Rebuild khi CVE xuất hiện ở Go module cần đổi `go.mod/go.sum` và binary, không chỉ runtime base.
- Runtime minimal image không tự bảo đảm rootless, no vulnerability hay tương thích CA cert/locale.
- Image build không nên mount host Docker socket hoặc truy cập secrets production. Có thể dùng isolated builders, short-lived registry creds, BuildKit secret mounts theo CI policy.
- Không install packages tại container startup bằng root để “hot patch”; thay Dockerfile/lockfile, build lại, scan/ký rồi deploy.

### 17.2. Build arguments không là secret store

`ARG PASSWORD` có thể bị ghi vào build history/metadata hoặc log tùy cách dùng. Không cho credentials vào Dockerfile/`COPY` hoặc raw shell echo. Dùng secret delivery của builder và không copy files chứa keys vào final image.

### 17.3. Byte-level reproducibility có giới hạn

Một build mới dùng cùng pinned base và lockfile cũ có thể vẫn vulnerable; digest mới do timestamp không chứng minh patch. Dùng artifact SBOM/advisory, rebuild inputs và tests để chứng minh.

## 18. Admission baseline: thứ gì được kiểm khi tạo Pod?

### 18.1. Các lớp policy khác nhau

- **PSS/PSA:** kiểm các cấu hình Pod được chuẩn hóa theo mức; không quét CVE.
- **Image policy/admission:** registry allowlist, digest pinning, signer/provenance/attestations khi hỗ trợ.
- **Custom validation/policy engines:** kiểm org-specific rules như readOnlyRootFilesystem, resource budgets, image restrictions, labels.
- **RBAC:** quyết định actor có quyền gọi API, không tự kiểm content image.
- **NetworkPolicy:** điều chỉnh traffic khi CNI enforce, không quyết định API admission.
- **Runtime monitors:** phát hiện workload behavior sau khi Pod chạy.

### 18.2. Pattern fail-closed có điều kiện vận hành

Với high-risk production image provenance, thường muốn từ chối unknown/unsigned artifacts; tuy nhiên webhook/backend không khỏe có thể làm Pod scheduling/rollout gián đoạn. Thiết kế HA, timeout, policy failure behavior, dry-run tests và break-glass có audit, không tùy tiện cấu hình fail-open hoặc tắt policy lúc sự cố.

### 18.3. Admission không sửa existing Pods

Khi một digest bị denylist vì CVE, admission có thể từ chối Pods mới, nhưng Pods cũ vẫn đang chạy. Cần inventory actual Pod imageID và rollout remediation để đóng gap.

### 18.4. Policy phải có negative tests

Dùng fixtures để yêu cầu Pod privileged, image unsigned, registry ngoài allowlist, SA quá quyền hoặc hostPath trái policy bị DENY; Pod approved digest với controls phù hợp PASS. Không chỉ test happy path và kết luận policy chắc chắn hoạt động.
## 19. Profile `batch-restricted`: Job và CronJob không được miễn bảo mật

Batch processes thường đọc/ghi volumes, xử lý input files hoặc kết nối database trong thời gian ngắn. Thời gian chạy ngắn **không làm giảm hậu quả của secret exposure hay vulnerable dependency**.

### 19.1. Baseline

- Signed/pinned image; non-root, no escalation, drop ALL, seccomp.
- App không gọi Kubernetes API thì tắt automount token.
- Scoped input/output storage, không hostPath.
- Scoped network egress tới data source và sink, không mọi Internet.
- CPU/memory/ephemeral storage budgets để tránh làm nghẽn node.
- `backoffLimit`, `activeDeadlineSeconds`, `ttlSecondsAfterFinished` và concurrency phù hợp mục đích.
- Không đưa secret hoặc customer data vào command args/Pod labels/logs.
- Idempotency/checkpoint/retry tests, tránh nhân đôi giao dịch hoặc mất dữ liệu.
- Ghi Job UID, imageID, input generation/version và completion evidence.
- CronJob template phải được kiểm trước **lần chạy tương lai**, không chỉ active Pods.

### 19.2. Ví dụ Job cho sandbox

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: baseline-batch
  namespace: baseline-lab
spec:
  backoffLimit: 2
  activeDeadlineSeconds: 300
  ttlSecondsAfterFinished: 3600
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: task
          image: registry.example.invalid/jobs/report@sha256:<approved-digest>
          command: ["/app/report"]
          resources:
            requests: {cpu: 50m, memory: 64Mi}
            limits: {cpu: 200m, memory: 256Mi}
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
            readOnlyRootFilesystem: true
          volumeMounts:
            - {name: scratch, mountPath: /tmp}
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: 64Mi
```

Manifest có image/digest giả, chưa runnable; không apply production. `ttlSecondsAfterFinished` phục vụ cleanup Job sau khi xong, **không phải chính sách retention của mọi security logs/evidence**.

### 19.3. Test cần có

Đảm bảo Job chạy non-root với writable scratch đủ, timeout khi treo, retry không duplicate side effects, input/output permissions và scanner/SBOM identity đúng. Kiểm workload owner theo batch data sensitivity.

## 20. Profile `stateful-hardened`: database và queue containers

### 20.1. Vì sao không thể copy y nguyên mẫu stateless?

Stateful applications có durable volumes, lock files, process ownership, replication/quorum, migrations và backup/restore. Chặn mọi write path hoặc đổi UID/GID đột ngột có thể khiến database không start hoặc làm data inaccessible.

### 20.2. Baseline theo chức năng

- Approved database/vendor image digest với CVE/SBOM/patch cadence.
- Chạy non-root nếu supported; UID/GID/fsGroup theo CSI/file ownership policy.
- Root filesystem read-only **khi app và image support**; data volumes chỉ mount paths cần ghi.
- PVC đúng StorageClass/access mode, encryption/backup và data retention.
- Network segmentation: chỉ app clients, replication peers và operator endpoints.
- Database auth/mTLS, workload identity/secrets rotation theo policy.
- Resource requests/limits và storage IOPS capacity để tránh CPU/throttling gây timeout.
- Startup/readiness/liveness phù hợp database, không liveness restart khi recovery chậm.
- StatefulSet update strategy, PodDisruptionBudget, quorum/cross-zone placement được test.
- Không dùng privileged/hostPID/hostPath theo tiện lợi; host device/CSI exceptions do platform owner.

### 20.3. Exception cho startup permissions

Nếu application yêu cầu sửa quyền data directory, kiểm CSI fsGroup policies, init ownership và image USER trước. Một init container chạy UID 0 có thể không đáp ứng Restricted profile. Nếu bắt buộc exception theo driver/data design, tách namespace/owner, ghi controls và tìm giải pháp loại bỏ; không mặc định dùng `chmod -R 777`.

### 20.4. Security verification sau patch

Một StatefulSet có 3 Pods có thể giữ một ordinal ở revision cũ do partition. Để gọi compliant, kiểm actual imageIDs, database/queue consistency, schema compatibility và controls trên từng replica.

## 21. Profile `init-limited`: kiểm container chuẩn bị môi trường

Init containers có thể chạy trước application và cùng hưởng một số namespace/volumes của Pod. Native sidecar-style init containers có semantics khác theo Kubernetes version, nên cần xác định đúng loại container.

### 21.1. Các nguy cơ

- Script init copy root-owned files hoặc secret sang shared volume quyền quá rộng.
- `curl | sh` tải unsigned code ngay khi Pod start.
- Init image tag mutable chứa CVE hoặc embedded credentials.
- Init yêu cầu root để `chown` mà chưa kiểm lựa chọn fsGroup.
- Một init fail lặp có thể làm cả Pod không Ready, gây release outage.

### 21.2. Baseline

- Same approved registry/scan/signature policy như main image.
- Non-root + least privilege nếu có thể; tắt unnecessary API token.
- Mount đúng shared volume subpaths; không ghi secrets vào logs.
- Command/scripts nằm trong signed image hoặc approved configuration, không từ nguồn bất định.
- Bounded execution/resources, safe retry và failure visibility.
- Có evidence init imageID/status, không chỉ main container digest.
- Không bỏ PSS Restricted của cả namespace vì một init helper nếu có thiết kế khác.

### 21.3. Kiểm thử

Nếu Pod chỉ có 1 main container B và init container A vulnerable, claim “Pod compliant” là sai với supply-chain controls. Test inventory phải kiểm `spec.initContainers` và `status.initContainerStatuses`.

## 22. Profile `sidecar-verified`: log, proxy, mesh và telemetry

### 22.1. Chia sẻ Pod có nghĩa chia sẻ rủi ro

Sidecar có thể quan sát network traffic, shared process/volume hoặc user data tùy cấu hình. Một exporter logs có thể truy cập PII; một mesh proxy có identity/certificates. Sidecar vẫn phải có image trust, scanning, access controls và patched lifecycle.

### 22.2. Baseline

- Sidecar injection/template do trusted platform quản và version pin theo digest.
- Không thêm `privileged`, `NET_ADMIN` hoặc host networking chỉ vì default vendor examples; nếu cần CNI/iptables setup thì review tách trách nhiệm.
- Hạn volume mounts, certificate private keys và secret reload permissions.
- Resource budgets riêng cho sidecar để tránh app bị OOM/evicted.
- mTLS/trust roots/traffic policy được test thực.
- Network and logging policies nhất quán với data classification.
- Rolling update phải kiểm cả app + injected proxy images.
- Audit image mutation/injection changes và signer/provenance.

### 22.3. Policy drift do auto-injection

Admission mutating webhook có thể inject sidecar sau khi user manifest được CI lint. Kiểm **effective admitted PodSpec** và runtime images; không chỉ rendered Helm chart trước admission.

### 22.4. Khi agent sidecar cần nhiều quyền

Ví dụ kernel-level sensor cần host capabilities có thể không thuộc profile sidecar app. Hãy chọn dedicated platform namespace + DaemonSet profile thay vì cấp Pod tenant quyền host.

## 23. Profile `isolated-build`: CI/BuildKit và untrusted dependencies

### 23.1. CI containers có threat model đặc biệt

Build runner có thể thực thi code từ PR/fork hoặc scripts/compile hooks chưa được tin cậy. Nó có khả năng thấy source, caches, package registries và đôi khi credentials. Vì vậy baseline application không tự bảo vệ pipeline nếu runner còn mount host Docker socket hoặc có permanent registry signer key.

### 23.2. Kiểm soát

- Tách trusted release builds khỏi untrusted PR validation.
- Ephemeral runners/build sandboxes hoặc isolated VM/worker pools theo risk.
- Prefer rootless/build mechanisms khi supported, không gắn `/var/run/docker.sock` host mặc định.
- Read-only source/secret mounts theo nhu cầu, short-lived scoped tokens.
- Untrusted PR không được tiếp cận signing identity hoặc production deployment credentials.
- Dependency mirrors/registries đã duyệt, chống dependency confusion.
- Cache keys và ACL cách ly tenants; không reuse mutable cache từ untrusted build cho protected release.
- SBOM, vulnerability scan và provenance trên final image output.
- Runner OS/kernel/container runtime phải được patch, audit và monitoring riêng.
- Quotas, network egress policies và artifact retention phù hợp.
- Protected workflow/branch review trước promote.

### 23.3. Rootless không phải phép bảo đảm tuyệt đối

Rootless builder giảm một số quyền host nhưng vẫn có quyền đọc source, network và credentials được cung cấp; binary compiler/packages có thể malicious. Đánh giá isolation boundary, kernel vulnerabilities và workspace data handling.

### 23.4. Điều kiện exception

Một build workload thật sự cần privileged (ví dụ nested VM/emulator) nên dùng dedicated isolated build pool với owner, reviewer, trust boundary và expiry, không gắn một flag global cho mọi CI jobs.

## 24. Profile `platform-agent-exception`: bảo vệ sensor có quyền host

### 24.1. Lý do profile đặc biệt

eBPF runtime sensors, network plugins, CSI agents và system monitors đôi khi cần host mounts, kernel capabilities, device sockets hoặc privileged access. Dùng `PSS Restricted` tuyệt đối có thể không chạy; nhưng dùng `PSS Privileged` cho tất cả agents cũng không bảo vệ host.

### 24.2. Bảng kiểm cho exception

| Thành phần | Yêu cầu |
|---|---|
| Namespace | Platform-owned, tách app workloads |
| Image | Approved signed digest, provenance và regular CVE review |
| Host mounts | Chỉ path thực sự cần, read-only nếu được |
| Linux capabilities | Tối thiểu theo vendor/kernel/security review |
| ServiceAccount | Chỉ đọc metadata cần, không list/get secrets toàn cluster |
| Egress | Tới trusted collector/control endpoint đã duyệt |
| Mutation | Chỉ platform release identity được sửa DaemonSet |
| Node coverage | Taints/tolerations/architectures được kiểm độc lập |
| Runtime health | Attach failure, event drops, agent restart/queue metrics |
| Upgrade | Canaries theo kernel/runtime/CRI/cohort |
| Audit | Ai thay agent/config, imageID và security exception |
| Residual risk | Owner, reason, expiry/review cadence, compensating monitoring |

### 24.3. Tránh lấy exception để vô hiệu kiểm soát khác

Một DaemonSet phải privileged để thao tác kernel vẫn phải có signed image, upstream patching, trusted publisher, input validation, RBAC, registry IAM và runtime monitoring độc lập. “System agent” không đồng nghĩa miễn scan SBOM.

### 24.4. Kernel capabilities khác nhau theo nền tảng

Yêu cầu `CAP_BPF`, `CAP_PERFMON`, `CAP_SYS_ADMIN` hoặc privileged có thể tùy kernel/vendor/tool configuration. Đừng copy capability set từ một blog vào toàn fleet; dùng vendor documentation theo version và test trên canary nodes.

## 25. Profile `accelerator-workload`: GPU/ML và device access

### 25.1. Rủi ro đặc thù

GPU workloads có thể cần runtime/device plugin, GPU driver, model artifacts, dataset mounts, kernel modules và access shared accelerators. Image Python/CUDA stack có nhiều dependencies và CVEs; model files có thể chứa untrusted formats hoặc code execution mechanisms.

### 25.2. Baseline

- Approved model-serving/training image, SBOM OS/Python/runtime packages và per-architecture digest.
- Model/data artifacts có provenance/checksum/access controls, tránh auto-deserialize untrusted files.
- GPU access qua device plugin/resource request; không trực tiếp mount `/dev`/`/lib/modules` nếu không có platform approval.
- Node pools có driver/kernel/firmware inventory, patch cadence và sandbox support review.
- Non-root/least privileged Pod nếu driver/runtime tương thích.
- Dataset PVC/object-storage IAM chỉ scope cần, không dùng global cloud key.
- Network segmentation tách registry/model download/data egress.
- GPU capacity, memory/OOM/fair sharing monitoring và tenant isolation.
- Security agents trên GPU nodes được test với drivers/kernel, không bỏ monitoring vì node taints.

### 25.3. Sự khác nhau giữa app và host patch

Rebuild GPU app image có thể vá CUDA user-space/Python dependency, nhưng **không tự vá host GPU driver hoặc Linux kernel**. Platform owner chịu trách nhiệm node/driver lifecycle.

### 25.4. Dữ liệu ML cũng là tài sản bảo mật

Một file model chứa customer-sensitive training data có thể cần retention/encryption/data residency controls. Baseline container không thể chỉ nhìn process UID; phải phân loại dữ liệu và quyền artifacts.
## 26. Profile `windows-platform`: không áp máy móc Linux securityContext

Windows container security khác Linux về process identity, filesystem ACLs, host process isolation và kernel capabilities. Đòi `runAsUser: 10001` hoặc Linux seccomp/capabilities trên Windows Pod là sai ngữ cảnh.

### 26.1. Nguyên tắc điều kiện

- Ghi rõ `spec.os.name: windows` (theo Kubernetes version phù hợp) và node selector/scheduling vào Windows nodes được duyệt.
- Dùng Windows container image/OS version tương thích node và patched base layers.
- Identity theo Windows users/gMSA khi cần domain access; không dùng một tài khoản/domain credential chung.
- Không triển khai Windows HostProcess containers như app mặc định; đây là class node-agent có quyền cao cần security review riêng.
- NetworkPolicy/CNI support, logging, runtime scanning và container isolation có giới hạn khác Linux; xác nhận bằng test trên cluster.
- Secret exposure, registry trust, SBOM/CVE, identity and egress controls vẫn bắt buộc.
- Giữ data/volume ACLs đúng Windows semantics, không copy `fsGroup` solution từ Linux.
- Kiểm node OS/patch level và build compatibility, nhất là Windows base image version yêu cầu phù hợp host.

### 26.2. PSS phải xét OS

Một số Linux-specific PSS fields không áp trên Windows Pods theo phiên bản tiêu chuẩn. Không đánh compliance FAIL vì thiếu seccomp Linux ở Windows nếu profile đã được thiết kế đúng, nhưng phải có **Windows-specific equivalent controls** và documented evidence.

### 26.3. Windows system agents

HostProcess Pods có host-level access và cần trust boundary riêng, RBAC, node patch review và operations owner. Không gọi một Windows HostProcess agent là app-restricted chỉ vì Pod label.

## 27. Profile `untrusted-sandbox`: runtime isolation tăng cường

Một sandboxed workload dùng Kata Containers, gVisor-like sandbox hoặc virtualized runtime (tùy cluster) có thể tăng isolation so với shared-kernel container, nhưng không bảo đảm an toàn tuyệt đối.

### 27.1. Khi cần

- Multi-tenant untrusted code execution.
- SaaS customer-supplied plugins hoặc scripts.
- CI jobs chạy forked/unreviewed code.
- Batch xử lý untrusted media hoặc dữ liệu có attack surface lớn.
- R&D playgrounds có nhu cầu môi trường tách tenant.

### 27.2. Baseline

- `RuntimeClass`/node pool được policy cho phép, không để tenant tự chọn loại bỏ sandbox.
- Pod securityContext, image trust, network/data isolation vẫn tồn tại.
- Isolation của shared host, storage, guest/host syscalls và device access được test theo runtime.
- Hạn CPU/memory/timeouts, xử lý exhausted quota, stuck sandbox cleanup.
- Kết nối Secret/IAM chỉ scope cần, ưu tiên fake/synthetic data.
- Có security telemetry thay thế khi host eBPF không nhìn đầy đủ process bên trong sandbox.
- Quản guest kernel/host runtime vulnerability và update cadence.
- Record runtimeClassName, Node, imageID, tenant identity và sandbox health.

### 27.3. Chứng cứ runtime khác nhau

Một host sensor không thấy mọi syscall trong sandbox guest là limitation, không phải zero malicious events. Đánh dấu NOT COVERED cho signal đó và dùng nguồn audit/app/guest instrumentation khi supported.

## 28. Profile `approved-debug`: quyền debug theo thời gian, không vĩnh viễn

Đôi khi team cần shell troubleshooting, ephemeral container hoặc elevated debug image; không nên gỡ baseline lâu dài.

### 28.1. Mô hình JIT

- Ticket/incident ID, owner, scoped namespace/workload.
- RBAC `pods/exec` và `pods/ephemeralcontainers` chỉ khi cần.
- Approved debug image digest đã scan/được ký.
- Time-bound access/MFA/approval và audit API requests.
- Không in `env`/Secret volumes hoặc copy customer data ra ngoài.
- Giới hạn network/process namespace và filesystem access.
- Ghi command scope hoặc session evidence phù hợp data privacy.
- Thu hồi quyền ngay sau session, review exception expiry.
- Debug container không là cách để vá nóng ứng dụng trong memory/filesystem.

### 28.2. PSS/PSA và ephemeral containers

Ephemeral debug containers vẫn thuộc Pod và chịu relevant admission/security constraints; không giả định có thể tùy ý nâng `privileged` trên Pod Restricted. Nếu cần host-level incident response, thực hiện qua platform-approved node diagnostic workflow riêng.

### 28.3. Đừng dùng debug như production backdoor

Không chừa sshd/debug daemon hoặc tools đọc secrets trong runtime image production “để khi cần”; dùng break-glass có audit và timebox.

## 29. Dev overlay: thực nghiệm có ranh giới

### 29.1. Dev vẫn có baseline tối thiểu

Khi dev cluster có shared network, cloud credentials hoặc internal registry, nó vẫn là attack surface thật. Bắt buộc identity/ownership, non-root app default, no privileged, no secret in image, approved image sources và resource quota.

### 29.2. Phân biệt local sandbox với shared dev

Một developer dùng VM cô lập để thử Docker privileged trong lab có threat boundary khác shared Kubernetes dev. Hệ thống policy phải ghi environment class đúng: `local-isolated-lab` với thời hạn/resource/cleanup và `shared-dev` với enforce floor.

### 29.3. Tính linh hoạt có kiểm soát

Một số image thử nghiệm chưa ký có thể được phép trong **registry sandbox và namespace riêng không có production access**, nhưng phải có explicit CI/policy exception và expiry. Không đưa artifact đó thẳng staging/prod hoặc chia sẻ node host-level với workload nhạy cảm.

### 29.4. Exit criteria

Trước khi merge protected branch, image phải được build từ trusted inputs, scan, test securityContext và không có hardcoded credentials. “Dev PASS” không đủ promote nếu staging/prod overlays yêu cầu signing/provenance.

## 30. Test/CI overlay: kiểm tiêu cực để policy có ý nghĩa

### 30.1. Bảo vệ pipeline

- Isolate test runners, input sources, registry credentials, caches.
- No production cloud keys in fork PR jobs.
- Test fixtures không chứa actual customer data/secrets.
- Allowed image registries và runtime permission checks.
- Staged policy outputs: FAIL on critical violations, WARN on non-blocking policy debt.
- Logs/artifacts có redaction, retention và access scope.
- Security scanner failure/empty inventory phải được báo ERROR/UNKNOWN, không coi là zero vulnerabilities.

### 30.2. Negative tests quan trọng

- App privileged → DENY.
- HostPath `/var/run/docker.sock` → DENY.
- Image không có digest trong controlled release path → FAIL.
- ServiceAccount cluster-admin tự gán → FAIL RBAC review.
- Container log có fake token fixture → REDACTION FAIL.
- Image unsigned trong production-equivalent CI gate → DENY.
- NetworkPolicy default-deny không có allow dependency → connectivity test FAIL, sửa allow cụ thể.
- Agent special exception không đúng namespace/owner → DENY.

### 30.3. Phân biệt policy unit tests với cluster effects

Test YAML schema/OPA fixtures không chứng minh CNI thực enforce network, Pod thực chạy non-root hoặc image ký được pull. Bổ sung safe integration tests trong staging nodes khi cần.

## 31. Staging overlay: giống production nhưng không mang rủi ro dữ liệu

### 31.1. Các yếu tố phải tương đồng

- PSS namespace labels/policy versions.
- Admission image signer/provenance requirements và registry paths.
- Workload ServiceAccount/RBAC shape.
- NetworkPolicies/mTLS/Ingress/Egress cơ bản.
- Secret delivery interface, rotation semantics và token lifetime.
- Resource quotas/PodDisruptionBudgets, scheduler constraints.
- Node OS/architecture/runtimeClass/CSI/CNI compatibility.
- Sidecar injection và effective PodSpec.
- Detection/alert routing tới staging validation channel.
- Patch/runbook rollback mechanisms và GitOps source-of-truth.

### 31.2. Các yếu tố không nên “parity” máy móc

Không sao chép production passwords, customer data hay production signing keys vào staging. Tạo non-prod secrets và synthetic/sanitized test datasets, giữ hợp đồng API và quyền tương đương về cấu trúc.

### 31.3. Exit gates trước prod

Security policy positive/negative tests PASS, signed digest/scanner/SBOM present, canary non-root/FS/egress/probe tests PASS, workload owner sign-off, incident runbook/capacity đã được thử. Nếu staging bypass policy thì không được gọi “production-like security test”.
## 32. Production overlay: bảo đảm tính liên tục khi enforce

### 32.1. Những yêu cầu tăng cường

- Image release bằng exact digest đã scan, ký và verified provenance.
- Namespace PSS `enforce` phù hợp profile, policy bổ sung cho control ngoài PSS.
- Secrets/workload identity tối thiểu, audited rotation.
- Egress/network segmentation và application auth/mTLS khi cần.
- High-risk runtime detections và alert ownership rõ.
- No unreviewed critical findings theo risk/advisory policy.
- Continuous inventory actual Pods/containers + imageIDs + node class.
- Production change approvals/separation of duties và break-glass path có thời hạn.
- Canary/staged rollout, SLO/availability budgets, rollback không quay về vulnerable image.
- Evidence retention/data residency và backup/restore procedures theo classification.

### 32.2. Prod enforcement không tự làm ứng dụng khỏe

Nếu chính sách deny Pod mới vì không có seccomp, Deployment có thể kẹt, còn old Pods vẫn serve. Cần CI/staging gates để phát hiện trước, readiness monitors và exception workflow chứ không chỉ bật enforce rồi coi nhiệm vụ hoàn tất.

### 32.3. Chống security regression do rollback

Một rollback Pod template/Helm chart có thể khôi phục root, unsigned digest, privileged hoặc NetworkPolicy permissive. Các release gates phải kiểm **cả revision cũ** với policy và vulnerability intelligence hiện hành trước khi cho rollback.

### 32.4. Không nhập nhằng compliance với authorization

Một application Pod không mount token vẫn có thể gọi external cloud API qua host/node credentials nếu kiến trúc sai. Kiểm end-to-end identities, token scopes và metadata endpoints, không chỉ một field YAML.

## 33. Risk overlay: internet-facing, dữ liệu mật, regulated và multi-tenant

### 33.1. Public API overlay

- Internet request threat model, validation, authentication, authorization và rate-limits.
- Ingress allowlist/gateway protection theo service design.
- Hardened image/patch SLA, runtime detection/triage cao hơn.
- Egress nhỏ theo dependency; no cloud metadata token exposure.
- Secrets limited to required app path, rotation readiness.
- Incident/rollback plan có capacity và mitigation cho exploited CVEs.

### 33.2. Confidential data overlay

- Workload identity có quyền theo resource/data set cụ thể.
- Encryption in transit/at rest và key ownership.
- No raw PII/secrets in container args, logs, traces, SBOM hoặc CI output.
- Egress và data exfiltration monitoring phù hợp privacy policy.
- PVC/object store permissions, retention và deletion workflows.
- Signed release + evidence access kiểm soát.

### 33.3. Multi-tenant overlay

- Separate namespaces, ServiceAccounts, network policies hoặc clusters/sandboxes theo threat model.
- Không cho tenants thay privileged DaemonSets, CNI, CSI hoặc node configuration.
- Pod Security enforcement và admission bound to tenant identity.
- Quota/capacity limits để chống noisy-neighbor DoS.
- Cross-tenant Secret/PVC/network isolation được test bằng negative tests.
- Runtime alerts giúp phát hiện cross-boundary attempts.

### 33.4. Compliance-specific overlay

Tùy nghĩa vụ pháp luật/hợp đồng, có thể cần evidence retention, separation of duties, data residency, regulated change approvals và periodic assessment. **Không tự nhận PSS Restricted là đủ để đạt PCI DSS, HIPAA hoặc chuẩn nào khác.** Map controls tới yêu cầu thực và người review.

## 34. Ma trận phối hợp workload × environment × overlay

| Workload | Dev | Test/CI | Staging | Production |
|---|---|---|---|---|
| Web API | Restricted-default, synthetic credentials | Admission/secret/network negative tests | Full prod-like manifest + mTLS tests | Restricted enforce + signed digest + public/confidential overlays |
| Batch/Job | Non-root, bounded resources | Idempotency, no prod secrets | Input/output + CronJob simulation | Approved image, scoped data IAM, jobTemplate evidence |
| Stateful | Safe volume owner/access | Schema/backup simulation | Production-like CSI/PVC/cluster | Stateful rollout, backup/restore tested, owner review |
| Init/sidecar | Inspect effective PodSpec | Check injected images and privileges | Test startup and mutation | Signed/pinned, min permissions, patch all containers |
| CI builder | Isolated dev experimentation | Ephemeral isolation, no signing on untrusted PR | Protected release build dry-run | No arbitrary CI jobs on production app cluster |
| Node sensor | Platform sandbox separate | Kernel/CRI attach tests | Canary node cohorts | Strict approved privileged exception + independent inventory |
| GPU | Device allocation without host mount | Model/SBOM/data leak tests | Driver/platform matching | Dedicated node tier, model identity and patch cadence |
| Windows | OS-appropriate controls | Windows specific security tests | Node/image compatibility | Separate Windows profile + host patch evidence |
| Untrusted sandbox | Isolated pool | Sandbox boundary testing | Platform safety test | Admission mandated RuntimeClass for in-scope jobs |

**Quan trọng:** Mỗi ô mô tả hướng triển khai, không phải một chính sách đầy đủ. Các quy định trong universal baseline vẫn tiếp tục áp dụng và risk overlays có thể mạnh hơn.

### 34.1. Kỳ vọng thực thi

Mỗi ô phải map đến control IDs và policy/test. Ví dụ production API: `U-01..U-12`, `L-01..L-08`, `I-01..I-10`, `N-01..N-03`, `P-01..P-04`. Những ID dưới đây là **mã nội bộ minh họa**, không phải chuẩn Kubernetes.

### 34.2. Tránh ma trận vô hạn

Không tạo một profile cho mọi image riêng lẻ. Dùng workload class + risk overlays và những exception thật sự có kiểm soát; đo số ngoại lệ như dấu hiệu baseline còn chưa thực tế.

## 35. Định nghĩa control catalog có thể máy kiểm

### 35.1. Ví dụ dữ liệu policy catalog

```yaml
# Governance metadata only, KHÔNG phải Kyverno/Gatekeeper/K8s schema.
catalog_version: "1.0"
controls:
  - id: L-01
    name: linux-non-root
    applies_when: os_is_linux_and_type_is_application
    severity: high
    requirement: must
    evidence:
      - pod_security_context
      - runtime_uid_test
    enforcement:
      - ci_manifest
      - cluster_admission
    owner: platform-security
    exception_policy: narrow_approval_with_expiry
  - id: I-03
    name: approved-immutable-image
    applies_when: environment_is_staging_or_production
    severity: critical
    requirement: must
    evidence:
      - rendered_manifest_digest
      - signature_subject_digest
      - actual_runtime_image_id
    owner: build-security
  - id: R-02
    name: monitor-actual-deployed-image
    applies_when: environment_is_production
    severity: high
    requirement: must
    evidence:
      - pod_uid_node_image_id
      - registry_index_platform_mapping
    owner: runtime-security
```

### 35.2. Control field semantics

- `applies_when` phải map tới inventory/approved classification.
- `requirement` không được tự trở thành optional vì scanner không có tool.
- `evidence` chỉ rõ data source/acceptance criteria.
- `enforcement` phân biệt prevent (CI/admission) và detect (runtime).
- `owner` nhận remediation và triage.
- `severity` dùng ưu tiên, không thay business threat model.
- `exception_policy` có approved scope, expiration, compensating controls.

### 35.3. Tránh config giả thành hướng dẫn deploy

Các policy examples trong chương thường dùng YAML **mô phỏng**. Chỉ Kubernetes objects có `apiVersion/kind/spec` hợp lệ mới có thể apply sau khi thay placeholders và review, còn policy catalogs phải được chuyển sang tool-specific schema đúng version.

## 36. Đưa baseline vào CI/CD như release gate

### 36.1. Các giai đoạn

```mermaid
flowchart LR
    Inventory["Approved workload classification"]
    Source["Dockerfile and lockfile checks"]
    Build["Protected build -> immutable digest"]
    SCA["SBOM, CVE scan, provenance and signature"]
    Render["Helm/Kustomize rendered manifest"]
    Policy["Schema + profile-specific policy tests"]
    Staging["Staging admission/runtime/network smoke"]
    Release["Protected release/canary"]
    Runtime["Actual Pod identity and drift monitoring"]
    Inventory --> Source --> Build --> SCA --> Render --> Policy --> Staging --> Release --> Runtime
    Policy -->|Fail| Source
    Runtime -->|Regression| Source
```

### 36.2. Gate definitions

- **FAIL:** known critical missing control without valid exception.
- **HOLD:** unknown platform/owner, scanner error, missing signature or runtime unable to prove.
- **WARN:** monitored future requirement with deadline and owner.
- **PASS:** all applicable MUST controls verified, no invalid suppressions.
- **EXCEPTION_ACCEPTED:** controlled violation within review window; report separately.

### 36.3. Test bằng fixtures, không bằng exploit

Thay input manifests để tạo violation như `privileged:true`, `hostPath`, unsigned dummy digest hoặc missing resources. Dùng policy test/dry-run sandbox, không triển khai Pod exploit thực để “xem hệ thống có chặn”.

### 36.4. Không chỉ test source manifest

Mutating webhooks/sidecar injections/Helm templates có thể thay PodSpec. Kiểm rendered manifests, admission output và runtime effective state, nhất là khi plugin upgrade.

## 37. Admission, runtime và continuous compliance khác nhau

### 37.1. Trên đường đi của một policy

```text
Source YAML / Dockerfile
  -> CI lint / SCA / SBOM / signature
  -> Rendered deployment artifacts
  -> Kubernetes authorization + admission
  -> Kubelet / CRI starts container
  -> Effective securityContext + Pod UID/imageID
  -> Runtime telemetry and drift checks
  -> Evidence / exception / remediation workflow
```

### 37.2. Admission PASS không đồng nghĩa runtime PASS

Một Pod được admission chấp nhận có thể PullBackOff, Pending, CrashLoop, hoặc runtime imageID không khớp OCI index/manifest theo architecture. Sau một policy update, old Pods có thể còn vi phạm; cần kiểm đủ lifecycle.

### 37.3. Continuous compliance phải có identity

Dùng Pod UID, namespace, workload owner, container name, node, actual imageID, policy version và timestamp. Names/labels có thể bị tái sử dụng hoặc sửa, nên không tự chứng minh Pod version nếu chỉ thấy `name=api`.

### 37.4. Tách control failure khỏi test setup failure

Nếu admission engine không cài hoặc API quyền bị deny, fixture không được thực thi; ghi `TEST_SETUP_FAIL` hoặc `UNKNOWN`, không gán PASS/FAIL sai cho baseline.

## 38. Đo tiến độ baseline bằng dữ liệu có mẫu số đúng

### 38.1. Metric definitions

- `in_scope_workloads`: workloads theo approved inventory.
- `verified_compliant_workloads`: có evidence đạt các applicable MUST controls.
- `noncompliant_workloads`: có violations thực.
- `exception_accepted_workloads`: violations được duyệt có hạn.
- `unknown_workloads`: thiếu inventory/evidence/coverage.
- `baseline_policy_version_coverage`: % workloads được test với policy version hiện hành.
- `critical_exception_expiring_soon`: exceptions gần hết hạn.
- `denied_pod_requests`: API requests bị policy chặn theo type.
- `actual_image_id_unknown`: active containers thiếu image identity confirmation.

Các tên ở đây là **metric design placeholders**, không phải Kubernetes/Prometheus counters có sẵn.

### 38.2. Cách tính coverage

Nếu 100 workloads in scope, 70 verified compliant, 10 noncompliant, 8 accepted exceptions và 12 unknown:

\[
\text{Verified compliance rate} = \frac{70}{100}=70\%
\]

Không tự nói “78% compliant” vì 8 exceptions đã được duyệt; có thể báo riêng **78% controlled/approved state** nếu policy định nghĩa rõ, nhưng không biến exception thành đạt yêu cầu.

### 38.3. Không dùng ready/desired làm bảo mật

DaemonSet sensor desired count có thể bỏ nodes vì selector; deployment replicas Ready không nói container signed/CVE status. Cần mẫu số inventory độc lập, tách OS/architecture/tenants và test evidence.

### 38.4. Coverage theo cohorts

Báo riêng public API, confidential data, Windows, GPU, sandbox, short-lived Jobs, system agents và mỗi môi trường; một aggregate cao có thể che 100% GPU nodes thiếu monitoring.
## 39. Quản trị ngoại lệ: không để một Pod đặc quyền kéo sập chuẩn

Một hệ thống có baseline tốt vẫn cần exception path cho workload không tương thích, nhưng ngoại lệ phải **nhỏ nhất theo phạm vi và thời gian**, được cấp bởi người có thẩm quyền, và có kế hoạch loại bỏ.

### 39.1. Trường tối thiểu

```yaml
# Governance exception record minh họa, KHÔNG phải Kubernetes object.
exception_id: SEC-BASELINE-EX-001
control_id: L-01
requested_by: platform-agent-team
approved_by: security-risk-owner
workload_type: node-security-agent
namespace: platform-security
cluster: staging-cluster-a
environment: staging
subject_image_digest: sha256:<approved-agent-digest>
reason: vendor_agent_requires_host_instrumentation
alternatives_reviewed:
  - rootless_agent_mode
  - dedicated_node_pool
risk: host_level_access_if_agent_compromised
compensating_controls:
  - signer_and_provenance_verification
  - limited_serviceaccount_read_permissions
  - restricted_egress
  - dedicated_namespace
  - node_agent_runtime_health_alert
owner: platform-security
expires_at: "2027-01-31T00:00:00Z"
review_on:
  - vendor_release
  - kernel_upgrade
  - incident
remediation_target: remove_unneeded_capabilities
status: APPROVED
```

Các giá trị là dữ liệu ví dụ; digest placeholder không phải SHA hợp lệ. “APPROVED” trong record giả này không tự kích hoạt admission engine; cần workflow/policy system thực.

### 39.2. Những ngoại lệ nên bị từ chối

- Không có owner, reason hoặc expiry.
- `namespace=*`/`cluster=*` cho privileged workload.
- Tắt scanning/verification toàn registry vì một false positive.
- Cho phép mọi image chỉ vì nằm trong repository “trusted”.
- Xin hostPath để app truy cập Docker socket vì chưa cấu hình builder.
- Tăng RBAC lên cluster-admin để sửa lỗi `Forbidden` mà chưa tìm root cause.
- Exception cho critical exploited CVE không có mitigation và review.

### 39.3. Phê duyệt không bằng remediation

Một accepted exception vẫn là residual risk cần theo dõi. Dashboard có thể có “approved controls” nhưng không cộng exceptions vào fully compliant workloads.

### 39.4. Chống exception lan truyền

Khi image digest hoặc workload owner thay đổi, xem lại scope; đừng tự động mang exception A sang image B hoặc namespace khác. Trigger reassessment nếu Kubernetes/PSS version, kernel, CVE intelligence hoặc data sensitivity đổi.

## 40. Chính sách phát hành baseline và thay đổi không gây outage

### 40.1. Baseline cũng cần release engineering

Một rule mới `readOnlyRootFilesystem=true` có thể làm ứng dụng ghi `/tmp` bị crash; enforce tức thì trên production là rủi ro availability. Giải pháp là test compatibility, chuẩn hóa writable paths và phased rollout.

### 40.2. Chu trình đề xuất

1. Draft control ID, threat model, applicable workload profiles, platform constraints.
2. Viết positive/negative test fixtures và acceptance criteria.
3. CI lint/policy unit tests với current and proposed versions.
4. Staging canary theo OS/runtime/image architectures và sidecars.
5. Đo would-be denials ở warn/audit chế độ khi có thể.
6. Thông báo owners, lập remediation tickets và exception review.
7. Enforce theo namespace cohorts, có stop conditions.
8. Quan sát controller scheduling, Pod admission errors, data-plane SLO.
9. Verify actual PodSpecs và runtime image identity, không chỉ policy acceptance.
10. Ghi policy version, change history, rollback runbook và review date.

### 40.3. Security rollback cũng phải xét current CVE/policy

Nếu rule mới gây outage, không tự revert toàn bộ security controls hoặc deploy image old vulnerable. Có thể rollback một policy change theo approved exception route trong khi giữ image signature/least-privilege controls quan trọng; đánh giá residual risk.

### 40.4. Alert khi policy backend không khỏe

Một admission webhook fail-open có thể cho cấu hình sai lọt qua; fail-closed có thể chặn Pod scheduling khi outage. Cần health/SLO, canary policy requests, fallback/rollback owner và audit; đừng suy mọi cluster giống nhau.

## 41. Security baseline gắn với patching, vulnerability SLA và incident lifecycle

### 41.1. Image compliant hôm qua có thể không compliant hôm nay

Scanner DB/advisories mới có thể đưa finding vào **digest đã triển khai mà không đổi bytes**. Phải re-scan deployed digest theo lịch và map findings tới workload owner/Pod UIDs.

### 41.2. Vulnerability decision workflow

1. Tìm affected package, vendor/distro fixed version và exploitability.
2. Liên kết SBOM/scanner finding tới image digest, index/child variant.
3. Xác định workloads actual đang chạy image đó, không chỉ tags trong registry.
4. Chọn patch priority theo exposure/data/privileges.
5. Sửa base digest/dependency lock, protected rebuild.
6. Scan/SBOM/signature/provenance exact new digest.
7. Stage canary, test functional securityContext/health.
8. GitOps deploy approved digest theo workload.
9. Verify last vulnerable Pod ngừng hoạt động, CronJob templates/sidecars mới.
10. Đóng ticket có evidence hoặc timeboxed exception.

### 41.3. “Zero CVEs” không phải target tuyệt đối

Vendors có thể chưa phát hành fix; false positives/coverage gaps tồn tại. Baseline nên yêu cầu triage, remediation deadline, exception và mitigation thay vì giả số 0 findings bằng cách disable scanner.

### 41.4. Runtime incident

Khi runtime detector thấy container escape attempt/secret exfiltration, ứng phó cần RBAC/IAM/NetworkPolicy/host integrity review; patch image là một phần. Không phá forensic evidence khi xóa Pod bừa bãi.

## 42. Audit, data governance và bằng chứng kiểm toán

### 42.1. Evidence theo từng control

| Control | Evidence đáng tin | Điều không đủ |
|---|---|---|
| Image pin/signature | OCI digest + verification output | Tag tên `stable` |
| CVE management | Scanner findings/DB timestamp, SBOM | “CI xanh” không có report |
| Non-root | Effective securityContext + runtime test khi cần | Một label `secure=true` |
| No privileged/host access | Full PodSpec/effective runtime | Chỉ check app container và bỏ init |
| RBAC least privilege | RoleBindings/ServiceAccount review, tests | ServiceAccount có tên `limited` |
| Egress isolation | NetworkPolicy + connectivity tests/CNI evidence | YAML default-deny chưa apply |
| Secrets | Delivery/rotation audit, redaction test | In Secret object dưới tên “encrypted” |
| Runtime detection | Synthetic event → alert chain | DaemonSet Pod Ready |
| Exception | Approval/expiry/controls/owner | Slack “tạm cho phép” không hồ sơ |
| Patch closure | Actual Pod imageID + health + no affected instances | Registry image B đã build |

### 42.2. Nguyên tắc lưu trữ

Chỉ lưu metadata cần để chứng minh requirement; phân loại evidence theo privacy, encryption, access logging và retention. Không upload live tokens, Secret values, customer payloads hoặc full unredacted traces vào ticket quản trị.

### 42.3. Bằng chứng phải có thời điểm và phiên bản

Một policy PASS năm trước không đảm bảo PASS sau nâng Kubernetes hoặc webhook. Ghi UTC time, control catalog version, test tool version, environment/platform, image digest và reviewer.

### 42.4. Phân biệt compliance audit và incident evidence

Audit định kỳ có sampling/cohorts; incident cần chain-of-custody, immutable references và truy cập hạn chế. Không dùng một ticket compliance làm kho dump mọi dữ liệu pháp chứng.

## 43. Troubleshooting: phân biệt chính sách sai, workload sai và thiếu chứng cứ

| Triệu chứng | Giả thuyết | Cách xác minh |
|---|---|---|
| Pod bị PSA deny | SecurityContext/PSS vi phạm | PodSpec, namespace labels, warning/audit |
| Rootless app crash | Filesystem/UID permissions | Writable paths, image USER, PVC ownership |
| ReadOnlyRootFilesystem làm app lỗi | Ghi cache/temp trực tiếp vào rootfs | App logs sanitized, scratch/PVC mounts |
| Container không pull image | Signature/registry IAM/TLS/digest | Admission/audit, registry artifact, Pod events |
| Image signature valid nhưng CVE critical | Integrity != vulnerability | Scanner/advisory, patch plan |
| Policy báo PASS nhưng Pod chạy root | Chỉ kiểm YAML trước mutation hoặc rule thiếu | Effective admitted PodSpec, runtime UID tests |
| Staging PASS, prod DENY | Policy/version/signer khác | Namespace labels, webhook version, GitOps diff |
| NetworkPolicy có mà egress vẫn rộng | CNI không enforce, allow rule khác | Connectivity tests, full policy set |
| Default-deny làm DNS fail | Chưa có DNS allow | DNS egress path, cluster DNS namespace |
| API app `Forbidden` | RBAC quá hẹp hoặc token không mount | ServiceAccount role review, expected API usage |
| Kube API access tự nhiên có | Token mount mặc định/identity scope | Effective automount, RBAC |
| Secrets lộ qua logs | App/debug/CI logging chưa redact | Synthetic token fixture, logs policy |
| Init Pod fails | Init image/UID/volume permissions | initContainerStatuses, events |
| Sidecar có UID/root khác app | Injection template/vendor version | Effective PodSpec, per-container images |
| Agent không chạy dưới Restricted | Workload host-level cần class riêng | Namespace/trust tier/vendor min permissions |
| CI builder cần host Docker socket | Build architecture thiếu isolation | Rootless/isolated builder design |
| GPU nodes không có sensor | DaemonSet selector/taint/kernel mismatch | Independent node inventory, canary |
| Windows container không có seccomp | Linux-only control không applicable | `spec.os.name`/Windows profile |
| Runtime imageID không giống index digest | Child platform manifest | OCI mapping, node architecture |
| Policy exception không hết hạn | Workflow/clock/expiry kiểm sai | Exception service, alerts, audit |
| “100% Ready” nhưng monitor gap | Inventory denominator sai | All in-scope nodes/Pods + canary |
| Re-scan hiện CVE mới | Advisory DB mới | Exact deployed digest + current vendor status |
| GitOps khôi phục privileged Pod | Source-of-truth/overlay drift | Commit/manifest diff, admission audit |
| Policy rejects everything khi webhook down | Availability/failurePolicy | Webhook health, failure semantics |
| Admission policy cho A nhưng A vẫn active | Existing Pods không reevaluated | Runtime inventory, controlled rollout |
| CI report missing | Scanner/formatter/setup fail | Job logs/schema, mark UNKNOWN/FAIL |

### 43.1. Runbook 8 bước

1. Chọn đúng workload/profile/environment và control ID.
2. Xác minh classification owner/inventory, policy version.
3. Kiểm source and rendered manifest, image digest and SBOM.
4. Kiểm namespace PSS labels, admission policy và mutation output.
5. Kiểm actual Pod status, UID, Node, container imageID, runtime securityContext.
6. Kiểm policy-specific behavior: egress, API RBAC, UID/fs, redaction.
7. Xác định lỗi control, setup hoặc not applicable; ghi evidence.
8. Sửa đúng tầng, chạy lại positive/negative tests và cập nhật exception/closure.

### 43.2. Không sửa lỗi bằng “bật mọi quyền”

Đổi `privileged:true` hay grant `cluster-admin` có thể làm app chạy nhưng mở lỗ hổng lớn. Dùng root-cause analysis và external approval trước khi exception, kể cả staging.
## 44. Case study 1 — “Để sensor chạy được” đã nới toàn namespace app

**Bối cảnh:** Platform thêm một eBPF monitoring DaemonSet cần host access. Agent bị PSA Restricted từ chối ở namespace `payments-production`. Nhóm vận hành đổi label namespace sang `privileged`; agent chạy thành công, nhưng toàn bộ ứng dụng cùng namespace cũng không còn được PSS Restricted enforce.

### 44.1. Sai ở đâu?

Giải quyết nhu cầu đặc quyền của **một workload hệ thống** bằng cách hạ baseline của **mọi ứng dụng**, mở đường tạo privileged Pods/hostPath ngoài ý định. Image của agent có chữ ký cũng không giảm blast radius do app tenants được quyền tạo Pod nguy hiểm hơn.

### 44.2. Hướng sửa

1. Khôi phục namespace app theo Restricted sau khi kiểm compatibility.
2. Chuyển monitoring agent sang platform-owned namespace riêng.
3. Tách RBAC: app team không được sửa privileged DaemonSet.
4. Phê duyệt agent capability/host mount tối thiểu theo kernel/vendor.
5. Áp signed image/SBOM/scanner/provenance và egress allowlist cho agent.
6. Thiết kế admission cho system namespace với rules cụ thể, không chỉ PSA Privileged.
7. Test agent attach/event coverage và app PSS negative test.
8. Audit các privileged Pods được tạo trong khoảng policy bị hạ, xử lý tồn đọng.
9. Ghi exception owner/expiry và kế hoạch loại bỏ quyền thừa.
10. Sau fix, kiểm independent node inventory để phát hiện agent missing trên GPU nodes.

### 44.3. PASS và bằng chứng

App namespace có Restricted enforce, test privileged app Pod DENY; agent ở riêng system namespace, image/host permissions được review, telemetry canary PASS, không có unapproved app privileged instances.

## 45. Case study 2 — Staging xanh, production từ chối Pod vì token và root filesystem

**Bối cảnh:** Staging không có PSA enforce và dùng image debug root với filesystem writable. Prod áp Restricted, thêm rule `readOnlyRootFilesystem` và mặc định tắt automount token. App cần ghi cache ở `/var/tmp` và code lén gọi Kubernetes API để lấy ConfigMap.

### 45.1. Điều gì xảy ra?

Pod có thể bị admission deny vì securityContext không phù hợp, hoặc start thành công nhưng crash do không ghi cache/không có token; deployment bị stalled. Dev team đề nghị bật root và token mặc định để service chạy.

### 45.2. Root cause

- Staging security parity thấp hơn production.
- App có dependency ẩn vào filesystem và Kubernetes API.
- Baseline chưa được test về hành vi app thực tế.
- Không có dedicated ServiceAccount permission review.

### 45.3. Khắc phục có kiểm chứng

1. Chỉnh image chạy non-root, fixed UID và writable `emptyDir` mount cho cache.
2. Nếu thật sự cần Kubernetes API, cấp scoped SA với `get` đúng ConfigMap; nếu không cần, loại dependency.
3. Giữ drop ALL/no escalation/seccomp và tránh privileged.
4. Cập nhật staging policies tương đồng production.
5. Chạy admission dry-run và runtime smoke/negative RBAC tests.
6. Định nghĩa startup/readiness probes và log output không lộ token.
7. Canary prod dưới change plan, kiểm imageID/readiness/error rates.
8. Review baseline để đưa writable path guidelines vào reference manifest.

### 45.4. Bài học

Policy tốt có thể làm lộ technical debt. Cách sửa là làm ứng dụng tương thích chuẩn hoặc exception nhỏ có hạn, **không nới root/SA cho mọi workload**.

## 46. Case study 3 — CI builder giữ secret, artifact ký vẫn có rủi ro

**Bối cảnh:** Một pipeline dùng shared self-hosted runner, mount `/var/run/docker.sock` và registry production credential vào mọi PR builds. PR của đối tác tải script từ Internet và in token vào logs. Release image được ký sau đó.

### 46.1. Vì sao signature không đủ?

Chữ ký gắn identity/digest; nếu builder/credentials bị lộ, attacker có thể publish artifacts hoặc truy cập registry trong phạm vi token. Signed artifact không chứng minh build isolation hay absence of secrets.

### 46.2. Response

1. Tạm dừng/untrust affected runner và preserve logs/evidence có giới hạn.
2. Rotate/revoke token/keys hoặc workload identities bị ảnh hưởng.
3. Audit registry uploads, signer identity và CI release history.
4. Tách untrusted PR validation khỏi protected release builders.
5. Dùng isolated ephemeral runner/rootless hoặc VM sandbox có quyền tối thiểu.
6. Chặn Docker socket mount mặc định cho untrusted workloads.
7. Sử dụng short-lived scoped registry identity, release signer chỉ trong protected workflow.
8. Kiểm secret scans Dockerfile/layers/build logs và test redaction với fake tokens.
9. Rebuild/re-sign impacted artifacts từ trusted source/builder theo incident assessment.
10. Cập nhật universal/control matrix và policy negative tests.

### 46.3. Bài học

CI builder là một loại workload **có trust boundary riêng**; baseline application chỉ giải quyết một phần rủi ro.

## 47. Case study 4 — Main app compliant nhưng injected sidecar còn CVE

**Bối cảnh:** `orders-api` ở prod chạy non-root, signed digest B, Restricted PSS PASS. Service mesh tự inject proxy sidecar image `proxy:A` có critical CVE mới. CI chỉ scan app image, dashboard báo 100% compliant.

### 47.1. Khoảng trống

- Mutating webhook thêm container sau khi YAML được lint.
- Scanner inventory không bao phủ sidecar image.
- Pod có nhiều image digests và mỗi image có CVE state riêng.
- Proxy có quyền đọc/cập nhật mTLS certificates, ảnh hưởng request confidentiality.
- Một số CronJob templates sử dụng sidecar injection version khác app deployments.

### 47.2. Giải pháp

1. Inventory effective admitted PodSpec, mọi `spec.containers/initContainers`.
2. Map imageID từng container tới OCI artifact/scanner.
3. Xác nhận mesh controller/injector config và signed proxy digest B'.
4. Patch/redeploy theo platform owner, kiểm mesh mTLS/cert rotation.
5. Chạy canary, monitoring packet/request behavior, SLO và security alerts.
6. Kiểm init sidecar/ephemeral debug images nếu có.
7. Cập nhật CI policy render+admission integration và continuous runtime inventory.
8. Không đóng CVE chỉ vì app container B đã sạch.

### 47.3. PASS

Tất cả affected proxy sidecars trong Pod scope chạy image patched, current scanner/manifest evidence và traffic/cert health đạt; injector/future Pods được sửa.

## 48. Case study 5 — GPU/Windows nodes bị bỏ qua trong báo cáo “100% coverage”

**Bối cảnh:** Công ty có 80 Linux nodes phổ thông, 10 GPU Linux nodes và 8 Windows nodes. Security DaemonSet hiện trên 80 Linux nodes phổ thông; dashboard hiển thị `desired=ready=80` rồi gọi “100% monitored”. GPU pool có taint không được toleration và Windows nodes không chạy Linux eBPF agent.

### 48.1. Hai vấn đề khác nhau

- **GPU Linux nodes:** Agent có thể hỗ trợ nhưng bị scheduler bỏ qua; cần check taints, affinity, vendor/kernel compatibility và telemetry canary.
- **Windows nodes:** Linux eBPF agent có thể không áp dụng; cần Windows-specific telemetry, HostProcess security review hoặc platform agent khác có khả năng phù hợp.

### 48.2. Khắc phục

1. Lấy inventory Node độc lập từ cluster/provider, phân OS/architecture/instance classes.
2. Định nghĩa in-scope detection capability theo từng cohort, không tự nhận agent hỗ trợ mọi OS.
3. Đối chiếu DaemonSet selectors/tolerations và Pod placement.
4. Chạy safe canary detection trên GPU nodes sau compatibility test.
5. Chọn Windows telemetry controls và test expected Windows process/security signals.
6. Giữ registry/identity/network/image baselines xuyên OS dù Linux-only controls là NOT APPLICABLE.
7. Ghi coverage gaps, compensating controls, owner và timeline.
8. Báo riêng **deployment coverage**, **event visibility** và **detection delivery**.

### 48.3. Số học

Có 98 nodes tổng, nếu toàn bộ đều in-scope nhưng mới chứng minh agent trên 80 Linux general nodes, chỉ có 80/98 ≈ **81,6% presence theo inventory**, không phải 100%; nếu Windows được quản bởi sensor khác, báo các metrics riêng theo signal/OS.

### 48.4. Bài học

Một baseline không thể chỉ đưa Linux controls vào mọi hàng của bảng rồi đánh Windows FAIL/ignored. Governance phải có **conditional applicability và evidence** rõ.







## 49. Lab A — Phân loại workload và chọn profile đúng

> **Loại:** offline tabletop. Không tạo/sửa cluster resources.

### 49.1. Dataset giả lập

| ID | Loại | Môi trường | OS | Dữ liệu/đặc tính |
|---|---|---|---|---|
| W1 | Public API | Production | Linux | PII, Internet, không dùng Kubernetes API |
| W2 | ETL CronJob | Staging | Linux | Synthetic data, PVC output |
| W3 | eBPF node sensor | Production | Linux | Host access, telemetry metadata |
| W4 | Fork PR builder | CI | Linux | Untrusted code, build artifacts |
| W5 | GPU model inference | Production | Linux | Confidential model, GPU device |
| W6 | Business app | Production | Windows | Domain identity |
| W7 | DB StatefulSet | Production | Linux | PVC, replication |
| W8 | Mesh proxy sidecar | Production | Linux | Certificate handling |

### 49.2. Bài tập

1. Chọn default profile cho mỗi hàng.
2. Đặt các overlays theo environment, public exposure, data sensitivity.
3. Phân loại Linux-only controls nào NOT APPLICABLE cho W6.
4. Với W3, giới hạn namespace/permissions của exception thay vì cho app namespace privileged.
5. Với W4, xác định vì sao signing credentials không được đưa vào untrusted fork PR build.
6. W5 cần thêm những checks gì ngoài non-root và image scan?
7. W7 cần kiểm nào về writable volume và data restoration?
8. W8 nằm trong Pod W1, vì sao vẫn phải scan image riêng?
9. Chọn owner cho từng profile và evidence source tối thiểu.
10. Nêu một tình huống **UNKNOWN** và vì sao không tính compliant.

### 49.3. Đáp án mẫu

W1 `app-restricted + prod + public + confidential`; W2 `batch-restricted + staging`; W3 `platform-agent-exception + prod`; W4 `isolated-build + CI`; W5 `accelerator-workload + prod + confidential`; W6 `windows-platform + prod`; W7 `stateful-hardened + prod`; W8 `sidecar-verified + prod`. Windows cần OS-specific policies; GPU cần drivers/model identity; DB cần CSI/PVC schema checks.

### 49.4. PASS/FAIL

**PASS:** 8/8 profiles hợp lý, có reason/conditional controls/owner/evidence và không gộp Windows/host agents vào app Restricted mà thiếu logic. **FAIL:** tự cấp privileged cho tất cả hoặc mặc định tất cả CI jobs trusted.

## 50. Lab B — PSS/PSA admission check mà không tạo Pod thật

> **Loại:** offline manifest review, tùy chọn server-side dry-run trong sandbox `baseline-lab` đã tồn tại và được cấp quyền. Không tạo privileged Pod thật hoặc sửa namespace policy đang dùng.

### 50.1. Chuẩn bị

Dùng manifest `baseline-web` ở mục 10, thay digest placeholder bằng một image digest thật **đã được platform duyệt** nếu dự định chạy dry-run. Không apply nguyên văn image `example.invalid`.

### 50.2. Lệnh chỉ kiểm API request

```bash
kubectl config current-context
kubectl auth can-i create deployments -n baseline-lab

# Chỉ với file lab được phê duyệt và namespace tồn tại.
kubectl apply --dry-run=server -f baseline-web.yaml
```

### 50.3. Positive và negative test fixtures

| Test ID | Fixture | Expected |
|---|---|---|
| PSS-01 | App non-root, no escalation, drop ALL, seccomp | ACCEPT nếu các conditions khác đạt |
| PSS-02 | App `privileged: true` | DENY khi Restricted enforce |
| PSS-03 | HostPath volume on app | DENY theo Restricted |
| ORG-01 | No `readOnlyRootFilesystem` | DENY **chỉ khi** org policy yêu cầu |
| ORG-02 | Unsigned image | DENY **chỉ khi** image admission được cài |
| ORG-03 | Approved signed digest | ALLOW nếu trust/scanner/etc đáp ứng |

Các negative fixtures chỉ để test policy/simulator/dry-run nếu được cho phép, **không deploy** privileged Pod.

### 50.4. Những điều không được kết luận

Server dry-run không tạo Pods, không pull image, không chứng minh runtime imageID hay egress behavior. Nếu namespace không có PSS enforce, `PSS-02` có thể không bị PSA native chặn; đây là **configuration gap**, không được tự gán policy engine hoạt động.

### 50.5. PASS/FAIL

**PASS:** có policy version, inputs, expected vs observed outcomes, phân biệt PSS và org-specific rules. **SETUP_FAIL:** thiếu namespace/permission/admission backend; không ghi security PASS cho test chưa chạy.

## 51. Lab C — Kiểm RBAC ServiceAccount bằng negative control

> **Loại:** read-only authorization query với quyền được phép; nếu impersonation không được cấp thì làm offline Role review.

### 51.1. Fixture

Role `read-specific-config` ở mục 14 chỉ có `get configmaps/app-settings`, không có `list secrets`. User thực chạy lệnh `--as` cần có quyền impersonation hợp lệ; không yêu cầu nâng quyền để chạy lab.

### 51.2. Kiểm logic offline

```text
Actor = system:serviceaccount:baseline-lab:config-reader
Action 1: get configmaps/app-settings in baseline-lab -> ALLOW
Action 2: list secrets in baseline-lab -> DENY
Action 3: create pods/exec in baseline-lab -> DENY
Action 4: get configmaps/other-settings -> DENY
Action 5: get configmaps/app-settings in another namespace -> DENY
```

Kết quả kỳ vọng giả sử không có RoleBindings/ClusterRoleBindings khác cấp thêm quyền; Kubernetes RBAC có quyền cộng dồn, vì vậy phải kiểm toàn bộ effective grants.

### 51.3. Lệnh nếu có quyền impersonate

```bash
kubectl auth can-i get configmaps/app-settings \
  --as=system:serviceaccount:baseline-lab:config-reader \
  -n baseline-lab

kubectl auth can-i list secrets \
  --as=system:serviceaccount:baseline-lab:config-reader \
  -n baseline-lab
```

### 51.4. Bài tập

1. Giải thích tác dụng `resourceNames` trong Role.
2. Nếu SA có ClusterRoleBinding khác, sao expected DENY có thể thành ALLOW?
3. Khi Pod `automountServiceAccountToken=false`, API permissions của SA có bị xóa không?
4. Nếu Pod cần gọi K8s API, làm sao inject token đúng audience/lifetime theo policy?
5. Phân biệt permission `get secrets` và `list secrets`.
6. Bằng chứng nào cần lưu mà không tiết lộ token?

### 51.5. Đáp án

RBAC grants tồn tại dù Pod không mount token; tắt automount giảm một đường có credentials, không xóa RoleBinding. Quyền từ bindings cộng dồn. Evidence là sanitized Role/RoleBinding/Can-I results; không đọc secret values.

## 52. Lab D — Kiểm default-deny network không làm app mất DNS

> **Loại:** thiết kế NetworkPolicy offline hoặc kiểm connectivity trong namespace lab đã approved. Không áp default-deny vào production.

### 52.1. Mô hình

`baseline-web` cần gọi CoreDNS, database `db.svc.cluster.local:5432` và một API external `partner.example.invalid:443`. Policy `default-deny-all` ở mục 13 đã chặn mọi Egress/Inress nếu CNI enforce và không có allow policy khác.

### 52.2. Bài tập

1. Liệt kê tất cả flows cần giữ: DNS UDP/TCP 53, DB TCP 5432, external HTTPS TCP 443 và ingress từ gateway.
2. Xác định namespace/Pod selectors cho DNS và database theo cluster thật, không tự bịa labels.
3. Nếu external service có IP thay đổi, vanilla NetworkPolicy giải quyết FQDN như thế nào?
4. Vì sao chỉ viết default-deny YAML chưa chứng minh CNI enforce?
5. Có thể một allow-all policy khác làm default-deny vô hiệu lực trên cùng Pod không?
6. Thiết kế negative test từ unauthorized namespace tới database.
7. Đo DNS/query và connection failures ở staging trước production.
8. Có cần mTLS/application auth bên cạnh NetworkPolicy không?
9. Nếu Pod dùng hostNetwork, cần xem behavior nào?
10. Ghi controls và owner trong baseline record.

### 52.3. Đáp án

Kubernetes NetworkPolicy chuẩn không định nghĩa FQDN allowlist trực tiếp; dùng approved egress gateway hoặc CNI extension phù hợp và test thực tế. Policy có semantics additive; cần inventory tất cả policies. Network isolation không thay TLS/authentication.

### 52.4. PASS/FAIL

**PASS:** allowed flows hoạt động, unauthorized flows bị chặn trong môi trường có CNI enforce và bằng chứng ghi selectors/policies. **NOT VERIFIED:** không có CNI/plugin hỗ trợ hoặc chỉ đọc YAML chưa thử connectivity.
## 53. Lab E — Secrets baseline và test rò rỉ bằng dữ liệu giả

> **Loại:** thiết kế test/analysis offline. Chỉ dùng chuỗi giả không có khả năng xác thực. Không in environment variables, token hoặc Secret data thật.

### 53.1. Dữ liệu thử nghiệm

```text
Fake token marker: FAKE_TOKEN_FOR_REDACTION_TEST_ONLY
Source: fixture supplied in isolated staging test
Expected logging behavior: token value never appears in log output
Expected authorized behavior: service can access permitted mock endpoint
Expected unauthorized behavior: access denied for unrelated mock resource
Expected rotation behavior: expired credential fails, new one succeeds
```

### 53.2. Yêu cầu nhóm

1. So sánh Secret env injection và projected volume về rotation/reload semantics.
2. Nếu container dùng `subPath` mount, vì sao không nên giả định cập nhật Secret tự động?
3. Khi app không gọi Kubernetes API, có cần mount ServiceAccount token không?
4. Nếu CI cần cloud access, làm sao dùng short-lived workload/federated identity thay static keys?
5. Tại sao chỉ dùng Kubernetes Secret không bảo đảm mã hóa dữ liệu ở rest theo mọi cluster config?
6. Đặt controls kiểm không có token trong image history, Docker layers và logs.
7. Test unauthorized data resource access bằng mocked identity.
8. Ghi log redaction pass/fail mà không lưu live token.
9. Xác định owner cho rotation và incident khi secret exposed.
10. Giải thích vì sao không dùng `kubectl exec ... env` làm test.

### 53.3. Đáp án

Dùng fake fixtures; lựa chọn delivery theo app architecture và resource owner, xét event-based rotation, token expiry, filesystem mount behavior và API credentials. Không dùng production secrets trong staging/CI. Tắt automount nếu không cần API và giữ IAM tối thiểu.

### 53.4. PASS/FAIL

**PASS:** mock authorized call thành công, unauthorized bị deny, fake marker không lọt log/image, rotation simulation chứng minh app reload hoặc reconnect theo thiết kế. **FAIL:** marker xuất trong log hoặc test yêu cầu đọc live secrets.

## 54. Lab F — Image trust, SBOM và policy gate theo digest

> **Loại:** xử lý dữ liệu giả lập; không kéo image có CVE thật hoặc dùng signing keys production.

### 54.1. Fixture

```yaml
# Synthetic scan/provenance data, không phải schema của Trivy/Grype.
release:
  repository: registry.example.invalid/app/web
  image_digest: sha256:<candidate-B>
  architecture: linux/amd64
  source_revision: git-example-commit
  sbom_subject: sha256:<candidate-B>
  signer_subject: protected-release-workflow
  provenance_subject: sha256:<candidate-B>
scanner:
  status: SUCCESS
  db_timestamp: "2026-12-14T00:00:00Z"
  components:
    - {name: libexample, version: "2.0.2"}
  findings: []
policy:
  approved_signer: protected-release-workflow
  require_sbom_subject_match: true
  require_scan_success: true
  block_unreviewed_critical: true
```

### 54.2. Nhiệm vụ

1. Chỉ ra những conditions đủ để artifact này được **xem xét promote**.
2. Đổi `sbom_subject` sang digest A và đánh giá mismatch.
3. Đổi `scanner.status` sang ERROR nhưng `findings: []`; có PASS không?
4. Nếu signer đúng nhưng source revision từ untrusted fork, provenance trust có đủ không?
5. Thêm platform linux/arm64 nhưng thiếu SBOM/scan của child đó; release toàn cluster có đạt?
6. Thử scenario finding critical không có fixed version, exception hết hạn.
7. Tại sao signed artifact vẫn cần runtime Pod imageID verification?
8. Định nghĩa test chính sách khi registry mutable tag chuyển hướng.

### 54.3. Đáp án

Fixture B phù hợp các điều kiện bề mặt nhưng vẫn cần kiểm signature cryptographic/provenance/DB/vendor advisory và functional tests bằng tools thật trước promote. Mismatch digest và scanner error là FAIL/HOLD; findings rỗng khi scan ERROR **không** là zero vulnerabilities. Missing arm64 evidence là HOLD cho platform đó.

### 54.4. PASS/FAIL

**PASS:** phân biệt artifact policy PASS, security/compliance evidence UNKNOWN và runtime deployment PASS; không bịa xác nhận signature từ chuỗi YAML giả.

## 55. Lab G — Kiểm injected sidecar và effective PodSpec

> **Loại:** read-only inventory trên namespace lab được ủy quyền hoặc dùng fixture. Không patch MutatingWebhookConfiguration thật.

### 55.1. Fixture logic

```text
Source deployment:
  app image = image B (approved)
  sidecars listed = none

Admitted Pod after mutation:
  app = image B (approved)
  mesh-proxy = image P-old (new CVE finding)
  init-network = image N (review needed)

Security dashboard from source YAML:
  1/1 app image compliant

Required effective Pod compliance:
  review B + P-old + N identities and applicable controls
```

### 55.2. Lệnh metadata read-only

```bash
kubectl config current-context
kubectl -n baseline-lab get pods -o wide
kubectl -n baseline-lab get pod baseline-web-example \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.containers[*].name}{"\n"}{.spec.containers[*].image}{"\n"}{.status.containerStatuses[*].imageID}{"\n"}'
```

Tên Pod chỉ ví dụ. Đọc thêm `spec.initContainers` và `status.initContainerStatuses` bằng quyền cho phép; không suy một mảng `imageID` có thứ tự trùng mảng tên. Một số runtimes trả child manifest digest khác với pinned index digest.

### 55.3. Nhiệm vụ

1. Đếm bao nhiêu image artifacts thật có trong Pod.
2. Vì sao source manifest check có thể bỏ qua injected proxy?
3. Nguồn nào quản patch version của proxy, ai là owner?
4. Nếu P-old có CVE, app B có còn fully compliant không?
5. Đặt admission/CI/runtime tests nào để ngăn image P-old xuất hiện lại.
6. Nếu admission webhook thay configuration, làm sao detect drift?
7. Nếu Pod chưa start thì `imageID` trống: ghi gì?
8. Việc PSS Restricted PASS có chứng minh proxy không có CVE không?

### 55.4. Đáp án

Ba artifact cần verify; app Pod không thể được gọi fully supply-chain compliant khi P-old affected. Dùng effective admission PodSpec + registry/SBOM + runtime imageIDs, owner của injector và canary after update.

### 55.5. PASS

Ghi đúng Pod UID/container name/desired/actual digest/platform/signer/CVE status; không dựa kết luận từ source YAML đơn lẻ.
## 56. Lab H — CI runner isolation và supply-chain threat modeling

> **Loại:** tabletop cấu hình. Không dùng untrusted script thật, không mount Docker socket hay sử dụng signing key.

### 56.1. Hai cấu hình runner

| Thuộc tính | Runner A | Runner B |
|---|---|---|
| Lifecycle | Shared, persistent | Ephemeral job sandbox |
| Fork PR permission | Registry push + signer | Read-only test artifacts |
| Credentials | Long-lived production token | Short-lived scoped identity |
| Docker socket | Host socket mounted | No host socket by default |
| Build cache | Shared across projects | Partitioned by trust source |
| Network | Any egress | Approved dependency mirrors |
| Release publish | Any branch | Protected review workflow |
| Evidence | Image tag only | Source commit, SBOM, digest, provenance |

### 56.2. Nhiệm vụ

1. Nêu ít nhất 6 rủi ro của Runner A.
2. Tại sao running as non-root trong CI container chưa đủ khi mount Docker host socket?
3. Thiết kế roles cho fork PR, protected release build và production deployer.
4. Chọn test fixtures xác nhận fork PR không lấy được signing identity.
5. Đặt scanner/signer/provenance evidence cùng exact image digest.
6. Kiểm cache poisoning và dependency mirror trust.
7. Nêu cách kiểm secrets không lọt CI logs bằng fake token.
8. Nếu B cần privileged để chạy emulator, thiết kế exception thế nào?
9. Ai sở hữu runner patch/OS/kernel vulnerabilities?
10. Kế hoạch thu hồi credentials nếu runner bị compromise?

### 56.3. Đáp án

Runner B có blast radius nhỏ hơn khi isolation thực sự được enforce, nhưng vẫn cần patch builder, network/data controls và code review. Fork PR không có signer/registry production rights, exception emulator chỉ trong dedicated pool có scope/owner/expiry; host Docker socket cho phép tiến tới host control ở nhiều setups nên không cấp mặc định.

### 56.4. PASS

Có threat model, permission matrix, test cases ALLOW/DENY, credential rotation runbook và evidence mappings; không cần chạy một payload tấn công.

## 57. Lab I — Tính compliance rate và quản exception có hạn

> **Loại:** bài toán số học/offline.

### 57.1. Dữ liệu giả lập

Trong 120 workloads in scope của một tổ chức:

```text
Verified compliant                 = 76
Verified noncompliant              = 17
Exception accepted (still deviates)= 11
Unknown / not tested               = 16
Total                              = 120
```

Nhóm API chứa dữ liệu mật có 20 workloads, trong đó 4 workloads UNKNOWN. Nhóm Windows có 8 workloads, 2 chưa xác minh image provenance. Có 5 exceptions sẽ hết hạn trong vòng bảy ngày.

### 57.2. Bài tập

1. Tính **verified compliance rate**.
2. Tính tỷ lệ unverified (UNKNOWN) và exception riêng.
3. Tại sao không cộng 11 exceptions vào “fully compliant”?
4. Nếu công ty chỉ báo số liệu 76/104 vì loại UNKNOWN khỏi mẫu số, vấn đề là gì?
5. Đề xuất cách tách metrics theo public/confidential/Windows/GPU.
6. Với 5 exceptions sắp hết hạn, action owner phải làm gì?
7. Nếu một control chỉ áp Linux, Windows nên là NOT APPLICABLE hay UNKNOWN?
8. Chọn quy tắc trạng thái `UNKNOWN` khi scanner không có dữ liệu.
9. Baseline version khác nhau giữa các clusters làm metric gì khó so?
10. Đặt SLO nội bộ cho thời gian đóng critical gaps mà không tự tuyên bố chuẩn toàn ngành.

### 57.3. Đáp án

- Verified compliant = `76/120 ≈ 63,3%`.
- Noncompliant = `17/120 ≈ 14,2%`.
- Exceptions accepted = `11/120 ≈ 9,2%`.
- Unknown = `16/120 ≈ 13,3%`.
- Nếu loại UNKNOWN khỏi denominator, báo 76/104 ≈ 73,1% sẽ **thổi phồng coverage**.
- 5 exceptions sắp hết hạn phải review/remediate/escalate, không auto-renew vô hạn.
- Windows Linux-only control có thể NOT APPLICABLE nếu chứng minh OS, nhưng thiếu Windows-specific verification là UNKNOWN.

### 57.4. PASS

Người học không nhập nhằng verified compliant với exceptions và unknown, dùng denominator từ inventory độc lập, có owner cho từng gap.

## 58. Lab J — Diễn tập governance: chuẩn mới ảnh hưởng cả app, CI, node agent

> **Loại:** tabletop end-to-end với bảng quyết định và bằng chứng. Không sửa production, không chạy exploit hoặc root host commands.

### 58.1. Kịch bản

Tổ chức chuẩn bị nâng policy `Baseline-v1` lên `Baseline-v2`. Thay đổi gồm yêu cầu `readOnlyRootFilesystem` cho Linux application, signed image provenance ở production, egress restrictions và runtime identity checks. Ba vấn đề xuất hiện:

- API `checkout` ở staging không ghi được cache dưới `/tmp`.
- Node security DaemonSet cần `hostPID` và host mounts, bị policy app hạng Restricted chặn do lẫn namespace.
- CI builder PR từ fork dùng long-lived registry credentials và host Docker socket; policy mới DENY.
- Một public API app chính có image signed, nhưng sidecar injected chưa được scan.
- GPU nodes chưa có runtime monitoring; Windows workloads thiếu Linux seccomp nhưng vẫn có security controls tương đương cần đánh giá.

### 58.2. Vai trò nhóm

- Security governance: catalog/control IDs, exception owner.
- Platform: namespace PSS/PSA, CNI, RBAC, node agents, Pod mutation.
- App team: cache path, image, workloads.
- Build team: CI runner isolation, SBOM/provenance.
- SRE: rollout/rollback, SLO, canary pools.
- SOC: monitoring coverage, detection canary.
- Auditor: independent evidence/exception checks.

### 58.3. Quy trình diễn tập

1. Freeze version of policy catalog và expected applicable controls.
2. Inventory workloads theo type, environment, OS, data risk.
3. Tách app/agent namespace và xét host-level exception.
4. Sửa app cache bằng bounded scratch volume; không bật root.
5. Isolate CI fork jobs, remove Docker socket/production signer.
6. Pin/verify app và injected sidecar image digests.
7. Resolve CNI/egress policy paths, DNS, DB and API endpoints.
8. Windows control mappings: NOT APPLICABLE cho Linux-only nhưng test Windows profile.
9. GPU sensor support/taint troubleshooting + independent coverage status.
10. Chạy CI policy positive/negative tests trên fixtures.
11. Chạy staging admission dry-run và functional canary.
12. Simulate denied privileged app image and unsigned source.
13. Đánh giá app/DB/queue SLO, image pull và affected controller rollouts.
14. Review exceptions theo exact subject/owner/expiry.
15. Tạo production rollout cohorts và stop conditions.
16. Thu actual Pod UID/Node/container imageID inventory.
17. Tính compliant/noncompliant/exception/unknown theo cohort.
18. Kiểm runtime canary event→alert pipeline cho high-risk scenarios.
19. Chốt GO/HOLD và rollback policy plan không làm lỏng security chung.
20. Lưu evidence, change IDs, owners và remediation deadlines.

### 58.4. Quyết định mẫu

**HOLD** enforce toàn production nếu CI protected signer bị expose, app cache crash hoặc sensitive GPU cohort monitoring UNKNOWN. Có thể **GO có kiểm soát** với namespace/canary đã đáp ứng mọi applicable MUST controls và risk reviews riêng cho system agents.

### 58.5. Expected evidence

```text
Baseline catalog version and changed control IDs
Workload owner/type/environment/OS/data risk inventory
Application reference manifests + CI policy results
PSS/PSA namespace labels and actual admission evidence
Image digest/SBOM/scan/signer/provenance reports
RBAC/ServiceAccount and secret handling tests
NetworkPolicy/CNI connectivity positive/negative tests
GPU/Windows platform-specific coverage and limitations
Exception subject/scope/approver/expiry and mitigations
Actual Pod UID/node/container/imageID per cohort
Runtime monitoring canary outcomes and alert delivery
Application SLO, readiness and rollout/rollback readiness
Compliance numerator/denominator and unknowns
Decision GO/HOLD, reviewer and evidence references
```

### 58.6. Scoring

- **PASS:** classification đúng, không nâng app privileged, evidence xuyên CI→admission→runtime, ứng dụng không regress, exceptions hẹp, unknown được ghi, GO/HOLD có người duyệt.
- **HOLD:** missing scanner/signature, Windows/GPU cohort chưa được xác minh, CNI chưa enforce hoặc policies tương tác chưa được test.
- **BLOCK:** request tắt admission toàn production, cấp cluster-admin cho CI fork hoặc mount Docker host socket đại trà không qua isolation.
- **FOLLOW-UP:** controlled exception có deadline và owner; không tính accepted exceptions vào fully compliant.

### 58.7. Bài học

Governance không phải “ban hành một YAML Restricted và xong”. Baseline chỉ có tác dụng khi app, platform, CI, IAM, data owners và security team cùng chứng minh được những controls tương ứng theo **loại workload + môi trường + mức rủi ro**.
## 59. Checklist nghiệm thu: phân loại, Pod và phân tách quyền

### 59.1. Phạm vi và owner

- [ ] Có danh sách workloads từ inventory độc lập, không chỉ từ dashboard policy.
- [ ] Mỗi workload có owner/team, namespace, cluster/region và môi trường.
- [ ] Workload type được phân loại API, batch, stateful, init, sidecar, CI, agent, GPU, Windows hoặc sandbox.
- [ ] OS/architecture/runtimeClass/CRI node compatibility được ghi đúng.
- [ ] Data classification, internet exposure và tenancy trust tier đã được duyệt.
- [ ] Mỗi workload map được tới baseline control IDs và phiên bản.
- [ ] Risk overlays theo public/confidential/multi-tenant/regulated không bị bỏ qua.
- [ ] Các trường hợp unsupported/unknown/not tested không được tính compliant.
- [ ] Có service owner và security reviewer để xử lý ngoại lệ.
- [ ] Không cho self-label rủi ro thấp để né profile đang enforce.

### 59.2. Kubernetes namespace và Pod security

- [ ] Namespace PSA labels enforce/warn/audit phù hợp target PSS và version.
- [ ] App Linux non-root/non-privileged theo profile và compatibility.
- [ ] `allowPrivilegeEscalation: false` được kiểm với Linux apps.
- [ ] Linux capabilities drop ALL và seccomp phù hợp khi applicable.
- [ ] Không có hostPID/hostIPC/hostNetwork/hostPath không approved.
- [ ] `readOnlyRootFilesystem` theo org policy, writable paths có quản lý.
- [ ] Volume/UID/GID/fsGroup/CSI ownership được kiểm.
- [ ] Không mount Docker/CRI socket vào app hoặc untrusted CI mặc định.
- [ ] CPU/memory/ephemeral storage requests/limits theo workload SLO.
- [ ] Startup/readiness/liveness phù hợp loại workload, không áp sai vào Job/database.
- [ ] Init containers, sidecars và injected containers được kiểm từng image/privilege.
- [ ] Host-level agents nằm ở platform namespace với exception hẹp.
- [ ] DaemonSet node placement được kiểm bằng independent Node inventory.
- [ ] Windows HostProcess/Linux-specific controls có applicability riêng.
- [ ] GPU device access qua approved plugin/node pool; không mount host devices bừa bãi.
- [ ] Untrusted tenant code chạy sandbox/runtimeClass phù hợp risk.

### 59.3. Identity và secrets

- [ ] App không gọi Kubernetes API đặt automount SA token false.
- [ ] Workload cần API có SA riêng với RBAC verbs/resources tối thiểu.
- [ ] Không có cluster-admin/get/list Secrets mặc định cho app.
- [ ] Impersonation/break-glass chỉ được cấp có approval/timebox.
- [ ] Cloud workload identity scope theo resource, không static keys chung.
- [ ] Dev/test/staging không dùng production secrets hoặc customer datasets không duyệt.
- [ ] Secret injection/rotation và app reload semantics được thử.
- [ ] Không có secrets trong Dockerfile, image layer, logs, command arguments.
- [ ] CI signer/registry identities chỉ dùng trong protected workflows.
- [ ] Emergency credentials được revoke/rotate sau incident nếu cần.

### 59.4. Network, data và telemetry

- [ ] CNI thực enforce policies; default deny được thử an toàn.
- [ ] DNS/DB/external dependencies có allow cụ thể theo trust model.
- [ ] Không có allow-all egress không có risk review.
- [ ] mTLS/app authorization được dùng khi policy yêu cầu, không thay bằng labels.
- [ ] Network policies được inventory toàn bộ vì semantics cộng gộp.
- [ ] Confidential data logs/traces được minimize/redact.
- [ ] Runtime sensors có coverage cho platform cohorts phù hợp.
- [ ] Synthetic detection event→collector→alert được kiểm end-to-end khi cần.
- [ ] Windows/GPU/sandbox blind spots có owner và compensating controls.
- [ ] Incident evidence store có RBAC, retention, UTC timestamps và audit.

### 59.5. Phê duyệt ngoại lệ

- [ ] Every exception linked to control ID và exact subject/workload.
- [ ] Owner, approver, reason, scope, expiry, mitigation được ghi.
- [ ] Exception không lan sang namespace/cluster/digest khác.
- [ ] Không tự động gia hạn wildcard privileged permissions.
- [ ] Expiring exceptions có alert và remediation owner.
- [ ] Security posture report tách exception khỏi fully compliant.
- [ ] Policy upgrade/review có changelog và version pinning.
- [ ] Đã kiểm khả năng rollback policy mà không mở CVE cũ.

## 60. Checklist CI/CD và release gates theo workload/môi trường

### 60.1. Image và build assurance

- [ ] Base image từ registry trusted và exact input digest.
- [ ] Dependency versions/lockfile được kiểm và có patch owner.
- [ ] Build runner được cô lập theo PR trust, không lộ credentials.
- [ ] Untrusted PR không có production signer/deployer identity.
- [ ] CI cache isolation và protected source review có hiệu lực.
- [ ] Final image output có immutable OCI digest.
- [ ] SBOM được tạo và gắn subject digest.
- [ ] Scanner report có version/DB timestamp, package coverage.
- [ ] No unreviewed critical findings theo published policy.
- [ ] VEX/exception phải có evidence/expiry/scope.
- [ ] Signature và provenance verify trusted signer/source/builder.
- [ ] Multi-platform images có SBOM/scan/test theo child manifests khi cần.
- [ ] Image artifacts không có embedded keys/tokens/PII.
- [ ] Registry publish/promote chỉ qua authorized identities.
- [ ] Image lifecycle retention không làm mất needed rollback/evidence.

### 60.2. Manifest và admission gates

- [ ] Render Helm/Kustomize đúng overlay cho dev/test/staging/prod.
- [ ] Effective image references trong Pod template đều được pin khi tier yêu cầu.
- [ ] Non-root, capabilities, seccomp, no escalation được validate khi applicable.
- [ ] ReadOnlyRootFilesystem/volume policies được test bằng app fixture.
- [ ] PSS/PSA enforce và org policy rules được test tách biệt.
- [ ] Negative tests cho privileged, hostPath, unsigned/unapproved images.
- [ ] RBAC negative controls cho unauthorized API resources.
- [ ] NetworkPolicy connectivity tests kiểm DNS và dependencies.
- [ ] Sidecar mutation và initContainers không bị bỏ khỏi scan inventory.
- [ ] Dry-run result không bị nhầm runtime success.
- [ ] Scanner error/missing SBOM/signer verification fail không biến thành PASS.
- [ ] CI rule changes có PR review, unit tests, staging canary và rollback.
- [ ] Admission availability/failurePolicy đã được review và tested.
- [ ] Policy v2 rollout có owner, scope và stop conditions.

### 60.3. Release và runtime

- [ ] Approved image digest trên production deployment khớp artifact đã kiểm.
- [ ] Actual Pod imageID được map index/child manifest theo platform.
- [ ] Old vulnerable Pods, CronJob templates, StatefulSet ordinals được kiểm.
- [ ] Canary health/SLO và application contract đạt khi release.
- [ ] Security monitoring/rule versions hoạt động và không bỏ critical events.
- [ ] Rollback candidate được re-scan với current vulnerability intelligence.
- [ ] Không rollback sang root/privileged/unsigned vulnerable artifacts không được review.
- [ ] Owner ký nghiệm thu và evidence có thể tái lập.

## 61. Checklist vận hành và báo cáo compliance định kỳ

### 61.1. Kiểm hàng ngày/hàng tuần (đề xuất, tùy risk/SLO)

- [ ] New workloads không có owner/profile bị chặn hoặc đưa vào review.
- [ ] Known-bad unsigned digests bị từ chối trong production policy scope.
- [ ] Admission denials/unknowns có triage ticket và owner.
- [ ] Expired/expiring exceptions được xử lý theo workflow.
- [ ] Re-scan deployed digests và map new CVEs về workload owners.
- [ ] System agents/CI runners đã patch theo OS/kernel/runtime cadence.
- [ ] Runtime sensor health/capture drops/alert delivery được theo dõi.
- [ ] Network egress controls vẫn enforce sau CNI upgrade.
- [ ] Secrets rotation events không gây outage/app regression.
- [ ] Thay đổi platform version/kernel/GPU drivers kích hoạt re-tests.
- [ ] Image registry retention và OCI artifacts cần rollback vẫn khả dụng.
- [ ] Không có privileged/debug permissions tồn tại quá hạn.

### 61.2. Review hàng tháng/quý (ví dụ cadence nội bộ)

- [ ] Verified compliance rate tính theo toàn bộ in-scope inventory.
- [ ] Báo riêng noncompliant, accepted exceptions, unknown, not applicable.
- [ ] Tách số liệu theo OS, container type, environment, data tier.
- [ ] Critical gaps có deadline và escalation, không che ở aggregate.
- [ ] Profile nào cần nhiều exceptions được thiết kế lại có evidence.
- [ ] Canary/negative policy tests được rerun sau releases.
- [ ] Review stale namespaces/unowned pods/abandoned ServiceAccounts.
- [ ] Kiểm thay đổi threat model, vendor support và control catalog.
- [ ] Audit evidence privacy/retention đúng policy.
- [ ] Incident lessons learned được đưa thành control/test mới.
- [ ] Decision records ghi GO/HOLD/EXCEPTION và người phê duyệt.
- [ ] Không báo “100% compliant” vì policy dashboard không thấy unscheduled nodes.

### 61.3. Khi nào không được đóng một finding?

Nếu scanner không có dữ liệu, imageID chưa đọc được, effective PodSpec chưa kiểm, CNI không enforce, workload không rõ owner hoặc exception hết hạn, finding phải ở trạng thái HOLD/OPEN/UNKNOWN theo policy. Một ảnh dashboard xanh không thay thế bằng chứng.
## 62. Mẫu hồ sơ baseline/security governance có thể kiểm toán

```text
BASELINE-COMPLIANCE-REVIEW-ID:
Service / owner / business criticality:
Module/service context:
Cluster / region / namespace:
Environment (dev/test/staging/prod):
Workload type and approved class:
OS / architecture / kernel / CRI / runtimeClass:
Data classification and tenancy tier:
Internet / internal network exposure:
Workload identity / ServiceAccount:
Approved control catalog version:
Universal baseline control IDs:
Workload-specific profile/version:
Environment overlay/version:
Risk overlay IDs and rationale:
Current namespace PSS enforce/warn/audit labels and versions:
Admitted PodSpec and effective securityContext:
Linux process UID / capabilities / seccomp evidence (if applicable):
Windows-specific control evidence (if applicable):
Host access/privileged reason (if applicable):
Init/sidecar injection and image inventory:
Controller kind / ownerReferences / Pod UID:
Registry/repository and OCI index digest:
Platform child manifest digests:
Image signature/signer verification and provenance:
SBOM subject digest and scanner/version/DB timestamp:
High/critical findings and patch status:
Kubernetes API RBAC and ServiceAccount token mount:
Cloud workload identity scope:
Secrets delivery/rotation and redaction tests:
NetworkPolicy/CNI enforcement/egress connectivity evidence:
Resource requests/limits, health and scaling:
PVC/data protection/backup test evidence:
CI policy/test fixture version and results:
Admission positive/negative tests:
Runtime Pod container imageIDs / Node class:
Runtime monitoring coverage/canary results:
Release GitOps commit/Helm revision:
Observed SLO and security regression monitoring:
Applicable MUST controls total:
Verified compliant controls:
Noncompliant control IDs:
Unknown/not tested control IDs:
NOT APPLICABLE controls with justifications:
Exception IDs, exact scope/approver/expiry:
Residual risk and compensating controls:
Required remediation and accountable owner:
GO/HOLD/EXCEPTION_ACCEPTED decision:
Reviewer, review timestamp UTC:
Evidence store reference/checksums:
Data privacy classification/retention:
Next review/date and re-test triggers:
```

### 62.1. Lưu hồ sơ nhưng không sao chép bí mật

Không paste actual token, Kubernetes Secret data, full `/proc/environ`, customer payload hoặc raw forensic dumps vào form. Dùng references tới evidence store có RBAC/retention và access audit. Nếu cần xác minh rotate, dùng metadata/auth results hoặc sanitized test records.

### 62.2. Cách chuyển from FAIL to VERIFIED

Ví dụ control `L-01` FAIL vì app chạy UID 0. Developer sửa Dockerfile/PodSpec non-root, chạy positive/negative tests, ghi source change/CI run, stage canary và actual Pod UID/UID evidence. Reviewer chỉ đổi trạng thái khi tests phù hợp đã PASS, không chỉ PR được merge.

### 62.3. Báo cáo cho lãnh đạo

Một summary tốt có verified compliance numerator/denominator, high-risk violations, exception age, unknown cohorts, service impact và owners/due dates. Không dùng một single score để che missing Windows/GPU/privileged agent coverage.

### 62.4. Sự khác nhau giữa hồ sơ và admission policy

Một record governance có thể giải thích vì sao một app thuộc `restricted` hoặc vì sao ngoại lệ được chấp nhận. Nhưng nó không tự enforce Kubernetes API. CI/admission/runtime thực cần kiểm version và policy implementation độc lập.

## 63. Câu hỏi tự đánh giá kèm đáp án

**Câu 1.** Tại sao không dùng một Pod manifest cho API, database, CI builder và node sensor?  
**Đáp án:** Mỗi loại workload có trust boundary, storage/network/host capability và availability constraints khác nhau. Dùng universal floor + profile + overlay có điều kiện.

**Câu 2.** Baseline tối thiểu có nghĩa là chấp nhận security thấp nhất?  
**Đáp án:** Không; đây là điểm sàn áp dụng được và đo được, risk overlay có thể tăng yêu cầu theo data/exposure.

**Câu 3.** PSS Privileged/Baseline/Restricted khác PSA ra sao?  
**Đáp án:** PSS định nghĩa mức Pod security, PSA thực thi/audit/warn bằng admission theo namespace configuration.

**Câu 4.** Pod label `security=restricted` có làm PSA enforce không?  
**Đáp án:** Không; PSA chủ yếu dựa namespace labels/admission config, không lấy app label làm policy trust source.

**Câu 5.** PSS Restricted có bắt buộc `readOnlyRootFilesystem: true` không?  
**Đáp án:** Không phải yêu cầu cốt lõi của PSS Restricted; tổ chức có thể enforce bổ sung bằng policy.

**Câu 6.** Tại sao không hạ namespace ứng dụng xuống PSS Privileged chỉ vì một eBPF agent?  
**Đáp án:** Nới Pod protection cho mọi app trong namespace; agent nên ở platform-owned namespace với exception tối thiểu.

**Câu 7.** `runAsNonRoot` và `allowPrivilegeEscalation=false` đã đủ bảo vệ app chưa?  
**Đáp án:** Chưa; còn image CVEs, IAM, network, secret exposure, runtime và host risks.

**Câu 8.** Tại sao Windows không thể bị áp Linux seccomp/capabilities y nguyên?  
**Đáp án:** OS security semantics khác; Windows profile phải dùng controls phù hợp và ghi Linux-only requirements NOT APPLICABLE khi có chứng cứ.

**Câu 9.** Vì sao GPU node cần hai loại patching?  
**Đáp án:** Container user-space dependencies và node kernel/driver/firmware có vòng đời riêng.

**Câu 10.** CI job từ untrusted fork có nên nhận production signing token?  
**Đáp án:** Không; test untrusted code trong sandbox/runner cô lập, protected release identity chỉ dành trusted workflow.

**Câu 11.** Vì sao mount host Docker socket vào builder container rủi ro?  
**Đáp án:** Nó thường cho container điều khiển Docker daemon/host với quyền rộng, vượt khỏi securityContext non-root của process.

**Câu 12.** Sidecar injected sau Helm render có cần scan không?  
**Đáp án:** Có; kiểm effective PodSpec và all actual container images, không chỉ source manifest.

**Câu 13.** Tại sao CronJob cần kiểm `jobTemplate` ngay cả khi hiện không có Pod?  
**Đáp án:** Lần chạy tương lai có thể sinh image/SA/securityContext vi phạm, nên inventory active Pods chưa đủ.

**Câu 14.** Default-deny NetworkPolicy có tự chặn network trên mọi Kubernetes cluster?  
**Đáp án:** Chỉ khi network plugin hỗ trợ enforce theo semantics; cần test connectivity và inventory các allow policies.

**Câu 15.** Có thể dùng FQDN allow rule trực tiếp trong Kubernetes NetworkPolicy chuẩn không?  
**Đáp án:** Không theo API cơ bản; cần egress gateway hoặc CNI extension phù hợp và tested.

**Câu 16.** Vì sao token `automountServiceAccountToken=false` quan trọng với app không cần K8s API?  
**Đáp án:** Giảm một credential có thể bị attacker dùng sau compromise; không thay RBAC review.

**Câu 17.** Một Role chỉ `get configmaps/app-settings` có ngăn `list secrets` nếu SA có ClusterRoleBinding khác?  
**Đáp án:** Không nhất thiết; RBAC grants cộng dồn, phải xem effective permissions.

**Câu 18.** Secret qua env có tự cập nhật process khi Kubernetes Secret đổi không?  
**Đáp án:** Không; process environment không tự đổi, cần thiết kế restart/reload hoặc cơ chế delivery khác phù hợp.

**Câu 19.** Tại sao không dùng Secret values trong logs để kiểm rotation?  
**Đáp án:** Làm lộ credentials. Dùng fake fixtures, status/metadata và authorized auth outcomes.

**Câu 20.** SBOM, scan, signature và provenance khác gì?  
**Đáp án:** SBOM mô tả components; scan so advisories; signature xác thực artifact origin/integrity; provenance mô tả source/build chain. Chúng bổ sung nhau.

**Câu 21.** Image đã signed có chắc không có CVE?  
**Đáp án:** Không. Chữ ký không thay vulnerability intelligence, patching hoặc runtime verification.

**Câu 22.** CI scanner ERROR nhưng findings rỗng: compliant không?  
**Đáp án:** Không; UNKNOWN/FAIL, không biến lỗi scanner thành zero vulnerabilities.

**Câu 23.** Vì sao so OCI index digest literal với Pod imageID có thể gây false fail?  
**Đáp án:** ImageID có thể báo platform child manifest digest/CRI-specific format, cần normalize và mapping.

**Câu 24.** Admission PASS chứng minh application Pod đang chạy đúng image không?  
**Đáp án:** Không; cần actual Pod container imageID, readiness/health và runtime state.

**Câu 25.** Một exception đã được phê duyệt có phải compliant không?  
**Đáp án:** Không theo verified fully compliant; phải báo `EXCEPTION_ACCEPTED` riêng cùng expiry/risk controls.

**Câu 26.** Vì sao không loại UNKNOWN khỏi mẫu số compliance?  
**Đáp án:** Làm tỷ lệ đẹp giả tạo và che coverage gaps, nhất là node/OS/workload chưa giám sát.

**Câu 27.** Trong 120 workloads có 76 verified compliant, tỷ lệ là bao nhiêu?  
**Đáp án:** 76/120 ≈ 63,3%; nếu có exceptions/unknown, vẫn không tự cộng vào tử số.

**Câu 28.** Production và staging nên khác nhau ở yếu tố nào?  
**Đáp án:** Secrets/data thật phải tách; còn critical policy mechanics, platform behavior và admission/securityContext nên tương đương để test có giá trị.

**Câu 29.** Khi một policy mới làm app crash vì read-only root, nên xử lý thế nào?  
**Đáp án:** Chẩn đoán writable path/UID, dùng bounded scratch/PVC đúng chức năng, test staging; không mặc định bật privileged.

**Câu 30.** Điều kiện GO cho baseline version mới là gì?  
**Đáp án:** Applicable MUST controls verified theo cohort, negative tests PASS, runtime image/permissions/network evidence, SLO không regress, exceptions hẹp, review/rollback owner rõ và không có critical unknown gaps.
## 64. Thuật ngữ trọng tâm

- **Security baseline:** tập kiểm soát tối thiểu có thể kiểm chứng cho một nhóm tài sản/workload.
- **Universal baseline:** các requirements áp dụng phổ biến như owner, image trust, evidence, least privilege.
- **Workload profile:** tập controls theo loại container, ví dụ app, Job, sidecar, agent.
- **Environment overlay:** yêu cầu bổ sung theo dev/test/staging/prod.
- **Risk overlay:** yêu cầu theo Internet exposure, data sensitivity, multi-tenancy hoặc nghĩa vụ pháp lý.
- **Control catalog:** danh sách chuẩn hóa control ID, applicability, severity, owner, evidence.
- **MUST/SHOULD/CONDITIONAL:** mức bắt buộc hoặc phụ thuộc điều kiện được định nghĩa trong catalog.
- **PSS — Pod Security Standards:** chuẩn các mức Privileged, Baseline, Restricted cho Pod security.
- **PSA — Pod Security Admission:** cơ chế admission dùng namespace policy để enforce/warn/audit PSS.
- **Privileged:** mode/config có host-level permissions rất cao, cần giới hạn chặt.
- **Capabilities:** đơn vị quyền của Linux process, khác container root/non-root.
- **seccomp:** cơ chế hạn chế system calls theo profile trên Linux.
- **RuntimeDefault:** seccomp profile mặc định do runtime cung cấp khi được cấu hình.
- **runAsNonRoot:** kiểm Kubernetes policy/runtime về user không phải root của container.
- **allowPrivilegeEscalation:** thiết lập hạn một số con đường exec privilege elevation trên Linux.
- **readOnlyRootFilesystem:** container root filesystem mount read-only; không tự kiểm writable volumes.
- **hostPath/hostPID/hostNetwork:** cơ chế Pod truy cập host path/namespace; tăng blast radius khi không cần.
- **ServiceAccount:** identity Kubernetes dành cho Pod và các API integrations.
- **RBAC:** quyền của subjects lên verbs/resources trong Kubernetes API.
- **automountServiceAccountToken:** lựa chọn tự mount API credential vào Pod khi cần.
- **Workload identity:** cách gắn identity tới workload thay vì static user credentials.
- **Least privilege:** chỉ cấp quyền và dữ liệu thực sự cần cho tác vụ.
- **NetworkPolicy:** Kubernetes API cho network ingress/egress rules khi CNI enforce.
- **CNI:** framework/plugin networking; support policy phụ thuộc implementation.
- **mTLS:** xác thực TLS hai chiều cho kết nối dịch vụ khi dùng đúng trust setup.
- **SBOM:** danh sách software components của artifact theo chuẩn như SPDX/CycloneDX.
- **Vulnerability scanning:** tìm findings dựa package/artifact inventory và advisory DB.
- **VEX:** tuyên bố tình trạng affected/not affected của vulnerability có giải thích.
- **OCI manifest/index:** artifact description và tập platform child manifests.
- **Image digest:** content-addressed identity của image manifest/index.
- **Mutable tag:** tên tham chiếu có thể đổi sang artifact digest khác.
- **Provenance:** dữ liệu nguồn/builder/inputs gắn output artifact.
- **Signature/attestation:** bằng chứng identity/integrity hoặc thông tin đã khai gắn artifact.
- **Supply-chain gate:** kiểm CI/registry/admission về artifact trust và source.
- **Admission controller:** logic validation/mutation API requests trước khi persisted.
- **Fail-open/fail-closed:** hành vi hệ thống khi một control không thể quyết định, theo configuration.
- **Effective PodSpec:** Pod configuration sau các admission mutations và defaulting.
- **DaemonSet:** controller đặt Pod lên selected nodes, thường dùng cho system agents.
- **Init container:** container chuẩn bị trước application containers.
- **Sidecar:** container phụ cùng Pod hỗ trợ proxy/logging/telemetry.
- **HostProcess:** loại Windows Pod có host-level access, cần platform security review.
- **RuntimeClass:** Kubernetes abstraction chọn runtime configuration cho Pod.
- **GPU device plugin:** cơ chế expose accelerator resources cho scheduler/runtime.
- **CSI:** storage interface/driver dùng tích hợp volumes.
- **PVC:** persistent volume claim cho workload storage.
- **fsGroup:** group ownership/volume-related Pod security setting với semantics tùy driver/platform.
- **Trust tier:** phân đoạn mức tin cậy và access được phép giữa workloads/nodes.
- **Data classification:** phân loại độ nhạy cảm và policy retention/access của dữ liệu.
- **JIT/break-glass:** truy cập đặc biệt trong thời gian ngắn, audit và approval.
- **Exception:** sai lệch được chấp nhận có chủ sở hữu, phạm vi, expiry và mitigations.
- **Compensating control:** biện pháp giảm residual risk khi chưa đạt yêu cầu chính.
- **Continuous compliance:** theo dõi controls theo thời gian, không chỉ tại ngày audit.
- **Policy-as-code:** quy định có version, review, tests, automation và rollback.
- **Runtime verification:** đối chiếu image identity/Pod state thực với artifact đã duyệt.
- **False assurance:** kết luận an toàn không đủ bằng chứng, ví dụ ready Pods = compliant.
- **Cohort:** nhóm workload/node theo OS, tier, environment, risk, owner.
- **Coverage denominator:** mẫu số đúng từ inventory độc lập cho metric tỷ lệ đạt.
- **SLO:** mục tiêu dịch vụ có thể đo, gồm monitoring/availability nếu thiết kế.
- **Evidence chain:** mối liên kết source→build→registry→admission→Pod→runtime→audit.
- **Chain-of-custody:** quản evidence forensic theo nguồn, timestamp và access history.
- **Defense in depth:** phối hợp nhiều lớp prevention, detection và response.

## 65. Tài liệu kỹ thuật chính thức và hướng đối chiếu theo phiên bản

Các URL dưới đây là tài liệu tham khảo để kiểm lại semantics **theo Kubernetes/CRI/CNI/container runtime và policy tools thực tế**. Mọi YAML `example.invalid`, control IDs, SLOs, pass rates và scanner fixtures trong bài chỉ là ví dụ; không có dữ liệu cụ thể nào của cluster production được xác nhận.

### 65.1. Kubernetes security và policies

- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- Kubernetes — Pod Security Admission: https://kubernetes.io/docs/concepts/security/pod-security-admission/
- Kubernetes — Pod Security Admission labels: https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-namespace-labels/
- Kubernetes — Security Context: https://kubernetes.io/docs/tasks/configure-pod-container/security-context/
- Kubernetes — Network Policies: https://kubernetes.io/docs/concepts/services-networking/network-policies/
- Kubernetes — RBAC: https://kubernetes.io/docs/reference/access-authn-authz/rbac/
- Kubernetes — Service Accounts: https://kubernetes.io/docs/concepts/security/service-accounts/
- Kubernetes — Managing ServiceAccount tokens: https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/
- Kubernetes — Secrets: https://kubernetes.io/docs/concepts/configuration/secret/
- Kubernetes — Admission Controllers: https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/
- Kubernetes — Dynamic Admission Control: https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/
- Kubernetes — Auditing: https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/
- Kubernetes — RuntimeClass: https://kubernetes.io/docs/concepts/containers/runtime-class/
- Kubernetes — Windows containers: https://kubernetes.io/docs/concepts/windows/intro/
- Kubernetes — Windows HostProcess: https://kubernetes.io/docs/tasks/configure-pod-container/create-hostprocess-pod/
- Kubernetes — Device Plugins: https://kubernetes.io/docs/concepts/extend-kubernetes/compute-storage-net/device-plugins/

### 65.2. Kubernetes controllers và operations

- Kubernetes — Deployments: https://kubernetes.io/docs/concepts/workloads/controllers/deployment/
- Kubernetes — StatefulSets: https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/
- Kubernetes — DaemonSet: https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/
- Kubernetes — Jobs: https://kubernetes.io/docs/concepts/workloads/controllers/job/
- Kubernetes — CronJobs: https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/
- Kubernetes — Init Containers: https://kubernetes.io/docs/concepts/workloads/pods/init-containers/
- Kubernetes — Sidecar Containers: https://kubernetes.io/docs/concepts/workloads/pods/sidecar-containers/
- Kubernetes — Ephemeral Containers: https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/
- Kubernetes — Pod Lifecycle: https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/
- Kubernetes — Liveness/Readiness/Startup Probes: https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/
- Kubernetes — Resource management: https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/

### 65.3. Build, provenance, supply-chain và quản trị

- OCI Image Specification: https://github.com/opencontainers/image-spec
- OCI Distribution Specification: https://github.com/opencontainers/distribution-spec
- Dockerfile building best practices: https://docs.docker.com/build/building/best-practices/
- Docker Build cache: https://docs.docker.com/build/cache/
- SLSA supply-chain specification: https://slsa.dev/spec/
- in-toto attestation: https://in-toto.io/
- Sigstore/Cosign documentation: https://docs.sigstore.dev/cosign/
- SPDX software bill of materials: https://spdx.dev/
- CycloneDX SBOM standard: https://cyclonedx.org/
- OpenVEX vulnerability exploitability exchange: https://openvex.dev/
- Trivy container scanning: https://trivy.dev/
- Grype vulnerability scanner: https://github.com/anchore/grype
- NIST SP 800-190 — Application Container Security Guide: https://csrc.nist.gov/pubs/sp/800/190/final
- NIST SP 800-40 Rev. 4 — Enterprise Patch Management Planning: https://csrc.nist.gov/pubs/sp/800/40/r4/final
- CISA — Kubernetes Hardening Guidance: https://www.cisa.gov/resources-tools/resources/kubernetes-hardening-guidance

### 65.4. Cách đọc tài liệu

Khi tài liệu upstream thay đổi, không gán một rule/hành vi từ phiên bản khác vào cluster đang chạy. Luôn xác nhận current policy version, PSS scope/OS exceptions, network plugin implementation, registry identity scheme, workload/runtime characteristics và data governance requirements.

## 66. Tổng kết: một chuẩn tốt phải **phù hợp, thực thi được và kiểm chứng được**

Container security governance không phải chọn một mẫu YAML và ép mọi Pod giống nhau. App API, batch worker, database, sidecar, CI builder, eBPF node sensor, GPU job và Windows container **không có cùng giới hạn kỹ thuật và rủi ro**. Tuy vậy, tất cả đều cần chủ sở hữu, nguồn image đáng tin, kiểm soát danh tính/dữ liệu và bằng chứng ở runtime.

Mười nguyên tắc phải nhớ:

1. **Phân loại trước khi enforce:** workload type, environment, OS/runtime và data/exposure tier quyết định applicable controls.
2. **Giữ một sàn chung:** ownership, image provenance, SBOM/scan, identity, least privilege, patch/incident governance.
3. **Áp profile đúng loại:** Linux Restricted cho app phù hợp; privileged platform agents phải tách namespaces và exception hẹp.
4. **Không nhầm PSS với mọi biện pháp bảo mật:** NetworkPolicy, secrets/IAM, image trust, read-only root và runtime monitoring có thêm policy riêng.
5. **Staging phải kiểm giống production:** dùng non-prod credentials/data nhưng policy mechanics/runtime compatibility tương đồng.
6. **Giữ CI như một trust boundary:** untrusted PR không có signing keys, registry production push hoặc host Docker socket mặc định.
7. **Đưa baseline vào pipeline:** positive/negative fixtures, admission tests, current scanner data, immutable digests, canary và rollback plans.
8. **Đo thực thay vì nhìn labels:** effective PodSpec, actual imageID, Node/platform cohorts, RBAC, CNI connectivity và detection canaries.
9. **Ngoại lệ không làm biến mất vi phạm:** scope, owner, approver, expiry, mitigation và remediation target phải rõ.
10. **Không che unknowns:** compliance numerator/denominator độc lập, tách noncompliant, exception, NOT APPLICABLE và UNKNOWN, không tuyên bố 100% khi thiếu evidence.

### 66.1. Chuỗi trách nhiệm

```mermaid
flowchart LR
    Classify["Approved workload + environment + risk classification"]
    Catalog["Versioned controls and exception rules"]
    Build["Trusted image/SBOM/scan/provenance"]
    CI["CI policy positive/negative tests"]
    Admit["Kubernetes authorization + admission"]
    Runtime["Actual Pod/container identity and behavior"]
    Verify["Evidence, SLO, coverage, exceptions"]
    Improve["Patch, review, improve baseline"]
    Classify --> Catalog --> Build --> CI --> Admit --> Runtime --> Verify --> Improve
    Improve --> Catalog
```

### 66.2. Câu hỏi xác nhận khi kết thúc bài

**Container này thuộc loại nào, đang ở môi trường nào, xử lý dữ liệu gì, phải đạt control IDs nào, ai sở hữu ngoại lệ, và bằng chứng nào chứng minh chính Pod đang chạy thật sự đạt chuẩn?** Nếu chưa trả lời được một trong những câu hỏi đó, trạng thái chính xác là cần kiểm thêm, không phải compliant.

**Thông điệp cốt lõi:** Chuẩn tối thiểu theo loại container và môi trường tạo được giá trị khi nó biến yêu cầu bảo mật thành **profile có lý do, policy có kiểm thử, release có nguồn gốc, thực thi có khả năng quan sát và hồ sơ có thể kiểm toán**, đồng thời vẫn duy trì khả dụng và quyền sở hữu rõ ràng cho mọi ngoại lệ.






