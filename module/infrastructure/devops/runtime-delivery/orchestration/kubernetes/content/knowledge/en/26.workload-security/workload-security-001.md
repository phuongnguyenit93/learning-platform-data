# Thiết lập securityContext ở cấp Pod và container

## Mục tiêu bài học

Một image có thể chạy thành công trên máy lập trình nhưng thất bại khi triển khai lên Kubernetes vì container cố chạy với UID không hợp lệ, không ghi được thư mục dữ liệu, cần Linux capability đã bị loại bỏ hoặc cố thay đổi quyền sau khi khởi động. Ngược lại, một Pod có thể ở trạng thái `Running` nhưng vẫn chạy với quyền root, filesystem có thể ghi và đặc quyền vượt mức cần thiết. Trong Kubernetes, **`securityContext` là một phần quan trọng để quy định danh tính hệ điều hành và giới hạn đặc quyền của tiến trình trong Pod/container**.

Đây là bài học của chương **Bảo mật workload**, thuộc module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**: từ cơ chế điều phối Pod/Deployment đến triển khai, cập nhật, giám sát và khắc phục sự cố workload theo trạng thái mong muốn. Bài tập trung vào cách **đặt cấu hình đúng cấp Pod hoặc container**, hiểu quy tắc kế thừa/ghi đè, kết hợp Pod Security Admission (PSA) và chứng minh hành vi qua lab an toàn. Không giả định rằng một securityContext có thể thay thế tất cả các lớp bảo mật của cluster.

Sau bài học, bạn có thể:

1. Giải thích khác biệt giữa `Pod.spec.securityContext` và `Pod.spec.containers[].securityContext`, cũng như các trường **chỉ hợp lệ ở một cấp**.
2. Thiết lập UID/GID bằng `runAsUser`, `runAsGroup`, `runAsNonRoot`; hiểu quan hệ với thuộc tính `USER` của image.
3. Sử dụng `fsGroup`, `supplementalGroups` và `fsGroupChangePolicy` có điều kiện để hỗ trợ ứng dụng non-root truy cập persistent volume.
4. Giới hạn đặc quyền qua `privileged: false`, `allowPrivilegeEscalation: false` và `capabilities.drop: ["ALL"]`; chỉ cấp thêm capability đã được chứng minh cần thiết.
5. Cấu hình `readOnlyRootFilesystem: true` và chuẩn bị các writable volumes riêng, không nhầm root filesystem của image với PVC/`emptyDir`.
6. Phân biệt `seccompProfile`, `appArmorProfile`, `seLinuxOptions` và `sysctls` theo nền tảng Linux, Node và runtime.
7. Nhận biết Pod Security Standards **Privileged, Baseline, Restricted** và PSA `enforce`, `warn`, `audit`; hiểu rằng Restricted không phải một trường `securityContext` duy nhất.
8. Đọc hiệu quả lỗi admission, `CreateContainerConfigError`, `RunAsNonRoot`, `permission denied`, `Read-only file system`, `Operation not permitted` mà không mở quyền bừa bãi.
9. Thử một Pod **non-root, drop capabilities, seccomp RuntimeDefault, root filesystem read-only** trên kind riêng; xác minh UID/GID, thư mục writable riêng và một ca negative dry-run bị PSA từ chối.
10. Xây dựng checklist review và kế hoạch chuyển dịch workload cũ sang mô hình **least privilege**, có bằng chứng và rollback.

**Nguyên tắc an toàn:** Không dùng bài này để thực hiện `privileged: true`, mount `/var/run/containerd.sock`, `hostPath: /` hoặc thay đổi sysctls nguy hiểm trên cluster dùng chung. Các manifest lab tạo workload đơn giản trong namespace riêng, không chứa Secret hay dữ liệu sản xuất. Nếu phiên bản/OS/container runtime không hỗ trợ một trường, cần xác minh API và driver thực trước khi triển khai.

## 1. SecurityContext là gì và nó nằm ở đâu?

### 1.1. Một Pod có hai phạm vi cấu hình bảo mật

Manifest Kubernetes có hai vị trí:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: security-example
spec:
  securityContext:                 # CẤP POD
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
  containers:
    - name: app
      image: busybox:1.36
      securityContext:             # CẤP CONTAINER
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

- `spec.securityContext` xác định các thuộc tính bảo mật **cấp Pod**: một số được áp cho tất cả container khi không có ghi đè, một số liên quan các volume/quyền nhóm ở cấp Pod.
- `spec.containers[].securityContext` xác định thuộc tính **riêng từng container**. Với trường có ở cả hai cấp, giá trị ở container **có ưu tiên** so với Pod.
- Không phải trường nào cũng tồn tại ở cả hai cấp. Ví dụ `fsGroup` thuộc Pod, còn `readOnlyRootFilesystem` và `capabilities` là cấu hình container.
- Cấu hình ảnh hưởng runtime **khi tạo container/Pod**; sửa Deployment template thường tạo Pod revision mới, không tự sửa UID/GID của tiến trình đang chạy.

Một Pod có hai containers có thể chia sẻ network namespace/volume nhưng **không buộc cùng UID/capabilities/root filesystem policy**. Vì vậy thiết lập cấp Pod nên phản ánh baseline chung; container chỉ override khi có lý do đã review.

### 1.2. Sơ đồ quan hệ

```mermaid
flowchart TB
    A["Pod template"] --> P["spec.securityContext"]
    A --> C["spec.containers[]"]
    P --> SH["Danh tính mặc định,<br/>fsGroup, groups, seccomp..."]
    C --> C1["Container app<br/>securityContext riêng"]
    C --> C2["Container sidecar<br/>securityContext riêng"]
    SH --> C1
    SH --> C2
    C1 --> R1["Linux process UID/GID,<br/>caps, rootfs, LSM"]
    C2 --> R2["Linux process UID/GID,<br/>caps, rootfs, LSM"]
```

**Sơ đồ logic:** Kết quả thực tế phụ thuộc hệ điều hành Node (Linux/Windows), CRI runtime, kubelet, image, Linux security modules và admission policies. Không phải mọi trường có hiệu lực trên mọi nền tảng.

### 1.3. Bảng phân loại trường quan trọng

| Thuộc tính | Cấp Pod | Cấp container | Mục tiêu |
|---|---|---|---|
| `runAsUser` | Có | Có | UID của tiến trình |
| `runAsGroup` | Có | Có | Primary GID của tiến trình |
| `runAsNonRoot` | Có | Có | Yêu cầu không chạy với UID 0 |
| `fsGroup` | Có | Không | Nhóm bổ sung cho các volume được hỗ trợ |
| `supplementalGroups` | Có | Không | Nhóm bổ sung cho tiến trình |
| `supplementalGroupsPolicy` | Có, khi API/node hỗ trợ | Không | Cách xử lý nhóm từ image |
| `fsGroupChangePolicy` | Có | Không | Giới hạn lúc thay quyền filesystem |
| `seccompProfile` | Có | Có | Lọc syscalls khi runtime hỗ trợ |
| `appArmorProfile` | Có ở phiên bản hỗ trợ | Có ở phiên bản hỗ trợ | Giới hạn hành vi qua AppArmor |
| `seLinuxOptions` | Có | Có | SELinux context/label |
| `sysctls` | Có | Không | Namespace-scoped kernel parameters được cho phép |
| `windowsOptions` | Có | Có | Các tùy chọn bảo mật Windows |
| `privileged` | Không | Có | Đặc quyền container |
| `allowPrivilegeEscalation` | Không | Có | Ngăn tăng đặc quyền qua exec khi có hiệu lực |
| `capabilities.add/drop` | Không | Có | Thay đổi tập Linux capabilities |
| `readOnlyRootFilesystem` | Không | Có | Cấm ghi vào root filesystem của container |
| `procMount` | Không | Có | Chế độ mount /proc theo runtime/policy |

**Chú ý:** Tên resource có thể xuất hiện trong reference dưới kiểu API `PodSecurityContext` và `SecurityContext`. Bảng này phản ánh các trường được hỗ trợ phổ biến trên Linux ở những phiên bản Kubernetes hiện đại; **kiểm tra API version và feature support** trước khi sao chép các trường mới như `supplementalGroupsPolicy`.

### 1.4. Những thứ KHÔNG phải securityContext

Những lựa chọn cũng rất quan trọng cho bảo mật nhưng **nằm ở trường/API khác**:

- `serviceAccountName` và `automountServiceAccountToken`: danh tính để gọi Kubernetes API và việc mount token.
- `hostNetwork`, `hostPID`, `hostIPC`: lựa chọn namespaces của host.
- `volumes` và `volumeMounts`, đặc biệt `hostPath`, `readOnly`, `mountPropagation`.
- `image`, digest/signature verification, imagePullSecrets.
- `resources.requests/limits`, `NetworkPolicy`, RBAC, Secret, node affinity.
- Pod Security Admission, ValidatingAdmissionPolicy và các policy engines.

Đặt `runAsNonRoot: true` **không tự cấm Pod truy cập Kubernetes API**, không cấm egress Internet và không kiểm tra image có lỗ hổng hay không. SecurityContext là **một lớp** của defense in depth.

## 2. Quy tắc kế thừa và ghi đè giữa Pod và container

### 2.1. Container override trường tương ứng

