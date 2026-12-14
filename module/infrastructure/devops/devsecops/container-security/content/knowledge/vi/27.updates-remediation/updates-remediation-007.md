# Phát hiện cấu hình trôi lệch hoặc thay đổi trong container

> **Chương:** Cập nhật và khắc phục  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Bối cảnh:** Trong DevSecOps container, image đã quét CVE, có SBOM, được ký và phát hành qua CI/CD vẫn có thể bị triển khai sai cấu hình hoặc bị thay đổi sau khi chạy. Một Pod có thể nhận quyền rộng hơn bản khai báo ở Git, một người vận hành có thể sửa Deployment ngoài GitOps, một process có thể ghi thêm file vào lớp ghi của container, hoặc một volume chứa cấu hình được cập nhật mà PodSpec không đổi. Bài này tập trung vào **phát hiện thay đổi và cấu hình trôi lệch (configuration drift)**, đánh giá tác động, tìm nguồn bằng chứng và đưa hệ thống về trạng thái đã phê duyệt mà không che giấu sự cố.

## Mục tiêu học tập

Sau khi hoàn thành, người học có thể:

1. Giải thích **desired state, built image, applied/live Kubernetes object, effective runtime state và observed filesystem/process/network state**; phân biệt drift, thay đổi có chủ đích, defaulting, mutation và hoạt động bình thường.
2. Xây baseline có provenance: Git commit được duyệt, rendered Helm/Kustomize, OCI digest/chữ ký/SBOM, policy admission, Node/runtime baseline và thời điểm đo.
3. Phát hiện thay đổi có ý nghĩa bảo mật ở `image`/`imageID`, `securityContext`, ServiceAccount/RBAC, capabilities, seccomp, volumes/hostPath, network, ConfigMap/Secret refs và quyền người vận hành.
4. Phân biệt `docker diff` (writable container layer), volume/tmpfs, ConfigMap projected volume, Kubernetes API drift và host/runtime changes; hiểu giới hạn từng cảm biến.
5. Dùng GitOps reconciliation, admission policy, API audit, runtime/host telemetry và file integrity monitoring (FIM) theo nguyên tắc **phòng ngừa + phát hiện + xác minh**.
6. Thiết kế luật phát hiện, nhóm sự kiện, threshold, nguồn tin cậy, giảm false positive và giám sát mất dữ liệu để không bỏ lọt drift nguy hiểm.
7. Thực hành ba loại lab **an toàn**: phân loại JSON offline, Docker filesystem change, và kind Kubernetes so sánh desired/live cùng negative admission test; ghi nhận kết quả PASS/FAIL có giới hạn rõ.
8. Tạo runbook triage, containment, rollback/remediation và checklist nghiệm thu có bằng chứng về source, actor, tác động và trạng thái sau khắc phục.

**Giới hạn an toàn:** Chỉ thực thi lab có thay đổi trên Docker daemon và cluster `kind` **mới do bạn sở hữu**, đã kiểm context. Không chạy trên production, không mount Docker/containerd sockets hoặc hostPath, không cấp privileged/cluster-admin vì mục đích thử nghiệm, không đọc Secret values/JWT, không chặn hay sửa security agent thực. Những đoạn YAML/lệnh có dấu `APPROVED_...` chỉ là mẫu cần điều chỉnh theo quyền quản trị; không tự áp vào môi trường đang phục vụ người dùng.

## 1. Configuration drift chính xác là gì?

**Configuration drift** là sự chênh lệch giữa trạng thái tham chiếu **được quản trị/phê duyệt** và trạng thái quan sát được tại một tầng cụ thể, sau khi đã xét phép biến đổi hợp lệ như defaulting, policy mutation, controller-generated fields hoặc rollout đang diễn ra.

**Change** chỉ nghĩa là có sự thay đổi. Change có thể hợp lệ (release mới, rotate Secret, ConfigMap thay theo kế hoạch), hoặc ngoài quy trình. Không phải mọi change là drift, không phải mọi drift là tấn công. Tuy nhiên, một change hợp lệ vẫn có thể làm giảm an toàn nếu thay policy hoặc quyền không đúng.

### 1.1. Bốn ví dụ đối chiếu

| Hiện tượng | Thay đổi gì? | Phân loại ban đầu | Bước cần làm |
| --- | --- | --- | --- |
| CI/GitOps cập nhật image digest đã ký theo PR được duyệt | Desired + live Deployment image | **Authorized change** nếu pass controls | Kiểm provenance, rollout, SLO/security gates |
| Người có quyền chạy `kubectl set image` trực tiếp, Git không đổi | Live controller template ≠ desired Git | **API-level drift** | Xác minh actor/approval, kiểm GitOps, khôi phục qua pipeline |
| Runtime process ghi `/tmp/debug.txt` vào container writable layer | Filesystem so với image ban đầu | **Runtime filesystem change** | Xem đường file/process/intention; không quy tội chỉ từ thay đổi |
| ConfigMap được cập nhật theo pipeline, file projected volume trong Pod đổi | Runtime mounted content thay, PodSpec có thể không đổi | **Expected dynamic update** nếu approved | Kiểm source, version, lịch thay, app đã reload chưa |

Các thuật ngữ cần tách:

- **Configuration drift:** Sai khác với baseline ở cùng một tầng hoặc sai khác giữa hai tầng theo chính sách.
- **Runtime change:** Một biến đổi khi process/container chạy, có thể tự nhiên (cache, log, PID, file temp).
- **Mutation hợp lệ:** Mutating admission webhook/defaulting/sidecar injector thêm fields theo policy. Cần baseline sau mutation khi so live.
- **Configuration tampering:** Thay đổi trái phép/ngoài kỳ vọng, có thể là persistence hoặc bypass security.
- **Artifact integrity drift:** File, binary hoặc image thực thi không còn khớp artifact đã xác thực; cần chứng cứ độc lập, không chỉ tên tag.
- **Detection coverage drift:** Logger/audit sensor, admission, policy hoặc alert rule bị nới/tắt, khiến hệ thống không còn thấy thay đổi.

### 1.2. Không định nghĩa baseline bằng “trạng thái đang chạy”

Nếu attacker sửa Deployment rồi nhóm vận hành export live YAML làm baseline mới, họ đã **hợp thức hóa drift**. Baseline cần có chủ sở hữu, approved change, commit/digest, chữ ký hoặc kiểm soát truy cập, version, thời gian hiệu lực và lưu ở nơi không phụ thuộc hoàn toàn vào runtime đang bị nghi xâm nhập.

## 2. Phải so sánh ở đúng tầng

### 2.1. Từ Git đến process: sáu tầng

~~~mermaid
flowchart TD
  G["Git / IaC / Helm/Kustomize<br/>approved desired state"] --> R["Rendered Kubernetes manifests<br/>release revision"]
  R --> A["Kubernetes API / admission<br/>defaulting + mutation"]
  A --> K["Controllers / scheduler / kubelet<br/>live PodSpec, Node placement"]
  I["OCI image index/manifest digest<br/>signature + provenance + SBOM"] --> K
  K --> C["CRI/OCI runtime<br/>actual process, mounts, namespaces, caps"]
  C --> F["Filesystem / process / network<br/>observed runtime activity"]
  M["ConfigMap/Secret/PVC/projected mounts"] --> F
  F --> S["Logs/FIM/runtime sensors"]
  A --> U["Kubernetes API audit"]
  G --> D["Drift evaluation"]
  K --> D
  U --> D
  S --> D
~~~

Mỗi mũi tên là một nơi có thể có **biến đổi hợp lệ** hoặc **bất thường**. Không chỉ so raw YAML Git với `kubectl get -o yaml`: API sẽ thêm `resourceVersion`, `uid`, `managedFields`, `status`, defaulted fields; controllers tạo ReplicaSets/Pods và inject sidecars nếu policy cho phép.

### 2.2. Bảng baseline và bằng chứng đúng nguồn

| Tầng | Baseline/nguồn kiểm | Có thể phát hiện | Giới hạn |
| --- | --- | --- | --- |
| Source/CI | Protected Git commit, IaC/release manifests, approvals | Thay đổi ngoài PR, build config drift | Git/build/signing source bị chiếm có thể tạo “approved” giả |
| Image | OCI digest, signature/attestation, SBOM, approved registry | Tag trỏ digest khác, release ngoài danh sách | Digest không chứng minh image không có malware |
| Kubernetes API | Rendered spec + normalized live controllers/PodSpec | `image`, ServiceAccount, hostPath, security context, RBAC/policies | API state không cho biết mọi syscall hoặc file ghi runtime |
| Node/CRI | Node image/kernel/kubelet/CRI/RuntimeClass baseline | Node config/runtime handler changes | Kubelet/host logs trên node bị chiếm không độc lập |
| Process/mounts | `/proc`, runtime inspect, eBPF/LSM/host security sensor | New process, capabilities, files, mounts, network | Quyền sensor, kernel, sandbox VM và race conditions |
| Data/volumes | PVC/CSI/backend version, ConfigMap/Secret source, FIM | Mounted config change, persistence hoặc data tamper | Volume có nhiều writers; layer diff không thấy volume |
| Observability | API audit + runtime detections + telemetry heartbeat | Actor/change/vi phạm policy, loss of logging | Audit policy, TTL, collector drops và clock skew |

### 2.3. Ba câu hỏi không được nhập nhằng

1. **Desired khác live?** Ví dụ Git trỏ `api@sha256:A` nhưng Deployment live trỏ `api@sha256:B`.
2. **Live spec khác effective runtime?** Kubelet báo imageID nào? Process thực có UID/caps/mounts nào? Có thể cần node sensor đủ tin, không chỉ API.
3. **Runtime khác image/baseline data?** Process có tạo file, sửa config trong writable overlay hoặc ghi volume? Khác biệt có thể được phép và được dự đoán.

Không quy mọi sai khác thành IOC. Điều quan trọng là **sai khác nào vượt trust boundary hoặc change approval**, mức tác động và khả năng xác minh.

## 3. Threat model: ai có thể gây drift?

| Actor / nguyên nhân | Đường thay đổi | Bằng chứng ưu tiên | Rủi ro |
| --- | --- | --- | --- |
| Release pipeline hợp lệ | Git commit, image digest, rollout | Signed release, CI provenance, audit | Misconfiguration vô ý |
| Operator có RBAC sửa Deployment | `patch/update deployments` ngoài GitOps | Kubernetes API audit, managedFields, Git diff | Tắt bảo vệ/đổi image |
| Mutating admission webhook | Inject sidecar, env/mount/annotations | Admission config, Pod creation audit, live PodSpec | Mutator bị chiếm hoặc policy thay |
| Container process có quyền ghi | Overlay writable layer, `/tmp`, config file | FIM, runtime process telemetry, `docker diff` | Runtime persistence, secrets/behavior drift |
| Workload có PVC/shared volume | File ngoài image layer | CSI/audit/FIM/storage backend logs | Persistence qua Pod restart |
| ServiceAccount/cloud IAM quá quyền | API đổi Pod/RBAC/ConfigMap hoặc cloud controls | API/cloud audit + owner mapping | Lateral movement, privilege escalation |
| Node root/CRI compromise | Process, kernel, mount, image/runtime report | Host forensics, cloud control/attestation | Che giấu drift và ảnh hưởng co-located Pods |
| GitOps controller mất đồng bộ | Reconcile tắt/queue lỗi, repo credentials | Controller health, reconciliation status | Drift tồn tại lâu, baseline stale |
| Người đổi ConfigMap/Secret | Projected content hoặc env khi Pod recreate | API audit, config version, Pod lifecycle | App behavior đổi không thấy trong PodSpec |

Một thay đổi `imagePullPolicy` hoặc tag mutable có thể dẫn đến **bytes chạy khác** ở các lần Pod creation dù Deployment YAML tương tự. Bảo vệ nguồn gồm **immutable digest, verification, admission, policy-as-code** và quan sát runtime; không tin mỗi tag.

## 4. Không phải container image thay đổi: writable layer, tmpfs và volumes

### 4.1. Image layers tương đối bất biến, container có lớp ghi

Một image OCI được tham chiếu bằng digest có các layers/manifest content-addressed. Khi chạy container Linux thông thường, runtime có thể thêm **writable layer** ở trên read-only image layers (ví dụ overlayfs). Process ghi, xóa, sửa file trên filesystem có thể tạo bản sao copy-on-write/whiteout trong lớp đó; **image gốc không bị sửa chỉ vì container ghi file**.

Ví dụ process tạo `/tmp/report.txt`:

~~~text
Before container:
  Image layers: /app/server, /etc/app.yaml

After process writes:
  Container writable layer: /tmp/report.txt
  Image layers: unchanged

After Pod/container removed:
  Writable layer can be discarded.
  PersistentVolume may remain.
~~~

`docker diff CONTAINER` xem đường file thay đổi trong writable container filesystem của Docker theo driver hỗ trợ: thường `A` (added), `C` (changed), `D` (deleted). Nó **không** là hệ thống FIM/security audit đầy đủ, không cho biết actor, nguyên nhân, timestamp chính xác hay các thao tác chỉ đọc; không tự phát hiện ghi vào bind mounts, named volumes hoặc tmpfs.

### 4.2. Root filesystem read-only chỉ bảo vệ một phần

`readOnlyRootFilesystem: true` trên Kubernetes hoặc `docker run --read-only` giảm quyền ghi vào root filesystem container, nhưng:

- Writable volumes, `emptyDir`, PVC, projected/configuration mounts và tmpfs có cơ chế quyền khác nhau.
- File descriptors và processes có thể tương tác network/DB/API; RO rootfs không chặn exfiltration.
- Linux capabilities, seccomp, LSM, UID/GID, ServiceAccount và network policies vẫn cần thiết.
- Mount `/tmp` qua tmpfs để app hoạt động được cũng có thể tạo files; Docker layer diff **không** ghi những file này.

Do đó, “`docker diff` trống” và “rootfs RO” **không chứng minh container không đổi trạng thái hoặc không bị xâm nhập**.

### 4.3. ConfigMap, Secret và env vars có vòng đời khác nhau

- ConfigMap/Secret được mount dưới dạng **projected volume** thường có cơ chế cập nhật eventual theo kubelet; thời gian thực tế phụ thuộc sync strategy/cache/TTL và subPath. Không giả định cập nhật đồng bộ tức thì.
- **ConfigMap/Secret env var** thường được xác lập khi container start; thay object nguồn không tự đổi môi trường của process đang chạy.
- Mount qua `subPath` có ràng buộc cập nhật và thường **không nhận** updates tự động như projected volume thông thường.
- Ứng dụng phải biết reload config; file đổi chưa đủ chứng minh app đã áp config mới.
- Secret volumes chứa dữ liệu nhạy cảm: kiểm **metadata/version/hash được quản trị**, không dump nội dung vào SIEM hoặc ticket.

### 4.4. Runtime process drift khác filesystem drift

