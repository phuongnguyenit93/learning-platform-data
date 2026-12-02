# Lỗi quyền tệp, filesystem đầy và độ trễ lưu trữ

## 1. Tại sao lỗi lưu trữ khó xác định trong Kubernetes?

Một ứng dụng có thể báo `Permission denied`, `No space left on device` hoặc mất vài giây để ghi một tệp. Trong môi trường Kubernetes, những biểu hiện này có thể đến từ nhiều lớp: user/group trong container, filesystem của image, lớp ghi của container, `emptyDir`, PersistentVolume (PV), PersistentVolumeClaim (PVC), CSI driver, filesystem của node, thiết bị lưu trữ hoặc dịch vụ lưu trữ qua mạng.

Ví dụ, Deployment `orders` vừa cập nhật để chạy bằng UID không phải root. Pod vẫn ở trạng thái `Running` nhưng ứng dụng không ghi được vào `/var/lib/orders`. Một Pod khác ghi được nhưng liên tục bị eviction do `ephemeral-storage` của node cạn. Pod thứ ba có PVC `Bound`, còn nhiều dung lượng nhưng thời gian ghi tăng đột biến làm HTTP request timeout. Ba sự cố cần ba hướng điều tra khác nhau.

Trong chương **Chẩn đoán hạ tầng**, mục tiêu là xác định **lớp nào đang thất bại** trước khi thay đổi Pod, Deployment hoặc volume. Điều này gắn với cách Kubernetes điều phối workload theo trạng thái mong muốn (*desired state*): controller có thể tạo lại Pod đúng spec, nhưng nếu quyền truy cập, dung lượng hoặc hiệu năng lưu trữ chưa được sửa, Pod mới vẫn có thể gặp cùng lỗi.

Sau bài học, bạn có thể:

- Phân biệt lỗi **quyền tệp**, **hết dung lượng/inode/quota** và **độ trễ I/O** từ mã lỗi, log, Event và metric.
- Xác định tiến trình đang ghi vào **container writable layer**, `emptyDir` hay **PVC**, không chỉ dựa vào tên đường dẫn.
- Kiểm tra `securityContext`, UID/GID, mount mode, PV/PVC, filesystem và áp lực node bằng lệnh an toàn.
- Đọc đúng các giới hạn của `requests/limits`, `fsGroup`, StorageClass và CSI.
- Đề xuất thay đổi có kiểm soát, kiểm chứng sau sửa và tránh các thao tác có thể phá dữ liệu.

## 2. Mô hình các lớp lưu trữ cần nhớ

```mermaid
flowchart TD
  APP["Ứng dụng trong container<br/>open/read/write/fsync"] --> PATH["Đường dẫn được truy cập"]
  PATH --> ROOT["Writable layer của container<br/>ephemeral storage"]
  PATH --> EMPTY["emptyDir<br/>ephemeral storage"]
  PATH --> PVC["PVC mount"]
  ROOT --> NODE["Node filesystem / container runtime"]
  EMPTY --> NODE
  PVC --> CSI["CSI driver / PV"]
  CSI --> BACK["Block / file / network storage"]
  NODE --> DISK["Ổ đĩa / filesystem của node"]
  BACK --> DISK
```

Đây là mô hình khái niệm. Một PVC có thể sử dụng ổ đĩa cục bộ, block device, NFS hoặc dịch vụ lưu trữ từ xa; PV không mặc định nằm trên cùng ổ đĩa vật lý với node. `emptyDir` kiểu mặc định thường dùng dung lượng lưu trữ cục bộ của node; `emptyDir.medium: Memory` dùng tmpfs và được tính vào bộ nhớ container/Pod theo giới hạn liên quan, không vận hành như một PVC.

| Lớp | Vòng đời và đặc điểm | Lỗi thường gặp |
| --- | --- | --- |
| Container writable layer | Dữ liệu ghi lên lớp container thường mất khi container được tạo lại | Root filesystem read-only, node disk full, ephemeral-storage vượt giới hạn |
| `emptyDir` | Tồn tại trong vòng đời **Pod**; mất khi Pod bị xóa khỏi node | Node thiếu dung lượng, inode cạn, `sizeLimit`, mount/permission |
| PV/PVC | Vòng đời dữ liệu theo PV/PVC, StorageClass và reclaim policy | Quyền thư mục, volume full, CSI mount/attach, I/O chậm |
| Node filesystem | Chứa thành phần của runtime, log, image và có thể dữ liệu ephemeral | `DiskPressure`, image/log chiếm nhiều, eviction |
| Network/storage backend | Lưu trữ bên ngoài tiến trình/container | Độ trễ mạng, IOPS/throughput, quota backend, lỗi CSI |

**Đừng suy từ đường dẫn đơn thuần.** Ví dụ `/var/lib/orders` có thể nằm trên image filesystem nếu quên mount, trên `emptyDir` trong staging nhưng trên PVC ở production. Phải kiểm tra `volumeMounts`, `volumes` và filesystem thực tế.

### 2.1. Tín hiệu từ ứng dụng cần dịch thành giả thuyết

| Thông điệp hoặc mã lỗi thường gặp | Nhóm nghi vấn đầu tiên | Cần kiểm tra để phân biệt |
| --- | --- | --- |
| `Permission denied`, `EACCES`, `EPERM` | Quyền tệp, UID/GID, policy, mount | `id`, `stat`, `securityContext`, `readOnly`, ACL/SELinux |
| `Read-only file system`, `EROFS` | Mount hoặc filesystem đang chỉ đọc | `readOnlyRootFilesystem`, `volumeMounts.readOnly`, mount options, I/O error |
| `No space left on device`, `ENOSPC` | Hết block hoặc inode, giới hạn volume | `df -h`, `df -i`, quota, `emptyDir` và node pressure |
| `Disk quota exceeded`, `EDQUOT` | Quota theo user/project/filesystem | Quota trên filesystem, backend hoặc giới hạn cung cấp |
| `Input/output error`, `EIO` | Lỗi I/O tại filesystem/thiết bị/backend | Event, CSI logs, storage health, lỗi node |
| `Timeout`, `context deadline exceeded` | I/O, network hoặc dependency chậm | Metric latency theo thao tác, storage/network, CPU, retry |

