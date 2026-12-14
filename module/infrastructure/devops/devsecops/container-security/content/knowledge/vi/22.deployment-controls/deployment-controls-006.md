# Chặn cấu hình đặc quyền và mount không được phê duyệt

> **Chương:** Kiểm soát triển khai  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Bối cảnh:** Từ thiết kế image, quét lỗ hổng, SBOM, ký/phân phối image đến bảo vệ runtime, một container chỉ an toàn khi cấu hình triển khai cũng được kiểm soát. Image đã được quét và ký vẫn có thể trở thành điểm xâm nhập node nếu Pod được chạy `privileged`, sử dụng host namespaces, mount container runtime socket hoặc gắn volume chứa dữ liệu mà ứng dụng không được phép truy cập.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định các cấu hình triển khai có nguy cơ leo thang đặc quyền: `privileged`, Linux capabilities dư thừa, `allowPrivilegeEscalation`, `hostPID`, `hostIPC`, `hostNetwork`, `hostPath`, runtime sockets, host devices và một số cấu hình volume.
2. Phân biệt **rủi ro runtime** với **quyền truy cập storage**; hiểu vì sao mount read-only không làm dữ liệu tuyệt đối bất biến và tại sao một PVC vẫn có thể vi phạm phân quyền.
3. Dùng **Pod Security Standards (PSS)** và **Pod Security Admission (PSA)** để chặn cấu hình phổ biến nguy hiểm, nhưng nắm rõ các hạn chế của PSA đối với danh sách PVC/Secret/CSI được phê duyệt và chính sách nội bộ.
4. Phân tách kiểm soát tại **pull request/CI**, **GitOps**, **API admission** và **runtime audit**; tránh coi một linter hoặc một lần dry-run là đủ.
5. Mô tả chính sách deny-by-default, allowlist theo danh tính workload, namespace, loại volume, resource name, mount path, read-only và thời hạn ngoại lệ.
6. Thực hành kiểm thử chính sách bằng file YAML, Kubernetes `kind` sandbox, dry-run server, positive/negative cases và quan sát bằng chứng từ chối mà không tạo Pod privileged thật.
7. Thiết kế quy trình ngoại lệ, triển khai policy theo pha audit→enforce, kiểm drift/incident và đo hiệu quả thực tế.

**Quy ước an toàn:** Mọi lệnh thay đổi namespace/policy/Pod trong bài chỉ chạy trên **cluster `kind` do chính người học tạo** hoặc môi trường thử nghiệm được phê duyệt. Những manifest độc hại chỉ dùng cho **kiểm tra tĩnh hoặc `--dry-run=server`**, không apply thực tế. Không mount đường host có dữ liệu thật, Docker/containerd socket, cloud credentials hoặc Secrets doanh nghiệp vào bất kỳ container lab nào.

## 1. Tại sao chính sách triển khai là một “cổng cuối” quan trọng?

CI có thể tạo SBOM, kiểm image digest và xác minh chữ ký, nhưng **PodSpec** quyết định cách image đó tương tác với node, kernel, network và storage. Ví dụ một process bình thường chỉ cần phục vụ HTTP tại port 8080 có thể bị cấu hình:

- `securityContext.privileged: true`: trao quyền host rộng hơn rất nhiều nhu cầu.
- `capabilities.add: ["SYS_ADMIN"]`: thêm capability Linux có phạm vi cực rộng.
- `hostPID: true` hoặc `hostNetwork: true`: chia sẻ namespace host.
- `volumes[].hostPath`: đưa file/thiết bị của node vào container.
- Bind mount `/var/run/docker.sock` hoặc socket runtime tương tự: cấp kênh điều khiển daemon/runtime nếu socket có quyền phù hợp.
- Một PVC/Secret/projected volume không thuộc quyền sử dụng của workload: có thể làm lộ/sửa dữ liệu dù không dùng hostPath.

Rủi ro không chỉ là “người triển khai gõ nhầm YAML”; một attacker chiếm quyền sửa Helm values, GitOps repo, CI service account hoặc Kubernetes RBAC có thể dùng cấu hình Pod để tăng tác động.

~~~mermaid
flowchart LR
    G["Git / PR / Helm values"] --> CI["CI: render + scan manifest"]
    CI --> R["Registry: image digest + signature"]
    R --> AP["Kubernetes API admission"]
    AP -->|ALLOW| K["Kubelet + container runtime"]
    AP -->|DENY| D["Phản hồi lý do vi phạm"]
    K --> N["Node/kernel/network/storage"]
    AUD["Audit runtime & config drift"] --> AP
    AUD --> K
~~~

**Mục tiêu của deployment control:** Ngăn một workload không được phép sử dụng cấu hình đặc quyền **trước khi được tạo**, đồng thời có khả năng phát hiện quyền/mount ngoài chính sách trong tài nguyên đã chạy hoặc trong quá trình thay đổi.

## 2. Threat model: cấu hình nào đang phá ranh giới bảo mật?

| Cấu hình / tài nguyên | Đường rủi ro | Câu hỏi phê duyệt |
| --- | --- | --- |
| `privileged: true` | Mở rộng quyền container đối với kernel/devices/host | Tại sao một ứng dụng nghiệp vụ cần mức quyền gần host? |
| `allowPrivilegeEscalation: true` | Có thể tăng quyền qua setuid/file capabilities trong điều kiện phù hợp | Có lý do thực sự để bỏ `no_new_privs` không? |
| `capabilities.add` | Bổ sung các thao tác kernel như quản trị network/mount | Có thể bỏ capability hoặc thay thiết kế không? |
| `hostPID` / `hostIPC` | Tiếp cận process/IPC namespace host | Workload có thực sự là node agent được quản trị? |
| `hostNetwork` / `hostPort` | Mở rộng tiếp xúc network host, xung đột cổng, khó tách chính sách | Có phương án Service/CNI ít quyền hơn? |
| `hostPath` | Gắn file, socket hoặc thiết bị host | Path nào, RW hay RO, owner và dữ liệu gì? |
| Runtime socket | Có thể ra lệnh qua daemon API nếu có quyền | Có thể dùng API hạn chế hoặc rootless builder thay thế? |
| PVC được gắn tùy ý | Đọc/sửa dữ liệu trong cùng namespace/backend | PVC thuộc owner nào; Pod nào là writer được duyệt? |
| Secret/ConfigMap tùy ý | Tiết lộ credential/config và mở đường sang hệ khác | Principal nào được mount, rotation và audit thế nào? |
| CSI/ephemeral volume | Driver có thể cấp quyền storage/cloud/host | Driver có trong allowlist, chính sách publish và IAM nào? |
| `subPath` / `subPathExpr` | Có thể che khuất path thực trong bài kiểm tra chuỗi đơn giản | Path được chuẩn hóa/kiểm bởi runtime và policy thế nào? |
| `readOnlyRootFilesystem: false` | Cho ghi vào rootfs và tạo persistence trong lớp ghi | App cần ghi đường nào? Có thể tách sang scratch volume? |
| DaemonSet/Job đặc quyền | Triển khai quyền cao trên nhiều node hoặc theo lịch | Ai có quyền tạo/sửa controller và admission nào kiểm Pod? |

**Tách rõ hai nhóm nguy cơ:** (1) container được cấp **đặc quyền Linux/host** không cần thiết; (2) container được cấp **đường truy cập dữ liệu** không được phê duyệt. Chặn `privileged` chưa đủ nếu Pod vẫn có thể mount PVC mang secrets hoặc shared writable volume ngoài phạm vi nghiệp vụ.

### 2.1. Một số điều **không** phải bằng chứng an toàn

- Image đã ký và không có CVE Critical **không** cho phép Pod chạy privileged.
- Workload chạy UID khác 0 **không** vô hiệu rủi ro nếu có host mounts, runtime socket hoặc capabilities nguy hiểm.
- Một volumeMount `readOnly: true` **không** chặn writer khác sửa backend và không chặn process đọc rồi gửi dữ liệu ra mạng.
- `PersistentVolumeClaim` cùng namespace **không** tự bảo đảm đúng ứng dụng/tenant được quyền sử dụng.
- `NoSchedule` taint hoặc một nodeSelector “restricted” **không** là admission authorization cho mount hoặc đặc quyền.
- `kubectl apply --dry-run=client` chỉ kiểm ở client và không thay được kiểm chính sách admission thực tế trên API server.

## 3. Phân biệt quyền container và quyền của Kubernetes API actor

Để cấm một cấu hình nguy hiểm, cần xem cả **actor tạo Pod** và **quyền bên trong Pod**.

~~~text
Developer / GitOps controller / CI identity
          |
          | Kubernetes API: create/patch Deployment, Job, Pod ...
          v
Kubernetes RBAC authorization
          |
          v
Admission: PSA + validating/mutating policies
          |
          v
PodSpec: container securityContext + volumes/mounts
          |
          v
Kubelet / container runtime / kernel / storage driver
~~~

Một user có quyền `create pods` có thể có các đường **truy cập gián tiếp** tới dữ liệu qua việc tạo Pod tham chiếu Secret/PVC trong namespace, dù user đó không được `get secrets`. Năng lực thực tế phụ thuộc các admission policies và đặc tính API/runtime. Vì vậy RBAC phải đi cùng admission kiểm **quyền dùng ServiceAccount, mount source và cấu hình Pod**.

Các controller như Deployment/DaemonSet/Job/CronJob chứa Pod template. CI có thể kiểm template, nhưng Pod thực được sinh ra vẫn phải qua admission. Không bỏ qua request tạo Pod trực tiếp, Pod binding/ephemeral containers hoặc các luồng API đặc biệt theo kiến trúc cluster.

## 4. Linux SecurityContext: baseline giảm đặc quyền

Các trường thường đặt ở cấp container:

~~~yaml
securityContext:
  privileged: false
  allowPrivilegeEscalation: false
  readOnlyRootFilesystem: true
  capabilities:
    drop: ["ALL"]
  seccompProfile:
    type: RuntimeDefault
~~~

Ở cấp Pod, thường đặt:

~~~yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 10001
  seccompProfile:
    type: RuntimeDefault
~~~

### 4.1. Tác dụng và giới hạn

