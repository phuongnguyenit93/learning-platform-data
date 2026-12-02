# Phân biệt lưu trữ bền vững, nhân bản dữ liệu và bản sao lưu có thể phục hồi

## Mục tiêu bài học

Trong module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, người học nắm cơ chế điều phối Kubernetes từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload theo **trạng thái mong muốn** và nguyên tắc **vận hành an toàn**.

Ở chương **Lưu trữ bền vững**, một nhầm lẫn rất nguy hiểm là coi ba câu sau có cùng ý nghĩa:

1. **Dữ liệu còn sau khi Pod bị thay thế**: có lưu trữ bền vững.
2. **Một node/đĩa hỏng nhưng hệ thống vẫn phục vụ**: có khả năng chịu lỗi, thường nhờ nhân bản dữ liệu và cơ chế failover.
3. **Người dùng xóa nhầm dữ liệu hôm qua, hôm nay vẫn khôi phục được bản đúng**: có bản sao lưu và quy trình phục hồi đáng tin cậy.

Ba mục tiêu trên **liên quan nhưng không thay thế nhau**. Một PVC có `Bound` chưa chắc được nhân bản; một hệ thống có ba replica chưa chắc có backup; một snapshot được tạo thành công chưa chắc là bản sao lưu có thể **khôi phục độc lập** khi cả storage backend gặp sự cố.

Sau bài học, bạn có thể:

- Phân biệt **persistence**, **replication/high availability** và **backup/recovery** theo mục tiêu, cơ chế, phạm vi lỗi và cách kiểm chứng.
- Giải thích vai trò của `Pod`, `PersistentVolumeClaim` (PVC), `PersistentVolume` (PV), `StorageClass`, CSI driver, StatefulSet và hệ thống lưu trữ phía dưới.
- Hiểu vì sao Kubernetes **reconcile lại Pod** không đồng nghĩa Kubernetes tự hoàn nguyên dữ liệu ứng dụng.
- Phân biệt replica của **Pod**, replica của **storage backend**, replica ở **tầng ứng dụng** và bản sao độc lập có thể phục hồi.
- Phân tích lỗi phần cứng, zone, dữ liệu bị ghi sai/xóa nhầm, mã hóa tống tiền, lỗi schema và rủi ro xóa PVC/PV.
- Giải thích **RPO**, **RTO**, failure domain, consistency, snapshot, point-in-time recovery (PITR), retention và immutable/offsite backup.
- Thiết kế kiểm thử restore định kỳ: cấp volume mới, phục hồi bản có trước, kiểm chứng nội dung và ứng dụng, đo thời gian phục hồi.
- Thực hành an toàn với dữ liệu giả trong một namespace lab: dữ liệu sống qua Pod recreation, xuất một bản copy ra ngoài PVC nguồn, giả lập ghi đè sai và khôi phục **sang một PVC khác**.

> **Cảnh báo vận hành:** Xóa PVC có thể dẫn đến xóa backend volume nếu PV có `persistentVolumeReclaimPolicy: Delete`. Không xóa, patch, force-detach, thay `claimRef` hoặc gỡ finalizer của PV/PVC sản xuất để thử bài. Lab này chỉ dùng dữ liệu giả, StorageClass được phê duyệt và tài nguyên riêng do bạn sở hữu. Một bản sao duy nhất trên laptop hoặc PVC thứ hai **không đạt chuẩn backup production** nếu thiếu bảo vệ độc lập, encryption, retention và kiểm thử khôi phục.

## 1. Ba câu hỏi khác nhau về cùng một dữ liệu

Giả sử ứng dụng quản lý đơn hàng chạy trong Kubernetes, lưu dữ liệu vào một PVC.

### 1.1. Câu hỏi A: Pod bị xóa, dữ liệu còn không?

```text
T0  Pod orders-0 đang ghi /data/orders.db vào PVC
T1  Pod bị thay thế do rollout hoặc node bảo trì
T2  Pod mới mount lại cùng PVC/PV
T3  Dữ liệu cũ còn truy cập được nếu backend và filesystem vẫn khỏe
```

Đây là **lưu trữ bền vững (persistence)**. Nó tách tuổi thọ dữ liệu ra khỏi vòng đời của container/Pod. Nó không khẳng định đĩa có nhiều bản sao hay việc xóa nhầm có thể đảo ngược.

### 1.2. Câu hỏi B: Một thành phần bị hỏng, còn một bản phục vụ không?

```text
Replica dữ liệu A ── đồng bộ/nhân bản ──> Replica dữ liệu B
    node/đĩa A hỏng                            B được dùng để failover
```

Đây là **nhân bản dữ liệu (replication)** và/hoặc một phần của kiến trúc **high availability (HA)**. Tác dụng chính là giảm gián đoạn hoặc mất dữ liệu khi một thành phần/failure domain bị hỏng, theo mức nhất quán và cơ chế failover đã thiết kế.

Nếu người dùng gửi câu lệnh `DELETE FROM orders` hợp lệ nhưng sai ý định, thay đổi đó có thể **được nhân bản sang B rất nhanh**. Replication không tự cho phép quay lại dữ liệu ngày hôm qua.

### 1.3. Câu hỏi C: Dữ liệu đúng tại 10 giờ sáng hôm qua còn không?

```text
Nguồn dữ liệu hiện tại ── tạo backup theo lịch/PITR ──> Bản khôi phục có mốc thời gian
       hôm nay bị xóa nhầm                         chọn mốc trước khi xóa
                                                   khôi phục + kiểm tra
```

Đây là **backup và recovery**. Mục tiêu là có một **bản sao hoặc chuỗi bản sao được bảo vệ**, đủ độc lập để tạo lại dữ liệu tại một mốc hợp lệ theo yêu cầu và thực sự được **thử phục hồi**.

Sao chép một file một lần, thấy snapshot ở trạng thái Ready hoặc có object tên `backup-2026` **chưa đủ** để tuyên bố “đã có backup có thể khôi phục”.

### 1.4. Bảng phân biệt cốt lõi

| Tiêu chí | Lưu trữ bền vững | Nhân bản dữ liệu | Backup có thể phục hồi |
| --- | --- | --- | --- |
| Mục tiêu chính | Giữ dữ liệu qua thay thế Pod/container | Chịu lỗi và duy trì khả dụng, giảm mất dữ liệu khi thành phần hỏng | Phục hồi dữ liệu đúng từ một mốc đã chọn |
| Đơn vị điển hình | PVC/PV, volume backend | Nhiều volume/replica/node/zone hoặc database replicas | Backup objects/files, snapshot + logs, bản sao độc lập |
| Khi xóa một Pod | Volume vẫn có thể dùng lại | Replica có thể vẫn phục vụ | Bản backup không phụ thuộc Pod hiện tại |
| Khi một disk hỏng | Phụ thuộc backend, có thể mất dữ liệu | Có thể chịu lỗi nếu replica ở failure domain khác | Có thể khôi phục nếu backup độc lập còn dùng được |
| Khi người dùng xóa nhầm bản ghi | Thay đổi được ghi bền vững | Thường nhân bản cả thao tác xóa | Có thể quay lại trước thời điểm xóa nếu có mốc giữ lại |
| Khi ransomware mã hóa dữ liệu | Dữ liệu mã hóa cũng được ghi xuống volume | Có thể nhân bản dữ liệu đã bị mã hóa | Cần bản sạch được bảo vệ khỏi sửa/xóa, có quy trình restore |
| Khi cluster bị xóa | PVC/PV và backend có thể bị ảnh hưởng | Replica cùng cluster có thể cùng mất | Cần bản backup ngoài cùng failure domain/tài khoản khi yêu cầu |
| Kiểm tra quyết định | Thay Pod rồi đọc lại dữ liệu | Mô phỏng hỏng replica và quan sát failover/consistency | Thực sự restore tới môi trường mới và đối chiếu dữ liệu |
| Sai lầm nguy hiểm | “Persistent = đã được backup” | “Có 3 replica = có 3 bản backup” | “Backup job exit 0 = phục hồi được” |

**Một hệ thống production có dữ liệu quan trọng thường cần kết hợp cả ba**, với mục tiêu RPO/RTO và cách bảo vệ khác nhau.

## 2. Kubernetes quản lý trạng thái mong muốn, không tự đảo ngược dữ liệu

Kubernetes rất giỏi đưa **tài nguyên điều phối** về trạng thái mong muốn:

- Deployment controller tạo Pod thay thế nếu thiếu replica.
- StatefulSet quản lý danh tính Pod và volume claims theo thiết kế.
- Scheduler chọn node phù hợp.
- CSI components cấp, gắn và mount volume.
- Service/EndpointSlice điều hướng traffic đến Pod backend phù hợp.

Nhưng các controller này không tự biết rằng:

- Một bảng database vừa bị xóa nhầm.
- Một migration schema đã làm mất dữ liệu.
- Một batch job vừa ghi dữ liệu sai vào mọi bản sao.
- Một filesystem bị mã hóa bởi thông tin xác thực bị lộ.
- Bản dữ liệu lúc 09:55 tốt hơn bản dữ liệu lúc 10:02.

```mermaid
flowchart TD
    A["Desired state: StatefulSet replicas=3"]
    B["Kubernetes controllers\nrecreate Pod/attach PVC"]
    C["Pod A / PVC A"]
    D["Pod B / PVC B"]
    E["Pod C / PVC C"]
    F["Ứng dụng/DB tự xử lý\nreplication và consistency"]
    G["Backup system + restore drills\nlưu bản theo thời điểm"]
    A --> B
    B --> C
    B --> D
    B --> E
    C --> F
    D --> F
    E --> F
    F -. "sao lưu có kiểm chứng" .-> G
```

Ba PVC riêng có thể là điều kiện để ba Pod stateful chạy ổn định. **Chúng không tự hình thành ba replica dữ liệu nhất quán**. Cần giao thức replication hoặc storage backend có khả năng nhân bản thực sự.

### 2.1. Pod replica không phải data replica

