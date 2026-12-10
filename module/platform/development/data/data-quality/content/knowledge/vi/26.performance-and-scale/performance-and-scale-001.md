# Ước lượng chi phí đọc, tính toán và lưu kết quả kiểm tra

Một pipeline dữ liệu xử lý **100 triệu sự kiện mỗi ngày**. Nhóm chất lượng viết 12 câu truy vấn kiểm tra riêng biệt, mỗi câu đọc lại gần như cùng một tập cột. Cụm xử lý báo “job SUCCESS” nhưng chi phí quét, CPU và shuffle tăng đều theo số lượng quy tắc. Đội vận hành đề xuất lấy mẫu 1% để tiết kiệm 99% tài nguyên; đội tài chính phản đối vì chỉ cần một sự kiện bị ghi tiền hai lần là kết quả quyết toán có thể sai.

Cả hai lo ngại đều hợp lý, nhưng chúng nói về **những lớp chi phí và rủi ro khác nhau**. Muốn tối ưu an toàn, ta cần ước lượng **đọc dữ liệu bao nhiêu**, **mỗi phép kiểm dùng CPU/memory/network bao nhiêu**, **bằng chứng nào cần lưu lại** và **phần nào được phép lấy mẫu hoặc xấp xỉ**. Đặc biệt, phải tách **chi phí chạy phép kiểm** khỏi **quyết định được dùng dữ liệu hay không**.

Bài **“Ước lượng chi phí đọc, tính toán và lưu kết quả kiểm tra”** thuộc chương **Hiệu năng và quy mô** của mô-đun **DATA_QUALITY**. Theo định hướng mô-đun, chất lượng phải bao quát **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** bằng profiling, quy tắc/chỉ số, phát hiện bất thường, xử lý quarantine, giám sát pipeline và SQL/Java — không chỉ kiểm định dạng. Bài này chuyển các kiểm tra đó thành **mô hình ngân sách tài nguyên có giả định, phép đo, giới hạn tin cậy và phương án tối ưu bảo vệ chất lượng**.

> **Thông điệp cốt lõi:** “Đọc ít byte hơn” không tự động đồng nghĩa “job rẻ hơn”, và “job rẻ hơn” không đồng nghĩa “kiểm soát đầy đủ”. Thiết kế tốt đo riêng **I/O, CPU, memory/shuffle, network, persistence, retry, độ trễ và rủi ro phát hiện**, rồi quyết định phép kiểm nào cần **exact, full-population, fail-closed**, phép nào có thể **incremental, pushdown hoặc approximate**.

Mọi mức giá, thời gian, hệ số nén và tỷ lệ lỗi trong bài là **giá trị giả định phục vụ thực hành**, không phải bảng giá hiện tại của nhà cung cấp đám mây hoặc cam kết hiệu năng của một database cụ thể.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Tính **raw/logical bytes, compressed bytes, projected bytes, physical bytes read** và phân biệt chúng với billed bytes.
2. Lập mô hình chi phí cho **full scan, filter pushdown, column projection, partition pruning, incremental checks và fused scans**.
3. Ước lượng CPU cho parse/validation, hash, regex, UDF, reference join, aggregate và window.
4. Nhận biết chi phí **cardinality, shuffle, hash state, skew, spilling, replication, checkpoint và network egress**.
5. Tính ngân sách lưu **metric rollups, failed-row evidence, quarantine payload, profile sketches, audit, raw snapshot và kết quả trung gian** theo retention.
6. Phân biệt **exact uniqueness/key reconciliation** với ước lượng distinct như HyperLogLog, và giới hạn của sampling.
7. Xây **workload cost model** có đơn vị và giả định rõ; làm sensitivity analysis theo compression, số rules và tần suất chạy.
8. Dùng **PostgreSQL 15+** phân tích `EXPLAIN (ANALYZE, BUFFERS)` và viết phép kiểm gộp/reconciliation trên fixture nhỏ.
9. Dùng **Java 17+** tính chi phí theo `BigDecimal`, kiểm đơn vị/tỷ lệ và tự xác nhận ví dụ mẫu.
10. Chọn kiến trúc tiết kiệm **mà không bỏ sót hard gates**, có báo cáo latency/cost/coverage và kế hoạch hiệu chỉnh bằng đo thực tế.

## 2. Bản đồ chi phí của một lần chạy Data Quality

Một lần kiểm có thể đi qua:

```text
SOURCE OBJECT / TABLE / EVENT LOG
  │
  ├── Discover source snapshots + verified manifest
  ├── Read metadata and selected partitions/columns
  ▼
I/O + DECODE
  read bytes ── decompress ── parse ── normalize
  │
  ├── Row-local rules: null, domain, type, arithmetic
  │
  ├── Grouped rules: uniqueness, frequency, coverage
  │       └── hash state / sort / shuffle / spill
  │
  ├── Cross-dataset rules: reference and fact parity
  │       └── index lookup / broadcast / join / shuffle
  │
  ├── Time-dependent rules: watermark, windows, SCD
  │       └── retained state / historical versions
  ▼
QUALITY DECISIONS + METRICS
  │
  ├── Persist metric/reason counts, lineage, hashes
  ├── Persist quarantine and restricted error evidence
  ├── Publish pass/block/unknown with audit
  └── Alerts, exports, retries, restatements
```

Ta chia chi phí thành:

\[
C_{\mathrm{total}} =
C_{\mathrm{read}}+
C_{\mathrm{compute}}+
C_{\mathrm{network}}+
C_{\mathrm{state/storage}}+
C_{\mathrm{orchestration}}+
C_{\mathrm{failure/retry}}+
C_{\mathrm{operations}}.
\]

Đây là **sơ đồ phân loại**, không nhất thiết các khoản tiền **cộng độc lập**: chẳng hạn một dịch vụ query có thể **đã gộp phí CPU vào phí bytes scanned**. Không được cộng thêm một dòng phí compute nếu bảng giá thực đã bao gồm nó.

### 2.1. Phân biệt chi phí tiền và chi phí tài nguyên

| Tài nguyên | Đại lượng cần đo | Nguyên nhân tăng |
|---|---|---|
| **Read I/O** | GB/TB physical read, request count, read latency | Quét nhiều lần, thiếu pruning, file nhỏ |
| **Decode/CPU** | CPU seconds, rows/second, cycles/event | JSON parse, regex, UDF, normalization |
| **Shuffle/network** | Bytes sent/received, partitions, skew | Exact distinct, join/group by business key |
| **Memory** | Peak working set, spill bytes, GC | Hash table distinct, sort, stateful window |
| **Write I/O** | Metric/evidence/fact bytes, write requests | Lưu chi tiết mọi rule cho mọi event |
| **Retention/storage** | GB-days/GB-month, replica/index overhead | Raw snapshot, quarantine, audit lịch sử |
| **Latency** | p50/p95/p99, freshness deadline | Scan liên tiếp, skew, checkpoint và retries |
| **Reliability** | Retry count, restart cost, incomplete windows | Job thất bại, missing measurement |
| **Quality risk** | Missed hard errors, false negatives | Sampling/approximation không được kiểm soát |

**Đừng lấy mỗi `SQL execution time` làm toàn bộ chi phí.** Một truy vấn chạy nhanh nhờ cache vẫn có chi phí lưu cache và dữ liệu; một job có bytes billed thấp vẫn có thể tiêu thụ CPU rất lớn do regex/UDF.

## 3. Bộ biến và đơn vị dùng trong mô hình

| Ký hiệu | Ý nghĩa | Đơn vị |
|---|---|---|
| \(N\) | Business events duy nhất cần kiểm trong kỳ | events |
| \(w\) | Kích thước bản ghi raw/logical trung bình | byte/event |
| \(c\) | Tỷ lệ nén: compressed/raw | Không đơn vị, \(0<c\le1\) trong ví dụ |
| \(p\) | Tỷ phần compressed bytes của các cột cần đọc | Không đơn vị, \(0<p\le1\) |
| \(a\) | Hệ số read amplification trên projected compressed bytes | Không đơn vị, \(a\ge1\) theo mô hình |
| \(K\) | Số phép kiểm phải quét lại cùng population nếu độc lập | scans |
| \(f\) | Số lần scan sau khi gộp/phân nhóm rule | scans |
| \(q\) | Tỷ lệ unique events vào quarantine | events/events |
| \(D\) | Số ngày giữ dữ liệu/kết quả | days |
| \(R\) | Số rule cần lưu aggregate metric | rules |
| \(P\) | Số partition/window được đo mỗi ngày | partitions/day |
| \(e\) | Bytes ước lượng cho một aggregate metric record | bytes/record |
| \(t\) | CPU time đo được cho một event trên nhóm rules | CPU second/event |
| \(H\) | Số active CPU cores song song | cores |
| \(\eta\) | Hiệu suất song song thực nghiệm | Không đơn vị, \(0<\eta\le1\) |
| \(r\) | Hệ số lưu thêm do replica/index/metadata tùy lớp | Không đơn vị |
| \(u_s\) | Giá giả định cho mỗi TB đọc/billed | USD/TB |
| \(u_w\) | Giá giả định mỗi worker-hour | USD/worker-hour |

**Quy ước:** 1 GB trong ví dụ số học = \(10^9\) bytes, 1 TB = \(10^{12}\) bytes = 1.000 GB. 1 GiB = \(2^{30}\) bytes, 1 MiB = \(2^{20}\) bytes. Không tráo GB và GiB hoặc bytes logical và bytes compressed khi tính giá.

### 3.1. Không trộn các “số dòng”

Một lô có thể có:

```text
delivery_attempts       = 100,020,000
unique_source_events    = 100,000,000
assessed_unique         = 100,000,000
accepted_unique         =  99,800,000
quarantined_unique      =     200,000
published_fact_events   =  99,800,000
```

Ở đây 20.000 delivery attempts là retry cùng identity; **không** phải 20.000 business events mới. Kích thước raw landing có thể chứa attempts, còn mô hình size của curated unique snapshot dùng \(N=100\,000\,000\). Trước khi ước lượng, phải ghi rõ **đang tính bytes của landing attempts hay snapshot unique đã dedup**.

## 4. Workload tham chiếu: 100 triệu sự kiện/ngày

Giả sử một bản snapshot dữ liệu đã dedup có:

```text
unique events per day                  100,000,000
average logical event size             480 B
compressed-to-logical size ratio        0.25
compressed column bytes required        35%
read amplification factor               1.20
independent row-local rule scans        12
optimized fused full scans             1
time partitions per day                24 hourly
quality metric rules retained          20
metric retention                        30 days
quarantined unique share                0.2%
quarantine retained                     30 days
raw snapshot retained                   30 days
```

Tỷ lệ nén, phần cột và read amplification đều là **giả định cần đo trên file format/object layout/engine thật**. Tỷ lệ 35% **không** có nghĩa đọc đúng 35% số dòng; nó mô tả phần **compressed column bytes** khi engine đọc các cột được chọn. Không áp dụng trực tiếp cho JSON lines nén cả file theo cách không hỗ trợ column pruning.

### 4.1. Kết quả tổng quan cần tự tính

| Đại lượng | Giá trị tính từ giả định |
|---|---:|
| Raw logical mỗi ngày | **48 GB** |
| Toàn bộ snapshot sau nén | **12 GB** |
| Các cột được chọn sau nén | **4,20 GB** |
| Physical read cho một full scan (ước lượng) | **5,04 GB** |
| 12 full scans tách riêng | **60,48 GB** |
| Gộp thành một scan | **5,04 GB** |
| Giảm bytes đọc | **55,44 GB / 91,67%** |
| Read một trong 24 hourly partitions | **0,21 GB** |
| 200.000 quarantine events/ngày ở 0,2% | **96 MB logical/ngày** |
| Quarantine compressed ước lượng | **24 MB/ngày** |
| 30 ngày raw snapshots sau nén | **360 GB** |
| 30 ngày quarantine sau nén | **0,72 GB** |
| 20 rules × 24 partitions × 30 ngày | **14.400 metric records** |
| Metric 1 KiB/record trước phụ phí | **14.745.600 bytes ≈14,06 MiB** |

Các con số chưa bao gồm **write amplification, index/replica, state, log, metadata, retries, archive/version, request pricing và network egress**.

## 5. Tính lượng dữ liệu logical và compressed

Với \(N=100\,000\,000\), \(w=480\) bytes:

\[
B_{\mathrm{logical}} = N\times w
=48\,000\,000\,000\text{ bytes}=48\text{ GB}.
\]

Với hệ số nén \(c=0.25\):

\[
B_{\mathrm{compressed}} =
B_{\mathrm{logical}}\times c
=48\times0.25=12\text{ GB}.
\]

Điều quan trọng là **480 B/event** phải đo từ đúng population/serialization. Nếu raw JSON chứa field names, còn Parquet đã nén dictionary và chỉ có một số cột, hai đại lượng không cùng ý nghĩa.

### 5.1. Cách đo kích thước trung bình đáng tin

Không chỉ chọn 10 events có kích thước gần nhau. Hãy profiling:

- p50/p95/p99 payload bytes theo source, tenant, schema version;
- file format, codec, row group, compression settings;
- tỷ lệ null, cardinality field, độ dài text/array/JSON;
- skew giữa partitions giờ cao điểm/thấp điểm;
- nguồn thường xuyên gửi attachments hoặc nested records;
- bytes của metadata, dictionary/index và deleted rows.

**Average row size** có ích cho tổng dung lượng, nhưng p99 payload có thể gây **OOM hoặc skew** ở workers khi một vài records rất lớn.

### 5.2. Compressed bytes không luôn bằng billed bytes

Ở một số hệ thống, phí query dựa trên **logical bytes scanned**, ở hệ khác dựa trên **physical bytes processed**, slot-time hoặc worker-hours. Kết quả \(12\text{ GB}\) chỉ là file size ước lượng, không tự xác định hóa đơn.

**Mọi công thức tiền tệ tiếp theo sử dụng một biểu giá giả định rõ ràng**, không thay bảng giá thật.

## 6. Column projection và read amplification

Giả sử các rule đang kiểm chỉ cần những cột tương đương **35% compressed bytes** của snapshot:

\[
B_{\mathrm{projection}} =
12\text{ GB}\times0.35=4.2\text{ GB}.
\]

Nếu vì row group, page metadata, object range requests và các yếu tố engine phải đọc thêm \(a=1.2\) lần:

\[
B_{\mathrm{physical\ read}}=
4.2\times1.2=\boxed{5.04\text{ GB}}.
\]

**Đây là một mô hình ước lượng, không phải công thức áp cho mọi storage engine.** Nhiều engine báo những con số khác nhau:

- compressed file bytes on disk;
- physical bytes thực đọc từ storage;
- logical bytes decompressed;
- bytes billed;
- memory traffic sau decode.

Không cộng các số đó như bốn lần chi phí nếu chúng phản ánh cùng một luồng dữ liệu ở các tầng.

### 6.1. Rule cục bộ cần cột gì?

