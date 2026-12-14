# Giới hạn dung lượng, dữ liệu tạm và nguy cơ đầy đĩa

Một container web chạy **non-root**, image đã được quét lỗ hổng, không mount Docker socket và chỉ nhận request qua HTTPS vẫn có thể làm gián đoạn cả node nếu không giới hạn cách sử dụng dung lượng đĩa. Một API nhận upload có thể ghi file tạm đến vô hạn; một lỗi lặp lại có thể tạo log hàng gigabyte; một job xử lý archive có thể sinh hàng triệu file nhỏ làm **cạn inode**; một Pod có thể ghi đầy persistent volume (PVC) dù số liệu `ephemeral-storage` vẫn thấp. Trong môi trường nhiều workloads dùng chung một node, hậu quả có thể là **DiskPressure, Pod eviction, lỗi tạo container, không pull được image mới, hết chỗ ghi log và mất khả dụng dây chuyền**.

Bài **“Giới hạn dung lượng, dữ liệu tạm và nguy cơ đầy đĩa”** thuộc chương **Lưu trữ an toàn**, module **DEVSECOPS_CONTAINER_SECURITY**. Theo mục tiêu của module, người học cần nhìn bảo mật container xuyên suốt từ build/image/SBOM/registry đến Linux privileges, secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố. Ở đây, chúng ta tập trung vào ba câu hỏi: **dữ liệu đang được ghi vào loại storage nào, giới hạn nào thực sự có tác dụng trên loại đó, và hệ thống sẽ làm gì khi dung lượng hoặc inode không còn đủ?**

> **Nguyên tắc vận hành:** Đừng coi `readOnlyRootFilesystem`, `emptyDir.sizeLimit`, Docker `--storage-opt size`, Kubernetes `limits.ephemeral-storage` và PVC capacity là những thứ có thể thay cho nhau. Chúng có **phạm vi, điều kiện hỗ trợ và phản ứng khi vượt ngưỡng khác nhau**. Một giới hạn đúng chỉ có giá trị khi đã xác minh **effective storage layout, đo lường thực tế, hành vi quá giới hạn và phương án khôi phục**.

Mọi image `registry.example.test`, digest `sha256:<...>`, namespace `storage-lab`, log và số liệu trong bài đều là **ví dụ minh họa**. Các bài thực hành chỉ nên chạy trong VM/cluster sandbox hoặc namespace được cấp quyền, với quota và dữ liệu giả. Tuyệt đối không thử “ghi cho đến đầy đĩa”, tạo hàng triệu file, chạy `fallocate`/`dd` khối lượng lớn hay xóa cache/kubelet directories trên host/cluster dùng chung để chứng minh nguy cơ. Lệnh tạo dữ liệu trong bài, nếu có, được giới hạn kích thước nhỏ và chỉ thao tác đúng thư mục lab.

## Mục tiêu học tập

Sau bài học, học viên có thể:

1. Vẽ đúng đường đi của dữ liệu từ container root filesystem, image layers, writable layer và log files đến `emptyDir`, tmpfs, bind mount/hostPath và PVC.
2. Phân biệt **capacity bytes**, **inodes**, **I/O bandwidth/IOPS**, **filesystem quota** và **kubelet eviction threshold**, không gộp tất cả thành “disk limit”.
3. Giải thích cơ chế Linux overlay/overlayfs và vì sao xóa file sau khi ghi không nhất thiết lập tức thu hồi dung lượng mong đợi, nhất là với open file descriptors.
4. Cấu hình và đánh giá `limits.ephemeral-storage`, `requests.ephemeral-storage`, `emptyDir.sizeLimit` và container logs trong Kubernetes, với điều kiện kubelet hỗ trợ đo lường.
5. Chọn đúng `emptyDir` disk-backed hay `emptyDir.medium: Memory`; hiểu tác động của tmpfs lên **memory cgroup/OOM**.
6. Sử dụng Docker read-only root filesystem, tmpfs mount, volume và logging rotation; biết giới hạn `--storage-opt size` phụ thuộc storage driver/backing filesystem.
7. Quản lý PVC capacity, StorageClass/CSI, filesystem inode, snapshots, retention và storage quotas độc lập với ephemeral-storage của Pod.
8. Phân tích `DiskPressure`/`Evicted`/`ENOSPC`, phân biệt nodefs, imagefs, containerfs, PVC full, inode exhaustion và storage backend I/O bottleneck.
9. Triển khai giới hạn input, log rotation, cleanup, retry budget, giám sát và phương án ứng phó giúp giảm nguy cơ DoS mà vẫn giữ chứng cứ phục vụ điều tra.
10. Hoàn thành các bài lab quan sát an toàn, rà cấu hình Docker/Kubernetes, tính capacity và soạn runbook vận hành.

## 1. Đe dọa đầy đĩa trong mô hình container

### 1.1. Đầy đĩa là rủi ro bảo mật lẫn tính sẵn sàng

Một tác nhân không cần chiếm quyền root mới có thể tiêu thụ dung lượng. Nếu ứng dụng có đường ghi dữ liệu không bị chặn bởi quota hoặc giới hạn đầu vào, actor có thể tận dụng tính năng hợp lệ: gửi nhiều uploads, kích hoạt lỗi tạo logs, bắt job unzip file, tăng retries hoặc tạo dữ liệu tạm không được cleanup. Ngay cả khi không có attacker, **bug hoặc cấu hình sai có hậu quả tương tự**.

| Điểm ghi dữ liệu | Nguồn gây tăng dung lượng | Hậu quả có thể quan sát |
| --- | --- | --- |
| Container writable layer | Cache của ứng dụng, file uploads, generated reports | Writable layer phình to, node storage pressure |
| Container stdout/stderr logs | Error loop, debug logging, retries | Runtime logs tăng, kubelet/nodefs cạn |
| `emptyDir` trên disk | Tệp tạm, build artifacts, decompression | Pod ephemeral usage lớn, Pod bị evict hoặc node thiếu chỗ |
| `emptyDir` tmpfs | Temporary buffers trong RAM | Memory usage tăng, container có thể `OOMKilled` |
| PVC | Database, uploads, object files, message queue | Volume đầy, application `ENOSPC`, ảnh hưởng tính toàn vẹn |
| HostPath/bind mount | App ghi vào path host | Cạn host filesystem, rủi ro host compromise/cross-tenant |
| Image store/cache | Pull nhiều versions, dangling layers, build cache | Không pull/build được image, `DiskPressure` |
| Filesystem metadata/inodes | Hàng loạt file nhỏ | `ENOSPC` dù còn nhiều byte trống |
| Network/remote storage backend | I/O flood, excessive snapshots | Throttling, latency, full quota, lỗi backend |

Không phải mọi vấn đề trên đều được xử lý bằng một Kubernetes field. Cần nhận diện **filesystem, mount và chủ thể chịu trách nhiệm**.

### 1.2. Chuỗi tác động trên node dùng chung

~~~mermaid
flowchart TD
  A["Unbounded upload / log storm / temp files"]
  B["Writable layer, logs hoặc emptyDir tăng"]
  C["Node filesystem bytes/inodes giảm"]
  D{"Node pressure / Pod ephemeral limit?"}
  E["Pod Evicted hoặc ghi file trả ENOSPC"]
  F["Image pulls / kubelet / workloads khác bị ảnh hưởng"]
  G["SLO, availability và incident response"]
  A --> B --> C --> D
  D --> E
  D --> F
  E --> G
  F --> G
~~~

Sơ đồ chỉ là một đường diễn biến có thể xảy ra. Thứ tự giữa **container write error, kubelet eviction, storage backend quota và node garbage collection** phụ thuộc storage layout, runtime, filesystem, chính sách ngưỡng và tốc độ thay đổi. Không chắc “đến đúng giới hạn 1Gi thì ghi bị từ chối tức thì” với Kubernetes local ephemeral accounting.

### 1.3. Threat modeling: ai kiểm soát dữ liệu và ai bị ảnh hưởng?

| Nguồn đầu vào | Quyền actor | Đường ghi có thể bị lạm dụng | Phương án phòng vệ |
| --- | --- | --- | --- |
| Upload HTTP công khai | User anonymous hoặc đã auth | Body file, thumbnail, temp upload, logs | Max body/decompressed size, rate limit, quotas theo user |
| Webhook hoặc queue messages | Producer ngoài/đối tác | Retries, dead-letter payload, local spool | Message bounds, dedupe, TTL, bounded retries |
| CI job từ PR | Untrusted source/scripts | Build workspace, image layer/cache, package artifacts | Isolated runner, storage quota, no host sockets |
| Tenant nội bộ | Tài khoản có tạo Pod/Job | Nhiều emptyDirs, image pulls, logs | Namespace ResourceQuota, RBAC, node isolation |
| Cron/batch có lỗi | Trusted automation | Thư mục tạm, exports, backups | Lifecycle, completion cleanup, disk budget |
| Compromised container | Quyền process/container | PVC, writable mounts, shared volumes | Least privilege, storage ACL, isolation, monitoring |

Giới hạn tài nguyên giúp **giảm blast radius** nhưng không thay xác thực, kiểm quyền, input validation hoặc vá lỗ hổng xử lý file. Một Pod có quota 1Gi vẫn có thể mất khả dụng vì một request hợp lệ chiếm hết 1Gi mà ứng dụng cần để làm việc.

### 1.4. Tách hai loại mục tiêu

**Ngăn việc chiếm chỗ quá mức:** giới hạn upload, dung lượng file tạm, log rotation, request/limit, filesystem quotas và retention.

**Khôi phục khi vẫn hết chỗ:** phát hiện sớm bằng metrics, giữ capacity headroom, giảm tốc ghi, bảo toàn evidence, di chuyển workload/quota có kiểm soát và thiết kế degradation khi `ENOSPC` xảy ra.

Một hệ thống có limit nhưng không có recovery plan vẫn có thể bị DoS ở chính container; một hệ thống có autoscaling nhưng không giới hạn log/temp có thể càng tăng mức tiêu thụ node storage.

## 2. Dữ liệu nằm ở đâu? Bản đồ lưu trữ của một container

### 2.1. Thành phần của image và writable layer

Image OCI thường gồm các lớp bất biến (layers) và metadata. Khi chạy container với storage driver kiểu overlay, runtime cung cấp một **writable upper layer** để process có thể ghi lên root filesystem của container nếu mount rootfs không bị đặt read-only.

~~~text
              Container nhìn thấy / (merged filesystem)
                        |
            +-----------+-----------+
            |                       |
     Writable upper layer      Read-only image layers
       (runtime-managed)         (đã pull về node)
            |                       |
            +-----------+-----------+
                        |
                Host backing storage

     /tmp có thể là:
       - directory trong writable layer
       - disk-backed emptyDir / bind mount
       - tmpfs được mount riêng
~~~

Việc một path **trông như** `/tmp` trong container không xác định loại storage. Phải kiểm mounts từ Pod spec/Docker inspect/`mountinfo` và filesystem thật. Với overlayfs, thao tác sửa file tồn tại trong lower layer có thể tạo **copy-up** vào upper layer, làm tăng usage; xóa lower-layer file có thể tạo whiteout/metadata thay vì xóa bytes đã được pull trong image layer.

### 2.2. Writable layer không phải vùng lưu trữ bền vững

Container writable layer được thiết kế cho dữ liệu thay đổi trong vòng đời container. Khi container bị xóa/recreated, dữ liệu trong layer có thể mất; persistence cần volume phù hợp. Không nên lưu database, artifacts cần audit hoặc uploads lâu dài trong writable layer chỉ vì process có thể tạo file.

**Read-only root filesystem** giảm khả năng sửa image filesystem và làm rõ thư mục nào được phép ghi, nhưng không đặt hạn mức dung lượng tự động cho các writable volumes. Một Pod có `readOnlyRootFilesystem: true` vẫn có thể ghi vào `emptyDir`/PVC/hostPath được mount writable.

### 2.3. Log container không nhất thiết nằm trong writable layer

Khi app ghi stdout/stderr, Docker/Kubernetes/container runtime có thể thu thập và lưu log vào thư mục do host quản lý. Chúng thường **không phải file nằm trong rootfs của app container**, nhưng vẫn chiếm dung lượng local của node. Vì vậy bật read-only rootfs không giải quyết được log storm.

Kubelet/log collector còn có thể tạo metadata, buffered records hoặc log files ngoài phạm vi một Pod. Khi giải quyết disk pressure, cần tách:

- App file writes trong container rootfs.
- Container stdout/stderr logs do runtime/kubelet quản lý.
- Agent/collector spool, buffering hoặc remote sinks.
- Journald/system logs trên host.

### 2.4. Volumes thay đổi trách nhiệm giới hạn

| Loại | Vị trí lưu thông thường | Vòng đời | Cơ chế giới hạn cần xét |
| --- | --- | --- | --- |
| Container writable layer | Node container/runtime storage | Gắn với container lifetime | Kubelet ephemeral accounting, runtime driver quota nếu có |
| `emptyDir` disk-backed | Node local ephemeral filesystem | Gắn với **Pod lifetime** | `sizeLimit` và Pod ephemeral limits, theo kubelet support |
| `emptyDir.medium: Memory` | Tmpfs/RAM | Pod lifetime | Memory cgroup và volume `sizeLimit` |
| Docker tmpfs mount | RAM/tmpfs trên host | Container/mount lifetime | Tmpfs size + memory accounting, runtime-specific |
| Docker named volume | Host/docker volume driver hoặc remote | Có thể sống qua container deletion | Quota filesystem/driver/backend, lifecycle riêng |
| Docker bind mount | Host path | Host-managed | Host filesystem quota/permissions, không mặc định theo writable layer cap |
| Kubernetes PVC | CSI/PV backend | Theo PV/PVC/reclaim policy | PVC capacity, filesystem/backend quota, CSI capability |
| Kubernetes hostPath | Node path | Theo host path | Host quota/access control, bảo mật kém hơn |
| Projected Secret/ConfigMap | Kubelet-managed projections, có thể dùng tmpfs/special mounts | Gắn Pod và source controller | Kích thước/API limits, quyền/rotations, không dùng làm temp data |

**Pod eviction không đồng nghĩa “đã xóa sạch dữ liệu”**: emptyDir gắn Pod có thể bị xóa khi Pod bị loại, nhưng PVC vẫn tồn tại theo policy; hostPath/named volumes vẫn có dữ liệu; logs có thể đã ship ra hệ thống khác. Quy trình cleanup phải xét đúng nguồn và vòng đời.

### 2.5. Đừng nhầm node image storage với registry storage

Registry lưu image/manifests/layers từ xa; node pull về image store. Một registry có quota/retention đúng không tự ngăn node thiếu chỗ do pull nhiều images hoặc giữ layers cũ. Ngược lại, kubelet image garbage collection trên node không xóa image trong registry.

Docker build cache trên builder cũng thường khác container runtime writable layer; các CI jobs có thể tạo dung lượng lớn trong cache, cần quota/garbage collection riêng. Trong DevSecOps, cache còn mang rủi ro supply chain và secrets nếu xuất intermediate layers quá rộng.

## 3. “Đầy đĩa” gồm bytes, inode và hiệu năng I/O

### 3.1. Capacity theo bytes

Một filesystem có tổng dung lượng, số bytes đã dùng và dung lượng khả dụng. Dung lượng **available** cho process đôi khi nhỏ hơn free space tổng do reserved blocks, quotas, snapshots hoặc filesystem metadata. Một lệnh `df -h` cho biết tình trạng filesystem mount mà nó kiểm, nhưng không phản ánh chính xác quota của một PVC remote hoặc một cgroup/tenant nếu quota nằm ở lớp khác.

### 3.2. Inodes: hết chỗ tạo file dù còn nhiều bytes trống

Một ứng dụng tạo rất nhiều file nhỏ có thể làm cạn inodes (hoặc metadata quota tương đương), dẫn đến lỗi `ENOSPC` ngay cả khi disk bytes còn. Vì vậy cần theo dõi cả:

~~~sh
# READ-ONLY, trên máy/container lab được ủy quyền.
df -h /tmp
df -i /tmp
~~~

`df -h` thể hiện capacity; `df -i` thể hiện inode usage nếu filesystem cung cấp semantics phù hợp. Không dự đoán inode pressure của một mounted PVC chỉ từ `df -i /` khi mount khác nhau.

### 3.3. Disk size không đồng nghĩa throughput hoặc IOPS

Một volume 10Gi có thể đầy sau vài phút, nhưng ngay cả khi chỉ chứa 200Mi dữ liệu, một workload đọc/ghi liên tục vẫn có thể làm quá tải backend:

- **Capacity:** bytes đang lưu và còn khả dụng.
- **Bandwidth:** lượng bytes đọc/ghi mỗi giây (MiB/s).
- **IOPS:** số hoạt động đọc/ghi mỗi giây.
- **Latency/queue depth:** thời gian hoàn thành operations và lượng I/O chờ xử lý.

`limits.ephemeral-storage: 1Gi` trong Kubernetes không mặc định thiết lập một hard IOPS/throughput limit cho filesystem. Storage QoS/cgroup I/O, CSI/backend throttling và node-pool isolation là các cơ chế khác, phụ thuộc nền tảng.

### 3.4. Filesystem quotas và kubelet eviction không cùng cơ chế

Một **filesystem quota** (ví dụ project quota nếu filesystem/driver hỗ trợ và được cấu hình để enforce) có thể từ chối thao tác ghi tại giới hạn theo cơ chế filesystem. **Kubernetes local ephemeral-storage limit** thường được kubelet đo lường và **evict Pod** nếu usage vượt limit; không nên khẳng định mọi write tới byte thứ 1Gi được chặn tức thời.

Một số kubelet tracking modes có thể sử dụng project quotas để **đo usage** chính xác hơn, nhưng riêng việc bật quota-based monitoring **không tự nghĩa là enforce storage hard quota trực tiếp tại filesystem**.

### 3.5. “Đã xóa file” chưa chắc giải phóng ngay dung lượng

Khi một process vẫn giữ file descriptor mở tới file đã bị unlink, storage blocks có thể tiếp tục bị chiếm cho đến khi file descriptor đóng (tùy filesystem/semantics). Một periodic directory scan có thể không còn nhìn thấy file đã bị xóa, nên kubelet local ephemeral usage theo directory scanning có thể **bỏ sót deleted-but-open files**; quota-based monitoring có thể cải thiện phần accounting trong cấu hình hỗ trợ.

Điều tra an toàn:

1. Đối chiếu `df`, `du`, inode metrics và liveness của files.
2. Nếu chính sách cho phép, xác định open-deleted files qua host/process telemetry.
3. Không xóa hoặc truncate hàng loạt file descriptors trong production theo mẹo Internet.
4. Phối hợp application owner đóng/restart process **có kiểm soát** sau khi bảo toàn bằng chứng và đánh giá tác động.
5. Kiểm lại mức sử dụng filesystem và bảo đảm không còn nguồn ghi tăng không giới hạn.

### 3.6. Quota không làm biến mất nhu cầu tính năng lực

Nếu có 20 Pods, mỗi Pod được phép ghi tối đa 2Gi ephemeral disk, tổng **giới hạn lý thuyết** là 40Gi. Nếu node chỉ có 25Gi storage allocatable/usable cho workload sau phần reserved, không thể coi mọi Pod đều có 2Gi vật lý được bảo đảm. Requests, node placement, active image cache, logs, DaemonSets và host reservations phải được tính.

Tương tự, giới hạn PVC không thay nodefs capacity. Một Pod có PVC lớn có thể không chiếm nhiều node local disk nhưng lại tiêu I/O throughput hoặc snapshot quota ở backend.

## 4. Cơ chế local ephemeral storage trong Kubernetes

### 4.1. Container requests/limits cho `ephemeral-storage`

Kubernetes hỗ trợ resource tên `ephemeral-storage` để mô tả mức sử dụng local ephemeral storage theo khả năng kubelet và layout:

~~~yaml
resources:
  requests:
    ephemeral-storage: 256Mi
  limits:
    ephemeral-storage: 1Gi
~~~

**Request** được scheduler xét khi chọn node theo local ephemeral allocatable/resource accounting. **Limit** là ngưỡng kubelet có thể dùng để đánh giá usage và evict Pod/container theo thiết kế local storage resource management. Nó không tạo block-device filesystem cứng riêng cho Pod và không tự giới hạn PVC/backend disk.

### 4.2. Những gì thường được tính?

Trong một cấu hình kubelet hỗ trợ local ephemeral storage tracking:

- Container **writable layers**.
- Container **stdout/stderr logs** được runtime/kubelet quản lý.
- Disk-backed `emptyDir` volumes.

Nhưng phạm vi đo còn phụ thuộc **node filesystem layout, runtime storage driver, kubelet mode (directory scanning hay quota-based monitoring), mount topology** và version. Ví dụ nếu runtime logs/layers nằm trên filesystem tách theo cách kubelet không theo dõi được, số liệu và enforcement có thể không như kỳ vọng. Cần xác nhận bằng metrics và hành vi cụ thể trên node pool, không chỉ nhìn field YAML.

### 4.3. Pod-level calculation cần nhớ

Kubelet có thể xét:

- Writable layer và log usage so với `ephemeral-storage` limit của từng container nếu khai.
- Tổng mức dùng local ephemeral storage của Pod, gồm disk-backed emptyDirs và containers, so với **tổng container ephemeral limits** theo semantics Kubernetes.
- Các mức `emptyDir.sizeLimit` cho volumes.
- Node disk pressure/eviction thresholds độc lập với những giới hạn trên.

Nghĩa là một disk-backed `emptyDir` có thể làm **Pod** vượt ngân sách tổng dù từng container log/writable layer còn thấp. Cũng có thể node bị DiskPressure và chọn evict Pod **trước** khi Pod tự chạm tổng ephemeral limit.

### 4.4. Kubelet eviction khác filesystem write quota

Nếu kubelet phát hiện Pod dùng local ephemeral storage vượt giới hạn, nó có thể **evict Pod** để bảo vệ node. Nếu node thiếu disk hoặc inode, kubelet có thể thực hiện image/container garbage collection rồi evict workloads theo policy. **Không đảm bảo lỗi sẽ luôn là `ENOSPC` trước khi Pod bị evict**, hoặc ngược lại; tốc độ tăng và khoảng đo ảnh hưởng thứ tự.

### 4.5. Đơn vị `Mi`, `Gi` và lỗi nhập nhầm

Kubernetes resource quantities phân biệt binary và decimal:

- `256Mi` = 256 × 2²⁰ = 268.435.456 bytes.
- `1Gi` = 1.073.741.824 bytes.
- `100M` = 100.000.000 bytes.
- **Chữ thường `m` là milli-unit**, không phải megabyte; ví dụ `400m` dưới trường ephemeral-storage có thể được hiểu là 0,4 byte theo quantity semantics và bị làm tròn trong accounting — một lỗi cực kỳ nguy hiểm.

Khi review YAML, luôn yêu cầu dùng `Mi`/`Gi` rõ ràng cho storage, hạn chế copy nhầm CPU quantities như `500m`.

### 4.6. `ephemeral-storage` không có nghĩa toàn bộ “đĩa của container”

Các nguồn sau **không nên** được coi tự động nằm trong kubelet local ephemeral limit:

- PVC và backend network filesystem.
- HostPath hoặc direct host-mounted storage tùy cấu hình.
- Remote object storage/S3 API writes.
- Docker builder cache nằm ngoài Pod runtime storage accounting.
- Host journald, kubelet logs, monitoring-agent spool bên ngoài Pod.
- Filesystems hoặc volumes có cơ chế quota riêng.

Vì vậy nếu container ghi vào `/var/data` là PVC, tăng `limits.ephemeral-storage` có thể không có tác dụng với lỗi PVC full.

## 5. `emptyDir` trên đĩa: dữ liệu tạm có vòng đời theo Pod

### 5.1. Khi nào nên dùng `emptyDir`?

`emptyDir` thích hợp cho dữ liệu **có thể mất khi Pod bị xóa/chuyển node**:

- Temporary upload chunks.
- Cache có thể rebuild.
- Intermediate reports/exports.
- Inter-container scratch space trong cùng Pod.
- Buffer có giới hạn và cleanup rõ.
- Dữ liệu tạm giữa init container và app container.

Volume được khởi tạo khi Pod được gắn vào node, và dữ liệu trong `emptyDir` thường **tồn tại qua restart của container bên trong cùng Pod**, nhưng bị loại khi Pod không còn tồn tại/được xóa khỏi node. Nó không phải persistent storage hoặc backup.

### 5.2. Ví dụ disk-backed `emptyDir`

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: temp-writer-lab
  namespace: storage-lab
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.test/lab/approved-writer@sha256:<DIGEST>
      resources:
        requests:
          cpu: 50m
          memory: 64Mi
          ephemeral-storage: 128Mi
        limits:
          cpu: 250m
          memory: 256Mi
          ephemeral-storage: 512Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: scratch
          mountPath: /work/tmp
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 128Mi
~~~

Manifest **chỉ minh họa**, image chưa có thật. Ở đây writable rootfs bị chặn, nhưng process có thể ghi vào `/work/tmp` nếu filesystem ownership và mode cho phép. `fsGroup` có thể giúp điều chỉnh quyền truy cập volume theo loại volume/runtime, nhưng hiệu quả phụ thuộc driver, Pod security context và image filesystem; phải kiểm non-root process thực có quyền ghi.

### 5.3. Có hai giới hạn nhưng chúng không đồng nghĩa

- `emptyDir.sizeLimit: 128Mi` áp vào **volume scratch** theo cơ chế quản lý/đo lường.
- `limits.ephemeral-storage: 512Mi` là ngân sách **container/Pod local ephemeral storage** liên quan logs, writable layer và disk-backed emptyDir theo accounting tương ứng.

Đừng chỉ nâng `sizeLimit` của scratch rồi cho rằng Pod có thêm dung lượng an toàn. Phải xét tổng volume usage, logs, image store và node storage pressure. `sizeLimit` không nhất thiết là write-time hard filesystem quota.

### 5.4. `/tmp` không phải lúc nào cũng là `emptyDir`

Trong nhiều image, `/tmp` nằm ở container writable layer nếu không có mount riêng. Thêm `readOnlyRootFilesystem: true` có thể khiến ứng dụng cố tạo file tại `/tmp` bị lỗi. Cách thường dùng là mount disk-backed `emptyDir` hoặc memory-backed `emptyDir` vào đúng path, kết hợp ownership, capacity và cleanup.

Ví dụ volume mount:

~~~yaml
volumeMounts:
  - name: scratch
    mountPath: /tmp
volumes:
  - name: scratch
    emptyDir:
      sizeLimit: 256Mi
~~~

Nếu ứng dụng cần nhiều thư mục ghi như `/var/cache/app`, `/run/app` hoặc `/var/log/app`, hãy map từng path đến mount được quản trị. Không gỡ read-only rootfs chỉ vì chưa rà danh sách các đường ghi.

### 5.5. Nhiều containers cùng ghi một volume

Khi app và sidecar cùng mount `emptyDir`:

- Cả hai có thể tiêu thụ capacity của volume.
- Quyền UID/GID, mode và `fsGroup` quyết định ai đọc/xóa file nào.
- Sidecar bị chiếm có thể ghi đầy thư mục làm app lỗi.
- Cleanup của sidecar có thể xóa file app đang sử dụng.
- Giới hạn Pod-level ephemeral storage và volume size không thay việc thiết kế quyền ghi/thư mục riêng.

Một cách giảm rủi ro là tạo **thư mục riêng theo producer**, áp permissions, tách volumes nếu ranh giới tin cậy khác nhau và dùng bounded queue/storage design. Đừng coi cùng Pod là vùng bảo mật giữa các containers.

### 5.6. Điều kiện cleanup đúng

Dữ liệu tạm phải có lifecycle:

1. Tạo trong thư mục riêng của workload/tenant.
2. Hạn chế số lượng files, tổng bytes và thời gian tồn tại.
3. Đặt tên file an toàn bằng API tạo file độc nhất, không phụ thuộc input path chưa kiểm.
4. Ghi bằng atomic/temporary-then-rename nếu cần tính toàn vẹn.
5. Close file descriptors sau khi xử lý.
6. Xóa sau thành công, thất bại, timeout hoặc Pod graceful shutdown theo policy.
7. Nếu có crash, có cơ chế garbage collection định kỳ **chỉ trong phạm vi dữ liệu app sở hữu**.
8. Ghi metric bytes/files/cleanup failures; không log raw file contents hoặc secrets.

Không giả định mọi cleanup hooks luôn chạy; process có thể OOM, bị SIGKILL hoặc node hỏng. Thiết kế phải chịu được Pod bị loại bất ngờ.

## 6. Tmpfs và `emptyDir.medium: Memory`: tránh dịch nguy cơ từ đĩa sang RAM

### 6.1. Tmpfs là filesystem trong memory

Kubernetes:

~~~yaml
volumes:
  - name: fast-temp
    emptyDir:
      medium: Memory
      sizeLimit: 64Mi
~~~

`medium: Memory` sử dụng tmpfs. Dữ liệu tmpfs thường được hạch toán vào memory cgroup của container/process ghi, theo Linux/runtime semantics; nó không giải quyết bài toán memory exhaustion và có thể khiến container `OOMKilled` dù Node DiskPressure không tăng tương ứng.

### 6.2. Ví dụ memory budget phải cộng dữ liệu tmpfs

Giả định API có:

| Thành phần | Peak |
| --- | ---: |
| Application heap/native | 160Mi |
| Thread stacks & runtime overhead | 28Mi |
| Tmpfs working files | 80Mi |
| File/cache khác được tính vào cgroup | 20Mi |
| **Tổng peak minh họa** | **288Mi** |

Nếu memory limit là `256Mi`, workload có nguy cơ OOM dù app heap metric chỉ 160Mi. Nếu đặt `sizeLimit: 128Mi` cho tmpfs nhưng memory limit là 256Mi, điều đó không bảo đảm cả 128Mi thực sự có thể sử dụng khi app cũng cần memory.

### 6.3. Kubelet storage accounting khác memory accounting

**Disk-backed emptyDir** thường góp vào local ephemeral usage; **memory-backed emptyDir** ảnh hưởng memory limit/metrics. Khi một workload chuyển từ disk sang tmpfs để tránh DiskPressure, phải chạy memory/load test và cập nhật resource requests/limits. Không chỉ đổi `medium` rồi cho rằng rủi ro đã biến mất.

### 6.4. Tmpfs và secrets

Tmpfs có thể giảm việc lưu plaintext credentials xuống backing disk theo một số threat models, nhưng **không mặc nhiên biến dữ liệu thành bảo mật**: process/sidecar có quyền vẫn có thể đọc; dữ liệu có thể bị swap tùy host configuration; logs/core dumps/backup khác có thể chứa secrets. Với Kubernetes Secret, dùng Secret volume/workload identity phù hợp, RBAC/mount permissions và chính sách rotation; không tự viết secret ra `/tmp` từ env rồi cho rằng đã giải quyết vấn đề.

### 6.5. Docker tmpfs mount

~~~sh
# MẪU: chỉ chạy trên Docker lab với image hợp lệ.
docker run --rm \
  --read-only \
  --memory=256m \
  --tmpfs /tmp:rw,nosuid,nodev,size=64m,mode=1777 \
  registry.example.test/lab/approved-app@sha256:<DIGEST>
~~~

Trong ví dụ, 64m là giới hạn capacity của tmpfs mount theo runtime support; memory limit là budget container. `noexec` có thể được thêm nếu ứng dụng không cần thực thi files từ `/tmp`, nhưng phải kiểm tương thích; `nosuid`/`nodev` hạn chế một số bề mặt, không thay permission checks hoặc app input validation.

## 7. Docker writable layer, filesystem quota và volumes

### 7.1. Vì sao nhiều người lầm tưởng `--memory` là đủ?

Docker `--memory` giới hạn memory cgroup; nó không tạo quota cho filesystem writable layer nằm trên node disk. Một container được cấp 256Mi RAM vẫn có thể tạo file lớn dần trên filesystem được mount writable, nếu host không đặt storage quota khác và path còn dung lượng.

### 7.2. Root filesystem read-only là baseline hữu ích

Một lệnh Docker minh họa:

~~~sh
# CHỈ DÀNH CHO LAB, image digest chưa có thật.
docker run --rm \
  --name storage-reader-lab \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=32m \
  --memory=256m \
  --pids-limit=128 \
  --cpus=0.5 \
  registry.example.test/lab/approved-app@sha256:<DIGEST>
~~~

`--read-only` làm root filesystem chỉ đọc, còn `/tmp` được cấp mount ghi có giới hạn riêng. Điều này giúp giảm rủi ro ứng dụng ghi file tự phát vào những path khác và giảm một lớp persistence trong container rootfs, nhưng không chặn ghi ra volumes đã được mount writable, network storage hoặc stdout/stderr logs.

### 7.3. `--storage-opt size` không phổ quát

Trên **một số** storage drivers và backing filesystems, Docker hỗ trợ đặt dung lượng writable layer bằng `--storage-opt size=...`, ví dụ:

~~~sh
# CHỈ LÀ CÚ PHÁP THAM KHẢO; KHÔNG CHẠY NẾU CHƯA KIỂM DRIVER/FS.
docker run --rm \
  --storage-opt size=1G \
  registry.example.test/lab/approved-app@sha256:<DIGEST>
~~~

Khả năng phụ thuộc Docker storage driver (ví dụ `overlay2` với điều kiện backing XFS project quota thích hợp ở một số cấu hình), filesystem, daemon, rootless mode và OS. Nếu unsupported, lệnh có thể thất bại hoặc limit không có hiệu quả kỳ vọng. **Không coi đây là cách mặc định để giới hạn Docker volumes, host bind mounts hay Kubernetes ephemeral storage.**

### 7.4. Docker named volume có vòng đời riêng

~~~sh
# MẪU: chỉ trong Docker lab, không chạm volumes của production.
docker volume create storage-training-data
~~~

Docker named volume thường sống sau khi container bị xóa (trừ khi cleanup phù hợp). Dữ liệu trong volume không tự biến mất khi sử dụng `--rm` hoặc rootfs read-only. Dung lượng của volume thường theo host filesystem/volume-driver/backend quota, không bị khống chế đơn giản bởi container writable-layer size.

**Không chạy** `docker volume prune` hoặc `docker system prune -a --volumes` trên shared host để giải phóng storage theo tutorial; có thể xóa data/images/caches thuộc workloads khác và gây outage.

### 7.5. Bind mount và điểm nguy hiểm khi mount host path

~~~text
Host:      /srv/team-a/uploads
Container: /data/uploads
Mode:      read-write
~~~

Một process không có root ở container vẫn có thể ghi vào host path theo UID/GID mapping, DAC/ACL, LSM và filesystem permissions. Nếu host path nằm trên phân vùng có kubelet/runtime logs hoặc system state, lượng ghi có thể ảnh hưởng toàn host. Ngoài quota, **hostPath/bind mount** còn làm tăng nguy cơ đọc/sửa file của host hoặc workloads khác. Cân nhắc:

- Dùng named/PVC volumes được quản lý thay cho hostPath khi phù hợp.
- Read-only mount nếu chỉ cần đọc.
- Quota ở đúng filesystem/project/tenant.
- Không mount `/var/run/docker.sock`, container runtime socket hoặc `/` của host vào untrusted app.
- Theo dõi filesystem/inodes và kiểm effective UID/GID/SELinux/AppArmor labels.

### 7.6. Quan sát Docker storage

~~~sh
# Lệnh chỉ đọc trên Docker lab/host được cấp quyền.
docker info --format '{{.Driver}}'
docker system df
docker ps --size

# Chỉ inspect container lab; không in toàn bộ Config.Env có thể chứa secrets.
docker inspect --format \
  'ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}} Driver={{.GraphDriver.Name}}' \
  storage-reader-lab
~~~

`docker system df` ước lượng image/container/volume/build cache disk usage theo Docker daemon, không phải bảng kiểm đầy đủ host logs, tất cả filesystems hoặc remote volumes. `docker ps --size` thường ước lượng writable layer usage nhưng không gộp mọi volume/log. Kết hợp host filesystem metrics và ứng dụng, không chỉ nhìn một con số.

### 7.7. `docker logs` không chứng minh logs không chiếm đĩa

Docker logs có thể được lưu bằng các logging drivers khác nhau: `json-file`, `local`, `journald`, remote logging... Cách xoay vòng, retention và dung lượng node bị ảnh hưởng bởi driver/config. Một app log ra stdout liên tục có thể làm backing storage của Docker logging tăng nếu thiếu rotation.

**Không xử lý bằng cách** chỉnh/sửa/truncate trực tiếp file log nội bộ Docker khi daemon đang quản lý; có thể phá logging state hoặc mất bằng chứng. Cấu hình log rotation từ Docker daemon/container logging driver, sau đó đo actual usage và test behavior.

## 8. Docker Compose: ngân sách tạm, logs và cách tách dữ liệu