Deployment có:

```yaml
spec:
  replicas: 3
```

Điều đó chỉ yêu cầu ba Pod. Nếu chúng dùng:

- **Cùng một PVC RWO**: có thể gặp Multi-Attach trên nhiều node; dù mount được, nhiều writer có thể làm hỏng dữ liệu.
- **Ba PVC riêng**: ba volume có dữ liệu riêng, không tự đồng bộ.
- **Một PVC RWX**: nhiều Pod có thể cùng truy cập filesystem, nhưng đó là **một nguồn dữ liệu logic**, không chứng minh có backup.
- **Một database cluster**: số replica và tính nhất quán phụ thuộc cấu hình database, leader election, quorum và cơ chế lưu log.

Đừng lấy số `READY` của Deployment hay StatefulSet làm chỉ số số bản sao dữ liệu hợp lệ.

### 2.2. PV/PVC chỉ định volume, không định nghĩa chất lượng bảo vệ

Một PVC:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: orders-data
  namespace: orders
spec:
  storageClassName: approved-ssd
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 20Gi
```

chỉ mô tả **nhu cầu và lớp lưu trữ**. Nó không cho biết:

- Backend đang nhân bản 2, 3 hay 0 bản.
- Replica có nằm ở nhiều availability zones không.
- Replica được đồng bộ **synchronous** hay **asynchronous**.
- Có immutable backup, offsite backup hoặc object lock không.
- Bản backup gần nhất lúc nào và restore có thành công không.
- Khi lỗi backend, mất bao nhiêu dữ liệu (RPO thực tế) và phục hồi trong bao lâu (RTO).

Những bảo đảm này đến từ **backend/CSI driver, policy tổ chức và vận hành ứng dụng**, cần kiểm tra tài liệu platform và kết quả drill.

## 3. Persistence: dữ liệu sống qua Pod, nhưng phải hiểu vòng đời PVC

### 3.1. Từ Pod đến volume

Manifest Pod thường mount PVC:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-demo
  namespace: orders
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
        claimName: orders-data
```

Kubernetes tìm PVC `orders/orders-data`, PVC bind với một PV phù hợp, và CSI/kubelet phối hợp mount volume cho Pod.

Nếu Pod bị xóa rồi tạo lại:

```text
Pod cũ ──> PVC orders-data ──> PV pvc-... ──> backend volume
    X
Pod mới ──> PVC orders-data ──> cùng PV ─────> cùng dữ liệu nếu backend còn tốt
```

Đây là cơ chế chính cho persistence. Tuy nhiên Pod mới vẫn có thể `Pending` hoặc `ContainerCreating` nếu storage topology, access mode, driver, detach/attach hoặc permissions không phù hợp.

### 3.2. Xóa Pod, PVC, PV và backend volume không giống nhau

| Hành động | Điều thường xảy ra | Rủi ro |
| --- | --- | --- |
| Xóa container/Pod | Pod/container được tạo lại theo controller; PVC có thể vẫn giữ | Tốn thời gian attach/mount, lỗi consistency nếu app chưa flush |
| Xóa Deployment | Pod biến mất; PVC độc lập thường vẫn còn | Tool uninstall/prune có thể có cấu hình xóa thêm claim |
| Scale StatefulSet xuống | Một số Pod bị xóa; PVC retention phụ thuộc policy/API | Nếu cấu hình tự xóa PVC theo scale-down, dữ liệu có thể bị thu hồi |
| Xóa PVC | Binding kết thúc; PV theo reclaim policy | **Có thể xóa backend volume và dữ liệu** |
| Xóa PV | Thay đổi đại diện volume và cơ chế reclaim/finalizer | Có thể làm volume mồ côi hoặc thay đổi cleanup |
| Xóa disk ở cloud console | Dữ liệu backend có thể mất dù Kubernetes object còn tồn tại | Lỗi mount, mất dữ liệu |
| Xóa namespace | Xóa các resource namespaced, **bao gồm PVC** | Có thể kích hoạt `Delete` hàng loạt |

Khi PV có `persistentVolumeReclaimPolicy: Delete`, xóa PVC có thể khiến provisioner xóa luôn backend volume. Với `Retain`, backend vẫn tồn tại để xử lý nhưng **không mặc nhiên được sao lưu**.

### 3.3. Đọc reclaim policy trên PV thật

```bash
kubectl get pvc -n YOUR_NAMESPACE
kubectl describe pvc YOUR_CLAIM -n YOUR_NAMESPACE

# Sau khi biết PVC.spec.volumeName:
kubectl get pv YOUR_PV \
  -o jsonpath='{.spec.persistentVolumeReclaimPolicy}{"\n"}'
```

`StorageClass.reclaimPolicy` là một nguồn cấu hình để tạo PV động; **PV.spec.persistentVolumeReclaimPolicy** thực tế mới là giá trị cần xác nhận trước cleanup. Không suy từ tên StorageClass hoặc từ PV của claim khác.

**Không gỡ `kubernetes.io/pvc-protection` hoặc CSI finalizers để ép xóa resource** khi còn Pod sử dụng hoặc driver/backend đang dọn dữ liệu. Một thao tác sửa metadata làm object biến mất không chứng minh backend được thu hồi an toàn.

### 3.4. Persistence có thể mạnh hoặc yếu tùy loại storage

| Backend | Persistence qua Pod replacement | Khả năng chịu lỗi |
| --- | --- | --- |
| Local PV trên một node/disk | Có thể còn khi Pod được tạo lại trên node ấy | Node/disk hỏng có thể làm volume không dùng được |
| Network block disk theo một zone | Có thể detach/attach tới node khác trong zone hỗ trợ | Không tự bảo đảm sống qua mất toàn zone |
| Multi-zone replicated storage | Có thể chịu lỗi zone theo thiết kế | Phụ thuộc replication/quorum/failover và hợp đồng platform |
| Shared network filesystem | Cho phép một hoặc nhiều Pod mount tùy access mode | Cần kiểm tra kiến trúc HA và backup của storage server |
| Object storage làm đích backup | Phục vụ bản sao lưu/khôi phục nếu được thiết kế đúng | Không thay vai trò của POSIX PVC; cần versioning/immutability và kiểm thử |

Tên StorageClass `premium`, `fast` hay `replicated` không phải bằng chứng. Phải biết **failure domain thật** và cơ chế backend.

## 4. Replication: sao chép dữ liệu đang hoạt động để chịu lỗi

Replication thường duy trì nhiều bản dữ liệu đang được cập nhật, với mục tiêu duy trì khả dụng và/hoặc giảm mất dữ liệu khi thành phần hỏng.

### 4.1. Replication ở tầng storage và tầng ứng dụng

**Storage-level replication** do backend/driver điều phối:

```text
Một PV / một volume logic
        |
        +--> bản vật lý 1 trên node/đĩa A
        +--> bản vật lý 2 trên node/đĩa B
        +--> bản vật lý 3 trên node/đĩa C
```

Kubernetes có thể chỉ nhìn thấy **một PV**; ba bản vật lý là chi tiết storage platform. Nó không tự tạo ba PVC cho ứng dụng.

**Application-level replication** do database/ứng dụng điều phối:

```text
Database Pod leader + PVC riêng
      |
      +-- WAL/log replication --> follower 1 + PVC riêng
      +-- WAL/log replication --> follower 2 + PVC riêng
```

Lúc này mỗi Pod thường có **PVC riêng**, còn giao thức database quyết định bản ghi nào được xác nhận, commit, replicate và có thể failover.

### 4.2. Replication đồng bộ và bất đồng bộ

| Cơ chế | Cách hiểu | Ưu điểm | Đánh đổi/rủi ro |
| --- | --- | --- | --- |
| **Synchronous** | Ghi thường chỉ được xác nhận sau khi điều kiện về các bản sao/quorum đã thỏa | Giảm khả năng mất write đã được xác nhận trong fault model đã thiết kế | Tăng latency và phụ thuộc mạng/quorum; sự cố có thể chặn write |
| **Asynchronous** | Bản nguồn có thể xác nhận trước khi replica nhận kịp | Latency thường thấp hơn, phù hợp liên vùng xa | Replica có thể **lag** và mất các write gần nhất khi failover |
| **Semi-synchronous/quorum variants** | Cần một số replica xác nhận hoặc kết hợp chính sách | Cân bằng availability/consistency | Phụ thuộc chi tiết product, không bảo đảm chỉ từ tên cơ chế |

**Không coi “synchronous” là RPO=0 cho mọi thảm họa.** Bảo đảm thật phụ thuộc nơi ack, durability của replica, fsync, quorum, network partitions, split-brain prevention và failure model.

### 4.3. Quorum và split-brain

Một hệ thống replication cần tránh hai writer độc lập cùng tin mình là leader khi cluster bị chia mạng.

```mermaid
flowchart TB
    W["Client writes"]
    L["Leader / primary"]
    R1["Replica 1"]
    R2["Replica 2"]
    Q["Quorum / fencing / leader election\nphụ thuộc hệ thống dữ liệu"]
    W --> L
    L --> R1
    L --> R2
    Q -. "kiểm soát quyền ghi" .-> L
```

Nếu không có cơ chế quorum/fencing đúng, replication thậm chí có thể làm phục hồi khó hơn vì các bản sao phân kỳ. StatefulSet danh tính ổn định **không thay** leader election của database.

### 4.4. Replica placement phải thực sự tách failure domain

Ba Pod trên **cùng node** hoặc ba volume trên **cùng thiết bị vật lý** không giúp chịu lỗi node/disk. Tương tự, ba bản sao cùng zone không tự chịu được sự cố zone.

Trong Kubernetes có thể dùng:

- Pod anti-affinity hoặc `topologySpreadConstraints` để phân tán Pod.
- StorageClass `allowedTopologies`, `volumeBindingMode` và backend replication settings.
- Lập kế hoạch node pools, zones, khu vực và network failure modes.
- Theo dõi vị trí Pod **và vị trí dữ liệu thật** — không chỉ nhìn `kubectl get pods -o wide`.

