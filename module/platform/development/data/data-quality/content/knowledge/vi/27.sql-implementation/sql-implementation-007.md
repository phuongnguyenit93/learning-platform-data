# Kiểm tra khoảng hiệu lực và trình tự sự kiện bằng hàm cửa sổ

> **Chương:** Triển khai với SQL  
> **Module:** DATA_QUALITY  
> **Mục tiêu:** Sử dụng hàm cửa sổ PostgreSQL `LAG`, `LEAD`, `ROW_NUMBER`, `MAX ... OVER` và các phép đối soát theo khoảng thời gian để phát hiện khoảng hiệu lực rỗng/ngược, chồng lấn, gián đoạn, hai bản ghi cùng hiệu lực, sự kiện đảo trình tự hoặc đến trễ; phân biệt valid-time, event-time, arrival-time và system-time; thiết kế phép đo đúng mẫu số, có provenance và trạng thái PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE/MISSING_RESULT; kiểm hiệu năng, sửa dữ liệu đúng thẩm quyền và thực hành với SQL/Java 17.

## 1. Vì sao đúng định dạng thời gian vẫn có thể sai chất lượng dữ liệu?

Một bảng lịch sử gói khách hàng có các cột `valid_from` và `valid_to` đều là timestamp hợp lệ. Một bảng thanh toán có `event_at` và `ingested_at` cũng parse thành công. Tuy nhiên:

- Hai phiên bản gói khách hàng có thể **cùng hiệu lực** vào thời điểm giao dịch, làm một phép JOIN tạo hai giá trị và nhân doanh thu.
- Có thể có một ngày **không phiên bản nào có hiệu lực**, dù hợp đồng yêu cầu giá trị tham chiếu liên tục.
- Một khoảng hiệu lực có `valid_to = valid_from` (rỗng) hoặc `valid_to < valid_from` (ngược).
- Các sự kiện có thể được ghi nhận theo thứ tự arrival khác với `source_sequence`; điều này **có thể là retry hoặc vận chuyển bất đồng bộ hợp lệ**, không tự là lỗi business.
- `event_at` có thể giảm giữa hai source sequence liền nhau; chỉ FAIL khi contract bắt buộc event-time **không giảm theo sequence**.
- Hai events có cùng `event_at` nhưng khác ID/sequence có thể hợp lệ; dùng ORDER BY event_at thiếu tie-breaker sẽ cho phép SQL sắp thứ tự không ổn định.
- Một source partition chưa tới hoặc một rule worker timeout có thể khiến query trên rows quan sát thấy không còn dữ liệu để phát hiện vấn đề.

Trong DATA_QUALITY, ta cần đánh giá **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** theo ngữ nghĩa dữ liệu. Hàm cửa sổ là công cụ hữu ích để so sánh bản ghi **với các bản ghi lân cận trong đúng business grain**, nhưng không thay thế expected manifest, nguồn tham chiếu độc lập hay business contract.

### 1.1. Câu hỏi thực hành xuyên suốt

Giả sử một hệ thống ghi lịch sử phân hạng khách hàng và các sự kiện đơn hàng. Chúng ta cần trả lời:

1. Khoảng lịch sử nào có đầu/cuối hợp lệ?
2. Ở cùng `tenant_id,customer_id`, các phiên bản có chồng lấn hoặc tạo gap không?
3. Các phiên bản tiếp giáp tại cùng ranh giới có bị đếm là overlap không?
4. Với một `event_at` cụ thể, có đúng **một** phiên bản tham chiếu áp dụng không?
5. Các `source_sequence` của từng khách hàng có event-time tăng hoặc không giảm theo contract không?
6. Event đến sau có làm chứng minh sequence gap hay timestamp FAIL được ngay không?
7. Nếu nguồn tham chiếu chưa sealed hoặc bảng events thiếu partition, ta phải đánh U/MISSING ở đâu?
8. Làm sao tối ưu SQL mà không làm phép JOIN nhân business events hoặc âm thầm bỏ record lỗi?

### 1.2. Ba lớp kết quả cần tách

| Lớp | Ví dụ | Không được đồng nhất với |
| --- | --- | --- |
| **Dữ liệu** | `OVERLAP`, `GAP`, `INVALID_BOUNDS`, `EVENT_TIME_REGRESSION` khi contract đã rõ. | Worker timeout hay collection failure. |
| **Khả năng đánh giá** | Reference snapshot chưa chốt, source sequence coverage chưa đủ → `INSUFFICIENT_DATA`. | PASS hoặc N/A vô điều kiện. |
| **Thực thi phép đo** | Expected check không có trusted result → `MISSING_RESULT` hoặc `STALE_RESULT`. | Dữ liệu đã được chứng minh FAIL. |

Đối với quy tắc không áp dụng, phải có **verified applicability proof**; ví dụ nghiệp vụ nói một event type không dùng customer tier mới có thể trả N/A. “Không tìm thấy JOIN result” không đủ để kết luận N/A.

## 2. Khái niệm thời gian: valid-time, event-time, processing-time, system-time

### 2.1. Valid-time và khoảng nửa mở

**Valid-time** cho biết một thông tin được nghiệp vụ coi là đúng trong khoảng nào. Quy ước phù hợp cho đa số lịch sử tham chiếu là:

\[
[valid\_from,\ valid\_to)
\]

nghĩa là lấy thời điểm bắt đầu, **không lấy thời điểm kết thúc**. Nếu `valid_to IS NULL`, contract có thể hiểu là còn hiệu lực vô thời hạn; điều này chỉ đúng sau khi kiểm business meaning của NULL.

Ví dụ:

```text
SILVER [2026-12-05 00:00, 2026-12-08 00:00)
GOLD   [2026-12-08 00:00, 2026-12-10 00:00)

At 2026-12-08 00:00:
    SILVER no longer applies
    GOLD applies
    => no overlap at touching boundary
```

Nếu sử dụng hai đầu **đều inclusive**, một event đúng lúc 00:00 có thể join cả hai bản ghi, khiến metric uniqueness và amount sai. Phải ghi rõ contract khoảng trước khi viết predicate.

### 2.2. Event-time và arrival-time

- `event_at`: thời điểm business event thực sự xảy ra theo nguồn.
- `first_ingested_at`: lần đầu pipeline nhận được logical event; dùng cho timeliness nguồn.
- `processed_at`: thời điểm worker xử lý; có thể sau arrival do queue/backpressure.
- `source_sequence`: thứ tự tăng do producer/CDC cấp theo một scope được cam kết.
- `received_delivery_id`: định danh từng lần giao (có thể lặp logical event).
- `system_from/system_to`: thời gian hệ thống **biết/lưu** một phiên bản; khác valid-time mà phiên bản tuyên bố có hiệu lực.

Một event diễn ra lúc 09:00 nhưng first-ingest 09:30: `event_at` là 09:00; không nên ghi đè thành 09:30 chỉ để làm timeliness PASS. Một bản sửa tham chiếu ghi lúc 15:00 có thể khẳng định valid-time bắt đầu từ 08:00; cần lưu hai chiều thời gian để tái lập báo cáo as-of.

### 2.3. Thứ tự của dữ liệu khác thứ tự xử lý

```mermaid
flowchart TD
    A["Producer: event ID + source sequence + event time"] --> B["At-least-once delivery / retries"]
    B --> C["Ingest ledger: first arrival + attempts"]
    C --> D["Canonical logical events per source version"]
    D --> E["Window tests: source order / event time"]
    R["Pinned valid-time reference versions"] --> F["As-of temporal join"]
    E --> F
    F --> G["P/F/U/N/A outcomes + evidence"]
    M["Expected manifest / rule catalog"] --> H["Coverage: expected vs actual"]
    G --> H
    H --> I["Versioned DQ metric / publish or hold"]
```

Không nên sắp `ORDER BY ingested_at` rồi gọi là business order nếu contract chỉ định `source_sequence`. Cũng không nên sắp `ORDER BY event_at` rồi tuyên bố mọi sequence đều liên tục: phép sort theo event-time có thể **che thứ tự nguồn bị đảo**.

### 2.4. Business grain, điều kiện đánh giá và đơn vị

| Phép kiểm | Grain | Mốc và contract |
| --- | --- | --- |
| Valid interval sanity | Một version của một entity. | `valid_from < valid_to`, NULL end theo contract. |
| Interval overlap/gap | `tenant,entity_id,reference_snapshot`. | Khoảng nửa mở, source expected coverage horizon. |
| As-of reference cardinality | Một logical event × pinned reference snapshot. | `event_at` thuộc đúng một interval hoặc status U nếu chưa ready. |
| Event-time monotonicity | `tenant,source,aggregate_id` theo `source_sequence`. | Contract có yêu cầu nondecreasing/strict không? |
| Source sequence gap | Producer sequence range/manifest theo scope. | First/last expected, có reset/compaction không? |
| Delivery reorder | Một logical event/stream partition theo first arrival. | Đây là tính chất vận chuyển, không mặc nhiên data FAIL. |
| Timeliness | Một expected logical event hoặc window. | First arrival vs event/due time, clock integrity. |

Chọn sai partition key của hàm cửa sổ có thể so `customer_id=C01` của tenant T1 với C01 của tenant T2, tạo “regression”/overlap giả.

## 3. Bộ dữ liệu mẫu, lời giải kỳ vọng và phạm vi bằng chứng

Để thực hành, bài dùng schema `dq_temporal` của PostgreSQL với các timestamp có offset `+07`. Dữ liệu đều **synthetic**; không có thông tin khách hàng thật.

### 3.1. Lịch sử customer tier: 12 phiên bản

| Customer | Version | Valid from | Valid to | Tier | Nhận xét |
| --- | --- | --- | --- | --- | --- |
| T1/C01 | V01 | 01/12 00:00 | 05/12 00:00 | BRONZE | Hợp lệ. |
| T1/C01 | V02 | 05/12 00:00 | 08/12 00:00 | SILVER | Tiếp giáp V01. |
| T1/C01 | V03 | 07/12 12:00 | 10/12 00:00 | GOLD | Chồng V02 trong 12 giờ. |
| T1/C01 | V04 | 11/12 00:00 | 15/12 00:00 | PLATINUM | Gap 24 giờ sau V03. |
| T1/C01 | V05 | 15/12 00:00 | NULL | VIP | Mở tới tương lai. |
| T1/C02 | V06 | 01/12 00:00 | 04/12 00:00 | NEW | Hợp lệ. |
| T1/C02 | V07 | 04/12 00:00 | 04/12 00:00 | BAD | Khoảng rỗng. |
| T1/C02 | V08 | 04/12 00:00 | 09/12 00:00 | ACTIVE | Tiếp giáp V06. |
| T1/C02 | V09 | 09/12 00:00 | NULL | LOYAL | Tiếp giáp V08. |
| T1/C03 | V10 | 03/12 00:00 | NULL | BASIC | Hợp lệ. |
| T1/C04 | V11 | 12/12 00:00 | 11/12 00:00 | BAD | Khoảng ngược. |
| T1/C05 | V12 | NULL | 12/12 00:00 | BAD | Thiếu đầu khoảng. |

Tất cả thời gian trong bảng này là **tháng 12/2026, múi giờ Asia/Ho_Chi_Minh (+07:00)**. Ba phiên bản V07, V11, V12 có bounds không hợp lệ/không đủ để xác định một interval theo contract. Còn **9 phiên bản hợp lệ**: C01=5, C02=3, C03=1.

Theo phép kiểm cặp liền kề trên **9 phiên bản hợp lệ**, phát hiện **một overlap 12 giờ (V03 với V02)** và **một internal gap 24 giờ (trước V04)**, các cặp còn lại tiếp giáp liên tục. C03 bắt đầu từ 03/12; đó **chưa** chứng minh thiếu coverage trước 03/12 nếu chưa có business expected horizon.

### 3.2. Luồng sự kiện: 13 logical events

| Event | Customer | Source seq | Event time | First ingest | Kỳ vọng |
| --- | --- | ---: | --- | --- | --- |
| E01 | C01 | 1 | 04/12 10:00 | 04/12 10:03 | Một tier BRONZE. |
| E02 | C01 | 2 | 05/12 00:00 | 05/12 00:02 | Một tier SILVER (boundary). |
| E03 | C01 | 3 | 07/12 18:00 | 07/12 18:10 | **Hai tiers** SILVER/GOLD. |
| E04 | C01 | 4 | 08/12 00:00 | 08/12 00:04 | GOLD, V02 đã kết thúc. |
| E05 | C01 | 5 | 10/12 06:00 | 10/12 06:25 | **Không có tier**, late 25 phút. |
| E06 | C01 | 6 | 11/12 00:00 | 11/12 00:01 | PLATINUM. |
| E07 | C01 | 7 | 15/12 00:00 | 15/12 00:01 | VIP, V04 đã kết thúc. |
| E11 | C01 | 8 | 12/12 12:00 | 16/12 10:00 | **Event-time regression**, rất muộn. |
| E12 | C01 | 9 | 15/12 00:00 | 15/12 00:04 | VIP, đến trước seq8. |
| E08 | C02 | 1 | 04/12 00:00 | 04/12 00:05 | ACTIVE, V06 đã kết thúc. |
| E13 | C02 | 2 | 04/12 00:00 | 04/12 00:06 | Ties event-time với E08; hợp lệ nếu nondecreasing. |
| E09 | C02 | 3 | 09/12 00:00 | 09/12 00:02 | LOYAL. |
| E10 | C03 | 1 | 06/12 06:00 | 06/12 06:08 | BASIC. |

Những thời điểm có kết quả as-of:

- **11 events** ghép đúng một phiên bản.
- **1 event E03** có hai phiên bản cùng hiệu lực (AMBIGUOUS).
- **1 event E05** không tìm được phiên bản hợp lệ (NO_MATCH).
- **2 events late** theo ngưỡng 15 phút: E05 và E11.
- **1 regression event-time** khi sắp theo source sequence: E11 của C01 (seq8 quay về 12/12 sau seq7 ở 15/12).
- **1 arrival-order inversion** khi sắp theo first ingest time: E11 seq8 đến sau E12 seq9.
- **1 adjacent equality in event-time** theo sequence của C02: E13 seq2 bằng E08 seq1, **không** FAIL nếu contract chỉ yêu cầu nondecreasing.

Mặc dù E11 trễ và có regression, **as-of mapping của nó vẫn có một PLATINUM**. Đó là các chiều kiểm khác nhau, không nên gộp thành “toàn bộ event sai”.

### 3.3. Giả định được tuyên bố công khai

1. Reference snapshot của fixture được coi là **sealed và verified** tại report cutoff 16/12/2026 12:00 +07. Các defects overlap/gap/bounds đã biết là dữ liệu tham chiếu sai theo contract.
2. Mọi event trong bảng đều thuộc source namespace `T1/ORDERS_A` và có một authoritative source revision 1.
3. `source_sequence` của mỗi customer **tăng từng 1 đơn vị và event-time phải không giảm** theo contract minh họa. Trùng event-time giữa hai events là **hợp lệ**.
4. Timeliness ở đây xét `first_ingested_at - event_at ≤ 15 phút`; kiểm clock-skew âm riêng.
5. Không có expected event-key manifest trong fixture, nên **13/13 observed events không chứng minh source đầy đủ**. Coverage chỉ khẳng định trên 13 arrived.
6. Nếu reference chưa sealed, status NO_MATCH/AMBIGUOUS chưa chắc là confirmed referential defect; cần phân loại `INSUFFICIENT_DATA`/readiness.
7. Event IDs và proof refs đều giả; không dùng fixture để đưa ra quyết định đối với khách hàng thật.

### 3.4. Số liệu kiểm chéo

```text
reference_version_rows        = 12
reference_invalid_bounds      = 3
reference_eligible_intervals  = 9
adjacent_overlap_cases        = 1
adjacent_internal_gap_cases   = 1
adjacent_touching_cases       = 4

observed_logical_events       = 13
asof_exactly_one             = 11
asof_ambiguous               = 1
asof_no_match                = 1
late_events_over_15min       = 2
event_time_regression        = 1
arrival_source_seq_inversion = 1
event_time_adjacent_ties     = 1
```

**Bốn** adjacent touching pairs gồm C01 V01→V02, V04→V05 và C02 V06→V08, V08→V09. Ở C01, V02→V03 là overlap, V03→V04 là gap. Đây là những kết quả oracle để so với query và bộ kiểm Java, không phải số đo production.

## 4. PostgreSQL: lược đồ, constraints và dữ liệu mẫu có thể chạy

### 4.1. Lược đồ tham chiếu có phiên bản và độ tin cậy nguồn

```sql
CREATE SCHEMA IF NOT EXISTS dq_temporal;

CREATE TABLE dq_temporal.reference_snapshots (
    reference_snapshot_id text PRIMARY KEY,
    sealed boolean NOT NULL,
    verified boolean NOT NULL,
    expected_version_count bigint NOT NULL
        CHECK (expected_version_count >= 0),
    sealed_at timestamptz,
    verified_at timestamptz
);

CREATE TABLE dq_temporal.customer_tier_history (
    tenant_id text NOT NULL,
    customer_id text NOT NULL,
    reference_snapshot_id text NOT NULL
        REFERENCES dq_temporal.reference_snapshots,
    version_id text NOT NULL,
    tier text NOT NULL,
    valid_from timestamptz,
    valid_to timestamptz,
    source_revision bigint NOT NULL
        CHECK (source_revision >= 1),
    PRIMARY KEY (
        tenant_id,customer_id,
        reference_snapshot_id,version_id
    )
);

CREATE INDEX customer_tier_temporal_idx
ON dq_temporal.customer_tier_history (
    reference_snapshot_id,tenant_id,
    customer_id,valid_from,valid_to
);
```

Không đặt `CHECK(valid_from < valid_to)` trong bảng **landing/profile fixture**, vì chính bài cần giữ các bản ghi xấu V07/V11/V12 để chẩn đoán. Trong bảng **curated production**, nên chặn bounds không hợp lệ sau khi đã phân tuyến quarantine; yêu cầu đầy đủ và source schema có thể cần constraints riêng. Chọn `timestamptz` để so instant, hiển thị theo timezone nghiệp vụ khi cần.

### 4.2. Nạp snapshot đã xác minh và 12 versions

```sql
INSERT INTO dq_temporal.reference_snapshots (
    reference_snapshot_id,sealed,verified,
    expected_version_count,sealed_at,verified_at
)
VALUES (
    'REF-TIERS-S1',true,true,12,
    '2026-12-16 11:00+07',
    '2026-12-16 11:10+07'
);

INSERT INTO dq_temporal.customer_tier_history (
    tenant_id,customer_id,reference_snapshot_id,
    version_id,tier,valid_from,valid_to,source_revision
)
VALUES
('T1','C01','REF-TIERS-S1','V01','BRONZE',
 '2026-12-01 00:00+07','2026-12-05 00:00+07',1),
('T1','C01','REF-TIERS-S1','V02','SILVER',
 '2026-12-05 00:00+07','2026-12-08 00:00+07',1),
('T1','C01','REF-TIERS-S1','V03','GOLD',
 '2026-12-07 12:00+07','2026-12-10 00:00+07',1),
('T1','C01','REF-TIERS-S1','V04','PLATINUM',
 '2026-12-11 00:00+07','2026-12-15 00:00+07',1),
('T1','C01','REF-TIERS-S1','V05','VIP',
 '2026-12-15 00:00+07',NULL,1),
('T1','C02','REF-TIERS-S1','V06','NEW',
 '2026-12-01 00:00+07','2026-12-04 00:00+07',1),
('T1','C02','REF-TIERS-S1','V07','BAD',
 '2026-12-04 00:00+07','2026-12-04 00:00+07',1),
('T1','C02','REF-TIERS-S1','V08','ACTIVE',
 '2026-12-04 00:00+07','2026-12-09 00:00+07',1),
('T1','C02','REF-TIERS-S1','V09','LOYAL',
 '2026-12-09 00:00+07',NULL,1),
('T1','C03','REF-TIERS-S1','V10','BASIC',
 '2026-12-03 00:00+07',NULL,1),
('T1','C04','REF-TIERS-S1','V11','BAD',
 '2026-12-12 00:00+07','2026-12-11 00:00+07',1),
('T1','C05','REF-TIERS-S1','V12','BAD',
 NULL,'2026-12-12 00:00+07',1);
```