### 8.1. Compose service có read-only rootfs và tmpfs

~~~yaml
# MẪU CHO SANDBOX DOCKER, không chứa credentials thật.
services:
  api:
    image: registry.example.test/lab/api@sha256:<APPROVED_DIGEST>
    user: "10001:10001"
    read_only: true
    mem_limit: 256m
    tmpfs:
      - /tmp:size=64m,mode=1777,nosuid,nodev
    pids_limit: 128
    cpus: 0.5
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"
    networks:
      - internal
networks:
  internal:
    internal: true
~~~

Cấu hình cho thấy:

- Rootfs chỉ đọc, vùng tạm có size limit theo tmpfs/memory semantics.
- CPU/memory/PIDs giới hạn ở runtime, **không thay disk filesystem quota**.
- Docker `json-file` logging có rotation theo `max-size`/`max-file` ở container này nếu driver/options hỗ trợ và được engine áp, không khẳng định tổng log usage luôn chính xác `30Mi` vì metadata/rotation behavior và nhiều instances.
- Service không có `ports` ra host. Điều này giảm một đường exposure nhưng không thay authentication hoặc outbound policy.

### 8.2. `volumes` persistent cần quota ngoài Compose

Một Compose service dùng named volume:

~~~yaml
services:
  database:
    image: registry.example.test/lab/db@sha256:<APPROVED_DIGEST>
    volumes:
      - dbdata:/var/lib/db
volumes:
  dbdata: {}
~~~

Volume này không tự có max-size và không bị giới hạn bởi `mem_limit` của container. Phải xác định volume driver/backend và áp filesystem/storage quota tương ứng. Nếu đây là database thật, cần backup, encryption at rest, authentication, permission, retention và test recovery.

### 8.3. Đừng tin Compose config là enforcement

~~~sh
# Read-only validation trong workspace lab.
docker compose config

# Nếu containers lab đang chạy và được phép inspect.
docker compose ps
docker stats --no-stream
~~~

`docker compose config` kiểm merged configuration, **không đo quota effective**. Một số Compose implementations, deployment modes hoặc storage drivers có semantics khác; cần inspect runtime/storage layout. Lệnh config có thể expand secrets hoặc env values — không đăng output raw lên ticket công khai.

### 8.4. Build trong Compose cũng có thể làm đầy builder storage

Compose `build` có thể tạo BuildKit cache, intermediate images và downloaded dependencies. Những files này nằm trong builder/daemon storage và có lifecycle khác runtime container temporary data. Một CI runner thường xuyên build PR cần:

1. Builder workspace/storage quota.
2. Cache TTL/retention và separation giữa untrusted PR/protected release.
3. Không đưa secret build vào layer/cache/log.
4. Disk/inode monitoring trên builder.
5. GC có mục tiêu và audit; không dùng global prune trong shared runner nếu chưa xác định ownership.

## 9. Kubernetes Deployment: cấu hình local storage theo đúng phạm vi

### 9.1. Manifest minh họa có hai vùng tạm khác nhau

~~~yaml
# TEMPLATE CHO NAMESPACE SANDBOX; thay image, resources, paths và probes.
# Không áp nguyên trạng vào cluster production.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-api
  namespace: storage-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: report-api
  template:
    metadata:
      labels:
        app: report-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.test/lab/report-api@sha256:<APPROVED_DIGEST>
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
              ephemeral-storage: 256Mi
            limits:
              cpu: 500m
              memory: 512Mi
              ephemeral-storage: 1Gi
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: disk-scratch
              mountPath: /work/tmp
            - name: memory-scratch
              mountPath: /run/app
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            initialDelaySeconds: 5
            periodSeconds: 10
      volumes:
        - name: disk-scratch
          emptyDir:
            sizeLimit: 256Mi
        - name: memory-scratch
          emptyDir:
            medium: Memory
            sizeLimit: 64Mi
~~~

**Không chạy nếu thiếu app image thật.** Image, endpoint `/ready` và filesystem ownership phải tương thích. `runAsNonRoot`/`fsGroup` không bảo đảm mọi mount writable với mọi driver; cần kiểm application startup. Mẫu chưa bao gồm network policy, resource quotas, TLS, app auth, secrets, HPA hoặc node placement.

### 9.2. Đọc ngân sách đúng cách

Một replica khai:

| Thành phần | Giá trị | Vai trò |
| --- | --- | --- |
| CPU request/limit | 100m/500m | Scheduling và CPU bandwidth |
| Memory request/limit | 256Mi/512Mi | Scheduling và memory hard ceiling |
| Ephemeral request/limit | 256Mi/1Gi | Scheduling local disk và Pod/container ephemeral budget theo kubelet support |
| Disk-backed emptyDir | 256Mi | Volume scratch riêng, dùng local disk |
| Memory-backed emptyDir | 64Mi | Tmpfs scratch, tính vào memory budget |
| Container writable rootfs | Read-only | Giảm viết bất ngờ vào root filesystem |
| Logs stdout/stderr | Thu thập bởi runtime/kubelet | Vẫn tiêu node storage, cần rotation |

Hai replicas **không chia sẻ cùng một emptyDir**; mỗi Pod có các volumes riêng theo vòng đời của nó. Kubelet có thể dùng tổng container limits làm ngân sách Pod local ephemeral nhưng không tự đặt hạn mức 1Gi cho PVC nào đó. Cần tính logs và dữ liệu scratch tăng đồng thời.

### 9.3. Không đặt emptyDir sizeLimit bằng tổng ephemeral limit theo thói quen

Nếu `limits.ephemeral-storage: 1Gi` và `emptyDir.sizeLimit: 1Gi`, Pod vẫn cần chỗ cho logs/writable layers, nên thực tế có thể bị evict sớm hơn nếu emptyDir chiếm gần 1Gi. Một cách phân bổ:

~~~text
Local ephemeral budget (giả định): 1 GiB per container
  Disk emptyDir planned peak:       256 MiB
  Container log planned budget:     128 MiB
  Writable-layer planned budget:    128 MiB
  Burst / accounting headroom:      ~512 MiB

These are planning allocations, not separate automatically enforced quotas.
~~~

Chỉ đặt `sizeLimit` riêng cho emptyDir. Logging rotation và application cleanup mới giới hạn các nguồn dữ liệu khác. Ví dụ số liệu trên nhằm dạy cách tính ngân sách, không phải một baseline bắt buộc mọi ứng dụng.

### 9.4. Init containers và sidecars cũng dùng dung lượng

Một init container giải nén model hoặc tải dependency vào emptyDir có thể dùng phần lớn volume trước khi app chạy. Sidecar đọc logs có thể tạo buffer riêng, cùng ghi vào volume hoặc stdout. Trước khi đặt ngân sách:

1. Kiểm tất cả regular containers, init containers và sidecars.
2. Xác định những container nào mount chung volume.
3. Đo peak temporary usage **trong quá trình startup**, không chỉ steady-state.
4. Kiểm backend image pulls/unpack cần node storage riêng.
5. Ghi những path cần giữ qua restart của container và dữ liệu phải mất khi Pod bị xóa.
6. Kiểm effective Pod resource accounting của phiên bản Kubernetes đang chạy.

### 9.5. Giới hạn ở container khác với chặn một tenant tạo nhiều Pods

Mỗi Pod dùng 500Mi có vẻ nhỏ, nhưng 100 Pods có thể dùng gần 50Gi local data chưa kể image cache/logs. Cần namespace ResourceQuota, RBAC, limit số Jobs/Pods, node placement và capacity planning ở tầng tenant.

## 10. ResourceQuota, LimitRange và chính sách tenant

### 10.1. ResourceQuota cho ephemeral storage

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: storage-lab-budget
  namespace: storage-lab
spec:
  hard:
    pods: "20"
    requests.cpu: "4"
    requests.memory: 8Gi
    requests.ephemeral-storage: 6Gi
    limits.ephemeral-storage: 12Gi
    persistentvolumeclaims: "6"
    requests.storage: 30Gi
~~~

Giải thích:

- `requests.ephemeral-storage` và `limits.ephemeral-storage` là quota theo tổng resource quantities của workload trong namespace theo API/admission implementation.
- `requests.storage` là **PVC requested storage**, không phải cùng resource với Pod ephemeral-storage.
- `persistentvolumeclaims` giới hạn số PVC objects, không thay storage backend capacity.
- `pods` giới hạn số Pods tính trong quota theo semantics API; không tự giới hạn số temp files.
- Quota không đảm bảo node luôn có đủ actual free space nếu requests/placement không phản ánh trạng thái hoặc image/log storage nằm ngoài quota.

Đừng dùng cùng con số cho tất cả namespaces mà không xét workload. CI builds, upload APIs và databases có nhu cầu rất khác nhau.

### 10.2. LimitRange để đặt defaults và bảo vệ khỏi cấu hình quá lớn

~~~yaml
# MẪU CẦN KIỂM API/ADMISSION VÀ POLICY CỦA CLUSTER THẬT.
apiVersion: v1
kind: LimitRange
metadata:
  name: container-ephemeral-budget
  namespace: storage-lab
spec:
  limits:
    - type: Container
      min:
        ephemeral-storage: 32Mi
      max:
        ephemeral-storage: 4Gi
      defaultRequest:
        ephemeral-storage: 128Mi
      default:
        ephemeral-storage: 1Gi
~~~

Kubernetes hỗ trợ LimitRange cho nhiều resource types, trong đó local ephemeral storage tùy API/kubelet/configuration. Khi kết hợp với ResourceQuota, hãy kiểm giá trị **được default thực tế sau admission** chứ không chỉ file trong Git. Nếu namespace quota yêu cầu request/limit mà app không khai, admission có thể default hoặc reject; xem version/policy.

### 10.3. Tại sao quota không thay filesystem enforcement?

Giả sử namespace được tạo 10 Pods có tổng limits.ephemeral-storage 10Gi. ResourceQuota có thể chặn việc tạo Pod thứ 11 nếu vượt quota, nhưng nó **không tự điều khiển cách mỗi Pod ghi file**, không chặn hostPath/PVC traffic theo cùng cách và không đảm bảo node storage luôn có 10Gi khả dụng.

Quản trị viên cần kết hợp:

- Scheduler resource requests và node allocatable.
- Kubelet local ephemeral storage tracking/eviction.
- Storage/backend quotas cho PVC và host-mounted filesystems.
- Namespace count/limits và RBAC admission.
- Giám sát disk/inodes, image cache và log growth.

### 10.4. Kiểm read-only ResourceQuota/LimitRange

~~~sh
# Chỉ trong namespace được cấp quyền đọc.
kubectl -n storage-lab get resourcequota
kubectl -n storage-lab describe resourcequota storage-lab-budget
kubectl -n storage-lab get limitrange
kubectl -n storage-lab describe limitrange container-ephemeral-budget
~~~

Kết quả `used` và `hard` phản ánh các quantities/objects được quản lý tại API, **không phải dung lượng vật lý thực của mọi file** trên node. Muốn xem actual usage phải kết hợp metrics.

### 10.5. Tác động khi quotas bị cấu hình quá thấp

Quota thấp có thể ngăn rollout, HPA scale-out hoặc tạo Job khôi phục. Một `LimitRange` default ephemeral limit nhỏ có thể làm ứng dụng bị eviction dù nó không đổi image hay payload. Khi thay quota cần:

1. Dự đoán nhu cầu theo peak/replicas.
2. Kiểm canary và failover capacity.
3. Xem thực tế các defaulted Pod specs.
4. Có rollback/exception quy định trước.
5. Theo dõi denied admission và workload Pending/failed creation.

Chính sách quá chặt mà không có headroom đôi khi tự tạo nguy cơ availability tương đương một lỗi DoS.

## 11. Persistent volumes: capacity/quotas khác local ephemeral storage

### 11.1. PVC là yêu cầu về persistent storage

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: reports-data
  namespace: storage-lab
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: lab-storage
  resources:
    requests:
      storage: 5Gi
~~~

PVC `requests.storage: 5Gi` yêu cầu volume capacity thông qua StorageClass/CSI/static PV binding. **Không được hiểu** đây là Pod ephemeral budget và cũng không suy rằng backend sẽ luôn từ chối byte ghi thứ 5Gi một cách chính xác. Filesystem quota, block provisioning, filesystem overhead/reserved space và backend semantics quyết định effective usable capacity. `ReadWriteOnce` không đồng nghĩa chỉ một Pod trên toàn cluster có thể đọc/ghi trong mọi trường hợp; access mode có semantics theo node/driver, cần đối chiếu workload use.

### 11.2. Volume mount vào app

~~~yaml
volumes:
  - name: persistent-data
    persistentVolumeClaim:
      claimName: reports-data
containers:
  - name: app
    image: registry.example.test/lab/app@sha256:<DIGEST>
    volumeMounts:
      - name: persistent-data
        mountPath: /data/reports
~~~

Đây là fragment dành cho Pod spec, không phải manifest độc lập có thể apply. Khi app ghi `/data/reports`, dữ liệu đi tới PVC backend thay vì container writable layer tại mount đó. `limits.ephemeral-storage` của app không tự giới hạn capacity PVC.

### 11.3. PVC đầy gây `ENOSPC` theo đường riêng

Nếu backend/filesystem của PVC hết dung lượng:

- File writes/migrations có thể thất bại.
- Database hoặc application transaction có thể bị lỗi/partial writes.
- Tính khả dụng và integrity có thể bị ảnh hưởng.
- Pod có thể vẫn không `Evicted` vì local ephemeral limit.
- Kubelet `DiskPressure` của node không nhất thiết tăng khi PVC là remote/network storage.

Để điều tra phải biết mount path, volume ID, CSI driver, capacity, filesystem free bytes/inodes và backend quota, không chỉ kiểm `df -h /` của container.

### 11.4. Mở rộng PVC và tác động vận hành

PVC volume expansion phụ thuộc `StorageClass.allowVolumeExpansion`, CSI/backend support và filesystem resize behavior. Không tự patch `spec.resources.requests.storage` trên production chỉ vì một tutorial; cần backup/snapshot, approval, chi phí, storage quota và kiểm filesystem resize theo runtime/version. Mở rộng capacity **không chữa leak/unbounded retention**; nếu nguồn ghi vô hạn, volume lớn hơn chỉ trì hoãn lần đầy tiếp theo.

### 11.5. Reclaim policy và xóa PVC

Khi xóa PVC/Pod, số phận storage phụ thuộc PV reclaim policy (`Retain`/`Delete`), CSI và lifecycle controller. Dữ liệu persistent **không tự được xóa an toàn** chỉ vì Pod bị xóa. Ngược lại, xóa PVC khi PV có Delete policy có thể kích hoạt xóa volume; đây là thao tác có nguy cơ mất dữ liệu.

Không chạy:

~~~text
kubectl delete pvc --all
kubectl delete pv --all
rm -rf /data/reports
~~~

Trên production theo một runbook “giải phóng dung lượng” thiếu kiểm chứng. Phải xác định owner, backup, legal hold, encryption key lifecycle và dữ liệu cần giữ.

### 11.6. Snapshots, backups và retention

Snapshots/backups là nguồn tiêu storage ở backend riêng:

- Snapshot không nhất thiết chiếm bằng full volume size; tính phí theo block changes/provider semantics.
- Snapshot retention có thể giữ dữ liệu đã “xóa” trong filesystem ứng dụng.
- Backup copies có thể sống ở object storage khác region/account.
- Encryption/key lifecycle ảnh hưởng khả năng restore và xóa an toàn.
- Một volume có quota tại namespace Kubernetes vẫn có thể gây tăng chi phí/storage ở snapshot bucket/backend.

Thiết kế retention phải tính **active PVC + snapshots + backups + replicas**, không chỉ trạng thái `df` trong Pod.

### 11.7. CSI driver và filesystem metrics

Một số CSI drivers expose `kubelet_volume_stats_capacity_bytes`/`available_bytes`/`used_bytes` hoặc những metrics volume stats tương đương qua kubelet. Có môi trường không có metrics do driver/capability/storage type. Thiếu metric không chứng minh PVC không tốn dung lượng; cần backend monitoring/CSI metrics riêng.

### 11.8. StorageClass và QoS

Volume capacity 5Gi không cho biết 5Gi đủ **IOPS/throughput** cho application. Cloud block storage, shared filesystem và local PV có cơ chế performance khác, có thể cần chọn tier hoặc throughput provision riêng. Nếu một Pod ghi log tần suất cao vào PVC, có thể vừa đầy storage vừa gây I/O contention cho các Pods cùng backend. Hạn mức capacity và I/O phải được xét độc lập.

## 12. Node disk pressure: nodefs, imagefs, containerfs và kubelet eviction

### 12.1. Node có thể có nhiều filesystems

Một Kubernetes node có thể dùng:

- **nodefs:** filesystem chứa kubelet data, logs và một số local ephemeral paths theo layout.
- **imagefs:** filesystem dành cho container images/read-only layers, khi container runtime hỗ trợ phân tách.
- **containerfs:** filesystem riêng cho writable container layers trong một số kiến trúc/kubelet/runtime versions.

Không phải cluster nào cũng có đủ ba filesystems tách biệt. Các tín hiệu và hành vi kubelet liên quan `nodefs.available`, `imagefs.available`, `containerfs.available`, số inodes trống và hình thức garbage collection có thể thay theo version và feature support. Trước khi viết runbook, **xác định filesystem layout thực**, không suy từ tên đường dẫn của một node khác.

### 12.2. Vấn đề “node còn disk, sao vẫn DiskPressure?”

Ví dụ host có hai partitions:

~~~text
/               100Gi, 60Gi free
/var/lib/...      20Gi, 0.5Gi free (runtime/container image storage)
~~~

Filesystem thứ hai gần đầy có thể khiến pull image hoặc tạo writable layer lỗi, dù `df -h /` còn nhiều chỗ. Ngược lại, nodefs chứa logs/emptyDirs có thể đầy trong khi imagefs còn dư. Các labels “disk” trên dashboard cần gắn device/mount rõ.

### 12.3. Kubelet xử lý storage pressure thế nào?

Theo cấu hình và hỗ trợ của cluster, kubelet có thể:

1. Theo dõi signals free bytes/inodes của filesystems liên quan.
2. Bật Node condition `DiskPressure` khi đạt thresholds.
3. Garbage collect dead containers/unused images theo policy.
4. Evict Pods để giải phóng storage khi cần, theo ranking liên quan priority, requests, actual usage và loại pressure.
5. Phát events `Evicted`/node condition và yêu cầu controllers phục hồi workloads.

