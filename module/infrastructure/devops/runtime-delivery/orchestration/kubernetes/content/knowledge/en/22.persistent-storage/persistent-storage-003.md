# Access mode ReadWriteOnce, ReadOnlyMany, ReadWriteMany và ReadWriteOncePod

> **Chương:** Lưu trữ bền vững  
> **Mô-đun:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`  
> **Phạm vi:** Ý nghĩa các chế độ truy cập PersistentVolume/PersistentVolumeClaim, giới hạn node so với Pod, khả năng CSI/storage backend, gắn/mount volume, lựa chọn cho workload có trạng thái, thực hành an toàn và khắc phục sự cố.

Trong Kubernetes, **Pod có vòng đời ngắn hơn dữ liệu nghiệp vụ**: Pod bị thay khi Deployment cập nhật, node gặp sự cố, scheduler chuyển workload hoặc StatefulSet khởi tạo lại thành viên. Muốn dữ liệu còn tồn tại sau khi Pod kết thúc, ứng dụng thường dùng **PersistentVolumeClaim (PVC)** để yêu cầu bộ lưu trữ, và hệ thống kết nối yêu cầu đó với **PersistentVolume (PV)** thông qua các cơ chế cung cấp lưu trữ như CSI driver hoặc PV được quản lý sẵn.

Nhưng hai câu hỏi phải tách riêng:

1. **Dữ liệu tồn tại ở đâu và được giữ bao lâu?** Do loại volume, StorageClass, chính sách reclaim/retention, backup và storage backend quyết định.
2. **Có bao nhiêu node hoặc Pod được mount volume, đọc hoặc ghi?** Đây là vấn đề của **access modes** cùng khả năng thực tế của driver/storage backend.

Kubernetes có bốn tên access mode cần hiểu:

- `ReadWriteOnce` (**RWO**): một volume có thể được mount **read-write bởi một node tại một thời điểm**. **Nhiều Pod trên chính node đó vẫn có thể cùng dùng volume RWO.**
- `ReadOnlyMany` (**ROX**): volume có thể được mount **read-only bởi nhiều node**.
- `ReadWriteMany` (**RWX**): volume có thể được mount **read-write bởi nhiều node**.
- `ReadWriteOncePod` (**RWOP**): volume chỉ được một **Pod** mount sử dụng trên toàn cluster tại một thời điểm, với điều kiện về CSI và phiên bản/thành phần hỗ trợ.

**Trọng tâm:** `ReadWriteOnce` **không đồng nghĩa** “một Pod duy nhất”. Nếu bạn cần ngăn hai Pod cùng dùng PVC trên nhiều node hoặc ngay trên **cùng node**, hãy đánh giá `ReadWriteOncePod`, khả năng CSI, cùng với thiết kế leader election/locking và an toàn dữ liệu của ứng dụng.

## Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt `PV`, `PVC`, `StorageClass`, `CSI driver` và `volumeMount`, đặt access mode đúng ở tầng yêu cầu.
2. Đọc bảng RWO/ROX/RWX/RWOP và giải thích phạm vi **node** khác phạm vi **Pod**.
3. Biết vì sao access mode là một ràng buộc của **binding/mount**, không thay thế cơ chế khóa file, transaction, authorization hoặc backup.
4. So sánh ROX với `volumeMounts[].readOnly: true`, và hiểu RWX không tự bảo đảm nhất quán ghi đồng thời.
5. Viết PVC request đúng access mode và Pod/Deployment/StatefulSet sử dụng PVC đã được bind.
6. Nhận diện yêu cầu CSI và giới hạn của RWOP; hiểu ảnh hưởng đến rolling update, multi-attach, scheduling và Pod termination.
7. Chọn access mode theo tình huống: một database writer, nội dung chia sẻ read-only, upload được nhiều replica cùng ghi, batch/job hoặc StatefulSet mỗi replica một PVC.
8. Biết quan sát StorageClass, PVC/PV, `VolumeAttachment`, Pod Events, node/zone affinity và thông báo `Multi-Attach`.
9. Thực hành RWO trong namespace lab, thử hai Pod cùng node có kiểm soát, và mở rộng tùy chọn RWOP khi cluster/driver hỗ trợ.
10. Có checklist tránh mất dữ liệu, tránh xóa nhầm PVC/PV và xử lý an toàn khi Pod bị kẹt gắn volume.

## 1. Sơ đồ vai trò của PV, PVC, StorageClass và Pod

### 1.1. Từ yêu cầu dung lượng tới filesystem trong container

~~~mermaid
flowchart TD
    P["Pod: volumes[].persistentVolumeClaim"] --> PVC["PVC\nstorage: 1Gi\naccessModes: RWO"]
    PVC --> SC["StorageClass\nprovisioner / binding mode"]
    SC --> CSI["CSI driver / external provisioner"]
    CSI --> VOL["Storage backend\nblock disk / shared filesystem"]
    VOL --> PV["PersistentVolume\ncapacity, accessModes, node affinity"]
    PV --> PVC
    PVC --> M["Mount vào container\nvolumeMount.mountPath"]
~~~

Trong mô hình phổ biến:

1. Người quản trị cung cấp **StorageClass** hoặc PV tĩnh, quyết định cơ chế tạo/bind lưu trữ.
2. Workload khai báo **PVC** để yêu cầu dung lượng, `accessModes`, `volumeMode` và StorageClass.
3. Controller provisioner có thể tạo **PV** và backend volume tương ứng (dynamic provisioning), hoặc PVC bind vào PV có sẵn.
4. Pod khai báo tham chiếu tới PVC, scheduler và CSI/kubelet tổ chức attach/mount vào node rồi mount vào container.
5. Ứng dụng đọc/ghi theo đường dẫn `mountPath`.

**Không dùng PV/PVC để suy ra dữ liệu đã được backup.** Access mode là khả năng truy cập, không phải cam kết độ bền, sao lưu hay tính nhất quán.

### 1.2. Tài nguyên thuộc namespace nào?

| Tài nguyên | Phạm vi Kubernetes | Công việc |
| --- | --- | --- |
| `PersistentVolume` | **Cluster-scoped** | Đại diện một volume backend, capacity, access modes, reclaim policy, node affinity |
| `PersistentVolumeClaim` | **Namespaced** | Workload yêu cầu volume và bind vào PV |
| `StorageClass` | **Cluster-scoped** | Chỉ định provisioner, tham số lưu trữ, volumeBindingMode, reclaimPolicy |
| `CSIDriver` | **Cluster-scoped** | Metadata về khả năng/đặc tính CSI driver |
| `VolumeAttachment` | **Cluster-scoped** | Liên quan quá trình attach volume vào node đối với các volume cần attach |
| `Pod`, `Deployment`, `StatefulSet` | **Namespaced** | Tham chiếu PVC trong cùng namespace theo mô hình Pod volume thông thường |

Một Pod trong namespace `orders` thông thường chỉ tham chiếu PVC `name` ở chính namespace `orders`. Không có trường `persistentVolumeClaim.namespace` tùy ý trong Pod spec để mount PVC khác namespace theo API chuẩn.

### 1.3. Những trường cốt lõi của PVC

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: app-data
  namespace: storage-lab
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
  # Chỉ định tên StorageClass được phép, nếu biết rõ:
  # storageClassName: lab-csi
~~~

**Các lưu ý:**

- `accessModes` ở PVC mô tả cách bạn yêu cầu volume được dùng.
- `resources.requests.storage` là dung lượng yêu cầu, **không phải quota tự động của mọi filesystem** theo cùng semantics.
- Nếu bỏ `storageClassName`, dynamic provisioning có thể dùng **default StorageClass** theo chính sách cluster; không chắc cluster có default.
- Nếu muốn **không dùng bất kỳ StorageClass** để bind PV tĩnh, `storageClassName: ""` có nghĩa khác với bỏ trường. Đừng dùng ngẫu nhiên để chữa PVC Pending.
- `volumeMode` thường là `Filesystem` nếu bỏ qua; `Block` cho raw block device là trường hợp khác, cần thao tác an toàn theo nhu cầu thực.

### 1.4. Pod tham chiếu PVC như thế nào?

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: app
  namespace: storage-lab
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: data
          mountPath: /data
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: app-data
~~~

`volumes[].persistentVolumeClaim.claimName` là tên PVC, không phải tên PV, StorageClass hay CSI volume handle. Pod không trực tiếp quyết định backend volume cấp phát như thế nào.

**Ví dụ này chỉ minh họa cú pháp**, chưa có requests/security context/namespace ownership/lab cleanup nên không dùng nguyên xi trong production.

## 2. Bảng bốn access modes: giới hạn theo node và theo Pod

### 2.1. Bảng so sánh chính

| Mode | Tên đầy đủ | Phạm vi/kiểu mount cho phép | Nhiều Pod **cùng node**? | Nhiều **node** đồng thời? | Mục tiêu phổ biến |
| --- | --- | --- | --- | --- | --- |
| **RWO** | `ReadWriteOnce` | Read-write trên **một node** mỗi thời điểm | **Có thể có**, không tự độc quyền theo Pod | Không ở chế độ RWO read-write thông thường | Disk cho ứng dụng một node, PVC của StatefulSet |
| **ROX** | `ReadOnlyMany` | Read-only từ **nhiều node** | Có thể cùng đọc | Có, chỉ read-only | Dữ liệu tham chiếu, nội dung phát hành không cần ghi |
| **RWX** | `ReadWriteMany` | Read-write từ **nhiều node** | Có thể | Có | Filesystem chung cho nhiều replica/worker |
| **RWOP** | `ReadWriteOncePod` | Một **Pod** được sử dụng volume trên toàn cluster | **Không cho hai Pod** cùng PVC, kể cả cùng node | Không đồng thời bởi hai Pod | Workload cần một Pod duy nhất mount PVC |

**Bảng nói về ý nghĩa API và khả năng yêu cầu.** Volume cụ thể chỉ dùng được khi **storage backend và CSI/driver hỗ trợ mode đó**. Kubernetes không biến cloud block disk thành NFS chia sẻ chỉ bằng cách sửa YAML thành RWX.

### 2.2. Dùng chữ “Once” đúng nghĩa

Trong `ReadWriteOnce`, “Once” liên quan **số node có thể mount read-write**, **không phải số Pod**. Một node có thể chạy hai Pod cùng tham chiếu PVC RWO. Nếu driver/backend cho phép, cả hai Pod có thể cùng ghi và gây race/corruption.

Trong `ReadWriteOncePod`, “OncePod” liên quan **một Pod** được sử dụng volume tại một thời điểm trong cluster; đây là chế độ gần hơn với yêu cầu “chỉ một Pod được mount PVC”.

### 2.3. ROX và RWX khác nhau ở quyền ghi

`ReadOnlyMany` không có nghĩa “nhiều Pod, nhưng một Pod nào đó vẫn được ghi”. Nó biểu thị khả năng mount volume ở chế độ **read-only bởi nhiều node**.

`ReadWriteMany` cho phép nhiều node mount **read-write**. Điều đó là **khả năng truy cập**, không phải cơ chế đồng bộ dữ liệu: nếu hai tiến trình sửa cùng file, vẫn phải có locking/transaction/application coordination.

### 2.4. Hình ảnh bốn tình huống

~~~text
RWO:
  Node A: Pod 1 ─┐
                 ├── PVC RWO / volume (có thể cùng dùng trên Node A)
          Pod 2 ─┘
  Node B: Pod 3 ─X── không được mount RW cùng volume trên node khác

ROX:
  Node A: Pod A (read-only) ─┐
                            ├── PVC ROX
  Node B: Pod B (read-only) ─┘

RWX:
  Node A: Pod A (read-write) ─┐
                             ├── PVC RWX (storage chia sẻ)
  Node B: Pod B (read-write) ─┘

RWOP:
  Node A: Pod A ─────────────── PVC RWOP
  Node A: Pod B ─X             (Pod thứ hai không được dùng)
  Node B: Pod C ─X             (Node khác cũng không được)
~~~

Mũi tên `X` trong sơ đồ là **ý định và giới hạn truy cập của mode**; cách scheduler, attach/mount controller và driver phản hồi cụ thể có thể khác nhau. Không dựa vào sơ đồ thay cho kiểm thử CSI tương ứng.

## 3. AccessModes hoạt động khi bind PVC/PV và mount

### 3.1. PVC yêu cầu; PV hoặc provisioner phải đáp ứng

PVC:

~~~yaml
spec:
  accessModes: [ReadWriteMany]
  resources:
    requests:
      storage: 20Gi
~~~

Yêu cầu một volume hỗ trợ RWX. Nếu StorageClass mặc định chỉ provision loại disk RWO, PVC có thể **Pending** hoặc provisioning thất bại. **Không đổi mode thành RWO chỉ để PVC Bound** nếu ứng dụng thực sự cần nhiều node cùng ghi.

Với PV tĩnh, PV phải đáp ứng dung lượng, access modes, volumeMode, StorageClass, selector/claimRef và các điều kiện bind khác. Việc PV hiển thị nhiều mode được hỗ trợ không có nghĩa một Pod có thể tùy tiện đổi mode của PVC đang Bound mà không có migration.

### 3.2. Access mode hỗ trợ của PV và access mode yêu cầu của PVC

Ví dụ PV tĩnh **minh họa, không áp dụng trực tiếp**:

~~~yaml
apiVersion: v1
kind: PersistentVolume
metadata:
  name: shared-volume-sample
spec:
  capacity:
    storage: 20Gi
  accessModes:
    - ReadWriteMany
  persistentVolumeReclaimPolicy: Retain
  volumeMode: Filesystem
  # Thiếu cấu hình backend volume thực tế (CSI/nfs/...):
  # Đây không phải PV hợp lệ đầy đủ để kubectl apply.
~~~

PVC request:

~~~yaml
spec:
  accessModes:
    - ReadWriteMany
~~~

Kubernetes phải tìm PV phù hợp với **mode yêu cầu**. Nếu backend chỉ hỗ trợ RWO, việc đổi mỗi `spec.accessModes` trên PVC/PV không làm backend có khả năng RWX.

### 3.3. Một PV có thể quảng bá nhiều modes, nhưng không dùng đồng thời mọi mode

Một số PV/driver có thể khai báo nhiều modes được hỗ trợ; đây là **những khả năng**, không có nghĩa các Pod có thể truy cập cùng volume theo mọi mode cùng lúc. Một volume được mount bằng một access mode phù hợp tại một thời điểm theo semantics thiết kế, và driver/backend quyết định thực thi.

**Đừng dùng việc PV khai báo RWO và ROX để suy ra** có thể có writer trên Node A đồng thời có readers ROX trên Node B trên cùng volume. Các mô hình “một writer, nhiều reader” cần khả năng driver/filesystem phù hợp và giao thức đồng bộ riêng, không tự được tổ hợp bằng cách liệt kê modes.

### 3.4. AccessModes không phải công tắc đổi quyền file của Linux

Access mode phục vụ **yêu cầu/khả năng binding và mount**. Nó không thay thế:

- Permissions UID/GID, `fsGroup` và file ownership.
- ACL, SELinux/AppArmor và security context.
- Filesystem mount flags như read-only trên từng mount.
- Quyền trong ứng dụng, database authentication.
- Quy tắc consistency/locking của filesystem phân tán.

**Quan trọng:** theo hướng dẫn Kubernetes, access modes không tự thực thi bảo vệ ghi sau khi storage đã mount trong mọi trường hợp; riêng `ReadWriteOncePod` được thiết kế để ràng buộc một Pod trên toàn cluster. Không coi RWO/ROX/RWX là cơ chế khóa file hoặc authorization có hiệu lực tuyệt đối ở runtime.

### 3.5. Phân biệt `accessModes: [ReadOnlyMany]` với `volumeMounts.readOnly`

Một PVC yêu cầu ROX:

~~~yaml
spec:
  accessModes:
    - ReadOnlyMany
~~~

Một Pod khai báo mount read-only:

~~~yaml
volumeMounts:
  - name: dataset
    mountPath: /dataset
    readOnly: true
~~~

Hai trường **không giống nhau**:

- `PVC.spec.accessModes` yêu cầu **cách volume có thể được sử dụng bởi node/Pod** khi bind/mount.
- `volumeMounts[].readOnly: true` yêu cầu mount vào container đó là **read-only**.

Bạn có thể dùng `readOnly: true` trên một mount của PVC có access mode RWO/RWX khi cần ngăn container ấy ghi qua mount đó. Nhưng chỉ đặt readOnly ở một container **không biến PVC RWO thành ROX nhiều node** và không bảo vệ khỏi mọi nguồn ghi khác.

**Thực hành an toàn:** với dữ liệu phải được đọc mà không sửa, cân nhắc đồng thời khả năng ROX của backend và `volumeMounts.readOnly: true` cho container. Đừng chỉ đặt readOnly ở application rồi xem đó là bảo đảm bất biến dữ liệu toàn hệ thống.

## 4. ReadWriteOnce: một node có thể có nhiều Pod cùng ghi

### 4.1. Ý nghĩa RWO

`ReadWriteOnce` thường gặp với storage block gắn một node, ví dụ nhiều loại disk trên cloud qua CSI. Ý tưởng:

~~~text
Pod A (Node worker-1) → PVC data-rwo → volume backend
Pod B (Node worker-1) → cùng PVC    → cùng volume (có thể mount được)

Pod C (Node worker-2) → cùng PVC    → có thể bị chặn attach/mount
~~~

**Không có câu “RWO chỉ cho một Pod” trong ngữ nghĩa chuẩn.** Trên cùng một node, nhiều Pod có thể cùng tham chiếu PVC RWO. Driver/admission có thể có hạn chế thêm, nhưng RWO **không cung cấp exclusivity theo Pod**.

### 4.2. Vì sao nguy hiểm cho database?

Giả sử database engine không hỗ trợ hai instance cùng mở và sửa một data directory. Nếu hai Pod cùng mount PVC RWO tại `/var/lib/database` rồi cùng khởi động:

- Cả hai tiến trình có thể ghi metadata, transaction log hoặc data pages.
- Locking filesystem/engine có thể ngăn được, nhưng không nên **giả định** đủ an toàn.
- Race/overwrite có thể gây lỗi startup, file corruption hoặc trạng thái nghiệp vụ không nhất quán.
- Hai Pod cùng một node **không làm database thành cluster database**.

Với “một writer duy nhất”, cân nhắc `ReadWriteOncePod` trên CSI driver hỗ trợ, kết hợp thiết kế ứng dụng (lock/leader election/fencing khi cần). RWOP giới hạn **ai mount PVC**, không tự giải quyết split brain, replication hoặc giao dịch.

### 4.3. Multi-Attach khi Pod chuyển node

Deployment có PVC RWO dùng chung, scheduler đặt Pod cũ ở `worker-a` và Pod mới ở `worker-b`. Với block volume chỉ attach một node, có thể gặp:

~~~text
Warning  FailedAttachVolume / Multi-Attach error
Volume is already attached to a different node
~~~

Đây là **output minh họa**, message chính xác phụ thuộc CSI/cloud provider.

Nguyên nhân không nhất thiết PVC hỏng:

1. Pod cũ còn đang dùng volume trên node trước.
2. Node cũ mất liên lạc nhưng chưa detach/fence an toàn.
3. Pod mới schedule node khác khi attach cũ chưa hoàn tất.
4. Backend chỉ hỗ trợ single-node read-write, đúng thiết kế RWO.
5. CSI external-attacher hoặc controller/node agent gặp lỗi.

### 4.4. Không dùng scale Deployment để thử “multi-writer”

Đây là **mẫu cảnh báo, không triển khai vào database thật**:

~~~yaml
spec:
  replicas: 3
  template:
    spec:
      volumes:
        - name: data
          persistentVolumeClaim:
            claimName: database-rwo
~~~

Ba replica dùng chung một PVC có thể:

- Được schedule cùng node, cùng mount RWO, nguy cơ nhiều process ghi.
- Bị phân tán nhiều node và Pending do Multi-Attach.
- Hoạt động khác nhau tùy topology/backend.

**Deployment replicas=3 + một PVC RWO không tạo database HA.** Với database nhiều thành viên, dùng mỗi instance một PVC và replication/cluster/operator đúng thiết kế.

### 4.5. RWO không khóa volume vĩnh viễn vào node

RWO giới hạn mount read-write đồng thời trên node, **không khóa volume vĩnh viễn vào một node**. Khi workload ngừng dùng ở node cũ và driver đã detach/cleanup an toàn, volume có thể attach node khác **nếu storage topology cho phép**.

Tuy nhiên:

- Zonal disk ở zone A không tự xuất hiện trên node zone B.
- NodeNotReady/unreachable có thể làm detach an toàn kéo dài.
- Cưỡng ép tháo volume khi writer cũ chưa fence có thể gây corruption.
- Failover phải dựa vào storage driver và mức an toàn dữ liệu.

Không “chữa” Multi-Attach bằng cách **force detach/xóa VolumeAttachment** production khi chưa có runbook, quyền và xác minh writer cũ dừng hẳn.

### 4.6. Dùng RWO khi nào?

Phù hợp khi:

- Ứng dụng thực tế có **một process writer** hoặc một Pod dùng PVC theo thiết kế, và topology cho phép.
- Mỗi replica StatefulSet sở hữu **PVC riêng**.
- Storage backend RWO đáp ứng nhu cầu tốt hơn shared filesystem.
- Có controller/application bảo đảm writer lifecycle khi cần.

Không nên coi RWO là giải pháp cho:

- Một volume dùng chung đồng thời bởi replicas trên nhiều node.
- Leader election, distributed lock hoặc quorum.
- HA database chỉ bằng tăng replicas Deployment.

## 5. ReadOnlyMany: nhiều node có thể đọc, không dùng để ghi đồng thời

### 5.1. Ý nghĩa ROX

`ReadOnlyMany` thể hiện volume có thể mount **read-only bởi nhiều node**. Tình huống:

~~~text
Volume "reference-catalog" (ROX)
    ├── Node A: Pod search-a đọc /ref/catalog.db
    ├── Node B: Pod search-b đọc /ref/catalog.db
    └── Node C: Pod search-c đọc /ref/catalog.db

Không có writer mount cùng ROX theo ý định access mode.
~~~

Ví dụ ứng dụng:

- Bộ dữ liệu tham khảo lớn phục vụ nhiều replicas, ít cập nhật.
- Static files hoặc machine learning models đã phát hành cho workers chỉ đọc.
- Snapshot đã kiểm tra và publish cho nhiều Pod.
- Dataset cho batch readers không cần sửa file.

### 5.2. Dữ liệu ROX được tạo từ đâu?

Dataset vẫn cần pipeline phát hành:

1. Tạo/cập nhật ở **nguồn ghi được phép** như pipeline build hoặc volume khác.
2. Validate/checksum/scan dữ liệu.
3. Publish immutable snapshot/artifact lên backend hỗ trợ shared read-only.
4. Provision/mount ROX cho readers qua CSI driver.
5. Khi phát hành bản mới, rollout readers hoặc thay data reference nhất quán.

**Không tự biến cùng volume thành “một writer RWO cộng nhiều readers ROX trên nhiều node”** bằng cách khai báo nhiều access modes. Khả năng read-after-write, snapshot/cache và mount concurrent tùy backend.

### 5.3. ROX khác ConfigMap và image layer

| Lựa chọn | Phù hợp khi |
| --- | --- |
| **ConfigMap** | Cấu hình nhỏ, text, quản lý qua Kubernetes API |
| **Container image** | Static asset/version ứng dụng, build và phát hành cùng image |
| **Object storage** | Dữ liệu lớn, nhiều client, truy cập qua object API |
| **PVC ROX** | Ứng dụng cần filesystem mount read-only trên nhiều node |

PVC ROX không nhất thiết tối ưu mọi dataset và có thể không được dynamic provisioner hỗ trợ. Phải kiểm tra StorageClass/CSI capability.

### 5.4. Ví dụ claim ROX

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: reference-dataset
  namespace: example
spec:
  accessModes:
    - ReadOnlyMany
  resources:
    requests:
      storage: 10Gi
  storageClassName: approved-rox-class
~~~

`approved-rox-class` chỉ là **tên minh họa**, không áp dụng khi cluster không có class đó. Pod readers nên thêm `volumeMounts.readOnly: true` và quyền file hạn chế. ROX driver support có thể phụ thuộc loại volume/snapshot.

### 5.5. ROX không phải quyền truy cập người dùng

Ngay cả khi volume read-only:

- Dữ liệu nhạy cảm có thể bị **đọc trái phép** nếu Pod được mount.
- RBAC/admission quyết định ai tạo Pod sử dụng PVC trong namespace.
- Permissions, encryption at rest, key policy và network controls còn quan trọng.
- Read-only không chứng minh dữ liệu không thể đổi từ **ngoài** Pod đang mount.

ROX giải quyết **kiểu mount**, không giải quyết authorization nghiệp vụ và audit.

## 6. ReadWriteMany: nhiều node cùng ghi, nhưng phải quản lý nhất quán

### 6.1. Ý nghĩa RWX

`ReadWriteMany` cho phép nhiều node mount **read-write** cùng volume khi storage backend có filesystem/protocol phù hợp.

~~~mermaid
flowchart TD
    RWX["PVC RWX: shared-data"]
    RWX --> A["Node A: frontend-a\nwrite /shared/uploads"]
    RWX --> B["Node B: frontend-b\nwrite /shared/uploads"]
    RWX --> C["Node C: worker-c\nread/write /shared/uploads"]
~~~

Backend thường là **filesystem chia sẻ** như NFS, cloud file share hoặc CephFS tùy driver/cấu hình, không phải block disk RWO thông thường.

### 6.2. RWX đảm bảo và không đảm bảo

RWX nói tới khả năng **mount read-write từ nhiều node**. Nó **không tự đảm bảo**:

- Giao dịch ACID.
- Khóa ghi ở cấp bản ghi/đối tượng.
- Versioning khi hai client ghi một file.
- Atomic append/rename trên mọi backend/protocol.
- Cache coherence tức thời tương đương mọi tiến trình cùng một máy.
- Chịu lỗi khi filesystem server/network hỏng.

Hai Pod có thể ghi chồng `/shared/report.csv`. Locking, atomicity, cache, fsync durability... phụ thuộc filesystem/protocol và application.

### 6.3. Ví dụ RWX cho uploads

Một website có ba replicas và worker tạo thumbnail:

~~~text
website Pod A  ──write──┐
website Pod B  ──write──┤
worker Pod C   ──read───┤── PVC RWX /shared/uploads
website Pod D  ──read───┘
~~~

Thiết kế có thể hoạt động nếu backend hỗ trợ và app tránh xung đột:

1. Tạo path/file name **duy nhất** mỗi upload (ví dụ UUID).
2. Ghi tạm + rename nếu backend cung cấp semantics cần thiết.
3. Đồng bộ permissions, `fsGroup`, ACL và UID/GID.
4. Retry/idempotency để tránh ghi đè khi request lặp.
5. Quan sát IOPS, throughput, latency, lock contention và capacity.
6. Thiết kế backup/snapshot nhất quán và lifecycle dữ liệu.

Trong nhiều kiến trúc, **object storage** có thể phù hợp hơn RWX filesystem cho upload lớn vì versioning, lifecycle và CDN; không dùng RWX chỉ vì có nhiều replicas.

### 6.4. RWX không tạo database replication

Một StatefulSet có thể sử dụng shared RWX PVC khi ứng dụng thực sự cần, nhưng **không tự tạo replicated state**. Ba Postgres Pod cùng trỏ vào **một data directory RWX** có nguy cơ corruption nghiêm trọng; từng member thường cần data directory/PVC riêng cùng giao thức replication và leader election đúng.

**RWX là khả năng filesystem**, không phải replication giữa database processes.

### 6.5. Ví dụ PVC RWX nếu class hỗ trợ

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: shared-assets
  namespace: example
spec:
  accessModes:
    - ReadWriteMany
  resources:
    requests:
      storage: 20Gi
  storageClassName: approved-shared-filesystem
~~~

Không biết một StorageClass hỗ trợ RWX chỉ từ tên `standard` hoặc `premium`. Driver docs và test provisioning thực mới đáng tin. Nếu cluster không có backend RWX, PVC có thể Pending; **không tự dựng NFS trên share production** để hoàn thành bài.

### 6.6. Rủi ro vận hành RWX

| Triệu chứng | Khả năng | Hướng điều tra |
| --- | --- | --- |
| Pod Pending, PVC RWX Pending | Provisioner không hỗ trợ RWX; quota/capacity | PVC Events, StorageClass, CSI driver |
| Mount `permission denied` | UID/GID, `root_squash`, ACL/export, SELinux | File owner/mode, CSI mount options, share policy |
| Nhiều Pod ghi file không nhất quán | Race, cache semantics, thiếu lock | App locking, backend consistency |
| Pod treo khi I/O | Network share, mount stale, backend unavailable | CSI/node logs, storage/network metrics |
| Replicas tăng nhưng latency tăng | Share throughput/IOPS/metadata bottleneck | Storage metrics, workload pattern |
| Hoạt động node A, lỗi node B | Firewall, mount target/zone, route, ACL | Node placement, storage endpoint, policy |

Không chạy `chmod -R 777` trên shared volume để chữa permission: có thể phá phân quyền và lộ dữ liệu.

## 7. ReadWriteOncePod: ràng buộc độc quyền theo Pod

### 7.1. Mục tiêu khác biệt

`ReadWriteOncePod` được thiết kế cho tình huống cần **chỉ một Pod mount sử dụng volume** trên toàn cluster tại một thời điểm. Nó ngăn trường hợp dễ hiểu sai ở RWO: hai Pod trên **cùng node** cùng chia sẻ một PVC.

~~~text
PVC RWOP "db-data"
    ├── Pod writer-1 trên Node A  → được phép sử dụng
    ├── Pod writer-2 trên Node A  → không đồng thời được dùng
    └── Pod writer-3 trên Node B  → không đồng thời được dùng
~~~

Khác biệt không phải số node hỗ trợ RWX hay ROX mà là **Pod exclusivity** của volume.

### 7.2. Yêu cầu hỗ trợ

`ReadWriteOncePod` ở trạng thái **stable từ Kubernetes v1.29** và **chỉ hỗ trợ CSI volumes**. Trong cluster sử dụng, các CSI sidecars liên quan như external provisioner, attacher và resizer cần có phiên bản tối thiểu phù hợp theo tài liệu Kubernetes/CSI driver.

**Không giả định “Kubernetes v1.29+ thì mọi StorageClass tự hỗ trợ RWOP”.** Phải xác minh:

- Kubernetes version và khả năng được bật.
- Backend volume được cấp qua **CSI driver** hỗ trợ mode tương ứng.
- CSI provisioner/controller và sidecars đáp ứng phiên bản/khả năng cần thiết.
- StorageClass, `CSIDriver` và chính sách quản lý cluster cho phép RWOP.
- Pod scheduler/lifecycle và controller đang dùng PVC như mong đợi.

Nếu thiếu hỗ trợ, RWOP claim có thể Pending/provisioning failed hoặc Pod không mount được. **Không sửa driver, cài controller mới hay bật flags toàn cluster chỉ cho lab**.

### 7.3. PVC RWOP minh họa

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: db-data
  namespace: example
spec:
  accessModes:
    - ReadWriteOncePod
  resources:
    requests:
      storage: 5Gi
  storageClassName: approved-rwop-csi
~~~

`approved-rwop-csi` là placeholder. Nếu chưa có class/driver được phê duyệt, chỉ dùng ví dụ **phân tích**, không apply vào default class rồi tự cho rằng RWOP hợp lệ.

### 7.4. RWOP và rolling update

Với **Deployment có một PVC RWOP**, chiến lược rolling update cho phép Pod mới xuất hiện trước khi Pod cũ kết thúc có thể khiến Pod mới **Pending** vì PVC còn được Pod cũ sử dụng:

~~~text
Old Pod writer-v1 → PVC RWOP, vẫn Running
New Pod writer-v2 → cùng PVC RWOP, controller đã tạo

→ Pod mới chưa thể dùng volume cho tới khi Pod cũ thật sự ngừng dùng.
~~~

Chiến lược cập nhật cần được thiết kế theo ứng dụng, capacity và yêu cầu downtime. `Recreate` trong Deployment hoặc quy trình stop-then-start có kiểm soát có thể hợp lý cho singleton, nhưng **không bảo đảm dữ liệu an toàn** nếu app chưa flush, database chưa ngừng hoặc node bị phân vùng mạng.

### 7.5. RWOP trong StatefulSet

Một StatefulSet với `volumeClaimTemplates` thường có PVC riêng cho từng ordinal:

~~~text
StatefulSet db:
  db-0 → data-db-0 (PVC riêng)
  db-1 → data-db-1 (PVC riêng)
  db-2 → data-db-2 (PVC riêng)
~~~

Nếu các PVC dùng RWOP trên CSI driver hỗ trợ, mỗi PVC chỉ có một Pod dùng tại một thời điểm. Điều này có thể giúp tránh hai Pod đồng thời mount **cùng PVC của một ordinal**.

**Không nhầm “mỗi replica một RWOP PVC” với “cả cluster chỉ có một Pod”.** Ba ordinal có ba PVC riêng nên vẫn có ba Pod dùng đồng thời **ba volumes khác nhau**.

### 7.6. RWOP không phải leader election

RWOP hỗ trợ single-Pod mounting, nhưng không thay:

- Fencing khi node cũ unreachable hoặc writer mất kết nối API.
- Recovery transaction log và kiểm tra consistency của database.
- Distributed lock/lease hoặc leader election giữa nhiều member.
- Replication, backup, PITR và disaster recovery.
- Authentication, authorization và kiểm soát quyền dữ liệu.

Ví dụ hai member database có mỗi member một PVC RWOP riêng **vẫn cần** giao thức replication và bầu leader. RWOP chỉ nói mỗi PVC không được mount bởi hai Pod.

### 7.7. RWOP có phù hợp mọi workload?

Không. Nếu nhiều replica cần một volume chung, RWOP chặn concurrency mà app mong muốn. Nếu Pod có nhiều PVC, từng volume có access mode riêng nhưng topology/driver limits vẫn áp dụng. Chọn RWOP khi **single-Pod mounting là yêu cầu có cơ sở**, không phải cách “bật an toàn” mặc định cho mọi filesystem.

## 8. Scheduling, attach, mount và storage topology

### 8.1. Đường đi từ PVC Bound tới Pod Running

~~~mermaid
flowchart TD
    PVC["PVC tạo với accessModes"] --> BIND{"Đã bind PV phù hợp?"}
    BIND -->|Chưa| PROV["Provisioner / PV matching / Events"]
    BIND -->|Rồi| SCH["Scheduler chọn node theo resources và volume topology"]
    SCH --> ATT["Attach volume nếu driver/backend yêu cầu"]
    ATT --> MNT["CSI NodeStage/NodePublish hoặc mount tương đương"]
    MNT --> APP["Kubelet tạo container, mountPath sẵn sàng"]
    APP --> RDY["Readiness/liveness và ứng dụng"]
~~~

Không phải mọi volume đều có bước attach riêng; nhiều shared filesystem có cách mount không giống disk block. `VolumeAttachment` cũng chỉ xuất hiện khi driver/quy trình cần attach. **Đừng coi thiếu VolumeAttachment là bằng chứng CNI/CSI sai**.

### 8.2. StorageClass và `volumeBindingMode`

~~~yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: zone-aware-csi
provisioner: csi.example.invalid
volumeBindingMode: WaitForFirstConsumer
allowVolumeExpansion: true
reclaimPolicy: Delete
~~~

Đây **chỉ là khung minh họa**, không áp dụng vì `csi.example.invalid` không phải provisioner thật.

Hai kiểu binding phổ biến:

| Binding mode | Cơ chế | Khi nào quan trọng |
| --- | --- | --- |
| `Immediate` | Provision/bind volume sớm khi PVC được tạo | Có thể chọn topology trước khi biết Pod sẽ chạy node/zone nào |
| `WaitForFirstConsumer` | Hoãn binding/provisioning cho đến khi có Pod sử dụng để xét scheduling constraints | Hữu ích với zonal storage, node affinity và topology-aware provisioning |

`WaitForFirstConsumer` không làm volume dùng được ở mọi zone; nó giúp **chọn volume phù hợp với scheduling** khi có consumer. Nếu các constraints của Pod xung đột, Pod/PVC vẫn Pending.

### 8.3. PV node affinity và local PV

Một PV có thể bị giới hạn vào node/zone qua `spec.nodeAffinity`. Đặc biệt local PV gắn với node cụ thể; nếu node hỏng, dữ liệu không tự chuyển thành network storage. RWO trên zonal cloud disk cũng chịu giới hạn zone.

~~~text
Pod yêu cầu Node B
PV đã bind chỉ hợp lệ ở Zone A
Node B thuộc Zone B

→ scheduler không thể đặt Pod vào Node B với PV đó
~~~

Events có thể báo `volume node affinity conflict` hoặc nguyên nhân tương tự. **Không khắc phục bằng cách sửa nhãn node giả tạo sang zone khác**; phải đánh giá lựa chọn node, volume migration, replication hoặc khôi phục dữ liệu hợp lệ.

### 8.4. Access mode không vượt taints và requests

Ngay cả PVC RWX, scheduler vẫn phải xét:

- CPU/memory requests và node allocatable.
- Node selectors/required node affinity.
- Taints/tolerations, topology spread và Pod anti-affinity.
- PVC/PV topology, StorageClass binding mode.
- Giới hạn số volume attach hoặc mount trên mỗi node.
- Admission/Pod Security/policy của cluster.

RWX giúp volume được chia sẻ giữa nodes **khi storage cho phép**, không làm scheduling constraints biến mất.

### 8.5. `ReadWriteOncePod` và contention không luôn biểu hiện là Multi-Attach

Hai Pod cùng yêu cầu một PVC RWOP có thể khiến Pod thứ hai **Pending ngay tại scheduling hoặc mounting** với thông báo liên quan việc PVC đã đang được Pod khác sử dụng. Không nhất thiết xuất hiện chuỗi `Multi-Attach`, vì chặn độc quyền có thể diễn ra ở lớp khác so với disk attach.

Vì vậy khi xem Events, ghi nhận **reason và message thực** thay vì chỉ tìm từ khóa “Multi-Attach”.

### 8.6. Khi PVC Pending, xem nguồn gốc trước

~~~bash
kubectl -n storage-mode-lab get pvc -o wide
kubectl -n storage-mode-lab describe pvc TEN_PVC
kubectl get storageclasses
kubectl get persistentvolumes
kubectl -n storage-mode-lab get events --sort-by=.metadata.creationTimestamp
~~~

Các lý do thường gặp:

- StorageClass không tồn tại hoặc không có default.
- Provisioner/CSI controller không hoạt động.
- Mode RWX/ROX/RWOP không được backend hỗ trợ.
- Dung lượng/quota/volume count không đáp ứng.
- `WaitForFirstConsumer` đang chờ Pod dùng PVC, **không phải lỗi khi chỉ thấy PVC Pending trước lúc có Pod**.
- Pod constraints và volume topology không có giao điểm.

Không thay `storageClassName`/`accessModes` của PVC Bound bằng thao tác nóng thiếu kế hoạch; nhiều trường PVC **bị giới hạn tính bất biến** và việc đổi mode có thể cần migration hợp lệ.

## 9. Chọn access mode theo nhu cầu thực

### 9.1. Ma trận quyết định

| Workload | Nhu cầu thực | Mode nên xem xét | Giới hạn |
| --- | --- | --- | --- |
| Database singleton với một Pod writer | Chỉ một Pod dùng data PVC | **RWOP** nếu CSI hỗ trợ; hoặc RWO kèm điều phối độc quyền an toàn | RWOP không thay recovery/fencing/backup |
| Database StatefulSet nhiều member | Mỗi member có data riêng | **RWO/RWOP cho mỗi PVC riêng** | Replication và leader election thuộc database |
| Website nhiều replicas chỉ đọc chung model/files | Nhiều node đọc cùng dataset | **ROX**, hoặc RWX backend với mount readOnly nếu thiết kế phù hợp | Cần quản trị cập nhật dataset/permissions |
| Nhiều frontend upload vào cùng thư mục | Nhiều node cùng ghi files | **RWX** nếu filesystem shared phù hợp | Locking, consistency và bottleneck cần giải quyết |
| Batch worker tạm có output chuyển đi nơi khác | Mỗi job có scratch data | `emptyDir` hoặc PVC riêng RWO/RWOP theo nhu cầu | Không cần persistent shared nếu không có state |
| Log thu thập từ mọi node | Agent chạy mỗi node | Tùy thiết kế: hostPath giới hạn hoặc remote log pipeline | Không dùng RWX làm giải pháp thu log mặc định |
| Static config nhỏ | Không cần PVC | **ConfigMap/Secret** theo độ nhạy | Không nhầm config với persistent data |
| File dataset lớn phát hành theo phiên bản | Nhiều readers | ROX/snapshot/object storage | Backend support và cache/read consistency |
| API service không lưu state vào filesystem | Stateless replicas | Không cần PVC | Dữ liệu state nên ở DB/object store bên ngoài Pod |

### 9.2. Flowchart đặt câu hỏi

~~~mermaid
flowchart TD
    A["Ứng dụng cần lưu dữ liệu ngoài vòng đời Pod?"] -->|Không| E["emptyDir / image / ConfigMap / Secret phù hợp"]
    A -->|Có| B{"Có nhiều Pod trên nhiều node cần dùng chung volume cùng lúc?"}
    B -->|Có| C{"Có cần ghi chung?"}
    C -->|Không| ROX["ROX nếu driver hỗ trợ hoặc thiết kế read-only khác"]
    C -->|Có| RWX["RWX shared filesystem + ứng dụng phối hợp ghi"]
    B -->|Không| D{"Cần bảo đảm chỉ một Pod mount PVC?"}
    D -->|Có| RWOP["RWOP trên CSI hỗ trợ + lifecycle/fencing"]
    D -->|Không| RWO["RWO thường phù hợp single-node read-write"]
    RWX --> VERIFY["Kiểm tra CSI/StorageClass, topology, backup, permissions"]
    ROX --> VERIFY
    RWOP --> VERIFY
    RWO --> VERIFY
~~~

**Câu hỏi “có cần một Pod duy nhất?” khác “có chạy một replica hiện tại không?”** Một Deployment `replicas: 1` vẫn có thể tạo Pod mới trong rolling update khi Pod cũ chưa dừng. Nếu PVC có dữ liệu ghi nhạy cảm, phân tích lifecycle, không chỉ số replicas mong muốn.

### 9.3. Khi nào không cần PVC?

Với web API stateless, cache có thể tái tạo, container filesystem read-only và dữ liệu đã nằm ở external managed DB/object store, thêm PVC không tự làm ứng dụng đáng tin hơn. Nó có thể:

- Làm rollout bị phụ thuộc attach/mount latency.
- Tạo topology constraint và pin workload vào zone.
- Phát sinh cost/storage cleanup.
- Gia tăng rủi ro mất/mount nhầm dữ liệu.

Lựa chọn tốt nhất đôi khi là **không mount persistent volume**, giữ dữ liệu bền vững tại dịch vụ chuyên dụng và dùng Kubernetes để điều phối stateless workloads.

## 10. Lab an toàn: quan sát PVC RWO được dùng bởi hai Pod cùng node

### 10.1. Mục tiêu và giới hạn

Bạn sẽ:

1. Tạo một **namespace riêng** `storage-mode-lab`.
2. Tạo một **PVC RWO 1Gi** thông qua StorageClass đã được phê duyệt, rồi một Pod `rwo-writer` ghi file nhận dạng.
3. Tạo Pod `rwo-peer` trên **cùng node** bằng required Pod affinity, dùng cùng PVC và ghi vào **file khác**.
4. Xác minh cả hai Pod có thể nhìn thấy hai file trong một volume, **nếu CSI/backend hỗ trợ tình huống này**.
5. Xóa Pod lab và PVC đúng thứ tự; không tác động volume dữ liệu thật.

**Không chứng minh multi-writer cho database bằng lab này.** Hai Pod chỉ tạo hai file thử **khác tên**, không ghi vào cùng một data directory nghiệp vụ. Lab không bắt buộc tạo Pod cross-node gây Multi-Attach và **không thao tác node/taints/StorageClass/PV production**.

Các điều kiện:

- Cluster lab được cấp phép và namespace `storage-mode-lab` dành riêng cho bạn.
- Quyền tạo namespace (nếu chưa có), PVC, Pod trong namespace; quyền chỉ đọc StorageClass/PV.
- Có StorageClass hỗ trợ **RWO filesystem volume**, có thể tạo PVC tạm theo quota; không mặc định tất cả class đều có.
- CSI/filesystem hỗ trợ Pod non-root, `fsGroup` hoặc cách cấp quyền mount phù hợp. Nếu driver từ chối non-root mount, dừng và hỏi platform team, **không chmod/chown trực tiếp PV production**.
- Image `busybox:1.36` được registry và admission policy cho phép.
- Có đủ CPU/RAM nhỏ cho hai Pod ở cùng một node schedulable. Required podAffinity có thể Pending nếu topology/affinity policy không cho phép, lúc đó dừng và xem Events.

### 10.2. Kiểm tra cluster trước khi cấp volume

Các lệnh **chỉ đọc**:

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl get storageclasses
kubectl get csidrivers
kubectl get namespace storage-mode-lab

# Chọn tên StorageClass RWO đã được phê duyệt.
kubectl describe storageclass TEN_CLASS_RWO
~~~

Thay `TEN_CLASS_RWO` bằng tên class thật. **Không suy ra hỗ trợ RWX/ROX/RWOP chỉ từ tên class**, và không thay default StorageClass của toàn cluster để làm lab.

Nếu được phép tạo namespace và nó chưa tồn tại:

~~~bash
kubectl create namespace storage-mode-lab
~~~

Nếu namespace đã tồn tại nhưng không thuộc sở hữu của bạn, **không dùng nếu có workload/tài nguyên người khác**; yêu cầu namespace riêng theo chính sách tổ chức và cập nhật manifest.

### 10.3. Manifest thứ nhất: PVC RWO + writer Pod

Lưu thành `rwo-base.yaml` và thay `approved-rwo-class` bằng StorageClass **được cấp phép** trước khi áp dụng:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: rwo-scratch
  namespace: storage-mode-lab
  labels:
    app: storage-mode-lab
spec:
  accessModes:
    - ReadWriteOnce
  volumeMode: Filesystem
  storageClassName: approved-rwo-class
  resources:
    requests:
      storage: 1Gi
---
apiVersion: v1
kind: Pod
metadata:
  name: rwo-writer
  namespace: storage-mode-lab
  labels:
    app: storage-mode-lab
    role: writer
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  terminationGracePeriodSeconds: 20
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: writer
      image: busybox:1.36
      imagePullPolicy: IfNotPresent
      command: ["/bin/sh", "-c"]
      args:
        - |
          printf 'source=rwo-writer\n' > /data/writer.txt
          echo "Wrote /data/writer.txt"
          while true; do sleep 60; done
      volumeMounts:
        - name: scratch
          mountPath: /data
      resources:
        requests:
          cpu: 20m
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
    - name: scratch
      persistentVolumeClaim:
        claimName: rwo-scratch
~~~

**Phân tích:**

- PVC yêu cầu `ReadWriteOnce`, không yêu cầu RWOP.
- `volumeMode: Filesystem` để mount vào `/data`; không dùng raw block device.
- `storageClassName` là placeholder và **phải được thay**, không áp nguyên xi.
- Pod chạy **non-root**, không có ServiceAccount token, không có hostPath/privileged.
- `fsGroup` có thể giúp mount có quyền ghi phù hợp nếu CSI driver hỗ trợ; **không đảm bảo mọi NFS/CSI backend sẽ tự điều chỉnh permission**.
- File thử `writer.txt` không chứa dữ liệu nhạy cảm; không chỉnh vào filesystem ngoài PVC lab.

### 10.4. Tạo PVC và Pod writer

~~~bash
kubectl config current-context
kubectl -n storage-mode-lab get pods,pvc

# Chỉ dùng manifest đã thay đúng StorageClass.
kubectl apply -f rwo-base.yaml

kubectl -n storage-mode-lab get pvc rwo-scratch
kubectl -n storage-mode-lab get pod rwo-writer -o wide
kubectl -n storage-mode-lab describe pvc rwo-scratch
kubectl -n storage-mode-lab describe pod rwo-writer
~~~

Nếu StorageClass có `volumeBindingMode: WaitForFirstConsumer`, PVC có thể Pending cho tới khi scheduler có Pod tham chiếu. Sau khi Pod được schedule và CSI provision thành công, PVC sẽ chuyển `Bound`.

Khi Pod Running:

~~~bash
kubectl -n storage-mode-lab wait pod/rwo-writer \
  --for=condition=Ready --timeout=180s

kubectl -n storage-mode-lab exec rwo-writer -c writer -- \
  cat /data/writer.txt
kubectl -n storage-mode-lab get pod rwo-writer -o wide
kubectl -n storage-mode-lab get pvc rwo-scratch -o wide
~~~

Output minh họa:

~~~text
source=rwo-writer

NAME          READY   STATUS    NODE
rwo-writer    1/1     Running   worker-lab-a
~~~

Nếu Pod không Ready:

- PVC Pending: kiểm tra StorageClass/quota/provisioner/volume topology.
- `FailedMount` hoặc permission denied: xem Pod Events và driver/fsGroup behavior.
- `ImagePullBackOff`: registry/credential/image; không sửa PVC khi không liên quan.
- `Pending`/`FailedScheduling`: xem requests, node conditions, taints và volume topology.

### 10.5. Manifest thứ hai: Pod peer bắt buộc cùng node

Lưu `rwo-peer.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: rwo-peer
  namespace: storage-mode-lab
  labels:
    app: storage-mode-lab
    role: peer
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  terminationGracePeriodSeconds: 20
  affinity:
    podAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        - labelSelector:
            matchLabels:
              app: storage-mode-lab
              role: writer
          topologyKey: kubernetes.io/hostname
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: peer
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          cat /data/writer.txt
          printf 'source=rwo-peer\n' > /data/peer.txt
          echo "Wrote /data/peer.txt"
          while true; do sleep 60; done
      volumeMounts:
        - name: scratch
          mountPath: /data
      resources:
        requests:
          cpu: 20m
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
    - name: scratch
      persistentVolumeClaim:
        claimName: rwo-scratch
