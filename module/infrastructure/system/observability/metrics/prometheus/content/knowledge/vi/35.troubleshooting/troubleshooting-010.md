# Ổ đĩa đầy, compaction chậm hoặc khởi động lại mất nhiều thời gian

## 1. Sự cố điển hình: Prometheus chậm, restart liên tục và dữ liệu có khoảng trống

Một cụm Prometheus thu thập 300.000 samples/giây từ exporters, Kubernetes service discovery và ứng dụng Java Spring Boot. Sau khi một phiên bản mới bổ sung label chứa request ID, số active series tăng nhanh. Dashboard Grafana báo chậm, hệ thống tạo cảnh báo ổ đĩa gần đầy, Prometheus log xuất hiện lỗi `no space left on device`. Người vận hành cho rằng chỉ cần chỉnh retention từ 15 ngày xuống 7 ngày rồi restart là đủ.

Nhưng các dấu hiệu thực tế phức tạp hơn:

- Local storage đã đầy: không còn chỗ ghi WAL, head chunks hoặc block mới.
- Một tiến trình **compaction** đang ghi block đích trong khi block nguồn vẫn còn trên disk, tạo peak space cao.
- Retention đã cấu hình nhưng các block chưa đủ điều kiện xóa, hoặc disk usage chủ yếu nằm ở WAL/head.
- Storage IOPS/latency bị giới hạn, làm compaction/WAL fsync chậm dù dung lượng vẫn còn.
- Series cardinality/churn tăng làm head memory, WAL và index phát triển nhanh.
- Pod restart lúc WAL lớn phải replay nhiều segment, khiến readiness kéo dài; vòng CrashLoopBackOff làm quá trình càng khó ổn định.
- Disk có bytes trống nhưng **inode hết** hoặc filesystem bị mount read-only do I/O error.
- PVC sử dụng không giống volume tưởng tượng; dung lượng đĩa node và dung lượng filesystem trong Pod không phải một.
- Backup/snapshot, log, file đã bị xóa nhưng vẫn mở hoặc một workload khác chiếm cùng filesystem.

Bài thuộc chương **Xử lý sự cố** của module **OBSERVABILITY_METRICS_PROMETHEUS**. Nó áp dụng xuyên suốt việc scrape/discovery/relabeling, PromQL, thiết kế nhãn, recording/alerting rules, TSDB, Grafana và hiệu năng/cardinality, nhưng tập trung trực tiếp vào **ổ đĩa đầy, compaction chậm hoặc khởi động lại mất nhiều thời gian**.

### Mục tiêu học tập

Sau bài, bạn có thể:

1. Giải thích đường đi sample: scrape → head/WAL → chunks → block → compaction → retention.
2. Phân biệt block, WAL, `chunks_head`, `wbl` và dữ liệu ngoài TSDB trong cùng filesystem.
3. Hiểu vì sao `storage.tsdb.retention.size` không phải giới hạn cứng chặn mọi disk usage.
4. Xác định sự cố do bytes, inode, I/O latency, throughput, CPU/memory, PVC hoặc corruption.
5. Dùng PromQL/self-metrics, Linux/Kubernetes và logs để xác định điểm nghẽn.
6. Ưu tiên **giữ bằng chứng, snapshot/backup và khôi phục headroom** trước khi thao tác phá hủy.
7. Diễn giải compaction throughput, failures, block retention và peak temporary space.
8. Theo dõi startup WAL replay, readiness, liveness và CrashLoopBackOff mà không xóa WAL phản xạ.
9. Định lượng ingestion/cardinality, retention/disk budget, thời gian hồi phục và RPO.
10. Phân biệt cách xử lý Prometheus server/Agent Mode, HA replicas và remote-write receivers.
11. Xây alert/dashboard có no-data handling và ngưỡng phù hợp workload.
12. Thực hiện runbook, bài lab và checklist nghiệm thu an toàn.

## 2. Sơ đồ lưu trữ TSDB và đường gây áp lực lên disk

~~~mermaid
flowchart TB
    X["Exporter / targets"] -->|"scrape samples"| H["TSDB Head<br/>active series / chunks"]
    H --> WAL["WAL / checkpoints<br/>durability + replay"]
    H --> MM["chunks_head<br/>memory-mapped head chunks"]
    H -->|"~2h head block cut"| B["Persisted TSDB block<br/>index + chunks + meta.json"]
    B --> C["Background compaction<br/>read source blocks + write new block"]
    C --> L["Larger immutable blocks"]
    L --> R["Retention cleanup<br/>delete eligible old blocks"]
    WAL --> START["Startup replay<br/>reconstruct head"]
    MM --> START
    I["Disk filesystem bytes / inodes<br/>IOPS + throughput + latency"] -.-> WAL
    I -.-> MM
    I -.-> B
    I -.-> C
    G["Grafana / PromQL"] --> Q["Query head + blocks"]
    Q --> H
    Q --> L
~~~

Đường trên mô tả **Prometheus server local TSDB**. Remote-write queue manager đọc WAL để gửi dữ liệu ra backend khác; remote receiver không phải bản sao đầy đủ, tự động và tức thì của local TSDB. **Agent Mode** có WAL/buffering với semantics retention khác server mode và không có đầy đủ local query/rules.

### 2.1. Cấu trúc thư mục TSDB

Ví dụ cấu trúc tổng quát (tên ULID và thành phần có thể khác theo phiên bản):

~~~text
/prometheus/
  wal/
    00000001
    00000002
    checkpoint.00000000/
  chunks_head/
    000001
    000002
  wbl/                          có thể tồn tại nếu OOO WAL được dùng
  01H...BLOCK_ULID/
    meta.json
    index
    chunks/
      000001
    tombstones
  01J...ANOTHER_BLOCK_ULID/
    meta.json
    index
    chunks/
      000001
~~~

Phân biệt:

| Thành phần | Chức năng | Điều cần tránh |
| --- | --- | --- |
| `wal/` | Ghi trước dữ liệu gần đây để có thể replay khi restart | **Không xóa** khi Prometheus đang chạy |
| `checkpoint.*` | Cắt gọn WAL records đã xử lý theo TSDB lifecycle | Không xóa để “giảm kích thước WAL” |
| `chunks_head/` | Chunks của head được memory-map lên disk | Không dọn bằng tay |
| `wbl/` | WAL phục vụ out-of-order processing nếu tính năng/phiên bản dùng | Không coi là log rác |
| `BLOCK_ULID/chunks/` | Mẫu đã nén trong block | Không xóa lẻ từng chunk |
| `BLOCK_ULID/index` | Tra cứu series/labels cho block | Không sửa hoặc truncate |
| `BLOCK_ULID/meta.json` | Khoảng thời gian/compaction level và metadata | Không dùng ULID timestamp thay nội dung meta để quyết định xóa |
| `tombstones` | Dấu xóa logical cho series data | Không có nghĩa bytes được giải phóng ngay |
| `queries.active`/locks/snapshots nếu có | Artifact phục vụ query/lock/backup | Kiểm tra owner và cơ chế trước khi thay đổi |

Thư mục ngoài `--storage.tsdb.path` cũng có thể chiếm dung lượng chung filesystem, như logs, container runtime cache, snapshots và file đã bị unlink nhưng process vẫn giữ descriptor.

### 2.2. WAL và durability

Prometheus lưu WAL thành các segment, tài liệu local storage mô tả segment khoảng **128 MiB** và giữ tối thiểu một số segments (thường ít nhất ba) để hỗ trợ head recovery. Dung lượng WAL không bằng số bytes nén trong blocks; WAL chứa raw samples/series records và có đặc tính write amplification khác.

WAL là **một phần cần thiết để phục hồi dữ liệu gần đây sau crash**. Xóa WAL có thể làm mất các samples chưa được ghi thành block, phá remote-write replay và kéo dài RPO. Không coi việc xóa wal như thao tác dọn cache.

### 2.3. Head, memory-mapped chunks và series cardinality

Một head series đang active thường có cấu trúc nhãn/index trong memory và chunks. Khi có nhiều active series/churn:

- Memory tăng theo series và label sets.
- WAL nhận nhiều series records và sample records.
- Chunks được ghi/mmap, tạo áp lực disk và page cache.
- Khi compact, index và chunks lớn có thể gây I/O và CPU cao.
- Sau restart, WAL replay phải khôi phục nhiều series/head state.

Một metric có label thay đổi theo mỗi request như `request_id` hoặc `order_id` có thể gây sức ép lớn dù sample rate tổng không tăng tương ứng.

### 2.4. Blocks là immutable và compaction có peak disk

Block đầu tiên thường đại diện khoảng **hai giờ** dữ liệu và sau đó được compaction thành blocks lớn hơn theo cơ chế leveled compaction. Compaction đọc block nguồn và ghi block đích mới, sau khi xác minh mới xử lý block nguồn. Vì vậy trong một khoảng ngắn, **cả nguồn lẫn đích cùng tồn tại**.

~~~text
Giả sử blocks nguồn tổng 30 GiB, block đích sau nén 26 GiB:

Trước compaction: 30 GiB
Đang ghi đích:    30 GiB + tới 26 GiB
Sau hoàn tất:     khoảng 26 GiB, nguồn được dọn theo lifecycle
~~~

Đây là ví dụ để hiểu **dung lượng tạm**, không phải công thức peak chính xác khi có nhiều block/compaction tasks, head/WAL và filesystem fragmentation. Không tính disk headroom chỉ bằng steady-state blocks.

### 2.5. Retention theo thời gian và dung lượng

Prometheus có hai loại chính:

- **Time retention:** giữ dữ liệu trong khoảng thời gian cấu hình, chỉ xóa block khi block **hoàn toàn hết hạn**.
- **Size retention:** áp giới hạn cho local TSDB dựa trên dung lượng; các **persistent blocks** là đơn vị có thể xóa để đạt hạn mức. WAL và memory-mapped head chunks được **tính trong phép tổng dung lượng** nhưng không phải đối tượng được xóa như block cũ để cưỡng chế hạn mức ngay lập tức.

Theo tài liệu chính thức, khi cả time và size retention được chỉ định, **điều kiện nào đạt trước** sẽ được áp dụng. Retention cleanup là tiến trình nền, không chạy tức thì tại giây phút vượt ngưỡng. Một bản Prometheus mới cũng có thể hỗ trợ retention fields trong chính `prometheus.yml` thay vì chỉ flags; phải xác minh release.

### 2.6. Vì sao retention.size không cứu chắc một đĩa sắp đầy?

1. WAL/chunks_head có kích thước nền, không thể xóa như các blocks cũ.
2. Compaction tạo block đích trước khi giải phóng block nguồn.
3. Retention theo block cần xóa **nguyên block**, không thể cắt một phần dữ liệu vừa qua ngưỡng.
4. Khi disk đã 100%, Prometheus có thể không đủ chỗ để tạo block/đánh dấu/ghi metadata để tiến hành cleanup.
5. Logs/snapshots/sidecar/OS file chiếm chung filesystem ngoài TSDB retention.
6. Size retention có thể chưa kích hoạt, do configuration chưa load hoặc version khác.

**Bài học:** luôn dành khoảng trống cho WAL peak, chunks_head peak, compaction peak và vận hành OS; không thiết lập size retention bằng 100% PVC capacity.

## 3. Nhận diện đúng triệu chứng và ưu tiên xử lý

### 3.1. Ba tình huống trong đề bài

| Triệu chứng | Khả năng chủ đạo | Tín hiệu đầu tiên |
| --- | --- | --- |
| **Ổ đĩa đầy** | Disk bytes hoặc inodes, block compaction peak, head/WAL growth | `df -h`/`df -i`, PVC capacity, `no space left on device` |
| **Compaction chậm** | I/O throughput/latency, CPU/memory, quá nhiều blocks/series | TSDB compaction duration/failures, iowait, disk latency |
| **Khởi động lâu** | Replay WAL/checkpoints/mmap head, slow disk, lock/corruption hoặc OOM | Log `Replaying WAL`, số segments/elapsed, readiness/events |

Ba tình huống liên quan nhau nhưng **không phải một lỗi duy nhất**. Restart để chữa compaction chậm có thể làm startup lâu vì WAL càng lớn; xóa WAL để khởi động nhanh có thể phá dữ liệu mà đơn vị vận hành cần bảo toàn.

### 3.2. Phân biệt capacity, performance và lỗi dữ liệu

- **ENOSPC**: filesystem trả `no space left on device` khi tạo/ghi file; kiểm tra cả bytes lẫn inodes.
- **EIO**: I/O errors do filesystem/volume backend; restart lặp lại có thể không giúp.
- **EROFS**: filesystem bị mount read-only; có thể là hậu quả lỗi storage/permission.
- **ENOMEM/OOMKilled**: thiếu memory khi replay hoặc compact; logs và Kubernetes events phản ánh khác disk full.
- **Permission denied**: UID/GID/fsGroup/mount ownership, không liên quan retention.
- **Corruption**: WAL/block checksum/index lỗi; cần bảo toàn bản sao và phục hồi đúng quy trình.

Không đổi retention hoặc chỉnh scrape interval khi nguyên nhân là PV bị detachment hay volume filesystem read-only.

### 3.3. Mức độ ưu tiên

1. **Bảo toàn dữ liệu:** không xóa `wal/`, `chunks_head/` hoặc block ULID bất kỳ để tạo chỗ trống.
2. **Bảo toàn chứng cứ:** giữ logs, trạng thái PVC, phiên bản, startup/compaction timeline, dung lượng và backup state.
3. **Chặn hậu quả:** đảm bảo có monitor độc lập và HA replica/remote backend nếu có; cân nhắc chuyển query traffic.
4. **Khôi phục khoảng trống hoặc I/O headroom bằng biện pháp ít phá hủy nhất:** mở rộng volume đúng quy trình, xử lý storage backend hoặc giảm chi phí ingress sau đánh giá.
5. **Sửa nguyên nhân:** cardinality/churn, retention budget, IOPS quotas, quá nhiều rule queries hoặc filesystem không phù hợp.
6. **Xác nhận phục hồi:** target UP, TSDB writes/compaction khỏe, query đúng dữ liệu và không phát sinh lỗi sau một chu kỳ compaction/restart.

### 3.4. Ghi lại phạm vi trước khi thay đổi

~~~text
Incident ID, UTC start/end:
Cluster, namespace, Prometheus CR/StatefulSet/Pod:
Prometheus version/build; server vs Agent Mode:
Node / Availability Zone / StorageClass / PVC / PV:
storage.tsdb.path and mount point:
PVC requested / actual capacity, used, available, inodes:
Current time/size/percentage retention config:
Ingested samples/s and active series:
WAL/chunks_head/blocks sizes and block count:
Compaction latest success/failure, duration:
WAL replay progress and startup elapsed:
CPU/memory, iowait, disk latency/throughput:
Remote_write status and HA replica state:
Last known good backup/snapshot and RPO:
Change owner / rollback / approval:
~~~

Không đưa credentials, OAuth tokens, Kubernetes Secret data hay toàn bộ label sets chứa PII vào incident artifacts. Khi đang trong sự cố cần ghi **factual timeline** thay vì phỏng đoán “Prometheus mất dữ liệu rồi”.

## 4. Thu thập bằng chứng: filesystem, TSDB và Kubernetes

### 4.1. Xác định đúng filesystem của data path

Đừng chạy `df -h /` rồi khẳng định PVC Prometheus đầy. Prometheus có thể mount `--storage.tsdb.path=/prometheus` trên filesystem khác root. Dùng lệnh **chỉ đọc** ở Pod/host được phép:

~~~bash
df -hT /prometheus
df -i /prometheus
findmnt -T /prometheus
stat -f -c 'block_size=%S blocks=%b avail=%a free_inodes=%d' \
  /prometheus
~~~

Nếu data path khác, thay đúng path đã xác nhận từ Prometheus Pod arguments. `df -hT` cho capacity/available và filesystem type; `df -i` kiểm tra inodes; `findmnt` xác định source device/mountpoint. Nhìn `Avail` (khả dụng với process) thay vì chỉ `Size-Used`, bởi một số filesystem có reserved space.

