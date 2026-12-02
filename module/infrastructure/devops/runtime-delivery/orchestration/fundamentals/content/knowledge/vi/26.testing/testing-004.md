# Kiểm thử lưu trữ bền vững khi workload đổi nút

Một Pod có thể bị xóa, được tạo lại hoặc chuyển sang node khác trong quá trình rollout, drain, autoscaling hay xử lý node failure. Nếu workload dùng PersistentVolumeClaim (PVC), dữ liệu cần còn nguyên sau khi Pod được lập lịch lại và volume được mount trên node mới. Việc Pod trở lại trạng thái `Running` chưa đủ chứng minh dữ liệu bền vững: volume có thể mount nhầm, dữ liệu chưa được flush, database chưa recovery xong hoặc một phần giao dịch đã mất.

Kiểm thử cần xác minh cả vòng đời Kubernetes lẫn tính đúng đắn ở tầng ứng dụng: PVC vẫn tham chiếu đúng PersistentVolume (PV), CSI detach/attach và mount hoạt động, Pod mới chạy trên node phù hợp, dữ liệu trước sự cố vẫn đọc được và ứng dụng tiếp tục ghi mà không tạo hỏng dữ liệu hay ghi đồng thời ngoài thiết kế. Bài này trình bày cách xây dựng kiểm thử có kiểm soát cho workload stateful, tập trung vào Kubernetes, PVC, StatefulSet và CSI.

## Phân biệt vòng đời Pod và vòng đời dữ liệu

Pod là đối tượng có thể thay thế. Khi Pod bị xóa hoặc node bị mất, controller có thể tạo Pod mới theo trạng thái mong muốn. Filesystem writable layer của container là tạm thời; dữ liệu ghi ở đó không được bảo đảm tồn tại khi Pod mới được tạo.

PVC đại diện cho yêu cầu lưu trữ của workload. PVC được bind với một PV; PV đại diện cho volume do storage backend cung cấp hoặc do administrator khai báo. CSI driver phối hợp cấp phát, attach, detach, mount và các thao tác storage mà backend hỗ trợ.

| Thành phần | Vòng đời | Điều cần xác minh khi Pod đổi node |
|---|---|---|
| Pod | Có thể bị thay thế bởi Deployment/StatefulSet/Job controller. | Pod mới được tạo, schedule và Ready. |
| Container writable layer | Gắn với container instance. | Không dựa vào lớp này để lưu dữ liệu cần giữ qua Pod replacement. |
| PVC | Thường tồn tại độc lập với một Pod; StatefulSet có thể tạo PVC theo ordinal. | PVC vẫn Bound và Pod mới tham chiếu đúng claim. |
| PV | Đại diện volume và có lifecycle/reclaim policy riêng. | PV vẫn trỏ đến đúng volume backend và topology phù hợp. |
| CSI controller/node plugin | Thực hiện thao tác với storage backend và node. | Attach/detach/mount/unmount hoàn tất, không còn operation bị treo. |
| Dữ liệu ứng dụng | Tuân theo semantics của filesystem/database/object store. | Record, file, transaction và checksum đáp ứng tiêu chí nhất quán đã định nghĩa. |

Một Pod restart trên cùng node chưa kiểm thử được khả năng detach/attach trên node khác. Ngược lại, một Pod chạy trên node mới chưa chứng minh dữ liệu không bị mất hoặc hỏng. Hai nhóm kiểm tra cần được thực hiện riêng và liên kết trong cùng test plan.

## Mô hình lưu trữ Kubernetes cần hiểu trước khi kiểm thử

### PV, PVC và StorageClass

- **PersistentVolume (PV):** tài nguyên cluster đại diện cho volume cụ thể.
- **PersistentVolumeClaim (PVC):** yêu cầu storage của namespace/workload, gồm dung lượng, access mode và có thể cả StorageClass.
- **StorageClass:** mô tả provisioner và policy cấp phát volume, ví dụ loại disk, topology, reclaim policy và volume binding mode.
- **CSI driver:** tích hợp Kubernetes với storage backend thông qua các thao tác chuẩn như provision, attach, mount, expand và snapshot khi driver hỗ trợ.

Với dynamic provisioning, PVC có thể khiến CSI provisioner tạo volume mới. Khi PVC được bind, trường `spec.volumeName` của claim trỏ đến PV. Kiểm thử phải ghi nhận cả tên PVC, PV, volume handle/backend identifier và zone/region nếu có thể lấy qua công cụ được phép.

### Access mode không đồng nghĩa với khóa ở tầng ứng dụng

