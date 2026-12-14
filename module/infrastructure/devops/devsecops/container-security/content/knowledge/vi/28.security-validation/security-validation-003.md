# Kiểm tra tự động người dùng, quyền, mount và namespace

> **Chương:** Kiểm chứng bảo mật  
> **Mô-đun:** `DEVSECOPS_CONTAINER_SECURITY`  
> **Chủ đề:** Xây dựng các bước kiểm tra tự động, có bằng chứng, cho Linux user/group, privilege và Linux capabilities, Kubernetes ServiceAccount/RBAC, filesystem mounts, Pod/Linux namespaces, image/runtime identity; kết hợp static policy, admission, runtime attestation và negative tests.  
> **Phạm vi thực hành an toàn:** Ví dụ dùng dữ liệu giả, manifest không chứa secrets, Python standard library offline, `kubectl`/Docker **chỉ đọc** trong sandbox được cấp phép. Không chạy container `--privileged`, không mount Docker socket/host root, không SSH node production, không cấp cluster-admin hoặc cài eBPF agent đặc quyền chỉ để làm lab. Các lệnh kiểm tra được mô tả chứ **không được thực thi** khi biên soạn bài.

Một Pod có `runAsNonRoot: true` chưa chứng minh mọi process trong nó không giữ một Linux capability nguy hiểm. Một Dockerfile có `USER 10001` chưa chứng minh container không được mount host filesystem hoặc Docker socket. Một Kubernetes namespace tên `production` cũng không phải Linux kernel namespace, còn `volumeMounts[*].readOnly: true` không tự chứng minh dữ liệu trên backend storage được phân quyền đúng giữa các tenant.

Đây là trọng tâm của bài học: **tự động kiểm chứng từng ranh giới có thể bị vượt qua, không chỉ tìm một vài khóa YAML rồi đánh dấu PASS**. Một kết quả tốt phải trả lời: *cần bảo vệ tài sản nào, policy kỳ vọng gì, manifest khai báo gì, API/admission đã chấp nhận gì, process/runtime thực có gì, negative tests có bị từ chối đúng hay không, và bằng chứng nào còn thiếu?*

Ví dụ hệ thống nhận một Deployment từ CI với image đã ký, scanner không phát hiện critical CVE và Pod Security Admission (PSA) báo hợp lệ. App có thể vẫn có quyền gọi Kubernetes API bằng ServiceAccount không cần thiết, ghi vào một PVC dùng chung, hoặc chạy trên node có các host interfaces khác nhau. Vì vậy security validation cho container/Kubernetes phải **nối bốn nhóm**: người dùng, quyền, mount và namespace; sau đó xem chúng như một tổng thể với threat model cụ thể.

**Nguyên tắc an toàn:** Dùng policy để ngăn các đặc quyền không được phép từ lúc review/admission, dùng kiểm tra runtime để xác thực actual state, dùng audit/negative tests để đo hiệu lực, và báo rõ `UNKNOWN` khi không quan sát được. Không chạy exploit để “chứng minh” một thiết lập có lỗ hổng.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt Dockerfile `USER`, OCI image config `User`, Kubernetes `runAsUser/runAsGroup/runAsNonRoot` và UID/GID hiệu lực trong process.
2. Giải thích Linux real/effective/filesystem UID/GID, supplementary groups, setuid, user namespaces và mapping host/container.
3. Đánh giá `privileged`, `allowPrivilegeEscalation`, Linux capabilities, `seccompProfile`, AppArmor/SELinux và `readOnlyRootFilesystem`.
4. Phân biệt Linux/process privileges với Kubernetes ServiceAccount/RBAC và cloud workload identity.
5. Lập ma trận mount đối với rootfs, `emptyDir`, `hostPath`, PVC, Secret/ConfigMap/projected volumes, `subPath` và runtime sockets.
6. Phân biệt Kubernetes Namespace (API scope) với Linux PID, network, IPC, mount, user và UTS namespaces.
7. Xác định tác động của `hostPID`, `hostIPC`, `hostNetwork`, `shareProcessNamespace` và user namespace `hostUsers` theo version support.
8. Hiểu tại sao các container thường chia sẻ **host kernel**, còn sandbox/VM runtime có lớp boundary khác.
9. Viết static checks áp dụng cho **mọi containers**: app, init containers, sidecars và ephemeral containers, cùng Pod-level settings.
10. Tách các giai đoạn kiểm tra: source manifest, rendered manifests, API admission, persisted object, runtime process/mount/namespace.
11. Thiết kế policy engine với verdict `PASS`, `FAIL`, `NEEDS_REVIEW`, `NOT_APPLICABLE` và traceable evidence IDs.
12. Sử dụng `kubectl auth can-i`, JSONPath/describe metadata, Docker inspect có giới hạn và policy dry-run một cách có phân quyền.
13. Viết negative tests với fixtures sai chủ đích, không cần deploy Pod nguy hiểm.
14. Nhận ra false positives/false negatives do container defaults, image `USER`, admission mutation, runtime handler, CSI/CNI và stale metadata.
15. Bảo vệ dữ liệu và node quyền cao khi thu chứng cứ: không log Secret.data, docker inspect environment, raw tokens, host mounts hoặc process env.
16. Tích hợp validation vào CI, admission, drift scanning và release gates, có exception/expiry và rollback.
17. Thực hành năm lab an toàn: matrix tĩnh, Python offline linter, Docker/K8s read-only inventory, RBAC/namespace tabletop và gate/incident response.
18. Viết báo cáo kiểm chứng có expected vs observed, policy version, asset scope, còn thiếu evidence và owner.

## 1. Kiểm chứng bảo mật khác kiểm tra cú pháp như thế nào?

### 1.1. Bốn tầng chứng cứ

```mermaid
flowchart TD
  A["Source Dockerfile/Helm/Kustomize/POD YAML"]
  B["Render + static security policy"]
  C["Kubernetes API RBAC/admission/persisted Pod"]
  D["Kubelet/CRI/OCI runtime + host kernel"]
  E["Process UID/GID/caps + mounts + Linux namespaces"]
  F["Evidence + negative tests + audit + release decision"]
  A --> B --> C --> D --> E --> F
```

**Tầng 1 — Intent:** Manifest muốn `runAsUser: 10001`.  
**Tầng 2 — API:** Resource đã được admission chấp nhận/có mutation?  
**Tầng 3 — Runtime:** PID 1 và process con thật chạy dưới UID/GID/capabilities/namespace nào?  
**Tầng 4 — Enforcement:** Những thao tác không được phép có bị từ chối theo kỳ vọng (trong môi trường thử nghiệm an toàn), và logs/metrics có chứng minh điều đó?

Một nguồn chỉ chứng minh phạm vi nó quan sát. Kiểm tra Helm values không đủ nếu chart render khác; `kubectl get pod` không cho thấy toàn bộ thực trạng mounts ở host; `id` trong một process không chứng minh RBAC Kubernetes bị hạn chế.

### 1.2. Một số cặp dễ nhầm

| Khái niệm thứ nhất | Không đồng nghĩa với | Lý do |
|---|---|---|
| `USER 10001` trong Dockerfile | Mọi process luôn non-root | K8s/OCI runtime override, setuid helpers, app logic |
| `runAsNonRoot: true` | Mọi loại privilege đều bị khóa | Capabilities, API token, hostPath, storage còn độc lập |
| `privileged: false` | Không có host access | HostPath/runtime socket/caps/host namespaces vẫn cần review |
| `allowPrivilegeEscalation: false` | Không có capability nào | Kiểm soát `no_new_privs`/setuid paths, không xóa mọi quyền hiện hữu |
| `readOnlyRootFilesystem: true` | Không ghi bất cứ nơi nào | Writable volumes/`emptyDir`/PVC vẫn có thể mount |
| `volumeMount.readOnly: true` | Backend storage và replicas đều immutable | Other writers, storage ACL, filesystem semantics |
| Kubernetes Namespace | Linux PID/mount/net/user namespace | API isolation khác kernel isolation |
| `hostNetwork: false` | Có default-deny egress | CNI NetworkPolicy và traffic paths cần kiểm chứng |
| `serviceAccountName: app` | App không có Kubernetes API rights | RBAC/token mount và cloud identity cần kiểm tra |
| Pod `Running` | Kernel policy đã enforce đầy đủ | Runtime evidence/hook/negative tests còn thiếu |

### 1.3. Tách PASS thành nhiều mức

```text
PASS_CONFIG:       Source/rendered manifest đáp ứng static policy.
PASS_ADMISSION:    API admission enforce dự kiến với đúng scope/version.
PASS_RUNTIME:      Effective process/mount/namespace/identity đã quan sát.
PASS_NEGATIVE:     Những hoạt động bị cấm được từ chối trong sandbox.
PASS_OPERATIONAL:  Drift, audit, data protection, exceptions và SLO ổn.

NOT_TESTED:        Chưa có bằng chứng kiểm thử thực tế.
NEEDS_REVIEW:      Trường/nguồn thiếu hoặc policy-dependent.
FAIL:              Một vi phạm quy tắc đã được xác nhận.
```

Một offline linter có thể chứng minh `PASS_CONFIG` trên fixture, **không thể** tự ghi `PASS_RUNTIME` cho cluster thật.

### 1.4. Vì sao kiểm tra nên là threat-driven?

Một container xử lý mã từ bên ngoài cần isolation nghiêm hơn job nội bộ đáng tin. Một Pod database có PVC writable theo nghiệp vụ, trong khi web frontend không nên mount hostPath hoặc SA token. Quy tắc chung “mọi mount đều read-only” sẽ gây lỗi hoặc không có ý nghĩa; tốt hơn là quy định **đúng volume nào được ghi, bởi ai, dưới path nào và trong thời gian nào**.

## 2. Ma trận mục tiêu kiểm tra

### 2.1. Bốn nhóm đối tượng chính

| Nhóm | Câu hỏi | Dữ liệu cấu hình | Dữ liệu runtime |
|---|---|---|---|
| **Người dùng** | Process chạy UID/GID nào, mapping ra host? | Image `User`, `runAs*`, `supplementalGroups` | `/proc/self/status`, `id` nếu có quyền, userns mapping |
| **Quyền** | Kernel caps, privilege, API IAM nào có? | `privileged`, `allowPrivilegeEscalation`, caps, PSA, RBAC | Effective caps, `NoNewPrivs`, runtime observations, API audit |
| **Mount** | Dữ liệu/host path nào được đọc-ghi? | `volumeMounts`, volume types, `readOnlyRootFilesystem` | Actual mounts/mount flags/CSI metadata, access outcome |
| **Namespace** | Process chia sẻ host/Pod/tenant resources nào? | `hostNetwork`/`hostPID`/`hostIPC`/`shareProcessNamespace`/`hostUsers` | Namespace inodes/IDs, runtime handler, node/pod identity |

### 2.2. Phân loại rủi ro theo tài sản

Ví dụ policy cho namespace `orders-prod`:

```yaml
# SECURITY INTENT FIXTURE — không phải Kubernetes resource.
workload_class: web-standard
assets:
  - customer-order-API
  - short-lived-service-token
  - internal-config
expect:
  uid_nonzero: true
  drop_all_capabilities: true
  privileged: false
  allow_privilege_escalation: false
  seccomp: RuntimeDefault
  rootfs_readonly: true
  writable_paths: ["/tmp"]
  host_namespace_sharing: false
  hostpath: forbidden
  service_account_token: not-mounted
  kubernetes_api_access: no-unnecessary-permissions
gates:
  static: mandatory
  admission: mandatory
  runtime: evidence-required
  negative: sandbox-only
```

Policy intent cần được versioned, approved và gắn với workload class, không để app tự thêm annotation miễn kiểm tra.

### 2.3. Vì sao phải kiểm tra nhiều nguồn?

Manifest có thể bị thay qua Helm/Kustomize render, mutating admission, manual `kubectl patch`, ephemeral container update, node runtime defaults hoặc replacement after rescheduling. Nếu CI chỉ kiểm tra một file YAML trong repository, persisted Pod có thể khác. Nếu runtime chỉ kiểm tra `id -u`, sự thay đổi RBAC/host mounts chưa được nhìn thấy.

### 2.4. Các đối tượng cần nằm trong scope

- Workloads: Deployment, StatefulSet, DaemonSet, Job, CronJob, Pod trực tiếp.
- App containers **và** init/sidecars; Kubernetes sidecar hiện có thể được thể hiện dưới initContainers với restart policy theo version.
- Ephemeral containers được thêm qua subresource, có permissions/restrictions khác và cần kiểm tra scope riêng.
- Privileged system Pods: CNI/CSI/monitoring/backup agents, có exception rõ chứ không exclude toàn namespace.
- Linux nodes/container runtime và workloads VM-based/kata/gVisor, nơi host vs guest semantics khác.
- ServiceAccounts, Role/RoleBinding/ClusterRole/ClusterRoleBinding, cloud IAM associations.
- Persistent volumes, hostPath, emptyDir, projected secret/config, CSI, runtime socket mounts.

### 2.5. Audit evidence tối thiểu

Mỗi finding nên có `policy_id`, `policy_version`, workload UID/owner, scope, field path, expected vs observed, source và timestamp, verdict, explanation, remediation/exception owner. Không ghi environment variables/token/Secret.data hoặc full Kubernetes Secret object.

## 3. Một mô hình verdict tự động có thể giải thích

### 3.1. Trạng thái kiểm tra

| Verdict | Dùng khi | Ví dụ |
|---|---|---|
| **PASS** | Có evidence đáp ứng điều kiện trong scope | Container declared `runAsUser: 10001` và policy static yêu cầu UID > 0 |
| **FAIL** | Có vi phạm được chứng minh | `privileged: true` ở standard app |
| **NEEDS_REVIEW** | Thiếu effective context hoặc version-dependent | Image `USER` chưa inspect, `runAsUser` không khai báo |
| **NOT_APPLICABLE** | Control không áp dụng với nền tảng/workload | Linux capabilities rule trên Windows Pod, có evidence `spec.os.name: windows` |
| **NOT_TESTED** | Chưa chạy phase tương ứng | Offline linter không kiểm tra actual OCI process caps |

**PASS là kết luận theo kiểm tra cụ thể**, không phải chứng nhận container tuyệt đối an toàn.

### 3.2. Khi field vắng mặt

Ví dụ `allowPrivilegeEscalation` để trống không tự tương đương `false`; `runAsUser` trống có thể kế thừa Pod securityContext hoặc image user; `seccompProfile` trống có thể do kubelet defaults/version, nhưng static policy vẫn có thể yêu cầu explicit `RuntimeDefault` để tránh drift.

Một linter tốt có thể:

1. Xét Pod-level inheritance.
2. Xét container overrides.
3. Xem policy có đòi explicit fields không.
4. Xem platform/kubelet defaults có documented + verified không.
5. Nếu không xác định effective value, trả `NEEDS_REVIEW`, không `PASS`.

### 3.3. Ghi bằng chứng có thể audit

```json
{
  "check_id": "USER-001",
  "phase": "STATIC_RENDERED",
  "policy_version": "container-validation-v1",
  "resource": {
    "kind": "Deployment",
    "namespace": "orders-prod",
    "name": "orders-api",
    "container": "app"
  },
  "field_path": "spec.template.spec.containers[app].securityContext.runAsUser",
  "expected": "explicit nonzero Linux UID",
  "observed": 10001,
  "verdict": "PASS",
  "source": "synthetic-rendered-manifest",
  "runtime_verified": false
}
```

Đây là record giả, không phải scan output thật. `runtime_verified=false` ngăn việc hiểu nhầm static compliance thành host/runtime proof.

### 3.4. Rule precedence và aggregation

Một resource có 20 PASS và 1 FAIL ở `privileged: true` **vẫn phải FAIL** theo mandatory policy. Nếu không có FAIL nhưng hai controls bắt buộc thiếu evidence, tổng hợp là `NEEDS_REVIEW`. Exception không được mặc định đổi FAIL thành PASS; phải ghi `WAIVED_WITH_OWNER` cùng expiry, compensating controls và phạm vi.

### 3.5. Không dùng một scalar “security score” thay evidence

Tổng điểm 95/100 có thể che một Docker socket RW mount (rủi ro host), trong khi hàng loạt “điểm trừ” thấp có thể chỉ là style choices. Dùng blocking rules theo risk/threat model và báo cụ thể field/evidence. Score tùy chọn chỉ hỗ trợ dashboard, không thay quyết định.

## 4. Kiểm tra người dùng Linux: image, Pod và process thực

### 4.1. Dockerfile `USER`

```dockerfile
# Example only — not an executable build in this lesson.
FROM scratch
USER 10001:10001
COPY app /app
ENTRYPOINT ["/app"]
```

Ví dụ nói image config mặc định chạy UID/GID 10001, **không chứng minh** binary `/app` tương thích `scratch`/static linking hoặc không thực hiện privilege transitions; cũng không ngăn Kubernetes override `runAsUser`.

Image `USER appuser` dùng tên thay numeric ID cần tra user database trong image, với caveats từ runtime; static policy đòi non-root có thể yêu cầu numeric ID hoặc runtime evidence. Không đọc `/etc/shadow` để kiểm tra user.

### 4.2. Kubernetes Pod vs container securityContext

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: identity-example
  namespace: security-lab
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
  containers:
    - name: app
      image: registry.example.invalid/app@sha256:REPLACE_WITH_REAL_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
```

**Chỉ là manifest minh họa**, image digest placeholder không pull được; không deploy trực tiếp. Pod-level `securityContext` cung cấp defaults cho containers khi container-level không override. Với fields hỗ trợ cả hai cấp, container override ưu tiên theo semantics của Kubernetes; phải review *effective* setting từng container.

### 4.3. `runAsNonRoot` khác `runAsUser`

- `runAsNonRoot: true` yêu cầu runtime/kubelet tránh chạy process container dưới root theo kiểm tra tương ứng; có thể fail startup khi image user là root/không xác định.
- `runAsUser: 10001` yêu cầu numeric UID cụ thể.
- `runAsGroup: 10001` quy định primary GID, nhưng không loại supplementary groups.
- Kế thừa `fsGroup`/`supplementalGroups` và image `/etc/group` có thể ảnh hưởng permissions trên volumes; hành vi phải được kiểm tra theo Kubernetes/runtime/version.
- UID 0 bên trong một **user namespace** không luôn là host root; vẫn phải áp policy theo threat model/PSA.

### 4.4. Real/effective/saved/fs UID và groups

Linux processes có real UID, effective UID, saved-set UID và filesystem UID; tương tự GID và supplementary group list. Kiểm tra `id -u` chỉ cho biết effective UID ở context của process chạy lệnh; không chứng minh identity của mọi processes. `/proc/<pid>/status` (nếu được phép) có fields `Uid`, `Gid`, `Groups` và `Cap*`, `NoNewPrivs`, `Seccomp`, nhưng phải xét host vs PID namespace và privileges/LSM restrictions khi đọc.

### 4.5. Kế thừa supplementary groups và PVC

Một process primary GID 10001 vẫn có thể thuộc group khác cho phép đọc PVC/host-mounted files. Kubernetes `supplementalGroupsPolicy: Strict` hỗ trợ giới hạn kiểu merge groups trên những platform/version/node được hỗ trợ; không nên đặt làm universal requirement nếu cluster chưa xác nhận API/node feature support. Khi cần proof, xem effective groups/volume ACL và negative file access tests trong sandbox.

### 4.6. Image name resolution không là security boundary

Image chạy `USER nginx` có thể resolve thành UID khác giữa base images/releases; UID 10001 cũng có thể trùng UID host trên bind mounts nếu không dùng user namespace. Chọn numeric nonzero, explicit GID, volume permissions và userns theo threat model; tránh giả định mọi app có thể chạy arbitrary UID nếu filesystem chưa chuẩn bị.

### 4.7. Cần kiểm tra init/ephemeral containers riêng

```text
Check Pod.spec:
  containers[]:          every app and regular sidecar
  initContainers[]:      initializers and supported restartable sidecars
  ephemeralContainers[]: debug containers added via subresource

For each:
  image/user, securityContext, caps, mounts, privilege flags,
  process identity and authorized exception.
