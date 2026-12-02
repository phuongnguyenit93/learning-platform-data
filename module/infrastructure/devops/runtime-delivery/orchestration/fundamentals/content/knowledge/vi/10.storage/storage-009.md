# Đánh giá hiệu năng, dung lượng, sao lưu và khả năng phục hồi dữ liệu

Một workload có thể chạy ổn định về CPU và memory nhưng vẫn chậm hoặc ngừng hoạt động vì storage không đáp ứng được yêu cầu. Database có thể cần độ trễ ghi thấp và nhiều IOPS; dịch vụ xử lý tệp lớn cần throughput cao; ứng dụng lưu log có thể tăng dung lượng nhanh; còn hệ thống quan trọng phải khôi phục được dữ liệu sau khi xóa nhầm, lỗi phần cứng hoặc sự cố trên cả một vùng hạ tầng.

Vì vậy, đánh giá storage cần nhìn đồng thời bốn khía cạnh: **hiệu năng**, **dung lượng**, **sao lưu** và **khả năng phục hồi**. Trong Kubernetes, PVC và StorageClass giúp workload yêu cầu volume, CSI kết nối cluster với hệ thống lưu trữ, còn snapshot và các công cụ backup hỗ trợ bảo vệ dữ liệu. Tuy nhiên, tạo được PVC hoặc snapshot chưa chứng minh rằng ứng dụng có hiệu năng phù hợp hay dữ liệu có thể phục hồi trong thời gian cam kết.

Trong module **DevOps Orchestration Fundamentals**, người học cần hiểu cách workload được điều phối cùng lưu trữ trên cluster. Bài học này trình bày cách đánh giá storage theo nhu cầu ứng dụng, kiểm tra capacity và performance, thiết kế backup có tính nhất quán, đặt mục tiêu RPO/RTO và thực hành phục hồi để xác nhận dữ liệu dùng được.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt latency, IOPS, throughput và capacity khi đánh giá hệ thống lưu trữ.
- Đọc các chỉ số storage theo loại workload và nhận diện dấu hiệu nghẽn.
- Giải thích vai trò của PV, PVC, StorageClass, CSI và volume snapshot trong Kubernetes.
- Lập kế hoạch dung lượng dựa trên dữ liệu hiện tại, tốc độ tăng trưởng và khoảng dự phòng.
- Phân biệt snapshot, replication và backup; lựa chọn cách bảo vệ dữ liệu phù hợp.
- Xây dựng mục tiêu RPO/RTO và quy trình restore có thể kiểm chứng.

## 1. Bốn khía cạnh cần đánh giá

### Latency: thời gian hoàn tất một thao tác I/O

**Latency** là thời gian từ khi ứng dụng gửi yêu cầu đọc/ghi đến khi thao tác được hoàn tất hoặc được xác nhận theo semantics của hệ thống. Latency thường được đo bằng mili giây (ms) hoặc micro giây (µs). Với database giao dịch, độ trễ ghi nhỏ và ổn định có thể quan trọng hơn throughput tối đa.

Không nên chỉ nhìn latency trung bình. Trung bình thấp có thể che giấu những đợt chậm kéo dài ảnh hưởng đến người dùng. Hãy quan sát percentile như p50, p95 và p99:

- p50 cho biết độ trễ ở mức trung vị.
- p95 cho biết 95% thao tác hoàn tất trong hoặc dưới mức này.
- p99 giúp phát hiện các đuôi độ trễ cao mà một nhóm nhỏ request phải chịu.

Nếu p50 ổn định nhưng p99 tăng mạnh, hệ thống có thể gặp burst, queueing, tranh chấp I/O hoặc hoạt động nền như snapshot, rebuild và garbage collection.

### IOPS: số thao tác đọc/ghi mỗi giây

**IOPS** (Input/Output Operations Per Second) biểu thị số thao tác I/O hoàn tất trong một giây. IOPS hữu ích khi workload tạo nhiều thao tác nhỏ, ví dụ database với nhiều truy vấn ngẫu nhiên hoặc hệ thống metadata.

