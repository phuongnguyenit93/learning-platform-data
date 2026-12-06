# Giới hạn ổ đĩa cục bộ, hệ tệp dùng chung và việc chạy nhiều tiến trình

## Mục tiêu bài học

Prometheus có một **TSDB cục bộ** (time series database) tối ưu để ghi các mẫu metrics liên tục và truy vấn PromQL. Thiết kế này mang lại hiệu suất tốt nhưng không phải là một cơ sở dữ liệu phân tán với nhiều writer cùng sửa một thư mục. Khi triển khai lên máy ảo, Docker hay Kubernetes, ba lựa chọn thường bị nhầm là:

1. **Dung lượng đĩa:** đặt retention 200 GiB có bảo đảm đĩa 200 GiB không đầy không?
2. **Hệ tệp:** có thể dùng NFS, EFS, một PVC RWX hoặc một thư mục mạng để nhiều máy cùng thấy dữ liệu không?
3. **Tiến trình:** có thể chạy hai Prometheus đồng thời cùng `--storage.tsdb.path` để làm HA hoặc tăng tốc query không?

Câu trả lời ngắn là: **retention không bảo đảm trần cứng cho tổng dung lượng**, **NFS/EFS không được Prometheus hỗ trợ làm local TSDB**, và **mỗi TSDB directory chỉ có một tiến trình Prometheus writer**. Muốn HA, dùng hai TSDB độc lập; muốn giữ dữ liệu lâu hoặc truy vấn hợp nhất, xem xét các thành phần remote storage/query chuyên dụng thay vì cùng mở một thư mục TSDB.

Bài này thuộc chương **TSDB** của module **OBSERVABILITY_METRICS_PROMETHEUS**, trong chuỗi học vận hành Prometheus từ scrape, discovery, relabeling, PromQL, recording/alerting rules đến TSDB, Grafana và xử lý hiệu năng/cardinality. Mục tiêu không chỉ là nhớ một câu “đừng dùng NFS” mà là **hiểu cơ chế hỏng**, **định cỡ ổ**, **chọn PVC hợp lệ**, **tránh hai writer**, **sao lưu/phục hồi có kiểm chứng** và **quan sát dấu hiệu đĩa sắp đầy**.

Sau bài học, bạn có thể:

- Vẽ được vòng đời sample qua **Head, WAL, mmap chunks, persistent blocks và compaction**.
- Phân biệt giới hạn `retention.time` với `retention.size`, nguyên tắc **whichever triggers first**, và vì sao dọn block không lập tức giải phóng WAL.
- Ước lượng dung lượng bằng **samples/s × thời gian lưu × bytes/sample** rồi cộng budget cho index/metadata/WAL/Head/compaction.
- Giải thích vì sao **local POSIX filesystem** được khuyên dùng; biết NFS/EFS nằm ngoài phạm vi hỗ trợ và phân biệt network *block device* với network *filesystem*.
- Hiểu **lockfile không phải giải pháp HA**, tại sao `--storage.tsdb.no-lockfile` không được dùng để cho phép hai writers.
- Thiết kế HA Prometheus trong VM/Docker/Kubernetes: **mỗi replica một data directory/PVC**, cùng scrape targets nhưng không chia sẻ dữ liệu ghi.
- Đánh giá `ReadWriteOnce` (RWO) và `ReadWriteOncePod` (RWOP) mà không nhầm access mode với bảo đảm an toàn file-level.
- Dùng snapshot, backup, restore thử nghiệm; không `rm -rf` WAL hoặc block dưới áp lực đĩa mà không có đánh giá hậu quả.
- Tạo dashboard và alert quan sát free space, inode, tăng trưởng TSDB, thời gian compaction và ingestion.

> **Giới hạn phiên bản:** Prometheus đã thay đổi cách khai báo retention qua các phiên bản. Tài liệu hiện hành có `storage.tsdb.retention` trong `prometheus.yml`; một số phiên bản cũ dùng chủ yếu command-line flags `--storage.tsdb.retention.*`. Luôn kiểm tra `prometheus --version` và `prometheus --help` với binary thực tế. Các ví dụ có path và metric name phải điều chỉnh theo môi trường, không phải lệnh đã chạy trên production.

## 1. TSDB cục bộ làm được và không làm được điều gì?

### 1.1. Điểm mạnh của TSDB single-node

Một tiến trình Prometheus thu thập metrics và ghi vào TSDB của **chính nó**:

```mermaid
flowchart LR
    A["Targets /metrics"] -->|"Scrape"| B["Prometheus server A"]
    B --> C["In-memory Head"]
    B --> D["Write-ahead log WAL"]
    C --> E["Head mmap chunks"]
    C --> F["Immutable blocks + compaction"]
    D -.->|"Crash recovery"| C
    E -.-> F
    F --> G["PromQL, recording rules, Grafana"]
```

Ưu điểm:

- Ghi nhiều time series định kỳ với định dạng nén tối ưu cho timestamp/value.
- Truy vấn theo tên metric và labels ngay trên node.
- Ghi mẫu mới nhanh, compaction ở nền.
- Triển khai đơn giản khi mỗi server chịu một tập workload hoặc có hai replicas HA.

### 1.2. Những gì nó **không** tự cung cấp

Local TSDB không tự cung cấp:

- **Distributed write coordination:** không có dịch vụ đồng thuận để cho nhiều Prometheus sửa chung một TSDB.
- **Shared-disk database clustering:** không có chế độ nhiều writers cùng mở `/prometheus`.
- **Automatic synchronous replication:** dữ liệu trên ổ A không tự đồng bộ sang ổ B.
- **Disk-independent durability:** ổ lỗi, mất host hoặc mất PVC có thể làm mất dữ liệu local chưa được sao lưu/remote write.
- **Automatic multi-node query aggregation:** hai data directories trên hai server không tự hiện thành một TSDB duy nhất.

Đó là những giới hạn **kiến trúc**, không phải chỉ là thông số `retention` chưa đặt đủ cao.

### 1.3. Bảng các kiến trúc hợp lệ và không hợp lệ

| Kiến trúc | Có nên dùng? | Lý do |
|---|---|---|
| Một Prometheus, local ext4/XFS trên đĩa riêng | **Có** | Một writer, filesystem local phù hợp; cần backup và capacity. |
| Hai Prometheus, mỗi máy có data dir riêng | **Có** | HA ở tầng thu thập, không chia sẻ state TSDB. |
| Hai Prometheus cùng ghi `/var/lib/prometheus` trên NFS | **Không** | Shared writes + NFS không được hỗ trợ; nguy cơ corruption. |
| Hai container trên cùng host mount writable cùng một hostPath TSDB | **Không** | Vẫn là hai writers cùng dữ liệu, dù không qua mạng. |
| Một Prometheus dùng NFS/EFS làm data dir | **Không được hỗ trợ** | Nguy cơ filesystem semantics không phù hợp, không phụ thuộc số writer. |
| Một Prometheus trên PVC block volume được format ext4/XFS | **Có điều kiện** | Kiểm tra driver, POSIX semantics, IOPS, latency, quyền sở hữu. |
| Hai Prometheus mỗi pod một PVC độc lập, query qua tầng HA/global | **Có** | Phân tách writers; dùng query dedup khi cần. |
| Prometheus remote_write sang remote TSDB | **Có điều kiện** | Giải quyết lưu trữ/retention tùy backend; local WAL vẫn cần đĩa. |

**Phân biệt:** “cùng loại storage backend” không đồng nghĩa “cùng thư mục”. Hai PVC tách biệt có thể cùng dùng một storage class vật lý nhưng vẫn là hai TSDB độc lập.

## 2. Bên trong data directory: vì sao đĩa có nhiều phần khó dự toán?

### 2.1. Cấu trúc điển hình trên đĩa

Một ví dụ minh họa (tên ULID khác nhau ở mỗi nơi):

```text
/var/lib/prometheus/
├── wal/
│   ├── 000000124
│   ├── 000000125
│   ├── 000000126
│   └── checkpoint.000000122/
├── chunks_head/
│   ├── 000001
│   └── 000002
├── 01JEXAMPLEBLOCKAAAAAAAAAAA/
│   ├── chunks/
│   │   ├── 000001
│   │   └── 000002
│   ├── index
│   ├── meta.json
│   └── tombstones
├── 01JEXAMPLEBLOCKBBBBBBBBBBB/
│   ├── chunks/
│   ├── index
│   └── meta.json
└── lock
```

Đây là **cây thư mục mô phỏng**, không phải output thực từ máy của người học. Một số versions có thêm `wbl/`, snapshots, metadata/temporary directories và các tập tin khác. Không viết script tự xóa các đường dẫn bằng cách suy từ cây ví dụ.

### 2.2. Head: dữ liệu đang được ingest

**Head** giữ các time series mới và các cấu trúc chỉ mục trong memory, đồng thời dùng **memory-mapped head chunks** dưới `chunks_head/` khi cần. Head không tương đương một persistent block độc lập đã đóng.

Khi Prometheus restart, hệ thống cần phục hồi Head bằng WAL/checkpoint và các thành phần tương ứng. Với số lượng series lớn, phục hồi Head có thể tốn thời gian, RAM và I/O — đặc biệt sau sự cố.

### 2.3. WAL: khả năng phục hồi sau crash

**Write-ahead log (WAL)** giúp bảo vệ các mẫu chưa thành persistent block. Dữ liệu trong `wal/` thường **kém nén hơn** dữ liệu trong blocks, nên không dùng kích cỡ cuối cùng của blocks để suy chính xác WAL.

Theo tài liệu Prometheus:

- WAL được chia thành segments, thường khoảng **128 MiB** mỗi segment theo định dạng/phiên bản.
- Có ít nhất một số segments được giữ lại; một server nhiều ingestion có thể giữ **nhiều hơn ba segments**.
- WAL/checkpoints có thể tăng tạm thời trong những giai đoạn compaction và checkpoint.
- WAL không phải một “log tùy ý” có thể xóa để dọn nhanh; xóa sẽ ảnh hưởng khả năng replay và có thể làm mất khoảng dữ liệu mới nhất.

### 2.4. Persistent blocks: dữ liệu đã được đóng

Prometheus ban đầu ghi các blocks có khoảng thời gian **xấp xỉ hai giờ**, sau đó compaction thành các blocks dài hơn. Một block có:

- `chunks/`: samples nén.
- `index`: ánh xạ series, nhãn và postings để truy vấn.
- `meta.json`: metadata về block, min/max time, compaction.
- `tombstones` khi có các khoảng dữ liệu được đánh dấu xóa logic.

Blocks thường được coi là **bất biến** trong đường ghi thông thường; compaction tạo blocks mới rồi thay thế blocks nguồn một cách có điều phối. Không copy hoặc di chuyển các thư mục block bằng tay khi Prometheus đang ghi nếu chưa có quy trình an toàn.

### 2.5. Compaction: dữ liệu nguồn và dữ liệu đích cùng tồn tại tạm thời

```mermaid
flowchart TB
    A["Block A ~2h"] --> C["Compaction tạo Block ABC lớn hơn"]
    B["Block B ~2h"] --> C
    D["Block C ~2h"] --> C
    C --> E["Verify/atomic publish"]
    E --> F["Dọn các blocks nguồn theo chu trình"]
```

Trong lúc compaction:

1. Blocks cũ vẫn còn để truy vấn.
2. Block đích đang được ghi thêm, chiếm **dung lượng tạm**.
3. Chỉ sau khi block đích hợp lệ và cleanup thực hiện, dung lượng nguồn mới có thể được giải phóng.

Vì thế có thể xảy ra **đĩa đầy dù kích cỡ blocks sau compaction tưởng vẫn trong retention size**. Retention cleanup và compaction cũng không xảy ra đúng vào từng giây theo ý muốn của người vận hành.

## 3. Retention theo thời gian và theo dung lượng **không phải disk quota**

### 3.1. Hai chính sách giữ dữ liệu

Prometheus hỗ trợ hai cách giới hạn retention:

| Cơ chế | Đầu vào | Ý nghĩa | Không bảo đảm |
|---|---|---|---|
| **Time retention** | `30d`, `15d`… | Dữ liệu cũ được loại theo tuổi của blocks. | Không bảo đảm giữ **đúng đủ** 30 ngày khi size retention đã chạm; không bảo đảm byte usage. |
| **Size retention** | `200GB`, `512MB`… | Giới hạn nhắm đến dung lượng lưu trữ TSDB theo quy tắc dọn persistent blocks. | **Không phải hard cap** cho tổng `df` của filesystem. |

Khi cả hai cùng được đặt, **điều kiện nào chạm trước thì thúc đẩy việc xóa blocks cũ**. Đây là câu “whichever triggers first” trong tài liệu Prometheus Storage.

Ví dụ:

```text
Time retention:   30 ngày
Size retention:   200 GiB (giới hạn được cấu hình)
Tăng trưởng:      ingest tăng mạnh trong tuần
Kết quả:          có thể chỉ giữ khoảng 12 ngày vì size giới hạn trước
```

Không được cam kết với team SRE rằng dữ liệu “luôn có lịch sử 30 ngày” khi chỉ dựa vào `retention.time=30d` mà size retention cũng được kích hoạt và nguồn metrics biến động.

### 3.2. Ví dụ cấu hình Prometheus hiện hành

Các phiên bản Prometheus mới hỗ trợ cấu hình retention runtime-reloadable ở `prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 1m

storage:
  tsdb:
    retention:
      time: 30d
      size: 200GB

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets:
          - localhost:9090
```

**Ví dụ này dành cho phiên bản đã hỗ trợ `storage.tsdb.retention`**. Trên binary cũ không hỗ trợ các trường đó, `promtool check config` sẽ báo lỗi. Nên test:

```bash
prometheus --version
promtool check config /etc/prometheus/prometheus.yml
```

