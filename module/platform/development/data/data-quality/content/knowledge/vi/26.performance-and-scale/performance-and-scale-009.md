# Quản lý bộ nhớ khi kiểm tra và lưu mẫu lỗi

## Mục tiêu học tập

Hoàn thành bài này, người học có thể:

1. Phân biệt **dữ liệu nguồn**, **trạng thái kiểm tra chất lượng**, **counters/sketches**, **mẫu bản ghi lỗi**, **hàng đợi ghi bền** và **kết quả đã công bố** trong ngân sách bộ nhớ.
2. Giải thích độ phức tạp bộ nhớ của kiểm tra từng record, xử lý theo batch/chunk, phép JOIN/reference lookup, DISTINCT/uniqueness và lấy mẫu lỗi.
3. Thiết kế pipeline kiểm tra **một lượt (single-pass)**, giới hạn số partitions đang mở và số lượng phần tử giữ trong heap thay vì giữ toàn bộ bản ghi lỗi trong `List`.
4. Định nghĩa ngân sách bộ nhớ gồm **giới hạn heap, trần record size, cache/reference state, exact-key state, sample bytes, writer queue, overhead và headroom cho GC**.
5. So sánh **first-K, reservoir sampling, hash-based bottom-K, priority sampling và stratified quotas**, nhận biết bias, khả năng tái lập, xáo trộn thứ tự và kịch bản dữ liệu lỗi hiếm.
6. Xây bộ lưu mẫu có giới hạn **theo source × rule**, có cardinality guard, identity và rank ổn định, giới hạn bytes, masking/privacy và quy trình lưu trữ có retention/TTL.
7. Phân biệt **giảm mẫu để tiết kiệm bộ nhớ** với **làm mất evidence**: mọi lỗi vẫn phải được đếm và giữ quarantine/audit pointer phù hợp, còn debug samples chỉ là một phần nhỏ.
8. Nhận biết điều kiện khi exact uniqueness trên stream không thể đạt bằng bộ nhớ hằng số và cần **partition-scoped state, TTL, state store, external sort hoặc approximate sketches có mô tả sai số**.
9. Thực hành **PostgreSQL** tổng hợp 12.000 synthetic events, tính bốn DQ rules, lấy top-K theo hash, đối chiếu counts và giải thích memory/sort implications.
10. Thực hành **Java 17** tạo sự kiện theo iterator, đếm lỗi, kiểm trùng trong phạm vi phân vùng, giữ bounded deterministic bottom-K và kiểm các golden tests.
11. Thiết kế backpressure, disk spill, checkpoint/restart, reconciliation, observability và bộ kiểm thử cho skew, huge payload, retry, late data, writer outage và low-volume cohorts.
12. Liên hệ bài với đầy đủ các chiều **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** của dịch vụ **DATA_QUALITY**.

## 1. Vấn đề: data quality đúng nhưng tiến trình hết bộ nhớ

Trong chương **Hiệu năng và quy mô**, một job DATA_QUALITY có thể kiểm tra rule hoàn toàn chính xác trên 100.000 records nhưng bị `OutOfMemoryError` ở 100 triệu records. Lý do thường không nằm ở công thức rule mà ở cách **materialize mọi record, gom mọi lỗi, giữ payload lớn, dựng nhiều bảng hash không hạn mức, hoặc dùng hàng đợi ghi mẫu không giới hạn**.

Tình huống điển hình:

> Pipeline orders kiểm 20 triệu events/giờ. Sau khi producer sai kiểu `amount_vnd`, error rate tăng từ 0,1% lên20%. Code gom mọi bản lỗi trong một `ArrayList<ErrorRecord>` để xuất JSON. Job từ vài trăm MB tăng lên nhiều GB, GC liên tục, rồi worker chết. Vì worker chết trước khi commit counters và checkpoint, dashboard lại trông như “không có lỗi”.

Có ít nhất ba sai lầm:
- **Không giới hạn số objects lỗi** khi error rate tăng đột biến.
- **Đồng nhất debug samples với toàn bộ lỗi cần kiểm toán**.
- **Không đảm bảo metric/quarantine/checkpoint được commit độc lập với năng lực lưu mẫu**.

Cách đúng: dùng state có giới hạn và làm rõ **đếm chính xác**, **lưu bằng chứng tối thiểu**, **lấy mẫu để điều tra** và **khôi phục** là những trách nhiệm riêng.

### 1.1. Ba quyết định phải tách

| Câu hỏi | Thành phần trả lời | Yêu cầu |
|---|---|---|
| Bao nhiêu bản vi phạm? | Counters/metric aggregation theo grain | Đủ, chính xác theo eligible population |
| Những bản nào cần giữ/quarantine/đối soát? | Durable event/manifest/error ledger | Không tùy tiện bỏ vì sample cap |
| Cho người điều tra xem mẫu nào? | **Bounded, redacted diagnostic sampler** | Có quota, không đại diện sai lệch, retention |
| Dữ liệu có đủ điều kiện công bố không? | DQ gates + evidence + business policy | Không lấy sample count thay failure count |

Từ việc sample chỉ có ba bản, **không** thể suy total violations bằng ba. Một source có thể có 67 late events và sample chỉ ba, trong khi metric vẫn cần đúng 67.

### 1.2. Mục tiêu tối ưu thực sự

Không chỉ là “ít heap hơn”. Hệ thống phải:
- Không làm sai numerator/denominator khi overload.
- Không thay đổi semantics của business key, watermark, timezone, rule version.
- Có bound dễ đo và kiểm chứng cho in-memory state.
- Có đường xử lý spill hoặc reject/hold đúng chính sách khi input vượt tài nguyên.
- Duy trì alert về sample drop, checkpoint lag, writer backlog và bộ nhớ.
- Không leak PII/secrets trong sample hoặc log.
- Không tạo **false PASS** khi monitor thất bại.
- Giữ khả năng tái lập bằng source offsets, partitions, manifest và versions.

## 2. Những loại bộ nhớ trong một job kiểm tra

### 2.1. Không nên gọi chung tất cả là “bộ nhớ của dữ liệu”

Một worker Java có thể tiêu thụ:

| Thành phần | Ví dụ | Giới hạn cần đặt |
|---|---|---|
| Input decoding | Byte buffers, compressed block, JSON parser | Max frame size, max nesting, chunk size |
| Một hoặc vài records đang xử lý | Event + schema/metadata | Max event payload, avoid duplicate copies |
| Rule state | Counts, null/invalid frequency, histograms | Max group cardinality, per-window eviction |
| Exact reference/cache | Key lookup, schema mapping | Entry/byte cap, LRU/TTL; cache miss không nghĩa invalid |
| Uniqueness state | HashSet keys, exact matching | Partition/window bound hoặc state store |
| Diagnostic samples | Error samples có redacted projection | **K per stratum, max strata, max bytes/sample** |
| Async writer queue | Pending sample/error pointers | Bounded queue, timeout/backpressure policy |
| Database query memory | Sort/hash/aggregate, temporary results | Query plan, work_mem, indexes, spill |
| Network/storage batch | Compressed output staging | Batch bytes và retry cap |
| JVM runtime overhead | Object headers, pointers, GC, metaspace | Heap headroom, native/off-heap budget |
| Thread stacks | Executor workers, parser threads | Thread concurrency limit |
| Snapshot/checkpoint buffers | State serialization, WAL | Incremental snapshots, max outstanding writes |

Cần theo dõi **peak RSS của process/container** bên cạnh `used heap`. Có thể heap dưới `-Xmx` nhưng container vẫn OOMKilled vì direct buffers, thread stacks, mmap hoặc page cache được tính vào giới hạn.

### 2.2. Công thức ngân sách sơ bộ

Một mô hình để thảo luận capacity:

\[
M_{\mathrm{process}}
\approx M_{\mathrm{heap}}+M_{\mathrm{direct}}
+M_{\mathrm{thread}}+M_{\mathrm{native}}+M_{\mathrm{mapping}}
\]

và trong heap:

\[
M_{\mathrm{heap,live}}
\lesssim M_{\mathrm{decode}}+
M_{\mathrm{active\_rules}}+
M_{\mathrm{key\_state}}+
M_{\mathrm{samples}}+
M_{\mathrm{writer\_queue}}+
M_{\mathrm{other}}.
\]

Dấu \(\lesssim\) nhấn mạnh đây là **mô hình có giả định**, không phải đo footprint chính xác. Object header, alignment, backing arrays, hash table load factor, GC và library caches phải được cộng headroom/đo thực tế.

### 2.3. Quản lý trần đồng thời, không chỉ trần mỗi object

Giả sử mỗi sample là tối đa256 bytes serialized. Nếu giữ tối đa3 sample cho **một source×rule**, nhưng source IDs đến từ input không kiểm soát và tăng thành1 triệu, bộ nhớ vẫn vô hạn.

Vì vậy cần cả:
- `MAX_SOURCES=3` trong fixture.
- `MAX_RULES=4`.
- `MAX_STRATA=MAX_SOURCES×MAX_RULES=12`.
- `K_PER_STRATUM=3`.
- `MAX_LIVE_SAMPLES=12×3=36`.
- `MAX_SERIALIZED_SAMPLE_BYTES=256`.

Khi đó giới hạn **dung lượng serialized sample projections**:

\[
B_{\mathrm{samples,serialized}}
\le 12\times3\times256
=\mathbf{9\,216\ bytes}.
\]

Đây **không phải** giới hạn thực tế của toàn bộ Java heap: sample objects còn strings, ranks, PriorityQueue arrays và overhead. Những con số trên là **giá trị giả lập để học cơ chế**, không phải mức cấu hình production.

### 2.4. Tính theo điều kiện xấu nhất chứ không chỉ trung bình

Nếu mỗi record bình thường có tỷ lệ lỗi 0,1%, ta dễ kiểm thử với một vài errors. Nhưng khi source đổi schema, 100% events có thể fail một rule. Với `List<Error>` không giới hạn:

\[
M_{\mathrm{unbounded}}=O(N_{\mathrm{bad}}).
\]

Với 12 strata và K cố định:

\[
M_{\mathrm{sample\_state}}=O(12K),
\]

bất kể \(N_{\mathrm{bad}}\) tăng thế nào, **miễn là stratum universe được giới hạn** và max sample payload được thực thi. Đếm violations vẫn đi trên toàn bộ records.

## 3. Chọn grain/state lifetime cho rule trước khi tối ưu

### 3.1. State sống bao lâu?

| DQ rule | Có thể xử lý O(1) mỗi record? | Trạng thái cần giữ |
|---|---|---|
| Validity field type | Có | Counters, rule/schema version |
| Attribute completeness | Có | Seen/missing counters trên eligible physical rows |
| Expected-key coverage | Không chỉ từ physical rows | Manifest expected keys / join state |
| Basic timeliness | Có nếu clocks có sẵn | Event/ingest time và per-window counters |
| Accuracy với ledger | Cần reference | External lookup/cache có version và bounded concurrency |
| Consistency cross-field | Thường có | Một record và rule counters |
| Cross-source consistency | Không đơn thuần | Join/window/reference state |
| Exact uniqueness trong window | Cần nhớ keys hoặc external state | O(distinct keys in window) nếu HashSet |
| Exact uniqueness mọi lịch sử | Không thể hằng số với key space vô hạn | Persistent index/state store / external sort |
| Distinct estimation | Có thể dùng approximate sketch | Sai số/false-positive contract rõ |

**Không** quảng cáo exact uniqueness “O(1) memory” nếu chỉ chuyển một `HashSet` sang object cache không giới hạn. Cần nêu nơi state thực sự được lưu: heap, RocksDB/state store, index phía database hoặc local spill.

### 3.2. Windowed state và eviction

Trong bài thực hành:
- Một **partition = source × window**, có đúng1.000 physical events.
- Exact duplicate check dùng một `HashSet` chỉ cho partition hiện tại.
- Khi kết thúc partition và chốt counters, set được bỏ/reuse.
- Tại mọi thời điểm chỉ có **một partition active**.
- DQ counters sau đó chuyển vào bảng tổng hợp nhỏ, không lưu toàn bộ physical rows.

Trong production, nhiều partitions có thể xử lý đồng thời; phải tính:

\[
M_{\mathrm{key\_state}}
\approx P_{\mathrm{active}}\times
N_{\mathrm{unique/window}}\times
B_{\mathrm{entry,heap}}
\]

với \(P_{\mathrm{active}}\) là số partition đang mở. Nếu tăng parallelism gấp4 mà không tăng tổng memory budget, áp lực heap có thể tăng gần tuyến tính ở phần state.

### 3.3. Eviction có nghĩa nghiệp vụ

Không được clear key state ngay khi batch parser hết buffer nếu window chưa FINAL và còn late arrivals/replay. Cần:
1. Định nghĩa window theo event time và watermark.
2. Duy trì state cho allowed lateness.
3. Đóng/evict chỉ khi thỏa finality contract.
4. Late events sau eviction có chính sách **retraction/restate/reject/quarantine**, không âm thầm đếm thành dữ liệu mới.
5. Lưu source offsets/checkpoints và danh tính phiên bản state.
6. Kiểm idempotency của downstream publish.

## 4. Tại sao lưu tất cả mẫu lỗi là thiết kế rủi ro?

### 4.1. Lỗi phổ biến

~~~java
// Minh họa anti-pattern, KHÔNG dùng cho dữ liệu lớn.
List<String> everyBadPayload = new ArrayList<>();
for (String payload : unboundedInput) {
    if (!isValid(payload)) {
        everyBadPayload.add(payload);
    }
}
~~~

Memory không chỉ là bytes của JSON string: còn reference arrays, backing byte/char arrays, nested deserialized objects, retained parser buffers và GC. Ngoài bộ nhớ, giữ raw PII trong error samples có thể vi phạm mục đích xử lý và retention policy.

### 4.2. Bốn sản phẩm đầu ra cần thiết

1. **Counters/metrics:** tổng eligible, passed, failed theo dataset/rule/window. Có cơ chế commit/replay.
2. **Error evidence ledger:** source event ID, snapshot/offset, rule ID, reason, revision, manifest/reference pointer; cần bền khi legal/financial/audit yêu cầu, **không bị cap của debug sampler chi phối**.
3. **Diagnostic samples:** redacted/size-limited, số lượng nhỏ, giúp kỹ sư hiểu lỗi. Có sample selection policy và retention.
4. **Incident/consumer decision:** severity, data owner, hard gates, publication status, correction progress.

Đừng biến sampler thành nơi duy nhất chứa bằng chứng. Khi lỗi đột biến và sampler bỏ bớt candidates, phải tăng `sample_candidates_seen`/`sample_not_retained` counters, còn **total rule failures** không giảm.

### 4.3. Trì hoãn việc dựng payload mẫu

Trong vòng lặp kiểm tra:
- Trước tiên tính flags/required counters.
- Chỉ với candidate lỗi mới cần tính sample rank.
- Chỉ khi rank có cơ hội vào top-K mới dựng projection/redaction (nếu có thể).
- Từ chối payload quá cỡ ngay ở parser/gateway theo contract, không cố tạo một string khổng lồ để ghi log.
- Nêu rõ khi redaction lỗi: **không ghi raw**, trả trạng thái SAMPLE_REDACTION_FAILED và báo operator.

