# Theo dõi WAL, compaction và khả năng ghi ổ đĩa

Một cụm Prometheus thu thập 100.000 samples/giây. Hệ thống vẫn hiển thị dashboard từ dữ liệu cũ, nhưng sau một đợt tăng cardinality thì đĩa bắt đầu đầy: thư mục <code>wal/</code> tăng nhanh, compaction chạy chậm, một lần scrape chuyển thành <code>up=0</code> và logs ghi <code>no space left on device</code>. Nhóm trực định xóa vài WAL segments để có chỗ trống. Đây là một hành động nguy hiểm: WAL chứa dữ liệu chưa được tạo thành persistent blocks, xóa thủ công có thể mất samples và phá khả năng phục hồi.

Bài này giải thích cách **giám sát nội bộ Prometheus** bằng chính metrics của TSDB và các tín hiệu **độc lập từ hệ điều hành/PVC**. Ta cần trả lời ba câu hỏi khác nhau: **Có ghi và đồng bộ WAL được không? Có compact và lưu blocks được không? Filesystem chứa TSDB còn đủ dung lượng, inode và khả năng ghi không?** Chỉ khi phân biệt ba lớp, dashboard và alerting mới tránh báo sai hoặc bỏ qua một sự cố mất dữ liệu.

Đây là bài thuộc chương **Giám sát nội bộ** của module **OBSERVABILITY_METRICS_PROMETHEUS**: vận hành Prometheus từ mô hình time series/scrape/discovery đến PromQL, TSDB, recording/alerting rules, Grafana và tối ưu hiệu năng/cardinality. Các con số, đường dẫn và tên instance bên dưới là **fixtures minh họa**; lệnh lab chỉ đọc, không xóa WAL, checkpoint, block hoặc PVC.

> **Phạm vi phiên bản:** tên metric và cơ chế TSDB có thể khác giữa Prometheus Server, Agent mode và các release. Ví dụ đối chiếu với tài liệu storage chính thức cùng mã nguồn metrics của Prometheus. Luôn xác minh các series thực có ở <code>/metrics</code> trên chính binary đang chạy; không coi một metric rỗng là bằng chứng TSDB khỏe.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Mô tả luồng **scrape → append Head/WAL → checkpoint/truncate WAL → persistent block → compaction/retention**.
2. Phân biệt WAL durability với TSDB blocks, khả năng phục hồi sau restart và lưu trữ dài hạn.
3. Nhận biết WAL segment, checkpoint, <code>chunks_head/</code>, ULID blocks, <code>meta.json</code>, <code>index</code>, <code>chunks</code>.
4. Theo dõi <code>prometheus_tsdb_wal_writes_failed_total</code>, <code>prometheus_tsdb_wal_fsync_duration_seconds</code>, WAL storage size, corruption và truncation failures.
5. Theo dõi số compactions, compaction duration histogram, <code>prometheus_tsdb_compactions_failed_total</code> và các lỗi checkpoint/head truncation.
6. Diễn giải đúng <code>prometheus_tsdb_head_samples_appended_total</code>, <code>prometheus_tsdb_head_series</code> và sự khác nhau giữa ingest rate, cardinality và disk growth.
7. Đo dung lượng thực tế, bytes available, inode free, filesystem read-only và disk I/O bằng node-exporter/PVC telemetry.
8. Hiểu vì sao <code>storage.tsdb.retention.size</code> không phải hard cap cho WAL + head + compaction transient space.
9. Dùng PromQL tính error increase, fsync average, compaction latency và capacity ratios mà không nhầm Counter, Summary, Histogram với Gauge.
10. Dùng cảnh báo độc lập để phát hiện Prometheus down/đĩa không ghi được ngay cả khi chính Prometheus không thể tự scrape chính nó.
11. Chẩn đoán ENOSPC, inode exhaustion, permission denied, read-only filesystem, disk stalls, slow compaction và WAL corruption.
12. Xây capacity forecast với bytes/sample, retention, WAL/head overhead và buffer cho compaction.
13. Triển khai read-only labs, canary kiểm rules và runbook an toàn không phá hủy dữ liệu.

## 2. Sơ đồ đường ghi mẫu và nơi mỗi sự cố xảy ra

~~~mermaid
flowchart TD
  EX["Exporters / Metrics endpoints"] --> SC["Scrape + metric relabel"]
  SC --> APP["TSDB appender / Head"]
  APP --> WAL["WAL segments<br/>ghi log để phục hồi"]
  APP --> HEAD["Head in memory + mmap chunks_head"]
  WAL --> CK["Checkpoint / truncate cũ<br/>khi an toàn"]
  HEAD --> BLOCK["Tạo block 2 giờ<br/>chunks + index + meta.json"]
  BLOCK --> COMP["Background compaction<br/>gộp blocks lớn hơn"]
  COMP --> RET["Retention / xóa blocks hết hạn"]
  WAL -. "Disk writes/fsync" .-> FS["Filesystem/PVC<br/>bytes, inodes, I/O, readonly"]
  HEAD -. "Mmap chunks" .-> FS
  BLOCK -. "Temp + persistent writes" .-> FS
  COMP -. "Đọc/ghi tạm" .-> FS
  RET -. "Giải phóng disk sau cleanup" .-> FS
  FS --> OBS["Node exporter / kubelet PVC stats<br/>và external monitoring"]
~~~

**Quan trọng:** WAL không phải lớp sao lưu dài hạn. Nó là write-ahead log để phục hồi **phần dữ liệu Head chưa được persist thành blocks**; TSDB vẫn có thể mất dữ liệu khi filesystem/PVC hỏng hoặc khi nhiều lỗi xảy ra trước khi dữ liệu được đồng bộ. Prometheus local TSDB **không tự có replica** chỉ vì một Pod được chạy trên Kubernetes.

## 3. Cấu trúc thư mục TSDB trên đĩa

Ví dụ được rút gọn từ tài liệu Prometheus:

~~~text
data/
├── 01H...BLOCK_A/
│   ├── chunks/
│   │   └── 000001
│   ├── index
│   ├── meta.json
│   └── tombstones
├── 01H...BLOCK_B/
│   ├── chunks/
│   ├── index
│   └── meta.json
├── chunks_head/
│   └── 000001
└── wal/
    ├── 000000123
    ├── 000000124
    └── checkpoint.000000122/
        └── 00000000
~~~

| Thành phần | Chức năng | Điều không nên làm |
|---|---|---|
| <code>wal/</code> | Ghi lại thông tin phục hồi Head, gồm samples/series records | Không tự xóa segments cho trống đĩa |
| <code>wal/checkpoint...</code> | Checkpoint phục vụ replay/truncation | Không xóa vì thấy “cũ” |
| <code>chunks_head/</code> | Chunks memory-mapped của Head | Không nhầm là persistent blocks có thể xóa tự do |
| Thư mục block ULID | Dữ liệu đã compact/persist theo khoảng thời gian | Không xóa thủ công khi Prometheus đang chạy |
| <code>index</code> | Ánh xạ series labels/chunks cho query | Không coi là cache có thể xóa |
| <code>meta.json</code> | Metadata thời gian/min/max, thông tin compaction | Không sửa tay để “sửa” thời gian |
| <code>tombstones</code> | Dấu xóa logical của dữ liệu trong block | Xóa logical không giải phóng ngay toàn bộ disk |

Storage path thật đến từ cờ <code>--storage.tsdb.path</code> (mặc định <code>data/</code> tương đối với working directory của tiến trình). Trên Kubernetes, nó thường nằm trong PVC mount; không đoán từ tên thư mục <code>/prometheus</code> khi chưa đọc runtime flags/pod mount.

## 4. WAL bảo vệ điều gì khi Prometheus restart?

Theo thiết kế TSDB, samples mới được đưa vào Head và ghi WAL để có thể replay sau crash/restart trước khi tạo block bền vững. WAL phân đoạn **mặc định 128 MiB** theo tài liệu và giữ ít nhất **ba WAL files**, có thể nhiều hơn để bao phủ dữ liệu khoảng **hai giờ** hoặc lâu hơn khi ingest cao.

Quá trình khởi động có thể cần:

1. Kiểm các persistent blocks hiện có.
2. Đọc checkpoint gần nhất nếu có.
3. Replay các WAL segments còn hiệu lực (và dữ liệu Head liên quan) để dựng lại series/samples chưa có trong blocks.
4. Chạy tiếp scrape/ingest sau khi TSDB sẵn sàng.

Nếu WAL bị lỗi hoặc mất đoạn, khoảng dữ liệu mới nhất có thể bị mất. **Không bao giờ chẩn đoán WAL corruption bằng cách xóa thử <code>wal/</code> trên production**. Phương án khôi phục phải theo runbook snapshot/backup được cấp quyền, đánh giá RPO và bằng chứng forensic.

## 5. Blocks ban đầu và background compaction

Prometheus gom các samples thành những **blocks khoảng hai giờ** ban đầu. Background compaction sau đó gộp nhiều blocks nhỏ thành blocks dài hơn. Theo tài liệu storage, mức span của block đã gộp tối đa khoảng **10% retention time** hoặc **31 ngày**, lấy mức nhỏ hơn.

Compaction cần:

- **Đọc** blocks nguồn.
- **Ghi** block đích mới (chunks, index và metadata).
- Kiểm độ nhất quán dữ liệu.
- Chỉ khi thành công mới có thể loại những blocks nguồn phù hợp.

Vì vậy, **disk sử dụng có thể tăng tạm thời khi compaction**, do source và destination cùng tồn tại. Một alert theo free bytes cần buffer cho tình huống này; một Grafana panel chỉ nhìn <code>retention.size</code> sẽ không phản ánh peak disk.

## 6. WAL không phải compaction, checkpoint không phải retention

| Hoạt động | Đích | Dấu hiệu có thể theo dõi |
|---|---|---|
| WAL append | Ghi log để phục hồi sample mới | <code>prometheus_tsdb_wal_writes_failed_total</code> |
| WAL fsync | Đồng bộ ghi WAL theo cơ chế TSDB | <code>prometheus_tsdb_wal_fsync_duration_seconds</code> |
| WAL checkpoint | Giữ dữ liệu cần replay khi truncating WAL | Checkpoint creations/failures |
| WAL truncation | Loại phần WAL đã không cần cho Head | Truncation duration/failures |
| Head block creation | Chuyển một phần Head thành persistent block | Head truncate/compaction logs, head metrics |
| Background compaction | Gộp các persistent blocks | <code>prometheus_tsdb_compactions_total</code>, duration/failures |
| Retention | Xóa blocks đủ điều kiện theo thời gian/size | Time/size retention counters và disk |

Ví dụ <code>prometheus_tsdb_wal_storage_size_bytes</code> có thể tăng rồi giảm sau checkpoint/truncation theo chu kỳ; việc nó **không giảm ở một khoảng 10 phút** chưa đủ chứng minh lỗi. Cần đối chiếu **ingest rate, thời điểm compact, checkpoint failures, disk available và TSDB logs**.

## 7. Nhóm metric tự giám sát WAL

Các tên sau được đối chiếu với Prometheus TSDB WAL metrics; availability phụ thuộc release/mode:

| Metric | Type | Cách đọc |
|---|---|---|
| <code>prometheus_tsdb_wal_writes_failed_total</code> | Counter | Số lần WAL write fail; tăng là sự cố cần chú ý |
| <code>prometheus_tsdb_wal_fsync_duration_seconds</code> | Summary | Thời gian fsync; dùng <code>_sum</code>/<code>_count</code> cho mean |
| <code>prometheus_tsdb_wal_storage_size_bytes</code> | Gauge | Bytes trong thư mục WAL; có chu kỳ tăng/giảm |
| <code>prometheus_tsdb_wal_segment_current</code> | Gauge | Số hiệu segment đang ghi, không phải số lượng segments hiện có |
| <code>prometheus_tsdb_wal_corruptions_total</code> | Counter | Sự kiện corrupt WAL; cần điều tra lập tức |
| <code>prometheus_tsdb_wal_truncations_failed_total</code> | Counter | Truncation WAL thất bại |
| <code>prometheus_tsdb_wal_truncate_duration_seconds</code> | Summary | Thời gian high-level WAL truncation |
| <code>prometheus_tsdb_checkpoint_creations_failed_total</code> | Counter | Lỗi tạo checkpoint |
| <code>prometheus_tsdb_checkpoint_deletions_failed_total</code> | Counter | Lỗi xóa checkpoint cũ |

Chú ý các tên **gần giống nhưng khác scope**: <code>prometheus_tsdb_wal_truncations_failed_total</code> đo truncation của write log; <code>prometheus_tsdb_head_truncations_failed_total</code> đo head truncation; <code>prometheus_tsdb_checkpoint_creations_failed_total</code> đo checkpoint creation. Không đổi những tên này cho nhau trong alert.

## 8. Nhóm metric compaction và Head

| Metric | Type | Ý nghĩa vận hành |
|---|---|---|
| <code>prometheus_tsdb_compactions_total</code> | Counter | Số compactions đã chạy |
| <code>prometheus_tsdb_compactions_failed_total</code> | Counter | Lần compaction lỗi; nên điều tra cùng logs |
| <code>prometheus_tsdb_compaction_duration_seconds</code> | Histogram | Phân bố thời gian compaction; <code>_bucket/_sum/_count</code> |
| <code>prometheus_tsdb_compaction_populating_block</code> | Gauge | Đang ghi block mới hay không (khi metric có ở release) |
| <code>prometheus_tsdb_head_series</code> | Gauge | Series hiện có trong Head |
| <code>prometheus_tsdb_head_chunks</code> | Gauge | Số Head chunks (khác số bytes) |
| <code>prometheus_tsdb_head_samples_appended_total</code> | CounterVec | Số samples append vào Head theo <code>type</code> (tùy version) |
| <code>prometheus_tsdb_head_truncations_failed_total</code> | Counter | Lỗi Head truncation |
| <code>prometheus_tsdb_reloads_failures_total</code> | Counter | TSDB block reload failures |
| <code>prometheus_tsdb_data_replay_duration_seconds</code> | Gauge | Thời gian replay dữ liệu trên disk khi TSDB khởi động |

**Không dùng số compactions thấp làm lỗi tuyệt đối.** Khi không có đủ blocks cần gộp, compaction có thể không xảy ra trong cửa sổ ngắn. Ngược lại, **số compactions cao chưa chắc tốt** nếu đang phải compact nhiều vì ingest/churn cao và disk I/O bị nghẽn.

## 9. Tách “ghi thành công” và “scrape thành công”

Một exporter có thể trả HTTP 200, nhưng Prometheus mất khả năng ghi TSDB nếu filesystem đầy/read-only hoặc WAL append lỗi. Các lớp quan sát:

~~~text
Exporter HTTP 200
    ≠
Sample được append vào Head
    ≠
WAL đã đồng bộ an toàn
    ≠
Persistent block đã compact
    ≠
Block đã được sao lưu/replicate
~~~

<code>up=1</code> chỉ phản ánh scrape target thành công theo semantics scrape, không chứng minh toàn bộ đường lưu trữ/backup khỏe. <code>scrape_samples_scraped</code> là số samples nhận từ target ở một lần scrape, **không đồng nghĩa** toàn bộ samples đó đã được ghi cuối cùng; metric relabeling, kiểm timestamp/duplicates/out-of-order và lỗi append đều có thể làm số mẫu thực ghi khác.

## 10. Ingest rate và cardinality làm WAL/blocks phình ra

~~~promql
# Tổng samples/s được appender ghi nhận theo loại sample.
sum by (instance, type) (
  rate(prometheus_tsdb_head_samples_appended_total[5m])
)

# Số active series trong TSDB Head.
prometheus_tsdb_head_series

# Tốc độ tạo series mới, thể hiện churn.
rate(prometheus_tsdb_head_series_created_total[5m])
~~~

**Cardinality**, **sample rate** và **series churn** là các trục khác nhau:

- 10.000 series được scrape mỗi 15 giây tạo sample rate cao hơn 10.000 series scrape mỗi 60 giây.
- 100.000 series đang active có thể chịu disk index/memory cost khác với 100.000 series thay tên liên tục.
- Classic histograms nhân số series theo buckets; native histograms có encoding/size khác.
- Mỗi Pod UID mới, dynamic label hoặc request ID làm TSDB tạo series mới và tăng pressure lên index/WAL.

Đừng cố sửa lỗi disk bằng cách đặt <code>scrape_interval</code> rất lớn nếu nó làm mất độ phân giải cần cho alert/SLO. Ưu tiên loại labels không cần, giảm cardinality ở nguồn, áp sample limits cẩn trọng và đo lại.

## 11. WAL size là Gauge; đừng dùng <code>rate()</code> như Counter

~~~promql
# Bytes hiện tại: có thể tăng rồi giảm theo truncation.
prometheus_tsdb_wal_storage_size_bytes

# Chênh lệch cuối/đầu cửa sổ (Gauge), chỉ để quan sát xu hướng:
delta(prometheus_tsdb_wal_storage_size_bytes[1h])

# Độ dốc tuyến tính ước tính bytes/giây, có thể bị nhiễu do checkpoint:
deriv(prometheus_tsdb_wal_storage_size_bytes[1h])
~~~

Vì <code>prometheus_tsdb_wal_storage_size_bytes</code> là **Gauge có thể giảm hợp lệ**, <code>rate()</code> vốn thiết kế cho Counter reset-aware là lựa chọn sai về mặt semantics. <code>delta()</code>/<code>deriv()</code> vẫn có thể âm trong lần cleanup bình thường; không alert bằng một slope dương duy nhất.

Kết hợp:

~~~promql
# WAL writes thực sự thất bại trong 10 phút:
increase(prometheus_tsdb_wal_writes_failed_total[10m]) > 0

# Tạo checkpoint thất bại:
increase(prometheus_tsdb_checkpoint_creations_failed_total[30m]) > 0
~~~

Khi một counter không tồn tại vì metric chưa được export/Prometheus down, biểu thức có thể trả **no series** chứ không phải 0; cần monitoring khả dụng độc lập.

## 12. Fsync duration: mean, quantile và giới hạn của Summary

<code>prometheus_tsdb_wal_fsync_duration_seconds</code> là Summary trong implementation được đối chiếu. Nó có:

~~~text
prometheus_tsdb_wal_fsync_duration_seconds_sum
prometheus_tsdb_wal_fsync_duration_seconds_count
prometheus_tsdb_wal_fsync_duration_seconds{quantile="0.99"}  # nếu Summary xuất quantiles
~~~

Mean fsync duration trên **mỗi Prometheus instance**:

~~~promql
sum by (instance) (
  rate(prometheus_tsdb_wal_fsync_duration_seconds_sum[5m])
)
/
clamp_min(
  sum by (instance) (
    rate(prometheus_tsdb_wal_fsync_duration_seconds_count[5m])
  ),
  1e-9
)
~~~

Đơn vị là **giây/fsync**, không phải giây/scrape. Nếu <code>count</code> không tăng trong cửa sổ và phép chia chỉ dùng <code>clamp_min</code>, mean có thể trở thành giá trị vô nghĩa; có thể thêm gate:

~~~promql
increase(prometheus_tsdb_wal_fsync_duration_seconds_count[5m]) > 0
~~~

**Không lấy trung bình các quantiles Summary** của nhiều Prometheus instances để gọi đó là p99 toàn fleet. Summary quantiles ở mỗi instance không merge được như histogram buckets; muốn global distribution cần instrumentation histogram hoặc phân tích riêng từng instance.

## 13. Compaction duration: histogram đo chạy compaction, không phải WAL fsync

~~~promql
# p95 duration trên từng Prometheus instance, khi có đủ events/buckets.
histogram_quantile(
  0.95,
  sum by (instance, le) (
    rate(prometheus_tsdb_compaction_duration_seconds_bucket[6h])
  )
)

# Compaction mean duration:
sum by (instance) (
  rate(prometheus_tsdb_compaction_duration_seconds_sum[6h])
)
/
clamp_min(
  sum by (instance) (
    rate(prometheus_tsdb_compaction_duration_seconds_count[6h])
  ),
  1e-9
)
~~~

Compaction có thể **thưa** (khác scrape 15s). Nếu một cửa sổ sáu giờ chỉ có rất ít events, p95 estimation không có ý nghĩa thống kê; xem count và raw logs. Không so compaction p95 với scrape duration p95 vì đó là hai hoạt động có tần suất và chức năng khác nhau.

## 14. Đừng chỉ theo dõi compaction latency mà quên failures

~~~promql
# Compaction lỗi trong 30 phút.
increase(prometheus_tsdb_compactions_failed_total[30m]) > 0

# Thời điểm có compaction event trong sáu giờ.
increase(prometheus_tsdb_compactions_total[6h]) > 0

# Head truncation lỗi.
increase(prometheus_tsdb_head_truncations_failed_total[30m]) > 0

# WAL truncation lỗi.
increase(prometheus_tsdb_wal_truncations_failed_total[30m]) > 0
~~~

Compaction thất bại có thể do **I/O error, ENOSPC, thiếu permission, read-only mount, corrupted block hoặc process shutdown**, không nhất thiết do CPU quá cao. Logs với block ULID/TSDB path và error code rất quan trọng; Counter chỉ cho biết lỗi đã xảy ra.

**Không phải mỗi lần compaction lỗi đều dẫn đến mất dữ liệu ngay.** TSDB có thể tiếp tục ingest vào WAL/Head, trong khi background blocks không được gộp và disk consumption gia tăng. Ngược lại, không có lỗi compaction **không chứng minh đường ghi WAL an toàn**. Phải theo dõi hai loại counters độc lập.

## 15. Khả năng ghi disk: phải theo dõi ngoài TSDB

Chỉ dùng <code>prometheus_tsdb_wal_...</code> làm cảnh báo cho lỗi disk có một điểm mù: khi Prometheus bị treo hoặc chết vì không ghi được, nó **không thể tự phát metrics mới**. Cần nguồn độc lập quan sát filesystem:

| Nguồn | Metric / phép kiểm | Ý nghĩa |
|---|---|---|
| node-exporter | <code>node_filesystem_avail_bytes</code> | Dung lượng còn cấp được cho process không đặc quyền |
| node-exporter | <code>node_filesystem_size_bytes</code> | Dung lượng filesystem tương ứng |
| node-exporter | <code>node_filesystem_readonly</code> | Filesystem mount read-only hay không |
| node-exporter | <code>node_filesystem_files_free</code> / <code>node_filesystem_files</code> | Inode free/total (FS có semantics inode) |
| node-exporter | <code>node_filesystem_device_error</code> | Lỗi khi exporter lấy filesystem stats |
| kubelet PVC stats | <code>kubelet_volume_stats_available_bytes</code> / <code>capacity_bytes</code> | Dung lượng khả dụng/capacity PVC nếu CSI/kubelet cung cấp |
| kubelet PVC stats | <code>kubelet_volume_stats_inodes_free</code> / <code>inodes</code> | Inodes của PVC nếu exporter hỗ trợ |
| OS/kubelet | Logs I/O, filesystem remount, PVC events | Nguyên nhân thực |

