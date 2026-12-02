# Mở rộng PVC cùng điều kiện driver và filesystem hỗ trợ

## 1. Vì sao tăng dung lượng PVC không đơn giản là sửa một con số?

Một ứng dụng xử lý đơn hàng đang ghi dữ liệu vào thư mục `/var/lib/app` nằm trên PersistentVolumeClaim (PVC) dung lượng 10 GiB. Sau vài tháng, filesystem chỉ còn vài trăm MiB trống. Người vận hành quyết định tăng lên 20 GiB và cập nhật:

```yaml
resources:
  requests:
    storage: 20Gi
```

Kubernetes chấp nhận thay đổi, nhưng ứng dụng vẫn có thể báo `No space left on device`, PVC có thể tiếp tục chờ mở rộng, hoặc storage backend từ chối thao tác. Lý do là **mở rộng PVC là một chuỗi phối hợp giữa Kubernetes API, StorageClass, volume provisioner/CSI driver, node và filesystem**, không phải chỉ sửa metadata.

Để mở rộng an toàn, cần trả lời đồng thời:

1. **StorageClass có cho phép expansion?** Trường `allowVolumeExpansion` phải cho phép và loại volume cần được hỗ trợ.
2. **Driver/backend có thực hiện được expansion?** CSI driver/provisioner và dịch vụ lưu trữ bên dưới phải hỗ trợ tăng kích thước volume, còn đủ capacity/quota và đáp ứng điều kiện topology.
3. **Filesystem có mở rộng được không?** Với PVC kiểu filesystem, sau bước backend tăng dung lượng, kubelet/driver và hệ điều hành phải làm cho filesystem bên trong Pod nhìn thấy kích thước mới.
4. **Ứng dụng có sử dụng được dung lượng mới không?** Cần xác nhận từ container thực tế bằng `df`, trạng thái PVC và thao tác đọc/ghi an toàn.
5. **Có thể hoàn tác như thế nào?** Kubernetes không hỗ trợ co nhỏ PVC theo cách thông thường; cần kế hoạch backup, kiểm tra chi phí và chiến lược thay volume nếu tăng nhầm.

Bài học thuộc chương **Lưu trữ bền vững** của mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Nội dung gắn việc điều phối Pod/Deployment/StatefulSet với PV, PVC, CSI, scheduling, ResourceQuota, RBAC, quan sát và khắc phục sự cố theo **trạng thái mong muốn** và nguyên tắc **vận hành an toàn**.

### Mục tiêu sau bài học

Bạn sẽ có thể:

- Phân biệt **PVC requested size**, **PVC status capacity**, **PV capacity**, **kích thước block device** và **dung lượng filesystem thực tế trong Pod**.
- Kiểm tra `StorageClass.allowVolumeExpansion`, CSI controller/node expansion, filesystem mode và trạng thái PVC trước khi thao tác.
- Hiểu khi nào hỗ trợ **online filesystem expansion** và khi nào có thể cần unmount/remount hoặc Pod được tạo lại theo hướng dẫn driver.
- Viết manifest và lệnh mở rộng **chỉ tăng** PVC đang Bound mà không vô tình sửa StorageClass, PV hoặc dữ liệu.
- Chẩn đoán lỗi admission, quota, backend capacity, CSI resizer, `FileSystemResizePending` và sai khác giữa `df` với PVC status.
- Thực hành mở rộng PVC **1Gi → 2Gi** trong namespace lab với StorageClass đã được xác minh hỗ trợ, rồi dọn tài nguyên theo reclaim policy.

## 2. Kiến trúc PV/PVC và hai giai đoạn mở rộng

Một PVC là yêu cầu lưu trữ của workload. PV mô tả tài nguyên storage đã được cấp/bind cho claim; StorageClass quyết định provisioner và một số chính sách cấp phát. Khi mở rộng PVC, có hai giai đoạn logic **không nhất thiết hoàn tất cùng lúc**:

**Giai đoạn A — mở rộng volume/backing storage:** Kubernetes và CSI controller/provisioner làm việc với storage backend để tăng kích thước volume được cấp.

**Giai đoạn B — mở rộng filesystem bên trong volume:** nếu PVC dùng `volumeMode: Filesystem`, node/kubelet/CSI node plugin và filesystem cần nhận biết kích thước mới để ứng dụng có thể sử dụng phần dung lượng tăng.

```mermaid
flowchart TD
    A["PVC Bound: request 10Gi"] --> B["Người vận hành tăng spec.requests.storage lên 20Gi"]
    B --> C{"StorageClass cho expansion và quota/API hợp lệ?"}
    C -->|Không| X["Thay đổi bị từ chối hoặc không thể tiến hành"]
    C -->|Có| D["CSI external-resizer / volume controller"]
    D --> E{"Driver và storage backend tăng volume thành công?"}
    E -->|Không| F["PVC resize pending/failed; đọc Events và CSI logs"]
    E -->|Có| G{"volumeMode?"}
    G -->|Block| H["Raw block device có kích thước mới; app/partition xử lý theo yêu cầu"]
    G -->|Filesystem| I["Kubelet/CSI node expansion + filesystem resize"]
    I --> J{"Filesystem resize hoàn tất?"}
    J -->|Chưa| K["Chờ node resize/remount hoặc lỗi filesystem"]
    J -->|Có| L["Pod thấy dung lượng mới qua df -h"]
```

Sơ đồ mô tả **luồng thường gặp với CSI**, không khẳng định mọi driver đều triển khai hoàn toàn giống nhau. Một số volume/file share/backend có thể không cần thao tác filesystem resize như block device điển hình; số bước và trạng thái thực tế phụ thuộc Kubernetes, CSI driver và loại volume.

### 2.1. Phân biệt bốn số liệu thường bị nhầm

| Nơi quan sát | Ví dụ trước mở rộng | Nó thực sự nói gì? |
| --- | --- | --- |
| `PVC.spec.resources.requests.storage` | `10Gi` | **Kích thước mong muốn được yêu cầu** qua API |
| `PVC.status.capacity.storage` | `10Gi` | **Dung lượng được PVC báo cáo** sau xử lý của storage controller/node |
| `PV.spec.capacity.storage` | `10Gi` | Dung lượng được Kubernetes ghi nhận cho PV đã bind |
| `df -h /data` trong Pod | Filesystem khoảng `10G` | **Dung lượng filesystem đang có thể sử dụng** tại mount path; số hiển thị/overhead có thể khác |

Sau khi thay `spec.requests.storage` thành `20Gi`, **không được tự kết luận expansion đã xong** chỉ vì API lưu giá trị 20Gi. Tùy giai đoạn, PVC/PV status và kết quả `df` có thể chưa hội tụ. Dung lượng cũng có thể được làm tròn, chịu overhead và cách quy đổi đơn vị của backend.

### 2.2. Giải thích thêm về `Gi`, `G` và filesystem overhead

`1Gi` là **gibibyte** (2³⁰ byte); `1G` theo cách biểu diễn decimal là một gigabyte (10⁹ byte). `kubectl`, CSI backend, công cụ cloud và `df` có thể dùng cách hiển thị khác nhau. Filesystem dành một phần cho metadata, journal hoặc reserved blocks; vì vậy `df` có thể không báo chính xác số GiB đã request, dù resize thành công.

Điều cần xác nhận là **dung lượng thực tăng và có thể ghi theo nhu cầu**, không phải các cột đều có cùng chuỗi văn bản `20Gi`.

## 3. Điều kiện tiên quyết: loại volume, PVC Bound và StorageClass

### 3.1. Không phải volume nào cũng được mở rộng theo cùng cách

Kubernetes hỗ trợ mở rộng PVC đối với những loại volume/provisioner nhất định. Với **CSI**, hỗ trợ thực tế phụ thuộc driver, phiên bản, controller sidecars, node plugin và backend. Một PVC có thể đang Bound trên PV **không hỗ trợ** expansion dù StorageClass có tên nghe giống nhau với một loại volume khác.

