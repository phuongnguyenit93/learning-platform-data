# Đo hiệu năng bằng dữ liệu đại diện cho khối lượng thực tế

> **Chương:** Hiệu năng và quy mô  
> **Module:** DATA_QUALITY  
> **Mục tiêu:** Thiết kế benchmark chất lượng dữ liệu dựa trên khối lượng, phân bố và hành vi vận hành thực tế; lấy hồ sơ workload có bằng chứng nhưng không làm lộ dữ liệu nhạy cảm; tạo bộ dữ liệu huấn luyện có thiếu nguồn, NULL/blank, mã sai, replay, skew và đến trễ; đo PostgreSQL và Java 17 theo cùng logic, mẫu số và snapshot; giải thích throughput, latency, tail latency, memory, I/O, CPU, chi phí và scaling; tránh tối ưu nhanh hơn nhưng giảm độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất hoặc kịp thời của kết quả DATA_QUALITY.

## 1. Vấn đề thực sự: benchmark nhanh trên dữ liệu dễ không chứng minh hệ chạy tốt

Một đội vận hành DQ muốn kiểm tra hàng chục triệu sự kiện giao dịch mỗi ngày. Ở laptop, họ thử 10.000 dòng ngẫu nhiên đều, không NULL, không trùng, không đến muộn, không có vấn đề reference và chỉ một rule format. Truy vấn chạy nhanh. Khi chạy production, cùng dịch vụ lại có tình huống:

- Một tenant lớn chiếm gần 90% lưu lượng, làm `GROUP BY` hoặc state store nghiêng về một khóa.
- Một customer ID phổ biến xuất hiện trong phần lớn giao dịch, khiến join, dedup hoặc reference lookup có **hot key**.
- Event đến theo nhịp batch/flash sale, không đều theo giây; P99 latency tăng dù throughput trung bình ổn.
- Có **source partitions hoàn toàn không đến**: câu `COUNT(FAIL)` trên các rows đã nhận có thể bằng 0 nhưng không chứng minh đầy đủ.
- Broker gửi lặp cùng event; consumer có thể nhân đôi effects nếu không idempotent.
- Một nhóm giá trị `customer_id` là SQL NULL hoặc chuỗi rỗng, status sai miền, amount sai nghiệp vụ; các nhánh exception/quarantine làm tốn CPU và I/O.
- Reference snapshot/CDC chưa sẵn, nên DQ trả **INSUFFICIENT_DATA** thay vì FAIL/PASS; rule timeout làm mất kết quả kiểm.
- Nhiều source corrections/backfills, thay đổi current version, làm phải re-evaluate và đối soát consumers.
- Bảng rộng, JSON lớn, tỷ lệ nén/index/cache khác hẳn dữ liệu thử nghiệm.

Vậy benchmark có 10 triệu rows nhưng toàn bộ khóa phân bố đều, không có lỗi và chỉ kiểm trường hợp thuận lợi **vẫn có thể không đại diện**. “Đại diện” là đại diện cho **các yếu tố quyết định chi phí và độ đúng**, không chỉ số dòng.

### 1.1. Hai câu hỏi phải trả lời đồng thời

1. **Performance:** DQ pipeline xử lý bao nhiêu expected records, bao nhiêu bytes, trong bao lâu, với CPU/RAM/I/O/temp spill, P95/P99 và chi phí như thế nào dưới tải mục tiêu?
2. **Correctness/coverage:** Trên chính workload đó, có nhận đủ source scope, phát hiện các lỗi bắt buộc, phân biệt P/F/U/N/A/MISSING_RESULT, tránh xử lý lặp, giữ đúng source revision và chứng minh output/consumer đã nhận đúng phiên bản hay không?

Một pipeline xử lý 20 triệu dòng/giờ nhưng bỏ qua 10% rule instances vì timeout không phải thành công của DATA_QUALITY. Một query có execution time thấp vì lọc nhầm tenant/window hoặc đánh source missing thành `NOT_APPLICABLE` cũng không chứng minh hiệu năng tốt.

### 1.2. Bốn loại benchmark

| Loại | Mục tiêu | Điều không được suy luận quá mức |
| --- | --- | --- |
| **Microbenchmark** | Đo predicate/parse/hash/JVM loop thuần trong điều kiện cố định. | Không đại diện end-to-end pipeline hoặc contention của database. |
| **Query benchmark** | Kiểm plan, rows read, CPU/I/O, sort/hash/spill, grouping trên snapshot. | Không chứng minh source completeness, consumer recovery và real-time SLA. |
| **Pipeline benchmark** | Đo ingest → canonicalize → evaluate → aggregate → persist/consume. | Nếu thiếu source truth/reference, throughput chưa bao hàm DQ correctness. |
| **Capacity/resilience test** | Xác định saturation, retry/late/backfill, backpressure, P99 và recovery under load. | Không thay security/privacy review hoặc kiểm business rules. |

Một bài thực hành nên bắt đầu bằng query benchmark, sau đó mở rộng lên pipeline/capacity và **kiểm lại toàn bộ metric outputs**. Không dùng thời gian một vòng chạy đơn lẻ như kết luận cuối cùng.

### 1.3. Sơ đồ đo có đối soát

```mermaid
flowchart TD
    A["Verified source manifests + workload profile"] --> B["Anonymized/replayable input generator"]
    B --> C["Ingest/parse/canonicalize"]
    C --> D["DQ rules + reference readiness"]
    D --> E["Multi-metric aggregation"]
    E --> F["Versioned metric snapshots"]
    F --> G["Required consumer applied proof"]
    A --> H["Independent correctness oracle"]
    H --> I{"Compare counts, keys, outcomes, versions"}
    F --> I
    I -->|PASS| J["Evaluate latency, throughput, cost"]
    I -->|FAIL or unknown| K["Investigate: benchmark not accepted"]
    J --> L["Capacity decision with headroom"]
```

**Nguyên tắc:** Không chấm điểm tốc độ của một run là thành công khi source/evaluator/consumer evidence còn thiếu.

## 2. “Khối lượng thực tế” cần mô tả bằng một vector, không phải một số

### 2.1. Workload fingerprint

Một bản mô tả workload nên có:

```yaml
workload_profile_id: "dq-pos-profile-v1"
business_grain: "tenant,source,batch,event_id"
observation_window: "historical representative periods"
expected_source_volume:
  daily_p50: "measured separately"
  daily_p95: "measured separately"
  peak_business_window: "measured separately"
logical_vs_transport_deliveries: "separate"
input_width:
  row_bytes_p50: "measured"
  row_bytes_p95: "measured"
  json_payload_size_distribution: "measured"
distribution:
  tenant_share_top1: "measured"
  key_hotspot_share_top1: "measured"
  partition_skew: "measured"
  null_blank_invalid_rate: "measured by rule"
  duplicate_delivery_rate: "measured by stable key"
  correction_and_replay_rate: "measured by revision"
event_time:
  event_to_first_arrival_lag_p50_p95_p99: "measured"
  arrival_burst_p95_p99_per_minute: "measured"
dependencies:
  reference_snapshot_readiness: "measured"
  consumer_lag: "measured"
conditions:
  cache_and_concurrency: "recorded"
  source_schema_rule_versions: "pinned"
privacy: "aggregates and synthetic payloads only"
```

Các chữ `measured` là trường cần điền bằng số liệu đã được xác minh, **không phải số liệu production mà bài tự biết**. Một catalog có định nghĩa nhưng không có quan sát sẽ được ghi là `PROFILE_INCOMPLETE`; đừng bịa “peak production 100.000 rows/s” để tạo benchmark.

### 2.2. Những trục thường làm chi phí tăng không tuyến tính

| Trục | Vì sao quan trọng | Cách đo đại diện |
| --- | --- | --- |
| Expected logical events theo cửa sổ | Quy mô dữ liệu phải kiểm, kể cả source không đến. | Manifest đã chốt, so observed keys. |
| Raw deliveries/event | Retry làm tăng parser/ingest load và nguy cơ duplicate effects. | Delivery ledger trên composite logical key/revision. |
| Width bytes/row | JSON/array/payload lớn làm tăng đọc, parse, network và memory. | Percentiles của serialized bytes, phân tách columns. |
| Tenant/partition skew | Một key hoặc partition lớn thành bottleneck. | Top-N shares, histograms, max/median partition size. |
| High-cardinality grouping | Group/HashAggregate có nhiều state và có thể spill. | Cardinality/group count, approximate exploratory + exact validation. |
| NULL/blank/invalid | Nhánh DQ exception, quarantine, rule evaluation và logging tăng. | Profiling theo phiên bản rule và source cohort. |
| Missing source windows | Không có row để scan, nhưng ảnh hưởng completeness/deadline. | Expected manifest so nguồn đến. |
| Event lag/out-of-order | State retention, watermark và re-evaluation cần thời gian. | Lag distribution và extreme tail per source. |
| Corrections/retractions | Làm cập nhật hoặc rebuild metric/consumer. | Revision rates, age của corrections, affected windows. |
| Reference join fanout | Dễ nhân rows hoặc lookup chậm nếu reference không duy nhất/as-of sai. | Candidate multiplicity, readiness, effective intervals. |
| Số rule/chi phí rule | Regex, parse, lookup, U/N/A branches có chi phí khác nhau. | CPU per rule class, verified outcome coverage. |
| Concurrent readers/writers | Contention, WAL, cache pressure và tail latency. | Mixed workload có đồng thời DQ, ingest, consumer. |
| Index/storage layout | Scan selectivity, compression, temp spill và bloat khác. | Plan/BUFFERS, row width, index size, state age. |

### 2.3. Phân bố quan trọng hơn giá trị trung bình

Hai nguồn đều có trung bình 1 triệu records/giờ:

```text
Source A: ~16,667 events/phút khá đều
Source B: ~1,000,000 events trong một phút,
          59 phút còn lại gần bằng 0
```

Tổng theo giờ giống nhau nhưng peak queue depth, transaction sizes, memory và watermark latency khác biệt rất lớn. Bench chỉ đẩy 16.667 events/phút rồi kết luận có thể chịu “1 triệu/giờ” sẽ sai với source B. Cần đo **burst width**, peak concurrency, p95/p99 arrival rate theo thời gian và recovery sau burst.

### 2.4. Bản ghi ít nhưng khó có thể thống trị thời gian

Một nhóm 0,1% có payload lớn hoặc reference lookup không có index có thể chiếm phần lớn CPU/latency. Khi thiết kế test, giữ **rare-but-expensive cohort** dù stratified sample có thể lấy rất ít bản ghi đó nếu lấy mẫu ngẫu nhiên thuần. Kỹ thuật tốt là oversample nhóm hiếm để kiểm độ bền, đồng thời báo riêng kết quả **performance stress test** và ước lượng production có **trọng số**; không dùng oversample test làm prevalence estimate.

### 2.5. Chất lượng nguồn đo benchmark cũng cần kiểm

Nếu số liệu workload profile đến từ một metric collector đang bị stale hoặc chỉ thu thập successful events, “tỷ lệ duplicate thấp” có thể chỉ vì retries không được log. Profile phải có:

- Source expected/run manifests độc lập với downstream.
- Thời gian đo, as-of, version, owner và dữ liệu thiếu.
- Actual vs expected sample coverage theo partition/tenant/window.
- Phân biệt **event-time**, **first arrival**, **retry arrival**, **processed time**.
- Nguồn tin cậy cho reference/consumer checkpoints và measurement health.

## 3. Thu thập dữ liệu đại diện an toàn và có thể tái lập

### 3.1. Chọn cửa sổ mẫu có chủ đích

Một lịch khảo sát thực tế thường gồm:

1. Ngày hoạt động bình thường (median volume).
2. Ngày cao tải theo business calendar: chốt sổ, khuyến mãi, cuối tháng, kỳ lương hoặc cutover.
3. Khoảng có burst/rate spike đã được quan sát.
4. Source downtime/backfill/replay sau gián đoạn.
5. Thời kỳ schema/rule/reference upgrades và correction.
6. Tenant lớn nhất và nguồn có data dimensions/rows đặc biệt.
7. Cửa sổ rỗng hợp lệ có verified zero-volume manifest **và** cửa sổ đáng lẽ có dữ liệu nhưng không đến.

Tránh lấy mỗi “tuần yên tĩnh” và gọi là tải đại diện. Cũng tránh chỉ dùng tuần peak cực đoan để ước tính **chi phí trung bình**; cần nhiều kịch bản với nhãn đúng và trọng số riêng.

### 3.2. Không sao chép PII production tràn lan để benchmark

Độ đại diện có thể giữ bằng **đặc tính thống kê**, không nhất thiết giữ giá trị cá nhân:

- Giữ phân bố chiều dài/bytes của ID và chuỗi nhưng thay bằng synthetic identifiers.
- Giữ tỷ lệ NULL/blank/invalid với rule applicability và source cohort.
- Giữ correlation giữa tenant, status, amount, lag và retry nếu nó ảnh hưởng workload.
- Giữ histogram/top-N proportions của hot keys bằng pseudonymous synthetic keys.
- Giữ width/shape của JSON, nested fields, cardinality, fragmentation và compression behavior ở mức cho phép.
- Giữ event-time/burst shape đã tổng hợp, không mang raw customer payload hay token.
- Gắn class quyền truy cập, TTL, retention và audit; không đẩy IDs thật lên log metric labels.

**Không chỉ hash đơn giản rồi coi là ẩn danh.** ID có không gian nhỏ hoặc thuộc tính liên quan có thể bị suy ngược; dùng synthetic generation/data governance có phê duyệt và kiểm tái định danh. Nếu một benchmark cần dữ liệu production thực để điều tra bug, xử lý ở môi trường được kiểm soát đúng policy, không xuất dữ liệu tùy tiện.

### 3.3. Khác biệt giữa “đại diện sản xuất” và “stress có chủ đích”

| Dataset | Mục tiêu | Cách báo |
| --- | --- | --- |
| Representative profile | Ước lượng latency/cost/capacity với mix production. | Có weight/coverage/bằng chứng. |
| Peak profile | Kiểm ngưỡng trong cửa sổ cao tải đã biết. | Nêu percentile/period của peak được chọn. |
| Stress beyond peak | Xác định saturation và headroom. | Không mô tả như traffic bình thường. |
| Failure-injection | Thử retry/correction/U/MISSING/sự cố reference. | Trình bày injected rate riêng, không gọi prevalence thật. |
| Minimal deterministic fixture | Đối soát logic/đáp án. | Không dùng kết quả thời gian của 12k rows làm capacity production. |

### 3.4. Bảo vệ định nghĩa khi áp dụng sampling

Lấy 1% rows đã đến không thể chứng minh **completeness của nguồn**, vì 1% không chứa các expected keys hoàn toàn vắng. Nếu cần đo missing source, sample phải xuất phát từ **expected manifest/keyspace** rồi đối chiếu observed presence; hoặc dùng verified counts/sequence theo toàn scope. Tương tự, tỷ lệ FAIL trong sample đã được chọn từ bảng “failed_events” không thể suy thành tỷ lệ lỗi của toàn nguồn.

### 3.5. Tối thiểu cần một báo cáo profile

```text
profile_version, scope, time window, sampling method
source expected/arrived/delivery counts + seal proof
row width p50/p95/p99, payload types
volume/burst rate p50/p95/p99 by time bucket
tenant/partition/key distribution and top-N share
null/blank/invalid/status mixes by rule version
duplicate delivery vs legitimate revisions
event-to-first-arrival p50/p95/p99 and late fraction
reference/truth readiness and rule result collection coverage
consumer applied generations and backfill rates
confidence/uncertainty, missing instruments, privacy controls
```

Nếu thiếu một chiều quan trọng, ghi giới hạn rõ; không lấp bằng số giả rồi công bố benchmark “representative”.

## 4. Fixture xuyên suốt: dữ liệu điều khiển được, có skew và lỗi

Để học cách đo đúng, ta thiết kế một fixture **nhỏ đủ tính được bằng số học**: 12.000 expected logical events của source `POS_A` tại ngày `2026-12-10`. Đây **không phải** một tuyên bố production có 12.000 events; để đo quy mô thật cần calibrate generator và tăng scale theo dữ liệu profile tại mục 3.

### 4.1. Các phân bố có chủ ý

| Thành phần | Cách tạo | Kết quả biết trước |
| --- | --- | --- |
| Expected keys | `n=1..12000` | 12.000 events. |
| Hai tenants | `n<=10800` thuộc T_HOT, còn lại T_COLD | 90% vs 10% expected. |
| Business partitions | `p(n mod 12)` | 12 partitions, mỗi partition 1.000 expected. |
| Missing source | `n mod 200 = 0` | 60 không có raw delivery. |
| Retry delivery | `n mod 250 = 0` trên các events đã nhận | 36 extra deliveries sau loại 12 giao điểm với missing. |
| Customer missing | `n mod 100 = 1` | 120 records: 60 SQL NULL, 60 blank. |
| Hot customer key | Với n mod 10 từ 0 tới 6, nếu customer không missing thì dùng C-HOT | 8.220 arrived records cùng key. |
| Invalid status | `n mod 300 = 2` | 40 invalid codes. |
| PAID amount sai | `n mod 150 = 3` | 80 PAID amounts âm. |
| Event arrival trễ | `n mod 80 = 1` | 150 events trễ >15 phút. |
| Hai lỗi trên một row | `n mod 400 = 1` | 30 vừa thiếu customer vừa đến trễ. |

**Lưu ý:** Các phép modulo tạo đặc điểm xác định được để người học đối soát. Chúng có thể gây các correlation/periodicity *không giống* production. Đây là **correctness + skew fixture**, không phải mô hình production tự nhiên; benchmark đại diện phải hiệu chỉnh từ các phân bố đã đo và kiểm rare cohorts theo thực tế.

### 4.2. Diễn giải số học cố định

- Missing: `12000/200=60` → arrived unique `11940`.
- Retry candidates: `12000/250=48`; những số chia hết cho cả 200 và 250 là bội 1000: `12` → extra deliveries `48−12=36` → raw deliveries `11940+36=11976`.
- Customer missing: `n mod100=1` tạo `120` và không trùng missing source. Half n mod200=1 (NULL) và half n mod200=101 (blank).
- Status invalid: `12000/300=40`, không trùng missing source.
- PAID amount negative: `12000/150=80`, không trùng missing source.
- Late: `12000/80=150`, không trùng missing source.
- Overlap customer missing ∩ late: `n mod400=1` → `30`.
- Các cặp FAIL còn lại không trùng nhau theo residue trong fixture.

Vì vậy:

\[
\mathrm{rule\_fail\_instances}=120+40+80+150=390
\]

\[
\mathrm{distinct\_bad\_logical\_events}
=120+40+80+150-30=360.
\]

**390 vi phạm không có nghĩa 390 events khác nhau sai**. Các nguồn ngoài manifest, reference U, worker MISSING_RESULT và consumer errors cần accounting riêng; fixture hiện đo bốn rule-row flags trên arrived canonical population.

### 4.3. Giả định business rules cho fixture