| Quy tắc | Cột cần đọc tối thiểu | Khả năng tối ưu |
|---|---|---|
| `event_id IS NOT NULL` | event_id | Projection, vectorized filter |
| `amount_minor > 0` | event_type, amount_minor | Predicate/domain logic, vectorization |
| `currency IN (...)` | currency | Dictionary encoding, column scan |
| `event_at within window` | event_at, window key | Partition pruning, metadata stats |
| `merchant_id effective` | merchant_id, event_at + reference | Lookup/broadcast/hash join |
| `exact distinct event_id` | tenant, source, event_id | Hash aggregate/sort/shuffle |
| `source completeness` | verified manifest + unique source keys | Manifest-independent denominator |
| `accepted→fact parity` | event key, value/currency, revision | Two-sided compare; may shuffle |
| `freshness` | source schedule and commit/event timestamps | Metadata/checkpoint may suffice |
| `distribution drift` | category/group fields + baseline version | Grouped aggregation, sketch |

**Không mặc định tất cả 12 quy tắc đọc chung 35% columns.** Nếu rule có tập cột khác nhau, phải tính **union of required columns** khi gộp scans. Gộp 12 query mà làm tỷ phần cột tăng từ 35% lên 80% vẫn có thể tiết kiệm nhưng mức giảm **khác 91,67%**.

### 6.2. Biểu thức tối ưu cho nhiều scans

Nếu mỗi rule \(i\) đọc tỷ phần cột \(p_i\), tổng gần đúng:

\[
B_{\mathrm{separate}} \approx
B_{\mathrm{compressed}}\,
a\sum_{i=1}^K p_i.
\]

Nếu gộp các rules theo từng cohort và union of columns có tỷ phần \(p_{\cup}\):

\[
B_{\mathrm{fused}} \approx
B_{\mathrm{compressed}}\,a\,p_{\cup}.
\]

Với ví dụ **mọi scan có cùng** \(p_i=p_{\cup}=0.35\), được tính \(K\times5.04\). Nếu \(p_{\cup}\) khác, phải đo lại; không tự áp hệ số \(1/K\) cho mọi job.

## 7. Chi phí của nhiều phép kiểm độc lập

Với **12 scans**, mỗi scan đọc 5,04 GB:

\[
B_{\mathrm{naive}}=12\times5.04=60.48\text{ GB}.
\]

Nếu có thể **fuse row-local rules** trong **một lần đọc**:

\[
B_{\mathrm{fused}}=1\times5.04=5.04\text{ GB}.
\]

Lượng dữ liệu đọc giảm:

\[
60.48-5.04=55.44\text{ GB}.
\]

Tỷ lệ giảm:

\[
1-\frac{5.04}{60.48}
=1-\frac{1}{12}
=91.6667\%.
\]

**Không suy runtime cũng giảm 91,67%.** CPU của 12 predicate vẫn phải thực thi, join/shuffle vẫn tồn tại, và query gộp có thể làm memory peak hoặc contention cao hơn.

### 7.1. Những rules phù hợp gộp

Các checks **cùng event grain/snapshot/as-of**:

```sql
SELECT
    COUNT(*) AS raw_rows,
    COUNT(*) FILTER (
      WHERE event_id IS NULL
    ) AS null_event_id,
    COUNT(*) FILTER (
      WHERE amount_minor<=0
    ) AS invalid_sale_amount,
    COUNT(*) FILTER (
      WHERE currency_code NOT IN ('VND','USD')
    ) AS unsupported_currency,
    COUNT(*) FILTER (
      WHERE event_at < :window_start
         OR event_at >= :window_end
    ) AS invalid_event_time
FROM raw_unique_snapshot
WHERE batch_id=:batch_id;
```

Đây là **pseudo-SQL cho ý tưởng**: `:window_start` là tham số do ứng dụng cấp. Trong phần PostgreSQL fixture, câu truy vấn sẽ dùng tên bảng thật và timestamp cụ thể.

### 7.2. Gộp rules cũng có giới hạn

Không ép mọi phép kiểm vào một query khổng lồ:

- Exact uniqueness cần group/shuffle theo key.
- Effective-dated reference checks cần join, có thể broadcast/partition.
- Source completeness cần một **source manifest độc lập**.
- Accepted→published parity đọc **hai tập dữ liệu khác nhau**.
- Distribution drift cần baseline cùng version và cohort.
- Error sampling/ML inference có thể chiếm CPU/GPU vượt logic vectorized.
- Tách **security/settlement hard gate** khỏi SLA sampling để giữ correctness.
- Một query duy nhất có thể tạo **spills, DAG quá lớn hoặc failure blast radius**.

Ưu tiên **fuse tương thích**, rồi benchmark. Thiết kế tốt là ít scan **và** vẫn rõ được từng metric, denominator, rule version và reason.

## 8. Partition pruning và incremental scan

Dữ liệu 100 triệu events chia đều **24 hourly partitions** (chỉ là giả định; thực tế volume có thể skew). Mỗi partition tương đương:

\[
100\,000\,000/24 \approx
4\,166\,667\text{ events}.
\]

Chi phí đọc một partition:

\[
5.04/24 =0.21\text{ GB}.
\]

Nếu monitor chỉ cần **giờ vừa chốt**, thay vì quét lại cả ngày, read I/O giả định giảm **24 lần**: từ 5,04 GB xuống 0,21 GB mỗi lần chạy.

### 8.1. So sánh lịch chạy mỗi giờ

Hai thiết kế:

**Thiết kế A:** Mỗi giờ quét lại toàn bộ 24 giờ trước đó, 24 lần/ngày:

\[
24\times5.04=120.96\text{ GB/day}.
\]

**Thiết kế B:** Mỗi giờ quét một partition giờ mới và giữ aggregate/state cần thiết:

\[
24\times0.21=5.04\text{ GB/day}.
\]

Tiềm năng giảm đọc **24 lần**, **chỉ khi** các phép kiểm có thể cập nhật gia tăng mà không phải đọc lại lịch sử. Nếu cần exact uniqueness toàn bộ 30 ngày, phải có **state/key index** hoặc kiểm chéo lịch sử; không được kết luận scan giờ mới là đủ.

### 8.2. Khi nào incremental sai?

- Source sửa dữ liệu quá khứ bằng CDC/upsert.
- Late arrivals đi vào partition đã chốt.
- Reference snapshot có effective-dated correction.
- Rule version đổi, cần re-evaluate toàn population.
- Unique business ID có thể trùng **giữa các ngày**, không chỉ trong ngày.
- Global distribution/quantile cần đủ lịch sử hoặc mergeable state.
- Consumer yêu cầu restatement của các windows cũ.

Incremental phải có **change log**, **impacted-partition tracker**, **watermark/finality** và **revalidation policy**. “Không quét lại” chỉ an toàn khi chứng minh **không có dependency làm kết quả cũ thay đổi**.

### 8.3. File pruning không tự đến từ `WHERE date=...`

PostgreSQL declarative partition pruning phụ thuộc **bảng đã partition đúng** và predicate phù hợp. Object storage có thể dùng partition folders, row-group stats, manifests hoặc query engine pruning. Một cột `part_id` trong bảng heap thường **chỉ là cột lọc**, chưa tự là partition pruning. Phải kiểm thực tế bằng explain/profile metrics.

## 9. Read amplification, file nhỏ và tác động metadata

Giả sử mỗi giờ có một file lớn, engine có thể đọc range và vectorize hiệu quả. Nếu mỗi giờ có **50.000 file rất nhỏ**:

- List/open file requests tăng.
- Metadata và scheduling overhead tăng.
- Nhiều object range requests không hiệu quả.
- Compressed page blocks không khớp predicate.
- Coordinator chịu tải lớn, worker time dùng để mở file.
- Dữ liệu quá phân mảnh khiến cache và compaction khó.

Tối ưu thường gồm **compaction**, file sizing, row-group sizing, partition design và retention, nhưng **không được thay đổi raw evidence immutable** mà không có lineage/version. Tạo **bản compacted derivative** có hash/manifest và giữ source snapshot đủ để RCA/replay.

### 9.1. Đổi file size cũng đổi chi phí ghi

Compaction tiết kiệm read requests về sau nhưng phải trả:

\[
C_{\mathrm{compaction}}
=
C_{\mathrm{read\ original}}+
C_{\mathrm{write\ compacted}}+
C_{\mathrm{temporary\ storage}}.
\]

Nếu dữ liệu chỉ được đọc một lần, compaction có thể không hoàn vốn. Nếu cùng file được đọc 100 lần, có thể có lợi. Tính **break-even point** từ số lần đọc dự kiến, không tối ưu theo cảm giác.

## 10. CPU cho kiểm tra từng sự kiện

Nếu mỗi event cần tổng \(t=2.5\) microseconds CPU cho một nhóm vectorized checks, với 100 triệu events:

\[
100\,000\,000\times
2.5\mu s
=250\text{ CPU-seconds}.
\]

Với 8 CPU cores thực sự hoạt động và hiệu suất song song đo được \(\eta=0.6\):

\[
T_{\mathrm{compute\ idealized}}
\approx\frac{250}{8\times0.6}
=52.08\text{ seconds}.
\]

**Đây là ước lượng phần CPU đang xử lý predicate**, không phải runtime toàn job. Các phép join, network shuffle, queueing, I/O, commit và GC có thể làm runtime dài hơn nhiều.

### 10.1. Khi tăng số rule

Nếu mỗi rule độc lập có cost \(t_i\), tổng CPU gần:

\[
T_{\mathrm{CPU}} \approx
N\sum_i t_i+
T_{\mathrm{hash}}+
T_{\mathrm{join}}+
T_{\mathrm{aggregation}}+
T_{\mathrm{serialize}}.
\]

Gộp scans chủ yếu giảm **đọc/decode lặp lại**; CPU rule evaluation không tự biến mất. Nếu nhiều rules dùng lại một phép parse hoặc normalize, có thể **cache intermediate biểu thức**, song phải bảo đảm cùng semantic version và null handling.

### 10.2. CPU-heavy checks thường gặp

| Loại rule | Nguy cơ tài nguyên |
|---|---|
| Simple null/range checks | Thường rẻ, vectorize dễ |
| Large regex/UDF/JSONPath | CPU và allocation tăng, cache misses |
| Locale-sensitive parsing | Nhiều nhánh, lỗi/exception, phụ thuộc locale |
| Hash/checksum/fingerprint | CPU tăng theo bytes và payload size |
| Exact distinct/group by | Hash state, sort, shuffle/spill |
| Reference temporal join | Lookup, skew, effective-date matches |
| Statistical drift per segment | Nhiều groups, baseline state/quantiles |
| Embedding/ML anomaly inference | CPU/GPU và model load, batching |
| Reconciliation across datasets | Join hai nguồn, network/storage |
| Window freshness/late events | Stateful operation, watermark/state expiry |

**Dữ liệu lỗi không nhất thiết rẻ hơn dữ liệu đúng.** Một parser dùng exception cho từng row sai có thể chậm đáng kể nếu lỗi tăng đột biến.

## 11. Chi phí hash, distinct, join và shuffle

Exact uniqueness thường được viết:

```sql
SELECT tenant_id, source_system, event_id,
       COUNT(*) AS multiplicity
FROM raw_events
GROUP BY tenant_id, source_system, event_id
HAVING COUNT(*)>1;
```

Ở phạm vi 100 triệu keys, một hash aggregate **không chỉ giữ 16 byte business key**. Còn hash-table entry, pointers, flags, allocator, GC, load factor, state và skew.

Ví dụ ước lượng thô:

```text
unique keys                         100,000,000
key bytes in encoded representation          16
hash entry + metadata overhead               48
assumed working set per key                  64 bytes
approximate aggregate hash state          6.4 GB
```

\[
100\,000\,000\times64
=6.4\text{ GB}.
\]

**6,4 GB là giả định minh họa**, không phải thông số memory của PostgreSQL/Java/Spark. Có hệ thống giữ encoded key 24B, có hệ thống thêm nhiều metadata hoặc spill trước khi đạt mức này. Memory cost thực cần đo theo hash table load, number of distinct keys và runtime overhead.

### 11.1. Hash partitioning

Nếu có 8 workers phân key đều, working set trung bình trước overhead:

\[
6.4/8=0.8\text{ GB/worker}.
\]

Nhưng nếu một tenant/key làm lệch phân bố, worker nóng có thể giữ nhiều hơn mức trung bình. Thêm:

- network serialization;
- shuffle write/read buffer;
- hash/sort spill;
- temporary disk;
- retransmission;
- retry khi một worker thất bại.

Một hệ thống có memory cap 1 GB/worker có thể spill ngay cả khi trung bình lý thuyết là 0,8 GB, vì chưa tính runtime và buffers.

### 11.2. Shuffle volume

Nếu phải gửi mỗi event key qua mạng để group, kích thước truyền không chỉ là 16B. Giả sử **32B serialized record** sau metadata:

\[
100\,000\,000\times32
=3.2\text{ GB}
\]

trước replication, compression, header, retries và rebalance. Có thể giảm bằng **partial aggregation/combiner** khi tính toán cho phép; với near-unique keys, combiner không giảm được nhiều vì hầu như không có duplicates.

### 11.3. Reference join: broadcast hay shuffle?

Một reference table nhỏ và ổn định có thể **broadcast** đến workers; chi phí ~`reference_size×worker_count`, tránh shuffle toàn facts. Nhưng:

- reference có nhiều versions/large SCD, broadcast có thể tốn RAM;
- skew merchant_id có thể tạo join fan-out;
- cùng event có **0 hoặc >1 effective matches** phải BLOCK/quarantine theo policy;
- reference cache cần pin `reference_snapshot_id`;
- broadcast không chứng minh mapping business chính xác.

Chọn join algorithm bằng **measured size, cardinality, skew và semantics**, không chỉ “bảng reference nhìn có vẻ nhỏ”.

## 12. Approximate distinct: tiết kiệm nhưng không chứng minh uniqueness

HyperLogLog (HLL) là một ví dụ sketch dùng memory nhỏ để **ước lượng** cardinality. Với \(m=2^{14}=16\,384\) registers, sai số chuẩn tương đối theo xấp xỉ HLL lý tưởng:

\[
\mathrm{RSE}\approx\frac{1.04}{\sqrt{m}}
=\frac{1.04}{128}
=0.8125\%.
\]

Nếu mỗi register một byte, khoảng **16 KiB cho registers**, chưa tính headers, merging/representation và implementational overhead. Con số là **xấp xỉ thống kê**, không phải cam kết sai số tuyệt đối trong mọi phân bố.

### 12.1. Dùng HLL để làm gì?

Hợp lý khi cần:

- cảnh báo **cardinality drift** trên tập quá lớn;
- estimated distinct merchants/regions;
- profiling dashboard exploratory;
- top-level trend;
- hot-path early warning trước exact verification.

**Không dùng HLL một mình để:**

- xác nhận “không có duplicated event ID”;
- chứng minh nhận đủ toàn bộ manifest expected keys;
- phát hành thanh toán;
- bảo đảm không có một customer bị nhân hai lần;
- thay thế source→fact exact key parity.

Nếu một nguồn có 100 triệu IDs, **sai số chuẩn 0,8125% tương đương quy mô ~812.500 IDs** về mặt tỷ lệ (chỉ để hình dung). Một vài duplicate critical IDs có thể hoàn toàn nằm trong bất định. Đừng dùng HLL estimate=100.000.000 để tuyên bố exact uniqueness PASS.

### 12.2. Kiến trúc kết hợp

```text
ALL events
  │
  ├── cheap sketch / trend
  │     └── WARN on drift, estimate, sample size
  │
  └── exact identity/index/manifest check
        ├── enforced for settlement-critical keys
        ├── verify cross-window duplicates
        └── BLOCK on proven conflict/fan-out
```

