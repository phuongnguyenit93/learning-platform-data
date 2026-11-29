# Phân biệt volume dạng filesystem với raw block

## Mục tiêu bài học

Một PersistentVolumeClaim (PVC) có thể cung cấp dung lượng lưu trữ cho Pod theo hai hình thức rất khác nhau: **filesystem volume** hoặc **raw block volume**. Với filesystem, container nhìn thấy một **thư mục đã mount**, có thể tạo tệp bằng API đọc/ghi thông thường. Với raw block, container nhìn thấy một **thiết bị khối** ở đường dẫn thiết bị và ứng dụng phải tự hiểu cách tổ chức dữ liệu trên các sector/block; Kubernetes **không tự tạo filesystem và không cung cấp một thư mục dữ liệu** từ thiết bị đó.

Hai kiểu có thể sử dụng cùng khái niệm **PersistentVolume (PV), PersistentVolumeClaim (PVC), StorageClass và CSI driver**, nhưng khác nhau trong cách khai báo, gắn vào container, phân quyền, kiểm thử, sao lưu, khôi phục và trách nhiệm của ứng dụng. Nhầm hai kiểu có thể khiến Pod không chạy được, không thấy đường dẫn mong muốn, hoặc nghiêm trọng hơn là **ghi đè cấu trúc dữ liệu của một thiết bị lưu trữ thật**.

Sau bài học, bạn có thể:

1. Giải thích vai trò của `spec.volumeMode: Filesystem` và `spec.volumeMode: Block` ở PV/PVC.
2. Phân biệt *block device mà hệ thống lưu trữ dùng bên dưới* với **raw block được đưa trực tiếp vào container**; một cloud disk dạng block có thể được kubelet format/mount thành filesystem volume.
3. Biết khi nào dùng `volumeMounts.mountPath` và khi nào dùng `volumeDevices.devicePath`; không dùng nhầm hai API.
4. Diễn giải đúng `ReadWriteOnce`, `ReadWriteMany`, `ReadWriteOncePod`, `volumeMode` và `StorageClass`: **access mode không phải volume mode**.
5. Theo dõi luồng PV/PVC/StorageClass → CSI provisioning → attach/stage/publish → mount filesystem hoặc expose block device vào Pod.
6. Nhận biết các điều kiện khiến PVC `Pending` hoặc Pod không mount được: thiếu driver hỗ trợ raw block, mode mismatch, capacity/access mode, binding/topology, attach limit, permissions.
7. Phân tích trách nhiệm về định dạng filesystem, `fsType`, `fsGroup`, ownership, mount permissions, application layout và tình huống sử dụng raw block.
8. Chọn cách sao lưu/khôi phục, mở rộng dung lượng và di chuyển dữ liệu có kiểm chứng, không coi snapshot block là transaction-consistent một cách tự động.
9. Thực hành an toàn trong namespace riêng: dùng filesystem PVC để tạo tệp kiểm tra; với raw block, **chỉ quan sát thiết bị read-only ở mức metadata**, tuyệt đối không chạy `mkfs`, `dd of=` hoặc lệnh phân vùng khi chưa có quy trình chuyên biệt.
10. Thiết kế runbook vận hành theo nguyên tắc **trạng thái mong muốn, quyền tối thiểu và bảo vệ dữ liệu**.

**Bối cảnh module:** Bài thuộc chương **Lưu trữ bền vững** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**: từ Pod, Deployment, Service đến networking, storage, scheduling, RBAC và autoscaling. Các ví dụ dùng YAML, `kubectl`, StatefulSet và CSI ở mức thực hành, nhưng không giả định cluster đang có một StorageClass tương thích raw block.

**Cảnh báo dữ liệu:** Tất cả IP, tên lớp lưu trữ, kích thước và thiết bị trong bài đều để minh họa. Chỉ áp dụng manifest trên cluster/namespace bạn được phép quản trị. **Không dùng thiết bị đang chứa dữ liệu thật để thử raw block. Không chạy lệnh format/ghi trên host hoặc Pod production.**

## 1. Tư duy nền tảng: hai giao diện khác nhau trên cùng lớp lưu trữ

### 1.1. Filesystem volume là gì?

Khi một PVC có:

```yaml
spec:
  volumeMode: Filesystem
```

và Pod khai báo:

```yaml
volumeMounts:
  - name: data
    mountPath: /var/lib/app/data
```

ứng dụng thấy **một thư mục** `/var/lib/app/data`. Nó có thể thực hiện:

```text
open("/var/lib/app/data/orders.db", O_CREAT | O_RDWR)
mkdir("/var/lib/app/data/archive")
rename("tmp", "current")
fsync(fd)
```

Hệ điều hành và filesystem xử lý tên tệp, thư mục, metadata, inode, quyền truy cập, phân bổ block, cache và cơ chế consistency theo loại filesystem. Trên Linux, ví dụ thường là ext4 hoặc XFS nếu phù hợp với CSI driver và hạ tầng.

**Filesystem volume không có nghĩa backend lưu trữ là file share.** Nó có thể bắt đầu từ một **block disk** do cloud/CSI cung cấp, được chuẩn bị filesystem rồi mount. Cũng có backend dạng network filesystem được mount trực tiếp. Điều quan trọng là **giao diện mà container nhận được**.

### 1.2. Raw block volume là gì?

Khi PVC có:

```yaml
spec:
  volumeMode: Block
```

và Pod khai báo:

```yaml
volumeDevices:
  - name: data
    devicePath: /dev/app-data
```

ứng dụng thấy **một block device** tại `/dev/app-data`. Đây **không phải thư mục**, và không phải Kubernetes tự tạo tệp dữ liệu.

Ứng dụng có thể:

- Sử dụng giao diện block I/O phù hợp với thiết bị; có thể cần quyền truy cập thiết bị theo runtime/CSI.
- Tự quản lý page/block layout, metadata, write ordering, consistency và recovery nếu được thiết kế để làm việc với raw device.
- Tự tạo/duy trì filesystem hoặc cấu trúc dữ liệu riêng **chỉ khi đó là yêu cầu có chủ đích và đã có quy trình kiểm soát**.

Kubernetes **không format hay mount filesystem lên raw block thay cho ứng dụng**. Nếu bạn chạy `ls /dev/app-data`, đối tượng là **device node**, không phải danh sách tệp. Nếu ứng dụng muốn lưu `/data/example.txt` bằng API file thông thường, raw block không tự đáp ứng được yêu cầu này.

### 1.3. Sơ đồ hai đường

```mermaid
flowchart TB
    S["Storage backend<br/>cloud disk / SAN / CSI volume"] --> PV["PersistentVolume"]
    PV --> PVC["PVC có volumeMode"]
    PVC --> F{"volumeMode?"}
    F -->|"Filesystem"| M["Kubelet + CSI<br/>format khi cần, stage/mount filesystem"]
    F -->|"Block"| B["CSI + kubelet/runtime<br/>expose raw block device"]
    M --> D["Trong container:<br/>thư mục /data"]
    B --> R["Trong container:<br/>thiết bị /dev/app-data"]
    D --> FA["Ứng dụng làm việc<br/>với file/directory"]
    R --> RA["Ứng dụng làm việc<br/>với block device"]
```

Đường sơ đồ là **mô hình logic**. Chi tiết `ControllerPublish`, `NodeStage`, `NodePublish`, attach/mount hoặc block mapping phụ thuộc CSI driver, hệ điều hành, runtime, loại backend và capability được driver khai báo. Không phải mọi volume đều thực hiện tất cả RPC hoặc có bước attach.

### 1.4. Bảng so sánh ngắn

| Khía cạnh | Filesystem | Raw block |
|---|---|---|
| `volumeMode` | `Filesystem` | `Block` |
| Pod field | `volumeMounts` | `volumeDevices` |
| Đường dẫn | `mountPath`, ví dụ `/data` | `devicePath`, ví dụ `/dev/app-data` |
| Container nhận | Thư mục/filesystem | Block device |
| `ls /data` | Có thể liệt kê file/thư mục | Không áp dụng nếu `/dev/app-data` là thiết bị |
| Ai quản lý file layout? | Filesystem và ứng dụng | Ứng dụng/block stack do bạn quản lý |
| Tạo filesystem tự động? | Có thể kubelet/CSI thực hiện khi volume mới cần format | Không do Kubernetes thực hiện |
| Khả năng dùng ứng dụng bình thường | Cao: logs, uploads, DB data directory | Chỉ khi ứng dụng hỗ trợ block trực tiếp |
| Sai lầm nguy hiểm | Format nhầm, mount path đè nội dung image | Viết nhầm sector, ghi đè metadata/dữ liệu |
| Điều kiện hỗ trợ | Driver/backend hỗ trợ filesystem access | Driver/backend **phải** hỗ trợ raw block |

**Tóm tắt cốt lõi:** `Filesystem` và `Block` mô tả **cách volume được trình bày trong Pod**, không tự nói lên loại ổ cứng, tốc độ hay cơ chế HA của storage backend.

## 2. Phân biệt backend “block storage” với Kubernetes raw block

### 2.1. Cloud disk thường là block storage nhưng PVC vẫn có thể là Filesystem

Ví dụ một cloud provider tạo block disk 10 GiB; CSI driver trình bày nó dưới dạng filesystem trong container:

```text
Cloud block disk
    |
CSI attach/stage
    |
Filesystem ext4 trên disk (được tạo nếu cần và phù hợp)
    |
Mount vào /var/lib/kubelet/... và container
    |
Ứng dụng: /data/customer.db
```

Trong trường hợp này:

- **Backend:** block disk.
- **PVC volumeMode:** Filesystem.
- **Giao diện ứng dụng:** thư mục/tệp.

Ngược lại, cùng một loại backend có thể được CSI driver trình bày raw device nếu plugin hỗ trợ:

```text
Cloud block disk
    |
CSI attach/stage/publish block
    |
Thiết bị /dev/app-data bên trong container
    |
Ứng dụng xử lý raw sectors / block I/O
```

Vì vậy **đừng kết luận raw block chỉ vì cloud console ghi “Block Volume”**. Phải đọc `PVC.spec.volumeMode`, PV và Pod template để biết container dùng giao diện gì.

### 2.2. Filesystem volume không phải `emptyDir`

Một Pod có thể có:

```yaml
volumes:
  - name: scratch
    emptyDir: {}
```

và mount `/tmp/scratch` như filesystem, nhưng `emptyDir` gắn với vòng đời Pod, **không phải một PV/PVC bền vững** theo nghĩa dữ liệu tiếp tục tồn tại qua việc thay Pod. Bài này tập trung **persistent volumes/PVC**.

Đừng dùng tính chất "có thư mục" để suy ra "dữ liệu bền vững". Cần xem volume source của Pod, reclaim policy, backend và vòng đời PV/PVC.

### 2.3. PersistentVolume và PersistentVolumeClaim có vai trò khác nhau

```text
StorageClass: cách/provisioner cấp volume động
       |
PVC: yêu cầu dung lượng, accessModes, volumeMode, StorageClass
       |
PV: đại diện volume cụ thể được bind
       |
Pod: yêu cầu PVC và dùng volumeMounts hoặc volumeDevices
```

**PVC** là yêu cầu lưu trữ trong namespace. **PV** là tài nguyên cấp cluster đại diện volume. Một PVC `Bound` thường trỏ tới PV thông qua `spec.volumeName` hoặc trường liên quan; Pod tham chiếu PVC qua `volumes[].persistentVolumeClaim.claimName`.

Một Pod không tự tạo nội dung filesystem cho ứng dụng chỉ vì PVC đã Bound. Giao diện volume phải đúng, container phải có quyền và backend phải được attach/mount/publish thành công.

### 2.4. Mục tiêu định dạng dữ liệu khác mục tiêu tính sẵn sàng

Chọn `volumeMode: Block` **không làm dữ liệu tự được replicate**, không đảm bảo backup, không thay lỗi application-level locking. Chọn `Filesystem` cũng không bảo đảm đồng bộ giữa nhiều writers.

Tính bền vững/sẵn sàng phụ thuộc:

- Chính sách của storage backend/CSI (replication, availability zone, snapshots, encryption).
- Access modes và cách attach/publish.
- Filesystem hoặc format dữ liệu mà ứng dụng sử dụng.
- Quy trình failover và xử lý mất Node.
- Backup/restore đã được kiểm thử.

Không dùng volumeMode làm tiêu chí duy nhất để quyết định HA của database.

## 3. volumeMode trong PV và PVC: ràng buộc hợp đồng

### 3.1. Filesystem là giá trị mặc định khi không khai báo

Trong Kubernetes PV/PVC, `volumeMode` có thể là:

```yaml
volumeMode: Filesystem
```

hoặc:

```yaml
volumeMode: Block
```

Nếu không khai báo `volumeMode`, mặc định thường là **Filesystem**. Tuy nhiên, để tăng rõ ràng khi dạy/handoff, nên viết tường minh, nhất là khi làm việc với cả hai mode trong cùng hệ thống.

### 3.2. PVC yêu cầu Filesystem

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: app-files
  namespace: storage-lab
spec:
  storageClassName: YOUR_APPROVED_STORAGE_CLASS
  accessModes:
    - ReadWriteOnce
  volumeMode: Filesystem
  resources:
    requests:
      storage: 1Gi
```

Đây là manifest minh họa, **không apply nguyên trạng**: `YOUR_APPROVED_STORAGE_CLASS` phải được thay bằng StorageClass thực **đã xác minh**. Dung lượng 1Gi có thể nhỏ hơn mức provision tối thiểu của provider hoặc chịu quota/giới hạn cụ thể.

### 3.3. PVC yêu cầu Block

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: app-raw
  namespace: storage-lab
spec:
  storageClassName: YOUR_APPROVED_RAW_BLOCK_CSI_CLASS
  accessModes:
    - ReadWriteOnce
  volumeMode: Block
  resources:
    requests:
      storage: 1Gi
```

Điều kiện quan trọng:

- StorageClass/provisioner và CSI driver **hỗ trợ raw block volume**.
- Node/kernel/runtime cho phép expose block device.
- Backend có loại volume, capacity, topology và access mode tương thích.
- Namespace/cluster có đủ quyền và quota để tạo PVC.

Một StorageClass hỗ trợ filesystem không tự bảo đảm nó cũng hỗ trợ block. **Không dùng default StorageClass để giả định raw block sẽ hoạt động**.

### 3.4. Ràng buộc volumeMode khi bind PVC ↔ PV

Một PVC yêu cầu `Block` cần bind tới PV tương thích `Block`. Một PVC yêu cầu `Filesystem` cần PV tương thích `Filesystem`. Sự không khớp mode là nguyên nhân PVC không bind tới PV ứng viên trong tình huống statically provisioned hoặc driver/dynamic provisioning không đáp ứng được yêu cầu.

Ví dụ sai về ý định:

```yaml
# PVC
spec:
  volumeMode: Block
  storageClassName: manual

# PV ứng viên
spec:
  volumeMode: Filesystem
  storageClassName: manual
```

Hai đoạn là trích minh họa, **không phải hai manifest hoàn chỉnh**. PVC Block **không được coi là phù hợp** với PV Filesystem chỉ vì có cùng capacity/access mode/class.

### 3.5. Không thể "chuyển mode" bằng cách đổi một dòng trên PVC đang có dữ liệu

Nếu bạn có một filesystem PVC đang chứa database và muốn chuyển sang raw block:

1. Đây là **thay đổi giao diện dữ liệu**, không phải chỉ đổi cách mount.
2. Ứng dụng phải hỗ trợ block-level layout/format; schema, đồng bộ và recovery khác.
3. Storage backend/CSI phải hỗ trợ provisioning và attach của chế độ mới.
4. Thường cần **tạo PVC mới đúng mode, sao lưu và migrate có kiểm chứng** theo công cụ ứng dụng.
5. Không thử patch `spec.volumeMode` trên PVC đã Bound rồi kỳ vọng kubelet tự chuyển filesystem sang block mà không mất dữ liệu.

Những trường PVC/PV sau bind có giới hạn cập nhật; **đừng cố vượt qua validation bằng cách sửa trực tiếp storage backend hoặc Kubernetes API object**. Có kế hoạch migration, downtime hoặc dual-write theo ứng dụng, snapshot/backup và điểm rollback.

## 4. Pod YAML: volumeMounts khác volumeDevices ra sao?

Hai API fields có tên gần giống nhưng phục vụ hai kiểu giao diện khác nhau. Quy tắc dễ nhớ là:

> **Filesystem PVC → `volumeMounts.mountPath`. Raw block PVC → `volumeDevices.devicePath`.**

### 4.1. Pod sử dụng filesystem PVC

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: fs-consumer
  namespace: storage-lab
spec:
  restartPolicy: Never
  containers:
    - name: reader
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "Filesystem volume:"
          ls -ld /data
          exec sleep 3600
      volumeMounts:
        - name: persistent-data
          mountPath: /data
  volumes:
    - name: persistent-data
      persistentVolumeClaim:
        claimName: app-files
```

Pod sẽ chờ PVC `app-files` trong **cùng namespace** sẵn sàng. Khi mount thành công, `/data` là thư mục của filesystem đã được CSI/kubelet cung cấp. Container dùng công cụ file thông thường như `ls`, `mkdir`, `stat`, `cp` và API filesystem.

### 4.2. Pod sử dụng raw block PVC

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: block-consumer
  namespace: storage-lab
spec:
  restartPolicy: Never
  containers:
    - name: inspector
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          if [ -b /dev/app-data ]; then
            echo "A block device is present"
          else
            echo "Expected block device is missing" >&2
            exit 1
          fi
          ls -l /dev/app-data
          exec sleep 3600
      volumeDevices:
        - name: persistent-data
          devicePath: /dev/app-data
  volumes:
    - name: persistent-data
      persistentVolumeClaim:
        claimName: app-raw
```

**Ý nghĩa:**

