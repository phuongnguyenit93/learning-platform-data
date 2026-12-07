# Lưu trữ theo cột, nén và loại bỏ tệp không liên quan

> **Chương:** Bộ máy InfluxDB 3  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện; hiểu tags, fields, timestamp, các thế hệ InfluxDB, Telegraf, lưu giữ và vận hành.

## 1. Vì sao bộ máy cần lưu trữ theo cột và dọn tệp?

Một hệ thống metrics có thể ghi hàng triệu điểm mỗi ngày. Mỗi điểm gồm timestamp, tag như `host`/`region` và field như `cpu_usage`/`memory_used`. Nếu query chỉ cần CPU của một host trong 15 phút, engine không nên đọc toàn bộ cột không liên quan và giải mã mọi dữ liệu của bảng.

InfluxDB 3 tổ chức dữ liệu theo hướng phân tích:

- **Lưu trữ theo cột:** các giá trị của cùng cột được tổ chức gần nhau để engine chỉ đọc những cột query cần.
- **Nén theo kiểu dữ liệu:** timestamp, số thực và chuỗi có đặc tính khác nhau; mã hóa phù hợp giúp giảm dung lượng và chi phí đọc.
- **Compaction:** hợp nhất các tệp nhỏ thành những tệp được tổ chức tốt hơn cho truy vấn.
- **Cleanup:** xóa tệp cũ đã được thay thế hoặc tệp tạm không còn được metadata/checkpoint tham chiếu, sau khi hệ thống xác minh an toàn.

Các khái niệm này liên quan nhau nhưng không đồng nghĩa. Nén làm tệp nhỏ hơn; compaction tổ chức lại dữ liệu; cleanup thu hồi tệp có thể bỏ; retention xóa dữ liệu đã hết thời hạn. Không nên tự xóa object chỉ vì tên tệp trông cũ hoặc vì một thế hệ compaction đã xuất hiện.

## 2. Phân biệt các storage engine trong InfluxDB 3

Đây là ranh giới phiên bản quan trọng nhất khi đọc tài liệu về file format và cleanup:

| Sản phẩm/trạng thái | Storage engine | File dữ liệu chính | Ghi chú |
| --- | --- | --- | --- |
| InfluxDB 3 Core | Parquet engine | `.parquet` | Core luôn dùng Parquet; không có upgraded storage engine của Enterprise |
| Enterprise cluster cũ, bắt đầu từ 3.10 trở về trước và chưa migrate | Legacy Parquet engine | `.parquet` | Có compaction generations; Gen1 cleanup là cơ chế riêng |
| Enterprise cluster mới từ 3.11+ | Upgraded storage engine | `.pt` | Mặc định cho cluster mới; có column families và orphaned file cleanup |
| Enterprise cluster cũ đã chạy migration | Upgraded storage engine | `.pt` sau khi chuyển đổi | Có thể tồn tại hybrid mode trong quá trình migrate |

**Không suy engine chỉ từ số phiên bản server.** Enterprise cũ chạy 3.11/3.12 vẫn có thể tiếp tục dùng Parquet nếu chưa chạy migration. Ngược lại, cluster mới tạo trên 3.11+ mặc định dùng upgraded storage engine. InfluxDB 3 Core không bao gồm engine nâng cấp này. <sup>[1], [2]</sup>

### 2.1. Luồng ghi của Parquet engine

Trong Core và Enterprise còn dùng Parquet, luồng ghi khái quát:

```mermaid
flowchart TD
    A["Write request"] --> B["Validate + in-memory write buffer"]
    B --> C["WAL persisted to object store"]
    C --> D["Queryable buffer: recent data"]
    D --> E["Persist older data as Parquet"]
    E --> F["Object storage / local file object store"]
    F --> G["In-memory file cache for recent Parquet"]
```

Các mặc định được tài liệu InfluxDB 3 Core mô tả:

- Write buffer được flush vào WAL khoảng mỗi **1 giây**.
- Dữ liệu sau WAL persistence chuyển vào queryable buffer và có thể query.
- Server giữ tối đa **900 WAL files** (tương đương khoảng 15 phút theo mặc định được tài liệu mô tả).
- Khoảng mỗi **10 phút**, dữ liệu cũ hơn trong queryable buffer được persist thành Parquet; khoảng 5 phút gần nhất tiếp tục nằm trong bộ nhớ.
- Các Parquet file vừa persist có thể được cache trong RAM để giảm lượt đọc object storage.

Đây là mặc định, không phải cam kết mọi cấu hình hoặc workload đều có đúng độ trễ trên. Thay đổi tần suất persist làm thay đổi trade-off giữa độ bền, I/O và bộ nhớ. <sup>[3]</sup>

### 2.2. Parquet là định dạng cột