Đây là tối ưu theo allocation path. Nếu tạo một object/error JSON cho **mọi** lỗi trước khi xét cap, hệ thống vẫn có thể tạo garbage cực lớn dù live heap được giữ nhỏ.

## 5. Phương pháp chọn mẫu lỗi và thiên lệch

### 5.1. First-K: dễ viết, khó đại diện

Giữ ba lỗi đầu của mỗi rule/source:

~~~text
if sample_count[stratum] < 3:
    keep(redacted_error)
else:
    increment(rejected_by_sample_cap)
~~~

Ưu điểm: không cần rank/PRNG, ổn định theo input order, rẻ. Nhược: nếu file được sắp theo event time/partition, samples chỉ phản ánh đầu kỳ; lỗi mới xuất hiện sau có thể không được thấy. **First-K không là random sample**.

Dùng First-K khi mục tiêu “mẫu đầu tiên để debug”, **không** quảng cáo nó đại diện phân phối lỗi.

### 5.2. Reservoir sampling Algorithm R

Với một stratum có số lỗi \(n\) chưa biết và quota K:
1. Giữ K lỗi đầu.
2. Khi gặp lỗi thứ \(i>K\), chọn một số nguyên đều trong \([1,i]\).
3. Nếu số đó \(\le K\), thay sample tại vị trí đã chọn.
4. Nếu không, bỏ candidate.

Với giả định nguồn ngẫu nhiên đúng:

\[
P(\text{mỗi lỗi được giữ})=\frac{K}{n}.
\]

Reservoir có bộ nhớ O(K), **nhưng kết quả phụ thuộc thứ tự và RNG seed**. Khi replay với chunking/parallelism khác, kết quả có thể thay đổi; muốn tái lập phải lưu seed và stream order.

### 5.3. Bottom-K theo hash ổn định (bài thực hành)

Với mỗi sample identity ổn định \(id\), rank:

\[
r(id)=H(\mathrm{seedVersion}\parallel
\mathrm{source}\parallel\mathrm{rule}\parallel
\mathrm{window}\parallel id).
\]

Giữ **K ranks nhỏ nhất** trong mỗi source×rule. Nếu hash phân bố gần đều và IDs không thao túng rank, mẫu gần tương đương một random subset, không phụ thuộc thứ tự duyệt. Hai chunk có thể merge bằng cách lấy bottom-K của hợp các local bottom-K.

**Điều kiện**:
- Sample identity phân biệt physical deliveries/revisions; không dùng một business key cho nhiều deliveries khác nhau rồi ghi đè.
- Hash/salt/canonical encoding giống nhau ở mọi worker.
- Có tie-break ổn định (hash collision hoặc trùng ID).
- Không cho input cung cấp untrusted custom stratum để tăng cardinality vô hạn.
- Dùng **keyed HMAC** trong môi trường có adversarial inputs hoặc cần chống suy đoán; hash trần/public seed **không** là ẩn danh hóa.
- Không chọn samples theo `ORDER BY event_at LIMIT 3` rồi tuyên bố gần ngẫu nhiên.

### 5.4. Quota theo stratum và global budget

Nếu một source phát 100.000 lỗi, source khác chỉ ba lỗi, global bottom-K=3 trên toàn bộ tập thường bỏ lỡ source nhỏ. Stratification giúp giữ:
- K=3 cho từng source×rule.
- Quy tắc ưu tiên CDE/high severity có thể khác, **nhưng phải version hóa quota**.
- Trần tổng số strata và samples để giữ memory bound.
- Mỗi stratum có `candidates_seen` và `samples_retained`, để báo sampling fraction.
- Có lịch cắt window/TTL, không tạo một reservoir tích lũy vô hạn nhiều năm.

**Không** gọi một mẫu 3/1000 cho rule hiếm là “đại diện tất cả lỗi toàn doanh nghiệp”; nó là mẫu có điều kiện trên stratum, selection probability phụ thuộc số lỗi trong stratum.

### 5.5. Nếu muốn sample cả lỗi hiếm và lỗi mới

Một giải pháp thực tế là chia ngân sách thành:
- Deterministic bottom-K đại diện tương đối ổn định.
- K nhỏ dành cho **first/new reason code** hoặc new schema version.
- K nhỏ cho **recent window** khi điều tra sự cố.
- Quota critical rules riêng theo priority.

Nhưng mỗi tầng phải **được cộng vào global cap**. Nếu cứ thêm “vài samples đặc biệt” ngoài hạn mức, memory không còn bounded.

## 6. Mẫu lỗi không được mang dữ liệu nhạy cảm thô

### 6.1. Chỉ lưu projection tối thiểu

Một diagnostic sample hữu ích thường chỉ cần:

~~~json
{
  "dataset": "orders",
  "window": 2,
  "rule_id": "INVALID_TYPE",
  "finding_code": "AMOUNT_JSON_STRING",
  "event_token": "synthetic_orders_w2_e0019",
  "source_offset": "simulated:orders:w2:19",
  "rule_version": "dq-fixture-v1",
  "observed_type": "string"
}
~~~

Trong ví dụ, `event_token` là định danh tổng hợp **không chứa PII**. Production không được lưu trực tiếp customer email, phone, payment data, auth headers, free-text body hay raw IDs khi không có căn cứ. Nếu cần token ổn định, dùng HMAC có khóa được quản lý, không dùng hash public đoán được.

### 6.2. Một mẫu có thể nhỏ ở wire nhưng lớn trong heap

Giả sử JSON serialized có 160 bytes. Java object có thể chứa:
- 6 trường String references và bản thân String objects.
- Byte/char arrays, rank hash, queue node.
- Một ít metadata phụ cho sample ID, rule, timestamps.
- Một bản sao cho logger và một bản sao cho writer nếu code không cẩn thận.

Vì vậy:
- Đo bằng allocation profiler/JFR/JMH trong môi trường thực.
- Bật giới hạn UTF-8 bytes của projection khi serialize.
- Không dựa vào `String.length()` làm số bytes UTF-8 (ký tự đa byte).
- Dùng pooled buffers, tránh giữ reference vào buffer raw có kích thước lớn.
- Sau serialization, không giữ cả parsed tree và original JSON nếu không cần.

### 6.3. Trần bytes, overflow và quyền truy cập

Policy minh họa: 256 UTF-8 bytes cho **projection sample**, tối đa36 samples. Nếu projection lớn hơn:
1. Dùng whitelist fields và giá trị mô tả đã redacted.
2. Cắt trường mô tả nếu policy cho phép, bảo đảm UTF-8 validity và ghi `TRUNCATED`.
3. Nếu không thể bảo toàn ý nghĩa/ẩn dữ liệu, **bỏ sample** và ghi lỗi projection.
4. Không cắt raw source record và giả đó là đủ evidence cho correction.
5. Ghi audit quyền người xem; retention/delition theo quy định phù hợp.

Security và privacy cần enforcement ở serializer, store, API và logs; chỉ khuyến cáo trong tài liệu là không đủ.

## 7. Six DQ dimensions và bộ nhớ của từng phép kiểm

| Chiều | Phép đo chuẩn | Yếu tố khiến bộ nhớ tăng |
|---|---|---|
| **Đầy đủ** | Có đủ expected keys / required fields không? | Manifest expected IDs, joining source/reference |
| **Hợp lệ** | Đúng type, format, enum, range? | Deserialization trees, regex/backtracking, schema lookup |
| **Chính xác** | Đúng ledger/source-of-truth? | Reference index, random lookup cache, join/sort state |
| **Nhất quán** | Cross-field/source constraints? | Multi-stream buffered joins, state TTL |
| **Duy nhất** | Duplicate business key? | Exact seen-key sets, idempotency ledger |
| **Kịp thời** | Event vs ingest/availability deadline? | Out-of-order buffer, watermarks, window state |

Một kiến trúc streaming tốt **không bắt buộc** tất cả chiều được kiểm bằng bộ nhớ hằng số. Nó phải chỉ ra **chi phí của state chính xác**, khi nào externalize, và khi nào kết quả chỉ approximate.

### 7.1. Độ đầy đủ theo attribute khác expected-key coverage

Trong fixture, rule `MISSING_FIELD` đếm record vật lý thiếu attribute bắt buộc:

\[
attribute\_completeness =
1-\frac{missing\_field}{observed\_physical}.
\]

Không suy từ đó rằng mọi **expected source event ID** đều có. Expected-key coverage phải dùng manifest keys độc lập và duplicate-aware matching:

\[
key\_coverage=
\frac{matched\_distinct\_expected\_keys}{expected\_keys}.
\]

Đây là hai phép đo của cùng chiều nhưng **khác grain và state requirements**.

### 7.2. Exact uniqueness có lower bound về thông tin

Nếu phải biết một key bất kỳ đã thấy trong **mọi sự kiện lịch sử** hay chưa, bộ kiểm cần lưu một lượng thông tin phụ thuộc số distinct keys (hoặc truy vấn một kho persistent). Một `Bloom filter` có thể giới hạn bộ nhớ và loại nhanh **certain negatives**, nhưng có false positives; không được coi Bloom hit là duplicate được chứng minh khi không xác minh bằng exact store.

Một `HyperLogLog` giúp ước lượng số distinct với sai số, **không** xác định đúng event nào trùng để quarantine. Mỗi approximate structure phải đi kèm error/FP rate và quyết định nghiệp vụ về việc có được dùng cho hard gate không.

## 8. Bộ dữ liệu vàng: 12.000 sự kiện và 12 partitions

### 8.1. Hợp đồng dữ liệu giả lập

- Sources: `orders`, `customers`, `inventory`.
- Windows/partitions: `W0, W1, W2, W3` (bốn cửa sổ độc lập, đã FINAL trong fixture).
- Mỗi source×window có **1.000 physical deliveries** → tổng **3×4×1000=12.000**.
- Bốn rules: `INVALID_TYPE`, `MISSING_FIELD`, `DUPLICATE_KEY`, `LATE_EVENT`.
- Một record có thể bị nhiều rules trong thực tế; **fixture được cố ý bố trí vùng index không giao nhau** để minh họa counts.
- Số mẫu diagnostic: tối đa **K=3 per source×rule**, tối đa12 strata và36 slots.
- Sample summary serialized tối đa256 bytes; theoretical total projection ≤9.216 bytes, **không tính heap overhead**.
- Một exact set business keys phục vụ **một partition đang xử lý**, rồi giải phóng; không dùng set toàn stream.
- Không có source reference chính xác/consistency cross-source; hai chiều **accuracy/consistency** chưa được đánh giá trong fixture này (không được gán 100%).
- Identity của physical delivery khác business key; khi replay, physical ID/offset/revision phải được quản lý riêng.

### 8.2. Bảng giá trị lỗi theo source × window

| Source | Window | Observed | INVALID_TYPE | MISSING_FIELD | DUPLICATE_KEY | LATE_EVENT |
|---|---|---:|---:|---:|---:|---:|
| orders | W0 | 1.000 | 2 | 0 | 0 | 10 |
| orders | W1 | 1.000 | 5 | 1 | 2 | 12 |
| orders | W2 | 1.000 | 20 | 2 | 4 | 30 |
| orders | W3 | 1.000 | 3 | 0 | 1 | 15 |
| customers | W0 | 1.000 | 1 | 3 | 0 | 5 |
| customers | W1 | 1.000 | 1 | 2 | 1 | 6 |
| customers | W2 | 1.000 | 2 | 5 | 1 | 8 |
| customers | W3 | 1.000 | 2 | 4 | 2 | 4 |
| inventory | W0 | 1.000 | 4 | 0 | 1 | 8 |
| inventory | W1 | 1.000 | 6 | 0 | 1 | 14 |
| inventory | W2 | 1.000 | 8 | 1 | 3 | 25 |
| inventory | W3 | 1.000 | 5 | 0 | 1 | 9 |

Các counts đều là **số lỗi theo rule**, không phải tổng distinct records lỗi nếu có overlap trong dữ liệu khác.

### 8.3. Tổng số vàng

| Source | Physical rows | Invalid | Missing attribute | Duplicate business key | Late |
|---|---:|---:|---:|---:|---:|
| orders | 4.000 | 30 | 3 | 7 | 67 |
| customers | 4.000 | 6 | 14 | 4 | 23 |
| inventory | 4.000 | 23 | 1 | 6 | 56 |
| **Tổng** | **12.000** | **59** | **18** | **17** | **146** |

Tổng **240 rule-failure observations**. Trong fixture riêng này, các index phát sinh rule khác nhau không giao nhau, do đó cũng có 240 physical delivery instances bị ít nhất một lỗi; nhưng **không khái quát 240 distinct cho production** nếu một event fail nhiều rules.

### 8.4. Giới hạn mẫu trong fixture

Một source×rule được giữ tối đa ba samples. Tổng lỗi từng stratum đều ít nhất ba **ngoại trừ inventory×MISSING_FIELD chỉ có1 lỗi**.

| Source | Invalid samples | Missing samples | Duplicate samples | Late samples | Tổng samples |
|---|---:|---:|---:|---:|---:|
| orders | 3 | 3 | 3 | 3 | 12 |
| customers | 3 | 3 | 3 | 3 | 12 |
| inventory | 3 | **1** | 3 | 3 | 10 |
| **Tổng** | **9** | **7** | **9** | **9** | **34** |

Vì vậy:
- **Max slots=36**, nhưng **actual retained=34**, không phải36.
- **Candidates seen=240**, retained34, không retained206.
- Sample data ≤**34×256=8.704 bytes serialized**.
- Giới hạn lý thuyết mọi slots vẫn **9.216 bytes**.
- Sample cap không hề làm giảm tổng 240 rule failures.

### 8.5. Cách tạo synthetic duplicates chính xác

Trong mỗi partition, cho `D=duplicate_count`:
- Ordinals `50..(50+D−1)` tạo keys `K50..`.
- Ordinals `100..(100+D−1)` **dùng lại chính các business keys tương ứng** thay vì `K100..`.
- Các ordinals còn lại dùng `K<ordinal>`.

Exact seen-key set gặp mỗi key nguồn một lần, rồi thấy thêm lần thứ hai cho các ordinals100.. nên duplicate count đúng D. Với D tối đa4, các key ranges không giao với invalid indexes0..19, missing ở cuối window và late indexes300.., nên các error families không overlap trong fixture.

### 8.6. Synthetic error predicates để tái tạo

Với each source/window:
- INVALID_TYPE nếu `index < invalid_count`.
- MISSING_FIELD nếu `index >= 1000-missing_count`.
- DUPLICATE_KEY nếu business key đã có trong seen-set (không dựa chỉ vào index).
- LATE_EVENT nếu `300 <= index < 300+late_count`.

Các rule dùng một event object tạm thời, không giữ toàn bộ 12.000 events. Predicate có thể được thực hiện theo SQL/Java đúng với bảng số đếm.

## 9. Những chỉ số phải đo khi tối ưu bộ nhớ