- `volumes[].name=persistent-data` liên kết tên volume trong Pod với PVC `app-raw`.
- `volumeDevices[].name=persistent-data` nói rằng container cần thiết bị của volume đó.
- `devicePath=/dev/app-data` là đường dẫn **thiết bị khối bên trong container**, không phải một thư mục.
- `[ -b /dev/app-data ]` kiểm tra metadata đường dẫn có thuộc kiểu block device không; **không ghi dữ liệu**.
- `ls -l` chỉ quan sát loại thiết bị và mode/owner, không định dạng hoặc phá dữ liệu.

**Đây là ví dụ chỉ đọc.** Nó không chứng minh ứng dụng có quyền mở thiết bị để ghi, và cũng không chứng minh hiệu năng. Nếu CSI driver không hỗ trợ block hoặc Pod Security/Node runtime không cho expose thiết bị, Pod có thể bị Pending/ContainerCreating với Events tương ứng.

### 4.3. Không hoán đổi hai field

**Không đúng đối với PVC Block:**

```yaml
volumeMounts:
  - name: raw-data
    mountPath: /data
```

**Không đúng đối với PVC Filesystem:**

```yaml
volumeDevices:
  - name: files
    devicePath: /dev/data0
```

Kubelet/API validation và plugin sẽ không thể hiện thực hóa chúng theo mục tiêu. Tùy phiên bản và giai đoạn kiểm tra, lỗi có thể xuất hiện khi admission, scheduling hoặc mount/setup.

Một volume có thể được tham chiếu qua `volumeMounts` hoặc `volumeDevices` theo mode tương ứng, **không được trộn hai cách cho cùng volume với kỳ vọng một bên tự chuyển đổi sang bên còn lại**.

### 4.4. Mount path chứa dữ liệu image sẽ bị che khuất

Với filesystem:

```yaml
volumeMounts:
  - name: data
    mountPath: /opt/app/data
```

Nếu image đã có file ở `/opt/app/data`, nội dung ở thư mục đó có thể **bị che bởi mounted filesystem** khi container chạy. Đây không phải Kubernetes xóa file của image, nhưng ứng dụng **không nhìn thấy nội dung image ở đường dẫn đó**.

Đừng mount PVC vào `/etc`, `/bin` hoặc thư mục startup có dữ liệu quan trọng khi chưa hiểu ảnh hưởng. Với raw device, `devicePath` cũng phải tránh trùng một thiết bị/đường dẫn hệ thống quan trọng.

### 4.5. Một Pod nhiều container

Hai container cùng Pod có thể cùng mount filesystem PVC (theo capability và access mode) vào những đường dẫn riêng, vì chúng chạy trên cùng Node. Nhưng điều đó **không làm ứng dụng tự có cơ chế khóa tệp hoặc transaction coordination**.

Với raw block, nhiều process/container cùng mở một block device để ghi là tình huống đặc biệt rủi ro. Chỉ thực hiện nếu hệ thống ứng dụng/block stack hỗ trợ **multi-writer/locking/clustered coordination** và backend/driver cho phép. Một lỗi ghi đồng thời có thể phá dữ liệu dù Pod và PV đều ở trạng thái Running/Bound.

### 4.6. readOnly và quyền ghi

Không nên cho rằng mọi mount là read-only hoặc read-write chỉ vì tên PVC. Quyền thực tế chịu ảnh hưởng:

- Trường read-only ở nơi được API hỗ trợ cho filesystem/volume source.
- Storage backend và CSI access capability.
- Filesystem mount options.
- Unix owner/mode/ACL/SELinux và security context.
- Runtime device permissions/cgroup khi raw device.
- Các cơ chế cấp quyền cụ thể của driver/nền tảng.

**Chế độ `Block` không tự trao quyền root hay quyền ghi vào mọi thiết bị trên Node.** Nó chỉ trình bày volume được phép tới container theo driver/runtime; quyền thực tế vẫn phải được kiểm tra.

## 5. CSI, StorageClass và khả năng hỗ trợ raw block

### 5.1. Tại sao StorageClass quan trọng?

`StorageClass` mô tả cách provisioner tạo volume theo profile lưu trữ (driver, parameters, reclaim policy mặc định, binding mode, expansion support khi được khai báo). Ví dụ khái niệm:

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: example-csi
provisioner: csi.example.invalid
reclaimPolicy: Delete
volumeBindingMode: WaitForFirstConsumer
allowVolumeExpansion: true
```

**Không apply manifest này:** `csi.example.invalid` là tên giả, không có CSI driver tương ứng. Chỉ dùng để nhận diện các trường:

- `provisioner`: ai xử lý yêu cầu cấp volume.
- `reclaimPolicy`: cách PV/backend được xử lý sau khi PVC giải phóng trong đường provisioning phù hợp.
- `volumeBindingMode`: khi nào bind/provision, có xét Pod scheduling/topology không.
- `allowVolumeExpansion`: StorageClass cho phép yêu cầu mở rộng PVC khi driver/backend hỗ trợ.

**StorageClass không có một cờ phổ quát “supportsRawBlock: true”** trong API chuẩn. Capability Block phụ thuộc CSI driver/backend và cấu hình triển khai, thường được biết qua tài liệu nhà cung cấp, version và thử nghiệm trên cluster.

### 5.2. CSI volume capabilities: mount và block

Ở mức khái niệm CSI, volume có thể được publish theo khả năng tương ứng **mount** hoặc **block**, kết hợp access modes mà driver quảng bá/hỗ trợ. Kubernetes dùng các thông tin đó và giai đoạn setup/attach/publish để tạo giao diện Pod.

```text
PVC volumeMode=Filesystem
  -> yêu cầu volume có giao diện mount filesystem
  -> CSI node operations tương ứng
  -> Pod volumeMounts

PVC volumeMode=Block
  -> yêu cầu raw block capability
  -> CSI node operations tương ứng
  -> Pod volumeDevices
```

Nếu driver không hỗ trợ kiểu được yêu cầu, lỗi có thể nằm ở **provisioning, attach hoặc node publish** tùy provider. Một PVC `Pending` không luôn là nguyên nhân duy nhất; PVC có thể `Bound` nhưng Pod vẫn không sử dụng được nếu Node plugin/runtime thất bại.

### 5.3. Static PV hay dynamic provisioning?

**Dynamic:** PVC yêu cầu storage; external CSI provisioner tạo backend volume/PV (theo StorageClass và binding mode) khi đủ điều kiện.

**Static:** administrator tạo PV đại diện backend volume có sẵn, rồi PVC tương thích bind vào PV đó.

Dù ở cách nào, các thuộc tính như **volumeMode, capacity, accessModes, storageClass, selector/volumeName và topology** phải tương thích theo cơ chế binding.

Static raw block PV là thao tác **rủi ro cao** nếu trỏ sai device/volumeHandle; một PV metadata hợp lệ không đảm bảo target chứa dữ liệu mà bạn được quyền ghi. Bài không yêu cầu tạo static PV trỏ vào disk thật.

### 5.4. Ví dụ static PV chỉ để đọc hiểu

```yaml
apiVersion: v1
kind: PersistentVolume
metadata:
  name: example-static-raw-pv
spec:
  capacity:
    storage: 10Gi
  volumeMode: Block
  accessModes:
    - ReadWriteOnce
  persistentVolumeReclaimPolicy: Retain
  storageClassName: manual-raw
  csi:
    driver: csi.example.invalid
    volumeHandle: DO_NOT_APPLY_EXAMPLE_HANDLE
```

**Không apply:** đây là sơ đồ PV với driver/handle giả. Cố tình không cung cấp target disk hoặc credential thật để tránh nhầm thao tác. Việc tạo PV static đúng cần tham khảo CSI provider và xác minh volume handle, topology, reclaim policy, permissions.

### 5.5. volumeBindingMode: Immediate hay WaitForFirstConsumer

| Kiểu binding | Ý tưởng | Điều cần nhớ |
|---|---|---|
| `Immediate` | Bind/provision khi PVC được tạo (trong điều kiện có thể) | Có thể cấp volume trước khi biết Pod thực sự nằm trên Node/zone nào |
| `WaitForFirstConsumer` | Trì hoãn việc bind/provision phù hợp đến khi có Pod tiêu thụ, xét scheduling/topology | PVC `Pending` **chưa hẳn là lỗi** nếu chưa có consumer |

Với volume gắn zone cụ thể, Kubernetes scheduler phối hợp với storage binding để tránh provision volume ở nơi Pod không thể chạy. Điều này quan trọng cho cả Filesystem lẫn Block; **volumeMode không thay thế topology constraints**.

Không dùng `spec.nodeName` để ép Pod vào Node nhằm “giúp PVC bind” khi StorageClass dùng WaitForFirstConsumer; cách bypass scheduler có thể khiến PVC cứ Pending. Nếu cần đặt Node, ưu tiên node affinity/selector hợp lệ và xét PV topology.

### 5.6. Access modes là một trục khác

Các giá trị thường gặp:

| Access mode | Ý nghĩa ở mức PV/PVC | Lưu ý |
|---|---|---|
| `ReadWriteOnce` (RWO) | Volume có thể được mount read-write bởi **một Node** tại một thời điểm theo khả năng backend | Không đồng nghĩa duy nhất một Pod, nhiều Pod trên **cùng Node** vẫn có thể truy cập |
| `ReadOnlyMany` (ROX) | Có thể mount read-only từ nhiều Node nếu backend hỗ trợ | Không thay thế quyền Unix/app |
| `ReadWriteMany` (RWX) | Có thể mount read-write từ nhiều Node nếu backend hỗ trợ | Không chứng minh ghi đồng thời an toàn ở lớp ứng dụng |
| `ReadWriteOncePod` (RWOP) | Một Pod có thể dùng PVC theo semantics hỗ trợ | Cần driver/CSI/version phù hợp; không suy cho mọi backend |

**Không có quan hệ:** “RWO = filesystem” hoặc “RWX = raw block”. Access mode nói về **mô hình truy cập**, còn volumeMode nói về **giao diện được trình bày**. Khả năng kết hợp thực tế do driver/backend quyết định.

Các mode là phần của scheduling/attach/mount semantics và không thay cho auth/permission, transaction, locks, fencing, chống split-brain hoặc bảo vệ dữ liệu khi hai ứng dụng cùng ghi.

### 5.7. Driver capabilities và quyền của cluster

Trước khi yêu cầu raw block, hỏi đội nền tảng:

1. CSI driver nào đang quản lý StorageClass này?
2. Driver và phiên bản đó hỗ trợ raw Block qua Kubernetes/CSI không?
3. Backing store là local disk, cloud volume, SAN hay replicated device?
4. Hỗ trợ hệ điều hành/Node architecture nào?
5. Các access modes hợp lệ? Có RWOP không?
6. Volume có hỗ trợ snapshots/clone/expansion không?
7. Có các ràng buộc zone/Node topology hoặc attach limits?
8. Device permissions, non-root container và Pod Security có đáp ứng không?
9. Encryption/backup/recovery và reclaim policy ra sao?
10. Có cluster thử nghiệm để xác minh `volumeDevices` trước khi đưa vào production không?

Không xin quyền cluster-admin chỉ để xem capability; khi cần thông tin nhạy cảm, người dùng ứng dụng nên nhận câu trả lời từ đội platform qua tài liệu hoặc runbook.

## 6. Filesystem setup: định dạng, mount, fsType và dữ liệu cũ

### 6.1. Khi nào filesystem được tạo?

Với một volume backend dạng block và PVC `Filesystem`, tùy plugin/kubelet:

- Nếu volume mới/trống và cần filesystem, lớp quản lý volume có thể **format lần đầu** theo fsType hỗ trợ.
- Sau đó filesystem được mount vào vị trí Node/kubelet và publish vào container.
- Những lần Pod tái tạo và volume được remount, hệ thống thường **không format lại một filesystem đã có dữ liệu**.

**Không được dựa vào mô tả tổng quát này để gắn một disk lạ lên production:** nếu driver nhận dạng sai, thiết bị trỏ nhầm hoặc có cấu hình incompatibility, vẫn có rủi ro dữ liệu. Chỉ dùng backend/PVC mà bạn có quyền sở hữu, kiểm tra provider docs và backup.

### 6.2. fsType là gì, khác volumeMode ra sao?

`volumeMode: Filesystem` nói **giao diện cần mount thành filesystem**. `fsType` nói **kiểu filesystem** như ext4/XFS khi backend/driver cho phép chọn.

Với CSI, loại filesystem có thể được cấu hình theo CSI volume attributes, StorageClass parameters hoặc trường có ý nghĩa do driver hỗ trợ. **Không có một field PVC chuẩn `spec.fsType` có thể đổi tùy ý cho mọi CSI**.

Raw block PVC không nhờ Kubernetes tạo ext4/XFS trên device. Nếu ứng dụng của bạn cần ext4 chứa tệp thông thường, chọn filesystem PVC thay vì tự format raw block từ container, trừ khi có lý do/kiến trúc đã được đánh giá riêng.

### 6.3. mount options không đồng nghĩa block-mode

Filesystem có thể hỗ trợ mount options như `noatime`, `ro` theo backend/config. Những tùy chọn đó khác với volumeMode. Một filesystem mount `readOnly` vẫn là **filesystem volume**, không thành raw device.

StorageClass/PV `mountOptions` không được mọi plugin hỗ trợ giống nhau; mount option không hợp lệ có thể khiến Pod mount thất bại. Hãy cấu hình qua nhà cung cấp và quy trình thay đổi được kiểm chứng.

### 6.4. Filesystem permissions và fsGroup

Ứng dụng non-root ghi vào filesystem PVC có thể bị:

```text
Permission denied: /data/app.db
```

Các yếu tố cần xem:

- `runAsUser`/`runAsGroup` của container.
- Owner/mode/ACL/SELinux của filesystem và tệp đang có.
- `fsGroup`, `fsGroupChangePolicy` nếu CSI/runtime hỗ trợ tương ứng.
- Mount read-only hoặc security context của Pod.
- Storage driver hỗ trợ delegated fsGroup/ownership như thế nào.

Trích PodSpec:

```yaml
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
```

Đoạn này **không bảo đảm** mọi driver sẽ tự đổi quyền mọi file; hành vi thuộc capability, policy và driver. Với volume lớn, việc chỉnh ownership đệ quy có thể gây chậm mount/startup. Không chạy `chmod -R 777 /data` để “sửa nhanh” production.

### 6.5. Raw block permissions khác filesystem permissions

Raw block path là **device node**, không phải filesystem root directory. Quyền truy cập thiết bị chịu ảnh hưởng runtime, CSI driver, thiết lập Node và Unix device ownership/cgroup.

**Đừng giả định `fsGroup` luôn giải quyết được quyền ghi raw block** chỉ vì nó có ích cho một số filesystem volumes. Trên một số môi trường, non-root container không thể mở device khi policy/cgroup không cho phép; cần giải pháp driver/runtime được nhà cung cấp hỗ trợ. Không bật `privileged: true` để lách giới hạn khi chưa có phê duyệt security.

### 6.6. Nếu ứng dụng chạy với quyền root?

Chạy root có thể vượt qua một số hạn chế Unix permissions nhưng **không phải phương án mặc định tốt**. Raw block device đặc biệt nguy hiểm vì ứng dụng có thể ghi trực tiếp sector quan trọng. Các giới hạn Pod Security, seccomp, AppArmor/SELinux và hạn chế capability vẫn cần được xét.

Thực hành lab chỉ **đọc metadata device**; không đòi cấu hình privileged hay hostPath để truy cập ổ host.

## 7. Scheduling, attach và vòng đời Pod

### 7.1. PVC Bound không có nghĩa Pod đã dùng được volume

Một chuỗi trạng thái thường gặp:

```text
PVC được tạo
  ↓
Provisioner hoặc PV binder xử lý yêu cầu
  ↓
PVC Bound với PV phù hợp
  ↓
Scheduler chọn Node đáp ứng Pod + storage topology
  ↓
Attach volume tới Node nếu backend yêu cầu
  ↓
CSI NodeStage/NodePublish, mount hoặc expose block
  ↓
Container khởi động với thư mục/thiết bị
```

Tùy `volumeBindingMode`, việc bind/provision có thể được trì hoãn tới khi có consumer; thứ tự thao tác thực tế không luôn tuyến tính như sơ đồ. Điều quan trọng:

- PVC `Bound` chỉ phản ánh **binding ở API/storage**, không chứng minh file mount/device trong container đã hoạt động.
- Pod `Pending` có thể vì scheduling hoặc PVC chưa bind.
- Pod `ContainerCreating` kéo dài có thể vì attach/stage/publish/mount lỗi.
- Pod `Running` nhưng ứng dụng báo I/O error vẫn cần kiểm tra filesystem, quyền, ứng dụng và backend.

### 7.2. Node affinity của PV và vùng khả dụng

Một disk được cấp trong availability zone A không nhất thiết attach được vào Node ở zone B. Với static local PV, `nodeAffinity` của PV là một ràng buộc đặc biệt quan trọng.

```text
Pod muốn Node B
  AND
PV chỉ usable tại Node/zone A
  =>