Các mã lỗi mang tính gợi ý, không phải chẩn đoán cuối. Ví dụ một thư viện có thể đóng gói lỗi hệ điều hành thành exception riêng hoặc trả timeout sau khi nhiều lần retry.

## 3. Quy trình triage ban đầu: kiểm tra đúng nơi trước khi sửa

Giả định ví dụ dùng namespace `shop-prod`, Deployment `orders`, container `app`, PVC `orders-data` và đường dẫn lưu dữ liệu `/var/lib/orders`. Thay bằng tên thật trong cluster.

**Bước 1: Xác nhận cluster, workload và vòng đời Pod.**

```bash
kubectl config current-context
kubectl -n shop-prod get deployment orders -o wide
kubectl -n shop-prod get pods -l app=orders -o wide
kubectl -n shop-prod get pvc
kubectl -n shop-prod get events --sort-by=.metadata.creationTimestamp
```

Ghi lại namespace, Pod name, UID, node, image, version và thời điểm bắt đầu lỗi. Pod bị thay thế sau rollout hoặc autoscaling có UID mới; không thể dùng một Pod khỏe hiện tại để chứng minh Pod cũ chưa từng lỗi.

**Bước 2: Xem mô tả Pod, log và manifest đang chạy.**

```bash
kubectl -n shop-prod describe deployment orders
kubectl -n shop-prod describe pod <ten-pod>
kubectl -n shop-prod logs <ten-pod> -c app --timestamps --tail=200
kubectl -n shop-prod get pod <ten-pod> -o yaml
```

Nếu container đã restart, kiểm tra `kubectl logs <ten-pod> -c app --previous --timestamps`. Log trước đó chỉ còn nếu runtime vẫn giữ instance cũ; không tìm thấy log không đồng nghĩa là không có sự cố.

**Bước 3: Xác định đường dẫn nào thực sự bị lỗi.** Trong Pod spec, đối chiếu `containers[].volumeMounts[].mountPath` và `spec.volumes[]`. Nếu volume dùng `subPath`, xác định chính xác thư mục con. Xem `readOnlyRootFilesystem`, `readOnly` trên volume mount, `runAsUser`, `runAsGroup` và `fsGroup`. Chỉ khi biết loại storage mới chọn lệnh đo hoặc thay đổi.

**Bước 4: Thu trạng thái tại điểm lỗi.** Nếu image có sẵn tiện ích hệ điều hành và quyền đọc phù hợp:

```bash
kubectl -n shop-prod exec <ten-pod> -c app -- id
kubectl -n shop-prod exec <ten-pod> -c app -- df -h /var/lib/orders
kubectl -n shop-prod exec <ten-pod> -c app -- df -i /var/lib/orders
kubectl -n shop-prod exec <ten-pod> -c app -- stat /var/lib/orders
```

Các lệnh trên **chỉ đọc** thông tin, nhưng có thể không chạy được với image tối giản/distroless hoặc container đang crash. Khi đó dùng thông tin Pod spec, log, metric hoặc công cụ debug được phép; không thay đổi image production chỉ để thêm `df`/`stat`.

**Bước 5: Đối chiếu trạng thái node và PVC.**

```bash
kubectl -n shop-prod get pvc orders-data -o wide
kubectl -n shop-prod describe pvc orders-data
kubectl get nodes -o wide
kubectl describe node <ten-node>
```

Các dấu hiệu có thể gồm `FailedMount`, `FailedAttachVolume`, `DiskPressure`, `Evicted`, hoặc PVC `Pending`. Đừng mặc định PVC `Bound` nghĩa là ứng dụng có quyền ghi, còn đủ chỗ hoặc có độ trễ tốt.

## 4. Nhánh A: chẩn đoán lỗi quyền tệp

### 4.1. Hiểu UID, GID và quyền trên thư mục

Với hệ thống tệp kiểu Unix/Linux, tiến trình chạy bằng một **UID** và các **GID**. Quyền đọc/ghi/truy cập phụ thuộc owner, group, mode bits, ACL và chính sách bảo mật bổ sung.

Ví dụ:

```text
Ứng dụng: uid=10001(app), gid=10001(app), nhóm bổ sung=2000
Thư mục: /var/lib/orders  owner=0(root), group=2000, mode=2770
```

Ứng dụng có thể ghi nếu filesystem và policy cho phép quyền `rwx` của group 2000 trên thư mục. Bit `setgid` (giá trị `2` ở đầu mode `2770`) giúp tệp/thư mục mới kế thừa group của thư mục cha trên filesystem phù hợp. Để tạo tệp trong thư mục, tiến trình thường cần quyền **write và execute/search** trên thư mục, không chỉ có quyền đọc.

Kiểm tra:

```bash
kubectl -n shop-prod exec <ten-pod> -c app -- id
kubectl -n shop-prod exec <ten-pod> -c app -- stat -c '%n %u:%g %a' /var/lib/orders
kubectl -n shop-prod exec <ten-pod> -c app -- ls -ld /var/lib/orders
```

Lệnh `stat -c` phụ thuộc phiên bản tiện ích trong image; không phải mọi container có GNU coreutils. Khi không chạy được, đọc metadata bằng công cụ tương đương hoặc dùng môi trường debug được cho phép.

Không chỉ kiểm tra thư mục cuối: thư mục cha cũng cần quyền traversal (execute). Một thư mục đích có mode phù hợp nhưng `/var/lib` hoặc thư mục `subPath` phía trên không có quyền vẫn gây `EACCES`.

### 4.2. Vai trò của `securityContext` và `fsGroup`