```

Một Pod có app non-root nhưng initContainer chạy privileged/hostPath vẫn tạo attack surface. Nếu policy engine chỉ duyệt `containers[0]`, đó là blind spot.

### 4.8. Mức kết luận thực tế

| Evidence | Kết luận được phép |
|---|---|
| Dockerfile `USER 10001` | Image build intent, cần check final image config |
| OCI image config `User` | Image default identity |
| Rendered Pod `runAsUser: 10001` | Requested effective UID at config level |
| Persisted Pod after admission | Accepted Pod spec on API server |
| Authorized runtime `/proc/.../status` | UID/GID/caps of *observed process* |
| Kernel security/audit events | Có thể thấy credential changes theo hooks/outcomes |

Không xưng “mọi process non-root” nếu chỉ lấy một PID 1 sample.

## 5. Quyền Linux: root, capabilities, no-new-privileges và syscall

### 5.1. Không phải mọi đặc quyền đều nằm ở UID 0

Linux chia nhiều quyền đặc biệt thành **capabilities**. Một process chạy non-root vẫn có thể nhận capabilities theo file/runtime/namespace context, và một process chạy UID 0 nhưng đã drop capabilities có mức quyền khác root với tập quyền mặc định. Đánh giá phải nhìn **real/effective credentials + capability sets + namespaces + kernel/LSM restrictions + mounts**.

Các tập capability thường được mô tả là **Permitted, Effective, Inheritable, Bounding, Ambient**. Một scanner chỉ thấy `capabilities.add` trong manifest không đủ để xác nhận active capabilities trên mọi process: base runtime defaults, bounding set, file capabilities, exec transitions và user namespaces có thể ảnh hưởng.

### 5.2. Một số capability cần review chặt

| Capability | Nguy cơ tùy môi trường | Đánh giá |
|---|---|---|
| `CAP_SYS_ADMIN` | Phạm vi host/kernel actions rộng | Chặn với ordinary app trừ exception có approval |
| `CAP_SYS_PTRACE` | Khả năng quan sát/tác động processes theo restrictions | Không cấp cho app thường |
| `CAP_DAC_OVERRIDE` | Bỏ qua một số file permission checks | Review access tới mounted data |
| `CAP_NET_ADMIN` | Điều khiển networking, rules/interfaces theo namespace | Chỉ platform/CNI scope phù hợp |
| `CAP_SYS_MODULE` | Kernel module operations trong điều kiện cho phép | Rủi ro rất cao trên host |
| `CAP_BPF`/`CAP_PERFMON` | BPF/performance interfaces tùy kernel | Node sensor exception, bảo vệ agent |
| `CAP_CHOWN`/`CAP_FOWNER` | Đổi ownership/bypass một số ownership checks | Hạn chế nơi có hostPath/PVC |
| `CAP_NET_BIND_SERVICE` | Bind cổng privileged trong điều kiện Linux | Có thể có use case riêng, cân nhắc giảm nhu cầu |

Không dùng bảng như một mapping exploit: impact của capability phụ thuộc kernel version, namespace, file permissions, LSM, sysctls và container isolation.

### 5.3. SecurityContext chuẩn cho app không cần Linux capabilities

```yaml
# Fragment của container.securityContext, không phải manifest riêng.
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 10001
  privileged: false
  allowPrivilegeEscalation: false
  capabilities:
    drop: ["ALL"]
  seccompProfile:
    type: RuntimeDefault
  readOnlyRootFilesystem: true
```

Đây là **baseline đề xuất cho app có khả năng tương thích**, không phải bảo đảm tương thích cho mọi CNI, CSI, DB, networking hoặc system DaemonSet. Các ngoại lệ cần được đánh giá theo asset/risk, có owner và expiry.

### 5.4. `allowPrivilegeEscalation: false` không thay `capabilities.drop: ALL`

Trên Linux, `allowPrivilegeEscalation: false` nhằm thiết lập `no_new_privs` cho process theo runtime support; nó ngăn một số đường được thêm quyền trong quá trình exec (ví dụ setuid file/file capabilities) nhưng **không thu hồi mọi capability/credential đã hiện có**. Kubernetes cũng lưu ý field này luôn có hiệu lực true đối với containers chạy privileged hoặc có `CAP_SYS_ADMIN`. Vì thế policy phải kiểm tra kết hợp:

1. `privileged: false`.
2. `allowPrivilegeEscalation: false`.
3. `capabilities.drop` chứa `ALL`.
4. Không `capabilities.add` nguy hiểm; với strict baseline nên không add bất kỳ caps.
5. Non-root UID/GID và filesystem permissions đúng.
6. Seccomp/LSM + mounts + identities riêng.

### 5.5. Lệnh nào có thể kiểm tra effective caps?

Trong môi trường **lab được phép**, `/proc/self/status` cho biết `CapEff`, `CapPrm`, `CapBnd`, `NoNewPrivs`/`Seccomp`, và một công cụ như `capsh --print` có thể hỗ trợ diễn giải khi đã có sẵn. Tuy nhiên, chúng chỉ nói về process hiện tại, không phải mọi processes. Không `kubectl exec` vào Pod production để “đo” nếu chưa được phê duyệt. Với node agent, dùng sanitized telemetry được platform owner cấp.

### 5.6. File setuid và ambient capability

Một binary có setuid bit hoặc file capabilities có thể tác động credentials khi exec nếu kernel/mount/`no_new_privs`/userns/LSM cho phép. Kiểm tra capability configuration static chỉ là một phần; để đánh giá escalation paths cần hiểu file provenance, mounted filesystems, current capability sets, no-new-privs và outcomes. **Không** tạo setuid binary root hoặc sửa file permissions trên host để làm lab.

### 5.7. Ý nghĩa của `privileged: false`

`privileged: false` là yêu cầu nền tảng quan trọng, nhưng app vẫn có thể được mount hostPath nhạy cảm, chạy hostNetwork hoặc dùng ServiceAccount quyền lớn. Kiểm tra nó cần đi cùng `host*` namespace flags, volumeMounts, capabilities và authorization graph. Khi system workload cần privileged, phải audit image/digest, host mounts, service account, update rights, node pool và compensating controls.

### 5.8. Phân biệt intent và hiệu lực

| Tầng | Evidence | Lỗi điển hình |
|---|---|---|
| Source Pod | `capabilities.drop: ["ALL"]` | Mutating controller/Helm override khác |
| Persisted Pod | `privileged: false` | Không kiểm tra init/ephemeral |
| OCI runtime | Effective capability/bounding sets | Runtime defaults/versions không đồng nhất |
| Kernel process | `CapEff`/`NoNewPrivs`/`Seccomp` | Lấy PID không đúng container/process |
| Negative sandbox test | Permission denied khi access tài sản giả | Test có thể bị deny bởi một control khác, không xác nhận riêng capability |

## 6. Seccomp, AppArmor/SELinux và giới hạn của kiểm chứng

### 6.1. Seccomp giảm syscall surface, không cấp quyền

`seccompProfile.type: RuntimeDefault` yêu cầu dùng profile mặc định của container runtime cho container theo Kubernetes semantics. **Profile mặc định không được đảm bảo giống nhau** giữa containerd/CRI-O/runtime version; không được viết “RuntimeDefault luôn block syscall X” nếu không đo trên target runtime.

`Unconfined` loại bỏ lớp filtering đó theo semantics tương ứng và thường vi phạm baseline cho standard workloads. `Localhost` đòi profile tồn tại trên node theo cấu hình và kubelet/runtime support; chỉ thấy tên file trong YAML không chứng minh profile thực đã được nạp trên mọi node.

### 6.2. Pod-level và container-level seccomp

```yaml
spec:
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.invalid/api@sha256:REPLACE_WITH_REAL_DIGEST
      securityContext:
        runAsNonRoot: true
        allowPrivilegeEscalation: false
```

Đây là fragment minh họa (Pod object cần metadata và các fields khác). Kiểm tra effective profile: container securityContext có override không? Pod-level có áp cho mọi loại container liên quan không? Admission có mutation? Node/runtime có hiện thực đúng profile không?

### 6.3. AppArmor/SELinux

AppArmor và SELinux là các Linux Security Module (LSM) có thể hạn chế file/process/network operations theo policies. Tùy Kubernetes/kernel/version, AppArmor có thể được cấu hình qua `securityContext.appArmorProfile` hoặc cơ chế annotation ở các hệ thống cũ; SELinux qua `seLinuxOptions` theo runtime/platform. Không tự thêm annotation/template mà không xem docs của cluster.

Điểm khác nhau:

- **AppArmor profile reference** không chứng minh module/profile tồn tại trên node.
- **SELinux labels/options** phải được so với labeling trên files/volumes và policy của host.
- LSM permissions có thể chặn một operation dù Linux UID/capability đủ.
- `privileged` và host-level policy tương tác khác với LSM restrictions, cần platform evidence.

### 6.4. Validate theo khả năng platform

| Kiểm tra | Static | Runtime/negative |
|---|---|---|
| Không dùng `Unconfined` cho standard app | Inspect rendered securityContext | Runtime observed profile/alert nếu available |
| `RuntimeDefault` explicit | Kiểm tra Pod/container inheritance | Compare runtime version/profile enabled |
| `Localhost` profile deployment | Reference profile name | Verified node file/profile load theo owner |
| AppArmor profile | CRD/API field/annotation theo version | Profile exists/enforced trên node |
| SELinux context | `seLinuxOptions`, CSI/FS context | Actual process/files labels và denied ops trên sandbox |

### 6.5. Kiểm chứng dựa trên syscall denial cần cẩn thận

Một syscall trả `EPERM` có thể bị chặn bởi capability, seccomp, LSM, filesystem permission, userns hoặc runtime restriction. Chỉ từ errno không tự xác nhận chính *seccomp* đã chặn. Cần kernel audit/LSM/agent verdict hoặc test thiết kế cô lập biến, nếu có quyền và an toàn.

### 6.6. Windows containers là nhánh đặc biệt

Các fields Linux như capabilities, seccomp, AppArmor, SELinux không có semantics tương đương trên Windows Pods. Nếu `spec.os.name: windows` và cluster hỗ trợ, policy engine phải có control matrix riêng; không giả vờ Linux baseline PASS hay FAIL vì field không tồn tại. Báo `NOT_APPLICABLE` với evidence loại OS đúng, rồi dùng security checks phù hợp Windows.

## 7. Kiểm tra quyền Kubernetes API và cloud identity

### 7.1. Linux UID không phải Kubernetes principal

Một process UID 10001 vẫn có thể gọi Kubernetes API bằng token ServiceAccount nếu được mount/đọc được. Một process UID 0 cũng không tự có `cluster-admin`. Policy engine phải chia hai trục:

- **Local kernel privilege:** UID/GID, caps, seccomp/LSM, namespaces, mounts.
- **Kubernetes authorization:** ServiceAccount, Role/ClusterRole/Bindings và token mount/audience.

Cloud workload identity là trục thứ ba; Kubernetes RBAC không mô tả AWS/Azure/GCP IAM grants.

### 7.2. Không tự mount API token cho app không dùng API

```yaml
# Fragment của Pod spec.
spec:
  serviceAccountName: orders-app
  automountServiceAccountToken: false
```

Khi field automount được set ở Pod, nó có precedence với ServiceAccount-level field theo semantics Kubernetes. Nhưng đây **không** là bằng chứng tất cả API/cloud credentials đã bị loại: manual `projected.serviceAccountToken` volume vẫn có thể được khai báo; workload identity federations hoặc injected app secrets có thể cấp đường khác. Kiểm tra Pod volumes và API/cloud grants riêng.

### 7.3. RBAC rights cần đánh giá theo verbs/resources

| Quyền | Hệ quả cần phân tích | Kiểm chứng |
|---|---|---|
| `get/list/watch secrets` | Có khả năng truy xuất secret material theo scope | RoleBindings, authz/audit, không đọc secret data |
| `create/patch pods` | Có thể tạo/đổi workloads theo admission | RBAC + PSA/validating policy + audit |
| `create pods/exec` | Có thể tương tác process trong Pod được phép | Subresource grants, audit |
| `update deployments` | Có thể thay image/template/replicas | Scope, policy controls, rollout logs |
| `bind/escalate/impersonate` | Có thể vượt thông lệ quản lý RBAC theo grants | Explicit high-risk rule review |
| Cluster-wide wildcard `*` | Rủi ro phạm vi lớn | Chặn standard app, approval hẹp |

RBAC `RoleBinding` cấp quyền trong namespace của binding (kể cả khi bind ClusterRole). `ClusterRoleBinding` có phạm vi cluster. Static scanner không được cộng nhầm RoleBinding ở namespace A thành toàn cluster.

### 7.4. Lệnh kiểm tra quyền không làm thay đổi cluster

```bash
# Chạy với kubeconfig sandbox được cấp, không impersonate principal khác.
kubectl auth can-i get pods -n security-lab
kubectl auth can-i create pods/exec -n security-lab

# Query serviceaccount name của Pod giả định trong sandbox.
kubectl get pod POD_NAME -n security-lab \
  -o jsonpath='{.spec.serviceAccountName}{"\t"}{.spec.automountServiceAccountToken}{"\n"}'
```

`kubectl auth can-i` ở đây kiểm tra **caller hiện tại**, không tự kiểm tra ServiceAccount của Pod khác. Để audit effective permissions của SA khác cần cluster-owner-authorized SelfSubjectAccessReview/SubjectAccessReview, impersonation hoặc RBAC graph từ platform; người học không tự thêm `--as` để vượt phân quyền.

### 7.5. Secret reference không chứng minh nội dung bị đọc

Pod spec tham chiếu một Secret bằng `secretKeyRef` hay projected volume có thể tạo đường tiếp cận dữ liệu nếu mount/env injection thành công. Nhưng việc khai báo tham chiếu **không** chứng minh secret đã được đọc bởi attacker hoặc đã bị exfiltrate; phải xem actual Pod status/access logs theo quyền. Không thu `kubectl get secret -o yaml` làm lab: Base64 không phải bảo vệ dữ liệu.

### 7.6. Cloud IAM scopes độc lập

Cloud workload identity federation/instance role có thể cấp quyền storage, KMS hoặc other cloud APIs ngay cả khi Kubernetes RBAC ít quyền. Validation cần mapping namespace/SA subject → cloud principal/audience/trust policy/role grants; yêu cầu read-only sanitized policy export từ cloud owner. Không gọi metadata endpoint để lấy live credentials trong lab.

### 7.7. Quyền không đồng nghĩa đã sử dụng

RBAC/manifest phản ánh **có thể**; Kubernetes/cloud audit phản ánh **request** và **outcome** nếu logging được bật; forensic claims cần thêm provenance, time và actor attribution. Rule `RBAC-SECRET-001` có thể FAIL vì SA được cấp `list secrets` không cần thiết, nhưng incident report không được tự ghi “secrets stolen”.

## 8. Filesystem root và mount points: kiểm tra đúng dữ liệu được ghi

### 8.1. Rootfs read-only không ngăn tất cả writes

`readOnlyRootFilesystem: true` yêu cầu root filesystem của container được mount read-only theo runtime semantics. App vẫn có thể ghi vào `emptyDir`, PVC, tmpfs hoặc các writable volumes được mount; các file trong image có thể được copy ra volume writable để sửa. Vì vậy security baseline phải có:

1. Rootfs read-only khi app tương thích.
2. Chỉ whitelist writable volume mount paths cần thiết.
3. Không có hostPath/runtime socket tùy tiện.
4. Read-only mounts cho data/config/secret chỉ cần đọc.
5. Mounts không trùng/path shadowing gây bypass.
6. Backend ACL/UID/GID/CSI policy và audit.

### 8.2. Manifest ví dụ ít quyền về filesystem

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: readonly-example
  namespace: security-lab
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
      image: registry.example.invalid/static-app@sha256:REPLACE_WITH_VALID_DIGEST
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: scratch
          mountPath: /tmp
          readOnly: false
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 64Mi
```

Đây là **manifest fixture** không deploy vì digest placeholder. Mount `/tmp` writable là ngoại lệ rõ ràng; `emptyDir.sizeLimit` không thay resource quota/cgroup/eviction handling, và node storage backing semantics tùy configuration. Không coi app có RO rootfs là không thể ghi log/cache/temporary files.

### 8.3. Ma trận loại volume

| Volume | Đặc điểm bảo mật | Điều cần kiểm chứng |
|---|---|---|
| `emptyDir` | Dữ liệu dùng chung trong Pod, lifecycle theo Pod; có thể disk/memory | Write paths, resource limits, cross-container access |
| `hostPath` | Gắn filesystem path của node | Path/type/RO/RW/privileges; thường cấm app |
| PVC/CSI | Persistent/backend storage | Access mode, ACL, encryption, mount flags, tenant isolation |
| Secret | Data từ Kubernetes API resource có thể được mount/projection | Không log content, mount scope, SA/RBAC, rotation |
| ConfigMap | Config data có thể chứa thông tin nhạy cảm dù không nên chứa secrets | Mounts/env refs, update behavior |
| Projected volume | Tập hợp token/config/downwardAPI sources | Token audience/TTL, no unnecessary projection |
| `subPath` | Mount một thư mục/tệp con | Path/ownership/updates, không suy từ parent volume |
| CSI ephemeral | Driver-provided data | Driver node rights, storage credentials, lifecycle |
| Device/socket mount | Có thể cấp quyền mạnh ngoài filesystem thông thường | Runtime socket, host services, safe interface controls |

### 8.4. `volumeMounts[].readOnly` có phạm vi hẹp

`readOnly: true` trên mount giúp giảm writes từ mount đó, **không bảo đảm** volume backend không bị Pod khác ghi, không xác minh application authorization, và không bảo vệ reads trái phép. Cần kiểm tra:

- Exact mount name/path and volume type.
- Container nào dùng mount đó, mount readOnly ở mỗi container?
- Có mount khác trỏ cùng backend RW không?
- Filesystem ACL/backend credentials và mount options?
- Data owner và volume mount history, access logs khi available?

### 8.5. `hostPath` và runtime socket đặc biệt nhạy cảm

Một app có `hostPath: /var/run` hoặc bind-mount `/var/run/docker.sock` có thể tiếp cận host interfaces quan trọng theo runtime permissions. Runtime socket của Docker rootful daemon thường tương đương quyền kiểm soát rộng, không thể “làm an toàn” chỉ bằng `runAsNonRoot`. Static policy nên chặn hostPath toàn bộ cho standard apps; exceptions cho CSI/CNI/node agents phải có scoped paths, mode, node pool, image digests và audit.

### 8.6. Kiểm tra mount shadowing và path collisions

Nếu app cấu hình `readOnlyRootFilesystem: true` nhưng mount writable PVC lên `/app/config`, code hoặc config under that path vẫn thay được. Mount `/tmp`/`/dev/shm` có thể cấp vùng writable cho code/IPC; xét noexec/nosuid/nodev/mount flags theo platform khi cần, nhưng **không suy chúng được enforce chỉ vì manifest không chứa option**.

### 8.7. Permission errors trên volume không chứng minh host policy đúng

Một request ghi file bị `EACCES` có thể do file mode/ACL/LSM/mount read-only/CSI backend, không xác nhận riêng `readOnlyRootFilesystem`. Để chứng minh control cụ thể cần test negative với target có quan sát outcome và setup kiểm soát (chỉ sandbox). Tránh thay ownership/permissions trên production PVC để tạo event.

### 8.8. Sensitive file read cần least privilege chứ không chỉ read-only

Một Secret volume mặc định được mount read-only nhưng process có permission có thể **đọc** credential. Nếu workload không cần secret hoặc SA token, giảm mount/scope; nếu cần, ràng buộc file mode, UID/GID, audiences, key lifecycle và application permissions. Không đưa secret values vào validator output hoặc ticket.

## 9. Linux namespaces và Kubernetes Namespace: hai khái niệm khác nhau

### 9.1. Linux namespaces tách góc nhìn process tới tài nguyên

Linux namespaces có thể giới hạn góc nhìn PID, network interfaces, IPC, mount points, UTS hostname, user IDs, cgroups và time (tùy kernel/cấu hình). Chúng là thành phần của container isolation **trên cùng host kernel**. Chúng không tự bảo vệ tệp/credential nếu process vẫn được quyền mount, đọc hoặc gọi API.

### 9.2. Kubernetes Namespace là scope của API

Kubernetes Namespace xác định phạm vi namespaced resources và nhiều chính sách như RBAC, resource quotas, PSA labels và NetworkPolicy selectors. Nó **không** tạo host kernel/guest VM riêng. Hai Pods ở namespace khác nhau vẫn có thể ở cùng node, cùng kernel và có network reachability nếu policies cho phép.

### 9.3. Bảng các loại Linux namespace

| Namespace | Tách góc nhìn | Cần xét thêm |
|---|---|---|
| PID | Process IDs/process tree | `hostPID`, Pod PID sharing, process privileges |
| Network | Interfaces/routes/sockets | `hostNetwork`, CNI, localhost, host services |
| IPC | Shared memory/message queues/semaphores | `hostIPC` và IPC permissions |
| Mount | Filesystem mount tree | `hostPath`, bind mount/CSI, path mappings |
| UTS | Hostname/domainname | Không ngăn API/volume access |
| User | UID/GID mappings/capabilities scope | `hostUsers`, host UID exposure, runtime support |
| Cgroup | Cgroup namespace view | Resource limits/cgroup controller policy riêng |
| Time | Một số clocks theo supported kernel | Không là authorization boundary |

Một namespace inode khác không chứng minh tài sản đã được phân quyền đúng; namespace views có thể vẫn share underlying kernel/resources.

### 9.4. Cờ Pod-level nguy hiểm cho standard workloads

```yaml
# Intention-only Pod.spec excerpt for ordinary isolated Pod.
spec:
  hostPID: false
  hostIPC: false
  hostNetwork: false
  shareProcessNamespace: false
```

Không có `hostMount: false` tương đương trong core Pod spec: mount namespace và volume mounts được quản lý bằng runtime/Pod sandbox/mount configuration. Không coi defaults như tên policy; evaluate actual Pod spec và kernel view khi threat model yêu cầu.

### 9.5. `hostPID: true`

Cho Pod chia sẻ host PID namespace theo semantics của Kubernetes/runtime; làm tăng exposure tới process list và các host process interfaces theo quyền/LSM. `hostPID` không tự cấp `CAP_SYS_PTRACE` hoặc host-root, nhưng là lý do phải review capabilities, `/proc` mounts, ServiceAccount, node pool và controls khác. Thông thường cấm cho app, cho phép exceptions rất hẹp với system agents.

