# Thiết lập quyền tệp, fsGroup và tương thích với ứng dụng trong Kubernetes

## Mục tiêu học tập

Một ứng dụng chạy tốt trong Docker hoặc trên máy ảo có thể gặp `Permission denied` khi được triển khai lên Kubernetes với một PersistentVolumeClaim (PVC). Nguyên nhân đôi khi không nằm ở Pod hay Service, mà ở **UID/GID, permission bits, chế độ mount của volume và hành vi của CSI driver**. Thêm `securityContext.fsGroup` có thể giải quyết một số trường hợp, nhưng không phải là một phép `chown` chắc chắn hoạt động trên mọi loại storage.

Bài thuộc chương **Lưu trữ bền vững** của module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`: nắm cơ chế điều phối từ Pod, Deployment, Service đến lưu trữ, scheduling, RBAC, autoscaling, đồng thời thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload theo **trạng thái mong muốn và vận hành an toàn**.

Sau bài này, bạn có thể:

1. Đọc quyền Linux bằng `id`, `ls -ln`, `stat` và phân biệt UID, primary GID, supplementary groups, owner/group/other permissions.
2. Hiểu phạm vi của `runAsUser`, `runAsGroup`, `fsGroup`, `supplementalGroups` và `supplementalGroupsPolicy` trong Pod/container `securityContext`.
3. Giải thích khi nào `fsGroup` giúp container không chạy root ghi vào PVC, và khi nào nó **không đổi ownership** của dữ liệu hiện có.
4. So sánh `fsGroupChangePolicy: Always` và `OnRootMismatch`, hiệu năng của recursive ownership changes và giới hạn khi CSI driver chịu trách nhiệm mount.
5. Hiểu vai trò của `CSIDriver.spec.fsGroupPolicy`, CSI `VOLUME_MOUNT_GROUP`, NFS root-squash, volume access mode, filesystem type, SELinux và các chính sách nền tảng.
6. Đánh giá yêu cầu quyền file riêng của ứng dụng (database, cache, JVM, web server, init container và sidecar), không áp dụng một cấu hình cho mọi image.
7. Thực hành với PVC trong namespace lab: tạo file từ process non-root, kiểm tra GID/mode và xác nhận file còn khi **Pod bị xóa và tạo lại** bằng cùng PVC.
8. Chẩn đoán `FailedMount`, `ContainerCreating`, `CrashLoopBackOff`, `Read-only file system`, `Permission denied` và rollout chậm do thay ownership trên volume lớn.

## 1. Đặt vấn đề: Kubernetes không tự biến mọi volume thành nơi ghi được

Giả sử ứng dụng chạy dưới UID `10001`, primary GID `30001`. Nó mount một PVC tại `/var/lib/app`, nhưng thư mục ở filesystem thực có:

~~~text
drwxr-xr-x  root root  /var/lib/app
~~~

Quyền `0755` cho phép **owner** ghi, nhóm và người khác chỉ đọc/traverse. Process UID `10001` không phải root, không sở hữu folder, nên không thể tạo file mới trực tiếp trong folder. Nếu ứng dụng cần tạo `/var/lib/app/state.db`, thao tác open/write có thể thất bại.

Mô hình tổng quát:

~~~mermaid
flowchart LR
    PVC["PVC trong namespace"]
    PV["PV / StorageClass / CSI backend"]
    Node["Node mount volume"]
    Pod["Pod<br/>runAsUser / fsGroup"]
    App["Process trong container"]
    FS["Tệp và thư mục<br/>UID:GID, mode, ACL, SELinux"]
    PVC --> PV --> Node --> Pod --> App
    App -->|"access check"| FS
~~~

Để giải quyết đúng, phải tách ba câu hỏi:

1. **Process là ai?** UID/GID thực khi chạy, nhóm bổ sung và các capability liên quan.
2. **Tệp thuộc ai?** UID/GID/mode/ACL của inode, quyền trên **mọi thư mục cha**, filesystem và mount options.
3. **Ai quản lý ownership của PVC?** Kubelet, CSI driver, storage server/exports hay quy trình provision/init/migration của ứng dụng.

**Không** xem `runAsNonRoot: true` hoặc `fsGroup: 2000` là cam kết tự động có quyền ghi trên mọi PVC. Đây là dữ liệu đầu vào cho chính sách thực thi, còn kết quả phụ thuộc storage driver và permission hiện có.

## 2. Quyền tệp Linux: nền tảng bắt buộc trước `fsGroup`

### 2.1. UID, GID và permission bits

Mỗi process có **effective UID** và **primary/effective GID**, cùng danh sách supplementary groups. Mỗi inode trên filesystem Linux có UID owner, GID group, permission bits và có thể có POSIX ACL/xattrs/SELinux label.

~~~bash
# Chỉ đọc thông tin trong container hoặc môi trường lab
id
id -u
id -g
id -G
ls -ldn /data
ls -ln /data
stat -c '%u:%g %a %n' /data
~~~

Ví dụ:

~~~text
uid=10001 gid=30001 groups=30001,20001
drwxrwx--- 2 0 20001 4096 /data
~~~

UID `10001` không sở hữu `/data` (owner UID `0`), nhưng **thuộc group `20001`** và directory có group write/execute. Process có thể tạo file trong folder nếu không có ràng buộc khác như ACL, read-only mount, SELinux hoặc backend permission.

### 2.2. Đọc các mức quyền thường gặp

| Mode | Chủ sở hữu | Nhóm | Người khác | Thường có ý nghĩa |
|---|---|---|---|---|
| `0700` | rwx | --- | --- | Chỉ UID owner truy cập folder; nhóm bổ sung không giúp nếu không là owner. |
| `0755` | rwx | r-x | r-x | Đọc/traverse được nhưng chỉ owner có thể tạo file. |
| `0770` | rwx | rwx | --- | Owner và group có thể đọc/ghi/traverse. |
| `0775` | rwx | rwx | r-x | Group có thể ghi, other chỉ đọc/traverse. |
| `0640` | rw- | r-- | --- | File: group đọc, không ghi. |
| `0660` | rw- | rw- | --- | File: owner và group đọc/ghi. |

**Với directory**, quyền `x` cho phép đi qua/traverse, `w` thường cần đi kèm `x` để tạo/xóa entry; với **file**, `x` điều khiển execution. Quyền trên file không thay thế quyền đi qua thư mục cha.

Ví dụ một file có `0660` nhưng mọi thư mục cha đều phải cho process quyền traverse thì app mới đọc được nó. Đây là nguyên nhân phổ biến khi thư mục mount có permission hợp lý nhưng `/parent` ở image bị `0700` cho user khác.

### 2.3. Ownership, ACL và SELinux là những lớp khác nhau

- **Ownership/mode**: quyền DAC (discretionary access control) qua UID/GID/permission bits.
- **POSIX ACL** (nếu filesystem hỗ trợ): bổ sung rule cho user/group cụ thể; có thể thay cách diễn giải group mask.
- **SELinux** (trên node cấu hình SELinux): label của process và file phải cho phép thao tác; `chmod 777` không tự sửa lỗi nhãn SELinux.
- **Read-only mount**: dù mode là `0777`, process vẫn không thể ghi lên mount read-only.
- **Storage server policy**: NFS export, SMB ACL, NAS policy có thể từ chối ghi bất kể local mode có vẻ cho phép.

Do đó, việc thấy `ls -l` “đúng” nhưng app vẫn `Permission denied` chưa đủ để kết luận Kubernetes lỗi. Cần xem **mount type, server policy, security context và node logs** bằng quyền được cấp.

### 2.4. `umask`, group inheritance và setgid directory

Một process tạo file mới không nhất thiết dùng mode `0666` nguyên vẹn. `umask` bỏ bớt các bit quyền được cấp:

~~~bash
umask
umask 002
touch /data/example.txt
ls -ln /data/example.txt
~~~

Với `umask 002`, file tạo bằng mode thông thường có thể cho group ghi; với `umask 077`, file có thể chỉ cho owner. Một directory đặt **setgid bit** có thể khiến file/subdirectory mới kế thừa group directory theo semantics filesystem Linux, hỗ trợ các container có primary GID khác nhau cùng ghi.

~~~text
drwxrws---  root 20001 /data
       ^
       s thể hiện setgid trên directory
~~~

Không mặc định mọi backend CSI/NFS/SMB hỗ trợ giống nhau về chmod, setgid và ACL. Nếu nhiều process cùng ghi, cần xác minh **GID file mới được tạo thực tế**, không chỉ GID của root folder.

## 3. `securityContext`: những trường ảnh hưởng user/group

### 3.1. Bảng phân biệt

| Trường | Thường đặt ở đâu? | Tác dụng | Không làm gì một mình? |
|---|---|---|---|
| `runAsUser` | Pod hoặc container `securityContext` | Chọn UID chạy process trong container | Không tự chown dữ liệu trong PVC. |
| `runAsGroup` | Pod hoặc container `securityContext` | Chọn primary GID của process | Không tự đổi GID tất cả file trong volume. |
| `runAsNonRoot` | Pod hoặc container `securityContext` | Yêu cầu không chạy process root; runtime kiểm tra điều kiện | Không cấp quyền ghi lên volume. |
| `fsGroup` | **Pod-level** `spec.securityContext` | Bổ sung GID cho process và yêu cầu quản lý group ownership với volume hỗ trợ | Không bảo đảm driver sẽ áp ownership trên mọi volume. |
| `supplementalGroups` | **Pod-level** `spec.securityContext` | Bổ sung các GID cho process | Không tự chown PVC theo những GID này. |
| `supplementalGroupsPolicy` | **Pod-level**, tùy Kubernetes/runtime support | `Merge`/`Strict` kiểm soát nhóm bổ sung từ image | Không đổi ownership file đang lưu. |
| `fsGroupChangePolicy` | **Pod-level** `spec.securityContext` | Điều khiển khi kubelet kiểm tra/sửa quyền volume hỗ trợ | Không có hiệu lực với một số ephemeral volumes hoặc CSI delegated group mount. |
| `allowPrivilegeEscalation` | Container `securityContext` | Chặn một số cách tăng đặc quyền sau khi process bắt đầu | Không có nghĩa process đã có quyền ghi PVC. |
| `readOnlyRootFilesystem` | Container `securityContext` | Root filesystem image read-only | Không làm volume mount RW thành RO nếu cấu hình volume cho ghi. |

Trường securityContext đặt ở **container** có thể override một số trường process-level của Pod. Nhưng `fsGroup` chỉ được cấu hình ở **Pod-level**, không phải `containers[].securityContext.fsGroup`.

### 3.2. Ví dụ process không chạy root, PVC có group sở hữu riêng

~~~yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 30001
    fsGroup: 20001
    fsGroupChangePolicy: OnRootMismatch
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "id; sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
~~~

Ý nghĩa:

- Process chạy UID `10001` và primary GID `30001`.
- `fsGroup: 20001` thường khiến process thuộc **supplementary group 20001**.
- Với volume filesystem **hỗ trợ cơ chế fsGroup**, kubelet hoặc CSI driver có thể chuẩn bị ownership/mode để group `20001` dùng được PVC.
- `OnRootMismatch` nhằm giảm thay đổi đệ quy không cần thiết trong điều kiện phù hợp; **không chắc chắn mọi file con đều đúng quyền**.
- Các hardening flags tăng mức cô lập của container, không thay một kết quả test ghi file thật trên PVC.

**Đừng nhầm `fsGroup` với `runAsGroup`.** Bạn có thể để primary GID khác GID dùng cho volume. Nếu ứng dụng yêu cầu file phải thuộc một GID cụ thể hoặc kiểm tra owner UID chặt, cần kiểm chứng cách file mới được tạo, thậm chí phải điều chỉnh `runAsGroup`/`umask`/setgid hoặc quy trình dữ liệu.

### 3.3. Ví dụ dễ nhầm: `runAsGroup` không phải phép chown

Nếu dữ liệu PVC hiện có:

~~~text
drwx------  postgres postgres  /var/lib/postgresql/data
~~~

Việc đặt `runAsGroup: 20001` cho process UID `10001` **không** cho nó quyền traverse directory `0700` nếu UID không trùng owner và không có ACL đặc biệt. Ngay cả khi bổ sung `fsGroup: 20001`, driver có thể không hỗ trợ đổi quyền, hoặc ứng dụng như database yêu cầu directory/data ownership chính xác theo UID.

Không sửa bừa thành `chmod -R 777`. Cần tìm hiểu UID/GID của image, dữ liệu nguồn, mount filesystem và cách driver quản lý ownership.

### 3.4. Nhóm bổ sung được tự động gộp từ image

Kubernetes truyền thống có thể **gộp** các nhóm định nghĩa trong `/etc/group` của image cho user đang chạy với các GID được khai báo trong Pod. Điều này có thể tạo quyền truy cập file **ngoài dự kiến**.

Với các phiên bản Kubernetes/runtime hỗ trợ `supplementalGroupsPolicy`:

~~~yaml
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 30001
    fsGroup: 20001
    supplementalGroups: [40001]
    supplementalGroupsPolicy: Strict
~~~

- `Merge` là hành vi mặc định nếu không cấu hình: supplementary groups từ image có thể được gộp.
- `Strict` chỉ dùng các GID được khai báo qua `fsGroup`, `supplementalGroups`, `runAsGroup`, không tự thêm từ group membership trong image.
- Khi dùng `Strict`, **node/runtime phải hỗ trợ**; nếu không có thể xuất hiện Event `SupplementalGroupsPolicyNotSupported` và Pod không khởi chạy trên một số phiên bản.

Tính năng này đã được công bố GA trong Kubernetes v1.35, nhưng vẫn phải xác minh **phiên bản node/container runtime** và API đang dùng. Không tự thêm `Strict` vào mọi manifest production rồi giả định cluster cũ hoặc runtime đã hỗ trợ.

Kiểm tra trong Pod:

~~~bash
id
id -G
cat /etc/group
~~~

`id` phản ánh process thật, còn `/etc/group` mô tả file trong image; chúng có thể không trùng nhau. Trên cluster hỗ trợ trường trạng thái, có thể xem `status.containerStatuses[].user.linux`, nhưng cần nhớ process có đặc quyền có thể thay đổi identity sau lúc bắt đầu.

## 4. `fsGroup` có tác động gì lên PVC?

### 4.1. Hai tác động cần tách

**Tác động tới process:** `fsGroup` thêm group vào tiến trình của container, giúp kiểm tra quyền DAC khi file có GID tương ứng.

**Tác động tới volume:** với một số loại volume filesystem, Kubernetes hoặc CSI driver điều chỉnh group ownership/mount options và permission để group có thể truy cập volume. Đây không phải hành vi bắt buộc của mọi loại PV.

~~~mermaid
flowchart TD
    A["Pod securityContext<br/>fsGroup: 20001"]
    B["Process mang group 20001"]
    C{"Volume + CSI có hỗ trợ<br/>fsGroup ownership/mount?"}
    D["Kubelet cập nhật quyền<br/>theo chính sách"]
    E["CSI driver mount với group<br/>VOLUME_MOUNT_GROUP"]
    F["Không có chown tự động<br/>hoặc backend không cho phép"]
    G["Process truy cập file<br/>theo DAC/ACL/SELinux"]
    A --> B --> G
    A --> C
    C -->|"Kubelet quản lý"| D --> G
    C -->|"CSI delegate"| E --> G
    C -->|"Không hỗ trợ"| F --> G
~~~

Một ứng dụng có thể thành công chỉ nhờ supplementary group khớp với dữ liệu **đã có group và group permissions phù hợp**, ngay cả khi không có bất kỳ thay đổi ownership đệ quy nào.

### 4.2. `fsGroupChangePolicy`: giảm chi phí trên volume lớn

Khi kubelet chịu trách nhiệm ownership, volume rất lớn với hàng trăm nghìn file có thể khiến thao tác kiểm tra/chỉnh quyền **đệ quy** kéo dài quá trình mount/Pod startup.

~~~yaml
spec:
  securityContext:
    fsGroup: 20001
    fsGroupChangePolicy: OnRootMismatch
~~~

Hai giá trị chính:

| Giá trị | Hành vi với volume hỗ trợ và kubelet quản lý | Rủi ro/đánh đổi |
|---|---|---|
| `Always` | Mỗi lần mount, kubelet thực hiện quy trình thay ownership/permission theo cơ chế hỗ trợ | Có thể chậm với dataset lớn; không phải mọi volume hỗ trợ. |
| `OnRootMismatch` | Chỉ làm công việc đệ quy khi quyền/owner ở **root directory** không đáp ứng tiêu chí mong đợi | Có thể bỏ qua file con sai quyền dù root directory đúng. |

`OnRootMismatch` là **tối ưu điều kiện**, không phải công cụ sửa dữ liệu hỏng. Nếu root directory có group/mode đúng nhưng nhiều file bên dưới thuộc owner sai, policy này có thể không kiểm tra hết con cháu. Cần migration ownership có kiểm soát hoặc quy trình sửa riêng nếu dữ liệu đã lẫn quyền.

**Giới hạn quan trọng:** `fsGroupChangePolicy` chỉ có hiệu lực đối với những volume type **hỗ trợ fsGroup-managed ownership**; theo tài liệu Kubernetes, nó **không tác động tới các volume ephemeral như `secret`, `configMap` và `emptyDir`**, và **không điều khiển** khi CSI driver nhận nhiệm vụ mount group thay kubelet.

### 4.3. CSI `VOLUME_MOUNT_GROUP` delegation

Một CSI driver có thể công bố khả năng `VOLUME_MOUNT_GROUP`. Khi đó kubelet **truyền fsGroup tới CSI driver** và để driver xử lý mount với group tương ứng, thay vì tự đệ quy thay đổi owner/mode của mọi file.

Hệ quả:

- `fsGroupChangePolicy` **không còn là nút điều khiển việc recursive chown của kubelet** cho volume này.
- Mount options, backend server, node OS và driver implementation quyết định kết quả thực.
- Nếu app vẫn `Permission denied`, cần kiểm tra driver capability, mount options, owner/mode thực và server policy; tăng `fsGroupChangePolicy` không sửa được vấn đề ở driver.
- Cần đọc **release notes của CSI driver** và tài liệu StorageClass/PV đang dùng, không chỉ Kubernetes API docs.

### 4.4. `CSIDriver.spec.fsGroupPolicy` không phải `Pod.fsGroupChangePolicy`

Kubernetes có tài nguyên `CSIDriver` phạm vi cluster. Trường `spec.fsGroupPolicy` mô tả cách kubelet quyết định có xử lý ownership với volume do CSI driver cung cấp hay không, trong những tình huống phù hợp.

| `CSIDriver.spec.fsGroupPolicy` | Ý nghĩa khái quát |
|---|---|
| `ReadWriteOnceWithFSType` | Mặc định phổ biến: xét access mode có `ReadWriteOnce` cùng filesystem type để quyết định áp ownership. |
| `File` | Cho phép kubelet thử quản lý quyền cho volume file filesystem, không chỉ trường hợp mặc định. |
| `None` | Kubernetes không thử sửa ownership/permission theo fsGroup cho driver đó. |

Đây là **cấu hình driver cấp cluster**, không phải trường được app team thêm vào Pod YAML. Nếu driver hỗ trợ `VOLUME_MOUNT_GROUP` delegation thì luồng điều khiển lại khác: cần kiểm tra implementation thực thay vì suy đơn giản từ tên policy.

~~~bash
# Chỉ đọc, có thể cần quyền quản trị cluster
kubectl get csidrivers
kubectl get csidriver TEN_DRIVER -o yaml
~~~

Không tự sửa `CSIDriver.fsGroupPolicy` để chữa một PVC lỗi nếu chưa có quản trị viên/driver owner phân tích, bởi thay đổi có thể ảnh hưởng **nhiều workload và namespace** đang dùng driver đó.

## 5. Vì sao cùng một cấu hình `fsGroup` có thể chạy trên disk này nhưng lỗi trên disk khác?

### 5.1. StorageClass/CSI và filesystem thực

Hai PVC đều khai báo `ReadWriteOnce` và `10Gi` nhưng dùng hai StorageClass có thể có:

- Driver khác nhau: block storage được format ext4/xfs, network filesystem, cloud file service, SMB/NFS hoặc CSI đặc thù.
- Thời điểm và cách format/mount khác nhau.
- Quy tắc filesystem owner/mode/ACL khác nhau.
- Mount options, `fsGroupPolicy` và hỗ trợ `VOLUME_MOUNT_GROUP` khác nhau.
- Quyền trên storage server mà kubelet/node không đủ quyền điều chỉnh.

**Không kết luận vấn đề bằng cách chỉ so sánh YAML Pod.** Cần xem PVC/PV/StorageClass/CSIDriver thực tế trong phạm vi quyền, cùng logs/events.

### 5.2. NFS và root-squash

Với NFS, server có thể bật `root_squash`: thao tác từ UID 0 phía client không được server coi là root thực, mà bị ánh xạ sang anonymous UID/GID. Khi init container root cố `chown -R` trên NFS:

~~~text
chown: changing ownership of '/data/...': Operation not permitted
~~~

Đó có thể là **hành vi bảo vệ đúng của NFS server**, không phải container thiếu `CAP_CHOWN`. Cần phối hợp người quản trị NFS để:

- Provision directory với UID/GID được chuẩn hóa trước.
- Gán quyền/ACL phù hợp trên server.
- Dùng export/mount policy được quản trị để nhóm ứng dụng truy cập.
- Tránh mở quyền global hoặc tắt root-squash chỉ vì cần chạy một Pod.

Nếu server là NFSv4 với ACL hoặc ánh xạ danh tính phức tạp, `ls -ln` chỉ cung cấp một phần thông tin. Đừng dùng `chmod -R 777` trên share chứa nhiều tenant.

### 5.3. Volume access mode không phải Unix file permission

| Access mode trên PVC | Nghĩa ở tầng volume | Không có nghĩa |
|---|---|---|
| `ReadWriteOnce` (RWO) | Volume có thể được mount read-write bởi **một node** theo semantics của backend/driver | Không bảo đảm chỉ **một Pod** trên cùng node được đọc/ghi; không thay file ACL. |
| `ReadOnlyMany` (ROX) | Nhiều node có thể mount read-only nếu backend hỗ trợ | Không biến file `0600` thành file mà mọi user đọc được. |
| `ReadWriteMany` (RWX) | Nhiều node có thể mount read-write nếu backend hỗ trợ | Không tự giải quyết concurrent writes, locking hay group ownership. |
| `ReadWriteOncePod` (RWOP) | Chỉ một Pod được dùng PVC trong phạm vi hỗ trợ CSI/Kubernetes | Không sửa lỗi UID/GID, và cần driver/version hỗ trợ. |

Nếu filesystem được mount read-only, `fsGroup` không làm process có thể ghi. Nếu RWO PVC đang attach vào node khác, lỗi `Multi-Attach`/`FailedMount` là vấn đề attach/mount topology, **không** phải dấu hiệu thiếu `fsGroup`.

### 5.4. `volumeMode: Block` khác filesystem-mounted PVC

PVC có `volumeMode: Block` cấp **raw block device** cho container qua `volumeDevices`; không có directory tree được kubelet mount như Filesystem PVC và không có đường `/data` để `chown -R`.

Khi đó ứng dụng hoặc driver chịu trách nhiệm đọc/ghi block device phù hợp, quyền truy cập device và ràng buộc bảo mật theo runtime. Đừng đưa giải pháp `fsGroupChangePolicy: OnRootMismatch` của filesystem volume áp máy móc cho raw block workload.

### 5.5. SELinux, mount options, rootless runtime và node OS

Một Pod có UID/GID đúng nhưng vẫn không ghi được file do:

- SELinux label không khớp quy tắc access, nhất là khi volume được share/relabel trong một số node OS.
- Mount được driver trả về **read-only** hoặc backend enforced RO.
- Filesystem hết dung lượng/inodes hoặc quota của server.
- User namespace, idmapped mounts hoặc runtime identity mapping làm UID/GID nhìn thấy khác so với host.
- Nền tảng Windows dùng ACL và Windows identity model khác các ví dụ POSIX/Linux.

Bài này tập trung **Linux POSIX filesystem**. Với Windows nodes, không bê `runAsUser`/`fsGroup` của Linux sang áp dụng trực tiếp. Với SELinux/idmapped mounts cần hướng dẫn version-specific của Kubernetes, CSI driver và node OS.

## 6. Tương thích với ứng dụng và image container

### 6.1. Một ứng dụng không chỉ cần “ghi được”

Tùy phần mềm, điều kiện hợp lệ có thể nghiêm ngặt hơn quyền `g+w`:

| Loại ứng dụng | Yêu cầu có thể có | Vì sao cần xác minh? |
|---|---|---|
| Database như PostgreSQL | Data directory cần owner UID phù hợp; mode directory chặt, quá trình init/startup có thể kiểm tra chính xác | `fsGroup` không tự biến UID owner thành UID của database; mở mode quá rộng còn có thể bị ứng dụng từ chối. |
| JVM app | User non-root cần ghi cache, heap dump, temp files, logs tại các path cụ thể | `readOnlyRootFilesystem` và PVC mount path có thể làm `java.io.tmpdir` hoặc heap dump fail. |
| Web server | Cần đọc content, ghi cache/pid và đôi khi bind cổng | Content thường chỉ cần RO; không cấp RW cho toàn bộ image/root filesystem. |
| Search/index engine | Nhiều file, owner/group, mmap, file locks, disk performance | Thay ownership đệ quy trên index lớn có thể làm Pod startup chậm; còn rủi ro locking/topology. |
| Job xử lý batch | Workspace scratch và output bền vững, nhiều file tạo bởi init/app | Khác UID/GID hoặc `umask` có thể làm bước đọc file sau thất bại. |
| Sidecar upload/backup | Cần quyền đọc file và traverse directory, không nhất thiết được ghi | Dùng supplementary group/RO mount theo nhu cầu, tránh chia sẻ quá mức. |

Không đưa ra một “UID chuẩn Kubernetes” cho mọi ứng dụng. UID thực và đường dẫn dữ liệu cần được lấy từ **image đã kiểm duyệt, tài liệu phần mềm, Helm chart/operator và kết quả `id`/`stat`**.

### 6.2. Image có `USER` và Pod override bằng `runAsUser`

Image Docker/OCI có thể khai báo `USER 1000`, `USER app` hoặc mặc định root. Khi Pod đặt `runAsUser: 10001`, runtime sẽ chạy process với UID 10001 theo cấu hình cho phép. Nhưng image có thể có:

- Thư mục ứng dụng được tạo dưới owner UID 1000 trong Dockerfile.
- Entrypoint tự `chown` volume rồi drop privilege, nên sẽ fail khi bắt đầu ngay dưới UID non-root.
- File cache/log/pid nằm trong path khác mount PVC.
- Cơ chế lookup username/home directory cần một entry trong `/etc/passwd`, trong khi UID ngẫu nhiên không có tên.
- Shell scripts kiểm tra quyền owner cụ thể, không chấp nhận chỉ có group write.

Không đơn giản áp `runAsUser: 10001` lên mọi ứng dụng mà không chạy **startup + readiness + read/write + restart** tests. Nếu image không hỗ trợ random UID, ưu tiên image đã được thiết kế để chạy non-root, không bật privileged để đối phó.

### 6.3. Với database, owner UID có thể quan trọng hơn fsGroup

Ví dụ dữ liệu cũ được tạo bằng UID `999`/GID `999` và thư mục `0700`. Phiên bản image mới chuyển sang UID `10001`:

~~~text
Trước:
  /var/lib/db/data   999:999   0700

Pod mới:
  runAsUser=10001
  runAsGroup=30001
  fsGroup=20001

Kết quả có thể:
  Permission denied / wrong ownership / unsafe permissions
~~~

`fsGroup` có thể giúp khi filesystem và phần mềm chấp nhận **group-based access**; nó không bắt buộc chỉnh UID owner của mọi file để khớp UID mới, và có ứng dụng không chấp nhận group write trên data directory.

Hướng đúng:

1. Đọc tài liệu container image/operator về **UID chính thức** và ownership data directory.
2. Xem PV/PVC và quyền dữ liệu bằng công cụ read-only, không tự sửa data production.
3. Nếu cần chuyển owner UID/GID, lập **migration dữ liệu có backup, dừng writer và rollback**.
4. Chạy thử trên snapshot/clone volume ở staging với dữ liệu giả hoặc được phép.
5. Chỉ rollout version mới sau khi có test khởi động, ghi/đọc, khôi phục và kiểm tra quyền.

### 6.4. `subPath`, thư mục con và mount che nội dung image

Giả sử PVC được mount qua:

~~~yaml
volumeMounts:
  - name: data
    mountPath: /var/lib/app/state
    subPath: state
~~~

`subPath` trỏ vào **thư mục con của PVC**, và thư mục đó có thể có UID/GID/mode khác root directory của volume. Nếu `fsGroupChangePolicy: OnRootMismatch` thấy root của volume đúng quyền nhưng `state` sai, có thể **không sửa đệ quy vào con** trong trường hợp kubelet quản lý.

Ngoài ra, mount một volume lên đường dẫn đã có nội dung trong image thường **che nội dung gốc tại path đó**. Nếu entrypoint đòi một file có sẵn trong image ở `/var/lib/app/state`, sau khi mount PVC trống, file có thể không còn nhìn thấy dù image vẫn chứa nó.

Đánh giá:

- Thư mục con được tạo bởi ai, mode nào?
- App và init container có dùng cùng `subPath` hay hai path khác?
- Backend CSI có hỗ trợ semantics của mount/chown cho path đó không?
- Có cần chuẩn bị folder ở provisioning/migration phase thay vì runtime startup không?

### 6.5. Multi-container: một GID chia sẻ không thay lock semantics

Một Pod có container app UID `10001` và sidecar UID `10002` đều thuộc `fsGroup=20001`. Cả hai có thể đọc/ghi file có group `20001` và mode cho phép, nhưng **không tự có lock, transaction hay atomic write**.

Nếu sidecar đọc file trong khi app ghi, vẫn có thể thấy dữ liệu một phần. Thiết kế ghi file tạm → fsync/rename → reader đọc file hoàn chỉnh (khi filesystem hỗ trợ semantics yêu cầu) và ghi nhận trạng thái đã xử lý.

**Nếu nhiều Pod cùng mount RWX PVC**, rủi ro còn cao hơn: cần phân tách directory/quyền theo workload, locking, concurrent writers, recovery và sự hỗ trợ của filesystem/server. `fsGroup` không giải quyết xung đột ghi.

### 6.6. `readOnlyRootFilesystem` và PVC ghi được

~~~yaml
securityContext:
  readOnlyRootFilesystem: true
  allowPrivilegeEscalation: false
  capabilities:
    drop: ["ALL"]
volumeMounts:
  - name: data
    mountPath: /var/lib/app
    readOnly: false
~~~

Đây là cấu hình hợp lệ về mặt nguyên tắc: filesystem image là read-only, **PVC mount riêng** có thể vẫn được ghi nếu Pod/volume/backend cho phép. App cần path tạm như `/tmp` thì phải có mount thích hợp hoặc sửa cấu hình ứng dụng để không viết vào root filesystem image.

Một lỗi `Read-only file system` có thể đến từ:

- Volume mount được khai báo `readOnly: true`.
- PVC/PV/backend/CSI được mount RO.
- App đang viết vào root filesystem image bị khóa, **không phải PVC**.
- Node/storage đã chuyển filesystem sang read-only vì sự cố I/O.

Không chữa lỗi chỉ bằng thêm `fsGroup` nếu mount thật sự RO.

## 7. Các chiến lược cấp quyền từ an toàn đến rủi ro cao

### 7.1. Ưu tiên đồng nhất identity và group tại nguồn

Một chiến lược thường ổn định:

1. Chọn UID/GID **được phần mềm hỗ trợ** và chuẩn hóa trong image/chart/operator.
2. Dùng `runAsUser`/`runAsGroup` phù hợp và group dùng chung nếu volume cần share.
3. Provision volume/directory theo ownership đúng từ khi tạo, thay vì chown rất nhiều file mỗi lần Pod start.
4. Khi CSI hỗ trợ fsGroup, đặt `fsGroup` và kiểm tra quyền trên tệp thực.
5. Với nhiều Pod/namespace, dùng ACL/volume/directory isolation theo thiết kế multi-tenant.

Một file đúng owner/group từ đầu thường có **chi phí vận hành thấp hơn** việc mỗi Pod thay quyền toàn bộ cây dữ liệu khi khởi động.

### 7.2. Khi nào dùng init container sửa quyền?

Một số ứng dụng cũ yêu cầu data directory có owner UID xác định, mà storage backend và kubelet/CSI **không** tự chuẩn bị đúng quyền. Có thể cân nhắc một init container chuyên sửa ownership **trong môi trường được phép**:

~~~yaml
# CHỈ LÀ TRÍCH ĐOẠN THIẾT KẾ — KHÔNG APPLY TRÊN DATA PRODUCTION.
initContainers:
  - name: prepare-permissions
    image: busybox:1.36
    command: ["sh", "-c", "chown 10001:20001 /data"]
    securityContext:
      runAsUser: 0
      allowPrivilegeEscalation: false
    volumeMounts:
      - name: data
        mountPath: /data
~~~

**Không mặc định khuyến nghị mẫu này.** Nó có thể:

- Bị chặn bởi Pod Security Admission/RBAC/runtime policy.
- Thất bại trên NFS root-squash hoặc backend không hỗ trợ chmod/chown.
- Gây thay đổi ownership không mong muốn cho dữ liệu được share.
- Không xử lý file con nếu chỉ chown root directory.
- Nếu đổi thành `chown -R` trên hàng triệu file, có thể làm startup chậm nhiều phút/giờ và tạo I/O lớn.
- Thay UID/GID cho database có thể vi phạm yêu cầu của app hoặc ảnh hưởng rollback sang image cũ.

Chỉ dùng sau khi có **approval, backup, giới hạn path/dữ liệu, window, validation và rollback**. Không chuyển container app thành root vĩnh viễn chỉ vì một bước khởi tạo quyền.

### 7.3. Vì sao `chown -R` trong `postStart` hoặc liveness hook là ý tưởng xấu?

`postStart` không phải cơ chế migration với transaction/rollback; có thể chạy trong lúc container đã bắt đầu và không bảo đảm thứ tự với entrypoint theo cách bạn kỳ vọng. `livenessProbe` phải quan sát health, **không thay đổi hàng loạt file**.

Nếu cần sửa quyền:

- Tách việc sửa quyền khỏi xử lý request để tránh race với writer.
- Dự trù IOPS/time và interruption behavior.
- Chỉ đổi đúng subtree/UID/GID/mode cần thiết.
- Đảm bảo idempotent: retry sau crash không làm dữ liệu sai.
- Theo dõi tiến độ và có cách xác minh số file còn sai.

### 7.4. `fsGroupChangePolicy: OnRootMismatch` không thay thế quy trình migration

Nếu root directory đã đúng nhưng file bên dưới có các quyền khác nhau:

~~~text
/data          root:20001 2770   (đúng)
/data/a.db     999:999    0600   (sai với UID 10001)
/data/sub/b    999:999    0600   (sai)
~~~

`OnRootMismatch` có thể **bỏ qua việc sửa subtree** vì root đã đúng. Đổi sang `Always` chỉ có ý nghĩa nếu **kubelet thực sự quản lý quyền volume** và chính sách phù hợp; với CSI delegated mounts, trường này không điều khiển phép sửa quyền. Nếu app đòi **UID owner** chứ không chỉ group, việc đổi fsGroup cũng có thể không giải quyết.

Vì vậy, cần đo từng lớp: root dir, file con, process UID/GIDs, driver policy và requirements ứng dụng.

### 7.5. Không dùng `chmod -R 777` hoặc tắt bảo mật làm “fix chung”

Những phản ứng nhanh nguy hiểm:

| Thao tác | Vì sao không nên? | Phương án an toàn hơn |
|---|---|---|
| `chmod -R 777 /data` | Mở quyền cho mọi UID trên volume, dễ lộ/xóa/sửa dữ liệu | Thiết lập owner/group và minimal mode/ACL theo user thực. |
| Chạy container `privileged` | Tăng quyền toàn diện để sửa một lỗi tệp | Dùng non-root và migration có kiểm soát khi bắt buộc. |
| Cho app chạy UID 0 thường xuyên | Giảm rào cản và tăng rủi ro khai thác | Thiết kế image/runtime hỗ trợ UID đúng, cấp volume phù hợp. |
| Bỏ NFS `root_squash` | Giảm bảo vệ share cho nhiều workload | Provision quyền trên server, ánh xạ UID/GID đúng. |
| Chown toàn bộ RWX PVC có nhiều writer | Race, downtime và làm hỏng quyền tenant khác | Ownership strategy theo directory/tenant, migration theo nhóm owner. |
| Sửa `CSIDriver.fsGroupPolicy` cluster-wide tùy ý | Có thể ảnh hưởng tất cả PVC dùng driver | Nhờ platform/CSI owner đánh giá và test version-specific. |
| Tắt SELinux/Pod Security Admission | Mở lỗ hổng vượt xa phạm vi file | Chẩn đoán label/policy và dùng ngoại lệ tối thiểu được duyệt. |

## 8. Thực hành an toàn với PVC: process non-root, fsGroup và dữ liệu còn sau khi thay Pod

### 8.1. Điều kiện và guardrails

**Mục tiêu:** chỉ trong namespace lab, dùng một PVC riêng để chứng minh:

- Process UID khác root vẫn ghi được file **nếu** volume/driver/group permissions phù hợp.
- UID/GID và mode thực phải được quan sát bằng `id`, `ls -ln`, `stat`, không suy từ YAML.
- Pod mới dùng **cùng PVC** có thể đọc file đã tồn tại từ Pod cũ — khác `emptyDir`.
- Nếu storage backend không hỗ trợ fsGroup, lab có thể bị `Permission denied`; đó là một kết quả chẩn đoán cần ghi nhận, **không phải lý do tự chạy chown trên node**.

**Điều kiện:** cluster lab (kind/minikube hoặc môi trường do platform cho phép), một StorageClass hỗ trợ dynamic PVC Filesystem, quyền tạo namespace/PVC/Pod, đủ capacity và image BusyBox có thể pull. Không dùng production PVC, không xem PV/PVC của người khác để thao tác và không chỉnh CSIDriver/StorageClass cluster-scoped.

**Cảnh báo quan trọng:** một số StorageClass có `reclaimPolicy: Delete`. Xóa PVC lab có thể dẫn tới **xóa underlying volume và mọi file trong đó**. Vì vậy tạo PVC **mới riêng cho lab** và chỉ xóa sau khi xác minh đúng claim/storage ownership. Không tái sử dụng claim có dữ liệu có giá trị.

### Bước 1 — Xác nhận context và quyền

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
~~~

Chỉ nếu đúng cluster lab và được cấp quyền:

~~~bash
kubectl create namespace pvc-permissions-lab
kubectl auth can-i create pods -n pvc-permissions-lab
kubectl auth can-i create persistentvolumeclaims -n pvc-permissions-lab
kubectl -n pvc-permissions-lab get resourcequota,limitrange
~~~

Nếu tổ chức cấp sẵn namespace lab, đổi namespace **trong toàn bộ YAML/lệnh** thay vì tự tạo hoặc dùng namespace production. Không xóa ResourceQuota/LimitRange/Pod Security policy để lab chạy được.

### Bước 2 — Xác minh StorageClass được phép dùng

~~~bash
# Chỉ đọc, có thể yêu cầu RBAC cluster-level
kubectl get storageclasses
kubectl get storageclass TEN_STORAGE_CLASS -o yaml
~~~

Thay `TEN_STORAGE_CLASS` bằng class do quản trị viên cho phép. Cần biết:

- CSI provisioner/driver, hỗ trợ PVC Filesystem và `ReadWriteOnce`.
- `volumeBindingMode`: `Immediate` hay `WaitForFirstConsumer`.
- `reclaimPolicy` (Delete/Retain), khả năng snapshot/backup theo tổ chức.
- Node/storage topology và yêu cầu quyền file.

Nếu cluster không có default StorageClass, phải ghi `storageClassName` thật vào PVC. **Không tự tạo/chỉnh StorageClass** chỉ để hoàn thành lab. Nếu `WaitForFirstConsumer`, PVC có thể chưa `Bound` trước khi Pod được scheduler đặt — không coi đó là lỗi nếu Pod chưa xuất hiện.

### Bước 3 — Khai báo PVC mới

Lưu thành `pvc.yaml`:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: demo-data
  namespace: pvc-permissions-lab
spec:
  accessModes:
    - ReadWriteOnce
  volumeMode: Filesystem
  resources:
    requests:
      storage: 256Mi
  # Nếu không có default StorageClass hoặc platform yêu cầu chọn rõ:
  # storageClassName: TEN_STORAGE_CLASS
~~~

Dung lượng `256Mi` chỉ để demo, vẫn có thể gây tiêu tốn/quota theo StorageClass và kích thước tối thiểu của backend (một số cloud provisioner có mức tối thiểu lớn hơn). Không tạo volume trên môi trường tính phí nếu chưa được phép.

~~~bash
kubectl apply --dry-run=server -f pvc.yaml
kubectl apply -f pvc.yaml
kubectl -n pvc-permissions-lab get pvc demo-data -o wide
~~~

Nếu claim Pending do `WaitForFirstConsumer`, tiếp tục tạo Pod ở bước 4; nếu có cảnh báo quota/provisioning, kiểm tra Events trước khi can thiệp.

### Bước 4 — Khai báo Pod non-root dùng PVC

Lưu thành `pod.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: pvc-permission-demo
  namespace: pvc-permissions-lab
  labels:
    app: pvc-permission-demo
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 30001
    fsGroup: 20001
    fsGroupChangePolicy: OnRootMismatch
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command:
        - sh
        - -c
        - |
          set -eu
          echo "process started"
          id
          echo "volume directory:"
          ls -ldn /data
          test -w /data
          sleep 3600
      volumeMounts:
        - name: data
          mountPath: /data
          readOnly: false
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        readOnlyRootFilesystem: true
      resources:
        requests:
          cpu: 20m
          memory: 32Mi
        limits:
          cpu: 100m
          memory: 64Mi
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: demo-data
~~~

