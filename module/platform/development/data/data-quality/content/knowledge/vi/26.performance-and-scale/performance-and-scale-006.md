# Xử lý độ lệch phân vùng và nhóm khóa có quá nhiều bản ghi

## Mục tiêu học tập

Trong chương **Hiệu năng và quy mô** của module **DATA_QUALITY**, việc kiểm tra chất lượng dữ liệu phải đúng **ngay cả khi một phân vùng nhận phần lớn traffic** hoặc **một khóa nghiệp vụ có quá nhiều bản ghi**. Nếu chạy cùng một truy vấn kiểm dữ liệu trên các phân vùng chênh lệch rất lớn, một worker có thể trở thành nút thắt, làm trễ watermark, kéo dài thời gian có kết quả đánh giá và tăng nguy cơ hết bộ nhớ. Tuy nhiên, tối ưu phân phối tải bằng cách cắt nhóm tùy tiện có thể làm sai **mẫu số, phép tổng hợp, uniqueness, thứ tự sự kiện và độ chính xác của DQ result**.

Bài thuộc dịch vụ **DATA_QUALITY**: đánh giá dữ liệu theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, kết hợp data profiling, quy tắc/chỉ số, phát hiện bất thường, xử lý bản ghi lỗi, giám sát pipeline bằng **SQL và Java**. Trọng tâm là **xử lý phân phối tải không đồng đều mà vẫn bảo toàn ý nghĩa nghiệp vụ và bằng chứng đánh giá**.

Sau bài học, người học có thể:

1. Phân biệt **partition skew**, **hot key / heavy hitter**, **large group**, **data skew**, **workload skew** và **slow straggler**.
2. Xác định **physical/source partition**, **logical business key**, **processing shard**, **aggregation grain** và **DQ population** khác nhau thế nào.
3. Đo độ lệch bằng **row count, bytes, processing time, state size, task lag, max/mean ratio, coefficient of variation, p95**, và hiểu giới hạn từng số đo.
4. Phân tích tác động tới **shuffle, joins, window aggregates, dedup, watermark, retries, checkpoint, memory/backpressure**.
5. Nhận diện trường hợp **salting chia hot-key processing**, nhưng **không sửa upstream partition đã nghẽn**.
6. Thiết kế **deterministic salting** và **two-stage partial/final aggregation** cho phép tính có thể hợp nhất.
7. Bảo toàn **ID set, numerator/denominator, affected IDs, DQ verdict, lineage, window/event time** trước/sau tối ưu.
8. Thực hành fixture **100 events, 4 source partitions 70/10/10/10, khóa HOT có 60 events**, rồi chia downstream thành **4 work shards mỗi shard 25 events**.
9. Viết **PostgreSQL** profiling skew, aggregate hai tầng và chứng minh kết quả bằng oracle độc lập; viết **Java 17** với BigDecimal, Instant, assertions và kiểm duplicate/replay.
10. Lập kế hoạch **capacity, regression tests, incident runbook và release gate** khi tăng tải.

> **Nguyên tắc:** **Cải thiện phân bố công việc không được thay đổi tập sự kiện được kiểm, grain của khóa, số lần tác động nghiệp vụ hoặc verdict chất lượng.** Đo tải ở đúng tầng, so kết quả trước/sau trên cùng snapshot và giữ bằng chứng có thể kiểm toán.

## 1. Những loại lệch dễ bị nhầm với nhau

### 1.1. Lệch phân vùng — partition skew

Giả sử có bốn phân vùng nguồn P0–P3 cùng loại events:

| Source partition | Rows | Tỷ trọng |
|---|---:|---:|
| **P0** | **70** | **70%** |
| P1 | 10 | 10% |
| P2 | 10 | 10% |
| P3 | 10 | 10% |
| **Tổng** | **100** | **100%** |

Trung bình 100/4=25. Tỷ số:

\[
\operatorname{max\_to\_mean}=\frac{70}{25}=\mathbf{2,8}.
\]

Lệch có thể do producer partition key, range partition, tenant lớn, traffic burst hoặc một consumer chậm. **Số rows không luôn đại diện CPU**: 10 records chứa JSON lớn hoặc rule phức tạp có thể nặng hơn 70 records đơn giản.

### 1.2. Nhóm khóa quá lớn — hot key/heavy hitter

Một customer_id=HOT sở hữu 60/100 events. Các customer khác có một event mỗi người. Khi GROUP BY customer_id hoặc window/dedup state theo customer, cả 60 events có thể trở thành **một logical group**, làm lệch xử lý ngay cả khi dữ liệu ban đầu đã rải đều source partitions.

Ngược lại, **một source partition 70 events không chứng minh chỉ có một hot key**. Nó có thể chứa nhiều keys độc lập do range assignment. Phải profiling **cả partition distribution lẫn key-frequency distribution**.

### 1.3. Source partition khác processing shard

| Khái niệm | Ví dụ | Vai trò |
|---|---|---|
| **Source partition** | Kafka P0 hoặc file partition | Nơi dữ liệu được tạo/đọc, offset và ordering |
| **Business key** | customer_id=HOT | Khóa nghiệp vụ của phép tính |
| **Shuffle/repartition key** | (customer_id,salt_bucket) | Khóa chia việc sau ingest |
| **Work shard** | 0,1,2,3 | Đơn vị worker nhận các partial groups |
| **Event ID** | E001…E100 | Định danh event để kiểm duplicates và lineage |
| **DQ grain** | Một event, customer hoặc time window | Định nghĩa mẫu số và cách gộp |

Nếu nguồn P0 vốn nhận 70% traffic, thêm salt **sau consumer** có thể chia downstream aggregation, nhưng **không tự tăng throughput broker P0**. Phải xử lý upstream partitioning/consumption nếu bottleneck trước shuffle.

### 1.4. Lệch dữ liệu khác lệch công việc

**Data skew**: rows/bytes không đều. **Workload skew**: CPU time, reference lookups, sort size hoặc join fanout không đều. Một event có payload bất thường hay slow lookup làm worker chậm dù row count thấp. Một worker chậm do GC/disk/network cũng có thể là **hạ tầng straggler**, không phải data skew.

Điều tra cần tách **data distribution**, **per-event cost** và **worker/system health** trước khi quyết định tối ưu.

## 2. Tác động tới sáu chiều DATA_QUALITY

| Dimension | Ảnh hưởng của skew | Tối ưu sai có thể gây |
|---|---|---|
| **Completeness** | Shard chậm khiến expected IDs chưa xuất hiện trước cutoff | Loại shard chậm khỏi denominator, tạo PASS giả |
| **Validity** | Một key chứa nhiều record lỗi gây rule CPU nặng | Sample hot key và bỏ vi phạm E059 |
| **Accuracy** | Join reference có key nóng làm bùng row count | Replication sai gây duplicate amount |
| **Consistency** | Cross-partition groups xử lý lệch thời điểm | State phân mảnh, mất đối chiếu toàn khóa |
| **Uniqueness** | Same event ID đi qua nhiều shards/retries | Local DISTINCT không chứng minh global uniqueness |
| **Timeliness** | Queue lag, checkpoint kéo dài | Dùng processing time che event-time latency |

Một batch có thể đạt rules trên ba shards nhanh nhưng shard thứ tư vẫn chưa xong. Không công bố **PASS_FINAL** nếu product đòi full coverage và còn **PENDING/UNKNOWN**. Với streaming, watermark/cutoff phải dựa theo event/source evidence, không lấy thời điểm xử lý nhanh hơn làm business time.

## 3. Nhận diện, đo lường và giới hạn

### 3.1. Bộ chỉ số profiling

- **Rows/bytes trên mỗi source partition** trong cùng batch/window.
- **Top-K business keys** theo rows, bytes, unique event IDs và processing cost.
- **Task CPU/wall time**, CPU time/event, retries, GC và spill-to-disk bytes.
- **Input lag**, event-time lag, watermark lag, checkpoint duration, queue depth.
- **Shuffle bytes/rows**, join fanout, number of output groups.
- **Per-key state size**, distinct count và window cardinality.
- **Expected vs observed ID coverage**, duplicate events và DQ failed IDs.
- **Source/reference/rule versions**, cutoff và as-of để so cùng population.

Giữ cả **per-partition/per-key metrics và global totals**. Chỉ báo p95 toàn job có thể che một hot shard luôn vượt SLA.

### 3.2. Max/mean và coefficient of variation

Với bốn partition counts \(x=[70,10,10,10]\):

\[
\bar{x}=\frac{70+10+10+10}{4}=25.
\]

\[
\operatorname{CV}=
\frac{
\sqrt{((70-25)^2+3(10-25)^2)/4}
}{25}
=
\frac{\sqrt{675}}{25}
\approx\mathbf{1,0392}.
\]

CV là **population standard deviation / mean**. Nếu mean=0 (không dữ liệu), ratio/CV phải ghi N/A hoặc UNKNOWN theo contract. Với chỉ bốn partitions, p95 gần giá trị max, cần biết thuật toán percentile và cỡ mẫu. **Ngưỡng cảnh báo** phải hiệu chỉnh theo SLA, partitions và baseline; max/mean 2,8 không phải luật phổ quát cho mọi nguồn.

### 3.3. Tỷ trọng khóa nóng

\[
\operatorname{hot\_key\_share}=\frac{60}{100}=\mathbf{60\%}.
\]

Fixture có **41 distinct customers**: một HOT (60 rows) và 40 cold customers mỗi người một row. **Số customers không phải số events**: không được đổi mẫu số event-level 100 thành 41.

### 3.4. Giới hạn của ước lượng tốc độ

Nếu giả định **2 ms/event** và một worker trên mỗi partition xử lý tuần tự, thời gian tối thiểu do partition chậm nhất là **70×2=140 ms**. Phân phối đều 25 events/worker có mức **50 ms**. Đây chỉ là **ước lượng giả định**, chưa tính network, shuffle, serialization, checkpoint và startup; không tuyên bố thực tế nhanh hơn đúng 2,8 lần.

### 3.5. Quy trình nhận diện bottleneck

1. Worker chậm có **nhiều rows/bytes hơn** hay có **cost/event cao hơn**?
2. Độ lệch nằm ở **source ingestion** hay sau **shuffle/aggregate/join**?
3. Có **một key lớn** hay nhiều keys phân bố kém?
4. Workload có **chia thành partial states và merge an toàn** được không?
5. Dữ liệu/source manifest đã FINAL, các partitions đã đủ watermark chưa?
6. Sau tối ưu, **event coverage, uniqueness và metrics** có còn bằng baseline không?

**Scale out workers** chỉ giải quyết phần workload có thể song song. Nếu một hot group bị khóa vào một task, tăng 4 lên 40 workers vẫn có thể để một task ôm phần lớn chi phí.


## 4. Fixture cố định để tái hiện lệch tải

### 4.1. Source, batch, thời gian và contract

~~~text
service                DATA_QUALITY
batch_id               SKEW-FIXTURE-20261120
source_snapshot        SOURCE-v1
schema_version         order-event-v1
manifest_final         true
evaluation_as_of       2026-11-20T12:10:00Z
expected_event_ids     E001 ... E100
expected_event_count   100
source_partitions      P0, P1, P2, P3
business_group_key     customer_id
hot_customer_id        HOT
hot_events             E001 ... E060
cold_customer_ids      C001 ... C040
latency_sla_seconds    300 inclusive
downstream_shards      0,1,2,3
currency               USD
~~~

- Mỗi record có **event_id** duy nhất, source_partition, customer_id, amount_usd, event_at, received_at.
- E001…E060 thuộc customer_id HOT; tất cả ở source partition P0.
- E061…E100 lần lượt thuộc C001…C040, **mỗi customer một event**.
- P0 nhận **E001…E070 (70 rows)**; P1 nhận E071…E080; P2 nhận E081…E090; P3 nhận E091…E100 (mỗi partition 10).
- Amount bằng 10.00 USD, **ngoại trừ E059 amount −5.00 USD** vi phạm rule amount dương.
- Mọi event có received_at cách event_at 60 giây, **ngoại trừ E085 cách 600 giây**, vi phạm SLA 300 giây.
- Timestamps là UTC cố định, không lấy thời gian hiện tại.
- Manifest kỳ vọng đúng **100 unique event IDs**; không bỏ event chậm để hệ thống trông nhanh hơn.

### 4.2. Tổng số lượng và số tiền diagnostic

| Tập | Rows | Amount (USD) | Ghi chú |
|---|---:|---:|---|
| HOT | **60** | **585.00** | 59×10−5=585; gồm E059 |
| C001…C040 | **40** | **400.00** | 40 groups, 1 row/group |
| **Toàn batch** | **100** | **985.00** | 99×10−5=985 |
| P0 | 70 | 685.00 | HOT 60 + cold C001…C010 |
| P1 | 10 | 100.00 | C011…C020 |
| P2 | 10 | 100.00 | C021…C030 |
| P3 | 10 | 100.00 | C031…C040 |

**985.00 USD chỉ là diagnostic sum**, không phải doanh thu đã duyệt vì E059 amount âm. Tổng numeric vẫn phải bảo toàn trước/sau repartition; nếu E059 biến mất, nguồn và đích sẽ lệch.

### 4.3. Kỳ vọng data-quality trên cùng event population

| Rule | Grain | Numerator / denominator | Verdict |
|---|---|---|---|
| **EXPECTED_EVENT_COVERAGE** | Unique expected events | 100/100 | PASS |
| **CUSTOMER_PRESENT** | Logical event | 100/100 | PASS |
| **EVENT_ID_UNIQUENESS** | Logical event | 100 distinct/100 rows | PASS |
| **AMOUNT_POSITIVE** | Logical event | 99/100 | **FAIL E059** |
| **EVENT_TIMELINESS_300S** | Logical event | 99/100 | **FAIL E085** |
| **GROUPED_AMOUNT_RECONCILIATION** | Sum over customers | 985.00/985.00 | PASS reconciliation |
| **HOT_GROUP_COUNT** | Customer HOT | count=60 | Confirmed load |

Hai DQ failures là **E059 và E085**, thuộc hai business event IDs khác nhau. **Skew không phải ngoại lệ để bỏ kiểm** hoặc loại HOT khỏi mẫu số. Source snapshot chưa bị tối ưu thành một snapshot khác; work shards là triển khai vật lý.