IOPS luôn cần được xem cùng kích thước I/O, tỷ lệ đọc/ghi và độ trễ. Một volume đạt nhiều IOPS với block nhỏ chưa chắc truyền được lượng dữ liệu lớn. Ngược lại, workload đọc tuần tự block lớn có thể đạt throughput cao với IOPS thấp hơn.

### Throughput: lượng dữ liệu truyền mỗi giây

**Throughput** là lượng dữ liệu đọc hoặc ghi trong một đơn vị thời gian, thường dùng MiB/s hoặc GiB/s. Nó quan trọng với xử lý video, backup, phân tích dữ liệu, streaming và sao chép tệp lớn.

Một hệ thống có throughput cao vẫn có thể không phù hợp với database nhạy latency. Cũng có trường hợp volume được cấp throughput tốt nhưng workload bị giới hạn bởi network, CPU, filesystem, queue depth hoặc giới hạn của node.

### Capacity: dung lượng lưu trữ

**Capacity** là lượng dữ liệu có thể lưu. Khi lập kế hoạch, cần phân biệt dung lượng đã cấp, dung lượng thực tế sử dụng và dung lượng còn trống. PVC yêu cầu một kích thước không có nghĩa toàn bộ backend storage đã được ghi dữ liệu ngay; cơ chế cấp phát có thể là thin provisioning hoặc thick provisioning tùy hệ thống.

Ngoài dữ liệu ứng dụng, cần tính phần tăng thêm từ log, index, temporary files, journal, WAL/binlog, snapshot, bản sao dữ liệu và metadata. Một database có dung lượng dữ liệu tăng chậm nhưng WAL hoặc log giữ lại quá lâu vẫn có thể làm đầy volume.

## 2. Đọc hiệu năng theo loại workload

Không có một chỉ số duy nhất đại diện cho chất lượng storage. Nên mô tả workload trước khi chọn loại volume hoặc tier.

| Loại workload | Đặc điểm I/O | Chỉ số thường cần ưu tiên |
|---|---|---|
| Database giao dịch | Nhiều thao tác nhỏ, đọc/ghi ngẫu nhiên, commit cần xác nhận | p95/p99 latency, IOPS, fsync/write latency |
| Kho dữ liệu hoặc phân tích | Đọc/ghi tuần tự, tệp lớn, scan dữ liệu | Throughput, thời gian hoàn thành job |
| Hệ thống log | Ghi liên tục, tăng dung lượng theo lưu lượng | Write throughput, latency, dung lượng và retention |
| Object/file repository | Nhiều tệp, kích thước không đồng đều, truy cập qua mạng | Throughput, request latency, concurrency và dung lượng |
| Cache hoặc scratch data | Dữ liệu tạm, có thể tạo lại | IOPS/throughput, thời gian tạo lại và chi phí |

Hãy xác định kích thước I/O điển hình, tỷ lệ read/write, mức concurrency, độ sâu hàng đợi, thời gian tải cao điểm và độ nhạy của ứng dụng với latency. Benchmark nên mô phỏng gần với mẫu truy cập thật; một phép thử tuần tự lớn không đại diện cho database giao dịch.

### Đọc latency cùng queue depth

Khi nhiều yêu cầu cùng chờ storage, queue depth có thể tăng và kéo latency lên. Nếu tăng concurrency làm throughput tăng đến một ngưỡng rồi latency p99 tăng nhanh, backend có thể đã gần giới hạn. Thêm nhiều Pod cùng truy cập một volume hoặc backend có thể làm tranh chấp nặng hơn thay vì tăng hiệu năng.

### Phân biệt hiệu năng volume và hiệu năng ứng dụng

Độ trễ mà ứng dụng quan sát có thể gồm thời gian ở client, filesystem, kernel, network, storage controller và backend. Vì vậy, hãy đối chiếu metric từ nhiều lớp: ứng dụng, node, CSI driver và hệ thống storage. Nếu chỉ nhìn metric của volume, có thể bỏ sót CPU throttling, lock contention, network congestion hoặc cách ứng dụng phát I/O.

## 3. Storage trong Kubernetes: PV, PVC, StorageClass và CSI

Kubernetes tách yêu cầu lưu trữ của workload khỏi cách backend được cấp phát.