Lưu ý:

- Pod dùng **PVC riêng**, không dùng `emptyDir`. Volume có cùng lifecycle với PV/PVC theo chính sách storage, không bị xóa chỉ do xóa Pod.
- UID `10001`, primary GID `30001` và `fsGroup=20001` khác nhau có chủ ý để quan sát tác động nhóm bổ sung.
- `fsGroupChangePolicy: OnRootMismatch` chỉ có ý nghĩa khi backend/kubelet hỗ trợ; lab **không** bảo đảm mọi StorageClass sẽ sửa permission.
- `readOnlyRootFilesystem: true` không cản PVC RW mount nếu driver/access/permission đúng.
- `restartPolicy: Never` giúp tránh vòng lặp restart dài khi command `test -w /data` lỗi; Pod có thể chuyển `Failed` để quan sát thay vì cố ghi dữ liệu không có quyền.
- `sleep 3600` giữ Pod chạy khoảng một giờ cho thực hành; nếu quá thời gian, Pod chuyển `Succeeded`, có thể phải tạo Pod lab mới sau khi xác minh claim vẫn đúng.

### Bước 5 — Triển khai và quan sát filesystem thực

~~~bash
kubectl apply --dry-run=server -f pod.yaml
kubectl apply -f pod.yaml
kubectl -n pvc-permissions-lab get pvc,pods -o wide
kubectl -n pvc-permissions-lab wait --for=condition=Ready \
  pod/pvc-permission-demo --timeout=180s
