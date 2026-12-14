# Quản lý phiên bản chính sách cùng bằng chứng kiểm toán

Một tổ chức có thể khai báo rằng “mọi container production phải chạy non-root, image được ký, seccomp áp dụng và không có quyền đặc biệt”. Nhưng sáu tháng sau, câu hỏi kiểm toán thường khó hơn việc tìm một tệp YAML: **chính sách nào có hiệu lực vào ngày triển khai, phiên bản nào đã đánh giá workload nào, ai phê duyệt ngoại lệ, bộ điều khiển đã cho phép hay từ chối điều gì và bằng chứng còn nguyên vẹn ở đâu?** Một ảnh chụp màn hình “PASS” hoặc một Git commit không đủ để tái dựng toàn bộ quyết định.

Bài **“Quản lý phiên bản chính sách cùng bằng chứng kiểm toán”** thuộc chương **Quản trị bảo mật** của module `DEVSECOPS_CONTAINER_SECURITY`. Module xây dựng tư duy bảo mật container xuyên suốt build, phân phối và runtime: thiết kế image, quét lỗ hổng/SBOM, registry, Linux privileges, secrets, Kubernetes/Pod policy, giám sát runtime và ứng phó sự cố. Chủ đề của bài là biến các kiểm soát ấy thành **hệ thống chính sách có phiên bản, người chịu trách nhiệm, bằng chứng truy nguyên, hạn lưu, ngoại lệ và quy trình thay đổi được kiểm soát**.

**Thông điệp chính:** kiểm chứng không chỉ là “rule này PASS ngày hôm nay”, mà là chứng minh một chuỗi: **yêu cầu → chính sách → phiên bản đã phê duyệt → triển khai thực tế → quyết định trên đối tượng cụ thể → bằng chứng kiểm tra/runtime → ngoại lệ/khắc phục → trạng thái tại thời điểm T**. Bằng chứng phải bảo vệ tính toàn vẹn, tính xác thực nguồn, sự đầy đủ, thời điểm và phạm vi. Mỗi mắt xích thiếu phải được ghi `UNKNOWN`, không biến thành kết luận an toàn mặc định.

Các ví dụ đường dẫn, digest, tài khoản, cluster và policy ID dùng dữ liệu giả hoặc placeholder. Phòng lab chỉ sử dụng Git repository **sandbox riêng của học viên**, mẫu log tổng hợp, bản manifest không chứa Secret, lệnh Docker/Kubernetes **đọc thông tin hoặc dry-run** khi được cấp quyền. Không sửa production admission, audit configuration, RBAC, registry hoặc node; không truy cập payload Secret, kubeconfig của người khác và không thay đổi bất kỳ chính sách thật nào để làm bài. Các thao tác ghi Git/JSON minh họa trong bài dành cho sandbox riêng, không phải lệnh mà Worker thực thi lên dự án.

## Mục tiêu học tập

Sau bài này, học viên có thể:

1. Phân biệt requirement/control, policy specification, implementation, rule, release version, policy decision, audit record và evidence package.
2. Thiết kế danh mục chính sách bảo mật container có ID, owner, scope, severity, lifecycle state, change history và ngoại lệ.
3. Quản lý policy-as-code qua Git review, immutable release identifier, artifact digest, approval, test fixtures, signing và promotion.
4. Liên kết policy version tới image digest/SBOM/scan/provenance, Pod UID, Kubernetes audit event, admission controller và runtime evidence.
5. Tránh nhầm Git SHA, semantic version, Kubernetes `metadata.resourceVersion`, image digest, Pod Security Standards version và policy bundle digest.
6. Phân biệt **admission decision logs**, **Kubernetes audit logs**, **CI evidence** và **runtime telemetry**; biết nguồn nào có thể chứng minh điều gì.
7. Thiết lập evidence manifest, hashing/signing, retention, access control, chain of custody và giải quyết log/evidence gaps.
8. Quản lý policy exceptions theo scope, risk acceptance, approver, compensating controls, expiry và renewal.
9. Đánh giá drift/rollback, reconstruct **policy effective at time T**, không dùng cấu hình hôm nay để khẳng định quá khứ.
10. Thực hành các bài lab an toàn và xây dựng checklist truy vết, kiểm thử, ứng phó và sẵn sàng kiểm toán.

## 1. Vì sao container security cần quản trị chính sách có phiên bản?

### 1.1. Container đổi nhanh, chính sách cũng đổi

Một workload có thể được tạo lại hàng chục lần/ngày; image `repo:release` có thể trỏ digest mới; Kubernetes controller tạo Pod UID mới; nodes đổi kernel/CRI; admission webhook được nâng cấp; scan database thêm CVE mới; exception hết hạn. Báo cáo chỉ liệt kê “policy hiện tại” không trả lời được **release X ngày T có thực sự tuân thủ policy lúc T không**.

### 1.2. Những vấn đề dễ xảy ra nếu không versioning

- Chính sách mới từ chối ứng dụng cũ nhưng không có migration/exception plan.
- Reviewer duyệt PR nhưng artifact policy deployed khác commit được duyệt.
- Namespace chạy `enforce=baseline` trong khi dashboard ghi `restricted`.
- Registry scan PASS nhưng image trên node có child digest khác hoặc bản scan được sinh với DB cũ.
- Admission controller offline và fail-open nên Pod bất hợp lệ được tạo mà dashboard vẫn chỉ báo “rules healthy”.
- Một audit log có quyết định `allow` nhưng thiếu policy version, không phân biệt “policy chấp thuận” với “webhook không được gọi”.
- Exception từ ba tháng trước vẫn còn vì không có expiry và người sở hữu.
- Log đã bị rotate trước kỳ kiểm toán; chỉ còn screenshot, không còn nguồn truy nguyên.

### 1.3. Mục tiêu quản trị

**Tính đúng đắn:** chính sách phản ánh risk/control đã duyệt. **Tính khả thi:** được test trên workload thật, không phá SLO. **Tính toàn vẹn:** artifact không đổi sau approval. **Tính thực thi:** enforcement đúng chỗ và fail behavior rõ. **Tính truy nguyên:** decision và evidence gắn với đúng policy version và resource. **Tính giải trình:** owner/approver/exceptions/retention rõ ràng.

### 1.4. Điều cần tránh

Không đặt mục tiêu “đạt 100% compliance” bằng cách xóa findings, tắt rule, gộp UNKNOWN thành PASS hoặc lưu file bằng chứng do chính bên được kiểm tự điền `PASS` mà không verify nguồn. Dashboard đẹp không thay chuỗi chứng cứ.

## 2. Từ yêu cầu quản trị đến quyết định thực thi

### 2.1. Bộ khái niệm chuẩn

| Thành phần | Ví dụ | Chức năng |
| --- | --- | --- |
| **Requirement** | Workload production phải giảm Linux privileges | Yêu cầu quản trị/risk/security |
| **Control** | Container non-root, seccomp, drop ALL, không privileged | Cách kiểm soát thiết kế |
| **Policy ID** | `CTR-PRIV-001` | Định danh bền vững của quy tắc |
| **Policy implementation** | Rego, CEL, Kyverno, PSA label, CI rule | Mã cấu hình/engine kiểm |
| **Policy release** | `ctr-policy-v2.3.1` + SHA-256 | Phiên bản đóng gói bất biến đã duyệt |
| **Policy deployment** | Engine/namespace/webhook đang dùng release nào | Trạng thái triển khai thật |
| **Decision** | allow/deny/warn/audit/not-evaluated | Kết quả trên một đối tượng/bối cảnh |
| **Resource identity** | Pod UID, Deployment revision, image digest | Đối tượng đã được đánh giá |
| **Evidence** | Signed decision log, audit event, test output, runtime state | Chứng cứ hỗ trợ kiểm toán |
| **Exception** | `EXC-2026-014` cho một workload cụ thể | Chấp nhận risk có hạn, không xóa control |

### 2.2. Từ “policy PASS” tới quyết định có thể kiểm chứng

Một câu khẳng định có thể kiểm toán nên có cấu trúc:

> “Đối với image digest D, Pod UID P trong namespace N, admission request A tại UTC T được đánh giá bởi policy release R, rule `CTR-PRIV-001`, decision deny vì container C thiếu `capabilities.drop: ALL`; bản log nguyên gốc có evidence ID E và hash H.”

Nếu chỉ có “namespace N compliant”, không thể biết compliance dựa vào nguồn nào, vào thời điểm nào và có bao gồm Pod init/sidecar hay không.

### 2.3. Policy-as-code là phương tiện, không phải toàn bộ governance

Git review kiểm source; admission kiểm workload declaration; kernel/runtime enforce seccomp, mounts, capabilities; scanner kiểm image/software packages; audit/telemetry cho evidence hoạt động. Mỗi tầng có version và owner riêng, cần được nối bằng metadata. Mã Rego đúng nhưng webhook bị fail-open không chứng minh Pod bị chặn.

## 3. Danh mục chính sách container cần quản lý

### 3.1. Chia control theo lifecycle

| Nhóm | Ví dụ control | Nơi thực thi chính | Evidence |
| --- | --- | --- | --- |
| Source/build | Branch protection, trusted builder, pinned dependencies | SCM/CI | PR approval, build provenance, CI run |
| Image | Base image, non-root USER, minimal packages | Build/CI | Build manifest, SBOM, image digest |
| Vulnerability | Severity/exploitability threshold, fixed-by SLA | Scanner/promotion | Scan report bound to child digest, DB timestamp |
| Supply chain | Signature, provenance, trusted registry | Registry/admission | Signed attestations, verification decision |
| Pod privileges | Non-root, seccomp, capabilities, host namespaces | PSA/VAP/Kyverno/Gatekeeper + runtime | Admission event, Pod spec, kernel status |
| Secrets/identity | Least-privilege SA, no implicit token, external secrets | RBAC/admission/secret manager | Binding history, API audit, Secret access metadata |
| Networking | Default deny, least-privilege egress, DNS, ingress | NetworkPolicy/CNI/gateway | Policy version, flow verdict, config |
| Node/host | Kernel/runtime patches, OS hardening, agent coverage | Node platform/EDR | Node image/patch version, agent evidence |
| Runtime/IR | Process/file/network anomalies, event triage | Falco/EDR/SIEM/on-call | Alert ID, triage decision, evidence custody |
| Audit governance | Retention, immutable store, access control, integrity checks | Logging/SIEM/storage | Policy revision, export hash, access log |

### 3.2. Mỗi control có thể có nhiều implementation

Ví dụ `CTR-PRIV-001` “không privileged”:

- Docker/Compose review: không `privileged: true`.
- Kubernetes admission: reject `securityContext.privileged: true`.
- Runtime: quan sát capability/host mounts/CRI metadata theo scope.
- Audit: ghi admission denial và kiểm drift ở những Pod đang chạy.

Các implementation phải liên kết về **cùng control ID**, nhưng vẫn có release/version riêng; không coi một CI rule PASS đồng nghĩa mọi tầng đều PASS.

### 3.3. Danh mục tối thiểu

~~~yaml
# Mẫu policy catalog record; không phải Kubernetes API object.
id: CTR-PRIV-001
title: Block privileged application containers
description: Production application containers must not be privileged
owner: platform-security
control_family: runtime-privilege
risk_level: high
scope:
  environments: [production]
  operating_systems: [linux]
enforcement:
  stage: admission
  mode: enforce
tests:
  positive_fixture: allowed-pod.json
  negative_fixture: privileged-pod.json
evidence:
  required: [approval, policy-artifact, admission-decision, runtime-coverage]
exception_policy: time-bound-approval-required
status: active
~~~

Schema trên là **thiết kế minh họa**, không phải schema chuẩn OPA/Kubernetes. Trong hệ thống thực cần schema validation, version và danh mục owner/exception không nằm lẫn với input do workload tự cung cấp.

## 4. Sáu loại “phiên bản” thường bị nhầm lẫn

| Loại | Ví dụ | Có nghĩa gì? | Không chứng minh |
| --- | --- | --- | --- |
| Git commit | `e3f4…` | Snapshot nội dung repository | Artifact thực deploy chắc chắn là snapshot đó |
| Release tag | `policy-v2.3.1` | Nhãn release có thể có quy ước SemVer | Không bất biến nếu Git/tag protection yếu |
| Artifact SHA-256 | `sha256:<64 hex>` | Nội dung byte của bundle policy | Tác giả/trust và việc engine đã tải bundle |
| Engine/policy package revision | `bundleRevision=…` | Phiên bản được engine báo đang dùng | Kết quả decision trên từng request |
| Kubernetes `metadata.resourceVersion` | `"108493"` | Token quản lý optimistic concurrency cho object | Business policy release hoặc immutable policy history |
| Kubernetes Pod Security version | `enforce-version=v1.3x` | Phiên bản PSS check được pin với cluster hỗ trợ | Custom admission rules và rootfs policy riêng |

Ngoài ra **image digest** xác định image/index/child content, không xác định policy release. **Audit event ID** xác định sự kiện yêu cầu/response, không phải rule version. **Vulnerability DB timestamp** xác định tri thức scanner khi scan, không phải image release.

### 4.1. SemVer và thay đổi tính tương thích

Có thể quy ước `MAJOR.MINOR.PATCH`:

- **MAJOR:** thay đổi có thể phá compatibility, scope/enforcement semantics lớn, ví dụ chuyển deny mặc định.
- **MINOR:** bổ sung rule hoặc mở rộng coverage có migration plan.
- **PATCH:** sửa lỗi/tài liệu/test không đổi ý nghĩa đã công bố, hoặc bug fix nhỏ theo policy.

Đây là **quy ước nội bộ** cho policy-as-code, không phải một tiêu chuẩn bắt buộc của OPA/PSA. Bất kỳ thay đổi nào có thể làm deny/allow khác đi phải có impact analysis, kể cả số version chỉ tăng PATCH.

### 4.2. “latest” không phải historical truth

Nếu PSA namespace dùng `pod-security.kubernetes.io/enforce-version: latest`, enforcement semantics có thể đổi khi control plane nâng cấp. Để tái hiện quyết định trước/sau nâng cấp, lưu cluster version, effective PSS version và namespace labels tại từng thời điểm. Với policy release, tránh release mutable `latest` làm source of truth.

### 4.3. Một policy release nên có các hash riêng

Tách `sourceCommit`, `bundleDigest`, `testReportDigest` và `approvalRecordId`. Những đối tượng này khác bytes; không gộp thành một “version hash”. Bundle build có thể thêm generated artifacts hoặc tool metadata; so sánh nguồn và artifact output cần provenance.

## 5. Vòng đời chính sách: thiết kế, review, phát hành, thực thi, nghỉ hưu

### 5.1. State machine gợi ý

~~~mermaid
flowchart LR
  D["Draft / Threat model"] --> R["Peer review + security review"]
  R --> T["Schema + unit + negative tests"]
  T --> A["Approval"]
  A --> S["Signed immutable release"]
  S --> C["Canary in audit/warn mode"]
  C --> E["Enforce + verify runtime"]
  E --> M["Monitor + evidence + exceptions"]
  M -->|change request| D
  M -->|retirement plan| X["Retired / archived"]
  C -->|unexpected rejects| Q["Rollback decision + review"]
  Q --> D
~~~

Một policy không chuyển trực tiếp từ pull request chưa review sang cluster production chỉ vì YAML áp dụng thành công. Phải kiểm **điều kiện phát hành**, rollback và các side effects: webhook latency, API availability, fail-open/fail-closed, namespace selector và policy conflicts.

### 5.2. Lược đồ change request

