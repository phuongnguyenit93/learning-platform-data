# Chạy bằng người dùng không đặc quyền và quản lý UID, GID

## 1. Bài toán: một container chạy được nhưng không nên chạy bằng root

Một Deployment có container HTTP ghi cache vào thư mục `/work`. Image được đóng gói vội, tiến trình khởi động mặc định với UID 0 (`root`). Nhóm vận hành muốn giảm tác động nếu ứng dụng bị khai thác bằng cách chuyển sang UID không đặc quyền, chỉ cho ghi vào volume riêng và không cấp thêm Linux capabilities. Sau khi bật `runAsNonRoot: true`, Pod lại báo lỗi; ở tình huống khác Pod chạy được nhưng ứng dụng trả `Permission denied` khi ghi file.

Đây không phải một lỗi duy nhất. Ba câu hỏi cần tách ra:

1. **Tiến trình chạy dưới danh tính nào?** UID, primary GID và supplemental groups thực sự được container runtime sử dụng.
2. **Danh tính đó có quyền truy cập file/volume không?** Kernel kiểm tra owner, group, mode bits, ACL, mount read-only và chính sách của storage driver.
3. **Ứng dụng còn có quyền vượt mức cần thiết không?** Linux capabilities, privilege escalation, filesystem root có thể ghi, host mounts, Pod Security Admission và quyền truy cập Kubernetes API vẫn phải được quản lý riêng.

Ví dụ, `runAsUser: 10001` khiến tiến trình chạy với UID 10001 nhưng **không tự `chown` toàn bộ image**, không biến một thư mục `root:root 0755` thành nơi ghi được và không mặc nhiên thay đổi GID. Ngược lại, `fsGroup: 2000` giúp tiếp cận một số **volume hỗ trợ quản lý group**, nhưng **không đổi UID** của tiến trình và không phải quyền ghi tuyệt đối đối với mọi loại filesystem.

Bài học thuộc chương **Bảo mật workload** của mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Phạm vi học tập tổng thể là nắm cơ chế điều phối Kubernetes từ Pod, Deployment, Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload theo **trạng thái mong muốn** và nguyên tắc **vận hành an toàn**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt UID, primary GID, supplemental groups, quyền owner/group/other và Linux capabilities.
- Dùng `runAsNonRoot`, `runAsUser` và `runAsGroup` chính xác ở Pod/container `securityContext`.
- Giải thích tương tác với lệnh `USER` trong Dockerfile/image, đặc biệt image khai báo **username dạng chuỗi** hoặc UID 0.
- Biết khi nào cần `fsGroup`, `supplementalGroups`, `fsGroupChangePolicy` và cách kiểm tra driver có áp dụng quyền group cho volume hay không.
- Phân biệt quyền ghi vào root filesystem, `emptyDir`, PVC, Secret/ConfigMap/projected volume và mount `readOnly`.
- Phối hợp non-root với `allowPrivilegeEscalation: false`, `capabilities.drop: ["ALL"]`, `seccompProfile` và Pod Security Admission.
- Thực hành hai container UID/GID khác nhau chia sẻ một volume trong namespace lab **Restricted**, kiểm chứng bằng `id`, `ls`, đọc/ghi file và dọn dẹp an toàn.
- Khoanh vùng `CreateContainerConfigError`, `Permission denied`, `Read-only file system` và lỗi volume mount mà không “sửa” bằng `privileged` hoặc `chmod 777` trên production.

## 2. Hiểu mô hình Linux: UID, GID và quyền filesystem

### 2.1. UID không phải username

Linux dùng **số UID** để nhận diện user khi kiểm tra quyền tài nguyên. Tên hiển thị như `appuser`, `nobody`, `www-data` chỉ là ánh xạ từ các tệp hoặc dịch vụ quản lý danh tính như `/etc/passwd`, không phải nguồn duy nhất quyết định quyền của kernel.

Ví dụ:

```text
/etc/passwd (minh họa):
appuser:x:10001:10001:Application:/app:/sbin/nologin
          │     │
          UID   primary GID mặc định
```

Một container có thể chạy dưới UID 10001 **dù không có dòng appuser trong `/etc/passwd`**. Khi đó lệnh `id -u` vẫn cho biết UID; một số công cụ cần tra tên user (`whoami`, thư viện lookup tên) có thể báo lỗi. Điều này **không có nghĩa container đang chạy bằng root**.

Tương tự, hai image khác nhau có thể gọi UID 10001 bằng hai tên khác nhau. Trên filesystem, quyền truyền thống thường dựa trên **UID/GID số**; vì thế nên thống nhất những số danh tính có ý nghĩa khi dùng chung volume.

### 2.2. Primary GID và supplemental groups

Mỗi process thường có:

- **UID:** danh tính user, ví dụ 10001.
- **Primary GID:** nhóm chính của process, ví dụ 10001.
- **Supplemental groups:** những nhóm bổ sung, ví dụ 2000 cho volume chia sẻ và 3000 cho một nhu cầu hợp lệ khác.

Ví dụ trong container:

```text
$ id
uid=10001 gid=10001 groups=10001,2000
```

Ở đây `2000` là **supplemental group**, không phải UID hoặc primary GID. Khi một file có group owner 2000 và group-write permission, tiến trình thường có thể ghi file nếu không bị các hạn chế khác chặn.

### 2.3. Đọc owner, group và mode của file

Ví dụ output `ls -l`:

```text
-rw-rw-r-- 1 10001 2000 28 Nov 29 10:00 /shared/message.txt
│││││││││  │  │
│││││││││  │  └─ Group owner GID 2000
│││││││││  └──── Owner UID 10001
└───────── Permission bits
```

Quyền thường được chia thành ba bộ ba bit:

| Nhóm được kiểm tra | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Owner** | `rw-` | UID sở hữu có quyền đọc/ghi |
| **Group** | `rw-` | Process thuộc GID sở hữu có quyền đọc/ghi |
| **Other** | `r--` | Process không khớp owner/group có quyền đọc |

Ví dụ `0664` là owner `rw-`, group `rw-`, other `r--`; `0755` là owner `rwx`, group/other `r-x`. Để tạo file trong thư mục, process cần quyền phù hợp trên **thư mục cha**, thường là **write + execute**; chỉ có quyền ghi trên file không đủ để tạo/xóa tên file trong một thư mục không cho phép.

Kernel còn xét ACL, mount options, SELinux/AppArmor và các cơ chế bảo mật khác khi được cấu hình. **Có UID/GID đúng chưa chắc thao tác sẽ thành công**, và file mode bits không phải toàn bộ cơ chế bảo vệ.

### 2.4. Root có gì khác?

UID 0 là `root` trong không gian danh tính Linux truyền thống. Root thường có đặc quyền vượt những kiểm tra thông thường trong container tùy capabilities và user namespace mapping. Điều đó **không đồng nghĩa container root tự trở thành Kubernetes `cluster-admin`**, nhưng làm tăng rủi ro khi:

- Container có mount hostPath hoặc thiết bị nhạy cảm.
- Process có các Linux capabilities mạnh.
- Container bị cấu hình `privileged` hoặc cho phép privilege escalation.
- Một lỗ hổng container runtime/kernel tạo đường thoát khỏi cô lập container.

Chạy với non-root UID **giảm bề mặt đặc quyền**, không làm mất tất cả rủi ro hoặc thay thế vá lỗi hệ điều hành, bảo vệ API token và RBAC.

## 3. `securityContext` của Pod và container: dùng đúng cấp

### 3.1. Hai cấp có thể cấu hình

Kubernetes cho phép khai báo một số thuộc tính bảo mật ở **Pod-level** và một số thuộc tính ở **container-level**:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: identity-example
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 2000
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "id && sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Đây là **ví dụ cấu trúc**, không phải mẫu production hoàn chỉnh: cần requests/limits, namespace, probe và kiểm tra filesystem theo ứng dụng. Những trường identity ở Pod-level là mặc định cho các container khi không bị override bằng cấu hình container tương ứng.

### 3.2. Quy tắc ưu tiên

Khi một trường tồn tại cả ở Pod và container:

```yaml
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
  containers:
    - name: migration
      image: busybox:1.36
      securityContext:
        runAsUser: 10002
        runAsGroup: 10002
```

Container `migration` dùng UID 10002/GID 10002; giá trị tương ứng **ở container-level ghi đè Pod-level**. Điều này áp dụng cho các trường có mặt ở cả hai cấp như `runAsUser`, `runAsGroup` và `runAsNonRoot`.