~~~

Khi Pod Ready:

~~~bash
kubectl -n pvc-permissions-lab exec pvc-permission-demo -c app -- id
kubectl -n pvc-permissions-lab exec pvc-permission-demo -c app -- \
  ls -ldn /data
kubectl -n pvc-permissions-lab exec pvc-permission-demo -c app -- \
  sh -c 'test -w /data && echo "PVC writable for process"'
~~~

**Kết quả kỳ vọng nếu driver hỗ trợ cấu hình:** `id` thể hiện UID 10001, primary GID 30001 và có group 20001 trong tập nhóm. Folder `/data` có permission/ownership cho phép process ghi. Kết quả `ls -ldn` có thể khác theo CSI driver/mount options; không áp đặt phải đúng một chuỗi mode/GID cố định.

Nếu `wait` timeout hoặc Pod không Ready, **không tiếp tục ghi file**. Xem mục 9 về `FailedMount`, root-squash, CSI policy và `Permission denied`.

### Bước 6 — Ghi dữ liệu giả và xác minh UID/GID/mode

~~~bash
# Chỉ trên Pod/volume lab; không có dữ liệu thật.
kubectl -n pvc-permissions-lab exec pvc-permission-demo -c app -- \
  sh -c 'echo "pvc-marker-from-pod-A" > /data/persist-marker.txt'