~~~

`requiredDuringSchedulingIgnoredDuringExecution` ở đây tìm **node đang chạy Pod writer** bằng label selector và `topologyKey: kubernetes.io/hostname`. Nó **không gắn Pod trực tiếp vào nodeName** và không sửa node labels. Cần có Pod writer đã được schedule/Ready trước khi tạo peer.

**Chỉ dùng PVC lab disposable**; không cho hai tiến trình ghi cùng data directory database. Nếu driver từ chối mount chung trên cùng node hoặc policy cluster khác cản, đó là kết quả triển khai cần ghi nhận; **đừng force mount**.

### 10.6. Thử hai Pod cùng PVC

~~~bash
kubectl apply -f rwo-peer.yaml
kubectl -n storage-mode-lab get pods -o wide
kubectl -n storage-mode-lab describe pod rwo-peer

kubectl -n storage-mode-lab wait pod/rwo-peer \
  --for=condition=Ready --timeout=180s

# Đọc file do peer ghi từ writer Pod:
kubectl -n storage-mode-lab exec rwo-writer -c writer -- \
  cat /data/peer.txt

# Đọc file của writer từ peer Pod:
kubectl -n storage-mode-lab exec rwo-peer -c peer -- \
  cat /data/writer.txt
~~~

Nếu cả hai Running, cùng cột `NODE`, cùng đọc được hai file trên **một PVC RWO**, bạn đã chứng minh tại cluster lab này rằng **RWO không ràng buộc một Pod**.