Trước khi thao tác, đọc PVC và PV:

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get pvc LAB_PVC -o wide
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get pvc LAB_PVC -o yaml
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE describe pvc LAB_PVC
```

`LAB_CONTEXT`, `LAB_NAMESPACE` và `LAB_PVC` đều là placeholders. Nếu PVC đang `Pending`, cần giải quyết provision/binding trước khi coi nó là một PVC Bound bình thường để resize. Lưu `PVC.spec.volumeName` và đọc **đúng PV đang bind**:

```bash
kubectl --context LAB_CONTEXT get pv LAB_PV -o yaml
```

Đối chiếu `PV.spec.csi.driver` nếu là CSI, `PV.spec.capacity.storage`, `spec.storageClassName`, `spec.volumeMode`, `spec.persistentVolumeReclaimPolicy`, `spec.nodeAffinity` và thông tin khác liên quan.

### 3.2. StorageClass phải cho phép mở rộng

Ví dụ trích đoạn StorageClass:

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: lab-expandable
provisioner: csi.example.invalid
allowVolumeExpansion: true
reclaimPolicy: Delete
volumeBindingMode: WaitForFirstConsumer
```

**Đây chỉ là ví dụ để đọc, không được áp dụng nguyên trạng** vì `csi.example.invalid` là provisioner giả. Trong cluster thật, StorageClass phải được provisioner tương ứng phục vụ.

| Trường StorageClass | Ý nghĩa đối với expansion |
| --- | --- |
| `provisioner` | Xác định driver/provisioner cấp volume; **phải hỗ trợ resize thực tế** |
| `allowVolumeExpansion: true` | Cho phép PVC yêu cầu dung lượng lớn hơn theo quy trình expansion |
| `reclaimPolicy: Delete/Retain` | Ảnh hưởng cleanup sau khi PVC bị xóa; không quyết định driver có resize được hay không |
| `volumeBindingMode` | Quan trọng ở **bước binding/provisioning**, đặc biệt storage topology; không thay thế support expansion |
| `parameters` | Tùy driver, có thể quy định loại disk, filesystem, encryption, pool hoặc điều kiện cụ thể |

Kiểm tra:

```bash
kubectl --context LAB_CONTEXT get storageclasses -o wide
kubectl --context LAB_CONTEXT get storageclass LAB_STORAGECLASS -o yaml
```

Nếu `allowVolumeExpansion` là `false` hoặc không được bật trong StorageClass, yêu cầu resize thường bị API/admission từ chối. **Không tự bật cờ trên StorageClass dùng chung** chỉ để sửa một PVC nếu chưa xác minh driver/backend hỗ trợ và chưa được nhóm platform/storage phê duyệt. Cờ này **cho phép gửi yêu cầu**, không làm driver không hỗ trợ trở thành hỗ trợ.

### 3.3. Bốn điều kiện tối thiểu cần đạt

Trước khi tăng `requests.storage`, nên xác nhận:

1. PVC thực sự **`Bound` với PV mong đợi**.
2. StorageClass liên kết với PVC có **`allowVolumeExpansion: true`**.
3. Driver/provisioner/backend **hỗ trợ tăng dung lượng cho volume này** và có capacity, quota, permission phù hợp.
4. Nếu PVC dùng filesystem, **filesystem và node resize workflow được driver/OS hỗ trợ** trong điều kiện Pod đang sử dụng.

Khi một trong bốn điều kiện chưa rõ, dừng thay đổi production để xác minh. Mở rộng thường là thao tác một chiều và có thể làm tăng chi phí hạ tầng.

## 4. Driver CSI: controller expansion và node expansion khác nhau

### 4.1. Hai loại khả năng

CSI có cơ chế cho plugin báo các capability liên quan đến mở rộng volume. Với những volume cần cả hai bước, controller/backend và node filesystem phải phối hợp:

- **Controller-side expansion** thường được CSI external-resizer yêu cầu thông qua `ControllerExpandVolume` (khi driver công bố và sử dụng cơ chế đó). Driver làm việc với storage backend để tăng dung lượng volume.
- **Node-side expansion** dùng `NodeExpandVolume` khi cần tăng filesystem hoặc điều chỉnh volume ở node, tùy capability và loại volume. Kubelet phối hợp để node nhận kích thước mới.

```mermaid
sequenceDiagram
    participant U as Người vận hành/GitOps
    participant API as Kubernetes API
    participant R as CSI external-resizer
    participant D as CSI driver/backend
    participant N as Kubelet + CSI node
    participant P as Pod filesystem
    U->>API: Tăng PVC requests.storage
    API-->>R: PVC có request lớn hơn dung lượng hiện có
    R->>D: ControllerExpandVolume nếu áp dụng
    D-->>R: Backend volume expanded
    R-->>API: Cập nhật trạng thái theo cơ chế controller
    API-->>N: Node cần hoàn tất expansion
    N->>D: NodeExpandVolume nếu cần/hỗ trợ
    N->>P: Filesystem nhận dung lượng mới
    N-->>API: Hoàn tất node resize/status
```

Trong một số CSI implementation, controller-side resize hoặc node-side resize có thể được xử lý khác hoặc không cần ở đúng dạng sơ đồ. **Tài liệu driver và kết quả kiểm chứng trên cluster** là nguồn quyết định, không phải chỉ tên StorageClass.

### 4.2. Có CSI driver chưa chắc đã resize được

Một CSI driver có thể hỗ trợ tạo/mount volume nhưng:

- Không công bố capability mở rộng.
- Chỉ cho phép expansion với một số disk type, filesystem hoặc storage pool.
- Yêu cầu driver/node plugin phiên bản đủ mới.
- Không cho mở rộng volume đang in-use/attached theo cách workflow yêu cầu.
- Bị cloud quota, backend quota, IOPS/capacity limit, topology hoặc quyền của controller từ chối.
- Gặp lỗi external-resizer hoặc CSI node plugin trên một số node.

`CSIDriver` và `CSINode` là những resource hữu ích để xem driver được đăng ký, nhưng **không phải mọi CSI expansion capability đều thể hiện đầy đủ qua một trường `CSIDriver.spec` dễ đọc**. Kiểm tra tài liệu nhà cung cấp và trạng thái thực tế; đừng suy “có `CSIDriver` nên mở rộng được”.

```bash
kubectl --context LAB_CONTEXT get csidrivers
kubectl --context LAB_CONTEXT get csinodes
kubectl --context LAB_CONTEXT get csidriver LAB_DRIVER -o yaml
```

Tên `LAB_DRIVER` phải là tên driver thật. Việc đọc log của CSI controller/node plugin thường cần quyền cluster và có thể chứa metadata hạ tầng; chỉ dùng theo runbook của platform team, không mở quyền admin toàn cluster chỉ để chẩn đoán một PVC.

### 4.3. Mở rộng volume và khả năng thay đổi filesystem

Một backend có thể báo đã tăng block device, nhưng filesystem chưa được mở rộng. Đây là lý do:

- PVC request có thể tăng trước khi capacity/status hoàn tất.
- PV có thể ghi nhận dung lượng mới trong khi Pod chưa nhìn thấy dung lượng ở filesystem.
- Condition/Events có thể cho thấy **node filesystem resize còn pending**.
- `df -h /mount` là phép kiểm tra cuối ở góc nhìn ứng dụng.

**Không chạy `resize2fs`, `xfs_growfs`, `parted` hoặc lệnh sửa block device trực tiếp trong Pod production** chỉ vì `df` chưa đổi. Với CSI-managed volume, Kubernetes/driver có trách nhiệm xử lý theo workflow hỗ trợ; tự thao tác có thể phá filesystem hoặc xung đột với controller.

## 5. Điều kiện của filesystem: ext4, XFS, ext3 và Raw Block

### 5.1. PVC kiểu Filesystem