kubectl -n pvc-permissions-lab exec pvc-permission-demo -c app -- \
  cat /data/persist-marker.txt

kubectl -n pvc-permissions-lab exec pvc-permission-demo -c app -- \
  ls -ln /data/persist-marker.txt

kubectl -n pvc-permissions-lab get pod pvc-permission-demo \
  -o jsonpath='{.metadata.uid}{"\n"}'
~~~

**Đừng chỉ chụp kết quả thành công từ `kubectl apply`.** Câu trả lời quan trọng là process non-root có **thực sự tạo file, mở và đọc lại** trên mount hay không; uid/gid/mode của file mới là gì?

### Bước 7 — Xóa đúng Pod lab, tạo lại với **cùng PVC**

Trước khi xóa, xác minh context, Pod và PVC:

~~~bash
kubectl config current-context
kubectl -n pvc-permissions-lab get pod pvc-permission-demo -o wide
kubectl -n pvc-permissions-lab get pvc demo-data
~~~

Chỉ nếu đây là Pod và PVC **do bạn tạo riêng cho lab**:

~~~bash
kubectl -n pvc-permissions-lab delete pod pvc-permission-demo --wait=true
kubectl apply -f pod.yaml
kubectl -n pvc-permissions-lab wait --for=condition=Ready \
  pod/pvc-permission-demo --timeout=180s
