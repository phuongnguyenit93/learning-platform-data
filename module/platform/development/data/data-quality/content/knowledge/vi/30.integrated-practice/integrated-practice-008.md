# Kiểm tra dữ liệu đến muộn và tính lũy đẳng khi chạy lại

## Mục tiêu học tập

Trong chương **Thực hành tổng hợp** của dịch vụ **DATA_QUALITY**, một pipeline giao dịch không chỉ cần nhận đủ bản ghi hợp lệ. Nó còn phải bảo đảm rằng sự kiện đến trễ được đưa về **đúng kỳ nghiệp vụ**, các lần giao lại hoặc phát lại **không nhân đôi tác động**, và một bản ghi bị sửa ngầm nhưng giữ nguyên định danh **không bị coi là trùng hợp lệ**. Một báo cáo ngày đã phát hành có thể phải có **phiên bản hiệu chỉnh** nếu sự kiện cũ mới đến.

Bài thực hành đi qua **manifest và profiling → phân định event/arrival time → nhận diện late arrivals → dedup theo logical identity → materialization lũy đẳng → đối soát, phát hành versioned snapshot → giám sát và khắc phục**. Các kiểm soát liên quan trực tiếp sáu chiều DATA_QUALITY: **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**.

Sau bài học, người học có thể:

1. Phân biệt **event time, received/ingestion time, processing time, window closure, watermark, allowed lateness, replay time và publication time**.
2. Xác định **logical event grain**, idempotency key, payload bất biến, source version và correction identity.
3. Phân loại **sự kiện mới đến sau khi kỳ đóng**, **exact redelivery** và **cùng event_id nhưng payload mâu thuẫn**.
4. Kiểm **expected-ID manifest độc lập**, tránh dùng COUNT(actual) làm mẫu số.
5. Đối soát fixture **8 logical events, 12 delivery attempts, 4 exact duplicates, 3 late events** với tổng **62.000 cents**, không tăng khi replay.
6. Tách **kỳ đã qua giờ đóng**, **source snapshot FINAL** và **kỳ đủ bằng chứng để publish**.
7. Tính totals theo UTC event day, tạo correction revision thay vì chuyển giao dịch sang ngày nhận.
8. Dùng **PostgreSQL** để tạo manifest, phân loại attempts, kiểm payload identity, daily aggregates, source gate và retry transaction.
9. Dùng **Java 17** với record/Instant/LocalDate/long cents để mô phỏng process, replay, conflict, late và kiểm golden counts.
10. Thiết kế **transactional inbox, outbox, ACK/checkpoint, quarantine và replay** để không gây external side effects hai lần.
11. Phân tích lỗi do **event_time sai, timezone, TTL ngắn, concurrent consumers, lost event, source chưa FINAL, changed payload và correction**.
12. Tạo dashboard metrics, runbook, bài tập có đáp án và checklist release.

> **Nguyên tắc:** **At-least-once delivery không bắt buộc gây at-least-once business effect.** Idempotency đạt được khi xử lý lại cùng **logical event** mà **trạng thái và tác động nghiệp vụ không đổi**. Một payload mâu thuẫn không thể âm thầm coi là duplicate, còn một correction hợp lệ phải có danh tính/version riêng.

## 1. Hợp đồng nghiệp vụ và grain dữ liệu

### 1.1. Bốn câu hỏi độc lập

| Câu hỏi | Grain | Cách xác minh |
|---|---|---|
| Nguồn gửi đủ chưa? | Expected logical event IDs | Manifest anti-join/set equality |
| Sự kiện đến đúng hạn? | Logical event và event-time window | Event_at, received_at, closure deadline |
| Có xử lý tác động trùng? | Durable event key và business effect | Transactional ledger, replay invariants |
| Số liệu đã phát hành còn đúng? | Event day và report revision | Reconciliation, versioned correction, ack |

**Late arrival** có thể là event mới hợp lệ. **Duplicate delivery** có thể đến đúng hoặc sai hạn nhưng không phải giao dịch mới. **Conflict** là cùng khóa logical event có payload khác nhau. **Correction** là thay đổi nghiệp vụ có version/ID mới, khác conflict.

### 1.2. Các mốc thời gian

Ví dụ một giao dịch xảy ra lúc 23:20 UTC ngày 20/11 nhưng được nhận lúc 05:00 UTC ngày 21/11:

~~~text
event_at                2026-11-20T23:20:00Z
received_at             2026-11-21T05:00:00Z
processing_at           2026-11-21T05:00:10Z
event_day_utc           2026-11-20
window_close_at         2026-11-21T02:00:00Z
ingestion_delay         5 giờ 40 phút
arrival_after_closure   true
~~~

Giao dịch vẫn thuộc **20/11**. Bài này khai báo **closure deadline cố định: 02:00 UTC ngày sau event day**. Watermark của streaming engine là khái niệm liên quan nhưng **không đồng nhất**: watermark thường suy tiến triển event time từ các nguồn/partitions, có idleness, out-of-order policy, triggers và allowed lateness.

### 1.3. Hợp đồng dữ liệu mẫu

~~~text
data_product                payment_settlement_quality
tenant_id                   TENANT_DEMO
source_id                   PAYMENTS_V1
source_snapshot_id          PAY-S1
source_final                true for expected manifest snapshot
logical_event_key           (tenant_id,source_id,event_id)
event_type                  PAYMENT_SETTLED
payload_version             1
event_at                    UTC business time
received_at                 delivery attempt arrival UTC
amount_cents                integer >= 0
currency                    USD (synthetic only)
event_day_utc               UTC date derived from event_at
window_close_at             event_day + 1 day + 02:00 UTC
ingestion_sla               received_at - event_at <= 2 hours
effect_grain                at most one effect per logical event
replay_policy               same key+payload => no new effect
conflict_policy             same key+different payload => HOLD/QUARANTINE
correction_policy           distinct correction ID/target/revision
as_of                       2026-11-21T12:00:00Z
window_rule_version         LATE-WINDOW-V1
~~~

Tất cả là dữ liệu giả, không phải SLA hay dữ liệu tài chính thực. Dùng **integer cents** để tránh sai số floating point. Với nhiều currency, không cộng amounts khác currency vào một metric không có quy tắc chuyển đổi.

### 1.4. Event ID khác delivery attempt ID

- **event_id:** định danh một sự kiện bất biến trong phạm vi tenant/source; ví dụ EV002.
- **attempt_id:** một lần delivery, ví dụ DL02 và DL06 cùng EV002.
- **Broker offset/tag:** tham chiếu transport; không thay event identity khi backfill/republish.
- **Payment/order ID:** một giao dịch có thể có settle, refund, correction là những event khác nhau.
- **Payload signature:** giúp phát hiện inconsistency, không được dùng thay stable event_id hoặc coi hash là chứng cứ duy nhất.
- **Report revision:** phiên bản aggregate được công bố; không được dùng làm input event identity.

Khóa idempotency mẫu là **(tenant_id, source_id, event_id)**. Khi cùng key nhưng amount/event_at/currency/payload_version khác, trả **CONFLICT_SAME_EVENT_ID**, không UPDATE dữ liệu cũ theo thời gian đến.

### 1.5. Maturity khác completeness

**Kỳ đã đóng** nghĩa đã qua giờ closure, **không chứng minh không có event nào tới sau**. **Source snapshot FINAL** là khai báo chốt một extract có manifest, **không chứng minh không bao giờ có correction ở snapshot kế tiếp**. **Checker NOT_RUN/ERROR** không đồng nghĩa zero violations. **Published report** có thể có correction revision và cần giữ bản cũ. Khi có critical event độc lập, có thể phải escalation dù daily aggregate còn HOLD.

## 2. Fixture lịch sử và golden arithmetic

### 2.1. Independent expected manifest tám sự kiện

| Event | Event at UTC | First received UTC | USD | Event day |
|---|---|---|---:|---|
| EV001 | 19/11 09:00 | 19/11 09:10 | 100 | 19/11 |
| EV002 | 19/11 15:00 | 19/11 15:05 | 75 | 19/11 |
| EV003 | 20/11 08:00 | 20/11 08:03 | 125 | 20/11 |
| **EV004** | 19/11 23:30 | 20/11 06:00 | 50 | 19/11 |
| EV005 | 20/11 10:00 | 20/11 10:01 | 80 | 20/11 |
| **EV006** | 20/11 23:20 | 21/11 05:00 | 60 | 20/11 |
| **EV007** | 19/11 18:00 | 21/11 05:30 | 40 | 19/11 |
| EV008 | 21/11 07:00 | 21/11 07:10 | 90 | 21/11 |

Expected IDs **EV001–EV008**, amount **620 USD = 62.000 cents**, logical count **8**. Theo quy tắc late-after-close, **EV004, EV006, EV007** đến sau closure 02:00 UTC của ngày nghiệp vụ.

### 2.2. Mười hai lần giao

| Attempt | Event | Received UTC | Diễn giải |
|---|---|---|---|
| DL01 | EV001 | 19/11 09:10 | FIRST |
| DL02 | EV002 | 19/11 15:05 | FIRST |
| DL03 | EV003 | 20/11 08:03 | FIRST |
| DL04 | EV004 | 20/11 06:00 | FIRST, late-after-close |
| DL05 | EV005 | 20/11 10:01 | FIRST |
| **DL06** | EV002 | 20/11 22:00 | Exact redelivery |
| DL07 | EV006 | 21/11 05:00 | FIRST, late-after-close |
| DL08 | EV007 | 21/11 05:30 | FIRST, late-after-close |
| DL09 | EV008 | 21/11 07:10 | FIRST, window 21/11 open |
| **DL10** | EV004 | 21/11 08:00 | Exact redelivery |
| **DL11** | EV006 | 21/11 09:00 | Exact redelivery |
| **DL12** | EV001 | 21/11 11:00 | Exact redelivery sau 49 giờ 50 phút |

Duplicate giữ nguyên **event_at, amount, currency, payload_version**, chỉ thay attempt_id và received_at. Tất cả 12 attempts đến trước **as_of 21/11 12:00 UTC**. TTL dedup 24 giờ quá ngắn có thể bỏ quên EV001 trước DL12.

### 2.3. Oracle counts và giá trị

~~~text
delivery_attempts       12
logical_events           8
ACCEPT_FIRST             8
EXACT_REDELIVERY         4
identity_conflicts       0
accepted_amount          620 USD / 62000 cents
duplicate_attempt_amount 75 + 50 + 60 + 100 = 285 USD
naive_delivery_sum       905 USD
naive_inflation          285 USD
duplicate_attempt_rate   4/12 = 33.33%
late_unique_event_rate   3/8 = 37.50%
~~~

Mẫu số **duplicate rate là delivery attempts**, còn **late unique rate là logical events**. Không đổi mẫu số mà vẫn giữ tên tỷ lệ.

### 2.4. Aggregate theo event day

| Event day UTC | Accepted events | Count | Amount | Late after close |
|---|---|---:|---:|---|
| 19/11 | EV001,EV002,EV004,EV007 | 4 | **265 USD** | EV004,EV007 |
| 20/11 | EV003,EV005,EV006 | 3 | **265 USD** | EV006 |
| 21/11 | EV008 | 1 | **90 USD** | Chưa có; window còn mở |
| **Tổng** | **8** | **8** | **620 USD** | **3** |

19/11 và 20/11 đã qua closure tại as_of; 21/11 chưa qua closure. Không tự công bố 21/11 FINAL.

### 2.5. Snapshot trước/sau late arrivals

Đến **20/11 23:59 UTC**, chỉ EV001–EV005 nhận lần đầu. Các redelivery trước cutoff bị bỏ trùng:

| Event day | Trước (as-of 20/11 23:59) | Đối soát S1 (as-of 21/11 12:00) | Delta |
|---|---:|---:|---:|
| 19/11 | **225 USD** (EV001,EV002,EV004) | **265 USD** (thêm EV007) | **+40** |
| 20/11 | **205 USD** (EV003,EV005) | **265 USD** (thêm EV006) | **+60** |
| 21/11 | Chưa có | **90 USD** (EV008; provisional) | +90 |

Tổng ban đầu **430 USD**, sau đối soát **620 USD**, tăng đúng **190 USD** từ **3 logical events mới** EV006,EV007,EV008. Bốn duplicates **không cộng thêm 285 USD**. EV006 và EV007 yêu cầu **correction revision** cho kỳ đã đóng; EV008 ở kỳ còn mở.

## 3. Quy tắc kiểm soát tổng hợp

### 3.1. Quy trình phân loại trước tác động nghiệp vụ

~~~mermaid
flowchart TD
  A["Delivery attempt"] --> B{"Valid source, schema, event identity?"}
  B -->|No| X["INVALID / QUARANTINE"]
  B -->|Yes| C{"Key already in durable inbox?"}
  C -->|No| D["Atomic claim and exactly one business effect"]
  C -->|Yes| E{"Immutable payload identical?"}
  E -->|Yes| F["EXACT_REDELIVERY: audit only"]
  E -->|No| G["CONFLICT_SAME_EVENT_ID: HOLD"]
  D --> H{"Event-day window closed?"}
  H -->|Yes| I["Versioned correction/reconciliation"]
  H -->|No| J["Normal aggregate"]
  I --> K["Manifest, DQ and publication gates"]
  J --> K
~~~

### 3.2. Bất biến phải giữ

- **I1 Identity:** một logical event key chỉ có **một immutable accepted payload**.
- **I2 Effect:** mỗi logical event PAYMENT_SETTLED có **tối đa một** tác động lên business facts.
- **I3 Completeness:** accepted IDs đúng expected manifest cho source snapshot; missing/extra được phát hiện.
- **I4 Allocation:** event đến trễ vẫn ghi theo **event day**, không chuyển sang arrival day.
- **I5 Replay:** chạy lại snapshot không đổi accepted IDs/count/sum hay external business effects.
- **I6 Correction:** điều chỉnh hợp lệ dùng **new correction event ID/version**, không ghi payload khác dưới old event ID.
- **I7 History:** giữ event source, policy, checkpoint, report revision và provenance.
- **I8 Maturity:** cửa sổ chưa FINAL, checker ERROR/NOT_RUN hoặc data UNKNOWN không biến thành PASS.
- **I9 Recovery:** ACK sau transaction commit; xử lý crash, concurrency, outbox và replay.
- **I10 Segregation:** không gộp tenant/source/currency hoặc rule version không tương thích.

### 3.3. Phân biệt các gate

| Gate | Bằng chứng | Được khẳng định |
|---|---|---|
| **Identity gate** | Inbox, payload equality, conflict audit | Không có duplicate business effect hay silent overwrite |
| **Population gate** | Expected IDs, accepted set, source FINAL, execution health | Snapshot đủ để đối soát |
| **Publication gate** | Event-day maturity, corrections, approvals, downstream ack | Một report revision có trạng thái và phạm vi đáng tin |

Nếu thấy **CONFLICT_SAME_EVENT_ID**, gate phải **HOLD** ngay cả khi accepted sum còn đúng 620 USD. INSERT ... ON CONFLICT DO NOTHING **một mình** không phát hiện payload mutation.

### 3.4. Watermark không đồng nhất cửa sổ đóng cố định

Watermark trong stream engines phản ánh **tiến triển event time** dựa trên partitions, có thể chịu idleness, out-of-order arrivals, allowed lateness và triggers. Fixture dùng **UTC daily closure cố định** để dễ tính toán, không giả lập engine watermark.