| SLI/metric | Grain/định nghĩa | Lý do |
|---|---|---|
| `processed_records_total` | Source/window/run | Denominator/checkpoint progress |
| `dq_failures_total{rule}` | Source/rule/window | Không phụ thuộc sample cap |
| `diagnostic_sample_candidates_total` | Source/rule | Tỷ lệ lỗi được đưa vào sampler |
| `diagnostic_samples_retained` | Source/rule | Quota thực tế |
| `diagnostic_sample_not_retained_total` | Source/rule | Cap/rank, không là error lost |
| `sample_projection_rejected_total` | Rule/reason | Oversize/redaction fail |
| `sample_writer_queue_depth` | Worker | Backpressure |
| `sample_writer_lag_seconds` | Worker/target | Diagnostic latency |
| `sample_writer_dropped_total` | Reason/priority | Phải tách với DQ failures |
| `exact_key_state_entries` | Partition/worker | Uniqueness RAM/TTL |
| `active_partition_count` | Worker | State multiplication |
| `heap_used_after_gc_bytes` | Worker | Trend live heap (không đo mọi record) |
| `jvm_allocated_bytes_rate` | Worker | GC pressure/cost |
| `container_memory_working_set_bytes` | Pod/process | OOM ngoài heap |
| `gc_pause_p95_seconds` | Instance | Latency/timeouts |
| `checkpoint_age_seconds` | Worker | Replay/coverage impact |
| `spill_bytes_total` | Worker/job | Khi state chuyển sang disk |
| `late_events_after_finalization_total` | Source/window | Window restatement correctness |
| `quality_evidence_final_coverage` | Windows | Monitor downtime không là data pass |
| `error_ledger_write_failures_total` | Source/run | Bảo vệ audit evidence |

Một SLO về memory nên đi kèm SLO chất lượng của phép đo: worker ổn định nhưng **mất 40% error count** khi áp lực memory là thất bại. Metric cardinality cũng phải bị chặn: không gắn `event_id, raw_error, user_id` làm labels monitoring vì có thể nổ số time series.

## 10. Kiến trúc tham khảo: kiểm đúng, lấy mẫu nhỏ và ghi bền

~~~mermaid
flowchart TD
    A["Source partitions / bounded chunks"] --> B{"Frame size / parse guard"}
    B -->|Too large| Q["Quarantine pointer + resource error"]
    B -->|OK| C["Record-level DQ rules"]
    C --> D["Exact counters by source / rule / window"]
    C --> E["Bounded key state + watermark"]
    C --> F["Error ledger pointer / stable ID"]
    C --> G["Whitelisted stratum + deterministic rank"]
    G --> H["Top K per source-rule, global cap"]
    H --> I["Redacted projection <= byte cap"]
    I --> J["Bounded writer queue"]
    J --> K["Durable sample store + TTL"]
    J -->|Backpressure/failure| L["Error metrics + retry/hold policy"]
    D --> M["Checkpoint + metric reconciliation"]
    E --> M
    F --> N["Durable audit/quarantine, independent of sample cap"]
    M --> O["Quality gates / dashboards"]
    K --> P["Diagnostic sample viewer, RBAC"]
    L --> O
~~~

**Quan trọng:** Nếu error ledger là điều kiện bắt buộc cho auditing, ghi thất bại phải làm pipeline **fail/hold/retry đúng chính sách**, không “tiếp tục bình thường vì samples còn đủ”. Diagnostic sample writer có thể được giảm ưu tiên hơn metric/evidence ledger, nhưng sample losses phải được đếm minh bạch.

## 11. PostgreSQL: tái tạo 12.000 sự kiện không cần nạp raw files

### 11.1. Định nghĩa dữ liệu và mọi giả định

Các truy vấn hướng tới **PostgreSQL 14+**, chạy theo thứ tự trong **cùng một session**, sử dụng `TEMP TABLE/VIEW`. Không cần schema production; mọi dữ liệu được sinh giả lập.

Bảng cấu hình có **12 rows** (3 sources×4 windows). Cột lỗi là **kỳ vọng tham chiếu**, không phải kết quả đã kiểm; ta sẽ sinh event-level từ cấu hình và đo lại để phát hiện sai lệch.

~~~sql
CREATE TEMP TABLE dq_mem_fixture (
    source_id TEXT NOT NULL
      CHECK (source_id IN ('orders','customers','inventory')),
    window_id INTEGER NOT NULL
      CHECK (window_id BETWEEN 0 AND 3),
    expected_events INTEGER NOT NULL
      CHECK (expected_events=1000),
    observed_events INTEGER NOT NULL
      CHECK (observed_events=1000),
    invalid_n INTEGER NOT NULL
      CHECK (invalid_n BETWEEN 0 AND 50),
    missing_n INTEGER NOT NULL
      CHECK (missing_n BETWEEN 0 AND 50),
    duplicate_n INTEGER NOT NULL
      CHECK (duplicate_n BETWEEN 0 AND 20),
    late_n INTEGER NOT NULL
      CHECK (late_n BETWEEN 0 AND 50),
    PRIMARY KEY (source_id,window_id)
);

INSERT INTO dq_mem_fixture (
    source_id,window_id,expected_events,observed_events,
    invalid_n,missing_n,duplicate_n,late_n
)
VALUES
  ('orders',0,1000,1000,2,0,0,10),
  ('orders',1,1000,1000,5,1,2,12),
  ('orders',2,1000,1000,20,2,4,30),
  ('orders',3,1000,1000,3,0,1,15),
  ('customers',0,1000,1000,1,3,0,5),
  ('customers',1,1000,1000,1,2,1,6),
  ('customers',2,1000,1000,2,5,1,8),
  ('customers',3,1000,1000,2,4,2,4),
  ('inventory',0,1000,1000,4,0,1,8),
  ('inventory',1,1000,1000,6,0,1,14),
  ('inventory',2,1000,1000,8,1,3,25),
  ('inventory',3,1000,1000,5,0,1,9);
~~~

Mục tiêu: **không tạo bảng 12.000 raw JSON records** chỉ để minh họa. `generate_series` cung cấp các ordinals cho từng partition. Trong hệ thống thật, cần đọc nguồn bằng streaming/cursor thích hợp, không materialize toàn bộ ở application heap.

### 11.2. Sinh event stream từ 12 hàng cấu hình

~~~sql
CREATE TEMP VIEW dq_mem_synthetic_events AS
SELECT
    f.source_id,
    f.window_id,
    g.ordinal,
    f.source_id || ':W' || f.window_id
      || ':E' || lpad(g.ordinal::TEXT,4,'0')
        AS delivery_id,
    CASE
      WHEN g.ordinal>=100
       AND g.ordinal<100+f.duplicate_n
        THEN 'K'||(g.ordinal-50)::TEXT
      ELSE 'K'||g.ordinal::TEXT
    END AS business_key,
    (g.ordinal<f.invalid_n) AS invalid_type,
    (g.ordinal>=f.observed_events-f.missing_n)
      AS missing_field,
    (
      g.ordinal>=300
      AND g.ordinal<300+f.late_n
    ) AS late_event
FROM dq_mem_fixture AS f
CROSS JOIN LATERAL
  generate_series(0,f.observed_events-1)
    AS g(ordinal);
~~~

- `delivery_id` là định danh **physical delivery** của dữ liệu giả lập.
- `business_key` biểu diễn khóa nghiệp vụ có thể trùng trong cùng source×window.
- `invalid_type, missing_field, late_event` là predicates minh họa; trong production chúng xuất phát từ schema/field checks và timestamps thật.
- Mỗi `source_id,window_id,ordinal` chỉ xuất hiện một lần trong fixture.
- Không giả mọi real-world duplicate đều là retry của cùng physical delivery; cần stable event ID, revision và source offsets.

### 11.3. Exact duplicate detection bằng window function

~~~sql
CREATE TEMP VIEW dq_mem_flags AS
SELECT
    e.*,
    (
      ROW_NUMBER() OVER (
        PARTITION BY
          source_id,window_id,business_key
        ORDER BY ordinal
      ) > 1
    ) AS duplicate_key
FROM dq_mem_synthetic_events AS e;
~~~

Câu này chọn occurrence đầu của mỗi business key làm **không duplicate**, các occurrence sau là duplicates. Trong production, phải định nghĩa precedence theo event time/source commit/revision, không tùy tiện chọn `ordinal` nếu nó không phải thứ tự đáng tin.

**Quan trọng về bộ nhớ SQL:** `ROW_NUMBER() OVER ... ORDER BY` có thể gây SORT/WindowAgg theo toàn bộ các events. PostgreSQL có thể sử dụng `work_mem` và spill ra temporary files khi cần, **không bảo đảm O(1) memory** chỉ vì query dùng view. Kiểm `EXPLAIN (ANALYZE, BUFFERS, SETTINGS)` ở môi trường kiểm thử với kích thước đại diện và giám sát temp bytes/disk.

### 11.4. Count chính xác theo source×window

~~~sql
CREATE TEMP VIEW dq_mem_metrics AS
SELECT
    source_id,window_id,
    COUNT(*) AS observed,
    COUNT(*) FILTER (WHERE invalid_type)
      AS invalid_count,
    COUNT(*) FILTER (WHERE missing_field)
      AS missing_count,
    COUNT(*) FILTER (WHERE duplicate_key)
      AS duplicate_count,
    COUNT(*) FILTER (WHERE late_event)
      AS late_count
FROM dq_mem_flags
GROUP BY source_id,window_id;
~~~

So với expected configuration:

~~~sql
SELECT
    f.source_id,f.window_id,
    f.observed_events,m.observed,
    f.invalid_n,m.invalid_count,
    f.missing_n,m.missing_count,
    f.duplicate_n,m.duplicate_count,
    f.late_n,m.late_count
FROM dq_mem_fixture AS f
JOIN dq_mem_metrics AS m
  ON m.source_id=f.source_id
 AND m.window_id=f.window_id
ORDER BY f.source_id,f.window_id;
~~~

Bảng này phải cho **12 hàng**, mỗi cặp expected/actual bằng nhau. Không dùng `COUNT(*)` của một JOIN khác để thay input population mà không kiểm row multiplication.

## 12. PostgreSQL: error events, stratum quotas và deterministic samples

### 12.1. Phân một record thành nhiều rule-failure observations

~~~sql
CREATE TEMP VIEW dq_mem_error_events AS
SELECT
    f.source_id,
    f.window_id,
    f.ordinal,
    f.delivery_id,
    f.business_key,
    errors.rule_id,
    f.source_id || '|' || errors.rule_id
      || '|' || f.window_id || '|' || f.ordinal
        AS sample_identity
FROM dq_mem_flags AS f
CROSS JOIN LATERAL (
  VALUES
    ('INVALID_TYPE'::TEXT,f.invalid_type),
    ('MISSING_FIELD'::TEXT,f.missing_field),
    ('DUPLICATE_KEY'::TEXT,f.duplicate_key),
    ('LATE_EVENT'::TEXT,f.late_event)
) AS errors(rule_id,is_bad)
WHERE errors.is_bad;
~~~

Mỗi physical event có thể phát nhiều hàng `rule_id` nếu vi phạm nhiều rules; đó là **điểm mạnh** để đếm per-rule, nhưng cần `COUNT(DISTINCT delivery_id)` khi hỏi số physical deliveries lỗi. Trong fixture, các predicates được bố trí không giao nhau.

### 12.2. Metric totals không phụ thuộc sample cap

~~~sql
SELECT
    rule_id,
    COUNT(*) AS rule_failure_observations
FROM dq_mem_error_events
GROUP BY rule_id
ORDER BY rule_id;
~~~

Kỳ vọng:

~~~text
DUPLICATE_KEY  17
INVALID_TYPE   59
LATE_EVENT    146
MISSING_FIELD  18
TOTAL         240
~~~

Tổng dòng TOTAL là phép cộng các rule totals, không phải một hàng tự xuất hiện từ truy vấn.

### 12.3. Hash-rank lấy bottom-K theo source×rule

Trong ví dụ SQL dùng `md5` **chỉ để xếp thứ tự mô phỏng** không có bảo đảm bảo mật. Không dùng MD5 làm token ẩn danh hóa hay MAC; production nên cân nhắc HMAC-SHA256 với key được quản lý, seed versioned và ranking library đồng nhất ở các worker.

~~~sql
CREATE TEMP VIEW dq_mem_ranked_errors AS
SELECT
    e.*,
    md5(
      'dq-mem-seed-v1|' || e.source_id || '|'
      || e.rule_id || '|' || e.window_id || '|'
      || e.ordinal
    ) AS sample_rank_hash,
    ROW_NUMBER() OVER (
      PARTITION BY e.source_id,e.rule_id
      ORDER BY
        md5(
          'dq-mem-seed-v1|' || e.source_id
          || '|' || e.rule_id || '|'
          || e.window_id || '|' || e.ordinal
        ),
        e.window_id,
        e.ordinal
    ) AS sampling_rank
FROM dq_mem_error_events AS e;
~~~

- Giữ ba hashes nhỏ nhất ở mỗi source×rule.
- Tie-break `window_id,ordinal` tránh kết quả không xác định khi rank hash bằng nhau.
- Mẫu được chọn **toàn bộ bốn windows** trong một source×rule, không mặc định ba mỗi window.
- Nếu production cần mẫu mỗi window, stratum phải thêm window và **tính lại max strata ×K**.
- SQL `ROW_NUMBER` có thể phải sort **toàn bộ error candidates**, khác Java bounded-heap ở mục sau; không tuyên bố truy vấn này O(K) RAM.

### 12.4. Chỉ giữ sample redacted projection có trần bytes

~~~sql
CREATE TEMP VIEW dq_mem_samples AS
WITH candidates AS (
  SELECT
      source_id,window_id,ordinal,delivery_id,
      rule_id,sample_rank_hash,
      jsonb_build_object(
        'source',source_id,
        'window',window_id,
        'rule',rule_id,
        'event_token',delivery_id,
        'sample_rank',sample_rank_hash
      ) AS redacted_projection
  FROM dq_mem_ranked_errors
  WHERE sampling_rank<=3
)
SELECT
    *,
    octet_length(redacted_projection::TEXT)
      AS projection_utf8_bytes
FROM candidates
WHERE octet_length(redacted_projection::TEXT)<=256;
~~~

Các IDs/payloads ở đây **hoàn toàn synthetic và không chứa dữ liệu cá nhân**. Trong production, dùng whitelist projection và tokenization/authorization trước khi serialize; không lấy nguyên field từ payload có thể chứa PII.

Điều kiện `octet_length(...)<=256` chỉ giữ trong demo; nếu sample vượt trần cần increment `sample_projection_rejected_total` và không lặng lẽ coi nó là sample đã ghi. Ngoài ra, sample bytes không bao gồm metadata của database rows, WAL, index hoặc heap object Java.

### 12.5. Golden retention counts

~~~sql
SELECT
    source_id,rule_id,
    COUNT(*) AS retained_samples
FROM dq_mem_samples
GROUP BY source_id,rule_id
ORDER BY source_id,rule_id;
~~~

Kỳ vọng tổng **34 samples** theo nguồn:
- orders: 3+3+3+3=12.
- customers: 3+3+3+3=12.
- inventory: 3+1+3+3=10.

Nếu projection byte cap lọc mất một candidate, sample retained có thể nhỏ hơn quota. **Không được bổ sung một candidate ở rank4 mà không có selection/redaction policy rõ**. Trong fixture, fields đều ngắn nên projection hợp lệ.

### 12.6. Đối chiếu sample với errors

