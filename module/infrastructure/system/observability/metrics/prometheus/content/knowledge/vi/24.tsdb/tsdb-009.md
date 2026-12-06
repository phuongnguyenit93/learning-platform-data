# Ước lượng dung lượng và phần dự phòng cho WAL hoặc compaction

## 1. Bài toán thực tế: retention đủ 30 ngày nhưng đĩa vẫn đầy

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus thu thập metrics từ các targets theo chu kỳ scrape, tạo chuỗi thời gian với nhãn, ghi TSDB, phục vụ PromQL và cung cấp dữ liệu cho recording/alerting rules và Grafana. Khi triển khai production, nhóm vận hành thường phải chọn **persistent volume (PVC)/ổ đĩa bao nhiêu GiB** để giữ 15 hoặc 30 ngày lịch sử.

Câu trả lời không thể chỉ là “số samples nhân 1,5 byte”, vì TSDB còn dùng:

- **WAL (write-ahead log)**: phục hồi head khi Prometheus restart; dữ liệu ở đây thường ít được nén hơn block đã compaction.
- **`chunks_head/`**: những chunk của head được memory-map ra đĩa.
- **Block index, metadata và chunks**: dữ liệu lịch sử đã compact, bao gồm overhead do labels/cardinality.
- **Compaction tạm thời**: block đầu vào và block đầu ra cùng tồn tại cho tới khi quá trình hoàn tất và dọn dẹp.
- **Checkpoint/extra files, độ trễ xóa retention, filesystem metadata và mức tăng tải**.

Một triển khai có thể hoạt động ổn trong nhiều ngày, sau đó **hết disk ngay lúc compaction**, dù `retention.size` nhỏ hơn tổng dung lượng volume. Vì vậy sizing phải gồm **dung lượng cơ sở + các phần dự phòng theo peak**, kiểm chứng bằng số đo thật và hệ số tăng trưởng.

### Kết quả cần đạt

Sau bài này, bạn có thể:

1. Giải thích sơ đồ dữ liệu trong TSDB, WAL, `chunks_head` và compacted blocks.
2. Ước lượng tốc độ ingest từ series count, scrape interval và metrics Prometheus.
3. Tính dung lượng block cho retention, đổi đơn vị **GB/GiB** chính xác.
4. Ước lượng WAL theo **số đo peak thực**, không đồng nhất với kích thước block nén.
5. Phân biệt checkpoint, head, compaction temporary và retention cleanup.
6. Thiết kế headroom theo cả công thức capacity lẫn khuyến nghị **retention.size tối đa khoảng 80–85% volume** của Prometheus.
7. Cấu hình retention theo phiên bản, giám sát đĩa/TSDB, xử lý gần hết dung lượng an toàn.
8. Chạy một lab tính toán và kiểm chứng, không cần sửa dữ liệu hay dừng Prometheus production.

## 2. Sơ đồ đường đi của một sample trong TSDB

```mermaid
flowchart TD
    E["Exporter / application metrics"] --> S["Prometheus scrape + ingest"]
    S --> H["Head block / in-memory series state"]
    S --> W["WAL: log ghi trước<br/>128 MiB segments (thông thường)"]
    H --> M["chunks_head: m-mapped chunks"]
    H --> B["Persist block ~2h<br/>chunks + index + meta"]
    W --> C["Checkpoint / WAL truncate<br/>sau khi head được persist an toàn"]
    B --> K["Compaction<br/>nhiều blocks -> block lớn"]
    K --> R["Retention time/size<br/>xóa block cũ theo chính sách"]
    B --> Q["PromQL query"]
    K --> Q
    H --> Q
```

**Hình minh họa các trách nhiệm, không phải tuần tự I/O chính xác từng syscall.** Một sample mới được ingest vào head và ghi bảo vệ trong WAL; phần chunks có thể nằm trên đĩa `chunks_head`; khi head được cắt thành block, dữ liệu lịch sử được lưu ở các thư mục block. WAL/checkpoint và block files có thời điểm tồn tại **chồng lấn**.

### Một cấu trúc thư mục thường gặp

```text
/prometheus/
├── 01J.../                # một ULID block lịch sử
│   ├── chunks/
│   │   └── 000001
│   ├── index
│   ├── meta.json
│   └── tombstones
├── 01K.../                # block lịch sử khác
├── chunks_head/           # head chunks được mmap
├── wal/                   # WAL segments và checkpoint
│   ├── 000000123
│   ├── 000000124
│   └── checkpoint.000000xx/
└── [các file và thư mục phụ khác tùy phiên bản]
```

**Không tự xóa các thư mục này để “tiết kiệm đĩa”.** Xóa WAL, checkpoint hoặc block trên production khi không hiểu trạng thái TSDB có thể gây mất dữ liệu hoặc hỏng khả năng khởi động lại. Dung lượng phải được quản lý bằng retention, capacity planning và quy trình backup/restore đã được duyệt.

## 3. Phần nào là dữ liệu bền vững, phần nào là dự phòng?

| Phần | Vai trò | Hành vi theo thời gian | Sai lầm thường gặp |
| --- | --- | --- | --- |
| Compacted blocks | Lưu lịch sử TSDB nén và index | Tăng theo retention; có thể giảm lúc xóa block | Dùng bytes/sample này để đoán WAL |
| WAL | Phục hồi các thay đổi head chưa persist đầy đủ | Có segments, truncate/checkpoint, tăng/giảm theo chu kỳ | Coi WAL là 0 khi đã có retention |
| `chunks_head` | Chunks head trên disk để mmap | Thay đổi cùng head/compaction | Bỏ qua vì nghĩ head chỉ ở RAM |
| Checkpoint | Giúp rút gọn WAL phục hồi | Có thể cùng tồn tại với WAL trong một giai đoạn | Chỉ đếm active WAL segment |
| Block đang compact | Block đầu ra mới | Tạm thời chồng lên các block nguồn | Cho rằng retention ngăn mọi peak |
| Tombstones/index/metadata | Đánh dấu xóa và tra cứu series | Phụ thuộc cardinality/xóa dữ liệu | Chỉ nhân payload float 8 byte |
| Snapshot/backup trên cùng volume | Bản sao dữ liệu, nếu vận hành có tạo | Có thể chiếm lượng lớn ngoài TSDB hoạt động | Tưởng là miễn phí khi có snapshot |
| Filesystem overhead | Metadata, journal, reserved space | Phụ thuộc filesystem | Dùng 100% block device cho TSDB |

**Phân biệt ba đại lượng:**

1. **Dữ liệu phải lưu** để đáp ứng retention.
2. **Dung lượng cao điểm tạm thời** trong quá trình WAL/head/compaction/checkpoint.
3. **Dung lượng volume phải cấp**, kể cả tăng trưởng, độ trễ mở rộng PVC và vùng an toàn.

## 4. Công thức cơ sở: samples/giây × retention × bytes/sample

Prometheus chính thức đưa ra công thức gần đúng:

\[
D_{\mathrm{block}} \approx R_{\mathrm{ingest}}\times T_{\mathrm{retention}}\times b_{\mathrm{compressed}}
\]

Trong đó:

- `R_ingest`: số samples thật sự được ingest vào TSDB **mỗi giây**.
- `T_retention`: số giây muốn giữ, ví dụ 15 ngày = `15×86400`.
- `b_compressed`: bytes/sample khi đã nén trong block, Prometheus đưa ra **mức tham khảo 1–2 bytes/sample**.
- `D_block`: dung lượng **ước lượng của dữ liệu block** ở trạng thái ổn định, **không** phải toàn bộ disk cần cấp.

### Công thức về ingest rate

Nếu có `N_active` series được scrape đều mỗi `I` giây:

\[
R_{\mathrm{ingest}} \approx \frac{N_{\mathrm{active}}}{I}
\]

Ví dụ `200000` series với scrape interval `15s`:

\[
R\approx\frac{200000}{15}=13333.33\ \mathrm{samples/s}.
\]

**Giả định ẩn:** mỗi series tạo đúng một sample trong mỗi scrape; chưa tính exporter sinh series động, targets scrape khác interval, failed/rejected samples, native histograms và backfill. **Không lấy `head_series/scrape_interval` làm phép đo thực duy nhất**.

## 5. Đổi đơn vị cho đúng: bytes, GB, GiB

**Byte** là đơn vị cơ sở, nhưng disk providers, `df` và YAML có thể dùng hai hệ:

| Đơn vị | Số bytes | Ghi chú |
| --- | ---: | --- |
| `1 MB` (SI) | 1.000.000 | Thường dùng trong tài liệu thông thường |
| `1 MiB` (IEC) | 1.048.576 | 1024² |
| `1 GB` (SI) | 1.000.000.000 | 1000³ |
| `1 GiB` (IEC) | 1.073.741.824 | 1024³ |
| `1 TiB` (IEC) | 1.099.511.627.776 | 1024⁴ |

Trong **Prometheus retention size**, tài liệu hiện hành quy định cú pháp `KB/MB/GB/TB` nhưng **quy đổi theo lũy thừa 2**, ví dụ `1KB=1024 B`. Vì vậy `size: 90GB` ở cấu hình TSDB có ý nghĩa gần **90 GiB**, **khác** với cách gọi 90 GB thập phân của nhà cung cấp đĩa.

Không so sánh trực tiếp “90GB” với “90Gi” trong dashboard mà không chuẩn hóa đơn vị. Một phép tính chỉ sai 7,4% cũng đủ làm hỏng vùng dự phòng tại ngưỡng disk gần đầy.

### Ví dụ chuyển đổi

```text
51.840.000.000 byte / 1.000.000.000 = 51,84 GB
51.840.000.000 byte / 1.073.741.824 = 48,28 GiB (xấp xỉ)
```