Có thể dùng **Bloom filter** để tránh đọc storage trong phần lớn probes, nhưng Bloom có **false positives**, nên positive phải được xác minh bằng authoritative key store; không cho “Bloom negative” thay manifest completeness nếu thiết kế/key scope không bảo đảm.

## 13. Sampling giảm CPU lúc nào, không giảm I/O lúc nào?

Một sample 1% của 100 triệu events có kỳ vọng **1 triệu events**. Tuy nhiên:

- Nếu engine **đọc toàn bộ 5,04 GB rồi mới lọc `random()<0.01`**, physical scan bytes có thể **vẫn xấp xỉ 5,04 GB**.
- Nếu sampling được thực hiện ở **storage/partition/row-group level** thật sự và đại diện được population, bytes đọc có thể giảm.
- Nếu lấy mẫu 1% bằng `hash(event_id)%100=0` nhưng không có index/layout tương ứng, database vẫn có thể scan toàn bảng.
- Nếu sample chỉ các partitions “dễ đọc”, có nguy cơ **bias**, không đại diện thời điểm/tenant nguồn lỗi.
- Nếu kiểm key completeness, accuracy của một giao dịch cụ thể hoặc privacy, sample không đảm bảo phát hiện hard failure.

### 13.1. Xác suất bỏ sót lỗi hiếm

Giả sử một event có xác suất độc lập \(p=0.01\) được chọn. Với \(b\) events lỗi xác định, xác suất **không chọn event lỗi nào**:

\[
P(\mathrm{miss\ all})=(1-p)^b.
\]

Nếu chỉ có **10 events lỗi critical** trong 100 triệu:

\[
0.99^{10}\approx0.9044
=90.44\%.
\]

Nghĩa là một sample 1% có tới khoảng **90% khả năng bỏ sót cả 10 events** theo giả định random sampling độc lập. Với 100 events lỗi, `0.99^{100}≈36,60%` vẫn rất lớn.

**Kết luận:** sampling hữu ích cho exploratory profiling và trend khi có uncertainty; **không** thay full-population hard gates về privacy, financial amount, critical key uniqueness hoặc business-critical reference integrity.

### 13.2. Stratified sampling cũng có trách nhiệm giải thích

Nếu chọn mẫu theo source/tenant/weekday/partition, cần:

- stratum definition/version;
- sample seed và extraction method;
- sample size/coverage by stratum;
- weighting khi tính global rate;
- confidence interval và minimum sample;
- chú thích những strata không được quan sát;
- phân biệt **sample observation** với **source-authoritative result**.

Một stratum không có sample không được gọi PASS.

## 14. So sánh full scan, incremental và sample theo mục tiêu DQ

| Mục đích | Cách tối ưu phù hợp | Không được bỏ |
|---|---|---|
| Null/type/domain rule trên event mới | Fused/vectorized incremental | Mọi event thuộc source population cam kết |
| Source completeness | Manifest + expected-cycle inventory + distinct source keys | Missing source/partition bằng chứng |
| Uniqueness trong batch | Exact group/index theo business key | Same-ID/different-hash conflict |
| Uniqueness xuyên batches | Indexed global state/canonical event ledger | Cross-window duplicates/corrections |
| Accuracy amount cho settlement | Exact per-key source/ledger/fact reconciliation | Mọi critical event và currency |
| Reference validity | Cache/broadcast reference snapshot + exact matches | 0/1/n effective SCD matches |
| Distribution drift | Sketch/quantile/stratified sample có confidence | Baseline compatibility và hard failures riêng |
| Timeliness | Schedule/commit metadata, watermark state | Missing update dù không có raw rows |
| Quarantine monitoring | Aggregate counts + restricted per-event evidence | Ability to repair/replay exact affected keys |
| Investigation | Immutable raw/lineage snapshots | Evidence hashes, policy versions, access |

Để tối ưu, **đầu tiên giảm scan lặp và đọc cột không cần**, sau đó **sử dụng state có kiểm soát**, cuối cùng mới xem xét approximate/sampling nếu risk owner cho phép.

## 15. Bằng chứng nào phải lưu và lưu ở đâu?

Kết quả một quality check có thể gồm nhiều cấp:

1. **Aggregate metric:** `rule_id,observed_total,failed_unique,denominator,window,version,status`.
2. **Per-partition/cohort metrics:** nguồn nào lỗi, vào lúc nào, sample size/baseline.
3. **Per-event decision:** ACCEPTED/QUARANTINED, primary reason, rule version, source key.
4. **Detailed violations:** một event có thể vi phạm nhiều rules; lưu event–rule association theo nhu cầu.
5. **Quarantine payload:** raw object reference, bytes hoặc access-controlled snapshot.
6. **Evidence and audit:** source manifest/hash, reference version, run ID, code digest, owner, approval, outbox revision.
7. **Intermediate state:** sketches, dedup indexes, CDC checkpoints, join state, sort/spill temp.
8. **Monitoring traces:** execution duration, scan bytes, CPU, shuffle, spill, incident IDs.

**Không cần lưu toàn bộ raw payload một lần nữa trong mỗi violation row.** Có thể lưu **restricted immutable raw reference + event key + rule reason + hash**, nhưng phải bảo đảm reference tồn tại đủ retention cho RCA/replay. Khi raw bị xóa, một con trỏ hết hạn không còn là bằng chứng có thể phục hồi.

### 15.1. Aggregate metrics rất nhỏ so với raw

Với 20 rules, 24 hourly partitions/day, retention 30 ngày:

\[
N_{\mathrm{metric}}=20\times24\times30=14\,400
\]

metric rows.

Nếu mỗi row **1 KiB = 1024 bytes**:

\[
B_{\mathrm{metric}}=
14\,400\times1024
=14\,745\,600\text{ bytes}
\approx14.0625\text{ MiB}.
\]

Đây là **logical record storage estimate**, trước index, replica, data type overhead, compression và audit revisions. Một metric có histogram 10.000 bins hoặc long JSON failure samples có thể lớn hơn 1 KiB rất nhiều.

### 15.2. Quarantine payload

Tỷ lệ lỗi \(q=0.002\) trên 100 triệu unique events:

\[
N_{\mathrm{quarantine}}=
100\,000\,000\times0.002
=200\,000\text{ events/day}.
\]

Nếu mỗi bản 480B logical:

\[
B_{\mathrm{quarantine,logical}}=
200\,000\times480=
96\,000\,000\text{ bytes}
=96\text{ MB/day}.
\]

Giả sử quarantine có tỷ lệ nén tương đương \(c=0.25\):

\[
B_{\mathrm{quarantine,compressed}}\approx
24\text{ MB/day}.
\]

30 ngày:

\[
24\text{ MB/day}\times30=720\text{ MB}
=0.72\text{ GB}.
\]

**Không phải mọi quarantine nén giống raw**: lỗi có thể chứa payload dài, stack trace, nested fields và nhiều lý do; nếu lưu per-rule copy, dung lượng tăng theo số violations thay vì số unique failed events.

### 15.3. Raw snapshot và versions

Với 12GB compressed/day và retention 30 ngày:

\[
B_{\mathrm{raw,steady}}=
12\times30=360\text{ GB}.
\]

Đây là dung lượng **tại steady state với 30 ngày dữ liệu**, không phải mức sử dụng trung bình của tháng đầu khi bucket rỗng. Nếu có raw attempts, incremental corrections, multiple revisions, replicas và backup, storage footprint tăng. Nên theo dõi **live, obsolete, versioned, replicated và recoverable bytes** riêng.

## 16. Retention không chỉ là chi phí lưu trữ

Một chính sách có thể là:

| Loại dữ liệu | Thời hạn giả định | Lý do |
|---|---|---|
| Detailed query plan/profile | 14 ngày | Hiệu chỉnh hiệu năng |
| Aggregate per-rule metrics | 90 ngày | Trend, SLA và điều tra |
| Incident evidence manifest | Theo policy/audit | Giải thích quyết định và nguồn |
| Full raw snapshots | 30 ngày | Replay/source parity |
| Quarantine payload | 30 ngày hoặc theo quy chế | Remediation, privacy constraints |
| Key/decision/lineage index | Theo vòng đời correction | Exact dedup/restate |
| Temporary shuffle/spill | Đến khi job hoàn tất + recovery policy | Không giữ vô hạn |
| Approved release records | Theo chính sách nghiệp vụ/pháp lý | Consumer revision audit |

**Không coi các retention này là khuyến nghị pháp lý mặc định.** Tổ chức phải xét compliance, quyền xóa dữ liệu, privacy, expected incident discovery window và khả năng điều tra. Giảm retention có thể làm mất khả năng tái hiện lỗi; tăng retention có thể gây chi phí, quyền truy cập và rủi ro lưu dữ liệu nhạy cảm.

### 16.1. Đừng quên storage amplification

Với dung lượng logical evidence \(B\):

\[
B_{\mathrm{physical}}\approx
B\times r+
B_{\mathrm{indexes}}+
B_{\mathrm{metadata}}+
B_{\mathrm{versions}}+
B_{\mathrm{temporary}}.
\]

Nếu lưu 3 bản replica đồng kích cỡ, \(r\approx3\), nhưng thực tế nhiều dịch vụ đã tính durability trong đơn giá và không yêu cầu nhân thêm. **Không nhân replica factor hai lần** khi quy đổi sang bill nếu nhà cung cấp đã tính sẵn.

### 16.2. Ngân sách retention nhiều tầng

Một cách thường dùng:

- **Hot:** vài ngày raw+event decisions có query nhanh; chi phí/GB cao.
- **Warm:** per-partition aggregates/quarantine refs, index chọn lọc; query ít thường xuyên.
- **Cold/archive:** immutable snapshots và chứng cứ có hạn phục hồi; rẻ hơn nhưng restore cost/latency cao.

Để biết có nên lưu raw 90 ngày ở hot hay cold, cần tính **xác suất điều tra, tần suất replay, phí restore/egress và SLA phục hồi**. Không chỉ lấy đơn giá lưu trữ thấp nhất.

## 17. Tính phí scan theo một biểu giá giả định

**Giả định minh họa** có một thành phần billing bằng **5 USD/TB processed**, theo **1 TB = 1.000 GB** và trong mô hình này billed bytes bằng số GB đọc đã ước lượng.

- 12 scans: \(60.48/1000\times5=\$0.3024\) mỗi ngày chạy.
- Một scan: \(5.04/1000\times5=\$0.0252\) mỗi ngày chạy.
- Chênh lệch: **0,2772 USD/lần chạy**.
- Nếu chạy 30 lần: **8,316 USD** chênh lệch cho thành phần scan đó.

Đây là **ví dụ về tính đơn vị**, không phải giá của PostgreSQL hoặc công cụ cloud cụ thể. Đơn giá tối thiểu theo query, cache, tính dung lượng logical, slot pricing hoặc free tiers có thể làm hóa đơn khác đáng kể.

### 17.1. Tính phí compute theo worker-hours

Giả sử một dịch vụ **khác hoặc cùng kiến trúc nhưng có phí worker-hour độc lập**:

```text
workers                 = 8
price per worker-hour   = $0.40
naive observed runtime  = 30 minutes
fused observed runtime  = 12 minutes
```

\[
C_{\mathrm{worker,naive}}=
8\times0.40\times\frac{30}{60}
=\$1.60.
\]

\[
C_{\mathrm{worker,fused}}=
8\times0.40\times\frac{12}{60}
=\$0.64.
\]

Giảm **0,96 USD/lần chạy** ở **thành phần worker**. Nếu một biểu giá giả định thực sự thu **cả scan và worker-hour độc lập**, tổng biến phí:

```text
naive   = $0.3024 + $1.6000 = $1.9024/run
fused   = $0.0252 + $0.6400 = $0.6652/run
savings = $1.2372/run
30 runs = $37.116 estimated savings
```

**Không được tự cộng hai khoản khi giá thực tế không thu tách biệt.** Runtime 30→12 phút ở đây là **kết quả giả định của một benchmark**, không suy từ con số giảm I/O 91,67%. Nếu benchmark thực cho fused query chậm hơn do spill, phải dùng số đo đó.

### 17.2. Dung lượng lưu và phí hàng tháng

Nếu raw steady 360GB, quarantine compressed 0,72GB, metric 14,75MB, ta cần áp **đơn giá riêng** của từng lớp storage (hot/warm/cold), request, backup và restore. Công thức đơn giản:

\[
C_{\mathrm{storage/month}}=
\sum_{\mathrm{tier}}
\mathrm{avg\ billed\ GB\!-\!month}_{tier}
\times\mathrm{price}_{tier}.
\]

**Steady 360GB không bằng 360GB-month ngay trong tháng đầu từ bucket rỗng**. Cần tính trung bình GB-days trên kỳ thanh toán và retention policy đúng.

## 18. Tính điểm hòa vốn của một tối ưu

Một tối ưu như materialized daily profiles có phí xây/ghi, nhưng giảm scan sau đó.

Giả sử giả định:

```text
cost to build profile once             = $2.00
cost to read base dataset per report   = $0.30
cost to read materialized profile      = $0.02
```

Mỗi lần đọc sau profile tiết kiệm \(0.30-0.02=0.28\) USD.

Số reports cần để hoàn vốn:

\[
n_{\mathrm{break-even}}\ge
\frac{2.00}{0.28}
\approx7.1429.
\]

Vì số lần đọc là số nguyên, cần **ít nhất 8 reports** cho một profile khi mọi giả định giữ nguyên.

**Không** dùng profile materialized v1 để kết luận trên rule v2, manifest v3 hay reference v4 nếu semantics đã đổi. Nếu có 5% cửa sổ mỗi ngày cần rebuild do late corrections, phải cộng chi phí tái tính/revalidation.

### 18.1. Materialization thay đổi rủi ro stale data

Nếu profile được tạo lúc 10:15 nhưng source bổ sung late events lúc 10:25, dashboard tại 10:30 có thể đọc profile cũ. Bản aggregate phải kèm:

```text
source_snapshot_id
manifest_version
rule_version
reference_version
cohort/window
as_of
finality_status
computation_run_id
metric_definition_version
checksum/evidence_ref
```

Nếu dữ liệu cũ bị invalidate, **không** dùng cache hit làm chất lượng PASS; phải báo `STALE_PROFILE`/`UNKNOWN` và tái tính impacted partitions.

## 19. Xếp hạng lựa chọn tối ưu theo chi phí và rủi ro

| Biện pháp | Nguồn lợi ích | Chi phí/giới hạn | Khuyến nghị sử dụng |
|---|---|---|---|
| Project ít cột | Giảm storage read/decode | Dễ thiếu field phục vụ rule | Ưu tiên nếu dependency được mô tả đúng |
| Partition pruning | Giảm files/rows đọc | Partition design, skew/late data | Ưu tiên cho windows độc lập |
| Fuse row-local rules | Tránh scan/decode lặp | Query phức tạp, union columns | Ưu tiên khi cùng snapshot |
| Partial aggregates | Giảm shuffle | Phải merge đúng và preserve grain | Grouped metrics |
| Broadcast reference snapshot | Tránh shuffle facts | RAM, version, SCD overlap | Khi reference đủ nhỏ |
| Incremental with change log | Tránh quét lại lịch sử | State/index, correction handling | Khi có event/version semantics |
| Indexed exact keys | Giảm full exact distinct | Index write/storage/maintenance | Uniqueness hard gate |
| HLL/approximate profiles | Nhẹ memory và nhanh | Statistical error | Trend, không thay hard uniqueness |
| Sampling | Ít compute nếu storage hỗ trợ | Miss critical rare errors, bias | Exploratory/risk-approved metrics |
| Materialized summaries | Query dashboard rẻ | Staleness/invalidation | Repeated reporting |
| Shorter retention | Giảm storage footprint | Mất RCA/recovery evidence | Chỉ sau policy/risk review |
| Async/deferred checks | Giảm latency hot path | Có thể publish trước kiểm | Không dùng cho settlement hard gates |
| Compression/compaction | Ít read bytes/requests | CPU/write cost | Khi read savings vượt build cost |
| Cache reuse | Giảm repeated access | Cache eviction, invalid versions | Immutable snapshot/version |
| More workers | Có thể hạ latency | Cost, skew, overhead tăng | Dựa benchmark/SLO, không chỉ N |