Một attacker có thể thực thi shell bằng memory-only payload, mở outbound connection hoặc đổi namespace/capability tại mức host mà **không tạo file mới** trong container writable layer. Ngược lại, nhiều file thay đổi có thể là log/cache hợp lệ. Kết hợp file integrity (FIM), process tree/eBPF/LSM, network flows, API audit và image provenance theo threat model.

## 5. Những thành phần cấu hình cần giám sát trong Kubernetes

### 5.1. Image, container và quyền Linux

Một danh mục drift cho Pod/Deployment nên bao phủ những trường có ảnh hưởng tới threat model:

| Phạm vi | Trường/đối tượng cần quan sát | Tác động nếu drift trái phép |
| --- | --- | --- |
| Image | `spec.template.spec.containers[].image`, initContainers, ephemeralContainers, runtime `imageID` | Chạy artifact khác release đã duyệt, malware/vulnerable version |
| Privileges | `securityContext.privileged`, `allowPrivilegeEscalation` | Tăng quyền host/container |
| Linux identity | `runAsUser`, `runAsGroup`, `runAsNonRoot`, `fsGroup`, supplemental groups | Chạy bằng UID/GID ngoài yêu cầu, truy cập storage |
| Capabilities | `capabilities.add/drop`, seccomp, AppArmor, SELinux | Mở đường syscall, mount/process có quyền rộng |
| Filesystem | `readOnlyRootFilesystem`, hostPath, `volumeMounts`, PVC/emptyDir | Đọc host data, ghi dữ liệu không kiểm soát |
| Host namespaces | `hostNetwork`, `hostPID`, `hostIPC`, `procMount`, sysctls | Mở rộng góc nhìn/quyền host |
| Identity | `serviceAccountName`, `automountServiceAccountToken`, projected token audience | Tăng quyền gọi Kubernetes/cloud API |
| Scheduling | `nodeSelector`, affinity, tolerations, `runtimeClassName`, nodeName | Bỏ qua trust tier, sandbox hoặc node pool bắt buộc |
| Process/command | `command`, `args`, ports, probes, lifecycle hooks | Chạy shell/debug endpoint hoặc bỏ health gate |
| Supply chain | Registry hostname, pull policy, digest, imagePullSecrets | Kéo từ registry không tin cậy, tag bị tráo |

Không phải mọi trường đều có cùng API default hoặc được phép sửa trực tiếp sau khi Pod được tạo. Thường người vận hành chỉnh **controller Pod template** để tạo Pods mới; live Pod là object riêng đã qua admission. Khi so controller và Pod, cần xét **rollout revision** và mutating admission, không coi mọi Pod cũ trong rollout là drift độc hại.

### 5.2. Cấu hình bên ngoài container quyết định an ninh

Một container có thể giữ nguyên `imageID`/`securityContext` nhưng mức bảo vệ thay đổi khi tài nguyên xung quanh bị sửa:

- **RBAC:** Role/ClusterRole, RoleBinding/ClusterRoleBinding cấp thêm `get secrets` hoặc `create pods/exec`.
- **Admission:** PSA namespace labels chuyển từ `restricted` sang `privileged`, ValidatingAdmissionPolicy/webhooks/exceptions bị nới.
- **NetworkPolicy/CNI:** Một policy bị xóa, selectors sai hoặc CNI không còn enforce, dẫn tới mở egress.
- **Workload identity:** Cloud IAM role bindings, trust policy, audience hoặc ServiceAccount annotations bị thay.
- **Storage:** PVC/PV/CSI permissions, mounts, secret providers, ConfigMaps và namespace defaults.
- **Node/cluster:** Node image, kubelet/CRI/runtime handler, labels/taints, container runtime configuration, network agent, kernel parameters.
- **Pipeline:** GitOps suspend, webhook image verification disable, CI runner/signer/registry permission drift.

**Điểm quan trọng:** “Cấu hình trong container” theo nghĩa bảo mật phải được xét cả **nơi container chạy và những gì container được phép truy cập**, không chỉ filesystem của process.

### 5.3. Policy baseline theo loại workload

Không áp một bộ trường giống hệt cho workload loại:

- Web app không tin cậy: non-root, seccomp RuntimeDefault, drop ALL capabilities, no host paths, token automount false nếu không cần API.
- CI job xử lý code từ PR bên ngoài: sandbox/node pool riêng, egress và credentials hạn; có thể dùng shell nhưng không được cấp Docker socket hay host privileged.
- CSI/CNI/host node agent: đôi khi cần một số host access; phải có **exception hẹp**, signed image, namespace/service account được bảo vệ và audit.
- Stateful database: trọng tâm thêm PVC, fsGroup, quorum, readiness/backup, data integrity; không coi mọi log file change là compromise.

Baseline phải có owner và giá trị theo **trust tier**, chứ không chỉ rules tĩnh không hiểu hoạt động của ứng dụng.

## 6. Cấu hình trôi lệch thường xuất hiện bằng cách nào?

### 6.1. Sửa trực tiếp ngoài GitOps

Giả sử Git khai một Deployment với `readOnlyRootFilesystem: true` nhưng một người có quyền cập nhật Pod template trên API. Nếu cập nhật được chấp nhận, Pods mới có thể mất thuộc tính này trong thời gian ngắn trước khi GitOps reconcile.

Một bộ phát hiện phải ghi ít nhất:

~~~text
Desired release: commit, render version, policy version
Live change: object UID, generation, resourceVersion, actor/API verb
Changed path: spec.template.spec.containers[].securityContext.readOnlyRootFilesystem
Current reconciliation: healthy / pending / blocked / suspended
Security impact: root filesystem became writable
Disposition: approved emergency exception? TTL? remediation owner?
~~~

**`metadata.generation`** thường tăng khi desired spec đổi theo semantics của resource; `resourceVersion` phản ánh API storage revision/concurrency và có thể thay vì các lý do khác. Không dùng cả hai làm dấu xác thực cryptographic hoặc kết luận “attacker changed spec” chỉ từ tăng số.

### 6.2. Drift từ chính quá trình cấu hình hợp lệ

API server defaulting có thể thêm `dnsPolicy`, `restartPolicy`, schedulerName và các defaults. Mutating webhooks có thể inject sidecar, env/annotations; service mesh upgrade có thể đổi sidecar image tự động. Một checker so raw YAML từng byte sẽ sinh rất nhiều false positives.

**Giải pháp:** So desired **đã render/canonicalize**, xác định những fields cần enforce, xác nhận mutators được phép và version. Không xóa/hide tất cả fields từ injected sidecar; sidecar có thể chính là nơi bị attacker thay và cần kiểm image digest, privileges.

### 6.3. Drift do runtime tự tạo

Ứng dụng ghi cache, temp files, logs và cập nhật certificate bundle trong writable layer nếu có quyền. Nếu container bị RCE, attacker cũng có thể tải binary vào `/tmp` hoặc sửa config trong overlay. Cần phân biệt:

1. **Đường file:** mã thực thi hoặc chính sách ở `/app` khác file cache tạm.
2. **Nguồn tạo:** PID/process tree, executable path/digest, UID và đường lệnh đã được sanitize.
3. **Thời điểm:** trong rollout hợp lệ, startup hook hay sau anomalous API/network activity.
4. **Kỳ vọng ứng dụng:** có được thiết kế ghi vào đường đó không?
5. **Phạm vi:** chỉ writable overlay hay volume dùng chung/host?

**Không sửa nóng container bằng `apt upgrade`/`apk add` rồi coi là vá bền.** Bản vá trong writable layer thường mất khi Pod được tái tạo; cần rebuild image từ nguồn, scan, ký, pin digest và rollout có kiểm soát.

### 6.4. Drift từ ConfigMap/Secret

Một GitOps controller có thể sync ConfigMap mới, nhưng:

- Existing Pod dùng env var cũ cho tới khi restart.
- Projected volume có thể đổi file mà Pod template không thay.
- App có thể đọc file mỗi request hoặc chỉ load một lần.
- Rollout qua checksum annotation chỉ hoạt động khi checksum và template được cập nhật đúng.
- Secret manager/CSI provider có vòng đời rotation riêng, có thể không phản ánh ngay trong Kubernetes Secret object.

Theo dõi **version/commit/ref/rotation event, status của reload**, không lấy giá trị Secret raw làm fingerprint đưa vào logs.

### 6.5. Drift từ node và runtime

Đổi kernel flags, container runtime config, kubelet admission flags, CRI handler, host seccomp/LSM enforcement hoặc DaemonSet node sensor có thể làm thay quyền hiệu dụng mà Kubernetes PodSpec không đổi. Node `Ready` chỉ là health signal; cần quản trị golden node image/launch template, node agent inventory, cloud audit và attestation (nếu có), bảo đảm nguồn kiểm không chỉ nằm trên host nghi bị chiếm.

## 7. Kubernetes desired state, API live state và object ownership

### 7.1. So sánh đúng đối tượng

Đối với một Deployment:

- **Desired:** file/Helm/Kustomize đã được review trong Git cùng version của chart/values.
- **API live Deployment:** `spec` hiện hành, labels/annotations quan trọng, generation, field ownership.
- **Controller children:** ReplicaSets có revision/Pod template; Pods đã được admission và scheduler xử lý.
- **Effective container:** `status.containerStatuses[].imageID` và telemetry process/mount khi có quyền.

Một Deployment có image mới ở template nhưng Pod cũ vẫn chạy image cũ trong rolling update là trạng thái **chuyển tiếp dự kiến**. Phải dùng rollout status/ReplicaSet ownership/time window để phân biệt drift thật với đang triển khai.

### 7.2. `kubectl diff` làm gì?

Lệnh `kubectl diff -f desired.yaml` dùng so sánh object được tạo nếu apply với object live; thường dựa trên dry-run phía API server, chịu tác động admission/defaulting và quyền người dùng. **Exit code 0:** không thấy diff. **Exit code 1:** có khác biệt. **Exit code lớn hơn 1:** lỗi. Dùng cùng context/namespace/field manager khi xác minh; command có thể bị từ chối bởi admission/RBAC hoặc phiên bản cluster.

**Không** coi mọi diff là malicious drift và không tự `kubectl apply -f` lên production để “test”; apply có tác dụng thay đổi trạng thái. Để điều tra, dùng diffs và logs read-only, đưa remediation vào approved pipeline.

### 7.3. `managedFields` và field managers

Kubernetes ghi `metadata.managedFields` để theo dõi field ownership theo server-side apply và các operations; `manager` giúp gợi ý nguồn thay đổi. Tuy nhiên:

- Field manager string có thể được client tự khai; không phải danh tính người dùng đã được xác thực.
- Các updates/patches có thể thay ownership và nhận default fields.
- API audit mới giúp thấy **principal/verb/resource/status** theo audit policy.
- Controller reconciliation có thể ghi đè drift; muốn điều tra window trước đó cần audit/history.

Một alert “manager là kubectl” nên khởi phát kiểm điều tra, không tự quy kết một người cụ thể.

### 7.4. GitOps không phải forensic ledger

Flux/Argo CD hoặc một GitOps controller phù hợp có thể phát hiện/reconcile chênh lệch giữa desired và live, nhưng:

1. Nguồn Git/CI/signer có thể bị compromise.
2. Controller có thể pause/suspend, thiếu quyền hoặc lỗi render/dependency.
3. Thay đổi rồi nhanh chóng bị reconcile có thể không còn thấy ở API live khi analyst xem.
4. Sidecar/defaulting hoặc ignored fields phải cấu hình đúng để không che drift nhạy cảm.
5. Changes ngoài Kubernetes (host/CRI/cloud IAM/volumes) không được GitOps app reconciliation bao phủ đầy đủ.

**Kết hợp** reconciliation health và Kubernetes API audit giúp trả lời cả “trạng thái hiện giờ đã đúng?” lẫn “ai đã thử đổi và khi nào?”.

## 8. Artifact identity và detection của image drift

### 8.1. Tag so với digest

`registry.example.invalid/team/api:prod` có thể trỏ tới digest A tại thời điểm build rồi tới digest B sau retag. Kubernetes PodSpec có thể giữ cùng string tag, trong khi lần pull mới resolve sang image khác. So:

~~~text
Trusted release catalog:
  source commit: reviewed-commit-123
  OCI reference: registry.example.invalid/team/api@sha256:<APPROVED>

Live controller:
  spec.template.spec.containers[0].image: registry.../api:prod

Live container status:
  status.containerStatuses[0].imageID: runtime-reported-digest

Questions:
  - Is tag immutable under registry policy?
  - Does imageID correspond to approved artifact/platform manifest?
  - Was signature/provenance checked with trusted identity?
  - Did any Pod restart/pull after tag moved?
~~~

Không lấy `imageID` do một node đã bị nghi chiếm làm bằng chứng duy nhất. Với multi-platform image, tham chiếu image index và per-platform manifest digest có thể khác nhau; verifier cần hiểu quan hệ này để tránh báo sai.

### 8.2. SBOM và vulnerability scanning là nguồn bổ trợ

SBOM giúp biết thư viện/binaries của image đã phát hành. Scanner kiểm known vulnerabilities theo database/policy và thời điểm chạy. **Drift ở runtime** như shell tải binary vào overlay hoặc sửa ConfigMap **không nhất thiết** xuất hiện trong SBOM của image gốc. Nên:

- Pin digest/signed provenance và scan trước deploy.
- Quan sát runtime executable/file changes theo policy và quyền.
- Rebuild từ source đã review thay vì để remediation sống trong overlay.
- Quét lại artifact mới và release qua change control.
- Lập incident nếu có bằng chứng binary bất thường, không “sửa SBOM” để hợp thức hóa runtime file.

### 8.3. Admission policy để chặn điều chưa xảy ra

Một policy có thể bắt buộc image từ registry tin cậy, dùng digest, ký đúng signer, SecurityContext Restricted và không có hostPath. **Admission** đánh giá yêu cầu API khi nhận; không tự phát hiện một process đã ghi file trong writable layer. Để phát hiện in-place filesystem drift, cần runtime/FIM sensors.

Với một image đã phê duyệt nhưng có CVE mới, policy scan có thể đổi từ PASS sang FAIL dù bytes không đổi: đó là **thay đổi đánh giá rủi ro**, không phải container filesystem bị sửa.

## 9. Phát hiện drift ở mức runtime mà Kubernetes API không nhìn thấy

### 9.1. Quan sát file integrity

File integrity monitoring (FIM) theo dõi những file/đường nhạy cảm bằng hash, metadata, events hoặc snapshots so với baseline đáng tin. Ví dụ ở workload web server:

| Đường/file | Kỳ vọng | Khi có thay đổi |
| --- | --- | --- |
| `/app/server` | Executable lấy từ signed image, không sửa tại runtime | Nghi binary tampering, kiểm process provenance |
| `/etc/app/config.yaml` | Config image immutable hoặc mounted config được version | So ConfigMap/Secret/version, actor và reload |
| `/usr/local/bin` | Không thêm tools sau start | Điều tra executable/script mới |
| `/tmp` | Có thể cho app ghi file ngắn hạn | Không page mọi thay đổi; tìm executable bất thường |
| `/var/log` hoặc `emptyDir` | Log/write hợp lệ có quota | Alert theo volume và data sensitivity, không từng line |
| `/mnt/data` PVC | Dữ liệu nghiệp vụ có thể thay có kiểm soát | Dùng DB/data integrity, audit writers, không so image hash |