Apache Parquet lưu dữ liệu theo cột thay vì chỉ lưu tuần tự từng hàng. Khi query yêu cầu `time` và `cpu_usage`, engine có thể tránh đọc các cột như `disk_bytes` hoặc `firmware_version` nếu chúng không cần cho predicate hay projection.

Ví dụ dữ liệu logic:

| time | host | cpu_usage | memory_used | disk_read_bytes |
| --- | --- | ---: | ---: | ---: |
| 10:00 | app01 | 42.1 | 6.2 | 1024 |
| 10:01 | app01 | 45.3 | 6.3 | 2048 |
| 10:02 | app01 | 41.8 | 6.4 | 1536 |

Query:

```sql
SELECT time, host, cpu_usage
FROM host_metrics
WHERE time >= now() - INTERVAL '15 minutes'
  AND host = 'app01';
```

Không cần giải mã toàn bộ cột `memory_used` và `disk_read_bytes` chỉ để trả CPU. Tính năng column pruning giúp giảm I/O và lượng dữ liệu phải giải mã. Tuy nhiên, nếu query lọc trên cột khác, engine vẫn có thể cần đọc cột đó để đánh giá predicate.

## 3. Upgraded storage engine: file .pt và column families

Từ InfluxDB 3 Enterprise 3.11+, cluster mới mặc định dùng upgraded storage engine. Định dạng file mới là `.pt`, được thiết kế cho workload time-series, wide schema và query chọn lọc cao.

Trong file `.pt`:

- Dữ liệu được sắp xếp theo column-family key, series key và timestamp.
- Các trường liên quan có thể được nhóm thành column family.
- Query chỉ tham chiếu một family có thể đọc block family đó và bỏ qua family không cần.
- Compaction tổ chức các run set/file để query và lọc dữ liệu hiệu quả hơn.

Định dạng `.pt` là định dạng lưu trữ của upgraded engine; không đổi tên file Parquet thành `.pt` hoặc đọc trực tiếp file này bằng thư viện Parquet. <sup>[1]</sup>

### 3.1. Column family là gì?

Column family gom các field thường được truy vấn cùng nhau. Một bảng metrics rộng có thể có hàng trăm field: CPU, memory, disk, network. Nếu query CPU chỉ đọc CPU family, engine tránh đọc block memory và disk.

Có thể chỉ định family trong field name của Line Protocol bằng dấu `::`:

```text
metrics,host=app01 cpu::usage_user=55.2,cpu::usage_sys=12.1,cpu::usage_idle=32.7 1000000000
metrics,host=app01 mem::free=2048i,mem::used=6144i,mem::cached=1024i 1000000000
metrics,host=app01 disk::read_bytes=50000i,disk::write_bytes=32000i 1000000000
```

Kết quả logic:

| Family | Fields |
| --- | --- |
| `cpu` | `usage_user`, `usage_sys`, `usage_idle` |
| `mem` | `free`, `used`, `cached` |
| `disk` | `read_bytes`, `write_bytes` |

Query chỉ dùng `mem::free` có thể bỏ qua CPU và disk family blocks. Chỉ dấu `::` đầu tiên có ý nghĩa phân tách family; ví dụ `a::b::c` tạo family `a` và field `b::c`. <sup>[1]</sup>

### 3.2. Field không có prefix family

Nếu ghi field không có `::`, engine tự gán vào các family sinh tự động như `__0`, `__1`; mỗi family chứa tối đa 100 field theo tài liệu storage engine.

Không bắt buộc phải gắn family cho mọi field. Hãy nhóm field theo access pattern thực tế:

- CPU family cho query CPU.
- Memory family cho query bộ nhớ.
- Disk/network family cho telemetry I/O.
- Tránh gom field ít liên quan vào cùng family nếu phần lớn query chỉ đọc một phần nhỏ.

Đây là tối ưu layout vật lý, không thay đổi bản chất measurement/tag/field của mô hình dữ liệu. Consumer vẫn phải truy vấn đúng tên field mà schema công bố.

## 4. Nén theo đặc tính của từng kiểu dữ liệu

Không phải cột nào cũng có cùng phân phối. Timestamp thường tăng đều; số thực có thể thay đổi từ từ; tag chuỗi có thể lặp lại hàng nghìn lần. Dùng một cách mã hóa cho mọi kiểu dữ liệu sẽ bỏ lỡ cơ hội giảm kích thước.

### 4.1. Các cách mã hóa trong upgraded .pt

Tài liệu InfluxDB 3 Enterprise mô tả một số thuật toán type-specific:

| Dữ liệu | Cách mã hóa được tài liệu nêu | Ý tưởng |
| --- | --- | --- |
| Timestamp | Delta-delta RLE | Lưu chênh lệch giữa các chênh lệch liên tiếp; run-length encoding nén các mẫu lặp |
| Float | Gorilla encoding | Tận dụng các bit giống nhau giữa các giá trị float liên tiếp |
| String có cardinality thấp | Dictionary encoding | Lưu dictionary giá trị và mã tham chiếu thay vì lặp nguyên chuỗi |
| Kiểu dữ liệu khác | Mã hóa thích ứng theo đặc tính | Chọn cách biểu diễn phù hợp với kiểu và dữ liệu |

Ví dụ timestamp đều mỗi giây:

```text
1700000000
1700000001
1700000002
1700000003
1700000004
```

Thay vì lưu từng timestamp như một số nguyên độc lập, mã hóa delta có thể lưu mốc đầu và chênh lệch; delta-delta còn tận dụng việc chênh lệch giữa các timestamp gần như không đổi. RLE giúp nén chuỗi mẫu lặp. Đây là mô tả nguyên lý, không phải byte layout để tự triển khai parser.

### 4.2. Gorilla encoding cho float

Metrics như CPU, nhiệt độ hoặc độ ẩm thường thay đổi liên tục nhưng nhiều giá trị liên tiếp có phần bit giống nhau. Gorilla encoding khai thác sự giống nhau của biểu diễn IEEE-754 giữa các mẫu float để lưu phần thay đổi.

Không có nghĩa giá trị được làm tròn hay mất precision theo một ngưỡng nghiệp vụ. Mục tiêu là mã hóa gọn hơn nhưng vẫn bảo toàn giá trị theo định dạng lưu trữ mà engine hỗ trợ.

### 4.3. Dictionary encoding cho chuỗi lặp

Tag như `region=ap-southeast` hoặc `status=healthy` thường lặp lại. Dictionary encoding có thể lưu mỗi chuỗi một lần trong dictionary và dùng mã số tham chiếu cho các hàng.

Hiệu quả phụ thuộc cardinality:

- Cardinality thấp: ít giá trị khác nhau, dictionary nhỏ và tái sử dụng nhiều.
- Cardinality cao: nhiều giá trị khác nhau, lợi ích dictionary có thể giảm.

Đây là một lý do nên thiết kế tag có giá trị ổn định, có tập giá trị hữu hạn khi phù hợp với nghiệp vụ. Không nên tạo tag chứa UUID/request ID duy nhất cho từng event nếu không cần lọc theo chiều đó.

### 4.4. Parquet và .pt không dùng chung một danh sách thuật toán

Parquet là định dạng cột được Core và legacy Enterprise sử dụng. Upgraded Enterprise dùng định dạng cột riêng `.pt` với các thuật toán theo kiểu dữ liệu như bảng trên. Không suy ra rằng Parquet cũng dùng Gorilla hoặc rằng file `.pt` có thể đọc bằng Parquet reader.

Tài liệu storage engine công bố ví dụ thuật toán của `.pt`, nhưng không đưa ra một codec mặc định duy nhất cho mọi cột/phiên bản Parquet. Khi lập kế hoạch dung lượng, đo kích thước thực tế trên dữ liệu đại diện thay vì lấy một tỷ lệ nén cố định làm cam kết.

## 5. Compaction: hợp nhất và tổ chức lại file

Trong quá trình ingest, dữ liệu thường đến thành các batch nhỏ. Nếu để quá nhiều file nhỏ, query phải mở và quản lý nhiều object, metadata và index hơn. Compaction hợp nhất các phần dữ liệu thành các file/run set lớn hơn, sắp xếp lại dữ liệu và xây dựng cấu trúc hỗ trợ query.

### 5.1. Compaction trên upgraded Enterprise engine

Luồng ở upgraded storage engine:

```mermaid
flowchart TD
    A["Incoming writes"] --> B["WAL"]
    B --> C["Snapshots"]
    C --> D["Gen0 files"]
    D --> E["L1 run sets / compaction"]
    E --> F["Compacted .pt files + indexes"]
    F --> G["Published checkpoint references"]
    G --> H["Queries read published data"]
```

Trong thiết kế mặc định được tài liệu Enterprise mô tả:

- Write được buffer trong WAL, flush thành snapshots, rồi hợp nhất thành Gen0 files.
- Upgraded engine sử dụng time-disjoint two-level compaction.
- Dữ liệu mới đi qua hot-tail L1 run set; nhiều L1 compaction jobs có thể chạy đồng thời trên vùng dữ liệu mới hoặc vùng ghi nhiều.
- Dưới tải cao, các L1 run set có thể tạm thời overlap theo time range; đây là trạng thái được thiết kế để query vẫn an toàn, sau đó compactor reconcile về L1 disjoint.

Đây là hành vi của upgraded Enterprise engine (mặc định cho cluster mới từ 3.11+), không phải mô tả chung cho mọi InfluxDB 3 Core. <sup>[4]</sup>