**Ưu tiên tối ưu không phụ thuộc một công thức duy nhất.** Với source nhỏ nhưng nhiều rules, fuse có thể đáng giá. Với dữ liệu rất lớn và nhiều windows, partition/incremental thường quan trọng hơn. Với exact cross-window uniqueness, state/index có thể thống trị chi phí.

## 20. PostgreSQL 15+: dựng một fixture nhỏ để đo đúng grain

Các đoạn SQL sau dành cho **database/schema thử nghiệm cô lập**. Chúng **không chạy trên production**, không tạo dữ liệu thật và không benchmark 100 triệu rows. Fixture nhỏ giúp kiểm **đúng counts, manifest, retries và key parity** trước khi áp mô hình chi phí cho dữ liệu lớn.

Fixture có:

```text
batch_id                  B01
source                   ORDER_API
tenant                   T1
window                   [10:00Z,10:10Z)
source_cutoff             10:16Z
manifest expected         12 unique (P0=6, P1=6)
raw delivery attempts     12
raw business unique       10
identical retries          2 (E003,E008)
partition observed         P0=6, P1=4
accepted unique            8
quarantined unique         2
decision coverage          10/10=100%
source receipt             10/12=83.3333%
observed error rate        2/10=20%
usable coverage            8/12=66.6667%
accepted fact keys         8
accepted fact sum          36000 VND
```

### 20.1. Bảng source manifest có partition expected

```sql
CREATE TABLE dqperf_manifest (
    batch_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    part_id TEXT NOT NULL,
    expected_unique BIGINT NOT NULL,
    manifest_closed BOOLEAN NOT NULL,
    manifest_verified BOOLEAN NOT NULL,
    source_cutoff TIMESTAMPTZ NOT NULL,
    manifest_ref TEXT NOT NULL,
    PRIMARY KEY (
      batch_id,tenant_id,source_system,part_id
    ),
    CHECK (expected_unique>=0)
);
```

### 20.2. Bảng lưu mọi delivery attempts

```sql
CREATE TABLE dqperf_delivery (
    batch_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    delivery_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    part_id TEXT NOT NULL,
    merchant_id TEXT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL,
    received_at TIMESTAMPTZ NOT NULL,
    amount_minor NUMERIC(20,0) NOT NULL,
    currency_code TEXT NOT NULL,
    payload_fingerprint TEXT NOT NULL,
    PRIMARY KEY (
      batch_id,tenant_id,source_system,delivery_id
    ),
    CHECK (BTRIM(event_id)<>''),
    CHECK (BTRIM(payload_fingerprint)<>'')
);
```

Trong môi trường này `event_id` có namespace `tenant+source`. Nếu production sử dụng key khác, phải xác minh source contract trước khi viết `DISTINCT`/`GROUP BY`. `payload_fingerprint='h-E001'` là **nhãn test**, không phải SHA-256 thực; dữ liệu thật cần raw-bytes digest và typed-payload consistency.

### 20.3. Decisions và accepted-only fact

```sql
CREATE TABLE dqperf_decision (
    batch_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    disposition TEXT NOT NULL,
    primary_reason TEXT,
    rule_version TEXT NOT NULL,
    evaluated_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
      batch_id,tenant_id,source_system,event_id
    ),
    CHECK (
      disposition IN ('ACCEPTED','QUARANTINED')
    ),
    CHECK (
      (disposition='ACCEPTED'
        AND primary_reason IS NULL)
      OR
      (disposition='QUARANTINED'
        AND primary_reason IS NOT NULL)
    )
);

CREATE TABLE dqperf_fact (
    batch_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    amount_minor NUMERIC(20,0) NOT NULL,
    currency_code TEXT NOT NULL,
    publication_revision BIGINT NOT NULL,
    PRIMARY KEY (
      batch_id,tenant_id,source_system,event_id
    ),
    CHECK (publication_revision>0)
);
```

**Không coi PK của fact là kiểm đầy đủ dữ liệu nguồn**: có thể còn missing manifest. Fact cũng cần kiểm amount/currency và reference version theo consumer.

### 20.4. Lưu metric rollup có version

```sql
CREATE TABLE dqperf_metric_result (
    run_id TEXT NOT NULL,
    batch_id TEXT NOT NULL,
    part_id TEXT NOT NULL,
    metric_id TEXT NOT NULL,
    metric_version TEXT NOT NULL,
    numerator NUMERIC(20,0),
    denominator NUMERIC(20,0),
    ratio NUMERIC(20,10),
    measurement_status TEXT NOT NULL,
    quality_status TEXT NOT NULL,
    evidence_ref TEXT NOT NULL,
    observed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        run_id,batch_id,part_id,metric_id
    ),
    CHECK (
      numerator IS NULL OR numerator>=0
    ),
    CHECK (
      denominator IS NULL OR denominator>=0
    ),
    CHECK (
      measurement_status IN (
        'FINAL','UNKNOWN','EMPTY_VALID',
        'MISSING_MEASUREMENT'
      )
    ),
    CHECK (
      quality_status IN (
        'PASS','WARN','BLOCK','UNKNOWN'
      )
    )
);
```

Một metric row nên có `run_id,source_snapshot/manifest_ref,rule_version,as_of` hoặc tham chiếu tới **immutable run manifest**. Schema này là **tối thiểu cho demo**; production cần khóa identity/tenant/source đầy đủ, append-only revision/audit và bảo vệ những rows đã được consumer dùng.

## 21. PostgreSQL: seed 12 deliveries, 10 unique events

### 21.1. Manifest P0/P1

```sql
INSERT INTO dqperf_manifest VALUES
('B01','T1','ORDER_API','P0',6,TRUE,TRUE,
 '2026-12-10T10:16:00Z','manifest-B01-v1'),
('B01','T1','ORDER_API','P1',6,TRUE,TRUE,
 '2026-12-10T10:16:00Z','manifest-B01-v1');
```

### 21.2. Mười first deliveries

```sql
INSERT INTO dqperf_delivery (
    batch_id,tenant_id,source_system,delivery_id,
    event_id,part_id,merchant_id,event_at,
    received_at,amount_minor,currency_code,
    payload_fingerprint
)
SELECT
    'B01','T1','ORDER_API',
    'D'||LPAD(i::TEXT,3,'0'),
    'E'||LPAD(i::TEXT,3,'0'),
    CASE WHEN i<=6 THEN 'P0' ELSE 'P1' END,
    CASE WHEN i=10 THEN 'M_UNKNOWN'
         ELSE 'M_OK' END,
    TIMESTAMPTZ '2026-12-10T10:00:00Z'
      + i*INTERVAL '30 seconds',
    TIMESTAMPTZ '2026-12-10T10:12:00Z'
      + i*INTERVAL '1 second',
    CASE WHEN i=9 THEN -9000
         ELSE i*1000 END,
    'VND','h-E'||LPAD(i::TEXT,3,'0')
FROM GENERATE_SERIES(1,10) AS g(i);
```

P0 có `E001..E006`; P1 có `E007..E010`. E009 có negative amount theo fixture (invalid SALE), E010 thiếu reference merchant M_UNKNOWN theo giả định; không khẳng định các giá trị âm luôn invalid ở mọi event type như REFUND.

### 21.3. Hai deliveries giao lặp benign

```sql
INSERT INTO dqperf_delivery (
    batch_id,tenant_id,source_system,delivery_id,
    event_id,part_id,merchant_id,event_at,
    received_at,amount_minor,currency_code,
    payload_fingerprint
)
SELECT
    batch_id,tenant_id,source_system,
    'R'||delivery_id,event_id,part_id,merchant_id,
    event_at,
    TIMESTAMPTZ '2026-12-10T10:14:00Z',
    amount_minor,currency_code,payload_fingerprint
FROM dqperf_delivery
WHERE batch_id='B01'
  AND tenant_id='T1'
  AND source_system='ORDER_API'
  AND event_id IN ('E003','E008')
  AND delivery_id LIKE 'D%';
```

Cả 12 deliveries đều có `received_at≤10:16Z`. Hai retries giữ nguyên event ID, partition, merchant, amount, currency và fingerprint. Không có conflicting event identity.

### 21.4. Decisions: tám accepted, hai quarantined

```sql
INSERT INTO dqperf_decision (
    batch_id,tenant_id,source_system,event_id,
    disposition,primary_reason,rule_version,
    evaluated_at
)
SELECT
    'B01','T1','ORDER_API',
    'E'||LPAD(i::TEXT,3,'0'),
    CASE WHEN i<=8
         THEN 'ACCEPTED'
         ELSE 'QUARANTINED' END,
    CASE
      WHEN i=9 THEN 'INVALID_SALE_AMOUNT'
      WHEN i=10 THEN 'UNKNOWN_MERCHANT_REFERENCE'
      ELSE NULL
    END,
    'dq-orders-v1',
    TIMESTAMPTZ '2026-12-10T10:17:00Z'
FROM GENERATE_SERIES(1,10) AS g(i);
```

### 21.5. Tám fact rows accepted-only

```sql
WITH unique_delivery AS (
    SELECT DISTINCT ON (
      batch_id,tenant_id,source_system,event_id
    )
      batch_id,tenant_id,source_system,event_id,
      amount_minor,currency_code
    FROM dqperf_delivery
    WHERE batch_id='B01'
    ORDER BY
      batch_id,tenant_id,source_system,event_id,
      received_at,delivery_id
)
INSERT INTO dqperf_fact (
    batch_id,tenant_id,source_system,event_id,
    amount_minor,currency_code,publication_revision
)
SELECT
    r.batch_id,r.tenant_id,r.source_system,r.event_id,
    r.amount_minor,r.currency_code,1
FROM unique_delivery r
JOIN dqperf_decision d
  ON d.batch_id=r.batch_id
 AND d.tenant_id=r.tenant_id
 AND d.source_system=r.source_system
 AND d.event_id=r.event_id
WHERE d.disposition='ACCEPTED';
```

**Điều kiện trước `DISTINCT ON` ở production:** xác minh same-ID attempts có đúng cùng payload; conflict phải BLOCK theo source contract, không chọn bản đầu. Fixture đã có quy ước retries identical. Bảng fact là **candidate để test**, không chứng minh output đã qua publication gate thực.

## 22. SQL: đo identity conflicts và per-partition completeness

### 22.1. Đếm unique business keys một lần

```sql
WITH keyed AS MATERIALIZED (
  SELECT
    event_id,
    MIN(part_id) AS part_id,
    COUNT(*) AS attempts,
    COUNT(DISTINCT part_id) AS partition_versions,
    COUNT(DISTINCT payload_fingerprint)
      AS fingerprint_versions,
    COUNT(DISTINCT (
      merchant_id,event_at,amount_minor,currency_code
    )) AS typed_versions
  FROM dqperf_delivery
  WHERE batch_id='B01'
    AND tenant_id='T1'
    AND source_system='ORDER_API'
    AND received_at<=
      TIMESTAMPTZ '2026-12-10T10:16:00Z'
  GROUP BY event_id
)
SELECT
  COUNT(*) AS unique_events,
  SUM(attempts) AS delivery_attempts,
  SUM(attempts-1) AS extra_attempts,
  COUNT(*) FILTER (
    WHERE partition_versions>1
       OR fingerprint_versions>1
       OR typed_versions>1
  ) AS conflicting_ids
FROM keyed;
```

Expected:

```text
unique_events      = 10
delivery_attempts  = 12
extra_attempts     = 2
conflicting_ids    = 0
```

**Ý nghĩa về chi phí:** `GROUP BY event_id` phải giữ/sort các keys; `MATERIALIZED` trong PostgreSQL 15 buộc tính `keyed` một lần trong query này, nhưng **không** tự đảm bảo mọi rule ngoài query sẽ tái sử dụng nó. `COUNT(DISTINCT composite)` có thể đắt hơn các phép `MIN/MAX` vì cần aggregate distinct. Nếu cần lưu `keyed` cho nhiều downstream stages, phải kiểm chi phí materialization/index và version/finality.

### 22.2. Join vào toàn bộ manifest expected partitions

```sql
WITH keyed AS (
  SELECT
    event_id,MIN(part_id) AS part_id,
    COUNT(DISTINCT part_id) AS partition_versions,
    COUNT(DISTINCT payload_fingerprint) AS hashes
  FROM dqperf_delivery
  WHERE batch_id='B01'
    AND tenant_id='T1'
    AND source_system='ORDER_API'
    AND received_at<=
      TIMESTAMPTZ '2026-12-10T10:16:00Z'
  GROUP BY event_id
),
counted AS (
  SELECT
    part_id,COUNT(*) AS observed_unique,
    COUNT(*) FILTER (
      WHERE partition_versions>1 OR hashes>1
    ) AS conflicting_ids
  FROM keyed
  GROUP BY part_id
)
SELECT
  m.part_id,m.expected_unique,
  COALESCE(c.observed_unique,0) AS observed_unique,
  m.expected_unique-COALESCE(c.observed_unique,0)
    AS missing_unique_count,
  ROUND(
    COALESCE(c.observed_unique,0)::NUMERIC
    / NULLIF(m.expected_unique,0),6
  ) AS receipt_ratio,
  COALESCE(c.conflicting_ids,0) AS conflicts,
  CASE
    WHEN NOT m.manifest_closed OR NOT m.manifest_verified
      THEN 'UNKNOWN_MANIFEST'
    WHEN COALESCE(c.conflicting_ids,0)>0
      THEN 'BLOCK_IDENTITY_CONFLICT'
    WHEN COALESCE(c.observed_unique,0)<>m.expected_unique
      THEN 'BLOCK_SOURCE_GAP_OR_EXTRA'
    ELSE 'PASS_SOURCE_PARTITION'
  END AS gate
FROM dqperf_manifest m
LEFT JOIN counted c ON c.part_id=m.part_id
WHERE m.batch_id='B01'
  AND m.tenant_id='T1'
  AND m.source_system='ORDER_API'
ORDER BY m.part_id;
```

Kết quả:

```text
P0  expected=6 observed=6 missing=0
    receipt=1.000000 PASS_SOURCE_PARTITION
P1  expected=6 observed=4 missing=2
    receipt=0.666667 BLOCK_SOURCE_GAP_OR_EXTRA
```

**Không tự suy ra event IDs của hai records thiếu** nếu manifest chỉ có counts. Cần kiểm thêm **unexpected observed partitions** không có trong manifest: một `LEFT JOIN` từ manifest không tự hiển thị chúng. Production phải bảo đảm inventory đầy đủ và có đối soát hai chiều.

### 22.3. Tìm partition không nằm trong manifest