Production cần biết: event_at do ai cung cấp, có clock skew không; consumer hỗ trợ upsert/retraction hay không; event quá hạn sẽ correction, side output hay quarantine; snapshot nào được chốt; có audit cho late event bị loại hay không. **Drop mọi event late** để dashboard ít cảnh báo là **mất dữ liệu hợp lệ**, không phải cải thiện chất lượng.


## 4. PostgreSQL: tạo nguồn giả, expected manifest và kiểm định đầu vào

Các đoạn SQL từ mục 4 đến mục 9 dùng **PostgreSQL**, chạy trong **cùng một session** vì bảng/view là TEMP. Chúng **không phải dữ liệu production** và không tự gửi tiền, email hay alert. Có thể thực hiện theo từng khối để xem kết quả. Dấu timestamp **+00** chỉ UTC.

### 4.1. Khai báo snapshot và trạng thái chạy checker

~~~sql
CREATE TEMP TABLE dq_late_snapshot (
    snapshot_id text PRIMARY KEY,
    tenant_id text NOT NULL,
    source_id text NOT NULL,
    source_final boolean NOT NULL,
    checks_completed boolean NOT NULL,
    expected_source_version integer NOT NULL,
    evaluated_as_of timestamptz NOT NULL
);

INSERT INTO dq_late_snapshot VALUES (
    'PAY-S1','TENANT_DEMO','PAYMENTS_V1',
    true,true,1,'2026-11-21 12:00:00+00'
);
~~~

**source_final=true** mô tả extract PAY-S1 và manifest của extract đó, không phải cam kết rằng event_day 21/11 đã đóng hoặc không có future correction event ở PAY-S2.

### 4.2. Independent expected-ID manifest

~~~sql
CREATE TEMP TABLE dq_late_expected (
    tenant_id text NOT NULL,
    source_id text NOT NULL,
    event_id text NOT NULL,
    expected_event_at timestamptz NOT NULL,
    expected_amount_cents bigint NOT NULL,
    expected_currency text NOT NULL,
    expected_payload_version integer NOT NULL,
    PRIMARY KEY(tenant_id,source_id,event_id)
);

INSERT INTO dq_late_expected VALUES
('TENANT_DEMO','PAYMENTS_V1','EV001',
 '2026-11-19 09:00:00+00',10000,'USD',1),
('TENANT_DEMO','PAYMENTS_V1','EV002',
 '2026-11-19 15:00:00+00',7500,'USD',1),
('TENANT_DEMO','PAYMENTS_V1','EV003',
 '2026-11-20 08:00:00+00',12500,'USD',1),
('TENANT_DEMO','PAYMENTS_V1','EV004',
 '2026-11-19 23:30:00+00',5000,'USD',1),
('TENANT_DEMO','PAYMENTS_V1','EV005',
 '2026-11-20 10:00:00+00',8000,'USD',1),
('TENANT_DEMO','PAYMENTS_V1','EV006',
 '2026-11-20 23:20:00+00',6000,'USD',1),
('TENANT_DEMO','PAYMENTS_V1','EV007',
 '2026-11-19 18:00:00+00',4000,'USD',1),
('TENANT_DEMO','PAYMENTS_V1','EV008',
 '2026-11-21 07:00:00+00',9000,'USD',1);
~~~

Expected set được **khai báo độc lập trước khi profiling** từ source contract của fixture, không phải SELECT DISTINCT từ delivery attempts. Trong production, manifest phải có origin/proof/version, expected partitions/count và finalization decision, và không mặc định “nguồn chỉ gửi những gì đã quan sát được”.

### 4.3. Mười hai delivery attempts và payload bất biến

~~~sql
CREATE TEMP TABLE dq_late_attempts (
    attempt_id text PRIMARY KEY,
    tenant_id text NOT NULL,
    source_id text NOT NULL,
    event_id text NOT NULL,
    event_at timestamptz NOT NULL,
    received_at timestamptz NOT NULL,
    amount_cents bigint NOT NULL CHECK (amount_cents>=0),
    currency text NOT NULL,
    payload_version integer NOT NULL CHECK (payload_version>0)
);

INSERT INTO dq_late_attempts (
    attempt_id,tenant_id,source_id,event_id,
    event_at,received_at,amount_cents,currency,payload_version
)
SELECT
    v.attempt_id,
    'TENANT_DEMO',
    'PAYMENTS_V1',
    v.event_id,
    v.event_at::timestamptz,
    v.received_at::timestamptz,
    v.amount_cents::bigint,
    'USD',
    1
FROM (
    VALUES
    ('DL01','EV001','2026-11-19 09:00:00+00',
                       '2026-11-19 09:10:00+00',10000),
    ('DL02','EV002','2026-11-19 15:00:00+00',
                       '2026-11-19 15:05:00+00',7500),
    ('DL03','EV003','2026-11-20 08:00:00+00',
                       '2026-11-20 08:03:00+00',12500),
    ('DL04','EV004','2026-11-19 23:30:00+00',
                       '2026-11-20 06:00:00+00',5000),
    ('DL05','EV005','2026-11-20 10:00:00+00',
                       '2026-11-20 10:01:00+00',8000),
    ('DL06','EV002','2026-11-19 15:00:00+00',
                       '2026-11-20 22:00:00+00',7500),
    ('DL07','EV006','2026-11-20 23:20:00+00',
                       '2026-11-21 05:00:00+00',6000),
    ('DL08','EV007','2026-11-19 18:00:00+00',
                       '2026-11-21 05:30:00+00',4000),
    ('DL09','EV008','2026-11-21 07:00:00+00',
                       '2026-11-21 07:10:00+00',9000),
    ('DL10','EV004','2026-11-19 23:30:00+00',
                       '2026-11-21 08:00:00+00',5000),
    ('DL11','EV006','2026-11-20 23:20:00+00',
                       '2026-11-21 09:00:00+00',6000),
    ('DL12','EV001','2026-11-19 09:00:00+00',
                       '2026-11-21 11:00:00+00',10000)
) AS v(attempt_id,event_id,event_at,received_at,amount_cents);
~~~

Mỗi dòng ở bảng này là **một delivery attempt**. Không đặt UNIQUE(event_id) trên raw attempts vì sẽ mất bằng chứng redelivery. Khóa logical event uniqueness thuộc **inbox/business ledger**, còn attempts được giữ để quan sát reliability và audit.

### 4.4. Profiling trước khi khử trùng

~~~sql
SELECT
    count(*) AS delivery_attempts,
    count(DISTINCT attempt_id) AS unique_attempt_ids,
    count(DISTINCT (tenant_id,source_id,event_id))
        AS distinct_logical_events,
    sum(amount_cents) AS naive_sum_cents,
    count(*) FILTER (
        WHERE received_at<event_at
    ) AS negative_ingestion_lag,
    count(*) FILTER (
        WHERE currency<>'USD' OR payload_version<>1
    ) AS incompatible_schema_rows
FROM dq_late_attempts;
~~~

Kỳ vọng **delivery_attempts=12, unique_attempt_ids=12, distinct_logical_events=8, naive_sum_cents=90500, negative_ingestion_lag=0, incompatible_schema_rows=0**. Khoảng cách nhận âm có thể xuất phát từ clock skew hoặc sai timestamp; phải đưa vào kiểm validity/consistency, không mặc nhiên đưa vào đúng hạn.

### 4.5. Expected count và tổng tiền độc lập

~~~sql
SELECT
    count(*) AS expected_ids,
    sum(expected_amount_cents) AS expected_cents,
    count(DISTINCT expected_currency) AS currencies
FROM dq_late_expected;
~~~

Kỳ vọng **8 IDs, 62000 cents, 1 currency**. Không dùng expected total để “sửa” số liệu actual; chỉ dùng **đối soát/đóng gate khi lệch**.

### 4.6. Kiểm hạn chế của mẫu và real-world contract

Fixture chỉ có một tenant/source, một currency và một event type. Production cần **schema registry/version, signature/verification, subject consent khi có PII, source snapshot completeness, ordering policy, idempotency retention**, partition boundaries và giao thức trao đổi corrections. Đặc biệt, **manifest count đúng không thay thế event-ID set equality**: mất EV003, thêm EV999 vẫn giữ COUNT=8 nhưng sai danh tính.


## 5. PostgreSQL: phân loại chính xác first, duplicate và conflict

### 5.1. Tìm lần nhận đầu theo logical event key

Không chọn “lần cuối cùng” bằng MAX(received_at), vì redelivery đến sau không phải bản cập nhật nghiệp vụ. Cần thứ tự deterministic **received_at, attempt_id**, cùng source/tenant key.

~~~sql
CREATE TEMP VIEW dq_late_attempt_audit AS
WITH first_attempts AS (
    SELECT DISTINCT ON (tenant_id,source_id,event_id)
        tenant_id,source_id,event_id,
        attempt_id AS first_attempt_id,
        event_at AS first_event_at,
        received_at AS first_received_at,
        amount_cents AS first_amount_cents,
        currency AS first_currency,
        payload_version AS first_payload_version
    FROM dq_late_attempts
    ORDER BY
        tenant_id,source_id,event_id,
        received_at,attempt_id
)
SELECT
    a.*,
    f.first_attempt_id,
    f.first_received_at,
    CASE
        WHEN a.attempt_id=f.first_attempt_id
            THEN 'ACCEPT_FIRST'
        WHEN ROW(
            a.event_at,
            a.amount_cents,
            a.currency,
            a.payload_version
        ) IS NOT DISTINCT FROM ROW(
            f.first_event_at,
            f.first_amount_cents,
            f.first_currency,
            f.first_payload_version
        )
            THEN 'EXACT_REDELIVERY'
        ELSE 'CONFLICT_SAME_EVENT_ID'
    END AS verdict
FROM dq_late_attempts AS a
JOIN first_attempts AS f
  ON f.tenant_id=a.tenant_id
 AND f.source_id=a.source_id
 AND f.event_id=a.event_id;
~~~

**Payload equality** ở đây so bốn trường có chủ đích; production phải so **toàn bộ immutable business payload** sau canonicalization có version, không chỉ amount. Không đưa received_at hoặc attempt_id vào equality vì redelivery hợp lệ sẽ khác những metadata này. Nếu canonicalized payload chịu schema evolution, phải có compatibility rules và payload fingerprint kèm raw evidence để quyết định đúng.

### 5.2. Tổng hợp verdict và giá trị

~~~sql
SELECT
    verdict,
    count(*) AS attempts,
    sum(amount_cents) AS attempted_cents
FROM dq_late_attempt_audit
GROUP BY verdict
ORDER BY verdict;
~~~

Kỳ vọng:

~~~text
ACCEPT_FIRST          8   62000
EXACT_REDELIVERY      4   28500
CONFLICT_SAME_EVENT_ID 0   NULL (không có row verdict)
~~~

Khi không có conflict, truy vấn GROUP BY không tạo row CONFLICT với giá trị 0. Muốn dashboard luôn có đủ ba trạng thái, dùng status inventory/LEFT JOIN để tránh hiểu “missing result” là số lỗi 0 do checker không chạy.

### 5.3. Truy dấu từng duplicate

~~~sql
SELECT
    attempt_id,event_id,first_attempt_id,
    received_at,first_received_at,
    received_at-first_received_at
        AS time_since_first_delivery
FROM dq_late_attempt_audit
WHERE verdict='EXACT_REDELIVERY'
ORDER BY received_at,attempt_id;
~~~

Kỳ vọng có DL06→EV002, DL10→EV004, DL11→EV006, DL12→EV001. Khoảng cách DL12 tới DL01 là **49 giờ 50 phút**. Giữ TTL dedup 24 giờ **không đủ** trong fixture này; TTL cần theo khả năng replay/backfill và retention, hoặc có durable event history lâu hơn.

### 5.4. Tập logical events được chấp nhận

~~~sql
CREATE TEMP VIEW dq_late_accepted AS
SELECT
    a.tenant_id,
    a.source_id,
    a.event_id,
    a.attempt_id AS accepted_attempt_id,
    a.event_at,
    a.received_at AS accepted_at,
    a.amount_cents,
    a.currency,
    a.payload_version,
    (a.event_at AT TIME ZONE 'UTC')::date
        AS event_day_utc,
    (
        (date_trunc(
            'day',a.event_at AT TIME ZONE 'UTC'
        ) AT TIME ZONE 'UTC')
        + interval '1 day 2 hours'
    ) AS window_close_at
FROM dq_late_attempt_audit AS a
WHERE a.verdict='ACCEPT_FIRST';
~~~

~~~sql
SELECT
    event_id,event_day_utc,
    accepted_at,window_close_at,
    accepted_at>window_close_at
        AS late_after_window_close,
    accepted_at-event_at AS ingestion_lag,
    amount_cents
FROM dq_late_accepted
ORDER BY event_id;
~~~

Kỳ vọng **EV004, EV006, EV007** có **late_after_window_close=true**, các event còn lại false. Ba events cũng trễ hơn ingestion SLA 2 giờ, nhưng đây là **hai rule khác nhau**: arrival-after-window-close và ingestion-lag-above-SLA. Không dùng kết quả rule thứ nhất thay kết quả rule thứ hai ở mọi dữ liệu.

### 5.5. Event-time daily aggregation

~~~sql
CREATE TEMP VIEW dq_late_daily_facts AS
SELECT
    event_day_utc,
    window_close_at,
    count(*) AS logical_events,
    sum(amount_cents) AS accepted_cents,
    count(*) FILTER (
        WHERE accepted_at>window_close_at
    ) AS late_after_close_count,
    count(*) FILTER (
        WHERE accepted_at-event_at
              > interval '2 hours'
    ) AS late_sla_count
FROM dq_late_accepted
GROUP BY event_day_utc,window_close_at;
~~~

~~~sql
SELECT
    f.event_day_utc,
    f.logical_events,
    f.accepted_cents,
    f.late_after_close_count,
    f.late_sla_count,
    CASE
        WHEN f.window_close_at>s.evaluated_as_of
            THEN 'PROVISIONAL_WINDOW_OPEN'
        ELSE 'CLOSED_RECONCILIATION_CANDIDATE'
    END AS window_state
FROM dq_late_daily_facts AS f
CROSS JOIN dq_late_snapshot AS s
WHERE s.snapshot_id='PAY-S1'
ORDER BY f.event_day_utc;
~~~

Kỳ vọng:

~~~text
2026-11-19  4  26500  2  2  CLOSED_RECONCILIATION_CANDIDATE
2026-11-20  3  26500  1  1  CLOSED_RECONCILIATION_CANDIDATE
2026-11-21  1   9000  0  0  PROVISIONAL_WINDOW_OPEN
~~~

**Closed reconciliation candidate** nghĩa kỳ đã qua closure để xem xét phát hành revision, **không phải mặc định đã đạt publication gate**. Một late event vào kỳ đóng vẫn phải được giữ và đối soát.

### 5.6. Tỷ lệ phải đúng denominator

~~~sql
SELECT
    count(*) AS accepted_logical_events,
    count(*) FILTER (
        WHERE accepted_at>window_close_at
    ) AS late_logical_events,
    round(
        count(*) FILTER (
            WHERE accepted_at>window_close_at
        )::numeric/nullif(count(*),0),
        4
    ) AS late_event_rate
FROM dq_late_accepted;
~~~

Kỳ vọng **8 accepted, 3 late, rate 0.3750**. Đây là tỷ lệ trên **manifest logical events trong extract PAY-S1**, không phải tỷ lệ finalized của riêng event day 21/11.

~~~sql
SELECT
    count(*) AS attempts,
    count(*) FILTER (
        WHERE verdict='EXACT_REDELIVERY'
    ) AS duplicate_attempts,
    round(
        count(*) FILTER (
            WHERE verdict='EXACT_REDELIVERY'
        )::numeric/nullif(count(*),0),
        4
    ) AS duplicate_attempt_rate