Tuy nhiên, **không phải mọi field đều xuất hiện ở cả hai cấp**. `fsGroup`, `supplementalGroups` và các chính sách nhóm bổ sung thuộc `Pod.spec.securityContext`; `allowPrivilegeEscalation`, `readOnlyRootFilesystem` và `capabilities` thường cấu hình ở **container securityContext**. Không đặt `fsGroup` trong `containers[].securityContext` rồi mong API nhận nó.

### 3.3. Bảng các trường cần nắm

| Trường | Vị trí thường dùng | Công dụng |
| --- | --- | --- |
| `runAsNonRoot` | Pod hoặc container | Yêu cầu container chạy bằng UID không phải 0 |
| `runAsUser` | Pod hoặc container | Gán numeric UID cho tiến trình |
| `runAsGroup` | Pod hoặc container | Gán numeric primary GID |
| `fsGroup` | Pod | Thêm supplemental group và hỗ trợ xử lý group ownership/permission cho volume phù hợp |
| `supplementalGroups` | Pod | Bổ sung group IDs cho process của các container |
| `supplementalGroupsPolicy` | Pod, **nếu phiên bản/node hỗ trợ** | Kiểm soát có hợp nhất nhóm từ `/etc/group` của image hay không |
| `fsGroupChangePolicy` | Pod | Chọn cách kubelet thay group ownership/permissions cho volume phù hợp |
| `allowPrivilegeEscalation` | Container | Hạn chế khả năng process tăng đặc quyền qua các cơ chế như setuid/setgid |
| `readOnlyRootFilesystem` | Container | Mount root filesystem của container ở chế độ chỉ đọc |
| `capabilities` | Container | Giảm/bổ sung Linux capabilities, ưu tiên drop tất cả không cần thiết |
| `seccompProfile` | Pod hoặc container | Kiểm soát system calls theo profile |

Các trường là những **lớp khác nhau**. `runAsNonRoot: true` không tự bật `readOnlyRootFilesystem` hoặc drop Linux capabilities. `fsGroup` cũng không thay `runAsUser`.

## 4. `runAsNonRoot`, `runAsUser` và Dockerfile `USER`

### 4.1. `runAsNonRoot: true` là một yêu cầu kiểm tra, không phải chọn UID

Ví dụ:

```yaml
securityContext:
  runAsNonRoot: true
```

Nó yêu cầu runtime/kubelet **không khởi động container nếu UID hiệu dụng được xác định là root**. Nhưng nó **không chỉ rõ UID nào sẽ chạy**. UID có thể đến từ `runAsUser` hoặc từ metadata `USER` trong image.

Nếu image có:

```dockerfile
FROM alpine:3.20
USER 10001:10001
```

thì Pod dùng `runAsNonRoot: true` thường có thể xác minh UID non-root. Tuy nhiên, image real-world có entrypoint, file ownership, user/group database và yêu cầu quyền riêng; cấu hình UID tốt là **điều kiện cần, không phải bảo đảm app chạy thành công**.

### 4.2. Image có `USER root` hoặc mặc định UID 0

Nếu Pod bật `runAsNonRoot: true` trong khi image dự kiến chạy UID 0 và Pod/container không override bằng UID non-zero, kubelet có thể không tạo container và Pod hiển thị:

```text
CreateContainerConfigError
container has runAsNonRoot and image will run as root
```

Lỗi này không giải quyết bằng cách **tắt `runAsNonRoot`** nếu mục tiêu là tuân thủ baseline bảo mật. Hãy kiểm tra image và sửa Dockerfile hoặc định nghĩa UID non-zero phù hợp, đồng thời đảm bảo app có quyền đọc/chạy binary và ghi vào các đường dẫn cần thiết.

### 4.3. Image dùng tên `USER appuser` dạng chuỗi

Ví dụ:

```dockerfile
FROM alpine:3.20
RUN addgroup -g 10001 -S app && adduser -u 10001 -S -G app appuser
USER appuser
```

Một số cấu hình kubelet/runtime **không xác minh được UID số chỉ từ image username dạng chuỗi** khi Pod chỉ đặt `runAsNonRoot: true`; có thể gặp thông báo tương tự:

```text
container has runAsNonRoot and image has non-numeric user
cannot verify user is non-root
```

Hướng sửa bền vững là dùng **numeric USER** trong image hoặc chỉ định `runAsUser` numeric không phải 0 cùng `runAsNonRoot: true` ở Pod/container, rồi kiểm tra ứng dụng vẫn hoạt động. **Không giả định image USER dạng chữ luôn được kubelet suy ra thành non-root** trên mọi phiên bản/CRI.

### 4.4. `runAsUser` và `runAsGroup` nên nhất quán

Ví dụ khuyến nghị:

```yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 10001
```

`runAsUser` đảm bảo UID numeric; `runAsGroup` gán primary GID. Nếu không khai báo `runAsGroup`, primary GID có thể đến từ image/runtime và trong một số tình huống vẫn là **GID 0**, ngay cả khi UID không phải 0. Vì thế chỉ kiểm tra `id -u` chưa đủ; nên kiểm tra **`id -u`, `id -g` và `id -G`**.

**GID 0 không tự tương đương root UID 0.** Tuy vậy, các file/thư mục có group owner 0 và group-write permission có thể trở nên ghi được, nên cũng cần kiểm soát GID.

### 4.5. Image phải được xây dựng cho non-root

Một image tốt không đòi quyền root để phục vụ request:

```dockerfile
FROM alpine:3.20
RUN addgroup -g 10001 -S app \
 && adduser -u 10001 -S -G app -h /home/app app \
 && mkdir -p /app \
 && chown -R 10001:10001 /app
WORKDIR /app
USER 10001:10001
CMD ["/bin/sh", "-c", "id && sleep 3600"]
```

Đây là **Dockerfile học thuật** minh họa cách chuẩn bị user và quyền thư mục trong quá trình build; nó chưa phải ứng dụng HTTP hoặc image đã được scan/pin digest. Build image dưới quyền thích hợp rồi chuyển sang USER non-root ở runtime. Những đường dẫn cần ghi như cache/tmp/log cần được xử lý riêng bằng writable volume hoặc quyền filesystem đúng.

**Đừng chạy `chown -R /` ở runtime hoặc cấp privileged để sửa image.** Việc thay ownership của app files nên được thực hiện khi build image; còn dữ liệu trên volume thuộc một vòng đời khác và cần cơ chế volume permission phù hợp.

## 5. Group cho volume: `fsGroup` và quyền ghi giữa các container

### 5.1. `fsGroup` giải quyết vấn đề gì?

Giả sử hai container trong cùng Pod chạy UID khác nhau:

```text
Container writer:
  UID=10001, primary GID=10001

Container reader:
  UID=10002, primary GID=10002

Pod:
  fsGroup=2000
```

Kubernetes có thể bổ sung group 2000 vào tập group của các process và, đối với loại volume hỗ trợ, điều chỉnh group ownership/permissions của volume. Khi thư mục có group 2000 và group-write/execute, hai container đều có thể tương tác với dữ liệu theo quyền group.

```mermaid
flowchart LR
    subgraph Pod["Pod: fsGroup=2000"]
      A["writer UID 10001
      GID 10001 + group 2000"]
      B["reader UID 10002
      GID 10002 + group 2000"]
      V["Volume /shared
      group owner 2000
      group rwx"]
    end
    A -->|"write"| V
    B -->|"read/write nếu file mode cho phép"| V
```

Lưu ý:

- `fsGroup: 2000` **không đổi UID của process**.
- `fsGroup` **không có nghĩa mọi file trên image rootfs tự đổi sang group 2000**.
- Những thao tác đổi group/permissions trên volume phụ thuộc **volume type, driver, filesystem và policy**.
- File mới tạo có group nào còn liên quan tới **setgid bit trên thư mục, primary group, umask, ACL** và cách triển khai filesystem.
- `fsGroup` không biến mount `readOnly: true` thành writable.

### 5.2. `fsGroup` khác `runAsGroup`

Ví dụ:

```yaml
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 2000
```

Giá trị `runAsGroup: 10001` gán **primary GID**. Giá trị `fsGroup: 2000` thường giúp process có **supplemental group** 2000 và điều phối quyền group trên volume được hỗ trợ.

Nếu chỉ đặt `runAsGroup: 2000`, ứng dụng có primary GID 2000 nhưng **không yêu cầu kubelet xử lý ownership của volume theo `fsGroup`**. Nếu chỉ đặt `fsGroup: 2000` mà bỏ `runAsGroup`, primary GID của process vẫn có thể không như mong đợi.