PostgreSQL chấp nhận literal string của các cột `timestamptz` theo kiểu cột đích. Thực hành này chỉ nên chạy **một lần trên schema trống**: nếu chạy lại INSERT, primary key sẽ chặn thay vì âm thầm ghi đè; reset môi trường thử nghiệm theo quyền cho phép, không xóa dữ liệu không thuộc fixture.

### 4.3. Bảng events có source sequence và first arrival

```sql
CREATE TABLE dq_temporal.source_events (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    customer_id text NOT NULL,
    source_sequence bigint NOT NULL
        CHECK (source_sequence > 0),
    source_revision bigint NOT NULL
        CHECK (source_revision >= 1),
    event_at timestamptz NOT NULL,
    first_ingested_at timestamptz NOT NULL,
    payload_hash text NOT NULL,
    PRIMARY KEY (tenant_id,source_system,event_id),
    UNIQUE (
        tenant_id,source_system,customer_id,
        source_sequence
    )
);

CREATE INDEX events_business_order_idx
ON dq_temporal.source_events (
    tenant_id,source_system,customer_id,
    source_sequence,event_id
);

CREATE INDEX events_first_ingest_idx
ON dq_temporal.source_events (
    tenant_id,source_system,customer_id,
    first_ingested_at,event_id
);
```

`source_sequence` ở đây là thứ tự riêng cho mỗi customer aggregate; trong hệ thật, source sequence có thể được cấp **theo Kafka partition/CDC table/log**, không phải theo customer. Phải dùng namespace/order contract thực; không tự tạo unique constraint sai grain. Có thể có nguồn cho phép nhiều events một sequence (cùng transaction), khi đó contract cần thêm tie-breaker/chỉ số con trước khi dùng LAG.

### 4.4. Nạp 13 events

```sql
INSERT INTO dq_temporal.source_events (
    tenant_id,source_system,event_id,customer_id,
    source_sequence,source_revision,
    event_at,first_ingested_at,payload_hash
)
VALUES
('T1','ORDERS_A','E01','C01',1,1,
 '2026-12-04 10:00+07','2026-12-04 10:03+07','hash-E01'),
('T1','ORDERS_A','E02','C01',2,1,
 '2026-12-05 00:00+07','2026-12-05 00:02+07','hash-E02'),
('T1','ORDERS_A','E03','C01',3,1,
 '2026-12-07 18:00+07','2026-12-07 18:10+07','hash-E03'),
('T1','ORDERS_A','E04','C01',4,1,
 '2026-12-08 00:00+07','2026-12-08 00:04+07','hash-E04'),
('T1','ORDERS_A','E05','C01',5,1,
 '2026-12-10 06:00+07','2026-12-10 06:25+07','hash-E05'),
('T1','ORDERS_A','E06','C01',6,1,
 '2026-12-11 00:00+07','2026-12-11 00:01+07','hash-E06'),
('T1','ORDERS_A','E07','C01',7,1,
 '2026-12-15 00:00+07','2026-12-15 00:01+07','hash-E07'),
('T1','ORDERS_A','E11','C01',8,1,
 '2026-12-12 12:00+07','2026-12-16 10:00+07','hash-E11'),
('T1','ORDERS_A','E12','C01',9,1,
 '2026-12-15 00:00+07','2026-12-15 00:04+07','hash-E12'),
('T1','ORDERS_A','E08','C02',1,1,
 '2026-12-04 00:00+07','2026-12-04 00:05+07','hash-E08'),
('T1','ORDERS_A','E13','C02',2,1,
 '2026-12-04 00:00+07','2026-12-04 00:06+07','hash-E13'),
('T1','ORDERS_A','E09','C02',3,1,
 '2026-12-09 00:00+07','2026-12-09 00:02+07','hash-E09'),
('T1','ORDERS_A','E10','C03',1,1,
 '2026-12-06 06:00+07','2026-12-06 06:08+07','hash-E10');
```

`hash-Exx` chỉ là nhãn giả minh họa, **không phải cryptographic evidence**. Production cần digest từ canonical payload, provenance/source revision và ACL/retention. Dữ liệu fixture không có duplicate transport deliveries; khi triển khai thực tế, nên lưu `raw_deliveries` riêng và chọn first-arrival của authoritative logical event trước khi đo timeliness/sequence.

### 4.5. Kiểm số hàng và phạm vi snapshot

```sql
SELECT
    (SELECT COUNT(*)
     FROM dq_temporal.customer_tier_history
     WHERE reference_snapshot_id='REF-TIERS-S1')
        AS reference_rows,
    (SELECT expected_version_count
     FROM dq_temporal.reference_snapshots
     WHERE reference_snapshot_id='REF-TIERS-S1')
        AS expected_reference_rows,
    (SELECT COUNT(*)
     FROM dq_temporal.source_events
     WHERE tenant_id='T1' AND source_system='ORDERS_A')
        AS observed_events;
```

Kỳ vọng: `reference_rows=12,expected_reference_rows=12,observed_events=13`. **COUNT=12** chỉ kiểm phạm vi số lượng, không tự chứng minh 12 versions là đúng business truth; source snapshot verified trong fixture là giả định có proof. Để xác nhận expected event completeness, cần event/sequence manifest độc lập chưa được cung cấp trong phần này.

## 5. Kiểm tra đầu/cuối khoảng trước khi sử dụng cửa sổ

### 5.1. Phân loại bounds bằng CASE rõ ba trạng thái

```sql
SELECT
    tenant_id,customer_id,version_id,tier,
    valid_from,valid_to,
    CASE
      WHEN valid_from IS NULL
        THEN 'MISSING_START'
      WHEN valid_to IS NOT NULL
       AND valid_to < valid_from
        THEN 'REVERSED_INTERVAL'
      WHEN valid_to IS NOT NULL
       AND valid_to = valid_from
        THEN 'EMPTY_INTERVAL'
      ELSE 'VALID_INTERVAL'
    END AS bounds_result
FROM dq_temporal.customer_tier_history
WHERE reference_snapshot_id='REF-TIERS-S1'
ORDER BY customer_id,version_id;
```

Kết quả:

```text
V07  EMPTY_INTERVAL
V11  REVERSED_INTERVAL
V12  MISSING_START
9 other versions  VALID_INTERVAL
```

Việc `valid_to IS NULL` là `VALID_INTERVAL` trong fixture dựa trên quy ước mở tới tương lai. Với hệ khác, NULL có thể là “chưa biết ngày kết thúc” → cần U thay vì coi open-ended; không hardcode ý nghĩa mà thiếu data contract.

### 5.2. Một SELECT tổng hợp đồng thời nhiều tình huống

```sql
SELECT
    COUNT(*) AS total_versions,
    COUNT(*) FILTER (
        WHERE valid_from IS NULL
    ) AS missing_start,
    COUNT(*) FILTER (
        WHERE valid_from IS NOT NULL
          AND valid_to IS NOT NULL
          AND valid_to < valid_from
    ) AS reversed_intervals,
    COUNT(*) FILTER (
        WHERE valid_from IS NOT NULL
          AND valid_to = valid_from
    ) AS empty_intervals,
    COUNT(*) FILTER (
        WHERE valid_from IS NOT NULL
          AND (valid_to IS NULL OR valid_to > valid_from)
    ) AS eligible_intervals
FROM dq_temporal.customer_tier_history
WHERE reference_snapshot_id='REF-TIERS-S1';
```

Kỳ vọng `12/1/1/1/9` theo thứ tự các cột. Mẫu số bounds validity là **12 versions**; nếu báo đạt, `9/12=75%` trong phạm vi fixture. Không nhầm nó với tỷ lệ sự kiện đã gán đúng tier là `11/13`; đây là **hai grains khác nhau**.

### 5.3. Vì sao phải loại bounds invalid trước LAG/LEAD?

Một khoảng `[04/12,04/12)` có độ dài 0. Nếu cứ đưa nó vào `LAG(valid_to)`, row sau có thể bị coi tiếp giáp dựa vào một interval không tồn tại. Một khoảng ngược có thể tạo gap/overlap giả, và một `valid_from NULL` có thể xếp đầu/cuối tùy `NULLS FIRST/LAST`. Vì vậy:

1. Đếm và lưu riêng **mọi rows invalid**, không xóa/chôn vào `WHERE` không báo.
2. Chỉ đưa **eligible intervals** vào phép phát hiện chồng/gap của các interval có nghĩa.
3. Báo cả `invalid_bounds_count` lẫn `eligible_sequence_tests` và coverage.
4. Nếu nguồn reference chưa sealed, không tuyên bố mọi gap là confirmed business missing.

### 5.4. Range type PostgreSQL: tránh nhầm dấu biên

`tstzrange(start,end,'[)')` biểu diễn đúng khoảng nửa mở, nhưng tạo range từ bounds không hợp lệ cần guard:

```sql
SELECT
    version_id,
    tstzrange(valid_from,valid_to,'[)')
        AS effective_range
FROM dq_temporal.customer_tier_history
WHERE reference_snapshot_id='REF-TIERS-S1'
  AND valid_from IS NOT NULL
  AND (
      valid_to IS NULL
      OR valid_to > valid_from
  )
ORDER BY version_id;
```

Với `valid_to NULL`, range là unbounded upper. Dùng `&&` để kiểm overlap, `@>` để kiểm containment, và có thể dùng GiST/exclusion constraints trên curated data sau khi xử lý conflicts. Nhưng phần trọng tâm bài này là **window functions** vì chúng trả cả vị trí và bối cảnh của vấn đề trong chuỗi.

## 6. LAG, LEAD và ROW_NUMBER: so sánh các phiên bản theo đúng thứ tự

### 6.1. Bước chuẩn bị: chỉ eligible, partition theo entity namespace

```sql
WITH eligible AS (
    SELECT *
    FROM dq_temporal.customer_tier_history
    WHERE reference_snapshot_id='REF-TIERS-S1'
      AND valid_from IS NOT NULL
      AND (valid_to IS NULL OR valid_to > valid_from)
),
sequenced AS (
    SELECT
        e.*,
        ROW_NUMBER() OVER (
            PARTITION BY
                tenant_id,customer_id,reference_snapshot_id
            ORDER BY valid_from,version_id
        ) AS version_position,
        LAG(version_id) OVER (
            PARTITION BY
                tenant_id,customer_id,reference_snapshot_id
            ORDER BY valid_from,version_id
        ) AS previous_version_id,
        LAG(valid_to) OVER (
            PARTITION BY
                tenant_id,customer_id,reference_snapshot_id
            ORDER BY valid_from,version_id
        ) AS previous_valid_to,
        LEAD(version_id) OVER (
            PARTITION BY
                tenant_id,customer_id,reference_snapshot_id
            ORDER BY valid_from,version_id
        ) AS next_version_id,
        LEAD(valid_from) OVER (
            PARTITION BY
                tenant_id,customer_id,reference_snapshot_id
            ORDER BY valid_from,version_id
        ) AS next_valid_from
    FROM eligible AS e
)
SELECT
    customer_id,version_position,
    version_id,valid_from,valid_to,
    previous_version_id,previous_valid_to,
    next_version_id,next_valid_from
FROM sequenced
ORDER BY customer_id,version_position;
```

**PARTITION BY** chia các nhóm cần so sánh. **ORDER BY** quyết định “trước/sau” có nghĩa. `version_id` là tie-breaker ổn định nếu nhiều rows cùng `valid_from`; nhưng một sort deterministic **không** chứng minh hai rows cùng start là hợp lệ, phải kiểm overlap/cardinality riêng.

### 6.2. So cặp liên tiếp để phân loại overlap, touching, gap

```sql
WITH eligible AS (
    SELECT *
    FROM dq_temporal.customer_tier_history
    WHERE reference_snapshot_id='REF-TIERS-S1'
      AND valid_from IS NOT NULL
      AND (valid_to IS NULL OR valid_to > valid_from)
),
with_previous AS (
    SELECT
        e.*,
        LAG(version_id) OVER w AS previous_version_id,
        LAG(valid_to) OVER w AS previous_valid_to
    FROM eligible AS e
    WINDOW w AS (
        PARTITION BY tenant_id,customer_id,
                     reference_snapshot_id
        ORDER BY valid_from,version_id
    )
)
SELECT
    customer_id,version_id,previous_version_id,
    previous_valid_to,valid_from,
    CASE
      WHEN previous_version_id IS NULL
        THEN 'FIRST_INTERVAL'
      WHEN previous_valid_to IS NULL
        THEN 'OVERLAP_WITH_OPEN_END'
      WHEN valid_from < previous_valid_to
        THEN 'OVERLAP'
      WHEN valid_from = previous_valid_to
        THEN 'TOUCHING'
      ELSE 'GAP'
    END AS adjacency_result,
    CASE
      WHEN previous_valid_to IS NOT NULL
       AND valid_from > previous_valid_to
        THEN valid_from - previous_valid_to
    END AS gap_duration,
    CASE
      WHEN previous_valid_to IS NOT NULL
       AND valid_from < previous_valid_to
        THEN previous_valid_to - valid_from
    END AS overlapping_span_to_previous_end
FROM with_previous
ORDER BY customer_id,valid_from,version_id;
```

Kỳ vọng:

| Customer | Current | Previous | Adjacency |
| --- | --- | --- | --- |
| C01 | V01 | — | FIRST_INTERVAL |
| C01 | V02 | V01 | TOUCHING |
| C01 | V03 | V02 | OVERLAP, 12 giờ |
| C01 | V04 | V03 | GAP, 24 giờ |
| C01 | V05 | V04 | TOUCHING |
| C02 | V06 | — | FIRST_INTERVAL |
| C02 | V08 | V06 | TOUCHING |
| C02 | V09 | V08 | TOUCHING |
| C03 | V10 | — | FIRST_INTERVAL |

Đếm: **3 FIRST**, **4 TOUCHING**, **1 OVERLAP**, **1 GAP** trên 9 eligible intervals. Row V07/V11/V12 invalid đã được thống kê riêng, không được bỏ hẳn khỏi quality report.

### 6.3. Khác biệt giữa LAG và LEAD

`LAG(valid_to)` hỏi “phiên bản ngay trước kết thúc khi nào?”, `LEAD(valid_from)` hỏi “phiên bản ngay sau bắt đầu khi nào?”. Hai hàm đều là **offset functions**, không tự hiểu miền thời gian của toàn bộ lịch sử.

```sql
WITH eligible AS (
    SELECT *
    FROM dq_temporal.customer_tier_history
    WHERE reference_snapshot_id='REF-TIERS-S1'
      AND valid_from IS NOT NULL
      AND (valid_to IS NULL OR valid_to > valid_from)
)
SELECT
    customer_id,version_id,valid_to,
    LEAD(valid_from) OVER (
        PARTITION BY tenant_id,customer_id,
                     reference_snapshot_id
        ORDER BY valid_from,version_id
    ) AS next_start
FROM eligible
ORDER BY customer_id,valid_from,version_id;
```

Ví dụ V03 có `valid_to=10/12 00:00`, next_start của V04 là `11/12 00:00` → gap. Tuy nhiên **LEAD** chỉ nhìn hàng ngay sau; ở các khoảng lồng nhau, so next_start với valid_to của hàng ngắn có thể tạo gap giả. Cần `running MAX` (mục 7) nếu không có guarantee về non-nested histories.

### 6.4. Đừng thay ORDER BY một cách vô thức

Đối với interval checks, `ORDER BY valid_from,version_id` hợp lý. `ORDER BY valid_to` có thể đặt open-ended NULL hoặc những intervals nested ở vị trí bất thường, khiến previous/next không tương ứng tiến trình bắt đầu. Đối với event sequence, `ORDER BY source_sequence` khác `ORDER BY event_at`; phải xác định câu hỏi đang kiểm **thứ tự nào**.

## 7. Kiểm overlap/gap bền vững bằng running MAX của đầu phải

### 7.1. Vì sao LAG đơn giản có thể bỏ sót overlap?

Giả sử cùng customer có ba khoảng hợp lệ:

```text
A [Dec 01, Dec 10)
B [Dec 02, Dec 03)
C [Dec 05, Dec 06)
```

Khi sắp theo `valid_from`, với C, `LAG(valid_to)` trả kết thúc của B (Dec03). So C bắt đầu Dec05 với Dec03 sẽ kết luận **gap**. Nhưng A vẫn có hiệu lực tới Dec10, nên **C thực tế overlap với A**. Đây là ví dụ interval lồng nhau, rất dễ làm một kiểm “lân cận” báo sai.

Giải pháp: thay vì chỉ so với row ngay trước, so `valid_from` hiện tại với **giá trị lớn nhất của valid_to của mọi khoảng trước đó**.

### 7.2. SQL running MAX với frame loại trừ row hiện tại

```sql
WITH eligible AS (
    SELECT *
    FROM dq_temporal.customer_tier_history
    WHERE reference_snapshot_id='REF-TIERS-S1'
      AND valid_from IS NOT NULL
      AND (valid_to IS NULL OR valid_to > valid_from)
),
coverage AS (
    SELECT
        e.*,
        MAX(
            COALESCE(
                valid_to,'infinity'::timestamptz
            )
        ) OVER (
            PARTITION BY
                tenant_id,customer_id,reference_snapshot_id
            ORDER BY valid_from,version_id
            ROWS BETWEEN UNBOUNDED PRECEDING
                 AND 1 PRECEDING
        ) AS prior_max_end
    FROM eligible AS e
)
SELECT
    customer_id,version_id,
    valid_from,valid_to,prior_max_end,
    CASE
      WHEN prior_max_end IS NULL
        THEN 'FIRST_INTERVAL'
      WHEN valid_from < prior_max_end
        THEN 'OVERLAP'
      WHEN valid_from = prior_max_end
        THEN 'TOUCHING'
      ELSE 'GAP'
    END AS coverage_relation,
    CASE
      WHEN prior_max_end IS NOT NULL
       AND prior_max_end <> 'infinity'::timestamptz
       AND valid_from > prior_max_end
        THEN valid_from - prior_max_end
    END AS uncovered_duration
FROM coverage
ORDER BY customer_id,valid_from,version_id;
```

Chú ý `ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING`: không tính chính interval hiện tại vào `MAX`, nếu không `valid_to > valid_from` của hiện tại sẽ làm mọi hàng như overlap với chính nó. `COALESCE(valid_to,'infinity')` mã hóa open-ended; khi một interval vô hạn đã xuất hiện trước, mọi interval bắt đầu sau đó đều overlap theo contract, trừ khi nguồn có revision/closure làm thay đổi authoritative history.

### 7.3. Đối soát kết quả từ running MAX

Với fixture, running MAX vẫn trả:

```text
FIRST_INTERVAL=3
TOUCHING=4
OVERLAP=1
GAP=1
eligible_intervals=9
```

Chạy query tổng hợp để tránh đếm bằng mắt:

```sql
WITH eligible AS (
    SELECT *
    FROM dq_temporal.customer_tier_history
    WHERE reference_snapshot_id='REF-TIERS-S1'
      AND valid_from IS NOT NULL
      AND (valid_to IS NULL OR valid_to > valid_from)
),
ordered AS (
    SELECT
        e.*,
        MAX(
            COALESCE(
                valid_to,'infinity'::timestamptz
            )
        ) OVER (
            PARTITION BY tenant_id,customer_id,
                         reference_snapshot_id
            ORDER BY valid_from,version_id
            ROWS BETWEEN UNBOUNDED PRECEDING
                 AND 1 PRECEDING
        ) AS prior_max_end
    FROM eligible AS e
),
classified AS (
    SELECT
        CASE
          WHEN prior_max_end IS NULL THEN 'FIRST_INTERVAL'
          WHEN valid_from < prior_max_end THEN 'OVERLAP'
          WHEN valid_from = prior_max_end THEN 'TOUCHING'
          ELSE 'GAP'
        END AS relation
    FROM ordered
)
SELECT
    relation,COUNT(*) AS interval_rows
FROM classified
GROUP BY relation
ORDER BY relation;
```

Kết quả này là **số interval rows có quan hệ với prior coverage**, không phải số **mọi cặp overlap**. Nếu 10 intervals chồng lên một interval dài, có thể có nhiều pairs overlap hơn số interval rows được gắn nhãn; cần self-join hoặc range overlap enumeration khi mục tiêu là mọi pair.

### 7.4. Đếm tất cả các cặp chồng lấn, không chỉ một cảnh báo trên mỗi row

```sql
WITH eligible AS (
    SELECT *
    FROM dq_temporal.customer_tier_history
    WHERE reference_snapshot_id='REF-TIERS-S1'
      AND valid_from IS NOT NULL
      AND (valid_to IS NULL OR valid_to > valid_from)
)
SELECT
    a.customer_id,
    a.version_id AS left_version,
    b.version_id AS right_version,
    GREATEST(a.valid_from,b.valid_from)
        AS overlap_from,
    LEAST(
        COALESCE(a.valid_to,'infinity'::timestamptz),
        COALESCE(b.valid_to,'infinity'::timestamptz)
    ) AS overlap_to
FROM eligible AS a
JOIN eligible AS b
  ON b.tenant_id=a.tenant_id
 AND b.customer_id=a.customer_id
 AND b.reference_snapshot_id=a.reference_snapshot_id
 AND b.version_id > a.version_id
 AND a.valid_from < COALESCE(
     b.valid_to,'infinity'::timestamptz
 )
 AND b.valid_from < COALESCE(
     a.valid_to,'infinity'::timestamptz
 )
ORDER BY a.customer_id,a.version_id,b.version_id;
```

Fixture có đúng **một cặp** V02/V03. `version_id >` chỉ dùng để mỗi cặp xuất hiện một lần khi version IDs được định nghĩa duy nhất. Với IDs là strings không có thứ tự thời gian vẫn có thể dùng làm deterministic pair comparator, nhưng đừng coi lexical comparison là chronological order. Self-join có thể tốn `O(n²)` cho entity nhiều phiên bản; chạy bounded scope/quarantine hoặc dùng GiST range indexes/optimized interval algorithms trên production.

### 7.5. Trường hợp same start, different end

Nếu một entity có:

```text
A [10:00,12:00)
B [10:00,11:00)
```

`ROW_NUMBER OVER (ORDER BY valid_from,version_id)` vẫn đánh vị trí A/B deterministic, nhưng cả hai cùng hiệu lực từ 10:00 tới 11:00. Running MAX báo overlap cho row thứ hai. Một rule `COUNT(DISTINCT valid_from)=COUNT(*)` cũng phát hiện duplicate start, nhưng **duplicate start không bao trùm tất cả overlap**; intervals có starts khác nhau vẫn có thể chồng.

### 7.6. NULL/∞/open-ended ở khoảng cuối

Trong PostgreSQL, `NULL` của `valid_to` theo contract ví dụ nghĩa là unbounded, không tự là missing data. Đừng tính `valid_to-valid_from` cho unbounded rồi lưu là một khoảng hữu hạn. Nếu cần đo overlap duration, dùng clipping theo business horizon và kiểm overflow/infinite semantics:

```sql
SELECT
    version_id,
    LEAST(
        COALESCE(valid_to,'infinity'::timestamptz),
        '2026-12-16 00:00+07'::timestamptz
    ) AS clipped_end
FROM dq_temporal.customer_tier_history
WHERE reference_snapshot_id='REF-TIERS-S1'
  AND customer_id='C01'
  AND valid_from IS NOT NULL
  AND (valid_to IS NULL OR valid_to > valid_from);
```

Không nên dùng `'9999-12-31'` như “vô hạn” tùy tiện rồi báo duration cực lớn; dữ liệu business thường cần business horizon và source retention policy rõ.

## 8. Gộp coverage thành islands và kiểm khoảng trống trong business horizon

### 8.1. Gap nội bộ khác thiếu coverage đầu/cuối

Nếu lịch sử C03 bắt đầu 03/12, liệu 01/12 và 02/12 có “thiếu” không? Không thể kết luận nếu không biết customer được tạo lúc nào hoặc contract yêu cầu lịch sử từ khi nào. Để đánh giá toàn phạm vi:

```text
required_coverage_horizon(customer,from,to)
  + valid reference intervals
  + source readiness / snapshots
  -> internal gaps
  -> leading gaps
  -> trailing gaps
```

Ví dụ business owner yêu cầu lịch sử C01 phủ toàn bộ `[2026-12-01 00:00+07, 2026-12-16 00:00+07)`. C01 có một gap 10/12 00:00→11/12 00:00; không có leading/trailing gap trong horizon.

### 8.2. Tạo islands từ running coverage

```sql
WITH eligible AS (
    SELECT *
    FROM dq_temporal.customer_tier_history
    WHERE reference_snapshot_id='REF-TIERS-S1'
      AND tenant_id='T1'
      AND customer_id='C01'
      AND valid_from IS NOT NULL
      AND (valid_to IS NULL OR valid_to > valid_from)
),
prior AS (
    SELECT
        e.*,
        MAX(
            COALESCE(
                valid_to,'infinity'::timestamptz
            )
        ) OVER (
            PARTITION BY tenant_id,customer_id,
                         reference_snapshot_id
            ORDER BY valid_from,version_id
            ROWS BETWEEN UNBOUNDED PRECEDING
                 AND 1 PRECEDING
        ) AS prior_max_end
    FROM eligible AS e
),
marked AS (
    SELECT
        *,
        CASE
          WHEN prior_max_end IS NULL
            OR valid_from > prior_max_end
            THEN 1
          ELSE 0
        END AS new_island
    FROM prior
),
numbered AS (
    SELECT
        *,
        SUM(new_island) OVER (
            PARTITION BY tenant_id,customer_id,
                         reference_snapshot_id
            ORDER BY valid_from,version_id
            ROWS BETWEEN UNBOUNDED PRECEDING
                     AND CURRENT ROW
        ) AS island_number
    FROM marked
)
SELECT
    island_number,
    MIN(valid_from) AS covered_from,
    MAX(
        COALESCE(valid_to,'infinity'::timestamptz)
    ) AS covered_to,
    COUNT(*) AS interval_rows
FROM numbered
GROUP BY island_number
ORDER BY island_number;
```

Kết quả:

```text
island 1: [2026-12-01 00:00, 2026-12-10 00:00), 3 rows
island 2: [2026-12-11 00:00, infinity), 2 rows
```

Overlap V02/V03 vẫn thuộc **cùng coverage island**, vì chúng có vùng phủ nối/chồng nhau. Đây là cách kiểm **các đoạn thời gian được phủ**, không phải cách gán tier duy nhất; coverage island tồn tại không có nghĩa không overlap.

### 8.3. Liệt kê gap giữa các islands bằng LEAD

```sql
WITH eligible AS (
    SELECT *
    FROM dq_temporal.customer_tier_history
    WHERE reference_snapshot_id='REF-TIERS-S1'
      AND tenant_id='T1'
      AND customer_id='C01'
      AND valid_from IS NOT NULL
      AND (valid_to IS NULL OR valid_to > valid_from)
),
prior AS (
    SELECT
        e.*,
        MAX(COALESCE(
            valid_to,'infinity'::timestamptz
        )) OVER (
            ORDER BY valid_from,version_id
            ROWS BETWEEN UNBOUNDED PRECEDING
                 AND 1 PRECEDING
        ) AS prior_max_end
    FROM eligible AS e
),
marked AS (
    SELECT
        *,
        CASE
          WHEN prior_max_end IS NULL
            OR valid_from>prior_max_end THEN 1
          ELSE 0
        END AS is_new
    FROM prior
),
numbered AS (
    SELECT
        *,
        SUM(is_new) OVER (
            ORDER BY valid_from,version_id
            ROWS UNBOUNDED PRECEDING
        ) AS group_no
    FROM marked
),
islands AS (
    SELECT
        group_no,
        MIN(valid_from) AS island_from,
        MAX(COALESCE(
            valid_to,'infinity'::timestamptz
        )) AS island_to
    FROM numbered
    GROUP BY group_no
),
following AS (
    SELECT
        group_no,island_to,
        LEAD(island_from) OVER (
            ORDER BY group_no
        ) AS next_island_from
    FROM islands
)
SELECT
    island_to AS gap_from,
    next_island_from AS gap_to,
    next_island_from-island_to AS gap_duration
FROM following
WHERE next_island_from IS NOT NULL
  AND island_to < next_island_from
ORDER BY gap_from;
```

Kỳ vọng **một gap** `[10/12 00:00,11/12 00:00)`, duration **24 giờ**. Query này chỉ tính **gaps giữa islands**, chưa bao gồm thiếu coverage **trước island đầu** hoặc **sau island cuối**; dùng business horizon và source creation/end-of-life contracts để kiểm hai đầu.

### 8.4. Xác minh leading/trailing coverage với horizon

```sql
WITH horizon AS (
    SELECT
      '2026-12-01 00:00+07'::timestamptz
        AS required_from,
      '2026-12-16 00:00+07'::timestamptz
        AS required_to
),
eligible AS (
    SELECT valid_from,valid_to
    FROM dq_temporal.customer_tier_history
    WHERE tenant_id='T1' AND customer_id='C01'
      AND reference_snapshot_id='REF-TIERS-S1'
      AND valid_from IS NOT NULL
      AND (valid_to IS NULL OR valid_to>valid_from)
),
extremes AS (
    SELECT
        MIN(valid_from) AS first_from,
        MAX(COALESCE(
            valid_to,'infinity'::timestamptz
        )) AS last_to
    FROM eligible
)
SELECT
    CASE
      WHEN first_from IS NULL
        THEN 'NO_VALID_HISTORY'
      WHEN first_from > required_from
        THEN 'LEADING_GAP'
      ELSE 'NO_LEADING_GAP'
    END AS leading_result,
    CASE
      WHEN last_to IS NULL
        THEN 'NO_VALID_HISTORY'
      WHEN last_to < required_to
        THEN 'TRAILING_GAP'
      ELSE 'NO_TRAILING_GAP'
    END AS trailing_result
FROM horizon CROSS JOIN extremes;
```

Kết quả: `NO_LEADING_GAP`, `NO_TRAILING_GAP`; **vẫn có internal gap** 24 giờ. Phép `MIN/MAX` alone không đủ để chứng minh liên tục; phải kết hợp island/gap detector.

### 8.5. Không mở rộng generate_series theo mili-giây để kiểm gap

Một cách ngây thơ là sinh một row cho mỗi giây/phút trong nhiều năm rồi LEFT JOIN reference để tìm thời điểm không được phủ. Nó dễ bùng nổ số rows và vẫn có thể bỏ gap nhỏ hơn kích thước bước. **Window/range algebra** phát hiện khoảng chính xác bằng boundaries, không cần enumerate mọi thời điểm. `generate_series` chỉ nên dùng cho monitoring buckets/BI khi granularity được quy định và chi phí được giới hạn.

## 9. As-of temporal JOIN: một sự kiện phải khớp đúng một khoảng hiệu lực

### 9.1. Điều kiện JOIN cho khoảng nửa mở

Khi đánh giá tier của một event, ta dùng **event-time**, không dùng thời điểm job chạy hay thời điểm source đã gửi lại:

```sql
-- Schematic predicate:
event.event_at >= history.valid_from
AND (
    history.valid_to IS NULL
    OR event.event_at < history.valid_to
)
```

Điều kiện `event_at < valid_to` (không dùng `<=`) là then chốt. Với E02 tại đúng 05/12 00:00, V01 đã kết thúc, V02 bắt đầu; E02 chỉ match **V02**. Tương tự E04 đúng 08/12 00:00 không còn match V02, nhưng vẫn thuộc V03 (GOLD).

### 9.2. Truy vấn đủ: giữ cả sự kiện không match và nhiều match

```sql
WITH pinned_snapshot AS (
    SELECT
        reference_snapshot_id,sealed,verified
    FROM dq_temporal.reference_snapshots
    WHERE reference_snapshot_id='REF-TIERS-S1'
),
eligible_history AS (
    SELECT h.*
    FROM dq_temporal.customer_tier_history AS h
    JOIN pinned_snapshot AS s
      USING (reference_snapshot_id)
    WHERE h.valid_from IS NOT NULL
      AND (
          h.valid_to IS NULL
          OR h.valid_to > h.valid_from
      )
),
matches AS (
    SELECT
        e.tenant_id,e.source_system,
        e.event_id,e.customer_id,e.source_sequence,
        e.event_at,
        h.version_id,h.tier
    FROM dq_temporal.source_events AS e
    LEFT JOIN eligible_history AS h
      ON h.tenant_id=e.tenant_id
     AND h.customer_id=e.customer_id
     AND e.event_at >= h.valid_from
     AND (
         h.valid_to IS NULL
         OR e.event_at < h.valid_to
     )
    WHERE e.tenant_id='T1'
      AND e.source_system='ORDERS_A'
),
grouped AS (
    SELECT
        tenant_id,source_system,event_id,customer_id,
        source_sequence,event_at,
        COUNT(version_id) AS matched_versions,
        COALESCE(
            ARRAY_AGG(version_id ORDER BY version_id)
                FILTER (WHERE version_id IS NOT NULL),
            ARRAY[]::text[]
        ) AS matching_version_ids,
        MAX(tier) FILTER (
            WHERE version_id IS NOT NULL
        ) AS example_tier_only_if_unique
    FROM matches
    GROUP BY
        tenant_id,source_system,event_id,customer_id,
        source_sequence,event_at
)
SELECT
    g.event_id,g.customer_id,g.source_sequence,
    g.event_at,g.matched_versions,
    g.matching_version_ids,
    CASE
      WHEN NOT s.sealed OR NOT s.verified
        THEN 'INSUFFICIENT_DATA'
      WHEN g.matched_versions=0
        THEN 'NO_MATCH'
      WHEN g.matched_versions=1
        THEN 'MATCHED'
      ELSE 'AMBIGUOUS'
    END AS asof_result,
    CASE WHEN s.sealed AND s.verified
           AND g.matched_versions=1
        THEN g.example_tier_only_if_unique
    END AS trusted_tier
FROM grouped AS g
CROSS JOIN pinned_snapshot AS s
ORDER BY g.customer_id,g.source_sequence;
```

Nếu pinned snapshot không tồn tại, `CROSS JOIN` với snapshot rỗng sẽ trả **0 output rows**—không phải kết luận mọi events N/A. Production phải có **expected snapshot manifest** từ scheduler/reference owner để phát hiện snapshot missing và trả U/MISSING dependency; không dùng việc query không có row làm PASS. Trong fixture snapshot hiện hữu và verified.

**Vì sao dùng `MAX(tier)`?** Chỉ để lấy một giá trị khi `matched_versions=1`. Nếu có 2 matches, `MAX` sẽ chọn một giá trị ngẫu nhiên theo thứ tự lexical, **không** chọn authoritative reference. Query cố ý không xuất trusted tier khi match count khác 1.

### 9.3. Kết quả as-of expected

```text
E01 C01 -> 1 / V01 / BRONZE
E02 C01 -> 1 / V02 / SILVER
E03 C01 -> 2 / V02,V03 / AMBIGUOUS
E04 C01 -> 1 / V03 / GOLD
E05 C01 -> 0 / [] / NO_MATCH
E06 C01 -> 1 / V04 / PLATINUM
E07 C01 -> 1 / V05 / VIP
E11 C01 -> 1 / V04 / PLATINUM
E12 C01 -> 1 / V05 / VIP
E08 C02 -> 1 / V08 / ACTIVE
E13 C02 -> 1 / V08 / ACTIVE
E09 C02 -> 1 / V09 / LOYAL
E10 C03 -> 1 / V10 / BASIC
```

Tổng `MATCHED=11`, `AMBIGUOUS=1`, `NO_MATCH=1`. Với reference đã sealed và verified theo giả định, E03 là lỗi **ambiguous versioning**, E05 là **uncovered valid-time** theo business requirement. Nếu chưa có proof reference readiness, dùng `INSUFFICIENT_DATA` và escalation/recheck; không kết luận orphan chỉ vì JOIN chưa tìm thấy.

### 9.4. Query scorecard không bị JOIN fanout

```sql
WITH matched AS (
    SELECT
        e.tenant_id,e.source_system,e.event_id,
        COUNT(h.version_id) AS candidate_count
    FROM dq_temporal.source_events AS e
    LEFT JOIN dq_temporal.customer_tier_history AS h
      ON h.reference_snapshot_id='REF-TIERS-S1'
     AND h.tenant_id=e.tenant_id
     AND h.customer_id=e.customer_id
     AND h.valid_from IS NOT NULL
     AND (h.valid_to IS NULL OR h.valid_to>h.valid_from)
     AND e.event_at>=h.valid_from
     AND (h.valid_to IS NULL OR e.event_at<h.valid_to)
    WHERE e.tenant_id='T1'
      AND e.source_system='ORDERS_A'
    GROUP BY e.tenant_id,e.source_system,e.event_id
)
SELECT
    COUNT(*) AS logical_events,
    COUNT(*) FILTER (
        WHERE candidate_count=1
    ) AS matched_exactly_once,
    COUNT(*) FILTER (
        WHERE candidate_count=0
    ) AS unmatched,
    COUNT(*) FILTER (
        WHERE candidate_count>1
    ) AS ambiguous,
    SUM(candidate_count) AS reference_match_instances
FROM matched;
```

Kỳ vọng:

```text
logical_events             = 13
matched_exactly_once       = 11
unmatched                  = 1
ambiguous                  = 1
reference_match_instances  = 13
```

**Trùng hợp dễ đánh lừa:** tổng candidate matches cũng bằng 13 vì E03 có **2** match, E05 có **0**, chúng triệt tiêu nhau. Vì vậy `COUNT(joined rows)` hoặc `SUM(candidate_count)=13` **không chứng minh** mọi event match đúng một lần. Muốn uniqueness phải kiểm cardinality **theo event grain**.

### 9.5. As-of join bằng PostgreSQL range type

Khi đã bỏ invalid bounds:

```sql
WITH eligible AS (
    SELECT
        tenant_id,customer_id,version_id,tier,
        tstzrange(valid_from,valid_to,'[)')
            AS valid_range
    FROM dq_temporal.customer_tier_history
    WHERE reference_snapshot_id='REF-TIERS-S1'
      AND valid_from IS NOT NULL
      AND (valid_to IS NULL OR valid_to>valid_from)
)
SELECT
    e.event_id,
    h.version_id,h.tier
FROM dq_temporal.source_events AS e
LEFT JOIN eligible AS h
  ON h.tenant_id=e.tenant_id
 AND h.customer_id=e.customer_id
 AND h.valid_range @> e.event_at
WHERE e.tenant_id='T1'
  AND e.source_system='ORDERS_A'
ORDER BY e.event_id,h.version_id;
```

`@>` kiểm một instant nằm trong range; `[)` giữ nguyên ý nghĩa biên. Query này trả **14 joined rows** (11 events single-match + 2 rows E03 + 1 outer-join row E05) và **13 actual matched pairs**. Phải group theo event trước khi tính chất lượng; đừng xem 14 joined rows thành 14 business events.

### 9.6. Điều gì xảy ra nếu dùng `<= valid_to`?

Ở E02 đúng 05/12, V01 `valid_to=05/12` và V02 `valid_from=05/12`; `<=` làm E02 match **2 tiers**. E04 và E07/E08/E09 cũng có thể bị nhân ở các ranh giới. Nếu hệ nghiệp vụ dùng interval inclusive khác, phải có quy tắc chuyển đổi ranh giới nhất quán, không tự chọn operator tùy tiện. Với PostgreSQL `timestamptz` chính xác tới microsecond, tránh mẹo “trừ 1 microsecond” khỏi end nếu contract dùng half-open.

## 10. Event-time monotonicity theo source sequence bằng LAG

### 10.1. Điều kiện kiểm được xác định từ business contract

Ở fixture, mỗi customer có `source_sequence=1,2,...` và **event_at phải không giảm** theo sequence. Như vậy:

- `event_at > previous_event_at`: tăng, PASS.
- `event_at = previous_event_at`: **TIE_ALLOWED**, cũng PASS với contract nondecreasing.
- `event_at < previous_event_at`: **REGRESSION**, FAIL nếu source metadata/truth đã verified.
- Không có previous row: **FIRST**, không có cặp để kiểm; không gọi N/A tùy tiện khi expected sequence có thể thiếu ở đầu.

Một source khác có thể cho phép out-of-order event-time vì late business updates/CDC commit order; khi ấy regression không phải FAIL mà có thể là **đặc tính hợp lệ**. Không tái sử dụng rule mà không xét contract nguồn.

### 10.2. SQL theo thứ tự nguồn có tie-breaker

```sql
WITH sorted AS (
    SELECT
        e.*,
        LAG(event_id) OVER w AS previous_event_id,
        LAG(source_sequence) OVER w
            AS previous_sequence,
        LAG(event_at) OVER w
            AS previous_event_at
    FROM dq_temporal.source_events AS e
    WHERE tenant_id='T1'
      AND source_system='ORDERS_A'
    WINDOW w AS (
        PARTITION BY
            tenant_id,source_system,customer_id
        ORDER BY source_sequence,event_id
    )
)
SELECT
    customer_id,event_id,source_sequence,
    event_at,previous_event_id,previous_event_at,
    CASE
      WHEN previous_event_id IS NULL
        THEN 'FIRST_OBSERVED'
      WHEN event_at < previous_event_at
        THEN 'EVENT_TIME_REGRESSION'
      WHEN event_at = previous_event_at
        THEN 'TIE_ALLOWED'
      ELSE 'NONDECREASING'
    END AS sequence_time_result,
    CASE
      WHEN previous_sequence IS NULL THEN NULL
      ELSE source_sequence-previous_sequence
    END AS sequence_step
FROM sorted
ORDER BY customer_id,source_sequence,event_id;
```

Kỳ vọng:

```text
FIRST_OBSERVED: C01/E01, C02/E08, C03/E10 = 3
EVENT_TIME_REGRESSION: C01/E11 seq8 = 1
TIE_ALLOWED: C02/E13 seq2 = 1
NONDECREASING: remaining events = 8
Total = 13
```

E11 seq8 có `event_at=12/12 12:00` sau E07 seq7 tại `15/12 00:00` → một regression. E12 seq9 sau E11 quay lại `15/12` → tăng, không phải “hai regressions”.

### 10.3. Tính độ lớn của regression

```sql
WITH ordered AS (
    SELECT
        tenant_id,source_system,customer_id,
        event_id,source_sequence,event_at,
        LAG(event_at) OVER (
            PARTITION BY
                tenant_id,source_system,customer_id
            ORDER BY source_sequence,event_id
        ) AS previous_event_at
    FROM dq_temporal.source_events
    WHERE tenant_id='T1'
      AND source_system='ORDERS_A'
)
SELECT
    customer_id,event_id,source_sequence,
    previous_event_at,event_at,
    previous_event_at-event_at AS regression_duration
FROM ordered
WHERE previous_event_at IS NOT NULL
  AND event_at < previous_event_at
ORDER BY customer_id,source_sequence;
```

Fixture có E11 regression `15/12 00:00−12/12 12:00 = 2 ngày 12 giờ`. Không dùng `ABS(event_at-previous_event_at)` cho mọi cặp rồi gọi “regression”; phải chọn đúng những cặp giảm.

### 10.4. Sequence gap giữa hai rows quan sát được

```sql
WITH sequenced AS (
    SELECT
        e.*,
        LAG(source_sequence) OVER (
            PARTITION BY
                tenant_id,source_system,customer_id
            ORDER BY source_sequence,event_id
        ) AS previous_sequence
    FROM dq_temporal.source_events AS e
    WHERE e.tenant_id='T1'
      AND e.source_system='ORDERS_A'
)
SELECT
    customer_id,event_id,
    previous_sequence,source_sequence,
    source_sequence-previous_sequence-1
        AS missing_interior_sequence_numbers
FROM sequenced
WHERE previous_sequence IS NOT NULL
  AND source_sequence>previous_sequence+1
ORDER BY customer_id,source_sequence;
```

Fixture trả **0 rows**: các observed sequences mỗi customer liên tục từ 1 đến số hiện có. **Không đủ chứng minh stream đã đầy đủ**: producer có thể có seq10 của C01 chưa tới, hoặc customer khác hoàn toàn không có row. Để kiểm đầu/cuối, cần expected producer sequence range/window manifest và verified cutoff; LAG chỉ thấy **gaps nội bộ giữa records đã nhận**.

### 10.5. Vì sao `ROW_NUMBER()=source_sequence` không đủ cho mọi hệ?

Trong fixture, `source_sequence` bắt đầu từ 1 và không có reset, vì thế `ROW_NUMBER` theo sequence có thể hỗ trợ kiểm liên tục. Nhưng với:

- CDC offset bắt đầu từ 5.000;
- Sequence cấp theo partition/log chứ không theo customer;
- Tombstones/compaction hợp lệ;
- Producer restart/reset được ghi trong epoch;
- Multi-event transaction có sequence chung và suborder;

so `ROW_NUMBER` với source_sequence sẽ báo sai. Cần source namespace, `producer_epoch`, expected start/end/contiguity policy; đừng tự suy producer đã mất message chỉ từ một chênh số.

### 10.6. Sắp theo event-time có thể che regression

```sql
-- Wrong as a proof of monotonicity BY SOURCE SEQUENCE:
SELECT
    event_id,event_at,
    LAG(event_at) OVER (
        PARTITION BY tenant_id,source_system,customer_id
        ORDER BY event_at,event_id
    ) AS previous_event_time
FROM dq_temporal.source_events
WHERE tenant_id='T1'
  AND customer_id='C01';
```

Vì thứ tự đã được **sort theo chính event-time**, bạn gần như luôn thấy `event_at >= LAG(event_at)` trên rows có event-time non-null. Query đó không có khả năng phát hiện E11 đảo event-time **theo source sequence**. Đây là lỗi logic đặc biệt nguy hiểm vì SQL vẫn hợp lệ và dashboard có thể xanh.

## 11. Thứ tự đến và tính kịp thời: hai phép đo khác event-time sequence

### 11.1. Phát hiện vận chuyển đảo thứ tự bằng first arrival

Ta muốn biết **những logical events đến theo thứ tự nào**, không muốn kết luận business event-time được phép/không được phép:

```sql
WITH arriving AS (
    SELECT
        e.*,
        LAG(event_id) OVER w
            AS previous_arrived_event_id,
        LAG(source_sequence) OVER w
            AS previous_arrived_source_sequence
    FROM dq_temporal.source_events AS e
    WHERE e.tenant_id='T1'
      AND e.source_system='ORDERS_A'
    WINDOW w AS (
        PARTITION BY
            tenant_id,source_system,customer_id
        ORDER BY first_ingested_at,event_id
    )
)
SELECT
    customer_id,event_id,source_sequence,
    first_ingested_at,
    previous_arrived_event_id,
    previous_arrived_source_sequence,
    CASE
      WHEN previous_arrived_event_id IS NULL
        THEN 'FIRST_ARRIVAL'
      WHEN source_sequence <
           previous_arrived_source_sequence
        THEN 'ARRIVAL_ORDER_INVERSION'
      ELSE 'ARRIVAL_ORDER_NONDECREASING'
    END AS delivery_order_result
FROM arriving
ORDER BY customer_id,first_ingested_at,event_id;
```

Kỳ vọng **một arrival-order inversion**: E12 seq9 được nhận `15/12 00:04`, E11 seq8 mãi `16/12 10:00` mới đến. Đây là **thông tin độ trễ/out-of-order transport**, không tự là defect của business event. Nếu nguồn sử dụng event-time hoặc sequence ordering guarantees trên partition, policy có thể gắn risk; nếu broker cho at-least-once/reorder, đây là expected behavior cần thiết kế stateful processing.

### 11.2. Tính event-to-first-arrival lag và xử lý clock skew

```sql
SELECT
    customer_id,event_id,event_at,first_ingested_at,
    first_ingested_at-event_at AS arrival_lag,
    CASE
      WHEN first_ingested_at<event_at
        THEN 'CLOCK_INTEGRITY_UNKNOWN'
      WHEN first_ingested_at>
           event_at+INTERVAL '15 minutes'
        THEN 'LATE'
      ELSE 'ON_TIME'
    END AS timeliness_result
FROM dq_temporal.source_events
WHERE tenant_id='T1'
  AND source_system='ORDERS_A'
ORDER BY customer_id,source_sequence;
```

Kết quả **2 LATE**: E05 trễ 25 phút và E11 trễ **3 ngày 22 giờ**. Với các records còn lại, first-arrival lag ≤15 phút. `first_ingested_at<event_at` là tình trạng cần điều tra clock source/timezone/malformed timestamps; đừng dùng `ABS` hoặc cộng độ trễ âm vào nhóm ON_TIME rồi làm đẹp SLO.

### 11.3. Đếm đồng thời các outcomes

```sql
WITH classified AS (
    SELECT
        event_id,
        CASE
          WHEN first_ingested_at<event_at THEN 'U_CLOCK'
          WHEN first_ingested_at>
               event_at+INTERVAL '15 minutes'
            THEN 'F_LATE'
          ELSE 'P_ON_TIME'
        END AS result
    FROM dq_temporal.source_events
    WHERE tenant_id='T1'
      AND source_system='ORDERS_A'
)
SELECT
    COUNT(*) AS arrived_events,
    COUNT(*) FILTER (
        WHERE result='P_ON_TIME'
    ) AS on_time,
    COUNT(*) FILTER (
        WHERE result='F_LATE'
    ) AS late,
    COUNT(*) FILTER (
        WHERE result='U_CLOCK'
    ) AS unknown_clock
FROM classified;
```

Kỳ vọng `13 arrived,11 on_time,2 late,0 unknown_clock`. Tỷ lệ đúng hạn **trong 13 arrived** là `11/13≈84,62%`; **không phải** tỷ lệ trên toàn expected source nếu chưa có event/sequence manifest. Một source không phát event nào thì aggregate trên arrived cũng không có row; cần independent expected windows.

### 11.4. Event-time ties không tự là duplicate events

E08 và E13 của C02 có cùng `event_at=04/12 00:00` nhưng khác event ID và sequence. Với contract nondecreasing, đó là **TIE_ALLOWED**. Ngoài ra E07 và E12 của C01 cùng `event_at=15/12 00:00` dù có E11 seq8 chen giữa—đây là một duplicate timestamp ở group **không liền kề theo source sequence**, nhưng không phải duplicate business event.

```sql
SELECT
    tenant_id,source_system,customer_id,event_at,
    COUNT(*) AS same_time_events,
    ARRAY_AGG(event_id ORDER BY source_sequence,event_id)
        AS event_ids
FROM dq_temporal.source_events
WHERE tenant_id='T1'
  AND source_system='ORDERS_A'
GROUP BY
    tenant_id,source_system,customer_id,event_at
HAVING COUNT(*)>1
ORDER BY customer_id,event_at;
```

Kỳ vọng **hai nhóm trùng event-time**: `C01/E07,E12` và `C02/E08,E13`. Chỉ một nhóm tạo **adjacent tie** theo source sequence; điều đó cho thấy metric “tổng same-timestamp groups” khác metric “adjacent equality”.

### 11.5. ROW_NUMBER và DENSE_RANK không có cùng ý nghĩa

```sql
SELECT
    customer_id,event_id,source_sequence,event_at,
    ROW_NUMBER() OVER (
        PARTITION BY tenant_id,source_system,customer_id
        ORDER BY event_at,event_id
    ) AS chronological_row_number,
    DENSE_RANK() OVER (
        PARTITION BY tenant_id,source_system,customer_id
        ORDER BY event_at
    ) AS distinct_event_time_rank
FROM dq_temporal.source_events
WHERE tenant_id='T1'
  AND source_system='ORDERS_A'
ORDER BY customer_id,event_at,event_id;
```

`ROW_NUMBER` gán vị trí **duy nhất** sau tie-break; `DENSE_RANK` gán **cùng hạng** cho những rows có event_at bằng nhau. Nếu dùng `RANK` sẽ có lỗ hổng số hạng sau ties (1,1,3), còn `DENSE_RANK` không nhảy. Những hàm này hữu ích profiling, nhưng **không chứng minh sự kiện trùng là business duplicate** nếu thiếu stable event identity/source contract.

### 11.6. Không có first arrival nếu chỉ giữ last retry time

Một delivery của event E05 được nhận 10:25 và retry lúc 11:00. Nếu bảng cuối cùng chỉ giữ `MAX(ingested_at)=11:00`, timeliness bị đội lên 60 phút dù lần đầu trễ 25 phút. Cần raw attempt ledger hoặc authoritative `first_ingested_at=MIN(trusted arrivals)` theo cùng logical key/revision, với kiểm uniqueness/conflicts. Với source corrections, first arrival của revision n+1 là một khái niệm khác **first arrival của event gốc**, phải đặt metric rõ.

## 12. Window frames: ROWS, RANGE, LAST_VALUE và tie-breakers

### 12.1. Default frame không luôn giống điều người học kỳ vọng

Trong PostgreSQL, một window có `ORDER BY` và không chỉ định frame thường dùng khung từ đầu partition tới current row và các peers cùng ORDER BY value theo semantics mặc định (RANGE). Vì vậy:

```sql
SELECT
    customer_id,event_id,event_at,
    COUNT(*) OVER (
        PARTITION BY tenant_id,source_system,customer_id
        ORDER BY event_at
    ) AS cumulative_count_with_peers,
    COUNT(*) OVER (
        PARTITION BY tenant_id,source_system,customer_id
        ORDER BY event_at,event_id
        ROWS BETWEEN UNBOUNDED PRECEDING
             AND CURRENT ROW
    ) AS cumulative_count_rows
FROM dq_temporal.source_events
WHERE tenant_id='T1'
  AND source_system='ORDERS_A'
ORDER BY customer_id,event_at,event_id;
```

Ở hai rows có cùng `event_at`, biểu thức thứ nhất có thể cho **cùng cumulative count** bởi peer group, còn thứ hai tăng 1 theo thứ tự deterministic. Không gọi một trong hai sai; chúng trả lời **hai câu hỏi khác nhau**: cộng dồn theo **thời điểm** hay theo **từng row**.

### 12.2. LAG/LEAD không được sửa bằng đổi frame

`LAG` và `LEAD` chọn offset row dựa trên partition/order; chỉ định frame cho `SUM/MAX/LAST_VALUE` mới có ảnh hưởng quan trọng tới range đang aggregate. Đối với regression detection, yếu tố quyết định là `ORDER BY source_sequence,event_id` và correct partition; không có một frame kỳ diệu sửa được việc sort nhầm theo `event_at`.

### 12.3. LAST_VALUE thường gây ngạc nhiên

```sql
SELECT
    customer_id,event_id,source_sequence,event_at,
    LAST_VALUE(event_at) OVER (
        PARTITION BY tenant_id,source_system,customer_id
        ORDER BY source_sequence,event_id
    ) AS last_value_default_frame,
    LAST_VALUE(event_at) OVER (
        PARTITION BY tenant_id,source_system,customer_id
        ORDER BY source_sequence,event_id
        ROWS BETWEEN UNBOUNDED PRECEDING
             AND UNBOUNDED FOLLOWING
    ) AS last_event_time_by_source_sequence
FROM dq_temporal.source_events
WHERE tenant_id='T1'
  AND source_system='ORDERS_A'
ORDER BY customer_id,source_sequence;
```

Biểu thức đầu thường cho **current row’s event_at** vì frame dừng tại current row; nó không phải cuối toàn partition. Biểu thức sau lấy giá trị của **row cuối theo source sequence**. Với C01, cuối theo seq9 là 15/12 00:00, dù một event có first arrival muộn nhất là E11 seq8; thứ tự nào là “cuối” phải được định nghĩa.

### 12.4. Frame và NULL/NaN/unbounded

Với `timestamptz`, đừng trộn NULL start, NULL end, `'infinity'` và event timestamps không thể parse vào cùng phép tính mà không có guard. `NULLS FIRST/LAST` của ORDER BY có thể tác động vị trí row, nhưng **không** biến invalid bounds thành hợp lệ. Một check tốt tách **invalid/missing bounds** rồi mới chạy window trên eligible rows.

### 12.5. Tính deterministic sau khi tie timestamp

`ORDER BY event_at` thiếu tie-breaker không đảm bảo row numbering ổn định giữa các query plans/parallel workers. Dùng stable ID/sequence đã verified:

```sql
ROW_NUMBER() OVER (
    PARTITION BY tenant_id,source_system,customer_id
    ORDER BY event_at,source_sequence,event_id
)
```

Nếu hai source deliveries có cả event_time,source_sequence,event_id giống nhau nhưng payload khác, vấn đề là **source identity/version conflict**; thêm `ctid` làm tie-breaker sẽ khiến kết quả có vẻ deterministic tạm thời nhưng không có business provenance. Phải quarantine conflict theo policy.

### 12.6. Cumulative SUM hoặc số lần lỗi theo chuỗi

```sql
WITH measured AS (
    SELECT
        e.*,
        (
            first_ingested_at >
                event_at+INTERVAL '15 minutes'
        ) AS is_late
    FROM dq_temporal.source_events AS e
    WHERE tenant_id='T1'
      AND source_system='ORDERS_A'
)
SELECT
    customer_id,event_id,source_sequence,is_late,
    SUM(is_late::integer) OVER (
        PARTITION BY tenant_id,source_system,customer_id
        ORDER BY source_sequence,event_id
        ROWS BETWEEN UNBOUNDED PRECEDING
             AND CURRENT ROW
    ) AS cumulative_late_count
FROM measured
ORDER BY customer_id,source_sequence,event_id;
```