Ví dụ một Pod có hai container:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: two-processes
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 20001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: busybox:1.36
      command: ["/bin/sh", "-c", "id; sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
    - name: metrics
      image: busybox:1.36
      command: ["/bin/sh", "-c", "id; sleep 3600"]
      securityContext:
        runAsUser: 10002
        runAsGroup: 10002
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

Giải thích:

- `api` dùng UID/GID 10001 do Pod-level quy định.
- `metrics` override UID/GID sang 10002; nó vẫn kế thừa `runAsNonRoot: true` và seccomp RuntimeDefault khi không override.
- Cả hai có thể nhận `fsGroup: 20001` như nhóm bổ sung theo cơ chế Pod/volume phù hợp.
- `allowPrivilegeEscalation` và `capabilities` được khai báo **trong từng container**; cấu hình một container **không tự áp** cho container kia.
- Image BusyBox chỉ là minh họa; production cần bảo đảm cả hai ứng dụng chạy tốt với các UID khác nhau và đường dẫn writable phù hợp.

### 2.2. Ưu tiên không phải “container xóa toàn bộ securityContext của Pod”

Khi container đặt `runAsUser`, nó ghi đè **trường đó**, không tự xóa `fsGroup` hay `seccompProfile` cấp Pod. Tương tự, ghi `securityContext: {}` ở container **không có nghĩa tắt hoàn toàn Pod-level securityContext**.

Tuy nhiên, thiết lập Pod-level `runAsNonRoot: true` không phải hàng rào bất biến nếu một container được phép override cấu hình liên quan. **PSA/admission** có thể cấm những override làm vi phạm Restricted; không coi khai báo Pod-level là đủ nếu bạn cho phép người triển khai cấu hình container tùy ý.

### 2.3. Kubelet, runtime và admission đều tham gia

Một thay đổi Pod có thể thất bại ở các thời điểm khác nhau:

```text
kubectl apply
    |
    v
API schema + admission (PSA / policy engines)
    |
    v
Scheduler chọn Node
    |
    v
kubelet chuẩn bị volumes và tạo container spec
    |
    v
CRI runtime / kernel áp UID, groups, caps, seccomp, LSM, mounts
    |
    v
Ứng dụng khởi động và xử lý I/O
```

**Kết quả `kubectl apply` thành công không chứng minh container đã có quyền và chạy được.** Ngược lại, một Pod bị admission từ chối chưa hề đến giai đoạn kubelet tạo container.

### 2.4. Những câu hỏi trước khi đặt trường ở cấp nào

- Mọi containers trong Pod có nên chạy non-root không? Thường **có**; đặt baseline Pod-level và xác minh từng container.
- App và sidecar có UID/GID khác nhau không? Đặt override cụ thể cho container, nhưng giữ baseline không-root.
- PVC cần nhóm chung để ghi? Dùng `fsGroup` **cấp Pod**, kết hợp volume ownership/driver hỗ trợ.
- Mỗi container có filesystem writable khác nhau? Đặt `readOnlyRootFilesystem` **riêng từng container** và mount ephemeral/PVC đúng nơi.
- Sidecar có cần capability bổ sung? Xem xét container đó riêng; **không thêm quyền lên mọi containers**.
- Seccomp/AppArmor có baseline chung? Có thể dùng Pod-level ở phiên bản hỗ trợ, chỉ override ở container khi có review.

**Ưu tiên quản trị:** dùng Pod-level cho các thuộc tính được chia sẻ và container-level cho quyền có thể giảm thiểu riêng từng container. Nếu có nhiều containers/sidecars/injected agents, review **toàn bộ** PodSpec cuối cùng sau admission/injection.

## 3. Danh tính tiến trình: runAsUser, runAsGroup, runAsNonRoot

### 3.1. UID 0 và tài khoản non-root

Trên Linux, UID 0 là root trong không gian danh tính tương ứng; chạy tiến trình ứng dụng với root có thể tăng mức ảnh hưởng khi image/process bị xâm nhập. **Non-root** giúp giảm quyền thao tác file/process, nhưng không loại bỏ mọi nguy cơ nếu container có capability mạnh, volume host nhạy cảm hoặc quyền Kubernetes API rộng.

Ví dụ:

```yaml
securityContext:
  runAsUser: 10001
  runAsGroup: 10001
  runAsNonRoot: true
```

Giá trị:

- `runAsUser: 10001` yêu cầu tiến trình container dùng UID 10001 thay vì UID mặc định của image.
- `runAsGroup: 10001` yêu cầu primary GID 10001.
- `runAsNonRoot: true` yêu cầu tiến trình không chạy UID 0, được kubelet/runtime kiểm tra theo thông tin UID có thể xác định.

**Cần cả kiểm tra lẫn danh tính rõ ràng:** `runAsNonRoot: true` không nhất thiết tự chọn một UID non-root giúp app chạy; nếu image ngầm dùng UID 0, Pod có thể bị từ chối tạo container. Chỉ đặt một UID tùy ý cũng chưa chứng minh filesystem/ứng dụng hỗ trợ UID đó.

### 3.2. Quan hệ với Dockerfile USER

Image có thể định nghĩa:

```dockerfile
FROM busybox:1.36
USER 10001:10001
CMD ["sleep", "3600"]
```

Dockerfile trên là minh họa của cách build image **đã chọn UID/GID ở image layer**. Nếu Pod không chỉ định `runAsUser`, runtime thường dùng danh tính mà image khai báo. Khi Pod/container chỉ định UID, cấu hình runtime có thể override image `USER`.

**Không tự tin rằng image đã non-root nếu không kiểm chứng.** Các image có thể khai báo tên user thay vì UID số, làm kubelet không xác định được non-root trong một số trường hợp khi chỉ dùng `runAsNonRoot`; khi gặp lỗi, dùng UID số được image hỗ trợ theo tài liệu, không bỏ `runAsNonRoot` một cách mù quáng.

### 3.3. Bẫy chỉ đặt runAsUser mà quên runAsGroup

Một Pod đặt `runAsUser: 10001` nhưng không đặt `runAsGroup` có thể vẫn có **primary GID 0** tùy image/runtime. Điều đó có thể mở quyền ghi vào các file/thư mục có group=root mà bạn không chủ đích.

Khi muốn ranh giới rõ, đặt **cả UID và GID non-zero**, xác minh bằng `id` trong container và kiểm tra volume ownership. Không coi `runAsNonRoot` là “mọi group đều non-root”.

### 3.4. Kiểm tra thực tế trong Pod

Với Pod đang chạy và có quyền exec:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  exec <POD_NAME> -c <CONTAINER_NAME> -- id

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  exec <POD_NAME> -c <CONTAINER_NAME> -- sh -c 'id -u; id -g; id -G'
```

Kết quả là **quan sát danh tính của tiến trình `id` được exec**, thường cùng configured user với container; nó không chứng minh mọi process đã chạy trong container không tự thay UID sau đó. Để đánh giá toàn bộ process tree cần công cụ quan sát phù hợp và theo quyền.

Không exec vào container production chứa Secret chỉ để “xem có phải root” nếu đã có telemetry/admission reports tương đương và chính sách hạn chế exec.

### 3.5. Lỗi thường gặp với runAsNonRoot

Thông báo có thể có dạng:

```text
container has runAsNonRoot and image will run as root
```

hoặc:

```text
container has runAsNonRoot and image has non-numeric user
```

Ý nghĩa: kubelet không thể xác nhận danh tính process phù hợp với yêu cầu, hoặc image xác định root.

**Hướng xử lý:**

1. Xác định image `USER` và entrypoint theo source đáng tin.
2. Chọn UID/GID non-root được ứng dụng hỗ trợ.
3. Bảo đảm thư mục cần ghi và binary có quyền phù hợp.
4. Chạy test trên lab/staging với `runAsUser`/`runAsGroup` rõ ràng.
5. Giữ `runAsNonRoot: true`; không giải quyết bằng `privileged: true`.

### 3.6. Non-root không có nghĩa không cần review capability

Linux capabilities chia nhỏ các quyền từng tập trung ở root. Một tiến trình non-root có thể có capability được runtime cấp hoặc được bổ sung theo manifest. Do đó:

- UID non-zero giảm một phần quyền nhưng **không tự loại bỏ capabilities**.
- Container thiếu root vẫn có thể truy cập dữ liệu nhạy cảm nếu được mount và file permissions cho phép.
- Seccomp/AppArmor/SELinux/PSA và NetworkPolicy cần được xem cùng nhau.

**Nguyên tắc:** danh tính tiến trình là một lớp, không phải toàn bộ mô hình security.

## 4. Nhóm Linux và quyền truy cập volume: fsGroup, supplementalGroups

### 4.1. Vì sao non-root thường gặp Permission denied trên PVC?

Giả sử container chạy:

```text
UID=10001, primary GID=10001
PVC /data owner=root, group=root, mode=0750
```

Ứng dụng tạo `/data/state.json` có thể nhận:

```text
mkdir /data/cache: permission denied
```

Không phải vì Kubernetes “không mount PVC”; có thể volume đã được gắn thành công nhưng **UID/GID của process không có quyền ghi ở filesystem**. Trước khi chỉnh configuration, phải xác định quyền thực tế của mount, image UID/GID và driver.

### 4.2. fsGroup là gì?

Đặt cấp Pod:

```yaml
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    fsGroup: 20001
```

Trong trường hợp được hỗ trợ, `fsGroup: 20001` giúp tiến trình có thêm nhóm 20001 và kubelet/CSI có thể thiết lập quyền group trên **một số loại volume** để container ghi dữ liệu theo nhóm đó.

Khái niệm:

```text
Trước:
/data  root:root   mode 0750
process groups: 10001

Sau khi chuẩn bị volume bằng fsGroup, nếu driver hỗ trợ:
/data  root:20001  mode phù hợp quyền group
process groups: 10001,20001
```

Đây là sơ đồ, **không cam kết chown/chmod tương tự cho mọi CSI/backend**. Với NFS có root-squash, read-only filesystem, nhiều drivers và volume modes, cách áp dụng ownership có thể khác hoặc không hỗ trợ.

### 4.3. fsGroup khác runAsGroup

| Trường | Vai trò |
|---|---|
| `runAsUser` | User ID mà process chạy |
| `runAsGroup` | Primary group ID của process |
| `fsGroup` | Nhóm liên quan quyền truy cập volumes được hỗ trợ, thường là supplemental group |
| `supplementalGroups` | Các supplemental GIDs bổ sung |

Không coi `fsGroup` là cách “chạy app bằng GID đó” thay cho `runAsGroup`. Ví dụ một process có primary GID 10001 và supplemental group 20001 là hợp lệ, nhưng GID chính vẫn là 10001.

### 4.4. supplementalGroups và danh sách nhóm trong image

```yaml
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 20001
    supplementalGroups:
      - 30001
      - 30002
```

Kubernetes cũng có thể **gộp nhóm bổ sung được định nghĩa trong `/etc/group` của image** theo hành vi mặc định trong một số phiên bản, khiến process có nhóm không được thể hiện trực tiếp ở PodSpec. Điều này có thể gây khác biệt quyền đọc/ghi file khi image đổi.

Nếu cluster hỗ trợ `supplementalGroupsPolicy`, có thể giới hạn cách merge:

```yaml
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 20001
    supplementalGroupsPolicy: Strict
```

**Version-aware:** `supplementalGroupsPolicy` phụ thuộc Kubernetes version, feature availability và Node support. Trong các triển khai không hỗ trợ, trường có thể bị API từ chối, không thực thi hoặc Pod bị từ chối scheduling/startup tùy phiên bản. **Không copy mẫu này vào lab production trước khi xác minh**. Mặc định như `Merge` và hỗ trợ `Strict` phải được kiểm tra theo API/server thực.

### 4.5. fsGroupChangePolicy và chi phí startup

Khi volume chứa hàng trăm nghìn file, việc thay group/permissions đệ quy lúc mount có thể tốn rất nhiều thời gian. Trường cấp Pod:

```yaml
spec:
  securityContext:
    fsGroup: 20001
    fsGroupChangePolicy: OnRootMismatch
```

ý định là **chỉ thực hiện thay quyền khi ownership/mode ở root volume không phù hợp**, giảm overhead trong những trường hợp hỗ trợ. Giá trị `Always` có thể khiến kubelet kiểm tra/chỉnh quyền nhiều hơn.

**Giới hạn:** Cách `fsGroupChangePolicy` hoạt động phụ thuộc volume type/CSI. Khi CSI driver tự quản lý việc mount với nhóm thông qua các volume capabilities tương ứng, kubelet **không nhất thiết** thực hiện chown đệ quy và field có thể không có tác dụng như mong đợi.

### 4.6. CSI driver và các volume không cho chown như local disk

Một NFS share, cloud file service hoặc CSI volume với ACL riêng có thể:

- Không cho UID trong container thay đổi owner do root-squash.
- Chỉ cho truy cập qua server-side identity/ACL.
- Cung cấp mount options/uid/gid riêng theo driver.
- Bỏ qua hoặc từ chối một số thao tác ownership khi setup.
- Chạy theo access mode/volume mode có giới hạn.

Vì vậy **không phải lỗi nào khi ghi PVC cũng giải quyết bằng `fsGroup`**. Kiểm tra `mountPath`, `volumeMounts.readOnly`, UID/GID trong process, filesystem permissions và CSI documentation.

### 4.7. Raw block không giống filesystem permissions

Một PVC `volumeMode: Block` được expose qua `volumeDevices.devicePath` là **block device node**, không phải thư mục dữ liệu. Việc chỉ định `fsGroup` không phải giải pháp portable để cấp quyền đọc/ghi raw block: device permissions, runtime device policy và CSI implementation có thể chi phối.

**Không bật `privileged: true`, không mount `hostPath: /dev` hay format device để “sửa” EACCES**. Khi sản phẩm thật cần raw Block, phối hợp đội storage/security và dùng driver/runtime được hỗ trợ.

### 4.8. Khắc phục quyền thư mục theo thứ tự an toàn

1. Xác minh Pod đang mount **đúng PVC và path**.
2. Đọc `runAsUser`, `runAsGroup`, `fsGroup`, `supplementalGroups` và process `id`.
3. Kiểm tra path/mode bằng `stat` hoặc `ls -ld` **chỉ đọc** nếu có quyền.
4. Xác minh volume có được mount read-only không.
5. Kiểm tra CSI/fsGroup semantics/ACL/SELinux policies và mount events.
6. Trên staging, thử chính sách UID/GID/volume provisioning được nhà cung cấp hỗ trợ.
7. Chỉ thay quyền dữ liệu production sau review/backups; không mặc định dùng `chmod -R 777`.

**Kết luận:** Quyền runtime phải đi cùng **quyền dữ liệu**. Chạy non-root mà dữ liệu không thể ghi không phải lý do quay lại root; đó là tín hiệu cần sửa thiết kế ownership/volume một cách kiểm soát.

## 5. Linux capabilities: giảm đặc quyền thay vì chạy root đầy đủ

### 5.1. Capability là gì?

Trên Linux, một số đặc quyền từng tập trung ở UID 0 được chia thành các **capabilities** như:

- `NET_BIND_SERVICE`: bind privileged network ports theo điều kiện kernel/runtime.
- `NET_ADMIN`: quản lý một số cấu hình mạng.
- `SYS_ADMIN`: nhiều thao tác hệ thống rất mạnh; đặc biệt nhạy cảm.
- `CHOWN`, `FOWNER`, `DAC_OVERRIDE`, `SETUID`, `SETGID`: quyền liên quan user/file/identity.

Container thường nhận một tập capabilities mặc định tùy CRI/runtime. Không nên dựa vào “image chạy non-root” để đoán process **không có bất kỳ capability nào**.

### 5.2. Drop ALL là baseline nên cân nhắc

Ở cấp container:

```yaml
securityContext:
  capabilities:
    drop:
      - ALL
```

Đây là yêu cầu loại bỏ các Linux capabilities mặc định có thể được cấp cho container. Nó giảm nhiều đường leo thang đặc quyền trong trường hợp ứng dụng bị tấn công.

Vẫn cần `runAsNonRoot` và các lớp khác; `drop: ["ALL"]` không khiến việc mount hostPath tự an toàn, không thu hồi quyền RBAC/token của Pod và không kiểm tra dữ liệu ứng dụng.

### 5.3. Chỉ add khi thật sự cần

Nếu ứng dụng **thực sự** cần bind port dưới 1024 trên nền tảng có semantics này, một capability thường gặp là:

```yaml
securityContext:
  capabilities:
    drop:
      - ALL
    add:
      - NET_BIND_SERVICE
```

Trước khi thêm:

1. Xác minh ứng dụng có thể listen trên port **8080** hay port unprivileged khác.
2. Dùng Service `port: 80` → `targetPort: 8080` để khách hàng vẫn gọi port 80.
3. Kiểm tra kernel/runtime và network namespace có giới hạn privileged ports như kỳ vọng hay không.
4. Chỉ thêm `NET_BIND_SERVICE` nếu còn nhu cầu thực sự và đã được review.

**Không thêm `SYS_ADMIN`, `NET_ADMIN` hoặc `DAC_OVERRIDE` để giải quyết mọi lỗi Permission denied.** Các capabilities này mở rộng bề mặt tấn công đáng kể.

### 5.4. Ví dụ chạy app trên port 8080

```yaml
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: app
spec:
  selector:
    app: web
  ports:
    - port: 80
      targetPort: 8080
```

Service này được minh họa với Pod lắng nghe 8080. **Service không tự khiến process có thể bind port 80**, và việc dùng `containerPort: 8080` chỉ là metadata khai báo port; app vẫn phải thực sự listen.

### 5.5. Mức đặc quyền không chỉ là capability set

Một process có thể mang UID 0 nhưng drop capabilities, hoặc non-root nhưng được cấp một capability cụ thể. Rủi ro thực tế còn phụ thuộc:

- User namespaces và UID mappings.
- Mounts/hostPath và quyền trên filesystem.
- seccomp/LSM constraints.
- Kubernetes API credentials.
- Đường truy cập network và container runtime/socket.
- Kernel vulnerabilities và Node hardening.

**Không dùng một trường duy nhất làm “điểm an toàn” của Pod**. Review securityContext như một tập hạn chế liên kết.

## 6. privileged và allowPrivilegeEscalation

### 6.1. privileged: false không phải cấu hình an toàn duy nhất

Ở cấp container:

```yaml
securityContext:
  privileged: false
```

Đây là lựa chọn tránh cấp “privileged container” theo runtime. Container privileged thường có đặc quyền rất rộng, giảm các hàng rào isolation về kernel/thiết bị và có thể làm nhiều lớp hardening mất ý nghĩa.

**Không viết `privileged: true` cho ứng dụng web/database thông thường**. Một số agent Node/CNI/CSI thực sự cần quyền mạnh nhưng phải nằm trong platform-specific namespace, qua policy và threat model riêng; không copy quyền của chúng sang workloads ứng dụng.

### 6.2. allowPrivilegeEscalation: false và no_new_privs

```yaml
securityContext:
  allowPrivilegeEscalation: false
```

Trên Linux với runtime hỗ trợ, cấu hình này gắn với cơ chế **no_new_privs**, hạn chế process thu thêm đặc quyền khi thực thi chương trình, ví dụ qua setuid file hoặc file capabilities. Nó **không có nghĩa** process mất mọi quyền đang có; cần kết hợp `capabilities.drop: ["ALL"]`, UID non-root và các hạn chế khác.

**Ngoại lệ quan trọng:** Với container privileged hoặc có `CAP_SYS_ADMIN` trong trường hợp được Kubernetes mô tả, `allowPrivilegeEscalation` có thể luôn có hiệu lực như true. Không kỳ vọng đặt false sẽ vô hiệu hóa rủi ro của privileged/SYS_ADMIN.

### 6.3. Phân biệt ba cấu hình thường được ghép

```yaml
securityContext:
  privileged: false
  allowPrivilegeEscalation: false
  capabilities:
    drop: ["ALL"]
```

| Trường | Bảo vệ chủ yếu | Không bảo vệ thay |
|---|---|---|
| `privileged: false` | Không chạy privileged mode | UID root, mọi mount/secret/role |
| `allowPrivilegeEscalation: false` | Chặn tăng privilege qua exec theo no_new_privs | Thu hồi quyền đang có, network egress |
| `capabilities.drop: ["ALL"]` | Bỏ tập Linux capabilities | Restrict syscalls, AppArmor, Kubernetes API |

Đây là baseline mạnh cho nhiều ứng dụng, nhưng **không phải phép đảm bảo tuyệt đối không có khả năng xâm nhập Node**; cần patch Node/kernel/CRI và bảo vệ secret/network.

### 6.4. Cảnh báo về setuid và các helper tools

Một ứng dụng cũ có thể phụ thuộc vào binary setuid hoặc gọi helper yêu cầu capability để thao tác file/network. Sau khi bật `allowPrivilegeEscalation: false` hoặc `drop ALL`, ứng dụng có thể lỗi:

```text
Operation not permitted
Permission denied
```

Hãy xác định **syscall/operation cụ thể**, xem liệu chức năng có thể thực hiện bằng một dịch vụ riêng/quy trình bootstrap hoặc API được cấp quyền tối thiểu. **Đừng tắt cả ba trường** chỉ để làm log hết đỏ.

### 6.5. procMount và quyền truy cập thông tin process

Trường `procMount` ở cấp container kiểm soát cách mount `/proc` theo tùy chọn/runtime. Chế độ không mặc định hoặc unrestricted có điều kiện đặc biệt và có thể bị PSA cấm. Đối với application workload bình thường, **giữ mặc định**; không cần expose `/proc` host hoặc đổi procMount để chạy web app.

Nếu một agent chuyên dụng yêu cầu quan sát host processes, đó là workload platform đặc quyền cần kiến trúc và admission riêng, không phải ngoại lệ tùy ý trong namespace Restricted.

## 7. readOnlyRootFilesystem: giới hạn nơi container có thể ghi

### 7.1. Root filesystem của image khác volume dữ liệu

Đặt ở **cấp container**:

```yaml
securityContext:
  readOnlyRootFilesystem: true
```

Runtime được yêu cầu mount **root filesystem của container** ở chế độ không cho ghi. Điều này giúp hạn chế việc thay đổi binary/config trong lớp image/container khi ứng dụng bị xâm nhập.

Phân biệt:

- `readOnlyRootFilesystem: true` **không tự chuyển PVC, Secret hoặc `emptyDir` thành read-only**.
- Volume riêng có thể writable theo mount mode và filesystem permissions.
- Nó không tự hạn chế kết nối network, quyền RBAC/token hay mã độc đã có trong image.
- `volumeMounts[].readOnly: true` kiểm soát **một mount cụ thể**, không phải toàn bộ root filesystem.

### 7.2. Chuẩn bị writable paths theo nhu cầu app

Nhiều ứng dụng cần ghi vào `/tmp`, cache, PID/socket file, working directory hoặc data directory. Thay vì bật rootfs writable toàn phần, tạo volume cho đúng đường dẫn:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: readonly-root-example
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          printf 'temporary\n' > /tmp/test.txt
          cat /tmp/test.txt
          exec sleep 3600
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: tmp
          mountPath: /tmp
  volumes:
    - name: tmp
      emptyDir: {}
```

Ở đây `/tmp` là volume riêng nên có thể ghi theo quyền áp dụng, còn những đường dẫn gốc khác vẫn read-only. **Cần inventory từng ứng dụng**: một image Java/Python/Node có thể cần writable directories ngoài `/tmp` hoặc có logic startup tạo file ở vị trí không phù hợp.

### 7.3. Volume mount read-only vẫn là một lớp khác

```yaml
volumeMounts:
  - name: app-config
    mountPath: /etc/app-config
    readOnly: true
```

Bạn có thể kết hợp:

- Root filesystem read-only.
- ConfigMap, Secret/projected token volumes được mount read-only.
- PVC dữ liệu mount read-write khi ứng dụng cần và quyền cho phép.
- `emptyDir` chỉ cho cache/tmp có thể mất khi Pod bị thay.

**Không coi emptyDir là persistent volume**. Nó bị xóa cùng Pod; `emptyDir.medium: Memory` có thể dùng memory accounting, vì vậy cần đo resource limits/capacity theo backend.

### 7.4. Kiểm tra an toàn trong Pod lab

```bash
kubectl --context <APPROVED_CONTEXT> -n <LAB_NAMESPACE> \
  exec <POD_NAME> -- sh -c 'touch /etc/should-fail 2>&1 || echo EXPECTED_READ_ONLY'

kubectl --context <APPROVED_CONTEXT> -n <LAB_NAMESPACE> \
  exec <POD_NAME> -- sh -c 'touch /tmp/should-succeed && echo TMP_WRITABLE'
```

**Chỉ chạy trên Pod lab bạn sở hữu.** Nếu `/etc` có mount riêng hoặc image thiếu `touch`, thông báo khác kỳ vọng; phân biệt lỗi UID/permission với read-only mount bằng PodSpec và mount layout. Không thử ghi vào hostPath/PVC production.

### 7.5. Rootfs read-only không thay image supply-chain security

Image digest pinning, signature/trust verification, vulnerability scanning, SBOM và runtime monitoring vẫn cần thiết. Kẻ tấn công có thể khai thác process hoặc ghi vào một mounted volume dù root filesystem read-only; cơ chế này là **giảm bề mặt ghi**, không phải một bảo đảm tuyệt đối.

## 8. seccompProfile: kiểm soát system calls

### 8.1. Vai trò của seccomp

Seccomp cho phép runtime/kernel Linux hạn chế các **syscalls** của tiến trình. Cơ chế này bổ sung cho UID, Linux capabilities và AppArmor/SELinux, không thay thế chúng.

Ví dụ ở Pod:

```yaml
spec:
  securityContext:
    seccompProfile:
      type: RuntimeDefault
```

Với `RuntimeDefault`, runtime dùng profile mặc định mà nền tảng đó cung cấp. **Nội dung profile không cố định giống nhau giữa containerd, CRI-O, Docker và mọi version**.

### 8.2. Ba loại seccomp profile thường gặp

| `type` | Ý nghĩa | Lưu ý |
|---|---|---|
| `RuntimeDefault` | Profile mặc định của CRI runtime | Baseline hợp lý cho ứng dụng Linux |
| `Localhost` | Profile tùy biến lưu trên Node | Cần cài và quản lý profile trên mọi Node có thể chạy Pod |
| `Unconfined` | Không áp bộ lọc seccomp profile | Không đáp ứng baseline Restricted; cần exception được review |

Ví dụ Localhost:

```yaml
spec:
  securityContext:
    seccompProfile:
      type: Localhost
      localhostProfile: profiles/my-app.json
```

**Đây là trích minh họa, không phải manifest để áp dụng ngay**. `localhostProfile` trỏ tới vị trí tương đối theo thư mục seccomp profiles do kubelet dùng ở Node, không phải đường trong container. Nếu thiếu profile trên Node mà Pod được schedule tới, container có thể không khởi động.

### 8.3. Kế thừa và override

Đặt baseline `seccompProfile.type: RuntimeDefault` tại `spec.securityContext` cho Pod. Nếu một container cần profile riêng và được phê duyệt, nó có thể override bằng `containers[].securityContext.seccompProfile`.

**Không dùng container-level `Unconfined` để vô hiệu baseline một cách tùy tiện**; Pod Security Admission và policy engines có thể từ chối. Tương tự, `seccompProfile` trống không chứng minh đã được cấu hình RuntimeDefault: kubelet/runtime còn có cơ chế seccomp defaulting tùy Node/version.

### 8.4. Lỗi seccomp và lỗi quyền có thể giống nhau

Lệnh/app có thể báo:

```text
Operation not permitted
Permission denied
```

Nguyên nhân có thể là syscall bị seccomp từ chối, capability bị drop, Unix permissions, SELinux/AppArmor, device cgroup hoặc rootfs read-only. Vì vậy không được suy “EPERM = seccomp” chỉ từ message.

Điều tra an toàn:

1. Tách lỗi **admission/startup** khỏi lỗi phát sinh **khi chạy syscall**.
2. Đọc PodSpec Pod/container và Events.
3. Kiểm tra audit/kernel/runtime logs qua đội platform nếu có quyền.
4. Tái hiện trên staging dùng RuntimeDefault và công cụ quan sát hợp lệ.
5. Nếu cần profile riêng, triển khai policy/version đồng bộ tới Node pools và canary.

**Không đặt `Unconfined` ngay để làm biến mất lỗi**. Đó là nới lỏng security có thể không cần thiết.

## 9. AppArmor và SELinux: security module ở Node

### 9.1. AppArmor giới hạn thao tác theo profile

AppArmor là một Linux security module hỗ trợ Mandatory Access Control (MAC), dùng profile để hạn chế một số thao tác của process đối với file, network và hệ thống. Trong các phiên bản Kubernetes hỗ trợ trường có cấu trúc:

```yaml
spec:
  securityContext:
    appArmorProfile:
      type: RuntimeDefault
```

Hoặc ở cấp container:

```yaml
containers:
  - name: app
    securityContext:
      appArmorProfile:
        type: RuntimeDefault
```

**Điều kiện:** API server, kernel/Node, AppArmor và CRI runtime phải hỗ trợ cấu hình này. Một số cluster cũ dùng annotations để chọn AppArmor profile; không copy cú pháp cũ/mới trộn lẫn mà chưa kiểm tra version.

### 9.2. Localhost AppArmor profile không nằm trong image

```yaml
securityContext:
  appArmorProfile:
    type: Localhost
    localhostProfile: my-approved-profile
```

Trích này chỉ minh họa đường cấu hình: profile phải được đội platform cài, nạp và giữ đồng bộ trên **mọi Node có thể nhận Pod**. Nếu scheduler đưa Pod tới Node thiếu profile, container có thể không khởi động.

**Đừng tắt AppArmor trên toàn Node** để khởi động một app bị policy chặn; điều đó làm suy yếu các workloads khác.

### 9.3. SELinux sử dụng nhãn và context

SELinux thực thi Mandatory Access Control dựa trên security contexts và chính sách của hệ thống. Một Pod hoặc container có thể có:

```yaml
spec:
  securityContext:
    seLinuxOptions:
      type: container_t
```

Đây là cấu hình **phụ thuộc distro, chính sách SELinux và version**, không phải profile đúng cho mọi Node. Không tự chọn `user`, `role`, `type` hay `level` nếu đội platform không cung cấp guidance.

Với volumes được SELinux quản lý, relabeling/mount options và CSI capabilities có thể ảnh hưởng thời gian startup và việc chia sẻ volume giữa Pods. **Không xem một lỗi SELinux AVC deny là vấn đề chmod thông thường**.

### 9.4. So sánh cơ chế kiểm soát

| Cơ chế | Tầng kiểm soát | Dấu hiệu có thể gặp |
|---|---|---|
| UID/GID + filesystem mode/ACL | Quyền file/process cơ bản (DAC) | Permission denied khi ghi /data |
| Capabilities | Đặc quyền Linux riêng lẻ | Operation not permitted |
| seccomp | Syscall filtering | Syscall bị từ chối/kết thúc theo profile |
| AppArmor | MAC theo AppArmor profile | Từ chối file/system operation |
| SELinux | MAC theo labels/context | SELinux AVC deny |
| readOnlyRootFilesystem | Container filesystem mount policy | Read-only file system |
| PSA | Pod admission policy | API từ chối khi tạo Pod không tuân chuẩn |

Một operation có thể bị nhiều lớp chặn đồng thời. Hướng điều tra tốt là xác định **lớp từ chối** bằng Events/runtime/audit logs, không nới mọi quyền một lần để che nguyên nhân.

### 9.5. Workload SecurityContext không cài kernel policy

Manifest Pod yêu cầu dùng seccomp/AppArmor/SELinux profile **đã có hoặc được runtime cung cấp**. Nó không tự cấu hình kernel, nạp AppArmor policy hoặc định nghĩa SELinux rules cho Node. Khi cần profile riêng, platform team phải quản lý Node image/config, vận hành rollout và quan sát policy denials.

## 10. Sysctls và sự khác biệt Linux/Windows

### 10.1. Sysctls có thể được khai báo ở cấp Pod

```yaml
spec:
  securityContext:
    sysctls:
      - name: net.ipv4.ip_local_port_range
        value: "10240 65535"
```

**Không apply ví dụ này như lab bắt buộc.** Kubernetes phân biệt những sysctls **safe** được phép trong điều kiện nhất định và những thông số unsafe/không được namespace hóa đúng. Hỗ trợ phụ thuộc phiên bản Kubernetes/kernel và cấu hình kubelet; giá trị mặc định/danh sách safe sysctls có thể thay đổi.

Không dùng container privileged hoặc sửa kubelet `allowedUnsafeSysctls` trên production để làm một ứng dụng chạy. Nếu business cần tuning sysctl, xem ảnh hưởng kernel, workload isolation, benchmarking, review platform và cách rollback.

### 10.2. Những thứ có thể gây hiểu lầm

- Cấu hình sysctl trong Pod không đồng nghĩa sửa mọi namespace/global setting của Node.
- UID root trong container không tự cho quyền sửa sysctls không được allow.
- Tăng `net.core.*` hoặc `net.ipv4.*` không tự tăng throughput nếu bottleneck ở backend, network policy hay resource requests.
- Một sysctl được phép ở cluster A có thể bị policy/Node/version từ chối ở cluster B.

### 10.3. Windows containers dùng security model khác

Windows có `windowsOptions` ở Pod/container khi được hỗ trợ, ví dụ:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: windows-example
spec:
  os:
    name: windows
  containers:
    - name: app
      image: example.invalid/windows-app:1.0
      securityContext:
        windowsOptions:
          runAsUserName: "ContainerUser"
```

**Không apply mẫu này:** image là placeholder và Pod cần Windows Node/image phù hợp. Các trường Linux như capabilities, SELinux, seccomp, `fsGroup` hoặc `allowPrivilegeEscalation` **không mang cùng ý nghĩa trên Windows**. Pod Security Standards có các quy tắc phụ thuộc `spec.os.name` khi phiên bản hỗ trợ.

Một manifest bảo mật dùng trên Linux không nên được sao chép nguyên vẹn sang Windows và coi là đã kiểm chứng.

### 10.4. User namespaces/rootless là một trục khác

Trong một số môi trường, user namespaces ánh xạ UIDs giữa container và host để giảm quyền của root bên trong container đối với host. Hỗ trợ phụ thuộc Kubernetes, kernel, CRI và volume driver, nhất là với PVC/CSI.

**Không coi user namespaces = `runAsNonRoot`**, và không mặc định mọi backend hỗ trợ UID mapping. Mỗi cơ chế cần được review theo threat model và compatibility matrix.

## 11. Pod Security Standards và Admission: securityContext được kiểm ở đâu?

### 11.1. Ba mức Pod Security Standards

Kubernetes định nghĩa các cấp chính sách bảo mật Pod ở mức tiêu chuẩn:

| Mức | Mục đích | Hệ quả tổng quát |
|---|---|---|
| **Privileged** | Cho phép nhiều quyền/cấu hình cần cho workloads platform | Hạn chế thấp nhất; rủi ro cao nếu dùng rộng |
| **Baseline** | Ngăn các quyền/cấu hình dễ dẫn tới privilege escalation rõ rệt | Mức bảo vệ cơ bản cho phần lớn Pod |
| **Restricted** | Khuyến khích hardening/least privilege | Yêu cầu non-root/giới hạn privilege và nhiều điều kiện khác theo OS/version |

**Đừng đồng nhất “Restricted” với một YAML snippet có đủ mọi cấu hình bảo mật tốt.** Chuẩn này kiểm tra một danh sách trường/giá trị; một số hardening bổ sung như `readOnlyRootFilesystem: true` có thể được khuyến nghị nhưng **không phải một điều kiện bắt buộc của Restricted trong mọi phiên bản**.

### 11.2. Pod Security Admission (PSA)

PSA là cơ chế admission built-in có thể áp chuẩn ở phạm vi namespace qua labels:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: restricted-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
```

Ba mode:

- `enforce`: từ chối Pod creation/update không tuân chính sách tại admission, theo logic áp dụng.
- `warn`: trả warning khi API request tạo/chỉnh Pod/workload có thể vi phạm chính sách.
- `audit`: gắn thông tin audit phục vụ hệ thống audit nếu được cấu hình.

**Warning/audit không tự chặn Pod**. Nếu chỉ có `warn`, bạn có thể vẫn tạo Pod không an toàn; không coi một cluster “có cảnh báo Restricted” là đã enforce.

### 11.3. Giới hạn của Namespace labels

Các namespace được tạo bởi user và chứa workloads khác nhau có thể dùng chính sách khác nhau theo thiết kế bảo mật. Tuy nhiên:

- Quyền sửa labels namespace cần được kiểm soát bằng RBAC/admission.
- Policy có thể có exempted users/runtime classes/namespaces do admin định nghĩa.
- PSA áp vào **Pod admission**, và những resource như Deployment có thể được kiểm tra để cảnh báo tùy admission handling; cuối cùng Pod mới bị từ chối nếu spec không đạt enforce.
- PSA không thay runtime enforcement: một trường đã được admission chấp nhận vẫn có thể thất bại khi kubelet/runtime không hỗ trợ.
- PSA không tự hạn chế kết nối mạng, RBAC của ServiceAccount, image provenance hoặc data exfiltration.

**Không đổi label enforce sang privileged trên namespace dùng chung** chỉ để triển khai một Pod lỗi; đó là thay đổi security boundary ở quy mô namespace.

### 11.4. Vì sao nên pin policy version?

`pod-security.kubernetes.io/enforce-version: latest` dùng phiên bản policy cập nhật theo API server, phù hợp lab mới nhưng có thể tạo **thay đổi hành vi khi cluster upgrade**.

Trong production, đội platform có thể pin version như `v1.31` hoặc một release đã được review, sau đó nâng có kiểm soát. **Không cố định một version duy nhất cho mọi cluster**; chọn theo phiên bản Kubernetes đang chạy và release plan.

### 11.5. Các trường thường được Restricted xem xét

Đối với Linux Pods trong các phiên bản hỗ trợ, nhiều điều kiện Restricted liên quan:

- `runAsNonRoot: true` ở scope phù hợp và không chạy `runAsUser: 0`.
- `allowPrivilegeEscalation: false` cho từng Linux container.
- `capabilities.drop: ["ALL"]`; giới hạn capabilities có thể thêm (ví dụ NET_BIND_SERVICE theo chuẩn/version).
- `seccompProfile.type` là RuntimeDefault/Localhost theo yêu cầu chính sách; không Unconfined.
- Không `privileged: true`.
- Không các loại host namespaces, hostPath hay quyền/procMount vượt mức cho phép.
- Hạn chế AppArmor/SELinux options, sysctls, volumes và một số fields khác theo policy version.

Danh sách thực tế là **quy tắc PSS của phiên bản cluster**, không chỉ các dòng trong ví dụ. Có thể có điều kiện riêng cho Linux/Windows và thay đổi qua releases.

### 11.6. PSA không tự sửa Pod

PSA không tự:

- Đổi UID root thành UID 10001.
- Thêm `capabilities.drop ALL`.
- Tạo `emptyDir` cho app cần `/tmp`.
- Chỉnh `fsGroup` hoặc ownership PVC.
- Chọn một seccomp/AppArmor profile cho image chưa hỗ trợ.

Nó **kiểm tra và chấp nhận/từ chối hoặc cảnh báo**. Người viết manifest hoặc một mutating admission policy (nếu platform đã cấu hình) mới sửa các giá trị. Không dựa vào “namespace Restricted sẽ tự harden mọi Pod”.

### 11.7. Một số ngoại lệ cần platform quản lý

Các workloads hạ tầng như CNI/CSI/Node logging agents có thể cần host namespaces, privileged hoặc mounts đặc biệt. Cách an toàn là:

- Tách namespace/ServiceAccounts với quyền giới hạn và ownership rõ.
- Review threat model, lý do exception, image provenance và lifetime.
- Dùng cơ chế exemption/admission được cấu hình bởi platform owners.
- Không để ứng dụng thường nằm trong namespace có quyền privileged chỉ để “đỡ lỗi”.

**PSA Restricted là mục tiêu tốt cho application workloads**, nhưng việc áp dụng nên theo **canary/staging**, không bật enforce trên namespace production có hàng trăm workloads chưa inventory.

## 12. Bản mẫu Linux workload theo nguyên tắc least privilege

### 12.1. Mẫu Pod phù hợp nhiều ứng dụng

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: hardened-app
  namespace: app
  labels:
    app: hardened-app
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    fsGroup: 20001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "id; exec sleep 3600"]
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
          memory: 64Mi
      volumeMounts:
        - name: tmp
          mountPath: /tmp
  volumes:
    - name: tmp
      emptyDir: {}