~~~sql
WITH per_stratum AS (
  SELECT
      source_id,rule_id,
      COUNT(*) AS failures
  FROM dq_mem_error_events
  GROUP BY source_id,rule_id
), retained AS (
  SELECT
      source_id,rule_id,
      COUNT(*) AS kept
  FROM dq_mem_samples
  GROUP BY source_id,rule_id
)
SELECT
    p.source_id,p.rule_id,p.failures,
    COALESCE(r.kept,0) AS samples_retained,
    p.failures-COALESCE(r.kept,0)
      AS failures_not_in_diagnostic_sample
FROM per_stratum AS p
LEFT JOIN retained AS r
  ON r.source_id=p.source_id
 AND r.rule_id=p.rule_id
ORDER BY p.source_id,p.rule_id;
~~~

Tổng `failures_not_in_diagnostic_sample=206`. Những **206** này **không phải số lỗi bị bỏ kiểm**, chỉ là các rule-failure observations không được giữ trong diagnostic sample.

## 13. SQL: các khẳng định vàng về tổng và trần mẫu

### 13.1. Không có khác biệt giữa metric và fixture

~~~sql
WITH mismatches AS (
  SELECT
    f.source_id,f.window_id
  FROM dq_mem_fixture AS f
  LEFT JOIN dq_mem_metrics AS m
    ON m.source_id=f.source_id
   AND m.window_id=f.window_id
  WHERE m.source_id IS NULL
     OR m.observed IS DISTINCT FROM
        f.observed_events
     OR m.invalid_count IS DISTINCT FROM f.invalid_n
     OR m.missing_count IS DISTINCT FROM f.missing_n
     OR m.duplicate_count IS DISTINCT FROM f.duplicate_n
     OR m.late_count IS DISTINCT FROM f.late_n
)
SELECT * FROM mismatches
ORDER BY source_id,window_id;
~~~

Kỳ vọng **0 rows**.

### 13.2. Test sample cap cho mọi stratum

~~~sql
SELECT
  source_id,rule_id,COUNT(*) AS kept
FROM dq_mem_samples
GROUP BY source_id,rule_id
HAVING COUNT(*)>3;
~~~

Kỳ vọng **0 rows**.

### 13.3. Test global sample cap và total event conservation

~~~sql
WITH events AS (
  SELECT COUNT(*) AS physical_count
  FROM dq_mem_synthetic_events
), errors AS (
  SELECT COUNT(*) AS failure_observations
  FROM dq_mem_error_events
), samples AS (
  SELECT
      COUNT(*) AS kept,
      COALESCE(MAX(projection_utf8_bytes),0)
        AS max_projection_bytes
  FROM dq_mem_samples
)
SELECT
    events.physical_count,
    errors.failure_observations,
    samples.kept,
    samples.max_projection_bytes,
    (
      events.physical_count=12000
      AND errors.failure_observations=240
      AND samples.kept=34
      AND samples.kept<=36
      AND samples.max_projection_bytes<=256
    ) AS golden_pass
FROM events
CROSS JOIN errors
CROSS JOIN samples;
~~~

Kỳ vọng `golden_pass=TRUE`.

## 14. SQL planner: tại sao window query có thể spill?

### 14.1. Logical view không phải in-memory streaming engine

Những thao tác sau có thể gây blocking stages:
- `ROW_NUMBER() OVER (PARTITION BY ... ORDER BY ...)` cần sort hoặc input đã được sắp/đánh chỉ mục phù hợp.
- `COUNT(DISTINCT)` cần hash/sort state.
- JOIN reference lớn có hash table hoặc nested-loop random reads.
- `ORDER BY ... LIMIT K` có thể dùng top-N heap, nhưng `PARTITION BY source,rule` và nhiều strata thay đổi kế hoạch.
- Parallel workers có working memory của riêng từng operator.
- Lateral expansion nhiều rules có thể nhân số rows trước khi lọc.
- JSONB projection của mọi error trước khi rank làm tăng allocation/temp bytes.

**Không** chỉ nhìn số rows cuối cùng (34) rồi kết luận query chỉ giữ34 rows trong bộ nhớ. SQL executor có thể phải xử lý240 error rows hoặc12.000 source rows, và ở quy mô lớn hơn, gigabytes dữ liệu trung gian.

### 14.2. Kiểm tra plan trong môi trường thử nghiệm

~~~sql
-- Chỉ chạy trên fixture/test database với ngân sách đã thống nhất.
EXPLAIN (ANALYZE, BUFFERS, SETTINGS)
SELECT source_id,rule_id,window_id,ordinal
FROM dq_mem_samples
ORDER BY source_id,rule_id,window_id,ordinal;
~~~

Kiểm:
- Sort Method: quicksort/top-N heapsort/external merge.
- Sort memory và disk usage khi được báo.
- Buffers: shared/local/temp hit/read/written.
- Parallel workers, số lượng sort/hash nodes, actual rows, timing.
- Dataset skew, join cardinality, work_mem.
- Database temp space và disk I/O khi lỗi tỷ lệ cao.
- Query plans khi partition count tăng, source index thay đổi.

Không chỉnh `work_mem` toàn server chỉ để một query hết spill; cần capacity và tenant isolation. Mỗi sort/hash operator và parallel worker có thể tiêu thụ memory riêng. Nếu target là latency p95, phải so cả memory, CPU, spill bytes, disk pressure và throughput.

### 14.3. Dùng index, partition pruning và pre-aggregation đúng

- Filter theo dataset/source/window sớm khi điều tra một sự cố.
- Chỉ project những columns cần cho rule, tránh `SELECT *` payload JSON lớn.
- Sắp xếp upstream/source offsets nếu ngữ nghĩa cho phép, giảm buffering.
- Partition/batch theo source và event-time window; externalize exact state theo key.
- Dùng summaries/counts cho dashboard, không truy vấn raw error payload cho mọi refresh.
- Với quy mô rất lớn, cân nhắc streaming engine có incremental state + checkpoint thay vì chạy toàn bộ raw scan mỗi phút.
- Không chọn skip/quarantine policy chỉ vì query nhanh hơn; correctness/evidence gates không thay đổi.

## 15. Thiết kế state Java: một partition active, fixed strata, bottom-K

### 15.1. Invariants cần bảo đảm

Chương trình Java ở mục 16 cố ý có những bất biến:

1. **Không tạo danh sách 12.000 events**. Mỗi event được sinh từ `Config` và một ordinal trong vòng lặp, kiểm rồi bỏ.
2. **Một exact business-key set cho partition đang xử lý**. Dữ liệu giả lập có1000 records/window; set chứa tối đa1000 distinct integer keys.
3. **12 strata tĩnh**: ba source IDs đã khai báo×bốn rule IDs. Input có source/rule lạ **bị từ chối/route** thay vì tạo Map key không hạn mức.
4. Mỗi `PriorityQueue` giữ tối đa **3 mẫu**, tổng tối đa **36 samples**.
5. Phải **đếm lỗi trước**, còn sample được lựa chọn theo rank sau đó.
6. Mỗi sample có rank dựa trên `source,rule,window,ordinal,seedVersion`; kết quả ổn định qua thứ tự xử lý các partitions.
7. Mã Java dùng **MD5 cho ranking demo giống PostgreSQL** để có cùng canonical hash; đây **không** là primitive bảo mật hoặc ẩn danh hóa.
8. Chỉ dựng projection JSON để ghi khi sample đã lọt vào bottom-K; không giữ raw payload và không dùng `toString()` của event để log.
9. Khi source lỗi hàng loạt, sample count giữ nguyên cap; counters tiếp tục tăng.
10. Kiểm thử không dùng heap-RSS measurements làm hard assertions vì GC/JVM có nhiễu; kiểm **logical live-state bounds**, còn benchmark thực tế là công việc riêng.

### 15.2. PriorityQueue giữ phần tử “xấu nhất” ở đầu

Để giữ K ranks **nhỏ nhất**, top của heap phải là rank **lớn nhất đang được giữ**:

~~~text
heap = max-heap of K selected samples
for each error candidate:
    rank = stable_hash(candidate.identity)
    if heap.size < K:
        insert candidate
    else if candidate.rank < heap.peek().rank:
        evict heap.peek()  // the worst retained rank
        insert candidate
    else:
        ignore diagnostic candidate
    always increment DQ failure counters separately
~~~

Dùng max-heap theo rank không phải min-heap: nếu nhầm chiều comparator, hệ thống giữ K hashes lớn nhất trong khi SQL giữ K nhỏ nhất. Hai mẫu có cùng hash cần tie-break ổn định, không phụ thuộc thứ tự arrival.

### 15.3. Bộ nhớ thực của sample và exact state

Trong fixture:
- **Max live samples 36** (actual34).
- **Projection serialized actual ≤8.704 bytes**, all-slots theoretical cap9.216 bytes.
- **Max seen business keys =1000 trong một partition**.
- **12 immutable partition counters** sau xử lý; trong production counters phải có lifecycle/retention và không tăng theo thời gian vô hạn.
- **Writer queue** chưa được mô phỏng; production cần bounded queue độc lập, không nên tự giả rằng Java samples đã được ghi bền.

Không lấy 8.704 bytes làm kết luận “job chỉ dùng 8.704 bytes heap”. HashSet, strings/objects, arrays, MD5 digest allocations, JVM overhead và buffers mới chiếm phần lớn.

## 16. Java 17: thực hành pipeline một lượt và sampler có giới hạn

### 16.1. Lớp tự chạy với cùng 12 nguồn cấu hình SQL

Lưu đoạn sau thành `BoundedDqSamplerDemo.java` trong project thử nghiệm Java 17. Nó chỉ dùng Java standard library. **Không chạy command javac/java trong bước soạn tài liệu**; người học có thể tự chạy dưới môi trường phù hợp để kiểm kết quả.

Trong production, nên dùng HMAC-SHA256 với secret key/seed versioned nếu ranking có thể bị input adversarial điều khiển. MD5 ở đây chỉ để khớp truy vấn PostgreSQL demo có sẵn function `md5()` và **không được dùng cho bảo mật, password hoặc pseudonymization**.

### 16.2. Mã Java 17 đầy đủ

~~~java
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.PriorityQueue;
import java.util.Set;

public final class BoundedDqSamplerDemo {
    static final List<String> SOURCES =
        List.of("orders","customers","inventory");
    static final List<String> RULES =
        List.of(
            "INVALID_TYPE","MISSING_FIELD",
            "DUPLICATE_KEY","LATE_EVENT");

    static final int PER_STRATUM_K = 3;
    static final int MAX_STRATA = 12;
    static final int MAX_SAMPLES = 36;
    static final int MAX_SAMPLE_UTF8_BYTES = 256;
    static final int EVENTS_PER_PARTITION = 1000;
    static final String HASH_SEED_VERSION = "dq-mem-seed-v1";

    record Config(
        String source,int window,
        int invalidN,int missingN,
        int duplicateN,int lateN
    ) {}

    record PartitionMetrics(
        String source,int window,
        int physical,int invalid,
        int missing,int duplicate,int late
    ) {}

    record Sample(
        String source,String rule,
        int window,int ordinal,
        String rank
    ) {
        String deliveryId() {
            return source + ":W" + window + ":E"
                + String.format(Locale.ROOT,"%04d",ordinal);
        }

        String identity() {
            return source+"|"+rule+"|"
                +window+"|"+ordinal;
        }

        String projection() {
            // Only synthetic identifiers and whitelisted fields.
            return "{\"source\":\""+source
                +"\",\"window\":"+window
                +",\"rule\":\""+rule
                +"\",\"event_token\":\""+deliveryId()
                +"\",\"sample_rank\":\""+rank+"\"}";
        }
    }

    static final Comparator<Sample> BEST_FIRST =
        Comparator.comparing(Sample::rank)
            .thenComparingInt(Sample::window)
            .thenComparingInt(Sample::ordinal);

    static final Comparator<Sample> WORST_FIRST =
        BEST_FIRST.reversed();

    static void must(boolean condition,String name) {
        if (!condition) {
            throw new IllegalStateException(name);
        }
    }

    static String md5Rank(
        String source,String rule,int window,int ordinal
    ) {
        String canonical =
            HASH_SEED_VERSION+"|"+source+"|"+rule
            +"|"+window+"|"+ordinal;
        try {
            MessageDigest md=MessageDigest.getInstance("MD5");
            return HexFormat.of().formatHex(
                md.digest(canonical.getBytes(
                    StandardCharsets.UTF_8)));
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException(
                "Training hash unavailable",ex);
        }
    }

    static final class BottomK {
        private final Map<String,PriorityQueue<Sample>>
            buckets = new LinkedHashMap<>();
        private final Map<String,Long>
            candidateCounts = new LinkedHashMap<>();

        BottomK() {
            for (String src:SOURCES) {
                for (String rule:RULES) {
                    String key=src+"|"+rule;
                    buckets.put(key,new PriorityQueue<>(
                        PER_STRATUM_K,WORST_FIRST));
                    candidateCounts.put(key,0L);
                }
            }
            must(buckets.size()==MAX_STRATA,
                "Unexpected stratum cardinality");
        }

        private String checkedKey(
            String source,String rule
        ) {
            if (!SOURCES.contains(source)
                || !RULES.contains(rule)) {
                throw new IllegalArgumentException(
                    "Unknown source/rule stratum");
            }
            return source+"|"+rule;
        }

        private void offer(Sample candidate) {
            String key=checkedKey(
                candidate.source(),candidate.rule());
            PriorityQueue<Sample> heap=buckets.get(key);

            // Replayed sample identity must not occupy two slots.
            for (Sample x:heap) {
                if (x.window()==candidate.window()
                    && x.ordinal()==candidate.ordinal()) {
                    return;
                }
            }

            if (heap.size()<PER_STRATUM_K) {
                heap.offer(candidate);
            } else if (
                BEST_FIRST.compare(candidate,heap.peek())<0
            ) {
                heap.poll();
                heap.offer(candidate);
            }
            must(heap.size()<=PER_STRATUM_K,
                "Per-stratum cap broken");
        }

        void observe(
            String source,String rule,
            int window,int ordinal
        ) {
            String key=checkedKey(source,rule);
            candidateCounts.put(
                key,candidateCounts.get(key)+1L);
            offer(new Sample(
                source,rule,window,ordinal,
                md5Rank(source,rule,window,ordinal)));
        }

        // Selection-only merging; counters must be merged separately.
        void mergeSelectedFrom(BottomK other) {
            for (Sample x:other.samples()) {
                offer(x);
            }
        }

        List<Sample> samples() {
            List<Sample> selected=new ArrayList<>();
            for (PriorityQueue<Sample> heap:buckets.values()) {
                selected.addAll(heap);
            }
            selected.sort(
                Comparator.comparing(Sample::source)
                .thenComparing(Sample::rule)
                .thenComparing(BEST_FIRST));
            return List.copyOf(selected);
        }

        long candidatesSeen() {
            long result=0L;
            for (long x:candidateCounts.values()) {
                result+=x;
            }
            return result;
        }

        int selectedCount(String source,String rule) {
            return buckets.get(checkedKey(source,rule)).size();
        }

        int stratumCount() {
            return buckets.size();
        }

        int liveSamples() {
            int result=0;
            for (PriorityQueue<Sample> q:buckets.values()) {
                result+=q.size();
            }
            return result;
        }

        void assertBounds() {
            must(stratumCount()==MAX_STRATA,
                "Unbounded strata");
            must(liveSamples()<=MAX_SAMPLES,
                "Global live sample cap broken");
            for (PriorityQueue<Sample> q:buckets.values()) {
                must(q.size()<=PER_STRATUM_K,
                    "Per-stratum cap broken");
            }
        }
    }