**Không khẳng định luôn biết Pod nào bị evict trước** chỉ từ QoS class. Storage-pressure eviction ranking cần đọc Kubernetes version/eviction policy, Pod Priority, usage vs requests và signal thực; nó khác container memory OOM kill.

### 12.4. Node image garbage collection không phải giải pháp vô hạn

Kubelet có thể garbage collect images không dùng theo thresholds. Nhưng:

- Hình ảnh đang được tham chiếu bởi running Pods không thể tùy tiện xóa.
- Cần chỗ để tải/unpack image mới trước khi rollout.
- Pull storm có thể tạo pressure dù GC hoạt động.
- Log/temp/PVC writes có thể tăng nhanh hơn GC.
- Node có rất ít headroom vẫn có thể gặp outage khi kubelet cố reclaim.

Cần scale/capacity/retention policy và giám sát, không chỉ giảm một threshold.

### 12.5. Trước khi điều chỉnh kubelet eviction thresholds

Thay `evictionHard`, `evictionSoft`, image GC thresholds hoặc log rotation là **thay đổi node-level**. Cần SRE/platform review, biết filesystem signals, reserved capacity, node version, workload density và impact tới availability. Một ngưỡng quá thấp gây eviction quá nhiều; một ngưỡng quá lỏng có thể để node cạn chỗ trước khi kịp cứu.

Không dùng `--eviction-hard=...` trong một bài lab không có node cô lập. Các giá trị và tên options phụ thuộc kubelet version/configuration, nên không copy “chuẩn” chung mà không đo.

### 12.6. DiskPressure có thể cản cả điều tra

Khi nodefs/imagefs hết chỗ:

- Không tạo được container mới hoặc Pod debugging tool.
- Không ghi được kubelet/container logs.
- Runtime metadata/CRI operations lỗi.
- PVC local-path trên cùng disk có thể lỗi theo.
- Scheduler/eviction đưa workloads sang nodes khác, có thể gây hiệu ứng dây chuyền.

Vì vậy log/metrics cần được ship ra hệ thống phù hợp và có retention; một node đầy disk chính là lúc local telemetry dễ mất nhất.

## 13. Log rotation và kiểm soát log storm

### 13.1. “Ghi stdout” không có nghĩa “không tốn đĩa”

Ứng dụng container thường ghi log qua stdout/stderr thay vì file `/var/log/app.log`. Đây là thông lệ tốt giúp platform thu thập logs, nhưng log content vẫn có thể được runtime/kubelet ghi xuống host filesystem, giữ buffer hoặc ship tới collector. Nếu app log một lỗi vài chục nghìn lần mỗi phút, node có thể cạn dung lượng **dù application rootfs read-only**.

### 13.2. Docker log drivers và rotation

Docker hỗ trợ nhiều logging drivers, với đặc điểm khác nhau:

- `json-file`: ghi records thành files; cần cấu hình rotation phù hợp. Trong nhiều thiết lập Docker, mặc định `json-file` có thể không được xoay vòng theo mong muốn nếu không đặt limits.
- `local`: Docker quản lý dạng lưu trữ/rotation riêng với defaults phụ thuộc phiên bản, thường được khuyến nghị cho local disk retention nếu tương thích.
- `journald`: đi qua journal host và lifecycle của journald.
- Remote drivers/plugins: buffering, retry và drop/backpressure có thể gây disk/memory pressure nếu backend không khả dụng.

Ví dụ Docker CLI cho container lab:

~~~sh
# CHỈ MẪU, không chạy với image placeholder.
docker run --rm \
  --log-driver=json-file \
  --log-opt max-size=10m \
  --log-opt max-file=3 \
  registry.example.test/lab/approved-api@sha256:<DIGEST>
~~~

Chú ý: `max-size`/`max-file` là options riêng của logging driver; không giả định chúng hoạt động cho mọi driver. Cần kiểm Docker version, options hợp lệ và logging behavior. Tổng disk usage còn có metadata/rotation overhead, nhiều containers, daemon logs và collector buffers.

### 13.3. Kubernetes log rotation

Kubelet có cấu hình quản lý container log rotation, thường thông qua các knobs như `containerLogMaxSize` và `containerLogMaxFiles` tùy kubelet config/version. Các giá trị này thường là policy node-level, **không nằm trong Pod `resources.limits.ephemeral-storage` như một “giới hạn file log đơn lẻ”**.

Một chiến lược:

1. Ứng dụng log có cấu trúc, không log secrets/PPI.
2. Giảm tần suất log trùng lặp bằng sampling/deduplication.
3. Kubelet/runtime xoay vòng logs, giữ dung lượng local có giới hạn.
4. Collector chuyển logs đến backend có rate/retention/quota.
5. Alert log write rate và errors, không chỉ total used bytes.
6. Khi backend unavailable, có bounded buffering và policy drop/backpressure rõ ràng.

**Thông tin kỹ thuật quan trọng:** số file log tối đa và max size mỗi file không mặc định giới hạn toàn bộ storage của workload do có nhiều containers, logs khác, emptyDir, image store và buffered queues.

### 13.4. Logging storm có thể do liveness probe và retry

Một ứng dụng lỗi kết nối DB có thể log stack trace cho **mỗi retry**, health probe thất bại làm restart liên tục, Pod tạo thêm logs và downstream nhận nhiều connections. Nếu chỉ tăng log quota, sự cố vẫn tồn tại.

Nguyên nhân gốc cần sửa có thể là:

- Backoff có jitter và retry budget.
- Circuit breaker/bounded queue.
- Health/startup probes đúng trạng thái và timing.
- Suppression/deduplication log không chứa dữ liệu nhạy cảm.
- Giới hạn số concurrent requests/jobs.
- Capacity/recovery của dependency.

### 13.5. Vì sao không xóa trực tiếp runtime log files khi đang chạy?

Nếu xóa file đang được process/runtime mở, bytes có thể chưa được trả về filesystem vì file descriptor còn sống. Việc thao tác trực tiếp lên files do kubelet/container runtime quản lý có thể làm hỏng log rotation, mất forensic data hoặc ảnh hưởng daemon. Chọn policy-native rotation, giới hạn nguồn log và controlled restart khi cần.

### 13.6. Phân biệt audit logs và debug logs

Đừng tắt hết logs khi DiskPressure mà chưa đánh giá tác động bảo mật:

| Dạng log | Giá trị | Giảm dung lượng phù hợp |
| --- | --- | --- |
| Application debug | Chẩn đoán development | Tắt ở production hoặc sampling có mục tiêu |
| Error logs | Root-cause detection | Deduplicate, rate limit theo error fingerprint |
| Access logs | Phát hiện abuse/trace requests | Structured sampling/retention có policy |
| Security/audit events | Điều tra truy cập và thay đổi | Ship sớm tới immutable/managed backend, giữ theo compliance |
| Metrics collector logs | Trạng thái telemetry | Log level thích hợp, bounded local buffer |

Giảm log phải giữ **khả năng truy vết hành vi nguy hiểm và audit obligations**; không biến “khắc phục đĩa đầy” thành mất bằng chứng.

## 14. Dữ liệu tạm: quyền truy cập, đường dẫn và vòng đời

### 14.1. Dữ liệu tạm có thể nhạy cảm

`/tmp` hoặc `emptyDir` có thể chứa:

- File upload chưa qua kiểm tra mã độc.
- Extracted archives và intermediate content.
- PDF/report chứa dữ liệu cá nhân.
- Tokens được app vô tình ghi ra file.
- Job state hoặc private source artifacts.

Dù tạm thời, nó vẫn là dữ liệu cần phân loại theo confidentiality/integrity/retention. Nếu logs hoặc core dumps ghi lại path/file contents, dữ liệu nhạy cảm có thể sống lâu hơn Pod.

### 14.2. Tạo file tạm an toàn

Không tạo tên file dễ đoán bằng cách nối trực tiếp input do client kiểm soát vào path:

~~~python
# ANTI-PATTERN: path không được kiểm có thể thoát khỏi thư mục dự định.
def unsafe_tmp_path(root, supplied_filename):
    return root + "/" + supplied_filename
~~~

Một cách an toàn hơn trong Python là dùng thư viện chuẩn tạo thư mục/file duy nhất với mode phù hợp, sau đó giới hạn kích thước và cleanup:

~~~python
from pathlib import Path
from tempfile import TemporaryDirectory

# Chỉ ví dụ; thực thi trong lab với /work/tmp là writable mount được cấp.
root = Path("/work/tmp")
with TemporaryDirectory(prefix="upload-", dir=root) as temp_dir:
    target = Path(temp_dir) / "content.bin"
    # Dữ liệu đầu vào đã được application giới hạn kích thước.
    data = b"lab-data"
    if len(data) > 1024 * 1024:
        raise ValueError("payload too large")
    with target.open("xb") as f:
        f.write(data)
    # Xử lý dữ liệu theo policy, không tự thực thi nội dung upload.
# TemporaryDirectory tự dọn sau khi ra khỏi context bình thường.
~~~

Trong production còn cần guardrails với **streaming upload**: ví dụ trên nhận `data` đã nằm trong RAM, không thể tự ngăn một attacker gửi stream vô hạn trước bước size check. Giới hạn ở gateway, middleware và streaming read loop, cùng giới hạn số concurrent uploads; không tin chỉ vào HTTP Content-Length do client khai.

### 14.3. Chống path traversal và symlink race

Không lấy path từ client rồi ghi trực tiếp vào root/temporary volume:

~~~text
Input path: ../../other-tenant/secret.json
Ứng dụng ngây thơ: /work/tmp + input
=> Có thể đi ngoài phạm vi dự định nếu thiếu validation.
~~~

Khi cần thao tác với filename từ client:

- Dùng generated opaque IDs thay tên file client trong path lưu trữ.
- Chuẩn hóa và kiểm containment, nhưng cẩn trọng TOCTOU/symlink attacks.
- Sử dụng OS APIs có flags phù hợp (`O_NOFOLLOW`, `openat2` với constraints nơi được hỗ trợ) nếu attacker có khả năng thay đường dẫn; không chỉ phụ thuộc string prefix.
- Phân quyền directories theo UID/GID và tenant, tránh shared world-writable paths không kiểm.
- Không theo symlinks/hardlinks do untrusted producer kiểm soát để ghi dữ liệu nhạy cảm.
- Chặn archive entries có absolute paths, `..`, symlinks hoặc device files theo threat model.

Nguy cơ “đầy đĩa” và “ghi nhầm file” thường đi kèm khi xử lý archive/upload; quota bytes không thay bảo vệ filesystem traversal.

### 14.4. Giới hạn upload trước khi ghi

Một API có thể cần nhiều lớp:

1. Gateway/Ingress `max request body size` phù hợp.
2. Authentication và per-user/per-tenant byte quota.
3. Streaming read kiểm **actual bytes**, không chỉ client headers.
4. Concurrency limits và timeout.
5. Validation content type/schema/signature và malware scanning nếu phù hợp.
6. Archive decompression ratio, max entries, max extracted bytes và max recursion depth.
7. Disk budget theo operation + free-space safety check.
8. Cleanup on success/failure/cancel, bao gồm background sweeper.

Disk quota ở Pod có thể là lớp cuối cùng, nhưng app vẫn nên **trả 413/429/507 hoặc error code phù hợp** một cách kiểm soát, thay vì để node bị evict và gián đoạn mọi người dùng.

### 14.5. Độ bền và atomic writes

Với dữ liệu có giá trị:

- Ghi vào temp file cùng filesystem nếu muốn atomic rename theo filesystem semantics.
- Khi yêu cầu durability, cần flush/fsync và storage backend behavior phù hợp, không chỉ rename.
- Không giả định atomic rename giữa hai mounts/filesystems.
- Kiểm return values và xử lý `ENOSPC`/`EDQUOT`/`EIO`.
- Tránh xóa file cũ trước khi xác minh file mới hoàn chỉnh.
- Với PVC/database, dùng transactional storage/backup design tương ứng.

Đừng nhầm **disk temp** (dữ liệu mất được) với **staging của dữ liệu quan trọng** (cần atomicity/durability). Một temp path sai loại storage có thể làm mất dữ liệu khi Pod evict.

### 14.6. Tối thiểu hóa quyền để hạn chế blast radius

- Chạy process non-root với UID/GID nhất quán.
- Rootfs read-only nếu app hỗ trợ.
- Writable mounts riêng đúng path, đúng size và quyền.
- Không mount host `/var/lib/kubelet`, Docker socket hay filesystem root.
- Dùng namespace/storage owner để tách tenants.
- Không share một emptyDir giữa app và sidecar không đáng tin nếu không có nhu cầu.
- Với PVC, dùng access modes, filesystem ACL/permissions và storage backend encryption/quota phù hợp.

Storage permission controls và capacity controls bổ sung nhau: process có quyền ghi rất rộng vẫn nguy hiểm ngay cả khi 1Gi quota, vì nó có thể **xóa/sửa dữ liệu quan trọng trong phạm vi 1Gi**.

## 15. Quan sát dung lượng: chọn đúng metrics và đường dẫn

### 15.1. Các lớp telemetry

| Lớp | Cần xem | Những gì không tự được chứng minh |
| --- | --- | --- |
| Application | Temporary bytes/files, uploads/s, cleanup failures, queued jobs | Node free bytes, image store usage |
| Container rootfs/logs | Writable-layer/log bytes, image size, log write rate | PVC capacity, tất cả host logs |
| Pod ephemeral | Kubelet local ephemeral storage usage nếu hỗ trợ | Tự bao phủ hostPath/PVC/tmpfs memory |
| Node filesystems | `nodefs`/`imagefs`/`containerfs` free bytes/inodes, pressure | Mọi filesystem remote/backend |
| PVC/CSI | Used/capacity/available, volume errors, backend limits | Container log/emptyDir usage |
| Storage backend | IOPS, bandwidth, latency, snapshots, quotas/cost | App code path gây ra data growth |
| Security/audit | Actor, API/path, image digest, deployment changes | Mọi nguyên nhân nếu logs bị mất |

**Một dashboard “Disk: 70%” không đủ** nếu không biết filesystem, bytes/inodes, người dùng, thời điểm, tốc độ tăng và liên hệ với workloads.

### 15.2. Các lệnh an toàn trên Kubernetes

~~~sh
# READ-ONLY trong namespace/node có quyền.
kubectl -n storage-lab get pods -o wide
kubectl -n storage-lab describe pod <LAB_POD_NAME>
kubectl -n storage-lab get pvc
kubectl -n storage-lab describe pvc <LAB_PVC_NAME>
kubectl describe node <LAB_NODE_NAME>
~~~

Ở output:

- `describe pod` có events về eviction, container termination, resource declarations.
- `describe node` có Node conditions (`DiskPressure`), allocatable/capacity và events.
- `describe pvc` có storage request/status/capacity, binding và CSI details.
- Không có metric thực trong Pod YAML để kết luận file usage bao nhiêu; cần telemetry khác.

Các lệnh chỉ có hiệu lực trên resources được cấp quyền, không tự tạo hay sửa. Không paste raw application env/Secret values vào ticket công khai.

### 15.3. Metrics Prometheus thường gặp

Tùy kubelet/cAdvisor/node exporter/CSI driver và phiên bản:

- `node_filesystem_avail_bytes`, `node_filesystem_size_bytes`: khả dụng/tổng capacity theo mount/device.
- `node_filesystem_files_free`, `node_filesystem_files`: inodes free/total nếu export.
- `container_fs_usage_bytes`: filesystem usage theo container khi cAdvisor có/đo được, nhưng cần kiểm labels/scope.
- `kubelet_volume_stats_used_bytes`/`capacity_bytes`/`available_bytes`: PVC/volume stats nơi CSI/kubelet cung cấp.
- Kubelet eviction-related metrics và Kubernetes Pod events/Node conditions.
- Metrics riêng của app: `temp_files_bytes`, `temp_files_total`, `upload_bytes_total`, `cleanup_failures_total` (tên ví dụ, **không phải metrics chuẩn có sẵn**).

Không viết alert bằng một series rồi mặc định cluster chắc chắn có metric đó. Xác định exporter, labels, filesystem mapping, scrape interval và coverage. Nếu metric biến mất, cảnh báo “no data” riêng chứ không coi 0 usage.

### 15.4. Theo dõi tốc độ tăng

Giả sử:

~~~text
09:00 /work/tmp = 100Mi
09:10 /work/tmp = 300Mi
09:20 /work/tmp = 500Mi
~~~

Tốc độ tăng trung bình ~20Mi/phút. Nếu volume có ngưỡng 1Gi và tăng tuyến tính, thời gian đến ngưỡng có thể ~26 phút từ 09:20 trong mô hình giản lược. Tuy nhiên, bursts, concurrent jobs, cleanup và filesystem overhead làm dự báo thay đổi. Dùng **rate of change + headroom + SLO**, không chỉ alert ở 95% capacity.

### 15.5. Pressure signals khác Pod usage

Một Pod có local ephemeral usage thấp nhưng node `DiskPressure=True` có thể do:

- Images/unused layers khác.
- Host journald, kubelet logs, collector spool.
- Pod khác đang dùng disk-backed emptyDir/logs.
- Build cache hoặc volumes trên cùng filesystem.
- Inodes cạn.
- Storage layout chia partitions, một filesystem riêng bị đầy.

Phải kiểm node filesystem được báo pressure và correlate với Pod/daemon storage usage. Không evict Pod nhỏ bừa bãi khi nguồn ở host image cache hoặc một agent khác.

### 15.6. Đo path một cách hạn chế

Trong container/VM lab có quyền:

~~~sh
# READ-ONLY; mỗi path phải là mount riêng đã biết.
df -h /work/tmp
df -i /work/tmp
du -sh /work/tmp

# Kiểm kiểu filesystem/mount khi tool có sẵn.
mount | grep '/work/tmp'
~~~

`du` đếm những files nhìn thấy trong directory tree, còn `df` tính blocks của filesystem; chúng không bắt buộc bằng nhau do files khác trên cùng filesystem, reservations, sparse files, snapshots và deleted-but-open files. Trên filesystem lớn, `du` có thể tốn I/O; không chạy quét sâu toàn bộ host vào giờ cao điểm.

### 15.7. SLO cho disk pressure

Một số mục tiêu có ý nghĩa:

- Có headroom tối thiểu cho image pulls/rollouts ngay khi peak.
- Log rotation/retry buffers không vượt budget sau khi backend logging ngừng hoạt động trong khoảng sự cố dự kiến.
- Tỷ lệ Pods `Evicted` vì local storage dưới ngưỡng tổ chức.
- Thời gian từ phát hiện tăng disk usage tới owner triage.
- Không có temporary data orphan quá TTL đã công bố.
- PVC capacity forecast và test restore/expansion cho stateful services.
- Inode monitoring bao phủ đúng filesystem có nhiều files nhỏ.