Phải lập baseline cho **đúng mount source**. Nếu file thực đến từ projected Secret/PVC, so hash của image layer **không phản ánh nội dung được mount đè lên**. Nếu lấy baseline sau khi attacker đã có quyền, FIM có thể học trạng thái độc hại làm chuẩn.

### 9.2. Hash file và integrity evidence

So SHA-256 có thể phát hiện nội dung file đã thay nếu baseline hash đến từ nguồn tin cậy. Nhưng:

- Một attacker có thể sửa đồng thời file và hash local nếu cùng vùng quyền.
- Hash không ghi người nào sửa hay nguyên nhân; cần sensor/audit/time/call chain.
- Một binary có cùng hash vẫn có thể bị exploit do config hoặc inputs.
- Filesystem snapshots có race conditions; việc file bị ghi/xóa nhanh có thể không xuất hiện trong polling.
- Hash file có thể chứa metadata nhạy cảm qua tên file; tránh thu thập paths/filenames chứa secrets vào alert không kiểm soát.

### 9.3. eBPF/LSM và process/network sensors

Runtime security systems (ví dụ Falco hoặc Tetragon khi có triển khai và cấu hình phù hợp) có thể phát hiện process exec, bất thường khi mở file, capability use, network connections, namespace changes, syscall/LSM denial. Chúng bổ trợ FIM và CRI logs, không thay image signatures/GitOps:

- **Falco-style rule:** alert shell process sinh ra bên trong production web container, có allowlist cho known init/debug flows.
- **eBPF process telemetry:** liên kết PID/cgroup/Pod UID/executable, ghi event time và nguồn sensor.
- **LSM/seccomp deny:** kernel từ chối thao tác đã bị policy cấm; denial không tự chứng minh attacker, phải xem context.
- **Network flow:** outbound destination ngoài profile, kết hợp workload identity/NetworkPolicy.

Trên sandbox như gVisor/Kata/microVM, host-side eBPF sensor có thể không nhìn thấy guest processes theo cách thông thường. Không kết luận “không có abnormal exec” khi sensor không hỗ trợ guest boundary. Định kỳ kiểm **coverage và sensor heartbeat**, không chỉ số alert.

### 9.4. Biến động quyền hiệu dụng

PodSpec có thể khai runAsUser/capabilities nhưng kiểm security hoàn chỉnh còn cần runtime-effective state: process UID/GID, effective/permitted capabilities, seccomp mode và mounts. Quan sát `/proc`/CRI/host sensor trên môi trường được phép có thể hữu ích; dữ liệu từ một node nghi root compromise phải đối chiếu nguồn độc lập. Không cài `strace`, privileged debug pod hoặc hostPID DaemonSet vào production chỉ để “kiểm drift”.

### 9.5. Khi nào cần điều tra một thay đổi rất nhỏ?

Tăng 1 file tạm trong `/tmp` thường không có cùng rủi ro với **một** file executable mới ở `/app` hoặc **một** ServiceAccount token được mở trái baseline. Phân nhóm theo **mục tiêu bảo vệ**, confidence, kỹ thuật tấn công và khả năng hành động, không chỉ số lượng changes.

## 10. Thiết kế dữ liệu drift event có provenance

### 10.1. Schema normalize để điều tra

Một drift event có cấu trúc nên giữ rõ **source**, **baseline**, **object identity**, **changed path**, **expected/actual** đã được sanitize và thời gian:

~~~json
{
  "event_time": "2026-12-14T06:00:20Z",
  "ingest_time": "2026-12-14T06:00:23Z",
  "source_type": "gitops_live_comparison",
  "cluster_id": "training-cluster",
  "namespace": "training",
  "kind": "Deployment",
  "resource_name": "api",
  "resource_uid": "demo-uid-001",
  "baseline_commit": "training-reviewed-commit-v4",
  "baseline_policy_version": "restricted-v2",
  "changed_path": "spec.template.spec.containers[0].securityContext.allowPrivilegeEscalation",
  "expected": false,
  "actual": true,
  "classification": "unapproved-security-drift",
  "provenance": "synthetic-training"
}
~~~

Đây là **schema bài học**, không phải bản ghi gốc của Kubernetes API audit. Một drift detector thực phải giữ được việc **ai tạo source record**, phương pháp query/diff và nguồn tham chiếu đáng tin. Không được lấy giá trị `"classification":"unapproved-security-drift"` do app tự in như phán quyết Security.

### 10.2. Bảo vệ dữ liệu drift evidence

Không đổ raw Secret values, env vars, kubeconfig, Authorization headers hoặc process command line chứa mật khẩu vào `expected`/`actual`. Với secret/config nhạy cảm, lưu object reference, version, metadata hoặc keyed digest từ nguồn được phép; chỉ người có quyền riêng mới có thể truy xuất raw payload trong hệ thống điều tra.

### 10.3. Canonicalize trước khi so sánh

So sánh nên:

1. Chọn **field paths** có ý nghĩa cho policy, thay vì diff toàn bộ serialized object.
2. Áp quy tắc defaulting/mutation đã được phê duyệt; giữ danh mục mutators và phiên bản.
3. Chuẩn hóa kiểu số/boolean, thứ tự mảng **chỉ khi semantics cho phép**, tránh sort làm đổi ý nghĩa của initContainers/command.
4. Bỏ metadata vận hành không liên quan như `managedFields`, timestamps, UID nếu so spec semantics; nhưng lưu chúng làm evidence riêng.
5. Thực hiện so sánh giữa đúng resource/namespace/cluster, đúng Pod generation/release.
6. Tạo bản diff được gắn source revision và timestamp; nếu không có baseline đầy đủ, kết quả là **UNKNOWN** chứ không phải MATCH.

**Ví dụ dễ sai:** Hai Pod chứa cùng containers nhưng đổi thứ tự initContainers có thể làm thay hành vi. Hai danh sách labels/annotations có thể so như maps; với lists mang semantics theo thứ tự, không được sort mù quáng để giảm nhiễu.

## 11. Phát hiện bằng Kubernetes API audit và controller events

### 11.1. Phân biệt audit request và trạng thái sau thay đổi

Kubernetes API audit ghi request tới API server theo policy và backend cấu hình:

- `verb: patch/update/create/delete` và `objectRef` giúp tìm actor tác động Deployment/RoleBinding/Namespace/NetworkPolicy.
- `user.username` và impersonation metadata giúp truy nguyên principal, **không** khẳng định ai điều khiển credentials nếu token bị lộ.
- `responseStatus.code` cho biết request được API xử lý thế nào; `200/201` chưa chứng minh Pod Ready, còn `403` chưa chứng minh không có request khác thành công.
- Audit level `Metadata` thường đủ cho actor/time/action; `Request`/`RequestResponse` có thể lưu dữ liệu nhạy cảm, cần policy riêng đặc biệt với Secrets.

**Kubernetes Events** mô tả scheduling/image pull/probe/eviction, có TTL/aggregation. Chúng **không** là lịch sử đầy đủ của mọi API mutation. Khi object đã bị controller reconcile trở lại, API audit có thể vẫn cho biết **attempt đã xảy ra** nếu backend lưu.

### 11.2. Ma trận tài nguyên API cần cảnh báo

| Resource hoặc subresource | Drift quan trọng | Nguồn kiểm kết hợp |
| --- | --- | --- |
| `deployments`/`statefulsets`/`daemonsets` | Đổi image, SA, SecurityContext, volumes, replicas | GitOps desired, controller revision/live |
| `pods`/`pods/ephemeralcontainers` | Debug container, lifecycle, host access | PodSpec, audit, runtime exec |
| `roles/rolebindings` và cluster equivalents | Tăng quyền Secret/exec/cluster-admin | API audit + policy authorization review |
| `namespaces` | Đổi nhãn PSA enforce/audit/warn | GitOps/policy + admission deny tests |
| `configmaps`/`secrets` | Chỉnh config/credential source | Audit Metadata + version/approved rotation |
| `networkpolicies` | Xóa/đổi egress/ingress restrictions | NetworkPolicy desired + CNI enforcement |
| Admission webhooks/ValidatingAdmissionPolicy | Nới/tắt image/privilege guardrails | API audit + negative admission tests |
| `nodes`/runtimeclass | Trust labels/handler/scheduling thay đổi | Platform-managed node inventory và cloud logs |

Không giả định mỗi loại resource đều được audit ở mức hữu ích: kiểm audit policy, stages, sink và ingestion health. Một API request bị reject ở admission có thể không tạo Pod object, nên chỉ query live Pods sẽ bỏ sót attempt.

### 11.3. Gắn owner và time window

Lưu audit `auditID`, request stage, resource UID/name, principal, sourceIPs (có thể qua NAT/proxy), event_time và ingest_time. Ghép với deployment diff, Git history và CI release. Timestamp gần nhau **không chứng minh quan hệ nhân quả**; một ServiceAccount bị copy có thể gọi API từ nơi khác dù audit cho cùng username.

## 12. Rule design: phát hiện drift quan trọng, không page mọi thay đổi

### 12.1. Những tình huống nên ưu tiên

| Phát hiện | Rule hướng dẫn | Routing |
| --- | --- | --- |
| Privileged/hostPath enable ngoài policy | Một thay đổi vượt hard gate ở Pod template hoặc live Pod | High/Critical theo trust tier, không chờ nhiều lần |
| Disable seccomp/drop ALL/no-new-privs | So security fields với approved baseline | Security + platform ngay |
| Image digest khác release | Check approved digest/signature + imageID/provenance | Quarantine release nếu verified |
| SA/RBAC được cấp Secret/exec/cluster privileges | API audit + authorization diff | Security/IAM review |
| Namespace PSA `enforce` bị hạ | So nhãn policy + API actor | High-impact single change |
| Shell/binary mới trong image minimal web workload | Runtime sensor + executable/path context | Investigate, không quy tội tự động |
| Nhiều file temp/cache đổi trong writable layer | Volume/overlay FIM aggregate theo app profile | Dashboard/ticket, tránh pager storm |
| GitOps reconciliation suspend/out-of-sync | Reconciliation health + live diff | SRE/Security tùy môi trường |
| Node/CRI runtime config khác golden image | Host inventory/cloud/attestation diff | Platform/Cloud; có thể cần thay Node |
| Log/audit/agent ngừng gửi | Heartbeat/ingest gap | Coverage alert, không coi no findings là sạch |

### 12.2. Pseudocode: drift của securityContext

~~~text
RULE K8S_UNAPPROVED_SECURITY_CONTEXT_CHANGE
INPUT:
  approved_rendered_manifest + live_controller_spec + API_audit
NORMALIZE:
  compare only security-relevant fields after approved defaults/mutations
MATCH:
  (privileged == true)
  OR (allowPrivilegeEscalation != approved_false)
  OR (required_seccomp == RuntimeDefault BUT actual_unconfined)
  OR (required_drop_ALL BUT actual_caps_not_dropped)
  OR (unauthorized_hostPath_mount)
ENRICH:
  cluster, namespace, workload UID, template revision,
  Git commit, audit principal, approved change/exception/expiry,
  Pod placement/node trust tier, first/last seen
ACTION:
  always record finding; page when hard gate failed,
  otherwise route to owner review with evidence link
VALIDATE:
  positive tests for unauthorized changes;
  negatives for defaulting, approved sidecar, planned release;
  alert if source or comparator unavailable
~~~

Đây là pseudocode, không phải rule chạy trực tiếp cho Falco/Kyverno/Sigma. Khi một field không tồn tại, semantics có thể do API defaulting và parent/container overrides; **không** suy ngay giá trị `null` tương đương `false`/`true` mà không hiểu scope và admission/defaults.

### 12.3. File-change rule nên dùng đường file và hành vi

~~~text
RULE UNEXPECTED_EXECUTABLE_WRITE
  IF trusted runtime sensor sees create/write/rename
  IN immutable application directory (/app, /usr/local/bin)
  AND workload class == hardened_web_app
  AND not within approved image-build/startup workflow
  THEN severity = high, investigate:
    process tree, executable hash, Pod UID, node,
    mount provenance, allowed writable volumes,
    image digest, network flows

RULE TEMP_DIR_WRITE
  IF path begins /tmp
  THEN aggregate by Pod UID/process; keep counters and
       alert only on executable behavior, unusual owner,
       sensitive file pattern or other threat evidence
~~~

Không dùng đường dẫn `/tmp` như “trusted area” tuyệt đối; nhiều payload chạy từ temporary storage. Cũng không alert trên mỗi file tạm nếu ứng dụng thường xuyên ghi cache.

### 12.4. Kiểm giảm nhiễu không làm mất true positives

Một rule tốt cần phân biệt:

- Drift **được phê duyệt** theo ticket/commit và TTL.
- Drift **ngoài phê duyệt** nhưng ít tác động, cần ticket.
- Drift **vượt hard gate** (privileged host access, IAM escalation, runtime sensor disable), cần escalated response.
- **Source missing/UNKNOWN**, phải có coverage alert; không tự gán PASS.

Dedup theo đúng event identity, ví dụ `auditID + stage` cho API audit và `Pod UID + field path + desired revision` cho repeated comparator findings; giữ unique actors/affected nodes và timestamps. Đừng suppress toàn namespace vì một service hợp lệ gây nhiều changes.

## 13. Phòng ngừa drift qua CI/CD, GitOps và admission

### 13.1. Ba cơ chế có vai trò khác nhau

| Cơ chế | Trước / trong / sau deploy | Bảo vệ gì? | Không tự bảo vệ gì? |
| --- | --- | --- | --- |
| CI policy/scan/provenance | **Trước** khi phát hành | Manifest, image digest, signatures, SBOM, config policies | Actor dùng Kubernetes API ngoài CI |
| Kubernetes admission | **Khi** API tạo/sửa object | Chặn Pod/RBAC/policy vi phạm rule đã cấu hình | Process ghi file sau container start |
| GitOps reconciliation | **Sau** thay đổi API | Đưa managed live state về desired trong Git | History đầy đủ mọi mutation hoặc node-level tampering |
| Runtime/FIM sensor | **Trong** khi container chạy | Process/file/network anomalies, host/LSM denials | Tính đúng đắn của Git/SBOM/signer |
| Kubernetes/cloud API audit | **Khi** API được gọi | Actor/verb/resource/status theo policy | Container stdout hay mọi syscall bên trong guest |
| Node image/IaC reconciliation | **Từ khi** provision node tới upgrade | Runtime/kernel/bootstrap baseline | App logic hoặc ConfigMap dynamic content |

