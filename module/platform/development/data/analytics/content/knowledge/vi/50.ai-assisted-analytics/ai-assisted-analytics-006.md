# Đối soát SQL do AI sinh với truy vấn chuẩn và mẫu tính tay

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao SQL do AI sinh chỉ là bản nháp cần được kiểm chứng bằng metric contract, schema và dữ liệu thực tế.
2. Phân biệt **query đúng cú pháp**, **query đúng metric** và **query đủ tin cậy để dùng cho quyết định**.
3. Phát hiện các lỗi thường gặp do AI tạo ra: sai grain, join fanout, đổi LEFT JOIN thành inner semantics, sai denominator, status filter, time window, timezone, NULL và đơn vị.
4. Viết một **truy vấn chuẩn (canonical query)** từ định nghĩa nghiệp vụ và grain đã thống nhất.
5. Đối chiếu kết quả SQL với **mẫu tính tay nhỏ**, truy vấn độc lập và phép kiểm tra bất biến.
6. Thiết kế test cases, reconciliation checks, differential tests và regression tests để phát hiện lỗi khi schema hoặc dữ liệu thay đổi.
7. Dùng Python/pandas hoặc base R để tái lập kết quả canonical, mô phỏng query sai và giải thích chênh lệch.
8. Đánh giá truy vấn theo nhiều chiều: semantics, correctness, performance, security, provenance và khả năng tái lập.
9. Dùng AI có kiểm soát: cung cấp context đủ rõ, yêu cầu giải thích assumptions, kiểm tra SQL dialect và review từng thay đổi.
10. Viết kết luận có giới hạn, chỉ phát hành metric sau khi đối soát đạt và có owner chịu trách nhiệm.

Bài thuộc chương **Phân tích có AI hỗ trợ** của dịch vụ **DATA_ANALYTICS**. Dịch vụ chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, sử dụng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Khi AI hỗ trợ viết SQL, trách nhiệm xác định metric, kiểm tra dữ liệu và diễn giải kết quả vẫn thuộc analyst và owner của dữ liệu.

> **Nguyên tắc:** SQL chạy được chưa chắc tính đúng; kết quả khớp một con số cũng chưa đủ chứng minh query đúng. Hãy đối chiếu định nghĩa, grain, nhiều test cases và mẫu tính độc lập.

**Dữ liệu trong bài:** Tất cả bảng, IDs, timestamp và kết quả dưới đây là fixture giả định để học tập. Không có PRACTICE_CONTEXT bổ sung; SPECIAL_NOTE được giao là rỗng. Các ví dụ query theo **PostgreSQL**; cú pháp cần điều chỉnh khi dùng BigQuery, Snowflake, SQL Server hoặc engine khác.

## 1. Vì sao cần đối soát SQL do AI sinh?

### 1.1. SQL hợp lệ vẫn có thể trả lời sai câu hỏi

Một AI có thể:

- Viết đúng cú pháp nhưng hiểu sai “booking conversion”.
- Dùng COUNT(*) sau join làm số session tăng lên.
- Join bảng event nhiều dòng/booking khiến GBV bị nhân bản.
- Đặt điều kiện của bảng bên phải trong WHERE, làm LEFT JOIN hoạt động như inner join.
- Đếm booking thay cho số session chuyển đổi.
- Lọc theo ngày booking thay cho ngày session.
- Tính conversion trên các session đã có booking, vô tình bỏ nhóm không chuyển đổi khỏi denominator.
- Gộp status cancelled với confirmed.
- Dùng AVG(rate) thay cho ratio-of-sums.
- Bỏ qua timezone, late-arriving events hoặc maturity.
- Thay NULL bằng 0 khi NULL có nghĩa “chưa quan sát”.

Query có thể chạy rất nhanh, trả số tròn đẹp và vẫn sai một cách nhất quán.

### 1.2. Ba tầng review

| Tầng | Câu hỏi | Bằng chứng cần |
| --- | --- | --- |
| **Syntax/engine** | SQL có parse và chạy trên đúng engine/version? | Dry run, explain/compile, engine dialect |
| **Metric semantics** | Query có đo đúng population, grain, numerator, denominator, period và status? | Metric contract, canonical definition, data lineage |
| **Result correctness** | Kết quả có đối soát độc lập và ổn định qua test cases? | Hand calculation, golden fixture, independent query, invariants |

Một query vượt tầng syntax chưa tự vượt hai tầng sau. Không dùng kết quả của AI làm “ground truth” để xác minh chính AI.

### 1.3. Quy trình đối soát

1. Chốt câu hỏi và metric contract trước khi prompt AI.
2. Kiểm tra schema/grain và quan hệ các bảng.
3. Yêu cầu AI sinh query kèm giải thích từng join/filter/aggregation.
4. Viết hoặc xác định canonical query dựa trên contract.
5. Tạo mẫu dữ liệu nhỏ có thể tính tay.
6. Chạy cả hai query trong môi trường đọc an toàn và so sánh output theo đúng grain.
7. Thử dữ liệu biên: no booking, cancellation, duplicate, late event, zero denominator, multiple events.
8. Điều tra từng chênh lệch; không chỉnh tolerance để ép hai kết quả bằng nhau.
9. Kiểm tra performance, permissions và data leakage.
10. Lưu SQL, version, snapshot, expected output, test result và người review.

## 2. Chốt metric contract trước khi viết SQL

### 2.1. Câu hỏi kinh doanh

“Trong tuần 02–08/11/2026, session-to-qualified-booking conversion rate theo channel là bao nhiêu? Có bao nhiêu eligible sessions, converting sessions, qualified bookings và GBV?”

### 2.2. Contract của fixture

| Thành phần | Định nghĩa |
| --- | --- |
| **Reporting population** | Sessions có eligible = TRUE |
| **Session grain** | Một dòng/session trong bảng sessions |
| **Booking grain** | Một dòng/booking trong bảng bookings |
| **Session period** | Session start trong tuần local 02/11–08/11/2026 |
| **Timezone** | Asia/Ho_Chi_Minh (UTC+07) |
| **Storage timestamps** | UTC |
| **Conversion window** | Booking tạo từ session start đến trước session start + 7 ngày |
| **Qualified booking** | Booking có status = confirmed trong conversion window |
| **Converting session** | Eligible session có ít nhất một qualified booking |
| **CR** | Unique converting eligible sessions / unique eligible sessions |
| **Booking count** | Số qualified booking_id duy nhất |
| **GBV** | Tổng amount_vnd của qualified bookings, đơn vị VND |
| **Channel** | channel_at_start, cố định tại thời điểm session start |
| **Maturity** | Reporting period đã đóng conversion window và ingestion buffer theo policy |

**Giả định fixture:** mỗi session_id có tối đa một dòng trong sessions, mỗi booking_id có một dòng canonical trong bookings, và mỗi session có tối đa một qualified booking. Các bảng event có thể có nhiều dòng cho một booking. Production có thể cho phép nhiều booking/session; khi đó conversion vẫn là session-level binary, booking count là transaction count, và query phải được điều chỉnh theo contract thật.

### 2.3. Những định nghĩa phải chốt trước khi hỏi AI

- “Booking” là created, confirmed, paid hay completed?
- Có loại cancellation/refund/fraud/test bookings không?
- Attribution là last-touch, first-touch hay gắn theo session?
- Conversion window là 1, 7 hay 30 ngày?
- Denominator là sessions, users hay unique eligible sessions?
- Channel được xác định tại session start hay profile hiện tại?
- Tuần bắt đầu thứ Hai hay Chủ nhật, theo timezone nào?
- Late events và restatements xử lý ra sao?
- GBV là gross booking value hay net amount sau refund/discount?

Nếu những điểm này chưa thống nhất, AI không thể tự suy ra câu trả lời đúng từ tên cột.

## 3. Fixture nhỏ để tính tay

### 3.1. Bảng sessions

| session_id | user_id | session_start_utc | channel_at_start | eligible |
| --- | --- | --- | --- | --- |
| s-001 | u-01 | 2026-11-02 02:00:00 | Organic | TRUE |
| s-002 | u-02 | 2026-11-02 02:10:00 | Paid | TRUE |
| s-003 | u-03 | 2026-11-03 03:00:00 | Paid | TRUE |
| s-004 | u-04 | 2026-11-04 01:00:00 | Organic | TRUE |
| s-005 | u-05 | 2026-11-05 02:00:00 | Paid | FALSE |
| s-006 | u-06 | 2026-11-06 02:00:00 | Organic | TRUE |

### 3.2. Bảng bookings

| booking_id | session_id | booking_created_utc | amount_vnd | status |
| --- | --- | --- | ---: | --- |
| b-001 | s-001 | 2026-11-02 02:20:00 | 1.200.000 | confirmed |
| b-002 | s-002 | 2026-11-02 02:50:00 | 850.000 | confirmed |
| b-003 | s-003 | 2026-11-03 03:30:00 | 700.000 | cancelled |
| b-004 | s-006 | 2026-11-06 02:30:00 | 2.000.000 | confirmed |

### 3.3. Bảng booking_events

Một booking có thể phát sinh nhiều event:

| event_id | booking_id | event_type | event_at_utc |
| --- | --- | --- | --- |
| e-001 | b-001 | created | 2026-11-02 02:20:00 |
| e-002 | b-001 | confirmed | 2026-11-02 02:25:00 |
| e-003 | b-001 | payment_authorized | 2026-11-02 02:26:00 |
| e-004 | b-002 | created | 2026-11-02 02:50:00 |
| e-005 | b-002 | confirmed | 2026-11-02 02:55:00 |
| e-006 | b-003 | created | 2026-11-03 03:30:00 |
| e-007 | b-003 | cancelled | 2026-11-03 04:00:00 |
| e-008 | b-004 | created | 2026-11-06 02:30:00 |
| e-009 | b-004 | confirmed | 2026-11-06 02:35:00 |
| e-010 | b-004 | payment_authorized | 2026-11-06 02:36:00 |

### 3.4. Kỳ báo cáo và maturity

- Reporting window local: **02/11/2026 00:00 đến trước 09/11/2026 00:00**, Asia/Ho_Chi_Minh.
- Tương đương UTC: **01/11/2026 17:00 đến trước 08/11/2026 17:00**.
- Conversion window: 7 ngày sau session start.
- Ingestion buffer: 24 giờ.
- Snapshot as-of: **18/11/2026 09:00 UTC+07**.
- Watermark: **17/11/2026 00:00 UTC+07**.

Theo policy giả định của fixture, cohort đã đủ maturity. Đây không phải SLA production.

### 3.5. Mẫu tính tay

**Eligible sessions:** s-001, s-002, s-003, s-004, s-006 → **5**. s-005 không vào denominator.

**Qualified bookings:** b-001, b-002, b-004 → **3**. b-003 đã cancelled.

**Converting sessions:** s-001, s-002, s-006 → **3**.

| Channel | Eligible sessions | Converting sessions | CR | Qualified bookings | GBV (VND) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Organic | 3 | 2 | 2/3 = **66,6667%** | 2 | **3.200.000** |
| Paid | 2 | 1 | 1/2 = **50%** | 1 | **850.000** |
| **Total** | **5** | **3** | **3/5 = 60%** | **3** | **4.050.000** |

**Đây là golden result** cho contract và fixture này. Nếu query khác kết quả, cần tìm lý do ở semantics, join, filters hoặc data.

## 4. Một query AI sinh ra có thể sai như thế nào?

### 4.1. Query sai nhưng trông có vẻ hợp lý

Giả sử AI được yêu cầu tính CR, booking count và GBV theo channel, rồi sinh query PostgreSQL:

~~~sql
-- INTENTIONALLY INCORRECT: demonstration only.
SELECT
    s.channel_at_start AS channel,
    COUNT(DISTINCT s.session_id) AS eligible_sessions,
    COUNT(DISTINCT b.booking_id) AS qualified_bookings,
    COUNT(DISTINCT s.session_id)
        FILTER (WHERE b.booking_id IS NOT NULL)
        AS converting_sessions,
    (
        COUNT(DISTINCT s.session_id)
            FILTER (WHERE b.booking_id IS NOT NULL)
    )::numeric
        / NULLIF(COUNT(DISTINCT s.session_id), 0)
        AS conversion_rate,
    SUM(b.amount_vnd) AS gbv_vnd
FROM sessions AS s
LEFT JOIN bookings AS b
    ON b.session_id = s.session_id
LEFT JOIN booking_events AS e
    ON e.booking_id = b.booking_id
WHERE s.eligible = TRUE
  AND b.status = 'confirmed'
  AND e.event_type IN (
      'created', 'confirmed', 'payment_authorized'
  )
  AND s.session_start_utc >=
      TIMESTAMPTZ '2026-11-01 17:00:00+00'
  AND s.session_start_utc <
      TIMESTAMPTZ '2026-11-08 17:00:00+00'
GROUP BY s.channel_at_start;
~~~

Query có thể parse và chạy, nhưng mắc ít nhất hai lỗi:

1. Điều kiện b.status và e.event_type trong WHERE loại các sessions không có booking confirmed. LEFT JOIN bị biến thành inner semantics; denominator chỉ còn sessions đã chuyển đổi. CR có thể thành 100%.
2. Một booking có nhiều event. Join booking_events tạo nhiều dòng cho cùng booking; SUM(amount_vnd) bị nhân bản.

Ngoài ra, tên cột qualified_bookings dễ khiến người đọc nghĩ chỉ có một booking/session; cần contract rõ. Query cũng không trả denominator gốc để kiểm tra conversion population.

### 4.2. Tính chính xác kết quả sai từ fixture

Sau filter trong WHERE, chỉ còn:

- Organic: s-001/b-001 có 3 events; s-006/b-004 có 3 events.
- Paid: s-002/b-002 có 2 events.
- s-003/b-003 bị cancelled nên bị loại.
- s-004 không có booking nên bị loại.

| Channel | Sessions còn lại | Booking IDs distinct | Event rows | CR sai |
| --- | ---: | ---: | ---: | ---: |
| Organic | 2 | 2 | 6 | 2/2 = **100%** |
| Paid | 1 | 1 | 2 | 1/1 = **100%** |
| **Total** | **3** | **3** | **8** | **3/3 = 100%** |

GBV sai:

\[
1.200.000\times3+
2.000.000\times3+
850.000\times2
=\boxed{11.300.000\text{ VND}}.
\]

GBV đúng chỉ là:

\[
1.200.000+2.000.000+850.000
=\boxed{4.050.000\text{ VND}}.
\]

Query sai làm CR từ 60% thành 100% và GBV tăng giả tạo lên 11,3 triệu VND. Đây không phải sai số làm tròn; đây là sai population và join cardinality.

### 4.3. Vì sao COUNT(DISTINCT) không sửa được mọi thứ?

- COUNT(DISTINCT session_id) trong query sai chỉ đếm **sessions còn lại sau WHERE**, không khôi phục sessions bị loại.
- COUNT(DISTINCT booking_id) có thể sửa số booking bị lặp do event join, nhưng không sửa SUM(amount).
- SUM(DISTINCT amount_vnd) không phải cách sửa GBV: hai booking khác nhau có thể có cùng amount, khi đó DISTINCT sẽ loại nhầm một khoản tiền hợp lệ.
- DISTINCT có thể che duplicate do lỗi upstream thay vì làm lộ lỗi.

Phải xử lý đúng grain và cardinality trước khi aggregate.

## 5. Viết truy vấn chuẩn theo metric contract

### 5.1. Tách eligible sessions khỏi booking facts

Canonical query:

~~~sql
-- PostgreSQL.
-- Timestamps are TIMESTAMPTZ stored/compared in UTC.
WITH eligible_sessions AS (
    SELECT
        session_id,
        channel_at_start,
        session_start_utc
    FROM sessions
    WHERE eligible = TRUE
      AND session_start_utc >=
          TIMESTAMPTZ '2026-11-01 17:00:00+00'
      AND session_start_utc <
          TIMESTAMPTZ '2026-11-08 17:00:00+00'
),
qualified_bookings_by_session AS (
    SELECT
        s.session_id,
        COUNT(*) AS qualified_booking_count,
        SUM(b.amount_vnd) AS qualified_gbv_vnd
    FROM eligible_sessions AS s
    JOIN bookings AS b
      ON b.session_id = s.session_id
     AND b.booking_created_utc >= s.session_start_utc
     AND b.booking_created_utc <
         s.session_start_utc + INTERVAL '7 days'
    WHERE b.status = 'confirmed'
    GROUP BY s.session_id
),
channel_rollup AS (
    SELECT
        s.channel_at_start AS channel,
        COUNT(*) AS eligible_sessions,
        COUNT(*) FILTER (
            WHERE COALESCE(q.qualified_booking_count, 0) > 0
        ) AS converting_sessions,
        SUM(COALESCE(q.qualified_booking_count, 0))
            AS qualified_booking_count,
        SUM(COALESCE(q.qualified_gbv_vnd, 0))
            AS gbv_vnd
    FROM eligible_sessions AS s
    LEFT JOIN qualified_bookings_by_session AS q
      ON q.session_id = s.session_id
    GROUP BY s.channel_at_start
)
SELECT
    channel,
    eligible_sessions,
    converting_sessions,
    converting_sessions::numeric /
        NULLIF(eligible_sessions, 0) AS conversion_rate,
    qualified_booking_count,
    gbv_vnd
FROM channel_rollup
ORDER BY channel;
~~~

### 5.2. Vì sao query này giữ đúng metric?

1. CTE eligible_sessions lọc population bằng session start trong UTC window; sessions không convert vẫn ở đây.
2. Booking được kiểm tra theo session ID, status và conversion window; booking cancelled không vào numerator/GBV.
3. qualified_bookings_by_session aggregate booking facts về tối đa một dòng/session trước khi join ngược về sessions.
4. LEFT JOIN giữ mọi eligible sessions, kể cả session không có booking.
5. converting_sessions đếm session có ít nhất một qualified booking; qualified_booking_count đếm giao dịch.
6. GBV cộng mỗi booking đúng một lần theo booking grain.
7. NULL ở booking rollup được coalesce về 0 chỉ sau khi đã xác định session hợp lệ không có qualified booking; đây là số đếm/amount trong scope, không phải thay missing outcome tùy tiện.
8. NULLIF bảo vệ denominator 0; nếu không có sessions, conversion_rate trả NULL/N/A thay vì chia cho 0.