Scheduler không tìm được placement hợp lệ
```

Lưu ý **volumeMode Filesystem hay Block không xóa ràng buộc locality**. Raw block không mang nghĩa “truy cập trực tiếp từ mọi Node”.

### 7.3. Multi-Attach error và ReadWriteOnce

Khi một PVC RWO đang gắn tại Node A, Pod mới trên Node B có thể gặp thông báo kiểu:

```text
Multi-Attach error for volume ...
```

Đây không tự chứng minh PV hỏng; backend có thể chỉ cho phép một Node attach read-write tại một thời điểm. Trường hợp này thường xuất hiện lúc Deployment rollout, reschedule hoặc Node lỗi:

- Pod cũ chưa release volume.
- Volume detach khỏi Node cũ chưa hoàn tất.
- Pod mới được schedule sang Node khác.
- Storage controller/CSI đang chờ attach hợp lệ.

**Không force-detach từ cloud console hoặc xóa Pod `--force --grace-period=0` chỉ để hết lỗi**. Nếu Node cũ còn ghi dữ liệu, có nguy cơ data corruption/split-brain. Cần runbook fencing, xác nhận workload, kiểm tra attach state với đội storage.

### 7.4. RWO không đồng nghĩa một Pod

RWO cho phép truy cập read-write từ **một Node**, và có thể nhiều Pod cùng Node sử dụng PVC theo điều kiện backend/driver. Điều này khác `ReadWriteOncePod`, vốn hướng tới giới hạn **một Pod** trên những CSI environment được hỗ trợ.

Không sử dụng RWO như "lock ứng dụng". Nếu cần duy nhất một writer, cân nhắc:

1. Thiết kế workload controller và số replicas.
2. RWOP nếu được hỗ trợ phù hợp.
3. Fencing/lease/leader election đúng cách.
4. Database lock/transaction theo ứng dụng.
5. Hạn chế quyền truy cập/backup phục hồi.

### 7.5. Deployment và StatefulSet

Deployment phù hợp nhiều workload stateless. Nếu Deployment dùng **một PVC RWO dùng chung** với nhiều replicas, việc rollout/scheduling trên nhiều Node có thể gây attach conflict hoặc ghi đồng thời. Có ngoại lệ theo topology, nhưng không nên xem RWO như một cách triển khai database nhiều writer tự động.

StatefulSet có `volumeClaimTemplates` giúp mỗi ordinal có một PVC riêng:

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: sample-db
  namespace: storage-lab
spec:
  serviceName: sample-db-headless
  replicas: 2
  selector:
    matchLabels:
      app: sample-db
  template:
    metadata:
      labels:
        app: sample-db
    spec:
      containers:
        - name: database
          image: example.invalid/db:1.0
          volumeMounts:
            - name: data
              mountPath: /var/lib/example
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        storageClassName: YOUR_APPROVED_STORAGE_CLASS
        accessModes:
          - ReadWriteOnce
        volumeMode: Filesystem
        resources:
          requests:
            storage: 10Gi
```

**Không apply manifest minh họa**: image, StorageClass và Service headless chưa được cung cấp. Ý chính là mỗi Pod ordinal có PVC riêng như `data-sample-db-0` và `data-sample-db-1` theo quy tắc tên.

Với raw block, một StatefulSet chuyên dụng có thể dùng `volumeDevices` cùng PVC template `volumeMode: Block` nếu ứng dụng/driver hỗ trợ; **không tự chuyển database filesystem sang raw block** chỉ vì StatefulSet hỗ trợ PVC template.

### 7.6. Scale down hoặc xóa StatefulSet không đồng nghĩa xóa PVC

Tùy chính sách bảo lưu PVC của StatefulSet, PVC có thể được giữ hoặc được xóa theo các tình huống scale/delete. StorageClass/PV có `reclaimPolicy` riêng sau khi PVC bị xóa.

**Không suy rằng xóa controller là chắc chắn dữ liệu đã mất, cũng không suy dữ liệu chắc chắn còn nguyên.** Cần xem:

- `persistentVolumeClaimRetentionPolicy` của StatefulSet nếu được cấu hình/hỗ trợ.
- Số PVC còn lại sau scale/delete.
- `PersistentVolume.reclaimPolicy` và driver cleanup semantics.
- Snapshot/backup và vòng đời volume thực ở backend.

Khi thực hành, không dùng thao tác xóa StatefulSet/PVC thật để tìm hiểu retention. Lab chỉ dùng dữ liệu thử nghiệm và nhấn mạnh phạm vi sở hữu.

## 8. Chọn filesystem hay raw block theo nhu cầu ứng dụng

### 8.1. Đừng mặc định raw block nhanh hơn

Một quan niệm phổ biến là “bỏ filesystem thì luôn tăng IOPS”. Thực tế:

- Filesystem có page cache, metadata management, journaling, read-ahead và nhiều tối ưu I/O.
- Raw block bỏ đi **một lớp abstraction**, nhưng ứng dụng phải quản lý buffer/cache, alignment, concurrency, flush/barrier và durability chính xác.
- Thông lượng, độ trễ và IOPS phụ thuộc backend, CSI, kernel, filesystem, cỡ block, số queue, page cache và workload.
- Thử benchmark raw mà không bảo đảm dữ liệu test được phép ghi có thể phá volume; benchmark bằng lệnh ghi vào device production là không chấp nhận được.

Nếu ứng dụng đã lưu tệp thông thường (ảnh, log, dữ liệu SQLite/PostgreSQL/MySQL theo cấu hình thông dụng), **Filesystem PVC thường là lựa chọn đúng**. Chỉ chọn raw block khi ứng dụng **được thiết kế và kiểm thử** để sử dụng block device trực tiếp.

### 8.2. Khi filesystem phù hợp

Tình huống phổ biến:

- Ứng dụng web lưu user uploads trong thư mục.
- Một cơ sở dữ liệu sử dụng data directory theo tài liệu của nhà sản xuất.
- Job tạo file kết quả, checkpoint hoặc artifact cần giữ lâu hơn vòng đời Pod.
- Ứng dụng cần thư mục, đường dẫn file, quyền Unix, file locking hoặc tool backup file-based.
- Workload triển khai đơn giản qua volumeMounts và fsGroup phù hợp.

Không biến filesystem PVC thành **nơi tập trung logs** nếu platform có logging pipeline phù hợp; lưu trữ bền vững nên dựa trên yêu cầu dữ liệu, retention và vận hành.

### 8.3. Khi raw block có lý do hợp lệ

Raw block có thể phù hợp với phần mềm chuyên dụng:

- Một storage engine có **block allocator và on-disk format riêng**, được hỗ trợ chính thức.
- Một ứng dụng/VM subsystem yêu cầu trực tiếp block device theo kiến trúc đã xác minh.
- Một hệ thống database/storage đặc biệt chủ động quản lý block layout và recovery.
- Một workload muốn tránh filesystem do đặc tính kỹ thuật được chứng minh **bằng benchmark trên test volume riêng**.

**Không giả định mọi database hỗ trợ raw device.** Nhiều database phổ biến yêu cầu filesystem path hoặc block device đã được một lớp khác format/mount; nếu vendor chỉ hỗ trợ thư mục dữ liệu, raw block PVC là sai giao diện.

### 8.4. Ma trận quyết định

| Câu hỏi | Filesystem thường phù hợp | Raw block có thể phù hợp |
|---|---|---|
| Ứng dụng dùng đường dẫn file/thư mục? | **Có** | Không trực tiếp |
| App biết block offsets, alignment, barriers? | Không cần tự quản lý mức thấp | **Phải biết** hoặc dùng block engine phù hợp |
| Cần copy/restore từng file qua công cụ thông thường? | Thường thuận tiện | Cần công cụ biết định dạng dữ liệu |
| Cần quyền file ACL/fsGroup? | Có cơ chế thường dùng theo driver | Quyền thiết bị/runtime khác |
| CSI có hỗ trợ block? | Không phải điều kiện cho filesystem | **Bắt buộc** |
| Dữ liệu được bảo vệ khi mất Pod? | Phụ thuộc PVC/backend | Cũng phụ thuộc PVC/backend |
| Cần IOPS/latency tốt? | Cần benchmark và tuning | Cũng cần benchmark; không tự tốt hơn |
| App hỗ trợ writer coordination? | Cần khi nhiều writer | Đặc biệt quan trọng khi block multi-writer |
| Rủi ro của lệnh format/ghi nhầm? | Cao nếu chỉ sai volume | **Rất cao** vì ghi sector trực tiếp |

### 8.5. Yêu cầu latency và consistency

Lý do chọn raw block cần **định lượng**: workload read/write size, random/sequential, fsync frequency, tail latency, IO depth, CPU overhead, transaction semantics. Nếu không có số liệu và support matrix, raw block có thể chỉ thêm rủi ro.

Ví dụ: một ứng dụng yêu cầu đảm bảo durability sau khi trả HTTP 200. Dù Filesystem hay Block, nó cần gọi flush/sync theo API phù hợp và xử lý lỗi backend. **Không thể coi mỗi lệnh ghi đã bền vững chỉ vì volume là PVC**.

## 9. Đo dung lượng và hiệu năng: phải dùng công cụ tương ứng

### 9.1. Filesystem: df, du và các cảnh báo

Trong container filesystem PVC:

```bash
df -h /data
du -sh /data
ls -la /data
```

Các lệnh chỉ đọc ở trên mô tả:

- `df`: dung lượng filesystem được mount và phần đã dùng theo filesystem.
- `du`: tổng dung lượng file/directory có thể duyệt trên đường dẫn.
- `ls`: file/permissions.

Giữa `df` và `du` có thể lệch do filesystem metadata, open-but-deleted files, sparse files, snapshot hoặc cơ chế backend. Đừng mặc định mọi file bên trong PVC đều được tính như một ổ local.

### 9.2. Raw block: không có filesystem để đo bằng du

Trên raw block path `/dev/app-data`:

- `ls -l /dev/app-data` kiểm tra device node/permissions.
- `test -b /dev/app-data` kiểm tra loại thiết bị.
- Nếu image có tool phù hợp và quyền: `blockdev --getsize64 /dev/app-data` hoặc `lsblk` có thể đọc metadata kích thước. **Không phải image nào cũng có các tool này.**
- Metadata như capacity trên PVC/PV là một nguồn thông tin khác, cần đối chiếu với CSI/backend.

**Không dùng `du -sh /dev/app-data` để suy lượng dữ liệu ứng dụng đang dùng**. Một block device không có khái niệm "file nào đang chiếm bao nhiêu" nếu chưa có filesystem hoặc ứng dụng có metadata layout.

### 9.3. Raw device benchmark có thể phá dữ liệu

Ví dụ lệnh sau là **NGUY HIỂM, KHÔNG CHẠY**:

```bash
# CẤM dùng làm bài test: ghi đè nội dung đầu block device.
dd if=/dev/zero of=/dev/app-data bs=1M count=4

# CẤM chạy trên volume đang chứa dữ liệu:
mkfs.ext4 /dev/app-data
```

Hai lệnh này có thể hủy metadata và dữ liệu của volume; đưa vào bài **chỉ để nhận diện cảnh báo**. Không chạy chúng trên lab nếu chưa có quy trình tạo volume disposable được phép phá và hiểu toàn bộ ảnh hưởng.

Benchmark đúng cần một **test volume mới, không có dữ liệu, không gắn đồng thời vào app**, cùng công cụ biết giới hạn device và phương án cleanup. Bài này chỉ thực hành kiểm tra metadata, không benchmark ghi.

### 9.4. Storage metrics và filesystem stats

Một số CSI drivers hỗ trợ NodeGetVolumeStats và metrics Kubernetes như:

```text
kubelet_volume_stats_capacity_bytes
kubelet_volume_stats_available_bytes
kubelet_volume_stats_used_bytes
```

Nhưng hỗ trợ, độ chính xác và ngữ nghĩa **phụ thuộc volume/driver và volumeMode**. Với raw block, filesystem used/available bytes không có cùng nghĩa vì không có filesystem metadata; driver có thể báo dung lượng device nhưng không biết ứng dụng đã dùng bao nhiêu logical blocks.

Không tuyên bố "không có metrics = PVC không dùng dung lượng". Theo dõi backend-specific disk/IOPS/latency và application telemetry khi cần.

### 9.5. Thiết kế cảnh báo

| Filesystem | Raw block |
|---|---|
Filesystem free space, inode usage, read-only remount | Device capacity, I/O latency/errors, app-specific free-block accounting |
| `df`, filesystem metrics, app files | Block device metadata, CSI/backend stats, app format metadata |
| File permission/ownership problems | Device permission/runtime/driver problems |
| Inode exhaustion, filesystem corruption | App block layout corruption, bad sector/backend I/O, partition metadata nếu có |

**Cả hai** cần theo dõi PVC binding, CSI health, backend quota/cost, node attach limits, backup và restore drill.

## 10. Mở rộng dung lượng: filesystem grow khác raw capacity

### 10.1. PVC expansion không phải chuyển volumeMode

Một StorageClass có `allowVolumeExpansion: true` có thể cho phép người dùng tăng kích thước PVC theo khả năng driver/backend:

```yaml
spec:
  resources:
    requests:
      storage: 20Gi
```

Đây là **trích PVC** để hiểu trường, không phải patch đã được phê duyệt. Kích thước yêu cầu mới phải tuân quota, backend limits và chính sách của StorageClass. Kubernetes thường hỗ trợ **mở rộng** volume trong điều kiện thích hợp, **không hỗ trợ thu nhỏ tùy ý** PVC/backend chỉ bằng sửa con số.

**Thay đổi dung lượng không tự chuyển Filesystem thành Block**, không đổi access mode và không sửa dữ liệu ứng dụng.

### 10.2. Filesystem expansion có hai lớp

Khi tăng một filesystem PVC trên block backend, có thể cần:

1. **Controller/backend expansion:** tăng capacity device/volume.
2. **Node/filesystem expansion:** làm filesystem nhận biết phần dung lượng mới, tùy filesystem, driver và thời điểm volume được mount.

Trên driver/filesystem hỗ trợ, expansion có thể được thực hiện khi volume đang được sử dụng. Trong trường hợp khác, cần thời điểm mount lại/restart Pod hoặc điều kiện bổ sung. **Không tự restart Pod database production nếu chưa có runbook về filesystem expansion**.

Kiểm tra `kubectl describe pvc`, PVC conditions/events và dung lượng filesystem thực (`df -h /data`) sau khi hoàn tất. PVC spec tăng chưa chắc filesystem/app ngay lập tức nhìn thấy capacity mới.

### 10.3. Raw block expansion có trách nhiệm riêng

Với raw block:

- Backend có thể tăng số byte/block của device.
- Container/device layer cần nhìn thấy kích thước mới theo implementation.
- Ứng dụng hoặc storage engine phải **tự nhận diện và sử dụng** thêm capacity nếu định dạng on-disk yêu cầu.
- Nếu trên raw device có partition table hoặc filesystem do ứng dụng tự tạo, bạn phải quản lý việc resize **theo ứng dụng/OS**; Kubernetes không tự quản lý layout đó.

Không chạy `growpart`, `parted`, `resize2fs` hoặc lệnh block write khi chưa hiểu device thực và quy trình vendor. Những thao tác này có thể gây corruption nếu áp vào sai device hoặc trong khi ứng dụng đang ghi.

### 10.4. Trạng thái khi expansion lỗi

Triệu chứng có thể gồm:

- PVC request đã tăng nhưng capacity/status vẫn cũ.
- PVC/Event báo lỗi quota hoặc backend không hỗ trợ.
- Pod mount lỗi sau khi backend resize.
- Filesystem chưa nhận thêm dung lượng.
- Raw application vẫn báo hết free blocks dù block device đã lớn hơn.

Thứ tự chẩn đoán:

1. Xác minh PVC/StorageClass/PV đúng volume.
2. Đọc Events, conditions, CSI controller/node logs qua quyền phù hợp.
3. So sánh backend capacity với PVC status.
4. Với Filesystem: kiểm tra filesystem được mount và tool `df`.
5. Với Block: kiểm tra device capacity read-only và application metadata.
6. Chỉ thực hiện bước repair/resize manual được nhà cung cấp phê duyệt, có backup/rollback.

## 11. Snapshot, backup và khôi phục: dữ liệu phải nhất quán

### 11.1. VolumeSnapshot không tự là backup hoàn chỉnh

Trong cluster có **CSI snapshot controller và driver snapshot support**, resource `VolumeSnapshot` có thể yêu cầu snapshot tại backend theo một `VolumeSnapshotClass` phù hợp. Tuy nhiên:

- Không phải mọi CSI driver/StorageClass hỗ trợ snapshot.
- Snapshot thường là **ảnh trạng thái của volume/block tại thời điểm nhất định**, không có nghĩa ứng dụng đã flush mọi buffer/transaction.
- Snapshot có thể phụ thuộc backend và **không thay bản sao lưu nằm ở failure domain khác**.
- Lifecycle, retention, encryption, cost và restore behavior tùy provider.

**Với cả Filesystem lẫn raw Block, snapshot không tự bảo đảm application-consistent backup.** Một database cần checkpoint, quiesce, WAL/redo log handling, transaction consistency và restore drill theo tài liệu ứng dụng.

### 11.2. Phân biệt crash-consistent và application-consistent

| Kiểu | Ý nghĩa | Rủi ro nếu hiểu sai |
|---|---|---|
| Crash-consistent | Ảnh tương đương dữ liệu được lưu tại một thời điểm xảy ra crash theo cơ chế backend | Có thể thiếu buffered writes, cần recovery journal/WAL |
| Filesystem-consistent | Filesystem metadata/state được xử lý phù hợp theo công cụ freeze/flush được hỗ trợ | Vẫn chưa đảm bảo logic transaction đa volume |
| Application-consistent | Ứng dụng được quiesce/checkpoint/backup theo quy trình nhất quán | Cần phối hợp app và thời điểm snapshot/backup |

Với cơ sở dữ liệu có data files và WAL ở **nhiều PVC**, chụp từng volume ở các thời điểm khác nhau có thể tạo một bộ snapshot **không nhất quán với nhau**. Cần cơ chế backup biết ứng dụng hoặc snapshot group-consistency nếu được hỗ trợ, cùng kiểm thử phục hồi.

### 11.3. Filesystem có các lựa chọn backup dựa trên tệp

Filesystem PVC có thể phù hợp cho:

- Backup ứng dụng (database dump/logical backup).
- Backup physical có coordination/WAL.
- Sao lưu file-level theo quyền, exclude, incremental policy.
- Snapshot volume theo CSI/provider khi được hỗ trợ.