| Trường | Ví dụ |
| --- | --- |
| Change ID | `POL-CHG-2026-0042` |
| Requirement/control IDs | `CTR-PRIV-001`, `CTR-IMG-002` |
| Previous → target release | `2.3.0 → 2.4.0` |
| What changed | Enforce drop ALL on init containers |
| Why | Detection gap from runtime audit |
| Risk if applied | Some init containers may fail to start |
| Risk if not applied | Privilege retained outside app main process |
| Impacted scope | Namespaces/workloads/node pools/OS |
| Tests and evidence | Unit fixtures, server dry-run, canary, admission metrics |
| Rollback | Prior signed bundle digest and owner |
| Approvers | Control owner + platform/SRE as required |
| Rollout plan | Monitor/audit → canary → enforce |
| Exception/migration | Explicit affected workloads, ticket, expiry |

### 5.3. Review không chỉ nhìn mã

Reviewer cần kiểm:

1. Yêu cầu gốc/rủi ro; attacker action được hạn chế là gì.
2. Rule scope: namespace selectors, operations CREATE/UPDATE, Pod vs template, OS/arch, resource kinds/subresources.
3. Input schema và missing/null handling; fail-closed hay fail-open.
4. Negative fixtures để bắt bypass, không chỉ positive fixtures.
5. Quyền của policy engine và trust source dữ liệu; không dùng self-declared PASS.
6. Performance/availability, webhook timeouts/failurePolicy.
7. Logging/decision IDs, evidence retention, dữ liệu nhạy cảm bị ghi.
8. Rollback behavior và policy exceptions đã duyệt.

### 5.4. Hai lớp phê duyệt

**Approval nội dung** đánh giá rule có đúng risk và scope không. **Approval triển khai** đánh giá thời điểm rollout, change window, SLO và khả năng rollback. Một PR merge không tự chứng minh cluster thực đã chạy đúng version; cần deployment record, controller readiness và observed policy revision.

### 5.5. Release bất biến và ký số

Luồng gợi ý:

~~~text
Reviewed commit
  -> validated schema/unit tests
  -> deterministic build of policy bundle
  -> SHA-256 hash of bundle
  -> signed attestation (source commit, build tool, approver, test report)
  -> publish to immutable artifact repository
  -> approve promotion by digest
  -> deploy canary by digest
  -> verify engine loaded exact digest/revision
  -> enable enforce and record effective-from timestamp
~~~

SHA-256 giúp kiểm byte-level integrity; **chữ ký được verify với trust policy** mới giúp xác định nguồn/trust identity. Signature không chứng minh policy logic an toàn, vì thế test review vẫn bắt buộc.

## 6. Kiến trúc liên kết policy và bằng chứng

~~~mermaid
flowchart TD
  REQ["Control catalog / requirement ID"] --> SRC["Policy-as-code Git commit"]
  SRC --> CI["Tests + review + policy bundle"]
  CI --> ART["Immutable signed bundle digest"]
  ART --> ENF["Deployed enforcement engine + revision"]
  WORK["Workload declaration + image digest"] --> ENF
  ENF --> DEC["Decision allow / deny / warn / error"]
  DEC --> AUD["Audit or decision event + request identity"]
  WORK --> RUN["Runtime process / node / image evidence"]
  AUD --> EV["Evidence collector + metadata + hash"]
  RUN --> EV
  ART --> EV
  EV --> STORE["Controlled evidence store / retention"]
  STORE --> AUDITOR["Audit package / as-of-time reconstruction"]
  EXC["Time-bound exception approval"] --> ENF
  EXC --> EV
~~~

### 6.1. Trust boundaries

Policy source nằm trong source-control có branch protection. Release builder dùng identity/credentials riêng. Admission engine có quyền đọc bundle/cluster resources cần thiết, **không** được mặc định có quyền admin/sửa Secret. Evidence collector có read-only access theo scope, write-only/append-only vào evidence store nếu khả thi. Auditor đọc dữ liệu đã redact trong phạm vi cần thiết. Không để workload tự ghi “approved=true” rồi engine tin giá trị đó.

### 6.2. Ba đường dữ liệu phải tách biệt

- **Control plane:** policy declarations/releases, admission configs, namespace labels.
- **Decision plane:** các lần evaluate request/bundle, kết quả allow/deny/error và rule IDs.
- **Evidence plane:** immutable logs, artifact hashes, runtime observations, approval/exception records.

Một log event không tự thay control implementation; một artifact policy không tự thay decision evidence.

### 6.3. Mapping control tới workload và evidence

Ví dụ control `CTR-ROOTFS-003`:

~~~text
Requirement: root filesystem của Linux app container phải read-only
Policy release: ctr-bundle-v2.4.0; digest sha256:<POLICY_BUNDLE>
Implementation: custom admission rule (not built-in PSS Restricted)
Resource: Pod UID <POD_UID>, container app
Admission request: auditID <AUDIT_ID> at UTC <TIME>
Decision: allow, fields passed
Runtime evidence: readOnlyRootFilesystem declared + mount evidence + write negative test
Exception: none
Evidence: EV-001/EV-002; original hash and collector identity
Scope: Linux amd64 node pool <POOL>, image digest sha256:<IMAGE>
Limitation: ARM/Windows not tested; all other containers separately checked
~~~

Không ghi “rootfs read-only được PSS Restricted kiểm” vì upstream PSS không yêu cầu trường này. Luôn map rule sang engine thực có enforce, và chỉ khẳng định runtime khi có evidence runtime.

## 7. Năm nhóm bằng chứng và độ mạnh của mỗi nhóm

### 7.1. Bằng chứng thiết kế và phê duyệt

Control catalog, threat model, policy source/release, PR approvals, change tickets, exception approvals. Chúng chứng minh **ý định và phê duyệt**, không chứng minh workload đã obey.

### 7.2. Bằng chứng cấu hình/triển khai

Namespace labels, admission webhooks/VAP/OPA bundle revision, Docker daemon settings, Pod/Deployment manifests, NetworkPolicy/PSA config và current `resourceVersion`. Chúng chứng minh trạng thái khai báo/đã triển khai tại một thời điểm, không tự chứng minh những request đã qua engine hoặc các lệnh kernel.

### 7.3. Bằng chứng quyết định

Admission decision logs, CI gate result, scanner evaluation, signature verification event, Kubernetes audit event (theo audit policy). Để sử dụng, ghi **decision input identity**, policy release/version, result, request ID và response status. Phân biệt denial do admission vs denial do RBAC vs image pull failure.

### 7.4. Bằng chứng runtime

Pod/container ID, node OS/arch/CRI, imageID/digest mapping, `/proc/self/status` seccomp/capability state, mountinfo, runtime security alerts, egress flow verdicts và application logs. Runtime data giúp kiểm effective enforcement nhưng vẫn cần scope, trusted collection method và limits; một process không đại diện cho toàn Pod/fleet.

### 7.5. Bằng chứng tính toàn vẹn và vận hành

Hash/signature/evidence manifest, UTC timestamps, collector identity, secure storage, audit access trail, retention/legal hold. Hash chứng minh file **không đổi kể từ lúc hash**, không chứng minh event ban đầu là thật. Audit evidence càng có giá trị khi được thu từ hệ thống độc lập, với nguồn được xác minh và chứng cứ chống sửa.

### 7.6. Ma trận nguồn và claim

| Nguồn | Có thể hỗ trợ khẳng định | Không đủ để khẳng định |
| --- | --- | --- |
| Git PR + commit | Rule được viết/review trong source | Engine production đã dùng rule đó |
| Signed bundle | Byte artifact có signer/trust identity được verify | Runtime policy vận hành/logic đúng |
| Deployment/controller status | Bundle đã được cấu hình/ready theo reporting | Mọi request đã bị enforce |
| Admission decision | Một request cụ thể được allow/deny bởi engine | Container thực đã chạy và kernel profile hiệu lực |
| Kubernetes audit | API request/response identity/result theo policy | Mọi syscall/file write bên trong container |
| Pod manifest | Cấu hình desired state | Effective kernel/file mount behavior |
| Runtime telemetry | Process/mount/IO/network thực ở scope đã quan sát | Approval/exception hợp lệ hoặc toàn cluster compliant |
| CI scan/SBOM | Findings/inventory trên digest theo scanner capability | Không có exploit hay host kernel không có CVE |
| Hash của evidence | File không đổi sau khi hash | Nguồn/log ban đầu chính xác |

### 7.7. “Không có logs” không phải “không có vi phạm”

Nếu audit policy chỉ thu `Metadata` một số resources, một `get secrets` có thể không cung cấp body; nếu collector bị ngắt, không có decision log; nếu runtime agent chỉ hỗ trợ Linux amd64, không có telemetry Windows/arm64. Bắt buộc ghi **coverage gaps** với owner và time window.

## 8. Định danh đối tượng để kiểm toán lại cùng một sự kiện

### 8.1. Workload và container

Lưu cluster ID, namespace, Pod **UID**, ownerReferences/Deployment revision, container name/containerID, node và image digest. Pod name có thể được tái sử dụng; tag mutable không xác định chắc nội dung. Với image index đa nền tảng, lưu root index digest và selected child digest khi có thể xác minh.

### 8.2. Policy identity

Tối thiểu `controlId`, `policyId`, `policyRelease`, `bundleDigest`, `engineId`, `engineRevision`, `effectiveFromUTC` và `evaluationMode`. Không thay `bundleDigest` bằng Git branch name hoặc `resourceVersion`.

### 8.3. Request/decision identity

Kubernetes audit event có thể có `auditID`, `stage`, `user`, `sourceIPs`, `verb`, `requestURI`, `objectRef`, `responseStatus` theo audit level/policy. Admission engine/vendor có thể có decision/request ID riêng. Hai ID **không tự tương đương**; kết nối bằng audit annotations hoặc correlation fields nếu engine/platform hỗ trợ, và ghi rõ khi correlation không chắc chắn.

### 8.4. Thời gian

Ghi ít nhất UTC event time, server receive/response time, policy deployment effective-from/effective-to, node time offset nếu biết. Khi tìm policy “có hiệu lực lúc 10:02”, không dùng thời điểm PR merge; dùng thời điểm engine thực nhận và áp policy, cùng propagation window nếu rolling update không đồng bộ.

### 8.5. Danh tính

Ghi human/CI actor, service account, workload/cloud principal, signer identity, approver và collector identity theo mức tối thiểu. Không đưa token/private key vào evidence. Username hoặc IP đơn lẻ không chứng minh actor: cần authentication context và logs bảo vệ.

## 9. Kubernetes: audit policy, admission policy và Pod Security Policy không giống nhau

### 9.1. Ba khái niệm dễ lẫn

**Kubernetes audit policy** cấu hình API server ghi event ở mức nào. **Admission policy** quyết định một request có được chấp thuận/chặn sau authentication/authorization và những bước admission tương ứng. **Pod Security Standards (PSS)** quy định profiles Baseline/Restricted/Privileged; **Pod Security Admission (PSA)** là thành phần built-in áp các profiles qua namespace labels.

Tên lịch sử `PodSecurityPolicy` là một API deprecated đã bị loại bỏ từ Kubernetes v1.25; không dùng nó cho cluster hiện đại. Dùng PSA/ValidatingAdmissionPolicy/Kyverno/Gatekeeper hoặc các cơ chế tương ứng theo version và tổ chức, với policy catalog quản trị.

### 9.2. Kubernetes audit levels

| Level | Nội dung đại diện | Cân nhắc |
| --- | --- | --- |
| `None` | Không ghi audit event khớp rule | Không dùng để suy không có request |
| `Metadata` | Request metadata (actor, verb, resource, response...) | Hữu ích, ít lộ payload hơn |
| `Request` | Metadata + request body nếu có và được thu | Có thể chứa dữ liệu nhạy cảm |
| `RequestResponse` | Metadata + request/response bodies | Rủi ro lộ Secret/data cao, chi phí lớn |

Các audit levels/stages áp theo **policy của kube-apiserver**, không phải tự cấu hình bằng một Namespace YAML thông thường. Managed clusters có thể chỉ cung cấp export/provider controls; không giả định có quyền đọc/sửa audit backend.

### 9.3. Ví dụ audit policy để đọc hiểu, không áp lên cluster

~~~yaml
# Ví dụ học thuật, không thay chính sách audit hiện hữu.
apiVersion: audit.k8s.io/v1
kind: Policy
omitStages:
  - RequestReceived
rules:
  # Tránh ghi body của Secrets.
  - level: Metadata
    resources:
      - group: ""
        resources: ["secrets"]
  # Ghi metadata các thay đổi workload và authorization resources.
  - level: Metadata
    verbs: ["create", "update", "patch", "delete"]
    resources:
      - group: ""
        resources: ["pods", "serviceaccounts"]
      - group: "rbac.authorization.k8s.io"
        resources: ["roles", "rolebindings", "clusterroles", "clusterrolebindings"]
  # Rule cuối cùng giảm rủi ro bỏ trống coverage; cần tuning/retention.
  - level: Metadata
~~~

Rules được xét theo thứ tự matching; chính sách thực phải do platform owner thiết kế theo nhu cầu coverage/performance/privacy. Mức `Metadata` vẫn có thể lộ tên internal resources/identities; giữ evidence store đúng quyền.

### 9.4. PSA modes và version pinning

~~~yaml
# Trích namespace metadata labels để minh họa, KHÔNG áp vào production.
metadata:
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: v1.30
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: v1.30
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: v1.30
~~~

`v1.30` chỉ là ví dụ một version khi cluster thực hỗ trợ; không copy nguyên nếu cluster khác. `enforce` chặn Pod trái policy theo cơ chế PSA; `warn` cảnh báo và `audit` ghi annotation/tín hiệu, không tự deny. Một exception namespace hoặc mode thay đổi phải được versioned/reviewed và có log.

### 9.5. Một lớp policy có thể PASS khi lớp khác FAIL

PSA Restricted không mặc định buộc `readOnlyRootFilesystem: true`; policy tùy biến có thể bắt điều đó. Pod có thể vượt PSA nhưng thất bại custom admission, hoặc vượt admission mà runtime không áp seccomp do node configuration. Khi báo cáo, ghi từng engine/control version, không dùng một nhãn `K8s policy PASS` mơ hồ.

### 9.6. Decision failure vs rejection

Phân biệt:

- **Deny đúng policy:** engine đánh giá và trả lý do vi phạm.
- **Failure/timeout:** engine không trả decision; admission `failurePolicy` có thể Fail hoặc Ignore, tùy webhook.
- **Not evaluated:** selector/exemption/policy scope không match, hoặc request không qua path mong đợi.
- **RBAC unauthorized:** API server từ chối vì quyền, không phải policy deny.
- **Runtime failure:** admission allow nhưng Pod bị ImagePullBackOff, kernel/CRI hoặc app startup lỗi.

Một `HTTP 200` từ audit API không tự có nghĩa mọi policy engine đã evaluate và cho phép; cần logs/controller evidence theo scope.

## 10. Quản lý policy artifacts bằng Git và signed release

### 10.1. Cấu trúc repository mẫu

~~~text
policy-repository/
  controls/
    catalog.yaml
  policies/
    kubernetes/
      privilege.rego
      image-trust.rego
  tests/
    allow-pod.json
    deny-privileged.json
    deny-missing-seccomp.json
  schemas/
    decision-record.schema.json
    policy-catalog.schema.json
  releases/
    release-manifest.yaml
  docs/
    rollout-plan.md
    evidence-privacy.md
~~~

Đây chỉ là thiết kế gợi ý; **không tạo thư mục/file nào ngoài đúng Markdown/YAML đang được giao**. Học viên có thể dùng sandbox riêng cho lab được mô tả về sau.

### 10.2. Yêu cầu bảo vệ repository

- Protected main/release branches, không force-push tùy ý.
- Pull requests có reviewer độc lập và code-owner cho policy nhạy cảm.
- CI kiểm schema, unit fixtures, negative tests, formatting, dependency versions và policy regression.
- CI runners có identity/short-lived credentials; test không dùng production secrets.
- Artifact build tách signing/promotion rights khỏi developer push rights.
- Không dùng raw unreviewed Git branch làm policy source trực tiếp trong production.
- Release tag protection và deployment-by-digest; log lại digest đã apply.
- Chống break-glass lạm dụng qua audit và approval time window.