| Access mode | Ý nghĩa khái quát | Lưu ý khi kiểm thử |
|---|---|---|
| `ReadWriteOnce` (RWO) | Volume có thể được mount read-write bởi một node tại một thời điểm. | Không có nghĩa chỉ một Pod được đọc/ghi; nhiều Pod trên cùng node có thể dùng volume nếu driver và filesystem cho phép. |
| `ReadOnlyMany` (ROX) | Volume có thể được mount read-only bởi nhiều node. | Backend/driver phải hỗ trợ semantics này. |
| `ReadWriteMany` (RWX) | Volume có thể được mount read-write bởi nhiều node. | Cần kiểm tra locking, cache consistency và concurrent-write semantics của filesystem/backend. |
| `ReadWriteOncePod` (RWOP) | Volume chỉ được mount read-write bởi một Pod trong cluster. | Cần CSI support phù hợp; kiểm tra Kubernetes/driver version và hành vi attach. |

RWO thường bị hiểu nhầm là “một Pod duy nhất”. RWO giới hạn theo node; RWOP mới biểu đạt ràng buộc một Pod khi CSI driver hỗ trợ. Access mode là điều kiện bind/mount mà Kubernetes và driver phối hợp thực thi, không thay thế cơ chế khóa hoặc transaction của ứng dụng.

### Topology và volume binding

Một số volume có thể attach từ nhiều node trong cùng zone nhưng không thể chuyển sang zone khác. Local PersistentVolume gắn với node cụ thể. Cloud block disk có thể gắn với một node tại một thời điểm và bị ràng buộc theo availability zone.

StorageClass `volumeBindingMode: WaitForFirstConsumer` trì hoãn việc provision/bind cho đến khi có Pod consumer, để scheduler tính đến topology và các ràng buộc scheduling. Với `Immediate`, volume có thể được provision trước khi biết Pod sẽ chạy ở node/zone nào; điều này có thể làm Pod khó schedule nếu topology không tương thích.

Khi workload đổi node, cần kiểm tra node mới có cùng topology mà volume hỗ trợ hay không. Nếu volume là zone-bound và Pod bị buộc sang zone khác, Pod có thể `Pending` với lỗi topology/attach. Đây không nhất thiết là mất dữ liệu; nó là giới hạn vị trí của volume cần được đưa vào thiết kế HA.

### Reclaim policy và vòng đời claim

PV có reclaim policy thường là `Retain` hoặc `Delete`:

- `Retain`: khi PVC bị xóa, PV và dữ liệu backend được giữ lại để xử lý thủ công theo quy trình.
- `Delete`: khi PVC bị xóa, provisioner có thể xóa PV và volume backend tương ứng.

Reclaim policy điều khiển hành vi sau khi claim bị xóa, không phải hành vi khi Pod bị xóa. Trong kiểm thử di chuyển node, không xóa PVC để “thử xem dữ liệu có còn không”. Hãy giữ nguyên claim và quan sát việc Pod thay thế sử dụng lại volume.

StatefulSet tạo PVC từ `volumeClaimTemplates` theo ordinal, ví dụ `data/database-0`. Mặc định, PVC được giữ lại khi StatefulSet scale down hoặc bị xóa; nếu cấu hình `persistentVolumeClaimRetentionPolicy` với hành vi `Delete`, PVC có thể bị xóa theo lifecycle policy. Luôn kiểm tra cấu hình thực tế trước khi thử nghiệm và không giả định dữ liệu sẽ được giữ nếu policy đã thay đổi.

## Xác định điều gì được coi là kiểm thử thành công

Trước khi tạo test, hãy viết tiêu chí pass/fail có thể đo. Một bộ tiêu chí thường gồm:

1. **Identity:** Pod mới dùng đúng PVC/PV và volume backend identifier đã ghi nhận trước sự cố.
2. **Placement:** Pod mới được schedule trên node dự kiến hoặc node khác có topology hợp lệ.
3. **Attach/mount:** CSI hoàn tất detach khỏi node cũ và attach/mount trên node mới trong thời gian mục tiêu.
4. **Durability:** mọi record đã xác nhận commit trước sự cố vẫn đọc được sau khi workload phục hồi.
5. **Integrity:** checksum, sequence number, database consistency check hoặc invariant nghiệp vụ không bị vi phạm.
6. **Availability:** workload phục hồi trong RTO đã xác định; thời gian gián đoạn đo từ lúc fault injection đến khi sẵn sàng.
7. **No split-brain:** không có hai writer đồng thời trên cùng volume khi backend chỉ hỗ trợ single-node attachment.
8. **Recovery:** ứng dụng tiếp tục ghi mới và dữ liệu mới vẫn tồn tại qua một lần restart/relocation tiếp theo.
9. **Observability:** có thể xác định lỗi ở scheduler, CSI controller, node plugin, storage backend hay application recovery.

RPO/RTO phải được xác định theo yêu cầu workload. Với một file service, RPO có thể là không mất các file đã xác nhận ghi bền vững; với database, cần định nghĩa transaction commit và consistency level. Không dùng trạng thái Pod Ready làm đại diện cho RPO.