**Copy thư mục đang bị ứng dụng ghi** bằng một lệnh đơn giản chưa chắc tạo bản backup nhất quán. Đặc biệt với database, dùng tool/flow nhà sản xuất.

### 11.4. Raw block thường cần block-aware/application-aware backup

Một raw device không có cây thư mục thông thường để `tar /dev/app-data` rồi coi là file backup. Backup có thể cần:

- Snapshot backend/CSI với workflow ứng dụng.
- Block-level replication/copy được phép và có điều kiện quiesce.
- Native backup/restore của storage engine sử dụng raw device.
- Cơ chế mã hóa, checksum, kiểm tra toàn vẹn và restore validation.

Đọc toàn device có thể rất lớn và có thể chứa **dữ liệu nhạy cảm hoặc sector từng được sử dụng**. Không dump block device ra logs, tickets hoặc tệp tạm thiếu kiểm soát. Bài không đưa lệnh đọc toàn device hay ghi sector.

### 11.5. PV reclaimPolicy: Retain và Delete

| Reclaim policy | Khi PVC được xóa | Hệ quả cần kiểm tra |
|---|---|---|
| `Delete` | Provisioner/controller có thể xóa PV và underlying storage asset theo quy trình driver | **Dữ liệu có thể bị xóa vĩnh viễn** hoặc theo retention của provider |
| `Retain` | PV/backend asset được giữ lại để xử lý thủ công theo quy trình | PV có thể ở trạng thái Released, không tự an toàn để bind claim mới |

Chính sách có thể được đặt ở PV hoặc thừa hưởng từ StorageClass khi provision. **Đừng nghĩ xóa Pod là xóa PVC**, và **đừng nghĩ xóa PVC vô hại vì đã xóa app trước đó**.

### 11.6. Khi khôi phục từ snapshot vào PVC mới

Một quy trình an toàn nên xác minh:

1. CSI snapshot driver/version và quyền restore.
2. StorageClass, volumeMode, accessModes và capacity phù hợp.
3. Application quiesce/backup consistency.
4. PVC/PV/Node topology và encryption keys.
5. Filesystem integrity hoặc block layout mà app yêu cầu.
6. Test ứng dụng đọc dữ liệu và replay recovery/WAL.
7. Không mount cùng dữ liệu read-write vào hai engine nếu chưa có fencing/coordination.

**Không tự chuyển snapshot Filesystem thành raw Block chỉ bằng đổi volumeMode.** Tùy driver, snapshot/restore mode có ràng buộc; nếu cần chuyển đổi định dạng, phải có migration logic.

### 11.7. Kế hoạch phục hồi thực sự

Một hệ thống bền vững cần trả lời:

- **RPO:** chấp nhận mất dữ liệu nhiều nhất bao nhiêu?
- **RTO:** mất tối đa bao lâu để khôi phục?
- Backup/snapshot được lưu ở đâu và trong failure domain nào?
- Ai có quyền restore và xóa tài nguyên?
- Có kiểm tra backup integrity/checksum và restore drill định kỳ không?
- Secret/encryption key có còn sau sự cố không?
- Mỗi volume có người chịu trách nhiệm cleanup và cost owner không?

Chọn raw hay filesystem **không thay thế** những quyết định này.

## 12. Bảo mật và tính toàn vẹn dữ liệu

### 12.1. Mức rủi ro khi expose thiết bị

Raw block cho ứng dụng truy cập thấp hơn tầng filesystem. Nếu ứng dụng/công cụ ghi nhầm offset, có thể phá cả cấu trúc dữ liệu; nếu volume được tái sử dụng không được xóa dữ liệu đúng cách, còn có nguy cơ lộ dữ liệu cũ tùy backend.

Các điểm cần đánh giá:

- PVC có thực sự mới/trống và chỉ thuộc workload này?
- Backend hỗ trợ secure erase/sanitization khi tái cấp phát không?
- Encryption at rest, in transit và quản lý khóa thế nào?
- Có giới hạn quyền root/privileged/capability và device access?
- Node/CSI credentials có được tách khỏi ứng dụng?
- Những Pod/ServiceAccount nào được phép tạo PVC hoặc mount PVC?
- Có audit truy cập dữ liệu, attachment và thay đổi object?

### 12.2. Không dùng hostPath để giả lập raw PVC

Ví dụ nguy hiểm:

```yaml
# KHÔNG dùng làm lab: đưa trực tiếp thiết bị host vào Pod.
volumes:
  - name: host-disk
    hostPath:
      path: /dev/sdb
```

Đây không phải ví dụ thay thế an toàn cho `volumeMode: Block`. Truy cập trực tiếp device host có thể phá filesystem/volume của Node hoặc workload khác và bypass storage lifecycle/CSI. **Không tạo Pod privileged với hostPath /dev** để "test Block" khi CSI không hỗ trợ.

### 12.3. Hạn chế quyền Kubernetes và runtime

RBAC và admission nên giới hạn:

- Quyền tạo PVC yêu cầu StorageClass nhạy cảm/costly.
- Quyền tạo PV hoặc sửa static PV/CSI volumeHandle.
- Quyền tạo Pod privileged, hostPath hoặc hostNetwork.
- Quyền thay đổi StorageClass, CSI driver settings và admission policy.
- Quyền xóa PVC/PV, snapshots và các khóa giải mã.

PodSecurity/admission/CSI permissions có thể chặn Pod raw block; **không bỏ chúng chỉ để làm lab “Running”**. Nếu workload hợp pháp cần raw device, có một quy trình ngoại lệ có căn cứ và phạm vi rõ ràng.

### 12.4. Một volume dùng chung không tự cung cấp isolation

Hai ứng dụng có quyền mount cùng volume có thể đọc/ghi cùng dữ liệu theo access mode và backend. Filesystem file permissions có thể giảm rủi ro nhưng còn phụ thuộc ownership/ACL/UID; raw block thường không có phân quyền *theo file* trong thiết bị.

Nếu nhiều tenant cần dữ liệu riêng, ưu tiên PVC/backend riêng, encryption keys phù hợp, namespaces/RBAC và kiểm tra isolation theo platform. **Không xem PVC cùng namespace là một ACL tự động giữa các container**.

### 12.5. Không ghi thông tin nhạy cảm vào logs lúc debug

Trên filesystem, tránh in nội dung database, token, user uploads vào `kubectl logs`. Trên raw block, **không hex dump sector** ra terminal/ticket: ngay cả một vài kilobyte đầu có thể chứa superblock, metadata hoặc dữ liệu nhạy cảm.

Phép kiểm tra lab chỉ dùng `test -b` và `ls -l`, **không đọc payload**. Nếu bắt buộc thu thập dữ liệu forensic trong incident, dùng tooling, quyền, encryption và retention được duyệt.

## 13. Lab có điều kiện: filesystem PVC và raw block PVC

Lab chia thành **hai nhánh độc lập** để không buộc người học phải có một CSI driver raw block:

- **Nhánh A — Filesystem:** tạo PVC trên StorageClass hỗ trợ filesystem, mount vào Pod, ghi **một tệp marker nhỏ trên volume lab hoàn toàn mới**, xóa rồi tạo lại **chỉ Pod** để xác nhận dữ liệu còn theo PVC.
- **Nhánh B — Raw Block:** chỉ thực hiện nếu đội nền tảng đã xác nhận CSI driver và StorageClass hỗ trợ `volumeMode: Block`. Pod nhận device node; người học **chỉ kiểm tra loại thiết bị và metadata**, không format, không ghi, không đọc sector dữ liệu.

**Không chạy nhánh B trên kind mặc định nếu StorageClass hiện tại không hỗ trợ raw block.** Việc PVC `Block` không bind hoặc Pod không mount trong cluster thiếu driver là một kết quả chẩn đoán hợp lệ, không phải lý do lắp thêm `hostPath /dev`.

### 13.1. Mục tiêu và phạm vi sở hữu

Tên resource dự kiến:

```text
Cluster kind riêng cho nhánh A: volume-mode-lab
Context kind:               kind-volume-mode-lab
Namespace:                  volume-mode-lab

PVC filesystem:             fs-demo
Pod filesystem:             fs-inspect
Filesystem mountPath:       /data

PVC raw block (tùy chọn):   raw-demo
Pod raw block (tùy chọn):   raw-inspect
Raw devicePath:             /dev/lab-block
```

Quy tắc:

1. Chỉ dùng **cluster/namespace của chính bạn**, không dùng production.
2. Chỉ tạo PVC **mới, rỗng, tên riêng**, không trỏ vào PV đã chứa dữ liệu ứng dụng.
3. Kiểm tra StorageClass, quota, reclaim policy và cost trước khi provision.
4. Nhánh A ghi marker nhỏ; nhánh B tuyệt đối **không ghi vào raw block**.
5. Nếu StorageClass dùng `WaitForFirstConsumer`, **PVC Pending khi chưa có Pod consumer có thể là bình thường**.
6. Khi dọn, việc xóa PVC có thể làm backend volume bị **xóa vĩnh viễn** theo reclaim policy; chỉ dọn tài nguyên lab disposable.

### 13.2. Chuẩn bị môi trường nhánh A

Yêu cầu `kubectl`, `kind`, container engine được kind hỗ trợ và khả năng kéo image `busybox:1.36`.

```bash
kubectl version --client
kind version
kind get clusters
```

Nếu **chưa có cluster** `volume-mode-lab` và bạn được phép tạo:

```bash
kind create cluster --name volume-mode-lab

kubectl config get-contexts
kubectl --context kind-volume-mode-lab cluster-info
kubectl --context kind-volume-mode-lab get nodes -o wide
```

Nếu cluster cùng tên đã tồn tại và bạn **không chắc quyền sở hữu**, hãy chọn tên khác và thay đúng context trong toàn bộ lệnh. Không chạy `kind delete cluster` để lấy lại tên.

**Điều kiện tiếp theo:** cluster cần một StorageClass/provisioner cho filesystem PVC. Một số bản kind có StorageClass mặc định, nhưng **không dựa vào điều đó trước khi kiểm tra**.

### 13.3. Kiểm kê StorageClass và CSI trước khi chọn

```bash
kubectl --context kind-volume-mode-lab get storageclasses -o wide

kubectl --context kind-volume-mode-lab get csidrivers

kubectl --context kind-volume-mode-lab get nodes -o wide
```

Hãy xác định:

- StorageClass name, provisioner và có được đánh dấu default không.
- `volumeBindingMode` là Immediate hay WaitForFirstConsumer.
- `reclaimPolicy` của storage động.
- `allowVolumeExpansion` nếu muốn khảo sát sau này.
- StorageClass là local-path/host-local hay CSI backend mạng/cloud; loại này ảnh hưởng dữ liệu khi Node biến mất.

**Nếu không có StorageClass phù hợp**, dừng nhánh A tại đây hoặc dùng cluster lab khác đã được chuẩn bị. Không tự cài một provisioner vào cluster dùng chung.

**Không lấy việc có `CSIDriver` object làm bằng chứng driver hỗ trợ raw Block.** Cần capability/documentation và lab phù hợp; một StorageClass không nhất thiết hỗ trợ cả hai mode.

### 13.4. Tạo namespace

```bash
kubectl --context kind-volume-mode-lab get namespace volume-mode-lab
```

Chỉ khi trả `NotFound` đúng như kỳ vọng trên cluster của bạn:

```bash
kubectl --context kind-volume-mode-lab create namespace volume-mode-lab
```

Nếu namespace có sẵn tài nguyên của người khác, chọn tên khác và cập nhật **tất cả** metadata.namespace và lệnh; không xóa namespace đang chia sẻ.

### 13.5. Manifest filesystem PVC

Lưu vào file local `fs-pvc.yaml`:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: fs-demo
  namespace: volume-mode-lab
  labels:
    app.kubernetes.io/part-of: volume-mode-lab
spec:
  storageClassName: YOUR_APPROVED_FILESYSTEM_CLASS
  accessModes:
    - ReadWriteOnce
  volumeMode: Filesystem
  resources:
    requests:
      storage: 1Gi
```

**Thay `YOUR_APPROVED_FILESYSTEM_CLASS`** bằng tên đã xác minh từ `kubectl get storageclass`. Không apply placeholder. Nếu backend yêu cầu kích thước tối thiểu lớn hơn 1Gi, **chỉ điều chỉnh trong giới hạn quota/budget lab** sau khi kiểm tra.

Nếu muốn dùng default StorageClass có thật, bạn có thể thiết kế manifest không khai `storageClassName`; nhưng để bài học dễ tái hiện, ví dụ yêu cầu **chọn tên cụ thể và ghi lại**. Không mặc định class Filesystem có support raw block.

### 13.6. Manifest Pod filesystem

Lưu `fs-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: fs-inspect
  namespace: volume-mode-lab
  labels:
    app: fs-inspect
    app.kubernetes.io/part-of: volume-mode-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: inspector
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "Filesystem directory:"
          ls -ld /data
          if [ ! -e /data/lab-marker.txt ]; then
            printf 'This is a disposable filesystem PVC lab marker.\n' > /data/lab-marker.txt
          fi
          echo "Marker:"
          cat /data/lab-marker.txt
          exec sleep 3600
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      volumeMounts:
        - name: data
          mountPath: /data
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: fs-demo
```

Pod chạy BusyBox để ghi đúng **một marker** vào PVC vừa tạo. Đây không phải benchmark, không format thiết bị, không xóa dữ liệu cũ. **Chỉ dùng claim mới và disposable**; nếu PVC đã chứa dữ liệu người khác hoặc trùng tên, dừng lại ngay.

Việc container mặc định chạy với quyền của image có thể cho phép ghi trên lab, nhưng production cần sử dụng non-root và phân quyền đúng theo §6. Nếu gặp Permission denied, **không tự bật privileged hoặc chmod 777**; đọc Events/ownership và hỏi đội platform.

### 13.7. Dry-run, diff, apply Filesystem

Kiểm tra:

```bash
kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  apply --dry-run=server -f fs-pvc.yaml -o name

kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  apply --dry-run=server -f fs-pod.yaml -o name

kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  diff -f fs-pvc.yaml

kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  diff -f fs-pod.yaml
```

Lệnh `kubectl diff` có thể trả exit code 1 khi có sự khác biệt. Dry-run **không provision volume, không attach/mount và không chứng minh dữ liệu bền vững**.

Chỉ sau khi đã xác minh đúng context và namespace:

```bash
kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  apply -f fs-pvc.yaml

kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  get pvc fs-demo -o wide

kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  apply -f fs-pod.yaml

kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  wait --for=condition=Ready pod/fs-inspect --timeout=180s

kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  get pvc,pod -o wide
```

Nếu StorageClass `WaitForFirstConsumer`, trạng thái PVC trước apply Pod có thể là `Pending` bình thường; scheduler sẽ xét Pod consumer để chọn topology/provisioning. Nếu timeout, đọc `describe pvc/pod` thay vì tạo nhiều PVC mới.

### 13.8. Quan sát filesystem trong Pod

```bash
kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  logs pod/fs-inspect

kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  exec fs-inspect -- ls -la /data

kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  exec fs-inspect -- cat /data/lab-marker.txt

kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  exec fs-inspect -- df -h /data
```

Kết quả cần kiểm tra:

- `/data` là một thư mục filesystem.
- Tệp `/data/lab-marker.txt` có nội dung lab đã tạo.
- `df -h /data` trả thông tin của filesystem nếu command có sẵn và backend báo đầy đủ.
- Không có dấu hiệu Pod đang mount PVC khác không thuộc lab.

Để đối chiếu:

```bash
kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  get pvc fs-demo \
  -o jsonpath='{.metadata.name}{"\t"}{.spec.volumeMode}{"\t"}{.status.phase}{"\t"}{.spec.volumeName}{"\n"}'

kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  describe pvc fs-demo
```

PVC `Bound` nói rằng Kubernetes đã bind claim với PV; phép thử tệp trong Pod mới là bằng chứng ứng dụng dùng được đường filesystem trên **luồng đã kiểm tra**.

### 13.9. Thử tính bền qua vòng đời Pod, không xóa PVC

**Chỉ với dữ liệu marker của namespace lab**:

```bash
# Chỉ xóa Pod đang thử, giữ PVC fs-demo.
kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  delete -f fs-pod.yaml --wait=true

# Tạo lại Pod cùng claim.
kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  apply -f fs-pod.yaml

kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  wait --for=condition=Ready pod/fs-inspect --timeout=180s

kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  exec fs-inspect -- cat /data/lab-marker.txt
```

Nếu tệp marker còn, bạn đã chứng minh **trên volume lab và backend này**, dữ liệu filesystem PVC vượt qua việc thay Pod. Điều đó **không chứng minh toàn bộ hệ thống chống mất disk/Node/zone hoặc đã có backup**.

**Quan trọng:** Không xóa PVC để "thử persistence" — với reclaimPolicy Delete, việc đó có thể xóa underlying storage. Không test bằng cách xóa Node hoặc xóa cluster kind trước khi đọc kết quả.

### 13.10. Nhánh B: xác minh môi trường raw block riêng

Chỉ thực hiện nếu có **cluster lab đã được chuẩn bị CSI raw Block**, có quyền truy cập và xác nhận:

1. StorageClass/provisioner cụ thể hỗ trợ `volumeMode: Block`.
2. Tài nguyên mới được tạo là disposable, không trỏ lại device có dữ liệu thật.
3. AccessMode `ReadWriteOnce` và kích thước yêu cầu được driver hỗ trợ.
4. Pod Security/Node runtime cho phép `volumeDevices` ở phạm vi lab.
5. Có quota/budget và cơ chế cleanup được duyệt.
6. Có người phụ trách backend nếu attach/provision gặp vấn đề.

**Không thực hiện nhánh B trên kind mặc định nếu StorageClass không hỗ trợ raw block.** Không dùng `hostPath` hoặc manual privileged Pod làm giải pháp thay thế.

### 13.11. Manifest raw block PVC — chỉ khi đã được xác nhận

Trên **context riêng được xác nhận raw CSI**, trước tiên kiểm tra namespace lab có tồn tại và thuộc quyền bạn:

```bash
kubectl --context <RAW_CSI_LAB_CONTEXT> get namespace volume-mode-lab

