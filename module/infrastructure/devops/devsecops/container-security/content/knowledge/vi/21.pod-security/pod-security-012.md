# Rà soát toàn bộ Pod template trước khi triển khai

> **Module:** `DEVSECOPS_CONTAINER_SECURITY`  
> **Chương:** Bảo vệ Pod  
> **Trọng tâm:** Kiểm tra **toàn bộ Pod template thực sự được triển khai**, không chỉ container ứng dụng chính: image, danh tính, quyền Linux, network, secrets, volume, runtime, scheduling, tài nguyên, admission và bằng chứng sau rollout.

## 1. Mục tiêu học tập và tình huống thực tế

Sau bài học, người học có thể:

1. Xác định chính xác vị trí `PodSpec`/`PodTemplateSpec` trong Deployment, StatefulSet, DaemonSet, ReplicaSet, Job, CronJob và Pod đơn lẻ.
2. Phân biệt **manifest nguồn**, manifest sau Helm/Kustomize, cấu hình API server chấp nhận, template của controller, và Pod thực tế sau mutation.
3. Kiểm kê không bỏ sót các loại container: `containers`, `initContainers` (bao gồm sidecar theo cơ chế restartable init container khi được hỗ trợ) và `ephemeralContainers` được thêm để debug.
4. Đánh giá image digest, provenance, SBOM/vulnerabilities, đặc quyền Linux, `securityContext`, `ServiceAccount`, RBAC/IAM, secrets, `hostPath`, network, CNI, CSI và tài nguyên.
5. Thực hiện các phép kiểm an toàn: static review, Helm/Kustomize render, `kubectl --dry-run=server`, audit chỉ đọc và negative admission tests trên cluster lab.
6. Giải thích ranh giới giữa **Pod Security Standards/Admission**, policy engine bổ sung, CI gate và xác minh thực thi ở runtime.
7. Tạo một **phiếu review có người chịu trách nhiệm, phát hiện, bằng chứng, quyết định BLOCK/APPROVE/EXCEPTION và kế hoạch rollback**.

**Tình huống:** một Deployment `payments-api` được kiểm tra bằng mắt: image đã ký, container chính chạy UID không phải root, root filesystem chỉ đọc, không mount dữ liệu host. Sau khi triển khai, một sidecar được thêm bằng Helm values chạy privileged và mount runtime socket; đồng thời ServiceAccount tự động có token với quyền Kubernetes API không cần thiết. Nhóm chỉ kiểm tra tệp Deployment gốc trong repository, bỏ qua template sau render và Pod thực đã được tạo.

Sự cố không nhất thiết nằm ở image hay Kubernetes kernel: **phạm vi review bị thiếu**. Một workload an toàn trên giấy vẫn có thể không an toàn sau template expansion, mutation, hoặc khi một container khác trong cùng Pod có quyền rộng. Quy trình trong bài là một cổng kiểm soát DevSecOps trước khi phát hành, tiếp nối build image, CVE/SBOM, secrets, registry, Linux privileges, Kubernetes isolation và runtime monitoring.

**Nguyên tắc:** **review đúng toàn bộ template, đúng thời điểm, đúng phạm vi, rồi xác minh trạng thái thực.** Một kết quả `kubectl apply` thành công không tự chứng minh workload đáp ứng tất cả yêu cầu bảo mật.

## 2. Pod template nằm ở đâu? Không chỉ là `spec.containers`

### 2.1. Vị trí theo workload resource

| Kubernetes resource | Vị trí PodSpec chứa các containers/volumes/securityContext | Điều phải review |
|---|---|---|
| `Pod` | `.spec` | Pod đang khai báo trực tiếp |
| `Deployment` | `.spec.template.spec` | Mọi Pod được ReplicaSet mới tạo |
| `ReplicaSet` | `.spec.template.spec` | Bản sao Pod do ReplicaSet quản |
| `StatefulSet` | `.spec.template.spec` | Pod ổn định tên/danh tính; liên hệ volumeClaimTemplates |
| `DaemonSet` | `.spec.template.spec` | Pod trên các node phù hợp, thường nhạy cảm quyền node |
| `Job` | `.spec.template.spec` | Pod chạy batch, service account và cleanup |
| `CronJob` | `.spec.jobTemplate.spec.template.spec` | Pod được tạo gián tiếp qua Job mỗi lần schedule |
| `ReplicationController` | `.spec.template.spec` | Loại controller cũ nhưng vẫn có thể gặp |
| `PodTemplate` object | `.template.spec` | Pod template được lưu làm object; không tự tạo Pod |

Các tài nguyên bổ sung như custom workload operators/CRDs có thể quản lý Pod template tại **đường dẫn riêng do CRD định nghĩa**. Không đoán theo tên trường: đọc schema và **Pod thực tế** do operator tạo theo phạm vi được phép.

### 2.2. Đừng nhầm ba loại labels/selector

Với Deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
  labels:
    department: finance            # Nhãn của Deployment object
spec:
  replicas: 2
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api                    # Nhãn của Pod mới
        security-zone: payments
    spec:
      containers:
        - name: api
          image: registry.example.invalid/api@sha256:<approved-digest>
```

**Các labels quan trọng cho network/observability/admission là labels thực trên Pod**, thường bắt đầu từ `spec.template.metadata.labels` và có thể bị mutating admission điều chỉnh. Nhãn `metadata.labels` của Deployment **không tự truyền** thành Pod labels. Các selector của Service/NetworkPolicy phải khớp đúng Pod labels và namespace; nếu không, Pod có thể không nhận được Service traffic hoặc không bị policy đang kỳ vọng chọn.

### 2.3. Ba nhóm container phải kiểm tra

- **Regular containers:** nằm trong `spec.containers[]`; gồm app, proxy sidecar kiểu thông thường, exporter, log agent.
- **Init containers:** nằm trong `spec.initContainers[]`; chạy trước app, có thể thao tác trên volume chung. Kubernetes có cơ chế **restartable init containers** sử dụng `restartPolicy: Always` trên init container khi phiên bản/cluster hỗ trợ, thường dùng làm sidecar. Không bỏ qua chỉ vì chúng ở mảng init.
- **Ephemeral containers:** được thêm **vào một Pod đang tồn tại** qua API subresource phục vụ debug; không phải thành phần thường khai báo trực tiếp trong Deployment template. Cần kiểm quyền RBAC `pods/ephemeralcontainers`, chính sách debug, audit và ảnh hưởng bảo mật sau khi phát hành.

**Lưu ý:** không phải mọi Pod hỗ trợ/chạy mọi loại container theo một cách giống nhau; ephemeral debug containers có giới hạn field riêng và không nên bị nhầm với init/regular container.

### 2.4. Một template có thể thay đổi mà không thay source Deployment

Có thể do:

- Helm template mở sidecar khi bật flag trong `values-production.yaml`.
- Kustomize overlays thêm `volumeMounts` hoặc `securityContext` khác base.
- Operator hoặc custom controller sinh Pod từ CRD riêng.
- Mutating admission webhook thêm proxy sidecar, env, volume hoặc sửa default.
- Controller cập nhật template do rollout hoặc GitOps drift.
- Một ephemeral container được tạo trực tiếp cho Pod để debug.

Vì vậy, review **ít nhất** ba hiện vật: **(A) source + values/overlays**, **(B) rendered manifest trước gửi API**, **(C) effective PodSpec/Pod status sau tạo**. Duyệt A mà bỏ B/C tạo control gap.

## 3. Luồng review từ Git đến tiến trình đang chạy

```mermaid
flowchart TD
    S["Source: Helm chart / Kustomize / raw YAML"] --> R["Render đúng values và overlays môi trường"]
    R --> V["Static review: all Pod templates"]
    V --> A["Server-side dry-run / admission preview"]
    A --> D{"Policy + security gates đạt?"}
    D -- "Không" --> F["BLOCK hoặc exception có phê duyệt"]
    D -- "Có" --> C["Release đã ký + deploy được kiểm soát"]
    C --> P["Pod được tạo; mutating admission + scheduling"]
    P --> K["Kubelet / CRI / runtime thực thi"]
    K --> E["Runtime verification: imageID, UID, mounts, network, logs"]
    E --> M["Continuous monitoring / drift detection"]
```

### 3.1. Các mốc bằng chứng

| Mốc | Nội dung | Chưa chứng minh |
|---|---|---|
| Git source | Template và values theo commit/tag | Bản render cuối giống source? |
| Render | YAML đầy đủ mà pipeline dự định áp dụng | API server cho phép? webhook mutation? |
| Static test | Regex/schema/OPA/Conftest/Kyverno CLI tùy hệ thống | Chính sách admission có thực sự enforce? |
| Server-side dry-run | API validation và admission hỗ trợ dry-run ở thời điểm kiểm tra | Controller tạo Pod sau đó chắc chắn qua mọi rule? |
| Admission Pod thực | Pod đã được API nhận/điều chỉnh theo admission | Kernel/CNI/CSI đã thực thi chính sách? |
| Runtime evidence | Container imageID, process UID/GID, mount flags, network flows | Cấu hình không drift sau kiểm tra? |
| Audit/monitoring | Theo dõi thay đổi và ngoại lệ | Không có sự cố nếu không có alert? |

Một điểm tinh tế: chạy `kubectl apply --dry-run=server` trên **Deployment hoặc CronJob** có thể kiểm tra object controller mà **không tạo các Pod con**. Kubernetes Pod Security Admission có thể phát cảnh báo trên workload templates nhưng **không nên coi dry-run của controller là bảo đảm Pod sau này sẽ được chấp thuận**. Test riêng PodSpec đại diện trong cluster lab hoặc quan sát controller tạo Pod qua admission policy được cấu hình phù hợp.

### 3.2. Nguyên tắc duyệt theo environment

- Dùng **đúng values/overlays** của production, không chỉ values mặc định dành cho local.
- Kiểm tra chart dependencies, image overrides, secret reference và runtime configuration.
- So sánh manifest render giữa staging và production; đánh giá khác biệt về privileges, ServiceAccount, hostPath, egress.
- Lưu hash/release provenance của rendered manifest trong pipeline nếu hệ thống hỗ trợ.
- Tách quyền người render, người approve, người publish image và người deploy; không đưa production credentials vào bài lab.
- Nếu API admission hoặc signer service gặp lỗi, quyết định fail-open/fail-closed phải theo chính sách và risk owner, không phỏng đoán.

## 4. Checklist image, registry và chuỗi cung ứng

### 4.1. Image reference

| Câu hỏi | Kiểm soát |
|---|---|
| Image đến từ registry nào? | Registry allowlist theo tổ chức, TLS trust |
| Có dùng tag mutable như `latest` không? | Ưu tiên pin digest đã được duyệt |
| Có dùng image với `sha256:<digest>` không? | Đối chiếu digest, platform architecture, release attestation |
| Có ký image và xác minh signer/issuer không? | CI/admission verification có policy riêng |
| SBOM và CVE gate có PASS không? | Scanner + risk assessment; không chỉ build thành công |
| Image có bí mật, SSH key hoặc package dư thừa không? | Secret scan, Dockerfile review, image content |
| Registry pull credentials được cấp thế nào? | Scoped imagePullSecrets hoặc node identity theo platform |

Ví dụ cách pin:

```yaml
containers:
  - name: api
    image: registry.example.invalid/payments/api@sha256:<64-hex-digest-approved>
    imagePullPolicy: IfNotPresent