## Chuẩn bị môi trường kiểm thử an toàn

Thử nghiệm node failure và storage detach có thể làm gián đoạn workload hoặc gây mất dữ liệu nếu backend/driver có lỗi. Hãy dùng cluster test/staging và volume dữ liệu dùng riêng. Không chạy fault injection trên production chỉ bằng cách sao chép các lệnh trong bài.

Trước khi bắt đầu:

- Chọn StorageClass và CSI driver thực sự được dùng trong production hoặc có cấu hình tương đương.
- Dùng PVC riêng, dữ liệu giả lập và namespace thử nghiệm.
- Xác nhận node pool có ít nhất hai node phù hợp nếu muốn thử di chuyển node.
- Ghi lại node, zone, PV, PVC, volume handle và Pod hiện tại.
- Kiểm tra reclaim policy và PVC retention policy của StatefulSet.
- Tạo backup/snapshot theo công cụ storage/database và kiểm tra khả năng restore nếu test có thể phá dữ liệu.
- Xác định người có quyền dừng test và điều kiện abort.
- Theo dõi CSI controller, CSI node plugin, kubelet, scheduler và event của storage provider.
- Đảm bảo không có workload khác sử dụng volume thử nghiệm.

### Ghi nhận trạng thái ban đầu

```bash
# Xem node và zone
kubectl get nodes -L topology.kubernetes.io/zone

# Xem StorageClass
kubectl get storageclass
kubectl describe storageclass <storage-class>

# Xem PVC và PV trong namespace thử nghiệm
kubectl get pvc,pv -n storage-test

# Xem Pod, node placement và volume claim
kubectl get pods -n storage-test -o wide
kubectl describe pod <pod-name> -n storage-test

# Ghi nhận PV được claim sử dụng
kubectl get pvc <claim-name> -n storage-test -o yaml
kubectl get pv <pv-name> -o yaml
```

Các lệnh đọc trạng thái. Trước khi chia sẻ output, loại bỏ thông tin nhạy cảm như credential, volume endpoint riêng tư hoặc metadata không cần thiết.

## Tạo workload kiểm thử có dữ liệu bền vững

Với ứng dụng cần identity và volume ổn định, StatefulSet là một đối tượng phù hợp để kiểm tra. Ví dụ dưới đây tạo một Pod `storage-check-0` với PVC riêng từ `volumeClaimTemplates` và ghi một dòng heartbeat vào volume.

```yaml
apiVersion: v1
kind: Service
metadata:
  name: storage-check
  namespace: storage-test
spec:
  clusterIP: None
  selector:
    app: storage-check
  ports:
    - name: unused
      port: 80
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: storage-check
  namespace: storage-test
spec:
  serviceName: storage-check
  replicas: 1
  selector:
    matchLabels:
      app: storage-check
  template:
    metadata:
      labels:
        app: storage-check
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: writer
          image: busybox:1.36
          command:
            - sh
            - -c
            - |
              i=0
              while true; do
                i=$((i + 1))
                printf '%s,%s\n' "$i" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" >> /data/records.csv
                sync
                sleep 5
              done
          volumeMounts:
            - name: data
              mountPath: /data
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        storageClassName: <storage-class>
        resources:
          requests:
            storage: 2Gi
```

`<storage-class>` là placeholder cần thay bằng StorageClass thử nghiệm. Image chỉ là ví dụ; trong pipeline thực tế nên dùng image đã được phê duyệt và pin digest. Lệnh `sync` giúp yêu cầu flush dữ liệu filesystem nhưng không thay thế bảo đảm durability của database hoặc xác nhận `fsync` theo semantics ứng dụng. Heartbeat file chỉ kiểm tra khả năng đọc/ghi cơ bản, không chứng minh transaction consistency.

Sau khi tạo StatefulSet, kiểm tra Pod và PVC được tạo:

```bash
kubectl get statefulset,pods,pvc -n storage-test -o wide
kubectl get pod storage-check-0 -n storage-test -o jsonpath='{.spec.nodeName}{"\n"}'
kubectl exec -n storage-test storage-check-0 -- tail -n 10 /data/records.csv
```

Ghi lại node ban đầu và sequence cuối cùng. Nếu kiểm thử một database thực, dùng công cụ workload phù hợp để ghi transaction có ID duy nhất, xác nhận commit, rồi chạy consistency check sau phục hồi.

## Các kịch bản di chuyển và phục hồi cần kiểm thử

Không có một kịch bản duy nhất đại diện cho mọi loại failure. Bắt đầu với graceful drain, sau đó mới thử node failure đột ngột, topology và lỗi CSI trong môi trường riêng.