**<code>free_bytes</code> khác <code>avail_bytes</code>** ở những filesystem có reserved blocks: <code>avail_bytes</code> phù hợp hơn với tiến trình không có quyền sử dụng phần reserved. Tuy nhiên, cần kiểm node exporter đang nhìn **đúng mount chứa TSDB**, không phải root filesystem của node nếu PVC được mount nơi khác.

## 16. PromQL cho filesystem trên host trực tiếp

Nếu Prometheus TSDB nằm ở mountpoint <code>/var/lib/prometheus</code> được **node-exporter giám sát chính xác**:

~~~promql
# Available ratio của filesystem chứa TSDB.
node_filesystem_avail_bytes{
  mountpoint="/var/lib/prometheus",
  fstype!~"tmpfs|overlay"
}
/
node_filesystem_size_bytes{
  mountpoint="/var/lib/prometheus",
  fstype!~"tmpfs|overlay"
}

# Filesystem đã bị remount chỉ đọc.
node_filesystem_readonly{mountpoint="/var/lib/prometheus"} == 1

# Inode free ratio, khi loại filesystem có inode không thích hợp.
node_filesystem_files_free{mountpoint="/var/lib/prometheus"}
/
node_filesystem_files{mountpoint="/var/lib/prometheus"}
~~~

Các selectors <code>mountpoint=...</code> ở đây là **fixtures**; trên Kubernetes, node-exporter thường nhìn mountpoints **ở namespace của host**, còn Prometheus nhìn mount path bên trong container. Một <code>mountpoint</code> trùng chuỗi trên dashboard **không đủ chứng minh** hai metrics đang mô tả cùng thiết bị.

Nếu có nhiều nodes dùng cùng tên mountpoint, giữ nhãn <code>instance</code> hoặc <code>device</code>; đừng <code>sum</code> các filesystem ratios từ các hosts rồi xem như một PVC duy nhất.

## 17. PromQL cho Kubernetes PVC khi có volume stats

Khi Prometheus dùng PersistentVolumeClaim <code>prometheus-data-0</code> trong namespace <code>monitoring</code>, có thể theo dõi:

~~~promql
# Available ratio của PVC, nếu kubelet/CSI export metric.
kubelet_volume_stats_available_bytes{
  namespace="monitoring",
  persistentvolumeclaim="prometheus-data-0"
}
/
kubelet_volume_stats_capacity_bytes{
  namespace="monitoring",
  persistentvolumeclaim="prometheus-data-0"
}
~~~

Đừng mặc định mọi CSI driver đều xuất <code>kubelet_volume_stats_*</code>. Một số backend không cung cấp node volume stats, metric có thể không hiện hoặc chỉ cung cấp subset. PVC status từ <code>kube-state-metrics</code> như <code>kube_persistentvolumeclaim_status_phase</code> mô tả **trạng thái object**, không thay thế measured free bytes và actual writes.

Với HA replicas, mỗi Prometheus Pod thường gắn PVC riêng. Kiểm từng PVC/Pod; một global PromQL sum có thể che replica đã đầy đĩa.

## 18. I/O pressure: disk còn trống vẫn có thể không ghi kịp

Đĩa không đầy nhưng WAL fsync tăng từ vài mili giây lên hàng trăm mili giây vẫn gây rủi ro backlog và scrape/ingest delay. Cần quan sát:

~~~promql
# Bytes ghi/giây của block device, không riêng Prometheus.
rate(node_disk_written_bytes_total[5m])

# Tỷ lệ thời gian disk có I/O trong cửa sổ, gần đúng busy fraction.
rate(node_disk_io_time_seconds_total[5m])

# Time spent writing I/O (seconds/s), không phải latency từng WAL fsync.
rate(node_disk_write_time_seconds_total[5m])
~~~

Các metrics <code>node_disk_*</code> đo **block devices trên node**, có thể bao gồm workloads khác hoặc thiết bị dm/NVMe/RAID; một PVC network storage không nhất thiết ánh xạ 1:1. Không lấy rate của <code>node_disk_write_time_seconds_total</code> chia cho rate <code>node_disk_written_bytes_total</code> rồi gọi là p99 latency của từng WAL write.

Để điều tra, kết hợp cloud block-volume IOPS/latency/queue depth, kubelet/CSI alerts, <code>iostat</code> hoặc dashboard hạ tầng được cấp quyền; so I/O thời điểm <code>fsync</code> chậm và compaction đang tạo block.

## 19. Retention theo size không phải hard cap

Các flags chính của Prometheus Server:

~~~text
--storage.tsdb.path=/prometheus
--storage.tsdb.retention.time=15d
--storage.tsdb.retention.size=400GB
--storage.tsdb.wal-compression
~~~

<code>retention.time</code> và <code>retention.size</code> áp dụng cho persistent blocks, và **điều kiện nào chạm trước có thể dẫn tới xóa blocks cũ trước**. Storage docs nêu:

- WAL và <code>chunks_head/</code> được **tính trong tổng kích thước khi xét size retention**, nhưng **retention chỉ xóa persistent blocks**, không tự xóa WAL/head theo cách giữ hard disk quota.
- Trong compaction, **block nguồn và block đích đồng thời tồn tại**; peak on-disk usage có thể vượt mức retention size tạm thời.
- Expired block cleanup chạy nền và có thể trễ; blocks phải hết hạn hoàn toàn mới đủ điều kiện xóa theo thời gian.
- Prometheus khuyến nghị đặt <code>retention.size</code> tối đa khoảng **80–85% dung lượng disk được cấp**, để còn buffer cho compaction/head/WAL.

**Ví dụ:** disk/PVC 500 GiB, size retention 450 GiB là quá sát. Nên cân nhắc mức khoảng 400–425 GiB hoặc thấp hơn tùy WAL/head peaks, compression, disk I/O và dung lượng khác cùng filesystem. Phần 15–20% buffer là nguyên tắc khởi đầu, **không phải bảo đảm** cho workload có spike cardinality lớn.

## 20. Tính dung lượng từ ingest rate (ước lượng, không dự đoán tuyệt đối)

Theo Prometheus Storage docs, một mô hình thô:

~~~text
block_data_bytes
  ≈ retention_seconds × ingested_samples_per_second × bytes_per_sample

disk_required
  > block_data_bytes + WAL/head + index/metadata
    + temporary compaction space + operating headroom
~~~

Ví dụ với **100.000 samples/s**, **7 ngày retention**, giả định **2 bytes/sample** trong blocks:

~~~text
7 ngày               = 604.800 seconds
Samples              = 100.000 × 604.800 = 60.480.000.000
Compressed block data ≈ 60,48 tỷ × 2 bytes = 120,96 GB (decimal)
~~~

Con số **120,96 GB chỉ là phần data blocks dự kiến**, không gồm đầy đủ series index, per-series metadata, WAL chưa compact, Head mmap chunks, compression variations, tombstones và transient compaction space. Một job high-cardinality có thể dùng nhiều bytes/sample hơn; histogram/native histogram cũng thay đổi kích thước thực.

Không dùng 2 bytes/sample làm estimate cho **raw WAL segments**: WAL chứa records phục vụ replay và theo tài liệu thường lớn hơn compressed blocks. Nếu HA có hai replicas độc lập, dung lượng mỗi bản sao phải được tính theo từng disk/replica, không lấy một replica rồi coi tổng fleet như vẫn vậy.

## 21. Ví dụ capacity khi cardinality tăng bất thường

Giả sử trước deploy:

~~~text
Ingest:       100.000 samples/s
Head series:  3.000.000
WAL dir:      ~8 GiB
Free disk:    180 GiB
~~~

Sau deploy một instrumentation thêm <code>user_id</code> vào labels:

~~~text
Ingest:       250.000 samples/s
Head series:  15.000.000
WAL dir:      ~21 GiB và còn tăng
Free disk:    70 GiB
~~~

Đừng lập tức xóa WAL. Tập trung vào **nguồn series mới**, xác định metric/label cardinality gây bùng nổ, rollback instrumentation hoặc giảm series ở nguồn theo quy trình thay đổi. Cùng lúc đánh giá disk headroom cho compaction và preservation of existing data.

Các metrics có thể kết hợp:

~~~promql
prometheus_tsdb_head_series

rate(prometheus_tsdb_head_series_created_total[5m])

sum by (instance) (
  rate(prometheus_tsdb_head_samples_appended_total[5m])
)

prometheus_tsdb_wal_storage_size_bytes
~~~

Với ứng dụng lớn, cân nhắc <code>promtool tsdb analyze</code> trên **snapshot/backup offline** phù hợp và các API/read-only tooling để điều tra top label cardinality; không chạy thao tác thay đổi TSDB trên production chỉ để đo.

## 22. Lỗi “disk full” có nhiều dạng khác nhau

| Triệu chứng | Giải thích | Bằng chứng cần kiểm |
|---|---|---|
| <code>no space left on device</code> | Bytes available cạn | <code>df -h</code>, PVC available, WAL/head |
| <code>no space left on device</code> khi bytes còn nhiều | Có thể **hết inode** | <code>df -i</code>, inode metrics |
| <code>read-only file system</code> | FS mount đã chuyển RO | node_filesystem_readonly, mount/kubelet/kernel logs |
| <code>permission denied</code> | UID/GID, volume ownership/SELinux/AppArmor | File permissions, security context |
| <code>input/output error</code> | Lỗi backend/device/CSI/network disk | Kernel/CSI logs và health storage |
| <code>fsync slow</code> | Disk I/O queue, noisy neighbor, burst limits | Fsync duration + node/cloud disk I/O |
| Compaction fail vì block write | Thiếu tạm disk, metadata/index lỗi | Compaction failure counter + TSDB logs |
| WAL truncation fail | Checkpoint/truncate I/O hoặc corruption | WAL truncation/checkpoint metrics + logs |
| Replay rất lâu sau restart | WAL lớn hoặc storage chậm | Replay duration, WAL size, ingest |
| Scrapes vẫn UP nhưng query data gaps | Backpressure hoặc append failures | WAL writes failed, samples appended, query consistency |

**Không gom hết thành “CPU Prometheus cao”**: nếu filesystem đã read-only, nâng CPU không giúp. Nếu hết inode, dọn block storage theo retention policy có thể cần thời gian; phải xác nhận FS thực và chọn phương án có bảo vệ dữ liệu.

## 23. Những lỗi lưu trữ là tín hiệu ưu tiên cao

Ví dụ các counter tăng nên được cảnh báo:

~~~promql
increase(prometheus_tsdb_wal_writes_failed_total[5m]) > 0

increase(prometheus_tsdb_wal_corruptions_total[1h]) > 0

increase(prometheus_tsdb_compactions_failed_total[30m]) > 0

increase(prometheus_tsdb_checkpoint_creations_failed_total[30m]) > 0

increase(prometheus_tsdb_head_truncations_failed_total[30m]) > 0
~~~