```

Đây là **placeholder**, không phải image hợp lệ để chạy ngay. `imagePullPolicy: Always` không thay yêu cầu digest pin: với tag có thể đổi, mỗi lần pull vẫn có thể trỏ tới nội dung khác. `IfNotPresent` với digest và admission verification phải được đánh giá trong toàn bộ release policy; dữ liệu có cache sẵn không tự chứng minh nguồn đáng tin.

### 4.2. Không nhầm ba hình thức xác minh

1. **Scan/SBOM:** biết thành phần và lỗ hổng có thể có, tùy phạm vi/độ mới của scan.
2. **Signature/provenance:** xác định artifact gắn với signer/build identity/chuỗi phát hành được phê duyệt.
3. **Runtime permissions:** Pod có được cấp privileged, hostPath, ServiceAccount/IAM hoặc mạng nguy hiểm không.

Một image có chữ ký hợp lệ vẫn có thể chạy như root với `privileged: true` nếu policy cho phép. Ngược lại, Pod Restricted không bảo đảm image sạch hoặc build provenance tốt.

### 4.3. Tách trách nhiệm

- **App/Release:** chọn image, vá dependencies, tạo SBOM/provenance, đăng ký signer phù hợp.
- **Registry/Platform:** bảo vệ registry, pull auth, retention, audit và tích hợp admission.
- **Security/IAM:** chính sách signer trust, CVE exception và ngưỡng release.
- **SRE:** rollout theo digest, so sánh Pod `imageID` với release record, rollback được phép.

## 5. Danh tính Pod: ServiceAccount, RBAC, cloud IAM và imagePullSecrets

### 5.1. ServiceAccount không phải Linux UID

```yaml
spec:
  serviceAccountName: api-reader
  automountServiceAccountToken: false
```

- `serviceAccountName` chọn danh tính Kubernetes workload; RBAC gắn tới ServiceAccount khi gọi Kubernetes API.
- `automountServiceAccountToken: false` tránh tự động mount token Kubernetes API vào Pod khi app không cần. Nó không tước quyền RBAC khỏi ServiceAccount trong cluster và **không trực tiếp tắt cloud workload identity** của provider.
- UID/GID do `securityContext` quyết định và kernel thực thi, **khác** ServiceAccount RBAC.
- Cloud workload identity (ví dụ federation/role gắn ServiceAccount) được xác lập qua cơ chế provider/platform riêng và IAM trust policy.

### 5.2. Câu hỏi review về token và quyền

1. Ứng dụng có thật sự gọi Kubernetes API không? Nếu có, cần những verbs/resources/namespaces nào?
2. Dùng ServiceAccount riêng hay vô tình dùng `default`?
3. Có RoleBinding/ClusterRoleBinding rộng như `cluster-admin`, `secrets list/watch` hoặc `pods/exec` không?
4. Có tự mount token vào mọi container dù chỉ một sidecar cần không? Một số projected volumes có thể được thêm qua mutation; kiểm Pod thực.
5. Token có audience/expiration phù hợp nếu dùng projected serviceAccountToken? Rotation và revocation được theo dõi thế nào?
6. Workload cloud IAM role có quyền rộng hơn nhu cầu? Node role và workload role có bị trộn không?
7. `imagePullSecrets` có được tạo và giới hạn ở namespace, không chứa credential plaintext trong Git hay logs không?

**Không dùng `automountServiceAccountToken: false` làm lý do bỏ review RBAC/IAM.** Nếu user có quyền `create pods` trong namespace, họ có thể có cơ hội chạy Pod với ServiceAccount đã tồn tại trong namespace tùy các cơ chế admission/policy và khả năng API; phải thiết kế RBAC và policy cấp quyền tạo workload phù hợp.

## 6. Linux privilege: kiểm mọi container-level securityContext

### 6.1. Các trường cần đối chiếu

| Field | Phạm vi | Kiểm soát cần xét |
|---|---|---|
| `runAsUser/runAsGroup` | Pod hoặc container | UID/GID số không phải 0 khi phù hợp; ownership volume |
| `runAsNonRoot: true` | Pod hoặc container | Ngăn container chạy root theo cơ chế runtime/kubelet |
| `allowPrivilegeEscalation: false` | Container | Giảm khả năng setuid/file capabilities nâng đặc quyền theo cơ chế hỗ trợ |
| `privileged: false` | Container | Không cho quyền host rộng của privileged |
| `capabilities.drop: ["ALL"]` | Container | Bỏ Linux capabilities mặc định; chỉ add khi cần và có review |
| `seccompProfile.type: RuntimeDefault` | Pod hoặc container | Dùng seccomp profile runtime mặc định theo môi trường |
| AppArmor/SELinux settings | Tùy K8s version và host | Giới hạn LSM; kiểm policy/namespaces/node hỗ trợ |
| `readOnlyRootFilesystem: true` | Container | Rootfs chỉ đọc; không tự chuyển volume mount sang read-only |
| `procMount` | Container | Tránh mở unmasked /proc đặc biệt nếu không cần |
| `hostUsers: false` | Pod (user namespaces, nếu hỗ trợ) | Cần kiểm version, CRI/CNI/CSI, không coi là bảo đảm mọi node |

**Lưu ý quan trọng:** Pod-level `spec.securityContext` chỉ chứa một số setting (UID/GID, fsGroup, seccomp...), còn `readOnlyRootFilesystem`, `allowPrivilegeEscalation`, `privileged`, capabilities thuộc **container securityContext**. Các trường container-level có thể override một số trường Pod-level; review mọi loại container.

### 6.2. Mẫu container giảm đặc quyền

```yaml
securityContext:
  runAsUser: 10001
  runAsGroup: 10001
  runAsNonRoot: true
  allowPrivilegeEscalation: false
  readOnlyRootFilesystem: true
  capabilities:
    drop: ["ALL"]
  seccompProfile:
    type: RuntimeDefault
```

Đây là block cho **container**, không phải toàn bộ PodSpec. Một app cần port thấp, filesystem write hoặc syscall đặc biệt phải được điều chỉnh theo nhu cầu có bằng chứng. Chạy non-root không ngăn SSRF, và `readOnlyRootFilesystem` không ngăn ghi vào writable `emptyDir`, PVC hoặc hostPath đã mount.

### 6.3. Các kết hợp cần dừng release

- `privileged: true` ở container app hoặc sidecar không có exception.
- Thêm capability `SYS_ADMIN`, `NET_ADMIN` hoặc danh sách rộng khi không chứng minh nhu cầu.
- `allowPrivilegeEscalation: true` hoặc không kiểm được trạng thái thực theo baseline.
- Root UID0 nhưng dùng `runAsNonRoot: false` nhằm vượt lỗi permission.
- `hostPID`, `hostIPC`, `hostNetwork` ngoài policy.
- `procMount: Unmasked` hoặc cấu hình bảo vệ /proc bị nới mà không có review.
- Container debug/ephemeral có quyền rộng hơn Pod chính và không có quy trình cấp phép.

**Không coi field `privileged: false` là đủ** nếu Pod còn runtime socket, hostPath nhạy cảm, IAM rộng hoặc volume RW trỏ dữ liệu host. Cần review các lớp cùng nhau.

## 7. Filesystem và volumes: đường host dễ bị bỏ sót

### 7.1. Các nguồn volume cần nhận diện

| Type | Đặc điểm | Câu hỏi bảo mật |
|---|---|---|
| `emptyDir` | Theo vòng đời Pod, disk hoặc memory | Dữ liệu tạm có quota, permission và cleanup không? |
| `persistentVolumeClaim` | Lưu trữ bền qua CSI/storage | Quyền, encryption, RPO/RTO, tenant isolation? |
| `configMap` | Cấu hình không dành cho bí mật | Có nhầm secret vào ConfigMap không? |
| `secret` | Dữ liệu nhạy cảm từ Kubernetes Secret | Scope, RBAC, rotation, file modes, exposure? |
| `projected` | Kết hợp nhiều nguồn, có thể gồm token | Audience/expiration/token mount có cần không? |
| `hostPath` | Đường dẫn trực tiếp trên node | Có đang mount socket, /etc, /var/lib/kubelet, / hoặc file host? |
| `csi`, `ephemeral` | Storage plugin/inline CSI tùy loại | Driver trust, access mode, lifecycle, encryption? |

### 7.2. Một volume có thể đọc-ghi khác nhau theo container

```yaml
# Trích đoạn logic để review; chưa phải manifest chạy độc lập.
volumes:
  - name: shared
    emptyDir: {}
containers:
  - name: producer
    volumeMounts:
      - name: shared
        mountPath: /work
        readOnly: false
  - name: consumer
    volumeMounts:
      - name: shared
        mountPath: /input
        readOnly: true
```

Consumer không ghi qua mount `/input`, nhưng producer vẫn có thể sửa dữ liệu mà consumer đọc. Nếu producer xử lý input từ Internet, đây là **ranh giới tin cậy** cần kiểm soát (format validation, checksum, hạn chế quyền, tách volume). Rootfs RO ở cả hai container **không làm volume shared RW bất biến**.

### 7.3. Vì sao hostPath và runtime socket là red flags?

`hostPath` trỏ thẳng đến filesystem của **node chạy Pod**, không phải máy `kubectl`. Mount read-write và quyền UID/GID phù hợp có thể sửa file host sau khi Pod bị xóa. Đặc biệt, mount một Unix socket như `/run/containerd/containerd.sock` hoặc Docker socket với `readOnly: true` **không làm API của daemon trở thành read-only**: client được phép kết nối có thể gửi các phương thức quản trị.

Tránh:

- Host root, kubelet directory, runtime socket hoặc /var/lib chứa state của node.
- Quyền `DirectoryOrCreate`/`FileOrCreate` tạo bất ngờ file/thư mục host ở path không được duyệt.
- Mount propagation rộng và host namespace khi không cần.
- Bind mount/PVC RW cho app chỉ cần đọc.
- `subPath` lấy từ input không tin cậy hoặc policy so prefix path quá lỏng.

### 7.4. Rootfs RO và các writable paths

Nếu app cần `/tmp`, `/run/app` hoặc cache:

```yaml
securityContext:
  readOnlyRootFilesystem: true
volumeMounts:
  - name: scratch
    mountPath: /tmp
    readOnly: false
volumes:
  - name: scratch
    emptyDir:
      sizeLimit: 64Mi