Đường dẫn local TSDB thường vẫn được khai báo bằng **flag** (không phải mục `storage.tsdb.path` trong YAML):

```bash
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/var/lib/prometheus
```

Theo **tài liệu command-line hiện hành**, các flags `--storage.tsdb.retention.time` và `--storage.tsdb.retention.size` đã được đánh dấu **deprecated** để ưu tiên cấu hình retention trong YAML. Tuy nhiên chúng vẫn có thể xuất hiện trong deployment cũ:

```bash
# Ví dụ kiểu cấu hình phổ biến ở phiên bản cũ.
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/var/lib/prometheus \
  --storage.tsdb.retention.time=30d \
  --storage.tsdb.retention.size=200GB
```

**Không trộn tùy tiện cấu hình mới và flags cũ.** Kiểm tra precedence theo version; ở các versions mới, YAML retention có thể được ưu tiên hơn deprecated flags. Đối chiếu Status → Configuration và command-line runtime thực tế.

### 3.3. `200GB` là dung lượng nào?

Theo tài liệu Storage:

- Khi tính giới hạn retention size, **WAL và memory-mapped head chunks được tính trong tổng kích cỡ TSDB**.
- Nhưng cơ chế retention **chỉ dọn các persistent blocks** để đáp ứng giới hạn.
- Nếu chỉ WAL + `chunks_head` và các thành phần chưa thể dọn đã vượt ngưỡng, retention **không thể xóa Head hiện tại để “ép” xuống giới hạn**.
- Trong một đợt compaction, blocks nguồn và blocks đích có thể **cùng tồn tại tạm**, khiến kích cỡ trên đĩa cao hơn size retention.
- Ngoài các thư mục TSDB, cùng filesystem còn có thể chứa OS logs, core dumps, snapshots hoặc volume data khác.

Vì thế:

```text
retention.size=200GB
KHÔNG NGHĨA: df -h /var/lib/prometheus luôn <= 200GB
KHÔNG NGHĨA: Prometheus sẽ dừng ghi đúng khi filesystem còn 0 bytes free
KHÔNG NGHĨA: WAL và Head được xóa khi gần chạm 200GB
```

**Kết luận:** `retention.size` là một **chính sách dọn block dựa trên kích cỡ**, không phải cgroup filesystem quota, không phải quota của PVC, không phải hard safety fuse bảo vệ mọi thành phần TSDB.

### 3.4. Retention theo thời gian xóa **nguyên block**

Một block cần **hết hạn hoàn toàn** mới có thể bị dọn do time retention. Nếu một block chứa dữ liệu từ 10:00 tới 12:00 và cutoff retention ở 11:30, Prometheus không xóa nửa block để chỉ giữ phần từ 11:30 trở đi.

Do đó thời điểm oldest sample và dung lượng còn lại thay đổi theo **block boundaries**, chứ không chạy chính xác liên tục từng giây. Tài liệu Storage ghi cleanup expired blocks diễn ra nền và **có thể mất tới khoảng hai giờ** tùy quy trình.

### 3.5. Đặt mặc định retention có khác nhau không?

Nếu không khai báo time hoặc size retention, nhiều phiên bản Prometheus dùng **mặc định 15 ngày**. Nhưng:

- Docker image, Helm chart, Operator hoặc đơn vị vận hành có thể truyền flags.
- Binary version mới có thêm các mục cấu hình reloadable.
- Remote storage có retention riêng, **không bị đồng bộ** với local retention của Prometheus.

Khi chẩn đoán vì sao chỉ còn bảy ngày dữ liệu, phải kiểm tra **effective runtime configuration**, chứ không suy từ mặc định trong docs.

## 4. Chừa khoảng trống: tại sao khuyến nghị chỉ đặt 80–85%?

Tài liệu chính thức Prometheus Storage khuyến nghị, nếu dùng size retention, **đặt mục tiêu không quá khoảng 80–85% dung lượng đĩa cấp cho Prometheus**, để giữ **15–20% buffer** cho compaction và biến động. Đây là **hướng dẫn vận hành**, không phải bảo đảm tuyệt đối phù hợp mọi workload.

### 4.1. Ví dụ volume 250 GiB

Giả sử volume filesystem dành riêng cho Prometheus có **250 GiB usable**.

```text
Capacity:                  250 GiB
Target retention budget:   80% × 250 = 200 GiB
Remaining budget:          50 GiB
```

Mục đích 50 GiB còn lại:

- WAL/checkpoint đang tăng.
- `chunks_head` và Head mmap chunks.
- Compaction temporary blocks.
- Filesystem metadata, snapshot tạm, log và mức tăng ingestion bất thường.
- Dư địa xử lý khẩn cấp trước khi `ENOSPC`.

Trong YAML, đơn vị `GB` ở Prometheus size config được tài liệu diễn giải **theo powers of 2**, khác ký hiệu SI thường dùng ở công cụ cloud. Để tránh nhầm giữa provisioned GB/GiB, hãy so bytes thật mà filesystem và Prometheus báo.

### 4.2. Vì sao 80% vẫn có thể không đủ?

Giả sử trên volume 250 GiB:

```text
WAL + chunks_head peak:       35 GiB
Compaction temporary peak:    30 GiB
Persistent blocks active:    195 GiB
Other files/overhead:         10 GiB
-----------------------------------
Total:                       270 GiB  → vượt 250 GiB
```

Những số trên là **scenario giả định** để thấy rủi ro. Cần phân biệt “blocks active đã nằm trong retention calculation” và “temporary compaction/block duplication cần dự trữ”. Bản thân việc các thành phần cùng chiếm chỗ theo thời điểm peak mới quyết định khả năng hết đĩa.

Vì vậy ngoài khuyến nghị 80–85%, phải đo **peak WAL**, **peak compaction** và tăng trưởng theo giờ/ngày. Với cardinality churn lớn hoặc backend chạy snapshot đồng thời, buffer thực tế cần nhiều hơn 20%.

### 4.3. Dự toán ba ngân sách, không chỉ một con số

| Ngân sách | Câu hỏi | Ví dụ cách đo |
|---|---|---|
| **Sustained storage** | Sau 7/30/90 ngày, blocks chiếm bao nhiêu? | Blocks bytes và actual on-disk usage sau compaction |
| **Transient working set** | Khi compaction/checkpoint/replay/snapshot, peak tăng bao nhiêu? | Max WAL/Head/temporary usage qua nhiều chu kỳ |
| **Safety margin** | Nếu ingestion tăng 2 lần trong một ngày, có đủ thời gian xử lý? | Free disk, inode, thời gian dự báo tới full |

Một ổ được chọn chỉ theo sustained storage thường dễ bị đầy **đúng lúc compaction** hoặc **ngay sau một đợt tăng cardinality**.

## 5. Ước lượng dung lượng từ tốc độ ingest và cardinality

### 5.1. Công thức nền tảng

Prometheus công bố một quy tắc gần đúng:

```text
needed_disk_space ≈ retention_seconds × ingested_samples_per_second × bytes_per_sample
```

Giả định nén on-disk thường khoảng **1–2 bytes/sample** cho workload phù hợp; đây là **ước lượng**, không phải giới hạn trên. Index, metadata, histograms, label churn, exemplar, WAL, filesystem overhead và biến động cardinality làm con số thực khác.

Giả sử:

```text
Active series:             200,000
Scrape interval:           15 seconds
Samples/second:            200,000 / 15 ≈ 13,333
Retention:                 30 × 86,400 = 2,592,000 seconds
Compressed bytes/sample:   2
```

Ước lượng phần samples:

```text
2,592,000 × 13,333 × 2 ≈ 69,118,272,000 bytes
≈ 69.1 GB decimal ≈ 64.4 GiB
```

**Không** kết luận “chỉ cần ổ 65 GiB”. Cần cộng chi phí index/labels/churn, WAL/Head, compaction và buffer, rồi so với retention-time/size thực tế.

### 5.2. Công thức active series chỉ là điểm khởi đầu

Nếu toàn bộ 200.000 series nhận đúng một sample mỗi 15 giây, `series/scrape_interval` giúp dự toán. Nhưng thực tế:

- Một số targets có scrape interval riêng.
- Một exporter tăng số series khi số Pod/jobs thay đổi.
- Metrics có sparse samples hoặc giá trị được phát theo sự kiện.
- Recording rules **ghi thêm time series** lên cùng TSDB.
- Target re-label và metric re-label có thể bỏ một số series trước khi ingest.
- Native histograms có nhiều bucket populations **trong một sample**, không thể định cỡ chỉ bằng giả định “mọi sample cùng 2 bytes”.
- Label churn tạo rất nhiều **series mới trong ngày** dù số active series tức thời không quá lớn; index tăng và Head/GC/replay chịu chi phí.

Do đó lấy tốc độ ingest **đo thực tế qua metrics**, rồi dùng công thức trên để lên capacity plan.

### 5.3. Chỉ số đo thực tế

Ví dụ các metric tự giám sát của Prometheus (tên/labels cụ thể cần kiểm tra trên version đang chạy):

```promql
# Tốc độ ingest samples vào TSDB (samples/s):
rate(prometheus_tsdb_head_samples_appended_total[5m])

# Số series đang ở Head:
prometheus_tsdb_head_series

# Tốc độ series được tạo mới:
rate(prometheus_tsdb_head_series_created_total[5m])

# Kích cỡ persistent blocks đang được Prometheus ghi nhận:
prometheus_tsdb_storage_blocks_bytes
```

Đừng dùng `rate(prometheus_tsdb_head_samples_appended_total[5m])` để kết luận disk bytes/s nếu chưa đo bytes/sample. Đây là **số samples/s**, không phải số bytes mỗi giây.

### 5.4. Dự báo khi cardinality tăng

Giả sử một label `request_id` có 10.000 giá trị mới mỗi phút. Khi một metric vốn có vài trăm bộ nhãn được gắn thêm request ID:

1. Số unique series tăng rất nhanh.
2. Head index, WAL và chi phí compaction tăng.
3. Retention size có thể xóa blocks cũ hơn dự kiến.
4. Thời gian replay WAL sau restart tăng.
5. Queries/recording rules có thể chậm vì bộ nhãn quá lớn.

Giải pháp không phải chỉ tăng `retention.size`; cần sửa **instrumentation**, bỏ các labels cardinality cao hoặc tổng hợp trước ingest nếu không cần phân giải đến user/request.

### 5.5. Scrape interval là đòn bẩy, nhưng có tradeoff

Tăng scrape interval từ 15s lên 30s **có thể** giảm gần một nửa số raw samples/s của các targets liên quan, nhưng cũng:

- Giảm độ phân giải theo thời gian.
- Làm khó phát hiện spike ngắn.
- Yêu cầu kiểm tra cửa sổ `rate`/`irate` đủ raw samples.
- Có thể làm chậm khả năng phát hiện target down hoặc thiếu metric.

Ưu tiên **loại metrics/labels không cần thiết** trước khi làm giảm chất lượng giám sát quan trọng.

## 6. Vì sao Prometheus khuyên dùng **hệ tệp local có POSIX semantics**?

### 6.1. Những thao tác TSDB cần filesystem làm đúng

Một TSDB đang ghi và compaction thường dựa vào những thuộc tính như:

- Ghi và đọc tệp với thứ tự nhất quán theo yêu cầu của database.
- Đồng bộ dữ liệu xuống storage (`fsync` và các cơ chế tương ứng) khi cần đảm bảo bền vững.
- Rename/publish files và directories với semantics đủ đáng tin để tránh nhìn thấy block nửa chừng.
- Tương tác với **memory-mapped files** trong Head/chunks.
- Đọc đồng thời các files có thể được compaction hoặc thay thế theo trình tự có kiểm soát.
- File locking để phát hiện một tiến trình writer khác đang sở hữu data directory.

Filesystem semantics ở từng nền tảng khác nhau. Không nên tự khẳng định rằng “nó cho phép mkdir/cp, vì thế an toàn để TSDB ghi”. Một database cần nhiều thuộc tính hơn **khả năng tạo file**.

### 6.2. NFS và AWS EFS **không được hỗ trợ** cho local TSDB

Tài liệu chính thức Prometheus Storage cảnh báo:

> Non-POSIX compliant filesystems are not supported ... NFS filesystems (including AWS's EFS) are not supported.

Diễn giải bằng tiếng Việt: những hệ tệp không đáp ứng POSIX semantics theo yêu cầu có thể gây **corruption không thể phục hồi**; Prometheus **không hỗ trợ NFS, kể cả Amazon EFS**, làm nơi lưu **local TSDB**.

Vấn đề không chỉ là NFS chậm hay đắt. Ngay cả một NFS server tuyên bố tương thích POSIX ở một số mặt, Prometheus vẫn cảnh báo phần lớn triển khai không bảo đảm các yêu cầu và kết quả có thể không đáng tin.

**Không nên thử “tăng NFS IOPS” để giải quyết một cơ chế đã không được hỗ trợ về tính đúng đắn.**

### 6.3. Shared filesystem khác network-attached block device

| Loại storage | Ví dụ | Đặc tính chính | Đánh giá cho local TSDB |
|---|---|---|---|
| Local filesystem trên ổ/SSD | ext4/XFS trên disk local | Một host quản lý filesystem và I/O | Lựa chọn khuyến nghị khi đáp ứng yêu cầu vận hành. |
| Network **block** volume + filesystem local | EBS-like block device, CSI block volume được format ext4/XFS | Host nhìn thấy một block device, tự mount filesystem | Có thể phù hợp **một writer**; xác minh driver, tính bền vững và latency. |
| Network **filesystem** | NFS mount, AWS EFS | Nhiều clients dùng chung filesystem protocol | **Không được hỗ trợ** cho local TSDB của Prometheus. |
| Distributed shared filesystem | Một số CephFS/SMB/FUSE triển khai | Phụ thuộc semantics/implementation | Không mặc định an toàn; phải đánh giá đúng filesystem, không suy từ khả năng RWX. |
| Object storage | S3-compatible bucket | Object API, không phải POSIX block filesystem | Không mount bucket trực tiếp làm local `data/`; dùng backend/query/shipper thiết kế cho object storage. |
| tmpfs | RAM-backed filesystem | Không bền khi node/container mất | Có thể cho lab ngắn nhưng không phù hợp TSDB cần giữ dữ liệu sau restart. |

Điều then chốt: **storage ở xa không tự động là NFS**. Một block device mạng có thể được mount làm local POSIX filesystem và phục vụ **một writer**; ngược lại, một filesystem có thể truy cập từ nhiều nodes không vì vậy mà tương thích với TSDB.

### 6.4. Vì sao “một writer trên NFS” vẫn không hợp lệ?

Hai rủi ro độc lập:

1. **Nhiều tiến trình cùng ghi** một TSDB → không có cơ chế multi-writer.
2. **Filesystem semantics không được hỗ trợ** → ngay cả **một tiến trình writer** cũng có nguy cơ.

Chỉ sửa số lượng processes xuống 1 **không biến NFS/EFS thành backend được hỗ trợ**. Chỉ chuyển NFS sang block volume nhưng để hai processes chung `data` cũng **không giải quyết multi-writer**.

### 6.5. Câu hỏi kiểm tra một filesystem

Trước khi dùng volume cho Prometheus, yêu cầu đội storage trả lời:

1. Nó là **filesystem mount** qua NFS/SMB/FUSE hay một **block volume** mà Linux mount ext4/XFS?
2. Cơ chế failover có thể làm hai hosts **cùng mount writable** một block filesystem không?
3. CSI driver/hypervisor có bảo đảm single-writer attach/fencing không?
4. Storage latency và IOPS có đáp ứng ingestion + query + compaction không?
5. Provisioned capacity và free bytes có thể quan sát qua Node Exporter/kubelet không?
6. Khi node mất điện giữa compaction, replay WAL và file durability có hành vi nào được hỗ trợ?
7. Backup/snapshot của volume có giữ được một điểm khôi phục nhất quán theo quy trình TSDB không?

Tránh dùng “RWX được mount thành công” làm tiêu chí chấp nhận. Đó chỉ là **access capability**, không phải **database correctness contract**.

## 7. Vì sao **không được chạy nhiều Prometheus writers trên cùng một TSDB directory**?

### 7.1. Lockfile là cơ chế phát hiện, không phải hệ thống phân tán

Khi khởi động với local TSDB, Prometheus thường dùng lock file trong data directory để ngăn hai processes cùng mở cơ sở dữ liệu theo chế độ ghi. Ví dụ:

```text
Process A:
  --storage.tsdb.path=/var/lib/prometheus

Process B:
  --storage.tsdb.path=/var/lib/prometheus

=> Cùng database path: KHÔNG được dùng đồng thời.
```

Process B thường không thể giành lock và khởi động sẽ lỗi. **Đó là một biện pháp bảo vệ có ích**, không phải lỗi cần “lách” để tăng số replicas.

### 7.2. Tại sao hai writers cùng thư mục có thể làm hỏng dữ liệu?

Với hai processes, có thể xảy ra:

- Hai bên cùng ghi series metadata và WAL theo thứ tự riêng.
- Một process thấy block/segment/checkpoint do process khác đang tạo nhưng chưa hoàn tất.
- Cả hai compaction, dọn blocks cũ và cập nhật metadata đồng thời.
- Một process thực hiện retention cleanup trong khi process kia đang query/replay dữ liệu bị thay thế.
- Không có transaction coordinator quyết định một trình tự ghi **duy nhất** cho mọi thay đổi.

Khi đó hậu quả không chỉ là duplicate samples; có thể là **TSDB corruption, startup failure hoặc mất hẳn khoảng dữ liệu**.

### 7.3. Đừng dùng `--storage.tsdb.no-lockfile` để “bật HA”

Prometheus có flag:

```bash
prometheus --storage.tsdb.no-lockfile
```

Trong tài liệu command-line, flag này có nghĩa **không tạo lockfile**. Nó **không**:

- Tạo đồng thuận hoặc leader election giữa các writers.
- Cung cấp distributed WAL.
- Làm NFS/EFS được hỗ trợ.
- Làm TSDB atomic khi hai compactions chạy song song.
- Biến PVC RWX thành database cluster.

**Không dùng flag này chỉ để vượt lỗi “database locked” hoặc để hai Prometheus mở cùng data path.** Nếu gặp lock error, cần xác định writer đang hoạt động, process cũ còn sống, mount path sai hay orchestration đang tạo replica trùng.

### 7.4. Một path trong container không nhất thiết là một directory riêng

Ví dụ hai containers đều có:

```text
Container A: /prometheus  → host /srv/metrics/prometheus
Container B: /prometheus  → host /srv/metrics/prometheus
```

Dù tiến trình ở hai container namespaces riêng, chúng vẫn **ghi chung cùng file trên host**. Dùng Docker Compose replicas hoặc `docker run` với cùng writable bind mount là không an toàn.

Ngược lại:

```text
Container A: /prometheus  → host /srv/metrics/prometheus-a
Container B: /prometheus  → host /srv/metrics/prometheus-b
```

là **hai databases riêng**, phù hợp hơn. Tuy cùng host/storage device có thể vẫn chung failure domain, tính đúng của writes được tách theo directory.

### 7.5. Hai directories con trên cùng filesystem có được không?

Nếu:

```text
/data/prom-a/  ← chỉ Process A ghi
/data/prom-b/  ← chỉ Process B ghi
```

và filesystem là **local, được hỗ trợ**, đây là **hai TSDB độc lập**. Tuy nhiên cả hai cùng dùng một ổ sẽ cạnh tranh I/O, dung lượng và mất dữ liệu đồng thời khi ổ lỗi. HA về **process** không đồng nghĩa HA về **node/disk**.

Nếu đường dẫn con nằm trên **NFS/EFS**, rủi ro unsupported filesystem vẫn tồn tại cho từng process.

### 7.6. Một số process khác có thể **đọc** dữ liệu?

Quy tắc “một writer” áp dụng cho **nhiều Prometheus TSDB writers**. Nó không cấm mọi công cụ hỗ trợ tương tác:

- Prometheus API/PromQL cho phép nhiều **clients** truy vấn server đang chạy; clients **không mở TSDB để ghi**.
- Một số công cụ chuyên dụng như **Thanos sidecar** được thiết kế để đọc metadata/blocks và ship blocks theo giao thức được hỗ trợ khi gắn với Prometheus.
- `promtool tsdb list/analyze` có thể dùng để **kiểm tra** dữ liệu theo cơ chế riêng; không vì thế được phép coi mọi tool mở trực tiếp path dưới concurrent compaction đều an toàn. Khi cần nhất quán tuyệt đối, thao tác trên snapshot hoặc bản sao đã dừng ghi.

Không áp dụng một quy tắc quá rộng kiểu “chỉ được có một process bất kỳ nhìn vào thư mục”, nhưng cũng không coi một tool read-only thành lý do hợp lệ cho **một writer khác**.

### 7.7. Bảng quyết định theo số tiến trình

| Tình huống | Có hợp lệ? | Ghi chú |
|---|---|---|
| 1 Prometheus writer, 1 TSDB path | Có | Thiết kế chuẩn. |
| 2 Prometheus writers, **cùng path** | **Không** | Dễ corruption dù trên local disk. |
| 2 writers, **khác paths local** | Có | Hai TSDB độc lập, muốn query hợp nhất cần tầng khác. |
| 2 writers, **khác paths cùng NFS** | **Không được hỗ trợ** | Chưa giải quyết filesystem semantics. |
| 2 Prometheus ở hai nodes, mỗi node 1 PVC block độc lập | Có | HA collection; cần external labels/dedup. |
| 1 writer, nhiều HTTP query clients | Có | Mọi query thông qua server API. |
| 1 writer + snapshot bằng Admin API | Có theo cơ chế hỗ trợ | Cân nhắc dung lượng snapshot và bảo mật Admin API. |

## 8. Triển khai trên VM và Docker: path được ánh xạ thế nào?

### 8.1. Một VM với một local TSDB

Ví dụ bố trí hệ thống:

```text
Disk /dev/vdb1  (ext4/XFS, đã được kiểm chứng)
        │
        └── mount /var/lib/prometheus
                     │
                     └── Prometheus process duy nhất
                         --storage.tsdb.path=/var/lib/prometheus
```

Checklist trước khi khởi động:

1. Directory nằm trên mountpoint thực sự dự kiến, không tự rơi xuống filesystem root khi volume chưa mount.
2. Quyền ghi thuộc user chạy Prometheus.
3. Có đủ disk bytes và inodes.
4. Unit service manager/container restart policy không tạo hai processes trùng.
5. Không có NFS/EFS mount ẩn phía dưới path qua symlink hoặc mount bind.
6. Đã chọn retention size/time và backup policy.

### 8.2. Các lệnh xem mount, không sửa dữ liệu

```bash
# Xem path được mount bằng filesystem nào.
findmnt -T /var/lib/prometheus

# Dung lượng trống, bao gồm mountpoint thực tế.
df -h /var/lib/prometheus

# Inode availability.
df -i /var/lib/prometheus

# Dung lượng từng thành phần TSDB (đọc filesystem; có thể tốn I/O).
du -sh /var/lib/prometheus/wal \
       /var/lib/prometheus/chunks_head

# Xem process và flags thực tế (tùy hệ điều hành).
ps -ef | grep '[p]rometheus'
```

**Đây là lệnh quan sát ví dụ, không phải lệnh đã chạy trên server.** `du` trên TSDB rất lớn có thể tốn I/O; lên lịch phù hợp. Dùng `findmnt -T` để xác minh path thật, tránh nhìn `df -h` của root filesystem rồi hiểu nhầm disk dành cho TSDB.

### 8.3. Docker container: đừng để TSDB chỉ nằm trong writable layer

Một container Prometheus có thể chạy được khi chưa mount persistent volume, nhưng dữ liệu có thể bị mất khi container bị xóa/recreated.

Sai lầm:

```text
docker run prom/prometheus
container writable layer = toàn bộ nơi dữ liệu cục bộ đang lưu
container bị thay mới → không có cam kết bảo toàn TSDB như persistent volume
```

Với production, cần volume persistent riêng; xác minh **bên dưới Docker volume là loại filesystem được hỗ trợ**, không chỉ thấy “Docker volume mounted”.

### 8.4. Docker Compose hai replicas, **hai volume độc lập**

**Ví dụ minh họa cấu trúc** (thay image tag bằng phiên bản đã được kiểm thử và cung cấp file cấu hình tại đường dẫn tương ứng):

```yaml
services:
  prometheus-a:
    image: prom/prometheus:v3.11.0
    ports:
      - "9090:9090"
    command:
      - "--config.file=/etc/prometheus/prometheus.yml"
      - "--storage.tsdb.path=/prometheus"
    volumes:
      - "./prometheus-a.yml:/etc/prometheus/prometheus.yml:ro"
      - "prometheus-a-data:/prometheus"
    restart: unless-stopped

  prometheus-b:
    image: prom/prometheus:v3.11.0
    ports:
      - "9091:9090"
    command:
      - "--config.file=/etc/prometheus/prometheus.yml"
      - "--storage.tsdb.path=/prometheus"
    volumes:
      - "./prometheus-b.yml:/etc/prometheus/prometheus.yml:ro"
      - "prometheus-b-data:/prometheus"
    restart: unless-stopped

volumes:
  prometheus-a-data: {}
  prometheus-b-data: {}
```

Trong ví dụ, mỗi container nhìn thấy nội bộ `/prometheus`, nhưng nó **ánh xạ tới Docker named volume khác nhau**. Cần lưu ý:

- Hai named volumes thường ở **cùng Docker host**, nên vẫn cùng một số failure domains. Đây là tách writer, **chưa phải HA chống lỗi node**.
- Docker volume driver có thể dùng local filesystem hoặc remote filesystem; cần kiểm tra driver. Đừng để một volume name che giấu NFS/EFS.
- Nếu hai Prometheus scrape cùng targets và remote_write vào một backend, cần gắn **external labels phân biệt replica** và thiết kế **dedup** đúng.
- Đừng dùng `docker compose --scale prometheus-a=2` với một writable volume dùng chung và hy vọng Docker tạo hai databases độc lập.
- Image version ví dụ cần **pin/test theo release được đội phê duyệt**; đừng copy tag bất kỳ từ tài liệu mà không xác minh.

### 8.5. Hai processes trên cùng VM để chia tải: khi nào phù hợp?

Có thể chạy:

```text
Prometheus A → /data/prom-a → scrape jobs nhóm A
Prometheus B → /data/prom-b → scrape jobs nhóm B
```

Nếu mỗi process dùng một data directory local độc lập, đây là một kiểu **sharding** collection hợp lệ. Nhưng:

- Mỗi process phải có flags/listen port khác nhau.
- Tập target/metric scrape phải được chia theo kế hoạch, không lẫn duplication ngoài ý muốn.
- Grafana muốn query đủ cả hai shards phải dùng nhiều datasource hoặc query layer phù hợp.
- Một host chết có thể làm mất cả hai shards.

Không giải quyết sharding bằng cách để hai processes ghi cùng một thư mục và chia labels “trong logic” — data directory không hỗ trợ cơ chế đó.

## 9. Kubernetes: PVC RWO/RWX/RWOP không thay thế an toàn TSDB

### 9.1. Access modes thực sự kiểm soát điều gì?

Kubernetes mô tả một số PVC access modes:

| Access mode | Nghĩa chính | Kết luận đối với Prometheus |
|---|---|---|
| `ReadWriteOnce` (RWO) | Volume có thể mount read-write bởi một **node** tại một thời điểm (tùy implementation). | **Chưa đủ** để bảo đảm chỉ một Pod trên node đó ghi. |
| `ReadWriteOncePod` (RWOP) | Volume chỉ được mount read-write bởi **một Pod**; hỗ trợ theo CSI/version. | Mạnh hơn cho single-pod ownership, nhưng Pod vẫn cần chỉ một Prometheus writer. |
| `ReadWriteMany` (RWX) | Volume có thể writable từ nhiều nodes. | **Không có nghĩa** TSDB hỗ trợ nhiều writers hoặc shared filesystem. |
| `ReadOnlyMany` (ROX) | Nhiều nodes mount read-only. | Không phải nơi Prometheus đang ingest data theo mô hình writer local. |

Theo tài liệu Kubernetes, **RWO có thể vẫn cho phép nhiều Pods trên cùng node truy cập một volume**. RWOP được thiết kế để hạn chế mount của volume về **một Pod**, nhưng phụ thuộc loại CSI driver và điều kiện Kubernetes.

### 9.2. Vì sao PVC RWX trên NFS không hợp lệ?

Một cấu hình rất dễ mắc lỗi:

```yaml
# PHẢN VÍ DỤ — không dùng làm TSDB production.
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: shared-prometheus-data
spec:
  accessModes:
    - ReadWriteMany
  storageClassName: nfs-shared
  resources:
    requests:
      storage: 500Gi
```

Ngay cả nếu Kubernetes xác nhận `Bound` và cả hai pods mount thành công:

1. NFS là loại filesystem **không được Prometheus hỗ trợ** cho local TSDB.
2. Nếu các pods cùng mount **cùng data path** và cùng chạy Prometheus writers, còn thêm lỗi **multi-writer**.
3. PVC `Bound` không chứng minh filesystem POSIX semantics đúng cho TSDB.

Đổi `ReadWriteMany` sang `ReadWriteOnce` trên **vẫn cùng NFS** không tự làm nó tương thích.

### 9.3. StatefulSet + volumeClaimTemplates: mỗi replica một PVC

Kiến trúc khuyến nghị:

```text
StatefulSet prometheus (replicas=2)
├── Pod prometheus-0
│   ├── Prometheus writer #0
│   └── PVC tsdb-prometheus-0 → block volume A → ext4/XFS
└── Pod prometheus-1
    ├── Prometheus writer #1
    └── PVC tsdb-prometheus-1 → block volume B → ext4/XFS

HA query / external backend: deduplicate replicas khi cần.
```

Ví dụ StatefulSet rút gọn:

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: prometheus
spec:
  serviceName: prometheus-headless
  replicas: 2
  selector:
    matchLabels:
      app: prometheus
  template:
    metadata:
      labels:
        app: prometheus
    spec:
      containers:
        - name: prometheus
          image: prom/prometheus:v3.11.0
          args:
            - "--config.file=/etc/prometheus/prometheus.yml"
            - "--storage.tsdb.path=/prometheus"
          ports:
            - name: web
              containerPort: 9090
          volumeMounts:
            - name: config
              mountPath: /etc/prometheus
              readOnly: true
            - name: tsdb
              mountPath: /prometheus
      volumes:
        - name: config
          configMap:
            name: prometheus-config
  volumeClaimTemplates:
    - metadata:
        name: tsdb
      spec:
        accessModes:
          - ReadWriteOnce
        storageClassName: fast-block
        resources:
          requests:
            storage: 250Gi
```

**Không phải manifest production đầy đủ.** Nó giả định đã có ConfigMap `prometheus-config`, headless Service, CSI StorageClass block phù hợp, securityContext, service account/RBAC/scrape config và chính sách node isolation. Quan trọng nhất là **`volumeClaimTemplates` tạo PVC riêng cho mỗi Pod**, khác với việc hai Pods tham chiếu chung một PVC.

### 9.4. RWO vẫn có thể xảy ra lỗi hai Pods cùng node

Nếu rollout hoặc bug trong orchestrator tạo hai Pods sử dụng cùng một RWO PVC trên **cùng node**, RWO không phải bảo đảm tuyệt đối một writer. Trong các trường hợp cần single-Pod ownership mạnh hơn, hãy xem RWOP nếu CSI driver hỗ trợ:

```yaml
accessModes:
  - ReadWriteOncePod
```

Tuy nhiên:

- RWOP không làm NFS/EFS được Prometheus hỗ trợ.
- RWOP không ngăn **hai Prometheus processes trong cùng một Pod** dùng cùng data dir.
- RWOP không thay thế một chiến lược fencing, backup, phục hồi và giám sát.
- Cần xác minh driver/version/operational support, không đổi access mode trên dữ liệu production tùy tiện.

### 9.5. Node failure và PVC reattach

Với block volume có thể attach vào node khác, kịch bản failover cần:

1. Kiểm chứng writer cũ **không còn chạy/ghi** trên volume.
2. Volume được unmount/detach an toàn khỏi node cũ.
3. Kubelet/CSI attach và mount trên node mới.
4. Prometheus mới được khởi động **chỉ sau khi single-writer được bảo đảm**.
5. TSDB replay WAL, xác minh blocks/query/health.

Nếu cả node cũ và node mới cùng tin mình là owner, có nguy cơ **split-brain storage**. Một số block volume có khả năng multi-attach, nhưng điều đó không biến ext4/XFS thành multi-writer filesystem được Prometheus chấp nhận.

### 9.6. Local PV và topology

Một local PV gắn với node cụ thể có thể đạt I/O tốt, nhưng nếu node chết, volume không tự “đi sang node khác”. Nếu workload cần HA, nên có Prometheus replica khác trên node khác với PVC riêng và chiến lược nhận alerts/query phù hợp.

Nếu dùng dynamic block PVC trên network storage, kiểm tra latency, single-writer fencing và quota. Đừng so local PV và cloud block PVC chỉ bằng access mode RWO; **failure domain và khả năng di chuyển volume** rất khác nhau.

### 9.7. Pod bị reschedule có thể khiến data dir “biến mất”

Nếu TSDB nằm ở `emptyDir`:

```yaml
# KHÔNG dùng nếu cần dữ liệu local tồn tại qua Pod recreation.
volumes:
  - name: tsdb
    emptyDir: {}
```

thì dữ liệu gắn với vòng đời Pod; Pod mới có thể không giữ history. `emptyDir` có thể hợp lý cho **môi trường thử nghiệm** hoặc collector tạm với remote storage đã được thiết kế, nhưng không nên giới thiệu nó như retention bền vững cho production TSDB.

Nếu volume không mount được và container vô tình ghi vào path khác trên root filesystem, nguy cơ vừa **mất history cũ**, vừa **đầy disk của node**. Kiểm tra mount và actual `--storage.tsdb.path` sau rollout.

## 10. HA: hai Prometheus độc lập, không phải hai writers trên cùng đĩa

### 10.1. Mô hình HA thu thập metrics

```mermaid
flowchart LR
    T1["Node /metrics"]
    T2["API /metrics"]
    T1 --> A["Prometheus A"]
    T2 --> A
    T1 --> B["Prometheus B"]
    T2 --> B
    A --> DA[("Local TSDB A")]
    B --> DB[("Local TSDB B")]
    A --> R["Remote write / global query layer"]
    B --> R
    R --> G["Grafana / Alert consumers"]
```

Mỗi replica **scrape cùng các targets** theo cấu hình phù hợp, nhưng **ghi vào một TSDB riêng**. Khi Prometheus A chết, Prometheus B có thể vẫn ghi samples. Không cần hai processes tranh quyền ghi vào data directory chung.

**Nhưng:** dữ liệu local ở A và B không đảm bảo giống tuyệt đối theo từng timestamp. Scrape timestamps, thất bại thoáng qua và thời điểm rule evaluation có thể khác nhau.

### 10.2. External labels dùng để phân biệt replicas

Ví dụ config của A:

```yaml
global:
  external_labels:
    cluster: prod-a
    replica: prom-a
```

Và B:

```yaml
global:
  external_labels:
    cluster: prod-a
    replica: prom-b
```

**Cần hiểu:** `external_labels` thường dùng khi giao tiếp với hệ thống ngoài như remote write/federation/Alertmanager; không mặc định được ghi thành nhãn trên **mọi local TSDB sample** để dùng trong local query. Định danh replicas phải đúng theo giải pháp HA query/dedup đang dùng.

Nếu remote backend nhận cả A và B cùng gửi một metric, query tổng:

```promql
sum(rate(http_requests_total[5m]))
```

có nguy cơ **double count** vì mỗi replica đã thu thập cùng workload. Cần dedup replicas ở **query/storage layer** hoặc PromQL theo đúng hệ thống, không chỉ bỏ nhãn `replica` khỏi biểu đồ Grafana rồi nghĩ dữ liệu đã được dedup.

### 10.3. Alerting HA cũng cần chống thông báo trùng

Nếu hai Prometheus cùng evaluate một alert, chúng có thể gửi hai thông báo gần giống nhau. Alertmanager có khả năng dedup/grouping khi **alert labels phù hợp**, nhưng nếu hai replicas tạo labels khác nhau tùy ý hoặc gửi tới Alertmanager độc lập không phối hợp, notification trùng vẫn có thể xảy ra.

Thiết kế HA cần review **cả đường ingest, query và alerting**, không chỉ “có hai Pods đang Running”.

### 10.4. Một data directory độc lập không phải backup

Khi A và B cùng scrape nhưng cả hai ở cùng host/cùng disk pool, mất disk hoặc filesystem corruption có thể ảnh hưởng cả hai. Ngay cả trên hai nodes, nếu cùng bị lỗi rollout cấu hình metric relabeling, cả hai có thể mất một nhóm series.

**HA** giảm nguy cơ mất khả năng thu thập khi một replica lỗi. **Backup** giảm nguy cơ không thể phục hồi lịch sử. **Remote storage** có thể giải quyết retention/truy vấn ở phạm vi lớn hơn, tùy thiết kế. Ba mục tiêu khác nhau này không thay thế nhau.

## 11. Remote storage: cách mở rộng retention không phải là “mount chung data/”

### 11.1. Local TSDB và remote storage là hai tầng khác nhau

Prometheus hỗ trợ tích hợp qua các cơ chế **remote write** và **remote read** theo phiên bản/cấu hình. Một số backend lưu trữ dài hạn cho phép scale ngang ingestion/query và sử dụng object storage thông qua **giao thức và thành phần chuyên dụng**, không phải cho hai Prometheus cùng sửa các file block.

Ví dụ high level:

```text
Targets
   ├─> Prometheus A -> Local WAL/TSDB A -> remote_write -> Backend dài hạn
   └─> Prometheus B -> Local WAL/TSDB B -> remote_write -> Backend dài hạn
                                                    |
                                                    v
                                            Global query / Grafana
```

Ở đây:

- **TSDB A/B vẫn nằm riêng và có local disk budget.**
- Backend remote nhận dữ liệu qua protocol, không cần mount `/var/lib/prometheus` của A/B.
- Nếu dùng cả hai replicas, backend/query phải giải quyết replica dedup theo mô hình phù hợp.
- Remote storage có ingestion, retention, consistency, auth và cost model riêng.

### 11.2. Remote write không xóa nhu cầu disk local

Ngay cả khi chỉ quan tâm retention dài hạn ở remote backend, Prometheus vẫn cần lưu dữ liệu pending/Head/WAL và các buffers để scrape, remote write queue hoặc replay.

Do đó câu “đã remote_write thì có thể đặt retention local bằng 0 và dùng ổ cực nhỏ” thường thiếu cơ sở:

- WAL/Head vẫn có working set.
- Remote backend có thể chậm hoặc mất kết nối, làm queue/độ trễ tăng.
- Khả năng replay/retry bị giới hạn bởi cơ chế và chính sách WAL; outage kéo dài có thể khiến dữ liệu remote bị gap.
- Disk full local có thể ảnh hưởng scrape/ingestion trước cả khi remote storage đầy.

Nếu muốn một collector chỉ chuyển tiếp, **Prometheus Agent mode** có thể phù hợp hơn server mode đầy đủ ở một số kiến trúc, nhưng nó dùng bộ tham số/storage semantics riêng; không giả định agent không cần disk.

### 11.3. Object storage đúng cách không giống NFS

Một số hệ thống lâu dài (ví dụ Thanos hoặc các backend remote metrics phù hợp) có thể lưu blocks trong object storage và dùng các thành phần được thiết kế riêng để ship/index/query chúng.

Điều này khác xa:

```text
mount -t fuse s3://bucket /var/lib/prometheus
prometheus --storage.tsdb.path=/var/lib/prometheus
```

Đoạn trên là **phản ví dụ**, không phải triển khai được khuyến nghị. Object store không tự mang POSIX semantics của một filesystem local dành cho WAL/Head/compaction.

### 11.4. Khi nào chọn local đơn giản, khi nào chọn remote?

| Nhu cầu | Đề xuất ở mức kiến trúc |
|---|---|
| Lab một node, vài ngày dữ liệu | Local TSDB với volume persistent phù hợp |
| Production vừa, retention vài tuần | Local TSDB độc lập per replica + backup/HA |
| Lịch sử nhiều tháng/năm trên nhiều clusters | Cân nhắc remote backend/query dài hạn |
| Muốn failover khi một Prometheus node chết | Hai replicas với TSDB riêng, query/alerting HA |
| Muốn nhiều writers vào **một** data directory | **Không** — cần kiến trúc phân tán tại tầng remote storage, không dùng shared path |
| Muốn hai readers hỏi một dữ liệu local | Truy vấn qua Prometheus API, hoặc tầng query được hỗ trợ; không khởi chạy writer thứ hai |

## 12. Sao lưu TSDB: snapshot nhất quán quan trọng hơn copy nóng

### 12.1. Vì sao `cp -r /var/lib/prometheus` khi đang chạy dễ rủi ro?

Trong lúc copy:

- Prometheus tiếp tục append vào WAL.
- Compaction có thể tạo/xóa blocks.
- Head mmap chunks thay đổi.
- Một block có thể xuất hiện trước khi toàn bộ tệp liên quan được copy.

Nếu copy “live” không có cơ chế snapshot nhất quán, bản backup có thể chứa **một trạng thái lai từ nhiều thời điểm**, không chắc phục hồi được. Tài liệu Prometheus khuyến nghị dùng **TSDB snapshots** cho backup.

### 12.2. Snapshot qua HTTP Admin API

Một Prometheus server được cấu hình cho phép Admin API:

```bash
# Tham số server cần được xem xét về an toàn truy cập.
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/var/lib/prometheus \
  --web.enable-admin-api
```

Sau đó, từ một host được phép quản trị:

```bash
curl -X POST \
  'http://localhost:9090/api/v1/admin/tsdb/snapshot'
```

API có thể trả JSON:

```json
{
  "status": "success",
  "data": {
    "name": "snapshot-example-identifier"
  }
}
```

Snapshot sẽ nằm dưới đường dẫn dạng:

```text
/var/lib/prometheus/snapshots/<snapshot-name>
```

Đây là **dạng đường dẫn**, không phải snapshot đã có thật. Nếu dùng `skip_head=true`, snapshot bỏ dữ liệu chỉ đang có trong Head; cần hiểu mất mát dữ liệu mới nhất có thể chấp nhận được hay không.

**Bảo mật:** `--web.enable-admin-api` mở thêm các endpoints có khả năng sửa dữ liệu/TSDB. Không expose bừa ra Internet; dùng mạng quản trị, authentication/authorization ở reverse proxy/ingress, firewall, audit và chính sách truy cập theo tổ chức.

### 12.3. Snapshot vẫn tiêu tốn dung lượng

Snapshot được tạo **trong data directory**. Sau đó phải:

1. Xác minh snapshot thành công.
2. Chuyển/copy snapshot sang **backup destination độc lập**.
3. Kiểm tra checksum/manifest theo chính sách backup.
4. Kiểm thử restore định kỳ.
5. Quản lý vòng đời snapshots còn lại trong TSDB để tránh đầy ổ.

Nếu backup job tạo snapshot rồi **không xóa dọn snapshot cũ theo quy trình**, volume có thể đầy ngay cả khi TSDB retention hoạt động bình thường, vì backup files không phải các expired TSDB blocks được retention tự xóa.

### 12.4. Online snapshot, filesystem snapshot và offline copy

| Cách backup | Đặc điểm | Rủi ro cần kiểm soát |
|---|---|---|
| TSDB Admin API snapshot | Cơ chế snapshot TSDB được Prometheus hỗ trợ | Cần bật Admin API an toàn, capacity cho snapshot và copy off-host |
| Offline copy sau khi Prometheus dừng sạch | Không còn process writer làm thay đổi file | Tốn downtime; phải đảm bảo **thực sự dừng writer** |
| Filesystem/block snapshot qua cloud/CSI | Point-in-time ở tầng storage | Crash-consistent chưa chắc application-consistent; cần test replay/restore |
| Copy live từng file không đồng bộ | Dễ script | Có nguy cơ backup không nhất quán khi compaction/WAL thay đổi |
| Chỉ copy các persistent blocks đã đóng | Phục hồi một phần lịch sử | Có thể mất dữ liệu Head/WAL gần nhất; phải công khai RPO |

Một volume snapshot **có thể** tốt khi hiểu và kiểm thử khả năng phục hồi của ứng dụng sau crash; nhưng không tự tuyên bố mọi volume snapshot online đều tương đương TSDB Admin API snapshot.

### 12.5. Backup không phải snapshot được giữ trên cùng disk

Nếu snapshot và data dir cùng một volume và volume bị hỏng/mất, cả dữ liệu gốc lẫn snapshot có thể mất cùng lúc.

**Backup thật** cần bản sao lưu ở failure domain khác: storage service khác, account/bucket chính sách phù hợp, máy khác hoặc cold backup, tùy yêu cầu an toàn/retention. Có thử **restore độc lập** mới có bằng chứng backup sử dụng được.

### 12.6. RPO và RTO cần ghi rõ

- **RPO (Recovery Point Objective):** chấp nhận mất tối đa bao nhiêu thời gian dữ liệu? Ví dụ 15 phút, 1 giờ.
- **RTO (Recovery Time Objective):** cần khôi phục query/ingestion trong bao lâu? Ví dụ 30 phút, 4 giờ.

Nếu backup mỗi 24 giờ, không thể cam kết RPO 15 phút **chỉ** bằng một bản backup đó. HA replica hoặc remote write có thể giảm khoảng thiếu tùy cơ chế, nhưng RPO phải được đo/kiểm chứng bằng diễn tập.

### 12.7. Phục hồi vào một TSDB directory **không có writer khác**

Một quy trình khôi phục an toàn ở mức nguyên tắc:

1. Chọn điểm phục hồi và xác minh backup metadata/hash.
2. Tạo **một data directory mới, sạch, được sở hữu bởi một Prometheus writer duy nhất**.
3. Dừng/đảm bảo không còn writer cũ ghi vào path đích; có cơ chế fencing nếu failover node.
4. Restore những files từ snapshot/backup theo hướng dẫn phiên bản và quyền sở hữu.
5. Kiểm tra filesystem, free space, permissions và compatibility giữa Prometheus version và TSDB block format.
6. Khởi động **một** Prometheus writer, theo dõi WAL replay, warnings/errors, loaded blocks và `up`.
7. Chạy query kiểm chứng oldest/newest data, một số metric trọng yếu, recording/alerting rules.
8. Chuyển traffic/datasource sang instance mới sau khi đã xác minh.

**Không đổ backup vào data directory đang được một Prometheus khác ghi** và không cho hai processes chạy song song với cùng mount chỉ để “giảm downtime”.

## 13. Giám sát dung lượng và hiệu năng TSDB trước khi ổ đầy

### 13.1. Giám sát hai tầng: filesystem và TSDB

Để bảo vệ một Prometheus production, cần cả:

1. **Filesystem metrics:** dung lượng free, inodes, tình trạng read-only, I/O errors và throughput/latency.
2. **Prometheus TSDB metrics:** blocks bytes, WAL size, Head/chunks, active series, ingestion rate, compaction failures và WAL replay.

Chỉ xem `prometheus_tsdb_storage_blocks_bytes` có thể bỏ qua snapshot, WAL, logs, directory ngoài TSDB hoặc volume đã bị mount nhầm. Chỉ xem `df` cũng chưa giải thích vì sao Prometheus ghi thêm rất nhanh.

### 13.2. Các chỉ số tự giám sát hữu ích

Ví dụ PromQL dưới đây giả định Prometheus đang scrape endpoint metrics của chính nó và tên metric phù hợp version:

```promql
# Kích cỡ persistent blocks, bytes:
prometheus_tsdb_storage_blocks_bytes

# Tổng dung lượng thư mục WAL, bytes:
prometheus_tsdb_wal_storage_size_bytes

# Dung lượng chunks_head, bytes:
prometheus_tsdb_head_chunks_storage_size_bytes

# Số series trong Head:
prometheus_tsdb_head_series

# Tốc độ ingest samples/giây, cộng qua các types nếu có label type:
sum by (job, instance) (
  rate(prometheus_tsdb_head_samples_appended_total[5m])
)

# Tốc độ tạo series mới/giây:
rate(prometheus_tsdb_head_series_created_total[5m])

# Số lần compaction thất bại trong một giờ:
increase(prometheus_tsdb_compactions_failed_total[1h])

# Có lỗi WAL corruption mới trong một giờ?
increase(prometheus_tsdb_wal_corruptions_total[1h])
```

**Không mọi phiên bản luôn xuất đúng cùng bộ metric names/labels.** Kiểm tra `/metrics` của Prometheus runtime trước khi dùng. Riêng một histogram metric có thể sinh series `_sum`, `_count` và `_bucket` tùy loại; đừng kết luận một biểu đồ rỗng là “không có lỗi” khi metric đã đổi tên hoặc không tồn tại.

### 13.3. Dung lượng filesystem bằng Node Exporter

Giả sử node mount một filesystem riêng tại `/var/lib/prometheus`. Node Exporter trên **host** có các metrics dạng:

```promql
node_filesystem_avail_bytes{
  mountpoint="/var/lib/prometheus"
}

node_filesystem_size_bytes{
  mountpoint="/var/lib/prometheus"
}
```

Tính tỷ lệ dung lượng khả dụng:

```promql
node_filesystem_avail_bytes{mountpoint="/var/lib/prometheus"}
/
node_filesystem_size_bytes{mountpoint="/var/lib/prometheus"}
```

Giá trị `0.12` nghĩa là còn **12% available capacity**, không phải “đĩa đã dùng 12%”. Nếu muốn nhìn 88% used:

```promql
1 -
(
  node_filesystem_avail_bytes{mountpoint="/var/lib/prometheus"}
  /
  node_filesystem_size_bytes{mountpoint="/var/lib/prometheus"}
)
```

**Cẩn thận về mountpoint:** nếu `/var/lib/prometheus` chỉ là **thư mục bên trong** filesystem có mountpoint `/var` hoặc `/`, Node Exporter sẽ không có series `mountpoint="/var/lib/prometheus"`. Phải xem actual mount trong `findmnt -T` và labels `mountpoint` trên Node Exporter.

Trong Kubernetes, Node Exporter chạy trong host mount namespace; path host chứa PVC block filesystem có thể khác `/prometheus` trong Pod. Cần map về mountpoint/device thực hoặc dùng metrics PVC/kubelet phù hợp.

### 13.4. Inodes cũng có thể hết trước bytes

Một filesystem có thể vẫn còn dung lượng tính bằng GiB nhưng **hết inodes** vì quá nhiều files, snapshots, logs, temporary directories hoặc workload khác. `df -i` là cách chẩn đoán quan trọng.

Với Node Exporter, các metrics như `node_filesystem_files_free` và `node_filesystem_files` (nếu được collector phát) giúp theo dõi tỷ lệ inodes còn lại. Đừng chỉ có alert `free_bytes`.

### 13.5. Alert disk space thấp

Rule dưới đây là **ví dụ dành cho một mountpoint xác định**, cần thay selectors theo host thật:

```yaml
groups:
  - name: prometheus-storage-alerts
    interval: 1m
    rules:
      - alert: PrometheusStorageFilesystemLow
        expr: |
          (
            node_filesystem_avail_bytes{
              mountpoint="/var/lib/prometheus"
            }
            /
            node_filesystem_size_bytes{
              mountpoint="/var/lib/prometheus"
            }
          ) < 0.15
        for: 10m
        labels:
          severity: warning
          category: tsdb
        annotations:
          summary: "Ổ chứa Prometheus còn dưới 15% khả dụng"
          description: "Kiểm tra filesystem, WAL/Head, compaction và snapshots; retention size không phải quota cứng."
```

Lựa chọn threshold 15% là **ví dụ**, không phải hằng số an toàn cho mọi đĩa. 15% của 50 GiB chỉ là 7,5 GiB, có thể nhỏ hơn một peak compaction; còn 15% của 10 TiB là 1,5 TiB, có thể quá thận trọng theo dung lượng tuyệt đối. Nên kết hợp **bytes còn lại**, **tốc độ tăng** và **độ ưu tiên dịch vụ**.

### 13.6. Dự đoán thời điểm đầy ổ bằng `predict_linear`

```promql
predict_linear(
  node_filesystem_avail_bytes{
    mountpoint="/var/lib/prometheus"
  }[6h],
  24 * 3600
) < 0
```

Ý nghĩa: dùng đường xu hướng tuyến tính của **available bytes** trong 6 giờ để ước tính nó sẽ âm trong vòng **24 giờ tới**. Biểu thức hữu ích như một **tín hiệu sớm** nhưng dễ nhiễu:

- Compaction tạo/giải phóng blocks theo đợt, không tăng đều tuyến tính.
- Snapshot ngắn hạn làm forecast trông xấu hơn thực tế.
- Retention cleanup không tuyến tính.
- Khi ingestion/cardinality thay đổi đột ngột, lịch sử 6 giờ không còn đại diện.

Không tự dùng `predict_linear` làm một guarantee về thời gian chết. Ghép với threshold free bytes, actual I/O pressure, các logs và kế hoạch capacity.

### 13.7. Metric TSDB blocks bytes khác tổng `df`

Giả sử:

```text
prometheus_tsdb_storage_blocks_bytes ≈ 150 GiB
du -sh /var/lib/prometheus/wal          ≈ 12 GiB
du -sh /var/lib/prometheus/chunks_head  ≈ 8 GiB
snapshot/other files                    ≈ 35 GiB
-----------------------------------------------
TSDB volume used có thể >205 GiB cộng metadata khác
```

Không cộng một cách mù quáng khi các measurements đo cùng một tập tệp hoặc filesystem snapshots được tính bằng cách khác. Bảng chỉ minh họa rằng **blocks bytes không đại diện toàn bộ disk usage**; kiểm tra bằng `df` và `du` tại mốc phù hợp.

### 13.8. Dashboard nên có ít nhất sáu panels

| Panel | Unit | Câu hỏi |
|---|---|---|
| Available filesystem size | GiB/TiB | Còn bao nhiêu bytes dùng được? |
| Free fraction | % 0–100 | Gần ngưỡng đĩa đầy chưa? |
| TSDB blocks bytes | Bytes | Bao nhiêu dữ liệu đã thành blocks? |
| WAL & Head bytes | Bytes | Working set có tăng bất thường không? |
| Samples appended/s | Samples/s | Ingestion có spike không? |
| Head series & churn | Series, series/s | Label cardinality/churn có vượt baseline không? |

Thêm compaction failures, storage I/O latency và dashboard backup freshness nếu workload quan trọng. Một panel **vắng dữ liệu** không phải “ổ còn trống”; luôn có alert monitoring pipeline độc lập khi Prometheus tự giám sát gặp sự cố.

## 14. Runbook xử lý sự cố: đầy ổ, lockfile và WAL replay

### 14.1. Case A: đĩa sắp đầy nhưng Prometheus còn hoạt động

Thứ tự phản ứng an toàn:

1. Xác định **filesystem thực** qua mountpoint/volume và user identity của Prometheus.
2. Kiểm tra `df -h`, `df -i`, disk quota và alerts của PVC/node.
3. So sánh **TSDB blocks**, `wal`, `chunks_head`, snapshots, logs và temporary directories.
4. Đọc **effective retention config**; nếu chỉ time retention, xem có cần size retention phù hợp để bảo vệ volume.
5. Xem gần đây ingestion/head series/cardinality có spike không; nếu có, tìm labels gây tăng.
6. Kiểm tra compaction có lỗi hoặc đang tạo block lớn không.
7. Tăng capacity volume hoặc giảm ingestion một cách được kiểm soát; với retention, chấp nhận lịch sử ngắn hơn nếu nhu cầu RPO cho phép.
8. Theo dõi free bytes và mức tăng trong ít nhất vài chu kỳ compaction sau thay đổi.

**Không** tự xóa từng block đang mở để lấy chỗ. Nếu bắt buộc giảm retention nhanh, dùng cơ chế chính thức và hiểu retention cleanup **không phải đồng bộ ngay lập tức**.

### 14.2. Case B: volume đã đầy, ingest/compaction bị lỗi

Dấu hiệu có thể gồm:

```text
no space left on device
write-ahead log / checkpoint write error
compaction failed
failed to persist block
TSDB append failure or readiness failure
```

Quy trình:

1. Ghi nhận tình trạng; **không thử restart lặp lại vô hạn** nếu filesystem vẫn full.
2. Kiểm tra volume bytes và inodes ở **đúng mountpoint**.
3. Chẩn đoán có snapshots/logs **ngoài data blocks** đang chiếm chỗ. Dọn các **files không thuộc live TSDB** chỉ theo runbook đã được phép, có xác nhận ownership.
4. Nếu có thể, **mở rộng volume** an toàn bằng công cụ storage/CSI phù hợp; xác minh filesystem đã resize.
5. Nếu phải giảm retention, chọn mục tiêu và chấp nhận lịch sử bị giảm, hiểu background deletion có độ trễ.
6. Nếu Prometheus crash hoặc không mở DB, **đảm bảo không có writer còn chạy** trước các thao tác phục hồi.
7. Khi có chỗ trống, theo dõi startup, WAL replay, blocks loaded và query freshness.
8. Sau sự cố, tìm nguyên nhân gốc: buffer quá nhỏ, cardinality spike, NFS mount sai, snapshot leak, log tăng hoặc compaction lỗi.

**Không dùng các lệnh xóa `wal/`, `chunks_head/` hoặc blocks như “sơ cứu mặc định”.** Đây là dữ liệu có ý nghĩa phục hồi và xóa có thể mất samples hoặc phá consistency.

### 14.3. Case C: Prometheus không lên vì `lockfile`

Thông báo lỗi có thể nhắc đến lock/TSDB directory. Quy trình:

1. Xác minh `--storage.tsdb.path` ở **mọi process/container/Pod** đang có quyền truy cập.
2. Xem process manager/Orchestrator có đang chạy **writer cũ** không; không chỉ nhìn Pod status “Terminating”.
3. Kiểm tra mount bind hoặc symlink làm hai paths trông khác nhưng chỉ một filesystem directory.
4. Nếu là failover, xác nhận node cũ đã bị **fence** và volume đã unmount/detach.
5. Đảm bảo chỉ một writer tiếp tục được khởi động ở data path đó.
6. Nếu lock được để lại sau crash, giải quyết theo **runbook version-specific** sau khi xác minh không còn writer; **không** tắt locking để hai processes cùng chạy.

**Đừng xóa lockfile hoặc thêm `--storage.tsdb.no-lockfile` như bước đầu tiên.** Làm vậy có thể xóa đi dấu hiệu một writer còn sống và chuyển một lỗi khởi động an toàn thành dữ liệu bị corrupt.

### 14.4. Case D: WAL replay rất lâu

Sau restart, Prometheus có thể bận phục hồi Head từ WAL/mmap chunks. Kiểm tra:

- Logs ở giai đoạn WAL replay, tốc độ tiến triển và lỗi integrity.
- Disk I/O latency, CPU, memory; liệu volume bị throttling không?
- Số series và churn trước khi restart.
- Có các block/WAL segments bất thường hoặc lỗi đọc không?
- Có một tiến trình writer khác đang tranh data path không?

Một WAL lớn không tự chứng minh corruption. Restart liên tục giữa replay có thể kéo dài thời gian phục hồi. Cần phân biệt **đang replay hợp lệ** với **replay bị lỗi**, không tự xóa WAL để “khởi động nhanh” khi chưa chấp nhận RPO mất dữ liệu.

### 14.5. Case E: nghi ngờ corruption

Dấu hiệu:

- Log báo lỗi đọc TSDB block/WAL, checksum, index hoặc mmap chunks.
- Prometheus không thể mở DB sau restart.
- Query lỗi nhất quán trên những khoảng lịch sử.
- Kiểm tra filesystem/kernel log thấy I/O errors.

Hướng xử lý:

1. **Ngừng các writes vào bản gốc** theo phương án bảo toàn chứng cứ.
2. Thu thập logs/version/disk health, lấy bản backup hoặc filesystem snapshot **trước khi sửa** nếu có thể.
3. Xác minh filesystem type/driver, khả năng dùng NFS/EFS hoặc hai writers là nguyên nhân.
4. Thử restore trên **directory khác, host khác** từ snapshot/backup đã kiểm chứng.
5. Nếu buộc phải thực hiện can thiệp cuối cùng với files lỗi, cần phê duyệt mất dữ liệu và hướng dẫn theo version; không thao tác tùy tiện.

Tài liệu Storage mô tả việc loại bỏ corrupted blocks/WAL chỉ như **biện pháp cuối cùng khi không có backup**. Mọi thao tác như vậy đều có nguy cơ mất một hoặc nhiều khoảng dữ liệu.

## 15. Kiểm chứng triển khai bằng lệnh chỉ đọc và API

### 15.1. Kiểm tra version và effective startup arguments

```bash
prometheus --version
prometheus --help | grep -E 'storage.tsdb.(path|retention|no-lockfile)'

# Trên một máy Linux do bạn có quyền quản trị:
ps -ef | grep '[p]rometheus'
```

Chú ý một số flags đã deprecated ở Prometheus phiên bản mới, nhưng vẫn có thể hiện trong môi trường cũ. Không suy đoán effective configuration chỉ bằng cách đọc một file YAML; CLI flags, Operator CRD hoặc template Helm có thể áp các giá trị khác.

### 15.2. Kiểm tra config và targets qua API

```bash
curl -fsS 'http://localhost:9090/api/v1/status/config'

curl -fsS 'http://localhost:9090/api/v1/status/flags'

curl -fsS 'http://localhost:9090/api/v1/targets?state=active'
```

Những endpoints trên cung cấp một góc nhìn cấu hình/flags/targets; chúng không thay thế việc đo mountpoint và free space thực tế. Nếu có authentication, reverse proxy hoặc TLS, phải truy cập endpoint hợp lệ theo hệ thống.

### 15.3. Xem tình trạng TSDB bằng `promtool`

```bash
# Liệt kê blocks, thông tin thời gian/số series/dung lượng.
promtool tsdb list --human-readable /var/lib/prometheus

# Phân tích churn/cardinality/label pair trong một block.
promtool tsdb analyze /var/lib/prometheus
```

Đây là **lệnh phân tích** chứ không phải công cụ tự sửa lỗi. Cách mở block và kết quả phân tích có thể khác theo version; với filesystem đang được Prometheus compaction, nên xem xét chạy trên **snapshot/bản sao** để có điểm quan sát ổn định và tránh race với files bị thay thế.

Không chạy `promtool tsdb dump` tùy tiện trên volume lớn trong giờ cao điểm: dump có thể tạo output rất lớn và tốn I/O. Với mọi công cụ, kiểm tra `promtool --help` và hướng dẫn version.

### 15.4. TSDB status HTTP API

Prometheus có endpoint thống kê TSDB:

```bash
curl -fsS 'http://localhost:9090/api/v1/status/tsdb'
```

Phản hồi có thể gồm:

- Number of series.
- Label name cardinality.
- Metric name cardinality.
- Label value pairs có cardinality cao.

Nó hữu ích khi tìm ra nhãn `pod_uid`/`user_id` đang làm database tăng đột biến. Tên field và dữ liệu trả về cần kiểm tra theo version.

Một số versions có endpoint liệt kê blocks:

```bash
curl -fsS 'http://localhost:9090/api/v1/status/tsdb/blocks'
```

**Lưu ý:** endpoint blocks được tài liệu API gắn nhãn **experimental**; không thiết kế automation trọng yếu phụ thuộc cố định vào schema nếu chưa có compatibility plan.

### 15.5. Kiểm tra snapshot đúng mục tiêu

Nếu cần backup và đã cho phép Admin API trong môi trường kiểm soát:

```bash
curl -X POST \
  'http://localhost:9090/api/v1/admin/tsdb/snapshot?skip_head=false'
```

`skip_head=false` có nghĩa cố gắng bao gồm dữ liệu Head theo cơ chế snapshot; nếu `true`, phần chỉ có ở Head sẽ không được mang vào snapshot. Kiểm tra response thành công, dung lượng và cách copy ra nơi backup độc lập.

**Không** gọi Admin API khi không biết tác động hoặc đang không có quyền vận hành. Thao tác tạo snapshot có thể làm tăng áp lực disk vào đúng thời điểm volume gần đầy.

### 15.6. Quy trình xác nhận path không bị dùng chung

Trên môi trường kiểm thử:

1. Xem **effective `--storage.tsdb.path`** của từng Prometheus.
2. Resolve bind mount/PVC để biết nó trỏ tới **physical data directory nào**.
3. Ghi bảng ownership gồm `process/pod → container path → host mount/PVC → filesystem type`.
4. Xác nhận không có hai writers cùng trỏ tới cùng directory.
5. Xác nhận filesystem không phải NFS/EFS và đã được kiểm chứng POSIX semantics.
6. Xác nhận có dữ liệu persistent sau Pod/container restart được thiết kế hợp lệ.
7. Nếu HA, xác minh query/alerts không double count do thu thập cùng targets.

Không chỉ kiểm tra `--storage.tsdb.path=/prometheus` trong hai containers rồi kết luận path giống/khác: cần xem **host/PVC mapping bên dưới**.

## 16. Những cấu hình dễ nhầm: quyết định đúng theo yêu cầu

### 16.1. “Chúng tôi muốn hai replicas HA nên dùng cùng PVC để cả hai thấy history”

**Không đúng thiết kế.** Hai Prometheus cùng data path không được hỗ trợ. Với mỗi replica:

- PVC riêng, một writer.
- Scrape targets theo HA plan.
- Nếu cần truy vấn hợp nhất, dùng global query layer phù hợp.
- Nếu cần cùng history, xem remote backend/replication/copy snapshot theo cơ chế được hỗ trợ.

Không giải bài toán HA bằng cách tắt lockfile hoặc chuyển sang RWX.

### 16.2. “Dùng EFS rất bền nên TSDB cũng bền”

Độ bền của **dịch vụ lưu tệp** không thay thế filesystem semantics mà TSDB yêu cầu. Prometheus **không hỗ trợ NFS/EFS** cho local TSDB. Với yêu cầu durable long-term, xem local block volumes + backup/remote storage, chứ không đặt WAL/Head trực tiếp lên EFS.

### 16.3. “Chúng tôi chỉ có một Prometheus trên EFS, vậy không còn lỗi lock?”

Một writer giải quyết **multi-process conflict**, không giải quyết **unsupported filesystem**. Đó là hai điều kiện độc lập phải đúng đồng thời.

### 16.4. “Đặt retention.size bằng 100% volume cho tiết kiệm”

Không phù hợp: WAL/Head/compaction/snapshot và filesystem metadata cần thêm chỗ. Tài liệu Prometheus khuyên nhắm mục tiêu size retention **không quá khoảng 80–85%** volume, đồng thời đo peak usage thực tế.

### 16.5. “Đã bật remote write, có thể bỏ local disk”

Không: scrape/Head/WAL và queue vẫn cần working storage. Nếu muốn collector-mode, nghiên cứu Prometheus Agent mode và những giới hạn retention riêng; không dùng config server mode và kỳ vọng không tốn đĩa.

### 16.6. “Giảm retention.time sẽ dọn dữ liệu ngay”

Không chắc. Time retention chỉ dọn **expired blocks hoàn toàn** theo chu trình nền; size retention cũng chỉ dọn persistent blocks. Nếu volume đã hết byte free vì một snapshot rất lớn, giảm retention có thể chưa giải quyết được.

### 16.7. “Tắt no-lockfile sẽ cho phép chạy đồng thời an toàn”

Flag thực tế là `--storage.tsdb.no-lockfile` khi được **bật** sẽ vô hiệu hóa bảo vệ lockfile; nó **không cho phép nhiều writers an toàn**. Tốt nhất không bật flag đó để lách startup lock errors.

### 16.8. “Một PVC RWO chắc chắn chỉ mount cho một Pod”

Không hoàn toàn: Kubernetes có thể cho nhiều Pods **trên cùng node** truy cập một volume RWO. RWOP giới hạn một Pod mạnh hơn khi CSI hỗ trợ, nhưng không bảo vệ nếu trong Pod có hai writer processes hoặc filesystem không hợp lệ.

### 16.9. “Thanos/Mimir/remote backend dùng object storage thì Prometheus cũng mount object bucket được”

Không. Các hệ thống remote dùng **data model và giao thức riêng** để ship/index/query blocks hoặc receive samples. FUSE-mount bucket làm `storage.tsdb.path` của Prometheus không tương đương giải pháp này.

### 16.10. “Chúng tôi có hai Prometheus ở cùng host với hai volumes; như vậy HA khỏi lỗi node”

Hai directories riêng giải quyết single-writer, nhưng **không** tạo HA chống lỗi host. Khi host chết, cả hai processes/volumes có thể mất khả năng truy cập cùng lúc. Tách replicas sang failure domains khác nhau khi có mục tiêu HA thực.

### 16.11. “Nếu WAL replay lỗi thì chỉ cần xóa wal/”

Xóa WAL có thể làm mất dữ liệu chưa thành blocks và thậm chí ảnh hưởng consistency. Đây là **last resort**, cần backup, phê duyệt mất dữ liệu và hướng dẫn phù hợp version, không phải playbook mặc định.

### 16.12. “Một file lock còn sót lại nghĩa là có thể xóa ngay”

Trước hết kiểm tra process cũ còn sống, container/PVC mapping, khả năng split-brain và ownership. Xóa lockfile/tắt lock mà vẫn có writer sẽ chuyển một lỗi có thể kiểm soát thành corruption. Phục hồi dựa trên **single-writer proof**, không dựa vào sự hiện diện/không hiện diện một filename đơn lẻ.

## 17. Thiết kế quyết định theo failure domain

| Yêu cầu | Local single node | HA riêng PVC | Remote storage/query |
|---|---|---|---|
| Scrape và query tức thời | Có | Có | Tùy giải pháp query |
| Có một writer trên mỗi TSDB path | Có | Có | Remote ingest dùng protocol riêng |
| Chống lỗi một process Prometheus | Không nếu chỉ một | Có thể, nếu replica khác độc lập | Phụ thuộc nguồn ingestion |
| Chống mất một node | Không | Có nếu tách nodes | Phụ thuộc durability/replicas backend |
| Lịch sử lâu dài toàn hệ thống | Hạn chế theo disk local | Mỗi TSDB local vẫn giới hạn | Có thể, tùy retention và storage backend |
| Truy vấn một API xuyên nhiều replicas | Không tự động | Cần query/HA layer | Thường hỗ trợ qua tầng chuyên dụng |
| Backup độc lập | Vẫn cần | Vẫn cần | Theo chính sách backend |
| Không cần theo dõi local free disk | **Sai** | **Sai** | Collectors/WAL vẫn có nhu cầu disk |

### 17.1. Một bản thiết kế HA đủ dùng phải trả lời

- **Ownership:** process/pod nào sở hữu path nào? Ai đảm bảo không có writer thứ hai?
- **Storage:** block/filesystem cụ thể là gì, đã được hỗ trợ chưa? Path mount có ổn định không?
- **Capacity:** retention time/size, WAL/Head peak, compaction overhead, reserve?
- **Failure:** nếu pod/node/zone chết, có mất dữ liệu không? Có cần fencing không?
- **Data consistency:** replicas có thể scrape khác timestamps, dedup được giải quyết ở đâu?
- **Alerting:** ai chịu trách nhiệm alert khi một Prometheus chết hoặc cả hai chết?
- **Recovery:** snapshot/backup restore thử lần cuối khi nào, RPO/RTO bằng bao nhiêu?

Nếu một câu hỏi chỉ có câu trả lời “PVC RWX dùng chung nên chắc ổn”, thiết kế chưa đủ an toàn.


## 18. Bài thực hành có lời giải

**Bối cảnh chung:** các số liệu dưới đây là ví dụ tính toán. Khi đánh giá một deployment thật, cần thay bằng `prometheus --version`, metrics của chính instance, capacity của PVC/filesystem và đặc điểm ingestion thực. Không thực hiện hành động xóa TSDB trên production chỉ để thử bài.

### 18.1. Bài 1 — hai writers, một directory

Hai processes:

```text
Prometheus A → --storage.tsdb.path=/data/metrics
Prometheus B → --storage.tsdb.path=/data/metrics
```

Chúng chạy trên cùng VM local ext4. Có hợp lệ khi bật `--storage.tsdb.no-lockfile` cho B?

**Lời giải:** **không**. Local ext4 giải quyết một điều kiện filesystem, nhưng không tạo cơ chế multi-writer. Tắt lockfile chỉ loại bỏ biện pháp bảo vệ phát hiện xung đột; hai processes có thể cùng ghi WAL/blocks/compaction và làm hỏng TSDB. Cần hai paths độc lập.

### 18.2. Bài 2 — một Prometheus trên EFS

Một Prometheus duy nhất dùng:

```text
--storage.tsdb.path=/mnt/efs/prometheus
```

Không có writer thứ hai. Có an toàn theo tài liệu Prometheus không?

**Lời giải:** **không được hỗ trợ**. EFS là NFS filesystem; Prometheus cảnh báo NFS/EFS không hỗ trợ làm local TSDB ngay cả khi chỉ có một writer. Chọn filesystem local hoặc block volume được mount phù hợp cho một writer.

### 18.3. Bài 3 — block volume so với EFS

Một volume attach như block device, Linux format ext4 và mount ở `/var/lib/prometheus`. Nó cũng nằm trên storage mạng phía nhà cung cấp. Có mặc định bị cấm như EFS không?

**Lời giải:** **không nhất thiết**. Cần phân biệt **network block device** với **network filesystem**. Một block volume do một node mount ext4/XFS và một Prometheus writer sử dụng có thể phù hợp nếu driver/latency/durability đáp ứng. Không được kết luận “mọi storage từ xa đều là NFS”.

### 18.4. Bài 4 — retention 30 ngày và 200 GiB

Thiết lập:

```text
retention.time=30d
retention.size=200GB
```

Do ingest tăng mạnh, sau 11 ngày TSDB đã chạm size limit. Có tiếp tục giữ đủ 30 ngày không?

**Lời giải:** **không bảo đảm**. Khi cả hai chính sách được đặt, điều kiện chạm trước sẽ thúc đẩy cleanup blocks cũ. Size retention có thể buộc giữ ít hơn 30 ngày. Nếu cần 30 ngày như một cam kết, cần capacity đủ lớn, theo dõi biến động ingestion và kiểm chứng effective oldest sample.

### 18.5. Bài 5 — size retention bằng 100% volume

Một PVC cấp 250 GiB. Người vận hành muốn đặt size retention 250 GiB vì “Prometheus sẽ tự dọn ở ngưỡng đó”.

**Lời giải:** không phù hợp. WAL, Head, snapshots, compaction tạm và metadata đều dùng disk. Prometheus khuyên nhắm mục tiêu size retention **không quá khoảng 80–85%** filesystem được cấp, sau đó đo peak thực tế. Trong ví dụ: khoảng **200–212,5 GiB** là dải guideline ban đầu, không phải guarantee.

### 18.6. Bài 6 — retention 200 GiB có nghĩa `df` sẽ không vượt 200 GiB?

Volume 250 GiB, size retention 200 GiB. Trong lúc compaction, `df` báo đã dùng 225 GiB. Cấu hình sai hay TSDB hỏng?

**Lời giải:** **chưa đủ bằng chứng**. Compaction có lúc giữ cả source và output blocks, WAL/Head và snapshots cũng có thể chiếm chỗ; `retention.size` không phải hard filesystem cap. Cần kiểm tra usage breakdown, peak và free bytes, không chỉ đọc retention flag.

### 18.7. Bài 7 — tính số samples/giây

Prometheus có **200.000 active series**, scrape đồng đều mỗi 15 giây. Ước lượng samples/s bao nhiêu?

**Lời giải:** `200000 / 15 ≈ 13.333 samples/s`, giả định mỗi series trả một sample mỗi scrape và không có rule extra series. Dùng `sum(rate(prometheus_tsdb_head_samples_appended_total[5m]))` để đo ingestion thực tế.

### 18.8. Bài 8 — dự toán dung lượng mẫu nén

Với kết quả bài 7, giả định **2 bytes/sample** và retention 30 ngày. Chỉ riêng compressed samples cần khoảng bao nhiêu bytes?

**Lời giải:**

```text
30d = 30 × 86400 = 2,592,000 s
13,333 samples/s × 2,592,000 s × 2 bytes/sample
≈ 69,118,272,000 bytes ≈ 69.1 GB decimal ≈ 64.4 GiB
```

Đây **không phải tổng disk**: phải tính index, labels/churn, Head, WAL, compaction và buffer.


### 18.9. Bài 9 — tăng scrape interval

Giữ nguyên active series nhưng tăng scrape interval từ 15s lên 30s. Tốc độ raw samples/s thay đổi ra sao?

**Lời giải:** trong giả định đồng đều, giảm từ ~13.333 xuống ~6.667 samples/s — **gần một nửa**. Đổi lại, resolution giảm, detection và các window PromQL `rate/irate` phải được kiểm tra. Nếu vấn đề gốc là `request_id` làm tăng cardinality, tăng scrape interval không giải quyết index churn.

### 18.10. Bài 10 — NFS RWX PVC hai pods

Kubernetes cho phép hai pods chạy thành công cùng PVC `ReadWriteMany` trên NFS. Đó có phải bằng chứng TSDB multi-writer hợp lệ?

**Lời giải:** **không**. Kubernetes chỉ xác nhận mount capability, không xác nhận database semantics. NFS không được Prometheus hỗ trợ cho local TSDB; hai writers cùng path còn vi phạm single-writer.

### 18.11. Bài 11 — RWO có bảo đảm một Pod không?

Hai Pods cùng node sử dụng một RWO PVC. Một Pod đã chạy Prometheus, Pod thứ hai cũng muốn ghi cùng directory. RWO có chắc chắn chặn Pod thứ hai?

**Lời giải:** **không**. Theo Kubernetes, RWO giới hạn mount read-write ở mức **node** và vẫn có thể có nhiều Pods cùng node truy cập. Cần thiết kế mỗi Pod/PVC độc lập; RWOP có ràng buộc single-Pod mạnh hơn khi được hỗ trợ.

### 18.12. Bài 12 — RWOP có cho phép hai tiến trình trong cùng Pod?

PVC `ReadWriteOncePod` chỉ được gắn vào một Pod. Trong Pod đó, hai containers hoặc hai processes đều mở `--storage.tsdb.path=/prometheus`. Có an toàn không?

**Lời giải:** **không**. RWOP là điều kiện **mount ownership ở mức Pod**, không phải cơ chế khóa nhiều TSDB writers trong một Pod. Cần chỉ một writer cho một data directory; các sidecars phải dùng giao thức/cơ chế đọc hỗ trợ.

### 18.13. Bài 13 — hai replicas dùng hai PVC, nhưng cùng node

Hai Prometheus độc lập có PVC A và PVC B khác nhau, nhưng chạy trên cùng một Kubernetes node. Đã có HA chống node failure chưa?

**Lời giải:** **chưa**. Đã giải quyết xung đột writer nhưng **chung failure domain node**. Khi node lỗi, cả hai mất khả năng hoạt động. Cần topology spread/anti-affinity, storage failover/fencing và alert/query HA để đạt mục tiêu cao hơn.

### 18.14. Bài 14 — remote write và disk local

Một Prometheus remote_write tất cả samples sang backend dài hạn. Có thể dùng `emptyDir` rất nhỏ và coi sẽ không mất dữ liệu khi remote backend down 24 giờ không?

**Lời giải:** không thể kết luận như vậy. Prometheus vẫn cần WAL/Head và buffers. Outage remote kéo dài có thể vượt khả năng retry/replay hoặc đầy local disk. Cần capacity plan cho queue/outage window, giám sát remote write, và kiểm thử RPO.

### 18.15. Bài 15 — hai HA replicas và double count

Prometheus A và B đều scrape cùng service, mỗi replica nhìn thấy khoảng 100 requests/s; remote backend giữ cả hai dưới labels `replica="a"` và `replica="b"`. Query:

```promql
sum(rate(http_requests_total[5m]))
```

có thể trả khoảng 200 requests/s. Đó có phải traffic thật tăng gấp đôi?

**Lời giải:** không. Có thể là **double count vì hai HA replicas thu thập cùng workload**. Cần dedup replicas ở backend/query layer hoặc áp đúng mô hình query; không chỉ xóa nhãn replica ở Grafana legend.


### 18.16. Bài 16 — snapshot với `skip_head=true`

Một backup job gọi:

```text
POST /api/v1/admin/tsdb/snapshot?skip_head=true
```

Có thể phục hồi toàn bộ những samples mới nhất còn ở Head không?

**Lời giải:** **không** theo lựa chọn này: phần data chỉ hiện có trong Head bị bỏ. Muốn RPO thấp hơn, dùng snapshot bao gồm Head theo cơ chế hỗ trợ và kiểm chứng backup/restore, hoặc bổ sung giải pháp durablity phù hợp. Cần chừa disk cho snapshot, không chạy snapshot vào volume đang gần đầy.

### 18.17. Bài 17 — copy live data directory

Một script chạy `cp -a /var/lib/prometheus /backup` trong lúc Prometheus đang compaction. Có thể coi đó là backup nhất quán không?

**Lời giải:** không nên. WAL, blocks và Head có thể thay đổi ở các mốc khác nhau khi copy, tạo trạng thái không nhất quán. Dùng TSDB snapshot, quy trình offline copy có xác nhận writer đã dừng hoặc giải pháp application-consistent backup được kiểm chứng.

### 18.18. Bài 18 — alert free disk thấp nhưng metrics TSDB blocks nhỏ

Filesystem capacity 200 GiB, `prometheus_tsdb_storage_blocks_bytes` chỉ 120 GiB, nhưng `df` báo đã dùng 195 GiB. Những nguyên nhân nào nên kiểm tra?

**Lời giải:** WAL, `chunks_head`, snapshot leak, logs, temporary files, filesystem metadata, các dữ liệu của ứng dụng khác trên cùng partition hoặc một mountpoint không giống dự tính. Đo actual filesystem/mount và các thư mục được xác định; không suy “Prometheus blocks nhỏ nên đĩa chưa đầy”.

### 18.19. Bài 19 — lockfile sau một lần failover

Pod cũ đang ở trạng thái Terminating nhưng node mất liên lạc; Pod mới cố mount PVC và Prometheus báo lock error. Có nên xóa lockfile để chạy ngay?

**Lời giải:** **không**. Cần xác minh writer cũ đã ngừng và volume có được fence/detach đúng hay chưa; Terminating không bảo đảm không còn process ghi trên node lỗi. Sau khi xác nhận single writer, dùng quy trình phục hồi phù hợp với version. Tắt lock hoặc xóa file vội có thể gây split-brain data corruption.

### 18.20. Bài 20 — label churn và dung lượng disk

Một exporter mới gắn `request_id` cho metric request latency. Active series tăng từ 200.000 lên hơn 1.000.000 trong vài giờ. Có nên chỉ tăng retention size và cấp thêm disk?

**Lời giải:** cấp thêm disk có thể giảm nguy cơ trước mắt, nhưng cần sửa **cardinality ở nguồn**: loại/bucket/normalize các nhãn có giá trị vô hạn, cải thiện instrumentation/relabeling và so số series created/s. Label churn gây tăng Head/WAL/index, query CPU, replay và compaction; retention size không sửa mô hình dữ liệu sai.

### 18.21. Lab an toàn — phân biệt các dạng storage và ownership

Thực hiện chỉ trong **lab không chứa dữ liệu production**:

1. Chuẩn bị một Prometheus với local persistent directory, xác nhận `--storage.tsdb.path` và filesystem type bằng công cụ quan sát chỉ đọc.
2. Kiểm tra `prometheus --version` và `promtool check config`, xác định retention được khai ở YAML hay flags trên version đó.
3. Query `prometheus_tsdb_head_series` và `prometheus_tsdb_storage_blocks_bytes`; ghi lại xu hướng sau nhiều chu kỳ scrape.
4. Xem `df -h`, `df -i` và mountpoint thực. Không kết luận available disk chỉ từ `prometheus_tsdb_storage_blocks_bytes`.
5. Tính samples/s đo thực tế bằng `rate(prometheus_tsdb_head_samples_appended_total[5m])`, so với series/scrape interval.
6. Trên bản copy lab, chạy `promtool tsdb list` để xem blocks min/max time và kích cỡ.
7. Tạo snapshot qua API lab nếu Admin API được cho phép, xác minh snapshot tồn tại và copy nó sang backup destination độc lập.
8. Phục hồi snapshot vào **một directory khác không có writer**, kiểm tra query/oldest sample; không đổ vào data directory đang chạy.
9. Vẽ hai sơ đồ PVC: một PVC RWX dùng chung (phản ví dụ) và hai PVC block riêng (thiết kế hợp lệ có điều kiện). Ghi rõ vì sao RWO/RWOP khác nhau.
10. Mô phỏng trên giấy trường hợp failover mà node cũ chưa fence; nêu vì sao không được tắt lockfile.
11. So sánh hai Prometheus HA scrape cùng target: xác định external labels và vị trí dedup nếu remote backend lưu cả hai.
12. Thiết lập alert lab cho free disk thấp, Head series tăng đột biến, compaction failures. Kiểm tra rule bằng `promtool check rules` nếu có.
13. Tạo bảng nguồn tiêu thụ disk gồm blocks/WAL/Head/snapshots/temp, theo dõi peak qua compaction.
14. Viết runbook cho tình huống volume đã 95% full: nêu những lệnh **chỉ đọc** phải chạy trước, phương án tăng capacity và điều kiện cần trước mọi thao tác sửa/xóa.
15. Tổng kết RPO/RTO: backup được tạo khi nào, restore mất bao lâu, thiếu những samples nào và ai chịu trách nhiệm khi cả HA replicas cùng lỗi.

**Tiêu chí hoàn thành lab:** phân biệt được *một writer per TSDB directory*, *filesystem được hỗ trợ*, *retention không phải hard quota*, *backup khác HA*, và *remote storage không có nghĩa mount chung local data directory*. Không cần cố tạo corruption thực tế để chứng minh những điều này.


## 19. Checklist thiết kế và vận hành TSDB

### 19.1. Filesystem và một writer

- [ ] `--storage.tsdb.path` có giá trị rõ ràng, mount thực tế được xác minh với process/container/pod đang chạy.
- [ ] Filesystem không phải NFS/EFS; loại local filesystem/block device/driver đã được đánh giá.
- [ ] **Một Prometheus writer duy nhất** có quyền ghi vào mỗi TSDB directory.
- [ ] Không bật `--storage.tsdb.no-lockfile` để vượt cơ chế khóa khi có replica khác.
- [ ] Docker bind mount/named volume bên dưới không trỏ tới **cùng một data directory** của nhiều writers.
- [ ] Mỗi HA replica có PVC/volume/data directory riêng.
- [ ] Kubernetes RWO không được coi là bảo đảm một Pod; RWOP được xem xét khi hỗ trợ CSI và cần single-Pod ownership.
- [ ] Có quy trình detach/fencing để tránh writer cũ và writer mới cùng sửa một block volume khi failover.
- [ ] Hai replicas HA được đặt trên failure domains tách biệt theo mục tiêu chịu lỗi.
- [ ] Các công cụ đọc phụ trợ dùng API/snapshot hoặc cơ chế hỗ trợ, không tự mở một TSDB writer thứ hai.

### 19.2. Capacity, retention và hiệu năng

- [ ] Đã đo **ingested samples/s**, active Head series và churn thay vì chỉ ước lượng số targets.
- [ ] Dự toán compressed samples dựa trên retention seconds, ingest rate, actual bytes/sample.
- [ ] Đã cộng budget cho index/labels, WAL/Head, checkpoints, compaction, snapshots và filesystem metadata.
- [ ] `retention.time` và `retention.size` được thiết lập theo version, hiểu **whichever triggers first**.
- [ ] Size retention không bị nhầm là hard filesystem quota.
- [ ] Đã cân nhắc guideline khoảng 80–85% volume cho size retention, và kiểm chứng peak thực tế.
- [ ] Free disk và free inodes có alert, không chờ `no space left on device`.
- [ ] Đã kiểm tra WAL/Head/compaction peaks trong ít nhất vài chu kỳ thông thường.
- [ ] Biết địa chỉ mountpoint thật của PVC/container trên host khi dùng Node Exporter.
- [ ] Có phương án mở rộng volume, thay đổi retention và giảm cardinality khi ingestion tăng đột biến.
- [ ] Không dùng những labels vô hạn như request ID, session ID làm nhãn metrics nếu không có trường hợp sử dụng hợp lý.
- [ ] Đã đánh giá tác động của recording rules, native histograms, remote write và số metrics mới lên storage.
- [ ] Không dùng tăng scrape interval như giải pháp duy nhất nếu nguyên nhân là label churn.

### 19.3. Backup, phục hồi và dữ liệu lịch sử

- [ ] Có chính sách snapshot/backup **nhất quán với TSDB**, không chỉ copy live files.
- [ ] Backup được sao chép sang failure domain khác, không chỉ giữ trong `data/snapshots`.
- [ ] Có lịch dọn snapshots theo chính sách và đủ chỗ để tạo snapshot lúc peak.
- [ ] Hiểu `skip_head=true` có thể bỏ dữ liệu chưa thành blocks; RPO được công bố.
- [ ] Admin API, nếu được bật, có giới hạn truy cập quản trị và không expose công khai.
- [ ] RPO/RTO được định nghĩa và đã thử restore độc lập, không chỉ kiểm tra file backup “còn tồn tại”.
- [ ] Restore thực hiện vào directory **không có writer** và được xác minh blocks/query.
- [ ] Không xóa `wal`, `chunks_head` hoặc block dirs như giải pháp disk-full mặc định.
- [ ] Có quy trình lưu bản gốc/logs trước khi can thiệp corruption và kế hoạch escalations.
- [ ] Đã phân biệt HA replication, backup và remote retention là ba cơ chế với mục tiêu khác nhau.

### 19.4. HA, query và alerting

- [ ] Mỗi replica HA có đường ghi riêng, không mount chung data dir.
- [ ] Nhãn `cluster`/`replica`/`tenant` và policy dedup ở query/remote backend được xác định.
- [ ] Không `sum` trùng metrics từ hai HA replicas khi chưa dedup đúng.
- [ ] Alertmanager routing/dedup và monitoring khi một hoặc tất cả Prometheus replicas mất đã được kiểm tra.
- [ ] `prometheus_tsdb_head_series`, WAL bytes, Head chunks bytes và block bytes có dashboard.
- [ ] Có alert cho disk usage/available bytes, compaction failures, WAL errors, ingest/churn spike.
- [ ] No data trên dashboard không được tự hiểu là “storage khỏe”.
- [ ] Mọi bước kiểm chứng chỉ đọc và khắc phục sửa dữ liệu có phân quyền/runbook.
- [ ] Đã xác minh version/config thực tế trước khi dùng cú pháp `storage.tsdb.retention` hoặc các flags deprecated.

## 20. Ghi nhớ cốt lõi

Ba quy tắc nền tảng:

1. **Local TSDB không phải clustered/shared-disk database.** Chỉ **một writer** được sở hữu một data directory. Cùng thư mục trên local ext4 hay NFS đều không được chạy hai writers; bật `--storage.tsdb.no-lockfile` không sửa được thiết kế sai.
2. **Filesystem làm nền tảng tính đúng đắn.** Prometheus khuyến nghị filesystem local đáp ứng POSIX semantics; **NFS và AWS EFS không được hỗ trợ** cho local TSDB, ngay cả khi chỉ một process ghi. Cần phân biệt block volume mạng được mount local với shared filesystem.
3. **Retention không phải hard disk quota.** WAL, Head, checkpoints, compaction, snapshots và các tệp khác vẫn tiêu tốn dung lượng. Size retention cần buffer (thường khuyến nghị không quá 80–85% volume) và phải theo dõi free bytes, inode, ingestion cùng peak thực tế.

Một quy trình vận hành an toàn luôn trả lời:

```text
Ai đang ghi?    → Một writer, một path, một ownership/fencing plan.
Ghi lên đâu?    → Filesystem/mount thực, driver hỗ trợ, local POSIX semantics.
Giữ bao lâu?    → Time & size retention, tính capacity cả steady + transient.
Nếu disk đầy?   → Quan sát trước; mở rộng/giảm tải có kiểm soát; không xóa WAL bừa.
Nếu node chết?  → HA replica có data dir riêng và dedup/query/alerting strategy.
Nếu mất data?   → Snapshot/backup ở failure domain khác; restore đã thử.
```

**Kết luận:** Chạy nhiều Prometheus thành công là chuyện **dễ** nếu mỗi tiến trình có TSDB riêng. Chạy nhiều Prometheus cùng ghi một TSDB là **kiến trúc không được hỗ trợ**, không phải thủ thuật để tăng HA. Muốn hệ thống đáng tin, đầu tư vào filesystem đúng, capacity dự phòng, HA độc lập và backup/remote storage được kiểm chứng.

## 21. Tài liệu tham khảo chính thức

### Prometheus — local storage, cấu hình và API

- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): cấu trúc WAL/Head/blocks, compaction, retention time/size, giới hạn single-node, cảnh báo NFS/EFS không được hỗ trợ và guideline 80–85% buffer.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): cấu hình `storage.tsdb.retention`, ưu tiên YAML so với deprecated flags và những tính năng reloadable theo version.
- [Prometheus — Command-line reference](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): `--storage.tsdb.path`, `--storage.tsdb.no-lockfile`, `--web.enable-admin-api` và status deprecated của flags retention.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/status/tsdb`, `/api/v1/status/tsdb/blocks`, `/api/v1/status/flags`, `/api/v1/admin/tsdb/snapshot` và các giới hạn API.
- [Prometheus — promtool command-line](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `promtool tsdb list/analyze`, `promtool check config` và hướng phân tích metadata/churn.
- [Prometheus — TSDB format](https://github.com/prometheus/prometheus/blob/main/tsdb/docs/format/README.md): định dạng block/index/chunks và metadata; cần đối chiếu tài liệu theo version khi phát triển công cụ nội bộ.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): queue behavior, WAL, chi phí và giám sát khi backend remote chậm/không khả dụng.
- [Prometheus — Agent mode](https://prometheus.io/docs/prometheus/latest/agent/): chế độ collector chuyên chuyển tiếp metrics, khác với local TSDB server mode.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): time series, labels và ảnh hưởng tới cardinality.

### Kubernetes — volume access và single-writer

- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): `ReadWriteOnce`, `ReadWriteOncePod`, `ReadWriteMany` và giới hạn mà access modes thực sự bảo đảm.
- [Kubernetes — Change access mode to ReadWriteOncePod](https://kubernetes.io/docs/tasks/administer-cluster/change-pv-access-mode-readwriteoncepod/): điều kiện CSI, khác biệt RWO/RWOP và các lưu ý triển khai.
- [Kubernetes — StatefulSet](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/): identity ổn định, `volumeClaimTemplates` tạo PVC riêng cho các replicas.
- [Kubernetes — Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/): chọn provisioner/CSI, topology và cách cấp storage cho workload.