FROM dq_late_attempt_audit;
~~~

Kỳ vọng **12 attempts, 4 duplicates, rate 0.3333**. Không được tính 4/8 rồi ghi thành duplicate-attempt rate.

## 6. PostgreSQL: đối soát trước/sau đến muộn

### 6.1. Snapshot sơ bộ trước ngày 21/11

~~~sql
CREATE TEMP VIEW dq_late_checkpoint_old AS
SELECT
    event_day_utc,
    count(*) AS accepted_events,
    sum(amount_cents) AS amount_cents
FROM dq_late_accepted
WHERE accepted_at
      <= timestamptz '2026-11-20 23:59:00+00'
GROUP BY event_day_utc;
~~~

~~~sql
SELECT *
FROM dq_late_checkpoint_old
ORDER BY event_day_utc;
~~~

Kỳ vọng ngày 19/11 **3 events, 22500 cents**; ngày 20/11 **2 events, 20500 cents**; tổng **5 events/43000 cents**. DL06 là duplicate EV002, nên **không tăng** số tiền ở checkpoint.

### 6.2. So checkpoint với bản đối soát đầy đủ

~~~sql
SELECT
    coalesce(o.event_day_utc,n.event_day_utc)
        AS event_day_utc,
    coalesce(o.accepted_events,0) AS old_events,
    coalesce(o.amount_cents,0) AS old_cents,
    n.logical_events AS reconciled_events,
    n.accepted_cents AS reconciled_cents,
    n.logical_events-coalesce(o.accepted_events,0)
        AS delta_events,
    n.accepted_cents-coalesce(o.amount_cents,0)
        AS delta_cents
FROM dq_late_checkpoint_old AS o
FULL JOIN dq_late_daily_facts AS n
  ON n.event_day_utc=o.event_day_utc
ORDER BY event_day_utc;
~~~

Kỳ vọng:

~~~text
event_day   old_events old_cents new_events new_cents delta_events delta_cents
2026-11-19      3        22500       4       26500         1          4000
2026-11-20      2        20500       3       26500         1          6000
2026-11-21      0            0       1        9000         1          9000
~~~

Các delta **+4000, +6000, +9000 cents** đến từ logical events lần đầu EV007, EV006, EV008. **Không lấy delta này trừ bốn duplicate amounts**: duplicate đã không vào accepted set.

### 6.3. Publication revision là bất biến

Ví dụ lưu kết quả qua hai report revisions:

~~~text
REPORT-R1:
  as_of=2026-11-20T23:59:00Z
  2026-11-19=22500 cents (provisional/reconciled-to-date)
  2026-11-20=20500 cents (provisional)
  scope=only events received by checkpoint
  status=PROVISIONAL

REPORT-R2:
  as_of=2026-11-21T12:00:00Z
  2026-11-19=26500 cents (corrected closed window)
  2026-11-20=26500 cents (corrected closed window)
  2026-11-21=9000 cents (open; provisional)
  supersedes=REPORT-R1
  status=RECONCILED_WITH_OPEN_WINDOW_DISCLOSED
~~~

**R1 không được gắn mác FULL_MANIFEST_FINAL** vì tại cutoff ban đầu mới có 5/8 logical events của manifest PAY-S1. Trong production, nếu báo cáo đã gửi lúc chưa đầy đủ, phải cung cấp trạng thái PROVISIONAL/coverage rõ ràng, rồi phát bản correction với lineage và affected consumer acknowledgments.


## 7. PostgreSQL: population gate, identity conflicts và publication eligibility

### 7.1. Đối chiếu expected và accepted bằng FULL OUTER JOIN

~~~sql
CREATE TEMP VIEW dq_late_manifest_mismatches AS
SELECT
    coalesce(e.tenant_id,a.tenant_id) AS tenant_id,
    coalesce(e.source_id,a.source_id) AS source_id,
    coalesce(e.event_id,a.event_id) AS event_id,
    CASE
        WHEN e.event_id IS NULL
            THEN 'UNEXPECTED_EVENT_ID'
        WHEN a.event_id IS NULL
            THEN 'MISSING_EXPECTED_EVENT_ID'
        ELSE 'PAYLOAD_MISMATCH_WITH_SOURCE_MANIFEST'
    END AS reason_code
FROM dq_late_expected AS e
FULL JOIN dq_late_accepted AS a
  ON a.tenant_id=e.tenant_id
 AND a.source_id=e.source_id
 AND a.event_id=e.event_id
WHERE e.event_id IS NULL
   OR a.event_id IS NULL
   OR ROW(
       e.expected_event_at,
       e.expected_amount_cents,
       e.expected_currency,
       e.expected_payload_version
   ) IS DISTINCT FROM ROW(
       a.event_at,
       a.amount_cents,
       a.currency,
       a.payload_version
   );
~~~

~~~sql
SELECT *
FROM dq_late_manifest_mismatches
ORDER BY event_id;
~~~

Kỳ vọng **0 mismatch rows** trong fixture không lỗi. Đây là oracle mạnh hơn chỉ kiểm số row: **event ID thiếu hoặc thừa vẫn bị phát hiện khi tổng count và tổng tiền vô tình không đổi**. Trong production, expected payload phải thực sự có nguồn chứng thực độc lập; nếu source manifest chỉ chứa event IDs, hãy tách **ID coverage** khỏi **payload validation với nguồn chuẩn**.

### 7.2. Source integrity và identity gate

~~~sql
CREATE TEMP VIEW dq_late_source_gate AS
SELECT
    s.snapshot_id,
    (SELECT count(*) FROM dq_late_expected)
        AS expected_logical_ids,
    (SELECT count(*) FROM dq_late_accepted)
        AS accepted_logical_ids,
    (SELECT count(*)
     FROM dq_late_attempt_audit
     WHERE verdict='EXACT_REDELIVERY')
        AS exact_duplicate_attempts,
    (SELECT count(*)
     FROM dq_late_attempt_audit
     WHERE verdict='CONFLICT_SAME_EVENT_ID')
        AS identity_conflicts,
    (SELECT count(*) FROM dq_late_manifest_mismatches)
        AS manifest_mismatches,
    CASE
        WHEN NOT s.checks_completed
            THEN 'HOLD_CHECK_NOT_RUN'
        WHEN NOT s.source_final
            THEN 'HOLD_SOURCE_NOT_FINAL'
        WHEN EXISTS (
            SELECT 1 FROM dq_late_attempts
            WHERE received_at>s.evaluated_as_of
        )
            THEN 'BLOCKED_AFTER_EVALUATION_CUTOFF'
        WHEN EXISTS (
            SELECT 1 FROM dq_late_attempts
            WHERE received_at<event_at
               OR amount_cents<0
               OR currency<>'USD'
               OR payload_version
                    <>s.expected_source_version
               OR tenant_id<>s.tenant_id
               OR source_id<>s.source_id
        )
            THEN 'BLOCKED_INVALID_SOURCE_RECORD'
        WHEN EXISTS (
            SELECT 1
            FROM dq_late_attempt_audit
            WHERE verdict='CONFLICT_SAME_EVENT_ID'
        )
            THEN 'HOLD_IDENTITY_CONFLICT'
        WHEN EXISTS (
            SELECT 1
            FROM dq_late_manifest_mismatches
        )
            THEN 'BLOCKED_MANIFEST_OR_PAYLOAD_MISMATCH'
        WHEN (SELECT count(*)
              FROM dq_late_accepted)
             <> (SELECT count(*)
                 FROM dq_late_expected)
            THEN 'BLOCKED_IDENTITY_COUNT'
        ELSE 'RECONCILED_SNAPSHOT'
    END AS gate_state
FROM dq_late_snapshot AS s
WHERE s.snapshot_id='PAY-S1';
~~~

~~~sql
SELECT *
FROM dq_late_source_gate;
~~~

Kỳ vọng:

~~~text
snapshot PAY-S1
expected_logical_ids=8
accepted_logical_ids=8
exact_duplicate_attempts=4
identity_conflicts=0
manifest_mismatches=0
gate_state=RECONCILED_SNAPSHOT
~~~

**RECONCILED_SNAPSHOT** chỉ mô tả tám events thuộc snapshot PAY-S1 đã đủ và khớp; không có nghĩa mọi event-day window đều FINAL hoặc đã hoàn tất consumer publication. Khi checker không chạy, không báo 0 conflicts là “đã kiểm đầy đủ”.

### 7.3. Gate theo từng kỳ UTC

~~~sql
CREATE TEMP VIEW dq_late_window_gate AS
SELECT
    f.event_day_utc,
    f.logical_events,
    f.accepted_cents,
    f.late_after_close_count,
    f.window_close_at,
    s.evaluated_as_of,
    g.gate_state AS source_gate,
    CASE
        WHEN g.gate_state<>'RECONCILED_SNAPSHOT'
            THEN 'HOLD_SOURCE_OR_IDENTITY'
        WHEN f.window_close_at>s.evaluated_as_of
            THEN 'PROVISIONAL_WINDOW_OPEN'
        ELSE 'READY_FOR_VERSIONED_RECONCILIATION'
    END AS window_gate
FROM dq_late_daily_facts AS f
JOIN dq_late_snapshot AS s
  ON s.snapshot_id='PAY-S1'
JOIN dq_late_source_gate AS g
  ON g.snapshot_id=s.snapshot_id;
~~~

~~~sql
SELECT
    event_day_utc,logical_events,accepted_cents,
    late_after_close_count,window_gate
FROM dq_late_window_gate
ORDER BY event_day_utc;
~~~

Kỳ vọng **19/11 và 20/11 READY_FOR_VERSIONED_RECONCILIATION**, còn **21/11 PROVISIONAL_WINDOW_OPEN**. Sẵn sàng reconciliation **chưa tự cấp quyền publish**; policy thực phải xét approval, checksum, source/reference health, external dependencies và downstream contract.

### 7.4. Phân biệt confidence của ba trạng thái

| State | Có thể làm | Không được làm |
|---|---|---|
| **RECONCILED_SNAPSHOT** | Reproduce 8 IDs, 62000 cents, audit | Tự nói cửa sổ 21/11 đã FINAL |
| **READY_FOR_VERSIONED_RECONCILIATION** | Chuẩn bị correction revision cho kỳ đã đóng | Xóa prior published revision |
| **PROVISIONAL_WINDOW_OPEN** | Cung cấp số liệu tạm với coverage/as-of | Đánh dấu final/no-future-events |
| **HOLD_IDENTITY_CONFLICT** | Quarantine và điều tra source payload | ON CONFLICT DO NOTHING rồi bỏ qua cảnh báo |
| **HOLD_CHECK_NOT_RUN** | Rerun checker/điều tra job | Hiểu số rows lỗi 0 là PASS |
| **BLOCKED_MANIFEST_OR_PAYLOAD_MISMATCH** | So missing/extra/change với nguồn chuẩn | Tự thêm expected IDs từ actual để pass |

### 7.5. Boundary conditions cần thử

- Arrival **bằng đúng window_close_at**: theo contract **late khi >**, nên không bị tính late; nếu policy dùng >=, phải version hóa và làm lại baseline.
- Event time trong tương lai so với arrival: **clock skew/invalid timestamp**, không coi là “sớm tốt”.
- Event đến sau closure nhưng **source snapshot vẫn có expected ID**: vẫn được accepted vào event day cũ, tạo correction.
- Event arrival qua tháng/năm hoặc DST địa phương: chuyển về UTC và chỉ đổi timezone nếu business contract khai báo.
- Source-final nhưng checker ERROR: source gate vẫn **HOLD**, không tính zero failures.
- Duplicate delivery sau giữ state TTL: nếu không có durable ledger, business effect bị nhân.


## 8. PostgreSQL: durable-style inbox, business effect và outbox

**Phần này minh họa transactional write bằng TEMP tables trong một session.** Trong production, inbox/effect/outbox phải là **durable storage**, nằm trong **cùng transaction boundary** với nơi lưu business effects. In-memory Map hoặc TEMP tables không cho exactly-once khi cả máy/DB instance bị xóa state.

### 8.1. Ba bảng có unique constraints

~~~sql
CREATE TEMP TABLE dq_late_inbox (
    tenant_id text NOT NULL,
    source_id text NOT NULL,
    event_id text NOT NULL,
    event_at timestamptz NOT NULL,
    amount_cents bigint NOT NULL,
    currency text NOT NULL,
    payload_version integer NOT NULL,
    PRIMARY KEY(tenant_id,source_id,event_id)
);

CREATE TEMP TABLE dq_late_business_effects (
    tenant_id text NOT NULL,
    source_id text NOT NULL,
    event_id text NOT NULL,
    event_day_utc date NOT NULL,
    amount_cents bigint NOT NULL,
    currency text NOT NULL,
    PRIMARY KEY(tenant_id,source_id,event_id)
);

CREATE TEMP TABLE dq_late_outbox (
    message_id text PRIMARY KEY,
    tenant_id text NOT NULL,
    source_id text NOT NULL,
    event_id text NOT NULL,
    delivery_state text NOT NULL CHECK (
        delivery_state IN ('PENDING','SENT')
    )
);
~~~

**Inbox key** và **business effect key** đều là (tenant,source,event); outbox message ID ở demo được ghép từ ba giá trị đó. Production cần canonical encoding phù hợp để tránh delimiter collision, schema/version hóa message ID, retention và retry idempotency.

### 8.2. Nạp một lần trong transaction

Chỉ chạy khi source_gate là **RECONCILED_SNAPSHOT**; trên production còn cần locks/isolation strategy và late-window publication policy riêng. Một transaction tạo inbox, effect và outbox intent cùng lúc.

~~~sql
BEGIN;

-- Trước khi claim, kiểm payload so với durable inbox đã có.
DO $$
BEGIN
    IF (SELECT gate_state FROM dq_late_source_gate)
       <> 'RECONCILED_SNAPSHOT'
    THEN
        RAISE EXCEPTION 'Source gate is not reconciled';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM dq_late_accepted AS a
        JOIN dq_late_inbox AS i
          ON i.tenant_id=a.tenant_id
         AND i.source_id=a.source_id
         AND i.event_id=a.event_id
        WHERE ROW(
            i.event_at,i.amount_cents,
            i.currency,i.payload_version
        ) IS DISTINCT FROM ROW(
            a.event_at,a.amount_cents,
            a.currency,a.payload_version
        )
    )
    THEN
        RAISE EXCEPTION 'Existing inbox payload conflict';
    END IF;
END $$;

WITH claimed AS (
    INSERT INTO dq_late_inbox (
        tenant_id,source_id,event_id,event_at,
        amount_cents,currency,payload_version
    )
    SELECT
        tenant_id,source_id,event_id,event_at,
        amount_cents,currency,payload_version
    FROM dq_late_accepted
    WHERE true
    ON CONFLICT (tenant_id,source_id,event_id)
    DO NOTHING
    RETURNING
        tenant_id,source_id,event_id,event_at,
        amount_cents,currency,payload_version
),
effected AS (
    INSERT INTO dq_late_business_effects (
        tenant_id,source_id,event_id,
        event_day_utc,amount_cents,currency
    )
    SELECT
        tenant_id,source_id,event_id,
        (event_at AT TIME ZONE 'UTC')::date,
        amount_cents,currency
    FROM claimed
    RETURNING tenant_id,source_id,event_id
),
emitted AS (
    INSERT INTO dq_late_outbox (
        message_id,tenant_id,source_id,event_id,
        delivery_state
    )
    SELECT
        concat_ws(
            '|',tenant_id,source_id,event_id
        ),
        tenant_id,source_id,event_id,'PENDING'
    FROM effected
    RETURNING message_id
)
SELECT
    (SELECT count(*) FROM claimed) AS newly_claimed,
    (SELECT count(*) FROM effected) AS new_business_effects,
    (SELECT count(*) FROM emitted) AS new_outbox_intents;