Một Pod trải sang zone B không bảo đảm volume backend cũng ở zone B hoặc replica data của nó độc lập. **Kiến trúc lưu trữ và scheduler phải được kiểm tra cùng nhau.**

### 4.5. Replica cũng có thể sao chép lỗi rất nhanh

```text
10:00  Database có các đơn hàng đúng trên A, B, C
10:01  Script sai chạy DELETE không có WHERE trên leader A
10:01  Delete được nhân bản sang B và C
10:02  Tất cả replica "healthy", nhưng dữ liệu đã bị mất ở tầng logic
```

Replication giúp có nhiều bản **của trạng thái hiện tại**; nó không tự cung cấp mốc lịch sử sạch. Điều tương tự xảy ra với:

- Bug ứng dụng ghi dữ liệu sai.
- Migration schema phá trường.
- Tài khoản quản trị bị chiếm quyền.
- Ransomware mã hóa file rồi đồng bộ.
- Logic sự kiện sai được replay vào mọi replica.

**Đây là lý do replication không thay thế backup.**

## 5. Backup và recovery: bảo vệ một thời điểm có thể quay lại

Một backup tốt phải đáp ứng một chuỗi câu hỏi:

1. **Sao lưu những gì?** Dữ liệu ứng dụng, schema, transaction logs, metadata PV/PVC, Kubernetes manifests, secrets/cấu hình, dependencies?
2. **Lúc nào?** Điểm khôi phục nào được giữ, theo lịch hay liên tục (PITR)?
3. **Nhất quán đến đâu?** Bản sao có thể mở database/ứng dụng thành công không?
4. **Lưu ở đâu?** Có nằm ngoài failure domain/cluster/tài khoản của nguồn không?
5. **Ai có thể sửa/xóa?** Có immutable retention, encryption, key management, chống xóa nhầm/ransomware không?
6. **Phục hồi thế nào?** Có runbook, quyền, image, driver, Secret, credentials và destination?
7. **Đã thử chưa?** Có restore drill với kiểm tra dữ liệu và ứng dụng, đo RPO/RTO không?

**Chỉ khi có thể phục hồi và kiểm chứng mới nên coi chuỗi backup là đáng tin cậy.**

### 5.1. Backup vật lý/volume và backup logic

| Cách tiếp cận | Dữ liệu thu thập | Điểm mạnh | Điều cần lưu ý |
| --- | --- | --- | --- |
| File-level copy | Tệp/thư mục được chọn | Đơn giản với dữ liệu bất biến hoặc ứng dụng nhỏ | File đang được ghi có thể thiếu consistency; bỏ sót metadata |
| Filesystem/volume snapshot | Trạng thái volume tại một mốc | Tạo nhanh, hỗ trợ clone/rollback tùy driver | Có thể chỉ crash-consistent; phụ thuộc storage backend/snapshot location |
| Application logical backup | Database dump/export theo API app | Di động hơn giữa backend/version tương thích, có thể giữ schema | Cần quyền/kiểm soát transaction, restore có thể lâu |
| Physical DB backup | Bản vật lý database files theo công cụ DB | Hiệu quả cho dữ liệu lớn và PITR nếu kết hợp log | Phải theo quy tắc DB engine; copy raw file sai dễ không usable |
| Continuous log archiving/PITR | Base backup + transaction/WAL/binlog segments | Chọn mốc sát sự cố hơn, cải thiện RPO | Cần log chain đầy đủ, retention, timestamp và restore drill |
| Kubernetes resource backup | YAML/metadata/API objects được lựa chọn | Khôi phục cấu hình và desired state | **Không tự bao gồm bytes của PVC**, Secret external/IAM hoặc dữ liệu backend |

Không có công cụ duy nhất phù hợp mọi loại ứng dụng. Database giao dịch thường cần công cụ application-aware; filesystem bất biến hoặc assets có thể dùng volume/file copy phù hợp.

### 5.2. Snapshot không tự bằng backup độc lập

Ví dụ CSI VolumeSnapshot:

```text
PVC / PV / backend volume
        |
        +-- VolumeSnapshot → snapshot object / snapshot handle trên backend
```

Snapshot hữu ích khi clone/rollback nhanh. Nhưng cần hỏi:

- Snapshot **có thực sự chứa/có tham chiếu dữ liệu độc lập** với volume gốc không?
- Snapshot nằm **trên cùng storage backend/account/region** hay đã được export?
- Nếu backend volume bị xóa hoặc cả storage system mất, snapshot có còn không?
- Snapshot bị xóa theo `deletionPolicy: Delete` hay được Retain?
- Snapshot có application consistency hay chỉ crash consistency?
- Ai có thể xóa cả volume và snapshot?
- Restore sang cluster/region khác có được driver hỗ trợ không?

Nếu snapshot chỉ nằm trong **cùng failure domain** hoặc lệ thuộc cùng metadata/khóa truy cập, nó có thể không đáp ứng mục tiêu DR.

### 5.3. Crash-consistent và application-consistent

**Crash-consistent** thường tương đương trạng thái disk tại thời điểm hệ thống “bất ngờ mất điện”, có thể cần filesystem replay/database recovery. Nó **không** có nghĩa mọi transaction/ứng dụng đang ghi đã hoàn tất ở mức nghiệp vụ.

**Application-consistent** cần phối hợp với ứng dụng:

- Database flush/quiesce hoặc công cụ backup online có hiểu transaction.
- Đảm bảo transaction logs có thể replay.
- Với nhiều volume, cần đảm bảo tập snapshot có **cùng điểm logic** hoặc cơ chế phục hồi có thể ghép chúng nhất quán.
- Với message processing, cân nhắc offsets, checkpoint, idempotency và external side effects.

Ví dụ chuyển khoản ghi dữ liệu trên hai volume: snapshot volume A lúc 10:00:00 và volume B lúc 10:00:05 **không chắc** tạo trạng thái giao dịch nhất quán. Đừng chỉ nhìn cả hai snapshot ở trạng thái Ready.

### 5.4. Restore là một quy trình, không chỉ một thao tác copy

```mermaid
flowchart TD
    B["Backup artifact / snapshot / logs"]
    V["Kiểm tra checksum, quyền,\nkhóa giải mã và tính đầy đủ"]
    D["Tạo môi trường/volume mới\nđúng class/zone/permissions"]
    R["Restore dữ liệu\nreplay logs nếu cần"]
    C["Integrity checks:\nschema, counts, checksums"]
    A["Khởi động ứng dụng\nsmoke test + authorization"]
    T["Đo RPO/RTO\nký nhận phục hồi"]
    B --> V --> D --> R --> C --> A --> T
```

Không chỉ “khôi phục được Pod” là xong. Có thể tạo lại Pod bằng GitOps rất nhanh nhưng vẫn không có data. Có thể có data nhưng thiếu encryption key/IAM, ứng dụng không đọc được, schema không tương thích hoặc service không phục vụ.

## 6. RPO và RTO: hai mục tiêu phải định lượng

### 6.1. Recovery Point Objective (RPO)

**RPO** là mức **mất dữ liệu tối đa có thể chấp nhận** được quy đổi thành khoảng thời gian.

Ví dụ:

```text
10:00  Backup thành công gần nhất
10:15  Incident xảy ra
10:20  Phát hiện sự cố

Nếu chỉ có backup lúc 10:00, điểm khôi phục có thể mất các thay đổi
từ 10:00 đến thời điểm incident.
Khoảng mất dữ liệu theo mốc backup: ~15 phút.
```

Nếu nghiệp vụ cho phép tối đa **5 phút**, backup chỉ mỗi giờ không đáp ứng RPO đó. Bạn có thể cần log shipping/PITR hoặc replication kết hợp backup, với xác minh mốc dữ liệu đã durable.

**Phân biệt:** RPO là **mục tiêu thiết kế**, không phải lời bảo đảm tự phát sinh từ `replicas: 3` hoặc `StorageClass: replicated`. RPO thực tế phải đo từ **latest recoverable point** sau restore.

### 6.2. Recovery Time Objective (RTO)

**RTO** là thời gian tối đa cho phép để khôi phục dịch vụ tới mức vận hành được chấp nhận sau gián đoạn.

Ví dụ:

```text
10:15  Dịch vụ gián đoạn
10:20  Phát hiện và kích hoạt runbook
10:35  Provision cluster/volume phục hồi
10:50  Restore dữ liệu xong
11:05  Validation hoàn tất, traffic hoạt động

Thời gian từ gián đoạn đến phục hồi: 50 phút.
```

Nếu SLO/DR yêu cầu **RTO 30 phút**, quy trình trên chưa đáp ứng. Cần cải thiện detection, automation, capacity dự phòng, data transfer, key access, restore verification và chuyển traffic.

**RTO khác “thời gian chạy lệnh restore”**: bao gồm phát hiện, quyết định, chuẩn bị môi trường, dữ liệu, kiểm thử và chuyển người dùng trở lại.

### 6.3. Bảng ví dụ chọn chiến lược

| Hệ thống | RPO mục tiêu minh họa | RTO mục tiêu minh họa | Gợi ý kiến trúc cần đánh giá |
| --- | --- | --- | --- |
| Nội dung tĩnh có thể build lại | 24 giờ | 4 giờ | Source of truth + artifact backup, tự động deploy |
| CMS có bài viết thay đổi hàng giờ | 1 giờ | 2 giờ | DB logical backup + file/object backups, restore drill |
| Database đơn hàng | 5 phút | 30 phút | HA replication + continuous log archiving/PITR + offsite backup |
| Hệ thống tài chính rất nhạy cảm | Gần 0 hoặc theo hợp đồng | Rất ngắn theo SLO | Quorum/replication có bảo đảm rõ, đa failure domain, immutable backups, nhiều lớp kiểm soát |

Các con số chỉ là **ví dụ để tư duy**, không phải khuyến nghị áp dụng mặc định. RPO/RTO phải xuất phát từ yêu cầu kinh doanh, compliance, chi phí và điều kiện thực tế.