~~~

Đọc lại:

~~~bash
kubectl -n pvc-permissions-lab get pod pvc-permission-demo \
  -o jsonpath='{.metadata.uid}{"\n"}'

kubectl -n pvc-permissions-lab exec pvc-permission-demo -c app -- \
  cat /data/persist-marker.txt
~~~

**Kỳ vọng:** Pod có UID mới nhưng file vẫn chứa `pvc-marker-from-pod-A`, vì dữ liệu gắn với **PVC/PV**, không chỉ với Pod UID. Đây là điều kiện thực hành khi storage backend được provision/mount thành công và dữ liệu không bị xóa bởi một tác nhân khác; không có nghĩa PVC miễn nhiễm xóa nhầm hoặc backend failure.

Với StorageClass `WaitForFirstConsumer`/topology và CSI attach/detach, Pod mới có thể mất thêm thời gian để mount volume. Không force-delete node/volume attachment chỉ để giảm thời gian chờ.

### Bước 8 — Quan sát policy/driver nếu được cấp quyền

~~~bash
kubectl -n pvc-permissions-lab describe pvc demo-data
kubectl -n pvc-permissions-lab describe pod pvc-permission-demo
kubectl -n pvc-permissions-lab get events --sort-by=.lastTimestamp

# Lệnh cluster-scoped sau cần RBAC thích hợp, không bắt buộc trong lab
kubectl get csidrivers
kubectl get storageclasses
~~~

Ghi lại:

| Câu hỏi | Dữ liệu cần ghi |
|---|---|
| Process UID/GID | `id` và supplementary groups từ container |
| Directory owner/mode | `ls -ldn /data` |
| File owner/mode sau khi ghi | `ls -ln /data/persist-marker.txt` |
| PVC phase/storageClass/volumeName | `get pvc -o wide`, `describe pvc` |
| Pod UID trước/sau recreate | Hai kết quả `metadata.uid` |
| Kết quả ghi/đọc sau recreate | Nội dung marker |
| Driver có quản lý fsGroup được không? | Driver docs, Events, `CSIDriver.fsGroupPolicy` nếu có quyền |

**Không gọi lab thành công nếu chỉ thấy UID mới**. Cần file cũ được đọc từ PVC mới mount, và không có lệnh init/startup đã vô tình tạo lại file marker.

### Bước 9 — Dọn dẹp có kiểm soát

~~~bash
kubectl config current-context
kubectl -n pvc-permissions-lab get pods,pvc
kubectl -n pvc-permissions-lab get events --sort-by=.lastTimestamp
~~~

Chỉ khi namespace do bạn tạo riêng, **không chứa tài nguyên/dữ liệu của người khác**, đã hiểu `reclaimPolicy` và đồng ý **xóa sạch dữ liệu giả trên PVC**:

~~~bash
kubectl delete namespace pvc-permissions-lab
~~~

**Xóa namespace có thể xóa PVC và dẫn đến xóa PV/backend volume tùy reclaim policy.** Nếu cluster dùng `Retain`, PV/backend có thể còn và phải được platform admin xử lý theo chính sách dữ liệu; không tự xóa PV cluster-scoped hoặc filesystem backend. Nếu namespace được cấp có workload chung, chỉ xóa **đúng Pod/PVC lab** theo quy trình và quyền, tuyệt đối không xóa cả namespace.

### 8.2. Bảng kết quả mong đợi

| Thời điểm | Pod UID | PVC | File `persist-marker.txt` |
|---|---|---|---|
| Sau khi apply đầu tiên | A | `demo-data` | Chưa có |
| Sau khi ghi marker | A | `demo-data` | Có |
| Xóa Pod, PVC vẫn tồn tại | Pod A không còn | `demo-data` còn | Được giữ ở backend theo PVC |
| Tạo Pod mới | B (khác A) | `demo-data` | **Có thể đọc lại** nếu volume mount thành công |

Nếu **quyền filesystem** của Pod mới khác Pod cũ và application không đọc được file, cần xử lý ownership/UID/GID và driver policy — đó là chính chủ đề bài học, **không** phải bằng chứng PVC dữ liệu biến mất.

## 9. Runbook xử lý `Permission denied` và lỗi mount

### 9.1. Luồng chẩn đoán theo đúng tầng