```sql
WITH observed_parts AS (
    SELECT DISTINCT part_id
    FROM dqperf_delivery
    WHERE batch_id='B01'
      AND tenant_id='T1'
      AND source_system='ORDER_API'
)
SELECT o.part_id AS unexpected_part
FROM observed_parts o
LEFT JOIN dqperf_manifest m
  ON m.batch_id='B01'
 AND m.tenant_id='T1'
 AND m.source_system='ORDER_API'
 AND m.part_id=o.part_id
WHERE m.part_id IS NULL;
```

Fixture không trả row. Nếu có unexpected partition, phải **BLOCK/triage source partition contract** thay vì bỏ qua để giảm scan.

## 23. SQL: gộp rule-local metrics và key decision coverage

### 23.1. Gộp nhiều phép check trên một snapshot đã dedup

```sql
WITH unique_raw AS MATERIALIZED (
    SELECT DISTINCT ON (
      batch_id,tenant_id,source_system,event_id
    )
      event_id,part_id,merchant_id,event_at,
      amount_minor,currency_code
    FROM dqperf_delivery
    WHERE batch_id='B01'
      AND tenant_id='T1'
      AND source_system='ORDER_API'
    ORDER BY
      batch_id,tenant_id,source_system,event_id,
      received_at,delivery_id
)
SELECT
    part_id,
    COUNT(*) AS unique_raw,
    COUNT(*) FILTER (
      WHERE event_id IS NULL
    ) AS null_event_ids,
    COUNT(*) FILTER (
      WHERE amount_minor<=0
    ) AS nonpositive_sale_amount,
    COUNT(*) FILTER (
      WHERE merchant_id='M_UNKNOWN'
    ) AS unknown_merchant_stub,
    COUNT(*) FILTER (
      WHERE currency_code<>'VND'
    ) AS unexpected_currency,
    COUNT(*) FILTER (
      WHERE event_at<
          TIMESTAMPTZ '2026-12-10T10:00:00Z'
         OR event_at>=
          TIMESTAMPTZ '2026-12-10T10:10:00Z'
    ) AS outside_window
FROM unique_raw
GROUP BY part_id
ORDER BY part_id;
```

Expected: P0 có **6 unique**, P1 có **4 unique**, P1 `nonpositive_sale_amount=1` và `unknown_merchant_stub=1`. Những checks cùng source snapshot được tính trong **một aggregate query**, nhưng **trước khi dedup phải kiểm payload conflicts** như mục 22.1.

**Quan trọng:** `merchant_id='M_UNKNOWN'` chỉ là **rule minh họa của fixture**. Trong hệ thống thật, validity của merchant được xác định từ **pinned reference snapshot và effective time**, không phải literal string.

### 23.2. Đối soát key set raw→decisions

```sql
WITH raw_keys AS (
    SELECT DISTINCT
      tenant_id,source_system,event_id
    FROM dqperf_delivery
    WHERE batch_id='B01'
),
decisions AS (
    SELECT tenant_id,source_system,event_id
    FROM dqperf_decision
    WHERE batch_id='B01'
),
diff AS (
    SELECT
      CASE
        WHEN r.event_id IS NULL THEN 'DECISION_WITHOUT_RAW'
        WHEN d.event_id IS NULL THEN 'RAW_WITHOUT_DECISION'
        ELSE 'MATCH'
      END AS reason
    FROM raw_keys r FULL OUTER JOIN decisions d
      ON r.tenant_id=d.tenant_id
     AND r.source_system=d.source_system
     AND r.event_id=d.event_id
)
SELECT reason,COUNT(*) AS keys
FROM diff
GROUP BY reason
ORDER BY reason;
```

Expected `MATCH=10`, không có missing/extra decisions.

### 23.3. Quarantine và accepted rate

```sql
SELECT
  COUNT(*) AS assessed_unique,
  COUNT(*) FILTER (
    WHERE disposition='ACCEPTED'
  ) AS accepted_unique,
  COUNT(*) FILTER (
    WHERE disposition='QUARANTINED'
  ) AS quarantined_unique,
  ROUND(
    COUNT(*) FILTER (
      WHERE disposition='QUARANTINED'
    )::NUMERIC / NULLIF(COUNT(*),0),6
  ) AS quarantine_rate
FROM dqperf_decision
WHERE batch_id='B01'
  AND tenant_id='T1'
  AND source_system='ORDER_API';
```

Expected `10 assessed, 8 accepted, 2 quarantined, 0.200000 rate`. Hai bản ghi chưa tới nguồn theo manifest **không** nằm trong denominator của observed quarantine rate.

## 24. SQL: accepted→fact exact key/value parity

```sql
WITH raw_unique AS (
    SELECT DISTINCT ON (
      batch_id,tenant_id,source_system,event_id
    )
      batch_id,tenant_id,source_system,event_id,
      amount_minor,currency_code
    FROM dqperf_delivery
    WHERE batch_id='B01'
    ORDER BY
      batch_id,tenant_id,source_system,event_id,
      received_at,delivery_id
),
accepted AS (
    SELECT r.tenant_id,r.source_system,r.event_id,
           r.amount_minor,r.currency_code
    FROM raw_unique r
    JOIN dqperf_decision d
      ON d.batch_id=r.batch_id
     AND d.tenant_id=r.tenant_id
     AND d.source_system=r.source_system
     AND d.event_id=r.event_id
    WHERE d.disposition='ACCEPTED'
),
facts AS (
    SELECT tenant_id,source_system,event_id,
           amount_minor,currency_code
    FROM dqperf_fact WHERE batch_id='B01'
),
comparison AS (
    SELECT
      CASE
        WHEN a.event_id IS NULL
          THEN 'EXTRA_FACT_KEY'
        WHEN f.event_id IS NULL
          THEN 'MISSING_FACT_KEY'
        WHEN a.amount_minor IS DISTINCT FROM f.amount_minor
          OR a.currency_code IS DISTINCT FROM f.currency_code
          THEN 'VALUE_MISMATCH'
        ELSE 'MATCH'
      END AS parity
    FROM accepted a FULL OUTER JOIN facts f
      ON a.tenant_id=f.tenant_id
     AND a.source_system=f.source_system
     AND a.event_id=f.event_id
)
SELECT parity,COUNT(*) AS keys
FROM comparison GROUP BY parity
ORDER BY parity;
```

Expected **MATCH=8** và không có other reasons.

### 24.1. Một phép đếm đơn giản có thể bỏ sót lỗi

Nếu accepted có `E001..E008` và fact có `E002..E009`, hai bảng đều 8 rows. `COUNT` bằng, nhưng E001 missing, E009 extra. Phép **FULL OUTER JOIN** và kiểm amount/currency bắt được lỗi, dù tốn chi phí hơn một `COUNT(*)`.

**Đây là chi phí bắt buộc cho các use case hard-integrity**. Không thay bằng HLL/cardinality estimate hoặc chỉ kiểm checksum aggregate nếu cần chứng minh per-key parity.

## 25. SQL: materialize metrics có identity và idempotency

### 25.1. Aggregate theo partition đã đối soát

```sql
WITH keyed AS MATERIALIZED (
  SELECT
    event_id,MIN(part_id) AS part_id,
    COUNT(DISTINCT part_id) AS part_versions,
    COUNT(DISTINCT payload_fingerprint) AS hash_versions
  FROM dqperf_delivery
  WHERE batch_id='B01'
    AND tenant_id='T1'
    AND source_system='ORDER_API'
    AND received_at<=
      TIMESTAMPTZ '2026-12-10T10:16:00Z'
  GROUP BY event_id
),
observed AS (
  SELECT
    part_id,COUNT(*) AS observed_unique,
    COUNT(*) FILTER (
      WHERE part_versions>1 OR hash_versions>1
    ) AS conflicts
  FROM keyed
  GROUP BY part_id
)
INSERT INTO dqperf_metric_result (
  run_id,batch_id,part_id,metric_id,metric_version,
  numerator,denominator,ratio,
  measurement_status,quality_status,evidence_ref,
  observed_at
)
SELECT
  'dq-run-B01-policy-v1',
  m.batch_id,m.part_id,'source.receipt_coverage','v1',
  COALESCE(o.observed_unique,0),
  m.expected_unique,
  COALESCE(o.observed_unique,0)::NUMERIC
    / NULLIF(m.expected_unique,0),
  CASE
    WHEN NOT m.manifest_closed
      OR NOT m.manifest_verified
      OR m.expected_unique=0
      THEN 'UNKNOWN'
    ELSE 'FINAL'
  END,
  CASE
    WHEN NOT m.manifest_closed
      OR NOT m.manifest_verified
      OR m.expected_unique=0
      THEN 'UNKNOWN'
    WHEN COALESCE(o.conflicts,0)>0
      OR COALESCE(o.observed_unique,0)
         <>m.expected_unique
      THEN 'BLOCK'
    ELSE 'PASS'
  END,
  m.manifest_ref,
  TIMESTAMPTZ '2026-12-10T10:16:00Z'
FROM dqperf_manifest m
LEFT JOIN observed o ON o.part_id=m.part_id
WHERE m.batch_id='B01'
  AND m.tenant_id='T1'
  AND m.source_system='ORDER_API'
ON CONFLICT (
  run_id,batch_id,part_id,metric_id
) DO NOTHING;
```

Kỳ vọng hai metric rows:

```text
P0  numerator=6  denominator=6  ratio=1.000000  PASS
P1  numerator=4  denominator=6  ratio=0.666667  BLOCK
```

**`ON CONFLICT DO NOTHING` chỉ ngăn insert lặp cùng run_id**, không tự đảm bảo “same run ID, same bytes”: production phải **so checksum/evidence/policy** khi conflict để phát hiện **RUN_ID_REUSED_WITH_DIFFERENT_EVIDENCE**. Không UPDATE đè lịch sử metric đã được consumer dùng.

### 25.2. Lưu ít nhưng đủ tái hiện

Một row metric nên giữ **metric/value/denominator/status** và **tham chiếu immutable** tới run manifest (source snapshot, code digest, rule version, reference snapshot, execution start/end). Không cần copy 100 triệu raw events vào mỗi metric row.

**Không cắt toàn bộ per-event decisions/quarantine nếu policy replay cần chúng**. Một metric 98% không thể tự chỉ ra event IDs nào cần sửa.

## 26. PostgreSQL: đo kế hoạch thực thay vì tin estimated cost

### 26.1. Dùng `EXPLAIN` an toàn

```sql
EXPLAIN (
    ANALYZE,
    BUFFERS,
    VERBOSE,
    SETTINGS
)
SELECT
    part_id,
    COUNT(*) AS attempts,
    COUNT(DISTINCT event_id) AS distinct_events
FROM dqperf_delivery
WHERE batch_id='B01'
  AND tenant_id='T1'
  AND source_system='ORDER_API'
GROUP BY part_id;
```

**`ANALYZE` thực sự thực thi câu SQL**, vì vậy chỉ dùng cho **SELECT an toàn** trong ví dụ. Không chạy `EXPLAIN ANALYZE DELETE/UPDATE/INSERT` trên production mà nghĩ nó chỉ đọc kế hoạch; DML vẫn có thể tạo side effects. Với dữ liệu rất lớn, EXPLAIN ANALYZE cũng có overhead và có thể gây tải, cần môi trường hoặc cửa sổ được phê duyệt.

### 26.2. Đọc những gì từ plan?

| Trường/tín hiệu | Câu hỏi |
|---|---|
| Seq Scan / Index Scan | Có đọc cả bảng hay chỉ phạm vi mong muốn? |
| Actual rows vs estimated rows | Optimizer có hiểu cardinality hay bị lệch? |
| Buffers shared hit/read/dirtied | Có cache hits, physical page reads, writes? |
| Temp read/write | Có sort/hash spill ra disk? |
| Sort Method / Hash Batches | Có memory pressure? |
| Execution Time | Thời gian backend xử lý truy vấn? |
| Planning Time | Chi phí lập plan, đáng kể khi nhiều files/partitions? |
| Parallel workers | Có thực sự dùng song song? |
| Loops | Một nested loop có lặp quá nhiều? |
| Partition Pruning | Có loại partitions không liên quan? |
| I/O timing (nếu cấu hình hỗ trợ) | Độ trễ đọc/ghi, chờ storage |
| Settings | Work_mem/parallelism ảnh hưởng plan |

**PostgreSQL `BUFFERS` thể hiện blocks của relation/cache/temp**, không tự biểu diễn **hóa đơn cloud bytes billed**. Một cache hit không đồng nghĩa dữ liệu chưa từng tốn phí lưu hay warm-up. `EXPLAIN` trên fixture chỉ mười events dùng để kiểm logic; không dùng thời gian vài mili giây để nội suy tuyến tính ra 100 triệu events mà bỏ qua skew/shuffle/memory.

### 26.3. Index có giúp ngay?

Một index ví dụ phù hợp lookup theo batch/event:

```sql
CREATE INDEX dqperf_delivery_batch_event_idx
ON dqperf_delivery (
    batch_id,tenant_id,source_system,event_id
);
```

Nhưng index có **storage overhead và write amplification**; với full-scan toàn batch lớn, planner vẫn có thể chọn seq scan. Nếu nghiệp vụ lọc thời gian, chỉ số `received_at`/partition cũng có thể đáng xem; **đánh giá bằng explain đo thật**. Không tạo mọi index có thể nghĩ ra rồi gọi đó là tối ưu.

### 26.4. Bảng fixture không phải native partitioned table

`dqperf_delivery.part_id` là cột minh họa. SQL `WHERE part_id='P1'` trên bảng này **không có nghĩa engine đã partition prune**. Trong production có thể thiết kế declarative partitioning, sorted/object layout phù hợp, nhưng phải kiểm index/partition overhead và source snapshot/effective rules.

## 27. SQL: tính mô hình byte và ngân sách bằng NUMERIC

### 27.1. Tính raw→compressed→scan và savings

```sql
WITH inputs AS (
  SELECT
    100000000::NUMERIC AS n_events,
    480::NUMERIC AS logical_bytes_per_event,
    0.25::NUMERIC AS compression_ratio,
    0.35::NUMERIC AS projected_column_share,
    1.20::NUMERIC AS read_amplification,
    12::NUMERIC AS independent_scans,
    1::NUMERIC AS fused_scans,
    24::NUMERIC AS hourly_partitions,
    5::NUMERIC AS hypothetical_usd_per_tb
),
bytes AS (
  SELECT
    i.*,
    n_events*logical_bytes_per_event/1e9
      AS raw_logical_gb,
    n_events*logical_bytes_per_event
      *compression_ratio/1e9
      AS compressed_gb,
    n_events*logical_bytes_per_event
      *compression_ratio*projected_column_share
      *read_amplification/1e9
      AS read_gb_per_full_scan
  FROM inputs i
)
SELECT
  raw_logical_gb,
  compressed_gb,
  read_gb_per_full_scan,
  read_gb_per_full_scan*independent_scans
    AS naive_read_gb,
  read_gb_per_full_scan*fused_scans
    AS fused_read_gb,
  read_gb_per_full_scan/hourly_partitions
    AS hourly_incremental_read_gb,
  ROUND(
    (1-fused_scans/independent_scans)*100,4
  ) AS estimated_reduction_pct,
  ROUND(
    read_gb_per_full_scan*independent_scans
      /1000*hypothetical_usd_per_tb,6
  ) AS naive_scan_usd,
  ROUND(
    read_gb_per_full_scan*fused_scans
      /1000*hypothetical_usd_per_tb,6
  ) AS fused_scan_usd
FROM bytes;
```