## 6. Dung lượng block ví dụ A: 200.000 series, 15 giây, 30 ngày

Giả sử:

| Biến | Giá trị | Lý do |
| --- | ---: | --- |
| Số series cùng hoạt động | 200.000 | Metric labelsets có samples đều |
| Scrape interval | 15 s | Chung cho các targets trong ví dụ |
| Retention | 30 ngày = 2.592.000 s | Cửa sổ giữ lịch sử |
| Ingest rate | ~13.333,33 samples/s | `200000/15` |
| Bytes/sample nén giả định | 1,5 B | Trung điểm tham khảo 1–2 B/sample |

Tính số samples:

\[
n=\frac{200000}{15}\times(30\times86400)
=34\,560\,000\,000.
\]

Dung lượng compressed block **theo mô hình sơ bộ**:

\[
D_{\mathrm{block}}=34.56\times10^9\times1.5
=51.84\times10^9\ \mathrm{bytes}
\approx48.28\ \mathrm{GiB}.
\]

### Nếu bytes/sample là 1 B hoặc 2 B?

| Giả định compression | Dung lượng cho 30 ngày |
| --- | ---: |
| 1 B/sample | 34,56 GB ≈ **32,19 GiB** |
| 1,5 B/sample | 51,84 GB ≈ **48,28 GiB** |
| 2 B/sample | 69,12 GB ≈ **64,37 GiB** |

**Không chọn PVC 48 GiB vì thấy trung bình 48,28 GiB.** Con số này **chưa** gồm WAL, `chunks_head`, compaction temporary, retention cleanup lag và tăng trưởng.

### Dung lượng mỗi ngày để sanity-check

Với 1,5 B/sample:

\[
D_{\mathrm{day}}=13333.33\times86400\times1.5
=1.728\times10^9\ \mathrm{bytes}
\approx1.61\ \mathrm{GiB/day}.
\]

Sau khi TSDB chạy ổn định, đo tăng trưởng block thực tế theo ngày. Nếu nó lớn hơn rất nhiều **1,61 GiB/day**, kiểm tra series churn, labels, histogram cardinality, compression và samples/s thật trước khi tăng retention.

## 7. Vì sao “1–2 B/sample” không phải toàn bộ dung lượng vật lý?

Con số trung bình của Prometheus phản ánh hiệu quả nén của local blocks trong các workload điển hình. Nó không phải cam kết byte-level:

- **Churn cao**: một series xuất hiện vài lần rồi biến mất, index và symbol table có overhead đáng kể.
- **Nhãn dài, giá trị đa dạng**: `url` chứa ID động, `user_id`, `trace_id` làm cardinality tăng.
- **Samples không đều**: kém thuận lợi cho nén timestamp/value so với series đều.
- **Native histograms**: một composite histogram sample chứa bucket populations; bytes/sample có thể khác float sample.
- **Exemplars**, metadata và tính năng mới: có thêm lưu trữ/processing tùy cấu hình.
- **Out-of-order samples**: có thể thêm cấu trúc head/WAL hoặc files tùy phiên bản.
- **Index/meta/chunks overhead** thay đổi theo lượng series/tập labels.

Một team dùng 1,5 B/sample chỉ nên coi đó là **ước lượng ban đầu**, sau đó cập nhật bằng measurement:

```text
Observed bytes/sample trong giai đoạn ổn định
  ≈ phần tăng trưởng block storage / số accepted samples tương ứng
```

Phép chia trên chỉ có ý nghĩa khi **khớp cùng thời kỳ** và đã xét block compaction/retention. **Không** lấy thay đổi `prometheus_tsdb_storage_blocks_bytes` đúng thời điểm retention xóa hàng loạt rồi kết luận compression “âm”.

## 8. Đo ingest rate thật bằng self-metrics

Một metric tự giám sát quan trọng:

```promql
sum(
  rate(prometheus_tsdb_head_samples_appended_total[5m])
)
```

Nó đo tốc độ **accepted/appended samples** vào TSDB theo các series loại sample mà phiên bản cung cấp. Một số phiên bản gắn nhãn `type` để phân biệt float và histogram.

### So sánh cửa sổ ngắn và dài

```promql
# Nhịp ingest gần hiện tại
sum(rate(prometheus_tsdb_head_samples_appended_total[5m]))

# Tốc độ ingest trung bình dài hơn; cần đủ dữ liệu
sum(rate(prometheus_tsdb_head_samples_appended_total[6h]))

# Số series hiện diện trong head
prometheus_tsdb_head_series
```

### Không nhầm các metrics scrape

- `scrape_samples_scraped`: samples được parser đọc từ một target ở scrape.
- `scrape_samples_post_metric_relabeling`: số samples còn sau metric relabeling.
- `prometheus_tsdb_head_samples_appended_total`: samples **thực sự được append** vào TSDB; phân biệt các lỗi reject/duplicate/out-of-order và quá trình ingest.
- `prometheus_tsdb_head_series`: số series **đang trong head**, không phải số samples được append mỗi giây.

Nếu một số metric không có trên phiên bản hoặc mode đang chạy, hãy kiểm tra `/metrics`/Prometheus UI rồi thay bằng metric tương đương; **không tự gán giá trị 0**.

### Lấy giá trị peak để sizing

```promql
# Peak observed ingest/s qua các cửa sổ 5m trong 7 ngày,
# lấy tối đa trên những mốc evaluation.
max_over_time(
  (sum(rate(prometheus_tsdb_head_samples_appended_total[5m])))[7d:5m]
)
```

Đây là subquery tương đối nặng; chạy trong lab/cửa sổ phù hợp hoặc tạo recording rule. Dùng nó làm **tín hiệu peak quan sát được**, không coi là bound tuyệt đối cho một đợt cardinality explosion chưa xảy ra.

## 9. Series count, scrape interval và cardinality ảnh hưởng ra sao?

Trong mô hình đều, `N` tăng gấp đôi thì samples/giây và **dung lượng block** gần tăng gấp đôi nếu b/sample không đổi. Nhưng thực tế:

| Thay đổi | Ảnh hưởng kỳ vọng | Điều cần kiểm chứng |
| --- | --- | --- |
| Tăng replicas từ 10 lên 20 | Nhiều `instance` labelsets hơn | `head_series`, ingest rate và RAM |
| Scrape 15s → 30s | Khoảng nửa samples nếu series không đổi | Độ phân giải và khả năng phát hiện sự cố |
| Bỏ nhãn `user_id` động | Giảm churn/series index mạnh | Hợp đồng metrics không mất dimension cần thiết |
| Thêm classic histogram buckets | Nhiều float series hơn | Số `_bucket{le}` × labelsets |
| Dùng native histogram | Thường giảm số series | Kích thước composite sample/chunks cần đo |
| Thêm route template 8 → 80 | Có thể tăng tổ hợp nhãn ~10× | Không nhầm template với URL path ID |
| Chuyển sang high-cardinality tenant labels | Series explosion và index lớn | Tách tenancy hoặc giới hạn instrumentation |

### Ước lượng labelsets từ tổ hợp nhãn

Nếu metric có:

```text
replica   = 20 giá trị
route     = 10 giá trị
method    = 4 giá trị
status    = 5 giá trị
=> tối đa 20 × 10 × 4 × 5 = 4.000 labelsets / tên metric
```

Nếu lại là classic histogram với **10 finite buckets**, mỗi labelset có 10 bucket + `+Inf` + `_sum` + `_count`, tức **13 series**, tổng tối đa **52.000 series** cho riêng một histogram. Đây là giới hạn tổ hợp giả định khi mọi tổ hợp xuất hiện, không phải số series live tự động.

**Ưu tiên kiểm soát cardinality trước khi chỉ tăng disk.** Churn cao không chỉ tốn dung lượng mà còn tốn CPU, RAM, WAL và thời gian restart.

## 10. WAL: nhiệm vụ phục hồi và đặc điểm dung lượng

**Write-ahead log** ghi các thay đổi trước khi dữ liệu được persist đầy đủ thành TSDB blocks, giúp khôi phục head sau crash/restart. Theo tài liệu lưu trữ Prometheus:

- WAL nằm trong thư mục `wal/`.
- Segments có kích thước danh định khoảng **128 MB** (thường được mô tả là 128 MiB ở cấp triển khai).
- Prometheus giữ **tối thiểu ba WAL files/segments**.
- Với ingest lớn, cần nhiều hơn ba segments để giữ **ít nhất khoảng hai giờ raw data** cần thiết cho head.
- WAL chứa dữ liệu ít nén hơn compacted blocks, nên **bytes/sample của WAL lớn hơn rất nhiều** so với 1–2 B/sample của block.
- WAL có **checkpoint**; khi cắt/truncate, trạng thái disk có thể tăng/giảm theo chu kỳ.

### Tính ngưỡng sàn tối thiểu về số segment

Với giả định mỗi segment đạt đầy đủ 128 MiB:

\[
3\times128\ \mathrm{MiB}=384\ \mathrm{MiB}.
\]

**384 MiB là một cột mốc cấu trúc để hiểu “ba segments”, không phải dự báo WAL peak.** Segment đang mở có thể chưa đầy; checkpoint, khối lượng ingest và file khác làm số đo thực khác. Trên server lớn, WAL có thể hàng GiB hoặc nhiều hơn.

### Giữ khoảng hai giờ không có nghĩa WAL chỉ bằng dữ liệu của hai giờ

Do checkpoint/truncation, overlap khi block/head đang được persist, và các giai đoạn restart/compaction, peak disk usage có thể tăng. Không thiết kế:

```text
WAL size = 2h × rate × 1.5 B/sample  # SAI: dùng compression của blocks
```

Cần đo WAL thực **qua nhiều chu kỳ** hoặc xây mô hình với WAL bytes/sample riêng có độ bất định.