**Counter reset:** các series có thể reset khi Prometheus restart; <code>increase</code> được thiết kế để xử lý resets nhưng còn phụ thuộc samples trong cửa sổ. Nếu Prometheus vừa chết trước lần scrape thứ hai, query này có thể rỗng. Một hệ thống giám sát ngoài failure domain phải bổ sung <code>up</code>, endpoints và disk alerts.

Khi counter tăng một lần, tăng liên tục hoặc đồng thời nhiều counters, severity và remediation khác nhau. Ví dụ WAL write failure là lỗi gần đường ingest cần phản ứng nhanh; compaction failed sau một lần thử có thể cần đánh giá xu hướng trong khi ingest vẫn chạy.

## 24. Monitoring “Prometheus đang sống” phải nằm ngoài chính nó

~~~mermaid
flowchart LR
  TARGET["App/exporter targets"] --> P["Prometheus A<br/>TSDB trên PVC A"]
  P -->|"self-scrape /metrics"| P
  MON["Monitoring B / external blackbox"] -->|"GET /-/ready / metrics"| P
  NODE["node-exporter / kubelet PVC stats"] --> MON
  MON --> ALERT["Alertmanager / on-call"]
  P -. "Nếu P down, chính P không alert được" .-> ALERT
~~~

Một Prometheus tự scrape <code>localhost:9090/metrics</code> có giá trị rất lớn cho TSDB counters và latency, nhưng không đủ để báo khi chính process chết. Thiết kế nên có **external watcher** hoặc monitoring độc lập:

1. Poll <code>/-/ready</code> hoặc scrape <code>/metrics</code> từ bên ngoài với auth/TLS phù hợp.
2. Đọc disk/PVC stats từ một collector khác với Prometheus cần giám sát.
3. Gửi alert qua đường độc lập đủ khả năng hoạt động khi một Prometheus TSDB down.
4. Nếu có HA Prometheus, kiểm từng replica và storage tương ứng, không chỉ global dedup kết quả.

Một error counter không tăng **không phải** là trạng thái lành mạnh nếu metric đang stale hoặc Prometheus process không còn chạy.

## 25. Alerting rule cho WAL write failures

Ví dụ rule nhóm critical (đặt trong file rules được Prometheus kiểm tra theo release phù hợp):

~~~yaml
groups:
  - name: prometheus-storage-health
    interval: 30s
    rules:
      - alert: PrometheusWALWriteFailures
        expr: |
          increase(prometheus_tsdb_wal_writes_failed_total[5m]) > 0
        for: 0m
        labels:
          severity: critical
        annotations:
          summary: "Prometheus WAL có write failure"
          description: "Kiểm TSDB path/PVC/ENOSPC/RO/I/O của {{ $labels.instance }}"

      - alert: PrometheusWALCorruption
        expr: |
          increase(prometheus_tsdb_wal_corruptions_total[1h]) > 0
        for: 0m
        labels:
          severity: critical
        annotations:
          summary: "Prometheus TSDB WAL corruption đã được ghi nhận"
~~~

**Vì sao không cần ngưỡng lớn:** một lần ghi WAL lỗi hoặc ghi nhận corruption có thể ảnh hưởng dữ liệu mới nhất, cần điều tra ngay. Nhưng thời gian phản hồi và severity thực tế phải dựa trên SLO, HA replicas, mức độ mất dữ liệu, và có nguồn giám sát độc lập.

**Giới hạn:** nếu tiến trình chết ngay sau lỗi, bản thân rule của Prometheus có thể không được evaluate/notify. External monitor của Prometheus/volume vẫn là lớp bảo vệ bắt buộc.

## 26. Alerting rule cho compaction, checkpoint và Head

~~~yaml
groups:
  - name: prometheus-compaction-health
    interval: 30s
    rules:
      - alert: PrometheusCompactionFailures
        expr: |
          increase(prometheus_tsdb_compactions_failed_total[30m]) > 0
        for: 0m
        labels:
          severity: warning
        annotations:
          summary: "Compaction TSDB gặp lỗi, kiểm disk và blocks"

      - alert: PrometheusCheckpointCreationFailures
        expr: |
          increase(prometheus_tsdb_checkpoint_creations_failed_total[30m]) > 0
        for: 0m
        labels:
          severity: warning
        annotations:
          summary: "Checkpoint TSDB WAL tạo thất bại"

      - alert: PrometheusHeadTruncationFailures
        expr: |
          increase(prometheus_tsdb_head_truncations_failed_total[30m]) > 0
        for: 0m
        labels:
          severity: warning
        annotations:
          summary: "TSDB head truncation gặp lỗi"
~~~

Các alerts có thể là warning lần đầu nhưng cần nâng severity nếu đồng thời có disk near-full, WAL write failures hoặc lỗi lặp lại. Alert fatigue có thể được giảm bằng grouping/routing trong Alertmanager; **không nên bỏ luôn signal corruption hoặc WAL failures**.

## 27. Alert disk/PVC capacity: dùng đúng nguồn và đúng denominator

Ví dụ **kubelet PVC stats** khi metric có mặt:

~~~yaml
groups:
  - name: prometheus-external-disk
    rules:
      - alert: PrometheusPVCFreeSpaceLow
        expr: |
          (
            kubelet_volume_stats_available_bytes{
              namespace="monitoring",
              persistentvolumeclaim=~"prometheus-data-.*"
            }
            /
            kubelet_volume_stats_capacity_bytes{
              namespace="monitoring",
              persistentvolumeclaim=~"prometheus-data-.*"
            }
          ) < 0.15
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus PVC còn dưới 15% dung lượng khả dụng"
~~~

**Tài nguyên ở đây là ví dụ:** phải đổi namespace/PVC naming và thống nhất nhãn nếu kubelet xuất nhiều copies của cùng PVC. Chỉ áp khi metrics thực sự đo dung lượng **volume chứa TSDB**; không lấy PVC “Requested storage” từ KSM làm bytes free.

Với một node-exporter theo dõi mountpoint thực của TSDB:

~~~promql
(
  node_filesystem_avail_bytes{mountpoint="/var/lib/prometheus"}
  /
  node_filesystem_size_bytes{mountpoint="/var/lib/prometheus"}
) < 0.15
~~~

Thêm alerts riêng cho:

~~~promql
node_filesystem_readonly{mountpoint="/var/lib/prometheus"} == 1

(
  node_filesystem_files_free{mountpoint="/var/lib/prometheus"}
  /
  node_filesystem_files{mountpoint="/var/lib/prometheus"}
) < 0.10
~~~

**Đừng phát biểu “15% free luôn an toàn”.** Khi compaction tạo block lớn, buffer cần có thể vượt 15%; dùng lịch sử peak compaction/WAL, alert trước các ngưỡng thực tế của volume và quan sát thời gian tới cạn dung lượng.

## 28. Disk forecast có thể sai khi WAL/compaction theo chu kỳ

PromQL:

~~~promql
# Ước lượng bytes available sau 4 giờ,
# dựa vào đường thẳng fit theo 6h dữ liệu quá khứ.
predict_linear(
  node_filesystem_avail_bytes{
    mountpoint="/var/lib/prometheus"
  }[6h],
  4 * 3600
) < 0
~~~

<code>predict_linear</code> dành cho Gauge nhưng dự báo trên mô hình **tuyến tính**. Dung lượng TSDB lại thay đổi theo bậc/chủ kỳ: WAL tăng rồi truncate, compaction tạm nhân đôi blocks, retention cleanup giải phóng disk, một backfill hoặc traffic spike làm slope thay đổi. Vì vậy:

- Chỉ dùng forecast như **tín hiệu bổ sung**, không là bộ phận phán quyết duy nhất.
- Với low free space và rising WAL hoặc compaction failure, ưu tiên actual values/counters.
- Loại/đánh dấu những cửa sổ có resize PVC, migration hoặc snapshot.
- Xác nhận ít nhất vài lần compaction/retention cycles trước khi chọn thresholds.

Một alert p99 fsync chậm cũng nên được đánh giá theo baseline disk class và dạng summary; không lấy threshold 10ms áp cho mọi network storage.

## 29. Không dùng <code>retention.size</code> để dự đoán tuyệt đối “còn 20 GiB”

Ví dụ:

~~~text
PVC capacity:                  500 GiB
storage.tsdb.retention.size:  425 GiB
WAL + chunks_head peak:        55 GiB
Compaction transient:          65 GiB
Other files/metadata:          8 GiB

Temporary peak tổng: 425 + 55 + 65 + 8 = 553 GiB > 500 GiB
~~~

Các số trên chỉ là mô hình **giả định để thấy rủi ro**, không phải tỷ lệ chi phí cố định của Prometheus. Dù limit 425 GiB tương đương 85% PVC, ingest/churn cao và compaction peak vẫn có thể khiến disk đầy. Cần đo empirical WAL/head/compaction peaks để chọn retention size thấp hơn hoặc tăng capacity/split shards.

Nếu giảm retention, việc xóa blocks **không nhất thiết xảy ra ngay lập tức** và cũng không được xóa WAL chưa compact. Vì vậy đổi một flag retention trong lúc gần hết disk **không thể được xem là biện pháp giải cứu chắc chắn**.

## 30. Read-only API và lệnh hệ điều hành để quan sát đúng path

### Prometheus HTTP API

~~~bash
# READ-ONLY, endpoint chỉ truy cập trong mạng/quyền được cấp.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/flags'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/runtimeinfo'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb'
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active'
~~~

Từ <code>/status/flags</code>, ghi path và retention flags nếu API/version export chúng. <code>/status/tsdb</code> cung cấp thông tin head/cardinality theo API nhưng **không thay** filesystem free bytes.

### OS, chỉ đọc

~~~bash
# Đọc dung lượng và inodes của filesystem chứa TSDB,
# chạy trong mount namespace phù hợp (host hoặc container).
df -h /prometheus
df -i /prometheus

# Chỉ tính kích thước logical các phần TSDB,
# cần quyền đọc và path đúng; có thể tốn I/O trên disk lớn.
du -sh /prometheus/wal /prometheus/chunks_head
~~~

Trong môi trường tải nặng, <code>du</code> trên thư mục lớn có chi phí I/O; dùng metrics đã có và chọn cửa sổ ít ảnh hưởng hoặc backup/snapshot. **Không chạy** <code>rm</code>, <code>truncate</code>, <code>fsck</code>, <code>chown -R</code> hay compaction thủ công trên TSDB live để “thử”. Nếu thiếu quyền đọc mount, ghi blocker và phối hợp chủ hạ tầng.

## 31. Monitoring Prometheus Agent mode khác Server mode

Prometheus Agent mode hướng tới **scrape và remote-write**, không phục vụ các query/TSDB local blocks như Prometheus Server đầy đủ. Agent có WAL/queue và các metrics mang prefix <code>prometheus_agent_...</code> như:

~~~promql
prometheus_agent_active_series
prometheus_agent_samples_appended_total
prometheus_agent_corruptions_total
prometheus_agent_truncate_duration_seconds
~~~

**Không copy nguyên dashboard compaction của Server** sang Agent mode rồi coi <code>prometheus_tsdb_compactions_total</code> vắng mặt là lỗi. Agent không có cùng lifecycle tạo persistent TSDB blocks/compaction phục vụ query local. Tuy nhiên lỗi disk, WAL agent và remote write availability vẫn cần monitoring.

Ngoài ra, một Prometheus Server bật <code>remote_write</code> vẫn có WAL local cho Head/TSDB; **remote_write queue backlog** và remote backend write errors là một lớp riêng. WAL appends khỏe không chứng minh remote destination đã nhận hết samples, và remote write failures cũng không tự chứng minh local WAL đã corrupt.