### 5.3. Expected output để đối chiếu

| Channel | Eligible sessions | Converting sessions | CR | Qualified bookings | GBV (VND) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Organic | 3 | 2 | 0,666667 | 2 | 3.200.000 |
| Paid | 2 | 1 | 0,500000 | 1 | 850.000 |
| **Total** | **5** | **3** | **0,600000** | **3** | **4.050.000** |

Tổng theo channel phải đối soát với toàn population. Không lấy trung bình CR của Organic và Paid:

\[
\frac{0{,}666667+0{,}5}{2}\approx58{,}333\%
\]

Đó không phải CR tổng. CR tổng là ratio-of-sums:

\[
\frac{2+1}{3+2}=\boxed{60\%}.
\]

### 5.4. Một query độc lập cho converting sessions

Để đối chiếu riêng numerator/denominator, có thể dùng EXISTS:

~~~sql
WITH eligible_sessions AS (
    SELECT session_id, channel_at_start, session_start_utc
    FROM sessions
    WHERE eligible = TRUE
      AND session_start_utc >=
          TIMESTAMPTZ '2026-11-01 17:00:00+00'
      AND session_start_utc <
          TIMESTAMPTZ '2026-11-08 17:00:00+00'
)
SELECT
    s.channel_at_start AS channel,
    COUNT(*) AS eligible_sessions,
    COUNT(*) FILTER (
        WHERE EXISTS (
            SELECT 1
            FROM bookings AS b
            WHERE b.session_id = s.session_id
              AND b.status = 'confirmed'
              AND b.booking_created_utc >= s.session_start_utc
              AND b.booking_created_utc <
                  s.session_start_utc + INTERVAL '7 days'
        )
    ) AS converting_sessions
FROM eligible_sessions AS s
GROUP BY s.channel_at_start
ORDER BY s.channel_at_start;
~~~

EXISTS trả lời câu hỏi session có ít nhất một qualified booking hay không; nó không nhân session rows khi một session có nhiều bookings. Query độc lập này không tính GBV, nên vẫn cần booking-grain rollup riêng.

### 5.5. Kiểm tra tổng và tỷ lệ bằng SQL

~~~sql
WITH result AS (
    -- Replace this CTE with the canonical query's channel_rollup.
    SELECT
        'Organic'::text AS channel,
        3::bigint AS eligible_sessions,
        2::bigint AS converting_sessions,
        (2.0/3.0)::numeric AS conversion_rate,
        2::bigint AS qualified_booking_count,
        3200000::numeric AS gbv_vnd
    UNION ALL
    SELECT
        'Paid', 2, 1, 1, 850000
)
SELECT
    SUM(eligible_sessions) AS eligible_sessions,
    SUM(converting_sessions) AS converting_sessions,
    SUM(converting_sessions)::numeric /
        NULLIF(SUM(eligible_sessions), 0) AS conversion_rate,
    SUM(qualified_booking_count) AS qualified_bookings,
    SUM(gbv_vnd) AS gbv_vnd
FROM result;
~~~

Expected: eligible=5, converting=3, CR=0,6, qualified bookings=3, GBV=4.050.000 VND. CTE trên là golden fixture để test aggregation; production cần thay bằng canonical CTE thực và đối soát với source snapshot.

## 6. Yêu cầu AI sinh SQL như thế nào?

### 6.1. Prompt nên có contract, không chỉ có câu hỏi

Một prompt có thể tái sử dụng:

~~~text
Bạn là trợ lý viết SQL cho PostgreSQL.
Chỉ tạo SELECT/CTE read-only; không INSERT, UPDATE, DELETE,
DDL, stored procedure hoặc truy cập bảng ngoài danh sách.

Business question:
Tính session-to-qualified-booking conversion theo channel
cho reporting window đã cho.

Metric contract:
- sessions: một dòng/session; session_id unique.
- bookings: một dòng/booking; booking_id unique.
- booking_events: nhiều dòng/booking.
- denominator: eligible sessions theo session_start.
- numerator: eligible sessions có ít nhất một booking confirmed
  trong 7 ngày kể từ session_start.
- channel: channel_at_start.
- GBV: sum amount_vnd của confirmed bookings trong window.
- storage timestamp: timestamptz UTC.
- reporting timezone: Asia/Ho_Chi_Minh.
- period: [2026-11-01 17:00:00+00,
           2026-11-08 17:00:00+00).

Trước khi viết query:
1. Nêu grain và cardinality của mỗi join.
2. Nêu cách giữ sessions không có booking trong denominator.
3. Giải thích vì sao event table không được nhân booking amount.
4. Nêu cách xử lý cancelled, NULL, zero denominator và late data.
5. Nêu các giả định cần xác minh thay vì tự đoán.

Sau đó:
- Viết query theo PostgreSQL.
- Tách eligible population và booking aggregation.
- Trả numerator, denominator, rate, booking count và GBV.
- Ghi chú các phần cần thay nếu production cho phép
  nhiều booking/session.
- Đưa ra ít nhất 5 test cases và expected behavior.
- Không tuyên bố query đã chạy hoặc đã đúng nếu chưa thực thi.
~~~

### 6.2. Hỏi AI giải thích từng đoạn

Sau khi nhận query, yêu cầu AI lập bảng:

| Thành phần | Câu hỏi reviewer phải trả lời |
| --- | --- |
| FROM | Bảng gốc có đúng grain và population? |
| JOIN | Cardinality 1:1, 1:N hay N:M? Có fanout? |
| WHERE | Điều kiện nào làm mất rows? Filter đặt ở WHERE hay ON có chủ đích? |
| GROUP BY | Output grain là gì? Có thể cộng lại được không? |
| COUNT | Đếm row, entity hay event? |
| SUM | Mỗi amount có thể xuất hiện bao nhiêu lần? |
| Date filter | Filter event time nào? UTC hay local? Inclusive/exclusive? |
| Status | Status nào được tính và vì sao? |
| NULL | Unknown, no event hay not mature? |
| Denominator | Có giữ cả entities không convert? |

Yêu cầu giải thích không thay thế kiểm tra; nó giúp reviewer nhìn ra assumption để thử thách.

### 6.3. Không cho AI tự phát minh schema

Chỉ cung cấp schema, columns, types, grain và relationship đã được xác minh. Nếu tên cột không rõ, yêu cầu AI đặt câu hỏi hoặc đánh dấu assumption. Không để AI suy từ các tên gần giống như:

- created_at vs session_start_at.
- booking_status vs payment_status.
- gross_amount vs net_amount.
- channel_at_start vs current_channel.
- user_id vs session_id.

Tên cột không phải data dictionary.

### 6.4. Yêu cầu query read-only và giới hạn phạm vi

Trong môi trường thực:

- Chạy bằng service account chỉ có SELECT trên các nguồn cần thiết.
- Chặn multi-statement hoặc DDL/DML nếu workflow không cần.
- Giới hạn date range, row scan, runtime và output size.
- Dùng parameterized queries cho user inputs.
- Không paste credentials, tokens hoặc raw personal data vào prompt.
- Review dynamic SQL, UDF và external functions.
- Không thực thi SQL AI sinh trên production trước khi review và test.

## 7. Test matrix để bắt lỗi trước khi publish

### 7.1. Golden tests

| Test | Input variation | Expected |
| --- | --- | --- |
| **T01** | Fixture chuẩn | 5 eligible, 3 converting, CR60%, 3 bookings, GBV4.050.000 |
| **T02** | Session không booking | Vẫn ở denominator, không tăng numerator |
| **T03** | Booking cancelled | Không vào qualified numerator/count/GBV |
| **T04** | Một booking có 3 events | Booking count và GBV không nhân ba |
| **T05** | Ineligible session có booking | Không vào population |
| **T06** | Booking ngoài 7-day window | Không qualify |
| **T07** | Booking đúng ngày nhưng ngoài session period | Không đưa session vào cohort |
| **T08** | Denominator bằng0 | CR NULL/N/A, không chia cho0 |
| **T09** | Hai booking cùng amount | Cả hai amount vẫn được cộng |
| **T10** | Unknown channel | Fail/warn theo taxonomy policy, không âm thầm drop |
| **T11** | Duplicate booking_id | Fail hoặc quarantine theo contract |
| **T12** | Missing source partition | Không publish metric kỳ chưa complete |

### 7.2. Differential tests

Chạy:

- AI-drafted query.
- Canonical query đã được reviewer xác nhận.
- Independent query hoặc script tính tay trên golden fixture.

So sánh output ở cùng grain và cùng metric columns. Nếu khác:

1. Xác định row/group đầu tiên lệch.
2. Truy ngược numerator/denominator và source IDs.
3. Kiểm tra join cardinality, filters, status, time window.
4. Phân loại lỗi query, data contract hay snapshot mismatch.
5. Sửa một nguyên nhân, chạy lại toàn bộ test suite.

Không chỉ so grand total. Hai channel có thể sai ngược chiều nhưng tổng tình cờ khớp.

### 7.3. Invariants và property-based checks

Các bất biến hữu ích:

- Converting sessions không vượt eligible sessions.
- CR nằm trong [0,1] khi numerator/denominator là binary session counts.
- Tổng eligible sessions theo channel bằng eligible sessions toàn population nếu channel phân hoạch đầy đủ.
- GBV bằng tổng qualified booking amounts tại booking grain.
- Thêm một event duplicate không được thay đổi session CR hay booking GBV.
- Thêm một booking cancelled không được tăng qualified count/GBV.
- Đổi thứ tự dòng input không được đổi output.
- Chạy lại cùng snapshot/config phải cho cùng kết quả trong tolerance đã định.

Property-based tests có thể sinh nhiều dữ liệu ngẫu nhiên để thử các bất biến; vẫn cần golden examples để giữ các tình huống nghiệp vụ dễ hiểu.

### 7.4. Metamorphic tests

Khi không có expected output cho mọi dataset, hãy thay đổi input theo cách biết trước kết quả phải biến đổi thế nào:

| Biến đổi có kiểm soát | Kết quả mong đợi |
| --- | --- |
| Thêm event phụ cho booking hiện có | CR, booking count, GBV không đổi |
| Thêm session eligible không booking | Denominator +1, numerator giữ nguyên, CR không tăng |
| Thêm booking confirmed mới hợp lệ cho session chưa convert | Converting sessions +1, booking count +1, GBV tăng đúng amount |
| Thêm booking cancelled | Qualified metrics không đổi |
| Thêm booking sau conversion window | Qualified metrics không đổi |
| Đổi channel của một session theo source fixture | Tổng không đổi; breakdown thay đổi theo channel |
| Nhân đôi một row session | Validation phải fail; query không được lặng lẽ đếm đôi |

Metamorphic test không chứng minh query đúng toàn diện, nhưng giúp phát hiện logic phụ thuộc ngoài ý muốn.

### 7.5. Tolerance và numeric comparisons

- Counts/IDs thường phải khớp chính xác.
- Currency decimals cần quy tắc precision/rounding rõ.
- Floating rates có thể so bằng tolerance nhỏ sau khi đối chiếu numerator/denominator.
- Không so text-formatted percentages nếu số gốc khác precision.
- Không đặt tolerance rộng để che mismatch thực.

Nếu CR hiển thị 60,0% ở cả hai query, vẫn cần so numerator=3 và denominator=5. Một query 6/10 cũng cho 60% nhưng có thể đang đo sai population.

## 8. Những lỗi SQL cần rà soát theo từng pattern

| Pattern | Nguy cơ | Cách kiểm tra/sửa |
| --- | --- | --- |
| LEFT JOIN rồi filter right table ở WHERE | Mất entities không match | Chuyển điều kiện phù hợp vào ON/CTE; kiểm tra NULL rows |
| Join event log trước aggregate | Fanout, SUM bị nhân | Aggregate event/booking về grain trước join hoặc dùng EXISTS |
| COUNT(*) | Đếm rows sau join | Đếm đúng entity key hoặc grain đã aggregate |
| COUNT(DISTINCT) mọi thứ | Che lỗi và tăng chi phí | Sửa grain/cardinality trước |
| SUM(DISTINCT amount) | Loại nhầm giao dịch cùng amount | Sum tại booking grain unique |
| AVG(group_rate) | Sai weighting | Ratio-of-sums theo estimand |
| Filter booking date thay session date | Sai cohort | Dùng event time của population definition |
| Status != cancelled | NULL có thể bị loại hoặc semantics không rõ | Explicit allowed status |
| COALESCE mọi NULL thành0 | Che unknown/not mature | Phân biệt no matching row với missing outcome |
| BETWEEN timestamp endpoints | Inclusive cả hai đầu, có thể overlap kỳ | Dùng [start, end) |
| Local timestamp không timezone | Gán nhầm ngày/tuần | Normalize UTC, chuyển timezone khi định kỳ |
| SELECT * | Schema drift, duplicate columns | Chọn cột tường minh |
| GROUP BY ordinal | Dễ sai khi đổi select list | Group by named expressions/columns |
| Window function sau fanout | Rank/lag bị lặp | Chốt grain trước window |
| DISTINCT sau join | Che nguyên nhân duplicate | Validate keys và join cardinality |
| LIMIT để “test” logic | Có thể bỏ record hiếm gây lỗi | Dùng fixture kiểm soát và partition sampling |

## 9. Thực hành Python: canonical result và query sai

Các ví dụ dùng **Python 3, pandas và NumPy**. Dữ liệu được khai báo trong bài, không cần file ngoài. Chạy các khối theo thứ tự trong cùng một session. Đây là code hướng dẫn, chưa được thực thi trong quy trình soạn bài.

### 9.1. Tạo ba DataFrames

~~~python
import pandas as pd
import numpy as np

sessions = pd.DataFrame([
    ("s-001", "u-01", "2026-11-02 02:00:00", "Organic", True),
    ("s-002", "u-02", "2026-11-02 02:10:00", "Paid", True),
    ("s-003", "u-03", "2026-11-03 03:00:00", "Paid", True),
    ("s-004", "u-04", "2026-11-04 01:00:00", "Organic", True),
    ("s-005", "u-05", "2026-11-05 02:00:00", "Paid", False),
    ("s-006", "u-06", "2026-11-06 02:00:00", "Organic", True),
], columns=[
    "session_id", "user_id", "session_start_utc",
    "channel_at_start", "eligible"
])

bookings = pd.DataFrame([
    ("b-001", "s-001", "2026-11-02 02:20:00", 1200000, "confirmed"),
    ("b-002", "s-002", "2026-11-02 02:50:00", 850000, "confirmed"),
    ("b-003", "s-003", "2026-11-03 03:30:00", 700000, "cancelled"),
    ("b-004", "s-006", "2026-11-06 02:30:00", 2000000, "confirmed"),
], columns=[
    "booking_id", "session_id", "booking_created_utc",
    "amount_vnd", "status"
])

events = pd.DataFrame([
    ("e-001", "b-001", "created"),
    ("e-002", "b-001", "confirmed"),
    ("e-003", "b-001", "payment_authorized"),
    ("e-004", "b-002", "created"),
    ("e-005", "b-002", "confirmed"),
    ("e-006", "b-003", "created"),
    ("e-007", "b-003", "cancelled"),
    ("e-008", "b-004", "created"),
    ("e-009", "b-004", "confirmed"),
    ("e-010", "b-004", "payment_authorized"),
], columns=["event_id", "booking_id", "event_type"])

sessions["session_start_utc"] = pd.to_datetime(
    sessions["session_start_utc"], utc=True, errors="raise"
)
bookings["booking_created_utc"] = pd.to_datetime(
    bookings["booking_created_utc"], utc=True, errors="raise"
)
~~~

### 9.2. Preflight các key và quan hệ

~~~python
assert sessions["session_id"].notna().all()
assert sessions["session_id"].is_unique
assert bookings["booking_id"].notna().all()
assert bookings["booking_id"].is_unique
assert events["event_id"].notna().all()
assert events["event_id"].is_unique
assert bookings["session_id"].isin(sessions["session_id"]).all()
assert events["booking_id"].isin(bookings["booking_id"]).all()

# Fixture contract: one canonical booking row per booking_id.
# Event table intentionally allows multiple rows per booking_id.
assert events["booking_id"].isin(bookings["booking_id"]).all()
assert len(events) > bookings["booking_id"].nunique()
~~~

### 9.3. Hàm tính canonical result

~~~python
period_start = pd.Timestamp("2026-11-01 17:00:00", tz="UTC")
period_end = pd.Timestamp("2026-11-08 17:00:00", tz="UTC")

def canonical_rollup(sessions_df, bookings_df):
    eligible = sessions_df.loc[
        sessions_df["eligible"]
        & sessions_df["session_start_utc"].ge(period_start)
        & sessions_df["session_start_utc"].lt(period_end)
    ].copy()

    qualified = bookings_df.merge(
        eligible[["session_id", "session_start_utc"]],
        on="session_id",
        how="inner",
        validate="many_to_one",
    )
    qualified = qualified.loc[
        qualified["status"].eq("confirmed")
        & qualified["booking_created_utc"].ge(
            qualified["session_start_utc"]
        )
        & qualified["booking_created_utc"].lt(
            qualified["session_start_utc"] + pd.Timedelta(days=7)
        )
    ].copy()

    by_session = qualified.groupby(
        "session_id", as_index=False
    ).agg(
        qualified_booking_count=("booking_id", "nunique"),
        gbv_vnd=("amount_vnd", "sum"),
    )
    # Roll up bookings to session grain before joining to the denominator.
    rollup = eligible.merge(
        by_session,
        on="session_id",
        how="left",
        validate="one_to_one",
    )
    rollup["qualified_booking_count"] = (
        rollup["qualified_booking_count"].fillna(0).astype(int)
    )
    rollup["gbv_vnd"] = rollup["gbv_vnd"].fillna(0)
    rollup["converting"] = rollup["qualified_booking_count"].gt(0)

    result = rollup.groupby(
        "channel_at_start", as_index=False
    ).agg(
        eligible_sessions=("session_id", "nunique"),
        converting_sessions=("converting", "sum"),
        qualified_booking_count=("qualified_booking_count", "sum"),
        gbv_vnd=("gbv_vnd", "sum"),
    ).rename(columns={"channel_at_start": "channel"})
    result["conversion_rate"] = (
        result["converting_sessions"] / result["eligible_sessions"]
    )
    return result.sort_values("channel").reset_index(drop=True)