~~~mermaid
flowchart TD
    A["Pod có lỗi ghi file / startup"]
    B{"PVC đã Bound?"}
    C["Kiểm tra StorageClass,<br/>provisioning, quota, WaitForFirstConsumer"]
    D{"Pod có node và<br/>volume mounted?"}
    E["Xem FailedMount / Multi-Attach,<br/>CSI/node/storage events"]
    F{"Filesystem có RW<br/>và còn capacity?"}
    G["Kiểm tra mount options,<br/>server RO, disk full, inode"]
    H{"Process UID/GIDs có<br/>quyền truy cập?"}
    I["id, ls -ldn, stat, ACL,<br/>directory parents, fsGroup policy"]
    J{"App có yêu cầu owner<br/>hoặc mode đặc biệt?"}
    K["Kiểm tra image/operator<br/>và migration thiết kế"]
    L["Tập trung log app,<br/>readiness và dữ liệu"]
    A --> B
    B -->|"Không"| C
    B -->|"Có"| D
    D -->|"Không"| E
    D -->|"Có"| F
    F -->|"Không"| G
    F -->|"Có"| H
    H -->|"Không"| I
    H -->|"Có"| J
    J -->|"Có"| K
    J -->|"Không"| L
~~~

Điểm quan trọng nhất: **Không bắt đầu bằng `chmod/chown`**. Lỗi Pod `Pending` do thiếu node/volume topology khác lỗi app đang Running nhưng không tạo file được.

### 9.2. Lệnh chỉ đọc từ Kubernetes API

~~~bash
kubectl config current-context
kubectl -n TEN_NAMESPACE get pods,pvc -o wide
kubectl -n TEN_NAMESPACE describe pod TEN_POD
kubectl -n TEN_NAMESPACE describe pvc TEN_PVC
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp

# Nếu Pod thuộc StatefulSet/Deployment, xem controller và template live
kubectl -n TEN_NAMESPACE get statefulsets,deployments
~~~

Thay tên bằng đối tượng **được phép** điều tra. Không tự xem PV/CSIDriver của namespace/tenant khác, không in Secrets hoặc credential vào ticket.

Nếu được cấp quyền phù hợp:

~~~bash
kubectl get pv
kubectl get storageclasses
kubectl get csidrivers
kubectl describe node TEN_NODE
~~~

Đọc xem Event nói **volume chưa provision được**, **volume attach conflict**, **filesystem mount lỗi** hay **process permission lỗi**. Mỗi nhóm cần giải pháp khác nhau.

### 9.3. Lệnh kiểm tra process và file trong container

Chỉ thực hiện khi Pod đã Running, có shell/công cụ và RBAC `pods/exec`:

~~~bash
kubectl -n TEN_NAMESPACE exec TEN_POD -c TEN_CONTAINER -- id
kubectl -n TEN_NAMESPACE exec TEN_POD -c TEN_CONTAINER -- \
  ls -ldn /DUONG_DAN_MOUNT
kubectl -n TEN_NAMESPACE exec TEN_POD -c TEN_CONTAINER -- \
  ls -ln /DUONG_DAN_MOUNT
kubectl -n TEN_NAMESPACE exec TEN_POD -c TEN_CONTAINER -- \
  df -h /DUONG_DAN_MOUNT
~~~

Nếu image có `stat`:

~~~bash
kubectl -n TEN_NAMESPACE exec TEN_POD -c TEN_CONTAINER -- \
  stat -c '%u:%g %a %n' /DUONG_DAN_MOUNT
~~~

Nếu container không có shell/`id`/`ls`, dùng **quan sát image build metadata hoặc ephemeral debug container theo quy trình cho phép**. Debug container khác có thể không mang **cùng UID/GIDs/securityContext** như app: kết quả test quyền từ container debug **không tự đại diện quyền của ứng dụng**. Không cài package hay đưa privileged container vào production chỉ để xem mode.

### 9.4. Phân biệt lỗi theo thông báo

| Triệu chứng | Tầng có khả năng liên quan | Kiểm tra trước |
|---|---|---|
| PVC `Pending` | StorageClass/provisioner/quota/`WaitForFirstConsumer` | PVC Events, StorageClass và Pod scheduling. |
| Pod `Pending` với `FailedScheduling` | Node volume topology, CPU/memory, taints/affinity | Scheduler Events, PV node affinity và capacity. |
| `FailedAttachVolume` / `Multi-Attach` | Volume attach/access mode hoặc stale attachment | Pod/node đang dùng volume, driver và node health. |
| `FailedMount` trong `ContainerCreating` | CSI mount, filesystem type, permission setup, backend hoặc SELinux | Events, CSI/node logs theo quyền; đừng bắt đầu sửa file trong app. |
| `Operation not permitted` khi chown | Root-squash/ACL, không có capability hoặc filesystem không hỗ trợ | NFS export, driver fsGroup policy, UID người thực hiện. |
| `Permission denied` khi tạo file | UID/GID, mode directory, ACL, SELinux hoặc server policy | `id`, `ls -ldn`, parent directories, mount/backend. |
| `Read-only file system` | RO mount hoặc root filesystem image RO | `volumeMounts.readOnly`, backend/StorageClass và path đang ghi. |
| `No space left on device` | Hết byte/inode hoặc quota server | `df -h`, `df -i` khi có; PVC capacity/backend quota. |
| `CrashLoopBackOff` sau image upgrade | App đòi owner/mode mới, entrypoint chown thất bại | App logs/`--previous`, image UID và data dir. |
| Pod startup rất chậm, đứng ở mount | Recursive ownership trên PVC lớn, CSI mount latency | Events, kubelet/CSI metrics, `fsGroupChangePolicy`, file count. |
| Chỉ vài file con không mở được | Root folder đúng nhưng subtree UID/GID/mode sai | `OnRootMismatch`, restore/migration history, app-specific subpaths. |
| Quyền file “đổi qua lại” giữa hai replicas | Nhiều process/Pod dùng RWX cùng dữ liệu với UID/GID khác | App identity, shared directory policy và concurrent writer design. |

### 9.5. Lỗi startup chậm do recursive ownership

Triệu chứng: Pod chờ lâu ở `ContainerCreating` hoặc mount setup sau khi thêm `fsGroup` vào một volume có rất nhiều file.

Hướng kiểm tra:

1. Xác định Pod mới có yêu cầu fsGroup khác so với quyền hiện tại của volume không.
2. Kiểm tra `fsGroupChangePolicy`; với kubelet-managed volume, `OnRootMismatch` có thể giảm work khi root đã phù hợp.
3. Kiểm tra driver có `VOLUME_MOUNT_GROUP` delegation không; nếu có, thay `fsGroupChangePolicy` sẽ không làm kubelet chown nhanh hơn.
4. Xem dữ liệu bên trong có UID/GID/mode không nhất quán không; `OnRootMismatch` có thể bỏ sót file con.
5. Kiểm tra kích thước/số file/inodes và thời gian backend mount thực.
6. Nếu cần migration, thiết kế bước sửa ownership **riêng**, theo volume clone/snapshot và maintenance window, không ẩn trong mỗi Pod startup.

Tuyệt đối không cố tình tạo một đợt rollout đồng thời trên hàng loạt PVC lớn chỉ để đo hiệu năng chown trên production.

### 9.6. Khi `fsGroup` không có tác dụng như mong đợi

Kiểm tra theo thứ tự:

1. `fsGroup` đã được đặt ở **Pod-level `spec.securityContext`** chứ không phải container-level chưa?
2. Process thật có supplementary group mong đợi không (`id -G`)?
3. Root directory và file con có group/mode/ACL cần thiết không?
4. PVC `volumeMode: Filesystem`, volume mount có RW không?
5. StorageClass/PV dùng CSI driver nào? `CSIDriver.fsGroupPolicy` là gì?
6. Driver có sử dụng `VOLUME_MOUNT_GROUP` delegation không? Chính sách đổi quyền thuộc ai?
7. Volume là NFS/SMB/remote share có mapping UID/GID hoặc root-squash không?
8. Có SELinux labels, AppArmor, user namespace/idmapped mounts hoặc server ACL ảnh hưởng không?
9. Ứng dụng có kiểm tra **owner UID** thay vì chấp nhận group permissions không?
10. Có nhiều Pod/containers cùng thay group/permission của RWX volume không?

Đừng sửa cùng lúc `runAsUser`, `fsGroup`, `runAsGroup`, mount paths và StorageClass: sẽ khó xác định nguyên nhân và tăng rủi ro dữ liệu.

### 9.7. Nếu dữ liệu cần bảo toàn nhưng không thể mount để đọc

Với PVC có dữ liệu quan trọng, ưu tiên:

- **Dừng thao tác ghi mới** theo runbook ứng dụng nếu an toàn; tránh hai writer trong lúc storage không ổn định.
- Xác nhận PV/PVC binding, reclaim policy, backend volume ID và snapshot/backup status.
- Dùng platform/storage operator xử lý attach/permission, **không** force-delete PV hoặc sửa metadata quan trọng tùy tiện.
- Nếu phải đổi image/UID, dựng môi trường restore/clone và xác minh dữ liệu trước.
- Chỉ tiếp tục rollout khi ứng dụng và storage owner chấp thuận.

PVC `Bound` có nghĩa API biết mối liên kết claim-volume; **không bảo đảm dữ liệu đã được mount đúng quyền hoặc application recover thành công**.

## 10. Kế hoạch thay đổi quyền an toàn cho workload đang có dữ liệu

### 10.1. Tách hai bài toán

**Bài toán A — dữ liệu mới:** ứng dụng mới tạo volume hoặc dùng PVC rỗng. Tốt nhất chuẩn hóa UID/GID, mode, `fsGroup` và provisioning ngay từ đầu.

**Bài toán B — dữ liệu hiện có:** PVC đã chứa file do image/UID cũ tạo. Đây là một **data migration** có rủi ro, dù thay đổi mong muốn chỉ là vài trường YAML.

Không được đánh đồng A và B khi thiết kế Deployment/StatefulSet rollout.

### 10.2. Runbook migration ownership có kiểm soát