- **PersistentVolume (PV):** đại diện cho một tài nguyên lưu trữ có thể được Pod sử dụng.
- **PersistentVolumeClaim (PVC):** yêu cầu của ứng dụng về dung lượng, access mode và các đặc tính lưu trữ.
- **StorageClass:** mô tả loại lưu trữ và provisioner dùng để cấp volume động.
- **Container Storage Interface (CSI):** giao diện để Kubernetes phối hợp với driver lưu trữ trong việc tạo, attach, mount, resize và snapshot volume theo khả năng driver hỗ trợ.

Ví dụ PVC yêu cầu 100 GiB từ StorageClass `fast-ssd`:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: database-data
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: fast-ssd
  resources:
    requests:
      storage: 100Gi
```

Nếu StorageClass hỗ trợ dynamic provisioning và CSI provisioner hoạt động, Kubernetes có thể yêu cầu backend tạo volume phù hợp rồi bind PV với PVC. Pod tham chiếu PVC thay vì cần biết chi tiết thiết bị lưu trữ phía dưới.

Ví dụ Pod sử dụng claim:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: database-check
spec:
  containers:
    - name: tools
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: database-data
          mountPath: /var/lib/database
  volumes:
    - name: database-data
      persistentVolumeClaim:
        claimName: database-data
```

Pod trên chỉ minh họa cách mount claim; trong môi trường thực tế, không nên gắn một volume đang chứa dữ liệu database vào Pod kiểm tra tùy tiện khi database chính còn hoạt động. Việc truy cập đồng thời phải tuân theo semantics của backend và ứng dụng.

### Access mode không phải cơ chế khóa dữ liệu

Các access mode như `ReadWriteOnce`, `ReadOnlyMany`, `ReadWriteMany` và `ReadWriteOncePod` mô tả cách volume có thể được mount theo khả năng của backend và driver. Chúng không thay thế khóa ở tầng ứng dụng hoặc cơ chế bảo đảm tính nhất quán khi nhiều tiến trình ghi cùng dữ liệu.

Ví dụ, `ReadWriteOnce` thường cho phép volume được mount read-write bởi một node tại một thời điểm; nhiều Pod trên cùng node vẫn có thể cùng truy cập volume tùy backend và cấu hình. `ReadWriteMany` chỉ phù hợp khi driver/backend hỗ trợ truy cập read-write từ nhiều node. Hãy kiểm tra tài liệu của CSI driver và storage platform.

### VolumeMode: filesystem và block

PVC có thể dùng `Filesystem` hoặc `Block` tùy loại ứng dụng và driver. Filesystem thường được mount vào đường dẫn trong container. Raw block được đưa vào container như thiết bị block để ứng dụng tự quản lý định dạng và I/O. Chọn sai mode có thể khiến ứng dụng không đọc được volume hoặc cần tự xử lý thao tác format.

### Binding và topology

Với storage gắn với một zone hoặc node, vị trí volume ảnh hưởng đến nơi Pod có thể chạy. StorageClass có `volumeBindingMode: WaitForFirstConsumer` có thể trì hoãn cấp phát/bind volume đến khi scheduler biết vị trí Pod, giúp volume được tạo ở topology phù hợp. Nếu dùng volume có ràng buộc zone, cần bảo đảm Pod có thể được schedule ở zone chứa volume.

## 4. Chọn StorageClass và kiểm tra hiệu năng được cấp

Tên StorageClass như `fast-ssd` hoặc `standard` chỉ là tên do cluster đặt; không tự nó bảo đảm một mức IOPS hay latency. Các tham số thực tế phụ thuộc provisioner, backend và cấu hình cloud hoặc storage appliance.

Khi chọn StorageClass, hãy xác minh:

- Loại media hoặc tier: SSD, HDD, network block, file hoặc object.
- IOPS và throughput tối đa, cách giới hạn theo volume hoặc theo tổng backend.
- Latency dự kiến và hành vi khi tải burst.
- Cơ chế burst credit, throttling hoặc giới hạn theo kích thước volume.
- Khả năng resize, snapshot, clone và replication.
- Topology, zone, attach limit trên node và giới hạn số volume.
- Encryption, key management, reclaim policy và khả năng phục hồi.