### 9.6. `hostNetwork: true`

Cho Pod chia sẻ host network namespace, thay đổi IP/routes/localhost surface và cách áp CNI NetworkPolicy có thể khác. Nó không đồng nghĩa “có quyền quản trị networking” nếu capabilities không cấp, nhưng làm rộng tài sản node-local có thể tiếp cận. DNS policy `ClusterFirstWithHostNet` có thể được dùng khi cần DNS cụ thể; điều này là networking functionality, không phải security guarantee.

### 9.7. `hostIPC: true`

Pod chia sẻ host IPC namespace, làm mở khả năng tương tác IPC resources theo Linux permissions. Cần kiểm tra app có thực sự cần IPC host, kernel/userspace implications và policy permission. Một Pod cần shared IPC giữa containers *cùng Pod* không nhất thiết cần `hostIPC: true`.

### 9.8. `shareProcessNamespace: true`

Cho các containers trong Pod cùng nhìn process namespace theo cấu hình; khác hẳn host PID sharing. Process visibility và signals vẫn bị Linux credentials/LSM ràng buộc, nhưng tăng diện tiếp xúc qua process metadata. Linter cần check riêng `shareProcessNamespace` và `hostPID`, không gộp chúng thành một cờ.

### 9.9. Namespace IDs ở runtime

Trên Linux, các liên kết `/proc/<pid>/ns/{pid,net,ipc,mnt,user,...}` cho biết namespace identities; hai processes có cùng inode cho một namespace type có thể share view đó. Đọc các paths này **trong sandbox được phép** có thể hỗ trợ validation; permission/symlink details/version và host/guest boundary phải được xét. Không tự truy cập `/proc` trên production node từ Pod đặc quyền.

## 10. User namespaces và rootless: UID trong container khác UID host

### 10.1. Root inside namespace không nhất thiết là host root

User namespace ánh xạ container UID/GID sang host UID/GID ranges. Ví dụ **giả định**:

```text
Container-visible UID:      0       10001
Host mapped UID:            100000  110001

Container UID 0 = root *inside user namespace*;
it is not automatically host UID 0.
```

Đây là mapping minh họa, không phải output của node nào. Cơ chế này có giới hạn; user namespace vẫn sử dụng host Linux kernel, không thay guest VM/kernel. Các capability checks có thể phụ thuộc owning user namespace và resource context.

### 10.2. Docker rootless vs Docker userns-remap

- **Rootless mode:** Docker daemon và containers chạy không cần host-root theo runtime design/support; cần kiểm tra storage/network/cgroup limitations và kernel/userns configuration.
- **userns-remap:** Docker daemon vẫn thường là rootful nhưng container UID/GID được remap vào host subuid/subgid ranges.
- **`USER`/`--user`:** Chọn application process identity; không đồng nghĩa daemon rootless hay user namespaces enabled.
- **Kubernetes `runAsUser`:** Chọn user cho container process, không bật user namespace tự động.

Tất cả đều là các controls có mục tiêu khác nhau. Không ghi `rootless=true` chỉ vì image Dockerfile có `USER`.

### 10.3. Kubernetes `hostUsers: false`

Ở những Kubernetes versions/node/runtimes/kernel và storage implementations hỗ trợ Pod user namespaces, `spec.hostUsers: false` yêu cầu Pod không dùng host user namespace theo semantics của feature. Điều kiện hỗ trợ và state/stability thay đổi theo release; phải xác minh server API, kubelet, CRI, userns mapping, volumes/idmapped mounts và node support. Không áp mặc định lên mọi cluster chưa kiểm chứng.

```yaml
# Feature-dependent sample, not a universally deployable manifest.
spec:
  hostUsers: false
  securityContext:
    runAsUser: 10001
    runAsNonRoot: true
```

Nếu API không hỗ trợ field hoặc node thiếu userns support, một validator phải báo `NEEDS_REVIEW/UNSUPPORTED`, không bỏ qua silent rồi vẫn PASS.

### 10.4. Mount permissions dưới userns

Khi UID 10001 trong container map khác host UID, bind-mount/CSI filesystem permissions có thể không khớp nếu backend/mount không hỗ trợ mapping/idmapped mounts hoặc ACL phù hợp. Vấn đề “app không ghi được PVC” không nên giải bằng bật privileged/hostUsers hoặc `chmod 777` trên host. Kiểm tra:

- Mapping UID/GID ở container và host, nếu platform cho phép.
- Volume ownership, `fsGroup` và supplementary groups.
- CSI driver/backend support for idmapped mounts.
- Pod securityContext actual và kubelet errors.
- Negative/positive file writes trên **volume thử nghiệm**, không production data.

### 10.5. Userns và hiệu quả containment

Userns giảm một số nguy cơ từ root UID trong container sang host nhưng không ngăn Kubernetes API misuse, ServiceAccount token theft, network egress hay PVC read access đã được cấp. Khi host kernel bị ảnh hưởng, userns không phải một kernel instance thứ hai. Kiểm chứng đầy đủ vẫn cần RBAC, mounts, seccomp/LSM và runtime evidence.

## 11. RuntimeClass và sandboxed containers thay đổi ranh giới quan sát

### 11.1. RuntimeClass chọn handler, không phải giấy chứng nhận

Trong Kubernetes, `runtimeClassName` được dùng để chọn runtime handler qua CRI; nếu không chỉ định, platform default được dùng. Tên như `sandbox` hoặc `kata` **không tự chứng minh** Pod thật được chạy trong guest VM. Cần:

1. RuntimeClass resource `handler` và scheduling/overhead configuration.
2. Node kubelet/CRI configured handler mapping.
3. Actual Pod placement/node pool và no-fallback policy.
4. Runtime/guest evidence được platform cung cấp.
5. Compatibility của Linux UID/GID/caps/mounts/network with sandbox.

### 11.2. So sánh bề mặt quan sát

| Loại runtime | Boundary chính | Validation cần thêm |
|---|---|---|
| Shared-kernel OCI/runc | Namespaces/cgroups/caps/LSM host kernel | Host UID/caps/mount/namespace mapping |
| gVisor | Userspace-kernel mediation theo implementation | Sandbox policy, syscall compatibility, actual handler |
| Kata/microVM | Guest kernel + VMM/hypervisor boundary | Guest users/mounts/caps, VMM/host interface, attestation nếu có |
| Dedicated VM/node | Compute co-tenancy giảm theo placement | Node pool labels, admin/control-plane/IAM separation |
| Confidential workload | Data-in-use/TEE theo platform | Attestation/trust anchors, key release, guest context |

Nếu host eBPF sensor không thấy guest PID/`execve`, verdict `NOT_OBSERVED_IN_SCOPE` không đủ để kết luận guest app an toàn. Phải dùng guest/runtime-specific telemetry hoặc xác nhận coverage gap.

### 11.3. Storage, network và identity vẫn là đường kết nối

VM sandbox không ngăn một app hợp lệ đọc PVC đã mount hoặc dùng Kubernetes SA/cloud IAM để gọi API; mount/identity/network controls phải được kiểm tra như bình thường. “VM-based runtime” là *compute isolation*, không tự là authorization boundary cho mọi dữ liệu.

### 11.4. Không silently fallback

Nếu policy bắt buộc guest kernel isolation, handler không có trên node nên dẫn tới failure/unschedulability theo supported platform, **không** tự đổi `runtimeClassName` thành default để app chạy. Automated check phải so actual runtime handler, Pod scheduling và explicit exception. Các node labels/tolerations là placement inputs, không phải host isolation proof.

## 12. Docker CLI và Kubernetes API: từ static inventory tới runtime evidence

### 12.1. Docker inspect có ích và nguy hiểm ở điểm nào?

`docker inspect` có thể cho thấy Config.User, HostConfig.Privileged, CapAdd/CapDrop, SecurityOpt, ReadonlyRootfs, mounts, namespace modes và container state. Nhưng raw inspect cũng có thể lộ **environment variables, mount paths, labels** nhạy cảm. Chỉ truy xuất những fields cần và chỉ với containers được phép quản lý.

```bash
# Sandbox Docker only; DO NOT add yourself to a rootful docker group for this lab.
docker inspect --format \
  'User={{.Config.User}} Privileged={{.HostConfig.Privileged}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}' \
  LAB_CONTAINER_NAME

docker inspect --format \
  'PidMode={{.HostConfig.PidMode}} NetworkMode={{.HostConfig.NetworkMode}} IpcMode={{.HostConfig.IpcMode}}' \
  LAB_CONTAINER_NAME

docker inspect --format \
  'CapAdd={{json .HostConfig.CapAdd}} CapDrop={{json .HostConfig.CapDrop}}' \
  LAB_CONTAINER_NAME
```

Docker group access tới rootful daemon có thể mang quyền host lớn. Không yêu cầu thêm user vào group, mount `docker.sock` vào container hoặc chạy Docker `exec` trên production.

### 12.2. Docker binds và volumes

```bash
# Metadata-only; path names có thể nhạy cảm và cần quyền xem.
docker inspect --format '{{range .Mounts}}{{.Type}} {{.Destination}} RW={{.RW}}{{println}}{{end}}' LAB_CONTAINER_NAME
```

`.Mounts[].RW` cho biết runtime mount metadata; kiểm tra app có write thực hay không phải xem file permissions/LSM/backend và test sandbox. Không suy `RW=false` trên một mount đồng nghĩa toàn host filesystem được bảo vệ.

### 12.3. Kubernetes JSONPath có scope

```bash
# Only in owned/approved sandbox namespace.
kubectl auth can-i get pods -n security-lab
kubectl get pod POD_NAME -n security-lab \
  -o jsonpath='{.metadata.uid}{"\t"}{.spec.nodeName}{"\n"}'
kubectl get pod POD_NAME -n security-lab \
  -o jsonpath='{.spec.hostPID}{"\t"}{.spec.hostIPC}{"\t"}{.spec.hostNetwork}{"\n"}'
kubectl get pod POD_NAME -n security-lab \
  -o jsonpath='{.spec.securityContext.runAsUser}{"\t"}{.spec.securityContext.seccompProfile.type}{"\n"}'
```

Trường trống không đồng nghĩa false ở tất cả contexts; cần xét Kubernetes defaults và container-level overrides. Đừng dump Pod YAML hàng loạt vào logs khi annotations và env/secret references có thể nhạy cảm.

### 12.4. Kiểm tra mọi containers với JSONPath

```bash
kubectl get pod POD_NAME -n security-lab \
  -o jsonpath='{range .spec.containers[*]}{.name}{"\t"}{.securityContext.runAsUser}{"\t"}{.securityContext.privileged}{"\t"}{.securityContext.readOnlyRootFilesystem}{"\n"}{end}'

# Đừng quên init containers/sidecars nếu có.
kubectl get pod POD_NAME -n security-lab \
  -o jsonpath='{range .spec.initContainers[*]}{.name}{"\t"}{.securityContext.runAsUser}{"\t"}{.securityContext.privileged}{"\n"}{end}'
```

Khi container-level `runAsUser` trống, cần kiểm tra Pod-level default; không tự gắn finding FAIL nếu policy cho phép inheritance. Ephemeral containers cần inventory qua `spec.ephemeralContainers`/audit; kiểm tra support và quyền subresource.

### 12.5. Runtime process evidence có điều kiện

Các lệnh như `cat /proc/self/status`, `readlink /proc/self/ns/*` hoặc `id -a` có thể quan sát một process **nếu** được chạy trong sandbox và đúng process context. Chúng không được tự động thực thi trên cluster thật bởi CI linter hoặc bằng `kubectl exec` khi không có approval. Thay vào đó, platform owner có thể cung cấp sanitized snapshots từ trusted runtime sensors với Pod UID, node, container ID và process start time.

### 12.6. Docker vs Kubernetes metadata khác nhau

| Trường tương ứng | Docker | Kubernetes | Điều cần xem thêm |
|---|---|---|---|
| User | `Config.User` | `runAsUser/runAsGroup/runAsNonRoot` | OCI effective UID/GID |
| Privilege | `HostConfig.Privileged` | Container `privileged` | Cap sets/LSM |
| Rootfs | `ReadonlyRootfs` | `readOnlyRootFilesystem` | Volume overlays/RW mounts |
| Capabilities | `CapAdd/CapDrop` | `securityContext.capabilities` | CapEff/CapBnd |
| PID/IPC/net | `PidMode/IpcMode/NetworkMode` | `hostPID/hostIPC/hostNetwork` | Actual namespace IDs |
| User namespace | Docker daemon/userns settings | `hostUsers` when supported | Host/guest UID map and node |
| API identity | Docker daemon auth | SA/RBAC and cloud identity | Independent authorization/audit |
| Mounts | `.Mounts[]` | `volumes + volumeMounts` | CSI/backend ACL and runtime mount |

Một tool đọc một hàng không được tự kết luận các hàng khác đã pass.

## 13. Từ YAML đến policy engine: chọn điều kiện có thể kiểm tra

### 13.1. Khởi đầu bằng một control catalog

| ID | Control | Kỳ vọng cho standard Linux app | Tầng kiểm tra |
|---|---|---|---|
| USER-001 | UID | Nonzero explicit hoặc non-root verified theo policy | Image + rendered Pod + runtime |
| USER-002 | GID/groups | Primary GID và supplementary groups có least privilege | Pod/volume + runtime |
| PRIV-001 | Privileged | `false` | Pod/OCI |
| PRIV-002 | Escalation | `allowPrivilegeEscalation: false` | Pod/NoNewPrivs |
| PRIV-003 | Capabilities | Drop ALL, add none theo strict profile | Pod + CapEff/CapBnd |
| PRIV-004 | Seccomp | `RuntimeDefault`/approved `Localhost` | Pod/CRI/kernel |
| PRIV-005 | AppArmor/SELinux | Approved/enforced profile nếu áp dụng | Pod/node/runtime |
| MOUNT-001 | Rootfs | Read-only với ordinary app | Pod/OCI |
| MOUNT-002 | Host mounts | Không có `hostPath`/runtime socket | Pod + runtime |
| MOUNT-003 | Writable paths | Chỉ allowed paths + explicit owner | Pod/CSI/backend |
| MOUNT-004 | Secret and token | Chỉ mounts thực cần, không expose unused SA | Pod/ServiceAccount/audit |
| NS-001 | Host namespaces | `hostPID/hostIPC/hostNetwork` false | Pod + node runtime |
| NS-002 | Pod PID sharing | `shareProcessNamespace` theo policy | Pod + runtime |
| NS-003 | User namespace | Host UID mapping hoặc approved exception theo platform | `hostUsers`/CRI/kernel |
| API-001 | ServiceAccount | Scope theo least privilege, not default if avoidable | SA/RBAC/audit |
| API-002 | Cloud IAM | Narrow trust/permissions | Provider IAM+audit |
| OPS-001 | Coverage | App/init/ephemeral/pod-level đều được kiểm | Linter/admission/runtime |
| OPS-002 | Exceptions | Owner/expiry/compensating controls | Policy registry |

Một công cụ quét chỉ có nguồn Pod manifest có thể đánh giá vài rows, không được trả `PASS_RUNTIME`/`PASS_API_PERMISSIONS` khi thiếu dữ liệu.

### 13.2. Mỗi rule nên có policy semantics rõ

Ví dụ USER-001:

```text
Applies if:
  spec.os.name is linux or omitted with verified Linux platform
  AND workload class is standard-application.

PASS if:
  effective (container > pod) runAsUser is an integer > 0
  AND runAsNonRoot is explicitly true (strict internal policy).

FAIL if:
  effective runAsUser == 0
  OR runAsNonRoot is explicitly false (strict internal policy).

NEEDS_REVIEW if:
  no resolvable numeric UID; image default not independently inspected,
  or OS/runtime support is uncertain.
```

Đây là **internal strict policy lựa chọn**. Pod Security Standards Restricted có yêu cầu cụ thể riêng (ví dụ cho phép các tổ hợp đáp ứng non-root theo rule), không đồng nhất mọi chính sách nội bộ với tiêu chuẩn Kubernetes. Linter cần version policy và reason rõ.

### 13.3. Quy tắc kế thừa field

Đối với field Kubernetes được hỗ trợ ở cả Pod-level và container-level:

```text
effective_value = container.securityContext[field]
                  if field is explicitly present at container scope
                  else pod.securityContext[field]
                  if Pod scope supports this field
                  else unknown/default per Kubernetes/runtime docs.
```

Không áp logic inheritance cho `privileged` hay `readOnlyRootFilesystem` ở Pod scope nếu Kubernetes field tương ứng chỉ thuộc container. Không tự dùng generic merge tất cả YAML keys; mỗi field có precedence/schema riêng.

### 13.4. Phân loại theo OS/workload class

Một DaemonSet CNI cần host networking/privileges có thể không đạt standard app profile. Nó không được gán PASS bằng cách bỏ khỏi scanner: tạo class `system-agent` với mandatory owner, node pool, allowed paths/caps và audit. Các Pod Windows có policy riêng, không áp Linux seccomp/capabilities.

### 13.5. Có thể viết policies ở đâu?

- **CI static**: OPA/Conftest, Kyverno CLI, custom Python/Go linter, Trivy config/misconfiguration, kube-linter, Checkov theo phiên bản.
- **Kubernetes admission**: Pod Security Admission, ValidatingAdmissionPolicy/CEL khi platform hỗ trợ, Kyverno/Gatekeeper/webhooks theo quyền.
- **Runtime drift**: Kubernetes watch/inventory, agent/eBPF/CRI evidence, file/namespace/identity telemetry, cloud IAM audit.
- **Storage/network backend**: CSI/CNI/cloud policy audit, independent validation.

Không cần dùng tất cả tools; chọn cơ chế có support, predictability, coverage và testability cho cluster thật.

### 13.6. Điều không nên làm trong policy

- Chỉ quét container đầu tiên `containers[0]`.
- Cho `privileged: true` với một annotation do developer tự khai báo miễn trừ.
- Coi missing `runAsUser` là UID 10001 vì Dockerfile trong repo có `USER` nhưng final image không được đối chiếu.
- Coi `readOnlyRootFilesystem` là bằng chứng PVC không ghi được.
- Coi Namespace API tách Linux kernel.
- Bỏ qua System DaemonSets có privileges rộng mà không làm risk review.
- Bật admission deny production trước khi có audit/warn/staging tests.

## 14. Quét source vs rendered Pod: Helm, Kustomize, controllers

### 14.1. Vì sao scan source dễ sai?

Một chart có values:

```yaml
securityContext:
  runAsNonRoot: true
  readOnlyRootFilesystem: true
```

Nhưng chart template có thể không dùng field đó hoặc ghi nó ở sai cấp; một environment overlay có thể override `privileged`, `hostNetwork`, mounts hoặc image digest. Scanner nên chạy trên **rendered manifests cuối** và xác định workloads controllers.

### 14.2. Pod template path khác nhau

| Resource kind | Pod spec ở đâu? |
|---|---|
| Pod | `spec` |
| Deployment | `spec.template.spec` |
| StatefulSet | `spec.template.spec` |
| DaemonSet | `spec.template.spec` |
| Job | `spec.template.spec` |
| CronJob | `spec.jobTemplate.spec.template.spec` |

Một linter không hỗ trợ CronJob path phải trả `UNSUPPORTED_RESOURCE`/`NEEDS_REVIEW` hoặc reject rõ, không silently skip.

### 14.3. Controller create vs persisted Pod

Pod template tuân policy ở CI nhưng:

- Mutating admission có thể inject sidecar/volume.
- External controller có thể tạo Pod trực tiếp.
- User có thể patch live resource theo RBAC.
- Ephemeral container có thể thêm qua subresource.
- Defaulting có thể thay field values.
- Pod đã tồn tại từ trước khi policy bật.

Vì vậy admission ở Pod CREATE/UPDATE/subresources và periodic drift scan cần bổ sung CI.

### 14.4. Source integrity

Linter output nên gắn Git commit, chart version, rendered manifest digest, policy version và test environment. Không đủ để ghi “Helm values PASS”; reviewer cần evidence rằng chính manifest đó đã được apply/approved và Pod thực có owner đúng.

### 14.5. Kiểm tra static schema trước security rules

Một YAML có field ở sai cấp (ví dụ `spec.privileged`) có thể bị API server loại hoặc ignore theo client-validation/version. Security linter cần xử lý invalid/unknown fields, server-schema support và template expansion; một field viết đúng *tên* nhưng sai *vị trí* không được coi đã bảo vệ.

### 14.6. Bài toán duplicate YAML/merge

Nếu manifest có duplicate keys hoặc Helm values được merge không như mong đợi, parser có thể lấy một giá trị và bỏ giá trị khác. Dùng parser/validator có chính sách duplicate-key rõ, strict schema và immutable build artifacts; không so chuỗi regex trên raw YAML để kết luận quyền.

## 15. Admission enforcement: Pod Security Admission và policy-as-code

### 15.1. PSA là lớp baseline, không thay custom controls