- `privileged: false`: không mở chế độ privileged; vẫn cần kiểm Linux capabilities, host namespaces, hostPath và devices riêng.
- `allowPrivilegeEscalation: false`: bật cơ chế `no_new_privs` trên Linux để hạn việc tăng quyền qua exec. Trong một số cấu hình đặc quyền hoặc có `CAP_SYS_ADMIN`, không thể dựa riêng vào trường này để đảm bảo không tăng quyền.
- `capabilities.drop: ["ALL"]`: bỏ quyền kernel không cần thiết. Khi có nhu cầu, `add: ["NET_BIND_SERVICE"]` có thể được phê duyệt trong chính sách phù hợp, nhưng không thêm `SYS_ADMIN`/`NET_ADMIN`/`DAC_OVERRIDE` cho ứng dụng thông thường.
- `runAsNonRoot` và UID/GID: giới hạn Linux process identity; phải đối chiếu quyền trên volume.
- `readOnlyRootFilesystem: true`: chỉ khóa rootfs của container, **không tự** cấm ghi tới mount có `readOnly: false`.
- `seccompProfile: RuntimeDefault`: sử dụng seccomp profile của runtime nếu được hỗ trợ; profile cụ thể có thể khác theo runtime/phiên bản.

Các cờ này không thay thế AppArmor/SELinux, chính sách node, image provenance, workload identity, NetworkPolicy hoặc quyền backend storage.

### 4.2. Đừng bỏ sót containers khác

Với mỗi Pod, kiểm cả:

- `spec.containers[]` (ứng dụng, sidecar);
- `spec.initContainers[]` (bao gồm sidecar-style init containers khi có);
- `spec.ephemeralContainers[]` (debug containers được thêm qua subresource, theo API và policy).

Một initContainer root/privileged có host mount có thể sửa dữ liệu trước khi app container an toàn khởi động. Admission cần bảo vệ các đường API và controller liên quan, không chỉ một app container đầu tiên trong YAML.

## 5. Mount không được phê duyệt: phân loại và ngăn ngừa

### 5.1. Phân biệt volume source với mount của từng container

Trong PodSpec:

~~~yaml
spec:
  volumes:
    - name: app-config
      configMap:
        name: approved-config
  containers:
    - name: app
      volumeMounts:
        - name: app-config
          mountPath: /etc/app-config
          readOnly: true
~~~

`volumes[].configMap.name` xác định **dữ liệu nguồn**, còn `volumeMounts[].mountPath` và `readOnly` xác định nơi/cách container nhìn thấy volume. Chính sách không thể chỉ kiểm `volumeMounts` mà bỏ qua nguồn data; cũng không thể chỉ kiểm `volumes` mà bỏ qua những container được mount cùng volume.

### 5.2. Quy tắc mẫu cho từng loại volume

| Volume source | Khi nào có thể chấp nhận? | Kiểm soát bổ sung |
| --- | --- | --- |
| `emptyDir` | Cache/scratch có vòng đời Pod | Size limit, UID/GID, quota, không dùng lưu dữ liệu bền |
| `configMap` | Cấu hình không nhạy cảm đã duyệt | Tên resource hợp lệ, mount RO, giới hạn writer của ConfigMap |
| `secret` | Credential thật sự cần cho workload | Secret allowlist, quyền create Pod, rotation, tránh debug/log |
| `projected` | ServiceAccount token/Secret/ConfigMap/Downward API cần thiết | Token audience/TTL, Secret references, đúng path, hạn xuất token |
| `persistentVolumeClaim` | Dữ liệu có owner, access mode và backup | Claim allowlist, storage backend, phân vai writer/reader, PVC lifecycle |
| `csi` | Driver được duyệt, service có use case | Driver name, volume attributes, node/plugin IAM, data path |
| `ephemeral` | Generic ephemeral volume theo policy | StorageClass, quota, data classification, cleanup |
| `downwardAPI` | Pod metadata cần thiết | Không nhầm metadata với bằng chứng xác thực |
| `hostPath` | Trường hợp hạ tầng cực hẹp, được phê duyệt riêng | Cấm cho app thường; nếu cần, path/type/RO, node agent riêng |

PSS Restricted có allowlist **loại volume**; điều đó không tự xác minh **tên PVC/Secret** hay quyền khai thác backend được doanh nghiệp cho phép. Một dự án có thể cấm tuyệt đối hostPath trong app namespace và chỉ cho phép PVC `approved-data` với path `/var/lib/app`.

### 5.3. HostPath và runtime socket

Ví dụ **cấu hình không được phép** (chỉ để review tĩnh, không chạy):

~~~yaml
volumes:
  - name: runtime-socket
    hostPath:
      path: /var/run/docker.sock
      type: Socket
containers:
  - name: app
    volumeMounts:
      - name: runtime-socket
        mountPath: /var/run/docker.sock
~~~

Nếu node đang sử dụng Docker daemon và container có quyền thao tác socket, nó có thể sử dụng API daemon để tạo/quản lý container ngoài phạm vi dự kiến. Với node dùng containerd/CRI-O, socket có tên khác và cũng cần bảo vệ; việc không tìm thấy `docker.sock` **không** chứng minh node không có socket nguy hiểm nào.

**Không** chữa lỗi build/deploy bằng cách mount daemon socket vào Pod CI. Cân nhắc builder không đặc quyền, runner tách trust domain, BuildKit/rootless theo hỗ trợ thực tế và identity riêng cho registry. Phân biệt khả năng rootless với cấu hình bảo mật hoàn chỉnh.

### 5.4. Mount chỉ đọc có những giới hạn nào?

`volumeMounts[].readOnly: true` chặn ghi qua mount của container đó nhưng:

1. Process vẫn có thể đọc và **exfiltrate** dữ liệu được phép đọc.
2. Writer khác (Pod khác, host process, CSI/backend user) vẫn có thể đổi dữ liệu nguồn nếu có quyền.
3. Một volume RO có thể chứa file executable/config bị writer khác kiểm soát; cần integrity và supply-chain controls.
4. Quyền POSIX, ACL, SELinux, NFS root_squash, cloud IAM vẫn quyết định truy cập thực.
5. Cờ RO không làm một đường mount không được phê duyệt trở thành được phê duyệt.

### 5.5. SubPath, mount path và policy bypass

`subPath` và `subPathExpr` chọn phần con của một volume. Admission kiểm path phải xét cả tên volume nguồn, subPath, readOnly, overlay paths và khả năng canonicalization của runtime. Chỉ kiểm chuỗi `mountPath == "/sensitive"` rất dễ bỏ sót path tương đương, mount chồng hoặc dữ liệu nằm ở đường khác.

Với workload bình thường, **ưu tiên danh sách đường mount được phê duyệt** theo service, không duyệt theo regex path chung chung hoặc “không chứa từ secret”. Kubelet cung cấp bảo vệ theo phiên bản cho một số vấn đề subPath, nhưng không có nghĩa một policy chỉ grep YAML đã đủ chắc chắn.

## 6. Pod Security Standards và Pod Security Admission

### 6.1. Các cấp PSS

| Cấp | Mục đích | Tác dụng đối với chủ đề bài |
| --- | --- | --- |
| `Privileged` | Không hạn chế theo chuẩn PSS | Không phù hợp làm mặc định cho app namespace |
| `Baseline` | Chặn cấu hình Pod nguy hiểm phổ biến | Cấm privileged containers và hostPath, hạn host namespace/capabilities nhất định |
| `Restricted` | Hardening mạnh hơn cho workload thông thường | Kế thừa Baseline; thêm non-root, no privilege escalation, seccomp, drop capabilities, volume type allowlist |

Ở các phiên bản Kubernetes có PSA, namespace labels có thể cấu hình:

~~~yaml
metadata:
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
~~~

- **`enforce`:** từ chối request Pod không hợp chuẩn theo policy/version.
- **`warn`:** gửi warning cho user khi request vi phạm.
- **`audit`:** gắn thông tin vi phạm vào audit theo cơ chế của cluster.

Có thể pin phiên bản policy bằng các nhãn `pod-security.kubernetes.io/enforce-version`, `warn-version` và `audit-version`, phù hợp version cluster; không tự gắn version tưởng tượng cho production. Với cluster managed, cần xác minh PSA đã được bật và exemption/namespace policy thực tế.

### 6.2. PSA chặn được và chưa chặn được điều gì?

**Có thể dựa vào PSS Baseline/Restricted để kiểm** nhiều cấu hình như privileged, host namespaces và hostPath. Restricted còn yêu cầu nhiều trường SecurityContext cho Linux theo phiên bản PSS.

**Không tự thay thế chính sách nội bộ** cho:

- PVC cụ thể được phép mount (`claimName`, data owner, namespace);
- Secret/ConfigMap cụ thể được phép đọc, mount path và mục đích;
- CSI driver/inline CSI attributes, StorageClass, PV backend và secrets provider;
- Tập đường mount writable được phê duyệt cho từng ứng dụng;
- `readOnlyRootFilesystem: true` cho mọi ứng dụng (**không phải** yêu cầu chung của PSS Restricted);
- Image digest, chữ ký, provenance và SBOM;
- Cloud IAM/workload identity/NetworkPolicy và quyền đổi namespace labels;
- Đảm bảo một writer khác không thay được dữ liệu đã mount.

Vì vậy PSA là **baseline có giá trị cao**, còn việc “chặn mount không được phê duyệt” thường cần policy engine/admission custom kết hợp RBAC và kiểm soát storage.

### 6.3. Kiểm Pod tạo từ Deployment/Job

Admission tại API server vẫn kiểm **Pod thực** được controller tạo; Pod vi phạm có thể khiến Deployment không chạy được dù object Deployment tồn tại. CI nên render và kiểm template trước, và admission phải làm lớp chặn cuối. Phải kiểm cả controllers khác như DaemonSet/StatefulSet/CronJob và các request update/ephemeralContainers phù hợp.

## 7. Thiết kế policy “deny by default, allow by evidence”

Một chính sách tốt không đơn thuần tìm chuỗi `privileged: true`. Nó xác định **đối tượng**, **trạng thái cấu hình** và **bối cảnh được phê duyệt**.

### 7.1. Ma trận yêu cầu tối thiểu

| Tiêu chí | Ứng dụng nghiệp vụ thông thường | Ngoại lệ hạ tầng được duyệt |
| --- | --- | --- |
| Privileged | Từ chối | Chỉ khi thật sự không thể thay bằng cách khác |
| Linux capabilities | Drop ALL; add hẹp khi có lý do | Allowlist capability/agent cụ thể |
| No-new-privileges | Bắt buộc `allowPrivilegeEscalation: false` | Ngoại lệ riêng, không áp mặc định |
| Host namespace | Từ chối `hostPID/hostIPC/hostNetwork` | Agent có owner, scope và node pool riêng |
| HostPath | Từ chối | Path/type/RO/container/service account được chỉ định |
| Container runtime socket | Từ chối | Không coi mount socket là giải pháp mặc định |
| Writable mounts | Chỉ đường cần thiết, quota/owner rõ | Review nguồn/backend/khả năng ảnh hưởng host |
| PVC | Chỉ claim được phê duyệt cho service | Bằng chứng phân vai writer/reader và data owner |
| Secret/projected token | Chỉ credential cần thiết, audience/rotation rõ | Không cấp theo tên namespace chung |
| Image | Digest + kiểm chữ ký/scan/SBOM theo pipeline | Quy trình khẩn cấp có phê duyệt |