Một số backend tăng hiệu năng theo kích thước volume; một số khác yêu cầu chọn tier hoặc provisioned IOPS riêng. Cần thử nghiệm với dung lượng và concurrency dự kiến, vì kết quả benchmark trên volume nhỏ có thể khác volume production.

Không nên chỉ chọn volume đắt nhất. Hãy phân loại workload theo yêu cầu, dùng tier phù hợp và đo p95/p99 latency, throughput cùng IOPS trong tải thực tế. Với ứng dụng quan trọng, nên có ngưỡng cảnh báo và quy trình kiểm tra sau khi thay StorageClass hoặc đổi tier.

## 5. Lập kế hoạch dung lượng và tăng trưởng

Dung lượng cần cấp phải dựa trên dữ liệu hiện tại, tốc độ tăng trưởng, retention và khoảng dự phòng.

Một cách ước lượng đơn giản:

\[
\text{Capacity}_{planned} \approx
\text{Data}_{current} \times (1 + g)^t
\times (1 + o) \times (1 + h)
\]

Trong đó `g` là tốc độ tăng trưởng theo kỳ, `t` là số kỳ dự báo, `o` là tỷ lệ overhead và `h` là tỷ lệ headroom. Công thức này chỉ phù hợp khi tốc độ tăng trưởng gần ổn định; với dữ liệu theo mùa hoặc workload biến động, nên dùng lịch sử theo ngày/tuần và kịch bản tải cao.

### Ví dụ tính capacity

Một database đang sử dụng 600 GiB dữ liệu. Dự báo tăng 5% mỗi tháng trong 6 tháng. Dung lượng dữ liệu ước tính:

\[
600 \times 1.05^6 \approx 804 \text{ GiB}
\]

Nếu cần thêm 15% cho index, WAL và overhead, cùng 20% headroom để tránh volume thường xuyên gần đầy, ngân sách sơ bộ là:

\[
804 \times 1.15 \times 1.20 \approx 1{,}109 \text{ GiB}
\]

Có thể chọn dung lượng cấp phát gần mức 1.1 TiB hoặc lớn hơn theo bước tăng của backend. Đây là ước lượng; cần kiểm tra WAL retention, snapshot growth, backup staging và giới hạn tối đa của volume.

### Theo dõi tốc độ đầy volume

Đừng chỉ cảnh báo khi filesystem đã gần 100%. Theo dõi:

- Dung lượng đã dùng và còn trống theo volume/filesystem.
- Tốc độ tăng dung lượng theo ngày hoặc tuần.
- Số inode còn lại nếu filesystem sử dụng inode hữu hạn.
- Mức tăng của log, WAL/binlog, index và temporary files.
- Dung lượng snapshot, backup và bản sao dữ liệu trên backend.
- Thời gian dự kiến đến khi đầy dựa trên tốc độ tăng gần đây.

Một volume còn 20% trống nhưng tăng 10% mỗi ngày có thể cần xử lý sớm hơn volume còn 5% nhưng gần như không tăng. Dự báo thời gian đến khi đầy giúp lập kế hoạch resize hoặc dọn dẹp trước khi ứng dụng bị ảnh hưởng.

### Mở rộng PVC

Nếu StorageClass và CSI driver hỗ trợ expansion, có thể tăng `spec.resources.requests.storage` của PVC. Ví dụ:

```bash
kubectl patch pvc database-data -p '{"spec":{"resources":{"requests":{"storage":"150Gi"}}}}'
kubectl get pvc database-data
kubectl describe pvc database-data
```

Sau khi backend mở rộng, filesystem có thể cần resize online hoặc khi remount tùy filesystem, driver và Kubernetes version. Việc tăng PVC thường không đồng nghĩa có thể thu nhỏ volume. Trước khi resize, kiểm tra khả năng hỗ trợ của StorageClass/CSI và bảo đảm backup hợp lệ.

## 6. Snapshot, replication và backup khác nhau như thế nào?

Ba cơ chế này thường được nhắc cùng nhau nhưng phục vụ mục tiêu khác nhau.