Nên coi những lớp trên là **defense in depth**. Một công cụ gọi là “drift detection” không đương nhiên có quyền hoặc khả năng khắc phục mọi drift.

### 13.2. Baseline sinh từ cùng nguồn build được kiểm

Pipeline được phê duyệt nên tạo/refer:

~~~text
Git reviewed commit
  ├─ rendered Helm/Kustomize YAML (with versions/values)
  ├─ approved image digest(s) and platform architecture
  ├─ provenance + signer identity policy
  ├─ SBOM / vulnerability gate result
  ├─ admission/security policy revision
  └─ release ID + owner + approval + change window

Live comparison:
  GitOps desired vs API spec
  image digest vs runtime imageID
  PodSpec vs node/runtime effective state
  projected config version vs approved config source
  Node image/runtime state vs managed node catalog
~~~

Không để một controller tự đọc current live manifest rồi commit lại Git như “baseline” mà không có review. Nếu CI, registry, GitOps controller hoặc signing authority bị nghi compromise, phải **tái lập root of trust độc lập** trước khi dùng nguồn đó để tự động sửa drift.

### 13.3. Admission không thay detection sau khi tạo

Policy admission như PSA Restricted, ValidatingAdmissionPolicy/CEL, Kyverno hoặc Gatekeeper có thể chặn một Pod mới dùng privileged/hostPath hoặc image ngoài allowlist (tùy policy cụ thể). Tuy nhiên:

- Existing Pods đã chạy không tự được đánh giá lại chỉ vì policy mới được thêm.
- Network/volumes/processes có thể đổi trạng thái mà không gọi API tạo Pod.
- Mutating webhook có thể thay spec trước khi object tồn tại, cần đánh giá side effect.
- Một rule sai hoặc webhook bị bypass/disable sẽ làm giảm độ phủ.

Do đó phải có **admission negative tests**, live inventory periodic scan, API audit và runtime sensor coverage checks.

### 13.4. Automatic remediation có thể gây hại

GitOps tự sync lại ConfigMap/Deployment lệch có thể là hành động tốt khi state đáng tin. Nhưng trong incident:

- Auto-reconciliation có thể **xóa dấu vết** của một actor đã thay đổi rồi phục hồi ngay.
- Một PR compromised có thể trở thành desired mới, khiến reconciliation **duy trì cấu hình độc hại**.
- Việc revert image app trong khi DB migration chưa rollback có thể gây lỗi dữ liệu.
- Giảm quyền/quarantine nhầm Node có thể đẩy workload sang pool thiếu security boundary.
- Xóa/recreate Pod để sửa runtime overlay có thể làm mất volatile forensic evidence.

Phân biệt **detect → preserve evidence → assess impact → approve remediation → verify**, với emergency containment theo playbook được cấp quyền.

## 14. Triage và khắc phục drift theo mức độ rủi ro

### 14.1. Phân loại trước hành động

| Loại drift | Ví dụ | Trình tự nên ưu tiên |
| --- | --- | --- |
| Expected/approved | Rollout image có ticket, rotate projected Secret hợp lệ | Ghi release/version; không tạo incident giả |
| Benign but unreviewed | Annotation app version sai, label thiếu | Ticket owner, chỉnh pipeline/manifest |
| High impact security | Privileged/hostPath được bật, RoleBinding tăng quyền | Preserve API audit, containment theo policy, kiểm phạm vi |
| Runtime suspicious | Executable mới trong `/app`, unexpected shell/egress | Runtime/node evidence, incident response, isolation theo scope |
| Source-of-truth compromise | Git/CI signer/registry bị chiếm | Freeze release, không auto-apply source đang nghi |
| Node/kernel compromise | Host root, kubelet/CRI, CNI/LSM bị sửa | Cô lập/fence, credential review, rebuild verified node |
| Monitoring gap | Collector mất events, audit policy disable | Coverage alert, phục hồi instrumentation, ghi unknown |

### 14.2. Quy trình điều tra có kiểm chứng

1. **Ghi nguồn và thời điểm:** Cluster/namespace/resource UID, Pod UID/container ID/Node, event time + ingest time, owner/change ticket.
2. **Kiểm baseline:** Git commit/release artifact, signer/attestation và security policy hiện hành có còn đủ tin không?
3. **Xác minh sai khác:** Đối chiếu desired/live/effective, canonicalize defaults/mutations, phân biệt Pod revision đang rolling.
4. **Tìm actor/đường thay đổi:** API audit và cloud audit, managedFields như hint, controller logs, runtime FIM/process events.
5. **Đánh giá phạm vi:** Có Pods nào cùng image/Node/SA/PVC? Drift có mở host/Secret/egress, tác động tới data?
6. **Preserve evidence:** Snapshot file lists/manifest hashes/config metadata đã sanitize, audit IDs, baseline versions, sensor provenance. Không dump secrets.
7. **Contain nếu cần:** Chặn traffic/egress, revoke credentials, quarantine Pod/Node theo authorized runbook; không xóa chứng cứ mù quáng.
8. **Remediate:** Revert qua reviewed GitOps/manifests, rebuild image từ source verified, redeploy thay vì patch writable layer; nếu Node compromise thì reprovision từ golden image.
9. **Verify:** Admission negative/positive tests, live PodSpec/imageID/Node, runtime FIM, identities/egress, app readiness và metrics, audit/sensor health.
10. **Postmortem:** Rule coverage/false positives, nguyên nhân drift, time-to-detect, residual risk, owner và guardrails.

### 14.3. Một case giả lập

~~~text
10:00Z  Git desired: web@sha256:APPROVED; readOnlyRootFilesystem=true
10:03Z  API audit: operator@example.invalid PATCH Deployment web -> 200
10:04Z  Live template: readOnlyRootFilesystem=false
10:05Z  GitOps health: OutOfSync, auto-sync temporarily suspended
10:06Z  Runtime sensor: new shell from web process, unknown reason
10:08Z  Kubernetes Event: Pod Started on node worker-02
10:09Z  Security: suspects unauthorized drift; trust not yet established
~~~

**Observed:** API change accepted, live security field lệch, GitOps suspended, process shell event xuất hiện. **Inferred:** Có khả năng security downgrade tạo cơ hội khai thác, nhưng chưa thể kết luận PATCH và shell do cùng actor. **Unknown:** Vì sao auto-sync bị dừng? Node/Pod thực nào nhận image digest? KSA/cloud token có bị lộ không? Admission/host sensor còn hoạt động không?

**Hành động:** Preserve audit, GitOps history, Pod/Node mappings và sensor records; review approval; contain nếu rủi ro tiếp diễn; đưa template về approved security controls qua pipeline khi root of trust đủ tin; rebuild workload image/Node nếu scope yêu cầu. Không chỉ xóa `/tmp` rồi đóng incident.

### 14.4. Ranh giới khắc phục

Một Pod mới từ verified image trên node đã root-compromised **không** đủ bảo đảm. Một node mới từ golden image nhưng GitOps repo/signer bị attacker sửa **không** phục hồi application trust. Nếu credential bị lộ, đổi Pod không vô hiệu external sessions. Khắc phục đúng là chọn **đủ rộng trust boundary** theo incident evidence, không thu hẹp scope chỉ để nhanh đạt trạng thái Running.

## 15. Lab A — phát hiện drift trên dữ liệu JSON offline

**Mục tiêu:** Tạo một baseline đã kiểm giả lập, một live snapshot tương đương và một live snapshot bị sửa trái policy. Viết kiểm tra **positive** (match hợp lệ), **negative** (drift phải bị chặn), đồng thời phân biệt metadata thay đổi hợp lệ với security fields bị nới.

**Điều kiện:** Bash, `jq`, `mktemp`; quyền ghi trong scratch local. **Không cần Docker/Kubernetes, không dùng Secret thật**, không ghi file trong project hay cluster. Mọi image digest, commit, principal và tình huống đều synthetic.

### Bước 1. Tạo thư mục lab

~~~bash
set -euo pipefail
command -v jq
LAB_DIR="$(mktemp -d /tmp/container-drift-offline.XXXXXX)"
cd "$LAB_DIR"
printf 'Training scratch: %s\n' "$LAB_DIR"
~~~

### Bước 2. Baseline và snapshots

~~~bash
cat > approved.json <<'JSON'
{
  "schema": 1,
  "cluster": "training",
  "namespace": "app-lab",
  "workload": "api",
  "image": "registry.example.invalid/app/api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "serviceAccount": "api-minimal",
  "security": {
    "privileged": false,
    "allowPrivilegeEscalation": false,
    "readOnlyRootFilesystem": true,
    "dropAllCapabilities": true,
    "hostPath": false
  },
  "resourceVersion": "100",
  "approved_commit": "training-reviewed-v1"
}
JSON

cat > live-match.json <<'JSON'
{
  "schema": 1,
  "cluster": "training",
  "namespace": "app-lab",
  "workload": "api",
  "image": "registry.example.invalid/app/api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "serviceAccount": "api-minimal",
  "security": {
    "privileged": false,
    "allowPrivilegeEscalation": false,
    "readOnlyRootFilesystem": true,
    "dropAllCapabilities": true,
    "hostPath": false
  },
  "resourceVersion": "108",
  "approved_commit": "training-reviewed-v1"
}
JSON

cat > live-drift.json <<'JSON'
{
  "schema": 1,
  "cluster": "training",
  "namespace": "app-lab",
  "workload": "api",
  "image": "registry.example.invalid/app/api@sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
  "serviceAccount": "api-admin",
  "security": {
    "privileged": false,
    "allowPrivilegeEscalation": true,
    "readOnlyRootFilesystem": false,
    "dropAllCapabilities": true,
    "hostPath": true
  },
  "resourceVersion": "109",
  "approved_commit": "training-reviewed-v1"
}
JSON

for file in approved.json live-match.json live-drift.json; do
  jq -e '(.schema == 1) and (.security | type == "object")' "$file" \
    >/dev/null
done
echo "PASS: all three normalized snapshots parse and have schema"
~~~

Đây là **schema đã normalize cho lab**, không phải nguyên văn Kubernetes Deployment YAML. Source `approved.json` mới được coi là đáng tin **trong bài thực hành**; ở production phải lấy từ Git/artifact catalog có kiểm identity/signature, không do người điều tra tự gõ.

### Bước 3. Loại metadata nhiễu và so những field quan trọng

~~~bash
FILTER='{
  cluster,
  namespace,
  workload,
  image,
  serviceAccount,
  security
}'

jq -S "$FILTER" approved.json > baseline-core.json
jq -S "$FILTER" live-match.json > live-match-core.json
jq -S "$FILTER" live-drift.json > live-drift-core.json

# resourceVersion thay nhưng security baseline không đổi:
diff -u baseline-core.json live-match-core.json
echo "PASS: harmless resourceVersion change ignored"

# Các trường image, SA, security thay phải tạo diff:
if diff -u baseline-core.json live-drift-core.json; then
  echo "FAIL: risky changes were not detected" >&2
  exit 1
else
  status=$?
  if [ "$status" -eq 1 ]; then
    echo "PASS: unexpected desired/live drift detected"
  else
    echo "FAIL: diff command error, not a security detection" >&2
    exit 1
  fi
fi
~~~

`diff` exit `0` là không thấy sai khác, `1` là khác nhau, lỗi khác phải được báo FAIL. Lọc metadata `resourceVersion` giúp giảm noise, **không được lọc mất image/SA/security fields**.

### Bước 4. Viết test cho từng hard gate

~~~bash
jq -ne \
  --slurpfile approved approved.json \
  --slurpfile actual live-match.json '
  $approved[0] as $a | $actual[0] as $b |
  ($a.image == $b.image) and
  ($a.serviceAccount == $b.serviceAccount) and
  ($a.security == $b.security)
'
echo "PASS: approved snapshot matches"

if jq -ne \
  --slurpfile approved approved.json \
  --slurpfile actual live-drift.json '
  $approved[0] as $a | $actual[0] as $b |
  ($a.image == $b.image) and
  ($a.serviceAccount == $b.serviceAccount) and
  ($a.security == $b.security)
' >/dev/null; then
  echo "FAIL: dangerous drift passed hard gate" >&2
  exit 1
else
  status=$?
  if [ "$status" -eq 1 ]; then
    echo "PASS: changed image/SA/security rejected"
  else
    echo "FAIL: jq parsing/execution error" >&2
    exit 1
  fi
fi
~~~

**Kỳ vọng:** `live-match.json` PASS; `live-drift.json` FAIL do image, SA, privilege escalation, writable rootfs và hostPath. Việc dùng các số `resourceVersion` khác nhau ở lab chứng minh một metadata update **không nhất thiết** là security drift.

### Bước 5. Phân loại và ghi bằng chứng

| Điều kiện | Match snapshot | Drift snapshot | Ý nghĩa |
| --- | --- | --- | --- |
| Approved image digest | Đúng | Sai | Artifact khác release |
| ServiceAccount | `api-minimal` | `api-admin` | Risk tăng quyền |
| `allowPrivilegeEscalation` | false | true | Security downgrade |
| `readOnlyRootFilesystem` | true | false | Mở quyền ghi rootfs |
| hostPath | false | true | Tiếp xúc host data |
| `resourceVersion` | Khác baseline | Khác baseline | Metadata change, không đủ quy kết |

Trong production phải so **live Kubernetes fields thực** theo semantics API, sau defaulting/mutation; không thể dùng schema rút gọn này như admission policy thực. Một baseline snapshot từ cluster đã bị attacker chiếm cũng chưa đủ tin cậy.

### Bước 6. Cleanup

~~~bash
printf 'Scratch directory: %s\n' "$LAB_DIR"
rm -f "$LAB_DIR/approved.json" "$LAB_DIR/live-match.json" \
  "$LAB_DIR/live-drift.json" "$LAB_DIR/baseline-core.json" \
  "$LAB_DIR/live-match-core.json" "$LAB_DIR/live-drift-core.json"
cd /tmp
rmdir "$LAB_DIR"
~~~

**PASS lab A:** Cả ba records parse, authorized snapshot đúng baseline dù `resourceVersion` khác, drift snapshot bị từ chối **đúng vì security/source fields**, và không nhầm lỗi công cụ với bằng chứng phát hiện thành công.

## 16. Lab B — Docker: `docker diff` thấy overlay nhưng không thấy tmpfs

**Mục tiêu:** Trên Docker sandbox do bạn sở hữu, tạo một thay đổi có chủ đích ở writable layer rồi đọc `docker diff`. Chạy thêm container rootfs read-only có `/tmp` là tmpfs để chứng minh một thay đổi **đã diễn ra nhưng không hiện trên overlay diff**.

**Điều kiện:** Docker Engine/CLI Linux container mode, Bash/WSL/macOS shell, image `busybox:1.36` trong registry/trust phù hợp **chỉ cho sandbox**. Production phải pin verified digest. Lab không yêu cầu privileged, root, host mounts, socket, network connectivity **bên trong container** hay Secret.

### Bước 1. Xác minh Docker daemon/context