```

Khi triển khai, `securityContext` và `volumeMounts` phải ở đúng container, còn `volumes` ở PodSpec. Dữ liệu emptyDir thường tồn tại qua **restart container trong cùng Pod** nhưng mất khi **Pod bị xóa/thay thế**; không dùng làm storage bền. Cần kiểm UID/GID/`fsGroup`, quota và node ephemeral storage.

## 8. Mạng: những gì Pod template có và những gì phải kiểm ngoài Pod

### 8.1. Các trường cần review trên PodSpec

| Trường | Rủi ro/cần xác minh |
|---|---|
| `hostNetwork: true` | Dùng network namespace host, khác isolation của Pod thông thường |
| `hostPID: true` / `hostIPC: true` | Mở truy cập namespace process/IPC của host |
| `containers[].ports[].hostPort` | Mở port gắn với node; nguy cơ xung đột và tăng bề mặt mạng |
| `dnsPolicy`, `dnsConfig` | Có bypass/resolver tùy ý hoặc làm hỏng service discovery? |
| `hostname/subdomain/setHostnameAsFQDN` | Ảnh hưởng định danh/log/DNS; không phải kiểm soát auth |
| `shareProcessNamespace` | Các container trong Pod có thể quan sát process của nhau khi bật; review theo threat model |
| Pod labels/namespace | NetworkPolicy, Service và identity binding có thực chọn đúng Pod? |
| Sidecar/proxy injection | Có thêm network capabilities hoặc traffic path mới? |

**ContainerPort không tự mở firewall hay tạo NetworkPolicy allow rule.** `ports.containerPort` chủ yếu mô tả cổng mà container dự kiến nghe; effective reachability còn tùy Pod network, Service/Ingress, NetworkPolicy, node/cloud firewalls và gateway.

### 8.2. NetworkPolicy không phải field của Pod template

Một Pod có labels dùng để NetworkPolicy chọn, nhưng bản thân `NetworkPolicy` là **resource riêng**. Trước release phải đối chiếu:

1. Pod labels sau render và mutation.
2. NetworkPolicy `podSelector`/`namespaceSelector` thực tế và policyTypes.
3. Các rule ingress/egress cần thiết: DNS, databases, APIs, health checks, workload identity agents.
4. CNI đang hỗ trợ và **thực thi** NetworkPolicy hay chỉ nhận object qua API?
5. Default deny có thực chọn Pod và rule allow có bị policy khác mở rộng không?
6. HostNetwork, link-local/node metadata, NAT, service mesh và traffic qua host có ngoại lệ gì?

NetworkPolicy là allow rules cộng gộp khi có nhiều policy cùng chọn Pod; “một policy deny-all” **không phủ quyết** allow từ policy khác. Một thử nghiệm Pod-to-Pod thành công không tự chứng minh cloud metadata node-local bị chặn.

## 9. Secrets, ConfigMaps và môi trường chạy

### 9.1. Soát tất cả điểm injection

Kiểm `env`, `envFrom`, `volumeMounts`, `volumes`, startup arguments, command, projected secrets, imagePullSecrets và các config injected qua sidecar/operator. Secret plaintext trong environment vẫn có thể bị đọc bởi process/log/debug, tùy threat model; tránh in value trong các script CI/audit.

Ví dụ tham chiếu Secret **không đưa giá trị vào Git**:

```yaml
env:
  - name: DATABASE_PASSWORD
    valueFrom:
      secretKeyRef:
        name: payments-db
        key: password
```

Vẫn cần RBAC, Secret encryption at rest theo platform, rotation, logging hygiene và bảo vệ process memory. Nếu ứng dụng hỗ trợ secret file/secret manager, có thể dùng projected volume phù hợp; không coi cách dùng env hay volume **tự động** an toàn trong mọi tình huống.

### 9.2. Red flags

- `env[].value` chứa token/password literal, kể cả “token tạm”.
- `envFrom` kéo cả một Secret nhiều key hơn app cần.
- ConfigMap chứa private key/credential.
- Logs/startup command in ra env hoặc secret file.
- `serviceAccountToken` projection với audience quá rộng hoặc duration không phù hợp.
- Sidecar nhận cùng Secret dù chỉ app container cần.
- InitContainer dùng credential cloud/registry admin để bootstrap và không thu hồi.

**Review phải theo đúng từng container**, không chỉ nhìn volumes chung trong PodSpec.

## 10. Tài nguyên, quota và độ ổn định cũng là một phần của bảo mật

### 10.1. Requests/limits của từng container

```yaml
resources:
  requests:
    cpu: 100m
    memory: 128Mi
    ephemeral-storage: 64Mi
  limits:
    cpu: 500m
    memory: 384Mi
    ephemeral-storage: 256Mi
```

**Security review:** không cấp tài nguyên vô hạn cho batch job render PDF, giải nén archive hoặc xử lý input không tin cậy. Dung lượng `emptyDir` disk-backed, container logs và writable layer có thể góp phần vào local ephemeral-storage usage tùy filesystem measurement của kubelet; `emptyDir.medium: Memory` tiêu thụ memory và có thể góp phần gây OOM.

Các câu hỏi:

- Mọi regular container và init container đã có requests/limits phù hợp chưa? Các init containers có cách tính effective resource khác regular containers; không cộng một cách đơn giản.
- Có `emptyDir.sizeLimit` cho dữ liệu tạm lớn không, đặc biệt worker xử lý upload?
- PVC bền vững có quota/backup, storage class, access mode và encryption đúng không?
- Có `ResourceQuota`/`LimitRange` ở namespace và `PriorityClass` ảnh hưởng tài nguyên/eviction không?
- App có giới hạn concurrency, kích thước input, timeout, file count và retry storms không?
- Pod có thể làm đầy disk/inodes của node hoặc rút cạn memory trong shared node pool không?

**Resource requests/limits không bảo đảm tránh mọi DoS**. Cần sizing với tải thực, metrics và quy trình scale/eviction.

### 10.2. Health checks cần phản ánh sự thật, tránh tác dụng phụ

| Probe | Mục đích | Sai lầm thường gặp |
|---|---|---|
| `startupProbe` | Cho app khởi động dài trước khi liveness/readiness hoạt động đầy đủ | Thời gian quá ngắn gây restart lúc migration |
| `readinessProbe` | Quyết định container có sẵn sàng nhận traffic từ Service hay không | Chỉ kiểm port mở dù downstream quan trọng lỗi |
| `livenessProbe` | Phát hiện process không còn khỏe để kubelet restart | Gọi hệ thống ngoài/tác vụ tốn kém gây cascading restart |

- Không đưa token vào query string của probe; URL và logs có thể lộ.
- Không yêu cầu endpoint health chạy như admin hoặc thực hiện DB write/metadata fetch.
- Không cho liveness phụ thuộc mạnh vào network bên ngoài khiến outage phụ thuộc thành restart storm.
- Dùng `terminationGracePeriodSeconds` và ứng dụng xử lý SIGTERM để cleanup an toàn.
- Với Job, đánh giá `backoffLimit`, `activeDeadlineSeconds`, `ttlSecondsAfterFinished`, concurrency; với CronJob đánh giá `concurrencyPolicy`, schedule, deadlines, history limits.

### 10.3. Tại sao Job/CronJob hay bị bỏ qua?

Một cron task có thể chạy thưa, nhưng được cấp quyền IAM/Secret rộng và không chịu review như Deployment thường trực. Mỗi lần CronJob tạo Job rồi Pod, template có thể bị ảnh hưởng bởi chart values, mutation và image tag thay đổi theo thời gian. Review:

- Pod template sâu tại `.spec.jobTemplate.spec.template.spec`.
- `concurrencyPolicy` và giới hạn duplicate work.
- Secrets/token có còn cần sau job không?
- Quyền network và write volume của worker batch.
- Dữ liệu đầu ra tồn tại sau Pod deletion không?
- `restartPolicy` của Job Pod và giới hạn retries; không tạo tác vụ phá hủy lặp lại ngoài ý định.
- Tính mới của image digest theo lịch job; tag mutable không phải release pin.

## 11. Scheduling và ranh giới node

### 11.1. Vùng tin cậy và tài nguyên node

Các trường cần review trong PodSpec:

- `nodeSelector`, `affinity.nodeAffinity`, `topologySpreadConstraints` và `nodeName`.
- `tolerations`: một `toleration` rộng có thể cho workload đặt vào node pool nhạy cảm, nhưng **không buộc scheduler phải đặt Pod tại đó**.
- `priorityClassName` và `preemptionPolicy`: khả năng tác động các workload khác.
- `runtimeClassName`: handler cách ly đặc biệt phải tồn tại và tương thích trên node.
- `schedulerName`: scheduler ngoài mặc định có bảo đảm gì?
- `hostNetwork/hostPID/hostIPC` và node-level identity như workload agent.

**Node labels tự đặt không phải ranh giới bảo mật mạnh** nếu kẻ không tin cậy có quyền thay node labels hoặc tạo Pods tự chọn node. Platform phải bảo vệ các nhãn dùng cho node isolation và quyền sửa Node/Pod affinity. Dữ liệu nhạy cảm hoặc untrusted workloads có thể cần node pool, RuntimeClass hoặc sandbox tách biệt theo threat model.

### 11.2. DaemonSet khác Deployment về blast radius

DaemonSet thường chạy trên **nhiều node**, đôi khi cần host networking, hostPath hoặc capability đặc biệt để quan sát node. Vì tác động trên toàn node pool, một quyền quá rộng ở template DaemonSet có thể tăng phạm vi ảnh hưởng lớn hơn một Pod ứng dụng thông thường.

Review riêng:

- Exact host paths, mount modes và Linux capabilities; không cấp privileged chỉ để đọc logs.
- Quyền runtime socket; mount socket RO không phải API read-only.
- Scheduling tolerations, access tới control-plane/system nodes và service accounts.
- Distro/runtime/OS compatibility.
- Thay đổi rolling update và rollback, canary nodes, giám sát node availability.

**Đừng tự copy exception của system agent sang workload app.**

## 12. Init, sidecar và ephemeral containers: ranh giới dễ bỏ sót

### 12.1. Init container có thể sửa dữ liệu trước app

Ví dụ một init container chạy root để `chown -R` PVC hoặc tải config rồi đưa vào volume chia sẻ. Dù app chính chạy non-root/RO, dữ liệu nó tiêu thụ có thể do init container quyền cao ghi trước. Review:

1. Image/digest của init container có thuộc chính sách trusted artifact không?
2. `securityContext` của init có nới `privileged`, `capabilities` hoặc `allowPrivilegeEscalation` không?
3. Volume nào init ghi và app đọc? Có format/integrity validation không?
4. Init có dùng Secret/cloud credential, token hoặc quyền mạng rộng hơn nhu cầu không?
5. Có cách chuẩn bị owner/permissions ngoài Pod thay cho init root làm `chown -R` không?
6. Có nguy cơ init chạy lại và ghi đè dữ liệu khi Pod được tạo mới không?

### 12.2. Sidecar kiểu thông thường và restartable init container

- **Sidecar regular container** nằm trong `containers[]` và chạy cùng ứng dụng.
- **Restartable init container** nằm trong `initContainers[]` với `restartPolicy: Always` ở những Kubernetes version hỗ trợ sidecar containers; lifecycle/scheduling semantics khác init một lần.
- Sidecar có thể mount shared volume, dùng network namespace Pod và nhận secrets; quyền của nó có thể rộng hơn app chính.

Một chính sách chỉ kiểm `containers[0]` vừa bỏ sót proxy sidecar ở `containers[1]`, vừa bỏ sót sidecar trong `initContainers`. Review **mọi phần tử của cả hai mảng**.

### 12.3. Ephemeral debug container là rủi ro sau deploy

Khi một nhân sự dùng `kubectl debug`, API subresource có thể bổ sung ephemeral container vào Pod đã tồn tại. Đây không nhất thiết xuất hiện trong source Deployment. Rà:

- RBAC đối với `pods/ephemeralcontainers` và quyền debug/exec/attach.
- Image debug được phép, admission/policy behavior theo bản Kubernetes/distro.
- Debug container có quyền nhìn process namespace, volume, secrets hoặc mạng chung đến đâu?
- Log/audit của thao tác tạo ephemeral container và thời hạn sử dụng.
- Có cần node-level debug Pod riêng có phê duyệt thay vì nới quyền Pod production không?

**Đừng giả định mỗi ephemeral container đều có cùng resource/security fields như regular container**, vì API hỗ trợ tập trường khác. Với reviewer, đây là lớp quyền và quan sát **sau khi deploy**, cần policy/access review riêng.

## 13. Pod Security Admission, policy engine và giới hạn kiểm thử

### 13.1. Ba mức Pod Security Standards

| Mức | Ý nghĩa định hướng | Ghi chú |
|---|---|---|
| `Privileged` | Ít hạn chế Pod privileges | Chỉ cho workload hệ thống thật cần, có ngoại lệ được duyệt |
| `Baseline` | Ngăn một số kiểu mở đặc quyền cao đã biết | Không đủ với mọi yêu cầu hardening nghiêm ngặt |
| `Restricted` | Giới hạn hơn, khuyến khích hardening trên Pod | Không tự kiểm image signing, IAM least privilege, network policy hay mọi field công ty cần |

Pod Security Admission hoạt động theo nhãn namespace và có chế độ **`enforce`**, **`warn`**, **`audit`**. Chỉ `enforce` từ chối Pod vi phạm theo chuẩn đang áp, còn `warn`/`audit` không phải biện pháp chặn.

**Một chi tiết quan trọng:** Pod Security Standards Restricted **không đặt `readOnlyRootFilesystem: true` thành yêu cầu mặc định chung**. Nếu muốn field này bắt buộc, cần rule riêng trong CI/admission/policy engine.

### 13.2. Policy engine bổ sung nên xem những gì?

- Image digest pin và verification signer/issuer/provenance.
- Bắt buộc `readOnlyRootFilesystem: true` với app containers theo baseline tổ chức.
- Hạn chế privileged/capabilities, `hostPath` và container runtime socket.
- Resource requests/limits, ephemeral-storage, volume types và mount readOnly.
- ServiceAccount được phép, RBAC mapping, imagePullSecrets.
- Prohibited host networking và node selectors/tolerations nhạy cảm.
- Labels/annotations bắt buộc cho team/owner/data classification.
- Ngoại lệ có scope, owner, approval, reason, expiration và compensating controls.
- Policy đối với Pod templates trong mọi controller, không chỉ Deployment.
- Quản lý admission webhook fail-open/fail-closed đúng risk tolerance.

### 13.3. Chạy dry-run đúng kỳ vọng

```bash
# Tệp rendered.yaml là output render đã kiểm tra trên máy lab/CI.
kubectl apply --dry-run=client -f rendered.yaml
kubectl apply --dry-run=server -f rendered.yaml
```

**Dry-run client** giúp kiểm syntax một phần, không xác nhận mọi admission behavior. **Dry-run server** gửi request đến API server để validate/admission mà không persist object, nếu admission webhooks hỗ trợ dry-run/sideEffects contract. Nó vẫn không chạy container hay chứng minh CNI/CSI/kernel enforcement; khi áp một controller, Pod con có thể được validate riêng về sau.

Luôn đọc kết quả từ chối/cảnh báo và tình trạng namespace policy. Một dry-run PASS với Pod nguy hiểm trên cluster không có enforcement chỉ chứng minh **cổng kiểm soát chưa chặn như mong đợi**, không phải Pod an toàn.

### 13.4. Tránh “test trên production bằng Pod nguy hiểm”

Không áp Pod privileged/hostPath chỉ để xem có bị chặn không. Nếu cần negative test, dùng **server-side dry-run ở namespace lab** dưới policy được phê duyệt, rồi đối chiếu audit. Với Pod test giảm đặc quyền, có thể deploy trên cluster lab cô lập và kiểm runtime; không hạ policy production để ép workload mẫu chạy.

## 14. Template ví dụ có lỗi — chỉ dùng để review giấy

**KHÔNG TRIỂN KHAI** manifest sau, kể cả trên cluster production. Nó cố ý minh họa các lỗi dễ bị bỏ sót khi chỉ xem container chính:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: review-me-unsafe
  namespace: hypothetical-only
spec:
  replicas: 1
  selector:
    matchLabels:
      app: review-me
  template:
    metadata:
      labels:
        app: review-me
    spec:
      hostPID: true
      automountServiceAccountToken: true
      containers:
        - name: api
          image: registry.example.invalid/team/api:latest
          securityContext:
            runAsNonRoot: true
        - name: diagnostics
          image: registry.example.invalid/diag:latest
          securityContext:
            privileged: true
          volumeMounts:
            - name: runtime
              mountPath: /run/containerd/containerd.sock
              readOnly: true
      volumes:
        - name: runtime
          hostPath:
            path: /run/containerd/containerd.sock
            type: Socket
```