| Kịch bản | Fault được tạo | Kết quả cần quan sát |
|---|---|---|
| Xóa Pod có kiểm soát | Pod bị xóa, node vẫn hoạt động. | Controller tạo Pod mới; volume được mount lại; dữ liệu còn nguyên. |
| Cordon và drain node | Node không nhận Pod mới, workload bị eviction theo quy trình. | Pod được schedule sang node phù hợp; detach/attach hoàn tất. |
| Node shutdown đột ngột | VM/node dừng mà không có graceful termination. | Phát hiện node failure, fencing/attach an toàn, workload phục hồi theo RTO. |
| Node thay thế trong cùng zone | Node cũ bị thay bằng node khác cùng topology. | Volume attach được vào node mới và dữ liệu giữ nguyên. |
| Chuyển sang zone khác | Pod có thể được schedule ở zone khác. | Nếu volume hỗ trợ cross-zone thì attach thành công; nếu không, Pod Pending với lý do topology rõ ràng. |
| CSI controller/node plugin restart | Thành phần storage được restart trong test. | Operation đang chạy được retry/reconcile; không tạo mount/attach sai hoặc mất dữ liệu. |
| Attach/detach chậm hoặc lỗi | Mô phỏng backend phản hồi chậm hoặc operation thất bại. | Event/condition thể hiện lỗi; không có hai writer trái phép; tự phục hồi khi backend hoạt động lại. |
| Node mất kết nối control plane | Kubelet/API connectivity bị gián đoạn. | Không tạo split-brain; xử lý node unreachable theo timeout và fencing policy. |
| Snapshot và restore | Tạo snapshot rồi restore sang PVC mới. | Dữ liệu ở restore point đọc được và consistency check đạt. |

Thực hiện từ kịch bản ít rủi ro đến kịch bản có ảnh hưởng lớn. Không thử force-detach hoặc xóa node object như cách giả lập power-off nếu chưa hiểu semantics của provider; thao tác sai có thể làm backend nghĩ volume đã rảnh trong khi node cũ vẫn ghi.

## Kịch bản 1: Pod bị thay thế nhưng node không đổi

Mục đích là xác minh dữ liệu không phụ thuộc container instance. Ghi lại sequence và checksum, xóa Pod do StatefulSet quản lý trong namespace test, rồi quan sát Pod mới.

```bash
# Ghi nhận Pod/node và dữ liệu hiện tại
kubectl get pod storage-check-0 -n storage-test -o wide
kubectl exec -n storage-test storage-check-0 -- tail -n 5 /data/records.csv

# Xóa Pod test; StatefulSet sẽ tạo lại cùng ordinal
kubectl delete pod storage-check-0 -n storage-test

# Theo dõi Pod mới
kubectl get pods -n storage-test -w
```

Sau khi Pod mới Ready:

```bash
kubectl get pod storage-check-0 -n storage-test -o wide
kubectl exec -n storage-test storage-check-0 -- tail -n 10 /data/records.csv
kubectl get pvc -n storage-test
```

Kết quả mong đợi: tên PVC theo ordinal vẫn giữ nguyên, PV/volume handle không đổi, file trước đó vẫn đọc được và sequence mới tiếp tục tăng. Kịch bản này chưa xác minh attach sang node khác nếu Pod được schedule lại đúng node cũ.

## Kịch bản 2: Cordon và drain để workload đổi node

Đây là bài kiểm tra graceful node maintenance. Trước tiên xác định node chứa Pod và một node khác có thể mount volume theo topology. Sau đó cordon và drain node trong cluster test.

```bash
# Ghi nhận node đang chạy workload
kubectl get pod storage-check-0 -n storage-test -o wide

# Ngăn scheduler đặt Pod mới lên node cũ
kubectl cordon <source-node>

# Evict workload thông thường trên node cũ
kubectl drain <source-node> --ignore-daemonsets
```

`kubectl drain` có thể bị chặn bởi PodDisruptionBudget, Pod không do controller quản lý, local data hoặc các điều kiện khác. Không thêm `--disable-eviction` hay force option chỉ để làm test vượt qua; hãy hiểu blocker và xử lý theo kế hoạch. `--ignore-daemonsets` bỏ qua Pod do DaemonSet quản lý, không xóa chúng.

Theo dõi việc Pod được tạo lại và volume attach:

```bash
kubectl get pods -n storage-test -o wide -w
kubectl get pvc -n storage-test
kubectl get pv <pv-name>
kubectl get volumeattachments.storage.k8s.io
```

`VolumeAttachment` được dùng cho các driver có attach/detach volume qua external-attacher; không phải mọi loại volume/driver đều tạo object này. Nếu có object liên quan, kiểm tra node, volume handle, trạng thái attached và event.

Khi Pod mới Ready, xác minh:

- Pod chạy trên node khác node nguồn.
- PVC vẫn Bound với PV ban đầu.
- Volume được detach khỏi node cũ và attach vào node mới theo khả năng backend.
- Dữ liệu đã xác nhận ghi trước drain vẫn đọc được.
- Sequence/checksum không có khoảng mất hoặc record hỏng ngoài tiêu chí đã định.
- Ứng dụng tiếp tục ghi được và không có lỗi filesystem/database recovery.

Sau khi kiểm tra xong, nếu node vẫn được dùng, có thể `uncordon` theo kế hoạch test:

```bash
kubectl uncordon <source-node>
```

Không uncordon node đang lỗi thật chỉ để hoàn tất test. Nếu node được thay thế hoặc xóa khỏi pool, thực hiện quy trình của hạ tầng.

## Kịch bản 3: Node failure đột ngột

Drain mô phỏng bảo trì có kiểm soát, không mô phỏng đầy đủ mất điện hoặc kernel crash. Để thử node failure, dùng môi trường test và cơ chế fault injection/provider có thể dừng VM hoặc cô lập node theo cách có kiểm soát. Ghi lại thời điểm fault, trạng thái node, thời gian phát hiện và thời điểm Pod phục hồi.

Các bước quan sát:

1. Ghi sequence cuối cùng đã được ứng dụng xác nhận bền vững.
2. Gây dừng node nguồn qua test harness/provider theo quy trình đã duyệt.
3. Theo dõi Node condition, Pod status và event của StatefulSet.
4. Theo dõi thời gian chờ node unreachable, eviction và việc tạo Pod mới.
5. Quan sát CSI detach/attach, volume operation và lỗi Multi-Attach nếu có.
6. Khi Pod mới Ready, kiểm tra record, checksum, transaction log và application recovery.
7. Ghi nhận RPO/RTO thực tế và so sánh với mục tiêu.

**Cảnh báo về fencing:** nếu node cũ chỉ mất liên lạc với control plane nhưng vẫn còn chạy và truy cập được storage, việc gắn cùng volume read-write lên node mới có thể tạo hai writer đồng thời. Với block storage single-writer, cần xác minh node cũ đã bị fencing/power-off hoặc backend bảo đảm detach an toàn trước khi cho node mới ghi. Không force-detach volume chỉ để giảm thời gian phục hồi nếu chưa chứng minh node cũ không thể ghi nữa.

Kết quả tốt không chỉ là Pod mới chạy được. Cần chứng minh volume không bị attach đồng thời trái phép, database/filesystem recovery thành công và các giao dịch đã commit không bị mất vượt RPO.

## Kịch bản 4: Volume có topology theo zone

Một volume có thể chỉ attach trong zone nơi nó được tạo. Nếu node nguồn nằm ở `zone-a`, Pod mới phải được lập lịch vào node tương thích với PV. Scheduler và CSI topology phải phối hợp để tránh chọn node không thể sử dụng volume.

Kiểm tra zone của node và PV:

```bash
kubectl get nodes -L topology.kubernetes.io/zone
kubectl get pv <pv-name> -o yaml
kubectl describe pod storage-check-0 -n storage-test
```

Nếu PV có `nodeAffinity`, đọc các label/topology requirement. Nếu StorageClass dùng `WaitForFirstConsumer`, xác minh volume được provision ở zone phù hợp với Pod. Nếu workload cần phục hồi sang zone khác, cần backend hỗ trợ replication/failover hoặc quy trình restore sang volume mới ở zone đích.

Không kỳ vọng một PV block disk đơn-zone tự di chuyển sang zone khác chỉ vì Pod có toleration hoặc node affinity. Một chiến lược DR cross-zone có thể cần replica storage, database replication hoặc snapshot/restore; các cách này có RPO/RTO khác nhau và cần kiểm thử riêng.

## Kịch bản 5: Kiểm tra CSI attach/detach và lỗi mount

Khi Pod chuyển node, chuỗi thao tác có thể gồm controller publish/attach, node stage, node publish/mount, rồi reverse các bước khi detach. Tên operation phụ thuộc CSI driver và backend. Nếu operation cũ bị treo, Pod mới có thể ở trạng thái `ContainerCreating` hoặc `Pending` dù scheduler đã gán node.

Kiểm tra object và event:

```bash
kubectl describe pod storage-check-0 -n storage-test
kubectl describe pvc data-storage-check-0 -n storage-test
kubectl describe pv <pv-name>
kubectl get volumeattachments.storage.k8s.io
kubectl get events -n storage-test --sort-by=.metadata.creationTimestamp
```

Kiểm tra log CSI controller và node plugin theo namespace triển khai của driver; tên Pod/namespace khác nhau giữa nhà cung cấp. Không giả định mọi cluster đều dùng cùng tên `kube-system` hoặc cùng label selector.

Một số thông báo thường gặp:

| Dấu hiệu | Khả năng cần kiểm tra |
|---|---|
| `Multi-Attach error` | Volume RWO còn được attach ở node khác, detach chưa hoàn tất hoặc backend chưa cập nhật trạng thái. |
| `FailedMount` | Node plugin, filesystem, permission, secret/credential CSI hoặc volume backend lỗi. |
| `FailedAttachVolume` | Controller attach, quota/limit, topology hoặc backend API lỗi. |
| Pod gán node nhưng `ContainerCreating` lâu | Attach/mount, image pull, CNI hoặc runtime; xem event để tách nguyên nhân. |
| PVC `Pending` | StorageClass, provisioner, topology, quota hoặc capacity. |
| PVC Bound nhưng Pod Pending | Node affinity/topology, taint, tài nguyên hoặc volume attachment constraint. |

Không xóa `VolumeAttachment` object bằng tay để ép attach/detach nếu chưa theo tài liệu driver/provider. Object này phản ánh operation mà controller quản lý; xóa thủ công có thể làm trạng thái Kubernetes lệch với backend và tăng nguy cơ split-brain.

## Kiểm thử dữ liệu ở tầng ứng dụng

File còn tồn tại không có nghĩa dữ liệu nhất quán. Cần chọn phép kiểm tra phù hợp với ứng dụng.

### Với file/object workload

- Ghi record có sequence ID tăng dần và checksum.
- Sau mỗi lần ghi, flush theo semantics của ứng dụng và xác nhận thao tác hoàn tất.
- Sau relocation, đọc lại toàn bộ hoặc sample theo kế hoạch và kiểm tra checksum.
- Kiểm tra không có file bị truncate, record trùng hoặc tên file ghi đè ngoài ý muốn.
- Nếu có concurrent writer, kiểm tra locking và semantics của filesystem.

### Với database

- Dùng transaction có ID duy nhất và ghi nhận transaction đã commit ở client.
- Kiểm tra WAL/binlog/recovery log theo công cụ database.
- Chạy consistency check hoặc integrity check do database cung cấp.
- Xác minh sequence, row count, foreign key và invariant nghiệp vụ.
- Kiểm tra replica lag và trạng thái replication nếu database có replica.
- Đối chiếu transaction đã commit với record tồn tại sau phục hồi.

Không dùng `tail` một file làm bằng chứng database bền vững. Database có thể cần crash recovery và replay transaction log trước khi được phép nhận traffic. Snapshot của volume cũng không mặc nhiên nhất quán ở cấp ứng dụng nếu nhiều file/volume được cập nhật đồng thời.

## Kiểm tra StatefulSet và PVC retention

StatefulSet gắn Pod ordinal với PVC được tạo từ `volumeClaimTemplates`. Ví dụ `storage-check-0` dùng claim `data-storage-check-0`. Khi Pod được tạo lại cùng ordinal, nó tiếp tục dùng claim tương ứng.

Kiểm tra trạng thái:

```bash
kubectl get statefulset storage-check -n storage-test -o yaml
kubectl get pvc -n storage-test
kubectl get pv
```

Xác minh `persistentVolumeClaimRetentionPolicy` nếu được khai báo. Với chính sách `whenDeleted: Delete` hoặc `whenScaled: Delete`, PVC có thể bị xóa theo hành động tương ứng. Nếu test mục tiêu chỉ là Pod đổi node, hãy giữ PVC và StatefulSet theo policy an toàn; không xóa StatefulSet/PVC ngoài kế hoạch.

Nếu dùng Deployment thay cho StatefulSet, cần đảm bảo controller và chiến lược rollout không tạo hai Pod cùng dùng một RWO volume trên hai node. `RollingUpdate` với `maxSurge` có thể tạo Pod mới trước khi Pod cũ dừng; điều này có thể gây Multi-Attach hoặc lỗi mount. Với workload chỉ có một writer, cần chọn strategy và application locking phù hợp, ví dụ `Recreate` khi chấp nhận downtime hoặc dùng controller stateful thích hợp.

## Kiểm thử snapshot và restore

Kiểm thử relocation xác minh volume đang tồn tại có thể được dùng lại. Nó không chứng minh backup có thể phục hồi sau khi volume bị xóa, corruption hoặc thao tác nhầm. Cần có bài test snapshot/restore riêng.

Ví dụ VolumeSnapshot:

```yaml
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshot
metadata:
  name: storage-check-before-fault
  namespace: storage-test
spec:
  volumeSnapshotClassName: <snapshot-class>
  source:
    persistentVolumeClaimName: data-storage-check-0
```

`<snapshot-class>` là placeholder. CSI snapshot controller, CRD và driver phải hỗ trợ snapshot. Với database, cần quiesce hoặc dùng cơ chế backup nhất quán của database/operator nếu yêu cầu application-consistent snapshot.