canonical = canonical_rollup(sessions, bookings)
print(canonical.to_string(index=False))
~~~

### 9.4. Đối chiếu golden values

~~~python
expected = pd.DataFrame([
    ("Organic", 3, 2, 2, 3200000, 2/3),
    ("Paid",    2, 1, 1,  850000, 1/2),
], columns=[
    "channel", "eligible_sessions", "converting_sessions",
    "qualified_booking_count", "gbv_vnd", "conversion_rate"
])

pd.testing.assert_frame_equal(
    canonical[expected.columns].reset_index(drop=True),
    expected,
    check_dtype=False,
    check_exact=False,
    rtol=0,
    atol=1e-12,
)
assert canonical["eligible_sessions"].sum() == 5
assert canonical["converting_sessions"].sum() == 3
assert canonical["qualified_booking_count"].sum() == 3
assert canonical["gbv_vnd"].sum() == 4050000
assert np.isclose(
    canonical["converting_sessions"].sum()
    / canonical["eligible_sessions"].sum(),
    .60,
)
print("Canonical output reconciles to hand calculation: PASS")
~~~

### 9.5. Mô phỏng query sai có event fanout

~~~python
bad_join = (
    sessions
    .merge(bookings, on="session_id", how="left")
    .merge(events, on="booking_id", how="left")
)
bad_filtered = bad_join.loc[
    bad_join["eligible"]
    & bad_join["status"].eq("confirmed")
    & bad_join["event_type"].isin(
        ["created", "confirmed", "payment_authorized"]
    )
].copy()

bad_result = bad_filtered.groupby(
    "channel_at_start", as_index=False
).agg(
    eligible_sessions=("session_id", "nunique"),
    converting_sessions=("session_id", "nunique"),
    qualified_booking_count=("booking_id", "nunique"),
    gbv_vnd=("amount_vnd", "sum"),
).rename(columns={"channel_at_start": "channel"})
bad_result["conversion_rate"] = (
    bad_result["converting_sessions"] / bad_result["eligible_sessions"]
)
print(bad_result.to_string(index=False))
~~~

Expected bad output:

| Channel | Denominator còn lại | Converting | CR sai | Booking distinct | GBV sai |
| --- | ---: | ---: | ---: | ---: | ---: |
| Organic | 2 | 2 | 100% | 2 | 9.600.000 |
| Paid | 1 | 1 | 100% | 1 | 1.700.000 |

### 9.6. Assert rằng test đã phát hiện query sai

~~~python
bad_total = bad_result[[
    "eligible_sessions", "converting_sessions",
    "qualified_booking_count", "gbv_vnd"
]].sum()
assert bad_total["eligible_sessions"] == 3
assert bad_total["converting_sessions"] == 3
assert bad_total["qualified_booking_count"] == 3
assert bad_total["gbv_vnd"] == 11300000
assert not np.isclose(
    bad_total["converting_sessions"] / bad_total["eligible_sessions"],
    .60,
)
assert bad_total["gbv_vnd"] != 4050000
print("The intentionally incorrect query is rejected by reconciliation.")
~~~

### 9.7. Một vài metamorphic tests

~~~python
# The canonical calculation intentionally consumes sessions and bookings,
# not booking_events. An extra event cannot enter its aggregation.
extra_event = pd.DataFrame(
    [("e-011", "b-001", "receipt_sent")],
    columns=["event_id", "booking_id", "event_type"]
)
events_plus = pd.concat([events, extra_event], ignore_index=True)
assert len(events_plus) == len(events) + 1
assert events_plus["event_id"].is_unique
assert set(events_plus["booking_id"]) == set(bookings["booking_id"])

# Adding an eligible session with no booking changes only the denominator.
new_session = pd.DataFrame([(
    "s-007", "u-07", pd.Timestamp("2026-11-07 02:00:00", tz="UTC"),
    "Organic", True
)], columns=sessions.columns)
sessions_plus = pd.concat([sessions, new_session], ignore_index=True)
new_total = canonical_rollup(sessions_plus, bookings)
assert new_total["eligible_sessions"].sum() == 6
assert new_total["converting_sessions"].sum() == 3
assert new_total["qualified_booking_count"].sum() == 3
assert new_total["gbv_vnd"].sum() == 4050000
~~~

Event rows không phải booking rows; thêm event không được làm thay đổi booking metric. Thêm một eligible session chưa convert làm denominator tăng một, numerator giữ nguyên. Đây là các quan hệ mà test suite nên giữ.

## 10. Thực hành base R: tính độc lập và bắt lỗi join

Phần này dùng **base R**, không cần package ngoài. Dữ liệu được khai báo lại; chạy lần lượt trong cùng một R session. Code là ví dụ minh họa, chưa được thực thi trong quy trình soạn bài.

### 10.1. Tạo dữ liệu

~~~r
sessions <- data.frame(
  session_id=c("s-001","s-002","s-003","s-004","s-005","s-006"),
  user_id=c("u-01","u-02","u-03","u-04","u-05","u-06"),
  session_start_utc=c(
    "2026-11-02 02:00:00","2026-11-02 02:10:00",
    "2026-11-03 03:00:00","2026-11-04 01:00:00",
    "2026-11-05 02:00:00","2026-11-06 02:00:00"
  ),
  channel_at_start=c(
    "Organic","Paid","Paid","Organic","Paid","Organic"
  ),
  eligible=c(TRUE,TRUE,TRUE,TRUE,FALSE,TRUE),
  stringsAsFactors=FALSE
)
bookings <- data.frame(
  booking_id=c("b-001","b-002","b-003","b-004"),
  session_id=c("s-001","s-002","s-003","s-006"),
  booking_created_utc=c(
    "2026-11-02 02:20:00","2026-11-02 02:50:00",
    "2026-11-03 03:30:00","2026-11-06 02:30:00"
  ),
  amount_vnd=c(1200000,850000,700000,2000000),
  status=c("confirmed","confirmed","cancelled","confirmed"),
  stringsAsFactors=FALSE
)
events <- data.frame(
  event_id=paste0("e-",sprintf("%03d",1:10)),
  booking_id=c(
    "b-001","b-001","b-001",
    "b-002","b-002",
    "b-003","b-003",
    "b-004","b-004","b-004"
  ),
  event_type=c(
    "created","confirmed","payment_authorized",
    "created","confirmed",
    "created","cancelled",
    "created","confirmed","payment_authorized"
  ),
  stringsAsFactors=FALSE
)

sessions$session_start_utc <- as.POSIXct(
  sessions$session_start_utc,
  format="%Y-%m-%d %H:%M:%S", tz="UTC"
)
bookings$booking_created_utc <- as.POSIXct(
  bookings$booking_created_utc,
  format="%Y-%m-%d %H:%M:%S", tz="UTC"
)
stopifnot(
  !anyDuplicated(sessions$session_id),
  !anyDuplicated(bookings$booking_id),
  !anyDuplicated(events$event_id),
  all(bookings$session_id %in% sessions$session_id),
  all(events$booking_id %in% bookings$booking_id)
)
~~~

### 10.2. Tính canonical result theo booking grain

~~~r
period_start <- as.POSIXct(
  "2026-11-01 17:00:00",
  format="%Y-%m-%d %H:%M:%S", tz="UTC"
)
period_end <- as.POSIXct(
  "2026-11-08 17:00:00",
  format="%Y-%m-%d %H:%M:%S", tz="UTC"
)
eligible <- sessions[
  sessions$eligible &
  sessions$session_start_utc>=period_start &
  sessions$session_start_utc<period_end, ]

qualified <- merge(
  bookings,
  eligible[,c("session_id","session_start_utc")],
  by="session_id",
  all=FALSE
)
qualified <- qualified[
  qualified$status=="confirmed" &
  qualified$booking_created_utc>=qualified$session_start_utc &
  qualified$booking_created_utc<
    qualified$session_start_utc+7*24*60*60, ]
qualified$booking_n <- 1L

by_session <- aggregate(
  cbind(booking_n,amount_vnd)~session_id,
  data=qualified,
  FUN=sum
)
names(by_session)[names(by_session)=="booking_n"] <-
  "qualified_booking_count"
names(by_session)[names(by_session)=="amount_vnd"] <-
  "gbv_vnd"

rollup <- merge(
  eligible,
  by_session,
  by="session_id",
  all.x=TRUE,
  sort=FALSE
)
rollup$qualified_booking_count[
  is.na(rollup$qualified_booking_count)
] <- 0L
rollup$gbv_vnd[is.na(rollup$gbv_vnd)] <- 0
rollup$converting_sessions <- as.integer(
  rollup$qualified_booking_count>0
)
rollup$eligible_n <- 1L