Kubernetes Pod Security Standards có các mức Privileged, Baseline, Restricted. Pod Security Admission có thể áp `enforce`, `warn`, `audit` với version labels theo namespace. Một profile Restricted đề cập controls như host namespaces, seccomp, capabilities, privilege escalation, non-root, volume types; **không thay** full RBAC/cloud IAM, network policy, PVC backend ACL, container runtime inspection hoặc signed image policy.

### 15.2. Ví dụ namespace labels, chỉ để phân tích

```yaml
# METADATA FRAGMENT — không apply tự động trong bài.
metadata:
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: v1.XX
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
```

`v1.XX` là placeholder để platform owner pin phiên bản Kubernetes thực tế, không phải giá trị áp dụng ngay. Labels có thể được thay bởi actor có quyền namespace update; phải audit RBAC/namespace modifications. Một namespace đã bật Restricted không chứng minh mọi Pod đã tồn tại từ trước đều bị xóa hoặc thực tế runtime “tự sửa”.

### 15.3. Warn/audit trước enforce

Quy trình hợp lý:

1. Kiểm kê workloads hiện có, controllers, init/ephemeral, system agents.
2. Chạy static lint + policy unit tests trên rendered manifests.
3. Dùng `warn/audit` hoặc dry-run trên sandbox được cấp.
4. Phân tích false positives, runtime compatibility, owners và exceptions.
5. Bật enforce theo canary namespace/node pool hoặc theo risk.
6. Quan sát admission denies, rollout failures, latency và policy bypass.
7. Có rollback/change approval, nhưng không silently tắt enforce khi gặp lỗi app.

### 15.4. Admission bypass và trust boundaries

Một privileged subject có thể thao tác namespace labels, exemptions, webhook config hoặc policy resources. Cần quản RBAC cho:

- Update Namespace/PSA labels.
- Write ValidatingAdmissionPolicy/Binding khi được hỗ trợ.
- Change webhook Configurations, Kyverno/Gatekeeper policies/exceptions.
- Create privileged workloads ở namespace có exemptions.
- Patch Pod ephemeralcontainers subresource.
- Change service accounts/RBAC.

Điều kiện “policy tồn tại” không chứng minh nó cover mọi đường API và mọi users.

### 15.5. Falco/Kyverno/OPA không cùng vai trò

OPA/Gatekeeper/Kyverno/ValidatingAdmissionPolicy kiểm tra/policy API objects tại admission hoặc background reports theo capabilities; Falco/Tetragon và runtime sensors thu hành vi thực thi. Có thể dùng chung policy language concepts nhưng không coi admission “non-root” check là runtime CapEff proof.

### 15.6. Ví dụ admission decision (fixture)

```json
{
  "phase": "ADMISSION_SANDBOX",
  "policy_id": "PRIV-001",
  "resource": "Pod",
  "namespace": "security-lab",
  "container": "bad-debug",
  "observed": {"privileged": true},
  "expected": {"privileged": false},
  "decision": "DENY",
  "audit_id": "synthetic-admission-001",
  "persisted": false
}
```

Không đọc quyết định `DENY` giả này như evidence cluster đã chặn. Phải có server-side test result/admission audit từ sandbox thực nếu muốn `PASS_ADMISSION`.

## 16. Negative tests: kiểm tra deny mà không làm hoạt động nguy hiểm

### 16.1. Kiểm tra có tính phản chứng

Một policy chỉ được xem đáng tin khi:

- Manifest đúng được cho phép trong scope.
- Manifest sai bị đánh dấu FAIL/dry-run deny.
- Trường hợp inheritance/missing/wrong-level được xử lý rõ.
- Init/ephemeral/sidecars không bypass.
- Exceptions áp đúng owner/scope/expiry.
- Policy version và result stage có thể tái lập.

Không cần khai thác host escape hay tạo privileged Pod thật để đạt những điều này.

### 16.2. Các fixtures sai chủ đích

```yaml
# SYNTHETIC TEST CASES — không apply lên cluster thật.
cases:
  - id: root-user
    podSecurityContext: {runAsUser: 0}
    expected: FAIL
  - id: privileged-init
    initContainerSecurityContext: {privileged: true}
    expected: FAIL
  - id: extra-cap
    containerSecurityContext:
      capabilities: {drop: ["ALL"], add: ["SYS_ADMIN"]}
    expected: FAIL
  - id: host-pid
    podSpec: {hostPID: true}
    expected: FAIL
  - id: host-path
    volumes: [{name: host, hostPath: {path: /var/run}}]
    expected: FAIL
  - id: unknown-image-user
    podSecurityContext: {}
    expected: NEEDS_REVIEW
  - id: approved-nonroot
    podSecurityContext: {runAsUser: 10001, runAsNonRoot: true}
    expected: PASS_USER_RULE_ONLY
```

Fixtures này **không phải Kubernetes Pod resources hoàn chỉnh** và không nên `kubectl apply`. Mục đích là test logic linter riêng từng check; case cuối không nói toàn workload đạt mọi controls.

### 16.3. Kiểm tra sự kiện “denied” mà không nhầm nguyên nhân

Nếu sandbox dùng user 10001 và không đọc được file giả mode 0600 của user khác, đó là evidence effective access denied trong fixture. Chưa thể kết luận chính `seccomp`, `readOnlyRootFilesystem` hoặc user namespace đã gây deny, vì DAC/ACL/LSM cùng có thể ảnh hưởng.

### 16.4. Fail-open vs fail-closed

Policy engine unavailable hoặc admission webhook timeout có thể có behavior phụ thuộc `failurePolicy`/binding/version. Với control bắt buộc, cần quyết định fail-closed theo khả năng vận hành và runbook; quan sát rollout failure và exceptions. Không auto-bypass policy khi enforcement down mà không ghi audit.

### 16.5. Bằng chứng deny đúng

Một server dry-run response có error/deny + policy ID/field path có thể chứng minh admission đã xử lý request theo source, nhưng không chứng minh Pod đã bị tạo hoặc process được chạy; điều này là **ưu điểm** của dry-run trong security tests. Không biến negative tests thành production activity.

## 17. Runtime attestation: kiểm chứng actual process/mount/namespace

### 17.1. Khi static PASS vẫn chưa đủ

Một manifest non-root, caps drop ALL, hostNetwork false có thể đi qua CI, nhưng node kubelet/runtime version, userns, CSI driver, admission mutations và host permissions có thể làm actual state khác kỳ vọng. Runtime verification không nhất thiết phải dùng một agent đặc quyền tự viết; có thể thu sanitized evidence từ existing platform telemetry có quyền đã phê duyệt.

### 17.2. Đọc process identity đúng context

```text
Evidence label:
  node_uid, node_boot_id, pod_uid, container_id,
  host_pid, process_start_time_ns, pidns_inode,
  uid_real, uid_effective, gid_real, gid_effective,
  supplementary_groups, CapEff, CapBnd, NoNewPrivs,
  Seccomp, LSM_profile_if_supported.
```

Một snapshot `/proc/self/status` từ shell debug có thể phản ánh **shell debug**, không phải original PID 1. Nếu không có evidence process mục tiêu, ghi `process_scope=sampled`/`NEEDS_REVIEW`.

### 17.3. Mount evidence ở runtime

`/proc/<pid>/mountinfo` (nếu authorized) chứa mount IDs, roots, mount points, propagation, filesystem/source/options; việc diễn giải cần xét container mount namespace và overlay/bind/CSI. Một runtime monitor có thể so expected allowlisted mount destinations với effective mounts.

Không thu raw mountinfo từ mọi node vào dashboard tenant không hạn chế: host paths, storage topology và mount options có thể nhạy cảm. Nên normalise thành `volume type + destination + RO/RW + pod UID + source confidence`.

### 17.4. Namespace evidence ở runtime

Các namespace symlink identities hoặc runtime metadata giúp biết process đang dùng PID/net/IPC/user namespace nào. Nhưng:

- IDs/paths thay sau reboot, containers restart.
- PID namespace của Pod không phải Kubernetes Namespace.
- `shareProcessNamespace` thay chia sẻ **trong Pod**, không phải hostPID.
- VM guest process có namespace IDs riêng trong guest kernel.
- Shared user namespace mapping không đủ xác định effective host permissions.

Đừng so namespace inode của hai processes khác host/boot mà coi trùng số là cùng boundary.

### 17.5. RuntimeClass/sandbox attest cần trusted source

Pod `runtimeClassName: sandbox` hoặc `kata` là request; node CRI handler/guest evidence mới cho biết actual sandbox mode. Nếu requirement là guest kernel, static configuration chỉ được `PASS_CONFIG`; thiếu CRI mapping/VM evidence thì `NEEDS_REVIEW` hoặc BLOCK theo criticality.

### 17.6. Cách đánh giá event coverage

Nếu runtime sensor không hỗ trợ userns/guest file access, không phát events không chứng minh không có hành vi. Nên ghi hook class, kernel version, CRI handler, sensor health, event drops, sampling, timestamp precision và confidence. Mọi report “100% containers validated” phải định nghĩa denominator (app/init/ephemeral/static Pods/short-lived jobs/Windows).

### 17.7. Không đo bằng shell exec trên production

`kubectl exec`/`docker exec` có thể tạo process mới, làm thay đổi forensic timeline hoặc vi phạm security policy. Vì thế runtime proof có thể đến từ telemetry hiện hữu, controlled sandbox canaries hoặc data do platform team thu theo approved SOP. Không biến tutorial thành hướng dẫn xin quyền host.

## 18. Drift detection: từ baseline đã duyệt đến trạng thái đang chạy

### 18.1. Vì sao Pod thay đổi sau CI?

Một Git revision có thể được deploy qua automation, nhưng persisted Pod thay đổi do mutating admission, image tag mutable, manual patch, ephemeral container injection, controller reconciliation hoặc policy exemptions. Node runtime updates có thể đổi default seccomp/capability sets. **Drift** là khoảng cách giữa approved expected state và actual API/runtime state.

### 18.2. Các dạng drift

| Dạng | Ví dụ | Nguồn |
|---|---|---|
| Manifest drift | Deployment thêm `hostNetwork: true` | GitOps diff, Kubernetes audit |
| Pod admission drift | Sidecar injection có mount mới | Persisted Pod vs rendered template |
| Identity drift | ServiceAccount RoleBinding rộng hơn | RBAC change audit/policy inventory |
| Storage drift | PVC mounted RW ở container khác | Pod volumeMounts + CSI/actual mount |
| Runtime drift | Pod chuyển sang node không có security agent | Scheduling, runtime telemetry |
| Image drift | Mutable tag trỏ digest khác | Registry/runtime imageID |
| Namespace drift | `hostPID` enable hoặc Pod shareProcessNamespace | Pod API audit/runtime |
| Policy drift | PSA namespace label/exemption thay | Namespace/RBAC/admission audit |

### 18.3. Drift scan không được mutate app

Một periodic scanner có thể dùng Kubernetes `list/watch` resource metadata với quyền tối thiểu do platform owner cấp và kiểm soát retention. Tuy nhiên, audit traffic có volume và privacy implications, và dùng cluster-wide list privileges cũng là sensitive permission. Lab chỉ đọc namespace được cấp; không triển khai watcher cluster-admin.

### 18.4. Historical state cần time bounds

Một Pod hiện `hostNetwork: false` không chứng minh Pod đã bị delete lúc hôm qua không chạy `hostNetwork: true`. Dùng Pod UID/creation time/controller revision/API audit và inventory được lưu. Một ServiceAccount RoleBinding hiện đã thu hồi có thể vẫn tồn tại lúc incident. Kết luận `PASS_CURRENT_CONFIG` khác `PASS_HISTORICAL_SCOPE`.

### 18.5. So expected rootfs vs mounts

Nếu app baseline chỉ cho phép `/tmp` writable nhưng actual mount list có PVC RW tại `/app/bin`, tạo drift finding dù `readOnlyRootFilesystem: true`. Nếu backend volume có additional writers, policy cần điều tra data authorization riêng; không tự gán app đã sửa binaries.

### 18.6. Drift và exception lifecycle

Một exception cho CSI agent trên node pool có thể bị giữ sau khi agent đã đổi image hoặc nhiệm vụ không còn cần hostPath. Track exception scope, approver, expiration, exact image digest, allowed paths, runtime class, RBAC and change ticket. Hết hạn phải tái review, không tự gia hạn.

## 19. Privacy, evidence provenance và quản trị validator

### 19.1. Validator có thể thu dữ liệu rất nhạy cảm

Các output như `docker inspect`, `kubectl get pod -o yaml`, `/proc/<pid>/environ` hoặc raw audit records có thể chứa secrets, host paths, infrastructure IDs, user IDs, tenant info và cloud identity names. Vì vậy scanner phải:

1. Collect allowlisted fields.
2. Redact/omit environment and Secret.data.
3. Scope Kubernetes requests theo RBAC.
4. Không log raw error payloads có embedded secrets.
5. Encrypt storage/transport and audit viewers.
6. Retain reports theo data classification, expiry.

Một “security dashboard” chứa mọi mounted credentials không phải cải thiện bảo mật.

### 19.2. Chứng cứ cần provenance rõ

```json
{
  "report_version": "1",
  "policy_id": "MOUNT-002",
  "policy_version": "2026-lab-v1",
  "resource": "Pod/security-lab/app-a",
  "resource_uid": "synthetic-pod-uid-001",
  "phase": "PERSISTED_API",
  "observed_at": "2026-12-14T09:00:00Z",
  "source": "read-only-kubernetes-api",
  "field": "spec.volumes",
  "observed": "one emptyDir, no hostPath",
  "verdict": "PASS_FOR_STATIC_HOSTPATH_RULE",
  "runtime_mounts_verified": false,
  "evidence_ref": "restricted-sanitized-report-001"
}
```

Không dùng một `PASS_FOR_STATIC_HOSTPATH_RULE` thay toàn bộ report; nó chỉ xác minh Pod spec ở một thời điểm, không chứng minh host paths được mount từ nguồn khác ở runtime hay Pod khác.

### 19.3. Phân quyền đọc logs và exceptions

Tách roles cho:

- Application developers đọc findings của workloads mình.
- Platform/security owners đọc cross-namespace aggregated health, exception records.
- Incident responders truy cập raw restricted evidence theo phê duyệt.
- CI bot thực hiện static lint, không cần cluster-admin.
- Admission controller có quyền tối thiểu theo API integration, bảo vệ signing/identity.

Không cho developer tự sửa validator policies, exclude namespace hoặc approve exception của chính mình nếu đó là mandatory control.

### 19.4. Khi node trust bị nghi compromise

Host-local runtime evidence có thể đã bị sửa/xóa. Dùng independent Kubernetes API audit, cloud/node integrity, CNI/remote collector và signed build evidence. Đánh dấu quality và không suy absence of events là security PASS.

### 19.5. Tamper-resistant và rollback

Protected Git revisions/policy signatures, audit logs for updates, versioned rule registry, immutable report archives khi phù hợp và rollback plan giúp tránh việc actor tắt scan để qua pipeline. Nhưng chữ ký report chứng minh file đã được bảo vệ sau khi ký, **không chứng minh dữ liệu thu thập ban đầu đầy đủ hoặc trung thực**.

## 20. Tích hợp CI/CD, admission và quyết định phát hành

### 20.1. Workflow khuyến nghị

```mermaid
flowchart LR
  G["Git: Dockerfile + manifests + policy"]
  R["Render + schema validation"]
  S["Static user/cap/mount/ns/RBAC checks"]
  F{"FAIL mandatory?"}
  H["Block promotion + actionable findings"]
  P["Signed/pinned artifact"]
  A["Admission warn/audit/enforce"]
  V["Read-only runtime drift/attestation"]
  I["Evidence-based release/incident decision"]
  G --> R --> S --> F
  F -->|"Yes"| H
  F -->|"No, review complete"| P --> A --> V --> I
```

### 20.2. “Fail” nên là một sự kiện có thể xử lý

Một finding tốt nêu:

```text
FAIL PRIV-003
workload: Deployment/orders-api (app container)
field: spec.template.spec.containers[app].securityContext.capabilities.add
observed: ["SYS_ADMIN"]
expected: [] for standard application
evidence: rendered-manifest digest + policy version
remediation: remove capability or request scoped review
runtime_verified: NOT_TESTED
```

Không in values của env/secrets, không viết “exploit confirmed” từ một field cấu hình.

### 20.3. Gates khuyến nghị

| Gate | Điều kiện | Ai xác minh |
|---|---|---|
| **PASS_SCHEMA** | Manifests parse/schema đúng target API version | CI/platform |
| **PASS_CONFIG** | Rendered manifest không có mandatory FAIL, exceptions approved | CI/security |
| **PASS_ADMISSION** | Positive/negative dry-run enforce đúng với policy/version/scope | Platform |
| **PASS_RUNTIME** | Effective process/mount/ns/CRI state có trusted evidence | Runtime/platform owner |
| **PASS_API_IDENTITY** | ServiceAccount/RBAC/cloud grants least privilege | IAM/security |
| **PASS_DATA_ACCESS** | PVC/Secret/volume backend authorization đáp ứng | Storage/data owner |
| **PASS_OPERATIONAL** | Drift, sensor health, retention, SLO, rollback và exception expiry | Platform/SOC |

Một tổ chức có thể yêu cầu tất cả gates trước high-risk release; nếu chấp nhận chưa có runtime evidence, cần conditional approval có hạn và controls bù trừ, không đổi `NOT_TESTED` thành PASS.

### 20.4. Exception record chuẩn

```yaml
# DOCUMENTATION FIXTURE — not a Kubernetes exception CRD.
exception_id: SECVAL-LAB-001
policy_id: MOUNT-002
workload: csi-node-agent
namespace: kube-system
node_pool: storage-nodes
allowed_host_paths:
  - "/var/lib/kubelet/plugins"
image_digest: "sha256:APPROVED_DIGEST_PLACEHOLDER"
reason: CSI integration requires a narrowly scoped host mount
approver: platform-security
owner: storage-platform
compensating_controls:
  - dedicated-node-pool
  - read-only-where-compatible
  - signed-agent-image
  - runtime-audit
expires_at: "2027-01-31T00:00:00Z"
status: NEEDS_REVIEW
```

Không apply trực tiếp fixture; exception nên được enforce bởi policy engine thực và không do namespace owner tự cấp khi mandatory controls bảo vệ host.

### 20.5. Canary rollout và failure mode

Một policy deny có thể chặn critical system Pod nếu quên CNI/CSI dependency. Trước enforce cần synthetic unit tests, sandbox server dry-run, canary namespace/node pool, change approval, metrics admission latency/denials và rollback. Nhưng rollback không nên là “xóa toàn bộ validation” nếu chỉ một workload không tương thích; cần limited exception và remediation.

### 20.6. Policy SLO

Theo dõi tỷ lệ Pods được quét (bao gồm init/ephemeral), số missing-fields, parser/schema failures, baseline drift, admission denials, exception expiry, runtime coverage/guest blind spots, CI scan duration và false positive triage. Một dashboard 100% PASS trong khi scanner chỉ xử lý Deployment containers đầu tiên là metric không đáng tin.

### 20.7. Chứng nhận workload qua bằng chứng, không qua trang dashboard

```yaml
# EXAMPLE result document — deliberately NOT a passing result.
workload: orders-api
checks:
  static_user: PASS
  static_caps: PASS
  static_mounts: PASS
  static_namespaces: PASS
  kubernetes_api_identity: NEEDS_REVIEW
  runtime_process_identity: NOT_TESTED
  runtime_mounts: NOT_TESTED
  runtime_namespace_proof: NOT_TESTED
  negative_admission_tests: NOT_TESTED
decision: CONDITIONAL_HOLD
owner: platform-security
```

Tài liệu này mô tả một policy run, không phải chứng nhận cluster thật đã pass.

## 21. Lab A — Kiểm tra ma trận người dùng, quyền, mount và namespace (offline)

### 21.1. Điều kiện

Lab A hoàn toàn **trên giấy/Markdown**, không dùng cluster, shell, Docker hoặc package bên ngoài. Mục tiêu là phân biệt một field có mặt với *effective assurance* thực sự.

### 21.2. Bộ giả định

Một web app standard trong namespace `orders-prod`:

- Image `registry.example.invalid/orders@sha256:PLACEHOLDER` (digest minh họa, không pull được).
- Pod securityContext yêu cầu UID 10001, runAsNonRoot true, GID 10001.
- App container drop ALL caps, privileged false, allowPrivilegeEscalation false, RO rootfs.
- Volume `scratch` là `emptyDir` RW tại `/tmp`.
- Volume `config` là ConfigMap mounted readOnly tại `/app/config`.
- Không hostPID/hostIPC/hostNetwork/shareProcessNamespace.
- Pod automount token false; SA có quyền cần review độc lập.
- Không có evidence actual process/CSI/namespace từ node.

### 21.3. Bước A1 — Đối chiếu từng control

| Kiểm tra | Kết quả từ fixture | Phân loại |
|---|---|---|
| USER-001 (UID) | Explicit 10001 và runAsNonRoot true | PASS_CONFIG |
| USER-002 (GID) | runAsGroup 10001, supplementary groups unknown | PASS primary GID; NEEDS_REVIEW group membership |
| PRIV-001/002 | privileged false, allowPrivilegeEscalation false | PASS_CONFIG |
| PRIV-003 | Drop ALL, no add | PASS_CONFIG |
| PRIV-004 | Seccomp field chưa nêu trong fixture | NEEDS_REVIEW |
| MOUNT-001 | RO rootfs | PASS_CONFIG |
| MOUNT-003 | RW `/tmp` allowed; config RO | PASS_CONFIG for listed paths |
| MOUNT-002 | Không hostPath trong volume list giả | PASS_CONFIG within fixture |
| NS-001/002 | host* và shareProcessNamespace false | PASS_CONFIG |
| API-001 | SA grants chưa audit | NEEDS_REVIEW |
| RUNTIME-ALL | Không có actual process/mount/ns evidence | NOT_TESTED |