Với C01, late count tăng tại E05 và E11. Dùng `ROWS` và tie-breaker giúp mỗi row cập nhật một lần. Đây là metric tích lũy của **observed canonical events**, không tự đo source expected completeness.

## 13. Khoảng hiệu lực, as-of và lịch sử chỉnh sửa: khi nào cần bitemporal?

### 13.1. Valid-time là thời điểm nghiệp vụ đúng; system-time là thời điểm biết

Một business owner sửa V03 ngày 17/12, nói rằng thực tế GOLD chỉ hiệu lực từ 08/12 (thay vì 07/12 12:00). Nếu hệ sửa trực tiếp `valid_from` của V03 và mất bản cũ, báo cáo chạy lại cho **ngày 16/12** có thể khác kết quả lúc đó nhưng không biết vì sao.

Mô hình bitemporal lưu:

```text
valid_from / valid_to:
  business-effective interval

system_from / system_to:
  interval during which this version of knowledge
  was authoritative in the data platform

source revision + correction/approval evidence:
  provenance and authority
```

Một query “tier của E03 theo tri thức tại 16/12” khác “tier của E03 theo sự thật hiện đã hiệu chỉnh ngày 17/12”. Phải chọn **business event-time** và **knowledge as-of** một cách độc lập.

### 13.2. Lược đồ bitemporal minh họa (không thay fixture)

```sql
-- Example design; this table is separate from
-- the fixture and is not populated by this lesson.
CREATE TABLE dq_temporal.tier_bitemporal_example (
    tenant_id text NOT NULL,
    customer_id text NOT NULL,
    version_id text NOT NULL,
    tier text NOT NULL,
    valid_from timestamptz NOT NULL,
    valid_to timestamptz,
    system_from timestamptz NOT NULL,
    system_to timestamptz,
    approved_source_revision bigint NOT NULL,
    evidence_ref text NOT NULL,
    PRIMARY KEY (
        tenant_id,customer_id,version_id,system_from
    ),
    CHECK (valid_to IS NULL OR valid_to>valid_from),
    CHECK (system_to IS NULL OR system_to>system_from)
);
```

Lược đồ ví dụ này **chưa** có exclusion constraints/indexes để ngăn chồng valid-time của active authoritative state. Hệ production cần transactional changes, valid/system range consistency, source revision CAS và audit events; đừng coi DDL trên là triển khai bitemporal hoàn chỉnh.

### 13.3. Hai điều kiện as-of khi cần tái lập knowledge state

```sql
-- Schematic bitemporal WHERE condition:
event_at >= ref.valid_from
AND (ref.valid_to IS NULL OR event_at < ref.valid_to)
AND :knowledge_as_of >= ref.system_from
AND (
    ref.system_to IS NULL
    OR :knowledge_as_of < ref.system_to
)
```

`:knowledge_as_of` là **placeholder tham số SQL**, không phải một cột trong fixture; trong application code hãy bind timestamptz. Còn `event_at` phải từ source event payload có source version/trust. Dùng timestamp job xử lý thay cho event_at có thể ghép event lịch sử với tier hiện tại sai.

### 13.4. Correction làm thay đổi quality outcomes thế nào?

E03 lúc 07/12 18:00 đang match V02+V03 → AMBIGUOUS. Nếu owner chứng minh V03 thực sự chỉ bắt đầu từ 08/12, và sửa authoritative valid interval:

```text
historical report (as-of 16/12):
  E03 -> V02 + V03 -> AMBIGUOUS

corrected report (as-of after approval 17/12):
  E03 -> V02 -> MATCHED

same business event, same event-time
different approved knowledge/source revision
```

Không xóa outcome cũ; ghi **DQ metric revision**, correction reason/evidence và downstream revalidation. E05 gap ngày 10/12 vẫn chưa được sửa bởi điều chỉnh V03 này; không đóng incident “tất cả intervals đã tốt” nếu chưa đối soát hết.

### 13.5. Một nguồn sửa event_at thay vì reference

Nếu E11 có event_at sai và được sửa từ 12/12 lên 15/12 theo chứng từ, **cả** source-sequence monotonicity, as-of reference mapping và historical timeliness có thể đổi. Phải phân biệt:

- Current corrected event-time của revision n+1.
- Original event-time và first-arrival audit.
- Business occurrence truth.
- Event-time order policy và published consumer effects.
- Recompute/retractions từ event version cũ sang mới.

Không xử lý revision n+1 như một logical event mới rồi đếm hai lần; source identity/effect semantics quyết định cách cập nhật.

### 13.6. Khi reference snapshot chưa được chốt

Một lookup trả 0 matches **khi registry CDC đang lag** không đủ kết luận orphan; một lookup trả 2 matches khi nguồn chưa xác minh có thể là conflicting partial snapshots. Trình tự đúng:

1. Xác nhận expected reference partition/keyspace và as-of epoch.
2. Xác nhận sealed/verified snapshot và chính sách source corrections.
3. Chạy bounds/overlap/gap checks trên đúng snapshot.
4. Đánh as-of cardinality theo event-time.
5. Chỉ chuyển U thành FAIL khi có đủ independent proof.

`INSUFFICIENT_DATA` là kết quả đánh giá có ý nghĩa, không phải “đã PASS một phần” hoặc “N/A vì không lookup được”.

## 14. Dữ liệu vắng hẳn và rule không chạy: hàm cửa sổ không tự phát hiện

### 14.1. Giới hạn của LAG khi input thiếu

`LAG(source_sequence)` thấy các gaps **giữa hai rows đã có mặt**. Nó không thấy:

- Source partition mà producer **chưa gửi bất kỳ row nào**.
- Sequence ở **đầu/trailing end** của window chưa có arrival.
- Reference snapshot chưa được CDC seal.
- Một expected check mà DQ evaluator chưa tạo kết quả.
- Consumer chưa nhận corrected version dù source và metric đã PASS.

Vì vậy phải có hệ **expected inventory** bên ngoài bảng observed events. Một pipeline đầy đủ nên có:

```text
producer/source manifest:
  expected partition/window/keyspace/sequence range

reference manifest:
  expected entity/version coverage, readiness and as-of

rule catalog:
  expected rule instances and applicability

actual execution ledger:
  trusted results, versions, run IDs, evidence refs

consumer receipts:
  required consumer IDs, applied generations/checkpoints
```

### 14.2. Minh họa một sequence range có nguồn độc lập

Fixture có C01 seq1..9, C02 seq1..3, C03 seq1. Giả sử producer manifest công bố C01 expected seq1..10, còn dữ liệu quan sát chỉ tới seq9. `LAG` báo **không có internal gap**, nhưng manifest-driven check thấy **seq10 chưa đến**.

```sql
WITH expected_ranges (
    tenant_id,source_system,customer_id,
    first_seq,last_seq
) AS (
    VALUES
      ('T1'::text,'ORDERS_A'::text,'C01'::text,1::bigint,10::bigint),
      ('T1','ORDERS_A','C02',1,3),
      ('T1','ORDERS_A','C03',1,1)
),
observed AS (
    SELECT
        tenant_id,source_system,customer_id,
        COUNT(*) AS observed_sequences,
        MIN(source_sequence) AS first_seen,
        MAX(source_sequence) AS last_seen
    FROM dq_temporal.source_events
    WHERE tenant_id='T1'
      AND source_system='ORDERS_A'
    GROUP BY tenant_id,source_system,customer_id
)
SELECT
    e.customer_id,e.first_seq,e.last_seq,
    COALESCE(o.observed_sequences,0) AS observed_count,
    e.last_seq-e.first_seq+1 AS expected_count,
    e.last_seq-e.first_seq+1
      -COALESCE(o.observed_sequences,0)
        AS count_difference
FROM expected_ranges AS e
LEFT JOIN observed AS o
  ON o.tenant_id=e.tenant_id
 AND o.source_system=e.source_system
 AND o.customer_id=e.customer_id
ORDER BY e.customer_id;
```

Kết quả minh họa:

```text
C01: expected 10, observed 9, count difference 1
C02: expected  3, observed 3, count difference 0
C03: expected  1, observed 1, count difference 0
```

**Quan trọng:** Range ở đây là một **giả định bổ sung cho bài tập**, không phải producer manifest được nạp vào fixture. Để kết luận confirmed missing seq10, production cần manifest sealed/verified, hiểu sequence resets/epochs, valid namespace và due cutoff; trước đó báo `POTENTIALLY_MISSING/INSUFFICIENT_DATA`. Count difference cũng không chứng minh keyspace equality nếu có unexpected sequences hoặc duplicates.

### 14.3. Truy vấn exact expected sequence keys nếu range đã xác minh

Khi contract bảo đảm sequence nguyên liên tục trên phạm vi bounded:

```sql
WITH expected_sequences AS (
    SELECT
        'T1'::text AS tenant_id,
        'ORDERS_A'::text AS source_system,
        'C01'::text AS customer_id,
        g.seq AS source_sequence
    FROM generate_series(1::bigint,10::bigint)
         AS g(seq)
)
SELECT
    e.customer_id,e.source_sequence
FROM expected_sequences AS e
LEFT JOIN dq_temporal.source_events AS o
  ON o.tenant_id=e.tenant_id
 AND o.source_system=e.source_system
 AND o.customer_id=e.customer_id
 AND o.source_sequence=e.source_sequence
WHERE o.event_id IS NULL
ORDER BY e.source_sequence;
```

Kỳ vọng **seq10**. Không materialize `generate_series` hàng tỷ keys vào một query production chỉ để kiểm completeness; dùng sequence set/manifest partitions, range arithmetic và streaming checkpoints có kiểm số lượng/chi tiết theo nhu cầu, với giới hạn tài nguyên.

### 14.4. Expected rule instances và actual results phải tách nguồn

Ví dụ **bổ sung có chủ đích**: tất cả 13 events được yêu cầu chạy hai rule `ASOF_CARDINALITY` và `SEQ_MONOTONIC`, tổng expected=26. Một worker đã ghi 13 receipts ASOF, nhưng thiếu receipt `SEQ_MONOTONIC` của E11:

```sql
WITH rules (rule_id) AS (
    VALUES
      ('ASOF_CARDINALITY'::text),
      ('SEQ_MONOTONIC'::text)
),
expected AS (
    SELECT
        e.tenant_id,e.source_system,e.event_id,
        r.rule_id
    FROM dq_temporal.source_events AS e
    CROSS JOIN rules AS r
    WHERE e.tenant_id='T1'
      AND e.source_system='ORDERS_A'
),
simulated_receipts AS (
    SELECT
        e.tenant_id,e.source_system,e.event_id,
        'ASOF_CARDINALITY'::text AS rule_id
    FROM dq_temporal.source_events AS e
    WHERE e.tenant_id='T1'
      AND e.source_system='ORDERS_A'
    UNION ALL
    SELECT
        e.tenant_id,e.source_system,e.event_id,
        'SEQ_MONOTONIC'::text AS rule_id
    FROM dq_temporal.source_events AS e
    WHERE e.tenant_id='T1'
      AND e.source_system='ORDERS_A'
      AND e.event_id<>'E11'
),
reconciled AS (
    SELECT
        x.event_id,x.rule_id,
        CASE WHEN a.event_id IS NULL
          THEN 'MISSING_RESULT'
          ELSE 'RECEIPT_PRESENT'
        END AS execution_state
    FROM expected AS x
    LEFT JOIN simulated_receipts AS a
      ON a.tenant_id=x.tenant_id
     AND a.source_system=x.source_system
     AND a.event_id=x.event_id
     AND a.rule_id=x.rule_id
)
SELECT
    execution_state,COUNT(*) AS rule_instances
FROM reconciled
GROUP BY execution_state
ORDER BY execution_state;
```

Kết quả: **25 RECEIPT_PRESENT**, **1 MISSING_RESULT**. Nhưng `simulated_receipts` là **fixture giả**, không có outcome/evidence/signature/version; trong production “receipt present” **chưa bằng trusted PASS/FAIL/U/N/A**. Cần actual decision ledger và kiểm payload/source/rule/reference revisions, approved applicability, evaluated_at và commit state. E11 theo direct SQL checker có event-time regression; nếu worker không ghi trusted result thì **execution state của rule E11 là MISSING_RESULT**, không tự gán production result FAIL bằng cách suy hộ.

### 14.5. Phân biệt U và MISSING_RESULT

| Trạng thái | Vì sao xảy ra? | Hành động |
| --- | --- | --- |
| PASS | Có trusted decision đúng snapshot, rule đạt. | Theo dõi coverage và drift. |
| FAIL | Có trusted decision và dữ liệu trái contract. | Remediate source/reference, revalidate. |
| INSUFFICIENT_DATA | Checker đã chạy nhưng thiếu nguồn tham chiếu/manifest/time truth. | Chốt source readiness và recheck cùng scope. |
| NOT_APPLICABLE | Có verified applicability exclusion. | Giữ bằng chứng ngoại lệ, không xem như PASS. |
| MISSING_RESULT | Expected check không có trusted result. | Khôi phục evaluator/collector, retry idempotent. |
| STALE_RESULT | Có row kết quả nhưng source/rule/reference version không khớp. | Re-evaluate theo authoritative versions. |

Tính tỷ lệ P/(P+F) cần ghi kèm **P/F/U/N/A/M expected counts**; tỷ lệ đẹp trên số ít successful checks không chứng minh pipeline đã kiểm đủ. Nếu policy mandatory, source/measurement gaps phải giữ publish gate theo đúng thẩm quyền.

## 15. Kiểm nhiều chiều DQ cùng nhau, nhưng không gộp sai các mẫu số

### 15.1. Một scorecard có ba grains

| Đối tượng | Tập đo | Kết quả fixture |
| --- | --- | --- |
| Reference versions | 12 pinned snapshot rows. | 9 valid bounds; 3 invalid. |
| Reference adjacency | 9 eligible intervals; 6 non-first comparisons. | 4 touching, 1 overlap, 1 gap. |
| Business events as-of | 13 observed logical events. | 11 matched, 1 ambiguous, 1 uncovered. |
| Event monotonicity | 10 non-first observed sequence comparisons. | 1 regression, 1 adjacent tie, 8 increasing. |
| First-arrival timeliness | 13 arrived events. | 11 on time, 2 late. |
| Arrival order | 10 non-first arrived-order comparisons. | 1 inversion, 9 otherwise nondecreasing. |
| Expected sequence coverage | Separate producer manifest required. | Chưa verified; example range in `14.2` is hypothetical. |
| Expected DQ result coverage | Rule inventory/actual ledger. | Example 26/25 receipts only, not trusted results. |

Trong bảng này có **10 non-first sequence comparisons** vì C01=9, C02=3, C03=1 → `(9−1)+(3−1)+(1−1)=10`. Trong 10 đó, `regression=1, tie=1, increasing=8`. Không dùng 13 làm mẫu số của tỷ lệ regression giữa **các cặp liền kề**, trừ khi metric định nghĩa “fraction of all observed events with regression flag” rõ ràng.

### 15.2. Điều kiện ảnh hưởng sang sáu chiều chất lượng

| Chiều DATA_QUALITY | Phép kiểm thời gian/sequence hỗ trợ | Bằng chứng còn thiếu nếu chỉ có window SQL |
| --- | --- | --- |
| Completeness | Expected source sequence/partition và business horizon gaps. | Producer manifest + sealed coverage. |
| Validity | Bounds sane, required timestamps, legal event types, status domains. | Rule/applicability version và business exceptions. |
| Accuracy | Correct business event-time / tier against independent truth. | Authoritative source records và approval. |
| Consistency | Source↔reference version agreement, no contradictory valid intervals. | Pinned CDC/reference snapshot và consumer applied version. |
| Uniqueness | As-of **exactly one** applicable version, duplicate effects/revisions. | Stable logical key, source sequence, effect ledger. |
| Timeliness | First arrival lag, expected due window, metric/consumer freshness. | Clock evidence, source SLAs, expected inventory. |

Một khoảng không chồng **không tự chứng minh accuracy** của tier value. Một event có sequence monotonic **không tự chứng minh completeness** nếu producer còn sequence cuối chưa phát. SQL hỗ trợ phát hiện dấu hiệu, nhưng kết luận DQ cần đủ evidence.

### 15.3. Trạng thái kiểm của interval và as-of không giống nhau

Ví dụ:

```text
V07: INVALID_BOUNDS / FAIL
V11: REVERSED_INTERVAL / FAIL
V12: MISSING_START / FAIL under required-start policy
C01/V03: OVERLAP / FAIL against verified history contract
C01/V04: INTERNAL_GAP / FAIL if continuous history required
E03: AMBIGUOUS_ASOF / FAIL when reference snapshot verified
E05: NO_ASOF_MATCH / FAIL only with coverage requirement
E11: EVENT_TIME_REGRESSION / FAIL under nondecreasing contract
E11: LATE_ARRIVAL / FAIL under 15-minute source rule
E13: EQUAL_TIMESTAMP / PASS under nondecreasing rule
```

Các cờ này không phải độc lập về nguyên nhân: E03 ambiguous do V02/V03 overlap; E05 uncovered do gap. Đừng tạo 4 incidents khác nhau nếu chỉ có một root cause reference, nhưng vẫn giữ observations/rule IDs để biết downstream effects và impacted events.

### 15.4. Một event nhiều FAIL không phải nhiều business events

E11 có:

- `EVENT_TIME_REGRESSION` theo source sequence.
- `LATE_ARRIVAL` theo first ingest threshold.
- `ASOF_MATCHED` với PLATINUM (không phải as-of FAIL).

Nếu thêm `COUNT(*) FILTER (WHERE regression)` và `COUNT(*) FILTER (WHERE late)` rồi cộng, sẽ đếm E11 hai lần khi gọi “distinct bad logical events”. Cần `COUNT(*) FILTER (WHERE regression OR late OR ambiguous_asof OR uncovered)` **trên một row mỗi event** hoặc `COUNT(DISTINCT composite_key)` sau quy tắc aggregation đúng.

### 15.5. Quản lý độ tin cậy, không điền NULL bằng 0 vô điều kiện

Nếu một event bị mất `event_at`, timeliness không thể tính được; đánh `INSUFFICIENT_DATA/TIMESTAMP_MISSING` hoặc FAIL required-timestamp theo policy, **không** biến lag thành 0 và PASS. Nếu reference snapshot chưa có, `COUNT(matches)=0` không chứng minh NO_MATCH; chuyển sang U và recheck. Nếu expected rule result chưa tới, đó là **MISSING_RESULT**, không phải một U có trusted checker outcome.

### 15.6. Ghi metric numerator/denominator/as-of rõ ràng

```yaml
metric_snapshot:
  metric_id: "dq.temporal.asof_unique_match_share"
  metric_definition_version: "temporal-v1"
  source: "ORDERS_A"
  tenant: "T1"
  reference_snapshot_id: "REF-TIERS-S1"
  source_event_scope: "13 observed canonical events"
  as_of_cutoff: "2026-12-16T12:00:00+07:00"
  numerator: 11
  denominator: 13
  value: 0.8461538462
  unit: "ratio"
  unmatched_events: 1
  ambiguous_events: 1
  measurement_state: "COMPLETE_FOR_OBSERVED_SCOPE"
  source_completeness_state: "NOT_ESTABLISHED"
  evidence_ref: "restricted-temporal-run-1"
  metric_revision: 1
```