# Chỉ chạy nếu Namespace chưa có và bạn được cấp quyền tạo:
kubectl --context <RAW_CSI_LAB_CONTEXT> create namespace volume-mode-lab
```

Nếu namespace đã tồn tại và có tài nguyên người khác, **chọn namespace mới và cập nhật toàn bộ manifest/lệnh**, không tự xóa để tạo lại. Sau đó lưu `raw-pvc.yaml`:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: raw-demo
  namespace: volume-mode-lab
  labels:
    app.kubernetes.io/part-of: volume-mode-lab
spec:
  storageClassName: YOUR_APPROVED_RAW_BLOCK_CSI_CLASS
  accessModes:
    - ReadWriteOnce
  volumeMode: Block
  resources:
    requests:
      storage: 1Gi
```

**Thay placeholder bằng tên class thực, đã được phê duyệt**. Đừng sao chép `YOUR_APPROVED_FILESYSTEM_CLASS` từ nhánh A nếu không có bằng chứng nó hỗ trợ raw Block.

### 13.12. Pod kiểm tra raw block metadata, không ghi

Lưu `raw-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: raw-inspect
  namespace: volume-mode-lab
  labels:
    app: raw-inspect
    app.kubernetes.io/part-of: volume-mode-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: inspector
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          if [ ! -b /dev/lab-block ]; then
            echo "Block device not found" >&2
            exit 1
          fi
          echo "Block device metadata:"
          ls -l /dev/lab-block
          exec sleep 3600
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      volumeDevices:
        - name: raw
          devicePath: /dev/lab-block
  volumes:
    - name: raw
      persistentVolumeClaim:
        claimName: raw-demo
```

**Không có `volumeMounts` ở Pod raw-inspect**: block PVC được expose bằng `volumeDevices`. Lệnh shell chỉ làm `test -b` và `ls -l`, **không đọc nội dung block, không ghi bất kỳ byte nào, không partition, không mkfs**.

Nếu Pod chạy với tài khoản không có quyền mở thiết bị, `ls -l`/`test -b` có thể vẫn cung cấp metadata; kết quả này **không đảm bảo ứng dụng thật được quyền đọc/ghi raw device**. Không bật privileged hoặc chuyển device cgroup không qua nhà cung cấp.

### 13.13. Áp dụng raw block ở context được duyệt

**Thay `<RAW_CSI_LAB_CONTEXT>` bằng context đã được đội nền tảng xác nhận**. Không chạy nguyên chuỗi placeholder.

```bash
kubectl --context <RAW_CSI_LAB_CONTEXT> -n volume-mode-lab \
  apply --dry-run=server -f raw-pvc.yaml -o name

kubectl --context <RAW_CSI_LAB_CONTEXT> -n volume-mode-lab \
  diff -f raw-pvc.yaml

kubectl --context <RAW_CSI_LAB_CONTEXT> -n volume-mode-lab \
  apply -f raw-pvc.yaml

kubectl --context <RAW_CSI_LAB_CONTEXT> -n volume-mode-lab \
  get pvc raw-demo -o wide

kubectl --context <RAW_CSI_LAB_CONTEXT> -n volume-mode-lab \
  apply --dry-run=server -f raw-pod.yaml -o name

kubectl --context <RAW_CSI_LAB_CONTEXT> -n volume-mode-lab \
  apply -f raw-pod.yaml

kubectl --context <RAW_CSI_LAB_CONTEXT> -n volume-mode-lab \
  wait --for=condition=Ready pod/raw-inspect --timeout=180s
```

Nếu StorageClass là WaitForFirstConsumer, PVC có thể chỉ bind sau khi Pod tiêu thụ được schedule. Nếu driver thiếu block capability, Events có thể báo lỗi provision/publish và Pod không Ready. **Không ép raw test phải thành công bằng cách format underlying device hoặc chọn PV production đã có dữ liệu**.

### 13.14. Quan sát raw block mà không đụng payload

```bash
kubectl --context <RAW_CSI_LAB_CONTEXT> -n volume-mode-lab \
  logs pod/raw-inspect

kubectl --context <RAW_CSI_LAB_CONTEXT> -n volume-mode-lab \
  exec raw-inspect -- ls -l /dev/lab-block

kubectl --context <RAW_CSI_LAB_CONTEXT> -n volume-mode-lab \
  exec raw-inspect -- sh -c 'test -b /dev/lab-block && echo BLOCK_DEVICE_PRESENT'

kubectl --context <RAW_CSI_LAB_CONTEXT> -n volume-mode-lab \
  get pvc raw-demo \
  -o jsonpath='{.spec.volumeMode}{"\t"}{.status.phase}{"\t"}{.spec.volumeName}{"\n"}'
```

Kết quả mong đợi:

- `PVC.spec.volumeMode=Block`.
- Pod thấy thiết bị `/dev/lab-block`.
- `test -b` trả thành công khi runtime expose raw block.
- Không có thư mục `/data` đại diện cho nội dung volume này, vì Pod **không mount filesystem**.

Những kiểm tra trên **không đo IOPS, không đọc các bytes lưu trữ, không kiểm tra khả năng write hoặc tính toàn vẹn app**. Đó là chủ đích an toàn.

### 13.15. Những lệnh TUYỆT ĐỐI không chạy trong lab raw

```bash
# CHỈ LÀ VÍ DỤ CẢNH BÁO, KHÔNG CHẠY
mkfs.ext4 /dev/lab-block
dd if=/dev/zero of=/dev/lab-block bs=1M count=1
wipefs -a /dev/lab-block
parted /dev/lab-block mklabel gpt
```

Những lệnh này thay đổi trực tiếp nội dung hoặc metadata thiết bị. Ngay cả nếu hôm nay claim là disposable, học viên có thể copy lệnh lên nhầm context/thiết bị thật sau này. Bài chỉ dạy **phân biệt giao diện**, không dạy phá/format raw block.

### 13.16. Đọc Events khi raw PVC hoặc Pod không sẵn sàng

```bash
kubectl --context <RAW_CSI_LAB_CONTEXT> -n volume-mode-lab \
  describe pvc raw-demo

kubectl --context <RAW_CSI_LAB_CONTEXT> -n volume-mode-lab \
  describe pod raw-inspect

kubectl --context <RAW_CSI_LAB_CONTEXT> -n volume-mode-lab \
  get events --sort-by=.metadata.creationTimestamp
```

Đọc những dấu hiệu:

- StorageClass không tồn tại hoặc provisioner không chạy.
- Backend không hỗ trợ raw Block capability.
- Access mode/capacity/quota không tương thích.
- Scheduler chờ storage topology hoặc consumer.
- CSI node publish/mapping lỗi.
- Runtime device restrictions, permissions hoặc mount path conflict.

Nếu cần log CSI controller/node agent, hãy yêu cầu team platform; không tự đọc token/secret hoặc exec vào driver Pod có đặc quyền chỉ để thử.

### 13.17. Dọn tài nguyên: sự khác nhau giữa xóa Pod và xóa PVC

**Trước cleanup:** xác minh owner, context, Namespace, backend asset và reclaim policy. Chỉ xóa PVC nếu chúng **được tạo cho lab này và không có dữ liệu cần giữ**.

Nhánh filesystem:

```bash
kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  get pvc fs-demo -o wide

kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  delete -f fs-pod.yaml

# CHỈ với claim mới/disposable đã xác nhận reclaim policy và ownership:
kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  delete -f fs-pvc.yaml
```

Nhánh raw, trên context được duyệt:

```bash
kubectl --context <RAW_CSI_LAB_CONTEXT> -n volume-mode-lab \
  get pvc raw-demo -o wide

kubectl --context <RAW_CSI_LAB_CONTEXT> -n volume-mode-lab \
  delete -f raw-pod.yaml

# CHỈ với raw volume mới, disposable và được owner cho phép xóa:
kubectl --context <RAW_CSI_LAB_CONTEXT> -n volume-mode-lab \
  delete -f raw-pvc.yaml
```

Nếu một bước chưa thực hiện hoặc file chưa tồn tại, **bỏ qua bước cleanup tương ứng**, không chuyển sang `kubectl delete pvc --all`. Với PV `Retain`, có thể còn backend asset cần xử lý; với `Delete`, underlying disk có thể bị xóa. Không force-remove finalizers để giải phóng tài nguyên mà chưa hiểu hậu quả.

Chỉ khi namespace/cluster kind **thuộc riêng bạn và không còn tài nguyên quan trọng**:

```bash
kubectl --context kind-volume-mode-lab \
  delete namespace volume-mode-lab

# HỦY TOÀN BỘ CLUSTER KIND: chỉ khi chắc chắn nó được tạo riêng cho lab.
kind delete cluster --name volume-mode-lab
```

Nếu nhánh raw chạy trên cluster staging được chia sẻ, **không xóa cluster/namespace của người khác**; chỉ xóa các Pod/PVC mà bạn sở hữu qua runbook và policy retention.

### 13.18. Bảng báo cáo lab

| Quan sát | Nhánh Filesystem | Nhánh Raw Block |
|---|---|---|
| StorageClass/provisioner | Ghi lớp đã xác minh | Ghi lớp CSI đã xác minh hỗ trợ Block |
| PVC volumeMode | `Filesystem` | `Block` |
| PVC phase/PV | `Bound` và PV tên thật | `Bound` và PV tên thật nếu được hỗ trợ |
| Pod field | `volumeMounts` | `volumeDevices` |
| Container path | `/data` | `/dev/lab-block` |
| Loại giao diện | Thư mục, có thể tạo file | Device node block |
| Dữ liệu ghi trong lab | Một marker nhỏ trên claim disposable | **Không ghi byte nào** |
| Kiểm chứng sau thay Pod | Marker còn khi PVC được giữ | Không thử ghi/format/persistence raw |
| Provider/CNI capability | CSI/filesystem setup hoạt động | Chỉ khi driver raw Block thực sự được hỗ trợ |
| Kết luận | Filesystem PVC sống qua vòng đời Pod trong case đã thử | Container nhận raw device, không được tự format |

Nếu nhánh raw không thể thực hiện do thiếu driver, ghi **NOT SUPPORTED / NOT EXECUTED**, không giả lập bằng `emptyDir` hoặc `hostPath` và không tuyên bố đã kiểm thử raw block.

## 14. Troubleshooting theo lớp: PVC, scheduler, CSI và ứng dụng

Đừng mặc định một Pod không chạy được là do `volumeMode`, và cũng đừng mặc định một PVC `Bound` có nghĩa dữ liệu sẵn sàng. Troubleshooting storage hiệu quả bắt đầu từ đúng đối tượng và **đọc Events trước khi sửa**.

### 14.1. Cây quyết định

```mermaid
flowchart TD
    A["Pod không sử dụng được persistent volume"] --> B["Xác minh context, namespace,<br/>PVC name và volumeMode"]
    B --> C{"PVC Bound?"}
    C -->|"Không"| D["StorageClass/provisioner,<br/>WaitForFirstConsumer, quota,<br/>mode/capacity/accessModes"]
    C -->|"Có"| E{"Pod đã được schedule?"}
    E -->|"Không"| F["Node/PV topology, resources,<br/>volume attach constraints"]
    E -->|"Có"| G{"Pod bị kẹt ContainerCreating<br/>hay mount/publish failure?"}
    G -->|"Có"| H["CSI node plugin, attach,<br/>volumeMounts vs volumeDevices,<br/>fsType, permissions"]
    G -->|"Không"| I{"Đường dẫn trong container đúng?"}
    I -->|"Không"| J["PodSpec path, PVC name,<br/>loại directory hay block device"]
    I -->|"Có"| K["Filesystem/app format, UID/GID,<br/>capacity, read-only, I/O errors"]
```

Cây này chỉ là heuristic điều tra. Ví dụ StorageClass `WaitForFirstConsumer` có thể giữ PVC Pending khi chưa có Pod; ngược lại CSI node plugin có thể lỗi mặc dù PVC đã Bound và Node đã schedule đúng.

### 14.2. Lệnh đọc cơ bản

```bash
kubectl config get-contexts

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pvc -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe pvc <CLAIM_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pod <POD_NAME> -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe pod <POD_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get events --sort-by=.metadata.creationTimestamp
```

Các placeholder **không chạy nguyên xi**. Chỉ xem object nằm trong namespace được phê duyệt. Với workload production, không sửa PVC/PV trong quá trình thu thập bằng chứng.

### 14.3. Đọc PVC volumeMode và PV binding

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pvc <CLAIM_NAME> \
  -o jsonpath='{.metadata.name}{"\t"}{.spec.volumeMode}{"\t"}{.status.phase}{"\t"}{.spec.volumeName}{"\n"}'

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pvc <CLAIM_NAME> -o yaml
```

Nếu PVC đã Bound và bạn có quyền xem PV:

```bash
kubectl --context <APPROVED_CONTEXT> \
  get pv <BOUND_PV_NAME> -o yaml
```

Đối chiếu:

- `PVC.spec.volumeMode` với `PV.spec.volumeMode`.
- StorageClass, capacity, accessModes, claimRef.
- PV source (CSI driver) và topology/nodeAffinity.
- Reclaim policy **trước mọi thao tác xóa**.
- PVC conditions, phase, events và storage expansion state.

Không chia sẻ `volumeHandle`, topology nội bộ hoặc storage provider identifiers lên nơi công khai nếu thông tin đó bị hạn chế.

### 14.4. PVC Pending vì thiếu StorageClass/provisioner

Dấu hiệu:

```text
PVC phase: Pending
Events: storageclass not found / waiting for provisioner /
        failed to provision volume / quota exceeded
```

Kiểm tra `storageClassName`, provisioner/controller đang tồn tại, quyền và quota. Không patch PVC sang một class khác đang được production sử dụng khi chưa biết loại backend, encryption, reclaim policy và cost.

### 14.5. PVC Pending vì WaitForFirstConsumer

Dấu hiệu:

```text
waiting for first consumer to be created before binding
```

Đây có thể là **thông báo bình thường** với StorageClass `WaitForFirstConsumer`. Tạo Pod consumer hợp lệ để scheduler xét topology. Nếu Pod đã có mà vẫn Pending, kiểm tra:

- Pod node affinity/selector/taints/tolerations.
- PV nodeAffinity/zone và Node khả dụng.
- Requests CPU/memory và volume attach limits.
- Namespace quota/Pod admission.
- CSI provisioner chờ scheduling annotations/selected node.

Không ép `spec.nodeName` để bypass scheduler và nghĩ đó là cách giải quyết mọi waiting claim.

### 14.6. PVC Filesystem cố bind PV Block hoặc ngược lại

Một PVC `Block` không khớp PV `Filesystem` vì mode mismatch, dù PV có đủ capacity. Chẩn đoán:

- Kiểm tra PV/PVC mode theo YAML.
- Nếu static PV: kiểm tra PV được tạo đúng mode cho backend.
- Nếu dynamic: xác nhận CSI driver hỗ trợ yêu cầu của PVC.

**Không sửa volumeMode của volume có dữ liệu đang dùng** chỉ để vượt qua binding. Nếu cần đổi giao diện, lên kế hoạch PVC mới và migration.

### 14.7. Pod Pending vì PV topology hoặc attach limits

Pod có thể bị scheduler chặn nếu Node được chọn không thể sử dụng PV hoặc hết attach slots. Đây là vấn đề placement/storage capability, không nhất thiết do filesystem hỏng.

Kiểm tra:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe pod <POD_NAME>

kubectl --context <APPROVED_CONTEXT> \
  get nodes -o wide
```

Nếu có quyền, đối chiếu PV nodeAffinity và driver topology với Node labels/zone. Không xóa taints, nới hard affinity hoặc cưỡng ép Node placement khi chưa xác minh khả năng attach volume.

### 14.8. Pod ContainerCreating và lỗi attach/stage/publish

Các Events dạng `FailedAttachVolume`, `FailedMount` hoặc lỗi CSI có thể chỉ ra:

- Driver/controller không sẵn sàng.
- Backend volume chưa attach/detach xong.
- Node driver thiếu raw block capability.
- Filesystem không nhận dạng được hoặc fsType/mount options sai.
- Device path conflict, runtime không cho phép expose device.
- Backend I/O, quota, encryption key hoặc permissions lỗi.

Không xử lý bằng `mount -o force`, `fsck -y` hoặc format thiết bị đang dùng nếu không có runbook của đội storage. Với volume có dữ liệu, repair tool cũng có thể **thay đổi metadata** và làm tình hình xấu hơn.

### 14.9. Trong container không có thư mục /data

Nếu Pod dùng:

```yaml
volumeDevices:
  - name: data
    devicePath: /dev/app-data
```

thì **không mong đợi** volume này xuất hiện như thư mục `/data`. Cần kiểm tra app yêu cầu file directory hay raw device và PodSpec khớp PVC.

Ngược lại, nếu Pod dùng `volumeMounts: mountPath: /data` cho filesystem, kiểm tra `/data` là mount point thật và PVC đã Bound/Pod đã startup; không tự tạo thư mục trống trong image rồi coi như dữ liệu persistent được mount.

### 14.10. Permission denied khi ghi filesystem

Ví dụ:

```text
open /data/state.db: permission denied
```

Hướng điều tra:

1. Pod dùng đúng PVC và mountPath không?
2. Filesystem có bị mount read-only không?
3. Container runAsUser/runAsGroup là gì?
4. Owner/mode/ACL/SELinux ở mountPath như thế nào?
5. Driver có hỗ trợ fsGroup/ownership adjustment không?
6. File đã tồn tại với quyền của Pod revision cũ?