1. Source đã publish **verified expected manifest** 12.000 keys; after cutoff, 60 missing keys là confirmed completeness FAIL.
2. Mỗi logical `(tenant_id,source_system,batch_id,event_id)` có một authoritative revision trong fixture; duplicate transport delivery không tạo business event mới.
3. `customer_id` bắt buộc; SQL NULL hoặc blank sau `BTRIM` → FAIL.
4. Status hợp lệ gồm PAID, PENDING, CANCELLED, REFUNDED; `UNKNOWN_CODE` → validity FAIL.
5. Rule `PAID_AMOUNT_POSITIVE` chỉ áp trên `status=PAID` hợp lệ. PAID amount ≤0/NULL → FAIL; status khác hợp lệ → verified N/A; status chưa nhận diện → U.
6. Timeliness tính theo **first ingested at − event at**, yêu cầu ≤15 phút; ingest trước event time bất thường cần integrity check riêng.
7. Accuracy thực tế cần independent billing truth; nguồn amount dương không tự chứng minh amount đúng.
8. Rule evaluator trong bài được mô tả bằng SQL predicates; đó không thay **expected-vs-actual DQ execution ledger** ở hệ thật.

### 4.4. Tỷ lệ đã biết nhưng không được dùng làm benchmark production mặc định

`source_arrival_coverage=11940/12000=99,5%`; extra deliveries/arrived logical `36/11940≈0,3015%`; customer missing on arrived `120/11940≈1,005%`; late on arrived `150/11940≈1,256%`; distinct bad events `360/11940≈3,015%`. **Không** gán các tỷ lệ này cho production nếu chưa profiling; chúng chỉ giúp biết test pipeline có bỏ lỗi, đổi grain hay quét đúng scope không.

## 5. PostgreSQL: chuẩn bị fixture với dữ liệu và tải có thể đo được

Chạy SQL thực hành trên **database cô lập**, không phải production. Kích thước fixture 12.000 events chỉ dùng làm oracle số học; kết quả thời gian trên quy mô này không được coi là capacity benchmark production. Các câu `CREATE/INSERT` được thiết kế chạy **một lần trên schema trống**. Với môi trường thật, cân nhắc quota và quyền ghi trước khi tạo synthetic payload.

### 5.1. Tập expected độc lập với deliveries

```sql
CREATE SCHEMA IF NOT EXISTS dq_scale;

CREATE TABLE dq_scale.expected_events (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    partition_key text NOT NULL,
    event_id text NOT NULL,
    manifest_id text NOT NULL,
    manifest_verified boolean NOT NULL,
    due_at timestamptz NOT NULL,
    PRIMARY KEY (
        tenant_id,source_system,batch_id,event_id
    )
);

CREATE INDEX expected_partition_scope_idx
ON dq_scale.expected_events (
    tenant_id,source_system,batch_id,partition_key
);
```

`expected_events` **không** được dựng bằng `SELECT DISTINCT` từ raw: nếu làm vậy, 60 missing events sẽ không xuất hiện trong denominator.

### 5.2. Raw deliveries lưu đủ thông tin để phân biệt replay

```sql
CREATE TABLE dq_scale.raw_deliveries (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    partition_key text NOT NULL,
    event_id text NOT NULL,
    delivery_id text NOT NULL,
    source_revision integer NOT NULL
        CHECK (source_revision >= 1),
    customer_id text,
    status text,
    amount_vnd numeric(18,0),
    event_at timestamptz NOT NULL,
    ingested_at timestamptz NOT NULL,
    payload_hash text NOT NULL,
    payload_bytes_target integer NOT NULL
        CHECK (payload_bytes_target > 0),
    payload_text text NOT NULL,
    PRIMARY KEY (
        tenant_id,source_system,batch_id,delivery_id
    )
);

CREATE INDEX raw_source_revision_idx
ON dq_scale.raw_deliveries (
    tenant_id,source_system,batch_id,
    event_id,source_revision DESC,ingested_at
);
```

`payload_bytes_target` là độ dài **logical payload text**; vì dùng `repeat('X',...)` ở dưới, PostgreSQL có thể nén/TOAST rất mạnh. Vì vậy **không được** dùng kích thước đĩa của fixture này để suy ra chi phí lưu trữ JSON production. Để benchmark physical row width, phải hiệu chỉnh entropy/compression/TOAST theo profile production có phép đo, trên môi trường được phép.

### 5.3. Nạp expected 12.000 keys

```sql
INSERT INTO dq_scale.expected_events (
    tenant_id,source_system,batch_id,partition_key,
    event_id,manifest_id,manifest_verified,due_at
)
SELECT
    CASE WHEN n <= 10800 THEN 'T_HOT'
         ELSE 'T_COLD' END,
    'POS_A','B20261210',
    'p' || (n % 12)::text,
    'O' || LPAD(n::text,6,'0'),
    'MANIFEST-B20261210-V1',true,
    '2026-12-10 12:00:00+07'::timestamptz
FROM generate_series(1,12000) AS g(n);
```

`n mod12` cho mỗi partition p0..p11 đúng **1.000 expected keys**. T_HOT có 10.800 keys, T_COLD có 1.200. Tên tenant chỉ là synthetic label.

### 5.4. Nạp 11.940 logical events đã đến

Các CASE clauses phải khớp bảng giả định ở mục 4. Dùng `event_at` tăng theo giây; `first_ingested_at` sớm hơn 12:00 trong tất cả arrivals fixture:

```sql
WITH n AS (
    SELECT x AS event_number
    FROM generate_series(1,12000) AS g(x)
    WHERE x % 200 <> 0
),
fields AS (
    SELECT
        event_number,
        CASE
          WHEN event_number <= 10800
            THEN 'T_HOT'
          ELSE 'T_COLD'
        END AS tenant_id,
        'p' || (event_number % 12)::text
            AS partition_key,
        'O' || LPAD(event_number::text,6,'0')
            AS event_id,
        'D' || LPAD(event_number::text,6,'0')
            AS delivery_id,
        CASE
          WHEN event_number % 200 = 1 THEN NULL::text
          WHEN event_number % 200 = 101 THEN ''::text
          WHEN event_number % 10 BETWEEN 0 AND 6
            THEN 'C-HOT'
          ELSE 'C-' ||
               LPAD((event_number % 1000)::text,4,'0')
        END AS customer_id,
        CASE
          WHEN event_number % 300 = 2
            THEN 'UNKNOWN_CODE'
          WHEN event_number % 10 BETWEEN 0 AND 6
            THEN 'PAID'
          WHEN event_number % 10 = 7
            THEN 'PENDING'
          WHEN event_number % 10 = 8
            THEN 'CANCELLED'
          ELSE 'REFUNDED'
        END AS status,
        CASE
          WHEN event_number % 150 = 3
            THEN -100::numeric
          WHEN event_number % 10 = 9
            THEN -40::numeric
          WHEN event_number % 10 = 8
            THEN 0::numeric
          ELSE 100::numeric
        END AS amount_vnd,
        CASE
          WHEN event_number % 1000 = 7 THEN 32768
          WHEN event_number % 20 = 0 THEN 4096
          ELSE 256
        END AS payload_bytes_target
    FROM n
),
timed AS (
    SELECT
        f.*,
        '2026-12-10 08:00:00+07'::timestamptz
          + event_number * INTERVAL '1 second'
          AS event_at,
        CASE
          WHEN event_number % 80 = 1
            THEN INTERVAL '30 minutes'
          ELSE INTERVAL '2 seconds'
        END AS first_arrival_lag
    FROM fields AS f
)
INSERT INTO dq_scale.raw_deliveries (
    tenant_id,source_system,batch_id,partition_key,
    event_id,delivery_id,source_revision,customer_id,
    status,amount_vnd,event_at,ingested_at,payload_hash,
    payload_bytes_target,payload_text
)
SELECT
    tenant_id,'POS_A','B20261210',partition_key,
    event_id,delivery_id,1,customer_id,
    status,amount_vnd,
    event_at,event_at+first_arrival_lag,
    md5(event_id || '-fixture-rev1'),
    payload_bytes_target,
    repeat('X',payload_bytes_target)
FROM timed;
```

Các giá trị `md5(...)` chỉ là **fixture checksum label**, không phải chứng cứ an toàn rằng source payload thật được ký/verified; chúng có ích để nhận diện same-revision replay trong bài. Dữ liệu thực cần canonical payload digest/provenance, ACL và collision-aware policy.

### 5.5. Nạp 36 extra deliveries do replay

`n mod250=0` cho 48 candidates; 12 candidate cũng `n mod200=0` nên **không có raw row để copy**. Query sau nhân chính xác 36 events đã nhận, mỗi event thêm một delivery ID khác nhưng cùng logical identity/hash:

```sql
INSERT INTO dq_scale.raw_deliveries (
    tenant_id,source_system,batch_id,partition_key,
    event_id,delivery_id,source_revision,customer_id,
    status,amount_vnd,event_at,ingested_at,payload_hash,
    payload_bytes_target,payload_text
)
SELECT
    tenant_id,source_system,batch_id,partition_key,
    event_id,
    'R' || SUBSTRING(delivery_id FROM 2),
    source_revision,customer_id,
    status,amount_vnd,event_at,
    ingested_at+INTERVAL '60 seconds',
    payload_hash,payload_bytes_target,payload_text
FROM dq_scale.raw_deliveries
WHERE batch_id='B20261210'
  AND delivery_id LIKE 'D%'
  AND SUBSTRING(delivery_id FROM 2)::integer % 250 = 0;
```

Lệnh chỉ chạy một lần; nếu chạy lại, primary key sẽ báo duplicate và không nên chữa bằng cách tắt constraint. Extra deliveries có thể là retry hợp lệ ở transport, nhưng **không được** cộng amount thêm lần nữa ở canonical/business effects.

### 5.6. View canonical cần điều kiện conflict/version

```sql
CREATE VIEW dq_scale.canonical_events AS
SELECT DISTINCT ON (
    tenant_id,source_system,batch_id,event_id
)
    tenant_id,source_system,batch_id,partition_key,
    event_id,source_revision,customer_id,status,
    amount_vnd,event_at,ingested_at,payload_hash,
    payload_bytes_target
FROM dq_scale.raw_deliveries
ORDER BY
    tenant_id,source_system,batch_id,event_id,
    source_revision DESC,ingested_at ASC,delivery_id ASC;
```

Vì source revision đều bằng 1 và replay cùng hash, `DISTINCT ON` trả canonical 11.940 events đúng theo fixture. Trong production, **không** coi câu view này là source truth manager: same-revision khác payload phải quarantine, revision n+1 cần valid-time/source sequence guard và consumer effects phải retract/compensate theo contract.

### 5.7. Kiểm trạng thái dữ liệu trước khi đo thời gian

```sql
WITH raw AS (
    SELECT
      COUNT(*) AS deliveries,
      COUNT(DISTINCT (
          tenant_id,source_system,batch_id,event_id
      )) AS distinct_logical
    FROM dq_scale.raw_deliveries
    WHERE batch_id='B20261210'
),
expected AS (
    SELECT COUNT(*) AS expected_logical
    FROM dq_scale.expected_events
    WHERE batch_id='B20261210'
      AND manifest_verified
),
canonical AS (
    SELECT COUNT(*) AS arrived_logical
    FROM dq_scale.canonical_events
    WHERE batch_id='B20261210'
)
SELECT
    e.expected_logical,
    c.arrived_logical,
    r.deliveries,
    r.distinct_logical,
    e.expected_logical-c.arrived_logical
        AS missing_logical,
    r.deliveries-r.distinct_logical
        AS extra_deliveries
FROM expected AS e
CROSS JOIN canonical AS c
CROSS JOIN raw AS r;
```

Kỳ vọng:

```text
expected_logical = 12000
arrived_logical  = 11940
deliveries      = 11976
distinct_logical= 11940
missing_logical = 60
extra_deliveries= 36
```

Kiểm count **không đủ** nếu một expected key thiếu nhưng một unexpected key tới thay thế; phải kiểm set equality hai chiều ở mục 6. Một benchmark không qua oracle này thì không nên dùng để công bố performance.

## 6. PostgreSQL: xác minh phân bố, thiếu nguồn và skew trước benchmark

### 6.1. Kiểm expected-vs-arrived keys hai chiều

```sql
-- Expected key not present in canonical events.
SELECT e.tenant_id,e.partition_key,e.event_id
FROM dq_scale.expected_events AS e
WHERE e.batch_id='B20261210'
  AND e.manifest_verified
  AND NOT EXISTS (
      SELECT 1
      FROM dq_scale.canonical_events AS c
      WHERE c.tenant_id=e.tenant_id
        AND c.source_system=e.source_system
        AND c.batch_id=e.batch_id
        AND c.event_id=e.event_id
  )
ORDER BY e.event_id;
```

Kỳ vọng **60 rows**, các event numbers 200,400,...,12000. Kiểm chiều ngược:

```sql
-- Arrived canonical key absent from the manifest.
SELECT c.tenant_id,c.partition_key,c.event_id
FROM dq_scale.canonical_events AS c
WHERE c.batch_id='B20261210'
  AND NOT EXISTS (
      SELECT 1
      FROM dq_scale.expected_events AS e
      WHERE e.tenant_id=c.tenant_id
        AND e.source_system=c.source_system
        AND e.batch_id=c.batch_id
        AND e.event_id=c.event_id
  );
```

Kỳ vọng **0 rows**. Nếu manifest chưa `verified/sealed`, missing được coi là `PROVISIONAL/INSUFFICIENT_DATA` tới cutoff được duyệt; fixture đã có verified manifest và due time rõ.

### 6.2. Đo skew per partition

```sql
WITH expected AS (
    SELECT partition_key,COUNT(*) AS expected_count
    FROM dq_scale.expected_events
    WHERE batch_id='B20261210'
    GROUP BY partition_key
),
arrived AS (
    SELECT partition_key,COUNT(*) AS arrived_count
    FROM dq_scale.canonical_events
    WHERE batch_id='B20261210'
    GROUP BY partition_key
),
deliveries AS (
    SELECT partition_key,COUNT(*) AS delivery_count
    FROM dq_scale.raw_deliveries
    WHERE batch_id='B20261210'
    GROUP BY partition_key
)
SELECT
    e.partition_key,e.expected_count,
    COALESCE(a.arrived_count,0) AS arrived_count,
    COALESCE(d.delivery_count,0) AS delivery_count,
    e.expected_count-COALESCE(a.arrived_count,0)
        AS missing_count,
    COALESCE(d.delivery_count,0)
      -COALESCE(a.arrived_count,0)
        AS extra_delivery_count
FROM expected AS e
LEFT JOIN arrived AS a USING (partition_key)
LEFT JOIN deliveries AS d USING (partition_key)
ORDER BY
    SUBSTRING(e.partition_key FROM 2)::integer;
```

Kết quả có thể kiểm bằng residue:

| Partition | Expected | Arrived | Raw deliveries | Missing | Extra deliveries |
| --- | ---: | ---: | ---: | ---: | ---: |
| p0 | 1.000 | 980 | 984 | 20 | 4 |
| p1 | 1.000 | 1.000 | 1.000 | 0 | 0 |
| p2 | 1.000 | 1.000 | 1.008 | 0 | 8 |
| p3 | 1.000 | 1.000 | 1.000 | 0 | 0 |
| p4 | 1.000 | 980 | 984 | 20 | 4 |
| p5 | 1.000 | 1.000 | 1.000 | 0 | 0 |
| p6 | 1.000 | 1.000 | 1.008 | 0 | 8 |
| p7 | 1.000 | 1.000 | 1.000 | 0 | 0 |
| p8 | 1.000 | 980 | 984 | 20 | 4 |
| p9 | 1.000 | 1.000 | 1.000 | 0 | 0 |
| p10 | 1.000 | 1.000 | 1.008 | 0 | 8 |
| p11 | 1.000 | 1.000 | 1.000 | 0 | 0 |
| **Total** | **12.000** | **11.940** | **11.976** | **60** | **36** |

**Không** cộng per-partition distinct customers để suy global distinct customers: một C-HOT có thể có mặt ở mọi partition. Bảng trên cộng được vì source business partitions trong fixture không giao nhau.

### 6.3. Kiểm hot tenants và hot business keys

```sql
SELECT
    tenant_id,
    COUNT(*) AS canonical_events,
    COUNT(*) FILTER (
        WHERE customer_id='C-HOT'
    ) AS hot_customer_events,
    ROUND(
        100.0*COUNT(*) FILTER (
            WHERE customer_id='C-HOT'
        ) / NULLIF(COUNT(*),0),2
    ) AS hot_customer_share_pct
FROM dq_scale.canonical_events
WHERE batch_id='B20261210'
GROUP BY tenant_id
ORDER BY canonical_events DESC;
```

Toàn batch:

```sql
SELECT
    customer_id,
    COUNT(*) AS event_count
FROM dq_scale.canonical_events
WHERE batch_id='B20261210'
  AND customer_id IS NOT NULL
GROUP BY customer_id
ORDER BY event_count DESC
LIMIT 10;
```

Kỳ vọng C-HOT có **8.220 canonical events** (`≈68,84%` của 11.940). Tenant hot có **10.746 arrived** (10.800 expected trừ 54 missing), tenant cold **1.194** (1.200 trừ 6). Đây là **hot-tenant/hot-customer** rất khác dữ liệu đều; nếu join/group key là customer, một state task có thể nóng quá mức. 8.220 là synthetic, không phải đo production.

### 6.4. Đo độ rộng logic, kiểm compression

```sql
SELECT
    payload_bytes_target,
    COUNT(*) AS deliveries,
    MIN(OCTET_LENGTH(payload_text)) AS min_bytes,
    MAX(OCTET_LENGTH(payload_text)) AS max_bytes,
    SUM(OCTET_LENGTH(payload_text)) AS logical_text_bytes
FROM dq_scale.raw_deliveries
WHERE batch_id='B20261210'
GROUP BY payload_bytes_target
ORDER BY payload_bytes_target;
```

Khi chạy **trên raw** gồm 36 replay, counts nhóm 256/4096/32768 có thể khác canonical profile. Muốn biết shape của unique events, xem `payload_bytes_target` từ canonical:

```sql
SELECT payload_bytes_target,COUNT(*) AS canonical_rows
FROM dq_scale.canonical_events
WHERE batch_id='B20261210'
GROUP BY payload_bytes_target
ORDER BY payload_bytes_target;
```

Kỳ vọng **11.388 rows 256 bytes**, **540 rows 4.096 bytes**, **12 rows 32.768 bytes** trong canonical. Phép `OCTET_LENGTH` đo logical bytes của chuỗi ASCII; physical row size phải quan sát `pg_column_size`/`pg_total_relation_size` và TOAST/compression. Dữ liệu `repeat('X')` nén rất tốt; vì vậy không gọi fixture này “độ rộng đĩa representative”.

### 6.5. Đo tail first-arrival lag, không gộp replay time