Kubernetes có thể khai báo danh tính tiến trình và nhóm bổ sung trên Pod:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
  namespace: shop-prod
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 2000
        fsGroupChangePolicy: OnRootMismatch
      containers:
        - name: app
          image: registry.example.test/orders:1.4.0
          volumeMounts:
            - name: data
              mountPath: /var/lib/orders
      volumes:
        - name: data
          persistentVolumeClaim:
            claimName: orders-data
```

Ý nghĩa của các trường:

- `runAsUser`, `runAsGroup` xác định UID/GID chạy tiến trình, nếu không có cơ chế khác ghi đè theo container security context.
- `runAsNonRoot` yêu cầu workload không chạy với root; cấu hình bất nhất với image/user có thể khiến container không khởi động.
- `fsGroup` thêm nhóm filesystem cho container và có thể khiến Kubernetes/CSI điều chỉnh quyền một số volume được hỗ trợ để nhóm đó truy cập.
- `fsGroupChangePolicy: OnRootMismatch` có thể giảm việc đổi ownership/permissions đệ quy đối với volume phù hợp bằng cách kiểm tra quyền thư mục gốc trước. Việc áp dụng thực tế phụ thuộc volume type và CSI driver; một số driver tự thực hiện xử lý `fsGroup`.

**Ví dụ này không phải công thức sửa mọi PVC.** NFS với `root_squash`, filesystem có ACL đặc thù, volume chỉ đọc, driver không hỗ trợ thay đổi ownership hoặc cách CSI triển khai có thể khiến `fsGroup` không giải quyết được lỗi. Nếu một volume chứa nhiều ứng dụng/Pod dùng UID/GID khác nhau, thay đổi ownership có thể làm hỏng quyền truy cập của thành phần khác.

### 4.3. Phân biệt "thiếu quyền" với "mount read-only"

Đọc cấu hình:

```bash
kubectl -n shop-prod get pod <ten-pod> -o yaml
kubectl -n shop-prod describe pod <ten-pod>
kubectl -n shop-prod get pvc orders-data -o yaml
```

Tìm các dấu hiệu:

| Tín hiệu | Diễn giải |
| --- | --- |
| `volumeMounts[].readOnly: true` | Container bị mount volume ở chế độ chỉ đọc |
| `securityContext.readOnlyRootFilesystem: true` | Root filesystem của container chỉ đọc; volume mount tách biệt vẫn có thể ghi nếu phù hợp |
| Volume nguồn là ConfigMap/Secret/projected | Thường được mount chỉ đọc; không phải nơi ghi dữ liệu ứng dụng |
| PVC `ReadOnlyMany` hoặc PV có ràng buộc read-only | Cần kiểm tra khả năng ghi được volume cung cấp |
| `ReadWriteOnce` | Cho phép volume được mount read-write bởi một node; không tự bảo đảm đúng UID/quyền và có thể có nhiều Pod trên cùng node |
| `ReadWriteOncePod` | Giới hạn truy cập read-write về một Pod trên volume/CSI có hỗ trợ |

Lưu ý `ReadWriteMany` cũng không mặc nhiên bảo đảm mọi Pod đều được ghi: access mode nói về cách volume có thể được sử dụng, còn quyền filesystem, server export, ACL và policy vẫn phải đúng.

Một số trường hợp `EROFS` đến từ filesystem đã tự remount chỉ đọc sau lỗi I/O hoặc chính sách backend. Nếu spec vẫn cho phép ghi nhưng runtime báo chỉ đọc, cần kiểm tra node, CSI driver và storage backend, không sửa UID/GID một cách mù quáng.

### 4.4. Cách khắc phục có kiểm soát

1. Xác nhận đường dẫn bị lỗi thực sự nằm trên volume nào và tiến trình có UID/GID nào.
2. So sánh quyền thư mục đích, các thư mục cha, ACL/SELinux/AppArmor và cách volume được mount.
3. Ưu tiên sửa **Pod security context hoặc chuẩn bị volume đúng từ khâu provisioning**, phù hợp quyền của backend.
4. Kiểm tra quyền cả khi nhiều replica chạy, Pod restart, reschedule hoặc rolling update.
5. Sau thay đổi, xác nhận ứng dụng ghi được dữ liệu thử nghiệm an toàn, không thay đổi dữ liệu nghiệp vụ hiện hữu.

**Không dùng `chmod -R 777` hoặc `chown -R` trên volume production như phản xạ đầu tiên.** Các lệnh này có thể làm lộ dữ liệu, thay đổi hàng triệu inode, khiến Pod startup kéo dài, vi phạm policy hoặc phá quyền của workload khác. Init container chạy root để `chown` cũng không luôn giải quyết được NFS root squash/CSI và cần được kiểm tra trước trong môi trường kiểm thử.

## 5. Nhánh B: filesystem đầy, cạn inode và quota

### 5.1. Ba nguyên nhân khác nhau cùng có thể thành `ENOSPC`

Một ứng dụng ghi file có thể nhận `No space left on device` khi:

- **Không còn block khả dụng:** filesystem chứa dữ liệu đã đầy.
- **Không còn inode:** filesystem không thể tạo thêm file/thư mục dù còn nhiều GB trống.
- **Đã chạm giới hạn/quota riêng:** project/user quota, `emptyDir.sizeLimit`, giới hạn backend hoặc giới hạn ephemeral-storage, dù tổng dung lượng vật lý chưa cạn.

Kiểm tra trực tiếp đúng đường dẫn:

```bash
kubectl -n shop-prod exec <ten-pod> -c app -- df -h /var/lib/orders
kubectl -n shop-prod exec <ten-pod> -c app -- df -i /var/lib/orders
```

Đọc `Filesystem`, `Size`, `Used`, `Avail`, `Use%` và `IUse%`. **`df -h` chỉ nói về filesystem mà đường dẫn đang nằm trên đó**, không tự chỉ ra PVC nào hay namespace nào gây tăng dung lượng. Cần đối chiếu `volumeMounts` và cấu hình PV/PVC; `df -i` giúp phát hiện inode cạn.

Nếu nhận `Disk quota exceeded`, `df` có thể vẫn báo trống vì quota áp theo user, nhóm, project hoặc storage backend. Khi đó cần kiểm tra quota tương ứng qua công cụ/platform được quản trị cấp.

### 5.2. PVC đầy khác node ephemeral-storage đầy

**Trường hợp 1 — PVC đầy:** `/var/lib/orders` là PVC riêng. Ứng dụng báo `ENOSPC` ở đường dẫn này, `df -h /var/lib/orders` báo gần 100%. PVC có thể `Bound` bình thường vì nó đã được cấp phát; trạng thái `Bound` không theo dõi lượng dữ liệu còn trống.

**Trường hợp 2 — Node ephemeral storage đầy:** ứng dụng ghi vào `/tmp`, container writable layer, container log hoặc `emptyDir` mặc định, khiến node `DiskPressure`/Pod bị eviction. Trong khi đó PVC `/var/lib/orders` vẫn còn rất nhiều dung lượng. Mở rộng PVC sẽ không giải quyết được vấn đề ở node filesystem.

**Trường hợp 3 — Pod bị giới hạn `ephemeral-storage`:** Kubernetes có thể phát hiện mức sử dụng ephemeral storage vượt giới hạn của container/Pod hoặc node có áp lực disk rồi eviction Pod. Cần kiểm tra Events và `resources.requests/limits.ephemeral-storage`, không diễn giải mọi eviction như "PVC đầy".

Ví dụ resource settings cho container sử dụng lưu trữ tạm:

```yaml
resources:
  requests:
    cpu: 200m
    memory: 256Mi
    ephemeral-storage: 1Gi
  limits:
    cpu: 500m
    memory: 512Mi
    ephemeral-storage: 2Gi