```

**Đây là mẫu học thuật**. Namespace `app` phải có thật, image/runtime/volume policies cần phù hợp; không dùng manifest này như một cơ chế thay thế quy trình review production. Chọn UID/GID theo image ứng dụng chứ không mặc định mọi sản phẩm tương thích `10001`.

### 12.2. Trường nào thực sự thuộc PSA Restricted?

Điều quan trọng khi review:

- Non-root, no privilege escalation, seccomp RuntimeDefault, drop capabilities và cấm privileged thường phục vụ PSS Restricted.
- `readOnlyRootFilesystem: true` là **hardening bổ sung có giá trị**, nhưng đừng mô tả nó là luôn bắt buộc của PSA Restricted.
- `fsGroup` giúp quyền dữ liệu khi driver hỗ trợ, **không phải một giá trị cụ thể phải đặt để đạt Restricted**.
- `automountServiceAccountToken: false` giảm token exposure khi ứng dụng không cần gọi Kubernetes API, **nằm ngoài securityContext và không tự là một điều kiện Restricted bắt buộc**.
- `resources.requests/limits` giúp quản lý tài nguyên; không phải tất cả chúng đều do PSS Restricted yêu cầu.

Phân biệt **“đạt policy admission”** với **“đủ chặt cho threat model của ứng dụng”**. Một Pod có thể đạt Restricted nhưng ServiceAccount vẫn có RBAC quá rộng hoặc kết nối egress không bị giới hạn.

### 12.3. SecurityContext trong Deployment template

Khi dùng Deployment, securityContext cấp Pod nằm ở:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
  namespace: app
spec:
  replicas: 2
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: busybox:1.36
          command: ["/bin/sh", "-c", "exec sleep 3600"]
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
            readOnlyRootFilesystem: true
          volumeMounts:
            - name: tmp
              mountPath: /tmp
      volumes:
        - name: tmp
          emptyDir: {}
```