**Những finding phải ghi nhận:**

1. `hostPID: true` mở host process namespace.
2. `automountServiceAccountToken: true` dù chưa chứng minh nhu cầu API.
3. Hai image dùng mutable tags, không có release digest/trust evidence.
4. Container chính chỉ có `runAsNonRoot`; chưa xác minh capabilities, seccomp, NNP, rootfs RO.
5. Sidecar `diagnostics` chạy privileged và có runtime socket.
6. Runtime socket `readOnly: true` **không** bảo đảm chỉ được gọi API read-only.
7. Chưa có resource requests/limits/probes.
8. Không chứng minh CNI, NetworkPolicy, IAM/registry policy và node isolation.
9. Namespace chỉ là placeholder; không thể suy admission enforcement.
10. Cần tìm xem chart values/overlays nào tạo ra sidecar để sửa tại nguồn.

**Ưu tiên xử lý:** STOP release, bỏ hostPID và socket/privileged không cần, tách observability qua kênh ít quyền, pin images và kiểm đầy đủ PodSpec. Không “sửa” bằng cách bỏ một lệnh docker inspect trong script kiểm tra.

## 15. Template mẫu giảm đặc quyền để review và tùy biến

Ví dụ sau thể hiện một Deployment ứng dụng API không cần truy cập Kubernetes API, cần ghi file tạm trong `/tmp` và dùng HTTP health checks. **Placeholder image/digest và namespace phải thay trước khi apply**; ứng dụng thực phải hỗ trợ non-root, rootfs RO và endpoints.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
  namespace: payments-lab
  labels:
    app.kubernetes.io/name: payments-api
    app.kubernetes.io/part-of: payments
spec:
  replicas: 2
  revisionHistoryLimit: 3
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
        security-zone: payments
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 30
      securityContext:
        runAsUser: 10001
        runAsGroup: 10001
        runAsNonRoot: true
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.invalid/payments/api@sha256:<approved-digest>
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          env:
            - name: TMPDIR
              value: /tmp
          volumeMounts:
            - name: scratch
              mountPath: /tmp
              readOnly: false
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
              ephemeral-storage: 64Mi
            limits:
              cpu: 500m
              memory: 384Mi
              ephemeral-storage: 256Mi
          startupProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 10
            failureThreshold: 3
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: 64Mi
```

### 15.1. Những kiểm tra không thể bỏ qua dù mẫu “đẹp”

- **Image:** ví dụ dùng digest placeholder; không chạy trước khi thay thành digest thật đã scan/ký. `imagePullPolicy` và signature policy độc lập.
- **Permission:** non-root có thể không ghi `/tmp` nếu fsGroup/volume owner không phù hợp; cần test trong cluster lab.
- **Probes:** chỉ đúng nếu app implement `/healthz` và `/readyz` phù hợp, không yêu cầu auth token nhạy cảm.
- **Resource:** số liệu là tham khảo; chọn theo load, không phải mặc định cho mọi hệ thống.
- **Network:** không có NetworkPolicy/Service/Ingress trong manifest; phải review các tài nguyên riêng.
- **IAM:** `automountServiceAccountToken: false` không chứng minh cloud role hẹp hoặc registry auth đã đúng.
- **Security:** PSS Restricted không tự kiểm digest/signature hay rootfs RO.
- **Availability:** replicas=2 không tự tạo high availability nếu scheduler đặt cả hai trên một node; cần placement/sizing theo SLO.

### 15.2. Kiểm tra dễ bỏ sót trong CronJob

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: report-job
  namespace: payments-lab
spec:
  schedule: "15 2 * * *"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 600
  successfulJobsHistoryLimit: 2
  failedJobsHistoryLimit: 2
  jobTemplate:
    spec:
      backoffLimit: 2
      activeDeadlineSeconds: 900
      template:
        spec:
          restartPolicy: Never
          automountServiceAccountToken: false
          securityContext:
            runAsUser: 10001
            runAsGroup: 10001
            runAsNonRoot: true
            seccompProfile:
              type: RuntimeDefault
          containers:
            - name: report
              image: registry.example.invalid/reports/job@sha256:<approved-digest>
              securityContext:
                allowPrivilegeEscalation: false
                readOnlyRootFilesystem: true
                capabilities:
                  drop: ["ALL"]
              resources:
                requests:
                  cpu: 50m
                  memory: 64Mi
                limits:
                  cpu: 200m
                  memory: 256Mi
```

Manifest chỉ minh họa; job thật có thể cần volume/output và batch IAM riêng. Vị trí quan trọng là **`.spec.jobTemplate.spec.template.spec`**. Không nhận xét “CronJob đã safe” khi chỉ xem `schedule` và `concurrencyPolicy`.

## 16. Mẫu phiếu review kỹ thuật