Khi `PVC.spec.volumeMode` là `Filesystem` (thường là mặc định), volume được mount thành một filesystem để ứng dụng thao tác qua path, ví dụ `/data`. Kubernetes có hỗ trợ cơ chế filesystem resize với các filesystem phổ biến như **ext3, ext4 và XFS**, nhưng khả năng thành công còn phụ thuộc:

- CSI driver có hỗ trợ expansion cho volume cụ thể không.
- Kernel và công cụ filesystem trên node có hỗ trợ mở rộng không.
- Driver triển khai node expansion đầy đủ không.
- Filesystem có đang được mount tại điểm/khoảnh khắc mà workflow hỗ trợ không.
- Loại volume/partition layout có được driver quản lý đúng không.

**Không hiểu “XFS/ext4 hỗ trợ” là mọi disk có XFS/ext4 đều mở rộng online trên mọi CSI driver.** Nhiều điều kiện nằm dưới tầng filesystem.

### 5.2. Online expansion và offline/remount

**Online expansion** nghĩa là Pod đang sử dụng volume vẫn có thể tiếp tục chạy khi workflow hỗ trợ mở rộng volume và filesystem **trong lúc mount**. Đây thường là hành vi mong muốn vì tránh gián đoạn workload, nhưng cần driver, filesystem và phiên bản Kubernetes/CSI tương thích.

Nếu workflow không hỗ trợ mở rộng filesystem online, một số trường hợp cần **volume được unmount/remount**, Pod restart/recreate hoặc hành động bảo trì khác theo hướng dẫn driver. Khi Node filesystem resize đang pending:

1. Đọc Events và condition trước.
2. Kiểm tra driver có hỗ trợ online node resize không.
3. Xác nhận application đã backup/snapshot và có replica/quorum/PDB cần thiết.
4. Nếu cần tạo lại Pod, thực hiện theo controller và runbook (Deployment/StatefulSet), không xóa PVC.
5. Sau khi Pod mount lại, kiểm tra `df -h` tại path sử dụng.

**Restart container trong cùng Pod không chắc tạo ra một chu kỳ unmount/remount phù hợp.** Nếu runbook yêu cầu Pod recreation, cần phân biệt rõ với container restart; không cưỡng ép restart ứng dụng stateful khi chưa có phương án an toàn.

### 5.3. Xem filesystem từ Pod

Khi image có công cụ tương ứng:

```bash
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE \
  exec pod/LAB_POD -c LAB_CONTAINER -- df -h /data
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE \
  exec pod/LAB_POD -c LAB_CONTAINER -- mount
```

Lệnh `df` thường cho thấy dung lượng filesystem hữu dụng. `mount` có thể cho biết filesystem type và thiết bị mount, nhưng BusyBox và image distroless có thể thiếu hoặc giới hạn công cụ. Không cài package hoặc cấp privileged trong container production chỉ để chạy `df`; có thể dùng một quy trình debug đã được phê duyệt.

Đừng nhầm số `Used` của `df` với **kích thước block device** hoặc PVC request. Filesystem metadata, reserved space, quota ứng dụng và các mount layer có thể làm con số khác nhau.

### 5.4. Raw Block khác filesystem

PVC có:

```yaml
spec:
  volumeMode: Block
```

được ứng dụng sử dụng như **raw block device** thông qua `volumeDevices` thay vì mount filesystem thông thường. Nếu driver hỗ trợ mở rộng block volume, Kubernetes có thể tăng dung lượng device, nhưng **không có filesystem Kubernetes tự grow ở mount path `/data` như với Filesystem mode**.

Ví dụ trích đoạn Pod spec:

```yaml
containers:
  - name: database
    image: example.invalid/database:demo
    volumeDevices:
      - name: raw-data
        devicePath: /dev/data
volumes:
  - name: raw-data
    persistentVolumeClaim:
      claimName: raw-pvc
```

Đây là ví dụ chỉ để đọc, **không áp dụng trực tiếp**. Ứng dụng hoặc tầng quản lý raw device/partition/filesystem của nó phải hiểu việc capacity thay đổi và cần thao tác riêng nếu có. Không chạy `df -h /dev/data` rồi coi đó là kiểm chứng filesystem resize.

## 6. Quy trình chuẩn: mở rộng PVC đang Bound chỉ theo một chiều tăng

### 6.1. Preflight bắt buộc trước khi sửa

Với workload thực, ghi lại:

- Cluster context, namespace, tên/UID PVC, Pod đang dùng PVC, controller workload và môi trường.
- PVC đang `Bound`, `spec.volumeName` trỏ đúng PV.
- StorageClass liên kết có `allowVolumeExpansion: true`.
- Driver và backend hỗ trợ kích thước mới, volume mode/filesystem, online expansion hoặc cơ chế bảo trì tương ứng.
- Đã xác nhận nhu cầu tăng, **kích thước tối thiểu/tối đa, quota, giới hạn billing** và không xung đột với policy.
- Có backup/snapshot đáng tin cậy và kế hoạch restore nếu dữ liệu quan trọng.
- Đã dự kiến cách đo thành công từ ứng dụng: `df`, read/write, metrics và latency.

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get pvc LAB_PVC -o wide
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get pvc LAB_PVC -o yaml
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE describe pvc LAB_PVC
kubectl --context LAB_CONTEXT get storageclass LAB_STORAGECLASS -o yaml
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get pods -o wide
```

Không chạy mở rộng chỉ dựa trên `df` của một container nếu không biết nó mount **PVC nào**. Trong Pod có nhiều volume, `/data` có thể là `emptyDir`, `subPath`, hostPath hoặc mount khác. Đối chiếu `Pod.spec.volumes[]` và `volumeMounts[]`.

### 6.2. Thay requested size trong PVC

Ví dụ PVC đã Bound:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: app-data
  namespace: app
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: approved-expandable
  resources:
    requests:
      storage: 10Gi
```

Muốn mở rộng lên 20 GiB, thay **duy nhất giá trị mong muốn**:

```yaml
spec:
  resources:
    requests:
      storage: 20Gi
```

Đây là **đoạn cấu hình thay đổi**, không phải một resource thứ hai. Trên môi trường do GitOps/Helm quản lý, sửa manifest hoặc nguồn tạo PVC theo quy trình; đừng chỉ patch live cluster vì reconciliation có thể ghi đè hoặc gây drift.

Trong **lab được phê duyệt**, có thể patch riêng trường request:

```bash
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE \
  patch pvc LAB_PVC --type=merge \
  -p '{"spec":{"resources":{"requests":{"storage":"20Gi"}}}}'
```

Lệnh mang placeholders, **không thực thi nguyên trạng**. Không patch `PV.spec.capacity.storage` để “đồng bộ” bằng tay: thao tác chỉnh PV capacity có thể khiến controller cho rằng volume đã đạt kích thước mong muốn và **ngăn workflow resize tự động**.

### 6.3. PVC không hỗ trợ giảm dung lượng như tăng

Thông thường `requests.storage` của PVC **chỉ được tăng**, không được giảm xuống dưới dung lượng đã cấp. Một số cơ chế recovery trên phiên bản Kubernetes/driver nhất định có thể cho điều chỉnh **yêu cầu sau một lần expansion thất bại** trong giới hạn cho phép; đây **không phải khả năng shrink một filesystem/PV đã tăng thành công**.

Nếu nhập nhầm 200 GiB thay vì 20 GiB, đừng mong patch ngược về 20 GiB sẽ thu nhỏ volume an toàn. Cần đánh giá trạng thái request/backend, quy trình recovery được phiên bản và driver hỗ trợ; nếu đã cấp dung lượng lớn, phương án thường là **tạo PVC mới đúng kích thước, copy/restore dữ liệu, kiểm chứng rồi chuyển ứng dụng**. Phải xem chi phí và rủi ro dữ liệu trước khi xóa PVC cũ.

### 6.4. Theo dõi từng lớp sau khi patch

```bash
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get pvc LAB_PVC -w
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE describe pvc LAB_PVC
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get pvc LAB_PVC -o yaml
kubectl --context LAB_CONTEXT get pv LAB_PV -o yaml
```