`11/13≈84,62%` là **unique as-of match share trên observed events**. Nó không nói “84,62% customers correct” hoặc “source đầy đủ 84,62%”, không chứng minh accuracy độc lập và không phải tỷ lệ production. `evidence_ref` là locator giả, không có artifact thật được tạo bởi bài học.

## 16. Performance và thiết kế chỉ mục cho kiểm thời gian

### 16.1. Window functions phải sắp đúng partitions

Với N phiên bản lịch sử, `LAG/LEAD/MAX OVER` thường cần sắp theo `(tenant_id,customer_id,valid_from,version_id)` trong phạm vi snapshot. Khi N lớn hoặc source keys cực lệch, sort và window state có thể spill, làm p95/p99 query tăng. Hãy kiểm **actual plan**, không suy từ cú pháp rằng có đúng một physical scan.

### 16.2. EXPLAIN query mẫu

```sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE, SETTINGS)
WITH eligible AS (
    SELECT *
    FROM dq_temporal.customer_tier_history
    WHERE reference_snapshot_id='REF-TIERS-S1'
      AND valid_from IS NOT NULL
      AND (valid_to IS NULL OR valid_to>valid_from)
)
SELECT
    tenant_id,customer_id,version_id,valid_from,
    MAX(
        COALESCE(valid_to,'infinity'::timestamptz)
    ) OVER (
        PARTITION BY tenant_id,customer_id,
                     reference_snapshot_id
        ORDER BY valid_from,version_id
        ROWS BETWEEN UNBOUNDED PRECEDING
             AND 1 PRECEDING
    ) AS prior_max_end
FROM eligible;
```

Đọc `WindowAgg`, `Sort`/`Incremental Sort`, `Index Scan`, actual rows, shared hit/read, temp read/written, sort memory và execution time. Với **12 rows** của fixture, thời gian chịu overhead nhỏ; không dùng số benchmark vài mili-giây để dự báo billion-row production. Nếu query từ raw snapshot cần canonicalize revisions, chi phí group/dedup trước window cũng phải tính.

### 16.3. Chỉ mục B-tree cho thứ tự

Đã có `customer_tier_temporal_idx` trên `(reference_snapshot_id,tenant_id,customer_id,valid_from,valid_to)`. Vì ORDER BY còn `version_id`, planner có thể cần sort bổ sung; trong môi trường thật cân nhắc chỉ mục theo:

```sql
CREATE INDEX customer_tier_window_order_idx
ON dq_temporal.customer_tier_history (
    reference_snapshot_id,
    tenant_id,customer_id,valid_from,version_id
)
INCLUDE (valid_to,tier);
```

`INCLUDE` có thể giúp index-only reads nếu visibility map và query shape phù hợp, nhưng tăng index size/write cost. Không nhất thiết tạo **cả** hai indexes trên production; so lợi ích/chi phí với workload/optimizer stats rồi chọn. Với window query quét toàn snapshot lớn, sequential scan + sort có thể hợp lý hơn index scan.

### 16.4. Range GiST/exclusion để bảo vệ curated history

PostgreSQL có `tstzrange` và toán tử `&&` cho overlap, `@>` cho containment. Trên curated dataset **đã được valid-bound kiểm** và khi business yêu cầu không có hai active intervals giao nhau cùng entity, có thể thiết kế exclusion constraint:

```sql
-- Design pattern, not executed on the intentionally
-- invalid/overlapping fixture.
-- In an authorized schema, extension btree_gist may
-- be required for scalar equality in GiST:
-- CREATE EXTENSION IF NOT EXISTS btree_gist;
--
-- ALTER TABLE curated_tier_history
-- ADD CONSTRAINT no_entity_valid_overlap
-- EXCLUDE USING gist (
--   tenant_id WITH =,
--   customer_id WITH =,
--   valid_range WITH &&
-- );
```

Nếu bảng lưu nhiều **system-time revisions** cho cùng valid-time, ràng buộc phải áp đúng active authoritative slice hoặc có điều kiện bitemporal; không chặn tất cả historical corrections chỉ vì valid-time có overlap giữa hai knowledge revisions. Gap continuity thường vẫn cần rule/manifest; exclusion chỉ chặn overlaps, không bảo đảm không có gaps.

### 16.5. Temporal JOIN không được multiply source rows

Nếu E03 có 2 matches, query:

```sql
SELECT SUM(payment_amount)
FROM events e
JOIN customer_tier_history h
  ON temporal_predicate;
```

có thể cộng amount của E03 hai lần. Đây là **anti-pattern khái niệm**, tên bảng/cột không thuộc fixture và predicate chưa định nghĩa; không chạy trực tiếp. Thực thi đúng cần:

1. Xác định source logical key/source revision.
2. Tính candidate matches theo event grain.
3. Chặn/tracing events với count 0 hoặc >1.
4. Chỉ dùng tier cho events có exactly one verified match, hoặc áp business resolution policy có thẩm quyền.
5. Đối soát total source/consumer amounts, không dùng `DISTINCT` trên amounts để chữa fanout.

### 16.6. Partition pruning và dữ liệu có độ lệch

Một tenant có 90% versions hoặc một customer có hàng triệu history rows sẽ tạo hot partition/window. Physical partitioning theo ngày/tenant có thể giúp scan một số business windows, nhưng temporal interval **có thể bắt đầu trong partition cũ và còn hiệu lực sang ngày mới**. Nếu prune chỉ bằng `valid_from BETWEEN query_date_start AND query_date_end`, bạn có thể mất một open-ended interval bắt đầu nhiều năm trước. Cần range overlap/predicate/index hoặc state current snapshot phù hợp.

### 16.7. CTE, window sort reuse và query plan

PostgreSQL optimizer có thể inline CTE trong nhiều trường hợp; `MATERIALIZED` có thể giúp tái sử dụng tính toán nặng hoặc ngăn pushdown, gây temp I/O. Dùng `WINDOW w AS (...)` để giữ cùng partition/order semantics, nhưng không bảo đảm planner chỉ sort một lần với mọi expression. Benchmark repeated queries vs combined flags, kiểm correct outputs/coverage trước rồi xem plan/BUFFERS.

### 16.8. Benchmark đại diện phải gồm các tình huống xấu

| Kịch bản | Vì sao cần |
| --- | --- |
| Millions of entities, ít versions/entity | Kiểm throughput partition/sort tổng. |
| Một entity có millions versions | Kiểm hot key, sort/window memory. |
| Nested overlapping intervals | Chứng minh running MAX đúng hơn LAG đơn giản. |
| Unbounded current versions | Kiểm infinity/NULL semantics và index range. |
| Boundary-heavy event timestamps | Phát hiện dùng `<=` nhầm half-open. |
| Out-of-order and same-time events | Kiểm tie-breaker, event-time vs ingest order. |
| Missing entire source partitions | Chứng minh independent expected inventory. |
| CDC reference correction mid-run | Kiểm pinned snapshot vs mixed versions. |
| Source replay/correction | Kiểm idempotent current state và audit. |
| Rule evaluator timeout | Kiểm expected-vs-actual results, không fake PASS. |
| Concurrent readers/writers | Kiểm MVCC snapshot, P99, lock/temp/cache. |

Một query đạt 100.000 rows/s ở dữ liệu uniform không chứng minh chịu nổi entity quá nóng, reference JOIN fanout hoặc correction/backfill. Ghi CPU, read bytes, temp spill, peak memory, latency p50/p95/p99 và đúng numerator/denominator/as-of.

## 17. Java 17: kiểm độc lập các interval và event order

Một bộ kiểm Java thuần giúp tái hiện logic trên dữ liệu nhỏ và so với PostgreSQL. Đoạn code sau sử dụng **Java 17 tiêu chuẩn**, không truy cập tệp hoặc database, không chạy benchmark production; nó mô phỏng đúng **12 reference versions và 13 events** của fixture. Đối với hệ thật, dữ liệu cần được load từ source đã version hóa, snapshot đã pin và event identity đã dedup; một ví dụ nhỏ không thay QA chuyên sâu.

### 17.1. Mã Java 17 tự chứa có kiểm assertions

```java
import java.time.Duration;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public final class TemporalDqChecks {

    record Reference(
        String customer,
        String version,
        String tier,
        Instant from,
        Instant to
    ) {}

    record Event(
        String id,
        String customer,
        int sourceSequence,
        Instant eventAt,
        Instant firstArrival
    ) {}

    static final class Counts {
        int referenceRows;
        int validIntervals;
        int invalidBounds;
        int firstIntervals;
        int touching;
        int overlap;
        int gap;
        int overlappingPairs;
        int observedEvents;
        int asofExactlyOne;
        int asofAmbiguous;
        int asofNoMatch;
        int eventTimeRegression;
        int adjacentTimeTies;
        int eventTimeIncreasing;
        int firstObserved;
        int arrivalOrderInversions;
        int lateEvents;
        int onTimeEvents;
        int clockUnknown;
    }

    private static Instant t(String iso) {
        return iso == null
            ? null
            : OffsetDateTime.parse(iso).toInstant();
    }

    private static Reference r(
        String customer,String version,String tier,
        String from,String to
    ) {
        return new Reference(
            customer,version,tier,t(from),t(to)
        );
    }

    private static Event e(
        String id,String customer,int sequence,
        String eventAt,String firstArrival
    ) {
        return new Event(
            id,customer,sequence,
            t(eventAt),t(firstArrival)
        );
    }

    private static boolean valid(Reference r) {
        return r.from() != null
            && (
                r.to() == null
                || r.to().isAfter(r.from())
            );
    }

    private static Instant end(Reference r) {
        return r.to() == null
            ? Instant.MAX : r.to();
    }

    private static Instant max(
        Instant a,Instant b
    ) {
        return a == null || b.isAfter(a)
            ? b : a;
    }

    private static void check(
        boolean condition,String name
    ) {
        if (!condition) {
            throw new AssertionError(name);
        }
    }

    private static List<Reference> references() {
        return List.of(
            r("C01","V01","BRONZE",
              "2026-12-01T00:00:00+07:00",
              "2026-12-05T00:00:00+07:00"),
            r("C01","V02","SILVER",
              "2026-12-05T00:00:00+07:00",
              "2026-12-08T00:00:00+07:00"),
            r("C01","V03","GOLD",
              "2026-12-07T12:00:00+07:00",
              "2026-12-10T00:00:00+07:00"),
            r("C01","V04","PLATINUM",
              "2026-12-11T00:00:00+07:00",
              "2026-12-15T00:00:00+07:00"),
            r("C01","V05","VIP",
              "2026-12-15T00:00:00+07:00",
              null),
            r("C02","V06","NEW",
              "2026-12-01T00:00:00+07:00",
              "2026-12-04T00:00:00+07:00"),
            r("C02","V07","BAD",
              "2026-12-04T00:00:00+07:00",
              "2026-12-04T00:00:00+07:00"),
            r("C02","V08","ACTIVE",
              "2026-12-04T00:00:00+07:00",
              "2026-12-09T00:00:00+07:00"),
            r("C02","V09","LOYAL",
              "2026-12-09T00:00:00+07:00",
              null),
            r("C03","V10","BASIC",
              "2026-12-03T00:00:00+07:00",
              null),
            r("C04","V11","BAD",
              "2026-12-12T00:00:00+07:00",
              "2026-12-11T00:00:00+07:00"),
            r("C05","V12","BAD",
              null,
              "2026-12-12T00:00:00+07:00")
        );
    }

    private static List<Event> events() {
        return List.of(
            e("E01","C01",1,
              "2026-12-04T10:00:00+07:00",
              "2026-12-04T10:03:00+07:00"),
            e("E02","C01",2,
              "2026-12-05T00:00:00+07:00",
              "2026-12-05T00:02:00+07:00"),
            e("E03","C01",3,
              "2026-12-07T18:00:00+07:00",
              "2026-12-07T18:10:00+07:00"),
            e("E04","C01",4,
              "2026-12-08T00:00:00+07:00",
              "2026-12-08T00:04:00+07:00"),
            e("E05","C01",5,
              "2026-12-10T06:00:00+07:00",
              "2026-12-10T06:25:00+07:00"),
            e("E06","C01",6,
              "2026-12-11T00:00:00+07:00",
              "2026-12-11T00:01:00+07:00"),
            e("E07","C01",7,
              "2026-12-15T00:00:00+07:00",
              "2026-12-15T00:01:00+07:00"),
            e("E11","C01",8,
              "2026-12-12T12:00:00+07:00",
              "2026-12-16T10:00:00+07:00"),
            e("E12","C01",9,
              "2026-12-15T00:00:00+07:00",
              "2026-12-15T00:04:00+07:00"),
            e("E08","C02",1,
              "2026-12-04T00:00:00+07:00",
              "2026-12-04T00:05:00+07:00"),
            e("E13","C02",2,
              "2026-12-04T00:00:00+07:00",
              "2026-12-04T00:06:00+07:00"),
            e("E09","C02",3,
              "2026-12-09T00:00:00+07:00",
              "2026-12-09T00:02:00+07:00"),
            e("E10","C03",1,
              "2026-12-06T06:00:00+07:00",
              "2026-12-06T06:08:00+07:00")
        );
    }

    public static Counts evaluate(
        List<Reference> references,
        List<Event> events
    ) {
        Counts s = new Counts();
        Map<String,List<Reference>> history =
            new HashMap<>();
        Map<String,List<Event>> eventGroups =
            new HashMap<>();

        for (Reference r : references) {
            s.referenceRows++;
            if (!valid(r)) {
                s.invalidBounds++;
                continue;
            }
            s.validIntervals++;
            history.computeIfAbsent(
                r.customer(),ignored -> new ArrayList<>()
            ).add(r);
        }

        for (List<Reference> group : history.values()) {
            group.sort(
                Comparator.comparing(Reference::from)
                    .thenComparing(Reference::version)
            );
            Instant priorMaxEnd = null;

            for (Reference r : group) {
                if (priorMaxEnd == null) {
                    s.firstIntervals++;
                } else if (r.from().isBefore(priorMaxEnd)) {
                    s.overlap++;
                } else if (r.from().equals(priorMaxEnd)) {
                    s.touching++;
                } else {
                    s.gap++;
                }
                priorMaxEnd = max(priorMaxEnd,end(r));
            }

            // Count ALL overlap pairs; distinct from
            // one flag per row with prior coverage.
            for (int i=0; i<group.size(); i++) {
                for (int j=i+1; j<group.size(); j++) {
                    Reference a=group.get(i);
                    Reference b=group.get(j);
                    if (a.from().isBefore(end(b))
                        && b.from().isBefore(end(a))) {
                        s.overlappingPairs++;
                    }
                }
            }
        }

        for (Event e : events) {
            s.observedEvents++;
            eventGroups.computeIfAbsent(
                e.customer(),ignored -> new ArrayList<>()
            ).add(e);

            int matches=0;
            for (Reference r : history.getOrDefault(
                    e.customer(),List.of())) {
                if (!e.eventAt().isBefore(r.from())
                    && e.eventAt().isBefore(end(r))) {
                    matches++;
                }
            }
            if (matches==0) s.asofNoMatch++;
            else if (matches==1) s.asofExactlyOne++;
            else s.asofAmbiguous++;

            Duration lag=Duration.between(
                e.eventAt(),e.firstArrival()
            );
            if (lag.isNegative()) s.clockUnknown++;
            else if (lag.compareTo(
                    Duration.ofMinutes(15))>0) {
                s.lateEvents++;
            } else {
                s.onTimeEvents++;
            }
        }

        for (List<Event> group : eventGroups.values()) {
            group.sort(
                Comparator.comparingInt(Event::sourceSequence)
                    .thenComparing(Event::id)
            );
            Event previous = null;
            for (Event current : group) {
                if (previous == null) {
                    s.firstObserved++;
                } else if (current.eventAt().isBefore(
                        previous.eventAt())) {
                    s.eventTimeRegression++;
                } else if (current.eventAt().equals(
                        previous.eventAt())) {
                    s.adjacentTimeTies++;
                } else {
                    s.eventTimeIncreasing++;
                }
                previous=current;
            }

            group.sort(
                Comparator.comparing(Event::firstArrival)
                    .thenComparing(Event::id)
            );
            previous=null;
            for (Event current : group) {
                if (previous!=null
                    && current.sourceSequence()
                       <previous.sourceSequence()) {
                    s.arrivalOrderInversions++;
                }
                previous=current;
            }
        }
        return s;
    }

    public static void main(String[] args) {
        Counts s=evaluate(references(),events());
        check(s.referenceRows==12,"reference rows");
        check(s.validIntervals==9,"valid intervals");
        check(s.invalidBounds==3,"invalid bounds");
        check(s.firstIntervals==3,"first interval groups");
        check(s.touching==4,"touching boundaries");
        check(s.overlap==1,"overlap rows");
        check(s.gap==1,"internal gaps");
        check(s.overlappingPairs==1,"overlap pairs");

        check(s.observedEvents==13,"observed events");
        check(s.asofExactlyOne==11,"exact as-of matches");
        check(s.asofAmbiguous==1,"ambiguous as-of");
        check(s.asofNoMatch==1,"unmatched as-of");
        check(s.firstObserved==3,"first per source aggregate");
        check(s.eventTimeRegression==1,"time regression");
        check(s.adjacentTimeTies==1,"adjacent time tie");
        check(s.eventTimeIncreasing==8,"time increases");
        check(s.arrivalOrderInversions==1,"arrival inversion");
        check(s.lateEvents==2,"late events");
        check(s.onTimeEvents==11,"on-time events");
        check(s.clockUnknown==0,"clock integrity");

        System.out.println(
            "reference=12, valid=9, invalid=3"
            + ", overlap=1, gap=1, touching=4"
        );
        System.out.println(
            "events=13, asofMatched=11, asofAmbiguous=1"
            + ", asofNoMatch=1, regression=1"
            + ", tie=1, arrivalInversion=1, late=2"
        );
    }
}
```

### 17.2. Kết quả Java kỳ vọng và giới hạn

```text
reference=12, valid=9, invalid=3, overlap=1, gap=1, touching=4
events=13, asofMatched=11, asofAmbiguous=1,
asofNoMatch=1, regression=1, tie=1,
arrivalInversion=1, late=2
```

**Chương trình chưa được chạy trong bài học**, nên đây là **kết quả kỳ vọng từ fixture và assertions**, không phải log execution. Code dùng `Instant` cho ranh giới và `Instant.MAX` làm sentinel open-ended trong **bộ kiểm huấn luyện**; production cần interval type và retention/horizon policy rõ, không lưu sentinel như một business timestamp thật.

### 17.3. Điều demo đã kiểm và điều production vẫn cần

| Đã có trong code | Chưa có trong demo |
| --- | --- |
| 3 invalid bounds, 9 eligible. | Source reference snapshot signature/approval. |
| Running max cho overlap/gap kể cả nested. | Temporal bitemporal corrections/current revision CAS. |
| Enumerate pairs với n nhỏ. | Scalable interval index thay `O(n²)` pair enumeration. |
| As-of match count 0/1/2+. | Expected reference/keyspace readiness/consumer exposure. |
| Event-time order theo `sourceSequence`. | Per-source epoch/sequence reset/CDC real semantics. |
| Arrival inversion theo firstArrival. | Raw delivery retry ledger và watermark/queue semantics. |
| Timeliness với negative duration flag. | Clock-skew source proof, business calendar/SLA. |
| Assertions trên fixture. | SQL result/evidence ledger comparability and QA coverage. |