### 5.3. `supplementalGroups` và các nhóm từ image

Ví dụ:

```yaml
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 2000
    supplementalGroups:
      - 3000
```

Process có thể xuất hiện với groups `10001,2000,3000`. Trong cấu hình mặc định **Merge** ở những môi trường hỗ trợ mô hình này, runtime cũng có thể bổ sung các group membership liên quan tới user từ `/etc/group` trong image. Điều này có thể tạo **quyền nhóm ngoài dự kiến** mà manifest Pod không nêu rõ.

Ví dụ image:

```text
/etc/group (minh họa)
shared:x:50000:appuser
```

Nếu user trong image được tính là thành viên nhóm `50000`, group này có thể xuất hiện trong tiến trình dù Pod chỉ cấu hình `fsGroup: 2000`. Đây là rủi ro đặc biệt trong môi trường nhiều tenant hoặc nơi volume/filesystems dùng group ID để phân tách dữ liệu.

Một số phiên bản Kubernetes cung cấp `supplementalGroupsPolicy`:

```yaml
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 2000
    supplementalGroups:
      - 3000
    supplementalGroupsPolicy: Strict
```

Ý nghĩa `Strict` là giới hạn những group được gắn theo các trường khai báo tường minh thay vì tự hợp nhất nhóm từ `/etc/group` theo kiểu Merge. **Không áp dụng đoạn này nguyên trạng trên cluster chưa xác minh hỗ trợ field, feature gate và node runtime.** Khi node không hỗ trợ policy tương ứng, Pod có thể bị từ chối scheduling/kubelet hoặc hoạt động theo semantics của phiên bản; phải kiểm tra tài liệu phiên bản thực tế và feature support của node.

### 5.4. Quyền trên volume và `umask`

Khi hai container dùng chung volume, đảm bảo file mà container A tạo ra có group permission phù hợp cho B. Ví dụ trong shell:

```bash
umask 0002
printf 'hello\n' > /shared/message.txt
```

Với file được tạo theo mode thông thường, `umask 0002` giúp file có group-write (`0664`); nếu thư mục shared có setgid và group owner đúng, file mới thường kế thừa group của thư mục. Ngược lại, `umask 0077` có thể tạo file `0600` và làm container B không đọc/ghi được **dù cùng supplemental group**.

Điều này giải thích lỗi “đã có `fsGroup` nhưng reader vẫn Permission denied”: cần kiểm tra quyền của **file/thư mục cụ thể** sau khi chúng được tạo, không chỉ giá trị fsGroup ở Pod spec.

## 6. `fsGroupChangePolicy` và điểm khác biệt của CSI/PVC

### 6.1. Tại sao kubelet có thể khởi động Pod chậm khi có volume lớn?

Với một volume filesystem có rất nhiều file, việc đổi group ownership/permissions đệ quy khi mount có thể tốn thời gian đáng kể. Kubernetes có trường Pod-level:

```yaml
spec:
  securityContext:
    fsGroup: 2000
    fsGroupChangePolicy: OnRootMismatch
```

Hai giá trị phổ biến:

| Giá trị | Cách hiểu |
| --- | --- |
| `Always` | Kubelet thực hiện xử lý ownership/permission theo cơ chế áp dụng cho volume mỗi khi cần mount, nếu được hỗ trợ |
| `OnRootMismatch` | Chỉ thực hiện xử lý đệ quy khi kiểm tra thư mục gốc volume cho thấy group/permissions không khớp kỳ vọng |

**`OnRootMismatch` là tối ưu hóa, không bảo đảm tất cả file con có permission đúng.** Nếu thư mục gốc nhìn đúng nhưng một số file bên trong mang group/mode sai, có thể không xảy ra chown/chmod đệ quy cần thiết và ứng dụng vẫn gặp `Permission denied`.

### 6.2. Không phải volume nào cũng bị ảnh hưởng

`fsGroupChangePolicy` **không có tác dụng với một số loại volume ephemeral** như `secret`, `configMap` và `emptyDir` theo cơ chế kubelet được tài liệu hóa. Các loại volume khác và CSI driver có thể có hành vi riêng.

Đặc biệt khi CSI driver hỗ trợ ủy quyền `fsGroup` qua CSI volume mount group capability, kubelet có thể **giao việc xử lý filesystem group cho CSI driver**. Khi đó `fsGroupChangePolicy` của kubelet không quyết định việc driver thay permission theo cách tương tự.

Không coi `fsGroupChangePolicy: OnRootMismatch` là giải pháp chung cho NFS, object-backed filesystem hoặc một storage backend không hỗ trợ chown.

### 6.3. `CSIDriver.spec.fsGroupPolicy`

CSI driver có thể công bố chính sách xử lý fsGroup trên đối tượng `CSIDriver`:

```yaml
spec:
  fsGroupPolicy: ReadWriteOnceWithFSType
```

Những giá trị được Kubernetes CSI integration dùng gồm:

- **`ReadWriteOnceWithFSType`:** điều kiện áp dụng theo access mode/filesystem và cách mount mà Kubernetes hỗ trợ cho driver.
- **`File`:** yêu cầu xử lý ownership/permissions của file volume phù hợp mà không ràng buộc theo cùng điều kiện mặc định.
- **`None`:** Kubernetes không thực hiện thay đổi filesystem permissions dựa trên fsGroup theo cơ chế này.

Đây là **trích đoạn CSIDriver spec để đọc**, không phải manifest apply. Cơ chế fsGroup cụ thể còn tùy driver, phiên bản và việc CSI driver tự quản lý mount group. Không chỉnh một `CSIDriver` dùng chung chỉ để sửa lỗi UID/GID cho một Pod.

Lệnh kiểm tra **chỉ đọc**:

```bash
kubectl --context LAB_CONTEXT get csidrivers
kubectl --context LAB_CONTEXT get csidriver LAB_DRIVER -o yaml
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE describe pod LAB_POD
```

`LAB_CONTEXT`, `LAB_DRIVER`, `LAB_NAMESPACE` và `LAB_POD` là placeholders. Nếu bạn không có quyền đọc CSIDriver hoặc Pod, nhờ platform team kiểm tra theo RBAC tối thiểu, không cấp `cluster-admin`.

### 6.4. Những tình huống backend không dễ thay owner

- **NFS root-squash:** thao tác `chown` từ node/container có thể bị server từ chối; group ownership cần được chuẩn bị ở server/storage backend.
- **Read-only PV/mount:** không thể ghi chỉ nhờ `fsGroup`.
- **CSI driver quản lý permission riêng:** `fsGroup` có thể bị bỏ qua hoặc chỉ có tác dụng trong một cấu hình cụ thể.
- **Dữ liệu cũ nhiều file:** `OnRootMismatch` hoặc root folder đúng có thể che các file con mang owner/group sai.
- **Quyền ứng dụng:** app dùng `umask 0077` hoặc tạo thư mục `0700` thì group 2000 vẫn không đọc/ghi được.
- **SELinux/AppArmor:** có thể từ chối dù UID/GID và mode bits phù hợp.

Đối với PV/PVC chứa dữ liệu quan trọng, không chạy `chmod -R 777` hoặc `chown -R` trực tiếp trong production mà chưa backup, đánh giá owner/dataset và storage semantics. Việc thay owner trên lượng dữ liệu lớn có thể làm gián đoạn hoạt động.

## 7. Volume, root filesystem và các đường dẫn ứng dụng cần ghi

### 7.1. `readOnlyRootFilesystem` không đồng nghĩa mọi mount đều read-only

Một container có thể cấu hình:

```yaml
securityContext:
  readOnlyRootFilesystem: true
```

Khi đó root filesystem của image được mount read-only; tiến trình không thể tùy ý tạo `/app/tmp` hoặc sửa `/etc/config` bên trong image layer. Nhưng nếu Pod mount một volume writable tại `/work`, ứng dụng **vẫn có thể ghi vào `/work`** nếu filesystem permissions cho phép.

```yaml
volumeMounts:
  - name: work
    mountPath: /work
volumes:
  - name: work
    emptyDir:
      sizeLimit: 16Mi
```

Đây là trích đoạn Pod spec. `readOnlyRootFilesystem` và `emptyDir` **bổ trợ nhau**: image bất biến hơn trong runtime, trong khi ứng dụng có khu vực scratch với kích thước giới hạn. `emptyDir.sizeLimit` là giới hạn được Kubernetes áp dụng theo cơ chế local ephemeral storage; cách thực thi/giám sát có thể phụ thuộc node/kubelet.