COMMIT;
~~~

Lần đầu kỳ vọng **8/8/8**. Đã tạo duy nhất tám business effects, dù đầu vào chứa 12 attempts vì chỉ lấy **dq_late_accepted** đã kiểm identity/manifest.

### 8.3. Chạy lại toàn bộ transaction trên chính snapshot

**Thực hiện lại nguyên khối BEGIN ... COMMIT ở 8.2**, không xóa bất kỳ bảng inbox/effects/outbox nào. Kỳ vọng truy vấn số newly_claimed/new_business_effects/new_outbox_intents đều **0/0/0**. Đây là bài kiểm **rerun identical input**, không phải làm giả một lần giao event mới.

~~~sql
SELECT
    (SELECT count(*) FROM dq_late_inbox)
        AS durable_key_claims,
    (SELECT count(*) FROM dq_late_business_effects)
        AS business_effects,
    (SELECT coalesce(sum(amount_cents),0)
     FROM dq_late_business_effects)
        AS business_sum_cents,
    (SELECT count(*) FROM dq_late_outbox)
        AS outbox_intents;
~~~

Sau **một hoặc nhiều lần chạy** đều kỳ vọng **8, 8, 62000, 8**. Nếu chạy lại làm thành 16 effects hoặc 124000 cents, pipeline chưa idempotent.

### 8.4. Đối chiếu materialized facts với accepted input

~~~sql
SELECT
    event_day_utc,
    count(*) AS effected_events,
    sum(amount_cents) AS effected_cents
FROM dq_late_business_effects
GROUP BY event_day_utc
ORDER BY event_day_utc;
~~~

Kỳ vọng 19/11 **4/26500**, 20/11 **3/26500**, 21/11 **1/9000**. Nếu nhận được counts và amount khác **dq_late_daily_facts**, thì lỗi có thể ở transaction, stale graph snapshot, duplicate effect hoặc event-day allocation.

~~~sql
SELECT
    a.event_id,
    a.amount_cents AS input_cents,
    b.amount_cents AS materialized_cents
FROM dq_late_accepted AS a
FULL JOIN dq_late_business_effects AS b
  ON a.tenant_id=b.tenant_id
 AND a.source_id=b.source_id
 AND a.event_id=b.event_id
WHERE a.event_id IS NULL
   OR b.event_id IS NULL
   OR a.amount_cents IS DISTINCT FROM b.amount_cents
   OR a.event_day_utc IS DISTINCT FROM b.event_day_utc
   OR a.currency IS DISTINCT FROM b.currency;
~~~

Kỳ vọng **0 rows**. Count/sum giống nhau có thể che sự kiện thiếu/thừa bù nhau; reconciliation theo **identity và payload** đáng tin hơn.

### 8.5. Vì sao ON CONFLICT DO NOTHING chưa đủ?

Lệnh trên chỉ bảo đảm **không chèn thêm row nếu primary key đã tồn tại**. Nó **không cho biết** duplicate có đúng payload hay không. Nếu EV003 được gửi lại với 99900 cents mà giữ key, lệnh ON CONFLICT DO NOTHING có thể bỏ qua nó như một duplicate vô hại. Cần:

- Kiểm **input attempts cùng key** và classify conflict.
- So **payload với persistent inbox ledger**, không chỉ với first attempt trong batch.
- Dùng transaction isolation/key lock thích hợp khi hai consumers đồng thời claim; xử lý serialization conflict/retry thay vì dựa vào một SELECT dễ race.
- Không ACK conflict; ghi quarantine và incident triage với provenance.
- Giữ **immutable payload versioning**: nếu source muốn sửa giá trị cũ, gửi correction event riêng, không overwrite old key.

Mã SQL ở 8.2 mô tả **một session đơn luồng**, không tự chứng minh an toàn trước mọi concurrent interleaving; production nên dùng transaction/key locking và bảo đảm gate/check cùng trạng thái ledger quan sát được trước COMMIT.

### 8.6. Outbox không có nghĩa external side effect exactly once tự động

Outbox intent được commit cùng effect. Một worker gửi message ra hệ thống ngoài rồi crash **trước khi đánh dấu SENT** sẽ gửi lại khi khởi động. Vì thế:

1. Mỗi message có **idempotency key** ổn định.
2. Consumer nhận message phải lưu **processed_message ledger** và atomic side effect nếu có thể.
3. Outbox worker có retry/backoff, DLQ, error/timeout metrics và dead-letter replay.
4. Trạng thái **SENT** chỉ chứng minh publisher ghi nhận gửi, không nhất thiết consumer đã commit; cần acknowledgments tùy giao thức.
5. Không gửi hai email, cấp hai quyền, lập hai bút toán chỉ vì delivery của outbox bị retry.

### 8.7. Ma trận crash và phục hồi

| Thời điểm lỗi | DB trạng thái | Retry cần làm |
|---|---|---|
| Trước khi xử lý event | Chưa có inbox/effect | Claim và tạo effect bình thường |
| Sau claim nhưng trước COMMIT | Toàn transaction rollback | Claim lại, đúng một effect |
| Sau COMMIT trước broker ACK | Inbox/effect/outbox đã commit | Redelivery được nhận diện duplicate, **0 effect mới** |
| Sau outbox send trước mark SENT | Message có thể đã nhận | Gửi lại có thể xảy ra; downstream dedupe bằng key |
| Hai consumers cùng event key | Unique PK quyết định một claimant | Consumer còn lại so payload/audit, không tạo effect |
| Payload cùng ID thay đổi | Existing inbox khác payload | Quarantine/HOLD, không overwrite silently |
| Correction hợp lệ với new event_id | Một event nghiệp vụ mới | Apply theo event type/version/target, không trùng old event |

**Broker ACK/checkpoint phải đến sau transaction commit tương ứng với effect**. Nếu ACK sớm rồi crash trước commit, dữ liệu có thể bị mất mà broker không phát lại.

### 8.8. Phân biệt ba cấp idempotency

- **Ingestion idempotency:** lặp delivery attempt không nhân logical accepted event.
- **Business-effect idempotency:** một accepted event không nhân amount/rights/outbound mutation.
- **Publication idempotency:** cùng report revision không gửi trùng/cộng trùng cho consumers; correction revision là **version mới** có delta hoặc replacement semantics rõ ràng.

Ba cấp này cần **ba mô hình identity/transaction** tương ứng; một primary key ở staging chưa chứng minh external publication an toàn.


## 9. PostgreSQL: golden oracle và fault injection

### 9.1. Expected results tách biệt actual computation

Các expected values bên dưới được **khai báo literal từ fixture**, không lấy từ kết quả aggregate actual để tự chứng minh.

~~~sql
CREATE TEMP TABLE dq_late_gold_daily (
    event_day_utc date PRIMARY KEY,
    expected_events integer NOT NULL,
    expected_amount_cents bigint NOT NULL,
    expected_late_after_close integer NOT NULL
);

INSERT INTO dq_late_gold_daily VALUES
('2026-11-19',4,26500,2),
('2026-11-20',3,26500,1),
('2026-11-21',1, 9000,0);

CREATE TEMP VIEW dq_late_gold_mismatches AS
SELECT
    coalesce(g.event_day_utc,a.event_day_utc)
        AS event_day_utc,
    g.expected_events,a.logical_events AS actual_events,
    g.expected_amount_cents,a.accepted_cents,
    g.expected_late_after_close,a.late_after_close_count
FROM dq_late_gold_daily AS g
FULL JOIN dq_late_daily_facts AS a
  ON a.event_day_utc=g.event_day_utc
WHERE g.expected_events
      IS DISTINCT FROM a.logical_events
   OR g.expected_amount_cents
      IS DISTINCT FROM a.accepted_cents
   OR g.expected_late_after_close
      IS DISTINCT FROM a.late_after_close_count;
~~~

~~~sql
SELECT * FROM dq_late_gold_mismatches;
~~~

Kỳ vọng **0 mismatch rows**. Tuy nhiên, ngay cả 0 mismatches cũng **không chứng minh payload source đúng** nếu gold được tạo từ cùng actual inputs; independent manifest, raw/source digest và code review vẫn bắt buộc.

### 9.2. Golden assertion gộp

~~~sql
SELECT
    CASE
        WHEN (SELECT count(*)
              FROM dq_late_attempts)=12
         AND (SELECT count(*)
              FROM dq_late_accepted)=8
         AND (SELECT count(*)
              FROM dq_late_attempt_audit
              WHERE verdict='EXACT_REDELIVERY')=4
         AND (SELECT count(*)
              FROM dq_late_attempt_audit
              WHERE verdict='CONFLICT_SAME_EVENT_ID')=0
         AND (SELECT sum(amount_cents)
              FROM dq_late_accepted)=62000
         AND (SELECT count(*)
              FROM dq_late_accepted
              WHERE accepted_at>window_close_at)=3
         AND (SELECT count(*)
              FROM dq_late_gold_mismatches)=0
         AND (SELECT gate_state
              FROM dq_late_source_gate)
             = 'RECONCILED_SNAPSHOT'
        THEN 'PASS_SYNTHETIC_IDEMPOTENCY_GOLDEN'
        ELSE 'FAIL_SYNTHETIC_IDEMPOTENCY_GOLDEN'
    END AS fixture_test_result;
~~~

Kỳ vọng **PASS_SYNTHETIC_IDEMPOTENCY_GOLDEN**. Không dùng câu lệnh này như một deployment approval trong production.

### 9.3. Mutation A — cùng event_id nhưng amount khác

Chỉ trong transaction minh họa, thêm một attempt cho EV003 vào lúc 11:30 ngày 21/11, amount **99900 cents** thay vì **12500**.

~~~sql
BEGIN;

INSERT INTO dq_late_attempts VALUES (
    'DL13','TENANT_DEMO','PAYMENTS_V1',
    'EV003','2026-11-20 08:00:00+00',
    '2026-11-21 11:30:00+00',
    99900,'USD',1
);

SELECT
    attempt_id,event_id,verdict
FROM dq_late_attempt_audit
WHERE attempt_id='DL13';

SELECT gate_state,identity_conflicts
FROM dq_late_source_gate;

SELECT count(*),sum(amount_cents)
FROM dq_late_accepted;

ROLLBACK;
~~~

Expected DL13 **CONFLICT_SAME_EVENT_ID**, identity_conflicts=1, gate **HOLD_IDENTITY_CONFLICT**. Accepted set vẫn **8/62000 cents** vì DL13 không được công nhận như correction; **giữ đúng tổng không đủ để bỏ qua conflict**.

### 9.4. Mutation B — biến một exact redelivery thành conflict

~~~sql
BEGIN;

UPDATE dq_late_attempts
SET amount_cents=5001
WHERE attempt_id='DL10';

SELECT attempt_id,event_id,verdict
FROM dq_late_attempt_audit
WHERE attempt_id='DL10';

SELECT gate_state,identity_conflicts
FROM dq_late_source_gate;

ROLLBACK;
~~~

DL10 từ EXACT_REDELIVERY thành **CONFLICT_SAME_EVENT_ID**, gate HOLD. Không được sửa accepted EV004 từ 5000 thành 5001 bằng last-arrival-wins.

### 9.5. Mutation C — mất EV007

~~~sql
BEGIN;

DELETE FROM dq_late_attempts
WHERE attempt_id='DL08';

SELECT *
FROM dq_late_manifest_mismatches
ORDER BY event_id;

SELECT
    gate_state,accepted_logical_ids,
    manifest_mismatches
FROM dq_late_source_gate;

ROLLBACK;
~~~

Expected EV007 **MISSING_EXPECTED_EVENT_ID**, accepted7 và amount58000 cents (62000−4000), source gate **BLOCKED_MANIFEST_OR_PAYLOAD_MISMATCH**. Nếu không có manifest, loss có thể làm late count giảm từ3 xuống2 và sai lệch được báo thành “cải thiện timeliness”.

### 9.6. Mutation D — same COUNT, different identity set

~~~sql
BEGIN;

UPDATE dq_late_attempts
SET event_id='EV999'
WHERE attempt_id='DL08';

SELECT
    reason_code,event_id
FROM dq_late_manifest_mismatches
ORDER BY event_id,reason_code;

SELECT gate_state
FROM dq_late_source_gate;

ROLLBACK;
~~~

EV007 bị thiếu, EV999 xuất hiện thêm. **Số accepted vẫn 8, tổng vẫn 62000 cents**, nhưng manifest anti-join phát hiện **2 mismatches** và chặn. Không kiểm chỉ COUNT và SUM.

### 9.7. Mutation E — source chưa FINAL

~~~sql
BEGIN;

UPDATE dq_late_snapshot
SET source_final=false
WHERE snapshot_id='PAY-S1';

SELECT gate_state
FROM dq_late_source_gate;

SELECT event_day_utc,window_gate
FROM dq_late_window_gate
ORDER BY event_day_utc;

ROLLBACK;
~~~

Gate là **HOLD_SOURCE_NOT_FINAL**, các kỳ đều **HOLD_SOURCE_OR_IDENTITY** dù 19/11 và 20/11 đã qua closure. Sự trùng khớp của 8 records observed lúc đó không chứng minh source đã chốt.

### 9.8. Mutation F — checker chưa chạy

~~~sql
BEGIN;

UPDATE dq_late_snapshot
SET checks_completed=false
WHERE snapshot_id='PAY-S1';

SELECT gate_state
FROM dq_late_source_gate;

ROLLBACK;
~~~

Kỳ vọng **HOLD_CHECK_NOT_RUN**. Một hệ thống có 0 rows trong violations table khi checker NOT_RUN không có nghĩa 0 violations.

### 9.9. Mutation G — payload của event đầu không khớp manifest

~~~sql
BEGIN;

UPDATE dq_late_attempts
SET amount_cents=12600
WHERE attempt_id='DL03';

SELECT
    event_id,reason_code
FROM dq_late_manifest_mismatches
WHERE event_id='EV003';

SELECT gate_state
FROM dq_late_source_gate;

ROLLBACK;
~~~

EV003 được accepted đầu tiên với **12600** thay 12500 và không có một attempt khác để phân loại conflict cùng key. **Independent expected payload** vẫn bắt mismatch, gate **BLOCKED_MANIFEST_OR_PAYLOAD_MISMATCH**. Đây là lý do cần cả **source contract/oracle** và **same-key duplicate comparison**.

### 9.10. Mutation H — TTL dedup chỉ 24 giờ

~~~sql
SELECT
    attempt_id,event_id,
    received_at-first_received_at
        AS redelivery_gap
FROM dq_late_attempt_audit
WHERE verdict='EXACT_REDELIVERY'
  AND received_at-first_received_at
      > interval '24 hours'
ORDER BY attempt_id;
~~~

Kỳ vọng **DL06, DL10, DL12** (3 attempts) đã đến hơn 24 giờ sau lần đầu. Một dedup cache state TTL 24 giờ có thể không nhận diện đúng các lần replay này; cần inbox durable/retention thiết kế theo replay horizon, và kiểm tính duy nhất cả khi backfill nhiều tháng.

### 9.11. Mutation I — nhóm nhầm theo ngày nhận

~~~sql
SELECT
    (accepted_at AT TIME ZONE 'UTC')::date
        AS wrong_arrival_day,
    count(*) AS events,
    sum(amount_cents) AS amount_cents