### 10.3. Release manifest minh họa

~~~yaml
releaseId: ctr-sec-policy-v2.4.0
sourceCommit: "<GIT_COMMIT_SHA>"
policyBundleDigest: "sha256:<BUNDLE_DIGEST>"
bundleMediaType: "application/vnd.example.policy-bundle.v1+tar"
buildProvenanceRef: "attestation:<REFERENCE>"
testReportDigest: "sha256:<TEST_REPORT_DIGEST>"
controlIds:
  - CTR-PRIV-001
  - CTR-IMG-002
  - CTR-ROOTFS-003
approvedBy:
  - security-control-owner
  - platform-release-owner
approvedAtUtc: "2026-12-01T12:00:00Z"
targetEnvironments:
  - production
rollbackReleaseId: ctr-sec-policy-v2.3.1
~~~

Không coi file tự khai `approvedBy` là chứng cứ chấp thuận: verify PR signatures/change approval và signed artifact/provenance bằng hệ thống tin cậy. Các digest placeholder **không phải hash hợp lệ**, tuyệt đối không dùng làm release thật.

### 10.4. Đảm bảo reproducibility

Pin policy engine/compiler version, package dependencies, build arguments, schema và input fixtures. Một bundle build từ cùng source commit có thể khác bytes nếu build process không deterministic hoặc chứa timestamps; ghi provenance và đối chiếu artifact hash. Nếu CI reproducibility chưa đạt, đừng gộp “same source commit” với “identical bytes”.

### 10.5. Rollback version là một release decision

Rollback về signed bundle cũ có thể khôi phục availability nhưng mở lại lỗ hổng mà release mới sửa. Quy trình phải nêu risk accepted, approver, duration, compensating controls và kế hoạch forward-fix. Rollback change không được xóa audit log/approval hoặc sửa version history cho “sạch”.

## 11. Policy decision record: mẫu có thể đối chiếu

### 11.1. Trường tối thiểu

Một decision record lý tưởng chứa:

~~~json
{
  "recordType": "policy-decision",
  "eventId": "DEC-2026-0042-0007",
  "eventTimeUtc": "2026-12-01T12:05:43.512Z",
  "clusterId": "demo-cluster",
  "policyId": "CTR-PRIV-001",
  "policyRelease": "ctr-sec-policy-v2.4.0",
  "policyBundleDigest": "sha256:<BUNDLE_DIGEST>",
  "engineId": "admission-policy-engine",
  "engineRevision": "ctr-sec-policy-v2.4.0",
  "mode": "enforce",
  "request": {
    "auditID": "<K8S_AUDIT_ID>",
    "operation": "CREATE",
    "apiVersion": "v1",
    "kind": "Pod",
    "namespace": "payments",
    "name": "api-canary",
    "principal": "system:serviceaccount:ci:deployer"
  },
  "resource": {
    "podUid": null,
    "deploymentRevision": "<REVISION>",
    "imageDigest": "sha256:<IMAGE_DIGEST>"
  },
  "result": "deny",
  "reasonCode": "PRIVILEGED_CONTAINER",
  "evaluationStatus": "completed",
  "matchedExceptions": [],
  "sourceLogEvidenceId": "EV-2026-0042-17"
}
~~~

Đây là **normalized schema được thiết kế cho học**, không phải output native của Kubernetes/Kyverno/OPA. Với request CREATE bị deny, chưa có Pod được tạo nên `podUid` có thể null; không invent Pod UID. `auditID` cần tương quan với nguồn gốc do API server/engine ghi, không giả định engine nào cũng cung cấp.

### 11.2. Record source vs normalized record

Ghi cả reference tới **log gốc** và hash. Normalized record giúp query thống nhất nhưng có nguy cơ parser mất field hoặc diễn giải sai. Không xóa bản gốc. Nếu parser convert `"deny"` thành `"allow"` hoặc làm mất namespace, cần data validation và reconciliation.

### 11.3. Result taxonomy

Các trạng thái nên được phân biệt:

| Result | Nghĩa | Cách tổng hợp |
| --- | --- | --- |
| `allow` | Engine quyết định cho phép một request | Chỉ PASS theo rule được evaluate |
| `deny` | Engine reject theo rule | Evidence policy đã enforce với request đó |
| `warn` / `audit` | Chỉ phát hiện/gắn cảnh báo | Không coi là deny/enforce |
| `error` / `timeout` | Không hoàn thành evaluation | Chưa biết/không có decision, theo failurePolicy |
| `not-evaluated` | Rule không áp hoặc path không match | Scope gap, không phải PASS |
| `exception-applied` | Decision được nới theo exception | Phải có exception ID, owner, expiry, control/impact |

### 11.4. Decision log cũng là dữ liệu nhạy cảm

Log có thể chứa resource names, principal, private registry host, namespaces và paths; một số engine log input/patch payload có thể lộ Secret values nếu không cấu hình. Chỉ giữ metadata cần thiết, restrict input logging, redact/export và đánh giá PII retention theo tổ chức.

## 12. Bằng chứng kiểm toán: tính đầy đủ, toàn vẹn, quyền riêng tư

### 12.1. Sáu tiêu chí chất lượng

1. **Source authenticity:** log/evidence từ hệ thống được tin cậy và collector được xác minh.
2. **Integrity:** file/artifact không bị sửa sau thu thập, có hash/signature hoặc immutable storage.
3. **Completeness:** nguồn nào phải có, thời gian nào, không có gap không giải thích.
4. **Timeliness:** UTC event/collection times, ingestion delay/time drift được ghi.
5. **Reproducibility:** biết query/method/tool/version/input để tái hiện kết quả khi có access.
6. **Appropriate confidentiality:** không tiết lộ token/Secret values, quyền đọc/retention đúng.

### 12.2. Evidence lifecycle

~~~mermaid
flowchart LR
  C["Collect least-privilege source"] --> N["Normalize + source link"]
  N --> H["Hash/sign manifest + timestamps"]
  H --> S["Encrypted access-controlled retention"]
  S --> V["Independent verifier"]
  V --> A["Audit report with caveats"]
  S --> L["Legal hold / retention decisions"]
  L --> P["Approved disposal and disposition record"]
~~~

### 12.3. Tamper-evident khác tamper-proof

Hash mỗi file và lưu trong manifest được ký giúp phát hiện thay đổi **nếu manifest/trust keys bảo toàn**. WORM/object lock giúp hạn chế overwrite/delete theo cấu hình, nhưng không ngăn mọi rủi ro (misconfigured retention, compromised admin, missing data before ingestion). Thiết kế account separation, keys rotation, audit access và backup/disaster recovery. Không gọi một file “forensic-proof” chỉ vì có SHA-256.

### 12.4. Hash và custody

Với evidence file đã được collector có quyền export vào thư mục bảo vệ, tạo hash:

~~~sh
# Linux/macOS workstation thuộc nhóm IR/auditor, file chỉ là ví dụ.
sha256sum ./evidence/admission-decisions.jsonl

# Windows PowerShell:
Get-FileHash -Algorithm SHA256 -LiteralPath .\evidence\admission-decisions.jsonl
~~~

Hash kiểm file không đổi kể từ khi tính hash; cần còn original bytes, source query/time, collection tool, collector, secure storage và transfer log. Không sửa evidence gốc để redact; tạo bản redacted riêng, hash cả hai và lưu mapping có quyền hạn.

### 12.5. Retention và legal hold

Lưu retention theo loại dữ liệu/rủi ro/quy định: build/policy releases có thể cần giữ khác thời hạn với raw Kubernetes audit logs, chứa principal hoặc Secret-sensitive metadata. Không tự đặt số năm chung cho mọi tổ chức. Khi có incident/legal hold, chặn deletion theo quy trình và chỉ release hold khi người có thẩm quyền phê duyệt. Sau kỳ hạn, xóa có kiểm soát và giữ disposition record.

### 12.6. Quy tắc tối thiểu hóa dữ liệu

Ưu tiên `Metadata` cho Kubernetes audit theo use case; chỉ thu request/response bodies khi có lý do và controls. Không dump `kubectl get secrets -o yaml`, `/proc/self/environ`, access tokens, private keys hoặc customer payload vào bằng chứng compliance thường kỳ. Nếu evidence có dữ liệu nhạy cảm, isolate, redact bản dùng cho kiểm toán và xử lý rotation nếu credential lộ.

## 13. Evidence manifest và chain of custody

### 13.1. Vì sao cần manifest?

Một thư mục chứa hàng trăm JSON/CSV/logs không tự cho biết nguồn nào đã được thu, thiếu nguồn nào, policy nào áp dụng và có ai chỉnh sửa. Evidence manifest tạo bản đồ liên kết nguồn, thời gian, hash, tool, collector, policy/version, access và phạm vi.

### 13.2. Mẫu manifest

~~~yaml
evidencePackageId: EVPKG-2026-0042
scope:
  controlIds: [CTR-PRIV-001, CTR-IMG-002]
  clusterId: prod-cluster-a
  namespaces: [payments]
  fromUtc: "2026-12-01T00:00:00Z"
  toUtc: "2026-12-02T00:00:00Z"
policyRelease:
  releaseId: ctr-sec-policy-v2.4.0
  bundleDigest: "sha256:<POLICY_BUNDLE_DIGEST>"
  deployedRevisionEvidenceId: EV-001
sources:
  - id: EV-001
    kind: policy-engine-status
    filename: policy-status.json
    sha256: "<FULL_HEX_DIGEST>"
    collector: governance-collector
    collectedAtUtc: "2026-12-02T00:10:00Z"
    tool: approved-exporter-v1
    queryRef: "query://approved/effective-revision"
    redacted: true
  - id: EV-002
    kind: kubernetes-audit
    filename: audit-events.jsonl
    sha256: "<FULL_HEX_DIGEST>"
    collector: audit-platform
    collectedAtUtc: "2026-12-02T00:12:00Z"
    tool: approved-audit-exporter-v2
    queryRef: "query://approved/cluster-payments-window"
    redacted: true
gaps:
  - source: windows-runtime-telemetry
    status: NOT_AVAILABLE
    reason: no Windows node in selected scope
    owner: platform-security
custody:
  storeRef: "evidence://restricted/EVPKG-2026-0042"
  retentionClass: approved-security-audit
  accessGroup: restricted-security-auditors
  signedManifestRef: "signature://EVPKG-2026-0042"
~~~

Đây là **schema minh họa, không phải artifact đã ký**; placeholder digests/URLs không sử dụng được. Khi triển khai, kiểm hash format, referential integrity, mandatory fields và ký manifest bằng identity được phê duyệt. Mục `gaps` giúp auditor thấy phần không được thu và vì sao; không xóa phần thiếu khỏi report.

### 13.3. Chuỗi bàn giao (custody)

| Thời điểm UTC | Hành động | Người/identity | Evidence | Xác minh |
| --- | --- | --- | --- | --- |
| 00:10 | Export | Read-only collector | EV-001 | Source query và hash |
| 00:12 | Export | Audit platform | EV-002 | Hash và ingestion time |
| 00:20 | Sign manifest | Security evidence service | EVPKG-0042 | Signature verify |
| 08:00 | Auditor read | Audit reviewer | Redacted package | Access log |
| Sau kỳ hạn | Dispose/legal hold | Authorized governance role | Package ref | Disposition/hold record |

Không sửa filename/hashes sau khi ký manifest. Nếu tạo bản normalized/redacted, đặt evidence ID mới với parent source reference và hash mới.

### 13.4. Integrity test không đủ nếu thiếu origin validation

Giả sử một ứng dụng tự tạo file `policy-decision.json` với `"result":"allow"` rồi hash; hash vẫn đúng nhưng evidence không có nguồn tin cậy. Cần verify collector account, event source, policy engine identity, timestamp/signature, matching request ID và independent audit correlation.

## 14. Theo dõi triển khai: policy source không bằng effective state

### 14.1. Desired → applied → effective

Chính sách trong Git có thể khác với bundle đang chạy vì:

- GitOps sync chưa hoàn tất hoặc thất bại.
- Controller có nhiều replicas và rollout chậm.
- Một cluster/namespace sử dụng policy ngoại lệ hoặc version cũ.
- Webhook failurePolicy/namespaceSelector/operations khác giữa environments.
- PSA labels được thay bởi operator hoặc manual override.
- Admission engine cache rules và propagate có độ trễ.
- Node/kubelet runtime defaults khác khi kiểm các điều kiện Linux.

### 14.2. Hai chiều kiểm toán

**Forward traceability:** từ control release R, truy vấn nơi R được triển khai, requests được đánh giá, workloads được allow và runtime evidence của chúng. **Backward traceability:** từ Pod UID/image digest, tìm controller revision, decision/audit IDs, policy release và approval. Cả hai chiều cần thiết; nếu chỉ có dashboard per-policy, có thể bỏ sót workload chưa được evaluate.

### 14.3. Triển khai theo cụm hoặc node pool

Một policy release cần target inventory:

~~~text
Policy release ctr-sec-policy-v2.4.0
Cluster A admission engine 1/1 replicas: revision R
Cluster B admission engine 3/4 replicas: revision R, 1 old
Cluster C policy not installed
Namespace payments: enforce for A
Namespace sandbox: audit-only for A
Linux amd64 runtime conformance: PASS in A
Linux arm64 runtime conformance: UNKNOWN
Windows baseline: separate policy, not tested in A
~~~

Không báo “global PASS” khi một replica cũ có thể trả decision khác hoặc một cluster chưa deploy policy. Nếu engine không cung cấp per-replica revision evidence, ghi gap và kiểm qua hệ thống quản lý deployment/tracing.

### 14.4. Thay đổi labels cũng là policy change

Nếu namespace `pod-security.kubernetes.io/enforce` từ `restricted` xuống `baseline`, đó là thay đổi enforcement thực dù file Rego không đổi. Log namespace object change, actor, old/new resourceVersion, effective PSS version và approval. Tương tự với mutating/validating webhook selectors và admission failurePolicy.

### 14.5. Image and workload release correlation

Pod `image: registry.example/app:1.2` có thể được tạo từ digest D1 ngày trước và D2 ngày sau. Khi kiểm phiên bản policy, đối chiếu:

- GitOps Deployment revision/Pod ownerReferences.
- Pod UID/containerID and node.
- Image reference, imageID, resolved immutable digest (root index/child khi có).
- SBOM/signature/scan evidence bound digest.
- Admission decision request ID/time, policy revision deployed.

Một image tag và namespace name không đủ reconstruct historical state.

## 15. Truy vấn “chính sách nào có hiệu lực tại thời điểm T?”

### 15.1. Bài toán thời gian

Giả sử:

~~~text
09:00Z PR policy v2.4 merged
09:02Z Bundle signed and published
09:05Z Admission replica #1 loaded v2.4
09:06Z Admission replica #2 still v2.3
09:08Z All replicas loaded v2.4
09:09Z Namespace enforcement changed from warn to enforce
09:12Z Pod CREATE request A was accepted
~~~

Với request lúc **09:06Z**, kết luận chỉ từ Git PR merge là sai. Có thể cần per-replica decision log để biết engine nào đánh giá. Với request lúc 09:12Z, phải kiểm admission path có match, response/decision và namespace enforce mode. Nếu log thiếu engine revision, ghi `VERSION_UNCERTAIN` cho 09:06Z.

### 15.2. Phép dựng lại gồm sáu bước

1. Xác định request/workload cụ thể với auditID, Pod UID hoặc resource identity.
2. Xác định UTC event time, audit stage và eventual response.
3. Lấy approval + signed policy releases và effective-from/effective-to.
4. Lấy engine deployment status/replica revision và exception/mode/namespace labels tại thời điểm đó.
5. Xem decision log gốc, rule results, matched scopes và errors/timeouts.
6. Correlate với image digest/runtime evidence, ghi kết luận và phần không xác minh được.