```sql
SELECT
    COUNT(*) AS arrived,
    COUNT(*) FILTER (
        WHERE ingested_at > event_at
          + INTERVAL '15 minutes'
    ) AS late,
    percentile_cont(0.5) WITHIN GROUP (
        ORDER BY EXTRACT(
            EPOCH FROM (ingested_at-event_at)
        )
    ) AS lag_p50_seconds,
    percentile_cont(0.95) WITHIN GROUP (
        ORDER BY EXTRACT(
            EPOCH FROM (ingested_at-event_at)
        )
    ) AS lag_p95_seconds,
    percentile_cont(0.99) WITHIN GROUP (
        ORDER BY EXTRACT(
            EPOCH FROM (ingested_at-event_at)
        )
    ) AS lag_p99_seconds
FROM dq_scale.canonical_events
WHERE batch_id='B20261210';
```

Kỳ vọng **late=150**, p50=2 giây, p95=2 giây, p99=1.800 giây (30 phút). Khoảng 1,26% rows nằm ở tail 30 phút; nếu chỉ nhìn p95, benchmark sẽ bỏ qua sự cố timeliness nghiêm trọng. Ngưỡng P99 thực tế có thể thay đổi theo window/source/version; **đừng so hai tails của cohorts khác nhau** mà không điều chỉnh.

### 6.6. Phân bố đến theo phút khác phân bố event-time

```sql
SELECT
    DATE_TRUNC('minute',ingested_at) AS arrival_minute,
    COUNT(*) AS arrivals
FROM dq_scale.raw_deliveries
WHERE batch_id='B20261210'
GROUP BY DATE_TRUNC('minute',ingested_at)
ORDER BY arrivals DESC,arrival_minute
LIMIT 10;
```

Đây là profile trên **deliveries** (gồm retries), phù hợp thử ingestion load. Nếu đo DQ rules theo **business event**, cần canonical logical rows và first-arrival time. Khi profile production, còn phải đo peak-per-second và bursts đa phút; fixture có events đều theo giây nên **không** tự mô phỏng flash sale thực tế.

### 6.7. Kiểm không có same-revision payload conflict

```sql
SELECT
    tenant_id,source_system,batch_id,
    event_id,source_revision,
    COUNT(*) AS deliveries,
    COUNT(DISTINCT payload_hash) AS payload_variants
FROM dq_scale.raw_deliveries
GROUP BY
    tenant_id,source_system,batch_id,
    event_id,source_revision
HAVING COUNT(DISTINCT payload_hash)>1;
```

Fixture trả **0 hàng**. Trong production, hash không thay được source-revision semantics: same key/revision khác authoritative value phải điều tra trước khi chọn canonical; correction revision mới không phải duplicate bất hợp lệ.

## 7. PostgreSQL: bộ chỉ số DATA_QUALITY trên đúng grain

Trước khi đo thời gian query, cần một **oracle** để phát hiện sai số do tối ưu JOIN, aggregation hoặc parallelism. Tầng rule flags trên canonical rows sau đây là một mô hình kiểm theo logic, **chưa phải actual evaluator results ledger** trong hệ vận hành.

### 7.1. Rule evaluations dùng chung

```sql
CREATE VIEW dq_scale.rule_flags AS
SELECT
    c.tenant_id,c.source_system,c.batch_id,
    c.partition_key,c.event_id,c.source_revision,
    c.customer_id,c.status,c.amount_vnd,
    c.event_at,c.ingested_at,
    (c.customer_id IS NULL) AS customer_null,
    (
        c.customer_id IS NOT NULL
        AND BTRIM(c.customer_id)=''
    ) AS customer_blank_nonnull,
    (
        c.customer_id IS NULL
        OR BTRIM(c.customer_id)=''
    ) AS customer_missing,
    (
        c.status IS NULL
        OR c.status NOT IN (
            'PAID','PENDING','CANCELLED','REFUNDED'
        )
    ) AS status_invalid,
    CASE
      WHEN c.status IS NULL
        OR c.status NOT IN (
            'PAID','PENDING','CANCELLED','REFUNDED'
        ) THEN 'U'
      WHEN c.status<>'PAID' THEN 'N'
      WHEN c.amount_vnd>0 THEN 'P'
      ELSE 'F'
    END AS paid_amount_outcome,
    (
        c.ingested_at >
        c.event_at + INTERVAL '15 minutes'
    ) AS arrived_late,
    EXTRACT(
        EPOCH FROM (c.ingested_at-c.event_at)
    ) AS first_arrival_lag_seconds
FROM dq_scale.canonical_events AS c;
```

**Rule assumptions:** Một PAID amount NULL được xem là FAIL vì rule yêu cầu amount dương. Status unknown trả U về tính áp dụng của PAID-only rule, nhưng status validity đã FAIL riêng. REFUNDED amount âm hợp lệ đối với quy tắc PAID-only (có thể có quy tắc refund khác). Dữ liệu trong fixture không có NULL timestamp; production phải kiểm timestamp integrity và clock skew trước khi gán arrival âm là “on time”.

### 7.2. Một aggregate trên canonical population

```sql
SELECT
    COUNT(*) AS arrived_logical,
    COUNT(*) FILTER (
        WHERE customer_null
    ) AS customer_null_rows,
    COUNT(*) FILTER (
        WHERE customer_blank_nonnull
    ) AS customer_blank_rows,
    COUNT(*) FILTER (
        WHERE customer_missing
    ) AS customer_missing_rows,
    COUNT(*) FILTER (
        WHERE status_invalid
    ) AS status_invalid_rows,
    COUNT(*) FILTER (
        WHERE paid_amount_outcome='P'
    ) AS paid_amount_pass,
    COUNT(*) FILTER (
        WHERE paid_amount_outcome='F'
    ) AS paid_amount_fail,
    COUNT(*) FILTER (
        WHERE paid_amount_outcome='N'
    ) AS paid_amount_na,
    COUNT(*) FILTER (
        WHERE paid_amount_outcome='U'
    ) AS paid_amount_unknown,
    COUNT(*) FILTER (
        WHERE arrived_late
    ) AS late_rows,
    COUNT(*) FILTER (
        WHERE customer_missing
           OR status_invalid
           OR paid_amount_outcome='F'
           OR arrived_late
    ) AS bad_logical_rows,
    SUM(
        customer_missing::integer
       +status_invalid::integer
       +(paid_amount_outcome='F')::integer
       +arrived_late::integer
    ) AS rule_fail_instances,
    SUM(amount_vnd) AS observed_amount_vnd,
    SUM(amount_vnd) FILTER (
        WHERE status='PAID'
    ) AS observed_paid_amount_vnd
FROM dq_scale.rule_flags
WHERE batch_id='B20261210';
```

Kết quả **phải bằng**:

| Chỉ số | Giá trị |
| --- | ---: |
| Arrived canonical | 11.940 |
| Customer SQL NULL / blank | 60 / 60 |
| Customer missing | 120 |
| Status invalid | 40 |
| PAID amount P/F/N/A/U | 8.220 / 80 / 3.600 / 40 |
| Arrived late (>15 phút) | 150 |
| Distinct logical rows có ≥1 FAIL | 360 |
| Tổng rule FAIL instances | 390 |
| SUM amount trên canonical (VND) | 890.000 |
| SUM amount chỉ status PAID (VND) | 814.000 |

Kiểm amount bằng số học: 8.340 records có residue n mod10 thuộc 0..6 sau source missing; 80 trong đó là -100 thay vì +100 → `8340×100−80×200=818000`. Các residue 7,8,9 lần lượt đóng góp +120000, 0, -48000 → **890000**. Trong 8.340 records thuộc residue PAID, có 40 status UNKNOWN_CODE, mỗi record amount +100 → SUM của status PAID **814000**.

**Chú ý:** SUM 890.000 và 814.000 là **observed amounts**, không chứng minh accuracy so với invoice truth. Đó là số học của fixture, không phải doanh thu đã được đối soát độc lập.

### 7.3. Kết hợp source completeness với row rules bằng manifest LEFT JOIN

```sql
WITH joined AS (
    SELECT
        e.tenant_id,e.partition_key,
        e.event_id AS expected_event_id,
        r.event_id AS arrived_event_id,
        r.customer_missing,r.status_invalid,
        r.paid_amount_outcome,r.arrived_late,
        r.amount_vnd
    FROM dq_scale.expected_events AS e
    LEFT JOIN dq_scale.rule_flags AS r
      ON r.tenant_id=e.tenant_id
     AND r.source_system=e.source_system
     AND r.batch_id=e.batch_id
     AND r.event_id=e.event_id
    WHERE e.batch_id='B20261210'
      AND e.manifest_verified
),
aggregates AS (
    SELECT
        CASE
          WHEN GROUPING(tenant_id)=1
            THEN 'ALL_TENANTS'
          ELSE tenant_id
        END AS tenant_level,
        CASE
          WHEN GROUPING(partition_key)=1
            THEN 'ALL_PARTITIONS'
          ELSE partition_key
        END AS partition_level,
        GROUPING(tenant_id) AS tenant_total_flag,
        GROUPING(partition_key) AS partition_total_flag,
        COUNT(*) AS expected,
        COUNT(arrived_event_id) AS arrived,
        COUNT(*) FILTER (
            WHERE arrived_event_id IS NULL
        ) AS missing_source,
        COUNT(*) FILTER (
            WHERE arrived_event_id IS NOT NULL
              AND customer_missing
        ) AS customer_fail,
        COUNT(*) FILTER (
            WHERE arrived_event_id IS NOT NULL
              AND status_invalid
        ) AS status_fail,
        COUNT(*) FILTER (
            WHERE arrived_event_id IS NOT NULL
              AND paid_amount_outcome='P'
        ) AS paid_pass,
        COUNT(*) FILTER (
            WHERE arrived_event_id IS NOT NULL
              AND paid_amount_outcome='F'
        ) AS paid_fail,
        COUNT(*) FILTER (
            WHERE arrived_event_id IS NOT NULL
              AND paid_amount_outcome='N'
        ) AS paid_na,
        COUNT(*) FILTER (
            WHERE arrived_event_id IS NOT NULL
              AND paid_amount_outcome='U'
        ) AS paid_unknown,
        COUNT(*) FILTER (
            WHERE arrived_event_id IS NOT NULL
              AND arrived_late
        ) AS late,
        COUNT(*) FILTER (
            WHERE arrived_event_id IS NOT NULL
              AND (
                  customer_missing OR status_invalid
                  OR paid_amount_outcome='F'
                  OR arrived_late
              )
        ) AS bad_logical_rows,
        SUM(amount_vnd) AS observed_amount_vnd
    FROM joined
    GROUP BY GROUPING SETS (
        (tenant_id,partition_key),
        (tenant_id),
        ()
    )
)
SELECT
    tenant_level,partition_level,
    tenant_total_flag,partition_total_flag,
    expected,arrived,missing_source,
    customer_fail,status_fail,
    paid_pass,paid_fail,paid_na,paid_unknown,
    late,bad_logical_rows,observed_amount_vnd,
    ROUND(
        arrived::numeric / NULLIF(expected,0),4
    ) AS arrival_coverage,
    ROUND(
        paid_pass::numeric
        / NULLIF(paid_pass+paid_fail,0),4
    ) AS paid_amount_pass_share
FROM aggregates
ORDER BY tenant_total_flag,tenant_level,
         partition_total_flag,partition_level;
```

Đây là **một aggregate logic trên tập joined**, không phải một physical scan: PostgreSQL còn phải đọc expected, canonical/raw, có thể sort/unique/join và tính GROUPING SETS. Cột `expected` được đếm từ **verified manifest**, nên 60 keys hoàn toàn không đến vẫn còn trong output.

### 7.4. Hai tỷ lệ không được tráo mẫu số

\[
\mathrm{source\_arrival\_coverage}
=\frac{11940}{12000}=99{,}5\%.
\]

\[
\mathrm{paid\_amount\_pass\_share}
=\frac{8220}{8220+80}
\approx99{,}0361\%.
\]

Trường hợp amount N/A=3.600, U=40 **không được** cho vào denominator của rule PAID-only. Source arrivals chưa đủ 60 không được mặc định là row-level PAID FAIL, vì những rows đó chưa được kiểm predicate. Để đo end-to-end source+quality gate, thiết kế một SLI composite **có mẫu số và điều kiện evidence riêng**, không tráo tỷ lệ của hai phép đo.

### 7.5. Bẫy count đúng nhưng tập khóa sai

Ví dụ source thiếu event O000200 nhưng lại có một unexpected event X; arrived=expected về tổng số. Query `COUNT(*)` có thể báo 100% trong khi set không đúng. Muốn verified source coverage cần **anti-join hai chiều**, source manifest signature/sequence và không có duplicate canonical key. Count-level manifest chỉ chứng minh count-level completeness, không chứng minh all expected logical keys present.

### 7.6. Actual rule results khác computed rule flags

View `dq_scale.rule_flags` suy outcomes bằng SQL trực tiếp. Nó **không chứng minh** một production rule worker đã thực thi và persist trusted decisions. Với benchmark end-to-end cần expected rule instances và bảng actual result có:

```text
source key/version + rule ID/version
applicability snapshot + reference as-of
attempt ID + execution state
outcome P/F/U/verified N/A when succeeded
input payload hash + evidence seal
evaluated_at + collection/commit timestamp
```

LEFT JOIN expected → actual để đếm `MISSING_RESULT` hoặc stale/mismatched outputs, không cho `COUNT(FAIL)=0` khi worker timeout trở thành một điểm benchmark thành công.

## 8. Benchmark PostgreSQL đúng cách: plan, cache, workload, nguồn lực

### 8.1. Tách thời gian “tạo test data” khỏi “xử lý workload”

Nếu benchmark đo cả `generate_series`, tính MD5 và `INSERT` thì số đo gồm **chi phí generator**, không chỉ DQ query. Để đánh giá query engine, seed data **một lần** trên staging, verify fixture và thống kê, sau đó chạy các SELECT theo cùng snapshot. Để đánh giá ingestion/ETL end-to-end, đo generator hoặc event producer **riêng**, sau đó đo ingest→persist và tổng khi cần; không tráo hai đại lượng.

### 8.2. Refresh statistics sau seed và ghi điều kiện thí nghiệm

```sql
ANALYZE dq_scale.expected_events;
ANALYZE dq_scale.raw_deliveries;

SELECT
    current_setting('server_version') AS postgres_version,
    current_setting('work_mem') AS work_mem,
    current_setting('max_parallel_workers_per_gather')
        AS parallel_workers_per_gather;
```

Trong hệ thật cần ghi rowcount/indexes, storage layout, vacuum/bloat, concurrency, RAM/CPU, disk class, warm/cold cache regime, connection pool và data snapshot digest. **Không** tự đổi `work_mem` hoặc tắt `enable_seqscan` ở production chỉ để ép plan đẹp; đánh giá mọi cấu hình trên môi trường thử được kiểm soát.

### 8.3. Baseline: một phép đo một query

```sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE, SETTINGS)
SELECT COUNT(*) AS n
FROM dq_scale.canonical_events
WHERE batch_id='B20261210';

EXPLAIN (ANALYZE, BUFFERS, VERBOSE, SETTINGS)
SELECT COUNT(*) AS missing_customer
FROM dq_scale.canonical_events
WHERE batch_id='B20261210'
  AND (
      customer_id IS NULL
      OR BTRIM(customer_id)=''
  );
```

Hai truy vấn này cùng dùng canonical view; có thể lặp sort/unique nếu planner không tái sử dụng kết quả qua statements. Nhưng **hai query không tự động tốn đúng 2× I/O** vì cache/index/parallelism khác nhau. Chỉ kết luận sau khi đo kế hoạch và resource counters.

### 8.4. Combined: tính nhiều metrics trên cùng input

```sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE, SETTINGS)
SELECT
    COUNT(*) AS arrived,
    COUNT(*) FILTER (
        WHERE customer_missing
    ) AS customer_missing,
    COUNT(*) FILTER (
        WHERE status_invalid
    ) AS invalid_status,
    COUNT(*) FILTER (
        WHERE paid_amount_outcome='F'
    ) AS invalid_paid_amount,
    COUNT(*) FILTER (
        WHERE arrived_late
    ) AS late,
    SUM(amount_vnd) AS amount_vnd
FROM dq_scale.rule_flags
WHERE batch_id='B20261210';
```

Nếu truy vấn này nhanh hơn tổng nhiều truy vấn riêng, xem có giảm bytes read, repeated sorting, planning/startup hay temp spill không. Nếu nó chậm hơn, kiểm CPU predicates, view inlining, scan width, parallelism và contention. Đừng chỉ đổi cách viết rồi kết luận không đo.

### 8.5. Các node kế hoạch phải hiểu

| Tín hiệu trong `EXPLAIN` | Khả năng gây chi phí | Cách kiểm |
| --- | --- | --- |
| `Seq Scan`/`Parallel Seq Scan` | Đọc nhiều rows; có thể hợp lý với full batch. | Actual rows/blocks, selectivity, bandwidth. |
| `Index Scan`/`Index Only Scan` | Nhiều random reads hoặc visibility map. | Heap fetches, buffers, hit ratio. |
| `Sort/Unique` | Canonical `DISTINCT ON`/version ordering. | Sort method, memory, disk spill. |
| `HashAggregate`/`GroupAggregate` | Số groups, hash state và sort. | Batches, memory, temp written. |
| `Hash Join`/`Nested Loop`/`Merge Join` | Manifest/reference join cost và fanout. | Estimates vs actual rows, duplicates. |
| `Materialize`/`CTE Scan` | Cache intermediate, có thể tốn memory/disk. | Rows reused, temp read/write. |
| `Buffers shared hit/read` | Cache vs physical reads. | Ghi warm/cold regime, không cộng nhầm. |
| `temp read/written` | Sort/hash spill. | Dung lượng, storage contention, per-worker. |
| `Planning Time/Execution Time` | Startup/query engine. | Nhiều runs và end-to-end latency khác nhau. |

Một `SELECT` aggregate có thể đi qua nhiều nodes/scan trung gian; “một lượt quét logic” không đảm bảo “một lượt I/O vật lý”.

### 8.6. Đo đại diện theo nhiều phạm vi tải

| Kịch bản | Mục đích | Những gì phải giữ |
| --- | --- | --- |
| Median day | Cost trung bình và steady-state. | Source mix, typical payload, usual concurrency. |
| High-volume day | Kiểm kế hoạch scan/index và memory ở tải lớn. | Realistic rowcount+width+skew. |
| Burst minute | Kiểm queues/backpressure/P99. | Arrival schedule và peak width. |
| High-null/high-invalid | Kiểm exception/quarantine path. | Rule eligibility, logging volume và error sinks. |
| Replay/backfill | Kiểm duplicate/correction/idempotent effects. | Stable keys/source versions. |
| Reference-degraded | Kiểm U, lookup retries, missing result gates. | Reference readiness và timeouts. |
| Concurrent mixed workload | Kiểm ảnh hưởng ingest/DQ/consumer đồng thời. | Transactions, job mix, pool sizes. |