    record Run(
        List<PartitionMetrics> metrics,
        BottomK sampler,
        int peakExactKeys
    ) {}

    static List<Config> fixture() {
        return List.of(
            new Config("orders",0,2,0,0,10),
            new Config("orders",1,5,1,2,12),
            new Config("orders",2,20,2,4,30),
            new Config("orders",3,3,0,1,15),
            new Config("customers",0,1,3,0,5),
            new Config("customers",1,1,2,1,6),
            new Config("customers",2,2,5,1,8),
            new Config("customers",3,2,4,2,4),
            new Config("inventory",0,4,0,1,8),
            new Config("inventory",1,6,0,1,14),
            new Config("inventory",2,8,1,3,25),
            new Config("inventory",3,5,0,1,9)
        );
    }

    static int businessKey(Config cfg,int ordinal) {
        // Occurrences 100..(100+D-1) repeat keys 50..(50+D-1).
        if (ordinal>=100
            && ordinal<100+cfg.duplicateN()) {
            return ordinal-50;
        }
        return ordinal;
    }

    static PartitionMetrics processPartition(
        Config cfg,BottomK sampler,
        int[] peakKeys
    ) {
        must(SOURCES.contains(cfg.source()),
            "Unknown source in fixture");
        must(cfg.window()>=0 && cfg.window()<4,
            "Unexpected window");
        must(cfg.invalidN()>=0 && cfg.invalidN()<=50
            && cfg.missingN()>=0 && cfg.missingN()<=50
            && cfg.duplicateN()>=0 && cfg.duplicateN()<=20
            && cfg.lateN()>=0 && cfg.lateN()<=50,
            "Invalid fixture generator settings");

        Set<Integer> seenBusinessKeys=new HashSet<>();
        int physical=0;
        int invalid=0,missing=0,duplicate=0,late=0;

        for (int ordinal=0;
             ordinal<EVENTS_PER_PARTITION;ordinal++) {
            physical++;

            // Independent field/clock predicates.
            boolean badType=ordinal<cfg.invalidN();
            boolean missingAttr=
                ordinal>=EVENTS_PER_PARTITION-cfg.missingN();
            boolean lateArrival=
                ordinal>=300 && ordinal<300+cfg.lateN();

            // Exact uniqueness within current source-window only.
            int key=businessKey(cfg,ordinal);
            boolean duplicated=!seenBusinessKeys.add(key);

            if (badType) {
                invalid++;
                sampler.observe(
                    cfg.source(),"INVALID_TYPE",
                    cfg.window(),ordinal);
            }
            if (missingAttr) {
                missing++;
                sampler.observe(
                    cfg.source(),"MISSING_FIELD",
                    cfg.window(),ordinal);
            }
            if (duplicated) {
                duplicate++;
                sampler.observe(
                    cfg.source(),"DUPLICATE_KEY",
                    cfg.window(),ordinal);
            }
            if (lateArrival) {
                late++;
                sampler.observe(
                    cfg.source(),"LATE_EVENT",
                    cfg.window(),ordinal);
            }

            // No retained raw events or unbounded error list.
        }

        must(physical==EVENTS_PER_PARTITION,
            "Physical row conservation");
        must(seenBusinessKeys.size()
             ==EVENTS_PER_PARTITION-duplicate,
            "Exact key cardinality changed");
        must(invalid==cfg.invalidN()
            && missing==cfg.missingN()
            && duplicate==cfg.duplicateN()
            && late==cfg.lateN(),
            "Rule counter mismatch for "
              +cfg.source()+" W"+cfg.window());

        peakKeys[0]=Math.max(
            peakKeys[0],seenBusinessKeys.size());
        sampler.assertBounds();

        // The partition-scoped exact set is discarded here.
        return new PartitionMetrics(
            cfg.source(),cfg.window(),
            physical,invalid,missing,duplicate,late);
    }

    static Run run(
        List<Config> input,
        boolean reversePartitions
    ) {
        List<Config> order=new ArrayList<>(input);
        if (reversePartitions) {
            Collections.reverse(order);
        }

        BottomK sampler=new BottomK();
        List<PartitionMetrics> metrics=new ArrayList<>();
        int[] peakKeys={0};
        for (Config cfg:order) {
            metrics.add(processPartition(
                cfg,sampler,peakKeys));
        }

        metrics.sort(
            Comparator.comparing(PartitionMetrics::source)
              .thenComparingInt(PartitionMetrics::window));

        return new Run(
            List.copyOf(metrics),sampler,peakKeys[0]);
    }

    static BottomK mergedFromPartitionTopK(
        List<Config> input
    ) {
        BottomK merged=new BottomK();
        for (Config cfg:input) {
            BottomK local=new BottomK();
            int[] ignoredPeak={0};
            processPartition(cfg,local,ignoredPeak);
            merged.mergeSelectedFrom(local);
        }
        return merged;
    }

    static void checkSampleProjection(Sample sample) {
        byte[] bytes=sample.projection().getBytes(
            StandardCharsets.UTF_8);
        must(bytes.length<=MAX_SAMPLE_UTF8_BYTES,
            "Projection exceeds byte budget");
        must(!sample.projection().contains("password")
            && !sample.projection().contains("email"),
            "Unwanted sensitive field label");
    }

    static void golden(
        List<Config> source,
        Run normal,Run reversed,
        BottomK merged
    ) {
        must(source.size()==12,
            "Expected 12 source-window configs");
        must(normal.metrics().equals(reversed.metrics()),
            "Partition order changed DQ metrics");
        must(normal.peakExactKeys()==1000,
            "Expected peak 1000 exact business keys");
        must(reversed.peakExactKeys()==1000,
            "Reversed run changed peak exact state");

        long physical=0,invalid=0,missing=0,dups=0,late=0;
        Map<String,long[]> bySource=new HashMap<>();
        for (PartitionMetrics x:normal.metrics()) {
            physical+=x.physical();
            invalid+=x.invalid();
            missing+=x.missing();
            dups+=x.duplicate();
            late+=x.late();
            long[] values=bySource.computeIfAbsent(
                x.source(),k -> new long[4]);
            values[0]+=x.invalid();
            values[1]+=x.missing();
            values[2]+=x.duplicate();
            values[3]+=x.late();
        }

        must(physical==12000
            && invalid==59 && missing==18
            && dups==17 && late==146,
            "Global counts changed");

        must(java.util.Arrays.equals(
            bySource.get("orders"),new long[]{30,3,7,67}),
            "orders error counts");
        must(java.util.Arrays.equals(
            bySource.get("customers"),new long[]{6,14,4,23}),
            "customers error counts");
        must(java.util.Arrays.equals(
            bySource.get("inventory"),new long[]{23,1,6,56}),
            "inventory error counts");

        long totalErrorObservations =
            invalid+missing+dups+late;
        must(totalErrorObservations==240,
            "Total rule failures mismatch");

        BottomK sampler=normal.sampler();
        sampler.assertBounds();
        reversed.sampler().assertBounds();
        merged.assertBounds();

        must(sampler.candidatesSeen()==240
            && reversed.sampler().candidatesSeen()==240,
            "Sample candidates must count every rule failure");
        must(sampler.liveSamples()==34
            && reversed.sampler().liveSamples()==34
            && merged.liveSamples()==34,
            "Retained sample count mismatch");

        must(sampler.selectedCount(
            "inventory","MISSING_FIELD")==1,
            "Rare inventory missing rule should retain one");
        for (String src:SOURCES) {
            for (String rule:RULES) {
                int kept=sampler.selectedCount(src,rule);
                must(kept<=PER_STRATUM_K,
                    "Per-stratum quota");
                if (!(src.equals("inventory")
                    && rule.equals("MISSING_FIELD"))) {
                    must(kept==3,
                        "Expected 3 samples for this stratum");
                }
            }
        }

        // Deterministic order-independent top K.
        List<Sample> samples=sampler.samples();
        must(samples.equals(reversed.sampler().samples()),
            "Sampling depends on partition iteration order");
        must(samples.equals(merged.samples()),
            "Global bottom K differs from merged local bottom K");

        long serializedBytes=0L;
        Set<String> sampleIds=new HashSet<>();
        for (Sample x:samples) {
            checkSampleProjection(x);
            must(sampleIds.add(x.identity()),
                "Duplicated physical sample identity");
            must(x.rank().equals(md5Rank(
                x.source(),x.rule(),x.window(),x.ordinal())),
                "Sample rank not reproducible");
            serializedBytes+=x.projection().getBytes(
                StandardCharsets.UTF_8).length;
        }
        must(serializedBytes<=34L*MAX_SAMPLE_UTF8_BYTES,
            "Actual projection budget broken");
        must(serializedBytes<=
            MAX_SAMPLES*MAX_SAMPLE_UTF8_BYTES,
            "Theoretical projection budget broken");

        must(240-sampler.liveSamples()==206,
            "Not-retained debug candidate count mismatch");

        // Stratum cardinality attack must not create buckets.
        boolean rejectedUnknown=false;
        try {
            sampler.observe(
                "untrusted-unbounded-source","INVALID_TYPE",0,0);
        } catch (IllegalArgumentException ok) {
            rejectedUnknown=true;
        }
        must(rejectedUnknown
            && sampler.stratumCount()==12,
            "Unknown source grew sample strata");

        // Rerun with the same seed/canonical rank is reproducible.
        must(normal.metrics().size()==12,
            "Aggregated metric cardinality");
    }

    public static void main(String[] args) {
        List<Config> cfg=fixture();
        Run normal=run(cfg,false);
        Run reversed=run(cfg,true);
        BottomK merged=mergedFromPartitionTopK(cfg);
        golden(cfg,normal,reversed,merged);

        System.out.printf(
            Locale.ROOT,
            "physical=12000 invalid=59 missing=18 "
              +"duplicate=17 late=146%n");
        System.out.printf(
            Locale.ROOT,
            "rule_failures=240 samples=%d max_samples=%d "
              +"not_retained=%d peak_exact_keys=%d%n",
            normal.sampler().liveSamples(),
            MAX_SAMPLES,
            normal.sampler().candidatesSeen()
                -normal.sampler().liveSamples(),
            normal.peakExactKeys()
        );
        System.out.println(
            "Golden tests PASS: SQL fixture parity, "
              +"bounded bottom K, stable merge");
    }
}
~~~

### 16.3. Kết quả chương trình mong đợi

~~~text
physical=12000 invalid=59 missing=18 duplicate=17 late=146
rule_failures=240 samples=34 max_samples=36 not_retained=206 peak_exact_keys=1000
Golden tests PASS: SQL fixture parity, bounded bottom K, stable merge
~~~

Output mô phỏng này bao gồm **counts đã tính bằng logic trong code**, không phải từ một lần chạy compiler của bước soạn Markdown.

### 16.4. Vì sao sample order-independence vẫn cần điều kiện?

- Thứ tự **các partitions** có thể đảo và bottom-K selected identities không đổi.
- Trong **một partition**, exact duplicate detection phải tuân theo cùng canonical event ordering; nếu đảo ordinals, occurrence đầu của một business key có thể khác và đổi **error identity**. Vì thế chương trình **không** tuyên bố uniqueness semantics bất biến nếu record ordering nghiệp vụ bị thay.
- Merging local bottom-K cho cùng stratum ra global bottom-K **nếu** hash và tie-break nhất quán, local K ít nhất bằng global K, và candidate identities/flags không đổi.
- Bản Java tạo `Sample` object và hash string cho từng candidate; live state bounded nhưng **allocation rate vẫn tỷ lệ với số lỗi**. Production có thể so rank trước khi allocate Sample, reuse digest/buffers và đo bằng JFR/JMH.
- Mã xử lý sequential một worker; `PriorityQueue` không thread-safe. Production song song cần partition ownership, merge synchronized/immutable hoặc actor model, kèm global cap.
- Java chỉ kiểm samples và counters trong bộ nhớ minh họa, **không tự tạo durable error ledger**. Với pipeline có yêu cầu audit, error ledger phải có writer/checkpoint bền, độc lập sampler.
- MD5 của demo chỉ dùng ranking không bảo mật; thay đổi thuật toán/seed đòi sample policy version mới và kỳ vọng selected IDs mới.

## 17. Bound analysis và giới hạn ở quy mô thật

### 17.1. Thời gian và bộ nhớ của các phương án

| Cách làm | Time per candidate | Live memory | Caveat |
|---|---|---|---|
| Lưu mọi error record trong ArrayList | O(1) append amortized | **O(E)** | OOM khi error storm |
| First-K mỗi stratum | O(1) | **O(SK)** | Biased toward input order |
| Reservoir Algorithm R | O(1) expected | **O(SK)** | Phụ thuộc RNG/stream order |
| Bottom-K với max-heap | **O(log K)** khi thay thế; hash tính cho mỗi candidate | **O(SK)** | Identity/rank/collision, cardinality guard |
| Exact uniqueness HashSet/window | O(1) average per key | **O(Uwindow)** | Uwindow lớn hoặc skew nổ RAM |
| Disk-backed exact key store | Depends on I/O/cache | Heap bounded by caches | Disk I/O, TTL/checkpoint và durability |
| Bloom filter | O(h) | Fixed bit array | False positives, cần exact confirm |
| HyperLogLog | Near O(1) | Fixed sketch | Approx distinct, không xác nhận duplicate IDs |
| Full SQL sort/window | O(E log E) typical | Operator-dependent; may spill | `work_mem`×nodes/workers |
| Grouped SQL aggregates | O(N) scan | Group cardinality dependent | High-cardinality GROUP BY |

Trong bảng, \(E\) là số rule-failure observations, \(S\) số strata được phép, \(K\) quota mỗi stratum, \(Uwindow\) số distinct keys trong một window, \(N\) số records. Các ký hiệu là xấp xỉ algorithmic; per-candidate hashing/string creation có chi phí đáng kể khi E rất lớn.

### 17.2. Kiểm tra giới hạn cardinality “ẩn”

Một lỗi thường gặp:

~~~java
// Không có cap trên source ID => O(unbounded strata).
Map<String,List<String>> examplesBySource = new HashMap<>();
examplesBySource.computeIfAbsent(
    event.source(),x -> new ArrayList<>())
    .add(event.errorText());
~~~

Ngay cả khi sửa mỗi list giữ tối đa ba, số keys/source vẫn có thể vô hạn. Tránh tạo group theo userId, eventId, exception message, raw field value; dùng một danh mục source/rule hữu hạn hoặc quota coordinator. Unknown labels được đưa vào một **bucket giới hạn có kiểm soát** hoặc reject/quarantine, không tạo key mới tùy ý.

### 17.3. Thử nghiệm với tỷ lệ lỗi tăng dần

Một benchmark cần cùng source record shape và quotas, thay đổi:
- 0%, 0,1%, 1%, 10%, 100% lỗi.
- Cardinality của source/rule keys.
- Partition size, active partition count.
- Raw payload size (p50/p95/max).
- Writer latency/availability, disk bandwidth.
- Duplicate/cardinality skew.
- GC configuration, heap và container limits.

Metrics: throughput, allocation bytes/record, heap live-after-GC, max RSS, GC pauses p95/p99, queue depth, spill bytes, sample drops, accuracy của counters và checkpoint lag.