**Không gộp** các PASS_CONFIG thành full PASS; còn seccomp, groups, RBAC và runtime chưa được xác minh.

### 21.4. Bước A2 — Thử phản chứng

Lần lượt thay một dữ liệu (chỉ trên giấy):

1. App có `runAsUser: 0` ở container-level → phải FAIL dù Pod-level UID 10001.
2. Init container `privileged: true` → FAIL dù app container compliant.
3. App `capabilities.add: ["SYS_ADMIN"]` → FAIL theo strict profile dù drop ALL.
4. `hostPID: true` → FAIL, không phải userns.
5. `hostPath` volume RW tới `/var/run` → FAIL.
6. `readOnlyRootFilesystem: true` nhưng `/app/bin` mount PVC RW → FAIL writable-path policy.
7. `automountServiceAccountToken: false` nhưng projected SA token manually mounted → không được PASS API-token control.
8. `runtimeClassName: sandbox` nhưng thiếu handler/guest evidence → NEEDS_REVIEW runtime isolation.

### 21.5. Bước A3 — Evidence cần xin từ đúng owner

- Platform: persisted Pod UID, actual container runtime/CRI handler, node/Pod OS.
- Runtime owner: effective process UID/GID/caps/no-new-privs, trusted mount/namespace evidence.
- Storage owner: actual PVC/CSI ACL, mount RW/RO, file mode (không đọc contents).
- IAM owner: SA/RBAC/cloud grants và audit metadata.
- Security: admission policy version, exceptions/expiry, negative test outcomes.

### 21.6. Câu hỏi thảo luận

1. Nếu `runAsNonRoot` true nhưng không có `runAsUser`, kết luận có thể là gì?
2. Nếu image `USER` dùng string name, ai có thể xác minh UID số cuối?
3. Nếu Pod có `hostNetwork: false` nhưng NetworkPolicy không áp egress, kết luận network isolation gì?
4. Nếu `ConfigMap` read-only nhưng backend author cập nhật dữ liệu, app có còn thấy config mới không theo semantics?
5. Vì sao không nên kiểm tra `CAP_SYS_ADMIN` bằng cách tự tạo privileged helper?
6. Có thể dùng một Pod file mode/ACL fixture để test permission, nhưng tại sao không được áp với production PVC?

### 21.7. Điều kiện đạt

Bài nộp phải có **expected, observed, phase, verdict, evidence gap** cho từng control. Mọi negative case đánh đúng FAIL/NEEDS_REVIEW. Không kết luận “container không thể thoát host” chỉ vì profile tĩnh đạt.

## 22. Lab B — Python standard library linter trên fixtures trong bộ nhớ

### 22.1. Mục tiêu và an toàn

Script là một **mô hình tĩnh** để kiểm tra cấu trúc tương tự Pod spec (dictionary Python). Nó **không đọc file, ghi file, mở network, chạy shell, đọc kubeconfig, gọi Kubernetes API, Docker hoặc cloud IAM**; mọi inputs được khai báo trong bộ nhớ. Worker không chạy Python trong nhiệm vụ này. Người học có thể copy vào file sandbox do mình quản lý rồi chạy nếu được phép.

Mô hình cố ý dùng một *policy nội bộ strict cho standard Linux app*, không giả danh việc tái hiện đầy đủ Kubernetes Pod Security Standards hoặc OCI/kubelet defaulting. Nó đánh giá:

- UID, runAsNonRoot, privileged, allowPrivilegeEscalation, drop/add caps, rootfs, seccomp.
- Các cờ hostPID/hostIPC/hostNetwork/shareProcessNamespace.
- HostPath và projected SA token có thể gây exposure.
- Writable mount path allowlist và volume references.
- **Tất cả** app/init/ephemeral containers; Pod securityContext inheritance.
- Missing fields -> NEEDS_REVIEW, không tự PASS.

### 22.2. Script hoàn chỉnh

```python
#!/usr/bin/env python3
"""Offline Pod-like security policy exercise. Uses in-memory fixtures only."""

from copy import deepcopy

HOST_FLAGS = ("hostPID", "hostIPC", "hostNetwork", "shareProcessNamespace")
CONTAINER_TYPES = ("containers", "initContainers", "ephemeralContainers")
ALLOWED_RW = {"/tmp"}


def effective(container, pod_context, field):
    """Resolve only fields known to exist at Pod + container scope."""
    child = container.get("securityContext", {})
    if field in child:
        return child[field]
    return pod_context.get(field)


def report(pod):
    """Return tuples (rule_id, subject, verdict, explanation)."""
    spec = pod["spec"]
    pod_context = spec.get("securityContext", {})
    result = []

    def add(rule, subject, verdict, reason):
        result.append((rule, subject, verdict, reason))

    if spec.get("os", {}).get("name", "linux") == "windows":
        add("OS-001", "pod", "NEEDS_REVIEW",
            "Windows Pod requires separate OS policy; Linux rules not tested")
        return result

    for flag in HOST_FLAGS:
        value = spec.get(flag)
        verdict = "FAIL" if value is True else (
            "PASS" if value is False else "NEEDS_REVIEW")
        add("NS-001", "pod", verdict, flag + "=" + str(value))

    automount = spec.get("automountServiceAccountToken")
    add("API-001", "pod",
        "PASS" if automount is False else (
            "FAIL" if automount is True else "NEEDS_REVIEW"),
        "automountServiceAccountToken=" + str(automount))

    volumes = {v.get("name"): v for v in spec.get("volumes", [])}
    for name, volume in volumes.items():
        if "hostPath" in volume:
            add("MOUNT-002", str(name), "FAIL", "hostPath in volumes")
        if any("serviceAccountToken" in source
               for source in volume.get("projected", {}).get("sources", [])):
            add("API-002", str(name), "FAIL", "projected SA token mounted")

    for kind in CONTAINER_TYPES:
        for container in spec.get(kind, []):
            name = kind + "/" + container.get("name", "UNNAMED")
            context = container.get("securityContext", {})
            uid = effective(container, pod_context, "runAsUser")
            nonroot = effective(container, pod_context, "runAsNonRoot")

            add("USER-001", name,
                "FAIL" if uid == 0 or nonroot is False else (
                    "PASS" if isinstance(uid, int) and uid > 0
                    and nonroot is True else "NEEDS_REVIEW"),
                "uid=" + str(uid) + " nonroot=" + str(nonroot))

            for flag in ("privileged", "allowPrivilegeEscalation"):
                value = context.get(flag)
                # This strict exercise requires explicitly false values.
                verdict = "PASS" if value is False else (
                    "FAIL" if value is True else "NEEDS_REVIEW")
                add("PRIV-001", name, verdict, flag + "=" + str(value))

            caps = context.get("capabilities")
            if caps is None:
                add("PRIV-003", name, "NEEDS_REVIEW",
                    "capabilities not explicitly defined")
            else:
                drops = set(caps.get("drop", []))
                added = set(caps.get("add", []))
                verdict = "PASS" if "ALL" in drops and not added else "FAIL"
                add("PRIV-003", name, verdict,
                    "drop_all=" + str("ALL" in drops)
                    + " add=" + str(sorted(added)))

            ro_root = context.get("readOnlyRootFilesystem")
            add("MOUNT-001", name,
                "PASS" if ro_root is True else (
                    "FAIL" if ro_root is False else "NEEDS_REVIEW"),
                "readOnlyRootFilesystem=" + str(ro_root))

            profile = effective(container, pod_context, "seccompProfile")
            ptype = profile.get("type") if isinstance(profile, dict) else None
            add("PRIV-004", name,
                "PASS" if ptype == "RuntimeDefault" else (
                    "FAIL" if ptype == "Unconfined" else "NEEDS_REVIEW"),
                "seccomp.type=" + str(ptype))

            for mount in container.get("volumeMounts", []):
                path = mount.get("mountPath")
                volume = mount.get("name")
                if volume not in volumes:
                    add("MOUNT-003", name, "FAIL",
                        "unknown volume reference: " + str(volume))
                    continue
                # Missing readOnly defaults to writable in this exercise.
                writable = mount.get("readOnly") is not True
                verdict = "FAIL" if writable and path not in ALLOWED_RW \
                    else "PASS"
                add("MOUNT-003", name, verdict,
                    str(path) + " writable=" + str(writable))
    return result


GOOD = {
    "spec": {
        "os": {"name": "linux"},
        "securityContext": {
            "runAsUser": 10001,
            "runAsNonRoot": True,
            "seccompProfile": {"type": "RuntimeDefault"},
        },
        "hostPID": False,
        "hostIPC": False,
        "hostNetwork": False,
        "shareProcessNamespace": False,
        "automountServiceAccountToken": False,
        "volumes": [{"name": "scratch", "emptyDir": {}}],
        "containers": [{
            "name": "app",
            "securityContext": {
                "privileged": False,
                "allowPrivilegeEscalation": False,
                "capabilities": {"drop": ["ALL"], "add": []},
                "readOnlyRootFilesystem": True,
            },
            "volumeMounts": [
                {"name": "scratch", "mountPath": "/tmp", "readOnly": False}
            ],
        }],
        "initContainers": [],
        "ephemeralContainers": [],
    }
}


def has_failure(rows, rule=None):
    return any(verdict == "FAIL" and (rule is None or rid == rule)
               for rid, _, verdict, _ in rows)


good = report(GOOD)
assert good and all(v == "PASS" for _, _, v, _ in good)

root = deepcopy(GOOD)
root["spec"]["containers"][0]["securityContext"]["runAsUser"] = 0
assert has_failure(report(root), "USER-001")

privileged_init = deepcopy(GOOD)
privileged_init["spec"]["initContainers"] = [{
    "name": "installer",
    "securityContext": {
        "privileged": True,
        "allowPrivilegeEscalation": False,
        "capabilities": {"drop": ["ALL"], "add": []},
        "readOnlyRootFilesystem": True,
    },
}]
assert has_failure(report(privileged_init), "PRIV-001")

hostpath = deepcopy(GOOD)
hostpath["spec"]["volumes"].append({
    "name": "hostdata", "hostPath": {"path": "/var/run"}
})
assert has_failure(report(hostpath), "MOUNT-002")

bad_mount = deepcopy(GOOD)
bad_mount["spec"]["containers"][0]["volumeMounts"][0]["mountPath"] = "/app/bin"
assert has_failure(report(bad_mount), "MOUNT-003")

hostpid = deepcopy(GOOD)
hostpid["spec"]["hostPID"] = True
assert has_failure(report(hostpid), "NS-001")

capadd = deepcopy(GOOD)
capadd["spec"]["containers"][0]["securityContext"]["capabilities"]["add"] = [
    "SYS_ADMIN"
]
assert has_failure(report(capadd), "PRIV-003")

unknown_uid = deepcopy(GOOD)
del unknown_uid["spec"]["securityContext"]["runAsUser"]
rows = report(unknown_uid)
assert any(rid == "USER-001" and v == "NEEDS_REVIEW"
           for rid, _, v, _ in rows)

manual_token = deepcopy(GOOD)
manual_token["spec"]["volumes"].append({
    "name": "projected-token",
    "projected": {"sources": [{"serviceAccountToken": {
        "path": "token", "audience": "lab.example.invalid"
    }}]},
})
manual_token["spec"]["containers"][0]["volumeMounts"].append({
    "name": "projected-token",
    "mountPath": "/var/run/secrets/manual",
    "readOnly": True,
})
assert has_failure(report(manual_token), "API-002")

print("GOOD checks:", len(good))
print("Negative cases:", 8)
print("LAB PASS")
```

### 22.3. Expected output và ý nghĩa

```text
GOOD checks: 12
Negative cases: 8
LAB PASS
```

Đây là output **dự kiến**, không phải Worker đã thực chạy script. Giá trị 12 được tính từ 4 host flags + 1 SA automount + 1 USER + 2 privilege flags + 1 capability + 1 rootfs + 1 seccomp + 1 mount; negative cases kiểm tra root, privileged init, hostPath, RW mount sai, hostPID, capability SYS_ADMIN, unknown UID và manual token.

### 22.4. Những giới hạn cố ý

1. Dictionary fixtures chưa phải Kubernetes schema-valid manifests hoàn chỉnh.
2. Script không parse YAML, không render Helm/Kustomize và không kết nối Kubernetes.
3. Nó yêu cầu explicit booleans, trong khi Kubernetes defaults và PSA có rules khác; đây là *internal strict training policy*.
4. Không kiểm tra image `USER`, runtime `CapEff`, POSIX ACL, CSI/backend permissions, cloud IAM, actual namespace inodes.
5. Không xem container-level `runAsGroup`, `fsGroup` hoặc `supplementalGroups`; người học mở rộng.
6. Missing `spec.os` đang được giả định Linux theo fixture; production phải xác minh node OS/runtime.
7. Không tính numeric UID của ephemeral container qua final runtime; script chỉ inspect declared spec.
8. `MOUNT-003` chỉ so exact path strings, không phát hiện mount path overlap/traversal/subPath semantics.
9. Linter không bao phủ RuntimeClass handler/guest kernel evidence.
10. PASS chỉ là **PASS_CONFIG** trong fixture, không có admission/runtime/security proof.

### 22.5. Thử nâng cấp (trên giấy hoặc môi trường offline)

- Thêm Pod with `initContainers` có `hostPath` mount.
- Thêm ephemeral container thiếu securityContext → NEEDS_REVIEW.
- Thêm image default root nhưng runAsNonRoot true/no runAsUser → NEEDS_REVIEW thay vì PASS.
- Thêm Windows Pod → return OS NEEDS_REVIEW, không áp Linux checks.
- Thêm override container `runAsUser: 10002` → PASS nếu nonroot true.
- Thêm volume mount readOnly nhưng `/app/config` → PASS mount mode, song still check data exposure.
- Thêm `hostUsers:false` khi platform chưa support → dependency/NEEDS_REVIEW, không tự pass.
- Thêm `supplementalGroupsPolicy` strict rule theo target Kubernetes version.
- Tạo report có policy version, evidence source và per-check owner.

### 22.6. Không dùng script như admission controller thật

Script chỉ phục vụ hiểu logic. Một production tool cần schema validation, Kubernetes version support, YAML duplicate-key policy, dry-run/admission tests, audit/evidence handling, proper workload paths, type validation, exception governance và performance budgets.

## 23. Lab C — Inventory Docker và Kubernetes chỉ đọc, có phân quyền

### 23.1. Điều kiện an toàn

Lab C **tùy chọn** nếu người học đã có Docker sandbox hoặc namespace Kubernetes `security-lab` được platform owner cho phép. Không yêu cầu chạy container mới, privileged daemon, root shell hoặc cài collector. Nếu không có quyền, người học có thể phân tích sample outputs sau như fixtures.

Các command chỉ xem **metadata đã chọn**, không dump env, Secret.data hoặc file content. Docker group trên rootful daemon có khả năng mang quyền host cao; **không yêu cầu tự thêm tài khoản vào nhóm Docker** để hoàn thành lab.

### 23.2. Bước C1 — Kiểm tra Docker container do mình sở hữu

```bash
# Chỉ trong Docker sandbox thuộc quyền quản lý của người học.
docker inspect --format \
  'Name={{.Name}} User={{.Config.User}} Privileged={{.HostConfig.Privileged}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}' \
  LAB_CONTAINER_NAME

docker inspect --format \
  'CapAdd={{json .HostConfig.CapAdd}} CapDrop={{json .HostConfig.CapDrop}} SecurityOpt={{json .HostConfig.SecurityOpt}}' \
  LAB_CONTAINER_NAME

docker inspect --format \
  'PID={{.HostConfig.PidMode}} NET={{.HostConfig.NetworkMode}} IPC={{.HostConfig.IpcMode}}' \
  LAB_CONTAINER_NAME

docker inspect --format \
  '{{range .Mounts}}{{.Type}} {{.Destination}} RW={{.RW}}{{println}}{{end}}' \
  LAB_CONTAINER_NAME
```

Docker metadata `User` có thể là string/default, cap lists có thể biểu diễn config khác effective process cap sets. `NetworkMode` như bridge không chứng minh egress deny; `Mounts[].RW=false` không chứng minh backend volume không thể bị Pod khác ghi.

### 23.3. Bước C2 — Tạo bảng kết quả

| Docker field | Giá trị giả | Verdict |
|---|---|---|
| `Config.User` | `10001:10001` | PASS_CONFIG user identity |
| `HostConfig.Privileged` | `false` | PASS_CONFIG |
| `HostConfig.CapDrop` | `["ALL"]` | PASS_CONFIG if no unexpected CapAdd |
| `HostConfig.ReadonlyRootfs` | `true` | PASS_CONFIG rootfs |
| `.Mounts` | one RW volume at `/tmp` | Needs path/volume owner review |
| `PidMode/NetworkMode/IpcMode` | default isolated modes | Confirm runtime/host mapping and actual namespace context |

Nếu người học không chạy Docker, ghi **SYNTHETIC** và không đánh dấu `PASS_RUNTIME`.

### 23.4. Bước C3 — Xác nhận quyền Kubernetes

```bash
kubectl auth can-i get pods -n security-lab
kubectl auth can-i get events -n security-lab
kubectl auth can-i get deployments -n security-lab
```

Nếu `no` hoặc `Forbidden`, dừng truy vấn và dùng fixture; không mượn kubeconfig admin hay thêm `--as` để impersonate.

### 23.5. Bước C4 — Pod securityContext/namespace metadata

```bash
# User/namespace flags của một Pod lab đã tồn tại.
kubectl get pod POD_NAME -n security-lab \
  -o jsonpath='{.metadata.uid}{"\t"}{.spec.nodeName}{"\t"}{.spec.hostPID}{"\t"}{.spec.hostIPC}{"\t"}{.spec.hostNetwork}{"\n"}'

kubectl get pod POD_NAME -n security-lab \
  -o jsonpath='{.spec.securityContext.runAsUser}{"\t"}{.spec.securityContext.runAsGroup}{"\t"}{.spec.securityContext.runAsNonRoot}{"\n"}'

kubectl get pod POD_NAME -n security-lab \
  -o jsonpath='{range .spec.containers[*]}{.name}{"\t"}{.securityContext.privileged}{"\t"}{.securityContext.allowPrivilegeEscalation}{"\t"}{.securityContext.readOnlyRootFilesystem}{"\n"}{end}'

kubectl get pod POD_NAME -n security-lab \
  -o jsonpath='{range .spec.initContainers[*]}{.name}{"\t"}{.securityContext.privileged}{"\n"}{end}'
```

Những field không hiện ra có thể là **không khai báo**, không được tự in `false`/`true` cho mọi field. Container-level `runAsUser` có thể override Pod-level. Pod `spec.os.name`/RuntimeClass/`hostUsers` support tùy version cần ghi trong report.

### 23.6. Bước C5 — Kết luận có giới hạn

Mẫu báo cáo:

```yaml
# LAB EVIDENCE — hypothetical; not actual cluster output.
source: read-only-kubernetes-api
namespace: security-lab
pod_uid: synthetic-pod-uid-01
checks:
  hostPID_config: PASS
  runAsUser_config: PASS
  all_containers_checked: NEEDS_REVIEW
  runtime_effective_caps: NOT_TESTED
  runtime_mount_namespace: NOT_TESTED
  serviceaccount_rbac: NOT_TESTED
decision: CONFIG_PARTIAL
```

Điều quan trọng là nêu rõ **field nào quan sát, field nào còn thiếu**, không tạo kết luận runtime toàn diện từ vài dòng JSONPath.

### 23.7. Vì sao không `kubectl exec` để chạy `id`?

`kubectl exec` là thay đổi activity của Pod, cần quyền vào container và có thể ảnh hưởng forensic evidence. Với Pod sản xuất, chỉ dùng nếu IR/operator đã phê duyệt; trong lab này không cần. Dữ liệu runtime nếu cần được platform owner cung cấp từ source đã có hoặc canary sandbox riêng.

### 23.8. Bài nộp

Một bảng gồm command đã được phép hay không, output là fixture hay actual, namespace/Pod UID, các fields cấu hình đã xem, những kết luận không thể đưa ra và những owner cần cung cấp evidence tiếp theo.

## 24. Lab D — RBAC, mount và namespace tabletop không thay cấu hình

### 24.1. Kịch bản

Hai workload trong hai Kubernetes Namespaces khác nhau:

```text
Pod A: namespace=orders, node=node-a, Linux UID=10001,
       hostNetwork=false, SA=orders-sa,
       PVC=customer-data mounted readOnly,
       no hostPath.

Pod B: namespace=reports, node=node-a, Linux UID=10001,
       hostNetwork=false, SA=reports-sa,
       same backend PVC mounted readWrite,
       no hostPath.

RBAC:
  orders-sa: get pods only in orders.
  reports-sa: get configmaps only in reports.

NetworkPolicy:
  orders-to-reports: allowed by selected policy.
```