Nhấn `Ctrl+C` để dừng `watch`. Trên những phiên bản Kubernetes phù hợp, có thể thấy trạng thái mở rộng trong `status.conditions`, `status.allocatedResources` hoặc `status.allocatedResourceStatuses`; không bắt buộc mọi cluster sẽ có mọi trường.

Điểm kiểm tra cuối vẫn là **filesystem bên trong ứng dụng**, cùng hoạt động read/write và metrics thực tế. Dung lượng PVC trạng thái `Bound` hoặc PV lớn hơn không tự xác nhận filesystem ở mount path đã tăng.

## 7. Trạng thái PVC: `FileSystemResizePending` và các tín hiệu khác

### 7.1. Điều kiện và Events nói gì?

Khi mở rộng filesystem chưa hoàn tất, một số cluster/driver có thể hiển thị condition như `FileSystemResizePending` với thông điệp cho biết đang chờ mount hoặc node-side filesystem resize. Các Kubernetes version mới có thể công bố trạng thái tiến độ chi tiết hơn qua những trường status liên quan.

| Quan sát | Diễn giải cần xem xét | Bước tiếp theo |
| --- | --- | --- |
| Patch request bị từ chối ngay | StorageClass không cho phép, PVC chưa phù hợp, quota hoặc admission | Đọc lỗi API, StorageClass và policy, chưa đụng PV |
| PVC spec request mới, status capacity cũ | Mở rộng đang xử lý hoặc chưa được controller/node hoàn tất | Xem `describe pvc`, Events, provisioner/resizer |
| `ExternalExpanding`/`Resizing` trong Events | Controller/external resizer đang xử lý volume | Đợi hội tụ có giám sát, xem driver backend nếu quá lâu |
| `FileSystemResizePending` | Backend volume có thể đã tăng nhưng filesystem/node step còn chờ | Kiểm tra Pod đang mount, kubelet/CSI node, driver online resize |
| PVC status capacity đã tăng nhưng `df` vẫn cũ | Mount khác, resize node chưa hoàn tất, FS cache/measurement hoặc driver behavior | Đối chiếu mount path, Events và tài liệu driver |
| `ControllerResizeInProgress`/`NodeResizePending` nếu hiện | Chỉ báo tiến độ của một số API/version | Đọc condition/resource status và `observedGeneration` nếu có |
| `ControllerResizeFailed`/`NodeResizeFailed` nếu hiện | Stage tương ứng đã gặp lỗi | Đọc reason/message, storage backend và node plugin |
| PVC Bound, filesystem lớn hơn và Pod ghi được | Expansion có thể đã hoàn tất từ góc nhìn ứng dụng | Xác nhận size, metrics, dữ liệu và update source-of-truth |

Các tên reason/event/status có thể khác theo phiên bản Kubernetes và CSI implementation. **Không phụ thuộc vào duy nhất một chuỗi message** để kết luận, mà đối chiếu request, capacity, PV, Pod và filesystem.

### 7.2. Phân biệt mở rộng volume với chờ filesystem

Hai câu hỏi khác nhau:

1. **Backend disk/network volume đã tăng chưa?** Thường điều tra phía controller CSI/external-resizer, PV/backend metadata.
2. **Node và filesystem đã sử dụng dung lượng mới chưa?** Thường điều tra phía kubelet/CSI node plugin, mount và `df` trong Pod.

Một PVC có `FileSystemResizePending` thường cho biết hướng điều tra đã chuyển sang **node/mount/filesystem**, chứ không nên lặp đi lặp lại `kubectl patch pvc` với cùng hoặc kích thước lớn hơn để mong “đẩy” quá trình.

### 7.3. Khi nào cần làm mới Pod?

Với driver hỗ trợ **in-use expansion**, thao tác thường có thể xảy ra khi Pod vẫn chạy. Nếu storage workflow cần remount hoặc Pod recreation, hãy thực hiện theo tài liệu driver và yêu cầu ứng dụng. 

- Với Deployment, đánh giá replicas, Service readiness, PodDisruptionBudget, strategy và storage attachment trước khi tạo Pod mới.
- Với StatefulSet, phải bảo vệ dữ liệu của từng ordinal, kiểm tra replication/quorum/fencing và PVC tương ứng trước khi thao tác.
- Với một database đơn, cần backup nhất quán và cửa sổ bảo trì nếu resize yêu cầu unmount.
- **Không xóa PVC để “tạo lại cho nhanh”**: xóa có thể khiến PV bị reclaim và dữ liệu biến mất.

Khi gặp lỗi cần thao tác ở node, chuyển cho nhóm quản trị storage/Kubernetes có quyền và runbook, không tự chèn privileged debug Pod vào node production.

## 8. Chi phí, quota, snapshot và bài toán ứng dụng stateful

### 8.1. Request mới có thể vượt quota dù storage backend còn trống

ResourceQuota của namespace có thể giới hạn tổng `requests.storage` hoặc số lượng PVC theo StorageClass. Một yêu cầu tăng 10Gi → 20Gi sẽ tiêu thụ thêm phần quota theo chính sách namespace, và có thể bị từ chối trước khi driver được gọi.

```bash
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get resourcequotas
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE describe resourcequota LAB_QUOTA
```

Nếu không có ResourceQuota, `get resourcequotas` có thể trả `No resources found`. Đừng tạo/xóa quota chỉ để PVC được resize; cần đánh giá giới hạn lưu trữ và chi phí được phân bổ.

### 8.2. StorageClass có thể provision cloud disk tính phí

Với backend cloud, tăng dung lượng thường có các tác động:

- Tăng dung lượng được tính phí, kể cả khi filesystem mới chỉ dùng ít dữ liệu.
- Có thể làm thay đổi hiệu năng/tier, IOPS hoặc throughput theo chính sách nhà cung cấp.
- Backend có thể có giới hạn tần suất resize, kích thước bước nhảy hoặc quy trình hoàn tất bất đồng bộ.
- Snapshot/backup có thể tăng dung lượng/chi phí theo vòng đời thay đổi.
- Một số storage network/file share tính phí theo cách khác block volume; không dựa vào một mô hình billing chung.

**Không dựa vào việc xóa Pod để hoàn tác chi phí** của PVC/PV persistent. PVC thường có vòng đời độc lập với Pod; xóa PVC lại tiềm ẩn nguy cơ xóa dữ liệu theo reclaim policy.

### 8.3. Backup và CSI VolumeSnapshot

Trước khi mở rộng dữ liệu quan trọng, cần có **bản sao có thể khôi phục**, không chỉ thông báo rằng hệ thống backup “đang bật”. Nếu cluster có snapshot controller, VolumeSnapshot CRDs và CSI driver hỗ trợ snapshot, có thể sử dụng **VolumeSnapshot** theo chính sách tổ chức. Nhưng:

- Không phải mọi StorageClass/CSI driver đều có snapshot.
- Snapshot ở tầng block/storage không tự bảo đảm **application-consistent** cho database đang ghi.
- Một số workload cần flush/quiesce hoặc backup logic từ ứng dụng để bảo đảm restore được.
- Snapshot có thể bị giữ lâu và phát sinh chi phí; cần retention và xác minh restore.

Lab bên dưới dùng dữ liệu giả, không buộc tạo VolumeSnapshot. Trong production, yêu cầu backup/snapshot/restore phải được xử lý trước change, không phải khi đã xảy ra sự cố.

### 8.4. StatefulSet và `volumeClaimTemplates`

StatefulSet thường dùng `volumeClaimTemplates` để tạo PVC cho từng ordinal. Khi cần tăng dung lượng cho nhiều replica:

1. Xác định từng PVC thực tế và PV tương ứng; không dựa chỉ vào tên template.
2. Xem StorageClass/driver/quota và mức độ busy của từng volume.
3. Lập kế hoạch mở rộng theo thứ tự có kiểm soát, đủ quorum và phục hồi khi một replica bị lỗi.
4. Theo dõi resize của **từng PVC** và filesystem trong từng Pod.
5. Đảm bảo declarative workflow không trở lại giá trị cũ hoặc cố thay trường immutable của StatefulSet.