Kỳ vọng `48,12,5.04,60.48,5.04,0.21 GB`; scan bill `0.3024/0.0252 USD`. Đây là **data-model query**, không đo trực tiếp database bytes/price.

### 27.2. Tính footprint metrics và quarantine

```sql
WITH p AS (
  SELECT
    100000000::NUMERIC AS unique_per_day,
    480::NUMERIC AS raw_bytes_per_event,
    0.25::NUMERIC AS compression_ratio,
    0.002::NUMERIC AS quarantine_rate,
    20::NUMERIC AS rule_count,
    24::NUMERIC AS partitions_per_day,
    30::NUMERIC AS retained_days,
    1024::NUMERIC AS metric_bytes_per_row
)
SELECT
    unique_per_day*quarantine_rate
      AS quarantined_events_per_day,
    unique_per_day*quarantine_rate
      *raw_bytes_per_event/1e6
      AS quarantine_logical_mb_per_day,
    unique_per_day*quarantine_rate
      *raw_bytes_per_event*compression_ratio/1e6
      AS quarantine_compressed_mb_per_day,
    unique_per_day*quarantine_rate
      *raw_bytes_per_event*compression_ratio
      *retained_days/1e9
      AS quarantine_compressed_gb_30d,
    unique_per_day*raw_bytes_per_event
      *compression_ratio*retained_days/1e9
      AS raw_compressed_gb_30d,
    rule_count*partitions_per_day*retained_days
      AS metric_rows_30d,
    rule_count*partitions_per_day*retained_days
      *metric_bytes_per_row AS metric_bytes_30d,
    rule_count*partitions_per_day*retained_days
      *metric_bytes_per_row/1048576
      AS metric_mib_30d
FROM p;
```

Kỳ vọng `200000,96MB,24MB,0.72GB,360GB,14400,14745600B,14.0625MiB`. **Không tự coi 1 KiB/row là kích thước vật lý** khi metric chứa long JSON/hash lists hoặc bị replicate.

## 28. Java 17+: bộ ước lượng có đơn vị và assertions

Ví dụ Java 17 dưới không truy cập cloud pricing hay dữ liệu production. Nó tính mô hình giả định bằng `BigDecimal/BigInteger`, phát hiện input không hợp lệ và kiểm các số chính.

- **GB/TB dùng hệ decimal**.
- Metrics dùng **KiB/MiB binary**.
- Scan fee và worker fee chỉ cộng khi **biểu giá giả định thực sự tách hai khoản**.
- Quarantine ở mức **unique events**, không phải rule violation occurrences.
- Job duration 30/12 phút là **giả định đầu vào của benchmark**, không phải hệ quả tự động từ giảm scans.

```java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.math.MathContext;
import java.util.Objects;

public final class DataQualityCostEstimator {
    private static final MathContext MC =
        MathContext.DECIMAL64;
    private static final BigDecimal GB =
        new BigDecimal("1000000000");
    private static final BigDecimal TB_GB =
        new BigDecimal("1000");
    private static final BigDecimal MIB =
        new BigDecimal("1048576");
    private static final BigDecimal SIXTY =
        new BigDecimal("60");

    record Inputs(
        BigInteger eventsPerDay,
        long logicalBytesPerEvent,
        BigDecimal compressionRatio,
        BigDecimal projectedShare,
        BigDecimal readAmplification,
        int independentScans,
        int fusedScans,
        int hourlyPartitions,
        BigDecimal quarantineShare,
        int metricRules,
        long metricBytesPerRow,
        int retentionDays,
        BigDecimal hypotheticalScanUsdPerTB,
        int workers,
        BigDecimal workerUsdPerHour,
        int naiveMinutes,
        int fusedMinutes
    ) {}

    record Estimate(
        BigDecimal logicalGB,
        BigDecimal compressedGB,
        BigDecimal readGBPerScan,
        BigDecimal naiveReadGB,
        BigDecimal fusedReadGB,
        BigDecimal hourlyReadGB,
        BigDecimal reductionPct,
        BigDecimal naiveScanUSD,
        BigDecimal fusedScanUSD,
        BigDecimal naiveWorkerUSD,
        BigDecimal fusedWorkerUSD,
        BigDecimal rawRetentionGB,
        BigDecimal quarantineRetentionGB,
        BigInteger metricRows,
        BigDecimal metricBytes,
        BigDecimal metricMiB
    ) {}

    static BigDecimal bd(long value) {
        return BigDecimal.valueOf(value);
    }

    static void require(
        boolean condition,String message
    ) {
        if (!condition)
            throw new IllegalArgumentException(message);
    }

    static void validate(Inputs i) {
        require(i.eventsPerDay().signum()>0,
            "eventsPerDay must be > 0");
        require(i.logicalBytesPerEvent()>0,
            "bytes/event must be > 0");
        require(i.compressionRatio().signum()>0
            && i.compressionRatio().compareTo(
                BigDecimal.ONE)<=0,
            "compressionRatio must be in (0,1]");
        require(i.projectedShare().signum()>0
            && i.projectedShare().compareTo(
                BigDecimal.ONE)<=0,
            "projectedShare must be in (0,1]");
        require(i.readAmplification().compareTo(
            BigDecimal.ONE)>=0,
            "readAmplification >= 1");
        require(i.independentScans()>0
            && i.fusedScans()>0
            && i.fusedScans()<=i.independentScans(),
            "scan counts invalid");
        require(i.hourlyPartitions()>0
            && i.metricRules()>0
            && i.metricBytesPerRow()>0
            && i.retentionDays()>0,
            "partitions/rules/retention invalid");
        require(i.quarantineShare().signum()>=0
            && i.quarantineShare().compareTo(
                BigDecimal.ONE)<=0,
            "quarantine share must be in [0,1]");
        require(i.hypotheticalScanUsdPerTB().signum()>=0,
            "scan price cannot be negative");
        require(i.workers()>0
            && i.workerUsdPerHour().signum()>=0
            && i.naiveMinutes()>=0
            && i.fusedMinutes()>=0,
            "worker price/duration invalid");
    }

    static Estimate calculate(Inputs i) {
        validate(i);
        BigDecimal n=new BigDecimal(i.eventsPerDay());
        BigDecimal rawBytes=n.multiply(
            bd(i.logicalBytesPerEvent()),MC
        );
        BigDecimal compressedBytes=rawBytes.multiply(
            i.compressionRatio(),MC
        );
        BigDecimal logicalGB=rawBytes.divide(GB,MC);
        BigDecimal compressedGB=compressedBytes.divide(
            GB,MC
        );
        BigDecimal readGB=compressedBytes.multiply(
            i.projectedShare(),MC
        ).multiply(
            i.readAmplification(),MC
        ).divide(GB,MC);

        BigDecimal naiveGB=readGB.multiply(
            bd(i.independentScans()),MC
        );
        BigDecimal fusedGB=readGB.multiply(
            bd(i.fusedScans()),MC
        );
        BigDecimal hourlyGB=readGB.divide(
            bd(i.hourlyPartitions()),MC
        );
        BigDecimal reductionPct=BigDecimal.ONE.subtract(
            fusedGB.divide(naiveGB,MC)
        ).multiply(new BigDecimal("100"),MC);

        BigDecimal naiveScanUSD=naiveGB.divide(
            TB_GB,MC
        ).multiply(i.hypotheticalScanUsdPerTB(),MC);
        BigDecimal fusedScanUSD=fusedGB.divide(
            TB_GB,MC
        ).multiply(i.hypotheticalScanUsdPerTB(),MC);

        BigDecimal naiveWorkerUSD=bd(i.workers()).multiply(
            i.workerUsdPerHour(),MC
        ).multiply(bd(i.naiveMinutes()),MC).divide(
            SIXTY,MC
        );
        BigDecimal fusedWorkerUSD=bd(i.workers()).multiply(
            i.workerUsdPerHour(),MC
        ).multiply(bd(i.fusedMinutes()),MC).divide(
            SIXTY,MC
        );

        BigDecimal days=bd(i.retentionDays());
        BigDecimal rawRetention=compressedGB.multiply(
            days,MC
        );
        BigDecimal quarantineRetention=compressedGB.multiply(
            i.quarantineShare(),MC
        ).multiply(days,MC);

        BigInteger metricRows=BigInteger.valueOf(
            i.metricRules()
        ).multiply(BigInteger.valueOf(
            i.hourlyPartitions()
        )).multiply(BigInteger.valueOf(
            i.retentionDays()
        ));
        BigDecimal metricBytes=new BigDecimal(
            metricRows
        ).multiply(bd(i.metricBytesPerRow()),MC);
        BigDecimal metricMiB=metricBytes.divide(
            MIB,MC
        );

        return new Estimate(
            logicalGB,compressedGB,readGB,
            naiveGB,fusedGB,hourlyGB,reductionPct,
            naiveScanUSD,fusedScanUSD,
            naiveWorkerUSD,fusedWorkerUSD,
            rawRetention,quarantineRetention,
            metricRows,metricBytes,metricMiB
        );
    }

    static void equalDecimal(
        BigDecimal actual,String expected,String label
    ) {
        if (actual.compareTo(
            new BigDecimal(expected))!=0)
            throw new AssertionError(
                label+" expected="+expected+
                " actual="+actual
            );
    }

    static void ensure(
        boolean condition,String label
    ) {
        if (!condition)
            throw new AssertionError(label);
    }

    public static void main(String[] args) {
        Inputs input=new Inputs(
            new BigInteger("100000000"),
            480,
            new BigDecimal("0.25"),
            new BigDecimal("0.35"),
            new BigDecimal("1.20"),
            12,1,24,
            new BigDecimal("0.002"),
            20,1024,30,
            new BigDecimal("5"),
            8,new BigDecimal("0.40"),
            30,12
        );

        Estimate x=calculate(input);

        equalDecimal(x.logicalGB(),"48",
            "raw logical GB");
        equalDecimal(x.compressedGB(),"12",
            "compressed GB");
        equalDecimal(x.readGBPerScan(),"5.04",
            "single physical scan GB");
        equalDecimal(x.naiveReadGB(),"60.48",
            "12 scans GB");
        equalDecimal(x.fusedReadGB(),"5.04",
            "fused scan GB");
        equalDecimal(x.hourlyReadGB(),"0.21",
            "hourly incremental GB");

        equalDecimal(x.naiveScanUSD(),"0.3024",
            "scan pricing naive");
        equalDecimal(x.fusedScanUSD(),"0.0252",
            "scan pricing fused");
        equalDecimal(x.naiveWorkerUSD(),"1.6",
            "naive worker cost");
        equalDecimal(x.fusedWorkerUSD(),"0.64",
            "fused worker cost");

        equalDecimal(x.rawRetentionGB(),"360",
            "raw 30-day retention GB");
        equalDecimal(x.quarantineRetentionGB(),"0.72",
            "quarantine 30-day retention GB");
        ensure(x.metricRows().equals(
            BigInteger.valueOf(14400)),
            "metric rows 14400");
        equalDecimal(x.metricBytes(),"14745600",
            "metric bytes");
        equalDecimal(x.metricMiB(),"14.0625",
            "metric MiB");

        BigDecimal totalNaive=x.naiveScanUSD().add(
            x.naiveWorkerUSD()
        );
        BigDecimal totalFused=x.fusedScanUSD().add(
            x.fusedWorkerUSD()
        );
        equalDecimal(totalNaive,"1.9024",
            "illustrative combined cost naive");
        equalDecimal(totalFused,"0.6652",
            "illustrative combined cost fused");

        // Sensitivity: doubling the rule scans
        // doubles the naive scan volume, not the fused one.
        Inputs moreRules=new Inputs(
            input.eventsPerDay(),
            input.logicalBytesPerEvent(),
            input.compressionRatio(),
            input.projectedShare(),
            input.readAmplification(),
            24,1,input.hourlyPartitions(),
            input.quarantineShare(),
            input.metricRules(),
            input.metricBytesPerRow(),
            input.retentionDays(),
            input.hypotheticalScanUsdPerTB(),
            input.workers(),
            input.workerUsdPerHour(),
            input.naiveMinutes(),
            input.fusedMinutes()
        );
        Estimate y=calculate(moreRules);
        equalDecimal(y.naiveReadGB(),"120.96",
            "24 independent scans");
        equalDecimal(y.fusedReadGB(),"5.04",
            "one fused scan");

        System.out.println(
            "READ: naive "+x.naiveReadGB()+
            " GB, fused "+x.fusedReadGB()+" GB"
        );
        System.out.println(
            "SCAN: $"+x.naiveScanUSD()+
            " vs $"+x.fusedScanUSD()
        );
        System.out.println(
            "WORKER: $"+x.naiveWorkerUSD()+
            " vs $"+x.fusedWorkerUSD()
        );
        System.out.println(
            "STORAGE: raw30d "+x.rawRetentionGB()+
            " GB; quarantine30d "+
            x.quarantineRetentionGB()+" GB"
        );
        System.out.println(
            "METRICS: "+x.metricRows()+
            " records, "+x.metricMiB()+" MiB"
        );
        System.out.println(
            "PASS: arithmetic, units, inputs, "
            + "sensitivity and retention"
        );
    }
}
```

### 28.1. Giới hạn của Java model

1. Không dự đoán **runtime** từ number of scans; worker-minutes được nhập giả định và phải đo ngoài đời.
2. Compressed ratio, projection và read amplification là hằng số; thực tế phụ thuộc **schema mix, row group, codec, query plan, cache và distribution**.
3. Dữ liệu **100 triệu unique events** khác landing attempts; nếu raw log có retries, phải mô hình hóa thêm.
4. Giả định quarantine nén giống source; production có thể lưu payload/errors nhiều hơn.
5. Metric record 1KiB là logical estimate, không gồm indexes/replication.
6. Giá scan và worker-hour **không nhất thiết tính cộng** trong dịch vụ thật.
7. Không đo **network shuffle, spill, cross-region egress, checkpoint, retries, ingestion writes**.
8. `MathContext.DECIMAL64` dùng cho bài tính mô hình; nếu cần báo cáo tài chính chính thức, cân nhắc precision/rounding policy được phê duyệt.
9. Inputs không chứa phiên bản dữ liệu; một công cụ production phải lưu dataset/partition/rule/run version và measurement evidence.
10. Kết quả mô hình phải so với **observed resource telemetry** và điều chỉnh hệ số; không thay benchmark.

## 29. Đo thật và hiệu chỉnh sai số ước lượng

Một vòng benchmark có thể gồm:

1. **Xác định workload:** rule list, source window, grain, source manifest, expected partitions và consumer purpose.
2. **Pin dữ liệu:** snapshot ID, schema/reference/rule versions, physical file layout và cache state.
3. **Chạy baseline:** độc lập scans, cùng execution environment, ghi số lần, retries, cost.
4. **Chạy optimized:** fuse, partition pruning, broadcast/cache hoặc stateful incremental.
5. **So correctness:** exact key/value/rule outcomes và consumer readiness **không thay đổi**.
6. **Đo I/O:** bytes read, remote requests, hit/read buffers, decompressed bytes nếu có.
7. **Đo CPU:** worker CPU seconds, wall-clock, core utilization, UDF/regex cost.
8. **Đo shuffle/memory:** bytes exchanged, skew, peak memory, spill bytes.
9. **Đo writes:** metric/quarantine/fact/evidence bytes và output row counts.
10. **Đo latency:** p50/p95/p99 job duration, time-to-detect, publish cutoff.
11. **Đo lỗi:** retries, OOM, timeouts, missing measurement và recovery cost.
12. **Đo trên cohorts:** normal, high-load, late arrivals, bad-data spike, schema/reference change.
13. **Ước lượng hóa đơn:** dùng bảng giá/currency/billing units thực, loại bỏ double counting.
14. **Thiết lập guardrails:** nếu cost rẻ nhưng completeness/hard gate/latency sai, reject optimization.