**Để ý độ sâu YAML**: Pod securityContext nằm ở `spec.template.spec.securityContext`, còn container securityContext nằm ở `spec.template.spec.containers[].securityContext`. Đặt nhầm một cấp có thể bị schema validation từ chối hoặc làm mất hiệu lực mong muốn.

### 12.4. Trường hợp nhiều containers cần review thêm

Một service mesh sidecar hoặc logging agent được inject vào Pod có thể:

- Override UID/GID hoặc seccomp ở container riêng.
- Cần writable volume hoặc capability đặc biệt.
- Thay đổi network/iptables setup qua init container.
- Tạo khác biệt giữa Pod template ban đầu và PodSpec đã được admission mutation.

Hãy kiểm tra **Pod cuối cùng thực sự được tạo**, kể cả `initContainers` và `ephemeralContainers` khi phù hợp. Không chỉ xem một container trong Deployment rồi kết luận cả Pod đạt least privilege.

## 13. Lab kind: chạy Pod non-root và kiểm tra admission Restricted

Lab này có **ba phép thử độc lập**:

1. **Positive test:** tạo một Pod BusyBox với UID/GID non-root, drop ALL, no privilege escalation, seccomp RuntimeDefault, rootfs read-only và `/tmp` là writable `emptyDir`.
2. **Negative test:** gửi manifest **không tuân Restricted** ở chế độ `--dry-run=server`, quan sát PSA từ chối mà **không thực sự tạo Pod không an toàn**.
3. **Readback/observability:** dùng `kubectl exec` và `kubectl get/describe` để so sánh PodSpec mong muốn với danh tính/quyền thực trong process.

**Điều kiện quan trọng:** Chỉ thử trên cluster **kind riêng của bạn**; không dùng production. Bài không thực thi lệnh này hộ người học và không tuyên bố kết quả đã được kiểm nghiệm trên Node thực. Nếu cluster không hỗ trợ/không bật Pod Security Admission, negative test có thể không bị từ chối; lúc đó phải ghi đúng kết quả môi trường.

### 13.1. Mô hình lab và ranh giới

```text
kind cluster:          workload-security-lab
kubectl context:       kind-workload-security-lab
namespace:             workload-security-lab

namespace PSA labels:
  enforce: restricted
  warn: restricted
  audit: restricted

Pod positive:          hardened-probe
Pod negative:          insecure-probe  (chỉ server dry-run)
Image:                 busybox:1.36
Filesystem writable:   emptyDir mounted tại /tmp
Node hostPath/PVC:     KHÔNG sử dụng
```

Để tránh side effects, image chỉ chạy `id`, tạo một tệp thử tại `/tmp` và ngủ. Không cần Secret, ServiceAccount token, network egress hay quyền Node đặc biệt.

### 13.2. Preflight công cụ và cluster

Yêu cầu:

- `kubectl` và `kind` phù hợp.
- Container engine đã được kind hỗ trợ, đủ tài nguyên cho cluster riêng.
- Kéo được image `busybox:1.36`.
- Có quyền tạo và xóa **cluster lab do chính bạn quản lý**, không chứa dữ liệu cần giữ.

```bash
kubectl version --client
kind version
kind get clusters
```

**Nếu tên `workload-security-lab` đã tồn tại, không xóa/ghi đè khi chưa chắc thuộc sở hữu bạn.** Chọn tên khác và cập nhật context ở tất cả các lệnh.

Lưu file local của người học `kind-security-lab.yaml`:

```yaml
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
  - role: worker
```

Với tên còn trống và chỉ trên máy của bạn:

```bash
kind create cluster \
  --name workload-security-lab \
  --config kind-security-lab.yaml

kubectl config get-contexts

kubectl --context kind-workload-security-lab \
  cluster-info

kubectl --context kind-workload-security-lab \
  get nodes -o wide
```

**Không dùng context ngầm** khi thực hành. Mọi lệnh có khả năng thay đổi cluster được pin qua `--context kind-workload-security-lab`.

### 13.3. Tạo namespace riêng

Kiểm tra:

```bash
kubectl --context kind-workload-security-lab \
  get namespace workload-security-lab
```

Chỉ tạo khi Namespace không tồn tại và cluster là của bạn:

```bash
kubectl --context kind-workload-security-lab \
  create namespace workload-security-lab
```

**Nếu namespace đã có tài nguyên người khác**, chọn tên khác và sửa các manifest, không xóa namespace đó để lấy tên.

### 13.4. Bật PSA Restricted chỉ cho namespace lab

```bash
kubectl --context kind-workload-security-lab \
  label namespace workload-security-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/enforce-version=latest \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl --context kind-workload-security-lab \
  get namespace workload-security-lab --show-labels
```

Trên namespace lab mới, ba labels là cách mô tả chính sách. **Không áp lệnh label này vào namespace dùng chung** vì enforce có thể ngăn Pod mới của ứng dụng khác.

Đọc thêm:

```bash
kubectl --context kind-workload-security-lab \
  describe namespace workload-security-lab
```

Nếu API server không dùng PSA plugin, không thể tuyên bố label đã enforce chỉ vì lệnh label thành công. Negative test và audit/admission configuration cần xác minh.

### 13.5. Manifest positive: hardened-probe

Lưu `hardened-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: hardened-probe
  namespace: workload-security-lab
  labels:
    app.kubernetes.io/name: hardened-probe
spec:
  restartPolicy: Always
  automountServiceAccountToken: false
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    fsGroup: 20001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: inspector
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "Process identity:"
          id
          echo "Writable tmp test:"
          printf 'lab-ok\n' > /tmp/marker.txt
          cat /tmp/marker.txt
          echo "Container ready for read-only inspection"
          exec sleep 3600
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      volumeMounts:
        - name: tmp
          mountPath: /tmp
  volumes:
    - name: tmp
      emptyDir: {}
```

Giải thích từng mục:

| Field | Giá trị | Ý định |
|---|---|---|
| `runAsUser` | 10001 | Không chạy UID 0 |
| `runAsGroup` | 10001 | Primary GID không phải 0 |
| `runAsNonRoot` | true | Cấm cấu hình process root |
| `fsGroup` | 20001 | Bổ sung nhóm volume khi được hỗ trợ |
| `seccompProfile.type` | RuntimeDefault | Dùng seccomp profile runtime |
| `privileged` | false | Không chạy privileged container |
| `allowPrivilegeEscalation` | false | Hạn chế tăng privilege qua exec |
| `capabilities.drop` | ALL | Bỏ Linux capabilities mặc định |
| `readOnlyRootFilesystem` | true | Giảm ghi vào filesystem gốc |
| `emptyDir → /tmp` | writable nếu quyền phù hợp | Chỉ cho app có không gian tạm |
| `automountServiceAccountToken` | false | Không mount token Kubernetes API khi không cần |
| `resources` | requests/limits nhỏ | Giữ thí nghiệm tiết kiệm tài nguyên |

**Không có `privileged: true` hay hostPath**; không cần thao tác trên Node host. Nếu Pod bị admission/RuntimeDefault/volume permission từ chối, đọc Events để tìm lớp lỗi thay vì loại bỏ các control bảo mật.

### 13.6. Preflight manifests bằng API server

```bash
kubectl --context kind-workload-security-lab \
  -n workload-security-lab \
  apply --dry-run=server -f hardened-pod.yaml -o name

kubectl --context kind-workload-security-lab \
  -n workload-security-lab \
  diff -f hardened-pod.yaml
```

`kubectl diff` có thể trả exit code 1 vì có khác biệt, không phải mọi exit code 1 đều là lỗi YAML. `--dry-run=server` dùng API admission/schema và **không tạo Pod thật**, nên chưa xác minh runtime/UID/fsGroup/volumes.

Khi API chấp nhận manifest và cluster/context đúng:

```bash
kubectl --context kind-workload-security-lab \
  -n workload-security-lab \
  apply -f hardened-pod.yaml

kubectl --context kind-workload-security-lab \
  -n workload-security-lab \
  wait --for=condition=Ready pod/hardened-probe --timeout=180s

kubectl --context kind-workload-security-lab \
  -n workload-security-lab \
  get pods -o wide
```

Nếu Pod ở `Pending`, `ContainerCreating` hoặc `CreateContainerConfigError`, **dừng bước validation**; đọc `describe pod` và Events trước khi thay đổi spec.

### 13.7. Quan sát UID/GID, groups và hoạt động ứng dụng

```bash
kubectl --context kind-workload-security-lab \
  -n workload-security-lab \
  logs pod/hardened-probe -c inspector

kubectl --context kind-workload-security-lab \
  -n workload-security-lab \
  exec hardened-probe -c inspector -- id

kubectl --context kind-workload-security-lab \
  -n workload-security-lab \
  exec hardened-probe -c inspector -- sh -c 'id -u; id -g; id -G'

kubectl --context kind-workload-security-lab \
  -n workload-security-lab \
  exec hardened-probe -c inspector -- cat /tmp/marker.txt
```

Kỳ vọng:

- UID là 10001, primary GID 10001.
- Process có thể mang group 20001 tùy volume/group handling tương ứng.
- Tệp `/tmp/marker.txt` chứa `lab-ok`.
- Không cần UID 0/privileged để ghi vào đúng thư mục volume tạm.

**Phần nhóm bổ sung có thể khác giữa images/runtime**; đừng dùng việc xuất hiện thêm group làm bằng chứng dữ liệu đã bị lộ, cần xem behavior merge group thực. Đối với bài tập này, chỉ xác minh các giá trị mà manifest đã yêu cầu và hiểu bất kỳ khác biệt nào.

### 13.8. Kiểm tra NoNewPrivs, CapEff và seccomp bằng /proc

Trên Linux và image có `grep`:

```bash
kubectl --context kind-workload-security-lab \
  -n workload-security-lab \
  exec hardened-probe -c inspector -- \
  sh -c 'grep -E "^(Uid|Gid|Groups|NoNewPrivs|CapEff|Seccomp):" /proc/1/status'
```

Các trường có thể quan sát:

- `Uid`/`Gid`: danh tính process.
- `Groups`: group membership theo kernel.
- `NoNewPrivs`: 1 khi cơ chế no_new_privs đang được áp.
- `CapEff`: effective capability bitmask; với drop ALL thường mong muốn không có effective caps.
- `Seccomp`: trạng thái seccomp mode; giá trị filter thường biểu diễn bằng 2.

**Giới hạn bằng chứng:** `Seccomp=2` không tiết lộ tên/profile cụ thể của bộ lọc; `CapEff` là bitmask phải giải mã nếu đánh giá sâu, không khẳng định mọi capabilities đã bị drop chỉ vì một grep nếu runtime không như dự kiến. Nếu runtime/OS không expose các trường, đọc Node/CRI information thay vì coi mẫu sai.

### 13.9. Quan sát root filesystem read-only

Chỉ trong Pod lab:

```bash
kubectl --context kind-workload-security-lab \
  -n workload-security-lab \
  exec hardened-probe -c inspector -- \
  sh -c 'touch /etc/lab-should-fail 2>&1 || echo EXPECTED_WRITE_FAILURE'

kubectl --context kind-workload-security-lab \
  -n workload-security-lab \
  exec hardened-probe -c inspector -- \
  sh -c 'touch /tmp/lab-should-succeed && echo TMP_WRITE_OK'
```

Kỳ vọng: không tạo tệp ở `/etc`, tạo tệp ở `/tmp` được. Nhưng **lỗi `/etc` có thể xuất phát từ UID permission**, không đủ chứng minh rootfs read-only nếu chỉ nhìn exit code; phải đối chiếu PodSpec/CRI mount metadata.

Không lặp phép thử trên một container dữ liệu production vì thư mục có thể được mount khác hoàn toàn.

### 13.10. Kiểm tra securityContext từ API object

```bash
kubectl --context kind-workload-security-lab \
  -n workload-security-lab \
  get pod hardened-probe \
  -o jsonpath='{.spec.securityContext}{"\n"}'

kubectl --context kind-workload-security-lab \
  -n workload-security-lab \
  get pod hardened-probe \
  -o jsonpath='{.spec.containers[0].securityContext}{"\n"}'

kubectl --context kind-workload-security-lab \
  -n workload-security-lab \
  describe pod hardened-probe
```

Đọc cả **cấp Pod và container**, rồi đối chiếu với `/proc/1/status`, nhóm và writable mounts. Đó là bước phân biệt **desired state trong API** và **behavior trong container**.

### 13.11. Negative test: PSA từ chối một Pod dùng UID root

Chúng ta **không cần chạy thật một container privileged** để chứng minh PSA Restricted. Chỉ cần một manifest không tuân non-root/no-escalation, được gửi dưới dạng **server dry-run**.

Lưu file local `insecure-pod-dryrun.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: insecure-probe
  namespace: workload-security-lab
spec:
  restartPolicy: Never
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "id; sleep 3600"]
      securityContext:
        runAsUser: 0
        runAsNonRoot: false
        allowPrivilegeEscalation: true
```

Manifest này **cố ý thiếu** yêu cầu Restricted, không có seccomp RuntimeDefault hoặc drop ALL và cho chạy root. **Không dùng `kubectl apply` thường với manifest này.**

Chỉ thực hiện:

```bash
kubectl --context kind-workload-security-lab \
  -n workload-security-lab \
  apply --dry-run=server \
  -f insecure-pod-dryrun.yaml -o name
```

Kết quả kỳ vọng khi PSA Restricted đang enforce: API trả lỗi từ chối, có thể liệt kê các điều kiện như must run as non-root, privilege escalation, capabilities, seccomp. **Lỗi exit code khác 0 là kỳ vọng của negative test**, không phải lỗi của positive manifest.

Nếu API server chấp nhận dry-run dù namespace đã có label, hãy kiểm tra PSA đã được bật trong cluster chưa, label/namespace có đúng không, các exemptions của admin và cluster version. Không khẳng định đã kiểm soát chính sách khi chưa có bằng chứng admission thực.

### 13.12. Kiểm tra negative test không tạo Pod

```bash
kubectl --context kind-workload-security-lab \
  -n workload-security-lab \
  get pod insecure-probe
```

Nếu API báo NotFound, điều đó tương thích với phép thử **dry-run không tạo Pod**. Nhưng NotFound một mình không chứng minh PSA đã deny; nó cũng xảy ra khi dry-run được admission chấp nhận nhưng không persist. Cần **kết hợp output từ lệnh dry-run** để kết luận.

### 13.13. Bài thử kế thừa/override không cần tạo Pod mới

Mẫu YAML cần đọc:

```yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 20001
  containers:
    - name: main
      securityContext:
        allowPrivilegeEscalation: false
    - name: sidecar
      securityContext:
        runAsUser: 10002
        runAsGroup: 10002
        allowPrivilegeEscalation: false
```

Hãy tự giải:

- `main` có UID/GID 10001.
- `sidecar` có UID/GID 10002.
- Cả hai dùng `runAsNonRoot: true` nếu không ghi đè.
- `fsGroup: 20001` thuộc Pod.
- Mỗi container cần khai báo riêng các trường chỉ có container scope như `capabilities` và `readOnlyRootFilesystem`; mẫu trích trên cố ý chưa đủ một Pod Restricted hoàn chỉnh.

**Không cần dùng một container root để chứng minh precedence.** Hai non-root UIDs khác nhau đã đủ làm rõ quy tắc.

### 13.14. Bảng kết quả mong muốn

| Bước | Thao tác | Bằng chứng cần có | Không được suy |
|---|---|---|---|
| Namespace | PSA labels Restricted | Labels xuất hiện trên namespace | PSA chắc chắn đang enforce nếu chưa test |
| Positive dry-run | `hardened-pod.yaml` | API admission chấp nhận | Container sẽ startup thành công |
| Positive Pod | Apply + wait Ready | Pod Ready trong cluster lab | Mọi image khác đều non-root-compatible |
| Identity | `id` | UID 10001, GID 10001 | Mọi process đều bất biến UID |
| Groups | `id -G`/`/proc/1/status` | Groups theo kernel | fsGroup luôn chown mọi CSI volume |
| Privileges | CapEff, NoNewPrivs | Kernel indicators ở process | Không còn lỗ hổng kernel |
| Seccomp | `Seccomp` field | Có filter nếu runtime áp | Filter chính xác giống nhau ở mọi Node |
| Rootfs | Write fail ở /etc, /tmp success | Rootfs policy + writable volume | Filesystem bất kỳ đều read-only |
| Negative dry-run | Manifest không tuân PSS | API deny khi PSA enforce | Manifest được chạy thật |
| Cleanup | Delete đúng Pod/namespace/cluster lab | Không còn resource của bài | Không ảnh hưởng cluster khác |