Không chọn một con số “tốt nhất” cho mọi workloads: batch, API, database và untrusted CI có risk/capacity profiles khác.

## 16. Thiết kế capacity và ngân sách lưu trữ theo ứng dụng

### 16.1. Đặt ngân sách cho từng nguồn dữ liệu

Một API tạo report cần:

| Hạng mục | P95/peak theo đo đạc minh họa | Budget đề xuất để tính toán |
| --- | ---: | ---: |
| File tạm đang xử lý | 120Mi / 240Mi | 320Mi |
| Container logs | 30Mi / 60Mi | 128Mi |
| Writable layer/cache nhỏ | 20Mi / 50Mi | 128Mi |
| Other overhead/headroom | Chưa đầy đủ | 448Mi |
| **Tổng Pod ephemeral budget minh họa** | — | **1024Mi = 1Gi** |

Đây là **planning allocation**, không phải Kubernetes tự tạo bốn quota độc lập. Nếu `emptyDir.sizeLimit` đặt 320Mi, logs vẫn có thể tăng do runtime; hard cap ở 1Gi có thể dẫn đến Pod eviction theo kubelet accounting. Tính budget cần đo startup, batch peak và sidecar/background jobs.

### 16.2. Từ một Pod tới cả Deployment

Giả sử `12` replicas, mỗi Pod local ephemeral limit `1Gi` và request `256Mi`:

\[
12 \times 256\text{ MiB} = 3072\text{ MiB} = 3\text{ GiB requests}
\]

\[
12 \times 1\text{ GiB} = 12\text{ GiB total limits}
\]

**Ý nghĩa:** scheduler xét các effective requests/constraints, không cấp trước 12Gi vật lý; nếu tất cả Pods dùng gần limit cùng lúc, node pool phải có đủ headroom phù hợp. HPA scale từ 12 lên 30 Pods làm **tổng limit lý thuyết 30Gi**, chưa kể logs, image pulls, old Pods trong rolling update, DaemonSets và system services.

### 16.3. Rollout có thể dùng storage gấp đôi tạm thời

Kubernetes Deployment rolling update có thể chạy old/new ReplicaSets song song theo `maxSurge`/`maxUnavailable`, khiến:

- Extra Pods cùng tạo logs/emptyDirs.
- Node kéo image mới, unpack layers trước khi image cũ được GC.
- Pre-warming caches trong Pods mới tiêu thêm local disk.
- Application tạm lưu upload nhiều phiên bản.
- Khi rollback, cần giữ image/layers và có chỗ cho Pods cũ.

Capacity review phải dùng **peak rollouts/failover**, không chỉ số steady-state replicas. Một node còn 5Gi trống có thể không đủ để pull image 3Gi và start batch Pods mới.

### 16.4. Tính năng lực node không chỉ từ `df -h`

Một node có nominal 100Gi local disk, nhưng:

~~~text
Root/system reserved + filesystem overhead: 15Gi
Image store active/rollback releases:       25Gi
Kubelet/runtime logs & state baseline:       10Gi
DaemonSets/agents/host buffering:             5Gi
Headroom for pressure/rollouts:              15Gi
Remaining planning capacity:                 30Gi
~~~

Số liệu hoàn toàn giả định; thực tế còn phụ thuộc disk split/nodefs/imagefs, filesystem size/inodes, registry image size, CSI local volumes và cluster autoscaler behavior. Không dùng phép trừ trên làm công thức chính xác cho mọi node; đây là cách **liệt kê phần chiếm chỗ đã biết** và tránh dựa vào tổng dung lượng danh nghĩa.

### 16.5. Thời gian đến đầy disk

Một volume hiện còn 2Gi, tốc độ tăng dữ liệu tạm trung bình 50Mi/phút và **không có cleanup**:

\[
\text{Minutes to full} \approx \frac{2048\text{ MiB}}{50\text{ MiB/min}} = 40{,}96\text{ phút}
\]

Nhưng nếu usage có burst, logs tăng đồng thời hoặc node eviction threshold cao hơn 0, alert phải đến **sớm hơn** giá trị này. Một ứng dụng có thể phải giảm nhận request khi còn 20% free để bảo toàn khả năng rollback/backup, tùy business SLO.

### 16.6. Budget cho inode riêng

Nếu mỗi request tạo 200 temporary files và một Pod xử lý đồng thời 100 requests, peak có thể là **20.000 files** chỉ từ workload đó, chưa kể log/cache/metadata. Nếu filesystem có 100.000 inodes free ở thời điểm peak, một ít concurrency thay đổi đã có thể gây pressure. Không suy từ bytes/filesize trung bình rằng inode chắc chắn đủ; cần đo file count và inode availability trên filesystem thực.

### 16.7. Đánh đổi giữa quota và availability

| Thiết kế | Điểm mạnh | Rủi ro/điều kiện |
| --- | --- | --- |
| Limit local ephemeral chặt | Ngăn Pod chiếm node storage quá nhiều theo kubelet support | Pod dễ bị evict nếu usage spike hợp lệ |
| Disk emptyDir nhỏ | Hạn một vùng scratch | App lỗi/evict nếu unbounded file/temp |
| Tmpfs thay disk emptyDir | Giảm writes lên node disk, I/O có thể nhanh hơn | Tăng memory/OOM risk |
| PVC cho dữ liệu quan trọng | Có lifecycle/backup/CSI | Quota backend, data loss/cost và I/O contention |
| Object storage cho uploads | Giảm local persistence | Egress, identity, consistency, cost và retry buffers |
| Read-only rootfs + named writable mounts | Giảm write surface, dễ kiểm paths | Compatibility/permissions, writable mounts vẫn có thể đầy |
| Log rotation/sampling | Giảm log storm và giữ headroom | Nếu cấu hình sai có thể thiếu evidence cho điều tra |

Không có một giá trị quota tốt cho mọi workloads. Security reviewer cần xem traffic profile, attack prerequisites, data sensitivity, recovery time và SLO.

## 17. Mười tình huống điển hình gây đầy đĩa hoặc mất dữ liệu

Tất cả tình huống đều giả định, dùng để phân tích phòng thủ. Không có yêu cầu tấn công endpoint hoặc thử phá filesystem.

### 17.1. Kịch bản A — Upload không giới hạn

**Bối cảnh:** API cho phép multipart uploads, file được stream vào `/tmp/upload-*` trong writable layer trước khi validation. Không có max body size, per-tenant quota hoặc cleanup sau khi request timeout.

**Rủi ro:** một actor có quyền gửi requests có thể dùng disk của node đến khi Pod evicted hoặc filesystem full. Dữ liệu có thể nằm lại trong temp path khi application crash.

**Khắc phục:** giới hạn actual streamed bytes, concurrent uploads, timeout/rate limit; chuyển staging sang bounded emptyDir, cleanup on abort, temporary files unique và monitoring. Quota Pod là lớp cuối, không thay input validation.

### 17.2. Kịch bản B — Zip bomb/decompression amplification

**Bối cảnh:** file archive nhỏ được extract vào `emptyDir`; ứng dụng không kiểm số entries hoặc expanded size.

**Rủi ro:** rất nhiều bytes/files sinh ra nhanh, tiêu disk/inodes/CPU. Nếu chuyển tmp sang tmpfs, có thể thay DiskPressure bằng OOM.

**Khắc phục:** max expanded bytes, max entry count, recursion depth, path traversal/symlink handling, execution time và concurrent extract limits; không giải nén dữ liệu không tin cậy với đặc quyền host.

### 17.3. Kịch bản C — Log storm và collector không gửi được

**Bối cảnh:** worker retry DB theo vòng lặp, mỗi lần tạo stack trace; logging backend outage khiến collector spool ra local disk.

**Rủi ro:** dù rootfs read-only, runtime logs và collector spool vẫn tăng; nhiều Pods cùng làm nodefs đầy. Telemetry có thể mất khi node bị DiskPressure.

**Khắc phục:** bounded retries, log sampling, rotation cả runtime và collector, remote buffering policy, alert rate tăng và bảo toàn audit logs.

### 17.4. Kịch bản D — Job tạo nhiều file nhỏ

**Bối cảnh:** batch process chia mỗi record thành một file JSON nhỏ trong `/work/tmp`.

**Rủi ro:** inode exhaustion gây `ENOSPC` trước khi disk bytes gần đầy, image pulls và other jobs có thể bị ảnh hưởng.

**Khắc phục:** aggregate/batched files, cleanup/retention, monitor inode usage, giới hạn files per request/job và tránh quét xoá bừa bãi trên shared host.

### 17.5. Kịch bản E — Docker volume không được cleanup

**Bối cảnh:** developer CI tạo named volume cho mỗi PR. Container dùng `--rm` sau test nhưng named volumes vẫn tồn tại.

**Rủi ro:** disk dùng cho Docker volumes tăng theo số PR; `docker system df` cho thấy volume growth trong khi container count thấp.

**Khắc phục:** quản lý ownership/labels và TTL ở CI, cleanup đúng volumes được tạo bởi job, không dùng `docker volume prune` trên shared daemon; tách cache/runner.

### 17.6. Kịch bản F — PVC database đầy, Pod ephemeral vẫn ổn

**Bối cảnh:** database ghi vào PVC 20Gi, không có retention hoặc archive plan. `limits.ephemeral-storage: 1Gi` không bị chạm.

**Rủi ro:** database trả `ENOSPC`, có thể ngừng ghi, transaction fail và yêu cầu restore. Pod không bắt buộc bị `Evicted` vì lỗi nằm ở persistent storage.

**Khắc phục:** PVC/backend capacity alerts, DB retention/compaction strategy, backup/snapshot, expansion theo CSI policy, transaction integrity tests. Không tăng Pod ephemeral limit như một biện pháp sai lớp.

### 17.7. Kịch bản G — HostPath trong privileged Pod làm đầy node

**Bối cảnh:** job ghi vào hostPath trên phân vùng chứa kubelet/runtime logs. Nó có quyền ghi rộng và không có quota host filesystem.

**Rủi ro:** nodefs đầy, ảnh hưởng nhiều workloads. Nếu Pod còn privileged/host capabilities, hậu quả bảo mật vượt resource exhaustion.

**Khắc phục:** loại hostPath không cần, dùng emptyDir/PVC được quản lý, giảm quyền Linux/RBAC, node pool isolation và filesystem quota/monitoring.

### 17.8. Kịch bản H — Deleted-but-open file che dữ liệu thật

**Bối cảnh:** app xóa một log/tệp tạm lớn nhưng vẫn giữ file descriptor mở. `du` trên thư mục giảm, `df` không lấy lại free bytes tương ứng.

**Rủi ro:** operator tưởng đã cleanup xong nhưng filesystem tiếp tục thiếu chỗ; kubelet directory-scanning metrics có thể không phản ánh hết.

**Khắc phục:** xác định open descriptors trên lab/host có quyền, đóng/restart service có kiểm soát, sửa app flush/close và chọn monitoring chính xác theo filesystem.

### 17.9. Kịch bản I — Pull nhiều image lớn khi rollout

**Bối cảnh:** các Pods mới cần image multi-gigabyte, node storage chỉ còn vài GiB. Image GC chưa có đủ unused images để dọn.

**Rủi ro:** `ImagePullBackOff`/image unpack errors, rollout stuck, disk pressure và mất chỗ rollback.

**Khắc phục:** giảm image size/multi-stage build, pin approved digest, image lifecycle, node capacity, rolling update surge plan và registry caching chuẩn; không xóa running images thủ công.

### 17.10. Kịch bản J — Tăng quota để chữa đầy disk nhưng không chữa nguồn ghi

**Bối cảnh:** support liên tục tăng PVC/emptyDir limit khi job lưu history vô hạn.

**Rủi ro:** vấn đề tái phát, chi phí tăng, logs/backup tăng và recovery khó hơn.

**Khắc phục:** phân loại retained vs ephemeral data, TTL/compaction, per-tenant quotas, owner, tests và alert theo tốc độ tăng; expansion chỉ là mitigation có điều kiện.

### 17.11. Ma trận nguyên nhân và hành động

| Triệu chứng | Scope đáng nghi | Hành động trước mắt | Fix lâu dài |
| --- | --- | --- | --- |
| Pod Evicted vì ephemeral limit | Container logs/writable/emptyDir | Giảm nguồn ghi, xác nhận events, điều chỉnh budget nếu có căn cứ | Bounded temp/logs, tests, quota |
| DiskPressure trên node | nodefs/imagefs/containerfs | Xác định đúng mount, coordinated GC/scale | Node capacity, retention, scheduling |
| ENOSPC trên `/data` PVC | CSI/backend filesystem | Giảm write rate, backup/integrity check | Retention/expansion/storage quota |
| Inodes = 0 free | Filesystem cụ thể | Dừng tạo file mới và xác định owner | Aggregate/TTL/file-count limits |
| `du` thấp, `df` cao | Open-deleted files/metadata/other paths | Check descriptors safely | Correct lifecycle/monitoring |
| ImagePullBackOff và low node space | Image/runtime store | Tạm dừng rollout tăng tải, inspect GC/capacity | Image sizing, disk headroom |
| Log ingest backlog | Collector local buffer | Throttle/sampling, bảo toàn audit | Buffer TTL/quotas, backend HA |
| Tmpfs viết nhiều, OOMKilled | Memory cgroup | Giảm temporary RAM usage | Memory sizing, disk vs tmpfs design |

**Không kết luận attacker chỉ từ `ENOSPC` hoặc DiskPressure.** Cần correlation với deployment, request patterns, source actor, process tree và runtime alerts.

## 18. Chẩn đoán chính xác: `ENOSPC`, `EDQUOT`, `Evicted` và `OOMKilled`

### 18.1. Ý nghĩa thông điệp lỗi

| Tín hiệu | Mô tả | Không tự chứng minh |
| --- | --- | --- |
| `ENOSPC` / “No space left on device” | Không tạo/ghi được vì filesystem hết blocks/inodes hoặc điều kiện tương tự | Node root partition đầy, vì path có thể thuộc PVC/tmpfs |
| `EDQUOT` / “Disk quota exceeded” | Filesystem/backend quota đã chạm theo semantics | Pod ephemeral limit của kubelet bị chạm |
| Pod `reason: Evicted` | Kubelet đã loại Pod theo policy/pressure/usage | Container đã OOMKilled hay app đã mất dữ liệu persistent |
| Node `DiskPressure=True` | Node đáp ứng condition threshold theo kubelet signals | Mọi filesystems của node đều đầy |
| `OOMKilled` | Process/container bị memory OOM kill theo runtime | Lỗi do local disk bytes full |
| `ImagePullBackOff` | Kubelet backoff vì không pull image thành công | Chắc chắn disk full; còn auth, DNS, TLS, registry, manifest |
| `read-only file system` | Write tới filesystem/mount read-only | Hết disk; có thể là expected security policy |
| `permission denied` | POSIX DAC/ACL/LSM/volume permissions ngăn ghi | Quota đã đầy |
| I/O timeout/`EIO` | Storage backend/device/FS operation lỗi | Đúng nguyên nhân là capacity; có thể network/backend health |

### 18.2. Quy trình xác định path lỗi

Khi ứng dụng báo “không ghi được `/work/tmp/file.bin`”:

1. Ghi exact path, container và thời điểm.
2. Xác định mount tại path này: writable layer, emptyDir disk, tmpfs, PVC, hostPath hay CSI ephemeral.
3. Xem permissions/UID/GID và read-only flags trước.
4. Kiểm filesystem free bytes, inodes, quota và usage tương ứng.
5. Với Pod, đọc eviction events và node condition.
6. Với PVC, xem CSI/backend capacity/volume errors.
7. Với rootfs logs, xem runtime/container logging driver và log rotation.
8. Nếu không có bằng chứng, ghi `UNKNOWN`, không thay bừa limit sai lớp.

### 18.3. Vì sao `df` và `du` có thể khác nhau?

- `df`: free/used blocks của filesystem, gồm dữ liệu không nằm trong thư mục đang đếm.
- `du`: blocks của các files/directory entries nhìn thấy trong một subtree.
- Snapshots/CoW filesystem, sparse files, metadata/reservations và deleted-but-open files làm số liệu khác.
- Overlay mount views không thể đơn giản cộng mọi `du` mà không tính shared layers/copy-up.
- Remote filesystem/backend có quota/usage semantics riêng.

Chênh lệch không tự chứng minh mã độc; cần hiểu mount topology.

### 18.4. Phân biệt lỗi do read-only rootfs với disk full

Nếu app mới bật `readOnlyRootFilesystem: true` rồi lỗi không ghi được vào `/var/cache/app`, có thể chỉ thiếu writable mount. Sửa đúng:

1. Xác định file có thật sự cần ghi?
2. Nếu có, chọn path tạm được phép với size/permissions phù hợp.
3. Mount emptyDir/tmpfs theo risk/performance.
4. Cập nhật app config và test non-root.
5. Giữ rootfs read-only, không mở toàn bộ hostPath.

Không tăng `ephemeral-storage` khi lỗi chính là filesystem read-only.

### 18.5. Lỗi quota không giống lỗi inode

`ENOSPC` có thể do inodes; `EDQUOT` có thể do quota của user/project/storage backend dù filesystem còn dung lượng. Giải pháp phụ thuộc scope và identity. Một filesystem XFS/EXT4 có quota có thể enforce theo user/group/project; Pod/PVC mappings không tự hiện rõ quota ownership. Hãy nhờ storage owner cung cấp metadata/metrics đã được ủy quyền.

### 18.6. Khi node có DiskPressure nhưng một Pod chưa chạm limit

Điều này hoàn toàn có thể xảy ra: imagefs/nodefs còn ít bytes do **Pods khác, host logs hoặc image cache**, trong khi Pod đang được xét vẫn dưới budget. Kubelet có thể evict Pods để bảo vệ node theo policy, không chỉ dựa trên per-Pod limits. Cần xem eviction signal/ranking, requests và actual usage; không tự xem Pod bị evict là “vi phạm giới hạn”.

## 19. Runbook vận hành khi hết chỗ hoặc kubelet báo DiskPressure

### 19.1. Mục tiêu của runbook

Ưu tiên duy trì tính khả dụng và tính toàn vẹn dữ liệu, **không xóa nhầm volumes hoặc bằng chứng điều tra**. Một sự cố disk full có thể xảy ra đồng thời với lỗ hổng DoS, sự cố storage backend, CI supply-chain incident hoặc bug ứng dụng. SRE, application owner, storage owner và security team cần phối hợp theo mức nghiêm trọng.