### 4.4. Hai loại phân bố cùng tồn tại

~~~text
Source partitions:
P0: 70 events   ##################################################
P1: 10 events   ##########
P2: 10 events   ##########
P3: 10 events   ##########

Logical business grouping:
HOT : 60 events
C001:  1 event
C002:  1 event
...
C040:  1 event
~~~

Không chữa được hot-key group bằng cách đơn thuần tăng source partitions nếu bước GROUP BY customer_id vẫn gom HOT vào một task. Và salting downstream **không sửa broker/source P0** vốn nhận 70 events.

## 5. Các chiến lược xử lý skew đúng tầng

### 5.1. Chọn biện pháp theo bottleneck

~~~mermaid
flowchart TD
    A["Task hoặc shard chậm"] --> B{"Rows/bytes lệch?"}
    B -->|Không| C["Xem CPU, GC, I/O, network và rule cost"]
    B -->|Có| D{"Lệch tại source partition?"}
    D -->|Có| E["Xem producer routing, partitions, consumer throughput"]
    D -->|Không| F["Xem group key, shuffle, join fanout"]
    E --> G["Đo lại lag, coverage, DQ verdict"]
    F --> H{"Partial state có thể merge?"}
    H -->|Có| I["Deterministic salt + partial/final"]
    H -->|Không| J["External sort, incremental state, specialized algorithm"]
    I --> G
    J --> G
    C --> G
~~~

Tăng worker count, tăng physical partitions, preaggregate, salting, broadcast dimension, spill và approximate sketches **không phải các giải pháp tương đương**. Đo trước rồi mới chọn.

### 5.2. Cân bằng source partitions

Nếu producer chọn key không hợp lý:
- Kiểm **ordering contract**, tenant isolation, source event identity và partition routing.
- Có thể thay producer key hoặc source parallelism cho **future events**, với migration plan, offset/checkpoint và consumer coordination.
- Nếu một logical key luôn hash tới cùng partition, **chỉ tăng partition count không tự chia key nóng**.
- Không sửa source_partition của raw events cũ để ngụy tạo bằng chứng.
- Nếu cần chia một source key vật lý, phải thiết kế subkey được contract cho phép; điều này có thể làm mất **per-key ordering** và buộc downstream hợp nhất có thứ tự.

### 5.3. Salt ổn định ở aggregation downstream

Thay vì GROUP BY customer_id ngay từ đầu, đưa **salt_bucket** với 4 buckets dựa trên **stable event identity**:

1. **Partial:** GROUP BY (customer_id,salt_bucket); tính SUM, COUNT, số lượng violations theo rule.
2. **Final:** GROUP BY customer_id; cộng các partial counts/sums/violation counts.
3. **Verify:** so final output với **unsalted reference oracle** trên cùng source snapshot.

HOT có **60 events**, chia 4 salts thành **15 rows/salt**. Bốn work shards nhận lần lượt **15 HOT + 10 cold = 25 rows** mỗi shard trong fixture. Sau hợp nhất, vẫn có đúng **41 customer groups**; HOT là **một** business customer với count=60.

**Salt là physical processing coordinate**, không được thêm vào business customer ID trong product cuối cùng. Không làm một HOT customer trở thành bốn customers.

### 5.4. Stable salting trong replay và streaming

Phân bổ theo deterministic event ID/version (fixture dùng numeric suffix modulo 4). **Không dùng random() mỗi retry** nếu dedup hoặc state dựa vào salt: cùng event có thể đổi shard, tạo double count hay state inconsistency.

Production cần:
- Stable source/tenant namespace và canonical event identity.
- Salt algorithm/version, số buckets và hashing contract.
- Chính sách **rescale/migration** khi đổi bucket count, checkpoint và state version.
- Global dedup/idempotency; không mặc định local distinct trên mỗi shard là global.
- Original partition/offset, event ID, salt, run_id, rule version và lineage.
- Correctness gate so **same expected IDs, counts, amount, affected IDs, verdicts**.

### 5.5. Phép tính nào hợp nhất partial được?

| Phép tính | Cách gộp đúng |
|---|---|
| **COUNT, SUM** | Cộng counts/sums trên cùng grain/window sau dedup |
| **MIN, MAX** | Lấy min/max của partials |
| **AVG** | Lưu (SUM,COUNT), sau đó SUM/SUM; không average partial averages chưa có trọng số |
| **Invalid/late event count** | Cộng per-event violation counts với stable event identity |
| **Violation ID set** | UNION affected ID sets; tránh repeat do replay |
| **Distinct count** | Không cộng local DISTINCT nếu IDs có thể ở nhiều shards; dùng exact global set hoặc mergeable sketch có error policy |
| **Median/percentile** | Không lấy trung bình partial medians; merge raw distribution/sketch hợp lệ |
| **Variance** | Dùng count, mean, M2 merge đúng hoặc SUM/SUMSQ với cân nhắc số học |
| **Top-K** | Local top-K có thể bỏ ứng viên toàn cục; dùng thuật toán có bảo đảm |
| **JOIN cardinality** | Replication có thể nhân matches; kiểm uniqueness và fanout |
| **Ordered state machine** | Không luôn commutative; phải bảo toàn sequence hoặc dùng thiết kế state hợp lệ |

DQ numerator/denominator theo event **không được đổi sang mẫu số partial groups**. Nếu HOT chia 4, không được đếm thành 4 customers khác nhau.

### 5.6. Trường hợp salting không phải đáp án

- **Small dimension join:** broadcast chỉ khi dimension nhỏ, versioned và unique trên join key; kiểm fanout.
- **Large window:** incremental computation, state store, bounded checkpoint; time buckets chỉ khi giữ window semantics.
- **Exact distinct:** keyed state/external sort hoặc global exact union, không cộng local distinct.
- **Quantiles:** mergeable sketches có bound hoặc exact aggregation; không “gộp” median bằng trung bình.
- **Hot source partition:** xử lý producer/consumer routing trước downstream shuffle.
- **Per-event cost quá lớn:** cache lookup, indexing, bounded concurrency, batch I/O và spill-to-disk khi cần; filter sớm chỉ khi không làm mất bằng chứng DQ.

### 5.7. Chi phí mới do repartition tạo ra

Việc chia hot key có thể tăng:
- **Shuffle/network bytes** và số partial states.
- **Serializer/deserializer CPU**, metadata overhead và checkpoint state.
- **Final aggregation** tập trung lại theo customer_id HOT.
- **Operational complexity**: salt versions, run lineage, state migration, duplicate detection.

Khi HOT state rất nhỏ (chỉ SUM/COUNT), final stage chỉ nhận 4 partials, hợp lý. Khi final stage vẫn phải giữ toàn bộ raw events cho một median exact hoặc ordered reconstruction, **nút thắt có thể quay lại ở bước final**. Tối ưu phải đo cả hai stages, không chỉ task stage đầu.


## 6. PostgreSQL: dựng fixture và đo skew

Các đoạn SQL chạy trong **PostgreSQL**, dùng bảng/view TEMP trong **cùng một session**. Đây là dữ liệu tổng hợp dùng để thực hành, không chạy trên production. Chạy từ mục 6.1 theo thứ tự; các mục sau tái sử dụng bảng/view đã tạo.

### 6.1. Manifest và nguồn dữ liệu có 100 events

~~~sql
CREATE TEMP TABLE dq_skew_manifest (
    batch_id text PRIMARY KEY,
    source_snapshot_id text NOT NULL,
    expected_event_count integer NOT NULL,
    source_final boolean NOT NULL,
    evaluation_as_of timestamptz NOT NULL
);

INSERT INTO dq_skew_manifest VALUES (
    'SKEW-FIXTURE-20261120',
    'SOURCE-v1',
    100,
    true,
    '2026-11-20 12:10:00+00'
);

CREATE TEMP TABLE dq_skew_expected_ids (
    batch_id text NOT NULL,
    event_id text NOT NULL,
    PRIMARY KEY(batch_id,event_id)
);

-- Manifest được khai báo độc lập với bảng events quan sát.
INSERT INTO dq_skew_expected_ids (batch_id,event_id)
SELECT
    'SKEW-FIXTURE-20261120',
    'E' || lpad(n::text,3,'0')
FROM generate_series(1,100) AS n;

CREATE TEMP TABLE dq_skew_raw_events (
    event_id text PRIMARY KEY,
    event_num integer NOT NULL UNIQUE,
    source_partition integer NOT NULL
        CHECK (source_partition BETWEEN 0 AND 3),
    customer_id text NOT NULL,
    amount_usd numeric(12,2) NOT NULL,
    event_at timestamptz NOT NULL,
    received_at timestamptz NOT NULL,
    source_snapshot_id text NOT NULL
);

INSERT INTO dq_skew_raw_events (
    event_id,event_num,source_partition,customer_id,
    amount_usd,event_at,received_at,source_snapshot_id
)
SELECT
    'E' || lpad(n::text,3,'0') AS event_id,
    n AS event_num,
    CASE
        WHEN n <= 70 THEN 0
        WHEN n <= 80 THEN 1
        WHEN n <= 90 THEN 2
        ELSE 3
    END AS source_partition,
    CASE
        WHEN n <= 60 THEN 'HOT'
        ELSE 'C' || lpad((n-60)::text,3,'0')
    END AS customer_id,
    (CASE WHEN n = 59 THEN -5.00 ELSE 10.00 END)
        ::numeric(12,2) AS amount_usd,
    timestamptz '2026-11-20 10:00:00+00'
        + n * interval '1 second' AS event_at,
    timestamptz '2026-11-20 10:00:00+00'
        + n * interval '1 second'
        + (CASE WHEN n = 85 THEN 600 ELSE 60 END)
            * interval '1 second' AS received_at,
    'SOURCE-v1'
FROM generate_series(1,100) AS n;
~~~

Trong fixture, **expected IDs** được tạo bằng một câu lệnh riêng từ **dải kiểm thử đã định nghĩa**, không đọc từ actual rows; production phải lấy manifest **thực sự độc lập** từ source of truth/outbox/producer. Nếu bảng raw thiếu E085, không được sinh expected IDs mới từ raw còn lại để mẫu số tự giảm.

**E059 amount=-5** và **E085 latency=600s** được cố ý giữ trong raw. Không sửa dữ liệu gốc hoặc loại chúng khỏi GROUP BY để làm kết quả kiểm “đẹp”.

### 6.2. Kiểm completeness trước khi so phân phối tải

~~~sql
SELECT
    m.expected_event_count,
    (SELECT count(*) FROM dq_skew_expected_ids)
        AS manifest_id_count,
    (SELECT count(*) FROM dq_skew_raw_events)
        AS actual_rows,
    (SELECT count(DISTINCT event_id)
     FROM dq_skew_raw_events) AS actual_unique_ids,
    (SELECT count(*)
     FROM dq_skew_expected_ids AS x
     WHERE NOT EXISTS (
         SELECT 1
         FROM dq_skew_raw_events AS a
         WHERE a.event_id = x.event_id
     )) AS missing_expected_ids,
    (SELECT count(*)
     FROM dq_skew_raw_events AS a
     WHERE NOT EXISTS (
         SELECT 1
         FROM dq_skew_expected_ids AS x
         WHERE x.event_id = a.event_id
     )) AS unexpected_ids,
    m.source_final
FROM dq_skew_manifest AS m;
~~~

Kỳ vọng **expected=100, manifest=100, actual=100, unique=100, missing=0, unexpected=0, source_final=true**. Nếu source chưa FINAL, missing chưa vượt cutoff phải được giữ **UNKNOWN/PENDING**, không chuyển thành quality FAIL hoặc PASS một cách võ đoán.

### 6.3. Phân bố nguồn theo partition và diagnostic amount

~~~sql
CREATE TEMP VIEW dq_skew_partition_profile AS
SELECT
    source_partition,
    count(*)::integer AS row_count,
    count(DISTINCT customer_id)::integer
        AS distinct_customers,
    sum(amount_usd) AS amount_sum
FROM dq_skew_raw_events
GROUP BY source_partition;
~~~

~~~sql
SELECT *
FROM dq_skew_partition_profile
ORDER BY source_partition;
~~~

Kỳ vọng:

~~~text
partition rows distinct_customers amount_sum
0           70          11             685.00
1           10          10             100.00
2           10          10             100.00
3           10          10             100.00
~~~

P0 có **11 distinct customers** (HOT + C001…C010), nhưng 70 events. Đây là lý do không thể dùng distinct customer count để ước lượng workload nếu phép xử lý diễn ra **trên từng event**.

### 6.4. Profile skew index và hệ số biến thiên

~~~sql
SELECT
    sum(row_count)::integer AS total_rows,
    avg(row_count) AS avg_rows,
    max(row_count) AS max_rows,
    min(row_count) AS min_rows,
    round(
        max(row_count)::numeric
        / nullif(avg(row_count),0), 4
    ) AS max_to_mean,
    round(
        stddev_pop(row_count)::numeric
        / nullif(avg(row_count),0), 4
    ) AS coefficient_of_variation
FROM dq_skew_partition_profile;
~~~

Kỳ vọng:

~~~text
total_rows=100
avg_rows=25
max_rows=70
min_rows=10
max_to_mean=2.8000
coefficient_of_variation=1.0392
~~~

**Lưu ý:** PostgreSQL không tạo hàng cho partition không có record khi chỉ GROUP BY trên raw. Trong production phải LEFT JOIN với **inventory toàn bộ expected source partitions** để cả partition có count=0 xuất hiện; nếu không, avg/skew ratio có thể sai.

### 6.5. Phát hiện heavy hitter theo business key

~~~sql
SELECT
    customer_id,
    count(*) AS event_count,
    sum(amount_usd) AS amount_sum,
    round(
        count(*)::numeric
        / nullif(
            (SELECT count(*) FROM dq_skew_raw_events),0
        ),4
    ) AS share_of_events
FROM dq_skew_raw_events
GROUP BY customer_id
ORDER BY event_count DESC, customer_id
LIMIT 10;
~~~

HOT phải đứng đầu với **event_count=60, amount_sum=585.00, share=0.6000**. Các cold customers đứng sau, mỗi group **1/100=1%**.

~~~sql
SELECT
    count(DISTINCT customer_id)
        AS distinct_customers,
    count(*) FILTER (
        WHERE customer_id='HOT'
    ) AS hot_event_rows