## 11. Ước lượng WAL theo số đo thực tế

Cách tốt nhất là lấy self-metric, nếu server phát hành:

```promql
prometheus_tsdb_wal_storage_size_bytes
```

Đây là **size của thư mục WAL**, không nhất thiết là tổng `wal + chunks_head + temporary compaction`. Khi so với `du`, chú ý checkpoint nằm bên trong WAL và thuộc metric này theo cách metric được triển khai ở phiên bản cụ thể.

### Quan sát đỉnh 24 giờ và 7 ngày

```promql
# WAL hiện tại, GiB
prometheus_tsdb_wal_storage_size_bytes / 1024^3

# Đỉnh WAL 24h, GiB
max_over_time(prometheus_tsdb_wal_storage_size_bytes[24h]) / 1024^3

# Đỉnh WAL 7d, GiB: so với lịch deploy, tăng tải và chu kỳ compaction.
max_over_time(prometheus_tsdb_wal_storage_size_bytes[7d]) / 1024^3
```

**Đây là peak được quan sát tại nhịp scrape**, không bảo đảm bắt mọi peak chỉ kéo dài vài giây giữa hai scrapes. Khi WAL tăng mạnh, dùng sampling/host filesystem metrics phù hợp hoặc phép đo tại chỗ trên disk.

### Nếu chưa có self-metric

Trong máy/container được **cho phép đọc**, có thể đo:

```bash
du -sh /prometheus/wal
du -sh /prometheus/chunks_head
df -h /prometheus
```

`du` đo disk usage của thư mục, `df` đo filesystem còn bao nhiêu; chúng không có cùng ý nghĩa với logical compressed bytes/sample. Không chạy `rm -rf /prometheus/wal` để giảm số liệu đang lớn.

### Công thức dự phòng WAL cho capacity plan

```text
WAL_budget = max(
  observed_peak_wal × growth_factor,
  observed_peak_wal + operational_extra_margin,
  structural_minimum_and_checkpoint_margin
)
```

Các hệ số do đội vận hành chọn dựa trên rủi ro; đây là **mô hình sizing**, không phải thuật toán nội bộ của Prometheus.

## 12. WAL compression: có lợi nhưng không bảo đảm giảm đúng một nửa

Prometheus hỗ trợ **WAL compression**. Tài liệu lưu trữ mô tả nó có thể **giảm đáng kể kích thước WAL** (trong nhiều workload gần một nửa) với chi phí CPU tương đối nhỏ. Nhiều phiên bản hiện đại bật theo mặc định; lịch sử: cờ hỗ trợ từ 2.11, bật mặc định từ 2.20.

Tuy nhiên:

1. Mức tiết kiệm phụ thuộc dữ liệu và loại samples.
2. Không mặc định WAL chỉ còn đúng 50% mọi lúc, nhất là khi checkpoint/overlap.
3. Native histogram, churn và metadata có thể thay đổi tỷ lệ nén.
4. Thay đổi cấu hình nén hoặc downgrade qua phiên bản cũ cần kiểm tra compatibility.
5. CPU/write throughput và quá trình replay vẫn cần được benchmark.

**Không tắt WAL compression để giải quyết latency một cách cảm tính.** Nếu có sự cố CPU, hãy đo bằng profile và xác nhận bottleneck, vì tắt compression có thể làm đĩa đầy nhanh hơn.

## 13. `chunks_head`: phần nhiều người quên trong bài toán đĩa

Head thường giữ trạng thái series trong memory, nhưng Prometheus cũng dùng các **memory-mapped head chunks** trên disk:

```text
/prometheus/chunks_head/
```

Một self-metric quan trọng:

```promql
prometheus_tsdb_head_chunks_storage_size_bytes
```

Lấy peak:

```promql
max_over_time(
  prometheus_tsdb_head_chunks_storage_size_bytes[24h]
) / 1024^3
```

### Điều gì khiến head/chunks_head tăng?

- Số series hoạt động lớn.
- Chu kỳ cut head và compaction kéo dài.
- Ingest rate tăng, số chunks lớn.
- Churn cao hoặc sample timestamps không đều.
- Tùy phiên bản, out-of-order samples và native histograms bổ sung overhead.

**Không đồng nhất head memory với `chunks_head` bytes.** Head còn có metadata/series structs/index nằm trong RAM, có thể lớn ngay khi thư mục `chunks_head` nhỏ. Vì vậy lập kế hoạch **RAM và disk riêng**, dù chúng bị ảnh hưởng bởi cùng cardinality.

## 14. Checkpoint: tại sao số đo WAL có dạng răng cưa?

```mermaid
flowchart LR
    A["WAL segments mới<br/>ghi samples"] --> B["Head persist đủ điều kiện<br/>tạo block ~2h"]
    B --> C["Checkpoint + WAL truncate"]
    C --> D["Dọn WAL segments cũ"]
    D --> A
```

**Giải thích vận hành:** khi nhiều WAL segments được ghi rồi checkpoint/truncate theo các mốc head/block, kích thước WAL không tăng tuyến tính mãi. Nó có thể:

- Tăng đều trong giai đoạn ingest.
- Có **spike** lúc checkpoint/copy hoặc chờ truncate.
- Giảm đột ngột sau khi xóa segments không cần nữa.

### Dấu hiệu nghi ngờ checkpoint/truncate lỗi

Nếu WAL tăng liên tục nhiều giờ vượt pattern bình thường, kiểm tra:

- `prometheus_tsdb_wal_truncations_failed_total` nếu metric phiên bản có.
- `prometheus_tsdb_checkpoint_creations_failed_total` nếu có.
- Log “WAL checkpoint/truncation” và TSDB compaction.
- Disk I/O errors, fsync latency, permissions, OOM/restart.

**Không coi WAL tăng trong 30 phút là lỗi một cách tự động.** Phải đối chiếu cả chu kỳ 2 giờ và biến động ingest. Chỉ kết luận khi đường tăng và failure signals bất thường.

## 15. Compaction: vì sao cần đĩa cho hai bản dữ liệu cùng lúc?

Prometheus cắt samples thành các block khoảng **hai giờ**, rồi **gộp nhiều blocks** thành blocks dài hơn để tối ưu storage/query.

Theo tài liệu chính thức, block lớn do background compaction thường có time span **tối đa 10% retention time hoặc 31 ngày**, lấy giá trị nhỏ hơn (có biến thể/tính năng đặc biệt tùy phiên bản).

Ví dụ retention **30d**:

```text
10% của 30 ngày = 3 ngày
min(3 ngày, 31 ngày) = 3 ngày
=> một block lớn thông thường có thể bao phủ khoảng tối đa 3 ngày
```

### Cơ chế tồn tại đồng thời

```mermaid
flowchart TD
    A["Block A: 1 GiB"] --> C["Compaction process"]
    B["Block B: 1 GiB"] --> C
    C --> D["Block AB mới: ~1.7 GiB"]
    D --> E["Xác minh & commit block mới"]
    E --> F["Dọn source A/B<br/>khi an toàn"]
```

Trong giai đoạn tạo block mới, disk có thể tạm chứa **A+B+AB**:

```text
Trước  = A + B         = 2.0 GiB
Trong  = A + B + AB    = 3.7 GiB
Sau   ≈ AB            = 1.7 GiB
Peak extra so với trước ≈ 1.7 GiB
```

Đây là **ví dụ số minh họa**, không phải compression ratio cố định. Output thường có cùng đơn hàng dung lượng với source; tùy duplicate removal, tombstones, index và chunk encoding, kích thước có thể khác.

### Không nhầm “phần trăm retention” với “phần trăm disk dự phòng”

Quy tắc **block span ≤ 10% retention** **không** là quy tắc “compaction chỉ cần 10% volume” trong mọi tình huống. Nếu dữ liệu không đều, có đợt ingest lớn, blocks khác nhau về bytes hoặc nhiều thao tác cùng xảy ra, **peak extra có thể lớn hơn** phép suy luận từ thời lượng.

## 16. Dự phòng compaction theo dữ liệu block thực

Với một phép gộp blocks có inputs tổng `S_input`, output sẽ có kích thước `S_output`:

\[
D_{\mathrm{during}} \approx D_{\mathrm{before}}+S_{\mathrm{output}}.
\]

Do đó dự phòng tối thiểu cho compaction cần:

\[
H_{\mathrm{compact}}\gtrsim
\max_{\mathrm{compactions}}\left(S_{\mathrm{output}}\right)
\text{safety margin}.
\]

Trên thực tế, **khó dự báo trước `S_output` chính xác**, nên nên:

1. Quan sát các block sizes theo time span thực.
2. Theo dõi peak filesystem usage xuyên qua nhiều đợt compaction.
3. Ghi lại max net increase do compaction trước khi source blocks được cleanup.
4. Ước lượng worst likely case sau khi tăng ingest, retention hoặc cardinality.
5. Chừa thêm buffer cho checkpoint/WAL/head trùng thời điểm compaction.

### Một ước lượng sơ bộ (không phải hard bound)

Với ví dụ **48,28 GiB blocks / 30 ngày** và ingest đều:

\[
D_{\mathrm{3day\ block}}\approx48.28\times\frac{3}{30}
\approx4.83\ \mathrm{GiB}.
\]

Một block 3 ngày có thể là khoảng 4,83 GiB **nếu rate và bytes/sample ổn định**. Nhưng đợt traffic burst, index overhead và compaction output khác dạng có thể làm lớn hơn, vì vậy ví dụ thực hành phía dưới sử dụng **ngân sách compaction peak riêng**, không chốt 4,83 GiB như một guarantee.

## 17. Retention theo thời gian và kích thước