| Cơ chế | Mục tiêu chính | Giới hạn cần hiểu |
|---|---|---|
| Snapshot | Ghi lại trạng thái volume tại một thời điểm hoặc theo semantics của backend | Có thể phụ thuộc cùng backend/failure domain; không tự bảo đảm nhất quán ứng dụng |
| Replication | Duy trì bản sao dữ liệu ở node, vùng hoặc hệ thống khác để tăng khả năng sẵn sàng | Lỗi logic hoặc xóa nhầm có thể được nhân sang bản sao; không thay thế lịch sử backup |
| Backup | Lưu bản dữ liệu có thể dùng để khôi phục sau sự cố hoặc lỗi vận hành | Cần kiểm tra tính toàn vẹn, retention, quyền truy cập và khả năng restore |

Snapshot rất hữu ích để tạo điểm khôi phục nhanh hoặc làm nguồn cho clone/test. Nhưng snapshot lưu cùng storage account, cùng cluster hoặc cùng vùng lỗi có thể mất cùng hệ thống chính. Backup cần có bản sao ở vị trí tách biệt phù hợp với mô hình rủi ro, ví dụ account/project khác, region khác hoặc hệ thống backup độc lập.

Replication có thể giúp chuyển đổi khi một node hoặc zone hỏng, nhưng nếu ứng dụng ghi nhầm dữ liệu hoặc ransomware mã hóa file, thay đổi có thể được replicate. Backup giữ các điểm khôi phục theo thời gian và chính sách retention để có thể quay lại trước thời điểm lỗi.

## 7. Tạo snapshot trong Kubernetes

Kubernetes hỗ trợ volume snapshot qua CSI snapshot mechanism khi cluster đã cài snapshot controller và CSI driver hỗ trợ tính năng này. `VolumeSnapshotClass` mô tả cách tạo snapshot cho một loại backend.

Ví dụ khai báo VolumeSnapshot:

```yaml
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshot
metadata:
  name: database-data-before-upgrade
spec:
  volumeSnapshotClassName: csi-snapshot-class
  source:
    persistentVolumeClaimName: database-data
```

Kiểm tra trạng thái:

```bash
kubectl get volumesnapshot
kubectl describe volumesnapshot database-data-before-upgrade
```

Snapshot chỉ được tạo thành công khi CRD, snapshot controller, CSI snapshotter và backend hỗ trợ. Cần kiểm tra `readyToUse`, kích thước, thời điểm tạo và lỗi trong Events. Việc API object tồn tại chưa có nghĩa snapshot đã hoàn tất hoặc có thể restore.