### 4.2. Phân loại dung lượng theo thư mục

Khi disk không đang quá tải nghiêm trọng, có thể đọc:

~~~bash
du -shx /prometheus/wal /prometheus/chunks_head \
  /prometheus/wbl 2>/dev/null

du -shx /prometheus
~~~

`wbl` có thể không tồn tại; `du -x` giữ thao tác trên một filesystem theo bản `du` GNU/Linux thông dụng. Quét hàng triệu files có thể tạo I/O; không chạy mỗi 15 giây trong cron trên production.

Liệt kê tên các thư mục cấp đầu:

~~~bash
find /prometheus -mindepth 1 -maxdepth 1 \
  -type d -printf '%f\n'
~~~

Tên ULID không phải lệnh “xóa block cũ” hợp lệ. Quyết định lifecycle phải dựa trên `meta.json`, block retention và TSDB ownership; **không xóa directory theo tuổi filesystem timestamp**.

### 4.3. Khi `du` và `df` khác xa

Một file bị xóa khỏi directory tree vẫn có thể chiếm blocks nếu process giữ file descriptor mở:

~~~text
du không còn đếm file vừa bị unlink
df vẫn đếm blocks cho tới khi file descriptor được đóng
~~~

Admin có thể xem `lsof +L1` trong host/mount namespace phù hợp để tìm deleted-but-open files, nhưng lệnh có thể tốn tài nguyên và cần quyền. Không restart Prometheus chỉ để giải phóng một file chưa xác định rõ vì restart có thể gây WAL replay dài và ảnh hưởng RPO.

Các nguyên nhân khác: filesystem snapshots, reserved blocks, container overlayfs, storage backend thin provisioning, logs, backup artifacts hoặc inode exhaustion. Chỉ xử lý files ngoài TSDB khi owner xác nhận an toàn.

### 4.4. CPU, I/O và network storage

Disk còn bytes trống vẫn có thể làm compaction/WAL fsync chậm do IOPS/throughput quotas, credit depletion, iowait, CPU throttling, Go heap/GC, page-cache contention, CSI/network latency hoặc backup chạy đồng thời.

Các node-exporter metrics ví dụ:

~~~promql
rate(node_disk_read_bytes_total[5m])
~~~

~~~promql
rate(node_disk_written_bytes_total[5m])
~~~

~~~promql
rate(node_disk_io_time_seconds_total[5m])
~~~

~~~promql
rate(node_disk_io_time_weighted_seconds_total[5m])
~~~

Lọc đúng device/instance; device node-exporter chưa chắc map trực tiếp với CSI volume. `node_disk_io_time_seconds_total` là mức thời gian thiết bị bận theo kernel metrics, không thay thế vendor IOPS/latency/throughput metrics cho network-attached storage.

### 4.5. Kubernetes PVC và StorageClass

Các lệnh read-only, tên là ví dụ:

~~~bash
kubectl -n monitoring get pods -o wide
kubectl -n monitoring get pvc -o wide
kubectl -n monitoring describe pvc prometheus-data
kubectl -n monitoring describe pod prometheus-k8s-0
kubectl -n monitoring get events --sort-by=.lastTimestamp
kubectl -n monitoring get prometheus -o yaml
~~~

Kiểm tra:

1. PVC Bound đúng PV, StorageClass, node/AZ và filesystem.
2. Requested storage vs `status.capacity.storage`, và `df` bên trong Pod đã thay đổi chưa.
3. StorageClass có `allowVolumeExpansion` và CSI driver hỗ trợ online/offline expand không.
4. Pod có lỗi volume attach/mount/resize hoặc node disk pressure/eviction không.
5. Restarts do OOMKilled, probe failure, process ENOSPC hay CSI error.
6. Prometheus server mode có data volume riêng mỗi replica hay hai instances vô tình dùng cùng thư mục.

Với kubelet volume metrics (nếu CSI/kubelet hỗ trợ):

~~~promql
kubelet_volume_stats_capacity_bytes
~~~

~~~promql
kubelet_volume_stats_available_bytes
~~~

~~~promql
kubelet_volume_stats_inodes_free
~~~

Series có thể vắng ở một số CSI drivers. Đừng biến metric không tồn tại thành “0 bytes còn lại”; đo `df` từ đúng mount và vendor metrics.

### 4.6. Volume expansion và giới hạn an toàn

Kubernetes cho phép tăng PVC nếu StorageClass/driver hỗ trợ expansion. Resize có thể hoàn thành ở control plane nhưng filesystem chỉ tăng sau online expansion hoặc Pod startup theo driver/filesystem; phải xác nhận:

~~~text
PVC spec capacity mới
    -> PVC status capacity mới
    -> CSI expansion xong
    -> filesystem trong Pod df báo mới
    -> TSDB tiếp tục append/compact ổn định
~~~

Không giả định `kubectl patch pvc` success đồng nghĩa usable bytes đã có. PVC không được shrink bằng cách sửa request xuống nhỏ hơn. Thay StorageClass/volume offline có thể cần backup/restore và change window. Khi nguy cấp ưu tiên thiết kế tăng dung lượng có giám sát hơn thao tác xóa WAL.

## 5. Prometheus self-metrics giúp phát hiện nguồn gốc

### 5.1. Giám sát Prometheus bằng hệ thống ngoài failure domain

Một Prometheus đang restart/không ready **không thể tự đánh giá alert về chính nó**. Cần independent monitor scrape `/metrics`, kubelet/PVC/node metrics và gửi alerts tới đường notification không phụ thuộc Prometheus đang gặp sự cố.

Tách ba nguồn bằng chứng:

- **Prometheus self-metrics:** head, WAL, compaction, ingest, process.
- **Node/PVC metrics:** bytes/inodes, IOPS/latency, filesystem health.
- **Kubernetes/events/logs:** Pod startup, restart count, OOMKilled, mount errors, probe failures.

Khi một nguồn biến mất, phải giữ trạng thái **Unknown/No data**, không tự zero-fill.

### 5.2. Những self-metrics cần biết

Các tên sau đã có trong mã nguồn Prometheus ở các phiên bản gần đây nhưng phải xác minh build thực qua `/metrics`; một số series chỉ xuất khi dùng TSDB server mode/tính năng tương ứng.

| Metric | Ý nghĩa vận hành |
| --- | --- |
| `prometheus_tsdb_head_series` | Số series hiện có trong head |
| `prometheus_tsdb_head_series_created_total` | Số series được tạo, đo churn |
| `prometheus_tsdb_head_series_removed_total` | Số series rời head |
| `prometheus_tsdb_head_chunks` | Số head chunks |
| `prometheus_tsdb_head_chunks_storage_size_bytes` | Bytes trong `chunks_head` |
| `prometheus_tsdb_head_samples_appended_total{type=...}` | Ingestion samples theo loại |
| `prometheus_tsdb_compactions_total` | Số compaction được thực hiện (không phải tổng thành công tuyệt đối) |
| `prometheus_tsdb_compactions_failed_total` | Số compactions thất bại |
| `prometheus_tsdb_compaction_duration_seconds_bucket` | Histogram thời gian compaction |
| `prometheus_tsdb_compaction_populating_block` | 1 khi đang ghi block trong compaction |
| `prometheus_tsdb_reloads_failures_total` | Lỗi reload block metadata/disk |
| `prometheus_tsdb_wal_corruptions_total` | Corruptions phát hiện ở WAL |
| `prometheus_tsdb_mmap_chunk_corruptions_total` | Lỗi m-mapped chunks |
| `prometheus_tsdb_data_replay_duration_seconds` | Thời gian replay dữ liệu disk ở startup gần nhất |
| `prometheus_tsdb_checkpoint_creations_failed_total` | Lỗi tạo WAL checkpoint |
| `prometheus_tsdb_checkpoint_deletions_failed_total` | Lỗi dọn checkpoints |
| `prometheus_tsdb_head_truncations_failed_total` | Lỗi truncate head |
| `prometheus_tsdb_time_retentions_total` | Blocks được xóa bởi time retention |
| `prometheus_tsdb_size_retentions_total` | Blocks được xóa bởi size retention |
| `prometheus_tsdb_blocks_loaded` | Blocks load vào TSDB, tùy version |
| `prometheus_config_last_reload_successful` | Lần reload Prometheus config gần nhất |
| `process_resident_memory_bytes` | RSS của process |
| `process_cpu_seconds_total` | CPU usage tích lũy |
| `go_goroutines` | Go goroutine count |

**Chú ý:** một metric vắng mặt không có nghĩa giá trị = 0. Trên Agent Mode nhiều server TSDB metrics không tồn tại. Trước khi dùng trong production alerts, xem release/changelog và kiểm tra output thực.

### 5.3. Ingestion, series churn và áp lực head

~~~promql
sum by(instance,type) (
  rate(prometheus_tsdb_head_samples_appended_total[5m])
)
~~~

~~~promql
prometheus_tsdb_head_series
~~~

~~~promql
rate(prometheus_tsdb_head_series_created_total[5m])
~~~

~~~promql
rate(prometheus_tsdb_head_series_removed_total[5m])
~~~

Ý nghĩa:

- Sample ingest tăng mà series ổn định: nhiều writes, WAL/disk throughput tăng.
- Series count tăng mạnh: head memory và index cardinality tăng.
- Series created/s rất cao nhưng head series không tăng tương ứng: churn — vẫn tốn CPU/WAL/index.
- Kết hợp scrape metrics và target cardinality để xác định job/namespace/metric family gây ra thay đổi.

Không dùng một lần `count({__name__=~".+"})` trên toàn TSDB khi đang nghẽn để tìm cardinality; query rộng có thể làm I/O/CPU thêm xấu. Chạy analysis có kiểm soát ở snapshot hoặc dùng stats API/recorded metrics.

### 5.4. Compaction rate và duration

~~~promql
increase(prometheus_tsdb_compactions_failed_total[3h])
~~~

~~~promql
increase(prometheus_tsdb_compactions_total[3h])
~~~

~~~promql
prometheus_tsdb_compaction_populating_block
~~~

Với classic histogram metrics:

~~~promql
histogram_quantile(
  0.95,
  sum by(instance,le) (
    rate(prometheus_tsdb_compaction_duration_seconds_bucket[6h])
  )
)
~~~

Compaction không phải sự kiện liên tục. Nếu số compaction trong 6 giờ quá ít, p95 có thể nhiễu/không đủ data; so histogram count, log duration từng job, block size, IO latency. Không cộng A/B replicas rồi xem như một compactor.

### 5.5. WAL replay và corruption

~~~promql
prometheus_tsdb_data_replay_duration_seconds
~~~

~~~promql
increase(prometheus_tsdb_wal_corruptions_total[1d])
~~~

~~~promql
increase(prometheus_tsdb_mmap_chunk_corruptions_total[1d])
~~~

`data_replay_duration_seconds` là **thời gian replay ở lần startup**, không phải gauge tiến độ replay live theo từng giây. Khi Prometheus chưa start xong để expose self-metrics, phải dựa vào logs, Pod events và monitor từ ngoài. Sau restart thành công, so giá trị startup duration với baseline cùng data volume/version.

Corruption counters zero **không chứng minh** mọi files khỏe: Prometheus có thể chưa đến đoạn đọc lỗi hoặc chưa expose metrics khi đang crash.

### 5.6. CPU, RSS, GC và file system

~~~promql
rate(process_cpu_seconds_total{job="prometheus-self"}[5m])
~~~

~~~promql
process_resident_memory_bytes{job="prometheus-self"}
~~~

~~~promql
go_goroutines{job="prometheus-self"}
~~~

Không chỉ xem host memory. Nếu Kubernetes Pod có memory limit thấp, RSS/cache/Go heap có thể dẫn tới OOMKilled dù node còn RAM. Tìm `container_memory_working_set_bytes`, CPU throttling và Kubernetes termination reason, nếu các metrics tồn tại trong cluster.

### 5.7. Sample ingest khác remote write throughput

Một Prometheus có thể vẫn scrape và append local trong khi remote_write thất bại. Bởi vậy khi disk/WAL quá lớn hãy đối chiếu:

~~~promql
prometheus_remote_storage_samples_pending
~~~

~~~promql
rate(prometheus_remote_storage_samples_failed_total[5m])
~~~

~~~promql
clamp_min(
  prometheus_remote_storage_queue_highest_timestamp_seconds
-
  prometheus_remote_storage_queue_highest_sent_timestamp_seconds,
  0
)
~~~

`samples_pending` chỉ là pending trong shard queues RAM; WAL watcher có thể còn nhiều backlog hơn. Remote outage không nhất thiết là nguyên nhân chính khiến server TSDB block compaction chậm, nhưng có thể tạo áp lực WAL/resource và RPO rủi ro. Không xóa WAL để sửa remote backlog.

## 6. Vì sao compaction chậm hoặc thất bại?

### 6.1. Compaction tiêu thụ những tài nguyên nào?

Prometheus compaction có thể đọc chunks/index từ source blocks, re-encode chunks/postings, xử lý tombstones, ghi index/chunks/metadata vào block mới và chỉ sau đó giải phóng blocks nguồn theo lifecycle. Điều này đòi hỏi:

- **Disk read throughput**, nhất là index/chunks.
- **Disk write throughput và IOPS** cho block đích.
- **CPU** mã hóa và xử lý series/index/postings.
- **Memory/page cache** để đọc/ghi nhiều chunks.
- **Temporary disk headroom** do source và target cùng tồn tại.
- **Filesystem semantics đáng tin cậy** cho rename/sync/metadata.

Một block rất lớn chứa hàng triệu series có thể compact chậm dù số sample/giây hiện tại đã giảm.

### 6.2. Chạy lâu không có nghĩa lỗi

Phân biệt:

- **Lâu nhưng tiến triển:** IO/read/write đang hoạt động, block đích được tạo, lỗi mới không tăng. Cần theo dõi thời gian, headroom và SLA.
- **Thất bại:** `compactions_failed_total` tăng và logs có ENOSPC, EIO, permission, checksum/index corruption hoặc config issue.
- **Đứng không tiến triển:** process còn nhưng CPU/I/O gần 0 và không có log progress trong thời gian dài; có thể chờ lock, cgroup throttle, blocked I/O, page cache pressure hoặc deadlock.

Cần lưu logs và timestamp trước khi restart. Restart giữa compaction có thể khiến phiên sau phải xử lý lại, mất headroom và kéo dài recovery.

### 6.3. Resource contention với PromQL/Grafana/rules

Một dashboard Grafana range 30 ngày, wildcard regex rộng, histogram quantile nặng hay nhiều recording rules có thể cạnh tranh CPU/I/O với compaction. Khi điều tra:

1. Xem queries đang chạy, các panel/alert rules thay đổi gần đây.
2. So `prometheus_engine_query_duration_seconds`, query CPU/timeout với compaction duration.
3. Xem Kubernetes CPU limits/throttling và node disk iowait.
4. Kiểm tra backup/snapshot/indexer/antivirus đang chạy cùng giờ.
5. Tối ưu query/rules hoặc giảm concurrency trong change window có rollback.
6. Không tắt compaction dài hạn để “đỡ I/O”, vì blocks/WAL/head có thể tích tụ.

### 6.4. Tombstones và xóa series không giải phóng dung lượng tức thì

Prometheus Admin API `delete_series` đánh dấu logical deletion trong time range. Dữ liệu vẫn còn trong blocks cho đến khi được compact/clean; `clean_tombstones` có chi phí I/O và cần quyền admin. Khi disk đang đầy, chạy delete/clean có thể khiến hệ thống **cần thêm temporary space** thay vì cứu nguy ngay.

**Không bật `--web.enable-admin-api` chỉ để xóa series production trong panic.** Nếu dữ liệu nhạy cảm buộc phải purge, dùng quy trình pháp lý/bảo mật có snapshots, scope cụ thể, dự báo space và kế hoạch rollback theo quyền.