### 13.15. Dọn dẹp theo phạm vi sở hữu

Chỉ trên cluster kind **do bạn tạo riêng**:

```bash
kubectl --context kind-workload-security-lab \
  cluster-info

kubectl --context kind-workload-security-lab \
  -n workload-security-lab \
  get pods

kubectl --context kind-workload-security-lab \
  -n workload-security-lab \
  delete -f hardened-pod.yaml
```

Không xóa `insecure-pod-dryrun.yaml` khỏi cluster vì nó **chưa hề được tạo**. Nếu một tài nguyên trùng tên do người khác sở hữu, dừng cleanup và xác định owner.

Khi chắc chắn namespace không có tài nguyên ngoài bài và thuộc bạn:

```bash
kubectl --context kind-workload-security-lab \
  delete namespace workload-security-lab
```

Nếu cluster kind hoàn toàn disposable do chính bạn tạo:

```bash
kind delete cluster --name workload-security-lab
```

**Lệnh cuối xóa toàn bộ kind cluster**, không chỉ Pod. Không xóa nếu cluster chứa bài lab/dữ liệu người khác hoặc còn được dùng cho công việc khác. Không chạy thao tác dọn này trên production.

### 13.16. Những điều lab chưa chứng minh

Lab **không** kiểm thử:

- Tất cả hệ điều hành/architectures/CRI runtimes.
- AppArmor Localhost/SELinux policy và Node kernel audit.
- CSI/NFS/PVC ownership khi áp fsGroup.
- User namespaces và supplementalGroupsPolicy Strict.
- ServiceAccount RBAC, Secret access, egress firewall và image vulnerabilities.
- Database app có chạy được non-root không.
- Ảnh hưởng throughput/latency khi seccomp hoặc read-only filesystem.
- Namespace Restricted của production có admission exemptions hay policy khác không.

Kết quả cần ghi là **một Pod lab phù hợp cấu hình đã chạy và một manifest không tuân policy bị deny ở API theo điều kiện kiểm chứng**, không suy rộng thành “cluster đã được bảo mật toàn diện”.

## 14. Tích hợp securityContext với ServiceAccount, RBAC và NetworkPolicy

### 14.1. Process non-root không thay danh tính Kubernetes API

Một Pod chạy UID 10001 có thể vẫn có ServiceAccount token được mount và RBAC cho phép đọc Secrets hoặc sửa Deployments nếu role quá rộng. **UID Linux không phải Kubernetes API identity**.

Nếu ứng dụng không cần gọi Kubernetes API:

```yaml
spec:
  automountServiceAccountToken: false
```

Nếu ứng dụng cần gọi API, dùng **ServiceAccount riêng với RBAC tối thiểu**, token audience/expiration phù hợp và audit. Đừng chuyển sang `default` ServiceAccount có quyền cao chỉ để app hoạt động.

### 14.2. Container được drop caps vẫn có thể gửi request ra mạng

`capabilities.drop ALL` không tự chặn HTTP egress. Khi cần cô lập backend/internal service, dùng:

- NetworkPolicy ingress/egress với CNI có enforcement thật.
- API Gateway/service mesh authorization/TLS/mTLS khi phù hợp.
- Cloud firewall/security group/equivalent network layer.
- Application authn/authz và rate limits.

**Không mô tả securityContext là firewall**. Container non-root vẫn có thể gửi outbound TCP thông thường nếu mạng cho phép.

### 14.3. Một Pod với Secret mount có thể đọc được Secret

Nếu Pod được cấp Secret volume/environment, app với UID non-root vẫn có thể đọc nội dung nếu mount/file mode/permissions cho phép. Đặt read-only root filesystem không ngăn việc **đọc Secret**.

Vì vậy:

- Chỉ mount Secret cần cho container cụ thể, tránh mount rộng sang sidecars.
- Không ghi Secret ra logs/debug dump.
- Kiểm soát ServiceAccount RBAC và Secret readers.
- Rotate/expire credentials và dùng external secret management khi phù hợp.
- Xem xét dữ liệu trong crash dump, writable tmp và backup.

### 14.4. Privileged/hostPath là ngoại lệ ở lớp khác

Một Pod `privileged: false` nhưng được phép mount hostPath nhạy cảm có thể vẫn đọc/ghi vào Node theo quyền được cấp. Ngược lại Pod không có hostPath nhưng chạy privileged có thể tiếp cận tài nguyên runtime/kernel rất rộng.

Thiết kế phòng vệ cần **cả hai**: tránh privileged/capabilities nguy hiểm **và** cấm hostPath/host namespaces không cần thiết qua PSA/ValidatingAdmissionPolicy.

### 14.5. Ưu tiên nguồn cấu hình và audit

SecurityContext của một workload có thể xuất hiện từ:

1. Manifest Helm/Kustomize/GitOps.
2. Deployment/StatefulSet/Job Pod template.
3. Mutating admission webhook hoặc sidecar injection.
4. Runtime/kubelet defaulting khi trường không được khai báo.

Khi kiểm tra drift:

- Xem source of truth.
- Đọc Pod object thực tế sau admission.
- Kiểm chứng runtime process/mounts khi được phép.
- Xác định owner của defaults và exception.

Nếu chỉnh tay Pod/Deployment mà GitOps controller điều hòa lại, thay đổi có thể bị đảo ngược. **Đưa hardening vào quy trình build/deploy** thay vì vá ngẫu hứng trong production.

## 15. Troubleshooting: từ lỗi admission đến lỗi runtime

### 15.1. Xác định lớp thất bại trước khi sửa YAML

Một Pod hardening lỗi có thể đến từ:

```mermaid
flowchart TD
    A["Workload không khởi động<br/>hoặc không truy cập được dữ liệu"] --> B{"API server đã chấp nhận<br/>Pod creation?"}
    B -->|"Không"| C["PSA/validating admission,<br/>schema/API version, RBAC"]
    B -->|"Có"| D{"Pod đã được schedule<br/>và container được tạo?"}
    D -->|"Không"| E["Scheduler, image pull, volumes,<br/>RunAsNonRoot, seccomp/AppArmor availability"]
    D -->|"Có"| F{"Container chạy nhưng<br/>app báo lỗi?"}
    F -->|"Có"| G["UID/GID/volume permissions,<br/>rootfs read-only, caps, LSM, syscalls"]
    F -->|"Không"| H["Kiểm tra security context thực,<br/>SLO và chính sách least privilege"]
```

**Thứ tự này quan trọng:** PSA từ chối Pod không thể được “sửa” bằng lệnh `chmod` bên trong container chưa tồn tại; mount PVC permission lỗi không thể được giải bằng cách thay `spec.containers[].securityContext.seccompProfile` nếu không có bằng chứng.

### 15.2. Lệnh chẩn đoán cơ bản, chỉ đọc

```bash
kubectl config get-contexts

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pods -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe pod <POD_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get events --sort-by=.metadata.creationTimestamp

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pod <POD_NAME> -o yaml
```

Lưu lại API error/admission message khi `apply` thất bại, vì khi đó Pod **có thể chưa tồn tại** nên `describe pod` sẽ báo NotFound. Không tự tạo Pod root/privileged trên production để “reproduce” vấn đề.

### 15.3. Phân biệt PodSpec và effective runtime

Khi đã Running:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pod <POD_NAME> \
  -o jsonpath='{.spec.securityContext}{"\n"}'

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pod <POD_NAME> \
  -o jsonpath='{.spec.containers[*].name}{"\n"}'

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pod <POD_NAME> \
  -o jsonpath='{.spec.containers[*].securityContext}{"\n"}'

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  exec <POD_NAME> -c <CONTAINER_NAME> -- id
```

Lệnh `kubectl exec` có thể không được phép bởi RBAC hoặc image không có shell/tools. Đừng bật quyền exec rộng trong namespace production chỉ để chạy `id`; có thể dùng startup logs hoặc metrics thông qua quy trình được phê duyệt.

### 15.4. API từ chối vì Pod Security Restricted

Thông báo có thể liệt kê:

```text
violates PodSecurity "restricted:latest":
  allowPrivilegeEscalation != false
  unrestricted capabilities
  runAsNonRoot != true
  seccompProfile
```

Đây chỉ là **mẫu định hướng**, wording thay đổi theo policy version và spec cụ thể. Cách xử lý:

1. Xác minh namespace labels và policy version.
2. Đọc exact violated fields trong API response.
3. Kiểm tra **tất cả containers/initContainers/ephemeralContainers** và Pod defaults.
4. Sửa manifest trong source control; không chỉ sửa Pod sống.
5. Dùng `--dry-run=server` kiểm tra admission rồi rollout canary.

**Không đổi cả namespace sang `privileged`** để đưa một app vào chạy; đó là làm yếu hàng rào cho toàn bộ workloads trong namespace.

### 15.5. Admission từ chối do schema/field không được hỗ trợ

Ví dụ:

```text
unknown field "supplementalGroupsPolicy"
unknown field "appArmorProfile"
```

hoặc trường bị policy cấm. Có thể API server chưa hỗ trợ feature đó hoặc strict validation phát hiện field sai cấp/không hợp lệ. Kiểm tra:

- Kubernetes API server version, Node versions.
- Feature gate/support matrix nếu field mới.
- Pod-level vs container-level field placement.
- Cú pháp YAML/indentation.
- Cluster admission policies ngoài PSA.

**Không chuyển trường sang cấp khác theo phỏng đoán.** Nếu một field không có trong API của cluster, chọn bản manifest tương thích hoặc nâng nền tảng theo change plan được phê duyệt.

### 15.6. Pod không tạo container vì image chạy root

Dấu hiệu thường gặp:

```text
CreateContainerConfigError
container has runAsNonRoot and image will run as root
```

Đọc `kubectl describe pod`, image USER và UID thực. Phương án:

1. Chọn image/app version hỗ trợ non-root theo tài liệu.
2. Dùng `runAsUser`/`runAsGroup` phù hợp; bảo đảm entrypoint và data dirs accessible.
3. Build image chuyên dụng với non-root USER nếu cần.
4. Chạy integration test và readiness.

Không tự chuyển `runAsNonRoot: false` hoặc `runAsUser: 0` để đẩy production đi tiếp nếu đang áp Restricted.

### 15.7. Image có USER dạng tên, kubelet không xác minh được

Một số image khai báo:

```dockerfile
USER appuser
```

Kubelet có thể không xác định được UID số từ metadata ở bước kiểm tra `runAsNonRoot` trong một số trường hợp. Lỗi không tự chứng minh `appuser` tương ứng root; có thể chỉ thiếu thông tin xác minh.

Phương án hợp lệ: xác định UID/GID của account trong image, set `runAsUser: <APP_UID>`/`runAsGroup: <APP_GID>` là số non-zero **được ứng dụng hỗ trợ**; không thay UID bừa gây lỗi filesystem.

### 15.8. Process non-root bị chặn ghi PVC

Quan sát:

```text
EACCES: permission denied, open '/data/file.db'
```

Cần phân biệt:

- `/data` có được mount từ đúng PVC không?
- PVC/mount đang read-only?
- App UID/GID/groups có phù hợp owner/mode/ACL trên data directory?
- CSI có hỗ trợ fsGroup, mount options và ownership adjustment?
- SELinux/AppArmor có deny?
- Một Pod/Job khác đang giữ file hoặc volume bị mount lỗi?

**Không dùng `chmod -R 777 /data` hoặc `chown -R` trên production volume nếu chưa có backup/review**. Thao tác đệ quy có thể rất chậm hoặc gây mất kiểm soát quyền truy cập.

### 15.9. Root filesystem read-only làm ứng dụng không khởi động

Ví dụ:

```text
mkdir /var/cache/app: read-only file system
```

Đây có thể là lỗi **app cố ghi sai vị trí** sau khi bật `readOnlyRootFilesystem: true`. Giải pháp:

1. Xác định mọi đường writable bắt buộc qua logs/strace hợp lệ trên staging hoặc tài liệu vendor.
2. Chuyển cache/tmp sang `emptyDir`/PVC đúng nhu cầu.
3. Sửa app config chỉ vào path được phép.
4. Xác định owner/UID/GID cho path mới.
5. Test restart/rollout và không ghi dữ liệu quan trọng vào ephemeral volume.

Không tắt rootfs read-only cho toàn bộ workload nếu chỉ thiếu một mount `/tmp`.

### 15.10. “Operation not permitted” sau drop ALL

Một tool cũ gọi `chown`, `setuid` hoặc thay network config và thất bại. Cần:

- Xác định syscall/thao tác cụ thể và capability thiếu.
- Đánh giá có cần thay đổi ownership tại build/provisioning thay vì runtime không.
- Đánh giá có thể dùng port 8080 thay vì NET_BIND_SERVICE không.
- Chỉ add capability nhỏ nhất nếu được vendor và security review.
- Không add SYS_ADMIN/NET_ADMIN theo thói quen.

**Một số thao tác không được cho phép bởi cả seccomp/LSM**, nên add capability cũng chưa chắc giải quyết. Không tối ưu bằng cách nới tất cả policy cùng lúc.

### 15.11. Seccomp/AppArmor/SELinux deny khi app khởi động

Dấu hiệu:

- Container không khởi động do thiếu Localhost profile trên Node.
- Runtime từ chối một syscall.
- App đọc file bị MAC policy cấm dù Unix mode cho phép.

Hướng xử lý: kiểm tra Node/runtime support và logs của chính profile, xác minh Pod được schedule lên node pool nào, đối chiếu chính sách đang áp, thử canary trên staging. **Không tắt LSM/RuntimeDefault toàn cluster** để sửa một image.

### 15.12. fsGroup làm Pod start chậm

Một PVC có nhiều triệu files, khi start Pod, kubelet/driver xử lý ownership quá lâu. Xem:

- Volume type và CSI fsGroup support.
- Có recursive ownership changes không?
- Có thể dùng `fsGroupChangePolicy: OnRootMismatch` theo driver không?
- Có thể chuẩn bị ownership ở volume provisioning time không?
- Mỗi restart có thực sự cần chown không?

Không chạy `chown -R` trong initContainer lặp lại mỗi restart nếu không có kế hoạch về thời gian/capacity; có thể làm downtime nặng hơn.

### 15.13. Pod Running nhưng vẫn có nhóm root

Process:

```text
uid=10001 gid=0 groups=0,20001
```

Điều này có thể xảy ra khi chỉ set `runAsUser`, thiếu `runAsGroup` hoặc groups merge theo image/runtime. Cần:

1. Set primary non-root GID phù hợp.
2. Xem `supplementalGroups`/`fsGroup` và nhóm từ image.
3. Nếu cần, đánh giá `supplementalGroupsPolicy: Strict` chỉ trên phiên bản/Node hỗ trợ.
4. Kiểm tra quyền dữ liệu mà GID 0 đang cho phép.

Đừng tuyên bố “đã non-root hoàn toàn” chỉ vì `id -u` trả 10001 trong khi các nhóm/phần quyền khác chưa được xét.

### 15.14. Nhiều containers khiến chính sách không đồng nhất

Một Deployment có app chính hardened, nhưng sidecar còn:

```yaml
securityContext:
  privileged: true