~~~bash
set -euo pipefail
docker context show
docker version
docker info --format 'Server={{.ServerVersion}} Driver={{.Driver}}'

# BẮT BUỘC xác nhận daemon là sandbox local, không remote production.
docker pull busybox:1.36
LAB_DIR="$(mktemp -d /tmp/docker-drift-lab.XXXXXX)"
OVERLAY="drift-overlay-$(date +%s)-$$"
TMPFS="drift-tmpfs-$(date +%s)-$$"
~~~

Nếu Docker context chỉ tới daemon nhiều người dùng hoặc production, **dừng**. Không đổi driver/containerd config để làm bài. Không dùng `docker system prune`.

### Bước 2. Ghi một file vô hại vào writable layer

~~~bash
docker create \
  --name "$OVERLAY" \
  --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges=true \
  busybox:1.36 \
  sh -ec 'printf "training-only\n" > /tmp/drift-lab-overlay.txt'

docker start -a "$OVERLAY"
test "$(docker inspect "$OVERLAY" --format '{{.State.ExitCode}}')" = "0"

docker diff "$OVERLAY" | tee "$LAB_DIR/overlay.diff"
grep -Eq '^A /tmp/drift-lab-overlay.txt$' "$LAB_DIR/overlay.diff"
echo "PASS: writable layer reports a newly added file"
~~~

**Kỳ vọng:** `A /tmp/drift-lab-overlay.txt`, `State.ExitCode=0`. `docker diff` có thể ghi thêm thay đổi phụ tùy image/driver; **không** coi mọi dòng khác là tấn công. Dòng này chứng minh Docker nhận thấy một file xuất hiện trong writable layer, **không** chứng minh actor malicious hoặc toàn bộ data-plane chưa đổi.

### Bước 3. Tạo root filesystem RO nhưng cho phép `/tmp` qua tmpfs

~~~bash
docker create \
  --name "$TMPFS" \
  --network none \
  --read-only \
  --tmpfs /tmp:rw,nosuid,noexec,size=16m,mode=1777 \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges=true \
  busybox:1.36 \
  sh -ec '
    printf "training-only-tmpfs\n" > /tmp/drift-lab-tmpfs.txt
    test -r /tmp/drift-lab-tmpfs.txt
    cat /tmp/drift-lab-tmpfs.txt
  '

docker start -a "$TMPFS"
test "$(docker inspect "$TMPFS" --format '{{.State.ExitCode}}')" = "0"

docker inspect "$TMPFS" \
  --format 'ReadOnlyRootfs={{.HostConfig.ReadonlyRootfs}} Tmpfs={{json .HostConfig.Tmpfs}}'

docker diff "$TMPFS" | tee "$LAB_DIR/tmpfs.diff"
~~~

**Kỳ vọng:** Process ghi/đọc thành công trong tmpfs, nhưng file `/tmp/drift-lab-tmpfs.txt` **không** xuất hiện trong diff của writable image layer. Rootfs là read-only **không ngăn ghi** vào tmpfs được mount riêng. `noexec` hạn thực thi file từ tmpfs theo mount semantics, nhưng không thay seccomp/network/identity controls.

### Bước 4. Negative assertion chống kết luận sai

~~~bash
if grep -Fq '/tmp/drift-lab-tmpfs.txt' "$LAB_DIR/tmpfs.diff"; then
  echo "CHECK DRIVER: tmpfs path unexpectedly reported; do not infer coverage"
else
  echo "PASS: tmpfs file does not appear in image-layer diff"
fi

printf 'Overlay changed records: '
wc -l < "$LAB_DIR/overlay.diff"
printf 'Tmpfs layer changed records: '
wc -l < "$LAB_DIR/tmpfs.diff"
~~~

Nếu tmpfs file xuất hiện trên output trong runtime khác, cần kiểm driver/actual mounts; không tự kết luận test thất bại do xâm nhập. Nếu toàn bộ `docker diff` lỗi, không ghi PASS vì không có evidence. **Không** dùng kết quả của một driver để bảo đảm hành vi mọi CRI/containerd/Pod runtime.

### Bước 5. Rút ra hai giới hạn phát hiện

| Kiểm chứng | Được phép kết luận | Không được kết luận |
| --- | --- | --- |
| Overlay file hiện `A` | Một file đã xuất hiện trong writable layer | File được tạo bởi attacker |
| RO rootfs + tmpfs ghi được | Mount tmpfs writable độc lập với rootfs | Toàn bộ container immutable |
| `docker diff` không có tmpfs file | Layer diff không thấy file tmpfs đó | Không có data tampering |
| Container chạy non-root/drop ALL | Giảm quyền trong lab | Không thể bị khai thác |
| `docker inspect` báo rootfs RO | Engine báo cấu hình runtime đó | Hệ thống host/volumes/DB không đổi |

Nếu cần monitor thay đổi trên volume/PVC, dùng FIM hoặc storage audit **phù hợp với loại mount**, không chỉ `docker diff`. Để điều tra process writer và timestamp phải có runtime sensor/audit; `docker diff` không cung cấp đủ các trường đó.

### Bước 6. Cleanup chỉ các container lab

~~~bash
docker rm "$OVERLAY" "$TMPFS"
rm -f "$LAB_DIR/overlay.diff" "$LAB_DIR/tmpfs.diff"
rmdir "$LAB_DIR"
~~~

Không xóa image/cache toàn daemon, không xóa container khác. Nếu cleanup lỗi, chỉ kiểm tên/ID thuộc lab trước khi thử lại; không dùng `docker rm -f $(docker ps -aq)`.

**PASS lab B:** Có overlay addition được chứng minh, RO/tmpfs container chạy thành công, nhận diện được blind spot của `docker diff` và không gán nhầm harmless file creation thành compromise.

## 17. Lab C — kind: phát hiện API drift và khôi phục desired state

**Mục tiêu:** Trên một Kubernetes cluster local `kind` duy nhất, tạo namespace PSA Restricted và Deployment có baseline manifest đã ghi. Thực hiện thay đổi vô hại **ngoài file desired** lên Pod template annotation, phát hiện khác biệt bằng `kubectl diff`, sau đó đưa template về baseline. Thử server-side dry-run với Pod privileged để chứng minh admission chặn **security downgrade thật**, không tạo Pod nguy hiểm.

**Điều kiện:** `kind`, Docker/container engine hỗ trợ kind, `kubectl`, Bash/WSL/Linux và quyền tạo cluster local. Bài **không dùng production cluster**. Image `busybox:1.36` là tag thực hành, không phải artifact đã verify signature; production phải dùng pinned approved digest.

### Bước 1. Tạo cluster riêng và khóa context

~~~bash
set -euo pipefail
LAB_CLUSTER="container-drift-lesson"
CTX="kind-$LAB_CLUSTER"
LAB_DIR="$(mktemp -d /tmp/kind-drift-lab.XXXXXX)"
cd "$LAB_DIR"

if kind get clusters | grep -Fxq "$LAB_CLUSTER"; then
  echo "STOP: kind cluster already exists; do not overwrite" >&2
  exit 1
fi

cat > kind-config.yaml <<'YAML'
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
  - role: worker
YAML

kind create cluster --name "$LAB_CLUSTER" --config kind-config.yaml
kubectl --context "$CTX" get nodes -o wide
~~~

**Cảnh báo:** `kind create cluster` có thể thay kubeconfig current context. **Mọi lệnh Kubernetes trong lab đều có `--context "$CTX"`** để không tác động cluster khác. Nếu Node NotReady, cluster name không đúng hoặc API inaccessible, dừng thay vì đổi sang context khác.

### Bước 2. Tạo namespace PSA Restricted

~~~bash
cat > namespace.yaml <<'YAML'
apiVersion: v1
kind: Namespace
metadata:
  name: drift-training
  labels:
    owner: container-drift-lesson
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
YAML

kubectl --context "$CTX" apply -f namespace.yaml
kubectl --context "$CTX" get namespace drift-training --show-labels
~~~

Label `pod-security.kubernetes.io/audit` liên quan cơ chế Pod Security Admission và audit annotations của admission, **không tự bật một control-plane API audit backend**. Lab không sửa audit policy hoặc security logging ở cluster doanh nghiệp.

### Bước 3. Tạo Deployment non-root theo baseline

~~~bash
cat > deployment.yaml <<'YAML'
apiVersion: apps/v1
kind: Deployment
metadata:
  name: drift-demo
  namespace: drift-training
  labels:
    app: drift-demo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: drift-demo
  template:
    metadata:
      labels:
        app: drift-demo
      annotations:
        security.training.example.invalid/config-revision: "reviewed-v1"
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
          image: busybox:1.36
          command: ["sh", "-ec"]
          args:
            - |
              echo '{"level":"INFO","event":"training_started"}'
              exec sleep 3600
          readinessProbe:
            exec:
              command: ["sh", "-c", "test -r /proc/1/status"]
            periodSeconds: 5
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 128Mi
YAML

kubectl --context "$CTX" apply --dry-run=server -f deployment.yaml
kubectl --context "$CTX" apply -f deployment.yaml
kubectl --context "$CTX" -n drift-training rollout status \
  deployment/drift-demo --timeout=180s

kubectl --context "$CTX" -n drift-training get deployment drift-demo
kubectl --context "$CTX" -n drift-training get pods -l app=drift-demo -o wide
~~~

**Kỳ vọng:** Deployment có một Pod Ready, PSA Restricted không từ chối cấu hình, image được pull thành công. Probe kiểm một tiến trình lab, **không** đo tính đúng đắn của ứng dụng nghiệp vụ hay bảo đảm image public có signature.

### Bước 4. Lưu nhận dạng Pod ban đầu và kiểm baseline

~~~bash
kubectl --context "$CTX" -n drift-training get pods \
  -l app=drift-demo -o json |
  jq -r '.items[].metadata.uid' > "$LAB_DIR/before-pod-uid.txt"

# Desired và live vừa được apply nên dự kiến không có diff.
if kubectl --context "$CTX" diff -f deployment.yaml; then
  echo "PASS: desired and live deployment agree after apply"
else
  code=$?
  echo "CHECK: initial diff returned exit code $code" >&2
  echo "Inspect defaulting/mutation/RBAC/API conditions before continuing" >&2
  exit 1
fi
~~~

**Nếu thấy diff ngay từ đầu:** Kiểm mutating admission/defaults, client/server versions và field ownership. Không bỏ qua toàn bộ diff bằng wildcard; phải hiểu những khác biệt trước khi đánh giá kết quả phần tiếp theo.

### Bước 5. Mô phỏng thay đổi ngoài Git bằng Pod template annotation

~~~bash
kubectl --context "$CTX" -n drift-training patch \
  deployment drift-demo --type=merge \
  -p '{"spec":{"template":{"metadata":{"annotations":{"security.training.example.invalid/config-revision":"unreviewed-v2"}}}}}'

kubectl --context "$CTX" -n drift-training rollout status \
  deployment/drift-demo --timeout=180s

kubectl --context "$CTX" -n drift-training get deployment drift-demo \
  -o jsonpath='{.spec.template.metadata.annotations.security\.training\.example\.invalid/config-revision}{"\n"}'
~~~

**Kỳ vọng:** Live template là `unreviewed-v2`, file `deployment.yaml` trên đĩa vẫn `reviewed-v1`. Do Pod template thay, controller có thể tạo Pod UID mới dù image/privileges không đổi. Đây là **drift có chủ ý trong lab**, không phải kỹ thuật tấn công hay security downgrade; dùng nó để thử cơ chế phát hiện.

### Bước 6. Positive drift detection và phân biệt exit code

~~~bash
# Diff so desired manifest với trạng thái API hiện tại,
# KHÔNG sửa object vì chỉ dry-run comparison.
if output="$(kubectl --context "$CTX" diff -f deployment.yaml 2>&1)"; then
  echo "FAIL: expected template drift was not observed" >&2
  exit 1
else
  code=$?
  printf '%s\n' "$output"
  if [ "$code" -eq 1 ] &&
     printf '%s\n' "$output" | grep -Fq 'config-revision'; then
    echo "PASS: live Deployment differs from reviewed template"
  else
    echo "FAIL: tool/RBAC/admission error is NOT a drift finding" >&2
    exit 1
  fi
fi
~~~

**Kỳ vọng:** `kubectl diff` trả exit `1` và hiển thị thay đổi ở annotation `config-revision`. Nếu code khác (ví dụ API không kết nối hoặc unauthorized) thì kết quả **FAIL/UNKNOWN**, không được tính là “drift detected”.

### Bước 7. Khôi phục baseline trên cluster lab

~~~bash
# Chỉ trong kind cluster đã xác nhận, không áp lên production.
kubectl --context "$CTX" apply -f deployment.yaml
kubectl --context "$CTX" -n drift-training rollout status \
  deployment/drift-demo --timeout=180s

kubectl --context "$CTX" -n drift-training get deployment drift-demo \
  -o jsonpath='{.spec.template.metadata.annotations.security\.training\.example\.invalid/config-revision}{"\n"}'

if kubectl --context "$CTX" diff -f deployment.yaml; then
  echo "PASS: live Deployment returned to reviewed baseline"
else
  code=$?
  echo "FAIL: baseline still differs or query failed (code $code)" >&2
  exit 1
fi

kubectl --context "$CTX" -n drift-training get pods \
  -l app=drift-demo -o json |
  jq -r '.items[].metadata.uid'
~~~

**Kỳ vọng:** `config-revision` trở về `reviewed-v1`, `kubectl diff` exit `0`. Có thể có thêm Pod revisions/UIDs do hai lần đổi template. Một lần `kubectl apply` trực tiếp ở đây chỉ để thực hành cơ chế; trên production nên đi qua **reviewed GitOps/CI flow** hoặc break-glass có audit và kiểm tác động.

### Bước 8. Negative security test — privileged Pod chỉ server-side dry-run

~~~bash
cat > forbidden.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: forbidden-privileged
  namespace: drift-training
spec:
  containers:
    - name: test
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        privileged: true
YAML

# Không bao giờ apply/create Pod này thật.
if output="$(kubectl --context "$CTX" create --dry-run=server \
    -f forbidden.yaml 2>&1)"; then
  echo "FAIL: privileged Pod unexpectedly accepted" >&2
  exit 1
else
  code=$?
  printf '%s\n' "$output"
  if printf '%s\n' "$output" | grep -Eq 'PodSecurity' &&
     printf '%s\n' "$output" | grep -Fq 'privileged'; then
    echo "PASS: restricted PSA rejects privileged Pod"
  else
    echo "FAIL: denial was not demonstrated; investigate code=$code" >&2
    exit 1
  fi
fi
~~~

**Kỳ vọng:** API server từ chối yêu cầu dry-run vì vi phạm Pod Security Restricted. Nếu chỉ thấy network/RBAC/yaml parsing error, **không** tính negative test PASS. Manifest bị từ chối **không trở thành Pod đang chạy**, nên không có container runtime log tương ứng; nếu muốn phát hiện attempt qua SIEM cần audit backend thực sự bật và thu đúng request.