Prometheus hỗ trợ **time-based retention** và **size-based retention**. Nếu cả hai được cấu hình, **điều kiện nào kích hoạt trước thì dọn theo điều kiện đó**.

| Loại | Câu hỏi điều khiển | Tính chất |
| --- | --- | --- |
| Time-based | “Giữ samples trong bao lâu?” | Xóa toàn block khi đủ cũ |
| Size-based | “Tổng blocks/TSDB vượt mức cho phép chưa?” | Xóa **các blocks cũ**, không đảm bảo giữ đủ ngày |
| Cả hai | “Giữ tối đa X ngày nhưng không quá ngân sách bytes” | Khi tải tăng có thể giảm thời gian lịch sử thực |

### Mặc định 15 ngày

Theo tài liệu Prometheus, nếu không định nghĩa retention time/size, **retention time mặc định 15d**. Size retention mặc định tắt.

**Không nhầm:** đặt `time: 30d` không đồng nghĩa “Prometheus luôn giữ đúng 30×24 giờ đến từng sample”. Retention xóa theo **nguyên block**; cleanup chạy nền, block phải hết hạn toàn bộ trước khi xóa.

### Cleanup có thể trễ

Theo tài liệu lưu trữ, expired block cleanup có thể trễ **tới khoảng hai giờ** so với mốc policy. Do đó filesystem usage có thể tiếp tục tăng trong một khoảng dù retention đã chạm giới hạn. Không chọn PVC sát dung lượng tính toán.

## 18. Cấu hình retention trong Prometheus bản mới

Trên Prometheus hiện hành, retention TSDB có thể cấu hình trong **`prometheus.yml`** dưới `global.storage.tsdb.retention`:

```yaml
# Trích đoạn prometheus.yml cho phiên bản hỗ trợ cấu trúc này.
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  storage:
    tsdb:
      retention:
        time: 30d
        size: 90GB
```

Ở đây:

- `time: 30d`: giữ tối đa thời gian tương ứng, nếu capacity đủ.
- `size: 90GB`: giới hạn size retention với đơn vị **binary theo tài liệu Prometheus** (xấp xỉ 90 GiB).
- Khi time/size cùng set, policy chạm trước quyết định xóa các blocks cũ.

### Trên phiên bản cũ có flags

Nhiều triển khai Prometheus 2.x và 3.x trước đó dùng:

```text
--storage.tsdb.retention.time=30d
--storage.tsdb.retention.size=90GB
--storage.tsdb.path=/prometheus
```

**Hai flags retention được đánh dấu deprecated trong tài liệu CLI hiện hành**, ưu tiên các fields cấu hình `global.storage.tsdb.retention` khi phiên bản mục tiêu hỗ trợ. **Không trộn ví dụ mới vào một Prometheus cũ** mà chưa kiểm tra phiên bản.

### Kiểm tra file trước khi áp dụng

```bash
promtool check config ./prometheus.yml
```

Không tự thực hiện reload/đổi retention production chỉ để chạy bài tập. Trước khi triển khai, xác minh behavior phiên bản cụ thể bằng `prometheus --help` và tài liệu config cùng version.

### Vì sao giảm retention không đồng nghĩa giải phóng disk ngay tức thì?

Xóa phụ thuộc block boundary, vòng cleanup/compaction và trạng thái storage; các blocks còn chứa samples mới trong policy vẫn được giữ nguyên. Khi thay đổi retention từ 30d xuống 15d, **không trông đợi filesystem free ngay lập tức ở giây sau reload**.

## 19. Khuyến nghị 80–85%: ý nghĩa thật và giới hạn

Prometheus chính thức khuyến nghị đặt retention size **tối đa khoảng 80–85% dung lượng disk đã cấp cho Prometheus**, để lại **15–20% headroom** chủ yếu cho các blocks tạm do compaction tạo ra.

Ví dụ trên **volume 150 GiB**, ngưỡng tham chiếu:

```text
80% × 150 GiB = 120 GiB
85% × 150 GiB = 127,5 GiB
Buffer 15-20%  = 22,5-30 GiB
```

**Nhưng 120 GiB không phải mức retention an toàn bắt buộc cho volume 150 GiB.** Nếu WAL/head cao hơn bình thường hoặc compaction có peak lớn, có thể vẫn đầy đĩa trước khi dọn blocks. **80–85% là trần tham khảo, không phải quyền sử dụng chắc chắn từng byte**.

### Công thức kiểm tra bảo thủ hơn

\[
D_{\mathrm{blocks,limit}}
+W_{\mathrm{peak}}
+H_{\mathrm{head,peak}}
+C_{\mathrm{extra,peak}}
+O_{\mathrm{reserve}}
\lt D_{\mathrm{volume}}.
\]

Các đại lượng có thể chồng lấn về mặt bộ đếm storage; công thức này **cố tình bảo thủ** để không phụ thuộc vào chi tiết thời điểm/metric implementation. Nếu block size metric đã bao gồm temporary files hoặc một metric đã chứa WAL checkpoint, **tránh cộng trùng khi đo thực**; hãy đối chiếu với `df/du` để hiệu chỉnh.

### Sai lầm cần tránh

```text
PVC = 150 GiB
retention.size = 150GB
=> "Prometheus sẽ tự dọn nên không bao giờ đầy"  # SAI
```

Compaction cần ghi ra block mới khi block cũ còn trên disk, còn WAL/head chiếm không gian riêng. Retention cleanup cũng không xảy ra liên tục từng sample.

## 20. Kế hoạch dự phòng tổng thể với nhiều khoản ngân sách

Một mô hình capacity planning thực dụng:

\[
D_{\mathrm{needed}}=
D_{\mathrm{blocks,forecast}}
+W_{\mathrm{peak}}
+H_{\mathrm{head,peak}}
+C_{\mathrm{peak}}
+O_{\mathrm{safety}}
\]

Trong đó:

- `D_blocks,forecast`: block storage dự báo khi ingestion đạt mức tăng trưởng kỳ vọng.
- `W_peak`: dung lượng WAL gồm checkpoint, đo peak ở nhiều chu kỳ rồi tăng theo growth factor.
- `H_head,peak`: head chunks trên disk, dự trù peak.
- `C_peak`: **phần tăng thêm** do output compaction trước khi xóa block nguồn.
- `O_safety`: phần dành cho disk metadata, variation, retention lag, snapshot phụ và thời gian phản ứng/resize.

**Không có một “20% luôn đủ” cho mọi server.** Một hệ thống nhiều high-cardinality series và head/WAL rất lớn có thể cần buffer cao hơn nhiều.

### Các mức sizing có thể dùng trong thực tế

| Mức | Mục đích | Đặc điểm |
| --- | --- | --- |
| **Baseline** | Ước lượng ban đầu | R×T×b, bỏ qua peaks — **không dùng làm PVC capacity** |
| **Operational** | Chạy ổn định | Thêm WAL/head/compaction measured peaks |
| **Resilient** | Chịu burst/retention lag | Thêm growth factor, delay mở rộng volume, buffer I/O |
| **Recovery** | Có snapshot/restore tại cùng vùng storage | Tính thêm temporary restore/snapshot space theo quy trình |

Giải pháp mạnh nhất không phải dùng một “hệ số ma thuật”, mà là **quan sát thật và kiểm chứng nhiều chu kỳ hoạt động**.

## 21. Bài toán hoàn chỉnh B: thiết kế PVC 150 GiB

Tiếp tục ví dụ **200.000 series, 15s, 30d**, với block model cơ sở **48,28 GiB**.

Giả sử đội vận hành đo được trong một tuần có tải tương đối điển hình:

| Thành phần | Observed peak hiện tại | Forecast với tải tăng 50% |
| --- | ---: | ---: |
| Compressed blocks (30d) | 48,28 GiB theo mô hình | **72,42 GiB** |
| WAL + checkpoint peak | 8 GiB đo trong lab | **12 GiB** |
| `chunks_head` peak | 4 GiB đo trong lab | **6 GiB** |
| Compaction extra peak | 7,3 GiB đo/ước lượng | **11 GiB** (làm tròn) |
| Filesystem/ops safety margin | — | **15 GiB** |
| **Tổng forecast** | — | **≈116,42 GiB** |

Các số WAL/head/compaction ở đây là **giả định có kiểm soát để tập tính**, **không phải mặc định chính thức của Prometheus**.

Tính:

\[
D_{\mathrm{forecast}}
=72.42+12+6+11+15
=116.42\ \mathrm{GiB}.
\]

Nếu cấp **PVC 150 GiB**, phần còn lại ở mức dự báo:

\[
150-116.42=33.58\ \mathrm{GiB}.
\]

### Chọn size retention không chỉ theo 80%

Với disk 150 GiB, ngưỡng 80% là **120 GiB**, nhưng cấu hình `size: 120GB` sẽ không bảo vệ chắc chắn nếu blocks chạm gần 120 GiB trong khi WAL+head+compaction vẫn dùng:

```text
120 + 12 + 6 + 11 + 15 = 164 GiB > PVC 150 GiB
```

Một lựa chọn **bảo thủ hơn cho bài lab** là `size: 90GB` (~90 GiB):

```text
90 + 12 + 6 + 11 + 15 = 134 GiB < PVC 150 GiB
=> còn 16 GiB headroom trong kịch bản blocks chạm size limit
```

Nếu growth 50% như giả định, blocks cần **72,42 GiB**, thấp hơn size limit 90 GiB, nên về mặt **dung lượng trung bình** kỳ 30d có khả năng vẫn được đáp ứng. Tuy nhiên không có bảo đảm trước sự kiện burst, retention cleanup lag hoặc compaction peak lớn hơn dự kiến.