FROM dq_skew_raw_events;
~~~

Kỳ vọng **41 customers** và **60 HOT events**. Top-K chỉ giúp phát hiện nhóm nóng; muốn quyết định salting, cần đo **thời gian/bytes/state size thực** của nhóm đó.

### 6.6. Rule-level DQ trước tối ưu

~~~sql
CREATE TEMP VIEW dq_skew_raw_rule_facts AS
SELECT
    event_id,
    customer_id,
    amount_usd,
    (customer_id IS NOT NULL
      AND btrim(customer_id) <> '')
       AS customer_present,
    amount_usd > 0 AS amount_positive,
    (
        extract(epoch FROM received_at-event_at)
            BETWEEN 0 AND 300
    ) AS on_time
FROM dq_skew_raw_events;
~~~

~~~sql
SELECT
    count(*) AS eligible_events,
    count(*) FILTER (WHERE customer_present)
        AS customer_present_count,
    count(*) FILTER (WHERE amount_positive)
        AS amount_positive_count,
    count(*) FILTER (WHERE on_time)
        AS on_time_count,
    count(DISTINCT event_id)
        AS unique_event_count,
    array_agg(event_id ORDER BY event_id)
        FILTER (WHERE NOT amount_positive)
        AS invalid_amount_ids,
    array_agg(event_id ORDER BY event_id)
        FILTER (WHERE NOT on_time)
        AS late_event_ids
FROM dq_skew_raw_rule_facts;
~~~

Kỳ vọng:

~~~text
eligible_events        100
customer_present       100
amount_positive         99
on_time                 99
unique_event_count     100
invalid_amount_ids    {E059}
late_event_ids         {E085}
~~~

E059 và E085 **cần được giữ sau salting**. Việc một shard chậm không cho phép tạm loại các rows khỏi eligible denominator; nếu không đủ evidence đến cutoff thì ghi **PARTIAL/UNKNOWN**.

### 6.7. Unsalted business-key oracle

~~~sql
CREATE TEMP VIEW dq_skew_unsalted_groups AS
SELECT
    customer_id,
    count(*)::bigint AS event_count,
    sum(amount_usd) AS amount_sum,
    count(*) FILTER (
        WHERE amount_usd <= 0
    )::bigint AS nonpositive_count,
    count(*) FILTER (
        WHERE NOT (
            extract(epoch FROM received_at-event_at)
                BETWEEN 0 AND 300
        )
    )::bigint AS late_count
FROM dq_skew_raw_events
GROUP BY customer_id;
~~~

~~~sql
SELECT * FROM dq_skew_unsalted_groups
WHERE customer_id='HOT';
~~~

Kỳ vọng **HOT event_count=60, amount_sum=585.00, nonpositive_count=1, late_count=0**. Đây là **oracle thống kê trực tiếp từ raw fixture** cho mục đích so sánh phép tối ưu, không phải ground truth về accuracy nghiệp vụ của số tiền âm.

### 6.8. Đại lượng tổng để kiểm reconciliation

~~~sql
SELECT
    sum(event_count) AS total_events,
    sum(amount_sum) AS total_amount,
    sum(nonpositive_count) AS invalid_amount_events,
    sum(late_count) AS late_events,
    count(*) AS business_groups
FROM dq_skew_unsalted_groups;
~~~

Kỳ vọng **100 events, 985.00 USD diagnostic, 1 invalid amount, 1 late event và 41 customer groups**. Một số tiền tổng đúng **không đủ chứng minh group-by đúng**; cần so **mỗi business key**, và các affected IDs riêng để phát hiện phép đổi nhóm sai.


## 7. PostgreSQL: deterministic salting và two-stage aggregate

### 7.1. Chia việc downstream bằng stable event ID

Trong fixture, numeric suffix của E001…E100 được định nghĩa rõ. Mỗi event dùng **work_shard = (event_num−1) modulo 4**. Production thường dùng stable hash của identity đã canonicalize; ví dụ này tránh sự phụ thuộc vào hash implementation/version.

~~~sql
CREATE TEMP VIEW dq_skew_salted_events AS
SELECT
    event_id,
    event_num,
    source_partition,
    customer_id,
    amount_usd,
    event_at,
    received_at,
    source_snapshot_id,
    ((event_num - 1) % 4)::integer AS work_shard
FROM dq_skew_raw_events;
~~~

**work_shard không ghi đè source_partition**. Hai cột riêng giúp tiếp tục nhận diện upstream P0 bị lệch ngay cả khi downstream chia đều.

### 7.2. Đo tải và diagnostic sum ở work shards

~~~sql
SELECT
    work_shard,
    count(*) AS total_rows,
    count(*) FILTER (
        WHERE customer_id='HOT'
    ) AS hot_rows,
    count(*) FILTER (
        WHERE customer_id<>'HOT'
    ) AS cold_rows,
    sum(amount_usd) AS diagnostic_amount
FROM dq_skew_salted_events
GROUP BY work_shard
ORDER BY work_shard;
~~~

Kỳ vọng:

~~~text
work_shard  total_rows  hot_rows  cold_rows  amount
0               25         15         10     250.00
1               25         15         10     250.00
2               25         15         10     235.00
3               25         15         10     250.00
~~~

E059 thuộc shard **(59−1)%4=2**, nên shard 2 có diagnostic amount ít hơn **15 USD** so với ba shard còn lại. Tổng amount vẫn **985.00**. Partition workload đã có count cân bằng (max/mean=1) nhưng **không có nghĩa CPU/latency cân bằng** nếu per-event cost khác nhau.

### 7.3. Partial aggregation theo (customer_id,work_shard)

~~~sql
CREATE TEMP VIEW dq_skew_partial_groups AS
SELECT
    customer_id,
    work_shard,
    count(*)::bigint AS event_count,
    sum(amount_usd) AS amount_sum,
    count(*) FILTER (
        WHERE amount_usd <= 0
    )::bigint AS nonpositive_count,
    count(*) FILTER (
        WHERE NOT (
            extract(epoch FROM received_at-event_at)
                BETWEEN 0 AND 300
        )
    )::bigint AS late_count
FROM dq_skew_salted_events
GROUP BY customer_id,work_shard;
~~~

~~~sql
SELECT *
FROM dq_skew_partial_groups
WHERE customer_id='HOT'
ORDER BY work_shard;
~~~

HOT có đúng **4 partial groups**, mỗi partial 15 events. Vì E059 thuộc shard 2, bốn HOT partial sums là **150, 150, 135, 150 USD**; tổng 585 USD. Toàn fixture có **44 partial groups**: HOT tạo 4, 40 cold keys mỗi key một nhóm.

Nếu code thêm salt vào customer_id rồi publish HOT#0…HOT#3 như bốn customers khác nhau thì **sai business grain**.

### 7.4. Final aggregation về business grain

~~~sql
CREATE TEMP VIEW dq_skew_final_groups AS
SELECT
    customer_id,
    sum(event_count)::bigint AS event_count,
    sum(amount_sum) AS amount_sum,
    sum(nonpositive_count)::bigint AS nonpositive_count,
    sum(late_count)::bigint AS late_count
FROM dq_skew_partial_groups
GROUP BY customer_id;
~~~

~~~sql
SELECT *
FROM dq_skew_final_groups
WHERE customer_id='HOT';
~~~

Kỳ vọng **HOT count=60, sum=585.00, nonpositive_count=1, late_count=0**. Các cold customers có count=1, amount=10, ngoại trừ C025 ứng với E085 có **late_count=1**.

### 7.5. So từng business key với unsalted oracle

~~~sql
CREATE TEMP VIEW dq_skew_group_mismatches AS
SELECT
    coalesce(a.customer_id,b.customer_id)
        AS customer_id,
    a.event_count AS raw_count,
    b.event_count AS salted_count,
    a.amount_sum AS raw_sum,
    b.amount_sum AS salted_sum,
    a.nonpositive_count AS raw_invalid,
    b.nonpositive_count AS salted_invalid,
    a.late_count AS raw_late,
    b.late_count AS salted_late
FROM dq_skew_unsalted_groups AS a
FULL JOIN dq_skew_final_groups AS b
  ON b.customer_id=a.customer_id
WHERE a.customer_id IS NULL
   OR b.customer_id IS NULL
   OR a.event_count IS DISTINCT FROM b.event_count
   OR a.amount_sum IS DISTINCT FROM b.amount_sum
   OR a.nonpositive_count
        IS DISTINCT FROM b.nonpositive_count
   OR a.late_count IS DISTINCT FROM b.late_count;
~~~

~~~sql
SELECT * FROM dq_skew_group_mismatches
ORDER BY customer_id;
~~~

Kỳ vọng **0 rows**. **FULL JOIN và IS DISTINCT FROM** phát hiện mất group, thêm group, đổi count/amount hoặc mất violation counters. Chỉ so tổng amount toàn batch sẽ không phát hiện việc chuyển tiền giữa hai customers.


### 7.6. So per-event rule facts và affected IDs sau salt

~~~sql
CREATE TEMP VIEW dq_skew_salted_rule_facts AS
SELECT
    event_id,
    customer_id,
    amount_usd,
    (
        customer_id IS NOT NULL
        AND btrim(customer_id) <> ''
    ) AS customer_present,
    amount_usd > 0 AS amount_positive,
    (
        extract(epoch FROM received_at-event_at)
            BETWEEN 0 AND 300
    ) AS on_time
FROM dq_skew_salted_events;
~~~

~~~sql
SELECT
    count(*) AS eligible_events,
    count(DISTINCT event_id) AS unique_event_ids,
    count(*) FILTER (WHERE amount_positive)
        AS positive_amount_events,
    count(*) FILTER (WHERE on_time)
        AS on_time_events,
    array_agg(event_id ORDER BY event_id)
        FILTER (WHERE NOT amount_positive)
        AS invalid_amount_ids,
    array_agg(event_id ORDER BY event_id)
        FILTER (WHERE NOT on_time)
        AS late_event_ids
FROM dq_skew_salted_rule_facts;
~~~

Kỳ vọng **100 eligible, 100 unique, 99 amount-positive, 99 on-time, invalid {E059}, late {E085}**, giống raw facts.

So per-event qua full join:

~~~sql
SELECT
    coalesce(a.event_id,b.event_id) AS event_id,
    a.amount_positive AS before_positive,
    b.amount_positive AS after_positive,
    a.on_time AS before_on_time,
    b.on_time AS after_on_time
FROM dq_skew_raw_rule_facts AS a
FULL JOIN dq_skew_salted_rule_facts AS b
  ON b.event_id=a.event_id
WHERE a.event_id IS NULL
   OR b.event_id IS NULL
   OR a.customer_present
        IS DISTINCT FROM b.customer_present
   OR a.amount_positive
        IS DISTINCT FROM b.amount_positive
   OR a.on_time IS DISTINCT FROM b.on_time
   OR a.customer_id IS DISTINCT FROM b.customer_id
   OR a.amount_usd IS DISTINCT FROM b.amount_usd;
~~~

Kỳ vọng **0 rows**. Việc giữ per-event violation IDs là một bảo đảm mạnh hơn chỉ giữ fail count: nếu E059 bị thay bằng một record khác cũng lỗi, count vẫn 1 nhưng **affected population đã thay đổi**.

### 7.7. Release gate tách performance và correctness

~~~sql
CREATE TEMP VIEW dq_skew_release_gate AS
WITH inventory AS (
    SELECT
        (SELECT count(*)
         FROM dq_skew_expected_ids) AS expected_ids,
        (SELECT count(*)
         FROM dq_skew_raw_events) AS raw_rows,
        (SELECT count(*)
         FROM dq_skew_salted_events) AS salted_rows,
        (SELECT count(DISTINCT event_id)
         FROM dq_skew_salted_events) AS distinct_salted_ids,
        (SELECT count(*)
         FROM dq_skew_group_mismatches)
            AS grouped_mismatches,
        (SELECT count(*)
         FROM dq_skew_expected_ids AS e
         WHERE NOT EXISTS (
             SELECT 1
             FROM dq_skew_salted_events AS s
             WHERE s.event_id=e.event_id
         )) AS missing_salted_ids,
        (SELECT count(*)
         FROM dq_skew_salted_events AS s
         WHERE NOT EXISTS (
             SELECT 1
             FROM dq_skew_expected_ids AS e
             WHERE e.event_id=s.event_id
         )) AS unexpected_salted_ids,
        (SELECT count(*)
         FROM dq_skew_salted_rule_facts
         WHERE NOT amount_positive) AS bad_amount_count,
        (SELECT count(*)
         FROM dq_skew_salted_rule_facts
         WHERE NOT on_time) AS late_count
)
SELECT
    m.batch_id,
    m.source_snapshot_id,
    m.source_final,
    m.expected_event_count,
    i.*,
    CASE
        WHEN NOT m.source_final
            THEN 'HOLD_SOURCE_NOT_FINAL'
        WHEN i.expected_ids <> m.expected_event_count
          OR i.raw_rows <> m.expected_event_count
          OR i.salted_rows <> m.expected_event_count
          OR i.distinct_salted_ids <> m.expected_event_count
          OR i.missing_salted_ids > 0
          OR i.unexpected_salted_ids > 0
            THEN 'BLOCKED_INCOMPLETE_OR_DUPLICATE'
        WHEN i.grouped_mismatches > 0
            THEN 'BLOCKED_RECONCILIATION'
        WHEN i.bad_amount_count > 0
          OR i.late_count > 0
            THEN 'BLOCKED_DQ'
        ELSE 'PASS_RELEASE'
    END AS release_state
FROM dq_skew_manifest AS m
CROSS JOIN inventory AS i;
~~~

~~~sql
SELECT * FROM dq_skew_release_gate;
~~~

Kỳ vọng **raw_rows=100, salted_rows=100, missing=0, grouped_mismatches=0, bad_amount_count=1, late_count=1, release_state=BLOCKED_DQ**. Tải cân bằng không khiến E059/E085 hợp lệ. Production có exception policy thì lưu **quyết định/phê duyệt riêng**, không chỉnh rule facts từ FAIL thành PASS.

### 7.8. Golden oracle độc lập cho workload

~~~sql
CREATE TEMP TABLE dq_skew_expected_workload (
    work_shard integer PRIMARY KEY,
    expected_rows integer NOT NULL,
    expected_hot_rows integer NOT NULL,
    expected_amount numeric(12,2) NOT NULL
);