result <- aggregate(
  cbind(
    eligible_n,converting_sessions,
    qualified_booking_count,gbv_vnd
  )~channel_at_start,
  data=rollup,
  FUN=sum
)
names(result)[names(result)=="channel_at_start"] <- "channel"
names(result)[names(result)=="eligible_n"] <- "eligible_sessions"
result$conversion_rate <- (
  result$converting_sessions/result$eligible_sessions
)
result <- result[order(result$channel), ]
print(result)
~~~

### 10.3. Đối soát với tính tay

~~~r
expected <- data.frame(
  channel=c("Organic","Paid"),
  eligible_sessions=c(3,2),
  converting_sessions=c(2,1),
  qualified_booking_count=c(2,1),
  gbv_vnd=c(3200000,850000),
  conversion_rate=c(2/3,1/2),
  stringsAsFactors=FALSE
)
result <- result[,names(expected)]
stopifnot(
  identical(result$channel,expected$channel),
  all(result$eligible_sessions==expected$eligible_sessions),
  all(result$converting_sessions==expected$converting_sessions),
  all(result$qualified_booking_count==expected$qualified_booking_count),
  all(result$gbv_vnd==expected$gbv_vnd),
  all(abs(result$conversion_rate-
          expected$conversion_rate)<1e-12),
  sum(result$eligible_sessions)==5L,
  sum(result$converting_sessions)==3L,
  sum(result$qualified_booking_count)==3L,
  sum(result$gbv_vnd)==4050000
)
cat("Canonical result matches hand calculation: PASS\n")
~~~

### 10.4. Mô phỏng query sai

~~~r
bad <- merge(
  sessions,bookings,
  by="session_id",all.x=TRUE,sort=FALSE
)
bad <- merge(
  bad,events,
  by="booking_id",all.x=TRUE,sort=FALSE
)
bad <- bad[
  bad$eligible &
  !is.na(bad$status) &
  bad$status=="confirmed" &
  bad$event_type %in% c(
    "created","confirmed","payment_authorized"
  ), ]

bad_result <- do.call(rbind,lapply(
  split(bad,bad$channel_at_start),
  function(g) data.frame(
    channel=g$channel_at_start[1],
    eligible_sessions=length(unique(g$session_id)),
    converting_sessions=length(unique(g$session_id)),
    qualified_bookings=length(unique(g$booking_id)),
    event_rows=nrow(g),
    gbv_vnd=sum(g$amount_vnd)
  )
))
bad_result <- bad_result[order(bad_result$channel), ]
print(bad_result)
~~~

### 10.5. Chứng minh test bắt được lỗi

~~~r
stopifnot(
  all(bad_result$eligible_sessions==c(2L,1L)),
  all(bad_result$converting_sessions==c(2L,1L)),
  all(bad_result$qualified_bookings==c(2L,1L)),
  all(bad_result$event_rows==c(6L,2L)),
  all(bad_result$gbv_vnd==c(9600000,1700000)),
  sum(bad_result$gbv_vnd)==11300000,
  sum(bad_result$eligible_sessions)==3L,
  sum(bad_result$converting_sessions)==3L
)
stopifnot(
  sum(result$eligible_sessions)==5L,
  sum(result$converting_sessions)==3L,
  sum(result$gbv_vnd)==4050000
)
cat("Incorrect join result differs from canonical: PASS\n")
~~~

**Điểm học:** base R và pandas cùng tái lập canonical result từ booking grain. Cả hai cũng có thể tái tạo lỗi fanout nếu join không đúng; ngôn ngữ lập trình không tự bảo đảm metric đúng.

## 11. Review hiệu năng và an toàn trước khi chạy

### 11.1. Đúng metric trước, tối ưu sau

Một query sai nhưng nhanh vẫn là query sai. Thứ tự review:

1. Metric contract và output grain.
2. Join cardinality và filters.
3. Golden tests/reconciliation.
4. Execution plan và data scan.
5. Index/partition/clustering phù hợp.
6. Runtime, resource và output limits.

Không rewrite logic chỉ để chạy nhanh nếu chưa chứng minh kết quả tương đương.

### 11.2. Dùng EXPLAIN/EXPLAIN ANALYZE có kiểm soát

PostgreSQL:

~~~sql
EXPLAIN
SELECT
    s.channel_at_start,
    COUNT(*)
FROM sessions AS s
WHERE s.eligible = TRUE
GROUP BY s.channel_at_start;
~~~

EXPLAIN cho biết planner dự kiến scan/join/aggregate ra sao. EXPLAIN ANALYZE thực thi query và đo thực tế; với query lớn cần cân nhắc chi phí và quyền truy cập trước khi chạy. Tránh chạy ANALYZE trên query AI chưa được review ở production.

### 11.3. Những điều cần xem trong plan

- Sequential scan hay index scan có hợp lý với partition/row count?
- Filter có được push down?
- Join algorithm có làm phát sinh memory spill hoặc cardinality lớn bất thường?
- Estimated rows và actual rows có lệch mạnh?
- Sort/hash aggregate có vượt memory?
- Query có scan toàn lịch sử khi chỉ cần một tuần?
- Có cross join hoặc many-to-many join ngoài ý muốn?
- Output có bị phình vì SELECT *?

### 11.4. Index và partition là giả thuyết tối ưu hóa

Ví dụ index có thể được cân nhắc:

- sessions trên session_start_utc, có thể kết hợp eligible tùy selectivity và engine.
- bookings trên session_id và booking_created_utc.
- booking_events trên booking_id.

Không tạo index theo gợi ý AI mà chưa xem workload, cardinality, write overhead và execution plan. Partitioning theo thời gian có thể giảm scan nhưng cũng tạo partition pruning/maintenance overhead.

### 11.5. Security và quyền tối thiểu

- Dùng role chỉ có SELECT trên nguồn cần thiết.
- Không cho AI query arbitrary schemas hoặc system catalogs nếu không cần.
- Không đưa secrets, personal data hay dữ liệu khách hàng thô vào prompt công cộng.
- Parameterize input values; không nối string user input vào SQL.
- Kiểm tra dynamic SQL, UDF, external function và linked services.
- Giới hạn query cost/time/output; log người chạy và source.
- Áp dụng row-level/column-level security theo policy.
- Tách dev/test/prod và dùng snapshot được phép.

**Read-only không đồng nghĩa an toàn tuyệt đối**: SELECT vẫn có thể đọc dữ liệu nhạy cảm, gây chi phí lớn hoặc làm lộ thông tin qua output.

## 12. Differential testing trong SQL

### 12.1. So sánh output ở cùng grain

Giả sử canonical query được đóng gói thành CTE actual, còn expected là golden fixture:

~~~sql
WITH actual AS (
    -- Insert the canonical query here, returning:
    -- channel, eligible_sessions, converting_sessions,
    -- conversion_rate, qualified_booking_count, gbv_vnd
    SELECT
        'Organic'::text AS channel,
        3::bigint AS eligible_sessions,
        2::bigint AS converting_sessions,
        (2.0/3.0)::numeric AS conversion_rate,
        2::bigint AS qualified_booking_count,
        3200000::numeric AS gbv_vnd
    UNION ALL
    SELECT 'Paid', 2, 1, 0.5, 1, 850000
),
expected AS (
    SELECT
        'Organic'::text AS channel,
        3::bigint AS eligible_sessions,
        2::bigint AS converting_sessions,
        (2.0/3.0)::numeric AS conversion_rate,
        2::bigint AS qualified_booking_count,
        3200000::numeric AS gbv_vnd
    UNION ALL
    SELECT 'Paid', 2, 1, 0.5, 1, 850000
),
diff AS (
    SELECT
        COALESCE(a.channel, e.channel) AS channel,
        a.eligible_sessions AS actual_eligible,
        e.eligible_sessions AS expected_eligible,
        a.converting_sessions AS actual_converting,
        e.converting_sessions AS expected_converting,
        a.conversion_rate AS actual_rate,
        e.conversion_rate AS expected_rate,
        a.qualified_booking_count AS actual_bookings,
        e.qualified_booking_count AS expected_bookings,
        a.gbv_vnd AS actual_gbv,
        e.gbv_vnd AS expected_gbv
    FROM actual AS a
    FULL OUTER JOIN expected AS e
      ON a.channel = e.channel
)
SELECT *
FROM diff
WHERE actual_eligible IS DISTINCT FROM expected_eligible
   OR actual_converting IS DISTINCT FROM expected_converting
   OR ABS(actual_rate - expected_rate) > 0.000000000001
   OR actual_bookings IS DISTINCT FROM expected_bookings
   OR actual_gbv IS DISTINCT FROM expected_gbv;
~~~

Kết quả mong đợi của test harness là **0 rows**. Phần actual trong ví dụ được thay bằng canonical query thực tế; các literal hiện tại chỉ minh họa cấu trúc harness, không thay thế query production.

### 12.2. Kiểm tra rate với tolerance

Counts và currency nên so ở precision đã quy định. Nếu cần so rate dạng floating point:

~~~sql
-- Example predicate for a numeric tolerance of 1e-12.
ABS(actual_rate - expected_rate) > 0.000000000001
~~~

Chỉ dùng tolerance cho sai khác số học hợp lý. Nếu numerator hoặc denominator khác, đó là mismatch logic dù tỷ lệ sau làm tròn trông giống nhau.

### 12.3. Test uniqueness của output grain

Nếu output dự kiến một dòng/channel:

~~~sql
WITH actual AS (
    SELECT 'Organic'::text AS channel
    UNION ALL
    SELECT 'Paid'
)
SELECT channel, COUNT(*) AS row_count
FROM actual
GROUP BY channel
HAVING COUNT(*) <> 1;
~~~

Kết quả mong đợi: **0 rows**. Kiểm tra output grain là một phần của correctness, không chỉ kiểm tra giá trị.

## 13. Quy trình phê duyệt SQL có AI hỗ trợ

### 13.1. Workflow đề xuất

~~~mermaid
flowchart TD
    A[Câu hỏi kinh doanh] --> B[Metric owner xác nhận contract]
    B --> C[Schema và grain đã xác minh]
    C --> D[AI tạo SQL draft]
    D --> E[AI giải thích joins, filters, denominator]
    E --> F[Analyst review và viết canonical]
    F --> G[Golden fixture và hand calculation]
    G --> H{Reconciliation PASS?}
    H -- Không --> I[Điều tra mismatch, sửa query]
    I --> G
    H -- Có --> J[Read-only run và explain plan]
    J --> K[Security/performance review]
    K --> L{Owner approval?}
    L -- Không --> M[Hold, sửa hoặc làm rõ]
    L -- Có --> N[Version, publish, monitor]
~~~

### 13.2. Checklist reviewer

- [ ] Business question và decision owner rõ.
- [ ] Metric definition/version được owner xác nhận.
- [ ] Schema, grain, keys và cardinality đã kiểm tra.
- [ ] AI không tự phát minh columns/status/relationships.
- [ ] WHERE/ON/EXISTS giữ đúng population.
- [ ] Numerator và denominator có thể truy vết.
- [ ] Booking/event joins không tạo fanout.
- [ ] Timezone, date boundaries, conversion window và maturity đúng.
- [ ] NULL, cancellation, refund và Unknown xử lý theo contract.
- [ ] Golden output khớp mẫu tính tay.
- [ ] Test edge cases và metamorphic tests đạt.
- [ ] Output grain và uniqueness đạt.
- [ ] SQL dialect/version đã xác nhận.
- [ ] Execution plan, scan, cost và permissions đã review.
- [ ] Query, prompt/context, reviewer, code/version và snapshot được lưu.
- [ ] Limitations và intended use được ghi rõ.

### 13.3. Ghi nhận nguồn gốc AI

Lưu tối thiểu:

- Prompt hoặc task description (đã loại secrets/PII).
- Model/tool version nếu policy cho phép và có thể quan sát.
- SQL draft gốc và các revision.
- Canonical query và lý do thay đổi.
- Schema/metric contract version.
- Snapshot, run ID và output checksum.
- Golden tests, diff results và execution plan.
- Reviewer/approver và thời điểm phát hành.

Điều này giúp người khác biết phần nào AI đề xuất, phần nào analyst sửa, và query nào thực sự được chạy.

### 13.4. Khi nào phải từ chối dùng query AI?

- AI bịa cột, status hoặc relationship nhưng không có nguồn xác minh.
- Không thể giải thích denominator hoặc join cardinality.
- Query có DML/DDL hoặc side effects ngoài phạm vi.
- Không có quyền truy cập an toàn.
- Query không tái lập được hoặc kết quả thay đổi không giải thích được.
- Không đối soát được với canonical/hand calculation.
- Metric contract còn tranh cãi.

Khi đó, quay lại schema owner/metric owner hoặc tự viết query từ contract. Không ép AI đưa ra câu trả lời bằng mọi giá.

## 14. Bài tập thực hành

**Bài A–D** dùng fixture sessions/bookings/events ở mục 3. **Bài E–H** là tình huống review và vận hành độc lập. Không cộng dữ liệu các tình huống phụ vào fixture chính. Khi giải, hãy ghi rõ **grain, population, numerator, denominator, status, time window và unit**.

### Bài A — Tính tay trước khi chạy SQL

1. Liệt kê eligible sessions trong fixture.
2. Liệt kê qualified bookings theo contract.
3. Liệt kê converting sessions.
4. Tính Organic CR và Paid CR.
5. Tính total CR bằng ratio-of-sums.
6. Tính booking count và GBV theo channel và toàn bộ population.
7. Giải thích vì sao b-003 không được tính.
8. Giải thích vì sao s-004 phải ở denominator dù không có booking.

### Bài B — Phân tích query AI sai

Dùng query sai ở mục 4:

1. Điều kiện nào làm LEFT JOIN mất sessions không có booking?
2. Bao nhiêu session còn lại sau WHERE?
3. Có bao nhiêu event rows cho Organic và Paid?
4. Tính GBV sai theo từng channel.
5. Tại sao COUNT(DISTINCT booking_id) vẫn đúng booking count trong ví dụ nhưng GBV sai?
6. Vì sao COUNT(DISTINCT session_id) không sửa được denominator?
7. Nêu hai thay đổi tối thiểu để query giữ lại sessions không convert và tránh fanout.
8. Nếu AI thay SUM(amount_vnd) bằng SUM(DISTINCT amount_vnd), lỗi nào có thể phát sinh?

### Bài C — Review canonical query

1. Giải thích vai trò của eligible_sessions CTE.
2. Vì sao booking rollup phải được tính trước khi join về session population?
3. Tại sao dùng LEFT JOIN ở channel_rollup?
4. Vì sao qualified_booking_count và converting_sessions là hai metric khác nhau?
5. Điều kiện status và conversion window nằm ở đâu? Chúng tác động lên population nào?
6. Điều gì xảy ra nếu eligible_sessions rỗng?
7. Nếu production cho phép nhiều booking/session, query có còn tính đúng CR không? Booking count và GBV thế nào?
8. Nêu một kiểm tra data contract phải chạy trước query.

### Bài D — Thiết kế test matrix

Viết expected behavior cho các tình huống:

1. Thêm một booking cancelled cho s-004.
2. Thêm event receipt_sent cho b-001.
3. Thêm một eligible session chưa có booking.
4. Thêm một booking confirmed cho s-004 trong conversion window.
5. Thêm một booking confirmed cho s-004 sau conversion window.
6. Đổi s-005 thành eligible nhưng không thêm booking.
7. Thêm một booking row có booking_id trùng.
8. Thêm một event row có event_id trùng.

Với từng tình huống, nêu metric nào thay đổi, metric nào không đổi, hoặc validation nào phải fail.

### Bài E — Viết prompt cho AI

Một analyst chỉ hỏi AI:

> “Write SQL to calculate booking conversion by channel and GBV last week.”

1. Liệt kê ít nhất tám thông tin còn thiếu.
2. Viết lại prompt có schema, grain, status, denominator, timezone, window, output và SQL dialect.
3. Yêu cầu AI giải thích join cardinality và fanout risk.
4. Yêu cầu AI nêu assumptions thay vì tự đoán.
5. Nêu những thao tác SQL không được phép chạy từ draft.
6. Nêu dữ liệu nào không được đưa vào prompt công cộng.

### Bài F — Đánh giá output và tolerance

Một AI query trả:

| Channel | Eligible | Converting | CR | GBV |
| --- | ---: | ---: | ---: | ---: |
| Organic | 3 | 2 | 66,67% | 3.200.000 |
| Paid | 2 | 1 | 50,00% | 850.000 |

1. Các giá trị nào phải khớp chính xác?
2. CR hiển thị 66,67% có thể khác full precision bao nhiêu mà vẫn chỉ là rounding?
3. Vì sao cần so cả numerator và denominator thay vì chỉ rate?
4. Nếu total CR là 60% nhưng channel rows cộng thành 6 eligible sessions, test nào bắt được?
5. Nếu tổng GBV là 4.050.000 nhưng Paid GBV 1.000.000 và Organic 3.050.000, có thể chỉ kiểm tra total không?
6. Viết một differential test trả về những channel bị mismatch.

### Bài G — Performance và security review

Một query AI dùng SELECT *, join toàn bộ event history, quét 3 năm dữ liệu, chạy bằng admin account và xuất raw user IDs.

1. Nêu ít nhất sáu rủi ro.
2. Đề xuất cách giới hạn source/date/columns.
3. Nêu role/permission phù hợp.
4. Dùng EXPLAIN và EXPLAIN ANALYZE khác nhau thế nào?
5. Kể ba dấu hiệu query plan cần điều tra.
6. Nêu một số index có thể cân nhắc và vì sao phải xem workload trước.
7. Nêu dữ liệu cần loại khỏi prompt/log.
8. Khi nào SELECT vẫn có thể gây rủi ro?

### Bài H — Phê duyệt SQL do AI sinh

Bạn là reviewer, nhận một query chạy thành công và trả tổng CR đúng 60%, nhưng không có test theo channel.

1. Có nên approve ngay không? Vì sao?
2. Nêu tối thiểu năm test trước khi approve.
3. Yêu cầu AI/author cung cấp provenance nào?
4. Nêu điều kiện hard-fail.
5. Viết comment review ngắn, nêu mismatch evidence cần có.
6. Đề xuất cách lưu canonical query và golden fixture.
7. Ai cần chịu trách nhiệm metric definition và ai review kỹ thuật?
8. Viết quyết định approve/hold có điều kiện.