```

Điều này vẫn là rủi ro **của toàn Pod**. Trong namespace Restricted, Pod creation có thể bị admission từ chối. Nếu sidecar được inject sau template validation, kiểm tra admission behavior và final PodSpec. Không gỡ PSA để giữ một sidecar version cũ chưa tương thích; yêu cầu vendor/platform cập nhật sidecar hoặc cung cấp exception có giới hạn và review.

### 15.15. Bảng triage nhanh

| Triệu chứng | Lớp thường liên quan | Bước đầu |
|---|---|---|
| `kubectl apply` bị Forbidden do Restricted | PSA/admission | Đọc violated fields/namespace labels |
| Unknown field trong manifest | API version/schema | Xem field placement/version |
| `CreateContainerConfigError` vì runAsNonRoot | Image user/kubelet | Xem image USER và UID số |
| `id -u` là 0 dù Pod muốn non-root | Override/mismatch | Xem final PodSpec và runtime |
| `id -g` là 0 | runAsGroup/image defaults | Chỉ định GID phù hợp |
| `permission denied` tại /data | UID/GID/fsGroup/ACL/CSI | Kiểm tra mount, owner, driver |
| `read-only file system` tại /var/cache | rootfs read-only | Mount writable path nhỏ |
| `Operation not permitted` | capabilities/seccomp/LSM | Xác định operation/syscall |
| AppArmor Localhost profile not found | Node/LSM | Kiểm tra profile distribution |
| SELinux AVC denied | SELinux labels | Dùng audit/Node logs theo quyền |
| CPU request thấp nhưng app không Ready | Không nhất thiết securityContext | Xem resources/liveness/logs |
| Sidecar không vào Restricted namespace | Sidecar securityContext | Review cả Pod final |
| Sau đổi fsGroup Pod start rất chậm | Ownership recursion/CSI | Kiểm tra fsGroupChangePolicy/driver |
| `Seccomp=2` nhưng app vẫn bị khai thác | Filter không phải bảo vệ toàn diện | Patch/vuln/image/other controls |
| Namespace có warn Restricted nhưng root Pod vẫn chạy | Chỉ warn, không enforce | Kiểm tra enforce mode/exceptions |
| Non-root vẫn đọc Secrets | Secret mount/RBAC | Giảm cấp phát Secret/token |

## 16. Runbook đưa workload cũ lên least privilege

### 16.1. Bước 0: kiểm kê runtime và nghiệp vụ

Trước khi sửa SecurityContext, xác minh:

1. Image/entrypoint đang chạy UID/GID nào; có file owner nào trong image?
2. App cần viết chính xác những đường dẫn nào? Có PVC, cache, log, temp?
3. App có cần bind port nhỏ hơn 1024 hoặc thực hiện thao tác privileged không?
4. Có initContainers, sidecars, service mesh injection hoặc CSI volume startup đặc thù không?
5. Node OS, kernel, CRI, seccomp/AppArmor/SELinux support matrix ra sao?
6. Namespace PSA enforce/warn/audit và policy version nào?
7. Pod serviceAccountName, RBAC, Secret access, NetworkPolicies ra sao?
8. Readiness, startup time, SLO và rollback strategy có đủ không?
9. Workload có PDB/StatefulSet/Jobs/volume retention khiến rollout nhạy cảm không?
10. Ai là owner ứng dụng, image, platform security và storage?

**Không triển khai đồng thời tất cả hardening flags vào một database production chưa được kiểm tra**. Một lỗi permission/volume có thể khiến nhiều replicas không Ready và chặn autoscaling/maintenance.

### 16.2. Bước 1: xác định baseline theo lớp

Mục tiêu thường dùng cho Linux application workload:

```yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      securityContext:
        allowPrivilegeEscalation: false
        privileged: false
        capabilities:
          drop: ["ALL"]
        readOnlyRootFilesystem: true
```

Đây là **trích template**, không phải manifest hoàn chỉnh. App có thể cần UID khác, fsGroup, volume mounts và exception đã review. Mỗi trường phải có rationale; không chọn UID 10001 chỉ vì một ví dụ hướng dẫn.

### 16.3. Bước 2: chuẩn bị image phù hợp

Thay vì bù quyền root ở runtime, ưu tiên:

- Build image có non-root user/group ổn định.
- Đặt ownership của thư mục trong image ngay khi build.
- Không phụ thuộc process setuid/privileged helpers ở startup.
- Cho app ghi vào các volume/path được cấu hình, không ghi lung tung vào rootfs.
- Listen trên port non-privileged như 8080; dùng Kubernetes Service để expose port 80.
- Chạy image với minimal dependencies, cập nhật vulnerability patches.
- Kết hợp digest pinning/signature policy khi tổ chức có quy trình.

**Không làm thay đổi image runtime dữ liệu stateful một cách tùy tiện**; cần test data directory ownership, migrations và recovery trước rollout.

### 16.4. Bước 3: đánh giá volume/file ownership

Với PVC:

```text
Application UID/GID?
Filesystem owner/mode/ACL?
CSI hỗ trợ fsGroup/chown hay không?
Volume có readOnly mount hay không?
Filesystem có SELinux/AppArmor policy đặc thù?
Thay quyền đệ quy tốn thời gian bao lâu?
```

Chỉ sau khi hiểu các thông số này mới quyết định `fsGroup`, `fsGroupChangePolicy` hoặc quy trình provision volume. Với raw Block, không dùng fsGroup như một lời giải tự động.

### 16.5. Bước 4: kiểm tra admission trước rollout

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  apply --dry-run=server -f approved-workload.yaml -o name

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  diff -f approved-workload.yaml
```

API dry-run kiểm tra schema và admission, nhưng **không chạy container**, không xác minh UID permissions/PVC hoặc Sidecar runtime. `kubectl diff` có thể trả code 1 nếu manifest có thay đổi.

Nếu namespace chỉ bật warn/audit, có thể dùng cảnh báo để **đo mức không tuân thủ** trước khi bật enforce. Nhưng không coi warn là enforcement.

### 16.6. Bước 5: rollout canary và integration tests

Một canary an toàn nên kiểm:

- Pod được API chấp nhận và schedule đúng Node.
- Process chạy UID/GID/groups kỳ vọng.
- CapEff/NoNewPrivs/Seccomp và LSM profile được áp theo khả năng quan sát.
- App khởi động, readiness/health checks đạt.
- App đọc Secret/config đúng quyền, không làm lộ dữ liệu.
- Filesystem root read-only nhưng đúng writable mounts hoạt động.
- PVC/CSI mount, permission và fsGroup startup latency trong giới hạn.
- HTTP/gRPC, database reads/writes và jobs không lỗi với non-root.
- Error rate/latency và security admission metrics không xấu đi.

Nếu test thất bại, điều tra **lớp cụ thể**; không đổi hàng loạt flags sang cấu hình yếu hơn cho toàn namespace.

### 16.7. Bước 6: rollout theo controller

Với Deployment:

- Chỉnh `spec.template.spec.securityContext` và từng container template.
- Xem rollingUpdate `maxSurge`/`maxUnavailable`, PDB, requests và khả năng quay về revision trước.
- Giám sát `kubectl rollout status` và toàn Pod statuses.
- Nếu Pod mới bị CrashLoopBackOff, rollout cần dừng/rollback theo change plan.

Với StatefulSet:

- Xem quorum, storage attach, ownership, identity và update strategy.
- Tránh đổi UID trên PVC chứa dữ liệu thật mà chưa test.
- Có backup và recovery plan trước khi thay người ghi dữ liệu.

Với Job/CronJob:

- Thử exit codes, retry/idempotency, quyền đọc/ghi output và securityContext ở Pod template.
- Không sửa Job đã chạy rồi mong mọi execution cũ thay UID.

### 16.8. Bước 7: quan sát sau triển khai

Theo dõi:

- Desired vs Ready/Available replicas và Pod restart reason.
- Admission denied/warn/audit theo namespace/policy.
- CreateContainerConfigError, CrashLoopBackOff và Permission denied logs.
- Seccomp/AppArmor/SELinux denials (nếu telemetry của platform cung cấp).
- PVC mount latency, file permission errors và application I/O.
- Requests/latency/p95-p99 và background job failures.
- Sidecar injection compatibility và ServiceAccount token usage.

**Không giả định có sẵn metric chuẩn mang một tên cố định cho mọi runtime/policy engine**. Xác định nguồn observability trong cluster hiện tại.

### 16.9. Bước 8: rollback có kiểm soát

Nếu canary fail:

1. Dừng rollout và giữ thông tin Pods/Events/logs cần thiết.
2. Tìm trường/phiên bản image gây lỗi.
3. Rollback Pod template/image về bản đã được kiểm chứng **theo quy trình**.
4. Không dùng rollback làm cớ để tắt PSA Restricted toàn namespace.
5. Nếu thay UID đã tác động ownership PVC, khôi phục quyền dữ liệu theo vendor/backup, không chỉ undo Deployment.
6. Kiểm tra application Ready/SLO, Secret access, file integrity và security posture sau rollback.

**Rollback Deployment manifest không tự hoàn nguyên owner của hàng triệu file đã bị chown**; đây là lý do cần canary và cân nhắc chi phí fsGroup/volume changes.

### 16.10. Checklist Go/No-go

| Kiểm tra | Go khi | No-go khi |
|---|---|---|
| Image support | UID/GID non-root được vendor/test xác nhận | App chỉ chạy root nhưng chưa có migration |
| Filesystem | Paths writable đã inventory/volumes chuẩn bị | App ghi ngẫu nhiên vào /etc,/var mà chưa sửa |
| PVC/CSI | Ownership/fsGroup/ACL có test | Định chmod 777 production volume |
| Capabilities | Drop ALL hoạt động, exception tối thiểu | Muốn SYS_ADMIN chỉ để fix EPERM |
| Runtime | Seccomp/AppArmor/SELinux hỗ trợ | Localhost profile không có trên Node |
| PSA | Dry-run và canary đạt chính sách | Cần tắt enforce toàn namespace để deploy |
| ServiceAccount | Token/RBAC tối thiểu | UID non-root nhưng token có cluster-admin |
| Controller | Rolling strategy/PDB và restore sẵn | DB quorum/backup chưa xác minh |
| Observability | Có logs, Events, SLO alerts | Không biết vì sao Pod CrashLoop |
| Rollback | Có owner và data permissions plan | Chỉ có `kubectl rollout undo` cho PVC thay owner |

### 16.11. SecurityContext as code

Để duy trì trạng thái mong muốn:

- Kiểm soát Pod templates trong Git/Helm/Kustomize.
- Tạo các kiểm tra schema và policy cho required fields.
- Lint manifest trước khi merge, nhất là `initContainers` và sidecars.
- Có policy exceptions rõ owner, lý do, phạm vi và thời hạn.
- Theo dõi drift giữa desired và live Pod specs, kể cả mutation/injection.
- Định kỳ nâng security posture theo image/runtime và Pod Security Standards version.

**Bảo mật workload thành công là trạng thái có thể chứng minh**, không phải một lần thêm vài dòng YAML rồi không kiểm thử nữa.

## 17. Tình huống thực tế: thiết lập sai và hậu quả vận hành

### 17.1. Tình huống A — securityContext đặt nhầm cấp

Developer muốn mọi container drop capabilities và viết:

```yaml
spec:
  securityContext:
    capabilities:
      drop: ["ALL"]
```

**Sai cấp.** `capabilities` thuộc container SecurityContext, không phải PodSecurityContext. API server strict validation có thể từ chối; đừng nghĩ field bị Kubernetes “tự hiểu”.

Cách đúng:

```yaml
spec:
  containers:
    - name: api
      securityContext:
        capabilities:
          drop: ["ALL"]
```

Phải áp cho **từng container** tương ứng, kể cả sidecar/init container theo policy.

### 17.2. Tình huống B — runAsUser non-zero nhưng group root

Ứng dụng:

```yaml
spec:
  securityContext:
    runAsUser: 10001
    runAsNonRoot: true
```

Khi exec thấy:

```text
uid=10001 gid=0(root)
```

Nếu image/runtime cho GID 0 mặc định, UID đã non-root nhưng primary group vẫn root. GID 0 có thể làm app được đọc/ghi các file group-owned mà bạn không định cấp. **Sửa bằng `runAsGroup` non-zero phù hợp**, kiểm tra group membership và quyền volume, không chỉ nhìn `id -u`.

### 17.3. Tình huống C — image USER là appuser

Image có `USER appuser`; Pod đặt `runAsNonRoot: true` nhưng kubelet báo không xác định được UID từ image. Không nên kết luận appuser chắc chắn root hay tắt non-root policy.

**Giải pháp:** tra UID/GID số của user trong image được tin cậy và đặt `runAsUser/runAsGroup` phù hợp; kiểm tra image ownership. Các image được build với named USER không phải lúc nào cũng cung cấp đủ thông tin cho kubelet verification.

### 17.4. Tình huống D — Pod defaults bị sidecar override

Pod-level:

```yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
```

Sidecar:

```yaml
securityContext:
  runAsUser: 10002
```

**Kết luận:** sidecar chạy UID 10002; Pod-level không phải “ép mọi container đúng 10001”. Điều này có thể hợp lệ nếu cả hai UIDs non-zero và sidecar có quyền dữ liệu phù hợp.

Nhưng nếu sidecar cố override thành UID 0 hoặc bật privileged trong namespace Restricted, PSA/admission có thể chặn Pod. Cần xem **final PodSpec**, không chỉ templates.

### 17.5. Tình huống E — Non-root app không ghi được PVC

Ứng dụng chuyển từ root sang UID 10001, filesystem PVC vẫn root:root 0700. App báo:

```text
EACCES: permission denied, open /data/state.db
```

**Không quay lại UID 0 ngay.** Xác minh volume owner/mode/ACL, CSI fsGroup support, `runAsGroup`/`fsGroup` và SELinux. Nếu cần migration owner, chạy trên bản sao hoặc trong maintenance window theo runbook và backup.

### 17.6. Tình huống F — Đặt fsGroup nhưng vẫn không ghi NFS

Pod có `fsGroup: 20001`, NFS share dùng root-squash/server ACL; writable path vẫn bị EACCES.

**Giải thích:** fsGroup không có quyền điều khiển mọi backend. Có thể cần sửa ACL/UID mapping ở server, chọn CSI/mount policy phù hợp hoặc chuẩn bị volume ownership trước. **Không dùng initContainer privileged để chown đệ quy NFS** chỉ vì YAML ngắn hơn.

### 17.7. Tình huống G — fsGroup làm startup kéo dài

PVC chứa hàng triệu files; sau bật fsGroup, mỗi Pod start mất nhiều phút vì ownership changes. Trong rollout, readiness suy giảm, PDB ngăn drain và HPA không đủ replicas.

**Đây là tác động vận hành của security change.** Xem `fsGroupChangePolicy: OnRootMismatch` nếu driver hỗ trợ, delegated fsGroup ở CSI và ownership strategy. Không chạy chown đệ quy vô hạn ở mỗi restart.

### 17.8. Tình huống H — readOnlyRootFilesystem làm Java app CrashLoop

Ứng dụng tạo thư mục `/var/tmp/app-cache` khi startup. Sau khi rootfs read-only, log báo:

```text
Read-only file system
```

**Hướng xử lý:** cấu hình app cache sang `/tmp` hoặc mount `emptyDir` riêng tại đúng đường cache. Không tắt read-only rootfs cho toàn workload chỉ để tạo được một thư mục.

**Đặc biệt:** nếu app ghi dữ liệu nghiệp vụ, dùng PVC/solution bền vững theo yêu cầu, không lưu nó trong emptyDir sẽ mất theo Pod.

### 17.9. Tình huống I — App cần bind port 80

Image non-root cố listen trên port 80 và gặp lỗi trong môi trường yêu cầu capability tương ứng. Developer định add SYS_ADMIN.

**Sai nguyên nhân và quá rộng.** Lựa chọn nên ưu tiên: app listen 8080, Service port 80 → targetPort 8080. Chỉ khi thật cần bind 80, đánh giá `NET_BIND_SERVICE` theo kernel/runtime và admission policy, không cấp SYS_ADMIN.

### 17.10. Tình huống J — Drop ALL làm tool chown thất bại

Init process của app cố `chown` tệp trên PVC mỗi start; sau `drop: ["ALL"]`, nó thất bại. Để phục hồi nhanh, operator muốn thêm `CHOWN`/`DAC_OVERRIDE`.

**Cần ưu tiên thiết kế quyền dữ liệu**: image build ownership, CSI fsGroup, provision directory. Thêm capability có thể không giải quyết NFS server ACL hoặc SELinux và làm tăng rủi ro.

### 17.11. Tình huống K — no-new-privileges không thay drop caps

Pod có `allowPrivilegeEscalation: false` nhưng vẫn giữ tập Linux capabilities mặc định. Người review cho rằng “mọi quyền đã bị loại”.

**Sai:** no_new_privs hạn chế tăng quyền khi exec; không tự thu hồi quyền đã cấp. Cần explicit `capabilities.drop: ["ALL"]` và đánh giá non-root/privileged/host namespaces.

### 17.12. Tình huống L — privileged vô hiệu nhiều giới hạn

Một container khai `privileged: true` đồng thời `allowPrivilegeEscalation: false` và `seccompProfile: RuntimeDefault`. Người viết tin hai dòng sau khiến container vẫn “gần như Restricted”.

**Không đúng:** privileged là đặc quyền rất rộng, và `allowPrivilegeEscalation` có thể không mang ý nghĩa false như người dùng mong trong cấu hình này. Namespace Restricted có thể từ chối ngay. Cần giải pháp agent đặc thù/platform exception, không cho app thông thường dùng privileged.

### 17.13. Tình huống M — Seccomp RuntimeDefault từ chối một syscall hiếm

Một CLI cũ gọi syscall không được runtime default profile cho phép. App báo EPERM, developer đề xuất `seccompProfile: Unconfined`.

**Hướng an toàn:** ghi rõ syscall, version runtime/Node, workload use case, kiểm tra image/vendor fix, thử profile Localhost hẹp nếu thật cần. Một môi trường staging có profile khác production có thể cho kết quả khác; không tắt seccomp trước khi có bằng chứng.

### 17.14. Tình huống N — Localhost profile thiếu trên Node mới

Ứng dụng chỉ chạy trên Node A vì Node A đã được cài seccomp/AppArmor Localhost profile. Khi autoscaler chuyển Pod sang Node B, Pod không khởi động.

**Bài học:** custom profile là **Node dependency**. Cần quản lý và kiểm chứng profile trên mọi eligible Node pool trước khi scale/rollout. Không sửa Pod affinity để pin mãi Node A như một giải pháp lâu dài nếu nền tảng cần autoscale.

### 17.15. Tình huống O — SELinux chặn ghi mặc dù chmod 777

Thư mục đã mode 0777 nhưng app vẫn EACCES. Audit log có SELinux AVC deny do context không đúng.