Không coi kịch bản stress tệ nhất là workload trung bình nếu nó được over-sample để phá ngưỡng. **Báo chi phí/capacity theo từng scenario**, sau đó nếu cần dự báo trung bình thì kết hợp theo **tần suất kịch bản có bằng chứng**.

### 8.7. Execution plan không là toàn bộ sự thật của hệ

`EXPLAIN ANALYZE` của SELECT không đo hết network queue, serialization, Python/Java parse, ingest, checkpoint, rule worker execution, outbox, consumer applied lag và business SLA. Đo thêm:

```text
source_expected_to_arrived_lag
raw_ingest_latency
canonicalize/revision_guard_latency
rule_queue_wait + rule_execution_latency
reference_lookup_latency and U rate
metric_snapshot_seal_latency
outbox_to_consumer_applied_latency
end_to_end_expected_window_completion
```

Một query 500 ms không đảm bảo báo cáo sẵn trong 500 ms nếu nguồn tới muộn, reference chưa sealed hoặc consumer phải rebuild hơn 20 phút.

### 8.8. Cách chống benchmark bị lệch vì cache

Thực hiện nhiều runs với thứ tự cân bằng (ví dụ ABBA hoặc randomization có seed), có warm-up cho phương án cần đo warm-cache, ghi cache regime riêng. Tránh reset OS/database caches trên shared production. Dùng median và p95/p99 thực nghiệm khi đủ samples, giữ distribution và confidence/uncertainty. Nếu chỉ có 3 lần chạy, đừng tuyên bố “P99 chắc chắn dưới ngưỡng”.

## 9. Lấy mẫu đại diện: phân tầng, trọng số và các bẫy thống kê

### 9.1. Vì sao lấy 1% ngẫu nhiên vẫn chưa đủ?

Nếu true rate của một loại lỗi hiếm là 0,1%, một mẫu 100 events có xác suất không thấy lỗi khoảng:

\[
(1-0{,}001)^{100}\approx90{,}48\%.
\]

Do đó việc “không thấy lỗi” trong 100 rows **không chứng minh tỷ lệ lỗi bằng 0**. Với performance, một sample quá nhỏ còn không chứa được nhóm payload rộng, out-of-order tail, source correction hoặc hot-key pressure. Cũng không thể suy thời gian xử lý 1% data bằng cách nhân đúng 100 lần: memory/spill, cache và phân vùng có thể làm scaling phi tuyến.

### 9.2. Bẫy lấy mẫu chu kỳ đúng vào chu kỳ lỗi

Trong fixture, source missing khi `n mod200=0`. Giả sử người học chọn “1% expected keys” bằng điều kiện `n mod100=0`:

- Trong 12.000 expected, chọn đúng 120 keys.
- Có 60 missing keys (mọi bội 200 đều thuộc nhóm chọn).
- Mẫu báo **missing rate=60/120=50%**.
- True missing rate của toàn fixture là **60/12000=0,5%**.

Nếu chọn `n mod100=1` thì cả 120 keys đều đã đến và mẫu báo **0% missing**. Cùng kích thước mẫu, hai cách chọn dẫn đến 0%, 50% trong khi truth là 0,5%. Đây là **periodic aliasing**: chọn theo ID có cấu trúc tương quan với cách lỗi được tạo.

Truy vấn để nhìn bẫy:

```sql
WITH checked AS (
    SELECT
        e.event_id,
        SUBSTRING(e.event_id FROM 2)::integer AS n,
        (
            c.event_id IS NULL
        ) AS missing
    FROM dq_scale.expected_events AS e
    LEFT JOIN dq_scale.canonical_events AS c
      ON c.tenant_id=e.tenant_id
     AND c.source_system=e.source_system
     AND c.batch_id=e.batch_id
     AND c.event_id=e.event_id
    WHERE e.batch_id='B20261210'
      AND e.manifest_verified
)
SELECT
    n % 100 AS sample_residue,
    COUNT(*) AS sampled_expected,
    COUNT(*) FILTER (WHERE missing) AS sampled_missing,
    ROUND(
        100.0*COUNT(*) FILTER (WHERE missing)
        / NULLIF(COUNT(*),0),2
    ) AS missing_pct
FROM checked
WHERE n % 100 IN (0,1)
GROUP BY n % 100
ORDER BY sample_residue;
```

Kết quả `sample_residue=0 → 120 expected, 60 missing, 50%`; `sample_residue=1 → 120 expected, 0 missing, 0%`. Vì vậy lấy mẫu theo modulo của IDs/partition trong hệ có periodic windows có thể gây sai lệch thảm họa.

### 9.3. Lấy mẫu hash ổn định theo key rồi phân tầng

Một lựa chọn để lấy mẫu có seed tái lập:

```sql
-- Roughly 2/16 = 12.5% hash sample:
SELECT e.tenant_id,e.partition_key,e.event_id
FROM dq_scale.expected_events AS e
WHERE e.batch_id='B20261210'
  AND e.manifest_verified
  AND LEFT(
      md5(
          e.tenant_id || '|' ||
          e.event_id || '|seed-v1'
      ),1
  ) IN ('0','1');
```

**Đây là hash-based pseudo-random selection**, không bảo đảm chính xác 12,5% từng nhóm khi finite sample, và MD5 dùng cho sampling fixture **không** là tiêu chuẩn ẩn danh hóa/canonical payload integrity. Với các tenant/partition ít dữ liệu, cần lấy mẫu có kiểm soát per stratum; không để hash sample vô tình không có các rare cohorts quan trọng.

### 9.4. Phân tầng theo tải/risk có ý nghĩa

Trong production thường phân tầng bởi:

```text
tenant tier (hot / normal / rare)
source system and schema version
business window (normal / peak / recovery)
partition and key hotness bucket
payload width bucket
status/rule applicability bucket
first-arrival lag bucket
retry/revision category
reference readiness and consumer tier
```

Không nhân tất cả trục với nhau thành một Cartesian grid khổng lồ không có dữ liệu; chọn **các interaction có khả năng gây chi phí hoặc sai DQ**. Nếu một số rare strata có sample size thấp, báo uncertainty và tăng sample có chủ đích.

### 9.5. Trọng số để ước lượng population

Fixture có hai tenant classes: T_HOT chiếm 90% expected, T_COLD 10%. Giả sử vì muốn kiểm tenant nhỏ kỹ, ta lấy 200 expected keys từ mỗi nhóm (tổng 400). **Không** lấy mean đơn giản hai tỷ lệ mẫu để ước lượng toàn nguồn:

\[
\widehat{p}_{\text{weighted}}
=0{,}9\widehat{p}_{\text{hot}}
+0{,}1\widehat{p}_{\text{cold}}.
\]

Tương tự, một đơn vị từ T_HOT đại diện khoảng `10800/200=54` expected keys; từ T_COLD đại diện `1200/200=6` keys. Với design-weighted estimator:

\[
\widehat{p}=
\frac{\sum_{i\in sample}w_i y_i}
{\sum_{i\in sample}w_i}
\]

với `y_i=1` nếu có defect xác nhận, 0 nếu không; trọng số `w_i=N_h/n_h` của stratum h khi mẫu được rút xác suất phù hợp. Nếu missing truth/selection bias, công thức không tự chữa được; cần báo tầng không quan sát.

### 9.6. Oversample lỗi hiếm để stress khác ước lượng incidence

Một test muốn bảo đảm parser xử lý 500 trường hợp malformed JSON có thể **cố ý** đẩy malformed rate lên 20%. Điều đó hữu ích để tìm CPU bottleneck/quarantine saturation, nhưng không được nói production có 20% malformed. Báo:

```yaml
scenario: "INJECTED_MALFORMED_STRESS"
malformed_ratio_in_test: 0.20
origin: "synthetically injected"
production_prevalence: "not estimated by this run"
purpose: "failure-path capacity and isolation"
```

Nếu muốn forecast chi phí trung bình, phải chạy **representative mix** riêng và ghép theo occurrence weights đã được xác minh. Với performance có nonlinear queue/contention effects, không luôn được lấy weighted average của per-scenario latencies để suy P99 của toàn hệ.

### 9.7. Effective sample size và độ bất định

Với trọng số dương, một chỉ số diagnostic đơn giản:

\[
n_{\mathrm{eff}}\approx
\frac{(\sum_i w_i)^2}{\sum_i w_i^2}.
\]

Nếu vài sample rows có trọng số cực lớn, `n_eff` có thể thấp hơn nhiều so với n raw. Đây là chỉ dấu về độ ổn định, **không thay thiết kế ước lượng variance đúng cho sampling scheme**. Đối với p99 event latency hoặc rare defects, cần đủ observations ở tail; một sample 100 rows không đủ để công bố p99 đáng tin với nhiều chữ số thập phân.

### 9.8. Sampling không thay exact hard gates

Có thể lấy mẫu để profiling/discover hot keys hoặc estimate payload width. Nhưng các điều kiện bắt buộc như **all expected source partitions arrived**, **zero duplicate financial effects**, **mandatory rule coverage**, **verified customer references cho các khoản thanh toán quan trọng** có thể cần exact check trên scope được duyệt. Không lấy “không thấy lỗi trong 5.000 sample records” làm proof 100% toàn batch nếu business policy yêu cầu kiểm toàn bộ.

## 10. Từ fixture thành bộ sinh tải quy mô đại diện

### 10.1. Chọn tỷ lệ mở rộng và kịch bản trước khi benchmark

Giữ một fixture nhỏ **12.000 expected** để kiểm SQL/Java trước; sau đó benchmark trên các dataset lớn được **cấu hình theo profile**:

| Scale label | Expected logical keys | Dùng để |
| --- | ---: | --- |
| correctness | 12.000 | Assertions, edge cases, arithmetic. |
| small | 120.000 | Kiểm planner/cache, warm-up, basic indexes. |
| medium | 1.200.000 | Kiểm hash/sort memory, partition pruning. |
| large | 12.000.000 | Tìm throughput bottleneck, spill, WAL/storage. |
| representative peak | **Do profile production quyết định** | Replay peak arrival/burst/width/concurrency. |
| stress | **Trên peak đã đo, theo risk policy** | Saturation/recovery và headroom. |

Các số 120k/1,2m/12m là **mức thí nghiệm gợi ý**, không phải cam kết tạo/chạy chúng và không phải số liệu thực của module. Dataset production có thể nhỏ/lớn khác hoàn toàn.

### 10.2. Điều phải giữ khi scale

Không chỉ `generate_series(1,12000000)` rồi báo “đại diện”, vì các modulo được cố định trong fixture chỉ giữ một số tỷ lệ **trung bình**, không giữ:

- Arrival bursts và burst duration phân bố theo thời gian.
- Correlation giữa status/amount/tenant/tier và reference joins.
- Rare 32KiB/1MiB payload clusters cùng entropy/compression thực.
- Hot customer key’s multi-tenant scope và reference fanout.
- Corrections per source version, out-of-order/CDC lags.
- Tốc độ dữ liệu mới đến trong lúc DQ job đang chạy (concurrency).
- Tỷ lệ zero-volume legitimate partitions và missing windows không có row.
- Cache/index/table bloat/vacuum/WAL thực.

Nên tách **shape generation** (distribution/keys/payload/temporal schedule) khỏi **scale factor**. Sau khi tạo, chạy profile lại và so với target histograms; nếu sai lệch quá tolerance, dừng benchmark thay vì dùng số liệu sai.

### 10.3. Ví dụ cấu hình generation theo profile

```yaml
scenario_id: "POS_A_REPRESENTATIVE_PEAK_V1"
profile_evidence_ref: "restricted-profile-placeholder"
source_manifest_version: "manifest-profile-v1"
seed: 20261210
target_expected_logical_events: 1200000
tenant_distribution:
  hot_tier_share: 0.90
  cold_tier_share: 0.10
partition_distribution:
  type: "empirical_histogram"
  histogram_ref: "restricted-partition-hist-placeholder"
payload_width:
  type: "empirical_joint_distribution"
  correlated_with: ["tenant_tier","status","source_version"]
arrival_pattern:
  type: "empirical_time_buckets"
  bucket_seconds: 1
  peak_trace_ref: "restricted-arrival-curve-placeholder"
replay_and_corrections:
  per_source_revision: true
  first_delivery_vs_retry: "separate distributions"
quality_cases:
  null_blank_invalid: "conditional on source and schema"
  source_missing: "manifest-driven, not row filtering alone"
  reference_unavailable: "separate injected scenario"
privacy:
  synthetic_only: true
  no_production_identifiers: true
validation:
  compare_generated_vs_target_histograms: true
  require_expected_key_set_checks: true
  require_rule_outcome_oracle: true
```

Đây là **khuôn cấu hình, không phải dữ liệu profile thật**. Đội thực thi phải điền refs, thresholds và lịch arrival từ quan sát đã xác minh; không dùng giả số để kết luận hệ có capacity đạt production.

### 10.4. Correlation quan trọng hơn marginal ratios

Giả sử production có 2% payload lớn, nhưng **80% payload lớn xuất hiện trong một tenant rất nóng**, đúng lúc chốt batch. Một generator chỉ giữ `P(payload lớn)=2%` và `P(tenant hot)=90%` nhưng phân phối các biến độc lập có thể đánh giá thấp peak memory của một worker. Cần kiểm joint distributions hoặc ít nhất các critical interactions: `tenant×payload_width×arrival_burst`, `status×amount×rule_cost` và `reference_readiness×replay`.

### 10.5. Không nhầm row width logical với row width vật lý

Trong fixture, `repeat('X',32768)` biểu diễn logical text lớn nhưng PostgreSQL nén dễ. Khi benchmark thực:

```sql
SELECT
    COUNT(*) AS rows_seen,
    MIN(OCTET_LENGTH(payload_text)) AS logical_min,
    MAX(OCTET_LENGTH(payload_text)) AS logical_max,
    SUM(OCTET_LENGTH(payload_text)) AS logical_total,
    SUM(pg_column_size(payload_text)) AS stored_value_sizes
FROM dq_scale.raw_deliveries
WHERE batch_id='B20261210';
```

`pg_column_size` cung cấp tín hiệu kích thước representation của giá trị, nhưng **không** phản ánh toàn bộ page/index/WAL overhead hoặc disk throughput; cần đo `pg_total_relation_size`, TOAST, index sizes và actual I/O counters theo môi trường. Đừng dùng một chuỗi X nén 100× để suy khả năng đọc 1TB JSON đa dạng trong production.

### 10.6. Cân bằng lỗi đại diện và failure injection

Tạo hai bộ:

- **Representative:** tỷ lệ NULL, blank, invalid, retries, late, corrections từ empirical profile đã xác minh, source/tenant mix đúng.
- **Stress:** tăng từng rủi ro lên mức có chủ đích để kiểm giới hạn (ví dụ 10× retry, reference timeout, pathological skew, 100% one-partition backlog), và ghi rõ injection config.

Khi performance regression xảy ra, chạy one-factor-at-a-time hoặc factorial experiments có kiểm soát để xác định biến ảnh hưởng. Không đồng thời thay row width, hot-key frequency và rule count mà kết luận chỉ một biến gây ra chậm.

### 10.7. Metadata và reproducibility

Mỗi dataset cần:

```text
dataset_id + generator_version + seed
source expected manifest ID and verified cutoff
row_count/bytes/hash and source_revision policy
tenant/partition/key/status/width/lag histograms
intended scenario vs observed post-generation profile
source schema/rule/reference catalog versions
privacy classification, retention, owner
creation timestamp, data refresh/restatement policy
```

Để so query A/B, kiểm **input digest/profile** giống nhau hoặc tương đương trong phạm vi chính sách. “Cùng số rows” không đủ nếu key skew/width/late/ref cohorts khác.

## 11. Đọc đường cong scale, throughput, latency và điểm bão hòa

### 11.1. Throughput phải có đơn vị và population