Có thể tạo PVC mới từ snapshot bằng `dataSource` nếu CSI driver và backend hỗ trợ:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: database-data-restore-test
spec:
  storageClassName: fast-ssd
  dataSource:
    name: database-data-before-upgrade
    kind: VolumeSnapshot
    apiGroup: snapshot.storage.k8s.io
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 100Gi
```

PVC restore phải có dung lượng và StorageClass tương thích với snapshot. Khi phục hồi vào một namespace hoặc cluster khác, cần xác nhận quyền truy cập snapshot và cách backend chia sẻ snapshot giữa các phạm vi đó.

## 8. Tính nhất quán dữ liệu khi backup

Một snapshot ở mức block có thể ghi lại trạng thái volume tại một thời điểm, nhưng ứng dụng có thể đang ghi dữ liệu hoặc cập nhật nhiều file liên quan. Vì vậy, cần phân biệt:

- **Crash-consistent:** trạng thái tương tự như hệ thống bị mất điện đột ngột; filesystem hoặc database có thể cần journal recovery khi khởi động.
- **Application-consistent:** ứng dụng đã được đưa vào trạng thái an toàn để backup, ví dụ flush buffer, hoàn tất transaction, khóa/quiesce ghi hoặc dùng công cụ backup chuyên dụng.

Với database, ưu tiên cơ chế backup native hoặc tích hợp có hiểu biết về transaction log/WAL. Có thể cần backup full kết hợp incremental và log shipping để phục hồi đến một thời điểm. Snapshot volume có thể là một phần của quy trình, nhưng phải tuân theo hướng dẫn nhất quán dữ liệu của database và backend.

Nếu ứng dụng ghi dữ liệu trên nhiều PVC, snapshot từng volume độc lập có thể tạo ra các thời điểm khác nhau. Một giao dịch có thể đã được ghi vào volume A nhưng chưa được ghi vào volume B. Khi cần consistency group hoặc snapshot nhiều volume cùng thời điểm, phải dùng tính năng mà backend/CSI thực sự hỗ trợ hoặc phối hợp quiesce ứng dụng trước khi snapshot.

Backup cần ghi lại cả metadata cần để phục hồi: manifest Kubernetes, cấu hình StorageClass, thông tin PVC/PV, Secret hoặc key cần thiết, phiên bản ứng dụng và thứ tự khởi động dependency. Bản dữ liệu tốt nhưng thiếu encryption key hoặc cấu hình kết nối có thể không sử dụng được.

## 9. RPO và RTO: đặt mục tiêu phục hồi có thể đo

**Recovery Point Objective (RPO)** là lượng dữ liệu tối đa tổ chức chấp nhận mất, thường biểu diễn bằng thời gian. RPO 15 phút nghĩa là trong kịch bản sự cố được xét, tổ chức chấp nhận phục hồi về một điểm dữ liệu không cũ hơn khoảng 15 phút so với thời điểm sự cố.

**Recovery Time Objective (RTO)** là thời gian mục tiêu để khôi phục dịch vụ về mức hoạt động được chấp nhận sau sự cố. RTO có thể bao gồm thời gian phát hiện, quyết định phục hồi, cấp tài nguyên, restore dữ liệu, kiểm tra tính toàn vẹn và đưa lưu lượng trở lại.

Ví dụ:

| Mục tiêu | Giá trị giả định | Hệ quả thiết kế |
|---|---:|---|
| RPO | 15 phút | Backup/log phải có tần suất và độ trễ đủ đáp ứng mức mất dữ liệu này |
| RTO | 2 giờ | Quy trình cấp volume, restore, kiểm tra và chuyển traffic phải hoàn thành trong 2 giờ |

Backup mỗi ngày có thể không đáp ứng RPO 15 phút nếu không có transaction log hoặc cơ chế backup tăng dần phù hợp. Một bản snapshot tạo rất nhanh cũng không đảm bảo RTO 2 giờ nếu restore backend mất nhiều giờ hoặc ứng dụng cần kiểm tra thủ công phức tạp.

RPO/RTO cần được đặt theo từng dịch vụ và mức độ quan trọng của dữ liệu. Không phải mọi PVC trong cluster đều cần cùng một chính sách. Cache có thể tạo lại và chấp nhận RPO/RTO khác với database giao dịch hoặc kho hồ sơ.

## 10. Thiết kế chính sách backup và retention

Một chính sách backup nên xác định rõ:

- Phạm vi: PVC, database, object, cấu hình Kubernetes, Secret và dependency nào cần bảo vệ.
- Tần suất: full, incremental, snapshot và log backup được thực hiện bao lâu một lần.
- Retention: giữ bao nhiêu bản theo ngày/tuần/tháng và thời hạn lưu trữ bắt buộc.
- Vị trí: lưu ở đâu, có tách khỏi cluster/account/region chính hay không.
- Bảo mật: encryption khi truyền và khi lưu, quản lý key, quyền truy cập và audit.
- Tính bất biến: có cơ chế chống xóa/sửa bản backup trong khoảng thời gian bảo vệ hay không.
- Kiểm chứng: kiểm tra checksum, catalog, trạng thái job và restore thử định kỳ.
- Người chịu trách nhiệm: ai nhận cảnh báo, xử lý backup thất bại và phê duyệt phục hồi.

Quy tắc 3-2-1 thường được dùng như một hướng dẫn: có nhiều bản sao, lưu trên nhiều loại phương tiện hoặc hệ thống độc lập, và có ít nhất một bản sao ở vị trí khác. Có thể mở rộng bằng bản sao offline hoặc immutable để giảm nguy cơ bị xóa cùng dữ liệu chính. Điều quan trọng là các bản sao phải độc lập trước những rủi ro mà tổ chức muốn chống chịu.

Không coi một Job backup chạy thành công là bằng chứng đủ. Cần xác nhận dữ liệu được tạo, truyền hết, lưu đúng nơi, có thể giải mã và có thể restore. Theo dõi cả backup age, duration, size, error rate và số ngày kể từ lần restore test gần nhất.

## 11. Thực hành phục hồi và xác nhận dữ liệu

Một quy trình restore thường có các bước:

1. Xác định sự cố và chọn điểm phục hồi đáp ứng RPO.
2. Chọn bản backup/snapshot phù hợp và kiểm tra trạng thái, checksum, key cùng metadata.
3. Chuẩn bị namespace, StorageClass, PVC hoặc backend đích có đủ capacity và performance.
4. Restore dữ liệu vào volume hoặc database độc lập; tránh ghi đè dữ liệu production khi chưa xác nhận phạm vi.
5. Khởi động ứng dụng theo đúng thứ tự dependency và thực hiện recovery native nếu database yêu cầu.
6. Kiểm tra cấu trúc, số lượng bản ghi, checksum, transaction log và các ràng buộc nghiệp vụ.
7. Đo thời gian hoàn tất, so sánh với RTO và ghi nhận lượng dữ liệu mất so với thời điểm sự cố để đánh giá RPO.
8. Chỉ chuyển traffic hoặc thay thế dữ liệu chính sau khi có quyết định vận hành và xác nhận tính toàn vẹn.

Restore drill nên được thực hiện định kỳ trong môi trường cô lập. Bài kiểm tra cần đo thời gian thật, xác minh dữ liệu có thể đọc và kiểm tra ứng dụng hoạt động. Nếu chỉ kiểm tra snapshot có trạng thái Ready mà chưa từng restore, tổ chức vẫn chưa biết quy trình phục hồi có đáp ứng RTO hay không.

### Ví dụ kiểm tra một PVC sau restore

Sau khi tạo PVC từ snapshot, có thể mount vào Pod kiểm tra độc lập và đọc dữ liệu theo cách phù hợp với ứng dụng. Với database, dùng công cụ kiểm tra native và bản sao cô lập; không khởi động hai instance database cùng ghi lên một volume.

```bash
kubectl get pvc
kubectl describe pvc database-data-restore-test
kubectl get pods -o wide
kubectl get events --sort-by=.lastTimestamp
```

Các lệnh này xác nhận trạng thái Kubernetes cơ bản. Tính toàn vẹn dữ liệu cần được kiểm tra bằng công cụ của ứng dụng, checksum hoặc phép đối chiếu nghiệp vụ; `Bound` chỉ cho biết PVC đã bind với PV, không chứng minh dữ liệu bên trong đúng.

## 12. Quan sát và chẩn đoán storage

Khi ứng dụng chậm hoặc Pod không khởi chạy được do volume, hãy kiểm tra từ claim đến backend:

| Biểu hiện | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| PVC `Pending` | Không có StorageClass phù hợp, provisioner lỗi, quota hoặc topology không thỏa | PVC Events, StorageClass, CSI controller và quota backend |
| Pod `Pending` do volume | PVC chưa Bound, volume topology hoặc attach limit | Pod Events, PV node affinity, zone và CSI attach limit |
| `FailedMount` hoặc `FailedAttachVolume` | Driver, quyền, thiết bị hoặc backend gặp lỗi | Kubelet Events, CSI node/controller logs và trạng thái volume |
| Ứng dụng chậm khi I/O tăng | Latency, IOPS, throughput hoặc queueing chạm giới hạn | p95/p99 latency, IOPS, throughput, queue depth và backend metrics |
| Volume gần đầy | Dữ liệu, log, WAL hoặc snapshot tăng nhanh | Filesystem usage, inode, growth rate và retention |
| Resize PVC không hoàn tất | StorageClass/CSI/backend không hỗ trợ hoặc filesystem resize lỗi | PVC conditions, CSI events, filesystem và driver documentation |
| Snapshot chưa `readyToUse` | Snapshot controller, CSI snapshotter hoặc backend đang lỗi/chưa hoàn tất | VolumeSnapshot Events, controller logs và backend status |
| Restore thành công nhưng ứng dụng không dùng được | Backup không nhất quán, thiếu key/config hoặc recovery chưa hoàn tất | Database logs, application checks, schema và metadata |

Các lệnh kiểm tra cơ bản:

```bash
kubectl get storageclass
kubectl get pv,pvc -A
kubectl describe pvc <claim-name>
kubectl describe pod <pod-name>
kubectl get volumesnapshot -A
kubectl get events -A --sort-by=.lastTimestamp
```

Để điều tra sâu, cần quan sát metric từ CSI driver và backend storage. Kubernetes Events thường cho biết bước provision, attach hoặc mount thất bại, nhưng không nhất thiết giải thích đầy đủ latency hay tình trạng vật lý của thiết bị. Đối chiếu với dashboard của nhà cung cấp hoặc hệ thống lưu trữ.

## 13. Những hiểu lầm thường gặp

**PVC Bound có nghĩa storage đủ nhanh.** `Bound` chỉ cho biết claim đã gắn với PV. Hiệu năng phải được kiểm thử theo latency, IOPS, throughput và mẫu I/O thực tế.

**Dung lượng PVC là dung lượng backend còn trống.** PVC thể hiện dung lượng yêu cầu hoặc cấp cho volume. Backend có thể dùng thin provisioning, quota hoặc pool chung; cần theo dõi cả dung lượng ở lớp volume lẫn pool.

**Snapshot là backup hoàn chỉnh.** Snapshot có thể nằm cùng failure domain, thiếu tính nhất quán ứng dụng hoặc phụ thuộc key và backend ban đầu. Cần có backup độc lập và restore test.

**Replication ngăn được xóa nhầm.** Replication thường sao chép cả thay đổi sai hoặc dữ liệu bị mã hóa. Cần giữ điểm backup theo thời gian và có retention chống xóa.

**ReadWriteMany bảo đảm nhiều tiến trình ghi an toàn.** Access mode mô tả khả năng mount của volume, không giải quyết khóa file, transaction hay đồng bộ dữ liệu ở tầng ứng dụng.

**Tăng PVC luôn hoàn tất ngay.** Backend, CSI driver và filesystem có thể có bước resize hoặc giới hạn riêng. Phải kiểm tra trạng thái đến khi filesystem trong Pod thực sự nhìn thấy dung lượng mới.

**Backup thành công đồng nghĩa restore được.** Chỉ một lần phục hồi thực tế mới chứng minh được dữ liệu, key, metadata, công cụ và quy trình đủ để khôi phục dịch vụ.

## 14. Nguyên tắc vận hành storage đáng tin cậy

- **Đo theo workload:** dùng latency percentile, IOPS, throughput, queue depth và tỷ lệ read/write để chọn tier.
- **Lập kế hoạch capacity:** tính dữ liệu, overhead, retention, tốc độ tăng trưởng và headroom; cảnh báo trước khi volume đầy.
- **Kiểm tra toàn bộ chuỗi Kubernetes:** PVC, PV, StorageClass, CSI, topology, node và backend.
- **Bảo vệ dữ liệu theo rủi ro:** kết hợp snapshot, backup, replication và bản sao độc lập đúng mục tiêu.
- **Đặt RPO/RTO rõ ràng:** xác định mức mất dữ liệu và thời gian khôi phục chấp nhận được cho từng dịch vụ.
- **Kiểm thử restore:** đo thời gian, kiểm tra tính toàn vẹn và xác nhận ứng dụng hoạt động trong môi trường cô lập.
- **Bảo vệ backup:** mã hóa, quản lý key, quyền tối thiểu, retention và bản sao immutable/offsite khi phù hợp.
- **Theo dõi và diễn tập:** giám sát backup age, dung lượng, latency, lỗi CSI và thời gian restore; cập nhật quy trình sau mỗi lần diễn tập.

Storage đáng tin cậy cần đáp ứng cả tốc độ, dung lượng và khả năng phục hồi. Kubernetes cung cấp các đối tượng để yêu cầu và gắn volume, còn chất lượng thực tế phụ thuộc CSI driver, backend, cách ứng dụng phát I/O và quy trình bảo vệ dữ liệu. Khi đo đúng workload, dự báo tăng trưởng, đặt RPO/RTO và thường xuyên diễn tập restore, đội ngũ có thể biết dữ liệu có thể được phục hồi trong điều kiện đã cam kết.