**Đừng cho rằng sửa `StatefulSet.spec.volumeClaimTemplates[].resources.requests.storage` được API chấp nhận và tự mở rộng mọi PVC hiện hữu.** Nhiều trường của StatefulSet spec bị giới hạn cập nhật, và việc thay template có thể bị từ chối. Thực hành phải theo controller/GitOps runbook phù hợp (thường xử lý PVC hiện hữu riêng và quản lý template/manifest lâu dài theo phương án được hỗ trợ).

### 8.5. Các tình huống cần thiết kế khác thay vì chỉ tăng PVC

Nếu ứng dụng ghi không giới hạn, tăng PVC một lần **chỉ dời thời điểm hết dung lượng**, không sửa retention, compaction hoặc giới hạn tăng trưởng. Trước change, đánh giá:

- Có log, cache hoặc file tạm đang bị giữ quá lâu không?
- Có thể bật retention, nén, archiving hoặc chuyển object storage không?
- Filesystem gần đầy vì inode chứ không phải block bytes? `df -i` có thể hữu ích khi image hỗ trợ.
- Workload có dùng PVC đúng chỗ hay dữ liệu nằm trên container writable layer/`emptyDir`?
- Metrics cảnh báo nên dựa vào tốc độ tăng, dung lượng trống và thời gian tới full, không chỉ ngưỡng 80%.

## 9. Lab: mở rộng PVC từ 1Gi lên 2Gi trong cluster thử nghiệm

### 9.1. Điều kiện an toàn và giới hạn

**Lab có thể tạo một PV/backing disk thật và làm tăng kích thước được cấp.** Chỉ chạy trên **kind/minikube hoặc cluster lab được phép**, với một StorageClass đã xác nhận:

1. `allowVolumeExpansion: true`.
2. Provisioner/CSI driver **thật sự hỗ trợ expansion** cho volume filesystem trên node lab.
3. Storage backend có thể tạo PVC 1Gi và tăng lên 2Gi, quota/chi phí chấp nhận được.
4. `reclaimPolicy` và cleanup đã rõ; ưu tiên class scratch dùng `Delete` ở môi trường lab.
5. Có thể tạo Namespace, PVC và Pod trong scope được cấp quyền; không cần sửa CSI controller hoặc node.

**Nếu không có StorageClass phù hợp thì dừng ở phần đọc YAML/runbook**. Không tạo StorageClass dùng provisioner giả; không sửa StorageClass mặc định toàn cluster chỉ để hoàn thành lab. Trên cloud, dù ghi 1Gi/2Gi trong manifest, backend có thể có mức cấp phát/billing tối thiểu lớn hơn.

Các lệnh dùng placeholders `LAB_CONTEXT` và `LAB_STORAGECLASS`, cần thay bằng giá trị thật đã xác minh.

### 9.2. Preflight: đúng cluster, namespace chưa được dùng, StorageClass được duyệt

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get nodes -o wide
kubectl --context LAB_CONTEXT get storageclasses -o wide
kubectl --context LAB_CONTEXT get storageclass LAB_STORAGECLASS -o yaml
kubectl --context LAB_CONTEXT get namespace pvc-resize-lab
```

`NotFound` ở namespace là bình thường nếu chưa tạo. Nếu `pvc-resize-lab` đã có tài nguyên của người khác, **không áp dụng đè**, chọn namespace khác rồi thay nhất quán mọi manifest/lệnh. Ghi lại StorageClass `provisioner`, `allowVolumeExpansion`, `reclaimPolicy`, `volumeBindingMode` và các tham số có thể làm phát sinh phí.

Không cần đọc dữ liệu các namespace khác để thực hiện lab; chỉ sử dụng quyền kiểm tra hạ tầng được cấp.

### 9.3. Manifest hoàn chỉnh: Namespace, PVC và Pod có mount filesystem

Lưu thành `pvc-resize-demo.yaml`, thay `REPLACE_WITH_LAB_STORAGECLASS` bằng class đã kiểm tra **trước khi apply**:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: pvc-resize-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: scratch-rwo
  namespace: pvc-resize-lab
  labels:
    app: pvc-resize-demo
spec:
  accessModes:
    - ReadWriteOnce
  volumeMode: Filesystem
  storageClassName: REPLACE_WITH_LAB_STORAGECLASS
  resources:
    requests:
      storage: 1Gi
---
apiVersion: v1
kind: Pod
metadata:
  name: pvc-grow-lab
  namespace: pvc-resize-lab
  labels:
    app: pvc-resize-demo
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 2000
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
          printf 'pvc-resize-lab marker\n' > /data/marker.txt
          echo 'writer-ready'
          exec sleep 36000
      volumeMounts:
        - name: data
          mountPath: /data
      readinessProbe:
        exec:
          command: ["/bin/sh", "-c", "test -s /data/marker.txt"]
        periodSeconds: 3
        timeoutSeconds: 2
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: scratch-rwo
```

**Giải thích:**

- PVC `scratch-rwo` ban đầu request **1Gi**, `volumeMode: Filesystem` và `ReadWriteOnce`. Đây là PVC bình thường có vòng đời **độc lập với Pod**, không phải generic ephemeral volume.
- Pod `pvc-grow-lab` mount PVC vào `/data`, ghi file `marker.txt` để xác nhận dữ liệu trước/sau resize vẫn đọc được.
- `readOnlyRootFilesystem: true` áp dụng cho root filesystem của container; PVC tại `/data` vẫn có thể ghi nếu permissions/driver hỗ trợ.
- `fsGroup: 2000` là yêu cầu quyền nhóm cho volume filesystem; **không bảo đảm tất cả CSI driver hỗ trợ**. Nếu mount/permission fail, xem driver docs, không bật privileged.
- Pod sử dụng UID non-root, seccomp RuntimeDefault, capabilities drop ALL, không mount ServiceAccount token và có requests/limits nhỏ.
- Không cấu hình `hostPath`, `hostNetwork`, Service/Ingress hoặc Secret; lab không công bố dữ liệu ra ngoài cluster.

Nếu StorageClass chỉ cấp raw block/không phù hợp Filesystem hoặc bị policy StorageClass hạn chế, manifest có thể không provision được. Đây là **điều kiện phải xác minh trước**, không được khắc phục bằng cách sửa backend production.

### 9.4. Tạo tài nguyên, đợi PVC Bound và Pod Ready

```bash
kubectl --context LAB_CONTEXT apply -f pvc-resize-demo.yaml
kubectl --context LAB_CONTEXT -n pvc-resize-lab get pvc scratch-rwo -o wide
kubectl --context LAB_CONTEXT -n pvc-resize-lab get pod pvc-grow-lab -o wide
kubectl --context LAB_CONTEXT -n pvc-resize-lab \
  wait --for=condition=Ready pod/pvc-grow-lab --timeout=180s
```

Nếu StorageClass dùng `WaitForFirstConsumer`, PVC có thể `Pending` trong giai đoạn Pod chưa được scheduler gán node; không tự coi đó là lỗi. Nếu timeout, đọc:

```bash
kubectl --context LAB_CONTEXT -n pvc-resize-lab describe pvc scratch-rwo
kubectl --context LAB_CONTEXT -n pvc-resize-lab describe pod pvc-grow-lab
kubectl --context LAB_CONTEXT -n pvc-resize-lab get events \
  --sort-by=.metadata.creationTimestamp
```

**Chỉ tiếp tục mở rộng khi PVC đã Bound và Pod đã mount đúng volume.** Nếu backend chưa cấp được 1Gi, hãy giải quyết provisioning thay vì tăng request 2Gi ngay.

### 9.5. Ghi lại mốc dung lượng trước resize