**Không** lấy một lượt đo nhỏ làm cam kết “xử lý 100 triệu records với 10 MB”. Đưa ra SLO/resource budgets từ bench với dữ liệu đại diện và confidence.

## 18. Backpressure: hàng đợi ghi mẫu cũng cần giới hạn

### 18.1. Một queue không giới hạn vẫn có thể gây OOM

Bounded bottom-K giữ tối đa36 mẫu trong heap nhưng pipeline vẫn có thể chết nếu xuất sample bằng hàng đợi không giới hạn:

~~~java
// Ví dụ lỗi thiết kế: không giới hạn số diagnostic writes tồn đọng.
java.util.concurrent.BlockingQueue<String> queue =
    new java.util.concurrent.LinkedBlockingQueue<>();
// Nếu writer chậm, queue tăng không có trần mặc dù sampler chỉ giữ K.
~~~

Thực tế mỗi cửa sổ sinh một kết quả bottom-K mới; khi object store hoặc database không sẵn sàng, bản ghi đầu ra tích tụ. Phải đặt giới hạn **max queue entries, max queue bytes, retry buffer và thời gian chờ**.

Ví dụ policy minh họa:
- Bounded queue **64 diagnostic projections**, mỗi projection tối đa256 UTF-8 bytes.
- Trần serialized queued payload là **64×256=16.384 bytes**, **chưa tính heap/envelope overhead**.
- Source reader phải có bounded in-flight batches, max active partitions và pause/resume.
- Nếu writer quá tải, chọn chính sách có audit: block có timeout, spill bền có quota, hoặc drop **chỉ diagnostic sample** nếu business policy cho phép.
- Mọi source record failures và evidence ledger bắt buộc vẫn phải xử lý đúng; không hạ metric lỗi vì writer sample chậm.

### 18.2. Ba hành vi khi queue đầy

| Hành vi | Khi nào phù hợp | Điều kiện |
|---|---|---|
| **BLOCK_WITH_TIMEOUT** | Mẫu cần thiết cho điều tra, có latency budget | Bounded wait, không kẹt heartbeat/checkpoint |
| **SPILL_TO_DURABLE_STORE** | Cần bảo toàn mẫu nhưng RAM hạn chế | Disk quota, encryption, fsync, TTL, cleanup |
| **DROP_DIAGNOSTIC_SAMPLE_ONLY** | Sample không phải evidence bắt buộc | Tăng sample-drop counter, không giấu khỏi dashboard |
| **FAIL_OR_HOLD_ESSENTIAL_LEDGER** | Không ghi được audit/error ledger bắt buộc | Không báo data PASS; retry/idempotent checkpoint |

Một tình huống error storm 100% phải được mô phỏng cùng writer outage. Việc job vẫn chạy nhưng bỏ qua error ledger hoặc dùng last-known dashboard xanh là **lỗi chất lượng của hệ thống kiểm tra**, không phải một tối ưu hiệu năng hợp lệ.

### 18.3. Ước lượng queue fill time

Writer xử lý500 projections/giây, upstream phát1.000 projections/giây liên tục, queue64 phần tử:

\[
\Delta r=1\,000-500=500\mathrm{\ items/s},
\quad t_{\mathrm{fill}}\approx64/500
=\mathbf{0,128\ s}.
\]

Đây là fluid approximation không tính bursts, batch, retry, network jitter. Kết luận: queue64 hấp thụ **burst ngắn**, không chữa bottleneck throughput kéo dài. Cần propagate backpressure, tăng capacity hoặc giảm diagnostic emissions theo quota, nhưng không được mất essential DQ failures.

### 18.4. Bảo vệ writer khỏi high-cardinality samples

Đừng mở một queue hay file mới cho mỗi user/event ID; số destinations vô hạn có thể tạo hàng triệu buffers. Một writer nên dùng finite destinations/shards, batch theo bytes/time, hạn chế số open handles và áp retention policy.

Theo dõi:
- `writer_queue_depth` và `writer_queue_bytes`.
- `writer_batch_latency_p95`, retries và last-successful-write.
- `diagnostic_samples_persisted` vs `samples_selected_in_heap`.
- `sample_not_retained_by_rank` khác `sample_writer_failed`.
- `error_ledger_write_failure`, critical gate.
- `source_backpressure_duration`, throughput và checkpoint lag.

## 19. Checkpoint, replay và tính đúng của counters

### 19.1. Vì sao sample trong heap không đủ để phục hồi?

Nếu job đếm 240 rule failures, giữ 34 diagnostic samples, rồi crash trước khi commit counters:
- Nếu source offsets đã commit: lần chạy sau có thể bỏ qua records nhưng metrics cũ chưa được ghi → **thiếu lỗi**.
- Nếu counters đã commit nhưng offsets chưa: replay có thể **đếm đôi**.
- Nếu sample reset và seed/canonical encoding đổi: selected IDs mới không giống kết quả trước.
- Nếu uniqueness state bị mất: replay có thể đổi việc chọn occurrence nào là duplicate.
- Nếu một writer đã persist nhưng ack mất: retry không idempotent có thể tạo hai sample rows.

Cần giao kèo consistency giữa **source positions, rule state, metric sink, evidence ledger, sampler state, sample store và checkpoint**.

### 19.2. Checkpoint metadata tối thiểu

| Trường | Ý nghĩa |
|---|---|
| Source offsets / partition IDs | Tái đọc chính xác physical deliveries |
| Source event ID và revision | Dedup/replay không đếm đôi |
| Rule/schema/contract versions | Re-evaluate cùng semantics |
| Manifest/reference snapshot IDs | Finality và accuracy evidence |
| Window start/end, watermark/cutoff | Eviction và late-correction |
| Numerator/denominator state | Metrics không lấy sample làm số đếm |
| Exact key-state snapshot | Uniqueness theo scope chính xác |
| Sampler policy ID/seed/algorithm/K/strata | Táí lập sampled identities |
| Sample store write status/idempotency | Không ghi trùng khi retry |
| Checkpoint transaction ID/commit time | Kiểm as-was-known vs restated |
| Error ledger offset/commit | Audit evidence không bị thất lạc |

Chỉ gọi pipeline “exactly once” khi source/sink/checkpoint/transactional semantics thực sự hỗ trợ. `At-least-once` ingestion cùng idempotent sink cũng có thể đủ cho đúng metric nếu identities và ledger hợp lý; không tuyên bố tự động exactly-once vì dùng Kafka hay database.

### 19.3. Phân biệt physical delivery và logical business key

Trong fixture:
- `delivery_id=orders:W1:E0100` là physical delivery identity.
- `business_key=K50` trùng với physical delivery có ordinal50 trong cùng partition.
- Sampler identity gồm source/rule/window/ordinal, **không dùng business key trùng làm sample ID**.

Trong production, source có thể retry cùng delivery, gửi correction revision hoặc một physical event mới với cùng business key. Từng loại cần disposition riêng:
- Identical replay → idempotent skip theo delivery/revision.
- Conflicting same delivery identity → HOLD_CONFLICT, không last-write-wins.
- Duplicate business key với delivery khác → rule uniqueness violation theo contract.
- Correction có thẩm quyền → immutable revision/restatement, không xóa raw.

### 19.4. Order-independence có giới hạn

Java demo đảo thứ tự **12 partitions**, không đảo ordinal trong một partition. Điều này cho thấy bottom-K theo stable hash độc lập thứ tự **giữa partitions**.

Nếu đảo ordinals trong một partition, exact duplicate detector có thể chọn occurrence khác làm “bản trùng”, tức **tập error observations thay đổi**. Muốn kết quả nhất quán với dữ liệu đến out-of-order, phải định nghĩa canonical first occurrence (source commit/time/sequence) hoặc chờ window FINAL và phát retractions. Sampler không thể sửa một predicate uniqueness được xác định sai.

## 20. Bộ nhớ của kiểm tra reference và cross-stream consistency

### 20.1. Accuracy: không nhồi toàn bộ ledger vào Java heap

Kiểm accuracy cho amount thường phải tra reference/source-of-truth:
- Bounded LRU cache theo bytes và entries, TTL phù hợp reference version.
- Concurrent lookup limit, timeouts, retry/backoff và circuit breaker.
- Batch lookups theo partition khi rẻ hơn random access.
- Nếu cache miss hoặc reference timeout, **không** đồng nhất với business mismatch.
- Nếu source reference snapshot chưa FINAL, accuracy là UNKNOWN/ERROR_EVALUATING, không 100%.
- Nếu snapshot cần đối soát rất lớn, dùng partitioned database JOIN/external sort, cân nhắc spilling và resource budget.

Cần tính memory cache như một phần riêng; top-K samples nhỏ **không** ngăn cache/HashMap khác OOM.

### 20.2. Cross-stream consistency: state ≈ arrival rate × wait time

Giả sử một stream payment đến chậm, order events phải chờ matching keys. Pending join state có thể tăng nhanh:

\[
N_{\mathrm{pending}}\approx
arrival\_rate\times average\_waiting\_time,
\]

trong điều kiện gần steady-state; đây là mô hình định hướng sizing, không bảo đảm khi traffic burst.

Cần:
1. Chọn business join key và event-time window/allowed lateness.
2. Max outstanding keys/bytes, TTL, checkpoint.
3. Watermark để đóng state đúng semantics.
4. Disk-backed state nếu memory estimate vượt budget.
5. Late arrivals có retraction/restatement, không âm thầm coi unmatched là consistent.
6. Error ledger giữ source pointers, không giữ raw cross-stream payload trong samples.
7. Reference availability/lag có status UNKNOWN thay vì trực tiếp gán dữ liệu sai.

### 20.3. Exact uniqueness toàn lịch sử không thể giả là O(1) RAM

Một `HashSet` giữ mọi key từng thấy trong stream vô hạn sẽ tăng liên tục. Các lựa chọn:
- Persistent unique index có transaction semantics.
- Disk-backed key/value state với window TTL.
- External sort/dedup cho batch lớn.
- Bloom prefilter (có false positives) **kết hợp exact confirmation**, không dùng Bloom hit làm proof duplicate.
- HyperLogLog chỉ ước lượng distinct count, không quyết định record nào duplicate.
- Shard/partition by business key nếu phù hợp semantics, không random repartition làm hai bản cùng key ở hai worker.

Phải nêu **mốc đóng state** và **căn cứ watermark/retention** khi nói bộ nhớ bounded.

## 21. Input guards, data skew và “bộ nhớ vô hạn” ẩn

### 21.1. Oversize record vượt sampler trước khi kiểm

Một event JSON vài chục MB có thể chiếm hàng chục MB ở parser **trước khi tới sampler 256 bytes**. Cần:
- Max transport frame bytes trước deserialize.
- Max JSON depth, object/array members, string/field lengths.
- Giới hạn compressed/decompressed bytes và decompression ratio.
- Streaming parser, không giữ toàn bộ cây raw JSON.
- CPU/time guards cho regex, mapping và nested transformations.
- Reject/quarantine bằng pointer, reason code, quyền truy cập; không dump raw vào logs.
- Phân biệt `REJECTED_RESOURCE_LIMIT`/`ERROR_EVALUATING` với rule FAIL đã đo từ raw đủ.

Không được truncate raw record một cách tùy tiện rồi báo rule PASS trên phần dữ liệu còn lại. Nếu không kiểm được vì resource guard, trạng thái đúng là chưa đủ evidence hoặc lỗi xử lý theo contract.

### 21.2. Hot key và partition lớn làm exact state tăng

Fixture chỉ giữ ≤1000 business keys trong một partition. Nếu partition thật có mười triệu distinct keys, `HashSet` có thể OOM dù sampler vẫn chỉ giữ K3 per stratum.

Lựa chọn:
1. Max active partitions/windows và nguồn đọc đồng thời.
2. Theo dõi exact state entries/bytes per partition.
3. Disk-backed key store/unique index hoặc external sort.
4. Repartition theo stable business key nếu không phá semantics.
5. Checkpoint idempotent và watermark/TTL phù hợp.
6. Hành vi fail/hold rõ khi state vượt budget; không xóa keys im lặng.
7. Tránh nổ bộ nhớ ở hot partition bằng backpressure/shard handling.

### 21.3. Metric label cardinality

Không gắn `event_id, customer_id, raw_error_text, source_offset` làm labels metric:

~~~text
# Không làm:
dq_error_total{event_id="E000001",message="bad amount"}
dq_error_total{event_id="E000002",message="bad amount"}

# Dùng dimensions hữu hạn:
dq_error_total{dataset="orders",rule="INVALID_TYPE",source="orders"}
dq_error_total{dataset="orders",rule="LATE_EVENT",source="orders"}
~~~

Event IDs và payload pointers thuộc error ledger/diagnostic store có kiểm quyền. Source/rule datasets của monitoring phải có cardinality budget; nếu thêm window ID vào label, cũng phải hạn chế time series count/lifecycle.

### 21.4. Quota hoàn chỉnh có count, bytes, time và concurrency

| Hạn mức | Ví dụ | Nếu không có |
|---|---|---|
| Physical frame bytes | max record size | Parser OOM trước validation |
| Decoding depth | max JSON nesting | Stack/CPU explosion |
| Active partitions | max2 hoặc4 tùy memory | Exact state nhân theo parallelism |
| Key cardinality | max keys per window hoặc disk store | HashSet tăng vô hạn |
| Allowed strata | source×rule whitelist | Dynamic map cardinality |
| Sample count | K và global cap | Error storm giữ quá nhiều |
| Sample UTF-8 bytes | ≤256 trong fixture | Một sample lớn phá cap count |
| Queue count/bytes | 64 pending, 256 bytes mỗi projection | Writer outage tạo OOM |
| Queue timeouts/retry budget | bounded backoff | Thread/network backlog |
| Spill space | disk quota + cleanup | Full disk làm hỏng jobs khác |
| Retention | TTL và purge audit | Object store tích tụ vô hạn |
| Reference cache | entries+bytes+TTL | Hết heap vì lookup |
| Metric labels | finite vocabulary | Millions of time series |

Không có một con số “max memory” duy nhất bao phủ tất cả đường đi. Cần chủ sở hữu riêng cho state, queues, references, checkpoint và diagnostic storage.

### 21.5. Quyền truy cập và retention của samples

Một mẫu nhỏ vẫn có thể leak PII nếu chứa email/token/amount nhạy cảm:
- Whitelist projection và redact trước queue/store.
- Không log raw payload khi projection lỗi.
- Synthetic event IDs trong fixture **không** đại diện cho tokenization data thật.
- Dùng HMAC với key lifecycle nếu cần pseudonymous stable IDs; MD5 demo chỉ dùng ranking.
- Encrypt transit/at-rest, role-based access và access log.
- Ghi sample TTL và deletion policies, kể cả backups nếu quy định.
- Consumer dùng sample như diagnostic evidence, không sửa tiền/status dựa trên samples.
- Kiểm Unicode UTF-8 nhiều byte; `String.length()` không là serialized byte size.

## 22. Capacity planning và stress test

### 22.1. Ví dụ ngân sách container 512 MiB

| Thành phần | Ngân sách giả lập |
|---|---:|
| JVM `-Xmx` | 256 MiB |
| Direct buffers | 64 MiB |
| Native/metaspace/thread stacks | 80 MiB |
| Mmap/file buffers/process working set | 32 MiB |
| Safety headroom | **80 MiB** |
| **Tổng** | **512 MiB** |