**Đơn vị cấp ngoại lệ nên nhỏ:** namespace + service account + workload owner + loại volume/source + mount path + quyền RW/RO + thời hạn. Ngoại lệ chỉ theo tên namespace có thể bị tất cả workloads trong namespace lợi dụng.

### 7.2. Pseudocode policy không phụ thuộc engine

~~~text
ON Pod CREATE / relevant UPDATE:
  VERIFY namespace ownership, workload identity, required security profile
  DENY if hostPID, hostIPC, hostNetwork unless approved narrow exception

  FOR each container, initContainer, ephemeralContainer:
    DENY privileged unless explicit security-team approval
    DENY unauthorized Linux capability additions
    REQUIRE no privilege escalation and appropriate non-root settings
    REQUIRE approved seccomp and read-only rootfs per policy
    FOR each volumeMount:
      RESOLVE referenced volume name to source and resource/driver
      CHECK mountPath, subPath, readOnly and container identity
      DENY if source/path not in workload-specific allowlist

  FOR each volume:
    DENY hostPath for standard applications
    ALLOW PVC/Secret/ConfigMap/CSI only when approved for this workload
    CHECK projected sources, CSI attributes and storage classification

  IF policy is unavailable or cannot validate required conditions:
    FAIL CLOSED according to production availability/security design
  LOG decision, policy version, admission user and reason (no secrets)
~~~

Đây là **pseudocode**; không phải CEL/Rego/Kyverno có thể áp nguyên xi. Một admission policy chỉ nhìn Pod object không tự biết volume backend thật, OCI image signature hoặc mọi IAM permission. Muốn enforce những điều đó phải có policy nguồn ngoài, metadata tin cậy, registry verifier/CSI inventory và đánh giá riêng.

### 7.3. Kiểm trường hợp vắng field và defaulting

Manifest thường **không ghi tường minh** một trường mặc định. Ví dụ:

- `privileged` vắng thường tương ứng không bật privileged, nhưng policy phải giải nghĩa theo API/runtime thay vì coi mọi trường vắng là “unknown=allow”.
- `readOnlyRootFilesystem` vắng không phải `true`. Nếu tổ chức yêu cầu rootfs RO, cần khai rõ hoặc có mutation được duyệt.
- `volumeMounts[].readOnly` vắng thường mặc định false trong PodSpec; với một số volume nguồn intrinsically RO thì hành vi mount do plugin quyết định.
- `securityContext` vắng ở container có thể kế thừa một số thuộc tính Pod-level, nhưng capabilities/privileged/allowPrivilegeEscalation là cấu hình container level.
- Sidecar injection và admission mutation có thể thêm container/mount **sau khi Helm/Kustomize render**; phải xem object sau admission và runtime.

Không dùng phép kiểm kiểu “field chưa thấy thì PASS” cho policy bắt buộc.

### 7.4. Quyền sửa policy chính là một phần của threat model

Đối tượng được phép sửa namespace PSA labels, ValidatingAdmissionPolicy/Binding, webhook configurations hoặc GitOps controller có thể tác động trực tiếp tới hiệu lực kiểm soát. Hãy hạn RBAC/IAM, dùng review nhiều người cho thay đổi cấp cluster, áp audit và giám sát sai lệch (drift).

## 8. Bốn lớp thực thi policy trong vòng đời triển khai

### 8.1. Trước merge: policy-as-code trên manifest đã render

CI phải kiểm kết quả **sau khi render** Helm, Kustomize hay template:

~~~text
Source chart + values / Kustomize overlays
                 |
                 v
       Render thành Kubernetes YAML
                 |
                 v
  Schema validation + policy-as-code scan
                 |
                 v
         Evidence / status check
                 |
       Nếu FAIL → không merge/deploy
~~~

Nếu chỉ scan `values.yaml` riêng lẻ, một chart template có thể thêm hostPath hoặc privileged ở nơi không được reviewer nhìn thấy. Với multi-document YAML phải kiểm **mọi Pod template**, không chỉ tài liệu đầu tiên.

Công cụ thường dùng gồm Conftest/OPA, Kyverno CLI, kube-linter, kube-score, Trivy misconfiguration scanner hoặc công cụ tích hợp trong platform. Mỗi công cụ có phạm vi/schema khác nhau; phải test chính sách và pin phiên bản tool, không mặc định hai scanner luôn có cùng quyết định.

### 8.2. Khi deploy: API server admission

`kubectl apply --dry-run=server` gửi request qua API server để chạy các bước xác minh/mutation/admission **nếu được hỗ trợ**, nhưng không lưu object. Một bài kiểm dry-run có thể fail do RBAC, object schema, webhook không hỗ trợ dry-run hoặc thiếu context; cần đọc nguyên nhân, không biến mọi exit code khác 0 thành “đã chặn vì bảo mật”.

Khi deploy thật, Admission vẫn phải enforce để chặn:

- Người dùng tạo Pod trực tiếp ngoài pipeline;
- Controller sinh ra Pod từ template không đúng;
- Công cụ khác bypass bước scan CI;
- Sidecar/webhook mutation làm thay đổi bảo đảm;
- Thay đổi tài nguyên qua request khác mà chính sách cần xử lý.

### 8.3. Sau deploy: phát hiện cấu hình lệch và runtime exposure

Hệ thống cần kiểm định kỳ:

- Pod đang chạy có `privileged`, host namespaces, hostPath, socket/hostDevices?
- Có Pod/sidecar mới được mount Secret/PVC ngoài allowlist?
- Có một namespace chuyển từ `restricted` xuống `privileged` hoặc policy exemption được mở?
- Có ClusterRoleBinding/ServiceAccount nào mới được quyền tạo Pod đặc quyền?
- Runtime telemetry có syscall, network flow hoặc truy cập mount bất thường?

**Runtime monitoring không tự ngăn được Pod đã khởi chạy**; nó bù cho các khoảng trống, drift, ngoại lệ và các sự cố sau admission.

### 8.4. GitOps: desired state và live state

GitOps controller nên:

1. Theo dõi commit/PR được phê duyệt, verify artifact/image và policy results.
2. Deploy bằng ServiceAccount quyền hẹp, không dùng cluster-admin mặc định.
3. Reconcile nhưng không tự hạ policy để “đẩy cho xong”.
4. Báo rõ nếu Pod bị admission từ chối, giữ thông tin lý do và không chạy một Pod thay thế kém an toàn.
5. So sánh desired với live PodSpec sau mutation; audit thay đổi ngoài GitOps.

Đừng sửa live Pod để né policy rồi để GitOps tự khôi phục, và cũng đừng cho GitOps quyền thay admission policy nếu không có quy trình kiểm soát độc lập.

## 9. Static policy minh họa với Conftest/OPA Rego v1

Ví dụ này chỉ áp cho object **kind: Pod**. Trong production, phải mở rộng kiểm **tất cả** Pod templates từ Deployments, StatefulSets, DaemonSets, Jobs/CronJobs và mọi workload được tạo bởi operator. Nó không thay PSA hoặc kiểm mount nguồn.

~~~rego
package main

import rego.v1

deny contains msg if {
  input.kind == "Pod"
  some v in input.spec.volumes
  v.hostPath
  msg := sprintf("hostPath volume not allowed: %s", [v.name])
}

deny contains msg if {
  input.kind == "Pod"
  regular := object.get(input.spec, "containers", [])
  init := object.get(input.spec, "initContainers", [])
  ephemeral := object.get(input.spec, "ephemeralContainers", [])
  all_containers := array.concat(array.concat(regular, init), ephemeral)
  some c in all_containers
  object.get(object.get(c, "securityContext", {}), "privileged", false) == true
  msg := sprintf("privileged container not allowed: %s", [c.name])
}

deny contains msg if {
  input.kind == "Pod"
  input.spec.hostPID == true
  msg := "hostPID is forbidden"
}

deny contains msg if {
  input.kind == "Pod"
  input.spec.hostNetwork == true
  msg := "hostNetwork is forbidden"
}
~~~

**Giới hạn của rule này:** Cố ý minh họa cách xử lý volumes và **ba tập container**, không phải full PSS implementation. Chưa kiểm mọi host settings, capability additions, `allowPrivilegeEscalation`, image, mount allowlist hay controller Pod templates. Một cặp rule ở đây không đủ điều kiện gọi là “production-complete policy”. Phiên bản Conftest/OPA phải hỗ trợ Rego v1.

### 9.1. Kiểm một manifest trước khi vào cluster

~~~bash
# Chỉ chạy ở thư mục bài lab có hai file giả lập.
# policy/deny.rego chứa policy Rego ở trên.
conftest verify --policy policy
conftest test --policy policy allowed-pod.yaml

# Trường hợp dưới phải bị báo policy violation với tên rule phù hợp:
conftest test --policy policy forbidden-pod.yaml
~~~

Lệnh thứ ba **được mong đợi trả exit code khác 0** và in `hostPath volume not allowed` hoặc `privileged container not allowed`; đó là negative case, không phải lỗi cần bỏ kiểm. Nếu tool báo parse error, tải sai policy hoặc không đọc được file, **lab chưa PASS**. Việc Conftest in lỗi và exit nonzero chỉ có ý nghĩa khi xác minh đó là **deny rule đúng**.

### 9.2. Ví dụ workflow CI (cấu trúc tham khảo)

~~~yaml
jobs:
  validate-deployment:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<APPROVED_COMMIT_SHA>
      - name: Render manifests
        run: |
          helm template demo ./chart -f values-ci.yaml > rendered.yaml
      - name: Check policy
        run: |
          conftest test --policy policy rendered.yaml
      - name: Validate image provenance
        run: |
          echo "Integrate organization-approved digest/signature verification here"
~~~

Đây là **mẫu cấu trúc**, chưa phải GitHub Actions job chạy được ngay: cần cài và pin Helm/Conftest, chọn đúng chart/overlays, dùng commit SHA thực, và thay placeholder bước verify image bằng công cụ được phê duyệt. Không dùng `@main` hoặc quyền CI quá rộng. Nếu có nhiều manifests, đảm bảo bước Conftest nhìn thấy toàn bộ rendered documents và Pod templates.