### 6.4. Replication có thể giảm RTO nhưng chưa thay backup

Failover tự động sang replica khỏe thường phục hồi dịch vụ nhanh hơn restore từ backup hàng terabyte. Nhưng nếu nguyên nhân là lỗi logic/ransomware đã được replicate, failover cũng không làm dữ liệu đúng quay lại.

Do đó một thiết kế có thể kết hợp:

```text
Active primary + replicated standby  --> phục hồi nhanh khi host/zone hỏng
                |
                +--> periodic backup / PITR logs --> khôi phục sau lỗi logic
                                            |
                                            +--> offsite immutable copy
```

Mỗi lớp giải quyết một lớp rủi ro khác nhau.

## 7. Failure domain: “nhiều bản sao” có thật sự độc lập?

Một failure domain là phạm vi có thể bị ảnh hưởng bởi **cùng một sự cố**: đĩa, host, rack, availability zone, region, storage account, cluster, tài khoản cloud hoặc hệ thống quản lý khóa.

### 7.1. Ví dụ về lỗi chung

| Hai bản sao cùng chia sẻ | Sự cố chung có thể phá cả hai |
| --- | --- |
| Cùng một disk vật lý | Disk hỏng |
| Cùng node | Node mất điện/OS corruption |
| Cùng rack/nguồn/mạng | Rack/ToR/nguồn lỗi |
| Cùng availability zone | Zone outage |
| Cùng backend storage cluster | Storage metadata/control plane hoặc backend outage |
| Cùng Kubernetes namespace | `kubectl delete namespace`, automation prune sai |
| Cùng IAM/credentials có quyền delete | Tài khoản bị chiếm có thể xóa nguồn và backup |
| Cùng region | Region outage, compliance/sự cố hạ tầng rộng |
| Cùng encryption key không có bản dự phòng | Mất hoặc revoke key khiến mọi bản dữ liệu không đọc được |

Đừng chỉ đếm bản sao. Hãy **vẽ ranh giới lỗi** của mỗi lớp, gồm cả quản trị/credentials.

### 7.2. 3-2-1 là một nguyên tắc, không phải phép màu

Một nguyên tắc backup thường dùng là **3-2-1**:

- Có ít nhất **3 bản dữ liệu** tính cả bản đang hoạt động.
- Lưu trên ít nhất **2 loại phương tiện/hệ thống độc lập** theo thiết kế phù hợp.
- Có ít nhất **1 bản sao offsite** hoặc ngoài failure domain nguồn.

Với yêu cầu chống ransomware, nhiều tổ chức bổ sung **immutable/air-gapped copy** và xác minh định kỳ. Các biến thể như 3-2-1-1-0 nhấn mạnh thêm bản không thể sửa/xóa và **không lỗi qua kiểm thử restore**.

**Quan trọng:** Đếm một PV và hai replica vật lý **trên cùng storage cluster/tài khoản** thành “ba backup” là sai tinh thần độc lập. Một file copy nằm trong PVC thứ hai nhưng cùng cluster cũng có thể bị xóa đồng loạt bởi cùng một automation.

### 7.3. Encryption và immutability

Một bản backup chỉ hữu ích khi:

1. Dữ liệu được mã hóa khi lưu và truyền theo yêu cầu.
2. Khóa giải mã và quyền truy cập vẫn có thể khôi phục trong thảm họa.
3. Tài khoản vận hành ứng dụng **không có quyền xóa mọi backup**.
4. Chính sách retention và object lock/immutability được áp, kiểm chứng, có break-glass procedure.
5. Có audit logs và cảnh báo khi backup job thất bại hoặc ai đó cố giảm retention.

**Immutable** không đồng nghĩa một file chỉ gắn label `immutable=true` trong Kubernetes. Cần cơ chế bảo vệ ở hệ thống lưu trữ backup, bao gồm quyền thay đổi retention, versioning hoặc legal hold phù hợp.

## 8. CSI VolumeSnapshot: công cụ hữu ích nhưng phải hiểu giới hạn

Kubernetes có nhóm API snapshot dành cho CSI, thường dùng các đối tượng:

- `VolumeSnapshot`: yêu cầu snapshot namespaced của một PVC.
- `VolumeSnapshotClass`: cấu hình driver và chính sách snapshot ở cấp cluster.
- `VolumeSnapshotContent`: tài nguyên cluster-scoped thể hiện nội dung snapshot/backend handle.

Các tài nguyên này phụ thuộc **snapshot CRDs, CSI snapshot controller/sidecars, driver support và chính sách platform**; không nên mặc định mọi cluster đều cài.

### 8.1. Ví dụ tạo snapshot — chỉ áp nếu platform hỗ trợ

```yaml
# MINH HỌA CÓ ĐIỀU KIỆN: không apply khi chưa kiểm tra driver và class.
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshot
metadata:
  name: orders-snapshot-2026
  namespace: orders
spec:
  volumeSnapshotClassName: APPROVED_SNAPSHOT_CLASS
  source:
    persistentVolumeClaimName: orders-data
```

**Bắt buộc thay** `APPROVED_SNAPSHOT_CLASS` bằng class được phê duyệt; PVC nguồn phải tồn tại và driver hỗ trợ. Không tạo snapshot của PVC production nếu chưa có owner/quota/cost/consistency approval.

Quan sát:

```bash
kubectl api-resources | grep -i volumesnapshot
kubectl get volumesnapshotclasses
kubectl get volumesnapshots -n orders
kubectl describe volumesnapshot orders-snapshot-2026 -n orders
```

Nếu loại API chưa được cài, lệnh có thể báo resource type không tồn tại. **Đây không phải lý do để tự cài CRD/controller toàn cluster** chỉ vì muốn làm lab.

### 8.2. ReadyToUse có nghĩa gì?

Trạng thái như `status.readyToUse: true` cho biết snapshot đã ở trạng thái có thể được sử dụng theo API/driver, **không** chứng minh:

- Database restore thành công.
- Tất cả table/transaction đều nhất quán.
- Có thể restore ở region khác.
- Có bản sao offsite không thể xóa.
- Chứng chỉ/Secret/schema/config đã được backup cùng.
- Bản snapshot không bị xóa khi storage account backend bị xóa.

**Kiểm thử restore thực mới trả lời các câu hỏi ấy.**

### 8.3. Restore từ snapshot tới PVC mới

Ví dụ **có điều kiện** khi driver hỗ trợ tạo PVC từ VolumeSnapshot:

```yaml
# MINH HỌA, không áp vào production nếu chưa kiểm tra capacity và quyền.
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: orders-data-restore-test
  namespace: orders
spec:
  storageClassName: APPROVED_STORAGE_CLASS
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 20Gi
  dataSource:
    name: orders-snapshot-2026
    kind: VolumeSnapshot
    apiGroup: snapshot.storage.k8s.io
```

Đây là một **claim mới**. Không “restore” bằng cách ghi đè trực tiếp PVC production trong khi database đang chạy. Sau provisioning, vẫn phải mount vào Pod kiểm thử và xác minh dữ liệu/ứng dụng, đồng thời đánh giá chi phí volume mới.

### 8.4. Snapshot có thể không độc lập về mặt bảo vệ

Trên một số backend, snapshot dùng copy-on-write hoặc metadata tham chiếu dữ liệu gốc; trên backend khác, dữ liệu được copy theo cơ chế khác. Những chi tiết này ảnh hưởng:

- Khả năng sống sót khi xóa nguồn.
- Storage retention/chi phí.
- Khả năng export/offsite.
- RTO restore.
- Failure domain.

Hãy đọc **hợp đồng của CSI driver và storage backend**, không suy từ việc cùng có tài nguyên `VolumeSnapshot`.

### 8.5. Snapshot deletion policy cũng có hậu quả

`VolumeSnapshotClass.deletionPolicy` có thể là `Delete` hoặc `Retain` theo API tương ứng. Nó không phải `PV.reclaimPolicy` và có thể có phạm vi lifecycle khác.

Trước khi dọn snapshot hoặc VolumeSnapshotContent:

1. Xác minh dữ liệu có còn cần giữ theo retention.
2. Kiểm tra class và content deletionPolicy.
3. Kiểm tra snapshot có đang được dùng để restore/clone.
4. Không gỡ snapshot finalizers tùy tiện.
5. Nếu cần release storage, phối hợp backend owner.

## 9. Backup Kubernetes objects chưa đủ để backup PVC data

Một file GitOps/Helm chứa:

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: postgres
spec:
  replicas: 3