### 6.5. Too many blocks hoặc overlapping blocks

Compaction failures/reloads có thể xảy ra với blocks không nhất quán, overlaps hoặc corrupt metadata. Không xóa block ULID ngẫu nhiên. Thay vào đó:

- Ghi tên ULID trong error logs và range thời gian.
- Kiểm tra metadata của block (trên snapshot/copy nếu cần).
- So backup hoặc object storage shipped blocks.
- Dùng các lệnh `promtool tsdb list/analyze` có hỗ trợ trên version để xem blocks offline.
- Khôi phục từ backup tốt, hoặc kích hoạt quy trình repair có kiểm soát.

### 6.6. Filesystem không phù hợp cho local TSDB

Theo hướng dẫn Prometheus, NFS và nhiều network POSIX-unsafe filesystems **không được hỗ trợ** cho local TSDB vì nguy cơ corruption. Mỗi Prometheus HA replica nên có storage local/PVC riêng, không chia sẻ writable TSDB directory. Nếu cần storage phân tán lâu dài, dùng remote storage có thiết kế ingest/query/HA riêng, không đặt cùng TSDB block dir lên shared NFS để “mở rộng”.

### 6.7. Dấu hiệu compaction vừa gây disk full

Timeline cần kiểm tra:

~~~text
T0: block compaction bắt đầu
T1: disk used tăng nhanh khi block đích được tạo
T2: fs avail gần 0, Prometheus log ENOSPC
T3: compaction failed / WAL write failed
T4: appends/rules/targets và readiness xấu đi
~~~

Đây là **một giả thuyết**, không phải kết luận mặc định. Nếu disk usage tăng trước T0 và series churn đột biến, nguyên nhân ban đầu có thể là ingestion; compaction chỉ là sự kiện cuối khiến space vượt ngưỡng.

## 7. Khởi động lại lâu: phân rã startup và WAL replay

### 7.1. Tại sao Prometheus không ready ngay khi process đã chạy?

Với server local TSDB, startup có thể gồm:

~~~mermaid
flowchart TD
    B["Start process / load flags"] --> L["Acquire TSDB lock / filesystem checks"]
    L --> M["Load persistent block metadata"]
    M --> MM["Replay on-disk m-mapped head chunks"]
    MM --> CP["Read latest WAL checkpoint"]
    CP --> W["Replay WAL segments / reconstruct head"]
    W --> DB["TSDB started"]
    DB --> C["Load configuration, SD, rules"]
    C --> R["Ready for queries and scrapes"]
    R --> RR["Remote queues / rule groups stabilize"]
~~~

Đường thực tế có thể khác theo version và runtime. **Có process, có TCP port không đồng nghĩa hoàn thành TSDB replay**; readiness probe và synthetic query mới cho biết đã phục vụ dữ liệu theo kỳ vọng.

### 7.2. Các log mốc phổ biến

Trong những phiên bản Prometheus gần đây, logs có thể xuất hiện:

~~~text
Replaying on-disk memory mappable chunks if any
On-disk memory mappable chunks replay completed
Replaying WAL, this may take a while
WAL checkpoint loaded
WAL segment loaded  segment=... maxSegment=...
WAL replay completed  ... total_replay_duration=...
TSDB started
Completed loading of configuration file
Server is ready to receive web requests.
~~~

Hãy ghi UTC timestamp và elapsed của mỗi phase; tên fields/log format khác nhau theo phiên bản. Nếu lặp `WAL segment loaded` và số segment tăng tiến, có thể startup đang **làm công việc hợp lệ nhưng chậm**. Nếu log đứng ở một segment trong thời gian bất thường, so disk I/O/errors và memory.

### 7.3. WAL lớn không chỉ vì nhiều samples

Replay cost phụ thuộc:

- Số WAL segments và checkpoints cần đọc.
- Số series records/cardinality, không chỉ sample count.
- Label sizes/series churn và native histogram/exemplar payloads.
- Out-of-order data, WBL/OOO chunks (nếu sử dụng).
- CPU, decompression cost, memory allocation, garbage collection.
- Disk read latency/bandwidth và filesystem health.
- Mất cache sau restart/node reschedule sang storage chậm hơn.
- Có memory snapshot-on-shutdown/feature settings đặc thù không; không tự bật/tắt khi chưa đọc version docs.

Hai Prometheus cùng giữ 2 giờ WAL nhưng khác series churn có thể có thời gian replay rất khác nhau.

### 7.4. Startup duration là một ngân sách có thể đo

Giả sử một Pod có:

~~~text
Startup container init/attach volume: 35 giây
TSDB block scan:                 15 giây
Mmap chunks replay:              70 giây
WAL checkpoint + segments:      300 giây
Load config/discovery/rules:      20 giây

Tổng (mô hình):                 440 giây = 7 phút 20 giây
~~~

Nếu liveness probe chỉ cho **60 giây** trước khi kill, Pod có thể không bao giờ hoàn thành dù storage không corrupt. Dùng `startupProbe` ở Kubernetes khi cần bảo vệ startup chậm hợp lệ, với `failureThreshold × periodSeconds` đủ cho WAL replay baseline cộng safety margin; readiness vẫn giữ false cho tới khi phục vụ được.

Không kéo startupProbe lên vô hạn để che một process thực sự treo hoặc corruption. Cần độc lập monitor thời gian startup và tiến triển.

### 7.5. Phân biệt ba kiểu restart loop

| Dấu hiệu | Giả thuyết | Hành động |
| --- | --- | --- |
| Pod Running rồi bị kill sau mốc probe cố định | Liveness quá gắt, thiếu startupProbe | Điều chỉnh probes có cơ sở, xem logs replay |
| Pod OOMKilled ở giữa WAL replay | Head cardinality/churn vượt memory limit | Giải quyết RAM/series load, sizing, canary |
| Process exit có `corrupt WAL/index/checksum` | TSDB storage corruption | Backup/snapshot/restore plan, không xóa bừa |
| Process exit có `no space left on device` | ENOSPC trong replay/write | Khôi phục headroom, không cứ restart |
| Pod Pending/ContainerCreating, mount error | CSI/PVC attach/resize/permission | Storage/K8s path trước TSDB |
| Process Running, không có log progression và I/O stuck | Kernel/volume stall | Storage backend/root cause |
| Query HTTP trả 503 khi replay còn chạy | Readiness chưa đạt | Đợi có tiến triển, đừng đưa query traffic vào |

### 7.6. Khi nào phải nghi corruption?

Những cụm từ đáng chú ý: `unexpected EOF`, `invalid checksum`, `corruption in segment`, `invalid record type`, `block index`, `failed to read checkpoint`. Một số message có thể xuất hiện khi Prometheus đã tự repair một phần WAL; phải đọc **log đầy đủ và exit status** để biết thực sự có data loss hay không.

Cần phân biệt transient I/O/permission với corruption thật. Không vì đọc log `Replaying WAL` lâu mà quyết định xóa `wal/`; hành động đó làm mất khả năng phục hồi head samples gần nhất.

### 7.7. Sau khi Ready, vẫn cần chờ nghiệp vụ hồi phục

- Target service discovery có thể cần thêm vòng reconcile/scrape.
- Recording/alerting rules chỉ có output sau evaluations.
- Remote-write queues có thể đang catch-up WAL, có backlog và high sent timestamp trễ.
- Grafana queries vẫn có thể chậm do OS page cache lạnh.
- Alertmanager có thể nhận notification trễ hoặc HA dedup thay đổi.

**Ready** chứng minh process có thể phục vụ request, không chứng minh remote-write đã drain backlog hoặc mọi alert/routes hoạt động.

## 8. Nguồn áp lực dài hạn: cardinality, sample rate, retention và storage

### 8.1. Cardinality gây bùng nổ head/index

Ví dụ metric nguy hiểm:

~~~text
http_requests_total{
  method="GET",
  route="/orders/12345678",
  user_id="987654321",
  trace_id="f90e..."
}
~~~

Nhãn route/user/trace thay theo request tạo **một time series mới cho mỗi tổ hợp**. Khi số series tăng, TSDB head memory, WAL series records, chunks/index và compaction cost cùng tăng.

Đúng hơn, ứng dụng dùng bounded labels:

~~~text
http_requests_total{
  method="GET",
  route="/orders/{id}",
  status_class="2xx"
}
~~~

Giữ request/user IDs trong traces/logs, không đưa vào metric labels. Nếu đã phát sinh nhiều series trong TSDB, sửa instrumentation sẽ **chặn series mới**, còn dữ liệu cũ vẫn bị giữ theo retention/compaction; disk không giảm tức thì.

### 8.2. Scrape density và sample ingestion

Một Prometheus scrape 50.000 series mỗi 15 giây có ingest rate lý tưởng khoảng:

~~~text
50.000 / 15 ≈ 3.333 samples/s
~~~

Nếu tăng số targets gấp bốn hoặc một exporter thêm 500 metrics mới cho mỗi Pod, sample rate tăng tương ứng. Tuy nhiên không đồng nhất `scrape_samples_scraped` với appended samples nếu có metric relabeling, scrape errors, native histograms/exemplars hoặc duplicate samples.

Chẩn đoán:

~~~promql
sum by(job) (
  scrape_samples_scraped
)
~~~

~~~promql
sum by(job) (
  scrape_samples_post_metric_relabeling
)
~~~

~~~promql
topk(
  10,
  sum by(job) (scrape_samples_post_metric_relabeling)
)
~~~

Các metric này phản ánh last scrape samples/targets; áp theo label `job` thực và giảm query cost khi hệ thống đang chịu áp lực. Không query toàn bộ metrics wildcard để “đếm” trong incident.

### 8.3. Recording rules có thể tạo thêm series

Một rule kiểu:

~~~promql
sum by(service,route,customer_id) (
  rate(http_requests_total[5m])
)
~~~

giữ lại label `customer_id` high cardinality, tạo recording time series mới, tăng local TSDB load. Thay bằng bounded label sets:

~~~promql
sum by(service,route) (
  rate(http_requests_total[5m])
)
~~~

Chỉ loại `customer_id` khi không làm sai yêu cầu phân tích/tenant authorization; nên sửa nguồn instrumentation để giảm local TSDB cardinality. `write_relabel_configs` chỉ lọc đường **remote_write**, không tự giảm số series đã lưu local.

### 8.4. Retention không phải cách thay thế data architecture

Nếu tổ chức muốn 1 năm metrics cho báo cáo nhưng Prometheus local PVC chỉ đủ 14 ngày:

- Local Prometheus giữ hot data theo budget, đảm bảo WAL/compaction headroom.
- Remote storage như Thanos/Mimir/VictoriaMetrics hoặc backend được phê duyệt đảm nhiệm long-term storage; cần kiểm tra ingestion/query SLO, tenant/auth và HA dedup.
- Chạy song song rules/query ở đúng tầng, không giả định remote query có instant consistency.
- Khi giảm local retention, lịch sử ở remote **chỉ còn nếu đã được gửi/upload thành công**; không tự có bản backup từ việc bật remote_write.

### 8.5. Nhiều replicas và duplicated cost

Prometheus HA A/B cùng scrape thường cần **hai bộ disk/PVC và memory**, không share TSDB directory. Nếu Sharding có hai shards × hai replicas, có bốn storage footprints; budget disk phải tính per shard/replica và planned failover.

Một replica healthy che một replica disk full trong Grafana HA-dedup, nhưng redundancy đã giảm. Monitor disk, WAL, restart count, compaction của từng `instance` và PVC, không chỉ aggregate `sum by(cluster)`.

## 9. Runbook A — Ổ đĩa sắp hoặc đã đầy

### 9.1. Nhánh A1: sắp đầy nhưng Prometheus còn ghi được

Thực hiện theo thứ tự ít rủi ro:

1. **Chặn thao tác phá hủy:** không xóa `wal/`, `chunks_head/`, checkpoint hoặc random ULID blocks.
2. **Đo đúng volume:** `df -hT /prometheus`, `df -i`, PVC, StorageClass và mounts.
3. **Ghi mức độ:** bytes used/avail, inodes, tốc độ tăng trong 1h/24h, TSDB active series và samples/s.
4. **Phân vùng nguyên nhân:** WAL/head vs persisted blocks vs logs/snapshots/backups ngoài TSDB.
5. **Kiểm tra retention:** phiên bản Prometheus, time/size config thực, đã reload/chưa, block age và mức buffer.
6. **Ưu tiên tăng dung lượng/storage IOPS** theo policy, với dự báo compaction peak.
7. **Giảm áp lực đầu vào có chủ đích:** sửa cardinality regression/label, giảm optional scrape targets hoặc tăng interval nếu business SLO cho phép.
8. **Nếu chỉnh retention**, cần hiểu nó chỉ xóa eligible persisted blocks và có thể không tạo chỗ trống ngay.
9. **Theo dõi ít nhất một chu kỳ TSDB/block/compaction liên quan** để xác minh headroom ổn định.
10. **Ghi change/rollback** và xác minh không gây mất targets/rules quan trọng.

Đừng giảm scrape interval hoặc drop metric bắt buộc mà không đánh giá SLO. Khi disk 98% và compaction cần thêm 15–20% buffer, chỉ “giảm retention 1 ngày” có thể không cứu được block đích đang ghi.

### 9.2. Nhánh A2: disk đã báo ENOSPC

Mục tiêu đầu tiên là **khôi phục bytes/inodes đủ để TSDB ghi lại một cách an toàn**:

~~~text
ENOSPC nhận diện ở log/df
  -> phân biệt filesystem bytes vs inode
  -> xác định đúng PVC và source filesystem
  -> đánh giá backup/RPO/HA available
  -> chọn non-destructive expansion hoặc dọn files ngoài TSDB được xác nhận
  -> kiểm tra filesystem mới đã có available space thật
  -> theo dõi Prometheus append/WAL/compaction hồi phục
  -> đối soát data gaps
~~~

Các hành động ưu tiên:

- **Tăng PVC/volume** khi driver và change window cho phép; xác minh resized filesystem trong Pod.
- Dọn **log/tmp/backup/snapshot không thuộc TSDB** sau khi owner xác nhận và không còn được process sử dụng.
- Thay đổi storage backend quota/IOPS nếu vấn đề ở volume constraints, không phải số bytes TSDB.
- Đưa query traffic sang HA replica khỏe để giảm áp lực CPU/I/O, nhưng không share writable data.
- Nếu phải giảm ingestion, chỉnh **source metric cardinality hoặc noncritical jobs** theo dựa trên SLO và có rollback.

**Không khuyến nghị:** xóa WAL, xóa `chunks_head`, xóa blocks thủ công, chạy `rm -rf /prometheus/*`, xóa PVC hoặc cho `delete_series/clean_tombstones` như chữa cháy mặc định. Những hành động có thể xóa dữ liệu không phục hồi, phá compaction hoặc tạo thêm temporary I/O.

### 9.3. Hết inodes nhưng còn gigabytes

Triệu chứng:

~~~text
df -h -> còn vài chục GiB
df -i -> IUse%=100%, IFree=0
Prometheus/OS tạo file mới -> ENOSPC
~~~

Nguyên nhân không nhất thiết do TSDB; log rotation tạo hàng triệu files nhỏ, temp artifacts hoặc backup tool gây cạn inode. Xác định tree gây inode usage **bằng công cụ/scan có giới hạn I/O**, xử lý theo owner và policy. Việc thay PVC lớn hơn chưa chắc tăng inode capacity theo cách mong đợi trên mọi filesystem; cần vendor/filesystem-specific procedure.

### 9.4. Khi Prometheus đã CrashLoop sau ENOSPC

- Xem Pod termination reason, events và logs previous container, không đánh đồng CrashLoop với corruption.
- Xác minh storage đã có headroom trước khi cho Pod restart liên tục.
- Đảm bảo startupProbe cho WAL replay hợp lệ, nhưng không che lỗi I/O.
- Nếu hai HA replicas cùng trục trặc, phối hợp incident để tránh cùng lúc thao tác disk/PVC trên cả hai.
- Đo dữ liệu còn lại sau startup; không tuyên bố hồi phục chỉ vì readiness 200.