### Bước 9. Events, Pod runtime và giới hạn bằng chứng

~~~bash
kubectl --context "$CTX" -n drift-training get events \
  --sort-by=.lastTimestamp
kubectl --context "$CTX" -n drift-training get pods -l app=drift-demo -o wide
kubectl --context "$CTX" -n drift-training get pods -l app=drift-demo \
  -o json | jq '[.items[] | {
      uid: .metadata.uid,
      node: .spec.nodeName,
      image: .spec.containers[0].image,
      imageID: (.status.containerStatuses[0].imageID // "not reported"),
      rootfsRO: .spec.containers[0].securityContext.readOnlyRootFilesystem,
      privileged: .spec.containers[0].securityContext.privileged
  }]'
~~~

**Kết luận có giới hạn:** Lab chứng minh desired/live drift, controller reconciliation bằng apply và admission deny. Nó **không** chứng minh: signer/provenance của image tag, actual host kernel integrity, Kubernetes API audit backend đã thu được các request, hoặc app không có runtime filesystem tampering. Events chỉ có TTL; không coi Events thay API audit.

### Bước 10. Cleanup đúng cluster và đúng scratch

~~~bash
kind delete cluster --name container-drift-lesson

printf 'Scratch: %s\n' "$LAB_DIR"
rm -f "$LAB_DIR/kind-config.yaml" "$LAB_DIR/namespace.yaml" \
      "$LAB_DIR/deployment.yaml" "$LAB_DIR/forbidden.yaml" \
      "$LAB_DIR/before-pod-uid.txt"
cd /tmp
rmdir "$LAB_DIR"
~~~

Không dùng `kubectl delete pods --all -A` hay `docker system prune`. **PASS lab C:** Baseline match, drift annotation phát hiện bằng exit `1`, baseline restore exit `0`, privileged dry-run bị từ chối vì PodSecurity, không tạo Pod nguy hiểm.

## 18. Lab D — read-only: kiểm drift bằng evidence ở cluster được cấp quyền

**Mục tiêu:** Ghi lại thông tin workload/Pod/runtime đã có quyền đọc, nhận diện nguồn baseline cần hỏi platform, xác định khoảng trống giữa API state với runtime state. Lab này **không sửa** Deployment, Pod, Node, admission, GitOps hoặc Secret.

**Điều kiện:** `kubectl`, `jq`, context và namespace đã được phê duyệt. Nếu bị RBAC deny, ghi **NOT VERIFIED**; không chuyển context hoặc xin cluster-admin chỉ để hoàn thành bài.

### Bước 1. Xác minh quyền và context

~~~bash
kubectl config current-context
NS="APPROVED_NAMESPACE"
DEPLOY="APPROVED_DEPLOYMENT"
POD="APPROVED_POD"

kubectl auth can-i get deployments -n "$NS"
kubectl auth can-i get pods -n "$NS"
kubectl auth can-i list events -n "$NS"
kubectl auth can-i get pods/log -n "$NS"
kubectl auth can-i get secrets -n "$NS"
kubectl auth can-i get nodes
~~~

`no` cho `get secrets` là điều bình thường theo least privilege. Không cố nâng quyền, không dùng `kubectl config view --raw` hoặc đọc service-account token.

### Bước 2. Đọc những security fields có chủ đích của Deployment

~~~bash
kubectl get deployment "$DEPLOY" -n "$NS" -o json |
  jq '{
    name: .metadata.name,
    namespace: .metadata.namespace,
    generation: .metadata.generation,
    observedGeneration: .status.observedGeneration,
    desiredImages: [
      .spec.template.spec.containers[] |
      {name, image, securityContext}
    ],
    serviceAccount: .spec.template.spec.serviceAccountName,
    automountToken: .spec.template.spec.automountServiceAccountToken,
    runtimeClass: .spec.template.spec.runtimeClassName,
    volumes: [
      .spec.template.spec.volumes[]? |
      {name, type: (keys - ["name"])}
    ]
  }'
~~~

Lệnh jq **chỉ xuất fields được chọn**, không in `env`, `envFrom`, `Secret.data` hoặc credentials. Tên volumes, image/namespace/SA vẫn là metadata nội bộ, cần quyền chia sẻ đúng. `observedGeneration` giúp biết controller đã quan sát generation mới hay chưa, **không** chứng minh image ký đúng hay workload an toàn.

### Bước 3. So controller desired với Pod đang chạy

~~~bash
kubectl get pod "$POD" -n "$NS" -o json |
  jq '{
    podUID: .metadata.uid,
    namespace: .metadata.namespace,
    name: .metadata.name,
    ownerReferences: .metadata.ownerReferences,
    node: .spec.nodeName,
    phase: .status.phase,
    podImages: [.spec.containers[] | {name, image}],
    containerStatuses: [
      .status.containerStatuses[]? |
      {name, image, imageID, restartCount, ready}
    ]
  }'

kubectl get events -n "$NS" --sort-by=.lastTimestamp
~~~

**Diễn giải:** PodSpec image và runtime-reported `imageID` có thể biểu diễn tag/digest/manifest khác nhau; phải so với release catalog và platform architecture. Khi Pod là revision cũ trong rollout, khác biệt với controller template có thể dự kiến. `ownerReferences`/ReplicaSet revision và Pod UID giúp tránh so nhầm đối tượng.

### Bước 4. Nếu được quyền node-scope, chỉ lấy metadata cần thiết

~~~bash
NODE="APPROVED_NODE"

kubectl get node "$NODE" -o json |
  jq '{
    name: .metadata.name,
    providerID: .spec.providerID,
    osImage: .status.nodeInfo.osImage,
    kernel: .status.nodeInfo.kernelVersion,
    kubelet: .status.nodeInfo.kubeletVersion,
    runtime: .status.nodeInfo.containerRuntimeVersion,
    conditions: [
      .status.conditions[]? |
      {type, status, reason}
    ]
  }'
~~~

**Giới hạn:** Node status chủ yếu do kubelet gửi, không là nguồn độc lập nếu nghi host compromise. Golden image/launch template/cloud IAM/attestation phải được platform/cloud owner cung cấp từ control plane đủ tin.

### Bước 5. Lập bảng coverage không đưa secrets vào báo cáo

| Câu hỏi điều tra | Dữ liệu nguồn | Kết luận cho phép |
| --- | --- | --- |
| Git desired spec/version nào? | Reviewed GitOps render + commit từ release owner | VERIFIED / NOT VERIFIED / UNKNOWN |
| API live controller có thay ngoài Git? | Sanitized field comparison + reconciliation status | MATCH / DRIFT / UNKNOWN |
| Ai yêu cầu đổi Deployment/RBAC/Secret? | Kubernetes API audit/CI approvals | KNOWN ACTOR / NO RECORD / UNKNOWN |
| Pod nào và Node nào nhận release? | Pod UID, ownerRef, imageID, Node | OBSERVED WITH LIMITATIONS |
| Overlay/files/volumes có đổi? | Runtime/FIM/storage sources | OBSERVED / NOT OBSERVED / NOT MONITORED |
| Runtime/node đã đổi so golden image? | Node image/cloud inventory/CRI health | VERIFIED / NOT VERIFIED / UNKNOWN |
| Audit/agent có hoạt động và retention? | Collector health + backend telemetry | HEALTHY / DEGRADED / UNKNOWN |
| Có quyền đọc logs/Secrets? | `kubectl auth can-i` + access owner | AUTHORIZED / NOT AUTHORIZED |

**PASS lab D:** Có bảng phân biệt API state và runtime/host evidence, không tự suy “không có drift” nếu không có telemetry, không xem raw Secret values, không tác động bất kỳ tài nguyên production.

## 19. Xác minh và ứng phó drift trong vòng đời cập nhật/khắc phục

### 19.1. Trước khi sửa một drift

1. **Dừng autopilot có chọn lọc** nếu remediation có thể xóa chứng cứ hoặc làm lan rộng lỗi; không tắt toàn bộ GitOps/audit vô thời hạn.
2. Thu state hiện hành và baseline có provenance, actor/change ticket, object UID/generation, Pod/Node/volume identities.
3. Xác định drift ở **Git/API** hay **runtime/host/storage**; mỗi loại yêu cầu cách điều tra khác nhau.
4. Phân tích tác động tới security, customers, PDB/capacity, data consistency và privileges.
5. Kiểm root of trust: nếu source Git/registry/CI bị chiếm, **không auto-sync** về một source đã nghi bị sửa.

### 19.2. Remediation lựa chọn theo tầng

| Tầng drift | Hướng khắc phục phổ biến | Điều phải kiểm |
| --- | --- | --- |
| Helm/Kustomize/Deployment ngoài Git | Review & merge desired config, GitOps sync hoặc approved rollback | Admission, rollout, image digest, user traffic |
| Image/OCI bytes ngoài release | Freeze release, verify signer, rebuild/pull approved digest, redeploy | CI/registry trust, vulnerable signatures, node placement |
| File/binary mới trong writable layer | Preserve evidence, isolate workload, replace from signed image | Node/SA/volume compromise, persistence |
| Secret/ConfigMap version | Approved rotate/reconcile + app reload/rollout khi cần | KSA/IAM, no raw secret in logs, active config |
| RBAC/PSA/NetworkPolicy downgrade | Immediate policy review, reinstate guardrail, audit actor | API audit, old resource exposure, existing Pods |
| Node/CRI/host drift | Quarantine/fence if suspected compromise; verified node rebuild | Golden image, kubelet identity, CSI/data safety |
| Monitoring/audit policy drift | Restore collection and policy, record blind window | Heartbeat, staging test, dropped logs |

**Không dùng “`kubectl exec` và sửa file tại chỗ” làm đường remediation chính**: Pod reschedule có thể làm mất sửa đổi, artifact signed không còn khớp, controller sẽ tạo lại trạng thái lỗi. Nếu sửa nóng được phê duyệt để containment, cần lập ticket, giữ evidence, rồi chuyển thành release immutable mới.

### 19.3. Xác minh sau sửa

Một remediation đã hoàn tất cần ít nhất:

- **Baseline:** Rendered desired + approved commit không đổi ngoài thay đổi được review.
- **API:** Controller/Pod/security fields đúng, API audit ghi thao tác theo policy, reconciliation healthy.
- **Runtime:** New Pod UID/imageID/Node trust tier khi cần, process/FS/volume behavior không còn IOC đã xác minh.
- **Identity/data:** Quyền và credentials đã được xét, không còn host mounts/network paths ngoài policy; data integrity giữ.
- **Chức năng:** App readiness, metrics/latency/error budget và storage/DB hoạt động đúng.
- **Observation:** Audit/FIM/host sensor/collector không mất dữ liệu sau rollout; có owner theo dõi.
- **Regression:** Positive/negative tests cho chính drift đã phát hiện và guardrails lân cận.

### 19.4. Không xóa drift evidence sau khi reconcile

Live object có thể quay lại baseline trong vài giây nhưng nguy cơ đã phát sinh trong khoảng đó. Bảo toàn API audit/change record, security telemetry và tình trạng của Pods từng tồn tại. Nếu credentials/data bị truy cập trong cửa sổ drift, **reconciliation không hoàn tác việc đã xảy ra**. Điều tra hậu sự cố cần timeline đầy đủ và mức tin cậy từng nguồn.

## 20. Runbook: phát hiện thay đổi bảo mật ngoài quy trình

### 20.1. Điều kiện kích hoạt

Runbook dùng khi có ít nhất một tín hiệu:

- Deployment/StatefulSet/DaemonSet template có `image`, `securityContext`, SA, mount hoặc policy khác approved Git release.
- Một Kubernetes API audit record cho thấy thao tác đổi RBAC, PSA label, admission policy, webhook, NetworkPolicy hoặc controller không gắn với change ticket.
- FIM/runtime agent báo executable/config mới tại đường lẽ ra immutable, shell/egress không thuộc workload profile.
- Container imageID/digest thực khác catalog hoặc registry tag bị retag bất thường.
- GitOps reconciliation suspended, webhook disabled, runtime sensor không còn gửi dữ liệu sau một thay đổi control-plane.

### 20.2. Sổ tay triage 10 bước

| Bước | Câu hỏi và hành động | Evidence cần lưu |
| --- | --- | --- |
| 1. Scope | Cluster/namespace/workload/Node/Pod UID nào? | Identifiers, timestamps UTC, owner |
| 2. Source | Alert từ GitOps diff, API audit, file sensor hay app log? | Provenance/collector/query, source health |
| 3. Baseline | Git commit/chart/version/OCI digest/policy nào được phê duyệt? | Release approval, artifact/signature references |
| 4. Compare | Field nào khác, có defaulting/sidecar/rollout hợp lệ không? | Sanitized desired/live/effective diff |
| 5. Actor | Ai đã yêu cầu API change, cron/operator/mutator nào liên quan? | AuditID/principal/verb/status, GitOps reconciliation history |
| 6. Risk | Có privileged, hostPath, SA escalation, exfil hoặc data-write risk không? | Threat model, affected trust boundaries |
| 7. Preserve | Có cần thu volatile file/process/Node evidence trước khi destroy? | Restricted evidence storage, chain of custody |
| 8. Contain | Hạn access/egress, revoke identity hoặc quarantine Node theo plan? | Incident commander approval + cloud/cluster control logs |
| 9. Restore | Reconcile Git/CI, rebuild signed image, replace Pod/Node, fix RBAC/volume | Approved change, rollout, verifier reports |
| 10. Validate | Source + live + runtime + IAM + data + SLO + monitoring có PASS? | Post-change diff, negative tests, incident sign-off |

Không tự động chạy các bước containment có tính phá hủy trên production. Nếu node host root bị nghi compromise, không tin chỉ một `kubectl get pod` hoặc telemetry của sensor cùng node để tuyên bố sạch.

### 20.3. Mẫu báo cáo drift có mức tin cậy

~~~text
Case ID: DRIFT-TRAINING-007
Severity / impact: ...
Owner / incident commander / reviewers: ...
Asset classification / trust tier: ...
Observed change:
  Cluster / namespace / resource kind-name-UID:
  Field path(s) / expected vs actual (no raw secrets):
  First seen / last seen UTC:
Baseline:
  Git commit + rendered manifest revision:
  Image digest/signature/provenance policy:
  Known admissible defaults/mutators:
Live evidence:
  API audit ID/principal/verb/status:
  Pod UID/container ID/Node:
  FIM/LSM/CRI/container log reference:
Change approval or exception ticket + TTL:
Conclusion:
  Observed / inferred / unknown:
  Data source gaps / clock skew / node trust:
Response:
  Containment / credentials / data integrity:
  Remediation Git/CI/Node/volume action:
Validation:
  Policy negative test / runtime check / SLO:
  Post-change sensor health and residual risk:
Case evidence location and access policy:
~~~

Các trường “not observed” hoặc “unknown” phải giữ nguyên khi không có dữ liệu; không tự điền PASS vì desired/live diff đã được sửa.