```

**`requests.ephemeral-storage`** giúp scheduler xét nhu cầu tài nguyên ephemeral cục bộ; **`limits.ephemeral-storage`** là giới hạn đối với phần sử dụng được kubelet theo dõi. Chúng **không tăng dung lượng PVC** và không cho phép ứng dụng ghi tùy ý khi node thực tế đã hết chỗ. Khả năng kế toán/giới hạn có phụ thuộc cấu hình filesystem và runtime của node.

### 5.3. `emptyDir` và trường hợp tmpfs

```yaml
volumes:
  - name: scratch
    emptyDir:
      sizeLimit: 1Gi
```

`emptyDir` phù hợp dữ liệu tạm, cache tái tạo được hoặc file trung gian không cần giữ qua lần tạo lại Pod. `sizeLimit` giới hạn dung lượng mong muốn và cách thực thi phụ thuộc filesystem/cluster; đừng coi nó là dự trữ chắc chắn 1 GiB cho mọi Pod. Dữ liệu trong `emptyDir` mất khi Pod bị xóa; việc container crash/restart **trong cùng Pod** không nhất thiết xóa dữ liệu đó.

Khi đặt:

```yaml
emptyDir:
  medium: Memory
  sizeLimit: 512Mi
```

Volume dùng tmpfs và chiếm **memory**, cần xét bộ nhớ của container/Pod và nguy cơ OOM, không suy từ `df -h` của ổ đĩa node. Một cache tmpfs không thích hợp có thể khiến container bị `OOMKilled` thay vì gặp `DiskPressure`.

### 5.4. Thu thập bằng chứng từ node và PVC

```bash
kubectl describe node <ten-node>
kubectl -n shop-prod describe pod <ten-pod>
kubectl -n shop-prod describe pvc orders-data
kubectl -n shop-prod get pvc orders-data -o yaml
kubectl get storageclass
```

Trong `kubectl describe node`, xem `Conditions`, đặc biệt `DiskPressure`, `Allocatable`/`Capacity` cho ephemeral-storage, và Events. `DiskPressure=True` mô tả áp lực trên filesystem mà kubelet giám sát; điều này có thể phát sinh từ image, container log, writable layer hoặc `emptyDir` và không tự kết luận PVC đã đầy.

Đối với PVC, `spec.resources.requests.storage` là dung lượng yêu cầu, `status.capacity.storage` là dung lượng được cấp báo cáo, nhưng không cho biết số byte file hiện chiếm. Dữ liệu đang dùng cần lấy từ filesystem, CSI/kubelet volume metrics được hỗ trợ hoặc backend.

Nếu có Prometheus scrape kubelet volume stats, các metric **có thể** gồm:

```promql
kubelet_volume_stats_used_bytes{
  namespace="shop-prod",
  persistentvolumeclaim="orders-data"
}
```

```promql
100 *
kubelet_volume_stats_used_bytes{
  namespace="shop-prod",
  persistentvolumeclaim="orders-data"
}
/
kubelet_volume_stats_capacity_bytes{
  namespace="shop-prod",
  persistentvolumeclaim="orders-data"
}
```

Truy vấn thứ hai minh họa phần trăm sử dụng khi hai chuỗi metric có nhãn phù hợp. Tên/nhãn và khả năng xuất volume stats phụ thuộc driver, phiên bản kubelet, cấu hình Prometheus và số lượng node mount volume; không phải CSI driver nào cũng cung cấp thống kê đầy đủ. Với các trường hợp nhiều time series cho cùng PVC, cần điều chỉnh phép nối nhãn hoặc chọn series phù hợp trước khi tổng hợp. Inode stats nếu có cũng cần được giám sát.

### 5.5. Giải pháp theo nguyên nhân

| Nguồn đầy | Hướng xử lý hợp lý | Không nên làm |
| --- | --- | --- |
| Dữ liệu ứng dụng trên PVC | Chính sách retention, dọn dữ liệu **được phép**, archive, phân vùng, xem xét mở rộng PVC | Xóa file nghiệp vụ tùy ý, xóa PVC/PV để giải phóng chỗ |
| Container logs hoặc writable layer | Giảm log vô ích, kiểm tra rotation/retention, chuyển dữ liệu bền vững sang volume phù hợp | Xóa thủ công file runtime của kubelet/containerd khi chưa có runbook |
| `emptyDir` cache | Giới hạn cache, dọn theo chính sách app, thiết kế tái tạo, xét `sizeLimit` | Dùng `emptyDir` để lưu dữ liệu bắt buộc tồn tại lâu dài |
| Node `DiskPressure` | Xác định nguồn dùng chỗ, image GC/log rotation, cân bằng Pod/node theo quy trình quản trị | Xóa bừa dữ liệu node hoặc drain node đang chạy dữ liệu quan trọng |
| Inode cạn | Điều tra số lượng file nhỏ, retention/compaction, quota | Chỉ mở rộng số GB mà không đánh giá khả năng tăng inode |
| Backend/project quota | Liên hệ đơn vị quản trị storage, xác minh quota, tăng có kiểm soát nếu đủ điều kiện | Kết luận đĩa còn trống tức không có quota |

**Mở rộng PVC** chỉ áp dụng nếu StorageClass cho phép expansion và driver/backend hỗ trợ. Khi đã xác minh đúng nguyên nhân, có thể thay đổi `spec.resources.requests.storage` lên mức lớn hơn theo runbook; cần kiểm tra các điều kiện resize, khả năng mở rộng filesystem và cảnh báo sau đó. Không thể mặc định giảm PVC về kích thước cũ, và thao tác expansion không sửa lỗi inode, quota khác lớp, permission hoặc latency. Luôn xét backup/snapshot, chi phí và tác động tới workload trước khi thao tác.

## 6. Nhánh C: độ trễ lưu trữ cao nhưng volume vẫn `Bound`

### 6.1. Phân biệt dung lượng, thông lượng, IOPS và latency

Một volume 100 GiB còn 70 GiB trống vẫn có thể rất chậm. Các khái niệm:

| Chỉ số | Ý nghĩa | Ví dụ cách dùng |
| --- | --- | --- |
| **Capacity** | Lượng dữ liệu có thể lưu | PVC 100 GiB còn bao nhiêu? |
| **IOPS** | Số thao tác đọc/ghi mỗi giây | Nhiều tệp nhỏ/ghi ngẫu nhiên |
| **Throughput** | Byte truyền mỗi giây | Đọc/ghi file lớn, backup |
| **Latency** | Thời gian hoàn thành một thao tác I/O | p50/p95/p99 tăng gây request chậm |
| **Queue depth** | Số thao tác chờ/đang xử lý | Hàng đợi tăng khi tải vượt năng lực |
| **Errors/retries** | Thao tác bị lỗi hoặc thử lại | Timeout, `EIO`, failover backend |

Các chỉ số có liên quan nhưng không thay thế nhau. Một backend có throughput thấp vì ứng dụng chỉ gửi request nhỏ theo chuỗi; một backend cũng có thể đạt IOPS giới hạn, khiến latency cao dù CPU ứng dụng thấp.

### 6.2. Đường đi I/O và vị trí có thể chậm

```mermaid
flowchart LR
    A["Ứng dụng / runtime"] --> B["Filesystem trong Pod"]
    B --> C["Mount / VFS của node"]
    C --> D["CSI / block hoặc file client"]
    D --> E["Network / storage transport"]
    E --> F["Storage backend"]
    F --> G["Disk / SSD / cluster lưu trữ"]