## 32. Sự cố restart chậm: đọc replay duration trong ngữ cảnh

~~~promql
# Gauge phản ánh thời gian replay dữ liệu trên disk của lần startup.
prometheus_tsdb_data_replay_duration_seconds

# Gauge WAL bytes hiện tại.
prometheus_tsdb_wal_storage_size_bytes

# Series count sau khi startup và replay.
prometheus_tsdb_head_series
~~~

**Không** dùng <code>rate(prometheus_tsdb_data_replay_duration_seconds[5m])</code> như một Counter; đó là thời lượng của một lần replay, được báo bằng Gauge. Khi Prometheus vừa restart, cần kiểm readiness/health endpoints, logs replay/chunks, WAL size, disk I/O, giới hạn RAM và timespan mất scrape.

Nếu startup rất lâu:

1. Xác nhận PVC thật sự gắn đúng volume, không dùng emptyDir mới.
2. Kiểm disk I/O/latency và các warnings về WAL/checkpoint.
3. Kiểm có recent cardinality spike làm Head replay nặng.
4. Không xóa WAL để “tăng tốc” khi chưa có quyết định data loss được phê duyệt.
5. Nếu HA replica còn hoạt động, đảm bảo query/global dedup phục vụ dữ liệu trong lúc một bản replay.

## 33. Cấu hình một self-scrape job tối thiểu

~~~yaml
# Trích đoạn prometheus.yml, dùng cho mỗi Prometheus instance.
scrape_configs:
  - job_name: prometheus-self
    scrape_interval: 15s
    static_configs:
      - targets: ["127.0.0.1:9090"]
        labels:
          component: prometheus
~~~

Ví dụ giả định Prometheus web endpoint nằm cùng network namespace tại loopback và được phép đọc metrics qua HTTP. Trong deployment thực có HTTPS/auth/proxy, hoặc chạy sidecar/network namespaces khác, cần điều chỉnh <code>scheme</code>, <code>tls_config</code>, auth và target address. Không mở Prometheus web UI ra Internet chỉ để tự scrape.

**Dấu hiệu theo dõi:**

~~~promql
up{job="prometheus-self"}
scrape_samples_scraped{job="prometheus-self"}
prometheus_tsdb_wal_writes_failed_total
prometheus_tsdb_compactions_failed_total
~~~

Nếu có nhiều replicas, mỗi instance tự scrape bản thân, bảo đảm nhãn/identity phân biệt được khi đưa dữ liệu ra global monitoring; không cộng bừa các replicated counters.

## 34. Dashboard Grafana gợi ý cho storage health

| Nhóm panel | Truy vấn/nguồn | Diễn giải |
|---|---|---|
| Ingest samples/s | <code>rate(prometheus_tsdb_head_samples_appended_total[5m])</code> | Head ingest theo type |
| Active series | <code>prometheus_tsdb_head_series</code> | Cardinality Head |
| Series churn/s | <code>rate(prometheus_tsdb_head_series_created_total[5m])</code> | Tạo series nhanh |
| WAL bytes | <code>prometheus_tsdb_wal_storage_size_bytes</code> | Chu kỳ WAL growth/truncation |
| WAL write failures | <code>increase(prometheus_tsdb_wal_writes_failed_total[10m])</code> | Lỗi ghi gần ingest |
| WAL fsync mean | <code>rate(..._sum)/rate(..._count)</code> | Giây/fsync per instance |
| WAL corruptions | <code>increase(prometheus_tsdb_wal_corruptions_total[1h])</code> | Khả năng replay/khôi phục bị ảnh hưởng |
| Checkpoint/truncation failures | Các counters failures tương ứng | Head/WAL cleanup path |
| Compaction failures | <code>increase(prometheus_tsdb_compactions_failed_total[1h])</code> | Ghi/gộp persistent blocks |
| Compaction durations | Histogram <code>prometheus_tsdb_compaction_duration_seconds</code> | Phân bố theo events |
| Disk/PVC available | node-exporter hoặc kubelet volume stats | Dung lượng thực dùng |
| Inodes, readonly | <code>node_filesystem_files_free</code>/<code>readonly</code> | Không chỉ bytes |
| Disk I/O pressure | node-exporter/cloud storage telemetry | Fsync/compaction slowdown |
| Readiness from external source | Blackbox/external scraper | Phát hiện Prometheus process down |
| Last reload/startup | Prometheus runtime API và TSDB logs | Replay/volume issues |

Ở Grafana, label rõ **bytes**, **bytes/s**, **seconds**, **seconds/fsync**, **samples/s**, **active series**. Đặt thời gian hiển thị đủ thấy vài chu kỳ compaction/WAL; dashboard Last 5m có thể che điều kiện disk free giảm theo nhiều giờ.

## 35. Runbook: Prometheus đột ngột không ghi được TSDB

Đây là quy trình **xử lý sự cố an toàn, ưu tiên bảo toàn dữ liệu**. Các thao tác thay đổi volume, retention, resource hoặc sửa TSDB chỉ được thực hiện theo incident/change policy và có backup/rollback đã xác nhận.

### Bước 1 — Xác định phạm vi

Ghi:

~~~text
Prometheus instance/replica: ...
Data path thực tế: ...
PVC / node / volume ID: ...
Storage mode: Server / Agent: ...
First failed append (UTC): ...
Last successful scrape/query: ...
Current external readiness: ...
HA replica health: ...
~~~

Nếu nhiều HA replicas cùng bị lỗi, cần xem **failure domain chung**: cùng storage class, shared network disk, node pressure hoặc bug trong cấu hình/churn, thay vì mặc định mỗi Pod bị một lỗi riêng.

### Bước 2 — Đọc lỗi từ nguồn độc lập

- Node/PVC available bytes và inode free.
- Read-only filesystem indicator và kernel/CSI/cloud disk events.
- External watcher biết Prometheus còn phục vụ endpoints không.
- Scrape samples và WAL/compaction counters gần thời điểm lỗi, nếu Prometheus còn trả metrics.

**Đừng xem grafana panel không cập nhật là bằng chứng hệ thống ứng dụng không còn traffic**: có thể Prometheus chỉ mất khả năng ghi.

### Bước 3 — Phân biệt loại lỗi

| Dữ kiện | Hướng |
|---|---|
| <code>wal_writes_failed</code> tăng, disk bytes thấp | Khả năng ghi WAL trực tiếp bị ảnh hưởng |
| WAL writes ổn, compactions failed tăng | Background block compaction đang lỗi |
| <code>head_truncations_failed</code> tăng | Lỗi chuyển/truncate Head sau block creation |
| Checkpoint/truncations failures tăng | WAL cleanup path có vấn đề |
| Readonly=1 | Remount FS hoặc lỗi volume/CSI |
| Inode free gần 0 | ENOSPC do metadata inodes, không chỉ bytes |
| Fsync duration tăng mạnh, disk chưa đầy | Disk latency/IOPS saturation/noisy neighbor |
| Chỉ một replica down | Volume, node, secret/path khác giữa các replicas |

### Bước 4 — Giảm áp lực ingest có kiểm soát

Nếu có cardinality spike:

- Xác định thay đổi instrumentation/exporter gần nhất.
- Ưu tiên rollback dynamic labels không cần thiết, ví dụ user_id/request_id/raw path.
- Đánh giá giảm cardinality ở nguồn hoặc sửa scrape policy với approval; **không** tắt metrics cho SLO critical tùy tiện.
- Nếu có HA/remote backend, xác nhận global query tiếp tục bao phủ nguồn và dữ liệu mới.

Hạn chế ingest có thể giúp giảm WAL growth mới, nhưng **không tự xóa phần WAL đã cần cho replay**.

### Bước 5 — Khôi phục capacity đúng lớp

Khi xác định do thiếu disk, các lựa chọn theo runbook gồm mở rộng PVC/volume nếu storage class hỗ trợ, bổ sung shard/instance với kế hoạch lịch sử hoặc điều chỉnh retention **sau khi đánh giá**. Không tự xóa các files trong <code>wal/</code>, <code>chunks_head/</code> hoặc blocks để đổi lấy disk free nhanh.

Nếu block/WAL corruption đã xảy ra, phải **giữ bằng chứng và snapshot/backup** trước mọi recovery action; việc xóa corrupt WAL/blocks nếu bắt buộc là phương án cuối có nguy cơ mất dữ liệu, không phải lab/thao tác mặc định.

### Bước 6 — Xác minh sau khôi phục

~~~promql
up{job="prometheus-self"}

increase(prometheus_tsdb_wal_writes_failed_total[10m])

increase(prometheus_tsdb_compactions_failed_total[1h])

prometheus_tsdb_wal_storage_size_bytes

prometheus_tsdb_head_series
~~~

So trước/sau cho **disk available, inodes, read-only, fsync duration, append rate, compaction state**. Đồng thời xác nhận các SLO/recording rules có data và alerts không bị che bởi gap của chính Prometheus.

### Bước 7 — Kết luận bằng bằng chứng chứ không chỉ “Pod Running”

Một sự cố không nên đóng khi chỉ thấy Pod restart thành công. Cần chứng minh đường **scrape → append/WAL → compaction → disk capacity** hoạt động, các nguồn HA/remote không bị hỏng, và vùng dữ liệu mất (nếu có) đã được ghi vào incident report.

## 36. Bảng chẩn đoán nhanh

| Triệu chứng | Kiểm tra trước | Không được suy luận vội |
|---|---|---|
| WAL bytes tăng liên tục | Ingest/churn và thời điểm checkpoint | “WAL corrupt” chỉ vì size cao |
| WAL writes failure > 0 | Filesystem bytes/inodes/RO/permissions | “Network scrape lỗi” |
| Compaction duration tăng | Disk IO, block size, event count | “Mọi scrape đều chậm” |
| Không có compaction 15 phút | Blocks sẵn có, minBlockDuration | “Compaction bị chết” |
| Compactions failed tăng | Logs, ENOSPC, corrupt block | “Cứ xóa block mới nhất” |
| WAL corruption tăng | Logs/backup/RPO/volume health | “Xóa wal cho hết lỗi” |
| WAL fsync p99 tăng | Disk latency/class/queue depth | “Disk đã hết dung lượng” |
| Disk avail thấp nhưng WAL nhỏ | Blocks/index/other data/snapshots | “WAL là nguyên nhân” |
| Retention.size set nhưng FS vẫn đầy | WAL/head/compaction peaks và cleanup delay | “Retention bị hỏng chắc chắn” |
| Filesystem read-only | Kernel/CSI/cloud volume | “Chỉ cần tăng RAM” |
| Disk bytes còn nhưng ENOSPC | Inodes, quotas/reservations | “Phép đo bytes sai” |
| Head series tăng đột ngột | Label cardinality/exporter change | “Do số Pods tăng tương ứng” |
| Ingest samples/s giảm | Scrape health, appends, source target | “Traffic giảm” |
| Replay startup lâu | WAL/chunks size, IO, memory | “Xóa WAL để boot nhanh” |
| One HA replica UP, replica B DOWN | PVC/Node riêng từng instance | “Toàn cụm HA đã khỏe” |
| Prometheus không alert cho chính nó | External monitoring architecture | “Alert rule WAL đúng là đủ” |
| node-exporter disk free = 90% nhưng PVC full | Mountpoint/volume mapping khác | “PVC telemetry chắc sai” |
| PVC metric vắng | CSI volume stats support | “Đĩa không còn” |
| Compaction success nhưng remote backend thiếu samples | Remote write queue/receiver | “Local WAL đảm bảo remote delivery” |
| Agent metric compactions vắng | Agent mode không có full block compaction | “TSDB compaction lỗi” |