### 7.2. `emptyDir` vs PVC

| Loại volume | Mục đích | Quyền UID/GID |
| --- | --- | --- |
| `emptyDir` | Scratch theo vòng đời Pod | Có thể dùng `fsGroup`/permission tương ứng, kiểm tra mode và file tạo mới |
| PVC filesystem | Dữ liệu có vòng đời độc lập với Pod | Tùy filesystem, CSI driver, `fsGroupPolicy`, mount options và dữ liệu đã tồn tại |
| `configMap` | Cấp cấu hình | Thông thường **read-only** về nội dung; không phải ổ ghi |
| `secret` | Cấp dữ liệu bí mật | Nội dung thường được mount read-only; cần quản trị credential và permission |
| `projected` | ServiceAccount token/ConfigMap/Secret/Downward API tổng hợp | Thường dùng read-only, không tùy ý sửa nội dung được quản lý |

**Có thể đọc Secret file không có nghĩa nên cho Pod gọi Kubernetes API để đọc mọi Secret.** Quyền của process trên file đã được mount khác với RBAC quyền đọc resource `secrets` ở kube-apiserver.

### 7.3. Vì sao `chmod` Secret/ConfigMap volume không phải giải pháp?

File Secret/ConfigMap được kubelet quản lý và thường mount dưới dạng read-only. Khi gặp `Permission denied`:

- Kiểm tra `defaultMode`, `items[].mode`, `runAsUser`/`runAsGroup` và quyền đọc của file.
- Kiểm tra chính xác đường dẫn mount và volume source.
- Không cố `chmod/chown` file read-only từ container rồi coi đó là cấu hình bền vững.
- Không đặt `defaultMode: 0777` để mở rộng quyền đọc credential cho toàn bộ process.
- Nếu cần một file do ứng dụng ghi/biến đổi, tách dữ liệu cấu hình nguồn read-only khỏi một volume scratch writable theo quyền phù hợp.

Trong YAML 1.2 và công cụ serialize khác nhau, biểu diễn số cho file mode có thể gây hiểu nhầm; khi xem kết quả `kubectl get pod -o yaml`, xác minh mode thực tế qua `ls -l` thay vì đoán từ cách hiển thị octal/decimal.

### 7.4. Không dùng `subPath` để che lỗi permission

`subPath` cho mount một đường con trong volume, nhưng không tự giải quyết ownership và đôi khi có semantics cập nhật riêng (đặc biệt với ConfigMap/Secret). Một mount vào path vốn có file ở image có thể che file gốc, và permission phải được kiểm tra trên **mount thực tế**.

Đừng thay volume không ghi được bằng `hostPath` chỉ vì nó “có vẻ dễ chmod hơn”. `hostPath` mở truy cập filesystem node và thường không đáp ứng Pod Security Restricted.

## 8. Các lớp hardening bổ sung ngoài UID/GID

### 8.1. Tại sao non-root chưa đủ?

Chỉ đặt:

```yaml
securityContext:
  runAsUser: 10001
```

không đảm bảo Pod đã được khóa chặt. Process vẫn có thể:

- Ghi vào những đường dẫn nó có quyền sở hữu trên root filesystem.
- Sử dụng Linux capabilities vẫn được cấp mặc định hoặc được add.
- Khai thác setuid/setgid executables theo cơ chế được phép.
- Truy cập ServiceAccount token nếu được mount.
- Kết nối mạng tới mọi dịch vụ nếu không có NetworkPolicy tương ứng.

Hãy thiết kế defense-in-depth, không xem “UID khác 0” là toàn bộ tiêu chuẩn bảo mật.

### 8.2. Baseline container an toàn

```yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 10001
  allowPrivilegeEscalation: false
  readOnlyRootFilesystem: true
  capabilities:
    drop: ["ALL"]
  seccompProfile:
    type: RuntimeDefault
```

Đây là **cấu hình ý tưởng cho container securityContext**; `seccompProfile` cũng có thể đặt ở Pod-level. Khi sử dụng trên workload thật, xác minh API version, runtime, kernel và application compatibility. Các ứng dụng cần system calls, low port hoặc filesystem writes cụ thể có thể cần thiết kế khác có kiểm soát, không đơn giản loại bỏ toàn bộ bảo vệ.

### 8.3. `allowPrivilegeEscalation: false`

Trường này yêu cầu ngăn tiến trình tăng đặc quyền qua những cơ chế như binary setuid/setgid; trên Linux thường liên quan tới `no_new_privs`. Nó **không xóa quyền đã có từ trước**, cũng không thay thế `runAsNonRoot` hoặc loại bỏ các capabilities đang được cấp.

Nếu container chạy `privileged` hoặc có `CAP_SYS_ADMIN`, thuộc tính privilege escalation có những giới hạn/ngoại lệ theo runtime. Trong workload Restricted, **không sử dụng đặc quyền này**.

### 8.4. `capabilities.drop: ["ALL"]`

Linux capabilities tách một số quyền root thành các đơn vị như `NET_BIND_SERVICE`, `CHOWN`, `DAC_OVERRIDE`. Bỏ toàn bộ capabilities rồi chỉ add những quyền thực sự bắt buộc giúp giảm blast radius:

```yaml
securityContext:
  capabilities:
    drop:
      - ALL
```

Với Pod Security Restricted, việc add capabilities bị giới hạn nghiêm ngặt (thông thường chỉ có ngoại lệ phù hợp như `NET_BIND_SERVICE` theo chuẩn). Nếu HTTP server cần lắng nghe, nên dùng **port không đặc quyền như 8080** và Service ánh xạ port 80/443 tới backend port thích hợp, thay vì mặc định nâng quyền container.

### 8.5. Seccomp, AppArmor và SELinux

`seccompProfile: RuntimeDefault` sử dụng profile mặc định của container runtime để giới hạn một phần system calls; các lớp AppArmor/SELinux có thể tăng bảo vệ nếu node và nền tảng hỗ trợ.

Chúng là **lớp chính sách độc lập** với UID/GID: một thao tác có owner/group đúng vẫn có thể bị SELinux từ chối. Không gỡ bỏ seccomp hay đổi SELinux label toàn node để giải quyết một `Permission denied` chưa được điều tra.

### 8.6. Tắt mount ServiceAccount token nếu không cần API

```yaml
spec:
  automountServiceAccountToken: false
```

Đây là cách giảm khả năng một ứng dụng bị khai thác dùng token để gọi Kubernetes API. Nếu Pod thật sự cần API, cấp ServiceAccount riêng với RBAC tối thiểu, projected token có lifecycle/audience phù hợp và bảo vệ token. **Non-root không làm bearer token trở nên vô hại nếu process đọc được nó.**

## 9. Pod Security Admission và ranh giới với RBAC

### 9.1. Namespace Restricted giúp kiểm soát nhiều cấu hình nguy hiểm

Pod Security Admission (PSA) có thể dùng nhãn Namespace như:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: workload-identity-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
```

Khi PSA được cấu hình thực thi, chuẩn **Restricted** yêu cầu hoặc hạn chế các thuộc tính như:

- Chạy không phải root theo chính sách `runAsNonRoot` và không đặt UID 0.
- Không cho container `privileged`, hạn chế host namespace/hostPath và nhiều kiểu host exposure.
- Hạn chế Linux capabilities, yêu cầu `allowPrivilegeEscalation: false` và cấu hình seccomp phù hợp.
- Giới hạn các loại volume có thể dùng.

**Không phải cluster nào cũng bật PSA hoặc dùng đúng version policy như nhau.** Namespace labels chỉ có tác dụng khi admission plugin phù hợp thực thi; bên cạnh PSA có thể có ValidatingAdmissionPolicy/webhook riêng.

### 9.2. Admission khác lỗi kubelet

Một Pod khai báo `runAsNonRoot: true` và `runAsUser: 0` có thể bị **admission validation/PSA** chặn vì vi phạm chính sách. Một Pod không đặt `runAsUser` nhưng image báo non-numeric `USER appuser` có thể được API chấp nhận, rồi **kubelet từ chối tạo container** vì không xác minh được user không phải root.

Hai trường hợp này xảy ra **ở những giai đoạn khác nhau**:

```text
API request CREATE Pod
   ├── AuthN/AuthZ/Admission: có được phép lưu Pod?
   └── Nếu lưu thành công:
         Scheduler → kubelet → container runtime
                              └── Kiểm tra image USER và runAsNonRoot
                                   → có thể CreateContainerConfigError