\[
\mathrm{throughput}_{\mathrm{canonical}}
=\frac{\#\text{canonical logical records actually verified}}
{\text{elapsed wall-clock seconds}}.
\]

Nguồn có 12.000 expected và 11.940 arrived: một job xử lý 11.940 records trong 4 giây có `2985 canonical records/s`; **không** báo 3.000 records/s chỉ vì 12.000 expected trừ cho 4 giây. Có thể công bố song song `expected scope completion rate` và source coverage. Nếu pipeline còn source missing/metric MISSING, throughput cao không tự hợp thức hóa chất lượng.

### 11.2. Latency theo stage và end-to-end

```text
event occurred
  -> first source arrival
  -> raw durable write
  -> queue start
  -> parser + rule evaluation
  -> metric run sealed
  -> required consumer applied
```

Đo từng khoảng với correlation ID và đúng clock basis. Event-time sang ingest phụ thuộc nguồn; processor time không thể sửa event cũ đến trễ. **End-to-end latency** đến consumer không bằng execution time của một query SQL. Nếu clocks skew, negative durations phải được điều tra, không lấy `ABS` để làm số đẹp.

### 11.3. P50/P95/P99 kể cả các runs xấu

Với 100 benchmark runs độc lập (một số lượng ví dụ), tính latency distribution và tail, không chỉ `AVG`. Quy định rõ:

- Latency của **mỗi event**, **mỗi batch**, hay **mỗi run** (ba populations khác).
- Percentile algorithm (nearest-rank, interpolated, t-digest...) và sample size.
- Timeout/cancelled runs được accounting **không bị loại im lặng**.
- Warm-up/cold-cache/concurrency và run order.
- 95% confidence interval nếu mục tiêu là so sánh thống kê, hoặc báo variance/uncertainty phù hợp.

Đừng gọi số lớn nhất trong 5 lần chạy là “P99 ổn định”; high percentile cần đủ mẫu đúng grain.

### 11.4. Saturation và queue growth

Một mô hình giả định:

```text
arrival rate during burst = 3,000 logical events/s
verified service rate      = 2,400 logical events/s
burst duration             = 60 seconds

approximate backlog growth:
  (3,000-2,400)*60 = 36,000 logical events
```

Nếu sau burst arrivals giảm còn 1.500/s và service vẫn đạt 2.400/s, **net drain rate** khoảng 900/s → cần tối thiểu khoảng `36000/900=40 giây` để giải phóng queue, **nếu** rates ổn định, không có retries, resource contention hay pause khác. Đây là mô hình hàng đợi minh họa, **không phải kết quả đo môi trường thực**. Nếu service capacity giảm khi queue dài, recovery có thể lâu hơn rất nhiều.

### 11.5. Capacity phải tính headroom và dependency

Một bảng acceptance thực tế có thể gồm:

| Câu hỏi | Số đo cần |
| --- | --- |
| Peak workload có hoàn thành trước business deadline? | Source seal→DQ verified snapshot→consumer applied time. |
| Throughput đủ khi ingest/queries cùng chạy? | Verified events/s under concurrent mixed load. |
| Memory có vượt giới hạn khi hot key tăng? | Peak RSS, hash-state, spill, GC, queue state. |
| Reference lookup có làm U/timeouts tăng? | Snapshot readiness, lookup latency, MISSING_RESULT count. |
| Replay/backfill có gây duplicate effects? | Idempotency/revision proof, source/consumer reconciliation. |
| Có bao nhiêu buffer cho burst? | Queue growth, recovery time, backpressure and disk budget. |
| CPU/network/disk đã sát bão hòa? | Per-resource percentiles, queue wait, read/write bytes/s. |

Không lấy một “headroom 30%” tùy ý làm chuẩn cho mọi hệ. Threshold cần từ peak trace, business deadline, outage/recovery policy và khả năng auto-scale đã kiểm thử.

### 11.6. Đường cong kỳ vọng khi thay đổi N

Với một phép quét và K rules cost ổn định, thời gian có thể gần tuyến tính theo N trong một đoạn. Nhưng khi dữ liệu vượt RAM/cache, hash state spill, sort external, index bloat hoặc parallelism thay đổi, đường cong có thể gãy:

```text
N nhỏ        : startup/planning dominates
N trung bình : CPU/row processing dominates
N lớn        : I/O + memory/spill dominates
peak arrivals: concurrency + queueing dominates P99
```

Không ước lượng capacity 100 triệu rows bằng cách nhân thời gian của 10.000 rows đúng 10.000 lần mà không kiểm breakpoint. Chạy ít nhất vài quy mô vượt phạm vi warm cache và kiểm plan switches, memory, I/O.

### 11.7. Đánh giá tốc độ sau khi bảo vệ chất lượng

Một phương án candidate chỉ được coi là có cải thiện khi:

1. Đúng **12.000 expected**, 11.940 arrived, 60 missing, 36 retries trong oracle.
2. Rule outcomes/unique bad events/amounts khớp fixture và reference/measurement states được accounting.
3. Source/revision/conflict/consumer effects không bị mất hoặc nhân đôi.
4. Benchmark chạy trên **cùng dataset, cutoff, rule set**, được profile và có sample sizes phù hợp.
5. Đã đo runtime/CPU/I/O/memory/tail, có confidence/variance và concurrency theo yêu cầu.
6. Giá trị cải thiện vượt noise/overhead/rủi ro vận hành, không chỉ một lần đo may mắn.

Nếu candidate nhanh 30% nhưng tạo 100% PASS khi evaluator timeout, đó là **regression correctness**, phải reject dù throughput tốt.

## 12. Java 17: bộ benchmark có oracle và thời gian đo tách biệt

Mã dưới đây dùng **JDK 17 chuẩn**, không truy cập database/file/network và không phụ thuộc thư viện benchmarking. Nó:

1. Tạo logical events theo đúng quy tắc modulo của fixture, **không** materialize JSON/TOAST thật.
2. Đếm expected, arrived, retry deliveries, null/blank, status, PAID amount, late, hot key và bad rows.
3. Kiểm tất cả invariants của bộ 12.000 trước khi đo.
4. Warm-up một vài vòng, sau đó đo nhiều vòng bằng `System.nanoTime()`, dùng `volatile` sink để quan sát kết quả.
5. In p50/p95 của **thời gian một vòng xử lý in-memory**, không quảng cáo nó là latency production hay benchmark PostgreSQL.

### 12.1. Chương trình Java 17 hoàn chỉnh

```java
import java.util.Arrays;

public final class RepresentativeDqBenchmark {

    private static volatile long observedSink;

    static final class Counts {
        long expected;
        long arrived;
        long rawDeliveries;

        long customerSqlNull;
        long customerBlankNonNull;
        long customerMissing;
        long hotCustomer;
        long invalidStatus;

        long paidPass;
        long paidFail;
        long paidNA;
        long paidUnknown;
        long late;
        long badLogicalRows;
        long failInstances;

        long observedAmountVnd;
        long paidAmountVnd;
        long rawAmountVnd;
        long canonicalLogicalPayloadBytes;
        long rawLogicalPayloadBytes;

        final long[] expectedByPartition = new long[12];
        final long[] arrivedByPartition = new long[12];
        final long[] deliveriesByPartition = new long[12];

        long missingExpected() {
            return expected - arrived;
        }

        long retryDeliveries() {
            return rawDeliveries - arrived;
        }

        long digest() {
            return expected
                + arrived*3L
                + rawDeliveries*5L
                + badLogicalRows*7L
                + failInstances*11L
                + observedAmountVnd*13L
                + paidAmountVnd*17L
                + hotCustomer*19L
                + canonicalLogicalPayloadBytes;
        }
    }

    static boolean missing(int n) {
        return n % 200 == 0;
    }

    static boolean customerNull(int n) {
        return n % 200 == 1;
    }

    static boolean customerBlank(int n) {
        return n % 200 == 101;
    }

    static boolean invalidStatus(int n) {
        return n % 300 == 2;
    }

    static boolean isPaid(int n) {
        return !invalidStatus(n)
            && n % 10 <= 6;
    }

    static boolean invalidPaidAmount(int n) {
        // By the fixture's status and amount policy,
        // n % 150 == 3 is always PAID and negative.
        return isPaid(n) && n % 150 == 3;
    }

    static boolean late(int n) {
        return n % 80 == 1;
    }

    static long amount(int n) {
        if (n % 150 == 3) return -100L;
        if (n % 10 == 9) return -40L;
        if (n % 10 == 8) return 0L;
        return 100L;
    }

    static int logicalPayloadBytes(int n) {
        if (n % 1000 == 7) return 32768;
        if (n % 20 == 0) return 4096;
        return 256;
    }

    static Counts scan(int expectedKeys) {
        if (expectedKeys <= 0) {
            throw new IllegalArgumentException(
                "Expected key count must be positive"
            );
        }

        Counts t = new Counts();
        for (int n=1; n<=expectedKeys; n++) {
            int partition = n % 12;
            t.expected++;
            t.expectedByPartition[partition]++;

            // This record has an expected manifest key
            // but no raw receipt or canonical event.
            if (missing(n)) {
                continue;
            }

            t.arrived++;
            t.rawDeliveries++;
            t.arrivedByPartition[partition]++;
            t.deliveriesByPartition[partition]++;

            boolean sqlNull = customerNull(n);
            boolean blank = customerBlank(n);
            boolean customerFail = sqlNull || blank;
            boolean statusFail = invalidStatus(n);
            boolean paid = isPaid(n);
            boolean amountFail = invalidPaidAmount(n);
            boolean lateArrival = late(n);

            if (sqlNull) t.customerSqlNull++;
            if (blank) t.customerBlankNonNull++;
            if (customerFail) t.customerMissing++;
            if (!customerFail && n % 10 <= 6) {
                t.hotCustomer++;
            }
            if (statusFail) t.invalidStatus++;

            if (statusFail) {
                t.paidUnknown++;
            } else if (!paid) {
                t.paidNA++;
            } else if (amountFail) {
                t.paidFail++;
            } else {
                t.paidPass++;
            }

            if (lateArrival) t.late++;

            int flags = 0;
            if (customerFail) flags++;
            if (statusFail) flags++;
            if (amountFail) flags++;
            if (lateArrival) flags++;

            t.failInstances += flags;
            if (flags > 0) t.badLogicalRows++;

            long value = amount(n);
            t.observedAmountVnd += value;
            t.rawAmountVnd += value;
            if (paid) t.paidAmountVnd += value;

            int width = logicalPayloadBytes(n);
            t.canonicalLogicalPayloadBytes += width;
            t.rawLogicalPayloadBytes += width;

            // An at-least-once replay adds transport
            // load but NOT a new canonical business event.
            if (n % 250 == 0) {
                t.rawDeliveries++;
                t.deliveriesByPartition[partition]++;
                t.rawAmountVnd += value;
                t.rawLogicalPayloadBytes += width;
            }
        }
        return t;
    }

    static void check(
        boolean condition, String description
    ) {
        if (!condition) {
            throw new AssertionError(description);
        }
    }

    static void assertTwelveThousandFixture(
        Counts t
    ) {
        check(t.expected==12000, "expected");
        check(t.arrived==11940, "arrived");
        check(t.rawDeliveries==11976, "deliveries");
        check(t.missingExpected()==60, "source missing");
        check(t.retryDeliveries()==36, "retries");
        check(t.customerSqlNull==60, "SQL null");
        check(t.customerBlankNonNull==60, "blank");
        check(t.customerMissing==120, "customer missing");
        check(t.hotCustomer==8220, "hot key");
        check(t.invalidStatus==40, "status invalid");
        check(t.paidPass==8220, "paid pass");
        check(t.paidFail==80, "paid fail");
        check(t.paidNA==3600, "paid NA");
        check(t.paidUnknown==40, "paid unknown");
        check(t.late==150, "late");
        check(t.badLogicalRows==360, "distinct bad rows");
        check(t.failInstances==390, "failed rule instances");
        check(t.observedAmountVnd==890000L, "amount");
        check(t.paidAmountVnd==814000L, "PAID amount");
        check(t.rawAmountVnd==893600L, "raw amount");
        check(
            t.paidPass+t.paidFail+t.paidNA+t.paidUnknown
                ==t.arrived,
            "P/F/N/U partition"
        );
        check(
            t.customerMissing==
                t.customerSqlNull+t.customerBlankNonNull,
            "missing customer partition"
        );
        check(
            t.canonicalLogicalPayloadBytes==5520384L,
            "canonical logical payload width"
        );
        check(
            t.rawLogicalPayloadBytes==5575680L,
            "raw logical payload width"
        );

        long expectedTotal=0, arrivedTotal=0;
        long deliveryTotal=0;
        for (int p=0; p<12; p++) {
            expectedTotal += t.expectedByPartition[p];
            arrivedTotal += t.arrivedByPartition[p];
            deliveryTotal += t.deliveriesByPartition[p];
            check(
                t.expectedByPartition[p]==1000,
                "expected partition "+p
            );
            long expectedMissing =
                (p==0 || p==4 || p==8) ? 20 : 0;
            check(
                t.expectedByPartition[p]
                -t.arrivedByPartition[p]
                ==expectedMissing,
                "partition missing "+p
            );
            long replayExtra =
                (p==0 || p==4 || p==8) ? 4
                : (p==2 || p==6 || p==10) ? 8
                : 0;
            check(
                t.deliveriesByPartition[p]
                -t.arrivedByPartition[p] == replayExtra,
                "partition retry "+p
            );
        }
        check(expectedTotal==12000, "all expected");
        check(arrivedTotal==11940, "all arrived");
        check(deliveryTotal==11976, "all receipts");
    }

    // Nearest-rank percentile on per-run durations.
    // With only a few runs this is highly uncertain.
    static long nearestRank(
        long[] sorted, double q
    ) {
        int index = (int)Math.ceil(q*sorted.length)-1;
        return sorted[Math.max(
            0,Math.min(index,sorted.length-1)
        )];
    }

    public static void main(String[] args) {
        int expected = args.length==0
            ? 12000 : Integer.parseInt(args[0]);

        // Hard cap prevents accidental huge toy runs.
        if (expected<=0 || expected>12000000) {
            throw new IllegalArgumentException(
                "Toy run supports 1..12,000,000 expected keys"
            );
        }

        // Correctness must be checked outside timed loop.
        Counts groundTruth = scan(12000);
        assertTwelveThousandFixture(groundTruth);

        for (int warm=0; warm<5; warm++) {
            Counts x = scan(expected);
            observedSink = x.digest();
        }

        long[] durations = new long[11];
        Counts last = null;

        for (int run=0; run<durations.length; run++) {
            long start=System.nanoTime();
            last=scan(expected);
            durations[run]=System.nanoTime()-start;
            observedSink=last.digest();
        }
        Arrays.sort(durations);

        long p50ns=nearestRank(durations,0.50);
        long p95ns=nearestRank(durations,0.95);
        double verifiedEventsPerSecond =
            (double)last.arrived*1000000000.0
            / Math.max(1L,p50ns);

        System.out.printf(
            "expected=%d arrived=%d raw=%d missing=%d "
              + "retries=%d bad=%d failInstances=%d%n",
            last.expected,last.arrived,
            last.rawDeliveries,last.missingExpected(),
            last.retryDeliveries(),last.badLogicalRows,
            last.failInstances
        );
        System.out.printf(
            "in_memory_scan_p50_ms=%.3f "
              + "in_memory_scan_p95_ms=%.3f "
              + "canonical_events_per_second=%.1f%n",
            p50ns/1000000.0,
            p95ns/1000000.0,
            verifiedEventsPerSecond
        );
        // Keep output observable; do not use this
        // as a real ingest/parse/DB/consumer benchmark.
        System.out.println("digest="+observedSink);
    }
}
```

### 12.2. Kết quả **số học** dự kiến, không phải số đo thời gian

Với `expected=12000`:

```text
expected                12000
arrived                 11940
rawDeliveries           11976
missingExpected            60
retryDeliveries            36
customerSqlNull            60
customerBlankNonNull       60
customerMissing           120
hotCustomer              8220
invalidStatus              40
paidPass                 8220
paidFail                   80
paidNA                   3600
paidUnknown                40
late                      150
badLogicalRows            360
failInstances             390
observedAmountVnd      890000
paidAmountVnd          814000
rawAmountVnd           893600
canonicalLogicalBytes 5520384
rawLogicalBytes       5575680
```

**Không có thời gian p50/p95 cố định** trong sách: chương trình chỉ cho kết quả khi thực sự chạy trên máy/môi trường cụ thể. Đối với input 12.000 records, latency sẽ chịu JIT/warm-up/OS scheduling noise; số đo microbenchmark không thể dùng trực tiếp để sizing data warehouse.

### 12.3. Vì sao Java toy benchmark không đại diện production?

Nó chỉ làm phép số học modulo và tăng counters, **không**:

- Phân tích JSON/Protobuf/Avro bytes, decompress, tạo string/object thực.
- Chạy reference joins, tìm truth source hoặc kiểm versioned DQ rule catalog.
- Đọc từ network/storage, thực hiện WAL/transactions, queue/consumer writes.
- Tạo high-cardinality hash map hoặc spilled aggregate thật.
- Nhận stream arrival scheduling, concurrency, backpressure hoặc GC từ payload object.
- Xử lý correction/retraction persisted state và P/F/U/N/A/M result ledger.

Mọi số `canonical_events_per_second` được in ra chỉ là **throughput của vòng lặp giả lập**. Nó có ích kiểm logic và so chi phí predicates tối giản, **không** phải “hệ DATA_QUALITY đạt X events/s” trong production.

### 12.4. Cách nâng lên benchmark thực tế hơn

1. Dùng các synthetic records **đã materialize** với widths/entropy theo profile, không tạo nội dung trong timed loop nếu chỉ muốn đo rule evaluator.
2. Tách ingestion parsing, validation, reference lookups, aggregating và persisting thành các stage timers.
3. Dùng benchmarking framework như JMH cho Java microbenchmark có setup/warm-up/forks/sinks phù hợp; kiểm JVM flags/JDK/hardware.
4. Chạy pipeline staging với số source windows/tenant hot keys và arrival trace đại diện.
5. Đo CPU/JVM allocation rate, GC pause, memory, I/O, queue wait và P99 theo đúng grain.
6. Dùng SQL/Java independent truth oracle kiểm P/F/U/N/A/M và source/consumer reconciliation.
7. Giữ run manifest/evidence, không đăng biểu đồ performance khi correctness chưa đạt.

### 12.5. Bẫy compiler, runtime và precision

- `System.nanoTime()` dùng cho elapsed time trong cùng process, không dùng thay business event timestamps.
- JVM JIT và dead-code elimination có thể làm vòng lặp tưởng nhanh bất thường; `volatile` sink chỉ giúp demo, không thay benchmark harness đúng.
- `long` sum có thể overflow khi scale rất lớn; production cần `Math.addExact`/BigInteger/BigDecimal tùy unit.
- `double` cho throughput hiển thị chấp nhận được; **không** dùng double để tính financial amount.
- Kết quả `p95` từ 11 lần chạy bằng gần max sample theo nearest-rank và có độ bất định cao; cần nhiều runs cho tail latency nghiêm túc.
- Kịch bản `n%...` tạo correlation nhân tạo và CPU cost thấp, không đại diện JSON/regex/reference lookup trong hệ thật.

## 13. Đo tải dữ liệu có skew, độ rộng và JOIN fanout

### 13.1. Một key nóng làm chi phí khác số rows

Trong fixture, C-HOT xuất hiện 8.220/11.940 canonical events, tương đương khoảng **68,84%**. Nếu pipeline hash-partition theo `customer_id`, một worker có thể nhận phần lớn records, trong khi các workers khác rảnh. Benchmark chỉ đo total rows/s mà không ghi **per-worker throughput, queue backlog, CPU và watermark lag** sẽ bỏ qua nút thắt.

```sql
SELECT
    customer_id,
    COUNT(*) AS n,
    SUM(amount_vnd) AS observed_amount_vnd
FROM dq_scale.canonical_events
WHERE batch_id='B20261210'
GROUP BY customer_id
ORDER BY n DESC
LIMIT 10;
```

Đây là truy vấn profiling để xác định skew. Nó có thể dùng hash aggregate nhiều states, nên cũng cần đo memory/plan; không chạy truy vấn high-cardinality đầy đủ liên tục trên nguồn billion-row mà chưa có quota/chiến lược.

### 13.2. Hai rows reference cho một hot key có thể nhân dữ liệu

Giả sử reference snapshot không tuân tính duy nhất tại đúng business effective time:

```sql
WITH reference_candidates (
    customer_id,ref_row_id
) AS (
    VALUES
      ('C-HOT'::text,'R1'::text),
      ('C-HOT'::text,'R2'::text)
)
SELECT
    COUNT(*) AS joined_rows,
    COUNT(DISTINCT (
        c.tenant_id,c.source_system,
        c.batch_id,c.event_id
    )) AS unique_source_events
FROM dq_scale.canonical_events AS c
LEFT JOIN reference_candidates AS r
  ON r.customer_id=c.customer_id
WHERE c.batch_id='B20261210';
```

Kỳ vọng **20.160 joined rows**, nhưng vẫn **11.940 distinct source logical events**: hot key có 8.220 events được nhân thành hai rows, thêm **8.220** rows. Đây là **fanout giả lập do reference duplicate**; không kết luận có 20.160 business events hoặc producer phát nhiều dữ liệu hơn.

Trong SCD2/reference history, hai rows cho một ID có thể hợp lệ **ở các effective intervals khác nhau**. Query production phải join theo `tenant,key,valid_from≤event_at<valid_to`, source/reference snapshot và readiness proof; nếu hai intervals active cùng thời điểm, đánh consistency issue, không tùy tiện `DISTINCT` sau JOIN để giấu nhân bản.

### 13.3. Đánh giá JOIN cost và độ đúng cùng lúc

Nếu reference dimension có 1 triệu rows nhưng join key hot, hash join có thể:

- Chiếm bộ nhớ lớn, bị spill;
- Nhân row count trước aggregate;
- Làm counts/sums trở nên sai nhưng query vẫn chạy nhanh hoặc chậm tùy plan;
- Tạo CPU skew ở một shard;
- Phát nhiều duplicate consumer effects nếu không có logic gộp đúng.

Benchmark cần hai check song hành:

```text
EXPLAIN actual join rows vs estimated join rows
AND
unique source logical keys before join
  == expected join output grain after business constraints
```

Một JOIN “tối ưu nhanh” bằng cách bỏ effective-time filter để scan ít hơn/parallel tốt hơn vẫn có thể **sai dữ liệu**. Không chấp nhận nếu data accuracy/consistency/uniqueness regress.

### 13.4. Width distribution và entropy có thể đổi I/O

Từ fixture có ba độ dài text (256, 4.096, 32.768 bytes). Nhưng tất cả chứa ký tự X, nên thực thể lưu trữ nén/TOAST không giống production JSON. Để thử I/O đại diện:

1. Đo serialized bytes p50/p95/p99 theo source/schema/tenant và entropy/compression ratio.
2. Tạo synthetic payload có **shape/width/entropy tương tự**, không chứa PII thật.
3. Ghi `pg_total_relation_size`, TOAST/index sizes và actual Buffers/read bytes.
4. Chọn projection columns đúng với rule đang benchmark; JSON parse rule phải đọc nội dung thật nếu đó là workload.
5. Kiểm khi source schema đổi làm tăng số nested fields/nullable arrays.

Một test gọi `SELECT COUNT(*)` mà không đọc/parse `payload_text` có thể rất nhanh nhưng **không mô phỏng pipeline parse full JSON**. Không tự suy “đã benchmark 32KiB payload” chỉ từ việc cột chứa text lớn nhưng không được query chạm tới.

### 13.5. Index strategy có chi phí ghi

Indexes trên tenant/source/batch/event/revision giúp canonicalize/selective windows; nhưng thêm nhiều indexes cho từng rule có thể làm:

- Ingestion insert/update chậm;
- WAL/replication lag tăng;
- Bloat/VACUUM pressure tăng;
- Cache cho data bị cạnh tranh bởi index pages.

Một full-batch scan có thể nhanh hơn hàng triệu random lookups. So `Seq Scan`, `Bitmap/Index Scan` và materialized canonical snapshot trên cùng quy mô, ghi chi phí **write + read**, không chỉ một SELECT. Cần partition pruning theo business key mà vẫn bảo đảm expected manifests/late windows không mất.

### 13.6. Đặt load-generator trên tài nguyên riêng khi cần

Nếu cùng một host vừa sinh JSON, vừa đẩy vào DB, vừa benchmark DQ, CPU generator có thể khiến kết luận “DQ chậm” sai. Ghi:

```text
producer/synthetic generator CPU and achieved output rate
broker/ingest queue throughput and backlog
database CPU/read/write/temp/lock pressure
DQ worker CPU/heap/GC and rule latency
consumer apply/checkpoint latency
```

Khi cố tạo 50k events/s nhưng generator chỉ phát 20k/s, đó là **load-generation bottleneck**, không chứng minh DQ chịu được 50k/s. Nên đo **actual offered rate**, accepted rate, service rate và source-to-consumer completeness riêng.

## 14. Batch, stream, correction và sự cố: bộ tải đại diện phải có thời gian

### 14.1. Batch theo manifest và deadline

Một batch benchmark tốt bắt đầu từ **expected windows** thay vì chỉ những file đến:

```text
expected partition P0 ... PN, sealed version M
 -> arrived files/keys/deliveries/revisions
 -> data profiling and DQ rule instances
 -> confirmed source missing vs not-yet-sealed
 -> verified/provisional metric snapshots
 -> consumer application and business deadline
```

Nếu expected partition không đến, pipeline có thể “chạy trong 2 giây” vì không có dữ liệu để scan. Đó không phải SLO hoàn thành 100% expected source. Trên fixture, source thiếu 60/12.000 keys; bản đo DQ đúng sẽ báo **99,5% arrival coverage**, không PASS 100% chỉ vì 11.940 arrived đã được kiểm nhanh.

### 14.2. Stream cần arrival trace, không chỉ tập rows

Hai dữ liệu có đúng 1 triệu rows, cùng status và amount nhưng lịch arrival khác có thể gây tail latency khác:

```text
Scenario STEADY:
  1,000,000 events spaced evenly over 10 minutes

Scenario BURST:
  1,000,000 events arrive within 20 seconds
  followed by silence
```

Một stateful DQ engine cần buffer, watermark, rate controls, backpressure và checkpoint khác nhau. Nên replay arrival timestamps từ histogram/trace đã được ẩn danh hóa, ghi achieved offered rate và phân biệt **input-lag** với **processing-lag**.

### 14.3. Tải đột biến phải có thời gian phục hồi

Benchmark không nên chỉ chạy đến khi queue đã đầy rồi dừng đồng hồ. Ghi:

1. Pre-burst baseline latency/throughput.
2. Queue backlog tăng trong burst, dropped events và retry attempts.
3. Bộ nhớ/WAL/disk/temp spill/cpu saturation ở đỉnh.
4. Thời gian từ khi burst kết thúc đến lúc queue được giải phóng.
5. Source completeness và rule-result coverage tại cutoff.
6. Consumer applied-version lag sau khi DQ xử lý hết.
7. Lỗi thời hạn lịch sử dù cuối cùng dữ liệu được reprocess đúng.

Nếu chỉ báo “processed 1 triệu rows” mà không ghi 5.000 source events bị drop, kết quả performance không chấp nhận.

### 14.4. At-least-once retry và exactly-once effect

Raw duplicate delivery có thể hợp lệ khi broker retry. Business metrics phải tính theo logical event/revision, không theo `delivery_id`. Stress test:

```text
Step 1: source emits O000250 revision 1
Step 2: consumer applies business effect and commits
Step 3: ACK is lost
Step 4: broker replays same source event
Step 5: consumer must not apply same effect twice
```

Nếu trạng thái consumer dùng `delivery_id` làm idempotency key, O000250 có hai delivery IDs và có thể bị tính hai lần. Cần stable `(tenant,source,event_id,revision,effect_type)` và transaction/outbox/inbox hoặc cơ chế tương đương, cùng semantics correction. **Không hứa network exactly-once delivery; mục tiêu là exactly-once business effect** theo contract.

### 14.5. Late corrections không phải bản ghi mới

Giả sử một event PAID amount ban đầu -100 được source sửa authoritative thành +100 ở revision 2:

```text
old current contribution:
  observed amount -100, paid_amount FAIL +1

new current contribution:
  observed amount +100, paid_amount PASS +1

required metric delta:
  observed amount +200
  paid amount +200
  paid FAIL -1
  paid PASS +1
  logical event count unchanged
```

Nếu streaming accumulator cộng revision 2 như event mới mà không retract old effect, `COUNT` và `SUM` sai. Với append-only financial ledger, correction có thể yêu cầu reversal/compensation thay vì overwrite; benchmark cần đo cả retraction/rebuild cost và provenance.

### 14.6. Watermark không thay manifest

Watermark thường thể hiện tiến triển event-time theo chính sách chấp nhận late events. Nó không chứng minh source đã phát tất cả expected events. Nếu nguồn không phát partition nào cả, watermark của partitions còn lại vẫn có thể tiến tới deadline. Phải có **source manifest/expected keyspace, rule inventory và consumer checkpoints** độc lập.

### 14.7. Test khi reference chưa đủ và evaluator timeout

Một workload chỉ có P/F dễ hơn nhiều workload có:

- 10% records chờ reference CDC;
- Foreign keys không lookup được vì snapshot chưa sealed;
- Rule timeout/partial result collect;
- Valid business exception N/A;
- Reference backfill khiến nhiều U phải re-evaluate;
- Multiple source versions/out-of-order corrections.

**Những tỷ lệ 10% ở trên là kịch bản giả định để stress**, không phải prevalence. Benchmark phải phân loại reference U, rule MISSING_RESULT và actual FAIL riêng. Một số paths có thể chuyển workload sang queue/retry, làm throughput apparent giảm nhưng đo lường chính xác hơn.

### 14.8. Không sửa lịch sử latency sau backfill

Nếu sự kiện đến sau deadline rồi được backfill, current completeness có thể phục hồi 100%, nhưng historical timeliness breach vẫn tồn tại. Một benchmark phục hồi phải kiểm:

```text
on_time_at_original_cutoff
late_arrived_after_cutoff
source_current_completeness
rule_re_evaluation_coverage
consumer_current_generation_applied
time_to_end_to_end_recovery
```

Không reset `event_at` hoặc `first_detected_at` sang lúc backfill để làm P99/SLA đẹp. Với corrections, lưu metric snapshot revision và sự kiện change có lý do.

## 15. Benchmark phải kiểm chất lượng trên sáu chiều và sức khỏe phép đo

### 15.1. Sáu chiều và evidence tương ứng

| Chiều DATA_QUALITY | Phép kiểm trong workload đại diện | Bằng chứng không được thiếu |
| --- | --- | --- |
| **Đầy đủ** | Expected source keys/partitions, required-field missing. | Verified manifest, applicability, cutoff. |
| **Hợp lệ** | Status domain, conditional amount, datatype/range. | Rule catalog/version, valid exceptions. |
| **Chính xác** | Compare with independent billing truth ở same event/version. | Truth source/provenance, currency/rounding. |
| **Nhất quán** | Cross-layer values, source/consumer applied versions. | Source snapshot, reference as-of, consumer checkpoints. |
| **Duy nhất** | Canonical logical keys, duplicate business effects. | Delivery/revision semantics, idempotency ledger. |
| **Kịp thời** | First-arrival lag, expected window deadline, consumer recovery. | Event-time integrity, source due, applied_at. |

Fixture chỉ có **oracle cho source arrival, bốn row rules và amount arithmetic**. Nó **chưa** có independent billing truth, reference registry hoặc consumer ACK; vì vậy không thể báo sáu dimensions đều VERIFIED PASS từ fixture. Đây là giới hạn phải nói rõ trong kết quả benchmark.

### 15.2. Outcome P/F/U/N/A và execution state MISSING/STALE

```text
Quality outcomes:
  PASS
  FAIL
  INSUFFICIENT_DATA  (U)
  NOT_APPLICABLE with proof (N/A)

Collection/execution states:
  SUCCEEDED
  MISSING_RESULT
  STALE_RESULT / VERSION_MISMATCH
  FAILED_EXECUTION / TIMEOUT
```

Khi benchmark tại peak, worker timeout trên một required rule:

- **Không** tự ghi FAIL cho data records chưa đánh giá được.
- **Không** coi số FAIL bằng 0 là 100% pass.
- Đếm expected instances và actual trusted decisions để thấy coverage gap.
- Cần nâng priority/sự cố measurement theo policy và giữ publish gate nếu mandatory.
- Benchmark run có thể thành công trong việc **phát hiện hệ đo quá tải** nhưng không đạt product quality SLO.

### 15.3. Tách correctness oracle và performance scoring

Một bảng kiểm **acceptance gate**:

| Gate | Pass khi | Fail/unknown khi |
| --- | --- | --- |
| Scope | Expected manifest và canonical keys đối soát đúng. | Missing/unexpected không được accounting. |
| Rule semantics | P/F/U/N/A đúng rule versions, sampled/exact truth fixtures. | Sai applicability, NULL/blank lọt hoặc false PASS. |
| Runtime coverage | Expected rule instances có trusted decision hoặc trạng thái thiếu rõ. | Worker mất result nhưng dashboard vẫn xanh. |
| Uniqueness | Retry/revision không nhân business effect. | D12-like replay làm sum/count tăng. |
| Timing | Timeliness dùng first arrival, cutoff và historical breaches. | Backfill rewrite event time hay xóa breach. |
| Output | Metric numerator/denominator/version và consumer scope nhất quán. | Mixed-generation dashboard, stale consumer. |
| Performance | Latency/throughput/cost đạt SLO dưới representative/peak workload. | Timeout, spill, tail lớn hơn deadline đã duyệt. |

Một run có data completeness FAIL 60 missing events **vẫn có thể là benchmark đo DQ đúng** nếu nó báo chính xác FAIL và product publication bị HOLD theo policy. Đừng sửa input để mọi metric PASS rồi mới tính performance; mục tiêu benchmark là hệ **nhận diện đúng** cả dữ liệu xấu.

### 15.4. Bảng kiểm invariants trên fixture

```text
expected = 12000
arrived = 11940
missing_expected = 60
raw = 11976
extra_delivery = 36

customer_P + customer_F = 11820 + 120 = 11940
status_P + status_F = 11900 + 40 = 11940
paid_amount_P + F + N + U
  = 8220 + 80 + 3600 + 40 = 11940
timeliness_on_time + late
  = 11790 + 150 = 11940

distinct_bad = 360
rule_fail_instances = 390
observed_amount = 890000 VND
observed_PAID_amount = 814000 VND
```

Các bất biến này phát hiện count fanout hoặc đổi grain. Tuy nhiên chúng là **necessary arithmetic conditions**, không đủ để chứng minh independent data accuracy/causal root. Một rule viết sai nhưng tự nhất quán có thể qua các phép cộng; cần negative fixtures, source truth và contract review.

### 15.5. Kiểm completeness theo kỳ vọng, không chỉ arrivals

Một query rule chỉ đọc canonical events luôn “thấy” đúng 11.940 records, nhưng không tự biết 60 events missing. Nếu metrics report có `arrived=11940,all_checked=11940` rồi kết luận source 100% complete, đây là lỗi denominator. Bắt đầu bằng expected manifest:

\[
\mathrm{arrival\_coverage}=\frac{11940}{12000}=0{,}995.
\]

Với rule conditional, PASS share phải dùng **applicable trusted results**, không dùng expected raw deliveries. Khi nguồn chưa sealed, denominator và source completeness state có thể U/provisional; không biến not-ready thành FAIL 60 để làm benchmark khó hơn một cách giả tạo.

### 15.6. False positives/false negatives trong benchmark

Nếu rule bắt 120 trường customer missing theo predicate, chưa thể khẳng định recall/precision production là 100%. Muốn đo chất lượng detector:

1. Có independently labeled truth set trên cùng source/rule version.
2. Đếm TP/FP/FN/TN theo **correct grain và applicability**, giữ U/N/A/M riêng.
3. Bao gồm edge cases business exceptions/Unicode whitespace.
4. Đo cùng source mix/risk cohorts hoặc dùng stratified weights.
5. Báo sample size/confidence và missing labels, không tuyên bố prevalence từ stress-injected sample.

Độ chính xác của bản thân **phép đo hiệu năng** cũng phụ thuộc profiler có quan sát được error path hay không; một benchmark bỏ qua exception-heavy branches sẽ đo thấp chi phí khi hệ thật cần chẩn đoán sâu.

## 16. Thiết kế thí nghiệm benchmark có thể kiểm toán

### 16.1. Một experiment card đầy đủ

Trước khi bấm chạy, ghi:

```yaml
experiment_id: "DQ-PERF-EXP-001"
service_name: "DATA_QUALITY"
objective: "Compare repeated rule queries vs combined aggregation"
workload_profile_id: "profile-to-be-verified"
dataset:
  fixture: "dq_scale / B20261210"
  expected_manifest: "MANIFEST-B20261210-V1"
  source_snapshot: "canonical revision-1"
  dataset_checksum: "to-be-calculated"
  expected_keys: 12000
  expected_arrived: 11940
  expected_raw_deliveries: 11976
  privacy_class: "SYNTHETIC"
semantics:
  rule_set_version: "dq-fixture-rules-v1"
  source_event_key: "tenant,source,batch,event_id"
  manifest_verified: true
  reference_truth_ready: "not included in fixture"
execution:
  database_version: "record at run"
  hardware_and_storage: "record at run"
  indexes_and_stats: "record at run"
  cache_regime: "WARM/COLD explicitly recorded"
  concurrent_jobs: "record at run"
  warmup_runs: 3
  measured_runs: 20
  test_order: "balanced A/B with fixed seed"
acceptance:
  require_exact_metric_oracle: true
  require_expected_source_coverage_accounting: true
  require_run_timeout_accounting: true
  require_no_unexplained_duplicate_business_effects: true
measurements:
  - "query execution p50/p95"
  - "shared buffers read/hit, temp spill"
  - "CPU, memory, rows/s, bytes/s"
  - "end-to-end metric run seal latency"
  - "DQ rule result coverage and consumer apply lag"
```

Các trường `to-be-recorded` và số warm-up/20 runs là **thiết kế thí nghiệm minh họa**, không phải log benchmark đã chạy. Chọn số runs/cache regime theo độ phân tán, tài nguyên và tail-confidence mục tiêu. Không được điền các giá trị thành “measured” trước khi thực thi.

### 16.2. So cùng input và thứ tự được cân bằng

Một thí nghiệm so hai phương án:

```text
Candidate A: multiple individual COUNT/SUM queries
Candidate B: one conditional aggregate with FILTER

For every round:
  use the same immutable source snapshot
  use the same expected manifest and rule catalog
  require identical output counts and evidence coverage
  record elapsed + CPU + I/O + memory/spills
  alternate/randomize A/B order
```

Nếu A chạy lúc cache lạnh còn B chạy lúc cache nóng, `B<A` có thể do thứ tự, không phải query design. Nếu A đọc 11.940 canonical events và B đọc 11.976 raw deliveries, outputs và speed cũng không cùng bài toán. **Đồng nhất correctness scope là điều kiện trước so performance.**

### 16.3. Nguồn biến độc lập và biến kiểm soát

| Biến | Cần giữ cố định khi so A/B | Khi chủ động kiểm ảnh hưởng |
| --- | --- | --- |
| N expected/arrived | Same manifest/snapshot. | Scale test nhiều N. |
| Width/entropy | Same synthetic payload set. | Width stress profile riêng. |
| Hot-key share | Same distribution. | Skew sensitivity test. |
| Ingest burst | Same replay trace. | Burst/recovery sensitivity. |
| Rule mix | Same rule/regex/reference versions. | Rule-cost sensitivity. |
| Retry/correction | Same recorded sequence. | Failure-injection scenario. |
| Hardware/DB config | Same host/settings/indexes. | Controlled tuning experiment. |
| Concurrency | Same readers/writers/background jobs. | Mixed workload experiment. |
| Cache state | Balanced, measured. | Cold vs warm separate reporting. |

Không thay năm biến cùng lúc rồi tuyên bố nguyên nhân nhanh/chậm do một chỉ mục mới; phải kiểm confounders và có source/control evidence.

### 16.4. Kết quả minh họa **không phải benchmark đã chạy**

Giả sử cùng một snapshot có **1.200.000 expected** và **1.194.000 canonical arrived**, hai phương án cùng qua oracle. Số đo dưới đây là **tình huống giả định để thực hành cách đọc**, không phải số PostgreSQL/Java thực:

| Measurement | A — riêng từng query | B — kết hợp |
| --- | ---: | ---: |
| Arrived canonical rows đã tính | 1.194.000 | 1.194.000 |
| Wall time toàn phép tính | 120 giây | 90 giây |
| P95 query/metric-run latency | 140 giây | 110 giây |
| Temp spill | 4 GiB | 5 GiB |
| Expected/source coverage | 99,5% | 99,5% |
| Output correctness oracle | PASS | PASS |

Tính:

\[
\mathrm{speedup}=120/90=1{,}333\ldots.
\]

\[
\mathrm{throughput_A}=1194000/120=9950\ \text{events/s}.
\]

\[
\mathrm{throughput_B}=1194000/90
\approx13266{,}7\ \text{events/s}.
\]

B nhanh hơn 25% về wall time trên **tình huống giả định**, nhưng temp spill nhiều hơn. Nếu shared disk là bottleneck ở giờ cao điểm, B có thể làm những workloads khác chậm hoặc P99 tệ hơn, cần mixed-load testing. Source coverage 99,5% được **đo đúng** nhưng vẫn là **source completeness FAIL** nếu threshold yêu cầu 100%; không tự phát product PASS dù benchmark kết quả số học chính xác.

### 16.5. Không suy P95 chung từ P95 từng nhóm

Nếu tenant hot và tenant cold có P95 latency riêng, `AVG(P95_hot,P95_cold)` không phải P95 chung. Muốn P95 toàn hệ phải gộp **event/run observations** đúng population hoặc merge quantile sketches có error policy. Nếu chỉ có summary của các nhóm, không thể tái tạo percentile toàn cầu chính xác trừ khi giữ phân bố/quan sát cần thiết.

### 16.6. Confidence và bất định phải được nêu

Một kết quả `p50(B)<p50(A)` từ hai lần chạy có thể chỉ là noise. Khi đủ runs, dùng paired comparisons khi cùng rounds/snapshots, xem distribution và confidence interval phù hợp. Không dùng bootstrap/percentile khi sample tạo từ dữ liệu phụ thuộc mà lại giả định độc lập không kiểm tra. Với event latencies trong stream, arrivals/bursts gây autocorrelation; sampling theo windows/blocks có thể phản ánh cấu trúc phụ thuộc tốt hơn sampling độc lập từng event.

### 16.7. Pass/fail gate cho capacity không chỉ một ngưỡng

Ví dụ governance có thể yêu cầu:

```text
Correctness:
  every expected source window accounted
  trusted mandatory rule decisions or explicit U/MISSING
  zero unreviewed source-version conflicts
  no duplicate business effects
  metric snapshot versions consistent

Performance:
  median and tail end-to-end latency within approved SLO
  peak burst queue drains before business deadline
  CPU/RAM/temp/WAL/network within resource budget
  throughput stable under concurrent writers and consumers
  no unbounded retry/quarantine/backfill growth

Evidence:
  dataset profile/seed and resource context stored
  comparisons run on equivalent snapshots
  run counts, timeouts and variance disclosed
  source/consumer as-of and reviewer recorded
```

Mức ngưỡng thực cần **business owner/operations owner** ký duyệt sau khi đo peak trace và deadline. Không tự mặc định `P99 < 200ms` hoặc `CPU < 70%` cho mọi DATA_QUALITY service.

### 16.8. Thống kê chi phí theo unit và giới hạn

Những phép đo hữu ích:

```text
CPU-seconds / 1M verified logical events
read bytes / 1M canonical records
temporary spill bytes / run
memory peak / partition and by hot-key share
network ingress bytes / raw delivery
checkpoint and outbox size / metric generation
cost per 1M evaluated mandatory rule instances
reprocessing cost per corrected business window
consumer recovery lag and completeness
```

Chỉ normalize theo **verified logical events** khi có đúng grain/source coverage; đôi khi cần thêm **raw deliveries** cho ingestion cost và **expected logical events** cho planning capacity. Một run kiểm 100 rules/row có CPU cost khác run kiểm 2 rules/row; so chi phí mà bỏ `rule-instances` là không công bằng.

## 17. Runbook: đo, kiểm, quyết định và giám sát sau tối ưu

### 17.1. Pha A — Xây baseline workload có bằng chứng

1. Xác định source/tenant/data product, business window, grain, event/revision semantics.
2. Thu thập verified source manifests và source/consumer coverage.
3. Profile volume/width/tenant/partition/skew/late/retry/correction theo thời gian.
4. Ghi producer schema, rule/reference catalog versions và business calendar.
5. Chọn median/high/peak/recovery/rare-data cohorts; đánh trọng số nếu ước lượng population.
6. Kiểm coverage của profiler, missing instruments, privacy/retention/ACL.
7. Đóng băng một workload fingerprint có version và reviewer.

**Đầu ra:** workload profile đủ nguồn tin cậy, không chỉ “10 triệu rows”.

### 17.2. Pha B — Tạo data và đối soát oracle

1. Nạp deterministic fixture nhỏ, ghi seed/generator version và source expected manifests.
2. Tạo dữ liệu quy mô theo calibrated joint distributions và arrival trace.
3. Đảm bảo những lỗi bắt buộc có mặt: source missing, NULL/blank, status invalid, duplicate replay, late, corrections, reference U và measurement gap nếu thuộc scope.
4. Kiểm expected key set hai chiều; canonical one authoritative record/revision.
5. Kiểm actual generated distributions/width/entropy/hot key vs targets.
6. Ghi dataset digest, physical storage size và nguồn chứng cứ.
7. Nếu quality oracle hoặc profile mismatch, sửa generator/profile; **không benchmark trên input sai**.

**Đầu ra:** dữ liệu synthetic hoặc được quản lý an toàn có thể tái lập cả good và bad cases.

### 17.3. Pha C — Chạy baseline/candidate có kiểm soát

1. Seed workload trước timed run, trừ khi đo end-to-end ingestion bao gồm seed.
2. Pin source/rule/reference snapshots và expected output inventory.
3. Warm-up/cold-cache theo kế hoạch; chạy nhiều rounds theo thứ tự cân bằng.
4. Đo SQL plans/BUFFERS/temp, JVM CPU/heap/GC, queue latency, per-worker skew và throughput.
5. Chạy median, high volume, burst, replay, reference-degraded và concurrent mixed workload.
6. Thu timeouts, cancelled runs, missing metrics, retries/drop counts; không bỏ khỏi reports.
7. Đối soát outputs với oracle ngay sau từng run, không đợi cuối tuần.

**Đầu ra:** raw experiment results có provenance và lỗi/độ bất định.

### 17.4. Pha D — Quyết định tối ưu

Với từng candidate:

- Nếu có **regression correctness** → reject/sửa và đo lại dù runtime thấp hơn.
- Nếu đủ correctness nhưng không đủ performance → tìm bottleneck theo stage/plan.
- Nếu throughput tốt nhưng P99 hoặc recovery time quá hạn → kiểm queue/skew/spill/concurrency.
- Nếu cả hai đạt, kiểm chi phí index/refresh/WAL/storage và rủi ro khi rollout.
- Nếu source/measurement evidence thiếu → kết quả chưa đủ để kết luận; tạo owner và recheck, không tự PASS.

Chỉ chuyển production khi có approval/safe rollout/canary và rollback path theo policy; không lấy một kết quả benchmark laptop làm phê duyệt.

### 17.5. Pha E — Canary/shadow và kiểm phát hành

1. Chạy candidate shadow trên source snapshots/traffic replay phù hợp, không phát double business effects.
2. So source keys, DQ outcomes, U/MISSING coverage và metric snapshots của baseline/candidate.
3. Quan sát P95/P99, throughput và queue drain dưới concurrent load.
4. Giới hạn canary theo tenant/window với expected manifest và consumer controls.
5. Chỉ promote metric generation khi expected metrics/evidence đủ và consumer có version proof.
6. Nếu mismatch/hard gate xảy ra, rollback/hold và giữ logs/evidence.
7. Sau correction/backfill, kiểm historical SLA và current-state riêng.

### 17.6. Pha F — Theo dõi lâu dài để tránh suy giảm theo scale

Giám sát:

```text
expected source windows vs arrived partitions
raw deliveries per authoritative event/revision
processor queue input rate vs verified service rate
peak CPU / memory / temporary spill / GC
hot tenant/key share and worst worker backlog
event-to-first-arrival P50/P95/P99
source-to-metric seal and consumer apply P95/P99
mandatory rule expected-vs-actual coverage
reference readiness U, rule MISSING/STALE
late corrections/retractions pending
source schema/payload width/drift distribution
metric revision/canary reconciliation failures
```

Đặc biệt, **monitor heartbeat cần độc lập**: nếu metric collector chết, bảng tốc độ và số lỗi có thể đứng yên hoặc về 0. Phát cảnh báo từ expected run/metric inventory khi collector vắng, không chỉ dựa dashboard do chính collector tạo.

### 17.7. Báo cáo benchmark mẫu

```yaml
benchmark_report:
  service: "DATA_QUALITY"
  title: "Realistic-volume performance with DQ correctness"
  benchmark_status: "EXAMPLE_NOT_EXECUTED"
  workload:
    profile_id: "profile-to-be-verified"
    fixture_id: "dq-scale-B20261210-v1"
    expected_keys: 12000
    canonical_keys: 11940
    raw_deliveries: 11976
    source_missing_keys: 60
    replay_extra_deliveries: 36
    max_hot_customer_events: 8220
    late_events: 150
  correctness_oracle:
    customer_missing: 120
    invalid_status: 40
    paid_amount_invalid: 80
    distinct_bad_events: 360
    rule_fail_instances: 390
    observed_amount_vnd: 890000
    observed_paid_amount_vnd: 814000
  performance_measurements:
    sql_p50_ms: null
    sql_p95_ms: null
    end_to_end_p99_ms: null
    cpu_seconds_per_million_events: null
    temp_spill_bytes: null
    verified_service_rate_per_second: null
  missing_evidence:
    - "No production representative workload profile attached"
    - "No runtime measurements executed in this lesson"
    - "No independent financial truth/consumer checkpoint"
  next_step:
    owner: "DQ performance owner"
    action: "Calibrate, run controlled benchmark, verify oracle"
```

Tất cả giá trị performance còn **null** vì bài này soạn phương pháp và fixture, **không tự chạy benchmark**. Ghi như vậy trung thực hơn việc tự điền số P99 đẹp để trông giống báo cáo đã đo.

## 18. Các anti-pattern cần phát hiện trước khi tin kết quả

### 18.1. Sai về dữ liệu đại diện

| Anti-pattern | Vì sao khiến benchmark sai | Cách sửa |
| --- | --- | --- |
| “Một triệu rows là đủ đại diện.” | Không xét skew, width, burst, rule mix và correction. | Workload fingerprint đa chiều. |
| Chỉ sinh IDs phân bố đều. | Hot key/tenant không có, HASH JOIN/state không bị thử. | Giữ top-N shares, joint distributions. |
| Chỉ lấy 1% rows từ bảng đã nhận. | Missing source không có row để sample. | Sample verified expected manifest. |
| Sample ID bằng phép modulo có chu kỳ. | Alias với partition/missing/retry patterns. | Hash sampling/stratification và bias check. |
| Lấy sample bình quân hot/cold không trọng số. | Overrepresent tenant nhỏ hoặc hiếm. | Weight theo population/selection probability. |
| Oversample bad data để stress rồi báo prevalence. | Tỷ lệ test không phải production incidence. | Tách stress khỏi representative metrics. |
| Copy raw PII production vào dev. | Privacy/security risk. | Synthetic/profile-driven generation có review. |
| `repeat('X')` đủ chứng minh storage scale. | Text nén/TOAST khác JSON entropy. | Profile logical width lẫn physical I/O. |
| Chỉ giữ marginal status/width frequencies. | Mất correlation peak tenant × payload. | Joint-distribution/hotspot validation. |
| Lấy một tuần không sự cố làm “normal cả năm”. | Bỏ peak/backfill/schema upgrades. | Nhiều cửa sổ và calendar cohorts. |
| Bỏ rare cohorts vì ít rows. | Không thử tail CPU/lookup failure. | Targeted rare cohort stress + weights riêng. |
| Cho source missing expected=0 khi không có arrival. | Dashboard 100% khi nguồn chết. | Manifest/scheduler independent inventory. |

### 18.2. Sai về phép đo DATA_QUALITY

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| `COUNT(raw_deliveries)` làm số business events. | Replay làm numerator phình. | Canonical logical key + version semantics. |
| `COUNT(FAIL)=0` nghĩa data sạch. | Worker timeout/không có results bị che. | Expected-vs-actual decision inventory. |
| Không phân biệt SQL NULL và blank. | Required-field errors bị bỏ sót. | Normalization policy/conformance tests. |
| Status unknown được xem PAID amount N/A. | Applicability chưa biết bị che. | U cho rule phụ thuộc, FAIL status rule riêng. |
| PAID positive amount là proof accuracy. | Có thể sai hóa đơn thật. | Independent truth/versions và reconciliation. |
| Raw key trùng là duplicate business event. | Multiple legitimate revisions/events bị xóa. | Tenant/source/event/revision/effect contract. |
| JOIN reference trên customer ID trần. | SCD2/tenant fanout, sai COUNT/SUM. | As-of & uniqueness proof. |
| Bỏ 60 missing keys khi lọc canonical. | Source completeness thành 100%. | Expected manifest-driven anti-joins. |
| Cộng 390 rule failures thành 390 bad records. | 30 records overlap được đếm hai lần. | OR per record, COUNT distinct logical keys. |
| Cộng COUNT DISTINCT giữa partitions. | Shared customers bị đếm nhiều. | Exact union/mergeable sketch có policy. |
| Lấy mean của hai P99. | Không có ý nghĩa percentile chung. | Merge observations/distributions đúng. |
| Gán source time trễ thành PASS sau backfill. | Xóa SLA breach lịch sử. | First arrival immutable, metric revisions. |
| Cho source truth unknown bằng 0 financial loss. | Ẩn ảnh hưởng chưa đánh giá. | Estimated/confirmed/unknown tách biệt. |
| Dùng average latency để thay P99. | Tail/recovery bị giấu. | Event/batch/run percentiles đúng grain. |

### 18.3. Sai về hiệu năng và phương pháp thí nghiệm

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Benchmark `generate_series` rồi gọi kết quả query DQ. | Đo cả generator. | Seed trước, tách ingest/query/end-to-end. |
| Đo chỉ một lần SQL. | Cache/JIT/scheduler noise. | Warm-up, nhiều runs, balanced order. |
| Candidate đọc ít source/rules hơn baseline. | “Nhanh” vì bỏ việc. | Exact output/coverage oracle trước performance. |
| Không lưu PostgreSQL version/settings/indexes. | Không tái lập được plan. | Experiment manifest. |
| Ép index hoặc CTE materialize ở mọi nơi. | Có thể ngăn planner, tăng temp spill. | `EXPLAIN` và workload-driven tuning. |
| Chỉ đo execution time, bỏ queue/consumer lag. | Không biết business completion SLO. | End-to-end stage timers. |
| Tính 12.000 expected/seconds là processed throughput. | Tính cả 60 keys chưa xử lý. | Arrived/verified per stage, source coverage riêng. |
| Loại timeout khỏi p99. | Survivorship bias, tail quá đẹp. | Report timeout/censored/error counts. |
| Chạy A lạnh, B nóng. | So không công bằng. | Balanced/randomized order, cache regime. |
| Coi P95 của 5 runs là đáng tin. | Tail sample quá ít. | Nhiều runs/đúng population, uncertainty. |
| Máy test cùng lúc làm generator và DB. | Resource contention không phân định được. | Instrument per component/host. |
| Có 50k target events/s nhưng producer chỉ phát 20k. | DQ chưa từng chịu load mục tiêu. | Offered/achieved/service rates riêng. |
| Không kiểm cardinality/reference fanout. | Query nhanh nhưng COUNT/SUM sai. | Stable key/constraint validation. |
| Index mọi rule predicate. | Write amplification và bloat. | Benchmark full pipeline read/write. |
| Đo toy Java modulo loop làm kết quả cluster SLO. | Không đo I/O/parse/network. | JMH micro + staging end-to-end riêng. |
| “Một SQL statement = một disk pass.” | View dedup, joins/sort/spill có scan phụ. | Plan/BUFFERS truth. |
| Tắt alarms để benchmark đạt SLA. | Kết quả nhanh vì mất kiểm soát. | Expected metric/evaluator heartbeat checks. |

### 18.4. Lựa chọn thiết kế khi nhiều chỉ số cùng query làm chậm

Không phải lúc nào kết hợp tất cả rules vào một SELECT cũng tối ưu. Một plan thay thế có thể:

1. **Stage 1:** Canonicalize source/revisions, giữ conflict/manifest evidence.
2. **Stage 2:** Shared cheap flags và additive metrics trong một lượt logic.
3. **Stage 3:** Expensive regex/reference/accuracy checks theo shard hoặc async stage có timeout accounting.
4. **Stage 4:** Join trusted decisions theo expected rule catalog, tính P/F/U/N/A/M.
5. **Stage 5:** Seal versioned metrics, reconcile source/consumer, đưa dashboard.

Việc tách Stage 3 có thể giảm critical path hay tăng parallelism nhưng có nguy cơ mixed snapshots; phải pin versions, expected check inventory và publish atomically. **Thiết kế nhanh chỉ được chấp nhận nếu kết quả vẫn đối soát được end-to-end.**

### 18.5. Những câu hỏi nên đặt với người công bố “đã tối ưu”

- Dữ liệu benchmark có giống **shape/width/skew/arrival burst** production không, nguồn đo từ đâu?
- Expected source manifests đã đủ chưa, có missing source để thử không?
- Có bao nhiêu raw deliveries, canonical events và consumer effects?
- Có bao nhiêu P/F/U/N/A/MISSING, liệu rule coverage đã thay đổi?
- Đã kiểm same source snapshot/rule/reference versions giữa baseline và candidate?
- Đo peak concurrency, index write cost, temp spill, P99 và recovery time chưa?
- Benchmark được lặp mấy lần, có giữ cache/JIT/timeout details?
- Với data corrections/replay, metrics/consumer được sửa idempotent chưa?
- Các kết luận P99/cost có error bars, unit, sample size và workload profile không?
- Có independent truth cho accuracy và owner chấp nhận residual risk không?

Nếu không trả lời được những câu hỏi cốt lõi, ghi **BENCHMARK_INCONCLUSIVE** và yêu cầu evidence thay vì suy diễn từ một con số milliseconds.

## 19. Bài thực hành có đáp án

### Bài 1 — Thế nào là workload đại diện?

Đội DQ chạy 1 triệu rows ngẫu nhiên, 100% customer IDs hợp lệ, không retry, cùng độ dài 256 bytes, đều theo giờ. Production có tenant hot, hàng chục biến thể JSON, 2% records payload lớn, arrival bursts và reference chưa ready.

**Đáp án:** Dataset test **không đại diện** mặc dù đã đạt 1 triệu rows. Cần đo empirical source/tenant/partition shares, row-size/entropy distribution, burst peak, null/invalid/retry/correction rates, reference readiness và concurrency. Tách representative test khỏi failure-injection stress; không dùng dữ liệu PII nguyên bản chỉ để giữ distribution.

### Bài 2 — Expected, arrived và deliveries

Fixture có 12.000 expected keys, bỏ các n chia hết 200; những n chia hết 250 đã đến được replay một lần.

**Đáp án:** 60 missing, 11.940 arrived canonical, 48 retry candidates nhưng 12 candidate không đến vì cũng chia hết 200, nên 36 extra deliveries; raw total 11.976. **Không** lấy 11.976/12.000 làm coverage, vì numerator gồm duplicates.

### Bài 3 — Phân bố missing và replay theo partition

Business partition là `p(n mod12)`. Missing khi n mod200=0; retry khi n mod250=0 trên arrived events.

**Đáp án:** p0/p4/p8 mỗi partition 20 missing và 4 replay; p2/p6/p10 có 8 replay và 0 missing; các partition khác 0 missing/0 retry. Mỗi partition expected 1.000. Vì vậy p0/p4/p8 arrived 980, raw 984; p2/p6/p10 arrived 1.000, raw 1.008. Tổng đúng 60 missing và 36 extra deliveries.

### Bài 4 — NULL, blank và một hot key

Customer missing khi n mod100=1. Nếu n mod200=1 là SQL NULL, nếu n mod200=101 là blank. Các event khác có `C-HOT` khi n mod10 thuộc 0..6.

**Đáp án:** 120 customer missing trong arrived: 60 NULL và 60 blank; C-HOT có 8.220 events trên 11.940 canonical ≈**68,84%**. Hot key có thể gây skew cho group/lookup nhưng không chứng minh reference lookup sai; phải kiểm JOIN uniqueness/as-of.

### Bài 5 — Status invalid và PAID rule applicability

Status UNKNOWN_CODE ở n mod300=2; negative amount -100 ở n mod150=3; các status còn lại phân loại theo n mod10.

**Đáp án:** status invalid=40; PAID_AMOUNT_POSITIVE trên arrived có **P=8.220, F=80, N/A=3.600, U=40**. `8220+80+3600+40=11940`. PAID pass rate among applicable là `8220/8300≈99,0361%`. Không biến U thành N/A khi source status chưa rõ.

### Bài 6 — Phân biệt số lần FAIL và số bản ghi lỗi

120 customer missing, 40 invalid status, 80 invalid PAID amount và 150 late; 30 records vừa customer missing vừa late.

**Đáp án:** tổng rule FAIL instances=`120+40+80+150=390`, nhưng distinct bad logical events=`390−30=360`. Vì các FAIL khác không overlap theo fixture, không phải trừ thêm. Dùng per-row OR flag trước COUNT để đếm distinct records bị ít nhất một FAIL.

### Bài 7 — Tính observed amount và PAID amount

Mỗi record có amount 100, trừ n mod150=3 có -100, n mod10=9 có -40, n mod10=8 có 0. Missing source là n mod200=0; status invalid n mod300=2.

**Đáp án:** canonical observed SUM `890000 VND`; SUM riêng status PAID `814000 VND`. Raw amount nếu cộng cả 36 extra replay deliveries thêm `3600` thành **893600 VND**, nhưng raw sum đó không phải doanh thu chính thức. PAID positive amount ≠ independent financial accuracy; cần billing truth để xác minh.

### Bài 8 — Tail latency bị bỏ qua bởi P95

Trong 11.940 canonical events, 150 có first-arrival lag 30 phút, còn lại 2 giây.

**Đáp án:** P50=2 giây, P95=2 giây, P99=1.800 giây theo các phương pháp percentile thông dụng với hai giá trị rõ ràng và tail >1%. Late rate among arrived `150/11940≈1,256%`. Nếu timeliness SLO 15 phút, 150 records vi phạm; nhìn P95 riêng sẽ không phát hiện tail này.

### Bài 9 — Số bản ghi thiếu hoàn toàn không có row để tính rule

Raw canonical view có 11.940 records, mọi record đã được các computed predicates xét. Dashboard ghi “quality evaluated 100%”.

**Đáp án:** câu này chỉ có thể đúng trên **arrived canonical scope**, không phải source expected scope. Verified manifest 12.000 keys, missing60 → source completeness **99,5%**. Production còn phải đối chiếu expected rule instances vs trusted actual results; computed SQL flags không chứng minh evaluator đã chạy.

### Bài 10 — Bẫy lấy mẫu modulo

Chọn `n mod100=0` hoặc `n mod100=1` từ 12.000 expected keys, mỗi cách được 120 keys.

**Đáp án:** modulo0 chứa 60 missing → 50%; modulo1 không có missing → 0%; truth population=60/12000=0,5%. Dữ liệu có periodicity khiến sampling theo residue sai lệch. Dùng hash-based sampling với seed, stratification và bias checks; để hard completeness gate vẫn cần exact manifest.

### Bài 11 — Ước lượng có trọng số khi oversample tenant nhỏ

T_HOT chiếm 90% population và sample defect rate là 1%. T_COLD chiếm 10% và sample defect rate là 5%; mỗi tenant lấy 200 expected keys.

**Đáp án:** mean không trọng số hai rates =`(1%+5%)/2=3%`, **không** là population estimate. Weighted estimate theo tenant shares =`0,9×1%+0,1×5%=1,4%`, dưới giả định mẫu xác suất đại diện trong từng tenant và labels đầy đủ. Trọng số mỗi row tương ứng khoảng54 (hot) và6 (cold). Độ bất định có thể lớn vì sample chỉ 200/stratum; công bố CIs/coverage.

### Bài 12 — Ảnh hưởng JOIN hot key có hai reference rows

C-HOT xuất hiện 8.220 canonical events, reference lookup có hai candidates cho C-HOT; các keys khác join không match và LEFT JOIN giữ một row.

**Đáp án:** joined rows =`11940+8220=20160`; distinct logical events vẫn 11.940. Nếu sau JOIN tính `SUM(amount)` trực tiếp thì hot rows có thể bị cộng hai lần; phải kiểm reference uniqueness/as-of valid intervals, không chữa bằng `DISTINCT` mù.

### Bài 13 — Độ rộng dữ liệu và kết quả benchmark sai

Generator dùng `repeat('X',32768)` cho vài records, và người triển khai thấy storage size nhỏ; kết luận “DB xử lý 32KiB JSON nhanh”.

**Đáp án:** sai. `OCTET_LENGTH` cho logical text size, còn ký tự X nén rất mạnh; DB có thể TOAST/compress và SELECT không chạm tới payload. Cần realistic synthetic entropy/JSON shape, actual I/O/read bytes, `pg_total_relation_size`/TOAST, parse CPU và source width profile. Không mang PII thật để sửa benchmark.

### Bài 14 — Speedup có điều kiện correctness

Hai phương án xử lý cùng 1.194.000 arrived canonical records; A mất 120 giây, B 90 giây. B cũng ghi spill 5 GiB so với A 4 GiB.

**Đáp án:** speedup 120/90≈1,333×; throughput A=9.950 events/s, B≈13.266,7 events/s (trên số arrived). B giảm wall time 25% trong **tình huống giả định** nhưng tăng temp spill, cần kiểm disk contention/P99/concurrency. Chỉ chấp nhận nếu cả hai qua oracle source/rule/consumer và SLO; không tự gọi B “tốt hơn cho mọi workload”.

### Bài 15 — Arrival burst, backlog và recovery

Trong 60 giây, đến 3.000 events/s, engine chỉ xử lý ổn định 2.400 events/s. Sau đó lưu lượng còn 1.500 events/s, năng lực engine vẫn 2.400/s.

**Đáp án:** backlog tăng khoảng `(3000−2400)×60=36000 events`; net drain khoảng 900 events/s → khoảng **40 giây** để xóa queue sau burst nếu giả định rates không đổi và không còn retries/pauses. Chưa tính source completeness/consumer lag; benchmark cần cả tail và thời gian phục hồi.

### Bài 16 — Sửa source revision và rút đóng góp cũ

Một arrived PAID event n=3 ban đầu amount -100; revision 2 được business owner xác minh amount +100, các trường khác không đổi.

**Đáp án:** current observed amount `890000→890200 VND`; current PAID sum `814000→814200 VND`; PAID F `80→79`, PAID P `8220→8221`; distinct bad logical rows `360→359` và fail instances `390→389`. Arrived logical key count vẫn **11.940**. Phải retract -100 rồi add +100 hoặc rebuild; không cộng revision2 như event mới, và giữ historical SLA/metric revision.

### Bài 17 — Sự cố measurement bị benchmark làm “sạch” giả

Ở peak load, evaluator không ghi trusted results cho 10% expected rule instances; bảng actual FAIL chỉ có 5 rows. Một dashboard báo “5 FAIL, 99,99% PASS” trên những results còn tồn tại.

**Đáp án:** báo cáo thiếu denominator và che **MISSING_RESULT**. Cần expected rule inventory, actual trusted decision count, execution status, source/rule/reference versions, U/N/A, timeout và evidence seal. Một run có thể đạt throughput nhưng **không đạt DQ measurement coverage SLO**, cần hold/escalate theo mandatory gate policy. Không tự gán 10% missing checks thành data FAIL; cũng không coi là PASS.

### Bài 18 — Thiết kế đo hiệu năng đại diện cho DATA_QUALITY

Tổ chức vận hành nhiều nguồn batch/stream, hàng triệu logical events mỗi ngày, một tenant rất nóng, payload JSON rộng, CDC corrections, retries và business SLO cần báo cáo trước giờ chốt. Hãy đề xuất bộ benchmark và tiêu chí kết luận.

**Đáp án theo thứ tự thực hiện:**

1. **Workload profile:** xác định verified expected source/window counts, tenant/partition shares, row width/entropy, key skew, arrival bursts, retry/correction/late mix.
2. **Safety:** lấy thống kê và synthetic data thay vì sao chép PII, có ACL/retention/reviewer.
3. **Data grain:** source logical key/version, raw delivery ID và consumer effect ID tách biệt.
4. **Source manifest:** expected key/sequence/window inventory độc lập với arrived rows, as-of/seal proof.
5. **Fixtures:** deterministic 12k oracle và scaled data được hiệu chỉnh với joint distribution, không chỉ nhân số hàng.
6. **Rare failures:** thêm NULL/blank/invalid, entire missing partitions, reference U, worker missing results và replay/correction.
7. **Correctness baseline:** SQL/Java oracle cho counts, P/F/U/N/A/M, amount, timestamps, unexpected keys và current revisions.
8. **Candidate design:** chỉ tối ưu sau khi đầu ra đúng; dùng shared rule flags/conditional aggregation, partitioning/index/materialization khi đo có lợi.
9. **Representative scenarios:** normal, high, peak, burst/recovery, mixed concurrency, reference-degraded và injected pathological skew.
10. **Controlled benchmark:** same snapshot, rule/reference versions, balanced A/B order, warm-up/cache regime và đủ rounds.
11. **Performance telemetry:** `EXPLAIN/BUFFERS`, CPU, memory, spill, WAL/disk, GC, network, verified throughput và P50/P95/P99 theo event/batch/run đúng grain.
12. **End-to-end:** nguồn→DQ evaluation→metric seal→consumer applied; queue growth, drain và historical SLA.
13. **Scale breakpoints:** thử vài N và width/skew/partition sizes, tìm khi hash/sort spill hoặc hot key queueing tăng đột ngột.
14. **Acceptance:** correctness/evidence gates trước, sau đó business latency/capacity/cost SLO và headroom.
15. **Reproducibility:** dataset digest/seed, workload profile evidence, hardware/version/settings, raw results, CI/uncertainty.
16. **Rollout:** canary/shadow, metric reconciliation, idempotent revisions, rollback, independent monitors và incident owner.

**Điểm cốt lõi:** benchmark đại diện **không** chỉ có nhiều rows; nó phải tái hiện các chi phí và rủi ro thực tế, rồi chứng minh hệ DATA_QUALITY **vẫn phát hiện đúng, không mất bằng chứng và hoàn tất trước deadline** khi tải tăng.

## 20. Checklist và kết luận

### 20.1. Trước khi tạo dataset và đo

- [ ] Đã xác định service DATA_QUALITY, owner, business goals, data products và source/tenant/window scope.
- [ ] Phân biệt business logical events, transport deliveries, source revisions và consumer business effects.
- [ ] Có expected source manifests/sequence/keyspace độc lập với nguồn đã đến.
- [ ] Biết manifest đã sealed/verified hay chỉ provisional; có source cutoff/deadline rõ.
- [ ] Có source schema, business rule, reference snapshot và metric-definition versions.
- [ ] Đo production-like expected count, arrived count, raw delivery count **riêng**.
- [ ] Workload profile có volume p50/p95/peak theo business calendar và source cohort.
- [ ] Workload profile có physical/logical row width, payload types/entropy và source schema variability.
- [ ] Đo top tenant/key hot shares, partition skew và group cardinalities.
- [ ] Đo distribution của NULL/blank, invalid status, conditional rule applicability và U/N/A.
- [ ] Đo retry, source corrections, duplicate delivery và duplicate **business effects** riêng.
- [ ] Đo event-to-first-arrival P50/P95/P99, bursts, processing queue và consumer lag.
- [ ] Có reference/truth/evaluator readiness và expected mandatory rule inventory.
- [ ] Không lấy mẫu từ received-only khi muốn đánh giá source completeness.
- [ ] Kiểm periodic aliasing, stratified sampling weights, rare cohort coverage và uncertainty.
- [ ] Dataset dùng synthetic/approved transformations, không sao chép PII và secrets tùy tiện.
- [ ] Generated dataset có seed/version/digest và **post-generation distribution validation**.
- [ ] Phân biệt representative profile, peak trace, stress và failure injection.

### 20.2. Trước khi công bố một kết quả benchmark

- [ ] Dữ liệu nhỏ có **oracle** đúng counts/keys/amounts/flags trước khi scale.
- [ ] Verified expected-vs-arrived anti-join theo cả hai chiều, không chỉ count equality.
- [ ] Canonical logical key duy nhất theo tenant/source/batch/event/revision policy.
- [ ] Same-revision payload conflict được phát hiện, không chọn ngẫu nhiên source truth.
- [ ] Không dùng raw delivery count hoặc reference fanout làm expected logical events.
- [ ] Customer SQL NULL và non-null blank được phân biệt, normalization policy nhất quán.
- [ ] PAID validity P/F/U/N/A dùng applicable denominator; không nhầm status unknown với N/A.
- [ ] Phân biệt `distinct bad logical rows` với tổng `rule FAIL instances`.
- [ ] Accuracy cần independent business truth, không suy từ amount positivity hoặc total SUM.
- [ ] Referential integrity cần reference readiness/as-of; JOIN NULL chưa chắc là orphan.
- [ ] Rule MISSING/STALE được phát hiện từ expected-vs-actual decision inventory.
- [ ] Source hoàn toàn không đến vẫn có metric expected/coverage và issue owner.
- [ ] End-to-end accuracy, consistency, uniqueness và timeliness có đúng external evidence.
- [ ] Benchmark A/B chạy cùng dataset, source/rule/ref/manifest versions và cutoff.
- [ ] Không đo data generator cùng thời gian rule query mà vẫn gọi đó query benchmark.
- [ ] Có warm-up, nhiều rounds, balanced order, cache regime, đủ tail samples và uncertainty.
- [ ] Ghi actual offered traffic, accepted traffic, verified service rate và queue backlog.
- [ ] Ghi `EXPLAIN (ANALYZE, BUFFERS)`, read/hit/temp spill, CPU/RAM/WAL/network và indexes.
- [ ] Không nói một SELECT aggregate luôn chỉ có một physical disk scan.
- [ ] Đo index write cost, materialized view refresh, dedup và source-revision processing.
- [ ] Group cardinality/skew và reference JOIN fanout được kiểm bằng actual plans/row counts.
- [ ] Đo latency theo đúng grain: event, batch, metric run hoặc consumer; không trộn P99.
- [ ] Timeout/cancelled/error runs không bị loại im lặng khỏi thống kê.
- [ ] Kiểm scale ở nhiều N, width, skew, arrival bursts và concurrent mixed workloads.
- [ ] Performance decisions có source/risk SLO, business deadline và headroom được duyệt.

### 20.3. Batch/stream/recovery và audit

- [ ] Batch completeness dựa verified manifests chứ không chỉ rows đã được scan.
- [ ] Stream window/watermark và historical event-time/first arrival được ghi riêng.
- [ ] Retry sau commit/ACK loss không làm nhân đôi business aggregate effects.
- [ ] Source correction version n+1 retract/recompute contribution cũ theo contract.
- [ ] MIN/MAX, DISTINCT, percentiles có state/rebuild/approximation policy phù hợp.
- [ ] Backfill không xóa source/timeliness SLA breach trong lịch sử.
- [ ] Metric snapshot có run/version, expected metric inventory, cutoff, evidence ref, revision.
- [ ] Chỉ seal/publish trusted metric run khi expected outputs/measurement coverage phù hợp.
- [ ] Consumers có applied-version checkpoint và reconcile corrected effects.
- [ ] Đã thử entire missing partition, reference U, evaluator timeout và source conflict.
- [ ] Metrics collector có independent heartbeat để phát hiện run vắng/stale.
- [ ] Không log customer IDs/raw payloads vào high-cardinality metric labels; có ACL/retention.
- [ ] Báo rõ những gì là synthetic fixture, assumptions, điều chưa đo và uncertainty.
- [ ] Có runbook, issue owner, rollback/canary và quan sát recurrence sau rollout.

### 20.4. Bảy điều phải nhớ

1. **Đại diện không đồng nghĩa chỉ nhiều dữ liệu.** Cần volume, width, skew, rate bursts, missing/retry/corrections, rule/reference complexity và concurrency gần với workload đã đo.
2. **Tốc độ cao không bù được dữ liệu thiếu.** Expected source keys, canonical arrived events và applicable rule instances có mẫu số riêng; missing source và MISSING_RESULT phải hiện trong kết quả.
3. **Lấy mẫu có thể phản bội ngay cả khi số lượng hợp lý.** Periodic sampling, oversample rare cases và sample từ received-only có thể làm tỷ lệ sai mạnh; dùng thiết kế mẫu, weights và confidence đúng.
4. **Một query nhanh không chứng minh một pipeline nhanh.** Benchmark SQL plan/I/O khác benchmark JSON parsing, ingest, reference lookup, metric seal, consumer applied và business deadline.
5. **P95 không thay P99 hoặc phục hồi sau burst.** Tail, hot-key skew, spill, backpressure và recovery khi source tiếp tục đến quyết định khả năng chịu tải.
6. **Source revisions, retries và corrections là workload thật.** Phải giữ idempotency, retractions, current/historical metrics và consumer versions; không coi duplicate delivery là hai business events.
7. Đối với **DATA_QUALITY**, chỉ chấp nhận tối ưu khi dữ liệu đại diện cho thực tế **và** bộ kiểm sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất, kịp thời** vẫn đúng, có bằng chứng, có thể đối soát và hoàn thành trong giới hạn tài nguyên/thời gian được duyệt.