## 37. Lab A — Phân loại metrics WAL, compaction và Head

**Mục tiêu:** quan sát TSDB metrics **read-only**, không gây lỗi ghi/compaction nhân tạo. Dùng một Prometheus sandbox hoặc Prometheus production có quyền đọc.

### Bước 1 — Query các metric families

~~~bash
curl -fsS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=prometheus_tsdb_wal_storage_size_bytes'

curl -fsS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=prometheus_tsdb_head_series'

curl -fsS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=prometheus_tsdb_compactions_total'

curl -fsS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=prometheus_tsdb_wal_writes_failed_total'
~~~

### Bước 2 — Điền bảng

| Metric | Type | Giá trị | Xu hướng | Phạm vi lỗi |
|---|---|---|---|---|
| WAL bytes | Gauge | ... | Tăng/giảm chu kỳ | WAL storage |
| WAL writes failed | Counter | ... | Chỉ quan tâm tăng | Ghi |
| Head series | Gauge | ... | Cardinality | RAM/index/WAL |
| Compactions total | Counter | ... | Tăng theo events | Background compaction |

### Bước 3 — Giải thích

Với WAL bytes tăng, nêu thêm **hai điều kiện** phải quan sát trước khi quyết định bất thường (ví dụ ingest tăng, checkpoint errors, disk available, compaction lags). Không coi một gauge tăng là đủ kết luận.

**PASS lab A:** gọi đúng Counter/Gauge/Histogram/Summary, nhận diện đúng nguồn metric, không chạy bất kỳ API mutating nào.

## 38. Lab B — Đo đúng fsync average và compaction histogram

### Bước 1 — Fsync Summary

~~~promql
rate(prometheus_tsdb_wal_fsync_duration_seconds_sum[5m])
/
clamp_min(
  rate(prometheus_tsdb_wal_fsync_duration_seconds_count[5m]),
  1e-9
)
~~~

Kết quả là giây/fsync **theo từng labelset trùng nhau**. Nếu metric chỉ có ở một TSDB instance, không cần <code>sum</code>. Khi nhiều replicas, giữ nhãn instance/replica phù hợp.

### Bước 2 — Histogram compaction

~~~promql
histogram_quantile(
  0.95,
  sum by (instance, le) (
    rate(prometheus_tsdb_compaction_duration_seconds_bucket[6h])
  )
)

increase(prometheus_tsdb_compaction_duration_seconds_count[6h])
~~~

Đọc cả số events và duration; nếu count tăng rất ít, p95 là ước lượng không đủ mạnh. Summary quantile WAL không được cộng để tính global p95.

**PASS lab B:** giải thích rõ vì sao fsync Summary mean dùng <code>_sum/_count</code>, còn histogram compaction p95 dùng <code>_bucket</code> giữ <code>le</code>.

## 39. Lab C — Đối chiếu filesystem và PVC (chỉ đọc)

Trong một cluster Kubernetes có Prometheus PVC được phép quan sát:

~~~bash
# READ-ONLY object inventory.
kubectl get pvc -n monitoring
kubectl get pods -n monitoring -o wide

# Không thay đổi storage hoặc restart Pod trong lab.
~~~

Trên Prometheus:

~~~promql
kubelet_volume_stats_available_bytes{namespace="monitoring"}

kubelet_volume_stats_capacity_bytes{namespace="monitoring"}

node_filesystem_avail_bytes

node_filesystem_readonly
~~~

### Câu hỏi

1. PVC nào thực sự được Pod Prometheus mount cho <code>storage.tsdb.path</code>?
2. <code>kubelet_volume_stats_*</code> có được CSI driver xuất không?
3. Node exporter nhìn đúng mountpoint tương ứng hay chỉ root FS?
4. Có disk bytes, inode free và readonly signals đủ không?
5. Vì sao <code>kube_persistentvolumeclaim_resource_requests_storage_bytes</code> từ KSM chỉ là **requested capacity**, không phải remaining free bytes?

**PASS lab C:** ghi chính xác volume/namespace/host mount mapping; nếu thiếu CSI stats, ghi “không có nguồn” và thiết kế bổ sung, không tự giả lập free bytes bằng PVC request.

## 40. Lab D — Capacity và transient compaction

Số liệu giả định:

~~~text
Samples/s:                    100.000
Retention:                    7 ngày
Block bytes/sample estimate:  2
PVC capacity:                 500 GiB
WAL + Head peak estimate:     55 GiB
Compaction overlap estimate:  65 GiB
~~~

**Câu 1:** block data lý thuyết bao nhiêu bytes?

~~~text
100.000 × 7 × 86.400 × 2 = 120.960.000.000 bytes
                         ≈ 120,96 GB decimal
                         ≈ 112,65 GiB
~~~

**Câu 2:** nếu chỉ tính block data + WAL/Head peak + compaction overlap, cần ít nhất khoảng?

~~~text
112,65 + 55 + 65 = 232,65 GiB
~~~

Đây chưa gồm index/metadata, các files khác và buffer để chịu anomalies. Đừng kết luận PVC 233 GiB là đủ. Phải đo **bytes/sample thực** và disk usage lịch sử qua ít nhất vài compaction cycles.

**Câu 3:** vì sao <code>retention.size=450GiB</code> trên PVC 500 GiB rủi ro? Vì head/WAL và compaction overlap cộng thêm, có thể vượt capacity. Không xem retention.size là hard quota.

**PASS lab D:** tính đúng đơn vị GB vs GiB và lập luận được vì sao cần headroom.

## 41. Lab E — Thiết kế alerts đủ để phát hiện cả khi Prometheus chết

**Bài lab kiến trúc, không ngắt production.** Cho hai monitors:

~~~text
Prometheus A: tự scrape /metrics; ghi WAL/TSDB trên PVC A.
Monitor B: scrape A và node/PVC exporter độc lập; có đường Alertmanager.
~~~

### Câu hỏi

1. Nếu Prometheus A bị ENOSPC rồi chết, tại sao rule <code>increase(prometheus_tsdb_wal_writes_failed_total[5m])</code> chạy trong A không bảo đảm alert?
2. Monitor B có thể cảnh báo từ <code>up{job="prometheus-a"} == 0</code> không?
3. Khi A biến mất khỏi service discovery, <code>up</code> series có thể trở thành stale; monitor B cần expected target inventory/absent detection như thế nào?
4. Disk/PVC stats có nên do một agent nằm ngoài A thu thập không?
5. HA replica B của Prometheus A có tự cứu WAL của replica A không?

Gợi ý độc lập:

~~~promql
# Trong Monitor B, với target A tồn tại trong SD:
up{job="prometheus-a"} == 0

# Trong Monitor B, khi A mất khỏi SD và up series biến mất:
absent_over_time(up{job="prometheus-a"}[10m])
~~~

<code>absent_over_time</code> chỉ phát hiện thiếu toàn bộ các series thỏa selector, không xác nhận từng replica/instance bị thiếu nếu job còn một target khác. Để kiểm từng replica, cần expected inventory ngoài TSDB và quy tắc riêng theo instance.

**PASS lab E:** mô tả đúng failure domain và trả lời vì sao self-monitoring cần một external watchdog.

## 42. Case study A — WAL phình vì churn từ nhãn động

Nhóm phát hành metric:

~~~text
http_requests_total{route="/users/12345"}
http_requests_total{route="/users/67890"}
http_requests_total{route="/users/12346"}
... hàng triệu path khác nhau mỗi ngày
~~~

Sau deploy:

~~~text
prometheus_tsdb_head_series:          2M → 12M
prometheus_tsdb_head_series_created_total rate: tăng nhiều lần
prometheus_tsdb_wal_storage_size_bytes:    tăng đáng kể
compaction_duration_seconds:               tăng
disk free:                                  giảm nhanh
~~~

**Chẩn đoán:** nhãn <code>route</code> chứa path cụ thể thay vì route template, tạo cardinality/churn. Hậu quả đi qua **Head index, WAL series records, block index và compaction**.

**Giải pháp:** sửa instrumentation để ghi <code>route="/users/{id}"</code> hoặc route template tương đương; rollout/canary theo owner, giữ nguyên data hiện hữu và retention cleanup tự nhiên. Xóa WAL không giải quyết nguyên nhân và có thể làm mất samples mới nhất.

## 43. Case study B — Compaction fail vì hết chỗ tạm

Một Prometheus đặt <code>retention.size</code> gần bằng dung lượng PVC. Khi compaction bắt đầu gộp blocks, block đích cần thêm dung lượng trong khi blocks nguồn chưa xóa:

~~~text
Trước compaction:      disk free 28 GiB
New block cần ghi:     ~40 GiB
Compaction attempts:   fail, ghi log ENOSPC
WAL append:            có thể còn chạy tạm thời
Disk:                  gần full
~~~

**Phân tích:** giới hạn retention không giải phóng block nguồn trước khi compaction hoàn tất vì làm vậy mất dữ liệu. Chuyển sang retained size nhỏ hơn sau sự cố không bảo đảm disk được giải phóng tức thì.

**Ứng phó:** đo thực disk/volume, đánh giá mở rộng PVC/capacity, giảm high cardinality upstream và kiểm backup/HA availability. Sau khi khôi phục headroom, xác nhận số failed counters không tăng thêm, compaction thành công và free bytes phục hồi theo chu kỳ.

## 44. Case study C — Prometheus down nhưng không ai nhận alert

Một nhóm chỉ có một Prometheus, tự scrape <code>127.0.0.1:9090/metrics</code> và đặt rule:

~~~promql
increase(prometheus_tsdb_wal_writes_failed_total[5m]) > 0
~~~

Khi filesystem chuyển read-only, process bị lỗi và không evaluate được rules. Alertmanager không nhận notification mới, đội trực chỉ phát hiện khi Grafana dashboard ngừng cập nhật.

**Bài học:** tự giám sát cung cấp thông tin sâu về TSDB nhưng **không thay** external availability/disk monitoring. Thiết kế một Monitor B (hoặc dịch vụ giám sát bên ngoài) theo dõi endpoint Prometheus A, node/PVC và có notification path độc lập. Kiểm blind spots cả khi DNS discovery xóa target.

## 45. Backup, snapshot và WAL corruption: giới hạn của thao tác khôi phục

Tài liệu Prometheus Storage khuyến nghị tạo **TSDB snapshot** cho backup nhất quán thay vì sao chép tùy tiện các block/WAL files trên một TSDB đang ghi. Snapshot có thể được tạo qua **Admin API khi chủ hệ thống đã cấp quyền và cho phép**, nhưng đó là thao tác ảnh hưởng storage và **không được thực hiện trong các lab chỉ đọc của bài**.

Các nguyên tắc:

1. **Backup phải có RPO/RTO:** chấp nhận mất tối đa bao nhiêu phút dữ liệu và phục hồi trong bao lâu.
2. **Không coi WAL là backup:** WAL chỉ phục vụ replay phần Head chưa thành block; mất PVC vẫn có thể mất cả WAL và blocks.
3. **Không copy live WAL một cách tùy tiện:** sao lưu thiếu đồng bộ có thể không nhất quán; snapshot/backup workflow là lựa chọn được khuyến nghị.
4. **Không phục hồi bằng cách xóa corrupt blocks/WAL ngay:** chỉ cân nhắc sau khi có backup/evidence và đánh giá data loss.
5. **Cần kiểm filesystem:** Prometheus local TSDB đòi semantics filesystem phù hợp; docs cảnh báo NFS/EFS không được hỗ trợ và có thể gây corruption không phục hồi.
6. **Kiểm tra restore thật:** backup tồn tại không chứng minh restore/query/replay có thể hoạt động; cần thử trên môi trường cô lập được phép.
7. **HA không phải backup dài hạn:** hai Prometheus replicas có thể cùng chịu lỗi shared storage class, bug hoặc cấu hình retention sai; cần chiến lược dài hạn nếu SLO yêu cầu.

### Bảng cảnh báo phương án nguy hiểm

| Biện pháp đề xuất | Vì sao rủi ro | Cách an toàn hơn |
|---|---|---|
| Xóa file trong <code>wal/</code> để có free bytes | Mất samples chưa có trong blocks, ảnh hưởng replay | Mở rộng volume/giảm nguồn dữ liệu mới sau đánh giá |
| Xóa <code>chunks_head/</code> | Mất Head mmap data và có thể ảnh hưởng tính toàn vẹn | Dùng recovery runbook có backup, không lab |
| Xóa block ULID khi Prometheus đang chạy | Query/index có thể không nhất quán, mất lịch sử | Retention chính thức hoặc snapshot/restore có kiểm soát |
| Chạy <code>fsck</code> trên live mounted volume | Có thể gây corruption/tạm ngưng I/O | Phối hợp storage owner, snapshot và maintenance window |
| Tăng <code>retention.size</code> để “đỡ đầy” | Giữ thêm blocks, tăng pressure | Giảm retention hợp lý sau capacity review |
| Tắt WAL compression vì thấy CPU cao | WAL có thể phình hơn, tăng disk write | Đo CPU/disk trade-off theo version rồi canary |
| Khởi động Prometheus trên NFS để chia sẻ TSDB | Không được support POSIX semantics theo docs | Dùng storage class hỗ trợ, HA replicas riêng hoặc remote storage phù hợp |

## 46. Bài thực hành tổng hợp: ra quyết định từ ba tín hiệu

Giả sử monitor ngoài ghi:

~~~text
Timestamp UTC:                             10:00
node_filesystem_avail_bytes / size_bytes:  0,07
node_filesystem_readonly:                  0
prometheus_tsdb_wal_writes_failed_total:   +0 trong 10 phút
prometheus_tsdb_compactions_failed_total:  +2 trong 30 phút
prometheus_tsdb_wal_storage_size_bytes:    tăng nhẹ
prometheus_tsdb_head_series:               ổn định
prometheus self-scrape up:                 1
~~~

### Bước 1 — Ưu tiên nguyên nhân

Free disk khoảng **7%**, compaction failures tăng; có khả năng **không đủ chỗ tạo block mới**, dù WAL writes chưa lỗi. Đây là tình huống **chưa hỏng đường ingest nhưng đang có nguy cơ**. Không kết luận “ổn” vì <code>up=1</code> và WAL error counter chưa tăng.

### Bước 2 — Cần thêm bằng chứng nào?

- Logs của compactor, errno và block ULIDs liên quan.
- Disk/PVC mount đúng storage.tsdb.path, inodes và IO errors.
- Peak compaction block size, WAL/head footprint và retention settings.
- Head series/churn/ingest rate trong 24 giờ để biết xu hướng.
- HA replica và backup/remote source availability nếu cần chuyển traffic.

### Bước 3 — Kế hoạch hành động an toàn

Xem xét capacity expansion với storage owner, cảnh báo disk dưới ngưỡng, giảm cardinality ở nguồn nếu có spike, dự phòng ngắn hạn và giám sát compaction success sau khôi phục. **Không xóa WAL**; nếu không đủ quyền mở rộng volume, báo incident và áp dụng runbook của tổ chức.

**PASS thực hành:** người học xác định rủi ro **trước khi WAL bắt đầu báo lỗi**, nêu biện pháp không phá dữ liệu và chứng minh được vì sao error counters ở hai lớp khác nhau có thể không cùng tăng.

## 47. Câu hỏi tự đánh giá có đáp án

**1. WAL là gì trong Prometheus TSDB?**

**Đáp án:** write-ahead log phục vụ khôi phục Head sau crash/restart trước khi dữ liệu thành persistent blocks; không phải backup dài hạn.

**2. WAL segments mặc định có kích thước khoảng bao nhiêu?**

**Đáp án:** khoảng **128 MiB/segment** theo Prometheus Storage docs; kiểm version/flags nếu có tùy biến.

**3. WAL được giữ tối thiểu bao nhiêu segments theo tài liệu?**

**Đáp án:** tối thiểu **ba** segments, và có thể nhiều hơn để giữ dữ liệu Head cần replay.

**4. Blocks ban đầu thường có khoảng thời gian bao lâu?**

**Đáp án:** khoảng **hai giờ**; background compaction có thể tạo blocks lớn hơn.

**5. Vì sao compaction cần extra free space?**

**Đáp án:** trong lúc viết block đích, blocks nguồn vẫn phải còn trên disk để bảo toàn dữ liệu tới khi compaction thành công.

**6. WAL checkpoint khác background compaction ở đâu?**

**Đáp án:** checkpoint/truncation phục vụ quản lý WAL/replay; compaction gộp persistent blocks cho lưu trữ/query.

**7. <code>prometheus_tsdb_wal_storage_size_bytes</code> là Counter hay Gauge?**

**Đáp án:** **Gauge bytes**, tăng và giảm theo WAL writes, checkpoint/truncation; không dùng <code>rate</code> như Counter.

**8. WAL bytes tăng một giờ có chắc là lỗi?**

**Đáp án:** không. Nó có thể tăng hợp lệ theo ingest rồi giảm sau truncate; cần đối chiếu failures, time window và disk.

**9. Metric nào là dấu hiệu WAL write đã thất bại?**

**Đáp án:** <code>prometheus_tsdb_wal_writes_failed_total</code>, đánh giá mức tăng qua <code>increase()</code>.

**10. Metric nào báo WAL corruption?**

**Đáp án:** <code>prometheus_tsdb_wal_corruptions_total</code>; một event cần điều tra mức độ ảnh hưởng dữ liệu.

**11. <code>prometheus_tsdb_compactions_failed_total</code> khác WAL writes failures thế nào?**

**Đáp án:** nó đo compaction block lỗi, không trực tiếp đo append/WAL write failures. Một lớp có thể lỗi khi lớp kia vẫn tạm khỏe.

**12. Fsync duration metric có dạng Summary hay Histogram ở implementation được đối chiếu?**

**Đáp án:** **Summary**, với <code>_sum</code> và <code>_count</code>; kiểm phiên bản trên /metrics.

**13. Tính mean fsync duration bằng công thức nào?**

**Đáp án:** <code>rate(fsync_duration_seconds_sum[W]) / rate(fsync_duration_seconds_count[W])</code> trên cùng instance/labelset.

**14. Có thể lấy trung bình p99 Summary của hai Prometheus để có p99 toàn fleet không?**

**Đáp án:** không. Summary quantiles không merge như histogram buckets; phải giữ từng instance hoặc dùng dữ liệu phân phối phù hợp.

**15. Compaction duration trong bài là loại metric nào?**

**Đáp án:** **Histogram** <code>prometheus_tsdb_compaction_duration_seconds</code>, có các series <code>_bucket/_sum/_count</code>.

**16. Vì sao p95 compaction [5m] có thể không có ý nghĩa?**

**Đáp án:** events compaction thưa; cửa sổ ngắn có thể có quá ít hoặc không có observations.

**17. <code>prometheus_tsdb_head_series</code> phản ánh điều gì?**

**Đáp án:** số active series trong Head, là tín hiệu cardinality; không phải trực tiếp bytes disk.

**18. <code>prometheus_tsdb_head_samples_appended_total</code> dùng để làm gì?**

**Đáp án:** đo số samples được append vào Head theo loại (version-dependent); rate cho ingest throughput, không đồng nghĩa mọi scrape samples đều đã giữ.

**19. <code>scrape_samples_scraped</code> có chứng minh WAL fsync thành công không?**

**Đáp án:** không; nó mô tả sample count đọc từ target trong lần scrape, không thay WAL write/fsync/disk signals.

**20. <code>retention.size</code> có là giới hạn cứng không thể vượt của disk usage không?**

**Đáp án:** không. WAL/head và compaction transient space vẫn có thể làm disk usage vượt mức cấu hình.

**21. Prometheus Storage docs khuyến nghị size retention tối đa khoảng bao nhiêu % allocated disk?**

**Đáp án:** khoảng **80–85%**, còn lại buffer; workload với WAL/compaction peak lớn có thể cần buffer hơn.

**22. Vì sao <code>node_filesystem_avail_bytes</code> khác <code>free_bytes</code>?**

**Đáp án:** <code>avail_bytes</code> phản ánh bytes khả dụng cho process không đặc quyền trên FS có reserved blocks.

**23. Disk đầy do inode có thể xảy ra khi free bytes vẫn còn không?**

**Đáp án:** có. Kiểm <code>df -i</code> và filesystem inode metrics.

**24. Trong Kubernetes, một PVC request 500GiB có chứng minh PVC đang trống 500GiB không?**

**Đáp án:** không. Requested capacity không phải measured free space; dùng kubelet volume stats/CSI khi có.

**25. Tại sao node-exporter mountpoint có thể không trùng PVC mount path trong Pod?**

**Đáp án:** khác mount namespace/host path/CSI mapping; phải đối chiếu volume thật thay vì match chuỗi tên đường dẫn.

**26. <code>node_filesystem_readonly=1</code> có thể giải thích WAL write failure không?**

**Đáp án:** có; filesystem bị remount read-only khiến đường ghi TSDB lỗi dù disk bytes có thể còn.

**27. Fsync duration cao nhưng disk free lớn có thể là gì?**

**Đáp án:** I/O latency/queue depth/noisy neighbor/IOPS limits, không nhất thiết disk full.

**28. Vì sao không dùng <code>rate(prometheus_tsdb_wal_storage_size_bytes[5m])</code>?**

**Đáp án:** gauge có thể giảm hợp lệ; dùng <code>delta</code>/<code>deriv</code> cho xu hướng và failure counters để kết luận.

**29. <code>prometheus_tsdb_data_replay_duration_seconds</code> cho biết gì?**

**Đáp án:** thời gian replay data trên disk trong quá trình startup, dạng Gauge, không phải Counter.

**30. Một self-scrape target DOWN và chính Prometheus chết có tự alert được không?**

**Đáp án:** không đáng tin. Cần external monitoring/watchdog không cùng failure domain.

**31. Vì sao global query qua HA có thể che một replica disk full?**

**Đáp án:** replica còn lại vẫn phục vụ dữ liệu và query/dedup thành công; phải monitor **từng instance/PVC**.

**32. Prometheus Agent mode có cùng full-block compaction như Server mode không?**

**Đáp án:** không. Agent là mô hình WAL/remote-write-oriented, dùng metric family phù hợp, không sao chép nguyên alerts Server compaction.

**33. Remote Write không gửi được samples có tự chứng minh local WAL corrupt không?**