### 5.2. Legacy Parquet engine có layout khác

Enterprise cluster bắt đầu từ 3.10 trở về trước và chưa nâng cấp vẫn dùng layout compaction bốn tầng L1–L4. Compaction serialize trên một hot tail; các write ở leading edge có thể phải chờ. Khi nâng cấp storage engine, layout và các option compaction thay đổi; không bê nguyên tuning option Parquet sang upgraded engine.

Core dùng Parquet storage engine nhưng không có upgraded Enterprise compactor/Gen1 cleanup feature. Khi nói về Gen1, L1–L4 hoặc orphan sweep, luôn xác định rõ phiên bản sản phẩm và storage engine.

### 5.3. Compaction khác retention

| Cơ chế | Mục tiêu | Dữ liệu còn lại |
| --- | --- | --- |
| Compaction | Hợp nhất/tổ chức file, index và dữ liệu | Giữ các row còn hợp lệ |
| Retention | Xóa dữ liệu quá hạn theo chính sách thời gian | Row hết hạn bị loại khỏi kết quả; file có thể được xóa hoặc rewrite |
| Orphan cleanup | Xóa object không còn được checkpoint/metadata tham chiếu | Chỉ xóa file thực sự không còn được dùng |

Compaction không có nghĩa “xóa dữ liệu cũ”; retention không có nghĩa “xóa file mồ côi”; orphan cleanup không phải cách giảm retention period.

## 6. Orphaned file cleanup trên upgraded Enterprise engine

Orphaned file là object đã được ghi vào object storage nhưng không còn được bất kỳ checkpoint/metadata đã publish nào tham chiếu. Một tình huống có thể tạo orphan:

1. Compactor tạo file output mới.
2. Trước khi cập nhật/publish reference tới file, tiến trình bị crash, lease thay đổi hoặc job bị thay thế.
3. File output còn tồn tại trong object storage nhưng không thuộc một run set đang được công bố.

Orphan sweep tìm và thu hồi các object như vậy. Đây là cơ chế của **InfluxDB 3 Enterprise upgraded storage engine**, được tài liệu hóa từ nhánh 3.12; không áp dụng cho InfluxDB 3 Core hoặc cluster Enterprise vẫn chạy legacy Parquet engine. <sup>[5], [6]</sup>

### 6.1. Chỉ một số prefix file được xem xét

Cleanup pass chỉ xét object nằm dưới các prefix mà compactor ghi run-set data và index files. Các loại sau không phải candidate của orphan sweep:

- Ingest snapshots.
- Write-Ahead Log (WAL).
- Catalog.
- Import staging.
- Compactor lease.
- Checkpoints.

Mỗi loại có lifecycle và owner riêng. Không xóa các object này bằng cách giả định chúng là tệp rác.

### 6.2. Hai điều kiện để file trở thành candidate

Một object chỉ là candidate nếu đồng thời:

1. **Không còn reference:** không xuất hiện trong published checkpoint, delete queue, các table/shard đang có công việc in-flight hoặc đã commit nhưng chưa publish, và run-set ID được job compaction đang chờ giữ chỗ.
2. **Đã qua grace period:** thời điểm `last_modified` của object cũ hơn grace window của cleanup pass.

Grace period mặc định là **24 giờ**, giá trị nhỏ hơn **6 giờ** được nâng lên 6 giờ. Grace period là lớp bảo vệ bổ sung để hấp thụ clock skew và multipart upload còn hoàn tất; nó không thay thế kiểm tra reference. <sup>[5]</sup>

### 6.3. Chu kỳ chạy

| Tùy chọn | Mặc định | Ý nghĩa |
| --- | --- | --- |
| `--compactor-sweep-interval` | `7d` | Chu kỳ cleanup định kỳ; đặt `off` để tắt lịch |
| `--compactor-sweep-grace` | `24h` | Tuổi tối thiểu của object trước khi được xét |
| `--compactor-sweep-mode` | `armed` | Chế độ ghi nhận candidate hay đưa candidate vào delete queue |
| `--compactor-sweep-audit-retention` | `7d` | Thời gian giữ audit object của các pass đã hoàn tất |

Pass đầu tiên trên cluster 3.12 bắt đầu vài phút sau khi primary compactor khởi động nếu chưa có pass được ghi nhận; các pass tiếp theo chạy theo interval. Orphan cleanup chỉ chạy trên primary compactor. Khi restore đang diễn ra, cleanup bị tạm dừng; một pass đang chạy sẽ dừng ở ranh giới segment và tiếp tục theo lịch sau đó.

### 6.4. dry-run và armed