```

Đối với local PV, bước network có thể không xuất hiện. Với NFS/file storage, locking, metadata ops, directory traversal hoặc nhiều file nhỏ có thể quyết định latency. Với database chạy trên PVC, thời gian query còn phụ thuộc lock, transaction, cache, fsync, index và CPU; độ trễ request không phải lúc nào cũng là lỗi storage vật lý.

### 6.3. Bằng chứng cần thu trước

1. **Từ ứng dụng:** thời gian xử lý thao tác đọc/ghi/fsync, truy vấn database, timeout, retries; phân biệt p95/p99 với trung bình.
2. **Từ Pod:** node, PVC, mount path, số replica, version, thời điểm bắt đầu lỗi và resource usage CPU/memory.
3. **Từ Kubernetes:** `FailedMount`, `FailedAttachVolume`, volume health Events, node conditions, thay đổi storage class/CSI hoặc lịch sử reschedule.
4. **Từ node:** disk latency, queue depth, I/O errors và áp lực CPU/memory; với storage qua mạng, kiểm tra packet loss/retransmission, DNS và network interface.
5. **Từ storage backend:** latency/IOPS/throughput, throttling, quota, replication/rebuild/failover và tình trạng CSI nếu có quyền giám sát.

Lệnh đọc ban đầu:

```bash
kubectl -n shop-prod get pod <ten-pod> -o wide
kubectl -n shop-prod describe pod <ten-pod>
kubectl -n shop-prod describe pvc orders-data
kubectl -n shop-prod get events --sort-by=.metadata.creationTimestamp
kubectl describe node <ten-node>
```

`kubectl top pod` chủ yếu cho CPU và bộ nhớ qua Resource Metrics API; **không cung cấp trực tiếp độ trễ ổ đĩa**. PVC `Bound` và Pod `Running/Ready` cũng không xác nhận I/O đạt SLO.

### 6.4. Đọc số liệu block device đúng cách

Nếu đội vận hành có node-exporter và Prometheus, các metric từ Linux block device có thể giúp tính **thời gian đọc trung bình mỗi thao tác**:

```promql
rate(node_disk_read_time_seconds_total{
  instance="worker-1:9100",
  device="nvme0n1"
}[5m])
/
rate(node_disk_reads_completed_total{
  instance="worker-1:9100",
  device="nvme0n1"
}[5m])
```

Kết quả là **giây trên một lần đọc** trung bình trong cửa sổ 5 phút, nếu mẫu số lớn hơn 0 và các metric/nhãn phù hợp. Có thể nhân `1000` để đổi sang mili-giây. Với thiết bị không có I/O trong cửa sổ, phép chia có thể không xác định; dashboard cần xử lý trường hợp này.

Một node có nhiều block device, partition, device-mapper hoặc lớp storage ảo. Metric của `nvme0n1` có thể không phản ánh chính xác một PVC đang nằm trên NFS hay backend ở xa. Chọn đúng thiết bị/mount, xem thêm read/write latency, queue, I/O errors và số liệu từ storage provider. Không coi `node_disk_io_time_seconds_total` là một phép đo phần trăm bận tuyệt đối trên mọi loại thiết bị song song.

Nếu node có `iostat` và có quyền truy cập vận hành phù hợp, có thể quan sát *thụ động*:

```bash
iostat -xz 1 5
```

`await`, `r_await`, `w_await` thường phản ánh độ trễ I/O ở tầng block theo cách thống kê của hệ điều hành; không có nghĩa đó là latency mà user nhìn thấy. Với NFS/CSI từ xa, cần metric client/server thích hợp. Dùng lệnh này ở node **nằm trong quyền quản trị**, không tự bật debug container đặc quyền trong production chỉ để có `iostat`.

### 6.5. Tránh benchmark gây thêm tải khi đang sự cố

Các công cụ như `fio`, `dd` hoặc ghi file test lớn có thể làm tăng áp lực lên volume, chiếm dung lượng, đụng dữ liệu hiện có và khiến sự cố trầm trọng hơn. Chỉ chạy bài benchmark trên volume test được cấp riêng, trong môi trường lab/staging, với kích thước, workload và tiêu chí dừng rõ ràng. Đọc metric thụ động, Events, log và trạng thái backend thường là bước đầu tốt hơn trong production.

## 7. Phân biệt ba nhánh qua cùng một ví dụ

Giả sử API `orders` gặp lỗi ghi file sau khi rolling update.

| Bằng chứng | Trường hợp A: quyền | Trường hợp B: đầy | Trường hợp C: chậm |
| --- | --- | --- | --- |
| Log | `EACCES: /var/lib/orders` | `ENOSPC: /var/lib/orders` | `write timeout` hoặc `fsync` kéo dài |
| `df -h` / `df -i` đúng mount | Còn chỗ | Block/inode/quota chạm ngưỡng | Có thể còn nhiều chỗ |
| `id` + `stat` | UID/GID không có quyền | Quyền có thể đúng | Quyền thường vẫn đúng |
| PVC | Có thể `Bound` | Có thể `Bound` | Có thể `Bound` |
| Kubernetes Events | Có thể không có | Có thể `DiskPressure`/`Evicted` nếu là ephemeral | Có thể không có Event |
| Hướng xử lý | Kiểm tra Pod securityContext/mount/backend ACL | Xác định đúng lớp hết dung lượng/quota, retention/expansion | Đo latency/IOPS/network/backend theo thời gian |

Như vậy, `Running`, `Ready` và `Bound` là bằng chứng về trạng thái đối tượng, **không trực tiếp chứng minh** ứng dụng đang đọc/ghi thành công.

## 8. Case study 1: rollout đổi UID làm container không ghi được PVC

**Bối cảnh:** Phiên bản `orders:1.4.0` được harden để chạy với `runAsUser: 10001`. Volume có thư mục `/var/lib/orders` owner UID 0, GID 0, mode `0755`. Pod lên `Running` nhưng API trả lỗi khi tạo file.

**Bộ bằng chứng minh họa:**

```text
Application log:
  open /var/lib/orders/queue/0001.dat: permission denied