### 9.5. Làm sao biết đã thật sự an toàn?

- Filesystem availability tăng có buffer cho peak compaction/head WAL.
- `prometheus_tsdb_compactions_failed_total` và storage write errors không tăng nữa.
- WAL/head/chunk writes tiếp tục ổn định và Targets UP.
- Grafana/PromQL query sample timestamps mới, không phải dữ liệu cache.
- Alerts/recording rules hoạt động ở đúng backend.
- Remote_write queues/lag không còn kéo dài (nếu dùng).
- Dữ liệu bị thiếu đã được lượng hóa theo time range và RPO.
- Không có lỗi mới trên replica còn lại hoặc volume shared dependencies.

## 10. Runbook B — Compaction chậm hoặc liên tục lỗi

### 10.1. Bằng chứng bắt buộc

- Compaction duration tăng so baseline, hoặc `prometheus_tsdb_compactions_failed_total` tăng.
- Block/WAL/head disk footprint, `chunks_head` và số blocks thay đổi bất thường.
- Disk IOPS/iowait, CPU, cgroup throttling và memory gần giới hạn.
- Query/rule p95 tăng trùng thời điểm compaction.
- Log ENOSPC, EIO, permission, checksum/index corruption hoặc overlap.

~~~promql
increase(prometheus_tsdb_compactions_failed_total[3h])
~~~

~~~promql
prometheus_tsdb_compaction_populating_block
~~~

~~~promql
prometheus_tsdb_head_series
~~~

~~~promql
prometheus_tsdb_head_chunks_storage_size_bytes
~~~

Log read-only trong Kubernetes lab:

~~~bash
kubectl -n monitoring logs pod/prometheus-k8s-0 \
  -c prometheus --timestamps --since=2h \
  | grep -Ei 'compact|block|wal|corrupt|error|no space|io'
~~~

Chỉ là lọc tìm nhanh; đọc thêm bối cảnh để không bỏ mất stack trace, thời điểm bắt đầu và nguyên nhân gốc. Dùng `--previous` nếu container đã restart.

### 10.2. Bảng phân loại lỗi compaction

| Triệu chứng | Giả thuyết | Cần xác minh |
| --- | --- | --- |
| `no space left on device` lúc tạo block | Temporary compaction peak vượt buffer | `df`/PVC và block source+target |
| `permission denied` | File owner/fsGroup/volume mount | Pod securityContext, `stat`, Events |
| `input/output error` | Storage backend/filesystem | CSI/node/kernel/vendor telemetry |
| `checksum mismatch` / `invalid index` | Corruption | Block ULID và backup/copy offline |
| Duration cao, không error | Slow I/O/CPU hoặc nhiều series | IO quotas, cgroup CPU, label churn |
| Không thấy compaction mới | TSDB startup/reload bị kẹt | Logs, head state, process health |
| Failures sau thay storage | Filesystem không tương thích | StorageClass, mount type, driver |
| Failures sau thay metric format | Histogram/OOO/version support | Release notes, error type, config |

### 10.3. Tìm bottleneck trước khi tăng tài nguyên

**CPU saturated:** so RSS/GC/throttling, high-cardinality recording/query, tăng CPU có kiểm soát nếu không thể giảm workload.

**Disk saturated:** so read/write bytes, IO latency, provisioned IOPS/throughput, tier và credits. Tránh snapshot/backup chạy đồng thời nếu chồng I/O.

**RAM gần limit:** tăng memory budget nếu đúng nguyên nhân, đồng thời sửa churn/series count; OOM có thể xảy ra trong compaction hoặc query.

**Disk đầy:** mở rộng PVC hoặc dọn artifacts ngoài TSDB đã được owner xác nhận; không bật compaction concurrency mù quáng.

**Không thấy tiến triển:** thu logs, block metadata và profiles/stack trong maintenance window có giới hạn overhead; kiểm tra I/O stuck/lock/corruption/bug.

Mỗi thay đổi phải có baseline và chỉ một giả thuyết ưu tiên để so trước-sau.

### 10.4. Phân tích blocks bằng snapshot/offline copy

Trên bản sao/snapshot TSDB được tạo theo quy trình:

~~~bash
promtool tsdb list /snapshots/prometheus-data
promtool tsdb analyze /snapshots/prometheus-data
~~~

Xem `promtool tsdb --help` đúng phiên bản trước khi dùng. Phân tích blocks có thể nặng I/O/CPU, vì vậy không chạy trên live PVC đang nghẽn nếu có lựa chọn snapshot/offline.

Các câu hỏi:

- Blocks có time ranges/compaction levels hợp lý không?
- Có ULID lỗi, unexpected overlaps hay corrupt index/checksum?
- Số series/labels nào tăng đột biến?
- Tombstones có nhiều và cần future compaction cleanup không?
- Có chênh lệch lớn giữa block sizes và retention kỳ vọng không?

**Không chép blocks từ snapshot vào data path đang writable**. Restore block/WAL cần tính nhất quán và quy trình bảo trì.

### 10.5. Retention có thể giúp gì?

Giảm time/size retention có thể giảm **immutable blocks lâu dài**, nhưng không trực tiếp giải quyết:

- Head cardinality hiện tại.
- WAL/chunks_head đang cần cho durability.
- Temporary disk space cho compaction đang chạy.
- Checksum corruption, I/O latency hoặc filesystem không hỗ trợ.
- Những sample đã mất vì disk full.

Time retention chỉ xóa block đủ cũ toàn bộ; size retention xóa nguyên block. Khi blocks đã bị xóa sau retention, tăng lại thời gian lưu **không tự khôi phục lịch sử**.

### 10.6. Tiêu chí đóng nhánh compaction

1. Compaction failure counter không còn tăng trong khoảng giám sát.
2. Có một chu kỳ compaction mới hoàn tất trên workload tương đương.
3. Đủ available bytes/inodes trong lúc peak write block.
4. CPU/IOPS/latency và TSDB memory trở lại baseline hợp lý.
5. Block retention tiến triển, không tích tụ nhiều blocks ngoài kỳ vọng.
6. Query/rules/remote write/alerting không còn bị ảnh hưởng.
7. Nếu từng có corrupt block, ghi rõ time range mất hoặc khôi phục.

## 11. Runbook C — Khởi động lại mất nhiều thời gian

### 11.1. Xác định Prometheus đã chạy tới tầng nào

~~~mermaid
flowchart TD
    A["Pod scheduling / PVC attach"] --> B["Container initialization"]
    B --> C["Start Prometheus process"]
    C --> D["Scan persistent block metadata"]
    D --> E["Replay memory-mapped head chunks"]
    E --> F["Replay latest WAL checkpoint"]
    F --> G["Replay WAL / optional WBL records"]
    G --> H["TSDB started"]
    H --> I["Load config, scrape discovery, rules"]
    I --> J["Ready / metrics & query available"]
~~~

Đây là mô hình để định vị, không phải log event contract cố định giữa mọi releases.

| Giai đoạn | Nguồn chứng cứ | Root cause điển hình |
| --- | --- | --- |
| Pod Pending/ContainerCreating | `kubectl describe pod`, Events | PVC attach, mount, scheduler, CSI |
| Container startup | Init container/main logs | Config thiếu, permission, image |
| TSDB block scan | TSDB log trước WAL replay | Nhiều blocks, invalid index/metadata, slow disk |
| Mmap head chunks | `On-disk memory mappable chunks replay completed` | `chunks_head` lớn/hỏng, I/O |
| Checkpoint/WAL | `WAL segment loaded` / `WAL replay completed` | Nhiều segments, series churn, CPU/memory |
| Config/rules | `Completed loading of configuration file` | Reload/validation, rules, SD |
| Process Ready nhưng Grafana chậm | Query logs/API/self-metrics | Cold page cache, expensive queries, remote backend |

### 11.2. Lệnh Kubernetes chỉ đọc

~~~bash
kubectl -n monitoring get pod prometheus-k8s-0 -o wide
kubectl -n monitoring describe pod prometheus-k8s-0

kubectl -n monitoring logs pod/prometheus-k8s-0 \
  -c prometheus --timestamps --since=2h

kubectl -n monitoring logs pod/prometheus-k8s-0 \
  -c prometheus --previous --timestamps
~~~

Pod/container chỉ là ví dụ; tên thực có thể khác, nhất là sharded Prometheus/Operator. `--previous` có thể không còn log. Nếu Pod chưa mount được PVC thì không có Prometheus process logs; cần CSI/storage events.

### 11.3. WAL replay tiến triển khác treo

Ví dụ:

~~~text
09:00:00 Starting TSDB
09:00:12 Replaying on-disk memory mappable chunks
09:00:40 On-disk memory mappable chunks replay completed
09:00:40 Replaying WAL, this may take a while
09:01:30 WAL segment loaded segment=52 maxSegment=80
09:03:40 WAL segment loaded segment=80 maxSegment=80
09:03:41 WAL replay completed total_replay_duration=181s
09:03:55 TSDB started
09:04:00 Server is ready to receive web requests.
~~~

Nếu segment tiến tới maxSegment và disk reads/CPU hoạt động, replay **có tiến triển**. Nếu nhiều lần log dừng cùng segment với checksum/IO error hoặc process bị probe kill, hãy xử lý root cause, không restart liên tục.

WAL segment count không cho chính xác thời gian còn lại: dữ liệu mỗi segment và series/churn khác nhau; thêm checkpoint/mmap replay và cold I/O. Dùng elapsed time và baseline của instance cùng tải.

### 11.4. Startup duration budget và Kubernetes probes

Mô hình:

~~~text
PVC attach + mount:        30 giây
Block scan + mmap head:   110 giây
WAL replay:              280 giây
Load config/rules:         20 giây

Tổng:                    440 giây ≈ 7m20s
~~~

Nếu liveness probe kill process sau 60 giây, startup **không bao giờ hoàn thành**, tạo CrashLoop và replay lại.

Kubernetes hỗ trợ `startupProbe` để có thời gian khởi động, rồi liveness/readiness mới hoạt động. Ví dụ fragment **phải chỉnh theo thực tế**:

~~~yaml
startupProbe:
  httpGet:
    path: /-/ready
    port: web
  periodSeconds: 10
  failureThreshold: 90

readinessProbe:
  httpGet:
    path: /-/ready
    port: web
  periodSeconds: 5
  failureThreshold: 3

livenessProbe:
  httpGet:
    path: /-/healthy
    port: web
  periodSeconds: 10
  failureThreshold: 3
~~~

`startupProbe` ví dụ cho khoảng tối đa 15 phút (90 × 10 giây), **không phải giá trị mặc định nên copy production**. Ước lượng từ replay duration p95/p99, node/storage class và canary test. `port: web` cần trùng tên cổng của container. Nếu chạy Prometheus Operator, sửa cấu hình nguồn CR/Helm values theo API/chart version; tránh patch trực tiếp StatefulSet được Operator quản lý.

Không kéo timeout vô hạn để che corruption/stuck process. Một process không ghi log/không IO tiến triển sau một ngân sách hợp lý phải được điều tra.

### 11.5. Xác định OOMKilled hay liveness kill

Các tình huống:

- **Exit code 137/OOMKilled:** Pod memory limit/head series/replay allocations quá cao. Xem termination reason, cgroup memory và head cardinality.
- **Liveness failed:** Kubelet kill vì probe quá ngắn; xem thời điểm container start và probe failures.
- **Readiness failed:** Pod không nhận query traffic nhưng không nhất thiết bị kill; có thể đang replay bình thường.
- **Exit code nonzero + error log:** TSDB corruption, invalid flag/config, ENOSPC, permission hoặc signal.
- **Pod Pending:** CSI volume attach/mount, filesystem resize hoặc scheduling chứ chưa đến WAL replay.

Do exit code có thể nhiều nguyên nhân, **termination reason và logs mới là bằng chứng**, không kết luận chỉ từ một con số.

### 11.6. Khi WAL replay bị chậm do churn

Giải pháp bền vững:

1. Tìm metric/label tạo series churn, sửa instrumentation (route template, bounded labels).
2. Kiểm soát scrape targets/intervals và cardinality budget.
3. Đo `prometheus_tsdb_head_series_created_total`, head memory, WAL size.
4. Xem volume read throughput/latency và CPU/GC.
5. Cân nhắc sharding/HA với data isolation khi workload vượt single instance capacity.
6. Đo startup trên staging/canary với gần đủ volume/series footprint.
7. Điều chỉnh startupProbe theo measured replay upper bound.
8. Thiết kế rolling restart từng replica, không restart cả HA pair cùng lúc.

Thay đổi nguồn metric giúp **giảm dữ liệu mới**; các WAL records cũ vẫn phải đi qua lifecycle. Restart ngay sau sửa instrument không làm biến mất ngay mọi chi phí replay.

### 11.7. Khi log báo corrupted WAL/chunks/index

**Quy trình an toàn:**

- Ghi error loại gì, segment/block ULID, timestamp, bản Prometheus và storage backend.
- Không lặp restart vô hạn; giữ data path nguyên vẹn cho forensic.
- Xác nhận snapshot/backup hợp lệ, HA/remote copies và RPO được chấp thuận.
- Kiểm tra bản sao/offline với `promtool` và filesystem diagnostics.
- Thử restore vào môi trường **khác** trước khi động vào production data path.
- Chỉ trong break-glass có phê duyệt và không còn backup, có thể cân nhắc loại dữ liệu hỏng theo hướng dẫn chính thức, **chấp nhận mất dữ liệu trong range tương ứng**.
- Không xóa toàn bộ WAL hoặc block directories trên live DB như bước chẩn đoán mặc định.
- Đối soát data gaps và remote write replay implications sau recovery.

Prometheus documentation coi xóa các files corrupted là **last resort**, không phải maintenance routine.

### 11.8. Readiness ≠ phục hồi đủ mọi chức năng

Sau startup:

- `/-/ready` và Prometheus TSDB health OK.
- TSDB có dữ liệu lịch sử cần thiết và samples mới đang vào.
- Targets UP qua nhiều scrape cycles, không có scrape failures mới.
- Recording/alerting rules đã load và đánh giá bình thường.
- Remote write high-watermark/failed/drop/pending không còn nghẽn nếu dùng.
- Grafana/query backend có mốc mới đúng labels, không chỉ cache data.
- Không còn CrashLoop/OOM/CSI faults trong khoảng quan sát.

Nếu restart đã làm mất WAL records hoặc block, ghi RPO/data loss thật thay vì tuyên bố “đã ready nên không mất dữ liệu”.

## 12. Dự báo dung lượng: retention, samples/s và buffer compaction

### 12.1. Công thức ước lượng block data

Tài liệu Prometheus sử dụng công thức bậc lớn:

~~~text
disk_for_samples ≈
    ingested_samples_per_second
  × retention_seconds
  × compressed_bytes_per_sample
~~~

Compression dữ liệu TSDB thông thường có thể đạt mức khoảng **1–2 byte/sample** cho nhiều workloads, nhưng không được coi đó là trần cứng. Chỉ số thực phụ thuộc label/index, churn, histogram payload, metadata, exemplars, OOO data và block compression. **Công thức trên không bao gồm chính xác head/WAL peak, index, snapshot và compaction temporary bytes.**

### 12.2. Ví dụ sizing với 180.000 samples/s

Giả sử:

~~~text
Ingest average:      180.000 samples/s
Retention:           10 ngày = 864.000 giây
Assumed compression: 1,5 bytes/sample
~~~

Tính:

~~~text
Samples = 180.000 × 864.000
        = 155.520.000.000 samples

Compressed sample bytes ≈ 155.520.000.000 × 1,5
                        = 233.280.000.000 bytes
                        ≈ 217,3 GiB
~~~

Đây chỉ là **dữ liệu mẫu ước lượng**, chưa phải PVC size. Cần bổ sung:

- Index/label symbols và các block metadata.
- WAL + checkpoints + chunks_head trong khoảng peak.
- Temporary block đang được compact cùng source blocks.
- Filesystem metadata/reserved blocks, logs/snapshots nếu cùng volume.
- Margin cho growth/cardinality regression, burst ingest, filesystem IO constraints.
- Một replica riêng nếu triển khai HA.

Một PVC 230 GiB cho workload trên gần như không có headroom, dù kết quả công thức data samples khoảng 217 GiB.

### 12.3. Disk budgeting theo các lớp

~~~text
PVC usable disk
  = retained persistent blocks
  + WAL/checkpoint peak
  + chunks_head peak
  + compaction temporary peak
  + filesystem metadata / operational artifacts
  + emergency free-space buffer
~~~

**Không** lấy `retention.size=PVC.size`. Tài liệu Prometheus khuyến nghị size retention **tối đa khoảng 80–85% disk** như điểm bắt đầu để dành 15–20% cho compaction temporary space. Phải điều chỉnh dựa trên WAL/chunks_head peak thực tế và storage workload; với series churn lớn, 20% có thể chưa đủ.

### 12.4. Ví dụ phân bổ 500 GiB

Giả định PVC thực có 500 GiB usable (đã xét filesystem):

| Thành phần | Budget minh họa |
| --- | ---: |
| Blocks theo retention steady-state | 340 GiB |
| WAL + checkpoints peak | 35 GiB |
| chunks_head/mmap + các files TSDB khác | 25 GiB |
| Compaction temporary growth | 60 GiB |
| Emergency/free-space buffer | 40 GiB |
| **Tổng** | **500 GiB** |

Các số **chỉ là mô hình**, không phải dự báo tự động cho mọi compaction level. Đặc biệt không nên cộng các con số trên rồi đặt size retention là 340 GiB mà quên rằng Prometheus size retention **tính cả WAL/head chunks trong tổng size nhưng chỉ xóa persistent blocks** để đạt limit. Cần so các phiên bản TSDB, peak levels và mục tiêu thời gian lưu thực.

### 12.5. Tốc độ tiêu thụ dung lượng và thời gian tới hết ổ

Nếu có metrics available/used theo mountpoint, ước lượng:

~~~text
D_free = 80 GiB
Growth rate observed = 8 GiB/h

T_to_full ≈ 80 / 8 = 10 giờ
~~~

Kết luận này sai nếu compaction vừa giải phóng 40 GiB theo chu kỳ hoặc disk growth là burst tạm. Dùng xu hướng 1h/6h/24h và so với chu kỳ blocks, cardinality, backup, retention cleanup, không chỉ linear regression trên một điểm.

PromQL có thể dùng:

~~~promql
predict_linear(
  node_filesystem_avail_bytes{
    job="node",
    mountpoint="/var/lib/prometheus"
  }[6h],
  4 * 3600
) < 0
~~~

Đây là dự báo tuyến tính tới 4 giờ sau, cần lọc chính xác mountpoint/device và loại filesystems ảo. Nếu PVC là CSI volume không hiện dưới node-exporter mountpoint đó, dùng `kubelet_volume_stats_available_bytes` theo namespace/PVC hoặc vendor metrics:

~~~promql
predict_linear(
  kubelet_volume_stats_available_bytes{
    namespace="monitoring",
    persistentvolumeclaim="prometheus-data"
  }[6h],
  4 * 3600
) < 0
~~~

**Cảnh báo:** dự báo bị nhiễu bởi compaction/retention step changes, block deletes và spikes; không dùng `predict_linear` một mình để xóa dữ liệu. Kết hợp absolute free %, growth, trends và safety budget.

### 12.6. Công suất storage không chỉ có bytes

Dung lượng đủ nhưng disk quá chậm vẫn gây:

- WAL fsync latency và ingest throughput xuống.
- Compaction chưa hoàn tất trước chu kỳ kế tiếp.
- Query scan latency tăng.
- WAL replay/Pod startup kéo dài.
- CSI timeout/retry và node iowait ảnh hưởng cả workloads khác.

Capacity plan cần có **IOPS, throughput MB/s, tail latency, filesystem consistency** và burst credits, không chỉ GB. Thử trên canary với dữ liệu và series count gần production.

### 12.7. Giảm metric cost tại nguồn

Ưu tiên theo hiệu quả:

1. Loại label vô hạn như trace_id/request_id/user_id.
2. Dùng route templates thay raw URLs.
3. Chỉ expose metrics có ý nghĩa; bỏ debug/test metrics production.
4. Tối ưu histogram bucket count, native histogram configuration theo nhu cầu.
5. Rà soát exporters đưa hàng nghìn metrics/labels cho mỗi Pod.
6. Tăng scrape interval **có chủ đích** nếu SLO/cảnh báo cho phép.
7. Dùng metric relabeling để giảm **local ingest** khi cần; write relabeling chỉ giảm remote sender payload.
8. Shard targets và đặt series/sample limits hợp lý để tránh blast radius.
9. Theo dõi `head_series_created_total` sau rollout để phát hiện regression sớm.

## 13. Retention và các phiên bản cấu hình Prometheus

### 13.1. Không giả định mọi phiên bản đều dùng cùng cú pháp

Một số deployments Prometheus lâu năm dùng flags:

~~~bash
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/prometheus \
  --storage.tsdb.retention.time=10d \
  --storage.tsdb.retention.size=350GB
~~~

Tài liệu Prometheus **mới hơn** có cấu hình reloadable trong `prometheus.yml` (và đánh dấu retention command-line flags deprecated):

~~~yaml
storage:
  tsdb:
    retention:
      time: 10d
      size: 350GB
~~~

**Không dùng hai cách một cách mù quáng**. Kiểm tra binary `prometheus --version/--help`, configuration reference tương ứng và effective config. Khi field YAML tồn tại, docs ghi nó có thể ưu tiên command-line flags cũ. Với một version chưa hỗ trợ `storage.tsdb.retention` trong YAML, config mới có thể fail validation. Trong kube-prometheus-stack/Prometheus Operator, thay đổi thông qua Prometheus CR/Helm values tương thích chứ không patch container arguments sau khi reconcile.

### 13.2. Time retention 15 ngày chỉ là default có điều kiện

Trong tài liệu, nếu **không chỉ định time hay size retention**, mặc định time retention thường **15 ngày**. Nếu có size retention và không có time, không mặc định suy là time retention cũng 15 ngày trong mọi version; cần xem config/flags hiệu lực. Với cả hai chính sách, whichever triggers first được áp dụng.

Ví dụ time `10d` và size `350GB` có thể thực tế chỉ giữ 4 ngày khi ingest tăng, hoặc 10 ngày khi sample rate thấp. Phải xác minh **oldest sample timestamp** bằng PromQL/API nếu production SLO yêu cầu thời gian lưu tối thiểu.

### 13.3. Kỳ vọng giải phóng disk thực tế

- Retention cleanup là background process và thực hiện theo block.
- Block phải **hoàn toàn đủ điều kiện** để xóa theo time retention.
- Size policy xóa nguyên block cũ nhất để giảm usage theo implementation.
- WAL + chunks_head được tính vào tổng size nhưng **không bị xóa để cưỡng chế retention**.
- Compaction đang ghi block mới có thể làm usage vượt giới hạn ngắn hạn.
- Tài liệu các phiên bản mô tả độ trễ cleanup khác nhau (có tài liệu nói tới hai giờ, bản mới có block reload cycle nhanh hơn); không cam kết thay config sẽ giải phóng bytes ngay trong vài giây.

Giảm retention trên disk 100% có thể không đủ để thoát ENOSPC. Nếu Pod chưa ready hoặc compaction không thể ghi block, cleanup có thể không tiến triển như mong đợi.

### 13.4. Experimental percentage retention

Một số bản Prometheus mới đưa field `storage.tsdb.retention.percentage` dạng experimental, tự tính giới hạn theo phần trăm disk capacity và thích nghi với resize. Cần xem **exact release, feature state và conflict semantics** với `size`/`time` trước khi sử dụng. Không copy:

~~~yaml
storage:
  tsdb:
    retention:
      percentage: 80
~~~

vào môi trường chưa kiểm tra khả năng hỗ trợ. Nếu Prometheus không đọc được filesystem capacity mà field đang bật, tài liệu có thể quy định nó không start được. Với hệ thống production ổn định, một size budget cố định theo storage plan thường dễ audit hơn khi chưa làm chủ experimental behavior.

### 13.5. Kiểm tra cấu hình trước thay đổi

Trong môi trường có binary tương ứng:

~~~bash
promtool check config /etc/prometheus/prometheus.yml
~~~

Nếu có Kubernetes Operator, phải còn kiểm tra rendered Prometheus CR, generated Secret và **live /api/v1/status/config**; các fields retention có thể do arguments/config từ Operator sinh ra. Cú pháp hợp lệ chưa đảm bảo retention sẽ đáp ứng disk budget đã tính. Retention là **chính sách lifecycle**, không phải hệ thống backup.

## 14. Dashboard và alerting rules cho disk, compaction và restart

### 14.1. Panel tối thiểu

| Panel | Nguồn | Câu hỏi |
| --- | --- | --- |
| PVC available bytes/% | kubelet/CSI | Sắp hết chỗ chưa? |
| Inode availability | node/kubelet | Hết inode dù còn dung lượng? |
| Growth rate và time-to-full | PVC/node | Growth bền hay compaction peak? |
| Head series/chunks | TSDB self | Cardinality tăng bất ngờ? |
| New series/s và appended samples/s | TSDB self | Churn hay traffic burst? |
| Compaction failures/duration | TSDB self | Slow hay failed? |
| WAL/head footprint | TSDB/filesystem | Replay/compaction peak bao nhiêu? |
| Replay time / restarts / readiness | TSDB + kube-state-metrics | Restart lâu do TSDB hay CSI? |
| CPU/RSS/throttling/IOPS | node/process | Bottleneck ở đâu? |
| Remote write lag/failed samples | remote self | Có rủi ro transport loss? |
| New sample freshness | Query canary | Dữ liệu tới người dùng chưa? |

Một hệ thống ngoài failure domain phải scrape Pod/node/PVC, bởi Prometheus disk full có thể **không đủ sống để tự page**. Grafana chỉ dùng remote backend từ chính sender đang lỗi cũng có thể No data đúng lúc cần chẩn đoán.

### 14.2. PVC used percentage

Khi kubelet/CSI có series phù hợp:

~~~promql
100 *
(
  1 -
  kubelet_volume_stats_available_bytes{
    namespace="monitoring",
    persistentvolumeclaim="prometheus-data"
  }
  /
  kubelet_volume_stats_capacity_bytes{
    namespace="monitoring",
    persistentvolumeclaim="prometheus-data"
  }
)
~~~

Những metrics này không được xuất bởi mọi CSI. Vắng series không đồng nghĩa 0 bytes/0% used; xác minh `df` trong đúng mountpoint hoặc storage provider.

### 14.3. Node filesystem used percentage khi mountpoint được biết

~~~promql
100 *
(
  1 -
  node_filesystem_avail_bytes{
    mountpoint="/var/lib/prometheus",
    fstype!~"tmpfs|overlay"
  }
  /
  node_filesystem_size_bytes{
    mountpoint="/var/lib/prometheus",
    fstype!~"tmpfs|overlay"
  }
)
~~~

Chỉ dùng khi dữ liệu Prometheus **thực sự** nằm trên mountpoint node-exporter này; Kubernetes PVC thường mount dưới đường khác. Không chọn sai filesystem rồi tuyên bố TSDB còn 40% free.

### 14.4. Dự báo cạn dung lượng có giới hạn

~~~promql
predict_linear(
  kubelet_volume_stats_available_bytes{
    namespace="monitoring",
    persistentvolumeclaim="prometheus-data"
  }[6h],
  4 * 3600
) < 0
~~~

Kết quả true là ngoại suy tuyến tính báo hết dung lượng trong bốn giờ tới, không phải cam kết. Compaction và block retention tạo đường răng cưa; kết hợp absolute bytes, growth trend và head/compaction stage.

### 14.5. Rule mẫu đánh giá ở independent monitor

~~~yaml
groups:
  - name: prometheus-storage-alerts
    interval: 30s
    rules:
      - alert: PrometheusPVCFreeSpaceLow
        expr: |
          (
            kubelet_volume_stats_available_bytes{
              namespace="monitoring",
              persistentvolumeclaim="prometheus-data"
            }
            /
            kubelet_volume_stats_capacity_bytes{
              namespace="monitoring",
              persistentvolumeclaim="prometheus-data"
            }
          ) < 0.15
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus PVC còn dưới 15% khả dụng"
          description: "Kiểm tra WAL/head và peak compaction."

      - alert: PrometheusTSDBCompactionFailures
        expr: |
          increase(
            prometheus_tsdb_compactions_failed_total{
              job="prometheus-self"
            }[3h]
          ) > 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Compaction lỗi ở {{ $labels.instance }}"
          description: "Xem ENOSPC, I/O, block metadata và filesystem."

      - alert: PrometheusWALCorruptionsDetected
        expr: |
          increase(
            prometheus_tsdb_wal_corruptions_total{
              job="prometheus-self"
            }[1d]
          ) > 0
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "WAL corruption trên {{ $labels.instance }}"
          description: "Giữ bằng chứng và kích hoạt backup/restore runbook."
~~~

Các nhãn/ngưỡng minh họa phải chỉnh theo hệ thống thật. Rule này không báo khi self-metrics biến mất; bổ sung expected target inventory, `up==0`, PVC missing, Pod readiness và restart-rate. Không ép mọi instance có cùng series cardinality limit.

### 14.6. Replay duration không đo Pod còn đang replay

~~~promql
prometheus_tsdb_data_replay_duration_seconds > 300
~~~

Đây là thời gian replay ở startup **sau khi process đã expose metric**, không phải số giây một Pod hiện đang replay live. Muốn phát hiện stuck startup phải dùng independent monitor và Kubernetes Pod state/Events:

~~~promql
up{job="prometheus-self"} == 0
~~~

Thêm inventory absence guard để phát hiện Pod bị xóa khỏi discovery. Phân biệt startup có tiến triển, OOMKilled, probe kill, PVC mount failed và corrupted WAL.

## 15. Kubernetes Operator, StatefulSet, PVC và rollout

### 15.1. Đừng nhầm các tầng trạng thái

~~~text
Helm values / Git source
    -> Prometheus Custom Resource (live desired state)
       -> Prometheus Operator reconciliation
          -> StatefulSet / Pod template
          -> PVC / PV / CSI volume
          -> Prometheus process / TSDB path
          -> Grafana, Alertmanager, remote storage
~~~

Helm values có thể khác rendered manifest và live CR; Operator có thể reconcile và ghi đè patch thủ công trên StatefulSet. Với storage, còn có **PVC/PV semantics** và driver/StorageClass quy định, không thể coi sửa một field giống đổi image tag.

### 15.2. Đối chiếu đúng PVC với Pod đang lỗi

~~~bash
kubectl -n monitoring get prometheus -o wide
kubectl -n monitoring get statefulsets -o wide
kubectl -n monitoring get pods -o wide
kubectl -n monitoring get pvc -o wide

kubectl -n monitoring describe pod prometheus-k8s-0
kubectl -n monitoring describe pvc prometheus-data
~~~

Kiểm tra volumes/mounts trong Pod spec, `--storage.tsdb.path` và filesystem `df -hT` bên trong đúng container. Không kết luận từ một PVC tên giống Prometheus nhưng thuộc replica/shard khác.

### 15.3. Fragment Prometheus CR dùng volumeClaimTemplate

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: k8s
  namespace: monitoring
spec:
  replicas: 2
  storage:
    volumeClaimTemplate:
      spec:
        accessModes: [ReadWriteOnce]
        storageClassName: fast-ssd
        resources:
          requests:
            storage: 500Gi
~~~

Đây là manifest **minh họa**, không phải hướng dẫn patch thẳng. CRD/chart versions và Operator có thể có fields/defaults khác. Sửa volumeClaimTemplate không chắc resize **PVC đã tạo từ trước**, vì StatefulSet template fields có những hạn chế immutability; cần quy trình riêng dành cho PVC/CSI và lưu Git desired state đồng bộ.