**Nếu peer vẫn Pending**, đừng vội coi RWO chỉ cho một Pod. Kiểm tra:

- `podAffinity` có match đúng writer labels và topologyKey không?
- Node có CPU/memory/taints/volume limits khác không?
- CSI driver có policy giới hạn thêm ở cấp volume hoặc lỗi mount không?
- Pod Security/admission có chặn init/mount không?
- CNI/namespace/quota có vấn đề khác không?

**Không đánh đồng một lần thử thất bại của driver cụ thể với định nghĩa API RWO**.

### 10.7. Dọn RWO theo thứ tự an toàn

~~~bash
kubectl config current-context
kubectl -n storage-mode-lab get pods,pvc

# Đầu tiên xóa đúng hai Pod lab.
kubectl -n storage-mode-lab delete pod rwo-peer rwo-writer \
  --ignore-not-found

# Chỉ sau khi xác minh Pod không còn sử dụng PVC:
kubectl -n storage-mode-lab get pods
kubectl -n storage-mode-lab get pvc rwo-scratch

# PVC thuộc lab mới được xóa.
kubectl -n storage-mode-lab delete pvc rwo-scratch \
  --ignore-not-found

# Xác minh trạng thái sau cleanup.
kubectl -n storage-mode-lab get pvc
~~~