**Cần quyết định SLO lịch sử:** Nếu 30 ngày dữ liệu là yêu cầu tuyệt đối, bạn phải đảm bảo capacity cho retention **và** các peaks, hoặc scale/thiết kế remote storage phù hợp. Đừng âm thầm rút ngắn retention thực bằng cách đặt size limit thấp rồi quảng cáo vẫn giữ đủ 30 ngày.

## 22. Cách dựng worksheet sizing để cập nhật hàng tuần

Một bảng tính tự xây có thể gồm:

| Trường | Đơn vị | Công thức / nguồn |
| --- | --- | --- |
| `series_current` | count | `prometheus_tsdb_head_series` |
| `ingest_rate_avg` | samples/s | `sum(rate(prometheus_tsdb_head_samples_appended_total[6h]))` |
| `ingest_rate_peak` | samples/s | max observed trong giai đoạn đo |
| `retention_days` | days | Theo hợp đồng dữ liệu và storage policy |
| `bytes_per_sample` | B/sample | 1–2 ban đầu, sau đo/đối chiếu |
| `growth_factor` | × | Projection theo roadmap, deploy, peak traffic |
| `wal_peak` | GiB | `max_over_time(wal_storage_size[7d])` hoặc host measurement |
| `head_peak` | GiB | `max_over_time(head_chunks_size[7d])` |
| `compaction_extra_peak` | GiB | Logs/`df`+block size observation |
| `safety_margin` | GiB | Budget cho unknowns, provisioning lead time |
| `volume_capacity` | GiB | PVC/filesystem thực |
| `retention_size_limit` | GiB | Phải thấp hơn giới hạn an toàn đã tính |

### Công thức bảng tính

```text
seconds_in_day       = 86400
samples_in_retention = ingest_rate_avg * retention_days * 86400
block_bytes          = samples_in_retention * bytes_per_sample
block_gib            = block_bytes / (1024^3)
block_growth_gib     = block_gib * growth_factor

needed_gib = block_growth_gib
             + wal_peak_gib * growth_factor
             + head_peak_gib * growth_factor
             + compaction_extra_gib * growth_factor
             + safety_margin_gib

retention_size_limit_gib <= volume_gib - (
    wal_peak_gib * growth_factor
  + head_peak_gib * growth_factor
  + compaction_extra_gib * growth_factor
  + safety_margin_gib
)
```

Đây là **worksheet minh họa**, không phải công thức triển khai nội bộ Prometheus. Dự báo peak không luôn tuyến tính theo traffic/series; hãy thay growth factor đơn giản bằng nhiều scenario khi có dữ liệu tốt hơn.

## 23. Mô hình ba kịch bản thay vì chỉ một trung bình

| Scenario | Series / ingest | Retention | Đặc điểm |
| --- | --- | --- | --- |
| **Normal** | 200k series, ~13,3k samples/s | 30d | Dự báo block ~48,28 GiB tại 1,5 B/sample |
| **Growth** | 300k series, ~20k samples/s | 30d | Block ~72,42 GiB nếu b/sample tương đương |
| **Incident/burst** | Ví dụ 500k series, nhiều churn trong vài giờ | 30d | WAL/head/index có thể tăng mạnh; bytes/sample thay đổi |

### Với burst 500k series, nếu scrape 15s

```text
500.000 / 15 ≈ 33.333 samples/s
so với baseline 13.333 => ingest tạm tăng ~2,5 lần
```

**Không tính mặc định cả 30 ngày ở 500k series** nếu burst chỉ kéo dài 3 giờ; cần mô hình theo **piecewise time intervals**:

\[
D_{\mathrm{blocks}}\approx
\sum_i (R_i\times T_i\times b_i).
\]

Nhưng ngay cả burst ngắn cũng có thể gây WAL/head spike cần disk tức thời; đó là lý do capacity không dựa chỉ vào trung bình tháng.

## 24. Có cần cộng remote write vào dung lượng TSDB không?

Prometheus có thể gửi samples sang hệ thống remote storage qua remote write, nhưng:

- Dữ liệu đã ingested vẫn được lưu **local TSDB** theo retention cấu hình, trừ khi dùng **agent mode** hoặc kiến trúc khác.
- Remote-write queue, network retry và WAL-related state có chi phí riêng; không mặc định local disk giảm chỉ vì có remote write.
- Remote storage có retention/chi phí riêng, không được tính “miễn phí” vào PVC Prometheus.
- Một số deployments dùng WAL phục vụ replay và remote write; queue backlog cao có thể ảnh hưởng hiệu năng/khả năng gửi nhưng không chứng minh local retention tự dài hơn.

**Không đồng nhất Prometheus server mode với Agent mode.** Prometheus Agent có cách lưu WAL và retention đặc thù cho luồng forward dữ liệu, không dùng nguyên công thức compacted blocks local của server mode.

### Khi nào chuyển sang lưu trữ dài hạn ngoài local?

Nếu cần 180 ngày/1 năm, nhiều tenants, query global hoặc độ bền cao, hãy đánh giá mô hình như remote write sang backend dài hạn, Thanos/Mimir hoặc dịch vụ phù hợp. Nhưng capacity planning phải tách:

```text
Local Prometheus: head + WAL + local blocks + peaks
Remote backend:   ingest + retention + replication + object storage/query costs
```

Không tuyên bố một backend bất kỳ sẽ luôn rẻ hoặc luôn bảo đảm độ bền tốt hơn nếu chưa đánh giá workload và kiến trúc.

## 25. Các metrics giúp đối chiếu dự báo với disk thật

| Metric / nguồn | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `prometheus_tsdb_head_series` | Series hiện diện trong head | Không phải toàn bộ historical series |
| `prometheus_tsdb_head_samples_appended_total` | Số samples đã append | Counter, phải dùng `rate` |
| `prometheus_tsdb_storage_blocks_bytes` | Bytes của loaded persistent blocks | Không tự gồm toàn bộ WAL/head/temporary files |
| `prometheus_tsdb_wal_storage_size_bytes` | Bytes thư mục WAL | Quan sát checkpoint/chu kỳ |
| `prometheus_tsdb_head_chunks_storage_size_bytes` | Bytes `chunks_head` | Không đồng nghĩa RAM head |
| `prometheus_tsdb_compactions_failed_total` | Số compaction failures | Counter; dùng `increase/rate` |
| `prometheus_tsdb_wal_truncations_failed_total` | WAL truncate failures | Xác minh metric theo version |
| `prometheus_tsdb_checkpoint_creations_failed_total` | Checkpoint failures | Xác minh metric theo version |
| `node_filesystem_avail_bytes` | Available bytes trên filesystem node | Phải chọn **đúng mount/volume** chứa TSDB |
| `node_filesystem_size_bytes` | Capacity filesystem | So với avail; chú ý disk quota |
| `kubelet_volume_stats_available_bytes` | Available bytes PVC nếu exporter/cluster có | Cần map đúng namespace/PVC |

**Không tự cộng `prometheus_tsdb_storage_blocks_bytes` với `node_filesystem_*`**: một bên là dung lượng TSDB block, bên kia là toàn bộ filesystem, chúng không cùng tập dữ liệu. Muốn tổng sử dụng thực, dùng filesystem occupancy và phân tích thư mục để giải thích.

### Một nhóm PromQL read-only hữu ích

```promql
# Samples/s tại TSDB
sum(rate(prometheus_tsdb_head_samples_appended_total[5m]))

# Số series trong head
prometheus_tsdb_head_series

# Dung lượng blocks đã lưu, GiB
prometheus_tsdb_storage_blocks_bytes / 1024^3

# Dung lượng WAL, GiB
prometheus_tsdb_wal_storage_size_bytes / 1024^3

# Dung lượng head chunks, GiB
prometheus_tsdb_head_chunks_storage_size_bytes / 1024^3

# Có compaction failure trong giờ gần nhất?
increase(prometheus_tsdb_compactions_failed_total[1h])
```

Các metrics self-monitoring có thể đổi theo phiên bản hoặc mode. Trước khi dựng dashboard, kiểm tra metrics thực trên `/metrics`; expression rỗng **không phải size 0**.

## 26. Tính tỷ lệ còn trống và thời gian dự báo đầy

Đối với filesystem chứa local TSDB:

```promql
100 *
node_filesystem_avail_bytes{
  mountpoint="/var/lib/prometheus",
  fstype!~"tmpfs|overlay"
}
/
node_filesystem_size_bytes{
  mountpoint="/var/lib/prometheus",
  fstype!~"tmpfs|overlay"
}
```

**Quan trọng:** `mountpoint="/var/lib/prometheus"` chỉ là ví dụ. Trong Kubernetes, Node Exporter có thể nhìn đường mount **trên host** khác với path `/prometheus` trong Pod; PVC metrics hoặc container filesystem telemetry có thể phù hợp hơn.

### Ước lượng tốc độ dùng disk qua `predict_linear`

```promql
# Mẫu đánh giá: available bytes dự báo sau 24h.
predict_linear(
  node_filesystem_avail_bytes{
    mountpoint="/var/lib/prometheus"
  }[6h],
  24 * 3600
)
```

**Bẫy nghiêm trọng:** TSDB disk occupancy có dạng **răng cưa** do compaction/retention, không giảm tuyến tính thuần; `predict_linear` có thể dự báo sai khi nhìn đúng khoảng trước/sau cleanup. Dùng dự báo làm tín hiệu bổ sung, không phải quy tắc duy nhất để xác nhận an toàn.

### Khi nào nên báo trước?

Theo operational SLO của đội, cân nhắc:

- Disk available thấp hơn một ngưỡng như 15–20%.
- WAL/head peak tiến sát budget đã cấp.
- Compaction failure hoặc WAL checkpoint/truncate errors tăng.
- Capacity được dự báo không đủ cho **thời gian yêu cầu cấp PVC mới**.
- Tăng cardinality/ingest nhanh hơn dự kiến.