**Nguyên nhân:** MAC policy độc lập với Unix mode. Chạy `chmod 777` vừa không giải quyết đúng lớp vừa nới quyền không cần thiết. Cần đội platform/storage đánh giá SELinux labels, mount options và policy theo Node.

### 17.16. Tình huống P — PSA warn nhưng không enforce

Namespace chỉ có:

```yaml
metadata:
  labels:
    pod-security.kubernetes.io/warn: restricted
```

Người vận hành thấy warning khi apply nhưng vẫn có Pod root chạy. **Điều này phù hợp với warn mode**. Muốn chặn Pod không tuân policy cần enforce mode và audit/exception plan. Không báo cáo namespace đã được bảo vệ chỉ vì có chữ “restricted” ở warning label.

### 17.17. Tình huống Q — Restricted nhưng ServiceAccount quá mạnh

Một Pod đạt Restricted, UID 10001, drop ALL, rootfs read-only; ServiceAccount token được auto-mount với quyền sửa Deployments/Secrets toàn namespace.

**Vẫn có rủi ro lớn:** Nếu process bị xâm nhập, kẻ tấn công có thể sử dụng token theo RBAC. Cần ServiceAccount riêng với least privilege, giới hạn token exposure, audit và NetworkPolicy. SecurityContext không thay Kubernetes authorization.

### 17.18. Tình huống R — Sidecar injected khiến Deployment không tạo Pod

Helm template của app được kiểm tra Restricted và có vẻ hợp lệ. Mutating webhook inject sidecar cần `NET_ADMIN`/runAsUser 0. Pod cuối cùng bị admission từ chối.

**Hướng xử lý:** xem final PodSpec và admission ordering/events, cập nhật sidecar/mesh injection config hoặc dùng namespace policy exception đã được review. Không bỏ Restricted cho toàn bộ ứng dụng mà chưa biết nguyên nhân.

### 17.19. Tình huống S — Image digest thay nhưng quyền thư mục đổi

Image mới đổi `USER` từ 10001 sang 10002, nhưng PVC data directory chỉ cho UID 10001. Pod mới có thể chạy non-root nhưng app không đọc dữ liệu.

**Bài học:** image upgrade có thể là **identity migration**. Nếu Pod-level runAsUser vẫn 10001, app startup/config có thể khác image expectations; nếu override sang 10002, volume ownership cần xử lý an toàn. Review image + Pod securityContext + data permissions cùng một thay đổi.

### 17.20. Tình huống T — initContainer có quyền mạnh hơn app

App chính chạy UID non-root, nhưng initContainer bật privileged để chuẩn bị dữ liệu. Người review chỉ kiểm tra `containers[0]` và tuyên bố Pod an toàn.

**Sai phạm vi:** initContainer cũng có thể tiếp cận volumes/secrets trước khi app chạy và bị PSS/PSA kiểm soát. Cần review từng initContainer, app container, sidecar và Pod-level fields; không có “miễn kiểm tra” vì container chỉ chạy một lần.

### 17.21. Tình huống U — Chuyển vào namespace Restricted làm Deployment stuck

Team bật PSA enforce Restricted trên namespace production chưa inventory. Deployment mới không tạo được Pod vì image root và thiếu drop ALL. Pods cũ vẫn có thể đang chạy, nhưng rolling update bị mắc, capacity giảm.

**Đây là lỗi rollout policy**. Cần đánh giá compatibility bằng warn/audit, kiểm tra admission theo workload, sửa images/manifests rồi bật enforce theo maintenance plan. Không giả định PSA tự sửa Pod hoặc chỉ ảnh hưởng Pod root.

### 17.22. Tình huống V — Rootfs read-only nhưng app vẫn ghi được /data

Pod có `readOnlyRootFilesystem: true`; app ghi thành công vào `/data` là PVC writable. Một kỹ sư cho rằng hardening không hoạt động.

**Giải thích:** rootfs và volume mounts là các filesystem khác nhau. Ghi thành công vào **writable volume đã cho phép** là behavior chủ đích. Để chứng minh rootfs read-only cần xem mount layout và PodSpec, không thử xóa dữ liệu trên PVC thật.

### 17.23. Tình huống W — Non-root vẫn truy cập được Internet

Pod đã `runAsNonRoot: true` và drop ALL nhưng gọi external API vẫn thành công. Điều đó **không mâu thuẫn**; outbound networking thông thường không bị securityContext chặn.

Nếu kiến trúc yêu cầu deny egress, dùng NetworkPolicy với CNI enforcement và external firewall/equivalent. TLS/authn/authz vẫn cần riêng.

### 17.24. Tình huống X — Linux manifest được copy sang Windows

Team áp securityContext gồm `fsGroup`, Linux capabilities và seccomp cho một Windows Pod. API/runtime không hỗ trợ hoặc các trường không có tác dụng như dự kiến.

**Cần thiết kế theo OS**: dùng Windows securityOptions/Pod spec OS policy tương ứng, image/Node version phù hợp và test thật. Đừng coi một YAML “hardened Linux” là manifest có thể dùng nguyên cho mọi OS.

### 17.25. Tình huống Y — Phần mềm cần raw Block device

Một storage engine chuyên dụng dùng `volumeDevices.devicePath` từ PVC `Block`; app non-root nhìn thấy block device nhưng báo EACCES.

Không mặc định `fsGroup` sẽ chown device; device cgroup/runtime/CSI/Node permission có thể khác. Phối hợp platform/storage để cấp quyền tối thiểu được hỗ trợ. **Không dùng hostPath /dev hoặc privileged Pod** để lách, đặc biệt với volume có dữ liệu thật.

### 17.26. Tình huống Z — Giảm quyền làm database failover lâu hơn

StatefulSet database sau nâng cấp SecurityContext phải chown volume lớn khi Pod thay Node. Pod mất 15 phút mới Ready, PDB hết budget, autoscaler/maintenance bị chặn.

Đó là rủi ro **vận hành + bảo mật + storage**; cần benchmark trên bản sao dữ liệu, xác minh CSI fsGroup behavior, cân nhắc nhóm quyền chuẩn ngay provisioning time và kế hoạch quorum/rollback. Không xóa PDB chỉ để Node nhanh “sạch”.

## 18. Bài tập và câu hỏi tự kiểm tra

### 18.1. Bài 1 — Điền đúng cấp YAML

Bạn có các trường:

```text
runAsUser
runAsGroup
runAsNonRoot
fsGroup
supplementalGroups
supplementalGroupsPolicy
fsGroupChangePolicy
capabilities
privileged
allowPrivilegeEscalation
readOnlyRootFilesystem
seccompProfile
appArmorProfile
seLinuxOptions
sysctls
```

Hãy phân loại trường nào:

1. Chỉ đặt được ở cấp Pod.
2. Chỉ đặt được ở cấp container.
3. Có thể đặt ở cả hai cấp (nếu API version hỗ trợ).

Sau đó tự viết sơ đồ `Pod.spec.securityContext` và `containers[].securityContext`. Vì sao `capabilities.drop` không có ý nghĩa ở `spec.securityContext`?

### 18.2. Bài 2 — Tính UID/GID hiệu lực

Xét trích:

```yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 20001
  containers:
    - name: api
      securityContext:
        allowPrivilegeEscalation: false
    - name: sidecar
      securityContext:
        runAsUser: 10002
        runAsGroup: 10002
        allowPrivilegeEscalation: false
```

Hãy điền:

| Container | UID | Primary GID | runAsNonRoot | fsGroup/supplemental GID |
|---|---:|---:|---|---|
| api | ? | ? | ? | ? |
| sidecar | ? | ? | ? | ? |

Vì sao đặt `runAsUser` trong sidecar không tự loại bỏ seccomp profile nếu Pod đã khai báo?

### 18.3. Bài 3 — Non-root nhưng primary group vẫn root

Process có:

```text
uid=10001 gid=0(root) groups=0,20001
```

Chỉ có `runAsUser: 10001` và `runAsNonRoot: true`. Hãy giải thích:

- Điều gì là non-root, điều gì chưa được giới hạn?
- Có nên đặt `runAsGroup` không?
- Nếu group 0 có quyền đọc một file nhạy cảm, rủi ro là gì?
- Có thể cần xem nhóm bổ sung từ image ở bước nào?

### 18.4. Bài 4 — Image USER dạng tên

Dockerfile:

```dockerfile
FROM busybox:1.36
RUN adduser -D -u 10001 appuser
USER appuser
```

Trên một cluster, Pod với `runAsNonRoot: true` bị kubelet từ chối vì không xác định numeric UID từ image metadata.

Hãy đề xuất cách xác định UID và sửa Pod/image hợp lệ, **không tắt non-root policy**. Vì sao việc định nghĩa image USER bằng tên có thể khác với Pod `runAsUser: 10001` khi kubelet kiểm tra?

### 18.5. Bài 5 — Phát hiện field sai cấp

Manifest:

```yaml
spec:
  securityContext:
    capabilities:
      drop: ["ALL"]
    readOnlyRootFilesystem: true
    fsGroup: 20001
```

Hãy viết lại đúng cấp, đưa `capabilities` và `readOnlyRootFilesystem` vào từng container có liên quan. Giải thích vì sao `fsGroup` vẫn giữ ở Pod.

### 18.6. Bài 6 — Drop ALL và NET_BIND_SERVICE

Một Pod non-root cần phục vụ HTTP trên port 80. So sánh hai giải pháp:

1. App listen 8080, Service port 80/targetPort 8080, capabilities drop ALL.
2. App listen 80, capabilities drop ALL rồi add NET_BIND_SERVICE khi Node/runtime thực sự cần.

Giải pháp nào nên ưu tiên và vì sao? Khi nào một capability khác như SYS_ADMIN là quá rộng?

### 18.7. Bài 7 — Đọc no-new-privileges

Một container có:

```yaml
allowPrivilegeEscalation: false
capabilities:
  drop: ["ALL"]
```

Giải thích:

- `NoNewPrivs` trong `/proc/1/status` biểu diễn điều gì?
- `CapEff` có thể phản ánh gì?
- Vì sao hai trường không thay nhau?
- Vì sao không nên đồng thời bật `privileged: true`?

### 18.8. Bài 8 — Root filesystem và writable cache

App muốn ghi:

```text
/tmp/cache.tmp
/var/cache/app/index
/data/results.json
```

Root filesystem được đặt read-only. Thiết kế:

- `emptyDir` nào phục vụ cache tạm?
- PVC nào phục vụ kết quả cần giữ qua Pod replacement?
- Path nào cần mount read-write?
- Có nên mount toàn root `/` writable để app chạy không?
- Làm sao kiểm tra quyền của UID/GID app?

### 18.9. Bài 9 — Phân biệt read-only settings

So sánh:

```yaml
securityContext:
  readOnlyRootFilesystem: true
```

với:

```yaml
volumeMounts:
  - name: data
    mountPath: /data
    readOnly: true
```

Hãy giải thích phạm vi ảnh hưởng. Một Pod có thể có rootfs read-only nhưng PVC `/data` writable không? Ngược lại có thể rootfs writable nhưng một Secret volume read-only không?

### 18.10. Bài 10 — fsGroup trên CSI

Pod:

```yaml
securityContext:
  runAsUser: 10001
  runAsGroup: 10001
  fsGroup: 20001
  fsGroupChangePolicy: OnRootMismatch
```

PVC trên NFS vẫn EACCES. Hãy liệt kê các nguyên nhân liên quan server ACL, root-squash, CSI capability, read-only mount, SELinux và UID/GID. Vì sao không chạy `chmod -R 777`?

### 18.11. Bài 11 — fsGroupChangePolicy và hiệu năng

PVC có một triệu file. Sau đổi fsGroup, Pod startup chậm 20 phút.

Hãy đề xuất kế hoạch test trên **bản sao dữ liệu** và xem:

- Recursive chown có thật sự xảy ra không?
- CSI delegated ownership có khả dụng không?
- `OnRootMismatch` phù hợp không?
- Nếu root directory match nhưng file con có owner sai thì sao?
- Có thể chuẩn bị quyền từ provisioning/image/build không?

### 18.12. Bài 12 — supplementalGroupsPolicy

Image có các group memberships trong `/etc/group`. Pod khai báo `supplementalGroups: [30001]`. Khi chạy, process có thêm một group không có trong PodSpec.

Giải thích mặc định merge groups có thể xảy ra thế nào. Nếu muốn giảm nhóm ngoài ý muốn, trường Strict có thể giúp gì và cần xác minh **phiên bản/Node support** ra sao?

### 18.13. Bài 13 — Chọn seccomp profile

Hãy phân biệt:

```yaml
seccompProfile:
  type: RuntimeDefault
```

```yaml
seccompProfile:
  type: Localhost
  localhostProfile: profiles/api.json
```

```yaml
seccompProfile:
  type: Unconfined
```

Trong namespace Restricted, kiểu nào có thể bị cấm? Khi dùng Localhost cần bảo đảm gì trước khi autoscaler tạo Node mới?

### 18.14. Bài 14 — Lỗi EPERM có nhiều nguyên nhân

Sau khi bật securityContext, một app báo:

```text
Operation not permitted
```

Hãy lập cây điều tra qua:

- UID/GID/file DAC/ACL.
- Linux capabilities.
- no_new_privs.
- seccomp.
- AppArmor/SELinux.
- Device cgroup/volume type.
- Read-only mounts.

Vì sao **không** nên ngay lập tức đặt `privileged: true` hoặc `seccompProfile: Unconfined`?

### 18.15. Bài 15 — Pod Security Admission labels

Namespace:

```yaml
metadata:
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
```

Hãy giải thích sự khác biệt giữa enforce, warn và audit. Khi chỉ có warn, Pod root có thể được tạo không? Vì sao label một mình chưa chứng minh PSA đã được cấu hình/enforce đúng?

### 18.16. Bài 16 — Restricted khác hardening nâng cao

Phân loại các trường:

```text
runAsNonRoot: true
allowPrivilegeEscalation: false
capabilities.drop: ALL
seccompProfile.type: RuntimeDefault
readOnlyRootFilesystem: true
automountServiceAccountToken: false
resources.requests.cpu: 10m
```

Trường nào thường thuộc điều kiện PSS Restricted trên Linux? Trường nào là hardening/operational choice bổ sung và **không nên tuyên bố lúc nào cũng bắt buộc của Restricted**?

### 18.17. Bài 17 — Positive và negative admission tests

Trong lab §13:

1. Vì sao kiểm tra `--dry-run=server` trước khi apply?
2. Kết quả nào chứng minh positive Pod đã thực sự chạy?
3. Vì sao negative dry-run phải trả non-zero khi PSA enforce Restricted?
4. Vì sao `kubectl get pod insecure-probe` trả NotFound **không đủ** để chứng minh PSA deny?
5. Vì sao không cần thực sự chạy một Pod privileged để test Restricted?

### 18.18. Bài 18 — Readback securityContext

Viết các lệnh `kubectl` xem:

- `Pod.spec.securityContext`.
- `Pod.spec.containers[0].securityContext`.
- Namespace PSA labels.
- Events của Pod.
- Process `id` và `/proc/1/status` khi được phép exec.

Giải thích sự khác nhau giữa **desired spec** và **effective runtime state**.

### 18.19. Bài 19 — ServiceAccount/RBAC

Pod hoàn toàn non-root với no privilege escalation nhưng có ServiceAccount quyền đọc tất cả Secrets.

Điều gì vẫn có thể xảy ra nếu ứng dụng bị chiếm quyền? Bạn sẽ thay đổi:

- `serviceAccountName` và RBAC?
- `automountServiceAccountToken`?
- Secret mounts?
- NetworkPolicy egress?
- Audit/token rotation?

Vì sao securityContext không thay các biện pháp trên?

### 18.20. Bài 20 — Sidecar và initContainer

Deployment template app chính đạt Restricted. Một webhook thêm initContainer:

```yaml
initContainers:
  - name: legacy-init
    image: busybox:1.36
    securityContext:
      privileged: true
```

Pod có thể bị PSA từ chối không? Vì sao chỉ review app container là không đủ? Đề xuất quy trình review image/sidecar vendor và exemption an toàn nếu có nhu cầu platform thực sự.

### 18.21. Bài 21 — Windows workload

Bạn nhận một manifest Linux hardened với fsGroup, seccomp RuntimeDefault, capabilities drop ALL và SELinux label. Ứng dụng thật chạy trên Windows Nodes.

Hãy mô tả:

- Vì sao không copy các fields đó nguyên xi?
- `windowsOptions.runAsUserName` có vai trò gì?
- Cần xem `spec.os.name`, image OS và Node compatibility nào?
- Pod Security Standards/Admission có điều kiện theo OS ra sao?

### 18.22. Bài 22 — Đổi UID trong rollout StatefulSet

StatefulSet database hiện UID 999, PVC owner UID 999. Nhóm thay image và Pod UID thành 10001 trong rolling update.

Hãy liệt kê nguy cơ:

- Permission denied với data directory.
- Recursive ownership changes kéo dài.
- Database failover/leader/quorum.
- PDB availability bị ảnh hưởng.
- Rollback Pod image không hoàn nguyên data permissions.

Đề xuất canary/backup/runbook trước khi thay đổi.