| Hạng mục | Câu hỏi PASS/FAIL | Bằng chứng | Owner |
|---|---|---|---|
| Source-to-render | Đúng chart/values/overlay của environment? | Git commit + render artifact | App/Release |
| Controller coverage | Mọi Deployment/DaemonSet/StatefulSet/Job/CronJob/Pod đã được review? | Object inventory | Platform/Release |
| Container coverage | Tất cả regular/init/restartable-sidecar/debug paths được xem? | Containers matrix | App/Security |
| Image | Digest pinned, signature/provenance/CVE gate PASS? | Scanner + signer result | Release/Security |
| Identity | ServiceAccount, RBAC và cloud IAM hẹp? | RBAC bindings + IAM policy | App/IAM |
| Privileges | Non-root, capabilities, NNP, seccomp, no privileged? | Rendered PodSpec + runtime | App/Platform |
| Volumes | Không hostPath/socket; RW mounts đúng mục đích? | Volume/mount matrix | Platform/Security |
| Secrets | Không plaintext, envFrom/volume scope hẹp? | Static scanner + references | App/Security |
| Network | Không host namespaces/hostPort tùy tiện; CNI policy đạt? | Flows + traffic tests | App/Network |
| Resources | CPU/memory/ephemeral storage và emptyDir sizing? | Load test + quotas | SRE |
| Scheduling | Trust zone, RuntimeClass, tolerations, affinity đúng? | Placement config + node pool | Platform |
| Lifecycle | Probes, graceful shutdown, retries và cron concurrency? | Tests + logs | App/SRE |
| Admission | PSA và policy engine **enforce** nơi cần? | Negative/positive admission tests | Security/Platform |
| Runtime | Pod imageID, UID/mount/permissions và CNI behavior đúng? | Post-deploy evidence | App/Platform |
| Recovery | Rollback, data persistence, backup và alert owner rõ? | Runbook + drill | SRE/Data |

**Mỗi FAIL có:** severity, impact, người xử lý, deadline, dẫn chứng, mitigation/exception, và một phép kiểm đóng finding. Nếu bằng chứng chưa có, ghi **UNKNOWN**, không tự chuyển thành PASS chỉ vì field YAML tồn tại.

## 17. Thực hành A — Kiểm kê toàn bộ PodSpec trong cluster bằng lệnh chỉ đọc

**Mục tiêu:** không bỏ sót Pod templates của CronJob, Job, StatefulSet hoặc container đứng sau container đầu tiên. Lab **chỉ đọc Kubernetes API**; không cần root, không mount socket, không thay đổi cluster.

**Điều kiện:** có `kubectl` và `jq`, tài khoản được cấp quyền `list/get` trong phạm vi phù hợp. Nếu không thể `get -A`, chạy theo namespace được ủy quyền; không yêu cầu cluster-admin chỉ để làm bài.

### 17.1. Liệt kê các workload đang được quản lý

```bash
kubectl get deploy,statefulset,daemonset,job,cronjob,pod -A \
  -o custom-columns='NAMESPACE:.metadata.namespace,KIND:.kind,NAME:.metadata.name' \
  --no-headers
```

Quan sát các loại object: một CronJob có thể chưa tạo Pod hiện tại nhưng template vẫn tồn tại và cần review. Một Pod hiện có có thể được tạo từ phiên bản template trước đó, nên cần kiểm cả template mới.

### 17.2. Trích tất cả containers từ PodSpec của nhiều resource

```bash
kubectl get deploy,statefulset,daemonset,job,cronjob,pod -A -o json |
jq -r '
  .items[] as $o
  | (if $o.kind == "CronJob" then
       $o.spec.jobTemplate.spec.template.spec
     elif $o.kind == "Pod" then
       $o.spec
     else
       $o.spec.template.spec
     end) as $p
  | (
      (($p.containers // [])
        | map(. + {"__type":"regular"}))
      + (($p.initContainers // [])
        | map(. + {"__type":"init"}))
      + (($p.ephemeralContainers // [])
        | map(. + {"__type":"ephemeral"}))
    )[] as $c
  | [
      ($o.metadata.namespace // "default"),
      $o.kind, $o.metadata.name,
      $c.__type, $c.name, $c.image,
      (if ($c.securityContext // {}) | has("privileged")
        then ($c.securityContext.privileged | tostring)
        else "unset" end),
      (if ($c.securityContext // {}) | has("readOnlyRootFilesystem")
        then ($c.securityContext.readOnlyRootFilesystem | tostring)
        else "unset" end)
    ] | @tsv
'
```

**Đọc đầu ra:** mỗi hàng là một container của một resource. Boolean `false` phải được giữ nguyên, khác với `unset`; vì vậy bộ lọc dùng `has()` thay vì `value // "unset"` (trong jq, `//` xem cả `false` là fallback). Đối với CRD/operator custom, đoạn jq không biết vị trí PodSpec và **không bao phủ**; cần bổ sung theo schema operator. Trong controller templates thường không có ephemeralContainers; field này được quan sát hữu ích hơn ở Pod thực.

**PASS:** các bản ghi ứng dụng có owner, image và identity; không chỉ một dòng `containers[0]`. Nếu cluster trả lỗi RBAC, ghi phạm vi bị hạn chế, không diễn giải “không có Pod”.

### 17.3. Kiểm cụ thể một CronJob

```bash
ns="payments-lab"
job="report-job"

kubectl -n "$ns" get cronjob "$job" \
  -o jsonpath='{.spec.jobTemplate.spec.template.spec.containers[*].name}{"\n"}'

kubectl -n "$ns" get cronjob "$job" \
  -o jsonpath='{.spec.jobTemplate.spec.template.spec.serviceAccountName}{"\n"}'
```

Thay tên bằng CronJob lab thực tế. Nếu `serviceAccountName` trống, Kubernetes thường dùng default service account trong namespace; **không** vì thế kết luận token không được mount hoặc quyền RBAC tối thiểu. Đọc thêm `automountServiceAccountToken`, bindings và Pod đã được tạo.

### 17.4. Phiếu ghi nhận sau lab

| Finding | Nguồn | Ai sửa | Ai xác minh |
|---|---|---|---|
| CronJob dùng tag mutable | Job template | Release owner | Image policy owner |
| Sidecar thiếu seccomp/RO | Containers array | App/Sidecar owner | Security/Platform |
| Init container dùng root | Init containers array | App/Platform | Security |
| RuntimeClass chưa được hỗ trợ node | PodSpec và node pool | Platform | SRE |
| HostPath từ DaemonSet | Volumes + mounts | Agent owner | Platform/Security |

## 18. Thực hành B — Rà volumes, host namespaces và scheduling (chỉ đọc)

**Mục tiêu:** chứng minh vì sao một kết quả non-root cho container chính chưa đủ để kết luận toàn Pod an toàn.

### 18.1. Lọc hostPath từ Pod templates và Pod hiện tại

```bash
kubectl get deploy,statefulset,daemonset,job,cronjob,pod -A -o json |
jq -r '
  .items[] as $o
  | (if $o.kind == "CronJob" then
       $o.spec.jobTemplate.spec.template.spec
     elif $o.kind == "Pod" then
       $o.spec
     else
       $o.spec.template.spec
     end) as $s
  | ($s.volumes // [])[]
  | select(.hostPath != null)
  | [
      ($o.metadata.namespace // "default"),
      $o.kind, $o.metadata.name,
      .name, .hostPath.path,
      (.hostPath.type // "Unset")
    ] | @tsv
'
```

Kết quả không cho biết mount đó RO hay RW trong từng container; phải đối chiếu `volumeMounts[].name` với `volumes[].name` và xem mode ở **mỗi** container.

### 18.2. Lọc Pod có host namespaces hoặc ServiceAccount auto-mount

```bash
kubectl get deploy,statefulset,daemonset,job,cronjob,pod -A -o json |
jq -r '
  .items[] as $o
  | (if $o.kind == "CronJob" then
       $o.spec.jobTemplate.spec.template.spec
     elif $o.kind == "Pod" then
       $o.spec
     else
       $o.spec.template.spec
     end) as $s
  | [
      ($o.metadata.namespace // "default"),
      $o.kind, $o.metadata.name,
      ($s.hostNetwork // false | tostring),
      ($s.hostPID // false | tostring),
      ($s.hostIPC // false | tostring),
      ($s.serviceAccountName // "default"),
      (if $s | has("automountServiceAccountToken")
       then ($s.automountServiceAccountToken | tostring)
       else "unset" end)
    ] | @tsv
'
```

**Giải thích:** `automountServiceAccountToken: unset` trong PodSpec không tự chứng minh token **có** hay **không** được mount; ServiceAccount và admission policy có thể quyết định. Phải xem Pod thực và projected volumes nếu cần. Tương tự, Pod không hostNetwork vẫn có thể truy cập internal endpoints khi CNI/egress cho phép.

### 18.3. Review labels và NetworkPolicy ngoài Pod

```bash
ns="payments-lab"
kubectl -n "$ns" get pods --show-labels
kubectl -n "$ns" get networkpolicy
kubectl -n "$ns" describe networkpolicy
```

Đây là dữ kiện API; chưa đo thực tế CNI datapath. Nếu Service label selector không khớp Pod label, application reachability có thể fail dù container healthy. Nếu default-deny NetworkPolicy không chọn Pod, ứng dụng có thể còn outbound ngoài mong đợi.

**PASS:** báo cáo ghi rõ loại evidence: *PodSpec says*, *policy object says*, hay *traffic test proves*. Không gộp cả ba thành một tuyên bố.

## 19. Thực hành C — Render Helm/Kustomize và soát đúng bản sẽ deploy

**Mục tiêu:** học viên lấy **manifest cuối** của một release trước khi gửi Kubernetes API. Lệnh minh họa trên repository/chart lab **đã có sẵn**; không có nhiệm vụ tải chart lạ hay truy cập credentials production.

### 19.1. Helm chart

```bash
# Chạy trong project lab có chart và values files thật.
helm lint ./charts/payments
helm template payments ./charts/payments \
  --namespace payments-lab \
  -f values-common.yaml \
  -f values-lab.yaml \
  > rendered-helm.yaml
```

**Quan trọng:** Helm render không tự liên hệ API server trong chế độ template thông thường; các template dùng `lookup`, cluster capabilities hoặc logic điều kiện có thể cho kết quả khác khi install/upgrade thực. Vì vậy cần so cả manifest release thực và admission; không coi `helm template` là chứng nhận deploy an toàn.

Đối chiếu manifest render với Git:

```bash
grep -nE 'kind:|image:|privileged:|hostPath:|hostNetwork:|serviceAccountName:|readOnlyRootFilesystem:' \
  rendered-helm.yaml
```

Grep chỉ là **bộ lọc khởi đầu**, không đủ parse YAML/kiểm mọi nested fields; policy engine và structured manifest review vẫn bắt buộc.

### 19.2. Kustomize overlay

```bash
kubectl kustomize ./overlays/lab > rendered-kustomize.yaml

kubectl apply --dry-run=client -f rendered-kustomize.yaml
kubectl apply --dry-run=server -f rendered-kustomize.yaml
```