**Cảnh báo dữ liệu:** xóa PVC có thể làm backend volume bị xóa khi PV reclaim policy là `Delete`; reclaim `Retain` có thể để lại volume và chi phí. Chỉ thực hiện vì PVC này được tạo cho lab và chứa file giả. Không xóa PVC/PV thật để “giải phóng attach”, không dùng `--force --grace-period=0` khi chưa hiểu workload writer và fencing.

## 11. Lab tùy chọn: RWOP chỉ cho một Pod sử dụng PVC

**Phần này hoàn toàn tùy chọn** và chỉ làm khi platform team xác nhận cluster/CSI/StorageClass lab hỗ trợ `ReadWriteOncePod`. Nếu không, đọc manifest và trả lời câu hỏi; **không thay đổi cài đặt cluster**. Có thể thực hiện độc lập với Mục 10 trong namespace `storage-mode-lab` sau khi RWO đã dọn, hoặc trên namespace riêng được cấp phép.

### 11.1. Khác biệt cần kiểm chứng

Với PVC RWO trong phần trước, hai Pod trên cùng node **có thể** dùng cùng volume. Với PVC RWOP, **Pod thứ hai không được đồng thời dùng PVC**, kể cả khi yêu cầu mount read-only hoặc được scheduler xét trên cùng node.