```

Đừng tăng RBAC của ServiceAccount để sửa lỗi kubelet UID. Tương tự, nếu RBAC trả 403 lúc tạo Pod thì dù securityContext hoàn hảo cũng không vượt qua authorization.

### 9.3. Giám sát quyền thay đổi Namespace labels

Người có quyền sửa nhãn Namespace có thể ảnh hưởng chính sách PSA và một số NetworkPolicy `namespaceSelector`. Với shared cluster, quản trị viên phải kiểm soát RBAC/admission đối với Namespace labels và quy trình thay đổi policy.

Không nới `pod-security.kubernetes.io/enforce` từ `restricted` xuống `privileged` để “chữa” một ứng dụng đang đòi root. Thay vào đó sửa image/volume ownership và yêu cầu quyền nhỏ nhất có thể.

## 10. Lab: hai container khác UID/GID dùng chung `emptyDir` nhờ `fsGroup`

### 10.1. Thiết kế và phạm vi thử nghiệm

Lab dùng **một namespace riêng** `workload-identity-lab`, một Pod `shared-group-demo` với hai container:

| Container | UID | Primary GID | Supplemental group qua Pod `fsGroup` | Vai trò |
| --- | ---: | ---: | ---: | --- |
| `writer` | 10001 | 10001 | 2000 | Tạo `/shared/message.txt` |
| `reader` | 10002 | 10002 | 2000 | Đọc rồi ghi thêm một dòng vào file |

Thư mục `/shared` là volume `emptyDir` **dùng chung trong cùng Pod**. Khi volume hỗ trợ fsGroup như trong môi trường lab chuẩn, kubelet cung cấp group permissions thích hợp; shell writer đặt `umask 0002` để file mới cho group ghi. **Không chia sẻ root filesystem của image**, không phải PV/PVC bền vững và không có ServiceAccount token.

Điều kiện:

1. Cluster **kind/minikube hoặc cluster thử nghiệm đã được phê duyệt**, không production.
2. Có quyền tạo Namespace/Pod trong phạm vi lab, image `busybox:1.36` được registry/admission cho phép.
3. Không có Pod Security policy ngoài Restricted cấm các cấu hình non-root mặc dù hợp lệ.
4. Namespace tên `workload-identity-lab` chưa thuộc người khác; nếu đã được dùng, chọn tên mới và thay nhất quán.
5. Không tự thay CNI, CSI, kubelet, user namespaces, seccomp của node hoặc cluster admission controller.

Lab sử dụng `emptyDir.sizeLimit: 16Mi`, mỗi container có CPU/memory requests/limits nhỏ, `restartPolicy: Never` và `activeDeadlineSeconds: 600` để tránh chạy mãi. **Pod kết thúc do deadline không tự xóa namespace**; vẫn phải cleanup.

### 10.2. Preflight đúng cluster

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get nodes -o wide
kubectl --context LAB_CONTEXT get namespace workload-identity-lab
kubectl --context LAB_CONTEXT auth can-i create namespaces
```

Thay `LAB_CONTEXT` bằng context đã kiểm tra. Nếu `get namespace` trả `NotFound`, đó là bình thường trước khi tạo. Nếu namespace có sẵn và thuộc nhóm khác, **không apply đè hoặc xóa**. Khi thiếu quyền, yêu cầu môi trường lab đúng scope thay vì tự cấp cluster-admin.

### 10.3. Manifest đầy đủ

Lưu thành `nonroot-uid-gid-lab.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: workload-identity-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: v1
kind: Pod
metadata:
  name: shared-group-demo
  namespace: workload-identity-lab
  labels:
    app: uid-gid-training
spec:
  restartPolicy: Never
  activeDeadlineSeconds: 600
  automountServiceAccountToken: false
  terminationGracePeriodSeconds: 5
  securityContext:
    runAsNonRoot: true
    fsGroup: 2000
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: writer
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          umask 0002
          echo "writer identity:"
          id
          echo "shared directory:"
          ls -ld /shared
          printf 'writer-uid-10001\n' > /shared/message.txt
          echo "file created:"
          ls -l /shared/message.txt
          sleep 36000
      volumeMounts:
        - name: shared
          mountPath: /shared
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
    - name: reader
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          echo "reader identity:"
          id
          i=0
          until [ -f /shared/message.txt ]; do
            i=$((i + 1))
            if [ "$i" -ge 30 ]; then
              echo "writer file not found" >&2
              exit 1
            fi
            sleep 2
          done
          echo "file permissions:"
          ls -l /shared/message.txt
          cat /shared/message.txt
          printf 'reader-uid-10002\n' >> /shared/message.txt
          echo "reader appended successfully"
          sleep 36000
      volumeMounts:
        - name: shared
          mountPath: /shared
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        runAsNonRoot: true
        runAsUser: 10002
        runAsGroup: 10002
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
  volumes:
    - name: shared
      emptyDir:
        sizeLimit: 16Mi
```

Điểm cần quan sát:

- **Mỗi container dùng UID/GID riêng** ở container-level, không phụ thuộc numeric USER của image.
- **`fsGroup: 2000` nằm ở Pod-level**, bổ sung nhóm dùng cho volume; nó không biến hai container thành cùng UID.
- `emptyDir` chỉ lưu dữ liệu trong vòng đời Pod và thường hỗ trợ xử lý group permissions; file group inheritance còn tùy filesystem/dir mode.
- `umask 0002` giúp file writer tạo ra có group-write permission. Nếu ứng dụng thực dùng umask khác, phải kiểm tra thay vì giả định.
- Root filesystem của image chỉ đọc, còn mount `/shared` có thể ghi. Vì thế thao tác hợp lệ sẽ thành công ở `/shared` mà không cần root.
- Container bị giới hạn quyền qua `allowPrivilegeEscalation: false`, `capabilities.drop: ALL`, seccomp và non-root; không dùng hostPath/privileged hoặc bearer token.
- `activeDeadlineSeconds: 600` giới hạn vòng đời Pod, nên **các bước quan sát phải thực hiện khi Pod còn Running**. Nếu quá deadline, xóa và tạo lại Pod **chỉ trong namespace lab** nếu cần thử lại.

### 10.4. Apply và xác minh Pod

```bash
kubectl --context LAB_CONTEXT apply -f nonroot-uid-gid-lab.yaml
kubectl --context LAB_CONTEXT -n workload-identity-lab \
  get pod shared-group-demo -o wide
kubectl --context LAB_CONTEXT -n workload-identity-lab \
  wait --for=condition=Ready pod/shared-group-demo --timeout=120s
kubectl --context LAB_CONTEXT -n workload-identity-lab \
  logs pod/shared-group-demo -c writer --tail=40
kubectl --context LAB_CONTEXT -n workload-identity-lab \
  logs pod/shared-group-demo -c reader --tail=40
```

Kỳ vọng:

```text
writer identity:
uid=10001 gid=10001 groups=10001,2000
...
reader identity:
uid=10002 gid=10002 groups=10002,2000
...
reader appended successfully
```

Output `id` thực tế có thể khác về cách hiển thị group names và thứ tự, và image có thể thêm group qua `/etc/group` nếu triển khai dùng chính sách Merge. Điều quan trọng là **UID/GID chính đúng, có supplemental group 2000 và file thao tác được**.

Nếu Pod đang Running nhưng reader chưa ghi xong, chờ thêm một lần log; Pod Ready chỉ báo container đang chạy theo readiness mặc định khi chưa có readiness probe, không tự chứng minh nội dung file đã được trao đổi.

### 10.5. Kiểm chứng từ bên trong từng container

```bash
kubectl --context LAB_CONTEXT -n workload-identity-lab \
  exec pod/shared-group-demo -c writer -- id
kubectl --context LAB_CONTEXT -n workload-identity-lab \
  exec pod/shared-group-demo -c reader -- id
kubectl --context LAB_CONTEXT -n workload-identity-lab \
  exec pod/shared-group-demo -c writer -- ls -ld /shared
kubectl --context LAB_CONTEXT -n workload-identity-lab \
  exec pod/shared-group-demo -c writer -- ls -l /shared/message.txt
kubectl --context LAB_CONTEXT -n workload-identity-lab \
  exec pod/shared-group-demo -c reader -- cat /shared/message.txt
```

Output nội dung sau khi reader hoàn thành thường là:

```text
writer-uid-10001
reader-uid-10002
```

Khi làm bài kiểm tra thực, hãy phân biệt:

1. File có **owner UID 10001** (writer).
2. File có group owner **2000** nếu group inheritance của volume hoạt động như mong đợi.
3. File có **group-write** (ví dụ `-rw-rw-r--`).
4. Process reader có **supplemental group 2000**.

Reader không cần có UID 10001 và không phải chạy root để sửa file; quyền group phù hợp là đủ.

### 10.6. Negative test: root filesystem chỉ đọc

Trong namespace lab và container writer:

```bash
kubectl --context LAB_CONTEXT -n workload-identity-lab \
  exec pod/shared-group-demo -c writer -- \
  sh -c 'touch /should-not-be-created'
```

Kỳ vọng lệnh trả nonzero với thông báo dạng `Read-only file system` hoặc `Permission denied`. Không dùng `|| true` để che kết quả; lỗi ở đây **là bằng chứng một hành vi bị hạn chế đúng ý định**.

Sau đó thử thao tác tại volume writable:

```bash
kubectl --context LAB_CONTEXT -n workload-identity-lab \
  exec pod/shared-group-demo -c writer -- \
  sh -c 'echo writable-volume-ok > /shared/work-test.txt'
kubectl --context LAB_CONTEXT -n workload-identity-lab \
  exec pod/shared-group-demo -c reader -- \
  cat /shared/work-test.txt
```

Lưu ý lệnh writer tạo `work-test.txt` có thể chịu **umask của shell mới tạo bởi `kubectl exec`**, không nhất thiết kế thừa `umask 0002` do process main đã đặt. Reader chỉ cần quyền đọc trong phép thử này; nếu muốn kiểm tra group-write cho file mới, đặt `umask 0002` rõ ràng ngay trong lệnh exec.

### 10.7. Nếu reader gặp Permission denied thì xem gì?

Hãy thu thập bằng chứng thay vì nâng quyền:

```bash
kubectl --context LAB_CONTEXT -n workload-identity-lab \
  describe pod shared-group-demo
kubectl --context LAB_CONTEXT -n workload-identity-lab \
  exec pod/shared-group-demo -c reader -- id
kubectl --context LAB_CONTEXT -n workload-identity-lab \
  exec pod/shared-group-demo -c reader -- ls -ld /shared
kubectl --context LAB_CONTEXT -n workload-identity-lab \
  exec pod/shared-group-demo -c reader -- ls -l /shared/message.txt
kubectl --context LAB_CONTEXT -n workload-identity-lab \
  get events --sort-by=.metadata.creationTimestamp
```

Đối chiếu:

- Có group 2000 trong `id` của reader?
- Thư mục `/shared` có group 2000 và quyền traverse/execute?
- File có group owner 2000 và group-read/write?
- Writer có đặt umask 0002 trước khi tạo file?
- Có Security Admission hoặc SELinux/driver policy riêng đang chặn không?

**Không thay thành `runAsUser: 0`, `privileged: true` hoặc `chmod -R 777 /shared` chỉ để test PASS.** Nếu runtime/volume không hỗ trợ kỳ vọng permission, ghi nhận điều kiện môi trường và xử lý theo nền tảng.

### 10.8. Cleanup

Nếu muốn xóa riêng Pod trước:

```bash
kubectl --context LAB_CONTEXT -n workload-identity-lab \
  delete pod shared-group-demo --wait=true
kubectl --context LAB_CONTEXT -n workload-identity-lab get pods
```

Chỉ khi Namespace là **do bạn tạo riêng và không có tài nguyên của người khác**, mới xóa namespace:

```bash
kubectl --context LAB_CONTEXT get namespace workload-identity-lab
kubectl --context LAB_CONTEXT -n workload-identity-lab get pods
kubectl --context LAB_CONTEXT delete namespace workload-identity-lab --wait=false
kubectl --context LAB_CONTEXT \
  wait --for=delete namespace/workload-identity-lab --timeout=180s
```

`emptyDir` sẽ bị dọn theo vòng đời Pod, không có PVC/PV để xóa trong lab này. Nếu namespace dùng chung, **không xóa Namespace**; chỉ xóa chính xác Pod do lab tạo sau khi xác nhận chủ sở hữu. Lab không yêu cầu sửa RBAC, CNI, CSI hoặc Pod Security cấu hình cấp cluster.

## 11. Runbook: ứng dụng non-root không khởi động hoặc không ghi được

### 11.1. Bảng phân loại triệu chứng

| Triệu chứng | Nhóm nguyên nhân | Bằng chứng/biện pháp |
| --- | --- | --- |
| `CreateContainerConfigError` vì image USER root | `runAsNonRoot: true` không chấp nhận UID 0 | Đọc Pod Events; sửa image USER hoặc `runAsUser` nonzero phù hợp |
| `non-numeric user` với `runAsNonRoot` | Kubelet không xác minh UID từ tên trong image | Chỉ định numeric UID hoặc build image dùng numeric USER |
| `id -u` không phải 0 nhưng `id -g` là 0 | Primary GID đến từ image/runtime | Đặt `runAsGroup` hợp lý và kiểm tra quyền file |
| `Permission denied` khi mở `/app/cache` | File/dir owner hoặc mode không cho UID mới | Sửa Dockerfile ownership hoặc mount writable volume hẹp |
| `Read-only file system` trên `/tmp` | Root filesystem read-only | Cân nhắc mount `emptyDir` riêng tại path cần ghi, có giới hạn |
| `Permission denied` trên PVC | `fsGroup`/fsGroupPolicy/ACL/NFS root-squash hoặc file cũ sai owner | Đọc PV/CSI driver/permission; không chmod 777 production |
| Writer tạo file, reader không append | Umask, group inheritance, group-write thiếu | `id`, `ls -l`, setgid dir và file mode |
| Pod chạy trên node này nhưng fail node khác | CSI/runtime/SELinux/node feature khác nhau | Pod Events, CSINode/driver/node policy, đối chiếu node |
| Pod bị PSA từ chối | SecurityContext không đáp ứng Restricted | Đọc admission error, sửa YAML không nới Namespace policy |
| Container chạy được nhưng HTTP bind port 80 lỗi | Cổng đặc quyền/capabilities hoặc bind settings | Dùng app port 8080 + Service mapping; kiểm tra capability nếu thực cần |
| `whoami` báo unknown user | UID numeric không có dòng `/etc/passwd` | `id -u` xác minh UID; sửa image user database nếu app cần tên |
| App cần ghi log vào `/var/log` nhưng rootfs read-only | Đường log bị khóa | Ghi stdout/stderr hoặc volume riêng, không làm rootfs RW toàn bộ |
| `fsGroupChangePolicy` dường như không tác dụng | Volume type/CSI delegation không áp dụng policy | CSIDriver `fsGroupPolicy`, loại volume và docs |
| Pod vẫn đọc Secret dù non-root | File mount cho phép đọc và RBAC/volume policy riêng | Giảm Secret mount/exposure; non-root không tự chặn credential |
| Non-root Pod vẫn gọi Kubernetes API ngoài ý muốn | Projected token và RBAC còn quyền | `automountServiceAccountToken`, SA/RBAC, audit |

### 11.2. Bộ lệnh đọc bằng chứng

Thay placeholders và chỉ dùng scope bạn có quyền:

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get pod LAB_POD -o yaml
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE describe pod LAB_POD
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get events \
  --sort-by=.metadata.creationTimestamp
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE logs pod/LAB_POD \
  -c LAB_CONTAINER --tail=100
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE exec pod/LAB_POD \
  -c LAB_CONTAINER -- id
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE exec pod/LAB_POD \
  -c LAB_CONTAINER -- ls -ld /work
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE exec pod/LAB_POD \
  -c LAB_CONTAINER -- ls -l /work