## 10. Kubernetes ValidatingAdmissionPolicy: một ví dụ chặn PVC ngoài allowlist

Pod Security Admission có thể chặn hostPath, nhưng không tự kiểm **tên PVC**. `ValidatingAdmissionPolicy` (VAP) với biểu thức CEL là một cách bổ sung, nếu Kubernetes API version và admission controller trong cluster hỗ trợ.

**Ví dụ lab** dưới đây chỉ cấm PVC khác tên `approved-data` trong namespace có label sandbox. Nó **không kiểm** Secret, ConfigMap, projected sources, CSI driver hoặc mount path; cần mở rộng policy theo threat model trước production.

~~~yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: lab-approved-pvc-only
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["pods"]
  validations:
    - expression: >
        !has(object.spec.volumes)
        || object.spec.volumes.all(v,
          !has(v.persistentVolumeClaim)
          || v.persistentVolumeClaim.claimName == 'approved-data'
        )
      message: "Only PVC approved-data is authorized for this lab"
---
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: lab-approved-pvc-only-binding
spec:
  policyName: lab-approved-pvc-only
  validationActions:
    - Deny
  matchResources:
    namespaceSelector:
      matchLabels:
        security.training.example.com/pvc-allowlist: "enabled"
~~~

**Ý nghĩa:**

- `resourceRules` chọn các request Pod CREATE/UPDATE.
- `validations[].expression` duyệt các `volumes[]`. Nếu một volume là `persistentVolumeClaim`, `claimName` phải bằng tên được duyệt.
- `matchResources.namespaceSelector` chỉ áp binding cho các namespace có label training tương ứng.
- `validationActions: [Deny]` từ chối request vi phạm; `failurePolicy: Fail` làm lỗi xử lý policy thành quyết định từ chối theo semantics VAP.

**Giới hạn bảo mật quan trọng:** Đây là policy **theo tên**, không xác minh PVC `approved-data` thật sự thuộc dữ liệu được duyệt; một actor có quyền tạo/sửa PVC hoặc backend có thể làm thay đổi ý nghĩa tên đó. Hãy kết hợp RBAC cho PVC, StorageClass/CSI provisioning, quyền node/driver và ownership của dữ liệu. Binding/selector và quyền đổi namespace label cũng cần được bảo vệ; nếu user có quyền gỡ label training thì user có thể né policy ví dụ.

**Giới hạn API:** Policy này không tự xét `pods/ephemeralcontainers`, `volumeMounts` của từng container hoặc Pod templates ở controller; các kiểm soát cần được mở rộng. Không tự coi VAP này thay PSS Restricted hoặc secret authorization.

## 11. Lab A — kiểm thử chính sách tĩnh trước khi merge

**Mục tiêu:** Bảo đảm một Pod bình thường **PASS**, nhưng Pod có `privileged` hoặc `hostPath` **FAIL** với lý do cụ thể. Không cần Docker daemon hoặc cluster; chỉ cần Conftest/OPA phiên bản hỗ trợ Rego v1 và shell sandbox.

**Không** sử dụng policy tĩnh này để kết luận một workload production đã an toàn toàn diện. Nó chỉ chặn **các trường đã được viết rule** trên object `Pod`; nguồn YAML nhiều document và controller templates cần test mở rộng.

### Bước 1. Chuẩn bị thư mục riêng

~~~bash
set -euo pipefail
mkdir -p "$HOME/deployment-policy-lab/policy"
cd "$HOME/deployment-policy-lab"
conftest --version
~~~

Lưu các rule ở **Mục 9** thành `policy/deny.rego`. Không đặt các rule này ở repository production khi chưa có review/phê duyệt. Kiểm `conftest --version` và xác nhận công cụ hỗ trợ cú pháp `import rego.v1`.

### Bước 2. Tạo Pod được phép và Pod vi phạm

~~~bash
cat > allowed-pod.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: approved-lab-pod
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        privileged: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
YAML

# Chỉ dùng manifest này để TEST STATIC; tuyệt đối không apply thật.
cat > forbidden-pod.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: forbidden-lab-pod
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        privileged: true
      volumeMounts:
        - name: forbidden-host
          mountPath: /host-view
  volumes:
    - name: forbidden-host
      hostPath:
        path: /var/log
        type: Directory
YAML
~~~

**Giới hạn:** `forbidden-pod.yaml` có thể vi phạm nhiều quy định PSS. Chỉ kiểm bằng Conftest, không cần thực thi, không tạo Pod privileged. Đường host chỉ là ví dụ của một đường **không được cấp quyền**.

### Bước 3. Thêm unit tests cho rule Rego

~~~rego
# Lưu nội dung này vào policy/deny_test.rego
package main

import rego.v1

test_deny_privileged if {
  sample := {
    "kind": "Pod",
    "spec": {
      "containers": [
        {"name": "unsafe", "securityContext": {"privileged": true}}
      ]
    }
  }
  count(deny with input as sample) > 0
}

test_deny_hostpath if {
  sample := {
    "kind": "Pod",
    "spec": {
      "containers": [{"name": "app"}],
      "volumes": [{"name": "host", "hostPath": {"path": "/var/log"}}]
    }
  }
  count(deny with input as sample) > 0
}

test_allow_ordinary_pod if {
  sample := {
    "kind": "Pod",
    "spec": {
      "containers": [{"name": "safe", "securityContext": {"privileged": false}}]
    }
  }
  count(deny with input as sample) == 0
}
~~~

Đây là các unit tests nhỏ để kiểm rằng policy đang thực sự **deny** những trường muốn cấm và không deny mọi manifest. Nếu một test không chạy được, dừng và sửa test/policy trước khi tin kết quả scan.

### Bước 4. Chạy positive/negative tests

~~~bash
conftest verify --policy policy

# POSITIVE: được chấp nhận.
conftest test --policy policy allowed-pod.yaml

# NEGATIVE: có chủ đích phải fail vì hai rule cụ thể.
if output="$(conftest test --policy policy forbidden-pod.yaml 2>&1)"; then
  echo "FAIL: forbidden manifest passed policy" >&2
  exit 1
else
  printf '%s\n' "$output"
  if printf '%s\n' "$output" | grep -q 'hostPath volume not allowed' &&
     printf '%s\n' "$output" | grep -q 'privileged container not allowed'; then
    echo "PASS: both expected policy violations reported"
  else
    echo "FAIL: test failed for an unrelated reason" >&2
    exit 1
  fi
fi
~~~

**Kết quả PASS:** Unit tests đạt, manifest bình thường hợp lệ, và output Pod vi phạm nêu **đúng** cả `hostPath` lẫn `privileged`. Nếu không tìm thấy tool, parse Rego lỗi hoặc file YAML hỏng, **không** báo “security deny PASS” chỉ vì exit code khác 0.

### Bước 5. Mở rộng phạm vi kiểm thử

Thử thêm ba biến thể **không cần chạy**:

- Privileged nằm trong `initContainers` thay vì `containers`.
- HostPath có tên volume khác và mount ở path không chứa chữ `host`.
- Manifest là Deployment/Job có `spec.template.spec`: policy Mục 9 **chưa kiểm** nó và có thể cho PASS. Đây là trường hợp minh họa khoảng trống cần bổ sung các rule template hoặc scan Pod đã render đầy đủ.

**Tổng kết:** Static test tạo phản hồi sớm cho developer nhưng không phải enforcement cuối cùng. Với controller templates, thêm unit tests bao phủ mọi loại workload do tổ chức dùng.

## 12. Lab B — kind: Pod Security Admission chặn privileged và hostPath

**Mục tiêu:** Trên một cluster `kind` mới, tạo namespace có PSA `restricted`, xác minh Pod bình thường được API server **chấp nhận**, còn request Pod privileged/hostPath bị API server **từ chối** mà **không tạo Pod nguy hiểm**.

**Điều kiện:** `kind`, Docker/container engine được kind hỗ trợ, `kubectl`, Bash/WSL/Linux/macOS, network tải node/image, RAM đủ cho cluster thử nghiệm. Kiểm lại Kubernetes version và PSA support của kind. Không thực hiện những lệnh này với cluster công ty.

### Bước 1. Tạo cluster riêng không trùng tên

~~~bash
set -euo pipefail
LAB_CLUSTER="admission-mount-lab"
CTX="kind-$LAB_CLUSTER"

if kind get clusters | grep -Fxq "$LAB_CLUSTER"; then
  echo "STOP: cluster name already exists; use a unique name" >&2
  exit 1
fi

kind create cluster --name "$LAB_CLUSTER"
kubectl --context "$CTX" get nodes -o wide
kubectl --context "$CTX" api-resources | grep -E '^pods[[:space:]]'
~~~

**An toàn:** Kind có thể đổi current kubeconfig context. Từ bước này **mọi lệnh Kubernetes phải có `--context "$CTX"`** và chỉ thực hiện khi cluster đúng là cluster mà bạn vừa tạo.

### Bước 2. Tạo namespace PSA Restricted

~~~bash
cat > ns.yaml <<'YAML'
apiVersion: v1
kind: Namespace
metadata:
  name: mount-control-lab
  labels:
    owner: admission-mount-lab
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
YAML

kubectl --context "$CTX" apply -f ns.yaml
kubectl --context "$CTX" get namespace mount-control-lab --show-labels
~~~

Gắn nhãn namespace chỉ trong kind sandbox. Trên production phải đánh giá tác động các workloads trước khi bật `enforce=restricted` và bảo vệ quyền sửa namespace labels.

### Bước 3. Tạo Pod an toàn để kiểm case cho phép

~~~bash
cat > good-pod.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: secure-demo
  namespace: mount-control-lab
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
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: scratch
          mountPath: /work
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 16Mi
YAML

kubectl --context "$CTX" apply --dry-run=server -f good-pod.yaml
kubectl --context "$CTX" apply -f good-pod.yaml
kubectl --context "$CTX" -n mount-control-lab wait \
  --for=condition=Ready pod/secure-demo --timeout=180s
~~~

**Kỳ vọng:** Pod Ready với non-root identity, không privileged, rootfs RO và scratch volume riêng. Nếu bị image pull failure, điều đó **không chứng minh** admission lỗi; tách kết quả dry-run được nhận khỏi lỗi scheduling/runtime.

### Bước 4. Negative case A: privileged, chỉ dry-run server

~~~bash
cat > bad-privileged.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: forbidden-privileged
  namespace: mount-control-lab
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        privileged: true
YAML

# Không apply bình thường; chỉ dry-run.
if output="$(kubectl --context "$CTX" apply --dry-run=server \
  -f bad-privileged.yaml 2>&1)"; then
  echo "FAIL: PSA accepted privileged configuration" >&2
  exit 1