**Không xóa StatefulSet/PVC để nó tạo lại từ CR mới** nếu chưa có backup/restore hợp lệ: PVC deletion có thể làm mất data theo reclaim policy.

### 15.4. Checklist trước mở rộng volume

1. Pod nào có disk pressure, replica/shard nào? Có HA healthy peer không?
2. PVC nào đang Bound và mounted vào đúng TSDB path?
3. StorageClass có `allowVolumeExpansion: true` không?
4. CSI driver, filesystem ext4/XFS và volume type có hỗ trợ online expansion không?
5. Có volume quota/IOPS/tier limit khi tăng size không?
6. Có StorageClass reclaimPolicy, snapshot/backup và RPO phù hợp không?
7. Các Pod có bị OOM/probe kill trong khi filesystem còn đang expand không?
8. Requested size và PVC status capacity đã đúng nhưng filesystem trong Pod vẫn cũ không?
9. Source Helm/CR/StatefulSet có drift cần reconcile không?
10. Điều kiện rollback nếu resize Pending/mount không hoạt động là gì?

PVC chỉ có thể **grow, không shrink** qua Kubernetes expansion thông thường. Nếu driver không hỗ trợ tăng, có thể cần migration sang PVC mới theo quy trình backup/restore và phased rollout.

### 15.5. Không restart cả HA pair cùng lúc

~~~text
Prometheus A healthy
Prometheus B needs resize/restart
  -> snapshot/backup readiness
  -> change B theo nguồn được quản lý
  -> đợi WAL replay, query, targets, alerting và remote send khỏe
  -> chỉ sau đó mới xử lý A nếu thật sự cần
~~~

Nếu sharding × replicas, phải biết “cặp HA cùng shard” thay vì xem tất cả Pods như các replicas toàn phần. Mỗi shard giữ tập targets khác nhau. Lỗi của shard 1 không được shard 0 tự bù nếu target assignments khác.

### 15.6. Root cause nằm ở node/CSI chứ không ở TSDB

Nếu Pod ở `ContainerCreating` với lỗi volume attachment, Prometheus chưa khởi chạy: kiểm tra CSI Controller/Node plugin, permissions, volume zone affinity và Events. Nếu filesystem bị mount read-only hoặc I/O errors, nhờ storage owner xử lý; tăng retention hoặc sửa PromQL không giải quyết. Sau khi volume sửa, kiểm tra read/write semantics trước khi cho TSDB replay, không tự chạy filesystem repair bên trong mounted live PVC.

### 15.7. Bảo vệ data khi thay đổi version và WAL format

Trước major upgrade/downgrade:

- Xem Prometheus release notes và compatibility với TSDB blocks/WAL.
- Kiểm tra WAL compression/format và experimental native histogram/OOO features.
- Chạy canary với backup, restart từ volume clone để đo WAL replay thật.
- Không downgrade version đọc WAL/chunks mà nó không hiểu rồi xóa files để “chạy”.
- Giữ storage isolation giữa A/B, không mount một TSDB directory writable từ hai processes.
- Có rollback plan **đúng version dữ liệu**, không chỉ rollback container image.

## 16. Snapshot, backup, corruption và RPO

### 16.1. Backup không phải copy nóng tất cả files

Prometheus local TSDB là một database đang ghi. Copy tràn `wal`, `chunks_head` và ULID blocks trong khi process tiếp tục ghi **có thể tạo bản sao không nhất quán**, đặc biệt nếu không có snapshot mechanism phù hợp.

Tài liệu Prometheus khuyến nghị dùng **TSDB snapshots** khi backup. Một số phiên bản hỗ trợ Admin API tạo snapshot khi `--web.enable-admin-api` được bật; flag này có security risk, nên chỉ có thể sử dụng qua kênh được bảo vệ và theo quy trình. Không mở Admin API công cộng hoặc POST tùy tiện lên production để xử lý disk full.

Một CSI/volume snapshot cũng cần hiểu **crash consistency vs application consistency**. Tham khảo vendor backup plan, thời điểm quiesce và RPO trước khi khôi phục.

### 16.2. Đọc nhầm “có remote_write tức là có backup”

Remote write gửi samples qua WAL queue đến một receiver. Nếu receiver đang 401/503 hoặc shard queue lag, có thể không đủ dữ liệu mới. Nếu Thanos sidecar upload blocks, block mới thường chỉ xuất hiện sau một chu kỳ cut; dữ liệu gần head/WAL không đồng nghĩa đã được object storage bảo vệ.

Vì vậy trước khi thao tác lên local TSDB hãy xác minh:

- Receiver/remote query có latest sample timestamps, đúng labels/tenants và HA dedup không?
- Remote write failed/dropped/pending có bằng chứng mất mẫu không?
- Object-storage shipped blocks đã cover khoảng thời gian nào, không chỉ thấy bucket có nhiều files?
- Replica A/B có phải cùng dữ liệu hay khác shards?
- Snapshot có thể restore thành queryable data không? Có diễn tập restore định kỳ không?

Không dựa vào màu xanh của Grafana hoặc remote HTTP 2xx để tuyên bố backup toàn bộ head.

### 16.3. Khi nào dữ liệu có thể mất?

| Sự kiện | Khoảng data rủi ro |
| --- | --- |
| Không scrape được khi target lỗi | Samples **chưa được tạo** trong khoảng outage |
| Local append thất bại vì ENOSPC | Samples không persist, có thể thiếu dữ liệu |
| Xóa WAL/checkpoints | Head chưa compact và remote replay records có thể mất |
| Xóa corrupted block directory | Mọi samples trong block/range bị xóa |
| Retention giảm rồi block cleanup | Data cũ vượt chính sách đã bị loại |
| Receiver 401/403 permanent fail | Data có ở local nhưng có thể không còn ở remote |
| Head/WAL corruption | Một phần gần đây có thể cần restore hoặc đã mất |
| Snapshot/restore không nhất quán | Query gaps hoặc TSDB không load |

Định lượng RPO bằng query time ranges, sample freshness, Prometheus logs và backup/remote coverage, không đoán từ bytes WAL bị xóa.

### 16.4. Khi nghi corruption: giữ bản gốc trước

1. Ghi file/block/segment lỗi và timestamp từ logs.
2. Đóng băng thay đổi tự phát; không để script cleanup can thiệp.
3. Xác minh backup hợp lệ và quyền owner approval.
4. Thu snapshot/copy theo cơ chế nhất quán nếu có thể.
5. Kiểm tra trên **bản sao offline**, sử dụng promtool cùng version.
6. Restore sang môi trường test, query cả dữ liệu cũ và mới.
7. Chọn thủ tục production restore có canary/rollout/rollback.
8. Nếu không còn backup và buộc xử lý hỏng dữ liệu, xác nhận rõ RPO và được phê duyệt break-glass.
9. Ghi lại actual missing time ranges và alert/data consumers bị ảnh hưởng.
10. Báo nguyên nhân gốc ở storage/permissions/IOPS/bug sau khi service hồi phục.

**Không đưa lệnh `rm -rf /prometheus/wal` vào runbook mặc định.** Loại dữ liệu hỏng trên local TSDB là biện pháp cuối cùng, có khả năng gây mất dữ liệu nghiêm trọng.

### 16.5. DeleteSeries/clean_tombstones không phải chữa ENOSPC đầu tiên

Prometheus Admin API có `delete_series` (logical deletion) và `clean_tombstones` (giải phóng trong compaction/rewrite). Chúng có thể tạo I/O và temporary space, không bảo đảm tạo bytes tức thì khi volume đã đầy. Admin API thường bị disable mặc định vì tác động dữ liệu; không bật tùy tiện. Với nhu cầu xóa dữ liệu hợp pháp, thực hiện ngoài khung xử lý ENOSPC với backup, scope, cost estimate và được owner phê duyệt.

## 17. Khác biệt theo HA, sharding, Agent Mode và remote storage

### 17.1. Server local TSDB, Agent WAL và long-term storage không cùng một bài toán

| Mô hình | Lưu gì local? | Đặc điểm phục hồi | Điều cần tránh |
| --- | --- | --- | --- |
| Prometheus server | Head/WAL/chunks_head/blocks, query/rules | Startup block scan và WAL replay, compaction/retention | Áp chung mọi cách xóa/restore từ Agent |
| Prometheus Agent Mode | WAL/buffer để remote_write, không full local query/rules | Agent WAL retention/remote queue lifecycle riêng | Dùng server `storage.tsdb.retention.*` để chữa Agent |
| Prometheus HA A/B | Hai local TSDB độc lập | Có thể duy trì query qua replica còn lại | Share writable TSDB directory |
| Prometheus sharded + HA | Mỗi shard có tập targets, nhiều replicas | Cần nhận biết shard vs replica để failover | Coi shard 0 chứa dữ liệu shard 1 |
| Thanos sidecar + object store | Local TSDB và shipped blocks | Object storage coverage theo block, không phải mọi head/WAL ngay lập tức | Giả sử bucket đã có đủ samples mới |
| Remote write to Mimir/other | WAL sender và remote ingest backend | Retry/failed/drop phụ thuộc HTTP/backend | Coi remote 2xx là backup/restore toàn bộ |
| Remote receiver self-hosted | Có hệ thống ingest/storage riêng | Dùng runbook backend đó | Áp lệnh TSDB local của Prometheus vào backend khác |

### 17.2. Agent Mode có flags riêng

Một số Agent versions có cấu hình `--storage.agent.path` và `--storage.agent.retention.min-time/max-time`; không dùng tham số server `--storage.tsdb.retention.time` rồi suy sẽ điều khiển Agent WAL. Khi Agent không có local PromQL/rule evaluation, self-monitor/alerting phải do một hệ thống khác đảm nhiệm. Đọc version docs và đo WAL disk headroom riêng.

### 17.3. HA không bảo vệ được mọi lỗi

Hai replicas cùng instrumentation high cardinality có thể **cùng disk full**, chỉ khác thời điểm. Nếu cùng StorageClass/node/AZ/CSI quota, failure domains chưa thực sự tách. Một replica healthy có thể đang che lỗi của bản còn lại qua query dedup nhưng rủi ro tiếp theo tăng mạnh.

Giám sát per:

- `cluster,shard,replica,instance` để nhìn từng Pod.
- PVC name/namespace/PV/StorageClass.
- Head series/churn và WAL/compaction status.
- Remote write destination/queue.
- Grafana query freshness sau HA dedup.

### 17.4. Rủi ro restore thiếu consistency khi sidecar đang ship blocks

Nếu Thanos sidecar/upload workflow đang ship block từ local Prometheus, việc xóa/tái tạo local directory khi shipper đang chạy có thể làm thay đổi block availability và query gaps. Tách rõ lifecycle shipper, bucket store, compaction trong object storage và source TSDB theo thiết kế backend. Restore phải kiểm tra **cả local và remote** retention, compaction/overlap và labels.

### 17.5. Đừng thay “disk full” bằng “query missing” khi sharding

Nếu shard-1 đang kẹt WAL replay, shard-0 healthy không đồng nghĩa dashboard toàn cluster đủ data. Query frontend có thể trả partial response hoặc series thiếu theo labels. Chỉ đóng incident sau khi expected-target inventory và canary của **mỗi shard** có timestamps mới.

## 18. Bảng chẩn đoán nhanh và quyết định ưu tiên

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra quyết định | Hành động an toàn ban đầu |
| --- | --- | --- | --- |
| `df` 100%, `du` gần bằng | TSDB blocks/WAL/head chiếm volume | du tree, TSDB metrics, retention | Mở rộng volume/bảo vệ data |
| `df` 100%, `du` thấp | Deleted-open files, snapshots/reserved blocks | lsof có kiểm soát, FS/vender stats | Xác định owner trước khi xử lý |
| `df -h` còn chỗ, `df -i` hết inode | Inode exhaustion | FS inode stats, log/temp files | Cleanup ngoài TSDB đã phê duyệt |
| Compaction fail với ENOSPC | Peak block destination vượt headroom | Compaction logs, disk trend | Khôi phục buffer, không xóa WAL |
| Compaction fail với EIO | Storage backend I/O | CSI/kernel/vendor errors | Storage owner xử lý volume |
| Compaction duration tăng, failures=0 | Slow but progressing, IO/CPU bound | Duration, IO bandwidth, CPU | Giảm contention/tune resource |
| Compaction duration cao trùng Grafana query surge | Query/compaction contention | Query duration/IO trend | Tối ưu/giới hạn expensive queries |
| Head series tăng rất nhanh sau deploy | Unbounded label cardinality | Created/s, label examples | Fix instrumentation/canary rollback |
| Head series ổn nhưng created/s rất cao | Churn | Created vs removed rates, app labels | Fix dynamic labels |
| WAL size tăng nhanh | Ingest burst/churn, checkpoints delayed | WAL segments, checkpoint errors | Sửa nguồn, IO/headroom |
| WAL corruptions tăng | WAL/checkpoint corruption | Logs segment/checksum, snapshot | Giữ bằng chứng/restore plan |
| Data path readonly | Filesystem remounted readonly | findmnt/kernel/CSI logs | Giải quyết storage, không sửa retention |
| Pod Pending/ContainerCreating | PVC attach/mount/resize | Events, VolumeAttachment, CSI | Sửa K8s/storage layer |
| Pod Running nhưng không Ready lúc replay | Replay chưa xong | WAL logs, progress | Theo dõi; startupProbe phù hợp |
| Pod CrashLoop đúng chu kỳ probe | Liveness kill trước khi replay xong | Pod Events, probe timeline | Sửa startupProbe có đo đạc |
| Pod OOMKilled khi replay | Head series/memory quá lớn | LastState, RSS, cgroup | Chỉnh RAM/cardinality |
| WAL segment đứng mãi kèm checksum error | Data corruption | Exact error/segment | Snapshot/restore, không xóa ngay |
| Pod Ready nhưng Targets DOWN | Scrape lỗi sau startup | Targets Last Error | Sửa auth/path/network |
| Pod Ready nhưng Grafana data cũ | Query/remote/cache/rules chưa ổn | Sample timestamps, canary | Điều tra end-to-end |
| Retention giảm nhưng disk chưa giảm | Blocks chưa đủ điều kiện/cleanup delayed | Block times, version lifecycle | Chờ/giám sát; không xóa bừa |
| Blocks nhiều dù retention time đúng | Compaction delayed/failed | Logs, block ranges, failure counter | Khắc phục compaction |
| Node IO busy nhưng PVC usage thấp | IOPS/throughput quota/storage contention | Device/CSI metrics | Thay storage tier/workload |
| Một HA replica disk full | Replica-specific storage/load | Per-PVC/instance metrics | Preserve healthy peer, xử lý tuần tự |
| Cả HA pair disk full | Shared cardinality, sizing, StorageClass limit | Compare both, release diff | Incident rộng, hạn chế simultaneous change |
| Remote write backlog sau restart | WAL replay và receiver nghẽn | Queue lag/failed/retried | Khôi phục receiver, không xóa WAL |
| Admin delete_series không giải phóng disk | Logical tombstones chưa rewrite | Block/tombstone state, compaction | Lập kế hoạch cleanup khi đủ space |
| Local TSDB trên NFS/EFS | Filesystem unsupported | mounttype, vendor config | Migrate sang supported storage |
| Chỉnh `retention.size=100%PVC` | Không có compaction/WAL buffer | Effective config + peak usage | Hạ budget/resize sau tính toán |

**Không chẩn đoán qua một metric đơn độc.** Một Pod restart lâu có thể vừa do series churn vừa do storage I/O throttle; một disk 100% có thể vì backups không thuộc TSDB. Bắt đầu từ mountpoint và exact error logs, rồi nối vào model head/WAL/block/compaction.

## 19. Bài lab xử lý sự cố có kiểm soát