Ngưỡng ví dụ 15% chỉ là điểm xuất phát; volume nhỏ và WAL lớn có thể cần nhiều headroom hơn rất nhiều.

## 27. Tạo dashboard Grafana cho TSDB capacity

Một dashboard nên có các panels riêng:

| Panel | Data | Cách hiểu |
| --- | --- | --- |
| Filesystem free % / free GiB | Node exporter/PVC metrics | **Tín hiệu trực tiếp** về nguy cơ disk full |
| TSDB blocks bytes | `prometheus_tsdb_storage_blocks_bytes` | Dung lượng lịch sử đã compact |
| WAL size + 24h peak | `prometheus_tsdb_wal_storage_size_bytes` | Răng cưa, burst và truncate |
| Head chunks size | `prometheus_tsdb_head_chunks_storage_size_bytes` | Overhead trên disk của head |
| Head series | `prometheus_tsdb_head_series` | Cardinality |
| Ingest samples/s | `sum(rate(...appended_total[5m]))` | Driver chính của storage growth |
| Compaction failures | `increase(...compactions_failed_total[1h])` | Sự cố ghi blocks |
| Checkpoint/WAL failures | Counters + logs | Nghi ngờ WAL không được truncate |
| Retention size/time config | Config/status nếu có | Mục tiêu và giới hạn thực |
| PVC resize events & deploys | Annotations | So dung lượng sau thay đổi |

### Trục thời gian cần đủ dài

Một biểu đồ 10 phút có thể chỉ thấy WAL tăng và kết luận disk sắp hết. Hãy vẽ ít nhất **24–72h** để thấy chu kỳ head/compaction, rồi thêm **7–30 ngày** để phân biệt trend tăng thật.

**No data khác 0 GiB.** Nếu Prometheus không self-scrape, chính dashboard self-metrics cũng có thể mất dữ liệu; cần giám sát storage/Pod từ hệ thống độc lập hoặc HA.

## 28. Ví dụ cảnh báo disk và compaction (dùng với metric labels thực)

Một alert rule **để minh họa**, không phải file drop-in:

```yaml
groups:
  - name: prometheus-storage-capacity
    interval: 1m
    rules:
      - alert: PrometheusStorageLowFreeSpace
        expr: |
          (
            node_filesystem_avail_bytes{
              mountpoint="/var/lib/prometheus",
              fstype!~"tmpfs|overlay"
            }
            /
            node_filesystem_size_bytes{
              mountpoint="/var/lib/prometheus",
              fstype!~"tmpfs|overlay"
            }
          ) < 0.15
        for: 10m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Volume Prometheus sắp hết chỗ: {{ $labels.instance }}"
          description: |
            Disk available <15% trên mount tương ứng.
            Kiểm tra WAL/head/compaction peak và tăng trưởng ingest.

      - alert: PrometheusTSDBCompactionFailures
        expr: |
          increase(prometheus_tsdb_compactions_failed_total[15m]) > 0
        for: 2m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "TSDB compaction vừa có lỗi"
```

**Trước production:** chỉnh mountpoint, job/instance, labels theo thực tế; bảo đảm Node Exporter đo đúng PVC. Với counter compactions thất bại, biểu thức `increase` có thể rỗng khi không có samples; cần alert riêng cho target/metric absence.

### Tránh alert chỉ nhìn retention size

`retention.size=90GB` không có nghĩa alarm duy nhất là `blocks_bytes>90GB`. Disk vẫn có thể đầy khi WAL/head/temporary lớn. **Tín hiệu về khả năng ghi đĩa là filesystem free**; phân tích blocks/WAL/head là bước giải thích nguyên nhân.

## 29. Khi compaction bị nghẽn, disk có thể xấu đi thế nào?

```mermaid
flowchart TD
    A["Compaction không hoàn tất"] --> B["Old blocks + temporary files tồn tại lâu"]
    B --> C["Disk usage tăng"]
    C --> D["WAL/checkpoint/head tiếp tục có phát sinh"]
    D --> E["Không đủ free space cho ghi mới"]
    E --> F["Ingestion/rules/query có nguy cơ lỗi"]
    F --> G["Alert từ Prometheus có thể không đến<br/>nếu chính Prometheus gặp sự cố"]
```

Trong tình huống này:

1. **Không xóa ngẫu nhiên WAL/chunks/blocks**.
2. Đọc logs Prometheus, `prometheus_tsdb_compactions_failed_total`, checkpoint failures và filesystem I/O errors.
3. Xác định có **temporary files còn sót** do compaction lỗi không; chỉ cleanup theo **quy trình được chứng minh an toàn** và khi cần với snapshot/backup.
4. Kiểm tra volume có thể **expand online** hay phải đưa change window.
5. Điều tra root cause: disk full, file permission, corrupted blocks, slow I/O, OOM, churn.

Nếu Prometheus tự giám sát và chết vì disk full, **self-metrics không còn cập nhật**. Cần external monitoring từ Kubernetes/host/cloud để báo sớm và báo khi chính Prometheus không hoạt động.

## 30. Biện pháp giảm nhu cầu lưu trữ theo mức an toàn

| Biện pháp | Ảnh hưởng | Tradeoff |
| --- | --- | --- |
| Giảm nhãn high-cardinality | Giảm số series/churn/WAL/index | Có thể mất dimension, cần chỉnh instrumentation |
| Tăng scrape interval 15s → 30s | Giảm samples/s khi series không đổi | Mất độ phân giải tín hiệu, alert chậm |
| Drop metrics ít giá trị bằng `metric_relabel_configs` | Giảm ingest tại TSDB | Không thể query metrics đã bị drop |
| Giới hạn histogram buckets/labels | Giảm classic histogram series | Sai số quantile/SLO thresholds có thể tăng |
| Dùng native histogram phù hợp | Thường ít series hơn | Composite samples có chi phí riêng |
| Rút retention time có chính sách | Giảm blocks lịch sử | Không còn phân tích sự cố cũ, vi phạm yêu cầu dữ liệu nếu bắt buộc |
| Đặt size retention bảo thủ | Giảm nguy cơ disk full | Có thể giữ ít ngày hơn kỳ vọng |
| Tăng PVC/thêm shard | Thêm capacity | Chi phí và độ phức tạp vận hành |
| Remote storage dài hạn | Giảm áp lực local retention theo thiết kế | Chi phí remote/replication và query complexity |

**Không dùng `write_relabel_configs` của remote write để kỳ vọng giảm local TSDB**: nhãn/series bị drop chỉ trước khi gửi remote có thể vẫn được lưu local. Muốn giảm local ingestion, phải kiểm soát metric generation hoặc metric relabeling **trước khi ingest**.

### Thay interval không miễn phí

Scrape 15s → 60s có thể giảm khoảng 4 lần samples/giây nhưng làm việc phát hiện incident 30s khó hơn hoặc kém chính xác; cửa sổ `rate(...[1m])` có thể thiếu samples. Cần điều chỉnh SLO/alerting windows đồng thời.

## 31. Retention size không phải cơ chế cắt disk theo từng byte

Một số hành vi thực tế:

- Prometheus xóa **toàn bộ blocks cũ**, không “cạo bớt” 10% cuối của từng block để đạt đúng một con số bytes.
- Khi có hai policies, size có thể làm xóa lịch sử trước mốc time.
- Trong compaction, **source và output cùng tồn tại**, total disk có thể vượt `retention.size` tạm thời.
- WAL/head vẫn cần không gian để hoạt động; không thể xóa chúng giống blocks lịch sử.
- Cleanup có nhịp chạy, không phải synchronous disk quota enforcement.
- Bản backup/snapshot đặt cùng volume còn tốn thêm dung lượng.

### Ranh giới của một giải pháp dung lượng

**Retention config không thay thế Linux filesystem quota, PVC capacity và alert available space.** Có thể coi retention.size là **chính sách quản trị lượng lịch sử**, còn disk size/headroom là **năng lực vận hành thực tế**.

## 32. Đọc cấu hình thực tế mà không giả định bản đang chạy

Các nguồn kiểm tra:

```bash
# Kiểm tra cú pháp file dự kiến (không tự reload)
promtool check config ./prometheus.yml

# Quan sát runtime build info của server được cấp quyền
curl -fsS 'http://127.0.0.1:9090/api/v1/status/buildinfo'

# Xem status config nếu được phép (có thể chứa thông tin nhạy cảm)
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
```

**Không gửi toàn bộ config vào chat/ticket công khai**: có thể có đường dẫn nội bộ, endpoints, secrets đã bị masked hoặc chưa bị masked hoàn toàn tùy triển khai.

Nếu dùng Prometheus Operator/Helm, retention có thể được cấu hình trong CRD/values chứ không sửa `prometheus.yml` trực tiếp. **Bài không đọc hay chỉnh CRD của repo khác**; hãy đối chiếu docs của Operator version được dùng.

### Cần xác nhận

1. Prometheus version và chạy server hay agent mode.
2. `--storage.tsdb.path` và mount volume thật.
3. Retention được đặt trong `global.storage.tsdb.retention` hay CLI flags.
4. Time limit/size limit và thứ tự ưu tiên khi cả hai cùng có.
5. TSDB head/WAL compression behavior.
6. Volume capacity hiện có và khả năng expansion.

## 33. Lab chỉ đọc: đo một server Prometheus đang chạy

**Phạm vi:** môi trường thử nghiệm hoặc production **chỉ có quyền đọc**. Không chỉnh retention, không chạy cleanup/delete, không restart hay phát tín hiệu.

### Bước 1 — Kiểm tra metrics có tồn tại

Trong Prometheus UI, chạy:

```promql
prometheus_tsdb_head_series
prometheus_tsdb_storage_blocks_bytes
prometheus_tsdb_wal_storage_size_bytes
prometheus_tsdb_head_chunks_storage_size_bytes
```

Nếu query nào rỗng, không thay bằng 0; xem phiên bản, permissions và self-scrape config.

### Bước 2 — Đọc ingest rate

```promql
sum(rate(prometheus_tsdb_head_samples_appended_total[5m]))
```

Ghi R_avg qua 24h và peak cửa sổ trong 7d. Không dùng một sample tại thời điểm ít traffic để sizing cả tháng.

### Bước 3 — Ghi peaks WAL/head

```promql
max_over_time(prometheus_tsdb_wal_storage_size_bytes[24h])
max_over_time(prometheus_tsdb_head_chunks_storage_size_bytes[24h])
```

Lặp với cửa sổ 7d nếu retention đủ, có thể giảm sampling interval để bớt tải query.

### Bước 4 — Đo disk thật

Trên node/container được cho phép (lệnh chỉ đọc):

```bash
df -h /prometheus
du -sh /prometheus/wal /prometheus/chunks_head
du -sh /prometheus
```

**Kết quả có thể khác TSDB self-metrics** vì filesystem chứa file ngoài TSDB, cách đếm allocated blocks vs logical bytes, retention cleanup hoặc mount path không giống nhau.

### Bước 5 — Tính storage theo công thức

Ghi:

```text
R_avg = ... samples/s
T = ... ngày
b = ... B/sample (giả định hoặc đo)
D_blocks = R_avg × T × 86400 × b / 1024^3 GiB
W_peak = ... GiB
H_peak = ... GiB
C_peak = ... GiB
Safety = ... GiB
PVC_needed = D_blocks + W_peak + H_peak + C_peak + Safety
```

### Bước 6 — Đối chiếu kết quả

Đặt sai lệch giữa dự báo và thực tế lên bảng, giải thích bằng churn/histograms/overheads/burst/retention policy. Nếu dự báo cao hơn quá nhiều, **không** tự giảm PVC ngay; cần quan sát nhiều chu kỳ và kiểm tra nhu cầu restore/backup.

## 34. Lab tình huống compaction peak 3 ngày

Giả sử:

```text
Block storage 30d = 48,28 GiB
Retention 30d => max compacted block span thông thường <=3d
Ingest/bytes tương đối đều
=> block 3d sơ bộ ≈ 48,28×3/30 = 4,83 GiB
```

Với input blocks tổng 4,9 GiB, output compacted block 4,6 GiB:

```text
Trước compaction: 4,9 GiB cho nhóm source blocks
Trong compaction: 4,9 + 4,6 = 9,5 GiB
Sau compaction:  4,6 GiB cho output
Extra peak:      4,6 GiB
```

### Ba câu hỏi khi phân tích

1. Nếu filesystem còn **3 GiB**, có đủ cho output 4,6 GiB không? **Không**.
2. Nếu size retention là 80% volume, có bảo đảm đủ không? **Không**, còn tùy WAL/head/compaction/freespace.
3. Có nên xóa ngay source blocks bằng `rm` trước khi compaction ghi xong? **Không**, có thể phá dữ liệu.

**Đây là bài toán số minh họa**, không phải kích thước block bắt buộc của Prometheus. Đo block/temporary peak thực bằng thống kê TSDB, logs và filesystem metrics, đặc biệt quanh mốc compaction.

## 35. Runbook: disk free giảm nhanh nhưng Prometheus vẫn query được

**Mục tiêu:** xác định nguồn tăng trước khi gây mất dữ liệu.

1. **Xác minh đúng volume**: PVC/host mount nào chứa `--storage.tsdb.path`?
2. **Đọc free bytes/inodes**: `df -h`, `df -i`; disk free quá thấp có thể ngăn write.
3. **Kiểm tra ingest rate và series**: có traffic burst, classic histogram bucket tăng, churn label không?
4. **Xem WAL/head peak** so với pattern 24h/7d; có đợt checkpoint/truncate sắp hoàn tất?
5. **Xem compaction failures/logs**; có output temporary đang tồn tại không?
6. **Đối chiếu retention policy**: size/time limit, behavior xóa block toàn khối, độ trễ cleanup.
7. **Kiểm tra snapshot/backup** có nằm trên cùng mount không, có file không thuộc TSDB chiếm chỗ không.
8. **Tính thời gian còn lại** dựa trên current free + growth trend nhưng chú ý răng cưa.
9. **Ưu tiên tăng dung lượng hoặc giảm ingestion theo change phù hợp**, không xóa WAL đang active.
10. **Theo dõi sau xử lý**: ingestion hoạt động, disk free tăng bền, compactions thành công, Grafana/alerts vẫn có data.

### Những thao tác không làm khi chưa có runbook/backup

- `rm -rf /prometheus/wal` hoặc `chunks_head`.
- Xóa các thư mục ULID blocks bằng tay khi Prometheus đang chạy.
- Gọi TSDB admin `delete_series` để “giải phóng ngay” vì nó có thể tạo tombstones, không tương đương giải phóng disk tức thì.
- Tắt scrape toàn bộ production để giảm disk mà không đánh giá impact on-call/SLO.
- Giảm retention xuống mức vi phạm yêu cầu lưu trữ dữ liệu mà không có quyết định.
- Copy filesystem nóng khi TSDB vẫn ghi rồi mặc định backup nhất quán.

## 36. Runbook: WAL quá lớn và Prometheus restart chậm

**Triệu chứng:** WAL size tăng, Prometheus replay lâu khi khởi động lại, thời gian `/-/ready` 503 kéo dài.

### Hướng chẩn đoán

1. Đo peak WAL, checkpoint và samples/s; so với đỉnh quá khứ.
2. Kiểm tra last successful compaction, WAL checkpoint/truncation failures, disk I/O.
3. Xem cardinality head, churn và những metric labels mới sau deploy.
4. Kiểm tra filesystem tương thích (local/POSIX), không phải NFS/EFS unsupported theo docs.
5. Đọc log WAL replay, corruption warnings và thời gian startup.
6. Đảm bảo **startupProbe** của Kubernetes đủ thời gian cho WAL replay, tránh liveness kill-loop.
7. Nếu cần sửa corruption, chỉ làm theo quy trình backup/restore và mức mất dữ liệu đã phê duyệt.

### WAL lớn không nhất thiết là một lỗi

Trên high-ingest Prometheus, WAL giữ ít nhất khoảng hai giờ dữ liệu raw, nên có thể lớn hơn rất nhiều 384 MiB. **Dựa vào peak benchmark và failures/lag**, không đặt ngưỡng cố định “WAL > 1 GiB là lỗi” cho mọi deployment.

## 37. Những sai lầm tính toán thường gặp

| Phát biểu sai | Vì sao sai | Cách làm đúng |
| --- | --- | --- |
| “Cần 30d × samples/s × 1,5B là đủ PVC” | Bỏ WAL/head/compaction | Tính thêm peak + margin |
| “WAL cũng chỉ 1–2B/sample” | WAL raw ít nén hơn block | Dùng số đo WAL bytes, không áp block ratio |
| “3 segments = WAL luôn 384MiB” | High-ingest giữ nhiều hơn | Ghi peak qua các chu kỳ |
| “Retention size 100% volume là an toàn” | Compaction cần block output, WAL vẫn ghi | Chừa buffer và kiểm tra worst case |
| “retention.time=30d bảo đảm 30 ngày exact” | Block granularity và size policy có thể giới hạn | Theo dõi oldest sample/time coverage |
| “Compaction tốn tối đa 10% PVC” | 10% là **block time span** | Dự báo actual block output bytes |
| “WAL tăng 1h nghĩa checkpoint hỏng” | WAL có pattern chu kỳ | So nhiều chu kỳ + failure metrics |
| “`head_series` bằng samples/s” | Series count ≠ sample rate | `rate(head_samples_appended_total)` |
| “`sum(scrape_samples_scraped)` là ingest thực” | Rejection/relabel/failed scrape | Đọc TSDB append counter |
| “Drop remote_write labels làm local TSDB nhỏ” | Local ingestion đã xảy ra | Metric relabel trước ingest |
| “`df` bằng block bytes metric” | `df` gồm mọi file trên filesystem | So đối chiếu `du`, WAL/head/blocks |
| “Snapshot cùng volume không tốn chỗ” | Snapshot/copy có thể tăng disk | Budget riêng hoặc storage backup ngoài |
| “Không còn query nghĩa phải xóa WAL” | Có nhiều nguyên nhân: I/O, RAM, corruption | Diagnose và backup trước |
| “Native histogram 1 series = 1 float sample” | Composite sample lớn hơn | Benchmark bytes/ingest và query cost |
| “`size: 90GB` nghĩa 90×10⁹B” | Prometheus đơn vị size theo powers-of-two | Đọc docs và tính theo GiB |

## 38. Bài tập tính toán và đáp án

### Bài 1 — Số samples mỗi giây

**Đề:** 120.000 series, scrape 20s. Ước lượng ingest rate nếu mỗi series có một sample mỗi scrape?

**Đáp án:** `120000/20 = 6000 samples/s`. Đây là baseline; self-metrics có thể khác khi có rejected/missing/dynamic series.

### Bài 2 — Dung lượng compressed blocks 15 ngày

**Đề:** 6.000 samples/s, 15d, 1,5 B/sample.

**Đáp án:**

```text
15d = 15×86400 = 1.296.000s
Samples = 6.000 × 1.296.000 = 7.776.000.000
Bytes = 7.776.000.000 × 1,5 = 11.664.000.000
GiB ≈ 10,86
```

Con số này **chưa** gồm WAL/head/compaction.

### Bài 3 — Biên độ nén