FROM dq_late_accepted
GROUP BY (accepted_at AT TIME ZONE 'UTC')::date
ORDER BY wrong_arrival_day;
~~~

Kết quả **sai nếu muốn event-day report**:

~~~text
2026-11-19  2  17500
2026-11-20  3  25500
2026-11-21  3  19000
~~~

Tổng 62000 cents vẫn khớp, nhưng phân bổ ngày sai so với **26500/26500/9000**. Đây là lỗi **timeliness và accuracy của phép tổng hợp theo thời gian**, không phải lỗi dedup.

### 9.12. Mutation J — missing ACK và replay

Mô phỏng hệ thống **đã COMMIT inbox/effects/outbox** nhưng mất broker ACK. Broker giao lại 12 delivery attempts:

- Chạy lại transaction **8.2** với input snapshot y hệt.
- Kỳ vọng **new_claims=0, new_effects=0, new_outbox=0**.
- Counts vẫn **8 effects, 62000 cents, 8 outbox IDs**.
- Audit có thể tăng **delivery attempt observations**, nhưng **business facts không tăng**.

Nếu dùng một in-memory Set và khởi động lại process làm mất Set, retries có thể xử lý thành sự kiện mới. Đây là điểm khác nhau giữa **bài demo Java** và thiết kế durable.

### 9.13. Mutation K — boundary đúng 02:00 UTC

Event được nhận **đúng** 02:00 UTC ngày kế tiếp có late_after_close=false vì rule là **accepted_at > close_at**. Event nhận lúc **02:00:00.001** UTC là late. Khi đổi điều kiện thành **>=**, cần đổi rule version và backtest/QA lại; không âm thầm thay toán tử.

### 9.14. Mutation L — replay đổi thứ tự

Một replay có thể phát lại các attempts theo thứ tự khác original. Nếu tất cả attempts cùng event_id có payload bất biến bằng nhau, **final inbox/effects phải không phụ thuộc thứ tự**. Nếu cùng key có payload khác nhau, kết quả **không được để “first wins” tùy thứ tự mà biến conflict thành accepted correction**; điều kiện conflict phải HOLD, và source authority/revision quyết định payload nào được phép ở run mới.


## 10. Java 17: mô phỏng idempotency và late arrivals

Mã sau dùng **Java 17 standard library**, không cần Maven/Gradle. Ghép ba khối Java ở **10.1, 10.2, 10.3** nối tiếp vào file **LateArrivalIdempotencyInspector.java**; khối đầu mở class và khối cuối đóng class. Chương trình được thiết kế để tự kiểm các **golden invariants** trong một process; **không có durable DB hay broker**. Vì thế “inbox” ở Java chỉ là mô hình khái niệm, không bảo đảm chống xử lý lại sau process restart.

### 10.1. Event key, immutable payload, fixture và manifest độc lập

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;

public final class LateArrivalIdempotencyInspector {

    record EventKey(
        String tenantId,String sourceId,String eventId
    ) {}

    record Payload(
        Instant eventAt,long amountCents,
        String currency,int payloadVersion
    ) {}

    record Delivery(
        String attemptId,EventKey key,
        Payload payload,Instant receivedAt
    ) {}

    enum Verdict {
        ACCEPT_FIRST,
        EXACT_REDELIVERY,
        CONFLICT_SAME_EVENT_ID
    }

    record Decision(
        String attemptId,String eventId,Verdict verdict
    ) {}

    record RunStats(
        int first,int duplicates,int conflicts
    ) {}

    static final String TENANT="TENANT_DEMO";
    static final String SOURCE="PAYMENTS_V1";