### 19.2. Giai đoạn 1 — Xác nhận nguồn và phạm vi

1. Ghi cluster/node/namespace/Pod/container, image digest, time window.
2. Xem Pod `reason: Evicted`, container termination reason và node `DiskPressure`.
3. Xác định **filesystem hoặc volume thực**: nodefs/imagefs/containerfs, disk-backed emptyDir, tmpfs, PVC, hostPath, image store hoặc logging backend.
4. Phân biệt `ENOSPC` (bytes/inodes), `EDQUOT` (quota), read-only filesystem, permission denied và backend I/O errors.
5. Đọc capacity/inode metrics và **tốc độ tăng**, không chỉ % tại một thời điểm.
6. Tìm workload/process/log pipeline có write rate tăng gần thời điểm incident.
7. Kiểm thay đổi mới: image release, log level, upload size, scaling, retries, sidecars, storage class, cloud quota.
8. Ghi rõ các unknowns và owner đang xác minh.

### 19.3. Giai đoạn 2 — Bảo toàn chứng cứ và data integrity

Trước mọi cleanup:

- Ghi asset, Pod UID, image digest, volume ID, relevant mounts và filesystem condition.
- Bảo lưu logs, metrics, traces, security alerts và cloud audit IDs theo đúng quyền.
- Nếu nghi bị tấn công, giữ nguồn request, auth audit và process/file metadata phù hợp playbook IR.
- Xác định PVC có dữ liệu quan trọng, database WAL, snapshots hoặc legal hold không.
- Phối hợp storage owner kiểm backup/restore trước khi xóa, resize hoặc restart stateful workloads.
- Không copy raw Secret values, customer documents hay tokens vào ticket mở.

Không chạy `rm -rf`, `docker system prune -a --volumes` hay xóa trực tiếp `/var/lib/kubelet`/runtime directories để “lấy lại vài GB” trước khi xác định ownership và hậu quả.

### 19.4. Giai đoạn 3 — Giảm tốc ghi và cô lập nguồn

| Nguyên nhân | Biện pháp có thể cân nhắc | Tránh |
| --- | --- | --- |
| Upload/unzip amplification | Chặn body lớn, rate limit, pause ingestion, bounded concurrency | Tăng hết quota mà vẫn cho input vô hạn |
| Application log storm | Giảm log level/debug, sampling, chỉnh retries | Tắt security audit logging không có kế hoạch |
| Collector spool đầy | Điều chỉnh bounded queue, restore backend/log shipping | Xóa evidence mà chưa lưu |
| Disk-backed emptyDir tăng | Dừng job tạo temp, cleanup đúng files app sở hữu | Xóa file của Job khác hoặc PVC |
| PVC đầy | Read-only/degraded mode, giảm writes, cân nhắc expansion có approval | Xóa data/DB WAL không backup |
| Node image store đầy | Hoãn rollout tăng pulls, controlled image GC/capacity | Xóa images đang dùng hoặc đụng runtime state |
| Inodes cạn | Dừng tạo file nhỏ, xác định app/volume owner | Tạo thêm file thử cho đến khi hết |
| Open-deleted file | Controlled process close/restart sau capture evidence | Chỉ chạy `rm` thêm và tin `du` |
| Build cache trên CI node | Tạm ngưng untrusted jobs, scoped cache GC | Prune toàn shared builder |

Một mitigation có thể **đẩy tải sang chỗ khác**: tăng replicas tạo thêm image pulls/logs, upload sang PVC làm đầy persistent volume, hoặc chuyển temp sang tmpfs gây memory OOM. Luôn tính tác động hai chiều.

### 19.5. Giai đoạn 4 — Khôi phục dịch vụ

Tùy trường hợp:

1. Chọn node/volume có capacity và quota hợp lệ.
2. Sửa giới hạn/requests nếu số liệu chứng minh cấu hình quá thấp và backend còn chỗ.
3. Sửa log rotation, job concurrency và temporary lifecycle.
4. Với PVC, kiểm backup/snapshot và quyền CSI expansion trước khi resize.
5. Rollout image/config đã được test; dùng canary hoặc một phần traffic trước.
6. Xác nhận không còn `DiskPressure`, quá mức local ephemeral usage hoặc OOM bất thường.
7. Kiểm dữ liệu được ghi lại chính xác, không có partial/corrupt files, DB transaction failures chưa xử lý.
8. Kiểm node có đủ headroom để pull image, scale và rollback.

Không coi Pod khởi động lại thành công là khôi phục toàn diện nếu file tạm chứa dữ liệu quan trọng đã mất hoặc backend database cần recovery.

### 19.6. Giai đoạn 5 — Chữa gốc và giảm tái diễn

- Đặt hard limits ở **đúng lớp**: upload/body size, total temp bytes/files, logs, PVC/backend, storage quotas.
- Test disk-full/read-only/tmpfs-OOM behavior trong lab và application error handling.
- Dùng monitoring đo actual free bytes, inodes, rates và storage backend health.
- Tách untrusted CI build cache khỏi production nodes và mount paths.
- Ràng buộc quotas theo tenant/namespace, giới hạn số Pods/Jobs.
- Đặt capacity headroom cho peak rollout/rollback.
- Quản lý snapshots/backup retention và legal hold.
- Review UID/GID/LSM, read-only rootfs, Secret mounts, avoid hostPath.
- Ghi policy-as-code và owner để phát hiện cấu hình bị drift.

### 19.7. Khi nào cần kích hoạt security incident?

Hãy phối hợp SOC/IR khi có:

- Image/binary/process không được approve xuất hiện cùng log/temp growth.
- Lưu lượng đầu vào cố ý lặp lại để gây DoS theo mẫu đáng tin.
- Cryptomining hoặc job PR không tin cậy tạo nhiều artifacts ngoài scope.
- File traversal, symlink abuse hoặc quyền hostPath bị dùng trái phép.
- Secret/exfiltration data được ghi trong tmp/logs.
- Log deletion/collector disable hoặc IAM/storage policy change đáng ngờ.

Một dòng `No space left on device` đơn lẻ **không đủ kết luận có attacker**. Báo cáo phải nêu evidence, actor và mức chắc chắn.

### 19.8. Tiêu chí đóng sự cố

Chỉ đóng khi có chứng cứ:

- Đã biết nguồn ghi và filesystem/volume bị ảnh hưởng.
- Service/SLO/functional checks và data integrity đạt yêu cầu.
- Free bytes/inodes, image pulls, kubelet health và Pod readiness ổn.
- Quota/rotation/cleanup có hiệu lực, owner và dashboard theo dõi.
- Temporary artifacts mồ côi được xử lý đúng retention/forensic policy.
- Không nới đặc quyền Docker socket/hostPath hoặc tắt admission để sửa nhanh.
- Incident RCA ghi nguyên nhân gốc, corrective actions, deadline và regression test.

## 20. Bài lab A — Docker: rootfs read-only và tmpfs nhỏ có giới hạn

### 20.1. Mục tiêu

Khám phá sự khác biệt giữa **rootfs không cho ghi**, **tmpfs writable** và **Docker logging/volume lifecycle** mà không làm đầy filesystem. Lab chỉ tạo một file giả **1 MiB** trong vùng tạm, không chạy stress hoặc thử vượt limit.

Yêu cầu Docker sandbox của chính bạn, image tools **được giảng viên approve**, có `/bin/sh`, `sleep`, `dd` và `du`. Không dùng image/tag `latest` chưa verify; pin digest thật. Nếu không có Docker lab, trả lời câu hỏi dựa trên outputs mô phỏng, **không chạy lệnh**.

### 20.2. Khởi chạy container lab

~~~sh
# Chỉ trong Docker sandbox, thay digest bằng artifact được cung cấp.
LAB_IMAGE="registry.example.test/lab/storage-tools@sha256:<APPROVED_DIGEST>"

docker run -d --rm \
  --name storage-temp-lab \
  --user 10001:10001 \
  --read-only \
  --memory=256m \
  --tmpfs /tmp:rw,nosuid,nodev,size=16m,mode=1777 \
  --log-driver=json-file \
  --log-opt max-size=2m \
  --log-opt max-file=2 \
  "$LAB_IMAGE" sh -c 'sleep 600'
~~~

Lệnh chỉ minh họa; user ID, `sleep` path, image compatibility và logging support cần được kiểm. Nếu app/image không chạy non-root được, sửa **lab image** hoặc mount permissions, không cấp `--privileged` để bỏ lỗi.

### 20.3. Kiểm cấu hình trước khi viết file

~~~sh
# READ-ONLY, chỉ container storage-temp-lab.
docker inspect --format \
  'ReadOnlyRootfs={{.HostConfig.ReadonlyRootfs}} Memory={{.HostConfig.Memory}}' \
  storage-temp-lab

docker inspect --format '{{json .HostConfig.Tmpfs}}' storage-temp-lab
docker inspect --format '{{json .HostConfig.LogConfig}}' storage-temp-lab
docker stats --no-stream storage-temp-lab
~~~

`HostConfig.Tmpfs` có thể mô tả các tmpfs mounts; tùy Docker API/runtime, dữ liệu có thể xuất hiện ở `Mounts`/`HostConfig.Mounts` và cần inspect phù hợp. Không dump `Config.Env` vì có thể chứa secrets.

### 20.4. Tạo đúng 1 MiB dữ liệu giả vào `/tmp`

~~~sh
# CHỈ TRONG LAB: count=1024, bs=1024, tổng 1 MiB.
docker exec storage-temp-lab sh -c \
  'dd if=/dev/zero of=/tmp/lesson-marker.bin bs=1024 count=1024 2>/dev/null'

# READ-ONLY observation.
docker exec storage-temp-lab sh -c 'du -h /tmp/lesson-marker.bin'
~~~

Nếu container không có `dd`, không cố cài thêm tool vào production image; dùng dữ liệu mô phỏng. **Không tăng count/bs để thử làm đầy tmpfs**. Tệp này nằm trong tmpfs nên tiêu memory accounting theo kernel/runtime, không chứng minh Node disk-backed emptyDir limit.

### 20.5. Dự đoán và giải thích

| Câu hỏi | Dự kiến/điều cần kiểm |
| --- | --- |
| Rootfs có writable không? | `ReadOnlyRootfs=True`; viết vào rootfs ngoài writable mounts thường bị từ chối |
| Tại sao `/tmp` ghi được? | Vì có tmpfs mount writable |
| File 1MiB tính vào đâu? | Tmpfs/memory accounting, không phải một PVC |
| Limit 16m có phải quota toàn filesystem node? | Không, scope của mount tmpfs |
| Docker log driver có size rotation không? | Đọc `LogConfig`, verify runtime version/options |
| `docker stats` có tăng memory không? | Có thể quan sát chênh lệch; thời điểm/metric semantics thay đổi |
| Có chứng minh node disk không bao giờ đầy chưa? | **Không**; image cache, logs, volumes, other workloads vẫn tồn tại |

### 20.6. Cleanup an toàn

~~~sh
# Chỉ container do bài lab vừa tạo, sau khi lưu evidence.
docker rm -f storage-temp-lab
~~~

`rm -f` là destructive với container hiện tại; không áp lên container của người khác hay production. Nếu lab đã exit và `--rm` dọn container, lệnh có thể báo không tồn tại, điều đó không có nghĩa lỗi nghiêm trọng.

### 20.7. Bài tập phân tích lỗi

Giả sử app ghi vào `/var/cache/report` và báo “read-only file system”. Điều gì đúng hơn?

**Hướng dẫn:** xác định file có thực cần ghi không; nếu cần, mount một writable `emptyDir`/tmpfs theo ngân sách và quyền, chỉnh application path. Không tăng RAM/disk limit mà bỏ quên `--read-only`. Nếu path đang là PVC read-only hoặc không đủ quyền, sửa đúng loại mount/permission, không tắt bảo mật toàn container.

## 21. Bài lab B — Kubernetes: review ephemeral-storage và emptyDir

### 21.1. Điều kiện thực hành

Học viên có namespace sandbox `storage-lab` và quyền đọc Kubernetes objects. Việc `apply` manifest hoặc tạo Pod cần được giảng viên/platform approve; bài có thể hoàn thành bằng review/dry-run mà không thay cluster.

### 21.2. Nhiệm vụ

Dựa trên Deployment phần 9, hãy chỉ ra:

1. Path nào dùng disk-backed `emptyDir`?
2. Path nào dùng tmpfs và tiêu memory?
3. Log stdout/stderr có tự bị giới hạn bằng `emptyDir.sizeLimit` không?
4. `limits.ephemeral-storage: 1Gi` có giới hạn PVC không?
5. `readOnlyRootFilesystem: true` có ngăn ghi vào cả hai mounts không?
6. Khi Pod bị xóa, điều gì xảy ra với emptyDir?
7. Khi chỉ container trong Pod restart, emptyDir có nhất thiết bị xóa không?
8. Nếu API có nhiều sidecars ghi vào cùng volume, ai chịu trách nhiệm budget?
9. Khi dùng Pod multi-platform, image digest và platform có cần ghi vào evidence disk-pressure không?
10. Làm thế nào chứng minh kubelet thực sự theo dõi local ephemeral usage?

### 21.3. Kiểm YAML trước khi triển khai

Giả sử người học lưu template lab ở `deployment-storage-lab.yaml` **trong workspace sandbox của họ**:

~~~sh
# Chỉ validate syntax phía client; không tạo workload.
kubectl apply --dry-run=client -f deployment-storage-lab.yaml
~~~

Client-side dry-run **không kiểm hoàn toàn** admission, scheduling, filesystem quota, kubelet tracking hoặc runtime mount permissions. Nếu platform hỗ trợ server-side dry-run và tài khoản có quyền, có thể làm riêng theo quy trình, nhưng vẫn không thay runtime validation.

### 21.4. Read-only sau khi instructor deploy

~~~sh
# Không làm thay đổi Pod.
kubectl -n storage-lab get pods -l app=report-api -o wide
kubectl -n storage-lab get pods -l app=report-api \
  -o custom-columns='POD:.metadata.name,PHASE:.status.phase,NODE:.spec.nodeName'
kubectl -n storage-lab get deployments report-api -o yaml
kubectl -n storage-lab get events --sort-by=.metadata.creationTimestamp
~~~

Deployment YAML có thể chứa env references và topology; không đăng công khai. Xem effective Pod spec/limits vì LimitRange/admission có thể default/modify từ file ban đầu.

### 21.5. Phiếu kiểm lab

| Kiểm | Evidence | PASS/FAIL/UNKNOWN |
| --- | --- | --- |
| App container rootfs read-only | Effective `securityContext` | ... |
| Disk scratch riêng `/work/tmp` | Pod volumes/mounts | ... |
| Temp volume có sizeLimit | `emptyDir.sizeLimit` | ... |
| Memory scratch dùng tmpfs | `emptyDir.medium: Memory` | ... |
| App memory budget tính tmpfs | Metrics/load test có giới hạn | ... |
| Local ephemeral request/limit đúng đơn vị | `resources.*.ephemeral-storage` | ... |
| Kubelet có storage metrics | Node/kubelet exporter/config evidence | ... |
| Namespace quotas phù hợp | ResourceQuota/LimitRange | ... |
| Phạm vi PVC/hostPath được review | Pod mounts và storage owner | ... |
| Khi vượt quota xảy ra eviction hay hard error? | Chưa thực nghiệm thì `UNKNOWN` | ... |

### 21.6. Giới hạn bài tập

Không tạo file lớn để ép `Evicted`. Với một shared training cluster, kiểm **kubelet events từ workload đã có** hoặc dùng mô phỏng ở bài D. Nếu instructor đã cung cấp riêng một sandbox node có quotas, load tests phải có approval, giới hạn thời gian/dung lượng và người giám sát; đó không phải yêu cầu hoàn thành bài này.

### 21.7. Đáp án định hướng

Disk-backed emptyDir ảnh hưởng local ephemeral storage; tmpfs ảnh hưởng RAM; rootfs read-only không cấm writes vào mounted volumes. PVC không tự nằm trong `limits.ephemeral-storage`. `emptyDir` tồn tại qua container restart trong cùng Pod nhưng mất khi Pod lifecycle kết thúc. Kubelet support phải được kiểm bằng effective metrics/events và node layout; YAML có field không phải chứng cứ enforcement.

## 22. Bài lab C — Tính ngân sách đĩa và lập kế hoạch rollout

### 22.1. Đề bài định lượng

Một service xử lý report chạy trên node pool có **2 nodes**. Theo dữ liệu giả định:

- Mỗi node có local storage usable/allocatable được platform công bố để lập kế hoạch: **25Gi** cho workloads sau reserved/system baseline.
- Tổng images/layers và host agents trên mỗi node đang dùng **8Gi**.
- Mỗi Pod dùng disk-backed emptyDir peak **200Mi**.
- Mỗi Pod dùng container logs peak **80Mi**.
- Writable layer của mỗi Pod peak **40Mi**.
- Có **16 Pods** chia đều trên hai nodes ở steady state.
- Khi rollout, số Pods có thể tăng tạm thời lên **20 Pods** (10 Pod/node trong kịch bản phân phối đơn giản).
- Container `limits.ephemeral-storage` được đặt **1Gi**, request **512Mi**.

Giả định một container chính mỗi Pod; không có PVC local trên cùng node; số liệu bài chỉ để tập phép tính. Cluster thật còn có DaemonSets, image cache pressure, init containers, Pod overhead, topology/taints và storage layout khác.

### 22.2. Tính usage của một Pod

\[
200\text{ MiB} + 80\text{ MiB} + 40\text{ MiB} = 320\text{ MiB}
\]

Mỗi Pod peak minh họa 320Mi local ephemeral usage. Với limit 1Gi, headroom trong Pod tính đơn giản:

\[
1024 - 320 = 704\text{ MiB}
\]

Đây là headroom **so với giới hạn khai**, không phải đảm bảo vật lý, không bao gồm tất cả metadata/measurement differences và có thể nhỏ hơn nhiều khi disk pressure/sidecars xuất hiện.

### 22.3. Tính tổng usage steady-state và rollout

Steady state 16 Pods:

\[
16 \times 320\text{ MiB} = 5120\text{ MiB} = 5\text{ GiB}
\]

Giả sử 8 Pods/node, local ephemeral usage theo Pod = 2,5Gi mỗi node.

Rollout tối đa 20 Pods:

\[
20 \times 320\text{ MiB} = 6400\text{ MiB} = 6{,}25\text{ GiB}
\]

Giả sử 10 Pods/node, Pod ephemeral usage = 3,125Gi/node.