### 15.3. Không coi current API object là historical evidence

`kubectl get namespace -o yaml` cho **trạng thái hiện tại**, không chứng minh namespace label tuần trước. `metadata.resourceVersion` có thể hỗ trợ concurrency/watch nhưng không phải archive bất biến có thể truy vấn ngược mọi revision. Cần GitOps history + Kubernetes audit log hoặc retained snapshots, theo retention/accuracy.

### 15.4. Audit timing khác ingestion timing

SIEM có thể nhận log sau sự kiện vài giây/phút; không dùng ingestion time để xác định bundle đang hiệu lực nếu event timestamp khác. Khi time drift được phát hiện, ghi offset và khoảng không chắc chắn. Không tự chỉnh sửa original timestamps.

### 15.5. Snapshot bằng chứng theo khoảng

Nếu audit yêu cầu tháng M, nên lưu:

- Policy release transitions và per-environment effective intervals.
- Namespace/mode/exception change history.
- Decision log coverage summaries và raw references.
- CI/admission/runtime conformance reports theo release/digest.
- Missing-source gaps, collection delays và open incidents.

Một snapshot cuối tháng không thay được logs của changes xảy ra giữa tháng.

## 16. Ngoại lệ (policy exception): versioned, cụ thể, có ngày hết hạn

### 16.1. Tại sao ngoại lệ quan trọng?

Ứng dụng legacy có thể cần thời gian để chuyển sang non-root; sidecar có thể cần `NET_BIND_SERVICE`; init container cần write temp. Nếu người vận hành sửa rule để allow toàn namespace mà không exception record, kiểm toán không phân biệt nhu cầu hợp lệ với bypass trái phép.

### 16.2. Một exception đúng cấu trúc

~~~yaml
exceptionId: EXC-2026-014
controlId: CTR-PRIV-001
policyRelease: ctr-sec-policy-v2.4.0
status: approved
reason: "Temporary migration of legacy init container"
riskOwner: payments-service-owner
approvers:
  - security-control-owner
  - platform-owner
scope:
  cluster: prod-cluster-a
  namespace: payments
  workload: invoices-worker
  containerName: init-permission-fix
  imageDigest: "sha256:<APPROVED_IMAGE>"
allowedDeviation: "CAP_CHOWN only; no privileged or SYS_ADMIN"
compensatingControls:
  - "No external egress"
  - "Runtime alerting for capability use"
  - "Migration to pre-chowned volume"
approvedAtUtc: "2026-12-01T12:00:00Z"
expiresAtUtc: "2026-12-14T12:00:00Z"
renewalRequiresReview: true
evidenceRef: EV-EXC-2026-014
~~~

Đây là **mẫu governance**, không phải Kubernetes API. Nếu allowed deviation cho `CAP_CHOWN`, phải có kiểm engine enforce scope, không tin thuộc tính tự khai của workload. Exception với image digest placeholder không có hiệu lực.

### 16.3. Quy tắc chấp thuận

- Risk owner nêu lý do và phương án thay thế đã thử.
- Security owner đánh giá privilege/data/host blast radius.
- Platform/SRE owner đánh giá availability và migration plan.
- ExpiresAtUtc và review trigger bắt buộc; tự động hết hạn nếu không gia hạn theo process.
- Scope tối thiểu: cluster, namespace, workload/controller, container, image digest, rule ID.
- Exception được log mỗi lần áp, có decision ID, không chỉ một ticket.
- Emergency break-glass có time bound, audit riêng, post-approval review.

### 16.4. Không “exception cho compliance”

Nếu kiểm toán chỉ muốn có PASS, không tạo exception giả hoặc nới policy broad. Báo verdict `COMPLIANT_WITH_APPROVED_EXCEPTION` (nếu hệ thống sử dụng) và nêu residual risk, không gộp thành “no findings”. Exception hết hạn hoặc không đúng scope là **vi phạm**, không phải đặc quyền vĩnh viễn.

### 16.5. Quản lý version của exception

Một exception thay đổi expiration, scope hoặc allowed deviation phải tạo revision/approval mới, giữ lịch sử. Không sửa timestamp cũ tại chỗ. Khi policy release đổi, xem lại exception còn hợp lệ không; không tự port sang major release mới.

## 17. Drift detection và reconciliation

### 17.1. Drift gồm nhiều loại

| Drift | Ví dụ | Cần đối chiếu |
| --- | --- | --- |
| Source vs artifact | Bundle hash khác build từ approved commit | Build provenance/bundle digest |
| Artifact vs deployed engine | Engine còn release cũ | Deployment/controller status |
| Policy scope | Namespace label đổi, selector bị nới | Cluster audit + GitOps expected |
| Decision behavior | Tỷ lệ deny đột ngột bằng 0 do webhook bị bypass | Decision volume vs API requests |
| Workload state | Running Pod thiếu runtime constraints dù desired manifests đã sửa | Pod status/CRI evidence |
| Image trust | Deployed digest khác signed release digest | Registry/CRI/GitOps release |
| Exception | Expired exception vẫn match | Exception catalog + decision logs |
| Evidence pipeline | Collector ngắt, audit logs thiếu time window | Ingestion/coverage metrics |

### 17.2. Cách tránh false positives

Một rollout nhiều replicas có thể tạm lệch version; cùng lúc release mới thay volume mounts làm workload khác thứ tự. Đặt grace period có lý do/owner và xác định target window, không tự vô hiệu drift alert. Phải đo both **desired version** và **observed applied version**, không chỉ đếm commit.

### 17.3. Phản ứng khi phát hiện drift

1. Thu current state read-only và audit change events.
2. Xác minh policy ID/version/mode và affected scope.
3. Đánh giá security impact, không tự động sửa trước khi bảo toàn evidence nếu nghi compromise.
4. Ghi change/incident ID và owner.
5. Reconcile qua approved GitOps/promotion pipeline hoặc khôi phục bundle đã ký.
6. Kiểm CI/admission/runtime tests và monitoring sau sửa.
7. Ghi timeline và kết luận với gaps.

### 17.4. Metric gợi ý

- Coverage: phần trăm clusters/namespaces/workloads nằm trong policy scope mong muốn.
- Effective revision coverage: phần trăm engine replicas chạy approved digest.
- Decision log completeness: tỷ lệ admitted requests có evaluation record khi policy yêu cầu.
- Exception expiry breaches và số ngày tồn tại.
- Time to detect/reconcile drift.
- Evidence ingestion gaps/failed integrity checks.
- Repeat violations theo control ID và owner.

Chỉ số này phải có denominator rõ; “100% policy coverage” vô nghĩa nếu exclude clusters không có agent hoặc Windows/ARM nodes mà không ghi.

## 18. Gắn policy version với SBOM, scanner và registry image trust

### 18.1. Image evidence thay đổi theo bản dựng và thời gian

Một image digest cố định nhưng scanner chạy ở hai thời điểm với advisory database khác nhau có thể có findings khác. Cần ghi:

- Image digest/index và child platform digest.
- SBOM digest/format, creation time và builder/scanner identity.
- Scanner version, vulnerability database timestamp, policy threshold.
- Exception/VEX/waiver với subject digest và expiry.
- Signature/provenance verification result và trust root.
- CI run/release record và policy version ra decision.

### 18.2. Ví dụ trace chain

~~~text
CTRL: CTR-IMG-002 trusted signed images only
Policy release: img-trust-v1.8.0, bundle sha256:<POLICY>
Admission request: auditID <AUDIT_ID>, CREATE Pod
Pod image: registry.example.invalid/payments/api@sha256:<INDEX_DIGEST>
Selected platform: linux/arm64, child sha256:<CHILD_DIGEST>
Signature verification: PASS against trusted issuer identity
SBOM subject: child sha256:<CHILD_DIGEST>
Vulnerability report: scanner vX.Y; DB time UTC; decision PASS with approved exceptions
Result: ALLOW; exception IDs: none
Runtime: Pod UID, node arch, imageID correlation
Evidence store: EVPKG ID, source references, hashes
~~~

Không cho rằng chữ ký index luôn bao phủ việc scan từng child; mapping subject digest và scanner coverage theo OS/architecture phải rõ. Image digest không tự nói về hiệu lực của policy decision tại thời điểm deploy.

### 18.3. Không lưu lại SBOM/scan theo tag mutable

Nếu dashboard key chỉ là `repo:1.2`, rebuild/re-push làm evidence cũ có thể gắn nhầm vào content mới. Sử dụng immutable digest, trường platform và policy release; khi tag đổi, revalidate và ghi new decision record.

### 18.4. Signed policy vs signed image

Đây là **hai đối tượng trust** khác nhau. Ký policy bundle chứng minh policy bytes/producer theo verify policy; ký image chứng minh image bytes/producer. Một bộ chữ ký không chứng minh bên kia hợp lệ. Provenance/approval/evaluation evidence phải nối hai chuỗi qua CI/admission decision và workload identity.

## 19. Lab A — Kiểm kê và so sánh phiên bản chính sách offline

### 19.1. Mục tiêu

Tạo một bảng **source commit → policy release → bundle digest → change approval** từ dữ liệu giả. Học viên phân biệt Git history với triển khai thực tế và thử phát hiện thiếu approval/khác hash. Lab này không truy cập container/cluster/registry production.

### 19.2. Chuẩn bị

- Git được cài hoặc dùng dữ liệu giả ngay bên dưới nếu không có Git.
- Một repository **sandbox riêng được phép ghi**, hoàn toàn tách khỏi repository công ty và không chứa credential.
- Nội dung YAML ví dụ do giảng viên cung cấp. Không chạy `git init` trong đường dẫn module hoặc môi trường production.

### 19.3. Dữ liệu mẫu

~~~text
Control ID: CTR-PRIV-001

Change A
  source commit: <COMMIT_A>
  policy release: ctr-sec-policy-v2.3.1
  bundle digest: sha256:<DIGEST_A>
  review: APR-1001 approved
  enforcement: audit in staging

Change B
  source commit: <COMMIT_B>
  policy release: ctr-sec-policy-v2.4.0
  bundle digest: sha256:<DIGEST_B>
  review: APR-1002 approved
  enforcement: production at 2026-12-01T09:08:00Z

Change C
  source commit: <COMMIT_C>
  policy release: ctr-sec-policy-v2.4.1
  bundle digest: sha256:<DIGEST_C>
  review: MISSING
  enforcement: unknown
~~~

`<COMMIT_X>` và `<DIGEST_X>` là placeholders, không phải hash hợp lệ. Không sử dụng làm bằng chứng production.

### 19.4. Lệnh Git đọc trạng thái (trên repo sandbox)

~~~sh
git status --short
git log --oneline --decorate --max-count=10
git rev-parse HEAD
git show --stat HEAD
git diff --name-status HEAD~1 HEAD
~~~

Chỉ chạy `git diff HEAD~1 HEAD` nếu repo sandbox có ít nhất hai commits. Các lệnh đọc Git **không** chứng minh bundle đã được ký/deploy. Nếu Git không có sẵn, đọc table mẫu và làm phần phân tích.

### 19.5. Nhiệm vụ

1. Đối với Change C, thiếu bằng chứng gì trước khi release?
2. Có thể xác định production đang chạy B chỉ từ `git log` không?
3. Nếu bundle digest khác digest ghi trong approval, decision thế nào?
4. Nếu release tag `v2.4.0` bị di chuyển sang commit mới, chứng cứ nào giúp phát hiện?
5. Nêu tối thiểu năm trường phải có trong release manifest.
6. Mô tả cách lưu signed artifact và evidence thời điểm engine thực tải nó.

### 19.6. Expected conclusions

Change C chưa đủ điều kiện promotion: missing approval/deployment evidence. Git history chỉ hỗ trợ source traceability. Bundle digest mismatch phải được điều tra, không sửa báo cáo để khớp. Protected tags, release signatures, immutable artifact digest, deployment status và engine revision là các lớp bằng chứng khác nhau.

**PASS:** người học nêu đúng gap, không tự gắn “PASS” cho C và không làm thay đổi file project/module thật.

## 20. Lab B — Test policy-as-code với OPA offline và fixtures

### 20.1. Mục tiêu

Viết rule đơn giản cho **Pod Linux**: không privileged, cap drop ALL, seccomp RuntimeDefault và rootfs read-only theo yêu cầu tổ chức. Chạy allow/deny fixtures bằng OPA trong sandbox **offline**, ghi policy source commit, rule tests và output. Lab này chứng minh **logic đánh giá input fixture**, không chứng minh production admission/kernel enforcement.

### 20.2. Trước khi chạy

OPA CLI phải được cài sẵn và phiên bản hỗ trợ Rego v1. File samples đặt trong thư mục lab riêng. Không dùng kubeconfig, docker socket hoặc network permissions. Input JSON đã được giảng viên xác nhận schema; trong CI thực phải validate schema trước Rego.

### 20.3. Rego v1 minh họa

Lưu trong sandbox thành `policy.rego`:

~~~rego
package ctr_governance

import rego.v1

# This policy is for a normalized Linux Pod input from a trusted harness.
# Unknown/invalid schemas must be rejected by the harness and gate.
deny contains "missing or non-Pod request" if {
    object.get(input, "kind", "") != "Pod"
}

deny contains "missing Linux OS declaration" if {
    object.get(input, "os", "") != "linux"
}

deny contains "no application containers" if {
    count(object.get(input, "containers", [])) == 0
}

deny contains msg if {
    some c in object.get(input, "containers", [])
    sc := object.get(c, "securityContext", {})
    object.get(sc, "privileged", false) == true
    msg := sprintf("%s: privileged forbidden", [c.name])
}

deny contains msg if {
    some c in object.get(input, "containers", [])
    sc := object.get(c, "securityContext", {})
    object.get(sc, "allowPrivilegeEscalation", true) != false
    msg := sprintf("%s: allowPrivilegeEscalation must be false", [c.name])
}

deny contains msg if {
    some c in object.get(input, "containers", [])
    sc := object.get(c, "securityContext", {})
    caps := object.get(sc, "capabilities", {})
    not "ALL" in object.get(caps, "drop", [])
    msg := sprintf("%s: drop ALL required", [c.name])
}

deny contains msg if {
    some c in object.get(input, "containers", [])
    sc := object.get(c, "securityContext", {})
    object.get(sc, "readOnlyRootFilesystem", false) != true
    msg := sprintf("%s: rootfs must be read-only", [c.name])
}

deny contains msg if {
    some c in object.get(input, "containers", [])
    sc := object.get(c, "securityContext", {})
    object.get(sc, "seccompProfileType", "") != "RuntimeDefault"
    msg := sprintf("%s: seccomp must be RuntimeDefault", [c.name])
}
~~~

Đây là logic demo trên **input chuẩn hóa** với `seccompProfileType` đã được trusted harness resolve từ Pod/container-level precedence; nó **không** xử lý trực tiếp raw Kubernetes Pod schema, init/ephemeral containers, OS-specific branches hoặc Localhost profiles. Không dùng code này làm gate production nếu chưa bổ sung input schema validation, mọi containers, exceptions và bundle identity verification. `readOnlyRootFilesystem` là custom organizational rule, không phải PSS Restricted built-in requirement.

### 20.4. Fixture hợp lệ

~~~json
{
  "kind": "Pod",
  "os": "linux",
  "containers": [
    {
      "name": "app",
      "securityContext": {
        "privileged": false,
        "allowPrivilegeEscalation": false,
        "capabilities": { "drop": ["ALL"] },
        "readOnlyRootFilesystem": true,
        "seccompProfileType": "RuntimeDefault"
      }
    }
  ]
}
~~~