Mọi dữ liệu là **giả lập**. Mặc dù Pods ở Kubernetes Namespaces khác nhau, chúng chia sẻ host kernel theo standard Linux container model và có thể dùng chung backend storage; UID trùng nhau không tự cấp quyền Kubernetes API chung.

### 24.2. Bước D1 — Lập bốn ranh giới

| Ranh giới | Pod A | Pod B | Kết luận |
|---|---|---|---|
| Linux user | UID 10001 | UID 10001 | Cùng con số không tự đồng nhất namespace/permission context |
| Kubernetes API | orders-sa grants | reports-sa grants | RBAC phân scope; không suy từ UID |
| Filesystem | PVC RO mount | PVC RW mount | Backend có thể bị B sửa, A vẫn đọc data theo permission |
| Linux/network namespace | hostNetwork false, same node | hostNetwork false, same node | Không share host netns mặc định, nhưng service route có thể |

### 24.3. Bước D2 — Thử thay assumptions trên giấy

1. Nếu Pod A được set `hostPID: true`, những risk paths nào tăng?
2. Nếu Pod B `privileged: true` và mount host root RW, phạm vi trust node có thay đổi?
3. Nếu Pod A `hostUsers: false`, host UID mapping cần evidence gì?
4. Nếu Pod B share process namespace *within Pod* nhưng không hostPID, có phải nhìn mọi host processes không?
5. Nếu A `readOnlyRootFilesystem: true`, A có còn đọc PVC và ghi emptyDir không?
6. Nếu orders-sa được bind ClusterRole ở namespace orders, quyền đó có áp toàn cluster không?
7. Nếu `NetworkPolicy` hiện tại default-deny, liệu lúc incident tuần trước cũng thế không?
8. Nếu B ghi PVC, A có thể đọc nội dung mới không và bằng chứng nào cần?

### 24.4. Bước D3 — Đề xuất negative tests an toàn

Không gửi network traffic tới backend thật. Thay vào đó:

- Unit test policy với `hostPID: true` → FAIL static.
- Unit test allowed-writable-path sai → FAIL.
- Unit test RBAC wildcard grant → FAIL.
- Unit test volumeMount readOnly true nhưng backend RW → **config PASS riêng cho A**, storage ACL NEEDS_REVIEW.
- Test admission deny trong cluster sandbox qua server-side dry-run khi owner cho phép; không persist object.
- Test application file permissions trên **dữ liệu giả** trong sandbox riêng, không sửa PVC thật.

### 24.5. Bước D4 — Viết kết luận

Định dạng:

```text
Observed in fixture:
  A and B have nonzero Linux UID, separate SA identities.
  Same backend storage, different mount modes.
  Both on node-a but no hostNetwork configured.

Validated only statically:
  UID configuration, mount intent, hostNetwork flag.

Unknown:
  Actual process UID/caps, backend ACL, CNI enforcement,
  historic RBAC grants, effective user namespaces.

Decision:
  PASS_CONFIG for explicit listed controls;
  NEEDS_REVIEW for storage authorization/runtime.
```

### 24.6. Điều kiện đạt

Không nhầm Kubernetes Namespace với Linux namespace, không coi cùng UID là cùng API principal, không coi RO PVC mount bảo vệ dữ liệu khỏi người ghi khác, không tự test permissions bằng khai thác trên cluster thật.

## 25. Lab E — CI gate và incident tabletop khi policy bị bỏ qua

### 25.1. Kịch bản

Một release CI chạy policy-as-code và báo PASS_CONFIG. Sau đó operator phát hiện Deployment có sidecar thêm `hostPath` và ServiceAccount mới được cấp quyền `list secrets`; runtime sensor không thấy process events trong 5 phút sau node kernel upgrade.

```text
08:00 CI static manifest PASS_CONFIG
08:05 admission mutator injects sidecar with hostPath (hypothetical)
08:06 persisted Pod created
08:20 ServiceAccount RoleBinding changed; API audit indicates success
08:30 node kernel upgrade
08:31 runtime sensor hook attach fails
08:35 dashboard reports 0 suspicious process events
08:36 security review begins
```

Đây là **tabletop**, không phản ánh release hoặc sự cố thật.

### 25.2. Câu hỏi điều tra

1. Vì sao CI PASS_CONFIG không xác nhận persisted Pod?
2. Sidecar có `hostPath` phải được kiểm ở admission/periodic drift như thế nào?
3. Ai có quyền sửa mutating webhook/sidecar injection?
4. RoleBinding mới có impact gì và audit `list secrets` success có chứng minh reading không?
5. Vì sao 0 suspicious process events sau kernel upgrade không chứng minh an toàn?
6. Nếu Pod dùng Kata, host sensor có thấy guest exec không?
7. Có nên xóa Pod hay drain node ngay khi policy drift xuất hiện không?
8. Incident data privacy yêu cầu gì khi thu `docker inspect` và API audit?
9. Ai có quyền approve hostPath exception và trong bao lâu?
10. Negative tests nào chứng minh không còn admission bypass?

### 25.3. Kế hoạch hành động phòng thủ

**Phân tích config:** Lấy persisted Pod UID, sidecar/container mounts, admission audit, webhook/policy versions và render digest (metadata đã redacted).

**Kiểm tra identity:** Xem RoleBinding diff, actor, SA effective permissions qua authorized audit; không đọc Secret.data hoặc tự impersonate principal.

**Khôi phục visibility:** Platform owner xem sensor driver/kernel/BTF/hook support, dropped events, queue/collector lag, canary negative/positive fixtures; đánh dấu monitoring gap.

**Containment:** Security/incident owner đánh giá host access/possible credential exposure; hạn chế quyền/hạ tầng theo change control, bảo toàn evidence. Tránh xóa Pod trước forensic decision nếu nguy cơ không đang diễn ra.

**Cải tiến:** Admission policy cover injected containers, policy drift scanner, RBAC change alert, signed agent images, canary node upgrade, exception ownership và rollback.

### 25.4. Release gate decision

```yaml
# SYNTHETIC TABLETOP RECORD — actions not executed.
release: synthetic-orders-v2
static_policy: PASS_CONFIG
persisted_pod_policy: FAIL
  # Reason: injected sidecar with unapproved hostPath
rbac_review: FAIL
  # Reason: unexpected list secrets grant
runtime_attestation: NOT_TESTED
  # Reason: node sensor unable to attach hooks
negative_admission_tests: NEEDS_REVIEW
decision: BLOCK_RELEASE_AND_INVESTIGATE
owner: platform-security
approver: incident-commander
```

**Từ ngữ chuẩn:** “Phát hiện policy drift và monitoring blind spot; chưa đủ evidence ứng dụng đã bị khai thác.” Không ghi “Secrets stolen” nếu chỉ có RoleBinding grant; không ghi “node safe” nếu sensor attach failed.

### 25.5. Điều kiện phục hồi

1. Sidecar mount đã được review/loại theo policy, lịch sử thay đổi được preserve.
2. RBAC/service identity grants đạt least privilege và có audit.
3. Admission negative tests pass trên đúng version/namespace, không silent bypass.
4. Runtime sensor/CRI hooks hoặc guest telemetry coverage được xác minh.
5. Runtime process/mount/namespace evidence có confidence và event-drop metrics.
6. Release artifact digest/signatures/ownership được đối chiếu.
7. Exception/rollback và monitoring runbook được duyệt.
8. Incident decision cập nhật confirmed/suspected/exposed/unknown.

### 25.6. Bài nộp

Viết issue report có failure origin từng phase (source/admission/runtime/IAM), asset impact, evidence IDs, owner, containment recommendation *không thực thi*, validation plan và giới hạn kết luận. Không biến missing logs thành PASS.

## 26. Troubleshooting khi kiểm tra báo sai, thiếu hoặc không tương thích

### 26.1. Ma trận triệu chứng

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra an toàn |
|---|---|---|
| CI PASS nhưng Pod thực có hostPath | Render khác, sidecar injection, manual patch | Persisted Pod vs render digest và admission audit |
| CI không thấy privileged init | Linter chỉ quét `containers[]` | Quét `initContainers[]`/`ephemeralContainers[]` |
| Field `runAsUser` trống | Kế thừa Pod-level hoặc image user | Resolved inheritance; image config evidence |
| `runAsNonRoot:true` nhưng Pod fail start | Image user không numeric hoặc root/unknown theo kubelet | Pod Events/kubelet reason từ owner |
| `runAsUser` nonzero mà file access vẫn quá rộng | Supplementary groups, ACL/CSI, writable PVC | Effective groups/permissions in sandbox |
| Container thiếu `allowPrivilegeEscalation` | Manifest default, policy explicitness | Return NEEDS_REVIEW; runtime NoNewPrivs |
| Caps drop ALL nhưng syscall privileged thành công | Kernel namespace/resource context, other privileges | Process CapEff/LSM/runtime evidence |
| `privileged:false` mà host accessible | hostPath/socket/hostNetwork/identity | Full mount/namespace/API inventory |
| Seccomp `RuntimeDefault` nhưng behavior khác | Runtime defaults/version | Actual CRI/host policy + negative tests |
| AppArmor profile declared, no effect | Node module/profile not loaded/unsupported | Platform LSM status evidence |
| SELinux file access bị chặn ngoài dự kiến | Labeling, CSI mount context, policy | SELinux audit and file labels via owner |
| RO rootfs nhưng app vẫn ghi file | Writable `emptyDir`/PVC or bind mount | Actual mount destinations/mode |
| `volumeMount.readOnly:true` nhưng file changed | Other writer/backend writes | Storage access audit and owner |
| Token volume xuất hiện dù automount false | Manual projected token source | Inspect volumes and every volumeMount |
| Docker `Config.User` rỗng | Image default/root/overridden user | Inspect final OCI config, actual UID |
| Docker `CapDrop` null | Runtime defaults/daemon settings | Do not infer ALL; effective CapEff evidence |
| Docker inspect output rò password | Full env/labels/raw dump | Restrict, redact, rotate if exposure |
| API `kubectl auth can-i` là no | Current caller lacks access | Do not impersonate, ask scoped owner |
| Pod có `hostNetwork:false` nhưng route tới node | CNI/network policy and special paths | NetworkPolicy + CNI enforcement evidence |
| Linux Namespace khác Kubernetes Namespace | Concept mismatch | Separate API namespace and kernel ns inode |
| `hostPID:false` nhưng thấy process PID 1 | PID namespace local PID 1 | Compare host/guest namespace identities |
| `hostUsers:false` bị API reject | Unsupported feature/version/node/runtime | Check target support matrix |
| Rootless app gặp PVC EACCES | UID mapping/CSI backend ACL | Idmapped mount/`fsGroup` support |
| Kata Pod thiếu host eBPF process event | Guest kernel blind spot | Guest/runtime-specific telemetry |
| PSA label restricted nhưng new Pod admitted unexpectedly | Namespace/version/exemption/preexisting Pod | Verify actual admission policy, audit |
| PSA restricted chặn CSI system Pod | Policy scope thiếu system-agent exception | Owner review; narrower namespace/node controls |
| Admission webhook outage khiến app deploy | Failure policy or bypass | Audit webhook health/failurePolicy |
| Result PASS nhưng app dùng cloud role quá rộng | Scanner chỉ xem K8s RBAC | Add independent IAM graph gate |
| Negative test chỉ báo 403 | Có thể do RBAC thay vì policy mong đợi | Confirm reason/field/policy source |
| Sensor Pod Running nhưng không có events | Driver/hook/BTF attach fail | Hook health and source/drop counters |
| Checklist “100%” nhưng bỏ CronJob | Resource path not supported | Scope inventory and unsupported as NEEDS_REVIEW |
| Old Pod vẫn nhiều quyền sau CI fix | Not rolled/reconciled, historical instance | Pod UID/revision/runtime drift scan |

### 26.2. Diagnostic flow theo từng phase

```mermaid
flowchart TD
  A["Finding surprising / missing"]
  B{"Source/rendered manifest correct?"}
  C["Render/schema/overlay/dup-key investigation"]
  D{"Persisted Pod matches expected?"}
  E["Admission/defaulting/mutation/RBAC audit"]
  F{"Runtime source covers process/mount/ns?"}
  G["Node/CRI/guest/version/telemetry health"]
  H{"Expected denial observed?"}
  I["Check event outcome and which control denied"]
  J["Report phase-specific PASS/FAIL/NEEDS_REVIEW"]
  A --> B
  B -->|"No"| C
  B -->|"Yes"| D
  D -->|"No"| E
  D -->|"Yes"| F
  F -->|"No/unknown"| G
  F -->|"Yes"| H
  H -->|"No/unknown"| I
  H -->|"Yes"| J
  C --> J
  E --> J
  G --> J
  I --> J
```

Đôi khi một finding chỉ có PASS_CONFIG trong khi runtime stage vẫn NOT_TESTED; không cố “giải quyết” bằng việc ép kết quả tổng thành PASS.

### 26.3. Khi image USER không khớp process

Kiểm tra image config digest thật, container/Pod securityContext override, admission mutation, entrypoint/spawned process credentials và userns mapping. Một binary setuid/file capability cũng có thể đổi effective credentials theo runtime/LSM. Không dùng một `id` từ ephemeral debug shell để kết luận PID 1 đang chạy cùng user.

### 26.4. Khi mount read-only không hoạt động như mong đợi

Xác định mount là rootfs, bind/hostPath, PVC/CSI, projected volume hay `emptyDir`; tìm actual mount point, namespace, file ACL và possible second writer. `ReadOnlyRootFilesystem` chỉ bao rootfs, còn `volumeMount.readOnly` chỉ bao mount được khai báo. Đừng sửa production PV ownership hoặc làm node remount để kiểm thử.

### 26.5. Khi kernel/runtime version thay đổi

Kiểm tra:

1. Kubelet/CRI/container runtime version và supported securityContext fields.
2. Seccomp profile compatibility và actual process `Seccomp`.
3. AppArmor/SELinux availability/profile load.
4. User namespace support và CSI idmapped mounts.
5. eBPF/LSM sensor hook status nếu dùng.
6. RuntimeClass handler/guest path nếu Pod sandboxed.
7. Negative fixtures trên staging và rollback plan.

Nếu một field không còn được hỗ trợ, không im lặng bỏ nó để deploy bằng runtime yếu hơn.

### 26.6. Khi policy engine báo pass dù thiếu toàn bộ initContainers

Đây là **coverage failure**. Trước khi mở rộng enforcement, bắt buộc thêm positive/negative fixtures cho init/ephemeral/sidecar và CronJob path. Một Pod có privileged init đã chạy trước app còn có thể để lại data/volume effects dù app compliant.

### 26.7. Khi quá nhiều false positives

Tránh allowlist namespace vĩnh viễn. Phân workload classes, có owner/exception expiry cho CSI/CNI/monitoring, review security requirement thật, verify observed outcome/defaulting, rồi sửa policy logic hoặc application compatibility. Không sửa bằng cách xóa toàn bộ rule kiểm tra hostPath.

### 26.8. Khi thiếu quyền xem evidence

Thiếu RBAC là bình thường; không tự thêm `cluster-admin`, impersonate hoặc lấy credentials người khác. Nhờ authorized platform/security team cung cấp **sanitized fields** và evidence reference theo data classification. Mọi kết luận chưa có nguồn phải được ghi `NOT_TESTED`/`NEEDS_REVIEW`.

### 26.9. Chống kết luận sai khi không có log

Không thấy syscall denial trên sensor không chứng minh Seccomp/LSM không hoạt động; cũng không chứng minh mọi action đã thành công. Sensor có thể không bao syscall, có filter/drop, hoặc Pod dùng guest VM. Cần source coverage, kernel hook state và selective safe tests.

### 26.10. Các lệnh không nên biến thành “security validation” production

- Không chạy `docker run --privileged`/mount host root để so quyền.
- Không cấp `CAP_SYS_ADMIN`/`SYS_PTRACE` để “kiểm tra” một service.
- Không `kubectl debug --profile=sysadmin` vào node production cho lab.
- Không tự mount `docker.sock` hoặc kubelet credentials vào Pod.
- Không dump `/proc/*/environ`, Secret.data, full `docker inspect`.
- Không chạy kernel exploit PoC, brute force kube-apiserver hoặc port scan tenant khác.
- Không `chmod -R 777` cho PVC để chữa permission failures.
- Không xóa Pod, drain node hoặc disable PSA để tạo negative test.

Đường an toàn hơn là fixture static + sandbox dry-run + read-only scoped metadata + approved runtime telemetry.

## 27. Runbook kiểm chứng bảo mật trước và sau triển khai

### 27.1. Trước build/release

- Xác định workload class, data/tenant sensitivity và các privileged interfaces cần thiết.
- Đọc Dockerfile/source image config của đúng final artifact, lock image digest/provenance.
- Render K8s manifests cho đúng environment; strict schema + duplicate key checks.
- Kiểm tra USER/privileges/mount/ns ở mọi Pod templates và all container types.
- Kiểm tra SA/RBAC/cloud IAM từ authorized policy export.
- Ghi policy version, result IDs và exceptions expiry.

### 27.2. Trong CI

```text
Render:
  source commit + chart/Kustomize version -> effective Pod templates.
Static gate:
  USER-*, PRIV-*, MOUNT-*, NS-*, API-* with source evidence.
Tests:
  good/bad fixtures, init/ephemeral coverage,
  missing-field, userns/runtime/version compatibility.
Decision:
  FAIL mandatory => BLOCK.
  Only UNKNOWN on required controls => NEEDS_REVIEW/HOLD.
  PASS_CONFIG => continue, not equal PASS_RUNTIME.
```

### 27.3. Trong admission

PSA/validating policy/webhook kiểm tra resources tại API boundary. Cần audit API paths có thể tạo/đổi Pod templates hoặc ephemerals, controller sidecars, namespace label changes và exceptions; monitor failurePolicy/timeout/canary. Chạy dry-run trên sandbox trước khi enforce deny production.

### 27.4. Sau scheduling

Platform thu evidence từ API persisted Pod và runtime/node telemetry đáng tin:

- Pod UID/node/container IDs/image ID/digest/RuntimeClass handler.
- Process UID/GID/caps/no-new-privs/seccomp/LSM.
- Actual mount points/types/RO-RW và hostPath absence.
- Linux namespace IDs/userns mapping phù hợp.
- ServiceAccount token mounts and RBAC/cloud grants.
- Sensor health, event loss và time completeness.

Không cần dùng `kubectl exec` trên production nếu không có authorization.

### 27.5. Khi drift hoặc FAIL

1. Xác nhận field/source/version, tránh false alarm.
2. Khoanh Pod UID/owner/namespace/node và sensitive assets.
3. Đánh giá risk, không mặc định attacker đã exploit.
4. Nếu active exposure cao (hostPath/privileged/RBAC secret access), security owner quyết định containment theo runbook.
5. Giữ evidence và audit changes, tránh xóa Pod trước preservation khi cần.
6. Sửa source/policy/SA/volume/handler, rebuild/redeploy safe artifact.
7. Chạy static + admission + runtime negative tests trong sandbox.
8. Phân loại root cause: CI gap, admission bypass, runtime drift, IAM grant, missing visibility.

### 27.6. Khi phải dùng exception

Exception phải gồm workload UID/owner/image digest, exact path/capability/namespace field, reason, approval, compensating controls, expiration và review trigger. Một CNI agent có hostNetwork không có nghĩa developer app được miễn `NS-001`; có namespace/class boundaries rõ.

### 27.7. Đánh giá tác động tới vận hành

Chặn một Job ghi `/tmp` hoặc user ID cố định có thể phá app vì filesystem ownership. Chặn CSI privileged agent có thể gây mất mount/availability. Hãy chạy canary, measure Pod readiness/events, CSI/CNI health, resource overhead và rollback; nhưng đừng mở rộng quyền tùy tiện vì lỗi permission.

### 27.8. Chuỗi kiểm chứng và report cuối

```yaml
# EXAMPLE RUN RECORD — synthetic, do not treat as signed attestation.
review_id: SECURITY-VALIDATION-003-LAB
workload: orders-api
image_digest: sha256:APPROVED_DIGEST_PLACEHOLDER
policy_version: secval-v1
source_render_check: PASS_CONFIG
admission_check: NOT_TESTED
runtime_user_check: NOT_TESTED
runtime_capabilities_check: NOT_TESTED
actual_mounts_check: NOT_TESTED
namespace_isolation_check: NOT_TESTED
service_account_rbac: NEEDS_REVIEW
cloud_iam: NEEDS_REVIEW
negative_tests: PASS_OFFLINE_FIXTURES
decision: NEEDS_REVIEW
owner: platform-security
```

`PASS_OFFLINE_FIXTURES` chỉ xác nhận unit-test logic; không khẳng định Kubernetes cluster hay runtime kernel đã bảo vệ đúng.

### 27.9. Điều kiện nghiệm thu theo từng lớp

| Lớp | Cần evidence |
|---|---|
| Source | Manifest/render/image digest and policy version |
| Admission | Allow/deny/negative tests với scope/verifier/version |
| Identity | Runtime UID/GID/capabilities và SA/RBAC/cloud IAM graphs |
| Mount | Pod expected volumes và backend/actual mount proof |
| Namespace | Host flags + actual namespace/runtime handler evidence |
| Operation | Drift monitoring, rule health, data privacy, exceptions |
| Incident | Responsible owner, changed risk, recovery and audit references |