Thêm 8Gi image/host baseline mỗi node, tổng mức sử dụng theo ước lượng `8 + 3,125 = 11,125Gi` mỗi node trong rollout **nếu baseline không đổi**. Nhưng thực tế image mới có thể cần thêm layer storage và Kubernetes không bảo đảm phân bố đúng 10/10; vì vậy kết quả **chưa đủ để kết luận rollout an toàn**.

### 22.4. Tính request và giới hạn tổng

Với 20 Pods, tổng declared ephemeral **requests**:

\[
20 \times 512\text{ MiB} = 10240\text{ MiB} = 10\text{ GiB}
\]

Tổng declared **limits**:

\[
20 \times 1\text{ GiB} = 20\text{ GiB}
\]

Đây là tổng logical resource requests/limits, không phải actual occupied blocks. Nếu node pool capacity headroom cho uploads gần peak còn ít, **tổng limits có thể quá lạc quan**. Cần đo thêm usage spikes, burst logs và image pulls.

### 22.5. Thêm yếu tố “image mới 4Gi mỗi node”

Giả định rollout phải tải/unpack thêm **4Gi image layers** trên mỗi node (không shared với images cũ), tạm thời mỗi node có:

~~~text
Existing image/host baseline:   8.000 GiB
Rollout image layer increase:   4.000 GiB
10 Pods × 320Mi:               3.125 GiB
Estimated usage:               15.125 GiB
Planning usable budget:        25.000 GiB
Estimated headroom:             9.875 GiB
~~~

Trong bài toán giả định vẫn còn headroom. Nhưng đây **không thay việc kiểm từng mount**: imagefs có thể nhỏ hơn nodefs; nếu imagefs chỉ 10Gi riêng, việc thêm 4Gi ảnh hưởng khác hẳn. Phải có filesystem inventory và eviction thresholds.

### 22.6. Câu hỏi nâng cao

1. Nếu 20 Pods phân phối 15/5 vì affinity, node có 15 Pods cần thêm bao nhiêu local data?
2. Nếu có 3 Pods tạo log gấp 10 lần peak, headroom bị thay ra sao?
3. Nếu imagefs/nodefs nằm trên partitions riêng, tổng 25Gi có còn đủ để suy ra an toàn?
4. `emptyDir.sizeLimit: 256Mi` có phù hợp peak 200Mi và burst không?
5. Nếu `emptyDir.medium: Memory` thay disk, memory request/limit cần điều chỉnh thế nào?
6. HPA tăng thêm 10 Pods có thể làm node pool hết chỗ trước khi scheduler nhận biết actual disk pressure không?
7. Nếu Pods ghi vào PVC 20Gi thay emptyDir, resource nào không còn nằm trong phép tính local ephemeral?
8. Nếu inode free chỉ 5% dù bytes free 40%, chính sách alert nên thay thế nào?
9. Nếu một Pod bị evict và controller tạo Pod mới, có thể xảy ra vòng lặp pressure không?
10. Nếu cần rollback, có phải giữ extra image layers trong capacity plan không?

### 22.7. Đáp án định hướng

15 Pods trên một node dùng `15 × 320Mi = 4800Mi ≈ 4,6875Gi` local ephemeral, cao hơn mức 10 Pods/node 3,125Gi. Log burst và image pulls còn tăng usage. Scheduler dựa requests/allocatable, không luôn thấy mọi đột biến physical usage tức thì. Nên cảnh báo theo bytes **và inode**, đo actual storage layers, kiểm rolling surge và giữ rollback headroom. Khi chuyển sang PVC/tmpfs cần đổi mô hình capacity ở đúng lớp.

## 23. Bài lab D — Tabletop: phân biệt bốn sự cố “hết chỗ”

### 23.1. Dữ liệu mô phỏng

**Case A:**

~~~text
10:02 Pod report-api-1: reason=Evicted.
10:03 Event: pod ephemeral local storage usage exceeds specified limit.
10:03 emptyDir disk scratch increased after processing oversized uploads.
10:05 Node condition DiskPressure=False.
~~~

**Case B:**

~~~text
11:10 Node node-02: DiskPressure=True.
11:10 imagefs available low; container image pulls fail.
11:12 App Pod ephemeral usage below its own limits.
11:15 Recent deploy pulled large image variants to node-02.
~~~

**Case C:**

~~~text
12:00 Database app write /data/records: ENOSPC.
12:01 /data is PVC mount backed by CSI shared filesystem.
12:01 Pod local ephemeral usage stable; node DiskPressure=False.
12:03 Backend volume reports 100% capacity.
~~~

**Case D:**

~~~text
13:10 App writes temporary file: No space left on device.
13:12 df -h /work/tmp shows plenty free bytes.
13:12 df -i /work/tmp shows 0 free inodes.
13:14 Job created millions of tiny temp files after configuration change.
~~~

Tất cả thời gian/kết quả là **giả định**; không cần làm đầy filesystem hay sinh file số lượng lớn trong thực hành.

### 23.2. Nhiệm vụ

Với từng case, điền:

| Trường | Cần trả lời |
| --- | --- |
| Symptom | Điều gì được quan sát thực, ở lớp nào? |
| Root-cause hypothesis | Nguyên nhân có khả năng nhất, cần chứng minh gì? |
| Scope | Container/Pod/node/CSI volume/storage backend? |
| Risk to other workloads | Có ảnh hưởng node/multi-tenant không? |
| First safe action | Có thể giảm tốc ghi hay dừng rollout không? |
| Evidence | Events, filesystem metrics, logs, image digest, quota |
| Long-term fix | Bounded upload/log/retention/quota/capacity |
| Verification | Bằng chứng gì để đóng sự cố? |

### 23.3. Gợi ý trả lời

| Case | Phân loại chính | Hành động trọng tâm |
| --- | --- | --- |
| A | Pod local ephemeral limit/emptyDir | Giới hạn upload, temp cleanup, phân bổ budget, test app behavior |
| B | Node imagefs pressure, không nhất thiết Pod vượt limit | Dừng/sắp xếp rollout, image GC hợp lệ, node capacity, review image size |
| C | PVC/backend volume full | Dừng/giảm writes, kiểm backup, capacity/retention/CSI expansion |
| D | Inode exhaustion | Dừng file creation, owner cleanup an toàn, giới hạn file count và inode monitoring |

**Không được trả lời cả bốn bằng “tăng `limits.ephemeral-storage`”**: chỉ Case A trực tiếp liên quan Pod local ephemeral budget; ngay trong A cũng cần chữa nguồn tạo dữ liệu.

### 23.4. Phân tích tình huống có yếu tố bảo mật

Giả sử Case A xảy ra sau khi anonymous users gửi uploads lớn. Có thể là abuse, nhưng chưa đủ chứng cứ kết luận:

1. Giữ request-rate/time/source identity evidence theo chính sách.
2. Kiểm WAF/auth/rate limit và request body size.
3. Tách khối lượng uploads hợp lệ với pattern có chủ ý.
4. Xem app có lỗ hổng decompression/path traversal không.
5. Nếu nghi compromise, phối hợp IR và không xóa mọi temp/log data ngay.
6. Sau containment, sửa root cause và monitor recurrence.

### 23.5. Rubric bài D

| Tiêu chí | Điểm |
| --- | ---: |
| Phân biệt Pod ephemeral, imagefs, PVC và inode | 4 |
| Không suy quá phạm vi từ một event | 2 |
| Mitigation an toàn, bảo toàn dữ liệu/evidence | 2 |
| Fix, kiểm chứng và owner rõ | 2 |
| **Tổng** | **10** |

## 24. Những ngộ nhận thường gặp trong bảo vệ storage container

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Container có memory limit là không thể làm đầy đĩa.” | Memory cgroup không áp quota tự động cho writable disk layer/PVC/log files. |
| “Image read-only nghĩa container không ghi được dữ liệu nào.” | Writable layers, volumes, tmpfs, stdout logs vẫn cần xét theo mounts. |
| “`readOnlyRootFilesystem: true` ngăn mọi ghi vào `emptyDir` hoặc PVC.” | Nó đặt rootfs read-only, không chặn writable mounts. |
| “`EXPOSE` hoặc image metadata xác định temp directory filesystem.” | Mount topology/runtime quyết định path ghi vào đâu. |
| “`/tmp` luôn là RAM.” | Có thể là writable layer, disk emptyDir hoặc tmpfs; phải xem mounts. |
| “`emptyDir` luôn giữ dữ liệu khi Pod recreate.” | Dữ liệu chỉ gắn vòng đời Pod, không phải persistent volume. |
| “Container restart làm xóa `emptyDir`.” | Thông thường dữ liệu còn trong cùng Pod; Pod deletion/eviction làm volume mất. |
| “`emptyDir.sizeLimit` là filesystem hard quota chặn chính xác từng byte.” | Kubelet measurement/eviction semantics và FS support khác nhau. |
| “`limits.ephemeral-storage: 1Gi` nghĩa mọi write tự bị từ chối ngay khi chạm ngưỡng.” | Kubelet có thể đo và evict Pod, không phải universal syscall-level cap. |
| “Giới hạn ephemeral storage áp cho mọi filesystem được mount.” | PVC, hostPath và remote backends có policy/capacity khác. |
| “Disk-backed emptyDir và tmpfs dùng cùng resource account.” | Disk-backed liên quan local ephemeral, tmpfs tiêu memory. |
| “Tmpfs không có rủi ro quota vì nằm trong RAM.” | Có sizeLimit/memory cgroup và có thể OOM; dữ liệu vẫn nhạy cảm. |
| “`sizeLimit: 64Mi` của tmpfs đảm bảo đủ 64Mi RAM còn trống.” | App heap, native allocations và other memory usage cùng chia budget. |
| “Docker `--storage-opt size=1G` chạy trên mọi driver/host.” | Phụ thuộc driver, backing FS và quota support; không áp cho mọi volume. |
| “`--rm` xóa cả named volumes của container.” | Named volumes có lifecycle riêng, không tự bị xóa như writable layer. |
| “`docker volume prune` là lệnh dọn vô hại.” | Có thể xóa dữ liệu của workloads khác trên shared daemon. |
| “Docker build cache được tính trong Pod ephemeral-storage.” | Builder/daemon storage có thể độc lập với Pod runtime data. |
| “`docker system df` phản ánh mọi bytes trên host.” | Không nhất thiết tính tất cả logs, host files, CSI/PVC, deleted-open files. |
| “Dùng stdout thì ứng dụng không ghi dữ liệu xuống host disk.” | Runtime/kubelet thường lưu logs trên host trước/đồng thời ship. |
| “`max-size=10m` luôn là total log quota 10MB cho toàn Deployment.” | Là setting driver/container, nhiều files/instances và overhead khác. |
| “Log rotation sửa được infinite retries.” | Nó giảm hậu quả; phải sửa nguyên nhân log storm/retry loop. |
| “Xóa log đang mở giải phóng ngay blocks.” | Open file descriptor có thể giữ blocks đến khi đóng. |
| “`df -h` còn trống nghĩa không thể `ENOSPC`.” | Inodes/quotas/reservations/PVC mounts có thể gây lỗi. |
| “`df` và `du` phải bằng nhau.” | Shared layers, open-deleted files, metadata/snapshots và scope khác. |
| “`EDQUOT` giống hệt kubelet Pod eviction.” | EDQUOT là quota ở filesystem/backend; eviction là hành vi kubelet. |
| “Pod Evicted nghĩa container bị memory OOM.” | Eviction có thể do disk/inode pressure hoặc local ephemeral limit. |
| “Node `DiskPressure=True` nghĩa mọi filesystem đều đầy.” | Một filesystem quan trọng (nodefs/imagefs/containerfs) có thể dưới threshold. |
| “Một Pod dưới ephemeral limit sẽ không bao giờ bị evicted do disk.” | Node pressure có thể evict trước khi Pod chạm limit. |
| “Node còn 50Gi `/` nên imagefs riêng không thể đầy.” | Imagefs/containerfs có thể là phân vùng khác. |
| “Image GC có thể xóa cả image đang dùng mà không ảnh hưởng.” | Running workloads/layers và rollback cần quản trị theo lifecycle. |
| “Vulnerability scanner PASS nghĩa app không thể gây DoS đầy đĩa.” | Logical bugs, unbounded upload, log storms không nhất thiết là CVE scanner finding. |
| “PVC 20Gi tự bị Kubernetes `ephemeral-storage` giới hạn.” | PVC capacity/CSI filesystem/quota độc lập. |
| “PVC expansion tự chữa memory leak/data retention bug.” | Chỉ tăng capacity, cần chữa nguồn ghi và retention. |
| “Xóa Pod đồng nghĩa xóa data PVC an toàn.” | PVC/PV reclaim policy và backend lifecycle khác. |
| “Snapshots không tốn capacity nếu app đã xóa file.” | Backups/snapshots có retention/charges riêng, có thể giữ blocks đã xóa. |
| “Disk quota và IOPS throttling là một cơ chế.” | Capacity, bandwidth và IOPS là các đại lượng và controllers khác nhau. |
| “Namespace ResourceQuota bảo đảm node không thể DiskPressure.” | Quota kiểm declared resources/objects, không thay node GC/capacity/storage monitoring. |
| “LimitRange thay giá trị của Pods đang chạy ngay khi chỉnh.” | Admission defaults thường áp cho mới/changed objects, không retroactive tự động. |
| “Chỉ cần tăng ephemeral limit cho tất cả Pods để tránh Evicted.” | Có thể tăng node pressure, không sửa log/temp leaks và ảnh hưởng Pods khác. |
| “Đặt quota thật thấp luôn an toàn hơn.” | Quá thấp gây eviction/retry storms và mất availability. |
| “Không có PV data loss nếu app dùng atomic rename.” | Còn flush/fsync, backend durability, errors và backup design. |
| “Tempfile do client đặt tên không có rủi ro path traversal.” | Path, symlink/hardlink races có thể gây ghi nhầm/xóa file. |
| “Temporary file tự dọn chắc chắn khi app bị OOM/kill.” | Cleanup hooks có thể không chạy; cần TTL/sweeper/Pod lifecycle design. |
| “Chuyển file temp sang PVC luôn an toàn hơn.” | Có thể biến dữ liệu đáng lẽ tự xóa thành persistent sensitive data và làm đầy PVC. |
| “ENOSPC là bằng chứng đang bị tấn công.” | Có thể do bug, storage quota hoặc load hợp lệ; phải điều tra evidence. |
| “`rm -rf /var/lib/kubelet` là cách sửa nhanh DiskPressure.” | Có thể phá runtime/kubelet state và mất forensic evidence. |

## 25. Câu hỏi ôn tập và lời giải ngắn

**Câu 1. Vì sao disk full là vấn đề bảo mật chứ không chỉ vận hành?**  
Vì có thể bị lạm dụng để gây DoS, ảnh hưởng nhiều tenant/workloads, làm mất logs hoặc khiến dịch vụ quan trọng ngừng hoạt động. Limits giúp giảm blast radius nhưng không thay sửa bug hoặc authentication.

**Câu 2. Container writable layer khác image layer thế nào?**  
Image layers là nội dung tương đối bất biến đã pull; writable upper layer chứa thay đổi rootfs của container khi mount cho phép. Dữ liệu writable layer thường mất khi container bị xóa/recreate.

**Câu 3. Vì sao xóa một file thuộc image layer không giải phóng image storage ngay?**  
Overlay copy-on-write có thể tạo whiteout/metadata, không xóa nội dung lower layers đã được lưu trong node image store.

**Câu 4. Vì sao `readOnlyRootFilesystem` không ngăn logs làm đầy node?**  
Stdout/stderr logs có thể được container runtime/kubelet lưu trên host, ngoài app writable rootfs; chúng cần log rotation/retention riêng.

**Câu 5. Kubelet thường đo những nguồn nào trong local ephemeral storage?**  
Container writable layers, container logs và disk-backed emptyDir theo storage layout/tracking mode được hỗ trợ.

**Câu 6. Vì sao `limits.ephemeral-storage: 1Gi` không có nghĩa hard write quota 1Gi cho mọi mount?**  
Nó là resource mà kubelet theo dõi/evict theo semantics; PVC, hostPath và backend volumes có cơ chế khác, còn enforcement phụ thuộc node layout.

**Câu 7. Request ephemeral-storage và limit khác nhau thế nào?**  
Request dùng scheduling/quota; limit là ngưỡng kubelet có thể dùng cho storage usage/eviction. Cả hai không tạo physical reserved partition riêng cho Pod.

**Câu 8. `emptyDir.sizeLimit` áp cho gì?**  
Cho một volume `emptyDir` cụ thể. Nó không tự giới hạn logs của mọi containers hay PVC.

**Câu 9. Dữ liệu `emptyDir` còn không sau container restart?**  
Thường còn trong cùng Pod; khi Pod bị xóa/evicted và volume lifecycle kết thúc, dữ liệu mất.

**Câu 10. Tại sao `emptyDir.medium: Memory` có thể gây OOM?**  
Nó dùng tmpfs và tiêu memory cgroup; cùng budget với heap/native allocations và các memory sources khác.

**Câu 11. Nếu app 180Mi memory và tmpfs 200Mi, memory limit 256Mi có vấn đề gì?**  
Tổng nhu cầu vượt budget giả định, dễ OOM; cần chọn sizeLimit, memory limit/requests và memory profile phù hợp.

**Câu 12. `--storage-opt size` Docker có phải quota cho named volume không?**  
Không. Đây là tùy chọn storage driver với scope/phạm vi hỗ trợ cụ thể, thường liên quan writable layer; named volume cần quota backend/host riêng.

**Câu 13. Docker `--rm` có xóa named volume sau khi container thoát không?**  
Không mặc định xóa named volumes đã được tạo độc lập; vòng đời volume cần quản trị.

**Câu 14. Vì sao không nên chạy Docker global prune trên shared runner?**  
Nó có thể xóa image/cache/volumes của workloads khác, gây mất dữ liệu hoặc outage; cần scoped cleanup theo ownership.

**Câu 15. Log rotation giảm nguy cơ gì?**  
Giảm lượng local log data tích lũy, nhưng không chữa gốc một retry loop hoặc lỗi lặp lại; còn phải đảm bảo audit evidence.

**Câu 16. Vì sao `du -sh /work/tmp` có thể thấp hơn filesystem usage trong `df`?**  
`du` xem directory tree, còn `df` tính filesystem blocks rộng hơn, gồm files khác, metadata hoặc deleted-but-open data.

**Câu 17. Thế nào là inode exhaustion?**  
Filesystem thiếu metadata entries để tạo file mới dù còn data blocks; monitor `df -i`/inode metrics và limit file count.