```

chỉ mô tả trạng thái mong muốn **ở mức object**, chưa bao gồm dữ liệu database.

Tương tự, `kubectl get pv,pvc -o yaml` giúp xuất cấu hình/metadata nhưng **không chép bytes của volume**. Sao lưu etcd chứa nhiều Kubernetes API objects theo phạm vi tương ứng, **không tự sao lưu storage backend PV**.

### 9.1. Phải bảo vệ đủ “tập phụ thuộc phục hồi”

Một dịch vụ stateful có thể cần:

| Thành phần | Tại sao cần khi restore? |
| --- | --- |
| Application data | Bản ghi/file chính cần cứu |
| Schema và migration history | Để app phiên bản đúng đọc được dữ liệu |
| Transaction logs/WAL | Khôi phục đúng điểm hoặc giảm RPO |
| Kubernetes manifests | Khôi phục Deployment/StatefulSet, PVC, Service, RBAC theo desired state |
| Secret/credentials | Kết nối DB, giải mã dữ liệu, truy cập registry/backup |
| KMS encryption keys | Backup mã hóa vô dụng nếu không còn key |
| CSI driver/StorageClass | Cấp volume có khả năng đọc dữ liệu phục hồi |
| Network/DNS/Ingress | Người dùng thực sự truy cập được dịch vụ |
| External dependencies | IAM, object bucket, message broker, identity provider |
| Backup index/manifest | Biết bộ bản sao nào ghép với log nào và điểm khôi phục nào |

Không copy Secret plaintext ra log/chat như một bước backup. Dùng secret management/encryption, phân quyền và quy trình DR đã được phê duyệt.

### 9.2. Công cụ backup cluster là phần của giải pháp, không phải bảo đảm cuối cùng

Các hệ sinh thái có thể dùng công cụ sao lưu tài nguyên Kubernetes và volume như Velero hoặc giải pháp của storage/platform, hay tự triển khai database-native backups. Tuy nhiên:

- Cần xác minh **phiên bản, plugin, CSI snapshot support, backup repository và phạm vi restore**.
- Một bản backup có đủ manifests nhưng thiếu PV data vẫn không khôi phục ứng dụng.
- Một bản snapshot volume có dữ liệu nhưng thiếu DB credentials/KMS keys cũng có thể không usable.
- Backup một namespace khác với backup toàn cluster, và cả hai khác DR đa region.
- Công cụ báo **Completed** chưa thay thế được drill restore.

Không mặc định mọi cluster đã cài một backup controller hoặc có quyền ghi vào bucket offsite.

## 10. Recovery phải xử lý consistency, thứ tự và sự phụ thuộc

### 10.1. Khôi phục database khi còn writer đang chạy có thể rất nguy hiểm

Không restore một dataset cũ lên PVC đang được database leader ghi nếu chưa có quy trình của DB engine. Các rủi ro:

- File đang mở/lock, WAL và checkpoint không tương thích.
- Mất các giao dịch mới hơn thời điểm backup.
- Replica tự nhân bản trạng thái cũ trở lại sai cách.
- Client vẫn gửi traffic trong lúc restore.
- Schema/app version khác version ở mốc backup.

Quy trình an toàn thường là: **isolate traffic → xác nhận mốc restore → quiesce/fence writers → restore ở môi trường mới hoặc target được kiểm soát → validate → chuyển traffic → giữ phương án rollback**.

### 10.2. Không phải mọi ứng dụng chỉ có một volume

Ví dụ một hệ thống có:

```text
PostgreSQL data PVC
PostgreSQL WAL archive
Object storage uploads
Message queue consumer offsets
Kubernetes ConfigMaps/Secrets
```

Nếu chỉ khôi phục data PVC nhưng object uploads vẫn ở trạng thái mới, các bản ghi có thể trỏ tới file không còn hoặc file không khớp. Nếu restore database về trước nhưng message consumer offset vẫn ở tương lai, có thể mất các sự kiện cần xử lý lại.

Cần định nghĩa **recovery boundary** và consistency cross-system, xử lý event replay/idempotency, audit trail và reconciliation ngoài cluster.

### 10.3. Thứ tự DR runbook ví dụ

```text
1. Khoanh vùng incident, ngừng writer/traffic làm thay đổi dữ liệu.
2. Chọn recovery point dựa trên RPO và phát hiện mốc corruption.
3. Xác nhận backup chain, logs, checksum và khóa giải mã.
4. Cấp cluster/namespace/StorageClass/CSI/network/Secret cần thiết.
5. Restore vào volume/DB instance mới.
6. Replay logs/PITR đến mốc trước lỗi nếu được hỗ trợ.
7. Kiểm tra schema, table counts, consistency, checksum và business invariants.
8. Chạy smoke tests có kiểm soát, đánh giá authorization và dependencies.
9. Chuyển Service/DNS/traffic theo change procedure.
10. Đo thực tế RPO/RTO, báo cáo và lưu bài học vào runbook.
```

Một kế hoạch DR chỉ ghi “khôi phục PVC từ snapshot” thường **thiếu các bước bảo vệ dữ liệu trước/sau khi khôi phục**.

## 11. Lab: từ persistent PVC đến một bản copy có thể restore

Lab này dùng **dữ liệu văn bản giả**, một StorageClass được phê duyệt, hai PVC mới và một bản file export trên máy chạy `kubectl`. Bài tập được thiết kế để bạn **tự xác minh restore** chứ không chỉ nhìn thấy một object backup.

### 11.1. Những gì lab chứng minh và những gì không

Lab **có thể chứng minh**:

- PVC giữ dữ liệu sau khi Pod bị xóa và tạo lại.
- Một bản sao file tại **một mốc thời gian** có thể được giữ riêng với PVC nguồn.
- Khi dữ liệu nguồn bị ghi đè sai, bản copy cũ vẫn dùng được để restore vào **một PVC mới**.
- Kết quả restore có thể được kiểm chứng bằng nội dung/checksum.

Lab **không chứng minh**:

- Laptop là hệ thống backup offsite/immutable có bảo vệ.
- Một bản copy file trực tiếp tương đương backup database đang ghi.
- Hai PVC trên cùng cluster là hai failure domains độc lập.
- RPO/RTO của ứng dụng production hoặc khả năng sống qua region outage.
- Snapshot/backup controller đã được cài và giám sát.

**Điều kiện:** Hai PVC mới mỗi claim 1Gi có thể phát sinh chi phí; chỉ chạy trên cluster lab được phép. Không dùng PV/PVC chứa dữ liệu thật.

### 11.2. Preflight: chọn StorageClass và namespace riêng

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl get storageclass
kubectl get namespace storage-dr-lab
```

Xác nhận StorageClass:

- Được platform chấp thuận cho lab.
- CSI/backend có thể provision **hai volume 1Gi**.
- Hỗ trợ `ReadWriteOnce` và `Filesystem` trên node chạy Pod.
- Có quota/capacity và hiểu chính sách `reclaimPolicy`.
- Nếu dùng `WaitForFirstConsumer`, biết PVC có thể Pending đến khi có Pod dùng.
- Có thể pull `busybox:1.36` trên node Linux.

Chỉ khi `storage-dr-lab` **chưa được người khác sử dụng** và bạn có quyền:

```bash
kubectl create namespace storage-dr-lab
```

Nếu namespace trùng hoặc thuộc team khác, dùng một namespace duy nhất riêng và thay tất cả tên trong manifest/lệnh; **không xóa namespace của người khác**.

### 11.3. Tạo hai PVC mới

Tạo file `dr-lab-pvcs.yaml`:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: source-data
  namespace: storage-dr-lab
  labels:
    lesson: restore-drill
spec:
  storageClassName: REPLACE_WITH_APPROVED_STORAGE_CLASS
  accessModes:
    - ReadWriteOnce
  volumeMode: Filesystem
  resources:
    requests:
      storage: 1Gi
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: restored-data
  namespace: storage-dr-lab
  labels:
    lesson: restore-drill
spec:
  storageClassName: REPLACE_WITH_APPROVED_STORAGE_CLASS
  accessModes:
    - ReadWriteOnce
  volumeMode: Filesystem
  resources:
    requests:
      storage: 1Gi
```

**Bắt buộc thay cả hai giá trị** `REPLACE_WITH_APPROVED_STORAGE_CLASS` bằng tên StorageClass thật. Nếu default class đã được phê duyệt, có thể bỏ hẳn field `storageClassName`; **không tự đặt `storageClassName: ""`** vì nó có semantics khác.

Áp trong namespace lab:

```bash
kubectl apply --dry-run=server -f dr-lab-pvcs.yaml
kubectl apply -f dr-lab-pvcs.yaml
kubectl get pvc -n storage-dr-lab
kubectl describe pvc source-data -n storage-dr-lab
```

Nếu `WaitForFirstConsumer`, `Pending` lúc này có thể bình thường; tiếp tục tạo **Pod nguồn** để scheduler chọn topology. Nếu PVC Pending do quota, thiếu provisioner, class hoặc access mode, hãy sửa lỗi nền tảng trước khi làm tiếp.

### 11.4. Tạo Pod nguồn mount PVC `source-data`

Tạo file `dr-lab-source-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: data-writer
  namespace: storage-dr-lab
  labels:
    lesson: restore-drill
    role: data-writer
spec:
  restartPolicy: Always
  automountServiceAccountToken: false
  containers:
    - name: writer
      image: busybox:1.36
      command: ["/bin/sh", "-c", "exec sleep 3600"]
      resources:
        requests:
          cpu: "20m"
          memory: "24Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
      volumeMounts:
        - name: source
          mountPath: /data
  volumes:
    - name: source
      persistentVolumeClaim:
        claimName: source-data
```

Đây là Pod thường, không có Deployment tự tạo lại khi xóa. Nó **không** sử dụng `privileged`, `hostNetwork`, `hostPath` hay ServiceAccount token.

```bash
kubectl apply --dry-run=server -f dr-lab-source-pod.yaml
kubectl apply -f dr-lab-source-pod.yaml

kubectl wait --for=condition=Ready pod/data-writer \
  -n storage-dr-lab --timeout=180s

kubectl get pods,pvc -n storage-dr-lab -o wide
```

Nếu Pod Pending/ContainerCreating, đọc `kubectl describe pod data-writer -n storage-dr-lab`, PVC Events, CSI mount/attach và node topology; **đừng xóa PV hoặc PVC để thử lại**.

### 11.5. Ghi dữ liệu giả và kiểm tra checksum

```bash
kubectl exec -n storage-dr-lab data-writer -- \
  sh -c 'printf "order=demo-001\nstate=committed\n" > /data/record.txt'

kubectl exec -n storage-dr-lab data-writer -- \
  cat /data/record.txt

kubectl exec -n storage-dr-lab data-writer -- \
  sha256sum /data/record.txt
```

Kỳ vọng nội dung:

```text
order=demo-001
state=committed
```

Ghi lại SHA-256 của file **trong lab**. Đây là data giả không nhạy cảm; khi làm backup thật, checksum/hashes và danh sách file cần được quản lý cùng backup manifest và access control.

### 11.6. Kiểm chứng persistence: xóa Pod nhưng giữ PVC

```bash
# Chỉ xóa Pod nguồn lab, KHÔNG xóa PVC.
kubectl delete pod data-writer -n storage-dr-lab --wait=true