```

`kubectl exec` chỉ hoạt động khi container đã chạy và image có lệnh tương ứng. Nếu container không start, dùng **Events, last state và image metadata/build process**; không thể dựa vào `exec` để debug một container chưa từng được tạo.

Image distroless có thể không có `sh`, `id` hoặc `ls`. Không cài thêm shell vào image production chỉ để debug; ưu tiên công cụ quan sát/ephemeral debugging được nền tảng phê duyệt, tránh truy cập dữ liệu nhạy cảm.

### 11.3. Thứ tự xử lý

1. **Xác minh Pod và container thực tế:** `securityContext` ở Pod-level, container-level, image `USER` và các field admission đã default/mutate.
2. **Đọc lỗi đầu tiên:** từ admission, kubelet/CRI hay ứng dụng? Không coi mọi `Permission denied` là một lỗi RBAC.
3. **Kiểm tra process identity:** `id -u`, `id -g`, `id -G` nếu container chạy.
4. **Kiểm tra đường dẫn đúng:** root filesystem, `emptyDir`, PVC, Secret/ConfigMap, `subPath`, mount readOnly, file owner/mode/ACL.
5. **Kiểm tra volume implementation:** `fsGroup` có áp dụng loại volume này không? CSI/NFS có hỗ trợ đổi group/permission?
6. **Sửa ở nguồn trạng thái mong muốn:** Dockerfile/image build, Deployment/StatefulSet Pod template, PVC filesystem policy hoặc platform-managed storage, không patch thủ công container runtime.
7. **Kiểm thử ở staging:** positive write/read và negative write ngoài thư mục cho phép, không làm lộ credential.
8. **Theo dõi rollout:** Pod Ready, volume mount latency, permission errors, application errors và security admission events.

## 12. Anti-pattern thường gặp và cách thay thế

### 12.1. “Chỉ cần đặt `runAsNonRoot: true`”

Không đủ. Phải biết image thật chạy bằng UID nào, primary GID là gì và các đường dẫn ứng dụng cần ghi. **Kết hợp `runAsUser`/`runAsGroup` rõ ràng khi hợp lý**, build image non-root và xác minh dưới runtime thực.

### 12.2. “Không root thì chắc chắn không có quyền truy cập dữ liệu khác”

Sai. Process có thể thuộc group có quyền đọc dữ liệu, có thể đọc Secret được mount hoặc gọi API bằng ServiceAccount token. **UID/GID, group membership, mounts, RBAC và network** đều phải được xem.

### 12.3. “Đổi `fsGroup` thì toàn bộ image trở nên writable”

Sai. `fsGroup` liên quan group membership và permission cho **volume được hỗ trợ**, không đệ quy chown toàn bộ image rootfs.

### 12.4. “Hai container cùng Pod mặc định có cùng UID”

Sai. Container có thể đặt `runAsUser`/`runAsGroup` riêng. Cùng Pod không tự làm trùng UID hoặc cho phép ghi file của nhau; cần volume và quyền phù hợp.

### 12.5. “GID khác nhau không chia sẻ được file”

Không hẳn. Nếu cả hai process thuộc **supplemental group** phù hợp và file/directory cho group read/write, chúng có thể chia sẻ theo quyền group. Đó là một mục đích của `fsGroup`.

### 12.6. “Dùng `chmod 777` cho dễ”

Không an toàn. Nó cho mọi user phù hợp với mount/namespace có quyền rộng và có thể vi phạm chính sách bảo mật. Ưu tiên owner/group chuẩn, umask, setgid/ACL và volume có scope hẹp; xử lý dữ liệu cũ theo kế hoạch có backup.

### 12.7. “Init container chạy root `chown -R` luôn là cách chuẩn”

Không phải mặc định an toàn. Nó có thể bị PSA Restricted từ chối, gây startup delay trên PV lớn và thay ownership dữ liệu ngoài ý muốn. **Ưu tiên build image đúng, fsGroup/CSI policy và chuẩn bị storage owner/group theo platform**. Nếu một migration owner/permissions thật sự cần, làm dưới một quy trình bảo trì riêng, có phạm vi, backup và quyền được duyệt.

### 12.8. “`readOnlyRootFilesystem` nghĩa là Pod không còn chỗ ghi”

Sai. Các volume writable vẫn có thể cung cấp `/work`, `/tmp` hoặc cache path theo thiết kế. Không tắt read-only root filesystem chỉ vì app cần file tạm.

### 12.9. “Có quyền group-write thì Secret read-only cũng ghi được”

Sai. Mount read-only vẫn không writable; Secret/ConfigMap/projected files do kubelet quản lý không phải nơi ứng dụng cập nhật tùy ý.

### 12.10. “`supplementalGroupsPolicy: Strict` hoạt động trên mọi cluster”

Sai. Cần kiểm tra Kubernetes API version, feature state và khả năng node/runtime. Đừng dùng một field chưa được hỗ trợ trong production rồi coi Pod fail là lỗi ứng dụng.

### 12.11. “Nếu chạm lỗi filesystem, chuyển sang `privileged` hoặc `hostPath`”

Đây là cách giải quyết sai lớp và tăng rủi ro rất lớn. Trước hết phân biệt runtime identity, ownership, volume support, mount modes và SELinux/ACL.

### 12.12. “Non-root thay thế NetworkPolicy, RBAC và TLS”

Sai. Non-root chỉ giảm quyền của process Linux. Nó không giới hạn luồng TCP giữa các Pod, không xác thực API user, không mã hóa secret hay cấp khả năng audit.

## 13. Tình huống thiết kế nâng cao

### A. Java service muốn ghi heap dump vào `/tmp`

Nếu `readOnlyRootFilesystem: true`, đường `/tmp` mặc định của image có thể read-only. Giải pháp nên là một **volume scratch có sizeLimit và quyền phù hợp**, không tắt bảo vệ toàn bộ root filesystem:

```yaml
volumeMounts:
  - name: tmp
    mountPath: /tmp
volumes:
  - name: tmp
    emptyDir:
      sizeLimit: 128Mi
```

**Cẩn trọng:** heap dump có thể chứa dữ liệu nhạy cảm và thường lớn hơn 128Mi. Cần thiết kế dung lượng, mã hóa, retention và đường xuất dữ liệu an toàn; đoạn này chỉ minh họa kỹ thuật mount. Dùng `emptyDir.medium: Memory` sẽ tiêu thụ memory và có thể góp phần OOM, không tự tạo một vùng không giới hạn.

### B. Hai container cùng Pod cần ghi một workspace nhưng UID khác nhau

Dùng `fsGroup` và group-write mode trên volume hỗ trợ; writer đặt umask thích hợp, thư mục shared có group owner và setgid khi cần. **Không ép cả hai container chạy UID 0** chỉ vì chia sẻ volume.

### C. PVC NFS đã chứa nhiều file root-owned

Đừng kỳ vọng `fsGroup` luôn chown toàn bộ dữ liệu; server có root-squash và ACL riêng. Hãy kiểm tra backend ownership/permissions, CSI fsGroupPolicy và migration plan. Có thể cần người quản trị storage thay đổi quyền ở server hoặc cấp một shared GID đúng trong quy trình được duyệt.

### D. Image chạy non-root nhưng ứng dụng cố bind port 80

Trên Linux, bind port dưới 1024 từng là thao tác đặc quyền; một số môi trường/container runtime có cấu hình `net.ipv4.ip_unprivileged_port_start` khác. **Không dựa vào giả định port 80 luôn fail hay luôn thành công**. Với app HTTP, thường đơn giản và rõ ràng hơn khi listen port 8080, rồi dùng Service ánh xạ:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: apps
spec:
  selector:
    app: web
  ports:
    - port: 80
      targetPort: 8080
      protocol: TCP
```

Đây là manifest Service minh họa; nó không tự tạo Pod và không cần cấu hình Linux capability cho app để client sử dụng Service port 80.

### E. User trong image không có `/etc/passwd`

Process `id -u` có thể trả 10001 bình thường, nhưng framework cần biết home directory hoặc username có thể gặp lỗi. Build image với user database/home thích hợp, không chuyển sang root runtime chỉ vì `whoami` không in ra tên.

### F. StatefulSet mỗi Pod dùng PVC riêng

`runAsUser` cố định của app phải phù hợp với owner/group của từng PVC. Khi migrate StatefulSet sang non-root, cân nhắc dữ liệu cũ, replica/ordinal, CSI fsGroup support, thời gian mount và backup. **Không đồng loạt xóa PVC hoặc force-remount trên production** để sửa permission.

### G. Container image bị thay revision và `USER` đổi

Deployment rollout có thể làm Pod revision cũ chạy UID 10001 trong khi revision mới chạy UID 10002; nếu cả hai ghi chung RWX volume, ownership/file mode có thể gây lỗi ngẫu nhiên theo traffic. Tài liệu hóa **hợp đồng UID/GID của image** cùng storage/shared group và kiểm thử trước khi rollout.

### H. Dùng `supplementalGroupsPolicy: Strict` trong môi trường nhiều node