Đây **chỉ** là cách lập budget để thử nghiệm, không bảo đảm peak RSS nằm dưới limit. Thread count, GC, kernel accounting, JVM version và native allocations làm kết quả thay đổi. Đo RSS/container working set chứ không chỉ Java heap.

### 22.2. Giới hạn samples khi quota tăng

Với 12 strata và sample cap256 bytes:
- K=3: \(12\times3\times256=\mathbf{9.216\ bytes}\).
- K=100: \(12\times100\times256=\mathbf{307.200\ bytes}\).
- Nếu strata bị tăng lên100.000 với K3: \(100.000\times3\times256=\mathbf{76.800.000\ bytes}\).

Đây chỉ là **serialized projections**, không gồm Java objects, heaps, string storage, exact-key states, SQL sorts hoặc writer queues. Việc giới hạn **số strata** quan trọng không kém giới hạn K.

### 22.3. Benchmark bắt buộc bao gồm error storm

Biến độc lập:
- N=12k→120k→12m records.
- Error rates 0%,0,1%,1%,10%,100%.
- Payload sizes p50/p95/p99/max và UTF-8.
- Hot source/rule, skew của business keys.
- 1/2/4/8 active partitions.
- Writer healthy/slow/429/timeout/offline, disk nearly full.
- Source replay/correction/late arrival.
- Reference lookup cache hit/miss/outage.
- Heap/container/GC settings và thread count.

Đo:
- Physical rows checked và rule failure counts vs reference.
- Allocation bytes per record, heap after GC, peak RSS, GC pauses.
- Throughput, p95/p99 evaluation latency, checkpoint age.
- Live strata/sample count/bytes, key-state size.
- Selected vs persisted samples, sample-drop reasons và queue depth.
- SQL spill/temp bytes, reference memory/cache and disk pressure.
- Monitoring evidence FINAL/UNKNOWN and source backlog.
- Redaction, access controls và sample TTL.

**Không** gọi bench PASS chỉ vì throughput đạt nếu source records/errors bị bỏ mà không có reason. Một claim có trách nhiệm: *sampler O(S×K) live slots với S có giới hạn; exact uniqueness O(distinct keys/window), SQL sort có thể dùng nhiều memory/spill, nên toàn pipeline không có O(1) memory tuyệt đối*.

## 23. Những anti-patterns cần tránh

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Giữ mọi error trong `ArrayList` | O(errors) heap, GC/OOM | Bounded diagnostic sample, durable ledger |
| Giữ raw JSON trong diagnostic samples | PII exposure, bytes lớn | Redacted whitelist projection |
| Sample K3/source nhưng source IDs không giới hạn | Map strata vô hạn | Whitelist/bucket cap |
| Sample K3/rule nhưng rule names tự do | Nổ cardinality | Versioned rule catalog |
| Không max bytes/sample | Count cap không ngăn giant String | UTF-8 byte guard |
| Dùng `String.length()` cho bytes | Unicode overflow | `getBytes(UTF_8).length` |
| First-K được gọi random/unbiased | Bias sắp thứ tự | Reservoir/bottom-K đúng giả định |
| MD5 public được dùng bảo vệ PII | Không an toàn | HMAC key và access policies |
| Không version rank seed/hash | Replay không tái lập | Sample policy version |
| Hash collision không tie-break | Không deterministic | Rank+canonical identity |
| Top-K toàn stream chỉ ba | Rare source mất mẫu | Stratified quotas |
| K per-window nhưng không giới hạn windows | Tổng sample vô hạn | Max active windows/retention |
| Bỏ qua duplicate sample identity | Replay chiếm slots | Stable identity and idempotency |
| Chỉ đếm lỗi trong retained samples | DQ error rate thấp giả | Counter mọi violation |
| Sample writer chậm có queue không bound | OOM ở sink stage | Bounded queue/backpressure |
| Audit ledger lỗi nhưng pipeline vẫn PASS | Mất evidence | HOLD/FAIL và retry |
| Offsets commit trước metric rồi crash | Mất lỗi | Checkpoint/sink coordination |
| Metric commit trước offsets, replay không dedup | Đếm đôi | Idempotent keys |
| Clear uniqueness set trước watermark | Miss late duplicates | Finality/retractions |
| Exact uniqueness HashSet toàn lịch sử | O(total unique keys) | State store/TTL |
| Bloom hit là proof duplicate | False positives | Confirm exact |
| HLL dùng để quarantine record cụ thể | Không biết identity | Exact lookup |
| Cache toàn bộ reference trong Java heap | OOM khi dimension lớn | Bounded cache/DB join |
| Reference timeout thành business mismatch | Sai accuracy | UNKNOWN/ERROR |
| PostgreSQL `ROW_NUMBER` coi như O(K) | Sort/spill | Plan analysis, resource limits |
| Increase work_mem toàn server | Nhiều query đồng thời OOM | Query-level controls |
| Parse raw giant record trước size guard | OOM trước sampler | Transport/frame guards |
| Input exception text làm metric label | Series explosion | Low-cardinality label set |
| 100% error rate không được test | Không lộ memory storm | Stress bad path |
| Chỉ đo heap, bỏ direct/RSS | OOMKilled ngoài heap | Container memory SLI |
| Nhiều active partitions không tính state | State nhân với parallelism | Concurrency cap |
| Mọi source errors “được tự sửa” bằng sample | Diagnostic thiếu evidence | Raw/ledger/correction riêng |
| Trả PASS khi evaluator quá tải | False data confidence | ERROR_EVALUATING/HOLD |
| Không có owner cho cảnh báo OOM | Lỗi lặp lại | Runbook và capacity owner |

Mấu chốt: giảm bộ nhớ **không được làm mất số đếm đúng, nguồn bằng chứng, hoặc trách nhiệm đối với dữ liệu lỗi**.

## 24. Bài tập thực hành có lời giải

### Bài tập A — Có bao nhiêu physical records?

Ba sources, mỗi source có bốn windows và mỗi window 1.000 deliveries.

**Lời giải:** \(3\times4\times1.000=\mathbf{12.000}\) physical deliveries. Chúng không được materialize thành một List gồm12.000 objects trong chương trình Java.

### Bài tập B — Tổng lỗi theo bốn rules

Tổng lần lượt INVALID_TYPE=59, MISSING_FIELD=18, DUPLICATE_KEY=17, LATE_EVENT=146.

**Lời giải:** \(59+18+17+146=\mathbf{240}\) rule-failure observations. Không tự gọi đó là distinct affected records trong dữ liệu thật vì một record có thể fail nhiều rules.

### Bài tập C — Orders W2 có bao nhiêu invalid?

Orders W2 có invalid20/1.000.

**Lời giải:** Invalid rate=**2%**, validity rate=98% theo physical-row type rule trong fixture. Không đồng nhất với accuracy về số tiền.

### Bài tập D — Tính late events của orders

Bốn cửa sổ orders có late counts 10,12,30,15.

**Lời giải:** \(10+12+30+15=\mathbf{67}\) late events trên4.000 physical deliveries; late rate=**1,675%**. Rule deadline và clock trong fixture là synthetic.

### Bài tập E — Tổng missing attribute của customers

Customers có missing3,2,5,4 theo W0–W3.

**Lời giải:** Tổng **14/4.000** physical deliveries thiếu attribute; attribute completeness=**99,65%**. Không gọi đây là expected-key coverage nếu chưa có manifest independent.

### Bài tập F — Tổng exact duplicates trong inventory

Inventory W0–W3 có duplicate counts1,1,3,1.

**Lời giải:** **6** duplicate business-key occurrences. Business key khác physical delivery ID; một bản trùng vẫn là một physical delivery cần được đếm.

### Bài tập G — Giới hạn sample slots lý thuyết

Có3 source,4 rules, K3/stratum.

**Lời giải:** \(3\times4\times3=\mathbf{36}\) max live samples, **nếu source/rule universe được giới hạn đúng**.

### Bài tập H — Số mẫu được giữ thực tế

Có11 strata có ít nhất3 lỗi, một stratum inventory×MISSING_FIELD chỉ có1 lỗi.

**Lời giải:** \(11\times3+1=\mathbf{34}\) samples, không phải36. Sampler không “tự tạo” hai sample để lấp quota.

### Bài tập I — Serial byte budget

Mỗi sample projection tối đa256 UTF-8 bytes. Actual34 và max slots36.

**Lời giải:** Actual retained projection bytes tối đa \(34\times256=\mathbf{8.704}\). Theoretical all-slot cap \(36\times256=\mathbf{9.216}\) bytes, **không phải toàn bộ Java heap**.

### Bài tập J — Những lỗi không nằm trong diagnostic sample

Có240 rule-failure observations và34 retained samples.

**Lời giải:** **206** observations không được giữ trong sample. Điều này **không** có nghĩa 206 lỗi bị bỏ kiểm hoặc mất khỏi evidence ledger.

### Bài tập K — First-K có đại diện không?

Source lỗi dồn mạnh vào W2, nhưng code giữ ba lỗi đầu ở W0.

**Lời giải:** **Không** đại diện trung lập theo thời gian; first-K bị bias theo input order. Chọn reservoir/random hash sampling phù hợp giả định hoặc duy trì quota mới/rare cohorts có ngân sách tổng.

### Bài tập L — Reservoir Algorithm R

Một stratum có n=100 lỗi và K3. Với RNG đều và stream cố định, xác suất một lỗi được giữ là bao nhiêu?

**Lời giải:** \(K/n=\mathbf{3\%}\) cho mỗi lỗi dưới giả định Algorithm R đúng. Không suy từ đó rằng mẫu thỏa toàn bộ yêu cầu causal/temporal representativeness.

### Bài tập M — Bottom-K có giữ cùng mẫu khi đảo partitions?

Hash rank lấy từ identity ổn định; input được xử lý theo thứ tự partition khác nhau nhưng flags/canonical ordinals không đổi.

**Lời giải:** **Có**, khi dùng cùng hash/seed/tie-break và cùng set candidates. Java demo kiểm equality giữa normal, reversed partitions và merged local top-K.

### Bài tập N — Đảo ordinals trong một partition có luôn giống nhau?

Exact uniqueness code chọn occurrence thứ hai theo thứ tự ordinal.

**Lời giải:** **Không chắc.** Nếu thay thứ tự canonical event arrival mà không xác định precedence, key K50 có thể gán duplicate cho ordinal50 thay vì100. Phải định nghĩa source sequence/commit time hoặc re-evaluate sau window FINAL.

### Bài tập O — Vì sao duplicate sample ID và duplicate business key khác nhau?

Event ordinal100 có business key K50, trùng ordinal50, nhưng delivery IDs khác.

**Lời giải:** Duplicate business key là rule finding; sampler identity cần phân biệt **hai physical deliveries**. Dùng business key làm sample ID có thể gộp nhầm lỗi.

### Bài tập P — Peak exact-key state trong fixture

Mỗi partition có1.000 ordinals, một số không duplicate.

**Lời giải:** Peak `HashSet` có **1.000 keys** khi D=0, không phải12.000. Vì code xử lý từng partition rồi bỏ set; nếu mở bốn partitions đồng thời, bound phải tính theo bốn sets.

### Bài tập Q — Có thể dùng Bloom để quarantine exact duplicates?

Bloom filter báo “possibly present” cho một key.

**Lời giải:** **Không tự đủ**, vì Bloom có false positives. Phải xác minh bằng exact index/state trước khi kết luận duplicate cần chặn, nhất là CDE/hard gate.

### Bài tập R — HyperLogLog và stable identity

HLL ước lượng distinct count, có thể biết chính xác event E001 bị trùng không?

**Lời giải:** **Không**. HLL là approximate cardinality estimator, không là dictionary of identities.

### Bài tập S — Unknown source làm tăng strata

Input tạo 500.000 source IDs mới nhưng sampler vẫn chỉ giới hạn3 samples/source.

**Lời giải:** Nếu không whitelist/global cap, sample memory vẫn tăng **O(500.000×K)**. Guard unknown stratum cần reject, safe bucket quota hoặc route governance.

### Bài tập T — Hash MD5 có an toàn cho token PII không?

SQL/Java demo dùng `md5('dq-mem-seed-v1|...')`.

**Lời giải:** **Không**. MD5 chỉ là demo non-cryptographic rank. Production có dữ liệu nhạy cảm nên dùng keyed HMAC phù hợp và không tiết lộ PII/raw IDs trong projection.

### Bài tập U — String.length so với UTF-8 bytes

Một mô tả tiếng Việt dài120 ký tự có chắc nằm trong120 bytes UTF-8?

**Lời giải:** **Không**; nhiều ký tự chiếm hơn một byte UTF-8. Enforce `getBytes(StandardCharsets.UTF_8).length` và projection whitelist.

### Bài tập V — Bounded queue có cứu throughput kéo dài không?

Writer500 samples/s, producer1.000 samples/s, queue64.

**Lời giải:** Queue đầy xấp xỉ \(64/(1000-500)=\mathbf{0,128}\) giây ở mô hình fluid. Backpressure/capacity/reduction diagnostics cần thiết; queue nhỏ chỉ hấp thụ burst.

### Bài tập W — Sample writer bị lỗi

Sampler đã giữ34 samples nhưng writer queue timeout. Có được coi error ledger đã đầy đủ không?

**Lời giải:** **Không tự suy**. Diagnostic sample persistence và essential error ledger là hai outputs riêng. Nếu ledger bắt buộc fail, pipeline phải HOLD/FAIL/RETRY theo contract; ghi sample writer failure riêng.

### Bài tập X — Replay at-least-once

Source xử lý event cũ hai lần do crash trước checkpoint. Bộ đếm cộng hai lần, sampler chỉ giữ một ID. DQ metric đã đúng chưa?

**Lời giải:** **Chưa**; sampler dedup không sửa numerator. Cần source delivery/revision identity, checkpoint và idempotent metrics/evidence sink.

### Bài tập Y — PostgreSQL ROW_NUMBER có O(K) memory không?

Truy vấn ranked errors cuối cùng chỉ trả34 samples.

**Lời giải:** **Không bảo đảm**. SQL cần xử lý240 error rows và có thể sort/hash/window intermediate data, ở quy mô lớn có thể spill; kiểm query plan/temp bytes/parallel workers.

### Bài tập Z — Tăng work_mem toàn server có luôn tốt?

Một truy vấn top-K spill sang disk, team tăng `work_mem` rất cao cho mọi sessions.

**Lời giải:** **Không**. Work memory có thể áp cho nhiều operators/workers/sessions đồng thời, tạo OOM. Cần plan/index/partition pruning/resource isolation và đo workload.

### Bài tập AA — Accuracy cache miss

Reference service timeout, không tìm thấy price trong cache. Có được gắn accuracy mismatch không?

**Lời giải:** **Không tự động**. Reference unavailable → UNKNOWN/ERROR_EVALUATING tùy contract; khi reference final và lookup trả confirmed NOT_FOUND mới xem business coverage/mismatch.

### Bài tập AB — Sample quota theo window

Nếu thay source×rule thành source×rule×window (3×4×4) với K3 và max256 bytes, cần cap bao nhiêu?