INSERT INTO dq_skew_expected_workload VALUES
(0,25,15,250.00),
(1,25,15,250.00),
(2,25,15,235.00),
(3,25,15,250.00);

WITH actual AS (
    SELECT
        work_shard,
        count(*)::integer AS rows_seen,
        count(*) FILTER (
            WHERE customer_id='HOT'
        )::integer AS hot_seen,
        sum(amount_usd) AS amount_seen
    FROM dq_skew_salted_events
    GROUP BY work_shard
)
SELECT
    coalesce(e.work_shard,a.work_shard)
        AS work_shard,
    e.expected_rows, a.rows_seen,
    e.expected_hot_rows, a.hot_seen,
    e.expected_amount, a.amount_seen
FROM dq_skew_expected_workload AS e
FULL JOIN actual AS a
  ON a.work_shard=e.work_shard
WHERE e.work_shard IS NULL
   OR a.work_shard IS NULL
   OR e.expected_rows IS DISTINCT FROM a.rows_seen
   OR e.expected_hot_rows IS DISTINCT FROM a.hot_seen
   OR e.expected_amount IS DISTINCT FROM a.amount_seen;
~~~

Kỳ vọng **0 mismatch rows**. Golden values được viết từ hợp đồng fixture **trước khi gọi query actual**, không sinh oracle từ chính output. E059 phải nằm ở shard 2 theo modulo, nếu chuyển sang shard 3 thì oracle lập tức báo lệch amount/route.

### 7.9. Golden oracle cho business group và DQ outcomes

~~~sql
CREATE TEMP TABLE dq_skew_golden_summary (
    label text PRIMARY KEY,
    expected_value text NOT NULL
);

INSERT INTO dq_skew_golden_summary VALUES
('events','100'),
('customers','41'),
('hot_events','60'),
('amount_sum','985.00'),
('hot_amount','585.00'),
('invalid_amount_id','E059'),
('late_id','E085'),
('partial_group_count','44'),
('final_group_count','41'),
('release_state','BLOCKED_DQ');
~~~

Một query tập hợp actual dưới dạng text theo format đã định:

~~~sql
CREATE TEMP VIEW dq_skew_actual_summary AS
SELECT 'events'::text AS label,
       count(*)::text AS actual_value
FROM dq_skew_salted_events
UNION ALL
SELECT 'customers',
       count(DISTINCT customer_id)::text
FROM dq_skew_salted_events
UNION ALL
SELECT 'hot_events',
       count(*)::text
FROM dq_skew_salted_events
WHERE customer_id='HOT'
UNION ALL
SELECT 'amount_sum',
       sum(amount_usd)::numeric(12,2)::text
FROM dq_skew_salted_events
UNION ALL
SELECT 'hot_amount',
       sum(amount_usd)::numeric(12,2)::text
FROM dq_skew_salted_events
WHERE customer_id='HOT'
UNION ALL
SELECT 'invalid_amount_id',
       min(event_id)::text
FROM dq_skew_salted_events
WHERE amount_usd <= 0
UNION ALL
SELECT 'late_id',
       min(event_id)::text
FROM dq_skew_salted_events
WHERE NOT (
    extract(epoch FROM received_at-event_at)
        BETWEEN 0 AND 300
)
UNION ALL
SELECT 'partial_group_count',
       count(*)::text
FROM dq_skew_partial_groups
UNION ALL
SELECT 'final_group_count',
       count(*)::text
FROM dq_skew_final_groups
UNION ALL
SELECT 'release_state',
       release_state
FROM dq_skew_release_gate;
~~~

~~~sql
SELECT
    coalesce(e.label,a.label) AS metric,
    e.expected_value,
    a.actual_value
FROM dq_skew_golden_summary AS e
FULL JOIN dq_skew_actual_summary AS a
  ON a.label=e.label
WHERE e.expected_value
      IS DISTINCT FROM a.actual_value;
~~~

Kỳ vọng **0 rows**. **Lưu ý:** MIN(event_id) chỉ là fixture shorthand vì đã xác nhận một ID lỗi mỗi rule. Với dữ liệu thực có nhiều violations, phải dùng **toàn bộ sorted affected-ID set hoặc canonical digest/anti-join**, không chỉ MIN; có thể giữ count và ID set cả hai.

### 7.10. Assert sample đơn giản trên cùng session

~~~sql
DO $$
BEGIN
    IF (SELECT count(*) FROM dq_skew_group_mismatches) <> 0
    THEN
        RAISE EXCEPTION
          'Salted and unsalted customer groups mismatch';
    END IF;

    IF (SELECT count(*) FROM dq_skew_expected_ids) <> 100
    THEN
        RAISE EXCEPTION 'Manifest expected 100 IDs';
    END IF;

    IF (SELECT count(*) FROM dq_skew_partial_groups) <> 44
       OR (SELECT count(*) FROM dq_skew_final_groups) <> 41
    THEN
        RAISE EXCEPTION 'Partial/final group inventory changed';
    END IF;

    IF (SELECT release_state
        FROM dq_skew_release_gate) <> 'BLOCKED_DQ'
    THEN
        RAISE EXCEPTION 'DQ release gate changed unexpectedly';
    END IF;
END $$;
~~~

Đây là **bài học về regression oracle**, không được dùng trong production như policy cố định luôn BLOCKED_DQ. Khi fixture đã sửa các lỗi nguồn, phải tạo **expected fixtures mới được phê duyệt**, không vô hiệu hóa gate.

### 7.11. Mutation A — mất E085 để workload giảm

~~~sql
BEGIN;

DELETE FROM dq_skew_raw_events
WHERE event_id='E085';

SELECT
    missing_salted_ids,
    salted_rows,
    late_count,
    release_state
FROM dq_skew_release_gate;

ROLLBACK;
~~~

Trong transaction: **missing_salted_ids=1, salted_rows=99, late_count=0, release_state=BLOCKED_INCOMPLETE_OR_DUPLICATE**. Đây là anti-pattern điển hình: **late failure có vẻ biến mất vì record bị mất**, chứ không phải dữ liệu tốt hơn. Sau rollback, E085 và baseline phục hồi.

### 7.12. Mutation B — giữ đủ events nhưng sửa amount E059

~~~sql
BEGIN;

UPDATE dq_skew_raw_events
SET amount_usd=10.00
WHERE event_id='E059';

SELECT
    bad_amount_count,
    release_state
FROM dq_skew_release_gate;

SELECT * FROM dq_skew_group_mismatches;

ROLLBACK;
~~~

Trong transaction, amount rule thành PASS và release_state có thể còn **BLOCKED_DQ do E085 late**. Unsalted và salted views đều đọc input đã mutate nên **group_mismatches vẫn 0**; tuy nhiên golden workload/summary **phải báo không khớp** (shard 2 amount từ 235→250, total 985→1000). Đây là lý do cần **golden fixture độc lập**, không chỉ kiểm “hai cách tính trên cùng input luôn bằng nhau”.

### 7.13. Mutation C — duplicate delivery không phải duplicate business event

Bảng raw fixture có PRIMARY KEY(event_id) nên không cho chèn duplicate. Để thử duplicate **delivery attempts**, dùng bảng riêng mà không thay raw canonical:

~~~sql
BEGIN;

CREATE TEMP TABLE dq_skew_delivery_attempts AS
SELECT
    event_id,
    source_partition,
    amount_usd
FROM dq_skew_raw_events;

INSERT INTO dq_skew_delivery_attempts
SELECT
    event_id,
    source_partition,
    amount_usd
FROM dq_skew_raw_events
WHERE event_id='E010';

SELECT
    count(*) AS delivery_attempts,
    count(DISTINCT event_id) AS logical_event_ids,
    count(*)-count(DISTINCT event_id)
        AS extra_delivery_attempts
FROM dq_skew_delivery_attempts;

ROLLBACK;
~~~

Kỳ vọng **101 attempts, 100 logical IDs, 1 extra attempt**. Nếu một consumer phát hành 101 business effects từ 100 logical events, có lỗi **idempotency/uniqueness**. Cần lưu raw attempts và durable inbox ledger, không xóa attempt lặp để làm đẹp metrics.

### 7.14. Giới hạn của PostgreSQL fixture

- SQL tạo bảng TEMP, không mô phỏng scheduler, Kafka, Spark, Flink hoặc thực sự chạy nhiều workers.
- Work-shard counts 25/25/25/25 là **phân bố dữ liệu dự kiến**, không phải benchmark wall-clock/CPU thực.
- PostgreSQL optimizer có thể chọn plan khác với engine streaming; trước khi so hiệu năng thật cần **EXPLAIN (ANALYZE, BUFFERS)** trên dữ liệu không nhạy cảm và production-like size, đo memory/spill.
- Tính sum/merge chính xác với numeric(12,2) cho fixture; production phải quản lý currency, precision, overflow, rounding và money unit.
- Source P0 vẫn có 70 events sau routing vì source_partition không được thay đổi.
- Stable event ID suffix là quy ước fixture, không phải thuật toán hash tổng quát cho key/string ID.
- Phép đo lượng sai âm/timeliness ở ví dụ là **rule-level facts**; với window semantics phức tạp cần thêm event-time/window identity trong partial key và final grouping.


## 8. Java 17: chia hot group, hợp nhất chính xác và tự kiểm bất biến

Chương trình Java 17 sau đây dùng **record, BigDecimal, Instant, Duration, Map/Set** và các assertions tự viết. Đây là fixture kiểm **kết quả tính toán**, không phải benchmark distributed scheduler. Code giữ cả **source_partition** (bằng chứng physical ingestion) và **workShard** (điều phối downstream); không sửa raw event khi chuyển shard.

### 8.1. Chương trình tự chứa

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;

public final class SkewQualityInspector {
    record Event(
        String eventId,
        int eventNum,
        int sourcePartition,
        String customerId,
        BigDecimal amountUsd,
        Instant eventAt,
        Instant receivedAt
    ) {}

    record PartialKey(
        String customerId,
        int workShard
    ) {}

    record Summary(
        long eventCount,
        BigDecimal amountSum,
        long nonpositiveCount,
        long lateCount
    ) {
        Summary merge(Summary other) {
            return new Summary(
                eventCount + other.eventCount,
                amountSum.add(other.amountSum),
                nonpositiveCount + other.nonpositiveCount,
                lateCount + other.lateCount);
        }
    }

    static final String BATCH_ID =
        "SKEW-FIXTURE-20261120";
    static final Instant BASE =
        Instant.parse("2026-11-20T10:00:00Z");
    static final int WORK_SHARD_COUNT = 4;