| Giai đoạn | Thao tác | Tiêu chí qua cổng |
|---|---|---|
| **Inventory** | Xác định claim, PV, storage backend, UID/GID cũ/mới, số file, ACL, app owner | Biết rõ mọi mount/writer và dependency. |
| **Backup** | Snapshot/backup theo cơ chế được hỗ trợ; diễn tập restore | Có bản khôi phục **đọc được**, không chỉ một job “đã chạy”. |
| **Staging** | Restore/clone volume sang lab, thử quyền và startup app mới | Ghi/đọc/khôi phục qua restart đạt, không mất dữ liệu. |
| **Plan** | Chọn giữa provision group ngay từ nguồn, fsGroup/CSI, ACL server hoặc migration offline | Không làm trái driver/security policy và requirements ứng dụng. |
| **Quiesce** | Ngừng writer đúng cơ chế ứng dụng; với DB cần quiesce/failover hợp lệ | Không còn ghi đồng thời vào thư mục sẽ đổi quyền. |
| **Migrate** | Thay đúng owner/group/mode/path theo runbook đã duyệt | Có logging, kiểm chứng và có thể tiếp tục khi gián đoạn. |
| **Validate** | Thử app dưới UID mới, read/write, ownership, readiness và dữ liệu | So sánh data integrity và SLO/latency. |
| **Cutover** | Rollout có thứ tự, giám sát, canary nếu ứng dụng cho phép | Không có Permission denied, 5xx hoặc health regression. |
| **Rollback/closure** | Quay về image/UID/data snapshot theo kế hoạch, hoặc đóng migration | Không để trạng thái dữ liệu chỉ dùng được với cả hai phiên bản không tương thích. |

**Rủi ro rollback:** nếu dữ liệu được chown cho UID mới, quay lại image cũ dùng UID khác có thể cũng bị `Permission denied`. Vì vậy rollback phải bao gồm **kế hoạch ownership + schema/data compatibility**, không chỉ `kubectl rollout undo`.

### 10.3. Giảm số Pod bị ảnh hưởng khi đổi `securityContext`

Trong Deployment:

- Thay Pod template có thể kích hoạt RollingUpdate tạo Pod mới với securityContext mới.
- Với **PVC RWO**, cần hiểu khả năng Pod cũ và mới cùng node/mount, attach/detach ở node khác; không mặc định hai replica có thể đồng thời ghi một volume.
- Với database StatefulSet, các ordinal/PVC có danh tính ổn định nhưng đổi UID/GID/permissions vẫn có thể làm Pod không thể Ready.
- `maxSurge`/`maxUnavailable` và PodDisruptionBudget không thay thế database failover/quorum/backup.
- Nếu CSI mount thay quyền quá lâu, rollout có thể chậm; cần đặt timeout/alerts thực tế thay vì xóa Pod liên tục.

Chỉ rollout sau khi đã xác minh **một Pod canary hoặc volume clone** phù hợp, và có kế hoạch kiểm tra từng PVC/ordinal khi là workload stateful.

### 10.4. Ghi nhận cấu hình trong nguồn khai báo

Những thông số cần quản lý bằng GitOps/Helm/operator (theo công cụ tổ chức đã chọn):

~~~text
Application image/version
RunAsUser / RunAsGroup / fsGroup / supplementalGroupsPolicy
PVC name, StorageClass, volumeMode, accessModes, mount path/subPath
CSI driver/version/fsGroup behavior (platform-owned)
Required directory/file UID:GID:mode and ACL
Allowed init/migration steps and change approvals
Backup/restore plan, rollback path and testing evidence
~~~

Không sửa `securityContext` bằng `kubectl edit` trực tiếp trên production rồi bỏ qua source-of-truth; một controller GitOps có thể reconcile ngược và gây vòng lặp.

## 11. Bảo mật và nhiều tenant: quyền nhóm là ranh giới truy cập thật

### 11.1. GID dùng chung quá rộng có thể lộ dữ liệu

Giả sử hai ứng dụng khác nhau cùng nhận `fsGroup: 20001` và được mount một RWX PVC có thư mục mode `0770`. Nếu cả hai process có group `20001` và đường dẫn có quyền phù hợp, chúng có thể xem hoặc sửa dữ liệu lẫn nhau dù namespace Kubernetes khác nhau.

**Namespace/RBAC không tự tạo ranh giới bảo vệ file bên trong một backend storage đã được chia sẻ.** Cần:

- Chia PVC/directory theo workload/tenant đúng trust domain.
- Cấp GID/ACL tối thiểu; tránh một GID chung toàn cluster cho mọi app.
- Giới hạn quyền tạo/patch workload và PVC mount theo admission/RBAC.
- Không cho container không tin cậy mount cùng dữ liệu nhạy cảm.
- Kiểm tra encryption at rest, storage credentials/identity và backup access theo chính sách.

`fsGroup` là một phần của **Linux access control**, không chỉ là mẹo sửa lỗi startup.

### 11.2. Supplementary groups từ image có thể mở rộng quyền ngầm

Một image có `/etc/group` cho user `app` tham gia nhóm ngoài dự kiến. Nếu Pod dùng `supplementalGroupsPolicy: Merge` (mặc định), nhóm ấy có thể xuất hiện trong process runtime.

Trong môi trường có dữ liệu nhạy cảm:

- Xác minh `id -G` và `status.containerStatuses[].user.linux` (nếu có).
- Kiểm tra Group IDs có khớp quyền storage được cấp.
- Xem xét `supplementalGroupsPolicy: Strict` khi cluster và runtime hỗ trợ, đã test ứng dụng không cần nhóm ngầm.
- Không gán `fsGroup: 0` chỉ để ghi dễ hơn; dùng root group rộng có thể tăng phạm vi truy cập đến những file khác có group 0.

**Strict không sửa ownership PVC**, nó chỉ giới hạn supplementary groups của process. Nếu ứng dụng cần GID để truy cập volume, khai báo chính xác GID đó qua `fsGroup`/`supplementalGroups` và chuẩn hóa permission ở backend.

### 11.3. Pod Security và init container đặc quyền

Pod Security Standards mức Restricted thường yêu cầu process non-root, hạn chế privilege escalation, capabilities và các cấu hình nhạy cảm. Một init container `runAsUser: 0` để `chown` có thể bị **admission từ chối**.

Không đổi namespace Pod Security labels, cấp `privileged` hoặc tắt admission chỉ để cho phép một thao tác quản trị file vốn nên được xử lý ở provisioning/migration stage. Nếu cần quyền ở backend, phối hợp storage operator và dùng quy trình riêng, audit được.

### 11.4. Không đặt mặc định `0777` cho thư mục dữ liệu chung

Một số deployment scripts chứa:

~~~bash
# ANTI-PATTERN — không chạy trên dữ liệu thật
chmod -R 777 /data
~~~

Điều này tạo quyền ghi cho **mọi UID** có thể truy cập dữ liệu qua mount. Với PVC dùng chung, đó có thể là lỗi bảo mật nghiêm trọng. Thay bằng:

- Đúng UID owner và GID của app/nhóm được phép.
- Mode directory phù hợp (ví dụ `0770`, `02770` khi cần setgid), mode file đúng yêu cầu.
- POSIX ACL hoặc storage server ACL nếu cần nhiều nhóm với quyền khác nhau.
- Mount `readOnly: true` với workload chỉ cần đọc.
- Test cả đọc, ghi, xóa, tạo thư mục và recovery dưới UID thật.

**Đừng tự thực hiện `chmod`/`chown` trên PV production chỉ dựa trên ví dụ các mode trong bài.** Cần kiến trúc dữ liệu/ACL phù hợp với ứng dụng và backend.

### 11.5. Sự thay đổi ownership có thể là thay đổi dữ liệu

Nhiều hệ thống backup, audit, file integrity hoặc storage snapshot theo dõi metadata inode (UID/GID/mode/ctime). Một lệnh thay đổi quyền hàng loạt không đổi nội dung file nhưng vẫn có thể:

- Kích hoạt backup/diff/incremental scan lớn.
- Thay đổi audit và access semantics.
- Tạo I/O metadata đáng kể hoặc lock contention.
- Khi rollback UID, khiến image cũ không còn đọc/ghi được.

Vì thế **permission migration** cần được đối xử như một thay đổi có ảnh hưởng dữ liệu, được review và thử nghiệm, không phải “cấu hình Kubernetes thuần túy”.

## 12. Checklist đưa ứng dụng dùng PVC vào vận hành

### 12.1. Trước triển khai

- [ ] Xác định đúng context, namespace, workload owner và nguồn manifest/GitOps.
- [ ] Xác định loại dữ liệu, RPO/RTO, backup/restore và backend volume lifecycle.
- [ ] Đã kiểm tra `StorageClass`, provisioner/CSI driver, `volumeMode`, `accessModes`, `reclaimPolicy` và topology.
- [ ] Image/container hỗ trợ chạy UID nào, primary GID nào? Có yêu cầu owner UID cụ thể không?
- [ ] Đã xem directory/file owner, group, mode và ACL trên **dữ liệu thực hoặc bản clone**.
- [ ] Đã phân biệt lỗi UID/GID với lỗi mount RO, server ACL, SELinux và capacity.
- [ ] Đã xác minh `fsGroup`/`fsGroupPolicy`/`VOLUME_MOUNT_GROUP` của driver đang dùng.
- [ ] Nếu dùng `supplementalGroupsPolicy: Strict`, node/runtime support đã được xác nhận.

### 12.2. Khi cấu hình

- [ ] `runAsUser`, `runAsGroup`, `fsGroup` và `supplementalGroups` được đặt theo user/group cần thiết.
- [ ] `fsGroup` nằm ở **Pod-level**, không đặt nhầm container-level.
- [ ] Chỉ dùng `fsGroupChangePolicy: OnRootMismatch` sau khi hiểu root-directory check và hỗ trợ của volume.
- [ ] Không giả định `fsGroupChangePolicy` điều khiển mọi CSI delegated mount.
- [ ] Tránh `chmod -R 777`, root/privileged và việc tắt security policy để sửa lỗi permission.
- [ ] `mountPath`/`subPath` không che file ứng dụng, và mọi directory cha cho phép traverse.
- [ ] `readOnlyRootFilesystem` và PVC `readOnly` được thiết lập đúng nhu cầu.
- [ ] Không cho nhiều writer vào một PVC RWO/RWX nếu ứng dụng không được thiết kế cho concurrency.
- [ ] Có resources requests/limits và health probes phù hợp, không dùng liveness probe để sửa quyền.

### 12.3. Khi migrate/upgrade