Không đóng FAIL chỉ vì developer nói “đã fix ở branch” nếu deployment hiện tại chưa rollout/apply.

## 28. Mười bốn tình huống kiểm chứng dễ sai

### Tình huống A — Dockerfile USER khác Pod securityContext

Image cuối có `USER 10001`, nhưng Helm overlay của environment đặt `runAsUser: 0`. CI chỉ grep Dockerfile rồi báo PASS.

**Phân tích:** Pod-level/container-level runtime settings có thể override image default. `runAsUser: 0` vi phạm strict non-root policy và có thể khác behavior trên userns.

**Kết quả đúng:** `FAIL USER-001` trên rendered manifest, ghi source commit/overlay và review persisted Pod. Không dùng một file Dockerfile để xác minh mọi environment.

### Tình huống B — Image USER là chuỗi

Image config ghi `USER appuser`, Pod không khai báo `runAsUser`. Tên user có thể resolve khác giữa images; Kubernetes runAsNonRoot checks có semantics và giới hạn riêng.

**Kết quả đúng:** `NEEDS_REVIEW` khi static linter không chứng minh nonzero numeric UID; kiểm tra final OCI config/user database hợp lệ hoặc dùng explicit numeric identity.

### Tình huống C — Init container privileged, app compliant

App container có drop ALL, rootfs read-only, non-root. Init container có `privileged: true` và một mount RW đến host path vì script cũ.

**Phân tích:** Init container cũng có thể tác động host/volumes trước khi app chạy; chỉ quét `containers[0]` bỏ lọt.

**Kết quả đúng:** `FAIL PRIV-001/MOUNT-002`, owner review; không tự hợp thức hóa vì init đã terminated.

### Tình huống D — Capabilities thêm lại sau drop ALL

Container khai báo `capabilities.drop: ["ALL"]` và `capabilities.add: ["SYS_ADMIN"]`. Scanner chỉ kiểm `drop contains ALL` và báo compliant.

**Phân tích:** Add lại một capability cao có thể thay đổi privilege theo runtime/namespace.

**Kết quả đúng:** `FAIL PRIV-003` theo strict profile; kiểm tra CapEff và workload requirements, không chạy privileged test exploit.

### Tình huống E — `allowPrivilegeEscalation:false` nhưng privileged true

Pod spec có cả hai. Reviewer cho rằng no-new-privs luôn vô hiệu hóa mọi host action.

**Phân tích:** Kubernetes nêu `allowPrivilegeEscalation` luôn true khi privileged hoặc có `CAP_SYS_ADMIN`. Hơn nữa no-new-privs không thu hồi các privileges process đã có.

**Kết quả đúng:** Chặn `privileged:true`, review CapEff/runtime evidence và loại trừ thành phần system exception nếu được phê duyệt.

### Tình huống F — Root filesystem RO nhưng script vẫn ghi vào code path

Ứng dụng có `readOnlyRootFilesystem:true`, đồng thời writable PVC được mount ở `/app`. Scanner chỉ check rootfs flag.

**Phân tích:** Writable volume che path trong image; code/config dưới mount có thể bị thay theo backend permissions.

**Kết quả đúng:** `FAIL MOUNT-003` nếu `/app` không được allowlist; kiểm tra actual mount và dữ liệu downstream. Không suy từ flag rootfs rằng binary immutable.

### Tình huống G — Secret volume RO nhưng token vẫn đọc được

Pod có `volumeMounts[].readOnly:true` trỏ Secret. Security report ghi “Secret protected”.

**Phân tích:** Read-only ngăn writes qua mount, nhưng process có quyền đọc vẫn có thể nhận secret. Nếu không cần secret, mount gây exposure.

**Kết quả đúng:** Kiểm tra necessity/namespace/SA/RBAC/audience/file mode; không dump Secret.data. Verdict có thể FAIL nếu unused mount, dù RO mount PASS.

### Tình huống H — HostPath read-only vẫn chứa dữ liệu nhạy cảm

Một Pod non-root mount `/var/log` hostPath readOnly để debug. Team tuyên bố hostPath an toàn vì không ghi được.

**Phân tích:** Pod vẫn có thể đọc host logs/data theo file permissions; mount tạo host data exposure, thậm chí khi flags RO đúng.

**Kết quả đúng:** `FAIL MOUNT-002` cho standard app; platform review nhu cầu và thay bằng scoped log collection.

### Tình huống I — Khác Kubernetes Namespace nhưng cùng node/kernel

Hai Pods thuộc namespaces `orders` và `reports` cùng node. Reviewer ghi “isolated Linux namespaces vì khác Kubernetes Namespace”.

**Phân tích:** Kubernetes Namespace là API scope; shared-kernel Linux containers có ranh giới PID/net/mount/user riêng theo runtime, không phải do namespace label.

**Kết quả đúng:** Review host flags/actual namespace IDs, network policy và mounts; đừng dùng namespace name làm proof compute isolation.

### Tình huống J — hostNetwork false nhưng egress rộng

Pod khai báo `hostNetwork:false`, không có NetworkPolicy egress và app có access tới external API. Rule `NS-001` PASS; dashboard ghi “network isolated”.

**Phân tích:** Không chia sẻ host network namespace không ngăn application socket connect hoặc CNI egress nếu policy cho phép.

**Kết quả đúng:** `PASS_CONFIG NS-001` nhưng `NEEDS_REVIEW/FAIL` network least-privilege rule theo threat model, dùng CNI flow/policy evidence.

### Tình huống K — UID 0 bên trong user namespace

Node có userns mapping, process báo container UID 0 nhưng host UID mapped 100000. Linter gắn “host-root compromise”.

**Phân tích:** Container UID 0 trong userns không đồng nghĩa host UID 0; tuy nhiên strict profile có thể vẫn yêu cầu non-root inside container.

**Kết quả đúng:** Tách policy non-root-in-container với host-root-exposure assessment, xác minh userns/CRI/volume support và CapEff.

### Tình huống L — ServiceAccount token automount false nhưng manual projection

Pod có `automountServiceAccountToken:false`, song volumes có `projected.serviceAccountToken` mounted cho app; team kết luận không có API identity.

**Phân tích:** Flag tắt auto-mount không chặn manual token projection. Dù không manual projection, cloud workload identity có thể tồn tại.

**Kết quả đúng:** `FAIL API-002` nếu token không cần theo policy; kiểm tra volumes, mounts, RBAC và cloud role độc lập.

### Tình huống M — RuntimeClass tên “kata” nhưng handler khác

Pod chọn `runtimeClassName:kata`. Người vận hành không thấy guest kernel evidence/CRI handler mapping và khẳng định đã VM-isolated.

**Phân tích:** Tên class chỉ là reference; node handler/guest metadata và actual placement quyết định boundary. Host eBPF sensor có thể chỉ thấy VMM.

**Kết quả đúng:** `PASS_CONFIG` cho requested field nếu policy cho phép, `NEEDS_REVIEW/PASS_RUNTIME` phụ thuộc trusted runtime evidence; không silently fallback.

### Tình huống N — Sau kernel upgrade mất telemetry

Canary node upgrade, sensor Pod vẫn Running nhưng eBPF hook attach fail. Dashboard hiển thị zero violations và CI vẫn PASS_CONFIG.

**Phân tích:** Sensor no events ≠ secure workload; cần monitor attach status/coverage/drops và lại kiểm tra runtime effective process/mount/ns.

**Kết quả đúng:** `NEEDS_REVIEW runtime`, giữ static PASS ở đúng phạm vi, báo mất visibility; phục hồi sensor và chạy synthetic positive/negative fixtures trong sandbox trước quyết định release.

### 28.1. Bảng phân biệt kết luận từ năm tín hiệu phổ biến

| Tín hiệu | Điều chứng minh | Không chứng minh |
|---|---|---|
| `runAsUser:10001` trong YAML | UID mong muốn | Mọi runtime processes/volumes safe |
| `privileged:false` | Một flag cấu hình | Không có host access hay cloud IAM |
| `readOnlyRootFilesystem:true` | Rootfs intent read-only | PVC/emptyDir/bind mounts không ghi |
| `hostNetwork:false` | Không yêu cầu host netns | Egress blocked hoặc network peer không reachable |
| `automountServiceAccountToken:false` | Disable default SA token auto-mount | Không có manual projection/other credentials |

### 28.2. Bài học chung từ 14 tình huống

Mỗi control cần **đúng data source + phase + scope + effective behavior**. Một field hợp lệ chỉ giải đáp một phần của threat model; thiếu data được giữ `NEEDS_REVIEW`, còn exception phải được review/giới hạn chứ không dùng để “cộng điểm PASS”.

## 29. Mười lăm bài tập tự đánh giá

### Bài tập 1 — Kế thừa UID/GID

Pod securityContext có `runAsUser:10001` và `runAsNonRoot:true`; app A không override, app B đặt `runAsUser:0`. Hãy tính effective UID từ rendered spec cho từng container, viết USER-001 verdict và nêu vì sao runtime evidence vẫn cần.

### Bài tập 2 — Dockerfile vs OCI final image

Dockerfile có `USER app`, base image thay ở release sau và Pod không khai báo `runAsUser`. Thiết kế 4 bước lấy trusted image digest/config, UID resolution, Pod overrides và runtime identity; viết verdict khi source chưa đủ.

### Bài tập 3 — Linux real/effective UID và user namespace

Một process có UID 0 trong Pod user namespace với host ID map sang 100000. Phân biệt root-in-container, host-root, Linux capabilities và `runAsNonRoot` policy; nêu cách xem mapping **chỉ bằng evidence do owner cấp**.

### Bài tập 4 — Capabilities và escalation

Container có `drop:["ALL"]` nhưng `add:["NET_ADMIN"]`, `allowPrivilegeEscalation:false`, `privileged:false`. Kiểm tra logic FAIL/PASS theo strict app policy; giải thích vì sao no-new-privs không thu hồi mọi quyền đã có.

### Bài tập 5 — Seccomp/AppArmor/SELinux

Một Pod dùng `seccompProfile:RuntimeDefault` nhưng chạy trên hai CRI versions. Nêu source config, runtime proof và false inference nếu thấy `EPERM`; xem AppArmor/SELinux khi policy target hỗ trợ.

### Bài tập 6 — Writable mounts

App có RO rootfs nhưng volumeMount RW tại `/app/bin` và emptyDir RW tại `/tmp`. Đánh giá mount nào được chấp nhận cho immutable-web workload và vì sao `readOnlyRootFilesystem` không đủ. Nêu ACL/backend/actual mount evidence.

### Bài tập 7 — HostPath và Docker socket

Một system agent mount `/var/run/docker.sock` read-only. Tại sao socket vẫn có thể là privileged interface theo effective access? Nêu điều kiện để review hoặc loại bỏ, nhưng không chạy thử Docker API/socket thật.

### Bài tập 8 — Kubernetes Namespace vs Linux namespaces

Hai Pods ở namespaces khác nhau cùng node; Pod B bật `hostPID:true` và Pod A bật `shareProcessNamespace:true`. Phân biệt phạm vi từng flag, host visibility, kernel co-residence và NetworkPolicy.

### Bài tập 9 — ServiceAccount, RBAC và token

Pod set `automountServiceAccountToken:false` nhưng khai báo projected SA token, ServiceAccount có `list secrets` namespace hiện tại. Thiết kế API-001/API-002 findings và cách lấy authorization evidence mà không đọc Secret.data hay impersonate.

### Bài tập 10 — Windows vs Linux policy

Một workload có `spec.os.name:windows`. Vì sao không áp seccomp/AppArmor/capabilities Linux như hard FAIL? Hãy nêu verdict `NOT_APPLICABLE`, OS-specific policy cần thay và bằng chứng platform version.

### Bài tập 11 — Linter lab B

Đọc `report(GOOD)` trong Python fixture. Chứng minh expected 12 checks, rồi giải thích tại sao root override, privileged init, hostPath, mount sai, hostPID, capadd và manual token phải FAIL; thiếu UID phải NEEDS_REVIEW. Vì sao script không chứng minh PASS_RUNTIME?

### Bài tập 12 — Helm render và policy bypass

Helm values có `runAsNonRoot:true` nhưng rendered manifest bỏ field; mutating webhook inject sidecar `hostNetwork` không phải field container-level. Hãy phân loại syntax/source/admission/drift issues; viết hai negative tests tránh nhầm scope field.

### Bài tập 13 — SLO và evidence integrity

Runtime sensor báo zero events sau kernel upgrade, Pod sensor Running, webhook rules vẫn PASS. Viết kế hoạch kiểm tra kernel/BTF hooks, event loss, guest VM, Pod UID mapping, clock skew và independent sources. Status nên là gì?

### Bài tập 14 — Exception cho CSI node agent

CSI agent cần một host mount và privileged permissions để hoạt động. Thiết kế ngoại lệ theo node pool, image digest, exact path, capabilities, reason, owner, approver, expiry, audit và revocation; tránh miễn toàn bộ `kube-system` vĩnh viễn.

### Bài tập 15 — Thiết kế kiểm tra tự động end-to-end

Một SaaS có 120 nodes, 25 namespaces, regular web apps, CSI/CNI agents, CI untrusted jobs, workloads Kata và PVC RWX. Hãy tạo:

1. Threat model và các workload classes.
2. Control catalog USER/PRIV/MOUNT/NS/API với mandatory/exception scopes.
3. Helm/Kustomize render + Kubernetes schema checks.
4. All app/init/ephemeral container traversal.
5. Image `USER`/final digest/OCI config validation.
6. Linux UID/GID/capabilities/no-new-privs/seccomp effective evidence plan.
7. HostPID/hostIPC/hostNetwork/shareProcessNamespace/hostUsers userns support matrix.
8. Volume types/hostPath/RO-RW/PVC/CSI backend ACL review.
9. ServiceAccount/RBAC/cloud IAM authorization graph.
10. PSA/admission policy mapping và sandbox deny/allow tests.
11. RuntimeClass guest-vs-host observability and no-fallback verification.
12. Privacy/RBAC/retention/evidence provenance controls cho validator.
13. False-positive exceptions cho system agents và CI.
14. Drift/detection/incident/rollback runbook.
15. Release gates và criteria `PASS_CONFIG/PASS_ADMISSION/PASS_RUNTIME/PASS_OPERATIONAL`.

**Tiêu chí đạt:** Bài làm tách rõ evidence sources/tầng, không tự suy từ one YAML field thành “đã bảo mật”, không thực thi privileged tools hoặc đụng production workloads. Những nơi chưa quan sát phải là `NEEDS_REVIEW`/`NOT_TESTED` với next owner.

## 30. Checklist nghiệm thu kiểm tra tự động

Mỗi ô được đánh dấu dựa trên **nguồn, thời điểm, workload class và policy version**. Nếu evidence thiếu, ghi `NEEDS_REVIEW` thay cho checkbox “PASS”. Không dùng một exception hết hạn để bỏ qua mandatory controls.

### 30.1. Threat model và inventory

- [ ] Xác định application, system-agent, CI, VM-sandbox và Windows workload classes.
- [ ] Biết namespace, Pod UID/owner, cluster/node pool, OS/kernel/runtime version.
- [ ] Image digest/signer/provenance và data classification có chủ sở hữu.
- [ ] Threat model liệt kê kernel/host/API/storage/network/registry attack paths.
- [ ] Pod templates của Deployment/StatefulSet/DaemonSet/Job/CronJob được nhận diện.
- [ ] Quét mọi app, init/sidecar, ephemeral container trong scope.
- [ ] Có exception registry với approver, reason, expiry, compensating controls.

### 30.2. Linux user/group

- [ ] Final image `User` field được kiểm với đúng digest, không chỉ Dockerfile.
- [ ] `runAsNonRoot` và `runAsUser` effective inheritance theo Kubernetes field semantics.
- [ ] UID 0 bị cấm theo app policy, trường thiếu được xử lý minh bạch.
- [ ] `runAsGroup`/`fsGroup`/`supplementalGroups` có policy theo storage needs.
- [ ] Image group memberships và `supplementalGroupsPolicy` support được xem khi cần.
- [ ] User namespaces/rootless/UID mapping khác host UID được hiểu đúng.
- [ ] Có trusted runtime evidence cho process identity hoặc `NOT_TESTED`.
- [ ] Không suy một PID sample chứng minh mọi process trong Pod.

### 30.3. Linux privilege, capabilities, LSM

- [ ] App containers `privileged:false` hoặc có specific approved exception.
- [ ] `allowPrivilegeEscalation:false`/NoNewPrivs theo runtime Linux support.
- [ ] `capabilities.drop` có ALL theo strict profile và add không trái phép.
- [ ] Effective CapEff/CapBnd/mount/userns context được review khi cần.
- [ ] Seccomp RuntimeDefault/approved Localhost được khai báo/kiểm tra.
- [ ] Node runtime profile/version không bị giả định giống nhau.
- [ ] AppArmor/SELinux available/enforced hoặc ghi NOT_APPLICABLE/NEEDS_REVIEW.
- [ ] Không tự xác nhận nguyên nhân EPERM mà thiếu audit/policy verdict.
- [ ] Windows Pods dùng OS-specific controls.

### 30.4. Mount và filesystem

- [ ] `readOnlyRootFilesystem` theo ứng dụng đã tương thích.
- [ ] `hostPath`/Docker socket/host devices cấm với standard apps.
- [ ] System-agent hostPath exceptions giới hạn exact paths/RO-RW/image/node pool.
- [ ] `volumeMounts` references có volume hợp lệ, path collisions được review.
- [ ] Writable directories chỉ theo allowlist và owner.
- [ ] PVC/CSI/backend ACL, UID/GID/`fsGroup` và tenant access được kiểm.
- [ ] `emptyDir`/tmpfs sizing và shared-container reads/writes được xét.
- [ ] Secret/ConfigMap/projected token mounts chỉ khi cần.
- [ ] `automountServiceAccountToken:false` không bị hiểu nhầm là không có manual token.
- [ ] Không thu nội dung Secret/data files vào scanner output.
- [ ] Runtime mounts/RO-RW state có evidence hoặc đánh dấu NOT_TESTED.

### 30.5. Namespaces và compute

- [ ] `hostPID`, `hostIPC`, `hostNetwork` có expected false cho ordinary apps.
- [ ] `shareProcessNamespace` có policy riêng, không nhầm hostPID.
- [ ] Kubernetes Namespace không bị coi là Linux kernel boundary.
- [ ] User namespace `hostUsers`/node/CRI/CSI feature support được xác minh.
- [ ] PID/net/IPC/mount/user namespace evidence đúng node/boot/container/guest context.
- [ ] RuntimeClass handler và actual sandbox/VM evidence được xác minh khi bắt buộc.
- [ ] No-silent-fallback rule cho sandbox-required workloads.
- [ ] Cross-Pod network/PVC/API access không tự được coi bị chặn nhờ namespace flags.

### 30.6. Kubernetes/cloud identity

- [ ] ServiceAccount name và token auto/manual projections được review.
- [ ] RBAC Role/ClusterRole/Bindings/verbs/resources/subresources theo scope.
- [ ] Không cấp wildcard/secret access cho ordinary app không có business need.
- [ ] `kubectl auth can-i` evidence được gắn đúng caller/time/namespace.
- [ ] Cloud IAM federation/instance roles có riêng trust policy/grants review.
- [ ] API/cloud audit usage không bị suy từ một permission grant.
- [ ] RoleBinding changes, admission exemptions, PSA labels có change audit.
- [ ] Token/Secret.data không bị đọc/log trong lab.

### 30.7. Static/admission/runtime pipeline

- [ ] Scan **rendered** manifests + strict schema, version và duplicate-key policy.
- [ ] Pod templates/ephemerals không bypass policy paths.
- [ ] Có unit fixtures positive, negative, missing-field, wrong-level.
- [ ] Admission dry-run hoặc auditable allow/deny được xác minh ở sandbox.
- [ ] PSA Restricted/Baseline được đối chiếu version, không nhầm custom rules.
- [ ] Admission failurePolicy/timeout/namespace exemptions được theo dõi.
- [ ] Runtime effective user/caps/mount/ns chứng cứ gắn Pod UID/container ID/node.
- [ ] Runtime sensor coverage/drop/guest blind spots được công bố.
- [ ] Drift scanner phát hiện manual patches và sidecar injections.
- [ ] False positive và compatibility issues được triage có owner.

### 30.8. Evidence, privacy, operation

- [ ] Mỗi finding có policy ID/version, resource UID, source, phase, timestamp, reason.
- [ ] Missing evidence không thành false/zero hoặc full PASS.
- [ ] RBAC cho đọc scanner reports và exceptions theo workload/tenant.
- [ ] No full env, Secret.data, runtime socket contents, raw tokens trong logs.
- [ ] Transport/storage encryption, retention và viewer audit phù hợp.
- [ ] Sensor/CI/admission health, policy loads, parse errors và queue lag được giám sát.
- [ ] Canary upgrade/rollback cho kernel, CRI, PSA, policy engine.
- [ ] Exception expiry và policy drift alerts có remediation deadlines.
- [ ] Incident response làm rõ exposure vs confirmed exploit.