### 20.4. Quy trình khi phát hiện image tampering

1. Bảo toàn image digest và registry events; ghi Pod UID/Node/container imageID có thể xác minh.
2. Kiểm tag mutation, signer identity, CI provenance, SBOM/vulnerability policy và quyền registry push/retag.
3. Nếu nghi builder/key/registry compromise, freeze release và verify từ trust root độc lập.
4. Quarantine workload bị ảnh hưởng theo điều kiện impact; rà Secrets/SA/node data exfil.
5. Build/verify image mới từ source sạch, pin digest, ký/attest theo policy; deploy qua approved pipeline.
6. Kiểm live imageID/revision, admission, runtime FIM/egress, app data và monitoring; không coi một digest chỉ có cú pháp 64 hex là đã chứng thực.

### 20.5. Quy trình khi phát hiện file drift bất thường

1. Ghi đường file/mount source (overlay, tmpfs, emptyDir, PVC, hostPath), file hash/metadata khi hợp lệ và time window.
2. Xem process/UID/cgroup/Pod UID đã thay đổi, quyền runtime và network behavior; tránh thực thi file nghi độc hại.
3. Nếu process có quyền ghi tới shared PVC hoặc host mount, đánh giá ảnh hưởng rộng hơn Pod.
4. Preserve evidence theo IR plan; không tự xóa file trước khi điều tra nếu có thể làm mất forensic signals.
5. Rebuild container image từ nguồn verified, replace workload và credential khi cần; khôi phục dữ liệu theo owner/backup/CSI nếu file trên volume.
6. Kiểm sensor health/false negative và cập nhật FIM rules để không bỏ sót thực thi hoặc ghi qua mount khác.

## 21. Những bẫy chẩn đoán và phản ứng thường gặp

### 21.1. “Pod Running nên không drift”

Pod phase `Running` cho biết Pod đã bound tới Node và có container đang chạy/khởi tạo theo trạng thái Kubernetes. Nó không tự xác minh OCI signature, Git desired, process behavior, Pod IAM hay host integrity. Cần live spec, source/provenance và runtime evidence.

### 21.2. “Tag không đổi nên image không đổi”

Mutable tags có thể được resolve sang digest khác ở thời điểm pull. Ngược lại `imageID` có thể hiển thị per-platform manifest khác signed multi-platform index. Cần hiểu registry image index/manifest và verified release catalog.

### 21.3. “Một dòng Docker diff là proof of compromise”

Ứng dụng có thể ghi cache/temp/log bình thường. `docker diff` không ghi actor, không đủ temporal context, không thấy mounted volumes. Tìm process/mount/filename pattern, app design và independent evidence trước khi nâng severity.

### 21.4. “Docker diff trống chứng minh filesystem bất biến”

Không thấy tmpfs/volume writes, memory-only process behavior, network calls hoặc host-level tampering. Lab B là ví dụ: `/tmp` vẫn ghi được khi rootfs RO nhờ tmpfs nhưng file có thể không hiện trong layer diff.

### 21.5. “GitOps đã reconcile nên incident tự hết”

Live state có thể trở lại desired, nhưng attacker đã có thời gian đọc Secret, đổi RBAC hoặc gây exfiltration. API audit và runtime evidence có thể chứng minh window. Cần đánh giá impact, credential rotation và post-remediation trust.

### 21.6. “Cứ bỏ `managedFields` là đủ”

`managedFields` thường tạo noise khi diff toàn YAML, nhưng một số fields khác cũng default/injected. Ngược lại quá nhiều ignore rules có thể che image/security changes. Field manager string cũng không xác thực người sửa; xem API audit.

### 21.7. “SecurityContext tại Pod đủ nói effective permissions”

Một số field inheritance/override được áp ở container scope, nhiều field có Linux defaults, RuntimeClass/host policy có thể thay sandbox behavior. Kiểm effective PodSpec và telemetry node/runtime theo quyền, không lấy một boolean riêng làm bằng chứng tuyệt đối.

### 21.8. “Cập nhật ConfigMap thì mọi container đã đổi”

Env vars thường không update trong process cũ. Projected volumes có propagation delay và ứng dụng có thể không reload. `subPath` có thể không nhận update như volume projection bình thường. Cần kiểm source/version/app reload/rollout, không đọc Secret raw.

### 21.9. “Không có Events = không có change”

Kubernetes Events có TTL/aggregation, trong khi API audit theo backend/policy riêng. Nếu source mất, ghi coverage gap. Kết hợp API audit, Git history và controller logs thay vì đoán.

### 21.10. “Tắt sensor để giảm noise”

Một agent bị vô hiệu có thể khiến alert xuống 0 trong khi rủi ro tăng. Kiểm heartbeat, drop/ingest lag, policy drift, agent DaemonSet/Node coverage, rollback process. Notification silencing có TTL không được làm mất raw evidence.

### 21.11. “Đổi node/rollout restart tự xóa nguyên nhân”

Container mới dùng cùng vulnerable digest/config, hoặc chạy trên node đã compromised, có thể tiếp tục bị khai thác. Cần trust root, signer, Node image, IAM/data review và recovery checks trước khi mở traffic.

### 21.12. “Cứ tự `kubectl apply` sửa nhanh trên production”

Thay đổi trực tiếp có thể tạo drift mới, gây outage hoặc xóa dấu vết. Trong production phải dùng GitOps change approval/break-glass với audit, hiểu PDB/storage/data risks và có rollback verified safe.











## 22. Checklist nghiệm thu hệ thống phát hiện drift

| Nhóm kiểm soát | Câu hỏi kiểm chứng | Bằng chứng PASS |
| --- | --- | --- |
| Ownership | Mỗi baseline có app/platform/Security owner? | Danh mục, change approval |
| Trust root | Git/CI/registry/signing được bảo vệ? | Signature/provenance policy |
| Desired source | Manifest từ reviewed Git commit/chart/values nào? | Commit, rendered snapshot, release ticket |
| Scope | Có cluster/namespace/resource UID/trust tier? | Source inventory và ownership |
| Image identity | Dùng digest, không chỉ mutable tag? | Verified OCI index/platform digest |
| Source provenance | Signer identity/builder/source được kiểm? | Verification report/trust roots |
| SBOM/scans | Image/component policy có đáp ứng? | SBOM, vulnerability review |
| Defaulting/mutation | Checker hiểu API defaults và approved sidecars? | Canonicalization golden tests |
| Spec controls | So image, SA, securityContext, volumes, host access? | Field selection và test matrix |
| External policy | Theo dõi RBAC, PSA, admission, NetworkPolicy? | Approved state + API audit |
| Config update | Env/projection/subPath/CSI rotation được hiểu đúng? | Source-to-app test |
| Node trust | Golden image/kernel/CRI/kubelet/RuntimeClass baseline? | Platform inventory + Node audit |
| Effective runtime | UID/capabilities/seccomp/LSM có thể kiểm? | Runtime evidence được cấp quyền |
| Overlay FIM | Có rule cho executable/config nhạy cảm? | File-change positive/negative tests |
| Mounted data | PVC/tmpfs/CSI sources có telemetry phù hợp? | Mount coverage map |
| Process events | Unexpected process/egress được quan sát? | Runtime agent test |
| API audit | Resource/stage/actor/status và sink active? | Sanitized audit sample + source health |
| GitOps | Sync/out-of-sync/paused được giám sát? | Controller alerts và desired/live diff |
| Time/provenance | Event/ingest UTC, Pod UID/container ID/Node chính xác? | Correlation tests |
| Dedup/noise | Không nhầm defaults/temporary files thành incident? | Analyst disposition và FP tests |
| High-impact alarms | Một privileged/hostPath/SA escalation bị bắt? | Security regression tests |
| Missing data | Collector/audit health có alert riêng? | Heartbeat/drop/latency |
| Secrets and PII | Diff/logs không lộ raw token/env/body? | Redaction tests và RBAC review |
| Retention | Audit/history còn sau auto-reconcile? | Evidence storage/retention/ACL |
| Auto-remediation | Có review/rollback và giữ evidence? | GitOps/IR change procedure |
| Workload recovery | Verified image/Node/identity/data, không sửa overlay nóng? | Rebuild provenance, rollout validation |
| Production safety | Không chạy tests phá hủy trên production? | Sandbox review |
| Incident response | Alert có runbook, owner, severity/TTL exception? | Incident drill và case record |
| Post-change tests | Security/functional/operational PASS? | Diff, policy denial, SLO, sensor health |
| Coverage gaps | UNKNOWN có owner và follow-up? | Gap register + remediation |

**Điều kiện nghiệm thu:** Có **một thay đổi hợp lệ không gây alert sai**, **một drift bảo mật ngoài policy bị phát hiện**, **một thay đổi ngoài image layer được nhận diện là blind spot**, và **một remediation có kiểm chứng**. Không đánh đồng không có nguồn/permission với PASS.

### 22.1. Ma trận bằng chứng của bốn lab

| Lab | Positive test | Negative test | Giới hạn |
| --- | --- | --- | --- |
| A — JSON offline | Baseline/live match dù resourceVersion khác | Image/SA/security khác bị reject | Schema giả lập, không chứng thực Git |
| B — Docker layer/tmpfs | File overlay hiện trên `docker diff` | Không suy diff trống nghĩa không đổi | Không thấy volumes/actor |
| C — kind | Diff nhận patch và trở về match | PSA dry-run reject privileged | Không bật audit/SIEM, không ký image |
| D — read-only | Inventory spec/imageID/Node/RBAC scope | Không suy unknown là không drift | Không verify CI signer/cloud/host |

### 22.2. Phân quyền đối với evidence

App owner có thể xem app logs và release/Deployment diffs đã sanitize; platform/SRE được cấp quyền xử lý kubelet/CRI/Node; Security/IR xem API audit/runtime detections theo incident scope; supply-chain owner xác minh artifact chữ ký và provenance; data owner kiểm PVC/backups. **Không cấp mặc định quyền đọc raw Secrets, node credentials hoặc customer data chỉ vì cần xem drift.**

## 23. Câu hỏi tự đánh giá

### 23.1. Câu hỏi khái niệm

**Câu 1.** Configuration drift khác một thay đổi hợp lệ theo kế hoạch như thế nào?

**Câu 2.** Vì sao không so trực tiếp từng byte `kubectl get deployment -o yaml` với source Helm?

**Câu 3.** Một `resourceVersion` thay đổi có chứng minh `securityContext` đã đổi không?

**Câu 4.** `managedFields.manager` có phải danh tính người thật được xác thực không?

**Câu 5.** Git trỏ digest A, live Deployment trỏ digest B: thuộc tầng drift nào?

**Câu 6.** Image tag `api:stable` không đổi nhưng `imageID` ở Pod mới khác Pod cũ; tại sao?

**Câu 7.** OCI digest chứng minh điều gì, và vì sao còn cần chữ ký/provenance?

**Câu 8.** Image có SBOM scan PASS có chứng minh writable layer không có binary mới không?

**Câu 9.** `docker diff` báo `A /tmp/report.txt` đã đủ kết luận attacker không?

**Câu 10.** Vì sao `docker diff` có thể không thấy file được ghi trên tmpfs/PVC?

**Câu 11.** `readOnlyRootFilesystem: true` có chặn hoàn toàn file writes trong container không?

**Câu 12.** Khi ConfigMap được cập nhật, env var của process đang chạy có tự đổi không?

**Câu 13.** Projected ConfigMap volume đổi có chứng minh app đã reload không?

**Câu 14.** Tại sao `subPath` quan trọng khi theo dõi ConfigMap/Secret updates?

**Câu 15.** Kubernetes Event `Started` có ghi actor đã patch Deployment không?

**Câu 16.** Nếu GitOps tự sửa drift trong vài giây, điều tra còn cần nguồn nào?

**Câu 17.** Một sidecar được mutating webhook thêm vào có luôn là malicious drift không?

**Câu 18.** Làm sao tránh bỏ qua sidecar độc hại khi muốn giảm defaulting noise?

**Câu 19.** Pod `Ready` chứng minh image signer và Node kernel trusted chưa?

**Câu 20.** Runtime agent báo shell process ngoài baseline: cần xem gì trước khi kết luận compromise?

**Câu 21.** File executable mới ở `/app` trong web container khác gì cache file ở `/tmp` về mức ưu tiên điều tra?

**Câu 22.** API audit `ResponseComplete` trả `403` chứng minh điều gì, không chứng minh điều gì?

**Câu 23.** Namespace PSA `enforce` từ restricted xuống privileged, số violations giảm: bảo mật có tốt hơn không?

**Câu 24.** Vì sao GitOps reconcile không thay admission và runtime FIM?

**Câu 25.** Log agent bị disable, detector không có finding: trạng thái nên ghi MATCH hay UNKNOWN?

**Câu 26.** Vì sao `apk add` hoặc chỉnh file trong Pod không phải remediation bền vững?

**Câu 27.** Nếu node root/CRI bị nghi compromised, redeploy image trên node đó đủ không?

**Câu 28.** Trong Lab A, vì sao live-match có resourceVersion khác vẫn PASS?

**Câu 29.** Trong Lab C, `kubectl diff` exit `0`, `1` và `>1` nghĩa là gì?

**Câu 30.** Vì sao PSA dry-run deny trong kind không chứng minh SIEM đã nhận audit alert?

**Câu 31.** Cách quản lý ngoại lệ drift tạm thời mà không tạo wildcard suppression?

**Câu 32.** Deployment đã trở về desired state: tại sao vẫn cần kiểm credentials/data trong cửa sổ drift?

### 23.2. Đáp án gợi ý