else
  printf '%s\n' "$output"
  if printf '%s\n' "$output" | grep -Eqi 'violates PodSecurity.*privileged'; then
    echo "PASS: PSA rejected privileged Pod"
  else
    echo "FAIL: rejected for unrelated reason; investigate" >&2
    exit 1
  fi
fi
~~~

**Kỳ vọng:** API server trả thông báo Pod vi phạm policy Restricted, gồm `privileged`. Một lỗi do thiếu RBAC, sai context hoặc API server không kết nối **không phải** PASS.

### Bước 5. Negative case B: hostPath, chỉ dry-run server

~~~bash
cat > bad-hostpath.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: forbidden-hostpath
  namespace: mount-control-lab
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: host-logs
          mountPath: /host-logs
          readOnly: true
  volumes:
    - name: host-logs
      hostPath:
        path: /var/log
        type: Directory
YAML

# Dùng readOnly vẫn không khiến hostPath được PSA Restricted cho phép.
if output="$(kubectl --context "$CTX" apply --dry-run=server \
  -f bad-hostpath.yaml 2>&1)"; then
  echo "FAIL: PSA accepted hostPath configuration" >&2
  exit 1
else
  printf '%s\n' "$output"
  if printf '%s\n' "$output" | grep -Eqi 'violates PodSecurity.*hostPath'; then
    echo "PASS: PSA rejected hostPath even with readOnly mount"
  else
    echo "FAIL: rejection was not a hostPath policy violation" >&2
    exit 1
  fi
fi
~~~

**Điểm cần hiểu:** PSS Baseline và Restricted chặn `hostPath` cho các app Pods; `readOnly: true` là biện pháp giảm tác động **trong trường hợp mount đã được phép**, không phải quyền miễn trừ khỏi tiêu chuẩn.

### Bước 6. Quan sát bằng chứng mà không chạy Pod vi phạm

~~~bash
kubectl --context "$CTX" -n mount-control-lab get pods -o wide
kubectl --context "$CTX" -n mount-control-lab get events \
  --sort-by=.lastTimestamp

# Không có hai Pod forbidden thật vì chỉ dry-run server.
kubectl --context "$CTX" -n mount-control-lab get pod forbidden-privileged
kubectl --context "$CTX" -n mount-control-lab get pod forbidden-hostpath
~~~

Hai lệnh `get pod forbidden-*` cuối dự kiến trả NotFound; đây là **quan sát sự vắng mặt**, không phải lỗi cần tạo Pod. Việc không thấy Pod chỉ chứng minh không có object được lưu với tên đó; kết luận PSA đúng phải dựa trên **thông báo deny từ admission** ở các bước trên.

**Chưa xóa cluster** nếu sẽ làm Lab C. Nếu chỉ làm Lab B, dọn bằng `kind delete cluster --name admission-mount-lab`, không xóa namespace/Node nào của cluster khác.

## 13. Lab C — admission allowlist PVC ngoài phạm vi Pod Security Standards

**Mục tiêu:** Trên **cùng cluster kind của Lab B**, bổ sung một VAP để chặn mount PVC tên `unapproved-data` trong khi cho phép tham chiếu `approved-data`. Tất cả Pod thử nghiệm chỉ dùng `--dry-run=server`; **không tạo PVC thật, không mount dữ liệu thật**.

**Yêu cầu:** API server hỗ trợ `admissionregistration.k8s.io/v1` cho ValidatingAdmissionPolicy/Binding và tài khoản kind admin của bạn có quyền tạo hai cluster-scoped policy objects. Nếu không hỗ trợ API, **dừng lab C** và ghi giới hạn phiên bản; không cài admission controller hay mở quyền trên cluster production để làm bài.

### Bước 1. Xác minh cluster và API support

~~~bash
CTX="kind-admission-mount-lab"
kubectl --context "$CTX" get namespace mount-control-lab

kubectl --context "$CTX" api-resources \
  --api-group=admissionregistration.k8s.io | grep -E \
  'validatingadmissionpolic(ies|ybindings)'
~~~

Nếu lệnh không hiển thị cả `ValidatingAdmissionPolicy` và `ValidatingAdmissionPolicyBinding`, **không** tiếp tục. Không dùng một tên API version cũ như một cách tự vượt chính sách.

### Bước 2. Dán policy Mục 10 vào file ở thư mục lab

~~~bash
cat > vap.yaml <<'YAML'
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: lab-approved-pvc-only
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["pods"]
  validations:
    - expression: >
        !has(object.spec.volumes)
        || object.spec.volumes.all(v,
          !has(v.persistentVolumeClaim)
          || v.persistentVolumeClaim.claimName == 'approved-data'
        )
      message: "Only PVC approved-data is authorized for this lab"
---
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: lab-approved-pvc-only-binding
spec:
  policyName: lab-approved-pvc-only
  validationActions:
    - Deny
  matchResources:
    namespaceSelector:
      matchLabels:
        security.training.example.com/pvc-allowlist: "enabled"
YAML

kubectl --context "$CTX" apply --dry-run=server -f vap.yaml
kubectl --context "$CTX" apply -f vap.yaml
kubectl --context "$CTX" get validatingadmissionpolicy \
  lab-approved-pvc-only
kubectl --context "$CTX" get validatingadmissionpolicybinding \
  lab-approved-pvc-only-binding
~~~

**Giới hạn quyền:** Những tài nguyên này **cluster-scoped**, vì vậy chỉ chạy trong kind do bạn tự tạo. Người có quyền sửa policy/binding trên cluster thật có thể thay đổi hiệu lực deny; production cần review, RBAC và GitOps ownership.

### Bước 3. Bật binding cho **namespace lab**

~~~bash
kubectl --context "$CTX" label namespace mount-control-lab \
  security.training.example.com/pvc-allowlist=enabled

kubectl --context "$CTX" get namespace mount-control-lab --show-labels
~~~

Nếu một user được phép gỡ label này, họ có thể **tránh** policy ví dụ bằng cách thay namespace metadata. Trong production, selector/param binding phải kết hợp quyền sửa namespace labels, hoặc dùng phạm vi ràng buộc không để tenant tự kiểm soát.

### Bước 4. Manifest Pod tham chiếu PVC được duyệt

~~~bash
cat > approved-pvc-pod.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: approved-pvc-probe
  namespace: mount-control-lab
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
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: reports
          mountPath: /reports
          readOnly: true
  volumes:
    - name: reports
      persistentVolumeClaim:
        claimName: approved-data
        readOnly: true
YAML

kubectl --context "$CTX" apply --dry-run=server -f approved-pvc-pod.yaml
~~~

**Kỳ vọng:** API server cho phép request xét về PSS và CEL policy. PVC `approved-data` **chưa cần tồn tại** để kiểm một PodSpec được chấp nhận qua dry-run; nếu tạo Pod thật mà claim chưa tồn tại, Pod có thể Pending. **Không tạo PVC thật trong lab này.**

### Bước 5. Negative test: tên PVC khác allowlist

~~~bash
# Tạo manifest khác tên claim và Pod, nhưng giữ nguyên hardened PodSpec.
sed \
  -e 's/name: approved-pvc-probe/name: forbidden-pvc-probe/' \
  -e 's/claimName: approved-data/claimName: unapproved-data/' \
  approved-pvc-pod.yaml > unapproved-pvc-pod.yaml

# Chỉ dry-run; request vi phạm phải bị chặn bởi VAP.
if output="$(kubectl --context "$CTX" apply --dry-run=server \
  -f unapproved-pvc-pod.yaml 2>&1)"; then
  echo "FAIL: unapproved PVC was accepted" >&2
  exit 1
else
  printf '%s\n' "$output"
  if printf '%s\n' "$output" | grep -Fq \
    'Only PVC approved-data is authorized for this lab'; then
    echo "PASS: custom VAP denied unapproved PVC"
  else
    echo "FAIL: rejected for reason other than custom PVC policy" >&2
    exit 1
  fi
fi
~~~

**Ý nghĩa:** Pod `unapproved-pvc-pod` không có privileged, hostPath hoặc các lỗi PSS đã cố ý tránh. Nếu bị từ chối vì thông điệp của **custom VAP**, đây là bằng chứng rằng policy chặn loại truy cập mà PSS không kiểm theo tên.

### Bước 6. Biên giới của kết quả PASS

Lab này **chỉ** chứng minh admission policy so sánh tên PVC trong một namespace matching label:

- Không chứng minh PVC `approved-data` có thực, đúng chủ sở hữu, đúng StorageClass hoặc backend an toàn.
- Không xét `projected.sources[].secret`, `secret.secretName`, `csi.driver` hay quyền mount của từng container.
- Không xét việc một actor có thể tạo/đổi PVC dưới tên được duyệt hoặc dùng một path khác để đọc dữ liệu.
- Không xét external data, thay đổi cluster-scoped policy, namespace labels hoặc cloud IAM.
- Không chứng minh một Pod có thể khởi chạy sau khi được admission chấp nhận: scheduler, PVC binding, image pull và runtime còn có thể fail.

### Bước 7. Dọn đúng cluster thử nghiệm

~~~bash
# Chỉ xóa cluster kind tự tạo; VAP và binding bị xóa theo cluster.
kind delete cluster --name admission-mount-lab
~~~

Tránh dùng `kubectl delete validatingadmissionpolicies --all` hoặc `kubectl delete namespaces --all`, vì các lệnh phạm vi rộng có thể làm mất policy/tài nguyên không liên quan.

## 14. Lab D — audit read-only trên cluster được cấp quyền

**Mục tiêu:** Tạo báo cáo các Pod đã chạy có privileged, hostPath hoặc mount PVC, để chọn các trường hợp cần kiểm sâu. Lab D chỉ dùng API GET/LIST, không thay đổi cấu hình cluster. Chạy trên namespace/cluster bạn có quyền đọc; nếu RBAC không cho `-A` thì chỉ dùng `-n APPROVED_NAMESPACE`.

### 14.1. Kiểm context, phạm vi và quyền

~~~bash
kubectl config current-context
kubectl auth can-i list pods --all-namespaces
kubectl auth can-i list namespaces
~~~

**Không** nâng quyền lên cluster-admin chỉ để chạy inventory. Trong trường hợp bạn không có quyền đọc toàn cluster, nhờ platform owner cung cấp báo cáo hoặc audit đúng namespace được phép; ghi rõ giới hạn quan sát.

### 14.2. Liệt kê container có privileged