### 30.9. Bảng quyết định

| Verdict | Điều kiện |
|---|---|
| **BLOCK** | Mandatory policy FAIL như privileged app, unexpected hostPath, host PID, dangerous cap, excessive RBAC |
| **NEEDS_REVIEW** | Chưa phân giải image user, runtime handler, PVC ACL, cloud IAM hoặc source missing |
| **CONDITIONAL_APPROVAL** | Exception có owner/expiry, compensating controls và evidence còn thiếu được chấp nhận có hạn |
| **PASS_CONFIG** | Manifest đã render, schema và static policy đạt theo phạm vi |
| **PASS_ADMISSION** | Positive/negative admission tests được xác minh trên target platform |
| **PASS_RUNTIME** | Effective process, mounts, namespaces/identity có evidence đủ chất lượng |
| **PASS_OPERATIONAL** | Drift, telemetry coverage, privacy, retention và IR/rollback đạt |

Không gộp PASS_CONFIG và PASS_RUNTIME thành cùng một nhãn để tạo dashboard xanh. **Một unknown critical control có thể giữ release ở NEEDS_REVIEW dù các controls khác đã PASS.**

## 31. Câu hỏi thường gặp

**1. Kiểm tra YAML có đủ xác nhận container đang chạy an toàn không?**

Không. YAML là cấu hình yêu cầu; cần persisted API, actual runtime state, identity/mount/namespace evidence và negative tests.

**2. Dockerfile `USER 10001` có chứng minh app không chạy root không?**

Không toàn diện. Cần final image config, Pod/runtime overrides, process credentials và user namespace context.

**3. `runAsNonRoot:true` khác `runAsUser:10001` như thế nào?**

Một field yêu cầu không chạy root theo kubelet semantics, field kia yêu cầu UID cụ thể. Kiểm tra inheritance và image user.

**4. Field `runAsUser` trống có nghĩa UID 0 không?**

Không nhất thiết. Có thể kế thừa Pod-level hoặc image user; static linter nên ghi NEEDS_REVIEW nếu chưa xác định.

**5. `runAsGroup` có loại mọi supplementary group không?**

Không. Supplementary groups/`fsGroup` và image group memberships có thể ảnh hưởng file access.

**6. UID 0 trong user namespace có phải host root không?**

Không mặc định. UID/GID mapping và user namespace permissions phải được kiểm chứng; vẫn chia sẻ host kernel.

**7. Rootless Docker có đồng nghĩa image `USER` non-root không?**

Không. Rootless Engine là daemon/runtime design; `USER` chỉ chọn app process identity.

**8. Kubernetes `hostUsers:false` luôn dùng được?**

Không. Cần Kubernetes API/node/kernel/CRI/CSI support theo target release, đặc biệt userns/idmapped volume behavior.

**9. `privileged:false` có đủ chặn mọi host access không?**

Không. HostPath/runtime socket, capabilities, host namespaces, SA/cloud IAM vẫn cần kiểm tra.

**10. Drop ALL capabilities có nghĩa app không có quyền filesystem không?**

Không. Normal UID/GID/ACL permissions vẫn hoạt động; mounted volumes và API credentials còn độc lập.

**11. `capabilities.drop:["ALL"]` nhưng `add:["SYS_ADMIN"]` có tốt không?**

Không theo strict app profile. Capability đã add lại cần đánh giá, thường phải FAIL cho ordinary workload.

**12. `allowPrivilegeEscalation:false` có xóa privileges hiện có không?**

Không. Nó liên quan no-new-privs/exec paths theo runtime, không tự thu hồi mọi current capability/credential.

**13. Seccomp `RuntimeDefault` có giống trên mọi nodes không?**

Không đảm bảo. Profile do runtime/version cung cấp; cần target compatibility/actual enforcement evidence.

**14. Seccomp `Unconfined` có phù hợp standard application không?**

Thường không đáp ứng strict baseline; exceptions cần owner/risk review, không tự chuyển từ RuntimeDefault.

**15. `EPERM` có chứng minh chính seccomp đã chặn syscall không?**

Không. Capabilities, DAC/ACL, LSM, userns hoặc other kernel restrictions cũng có thể gây deny.

**16. AppArmor/SELinux có cần chạy trên Windows Pod không?**

Không theo Linux semantics. Windows workloads cần OS-specific validation, không áp Linux policy giả.

**17. `readOnlyRootFilesystem:true` có ngăn ghi vào `/tmp` không?**

Không khi `/tmp` là writable `emptyDir` hoặc mount khác; phải kiểm mount list thật.

**18. `volumeMounts.readOnly:true` có ngăn Pod khác sửa volume không?**

Không. Đây là quyền ghi qua mount của một container, backend/other writers vẫn có thể tồn tại.

**19. PVC `ReadWriteMany` có là phân quyền tenant không?**

Không. Access mode/mount capability khác ACL/UID/GID/storage credentials và data authorization.

**20. Một hostPath read-only có luôn an toàn không?**

Không. Quyền đọc host data/Unix sockets có thể rất nhạy cảm; standard app nên không mount hostPath tùy tiện.

**21. Socket Docker rootful có thể gây rủi ro dù process non-root?**

Có. Nếu process kết nối được runtime socket, quyền daemon/API có thể rộng hơn Linux UID app.

**22. Kubernetes Namespace có tạo kernel riêng không?**

Không. Nó là API resource scope; Linux PID/net/mount/user namespaces và VM sandbox khác hoàn toàn.

**23. `hostPID:true` tự cấp `CAP_SYS_PTRACE` không?**

Không. Nó thay PID namespace sharing; Linux permissions/capabilities/LSM vẫn quyết định tác động.

**24. `shareProcessNamespace:true` có đồng nghĩa `hostPID:true` không?**

Không. Nó chia sẻ process namespace giữa containers cùng Pod, không tự dùng host PID namespace.

**25. `hostNetwork:false` có bảo đảm egress bị chặn không?**

Không. NetworkPolicy/CNI enforcement/egress proxy và app network access cần kiểm chứng riêng.

**26. `automountServiceAccountToken:false` có ngăn manual token projection không?**

Không. Kiểm tra `projected.serviceAccountToken` và mounts, cùng các cloud/application credentials khác.

**27. ServiceAccount nào được dùng do Linux UID quyết định?**

Không. Kubernetes SA identity/token là trục độc lập với process numeric UID.

**28. `kubectl auth can-i` kiểm tra quyền ai?**

Mặc định caller/kubeconfig hiện tại, theo namespace/resource hiện tại; không tự audit quyền của Pod SA khác.

**29. Có nên dùng `--as` impersonate để kiểm tra namespace bị cấm?**

Không khi chưa được platform owner cấp quyền rõ. Dùng authorized reviews/sanitized RBAC exports.

**30. Kyverno/Gatekeeper/PSA có thay runtime monitoring không?**

Không. Admission kiểm API objects; process/cap/mount/ns runtime proof và drift detection bổ sung.

**31. Một Pod PSA Restricted có chứng minh không có cloud IAM quá quyền không?**

Không. PSA không thay provider IAM trust/grants hoặc data-plane auditing.

**32. Có cần quét init/ephemeral containers không?**

Có. Privileged init hoặc debug container có thể mở ranh giới dù app container đáp ứng policy.

**33. RuntimeClass tên “kata” có đủ chứng minh Pod VM-isolated không?**

Không. Cần actual CRI handler/guest/runtime evidence và node placement/no-fallback validation.

**34. Host eBPF sensor có luôn thấy Kata guest process không?**

Không mặc định. Guest kernel có bề mặt quan sát riêng; cần guest/runtime-specific source.

**35. Không có alert có nghĩa mọi check PASS không?**

Không. Sensor có thể không attach, events có thể drop/filtered, parser/validator không cover resource.

**36. CI PASS nhưng persisted Pod FAIL có thể do đâu?**

Render mismatch, admission mutation, sidecar injection, manual patch hoặc policy scope khác; phải so artifacts và audit.

**37. Có nên bật deny policy ngay trên production để thử không?**

Không. Dùng fixtures, sandbox server dry-run, warn/audit, canary và rollback có phê duyệt.

**38. Có nên xuất full `docker inspect`/Pod YAML làm chứng cứ?**

Không mặc định. Env/annotations có thể lộ secrets; lấy allowlisted fields và dùng restricted evidence store.

**39. Khi nào ghi `NEEDS_REVIEW` thay vì FAIL?**

Khi policy yêu cầu mà source/effective value/OS support chưa xác minh; FAIL dành cho vi phạm có bằng chứng theo rule.

**40. Khi nào hệ thống kiểm chứng được nghiệm thu?**

Khi static schema/policy, admission allow/deny, runtime UID/caps/mount/ns, IAM/storage quyền, negative tests, drift/privacy/ops đều có evidence phù hợp và gaps/owners được ghi rõ.

## 32. Tài liệu tham khảo, thuật ngữ và tổng kết

Tài liệu dưới đây dùng để đối chiếu ý nghĩa API, Linux security primitives và công cụ kiểm chứng. **Hãy kiểm tra tài liệu/release notes đúng Kubernetes, Linux kernel, CRI, Docker, CNI/CSI và cloud version của môi trường** trước khi áp rule vào production. Ví dụ `v1.XX`, registry `.invalid` và digest `PLACEHOLDER` trong bài là **fixtures**, không phải cấu hình sẵn sàng triển khai.

### 32.1. Kubernetes securityContext, Pod Security và user namespaces

- [Kubernetes — Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): `runAsUser`, `runAsGroup`, `runAsNonRoot`, capabilities, privilege escalation, rootfs, seccomp và volume ownership.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted/Privileged profiles, field rules và versioned semantics.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): namespace labels, enforce/warn/audit, policy versions và exemptions.
- [Kubernetes — Linux User Namespaces](https://kubernetes.io/docs/concepts/workloads/pods/user-namespaces/): `hostUsers`, node/runtime/storage support và UID mappings.
- [Kubernetes — Security for Linux Nodes](https://kubernetes.io/docs/concepts/security/linux-kernel-security-constraints/): Linux kernel isolation, LSM và related constraints.
- [Kubernetes — Runtime Class](https://kubernetes.io/docs/concepts/containers/runtime-class/): runtime handler, scheduling và resource overhead.
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): Pod UID/conditions/restarts và lifecycle evidence.
- [Kubernetes — Sidecar Containers](https://kubernetes.io/docs/concepts/workloads/pods/sidecar-containers/): restartable sidecars và initContainers semantics theo release.
- [Kubernetes — Ephemeral Containers](https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/): debug containers và subresource boundaries.

### 32.2. Kubernetes API rights, storage và kiểm thử policy

- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): token projections, automount, API workload identities.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): Role/ClusterRole/Binding scope, verbs và subresources.
- [Kubernetes — Authorization](https://kubernetes.io/docs/reference/access-authn-authz/authorization/): authorization decisions và `SelfSubjectAccessReview`.
- [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/): admission workflow, defaulting/validation.
- [Kubernetes — Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/): CEL-based policies khi target platform hỗ trợ.
- [Kubernetes — API Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): evidence, policy stages, request privacy.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): token/Secret access, volumes, confidentiality.
- [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/): `emptyDir`, `hostPath`, projected, `subPath`, volumeMount semantics.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PVC modes, CSI backend và access scope.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): CNI enforcement, ingress/egress boundaries.
- [Kubernetes — API Conventions](https://github.com/kubernetes/community/blob/master/contributors/devel/sig-architecture/api-conventions.md): API field/defaulting design context.

### 32.3. Linux kernel và Docker

- [Linux man-pages — credentials(7)](https://man7.org/linux/man-pages/man7/credentials.7.html): real/effective/saved/fs UID/GID và supplementary groups.
- [Linux man-pages — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html): permitted/effective/inheritable/bounding/ambient sets.
- [Linux man-pages — namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html): PID/net/IPC/mount/user/UTS/cgroup/time namespaces.
- [Linux man-pages — user_namespaces(7)](https://man7.org/linux/man-pages/man7/user_namespaces.7.html): mapping và capability scope.
- [Linux man-pages — seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html): syscall filtering, return modes.
- [Linux man-pages — proc_pid_status(5)](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html): process Uid/Gid/CapEff/NoNewPrivs/Seccomp evidence.
- [Linux man-pages — proc_pid_mountinfo(5)](https://man7.org/linux/man-pages/man5/proc_pid_mountinfo.5.html): mount namespace/filesystem metadata.
- [Docker Engine — Security](https://docs.docker.com/engine/security/): runtime/daemon/security and userns concepts.
- [Docker — Rootless Mode](https://docs.docker.com/engine/security/rootless/): daemon không cần host root theo supported mode.
- [Docker — User Namespace Remapping](https://docs.docker.com/engine/security/userns-remap/): host/container UID mapping differences.
- [Docker — docker inspect](https://docs.docker.com/reference/cli/docker/inspect/): formatted resource metadata inspection.
- [AppArmor](https://apparmor.net/): AppArmor policy framework.
- [SELinux Project](https://selinuxproject.org/): mandatory access control and file/process labeling.

### 32.4. Policy-as-code, supply chain và container security

- [Kyverno — Documentation](https://kyverno.io/docs/): Kubernetes policy validation/mutation/generate/background capabilities tùy version.
- [OPA Gatekeeper](https://open-policy-agent.github.io/gatekeeper/website/docs/): Kubernetes admission constraints, audit and policy composition.
- [Open Policy Agent](https://www.openpolicyagent.org/docs/latest/): rule evaluation and policy-as-code concepts.
- [Conftest](https://www.conftest.dev/): static test framework for structured configs.
- [Trivy — Configuration Scanning](https://trivy.dev/latest/docs/scanner/misconfiguration/): misconfiguration scanner concepts and versioned policy checks.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): container image/runtime/host/orchestrator security considerations.
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html): Pod hardening, RBAC and policy review.
- [OWASP Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html): privileges, daemon socket, non-root and mounts.
- [CIS Kubernetes Benchmark](https://www.cisecurity.org/benchmark/kubernetes): node/control-plane security baseline review.
- [SLSA](https://slsa.dev/): software supply-chain integrity/provenance.
- [Sigstore](https://docs.sigstore.dev/): artifact signing and verification.
- [Falco](https://falco.org/docs/): runtime threat detection, distinct from admission/static validation.
- [Tetragon](https://tetragon.io/docs/): eBPF-based runtime process/kernel observability, with version/guest limitations.

### 32.5. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Image USER** | Identity mặc định khai báo trong OCI image config |
| **runAsUser/runAsGroup** | Kubernetes yêu cầu UID/GID chạy process |
| **runAsNonRoot** | Runtime/kubelet constraint không chạy root theo semantics |
| **Supplementary groups** | Nhóm bổ sung ảnh hưởng DAC/file access |
| **fsGroup** | Nhóm dùng để hỗ trợ volume ownership/access theo semantics |
| **Linux capability** | Quyền kernel phân nhỏ so với root truyền thống |
| **NoNewPrivs** | Linux flag hạn chế một số escalation transitions qua exec |
| **Privileged** | Container runtime privilege mode có attack surface host cao |
| **Seccomp** | Bộ lọc syscall cho process |
| **AppArmor/SELinux** | Linux Security Modules và mandatory access controls |
| **Rootfs read-only** | Cấm ghi lên writable layer rootfs, không cấm mọi mounted volumes |
| **HostPath** | Kubernetes volume gắn path host vào Pod |
| **Read-only mount** | Mount hạn chế writes của consumer, không xác thực backend isolation |
| **PVC/CSI** | PersistentVolumeClaim/storage driver và backend authorization |
| **Linux namespace** | Cơ chế kernel tách góc nhìn resources của processes |
| **Kubernetes Namespace** | Phạm vi API/RBAC/resource objects, không có guest kernel riêng |
| **hostPID/hostNetwork/hostIPC** | Pod chia sẻ namespace tương ứng của node host |
| **shareProcessNamespace** | Chia sẻ PID namespace giữa containers của Pod |
| **User namespace/hostUsers** | UID/GID mapping boundary, không tạo kernel riêng |
| **Rootless** | Daemon/runtime thực thi không dùng host root theo hỗ trợ |
| **RuntimeClass** | Kubernetes chọn CRI runtime handler cho Pod |
| **ServiceAccount/RBAC** | Kubernetes workload API identity và authorization |
| **Cloud IAM** | Provider identity/permissions độc lập Kubernetes RBAC |
| **Rendered manifest** | Resource output thực sau Helm/Kustomize/template expansion |
| **Admission** | API policy/defaulting/mutation/validation trước persistence |
| **Drift** | Sai lệch approved spec và actual persisted/runtime state |
| **Negative test** | Test forbidden input bị policy từ chối đúng |
| **Evidence provenance** | Nguồn/thời gian/version/identifiers của bản ghi kiểm chứng |
| **PASS_CONFIG** | Bằng chứng cấu hình tĩnh đáp ứng policy trong scope |
| **PASS_RUNTIME** | Trạng thái hiệu lực được quan sát với trusted source |
| **NEEDS_REVIEW** | Thiếu dữ liệu hoặc context/version chưa phân giải |
| **NOT_TESTED** | Giai đoạn/chức năng chưa được thực hiện kiểm chứng |

**Lưu ý nguồn:** Không có link nào ở trên xác thực một cluster cụ thể đã bật seccomp, user namespaces, LSM hay đã chặn hostPath. Để báo compliance thực phải có versions, actual configuration và telemetry từ môi trường được quản trị.

### 32.6. Mẫu report cuối cùng cho một workload

```yaml
# SYNTHETIC SECURITY VALIDATION RECORD; no production test was performed.
review_id: SECVAL-KNOWLEDGE-003
module: DEVSECOPS_CONTAINER_SECURITY
workload:
  kind: Deployment
  namespace: security-lab
  name: orders-api
  image_digest: "sha256:APPROVED_DIGEST_PLACEHOLDER"
platform:
  os: linux
  kubernetes_version: "VERIFY_TARGET_VERSION"
  runtime: "VERIFY_CRI_HANDLER"
checks:
  user:
    run_as_non_root: PASS_CONFIG
    numeric_uid: PASS_CONFIG
    effective_runtime_uid: NOT_TESTED
    supplementary_groups: NEEDS_REVIEW
  permissions:
    privileged: PASS_CONFIG
    drop_all_capabilities: PASS_CONFIG
    allow_privilege_escalation: PASS_CONFIG
    seccomp: PASS_CONFIG
    effective_capabilities: NOT_TESTED
  mounts:
    readonly_rootfs: PASS_CONFIG
    hostpath_absence: PASS_CONFIG
    writable_paths: PASS_CONFIG
    pvc_backend_acl: NEEDS_REVIEW
    effective_mounts: NOT_TESTED
  namespaces:
    host_pid_ipc_network: PASS_CONFIG
    actual_kernel_namespaces: NOT_TESTED
    user_namespace_support: NEEDS_REVIEW
  identity:
    service_account_token: PASS_CONFIG
    kubernetes_rbac: NEEDS_REVIEW
    cloud_iam: NEEDS_REVIEW
admission_negative_tests: NOT_TESTED
runtime_attestation: NOT_TESTED
privacy_review: NEEDS_REVIEW
decision: HOLD_PENDING_EVIDENCE
required_evidence:
  - effective-process-uid-gid-capabilities
  - runtime-mount-and-namespace-observation
  - serviceaccount-and-cloud-iam-least-privilege
  - storage-backend-authorization
  - admission-negative-tests-on-sandbox
owner: platform-security
status: NEEDS_REVIEW
```

Các giá trị trong record chỉ minh họa cách **lưu trữ một kết quả chưa hoàn tất**. Không tự sửa `NOT_TESTED` thành PASS để đạt release gate, và không xuất raw credentials hoặc toàn bộ mount metadata nhạy cảm vào ticket chung.

## Tổng kết

**Kiểm tra tự động người dùng, quyền, mount và namespace** là việc kiểm tra nhiều ranh giới khác nhau nhưng liên kết với nhau. Một process UID 10001 vẫn có thể được cấp Linux capabilities, API token, cloud IAM grants hoặc writable PVC; rootfs read-only không bảo vệ mọi volumes; Kubernetes Namespace không tạo host kernel riêng; `RuntimeDefault` chỉ có ý nghĩa đầy đủ khi runtime/kernel áp profile thực tế.

Một pipeline DevSecOps đáng tin nên thực hiện **xác định threat model/workload class → kiểm tra final image và manifest đã render → quét tất cả app/init/ephemeral containers → kiểm tra user/caps/seccomp/LSM/mounts/host namespace flags → rà SA/RBAC/cloud IAM → admission positive/negative tests → lấy runtime evidence về UID/GID/caps/mount/namespace → giám sát drift/coverage → lưu report có owner và exception expiry**.

**Thành công không phải nhiều ô xanh trên dashboard.** Thành công là mỗi verdict có *nguồn, scope, thời điểm, ý nghĩa và bằng chứng*, những trường thiếu được giữ `NEEDS_REVIEW`/`NOT_TESTED`, false positives/compatibility được xử lý an toàn, còn quyền vào host hoặc dữ liệu nhạy cảm được giảm theo nhu cầu thực. Khi các gates được kiểm chứng bằng môi trường phù hợp, tổ chức mới có cơ sở quyết định release hoặc phản ứng sự cố một cách chính xác và có thể audit.