Sau khi snapshot Ready, có thể tạo PVC mới từ snapshot để kiểm thử restore:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: storage-check-restore
  namespace: storage-test
spec:
  storageClassName: <storage-class>
  dataSource:
    name: storage-check-before-fault
    kind: VolumeSnapshot
    apiGroup: snapshot.storage.k8s.io
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 2Gi
```

Restore PVC cần StorageClass, dung lượng và access mode tương thích với snapshot/backend. Đọc dữ liệu từ PVC mới trong Pod kiểm thử riêng; không mount đồng thời volume production read-write vào Pod khác. So sánh checksum và consistency với restore point đã định nghĩa.

## Đo thời gian phục hồi và các chỉ số cần thu thập

Đo thời gian theo từng giai đoạn giúp xác định bottleneck. Có thể ghi các mốc:

| Mốc | Thời điểm cần ghi |
|---|---|
| T0 | Bắt đầu fault injection hoặc drain. |
| T1 | Node được phát hiện NotReady/unreachable hoặc bắt đầu eviction. |
| T2 | Pod cũ kết thúc hoặc được xác định không còn writer. |
| T3 | Pod mới được tạo và scheduler gán node. |
| T4 | Volume detach/attach hoàn tất. |
| T5 | Filesystem mount và container start hoàn tất. |
| T6 | Application recovery/consistency check hoàn tất. |
| T7 | Readiness thành công và workload nhận traffic. |

Tổng RTO có thể được đo từ T0 đến T7 theo định nghĩa tổ chức. Với database, có thể cần thêm thời điểm giao dịch đầu tiên thành công sau recovery. Thu thập thêm:

- Thời gian scheduler tìm node phù hợp.
- Thời gian CSI provision/attach/detach/mount.
- Thời gian node mới Ready và CNI/CSI node plugin sẵn sàng.
- Số lần retry và lỗi volume operation.
- Dung lượng/IOPS/throughput/latency trước và sau relocation.
- Số transaction mất, trùng hoặc cần replay.
- PVC/PV identity và zone trước/sau.
- Số lần Pod restart, readiness failure và application recovery.

Kết quả cần so sánh với RPO/RTO và SLO của workload. Nếu storage attach mất 4 phút nhưng ứng dụng recovery mất 20 phút, chỉ tối ưu CSI sẽ không giải quyết phần lớn thời gian phục hồi.

## Ma trận pass/fail theo loại storage

| Loại storage | Di chuyển cùng node pool/zone | Di chuyển sang node khác zone | Kiểm tra trọng tâm |
|---|---|---|---|
| Network block volume đơn-zone | Thường có thể sau detach/attach. | Thường không thể attach trực tiếp nếu backend zone-bound. | Single attachment, fencing, detach timeout, data integrity. |
| Network file storage hỗ trợ multi-node | Có thể mount lại trên node khác. | Tùy backend, network và zone replication. | RWX semantics, locking, throughput, stale handle và reconnect. |
| Local PV | Bị ràng buộc với node qua node affinity. | Không di chuyển như volume mạng. | Pod Pending khi node mất; kế hoạch rebuild/replicate/restore. |
| Replicated/distributed storage | Tùy topology và policy của hệ thống storage. | Có thể hỗ trợ nếu replica đủ và policy cho phép. | Quorum, replica health, rebuild time, consistency và failure domain. |
| CSI snapshot restore | Tạo volume mới từ snapshot theo khả năng driver. | Có thể restore sang zone khác nếu snapshot/backend hỗ trợ. | Snapshot consistency, restore duration và dữ liệu tại restore point. |

Kết quả mong đợi phải dựa trên capability được công bố của backend và driver. Không áp một tiêu chí “mọi PVC phải chuyển được sang mọi node/zone” cho mọi loại storage.

## Chẩn đoán khi workload không chạy lại sau khi đổi node

Bắt đầu từ trạng thái Pod và PVC:

```bash
# Pod đang ở node nào và phase gì?
kubectl get pods -n storage-test -o wide

# Lý do scheduling, mount hoặc container start
kubectl describe pod storage-check-0 -n storage-test

# Claim có còn Bound không?
kubectl get pvc -n storage-test -o wide
kubectl describe pvc data-storage-check-0 -n storage-test

# PV đang bind với claim nào, có node affinity không?
kubectl get pv <pv-name> -o yaml

# Các VolumeAttachment nếu driver sử dụng attach/detach
kubectl get volumeattachments.storage.k8s.io