Không dùng `chmod -R 777`, `chown -R` trên data directory production khi chưa có backup và đánh giá thời gian; thay owner hàng triệu file có thể làm Pod khởi động chậm và phá quyền mong muốn.

### 14.11. Raw block path có mặt nhưng app báo EACCES

`test -b /dev/app-data` chỉ chứng minh có một block device node, không chứng minh app user có quyền mở device. Kiểm tra:

- `ls -l /dev/app-data` và process UID/GID.
- Pod Security/SELinux/AppArmor/seccomp theo platform.
- Device cgroup/runtime permissions và CSI node operations.
- Quyền do CSI/node plugin cấp.
- Ứng dụng có yêu cầu root/direct I/O/alignment cụ thể không?

Không bật `privileged: true` chỉ để bỏ qua EACCES. Nếu sản phẩm cần raw device, security/platform phải cung cấp cấu hình được hỗ trợ và có kiểm soát.

### 14.12. Filesystem đầy nhưng PVC capacity có vẻ lớn

Các khả năng:

- Backend volume đã expand nhưng filesystem chưa expand.
- Data directory mount vào PVC khác hoặc mountPath sai.
- Có inode exhaustion/file count limit.
- App ghi vào container writable layer thay vì PVC.
- PV capacity/accounting khác filesystem usable bytes.
- Đã chạm quota ứng dụng/namespace/backend.

Kiểm tra `df -h`, `df -i` nếu tool có, PV/PVC status, application logs và backend stats. Không tạo thêm PVC mới rồi chuyển ứng dụng sang đó mà chưa có migration plan.

### 14.13. Raw block đã mở rộng nhưng ứng dụng không thấy free space

Backend tăng device capacity không làm application-specific allocator tự mở rộng block map. Điều tra:

- Device size thực đã đổi chưa (chỉ đọc metadata).
- Driver NodeExpand/capability đã hoàn tất chưa.
- App có command/API mở rộng data region an toàn không?
- Có partition table hoặc format riêng cần cập nhật?

**Không tự chạy `parted`, `fdisk`, `mkfs` hoặc ghi sector** để làm app thấy dung lượng. Đó là trách nhiệm của ứng dụng/storage engine và quy trình quản lý data.

### 14.14. Multi-Attach và volume đang dùng ở Node cũ

Đặc biệt với PVC RWO, Pod mới có thể chờ attach khi volume chưa detach khỏi Node cũ. Kiểm tra:

- Pod/StatefulSet owner và revision cũ.
- Node Ready, scheduling/eviction.
- CSI ControllerPublish/Unpublish events (theo quyền).
- Storage backend attach state và fencing requirements.

Không force-delete Pod hoặc force-detach disk khi có nguy cơ **hai writers**. Phối hợp đội platform/storage, đặc biệt với database.

### 14.15. Dữ liệu “biến mất” sau khi thay Pod

Điều tra trước khi kết luận PV bị xóa:

1. Ứng dụng có ghi vào `emptyDir` hoặc container writable layer thay vì PVC?
2. PVC name/namespace có thay đổi theo Deployment release?
3. StatefulSet ordinal có PVC khác không?
4. MountPath có che nội dung image hoặc app đọc sai thư mục?
5. Reclaim policy/retention có làm PVC bị xóa và provision PVC mới không?
6. Storage backend có dùng local volume gắn với Node đã mất?
7. Filesystem read-only/corrupted hoặc app recovery không thành công?

**Không tạo filesystem mới trên device để “cứu dữ liệu”** — có thể phá khả năng phục hồi từ volume cũ. Dừng write, giữ evidence và chuyển incident tới owner/storage.

### 14.16. Bảng triage nhanh

| Triệu chứng | Lớp ưu tiên xem | Điều không nên làm |
|---|---|---|
| PVC Pending, thiếu StorageClass | StorageClass/provisioner/quotas | Chọn tùy một class production |
| PVC Pending khi chưa có Pod consumer | WaitForFirstConsumer | Kết luận driver chết ngay |
| PVC Block không bind PV Filesystem | volumeMode mismatch | Patch mode của volume chứa dữ liệu |
| Pod Pending với PV Bound | Scheduler/topology/attach limits | Ép nodeName hoặc gỡ constraint vô điều kiện |
| Pod ContainerCreating, FailedMount | CSI node plugin/backend/mode | `mkfs` hoặc `fsck -y` trên volume thật |
| Pod Block không thấy /data | Nhầm volumeDevices vs volumeMounts | Tự format raw device để tạo /data |
| Pod Filesystem không ghi được | UID/GID/fsGroup/read-only/ACL | chmod 777 toàn data |
| Device node có nhưng app không mở được | Runtime device permission | Bật privileged không review |
| RWO Multi-Attach | Node cũ chưa detach/fencing | Force-detach khi chưa biết writer cũ |
| PVC mở rộng nhưng df vẫn cũ | Filesystem expansion chưa hoàn tất | Chạy resize lệnh tùy ý |
| Raw device lớn hơn nhưng app vẫn đầy | App block allocator/format | Chỉnh partition bằng tay |
| Sau delete PVC mất dữ liệu | reclaimPolicy/retention | Tìm lại bằng cách tạo claim cùng tên vô điều kiện |
| Snapshot có nhưng restore lỗi app | App consistency/keys/multi-volume | Tin snapshot = backup giao dịch |
| Metrics fs used không có với raw | Không có filesystem accounting | Kết luận raw volume không sử dụng |

## 15. Runbook chọn, triển khai và thay đổi volumeMode an toàn

### 15.1. Giai đoạn 0 — Xác minh mục tiêu nghiệp vụ

Trước khi quyết định Filesystem hay Block:

1. **Ứng dụng cần file path hay raw device?** Đọc tài liệu nhà cung cấp, không dựa vào suy đoán hiệu năng.
2. **Vòng đời dữ liệu:** dữ liệu tạm, checkpoint, tệp người dùng, database hay block layout riêng?
3. **RPO/RTO và HA:** cần snapshot, backup, replicated volume, multi-zone hay restore sang cluster khác?
4. **Storage protocol/backend:** local disk, cloud disk, SAN, network file share, CSI driver nào?
5. **Mode compatibility:** Filesystem/Block có được driver và Node runtime hỗ trợ không?
6. **Access requirements:** một writer, một Node hay nhiều Node, khả năng RWOP/RWX có thực sự được hỗ trợ?
7. **Security:** UID/GID, device permissions, encryption, Pod Security, RBAC và secret handling.
8. **Topology:** Node/zone placement, attach limits, volumeBindingMode.
9. **Performance:** IOPS, throughput, tail latency, filesystem overhead đo từ benchmark hợp lệ trên test volume.
10. **Cost/lifecycle:** StorageClass, quotas, reclaimPolicy, snapshot charges, cleanup owner.

Nếu ứng dụng chỉ dùng file bình thường và không có lý do raw được chứng minh, **ưu tiên Filesystem** để giảm độ phức tạp và rủi ro.

### 15.2. Giai đoạn 1 — Kiểm tra cluster và quyền trước thay đổi

Lệnh tham khảo **chỉ đọc**:

```bash
kubectl config get-contexts

kubectl --context <APPROVED_CONTEXT> get storageclasses -o wide

kubectl --context <APPROVED_CONTEXT> get csidrivers

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pvc -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pods -o wide
```

Nếu PV thuộc workload đang chạy, kiểm tra PV/claimRef và StorageClass với quyền được cấp; không dump dữ liệu volume. Việc xem CSI node logs hoặc backend cloud account cần tài khoản/quy trình của đội platform.

### 15.3. Giai đoạn 2 — Thiết kế hợp đồng lưu trữ

Mẫu bảng review:

| Trường | Cần quyết định | Ví dụ filesystem | Ví dụ raw block |
|---|---|---|---|
| `volumeMode` | Giao diện Pod cần | Filesystem | Block |
| `storageClassName` | Provisioner/backend được duyệt | class hỗ trợ mount | class CSI hỗ trợ raw Block |
| `accessModes` | Số Node/Pod và writer model | RWO/RWOP/RWX tùy backend | Modes driver thực hỗ trợ |
| `resources.requests.storage` | Capacity/cost | 20Gi | 20Gi |
| `volumeMounts` | Thư mục app | /var/lib/app | Không dùng cho raw |
| `volumeDevices` | Raw device path | Không dùng cho FS | /dev/app-data |
| Quyền | UID/GID/fsGroup/filesystem | Directory owner/ACL | Device node/runtime permissions |
| Backup | App/file-level + CSI snapshot | Kiểm thử restore file/app | App-aware/block snapshot |
| Expansion | Backend + filesystem grow | Theo driver/filesystem | Backend + app block format grow |

Không để một người tạo PVC với volumeMode Filesystem rồi người khác viết container yêu cầu raw devicePath theo phỏng đoán; **PVC và Pod template phải được review cùng nhau**.

### 15.4. Giai đoạn 3 — Dry-run, diff và cân nhắc immutable fields

Ví dụ cho manifest được đội nhóm phê duyệt:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  apply --dry-run=server -f approved-pvc.yaml -o name

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  apply --dry-run=server -f approved-pod-template.yaml -o name

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  diff -f approved-pvc.yaml

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  diff -f approved-pod-template.yaml
```

Lệnh này **không thực sự provision, attach/mount hoặc format**; nó chỉ giúp kiểm tra API/admission và khác biệt. `kubectl diff` có thể trả exit code 1 khi có thay đổi.

Một số PVC fields (đặc biệt mode/class/volumeName khi đã bind) có **giới hạn sửa đổi**. Không xây kế hoạch dựa trên việc patch trực tiếp một PVC có dữ liệu sang mode mới.

### 15.5. Giai đoạn 4 — Triển khai workload mới

Với một ứng dụng mới:

1. Tạo PVC mới trên StorageClass đã được duyệt.
2. Chờ binding đúng điều kiện; với WaitForFirstConsumer phải có Pod consumer.
3. Pod dùng chính xác `volumeMounts` hoặc `volumeDevices`.
4. Kiểm tra Events/CSI mount hoặc device publish; không đọc/ghi payload ngoài phạm vi test.
5. Với Filesystem: test một file marker trên volume disposable, sau đó dữ liệu ứng dụng theo migration/restore.
6. Với Block: test đường device node và quyền theo tool của vendor, **không tự format/ghi raw device**.
7. Giám sát latency, I/O errors, capacity, attach stability, app readiness.
8. Chỉ mở traffic/scale khi có positive/negative checks và phương án rollback.

### 15.6. Giai đoạn 5 — Migrate Filesystem → Block (không phải patch tại chỗ)

Đây là thay đổi thiết kế lớn. Phác thảo:

```mermaid
flowchart TB
    A["Ứng dụng hiện tại dùng<br/>filesystem PVC"] --> B["Xác minh app hỗ trợ<br/>raw block chính thức"]
    B --> C["Tạo raw Block PVC mới<br/>trên CSI được duyệt"]
    C --> D["Backup app-consistent<br/>và kiểm tra restore"]
    D --> E["Dừng/quiesce writes<br/>theo phương án cutover"]
    E --> F["Chuyển đổi dữ liệu bằng<br/>tool/migration của ứng dụng"]
    F --> G["Khởi động app dùng<br/>volumeDevices"]
    G --> H["Kiểm tra data integrity,<br/>readiness, load và error rate"]
    H --> I["Giữ old PVC trong<br/>rollback window có kiểm soát"]
```

Yêu cầu:

- Ứng dụng có **format raw block riêng** hoặc quy trình migration được vendor hỗ trợ.
- Có nguồn dữ liệu gốc, backup, checksum/consistency check.
- Khi chuyển writer, không có hai instance cùng ghi **không phối hợp** vào hai bản sao làm phát sinh split-brain.
- Có kế hoạch downtime/dual-write đúng thiết kế nếu cần, không “copy live disk” tùy ý.
- Có khả năng rollback về data snapshot ở mốc nhất quán; tránh mismatch schema giữa app mới/cũ.
- Có chính sách giữ volume cũ và cleanup sau giai đoạn quan sát, tránh xóa ngay.

**Không sử dụng `mkfs` hoặc `dd of=` để "chuyển đổi" dữ liệu filesystem sang raw block.** Những lệnh đó không biến đổi schema của ứng dụng; ghi nhầm có thể hủy bản gốc.

### 15.7. Giai đoạn 6 — Migrate Block → Filesystem

Chuyển ngược lại cũng cần:

1. Hiểu format raw device hiện tại; không thể mặc định mount nó như ext4/XFS.
2. Xuất dữ liệu qua **tool của ứng dụng/storage engine**.
3. Tạo Filesystem PVC mới trên class được duyệt.
4. Restore file/data directory đúng owner/permission.
5. Chạy migration/recovery và test nghiệp vụ.
6. Đảm bảo backup và rollback nhất quán.

**Không đổi `volumeMounts` trên cùng raw PVC và kỳ vọng Kubernetes tự giải mã cấu trúc dữ liệu**. Nếu raw device có filesystem do ứng dụng tự tạo thì việc chuyển đổi vẫn cần kiểm tra driver support, partition layout và quy trình migration; không tự chạy mount/format.

### 15.8. Giai đoạn 7 — Rollback

Khi rollout storage gặp lỗi:

- Không xóa PVC cũ hoặc snapshot backup trong lúc điều tra.
- Nếu app mới đã ghi dữ liệu, cần đánh giá **khả năng tương thích ngược** của data format.
- Giữ metadata về claim→PV→backend volumeHandle và Node/zone owner.
- Xác minh old PVC có thể attach lại an toàn sau khi new writer đã dừng.
- Chạy restore/recovery theo quy trình của vendor.
- Ghi audit, đối chiếu RPO/RTO và cập nhật runbook.

**Rollback một Pod template không tự rollback dữ liệu đã bị phiên bản mới ghi.** Đây là khác biệt quan trọng giữa rollout stateless và storage workload.

### 15.9. Giai đoạn 8 — Dọn dẹp và cost

Trước khi xóa:

1. PVC còn được Pod/Job nào tham chiếu?
2. PV reclaimPolicy và StatefulSet PVC retention như thế nào?
3. Có VolumeSnapshot, backup và encryption key cần giữ?
4. Có bản ghi DNS/Service/replica nào còn dùng data volume?
5. Đã hoàn tất cửa sổ rollback và được owner duyệt chưa?
6. Cost owner có cần xóa PV/backend assets bị Retain không?

**Không dọn bằng tên prefix đại trà** như `kubectl delete pvc --all` trong namespace có dữ liệu thật. Với `Retain`, cần quy trình release/reclaim an toàn, không tự tái bind PV Released vào ứng dụng khác mà không xác minh/sanitize dữ liệu.

### 15.10. Checklist Go/No-go

| Kiểm tra | Go khi | No-go khi |
|---|---|---|
| Giao diện ứng dụng | App hỗ trợ filesystem path hoặc raw device theo thiết kế | App chỉ biết file nhưng PVC Block |
| CSI driver | Driver xác nhận mode, access và topology | Chọn Block chỉ vì cloud gọi disk là block |
| PVC/PV | Class, mode, capacity, access hợp lệ | Mode mismatch, static handle chưa xác minh |
| Quyền | UID/GID/device permissions được test | Cần privileged không có phê duyệt |
| Dữ liệu | Backup app-consistent và restore drill đạt | Chưa backup mà muốn convert/format |
| Writer | Một writer hoặc coordination/fencing hợp lệ | Hai writers không phối hợp |
| Scheduling | Node/zone/attach limits phù hợp | PV chỉ ở zone khác |
| Test plan | Đường đọc/ghi hợp lệ ở test volume; raw không dùng lệnh phá | Benchmark ghi trực tiếp volume production |
| Expansion | Driver và app đều biết grow path | Chỉ tăng PVC request rồi coi app đã resize |
| Rollback | Giữ old volume, kiểm chứng app/data version | Chỉ có `rollout undo` |
| Reclaim/cost | Owner và policy xóa/giữ rõ ràng | Không biết xóa PVC có xóa disk hay không |

### 15.11. Quan sát sau thay đổi

Theo dõi trong cửa sổ triển khai:

- PVC phase, capacity, conditions và Events.
- PV/CSI attach/stage/publish failures.
- Pod scheduler placement, Node/zone, startup time và restart.
- Filesystem free space/inodes hoặc raw device/app allocator free space.
- Backend IOPS, throughput, latency (đặc biệt p95/p99), errors, throttling.
- Ứng dụng: transaction latency, error rate, corruption/recovery reports.
- Snapshot/backup jobs, restore test và RPO/RTO.
- Resource quotas, storage billing và orphaned volumes.

Không thiết lập ngưỡng IOPS chung cho mọi VolumeMode; baseline phải lấy từ **workload và backend thật**. Bài này không thực thi benchmark trên cluster.

## 16. Những tình huống thực tế cần phân tích

### 16.1. Tình huống A — Ổ cloud tên “Block Disk” nhưng container có /data

Một kỹ sư xem cloud console và thấy backend volume là block disk. Họ kết luận:

> Workload này đang dùng raw block.

Nhưng manifest thực:

```yaml
# PVC
spec:
  volumeMode: Filesystem

# Pod
volumeMounts:
  - name: data
    mountPath: /data
```

**Kết luận:** backend là block storage, nhưng **giao diện container là filesystem**. kubelet/CSI có thể mount một filesystem trên block disk. Không nên đổi sang `volumeDevices` vì tên sản phẩm của provider.

### 16.2. Tình huống B — Chuyển database sang Block chỉ để “nhanh hơn”

Một ứng dụng PostgreSQL theo cấu hình thông dụng lưu dữ liệu trong `/var/lib/postgresql/data`. Nhóm thay PVC thành `Block`, đồng thời đổi:

```yaml
volumeDevices:
  - name: data
    devicePath: /dev/pgdata