### 17.4. Các phản ví dụ thêm để mở rộng test

1. Thêm một khoảng hoàn toàn nằm trong V01; **LAG end** có thể báo gap giả ở interval sau, **running MAX** phải vẫn phân loại đúng.
2. Thêm hai intervals cùng `valid_from`; tie-breaker deterministic nhưng overlap vẫn được phát hiện.
3. Thêm một event tại đúng `valid_to`: previous interval không match; next interval match nếu bắt đầu tại boundary.
4. Thêm event với timestamp giống event trước và sequence mới: nondecreasing PASS, strict-increasing rule sẽ FAIL nếu contract đổi.
5. Thêm source revision n+1 với event-time đã sửa: current metrics phải recalc; old audit giữ nguyên.
6. Thêm arrival trước event-time: phải sinh clock integrity warning, không coi lag âm như thành công.
7. Thêm zero-record expected partition: không được mất expected denominator.
8. Cho reference snapshot unverified: không được giữ trusted NO_MATCH/AMBIGUOUS verdict cũ mà không pin knowledge state.
9. Một source sequence gap ở đầu/trailing end phải hiện khi có verified expected manifest, dù LAG không phát hiện.
10. Inject worker timeout: expected check vẫn có state MISSING_RESULT, không biến thành PASS chỉ vì SQL view có thể tự tính predicate.

## 18. Runbook kiểm tra khoảng hiệu lực và xử lý sự kiện đảo trình tự

### 18.1. Pha A — Xác định contract và nguồn sự thật

1. Xác định `tenant/source/entity key` của reference và event; không so rows từ hai namespaces khác nhau.
2. Chốt contract `[valid_from,valid_to)` hay quy ước khác; quy tắc NULL end và required start.
3. Xác định business expected coverage horizon và lịch sử entity creation/end-of-life.
4. Chọn source reference snapshot/version, CDC watermark, source revision và knowledge as-of.
5. Xác định sequence được cấp theo entity, producer partition hay log epoch; có reset/gap hợp lệ không.
6. Kiểm event-time monotonicity là strict increasing hay nondecreasing, có business exception không.
7. Xác định first-arrival/timeliness threshold và business calendar/timezone.
8. Chốt expected source partition/key inventory, expected rule instances và required consumer scope.

**Đầu ra:** bộ rule có định nghĩa PASS/FAIL/U/N/A/MISSING và mẫu số chuẩn, không chỉ một truy vấn LAG.

### 18.2. Pha B — Chuẩn hóa và quarantine dữ liệu đầu vào

1. Giữ raw deliveries và source correction history; xác định authoritative logical revisions.
2. Phát hiện cùng key+revision nhưng payload variants, quarantine conflict trước khi dedup.
3. Kiểm ISO timestamp parsing, timezone offsets, clock skew và required fields.
4. Phân loại `MISSING_START`, `REVERSED_INTERVAL`, `EMPTY_INTERVAL` trên reference.
5. Chỉ đưa eligible intervals vào window adjacency/coverage checks.
6. Không xóa raw invalid rows khi xây materialized snapshot; giữ trace/evidence refs riêng.
7. Nếu source/reference không đủ chứng cứ readiness, giữ INSUFFICIENT_DATA thay vì FAIL giả.

**Đầu ra:** canonical input theo version có thể audit và danh sách invalid rows có owner.

### 18.3. Pha C — Kiểm intervals

1. `PARTITION BY tenant,entity,snapshot` và `ORDER BY valid_from,version_id`.
2. Dùng `LAG/LEAD` để giải thích các cặp liền kề; gắn labels FIRST/TOUCHING/OVERLAP/GAP.
3. Dùng **running MAX end** với frame `ROWS ... 1 PRECEDING` để chống nested intervals.
4. Khi cần mọi overlap pairs, chạy bounded self-join/range overlap enumeration; không đồng nhất số pair với số flagged rows.
5. Tạo coverage islands bằng cumulative SUM of new-island marks.
6. Dùng LEAD của islands để tìm internal gaps, sau đó so business horizon để tìm leading/trailing gaps.
7. Kiểm start/end boundary events bằng test data tại **đúng** ranh giới.
8. Lưu source reference snapshot, rule definition, cutoff và calculation evidence.

**Đầu ra:** reference temporal consistency report có thể giải thích từng version và khoảng sai.

### 18.4. Pha D — Kiểm events và as-of joins

1. Sort theo **source sequence** để kiểm event-time monotonicity, tie cases và internal sequence gaps.
2. Sort theo **first arrival** để đo out-of-order transport, không gọi đó là business FAIL nếu chưa có contract.
3. Tính first-arrival lateness và clock integrity; giữ original event-time/revision.
4. As-of JOIN events vào pinned eligible reference theo `event_at >= valid_from AND event_at < valid_to`.
5. Group về **một row per logical event**, đếm match cardinality 0,1,>1.
6. Chỉ xuất trusted tier khi match count=1 và reference verified.
7. Kiểm expected event manifests/sequence ranges, không dùng `COUNT(observed)=COUNT(expected)` đơn độc.
8. Đối soát required downstream consumer generations, nhất là nếu metric đã được dùng để tính doanh thu/trạng thái.

**Đầu ra:** từng event có source-time, timeliness, sequence, reference matches và outcome evidence tách biệt.

### 18.5. Pha E — Phân tuyến khắc phục

| Hiện tượng | Owner phù hợp | Hướng xử lý |
| --- | --- | --- |
| Invalid bounds | Reference/producer owner. | Xác minh valid dates, sửa source revision, quarantine curated write. |
| Verified overlap | Reference steward/business owner. | Quyết định đúng hiệu lực, tránh tự chọn lexical MAX tier. |
| Verified internal gap | Reference/source owner. | Bổ sung/sửa coverage theo nguồn sự thật, re-evaluate affected events. |
| Reference U vì snapshot chưa sealed | Registry/CDC owner. | Chốt keyspace/version/as-of, đặt recheck trigger. |
| Event-time regression verified | Producer owner/business analyst. | Kiểm producer sequence, clock, event correction và contract. |
| Arrival inversion | Ingest/stream team. | Đảm bảo reorder buffer/idempotent state, đo backpressure. |
| Late arrival | Producer/ingest owner. | Kiểm source SLA, expected window, retries; giữ historical breach. |
| Missing source sequence tail | Producer/scheduler owner. | Xác minh manifest/epoch/cutoff, yêu cầu replay nếu confirmed. |
| Missing rule result | DQ platform owner. | Retry đúng version, reconcile expected-vs-actual checks. |
| Old consumer generation | Data product/consumer owner. | Rebuild/reconcile/applied checkpoint. |

Không giao nhiệm vụ sửa source truth cho người chỉ sở hữu dashboard chỉ vì họ phát hiện FAIL. Thay đổi có tác động kinh doanh cần approval, source revision và audit. Một remediation hoàn thành ở source không tự bằng end-to-end resolved.

### 18.6. Pha F — Revalidation, closure và phòng ngừa

1. Pin corrected source/reference revision và business/knowledge as-of.
2. Rerun bounds/overlap/gap/island/as-of checks, kiểm expected populations.
3. Rerun event sequence/timeliness; chú ý sửa event_at có thể đổi cả hai.
4. Kiểm rule execution ledger P/F/U/N/A/M và evidence signatures.
5. Kiểm consumer applied versions, set equality và derived outputs đúng.
6. Lưu old failure outcomes, original deadline/SLA breaches và new metric revision.
7. Chỉ đóng incident khi source/measurement/consumer gates phù hợp; waiver có scope, approver, expiry và residual risk nếu cần.
8. Chuyển RCA vào reference contract checks, producer CI tests và monitoring.

**Đầu ra:** vấn đề được đóng vì có chứng cứ mới, không phải vì query về 0 rows sau khi xóa source dữ liệu lỗi.

### 18.7. Bảng báo cáo vận hành mẫu

```yaml
temporal_dq_report:
  service: "DATA_QUALITY"
  source: "ORDERS_A"
  tenant: "T1"
  reference_snapshot: "REF-TIERS-S1"
  reference_sealed: true
  reference_verified: true
  report_cutoff: "2026-12-16T12:00:00+07:00"
  interval_policy: "[from,to), null end = unbounded"
  sequence_policy: "per customer, event_at nondecreasing"
  reference_versions:
    total: 12
    invalid_bounds: 3
    eligible: 9
    touching_relations: 4
    overlap_rows: 1
    internal_gap_rows: 1
  observed_events:
    count: 13
    unique_asof_matches: 11
    ambiguous_asof: 1
    no_asof_match: 1
    source_time_regressions: 1
    adjacent_time_ties: 1
    arrival_inversions: 1
    late_over_15_minutes: 2
  expected_event_source_coverage: "NOT_ESTABLISHED"
  runtime_result_coverage: "NOT_ESTABLISHED"
  evidence_ref: "restricted-temporal-demo-run1"
  audit_revision: 1
```

Các số là **synthetic fixture outputs**, không phải một sự cố production. Source event expected coverage và runtime result coverage còn `NOT_ESTABLISHED` vì bài không có actual producer manifest/worker receipts đã verified. Đừng thay các trường đó bằng `100%` chỉ vì tất cả 13 observed events được query trực tiếp.

## 19. Anti-pattern và những phản ví dụ cần thử trong SQL

### 19.1. Mẫu lệnh sai và hậu quả

| Sai lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| `event_at BETWEEN valid_from AND valid_to` | `BETWEEN` inclusive cả hai đầu, gây double match ở touching boundary. | Dùng `>= valid_from AND < valid_to`. |
| `event_at <= valid_to` | Kéo dài phiên bản tới thời điểm đã hết hiệu lực. | Half-open policy và boundary tests. |
| Chỉ `LAG(valid_to)` cho nested intervals. | So với interval ngắn ngay trước, bỏ interval dài vẫn phủ. | Running MAX prior end. |
| Chỉ `MIN(start),MAX(end)` để kết luận liên tục. | Không thấy internal gaps. | Coverage islands + LEAD/horizon. |
| Cho interval zero-length vào LAG. | Tạo adjacency giả và denominator sai. | Tách bounds invalid trước. |
| `valid_to IS NULL` bị xem luôn là thiếu dữ liệu. | Có thể là open-ended hợp lệ. | Tuân reference contract và null policy. |
| Mặc định NULL là infinity ở mọi nguồn. | Có nguồn dùng NULL nghĩa unknown end. | Source-specific rule/applicability version. |
| `PARTITION BY customer_id` thiếu tenant/source. | Ghép histories khác namespace, tạo false overlap. | Composite business key. |
| `ORDER BY event_at` để kiểm event-time theo source sequence. | Sort theo chính biến đang kiểm che regression. | ORDER BY source_sequence,stable event_id. |
| `ORDER BY ingested_at` rồi coi là business order. | At-least-once/reorder làm lệch. | Tách arrival order vs source order. |
| `ROW_NUMBER ORDER BY timestamp` không tie-break. | Kết quả không ổn định cho đồng thời điểm. | Stable source sequence/event ID. |
| Coi timestamp trùng là duplicate record. | Nhiều events hợp lệ có cùng time. | Stable event/business identity. |
| Dùng `LAST_VALUE` default frame cho cuối partition. | Thường trả current/peer frame, không phải cuối thật. | Explicit UNBOUNDED FOLLOWING. |
| Dùng `ROWS`/`RANGE` thay thế nhau không suy nghĩ. | Peer semantics đổi cumulative totals. | Xác định metric per row vs per timestamp. |
| As-of JOIN xong SUM amount trực tiếp. | Overlap nhân source event và amount. | Match cardinality 0/1/>1 theo event. |
| `MAX(tier)` để chọn khi >1 match. | Chọn lexical value không có business authority. | Block/resolve theo reference owner. |
| `COUNT(joined)==COUNT(source)` nên mọi event đúng. | 2 matches + 0 matches bù nhau. | Per-event cardinality, anti-joins. |
| Không tìm reference nên gọi NOT_APPLICABLE. | Missing data/CDC lag không phải ngoại lệ hợp lệ. | U/readiness evidence hoặc confirmed FAIL theo contract. |
| COUNT observed seq liên tục nên source đủ. | Không thấy trailing/whole partition missing. | Verified expected manifest/epoch. |
| Rule worker timeout nhưng dashboard `COUNT(FAIL)=0`. | Expected checks mất kết quả. | Expected→actual receipts/result coverage. |
| Lấy `ABS(first_ingest-event_at)`. | Clock skew thành positive lag, ẩn nguồn sai. | Tách clock integrity U/failure. |
| Overwrite event-time sau backfill. | Xóa historical timeliness SLA breaches. | Original first arrival + revision ledger. |
| Dùng current tier cho event lịch sử. | Accuracy/consistency sai khi SCD thay đổi. | Pinned valid-time as-of, knowledge as-of. |
| Overwrite source reference correction. | Không tái hiện được báo cáo cũ. | System-time/history/evidence revisions. |
| Enumerate từng mili-giây để tìm gap. | Khối lượng không giới hạn và bỏ gap dưới granularity. | Window/range boundary algebra. |
| Self-join mọi pairs trên millions versions/entity. | `O(n²)` fanout và spill. | Running MAX, range indexes, bounded drill-down. |
| Tuyên bố một SELECT luôn một disk scan. | Sort/window/CTE/joins có thể đọc và spill nhiều. | Actual EXPLAIN/BUFFERS. |
| Tắt DQ gate để throughput tăng. | Đo nhanh nhưng mất source/measurement coverage. | Correctness oracle trước performance. |
| Chỉ lưu PASS rate, bỏ numerator/denominator. | Không audit được U/N/A/M và scope. | Versioned metric/evidence manifests. |

### 19.2. Phản ví dụ A: khoảng lồng nhau

```text
same entity:
A [01,10)
B [02,03)
C [05,06)

for C:
LAG(B.end) = 03 -> would report gap
prior_running_MAX_end = 10 -> correctly report overlap
```

Nếu unit test chỉ dùng intervals không lồng, cả LAG và running MAX có thể cho kết quả giống nhau, che lỗi thiết kế. Thêm trường hợp lồng nhau vào regression suite ngay từ đầu.

### 19.3. Phản ví dụ B: touching không phải overlap

```text
V01 [Dec01,Dec05)
V02 [Dec05,Dec08)
Event at Dec05 00:00

correct:
  V01 not applicable
  V02 applicable
```

Dùng `BETWEEN` hoặc `<= valid_to` sẽ nhân event thành hai candidate matches. Test tại đúng boundary có giá trị hơn chỉ test các events giữa ngày.

### 19.4. Phản ví dụ C: output total cân đối giả

Một event match hai versions, một event không match phiên bản nào. Tổng số matches của hai events vẫn bằng 2, nhưng **0 events có exactly-one match** trong cặp đó. Chỉ kiểm `SUM(match_count)=COUNT(events)` không đủ; cần `COUNT(*) FILTER (WHERE match_count=1)` và số lượng 0/>1.

### 19.5. Phản ví dụ D: late delivery hợp lệ, source ordering không hợp lệ

Một event seq8 đến sau seq9 là arrival inversion. Nhưng event-time regression chỉ có nghĩa FAIL nếu producer contract yêu cầu nondecreasing. Trong fixture hai tín hiệu cùng xảy ra ở E11 nhưng chúng **không đồng nghĩa**; trong streaming system có thể có reorder hợp lệ mà không có timestamp regression, hoặc timestamp regression do source correction dù delivery đúng thứ tự.

### 19.6. Phản ví dụ E: nguồn thiếu, rule pass trên received-only

Producer dự kiến 1.000 events, chỉ gửi 700. Một SQL check trên 700 events trả `COUNT(FAIL)=0` cho interval/sorting. Không thể gọi source quality 100%: 300 events chưa có dữ liệu để kiểm; source completeness cần verified manifest và mandatory-check coverage cần actual decision ledger.

### 19.7. Phản ví dụ F: timezone và DST

Hai strings local `2026-11-01 01:30` ở một vùng có DST fallback có thể đại diện cho **hai instants khác nhau**. Nếu chỉ lưu local timestamp không offset/timezone, việc sort/gap/duration có thể sai. Lưu `timestamptz` hoặc instant + source timezone/offset version, parse ambig local times theo policy. Fixture dùng `+07:00` (Việt Nam) không có DST trong kỳ minh họa, nhưng quy tắc phải mở rộng an toàn cho nhiều nguồn toàn cầu.

### 19.8. Phản ví dụ G: khoảng end unknown và open-ended có nghĩa khác nhau

Hai nguồn cùng dùng `valid_to IS NULL`; nguồn A định nghĩa “còn hiệu lực vô hạn”, nguồn B định nghĩa “chưa xác định ngày kết thúc vì CDC chưa hoàn tất”. Không được dùng một `COALESCE(...,'infinity')` cho cả hai mà không có rule version/readiness. Với B, overlap/gap/as-of chưa đủ evidence, cần U hoặc hold theo contract.

### 19.9. Tách bản sửa có thẩm quyền khỏi sửa để PASS

Khi có overlap V02/V03, một cách làm sai là đổi V03 `valid_from` tùy tiện cho hết overlap, rồi cập nhật dashboard thành PASS. Cách đúng: owner xác nhận effective date từ nguồn có quyền, ghi correction revision, revalidate tất cả affected events, giữ lịch sử outcome và consumer outputs; nếu source truth không rõ, giữ U/escalation. **Không sửa dữ liệu chỉ để làm giảm số FAIL.**

## 20. Bài thực hành có đáp án

### Bài 1 — Ranh giới của khoảng nửa mở

V01 `[01/12 00:00,05/12 00:00)`, V02 `[05/12 00:00,08/12 00:00)`. Một event xảy ra đúng `05/12 00:00`.

**Đáp án:** event **không match V01**, **match V02**, vì lower bound inclusive và upper bound exclusive. Predicate:

```sql
event_at >= valid_from
AND (
    valid_to IS NULL
    OR event_at < valid_to
)
```

Không dùng `BETWEEN` nếu muốn nửa mở. Kiểm đúng boundary là test bắt buộc cho logic as-of.

### Bài 2 — Phân loại invalid interval bounds

Trong 12 reference versions, V07 có from=to; V11 có to<from; V12 thiếu from; các versions còn lại có from<to hoặc open end hợp lệ.

**Đáp án:** total=12, `EMPTY_INTERVAL=1`, `REVERSED_INTERVAL=1`, `MISSING_START=1`, eligible=9. Bounds validity share = `9/12=75%`. Khi source contract coi NULL end là open-ended, V05/V09/V10 được tính eligible; nếu NULL end là unknown thì phải thay policy, không dùng cùng mẫu số/outcome.

### Bài 3 — Đếm adjacency đúng

C01 eligible 5 versions; C02 eligible 3; C03 eligible 1. Có một overlap và một internal gap.

**Đáp án:** total adjacent comparisons = `(5−1)+(3−1)+(1−1)=6`. Trong đó `4 TOUCHING,1 OVERLAP,1 GAP`. Có 3 FIRST rows, tổng labels 9. Các 3 bounds invalid **không** nằm trong window adjacency nhưng vẫn nằm trong bounds quality report.

### Bài 4 — Khi LAG báo gap giả

Các khoảng: A `[01,10)`, B `[02,03)`, C `[05,06)` cùng entity, sắp theo start.

**Đáp án:** C so `LAG(B.end)=03` sẽ tưởng `05>03` → GAP. Nhưng prior running MAX end là 10 từ A → C **OVERLAP**, không phải GAP. Dùng:

```sql
MAX(end_time) OVER (
    PARTITION BY entity_id
    ORDER BY start_time,version_id
    ROWS BETWEEN UNBOUNDED PRECEDING
         AND 1 PRECEDING
) AS prior_max_end
```

Nếu intervals open-ended, thay end bằng sentinel `infinity` **theo source contract**.

### Bài 5 — Tại sao frame không được tính current row?

Người học viết running MAX với `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` rồi so `start < running_max_end` để tìm overlap.

**Đáp án:** current interval có `end>start`, nên nó **tự làm điều kiện overlap thành true**, kể cả khi không có interval trước. Phải kết thúc frame tại `1 PRECEDING`. Khi không có prior row, MAX trả NULL, phân loại FIRST_INTERVAL.

### Bài 6 — Gap C01 tính bao nhiêu giờ?

V03 GOLD kết thúc `10/12 00:00`, V04 PLATINUM bắt đầu `11/12 00:00`.

**Đáp án:** internal gap là `[10/12 00:00,11/12 00:00)`, duration **24 giờ**. Event E05 vào `10/12 06:00` nằm trong gap, nên as-of no match trong verified snapshot. Đừng tự chọn V03 hay V04 để làm report PASS.

### Bài 7 — Coverage islands có bao nhiêu?

C01 có V01/V02/V03 nối/chồng thành vùng `[01/12,10/12)`; V04/V05 nối thành vùng `[11/12,∞)`.

**Đáp án:** **2 islands**, **1 internal gap**; island thứ nhất có 3 interval rows, island thứ hai 2. Dù island đầu là vùng phủ liên tục, vẫn có **overlap giữa V02/V03**. “Coverage liên tục” khác “đúng duy nhất một tier ở mọi thời điểm”.

### Bài 8 — Leading gap có thể kết luận ngay không?

C03 chỉ có V10 bắt đầu 03/12, không có phiên bản trước ngày này.

**Đáp án:** **chưa thể kết luận** thiếu coverage ngày 01–02/12 nếu không có business horizon/creation truth cho C03. Nếu business owner yêu cầu coverage từ 01/12 và snapshot đã verified thì leading gap là 48 giờ. Nếu C03 mới được tạo ngày 03/12 thì không thiếu gì ở trước đó. Hãy phân biệt `INSUFFICIENT_DATA` với confirmed FAIL.

### Bài 9 — As-of match count theo từng event

Tại verified snapshot, E03 vào vùng overlap, E05 vào gap; 11 events còn lại tìm được một tier.

**Đáp án:** 13 events: `matched_exactly_once=11,ambiguous=1,no_match=1`. Tỷ lệ unique match trên observed scope = `11/13≈84,62%`. Đây không phải completeness của source expected events vì chưa có expected event manifest.

### Bài 10 — Tổng số JOIN rows bằng source rows là bẫy gì?

13 observed events, E03 có hai matches, E05 có 0 matches.

**Đáp án:** actual candidate match pairs = `11×1+1×2+1×0=13`, bằng event count **nhưng sai** khi kết luận mọi event có một match. LEFT JOIN trả **14 output rows** vì thêm một NULL-side row cho E05: `11+2+1=14`. Group theo event ID, đếm `COUNT(ref.version_id)` trước khi quyết định.

### Bài 11 — Tiếp giáp chính xác vào 08/12

E04 C01 xảy ra `08/12 00:00`. V02 SILVER kết thúc đúng 08/12; V03 GOLD bắt đầu từ 07/12 12:00 và kết thúc 10/12.

**Đáp án:** E04 chỉ có **V03 GOLD**. V02 không match upper boundary; V03 còn hiệu lực. E03 tại 07/12 18:00 mới có hai matches. Điều này kiểm chính xác predicate `event_at < valid_to`.

### Bài 12 — Sequence monotonicity: regression hay tie?

C01 source seq7 có event-time 15/12 00:00, seq8 event-time 12/12 12:00, seq9 event-time 15/12 00:00. C02 seq1 và seq2 cùng event-time.

**Đáp án:** C01 seq8 **một regression** với độ giảm **2 ngày 12 giờ**; seq9 sau seq8 tăng bình thường. C02 seq2 là **một TIE_ALLOWED** theo contract nondecreasing. Tổng trên 10 cặp non-first: 1 regression, 1 tie, 8 increasing.

### Bài 13 — Arrival inversion khác event-time regression

C01 E12 source seq9 có first ingest `15/12 00:04`; E11 seq8 first ingest `16/12 10:00`.

**Đáp án:** E11 được nhận sau một event có sequence cao hơn, nên **arrival-order inversion=1**. Đây là transport ordering observation; có phải FAIL hay không tùy broker/producer contract. `EVENT_TIME_REGRESSION` của E11 là phép kiểm **khác**, phát hiện bằng `ORDER BY source_sequence`.

### Bài 14 — Timeliness và clock integrity

E05 event `10/12 06:00`, first ingest `06:25`. E11 event `12/12 12:00`, first ingest `16/12 10:00`. Các events khác có lag≤10 phút.

**Đáp án:** E05 late 25 phút, E11 late **94 giờ**; tổng **2 LATE/13 arrived**, còn **11 ON_TIME**, 0 clock UNKNOWN. Tỷ lệ ON_TIME among arrived `11/13≈84,62%`. Nếu có `first_ingest<event_at`, cần kiểm clock nguồn, không gán PASS chỉ vì lag âm.

### Bài 15 — Hai nhóm có cùng timestamp có phải một duplicate?

C01 E07/E12 cùng `event_at` và C02 E08/E13 cùng `event_at`, nhưng IDs/source sequences khác.

**Đáp án:** có **2 groups same-time**. Theo source sequence, chỉ E13 là **adjacent time tie**; E07/E12 không kề vì E11 ở giữa. Timestamp equality không đủ để xác nhận duplicate business event; cần business event key/payload/effect policy.

### Bài 16 — Producer manifest phát hiện gì LAG không thấy?

C01 observed source seq1..9 không gap; giả sử producer manifest verified sau cutoff yêu cầu seq1..10.

**Đáp án:** `LAG` không thấy internal gap, nhưng manifest-driven check thấy **seq10 missing**. Nếu manifest chưa verified, ghi U/provisional và owner kiểm nguồn; đừng bịa confirmed missing. Để kiểm exact, LEFT JOIN expected sequence IDs với observed, còn count difference alone chưa proof all key sets equal.

### Bài 17 — Một missing worker result có nghĩa dữ liệu FAIL?

Trong một bài thử phụ, 13 observed events ×2 rules =26 expected rule instances. 25 receipts được nhận, riêng SEQ_MONOTONIC/E11 bị thiếu.

**Đáp án:** execution coverage `25/26≈96,15%` receipts, `1 MISSING_RESULT`. Không tự đưa missing worker check E11 vào production FAIL dù SQL checker độc lập có thể phát hiện regression. Phải khôi phục/retry đúng source/rule versions và xác minh actual trusted outcome; receipt đơn thuần chưa chứng minh PASS.

### Bài 18 — Bitemporal correction làm thay đổi verdict

Ngày 17/12, source owner xác nhận V03 thực sự bắt đầu 08/12 chứ không phải 07/12 12:00. E03 lúc 07/12 18:00 trước đó match V02+V03.

**Đáp án:** ở knowledge as-of 16/12, E03 là **AMBIGUOUS**; sau approved correction V03 start 08/12, E03 chỉ match V02 → **MATCHED**. Phải ghi reference/source revision, system-time knowledge interval, metric result revision và consumer revalidation. Không overwrite lịch sử để làm biến mất báo cáo FAIL cũ. Gap E05 vẫn tồn tại.

### Bài 19 — SQL performance và tính đúng

Phương án A dùng `LAG(valid_to)` nhanh 120 ms, phương án B running MAX prior end mất 160 ms trên một dataset có intervals lồng nhau; A báo 0 overlap, B báo 20 overlap đã được xác minh.

**Đáp án:** A **sai correctness**, nên không thể gọi nhanh hơn là cải tiến. Cần chọn B hoặc thuật toán/index khác trả đúng, rồi benchmark cùng scope/source snapshot. Đọc `EXPLAIN ANALYZE BUFFERS`, CPU/sort/temp spill và thử skew; không thay thuật toán đúng bằng LAG sai chỉ vì 40 ms.

### Bài 20 — Thiết kế kiểm temporal end-to-end cho DATA_QUALITY

Một nền tảng có nhiều tenants, reference lịch sử SCD2, source events Kafka/CDC, corrections, replay, batch/stream và consumers tài chính. Hãy thiết kế một bộ kiểm thời gian có thể kiểm toán.

**Đáp án gợi ý theo thứ tự triển khai:**

1. **Grain/contract:** xác định tenant, entity, source key, producer sequence/epoch, source revision, event-time và business valid-time.
2. **Range semantics:** khoảng `[from,to)`, NULL/infinity policy, timezone, required start và horizon theo entity lifecycle.
3. **Expected inventories:** producer manifests, reference snapshot seal/readiness và expected rule instances tách khỏi observed rows.
4. **Landing:** giữ raw deliveries, source version conflicts và invalid interval rows; không xóa evidence.
5. **Canonical:** chọn authoritative revision, dedup retries theo stable key, giữ idempotent business effect.
6. **Bounds:** tìm missing/reversed/empty, đúng mẫu số reference versions và reason codes.
7. **Window checks:** LAG/LEAD giải thích adjacency; running MAX chống nested overlap; islands/horizon cho gaps.
8. **As-of:** pinned ref snapshot và event-time half-open join, candidate cardinality 0/1/>1 per logical event.
9. **Sequence:** LAG event_at theo producer order, báo regression/ties/gaps theo business contract; arrival order đo độc lập.
10. **Timeliness:** first ingest vs event/due time, clock integrity, historical late SLA.
11. **Measurement health:** expected vs actual trusted DQ decisions, P/F/U/verified N/A/MISSING/STALE tách biệt.
12. **Metrics:** numerator/denominator/grain/as-of/source/rule/ref versions, evidence refs, source coverage và confidence.
13. **Performance:** B-tree/temporal GiST index, partition pruning đúng intervals, EXPLAIN/BUFFERS, hot keys và spilled windows.
14. **Remediation:** source/reference owner approval, correction version, metric/reprocessing re-evaluation, consumer applied evidence.
15. **Governance:** append-only history, bitemporal knowledge-as-of, waivers có hạn, RCA và rollback khi regression.
16. **Regression tests:** exact boundaries, nested intervals, open-ended, missing source, source seq reset, arrival inversion, clock skew, worker timeout và bitemporal correction.

**Kết luận thực hành:** Hàm cửa sổ phát hiện **quan hệ giữa các bản ghi theo thời gian** rất hiệu quả, nhưng muốn kiểm DATA_QUALITY đúng cần thêm **định nghĩa khoảng, thứ tự có thẩm quyền, expected inventory, nguồn sự thật và bằng chứng theo phiên bản**. Chỉ khi đó kết quả PASS/FAIL/U/N/A/M mới có nghĩa và có thể đối soát.

## 21. Checklist kiểm tra và nguyên tắc cuối bài

### 21.1. Phạm vi và contract

- [ ] Đã xác định business grain `tenant/source/entity/event/version` rõ ràng.
- [ ] Reference snapshot đúng tên/id, sealed/verified, có source as-of và evidence.
- [ ] Source event stream có namespace/producer epoch/sequence policy rõ.
- [ ] Dùng `valid-time` đúng theo business occurrence, không nhầm `system-time`.
- [ ] Khoảng hiệu lực có quy ước `[from,to)` hoặc quy ước khác **được ghi thành contract**.
- [ ] Tính chất `valid_to NULL` được business owner xác minh, không mặc định infinity vô điều kiện.
- [ ] Required coverage horizon có entity lifecycle/activation/deactivation proof.
- [ ] Event-time monotonicity là strict hay nondecreasing theo đúng source contract.
- [ ] Timestamp parsing, timezones/offsets và clock integrity có chính sách kiểm tra.
- [ ] Expected source windows/sequence ranges có nguồn độc lập với observed events.
- [ ] Có expected DQ rule instances/mandatory rules và actual result ledger tách biệt.
- [ ] Không công bố source completeness hoặc data accuracy khi chưa có expected/truth.

### 21.2. SQL kiểm khoảng hiệu lực

- [ ] Kiểm `valid_from IS NULL` và các end bounds rỗng/ngược trước khi dùng window.
- [ ] Báo cả invalid rows lẫn eligible rows, không lọc invalid mà không đếm.
- [ ] `PARTITION BY` gồm tenant/entity/reference snapshot, không trộn namespaces.
- [ ] `ORDER BY valid_from,stable_version_id` có tie-breaker nhất quán.
- [ ] `LAG`/`LEAD` dùng để giải thích cặp liền kề đúng ngữ nghĩa.
- [ ] Nested intervals được kiểm bằng **running MAX prior end**.
- [ ] Running MAX frame kết thúc tại **1 PRECEDING**, không tính current row.
- [ ] Open-ended interval được biểu diễn theo contract với sentinel/range phù hợp.
- [ ] Phân biệt `FIRST_INTERVAL`, `TOUCHING`, `OVERLAP` và `GAP`.
- [ ] Boundary touching không được gán overlap khi dùng `[)`.
- [ ] Internal gaps được liệt kê bằng coverage islands/LEAD, không enumerate toàn time axis.
- [ ] Leading/trailing gaps được đánh giá với independent business horizon.
- [ ] Số overlapping pair và số flagged interval rows có metric names khác nhau.
- [ ] Khi cần range GiST/exclusion, chỉ áp trên curated authoritative slice đúng version.

### 21.3. SQL kiểm sự kiện và temporal JOIN

- [ ] As-of JOIN dùng `event_at >= valid_from AND event_at < valid_to`.
- [ ] Không dùng `BETWEEN` inclusive nếu data contract là half-open.
- [ ] Chỉ join với eligible reference intervals của snapshot có provenance.
- [ ] Sau JOIN phải group về **một row mỗi logical event**, đếm matches 0/1/>1.
- [ ] Chỉ xuất trusted reference value khi đúng một match và evidence đủ.
- [ ] Không chữa multiple matches bằng `MAX(tier)` hoặc `DISTINCT(amount)`.
- [ ] Kiểm tại đúng `valid_from`, `valid_to` và open-ended boundary.
- [ ] `LAG(event_at)` sắp theo **source_sequence**, không sắp theo event_at khi đo regression theo nguồn.
- [ ] Trùng event-time theo sequence được phân loại theo nondecreasing/strict contract.
- [ ] `ROW_NUMBER` có stable tie-breaker; không dùng `ctid` thay business identity.
- [ ] `ROWS`/`RANGE` và `LAST_VALUE` có frame đúng mục đích.
- [ ] Arrival-order inversion được đo theo first ingestion time, không gọi tự động data FAIL.
- [ ] Timeliness dùng first arrival và threshold, không dùng last retry thay thế.
- [ ] Duration âm/clock skew được cách ly hoặc U, không lấy ABS cho đẹp.
- [ ] Internal sequence gaps khác first/trailing missing; có manifest để kiểm đủ nguồn.

### 21.4. Trạng thái, dữ liệu lỗi và giám sát phép đo

- [ ] P/F/U/verified N/A là quality outcomes; MISSING/STALE là collection/execution states.
- [ ] Reference not-ready được đưa vào U/recheck, không coi NO_MATCH=FAIL trước khi đủ proof.
- [ ] Missing source partition không biến mất khỏi denominator source expected.
- [ ] Expected rule instances được LEFT JOIN với trusted actual decisions.
- [ ] Có rule/source/reference versions, evaluated_at, evidence hash/provenance.
- [ ] Dashboard hiển thị numerator/denominator/grain/cutoff, không chỉ %.
- [ ] Distinct bad logical events khác số rule FAIL instances và số alerts.
- [ ] Có false positive/negative review khi kiểm reference/sequence business truth.
- [ ] Owner/reference steward/producer/evaluator/consumer được phân tuyến đúng trách nhiệm.
- [ ] Khắc phục có source revision, reviewer, old/new metric snapshots và revalidation.
- [ ] Bitemporal history giữ được knowledge as-of của báo cáo quá khứ.
- [ ] Historical late SLA breach không bị xóa sau backfill.
- [ ] Corrected source/ref versions được downstream consumer apply và reconcile.
- [ ] Sensitive payload/PII không đưa vào metric labels hay logs rộng quyền.

### 21.5. Hiệu năng, khả năng mở rộng và kiểm thử

- [ ] Benchmark query đọc đúng source/reference snapshots và expected scope.
- [ ] Đã xem `EXPLAIN (ANALYZE, BUFFERS)`, actual rows, Sort, WindowAgg, temp spill.
- [ ] Không khẳng định một SELECT duy nhất luôn là một physical disk scan.
- [ ] Kiểm memory/CPU/I/O/tail latency với hot entities, nested ranges và open ends.
- [ ] Chỉ mục theo partition/order/window có benchmark read **và** write cost.
- [ ] Không prune interval chỉ theo start-time của query window nếu khoảng kéo dài từ trước.
- [ ] Self-join overlap pair có quota/bounded scope, tránh `O(n²)` tự do.
- [ ] SQL và Java 17 dùng cùng event/source/rule contracts và precision/timestamp offsets.
- [ ] Có tests cho missing start, empty/reversed, touching, overlap, nested, gap và horizon.
- [ ] Có tests cho tie timestamp, source regression, arrival inversion, clock skew.
- [ ] Có tests cho reference U, missing source, worker timeout, source correction và replay.
- [ ] Việc nhanh hơn không được đổi match cardinality, mẫu số hoặc evidence coverage.
- [ ] Có run IDs, metric revisions, source/consumer checkpoints và rollback/reopen controls.

### 21.6. Bảy nguyên tắc ghi nhớ

1. **Khoảng hiệu lực phải có hợp đồng ranh giới.** Với `[from,to)`, hai intervals chạm nhau không overlap; dùng `BETWEEN` hay `<=end` sẽ dễ nhân event ở biên.
2. **Hàm cửa sổ trả lời câu hỏi theo PARTITION/ORDER BY.** `LAG` theo `source_sequence` kiểm business monotonicity; `LAG` theo `ingested_at` kiểm quan hệ lúc đến, không thể tráo cho nhau.
3. **LAG liền kề không đủ cho interval lồng nhau.** Running MAX end của các khoảng trước, coverage islands và business horizon giúp phát hiện overlap/gaps đúng và đủ hơn.
4. **Temporal JOIN phải kiểm cardinality theo sự kiện.** Tổng matches bằng tổng events vẫn có thể che một event 2 matches và một event 0 matches; chỉ dùng trusted reference khi đúng một version áp dụng.
5. **Không có row không đồng nghĩa không có vấn đề.** Source/event/reference/rule expected inventories cần độc lập để thấy partitions missing, cuối sequence thiếu hoặc worker không tạo decision.
6. **Event-time, arrival-time và system-time cần provenance và revision.** Sửa nguồn/late replay không được xóa historical DQ FAIL hoặc SLA breach; phải re-evaluate đúng current/knowledge-as-of snapshot.
7. Với **DATA_QUALITY**, triển khai SQL window functions phải phục vụ sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất, kịp thời** bằng các phép đo có mẫu số, nguồn sự thật, bằng chứng và kiểm soát khắc phục; một query hợp cú pháp hoặc chạy nhanh **không thay được chất lượng kết luận nghiệp vụ**.