- `dry-run` chỉ ghi lại candidate vào audit trail; không đưa chúng vào delete queue.
- `armed` là chế độ thực thi: candidate được đưa vào delete queue và file đủ điều kiện sẽ bị xóa.
- `--compactor-sweep-interval off` tắt các pass định kỳ.

Với môi trường mới hoặc sau khi thay đổi object store/compaction, bắt đầu bằng `dry-run`, xem báo cáo candidate và đối chiếu với kỳ vọng. Chỉ bật `armed` khi đã hiểu phạm vi file và trạng thái cluster. <sup>[5]</sup>

### 6.5. Kiểm tra audit và tính toàn vẹn reference

Các lệnh debug sau làm việc trực tiếp với object storage, ở chế độ offline/read-only:

```bash
influxdb3 debug sweep list --cluster-id <CLUSTER_ID>
influxdb3 debug sweep report --cluster-id <CLUSTER_ID> --pass <PASS_NAME>
influxdb3 debug verify-references --cluster-id <CLUSTER_ID>
```

- `debug sweep list` liệt kê các cleanup pass đã ghi nhận.
- `debug sweep report` đọc audit trail của một pass; có thể dùng `--json` để xuất chi tiết.
- `debug verify-references` kiểm tra mọi object mà checkpoint mới nhất tham chiếu vẫn tồn tại; lệnh trả exit code khác 0 nếu phát hiện object bị thiếu.

Audit trả lời “đã xét/xóa những candidate nào”; verify-references trả lời “mọi object đang được tham chiếu có còn tồn tại không”. Hai kiểm tra bổ sung cho nhau. <sup>[5], [7]</sup>

## 7. Gen1 file cleanup trên legacy Parquet Enterprise

Trong legacy Parquet storage engine, compaction có thể đã hợp nhất dữ liệu Gen1 vào các generation sau nhưng vẫn để file Gen1 trong object storage. Các query đọc dữ liệu đã compacted; Gen1 file cũ vẫn tiêu tốn dung lượng cho tới khi được dọn bằng Gen1 cleanup.

Đây là cơ chế riêng cho Enterprise dùng legacy Parquet engine:

- Endpoint có từ **InfluxDB 3 Enterprise 3.9.0**.
- Cluster dùng upgraded storage engine không cần Gen1 cleanup.
- `--compaction-cleanup-wait` không tự dọn Gen1 file trong legacy engine.
- Restart node cũng không tự xóa các Gen1 file đã được compact.

### 7.1. Gọi endpoint Gen1 cleanup

Gửi POST tới từng ingest node:

```bash
curl --request POST \
  "http://INGEST_NODE_URL:8181/api/v3/configure/gen1_cleanup?min_age=24h" \
  --header "Authorization: Bearer AUTH_TOKEN"
```

Tham số:

| Tham số | Mặc định | Ý nghĩa |
| --- | --- | --- |
| `min_age` | `24h` | Bỏ qua snapshot được persist gần đây hơn khoảng này; đây không phải retention period |
| `batch_size` | `500` | Số snapshot tối đa xử lý trong một request |
| `concurrency` | `10` | Số thao tác xóa file đồng thời tối đa |

Endpoint trả `202 Accepted` với thông báo cleanup bắt đầu hoặc đang chạy. HTTP 202 chỉ xác nhận tác vụ đã được khởi chạy, **không xác nhận đã hoàn tất**. Theo dõi log kết thúc như `Gen1 cleanup finished` hoặc `Gen1 cleanup: no eligible files found`. Nếu còn backlog, đợi run hiện tại kết thúc rồi mới gửi request tiếp theo. <sup>[8]</sup>

### 7.2. Những file Gen1 được giữ lại

Cleanup chỉ xóa Gen1 files mà dữ liệu đã được compactor merge vào generation sau. Nó giữ:

- Gen1 file chưa được compaction.
- File thuộc snapshot mới nhất mà compactor đã xử lý và các snapshot mới hơn.
- Snapshot có tuổi nhỏ hơn `min_age`.

Nếu node mới chỉ có một snapshot, cleanup chưa xóa gì cho tới khi có snapshot tiếp theo và compactor đã xử lý nó. Không xóa thủ công Gen1 file hoặc snapshot trong object storage; cleanup cần snapshot metadata để xác định file nào thực sự an toàn.

### 7.3. Quan sát file và generation

Trên legacy Parquet Enterprise:

- `system.parquet_files` liệt kê Gen1 files mà node theo dõi, bao gồm file đã compact nhưng chưa bị cleanup.
- `system.compacted_data` liệt kê compacted data theo generation; query bảng này cần lọc `table_name`.

Ví dụ:

```sql
SELECT
  generation_level,
  COUNT(*) AS files,
  SUM(parquet_size_bytes) AS bytes,
  SUM(parquet_row_count) AS rows
FROM system.compacted_data
WHERE table_name = 'http_requests'
GROUP BY generation_level
ORDER BY generation_level;
```