```

Database không khởi động vì mong đợi một **data directory**. Không có quá trình tự động biến devicePath thành file path.

**Hướng xử lý:** quay về filesystem PVC và đường dẫn dữ liệu được vendor hỗ trợ, hoặc chỉ xây thiết kế raw khi có sản phẩm cụ thể hỗ trợ block device trực tiếp và kế hoạch migrate. **Không tự `mkfs` trên PVC đang có dữ liệu để "làm thư mục xuất hiện".**

### 16.3. Tình huống C — Raw PVC Pending dù StorageClass filesystem hoạt động

Nhóm đã tạo filesystem PVC thành công trên class `fast-disk`. Họ dùng class đó cho `volumeMode: Block` nhưng PVC Pending.

**Giải thích có thể:** class/CSI driver hỗ trợ mount-filesystem nhưng không cung cấp raw block capability theo cách yêu cầu. Cần xem Events và CSI support matrix; không suy ngược "filesystem OK ⇒ raw block OK".

Nếu vendor không hỗ trợ raw, chọn driver/backend khác **trong môi trường được duyệt**, hoặc chọn Filesystem nếu ứng dụng không cần raw.

### 16.4. Tình huống D — PVC Block Bound, Pod lại dùng volumeMounts

```yaml
# PVC
spec:
  volumeMode: Block

# Container
volumeMounts:
  - name: data
    mountPath: /var/lib/data
```

Pod không có filesystem mount phù hợp. **Đây là mismatch PodSpec/PVC mode**, không được “sửa” bằng cách sửa raw device trực tiếp.

Nếu app cần file, dùng Filesystem PVC. Nếu app thật sự cần raw block, dùng `volumeDevices.devicePath` và app support đúng. Với dữ liệu cũ, cần migration.

### 16.5. Tình huống E — PVC Filesystem Bound, Pod lại dùng volumeDevices

```yaml
# PVC
spec:
  volumeMode: Filesystem

# Container
volumeDevices:
  - name: data
    devicePath: /dev/data
```

Pod không thể coi một filesystem PVC là raw device chỉ bằng việc đổi field phía container. **Hai phía hợp đồng phải cùng mode**.

### 16.6. Tình huống F — PVC Pending chưa chắc là lỗi

StorageClass dùng:

```yaml
volumeBindingMode: WaitForFirstConsumer
```

PVC vừa tạo:

```text
NAME       STATUS
fs-demo    Pending
```

Chưa có Pod nào dùng PVC. **Đây có thể là expected behavior**. Khi Pod consumer xuất hiện, scheduler xét node/zone và provisioner xử lý binding. Nếu vẫn Pending sau đó, xem topology, resources, taints và CSI Events.

### 16.7. Tình huống G — PVC RWO làm Deployment ba replicas gặp Multi-Attach

Một Deployment có `replicas: 3` và cả ba Pod dùng **cùng PVC RWO**. Pods được schedule sang các Node khác nhau; một hoặc nhiều Pod không attach được volume.

**Bài học:** RWO là một Node writer model, không tự giúp ba Pod trên ba Node có cùng shared-writable volume. Đánh giá:

- StatefulSet với PVC riêng theo ordinal.
- RWX backend thực sự hỗ trợ shared access nếu ứng dụng yêu cầu file share.
- Một writer/leader với app-level replication.
- RWOP nếu cần bảo vệ một Pod writer và có CSI support.

**Không force-attach hoặc lừa scheduler để có hai writers không phối hợp**.

### 16.8. Tình huống H — Xóa Pod rồi marker vẫn tồn tại

Pod filesystem lab ghi `/data/lab-marker.txt` vào PVC, bị xóa rồi tạo lại với cùng claim. Marker còn.

**Kết luận hợp lệ:** backend/PVC còn dữ liệu qua Pod replacement ở điều kiện đã thử. **Không thể kết luận**:

- Volume đã có backup.
- Dữ liệu sẽ còn nếu xóa PVC.
- Volume chịu được mất cả Node/zone.
- StorageClass đảm bảo zero RPO.
- Dữ liệu sẽ còn nếu cluster kind bị xóa.

### 16.9. Tình huống I — Xóa PVC khiến backend disk biến mất

StorageClass có `reclaimPolicy: Delete` và controller đã giải phóng PV/backend khi PVC bị xóa.

Đây có thể là behavior theo thiết kế, nhưng nếu dữ liệu quan trọng, đó là **sự cố quản trị lifecycle**. Cần backup/restore, audit ai xóa và guardrails/RBAC/admission. Không đơn giản tạo PVC cùng tên và mong data cũ trở lại.

### 16.10. Tình huống J — PV Retain và người mới muốn bind lại

PV từng gắn với một PVC cũ, nay trạng thái Released sau khi claim bị xóa nhưng `reclaimPolicy: Retain` giữ backend asset.

**Không lấy ngay PV đó gắn ứng dụng khác**: dữ liệu cũ có thể chứa PII/credential, filesystem có thể bị app đang sử dụng ở đường khác hoặc metadata claimRef cần xử lý. Cần owner xác nhận, data recovery/sanitization, thủ tục release/rebind và audit phù hợp.

### 16.11. Tình huống K — Filesystem đủ capacity nhưng app báo Permission denied

Volume đã mount vào `/data`, PVC Bound, Pod Running. App chạy UID 10001 nhưng filesystem root thuộc UID 0, mode 0700.

**Không phải lỗi volumeMode.** Xác minh ownership, `runAsUser`, `fsGroup`, CSI support và read-only flags. Khắc phục bằng cơ chế được driver hỗ trợ, tránh `chmod -R 777` trên production.

### 16.12. Tình huống L — Raw device tồn tại nhưng ứng dụng non-root mở thất bại

`test -b /dev/app-data` thành công, nhưng app log:

```text
open /dev/app-data: permission denied
```

**Bản chất:** `volumeDevices` đã expose thiết bị, nhưng runtime/device permissions chưa cho ứng dụng mở. Cần điều tra CNI? **Không phải ưu tiên đầu**; xem CSI node plugin, Pod Security, UID/GID/device access, runtime. Không bật privileged bừa bãi.

### 16.13. Tình huống M — Tăng PVC từ 10Gi lên 20Gi nhưng df vẫn 10Gi

PVC có thể đã được backend expand nhưng filesystem chưa mở rộng, hoặc chưa hoàn tất expansion. Đọc PVC conditions/events, driver support và `df -h`. Không chạy lệnh resize manual trên một device chưa xác minh.

**Đối với Block:** backend size tăng có thể thành công nhưng ứng dụng block allocator vẫn cần reinitialize/extend metadata theo vendor; không dùng df để đánh giá.

### 16.14. Tình huống N — Chụp snapshot database nhưng restore lỗi

Database có WAL trên PVC A và data files trên PVC B. Hai snapshot được chụp ở những thời điểm khác nhau, sau đó ghép lại để restore.

**Rủi ro:** các transaction/checkpoint giữa hai PVC không nhất quán. Cần app-aware backup, đồng bộ thời điểm snapshot, WAL recovery và restore drill. **Filesystem hay Block đều không làm snapshot tự thành application-consistent**.

### 16.15. Tình huống O — App tự nhận raw device nhanh hơn 30%

Một benchmark vendor cho thấy raw block tăng throughput 30% trong điều kiện test riêng. Điều đó không đủ để áp dụng cho mọi workload:

- Test random hay sequential?
- Block size, queue depth, fsync policy, page cache giống production không?
- CSI/node CPU, network latency, encryption và replication có giống không?
- Benchmark có ghi trên volume **disposable**, không phải dữ liệu thật?
- Durability/recovery code có đúng và kiểm thử failure scenarios không?

**Hiệu năng chỉ là một tiêu chí**, không đánh đổi data integrity và khả năng vận hành nếu ứng dụng chưa hỗ trợ raw chính thức.

### 16.16. Tình huống P — StorageClass local-path trên kind

Filesystem PVC lab có thể hoạt động với local-path provisioner, nhưng khi người học chuyển sang Block thì provisioning lỗi.

Đây là dấu hiệu **capability của class/driver khác nhau**. Không sử dụng `hostPath: /dev/sda` để mô phỏng block. Nếu không có CSI raw support, kết quả trung thực là **nhánh raw chưa được thực hiện**.

### 16.17. Tình huống Q — Node mất kết nối trong lúc attach

Một Pod database được reschedule, volume cũ vẫn hiện attached tới Node chưa được xác nhận dừng ghi. Một thao tác force-detach có thể dẫn tới writer cũ và writer mới cùng truy cập backing storage trong trường hợp hạ tầng lỗi.

**Ưu tiên an toàn dữ liệu:** xác nhận fencing, trạng thái Node/PV/CSI, trách nhiệm owner và cơ chế failover được hỗ trợ. Không force-delete hoặc force-detach khi chưa có runbook. Tốc độ khôi phục phải được cân với nguy cơ corruption.

### 16.18. Tình huống R — Có filesystem PVC nhưng app vẫn ghi vào container layer

Một Deployment mount PVC tại `/data`, nhưng ứng dụng cấu hình lưu vào `/var/lib/app`. Khi Pod bị thay thế, dữ liệu trong container writable layer biến mất.

**Không phải PVC mất dữ liệu**: app đã ghi sai đường dẫn. Kiểm tra process config, env vars, actual file paths, mountPath, symlinks và volumes. Sửa config/manifest theo source control, sau đó migrate dữ liệu nếu còn trên Pod cũ và có quyền thu thập.

### 16.19. Tình huống S — Hai Pods cùng Node dùng RWO và dữ liệu bị hỏng

RWO có thể cho nhiều Pod trên **cùng Node** truy cập cùng volume, nhưng application chưa thiết kế multi-writer. Hai process ghi đè cùng file hoặc block layout.

**Lỗi là thiếu coordination**, không phải Kubernetes "vi phạm RWO". Cần RWOP một Pod khi được hỗ trợ, leader election/fencing, app lock hoặc kiến trúc stateful đúng. Chọn `volumeMode: Block` sẽ càng tăng rủi ro nếu hai writers ghi sectors trực tiếp.

### 16.20. Tình huống T — Gắn nhầm PV static trỏ tới dữ liệu cũ

Admin tạo một static PV có CSI `volumeHandle` sai, trỏ tới disk đang giữ dữ liệu của dịch vụ khác. Pod mới gắn thành công rồi tiến hành ghi/format.

**Mức độ nghiêm trọng rất cao.** Phải coi volumeHandle là một định danh tài nguyên nhạy cảm, kiểm tra ownership, encryption, lifecycle và cấm dùng disk không disposable cho lab. Nếu nghi ngờ đã mount nhầm, **ngừng writers**, không tự format hoặc cleanup, thu thập bằng chứng và chuyển incident storage ngay.

## 17. Câu hỏi và bài tập tự kiểm tra

### 17.1. Câu hỏi khái niệm

1. `volumeMode: Filesystem` mô tả backend là loại ổ gì, hay mô tả **giao diện Pod**?
2. Khi dùng Filesystem, container nhận đường dẫn theo field nào?
3. Khi dùng Block, container nhận thiết bị theo field nào?
4. Cloud disk được provider gọi là block storage có nhất thiết là raw Block PVC không?
5. Nếu `volumeMode` không khai báo, mặc định thường là gì?
6. Vì sao PVC `Block` không thể bind PV `Filesystem` chỉ vì cùng class/capacity?
7. `ReadWriteOnce` có nghĩa chỉ một Pod được truy cập không?
8. `ReadWriteOncePod` khác RWO thế nào?
9. `WaitForFirstConsumer` giải quyết vấn đề gì?
10. Vì sao PVC `Bound` không đủ chứng minh `/data` đã mount?
11. Vì sao `df -h` không thể đo "file used" của raw block device đúng nghĩa?
12. Điều gì có thể xảy ra khi xóa PVC nếu PV reclaimPolicy là Delete?
13. Tại sao snapshot raw block chưa chắc là application-consistent backup?
14. Ai chịu trách nhiệm quyền Unix filesystem và ai chịu trách nhiệm device node permissions?
15. Vì sao chạy `mkfs` trên block PVC không phải bước khởi động Pod raw được khuyến nghị?
16. Chọn raw block có tự tăng IOPS, RWX hay multi-zone availability không?
17. Khi Pod filesystem bị thay, dữ liệu trên PVC có thể tồn tại nhờ những điều kiện nào?
18. Vì sao PVC mới 20Gi không chắc ứng dụng raw block sử dụng được ngay 20Gi?
19. Muốn chuyển Filesystem sang Block có cần migrate dữ liệu không?
20. Vì sao không nên chạy `kubectl delete pvc --all` để dọn lab?

### 17.2. Bài tập nhận diện giao diện theo YAML

Cho hai phần container:

```yaml
# A
volumeMounts:
  - name: data
    mountPath: /var/lib/data

# B
volumeDevices:
  - name: data
    devicePath: /dev/lab-data
```

Hãy trả lời:

- A cần PVC `volumeMode` nào?
- B cần PVC `volumeMode` nào?
- Path nào là **thư mục**, path nào là **device node**?
- Với A, lệnh `ls /var/lib/data` có thể làm gì?
- Với B, `ls -l /dev/lab-data` cho biết điều gì và **không** cho biết điều gì?
- Vì sao không tự chạy `mkdir /dev/lab-data` hoặc `mkfs` để "sửa" B?

**Đáp án định hướng:** A=Filesystem; B=Block. `test -b` chỉ xác minh device type, không kiểm thử dữ liệu bên trong hoặc write permission.

### 17.3. Bài tập lựa chọn volumeMode cho ứng dụng

Chọn mode có cơ sở cho từng trường hợp:

| Workload | Dữ liệu cần dùng | Mode có khả năng phù hợp |
|---|---|---|
| API lưu ảnh upload | Tệp và thư mục | ? |
| PostgreSQL theo cấu hình data directory thông dụng | Thư mục dữ liệu | ? |
| Block storage engine có on-disk allocator riêng | Raw byte offsets | ? |
| Batch job xuất CSV cho bước xử lý khác | Tệp CSV | ? |
| Ứng dụng VM subsystem truy cập một block device chuyên dụng | Device node | ? |
| Application không biết đọc raw sectors, chỉ mở file path | Tệp thường | ? |

Giải thích vì sao **“cần IOPS cao” một mình không phải lý do đủ để chọn Block**.

### 17.4. Bài tập PV/PVC matching

Giả sử có ba PV:

```text
PV-A  volumeMode=Filesystem  size=10Gi  access=RWO  class=fast
PV-B  volumeMode=Block       size=10Gi  access=RWO  class=fast
PV-C  volumeMode=Block       size=20Gi  access=RWO  class=archive
```

PVC yêu cầu:

```yaml
spec:
  storageClassName: fast
  accessModes: [ReadWriteOnce]
  volumeMode: Block
  resources:
    requests:
      storage: 5Gi
```

PV nào có thể là **ứng viên** xét theo mode/class/capacity/accessModes (chưa xét claimRef/topology/selector)? Vì sao PV-A bị loại dù cùng class và đủ size? Vì sao PV-C không phải ứng viên nếu class phải khớp?

**Đáp án định hướng:** PV-B là ứng viên theo các thuộc tính nêu ra; binding thực tế còn có điều kiện khác.

### 17.5. Bài tập sửa manifest sai

Một Pod định dùng Filesystem PVC tên `app-files` nhưng viết:

```yaml
volumes:
  - name: app-data
    persistentVolumeClaim:
      claimName: app-files
containers:
  - name: api
    image: busybox:1.36
    volumeDevices:
      - name: app-data
        devicePath: /dev/data
```

Hãy sửa field của container để app đọc/ghi tệp trong `/data` đúng kiểu. Nêu lý do vì sao không cần đổi StorageClass nếu class đang phục vụ filesystem bình thường.

### 17.6. Bài tập raw block trong PodSpec

PVC `app-raw` có `volumeMode: Block` trên CSI hỗ trợ. Viết một **Pod trích đoạn** dùng:

```yaml
volumeDevices:
  - name: raw
    devicePath: /dev/app-raw