Lưu fixture này thành `pod-allowed.json` trong lab riêng. Tạo `pod-denied.json` bằng cách **chỉ** đổi `readOnlyRootFilesystem` thành `false` để đo rule tương ứng. Tạo fixture khác đổi `drop:["ALL"]` thành `drop:[]`, rồi một fixture có `privileged:true`; mỗi lần đổi một yếu tố.

### 20.5. Chạy test

~~~sh
# Trong thư mục sandbox có OPA và các file từ mục 20.3–20.4.
opa version
opa eval -f pretty -d policy.rego -i pod-allowed.json 'data.ctr_governance.deny'
opa eval -f pretty -d policy.rego -i pod-denied.json 'data.ctr_governance.deny'
~~~

**Kết quả kỳ vọng:** fixture allowed trả tập `deny` rỗng; fixture denied trả thông báo rootfs. **Lưu ý quan trọng:** `opa eval` có thể exit code 0 khi query trả deny khác rỗng (vì đó là evaluation thành công). CI phải kiểm **giá trị output/decision**, không chỉ exit status. Syntax/features phụ thuộc OPA version: nếu runner không hỗ trợ Rego v1, ghi NOT EXECUTED và nâng toolchain sandbox; không đẩy code chưa test lên production.

### 20.6. Bài kiểm security của chính test harness

1. Input thiếu `kind` phải fail closed.
2. Input thiếu `containers` phải bị reject.
3. Input có init container privileged nhưng harness **không** đưa init vào normalized list là một **coverage gap**, không phải rule PASS.
4. Input tự khai `"policyRelease":"approved"` không được tin; engine cần load signed artifact.
5. Một fixture allow không chứng minh webhooks đang được gọi khi workload deploy.

### 20.7. Evidence record mẫu

~~~text
LAB B RESULT
Control IDs: CTR-PRIV-001, CTR-ROOTFS-003
Policy source commit: <GIT_SHA>
Policy source SHA-256: <HASH>
OPA version: <VERSION>
Fixtures: pod-allowed.json, pod-denied.json
Expected allow: no deny
Actual allow: <OUTPUT>
Expected deny: rootfs message
Actual deny: <OUTPUT>
Policy released/deployed to production? NO
Gaps: raw Pod schema, init/sidecar/ephemeral, OS branch, runtime
Decision: PASS / FAIL / UNKNOWN
~~~

**PASS:** người học chạy/diễn giải được fixtures với toolchain hợp lệ, không nhầm evaluation success với policy compliance và không claim runtime validation.

## 21. Lab C — Đọc policy versions và resource identity trên Kubernetes sandbox

### 21.1. Mục tiêu

Thu **cấu hình hiện tại** của Namespace PSA labels, Pod/controller revision, image và ServiceAccount bằng lệnh read-only. Ghi rõ thông tin nào chỉ phản ánh **current state**, không phải historical policy. Không cần cluster-admin, không đọc Secrets hoặc dữ liệu ứng dụng.

### 21.2. Prerequisites

Cluster context đã được giảng viên cấp, namespace `container-governance-lab` tồn tại và có workloads demo. Các lệnh phải chạy dưới read-only RBAC, được kiểm context trước; nếu namespace/node không tồn tại hoặc thiếu quyền, ghi `NOT AVAILABLE` và làm phần offline.

### 21.3. Kiểm context và namespace policy

~~~sh
kubectl config current-context
kubectl get namespace container-governance-lab \
  -o jsonpath='{.metadata.uid}{"\n"}{.metadata.resourceVersion}{"\n"}{.metadata.labels.pod-security\.kubernetes\.io/enforce}{"\n"}{.metadata.labels.pod-security\.kubernetes\.io/enforce-version}{"\n"}'

kubectl -n container-governance-lab get pods -o wide
kubectl -n container-governance-lab get deployments -o wide
~~~

Label output có thể trống; PSA policies có thể được cấu hình bằng admission defaults/exemptions hoặc cơ chế khác, vì thế không suy “không có enforcement” chỉ từ output thiếu label. `resourceVersion` là token object version, không phải policy release.

### 21.4. Read-only record cho một Pod

~~~sh
# Thay <POD_NAME> bằng tên Pod lab hợp lệ; không dùng tên sản xuất.
kubectl -n container-governance-lab get pod <POD_NAME> \
  -o jsonpath='{.metadata.name}{"\t"}{.metadata.uid}{"\t"}{.metadata.resourceVersion}{"\n"}{.spec.serviceAccountName}{"\n"}{range .spec.containers[*]}{.name}{"\t"}{.image}{"\n"}{end}{range .status.containerStatuses[*]}{.name}{"\t"}{.containerID}{"\t"}{.imageID}{"\n"}{end}'
~~~

Không đổ toàn bộ env, SecretRefs hay annotations vào báo cáo khi không cần. `imageID` có format khác theo runtime/CRI, chưa chắc là selected child digest; ghi rõ chưa đối chiếu nếu thiếu registry runtime evidence.

### 21.5. Không tự nhận biết policy release qua PSA label

PSA label cho profile/version, nhưng không cho biết custom VAP/OPA/Kyverno bundle digest hoặc registry admission rules. Với những thành phần này, cần platform owner cung cấp controller status, bundle revision và decision log được phân quyền. Không tự đọc CRD/cluster secrets nếu ngoài scope.

### 21.6. Câu hỏi

1. Output namespace hôm nay có chứng minh value ngày trước không?
2. `resourceVersion` có thay signed policy bundle digest không?
3. Pod UID thay thế Pod name khi nối với audit log vì sao?
4. Pod có `image: repo:tag` đã xác định chính xác image bytes chưa?
5. Vì sao current Pod spec vẫn chưa chứng minh kernel enforcement?

**PASS:** lập bảng declared/current state cùng limitations, không bịa policy revision hoặc historical decisions.

## 22. Lab D — Kiểm chứng admission bằng server-side dry-run (chỉ sandbox)

### 22.1. Mục tiêu

Thử **một manifest Pod an toàn và một manifest cố ý vi phạm rule**, ghi allow/deny/warn và admission context khi API server hỗ trợ server-side dry-run. Không persist resource, không chạy container, không đổi namespace policy hoặc webhook. Nếu namespace không được phép dry-run CREATE, dùng static review và đánh `NOT EXECUTED`.

### 22.2. Conditions

- Namespace test có PSS/admission rule đã được quản trị và giảng viên xác nhận.
- Người học được cấp đủ quyền cho dry-run request; không cluster-admin.
- Webhooks có hỗ trợ dry-run theo `sideEffects` config phù hợp; một webhook không tương thích có thể khiến dry-run fail trước khi có policy decision.
- Image references là placeholder hoặc approved image; dry-run không pull image/chạy Pod.
- Chỉ dùng manifest test không có Secret/env/token.

### 22.3. Một manifest cho Pod Restricted Linux

~~~yaml
# Chỉ là file lab nếu được giảng viên chấp thuận.
apiVersion: v1
kind: Pod
metadata:
  name: policy-check-good
  namespace: container-governance-lab