**Đáp án:** không. Remote queue/receiver/network khác với TSDB WAL append; phải theo dõi độc lập.

**34. Tại sao xóa <code>wal/</code> thủ công là một “cách dọn disk” nguy hiểm?**

**Đáp án:** có thể mất dữ liệu mới chưa thành blocks, làm hỏng khả năng replay; chỉ recovery có backup và phê duyệt mới được xem xét biện pháp phá hủy.

**35. Có thể dùng NFS/EFS tùy ý cho local Prometheus TSDB không?**

**Đáp án:** không; Prometheus storage docs cảnh báo các filesystem không tuân thủ POSIX và NFS/EFS không được hỗ trợ cho local TSDB.

**36. Compaction failure counter không tăng chứng minh ổ đĩa ghi được không?**

**Đáp án:** không. Có thể compaction chưa chạy hoặc Prometheus/metrics đã stale; cần WAL counters, disk metrics và external monitor.

**37. Đã có backup file TSDB, có chắc phục hồi được không?**

**Đáp án:** không. Cần backup workflow nhất quán, snapshot khi phù hợp và thử restore trên hệ thống cô lập.

**38. Khi cả disk free và WAL writes khỏe nhưng compaction failed tăng, ưu tiên gì?**

**Đáp án:** logs compactor, block metadata, I/O/permissions, headroom transient và trạng thái các blocks; không tự xóa block.

**39. Vì sao giảm retention lúc gần hết disk không phải phương án bảo đảm cứu ngay?**

**Đáp án:** cleanup chạy nền/blocks phải đủ điều kiện xóa, còn WAL/head không thể bị loại tùy ý theo retention.size.

**40. Ba điều kiện căn bản để nghiệm thu storage health là gì?**

**Đáp án:** (1) WAL ghi/replay không lỗi, (2) compaction/checkpoint/head lifecycle khỏe, (3) filesystem/PVC còn capacity, inodes và khả năng ghi với external monitoring độc lập.

## 48. Checklist nghiệm thu WAL, compaction và disk health

| Nhóm | Điều cần kiểm | Bằng chứng PASS |
|---|---|---|
| **Inventory** | Prometheus Server hay Agent? | Version và runtime mode rõ |
| Inventory | TSDB <code>--storage.tsdb.path</code> là gì? | Đọc flags và xác minh volume thật |
| Inventory | Mỗi HA replica có PVC/node riêng? | Inventory từng filesystem, không chỉ global total |
| **WAL** | Write failure Counter | Không tăng; có alert khi tăng |
| WAL | Fsync Summary | Có <code>_sum/_count</code>, mean và baseline latency |
| WAL | Storage size | Nắm chu kỳ WAL growth/truncation và peak |
| WAL | Corruption events | Không tăng; có recovery/backup escalation |
| WAL | Checkpoint creation/deletion failures | Có giám sát counters đúng tên |
| WAL | WAL truncation failures | Có giám sát riêng với Head truncation |
| WAL | WAL replay startup duration | Có baseline và phân tích khi restart lâu |
| **Head** | Head series | Biết cardinality và xu hướng tăng |
| Head | Series creation/churn | Có threshold cho label explosion |
| Head | Samples appended/s | Đo theo sample type và tổng đúng phạm vi |
| Head | Head truncation failures | Có cảnh báo và runbook |
| **Compaction** | Compactions total | Hiểu events thưa; không đòi mỗi 5 phút phải tăng |
| Compaction | Duration histogram | Dùng <code>_bucket</code>, giữ <code>le</code> |
| Compaction | Compactions failed | Alert và logs investigation |
| Compaction | Temporary headroom | Có buffer khi block nguồn + đích cùng tồn tại |
| **Retention** | Time/size flags | Biết điều kiện nào kích hoạt cleanup |
| Retention | Size threshold | Không xem là hard disk cap |
| Retention | Sizing | Có bytes/sample, WAL/head/index, compaction peaks |
| **Filesystem** | Dung lượng khả dụng | Đo đúng mount/PVC, không dùng sai root FS |
| Filesystem | Inodes | Có free/total hoặc phương án giám sát tương đương |
| Filesystem | Read-only/error | Có tín hiệu và xử lý lỗi volume/CSI |
| Filesystem | Disk I/O latency | Có số liệu node/cloud phù hợp backend thực |
| Filesystem | Storage support | Filesystem đáp ứng Prometheus POSIX requirements, không dùng NFS/EFS unsupported |
| **Alerts** | WAL failures/corruptions | Severity phù hợp, không che missing data |
| Alerts | Compaction/checkpoint failures | Không chỉ nhìn <code>up</code> |
| Alerts | Low disk/inode/readonly | Nguồn ngoài Prometheus A |
| Alerts | Prometheus process DOWN | External watcher/expected inventory |
| Alerts | HA copies | Mỗi replica được kiểm riêng, không bị dedup che |
| **Safety** | Backup/snapshot/restore | Có RPO/RTO, backup nguyên vẹn và test restore |
| Safety | Runbook | Không xóa WAL/chunks_head/ULID blocks tùy tiện |
| Safety | Rollback/canary | Có owner, change plan và evidence sau thay đổi |
| **Readback** | Query/metrics quay lại | Đủ samples, disk headroom, compaction success |
| Readback | SLO/alerts không mất dữ liệu | Ghi nhận mọi gap và ảnh hưởng |

**Không nghiệm thu** nếu disk vẫn dưới ngưỡng an toàn, <code>up=1</code> nhưng WAL failures tăng, hoặc hệ thống không thể cảnh báo khi một Prometheus process/PVC chết. Một triển khai “đã lên Pod” chưa đủ chứng minh dữ liệu bền vững.

## 49. Tài liệu tham khảo chính thức

Các metric names được kiểm bằng **Prometheus TSDB source** và tài liệu storage. Khi sử dụng, kiểm đúng release đang vận hành vì Prometheus Server và Agent mode khác nhau:

- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): cấu trúc TSDB, WAL segments, checkpoint/head, blocks 2 giờ, compaction, retention time/size, disk buffer 80–85%, POSIX/NFS warnings, backup/restore.
- [Prometheus — TSDB WAL implementation](https://github.com/prometheus/prometheus/blob/main/tsdb/wlog/wlog.go): các metrics <code>prometheus_tsdb_wal_*</code> (fsync duration, write failures, WAL bytes, segment, truncations).
- [Prometheus — TSDB Head implementation](https://github.com/prometheus/prometheus/blob/main/tsdb/head.go): <code>prometheus_tsdb_head_*</code>, checkpoint failures, WAL corruption, replay duration.
- [Prometheus — TSDB database implementation](https://github.com/prometheus/prometheus/blob/main/tsdb/db.go): compactions failed/triggered, reload failures, retention counters.
- [Prometheus — TSDB Compactor implementation](https://github.com/prometheus/prometheus/blob/main/tsdb/compact.go): compaction duration histogram, compaction count và trạng thái tạo blocks.
- [Prometheus — Configuration / recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): evaluation groups, rule duration và cách kiểm bản ghi.
- [Prometheus — Configuration / alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): <code>expr</code>, <code>for</code>, routing/annotations và thiếu dữ liệu.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): <code>increase</code>, <code>rate</code>, <code>delta</code>, <code>deriv</code>, <code>histogram_quantile</code>, <code>predict_linear</code>.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): <code>/api/v1/status/tsdb</code>, <code>/status/flags</code>, <code>/status/runtimeinfo</code>, <code>/api/v1/targets</code>, query APIs.
- [Prometheus — Command-line / promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): kiểm cấu hình và quản lý TSDB, phân biệt read-only analysis với thao tác ảnh hưởng dữ liệu.
- [Prometheus — Agent mode](https://prometheus.io/docs/prometheus/latest/feature_flags/#agent): đặc tính Agent, không cung cấp full local TSDB compaction như Server mode; kiểm bản release.
- [Prometheus node_exporter — Filesystem collector](https://github.com/prometheus/node_exporter/blob/master/collector/filesystem_common.go): <code>node_filesystem_size_bytes</code>, <code>avail_bytes</code>, <code>readonly</code>, <code>files_free</code> và error metrics.
- [Prometheus node_exporter — Diskstats collector](https://github.com/prometheus/node_exporter/blob/master/collector/diskstats_linux.go): disk written bytes, IO time, write time metrics.
- [Kubernetes — Node metrics](https://kubernetes.io/docs/reference/instrumentation/metrics/): <code>kubelet_volume_stats_*</code> khi môi trường hỗ trợ.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PVC/PV lifecycle, storage classes, capacity và điểm khác giữa requested capacity với actual free bytes.

Trong mọi ví dụ, <code>/prometheus</code>, <code>/var/lib/prometheus</code>, <code>prometheus-data-0</code>, sample rates, disk volumes và warnings là **định danh/số liệu minh họa**. Không có lệnh xóa WAL, sửa TSDB, tạo snapshot Admin API, restart Prometheus hoặc can thiệp volume production nào được thực thi khi viết bài.

## 50. Kết luận

Theo dõi sức khỏe lưu trữ Prometheus phải bao phủ **ba lớp hoạt động khác nhau**. **WAL** bảo vệ khả năng replay dữ liệu Head chưa thành persistent blocks; cần quan sát WAL **write failures, fsync duration, corruption, storage size và checkpoint/truncation failures**. **Compaction** tạo/gộp blocks để phục vụ lưu trữ/query dài hơn; cần theo dõi **số lần, thời gian, lỗi compaction và Head lifecycle**. **Filesystem/PVC** quyết định thật sự có ghi được không; cần nguồn metrics độc lập đo **bytes/inodes available, read-only, I/O latency và storage backend health**.

Các chỉ số phải được đọc đúng kiểu dữ liệu: <code>increase</code> cho Counter failures, <code>rate(_sum)/rate(_count)</code> cho Summary fsync mean, <code>histogram_quantile</code> từ Histogram compaction buckets, <code>delta</code>/<code>deriv</code> khi cần nhìn xu hướng Gauge WAL size. Đừng biến WAL gauge tăng bình thường thành alert lỗi, cũng đừng suy từ <code>up=1</code> rằng mọi samples đã an toàn trên disk.

Dung lượng TSDB phải được sizing theo **ingest samples/s, cardinality/churn, retention, bytes/sample thực tế và headroom cho WAL/Head/compaction**. <code>storage.tsdb.retention.size</code> chỉ kiểm soát phần blocks đủ điều kiện xóa, **không phải hard cap**; theo hướng dẫn chính thức nên giữ buffer, thường bắt đầu với ngưỡng size khoảng 80–85% allocated disk hoặc thấp hơn nếu workload nặng. Dữ liệu mới có thể tiếp tục ghi trong khi compaction đã lỗi, hoặc một replica HA có thể che sự cố của replica khác — vì vậy hãy giám sát **từng instance và PVC**.

Khi xảy ra ENOSPC, I/O error, filesystem read-only hoặc corruption, ưu tiên **khôi phục capacity đúng lớp, giữ bằng chứng và backup, xử lý nguồn cardinality**, không xóa WAL/chunks_head/blocks thủ công. Cuối cùng, một hệ thống **giám sát bên ngoài failure domain của chính Prometheus** phải theo dõi tính sẵn sàng và disk/PVC health, vì Prometheus down không thể đảm bảo tự phát cảnh báo. Nghiệm thu thành công chỉ khi **ghi WAL đáng tin, compaction ổn định, disk có buffer và đường cảnh báo độc lập hoạt động**.