```

và `volumes[].persistentVolumeClaim.claimName: app-raw`. Vì sao phải dùng đường devicePath tuyệt đối, không tự trỏ tới host disk? Hãy nêu hai phép kiểm tra metadata **chỉ đọc**.

### 17.7. Bài tập WaitForFirstConsumer

PVC có:

```text
STATUS: Pending
StorageClass.volumeBindingMode: WaitForFirstConsumer
Chưa có Pod tiêu thụ PVC
```

Đây có nhất thiết là lỗi không? Khi Pod được tạo, scheduler cần xét những gì? Tại sao thêm `spec.nodeName` cứng có thể gây rắc rối cho binding/scheduling?

### 17.8. Bài tập ReadWriteOnce và nhiều writers

Deployment có ba replicas dùng một PVC RWO. Hai Pod ở cùng Node, một Pod ở Node khác:

1. RWO có bảo đảm chỉ một Pod được mount không?
2. Vì sao Pod ở Node khác có thể gặp Multi-Attach?
3. Vì sao hai Pods cùng Node vẫn có thể phá data nếu ghi cùng file?
4. RWOP giải quyết phạm vi gì khi CSI hỗ trợ?
5. Nếu cần ba database replicas, StatefulSet PVC riêng và application replication có thể phù hợp thế nào?

### 17.9. Bài tập đọc trạng thái qua kubectl

Viết chuỗi lệnh **chỉ đọc** để xem:

- PVC mode, phase, storageClassName, volumeName.
- PV mode, capacity, accessModes, reclaimPolicy.
- Pod Node và Events.
- StorageClass provisioner và binding mode.

Giải thích vì sao **không chạy lệnh get dữ liệu bên trong device** để chẩn đoán mode mismatch.

### 17.10. Bài tập filesystem persistence

Trong nhánh A của lab:

1. Xác minh claim là **mới/disposable**.
2. Ghi marker nhỏ vào `/data/lab-marker.txt`.
3. Xóa **chỉ Pod**, không xóa PVC.
4. Tạo lại Pod dùng cùng claim.
5. Đọc marker và ghi kết quả.

Phép thử này chứng minh được điều gì? Không chứng minh được điều gì về mất Node/zone, snapshot, RPO và deletion của PVC?

### 17.11. Bài tập raw block read-only

Trong nhánh B đã có driver hỗ trợ:

1. Xác minh `PVC.spec.volumeMode=Block`.
2. Xác minh `volumeDevices.devicePath=/dev/lab-block`.
3. Chạy `test -b /dev/lab-block` và `ls -l /dev/lab-block`.
4. Ghi nhận quyền device node.
5. Không đọc payload, không format, không benchmark ghi.

Vì sao `test -b` thành công **chưa đủ** chứng minh application có thể mở device theo quyền của user đang chạy?

### 17.12. Bài tập phân tích Permission denied

Một filesystem PVC mount thành công nhưng app chạy UID 10001 không ghi được. Hãy liệt kê các câu hỏi về mount read-only, filesystem ownership, fsGroup, ACL/SELinux và CSI hỗ trợ. Đưa ra phương án điều tra an toàn thay vì dùng `chmod -R 777`.

Với raw device báo EACCES, những yếu tố nào khác cần kiểm tra, và vì sao áp `fsGroup` không phải lời giải portable cho mọi CSI?

### 17.13. Bài tập resize

PVC filesystem từ 10Gi tăng lên 20Gi; `kubectl get pvc` hiển thị request mới nhưng `df -h /data` vẫn thấy 10Gi.

- Controller/backend expansion và filesystem expansion khác nhau thế nào?
- PVC conditions/Events nào cần xem?
- Khi nào có thể cần mount/restart theo support matrix?
- Những thao tác nào không được làm trên live volume khi chưa có runbook?

Sau đó xét trường hợp raw block app vẫn báo hết capacity sau backend resize; ai chịu trách nhiệm mở rộng app block layout?

### 17.14. Bài tập reclaim policy

So sánh:

```text
PV A: reclaimPolicy=Delete
PV B: reclaimPolicy=Retain
```

Nếu xóa PVC tương ứng, kỳ vọng về PV/backend asset là gì? Có thể kết luận dữ liệu trên B được an toàn để đưa cho tenant mới không? Tại sao cần sanitization/ownership và rollback window?

### 17.15. Bài tập snapshot database

Database có hai PVC:

```text
PVC-1: data files
PVC-2: WAL/transaction logs
```

Lập kế hoạch backup application-consistent và restore test. Vì sao hai VolumeSnapshots chụp lệch thời điểm có thể không đủ dù cả hai `ReadyToUse`? Lớp nào quyết định transaction consistency?

### 17.16. Bài tập StatefulSet

Một StatefulSet có `volumeClaimTemplates` tên `data` và replicas=3:

- Mỗi ordinal có PVC riêng theo nguyên tắc nào?
- Khi Pod `db-1` bị thay, PVC của ordinal có thể được giữ thế nào?
- Xóa StatefulSet có luôn xóa PVC không?
- Phải đọc trường retention và reclaim policy nào?
- Vì sao RWX hoặc raw block không tự cung cấp leader election/quorum?

### 17.17. Bài tập chọn backend qua CSI

Một nền tảng có hai StorageClasses:

```text
class=shared-nfs: RWX filesystem, không hỗ trợ raw block
class=fast-csi:  RWO filesystem và raw Block, topology theo zone
```

Bạn cần:

1. Một thư mục uploads mà nhiều web Pods đọc/ghi.
2. Một block engine chuyên dụng chỉ có một writer.
3. Một database dùng filesystem data dir, đặt trên một zone.

Chọn class/mode/access phù hợp, nêu hạn chế và cơ chế HA/backup cần bổ sung. Không chọn `fast-csi:Block` cho uploads chỉ vì tên “fast”.

### 17.18. Bài tập sự cố Multi-Attach

Một database Pod bị reschedule từ Node A sang B, volume RWO còn attached tại A:

1. Vì sao CSI có thể từ chối attach tới B?
2. Cần xem Node A có writer còn sống không?
3. Fencing có vai trò gì trong tránh split-brain?
4. Vì sao `kubectl delete pod --force` hoặc force-detach không phải thao tác đầu tiên?
5. Sau khi attach hợp lệ, làm sao kiểm tra app recovery/consistency?

### 17.19. Bài tập bảo mật

Một nhóm định dùng Pod privileged và hostPath `/dev/sdb` để làm lab raw block. Hãy đánh giá:

- Điều gì có thể xảy ra với disk của Node?
- Những vòng đời PV/PVC/CSI nào bị bỏ qua?
- Vì sao raw CSI PVC là giao diện cần thiết thay vì hostPath?
- Cách test read-only nào vẫn cho thấy container nhận block device?
- Cần những quyền RBAC/Pod Security nào được kiểm soát?

### 17.20. Bài tập migration Filesystem → Block

Lập kế hoạch cho ứng dụng **đã được vendor xác nhận raw block support**, chuyển từ filesystem PVC 100Gi đang chứa dữ liệu production sang raw CSI volume mới:

- Tạo claim mới, không sửa mode tại chỗ.
- Kiểm tra RPO/RTO, backup/restore consistency.
- Thiết kế dữ liệu chuyển đổi qua tool của ứng dụng.
- Quiesce writes/fencing và cutover.
- Verify checksum/application data integrity.
- Giữ PVC cũ trong rollback window.
- Cleanup theo reclaim policy và phê duyệt owner.

Những điều kiện nào khiến kế hoạch phải dừng ngay?

### 17.21. Bài tập tính toán khái niệm về capacity

Một filesystem PVC yêu cầu 10Gi, trong Pod:

```text
df -h /data => filesystem có usable space nhỏ hơn raw device capacity
du -sh /data => tổng file size nhỏ hơn phần used của df
```

Hãy giải thích nguyên nhân tiềm năng: filesystem metadata, reserved blocks, deleted-open files, sparse/compressed files và backend accounting. **Không được lấy chênh lệch này làm bằng chứng ai đó xóa dữ liệu** nếu chưa có điều tra.

### 17.22. Bài tập kiểm thử hai giao diện

Đề xuất **ma trận kiểm tra được phép và không được phép**:

| Phép thử | Filesystem lab PVC mới | Raw block lab PVC mới |
|---|---|---|
| `ls -la /data` | ? | ? |
| Tạo marker file trong thư mục đã mount | ? | ? |
| `test -b /dev/lab-block` | ? | ? |
| `ls -l /dev/lab-block` | ? | ? |
| `df -h /data` | ? | ? |
| `mkfs /dev/lab-block` | ? | ? |
| `dd if=/dev/zero of=/dev/lab-block` | ? | ? |
| Xóa Pod, giữ PVC rồi kiểm tra marker | ? | ? |

**Gợi ý:** hai lệnh cuối liên quan format/ghi raw device là **KHÔNG CHẠY** trong bài, kể cả khi device chỉ dành cho lab.

### 17.23. Bài tập runbook sản xuất

Hãy viết checklist với ít nhất tám nhóm:

1. Context/namespace/ownership.
2. StorageClass và CSI support.
3. AccessModes/volumeMode/Pod API tương ứng.
4. Scheduling/topology/attach limits.
5. Permissions/security.
6. Backup/RPO/RTO.
7. Test/observability/rollback.
8. Reclaim policy/cost/cleanup.

Nêu một điều kiện **No-go** cụ thể cho từng nhóm. Chỉ ra bước nào cần đội platform tham gia.

### 17.24. Bài tập phản biện đề xuất kỹ thuật

Một tài liệu nội bộ viết:

> "Raw block luôn có độ trễ thấp hơn ext4, hỗ trợ RWX mặc định, không cần backup vì PVC là persistent. Muốn chuyển từ Filesystem sang Block chỉ cần sửa volumeMode và chạy mkfs nếu Pod không thấy dữ liệu."

Hãy liệt kê tất cả sai lầm và sửa lại thành nhận định có điều kiện đúng. Ưu tiên giải thích **an toàn dữ liệu** trước khi nói về hiệu năng.

## 18. Những nhầm lẫn cần tránh

**Sai:** “Backend là block disk thì Kubernetes PVC chắc chắn là raw Block.”  
**Đúng:** Backend block disk có thể được format/mount làm **Filesystem**; phải đọc `volumeMode` và Pod field.

**Sai:** “`volumeMode` cho biết có bao nhiêu Pod/Node cùng ghi được.”  
**Đúng:** VolumeMode xác định **giao diện Filesystem hay Block**; accessModes/CSI/backend quyết định phạm vi attach/mount, app phải tự quản lý concurrency.

**Sai:** “Không khai `volumeMode` nghĩa là raw block.”  
**Đúng:** Mặc định thường là **Filesystem**.

**Sai:** “Một PVC Block có thể mount thành thư mục bằng `volumeMounts`.”  
**Đúng:** Raw block dùng `volumeDevices.devicePath`; Kubernetes không tạo filesystem cho nó.

**Sai:** “Một PVC Filesystem có thể lộ ra block device bằng cách đổi `volumeDevices`.”  
**Đúng:** PodSpec phải tương thích với mode PVC/PV và CSI capability.

**Sai:** “Chỉ cần có StorageClass là mọi volumeMode đều dùng được.”  
**Đúng:** Raw Block cần driver/backend hỗ trợ; không có cờ StorageClass phổ quát tự bật block support.

**Sai:** “PVC Bound chứng minh Pod đã mount volume thành công.”  
**Đúng:** Binding, scheduling, attach và node publish/mount là các bước khác nhau; xem Pod Events và đường thực trong container.

**Sai:** “PVC Pending luôn là lỗi provisioning.”  
**Đúng:** Với `WaitForFirstConsumer`, PVC có thể chờ Pod consumer và topology hợp lệ.

**Sai:** “RWO nghĩa là một Pod duy nhất.”  
**Đúng:** RWO liên quan **một Node**; với điều kiện thích hợp, nhiều Pods cùng Node vẫn có thể dùng. RWOP hướng tới một Pod khi được hỗ trợ.

**Sai:** “RWX tự giải quyết đồng bộ ghi đa ứng dụng.”  
**Đúng:** Backend hỗ trợ shared access không thay transaction, locking hay fencing.

**Sai:** “Filesystem cần user root mới ghi được.”  
**Đúng:** Có thể thiết kế quyền UID/GID/fsGroup/ACL phù hợp với security context và CSI.

**Sai:** “fsGroup luôn sửa quyền raw block device.”  
**Đúng:** Device node/runtime permissions là một vấn đề khác, phụ thuộc CSI/runtime; không portable như quyền thư mục.

**Sai:** “Chọn Block rồi chạy `mkfs.ext4` là bước chuẩn để Pod làm việc.”  
**Đúng:** Nếu ứng dụng cần thư mục/tệp thông thường, chọn Filesystem. Tự format raw là thao tác có rủi ro phá dữ liệu và cần quy trình chuyên biệt, không thuộc lab.

**Sai:** “Raw block luôn nhanh hơn filesystem.”  
**Đúng:** Hiệu năng phụ thuộc workload/backend/app/CNI/CSI/kernel; raw có thể thêm trách nhiệm consistency, recovery và security.

**Sai:** “`df -h /dev/app-data` đo được raw block ứng dụng còn bao nhiêu dung lượng.”  
**Đúng:** Raw block không có filesystem free-space semantics; cần device metadata và ứng dụng tự theo dõi block usage.

**Sai:** “Tăng PVC từ 10Gi lên 20Gi tức là ứng dụng ngay lập tức thấy 20Gi.”  
**Đúng:** Backend, filesystem hoặc raw app block layout có thể cần các bước mở rộng riêng.

**Sai:** “Chỉ cần snapshot CSI là database có backup hoàn chỉnh.”  
**Đúng:** Snapshot có thể crash-consistent; cần app-aware backup, restore drill và lưu ở failure domain phù hợp.

**Sai:** “Xóa Pod làm mất dữ liệu PVC.”  
**Đúng:** Pod và PVC có vòng đời khác nhau; persistence phụ thuộc backing volume, retention và reclaim policy.

**Sai:** “Xóa PVC chỉ dọn object Kubernetes, không thể xóa dữ liệu.”  
**Đúng:** Với reclaimPolicy `Delete`, underlying volume có thể bị xóa theo controller/provider.

**Sai:** “Giữ PV Retain nghĩa là có thể cấp ngay cho tenant khác.”  
**Đúng:** Dữ liệu cũ có thể vẫn nằm trên backend; cần owner xác nhận, sanitize, kiểm tra claimRef và bảo mật.

**Sai:** “Storage backend replicated nghĩa là có backup.”  
**Đúng:** Replication có thể nhân rộng lỗi ghi/xóa; backup độc lập và restore test vẫn quan trọng.

**Sai:** “Dùng `hostPath: /dev/sdb` là cách giả lập raw block PVC trên kind.”  
**Đúng:** Đây là truy cập thiết bị host có nguy cơ phá Node; không thay CSI/PV/PVC lifecycle và capability.

**Sai:** “Không thể bind PVC raw nên chỉ cần tạo PV static chỉ định disk có sẵn bất kỳ.”  
**Đúng:** Static PV sai volumeHandle hoặc chứa dữ liệu của hệ thống khác có thể tạo sự cố mất dữ liệu nghiêm trọng.

**Sai:** “Muốn chuyển Filesystem ↔ Block chỉ sửa volumeMode của PVC và Pod template.”  
**Đúng:** Đây là thay đổi giao diện dữ liệu, cần PVC mới tương thích và migration có kiểm chứng; không patch in-place khi có dữ liệu.

**Sai:** “Lệnh `kubectl apply --dry-run=server` thành công chứng minh CSI sẽ attach và Pod ghi được.”  
**Đúng:** Dry-run chỉ kiểm tra API/admission, không chạy thật đường dữ liệu.

## 19. Bảng nhớ nhanh

| Nếu bạn cần… | Lựa chọn phù hợp | Phải kiểm tra |
|---|---|---|
| Thư mục `/data` chứa file | `volumeMode: Filesystem` + `volumeMounts` | StorageClass, permissions, filesystem, backup |
| Thiết bị `/dev/app-data` | `volumeMode: Block` + `volumeDevices` | CSI raw support, runtime device permissions, app layout |
| Database dùng data directory | Thường Filesystem PVC | Vendor support, backup consistency, fsync, security |
| Engine dùng raw sectors | Raw Block khi được hỗ trợ chính thức | Device ownership, fencing, I/O alignment, recovery |
| Cấp volume theo zone của Pod | `WaitForFirstConsumer` nếu phù hợp | Scheduler/topology/StorageClass |
| Giới hạn một writer Pod | RWOP khi CSI hỗ trợ, kết hợp app model | Không nhầm với RWO |
| Nhiều Node cùng truy cập | RWX backend hỗ trợ nếu phù hợp | Data concurrency/app locking |
| Mở rộng filesystem | PVC expansion + filesystem grow | StorageClass, CSI, Node/events, `df` |
| Mở rộng raw capacity | PVC expansion + app-specific grow | Device size, block engine metadata |
| Sao lưu dữ liệu DB | App-aware backup + snapshot nếu được hỗ trợ | Restore drill, consistency, RPO/RTO |
| Xóa claim sau lab | Chỉ sau khi xác minh reclaim/owner | Backend Delete/Retain, data loss |
| Kiểm tra raw an toàn | `test -b`, `ls -l` | Không format/ghi/đọc payload |
| PVC không bind | `describe pvc`, StorageClass, events | Mode, class, quota, first consumer |
| Pod không mount | `describe pod` và CSI events | Attach/topology, volumeMounts vs volumeDevices |

## 20. Tổng kết

**Filesystem** và **raw block** là hai **giao diện sử dụng persistent volume trong Pod**. Filesystem dùng `volumeMode: Filesystem` (thường là mặc định), được đưa vào container qua **`volumeMounts.mountPath`** dưới dạng thư mục/tệp. Raw block dùng `volumeMode: Block`, được đưa vào container qua **`volumeDevices.devicePath`** dưới dạng thiết bị khối. Kubernetes không tự định dạng raw block thành filesystem; ứng dụng muốn dùng raw phải được thiết kế và hỗ trợ giao diện này.

Hai chế độ có thể dựa trên block backend giống nhau nhưng không thể tùy ý thay thế. **PVC và PV phải tương thích mode**, StorageClass/CSI phải hỗ trợ capability tương ứng, và PodSpec phải dùng đúng field. AccessModes như RWO/RWX/RWOP, topology, attach limits và `WaitForFirstConsumer` là những trục ràng buộc riêng; chọn `Block` không tự tăng hiệu năng, HA, replication hay khả năng đa writer.

Trong vận hành, Filesystem cần quan tâm mount, fsType, permissions, inode/space và filesystem expansion. Raw Block cần quan tâm device path, quyền runtime, app-specific block layout, capacity và data integrity. **Snapshot không tự là backup application-consistent**, và **xóa PVC có thể xóa dữ liệu** theo reclaimPolicy/backend. Khi muốn chuyển mode, thiết kế PVC mới và migration có backup, quiesce, data validation, rollback; không patch PVC có dữ liệu hoặc chạy `mkfs` tùy tiện.

Thực hành an toàn là quan sát filesystem PVC qua một marker nhỏ trên claim mới, quan sát raw Block **chỉ bằng metadata read-only** trên CSI đã xác minh hỗ trợ, sau đó kiểm tra đúng Events/CSI/Pod để phân biệt binding, scheduling, attach và ứng dụng. Với cách tiếp cận **trạng thái mong muốn, quyền tối thiểu và kiểm chứng dữ liệu trước thay đổi**, Kubernetes persistent storage có thể được triển khai và khắc phục sự cố mà không đánh đổi tính toàn vẹn của dữ liệu.