**Lời giải:** **48 strata**, **144 max samples**, \(144\times256=\mathbf{36.864}\) bytes serialized projections, trước heap overhead. Đây là trade-off để có visibility mỗi window.

### Bài tập AC — 100% error storm

Trong ngày xấu, 12.000 events đều fail một rule nhưng sampler vẫn giữ tối đa3 per source×rule. Điều gì vẫn tăng?

**Lời giải:** **Rule failure counters, hashing/CPU/allocation rate, ledger/write load và possibly exact key state**, nhưng live diagnostic sample slots vẫn bounded. Cần bench 100% lỗi và writer outage.

### Bài tập AD — Khi worker hết bộ nhớ trước FINAL

Worker OOM trước khi commit window metrics; dashboard không có row cho window. Có thể hiểu là 0 lỗi không?

**Lời giải:** **Không**. Window phải PENDING/ERROR_EVALUATING hoặc thiếu evidence có cảnh báo; phục hồi từ checkpoint, reconcile source manifest/offsets và đánh giá lại. Không thay monitor failure thành data PASS.

## 25. Golden tests G01–G50 và tiêu chí nghiệm thu

### 25.1. Ma trận kiểm thử

| ID | Nội dung kiểm | Expected result |
|---|---|---|
| G01 | Số sources | **3: orders, customers, inventory** |
| G02 | Số windows/source | **4: W0–W3** |
| G03 | Số source×window partitions | **12** |
| G04 | Physical records/partition | **1.000** |
| G05 | Tổng physical deliveries | **12.000** |
| G06 | Số DQ rules được thực hành | **4** |
| G07 | Tổng INVALID_TYPE observations | **59** |
| G08 | Tổng MISSING_FIELD observations | **18** |
| G09 | Tổng DUPLICATE_KEY observations | **17** |
| G10 | Tổng LATE_EVENT observations | **146** |
| G11 | Tổng rule-failure observations | **240** |
| G12 | Orders INVALID_TYPE tổng | **30** |
| G13 | Orders MISSING_FIELD tổng | **3** |
| G14 | Orders DUPLICATE_KEY tổng | **7** |
| G15 | Orders LATE_EVENT tổng | **67** |
| G16 | Customers INVALID_TYPE tổng | **6** |
| G17 | Customers MISSING_FIELD tổng | **14** |
| G18 | Customers DUPLICATE_KEY tổng | **4** |
| G19 | Customers LATE_EVENT tổng | **23** |
| G20 | Inventory INVALID_TYPE tổng | **23** |
| G21 | Inventory MISSING_FIELD tổng | **1** |
| G22 | Inventory DUPLICATE_KEY tổng | **6** |
| G23 | Inventory LATE_EVENT tổng | **56** |
| G24 | Orders W2 INVALID_TYPE | **20/1.000=2%** |
| G25 | Customers missing-attribute rate | **14/4.000=0,35%** |
| G26 | Inventory W2 DUPLICATE_KEY | **3** |
| G27 | Số allowed sample strata | **3×4=12** |
| G28 | K mỗi stratum | **3** |
| G29 | Trần live samples | **36** |
| G30 | Actual diagnostic samples | **34** |
| G31 | Samples tại inventory×MISSING_FIELD | **1** |
| G32 | Các strata còn lại retained samples | **3 mỗi stratum** |
| G33 | Không được giữ trong diagnostic samples | **240−34=206** |
| G34 | Max bytes/projection | **256 UTF-8 bytes** |
| G35 | Serialized bytes nếu đủ 36 slots | **9.216** |
| G36 | Serialized bytes trần cho 34 actual samples | **8.704** |
| G37 | Max exact business keys active trong fixture | **1.000** |
| G38 | Không materialize 12.000 event objects | Sinh/process từng ordinal |
| G39 | Duplicate physical identity khác business key | **Đúng; ordinal100 có key K50** khi D>0 |
| G40 | Đảo thứ tự 12 partitions | **Metrics và samples giữ nguyên** |
| G41 | Merge local bottom-K theo partitions | **Same selected identities** |
| G42 | Unknown source/rule stratum | **Từ chối, không tăng số bucket** |
| G43 | Replayed selected sample identity | **Không chiếm hai slots** |
| G44 | MD5 ranking canonical SQL và Java | Cùng seed/input string; **không dùng bảo mật** |
| G45 | SQL `ROW_NUMBER`/top-K | Có thể sort/spill; **không tuyên bố O(K) RAM** |
| G46 | Reference accuracy không có fixture | **NOT_ASSESSED**, không 100% |
| G47 | Cross-source consistency không có fixture | **NOT_ASSESSED**, không 100% |
| G48 | Writer queue overflow | Có backpressure/reason; không làm sai DQ counters |
| G49 | Worker OOM trước FINAL | **UNKNOWN/ERROR**, không báo 0 lỗi |
| G50 | Full readback/SQL-Java fixture conservation | **Cùng 12 configurations và 240 failures** |

**Ghi chú:** những golden items về semantics như G45–G49 là **test requirements/negative cases**, không phải bằng chứng những thành phần production đã được chạy. Bộ fixture nhỏ chỉ minh họa, không suy được benchmark throughput của production.

### 25.2. SQL kiểm tra từng partition với expected counts

Sau khi tạo `dq_mem_fixture` và `dq_mem_metrics` ở mục 11:

~~~sql
WITH differences AS (
  SELECT
      f.source_id,f.window_id,
      f.observed_events,m.observed,
      f.invalid_n,m.invalid_count,
      f.missing_n,m.missing_count,
      f.duplicate_n,m.duplicate_count,
      f.late_n,m.late_count
  FROM dq_mem_fixture AS f
  LEFT JOIN dq_mem_metrics AS m
    ON m.source_id=f.source_id
   AND m.window_id=f.window_id
  WHERE m.source_id IS NULL
     OR f.observed_events IS DISTINCT FROM m.observed
     OR f.invalid_n IS DISTINCT FROM m.invalid_count
     OR f.missing_n IS DISTINCT FROM m.missing_count
     OR f.duplicate_n IS DISTINCT FROM m.duplicate_count
     OR f.late_n IS DISTINCT FROM m.late_count
)
SELECT * FROM differences ORDER BY source_id,window_id;
~~~

Kỳ vọng **0 rows**. Đây là cách so **đúng từng nhóm**, mạnh hơn chỉ so một tổng toàn dataset vì errors có thể bị dồn nhầm từ W1 sang W2 mà totals vẫn bằng nhau.

### 25.3. SQL assertion global counts, sample cap và rare stratum

~~~sql
WITH e AS (
  SELECT
      COUNT(*) AS total_physical
  FROM dq_mem_synthetic_events
), bad AS (
  SELECT
      COUNT(*) AS total_rule_failures
  FROM dq_mem_error_events
), smp AS (
  SELECT
      COUNT(*) AS kept,
      COALESCE(MAX(projection_utf8_bytes),0)
        AS max_sample_bytes
  FROM dq_mem_samples
), rare AS (
  SELECT
      COUNT(*) AS inventory_missing_samples
  FROM dq_mem_samples
  WHERE source_id='inventory'
    AND rule_id='MISSING_FIELD'
)
SELECT
    e.total_physical,
    bad.total_rule_failures,
    smp.kept,
    rare.inventory_missing_samples,
    (
      e.total_physical=12000
      AND bad.total_rule_failures=240
      AND smp.kept=34
      AND smp.kept<=36
      AND rare.inventory_missing_samples=1
      AND smp.max_sample_bytes<=256
    ) AS golden_pass
FROM e CROSS JOIN bad CROSS JOIN smp CROSS JOIN rare;
~~~

Kỳ vọng `golden_pass=TRUE`. Mỗi stratum vẫn phải kiểm `COUNT(*)<=3`; một tổng34 không chứng minh không có nhóm giữ vượt quota.

### 25.4. SQL kiểm sample selection repeatability

Do rank dựa trên biểu thức deterministic, cùng view/data/rank algorithm sẽ chọn cùng error identity. Có thể kiểm không trùng sample identity:

~~~sql
SELECT
    source_id,rule_id,window_id,ordinal,
    COUNT(*) AS duplicate_selected_rows
FROM dq_mem_samples
GROUP BY source_id,rule_id,window_id,ordinal
HAVING COUNT(*)>1;
~~~

Kỳ vọng **0 rows**. Với source replay/version thật, nên kiểm `physical_delivery_id+revision+rule_id` và không chỉ `ordinal` synthetic.

### 25.5. Bổ sung negative test ở môi trường triển khai

| Ca | Expected behavior |
|---|---|
| Error rate tăng đến100% | Counters vẫn đúng, samples không vượt K |
| Source ID chưa đăng ký | Rejected/quarantined, không cấp Map bucket mới vô hạn |
| K=0 hoặc K quá lớn trong config | Reject config hoặc enforce approved quota |
| Sample projection >256 UTF-8 bytes | Không persist raw; reason=OVERSIZE |
| Projection chứa PII | Redaction/access policy trước persistence |
| MD5/HMAC seed đổi giữa chunks | Không merge chung policy version; reconcile |
| Tie hash ranks | Canonical identity tie-break |
| Duplicate sample candidate sau replay | Không chiếm hai slots |
| Writer queue full | Backpressure hoặc drop sample-only có evidence |
| Essential error ledger unavailable | Fail/hold, không âm thầm PASS |
| Source offset replay | Counters idempotent/reconcile |
| Exact-key state restored thiếu | NOT_FINAL/ERROR, không coi unique |
| Watermark chưa FINAL | Không kết luận quality pass |
| Key set vượt in-memory budget | Spill/hold theo contract |
| Reference timeout | Accuracy UNKNOWN, không mismatch tự động |
| Bloom positive | Exact check trước quarantine |
| DB sort spill | Resource alarm, explain/query tuning |
| Container RSS vượt headroom | Capacity alarm, giảm concurrency |
| Metrics có event_id label | Cardinality policy reject |
| Privacy TTL đã tới | Durable store purge theo rule và audit |
| Event cùng physical ID nhưng revision khác | Versioned correction, không drop mù |
| Low-volume source có một lỗi | Sample được giữ, không bị large source lấn át |

## 26. Checklist triển khai

- [ ] Xác định source/window/rule grain, numerator/denominator và sáu chiều DATA_QUALITY.
- [ ] Tách raw error ledger, diagnostic sample, metrics và publication gating.
- [ ] Không dựng full `List<Event>` hay `List<Error>` khi quy mô chưa biết.
- [ ] Đọc nguồn theo cursor/stream/chunk và giới hạn parser input bytes.
- [ ] Max active source partitions/windows và per-worker concurrency được định nghĩa.
- [ ] Exact uniqueness có scope/time horizon và state store/eviction chính xác.
- [ ] Chỉ evict state khi watermark/finality cho phép, hỗ trợ late corrections.
- [ ] Không lấy Bloom/HLL approximation làm proof exact duplicate.
- [ ] Reference lookup có cache bytes/entries/TTL/concurrency budget.
- [ ] Unknown/error evidence không được biến thành metric PASS.
- [ ] Mỗi source×rule có K, nhưng global strata và samples cũng bị giới hạn.
- [ ] Nếu sample quotas theo window, TTL/active window count được cộng vào global bound.
- [ ] Sample rank là deterministic/canonical và có policy/seed version.
- [ ] Có tie-break, replay dedup và stable physical delivery identity.
- [ ] MD5 demo không bị dùng làm security token/PII pseudonymization.
- [ ] Samples chỉ chứa redacted whitelisted projections.
- [ ] Max projection size đo bằng UTF-8 bytes, không phải số ký tự.
- [ ] Không giữ raw buffer/tree nhờ một sample object reference không chủ ý.
- [ ] PriorityQueue comparator thực sự giữ **K hashes nhỏ nhất**.
- [ ] Sampler không làm giảm `dq_failures_total` khi quota đầy.
- [ ] Selected-in-heap và persisted-to-store counters được phân biệt.
- [ ] Writer queue có cap count/bytes/time, với retry/backpressure policy.
- [ ] Essential evidence ledger failure gây hold/fail thay vì false PASS.
- [ ] Checkpoint coordinates source offsets, counters, exact state và sinks.
- [ ] Replay có idempotency để không đếm đôi.
- [ ] Source frame/decompression/JSON-depth guards hoạt động trước allocation lớn.
- [ ] Logging/metrics không có raw event ID hoặc PII high-cardinality labels.
- [ ] SQL sort/hash/spill và temporary disk được giám sát.
- [ ] `work_mem` và parallelism được thử với tải đồng thời, không chỉnh mù toàn server.
- [ ] JVM heap/direct/native/RSS có headroom trong container limit.
- [ ] Stress test gồm 100% rule failures và writer outage.
- [ ] Throughput/latency cùng correctness/coverage đều đạt.
- [ ] Có owner/runbook cho OOM, checkpoint lag và failed sample writes.
- [ ] SQL fixture có **12 source×window rows** và 12.000 physical events.
- [ ] SQL/Java rule totals khớp **59/18/17/146**, tổng240.
- [ ] Actual samples **34/36 max**, không retained206 observations.
- [ ] Max exact-key set trong fixture là1000.
- [ ] Đã kiểm 30 bài tập A–AD và 50 golden cases G01–G50.
- [ ] Các hạn chế demo, chưa chạy compiler/SQL thực tế, được nêu rõ.

## 27. Tóm tắt

1. **Đếm lỗi và lưu mẫu lỗi là hai việc khác nhau.** Trong fixture DATA_QUALITY, 12.000 records tạo **240 lượt vi phạm rules**, nhưng diagnostic sampler chỉ cần giữ **34 mẫu**, không được biến240 thành34 trong quality metrics.
2. **Bộ nhớ sample chỉ bị chặn khi cả K, số strata, bytes mỗi sample và tuổi thọ state có giới hạn.** K3×12 strata cho tối đa36 slots; projections tối đa9.216 bytes serialized **không đồng nghĩa** toàn Java heap chỉ dùng9.216 bytes.
3. **Bottom-K theo hash ổn định dễ tái lập và merge** khi identities/ranks/tie-break thống nhất; không nhầm first-K với random sampling, không dùng MD5 public thay HMAC bảo mật.
4. **Exact uniqueness cần state chính xác.** Fixture giữ tối đa1.000 distinct business keys trong một partition rồi giải phóng; kiểm tra toàn lịch sử cần persistent/external state hoặc có thời hạn rõ.
5. **SQL có thể cần sort và spill** dù kết quả cuối chỉ34 mẫu; phải xem query plan và temp/disk bytes, không gán mọi implementation là O(K) memory.
6. **Parser, reference cache, writer queue, checkpoint và native memory đều có thể làm OOM** dù sampler bounded. Cần budget tổng và kiểm under error storm.
7. **Backpressure không cho phép bỏ mất essential failures/evidence.** Khi sampler writer chậm, chỉ phần diagnostic được giảm theo policy và phải ghi drop reason; data DQ vẫn FAIL/UNKNOWN đúng bằng chứng.
8. **Privacy và trách nhiệm vận hành là phần của thiết kế bộ nhớ.** Samples phải tối thiểu/redacted, giữ TTL, access audit; worker OOM không được làm dashboard báo 0 lỗi.
9. Hiệu năng và quy mô tốt là **giữ được tính đúng, minh bạch về evidence và kiểm soát tài nguyên** cho các chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** — chứ không chỉ giảm số byte đã dùng trong một lần chạy thử.