### 29.1. Cách lập bảng benchmark so sánh

| Metric | Naive giả định | Fused giả định | Cần kiểm |
|---|---:|---:|---|
| Full-scan data read | 60,48 GB | 5,04 GB | Đo read I/O thực |
| Job wall time | 30 phút | 12 phút | Đây là giả định, không suy từ GB |
| Worker-hour cost | $1,60 | $0,64 | Chỉ nếu billing worker-hour |
| Scan-usage cost | $0,3024 | $0,0252 | Chỉ nếu billing theo bytes này |
| Exact source key coverage | 100% scope kiểm | **Không đổi** | Manifest/key identity |
| Accepted→fact key diff | 0 | **Phải giữ 0** | Full outer parity |
| Rule reason distribution | Baseline | **Không đổi** | Per-rule version/cohort |
| Alert detection latency | Baseline | Không vượt SLO | Missing/critical cases |
| Memory peak / spill | Đo thực | Đo thực | Không ước bằng read ratio |

**Tiêu chí thành công:** giảm cost **và** giữ decision parity/coverage/hard gates/timeliness trong giới hạn được phê duyệt.

## 30. Sự cố khó chịu: tối ưu quá tay làm mất lỗi

### 30.1. Bỏ exact uniqueness vì HLL “nhẹ hơn”

Một dataset có vài duplicate transactions critical. HLL trả estimate gần expected, query nhanh, dashboard xanh. Settlement bị tính đôi.

**Bài học:** HLL chỉ dùng trend/profile; exact uniqueness và **idempotent storage/business grain** phải có ở ranh giới critical.

### 30.2. Chỉ quét partition mới, bỏ late corrections

Một correction đến sau hai ngày, đổi amount hoặc reference SCD valid-time. Job incremental chỉ kiểm partition hôm nay nên không phát hiện fact lịch sử sai.

**Bài học:** change log và dependency tracker phải đưa impacted historical windows vào revalidation/restate.

### 30.3. Sample 1% cho privacy rules

Có 10 events cross-tenant trong 100 triệu, sample 1% có khoảng **90,44% khả năng bỏ sót tất cả** theo mô hình đơn giản. Query rẻ nhưng rủi ro không chấp nhận được.

**Bài học:** hard privacy and access checks phải được enforce theo quyền/keys/policy tại toàn bộ ranh giới, không chỉ sampled profiling.

### 30.4. Chỉ lưu aggregate metrics, xóa error evidence

Metric báo `invalid_amount_count=200000` nhưng raw đã hết retention và không có event keys/rule version. Không thể sửa hoặc chứng minh phân loại.

**Bài học:** tiết kiệm lưu metrics phải đi cùng **retention evidence đủ RCA/remediation**, không nhất thiết giữ nhiều bản payload trùng lặp.

### 30.5. Gộp query quá lớn làm spill

Một query gộp null, regex, exact distinct, temporal reference join và quantile trên nhiều cohorts. Full scan giảm, nhưng hash joins/shuffle spill 500GB, runtime tăng.

**Bài học:** fuse **row-local compatibility** trước; chia DAG ở các boundary cần state khác nhau, đo peak memory/shuffle. Không thần thánh hóa “một query”.

### 30.6. Cache sai phiên bản

Metric trên `rule-v3`/`ref-v5` được reuse sau khi đổi rule/ref. Query không đọc thêm dữ liệu nên rất nhanh, nhưng kết quả không còn đúng.

**Bài học:** cache key phải gồm **source snapshot + rule/reference/schema versions + cohort/window + metric definition/as-of**; invalidation là một phần chi phí kiến trúc.

## 31. Cost-aware quality gate và readiness

Tối ưu tài nguyên không thể thay chính sách chất lượng:

```text
metric execution
    ├── EXECUTION_PASS
    ├── EXECUTION_FAIL
    └── MISSING_MEASUREMENT
              │
              ▼
measurement evidence
    ├── FINAL
    ├── PROVISIONAL
    ├── UNKNOWN
    └── NOT_COMPARABLE
              │
              ▼
contract gates
    ├── SOURCE_MANIFEST / UNIQUE IDENTITY
    ├── CRITICAL VALIDITY / ACCURACY
    ├── REFERENCE INTEGRITY
    ├── ACCEPTED ↔ FACT KEY/VALUE PARITY
    ├── TIMELINESS
    └── SECURITY / PRIVACY
              │
              ▼
consumer-specific readiness
    READY / READY_WITH_LIMITATIONS / BLOCK / UNKNOWN
```

Một hệ thống có thể **hoàn thành mọi SQL checks đúng và nhanh** nhưng phát hiện source missing, dẫn tới consumer BLOCK. **Execution PASS không phải Data READY**.

### 31.1. Ưu tiên hard gates trong budget

Nếu ngân sách compute quá thấp để chạy đầy đủ exact checks trước Finance cutoff, không tự chuyển sang sample rồi publish. Các lựa chọn được phép có thể là:

- tăng năng lực/đổi execution window;
- xây index/state incremental exact có correctness proof;
- lọc cột, prune partition và fuse cheap checks;
- trì hoãn publication, thông báo SLA breach;
- công bố preview có limitations cho consumer được phép;
- điều chỉnh hợp đồng tương lai có phê duyệt và effective time.

**Không** đổi meaning của critical gate để vừa ngân sách mà không có consumer/data owner approval.

## 32. Một công thức ngân sách tổng hợp thực hành

Tạo một record ước lượng:

```yaml
estimate_id: dq-cost-orders-daily-v1
dataset: orders_curated
source_snapshot_family: ORDER_API
source_grain: tenant+source+event_id
window: 1_day
as_of: finalized_daily_snapshot
assumptions:
  unique_events_per_day: 100000000
  bytes_per_unique_event_logical: 480
  compression_ratio: 0.25
  projected_compressed_share: 0.35
  read_amplification: 1.20
  independent_scans: 12
  fused_scans: 1
  partitions_per_day: 24
  quarantine_unique_share: 0.002
  metric_rules_per_partition: 20
  metric_bytes_per_row: 1024
  retention_days: 30
estimated:
  logical_raw_gb_per_day: 48
  compressed_raw_gb_per_day: 12
  read_gb_per_full_scan: 5.04
  naive_read_gb: 60.48
  fused_read_gb: 5.04
  metrics_rows_30d: 14400
  metrics_mib_30d: 14.0625
  quarantine_compressed_gb_30d: 0.72
  raw_compressed_gb_30d: 360
pricing:
  status: HYPOTHETICAL_ONLY
  scan_usd_per_tb: 5
  worker_usd_per_hour: 0.40
  warnings:
    - verify billing units and avoid double counting
    - request/egress/replication/retry not included
correctness_constraints:
  - verified_source_manifest
  - exact_critical_event_identity
  - no_critical_security_or_amount_rule_failure
  - accepted_to_published_exact_key_value_parity
  - no_missing_measurement_as_pass
  - versioned_metrics_and_evidence
benchmark_required:
  - actual_read_bytes
  - cpu_seconds
  - shuffle_and_spill_bytes
  - memory_peak
  - output_and_evidence_storage_bytes
  - p95_latency_and_failed_runs
  - exact_decision_parity
```

Đặt **assumption owner**, last measured date, confidence range và review deadline cho record thật. Không để một bảng ước lượng cũ chi phối ngân sách sau khi source schema hoặc data distribution thay đổi mạnh.

## 33. Sensitivity analysis: biến nào làm ngân sách tăng nhanh?

### 33.1. Số lượng sự kiện

Nếu N tăng gấp đôi từ 100M lên 200M trong khi \(w,c,p,a\) không đổi, mô hình readGB **tăng tuyến tính** từ 5,04 lên 10,08 GB/full scan. Nhưng hash state, skew hoặc spill có thể tăng **phi tuyến**, làm runtime vượt 2×. Cần benchmark khi vượt memory/cache thresholds.

### 33.2. Số rules

Nếu tăng từ 12 lên 24 **independent same-column scans**, naive read tăng:

\[
24\times5.04=120.96\text{ GB}.
\]

Nếu vẫn gộp được vào một scan và union-of-columns không đổi, read vẫn **5,04 GB**, nhưng CPU rule evaluation và metric outputs tăng. Không coi tổng cost giữ nguyên.

### 33.3. Compression ratio

Nếu c cải thiện từ 0,25 xuống 0,20, với các yếu tố khác cố định:

\[
48\times0.20\times0.35\times1.2
=4.032\text{ GB/full scan}.
\]

Giảm read khoảng 20%; **CPU giải nén có thể tăng** nếu codec mạnh hơn. Phải đo total runtime và compute cost.

### 33.4. Quarantine rate

Nếu q từ 0,2% lên 2%:

- failed events/ngày: 200.000 → 2.000.000.
- compressed quarantine/ngày theo giả định: 24MB → 240MB.
- 30 ngày: 0,72GB → 7,2GB.
- per-event investigations, index và alert load cũng có thể tăng.

Khi tỷ lệ lỗi tăng đột biến, hệ thống lưu error details có thể trở thành bottleneck. Cần quota/backpressure **nhưng không được drop affected keys** hoặc report 0 lỗi khi storage đầy.

### 33.5. Retention

Tăng giữ metrics từ 30 lên 90 ngày (20 rules×24 partitions, 1KiB/metric):

\[
20\times24\times90=43\,200
\]

rows; dung lượng:

\[
43\,200\times1024=44\,236\,800\text{ bytes}
=42.1875\text{ MiB}.
\]

Đây vẫn là estimate trước storage overhead. Nếu từng metric chứa danh sách 1.000 event IDs, footprint có thể lớn hơn hàng trăm lần.

## 34. Kiểm thử tính đúng của mô hình và tối ưu

| Test | Input hoặc thay đổi | Kết quả kỳ vọng |
|---|---|---|
| P01 | 100M events×480B | 48GB logical |
| P02 | Compression factor0.25 | 12GB compressed |
| P03 | Projection0.35, amplification1.2 | 5.04GB/full scan |
| P04 | 12 independent scans | 60.48GB |
| P05 | One fused scan | 5.04GB |
| P06 | 12→1 scans | 91.6667% read reduction |
| P07 | 24 hourly partitions | 0.21GB/hourly scan |
| P08 | Repeated daily full scan each hour | 120.96GB/day |
| P09 | Incremental one hourly partition each hour | 5.04GB/day if independent |
| P10 | Late correction to old partition | Revalidate affected historical state |
| P11 | Global exact distinct across days | Hour-only scan alone insufficient |
| P12 | 100M distinct keys×64B state | ~6.4GB theoretical |
| P13 | 100M shuffle records×32B | ~3.2GB before overhead |
| P14 | HLL 2^14 registers | ~0.8125% theoretical RSE |
| P15 | Critical 10 bad events, 1% random sample | ~90.44% miss-all probability |
| P16 | Sample after full table scan | Read bytes may not decrease |
| P17 | Sample before physical read | Need correct unbiased storage-level method |
| P18 | Exact identity conflict | BLOCK, not approximate PASS |
| P19 | Manifest expected12/raw10 | Source coverage83.333%, BLOCK |
| P20 | 12 attempts/10 unique | Retry2, conflict0 |
| P21 | Manifest P0=6/P1=6, raw6/4 | P1 gap2, cannot offset |
| P22 | Accepted8/quarantine2 | Decision coverage100% |
| P23 | Quarantine2/raw10 | Error rate20% |
| P24 | Accepted8/expected12 | Usable coverage66.667% |
| P25 | Accepted fact keys8, total36000 | Exact parity |
| P26 | Fact loses one key and gains one | Full outer diff catches |
| P27 | Fact amount wrong, count same | Value mismatch BLOCK |
| P28 | Source manifest unverified | UNKNOWN, cannot price away |
| P29 | Metric collector missing window | MISSING_MEASUREMENT |
| P30 | Metric bytes 20×24×30×1024 | 14,745,600B |
| P31 | Quarantine0.2% of 100M | 200k events/day |
| P32 | Quarantine480B×0.25 | 24MB compressed/day |
| P33 | 30-day quarantine | 0.72GB |
| P34 | Raw12GB/day×30 | 360GB steady |
| P35 | Scan price $5/TB, naive60.48GB | $0.3024 hypothetical |
| P36 | Scan price $5/TB, fused5.04GB | $0.0252 hypothetical |
| P37 | 8 workers×$0.40×30m | $1.60 worker component |
| P38 | 8 workers×$0.40×12m | $0.64 worker component |
| P39 | Naive scan+worker if independently billed | $1.9024 |
| P40 | Fused scan+worker if independently billed | $0.6652 |
| P41 | Different billing basis includes compute in scan | Do NOT sum twice |
| P42 | Rule union projection becomes80% | Recalculate fused read |
| P43 | Hash table spills to disk | Include temp I/O and duration |
| P44 | Rule/reference version changes | Invalidate materialized metric |
| P45 | Error count grows but evidence quota full | BLOCK/alert storage, no silent loss |
| P46 | Change serialization/codec | Re-measure w/c/a |
| P47 | Finance hard amount rule fails but sample passes | Finance BLOCK |
| P48 | Ops preview approved with limited scope | Hard gates still enforced |
| P49 | Query uses `EXPLAIN ANALYZE INSERT` | May cause writes; avoid production |
| P50 | Run ID reused with different evidence | Reject/not silently overwrite |
| P51 | Dataset file count increases 100× | Check request/planning overhead |
| P52 | Status FINAL but no source manifest | Evidence contradiction/UNKNOWN |
| P53 | No unexpected partition check | Test detects extra partitions |
| P54 | Sample cohorts skew by tenant | Stratified/weighted tests |
| P55 | Reference SCD join fans out | Reject before publication |
| P56 | Source self-declares expected=actual | Fail authoritative evidence check |
| P57 | p95 latency breaches cutoff despite cheap cost | Optimization NOT ACCEPTED |
| P58 | Benchmark decisions match only aggregate totals | Require per-key/rule parity |
| P59 | Historical incident needs raw beyond retention | RCA evidence loss detected |
| P60 | Same code, different input snapshot | Not comparable cost/correctness run |

**Ưu tiên:** unit tests kiểm số học/units; SQL integration tests kiểm metric/key parity; workload benchmarks kiểm plan/spill/runtime; staging end-to-end kiểm publication và alert latency. Một tối ưu chỉ được nhận nếu **correctness parity và hard gates** giữ nguyên trong những trường hợp thử đã phê duyệt.

## 35. Bài thực hành có đáp án

### 35.1. Bài tập A — Kích thước raw và nén

100 triệu unique events, 480 bytes logical/event, nén còn 25%.

**Đáp án A:** Raw \(100M\times480=48\) GB decimal; compressed \(48\times0.25=12\) GB. Không tự gọi 12GB là logical bytes billed nếu công cụ tính phí theo logical uncompressed bytes.