~~~bash
kubectl get pods -A -o json |
  jq -r '
    .items[] as $p |
    (
      [$p.spec.containers[]?]
      + [$p.spec.initContainers[]?]
      + [$p.spec.ephemeralContainers[]?]
    )[] as $c |
    select($c.securityContext.privileged == true) |
    [
      $p.metadata.namespace,
      $p.metadata.name,
      $c.name,
      "privileged=true"
    ] | @tsv
  '
~~~

**Đọc kết quả:** Không có dòng nào là điều mong muốn đối với namespace app, nhưng chưa chứng minh mọi namespace an toàn: các cấu hình nguy hiểm khác (capabilities/host namespaces/mounts) chưa được xét. Một DaemonSet platform có quyền ngoại lệ có thể hiện trong báo cáo; xác minh chủ sở hữu và approval.

### 14.3. Liệt kê hostPath volumes

~~~bash
kubectl get pods -A -o json |
  jq -r '
    .items[] as $p |
    $p.spec.volumes[]? |
    select(.hostPath != null) |
    [
      $p.metadata.namespace,
      $p.metadata.name,
      .name,
      .hostPath.path,
      (.hostPath.type // "-")
    ] | @tsv
  '
~~~

**Chú ý:** `hostPath` trực tiếp không phải mọi đường truy cập host/backend. Một PV có hostPath hoặc một CSI driver có quyền host riêng có thể lộ dữ liệu qua PVC mà PodSpec chỉ hiển thị `persistentVolumeClaim`. Điều tra PV/CSI riêng theo quyền và quy trình storage.

### 14.4. Liệt kê PVC references

~~~bash
kubectl get pods -A -o json |
  jq -r '
    .items[] as $p |
    $p.spec.volumes[]? |
    select(.persistentVolumeClaim != null) |
    [
      $p.metadata.namespace,
      $p.metadata.name,
      .name,
      .persistentVolumeClaim.claimName,
      ((.persistentVolumeClaim.readOnly // false) | tostring)
    ] | @tsv
  '
~~~

Sau đó đối chiếu với manifest `volumeMounts[]` của từng container, owner/data classification, RoleBindings có thể tạo Pod, PVC/PV backend và những Pod khác cùng mount. **Không** kết luận một PVC là không được phê duyệt chỉ từ tên của nó; dùng danh mục được tổ chức quản lý.

### 14.5. Kiểm cấu hình một Pod đáng ngờ

~~~bash
NS="APPROVED_NAMESPACE"
POD="APPROVED_POD_NAME"

kubectl get pod -n "$NS" "$POD" -o yaml
kubectl describe pod -n "$NS" "$POD"

# Tổng hợp host namespace flags và Pod volumes:
kubectl get pod -n "$NS" "$POD" -o json |
  jq '{
    pod: .metadata.name,
    namespace: .metadata.namespace,
    hostNetwork: (.spec.hostNetwork // false),
    hostPID: (.spec.hostPID // false),
    hostIPC: (.spec.hostIPC // false),
    volumes: .spec.volumes,
    containers: [
      .spec.containers[] |
      {name, securityContext, volumeMounts}
    ]
  }'
~~~

Không xuất nguyên môi trường ứng dụng, token hoặc nội dung Secret. PodSpec có thể chứa tên internal systems, path/data classification nhạy cảm; chỉ lưu báo cáo trong nơi nội bộ phù hợp.

### 14.6. Kết luận của bốn lab

| Lab | Kết quả cần chứng minh | Điều không được suy diễn |
| --- | --- | --- |
| A — static Conftest | Rule deny đúng trường, Pod an toàn qua kiểm tĩnh | Không bao phủ mọi controller/runtime chỉ với một Rego rule |
| B — PSA trên kind | Pod tốt được nhận, privileged/hostPath bị chặn bởi policy | Không chứng minh PVC/Secret allowlist đã enforce |
| C — custom VAP | PVC ngoài danh sách bị CEL policy từ chối | Không chứng minh data owner/CSI/backend của PVC được phê duyệt |
| D — audit read-only | Có inventory Pod/container/hostPath/PVC thực tế trong phạm vi đọc | Không thay thế admission, runtime integrity hoặc audit cloud |

## 15. Các con đường vượt kiểm soát dễ bị bỏ sót

### 15.1. Kubernetes controller templates và object sau mutation

Một pipeline chỉ kiểm Pod trực tiếp sẽ bỏ sót:

- `Deployment.spec.template.spec`, `StatefulSet.spec.template.spec`, `DaemonSet.spec.template.spec`;
- `Job.spec.template.spec`, `CronJob.spec.jobTemplate.spec.template.spec`;
- Pod templates do operator/custom controller hoặc Helm chart tạo;
- Init containers và ephemeral containers;
- Containers được chèn bởi mutating admission webhook hoặc service mesh sidecar injection.

**Hành động:** Trong CI, render tất cả manifests và lint nhiều API types. Trên API server, enforce vào Pod CREATE và các subresources/operations liên quan theo khả năng policy engine; ngoài ra kiểm objects sau admission/mutation và cả Pod runtime. Một policy chỉ lọc `kind: Pod` có thể bỏ qua manifest Deployment trước merge, dù Pod thật cuối cùng sẽ bị chặn ở admission.

### 15.2. Cấu hình trực tiếp `nodeName`, scheduler hoặc namespace ngoại lệ

`spec.nodeName` có thể bỏ qua cơ chế scheduling thông thường. Nếu policy chỉ dựa trên taints/affinity để bảo vệ node pool, actor có quyền tạo Pod có thể phá giả định đó. Cần admission/RBAC đánh giá `nodeName`, custom schedulers, Pod binding và quyền sử dụng node pools.

Tương tự, một namespace có `pod-security.kubernetes.io/enforce=privileged` hoặc nằm trong PSA exemptions có thể không bị cùng mức deny. **Không** chỉ audit PodSpec; audit namespace labels, admission plugin configuration, webhook exclusions và cluster-admin quyền thay chúng.

### 15.3. Đường mount gián tiếp qua PVC/PV/CSI

PSA hạn trực tiếp `hostPath` trong Pod, nhưng một user có quyền tạo PVC hoặc PV (tùy role) có thể có nhiều đường chạm tới storage backend. Nhiều cloud CSI drivers có credentials và node-level privileges; việc một Pod mount PVC không cho biết backend thực tế chứa dữ liệu gì hoặc ai quản lý nó.

**Các kiểm soát liên quan:**

1. Giới hạn ai tạo PVC/PV, StorageClass và snapshot;
2. Dùng approved StorageClasses/CSI drivers và đúng reclaim policies;
3. Kiểm volume ownership, RWO/RWOP/RWX semantics, ACL, backup/encryption và IAM;
4. Hạn service account được tạo Pod tham chiếu một claim nhất định;
5. Kiểm các writer khác trên cùng backend, không chỉ mount trong một Pod.

RBAC Kubernetes không có một quyền “use PVC cụ thể” tổng quát ở field PodSpec chỉ vì Pod muốn tham chiếu claim đó; để ràng buộc **Pod nào được mount claim nào**, thường cần admission custom và quy trình ownership tương ứng.

### 15.4. Bí mật qua environment hoặc projected sources

Chính sách chỉ tìm `volumes[].secret` sẽ bỏ sót:

- `env[].valueFrom.secretKeyRef`;
- `envFrom[].secretRef`;
- `volumes[].projected.sources[].secret`;
- CSI Secrets Store/driver-specific secret objects;
- Token Kubernetes/cloud trong file, image layers, config hoặc biến môi trường.

Tránh lưu secret thật vào ConfigMap hoặc image để vượt volume allowlist. Chính sách phải bảo vệ **mọi cách cấp credential** và kết hợp Secrets RBAC/IAM, audit, rotation và chính sách egress. Một Secret được mount RO vẫn có thể bị exfiltrate nếu tiến trình bị chiếm.

### 15.5. Sidecar injection và các container phụ

Nếu service mesh, logging agent hay security agent tự chèn sidecar sau khi CI render manifest, kiểm lại:

- Sidecar image source/digest có đáng tin?
- Sidecar có `privileged`, capabilities, mounts hoặc API token không?
- Sidecar có được phép đọc volume/app secrets không?
- Admission policy được áp sau mutation theo thứ tự phù hợp?
- API audit có ghi ai cấu hình injection không?

Không mặc định “container hạ tầng do platform chèn” được miễn mọi kiểm soát. Exception phải có scope, owner và kiểm chứng.

### 15.6. Docker Compose và non-Kubernetes deployments

Trên Docker/Compose, không có PSA của Kubernetes. Cần kiểm build/deploy configs:

~~~yaml
services:
  web:
    image: registry.example.invalid/team/web@sha256:<APPROVED_DIGEST>
    user: "10001:10001"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    tmpfs:
      - /tmp:size=16m
    volumes:
      - ./approved-config:/etc/app-config:ro
~~~

Đây là **mẫu triển khai** chưa chạy được vì image digest placeholder và thư mục config chưa có. Không thêm `privileged: true`, `pid: host`, `network_mode: host`, `devices` hoặc bind mount daemon socket cho ứng dụng thường. `read_only: true` không khóa các volumes RW. Phải kiểm quyền host path, userns/rootless khác nhau và cấu hình engine thực tế.

### 15.7. Windows và HostProcess containers

Các rule Linux như seccomp/capabilities/`allowPrivilegeEscalation` không có cùng ý nghĩa trên Windows. `windowsOptions.hostProcess: true` có rủi ro truy cập host và được PSS/PSA kiểm theo phiên bản phù hợp. Nếu cluster hỗn hợp Linux/Windows, CI/admission phải hiểu `spec.os.name`, tránh coi rule Linux không áp dụng đồng nghĩa Windows an toàn.

## 16. Rollout chính sách từ quan sát tới chặn thật

### 16.1. Đừng bật fail-closed mà không có đường khắc phục

Trên hệ thống có workload lịch sử, một cổng deny mới có thể làm Job không chạy, Deployment rollout thất bại hoặc tác động log/monitoring agents. Lộ trình kiểm soát cần vừa giảm rủi ro vừa giữ service continuity.

**Giai đoạn 1 — Inventory:** Thu thập tài nguyên, image, securityContext, host access, volume sources, service owners và exception hiện có. Phân loại data sensitivity và mức tin cậy workload.

**Giai đoạn 2 — Warn/Audit:** Bật chế độ `warn`/`audit` khi hệ thống hỗ trợ; chạy CI gate trên pull request; tổng hợp những ứng dụng còn vi phạm và lý do cần điều chỉnh.

**Giai đoạn 3 — Enforce trên sandbox/canary:** Dùng namespace thử nghiệm/đội tiên phong, chạy positive/negative tests, xác minh thay đổi không làm vô hiệu workload/monitoring.

**Giai đoạn 4 — Enforce theo trust tier:** Chặn ở namespaces ứng dụng trước, giữ exceptions cực hẹp cho hạ tầng; phối hợp GitOps, RBAC, availability và rollback policy có kiểm soát.

**Giai đoạn 5 — Continuous evidence:** Kiểm drift, audit violations, phát hiện actor sửa policy, đánh giá image/mount trong runtime và xem xét exceptions định kỳ.

### 16.2. Chỉ tiêu đo lường

| Chỉ số | Câu hỏi vận hành | Cách diễn giải |
| --- | --- | --- |
| Số Pod/namespace vi phạm | Còn cấu hình nguy hiểm nào trong phạm vi quản lý? | Phân loại theo owner và severity, không chỉ đếm |
| Tỷ lệ manifests pass CI | Quyền nguy hiểm được bắt trước merge tới đâu? | Đo cả false negative/false positive bằng unit tests |
| Admission denies theo policy | Có actor cố tạo Pod không được phép? | Review mẫu request và nguồn credential, không lưu secrets |
| Thời gian xử lý exception | Có ngoại lệ tồn tại vô hạn không? | Ngoại lệ phải có TTL/owner/review |
| Drift sau deployment | Desired manifest khác live Pod ở đâu? | Kiểm mutation và patch ngoài GitOps |
| Runtime host mount exposure | Có Pod đang giữ hostPath/socket/device? | Số trường hợp được phê duyệt và chưa phê duyệt |
| Thời gian khôi phục rollout | Policy có làm gián đoạn kéo dài không? | Cân bằng fail-closed với capacity/DR được duyệt |

### 16.3. Fail closed và webhooks

Với validating webhook hoặc VAP, `failurePolicy: Fail` có thể từ chối request khi policy engine lỗi theo semantics của nguồn tương ứng. Đây là lựa chọn an toàn khi nguy cơ đặc quyền cao nhưng cần:

- High availability cho admission service và cấu hình timeout hợp lý;
- Monitoring latency/error rate của webhook;
- Kế hoạch change window/rollback có phê duyệt;
- Phân loại namespace/platform agents cần exception nếu thật sự cần;
- Kiểm chứng không tạo đường bypass khi webhook mất kết nối.

Không tự đổi sang `Ignore` để “chữa” outage mà không đánh giá rủi ro. Một policy fail-open có thể cho phép chính Pod nguy hiểm mà hệ thống được xây dựng để ngăn.

## 17. Quy trình ngoại lệ cho tác vụ hạ tầng thực sự cần đặc quyền

Một số công việc như CNI/CSI node plugins, monitor kernel hoặc node agents có thể cần khả năng host đặc biệt. Mục tiêu không phải phủ nhận nhu cầu đó mà là **ngăn cấp nhầm sang workloads thường**.

### 17.1. Mẫu phiếu ngoại lệ

| Trường | Nội dung bắt buộc |
| --- | --- |
| Owner và lý do | Team, ticket, service, threat model, tại sao cách ít quyền hơn không đáp ứng |
| Workload identity | Namespace, ServiceAccount, image digest/signature, release approvers |
| Đặc quyền cụ thể | `privileged` hay capability/host flag nào, chỉ rõ từng trường |
| Mount | Volume source, path, type, RW/RO, data classification và backend owner |
| Vị trí | Node pool/RuntimeClass/cluster được phép, không lan qua shared node |
| Chính sách bù | Network egress, LSM/seccomp nếu phù hợp, host hardening, audit |
| Thời hạn | Ngày hết hiệu lực, người review lại, rollback plan |
| Bằng chứng | Test chỉ đúng use case được cấp, không mở thêm đường vào host |

### 17.2. Nếu buộc phải sử dụng hostPath

Đánh giá lần lượt:

1. Có thể thay hostPath bằng Secret/ConfigMap/PVC, Downward API, Kubernetes API hoặc CSI driver được quản trị không?
2. Có thể tách chức năng cần host access thành node agent riêng với đặc quyền nhỏ hơn không?
3. Nếu vẫn cần, có thể giới hạn path đúng đối tượng, mount RO và cấm device/socket không?
4. Node agent có thể nằm trên pool riêng, giảm co-residency với workload ít tin cậy không?
5. Ai giữ quyền sửa mount, image và ServiceAccount của agent?
6. Runtime detection/audit có theo dõi thay đổi host file hoặc daemon API không?

**Không áp dụng mặc định một ngoại lệ hostPath dạng wildcard** vì `pathPrefix: /`, tên ServiceAccount chung, hoặc namespace “platform” không được quản trị đúng sẽ mở rộng ranh giới quá mức. Tùy engine, policy phải kiểm field path, type, RO, container, volume source và đồng bộ với kubelet behavior.

### 17.3. Cấm mount socket không đủ nếu admin quyền cao đã bị chiếm

Người có quyền cluster-admin hoặc quản trị cloud/node có thể thay admissions, patch workloads, tạo DaemonSet privileged hoặc truy cập dữ liệu bằng đường khác. Tách nhiệm vụ quản trị, approval/quyền break-glass và audit ngoài cluster là cần thiết. Nếu threat model coi cluster-admin là adversary, phải đánh giá cluster/account tách biệt chứ không chỉ một admission policy trong cùng cluster.

## 18. Phát hiện và ứng phó khi một Pod có quyền hoặc mount trái phép

### 18.1. Những tín hiệu cần cảnh báo

- Pod mới có `securityContext.privileged: true`, `capabilities.add` nguy hiểm hoặc `allowPrivilegeEscalation: true`.
- Pod/DaemonSet mới bật `hostPID`, `hostNetwork`, `hostIPC` hoặc gắn hostPath ngoài allowlist.
- Khai `/var/run/docker.sock`, `/run/containerd/containerd.sock`, host credential directories, node-specific device paths hoặc biến thể runtime socket.
- App đột nhiên mount Secret/PVC/CSI driver không thuộc data access matrix.
- Namespace bị hạ từ `restricted` xuống `baseline/privileged` hoặc webhook/ValidatingAdmissionPolicy bị tắt.
- CI policy test bị bỏ qua, đổi đường quét khiến rendered Pod templates không còn được kiểm.
- Runtime logs báo process truy cập device, host file, filesystem khác hoặc network/cloud API không phù hợp với chức năng.
- Kubernetes API audit xuất hiện actor lạ có quyền sửa Pod, admission bindings, Namespace, ServiceAccounts hoặc PV/CSI resources.

### 18.2. Quy trình xử lý chuẩn

1. **Triage:** xác định namespace, Pod, controller, image digest, node, ServiceAccount, thời điểm create/patch, ai thực hiện API request, chính sách nào đáng lẽ phải chặn.
2. **Giữ bằng chứng:** lưu API audit record, admission response, PodSpec được API server chấp nhận, GitOps commit, CI policy result, image provenance, node/CSI/runtime telemetry; không lưu token/Secret values trong báo cáo.
3. **Đo tác động:** liệt kê containers/init/ephemeral containers, host namespaces, capabilities, volume sources và mounts; nếu có hostPath/socket, xem node nào bị lộ và các Pod đồng trú.
4. **Giảm thiểu có phê duyệt:** tạm khóa đường tạo Pod vi phạm, giảm egress/credential, cách ly workload hoặc node theo incident runbook; đánh giá ảnh hưởng availability trước khi xóa/drain.
5. **Xác minh backend:** xem Secret/PVC/CSI/host files có bị đọc/ghi/xóa hay không, có bản snapshot/backup, cloud IAM/Node credentials bị lộ không.
6. **Khôi phục:** sửa template/values, RBAC/admission/allowlist; redeploy từ image digest đã xác minh; khi có nguy cơ node compromise, ưu tiên reprovision node đáng tin thay vì chỉ sửa YAML.
7. **Kiểm chứng deny:** dùng cùng negative manifest qua server-side dry-run trên sandbox/canary; kiểm policy logs và đảm bảo Pod không có quyền ngoài phạm vi tiếp tục chạy.
8. **Đóng sự cố:** owner, root cause, thời hạn từ lúc cấu hình có hiệu lực, dữ liệu/credentials cần rotate, lessons learned, bổ sung CI/admission test và detection.

### 18.3. Ví dụ tình huống: mount socket xuất hiện sau một lần nâng chart

Một chart phiên bản mới thêm:

~~~yaml
volumes:
  - name: engine
    hostPath:
      path: /run/containerd/containerd.sock
      type: Socket
~~~

**Không chạy manifest này.** Nếu container có thể tương tác socket, đây có thể là quyền điều khiển runtime ở node. Quy trình xử lý:

1. Truy ngược PR/chart revision và người approve; kiểm CI đã render chart hay chỉ scan values file.
2. Tìm mọi Pod/DaemonSet sử dụng volume `engine`, mọi mounts tới nó và node mà Pod chạy.
3. Kiểm PSA/admission exceptions: vì sao hostPath không bị chặn?
4. Cô lập/khắc phục theo mức ảnh hưởng; nếu có dấu hiệu sử dụng socket, điều tra toàn node và những workloads cùng node.
5. Bổ sung rule deny hostPath **theo volume source**, không chỉ dựa trên tên `docker.sock`.
6. Kiểm negative tests với cả containerd/CRI-O socket paths, symlink/alias paths và những đường socket mà platform thực dùng.

### 18.4. Tình huống: Pod mount PVC “đúng tên” nhưng sai chủ sở hữu

Một VAP chỉ so `claimName=approved-data` có thể PASS nếu actor trong namespace có thể tạo hoặc thay PVC mang tên này. Do đó cần xem ai có quyền quản lý claim, owner metadata đáng tin và backend; kiểm snapshot/restore và storage class. **Sửa policy theo tên không tự khôi phục được dữ liệu đã bị truy cập**.

### 18.5. Tình huống: fail-open admission trong outage

Nếu webhook lỗi nhưng `failurePolicy: Ignore`, request Pod có thể đi tiếp dù chưa được policy xác thực. Phải:

- Xác định thời gian lỗi, scope webhook và các Pod đã được tạo trong khoảng đó;
- Audit những Pod vừa tạo có privilege/mount rủi ro;
- Khôi phục chính sách, ưu tiên HA/monitoring;
- Quyết định remediation và thông báo security/SRE theo incident severity.

Không gộp “webhook healthy trở lại” với “mọi Pod tạo lúc outage đều an toàn”.

## 19. Checklist nghiệm thu trước khi release

| Nhóm | Câu hỏi kiểm tra | Minh chứng PASS |
| --- | --- | --- |
| Image/supply chain | Image có digest, scan, SBOM/chữ ký và provenance theo policy? | Artifact attestations và release pipeline |
| Privileged | Tất cả containers/init/ephemeral containers không bật privileged? | Rendered YAML + live PodSpec + admission |
| No privilege escalation | Có `allowPrivilegeEscalation: false` và capabilities được giới hạn? | PodSpec, policy result, runtime verification |
| Linux process identity | Có `runAsNonRoot`/UID/GID phù hợp? | PodSpec + `id` khi runtime |
| Seccomp/LSM | Profile được hỗ trợ và enforce theo node pool? | Node profile inventory, runtime/audit evidence |
| Host namespaces | Không hostPID/hostIPC/hostNetwork ngoài ngoại lệ? | Admission tests và PodSpec |
| HostPath/socket | Mọi mount host hoặc runtime socket đều bị deny cho app? | PSA/VAP/OPA negative tests |
| Host device | Không cấp host device/device plugins trái phép? | Device inventory và owner approval |
| Rootfs | App có rootfs RO nếu policy yêu cầu, scratch riêng? | Live mountinfo và write-denial test |
| PVC | Claim name, owner, StorageClass, access mode và backend approved? | PVC/PV/CSI inventory, allowlist |
| Secret/projected | Chỉ mount secrets/tokens cần thiết, audience/rotation hợp lệ? | Workload identity/Secret review |
| Writable data | Đúng mount paths, `readOnly`, quota và UID/GID/ACL? | Positive/negative file tests |
| subPath | Có kiểm `subPath/subPathExpr` và source mapping? | Rendered PodSpec và path review |
| PSA | Enforce/warn/audit và policy version phù hợp, ít exemptions? | Namespace labels, API audit |
| Custom policy | Đủ allowlists cho PVC/Secret/CSI/mount paths theo service? | VAP/Rego/Kyverno/Gatekeeper tests |
| Controllers | Deployment/StatefulSet/DaemonSet/Job/CronJob templates được quét? | Rendered manifests và CI logs |
| Admission | Deny đúng trên API server, không chỉ client scan? | Server dry-run evidence + canary |
| RBAC | Dev/CI không tự sửa policy hoặc dùng privileged SA? | RoleBindings, effective permissions, audit |
| GitOps | Live object phù hợp desired state; mutation được kiểm? | Drift report |
| Runtime | Không có Pod đã chạy vi phạm, có logs/alerts? | Inventory và SIEM/eBPF/runtime monitors |
| Exceptions | Có scope/owner/expiry và review độc lập? | Approved exception tickets |
| Phục hồi | Có rollback, kế hoạch outage webhook/PSA và forensic? | Runbook, canary/DR test |

**Tiêu chí đạt bài:** Người học chỉ ra được sự khác nhau giữa privileged/host capability và quyền mount dữ liệu; biết PSS/PSA chặn hostPath nhưng không chọn PVC theo tên; chứng minh policy deny có đúng nguyên nhân; biết bảo vệ cả controller templates, admission và runtime; không triển khai một Pod nguy hiểm chỉ để chứng minh nó bị từ chối.

## 20. Câu hỏi tự đánh giá

**Câu 1.** Image đã ký, đã quét CVE và không có lỗ hổng nghiêm trọng. Có thể bỏ qua policy chặn `privileged` khi deploy không?

**Câu 2.** `readOnlyRootFilesystem: true` có chặn container ghi vào PVC được mount RW không?

**Câu 3.** PSS Baseline và Restricted xử lý `hostPath` như thế nào?

**Câu 4.** Nếu hostPath mount `readOnly: true`, Pod có được miễn PSA Restricted không?

**Câu 5.** PSS Restricted có kiểm PVC mang tên `finance-prod-db` chỉ được sử dụng bởi ServiceAccount `payments:db` không?

**Câu 6.** Một app không có quyền `get secrets` nhưng được tạo Pod trong namespace. Tại sao vẫn phải kiểm `volumes[].secret`?

**Câu 7.** Vì sao cần kiểm `initContainers` và `ephemeralContainers`, không chỉ `containers[0]`?

**Câu 8.** `kubectl apply --dry-run=client` có chứng minh API admission thực sự deny manifest không?

**Câu 9.** Một `kubectl apply --dry-run=server` thất bại vì lỗi kết nối API server. Có thể báo policy negative test PASS không?

**Câu 10.** Một Deployment được tạo thành công nhưng các Pod con bị PSA từ chối. Đây có phải điều bất khả thi không?

**Câu 11.** Giữa một `hostPath` và một PVC, loại nào luôn an toàn hơn trong mọi trường hợp?

**Câu 12.** Tại sao một admission policy so `claimName == "approved-data"` vẫn phải kiểm quyền tạo/sửa PVC?

**Câu 13.** Tại sao chỉ cấm `/var/run/docker.sock` bằng chuỗi chính xác là không đủ?

**Câu 14.** Một `volumeMounts[].readOnly: true` có ngăn process đọc Secret và đưa nội dung qua egress không?

**Câu 15.** Vì sao pipeline phải scan YAML sau khi render Helm/Kustomize?

**Câu 16.** Nếu tổ chức enforce PSA Restricted, có cần admission custom để bắt buộc `readOnlyRootFilesystem: true` không?

**Câu 17.** Khi webhook có `failurePolicy: Ignore` và bị lỗi, nguy cơ với Pod create là gì?

**Câu 18.** Vì sao Namespace label dùng để áp policy phải bị giới hạn quyền sửa?

**Câu 19.** Với một DaemonSet thật sự cần host mount, nên cấp ngoại lệ theo namespace chung hay theo workload/identity/path hẹp?

**Câu 20.** Một Pod không có hostPath trực tiếp nhưng mount PVC do CSI driver quản lý. Có thể tuyên bố không có đường truy cập host/backend rủi ro không?

### Đáp án gợi ý

1. **Không.** Image integrity và runtime privilege là hai lớp khác nhau; cấu hình privileged có thể làm mở rộng tác động của image bị xâm nhập.
2. **Không.** Rootfs RO chỉ khóa rootfs; volume RW vẫn có thể ghi theo filesystem permissions.
3. **Chặn hostPath** với app Pods theo chuẩn; Restricted có những yêu cầu bổ sung khác.
4. **Không.** HostPath vẫn bị hạn theo loại volume; cờ RO không miễn trừ PSS.
5. **Không.** PSA không thực hiện allowlist PVC theo tên/ServiceAccount/data owner; cần policy và RBAC/storage controls khác.
6. Vì quyền tạo Pod có thể cho phép Pod tham chiếu một Secret và đọc nó qua volume/env theo cơ chế namespace, dù caller không được trực tiếp GET Secret.
7. Vì các container đó cũng có thể mang quyền Linux, volumes và host access nguy hiểm.
8. **Không.** Client validation không thay API server admission.
9. **Không.** Phải xác nhận phản hồi là deny từ policy cụ thể, không phải lỗi hạ tầng/RBAC/schema.
10. **Không.** API tạo controller và API tạo Pod là các request khác nhau; admission có thể chặn Pod con.
11. **Không có loại luôn an toàn.** HostPath rủi ro vì host exposure; PVC vẫn cần storage IAM/owner/ACL/allowlist.
12. Vì actor có thể thay ý nghĩa tên PVC hoặc backend nếu có quyền; so khớp chuỗi chưa chứng minh data ownership.
13. Node có thể dùng containerd/CRI-O socket, path khác, symlink/mount alias và các API host tương đương; cần kiểm nguồn/driver/path theo policy.
14. **Không.** RO chặn ghi nhưng không chặn đọc/exfiltration.
15. Vì template/chart và values có thể tạo PodSpec khác với input ban đầu; kiểm final manifests có giá trị hơn grep values.
16. **Có thể cần.** Rootfs RO không phải điều kiện bắt buộc chung của PSS Restricted.
17. Request có thể tiếp tục khi policy chưa kiểm, tạo cửa sổ fail-open cần audit và incident handling.
18. Vì actor có quyền gỡ label hoặc hạ level có thể bypass phần enforcement dựa trên selector/PSA.
19. Theo workload/identity, mount source/path, RO/RW, node pool, owner và thời hạn; namespace exception quá rộng tạo rủi ro lan rộng.
20. **Không.** Phải kiểm PV/StorageClass/CSI/backend, cloud IAM, driver privileges và các writer khác.

## 21. Tài liệu tham khảo

- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): mô hình Privileged, Baseline, Restricted và các trường Pod bị hạn.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): nhãn enforce/warn/audit, phiên bản policy và exemptions.
- [Kubernetes — Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/): CEL validation, policy binding, namespace selector và failure policy.
- [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/): validating/mutating webhooks, timeout, failurePolicy và dry-run.
- [Kubernetes — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): non-root UID/GID, capabilities, seccomp, fsGroup, read-only filesystem.
- [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/): hostPath, emptyDir, projected, CSI, ConfigMap, Secret và PVC volumes.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PV/PVC, accessModes và data lifecycle.
- [Kubernetes — Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/): CSI provisioning và storage policies.
- [Kubernetes — Good practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): quyền và vòng đời Secrets.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): giới hạn quyền Pod, ServiceAccount, RoleBindings và policy updates.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): log actor và quyết định của API server.
- [Kubernetes — Linux Kernel Security Constraints](https://kubernetes.io/docs/concepts/security/linux-kernel-security-constraints/): capabilities, seccomp và LSM.
- [Docker — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): quyền của host path và mount RO/RW.
- [Docker — Docker Engine security](https://docs.docker.com/engine/security/): host/runtime và daemon access.
- [Conftest — Documentation](https://www.conftest.dev/): kiểm policy-as-code ở CI.
- [Open Policy Agent — Policy Language](https://www.openpolicyagent.org/docs/latest/policy-language/): Rego và unit tests.
- [kind — Quick Start](https://kind.sigs.k8s.io/docs/user/quick-start/): tạo/xóa Kubernetes cluster tạm để kiểm admission.

**Điểm cốt lõi:** Không cho phép một Pod chạy **đặc quyền** hoặc mount dữ liệu/host resources chỉ vì image đã qua kiểm tra hay pipeline deploy được. Bảo vệ phải chạy xuyên suốt: **render và test manifests ở CI → enforce PSS/PSA + allowlist admission trên API server → giới hạn RBAC/ServiceAccount và CSI/storage → kiểm drift/runtime và xử lý ngoại lệ có thời hạn**. Hãy kiểm cả Pod templates, mọi loại container, từng volume source và từng mount path; một phép thử deny chỉ được tính PASS khi xác minh **đúng chính sách đã từ chối**.