# Event gần đây
kubectl get events -n storage-test --sort-by=.metadata.creationTimestamp
```

Sau đó kiểm tra theo lớp:

1. **Scheduler:** node mới có đủ CPU/memory, Pod slots, taint/toleration, affinity và topology không?
2. **PVC/PV:** claim còn Bound, volumeName có đúng và PV có node affinity phù hợp không?
3. **CSI controller:** attach/detach operation có hoàn tất không, provider có báo volume còn attached không?
4. **CSI node plugin:** node mới có plugin, driver, mount capability và credential phù hợp không?
5. **Backend:** volume có ở trạng thái available/attached đúng node, còn quota/capacity và không có lỗi provider không?
6. **Filesystem:** filesystem có cần recovery, mount option hoặc quyền truy cập phù hợp không?
7. **Application:** database recovery, file lock, permission, connection và readiness có thành công không?

Nếu Pod Pending vì topology, thay đổi storage/scheduling plan theo thiết kế. Nếu Multi-Attach, xác minh node cũ đã thực sự dừng ghi và detach backend đã hoàn tất trước khi can thiệp. Nếu filesystem/database báo corruption, dừng writer và chuyển sang quy trình phục hồi; không tiếp tục ghi để “thử xem có hết lỗi không”.

## Runbook kiểm thử storage relocation

### Trước test

1. Xác định owner, workload class, RPO/RTO và tiêu chí pass/fail.
2. Chọn cluster, namespace, StorageClass và CSI driver đại diện.
3. Xác nhận node nguồn/đích, zone, topology và access mode.
4. Kiểm tra reclaim policy, StatefulSet PVC retention và backup/snapshot.
5. Ghi lại PVC, PV, volume handle, node, zone, sequence/checksum và thời điểm baseline.
6. Bảo đảm chỉ dữ liệu thử nghiệm nằm trên volume.

### Trong test

1. Ghi dữ liệu có sequence/transaction ID và xác nhận commit/flush.
2. Thực hiện một fault duy nhất theo kịch bản đã chọn: Pod replacement, drain, node shutdown hoặc CSI restart.
3. Ghi lại Node condition, Pod event, scheduler event và CSI operation.
4. Xác minh volume được detach an toàn, không có writer cũ còn hoạt động.
5. Chờ Pod mới mount volume và đạt readiness.
6. Kiểm tra dữ liệu, checksum, transaction consistency và khả năng ghi tiếp.
7. Đo thời gian từng giai đoạn và RPO/RTO thực tế.

### Sau test

1. Khôi phục node/pool và trạng thái scheduling theo kế hoạch.
2. Xác nhận PVC/PV và backend volume không bị thay đổi ngoài dự kiến.
3. Kiểm tra workload không còn event lỗi, mount treo hoặc replica thiếu.
4. Lưu kết quả, log đã loại bỏ thông tin nhạy cảm và bằng chứng checksum.
5. Dọn tài nguyên thử nghiệm theo reclaim policy đã hiểu; xác nhận dữ liệu production không bị ảnh hưởng.
6. Tạo action item cho lỗi về topology, timeout, capacity, fencing, backup hoặc application recovery.

## Những sai lầm thường gặp

- Chỉ restart Pod trên cùng node rồi kết luận storage relocation đã đạt.
- Xóa PVC trong lúc test dù mục tiêu chỉ là thay Pod hoặc đổi node.
- Nhầm RWO là chỉ một Pod được mount; bỏ qua RWOP và giới hạn backend.
- Giả định mọi volume có thể chuyển zone hoặc node tự do.
- Coi PVC `Bound` là bằng chứng volume đã attach/mount thành công.
- Coi Pod `Running` là bằng chứng dữ liệu không mất hoặc database nhất quán.
- Dùng file append đơn giản để kết luận transaction durability của database.
- Force-detach volume khi node cũ có thể vẫn ghi, gây split-brain/corruption.
- Xóa VolumeAttachment object thủ công để vượt lỗi Multi-Attach.
- Bỏ qua PVC retention policy hoặc PV reclaim policy.
- Không thử snapshot/restore và cho rằng replication thay thế backup.
- Chỉ đo thời gian Pod Ready mà không tách thời gian scheduler, attach, mount và application recovery.

## Ghi nhớ

Kiểm thử lưu trữ bền vững khi workload đổi node phải xác minh đúng PVC/PV, volume backend, topology, CSI detach/attach, mount và dữ liệu ở tầng ứng dụng. Pod replacement trên cùng node chỉ kiểm tra một phần; drain và node failure mới kiểm tra đường di chuyển, nhưng cần tách graceful maintenance khỏi abrupt failure.

RWO giới hạn theo node, RWOP giới hạn theo Pod khi driver hỗ trợ; volume có thể bị ràng buộc theo zone hoặc node. Không force-detach trước khi node cũ được fencing an toàn. Kiểm tra sequence/checksum hoặc transaction consistency, đo RPO/RTO, và thực hiện snapshot/restore riêng để chứng minh khả năng phục hồi. Mọi fault injection cần chạy trên môi trường test với dữ liệu riêng, reclaim policy đã hiểu và tiêu chí abort rõ ràng.