**Không cố ý lấp đầy PVC production, không xóa WAL/chunks_head/blocks, không làm hỏng block hoặc tắt I/O production.** Lab cần dữ liệu giả, namespace/volume test riêng, quota cứng, owner và cleanup plan. Nếu một thử nghiệm yêu cầu fault injection I/O hoặc filesystem readonly, chỉ thực hiện trên VM/container test được phép và có snapshot.

### Lab A — Phân biệt `df`, `du`, bytes và inodes

1. Dựng một ephemeral filesystem/PVC dung lượng nhỏ trong lab có quota rõ.
2. Chạy `df -hT`, `df -i`, `du -shx` trên mountpoint test.
3. Tạo dữ liệu mẫu nhỏ **không vượt budget** và đo delta; không fill disk thật.
4. Quan sát vì sao `df` và `du` không luôn bằng nhau.
5. Kiểm tra node-exporter/kubelet volume metrics nếu có.
6. So requested vs usable PVC capacity.
7. Không dùng các file nằm trong live TSDB để làm test.
8. Cleanup files test và xác minh volume về baseline.

**Tiêu chí đạt:** xác định được đúng filesystem/mountpoint và giải thích hai kiểu disk exhaustion: bytes và inodes.

### Lab B — Tính retention/disk budget

1. Giả lập rate 180.000 samples/s trong 10 ngày, compression 1,5 bytes/sample.
2. Tính compressed sample payload khoảng 217,3 GiB.
3. Thêm head/WAL peak, index, compaction peak và emergency buffer.
4. Với PVC 500 GiB, phân bổ ngân sách không lấp hết.
5. Giả lập tăng ingestion 50%, tính lại disk/RPO.
6. So với hướng dẫn 80–85% retention size budget.
7. Đề xuất cảnh báo free bytes và forecast time-to-full.
8. Chỉ báo actual retained time sau áp retention.

**Tiêu chí đạt:** không nhầm công thức sample storage với PVC total size và hiểu peak compaction.

### Lab C — Tăng series churn từ nhãn vô hạn

1. Dùng exporter test `demo_requests_total{route="/orders/{id}",status_class="2xx"}`.
2. Ghi `head_series`, series_created/s, WAL size và Pod RSS baseline.
3. Trong lab, tạo một phiên bản cố tình xuất `request_id` mới cho một tập request nhỏ, có giới hạn.
4. So active series, churn, WAL bytes và CPU; không tạo hàng triệu series.
5. Khôi phục metric labels bounded; xác nhận số series mới không tiếp tục tăng theo requests.
6. Quan sát dữ liệu cũ có thể còn tới retention, không giảm ngay sau sửa app.
7. Viết một rule phát hiện churn regression phù hợp baseline.
8. Cleanup metrics test/namespace sau retention hoặc theo policy.

**Tiêu chí đạt:** chỉ ra được nguồn gốc pressure ở instrumentation, không “chữa” bằng xóa WAL.

### Lab D — Quan sát compaction đúng thời điểm

1. Dựng Prometheus server lab với retention và ingestion đủ để tạo block.
2. Quan sát `prometheus_tsdb_compaction_populating_block` và histogram duration khi có compaction.
3. Đo available bytes trước, trong và sau block creation.
4. Xem source blocks và block mới tồn tại cùng lúc trong khoảng ngắn.
5. So CPU/IOPS/query p95 trong giai đoạn đó.
6. Nếu dùng fault injection IOPS, giới hạn vào VM lab và có rollback.
7. Không tắt compaction trên production; test phải có stop condition khi volume còn buffer.
8. Chạy offline `promtool tsdb list/analyze` trên snapshot/copy nếu được phép.

**Tiêu chí đạt:** phân biệt compaction chậm có tiến triển với failure, giải thích nhu cầu temporary space.

### Lab E — Restart với WAL replay trên bản sao

1. Tạo data volume clone/snapshot **tách khỏi live TSDB**, không ghi vào bản gốc.
2. Đảm bảo clone đủ space và chạy Prometheus test version tương thích.
3. Ghi startup timestamps từ `Starting TSDB` tới `WAL replay completed` và `Server ready`.
4. Quan sát `WAL segment loaded segment/maxSegment`, elapsed và RSS.
5. Thử startupProbe quá ngắn **chỉ trên Pod lab** để thấy restart loop.
6. Điều chỉnh startupProbe theo measured p95 + margin, giữ liveness sau startup.
7. Kiểm tra query sample lịch sử trước/sau, xác nhận không mất mốc test.
8. Dọn clone/test fixtures sau nghiệm thu.

**Tiêu chí đạt:** phân biệt WAL replay chậm, probe kill và corruption mà không xóa WAL.

### Lab F — PVC expansion trong Kubernetes test

1. Tạo PVC test trên StorageClass có `allowVolumeExpansion`.
2. Ghi requested/status capacity và `df -hT` trước thay đổi.
3. Tăng PVC request trong **namespace/volume lab** theo CSI procedure được phép.
4. Theo dõi PVC Events, driver status và filesystem expansion.
5. Xác minh cả PVC status và `df` bên trong Pod tăng dung lượng.
6. Đảm bảo IOPS/throughput hoặc storage tier không bị tưởng là tự tăng khi chỉ tăng bytes.
7. Thử tình huống StorageClass không hỗ trợ expansion trên một test case riêng (không phá production).
8. Cleanup lab volume sau backup/ownership check.

**Tiêu chí đạt:** không coi thay request YAML là bằng chứng filesystem đã được mở rộng.

### Lab G — Retention thời gian vs kích thước

1. Dùng Prometheus server test có blocks và config version hỗ trợ được xác minh.
2. Tạo time-retention và size-retention budgets khác nhau trong lab.
3. Quan sát block time ranges bằng `promtool tsdb list` trên snapshot.
4. Xem block phải hoàn toàn hết hạn trước khi time retention xóa.
5. Đo retention cleanup theo chu kỳ, không yêu cầu xóa tức thì khi config reload.
6. So WAL/chunks_head usage khi blocks đã bị dọn.
7. Xác minh truy vấn lịch sử sau cleanup trả No data đúng phạm vi, không coi là lỗi.
8. Giữ bản backup test nếu cần so RPO.

**Tiêu chí đạt:** giải thích vì sao giảm retention không chắc cứu ENOSPC ngay và vì sao không thể khôi phục data đã xóa chỉ bằng tăng retention.

### Lab H — HA peer failure và remote query continuity

1. Tạo hai Prometheus A/B test, mỗi Pod có PVC riêng, cùng scrape exporter lab.
2. Theo dõi disk, WAL, compaction và head series của A và B riêng.
3. Trong lab, cho A không Ready qua một thủ tục có kiểm soát; không đụng B.
4. Kiểm tra remote backend query có dedup đúng và data đủ timestamps.
5. Kiểm tra monitor độc lập phát hiện A down dù Grafana tổng thể vẫn hiển thị data từ B.
6. Khôi phục A, đợi WAL replay, scrape, rules và remote_write catch-up.
7. Không restart B trước khi A khỏe trở lại.
8. Đối soát giai đoạn failover để xác nhận RPO.

**Tiêu chí đạt:** phân biệt khả năng phục vụ dữ liệu với mức redundancy; không share một writable TSDB.

### Lab I — Snapshot/restore với data query assertions

1. Tạo dataset giả có time series/timestamps đã biết trong TSDB lab.
2. Dùng phương pháp snapshot được phép theo version/backup tooling (không mở Admin API công khai).
3. Restore **sang một Pod/VM khác**, không ghi đè data path đang chạy.
4. Query một số mốc cũ, giữa khoảng và gần hiện tại để kiểm chứng time-range coverage.
5. Xác minh index/chunks consistency, query engine, TSDB startup và WAL replay nếu có.
6. Ghi RPO thực: snapshot có đủ head/WAL hay chỉ persisted blocks?
7. Kiểm tra remote backend có đúng mốc samples bổ sung không.
8. Nếu restore thiếu dữ liệu, báo FAIL/INCONCLUSIVE; không tự xem là backup hợp lệ.
9. Dọn dữ liệu test theo owner và security policy.

**Tiêu chí đạt:** backup được kiểm chứng bằng restore/query, không chỉ có một file snapshot tồn tại.

### 19.1. Biểu mẫu báo cáo lab

~~~text
Lab ID:
Cluster / namespace / owner:
Prometheus build/mode / storage type:
PVC/StorageClass / mountpoint:
Workload samples/s and series count:
Baseline WAL/head/blocks sizes:
Compaction duration/failures:
Filesystem bytes/inodes:
Startup/replay timeline:
Query sample timestamps / alerting state:
Injected condition and safety bound:
Action taken / rollback:
Data loss or RPO evidence:
Outcome: PASS / FAIL / INCONCLUSIVE
Cleanup and artifacts (redacted):
~~~

**INCONCLUSIVE không được coi PASS.** Nếu không đủ IOPS quota, chưa có backup hoặc không thể truy cập CSI metrics, ghi rõ giới hạn test thay vì sửa production để “cứu” bài lab.

## 20. Câu hỏi tự đánh giá và đáp án

### Câu 1 — Vì sao disk usage có thể vượt retention.size?

Prometheus đặt retention size 400 GiB trên PVC 500 GiB. Disk vẫn có thể gần 100% không?

**Đáp án:** Có. WAL, memory-mapped head chunks, temporary compacted block, filesystem metadata và files ngoài TSDB có thể tăng đột biến. Size retention chỉ xóa persisted blocks theo lifecycle, không là trần tuyệt đối của mọi bytes trong volume.

### Câu 2 — Xóa WAL khi disk đầy?

Bạn thấy `/prometheus/wal` chiếm 30 GiB. Có nên chạy lệnh xóa thư mục này để có chỗ ngay không?

**Đáp án:** Không. WAL chứa dữ liệu head gần đây cần cho crash recovery và remote-write replay; xóa có thể gây mất samples, hỏng startup và RPO.

### Câu 3 — chunks_head có phải cache xóa được?

`chunks_head` có nhiều GiB. Có thể xóa để Prometheus tự dựng lại mà không mất dữ liệu không?

**Đáp án:** Không xem là cache tùy tiện. Đây là memory-mapped head chunks và thuộc TSDB lifecycle; phải bảo toàn, không xóa trên live database.

### Câu 4 — Time retention xóa theo từng sample?

Retention time 7 ngày, một block 24h có sample mới nhất 6 ngày 23h trước. Prometheus có xóa phần samples cũ hơn 7 ngày trong block không?

**Đáp án:** Không xóa nửa block theo cách đó. Time-based block cleanup cần toàn bộ block đủ điều kiện hết hạn, nên việc giải phóng xảy ra theo bước.

### Câu 5 — Source và target cùng tồn tại

Một compaction đọc 30 GiB source blocks và tạo 26 GiB block mới. Có cần thêm chỗ trống ngoài 30 GiB source không?

**Đáp án:** Có. Trong thời gian ghi đích, nguồn và đích có thể cùng tồn tại; peak theo ví dụ tới khoảng 56 GiB cho phần đó, chưa tính WAL/head/IO metadata.

### Câu 6 — WAL segment size

Tài liệu Prometheus storage mô tả WAL segments thông thường khoảng bao nhiêu?

**Đáp án:** Khoảng 128 MiB mỗi segment trong mô tả cơ bản; số segment/compaction và format có thể khác theo version/features.

### Câu 7 — Retention mặc định

Không cấu hình time/size retention trên một Prometheus server version phù hợp tài liệu, default time retention thường là gì?

**Đáp án:** 15 ngày khi cả hai không được set theo tài liệu. Nếu cấu hình size/time riêng hoặc dùng build/version khác, kiểm tra effective retention thực.

### Câu 8 — Size retention xóa WAL để giữ limit?

Khi tổng bytes vượt size retention, Prometheus có xóa trực tiếp WAL/checkpoint để về dưới ngưỡng không?

**Đáp án:** Không theo cách xóa từng WAL để cưỡng chế. WAL/head chunks được tính trong size nhưng chỉ các persisted blocks là đối tượng deletion cho size retention.

### Câu 9 — Retention đủ 100% PVC?

Vì workload ổn định, có nên đặt `retention.size` bằng dung lượng PVC để tận dụng tối đa không?

**Đáp án:** Không. Phải dự trù WAL/head và compaction temporary peak. Tài liệu gợi ý retention size khoảng tối đa 80–85% disk làm điểm khởi đầu, có thể cần buffer lớn hơn.

### Câu 10 — Tính compression sample bytes

Với 180.000 samples/s, 10 ngày và 1,5 bytes/sample, compressed sample payload khoảng bao nhiêu?

**Đáp án:** 180.000 × 864.000 × 1,5 = 233.280.000.000 bytes ≈ 217,3 GiB. Chưa bao gồm index, WAL/head/temp và buffer.

### Câu 11 — Volume capacity không đồng nghĩa IOPS

PVC được tăng từ 200 GiB lên 500 GiB, compaction vẫn chậm. Vì sao?

**Đáp án:** Có thể IOPS/throughput, CPU, memory/cardinality hoặc storage latency là bottleneck; tăng bytes không nhất thiết thay đổi performance tier.

### Câu 12 — `df` hay `du`?

`df` báo 100% nhưng `du` cộng files chỉ 70%. Có thể là do lỗi tính toán của Prometheus không?

**Đáp án:** Chưa chắc. Deleted-but-open files, filesystem reserved blocks/metadata, snapshots, mount boundaries hoặc thin provisioning có thể tạo chênh; kiểm tra đúng filesystem và owner.

### Câu 13 — Inode exhaustion

`df -h` còn 50 GiB, `df -i` báo 100% used. Prometheus có thể gặp ENOSPC không?

**Đáp án:** Có. Filesystem có thể không tạo file mới khi inodes hết dù còn bytes; xem file-count pattern và storage/fs configuration.

### Câu 14 — Readonly filesystem

Prometheus báo `read-only file system` thay vì ENOSPC. Nên thay retention trước không?

**Đáp án:** Không. Kiểm tra filesystem remount, device/CSI/kernel I/O errors và permissions; đây là tầng storage.

### Câu 15 — Compaction counter tăng

`prometheus_tsdb_compactions_total` tăng. Có chứng minh mọi compaction thành công không?

**Đáp án:** Không hoàn toàn chỉ từ counter thực hiện; kiểm tra `compactions_failed_total`, logs và block lifecycle.

### Câu 16 — Compaction duration p95

Một histogram có hai compactions trong 6 giờ. p95 có đáng dùng làm performance SLO chính không?

**Đáp án:** Rất nhiễu do ít observations. Xem count/log durations riêng, block size, I/O và baseline theo chu kỳ dài hơn.

### Câu 17 — Compaction slow nhưng không fail

Compaction chạy lâu, block đích tăng kích thước và disk I/O vẫn hoạt động. Có phải process bị treo không?

**Đáp án:** Chưa. Có thể slow but progressing. Phải quan sát tiến triển và resource constraints trước khi restart.

### Câu 18 — Tombstones có giải phóng ngay?

Dùng Admin API delete_series xong, disk bytes sẽ giảm ngay chứ?

**Đáp án:** Không. Đây là logical deletion; cleaning/rewrite có chi phí compaction/I/O và có thể cần temporary space.

### Câu 19 — NFS/EFS cho TSDB local

Có thể dùng shared NFS/EFS làm writable storage cho hai Prometheus replicas không?

**Đáp án:** Không. Prometheus docs cảnh báo NFS/EFS không được hỗ trợ cho local TSDB do rủi ro corruption; hai replicas phải có storage độc lập.

### Câu 20 — Source của series churn

`head_series` tăng ít nhưng `head_series_created_total` rate rất cao. Chỉ số nào cảnh báo?

**Đáp án:** Churn cao: series mới được tạo và loại liên tục, tạo WAL/index/CPU pressure dù số active series gần ổn định.

### Câu 21 — Instrumentation với trace_id

Ứng dụng gắn `trace_id` vào metrics label để liên kết request. Có an toàn cho TSDB không?