Hai lệnh dry-run không persist object nhưng **server dry-run gọi API/admission** nếu môi trường hỗ trợ. Nếu chart/overlay chỉ tồn tại cho production và chứa reference nhạy cảm, sử dụng môi trường CI đã phân quyền thay vì chạy bằng kubeconfig của cá nhân.

### 19.3. Ma trận phát hiện drift

| Biến đổi | Rủi ro | Reviewer phải làm gì |
|---|---|---|
| Values bật `sidecar.enabled` | Container mới có thể thiếu securityContext | Enumerate mọi container sau render |
| Overlay thêm `hostPath` | Quyền node bị mở | So volume type/path và mode |
| Helm đổi ServiceAccount | K8s RBAC/cloud IAM khác | So IAM mapping và RBAC |
| Annotation bật proxy injection | Pod thực khác manifest nguồn | Sau admission, kiểm PodSpec hiệu lực |
| Tag bị override trong production | Release image khác staging | So image digest/provenance, không chỉ tag |
| CronJob schedule dùng values khác | Batch job không được scan/pin | Review jobTemplate.spec.template |
| Resources/affinity được patch | Eviction/trust zone thay đổi | So requests/limits/node pool/policies |

### 19.4. Bằng chứng PASS cho pipeline

Ghi rõ commit SHA, chart version, overlay/values, hash hoặc artifact của manifest render, policy version và kết quả CI. Bản render nên được lưu trong hệ thống artifact/CI được phê duyệt, không ghi secrets vào file output hoặc log.

## 20. Thực hành D — Negative/positive admission tests trên namespace lab

**Mục tiêu:** kiểm soát đường tạo **Pod thực tế**, không chỉ controller. Chỉ thử manifest nguy hiểm bằng **server-side dry-run**, không chạy Pod privileged.

**Điều kiện:** cluster kind/lab do bạn sở hữu, quyền tạo namespace và gắn nhãn PSA. Không thay namespace production và không tắt policy khi gặp lỗi.

### 20.1. Tạo namespace lab có Restricted enforce

```bash
# Chỉ chạy trên cụm lab riêng.
kubectl create namespace pod-review-lab

kubectl label namespace pod-review-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/enforce-version=latest \
  --overwrite

kubectl get namespace pod-review-lab --show-labels
```

Chỉ sử dụng `--overwrite` trên namespace **vừa được chính bạn tạo**. Nếu namespace đã tồn tại, đổi tên lab, không đụng nhãn của nhóm khác. Production nên pin phiên bản policy có kiểm thử nếu tổ chức yêu cầu ổn định qua Kubernetes upgrades.

### 20.2. Pod vi phạm — **không apply thật**

Lưu thành `unsafe-review.yaml` trong thư mục lab:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: unsafe-review
  namespace: pod-review-lab
spec:
  hostPID: true
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      securityContext:
        privileged: true
```

Chỉ dry-run:

```bash
kubectl apply --dry-run=server -f unsafe-review.yaml
```

**Kỳ vọng:** API server từ chối vi phạm Restricted (hostPID, privileged và các yêu cầu khác). Nếu request được chấp nhận, **không áp thật**; kiểm namespace labels, PSA enablement, exemptions, policy/version và webhook behavior. Phải sửa enforcement, không coi dry-run PASS của Pod nguy hiểm là “an toàn”.

### 20.3. Pod giảm đặc quyền — dry-run trước, chạy thật chỉ trên lab

Lưu thành `safer-review.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: safer-review
  namespace: pod-review-lab
  labels:
    app: safer-review
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          id
          printf 'TEMP_OK\n' > /tmp/check.txt
          cat /tmp/check.txt
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 8Mi
        limits:
          cpu: 100m
          memory: 32Mi
      volumeMounts:
        - name: temp
          mountPath: /tmp
          readOnly: false
  volumes:
    - name: temp
      emptyDir:
        sizeLimit: 4Mi
```

```bash
kubectl apply --dry-run=server -f safer-review.yaml
```

**Kỳ vọng:** nếu cluster có PSA Restricted và không có policy chặn thêm, Pod được admission chấp nhận. Nếu image tag bị cấm bởi policy chữ ký/digest nội bộ, dùng image lab đã được phê duyệt; **không nới policy**.

Khi được phép chạy lab và đã dry-run PASS:

```bash
kubectl apply -f safer-review.yaml
kubectl -n pod-review-lab get pod safer-review -o wide
kubectl -n pod-review-lab logs pod/safer-review -c app
kubectl -n pod-review-lab delete pod safer-review --ignore-not-found
```

Pod có `restartPolicy: Never` và lệnh kết thúc có thể chuyển `Succeeded`; đừng dùng `kubectl wait --for=condition=Ready` vì Pod hoàn tất nhanh có thể không còn Ready. Log `TEMP_OK` chứng minh volume RW dùng được với UID 10001 nhưng **không chứng minh rootfs RO ở mọi đường**; có thể bổ sung negative test tại một path tạm trong rootfs khác volume, đã xác định quyền/mount phù hợp.

### 20.4. Tóm tắt các lớp test

| Lớp | Câu hỏi |
|---|---|
| PSA server dry-run | Pod nguy hiểm có bị chặn khi API nhận không? |
| Policy engine riêng | Digest/signature, rootfs RO, image registry, resources có được enforce không? |
| Pod runtime | UID/GID, CapEff, mount flags và imageID có đúng không? |
| CNI | Ingress/egress được chặn/cho đúng flow không? |
| CSI | Temp/PVC permissions, encryption và storage lifecycle có đúng không? |

Chỉ xóa namespace khi biết chắc chính bạn tạo và không chứa tài nguyên của ai khác:

```bash
# kubectl delete namespace pod-review-lab
```

## 21. Thực hành E — Post-rollout readback và kiểm chứng hiệu lực

**Mục tiêu:** đối chiếu bản render được phê duyệt với **Pod thực** sau admission/mutation/controller rollout, chỉ bằng lệnh quan sát trên namespace lab hoặc môi trường được phép.

### 21.1. Đọc Pod labels, ServiceAccount, node, image và imageID

```bash
ns="payments-lab"