```bash
kubectl --context LAB_CONTEXT -n pvc-resize-lab \
  get pvc scratch-rwo -o yaml
kubectl --context LAB_CONTEXT -n pvc-resize-lab \
  exec pod/pvc-grow-lab -c writer -- df -h /data
kubectl --context LAB_CONTEXT -n pvc-resize-lab \
  exec pod/pvc-grow-lab -c writer -- cat /data/marker.txt
kubectl --context LAB_CONTEXT -n pvc-resize-lab \
  exec pod/pvc-grow-lab -c writer -- sh -c 'echo before-resize >> /data/marker.txt'
```

Quan sát một PVC `Bound` với request/capacity khoảng 1Gi và filesystem nhìn thấy ở `/data`. Lưu tên PV từ `PVC.spec.volumeName`:

```bash
kubectl --context LAB_CONTEXT -n pvc-resize-lab \
  get pvc scratch-rwo -o jsonpath='{.spec.volumeName}{"\n"}'
```

Thay `LAB_PV` bằng tên PV thực rồi đọc:

```bash
kubectl --context LAB_CONTEXT get pv LAB_PV -o yaml
```

Kiểm tra `reclaimPolicy`, capacity, class và CSI driver. **Không ghi sửa PV** trong lab; mở rộng sẽ được thực hiện từ PVC.

### 9.6. Yêu cầu tăng từ 1Gi lên 2Gi

Chỉ trên **PVC của lab**:

```bash
kubectl --context LAB_CONTEXT -n pvc-resize-lab \
  patch pvc scratch-rwo --type=merge \
  -p '{"spec":{"resources":{"requests":{"storage":"2Gi"}}}}'
```

Đây là thao tác tăng requested size. Nó **không yêu cầu thay Pod, xóa PVC hay thay PV**. Trên production, cập nhật tương ứng trong GitOps/Helm/manifest thay vì chỉ patch live. Có thể giữ một bản manifest lab mới với `storage: 2Gi` để phản ánh trạng thái mong muốn, nhưng chỉ tập trung đúng PVC đã tạo.

Nếu API từ chối lệnh, **không cố sửa StorageClass/CSI controller** để cưỡng ép; đọc lỗi trả về, điều kiện `allowVolumeExpansion` và quota theo runbook.

### 9.7. Quan sát request, PVC capacity và filesystem trong Pod

```bash
kubectl --context LAB_CONTEXT -n pvc-resize-lab \
  get pvc scratch-rwo -o jsonpath='{.spec.resources.requests.storage}{" -> "}{.status.capacity.storage}{"\n"}'
kubectl --context LAB_CONTEXT -n pvc-resize-lab \
  describe pvc scratch-rwo
kubectl --context LAB_CONTEXT -n pvc-resize-lab \
  get pvc scratch-rwo -o yaml
kubectl --context LAB_CONTEXT -n pvc-resize-lab \
  exec pod/pvc-grow-lab -c writer -- df -h /data
```

Kết quả mong đợi **sau khi mọi bước hội tụ**:

```text
PVC.spec.requests.storage:   2Gi
PVC.status.capacity.storage: 2Gi
Filesystem /data:           lớn hơn so với trước (xấp xỉ 2 GiB, trừ overhead)
```

Các giá trị là ví dụ minh họa, không phải câu lệnh output cố định. Khi đang resize, request có thể là `2Gi` nhưng capacity hoặc `df` vẫn cũ. Đợi và kiểm tra Events/conditions; nếu chờ kéo dài, chuyển sang runbook mục 10. Không liên tục tăng `storage` lên 3Gi/4Gi để “đẩy” lỗi.

Đối chiếu file sau mở rộng:

```bash
kubectl --context LAB_CONTEXT -n pvc-resize-lab \
  exec pod/pvc-grow-lab -c writer -- cat /data/marker.txt
kubectl --context LAB_CONTEXT -n pvc-resize-lab \
  exec pod/pvc-grow-lab -c writer -- sh -c 'echo after-resize >> /data/marker.txt'
kubectl --context LAB_CONTEXT -n pvc-resize-lab \
  exec pod/pvc-grow-lab -c writer -- cat /data/marker.txt
```

Nếu driver/filesystem hỗ trợ online resize, Pod có thể tiếp tục chạy suốt quá trình. Nếu status cho biết node resize còn pending và driver yêu cầu remount, **dừng ở bước quan sát**, đọc tài liệu driver và chỉ thực hiện kế hoạch Pod recreation an toàn được môi trường lab phê duyệt; không force delete PVC.

### 9.8. Cleanup: xóa Pod và PVC, kiểm tra backing volume

**Không phải bài thử “shrink về 1Gi”.** Sau khi mở rộng, PVC vẫn có request 2Gi. Để dọn lab, chỉ xóa những tài nguyên do bạn tạo và không chứa dữ liệu có giá trị:

```bash
kubectl --context LAB_CONTEXT -n pvc-resize-lab \
  delete pod pvc-grow-lab --wait=true
kubectl --context LAB_CONTEXT -n pvc-resize-lab \
  delete pvc scratch-rwo --wait=true
kubectl --context LAB_CONTEXT get pv
```

Theo dõi PV/backing disk theo `persistentVolumeReclaimPolicy`:

- `Delete`: controller/provisioner thường xóa PV và storage backend sau khi PVC bị xóa, nhưng có thể có độ trễ hoặc lỗi.
- `Retain`: PV và backing volume **có thể vẫn còn** và phải được xử lý bởi người quản trị storage theo quy trình.

Không cưỡng ép xóa finalizer, xóa PV thủ công hoặc xóa cloud disk khi chưa xác định chính xác resource/owner. Nếu namespace do bạn tạo riêng và không có tài nguyên khác:

```bash
kubectl --context LAB_CONTEXT get namespace pvc-resize-lab
kubectl --context LAB_CONTEXT -n pvc-resize-lab get pods,pvc
kubectl --context LAB_CONTEXT delete namespace pvc-resize-lab --wait=false
kubectl --context LAB_CONTEXT \
  wait --for=delete namespace/pvc-resize-lab --timeout=180s
```

Nếu namespace dùng chung, **không xóa namespace**; chỉ dọn PVC/Pod thuộc lab và xác minh owner. Việc namespace biến mất **không bảo đảm** PV với `Retain` hoặc snapshot/cloud disk đã được dọn; kiểm tra backend theo phạm vi quyền của bạn.

## 10. Runbook khi PVC resize bị lỗi hoặc chưa hiển thị dung lượng mới

### 10.1. Bộ lệnh thu thập bằng chứng ít tác động

Thay placeholders cho cluster và workload được phép kiểm tra:

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get pvc LAB_PVC -o wide
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE describe pvc LAB_PVC
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get pvc LAB_PVC -o yaml
kubectl --context LAB_CONTEXT get pv LAB_PV -o yaml
kubectl --context LAB_CONTEXT get storageclass LAB_STORAGECLASS -o yaml
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get resourcequotas
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get events \
  --sort-by=.metadata.creationTimestamp
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE describe pod LAB_POD
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE exec pod/LAB_POD \
  -c LAB_CONTAINER -- df -h /data