### 18.23. Bài 23 — Dockerfile và Kubernetes phối hợp

Một image Java được build với:

```dockerfile
USER 10001:10001
```

Nhưng app ghi logs vào `/var/log/myapp` vốn root:root 0755 trong image. Bạn muốn bật rootfs read-only.

Thiết kế cách sửa:

- Chuyển logs tới stdout/stderr hoặc mount writable path nếu cần.
- Cấu hình UID/GID/mount ownership đúng.
- Không thêm NET_ADMIN/SYS_ADMIN.
- Test canary để chắc app không còn ghi vào rootfs.

### 18.24. Bài 24 — AppArmor Localhost và node autoscaling

Node A có profile AppArmor riêng; Node B mới được autoscaler tạo không có profile. Pod chuyển tới B và ContainerCreating.

Hãy giải thích vì sao đây không phải lỗi scheduler đơn thuần, cần kiểm tra Node profile distribution thế nào, và vì sao pin Pod mãi vào A không phải giải pháp tốt khi cần autoscale.

### 18.25. Bài 25 — Phân biệt SELinux với Unix permissions

Một file mode 0777 nhưng process vẫn bị `Permission denied`, audit có SELinux AVC. Giải thích:

- MAC khác DAC thế nào?
- Vì sao `chmod 777` không sửa đúng lỗi?
- Ai nên kiểm tra SELinux context/mount labeling?
- Có nên tự tắt SELinux trên Node production không?

### 18.26. Bài 26 — Quy trình thay đổi không làm gián đoạn

Một ứng dụng có 10 replicas cần chuyển từ root sang non-root và drop ALL. Thiết kế:

1. Image compatibility.
2. Volume permissions.
3. Dry-run admission.
4. Canary 1 replica.
5. Positive/negative tests.
6. Gradual rollout theo maxUnavailable/PDB.
7. Monitoring và rollback.
8. Audit desired state.

Chỉ rõ tiêu chí dừng nếu error rate tăng hoặc PVC mount lỗi.

### 18.27. Bài 27 — Phân biệt PSA và NetworkPolicy

Một Pod đạt Restricted nhưng truy cập database ở namespace khác được. Có phải PSA không hiệu lực? Giải thích lớp kiểm soát của PSS/PSA, CNI NetworkPolicy, database credentials và application authorization. Vì sao cả ba đều cần trong một hệ thống nhiều tenant?

### 18.28. Bài 28 — Mô hình đặc quyền tối thiểu cho Job

Một Job tạo báo cáo CSV và ghi ra PVC, không cần Kubernetes API. Viết trích Pod template có:

- Non-root UID/GID.
- `runAsNonRoot: true`.
- fsGroup nếu filesystem/driver hỗ trợ.
- Drop ALL và `allowPrivilegeEscalation: false`.
- `seccompProfile: RuntimeDefault`.
- `automountServiceAccountToken: false`.
- Writable mount cho output, rootfs read-only nếu app tương thích.

Giải thích vì sao output PVC và retry/idempotency cũng cần review, dù chủ đề đang là securityContext.

### 18.29. Bài 29 — SecurityContext trên nhiều containers

Một Pod có:

```text
app:      UID 10001, drop ALL
sidecar:  UID 0, NET_ADMIN
init:     privileged=true
```

Hãy đánh giá tổng thể Pod có nên được gọi là hardened không; những trường nào Pod-level có thể chia sẻ, những trường nào phải sửa riêng mỗi container; Restricted PSA có thể chặn những gì?

### 18.30. Bài 30 — Điều tra outage sau bật Restricted

Namespace production bắt đầu enforce Restricted khi các Pods cũ còn chạy. Sau rollout image mới, nhiều Pods không tạo được vì thiếu seccomp/drop ALL, một số Pods tạo được nhưng CrashLoop vì read-only rootfs.

Hãy viết kế hoạch incident:

- Dừng rollout/gia tăng disruption.
- Xem admission denied vs runtime CrashLoop là hai loại lỗi khác nhau.
- Giữ bằng chứng Events/PSA warnings.
- Sửa Pod templates và image/volumes theo từng lỗi.
- Khôi phục availability qua revision đã được duyệt, không xóa policy bảo mật tùy tiện.
- Xem PDB, HPA và Service endpoints.
- Thực hiện canary lại trước khi mở rộng.

## 19. Những nhầm lẫn phổ biến

**Sai:** “Chỉ cần đặt securityContext ở Pod là mọi trường bảo mật được áp cho mọi containers.”  
**Đúng:** Một số trường chỉ hợp lệ ở cấp container; container có thể override trường trùng tên. Review app, init và sidecars.

**Sai:** “`runAsNonRoot: true` tự chọn một user non-root cho image.”  
**Đúng:** Nó là yêu cầu không chạy root; image/runAsUser phải cung cấp UID hợp lệ và app phải tương thích.

**Sai:** “UID khác 0 đồng nghĩa GID không phải 0.”  
**Đúng:** Cần kiểm tra `runAsGroup` và các supplemental groups.

**Sai:** “`fsGroup: 20001` làm mọi PVC chown được.”  
**Đúng:** Volume/CSI ownership semantics và server ACL quyết định behavior.

**Sai:** “`capabilities.drop ALL` làm RBAC/token không còn tác dụng.”  
**Đúng:** Linux capabilities và Kubernetes API authorization là hai lớp khác nhau.

**Sai:** “`allowPrivilegeEscalation: false` thu hồi mọi quyền đã cấp.”  
**Đúng:** Nó liên quan no_new_privs, không thay non-root/drop capabilities.

**Sai:** “`privileged: true` vẫn an toàn nếu `allowPrivilegeEscalation: false`.”  
**Đúng:** Privileged có đặc quyền rộng và ảnh hưởng semantics của những giới hạn khác.

**Sai:** “Rootfs read-only nghĩa container không được ghi vào PVC/emptyDir.”  
**Đúng:** Writable mounted volumes được quản lý riêng.

**Sai:** “Namespace Restricted tự tạo securityContext cho mọi Pod.”  
**Đúng:** PSA kiểm tra admission; nó không sửa manifest cho app.

**Sai:** “PSA warn=restricted tức là Pod sẽ bị chặn.”  
**Đúng:** Chỉ enforce mode mới từ chối theo policy; audit/warn có nhiệm vụ khác.

**Sai:** “AppArmor/SELinux/seccomp đều là một loại quyền file.”  
**Đúng:** Chúng hoạt động ở các tầng khác nhau và có runtime/Node dependencies.

**Sai:** “Một Pod Rootless/non-root là đủ để bảo mật cluster.”  
**Đúng:** Vẫn cần image trust, RBAC, Secret lifecycle, NetworkPolicy, admission, Node security và logging.

**Sai:** “Server-side dry-run thành công nghĩa app sẽ không gặp permission errors.”  
**Đúng:** Nó kiểm tra API/admission; runtime filesystem/CSI/process behavior cần thử thật trên lab/staging.

**Sai:** “Rollback Deployment tự trả quyền sở hữu dữ liệu PVC về như cũ.”  
**Đúng:** Thay đổi trên volume có thể tồn tại sau rollback image/template, cần data migration/ownership plan.

## 20. Checklist review securityContext trước khi đưa vào production

Một securityContext được xem là phù hợp khi **ý định bảo mật rõ, Pod được admission chấp nhận, runtime áp được chính sách, ứng dụng hoạt động đúng và không phát sinh quyền vượt mức**.

### 20.1. Checklist theo trường

| Hạng mục | Cần xác nhận | Bằng chứng |
|---|---|---|
| Cấp đặt field | Pod vs container đúng schema? | Server dry-run, PodSpec |
| Non-root | Không chạy UID 0 | runAsNonRoot, runAsUser, `id -u` |
| Primary GID | Không vô tình dùng GID 0 | runAsGroup, `id -g` |
| Supplemental groups | Chỉ các nhóm cần thiết | `id -G`, image memberships, policy |
| fsGroup | Volume/CSI hỗ trợ, UID truy cập dữ liệu hợp lệ | Mount/permission test trên staging |
| fsGroupChangePolicy | Không gây startup chown quá lâu | Driver docs, mount timing |
| Privileged | Không privileged với app thường | Container securityContext |
| Capability | Drop ALL, chỉ add quyền cần thiết | Container spec, CapEff, test tính năng |
| Privilege escalation | NoNewPrivs được áp | allowPrivilegeEscalation=false, proc status |
| Root filesystem | Read-only khi app tương thích | readOnlyRootFilesystem, mount/test |
| Writable paths | Chỉ mount volume tạm/bền vững cần thiết | App write inventory, volumeMounts |
| Seccomp | RuntimeDefault/approved Localhost | Spec, runtime evidence |
| AppArmor | Profile được hỗ trợ/nạp trên Node | Node/image policy, runtime Events |
| SELinux | Labels/contexts hợp lệ | Platform audit/logs, mount verification |
| Sysctls | Chỉ values an toàn/được cho phép | Admission, Node/kernel review |
| ServiceAccount | Token chỉ khi cần, RBAC tối thiểu | PodSpec, ServiceAccount, RBAC review |
| Secret mounts | Đúng container/path, không lộ | Volumes/mounts/rotation policy |
| PSA | Namespace enforce/warn/audit/version đúng | Namespace labels, negative dry-run |
| Sidecars/init | Tất cả container scopes đã được review | Final PodSpec |
| Windows/Linux | Trường phù hợp với OS/node version | `spec.os.name`, support matrix |
| Rollout | Có canary, readiness/SLO và rollback | Change plan, metrics |
| Data integrity | PVC ownership/migration đã kiểm | Backup/restore/checksum, storage owner |

### 20.2. Checklist Go/No-go dành cho release reviewer

**Go** khi:

1. App/image hỗ trợ numeric non-root UID/GID, không cần quyền root toàn phần.
2. Capabilities được drop/giảm, exception có nguyên nhân và owner.
3. Seccomp/LSM profile có thật trên Nodes có thể chạy workload.
4. App ghi đúng writable paths, không ghi bừa vào rootfs image.
5. PVC/CSI permissions và fsGroup behavior đã kiểm chứng theo backend thực.
6. PSA admission và Pod runtime đều đạt canary.
7. Sidecars/initContainers không mở rộng đặc quyền ngoài ý định.
8. ServiceAccount/RBAC/Secret access/NetworkPolicy được review độc lập.
9. Deployment/StatefulSet/Job rollout có health checks, logs và phương án rollback.
10. Dữ liệu/backup/ownership có thể được khôi phục nếu thay user/group gây lỗi.

**No-go** khi:

- Không rõ image startup identity hoặc ứng dụng chưa chạy được non-root.
- Team định bật `privileged: true` hoặc `SYS_ADMIN` chỉ để sửa một lỗi file quyền chưa điều tra.
- Localhost seccomp/AppArmor profile chỉ có ở một Node nhưng workload được autoscale qua nhiều Node.
- PSA Restricted vừa mới enforce toàn production mà chưa inventory sidecar/legacy Pods.
- StatefulSet volume chứa dữ liệu thật cần đổi ownership đệ quy mà chưa có backup và maintenance plan.
- Không có cách quan sát/khôi phục khi app CrashLoop sau hardening.

Một điều kiện No-go không có nghĩa bỏ mục tiêu bảo mật; nó có nghĩa phải giải quyết **khả năng tương thích hoặc bảo vệ dữ liệu** trước khi triển khai.

### 20.3. Bốn câu hỏi chốt trước khi merge

1. **Ai đang chạy?** UID/GID/groups có được xác định và chứng minh non-root không?
2. **Được phép làm gì?** Capabilities, no_new_privs, rootfs/volumes, seccomp, AppArmor, SELinux có được giới hạn đúng mục tiêu không?
3. **Ai kiểm soát?** PSA/admission, ServiceAccount/RBAC, namespace ownership, Node runtime policy có hoạt động thật không?
4. **Có còn phục vụ được không?** App Ready/SLO, PVC dữ liệu, rollout/rollback có thể kiểm chứng trong môi trường giống production không?

Nếu không trả lời được một trong bốn câu, chưa nên khẳng định Pod đã “hardened hoàn chỉnh”.

## 21. Bảng nhớ nhanh khi viết manifest

| Muốn làm gì? | Trường nên bắt đầu | Đặt ở cấp |
|---|---|---|
| Chạy UID 10001 | `runAsUser: 10001` | Pod hoặc container |
| Chạy primary GID 10001 | `runAsGroup: 10001` | Pod hoặc container |
| Cấm process root | `runAsNonRoot: true` | Pod hoặc container |
| Thêm group cho filesystem volume | `fsGroup: 20001` | Pod |
| Thêm các groups cụ thể | `supplementalGroups` | Pod |
| Hạn chế merge groups image | `supplementalGroupsPolicy: Strict` nếu hỗ trợ | Pod |
| Giảm chown khi mount volume | `fsGroupChangePolicy: OnRootMismatch` nếu hỗ trợ | Pod |
| Không chạy privileged | `privileged: false` | Container |
| Cấm tăng đặc quyền qua exec | `allowPrivilegeEscalation: false` | Container |
| Bỏ Linux capabilities | `capabilities.drop: ["ALL"]` | Container |
| Add capability rất cụ thể | `capabilities.add`, ví dụ NET_BIND_SERVICE | Container |
| Rootfs image chỉ đọc | `readOnlyRootFilesystem: true` | Container |
| Chỉ /tmp được ghi | `emptyDir` + `volumeMounts.mountPath: /tmp` | Pod volumes + container mounts |
| Filter syscalls | `seccompProfile.type: RuntimeDefault` | Pod hoặc container |
| AppArmor mặc định | `appArmorProfile.type: RuntimeDefault` nếu hỗ trợ | Pod hoặc container |
| SELinux labels | `seLinuxOptions` khi policy yêu cầu | Pod hoặc container |
| Namespace-scoped kernel tuning | `sysctls` có điều kiện | Pod |
| Ngăn auto-mount token | `automountServiceAccountToken: false` | Pod (không phải securityContext) |
| Enforce PSS Restricted | Namespace PSA labels | Namespace (không phải securityContext) |
| Chặn Pod egress | NetworkPolicy và CNI hỗ trợ | NetworkPolicy (không phải securityContext) |
| Giảm quyền Kubernetes API | ServiceAccount + RBAC | API objects khác |

### 21.1. Mẫu YAML đối chiếu ngắn

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: quick-reference
  namespace: workload-security-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    fsGroup: 20001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "exec sleep 3600"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: tmp
          mountPath: /tmp
  volumes:
    - name: tmp
      emptyDir: {}
```

**Đọc bằng hai lớp:** Các trường `spec.securityContext` quy định baseline tiến trình/Pod volumes, còn `spec.containers[].securityContext` giới hạn đặc quyền/rootfs của **container cụ thể**. Mẫu này không có service để dùng mạng và không chứa dữ liệu thật. Không suy rằng mọi image sẽ chạy được với UID này nếu chưa test.

## 22. Tổng kết

**`securityContext` ở cấp Pod và cấp container bổ sung cho nhau nhưng không thay thế nhau.** Pod-level giúp định nghĩa baseline như `runAsUser`, `runAsGroup`, `runAsNonRoot`, `fsGroup`, supplemental groups và seccomp; container-level cho phép ghi đè các trường trùng tên, đồng thời quản lý những quyền riêng như `privileged`, `allowPrivilegeEscalation`, `capabilities` và `readOnlyRootFilesystem`. Vì vậy review phải đọc **cả Pod và từng container**, kể cả init/sidecar.

**Chạy non-root không có nghĩa tự động an toàn hoặc tự động ghi được dữ liệu**. UID/GID/groups cần phù hợp image và filesystem; fsGroup phụ thuộc loại volume/CSI; raw block có permissions khác; rootfs read-only cần mount writable volumes ở đúng path. Seccomp, AppArmor và SELinux bổ sung kiểm soát kernel nhưng phụ thuộc profile/runtime/Node. Khi một app lỗi EPERM/EACCES, cần điều tra đúng lớp chứ không nới toàn bộ securityContext.

**Pod Security Admission Restricted** giúp từ chối Pod không tuân chuẩn khi được bật enforce, nhưng không tự thêm UID, profile hoặc mounts để sửa app. Nó cũng không thay ServiceAccount RBAC, Secret lifecycle, NetworkPolicy hay image supply-chain security. Các bản Kubernetes/CRI/OS khác nhau có hỗ trợ và policy details khác nhau; dùng dry-run, canary và runtime verification trước production.

Thực hành an toàn gồm **kiểm tra PodSpec → kiểm chứng UID/GID/CapEff/NoNewPrivs/seccomp → thử writable volume hợp lệ → negative server-side dry-run của PSA → theo dõi readiness/Events → cleanup đúng tài nguyên lab**. Trong production, triển khai theo GitOps/change review, có backup khi đụng PVC, canary và rollback phù hợp.

**Kết luận:** Thiết lập securityContext đúng là biến nguyên tắc **đặc quyền tối thiểu** thành các thuộc tính runtime có thể xác minh, đồng thời giữ ứng dụng đáp ứng trạng thái mong muốn, quyền dữ liệu, tính sẵn sàng và khả năng vận hành an toàn trên Kubernetes.