~~~text
T0: rwop-owner Running, đang mount PVC rwop-scratch
T1: tạo rwop-contender, cũng cần PVC rwop-scratch
T2: contender Pending / không được mount do PVC đang có Pod dùng
T3: owner dừng và release volume an toàn
T4: contender có thể tiếp tục schedule/mount khi điều kiện thỏa
~~~

Thời điểm, Pod Events và thứ tự detach/mount **phụ thuộc driver và controller**; không hứa thời gian chính xác hoặc message cụ thể.

### 11.2. Kiểm tra driver và class trước

~~~bash
kubectl config current-context
kubectl version
kubectl get storageclasses
kubectl get csidrivers

# Chỉ dùng class được xác nhận RWOP và được phép provision volume tạm:
kubectl describe storageclass TEN_CLASS_CSI_HO_TRO_RWOP
~~~

Không tự đoán hỗ trợ từ việc một StorageClass hỗ trợ RWO. Nếu cluster quá cũ, driver không phải CSI hoặc provisioner/sidecars chưa hỗ trợ, **bỏ qua thực hành**. RWOP đã stable từ Kubernetes v1.29 nhưng phụ thuộc thành phần lưu trữ cụ thể.

### 11.3. Manifest PVC RWOP + Pod chủ sở hữu

Lưu thành `rwop-base.yaml`, thay `approved-rwop-class` bằng tên class thật:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: rwop-scratch
  namespace: storage-mode-lab
  labels:
    app: storage-mode-lab
spec:
  accessModes:
    - ReadWriteOncePod
  volumeMode: Filesystem
  storageClassName: approved-rwop-class
  resources:
    requests:
      storage: 1Gi
---
apiVersion: v1
kind: Pod
metadata:
  name: rwop-owner
  namespace: storage-mode-lab
  labels:
    app: rwop-lab
    role: owner
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  terminationGracePeriodSeconds: 20
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: owner
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          printf 'owner=rwop-owner\n' > /data/owner.txt
          echo "RWOP volume mounted by owner"
          while true; do sleep 60; done
      volumeMounts:
        - name: data
          mountPath: /data
      resources:
        requests:
          cpu: 20m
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
        claimName: rwop-scratch
~~~

Pod owner ghi file giả một lần và giữ process chạy. Không tạo database hoặc file có giá trị thật.

### 11.4. Tạo owner trước, xác minh PVC đã được dùng

~~~bash
kubectl apply -f rwop-base.yaml
kubectl -n storage-mode-lab get pvc rwop-scratch
kubectl -n storage-mode-lab get pod rwop-owner -o wide

kubectl -n storage-mode-lab wait pod/rwop-owner \
  --for=condition=Ready --timeout=180s

kubectl -n storage-mode-lab exec rwop-owner -c owner -- \
  cat /data/owner.txt
~~~

Nếu owner Pending, **không tạo contender ngay**. Xem `describe pvc`/`describe pod` để kiểm tra có phải driver không hỗ trợ RWOP, thiếu quota/storage topology hay lỗi khác. Cần baseline thành công để kết luận đúng về exclusivity.

### 11.5. Manifest Pod contender: cùng PVC nhưng mount read-only