```

Không in dữ liệu ứng dụng/Secret ra logs public. PVC/PV YAML có thể chứa tên backend, zone, volumeHandle hoặc thông tin topology nội bộ; cần tuân thủ quy trình chia sẻ dữ liệu của tổ chức.

### 10.2. Bảng phân loại triệu chứng

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý an toàn |
| --- | --- | --- |
| API từ chối tăng request | `allowVolumeExpansion` chưa bật, loại PVC không hỗ trợ hoặc admission/quota | Đọc lỗi, StorageClass/quota; liên hệ platform team |
| PVC chưa Bound | Chưa provision/bind được PV, StorageClass/topology/capacity lỗi | Giải quyết binding trước; không tự patch PV capacity |
| `ExternalExpanding`/`Resizing` tồn tại lâu | External-resizer hoặc CSI backend chưa hoàn tất | Events, CSI controller logs, backend health/quota |
| CSI trả `Unimplemented` / không hỗ trợ expansion | Driver không triển khai capability phù hợp | Xác minh driver/version và alternative migration, không giả vờ SC flag là đủ |
| Backend báo capacity/limit không đủ | Storage pool, cloud quota hoặc size limit | Chọn size hợp lệ/plan provisioning mới theo quy trình |
| PVC `FileSystemResizePending` | Node filesystem chưa được mở rộng hoặc chờ mount | Đọc Pod/node/plugin status; xem online vs remount workflow |
| PVC request tăng, `df` trong Pod vẫn cũ | Node resize chưa xong, nhầm mount path hoặc tool/FS khác | Đối chiếu PVC↔Pod volumeMounts, Events, kubelet/CSI node |
| PVC status/PV capacity lớn nhưng Pod ghi báo `ENOSPC` | Filesystem chưa tăng, inode đầy, quota hoặc mount khác | `df -h`, `df -i` nếu có, phân tích FS/quota/driver |
| Pod `ContainerCreating` kèm mount failure | Node plugin/permissions/device attachment, backend lỗi | `describe pod`, CSI node plugin và driver docs |
| PVC resize Pending sau khi tăng quá lớn | Backend từ chối size và hệ thống retry | Xem recovery mechanism hỗ trợ, không giảm nhỏ bằng patch bừa |
| Chỉ một StatefulSet replica không thấy size mới | Volume/zone/Pod mount/node riêng biệt | Xem PVC/Pod ordinal đó, node resize status, quorum |
| Ứng dụng vẫn lỗi dù `df` đã lớn | App quota, inode, retention, filesystem permission hoặc bug | Kiểm tra ứng dụng/logs/metrics, không tăng PVC tiếp ngay |
| Storage bill tăng ngoài dự kiến | Backend tính phí theo dung lượng provisioned/tier | Xác minh requested vs provisioned, billing và quyền quản trị |

### 10.3. Quy trình điều tra theo lớp

**Bước 1 — Admission:** PVC thuộc đúng namespace? PVC Bound? Request thật là bao nhiêu? StorageClass `allowVolumeExpansion` và quota ra sao?

**Bước 2 — Controller:** PVC/PV Events báo gì? External-resizer có xử lý không? Storage backend đã tăng volume chưa? Driver có capability phù hợp không?

**Bước 3 — Node:** PVC đã được mount trên node nào, CSI node plugin và filesystem có hỗ trợ online expansion không? Có `FileSystemResizePending` hoặc node resize failure không?

**Bước 4 — Pod:** `/data` có đúng PVC không? `df`/file read/write có thấy tăng dung lượng chưa? Pod còn Ready và không có lỗi I/O không?

**Bước 5 — Ứng dụng:** Các metrics disk used/free, error `ENOSPC`, latency, database health/quorum và error rate đã bình thường chưa?

**Bước 6 — Cleanup/chi phí:** Request và source-of-truth đã đồng bộ chưa? Có snapshot/PV/backing storage ngoài ý muốn không? Cần cập nhật cảnh báo hoặc capacity planning không?

### 10.4. Các thao tác không nên làm

- **Không chỉnh `PV.spec.capacity.storage` thủ công** để làm số liệu trông giống PVC: có thể chặn/đánh lạc hướng auto expansion.
- **Không xóa PVC đang chứa dữ liệu** chỉ vì controller báo Pending hoặc `FileSystemResizePending`.
- **Không force-remove PVC/PV finalizer** khi chưa xác minh dữ liệu/mount/backend.
- **Không thu nhỏ `requests.storage`** sau khi volume đã tăng thành công rồi coi đó là rollback.
- **Không tự chạy fsck/resize2fs/xfs_growfs/parted** trên production volume đang mounted bởi ứng dụng.
- **Không bật privileged/hostPath hoặc sửa CSI controller toàn cluster** để sửa một lỗi chưa khoanh vùng.
- **Không bỏ qua backup/snapshot và PDB/quorum** trước khi buộc Pod stateful phải recreate.
- **Không sửa StorageClass dùng chung** nhằm bật expansion khi chưa kiểm tra driver, SLA và blast radius.

## 11. Các tình huống thực tế và cách quyết định

### A. PVC Bound 10Gi, class allow expansion true, ext4, CSI hỗ trợ online expansion

**Hướng thực hiện:** backup/đánh giá rủi ro, cập nhật PVC requested size lên 20Gi tại nguồn khai báo, theo dõi Events và status, kiểm tra `df -h` và read/write trong Pod. Nếu resize hoàn tất online, không cần Pod recreation chỉ để thay dung lượng.

**Sai lầm:** chỉnh PV capacity bằng tay hoặc nghĩ cần tạo PVC mới ngay mặc dù driver hỗ trợ workflow chuẩn.

### B. PVC request 20Gi nhưng `FileSystemResizePending`

**Hướng thực hiện:** kiểm tra controller resize đã xong chưa, kubelet/CSI node plugin, filesystem và yêu cầu mount/remount. Đừng liên tục tăng size lần nữa. Nếu driver cần Pod recreation, lên kế hoạch bảo trì an toàn và không xóa PVC.

**Sai lầm:** kết luận Service/DNS hỏng vì ứng dụng vẫn `ENOSPC`; lỗi thực là node filesystem size chưa cập nhật.

### C. StorageClass `allowVolumeExpansion: false`

**Hướng thực hiện:** không patch PVC lặp lại. Tìm hiểu driver/backend có hỗ trợ expansion không. Nếu thật sự không hỗ trợ, có thể cần **PVC mới lớn hơn + sao chép/restore dữ liệu + chuyển workload** theo migration plan. Việc thêm cờ trên StorageClass phải do người có thẩm quyền thực hiện sau review.

**Sai lầm:** tự đổi StorageClass chung, áp đặt giả định tất cả volume sử dụng class đó đều resize được.

### D. PVC tăng từ 100Gi lên 1Ti nhưng backend báo quota exceeded

**Hướng thực hiện:** đánh giá nhu cầu thật và giới hạn storage. Phối hợp với platform/cloud quota, có kế hoạch recovery cho lần resize thất bại; không đoán có thể giảm lại request như một thao tác shrink thông thường.

**Sai lầm:** xóa và tạo lại PVC có dữ liệu, dẫn tới mất PV theo reclaimPolicy `Delete`.

### E. StatefulSet ba replica, mỗi replica có PVC khác nhau

**Hướng thực hiện:** lập inventory theo ordinal và PVC/PV/zone. Thực hiện kế hoạch mở rộng từng claim với quan sát quorum, readiness và Pod filesystem riêng. Phân biệt PVC hiện hữu với `volumeClaimTemplates` không dễ đổi trực tiếp; giữ GitOps template/manifests nhất quán theo quy trình được hỗ trợ.

**Sai lầm:** tăng size trong một file StatefulSet rồi mặc định cả ba PVC thực tế đã tăng.

### F. Raw Block PVC đang dùng bởi database

**Hướng thực hiện:** xác nhận driver hỗ trợ block expansion, ứng dụng có thể nhận kích thước thiết bị mới và quản lý định dạng/partition phù hợp. Không tìm `df -h /data` nếu không có filesystem mount ở path đó.

**Sai lầm:** dùng hướng dẫn tăng filesystem ext4/XFS cho một raw block device rồi cho rằng Kubernetes tự xử lý layout của ứng dụng.

### G. `df` vẫn báo đầy sau khi resize thành công

**Hướng thực hiện:** đối chiếu mount path thật, inode, app quota, hard-coded size limit, dữ liệu/log retention; kiểm tra Pod đang dùng PVC được resize chứ không phải `emptyDir` hay volume khác.

**Sai lầm:** tăng PVC thêm lần nữa khi dung lượng mới đã có nhưng lỗi đến từ inode hoặc ứng dụng tự áp quota.

## 12. Câu hỏi tự kiểm tra

1. **Để yêu cầu mở rộng PVC, cần sửa field nào?** `PVC.spec.resources.requests.storage` và chỉ tăng theo workflow được hỗ trợ.
2. **`StorageClass.allowVolumeExpansion: true` có tự bảo đảm resize thành công không?** Không; driver/backend và filesystem vẫn phải hỗ trợ.
3. **PVC `status.capacity.storage` khác `spec.requests.storage` ở đâu?** Một bên là capacity được báo cáo, bên kia là kích thước mong muốn.
4. **Vì sao cần kiểm tra `df -h` trong container sau khi PVC đã báo dung lượng mới?** Vì filesystem ở mount path có thể chưa được node mở rộng hoặc Pod đang dùng mount khác.
5. **CSI external-resizer có nhiệm vụ gì?** Điều phối controller-side volume expansion theo capability và backend CSI.
6. **`NodeExpandVolume` thường liên quan bước nào?** Hoàn tất node-side volume/filesystem expansion khi driver và loại volume yêu cầu.
7. **ext4/XFS có bảo đảm mọi CSI PV đều online resize không?** Không; còn driver, node, OS/backend và workflow.
8. **PVC `volumeMode: Block` có dùng `volumeMounts`/`df` như filesystem không?** Không; thường dùng `volumeDevices` và không có filesystem Kubernetes tự mở rộng theo mount path.
9. **`FileSystemResizePending` gợi ý kiểm tra lớp nào?** Bước node/filesystem resize, mount và CSI node plugin.
10. **PVC Bound mà StorageClass không cho expansion, có nên chỉnh PV capacity?** Không. Điều tra driver, policy và migration plan.
11. **Có thể co nhỏ PVC 20Gi về 10Gi bằng cách sửa request sau khi resize hoàn tất không?** Không theo cơ chế shrink thông thường.
12. **Vì sao nên có backup trước khi mở rộng PVC database?** Để có khả năng khôi phục khi backend/filesystem/application phát sinh sự cố.
13. **Tăng request có thể bị chặn dù storage backend còn nhiều chỗ không?** Có; ResourceQuota, admission, giới hạn driver hoặc quyền có thể chặn.
14. **StorageClass `WaitForFirstConsumer` có quyết định filesystem online resize không?** Không; nó chủ yếu liên quan thời điểm binding/provisioning và topology.
15. **`ReadWriteOnce` có nghĩa là không thể mở rộng PVC đang dùng bởi Pod không?** Không; khả năng mở rộng tùy driver/FS, còn RWO là access mode.
16. **Khi Pod bị xóa, PVC persistent có tự bị xóa không?** Không mặc định. PVC có vòng đời độc lập với Pod, tùy owner/controller chính sách cụ thể.
17. **PVC của StatefulSet có tự thay kích thước khi đổi `volumeClaimTemplates` không?** Không được giả định; template có giới hạn cập nhật và PVC thực tế phải được kiểm tra riêng.
18. **`reclaimPolicy: Retain` ảnh hưởng gì trong cleanup?** PV/backing data có thể được giữ lại sau xóa PVC; cần xử lý có kiểm soát.
19. **Nếu CSI backend đã tăng volume nhưng kubelet chưa mở rộng filesystem, nên tăng request thêm lần nữa không?** Không; chẩn đoán node resize và mount.
20. **Nếu image container không có `df`, có nên bật privileged?** Không; dùng cơ chế quan sát/debug an toàn đã được phê duyệt.
21. **Vì sao mở rộng PVC có thể làm tăng hóa đơn cloud ngay cả khi dữ liệu sử dụng không tăng?** Nhà cung cấp có thể tính phí theo dung lượng đã provision.
22. **Khi nào phải cân nhắc PVC mới và migration thay vì expansion trực tiếp?** Khi driver/StorageClass không hỗ trợ, cần giảm kích thước hoặc muốn chuyển loại storage/backend.

## 13. Checklist vận hành và tổng kết

### 13.1. Checklist trước khi tăng kích thước

| Kiểm tra | Tiêu chí PASS |
| --- | --- |
| Context/namespace/owner | Đã xác nhận đúng cluster, ứng dụng, PVC và người chịu trách nhiệm |
| PVC/PV | PVC `Bound` với PV đúng, đọc được `spec.volumeName` |
| StorageClass | `allowVolumeExpansion: true` và provisioner phù hợp |
| CSI driver | Hỗ trợ expansion cho volume/backend này và các node liên quan |
| Filesystem/volumeMode | Filesystem hỗ trợ online hoặc có kế hoạch remount; raw block được xử lý riêng |
| Dung lượng yêu cầu | Tăng theo nhu cầu, không nhập nhầm đơn vị/mức quá lớn |
| Quota/capacity/chi phí | Đủ namespace quota, backend pool, cloud quota và ngân sách |
| Dữ liệu | Có backup/snapshot/restore đã được xác minh với workload quan trọng |
| Availability | Có phương án không gián đoạn hoặc cửa sổ bảo trì, PDB/quorum/replica phù hợp |
| Nguồn trạng thái mong muốn | Manifest/Helm/GitOps sẽ phản ánh request mới |
| Rollback | Biết không thể shrink PVC; có migration plan nếu cần |

### 13.2. Checklist sau khi mở rộng

| Kiểm tra | Tiêu chí xác nhận |
| --- | --- |
| PVC request | `spec.resources.requests.storage` đạt kích thước mới |
| Controller expansion | Events/status không còn lỗi backend chưa xử lý |
| PVC/PV capacity | Các resource đã phản ánh dung lượng mới theo trạng thái hỗ trợ |
| Node filesystem | Không còn `FileSystemResizePending`/node resize failure chưa giải quyết |
| Pod mount | `df -h` trên đúng mount path cho thấy dung lượng tăng |
| Read/write | Đọc được dữ liệu trước đó, ghi được dữ liệu thử nghiệm không phá dữ liệu thật |
| Ứng dụng | Error rate, `ENOSPC`, readiness, latency và metrics dung lượng ổn định |
| Chi phí/giám sát | Billing/capacity alert được điều chỉnh theo dung lượng provisioned mới |
| Tài liệu vận hành | Ghi nhận time, PVC/PV/driver, change ID và phương án xử lý các lỗi tồn đọng |

### Ghi nhớ

- **Mở rộng PVC gồm nhiều lớp:** API/PVC request → CSI volume/controller → node filesystem → ứng dụng. Một trường size mới **chưa chứng minh** dung lượng đã sẵn sàng.
- **`allowVolumeExpansion: true` là điều kiện cần ở StorageClass nhưng chưa đủ**; driver/backend và filesystem phải hỗ trợ đúng loại volume.
- **PVC `Bound` và tăng `spec.resources.requests.storage`** là điểm bắt đầu. **Không chỉnh PV capacity thủ công** để bỏ qua quy trình.
- **Filesystem ext3/ext4/XFS có cơ chế resize**, nhưng online/offline behavior phụ thuộc driver/node/OS; `FileSystemResizePending` cần điều tra bước node/mount.
- **Raw Block không có filesystem Kubernetes tự mở rộng**, ứng dụng phải quản lý thiết bị phù hợp.
- **PVC thông thường không hỗ trợ shrink theo chiều ngược lại**; kích thước lớn hơn có thể tăng chi phí và cần kế hoạch backup/migration.
- **Quyết định thành công phải đo từ bên trong Pod và ứng dụng**, cùng PVC/PV/Events và health metrics.
- **Lab chỉ dùng StorageClass được phê duyệt**; không sửa CSI/StorageClass dùng chung, không xóa PVC có dữ liệu hoặc cưỡng ép xóa finalizer.

Mở rộng PVC đúng cách là thao tác **phối hợp trạng thái mong muốn với khả năng thực tế của hạ tầng lưu trữ**. Khi bạn xác minh đầy đủ StorageClass, CSI driver, filesystem, quota và vòng đời dữ liệu, việc tăng dung lượng trở thành một thay đổi có thể quan sát và kiểm soát, thay vì một lệnh patch đầy rủi ro đối với workload Kubernetes.