    static void check(boolean condition,String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    static EventKey key(String id) {
        return new EventKey(TENANT,SOURCE,id);
    }

    static Payload payload(
        String eventAt,long cents) {
        return new Payload(
            Instant.parse(eventAt),cents,"USD",1);
    }

    static Delivery delivery(
        String attemptId,String eventId,
        String eventAt,String receivedAt,long cents) {
        return new Delivery(
            attemptId,key(eventId),
            payload(eventAt,cents),
            Instant.parse(receivedAt));
    }

    static List<Delivery> fixture() {
        return List.of(
            delivery(
                "DL01","EV001",
                "2026-11-19T09:00:00Z",
                "2026-11-19T09:10:00Z",10000),
            delivery(
                "DL02","EV002",
                "2026-11-19T15:00:00Z",
                "2026-11-19T15:05:00Z",7500),
            delivery(
                "DL03","EV003",
                "2026-11-20T08:00:00Z",
                "2026-11-20T08:03:00Z",12500),
            delivery(
                "DL04","EV004",
                "2026-11-19T23:30:00Z",
                "2026-11-20T06:00:00Z",5000),
            delivery(
                "DL05","EV005",
                "2026-11-20T10:00:00Z",
                "2026-11-20T10:01:00Z",8000),
            delivery(
                "DL06","EV002",
                "2026-11-19T15:00:00Z",
                "2026-11-20T22:00:00Z",7500),
            delivery(
                "DL07","EV006",
                "2026-11-20T23:20:00Z",
                "2026-11-21T05:00:00Z",6000),
            delivery(
                "DL08","EV007",
                "2026-11-19T18:00:00Z",
                "2026-11-21T05:30:00Z",4000),
            delivery(
                "DL09","EV008",
                "2026-11-21T07:00:00Z",
                "2026-11-21T07:10:00Z",9000),
            delivery(
                "DL10","EV004",
                "2026-11-19T23:30:00Z",
                "2026-11-21T08:00:00Z",5000),
            delivery(
                "DL11","EV006",
                "2026-11-20T23:20:00Z",
                "2026-11-21T09:00:00Z",6000),
            delivery(
                "DL12","EV001",
                "2026-11-19T09:00:00Z",
                "2026-11-21T11:00:00Z",10000)
        );
    }

    static Map<EventKey,Payload> expectedManifest() {
        // Independent literal truth: không derive từ fixture().
        return Map.ofEntries(
            Map.entry(key("EV001"),payload(
                "2026-11-19T09:00:00Z",10000)),
            Map.entry(key("EV002"),payload(
                "2026-11-19T15:00:00Z",7500)),
            Map.entry(key("EV003"),payload(
                "2026-11-20T08:00:00Z",12500)),
            Map.entry(key("EV004"),payload(
                "2026-11-19T23:30:00Z",5000)),
            Map.entry(key("EV005"),payload(
                "2026-11-20T10:00:00Z",8000)),
            Map.entry(key("EV006"),payload(
                "2026-11-20T23:20:00Z",6000)),
            Map.entry(key("EV007"),payload(
                "2026-11-19T18:00:00Z",4000)),
            Map.entry(key("EV008"),payload(
                "2026-11-21T07:00:00Z",9000))
        );
    }

    static LocalDate eventDay(Instant eventAt) {
        return eventAt.atZone(ZoneOffset.UTC).toLocalDate();
    }

    static Instant closeAt(Instant eventAt) {
        return eventDay(eventAt)
            .plusDays(1)
            .atStartOfDay(ZoneOffset.UTC)
            .plusHours(2)
            .toInstant();
    }

    static String amountUsd(long cents) {
        return BigDecimal.valueOf(cents,2)
            .toPlainString();
    }
~~~

### 10.2. Bộ xử lý có state và kết quả phân loại

~~~java
    static final class Inspector {
        final Map<EventKey,Payload> inbox =
            new LinkedHashMap<>();

        final Map<EventKey,Instant> firstReceived =
            new HashMap<>();

        final Set<EventKey> businessEffectIds =
            new HashSet<>();

        final Set<String> outboxMessageIds =
            new HashSet<>();

        final Map<LocalDate,Long> dailyCents =
            new TreeMap<>();

        long acceptedCents=0L;
        int lateUniqueEvents=0;
        int cumulativeConflicts=0;
        int redeliveriesAfter24h=0;

        Decision accept(Delivery d) {
            Payload p=d.payload();

            check(p.amountCents()>=0,
                "Amount must be nonnegative");
            check(p.currency().equals("USD"),
                "Currency scope must be USD");
            check(p.payloadVersion()==1,
                "Expected payload version");
            check(!d.receivedAt().isBefore(p.eventAt()),
                "Negative ingestion lag");

            Payload previous=inbox.get(d.key());
            if (previous!=null) {
                if (previous.equals(p)) {
                    Instant first=firstReceived.get(d.key());
                    if (Duration.between(
                            first,d.receivedAt()
                        ).compareTo(Duration.ofHours(24))>0) {
                        redeliveriesAfter24h++;
                    }
                    return new Decision(
                        d.attemptId(),d.key().eventId(),
                        Verdict.EXACT_REDELIVERY);
                }

                cumulativeConflicts++;
                return new Decision(
                    d.attemptId(),d.key().eventId(),
                    Verdict.CONFLICT_SAME_EVENT_ID);
            }

            inbox.put(d.key(),p);
            firstReceived.put(d.key(),d.receivedAt());

            // In memory only; production must commit
            // inbox + effects + outbox atomically.
            check(businessEffectIds.add(d.key()),
                "Duplicate business effect key");

            String messageId=d.key().tenantId()+"|"
                +d.key().sourceId()+"|"+d.key().eventId();

            check(outboxMessageIds.add(messageId),
                "Duplicate outbox intent");

            acceptedCents=Math.addExact(
                acceptedCents,p.amountCents());

            dailyCents.merge(
                eventDay(p.eventAt()),p.amountCents(),
                Math::addExact);

            if (d.receivedAt().isAfter(closeAt(p.eventAt()))) {
                lateUniqueEvents++;
            }

            return new Decision(
                d.attemptId(),d.key().eventId(),
                Verdict.ACCEPT_FIRST);
        }

        RunStats run(List<Delivery> attempts) {
            List<Delivery> sorted=
                new ArrayList<>(attempts);

            sorted.sort(
                Comparator.comparing(Delivery::receivedAt)
                    .thenComparing(Delivery::attemptId));

            int first=0,duplicates=0,conflicts=0;

            for (Delivery d : sorted) {
                Decision result=accept(d);
                switch (result.verdict()) {
                    case ACCEPT_FIRST -> first++;
                    case EXACT_REDELIVERY -> duplicates++;
                    case CONFLICT_SAME_EVENT_ID -> conflicts++;
                }
            }
            return new RunStats(first,duplicates,conflicts);
        }

        String sourceGate(
                boolean sourceFinal,
                boolean checksCompleted,
                Map<EventKey,Payload> expected) {
            if (!checksCompleted) {
                return "HOLD_CHECK_NOT_RUN";
            }
            if (!sourceFinal) {
                return "HOLD_SOURCE_NOT_FINAL";
            }
            if (cumulativeConflicts>0) {
                return "HOLD_IDENTITY_CONFLICT";
            }
            if (!inbox.equals(expected)) {
                return "BLOCKED_MANIFEST_OR_PAYLOAD_MISMATCH";
            }
            return "RECONCILED_SNAPSHOT";
        }

        long amountFor(String utcDay) {
            return dailyCents.getOrDefault(
                LocalDate.parse(utcDay),0L);
        }

        long naiveAttemptSum(List<Delivery> attempts) {
            long result=0L;
            for (Delivery d : attempts) {
                result=Math.addExact(
                    result,d.payload().amountCents());
            }
            return result;
        }

        long arrivalDayAmount(String utcDay) {
            LocalDate day=LocalDate.parse(utcDay);
            long result=0L;
            for (Map.Entry<EventKey,Instant> entry :
                    firstReceived.entrySet()) {
                if (eventDay(entry.getValue()).equals(day)) {
                    result=Math.addExact(
                        result,
                        inbox.get(entry.getKey()).amountCents());
                }
            }
            return result;
        }
    }
~~~

**Giới hạn:** Inbox, effect IDs và outbox IDs trong Java đều ở cùng **bộ nhớ process**; khởi động lại làm mất chúng. Đây là ví dụ thuật toán/phép thử, không phải production exactly-once implementation. Logic bảo đảm đồng thời/transaction thuộc lớp PostgreSQL durable ở mục 8.


### 10.3. Main: golden oracle, checkpoint/replay và fault injection

~~~java
    public static void main(String[] args) {
        List<Delivery> input=fixture();
        Map<EventKey,Payload> manifest=expectedManifest();

        check(input.size()==12,"12 delivery attempts expected");
        check(manifest.size()==8,"8 expected logical events");

        Inspector full=new Inspector();
        RunStats firstRun=full.run(input);

        check(firstRun.first()==8,
            "Exactly 8 first accepted events");
        check(firstRun.duplicates()==4,
            "Exactly 4 exact redeliveries");
        check(firstRun.conflicts()==0,
            "Core fixture must have no conflicts");

        check(full.inbox.size()==8,
            "8 accepted logical keys");
        check(full.businessEffectIds.size()==8,
            "One effect per logical event");
        check(full.outboxMessageIds.size()==8,
            "One outbox intent per logical event");

        check(full.acceptedCents==62000L,
            "Accepted amount 62000 cents");
        check(full.naiveAttemptSum(input)==90500L,
            "Naive attempt sum 90500 cents");
        check(full.lateUniqueEvents==3,
            "Exactly 3 late-to-closed-window events");
        check(full.redeliveriesAfter24h==3,
            "Three redeliveries exceed 24-hour TTL");

        check(full.amountFor("2026-11-19")==26500L,
            "Nov 19 event-day amount");
        check(full.amountFor("2026-11-20")==26500L,
            "Nov 20 event-day amount");
        check(full.amountFor("2026-11-21")==9000L,
            "Nov 21 provisional event-day amount");

        check(full.arrivalDayAmount(
                "2026-11-19")==17500L
              && full.arrivalDayAmount(
                "2026-11-20")==25500L
              && full.arrivalDayAmount(
                "2026-11-21")==19000L,
            "Arrival-day totals differ from event-day");

        check(full.sourceGate(
                true,true,manifest
            ).equals("RECONCILED_SNAPSHOT"),
            "Complete clean source snapshot");
        check(full.sourceGate(
                false,true,manifest
            ).equals("HOLD_SOURCE_NOT_FINAL"),
            "Not-final source must HOLD");
        check(full.sourceGate(
                true,false,manifest
            ).equals("HOLD_CHECK_NOT_RUN"),
            "Checker not run must HOLD");

        // Replay identical 12 attempts into the SAME
        // in-memory ledger: must create 0 new effects.
        RunStats rerun=full.run(input);

        check(rerun.first()==0
              && rerun.duplicates()==12
              && rerun.conflicts()==0,
            "Whole-snapshot replay must be idempotent");

        check(full.inbox.size()==8
              && full.businessEffectIds.size()==8
              && full.outboxMessageIds.size()==8
              && full.acceptedCents==62000L,
            "Repeated processing cannot mutate effects");

        // Rebuild from a checkpoint cutoff, without
        // treating redeliveries as new business events.
        Instant checkpoint=Instant.parse(
            "2026-11-20T23:59:00Z");

        List<Delivery> early=input.stream()
            .filter(d -> !d.receivedAt().isAfter(checkpoint))
            .toList();

        List<Delivery> later=input.stream()
            .filter(d -> d.receivedAt().isAfter(checkpoint))
            .toList();

        Inspector checkpointed=new Inspector();
        RunStats before=checkpointed.run(early);

        check(before.first()==5
              && before.duplicates()==1
              && before.conflicts()==0,
            "Checkpoint has 5 first + 1 duplicate");
        check(checkpointed.acceptedCents==43000L,
            "Checkpoint amount must be 43000 cents");
        check(checkpointed.amountFor(
                "2026-11-19")==22500L,
            "Checkpoint Nov 19 before EV007");
        check(checkpointed.amountFor(
                "2026-11-20")==20500L,
            "Checkpoint Nov 20 before EV006");

        check(checkpointed.sourceGate(
                true,true,manifest
            ).equals(
                "BLOCKED_MANIFEST_OR_PAYLOAD_MISMATCH"),
            "Incomplete checkpoint cannot claim full manifest");

        RunStats after=checkpointed.run(later);

        check(after.first()==3
              && after.duplicates()==3
              && after.conflicts()==0,
            "Later part adds 3 logical events only");
        check(checkpointed.acceptedCents==62000L,
            "Reconciled amount is 62000 cents");

        check(checkpointed.amountFor(
                "2026-11-19")==26500L
              && checkpointed.amountFor(
                "2026-11-20")==26500L
              && checkpointed.amountFor(
                "2026-11-21")==9000L,
            "Late events must revise original event days");

        check(checkpointed.sourceGate(
                true,true,manifest
            ).equals("RECONCILED_SNAPSHOT"),
            "Full checkpoint catch-up reconciles manifest");

        // Same event key with changed amount: conflict,
        // NOT a valid correction and NOT a duplicate.
        Inspector conflicted=new Inspector();
        conflicted.run(input);

        Decision conflict=conflicted.accept(delivery(
            "DL13","EV003",
            "2026-11-20T08:00:00Z",
            "2026-11-21T11:30:00Z",
            99900
        ));

        check(conflict.verdict()
                ==Verdict.CONFLICT_SAME_EVENT_ID,
            "Changed payload under same ID must HOLD");
        check(conflicted.acceptedCents==62000L,
            "Conflict cannot change accepted amount");
        check(conflicted.sourceGate(
                true,true,manifest
            ).equals("HOLD_IDENTITY_CONFLICT"),
            "Conflict blocks reconciliation");

        // Missing EV007: source counts/amount go down,
        // but manifest exposes missing identity.
        List<Delivery> missing=input.stream()
            .filter(d -> !d.key().eventId().equals("EV007"))
            .toList();

        Inspector missingSource=new Inspector();
        missingSource.run(missing);

        check(missingSource.inbox.size()==7
              && missingSource.acceptedCents==58000L,
            "Missing EV007 means only 7 events");
        check(missingSource.sourceGate(
                true,true,manifest
            ).equals(
                "BLOCKED_MANIFEST_OR_PAYLOAD_MISMATCH"),
            "Missing logical event must be detected");

        // Same count and sum, but wrong identity EV999.
        List<Delivery> swapped=new ArrayList<>();
        for (Delivery d : input) {
            if (d.attemptId().equals("DL08")) {
                swapped.add(new Delivery(
                    d.attemptId(),key("EV999"),
                    d.payload(),d.receivedAt()));
            } else {
                swapped.add(d);
            }
        }

        Inspector wrongIdentity=new Inspector();
        wrongIdentity.run(swapped);

        check(wrongIdentity.inbox.size()==8
              && wrongIdentity.acceptedCents==62000L,
            "Wrong identity can preserve COUNT and SUM");
        check(wrongIdentity.sourceGate(
                true,true,manifest
            ).equals(
                "BLOCKED_MANIFEST_OR_PAYLOAD_MISMATCH"),
            "Manifest identity set must catch EV999");

        // First attempt changed, without a second
        // delivery: manifest payload oracle catches it.
        List<Delivery> changedFirst=new ArrayList<>();
        for (Delivery d : input) {
            if (d.attemptId().equals("DL03")) {
                changedFirst.add(new Delivery(
                    d.attemptId(),d.key(),
                    payload("2026-11-20T08:00:00Z",12600),
                    d.receivedAt()));
            } else {
                changedFirst.add(d);
            }
        }

        Inspector sourceMismatch=new Inspector();
        sourceMismatch.run(changedFirst);

        check(sourceMismatch.acceptedCents==62100L,
            "First payload mutation changes accepted sum");
        check(sourceMismatch.sourceGate(
                true,true,manifest
            ).equals(
                "BLOCKED_MANIFEST_OR_PAYLOAD_MISMATCH"),
            "Independent manifest protects first arrival");

        // Check fixed daily closure:
        Instant asOf=Instant.parse(
            "2026-11-21T12:00:00Z");

        check(closeAt(Instant.parse(
                "2026-11-19T12:00:00Z")).isBefore(asOf),
            "Nov 19 window closed");
        check(closeAt(Instant.parse(
                "2026-11-20T12:00:00Z")).isBefore(asOf),
            "Nov 20 window closed");
        check(closeAt(Instant.parse(
                "2026-11-21T07:00:00Z")).isAfter(asOf),
            "Nov 21 window still open");

        System.out.println(
            "ATTEMPTS=12 FIRST=8 DUPLICATES=4 CONFLICTS=0");
        System.out.println(
            "ACCEPTED_CENTS=62000 NAIVE_CENTS=90500");
        System.out.println(
            "LATE_UNIQUE=3 DUPLICATES_AFTER_24H=3");
        System.out.println(
            "EVENT_DAY_CENTS=26500,26500,9000");
        System.out.println(
            "ARRIVAL_DAY_CENTS=17500,25500,19000");
        System.out.println(
            "CHECKPOINT_CENTS=43000 RECONCILED_CENTS=62000");
        System.out.println(
            "REPLAY_NEW_FIRST=0 REPLAY_DUPLICATES=12");
        System.out.println(
            "MUTATIONS=CONFLICT_MISSING_SWAPPED_CHANGED_DETECTED");
        System.out.println("SOURCE_GATE=RECONCILED_SNAPSHOT");
        System.out.println("GOLDEN_IDEMPOTENCY=PASS");
    }
}
~~~

### 10.4. Expected console output

~~~text
ATTEMPTS=12 FIRST=8 DUPLICATES=4 CONFLICTS=0
ACCEPTED_CENTS=62000 NAIVE_CENTS=90500
LATE_UNIQUE=3 DUPLICATES_AFTER_24H=3
EVENT_DAY_CENTS=26500,26500,9000
ARRIVAL_DAY_CENTS=17500,25500,19000
CHECKPOINT_CENTS=43000 RECONCILED_CENTS=62000
REPLAY_NEW_FIRST=0 REPLAY_DUPLICATES=12
MUTATIONS=CONFLICT_MISSING_SWAPPED_CHANGED_DETECTED
SOURCE_GATE=RECONCILED_SNAPSHOT
GOLDEN_IDEMPOTENCY=PASS
~~~

Đây là **kết quả kỳ vọng từ chương trình giả lập**, không phải tuyên bố đã chạy Java hoặc chứng nhận khả năng phục hồi production. Java dùng **Map trong RAM** và không có concurrency, WAL, network or crash recovery; các giới hạn đó phải được xử lý ở lớp durable transaction/state store và integration tests.

### 10.5. Những kiểm tra còn cần khi triển khai thật

- Idempotency state vẫn tồn tại khi **process restart/DB failover**, không phụ thuộc Map.
- Tập payload immutable dùng field-by-field canonical schema/version và trusted source proof, không chỉ so một hash.
- Nhiều consumers race cùng key có lock/unique constraint và conflict classification đáng tin.
- Event-time watermark và source partitions được xử lý theo engine cụ thể.
- Global replay/backfill có snapshot ID, idempotency key và checkpoint isolation.
- Outbox/consumer idempotency bảo vệ side effects bên ngoài DB.
- Source label/timestamp có clock-skew validation, timezone policy, corrections và retention.
- Production code phải thêm observability, security, access control, metrics và resource limits.


## 11. Phân biệt business correction và cùng event_id mâu thuẫn

### 11.1. Vì sao không cập nhật EV003 bằng một lần giao EV003 khác?

EV003 trong PAY-S1 đã được chấp nhận với **12500 cents**, event_at **20/11 08:00 UTC**. Một attempt EV003 mới mang amount **99900** hoặc **12000** mà giữ nguyên event_id phải là **CONFLICT_SAME_EVENT_ID**. Hệ thống không thể tự đoán nguồn định gửi correction hợp lệ hay đang có producer bug, replay version khác, collision hoặc tampering.

Pipeline giữ accepted payload cũ, ghi conflict evidence với quyền truy cập thích hợp, HOLD publication và yêu cầu nguồn thẩm quyền xác minh.

### 11.2. Correction event có identity và hiệu lực riêng

Nếu nghiệp vụ xác nhận EV003 cần giảm từ **12500 xuống 12000 cents**, một giao thức đúng có thể phát **PAYMENT_ADJUSTMENT** với **event_id=EV009**, **target_event_id=EV003**, **adjustment_cents=−500**, source snapshot mới **PAY-S2** và business effective day **2026-11-20**.

~~~text
correction_event_id    EV009
event_type             PAYMENT_ADJUSTMENT
target_event_id        EV003
source_snapshot_id     PAY-S2
adjustment_cents       -500
original_event_amount  12500
corrected_event_amount 12000
business_effective_day 2026-11-20
recorded_at            2026-11-22T09:00:00Z
approval_state         APPROVED (hypothetical)
idempotency_key        TENANT_DEMO|PAYMENTS_V1|EV009
supersedes_report      REPORT-R2
target_report_revision REPORT-R3
~~~

**Không sửa immutable payload EV003** trong PAY-S1. EV009 có identity mới và adjustment effect riêng; nếu EV009 redeliver, adjustment **−500 chỉ áp một lần**. Nếu cần đảo correction, phát compensation/reversal event mới có lineage thay vì DELETE lịch sử.

### 11.3. SQL minh họa correction trên nguồn mới

Chỉ là giả định source PAY-S2 **đã được đối soát và approved riêng**, không tự cấp quyền publish. Không thay manifest tám PAYMENT_SETTLED events của PAY-S1.

~~~sql
CREATE TEMP TABLE dq_late_corrections_demo (
    correction_event_id text PRIMARY KEY,
    source_snapshot_id text NOT NULL,
    target_event_id text NOT NULL,
    effective_event_day date NOT NULL,
    adjustment_cents bigint NOT NULL,
    approval_state text NOT NULL
);

INSERT INTO dq_late_corrections_demo VALUES (
    'EV009','PAY-S2','EV003','2026-11-20',
    -500,'APPROVED'
);
~~~

~~~sql
WITH original AS (
    SELECT
        event_day_utc,
        sum(amount_cents) AS original_cents
    FROM dq_late_business_effects
    GROUP BY event_day_utc
),
delta AS (
    SELECT
        effective_event_day AS event_day_utc,
        sum(adjustment_cents) AS delta_cents
    FROM dq_late_corrections_demo
    WHERE approval_state='APPROVED'
    GROUP BY effective_event_day
)
SELECT
    coalesce(o.event_day_utc,d.event_day_utc)
        AS event_day_utc,
    coalesce(o.original_cents,0) AS original_cents,
    coalesce(d.delta_cents,0) AS delta_cents,
    coalesce(o.original_cents,0)
      +coalesce(d.delta_cents,0) AS adjusted_cents
FROM original AS o
FULL JOIN delta AS d
  ON d.event_day_utc=o.event_day_utc
ORDER BY event_day_utc;
~~~

Kỳ vọng sau khi chạy mục 8: **19/11=26500 cents**, **20/11=26000 cents**, **21/11=9000 cents**; tổng giả định **61500 cents**. Ngày 21/11 vẫn là kỳ chưa FINAL tại as_of của PAY-S1. Không báo PAY-S1 có chín PAYMENT_SETTLED events: nó vẫn có **tám**; PAY-S2 có **một adjustment event** khác loại.

### 11.4. Replacement, delta và retraction không được cộng hai lần

- **Replacement:** gửi amount 26000 cho 20/11 ở REPORT-R3, version mới supersedes REPORT-R2.
- **Delta:** gửi −500 cho 20/11, có correction ID mới và consumer chỉ cộng delta một lần.
- **Retraction/upsert:** nếu framework và sink cho phép, rút giá trị cũ, áp replacement theo sequence/version.

Không gửi cả replacement **và** delta như hai additions. Consumer contract cần nêu **message type, event day, report revision, supersedes, idempotency key, source snapshot, currency, effective time** và policy cho thứ tự phát lại.

### 11.5. Reproducibility theo thời điểm

- **20/11 23:59:** chỉ có 5 logical events đến, checkpoint sơ bộ 43000 cents.
- **21/11 12:00:** PAY-S1 reconciled 8 events, 62000 cents.
- **22/11 sau approval (hypothetical):** PAY-S2 điều chỉnh −500, tổng hiệu lực 61500 cents.
- **Bản ghi EV003 gốc PAY-S1:** vẫn 12500 cents.

Muốn trả lời câu hỏi lịch sử phải khóa **source/report/rule version + as_of**. Đừng chỉnh report quá khứ làm biến mất chứng cứ người dùng đã xem gì tại một thời điểm.


## 12. Thiết kế pipeline sản xuất và runbook

### 12.1. Ranh giới ingest, classify, commit và publish

~~~mermaid
flowchart LR
    A["Independent manifest + immutable events"] --> B["Parser and timestamp/schema validation"]
    B --> C["Canonical event key and payload"]
    C --> D["Durable inbox with conflict checks"]
    D --> E["One business effect per logical event"]
    E --> F["Event-day aggregates / corrections"]
    E --> G["Transactional outbox"]
    F --> H["DQ checks and versioned release gate"]
    G --> I["Idempotent downstream consumer"]
    H --> J["Approved report revision"]
~~~

Tính atomicity của DB transaction **không tự lan sang external network calls**. End-to-end exactly-once chỉ có ý nghĩa khi xác định **phạm vi**; broker delivery, publisher retry, business DB effects và downstream APIs có failure modes riêng.

### 12.2. Schema evidence tối thiểu

~~~text
tenant_id / source_id / source_snapshot_id
attempt_id / transport_partition / transport_offset
event_id / event_type / event_payload_version
event_at / received_at / processing_at / evaluated_at
event_day_utc / window_close_at / watermark_at
payload_digest / immutable_payload_ref
first_accepted_attempt_id / first_accepted_at
verdict / reason_code / checker_build / execution_status
inbox_transaction_id / effect_id / outbox_id
manifest_id / source_final / expected_id_set_digest
late_rule_id / late_rule_version / normalization_version
publication_revision / supersedes_revision
correction_event_id / target_event_id / effective_at
retry_count / dlq_ref / incident_ref / owner / status
~~~

**Payload digest là bằng chứng phụ trợ**, không thay kiểm schema/payload compatibility. Hash cần canonicalization version, algorithm/version và bảo vệ lưu trữ phù hợp. Với dữ liệu nhạy cảm, dùng secure references, pseudonymous event IDs, encryption, least privilege, retention và access audit thay vì ghi raw payload vào log.

### 12.3. Partition, concurrency và ordering

- Partition theo event identity hoặc aggregate key theo hợp đồng, nhưng bảo vệ **global uniqueness trong scope tenant/source** kể cả khi replay sang partition khác.
- Khi hai consumers claim một event đồng thời, DB unique constraint ngăn double effect ở cùng transaction, nhưng vẫn phải **so payload trước/ sau conflict** có lock/isolation đúng.
- Arrival ordering không luôn trùng event-time ordering. Correction cần source sequence/logical version nếu có causal relation; **last received wins không an toàn**.
- Watermark có thể bị chặn bởi idle partition, và một số engine có trigger/retraction khi data quá muộn; cần test cụ thể.
- Retention của inbox/idempotency history phải đủ dài so với replay/backfill horizon.
- Với outbox, publisher có thể gửi lại sau crash; consumer cần idempotency ledger và response dedupe.

### 12.4. Run metrics mẫu

~~~text
source_snapshot=PAY-S1
expected_ids=8
accepted_ids=8
delivery_attempts=12
accepted_first=8
exact_redeliveries=4
identity_conflicts=0
late_after_close_unique=3
accepted_amount_cents=62000
source_gate=RECONCILED_SNAPSHOT
window_2026-11-19=READY_FOR_VERSIONED_RECONCILIATION
window_2026-11-20=READY_FOR_VERSIONED_RECONCILIATION
window_2026-11-21=PROVISIONAL_WINDOW_OPEN
outbox_intents=8
outbox_sent_acked=UNKNOWN_UNTIL_OBSERVED
publication=NOT_AUTOMATICALLY_AUTHORIZED
~~~

Không tự điền outbox_sent_acked là 8 chỉ vì có tám intents trong DB. Cần xác nhận publisher/destination ACK theo giao thức, và hiểu một ACK ngoài DB có thể bị mất rồi gửi lại.

### 12.5. Owner và khắc phục theo nguyên nhân

| Outcome / vấn đề | Hành động | Owner |
|---|---|---|
| **MISSING_EXPECTED_EVENT_ID** | So manifest, partitions, offset, source replay | Producer/pipeline owner |
| **EXACT_REDELIVERY** | Không tạo effect; monitor retry storm | Transport/reliability owner |
| **CONFLICT_SAME_EVENT_ID** | Quarantine, xác minh payload/lineage, HOLD | Source owner + DQ incident |
| **LATE_AFTER_CLOSE** | Reconcile kỳ cũ, phát correction revision | Data product owner |
| **INVALID_TIMESTAMP** | Kiểm source clock/timezone/parser, quarantine | Producer/schema owner |
| **UNKNOWN_REFERENCE/NOT_RUN** | HOLD, retry/backoff, kiểm checker health | Checker/reference owner |
| **OUTBOX_DELIVERY_FAILED** | Retry an toàn, DLQ, destination ACK | Integration owner |
| **DUPLICATED_BUSINESS_EFFECT** | Block publish, reconcile và compensation | Incident commander |
| **CORRECTION_SEQUENCE_CONFLICT** | Kiểm target, source version, approval | Business data owner |
| **OPEN_WINDOW** | Hiển thị provisional, không final | Report owner |

### 12.6. Incident runbook khi số liệu tăng do replay

**Dấu hiệu:** Daily amount bỗng tăng 28500 cents khi phát lại bốn attempts, trong khi source manifest vẫn tám logical IDs.

1. Tạm **HOLD publication** và đóng băng source snapshot, inbox và consumer offsets.
2. So **event_id vs attempt_id**, kiểm TTL và transaction/ACK gap; đừng xóa raw attempts.
3. Đối chiếu immutable source payload với inbox ledger và business effects.
4. Kiểm count 8 vs 12, sum expected62000 vs observed90500; xác định duplicated effects theo ID.
5. Phân loại **exact duplicates** khác **payload conflicts**; conflict phải quarantine, không auto dedup như duplicate.
6. Rebuild/reconcile daily facts từ **logical accepted events** theo event_at; bảo đảm correction revision và consumer acknowledgments.
7. Nếu external effects đã xảy ra hai lần, làm compensation theo business policy với event ID mới; tránh reverse bừa bãi.
8. Thêm regression test crash-after-commit-before-ACK, replay >TTL, concurrent claim, changed payload.
9. Gắn incident owner, impacted consumers, rollback/recovery timestamps và evidence pointers.
10. Chỉ release khi source/identity/pub gates cùng approvals đủ, có audit/communication.

### 12.7. Runbook khi event đến sau ngày đã công bố

**Dấu hiệu:** EV007 event_day 19/11 nhưng đến 21/11, làm snapshot 19/11 tăng thêm 4000 cents.

1. Giữ raw event_at, accepted_at và source event identity.
2. Kiểm event ID đúng expected manifest hoặc source correction scope; không suy event là duplicate chỉ vì ngày cũ.
3. Kiểm record validity, payload conflict và first accepted verdict.
4. Cập nhật materialized event-day aggregate **theo event_at**, không theo received_at.
5. Tạo **report revision mới** với delta và supersedes, không sửa audit của revision cũ.
6. Đối soát downstream: dashboard, warehouse, finance, API, cache; kiểm replacement/delta semantics và ACK.
7. Đo **lateness age và correction frequency**, đánh giá source SLA/late policy.
8. Nếu event quá thời hạn accepted-lateness, thực hiện quarantine/side output theo contract nhưng **không đánh dấu mất dữ liệu đã được khắc phục** nếu event chưa được tiếp nhận.

### 12.8. Khi nào được sửa giờ đóng?

Nếu đổi closure từ 02:00 thành 04:00 UTC, một số event có thể **không còn bị gắn late-after-close** nhưng event_at và received_at **không thay đổi**. Đây là thay đổi **định nghĩa phát hiện**, không tự động làm giảm ingestion delay. Cần rule version mới, backtest cùng lịch sử, stakeholder/SLO approval và so lường trước/sau.

## 13. Monitoring theo sáu chiều chất lượng dữ liệu

| Chiều | Dấu hiệu kiểm soát | Metric/guard |
|---|---|---|
| **Completeness** | Nhận đủ expected logical IDs theo snapshot | matched expected IDs / expected IDs; missing/extra |
| **Validity** | Timestamp, currency, amount, schema, event type hợp lệ | invalid payload/attempt rate và raw reason |
| **Accuracy** | Amount/event_at đúng theo nguồn chứng thực | independent manifest/ledger payload matches |
| **Consistency** | Cùng event_id có payload bất biến; revision/target không mâu thuẫn | conflict count, source revision consistency |
| **Uniqueness** | Một logical event chỉ có một accepted business effect | duplicate attempt count; duplicate effect count |
| **Timeliness** | Lateness SLA, window closure, correction aging | late-to-close rate, ingestion lag p95/p99, pending age |

**Không đồng nhất uniqueness của raw attempts với uniqueness của business effects.** Có 12 attempts là bình thường khi broker at-least-once, nhưng phải có 8 logical events và 8 effects. **Không coi giảm late-event count là cải thiện** nếu source coverage giảm hoặc checker không chạy.

### 13.1. Metric contract gồm tử số, mẫu số

| Metric | Tử số / mẫu số | Giá trị fixture |
|---|---|---:|
| **SOURCE_COVERAGE** | matched expected IDs / expected | 8/8=100% |
| **DUPLICATE_ATTEMPT_RATE** | exact redelivery attempts / all attempts | 4/12≈33,33% |
| **LATE_UNIQUE_RATE** | late first accepted events / accepted logical events | 3/8=37,5% |
| **IDENTITY_CONFLICT_COUNT** | conflicting attempts | 0 |
| **INBOX_EFFECT_PARITY** | inbox keys with exactly one effect / inbox keys | 8/8 |
| **EFFECT_TOTAL_CENTS** | sum effects for PAY-S1 USD scope | 62000 |
| **NAIVE_OVERCOUNT_CENTS** | naive attempts sum − accepted effects | 28500 |
| **OPEN_WINDOW_COUNT** | event days not yet past closure | 1 |
| **CORRECTION_DELTA_CENTS** | newly reconciled event amount of closed windows | +10000 (EV007+EV006) |
| **OUTBOX_PENDING** | outbox intents not yet ACKed | Tùy trạng thái thật, không suy 0 |
| **NOT_RUN/ERROR_COUNT** | missed checks / expected checks | 0 chỉ khi audit xác nhận checker run |

**Cẩn trọng:** số **+10000 cents** là bổ sung late events vào **hai cửa sổ đã đóng** từ checkpoint đầu. EV008 **+9000 cents** thuộc cửa sổ còn mở. Tổng tăng **19000 cents** từ checkpoint đến PAY-S1, nhưng chỉ **10000 cents** là correction của closed windows.

### 13.2. Các cảnh báo cần ưu tiên

- Một event key có nhiều payload khác nhau hoặc conflict count tăng.
- Source manifest thiếu/extra IDs, ngay cả COUNT/SUM không đổi.
- Source_final=false nhưng pipeline phát hành final report.
- Checker NOT_RUN/ERROR bị hiển thị như zero issues.
- Replay >TTL làm accepted/business effects tăng.
- Ingestion lag p95/p99, late-after-close hoặc correction latency vượt SLO.
- Bản report đã phát hành bị UPDATE không có revision/approval.
- Outbox trùng message effects, downstream DLQ/retries, thiếu ACK.
- Currency/tenant/schema version bị trộn vào aggregate.
- Late events bị drop im lặng, mất data completeness.
- Watermark bị đứng yên do idle partition hoặc clock skew nguồn.
- Cùng correction target có nhiều adjustments sai thứ tự/version.

### 13.3. Dashboard cần giữ ba lớp độc lập

**Lớp dữ liệu:** expected vs accepted IDs, invalid/conflicting raw attempts, event-time distributions, event-day aggregates, six-DQ findings.

**Lớp pipeline:** ingestion delay, duplicate attempts, inbox/effect parity, watermark/cutoff, retries, batch/checker status, outbox backlog.

**Lớp nghiệp vụ/phát hành:** report revisions, correction deltas, affected consumers, approvals, financial/authorization impact và publication acknowledgments.

Nếu dashboard chỉ hiển thị “không có alerts” từ một window còn OPEN/UNKNOWN, consumer có thể tưởng dữ liệu đã đầy đủ và đúng. Giữ trạng thái **PROVISIONAL/HOLD/ERROR** là một phần của product contract.


## 14. Bài tập thực hành

### Bài 1 — Định danh sự kiện

Trong fixture, DL02 và DL06 có cùng EV002. Hai lần giao đó tạo ra bao nhiêu **logical events** và bao nhiêu **delivery attempts**? Khóa nào dùng cho business idempotency?

### Bài 2 — Đếm attempts và accepted events

Với toàn bộ dataset, tính số attempts, số logical events, số first accepted và số exact redeliveries.

### Bài 3 — Naive revenue overcount

Tổng accepted events là 620 USD. Bốn duplicate attempts mang amount 75,50,60,100 USD. Nếu cộng mọi attempts, tổng và phần thổi phồng là bao nhiêu?

### Bài 4 — Duplicate rate

Tính duplicate-attempt rate và nêu tử số/mẫu số đúng. Có thể dùng 4/8 làm cùng metric không?

### Bài 5 — Late-to-closed-window

Cửa sổ UTC đóng lúc 02:00 ngày sau event day. Những events nào late-to-closed-window và vì sao?

### Bài 6 — Ingestion SLA

Nếu SLA yêu cầu received_at − event_at không quá hai giờ, events nào vượt SLA ở lần nhận đầu? Late-SLA có đồng nghĩa late-after-close trong mọi tình huống không?

### Bài 7 — Event day

EV006 xảy ra lúc 23:20 ngày 20/11 và nhận ngày 21/11 lúc 05:00. Khi tổng hợp theo event day, nó thuộc ngày nào?

### Bài 8 — Tính tổng 19/11

Tổng hợp logical amount và unique count ngày 19/11 từ manifest.

### Bài 9 — Tính tổng 20/11

Tính amount/count ngày 20/11 và xác định sự kiện làm tăng số liệu sau checkpoint.

### Bài 10 — Cửa sổ đang mở

Tại as_of 21/11 12:00, vì sao không được công bố số 90 USD của 21/11 là FINAL?

### Bài 11 — Checkpoint trước khi có late EV006/EV007

Đến 20/11 23:59, first accepted có bao nhiêu events và tổng tiền? DL06 có làm tăng giá trị không?

### Bài 12 — Reconciliation delta

Tính delta ở 19/11, 20/11, 21/11 từ checkpoint đến PAY-S1 as_of. Bao nhiêu trong đó thuộc các cửa sổ đã đóng?

### Bài 13 — Khác biệt source_final và window closed

PAY-S1 được chốt với 8 expected IDs, nhưng event day 21/11 chưa qua closure. Hai trạng thái này có mâu thuẫn không?

### Bài 14 — Expected-ID manifest

Vì sao không lấy SELECT DISTINCT event_id từ actual attempts làm expected set?

### Bài 15 — Mất event

Nếu DL08 EV007 không đến, accepted amount và số late events bị thay đổi thế nào? Gate nào phải chặn?

### Bài 16 — Same COUNT, different IDs

Nếu EV007 bị đổi thành EV999 với amount và timestamp không đổi, accepted count và sum có thể vẫn đạt expected không? Cần so gì?

### Bài 17 — Same ID, changed amount

DL13 mang EV003 nhưng 99900 cents thay vì 12500 cents. Có thể coi là exact duplicate hay correction hợp lệ không? Outcome và gate đúng là gì?

### Bài 18 — Duplicate redelivery khác source correction

Một source muốn giảm EV003 từ 12500 xuống12000 cents. Họ có được gửi lại EV003 với amount12000 để hệ thống last-arrival-wins không?

### Bài 19 — Correction delta

Với correction event EV009 adjustment −500 cents vào 20/11, totals của các ngày và toàn bộ snapshot giả định trở thành bao nhiêu?

### Bài 20 — Source rule maturity

Nếu source_final=false nhưng accepted IDs tình cờ đủ8, có thể công bố source gate RECONCILED_SNAPSHOT không?

### Bài 21 — Checker chưa chạy

Nếu chưa chạy manifest checker hoặc identity-conflict classifier, bảng lỗi trả 0 rows. Có được báo PASS không?

### Bài 22 — Window boundary

Một event của 19/11 nhận đúng 20/11 02:00:00 UTC. Với policy received_at > window_close_at, nó có late không? Nếu nhận 02:00:00.001 thì sao?

### Bài 23 — Quên timezone

Nếu nhóm theo ngày của received_at thay vì ngày của event_at, tính tổng accepted amount theo 19/11,20/11,21/11. Tổng toàn kỳ có bị đổi không?

### Bài 24 — Payload equality

Vì sao một exact redelivery phải so event_at, amount, currency, payload version và các immutable business fields nhưng **không** so attempt_id/received_at như các field bất biến?

### Bài 25 — Chỉ dùng hash

Có thể dùng một payload hash không có schema/canonicalization version làm bằng chứng duy nhất rằng cùng event_id là exact duplicate không?

### Bài 26 — Dedup TTL 24 giờ

Những duplicate attempts nào đến hơn24 giờ sau first receipt và có rủi ro được xử lý lại nếu inbox state bị TTL xóa?

### Bài 27 — Replay lần hai

Sau khi materialization 8 effects/62000 cents, chạy lại chính snapshot mà không xóa durable inbox. Số new claims/effects/outbox intents kỳ vọng là bao nhiêu?

### Bài 28 — Crash trước commit

Worker đã claim event trong transaction nhưng crash trước COMMIT. Sau retry, có thể có effect hợp lệ nào và tại sao không được ACK trước?

### Bài 29 — Crash sau commit trước ACK

DB đã commit inbox/effect/outbox, broker không nhận ACK và gửi event lại. Phải xảy ra điều gì?

### Bài 30 — Outbox gửi lặp

Outbox message gửi thành công nhưng worker crash trước khi mark SENT. Điều gì bảo đảm downstream không cấp quyền/hạch toán hai lần?

### Bài 31 — Hai consumers cạnh tranh

Hai workers cùng claim EV002. Unique PK có đủ để biết payload của worker thua có hoàn toàn giống payload worker thắng không?

### Bài 32 — Số tiền và kiểu dữ liệu

Vì sao fixture dùng long/integer cents thay vì double cho amount? Khi có EUR/USD, có thể SUM tất cả cents không?

### Bài 33 — At-least-once và exactly-once

Giải thích vì sao hệ thống nhận 12 attempts nhưng vẫn có 8 business effects, và giới hạn của chữ “exactly once”.

### Bài 34 — Khác nhau giữa source snapshot và event day

Làm sao tái hiện kết quả ngày 20/11 trước và sau khi EV006 được nhận?

### Bài 35 — Chỉ số uniqueness khác timeliness

4 duplicates/12 attempts và 3 late/8 events thuộc những dimension/grain nào? Có nên cộng hai tỷ lệ thành một số chung không?

### Bài 36 — DQ theo sáu chiều

Nêu một phép kiểm cho completeness, validity, accuracy, consistency, uniqueness và timeliness trong pipeline PAY-S1.

### Bài 37 — Invalid timestamp

Một delivery có received_at trước event_at do clock skew hoặc parser bug. Có được tính lateness âm là PASS rất tốt không?

### Bài 38 — Thay cửa sổ late

Nếu đổi closure từ 02:00 sang04:00 UTC, liệu việc giảm số late-after-close có chứng minh latency ingestion tốt hơn?

### Bài 39 — Correct publication

Nếu một report ngày19 đã phát hành22500 cents và sau đó EV007 đến, cần phát hành correction như thế nào để consumer không cộng EV007 hai lần?

### Bài 40 — Capstone production

Thiết kế kiểm soát DATA_QUALITY cho nhiều tỷ events từ Kafka/Pulsar/CDC và data lake/warehouse, có late arrivals qua nhiều ngày, backfill dài hạn, tenant/currency, outbox/external side effects, UNKNOWN reference, lost partitions và corrections. Mô tả contracts, SQL/Java pipeline, expected manifests, idempotency, immutable history, release gates, alerting, rollback và SLA.


### Đáp án và hướng dẫn

1. Có **2 delivery attempts nhưng 1 logical event EV002**. Business idempotency key là **(tenant_id,source_id,event_id)**; attempt_id dùng audit từng lần giao.
2. **12 attempts, 8 logical events, 8 ACCEPT_FIRST, 4 EXACT_REDELIVERY**. Core fixture không có identity conflict.
3. Naive **620+75+50+60+100=905 USD**, inflation **285 USD =28500 cents**; accepted business value vẫn **620 USD**.
4. Duplicate-attempt rate **4/12≈33,33%**. Phép **4/8=50%** là số duplicate attempts trên số logical events, **không cùng denominator/metric contract**.
5. **EV004** (event day19, received20/11 06:00 >20/11 02:00), **EV006** (event day20, received21/11 05:00 >21/11 02:00), **EV007** (event day19, received21/11 05:30 >20/11 02:00).
6. **EV004 trễ 6h30, EV006 trễ 5h40, EV007 trễ 35h30** so event_at. Trong fixture chúng cũng late-after-close, nhưng hai rule **không tương đương về công thức**: một event xảy ra gần boundary hoặc SLA khác có thể chỉ vi phạm một rule.
7. **Event day 20/11 UTC**. Ngày nhận 21/11 thuộc ingestion audit; không dùng để dời tiền sang ngày21.
8. 19/11 gồm **EV001100 +EV00275 +EV00450 +EV00740=265 USD**, unique count **4**.
9. 20/11 gồm **EV003125+EV00580+EV00660=265 USD**, unique count **3**. EV006 đến ngày21 làm revised 20/11 tăng **60 USD**.
10. Closure của 21/11 là **22/11 02:00 UTC**, sau evaluation_as_of **21/11 12:00**. EV008 90 USD chỉ là **provisional**, không thể khẳng định tất cả events của ngày21 đã đến.
11. Có **5 first events** EV001–EV005, amount **100+75+125+50+80=430 USD**. DL06 là redelivery EV002, **không tăng số event hay số tiền**.
12. Deltas: ngày19 **+40 USD**, ngày20 **+60 USD**, ngày21 **+90 USD**; tổng +190. Hai cửa sổ đã đóng được bổ sung **+100 USD =10000 cents**; +90 USD ở ngày21 còn mở.
13. **Không mâu thuẫn.** Source PAY-S1 FINAL nói extract/manifest tám IDs đã được đối soát; cửa sổ event_day21 vẫn OPEN theo rule closure. Chúng là hai trục trạng thái riêng.
14. Vì expected set lấy từ actual sẽ **không nhận diện event bị mất** hoặc partition chưa gửi; COUNT/DIStinct actual có thể vẫn đúng giả. Manifest phải có independent origin/authority.
15. Chỉ còn **7 accepted/580 USD**, late unique count **2**. Source gate **BLOCKED_MANIFEST_OR_PAYLOAD_MISMATCH**, không coi giảm số late là cải thiện.
16. **Có:** 8 accepted events, sum620 USD vẫn đúng, nhưng EV007 thiếu và EV999 thừa. So **expected vs accepted key sets/field-level provenance**, không chỉ COUNT/SUM.
17. **Không**. DL13 là **CONFLICT_SAME_EVENT_ID**, accepted amount giữ **62000 cents**, source gate **HOLD_IDENTITY_CONFLICT** và attempt vào quarantine.
18. **Không.** Cần event identity mới **EV009 PAYMENT_ADJUSTMENT**, target EV003, delta −500 cents, source snapshot PAY-S2 và approval/version; old EV003 payload vẫn bất biến.
19. Sau correction hypothetical: **19/11=265 USD**, **20/11=260 USD**, **21/11=90 USD**; tổng **615 USD =61500 cents**. Ngày21 vẫn provisional tại as_of PAY-S1.
20. **Không.** Source gate **HOLD_SOURCE_NOT_FINAL** dù có đúng 8 observed IDs; finality cần nguồn/cutoff đáng tin.
21. **Không.** State là **HOLD_CHECK_NOT_RUN / ERROR**, không phải pass; cần expected check inventory để biết checker đã chạy đủ.
22. **Đúng 02:00:00** không late vì dùng toán tử >; **02:00:00.001** là late. Comparator là một phần của rule version.
23. Nhóm theo arrival day cho **19/11=175 USD,20/11=255 USD,21/11=190 USD**, tổng vẫn **620 USD**, nhưng event-day allocation sai so với 265/265/90.
24. attempt_id/received_at là **metadata của lần giao**, thay đổi hợp lệ ở redelivery. Immutable business payload giữ event_at, amount, currency, version, event type và các trường nghiệp vụ có liên quan.
25. **Không.** Hash không tự chứng minh schema compatibility, collision impossibility hoặc provenance; phải kiểm canonical fields, source signature/evidence, normalized payload version và bảo vệ digest.
26. **DL06** (EV002 sau30h55), **DL10** (EV004 sau26h), **DL12** (EV001 sau49h50). DL11 chỉ 4h. TTL 24h có nguy cơ quên ba keys trước replays.
27. Chạy lại với durable inbox/effects không bị xóa: **0 newly claimed, 0 new business effects, 0 new outbox intents**; tổng vẫn 8 effects/62000 cents.
28. Claim/effect chưa COMMIT thì transaction **rollback**, replay có thể ghi **một** effect hợp lệ. ACK trước commit có thể làm mất dữ liệu nếu crash và broker không giao lại.
29. Redelivery khớp inbox payload được phân loại exact duplicate, **không tăng amount/hiệu ứng**; broker ACK sau khi đảm bảo state durable.
30. **Destination consumer idempotency** theo stable message ID, processed-message ledger, transaction với side effect nếu có thể; outbox atomic trong DB nguồn chưa đủ để ngăn message delivery lặp.
31. **Không.** Unique PK tránh hai inserts nhưng không phân loại changed payload; worker thua phải so full immutable payload với durable inbox và quarantine khi conflict, trong isolation/locking policy đúng.
32. **Integer/long cents** biểu diễn tiền đúng đơn vị nhỏ nhất và dùng Math.addExact/BigDecimal khi hiển thị; double dễ sai rounding. Không SUM USD+EUR như cùng currency; cần tách currency hoặc chuyển đổi có tỷ giá/version.
33. Broker giao 12 attempts theo at-least-once, nhưng 8 logical keys được business layer apply đúng một lần. “Exactly once” chỉ đúng trong **phạm vi effect/transaction đã kiểm soát**, không nói broker chỉ deliver một lần hay external call luôn một lần.
34. Lưu **REPORT-R1 as-of 20/11 23:59**, event_day20=205 USD, và **REPORT-R2 as-of21/11 12:00**, event_day20=265 USD. Gắn source snapshot, event IDs, policy and revision; không UPDATE mất R1.
35. **4/12** đo uniqueness/reliability ở **attempt grain**; **3/8** đo timeliness ở **logical-event grain**. Không cộng tỷ lệ khác mẫu số thành một “tỷ lệ lỗi chung” nếu không định nghĩa metric thống nhất.
36. **Completeness:** manifest IDs; **Validity:** timestamp/amount/currency/schema; **Accuracy:** amount đối chiếu nguồn chuẩn; **Consistency:** same-ID payload conflict; **Uniqueness:** one business effect per logical key; **Timeliness:** received−event, arrival-after-close và correction lag.
37. **Không.** received_at<event_at có thể là clock skew, timezone parsing hoặc producer timestamp invalid. Ghi reason **INVALID_OR_SKEWED_TIMESTAMP** và phân loại trước khi chấm SLA; không coi độ trễ âm là xử lý siêu nhanh.
38. **Không.** Đổi giờ đóng chỉ thay **label late-after-close**; actual arrival lag không tự giảm. Cần version hóa policy, backtest và stakeholder/SLA approval.
39. Phát **REPORT revision mới** cho 19/11 từ225→265 USD hoặc một correction +40 có **unique revision/event key**, supersedes/lineage và consumer ACK; không gửi replacement và delta như hai additions.
40. Thiết kế: immutable source snapshots, independent manifests theo tenant/currency/window, identity key scoped + payload canonicalization/version, schema/timestamp validity checks, first/duplicate/conflict outcomes, transactional inbox/business effects/outbox, event-time aggregates với allowed-lateness/retraction/correction policy, source FINAL/checker inventory, release gate/provisional/HOLD, versioned reports/consumer idempotency, historical as-of audit, source/partition drift monitoring, DLQ/replay/backfill retention, security/IAM, 6-DQ-dimension metrics, chaos/mutation tests, incident runbook và rollback/reconciliation theo event IDs.

## 15. Checklist trước khi triển khai

- [ ] Xác định **business goal**, consumer, số liệu và tác động của double effect.
- [ ] Ghi event grain, event_id scope, tenant/source/currency và event type.
- [ ] Tách **attempt ID** khỏi **logical event ID** và **report revision ID**.
- [ ] Định nghĩa event_at/received_at/processing_at/evaluation_as_of rõ timezone.
- [ ] Có quy định allowed lateness, window closure và watermark theo engine.
- [ ] Ghi rule version cho **late-after-close** và **ingestion SLA** riêng.
- [ ] Có **independent expected-ID manifest**, source inventory và FINAL status.
- [ ] Kiểm missing/extra IDs, không chỉ COUNT/sum match.
- [ ] Kiểm duplicate transport attempts và logical event uniqueness riêng.
- [ ] Kiểm **negative ingestion lag**, invalid event time, future timestamps.
- [ ] Kiểm amount và currency/schema version, không cộng sai đơn vị.
- [ ] Không coi NULL, invalid hoặc checker ERROR/NOT_RUN là PASS.
- [ ] Dùng immutable event payload with source version và evidence.
- [ ] Canonicalization/payload digest có version, không dựa riêng hash.
- [ ] Phân loại ACCEPT_FIRST/EXACT_REDELIVERY/CONFLICT_SAME_EVENT_ID.
- [ ] Conflict cùng ID nhưng khác payload luôn **quarantine/HOLD**.
- [ ] Không dùng last-arrival-wins để thay immutable business event.
- [ ] Không dùng broker offset/attempt tag làm global idempotency key.
- [ ] Không dùng TTL state ngắn hơn replay/backfill horizon khi không có durable fallback.
- [ ] Có durable inbox với uniqueness và concurrent claim safeguards.
- [ ] Có atomic transaction cho inbox + business effect + outbox intent.
- [ ] Không ACK broker trước khi durable transaction commit.
- [ ] Kiểm crash-before-commit và crash-after-commit-before-ACK.
- [ ] Kiểm outbox worker retry và downstream idempotent consumer.
- [ ] Tách ingestion/idempotent effect/publication idempotency.
- [ ] Tính business aggregate bằng **event day**, không arrival day.
- [ ] Có golden expectation 8 logical IDs / 62000 cents trên fixture.
- [ ] Có golden per-day expected amounts 26500/26500/9000.
- [ ] Có expected four exact duplicates, three unique late events.
- [ ] Có test partial checkpoint trước late arrival (43000 cents).
- [ ] Có test replay identical snapshot -> **0 effects mới**.
- [ ] Có test changed payload dưới cùng ID -> HOLD.
- [ ] Có test lost EV007 -> manifest mismatch.
- [ ] Có test swap EV007→EV999 dù count/sum không đổi.
- [ ] Có test changed first payload mà không duplicate -> mismatch oracle.
- [ ] Có test TTL24h không đủ cho DL06/DL10/DL12.
- [ ] Có test comparator > vs >= tại closure boundary.
- [ ] Có test timezone/day grouping và window-open status.
- [ ] Có test source FINAL=false và checker NOT_RUN.
- [ ] Có metric contracts với đúng numerator/denominator/grain.
- [ ] Không báo window FINAL khi closure hoặc proof chưa đủ.
- [ ] Có policy late event vào closed window, side output hay correction.
- [ ] Correction hợp lệ có **new event ID, target, delta/replacement semantics**.
- [ ] Correction và report revisions là immutable, có supersedes/approval.
- [ ] Không gửi cùng lúc replacement và delta như hai additions.
- [ ] Có consumer acknowledgment, idempotency key và replay/reconciliation.
- [ ] Có security/PII minimization, encrypted evidence, least privilege.
- [ ] Có metrics theo đủ sáu chiều DATA_QUALITY.
- [ ] Có owner, SLA và runbook cho missing, conflict, late, duplicate, outbox failure.
- [ ] Có quan sát watermark idle partitions, latency distribution và correction aging.
- [ ] Có rollback/compensation khi external effect đã bị nhân đôi.
- [ ] Có source/checker/consumer release gate fail-closed trước publish.
- [ ] Không gọi hoàn thành học thuật chỉ vì synthetic golden assertions PASS.

**Kết luận:** **Kiểm tra dữ liệu đến muộn và tính lũy đẳng khi chạy lại** đòi hỏi quản lý đồng thời **event-time correctness, independent population manifest, stable logical identity, immutable payload, transactional business effects và versioned publication**. Trên fixture có **8 events, 12 attempts**, một pipeline đúng chấp nhận **62000 cents** chứ không phải tổng naive **90500 cents**; **4 redeliveries không sinh effect mới**, còn **3 late events** vẫn được đặt về đúng event day. Source snapshot PAY-S1 có thể đã đủ eight IDs trong khi cửa sổ 21/11 còn OPEN. Một conflict cùng ID phải **HOLD**; một business correction hợp lệ phải có ID/revision mới. PostgreSQL giúp kiểm manifest, transaction và gate; Java 17 giúp kiểm replay/invariants; **hệ thống durable, release approvals, audit, outbox consumer idempotency và recovery runbook** mới biến tính lũy đẳng thành đảm bảo vận hành thay vì chỉ là một phép COUNT DISTINCT.