### 35.2. Bài tập B — Column projection và amplification

Snapshot compressed 12GB, required columns 35%, read amplification 1.2.

**Đáp án B:** Projected \(12\times0.35=4.2\) GB; physical read estimate \(4.2\times1.2=5.04\) GB/full scan. Hệ số là giả định cần đo.

### 35.3. Bài tập C — Gộp 12 phép kiểm

12 rules riêng quét cùng 5,04GB; gộp một lần đọc cùng cột.

**Đáp án C:** Naive 60,48GB, fused5,04GB; tiết kiệm55,44GB, ~91,67% bytes đọc. Không kết luận CPU/runtimes cũng giảm 91,67%.

### 35.4. Bài tập D — Union columns thay đổi

Mỗi rule trước đó đọc 35% columns; sau khi gộp cần **80% compressed bytes** của 12GB; amplification1.2.

**Đáp án D:** Fused read \(12\times0.80\times1.2=11.52\) GB, **không phải 5,04GB**. So với naive60,48GB vẫn giảm48,96GB (~80,95%), nhưng phải benchmark CPU/memory.

### 35.5. Bài tập E — Partition incremental

Full daily scan5,04GB, 24 hourly partitions đều nhau. Monitor chạy mỗi giờ.

**Đáp án E:** Một hourly scan0,21GB. Quét lại full daily 24 lần=120,96GB/day; incremental 24 hourly scans=5,04GB/day, giả định dữ liệu chia đều và kiểm độc lập. Cross-window exact duplicate/late correction cần state/revalidation thêm.

### 35.6. Bài tập F — Memory exact distinct

100 triệu keys, estimate 16B key và 48B hash entry overhead.

**Đáp án F:** \(100M\times64B=6.4\) GB theoretical working set. Với 8 workers đều nhau là0,8GB/worker trước các overhead khác, nhưng skew/spills có thể khiến peak lớn hơn.

### 35.7. Bài tập G — Shuffle

100 triệu serialized keys×32B qua network.

**Đáp án G:** 3,2GB trước compression/replication/protocol/retries. Phải đo network IO và spill; combiner có thể không giúp nhiều với near-unique keys.

### 35.8. Bài tập H — HLL có thay exact không?

HLL có \(m=16\,384\) registers, muốn xác minh “không có duplicate key” trong settlement.

**Đáp án H:** HLL RSE theo xấp xỉ ~0,8125%, memory thấp nhưng **không chứng minh exact uniqueness**. Giữ exact business-key/index/reconciliation gate; dùng HLL cho trend/drift.

### 35.9. Bài tập I — Sample 1% bỏ sót lỗi hiếm

Có đúng 10 critical bad events; mỗi event độc lập được chọn với p=1%.

**Đáp án I:** Miss-all probability \(0.99^{10}\approx90.44\%\). Sample 1% không phù hợp làm security/settlement hard gate.

### 35.10. Bài tập J — Quarantine footprint

0,2% của100 triệu unique events bị quarantine, 480B logical/event, compression0.25, retention30 ngày.

**Đáp án J:** 200k events/day, 96MB logical/day, 24MB compressed/day, 0,72GB compressed/30d trước reason metadata, indexes, replicas và write versions.

### 35.11. Bài tập K — Metrics retention

20 rules×24 partitions/day×30 ngày, 1KiB/metric.

**Đáp án K:** 14.400 rows, 14.745.600 bytes, khoảng14,0625MiB. Đây là estimate per-row, không đo actual storage.

### 35.12. Bài tập L — Scan fee giả định

$5/TB processed, naive60,48GB/fused5,04GB. Dùng1000GB/TB.

**Đáp án L:** Naive $0,3024; fused $0,0252; chênh $0,2772/run; 30 runs tiết kiệm$8,316 chỉ cho thành phần scan. Không coi là giá cloud thực.

### 35.13. Bài tập M — Worker-hours

8 workers×$0,40/worker-hour; naive30 phút, fused12 phút.

**Đáp án M:** Naive $1,60, fused $0,64, tiết kiệm$0,96/run. Nếu phí scan+worker được thu **độc lập**, tổng naive$1,9024, fused$0,6652; nếu không thì không cộng hai lần.

### 35.14. Bài tập N — Source fixture và retry

Manifest P0=6/P1=6. Raw 12 delivery attempts nhưng 10 unique business IDs; E003/E008 retry identical.

**Đáp án N:** Expected unique12, observed unique10; source coverage10/12≈83,3333%; 2 extra attempts, 0 identity conflict. P0=6/6, P1=4/6; nếu per-partition full source gate thì P1 BLOCK.

### 35.15. Bài tập O — Decision và accepted fact

Raw unique10, accepted8, quarantined2, 0 pending, fact8 key/value parity exact.

**Đáp án O:** Decision coverage \(10/10=100\%\), observed error \(2/10=20\%\), usable vs manifest \(8/12≈66.667\%\). Fact parity PASS **không** khiến source completeness PASS.

### 35.16. Bài tập P — Key count bằng nhưng sai

Accepted E001..E008; fact E002..E009. Cả hai có 8 rows.

**Đáp án P:** `COUNT` bằng nhưng exact key parity FAIL: missing E001, extra E009. Không dùng count-only check thay `FULL OUTER JOIN`; nếu E009 quarantined thì đây còn là projection violation.

### 35.17. Bài tập Q — Chi phí đầu tư materialization

Profile build một lần $2,00, đọc source mỗi report $0,30, đọc profile $0,02.

**Đáp án Q:** Savings mỗi report$0,28; break-even \(2/0.28≈7.1429\), cần **8 reports**. Phải xét invalidation/rebuild khi snapshot/rules thay.

### 35.18. Bài tập R — Làm gì khi job rẻ nhưng trễ SLA?

Gộp rules giảm read bytes80% nhưng hash aggregation spill, p95 runtime từ 9 phút lên 24 phút; consumer deadline15 phút.

**Đáp án R:** Không chấp nhận tối ưu nếu cần deadline15 phút. Tách hash/join stage, tăng memory/partitioning, tối ưu skew hoặc dùng indexed state có correctness proof; đo lại end-to-end, không chỉ bill.

### 35.19. Bài tập S — Chọn phép kiểm được lấy mẫu

A: distribution of optional marketing segments. B: cross-tenant PII access. C: settlement amount per key. D: category drift exploratory.

**Đáp án S:** A và D có thể dùng stratified sample/approximation với confidence và baseline version nếu owner cho phép. B và C là hard gates, phải enforce/check exact theo phạm vi authoritative; sample không đủ.

### 35.20. Bài tập T — Review một budget sheet

Sheet dùng N=100M, w=480B, c=0.25, p=0.35, a=1.2, K=12; tính raw=48GB, compressed12GB, scan=60,48GB; nhưng ghi “tiết kiệm$1.20/GB” không có pricing source và không có retention/skew.

**Đáp án T:** Số byte đúng trong giả định, nhưng con số tiền **không có căn cứ**. Cần nguồn giá, billing units và ngày hiệu lực, loại double count, thêm worker-hours/shuffle/spill/requests/storage/retry, confidence range, cost telemetry và hard-gate parity.

## 36. Runbook thực hành tối ưu chi phí kiểm tra

1. **Đóng băng phạm vi**: source, tenant, partitions, window, as-of, event identity, consumer contract, hard gates.
2. **Đo dataset**: unique events vs attempts, raw bytes, compressed bytes, file count, source manifest, row-size distribution.
3. **Thống kê rules**: row-local/grouped/join/temporal, columns needed, rule versions, output evidence needs.
4. **Ước lượng baseline**: số scans, physical read, CPU, hash/shuffle, write bytes, retention.
5. **Ghi mẫu số** cho mọi metric; kiểm expected source/partition inventory độc lập.
6. **Chọn first optimization**: projection + pruning + fuse compatible row-local checks.
7. **Kiểm con đường exact**: business identity, manifest, amount, references, accepted→published parity.
8. **Tạo pilot** trên một immutable representative snapshot, có cả lỗi hiếm và skew.
9. **Chạy hai phương án** bằng cùng hardware/cache/source versions, lặp đủ để có latency distribution.
10. **Đo thực**: read physical/billed bytes, CPU, memory, shuffle, spill, network, storage writes, retries.
11. **So correctness**: all metrics, reason codes, affected key sets, consumer readiness and timing.
12. **Định giá**: xác định billing model, đơn giá, đơn vị GB/GiB, số lần/ngày và retention.
13. **Sensitivity**: gấp đôi N, rules, q, late corrections, file count, query concurrency.
14. **Đặt ngân sách/cảnh báo**: cost/run, cost/million unique events, cost/partition, p95 latency, missing checks.
15. **Thử rollback**: đổi rule version, snapshot/reference correction, fail storage, worker restart.
16. **Triển khai có canary/shadow**: so old/new output, không cấp READY từ unchecked optimization.
17. **Theo dõi sau đổi**: drift cost, count mismatches, spill, exceptions, collector health.
18. **Document assumptions**: ai phê duyệt, khi nào đo, confidence, next calibration.

### 36.1. Báo cáo chi phí mẫu

```text
Workload: 100M unique events/day, 24 hourly partitions
Raw logical: 48 GB/day
Compressed snapshot: 12 GB/day
Projected physical read: 5.04 GB/full scan
Naive: 12 independent scans, 60.48 GB
Optimized: 1 compatible fused scan, 5.04 GB
Read reduction: 91.67% (estimate)
CPU/runtime: benchmark required
Hash/temporal/reference exact gates: separate measured costs
Metric persistence: 14,400 rows / 14.06 MiB for 30d
Quarantine: 200k/day / 0.72 GB compressed for 30d
Raw retention: 360 GB compressed at steady 30d
Billing scenario: scan price $5/TB hypothetical only
Scan component: $0.3024 -> $0.0252 per daily run
Worker scenario: 8 workers at $0.40/h,
  30min -> 12min (hypothetical measured durations)
  worker component: $1.60 -> $0.64
Correctness constraints:
  exact unique business identity, manifest coverage,
  critical validity/security and amount checks,
  accepted↔fact exact key/value parity,
  no missing measurement as PASS
Action:
  benchmark physical scan, CPU, shuffle/spill, latency,
  production billing units and evidence retention
```

## 37. Các sai lầm cần tránh

| Sai lầm | Hậu quả | Hướng xử lý |
|---|---|---|
| Tính cost từ số rows mà không đo bytes | Sai do nested payload/compression | Profile row sizes và actual file bytes |
| Coi raw logical = compressed = billed | Sai đơn vị/chi phí | Tách ba phép đo |
| Dùng GB như GiB | Lệch số học/bill | Ghi hệ decimal/binary |
| Chỉ tính scan, bỏ CPU/joins | Dự đoán runtime sai | Đo CPU/shuffle/spill |
| Cộng scan fee và compute fee khi đã gộp | Double counting | Hiểu billing model |
| Ước 12 rules = 12 scans bất kể fused plan | Phóng đại I/O | EXPLAIN/engine profile |
| Coi fused luôn đọc 35% columns | Ước thấp union projection | Tính union required columns |
| Coi fused giảm CPU 12 lần | Kỳ vọng runtime sai | Rule CPU vẫn thực thi |
| Chỉ xem average event size | OOM vì p99 payload | Phân tích tail/skew |
| Coi column filter trong JSON = column pruning | Vẫn đọc whole JSON files | Chọn layout hoặc đo thực |
| Coi `WHERE part_id` = native partition pruning | Không được pruning | Kiểm actual plan |
| Quét hết lịch sử cho hourly checks | I/O tăng | Incremental có state/finality |
| Incremental bỏ late events | Data drift không kiểm | CDC/impacted-partition revalidation |
| Exact distinct bằng `COUNT(DISTINCT)` mà không xét memory | Spill/timeout | Index/state/partitioning |
| Dùng HLL để chứng minh không duplicate | False negatives | Exact hard gate |
| Sample 1% để kiểm privacy | Bỏ sót lỗi hiếm | Full enforcement/security |
| Sampling sau full scan nhưng kỳ vọng giảm read | I/O vẫn cao | Sampling tại storage/physical source |
| Bỏ qua baseline sample size | Threshold giả chắc chắn | Confidence/version/fallback |
| Thay source expected bằng observed | Completeness tự PASS | Verified manifest |
| Trộn delivery retry với unique events | Sai grain | Dedup conflict preflight |
| Quên partition có zero rows | Missing source biến mất | Expected inventory LEFT JOIN |
| Chỉ lưu aggregate counts | Không sửa/replay affected keys | Restricted event evidence |
| Lưu raw payload lặp trong mọi rule | Storage bùng nổ | Immutable raw refs + reason index |
| Giảm retention không qua review | Mất khả năng RCA | Risk/legal/owner approval |
| Quarantine spike làm đầy evidence store | Silent drops | Quotas/backpressure/alert fail closed |
| Reuse metric cache sau rule change | Chất lượng sai nhưng query nhanh | Versioned cache key/invalidation |
| Chỉ kiểm COUNT fact bằng COUNT accepted | Key/value lệch | Exact full outer reconciliation |
| `EXPLAIN ANALYZE` DML trên production | Gây thay đổi thật | Safe SELECT test environment |
| Tiết kiệm cost nhưng p95 trễ cutoff | Consumer SLA breach | Optimize end-to-end |
| Chỉ đo thành công, bỏ retries | Ước thấp tài nguyên | Cost of failed/repeated runs |
| Dashboard xanh khi collector chết | Không có measurement | Monitor the monitor |
| Dùng một mức giá giả như pricing thực | Budget vô căn cứ | Verify bill and current tariff |
| “Giảm query cost” = “dữ liệu READY” | Hard gate bị bỏ | Separate readiness policy |
| Không lưu run/snapshot/rule versions | Không so benchmark công bằng | Immutable comparison evidence |

## 38. Ghi nhớ

**Ước lượng chi phí đọc, tính toán và lưu kết quả kiểm tra** cần bắt đầu bằng **population và business grain**, sau đó tách **logical/raw bytes, compressed bytes, required columns, read amplification, số scans, CPU/rule, exact hash/joins, shuffle/spill, metric/quarantine evidence và retention**. Những công thức là **giả định ban đầu**; tài nguyên và hóa đơn thực phải được kiểm bằng plan, telemetry, source snapshots và billing policy.

Trong ví dụ 100 triệu unique events/ngày, **48GB raw logical → 12GB compressed → 5,04GB physical read/full scan**. Gộp 12 cùng-column scans tiết kiệm **60,48−5,04=55,44GB (91,67% read estimate)**, nhưng vẫn phải đo CPU/shuffle và giữ **exact uniqueness/reference/amount/fact parity**. Với 20 rules×24 partitions×30 ngày, khoảng **14.400 metric rows/14,06MiB**, còn 200.000 quarantine events/ngày ước **0,72GB compressed cho 30 ngày**; raw snapshots chiếm **360GB ở steady retention 30 ngày**, trước replicas/indexes. Chi phí tiền chỉ tính sau khi biết **bảng giá và billing units thực**, không cộng trùng phí scan và compute.

**Không bao giờ dùng sampling, sketch hoặc cache cũ thay thế bằng chứng source completeness, bảo mật, số tiền và business-key parity bắt buộc.** Một phép tối ưu chỉ được chấp thuận khi **chi phí/độ trễ giảm mà outcome và consumer readiness vẫn đúng, có đủ bằng chứng để kiểm toán và sửa lỗi về sau**.