Các system table trên phản ánh legacy Parquet engine. Không áp dụng query này để kiểm kê file `.pt` của upgraded storage engine.

## 8. cleanup-parquet sau khi nâng cấp storage engine

Sau khi Enterprise hoàn tất migration từ Parquet sang upgraded storage engine, các Parquet-era files đã được thay thế có thể vẫn còn trong object storage. Lệnh `influxdb3 manage cleanup-parquet` xóa các Parquet files mà migration đã supersede.

Đây là thao tác riêng:

- Có từ **InfluxDB 3 Enterprise 3.11.1+**.
- Bất kỳ node nào nhận lệnh; compactor node thực hiện cleanup.
- Xóa vĩnh viễn các Parquet files đã được migration thay thế.
- Không thể downgrade về Parquet sau khi cleanup hoàn tất.

Vì thao tác không thể đảo ngược, luôn preview trước:

```bash
influxdb3 manage cleanup-parquet \
  --host http://localhost:8181 \
  --token AUTH_TOKEN \
  --dry-run
```

Chỉ chạy cleanup thực sau khi xác minh migration đã hoàn tất, backup/restore plan đã sẵn sàng và danh sách file preview đúng kỳ vọng. Có thể dùng `--wait` để chờ tác vụ hoàn tất hoặc `--status-only` để xem trạng thái. Không thêm `--yes` vào quy trình tự động nếu chưa có bước review dry-run rõ ràng. <sup>[9]</sup>

## 9. Ba cơ chế cleanup không được dùng thay thế nhau

| Cơ chế | Storage engine | File được xử lý | Phiên bản/điều kiện |
| --- | --- | --- | --- |
| Orphaned file cleanup | Enterprise upgraded | Run-set data/index object không còn reference | Tự động từ 3.12; grace period và audit |
| Gen1 cleanup | Enterprise legacy Parquet | Gen1 Parquet file đã được merge vào generation sau | Endpoint từ 3.9.0+ |
| cleanup-parquet | Enterprise sau migration sang upgraded engine | Parquet-era files đã được .pt migration thay thế | CLI từ 3.11.1+; không thể downgrade sau khi xóa |

Các cơ chế này không phải chức năng chung cho Core. InfluxDB 3 Core luôn dùng Parquet engine và không bao gồm upgraded Enterprise orphan sweep, Gen1 cleanup endpoint hoặc lệnh cleanup-parquet sau migration.

### 9.1. Ví dụ chọn đúng cơ chế

- Cluster Enterprise 3.12 mới, upgraded engine: dùng orphan sweep; không gọi Gen1 cleanup.
- Cluster Enterprise 3.10 legacy Parquet: compaction có thể để lại Gen1 files; dùng Gen1 cleanup endpoint sau khi xác minh.
- Cluster Enterprise đã migrate Parquet sang .pt: chỉ xem xét cleanup-parquet nếu quyết định không cần khả năng downgrade nữa.
- InfluxDB 3 Core: quản lý object store, WAL, retention và backup theo tài liệu Core; không chạy lệnh cleanup dành riêng cho Enterprise.

## 10. An toàn object storage và những việc không nên làm

Object storage không chỉ chứa data files. Nó còn chứa WAL, snapshots, catalog, checkpoint, import staging, index và metadata điều phối. Một lệnh xóa theo prefix rộng hoặc xóa file theo tuổi có thể làm database không đọc được dữ liệu đang được tham chiếu.

Không thực hiện các thao tác sau:

- Xóa thủ công Parquet hoặc .pt chỉ vì file cũ hoặc tên file không quen thuộc.
- Xóa toàn bộ Gen1 directory khi compaction đã tạo generation mới.
- Xóa snapshot/WAL/checkpoint/catalog vì nghĩ compactor sẽ tạo lại.
- Dùng lifecycle policy của object store để xóa mọi object cũ hơn N ngày mà không loại trừ các prefix và metadata cần thiết.
- Coi HTTP 202 hoặc log “cleanup started” là bằng chứng mọi file đã được xóa an toàn.

Thay vào đó:

1. Xác định chính xác sản phẩm, phiên bản và storage engine đang chạy.
2. Dùng cơ chế cleanup chính thức dành cho engine đó.
3. Chạy dry-run/preview khi có hỗ trợ và review audit.
4. Xác minh checkpoint references sau cleanup hoặc migration.
5. Giữ backup riêng; object versioning/soft delete không thay thế backup định kỳ.

### 10.1. Backup trước khi thay đổi storage

InfluxDB 3 lưu nhiều Parquet file gần như immutable, nhưng compaction tạo file mới theo thời gian. Object-store versioning có thể giúp phục hồi một số file bị xóa nhầm, song không thay thế backup định kỳ sang bucket/account khác. Khi nhiều file bị ảnh hưởng, khôi phục từng object version rất khó quản lý.