**Đề:** 34,56 tỷ samples, nén 1–2 B/sample.

**Đáp án:** Khoảng **32,19–64,37 GiB** compressed blocks; trung điểm 1,5 B/sample ≈48,28 GiB.

### Bài 4 — WAL tối thiểu

**Đề:** Vì sao không đặt WAL budget đúng 3×128MiB?

**Đáp án:** Ba segments là sàn cấu trúc, WAL còn phụ thuộc ingest raw đủ ~2 giờ, checkpoints/peak và rất có thể cần nhiều segments. Phải đo observed peak.

### Bài 5 — 80% retention size

**Đề:** PVC 150 GiB; 80% là bao nhiêu?

**Đáp án:** **120 GiB**. Đây là mức trần tham chiếu chứ không chắc an toàn nếu WAL/head/compaction quá lớn.

### Bài 6 — Kiểm tra PVC worst case

**Đề:** Blocks limit=90GiB, WAL=12GiB, head=6GiB, extra compaction=11GiB, margin=15GiB, PVC=150GiB.

**Đáp án:** Tổng 134GiB, còn **16GiB** theo mô hình bảo thủ. Nếu peaks lớn hơn dự báo, vẫn có thể thiếu.

### Bài 7 — Tăng traffic 50%

**Đề:** Baseline blocks 48,28GiB, hệ số tăng 1,5 và bytes/sample không đổi.

**Đáp án:** ≈**72,42 GiB**. Không mặc định WAL/head có đúng cùng tỷ lệ nếu churn/encoding thay đổi.

### Bài 8 — Compaction block 3 ngày

**Đề:** Retention 30d, blocks nén 48,28GiB, ingest đều. Dung lượng một block tối đa 3 ngày?

**Đáp án:** Mô hình sơ bộ `48.28×3/30 = 4.828 GiB`. Không phải hard bound về bytes.

### Bài 9 — Compaction output peak

**Đề:** Source blocks 4,9GiB, output 4,6GiB.

**Đáp án:** Trong giai đoạn ghi output, có thể cần khoảng **9,5GiB** cùng tồn tại. Extra peak ≈4,6GiB.

### Bài 10 — Retention 30d + size 90GiB

**Đề:** 30d cần 105GiB compressed blocks; size limit 90GiB.

**Đáp án:** Size policy có thể xóa blocks cũ trước 30d. Không được tuyên bố thỏa 30-day history SLO.

### Bài 11 — Series và samples/s

**Đề:** Head series tăng 2× nhưng samples/s gần như không đổi. Có mâu thuẫn?

**Đáp án:** Không nhất thiết. Có thể nhiều series tồn tại/stale nhưng không có samples mới, hoặc interval khác. Phải đo cả accepted sample rate và churn.

### Bài 12 — Disk full dù retention.size 80%

**Đáp án:** WAL/head, compaction source+output, checkpoint, retention cleanup lag, snapshot hoặc file khác có thể chiếm buffer. Xem `df`/`du` và component metrics.

### Bài 13 — Vì sao không xóa WAL ngay?

**Đáp án:** WAL giúp khôi phục head chưa persist. Xóa có thể mất dữ liệu và gây lỗi khởi động; chỉ dùng quy trình cứu hộ có backup và đánh giá mất dữ liệu.

### Bài 14 — Thay scrape interval

**Đề:** Giữ nguyên series, đổi 15s → 30s. Block growth thay đổi thế nào?

**Đáp án:** Khoảng giảm một nửa theo giả định mỗi series có sample đều, nhưng alerting resolution kém hơn và bytes/sample có thể thay đổi.

### Bài 15 — WAL và remote write

**Đề:** Bật remote write sang backend dài hạn, local TSDB tự giảm xuống 0?

**Đáp án:** Không. Ở Prometheus server mode, local TSDB vẫn lưu theo retention local; backend ngoài có chi phí riêng. Agent mode có mô hình lưu khác.

### Bài 16 — FS metrics nhầm mount

**Đề:** `node_filesystem_avail_bytes{mountpoint="/prometheus"}` rỗng trong Pod.

**Đáp án:** Node Exporter thấy path host hoặc PVC mount khác; cần map đúng filesystem/volume. Không ép vector rỗng thành 0 bytes.

### Bài 17 — Checkpoint răng cưa

**Đề:** WAL tăng 90 phút rồi giảm lớn. Có chắc lỗi?

**Đáp án:** Không. Có thể chu kỳ checkpoint/truncate bình thường. Đọc failures, logs và pattern dài hơn.

### Bài 18 — Long retention và filesystem không hỗ trợ

**Đề:** Đặt TSDB trên NFS/EFS để dễ scale storage?

**Đáp án:** Prometheus docs cảnh báo NFS/EFS không được hỗ trợ cho local TSDB do rủi ro không tương thích POSIX/corruption. Ưu tiên filesystem local/POSIX phù hợp; dùng remote/object storage architecture chuyên biệt cho scale/HA.

## 39. Checklist trước khi nghiệm thu kế hoạch lưu trữ

1. Đã biết Prometheus **server mode hay agent mode**?
2. `--storage.tsdb.path` trỏ đúng volume/PVC, không nhầm path trong container với host?
3. Đã xác định **SLO retention** theo ngày, và time/size policies?
4. Đã đo accepted ingested samples/s bằng self-metric, không chỉ series count?
5. Đã tính cả average rate và peak/burst theo thời gian?
6. Đã dự báo series/cardinality growth do labels, deployments và histogram buckets?
7. Đã đo bytes/sample nén thực tế, hay ghi rõ khoảng giả định 1–2 B/sample?
8. Đã đổi đúng **bytes/GB/GiB** và đơn vị size retention của Prometheus?
9. Có tách compressed blocks khỏi WAL/head khi dự báo?
10. Có tính WAL ít nhất ba segments và khả năng giữ hơn hai giờ dữ liệu raw?
11. Có đo `max_over_time(wal_storage_size_bytes[24h/7d])`?
12. Có lưu ý checkpoint/truncate tạo răng cưa và peak ngắn?
13. Có đo `chunks_head` peak riêng, không nhầm nó với RAM head?
14. Có dự phòng extra output block trong compaction trước khi source xóa?
15. Có hiểu max block span **10% retention hoặc 31d** là thời lượng, không phải bound disk?
16. Có xét cleanup retention theo block và độ trễ dọn dữ liệu?
17. Nếu đặt size retention, đã kiểm tra giới hạn **≤80–85% disk** theo docs?
18. Đã kiểm tra công thức **blocks limit + WAL + head + compaction + ops margin < PVC**?
19. Khi PVC gần đầy, có đủ lead time để resize trước khi ingestion lỗi?
20. Có đo **filesystem free bytes** trên đúng mount chứ không chỉ `prometheus_tsdb_storage_blocks_bytes`?
21. Có alert compaction failures/WAL checkpoint failures và telemetry absence?
22. Có meta-monitoring bên ngoài khi Prometheus tự chết vì disk full?
23. Có kiểm tra `df -i` khi filesystem đầy inode dù bytes còn trống?
24. Có biết retention config hỗ trợ trong **phiên bản** đang chạy (config fields hay flags deprecated)?
25. Có chạy `promtool check config` trước khi thay policy?
26. Có owner/change record/backup/rollback nếu retention không đạt?
27. Không bật TSDB admin delete để “sửa đầy đĩa” khi chưa có kế hoạch?
28. Không xóa WAL/chunks/head/blocks đang active bằng shell?
29. Có mô hình volume riêng cho snapshot/backup nếu backup ở cùng filesystem?
30. Có xem remote-write queue/backlog và kiến trúc long-term storage khi tăng retention?
31. Có thiết kế alerting windows khi thay scrape interval để giảm disk?
32. Có kiểm tra storage filesystem hỗ trợ POSIX, tránh NFS/EFS cho local TSDB?
33. Có đo lại sau rollout mỗi 24h/7d và cập nhật worksheet?
34. Có khả năng tăng dung lượng/shard nếu đợt traffic vượt planned peak?
35. Đã kiểm tra sample completeness sau sự cố disk để biết ảnh hưởng lên SLO/alerts?

**Tổng kết:** Muốn ước lượng dung lượng TSDB đúng, hãy bắt đầu từ `samples/s × retention_seconds × bytes/sample` để ra **khối lượng blocks nén**, sau đó **bổ sung WAL, checkpoint, `chunks_head`, compaction output tạm thời, độ trễ cleanup và phần dự phòng vận hành**. Prometheus giữ WAL tối thiểu ba segments ~128MB, blocks lịch sử được compact từ các cửa sổ khoảng hai giờ, và compaction có thể làm disk vượt retention size tạm thời. Khuyến nghị **retention size tối đa 80–85% volume** chỉ là nguyên tắc khởi đầu; phải đo **peak của chính workload**, kiểm tra free space thật và tính khả năng tăng trưởng. Một kế hoạch tốt không chỉ giữ được đủ ngày dữ liệu, mà còn giữ Prometheus **ghi được samples và đánh giá cảnh báo** trong thời gian WAL/checkpoint/compaction cao điểm.

### Tài liệu chính thức và nguồn kiểm chứng

- [Prometheus – Storage: on-disk layout, WAL, compaction, retention và sizing](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus – Configuration: global.storage.tsdb.retention](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus – Command-line flags: storage.tsdb](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/)
- [Prometheus – TSDB format](https://prometheus.io/docs/prometheus/latest/storage/#on-disk-layout)
- [Prometheus – Metric and label naming / cardinality](https://prometheus.io/docs/practices/naming/)
- [Prometheus – Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/)
- [Prometheus – Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
- [Prometheus – Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus – Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus – Security model and admin APIs](https://prometheus.io/docs/operating/security/)
- [Kubernetes – Persistent Volumes and resize behavior](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