### Tự đối chiếu

<details>
<summary>Đáp án và hướng dẫn</summary>

**Bài A.** Eligible sessions: **s-001, s-002, s-003, s-004, s-006** =5; s-005 bị loại. Qualified bookings: **b-001, b-002, b-004** =3; b-003 cancelled. Converting sessions: **s-001, s-002, s-006** =3. Organic: 3 eligible, 2 converting, CR=2/3≈**66,6667%**, 2 bookings, GBV=1.200.000+2.000.000=**3.200.000 VND**. Paid: 2 eligible, 1 converting, CR=1/2=**50%**, 1 booking, GBV=**850.000 VND**. Total: 5 eligible, 3 converting, CR=3/5=**60%**, 3 bookings, GBV=**4.050.000 VND**. b-003 không qualified vì status cancelled; s-004 vẫn là eligible opportunity và phải ở denominator dù không convert.

**Bài B.** WHERE b.status='confirmed' và event_type IN (...) loại sessions không có booking hoặc chỉ có cancelled booking; LEFT JOIN mất ý nghĩa giữ population. Sau WHERE còn 3 sessions: s-001, s-006 Organic; s-002 Paid. Event rows: Organic6, Paid2. GBV sai Organic=1.200.000×3+2.000.000×3=**9.600.000 VND**; Paid=850.000×2=**1.700.000 VND**. COUNT DISTINCT booking_id vẫn là3 vì mỗi booking ID được đếm một lần; SUM vẫn cộng amount trên mọi joined event rows. COUNT DISTINCT session chỉ distinct trong rows còn lại sau filter, không khôi phục s-003/s-004. Sửa: tách eligible population trước và aggregate booking facts theo session/booking grain trước join; hoặc dùng EXISTS cho conversion. SUM(DISTINCT amount) có thể loại hai booking khác nhau có cùng amount.

**Bài C.** eligible_sessions xác định denominator/population bằng eligible flag và session period; giữ cả session chưa convert. Booking rollup về session grain ngăn event/booking join nhân session/amount. LEFT JOIN giữ no-booking sessions. converting_sessions là số session có ít nhất một qualified booking; booking_count là số booking transactions, có thể lớn hơn converting sessions nếu nhiều booking/session. Status và conversion window lọc booking facts, không lọc session population. Nếu population rỗng, conversion_rate là NULL qua NULLIF, không phải0%. Nếu nhiều booking/session, query vẫn tính converting sessions qua booking_count>0, đồng thời count và GBV cộng tất cả qualified bookings đúng một lần; cần đảm bảo bookings table unique theo booking_id và rollup đúng. Preflight: unique session_id, unique booking_id, FK booking.session_id, timestamp/order, domain status, event/source maturity.

**Bài D.** (1) Thêm cancelled booking cho s-004: qualified metrics không đổi, nếu booking row hợp lệ; cancellation metrics riêng có thể đổi. (2) Thêm event receipt_sent cho b-001: booking count/GBV/CR không đổi. (3) Thêm eligible session không booking: denominator+1, numerator/booking/GBV giữ nguyên, CR giảm hoặc giữ nếu edge; đây fixture sẽ 3/6=50%. (4) Thêm confirmed booking cho s-004 trong window: converting sessions+1, booking count+1, GBV tăng amount; eligible giữ5; CR=4/5=80%. (5) Booking sau window: không đổi qualified metrics. (6) s-005 eligible: denominator+1, không numerator; nếu s-005 vẫn có booking none, CR=3/6=50%. (7) Duplicate booking_id: hard fail/quarantine theo contract; không aggregate. (8) Duplicate event_id: event source validation fail; dù canonical query không join event, source contract không đạt và phải đánh giá pipeline gate.

**Bài E.** Thiếu: SQL dialect, schema/tables, column names/types, grain, join relationships, booking definition/status, denominator, session/user unit, conversion window, timezone/week boundaries, cancellation/refund rules, channel attribution, GBV gross/net, maturity/as-of. Prompt tốt phải nêu PostgreSQL, sessions một row/session, bookings một row/booking, booking_events many/booking, eligible sessions denominator, confirmed booking within7d numerator, session_start period local/UTC boundaries, channel_at_start, amount VND, output by channel và totals. Yêu cầu explain cardinality, LEFT JOIN semantics, fanout, NULL, assumptions and tests. Cấm DML/DDL, arbitrary schemas, external functions hoặc side effects. Không đưa passwords/tokens, PII, raw customer records hoặc confidential query output vào public prompt.

**Bài F.** Counts (eligible3/2, converting2/1), booking count và GBV theo currency precision cần khớp exact. Rate có thể hiển thị 66,67% nếu full precision 2/3=66,666...%; tolerance phụ thuộc rounding rule, ví dụ ±0,005 pp cho rounding hai chữ số sau dấu phẩy (phải xác định rõ). Chỉ so rate bỏ qua 2/3 vs 20/30 cùng rate nhưng population khác. Total CR60% nhưng channel eligible sum6 bị output-grain/reconciliation test bắt. Total GBV đúng không đủ: một channel có thể overcount, channel khác undercount; so từng channel và booking-level trace. Differential test: FULL OUTER JOIN actual/expected on channel; compare counts/GBV with IS DISTINCT FROM; compare rate using numeric tolerance; return mismatch rows.

**Bài G.** Rủi ro: scan lớn/chi phí, SELECT* schema drift, event fanout, admin privilege, raw user IDs/privacy, query output exfiltration, no date partition pruning, plan memory spill. Giới hạn columns, source tables, date/time partitions, row cap, read-only role, parameterized input. EXPLAIN cho estimated plan, EXPLAIN ANALYZE thực thi query và đo actuals; dùng cẩn trọng. Dấu hiệu: estimated vs actual rows lệch mạnh, full scan nhiều năm, nested-loop explosion/hash spill/sort memory/cross join. Index có thể cân nhắc session_start_utc, bookings.session_id + booking_created_utc, events.booking_id, nhưng xem selectivity/workload/write overhead/partition trước. Loại credentials, tokens, PII và sensitive rows khỏi prompt/log. SELECT vẫn đọc dữ liệu nhạy cảm, tạo chi phí lớn hoặc leak qua output.

**Bài H.** Chưa approve ngay: total khớp có thể che channel mismatch. Tests: golden output by channel, no-booking session, cancellation, event fanout, ineligible session, conversion window/timezone, zero denominator, duplicate key, output grain uniqueness. Provenance: prompt, draft revisions, canonical SQL, schema/metric version, snapshot/run ID, code/tool version khi quan sát được, test outputs, reviewer, execution plan. Hard-fail: metric contract chưa xác nhận, join cardinality unknown, mismatch, key duplicates, maturity fail, unsafe permissions. Comment mẫu: “Tổng60% chưa đủ; vui lòng cung cấp numerator/denominator theo channel và reconcile Organic=2/3, Paid=1/2, total=3/5; xác nhận booking grain, cancelled exclusion và event fanout.” Canonical query + fixture lưu cùng version trong repository/test suite được quản lý. Metric owner chịu định nghĩa; analyst/data engineer review semantics/SQL; security/DB owner review access/performance khi cần. Quyết định: HOLD cho đến khi channel-level reconciliation và edge tests PASS, sau đó read-only run và owner approval.

</details>

## 15. Ghi nhớ

- **AI sinh SQL là draft**, không phải nguồn sự thật. Analyst/metric owner phải xác nhận contract, schema, grain và semantics.
- Tách **syntax**, **metric semantics** và **result correctness**; query chạy được không chứng minh kết quả đúng.
- Trong fixture: **5 eligible sessions**, **3 converting sessions**, **CR60%**, **3 qualified bookings**, **GBV4.050.000 VND**.
- Organic CR **2/3≈66,67%**, Paid CR **1/2=50%**; tổng phải tính ratio-of-sums, không average hai tỷ lệ.
- WHERE filter bảng phải sau LEFT JOIN có thể loại sessions không convert khỏi denominator; join event nhiều dòng/booking có thể nhân booking amount.
- COUNT(DISTINCT) không sửa population bị mất; SUM(DISTINCT amount) có thể bỏ nhầm giao dịch cùng giá trị.
- Aggregate booking về đúng grain trước khi join; dùng EXISTS để trả lời câu hỏi session có booking hay không.
- Đối soát theo channel và từng metric, không chỉ tổng; dùng golden fixture, hand calculation, differential và metamorphic tests.
- Thử các trường hợp no booking, cancellation, multiple events, ineligible, late/out-of-window, duplicate keys, zero denominator và missing partitions.
- Review dialect, date boundaries, timezone, maturity, NULL, currency precision, execution plan, permissions và output privacy.
- Lưu prompt, SQL draft/canonical, contract version, snapshot, run ID, test evidence và reviewer.
- Nếu không giải thích được join/denominator hoặc không đối soát được, **hold query** và làm rõ với metric/data owner.

Trước khi phát hành một truy vấn AI sinh, hãy hỏi: **“Tôi có thể chỉ ra từng session và booking tạo nên tử số, mẫu số và tổng tiền; query có giữ đúng grain qua mọi join; và một phép tính độc lập có tái tạo được kết quả ở từng phân khúc không?”**