Trước storage engine upgrade, downgrade hoặc cleanup-parquet:

- Backup catalog theo quy trình của đúng sản phẩm.
- Tạo backup dữ liệu tới object store tách biệt.
- Kiểm tra cấu trúc thư mục và thứ tự file khi copy.
- Thử restore trên môi trường staging.
- Không chạy cleanup trong lúc restore; orphan sweep tự pause khi restore đang diễn ra. <sup>[10]</sup>

## 11. Quy trình vận hành và kiểm tra

### 11.1. Xác định trạng thái engine

Trước khi chọn lệnh cleanup, xác minh:

- Sản phẩm là Core hay Enterprise.
- Phiên bản server trên các node.
- Enterprise cluster có chạy `--upgrade-pacha-tree` hay chưa.
- Cluster đang ở hybrid migration hay đã hoàn tất chuyển đổi.
- Các option compaction/cleanup nào có hiệu lực trên engine hiện tại.

Với Enterprise, `--upgrade-pacha-tree` là cờ migration hiện hành cho cluster cũ. `--use-pacha-tree` là tên cũ đã deprecated; không đưa option cũ vào cấu hình mới. New cluster từ 3.11+ mặc định dùng upgraded engine; cluster bắt đầu từ 3.10 trở về trước vẫn ở Parquet cho tới khi được migrate. <sup>[1], [2]</sup>

### 11.2. Quan sát dung lượng và compaction

Theo dõi ít nhất:

- Tổng dung lượng object storage theo prefix/file type.
- Số lượng và kích thước Parquet hoặc .pt files.
- Số Gen1 file còn lại trên legacy Parquet engine.
- Compaction backlog, thời gian chạy, số job retry và lỗi.
- Tốc độ tăng WAL/snapshot và dung lượng cache.
- Số candidate orphan, số file được xóa và audit pass gần nhất.
- Kết quả verify-references sau incident hoặc migration.

Không đánh giá hiệu quả chỉ bằng tổng dung lượng. Compaction có thể tạm thời cần thêm dung lượng vì output mới được ghi trước khi file cũ đủ điều kiện xóa; sau cleanup dung lượng mới giảm.

### 11.3. Quy trình dry-run trước orphan sweep

1. Xác minh cluster dùng upgraded Enterprise engine và primary compactor đang hoạt động.
2. Đặt `--compactor-sweep-mode dry-run` trong cấu hình triển khai.
3. Chờ pass chạy và đọc `influxdb3 debug sweep report`.
4. Kiểm tra candidate nằm trong prefix run-set/index, đã qua grace period và không phải WAL/snapshot/catalog/checkpoint.
5. Chỉ chuyển sang `armed` sau khi review audit và có backup phù hợp.
6. Sau cleanup, chạy `influxdb3 debug verify-references` để kiểm tra các object còn được checkpoint tham chiếu.

Đối với Gen1 cleanup hoặc cleanup-parquet, dùng đúng quy trình riêng trong tài liệu tương ứng; không dùng orphan sweep như một lệnh xóa chung.

## 12. Bài tập tự kiểm tra có đáp án

**Câu 1.** InfluxDB 3 Core có thể bật upgraded .pt storage engine không?  
**Đáp án:** Không. Core luôn dùng Parquet storage engine; upgraded engine là tính năng của Enterprise.

**Câu 2.** Cluster Enterprise tạo mới trên 3.11+ dùng engine nào mặc định?  
**Đáp án:** Upgraded storage engine. Cluster cũ bắt đầu từ 3.10 hoặc trước đó vẫn ở Parquet cho tới khi chạy migration.

**Câu 3.** Column family giúp giảm I/O như thế nào?  
**Đáp án:** Các field liên quan được lưu cùng family; query chỉ đọc family cần thiết và bỏ qua block của family không tham chiếu.

**Câu 4.** Ba ví dụ type-specific encoding của .pt là gì?  
**Đáp án:** Delta-delta RLE cho timestamp, Gorilla encoding cho float và dictionary encoding cho string cardinality thấp.

**Câu 5.** Orphan sweep có xóa WAL, snapshots hoặc catalog không?  
**Đáp án:** Không. Nó chỉ xét run-set data/index object theo prefix compactor quản lý; WAL, snapshots, catalog, import staging, lease và checkpoints không phải candidate.

**Câu 6.** Điều kiện nào để object trở thành orphan cleanup candidate?  
**Đáp án:** Không còn reference trong checkpoint/queue/in-flight work/run-set reservation và đã cũ hơn grace period.