spec:
  os:
    name: linux
  nodeSelector:
    kubernetes.io/os: linux
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: "registry.example.invalid/sandbox/demo@sha256:<IMAGE_DIGEST>"
      command: ["/bin/sh", "-c", "true"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests: {cpu: 10m, memory: 16Mi}
        limits: {memory: 64Mi}
~~~

Image/digest là placeholder, không hợp lệ để chạy; chỉ thay bằng approved image nếu lab thực sự cần. Chỉ dùng `kubectl --dry-run=server`, **không** thực hiện `kubectl apply` thông thường.

### 22.4. Lệnh và negative fixture

~~~sh
kubectl config current-context
kubectl apply --dry-run=server -f good-pod.yaml -o name

# bad-pod.yaml là bản sao lab trong đó
# securityContext.capabilities.drop bị bỏ khỏi container.
kubectl apply --dry-run=server -f bad-pod.yaml -o name
~~~

Nếu namespace `enforce=restricted` thực sự áp, manifest thiếu `drop: ["ALL"]` có thể bị PSA reject. Nhưng nếu namespace chỉ `warn`/`audit`, server dry-run có thể thành công với warnings/audit annotations. Nếu một custom policy chỉ áp với `CREATE` mà `kubectl apply` dùng server-side dry-run PATCH trên object đã tồn tại, có thể khác behavior; dùng tên test mới và ghi operation trong evidence.

### 22.5. Ghi rõ kết quả và giới hạn

| Quan sát | Giải thích có thể | Không nên kết luận |
| --- | --- | --- |
| Good dry-run accepted | Manifest vượt các admissions áp lên request đó | Image đã chạy / runtime seccomp hiệu lực |
| Bad dry-run denied với rule ID | Admission đã chặn request theo rule | Mọi Pod/namespace đều được chặn |
| Bad accepted kèm warning | Mode warn/audit hoặc custom rule không enforce | “Đã chặn” |
| Cả hai fail vì webhook sideEffects/timeout | Hạ tầng dry-run/admission có vấn đề | Rule logic đã PASS/FAIL |
| API RBAC 403 | Caller không có quyền | Policy không hoạt động |

### 22.6. Evidence

Ghi UTC timestamp, context, namespace, manifests hashes, policy/PSA version nếu biết, exact operation, response/error/warning, engine/controller logs nếu platform cấp và request/correlation ID. **Khả năng server-side dry-run PASS không thay runtime/cluster-wide proof**.

## 23. Lab E — Docker/OCI: nối image identity với phiên bản policy

### 23.1. Mục tiêu

Quan sát **image config ID, RepoDigests và index/child manifest metadata** bằng Docker CLI hoặc công cụ OCI read-only. Liên kết digest đó với policy evaluation records giả mà **không chạy image chưa tin cậy**, không push registry và không tạo file ngoài sandbox.

### 23.2. Điều kiện

Docker context trỏ host sandbox đã được cấp quyền, image approved sẵn có. Docker daemon access là quyền nhạy cảm trên host; không dùng nếu ngoài phạm vi. Registry demo/private read-only có thể cần authentication do giảng viên cấp; không in token/credential trong log.

### 23.3. Quan sát local image metadata

~~~sh
docker context show
docker image ls --digests --no-trunc

# Thay <APPROVED_IMAGE_ID> bằng image ID thật trong sandbox.
docker image inspect <APPROVED_IMAGE_ID> \
  --format '{{json .Id}} {{json .RepoDigests}} {{json .Os}} {{json .Architecture}}'
~~~

`.Id` thường là content digest của image config, **không tự đồng nghĩa manifest digest hoặc root OCI index digest**; `.RepoDigests` cho references có digest mà local engine biết. Không dùng mỗi output này để tuyên bố đã verify tất cả multi-platform children.

### 23.4. Quan sát remote index read-only (khi được phê duyệt)

~~~sh
# Registry demo, read-only; không chạy image.
docker buildx imagetools inspect \
  registry.example.invalid/lab/demo@sha256:<APPROVED_INDEX_DIGEST>

docker buildx imagetools inspect --raw \
  registry.example.invalid/lab/demo@sha256:<APPROVED_INDEX_DIGEST>
~~~

Nếu registry không tồn tại/không cho truy cập, dùng OCI fixture giả từ giảng viên, không tạo credentials để cố truy cập. Với Linux amd64/arm64/Windows images cần đánh giá **child digest/platform** và scan/SBOM/provenance riêng, không coi index-level policy PASS tự chứng minh every child scanned.

### 23.5. Evidence mapping exercise

~~~text
Approved policy:
  controlId: CTR-IMG-002
  policyRelease: img-trust-v1.8.0
  bundleDigest: sha256:<POLICY_HASH>

Approved image:
  repository: registry.example.invalid/lab/demo
  indexDigest: sha256:<INDEX_HASH>
  linux/amd64 childDigest: sha256:<CHILD_A>
  linux/arm64 childDigest: sha256:<CHILD_B>
  signatureVerifier: approved-verifier
  provenanceRef: EV-BUILD-001

Runtime observation:
  Pod UID: <POD_UID>
  node: linux/arm64 node
  observed imageID: <RUNTIME_REFERENCE>
  selected child digest verified?: UNKNOWN
~~~

### 23.6. Câu hỏi

1. Policy bundle digest và image digest có giống nhau không?
2. RepoDigests đủ để xác định child được chọn ở mọi runtime không?
3. Nếu selected child digest chưa kiểm, verdict nào là phù hợp?
4. Nếu scan report được gắn theo tag mutable, khi tag thay kết luận cũ còn hiệu lực không?
5. Nếu signature verify PASS nhưng scanner unsupported arm64, quyết định release nào an toàn?

### 23.7. PASS

Phân biệt đúng artifact identities, không claim registry/runtime proof khi chỉ có local image config, đánh UNKNOWN cho missing coverage và ghi source/time/owner cho evidence.

## 24. Lab F — Tái dựng quyết định từ audit/decision logs giả

### 24.1. Mục tiêu

Dựa trên bảng log **giả lập**, xác định chính sách hiệu lực tại từng thời điểm, nhầm lẫn giữa rollout release và request evaluation, và phát hiện một khoảng không thể chứng minh.

### 24.2. Dataset giả (UTC)

~~~text
09:00:00  GIT   PR-51 merged commit C2: policy release v2.4.0
09:02:00  CI    bundle B2 digest sha256:<H2> signed
09:04:00  DEP   engine replica r1 loaded B2 (v2.4.0)
09:04:30  DEP   engine replica r2 still B1 (v2.3.1)
09:05:00  AUDIT request A auditID A1 CREATE Pod payments/api-canary
09:05:01  DEC   request A handled by r2, policy v2.3.1, allow
09:06:00  AUDIT request B auditID A2 CREATE Pod payments/api-canary-2
09:06:01  DEC   request B handled by r1, policy v2.4.0, deny, rule CTR-PRIV-001
09:08:00  DEP   all replicas loaded B2 (v2.4.0)
09:09:00  NS    PSA namespace payments enforce=restricted
09:11:00  AUDIT request C auditID A3 CREATE Pod payments/api-canary-3
09:11:01  DEC   request C result=allow, engineRevision=MISSING
09:14:00  SIEM  request C ingested in evidence store
~~~

### 24.3. Nhiệm vụ

1. PR merge lúc 09:00 có chứng minh request A dùng v2.4.0 không?
2. Tại sao A allow nhưng B deny khi đều trong một cluster?
3. Request C có thể gắn engine revision nào? Mức chắc chắn?
4. Đặt thứ tự theo event time hay SIEM ingestion time?
5. Lúc 09:06 có thể gọi cluster “toàn bộ đã deploy B2” không?
6. Bằng chứng nào cho biết request C được PSA hay custom admission đánh giá?
7. Một screenshot dashboard “all green at 09:15” có tái dựng A và B không?
8. Bắt buộc ghi evidence gaps, owners ở đâu?

### 24.4. Đáp án

**A** dùng v2.3.1 theo decision log r2; **B** dùng v2.4.0 trên r1. Chỉ 09:08 mới có deployment claim “all replicas loaded B2” theo dataset; điều đó vẫn chưa là bằng chứng mọi request match policy. **C** có thể kỳ vọng B2 nhưng engineRevision bị thiếu; phải ghi `VERSION_UNCERTAIN` cho request C trừ khi có independent corroboration. SIEM nhận C lúc 09:14 không làm event xảy ra 09:14. PSA `restricted` từ 09:09 là một layer khác custom engine. Screenshot sau sự kiện không thay source logs.

### 24.5. Phiếu reconstruction

~~~text
REQUEST: A1 / A2 / A3
Event UTC:
Audit event source/ID:
Kubernetes API request, principal, resource:
Admission engine/revision:
Approved signed policy release and digest:
Namespace PSA mode/version at that time:
Decision / reason / matched exception:
Ingestion/retention evidence:
Confidence: CONFIRMED / PROBABLE / UNKNOWN
Missing evidence and responsible owner:
~~~

### 24.6. PASS criteria

Học viên không áp policy version hiện tại vào lịch sử, nhận ra rolling deployment window và không biến `engineRevision=MISSING` thành PASS.

## 25. Lab G — Tabletop: ngoại lệ hết hạn và webhook fail-open

### 25.1. Tình huống

Một SaaS production cluster có:

- Policy `CTR-PRIV-001` release v2.4.0 cấm privileged app containers.
- Exception `EXC-2026-014` chỉ cho phép init container của `payments/invoices-worker` sử dụng `CAP_CHOWN` đến 12:00 UTC ngày 14/12.
- 11:45 UTC webhook latency tăng, logs cho thấy timeout; webhook `failurePolicy: Ignore` ở một cluster.
- 12:01 UTC một workload khác tạo Pod privileged và API trả thành công.
- 12:03 UTC dashboard chỉ hiển thị “policy healthy” vì số denials gần bằng 0.
- 12:10 UTC collector audit bị lỗi; 15 phút sự kiện không được lưu tập trung.

Các timestamps và hệ thống **giả định**.

### 25.2. Vai trò

**Policy owner:** kiểm scope/version và exception expiry. **Platform/SRE:** xem webhook/PSA health, failurePolicy, availability risk. **IR:** đánh giá privileged Pod và khả năng exploit. **Evidence lead:** đánh dấu log gap và bảo toàn những nguồn còn. **IC:** quyết định incident/severity/containment nếu có compromise indicators.

### 25.3. Câu hỏi bắt buộc

1. Policy “healthy” nghĩa gì nếu webhook timeouts xảy ra?
2. `failurePolicy: Ignore` tạo enforcement gap gì?
3. Exception hết hạn có còn áp sau 12:00 không?
4. Pod privileged thuộc workload khác có thể dùng exception của `invoices-worker` không?
5. Nếu API response thành công nhưng thiếu admission decision log, verdict nào?
6. Log gap 12:10–12:25 phải được báo cáo ra sao?
7. Có nên tắt tất cả webhook hoặc tự đặt `failurePolicy: Fail` ngay trong production?
8. Có thể rollback policy v2.3.1 mà không có risk/availability review không?
9. Ai phải phê duyệt remediation, restart/canary/traffic changes?
10. Những evidence nào cần giữ và trường nào phải redact?

### 25.4. Hướng giải

Webhook `failurePolicy: Ignore` có thể cho API request tiếp tục nếu webhook lỗi, nghĩa là không chứng minh control được enforce với những requests đó. Exception hết hạn phải bị loại khỏi matching; không áp scope rộng sang workload khác. Request 12:01 được tạo thành công dù không có decision source đáng tin: đây là **suspected enforcement bypass/control gap**, mức risk tăng vì privileged; cần incident escalation theo policy nếu có evidence actor trái phép/host risk.

Platform owner phải bảo toàn admission configuration, controller logs, kube-apiserver audit, policy release, Pod spec/image/node và rollout timeline; kiểm có request bypass hay không, rồi chọn mitigation cân bằng availability. `failurePolicy: Fail` có thể gây API outage nếu webhook mất sẵn sàng; việc chuyển mode cần HA/canary/change approval, không bật tắt một cách tùy tiện. Collector gap là **missing evidence**, không được báo 100% log completeness. Không cho exception scope/workload khác.

### 25.5. Rubric

| Tiêu chí | Điểm |
| --- | ---: |
| Nhận diện fail-open và không nhầm “healthy” với enforce | 2 |
| Kiểm exception expiry/scope | 2 |
| Phân biệt log gap và true allow | 2 |
| Quyết định triage/containment có owner/authority | 2 |
| Evidence/custody/rollback có kế hoạch | 2 |
| **Tổng** | **10** |

## 26. Bảo mật evidence pipeline chính nó

### 26.1. Threat model cho audit/evidence

Attacker có thể:

- Gây quá tải admission/logging để log bị drop.
- Tắt agent/collector hoặc đổi namespace selector.
- Xóa/sửa log nếu có storage IAM rộng.
- Đưa record giả vào SIEM để tạo “PASS” không có source.
- Làm lệch thời gian node hoặc lợi dụng ingestion delay.
- Truy cập logs chứa credentials/customer data.
- Thay signing key/manifest hoặc sửa retention/legal hold.

Thiết kế defense-in-depth cho evidence pipeline giống các workloads quan trọng.

### 26.2. Các kiểm soát đề xuất

- Tách quyền collector đọc nguồn với quyền append evidence; auditor read-only.
- Bật audit access vào evidence store, alert cho delete/retention change.
- Signed manifests hoặc tamper-evident append sequence, lưu trust roots/verification path.
- Monitor heartbeat, queue lag, failed exports, retry/dead-letter và coverage theo source.
- Đồng bộ thời gian UTC và lưu client/server/ingestion timestamps.
- Encrypt at rest/in transit, short-lived credentials, scoped identity.
- Redaction và minimization ở pipeline; kiểm bản gốc đúng nơi an toàn.
- Backup/restore/drill cho evidence store, legal hold và retention lifecycle.
- Sử dụng schema validation, duplicate detection, referential integrity checks.

### 26.3. Completeness không chỉ là số dòng

Nếu audit export có 100.000 dòng nhưng bỏ 15 phút lúc policy bị bypass, **bằng chứng có gap nghiêm trọng**. Cần coverage manifest:

~~~text
source=kube-apiserver-audit
cluster=prod-cluster-a
window=2026-12-01T00:00Z..2026-12-02T00:00Z
expected=event stream from approved audit backend
observed=continuous except 12:10Z..12:25Z
gap=15 minutes
cause=collector failure, under investigation
owner=platform-observability
decision=UNKNOWN for actions during gap
~~~

### 26.4. Không lưu credentials để “chứng minh hết lộ”

Evidence nên lưu reference tới Secret, principal, access event, audience/scope và rotation status; không lưu actual token/password. Nếu một log vô tình chứa token, hạn chế truy cập, redact derived copy và báo credential owner rotate; raw evidence vẫn được xử lý theo IR/retention policy.

## 27. Mười kịch bản quản trị sai và cách kiểm chứng

### 27.1. Kịch bản A — Git đã merge nhưng production vẫn dùng rule cũ

**Tín hiệu:** PR đã được duyệt, CI xanh, nhưng controller deployment chưa sync. **Rủi ro:** báo cáo audit lấy commit mới làm policy đã enforce. **Kiểm:** signed bundle digest, deployment status per cluster/replica, decision log engine revision và rollout timestamp. **Hành động:** fix promotion/rollout, giữ rõ khoảng time window và rerun negative conformance, không sửa evidence lịch sử.

### 27.2. Kịch bản B — Rollout policy không đồng nhất giữa replicas

**Tín hiệu:** cùng một manifest lúc thì được allow, lúc bị deny. **Rủi ro:** enforcement phụ thuộc replica được gọi. **Kiểm:** admission engine instance ID/version, request auditID, rollout convergence, webhook service endpoints. **Hành động:** stop/complete rollout có kiểm soát, audit affected requests, giữ per-replica events và thiết kế HA/atomic promotion phù hợp.

### 27.3. Kịch bản C — PSS version dùng `latest` sau cluster upgrade

**Tín hiệu:** Pod bị reject sau nâng Kubernetes dù custom Rego không đổi. **Rủi ro:** không tái hiện được điều kiện ở thời điểm trước upgrade. **Kiểm:** Kubernetes version, namespace enforce-version/warn/audit labels, PSS policy changes và admission response. **Hành động:** pin version phù hợp, test compatibility/migration, log upgrade policy impact.

### 27.4. Kịch bản D — Webhook có `failurePolicy: Ignore` nhưng dashboard green

**Tín hiệu:** deny events giảm về 0 cùng lúc webhook errors tăng. **Rủi ro:** request có thể không được policy evaluate. **Kiểm:** API admission errors, webhook timeouts, request/decision ratio, failurePolicy, controller readiness. **Hành động:** incident/control-gap triage, đánh giá chuyển failurePolicy theo HA/SLO plan, audit workloads accepted during gap.

### 27.5. Kịch bản E — Exception không có ngày hết hạn

**Tín hiệu:** policy dùng selector whitelist namespace chung nhiều năm. **Rủi ro:** quyền thừa trở thành mặc định, khó audit. **Kiểm:** exception ID/approval/scope/expiry, decision logs và owner. **Hành động:** yêu cầu time-bound scope, migration plan, compensating controls; loại exception hết hạn theo change control.

### 27.6. Kịch bản F — Evidence chỉ ghi image tag

**Tín hiệu:** scan dashboard `payments:1.2 PASS` nhưng tag đã rebuild. **Rủi ro:** report đang nói về bytes khác với Pod chạy. **Kiểm:** immutable image/index/child digests, SBOM/scanner subject, release CI record, runtime imageID. **Hành động:** rebind reports đúng digest; quét/revalidate khi digest thay.

### 27.7. Kịch bản G — Runtime Linux arm64 không có telemetry

**Tín hiệu:** tất cả amd64 tests PASS, một phần nodes arm64 chưa cài agent. **Rủi ro:** hệ thống báo 100% coverage sai. **Kiểm:** denominator node/workload OS/arch, agent DaemonSet selectors, CI runner coverage, node/CRI versions. **Hành động:** ghi UNKNOWN và owner cho arm64; bổ sung agent/test, không bỏ arm64 khỏi report.

### 27.8. Kịch bản H — Log có hash nhưng nguồn do workload tự tạo

**Tín hiệu:** app gửi JSON `"policyPassed":true` và SHA-256. **Rủi ro:** có integrity sau khi tạo nhưng không có authenticity. **Kiểm:** collector identity, source event provenance, signed engine decision, audit correlation. **Hành động:** reject self-attested evidence khi nguồn không được trust; dùng independent collection.

### 27.9. Kịch bản I — Namespace label bị hạ khỏi Restricted

**Tín hiệu:** `pod-security.kubernetes.io/enforce` đổi từ `restricted` sang `baseline` ngoài change request. **Rủi ro:** namespace cho phép Pods có privilege rộng hơn; existing Pods có thể không bị re-evaluate. **Kiểm:** audit namespace UPDATE/PATCH, principal, resourceVersion, previous labels, timeline, Pod creations trong window. **Hành động:** notify security/platform/IR nếu nghi tampering, bảo toàn evidence trước reconcile; khôi phục mode có kiểm soát và test denial.

### 27.10. Kịch bản J — Evidence storage mất 20 phút dữ liệu

**Tín hiệu:** collector queue lag và thiếu timestamps ngay lúc registry credential bị lạm dụng. **Rủi ro:** kết luận không có push trái phép vì thiếu logs. **Kiểm:** primary source audit/backend, storage ingestion/retention, access logs, other independent logs. **Hành động:** xác định coverage gap, incident response nếu có active indicators, phục hồi từ nguồn tin cậy và ghi UNKNOWN những gì không thể xác minh.

### 27.11. Đúc kết chung

Mọi kịch bản cần trả lời: **control nào**, **release nào**, **engine/namespace nào**, **decision/request nào**, **object và image digest nào**, **time window nào**, **source evidence nào**, **có exception không**, **tác động và owner**. Nếu chưa biết, không bỏ trường mà ghi UNKNOWN và kế hoạch thu thập/khắc phục.

## 28. Troubleshooting: lỗi phiên bản, quyết định và bằng chứng

| Biểu hiện | Phân loại lớp lỗi | Bằng chứng đọc an toàn | Xử lý phù hợp |
| --- | --- | --- | --- |
| PR merged, engine vẫn v1 | Release/promotion drift | Git commit, signed bundle, controller revision | Hoàn thiện promotion, verify effective revision |
| Bundle digest khác approval | Integrity/provenance mismatch | Signed release manifest, actual artifact bytes/hash | Dừng promotion, điều tra build/signing |
| Decision log không có policy ID | Traceability gap | Native logs, engine configuration, audit metadata | Chuẩn hóa records, tăng fields có kiểm soát |
| Pod được allow dù rule deny | Scope/exception/fail-open/old version | Selector, exception, failurePolicy, request ID | Truy vết từng evaluation và audit window |
| Namespace current Restricted nhưng trước đó Baseline | Historical snapshot gap | Namespace audit history, GitOps change record | Dựng lại as-of-time; không dựa current state |
| Dashboard green khi deny count zero | Monitoring metric ambiguity | Traffic/admission request count, webhook health | Theo dõi coverage ratio và errors, không chỉ denials |
| `resourceVersion` đổi liên tục | Kubernetes object lifecycle | Audit history và object metadata | Không coi là policy release |
| PSA `latest` thay behavior sau upgrade | Version pinning | Cluster version, PSS labels/upgrade notes | Chốt version/migration/conformance |
| Secret values trong audit logs | Privacy/evidence pipeline | Access logs, logging level/policy | Restrict/redact, evaluate credential rotation |
| Scan report PASS nhưng child digest thiếu | Scan coverage | Index/child digest, scanner capability, DB time | Quét đúng platform hoặc block release |
| OPA eval exit 0 nhưng `deny` khác rỗng | CI gate bug | Query output/fixtures, exit code semantics | Gate trên decision, thêm regression tests |
| Webhook timeout, `failurePolicy: Ignore` | Availability vs enforcement | API events, webhook config/metrics | Incident/control-gap evaluation, HA/fail behavior plan |
| Audit event không có decision engine revision | Correlation gap | Controller logs, auditID, time and replica evidence | Reconstruct nếu có chứng cứ; còn lại UNKNOWN |
| Timestamps sai thứ tự | Clock/ingestion drift | Source event time, offset, ingest time | Chuẩn hóa UTC và ghi uncertainty |
| Hash verification fail | Integrity failure | Original bytes, manifest/signature, transfer logs | Quarantine evidence, preserve, escalate |
| Evidence expired trước review | Retention failure | Retention policy, object lifecycle, audit logs | Ghi gap, cải thiện policy/legal hold |
| Exception hết hạn nhưng vẫn allow | Exception lifecycle bug | Policy, exception revision, decision logs | Revoke exception, audit affected decisions |
| Nhiều Windows nodes không có Linux seccomp | Incorrect OS branch | OS/arch/node inventory, PSS/admission rules | Windows-specific controls, không gán FAIL sai |
| Kiểm runtime chỉ trên main container | Scope gap | Pod spec init/sidecars/ephemeral, telemetry | Mở rộng coverage theo containers |
| Evidence có hash nhưng không có source identity | Origin not verified | Collector account, log backend, signatures | Không coi hash tự đủ; verify source |
| Rollback khôi phục uptime nhưng mở lại lỗ hổng | Security regression | Old/new policy diff, approved risk/exception | Time-bound rollback, compensating controls |

### 28.1. Không “khắc phục” bằng cách sửa kết quả

Nếu test thiếu dữ liệu, thông báo `UNKNOWN`. Nếu artifact hash mismatch, không copy digest trong approval record cho khớp observed bytes. Nếu deny logic làm app fail, kiểm fixture/impact và thiết kế migration/exception; không tắt rule cho mọi namespace chỉ để dashboard trở lại xanh.

### 28.2. Kiểm tính đúng đắn của audit report

Một báo cáo có thể lỗi dù logs đúng, ví dụ join giữa Pod name và image tag sau khi Pod recreate. Kiểm correlation keys (Pod UID, containerID, digest), time-window boundaries, deduplication và stage semantics. Mỗi chỉ số cần denominator: số requests eligible/observed/evaluated, không chỉ số denies.

### 28.3. Kết quả “not evaluated” đáng theo dõi

Policy có thể không chạy vì selector không match, namespace exemption, webhook timeout, operation không đăng ký hoặc version mismatch. Phân biệt not-evaluated do **out of scope đã duyệt** với not-evaluated do bypass/availability failure. Khi thiếu decision log, không tự suy policy cho phép request.

## 29. Runbook quản trị chính sách và bằng chứng kiểm toán

### 29.1. Khi nào kích hoạt?

- New policy release hoặc rollback có thể thay allow/deny semantics.
- Engine revision mismatch, drift hoặc unauthorized namespace label change.
- Signing/bundle digest mismatch, trust policy changed ngoài approval.
- Webhook fail-open, controller unreachable hoặc decision coverage gap.
- Exception expiry/renewal/mis-scoped exception.
- Evidence integrity hash mismatch, lost logs, collector outage hoặc suspected tampering.
- Audit yêu cầu reconstruct historical policy for a workload/time.
- Incident liên quan privileged Pod, image substitution, SA/RBAC abuse hoặc registry compromise.

### 29.2. Bước 1 — Xác định phạm vi, owner, mức ưu tiên

Ghi control IDs, policy releases, environments/clusters, namespace/workload/node pools, time window và người chịu trách nhiệm. Phân biệt policy-compliance finding với suspected security incident. Nếu có active compromise/credential misuse/data impact, kích hoạt IR/Incident Commander theo policy trước khi tác động môi trường.

### 29.3. Bước 2 — Bảo toàn evidence

- Export approved source release/bundle digest, signatures, PR/approvals.
- Thu controller version/ready/per-replica revision, webhook configs và namespace label histories.
- Thu admission decisions, Kubernetes audit events, CI/registry and runtime evidence.
- Lưu source timestamps và ingestion timestamps, access-controlled immutable references.
- Tạo evidence manifest/hash/signature; redaction bản chia sẻ.
- Khi source log thiếu, ghi gap start/end/owner, không điền record giả.

### 29.4. Bước 3 — Reconstruct và đánh giá tác động

Đối chiếu control requirements, policy version effective at each time, request identity, scope, engine decision, exception and object content. Tìm workloads được allow khi policy đang fail-open hoặc chưa deploy. Với container image, kiểm digest, scan/signature/provenance. Với Kubernetes Pod, kiểm UID/container/node/runtime constraints. Phân loại: benign version lag, policy bug, logging issue, unauthorized change hay actual compromise.

### 29.5. Bước 4 — Chọn khắc phục có kiểm soát

| Vấn đề | Khắc phục khả dĩ | Điều cần xem trước |
| --- | --- | --- |
| Bundle deploy sai | Promote lại signed approved digest | Service availability, rollout ordering, per-replica checks |
| Policy rule quá nghiêm | Sửa code/review hoặc time-bound exception | Blast radius, business case, tests/approval |
| Fail-open | Tăng HA/observability, xem `failurePolicy: Fail` | Risk of API outage, canary and fallback |
| Expired exception | Chặn/revoke đúng scope, migration | Owner, workloads still dependent |
| Namespace PSA drift | Restore approved labels via GitOps | Existing Pod exposure, maintenance impact |
| Evidence loss | Repair collector, retrieve independent sources | Retention, authenticity, incident preservation |
| Signature/hash mismatch | Quarantine artifact/evidence, investigate identity | Không overwrite original source |

Không tự chỉnh cluster-wide policy, webhook, IAM hoặc retention trên production từ lab. Các thao tác ảnh hưởng chạy hệ thống cần IC/platform owner approval.

### 29.6. Bước 5 — Kiểm hồi phục và đóng

1. Schema, positive/negative policy fixtures PASS trên approved toolchain.
2. Signed artifact/release digest được verify.
3. Per-environment/replica engine revisions đồng nhất.
4. Admission negative/positive canaries có result đúng, không gây SLO regression.
5. Audit decision logs có expected fields và coverage window.
6. Runtime security constraints được kiểm theo OS/arch/node pool.
7. Exceptions/expiry vẫn đúng sau promotion; không broad bypass.
8. Evidence package hashes/permissions/retention verified.
9. Monitoring/rollout/rollback references đầy đủ; finding/incident owner đồng ý đóng.

### 29.7. Post-incident improvements

Sau sự cố governance/policy bypass, hỏi vì sao monitoring chỉ theo denial count, vì sao thiếu per-replica version, ai đổi namespace labels, vì sao exception không hết hạn, audit backend đã thiếu retention/collector heartbeat thế nào. Tạo action items có owner, priority, deadline và verification metrics, không chỉ “đào tạo lại người vận hành”.

## 30. Bốn mươi lăm câu hỏi ôn tập và giải đáp

**1. Quản lý phiên bản chính sách giải quyết vấn đề gì?**  
Cho phép xác định control/rule nào được review, đóng gói, triển khai, áp dụng và lưu bằng chứng ở từng thời điểm, thay vì chỉ biết cấu hình hiện tại.

**2. Policy ID khác release ID thế nào?**  
Policy ID định danh một control/rule qua các lần sửa; release ID định danh một bản đóng gói có thể chứa nhiều policy.

**3. Git commit có chứng minh production đã dùng chính sách đó không?**  
Không. Cần signed bundle, promotion/deployment record, engine revision và decision evidence.

**4. SHA-256 của policy bundle chứng minh điều gì?**  
Byte content identity/integrity khi so cùng hash; không xác định tác giả/trust hay engine thực đã tải.

**5. Tại sao cần ký bundle?**  
Để verify artifact theo trusted signing identity và chính sách phát hành; vẫn cần review/test logic.

**6. Git release tag có mặc định bất biến không?**  
Không nếu governance/permissions cho phép move/overwrite tag; cần protected tags và immutable artifact references.

**7. SemVer có phải bắt buộc cho OPA policies không?**  
Không. Là quy ước nội bộ hữu ích, cần định nghĩa migration/breaking behavior rõ.

**8. Vì sao Kubernetes `resourceVersion` không phải policy release?**  
Nó hỗ trợ concurrency/watch của một Kubernetes object, không mô tả source bundle/approval history.

**9. PSA `enforce-version=latest` có rủi ro gì?**  
Policy checks có thể thay theo Kubernetes upgrade, gây khó tái hiện historical decision; cần ghi effective version/upgrade record.

**10. Kubernetes audit policy dùng để làm gì?**  
Định nghĩa những API events được audit ở mức nào, không quyết định allow/deny admission.

**11. PSA khác audit policy ở đâu?**  
PSA enforce/warn/audit Pod Security Standards; API audit policy chọn event logging levels/stages.

**12. PodSecurityPolicy còn là cơ chế nên dùng trên Kubernetes mới không?**  
Không. API cũ đã bị loại bỏ từ v1.25; dùng PSA và các admission policies được hỗ trợ.

**13. `warn` và `audit` của PSA có chặn Pod không?**  
Không theo cơ chế enforce; `enforce` mới là mode kiểm chặn theo PSA.

**14. PSS Restricted có luôn bắt `readOnlyRootFilesystem` không?**  
Không; tổ chức cần custom rule nếu muốn rootfs read-only bắt buộc.

**15. Một admission deny chứng minh runtime kernel đã áp seccomp không?**  
Không. Deny chỉ chứng minh request bị từ chối theo policy; runtime enforcement cần evidence khác trên Pod chạy.

**16. Tại sao cần policy engine revision trên decision log?**  
Vì rolling deployments/caches có thể khiến các requests cùng thời điểm được đánh giá bởi rules khác.

**17. Tại sao cần auditID/decision ID?**  
Để correlate request/response và engine evaluation, tránh gán sai decision cho resource.

**18. AuditID của Kubernetes và policy decision ID có luôn giống nhau không?**  
Không, tùy integration; chỉ join khi có trường correlation/timestamp/metadata đáng tin.

**19. Pod name có đủ để liên kết evidence không?**  
Không. Pod có thể bị tạo lại, cần Pod UID/containerID và thời gian.

**20. Image tag có đủ làm source of truth không?**  
Không. Tag mutable; dùng immutable index/child digest khi cần theo platform.

**21. Vì sao scan result phải có scanner DB timestamp?**  
Vulnerability knowledge thay đổi theo thời gian; findings của cùng image digest có thể khác.

**22. Signature image PASS có chứng minh SBOM đầy đủ không?**  
Không. Signature và scanner/SBOM coverage là các controls khác nhau.

**23. Admission webhook timeout với `failurePolicy: Ignore` có rủi ro gì?**  
API request có thể tiếp tục mà không qua evaluation thành công; decision coverage gap.

**24. `failurePolicy: Fail` luôn là lựa chọn không rủi ro sao?**  
Không; webhook outage có thể làm API operations bị chặn. Cần HA, SLO, canary và change approval.

**25. Decision `not-evaluated` có giống allow không?**  
Không. Nó có thể là out-of-scope có duyệt, selector bypass hoặc engine không hoạt động.

**26. `OPA eval` exit code 0 có nghĩa policy PASS không?**  
Không. Evaluation có thể thành công nhưng `deny` chứa findings; CI phải kiểm giá trị kết quả.

**27. Vì sao test fixtures cần negative controls?**  
Để chứng minh rule reject những input xấu cụ thể, không chỉ cho phép input tốt.

**28. Có thể lấy value `"approved": true` do workload tự khai làm evidence không?**  
Không; phải kiểm source trust, artifact approval và engine-produced decisions.

**29. Policy exception hợp lệ cần trường gì?**  
Control ID, scope, risk/owner, approver, lý do, allowed deviation, compensating controls, expiry và audit references.

**30. Exception hết hạn được xử lý thế nào?**  
Hết quyền theo policy, cần renewal review hoặc migration; không mặc định gia hạn.

**31. Vì sao không whitelist cả namespace cho một Pod legacy?**  
Scope quá rộng có thể cho workloads khác bypass; nên hạn theo workload/container/image digest/rule.

**32. “Rollback” có nghĩa về một bản không có rủi ro không?**  
Không. Bản cũ có thể thiếu rule mới; cần time-bound risk acceptance và forward-fix plan.

**33. Evidence manifest khác directory chứa logs thế nào?**  
Manifest định danh nguồn, thời gian, collector, method, hash, gaps, access và retention cho từng item.

**34. SHA-256 của log có chứng minh log gốc do API server tạo không?**  
Không. Hash chỉ ràng buộc bytes sau khi thu; còn cần authenticate source/collector và audit backend.

**35. Chain of custody gồm gì?**  
Collector, collection time/method, evidence ID/hash, storage, transfer/access log và redaction/disposal record.

**36. Khi nào cần legal hold?**  
Khi incident/kiểm toán/pháp lý yêu cầu giữ evidence ngoài retention thông thường, theo người có thẩm quyền.

**37. Không có audit events có chứng minh không có thao tác không?**  
Không. Có thể do audit policy, retention, collector outage hoặc missing scope.

**38. Thời gian ingestion SIEM có dùng thay event time không?**  
Không; cần event timestamp, ingest time và offset/uncertainty để dựng timeline.

**39. Muốn biết policy lúc T, có thể chỉ xem `kubectl get namespace` hôm nay không?**  
Không. Current object không lưu đầy đủ lịch sử; cần audit/snapshots/approval/effective intervals.

**40. Monitoring chỉ có số deny giảm về 0 có là tín hiệu tốt không?**  
Không đủ. Có thể webhook bị bỏ qua; phải so requests eligible/evaluated/errors/latency và engine health.

**41. Có thể đánh 100% policy coverage nếu một số ARM/Windows nodes thiếu agent không?**  
Không. Cần denominator đúng và báo gaps theo OS/architecture.

**42. Kết quả test admission server-side dry-run chứng minh điều gì?**  
Request mô phỏng qua API/admission path được cho phép/từ chối theo context đó, không tạo workload và không chứng minh runtime.

**43. Một signed policy release có cần canary không?**  
Có, vì logic đúng trên fixtures vẫn có thể làm hỏng workload/SLO hoặc interaction với controller thật.

**44. Khi phát hiện log hash mismatch nên làm gì?**  
Preserve original, cách ly evidence, kiểm trust/custody/transfer và escalate, không chỉnh hash cho khớp.

**45. Điều kiện kết thúc một kỳ audit policy đáng tin là gì?**  
Có control catalog/version/approval, signed artifact và effective deployment evidence, complete request/runtime coverage trong scope, exceptions hợp lệ, hashed/custodied logs, gaps/residual risks có owner và quyết định cuối được phê duyệt.

## 31. Checklist production: policy release và evidence audit end-to-end

### 31.1. Control inventory và trách nhiệm

- [ ] Mọi requirement quan trọng cho image/build/registry/Pod/Secrets/RBAC/network/node/runtime có control ID.
- [ ] Từng control có owner, business/risk rationale, severity, environments, OS/arch scope và desired enforcement stage.
- [ ] Mọi control có mapping tới implementation Rego/CEL/PSA/Kyverno/CI/registry/runtime tương ứng.
- [ ] Có source of truth cho catalog và schema validation; không dựa vào spreadsheet cá nhân không được kiểm.
- [ ] Có dependency/owner cho các policy engines và evidence platforms.
- [ ] Có phân vai người viết, reviewer, approver, deployer, evidence collector và auditor.
- [ ] Mọi control override/exception/break-glass có owner và approval path.
- [ ] Không có undocumented policy bypass trong clusters/người dùng/namespace.
- [ ] Control catalog ghi explicit phần không áp dụng cho Windows hoặc platform ngoài phạm vi.
- [ ] Có quy tắc khi nào security validation finding phải nâng thành incident.

### 31.2. Policy-as-code source và phát hành

- [ ] Repository được branch protected, có CODEOWNERS và review độc lập với author.
- [ ] Có change request/ticket, risk impact analysis và rollback plan.
- [ ] Source commit SHA gắn với release ID, code review approval và test evidence.
- [ ] Dependencies/tools/OPA/Kyverno/Kubernetes API versions được pin.
- [ ] Unit tests có positive, negative, missing-data và bypass fixtures.
- [ ] Schema/malformed inputs bị fail closed; tool execution error không thành PASS.
- [ ] Mọi containers/init/sidecar/ephemeral và workloads templates được cover theo policy scope.
- [ ] Policy bundles tạo từ reviewed source, có digest và provenance/identity được verify.
- [ ] Signed release manifest có approvers, timestamp, control IDs, target environment.
- [ ] Artifacts được promote theo immutable digest, không dựa mutable branch/tag.
- [ ] CI/promotion credentials least privilege, tách build/push/sign/release roles.
- [ ] Changes có thể làm khác decision dù tăng PATCH vẫn được impact review.
- [ ] Previous approved release/digest còn được lưu cho rollback có đánh giá risk.

### 31.3. Enforcement deployment và runtime

- [ ] Policy releases được triển khai vào đúng clusters/environments/namespaces.
- [ ] Có bằng chứng per-engine/per-replica revision/digest và effective-from UTC.
- [ ] Webhook match rules, namespace/object selectors, operations/subresources được review.
- [ ] `failurePolicy`/`sideEffects`/timeouts có risk/HA plan; không dùng fail-open vô tình.
- [ ] PSA namespace labels enforce/audit/warn/version pinning và exemption được inventory.
- [ ] `latest`/cluster upgrade thay đổi PSS được audit theo version effective.
- [ ] Kubernetes `metadata.resourceVersion` không bị nhầm với policy release.
- [ ] Có admission positive/negative dry-run hoặc canary theo context và quyền được duyệt.
- [ ] Có runtime conformance cho Pod privileges/seccomp/rootfs/identity theo node OS/arch/CRI.
- [ ] Có validator riêng cho `readOnlyRootFilesystem` nếu đó là control bắt buộc; không dựa PSS Restricted.
- [ ] Windows/Linux policies có branch phù hợp, HostProcess/ContainerUser/ACL kiểm riêng.
- [ ] CNI/NetworkPolicy/SA/registry controls được xác minh ở tầng thực thi của chúng.
- [ ] Exception không làm bypass controllers hoặc resources ngoài scope.
- [ ] Monitoring phát hiện drift/engine unavailability/denial-volume anomalies.

### 31.4. Request/decision traceability

- [ ] Log schema có policy ID, release, bundle digest, engine/revision, evaluation mode.
- [ ] Ghi request identity/auditID/operation/resource/user/time/result/reason code khi nguồn hỗ trợ.
- [ ] Phân biệt allow, deny, warn, audit, error, timeout, not-evaluated và exception-applied.
- [ ] Không gắn Pod UID giả cho admission CREATE bị deny.
- [ ] Quy trình correlating engine decision ID và Kubernetes audit ID được documented/tested.
- [ ] Pod UID/containerID/node/image digest được lưu khi cần nối runtime.
- [ ] Mỗi decision có source log evidence reference và thời gian/collector.
- [ ] Tỷ lệ eligible requests có decision record được theo dõi với denominator rõ.
- [ ] Logs giữa rolling deployment version changes có per-replica correlation hoặc uncertainty.
- [ ] Có thể tái dựng policy effective at time T, không dùng current object thay historic.
- [ ] Outcome `not-evaluated`/`UNKNOWN` không được gộp thành PASS trong dashboard.

### 31.5. Image/SBOM/scan trust

- [ ] Image production references dùng immutable digest, không chỉ tag mutable.
- [ ] Với multi-platform images, index/child mapping và OS/arch scan coverage được ghi.
- [ ] Signature/provenance verification trust roots và subject digests được lưu.
- [ ] SBOM/scan report bind đúng immutable image/child digest.
- [ ] Scanner version/DB timestamp/severity policy/VEX/exception expiry được ghi.
- [ ] Unsupported OS/arch scanner không bị hiểu thành “zero findings”.
- [ ] Registry push/pull/delete logs có principal/time/digest với retention phù hợp.
- [ ] CI/release/registry image identity được correlating với Pod imageID/CRI evidence.

### 31.6. Exception governance

- [ ] Mỗi exception có ID, control ID, policy release, scope, justification và owner.
- [ ] Có security/platform/risk approval theo mức ảnh hưởng.
- [ ] Allowed deviation được giới hạn (container/capability/image digest/namespace), không whitelist quá rộng.
- [ ] Mọi exception có expiration và review schedule.
- [ ] Có compensating controls, migration deadline và notification trước khi hết hạn.
- [ ] Engine decision logs có exception ID khi exception được áp.
- [ ] Exception hết hạn bị chặn theo policy và ảnh hưởng được đánh giá.
- [ ] Rollback từ release mới sang cũ không mặc nhiên kế thừa exceptions.
- [ ] Các exceptions/renewals được lưu history, không chỉnh sửa approvals cũ.

### 31.7. Evidence integrity, privacy và retention

- [ ] Thu tối thiểu source logs needed, không đổ Secret/token/customer payload bừa bãi.
- [ ] Có evidence package ID, source event references, collector/method/time.
- [ ] Hash và verify từng file, manifest có chữ ký/trust root nếu policy yêu cầu.
- [ ] Evidence storage có encryption, access control, separation of duties, audit access.
- [ ] Bản gốc được bảo toàn; normalized/redacted copies có ID/hash/source link riêng.
- [ ] UTC event/collection/ingestion times và clock-skew assumptions được ghi.
- [ ] Retention/legal hold theo data class và yêu cầu pháp lý/hợp đồng nội bộ.
- [ ] Evidence pipeline có heartbeat, lag, drop, retry/dead-letter và gap monitoring.
- [ ] Integrity mismatch hoặc suspected tampering được escalate, không sửa log/hash để hợp thức.
- [ ] Có backup/restore testing, key rotation và disposition approval.
- [ ] Auditor chỉ nhận evidence scope được phép và có field-level redaction.

### 31.8. Báo cáo và đóng kỳ kiểm toán

- [ ] Báo cáo gắn control IDs với release digests, effective deployments, decisions và runtime evidence.
- [ ] Coverage có denominator per cluster, namespace, node OS/arch và workload type.
- [ ] Mọi source/policy unknown được ghi với owner, timeframe và residual risk.
- [ ] Findings có severity, remediation plan, deadline và evidence retest.
- [ ] Audit time window/versions được ghi rõ; không áp policy hiện tại vào quyết định cũ.
- [ ] Exceptions vẫn hiệu lực, approvals đầy đủ và không có bypass chưa phê duyệt.
- [ ] Sign-off của control owner/audit reviewer/IC khi có security incident.
- [ ] Report artifacts được quản lý retention/immutability như evidence.
- [ ] Có kế hoạch review lại khi policy, cluster, runtime, image hoặc audit system thay đổi.

### 31.9. Điều kiện không được ghi PASS

Không ghi “compliant” khi chưa xác minh engine thực đã áp policy release, khi audit/decision logs thiếu nguồn quan trọng, khi webhook fail-open không được điều tra, khi image digest không đúng nguồn, khi exception hết hạn, hoặc khi report bỏ qua OS/architecture/workload types trong scope. Chỉ ghi **PASS trong phạm vi xác minh** và ghi rõ các phần `UNKNOWN`.

## 32. Mẫu báo cáo sẵn sàng kiểm toán

### 32.1. Executive summary tối thiểu

~~~text
CONTAINER POLICY GOVERNANCE — AUDIT PACKET

Audit package ID:
Period (UTC):
Audit owner / reviewer:
Business services and environments covered:
Excluded clusters/platforms with approval:
Control catalog version:
Policy release version(s) and signed digests:
Kubernetes/API/CRI versions (per relevant cluster):

CONTROL COVERAGE
  Controls in scope:
  Controls with approved implementations:
  Clusters/namespaces with effective release evidence:
  Eligible requests:
  Decisions logged:
  Decision log coverage:
  Runtime conformance sampling scope:
  Missing source/OS/arch coverage:

ARTIFACT AND EXECUTION
  Source commit + approval references:
  Signed bundle/provenance verification:
  Engine revision by environment/replica:
  PSA labels and version history:
  Sample admission decisions and audit IDs:
  Pod UID / containerID / image digest mapping:
  Image signature/SBOM/scan coverage:

EXCEPTIONS AND INCIDENTS
  Active exceptions with owners/expiry:
  Expired/overbroad exceptions:
  Fail-open/errors/drift periods:
  Security incidents and findings:
  Risk acceptance/remediation decisions:

EVIDENCE INTEGRITY
  Evidence manifest / signed hash:
  Collector and timestamps:
  Retention/legal hold:
  Redaction/access controls:
  Gap statement with owner:

FINAL DECISION
  PASS / FAIL / UNKNOWN (scope-specific):
  Justification and limitations:
  Remediation owners/deadlines:
  Sign-off / UTC timestamp:
~~~

### 32.2. Control evidence matrix

| Control | Policy version | Enforcement status | Test | Runtime evidence | Exception | Result |
| --- | --- | --- | --- | --- | --- | --- |
| `CTR-PRIV-001` | `v2.4.0` / digest D | Engine per-replica R observed | Deny privileged Pod | Cap/privileged status on sampled workload | None | PASS in sampled scope |
| `CTR-ROOTFS-003` | `v2.4.0` / digest D | Custom rule loaded | Deny writable rootfs manifest | Mountinfo + write test on Linux amd64 | EXC for legacy app | PASS with documented exception |
| `CTR-IMG-002` | `v1.8.0` / digest I | Registry/admission trust engine loaded | Reject unsigned image | ImageID matches signed digest | None | PASS for verified digest |
| `CTR-AUD-010` | `v1.2.0` / digest A | Audit collector available in cluster A | Query event coverage | Missing Windows source in cluster B | Gap open | UNKNOWN |

Đây là **bảng giả định minh họa**, không phải kết quả test đã chạy. Một row PASS phải có evidence IDs, actual values và scope. `PASS with exception` không đồng nghĩa “không còn rủi ro”; exception cần deadline và owner.

### 32.3. Quy tắc tổng hợp verdict

**PASS** khi các controls bắt buộc trong scope có approved version, effective enforcement, test/decision/runtime evidence phù hợp và gaps đã được chấp nhận theo governance. **FAIL** khi có policy bypass/expired exception/required control violation hoặc evidence integrity failure đã xác nhận. **UNKNOWN** khi thiếu tool/access/telemetry, as-of-time engine revision không xác minh được, CI/admission chưa chạy hoặc sample không đủ. Nếu tổ chức dùng trạng thái “Compliant with approved exception”, phải ghi riêng và không che các deviations.

### 32.4. Sample report không được tự điền

Không điền `policy=PASS` chỉ từ giá trị người dùng nhập. Report generator cần verify signed releases, source log references, hash manifests, credential-safe collection và mapping đến control IDs. Trường evidence missing phải hiển thị rõ trong output, không lọc ra vì làm xấu tỷ lệ compliance.

## 33. Tài liệu tham khảo và các điểm cần xác minh theo phiên bản

Các tài liệu dưới đây từ **nguồn chính thức của công nghệ/tiêu chuẩn liên quan** dùng để đào sâu và đối chiếu trước khi áp dụng production. Nội dung bài là kiến thức/thiết kế, không phải kết quả kiểm thử trên một cluster thật. Cần chọn phiên bản tương ứng với môi trường và lưu version/reference trong evidence manifest.

| Nguồn | Nội dung đối chiếu |
| --- | --- |
| [Kubernetes Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) | Audit policy levels/stages, nguồn sự kiện, audit backend và ví dụ rules |
| [Kubernetes Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) | Baseline/Restricted, Linux-only fields, Pod Security version changes |
| [Kubernetes Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) | Namespace enforce/audit/warn labels, policy versions/exemptions |
| [Kubernetes Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) | Thứ tự admission, built-in controllers và API request flow |
| [Kubernetes Extensible Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/) | Webhook match/sideEffects/failurePolicy, request/response and dry-run semantics |
| [Kubernetes ValidatingAdmissionPolicy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/) | CEL validation, binding/actions và version-specific support |
| [Kubernetes RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/) | Least privilege, permissions that enable workload/cluster escalation |
| [Kubernetes Security Checklist](https://kubernetes.io/docs/concepts/security/security-checklist/) | Layered security, workloads, nodes, control plane and policy governance |
| [OPA Policy Language](https://www.openpolicyagent.org/docs/policy-language) | Rego rules, deny sets, schema behavior, unit tests |
| [OPA Bundles](https://www.openpolicyagent.org/docs/management-bundles) | Bundle packaging/distribution, revisions/status and policy update management |
| [OPA Decision Logs](https://www.openpolicyagent.org/docs/management-decision-logs) | Decision evidence fields, logging and data-handling considerations |
| [Kyverno Policy Reports](https://kyverno.io/docs/policy-reports/) | Policy evaluation and reporting model; note reports do not replace all runtime evidence |
| [OCI Image Specification](https://github.com/opencontainers/image-spec) | Image index/manifest/config/digest để định danh artifact theo platform |
| [Sigstore Cosign Verification](https://docs.sigstore.dev/cosign/verifying/verify/) | Artifact signature verification and trust-root considerations |
| [in-toto](https://in-toto.io/) | Supply-chain attestations và provenance concepts |
| [SLSA Specification](https://slsa.dev/spec/v1.1/) | Build provenance, trust levels/requirements và artifact integrity |
| [Docker Engine Security](https://docs.docker.com/engine/security/) | Docker daemon, privileges và container security boundaries |
| [NIST SP 800-53](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) | Security and privacy control families, audit/accountability, config and change management |
| [NIST SP 800-92](https://csrc.nist.gov/pubs/sp/800/92/final) | Log management concepts, collection, retention and operational considerations |
| [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final) | Incident-response planning, governance, detection and improvement |

### 33.1. Những điều không được tự giả định từ docs

- Một release/feature Kubernetes có thể hoạt động khác giữa version/API/gates và cloud provider. Đối chiếu `kubectl version`/cluster version cùng vendor support matrix.
- PSA labels không phải toàn bộ admissions; custom webhooks/VAP/Gatekeeper/Kyverno hoặc provider policies vẫn cần inventory.
- Rego rule sample của bài là input normalized; muốn dùng raw Kubernetes Pod/controller cần schema/precedence review.
- OPA/Kyverno native log formats, bundle metadata, signatures và retention thay theo config/version; normalized schema trong bài không phải format vendor bắt buộc.
- Docker image `.Id` không tự là OCI index digest; registry/CRI resolution có thể khác.
- Audit backend có thể do managed cloud/provider vận hành, retention/log levels không giống cluster self-hosted.
- Không có một retention period pháp lý chung cho mọi dữ liệu/country/industry; policy owner/legal/privacy phải quyết định.

### 33.2. Khi nâng cấp hệ thống cần review những gì?

Kiểm version của Kubernetes/PSA/VAP, admission engines, OPA bundle protocol, audit log schemas, runtime/CRI, node OS/arch, registry signatures, scanners, SBOM/attestation tooling và evidence storage. Mỗi upgrade nên có changelog, replay/fixture tests, canary, per-replica revision verification, evidence completeness check và rollback decision. Đừng dùng `latest` để thay thế version-traceability.

### 33.3. Cách đọc các nguồn một cách thực dụng

Với một finding cụ thể, bắt đầu từ **control ID và engine có trách nhiệm**. Kiểm upstream docs cho field semantics, sau đó kiểm policy source/bundle release nội bộ, deployment status và decision evidence. Nếu không có đủ log/runtime data, ghi UNKNOWN và nhờ owner cung cấp; không gán “đã tuân thủ” dựa một trang tài liệu định nghĩa cơ chế.

## 34. Kết luận: version đúng, evidence đúng đối tượng, đúng thời điểm

**Quản lý phiên bản chính sách** không chỉ là đặt `v1`, `v2` lên tên tệp. Một control hiệu quả phải có yêu cầu và owner; policy-as-code được review/test; release được đóng gói bất biến và ký theo trust policy; triển khai vào đúng engine/cluster/namespace; decision được ghi kèm rule/revision; và evidence có thể đối chiếu với workload, Pod UID, container ID, image digest, OS/architecture và UTC time window.

**Bằng chứng kiểm toán** cần phân tầng. Git commit/chữ ký chứng minh nguồn và artifact theo scope, không chứng minh engine đã enforce; admission allow/deny chứng minh evaluation một request, không chứng minh kernel/runtime tất cả Pods; Kubernetes audit ghi các API operations theo logging policy, không thay logs/syscalls/registry telemetry; hash giúp kiểm file không đổi, không chứng minh nguồn ban đầu trung thực. Từng claim cần nguồn phù hợp và không được kéo dài phạm vi kết luận quá evidence.

Policy governance đáng tin phải trả lời câu hỏi **“chính sách nào thực sự có hiệu lực vào lúc T?”** qua approved releases, per-engine revisions, namespace labels, request IDs, exceptions và lịch sử audit. Nếu một webhook fail-open, replica chưa nâng version, exception hết hạn, registry tag thay digest hoặc collector thiếu 15 phút logs, phải ghi gap và đánh giá tác động; không dùng dashboard “green” thay forensics hay sign-off.

Các lab trong bài chỉ dùng repository/OPA sandbox, lệnh Docker/Kubernetes read-only hoặc admission dry-run, synthetic audit logs và tabletop; không tắt policy, không đọc Secret, không nâng quyền, không mutate production. Bài tập kiểm tra được cả **positive và negative decisions**, cũng như sự khác biệt giữa compliance theo manifest và runtime enforcement. Trong thực tế, remediation/rollout/rollback phải có owner, migration plan, canary, khả năng khôi phục và evidence preservation nếu nghi sự cố.

Trong **DEVSECOPS_CONTAINER_SECURITY**, quản trị nối vòng đời build–registry–Kubernetes–runtime–incident response thành chuỗi truy vết xuyên suốt. Kết quả mong muốn không phải “100% PASS mọi lúc”, mà là **kiểm soát đúng rủi ro, phiên bản bất biến được áp dụng đúng nơi, ngoại lệ có trách nhiệm và thời hạn, bằng chứng độc lập có thể kiểm tra lại, cùng các khoảng UNKNOWN được công khai và xử lý**. Chỉ khi đó báo cáo an toàn mới có giá trị cho kỹ thuật, vận hành, kiểm toán và tổ chức.