- [ ] Có backup hoặc snapshot khả dụng và đã diễn tập restore.
- [ ] Đã test với dữ liệu clone dưới UID/GID mới; không chỉ test PVC trống.
- [ ] Đã đo startup/mount latency với số lượng file gần thực tế.
- [ ] Nếu cần chown/migrate, có bước dừng writer và giới hạn path, thời gian, IOPS.
- [ ] Đã đánh giá rollback **cả dữ liệu owner/mode**, không chỉ phiên bản Deployment.
- [ ] Với StatefulSet/database, đã xét PVC ordinal, quorum, failover, leader/replica và storage topology.
- [ ] Đã xác nhận Pod mới có thể đọc/ghi trên volume mount dưới identity thật.

### 12.4. Khi xử lý sự cố

- [ ] Phân biệt `PVC Pending`/`FailedMount`/`Multi-Attach` với `Permission denied` của process.
- [ ] Lưu `metadata.uid`, `spec.nodeName`, Events, container log và trạng thái PVC.
- [ ] Kiểm tra `id`, `ls -ldn`, `stat`, mount readOnly, ACL và filesystem server policy.
- [ ] Không suy rằng mode ở root directory đại diện mọi file con.
- [ ] Không thao tác xóa PV/PVC hoặc chỉnh trực tiếp backend volume khi chưa xác minh ownership.
- [ ] Escalate cho CSI/storage owner khi lỗi thuộc provisioner, mount options, NFS/SMB hay driver policy.
- [ ] Ghi lại nguyên nhân, thay đổi và test regression để Pod sau rollout không gặp lại lỗi.

## 13. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “`runAsUser: 10001` sẽ chown PVC sang UID 10001.” | Chỉ chọn UID process; không tự thay owner file. |
| “`runAsGroup` và `fsGroup` là một.” | `runAsGroup` chọn primary GID; `fsGroup` còn tham gia supplementary group và volume ownership khi được hỗ trợ. |
| “Cứ đặt `fsGroup` là mọi storage đều ghi được.” | Phụ thuộc CSI/volume type, driver delegation, ACL, NFS/server policy và yêu cầu ứng dụng. |
| “`fsGroupChangePolicy: Always` luôn chạy `chown -R`.” | Chỉ trên volume/kubelet path hỗ trợ; không điều khiển CSI delegated mount. |
| “`OnRootMismatch` đã kiểm tra mọi file con.” | Nó quyết định qua root directory; subtree có thể vẫn sai quyền. |
| “`CSIDriver.fsGroupPolicy: None` chỉ ảnh hưởng một Pod.” | Đây là policy của driver cluster-scoped, ảnh hưởng volumes liên quan. |
| “Nếu root container không chown được NFS thì phải tắt root-squash.” | Root-squash có thể là bảo vệ đúng; dùng server-side UID/GID/ACL và provisioning phù hợp. |
| “PVC RWO nghĩa là đúng một Pod được mount.” | RWO là quy tắc node attachment; dùng RWOP khi yêu cầu single Pod và backend hỗ trợ. |
| “PVC Bound nghĩa ứng dụng chắc chắn có quyền ghi.” | Bound chỉ thể hiện binding claim-volume, không chứng minh mount hay DAC/ACL. |
| “`Read-only file system` có thể sửa bằng tăng `fsGroup`.” | Mount/backend RO không biến thành RW nhờ fsGroup. |
| “Mount raw block PVC rồi `chown` thư mục.” | `volumeMode: Block` không cung cấp filesystem directory như PVC Filesystem. |
| “Một UID phù hợp mọi image.” | Image/entrypoint/database có thể đòi UID/mode nhất định. |
| “`runAsNonRoot` là một chính sách cấp quyền storage.” | Nó cấm root theo semantics runtime, không tự cấp DAC trên volume. |
| “Thay storage permission không ảnh hưởng rollback.” | Image UID cũ có thể không còn đọc dữ liệu sau permission migration. |
| “`chmod 777` là giải pháp tương thích an toàn.” | Có thể mở quyền cho user/tenant không tin cậy, làm lộ hoặc hỏng dữ liệu. |
| “Read-only root filesystem nghĩa mọi PVC đều RO.” | Root filesystem của image và các volume mounts là các đối tượng khác nhau. |
| “Supplementary groups trong process chỉ đến từ Pod YAML.” | Group membership trong image có thể được gộp theo `Merge`; xem `Strict` khi được hỗ trợ. |
| “`fsGroup` tự giải quyết concurrent writes trên RWX PVC.” | Quyền truy cập không thay locking, transaction và consistency. |
| “Debug container có thể xác nhận chính xác quyền của app.” | Debug container có thể dùng UID/GID khác; phải đối chiếu identity app thật. |
| “Pod mới cùng PVC chắc chắn dữ liệu an toàn mãi.” | PVC phụ thuộc reclaim policy, storage backend, backup, lỗi dữ liệu và quyền. |

## 14. Câu hỏi tự kiểm tra

1. Process UID `10001`, GID `30001` có thể ghi vào directory owner `0:20001` mode `0770` khi supplementary groups chứa `20001` không? Vì sao?
2. Process UID `10001` có `fsGroup: 20001` nhưng directory mode `0700` owner UID 999. Khi nào vẫn `Permission denied`?
3. `runAsUser`, `runAsGroup` và `fsGroup` khác nhau ở quyền process và quyền dữ liệu như thế nào?
4. `fsGroup` phải đặt ở Pod-level hay container-level `securityContext`?
5. Khi nào `fsGroupChangePolicy: OnRootMismatch` cải thiện thời gian mount PVC lớn và khi nào nó bỏ sót file con sai quyền?
6. Tại sao khi CSI driver hỗ trợ `VOLUME_MOUNT_GROUP`, thay `fsGroupChangePolicy` có thể không làm kết quả khác đi?
7. `CSIDriver.spec.fsGroupPolicy` với `None` khác `File` và `ReadWriteOnceWithFSType` thế nào?
8. Vì sao root init container vẫn có thể không `chown` được volume NFS?
9. RWO và RWOP khác nhau gì về số Pod/node được phép mount?
10. `volumeMode: Block` có thể dùng cùng quy trình chmod/chown directory như Filesystem PVC không?
11. Khi app báo `Permission denied`, vì sao cần kiểm tra quyền traverse trên thư mục cha?
12. Vì sao file có mode `0660` vẫn có thể không ghi được nếu mount/backend ở chế độ read-only?
13. Một PostgreSQL data directory yêu cầu owner UID chính xác. `fsGroup` có luôn thay được bước migration UID không?
14. Điều gì có thể xảy ra nếu image mới chuyển UID nhưng dùng cùng PVC cũ chứa file `0600`?
15. Khi nhiều Pod dùng RWX PVC chung, group write có ngăn race condition, file corruption hay transaction lỗi không?
16. `supplementalGroupsPolicy: Strict` khác `Merge` ở nguồn supplementary groups nào?
17. Vì sao `readOnlyRootFilesystem: true` vẫn có thể đi kèm PVC mounted RW?
18. Trong lab, vì sao phải kiểm tra **nội dung file từ Pod cũ** sau khi recreate Pod, chứ không chỉ kiểm tra PVC `Bound`?
19. StorageClass có `reclaimPolicy: Delete` làm việc xóa PVC lab tiềm ẩn tác động gì?
20. Nếu Pod `Pending` vì `Multi-Attach`, tại sao việc tăng `fsGroup` không giải quyết được?
21. Một Pod stuck `ContainerCreating` sau khi chuyển fsGroup trên PVC có hàng triệu file: bạn sẽ kiểm tra những gì trước khi thay quyền hàng loạt?
22. Vì sao phép `chown -R` đang chạy trên RWX volume nhiều writer có thể gây rủi ro dữ liệu?
23. Một rollout đổi owner UID cần kế hoạch rollback nào ngoài việc đổi lại image tag?
24. Với SELinux hoặc ACL của storage server, vì sao `ls -l` hiển thị `0770` chưa đủ kết luận process được phép ghi?

## 15. Nguồn tham khảo và giới hạn theo phiên bản

Các nguồn chính thức của Kubernetes để kiểm tra trước khi cấu hình với một phiên bản cluster/CSI driver cụ thể:

1. [Kubernetes — Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): `runAsUser`, `runAsGroup`, `fsGroup`, `fsGroupChangePolicy`, CSI delegated ownership và `supplementalGroupsPolicy`.
2. [Kubernetes — CSIDriver API](https://kubernetes.io/docs/reference/kubernetes-api/storage/csi-driver-v1/): `fsGroupPolicy` và các chính sách liên quan driver.
3. [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PV/PVC, binding, access modes và reclaim policy.
4. [Kubernetes — Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/): provisioner, `reclaimPolicy`, `volumeBindingMode` và dynamic provisioning.
5. [Kubernetes — CSI Drivers](https://kubernetes.io/docs/concepts/storage/csi/): khả năng của driver, vòng đời mount/attach và tích hợp hệ thống lưu trữ.
6. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): các ranh giới non-root, privileged, capabilities và security context.
7. [Kubernetes v1.35 — Fine-grained Supplemental Groups Control GA](https://kubernetes.io/blog/2025/12/23/kubernetes-v1-35-fine-grained-supplementalgroups-control-ga/): `supplementalGroupsPolicy` và quyền nhóm ngầm.
8. [Kubernetes — StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/): identity và PVC của workload stateful qua Pod recreation.

Các ví dụ trong bài sử dụng **Linux/POSIX semantics**; NFSv4, SMB, Windows, SELinux, user namespace, CSI delegated mount và storage server ACL có thể cần hướng dẫn khác. Kết quả thực tế phụ thuộc Kubernetes/CSI driver/container runtime/node OS phiên bản đang chạy. **Không có một `fsGroup` hoặc `chmod` duy nhất tương thích và an toàn cho mọi backend.**

**Ghi nhớ:** `runAsUser`/`runAsGroup` định danh process, `fsGroup` bổ sung GID và có thể tham gia thiết lập quyền trên volume **khi backend hỗ trợ**; `fsGroupChangePolicy` chỉ tối ưu đường xử lý quyền của kubelet phù hợp, không điều khiển mọi CSI driver. Muốn PVC hoạt động ổn định, hãy xác minh **UID/GID/mode/ACL, root/subPath permissions, StorageClass/CSIDriver, ứng dụng đòi owner nào và thao tác đọc/ghi thật**. Với dữ liệu có giá trị, mọi thay đổi quyền cần **backup, kiểm thử trên bản clone, dừng writer và rollback dữ liệu**, không chỉ sửa Pod YAML rồi chờ hết lỗi.