kubectl get pvc source-data -n storage-dr-lab

# Tạo lại Pod sử dụng cùng PVC.
kubectl apply -f dr-lab-source-pod.yaml
kubectl wait --for=condition=Ready pod/data-writer \
  -n storage-dr-lab --timeout=180s

kubectl exec -n storage-dr-lab data-writer -- \
  cat /data/record.txt
```

Kỳ vọng nội dung `state=committed` vẫn còn. **Điều này chứng minh persistence qua thay Pod trong phạm vi thử nghiệm**, chưa chứng minh volume đã được nhân bản hay backup.

Với RWO, sau khi Pod cũ kết thúc, Pod mới ở node khác có thể phải đợi CSI detach/attach; không force detach volume còn writer thật.

### 11.7. Tạo một bản copy ngoài PVC nguồn

Trong lab, ứng dụng không tự ghi liên tục; file sau bước 11.5 **đã ổn định**. Xuất file từ Pod ra **máy chạy kubectl**:

```bash
# Chạy trong thư mục riêng trên máy lab; không xuất dữ liệu thật ra laptop.
kubectl cp -n storage-dr-lab \
  data-writer:/data/record.txt ./dr-demo-record.txt
```

`kubectl cp` cần `tar` phù hợp trong container; BusyBox image được dùng trong bài thường có applet `tar`. Nếu môi trường không cho phép copy về máy hoặc tool bị giới hạn, sử dụng phương pháp export được platform phê duyệt thay vì cấp quyền rộng hơn.

Kiểm tra file trên máy dùng terminal POSIX:

```bash
cat ./dr-demo-record.txt
sha256sum ./dr-demo-record.txt
```

Trên PowerShell, một cách tính hash tương đương:

```powershell
Get-Content -LiteralPath .\dr-demo-record.txt
Get-FileHash -Algorithm SHA256 -LiteralPath .\dr-demo-record.txt
```

**So sánh SHA-256 với giá trị từ container.** Nếu khác, không coi bản export hợp lệ. Trên Windows, việc đổi line endings khi mở/sửa file bằng editor có thể làm hash thay đổi; tránh chỉnh sửa nội dung sau export.

**Giới hạn:** Đây là **một bản copy file trên máy local**, không phải repository backup được mã hóa, immutable, offsite, tự động, có retention/monitoring. Không dùng cách `kubectl cp` đối với database đang hoạt động rồi tuyên bố đã có consistent database backup.

### 11.8. Giả lập lỗi logic **chỉ trên dữ liệu nguồn lab**

Sau khi **đã xác nhận bản copy và checksum**, tạo một lỗi có chủ đích bằng cách ghi đè file nguồn giả:

```bash
# PHÁ DỮ LIỆU GIẢ TRONG LAB, KHÔNG CHẠY TRÊN WORKLOAD THẬT.
kubectl exec -n storage-dr-lab data-writer -- \
  sh -c 'printf "order=demo-001\nstate=wrong-update\n" > /data/record.txt'

kubectl exec -n storage-dr-lab data-writer -- \
  cat /data/record.txt
```

Lúc này:

- **PVC vẫn Bound**, Pod vẫn Running.
- Dữ liệu thay đổi đã được ghi bền vững vào nguồn.
- Nếu một hệ thống replication đang nhân bản writes này, lỗi logic có thể lan sang các bản sao đang hoạt động.
- File export từ bước 11.7 vẫn có nội dung **`state=committed`**, vì nó được giữ ở mốc trước khi ghi đè.

**Điểm học:** “Dữ liệu được ghi bền vững” không đồng nghĩa “dữ liệu đúng”. Một bản recovery point cũ giúp phục hồi sau thao tác sai, thứ mà persistence hoặc replication thuần túy không tự cung cấp.

### 11.9. Tạo Pod phục hồi mount PVC **khác**

Tạo file `dr-lab-restore-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: restore-reader
  namespace: storage-dr-lab
  labels:
    lesson: restore-drill
    role: restore-reader
spec:
  restartPolicy: Always
  automountServiceAccountToken: false
  containers:
    - name: reader
      image: busybox:1.36
      command: ["/bin/sh", "-c", "exec sleep 3600"]
      resources:
        requests:
          cpu: "20m"
          memory: "24Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
      volumeMounts:
        - name: restored
          mountPath: /restore
  volumes:
    - name: restored
      persistentVolumeClaim:
        claimName: restored-data
```

Áp:

```bash
kubectl apply --dry-run=server -f dr-lab-restore-pod.yaml
kubectl apply -f dr-lab-restore-pod.yaml

kubectl wait --for=condition=Ready pod/restore-reader \
  -n storage-dr-lab --timeout=180s
kubectl get pods,pvc -n storage-dr-lab -o wide
```

`restored-data` có thể dùng backend volume mới và bind với một PV **khác**. Đừng sử dụng `source-data` làm đích restore: làm vậy sẽ ghi đè dữ liệu nguồn và che khuất khả năng kiểm chứng độc lập.

### 11.10. Restore bản export vào PVC mới và xác minh

```bash
kubectl cp -n storage-dr-lab \
  ./dr-demo-record.txt restore-reader:/restore/record.txt

kubectl exec -n storage-dr-lab restore-reader -- \
  cat /restore/record.txt

kubectl exec -n storage-dr-lab restore-reader -- \
  sha256sum /restore/record.txt
```

Kỳ vọng bản phục hồi:

```text
order=demo-001
state=committed
```

So hash của file phục hồi với hash của file export và hash bản nguồn **trước lỗi logic**:

```text
SHA256(source trước khi sửa) == SHA256(export) == SHA256(restored)
SHA256(source sau khi sửa)   != SHA256(restored)
```

Đây là phép kiểm chứng dữ liệu đơn giản. Trong ứng dụng thật phải kiểm tra thêm schema, bảng, transaction integrity, số bản ghi, checksum theo ứng dụng, quyền truy cập, business invariants và smoke test phục vụ request.

### 11.11. Kiểm chứng restored PVC vẫn giữ data sau thay Pod

```bash
kubectl delete pod restore-reader -n storage-dr-lab --wait=true
kubectl apply -f dr-lab-restore-pod.yaml

kubectl wait --for=condition=Ready pod/restore-reader \
  -n storage-dr-lab --timeout=180s

kubectl exec -n storage-dr-lab restore-reader -- \
  cat /restore/record.txt
```

Nếu nội dung vẫn đúng, bản phục hồi đã được materialize lên một PVC mới và tồn tại qua thay thế Pod. Vẫn **chưa** chứng minh tính độc lập với mất toàn cluster hoặc backup offsite.

### 11.12. Đọc mapping hai PVC/PV và chính sách xóa

```bash
kubectl get pvc -n storage-dr-lab -o wide

kubectl get pvc source-data -n storage-dr-lab \
  -o jsonpath='{.spec.volumeName}{"\n"}'

kubectl get pvc restored-data -n storage-dr-lab \
  -o jsonpath='{.spec.volumeName}{"\n"}'
```

Thay hai tên PV thực vào các lệnh:

```bash
kubectl get pv SOURCE_PV \
  -o jsonpath='{.spec.persistentVolumeReclaimPolicy}{"\n"}'

kubectl get pv RESTORED_PV \
  -o jsonpath='{.spec.persistentVolumeReclaimPolicy}{"\n"}'
```

**Quan sát:** thông thường hai PVC bind hai PV/backend volumes khác nhau; chúng có thể vẫn cùng backend/failure domain. Hai claim riêng **chưa** đạt tiêu chuẩn replication hay offsite backup.

### 11.13. Dọn lab: không xóa dữ liệu khi chưa xác nhận

Chỉ khi **chắc chắn** hai PVC/volume là dữ liệu giả do bạn tạo, đã xác nhận reclaim policy và được phép xóa volume/chi phí:

```bash
kubectl delete pod data-writer -n storage-dr-lab --wait=true
kubectl delete pod restore-reader -n storage-dr-lab --wait=true