Pod:
  runAsUser=10001, runAsGroup=10001
Volume:
  PVC orders-data mounted at /var/lib/orders
Filesystem:
  /var/lib/orders  uid=0 gid=0 mode=755
PVC:
  Bound
```

**Diễn giải:** mode `0755` cho phép group/others đọc và traverse nhưng không ghi vào thư mục. Nếu không có ACL/quyền bổ sung và tiến trình không phải owner, việc tạo file thường thất bại.

**Quy trình điều tra:**

1. Xác minh lỗi `EACCES` và đường dẫn trong log; kiểm tra đúng container của phiên bản mới.
2. Đối chiếu UID/GID thực tế bằng `id`, owner/mode/ACL của thư mục cha và thư mục đích.
3. Xem `volumeMounts` để chắc đó là PVC, không phải filesystem read-only.
4. So sánh manifest và image của bản trước/sau để xác định thay đổi security context.
5. Trong staging với dữ liệu mẫu, thử phương án cấu hình UID/GID/fsGroup hoặc provisioning lại quyền thư mục theo policy backend.
6. Sau rollout an toàn, xác nhận request ghi thành công, không còn lỗi `EACCES`, Pod đủ Ready/Available, và dữ liệu cũ vẫn truy cập được.

**Không kết luận thiếu quyền chỉ từ UID khác owner:** POSIX group bits, ACL, supplementary groups, policy của hệ thống và volume driver có thể cấp hoặc từ chối quyền theo cách khác; phải xác nhận bằng quyền thực tế.

## 9. Case study 2: ứng dụng báo `ENOSPC` nhưng PVC còn 70%

**Bối cảnh:** Dịch vụ ghi tệp chính vào `/data` (PVC) nhưng cũng tạo temporary file ở `/tmp`. PVC còn 70% dung lượng, trong khi node bắt đầu báo `DiskPressure`, một số Pod bị `Evicted`.

**Bằng chứng minh họa:**

```text
Application log: write /tmp/report-part-2398: no space left on device
df -h /data: available ~70%
df -h /tmp: available 0
Node condition: DiskPressure=True
Pod Event: Evicted / node low on ephemeral-storage
```

**Diễn giải:** lỗi xảy ra tại `/tmp`, không phải `/data`. Có thể `/tmp` nằm trên writable layer hoặc `emptyDir` dùng lưu trữ cục bộ; mở rộng PVC sẽ không xử lý được.

**Hướng khắc phục:**

- Xác định volume thực của `/tmp`; kiểm tra việc tạo file tạm có được dọn khi hoàn tất hoặc khi tiến trình bị kill không.
- Xem usage ephemeral-storage, logs, image/layer và pressure của node theo metric và Event.
- Thiết kế retention/cleanup an toàn, giới hạn file tạm, đặt requests/limits phù hợp và điều chỉnh số replica khi xét capacity.
- Nếu dữ liệu tạm cần dung lượng lớn hoặc bền hơn, cân nhắc volume thích hợp và kế hoạch vận hành; không tự đổi từ `emptyDir` sang PVC khi chưa hiểu tính nhất quán dữ liệu.

Nếu `df -h` còn trống mà ứng dụng báo `ENOSPC`, tiếp tục kiểm tra `df -i` và quota; đừng chấp nhận giả thuyết thiếu block nếu bằng chứng không khớp.

## 10. Case study 3: PVC khỏe về trạng thái nhưng request chậm sau peak traffic

**Bối cảnh:** `orders` dùng PVC qua network storage. Sau khi HPA tăng replica từ 3 lên 8, p95 latency ghi dữ liệu tăng từ 80 ms lên 1.5 s; Pod vẫn Ready và PVC vẫn Bound.

**Các giả thuyết cần phân biệt:**

1. Tất cả replica dùng một backend/volume có giới hạn IOPS hoặc throughput; contention tăng.
2. Lời gọi network storage chịu latency/retransmission cao.
3. Ứng dụng giữ file lock/transaction lock lâu hơn khi tăng concurrency.
4. CSI hoặc backend đang rebuild/failover trong khoảng thời gian đó.
5. CPU throttling hoặc request queue của chính ứng dụng tạo độ trễ trước khi chạm storage.

**Thu bằng chứng:**

- So sánh request rate, lỗi và p95/p99 của `orders` trước/sau khi HPA scale.
- Tìm span/log của thao tác file/database ghi chậm; xem liệu thời gian nằm trong `fsync`, lock, network call hay toàn bộ handler.
- Đối chiếu replica count, Pod placement, node, mount, StorageClass, CSI/backend health và metric per-volume.
- Kiểm tra latency/IOPS/throughput và queue theo cửa sổ có cùng timestamp, phân biệt lỗi một Pod với mọi replica.

Nếu xác định throughput/IOPS backend là nút thắt, có thể điều chỉnh storage tier/size, mô hình truy cập, batching, concurrency hoặc phân chia dữ liệu theo thiết kế. **Scale thêm replica** không mặc định cải thiện tình hình; với cùng backend bị quá tải, nó có thể làm latency tệ hơn.

## 11. Thiết kế cảnh báo và dashboard cho lớp lưu trữ

Một dashboard có ích nên nối được **tác động người dùng** với **trạng thái Kubernetes** và **tài nguyên storage**:

| Lớp | Chỉ số gợi ý | Câu hỏi |
| --- | --- | --- |
| Ứng dụng | Error rate theo mã `EACCES/ENOSPC/EIO`, p95/p99 read/write, queue size | Request thất bại hay chậm ở thao tác nào? |
| Workload/Kubernetes | Pod restarts, Evictions, Deployment Available/Desired, Event `FailedMount` | Kubernetes có giữ được desired state không? |
| PVC/volume | Used/capacity, available, inode usage khi driver cung cấp | Dung lượng đang tiến tới ngưỡng nào? |
| Node ephemeral | DiskPressure, ephemeral-storage, image/log usage, inode/FS metrics | Node có nguy cơ eviction không? |
| I/O backend | Read/write latency, IOPS, throughput, queue/retry/errors | Backend có bị saturation, throttling hoặc lỗi không? |

Ví dụ, alert `PVC usage > 85%` cần cân nhắc tốc độ tăng và thời gian đến khi cạn, không chỉ một ngưỡng cố định. Có thể kết hợp cảnh báo inode và quota. Ngưỡng latency cần dựa vào profile workload và SLO; volume có nhiều thao tác tuần tự/tệp nhỏ có đặc tính khác volume stream dữ liệu lớn.

Metric volume có thể thiếu nếu driver không hỗ trợ. Khi đó cần thay bằng số liệu backend/agent phù hợp, không tạo dashboard hiển thị `0% used` từ giá trị thiếu và coi đó là an toàn.

Một số quy tắc đặt câu hỏi khi đọc dashboard:

- CPU Pod thấp **không chứng minh** storage không chậm; tiến trình có thể chờ I/O.
- PVC `Bound` **không chứng minh** filesystem mount đã writable hoặc volume khỏe.
- Node `DiskPressure=False` **không chứng minh** một PVC riêng không đầy.
- `df -h` còn chỗ **không chứng minh** còn inode, quota, IOPS hoặc quyền ghi.
- Một spike latency từ một request **chưa đủ** để quy trách nhiệm cho storage; cần nhiều mẫu và dữ liệu trùng thời điểm.

## 12. An toàn khi khắc phục sự cố lưu trữ production

Các thao tác thay đổi storage có thể khó đảo ngược hơn thay đổi Deployment. Trước khi sửa cần phân biệt rõ **đọc/thu bằng chứng** với **thao tác tạo thay đổi**.

### 12.1. Nên làm trước

- Xác nhận cluster/context, namespace, Pod UID, image version, node, PVC/PV, StorageClass và mount path.
- Chụp log có timestamp, Event, manifest live, trạng thái node và số liệu storage ở thời điểm lỗi.
- Phân loại lỗi theo mã/hành vi: quyền, read-only, hết block/inode/quota hay latency.
- Kiểm tra dữ liệu có cần bảo toàn và có snapshot/backup phù hợp với workload không.
- Thử phương án tái hiện với dữ liệu giả trong lab/staging khi có thể.

### 12.2. Cần thận trọng đặc biệt

| Thao tác | Rủi ro đáng lưu ý |
| --- | --- |
| `chmod -R` / `chown -R` | Lộ dữ liệu, đổi ownership trên toàn volume, tốn I/O và làm hỏng quyền workload khác |
| Xóa tệp/PVC/PV | Mất dữ liệu có thể không khôi phục; reclaim policy có thể xóa storage backend |
| `kubectl delete pod`/drain node | Tác động availability, Pod identity và quá trình attach/detach volume |
| Tăng PVC size | Phụ thuộc driver/StorageClass và chi phí; không tự sửa lỗi quyền hay latency |
| Thay mount mode hoặc `fsGroup` | Có thể gây lỗi startup, sửa quyền ngoài dự kiến hoặc đụng tính năng CSI |
| Chạy `fio`/`dd` trên volume thật | Làm tăng I/O, chạm quota, chiếm dung lượng và ảnh hưởng người dùng |
| Xóa container/image data trên node | Có thể làm hỏng runtime, kubelet hoặc workload đang chạy |

Đặc biệt, nếu ứng dụng có database hoặc persistent queue, việc xóa/restart/copy filesystem khi workload đang ghi còn liên quan tới tính nhất quán và cơ chế recovery riêng. Cần theo quy trình vận hành của ứng dụng/storage, không dùng cách sửa file chung cho mọi loại dữ liệu.

## 13. Thực hành có kiểm soát trong môi trường lab

**Mục đích:** phân biệt ba nhóm triệu chứng mà không phá workload production. Lab dùng namespace `storage-lab`, Pod thử nghiệm và volume dữ liệu giả. Các lệnh dưới đây là hướng dẫn quan sát; thao tác tạo lỗi chỉ được làm trên resource dành riêng cho lab.

### Bài A: quyền tệp

1. Chuẩn bị thư mục thử nghiệm trong volume lab có owner/group/mode đã biết.
2. Chạy container test dưới UID không có quyền ghi và quan sát lỗi `EACCES`.
3. Đọc `id`, `stat`, volumeMounts và `securityContext` để giải thích vì sao lỗi.
4. Điều chỉnh quyền **đúng thư mục thử nghiệm** hoặc nhóm filesystem trên volume hỗ trợ.
5. Kiểm tra thao tác ghi mẫu thành công, dữ liệu và quyền khác không thay đổi.

### Bài B: giới hạn filesystem

1. Tạo `emptyDir` riêng với `sizeLimit` phù hợp và container ghi dữ liệu giả có giới hạn rõ ràng.
2. Ghi lại vị trí mount, `df -h`, `df -i`, log lỗi, Event Pod/Node và kết quả khi đạt giới hạn.
3. Xác nhận không nhầm với dung lượng của PVC khác.
4. Dừng workload thử nghiệm và dọn theo vòng đời Pod/đúng runbook; không thao tác trên node dùng chung nếu không được phép.

### Bài C: độ trễ I/O

1. Tạo storage test độc lập, không chia sẻ dữ liệu với production.
2. Đặt profile I/O nhỏ, có giới hạn về dung lượng, thời gian và tốc độ; quan sát read/write latency, IOPS và throughput từ client/backend.
3. Thử các profile khác nhau (nhiều file nhỏ, file lớn, có/không fsync) để thấy kết quả phụ thuộc workload.
4. Dừng benchmark, kiểm tra dữ liệu test đã được dọn đúng cách.
5. So sánh latency tầng ứng dụng với metric tầng thiết bị để tránh đánh đồng hai số đo.

**Tiêu chí hoàn thành lab:** chỉ ra được vị trí filesystem gây lỗi, chọn đúng bộ công cụ kiểm tra, giải thích bằng chứng trước/sau thay đổi và chứng minh không tác động tài nguyên bên ngoài phạm vi thử nghiệm.

## 14. Checklist chẩn đoán nhanh

| Câu hỏi | Dấu hiệu hoặc việc xác minh |
| --- | --- |
| Đang ở đúng cluster/namespace/Pod? | Context, Pod UID, node, image version, mốc thời gian |
| Ứng dụng ghi vào lớp storage nào? | `volumeMounts`, `volumes`, đường dẫn, filesystem/mount |
| Lỗi là `EACCES`, `EROFS`, `ENOSPC`, `EDQUOT` hay timeout? | Log ứng dụng, container state và Event |
| UID/GID/ACL/mount mode có phù hợp? | `id`, `stat`, `securityContext`, mount read-only, backend policy |
| Đã đo đúng filesystem? | `df -h`, `df -i` tại chính đường dẫn lỗi |
| PVC còn dung lượng nhưng node bị DiskPressure? | Node Events, ephemeral-storage, logs, `emptyDir`, writable layer |
| PVC đang `Bound` nhưng I/O chậm? | Metric latency/IOPS/queue, network, backend, app trace |
| Có thay đổi gần thời điểm lỗi? | Rollout, image/securityContext, StorageClass/CSI, node, tải |
| Hướng xử lý có thể làm mất dữ liệu? | Backup/snapshot, mức độ ảnh hưởng, quy trình triển khai |
| Đã xác minh phục hồi ở cả app và Kubernetes? | Request thành công, p95/error rate, Pod Ready, Events và storage metrics |

## 15. Ghi nhớ

Một thông báo lỗi ghi tệp trong Kubernetes thường là giao điểm của **danh tính tiến trình**, **filesystem/mount**, **lưu trữ node hoặc PVC**, và **backend**. Lỗi quyền tệp cần kiểm tra UID/GID, ACL, `securityContext` và chế độ mount; `ENOSPC` cần xác định đúng filesystem, block/inode/quota hoặc ephemeral-storage; còn latency cần số đo I/O theo thời gian và bằng chứng từ cả ứng dụng lẫn backend. Trạng thái `Pod Running` hay `PVC Bound` chỉ xác nhận một phần vòng đời đối tượng, không bảo đảm thao tác lưu trữ thành công.

Khi đã xác định nguyên nhân, ưu tiên thay đổi nhỏ, có thể kiểm chứng, bảo toàn dữ liệu và đánh giá lại trạng thái mong muốn của workload sau rollout hoặc autoscaling. Chẩn đoán đúng lớp lỗi giúp tránh mở rộng PVC vô ích, sửa quyền quá rộng hoặc scale thêm replica vào một backend đã quá tải.