    static void check(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    static void checkMoney(
            BigDecimal amount,
            String expected,
            String label) {
        check(
            amount.compareTo(new BigDecimal(expected)) == 0,
            label + " actual=" + amount
                + " expected=" + expected);
    }

    static Event event(int n) {
        check(n >= 1 && n <= 100, "Event number range");
        String id = "E" + String.format(
            Locale.ROOT, "%03d", n);
        String customerId = n <= 60
            ? "HOT"
            : "C" + String.format(
                Locale.ROOT, "%03d", n - 60);

        int partition = n <= 70 ? 0
            : n <= 80 ? 1
            : n <= 90 ? 2 : 3;

        BigDecimal amount = new BigDecimal(
            n == 59 ? "-5.00" : "10.00");

        Instant eventAt = BASE.plusSeconds(n);
        Instant receivedAt = eventAt.plusSeconds(
            n == 85 ? 600 : 60);

        return new Event(
            id, n, partition, customerId,
            amount, eventAt, receivedAt);
    }

    static List<Event> buildFixture() {
        List<Event> rows = new ArrayList<>();
        for (int n = 1; n <= 100; n++) {
            rows.add(event(n));
        }
        return List.copyOf(rows);
    }

    static Set<String> expectedIds() {
        // Manifest fixture độc lập với rows thực nhận;
        // không stream source để tạo expected IDs.
        Set<String> ids = new HashSet<>();
        for (int n = 1; n <= 100; n++) {
            ids.add("E" + String.format(
                Locale.ROOT, "%03d", n));
        }
        return Set.copyOf(ids);
    }

    static Summary fromEvent(Event e) {
        Duration lag = Duration.between(
            e.eventAt(), e.receivedAt());
        boolean validLatency = !lag.isNegative()
            && lag.compareTo(
                Duration.ofSeconds(300)) <= 0;

        return new Summary(
            1,
            e.amountUsd(),
            e.amountUsd().signum() <= 0 ? 1 : 0,
            validLatency ? 0 : 1);
    }

    static Summary zero() {
        return new Summary(
            0, BigDecimal.ZERO, 0, 0);
    }

    static Map<String, Summary> unsalted(
            List<Event> events) {
        Map<String, Summary> result = new TreeMap<>();
        for (Event e : events) {
            result.merge(
                e.customerId(),
                fromEvent(e),
                Summary::merge);
        }
        return result;
    }

    static int workShard(Event e) {
        // Stable mapping theo event identity;
        // salt algorithm fixture v1.
        return (e.eventNum() - 1) % WORK_SHARD_COUNT;
    }

    static Map<PartialKey, Summary> partial(
            List<Event> events) {
        Map<PartialKey, Summary> result =
            new HashMap<>();
        for (Event e : events) {
            PartialKey key = new PartialKey(
                e.customerId(), workShard(e));
            result.merge(
                key,fromEvent(e),Summary::merge);
        }
        return result;
    }

    static Map<String, Summary> finalizeGroups(
            Map<PartialKey, Summary> partial) {
        Map<String, Summary> result = new TreeMap<>();
        for (Map.Entry<PartialKey, Summary> entry
                : partial.entrySet()) {
            // Bỏ physical salt: trở về business grain.
            result.merge(
                entry.getKey().customerId(),
                entry.getValue(),
                Summary::merge);
        }
        return result;
    }

    static Summary total(
            Map<String, Summary> grouped) {
        Summary result = zero();
        for (Summary s : grouped.values()) {
            result = result.merge(s);
        }
        return result;
    }

    static Map<Integer, Long> sourceLoads(
            List<Event> events) {
        Map<Integer, Long> result = new TreeMap<>();
        for (Event e : events) {
            result.merge(e.sourcePartition(),1L,Long::sum);
        }
        return result;
    }

    static Map<Integer, Long> workLoads(
            List<Event> events) {
        Map<Integer, Long> result = new TreeMap<>();
        for (Event e : events) {
            result.merge(workShard(e),1L,Long::sum);
        }
        return result;
    }

    static Map<Integer, BigDecimal> workAmounts(
            List<Event> events) {
        Map<Integer, BigDecimal> result = new TreeMap<>();
        for (Event e : events) {
            result.merge(
                workShard(e),
                e.amountUsd(),
                BigDecimal::add);
        }
        return result;
    }

    static Set<String> failingAmountIds(
            List<Event> events) {
        Set<String> ids = new TreeSet<>();
        for (Event e : events) {
            if (e.amountUsd().signum() <= 0) {
                ids.add(e.eventId());
            }
        }
        return ids;
    }

    static Set<String> lateIds(
            List<Event> events) {
        Set<String> ids = new TreeSet<>();
        for (Event e : events) {
            Duration lag = Duration.between(
                e.eventAt(),e.receivedAt());
            if (lag.isNegative()
                    || lag.compareTo(
                        Duration.ofSeconds(300)) > 0) {
                ids.add(e.eventId());
            }
        }
        return ids;
    }

    static void verifyExpectedIds(
            List<Event> events,
            Set<String> expected) {
        Set<String> actual = new HashSet<>();
        for (Event e : events) {
            check(
                actual.add(e.eventId()),
                "Duplicate logical event " + e.eventId());
        }
        check(
            actual.equals(expected),
            "Expected ID coverage mismatch");
    }

    static boolean isUnique(
            List<Event> deliveries) {
        Set<String> ids = new HashSet<>();
        for (Event e : deliveries) {
            if (!ids.add(e.eventId())) {
                return false;
            }
        }
        return true;
    }

    public static void main(String[] args) {
        List<Event> source = buildFixture();
        Set<String> expected = expectedIds();

        verifyExpectedIds(source,expected);
        check(source.size() == 100, "100 source events");

        Map<Integer,Long> originalLoads =
            sourceLoads(source);
        Map<Integer,Long> balancedLoads =
            workLoads(source);

        // Golden workloads độc lập với maps tính được.
        check(
            originalLoads.equals(
                Map.of(0,70L,1,10L,2,10L,3,10L)),
            "Source P0=70, P1..P3=10");

        check(
            balancedLoads.equals(
                Map.of(0,25L,1,25L,2,25L,3,25L)),
            "Four shards must have 25 events");

        Map<Integer,BigDecimal> shardAmounts =
            workAmounts(source);
        checkMoney(
            shardAmounts.get(0),"250.00",
            "Shard 0 amount");
        checkMoney(
            shardAmounts.get(1),"250.00",
            "Shard 1 amount");
        checkMoney(
            shardAmounts.get(2),"235.00",
            "Shard 2 has E059");
        checkMoney(
            shardAmounts.get(3),"250.00",
            "Shard 3 amount");

        Map<String,Summary> baseline =
            unsalted(source);

        Map<PartialKey,Summary> partial =
            partial(source);
        Map<String,Summary> optimized =
            finalizeGroups(partial);

        check(
            partial.size() == 44,
            "4 HOT partials plus 40 cold partials");
        check(
            baseline.size() == 41,
            "41 business customers expected");
        check(
            optimized.size() == 41,
            "Salt removed from final business grain");

        // Summary equality uses BigDecimal values with
        // the same decimal source and merge arithmetic.
        check(
            baseline.equals(optimized),
            "Per-customer raw and salted results differ");

        Summary hot = optimized.get("HOT");
        check(
            hot != null && hot.eventCount() == 60,
            "HOT must still count 60 events");
        checkMoney(
            hot.amountSum(),"585.00",
            "HOT sum must preserve E059");
        check(
            hot.nonpositiveCount() == 1,
            "HOT invalid amount count");
        check(hot.lateCount() == 0,
            "HOT late count");

        for (int shard = 0; shard < 4; shard++) {
            Summary p = partial.get(
                new PartialKey("HOT", shard));
            check(
                p != null && p.eventCount() == 15,
                "HOT workload count for shard " + shard);
        }

        Summary all = total(optimized);
        check(all.eventCount() == 100, "Total events");
        checkMoney(
            all.amountSum(),"985.00",
            "Diagnostic amount sum");
        check(
            all.nonpositiveCount() == 1,
            "Exactly one invalid amount");
        check(
            all.lateCount() == 1,
            "Exactly one late event");

        Set<String> badAmounts =
            failingAmountIds(source);
        Set<String> late =
            lateIds(source);

        check(
            badAmounts.equals(Set.of("E059")),
            "Bad amount affected IDs");
        check(
            late.equals(Set.of("E085")),
            "Late event affected IDs");
        check(
            source.stream()
                .allMatch(e -> e.customerId() != null
                    && !e.customerId().isBlank()),
            "Customer completeness 100 of 100");

        // Redelivery test: cùng logical event phải được
        // dedupe bởi durable business event identity.
        List<Event> attempts = new ArrayList<>(source);
        attempts.add(source.get(9)); // E010 repeated
        check(attempts.size() == 101,
            "101 delivery attempts");
        check(!isUnique(attempts),
            "Raw deliveries contain duplicate E010");

        Set<String> acceptedIds = new HashSet<>();
        int duplicateAttempts = 0;
        for (Event e : attempts) {
            if (!acceptedIds.add(e.eventId())) {
                duplicateAttempts++;
            }
        }
        check(
            acceptedIds.equals(expected)
                && duplicateAttempts == 1,
            "100 accepted IDs and 1 replay attempt");

        // Source quality verdict không thay vì cân bằng tải.
        String releaseState =
            all.nonpositiveCount() > 0
             || all.lateCount() > 0
                ? "BLOCKED_DQ" : "PASS_RELEASE";
        check(
            releaseState.equals("BLOCKED_DQ"),
            "Do not release invalid/late records");

        // Mutation oracle: bỏ E085 làm 99 rows,
        // dù late count giảm 1, manifest phải báo thiếu.
        List<Event> missing = new ArrayList<>(source);
        missing.removeIf(e -> e.eventId().equals("E085"));
        check(missing.size() == 99,
            "Mutation event count");
        check(
            lateIds(missing).isEmpty(),
            "Without E085, late count incorrectly looks clean");
        boolean missingDetected = false;
        try {
            verifyExpectedIds(missing,expected);
        } catch (AssertionError expectedFailure) {
            missingDetected = true;
        }
        check(missingDetected,
            "Manifest must reject skipped E085");

        System.out.println("BATCH=" + BATCH_ID);
        System.out.println(
            "SOURCE_LOADS=P0:70 P1:10 P2:10 P3:10");
        System.out.println(
            "WORK_SHARDS=0:25 1:25 2:25 3:25");
        System.out.println(
            "HOT_GROUP=60_EVENTS AMOUNT=585.00");
        System.out.println(
            "PARTIAL_GROUPS=44 FINAL_GROUPS=41");
        System.out.println(
            "TOTAL=100_EVENTS AMOUNT=985.00");
        System.out.println(
            "AMOUNT_POSITIVE=99/100 FAIL:E059");
        System.out.println(
            "TIMELINESS=99/100 FAIL:E085");
        System.out.println(
            "REDELIVERY=101_ATTEMPTS_100_UNIQUE_IDS");
        System.out.println("RELEASE_STATE=" + releaseState);
        System.out.println(
            "SOURCE_SNAPSHOT=SOURCE-v1");
    }
}
~~~

### 8.2. Kết quả kỳ vọng

~~~text
BATCH=SKEW-FIXTURE-20261120
SOURCE_LOADS=P0:70 P1:10 P2:10 P3:10
WORK_SHARDS=0:25 1:25 2:25 3:25
HOT_GROUP=60_EVENTS AMOUNT=585.00
PARTIAL_GROUPS=44 FINAL_GROUPS=41
TOTAL=100_EVENTS AMOUNT=985.00
AMOUNT_POSITIVE=99/100 FAIL:E059
TIMELINESS=99/100 FAIL:E085
REDELIVERY=101_ATTEMPTS_100_UNIQUE_IDS
RELEASE_STATE=BLOCKED_DQ
SOURCE_SNAPSHOT=SOURCE-v1
~~~

Chương trình thiết kế để **ném AssertionError** khi thay đổi expected inventory, work-shard counts, amount, business-group summaries hoặc affected IDs. **Không gọi đây là kết quả benchmark đã chạy**; muốn xác nhận hiệu năng phải chạy workload đủ lớn và đo tài nguyên thực.

### 8.3. Các điểm kỹ thuật cần hiểu

- **BigDecimal** được khởi tạo từ chuỗi decimal, tránh sai số floating point khi reconcile amount.
- **Instant/Duration** tính latency từ event_at tới received_at, không dùng system processing time.
- **Immutable record** lưu event fields; source partition không bị thay bởi work shard.
- **Summary.merge** bảo toàn COUNT/SUM/violation counts; đây là phép hợp nhất phù hợp cho fixture.
- **Map.equals** so từng group/key và summary, mạnh hơn chỉ so global sum.
- **Expected event set** khai báo từ dải E001…E100 độc lập với rows actual.
- **Stable workShard** theo event identity đảm bảo cùng event tái xuất hiện được route nhất quán.
- **Delivery attempts** khác accepted logical events; retry E010 được nhìn thấy nhưng không nhân business effect.
- **Dữ liệu mất vẫn là lỗi** dù late violation count giảm; mutation E085 chứng minh không thể dùng một metric FAIL riêng để đại diện completeness.

### 8.4. Tránh một lỗi tinh vi khi ghép partial states

Hàm merge của Summary phải **associative** trên các fields cụ thể; với BigDecimal add, count và violation counters, thứ tự merge không đổi ý nghĩa số học trong phạm vi precision đã kiểm. Đối với các thuật toán giữ order, sessionization, MAX_BY timestamp hoặc latest-value-by-sequence, việc gộp tùy thứ tự có thể **sai**. Khi dùng floating-point SUM phân tán, giá trị có thể khác đôi chút do thứ tự cộng; cần tolerance/decimal contract và diễn giải sai số rõ ràng, không dùng exact byte equality cho phép toán xấp xỉ.

### 8.5. Fixture Java không thay distributed engine

Java trên chạy **single-process**, mô phỏng routing và grouping bằng maps. Nó không khởi chạy Spark/Flink/Kafka, không xác minh shuffle throughput, resource isolation, checkpoint hay state backend. Trong production cần thêm load tests, partition assignment observability, source offset/watermark coverage và chaos/retry tests tương thích engine cụ thể.


## 9. Streaming, watermark và state skew

### 9.1. Hot partition làm chậm thời gian có bằng chứng DQ

Trong batch, một worker chậm kéo dài job completion. Trong streaming, nguồn P0 nóng có thể khiến consumer lag, nên những events thuộc P0 được đánh giá muộn hơn và làm **watermark tiến chậm**. Tùy engine, watermark của phép gộp nhiều partitions có thể bị ràng buộc bởi watermark chậm nhất. Do đó **tốc độ có result** khác với **event-time freshness thực**.

Theo dõi riêng:

~~~text
source_partition
latest_source_offset / committed_offset
source_event_watermark / consumer_watermark
max_event_at_seen / last_processed_event_at
consumer_lag_records / lag_seconds
checkpoint_duration_ms / checkpoint_alignment_ms
state_bytes / state_entries / pending_timers
per_rule_evaluation_delay / publication_delay
~~~

**Không gán mọi trường hợp event chưa tới là missing**: nếu source chưa FINAL hoặc chưa vượt allowed lateness/cutoff, nên dùng PENDING/UNKNOWN. Nếu một partition hết dữ liệu thật, engine có thể có cơ chế **idle partition detection** để watermark không bị giữ lại vô hạn. Nhưng đặt idleness timeout quá nhỏ trên partition đang bị nghẽn có thể khiến sự kiện hợp lệ bị phân loại late sai.

### 9.2. Salt và window identity phải đi cùng nhau

Nếu muốn tính số sự kiện của HOT theo cửa sổ 5 phút:

1. Định nghĩa **event_at UTC**, time-window start/end, allowed lateness và timezone contract.
2. Partial key phải chứa **(customer_id, window_start, window_end, salt_bucket)**.
3. Final key phải về **(customer_id, window_start, window_end)**, bỏ salt chứ không bỏ window.
4. Mỗi window phải có **tập event IDs** nhất quán, dedup đúng theo window/business identity.
5. Sau late arrival/retraction, partial/final results có thể phải được **sửa bằng revision**, không ghi đè kết quả FINAL cũ mà không audit.
6. Không đưa vào cùng group những events thuộc nhiều windows chỉ vì cùng customer_id.

Nếu chia theo processing-time buckets thay vì event-time contract, **lag do skew có thể làm cùng một nhóm nghiệp vụ rơi vào bucket khác** khi replay, tạo drift trong số liệu dù source events không đổi.

### 9.3. State TTL và late data

Hot key có thể giữ **state lớn**, và số windows active cùng lúc còn nhân chi phí. Thiết kế cần:
- Watermark/allowed lateness đã được data product phê duyệt.
- State TTL đủ cho duplicates, correction và replay semantics.
- Checkpoint/savepoint đủ retention, có khả năng khôi phục state cùng salt_version.
- Bounded state hoặc incremental summaries; spill-to-disk khi cần.
- Quản lý **late events** bằng reason code, side output/quarantine và replay policy.
- Giữ original event_id, source offset, window và first processing time để truy nguyên.
- Không xóa record làm mất bằng chứng chỉ vì chi phí state vượt ngưỡng.

Nếu TTL quá ngắn, E010 được replay sau expiry có thể được xử lý lại như event mới, tăng uniqueness lỗi hoặc double business effect. Nếu TTL quá dài, state memory có thể tăng vượt ngân sách. **Dedupe retention là quyết định vừa về đúng dữ liệu vừa về chi phí**, không chỉ một tham số performance.

### 9.4. Backpressure làm mất kiểm chứng nếu drop silently

Khi queue quá dài, dùng bounded buffering, autoscaling có kiểm soát, batching hoặc backpressure upstream. Nếu hệ thống bắt đầu **drop events silently** để giữ throughput, metrics có thể trông đẹp trong khi completeness sai. Phải:
- Đếm accepted, rejected, retried, quarantined, dropped-by-policy events.
- Dùng source manifest/offset để đối chiếu expected/observed ID sets.
- Ghi error rate, lag và reasons; alert trước khi quá ngưỡng.
- Không sửa “độ tươi” bằng cách đánh giá trên phần dữ liệu đến trước mà gọi đó là toàn tập.
- Nếu consumer cần partial results, gắn **PROVISIONAL/PARTIAL** và chỉ rõ coverage, watermark và expected missing IDs.

### 9.5. JOIN hot key và lỗi nhân bội

Salting một side rồi join với reference chưa chuẩn hóa có thể sinh fanout. Giả sử HOT có 60 orders và dimension lưu **hai bản HOT active trùng key**. Một LEFT JOIN có thể tạo:

\[
60\times 2 + 40\times 1 = \mathbf{160\ output\ rows}
\]

dù source chỉ có 100 events. Một amount aggregate ở output không còn đại diện 100 events.

Fixture SQL cô lập để quan sát trường hợp này:

~~~sql
CREATE TEMP TABLE dq_skew_demo_dim (
    customer_id text NOT NULL,
    reference_version text NOT NULL
);

INSERT INTO dq_skew_demo_dim VALUES
('HOT','v1a'),
('HOT','v1b');

INSERT INTO dq_skew_demo_dim
SELECT
    'C' || lpad(n::text,3,'0'),
    'v1'
FROM generate_series(1,40) AS n;

SELECT
    count(*) AS joined_rows,
    count(DISTINCT r.event_id) AS distinct_source_events
FROM dq_skew_raw_events AS r
LEFT JOIN dq_skew_demo_dim AS d
  ON d.customer_id=r.customer_id;
~~~

Kỳ vọng **joined_rows=160**, **distinct_source_events=100**. Đây là **ví dụ reference sai cardinality**, không phải phương án join được chấp thuận. Phải lọc đúng effective date/version để dimension có một hàng hợp lệ cho mỗi business key, hoặc xử lý many-to-many theo contract có phê duyệt.

### 9.6. Khắc phục skew join đúng cách

- Kiểm **join cardinality expectation**: 1:1, N:1, N:M; lưu per-key fanout.
- Broadcast **dimension nhỏ, duy nhất, versioned** nếu đủ bộ nhớ và phù hợp engine.
- Nếu dùng skew join/salting, small side có thể cần **replication có kiểm soát theo salt buckets**, nhưng kết quả không được nhân business matches.
- Dùng **preaggregation** để giảm fact rows trước join khi business semantics cho phép.
- Kiểm **null/invalid join keys** và unknown references, không gộp tất cả NULL vào một “hot customer” rồi gọi kết quả là hợp lệ.
- Kiểm số distinct source event IDs, output rows, match counts và amount before/after.
- Với slowly changing dimensions, áp **effective-time lookup** đúng version trước khi tối ưu routing.

### 9.7. Khóa NULL cũng có thể trở thành hot key

Nếu 40% events có customer_id=NULL, GROUP BY customer_id tạo **một NULL group cực lớn**. Không nên phân phối NULL bằng cách bịa customer IDs để giảm skew; phải lưu **CUSTOMER_REQUIRED_MISSING** và giữ group identity cho việc chấm DQ. Có thể tách một error-processing lane có khả năng chia tải theo event ID, sau đó thống kê invalid/null counts toàn cục, nhưng **không chuyển NULL thành một khách hàng hợp lệ**.

## 10. Đánh giá hiệu năng có kiểm soát

### 10.1. Số lượng rows cân bằng chỉ là bước đầu

Sau salting, fixture có count per shard 25/25/25/25. Một thử nghiệm hiệu năng thực cần so cả:

| Metric | Baseline | Salting candidate | Tiêu chí |
|---|---|---|---|
| Source partition counts | 70/10/10/10 | **Không đổi** | Không xuyên tạc raw evidence |
| Downstream work rows | Lệch theo key/partition | 25/25/25/25 trong fixture | Chia được workload |
| Hot partial state size | Một nhóm 60 | Bốn nhóm 15 | Hạn chế state/task hotspot |
| Final groups | 41 | 41 | Không đổi business grain |
| Total logical events | 100 | 100 | Không mất/lặp |
| Per-customer summaries | Oracle | Exact equality | Không đổi phép tổng hợp |
| Invalid amount IDs | E059 | E059 | Bảo toàn violations |
| Late event IDs | E085 | E085 | Bảo toàn timeliness |
| Diagnostic amount | 985.00 | 985.00 | Reconciliation |
| Source ingest lag | Đo thực | Đo thực | Downstream salt không đảm bảo giảm |
| CPU, memory, shuffle, spill | Đo thực | Đo thực | Chi phí phù hợp |
| p50/p95/p99 end-to-end time | Đo thực | Đo thực | SLA được cải thiện có ý nghĩa |

Kỳ vọng toán học ở fixture **không phải số đo CPU thực**. Nêu rõ “giảm tối đa load count trên shard từ 70 xuống 25” khác với tuyên bố “giảm runtime 64,3%”.

### 10.2. Phải đo trên cùng population và phần cứng

So sánh công bằng yêu cầu:
1. Cùng **source snapshot, expected IDs, rule versions, reference snapshot, as-of và cutoff**.
2. Cùng business output schema và cùng exactness/approximation contract.
3. Cùng số workers/CPU/memory hoặc báo rõ phần thay đổi.
4. Tính cả shuffle, network, CPU, spill, checkpoint, serialization và autoscaling overhead.
5. Warmup/steady state được phân biệt; ghi sample count, confidence intervals và long-tail behavior khi thích hợp.
6. Đo cả ingestion P0 trước shuffle, không chỉ aggregation downstream.
7. Tái chạy với **nhiều skew ratios và nhiều hot keys**, không chỉ fixture HOT60%.
8. Chấm DQ correctness trước khi so performance: **ứng viên nhanh nhưng thiếu events là không đạt**.

### 10.3. Capacity model đơn giản

Một ước lượng bounded:

\[
T_{\mathrm{job}}\ \gtrsim\
\max_i
\left(
N_i \times C_i
\right)
+
T_{\mathrm{shuffle}}
+
T_{\mathrm{final}}
+
T_{\mathrm{checkpoint}}
\]

Trong đó \(N_i\) là rows thực tới worker i, \(C_i\) là average cost/event tương ứng. Dấu này là **mô hình trực giác**, không phải cận toán học luôn đúng trong mọi pipeline có overlap stages. Khi stage chạy chồng, thời gian tổng không nhất thiết bằng tổng các thành phần; chỉ một phép đo thực mới xác nhận.

Nếu HOT events có cost gấp 5 lần cold events, ngay cả 25 rows mỗi work shard cũng cần kiểm **số hot per shard** và total weighted cost, chứ không chỉ COUNT(*). Fixture phân bổ mỗi shard 15 HOT+10 cold nên weighted load cũng cân trong tình huống cost HOT như nhau giữa shards.

### 10.4. Khi nào tính skew theo bytes hoặc CPU thay rows?

- Payload size biến thiên mạnh: dùng **sum payload bytes**.
- Lookup/reference complexity khác nhau: dùng **CPU-time/event, query count/event**.
- Stateful group windows lớn: dùng **state bytes, checkpoint bytes, timer count**.
- Data quality rules nặng: dùng **validation duration/rule** và **failed-record processing cost**.
- Streaming backpressure: dùng **lag seconds, receive→validate delay, watermark delay**.
- Sparse partition: lưu các expected empty partitions để denominator đúng.

Một dashboard chỉ có max/avg rows dễ đánh giá sai việc tăng số workers có hiệu quả hay không.

### 10.5. Threshold và alert không nên tùy tiện

Có thể bắt đầu theo dõi **max/mean, CV, hot-key share** và điều tra khi đi kèm **SLA violation, lag tăng, spill/GC, checkpoint chậm**. Nhưng ngưỡng cần căn cứ vào lịch sử và chi phí: một batch 100 rows có skew 2,8 có thể xử lý tức thời, trong khi một batch hàng tỷ rows lệch 1,3 vẫn gây quá tải.

Một alert vận hành phải có:

~~~text
data_product / batch_id / run_id
source_snapshot_id / expected manifest / source_final
skew_metric / numerator / denominator / threshold_version
slow_partition / hot_key (pseudonymous) / window
observed_rows / observed_bytes / CPU / state_bytes / lag
DQ coverage / failed_ids / unknowns / release_gate
optimizer_version / salt_version / worker_count
owner / severity / escalation / evidence_ref
~~~

Không log raw keys chứa thông tin nhạy cảm nếu không cần. Báo **first affected stage**: source partition read, shuffle, partial group, final group hoặc join.

### 10.6. Phương pháp chọn số salt buckets

Với HOT key có \(N_{\text{hot}}\) events và mục tiêu tối đa \(L\) events cho mỗi partial:
\[
K_{\min}
=
\left\lceil
\frac{N_{\text{hot}}}{L}
\right\rceil.
\]

Nếu 60 HOT events và giới hạn 15 HOT events/partial, \(K_{\min}=4\). Nhưng đây là **cận đếm theo event**, không tối ưu toàn hệ thống. Số buckets lớn làm tăng partial groups, shuffle, checkpoint overhead, final merge cost và phức tạp rescale. Chọn K từ **measured resource budget, key distribution, worker slots và merge cost**; khi đổi K, version salt algorithm và di chuyển state/replay có kiểm soát.

### 10.7. Điều kiện dừng một tối ưu không đạt

Dừng/rollback nếu:
- Missing expected IDs hoặc duplicate business effects tăng.
- Amount/customer DQ results lệch unsalted oracle.
- Vi phạm timeliness/accuracy bị che do dropped records.
- Source ingestion P0 vẫn nghẽn mà chi phí shuffle mới tăng đáng kể.
- State migration không bảo đảm compatibility của salt/window version.
- Checkpoint/recovery/late-event processing xấu hơn SLA.
- Có mâu thuẫn giữa performance metrics và correctness evidence.

**Correctness gate có quyền ưu tiên cao hơn performance benefit**. Nếu dữ liệu đã được phát hành sai do optimization, cần incident + correction/replay có lineage, không chỉ quay lại config cũ.


## 11. Anti-patterns: tối ưu nhanh nhưng kết quả DQ sai

### 11.1. Bỏ hot-key group ra khỏi tập đánh giá

Một kỹ sư thấy HOT chiếm 60% và quyết định:

~~~sql
-- SAI: vô tình loại 60% eligible events,
-- đồng thời giấu E059 vi phạm amount.
SELECT count(*)
FROM dq_skew_raw_events
WHERE customer_id <> 'HOT';
~~~

Kết quả chỉ **40 rows**, không phải 100. Chỉ số invalid amount đột nhiên về 0 vì E059 thuộc HOT. Đây là **coverage regression**, không phải dữ liệu đã được làm sạch. Giải pháp là **chia workload của HOT**, nhưng vẫn giữ tất cả 60 events trong expected population.

### 11.2. Cộng DISTINCT của từng shard

Giả sử E010 được giao lại ở một shard hoặc cùng ID được routing giữa hai salt versions. Nếu chỉ cộng từng shard có 100 distinct IDs, phép cộng có thể vượt **global distinct** khi event ID xuất hiện ở hai shards. Cần **global ID set hoặc exact dedupe theo event_id** và đủ provenance; với approximate sketch, công bố độ sai số và không dùng khi contract yêu cầu exact uniqueness.

### 11.3. Trung bình các trung bình không có trọng số

HOT partial groups có 15 records mỗi nhóm trong fixture, nhưng ngoài thực tế counts không đều. Ví dụ hai partials:
- Partial A: 1 record amount=100 → AVG=100.
- Partial B: 9 records amount=10 → AVG=10.

Trung bình 100 và 10 là **55** (sai). Average thật:

\[
\frac{1\times100+9\times10}{1+9}
=\frac{190}{10}=\mathbf{19}.
\]

Do đó partial state cho AVG phải mang **SUM=190, COUNT=10**, không chỉ các partial averages.

### 11.4. Gộp median bằng trung bình partial medians

Hai sets:
- A = [1,2,3], median A = 2.
- B = [100,101,102], median B = 101.

Average partial medians = 51,5. Với six-element combined set [1,2,3,100,101,102], median exact cũng là 51,5 **chỉ là sự trùng hợp**. Xét sets khác:
- A = [1,2,100], median A=2.
- B = [3,4,5], median B=4.
- Average medians=3.
- Combined [1,2,3,4,5,100] có median **3,5**.

Vì thế không thể dùng phép trung bình partial medians như thuật toán general merge. Cần **exact distribution merge hoặc quantile sketch có sai số**.

### 11.5. Phân phối join làm nhân output

Nhân hot-key rows để tối ưu join với dimension cũng có thể tạo nhiều output rows cho cùng event nếu không có dedup/reference uniqueness. Với ví dụ mục 9.5, 100 source events thành **160 joined rows** do dimension HOT trùng hai bản active. Kiểm **expected join cardinality, effective-time version và event_id coverage**, không chỉ đo throughput join.

### 11.6. Random salt trên mỗi replay

Nếu E010 lần đầu đi shard 1, retry đi shard 3, local dedup per shard đều coi đây là lần đầu. Chuyển random thành **stable deterministic hash có version**, giữ global idempotency. **Stable shard không thay durable dedup**: rescaling/version migration vẫn có thể tạo cross-shard duplicates.

### 11.7. Xử lý lỗi và data quarantine như mất bản ghi

Nếu hot worker có nhiều record lỗi và quarantine làm processing nhẹ hơn, vẫn phải **đếm rejected/quarantined IDs**, đối chiếu expected, và xác định product có được partial release hay không. Không được “xử lý” E059 bằng cách bỏ nó khỏi population rồi báo AMOUNT_POSITIVE 99/99 PASS.

### 11.8. Chỉnh cutoff hoặc watermark để giảm độ trễ báo cáo

Nếu P0 chậm, tăng watermark vô điều kiện có thể làm nhiều events bị late, hoặc loại các events chưa đến. Hãy phân biệt:
- **Event-time lateness** của nguồn so với business SLA.
- **Processing delay** do backpressure, queue và checkpoint.
- **Reference maturity** để kết luận source đã FINAL.
- **Allowed lateness** theo product contract.

Không làm một DQ rule PASS chỉ bằng cách thay đổi đồng hồ/threshold mà không ghi **rule version và quyết định quản trị**.

### 11.9. Chỉ kiểm tổng SUM, bỏ per-key correctness

Hai nhóm khách có thể đổi amount qua lại, giữ global sum 985 nhưng **customer attribution sai**. Phải so **per-customer event_count, amount, violation counts và affected IDs**; đối với checks dựa reference, so event/customer lineage.

### 11.10. Đổi K mà không versioning state

Khi tăng salting buckets 4→8, cùng một event có thể đổi shard. Nếu worker tiếp tục đọc state/checkpoint cũ nhưng dùng routing mới, counts có thể bị nhân hoặc mất. Phải có **salt_version, epoch, state migration strategy, replay/dual-run và gate**, không thay K âm thầm.

## 12. Kiểm thử và runbook khi hot key bùng tải

### 12.1. Ma trận regression và fault injection

| Test | Thay đổi cố ý | Expected |
|---|---|---|
| T01 | Baseline 100 events | Source counts 70/10/10/10; group HOT60 |
| T02 | Bật 4 deterministic salt buckets | Work loads 25/25/25/25 |
| T03 | E059 amount=-5 | AMOUNT_POSITIVE 99/100 FAIL; affected E059 |
| T04 | E085 received after 600s | TIMELINESS 99/100 FAIL; affected E085 |
| T05 | Bỏ E085 để giảm lag | Manifest missing1; BLOCKED_INCOMPLETE |
| T06 | Duplicate delivery E010 | 101 attempts, 100 logical events; idempotent acceptance |
| T07 | Replay E010 với random salt | Không được double business effect |
| T08 | Bật first-stage partial và final merge | 44 partial, 41 business groups |
| T09 | Publish HOT#0..HOT#3 như customers | Bị chặn vì sai business grain |
| T10 | Mất một HOT partial | HOT count không còn 60, sum mismatch |
| T11 | Nhân đôi một HOT partial | HOT count/sum mismatch; dedup/reconciliation FAIL |
| T12 | Nhân đôi một cold event | Global uniqueness phải FAIL |
| T13 | Hoán đổi amount của hai cold customers | Global sum có thể không đổi, per-key oracle FAIL |
| T14 | Update E059 thành +10 | Golden summary/work-shard amount mismatch; DQ metric đổi |
| T15 | Một source partition không có data | Inventory vẫn hiển thị zero partition |
| T16 | P0 row count 70 nhưng CPU ít hơn P1 | Không tự quy slow worker cho row skew |
| T17 | Reference HOT active hai rows | LEFT JOIN 160 outputs từ 100 source |
| T18 | Dùng local DISTINCT rồi cộng counts | Reject khi global ID overlap |
| T19 | AVG partial unweighted | Regression phát hiện 55 vs correct 19 |
| T20 | Average medians | Regression phát hiện 3 vs correct 3,5 |
| T21 | Chuyển cutoff mà không version rule | Gate cảnh báo evaluation không cùng contract |
| T22 | Rescale 4→8 salts giữa checkpoint | Migration/version gate, không reuse state mù |
| T23 | Slow P0 nhưng source chưa FINAL | UNKNOWN/PENDING, không khẳng định PASS |
| T24 | Shard P0 xử lý lại cùng event sau restart | Không được tăng business effect |
| T25 | Một rule checker crash trong HOT shard | ERROR/NOT_RUN, không dùng last PASS |
| T26 | State TTL hết trước retry | Dedupe/replay policy phải chặn double count |
| T27 | Hot customer_id=NULL | DQ required-field FAIL; không gán customer giả |
| T28 | All rules PASS nhưng 1 expected shard thiếu evidence | HOLD/BLOCKED, không publish FINAL |
| T29 | Salted result khớp oracle nhưng shuffle cost cao | Có thể rollback vì không đạt performance objective |
| T30 | Job nhanh hơn nhưng drop 1 event | Correctness gate FAIL, không chấp nhận tối ưu |

Mutation cần kiểm **kết quả thất bại đúng lý do**; một test chỉ đếm “có exception” có thể bỏ qua cơ chế sai khác. Mỗi expected outcome nên gắn **affected IDs, counts, group keys, rule version và run ID**.

### 12.2. Quy trình điều tra chậm xử lý

1. Chốt **batch/window, evaluation run, source/reference snapshots, rule versions, expected ID manifest**.
2. Xác minh **source FINAL/watermark**; phân biệt lag với missing.
3. Đo **source rows/bytes theo partition** và Top-K keys.
4. Đo **CPU/event, state bytes, join fanout, shuffle spill, checkpoint lag**.
5. Phân loại: source routing skew, downstream group skew, slow worker/system hoặc expensive rule.
6. Ước lượng có thể chia partial states không; chọn salting/broadcast/preaggregation/state optimization đúng tầng.
7. Chạy **canary/dual-run** trên cùng snapshot, lưu optimizer version/salt version.
8. Reconcile **ID set, per-key summaries, rule metrics, affected IDs và business effect count**.
9. Đo **end-to-end latency, CPU, memory, network, cost và quality gate**.
10. Phát hành/reconfigure qua kiểm soát thay đổi khi cả correctness và performance goals đạt.
11. Nếu lỗi, rollback routing/state theo runbook, replay có **idempotency và audit**.
12. Postmortem nguyên nhân gốc, detection gap, SLO, remediation owner.

### 12.3. Tách giải pháp ngắn hạn và dài hạn

| Tình huống | Giảm áp lực tức thời | Phòng ngừa |
|---|---|---|
| P0 source lag tăng | Backpressure, hạn chế retry storm, tăng consumer capacity nếu contract cho phép | Sửa producer routing/partition strategy |
| HOT group chiếm phần lớn state | Salt downstream và preaggregate mergeable metrics | Thiết kế engine-aware heavy-hitter handler |
| Join fanout do dimension duplicate | Chặn/quarantine dimension key conflict | Referential/domain constraints và versioned lookup |
| Memory spill/checkpoint dài | Giới hạn concurrency, chunk/batch, spill | Bounded state, checkpoint tuning, capacity planning |
| DQ checker CPU quá cao ở hot key | Incremental checks khi có exact semantics | Rule profiling và compiled/optimized validation |
| Late events tồn đọng | Quarantine/side output có đủ evidence | Event-time/watermark/TTL policy thống nhất |
| Tối ưu gây missing/dup | Rollback, replay idempotent | Golden oracle + mutation/chaos tests trong CI |

Không “khắc phục” bằng cách xóa raw lỗi hoặc giảm mẫu số. Với một hot customer, **kiểm soát chính xác thường quan trọng hơn kết quả sớm vài giây**.

### 12.4. Gate triển khai và cách ghi bằng chứng

Một release decision cho thay đổi tối ưu nên có:

~~~text
change_id / optimization_version / salt_version
source_snapshot_id / source_final / expected_manifest_id
rule_version / validator_build / reference_snapshot_id
baseline_workload_profile / candidate_workload_profile
top_hot_keys / shard_counts / bytes / CPU / state_size
baseline_result_digest / candidate_result_digest
per_customer_mismatch_count / affected_id_mismatch_count
missing_ids / extra_ids / duplicate_effect_count
source_lag / checkpoint_time / p95_latency / spill_bytes
error_reasons / exception_approval / rollback_plan
owner / evaluated_at / decision_id / evidence_refs
~~~

Fixture có hai DQ rule failures nên **release gate vẫn BLOCKED_DQ** dù group reconciliation và workload đều đạt. Một production release có kiểm soát có thể cho phép triển khai **code optimization vào staging** để tiếp tục phát hiện lỗi; không đồng nghĩa được **publish dữ liệu lỗi sang data consumer**.

### 12.5. Monitoring sau khi triển khai

So baseline và candidate theo:
- Phân bố source partition và processing shard; **đủ expected partitions kể cả 0 rows**.
- Hot-key share và số lượng heavy hitters, không chỉ một HOT.
- Source/consumer lag, ingestion throughput và eventual watermark.
- CPU/event, wall time, shuffle bytes, checkpoint/state size và retry rate.
- Exact DQ rule numerator/denominator, missing IDs, duplicate effects và affected ID sets.
- Salt algorithm/version và number of buckets theo từng run.
- Số lần rollback, số incidents do state migration và late-event reconciliation.

Nếu performance tăng nhưng tỷ lệ **unknown evaluation** cũng tăng vì bỏ qua các tasks chậm, không kết luận tối ưu thành công. Khi downstream latency giảm nhưng source P0 lag không đổi, báo cáo trung thực rằng **downstream bottleneck được cải thiện, source bottleneck chưa được giải quyết**.

### 12.6. Khi nào có thể chọn xấp xỉ?

Có thể dùng **sampling, heavy-hitter sketches, approximate quantiles** để **phát hiện xu hướng và định hướng điều tra hiệu năng** nếu tổ chức chấp nhận sai số. Nhưng các rule cần exactness như **business uniqueness, audit reconciliation, số lượng records lỗi, khách hàng bị ảnh hưởng** thường cần bằng chứng exact hoặc policy quy định cụ thể mức sai số và escalation. Approximation phải có **version, error bounds, confidence và usage scope**, không thay một PASS exact bằng một kết quả gần đúng không nêu sai số.


## 13. Bài tập thực hành

### Bài 1 — Partition skew và hot-key skew

Phân biệt một source partition có 70/100 events với một business key HOT có 60/100 events. Tại sao cần đo cả hai trước khi chọn salting?

### Bài 2 — Tính max/mean

Bốn source partitions có rows [70,10,10,10]. Tính mean và max/mean. Nếu có phân vùng chưa nhận event nào, vì sao phải đưa nó vào inventory?

### Bài 3 — Hệ số biến thiên CV

Tính population coefficient of variation của [70,10,10,10]. Đề xuất cách diễn giải CV mà không tự kết luận pipeline chắc chắn quá SLA.

### Bài 4 — Heavy-hitter share

HOT có 60 events trên 100; có thêm 40 cold customers mỗi người một event. Hot-key share và tổng số distinct business customers là bao nhiêu?

### Bài 5 — Source partition P0 có bao nhiêu customers?

P0 chứa E001…E070, trong đó E001…E060 thuộc HOT, phần còn lại thuộc C001…C010. P0 có bao nhiêu rows và distinct customers?

### Bài 6 — Diagnostic amount ở nguồn

Có 100 events, 99 events amount=10 và E059 amount=-5. Tính total sum và giải thích vì sao không được gọi đó là revenue hợp lệ.

### Bài 7 — Amount của HOT

HOT có 60 events, 59 events amount=10 và E059 amount=-5. Tổng diagnostic amount của HOT là bao nhiêu?

### Bài 8 — Rule validity

Đếm numerator/denominator AMOUNT_POSITIVE, affected ID và verdict. Có nên bỏ HOT khỏi eligible set vì nhóm quá lớn?

### Bài 9 — Rule timeliness

E085 có receive−event=600 giây, những events khác=60 giây. SLA 300 giây inclusive. Tính số events đạt, sai và ID lỗi.

### Bài 10 — Phân loại data loss và timeliness

Bỏ E085 khỏi dataset để giảm latency có thể khiến rule timeliness còn 99/99 PASS. Vì sao kết luận này sai? Cần check nào?

### Bài 11 — Deterministic salt modulo4

Với work_shard = (event_num−1)%4, xác định shards cho E001, E002, E059, E060, E085. Vì sao salt cần dựa vào identity ổn định?

### Bài 12 — Tải mỗi work shard

HOT 60 được chia đều vào bốn shards, cold 40 cũng chia đều. Mỗi shard có bao nhiêu HOT và cold events? Max/mean mới?

### Bài 13 — Shard amount

Trong bốn shards, shard nào chứa E059? Diagnostic amounts lần lượt là bao nhiêu, và tổng còn bằng 985 không?

### Bài 14 — Số partial groups so với final groups

Hot key chia 4 salt buckets, 40 cold customers mỗi người một partial. Có bao nhiêu partial groups và final business groups? Có thể publish bốn HOT groups không?

### Bài 15 — So per-key aggregates

Giả sử final salted HOT có event_count=59 nhưng amount_sum tình cờ vẫn 585. Có thể coi tối ưu đạt không? Nêu các invariant phải so.

### Bài 16 — COUNT và SUM có merge được không?

Hai partials có counts 15 và 15, amounts 150 và 135. Final count/sum bao nhiêu? Điều kiện nào khiến cộng partial bị sai?

### Bài 17 — AVG chưa có trọng số

Partial A có một record amount=100; partial B có chín records amount=10. AVG đúng là bao nhiêu? Tại sao average hai partial averages sai?

### Bài 18 — Gộp median

A=[1,2,100] và B=[3,4,5]. Tính median hai tập, average medians và median tập hợp nhất. Có được merge median bằng trung bình không?

### Bài 19 — DISTINCT theo shard

Một event ID xuất hiện trên hai shards do retry/rescale. Nếu cộng distinct counts từng shard, kết quả có thể vượt global distinct không? Phương pháp chính xác nào phù hợp?

### Bài 20 — Join fanout

HOT có 60 records, dimension có 2 active rows trùng HOT, 40 cold customers mỗi người một dimension row. LEFT JOIN tạo bao nhiêu output rows, unique source event IDs?

### Bài 21 — Upstream bottleneck

Sau salting downstream, work-shard counts là [25,25,25,25], nhưng Kafka/source P0 vẫn có 70 events và lag cao. Có thể kết luận source ingestion skew đã được sửa không? Cần hành động nào?

### Bài 22 — Lệch CPU dù count bằng nhau

Bốn work shards đều 25 events, nhưng shard 1 có CPU gấp ba shard khác. Nêu ít nhất ba nguyên nhân và metric cần kiểm trước khi tăng salt buckets.

### Bài 23 — Random salt khi replay

E010 được retry và rơi vào shard khác. Một hệ thống local dedup có thể mắc lỗi gì? Stable hash có tự giải quyết mọi duplicate không?

### Bài 24 — Rescale từ 4 lên 8 buckets

Tại sao đổi K giữa checkpoint có thể phá state và idempotency? Đề xuất yêu cầu version/migration.

### Bài 25 — Window group identity

Để sum per-customer trong cửa sổ 5 phút theo event time, partial và final keys phải chứa những field nào?

### Bài 26 — Watermark chậm và idle partition

Một partition im lặng giữ watermark của toàn stream. Cần phân biệt im lặng vì hết dữ liệu và im lặng vì consumer nghẽn thế nào? Rủi ro của idle timeout quá ngắn?

### Bài 27 — State TTL và redelivery

Một event cũ được replay sau khi dedupe state TTL hết. Có thể tạo duplicated business effect không? Cần những bảo vệ nào ngoài salt?

### Bài 28 — NULL hot key

40% events có customer_id=NULL, tạo một group lớn. Có nên gán customer_id='UNKNOWN_CUSTOMER_001' để chia tải và báo customer completeness PASS không? Làm gì thay thế?

### Bài 29 — Bytes skew và cost skew

Partition A có 70 rows payload 100 bytes, partition B có 10 rows payload 1 MB. Partition nào có thể nặng hơn về I/O? Vì sao chỉ đo row count chưa đủ?

### Bài 30 — Parallel speedup giới hạn

Giả định processing cost 2ms/event, bốn workers, source workload [70,10,10,10] và balanced workload [25,25,25,25]. Tính times lý tưởng và giải thích vì sao không tuyên bố hiệu năng thực tăng 2,8 lần.

### Bài 31 — Golden oracle khác kiểm hai view bằng nhau

Bạn sửa E059 amount −5 thành 10 trong raw. Unsalted và salted sums đều đổi thành 1000 và vẫn bằng nhau. Vì sao golden fixture phải báo mismatch?

### Bài 32 — Ràng buộc release gate

Sau salting, 0 per-customer mismatches và 100 expected IDs đủ, nhưng vẫn có E059 invalid và E085 late. Release_state là gì? Có thể cho publish toàn bộ chỉ vì balance tốt không?

### Bài 33 — Sampling/approximation

Khi nào dùng sampled profiling/heavy-hitter sketch cho performance? Vì sao exact uniqueness và audit affected IDs thường không nên suy từ sketch chưa có error bound?

### Bài 34 — Tính số buckets tối thiểu

HOT có N=60 events và mục tiêu tối đa L=12 HOT events/partial. Theo count-only model, K tối thiểu bao nhiêu? Vì sao không nên tăng K mãi?

### Bài 35 — Thiết kế một regression gate

Hãy thiết kế bộ kiểm cho chuyển đổi GROUP BY customer_id sang salted two-stage aggregate trong pipeline có 1 triệu events/ngày. Nêu source/reference snapshots, expected IDs, chính xác số học, DQ rules, performance benchmarks, memory, watermark, checkpoint, rollback và audit.


### Đáp án và hướng dẫn

1. **Partition skew** đo workload trên source P0..P3; **hot-key skew** đo tần suất customer_id khi nhóm. Chúng có thể trùng hoặc độc lập. Nếu bottleneck nằm trước shuffle, downstream salt không giảm source P0 lag.
2. Mean **25**, max/mean **70/25=2,8**. Expected partition có 0 rows vẫn phải có trong denominator và monitor missing/idle, không được bỏ khỏi thống kê vì không xuất hiện trong GROUP BY.
3. Population stddev = sqrt(675)≈25,9808; **CV≈1,0392**. Diễn giải là phân bố rows khá không đều; phải đo CPU/lag/spill/SLA thực trước khi kết luận sự cố vận hành.
4. HOT share **60%**; distinct customers **1+40=41**. Denominator của event DQ vẫn 100.
5. P0 có **70 rows** và **11 customers**: HOT + C001…C010.
6. **99×10−5=985.00 USD**. E059 amount không dương nên diagnostic sum chưa phải doanh thu đã kiểm chứng.
7. HOT amount = **59×10−5=585.00 USD**.
8. **99/100, FAIL, affected E059**. Không bỏ HOT khỏi eligible set; phải chia workload nhưng giữ đầy đủ 60 events.
9. **99/100 on-time, 1 FAIL E085**, E085 trễ 600s vượt 300s. Các events còn lại nhận sau 60s.
10. Bỏ E085 làm timeliness trông PASS nhưng manifest expected **100** vẫn chỉ có **99 observed**. Coverage/expected ID-set check phải báo missing E085 và chặn release.
11. **E001→0, E002→1, E059→2, E060→3, E085→0**. Stable identity đảm bảo rerun cùng event theo cùng routing version; random per retry gây state split/dedup lỗi.
12. **15 HOT + 10 cold = 25 rows/shard**; max/mean = **25/25=1**. Đó là cân bằng event counts downstream, chưa chứng minh CPU như nhau.
13. E059 ở **shard 2**; amounts **[250,250,235,250]**, tổng **985 USD**.
14. **44 partial groups** (HOT×4 +40 cold), **41 final business groups** (HOT×1 +40 cold). Không publish HOT#salt thành customers riêng.
15. **Không đạt**. HOT phải có count=60, amount=585, invalid_amount_count=1, late_count=0; kiểm per-ID/source manifest, per-group summary và affected IDs, không chỉ sum.
16. Count **30**, sum **285**. Phép cộng chỉ đúng khi các partials bao phủ tập events **không thiếu/lặp**, cùng grain/window và event unit. Nếu cùng event được đếm hai partials thì sai.
17. AVG thật **(100+9×10)/10=19**, không phải (100+10)/2=55; cần gộp **SUM và COUNT**.
18. Median A=2, median B=4, average medians=3; median toàn tập [1,2,3,4,5,100] = **3,5**. Không thể merge exact median bằng average partial medians nói chung.
19. **Có**, vì cùng event có thể hiện diện nhiều shards. Phải global dedup/union IDs, hoặc algorithm exact distinct có key state; sketch chỉ khi contract chấp nhận sai số.
20. **160 joined rows** nhưng vẫn chỉ **100 distinct source event IDs**; reference cần unique/effective-time constraint hoặc xử lý join cardinality theo nghiệp vụ.
21. **Không**. Source P0 vẫn nhận 70 rows. Cần kiểm producer routing/partition key, consumer throughput, offsets và migrate partitioning nếu ordering contract cho phép.
22. Có thể payload nặng, lookup chậm, nhiều invalid records, GC/spill hoặc worker hạ tầng lỗi. Đo CPU/event, bytes/event, state bytes, reference query latency, GC, IO, network và shard assignments trước khi tăng K.
23. Local dedup mỗi shard có thể nhận retry như event mới và nhân business effects. Stable salt giúp route nhất quán nhưng **không thay durable global idempotency**, nhất là khi rescale/TTL hết.
24. K thay đổi làm event đi shard khác trong khi state/checkpoint giữ routing cũ; có nguy cơ lost/duplicate partial states. Version salt/epoch, migrate checkpoints, canary/dual-run và reconcile exact groups/IDs.
25. Partial key: **(customer_id,window_start,window_end,salt_bucket)**; final key: **(customer_id,window_start,window_end)**. Duy trì event-time policy và dedup identity.
26. Dựa trên source manifests, producer offsets, checkpoint/consumer lag, event timestamps và partition idleness evidence. Idle timeout quá ngắn trên partition nghẽn khiến watermark đi quá và gắn nhầm events là late.
27. **Có** nếu event được xem là mới sau dedupe TTL. Cần durable inbox/effect ledger, stable IDs, epoch/version, replay policy hoặc rebuild projection cô lập.
28. **Không**. Customer NULL vẫn FAIL required-field. Có thể chia error-processing lane theo stable event ID nhưng giữ group/counters invalid, audit affected IDs và không tạo fake business customers.
29. A khoảng **7.000 bytes**; B khoảng **10 MB** theo ví dụ 1 MB/event. B có thể nặng I/O hơn dù row count nhỏ hơn, còn CPU phụ thuộc phép xử lý.
30. Lý tưởng **140 ms** ở baseline vs **50 ms** nếu đều 25×2ms; ratio **2,8**. Shuffle, serialization, final merge, checkpoint, scheduling và cost/event phá giả định, cần benchmark thực.
31. Vì hai cách tính đều đọc **raw đã bị thay đổi** nên vẫn khớp nhau, nhưng khác **golden source fixture**: amount đúng theo fixture là 985, shard2=235 và violation E059. Oracle độc lập/immutable snapshot bắt được.
32. **BLOCKED_DQ**, do amount-positive FAIL E059 và timeliness FAIL E085. Load balance là metric performance, không làm dữ liệu đúng.
33. Sampling/sketch có ích để phát hiện heavy hitters, phân bố và dự báo capacity với error bounds. Uniqueness/audit affected IDs exact cần global ID evidence hoặc policy xấp xỉ riêng; không khẳng định PASS exact từ sketch không có bảo đảm.
34. \(K_{\min}=\lceil60/12\rceil=\mathbf5\) theo lower bound đếm. Hash imbalance có thể vẫn khiến một bucket hơn 12. K quá lớn làm tăng shuffle, state, checkpoint/final aggregation; phải chọn bằng profiling và measured cost.
35. Ghi **source snapshot, expected manifests, source/reference/rule versions, event-time cutoffs, stable key/salt version**; chạy baseline unsalted và optimized salted trên **cùng IDs**; so per-customer COUNT/SUM, exact distinct event IDs, violations/affected ID sets, expected coverage, reference accuracy, watermark/late handling; đo CPU, memory, shuffle, checkpoint, lag/p95, throughput và cost; dùng golden fixtures, mutation/replay tests, incident audit/approval và rollback/state migration plan trước khi phát hành.

## 14. Checklist triển khai xử lý skew cho DATA_QUALITY

- [ ] Đã xác định **batch/window, source_snapshot, manifest, rule_set và as-of**.
- [ ] Đã mô tả rõ **source partition, processing shard, business key và evaluation grain**.
- [ ] Có inventory đủ partitions kể cả **0 rows**, không chỉ partitions xuất hiện trong SELECT.
- [ ] Đo **row count, bytes, CPU/event, state size, queue lag và checkpoint**.
- [ ] Đo **Top-K hot keys** với event count, distinct IDs và tỷ trọng.
- [ ] Phân biệt **data skew** với slow worker, GC/disk/network hoặc expensive rules.
- [ ] Có ngưỡng skew từ baseline/SLO thực tế, không coi tỷ lệ bất kỳ là quy tắc chung.
- [ ] Kiểm **source FINAL/watermark/cutoff**, giữ UNKNOWN nếu evidence chưa đủ.
- [ ] Chọn giải pháp đúng tầng: producer routing, consumer scale, shuffle salting, preaggregation, join tuning, incremental state.
- [ ] Không tuyên bố downstream salting sửa **upstream source P0**.
- [ ] Stable event identity có source/tenant namespace và correction version nếu cần.
- [ ] Salt function là **deterministic**, có version và documented routing policy.
- [ ] Salt size K dựa trên hot-key count, cost, workers và final merge overhead.
- [ ] Có kế hoạch **state/checkpoint migration và rollback** trước khi đổi K.
- [ ] Với batch/window aggregation, partial/final key giữ đúng **event-time window identity**.
- [ ] Sau final aggregation, loại physical salt và trả về business group grain.
- [ ] Chỉ gộp **COUNT/SUM/MIN/MAX/AVG qua SUM+COUNT** bằng công thức đúng.
- [ ] Với median/quantile/distinct/ordered state, dùng exact/mergeable algorithm có semantics rõ.
- [ ] Không **trung bình các partial averages/medians** theo cách sai.
- [ ] Kiểm global dedup và idempotency trước/sau retry; không dựa vào local DISTINCT.
- [ ] Với joins, kiểm reference uniqueness, effective-time version và fanout.
- [ ] Không nhân hot fact rows để sửa skew join mà quên cardinality.
- [ ] Không gán customer ID giả cho những record NULL để giảm hot group.
- [ ] Giữ **expected event ID set**, không bỏ hot/late/invalid events để tối ưu.
- [ ] Kiểm **raw rows = salted rows = expected logical IDs** theo policy.
- [ ] Kiểm **per-customer COUNT, SUM và violation counters**, không chỉ global sum.
- [ ] Giữ **affected ID sets**, không chỉ tổng số lỗi.
- [ ] Kiểm sáu dimension DQ trong phạm vi rules áp dụng: completeness, validity, accuracy, consistency, uniqueness, timeliness.
- [ ] Tách **data quality status** khỏi **performance skew/lag metrics**.
- [ ] Có **golden oracle độc lập**, rule-level numerator/denominator và expected ID manifest.
- [ ] Có mutation test **missing E085, invalid E059, duplicate E010** và hot-key partial loss.
- [ ] Đo CPU/network/shuffle/spill/state sau salt, không chỉ rows per shard.
- [ ] Không dùng performance improvement làm lý do miễn lỗi chất lượng.
- [ ] Streaming giữ watermark/allowed lateness, TTL, checkpoint và late-event audit phù hợp.
- [ ] Quarantine/replay có stable IDs, owner, reasons và retention đủ.
- [ ] Có release gate chặn **INCOMPLETE, RECONCILIATION MISMATCH, DQ FAIL/UNKNOWN**.
- [ ] Có rollout canary/dual-run trên cùng input và so per-key results.
- [ ] Có monitoring theo **source partition và downstream work shard** riêng.
- [ ] Có alert khi hot-key share, lag, checkpoint hoặc failure rate tăng bất thường.
- [ ] Có rollback/state migration procedure và consumer impact reconciliation.
- [ ] Bảo vệ **PII, payload evidence và key material** trong logs/telemetry.
- [ ] Lưu optimizer/salt version, snapshot/run IDs và audit traces cho mọi quyết định.

**Kết luận:** **Xử lý độ lệch phân vùng và nhóm khóa có quá nhiều bản ghi** trong DATA_QUALITY không chỉ là chuyển dữ liệu từ worker bận sang worker rảnh. Cần nhận diện **bottleneck ở source hay downstream**, xác định hot keys, chọn chiến lược có thể hợp nhất, **bảo toàn business grain và event identity**, rồi chứng minh bằng SQL/Java rằng **100 events vẫn là 100 events, HOT vẫn là 60 events, tổng diagnostic vẫn là 985 USD, E059 và E085 vẫn bị phát hiện**. Downstream salting giúp chia HOT thành bốn partial groups và cân bằng 25 events/work shard, nhưng **source P0 vẫn là 70 events**; đó là hai vấn đề khác nhau. Một cải thiện hiệu năng chỉ đạt khi **latency/resource cost tốt hơn trên benchmark thực** và **mọi invariant chất lượng, coverage, lineage, replay, publication gate đều tiếp tục đúng**.