1. Drift là sai khác so với baseline đã quản trị/approval; thay đổi hợp lệ có commit/ticket/version và đạt policy.
2. API defaulting/status/UID/managedFields, admission mutation và controller revisions làm raw YAML khác nhau; cần render/normalize và so trường có semantics.
3. **Không.** ResourceVersion thay có thể vì nhiều updates; phải xem field diff và API audit.
4. **Không.** Field manager là hint/ownership, không bảo đảm authenticated human identity; xem API audit.
5. **Desired-vs-live API spec drift**, trừ khi đang ở rollout/approval đúng phiên bản và window.
6. Tag mutable có thể retag/pull digest khác; cũng cần phân biệt image index và per-platform manifest digest.
7. Digest định danh nội dung OCI artifact; không nói ai tạo, builder có bị chiếm hay code có malware không.
8. **Không.** SBOM image gốc không tự thấy file process thêm vào writable layer/volume sau deploy.
9. **Không.** Đó là một file addition; cần path, process, mount, timestamp và app expectation.
10. `docker diff` chủ yếu nhìn writable image layer, không theo nội dung mounted volume/tmpfs như FIM riêng.
11. **Không.** Tmpfs/emptyDir/PVC có thể writable; network/data access vẫn tồn tại.
12. Thông thường **không**; env được gán khi process start, cần reload/restart/rollout nếu app dựa vào env.
13. **Không.** File projected volume có thể được cập nhật trễ và app phải đọc lại/reload.
14. Mount qua subPath thường không nhận dynamic updates như projected volume bình thường.
15. **Không.** Event nói lifecycle; API audit/GitOps mới giúp truy nguyên actor/thay đổi.
16. API audit và GitOps reconcile history, controller logs, runtime/host telemetry; giữ evidence theo retention.
17. Không nếu webhook được phê duyệt và đúng security policy; vẫn phải kiểm injected image/privileges.
18. Có allowlist mutator/version/fields rõ; không bỏ qua toàn bộ injected containers; verify image digest/security.
19. **Chưa.** Ready là trạng thái vận hành; signature/Node trust cần bằng chứng từ nguồn độc lập.
20. Process tree/UID/executable, Pod UID/Node, workload class, approved debug activity, API audit và egress.
21. Executable xuất hiện ở đường lẽ ra immutable cần ưu tiên điều tra hơn file temp/cache dự kiến; cả hai cần context.
22. Request đó bị API từ chối theo status; không chứng minh credential không lộ hoặc requests khác cũng bị chặn.
23. **Không.** Enforcement yếu đi có thể cho phép Pods nguy hiểm, khiến denied count giảm vì policy không còn chặn.
24. GitOps so managed API desired/live; admission chặn requests vi phạm; FIM/runtime thấy file/process ngoài API.
25. **UNKNOWN/COVERAGE GAP**. Sensor im lặng không chứng minh workload không thay đổi.
26. Sửa trong writable layer mất khi Pod bị thay và không có signed build/provenance; cần rebuild và rollout.
27. **Không.** Host có thể thao túng Pod/runtime; cần quarantine/fence, credential review và node rebuild từ nguồn verified.
28. `resourceVersion` là metadata không thuộc security baseline của lab; image/SA/security không đổi.
29. `0` không thấy diff, `1` có diff, `>1` là lỗi; không gọi API error là drift detection PASS.
30. Dry-run chứng minh admission reject trên **cluster kind**, không chứng minh audit backend/SIEM được bật và đã thấy event.
31. Chỉ rõ actor/namespace/resource/action/owner/ticket/TTL, suppression hit count và positive regression tests.
32. Drift có thể đã cho truy cập Secret, host hoặc dữ liệu trước khi được reconcile; phải đánh giá hậu quả/rotate credentials.

## 24. Bài tập tình huống tổng hợp — drift có thật hay do rollout?

### 24.1. Dữ liệu đầu vào giả lập

Một đội vận hành ứng dụng `payments-api` trên cluster nhiều tenant. Tất cả tên/digest/principal/thời gian sau đều **giả lập**.

~~~text
10:00:00Z Git revision reviewed-v15:
             image=payments@sha256:AAAA (approved digest)
             readOnlyRootFilesystem=true
             ServiceAccount=payments-minimal
             automountServiceAccountToken=false

10:01:00Z CI: rollout reviewed-v15 succeeded, GitOps status Synced
10:02:00Z API audit: user ci-release PATCH Deployment -> 200
10:02:10Z Kubernetes Event: Pod Scheduled, image pulling
10:02:30Z Pod imageID reported platform manifest digest matching release

10:03:00Z API audit: user operator@example.invalid PATCH Deployment -> 200
10:03:10Z Live Pod template: readOnlyRootFilesystem=false
10:03:20Z GitOps: OutOfSync / auto-sync temporarily suspended
10:03:40Z Pod old revision Running, new revision starting

10:04:00Z Runtime FIM: executable file appeared in /tmp on new Pod
10:04:10Z Host process sensor: unexpected shell process observed
10:04:20Z Application log: 200 OK for health endpoint

10:05:00Z API audit: another SA requested GET Secret -> 403
10:06:00Z Kubernetes Events no longer show the earlier Scheduled record
10:07:00Z Log collector: one Node has 9-minute ingestion lag

10:08:00Z GitOps controller resumes and restores readOnlyRootFilesystem=true
10:09:00Z Dashboard: live diff no longer reports drift
~~~

### 24.2. Nhiệm vụ phân tích

1. Điền các **nguồn**: Git/CI, API audit, Kubernetes Events, Pod/container status, FIM/host sensor, app logs, GitOps controller, log pipeline.
2. Những thông tin nào là **observed**, **inferred** và **unknown**? Sự trùng thời gian giữa PATCH và shell đã chứng minh cùng actor chưa?
3. Nguyên nhân nào có thể là **expected rollout**? Những sự kiện nào cần đánh giá security dù ứng dụng có HTTP 200?
4. Mốc drift bắt đầu/kết thúc có chắc là 10:03–10:08 không khi có 9 phút ingestion lag?
5. `imageID` khớp approved digest có giúp gì? Nó có chứng minh writable layer và ServiceAccount không bị lạm dụng không?
6. Có cần so sánh hai Pod revisions riêng không? Vì sao?
7. Trong khi GitOps đang suspended, cần kiểm ai có quyền và ticket thay đổi không?
8. Vì sao một `GET Secret→403` không loại trừ token compromise và cũng không đủ quy kết tác nhân gây shell?
9. Khi live diff về 0 sau reconcile, evidence nào vẫn phải bảo toàn?
10. Đề xuất immediate containment, remediation và kiểm tra sau khắc phục mà **không tự xóa Pod/node production**.

### 24.3. Gợi ý phân loại bằng chứng

| Evidence | Điều thực sự biết | Chưa thể suy |
| --- | --- | --- |
| Reviewed Git image/policy | Desired release được duyệt tại 10:00 | Builder/CI luôn sạch nếu trust root chưa được kiểm |
| CI rollout success | Controller đã triển khai tới mức đạt tiêu chí CI/rollout | Không có runtime exploit |
| API audit PATCH 200 | API nhận patch thành công của principal đó | Principal có phải người điều khiển credential? |
| Live rootfs false | Security field thực sự yếu hơn desired tại một thời điểm | Ai tạo shell process? |
| GitOps suspended | Reconciliation không đang tự sửa theo kỳ vọng | Suspended do approved maintenance hay tampering? |
| FIM executable in /tmp | Một file executable mới được quan sát | File tự nó là malware? |
| Host shell process | Process hoạt động ngoài expected profile | Cùng actor với API PATCH? |
| App health HTTP 200 | Health route thành công ở một thời điểm | Container/Node/security trust sạch |
| Secret GET 403 | Một request cụ thể bị API từ chối | Không còn credential abuse khác |
| Events biến mất | Không tìm thấy trong cửa sổ kiểm | Sự kiện chưa từng xảy ra |
| Node ingestion lag | Có khoảng trống hoặc độ trễ bằng chứng | Không có activity trong khoảng đó |
| GitOps restored field | Live template quay về baseline | Data/credential/exfil không bị ảnh hưởng |

### 24.4. Hướng xử lý tham khảo

**Mở incident điều tra mức phù hợp:** Bảo toàn Git/CI revision, auditIDs/response, controller history, old/new Pod UIDs, `imageID`, Node mapping, runtime FIM/process evidence và collector gap. Tìm ticket/owner của PATCH/suspend. Nếu có nguy cơ active compromise, incident commander cân nhắc hạn traffic/egress, IAM rotation, quarantine phạm vi Pod/Node theo runbook; không dùng `kubectl delete pods --all` làm phản ứng mặc định.

**Khắc phục cấu hình:** Xác minh source Git/CI/signer; đưa `readOnlyRootFilesystem`, SA, policy và image digest về approved state qua GitOps. Kiểm controller revisions và Pods cũ/mới; thay workload từ signed image nếu có bằng chứng tampering, đánh giá files/volumes/data. Nếu Node bị nghi compromised, nâng scope sang Node/cloud trust, không chỉ Pod.

**Kiểm sau:** Negative admission test (trong sandbox), live-to-Git comparison, FIM/host sensor heartbeat, audit backend, SLO, egress/Secret access và residual risk. **Không** đóng incident chỉ vì live diff bằng 0 tại 10:09.

### 24.5. Bản ghi quyết định mẫu

~~~text
CASE_ID: DRIFT-SIM-007
SOURCE_STATE: approved Git revision reviewed-v15
LIVE_DRIFT: readOnlyRootFilesystem true -> false
OBSERVED_API_ACTOR: operator@example.invalid (audit identity)
CHANGE_APPROVAL: UNKNOWN, must verify
RUNTIME_ANOMALY: new /tmp executable + unexpected shell
CAUSAL_LINK: NOT PROVEN
SECRET_REQUEST: one 403; credential status UNKNOWN
NODE_LOG_COVERAGE: DEGRADED (9 minute lag)
CURRENT_TEMPLATE_STATE: reconciled to baseline
SECURITY_RECOVERY: NOT YET VERIFIED
DATA/IDENTITY_IMPACT: UNKNOWN
NEXT_OWNER: Security incident commander + App/Platform/IAM
REQUIRED_NEXT_ACTIONS:
  preserve evidence; check approvals and source integrity;
  assess process/network/identity/data access;
  verify trusted remediation and monitoring coverage;
  document residual risk before closure.
~~~

**Tiêu chí PASS tình huống:** Người học không lẫn API audit, Events và runtime logs; không quy kết kẻ tấn công chỉ từ một username hoặc timestamp; không xem GitOps auto-reconcile là tự xóa tác động; nêu đủ điều kiện cần có trước khi đóng incident.

## 25. Tài liệu tham khảo và hướng học tiếp

### Kubernetes — cấu hình, bảo mật và audit

- [Kubernetes — Declarative Management of Kubernetes Objects](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/declarative-config/): desired state, apply và lưu lịch sử cấu hình.
- [Kubernetes — Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/): field ownership, managedFields, conflicts và các giới hạn.
- [Kubernetes — kubectl diff](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_diff/): so desired với live dùng dry-run, exit code và flags.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): Pod templates, ReplicaSets, revisions, rollout và availability.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): tags, digests, pull policies và runtime image references.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): UID/GID, Linux capabilities, seccomp, read-only rootfs.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted, privileged/hostPath và security policies.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): enforce/warn/audit levels và namespace labels.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): API audit policy levels/stages, actor/verb/resource và backends.
- [Kubernetes — Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/): stdout/stderr, CRI logs, node/runtime logging và rotation.
- [Kubernetes — ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/): ConfigMap propagation, env/volume consumption và limitations.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): Secret volume/env usage, changes và lifecycle.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): scope/semantics và phụ thuộc CNI enforcement.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): permissions và nguồn rủi ro privilege drift.
- [Kubernetes — Nodes](https://kubernetes.io/docs/concepts/architecture/nodes/): Node objects, kubelet/conditions và giới hạn của Node Ready.
- [Kubernetes — Runtime Class](https://kubernetes.io/docs/concepts/containers/runtime-class/): runtime selection, handler và scheduling.

### Docker, OCI, GitOps và runtime monitoring

- [Docker — docker container diff](https://docs.docker.com/reference/cli/docker/container/diff/): changed paths trong container writable layer, các giới hạn.
- [Docker — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): container config, runtime state và mounts.
- [Docker — Storage overview](https://docs.docker.com/engine/storage/): writable layer, volumes, bind mounts và tmpfs.
- [Docker — Run containers](https://docs.docker.com/engine/containers/run/): `--read-only`, `--tmpfs`, user/capabilities và limits.
- [Open Container Initiative — Image Specification](https://github.com/opencontainers/image-spec): manifests, image index, content-addressed digests.
- [Sigstore — Cosign Verification](https://docs.sigstore.dev/cosign/verifying/verify/): chữ ký OCI artifacts, certificate identities và trust policy.
- [SLSA — Supply-chain Security](https://slsa.dev/spec/): build provenance và threat model của artifact.
- [OpenGitOps — Principles](https://opengitops.dev/): declarative, versioned, immutable desired state và reconciliation.
- [Argo CD — Documentation](https://argo-cd.readthedocs.io/): application sync/drift và diff customization.
- [Flux — Documentation](https://fluxcd.io/flux/): Kubernetes reconciliation và alerting của GitOps.
- [Falco — Runtime Security Rules](https://falco.org/docs/): process/file/syscall detections theo runtime context.
- [Tetragon — Documentation](https://tetragon.io/docs/): eBPF runtime observability/policy, cần kiểm hỗ trợ của node/kernel.
- [kind — Quick Start](https://kind.sigs.k8s.io/docs/user/quick-start/): local Kubernetes clusters, create/delete an toàn.
- [jq — Manual](https://jqlang.org/manual/): parse/filter/compare JSON trong lab offline.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): logging fields, sanitization, dữ liệu không nên lưu và bảo vệ evidence.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): bảo mật image, registry, orchestrator, host và runtime.
- [NIST SP 800-61 Rev. 3 — Incident Response Recommendations](https://csrc.nist.gov/pubs/sp/800/61/r3/final): điều tra, ứng phó, phục hồi và cải tiến sau sự cố.

**Cách dùng tài liệu:** Đối chiếu **phiên bản Kubernetes, Docker/containerd/CRI, runtime sandbox, GitOps controller, cloud provider và log collector** trước khi áp ví dụ. Các cấu hình admission, FIM/eBPF coverage, Pod volume propagation, image manifest/index và API audit backend phụ thuộc triển khai. Bài học mô tả nguyên tắc và các lab trên sandbox; nó không tự chứng nhận một môi trường production đã đáp ứng security policy.

### Hướng tiếp nối trong module

- **Image/SBOM/remediation:** Tái build, ký và pin digest thay vì vá file trực tiếp trong writable layer.
- **Secrets và workload identity:** Xác minh token/Secret versions, hạn RBAC/IAM, không đưa dữ liệu mật vào diff.
- **Pod/Runtime security:** Dùng PSA, seccomp, Linux capabilities, sandbox/node policies làm hard gates.
- **Runtime monitoring:** Theo dõi process/file/network changes cùng coverage/false positives.
- **Incident response:** Preserve evidence, tìm actor và phạm vi, rotate credentials, rebuild workload/node từ nguồn đã được kiểm.

---

**Điểm cốt lõi:** Phát hiện cấu hình trôi lệch không chỉ là chạy một lệnh diff. Cần **baseline có nguồn tin cậy**, so đúng tầng **Git/rendered manifest → API/admission/controller → runtime/image/volumes/host**, hiểu **defaulting và thay đổi hợp lệ**, đồng thời gắn mọi finding với **Pod UID, image digest, audit actor, sensor provenance và cửa sổ thời gian**. `docker diff` chỉ quan sát một phần writable layer; GitOps có thể sửa live spec nhưng không xóa được tác động từng xảy ra; audit/runtime sensors cũng có khoảng mù. Khi có drift an ninh, **giữ bằng chứng, đánh giá phạm vi, khắc phục qua nguồn đã kiểm chứng và xác minh lại cả security, chức năng lẫn monitoring**. Một trạng thái `Running`, `Synced` hoặc dashboard “0 alerts” **không tự là bằng chứng hệ thống đã an toàn**.