# CẢNH BÁO: nếu PV reclaimPolicy=Delete, có thể xóa backend volumes.
kubectl delete pvc source-data restored-data -n storage-dr-lab
```

Nếu một PV dùng `Retain`, PV/volume backend có thể còn ở trạng thái `Released` và phát sinh chi phí; liên hệ storage owner để thu hồi có kiểm soát. **Không gỡ finalizers hoặc xóa PV cloud disk bằng tay** để làm lab “xanh”.

Chỉ khi namespace do bạn tạo riêng và không có resource khác:

```bash
kubectl delete namespace storage-dr-lab
```

File `./dr-demo-record.txt` trên máy dùng `kubectl` vẫn có thể tồn tại sau cleanup; vì chứa **dữ liệu giả**, có thể xóa theo chính sách lab **sau khi xác nhận** không cần giữ bài thực hành. Với dữ liệu thật, bản export local phải được bảo vệ, mã hóa, quản lý retention và thu hồi theo quy trình, không để lại ngoài backup repository được phê duyệt.

### 11.14. Tổng hợp phép thử

| Phép thử | Quan sát | Bản chất chứng minh |
| --- | --- | --- |
| Ghi file vào PVC rồi thay Pod | File còn | Persistence |
| Ghi đè sai file nguồn | Source thay đổi, Pod/PVC vẫn khỏe | Persistence không bảo vệ correctness |
| Xuất file trước lỗi | Có điểm dữ liệu cũ | Một recovery artifact nhỏ, chưa là backup production |
| Tạo restored PVC khác và chép file | Có thể đọc bản cũ | Khôi phục dữ liệu từ điểm đã lưu |
| So SHA-256 | Bản phục hồi giống bản đã lưu | Integrity của file demo |
| Tạo lại restore Pod | File restore còn | Persistence của PVC mới |
| Mất toàn cluster/region | **Chưa thử** | Không được suy ra DR/RTO/RPO |

## 12. Thiết kế một bài kiểm thử DR đúng nghĩa cho production

Lab marker ở trên chỉ là ví dụ kỹ thuật. Với hệ thống thật, một restore drill có chất lượng cần đo và ghi lại bằng chứng.

### 12.1. Chọn failure scenario cụ thể

Không nên nói chung chung “test backup”. Hãy định nghĩa:

- **Xóa nhầm table** và phát hiện sau 40 phút.
- **Ransomware** làm mã hóa volume và cố xóa backups.
- **Mất một node**, mất một zone hoặc mất region.
- **Kubernetes namespace bị xóa nhầm**.
- **Storage account/CSI driver lỗi**.
- **Schema migration không tương thích** và phải rollback dữ liệu.
- **Mất KMS key** hoặc thay đổi IAM làm backup không giải mã được.

Với mỗi scenario, hỏi **bản sao nào còn tồn tại**, ai có quyền truy cập, mốc khôi phục và bao nhiêu bước phải làm.

### 12.2. Kiểm tra mốc dữ liệu và chain backup

Một hệ thống PITR có thể cần:

```text
Base backup lúc 00:00
WAL archive 00:00 -> 10:24 (đủ liên tục)
Sự cố logic xảy ra lúc 10:20:15
Chọn restore point 10:20:14 (trước sự cố)
```

Nếu thiếu một đoạn WAL hoặc backup encryption key, point-in-time restore có thể không thực hiện được. Vì vậy phải kiểm tra **backup chain completeness** và restore thật, không chỉ số lượng file.

### 12.3. Kiểm thử ở môi trường cách ly

Không restore đè lên production để “chứng minh backup hoạt động”. Tạo môi trường biệt lập:

1. Cấp namespace/cluster/test account riêng.
2. Cấp StorageClass/CSI driver/driver version đủ tương thích.
3. Cấp Secret/KMS IAM chỉ cho restore target cần thiết.
4. Restore dữ liệu vào PVC/DB instance mới.
5. Chạy application health và data integrity tests.
6. Thu thập thời gian/chi phí, báo cáo RPO/RTO đạt hay không.
7. Dọn target theo reclaim policies, không làm ảnh hưởng backup nguồn.

**Đọc và restore backup là quyền nhạy cảm:** một backup có thể chứa PII, credentials hoặc dữ liệu kinh doanh. Drill phải có quản trị truy cập, masking và audit.

### 12.4. Các bằng chứng nên lưu

| Bằng chứng | Ví dụ nội dung |
| --- | --- |
| Backup timestamp/ID | Backup ID, mốc bắt đầu/kết thúc, version |
| Storage location/failure domain | Bucket, region, account, immutability policy theo cách không lộ bí mật |
| Restore target | Cluster/namespace/PVC mới, không phải production |
| Latest recoverable point | Timestamp/log sequence xác minh được |
| Integrity | Checksums, table counts, DB recovery checks, business assertions |
| Runtime | Thời điểm trigger, bắt đầu restore, hoàn tất, traffic/smoke test |
| Đánh giá | Actual data loss/RPO và elapsed time/RTO so với SLO |
| Kiểm soát bảo mật | Encryption, IAM, key availability, audit |
| Hành động tiếp theo | Cải thiện automation, sửa runbook, thêm backup monitoring |

### 12.5. Automation và lịch backup không đồng nghĩa bảo đảm

Một CronJob chạy mỗi giờ có thể tạo backup artifacts, nhưng:

- CronJob có thể bị `suspend` hoặc bỏ lỡ lịch.
- Job có thể thất bại do quota, capacity, DNS/NetworkPolicy, credentials hoặc object storage.
- Job `Succeeded` có thể vẫn tạo bản backup **không application-consistent** nếu script logic sai.
- Một backup mới có thể chưa được replicate/verify/immutable.
- Retention sai có thể xóa mất các mốc cần thiết.

Cần giám sát **độ tuổi backup phục hồi được gần nhất**, lỗi job, dung lượng, kiểm tra checksum và kết quả restore drill. **Đừng chỉ alert “CronJob exists”.**

## 13. Tình huống vận hành và lựa chọn lớp bảo vệ

### 13.1. Pod bị evict nhưng database dữ liệu còn

**Hiện tượng:** Node áp lực tài nguyên, Pod bị thay; PVC vẫn Bound, Pod mới mount thành công.

**Lớp giúp ích:** Persistence qua PV/PVC.

**Chưa thể kết luận:** Database có backup hay data replica không. Nếu volume chỉ ở một node bị hỏng thật, dữ liệu có thể không còn.

### 13.2. Một zone mất nhưng database vẫn phục vụ

**Hiện tượng:** Primary trong zone A mất, follower ở zone B được bầu leader, client reconnect.

**Lớp giúp ích:** Application-level replication/HA và failure-domain-aware placement.

**Cần kiểm tra:** Có mất write cuối cùng không, split-brain được ngăn thế nào, failover time và backup còn khả dụng khi zone A mất không.

### 13.3. Lệnh SQL đúng cú pháp nhưng xóa dữ liệu sai

**Hiện tượng:** Replication vẫn healthy, dữ liệu đã mất trên cả primary và replicas.

**Lớp cần:** Backup/PITR cho mốc trước câu lệnh, audit log, khả năng restore chọn lọc.

**Không nên làm:** Failover bừa sang replica đã nhận lệnh xóa, hoặc restore volume trực tiếp lên primary còn writer.

### 13.4. Ransomware dùng quyền application để ghi mã hóa

**Hiện tượng:** Các replica đang hoạt động chứa dữ liệu mã hóa giống nhau.

**Lớp cần:** Immutable/offsite backups, IAM separation, encryption key protection, incident containment và restore drill.

**Không nên làm:** Dùng tài khoản application có quyền xóa mọi backup, coi storage replication là lớp chống ransomware.

### 13.5. Sự cố xóa nhầm namespace

**Hiện tượng:** Deployment, Service và PVC cùng namespace bị xóa; PV với `Delete` có thể bị thu hồi.

**Lớp cần:** Backup dữ liệu nằm ngoài failure domain/automation, GitOps manifests, access controls, deletion protection và restore runbook.

**Không nên làm:** Chỉ apply lại namespace/StatefulSet rồi cho rằng dữ liệu sẽ tự quay về PVC mới.

### 13.6. StorageClass có nhãn `replicated`

**Hiện tượng:** Cluster có StorageClass tên `replicated-fast`.

**Cần kiểm tra:** CSI provider thực, số replica physical, placement, failure domain, synchronous/quorum semantics, RPO/RTO và backend snapshot policies.

**Không nên làm:** Từ tên class suy ra “có backup ba bản” hoặc “mất region vẫn không mất dữ liệu”.

### 13.7. Snapshot Ready nhưng database không khởi động sau restore

**Hiện tượng:** Snapshot object `ReadyToUse`, PVC mới Bound, database báo lỗi WAL hoặc consistency.

**Nguyên nhân khả dĩ:** Snapshot crash-consistent không khớp giai đoạn transaction, thiếu logs, nhiều volume chụp lệch mốc, filesystem/DB version khác.

**Giải pháp:** Thiết kế backup application-aware và drill với cùng engine/version, kiểm tra chain/transaction recovery; không sửa PV metadata để ép database bỏ qua corruption.

### 13.8. Backup job hoàn thành nhưng key bị xóa

**Hiện tượng:** Backup encrypted objects còn, restore không giải mã được.

**Lớp cần:** KMS key backup/escrow/retention theo policy, quyền break-glass, restore test định kỳ.

**Bài học:** Dữ liệu có thể được sao lưu đầy đủ nhưng **vẫn không thể phục hồi** khi mất dependencies.

## 14. Những ngộ nhận nguy hiểm cần tránh

| Ngộ nhận | Thực tế |
| --- | --- |
| “Pod có PVC nghĩa là đã backup.” | PVC chỉ cung cấp persistence theo volume/backend. |
| “PVC Bound nghĩa là dữ liệu bền vững qua mất zone.” | Bound chỉ là binding; topology và replication ở backend quyết định. |
| “Có ba Pod replicas là có ba bản data.” | Replica Pod không tự nhân bản dữ liệu. |
| “Ba PVC cùng StorageClass sẽ tự đồng bộ.” | Chúng thường là ba volume độc lập. |
| “RWX tức nhiều Pod database ghi an toàn.” | RWX chỉ cho phép mount theo mode, không có transaction consistency. |
| “Synchronous replication luôn RPO=0 tuyệt đối.” | Phụ thuộc ack, quorum, fsync, failure model và split-brain controls. |
| “Replica không bị mất khi xóa nhầm bảng.” | Delete logic thường được replicate. |
| “Snapshot Ready tức backup đã kiểm chứng.” | Cần restore và integrity checks. |
| “Snapshot cùng backend là offsite backup.” | Có thể cùng failure domain và cùng quyền xóa. |
| “Backup Kubernetes YAML chứa luôn bytes của PVC.” | API objects không tự mang nội dung volume. |
| “Etcd snapshot khôi phục mọi PV data.” | Etcd chứa API state, không bảo đảm storage backend bytes. |
| “Copy file DB đang chạy đủ application consistency.” | Cần backup protocol/quiesce/transaction logs. |
| “Backup ở namespace khác đã độc lập.” | Vẫn có thể cùng cluster/account/backend. |
| “Có bản backup thì khôi phục được ngay.” | Cần driver, keys, credentials, schema, network và runbook. |
| “RPO 5 phút nghĩa là khôi phục trong 5 phút.” | RPO là data loss, RTO mới là thời gian phục hồi. |
| “Backup job Succeeded = backup restore được.” | Phải verify artifacts và drill restore. |
| “ReclaimPolicy Retain thay cho backup.” | Retain giữ volume cũ, không tạo điểm phục hồi theo thời gian. |
| “Xóa PVC không xóa storage.” | `Delete` có thể xóa cả backend volume. |
| “Tăng số bản sao giải quyết mọi lỗi.” | Lỗi logic, malware, credential compromise có thể lan đồng thời. |
| “Lấy bản copy rồi restore đè production là bài test vô hại.” | Có thể phá dữ liệu đang phục vụ; nên restore cách ly. |

## 15. Checklist thiết kế và kiểm thử bảo vệ dữ liệu

### 15.1. Kiến trúc và ownership

- [ ] Xác định **dataset/ứng dụng nào** cần persistence, replication và backup.
- [ ] Ghi rõ owner dữ liệu, đội platform/storage và người phê duyệt phục hồi.
- [ ] Đã phân biệt replicas ở Pod/application/backend và **bản backup theo thời điểm**.
- [ ] Xác định failure domains: disk/node/rack/zone/region/account/cluster/keys.
- [ ] Không dùng tên StorageClass làm bằng chứng replication hay SLA.
- [ ] Hiểu PV reclaim policy thực và PVC retention theo workload/controller.
- [ ] Đã thiết kế fencing/quorum/failover khi có nhiều data replicas.
- [ ] Có backup chống logical corruption/xóa nhầm/ransomware, không chỉ HA.

### 15.2. Backup và điểm phục hồi

- [ ] RPO được định lượng và gắn với nghiệp vụ, không chỉ “backup mỗi ngày”.
- [ ] RTO được định lượng, bao gồm discovery/restore/validation/cutover.
- [ ] Backup strategy phù hợp database/filesystem/object, có application consistency.
- [ ] Với PITR, base backup và log chain đầy đủ, khớp recovery point.
- [ ] Có kiểm tra checksum, metadata/manifest và khả năng decrypt.
- [ ] Có offsite/independent copy theo failure model yêu cầu.
- [ ] Retention có bản immutable hoặc cơ chế chống xóa sửa khi cần.
- [ ] Quyền xóa backup tách khỏi quyền ghi dữ liệu ứng dụng.
- [ ] Backup chứa đủ data **và dependencies** cần phục hồi (schema, config, keys, permissions).
- [ ] Không sao chép Secret plaintext hoặc dữ liệu khách hàng vào môi trường test trái chính sách.
- [ ] Snapshot deletionPolicy và PV reclaimPolicy được kiểm tra độc lập.

### 15.3. Restore và vận hành

- [ ] Đã thực hiện restore vào **môi trường/PVC mới**, không ghi đè production để thử.
- [ ] Đã xác minh checksums/integrity, schema, record counts và business rules.
- [ ] Đã kiểm tra app có thể khởi động, Ready và phục vụ request đúng.
- [ ] Đã đo **actual RPO/RTO** trong drill, so với mục tiêu.
- [ ] Đã kiểm chứng khi node/zone/region thất bại theo thiết kế.
- [ ] Đã kiểm tra sự tương thích CSI, StorageClass, database version và encryption keys.
- [ ] Có automation, runbook, audit trail, alert backup age/restore failures.
- [ ] Có rollback/cutover plan, freeze writers và kiểm soát traffic.
- [ ] Đã rà NetworkPolicy/DNS/Service/Ingress và external dependencies sau restore.
- [ ] Dọn tài nguyên lab theo reclaim policy, không để lại volume/backup mồ côi.
- [ ] Kết quả drill được review định kỳ và cập nhật nguồn trạng thái mong muốn.

## 16. Câu hỏi tự kiểm tra

1. Vì sao Pod thay thế có thể thấy lại dữ liệu trong PVC nhưng dữ liệu vẫn có thể mất khi disk backend hỏng?
2. Persistence khác replication ở câu hỏi vận hành cốt lõi nào?
3. Vì sao replication không thay được backup khi bị xóa nhầm dữ liệu?
4. Deployment có `replicas: 3` có tự tạo ba bản sao dữ liệu không?
5. Ba PVC trên ba Pod có tự đồng bộ với nhau không?
6. RWX cho phép nhiều Pod mount có tương đương database multi-writer an toàn không?
7. Replication synchronous/asynchronous khác nhau thế nào về latency và khả năng mất write gần nhất?
8. Vì sao quorum/fencing quan trọng khi network partition?
9. Failure domain có thể là gì ngoài node và zone?
10. Một Snapshot cùng storage account đã đủ được gọi là offsite/immutable backup chưa?
11. `VolumeSnapshot`, `VolumeSnapshotClass` và `VolumeSnapshotContent` có vai trò gì?
12. `ReadyToUse=true` có chứng minh snapshot khôi phục database thành công không?
13. Crash-consistent và application-consistent backup khác nhau thế nào?
14. Vì sao snapshot hai volume ở hai thời điểm khác nhau có thể không phục hồi một giao dịch nhất quán?
15. RPO và RTO khác nhau về đơn vị đo và ý nghĩa?
16. Nếu backup tốt nhất cách thời điểm incident 40 phút nhưng RPO yêu cầu 5 phút, có đáp ứng không?
17. Một system có failover trong 20 giây đã chắc đạt RPO=0 chưa?
18. Vì sao phải backup cả database transaction logs nếu muốn PITR?
19. Sao lưu YAML StatefulSet/PVC có bao gồm bytes dữ liệu trong PV không?
20. Tại sao snapshot etcd không tự thay thế backup PV backend?
21. `Delete` trên PV và `Retain` khác nhau ra sao sau khi xóa PVC?
22. Retain PV có nghĩa bản dữ liệu đã được backup offsite không?
23. Vì sao xóa namespace có thể làm mất dữ liệu PV dù Kubernetes “tự quản lý trạng thái mong muốn”?
24. Tại sao bản backup mã hóa nhưng mất KMS key có thể vô dụng?
25. Tại sao không nên dùng quyền ứng dụng có khả năng xóa mọi immutable/offsite backups?
26. Điểm gì làm một backup được gọi là **recoverable** chứ không chỉ “đã sao chép”?
27. Trong lab, bước nào chứng minh persistence và bước nào chứng minh khả năng restore?
28. Vì sao file backup trên laptop hoặc PVC thứ hai vẫn chưa đạt yêu cầu production DR?
29. Tại sao nên restore vào PVC mới, không overwrite trực tiếp source đang phục vụ?
30. Một restore drill cần đo những mốc thời gian để xác minh RTO?
31. Vì sao một HTTP 200 sau restore chưa đủ chứng minh dữ liệu đúng?
32. Khi database có hai replicas healthy nhưng cả hai cùng chứa dữ liệu bị xóa nhầm, lớp bảo vệ tiếp theo là gì?
33. Khác biệt giữa “ba bản vật lý trên backend” với “ba bản sao theo thời điểm” là gì?
34. Vì sao giám sát backup age/latest recoverable point quan trọng hơn chỉ kiểm tra CronJob có tồn tại?
35. Trong kịch bản mất region, bạn cần kiểm chứng những phụ thuộc gì ngoài bản sao dữ liệu?

**Gợi ý trả lời:** (1) PVC/PV độc lập Pod nhưng backend có thể hỏng; (2) sống qua vòng đời Pod so với chịu lỗi bằng nhiều bản dữ liệu; (3) delete logic có thể lan tới mọi replica; (4) không; (5) không; (6) không; (7) sync đợi xác nhận theo chính sách, async có thể lag; (8) ngăn split-brain/multiple writers; (9) rack, region, cluster, account, key, IAM; (10) chưa; (11) request snapshot, cấu hình driver/chính sách và nội dung backend; (12) không; (13) mức nhất quán với ứng dụng/transaction; (14) lệch trạng thái giữa volumes; (15) data loss time và service restoration time; (16) không; (17) không, còn replication lag/durable ack; (18) replay tới mốc trước incident; (19) không; (20) etcd chứa API state, không tự giữ volume data; (21) xóa backend so với giữ lại để xử lý; (22) không; (23) xóa PVC có thể kích hoạt Delete; (24) không giải mã được; (25) cùng credential compromise có thể phá cả nguồn và backup; (26) restore và validate thành công trong failure model; (27) recreate Pod cùng claim, rồi restore bản cũ vào claim khác; (28) thiếu offsite/immutability/retention/DR tests; (29) tránh làm hỏng source và có thể kiểm tra độc lập; (30) incident/detection/restore/provision/validation/cutover; (31) vẫn có thể sai/mất bản ghi; (32) backup/PITR; (33) replica current state vs versioned recovery points; (34) chỉ có lịch không đảm bảo backup thành công; (35) CSI, network, manifests, schema, IAM, Secrets, KMS, DNS và traffic cutover.

## Tổng kết

**Lưu trữ bền vững, nhân bản dữ liệu và backup có thể phục hồi là ba lớp bảo vệ khác nhau.** PVC/PV giúp dữ liệu không bị gắn chặt với tuổi thọ Pod. Replication duy trì nhiều bản dữ liệu đang hoạt động để chịu lỗi và hỗ trợ failover, nhưng có thể **sao chép cả lỗi logic hoặc dữ liệu bị mã hóa**. Backup giữ các **điểm khôi phục được bảo vệ**, và chỉ có ý nghĩa đầy đủ khi restore sang môi trường thích hợp **thành công và được kiểm chứng**.

Kubernetes controller duy trì **desired state của workload**, không tự chọn bản dữ liệu đúng ở một thời điểm trong quá khứ. `StatefulSet replicas`, `StorageClass`, `PV Bound`, `VolumeSnapshot ReadyToUse` hoặc backup Job `Succeeded` đều là những tín hiệu hữu ích **nhưng không phải bằng chứng kết luận về DR**. Muốn bảo vệ dữ liệu có giá trị, phải xác định RPO/RTO, failure domains, application consistency, replication semantics, backup retention/immutability, keys và cả runbook restore.

Quy trình đáng tin cậy là **xây persistence đúng → thiết kế HA replication theo rủi ro → lưu bản backup độc lập theo thời điểm → kiểm thử phục hồi ở PVC/môi trường mới → xác minh integrity và ứng dụng → đo actual RPO/RTO → cải tiến liên tục**. Đây mới là cách biến “dữ liệu đã được lưu” thành **khả năng phục hồi có thể chứng minh được** trong vận hành Kubernetes an toàn.