**Câu 18. `ENOSPC` và `EDQUOT` khác nhau thế nào?**  
ENOSPC báo không còn chỗ/điều kiện filesystem, có thể gồm inodes; EDQUOT thường cho biết quota của user/group/project/backend đã chạm. Cần check scope.

**Câu 19. Node `DiskPressure=True` có phải tất cả filesystem đầy không?**  
Không. Một filesystem quan trọng dưới threshold có thể gây condition; phải xác định nodefs/imagefs/containerfs thực.

**Câu 20. Vì sao Pod chưa chạm ephemeral limit vẫn có thể bị evict?**  
Node disk/inode pressure có thể yêu cầu kubelet giải phóng resource trước, với ranking theo policy.

**Câu 21. Vì sao `ImagePullBackOff` có thể do disk mà không phải registry auth?**  
Node image store có thể thiếu chỗ cho pull/unpack. Nhưng còn nhiều nguyên nhân khác như TLS, DNS, credentials, manifest; phải đọc events.

**Câu 22. `requests.storage` trong PVC khác `requests.ephemeral-storage` thế nào?**  
PVC request đòi persistent storage capacity qua PV/CSI; ephemeral request dùng cho local temporary disk scheduling của Pod.

**Câu 23. Vì sao PVC đầy có thể không làm node DiskPressure?**  
Vì PVC có thể đặt trên remote storage backend riêng; Pod local storage/node filesystem không nhất thiết đầy.

**Câu 24. PVC capacity 5Gi có tự hạn chế IOPS không?**  
Không; performance/quota phụ thuộc storage class/backend, các limits capacity và I/O là hai vấn đề khác.

**Câu 25. Tại sao tăng PVC size không giải quyết lỗi file retention?**  
Nếu dữ liệu tăng vô hạn, chỉ trì hoãn thời điểm đầy; cần cleanup/TTL/compaction.

**Câu 26. PV reclaim policy ảnh hưởng điều gì?**  
Số phận backing volume khi PVC/PV được xóa/released, có thể giữ hoặc xóa theo policy; phải bảo vệ backup/data integrity.

**Câu 27. Vì sao snapshots có thể vẫn chiếm storage sau khi app xóa files?**  
Snapshots/backups giữ block changes/dữ liệu theo retention của backend, không theo ngay filesystem live.

**Câu 28. ResourceQuota có ngăn một tenant tạo vô hạn Pods không?**  
Có thể giới hạn số Pods/resources trong namespace theo policy, nhưng phải kiểm quyền tạo namespaces khác và node capacity.

**Câu 29. Vì sao Pod có request 256Mi, limit 1Gi vẫn cần cluster disk headroom?**  
Scheduler dùng request, nhưng actual usage có thể tiến gần limit; nhiều Pods/rollouts/logs/image store tăng tổng demand.

**Câu 30. Vì sao volume temp chung giữa app và sidecar là rủi ro?**  
Hai containers có thể cùng ghi đầy/xóa hoặc đọc files của nhau tùy permissions; cần tách quota/ownership/trust zones.

**Câu 31. Tại sao không nên tin Content-Length một mình để giới hạn upload?**  
Client có thể gửi streaming/chunked bodies hoặc khai sai; phải đo actual bytes trong ingress/application, kết hợp timeouts.

**Câu 32. Đâu là hai rủi ro độc lập khi giải nén archive?**  
Decompression amplification làm đầy disk/inodes và path traversal/symlink có thể ghi sai vị trí; cần bounds và kiểm paths.

**Câu 33. Vì sao dùng tempfile trong Python chưa đủ chống mọi race?**  
Nếu directory/path hoặc client filename không tin cậy, còn symlink/TOCTOU/permissions; cần sandbox path và API flags phù hợp.

**Câu 34. `read-only file system` có giống `ENOSPC` không?**  
Không. Rootfs read-only là mount permission policy; tăng disk limit không sửa được nếu app đang ghi sai path.

**Câu 35. Có nên dọn `/var/lib/kubelet` khi node đầy không?**  
Không tự ý. Nó chứa runtime-managed state/volumes/logs; cleanup không đúng gây outage hoặc mất chứng cứ. Cần SRE-controlled GC.

**Câu 36. Nếu `df` không tăng sau một log storm, có thể kết luận không ghi log không?**  
Không. Logs có thể ship/rotate, nằm trên filesystem khác, buffered ở collector hoặc metric chưa thu thập đúng.

**Câu 37. Làm sao biết một path thuộc PVC hay emptyDir?**  
Đối chiếu Pod spec volumes/volumeMounts, actual mount information và CSI/backend inventory, không suy từ tên `/data`.

**Câu 38. Khi nào nên ưu tiên object storage thay local temp/PVC?**  
Khi dữ liệu cần lưu/đọc dài hạn, scale ngang hoặc phân phối, theo business requirements; vẫn cần IAM, encryption, retention, cost và streaming/cleanup.

**Câu 39. Vì sao quota càng nhỏ chưa chắc càng an toàn?**  
Quá nhỏ gây eviction, retries, lost temporary work và availability outage trước cả traffic hợp lệ; cần đo SLO/peak.

**Câu 40. Bằng chứng tối thiểu để đóng một disk-pressure incident là gì?**  
Biết filesystem/owner/root cause, free bytes/inodes và growth ổn, service/data integrity được xác minh, limits/cleanup/monitoring có hiệu lực và không có security bypass.

## 26. Checklist production: giới hạn dung lượng và dữ liệu tạm

### 26.1. Inventory dữ liệu và đường mount

- [ ] Mỗi workload có owner, namespace, image digest, node pool và data classification rõ ràng.
- [ ] Đã liệt kê **mọi path ghi**: `/tmp`, `/var/cache`, uploads, exports, logs, job outputs, database/WAL.
- [ ] Biết mỗi path nằm trên **writable layer, disk emptyDir, tmpfs, PVC, hostPath, Docker named volume hay remote storage**.
- [ ] Đã phân biệt vòng đời dữ liệu: container restart, Pod deletion, PVC reclaim, backup/snapshot retention.
- [ ] Không lưu data persistent/không thể tái tạo vào writable layer hoặc emptyDir.
- [ ] Dữ liệu nhạy cảm không bị ghi ra thư mục tạm/log không có phân quyền.
- [ ] Đã xác nhận UID/GID, `fsGroup`, ACL và LSM/mount permissions đúng với non-root workload.
- [ ] Application rootfs read-only nếu phù hợp; writable mounts chỉ ở path cần thiết.
- [ ] Không có hostPath/Docker socket/host root mount không được phê duyệt.
- [ ] Sidecar/agent access tới shared temp volumes đã được review theo trust model.

### 26.2. Capacity, limits và quota

- [ ] `requests.ephemeral-storage`/`limits.ephemeral-storage` dùng đúng đơn vị `Mi`/`Gi`, không nhầm `m`.
- [ ] Kubelet version, filesystem layout và local ephemeral storage tracking support đã xác minh.
- [ ] Disk-backed emptyDir có `sizeLimit` theo measured peak và margin phù hợp.
- [ ] Tmpfs có `sizeLimit` và **memory budget** đủ cho heap/native allocations.
- [ ] Đã tính container logs/writable layer cùng emptyDir khi sizing Pod ephemeral usage.
- [ ] Có namespace ResourceQuota cho Pods, ephemeral requests/limits và PVC requests/objects theo policy.
- [ ] LimitRange/admission defaults được kiểm trên effective Pods, không làm app bị evict do default bất ngờ.
- [ ] CPU/memory/PIDs limits cùng tồn tại và được sizing, tránh sửa disk risk bằng nới quyền runtime.
- [ ] Docker writable layer size setting chỉ được dùng khi storage driver/backing FS xác nhận hỗ trợ.
- [ ] Docker named volumes/bind mounts có quota backend/host riêng nếu cần.
- [ ] PVC size, StorageClass, CSI driver, filesystem capacity và expansion policy được ghi.
- [ ] PVC backend I/O bandwidth/IOPS và throughput limits đã xem nếu workload stateful.
- [ ] Đã ước tính total Pod usage ở steady state, peak load, HPA scale-out, rolling update và failover.
- [ ] Nodefs/imagefs/containerfs có headroom cho image pulls và rollback.
- [ ] Đã tính DiskPressure eviction thresholds, image GC và node/system reservations.
- [ ] Có kế hoạch riêng cho bytes và inode exhaustion.

### 26.3. Dữ liệu tạm và ứng dụng

- [ ] Upload giới hạn max body bytes, per-user/per-tenant total quota, timeout và concurrency.
- [ ] Giới hạn actual streamed bytes, không tin chỉ Content-Length do client khai.
- [ ] Archive xử lý max extracted bytes, số entries, depth, ratio, path traversal và symlinks.
- [ ] Temporary files được tạo bằng API an toàn, tên opaque, quyền tối thiểu.
- [ ] Mỗi job có bounded scratch budget, retries/backpressure và cancellation.
- [ ] Temp cleanup chạy ở success/failure/cancel và có sweeper xử lý files mồ côi.
- [ ] Đã thử ứng dụng khi `ENOSPC`/`EDQUOT`/read-only filesystem, không gây corrupt dữ liệu.
- [ ] Dữ liệu quan trọng có atomicity/durability/backup phù hợp, không chỉ rely vào Pod lifecycle.
- [ ] Retention và TTL ghi rõ cho uploads, exports, caches và job artifacts.
- [ ] EmptyDir/PVC shared by sidecars không cho process không tin cậy xóa dữ liệu của process khác.
- [ ] Không để tokens/private keys/customer payloads trong temporary logs hoặc crash dumps trái chính sách.
- [ ] Storage class/backend có encryption at rest và key/credential management theo data classification nếu cần.

### 26.4. Log lifecycle và build cache

- [ ] Container stdout/stderr có Docker/kubelet log rotation hoặc driver retention được cấu hình.
- [ ] Log write rate, collector spool size và remote log backend availability có dashboard.
- [ ] Log sampling/deduplication giảm error storms nhưng vẫn giữ security/audit events quan trọng.
- [ ] Không thực hiện log cleanup/truncate không có evidence preservation hoặc owner approval.
- [ ] CI builder disk/cache và PR artifacts có TTL/quota/node isolation riêng production.
- [ ] Build caches không giữ build secrets/sensitive intermediate artifacts ngoài policy.
- [ ] Image GC/retention đảm bảo running images và approved rollback digests còn pull được.
- [ ] Không dùng `docker system prune -a --volumes` hoặc xóa kubelet dirs như một step automation chung.
- [ ] Khi xóa artifact/volume, có ownership, dry-run, audit và rollback/backup plan.

### 26.5. Giám sát, cảnh báo và ứng phó

- [ ] Node metrics bao gồm bytes free, inodes free theo từng device/mount (nodefs/imagefs/containerfs).
- [ ] Có metric local ephemeral usage/eviction events và biết coverage gaps của kubelet.
- [ ] Có PVC/CSI backend used/capacity/available metrics, quota và snapshots/backup growth.
- [ ] Phân biệt `ENOSPC`, `EDQUOT`, `EIO`, `read-only filesystem`, `OOMKilled` và `Evicted` trong runbook.
- [ ] App metrics có temp bytes/files, upload throughput, cleanup failures và log rate.
- [ ] Alerts gồm **absolute headroom, growth rate, projected exhaustion** và business impact.
- [ ] Có quy trình xử lý DiskPressure, dừng nguồn ghi, controlled GC, backup/restore và rollback.
- [ ] Security team có khả năng điều tra upload abuse, file traversal, log manipulation và untrusted build workloads.
- [ ] Kubelet/runtime logs/audit được giữ đủ để điều tra ngay cả khi node storage đầy.
- [ ] Review trigger gồm release mới, thay logging, tăng concurrency, đổi storage class, kubelet upgrade, cgroup/filesystem layout change.
- [ ] Không có exception về quota/retention không owner hoặc quá hạn.

### 26.6. Mẫu hồ sơ đánh giá storage

~~~text
STORAGE SAFETY REVIEW
Assessment ID / UTC time:
Workload name / namespace / cluster / owner:
Image digest and application version:
Node pool / runtime / kubelet / filesystem layout:
Data classification and retention policy:

WRITE PATH INVENTORY
  Path:
  Producer/process identity:
  Mount type: writable layer / emptyDir-disk / tmpfs / PVC / hostPath
  UID/GID and filesystem permissions:
  Temporary or durable:
  Cleanup TTL/trigger:
  Sensitive data exposure:

LOCAL EPHEMERAL STORAGE
  Container requests.ephemeral-storage:
  Container limits.ephemeral-storage:
  emptyDir sizeLimit per volume:
  Logs/writeable layer expected peak:
  Kubelet tracking mode and evidence:
  Nodefs/imagefs/containerfs actual headroom:

MEMORY-BACKED TMPFS
  tmpfs sizeLimit:
  Memory request and limit:
  Application heap/native/stack peak:
  OOM / memory pressure evidence:

PERSISTENT STORAGE
  PVC name / StorageClass / CSI driver / Volume ID:
  Requested capacity / actual filesystem used/free:
  Inodes/free:
  Backend quota, throughput/IOPS:
  Expansion/backup/snapshot/reclaim policy:

SECURITY / APPLICATION CONTROLS
  Non-root / readonly rootfs / capabilities / LSM:
  Upload and decompression bounds:
  Temporary-file path traversal/symlink safety:
  Log rotation and audit retention:
  Quotas and tenant identity:
  Availability and data integrity tests:

VALIDATION
  Intended configuration IDs:
  Actual runtime mounts / quota evidence IDs:
  Test workload/date/scope:
  Disk free bytes and inodes before/after:
  Application outcome on ENOSPC/EDQUOT:
  Pod eviction / node pressure status:
  Unsupported metrics or unknowns:
  PASS / FAIL / UNKNOWN:

FOLLOW-UP
  Remediation / owner / approver:
  Deadline and exception expiry:
  Rollback/restore procedure:
  Re-review triggers:
~~~

**Không ghi raw credentials, secrets hoặc dữ liệu người dùng** trong phiếu. Ghi tham chiếu tới evidence được phân quyền. Nếu chưa biết filesystem mount/quota support, ghi `UNKNOWN` có owner và hạn xử lý, không điền PASS theo tên field YAML.

### 26.7. Mẫu xác minh sau khi thay chính sách quota

| Bước | Kiểm tra | Kết quả mong muốn |
| --- | --- | --- |
| 1 | Applied YAML/Compose config | Đúng request/limit/path và đơn vị |
| 2 | Runtime mount/driver/kubelet details | Cơ chế quota/monitoring thực có hỗ trợ |
| 3 | Application startup/non-root | Không lỗi permission hoặc read-only path |
| 4 | Representative load, không stress nguy hiểm | Temp/log usage dưới budget, no unexpected eviction |
| 5 | Bytes/inodes/IOPS metrics | Có telemetry đúng filesystem/backend |
| 6 | Cleanup success/failure paths | Không để orphan files ngoài TTL |
| 7 | Small safe negative/error-path test | App xử lý file-too-large/read-only/quota error có kiểm soát |
| 8 | Rollout/canary | Node headroom đủ image pulls, no DiskPressure |
| 9 | Security review | Không nới hostPath/capabilities/Secret visibility |
| 10 | Evidence & owner | PASS/FAIL/UNKNOWN rõ, rollback/review triggers |

### 26.8. Chốt mức tin cậy khi đánh giá

- **PASS:** đã kiểm đúng storage scope, hiệu lực runtime/metrics, capacity và application behavior, với evidence gắn version/môi trường.
- **FAIL:** phát hiện unbounded writes, quota không enforce, missing protections hoặc storage pressure vượt SLO/risk threshold.
- **UNKNOWN:** thiếu metrics, thiếu quyền đo hoặc storage backend/driver behavior chưa xác nhận. Unknown phải có owner/deadline; không tự coi là an toàn.

Không được đánh giá toàn bộ hệ thống “không thể đầy đĩa” chỉ vì một Pod có `limits.ephemeral-storage: 1Gi`. Kiểm soát an toàn phải **phủ đúng tất cả đường ghi thực** và có phương án xử lý khi cơ chế giới hạn không đủ.

## 27. Kết luận: dung lượng đúng lớp, dữ liệu tạm đúng vòng đời

Một container có nhiều loại storage với **ngữ nghĩa hoàn toàn khác nhau**. Image/writable layer phục vụ filesystem container; stdout/stderr tạo logs ở runtime; disk-backed `emptyDir` là dữ liệu theo vòng đời Pod; `emptyDir.medium: Memory` chuyển temporary usage sang memory/OOM; PVC dùng storage backend/capacity riêng; hostPath tác động trực tiếp tới host. Mỗi loại cần giới hạn, permission, retention và monitoring phù hợp. Các lỗi đầy disk cũng không đồng nhất: **bytes, inodes, quota, I/O bottleneck, node DiskPressure và PVC full** là những tín hiệu khác nhau, đòi hỏi điều tra tại đúng mount/namespace/filesystem.

Trong Docker, ưu tiên rootfs chỉ đọc khi phù hợp, writable mounts tối thiểu, tmpfs có size limit, log rotation và kiểm backend quota của volumes. Trong Kubernetes, khai `requests`/`limits.ephemeral-storage` thực tế, `emptyDir.sizeLimit` và memory budget cho tmpfs; quản lý ResourceQuota/LimitRange, CSI/PVC, nodefs/imagefs/containerfs, kubelet eviction thresholds, garbage collection và rollback headroom. **Chỉ YAML không đủ làm bằng chứng**: cần đọc lại effective runtime configuration, metrics, errors và events trên đúng node pool/storage backend.

Về bảo mật, giới hạn capacity chỉ giảm một phần hậu quả của DoS; **upload size, archive expansion, bounded concurrency, log rate, tạo temp files an toàn, cleanup, quyền filesystem và data integrity** vẫn phải được thiết kế ở application level. Khi xảy ra DiskPressure, phối hợp app/SRE/storage/security để giảm tốc ghi, bảo toàn bằng chứng, khôi phục dữ liệu đúng cách và sửa nguyên nhân gốc, không dọn đại trà filesystem của runtime.

Mục tiêu của lưu trữ an toàn trong **DEVSECOPS_CONTAINER_SECURITY** là **không để một bug, một job hoặc một actor gây tăng dữ liệu ngoài kiểm soát dễ dàng làm cả node/cluster mất khả dụng**, đồng thời đảm bảo dữ liệu cần lưu được bảo vệ và dữ liệu tạm biến mất **đúng lúc, đúng phạm vi và theo chính sách đã được kiểm chứng**.