**Đáp án:** Thường không. Mỗi trace tạo giá trị label mới, cardinality tăng vô hạn; dùng logs/traces hoặc exemplars theo thiết kế thay vì label trên mọi time series.

### Câu 22 — Write relabel giảm local TSDB?

Cấu hình `write_relabel_configs` drop high-cardinality metric trên remote_write có xóa series đó trong TSDB local không?

**Đáp án:** Không. Nó lọc trên đường gửi remote; muốn giảm local ingest phải sửa instrumentation hoặc scrape/metric relabel/filter policy thích hợp.

### Câu 23 — Startup lâu vì WAL replay

Log liên tục `WAL segment loaded segment=N maxSegment=M` và segment tăng. Có nên kill ngay vì startup đã hơn 3 phút?

**Đáp án:** Không chỉ vì số phút. Đây có thể là replay đang tiến triển; so với baseline/budget, CPU/I/O, probe và failure logs.

### Câu 24 — Replay duration metric

`prometheus_tsdb_data_replay_duration_seconds` có đo progress khi Pod chưa expose /metrics không?

**Đáp án:** Không. Đây là tổng thời gian replay ở lần startup đã hoàn tất/được expose; cần logs và external monitor khi Pod đang khởi động.

### Câu 25 — Liveness vs startupProbe

Probe kill Prometheus ở giây thứ 60, nhưng WAL replay thường cần 7 phút. Nên làm gì?

**Đáp án:** Thiết kế startupProbe đủ measured replay time + margin để liveness không kill trước khi startup; đồng thời giữ deadline hữu hạn để phát hiện treo thật.

### Câu 26 — Pod Pending do PVC

Pod ở ContainerCreating vì volume chưa attach. Nên debug WAL replay trước không?

**Đáp án:** Không. Prometheus chưa start. Kiểm tra Kubernetes Events/CSI/StorageClass/PV trước.

### Câu 27 — OOMKilled khi replay

Prometheus bị OOMKilled lúc replay WAL. Thay disk retention có chắc sửa không?

**Đáp án:** Không. Kiểm tra memory limit/head series/Go heap/CPU/IO; giảm cardinality và sizing RAM, retention chỉ ảnh hưởng các blocks cũ theo policy.

### Câu 28 — WAL corrupted

Log có checksum corruption trong WAL. Có được xóa thư mục wal ngay để khởi động nhanh không?

**Đáp án:** Không. Lưu log/bằng chứng, xác minh backup/RPO, thử repair/restore trên bản sao và chỉ loại corrupted data như last resort có phê duyệt.

### Câu 29 — PVC requested khác filesystem

PVC spec yêu cầu 500Gi, status capacity đã 500Gi nhưng `df` trong Pod vẫn 200Gi. Có thể kết luận Prometheus giữ cache cũ không?

**Đáp án:** Không. Có thể filesystem expansion chưa hoàn thành hoặc CSI driver yêu cầu Pod restart/online resize. Xem PVC Events/driver và đo trong Pod.

### Câu 30 — Đổi volumeClaimTemplate

Sửa `Prometheus.spec.storage.volumeClaimTemplate` có bảo đảm tự resize mọi PVC đã tạo không?

**Đáp án:** Không. Cần quy trình resize PVC existing, xét StatefulSet immutability và Operator/CSI semantics.

### Câu 31 — HA replica khỏe che lỗi

Grafana HA-dedup vẫn có data nhờ Prometheus B, nhưng A disk full. Có thể kết luận monitoring cluster healthy không?

**Đáp án:** Không. Đã mất redundancy; cần alert/giám sát per-PVC/per-instance và sửa A trước khi B gặp sự cố.

### Câu 32 — Agent Mode

Một Prometheus Agent bị WAL disk full. Có nên dùng `--storage.tsdb.retention.size` và compaction rule của server để sửa?

**Đáp án:** Không. Agent có WAL/buffering/retention riêng như `--storage.agent.*` theo version, không có đầy đủ TSDB blocks/query/rules server.

### Câu 33 — Remote write có phải backup?

Prometheus remote_write gửi 2xx nhưng chưa đối soát latest samples. Có thể xóa local WAL vì remote đã backup hết không?

**Đáp án:** Không. HTTP transport success không chứng minh mọi samples/ranges đã query được, và WAL còn phục vụ head recovery/remote replay.

### Câu 34 — Block age và deletion

Bạn thấy block ULID cũ trên disk. Có thể xóa thủ công chỉ dựa ngày trong tên/thời gian filesystem không?

**Đáp án:** Không. Cần kiểm tra `meta.json`, retention toàn block, backup và TSDB ownership; Prometheus tự quản lý lifecycle.

### Câu 35 — promtool analyze trên live disk nghẽn

Có nên chạy `promtool tsdb analyze` toàn bộ live PVC đang bão hòa I/O không?

**Đáp án:** Không mặc định. Ưu tiên snapshot/offline copy và có I/O budget; tool có thể nặng, làm tình hình xấu thêm.

### Câu 36 — Predict_linear chắc chắn?

`predict_linear(free_bytes[6h],4h) < 0` firing sau compaction. Có chắc disk sẽ đầy trong 4 giờ?

**Đáp án:** Không. Linear extrapolation bị ảnh hưởng block cleanup/compaction sawtooth, cần phối hợp absolute headroom, growth và manual diagnosis.

### Câu 37 — Retention flags vs YAML

Prometheus release mới có `storage.tsdb.retention.size` trong config file, nhưng một guide cũ chỉ dùng flag. Có nên áp cả hai không kiểm tra?

**Đáp án:** Không. Phải kiểm tra version/changelog/effective config, field precedence và Operator/Helm schema.

### Câu 38 — Remote receiver healthy, local disk vẫn đầy

Remote backend query có data, nhưng local Prometheus disk vẫn full. Có thể tự động xóa local TSDB không?

**Đáp án:** Không. Local TSDB còn phục vụ scrape/WAL/rules/query và remote data có thể chưa đầy đủ. Cần retention/storage sizing, backup/restore và RPO review.

### Câu 39 — Snapshot có là backup hoàn tất?

CSI snapshot tạo thành công nhưng chưa từng thử restore. Có được xem là RPO đã kiểm chứng không?

**Đáp án:** Không. Phải restore trên môi trường riêng và query datasets/ranges để chứng minh consistency, coverage và RPO thực.

### Câu 40 — Khi đóng incident

Pod Ready, `up=1` và disk còn 25 GiB trên PVC 500 GiB. Có nên đóng incident disk full không?

**Đáp án:** Chưa đủ. 25 GiB chỉ 5%, có thể thiếu buffer cho compaction; phải xem WAL/head/peak, compaction thành công, retention, query/alert/remote delivery và RPO data gaps.

## 21. Checklist production và điều kiện đóng sự cố

### Đúng nguồn dữ liệu, đúng phiên bản

- [ ] Xác định Prometheus server hay Agent Mode, version/build và config source.
- [ ] Xác định cluster, namespace, Prometheus CR, Pod, replica, shard và storage path.
- [ ] Lưu mốc thời gian bắt đầu, workload/release gần nhất, severity và SLO bị ảnh hưởng.
- [ ] Đối chiếu Helm values, rendered manifest, live Prometheus CR và Pod args/config.
- [ ] Khi đổi TSDB retention, kiểm tra version hỗ trợ CLI flags hay config YAML, precedence và reload behavior.
- [ ] Biết remote-write sender, Agent WAL và local TSDB server có cách xử lý storage khác nhau.

### Disk, inodes và filesystem

- [ ] Đã dùng `df -hT` trên chính `storage.tsdb.path`, không nhầm node rootfs.
- [ ] Đã dùng `df -i` để loại trừ inode exhaustion.
- [ ] Đã xác nhận mount source/fstype và filesystem suitability.
- [ ] PVC requested, status capacity và filesystem usable bytes đã được đối chiếu.
- [ ] Biết `du` khác `df` có thể do deleted-open files/snapshots/reserved blocks.
- [ ] Đã phân loại WAL, checkpoints, `chunks_head`, persisted blocks và files ngoài TSDB.
- [ ] Không quét `du/find` liên tục khi disk đã bão hòa.
- [ ] Có node/CSI metrics cho throughput, IOPS, iowait, latency, quota/throttling.
- [ ] Có kế hoạch dọn log/tmp/backup ngoài TSDB **sau xác minh owner**, không xóa data TSDB.
- [ ] Không đặt retention.size bằng 100% PVC.

### TSDB, compaction và retention

- [ ] Hiểu head/WAL/mmap chunks không phải cache tự do xóa.
- [ ] Hiểu compaction có source + destination coexistence và cần temporary headroom.
- [ ] Có budget peak WAL/chunks_head/compaction cùng emergency free space.
- [ ] Có metrics `compactions_failed_total`, duration histogram và populating-block gauge.
- [ ] Đã phân biệt compaction chậm nhưng tiến triển với compaction failed/stuck.
- [ ] Biết time retention chỉ xóa block khi hoàn toàn hết hạn.
- [ ] Biết size retention xóa persisted blocks, không xóa WAL/chunks_head trực tiếp để cưỡng chế limit.
- [ ] Không kỳ vọng thay retention xóa data ngay trong vài giây.
- [ ] Biết retention theo blocks khiến disk thay đổi theo từng nấc.
- [ ] Với corruption/tombstones, có snapshot/copy trước khi dùng công cụ rewrite.
- [ ] Không bật Admin API/delete_series/clean_tombstones như chữa ENOSPC mặc định.
- [ ] Không tắt compaction lâu dài chỉ để giảm CPU mà không tính hậu quả block growth.

### Cardinality, ingestion và tài nguyên

- [ ] Có baseline `head_series`, `series_created_total` và samples appended/s.
- [ ] Đã xem labels mới sau deploy, đặc biệt request_id/user_id/trace_id/raw URL.
- [ ] Đã rà soát metric types, classic/native histogram data size và exporters.
- [ ] Đã phân biệt active head series cao với churn cao nhưng series count ổn định.
- [ ] Metric relabel/target selection có policy rõ, không làm mất SLO metrics.
- [ ] Không dựa vào write relabeling để giảm local TSDB cost.
- [ ] Query/rule p95, disk contention và CPU throttling có được quan sát.
- [ ] Scrape interval và target count phù hợp SLA/retention budget.
- [ ] Không dàn đều capacity dựa trên cluster aggregate rồi bỏ qua shard quá tải.

### Startup/replay, probes và HA

- [ ] Có startup timeline qua block scan, mmap head, checkpoint, WAL segments và Ready.
- [ ] Đã kiểm tra WAL replay tiến triển hay đứng vì lỗi.
- [ ] Phân biệt OOMKilled, liveness kill, failed readiness, Pending PVC và process exit.
- [ ] startupProbe có measured budget/upper bound, không quá ngắn hay vô hạn.
- [ ] Liveness/readiness kiểm tra đúng endpoints và không kill sớm.
- [ ] Không khởi động lại toàn HA pair/shard replicas cùng lúc.
- [ ] Mỗi HA replica có local TSDB riêng, không share writable data path.
- [ ] Có monitor độc lập khi Prometheus self-metrics biến mất trong startup.
- [ ] Không xóa WAL/chunks_head để tăng tốc restart.
- [ ] Sau Ready đã test targets, queries, rules và remote_write chứ không chỉ liveness.

### Backup, bảo mật và phục hồi

- [ ] Có backup/snapshot policy phù hợp TSDB write semantics.
- [ ] Restore đã được diễn tập trên clone/Pod khác, không chỉ tồn tại snapshot artifact.
- [ ] Đã xác nhận backup/remote backend cover thời gian nào và RPO cụ thể.
- [ ] Không nhầm remote HTTP 2xx với data đầy đủ ở query layer.
- [ ] Corrupted WAL/block được điều tra từ logs/metadata, không xóa tùy tiện.
- [ ] Any last-resort data deletion cần approval, recorded lost time range và owner.
- [ ] Không mở Admin API hay TSDB paths trên public network để sửa nhanh.
- [ ] Logs/artifacts được redact credentials/PII và protected theo retention/security policy.
- [ ] Có phương án rollback cho Helm/Operator, PVC migration và version incompatibility.

### Alerting, dashboard và nghiệm thu

- [ ] Có disk free bytes/% và inode headroom alerts trên đường độc lập.
- [ ] Có compaction failure, WAL corruption, head series churn và Pod restart alerts.
- [ ] Có no-data inventory guard khi Prometheus không còn export metrics.
- [ ] Forecast time-to-full không được dùng như oracle duy nhất.
- [ ] Grafana có per-PVC/per-Pod/per-shard views, không chỉ HA-dedup query tổng.
- [ ] Target mới được scrape và ít nhất một business metric có timestamp mới.
- [ ] Rule/alert groups được load và evaluation healthy.
- [ ] Remote write lag/errors được theo dõi khi restart/replay.
- [ ] Disk còn đủ temporary headroom qua ít nhất một chu kỳ compaction đại diện.
- [ ] Không còn ENOSPC/EIO/EROFS/permission errors mới.
- [ ] Data gaps và RPO đã được kiểm kê, không tuyên bố zero-loss thiếu bằng chứng.
- [ ] On-call/Storage/Platform owners thống nhất root cause, change, rollback và hậu kiểm.

**Tóm lược:** Ba triệu chứng “ổ đĩa đầy”, “compaction chậm” và “khởi động lâu” đều liên quan đường lưu trữ, nhưng cần chẩn đoán tại đúng tầng. **Đừng xóa WAL/chunks_head/ULID blocks để xử lý một cảnh báo disk**. Hãy phân biệt filesystem bytes và inodes, kiểm tra TSDB head/cardinality, đo compaction I/O và temporary space, theo dõi WAL replay tiến triển, đánh giá PVC/CSI và thiết kế retention có headroom. Sự cố chỉ thực sự khép lại khi **Prometheus ingest, query, alerting và remote write** phục hồi với dữ liệu đúng, storage ổn định và RPO đã được xác nhận.

## 22. Tài liệu tham khảo

- [Prometheus — Storage: WAL, blocks, compaction, retention, snapshots và corruption recovery](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — Configuration: storage.tsdb.retention và các trường reloadable theo release](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — CLI flags, storage.tsdb và storage.agent](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/)
- [Prometheus — promtool tsdb list/analyze và debug utilities](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
- [Prometheus — HTTP API: status/config, tsdb status và Admin API](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus — Query functions: rate, increase, predict_linear, histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Remote write tuning: WAL, queue buffering và replay constraints](https://prometheus.io/docs/practices/remote_write/)
- [Prometheus — Prometheus Mixin alerts: TSDB compactions, reloads và storage](https://github.com/prometheus/prometheus/blob/main/documentation/prometheus-mixin/alerts.libsonnet)
- [Prometheus source — TSDB compactor metrics](https://github.com/prometheus/prometheus/blob/main/tsdb/compact.go)
- [Prometheus source — TSDB manager, retention và compaction failure counters](https://github.com/prometheus/prometheus/blob/main/tsdb/db.go)
- [Prometheus source — TSDB head/WAL replay metrics và behavior](https://github.com/prometheus/prometheus/blob/main/tsdb/head.go)
- [Prometheus Operator — API Reference: Prometheus storage volumeClaimTemplate](https://prometheus-operator.dev/docs/api-reference/api/)
- [Prometheus Operator — Troubleshooting: Operator reconciliation và generated config](https://prometheus-operator.dev/docs/platform/troubleshooting/)
- [Kubernetes — Persistent Volumes, CSI expansion và filesystem resize](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
- [Kubernetes — StorageClasses, allowVolumeExpansion và reclaim policies](https://kubernetes.io/docs/concepts/storage/storage-classes/)
- [Kubernetes — Pod probes: startup/liveness/readiness semantics](https://kubernetes.io/docs/concepts/workloads/pods/probes/)
- [Kubernetes — Configure liveness, readiness and startup probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Kubernetes — Resource management for Pods/containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)
- [Grafana Labs — Prometheus monitoring and alerting integrations](https://grafana.com/docs/grafana/latest/datasources/prometheus/)