**Câu 7.** Orphan sweep mặc định chạy theo chu kỳ nào trên Enterprise upgraded engine?  
**Đáp án:** Mỗi 7 ngày; grace period mặc định 24 giờ, tối thiểu 6 giờ.

**Câu 8.** Gen1 cleanup khác orphan sweep ở điểm nào?  
**Đáp án:** Gen1 cleanup xóa Gen1 Parquet files đã được compaction merge trên legacy Enterprise engine; orphan sweep xóa run-set/index files không còn reference trên upgraded Enterprise engine.

**Câu 9.** Vì sao cleanup-parquet có rủi ro khác orphan sweep?  
**Đáp án:** Nó xóa vĩnh viễn Parquet-era files đã được migration thay thế; sau đó không thể downgrade về Parquet.

**Câu 10.** HTTP 202 từ Gen1 cleanup có nghĩa tác vụ đã hoàn tất không?  
**Đáp án:** Không. Nó chỉ xác nhận tác vụ bắt đầu; cần theo dõi log hoàn tất.

## 13. Checklist trước khi xóa hoặc thu hồi file

- [ ] Xác minh Core/Enterprise, version và storage engine thực tế.
- [ ] Phân biệt Parquet legacy với upgraded .pt.
- [ ] Không giả định Core có các lệnh cleanup của Enterprise.
- [ ] Chỉ dùng Gen1 cleanup cho legacy Parquet Enterprise đủ phiên bản.
- [ ] Chỉ dùng orphan sweep cho upgraded Enterprise engine.
- [ ] Kiểm tra candidate có unreferenced và đã qua grace period.
- [ ] Review audit từ dry-run trước khi bật armed.
- [ ] Không xóa thủ công WAL, snapshots, catalog, checkpoints hoặc file chỉ vì tuổi.
- [ ] Với cleanup-parquet, hiểu đây là thao tác irreversible và mất khả năng downgrade.
- [ ] Có backup tách biệt và đã kiểm tra khả năng restore.
- [ ] Theo dõi tác vụ tới trạng thái hoàn tất; không coi HTTP 202 là thành công cuối.
- [ ] Chạy verify-references sau cleanup/migration khi phù hợp.

### Tài liệu tham khảo chính thức

1. [InfluxDB 3 Enterprise — Storage engine](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/storage-engine/): upgraded .pt, column families, type-specific compression, migration từ Parquet.
2. [InfluxDB 3 Enterprise — Release notes](https://docs.influxdata.com/influxdb3/enterprise/release-notes/): mốc 3.11+ cho upgraded engine mặc định và các thay đổi theo phiên bản.
3. [InfluxDB 3 Core — Data durability and internals](https://docs.influxdata.com/influxdb3/core/reference/internals/durability/): write buffer, WAL, queryable buffer, Parquet persistence và cache.
4. [InfluxDB 3 Enterprise — Upgraded storage engine compaction](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/durability/): Gen0, L1 run sets và khác biệt với legacy L1–L4.
5. [InfluxDB 3 Enterprise — Orphaned file cleanup](https://docs.influxdata.com/influxdb3/enterprise/admin/orphaned-file-cleanup/): phạm vi candidate, grace period, interval, dry-run, restore pause và audit.
6. [InfluxDB 3 Enterprise — Upgrade guide](https://docs.influxdata.com/influxdb3/enterprise/admin/upgrade/): mốc phiên bản và orphan cleanup trên upgraded engine.
7. [InfluxDB 3 Enterprise — debug verify-references](https://docs.influxdata.com/influxdb3/enterprise/reference/cli/influxdb3/debug/verify-references/): kiểm tra object được checkpoint tham chiếu.
8. [InfluxDB 3 Enterprise — Gen1 file cleanup](https://docs.influxdata.com/influxdb3/enterprise/admin/gen1-file-cleanup/): cleanup Gen1 Parquet files trên legacy engine.
9. [InfluxDB 3 Enterprise — manage cleanup-parquet](https://docs.influxdata.com/influxdb3/enterprise/reference/cli/influxdb3/manage/cleanup-parquet/): xóa Parquet-era files sau migration, dry-run và hậu quả downgrade.
10. [InfluxDB 3 Core — Backup and restore](https://docs.influxdata.com/influxdb3/core/admin/backup-restore/): object versioning, backup riêng và khôi phục dữ liệu.

**Ghi nhớ:** Lưu trữ cột và nén giúp giảm I/O/dung lượng; compaction tổ chức lại file; cleanup chỉ thu hồi file được xác định an toàn. Core luôn dùng Parquet. Upgraded .pt, column families và orphan sweep là phạm vi Enterprise; Gen1 cleanup dành cho legacy Parquet, còn cleanup-parquet sau migration là thao tác irreversible. Luôn xác minh engine, review dry-run/audit và bảo vệ các object đang được checkpoint tham chiếu.