Trước khi bật, xác minh mọi node dự kiến chạy Pod đều hỗ trợ feature; kiểm tra node feature advertisement và Pod status khi API/runtime cung cấp. Một Pod được schedule sang node không hỗ trợ có thể fail theo phiên bản. Thiết kế rollout theo canary/node pool, không bật đồng loạt chỉ dựa vào việc API server nhận YAML.

## 14. Câu hỏi tự kiểm tra và tổng kết

1. **`runAsNonRoot: true` có tự đặt UID=10001 không?** Không. Nó yêu cầu không chạy UID 0; UID đến từ `runAsUser` hoặc image/runtime.
2. **`runAsUser: 10001` có tự đổi owner của `/app` sang 10001 không?** Không; file ownership phải được chuẩn bị riêng.
3. **Khác nhau giữa UID và username là gì?** UID là số danh tính kernel dùng kiểm tra quyền, username là ánh xạ tên có thể thiếu trong image.
4. **`runAsGroup` gán gì?** Numeric **primary GID** của process.
5. **`fsGroup` có đổi UID của process không?** Không; nó liên quan supplemental group và group permissions của volume phù hợp.
6. **`supplementalGroups` có thể dùng làm gì?** Bổ sung những group ID tường minh cho process.
7. **Tại sao `runAsUser` không phải root nhưng `id -g` vẫn có thể là 0?** Primary GID có thể đến từ image/runtime nếu không set `runAsGroup`.
8. **`runAsNonRoot` gặp image có `USER appuser` dạng chữ có thể xảy ra lỗi gì?** Kubelet không xác minh được numeric non-root và từ chối tạo container.
9. **Tại sao hai container khác UID vẫn chia sẻ file?** Vì chúng có thể cùng supplemental group và file/directory có group permissions phù hợp.
10. **`fsGroup: 2000` có đảm bảo mọi volume đều writable không?** Không; còn volume support, filesystem/driver, permissions, readOnly và security policies.
11. **`umask 0002` giúp gì?** Thường tạo file cho group-write theo mode chuẩn, hữu ích cho shared volume.
12. **`umask 0077` có thể gây gì?** File mới có thể không cho group đọc/ghi dù process cùng fsGroup.
13. **`fsGroupChangePolicy: OnRootMismatch` có bảo đảm mọi file con được chown không?** Không; nó có thể bỏ qua xử lý đệ quy khi thư mục gốc đã phù hợp.
14. **`fsGroupChangePolicy` có phải cơ chế chung cho `emptyDir`/Secret/ConfigMap không?** Không; không có tác dụng theo cơ chế được mô tả cho các ephemeral volume này.
15. **`CSIDriver.fsGroupPolicy: None` gợi ý điều gì?** Kubelet không áp đặt thay ownership/permission theo fsGroup thông qua cơ chế CSI policy đó.
16. **Với NFS root-squash, nên làm gì thay vì `chown -R` từ Pod?** Kiểm tra quyền server/ACL và xử lý theo platform storage policy.
17. **`readOnlyRootFilesystem: true` có cấm ghi vào `emptyDir` writable không?** Không; volume riêng vẫn có thể ghi khi permission cho phép.
18. **Tại sao không nên chmod/chown Secret projected volume từ app?** Chúng được kubelet quản lý và thường read-only, không phải nơi ghi ứng dụng.
19. **`allowPrivilegeEscalation: false` có thay thế `runAsNonRoot` không?** Không; đây là những lớp khác nhau.
20. **Vì sao `capabilities.drop: ["ALL"]` hữu ích?** Giảm Linux capabilities có thể bị lợi dụng khi process bị khai thác.
21. **PSA Restricted có liên hệ gì với non-root?** Nó hạn chế các cấu hình Pod nguy hiểm và yêu cầu các điều kiện non-root, capabilities, seccomp phù hợp.
22. **RBAC có trực tiếp sửa lỗi file `Permission denied` trong volume không?** Không; đó thường là quyền Linux/filesystem hoặc driver/mount, không phải Kubernetes API authorization.
23. **Non-root có ngăn đọc token ServiceAccount đang mount không?** Không tự động; token file có thể đọc được theo quyền mount.
24. **Trong lab, tại sao reader UID10002 có thể append file owner UID10001?** Nhờ supplemental group 2000, group owner/mode và umask đúng.
25. **Negative test `touch /should-not-be-created` chứng minh gì?** Root filesystem readonly/permission chặn ghi tùy môi trường, trong khi `/shared` vẫn writable.
26. **`supplementalGroupsPolicy: Strict` có được hỗ trợ trên mọi node không?** Không được giả định; phải kiểm tra feature/node version.
27. **Có nên dùng `privileged: true` để giải quyết thiếu quyền ghi thư mục không?** Không; tăng đặc quyền và che nguyên nhân.
28. **Nếu `whoami` lỗi nhưng `id -u` =10001, container có đang root không?** Không; thiếu username mapping không thay numeric UID.
29. **Thay `runAsUser` trong rollout có thể ảnh hưởng volume chung thế nào?** File ownership/group và mode của dữ liệu cũ có thể không tương thích.
30. **Một thiết kế non-root đạt yêu cầu cần quan sát gì?** UID/GID/groups thực, file/volume permissions, mount modes, securityContext, Pod admission, app health và kiểm chứng positive/negative.

### Checklist trước khi merge cấu hình non-root

| Điểm kiểm tra | Điều cần xác nhận |
| --- | --- |
| **Image identity** | Dockerfile USER numeric hoặc `runAsUser` numeric phù hợp; image không đòi root runtime |
| **Primary group** | `runAsGroup` được chỉ định, không vô tình dùng GID 0 |
| **Additional groups** | `fsGroup`/`supplementalGroups` chỉ cấp group cần thiết; kiểm tra Merge/Strict nếu hỗ trợ |
| **Image files** | Binary, config và app directory có read/execute permissions cho UID/GID mới |
| **Writable paths** | Chỉ có volume/path cần ghi, root filesystem read-only khi phù hợp |
| **Shared files** | Group owner, setgid/ACL, umask, file group-write và ownership đã kiểm chứng |
| **PVC/storage** | CSI fsGroupPolicy, NFS/ACL, existing data ownership, mount delay được đánh giá |
| **Secrets/config** | Read-only mounts, defaultMode tối thiểu, token không mount nếu không cần |
| **Kernel privileges** | allowPrivilegeEscalation false, drop capabilities, seccomp RuntimeDefault |
| **Pod admission** | Restricted policy đúng scope và không cần privileged/hostPath |
| **Operations** | Đã có tài liệu runbook, test positive/negative và cách rollback |
| **Network/API** | NetworkPolicy, RBAC, ServiceAccount token và app authentication vẫn được quản lý riêng |

### Ghi nhớ

- **UID và primary GID là danh tính số của process**, còn supplemental groups quyết định thêm những quyền theo group; tên user trong image không thay vai trò numeric ID.
- **`runAsNonRoot` kiểm tra không chạy UID 0**, còn `runAsUser` chọn UID và `runAsGroup` chọn primary GID.
- **`fsGroup` giúp quản lý nhóm cho volume hỗ trợ**, không chown image rootfs hoặc tự biến mọi mount thành writable.
- **Umask, file group owner, directory execute/setgid và CSI/NFS/ACL** là những điều kiện thường giải thích `Permission denied` giữa container khác UID.
- **`readOnlyRootFilesystem` vẫn cho phép writable volumes riêng**; hãy cấp đường ghi cụ thể thay vì mở cả image rootfs.
- **Non-root là một lớp defense-in-depth** cùng capabilities, privilege escalation, seccomp, PSA, RBAC, NetworkPolicy và bảo mật Secret.
- **Không sửa mount bằng root/privileged/chmod 777 một cách phản xạ**; chẩn đoán identity → filesystem → driver/admission trước.
- **Lab được giới hạn trong namespace riêng, hai container UID khác nhau và `emptyDir` nhỏ**; không thay đổi tài nguyên/node/storage toàn cluster.

Khi triển khai workload Kubernetes an toàn, câu hỏi không chỉ là **“container có chạy root không?”**, mà còn là **“tiến trình đang mang UID/GID/groups nào, được quyền đọc/ghi chính xác những đường dẫn nào, và còn khả năng tăng đặc quyền hay truy cập API nào?”**. Trả lời được cả ba sẽ giúp bạn chuyển ứng dụng sang non-root mà vẫn vận hành được, kiểm soát dữ liệu trên volume và giảm rủi ro khi workload gặp sự cố.