kubectl -n "$ns" get pods -o json | jq -r '
  .items[] as $p
  | ($p.status.containerStatuses // [])[]
  | [
      $p.metadata.name,
      $p.metadata.uid,
      ($p.spec.nodeName // "UNSCHEDULED"),
      ($p.spec.serviceAccountName // "default"),
      .name,
      (.image // "-"),
      (.imageID // "-"),
      (.state.waiting.reason
        // .state.terminated.reason
        // "running-or-unknown")
    ] | @tsv
'
```

Không lấy một Pod `Ready` làm bằng chứng mọi Pod của Deployment an toàn; xem số lượng replica, rollout status, init/sidecar/container statuses và node pool. `imageID` thường phản ánh image thật nhưng có thể là manifest digest theo platform khác OCI index digest; so đúng dạng.

### 21.2. Quan sát mutation và mount hiệu lực

```bash
kubectl -n "$ns" get pods -o json | jq '
  .items[]
  | {
      name: .metadata.name,
      uid: .metadata.uid,
      labels: .metadata.labels,
      serviceAccount: .spec.serviceAccountName,
      automountServiceAccountToken: .spec.automountServiceAccountToken,
      initContainers: [
        (.spec.initContainers // [])[]
        | {name, image, securityContext, volumeMounts}
      ],
      containers: [
        (.spec.containers // [])[]
        | {name, image, securityContext, volumeMounts}
      ],
      volumes: .spec.volumes
    }
'
```

Output có thể chứa host paths, image registry endpoints hoặc cấu hình nhạy cảm; giới hạn quyền chia sẻ và redact. Không hiển thị raw Secret values. Với image distroless không có shell, đừng cài công cụ debug vào production image chỉ để review; dùng node/container observability được cấp quyền và audit.

### 21.3. Thử network và identity theo nguyên tắc không xâm phạm

- Network test: dùng **endpoint mock** được quản lý trong cluster lab để xác minh traffic allow/deny của CNI; không gọi cloud credential/metadata thật.
- Filesystem test: thử trên **file giả trong volume lab**, không ghi vào hostPath/prod Secret.
- IAM/RBAC test: dùng authorization review hoặc account test ít quyền, không thực hiện thao tác thay đổi production resource.
- Admission policy: giữ negative test của Pod unsafe ở chế độ dry-run, không cố bypass API bằng quyền node.
- Runtime: đối chiếu UID/GID, CapEff, NoNewPrivs và mount table khi được phép; PodSpec đẹp chưa tự chứng minh kernel enforcement.

**PASS:** bản render, Pod thực và kết quả test nhất quán; có release ID, image digest, Pod UID, node và thời điểm.

## 22. Diễn tập sự cố — Một sidecar thêm quyền node sau khi chart render

**Bối cảnh giả định:**

- CI scan/ký image `payments-api` và báo PASS.
- Helm values production bật một sidecar telemetry, nhưng reviewer chỉ nhìn template của app chính.
- Sidecar được inject thêm volume runtime socket; trong Pod thực, sidecar chạy privileged.
- Namespace PSA đang ở chế độ `warn`, chưa `enforce`; controller được tạo và Pod hoạt động.
- Runtime audit ghi API management request tới node container runtime; chưa có bằng chứng container khác bị thay đổi.

### 22.1. Phân tích theo lớp

| Bằng chứng | Diễn giải phù hợp |
|---|---|
| Image app chính đã ký | Chỉ nói về provenance của artifact đó |
| Sidecar image chưa được kiểm signer | Thiếu supply-chain gate cho một container khác |
| Pod sidecar có runtime socket | Có thể mở đường quản trị node, dù mount readOnly |
| PSA ở `warn` | Không chặn Pod vi phạm trong môi trường đó |
| Pod `Running` | Không phải bằng chứng least privilege |
| Runtime audit có request lạ | Cần điều tra quyền và hành vi; chưa kết luận node compromise |
| No app errors | Không loại trừ kiểm soát bị bypass ở sidecar |

### 22.2. Runbook điều phối

1. **Triage:** gắn incident ID với Pod UID, node, imageIDs, Helm release/chart values và timestamp.
2. **Containment:** hạn chế quyền socket hoặc cô lập workload/node theo playbook Platform/Security, cân nhắc ảnh hưởng tới agent thực sự cần chạy.
3. **Preserve evidence:** giữ audit PodSpec/admission, runtime/node logs, image registry/signer provenance; không restart/xóa hàng loạt trước khi thu chứng cứ cần thiết.
4. **Impact:** xem API runtime nào được gọi, có container/image tạo/xóa, có hostPath/mount và cloud IAM bị ảnh hưởng không.
5. **Fix source:** bỏ sidecar/socket/privileged hoặc thay bằng observability channel ít quyền, sửa Helm values và signed release.
6. **Fix platform:** bật enforce phù hợp, bổ sung policy signature/hostPath và negative tests; đánh giá exceptions có hạn.
7. **Validate:** render lại, so Pod template trước/sau, chạy admission dry-run, canary và runtime readback, monitor alert.
8. **Review:** cập nhật owner, policy gates, rollback plan và hướng dẫn developer/Platform trước release tiếp theo.

**Tránh kết luận vội:** “sidecar có socket = chắc chắn bị xâm nhập” là quá mức; nhưng đây là risk nghiêm trọng có thể yêu cầu containment nhanh. Đánh giá dựa vào session/access logs, runtime actions, IAM và evidence thực.

## 23. Runbook review trước release: từ phát hiện đến quyết định

### 23.1. Trình tự review nhất quán

```mermaid
flowchart TD
    A["Thu source + chart values / overlays / version"] --> B["Render toàn bộ workload manifest"]
    B --> C["Liệt kê PodSpec: Pod, Deployment, Job, CronJob, DaemonSet..."]
    C --> D["Liệt kê mọi regular / init / sidecar container"]
    D --> E["Image/IAM/privileges/volumes/network/resources/scheduling"]
    E --> F["CI policy + signed artifact gate"]
    F --> G{"Finding nào còn FAIL hoặc UNKNOWN?"}
    G -- "Có" --> H["BLOCK hoặc exception có approval/expiry"]
    H --> I["Fix manifest + render lại + test"]
    I --> F
    G -- "Không" --> J["Server dry-run + negative tests ở lab"]
    J --> K["Deploy canary có change approval"]
    K --> L["Đọc Pod thực + imageID + mount + CNI/CSI/runtime tests"]
    L --> M{"Outcome và SLO đạt?"}
    M -- "Không" --> N["Rollback / triage, bảo tồn evidence"]
    M -- "Có" --> O["APPROVE và theo dõi drift"]
```

**Điểm dừng bắt buộc:**

- Image không có provenance/signature nếu policy production yêu cầu.
- Privileged, host namespaces, runtime socket hoặc hostPath không có ngoại lệ rõ ràng.
- Kubernetes ServiceAccount/cloud IAM vượt quyền cấp thiết yếu không được risk owner chấp thuận.
- Admission enforce mất hoặc không có negative test cho kiểm soát quan trọng.
- Manifest đã render khác cấu hình được review nhưng chưa đánh giá diff.
- CronJob/DaemonSet hoặc sidecar bị bỏ khỏi inventory.
- CNI/CSI/RuntimeClass chưa có xác nhận tương thích ở node pool mục tiêu.
- Tài nguyên và đường dữ liệu không có kế hoạch backup/rollback phù hợp SLO.

### 23.2. Mẫu báo cáo review

```text
Review ID: POD-TEMPLATE-REVIEW-2026-EXAMPLE
Service / team: <service> / <owner>
Environment / cluster / node pool: <scope>
Git commit / chart version / values / overlay: <references>
Rendered manifest artifact/hash: <artifact>
Pod templates reviewed: <kind + namespace + resource>
Container inventory: <regular/init/sidecar counts and names>
Image references/digests: <digest per container>
Admission/policy versions: <PSA mode/version + engine rules>
IAM/RBAC scope: <ServiceAccount, roles, cloud identity>
Volume/network/scheduling notes: <approved flows and paths>
Resources/probes/lifecycle: <load and reliability evidence>

Finding: <severity, resource, field, evidence, impact>
Owner: <responsible team>
Decision: PASS / FAIL / UNKNOWN / EXCEPTION
Exception: <approval, risk owner, scope, compensating controls, expiry>
Negative test: <command in lab, observed deny>
Post-deploy verification: <Pod UID, imageID, runtime checks, timestamp UTC>
Rollback + on-call: <references>
Release decision: APPROVE / BLOCK / CONDITIONAL
```

Đây là mẫu **biên bản**, không chứa credential, private key hoặc raw Secret. `CONDITIONAL` chỉ dùng khi quy trình tổ chức cho phép rủi ro tồn dư, có người chịu trách nhiệm và thời hạn rõ. Trường hợp một kiểm soát quan trọng chưa có evidence, để `UNKNOWN` và xử lý như một risk cần quyết định, không tự đổi thành PASS.

### 23.3. Checklist CI nên tạo ra đầu ra nào?

| Gate | Artifact/bằng chứng |
|---|---|
| Manifest renderer | Rendered YAML đúng environment, source provenance |
| Kubernetes schema validation | API version/field path hợp lệ; không phải bằng chứng policy |
| Image scanner/SBOM | Findings + severity exceptions, build digest |
| Signature/provenance verifier | Trust policy version, signer/issuer, digest approved |
| PodSpec policy checks | Danh sách container và lỗi field với file/đường dẫn |
| Namespace/admission checks | Result server dry-run và negative admission test |
| Volume/IAM/network | Review matrix + policy evidence |
| Canary | Pod UID/imageID, startup, readiness, mount/UID/egress tests |
| Post-release monitoring | Runtime drift, Security alerts và SLO |

**Tự động hóa không được âm thầm thay đổi manifest để che finding.** Nếu mutating admission hoặc templating bổ sung các trường, phải có evidence về effective PodSpec; kết quả review vẫn cần liên kết source và runtime.

## 24. Checklist rà soát toàn bộ Pod template

Dùng checklist này cho **từng workload resource** và lặp theo những gì render ra trong môi trường triển khai thật.

### 24.1. Đúng phạm vi và nguồn phát hành

- [ ] Đã xác định commit, chart version, dependencies, Kustomize overlays, Helm values và environment.
- [ ] Đã render manifest đầy đủ; không chỉ nhìn Dockerfile hoặc một template mặc định.
- [ ] Đã kiểm tra Pod, Deployment, StatefulSet, DaemonSet, Job, CronJob và những controller dùng trong hệ thống.
- [ ] Với operator/CRD, đã đọc schema đường dẫn Pod template hoặc kiểm Pod do operator sinh.
- [ ] Đã liệt kê tất cả regular, init, restartable sidecar và đường debug/ephemeral containers.
- [ ] Đã phân biệt Deployment labels, Pod template labels, selectors của Service/NetworkPolicy.
- [ ] Đã so manifest sau render và PodSpec thực sau admission/mutation.
- [ ] Có owner và danh sách containers cho từng Pod, không đánh dấu “reviewed” chỉ vì container đầu tiên đạt.
- [ ] Đã xem diff giữa staging và production, nhất là image/privilege/IAM/volume/node placement.

### 24.2. Artifact và danh tính

- [ ] Image của **mọi container** (kể cả init/sidecar) được lấy từ registry được phép.
- [ ] Image được pin digest khi policy yêu cầu, không dùng mutable `latest` tùy tiện.
- [ ] Các digest có scan/SBOM, signature/provenance và risk gate theo release.
- [ ] Không chứa secret trong image, Dockerfile, env literal hoặc startup arguments.
- [ ] Registry pull identity/imagePullSecrets theo quyền tối thiểu, không sử dụng admin token chung.
- [ ] ServiceAccount của workload đã được định danh, không dùng default khi cần tách quyền.
- [ ] Kubernetes RBAC verbs/resources/namespace tối thiểu; không cấp cluster-admin hoặc secrets list rộng cho app thường.
- [ ] Cloud workload identity khác node role và có IAM scope cần thiết.
- [ ] `automountServiceAccountToken` được review; token Kubernetes API không tự mount nếu không cần.
- [ ] Projected token audience/expiry, Secret refs và rotation được đánh giá.
- [ ] Mutating webhook injection không làm lộ token hoặc secret cho sidecar không liên quan.

### 24.3. Linux/runtime hardening

- [ ] `runAsNonRoot`, UID/GID, supplementary groups và image USER có hành vi thực phù hợp.
- [ ] Không có `privileged: true` ngoài exception có phê duyệt.
- [ ] `allowPrivilegeEscalation: false` trên container phù hợp.
- [ ] `capabilities.drop: ["ALL"]` hoặc baseline tối thiểu; `add` được review từng capability.
- [ ] Seccomp `RuntimeDefault` hoặc profile được phê duyệt; kiểm kernel/runtime support.
- [ ] AppArmor/SELinux và user namespaces được dùng đúng khả năng node khi có.
- [ ] `readOnlyRootFilesystem: true` nếu đây là chính sách tổ chức; có temp volumes hợp lý.
- [ ] `procMount`, `hostPID`, `hostIPC`, `hostNetwork` được review rõ.
- [ ] Mọi init/sidecar có securityContext riêng, không nới quyền âm thầm.
- [ ] RuntimeClass handler tương thích node và có test cho sandbox đặc biệt.
- [ ] Không mount Docker/containerd/CRI-O socket, kể cả `readOnly`, vào app thông thường.

### 24.4. Storage, network và scheduling

- [ ] Volume list có owner, mục đích, lifecycle và access mode; hostPath được chặn theo default-deny policy.
- [ ] `volumeMounts[].readOnly` được kiểm cho từng container, không chỉ volume name.
- [ ] Không mount host root, kubelet, SSH/credentials hoặc runtime socket.
- [ ] PVC/CSI có namespace isolation, UID/GID/ACL, encryption, backup và RPO/RTO.
- [ ] Secret/ConfigMap/projected volumes chỉ chứa dữ liệu đúng loại, key scope hẹp.
- [ ] `emptyDir`/tmpfs có sizeLimit/cleanup và memory/ephemeral-storage budgeting.
- [ ] Không có `hostPort` hoặc host networking nếu không thật cần.
- [ ] Pod labels khớp đúng Service/NetworkPolicy selectors; sidecar injection không tạo đường egress lạ.
- [ ] CNI đang thực thi NetworkPolicy và có traffic allow/deny tests; không chỉ tồn tại API object.
- [ ] DNS, egress proxy, cloud metadata/link-local và workload identity traffic được xác minh.
- [ ] `nodeSelector`/affinity/tolerations/priorityClass không đưa workload vào vùng node nhạy cảm trái policy.
- [ ] Pod topology, taints/tolerations và sandbox RuntimeClass phù hợp trust zone.

### 24.5. Ổn định, enforcement và nghiệm thu

- [ ] Resources requests/limits phù hợp cho tất cả containers, bao gồm init/sidecar theo cách tính Kubernetes.
- [ ] Node quota/LimitRange/ephemeral-storage và disk/memory pressure đã được tính đến.
- [ ] Startup/readiness/liveness probes có tác dụng đúng và không dùng credential nhạy cảm.
- [ ] Graceful termination, Job retries và CronJob concurrency được review.
- [ ] Pod Security Admission có phiên bản và chế độ enforce/audit/warn được xác nhận.
- [ ] Policy engine riêng cho image signing, rootfs RO, IAM và hostPath đang thực thi nếu được yêu cầu.
- [ ] Negative server-side dry-run của Pod vi phạm cho kết quả DENY ở namespace lab tương ứng.
- [ ] Server-side dry-run của controller không bị nhầm là bảo đảm Pod con được tạo thành công.
- [ ] Có approval cho exception với owner, scope, expiry và compensating controls.
- [ ] Canary triển khai được, imageID đúng, process UID/capabilities/mount flags đạt.
- [ ] CNI, CSI, registry auth, ServiceAccount/IAM và application behavior đã được kiểm trong runtime.
- [ ] Có alert, audit, rollback/restore và on-call owner rõ ràng.
- [ ] Release không còn finding mức BLOCK; những UNKNOWN còn lại có quyết định rủi ro hợp lệ.

## 25. Những ngộ nhận cần loại bỏ

**“Tôi đã xem Deployment YAML, vậy toàn bộ Pod đã được review.”** Chưa. Phải xem bản render, controller templates khác, sidecars/init, admission mutation và Pod thực.

**“Container chính chạy non-root, cả Pod chắc chắn không có quyền host.”** Sai. Sidecar/init có thể privileged, hostPID, hostPath hoặc runtime socket; cả Pod còn dùng chung network/volumes.

**“Namespace mặc định cô lập Pod khỏi các namespace khác.”** Namespace không tự là CNI firewall hoặc sandbox kernel riêng; cần RBAC, NetworkPolicy và node isolation.

**“Chữ ký image chứng minh các Pod chạy image đó đều an toàn.”** Sai. Signature không đánh giá runtime grants, IAM, network hoặc file mounts.

**“Pod Security Restricted bắt buộc rootfs read-only.”** Không phải yêu cầu mặc định của Restricted; cần rule riêng nếu tổ chức yêu cầu.

**“Đặt allowPrivilegeEscalation false chỉ ở PodSpec là đủ.”** Trường này thuộc container securityContext; review từng container và runtime enforcement.

**“ReadOnlyRootFilesystem ngăn mọi thao tác ghi.”** Không. Các volume mount RW như emptyDir/PVC/hostPath có quyền riêng.

**“Gắn runtime socket read-only giúp audit an toàn.”** Không. Unix socket có thể cho phép API mutating khi client được cấp quyền.

**“Tất cả sidecar nằm trong containers array.”** Không luôn đúng: restartable sidecar có thể nằm trong `initContainers` ở Kubernetes hỗ trợ tính năng tương ứng.

**“Ephemeral debug container phải có trong Git template.”** Không. Nó có thể được thêm qua subresource sau khi Pod đã tồn tại; cần RBAC/audit riêng.

**“Helm template đúng nghĩa admission và runtime sẽ đúng.”** Không. API admission, mutation, controller creation và node behavior là các lớp khác.

**“Server dry-run Deployment PASS nghĩa Pod con chắc chắn qua PSA.”** Không bảo đảm; cần test Pod admission hoặc quan sát controller tạo Pod thật.

**“NetworkPolicy tồn tại thì CNI chắc chắn chặn toàn bộ traffic.”** Không. CNI phải hỗ trợ/enforce, selectors và union of allows phải được kiểm.

**“ServiceAccount name đủ để biết IAM của container.”** Không. K8s RBAC, cloud federation, token projection và identity session là các lớp cần rà.

**“Không có imagePullSecrets nghĩa image luôn là public.”** Không. Node/managed platform có thể cung cấp pull credential hoặc image đã cache; cần xác minh đường registry auth thật.

**“CronJob chạy một lần mỗi ngày nên không cần scan.”** Sai. Batch task có thể có quyền dữ liệu/IAM lớn và giữ image mutable lâu.

**“Pod Running/Ready chứng minh đã qua mọi security gate.”** Không. Runtime status thể hiện availability một phần; security controls cần negative tests/audit riêng.

**“Policy warn tương đương enforce.”** Không. Warn/audit có thể vẫn cho Pod nguy hiểm được tạo.

**“Một reviewer làm hết sẽ giúp không có control gap.”** Không nhất thiết. App, Platform và Security có quyền kiểm soát khác nhau; cần một owner quyết định và người nghiệm thu từng lớp.

## 26. Câu hỏi tự kiểm tra và đáp án

1. Vị trí PodSpec trong Deployment là gì?
2. Vị trí PodSpec trong CronJob khác Job thế nào?
3. Vì sao nhãn trên Deployment metadata không đủ để biết nhãn Pod?
4. Có những nhóm container nào phải review?
5. Restartable sidecar có thể nằm ở mảng nào?
6. Ephemeral container có cần tồn tại trong source Deployment không?
7. Image digest pin thay thế signature verification không?
8. Scan CVE PASS có chứng minh Pod không privileged không?
9. `automountServiceAccountToken: false` giải quyết loại token nào trực tiếp?
10. K8s ServiceAccount RBAC và Linux UID/GID khác nhau ở đâu?
11. Vì sao `readOnlyRootFilesystem: true` không tự làm hostPath/PVC RO?
12. Mount runtime socket `readOnly: true` có giới hạn API quyền ghi không?
13. `hostNetwork` và `containerPort` có chức năng giống nhau không?
14. Vì sao NetworkPolicy cần được review ngoài PodSpec?
15. Khi `podSelector` không chọn Pod, có thể nói policy đã bảo vệ Pod không?
16. Pod Security Admission Restricted có bắt buộc image ký hợp lệ không?
17. PSA `warn` có chặn Pod vi phạm không?
18. Helm values nào ảnh hưởng tới phạm vi review?
19. Vì sao server dry-run Deployment không bảo đảm Pod tạo về sau được chấp nhận?
20. Với init container root sửa PVC, nhóm nào cần xem và điều gì phải kiểm?
21. CronJob có cần review image của Pod template không?
22. Vì sao ServiceAccount `default` có thể là red flag?
23. Ý nghĩa khác nhau của `resource limits.memory` và `emptyDir.medium: Memory`?
24. Negative test Pod privileged nên thực hiện thế nào an toàn?
25. Sau rollout, làm sao đối chiếu image đã duyệt và image đang chạy?
26. Vì sao một Pod Ready chưa đủ để đóng security finding?
27. Nếu mutating webhook thêm sidecar, evidence nào cần lưu?
28. Điều kiện nào khiến một finding được đánh `UNKNOWN` thay vì PASS?

**Đáp án gợi ý:**

1. `Deployment.spec.template.spec`.
2. Job ở `.spec.template.spec`; CronJob ở `.spec.jobTemplate.spec.template.spec`.
3. Deployment labels không tự truyền sang Pod; xem template.metadata.labels và mutation.
4. Regular containers, init containers/restartable sidecars, ephemeral debug path.
5. `initContainers[]` với `restartPolicy: Always` ở cluster hỗ trợ.
6. Không, có thể thêm sau qua `pods/ephemeralcontainers` subresource.
7. Không; digest pin cố định content, signature xác minh signer/trust của artifact.
8. Không; vulnerability và runtime privileges là kiểm soát khác.
9. Tự mount Kubernetes API ServiceAccount token, không trực tiếp tắt cloud workload identity.
10. RBAC điều khiển Kubernetes API, UID/GID điều khiển Linux process/filesystem.
11. Rootfs và từng volume là các mount khác nhau.
12. Không; Unix socket vẫn có thể nhận API quản lý.
13. Không; hostNetwork dùng network stack host, containerPort chỉ mô tả cổng dự kiến của container.
14. NetworkPolicy là API object riêng và do CNI thực thi.
15. Không; phải kiểm selectors/namespace và đường traffic thực.
16. Không; cần policy signature/provenance riêng.
17. Không; chỉ warn/audit, khác enforce.
18. Flags bật sidecar, image overrides, volume mounts, ServiceAccount, resources, node placement và mọi biến khác.
19. Nó validate controller object, Pod con có admission riêng khi được tạo.
20. App/Platform/Security; đánh giá nhu cầu root, volume ownership, integrity và least privilege.
21. Có, vì CronJob chạy Pod từ image và có thể dùng quyền rộng.
22. Có thể che quyền RBAC/cloud role dùng chung; cần xác minh quyền thực.
23. Tmpfs tiêu thụ memory và có thể góp OOM; memory limit là ngân sách container, không đồng nghĩa quota volume.
24. Chỉ `kubectl apply --dry-run=server` trên namespace lab có PSA enforce; không apply Pod nguy hiểm thật.
25. Xem Pod `status.containerStatuses[].imageID`, release manifest/digest, và đối chiếu đúng platform.
26. Readiness phản ánh availability một phần, không kiểm toàn bộ IAM, provenance, CNI, hostPath.
27. Rendered manifest + effective PodSpec, admission audit, sidecar image/digest/securityContext, owner.
28. Khi thiếu bằng chứng hiệu lực hoặc thông tin chưa được xác minh; không tự giả định an toàn.

## 27. Tài liệu tham khảo và tổng kết

Các nguồn chính thức để đối chiếu theo phiên bản Kubernetes, runtime và công cụ đang sử dụng:

- [Kubernetes — Pod Overview](https://kubernetes.io/docs/concepts/workloads/pods/) — PodSpec, Pod template, containers và lifecycle.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Deployment templates, ReplicaSet và rollout.
- [Kubernetes — StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/) — Pod identity và stateful workload.
- [Kubernetes — DaemonSets](https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/) — Pod per node và node agents.
- [Kubernetes — Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/) — Job Pod template, retries và deadlines.
- [Kubernetes — CronJobs](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/) — Job template, concurrency và scheduling.
- [Kubernetes — Sidecar Containers](https://kubernetes.io/docs/concepts/workloads/pods/sidecar-containers/) — Restartable init sidecars.
- [Kubernetes — Ephemeral Containers](https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/) — Debug containers và hạn chế API.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — UID/GID, seccomp, capabilities, rootfs.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/Restricted.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — Enforce, warn, audit và workload template review.
- [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) — Validation/mutation của API.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — ServiceAccount authorization.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — Pod identity và token.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — Image names, digest và pull behavior.
- [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — HostPath, emptyDir, Secret và PVC.
- [Kubernetes — NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — Network isolation và CNI.
- [Kubernetes — Resource Management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — CPU/memory/ephemeral storage.
- [Kubernetes — Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/) — Liveness/readiness/startup.
- [Helm — helm template](https://helm.sh/docs/helm/helm_template/) — Render chart thành Kubernetes manifest.
- [Kustomize](https://kubectl.docs.kubernetes.io/references/kustomize/) — Render và patch manifests theo môi trường.
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — Checklist hardening nhiều lớp.
- [NIST SP 800-190](https://csrc.nist.gov/pubs/sp/800/190/final) — Application Container Security Guide.

**Ghi nhớ:** Rà soát Pod template là **một quy trình xuyên suốt**, không phải thao tác mở một tệp YAML và tìm `runAsNonRoot`. Phải kiểm **mọi loại workload, từng container, image/digest, danh tính/IAM, Linux privileges, volume, mạng, scheduling, tài nguyên và lifecycle**, sau đó chứng minh admission policy và runtime hoạt động đúng. Một bản review chỉ hoàn thành khi **manifest được render đúng, mọi finding có quyết định và bằng chứng, Pod thực được xác minh và kế hoạch giám sát/rollback rõ ràng**.