Lưu `rwop-contender.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: rwop-contender
  namespace: storage-mode-lab
  labels:
    app: rwop-lab
    role: contender
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  terminationGracePeriodSeconds: 20
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: reader
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          cat /data/owner.txt
          while true; do sleep 60; done
      volumeMounts:
        - name: data
          mountPath: /data
          readOnly: true
      resources:
        requests:
          cpu: 20m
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
        claimName: rwop-scratch
~~~

**Điểm cố ý:** contender có `volumeMounts.readOnly: true`, nhưng vẫn muốn **sử dụng cùng PVC RWOP**. Độc quyền theo Pod vẫn áp dụng; mount read-only **không làm Pod thứ hai được chia sẻ RWOP**.

### 11.6. Quan sát contention và giải phóng theo quy trình

~~~bash
kubectl apply -f rwop-contender.yaml
kubectl -n storage-mode-lab get pods -o wide
kubectl -n storage-mode-lab describe pod rwop-contender
kubectl -n storage-mode-lab get events --sort-by=.metadata.creationTimestamp
~~~

**Kỳ vọng khi RWOP được thực thi và owner vẫn dùng PVC:** contender chưa thể chạy hoàn chỉnh/mount volume. Có thể Pending, `FailedScheduling` hoặc reason khác liên quan PVC đang được dùng; phụ thuộc CSI/scheduler.

Để minh họa thứ tự chuyển quyền trong **namespace lab**:

~~~bash
# Chỉ owner lab được xóa, không đụng Pod/volume ngoài bài.
kubectl -n storage-mode-lab delete pod rwop-owner
kubectl -n storage-mode-lab get pods -o wide

# Đợi hệ thống giải phóng mount/attach an toàn.
kubectl -n storage-mode-lab describe pod rwop-contender
kubectl -n storage-mode-lab wait pod/rwop-contender \
  --for=condition=Ready --timeout=240s

# Nếu contender Running, nó đọc được file từ PVC cũ.
kubectl -n storage-mode-lab exec rwop-contender -c reader -- \
  cat /data/owner.txt
~~~

**Nếu contender vẫn Pending sau khi owner được xóa**, không force delete VolumeAttachment hay chỉnh CSI trực tiếp. Kiểm tra Pod/Events, deletion timestamp, node reachability, mount cleanup, driver logs qua platform team. Khi owner đang kẹt `Terminating` hoặc node mất liên lạc, làm đúng **fencing và detach runbook** thay vì ép nhiều writer.

### 11.7. Dọn RWOP đúng đối tượng

~~~bash
kubectl config current-context
kubectl -n storage-mode-lab get pods,pvc

# Chỉ xóa Pod thử nghiệm.
kubectl -n storage-mode-lab delete pod rwop-contender rwop-owner \
  --ignore-not-found

# Chỉ xóa PVC sau khi không còn Pod nào dùng.
kubectl -n storage-mode-lab get pods
kubectl -n storage-mode-lab delete pvc rwop-scratch \
  --ignore-not-found

kubectl -n storage-mode-lab get pvc
~~~

PVC/PV cleanup phụ thuộc `persistentVolumeReclaimPolicy`. Với `Delete`, dữ liệu/backend disk lab có thể được xóa không khôi phục; với `Retain` có thể còn tài nguyên lưu trữ và chi phí. **Không dùng lệnh xóa này với PVC sản xuất hoặc PVC không thuộc quyền sở hữu**.

### 11.8. Khi không có RWOP class: bài tập phân tích thay thế

Không cần apply:

~~~yaml
spec:
  accessModes:
    - ReadWriteOncePod
  storageClassName: approved-rwop-class
~~~

Trả lời:

1. Nếu Pod A đã mount, Pod B trên **cùng node** có được dùng đồng thời không?
2. `volumeMounts.readOnly: true` ở Pod B có thay đổi giới hạn theo Pod không?
3. Khi Pod A bị node failure nhưng không detach/fence được, có nên force attach để Pod B chạy không?

**Đáp án:** (1) Không theo thiết kế RWOP; (2) Không; (3) Không khi chưa xác minh writer cũ đã dừng và có quy trình storage recovery an toàn.

## 12. Runbook chẩn đoán PVC/PV/Pod khi access mode không đúng kỳ vọng

Khi Pod `Pending`, `ContainerCreating` hoặc `FailedMount`, đừng kết luận ngay access mode sai. Phải xác định Pod đã được schedule hay chưa, PVC có Bound không, volume có topology/driver phù hợp không và error xuất phát từ lớp attach hay mount.

### 12.1. Quy trình quyết định

~~~mermaid
flowchart TD
    A["Pod chưa dùng được PVC"] --> B{"PVC Bound?"}
    B -->|Không| C["PVC Events, StorageClass, PV matching, CSI provisioner, quota"]
    B -->|Có| D{"Pod đã có spec.nodeName?"}
    D -->|Không| E["Scheduler events, volume node affinity, resources, RWOP contention"]
    D -->|Có| F{"Có FailedAttachVolume / Multi-Attach?"}
    F -->|Có| G["Kiểm tra Pod cũ/node cũ, attachment, CSI và fencing"]
    F -->|Không| H{"Có FailedMount / mount timeout?"}
    H -->|Có| I["Filesystem, permissions, CSI node driver, network storage, mount options"]
    H -->|Không| J{"Container Running nhưng app lỗi I/O?"}
    J -->|Có| K["App path, readOnly flag, disk full, permissions, locking, storage health"]
    J -->|Không| L["Kiểm tra Pod logs, readiness và workload controller"]
~~~

### 12.2. Xác minh đúng context và PVC

~~~bash
kubectl config current-context
kubectl -n storage-mode-lab get pods -o wide
kubectl -n storage-mode-lab get pvc -o wide
kubectl -n storage-mode-lab get events --sort-by=.metadata.creationTimestamp
kubectl get storageclasses
~~~

Đối với PVC cụ thể:

~~~bash
kubectl -n storage-mode-lab describe pvc TEN_PVC
kubectl -n storage-mode-lab get pvc TEN_PVC -o yaml
~~~

Xem:

~~~text
PVC.spec.accessModes
PVC.spec.storageClassName
PVC.spec.resources.requests.storage
PVC.spec.volumeMode
PVC.spec.volumeName
PVC.status.phase
PVC.status.accessModes
Events (provisioning, binding, failures)
~~~

**Không công bố output PVC/CSI volume handle của cluster production nếu metadata định danh hạ tầng cần bảo vệ.** Không cần đọc Secret hoặc dữ liệu trong volume để chẩn đoán access mode.

### 12.3. Xem PV khi PVC đã Bound

Nếu `PVC.spec.volumeName` cho biết PV cụ thể:

~~~bash
kubectl get pv TEN_PV
kubectl describe pv TEN_PV
kubectl get pv TEN_PV -o yaml
~~~

Cần quan tâm:

- `spec.accessModes` và `spec.volumeMode` có phù hợp yêu cầu PVC không?
- `spec.storageClassName` là gì?
- `spec.claimRef` trỏ tới PVC/namespace/UID nào?
- `spec.persistentVolumeReclaimPolicy` là `Delete` hay `Retain`?
- `spec.nodeAffinity` giới hạn zone/node nào?
- PV dùng CSI source gì, có đúng driver được phép không?
- Volume đã Bound/Released/Failed hay trạng thái đặc biệt khác?

**Không chỉnh tay `claimRef` hoặc `nodeAffinity` của PV production** để ép bind volume đang chứa dữ liệu; có thể làm một PVC khác gắn vào dữ liệu không thuộc sở hữu.

### 12.4. Xem Pod scheduling và Events

~~~bash
kubectl -n storage-mode-lab describe pod TEN_POD
kubectl -n storage-mode-lab get pod TEN_POD -o yaml
~~~

Phân biệt:

| Dấu hiệu | Ý nghĩa thường gặp |
| --- | --- |
| Pod Pending, không `spec.nodeName` | Chưa được scheduler gán node; xem storage topology, RWOP contention, resources |
| PVC Pending với `WaitForFirstConsumer`, chưa có Pod | Có thể là trạng thái mong đợi cho tới khi có consumer |
| `volume node affinity conflict` | PV/zone không khớp các node khả thi |
| `Multi-Attach error` | Volume đã attach node khác hoặc driver không cho attach đồng thời |
| `FailedMount` | Không mount được, có thể filesystem, permission, CSI node, network share |
| `ContainerCreating` lâu | Kubelet đang chuẩn bị networking/volume/image; xem Events |
| `Running` nhưng app `Permission denied` | Mount có thể hoạt động, quyền file/app không phù hợp |
| `Read-only file system` | Mount read-only, filesystem/backend remount RO, hoặc container rootfs RO |
| `No space left on device` | Disk capacity, inode, quota hoặc ephemeral storage đã hết |

Không suy luận `ReadOnlyMany` là nguyên nhân của mọi “read-only file system”; `volumeMounts.readOnly: true`, filesystem health hoặc backend safety remount cũng có thể liên quan.

### 12.5. Khi RWO báo Multi-Attach

Runbook an toàn:

1. Xác định PV/PVC/CSI volume handle và những Pod tham chiếu PVC trong namespace.
2. Xem **Pod cũ** có đang Running/Terminating trên node khác không.
3. Xem node cũ Ready/NotReady/Unreachable và lịch sự kiện.
4. Xem `VolumeAttachment` nếu driver có attach objects và bạn được quyền đọc.
5. Xác minh controller/CSI có đang chờ detach/mount cleanup hay không.
6. Đợi graceful shutdown và driver reconcile khi hợp lệ.
7. Nếu node lỗi kéo dài, **chuyển quy trình cho platform/storage owner** thực hiện fencing/recovery theo hướng dẫn của backend.
8. Chỉ cho workload mới khởi chạy khi tránh được **hai writer cùng mount** và dữ liệu an toàn.

Lệnh chỉ đọc tham khảo:

~~~bash
kubectl -n storage-mode-lab get pods -o wide
kubectl -n storage-mode-lab get events --sort-by=.metadata.creationTimestamp
kubectl get nodes -o wide

# Có thể yêu cầu RBAC cluster-scoped; không xin quyền rộng tùy tiện.
kubectl get volumeattachments
~~~

**Không dùng `kubectl delete volumeattachment`, thao tác cloud force-detach hoặc xóa Pod bằng `--force` như bước mặc định.** Với database, những lệnh này có nguy cơ làm data corruption nếu writer cũ chưa thực sự dừng.

### 12.6. Khi RWX PVC Pending

Các bước:

- Xem StorageClass provisioner thực và tài liệu backend hỗ trợ `ReadWriteMany` không.
- Xem PVC Events: unsupported access mode, quota, permission, provisioning timeout.
- Xem StorageClass `volumeBindingMode`, topology/zone và size.
- Kiểm tra CSI controller/driver health theo quyền; không restart toàn controller.
- Nếu backend không hỗ trợ RWX, **chọn backend phù hợp** hoặc thay thiết kế ứng dụng, không sửa PV metadata để giả RWX.

### 12.7. Khi ROX Pod không ghi được

Nếu PVC ROX hoặc mount readOnly thì việc ghi thất bại **có thể hoàn toàn đúng**. Xác định mục đích sử dụng:

~~~text
Writer pipeline cập nhật dữ liệu ở nguồn riêng
               ↓
Publish immutable dataset/snapshot
               ↓
ROX PVC → readers chỉ đọc
~~~

Nếu thực sự cần sửa dữ liệu, tạo workflow publish/replacement version riêng, **không cấp quyền ghi cho readers** chỉ để vượt lỗi trong ứng dụng.

### 12.8. Khi RWOP Pod thứ hai Pending

Nếu owner Pod vẫn mount PVC RWOP, contender Pending có thể là **kết quả đúng thiết kế**. Để sửa vấn đề trong workload thật:

- Kiểm tra ứng dụng có cần hai Pod cùng volume không; nếu có, RWOP là mode không phù hợp.
- Nếu cần singleton, thiết kế rollout dừng Pod cũ và release volume trước.
- Kiểm tra Pod cũ `Terminating`, finalizers, mount cleanup và node reachability.
- Không ép detach khi có nguy cơ writer cũ vẫn chạy.
- Với StatefulSet, xác minh mỗi ordinal tham chiếu đúng PVC của nó, không trỏ nhầm cùng một claim.

### 12.9. Phân biệt volume attach được với dữ liệu sử dụng được

Một Pod có thể Running và volume mount thành công, nhưng ứng dụng vẫn lỗi:

- Filesystem chưa có cấu trúc/schema/directory ứng dụng cần.
- UID/GID không có quyền ghi, `fsGroup` không được CSI driver áp đúng.
- Volume đã đầy hoặc metadata/inode hết.
- Database đang recover sau crash; readiness chưa đạt.
- App dùng sai mountPath/subPath hoặc ghi vào container filesystem thay vì volume.
- Shared filesystem có locking/cache semantics không hợp ứng dụng.

**Đừng chỉ nhìn PVC Bound để khẳng định data path khỏe.** Kiểm tra app logs/metrics và thử thao tác file giả được phép, không sửa dữ liệu nghiệp vụ.

## 13. Dữ liệu bền vững không chỉ là access mode

### 13.1. Reclaim policy và PVC deletion

PV có `persistentVolumeReclaimPolicy`:

- `Delete`: khi PVC được xóa và điều kiện phù hợp, backend volume do dynamic provisioner quản lý thường được xóa theo storage controller. Dữ liệu có thể **không thể phục hồi**.
- `Retain`: PV/backend volume có thể được giữ lại để quản trị viên xử lý và tái sử dụng có kiểm soát. Nó **không tự là backup** và có thể phát sinh chi phí tồn dư.

Thực tế còn có trạng thái protection/finalizers và CSI cleanup. Không coi delete là tức thời hoặc Retain là đủ để an toàn nếu không có snapshot/backup.

### 13.2. StatefulSet PVC retention

StatefulSet thường tạo PVC riêng cho mỗi ordinal qua `volumeClaimTemplates`; xóa/scale StatefulSet **không đồng nghĩa tự xóa mọi PVC** trong tất cả cấu hình. Kubernetes hỗ trợ chính sách retention PVC của StatefulSet như `persistentVolumeClaimRetentionPolicy` với hành vi `whenDeleted` và `whenScaled` khi phiên bản/feature tương ứng hỗ trợ.

**Đừng gộp ba thứ:**

1. **Access mode**: RWO/ROX/RWX/RWOP nói ai có thể mount.
2. **PVC retention**: PVC có được giữ khi StatefulSet xóa/scale không.
3. **PV reclaim policy**: backend/PV được xử lý thế nào khi PVC bị xóa và PV Released.

Ví dụ một PVC RWOP có thể vẫn bị xóa theo chính sách lifecycle khi owner xóa nó; RWOP **không làm dữ liệu bất tử**.

### 13.3. Backup, snapshot và restore

Tối thiểu cần:

- Backup data và metadata ứng dụng phù hợp (database-consistent nếu là database).
- Chính sách lưu trữ, mã hóa, phân quyền, retention và kiểm thử restore.
- Snapshot qua CSI `VolumeSnapshot` nếu backend/cluster hỗ trợ, nhưng snapshot volume không tự bảo đảm transaction-consistency ở mọi ứng dụng.
- Thử restore sang namespace/volume **khác** trong môi trường được phép, không ghi đè dữ liệu production.
- Xem RPO/RTO, cross-zone/cross-region recovery và phụ thuộc encryption keys.

**Access mode không phải backup strategy.** RWO, RWX hay RWOP đều có thể mất dữ liệu do xóa nhầm, lỗi ứng dụng, ransomware hoặc backend failure.

### 13.4. Volume expansion không phải đổi access mode

`allowVolumeExpansion: true` ở StorageClass có thể cho phép yêu cầu tăng dung lượng PVC khi driver/filesystem hỗ trợ. Nhưng:

- Tăng `resources.requests.storage` không tự biến RWO thành RWX.
- Expansion có thể cần filesystem resize tại node hoặc Pod restart tùy driver.
- Giảm dung lượng PVC thường không được hỗ trợ trực tiếp.
- Expansion có thể kẹt do quota/backend/node conditions.

Nếu ứng dụng chuyển từ một writer sang shared filesystem, cần **migration dữ liệu**, không chỉ resize/patch accessModes.

### 13.5. Encryption và phân quyền

Storage có thể cần:

- Encryption at rest qua provider/KMS, key rotation và backup keys.
- Encryption in transit đối với NFS/network filesystem khi yêu cầu.
- Filesystem ownership/ACL/SELinux, Pod Security và ServiceAccount/RBAC.
- NetworkPolicy để hạn chế Pod truy cập storage endpoints nếu phù hợp.
- StorageClass/policy phân tách dữ liệu theo môi trường/tenant.

**Mode RWX không tự cho phép mọi Pod trong cluster mount PVC**: vẫn phải có quyền tạo/patch Pod tham chiếu PVC trong namespace, cùng admission/storage policy. Tuy nhiên, khi một Pod được phép mount shared volume, app/filesystem permissions cần bảo vệ dữ liệu chung.

### 13.6. Quan sát chi phí và hiệu năng

Nên theo dõi:

| Lớp | Tín hiệu |
| --- | --- |
| PVC/PV | Bound/Pending, capacity, volumeMode, accessModes, reclaim |
| CSI controller | Provisioning/attach failures, retry, latency |
| CSI node/kubelet | Mount/unmount errors, stage/publish latency |
| Backend block | IOPS, throughput, queue depth, latency, capacity |
| Backend shared filesystem | Open files, lock contention, network latency, server load, throughput |
| Application | Read/write errors, fsync latency, transaction recovery, file permissions |
| Lifecycle | Orphan PVC/PV, stale attachments, Snapshot/backup success, restore tests |

Thêm replicas của Deployment có thể tăng read/write I/O và làm storage thành bottleneck. Điều phối Pod và autoscaling phải gắn với **storage capacity và consistency**, không chỉ CPU/memory.

## 14. Case study: từ một PVC RWO dùng chung đến thiết kế đúng cho nhiều replica

### 14.1. Bối cảnh

Ứng dụng `orders-app` ban đầu chạy một replica. Deployment sử dụng một PVC:

~~~yaml
spec:
  replicas: 1
  template:
    spec:
      volumes:
        - name: data
          persistentVolumeClaim:
            claimName: orders-data
~~~

PVC `orders-data` dùng `ReadWriteOnce` trên cloud disk single-node read-write. Ứng dụng lưu **uploads** và **file trạng thái nghiệp vụ** vào `/data`.

Nhóm muốn tăng lên ba replicas:

~~~text
Deployment orders-app: replicas 1 → 3
PVC orders-data: accessModes [ReadWriteOnce]
New Pods: có thể được schedule trên nhiều nodes/zones
~~~

### 14.2. Kết quả có thể xảy ra

**Kịch bản A: nhiều Pod cùng node**

~~~text
worker-a:
  orders-1 ──┐
  orders-2 ──┼── PVC orders-data (RWO)
  orders-3 ──┘
~~~

Nếu CSI/backend cho phép, ba Pod cùng mount. Hệ thống có thể **trông như hoạt động**, nhưng tiến trình cùng sửa data directory/temporary files có thể race/corrupt.

**Kịch bản B: Pod đặt khác node**

~~~text
worker-a: orders-1 → orders-data RWO, đã attach
worker-b: orders-2 → orders-data RWO, attach không được
worker-c: orders-3 → orders-data RWO, attach không được
~~~

Pod mới có thể Pending/ContainerCreating vì Multi-Attach, Deployment không đạt Available replicas. HPA tăng replicas có thể tạo thêm Pod Pending, **không giải quyết storage mode**.

### 14.3. Vì sao đổi accessModes thành RWX không phải giải pháp tức thì?

Nếu backend là single-node block disk RWO, sửa YAML PVC thành RWX:

- Không làm disk trở thành shared filesystem.
- Có thể bị từ chối do PVC đã bind và trường đó bất biến.
- Không giải quyết application concurrency trên cùng data directory.
- Có nguy cơ phá dữ liệu nếu cố mount raw disk từ nhiều node.

**Phải phân tách yêu cầu nghiệp vụ**, không chỉ tìm access mode “rộng hơn”.

### 14.4. Tách dữ liệu thành các loại

| Loại dữ liệu | Tính chất | Thiết kế tốt hơn |
| --- | --- | --- |
| Trạng thái giao dịch/đơn hàng | ACID/replication/leader | Managed DB hoặc StatefulSet/operator có PVC riêng/member |
| Uploads/file khách hàng | Nhiều replica đọc/ghi, lifecycle/version | Object storage hoặc RWX filesystem nếu cần POSIX |
| Cache tái tạo được | Không cần bền qua Pod restart | `emptyDir`/cache service |
| Cấu hình nhỏ | Versioned, không có runtime writes | ConfigMap/Secret |

Hệ thống có thể **bỏ PVC** khỏi stateless `orders-app` sau khi chuyển state sang database/object store; Deployment autoscaling/rolling update không còn phụ thuộc một disk RWO.

### 14.5. Nếu vẫn cần database trên Kubernetes

Phương án hợp lý cho database StatefulSet:

~~~text
db-0 → PVC data-db-0 (RWO hoặc RWOP tùy CSI/application)
db-1 → PVC data-db-1 (RWO hoặc RWOP)
db-2 → PVC data-db-2 (RWO hoặc RWOP)
~~~

Không phải ba Pod trỏ tới **một PVC RWX**. Replica data khác nhau được đồng bộ bởi protocol của database/operator. Mỗi Pod có PVC riêng, workload cần readiness/scheduling/backup phù hợp.

### 14.6. Kế hoạch chuyển đổi an toàn

1. Kiểm kê files, data ownership, consistency requirements, RPO/RTO và consumer.
2. Tạo backup/application-consistent snapshot của PVC hiện tại theo quy trình phê duyệt.
3. Thiết kế external DB/object store hoặc RWX backend, kiểm tra CSI support.
4. Thử migration/restore bằng dữ liệu giả/snapshot được phép trong môi trường không production.
5. Đóng/cắt traffic ghi lúc cutover nếu không có dual-write/CDC an toàn.
6. Xác minh dữ liệu, checksums, quyền truy cập và application endpoints.
7. Chuyển Deployment sang storage mới qua GitOps, rollout theo health/SLO.
8. Kiểm thử HPA, Pod rescheduling, node failure và rollback.
9. Chỉ xóa PVC cũ sau retention/approval khi chắc không cần phục hồi.

**Không force detach disk đang ghi, không rsync trực tiếp database đang chạy khi thiếu cơ chế consistency**, và không xóa PVC production để chữa rollout.

### 14.7. Bài học

Vấn đề bắt đầu từ nhầm lẫn **RWO = một Pod duy nhất**:

- Cùng node: RWO có thể cho **nhiều Pod** ghi, rủi ro dữ liệu.
- Khác node: RWO có thể gây **Multi-Attach**.
- RWX chỉ có ý nghĩa khi backend hỗ trợ và app có concurrency semantics đúng.
- RWOP giới hạn **một Pod dùng một PVC**, nhưng không tạo multi-replica HA.
- Thiết kế phải phản ánh **quản lý dữ liệu**, không chỉ mục tiêu tăng replicas.

## 15. Những ngộ nhận về access mode

**"`ReadWriteOnce` nghĩa là một Pod duy nhất."** Sai. RWO nói về **một node** mount read-write; nhiều Pod cùng node có thể chia sẻ.

**"`ReadWriteOncePod` và `ReadWriteOnce` là hai tên cho cùng một chức năng."** Sai. RWOP giới hạn **một Pod** và có yêu cầu CSI/phiên bản riêng.

**"RWO không cho volume di chuyển node bao giờ."** Sai. Có thể detach an toàn rồi attach node khác nếu backend/topology cho phép.

**"RWX là database replication."** Sai. RWX là multi-node read-write filesystem access, không tạo leader/quorum/transaction.

**"ROX cho nhiều reader và vẫn có một writer mount cùng volume ở node khác."** Không tự suy ra vậy. Mô hình writer+readers đồng thời cần backend support và thiết kế riêng.

**"Có thể đổi disk RWO thành RWX bằng sửa field YAML."** Sai. Backend/CSI phải hỗ trợ shared RWX; có thể cần migration.

**"`volumeMounts.readOnly: true` biến PVC RWO thành ROX."** Sai. Nó làm **mount của container** read-only, không nâng khả năng multi-node.

**"RWOP stable từ Kubernetes v1.29 nghĩa là mọi CSI class dùng được."** Sai. Driver/provisioner/sidecars/storage capabilities vẫn phải hỗ trợ.

**"RWOP bảo đảm database không bao giờ split brain."** Sai. Fencing/leader election/replication và recovery vẫn quan trọng.

**"PV có cả RWO và RWX nghĩa là được dùng đồng thời theo cả hai mode."** Sai. Modes được quảng bá là khả năng, không phải tổ hợp mount đồng thời.

**"PVC Bound nghĩa là Pod chắc chắn chạy."** Sai. Scheduler, topology, attach/mount, permissions, image và app readiness còn có thể lỗi.

**"Có StorageClass nghĩa là đủ bốn modes."** Sai. CSI/provisioner/backend có khả năng cụ thể.

**"PVC Pending thì cứ xóa tạo lại."** Sai. Trước hết xem Events, `WaitForFirstConsumer`, quota, CSI, topology.

**"Multi-Attach luôn nghĩa disk hỏng."** Sai. Thường là giới hạn attach một node hoặc lifecycle chưa detach an toàn.

**"Xóa Pod bằng `--force` giúp hết Multi-Attach an toàn."** Sai. Có nguy cơ hai writer; cần fencing/runbook.

**"`ReadOnlyMany` tự mã hóa dữ liệu."** Sai. Read-only không liên quan trực tiếp encryption.

**"Shared RWX luôn nhanh hơn object storage."** Sai. Phụ thuộc I/O, concurrency, cache, network, cost và latency.

**"StatefulSet giữ PVC là đã backup."** Sai. Retention không chứng minh backup consistency/restore.

**"`allowVolumeExpansion` cho phép đổi accessMode."** Sai. Expansion chỉ liên quan dung lượng.

**"RWX đảm bảo ghi đồng thời không mất dữ liệu."** Sai. App cần locking/idempotency/consistency.

**"Có PVC trong Pod nghĩa mọi ghi container đều bền."** Sai. Dữ liệu phải ghi vào mountPath liên kết PVC.

**"RWOP sẽ không bao giờ có Pod Pending lúc rollout."** Sai. Pod mới có thể chờ Pod cũ release PVC vì độc quyền.

## 16. Bài tập tự kiểm tra

### Bài tập 1 — RWO là một node hay một Pod?

PVC `logs-data` có `accessModes: [ReadWriteOnce]`. Pod A và Pod B đều chạy ở Node X, cùng mount PVC này. Kubernetes API có nhất thiết chặn Pod B vì Pod A đã dùng không?

**Gợi ý đáp án:** Không. RWO nói về giới hạn **node** read-write, không đảm bảo chỉ một Pod. Driver/backend có thể có hạn chế riêng; nếu cả hai cùng mount, ứng dụng phải tự quản lý concurrency.

### Bài tập 2 — RWO khác node

Pod A ở Node A đang mount PVC RWO từ disk chỉ cho attach một node. Pod B ở Node B cũng dùng PVC ấy. Sự cố nào có thể xuất hiện?

**Gợi ý đáp án:** Pod B có thể Pending/ContainerCreating do `Multi-Attach` hoặc `FailedAttachVolume`; volume đang attach Node A. Không force detach khi chưa xác minh writer cũ dừng an toàn.

### Bài tập 3 — RWOP khác RWO

Hai Pod muốn dùng cùng PVC trên **chính một node**. Mode nào được thiết kế để ngăn Pod thứ hai?

**Gợi ý đáp án:** `ReadWriteOncePod` trên CSI driver/cluster hỗ trợ. RWO không đảm bảo độc quyền theo Pod.

### Bài tập 4 — Read-only có vượt RWOP không?

Pod A mount PVC RWOP read-write. Pod B có `volumeMounts.readOnly: true`, cũng tham chiếu PVC đó. Pod B được phép chạy đồng thời không?

**Gợi ý đáp án:** Không theo mục tiêu RWOP. `readOnly` không bỏ giới hạn **một Pod** sử dụng cùng PVC.

### Bài tập 5 — ROX dùng cho model files

Ba Pod inference trên ba node cần đọc cùng một mô hình ML và không cập nhật file. Mode nào nên xem xét?

**Gợi ý đáp án:** `ReadOnlyMany` nếu backend/CSI hỗ trợ; với dữ liệu phân phối qua image hoặc object store cũng có thể có phương án phù hợp. Readers nên mount read-only.

### Bài tập 6 — ROX có một writer ẩn?

Bạn có PVC ROX và muốn một Pod cập nhật file trong khi hai Pod khác tiếp tục mount ROX cùng volume ở node khác. Kubernetes có tự hỗ trợ mô hình “một writer, nhiều reader” chỉ nhờ ROX không?

**Gợi ý đáp án:** Không. ROX mô tả nhiều node mount read-only; workflow publish/snapshot hoặc backend cụ thể phải xử lý cập nhật. Không tự tổ hợp access modes để suy ra concurrent writer.

### Bài tập 7 — RWX và shared upload

Ba frontend trên ba node cần tạo file upload trong cùng thư mục. Access mode nào phù hợp về **khả năng mount**?

**Gợi ý đáp án:** RWX trên shared filesystem có hỗ trợ. Cần xử lý unique file names, locking, consistency và throughput; có thể cân nhắc object storage.

### Bài tập 8 — RWX và hai PostgreSQL writers

Hai PostgreSQL instance cùng mở một data directory trên PVC RWX. RWX có đảm bảo transaction isolation và replication không?

**Gợi ý đáp án:** Không. Hai process có thể xung đột/corruption. Dùng mỗi database member một data volume và replication/operator đúng thiết kế.

### Bài tập 9 — Đọc PVC Pending

PVC yêu cầu RWX nhưng default StorageClass chỉ provision disk RWO. Bạn nên làm gì?

**Gợi ý đáp án:** Xác minh StorageClass/CSI có loại shared filesystem RWX nào được phê duyệt; thay thiết kế hoặc chọn backend hỗ trợ. Không sửa nhãn PV hoặc làm giả RWX.

### Bài tập 10 — Default StorageClass

Manifest PVC bỏ `storageClassName`. Có thể chắc nó không dùng StorageClass nào không?

**Gợi ý đáp án:** Không. Nó có thể dùng default StorageClass tùy cluster. `storageClassName: ""` khác với bỏ trường và thường dùng để yêu cầu không có class trong kịch bản bind PV tĩnh.

### Bài tập 11 — `WaitForFirstConsumer`

PVC của StorageClass `WaitForFirstConsumer` đang Pending trước khi tạo Pod. Điều đó luôn là lỗi?

**Gợi ý đáp án:** Không. Provision/binding có thể được hoãn cho tới khi có Pod để xét topology. Tạo consumer hợp lệ và xem Events/scheduler trước khi kết luận lỗi.

### Bài tập 12 — Zone mismatch

PV Bound có node affinity chỉ cho zone-a; Pod bắt buộc schedule ở zone-b. CPU zone-b vẫn còn dư. Vì sao Pod Pending?

**Gợi ý đáp án:** Storage topology không phù hợp node constraints. Cần chọn node hợp lệ hoặc migration/replication dữ liệu; không sửa zone labels giả.

### Bài tập 13 — PVC Bound nhưng FailedMount

PVC đã Bound, Pod có nodeName, Events báo `FailedMount` và backend NFS không reachable. Có nên đổi RWO thành RWX ngay không?

**Gợi ý đáp án:** Không. Đây có thể là route/firewall/server/mount target/permissions. Kiểm tra CSI/node logs và network/storage backend, không suy mode sai chỉ từ FailedMount.

### Bài tập 14 — `readOnly: true`

PVC RWO được Pod mount với `volumeMounts.readOnly: true`. Có thể mount cùng PVC read-write trên node khác nhờ field này không?

**Gợi ý đáp án:** Không. readOnly giới hạn mount của container, không chuyển access mode RWO thành ROX/RWX nhiều node.

### Bài tập 15 — VolumeMode

PVC khai báo `volumeMode: Block` nhưng Pod dùng `volumeMounts` như filesystem. Điều gì cần xem?

**Gợi ý đáp án:** Raw block volume dùng cấu trúc mapping riêng như `volumeDevices`, không giống filesystem mount. Cần hiểu driver, format/mount, dữ liệu và quyền; không thử trực tiếp trên disk có dữ liệu thật.

### Bài tập 16 — RWOP khi rolling update

Deployment một replica dùng PVC RWOP. Với RollingUpdate, controller tạo Pod mới khi Pod cũ còn chạy. Pod mới có thể Pending không?

**Gợi ý đáp án:** Có. RWOP không cho Pod mới dùng cùng PVC trước khi Pod cũ release. Cần chiến lược update/lifecycle phù hợp như stop-then-start có kiểm soát và đảm bảo data flush.

### Bài tập 17 — StatefulSet có ba PVC RWOP

StatefulSet ba ordinal dùng `volumeClaimTemplates` RWOP. Ba Pod có được Running đồng thời không?

**Gợi ý đáp án:** Có thể, vì mỗi Pod dùng **PVC riêng**. RWOP giới hạn mỗi PVC một Pod, không giới hạn cả cluster chỉ có một Pod.

### Bài tập 18 — PVC retention khác reclaim

StatefulSet bị scale down và chính sách PVC retention giữ PVC. `PV.reclaimPolicy: Delete` có lập tức xóa backend disk không?

**Gợi ý đáp án:** Không chỉ vì scale down nếu PVC vẫn còn. Reclaim policy được xét khi PVC bị xóa/PV Released theo lifecycle. Hai chính sách khác lớp, không thay backup.

### Bài tập 19 — Delete và Retain

Bạn xóa một PVC lab với PV reclaim `Delete`. Điều gì có thể xảy ra với dữ liệu?

**Gợi ý đáp án:** Controller/provisioner có thể xóa backend volume và dữ liệu. Với `Retain` có thể giữ volume nhưng vẫn cần quản trị, bảo mật và chi phí. Không xóa PVC production thiếu backup/approval.

### Bài tập 20 — Backup

Một database dùng RWOP, PVC không bị xóa khi Pod restart. Có thể coi là đủ cho backup/DR không?

**Gợi ý đáp án:** Không. RWOP chỉ kiểm soát mounting; cần backup/PITR/snapshot nhất quán, restore tests, key management và RPO/RTO.

### Bài tập 21 — RWX permissions

Hai Pod RWX trên hai node nhìn cùng file, nhưng Pod B nhận `Permission denied`. Có cần cấp quyền `777` cho toàn share?

**Gợi ý đáp án:** Không. Kiểm tra UID/GID, `fsGroup`, ACL, NFS `root_squash`, CSI mount options và ownership; dùng least privilege theo runbook.

### Bài tập 22 — Node unreachable và force-detach

Pod database cũ trên node unreachable vẫn có thể đang ghi disk, Pod mới bị Multi-Attach. Có nên force-detach volume và khởi động Pod mới để giảm downtime ngay?

**Gợi ý đáp án:** Không khi chưa xác nhận **fencing**/writer cũ dừng. Cần quy trình recovery backend/application, tránh hai writer và data corruption.

### Bài tập 23 — PV có nhiều modes

PV hiển thị hỗ trợ cả RWO và ROX. Có thể mặc định một Node A mount RW trong khi Node B mount RO cùng lúc không?

**Gợi ý đáp án:** Không. Modes là khả năng, không đồng nghĩa được dùng đồng thời theo từng mode; kiểm tra semantics driver/backend và mô hình cấp phát.

### Bài tập 24 — HPA tăng nhưng PVC không đổi

Deployment có một PVC RWO, HPA tăng 1 lên 10 Pods. Tại sao scale replicas chưa chắc tăng throughput?

**Gợi ý đáp án:** Pod mới có thể Pending do attach/topology hoặc cùng node cùng ghi gây contention/corruption; storage không scale cùng CPU. Cần tách state, thêm backend storage/replication đúng.

### Bài tập 25 — RWX có thể dùng khi không có CSI?

Bạn nghe “Kubernetes hỗ trợ RWX” và muốn tạo PVC RWX trên mọi cluster. Điều gì quyết định kết quả?

**Gợi ý đáp án:** Storage driver/provisioner và backend cụ thể hỗ trợ RWX hay không. Kubernetes định nghĩa access mode API nhưng không tự cung cấp shared filesystem.

### Bài tập 26 — Data ở sai đường dẫn

Ứng dụng có PVC mount tại `/data` nhưng ghi file vào `/tmp/report.csv` trong container. Pod bị xóa và file mất. Có phải PVC bị hỏng?

**Gợi ý đáp án:** Không nhất thiết. File ở `/tmp` không thuộc mountPath PVC có thể là container filesystem/ephemeral storage. Phải xem app paths và volume mounts.

### Bài tập 27 — RWOP có đủ cho singleton database?

DB singleton dùng RWOP, volume chỉ được một Pod mount. Có thể bỏ hoàn toàn leader election/fencing, graceful shutdown và recovery không?

**Gợi ý đáp án:** Không. RWOP giảm rủi ro concurrent mounting nhưng application recovery, fencing/node failure, consistency và backup vẫn phải được thiết kế.

### Bài tập 28 — ROX, RBAC và quyền đọc

Dataset chứa bí mật được mount ROX cho nhiều Pod. Có phải read-only nghĩa mọi Pod không thể lấy cắp dữ liệu?

**Gợi ý đáp án:** Không. Read-only cấm ghi theo mount nhưng vẫn cho đọc. Phải kiểm soát ai được tạo Pod tham chiếu PVC, encryption, permissions và audit.

### Bài tập 29 — Khi nào không nên dùng PVC?

Một stateless API chỉ cần cache có thể tái tạo, mọi state nằm ở managed database. Có cần PVC RWX để có thể chạy ba replicas không?

**Gợi ý đáp án:** Không. Dùng ephemeral storage như `emptyDir` phù hợp nếu cache mất không sao, hoặc bỏ local persistence; giữ storage bền vững ở service chuyên dụng.

### Bài tập 30 — Lựa chọn tổng hợp

Bạn thiết kế một hệ thống gồm: database cluster ba member, API frontend năm replicas, model dataset chỉ đọc trên nhiều node và batch worker xuất file cho nhiều consumers. Chọn mô hình storage?

**Gợi ý đáp án:** Database mỗi member PVC RWO/RWOP riêng + replication; frontend stateless hoặc object store; model dataset ROX/snapshot hoặc image/object store; batch output có thể dùng RWX nếu POSIX shared filesystem cần thiết, hoặc object storage với idempotency. Mọi lựa chọn cần xác minh driver, topology, consistency và backup.

## 17. Checklist vận hành và tổng kết

### 17.1. Trước khi chọn access mode

- [ ] Xác định dữ liệu **thật sự cần bền qua Pod restart** hay không.
- [ ] Xác định **số Pod** và **số node** cần mount **đồng thời**.
- [ ] Biết workload cần chỉ đọc, ghi độc quyền, hay nhiều writers.
- [ ] Phân biệt **một node** của RWO với **một Pod** của RWOP.
- [ ] Không dùng RWX để thay database replication hoặc locking.
- [ ] Kiểm tra StorageClass/CSI/backend hỗ trợ mode thực tế.
- [ ] Kiểm tra `volumeMode: Filesystem/Block` và mount schema tương ứng.
- [ ] Đánh giá node/zone topology, capacity, quota, snapshot và encryption.
- [ ] Có backup/restore plan, không coi PVC retention là backup.
- [ ] Có owner/approval cho StorageClass và PVC/volume data.

### 17.2. Trước khi khai báo PVC trong manifest

- [ ] `spec.accessModes` đúng nhu cầu, không chỉ “mode mạnh nhất”.
- [ ] `resources.requests.storage` phù hợp thực tế và quota.
- [ ] `storageClassName` đúng class được phép; hiểu default và chuỗi rỗng.
- [ ] `volumeMode` tương ứng với filesystem hoặc block device.
- [ ] Pod tham chiếu **PVC cùng namespace** và mount đúng đường dẫn.
- [ ] `volumeMounts.readOnly` được đặt khi container chỉ cần đọc.
- [ ] Quyền file UID/GID/`fsGroup`/ACL phù hợp CSI/backend.
- [ ] Với StatefulSet, mỗi ordinal dùng PVC của nó; không vô tình share data directory.
- [ ] Với Deployment singleton + RWOP, có kế hoạch RollingUpdate/`Recreate`/graceful shutdown.
- [ ] Không commit secret/storage credentials trong manifest.

### 17.3. Khi Pod Pending hoặc FailedMount

- [ ] Xem `kubectl describe pvc` và Events, xác định Bound/Pending.
- [ ] Xem `kubectl describe pod` để tách FailedScheduling/FailedAttach/FailedMount.
- [ ] Xem `spec.nodeName`, PV nodeAffinity và StorageClass binding mode.
- [ ] Xem accessModes PVC/PV và driver capability.
- [ ] Kiểm tra Pod cũ/node cũ đang sử dụng volume trước khi điều tra Multi-Attach.
- [ ] Với RWOP, kiểm tra Pod khác đang giữ PVC; không ép contender chạy song song.
- [ ] Với RWX, kiểm tra network share, mount target, permissions và backend health.
- [ ] Không xóa PV/PVC, VolumeAttachment hoặc force-detach khi chưa có runbook/approval.
- [ ] Nếu Pod Running nhưng app lỗi, xem mountPath, file permissions, disk full và app logs.
- [ ] Sau sửa, xác nhận ứng dụng **thật sự đọc/ghi đúng dữ liệu** chứ không chỉ PVC Bound.

### 17.4. Khi scale hoặc cập nhật workload

- [ ] Tính xem replicas mới có dùng **chung PVC** hay có PVC riêng.
- [ ] Đánh giá Pod placement across nodes/zones, volume attach limits và latency.
- [ ] Với RWO, không dựa vào giả định “một Pod” để tránh writer concurrency.
- [ ] Với RWOP, không cho Pod mới mount trước khi owner cũ release an toàn.
- [ ] Với RWX, tải ghi đồng thời có cần locks/idempotency không.
- [ ] Với ROX, quy trình phát hành version dữ liệu và cache invalidation ra sao.
- [ ] Theo dõi PVC/PV, CSI metrics, backend IOPS/capacity và application latency.
- [ ] Có migration/rollback/backup trước khi đổi kiến trúc storage.
- [ ] Không chỉnh PV accessModes bằng tay để “sửa backend” khi driver không hỗ trợ.

### 17.5. Bảng ghi nhớ cuối

| Câu hỏi | Trả lời ngắn |
| --- | --- |
| **RWO là mấy Pod?** | Có thể **nhiều Pod cùng một node**; không độc quyền Pod |
| **ROX là gì?** | **Nhiều node đọc**, không cho phép writer theo mode read-only |
| **RWX là gì?** | **Nhiều node đọc/ghi**, nhưng app tự xử lý concurrency |
| **RWOP là gì?** | **Một Pod sử dụng PVC** trên cluster khi CSI hỗ trợ |
| **RWO + hai node cùng RW?** | Thường không, có thể gặp Multi-Attach |
| **`readOnly: true` ở volumeMount?** | Chỉ làm mount container read-only; không đổi PVC access mode |
| **PVC Bound = Pod Running?** | Không. Còn scheduling, attach, mount, permissions, runtime |
| **StorageClass hỗ trợ mode nào?** | Phải kiểm tra CSI/provisioner/backend, không đoán từ tên |
| **RWOP thay fencing/backup?** | Không. Chỉ kiểm soát Pod mounting |
| **RWX thay database replication?** | Không. Shared filesystem khác replicated state |
| **PVC giữ lại = backup?** | Không. Cần snapshot/backup nhất quán và restore tests |

**Kết luận:** Access mode của PV/PVC mô tả **cách Kubernetes yêu cầu và tổ chức sử dụng volume**, chứ không trực tiếp quyết định toàn bộ khả năng bền vững, nhất quán và bảo mật dữ liệu. **RWO là một node**, **ROX cho nhiều node đọc**, **RWX cho nhiều node đọc/ghi**, còn **RWOP là một Pod dùng volume** khi CSI hỗ trợ. Đặc biệt, **RWO không bảo đảm một Pod duy nhất**, và **RWX không tự xử lý hai writers**.

Trong vận hành Kubernetes, hãy chọn mode từ **nhu cầu dữ liệu thật**, đối chiếu **StorageClass/CSI/backend**, kiểm tra **PVC/PV binding, scheduling, topology, attach/mount và permissions**, đồng thời quản lý **backup/retention/reclaim**, fencing và ứng dụng. Khi triển khai, rolling update, autoscaling hoặc khắc phục sự cố workload có trạng thái, hiểu đúng bốn access modes giúp bạn giữ trạng thái mong muốn của cluster mà vẫn tránh mount nhầm volume, dữ liệu hỏng và xóa nhầm tài nguyên lưu trữ.







