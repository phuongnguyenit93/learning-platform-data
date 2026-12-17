# Kiểm thử thêm đơn hủy, nhiều lần hoàn, khóa trùng và tháng không có giao dịch

Một báo cáo doanh thu có thể đúng trên các đơn hàng thông thường nhưng sai khi gặp những trường hợp ít xuất hiện: đơn bị hủy trước khi thanh toán, đơn bị hủy sau khi đã thu tiền, một đơn được hoàn tiền nhiều lần, một transaction bị ingest trùng, hoặc một tháng không phát sinh giao dịch. Các trường hợp này thường không làm query lỗi cú pháp. Chúng làm số liệu sai theo cách khó nhận ra: doanh thu bị đếm lặp, tiền hoàn bị bỏ sót, đơn hủy vẫn được cộng vào doanh thu, hoặc tháng không có giao dịch biến mất khỏi báo cáo.

Capstone này mở rộng một bài phân tích bán hàng bằng cách kiểm thử các edge cases đó. Trọng tâm là xác định đúng grain và semantics trước khi tính metric; xây các kiểm tra có thể chạy lại; đối soát tổng tiền; và giữ tháng không có giao dịch trong chuỗi báo cáo.

Bài **“Kiểm thử thêm đơn hủy, nhiều lần hoàn, khóa trùng và tháng không có giao dịch”** thuộc chương **Dự án tổng hợp Data Analyst** của học phần **DATA_ANALYTICS**. Học phần chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Bài hướng dẫn người học hoàn thiện một bộ kiểm thử dữ liệu giao dịch, viết SQL/Python để phát hiện lỗi, chuẩn hóa số liệu tài chính và trình bày kết quả với giả định rõ ràng.

**Toàn bộ tên bảng, ID, ngày tháng, trạng thái, số tiền và kết quả trong bài là dữ liệu hư cấu phục vụ học tập.** Đây không phải dữ liệu hay kết quả vận hành thực tế của Rental App. Tất cả số tiền trong case dùng đơn vị **nghìn đồng (VND)**.

## 1. Mục tiêu capstone

Sau khi hoàn thành, người học có thể:

1. Phân biệt order, payment transaction và refund ở đúng grain.
2. Phân biệt order status với payment status và refund status.
3. Xử lý đơn hủy trước thanh toán và đơn hủy sau khi đã thu tiền.
4. Tính nhiều lần hoàn tiền cho cùng một đơn mà không nhân bản order amount.
5. Phân biệt partial refund, full refund, pending refund và failed refund.
6. Phát hiện duplicate primary keys và phân biệt duplicate ingestion với versioned records.
7. Phát hiện khóa trùng có payload xung đột và đưa vào quarantine.
8. Aggregate payments/refunds về order grain trước khi join.
9. Đối soát captured amount, successful refund amount và net collected amount.
10. Phân biệt order-cohort net collection với monthly cash movement.
11. Giữ các tháng không có giao dịch bằng calendar spine.
12. Phân biệt zero transactions với missing/incomplete data.
13. Viết SQL kiểm tra uniqueness, referential integrity, amount constraints và monthly completeness.
14. Viết Python/pandas assertions để kiểm tra kết quả.
15. Tạo expected results để reviewer có thể kiểm chứng độc lập.
16. Ghi lại lỗi, severity, owner và điều kiện pass/fail.
17. Không gọi net collected amount là accounting revenue nếu thiếu policy ghi nhận doanh thu.
18. Bàn giao bộ kiểm thử có thể chạy lại sau mỗi lần cập nhật dữ liệu.

## 2. Business question và phạm vi

### 2.1. Câu hỏi chính

> Báo cáo số đơn, số tiền đã thu, tiền hoàn và số tiền thu ròng có còn chính xác khi dữ liệu chứa đơn hủy, nhiều lần hoàn tiền, khóa trùng và tháng không có giao dịch hay không?

Các câu hỏi kiểm tra cụ thể:

- Đơn hủy nào chưa từng capture tiền, đơn hủy nào đã capture rồi hoàn?
- Một order có nhiều refund records thì tổng hoàn được tính thế nào?
- Refund pending/failed có được trừ khỏi tiền đã thu không?
- Duplicate order_id, transaction_id hoặc refund_id có làm nhân số liệu không?
- Khi một transaction_id lặp với payload khác, có được tự chọn một bản ghi không?
- Tháng không có giao dịch có xuất hiện với count=0 và amount=0 không?
- Dữ liệu chưa hoàn tất có bị nhầm thành tháng zero không?
- Tổng order-level có đối soát được với cash movement theo transaction date không?

### 2.2. Phạm vi dữ liệu

Case sử dụng ba bảng nguồn chính:

- `orders_raw`: bản ghi đơn hàng và các phiên bản cập nhật trạng thái.
- `payment_transactions_raw`: authorization, capture và void.
- `refunds_raw`: các yêu cầu hoàn tiền, mỗi refund có một refund_id riêng.

Một bảng lịch `dim_month` cung cấp các tháng cần báo cáo. Case bao phủ tháng 01/2026 đến 04/2026; tháng 03/2026 không có payment capture hoặc successful refund.

### 2.3. Các metric trong phạm vi

| Metric | Định nghĩa |
|---|---|
| Orders | Số order_id canonical duy nhất theo tháng tạo đơn |
| Captured amount | Tổng capture thành công sau khi khử duplicate transaction hợp lệ |
| Successful refunds | Tổng refund có trạng thái SUCCEEDED |
| Net collected per order | Captured amount trừ successful refunds của order đó |
| Monthly net cash movement | Capture thành công trừ refund thành công theo tháng phát sinh giao dịch |
| Cancelled orders | Order có trạng thái cuối cùng CANCELLED theo snapshot đã chọn |
| Cancelled with capture | Đơn hủy có captured amount lớn hơn0 |
| Unrefunded cancelled capture | Đơn hủy đã capture nhưng số refund thành công còn thấp hơn captured amount |

`Net collected` trong bài là chỉ số phân tích dòng tiền thuần theo dữ liệu thanh toán. Nó **không mặc nhiên đồng nghĩa với recognized revenue, gross merchandise value hoặc profit**. Muốn gọi là doanh thu kế toán cần policy ghi nhận, thời điểm thực hiện dịch vụ, thuế, phí, chargeback và các quy tắc tài chính liên quan.

## 3. Grain và semantics: phải thống nhất trước khi join

### 3.1. Grain của từng bảng

| Bảng | Grain mong đợi sau chuẩn hóa | Khóa |
|---|---|---|
| orders | Một hàng cho mỗi order hiện hành | order_id |
| payment_transactions | Một hàng cho mỗi logical payment transaction | transaction_id |
| refunds | Một hàng cho mỗi logical refund | refund_id |
| dim_month | Một hàng cho mỗi tháng | month_start |

Các bảng nguồn có thể chứa nhiều bản ghi trên cùng khóa vì snapshot history hoặc retry ingestion. Không được giả định mọi khóa lặp đều là duplicate cần xóa.

### 3.2. Ba trạng thái độc lập

Một order có thể có trạng thái `COMPLETED` hoặc `CANCELLED`; payment transaction có type `AUTH`, `CAPTURE`, `VOID` và transaction status như `SUCCEEDED`, `PENDING`, `FAILED`; refund có thể `PENDING`, `SUCCEEDED`, `FAILED`. Đây là ba vòng đời khác nhau.

Ví dụ:
- Order CANCELLED trước capture: không có tiền đã thu.
- Order CANCELLED sau capture, refund SUCCEEDED toàn bộ: đã từng thu tiền, sau đó hoàn hết.
- Order COMPLETED nhưng có full refund: order lifecycle vẫn có thể là COMPLETED trong bảng snapshot, còn net collected bằng0.
- Order CANCELLED nhưng refund chưa xử lý: không được tự đặt net collected bằng0; cần đánh dấu số tiền đã thu chưa hoàn.

Không suy ra payment state chỉ từ order status.

### 3.3. Các công thức chuẩn

Với order \(o\):

\[
Captured_o =
\sum_{\text{successful capture transactions}} Amount
\]

\[
Refunded_o =
\sum_{\text{successful refunds}} Amount
\]

\[
NetCollected_o = Captured_o - Refunded_o
\]

Refund pending/failed không được tính vào successful refunds. Authorization và void không phải capture thành công.

Nếu \(Refunded_o > Captured_o\), đó là lỗi cần điều tra; không âm thầm giới hạn refund bằng captured amount để làm báo cáo đẹp hơn.

### 3.4. Phân biệt order cohort và transaction month

- **Order-cohort net collection:** gom capture và refund theo order, sau đó gán về tháng tạo đơn. Refund xảy ra ở tháng sau vẫn được gắn với order cohort gốc.
- **Monthly net cash movement:** capture được ghi vào tháng capture; refund được ghi âm vào tháng refund thực sự thành công.

Hai báo cáo có thể khác nhau theo tháng nhưng phải reconcile trên toàn kỳ nếu cùng phạm vi giao dịch và snapshot. Không dùng chúng thay thế nhau.

## 4. Bộ dữ liệu capstone (hư cấu)

### 4.1. `orders_raw`

Bảng dưới đây có các order versions. `O-204` xuất hiện hai lần vì là hai snapshot hợp lệ theo thời gian; bản ghi mới nhất là trạng thái hiện hành.

| order_id | created_at | updated_at | order_status | order_amount_kvnd |
|---|---|---|---|---:|
| O-101 | 2026-01-05 | 2026-01-06 09:00 | COMPLETED | 1.000 |
| O-102 | 2026-01-12 | 2026-01-12 15:00 | COMPLETED | 500 |
| O-103 | 2026-01-13 | 2026-01-14 10:00 | CANCELLED | 800 |
| O-104 | 2026-01-20 | 2026-01-21 12:00 | COMPLETED | 300 |
| O-105 | 2026-01-22 | 2026-01-22 18:00 | COMPLETED | 400 |
| O-201 | 2026-02-05 | 2026-02-05 14:00 | COMPLETED | 600 |
| O-202 | 2026-02-09 | 2026-02-10 09:00 | CANCELLED | 700 |
| O-203 | 2026-02-16 | 2026-02-16 13:00 | COMPLETED | 200 |
| O-204 | 2026-02-20 | 2026-02-20 09:00 | PROCESSING | 250 |
| O-204 | 2026-02-20 | 2026-02-20 11:00 | COMPLETED | 250 |
| O-401 | 2026-04-03 | 2026-04-03 12:00 | COMPLETED | 900 |
| O-402 | 2026-04-15 | 2026-04-15 16:00 | COMPLETED | 150 |
| O-403 | 2026-04-18 | 2026-04-19 08:00 | CANCELLED | 350 |

### 4.2. `payment_transactions_raw`

`transaction_id` là khóa logical transaction. TX-204 bị ingest hai lần với cùng payload; đây là duplicate delivery, không phải hai lần capture.

| transaction_id | order_id | type | status | amount_kvnd | transaction_date |
|---|---|---|---|---:|---|
| TX-101 | O-101 | CAPTURE | SUCCEEDED | 1.000 | 2026-01-05 |
| TX-102 | O-102 | CAPTURE | SUCCEEDED | 500 | 2026-01-12 |
| TX-103 | O-103 | AUTH | SUCCEEDED | 800 | 2026-01-13 |
| TX-104 | O-103 | VOID | SUCCEEDED | 800 | 2026-01-14 |
| TX-105 | O-104 | CAPTURE | SUCCEEDED | 300 | 2026-01-20 |
| TX-106 | O-105 | CAPTURE | SUCCEEDED | 400 | 2026-01-22 |
| TX-201 | O-201 | CAPTURE | SUCCEEDED | 600 | 2026-02-05 |
| TX-202 | O-202 | CAPTURE | SUCCEEDED | 700 | 2026-02-09 |
| TX-203 | O-203 | CAPTURE | SUCCEEDED | 200 | 2026-02-16 |
| TX-204 | O-204 | CAPTURE | SUCCEEDED | 250 | 2026-02-20 |
| TX-204 | O-204 | CAPTURE | SUCCEEDED | 250 | 2026-02-20 |
| TX-401 | O-401 | CAPTURE | SUCCEEDED | 900 | 2026-04-03 |
| TX-402 | O-402 | CAPTURE | SUCCEEDED | 150 | 2026-04-15 |
| TX-403 | O-403 | AUTH | SUCCEEDED | 350 | 2026-04-18 |
| TX-404 | O-403 | VOID | SUCCEEDED | 350 | 2026-04-19 |

AUTH và VOID được giữ trong payment ledger để audit, nhưng không được tính vào captured amount. Không có CAPTURE nào trong tháng03/2026.

### 4.3. `refunds_raw`

Một order có thể có nhiều refund rows. O-101 được hoàn hai lần ở hai tháng khác nhau; O-105 cũng có hai partial refunds. RF-203 thất bại nên không làm giảm net collected.

| refund_id | order_id | status | amount_kvnd | refund_date |
|---|---|---|---:|---|
| RF-101 | O-101 | SUCCEEDED | 200 | 2026-01-08 |
| RF-102 | O-101 | SUCCEEDED | 100 | 2026-02-03 |
| RF-104 | O-104 | SUCCEEDED | 300 | 2026-01-25 |
| RF-105A | O-105 | SUCCEEDED | 50 | 2026-01-28 |
| RF-105B | O-105 | SUCCEEDED | 50 | 2026-01-30 |
| RF-202 | O-202 | SUCCEEDED | 700 | 2026-02-12 |
| RF-203 | O-203 | FAILED | 40 | 2026-02-18 |
| RF-204 | O-204 | SUCCEEDED | 25 | 2026-02-22 |
| RF-401A | O-401 | SUCCEEDED | 100 | 2026-04-05 |
| RF-401B | O-401 | SUCCEEDED | 200 | 2026-04-10 |

### 4.4. Snapshot và thời điểm chốt

Để có expected results tái lập, giả định:
- Snapshot được chốt sau khi toàn bộ payment/refund events đến hết30/04/2026 đã qua watermark.
- Tất cả refund status trong bảng là trạng thái cuối tại snapshot.
- Không có chargeback, fee, tax hoặc currency conversion.
- Các amount đều cùng currency và cùng đơn vị nghìn đồng.
- Các transaction/refund IDs trong bảng là logical keys; duplicate TX-204 là cùng một payload bị ingest lặp.

 Nếu dữ liệu production có late-arriving updates, phải lưu `snapshot_at`, `ingested_at` và policy restatement. Không so sánh hai lần chạy có độ hoàn chỉnh dữ liệu khác nhau mà không ghi chú.

## 5. Expected results trước khi viết query

Một capstone có thể review được cần expected results độc lập. Hãy tính thủ công từ sample rows trước, sau đó mới viết SQL/Python để tái tạo.

### 5.1. Kết quả chuẩn hóa theo order

Sau khi chọn order snapshot mới nhất, khử exact duplicate TX-204 và chỉ tính successful captures/refunds:

| Order | Latest order status | Order amount | Captured | Successful refunds | Net collected |
|---|---|---:|---:|---:|---:|
| O-101 | COMPLETED | 1.000 | 1.000 | 300 | 700 |
| O-102 | COMPLETED | 500 | 500 | 0 | 500 |
| O-103 | CANCELLED | 800 | 0 | 0 | 0 |
| O-104 | COMPLETED | 300 | 300 | 300 | 0 |
| O-105 | COMPLETED | 400 | 400 | 100 | 300 |
| O-201 | COMPLETED | 600 | 600 | 0 | 600 |
| O-202 | CANCELLED | 700 | 700 | 700 | 0 |
| O-203 | COMPLETED | 200 | 200 | 0 | 200 |
| O-204 | COMPLETED | 250 | 250 | 25 | 225 |
| O-401 | COMPLETED | 900 | 900 | 300 | 600 |
| O-402 | COMPLETED | 150 | 150 | 0 | 150 |
| O-403 | CANCELLED | 350 | 0 | 0 | 0 |
| **Total** | **12 orders** | **6.150** | **5.000** | **1.725** | **3.275** |

### 5.2. Những edge cases được thể hiện

- **Cancelled before capture:** O-103 và O-403 có AUTH/VOID nhưng captured=0.
- **Cancelled after capture:** O-202 đã capture700 và refund thành công700; net collected=0.
- **Completed with full refund:** O-104 vẫn có latest order status COMPLETED, nhưng capture300 và refund300; net=0.
- **Multiple partial refunds:** O-101 có hai refunds tổng300; O-105 có hai refunds tổng100; O-401 có hai refunds tổng300.
- **Refund in a later month:** RF-102 hoàn100 cho O-101 trong tháng02, dù order được tạo tháng01.
- **Failed refund:** RF-203 amount40 không được trừ khỏi net collected của O-203.
- **Versioned order key:** O-204 xuất hiện hai snapshots; chọn trạng thái mới nhất.
- **Duplicate transaction key:** TX-204 lặp cùng payload; chỉ tính một logical capture.

### 5.3. Monthly cash movement theo transaction date

| Month | Successful captures | Capture amount | Successful refunds | Refund amount | Net cash movement |
|---|---:|---:|---:|---:|---:|
| 2026-01 | 4 | 2.200 | 4 | 600 | 1.600 |
| 2026-02 | 4 | 1.750 | 3 | 825 | 925 |
| 2026-03 | 0 | 0 | 0 | 0 | 0 |
| 2026-04 | 2 | 1.050 | 2 | 300 | 750 |
| **Total** | **10** | **5.000** | **9** | **1.725** | **3.275** |

Tháng03 phải xuất hiện với zero vì calendar spine có tháng này và nguồn dữ liệu đã được xác nhận đầy đủ đến snapshot. Nếu chỉ group by transaction table, tháng03 sẽ biến mất.

### 5.4. Order-cohort net collection theo tháng tạo đơn

| Order created month | Orders | Captured amount | Refunds gắn với các orders trong cohort | Net collected |
|---|---:|---:|---:|---:|
| 2026-01 | 5 | 2.200 | 700 | 1.500 |
| 2026-02 | 4 | 1.750 | 725 | 1.025 |
| 2026-03 | 0 | 0 | 0 | 0 |
| 2026-04 | 3 | 1.050 | 300 | 750 |
| **Total** | **12** | **5.000** | **1.725** | **3.275** |

Tháng01 cash movement là1.600 nhưng order-cohort net collection là1.500 vì refund100 của O-101 chỉ phát sinh ở tháng02. Tháng02 cash movement là925 nhưng cohort net collection là1.025 vì cash movement tháng02 bao gồm refund100 của order tháng01. Tổng toàn kỳ vẫn reconcile3.275.

### 5.5. Những số kiểm tra nhanh

- orders_raw:13 rows, 12 distinct order_id.
- payment_transactions_raw:15 rows, 14 distinct transaction_id.
- refunds_raw:10 rows, 10 distinct refund_id.
- Canonical successful capture transactions:10.
- Successful refund records:9; failed refund records:1.
- Total captured:5.000; successful refunds:1.725; net collected:3.275.
- Monthly calendar rows:4; tháng03 có0 capture,0 successful refund và0 net cash movement.

## 6. Chuẩn hóa khóa trùng và phiên bản order

### 6.1. Không phải mọi khóa trùng đều là duplicate sai

Phân biệt ba trường hợp:

1. **Exact duplicate delivery:** cùng logical key, cùng payload, cùng event/transaction bị gửi lại do retry. Có thể giữ một canonical row cho metric sau khi lưu audit.
2. **Versioned record:** cùng order_id nhưng trạng thái/updated_at khác nhau vì bảng lưu lịch sử snapshot. Đây là lịch sử hợp lệ; cần chọn phiên bản đúng cho câu hỏi.
3. **Conflicting duplicate:** cùng logical key nhưng order_id, amount, type, status hoặc timestamp xung đột. Không tự chọn một bản ghi; quarantine và điều tra nguồn.

Deduplicate không có nghĩa xóa lịch sử. Raw layer cần được giữ để trace.

### 6.2. Audit duplicate keys

~~~sql
-- Orders có nhiều phiên bản
SELECT
    order_id,
    COUNT(*) AS version_rows,
    COUNT(DISTINCT updated_at) AS update_versions
FROM orders_raw
GROUP BY order_id
HAVING COUNT(*) > 1;

-- Transaction IDs xuất hiện nhiều hơn một lần, kể cả exact duplicate
SELECT transaction_id, COUNT(*) AS raw_rows
FROM payment_transactions_raw
GROUP BY transaction_id
HAVING COUNT(*) > 1;

-- Transaction IDs có payload conflict
SELECT
    transaction_id,
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT order_id) AS order_ids,
    COUNT(DISTINCT type) AS transaction_types,
    COUNT(DISTINCT status) AS statuses,
    COUNT(DISTINCT amount_kvnd) AS amounts,
    COUNT(DISTINCT transaction_date) AS dates
FROM payment_transactions_raw
GROUP BY transaction_id
HAVING COUNT(DISTINCT order_id) > 1
    OR COUNT(DISTINCT type) > 1
    OR COUNT(DISTINCT status) > 1
    OR COUNT(DISTINCT amount_kvnd) > 1
    OR COUNT(DISTINCT transaction_date) > 1;

-- Refund IDs xuất hiện nhiều hơn một lần, kể cả exact duplicate
SELECT refund_id, COUNT(*) AS raw_rows
FROM refunds_raw
GROUP BY refund_id
HAVING COUNT(*) > 1;

-- Refund IDs có payload conflict
SELECT
    refund_id,
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT order_id) AS order_ids,
    COUNT(DISTINCT amount_kvnd) AS amounts,
    COUNT(DISTINCT status) AS statuses
FROM refunds_raw
GROUP BY refund_id
HAVING COUNT(DISTINCT order_id) > 1
    OR COUNT(DISTINCT amount_kvnd) > 1
    OR COUNT(DISTINCT status) > 1;
~~~

Kết quả mong đợi trong case:
- O-204 xuất hiện hai version rows; đây là version history, không phải hai orders.
- TX-204 xuất hiện hai rows nhưng không có payload conflict; đây là exact duplicate delivery.
- Không có conflicting transaction IDs.
- Không có conflicting refund IDs.

### 6.3. Chọn order snapshot hiện hành

~~~sql
WITH ranked_orders AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY updated_at DESC
        ) AS rn
    FROM orders_raw
)
SELECT
    order_id,
    created_at,
    updated_at,
    order_status,
    order_amount_kvnd
FROM ranked_orders
WHERE rn = 1;
~~~

Trong production, nếu hai rows có cùng updated_at, thêm version number hoặc source sequence ổn định vào ORDER BY. Không dựa vào thứ tự vật lý của rows. Nếu câu hỏi cần lịch sử trạng thái, giữ toàn bộ versions và dựng status intervals thay vì chỉ lấy latest snapshot.

### 6.4. Khử exact duplicate transaction sau khi kiểm conflict

~~~sql
WITH conflicting_keys AS (
    SELECT transaction_id
    FROM payment_transactions_raw
    GROUP BY transaction_id
    HAVING COUNT(DISTINCT order_id) > 1
        OR COUNT(DISTINCT type) > 1
        OR COUNT(DISTINCT status) > 1
        OR COUNT(DISTINCT amount_kvnd) > 1
        OR COUNT(DISTINCT transaction_date) > 1
),
ranked_transactions AS (
    SELECT
        p.*,
        ROW_NUMBER() OVER (
            PARTITION BY transaction_id
            ORDER BY transaction_date, order_id
        ) AS rn
    FROM payment_transactions_raw AS p
    WHERE NOT EXISTS (
        SELECT 1
        FROM conflicting_keys AS c
        WHERE c.transaction_id = p.transaction_id
    )
)
SELECT
    transaction_id,
    order_id,
    type,
    status,
    amount_kvnd,
    transaction_date
FROM ranked_transactions
WHERE rn = 1;
~~~

Query chỉ chọn một row sau khi đã loại keys có payload conflict. Vì case duplicate rows giống hệt nhau nên tie order không ảnh hưởng payload. Với source thực, nên có raw_record_id/ingested_at để audit row canonical được giữ. Các conflicting keys phải được xuất riêng sang quarantine table và làm pipeline fail hoặc warn theo severity.

## 7. Tạo monthly cash movement và giữ tháng zero

### 7.1. Calendar spine

Nếu chỉ group giao dịch theo tháng, SQL chỉ trả về những tháng có rows. Tháng03/2026 không có payment capture/refund sẽ không xuất hiện. Dashboard có thể nối tháng02 thẳng sang tháng04 và che mất một giai đoạn không có hoạt động.

Tạo calendar spine có đủ các tháng cần báo cáo rồi LEFT JOIN aggregate giao dịch vào đó.

Các tên model `payment_transactions_clean` và `refunds_clean` trong query dưới đây được dựng ở mục12. Mục này trình bày logic monthly; hãy chạy sau khi canonicalization và key audit đã hoàn tất.

~~~sql
WITH month_spine AS (
    SELECT DATE '2026-01-01' AS month_start
    UNION ALL SELECT DATE '2026-02-01'
    UNION ALL SELECT DATE '2026-03-01'
    UNION ALL SELECT DATE '2026-04-01'
),
cash_events AS (
    SELECT
        DATE_TRUNC('month', transaction_date) AS month_start,
        transaction_id AS event_id,
        amount_kvnd AS capture_kvnd,
        0 AS refund_kvnd
    FROM payment_transactions_clean
    WHERE type = 'CAPTURE'
      AND status = 'SUCCEEDED'

    UNION ALL

    SELECT
        DATE_TRUNC('month', refund_date) AS month_start,
        refund_id AS event_id,
        0 AS capture_kvnd,
        amount_kvnd AS refund_kvnd
    FROM refunds_clean
    WHERE status = 'SUCCEEDED'
),
monthly_cash AS (
    SELECT
        month_start,
        COUNT(*) AS cash_event_count,
        SUM(capture_kvnd) AS capture_kvnd,
        SUM(refund_kvnd) AS refund_kvnd
    FROM cash_events
    GROUP BY month_start
)
SELECT
    m.month_start,
    COALESCE(c.cash_event_count, 0) AS cash_event_count,
    COALESCE(c.capture_kvnd, 0) AS capture_kvnd,
    COALESCE(c.refund_kvnd, 0) AS refund_kvnd,
    COALESCE(c.capture_kvnd, 0)
        - COALESCE(c.refund_kvnd, 0) AS net_cash_movement_kvnd
FROM month_spine AS m
LEFT JOIN monthly_cash AS c
  ON c.month_start = m.month_start
ORDER BY m.month_start;
~~~

Trong query production, `payment_transactions_clean` và `refunds_clean` là các model đã qua key audit/dedup. Không dùng raw payment table trong monthly sum.

### 7.2. Expected monthly output

| Month | Cash events | Captures | Refunds | Net cash movement |
|---|---:|---:|---:|---:|
| 2026-01 | 8 | 2.200 | 600 | 1.600 |
| 2026-02 | 7 | 1.750 | 825 | 925 |
| 2026-03 | 0 | 0 | 0 | 0 |
| 2026-04 | 4 | 1.050 | 300 | 750 |

### 7.3. Zero không giống missing

Không được COALESCE mọi NULL thành0 mà không kiểm completeness. Có hai tình huống:

- **Verified zero:** source đã load đầy đủ qua watermark, calendar month tồn tại, query không tìm thấy transaction rows. Khi đó count/amount có thể là0.
- **Unknown/incomplete:** source chưa load, batch lỗi, watermark chưa qua cuối tháng hoặc dữ liệu đang backfill. Khi đó kết quả phải là NULL/INCOMPLETE, không phải0.

Có thể join thêm bảng kiểm soát ingestion theo source/month, ví dụ `monthly_load_status` với `is_complete`, `watermark_at` và `snapshot_at`. Chỉ chuyển NULL thành0 khi tháng được xác nhận complete.

### 7.4. SQL với completeness status

~~~sql
WITH monthly_result AS (
    -- Query monthly cash aggregate từ mục 7.1
    SELECT
        month_start,
        cash_event_count,
        capture_kvnd,
        refund_kvnd,
        net_cash_movement_kvnd
    FROM monthly_cash_result
)
SELECT
    m.month_start,
    s.is_complete,
    CASE WHEN s.is_complete
         THEN COALESCE(r.cash_event_count, 0)
         ELSE NULL
    END AS cash_event_count,
    CASE WHEN s.is_complete
         THEN COALESCE(r.capture_kvnd, 0)
         ELSE NULL
    END AS capture_kvnd,
    CASE WHEN s.is_complete
         THEN COALESCE(r.refund_kvnd, 0)
         ELSE NULL
    END AS refund_kvnd,
    CASE WHEN s.is_complete
         THEN COALESCE(r.net_cash_movement_kvnd, 0)
         ELSE NULL
    END AS net_cash_movement_kvnd
FROM month_spine AS m
LEFT JOIN monthly_result AS r
  ON r.month_start = m.month_start
LEFT JOIN monthly_load_status AS s
  ON s.month_start = m.month_start
ORDER BY m.month_start;
~~~

Materialize aggregate từ mục7.1 thành `monthly_cash_result` và output có completeness gate thành `monthly_cash_result_with_status`. `month_spine` phải có đủ tháng; `monthly_load_status` phải có đúng một status row/tháng và watermark đã qua thời điểm chốt.

## 8. Reconcile order cohort với cash movement

### 8.1. Order cohort theo tháng tạo đơn

Từ `order_financials`, group theo tháng `created_at`. Mỗi order đã có captured/refunded aggregate riêng, nên không bị fanout.

~~~sql
SELECT
    DATE_TRUNC('month', created_at) AS order_month,
    COUNT(*) AS order_count,
    SUM(captured_kvnd) AS captured_kvnd,
    SUM(refunded_kvnd) AS refunded_kvnd,
    SUM(net_collected_kvnd) AS net_collected_kvnd
FROM order_financials
GROUP BY DATE_TRUNC('month', created_at)
ORDER BY order_month;
~~~

Để hiển thị tháng03 zero, LEFT JOIN kết quả này vào cùng month spine. Nếu có order được tạo nhưng chưa có payment, order_count có thể lớn hơn0 trong khi captured/refunded đều0; đó là một tình huống khác với tháng không có orders và không có transactions.

### 8.2. Vì sao số theo tháng khác nhau?

Refund RF-102 amount100 của O-101:
- Được ghi vào monthly cash movement tháng02 vì refund thành công ngày03/02.
- Được gắn vào order cohort tháng01 vì O-101 được tạo tháng01.

Vì vậy:
- Jan cash movement =1.600; Jan order-cohort net=1.500.
- Feb cash movement =925; Feb order-cohort net=1.025.
- Tổng toàn kỳ của cả hai cách =3.275.

### 8.3. Reconciliation controls

Một bộ reconciliation tối thiểu cần chứng minh:

\[
TotalCaptured - TotalSuccessfulRefunds = TotalNetCollected
\]

\[
\sum MonthlyNetCashMovement = \sum OrderLevelNetCollected
\]

Hai đẳng thức chỉ đúng nếu cùng transaction/refund scope, currency, snapshot và không có opening/closing balance adjustments ngoài phạm vi. Nếu có chargebacks, fees, reversals hoặc refunds ngoài thời kỳ, bổ sung bridge rõ ràng thay vì ép số khớp.

## 9. Bộ test SQL cho capstone

Một query trả ra số đúng ở sample không đủ để chứng minh pipeline ổn định. Tạo test assertions cho từng invariant và phân loại severity.

Các test dùng `order_financials`, `orders_current`, `payment_transactions_clean` và `refunds_clean` là các model được dựng theo SQL mẫu ở mục12. Test phải chạy trên cùng snapshot và cùng scope với báo cáo.

### 9.1. Uniqueness tests

~~~sql
-- Canonical orders phải unique theo order_id
SELECT order_id, COUNT(*) AS n
FROM orders_current
GROUP BY order_id
HAVING COUNT(*) > 1;

-- Canonical transactions phải unique theo transaction_id
SELECT transaction_id, COUNT(*) AS n
FROM payment_transactions_clean
GROUP BY transaction_id
HAVING COUNT(*) > 1;

-- Canonical refunds phải unique theo refund_id
SELECT refund_id, COUNT(*) AS n
FROM refunds_clean
GROUP BY refund_id
HAVING COUNT(*) > 1;
~~~

Expected: cả ba query trả về0 rows sau canonicalization. Duplicate raw keys vẫn phải được ghi trong audit metrics; test uniqueness trên canonical models không được xóa dấu vết của vấn đề upstream.

### 9.2. Referential integrity tests

~~~sql
-- Transactions không có order parent
SELECT p.transaction_id, p.order_id
FROM payment_transactions_clean AS p
LEFT JOIN orders_current AS o
  ON o.order_id = p.order_id
WHERE o.order_id IS NULL;

-- Refunds không có order parent
SELECT r.refund_id, r.order_id
FROM refunds_clean AS r
LEFT JOIN orders_current AS o
  ON o.order_id = r.order_id
WHERE o.order_id IS NULL;
~~~

Expected:0 orphan rows trong sample. Nếu hệ thống cho phép orphan tạm thời do late-arriving orders, cần grace period và quarantine; không bỏ qua vĩnh viễn.

### 9.3. Financial invariants

~~~sql
-- Refunds không vượt captured
SELECT order_id, captured_kvnd, refunded_kvnd
FROM order_financials
WHERE captured_kvnd < 0
   OR refunded_kvnd < 0
   OR refunded_kvnd > captured_kvnd;

-- Không có amount âm trong payment/refund source
SELECT transaction_id AS record_id
FROM payment_transactions_clean
WHERE amount_kvnd < 0
UNION ALL
SELECT refund_id AS record_id
FROM refunds_clean
WHERE amount_kvnd < 0;
~~~

Expected:0 rows trong sample. Nếu refund vượt capture, phải kiểm duplicated refund, wrong order mapping, multi-capture omission hoặc provider adjustment.

### 9.4. Cancellation checks

~~~sql
SELECT
    order_id,
    captured_kvnd,
    refunded_kvnd,
    net_collected_kvnd
FROM order_financials
WHERE order_status = 'CANCELLED'
  AND captured_kvnd > refunded_kvnd;
~~~

Expected:0 rows trong sample vì O-202 đã refund đủ; O-103/O-403 không capture. Trong production, một row trả về có thể là legitimate in-progress refund, nhưng phải xuất thành exception để owner theo dõi chứ không âm thầm bỏ.

### 9.5. Monthly completeness tests

~~~sql
SELECT
    month_start,
    cash_event_count,
    capture_kvnd,
    refund_kvnd
FROM monthly_cash_result_with_status
WHERE is_complete = TRUE
  AND (
      cash_event_count IS NULL
      OR capture_kvnd IS NULL
      OR refund_kvnd IS NULL
  );
~~~

Expected:0 rows. Kiểm thêm số tháng phải có bằng4 trong case và tháng03 có cash_event_count=0. Không test zero chỉ bằng việc không thấy row trong monthly aggregate.

Kiểm tra status table có đúng một row cho mỗi tháng và không thiếu completeness marker:

~~~sql
SELECT month_start, COUNT(*) AS status_rows
FROM monthly_load_status
GROUP BY month_start
HAVING COUNT(*) <> 1;

SELECT m.month_start
FROM month_spine AS m
LEFT JOIN monthly_load_status AS s
  ON s.month_start = m.month_start
WHERE s.month_start IS NULL
   OR s.is_complete IS NULL;
~~~

Expected:0 rows trong cả hai query; case có4 months và cả4 đã complete tại snapshot.

## 10. Mutation tests: chứng minh bộ test bắt được lỗi

Một test chỉ pass trên sample chưa chứng minh test có khả năng phát hiện lỗi. Mutation test cố ý sửa dữ liệu trong bộ kiểm thử để xác nhận assertion chuyển từ pass sang fail hoặc phát hiện đúng exception. Các snippets trong mục này dùng DataFrames được tạo ở mục11; hãy chạy sau khi chuẩn bị xong input tables.

### 10.1. TX-204 có payload conflict

Tạo một bản sao dữ liệu riêng cho test, thay amount của một raw row TX-204 từ250 thành251:

~~~python
mutated_payments = payments_raw.copy()
tx204_index = mutated_payments.index[
    mutated_payments["transaction_id"].eq("TX-204")
][0]
mutated_payments.loc[tx204_index, "amount_kvnd"] = 251

mutated_variants = (
    mutated_payments.groupby("transaction_id")[payload_cols]
    .nunique()
    .max(axis=1)
)

mutated_conflicts = mutated_variants[mutated_variants > 1].index
assert "TX-204" in mutated_conflicts
~~~

Expected: TX-204 xuất hiện trong conflict list; pipeline phải quarantine key và không tính một trong hai amounts tùy ý.

### 10.2. Duplicate refund key có payload khác

Kiểm tra exact duplicate refund key riêng trước khi kiểm payload conflict:

~~~python
duplicate_refund = refunds_raw.loc[
    refunds_raw["refund_id"].eq("RF-101")
]
mutated_exact_refunds = pd.concat(
    [refunds_raw, duplicate_refund],
    ignore_index=True,
)
assert mutated_exact_refunds["refund_id"].duplicated().sum() == 1
deduped_exact_refunds = mutated_exact_refunds.drop_duplicates(
    subset="refund_id",
    keep="first",
)
assert len(deduped_exact_refunds) == len(refunds_raw)
~~~

~~~python
bad_refund = pd.DataFrame(
    [("RF-101", "O-101", "SUCCEEDED", 999, "2026-01-08")],
    columns=refunds_raw.columns,
)
mutated_refunds = pd.concat(
    [refunds_raw, bad_refund],
    ignore_index=True,
)

refund_payload_cols = [
    "order_id", "status", "amount_kvnd", "refund_date"
]
refund_variants = (
    mutated_refunds.groupby("refund_id")[refund_payload_cols]
    .nunique()
    .max(axis=1)
)
refund_conflicts = refund_variants[refund_variants > 1].index

assert "RF-101" in refund_conflicts
~~~

Expected: RF-101 bị đánh dấu conflict. Không được cộng cả200 và999 hoặc tự giữ một bản ghi để tiếp tục báo cáo.

### 10.3. Refund vượt captured amount

~~~python
bad_refunds = pd.concat(
    [
        successful_refunds,
        pd.DataFrame(
            [("RF-102-EXTRA", "O-101", "SUCCEEDED", 900, "2026-02-04")],
            columns=successful_refunds.columns,
        ),
    ],
    ignore_index=True,
)

bad_refund_totals = (
    bad_refunds.groupby("order_id")["amount_kvnd"].sum()
)
bad_capture_totals = captures.groupby("order_id")["amount_kvnd"].sum()

refund_vs_capture = (
    bad_refund_totals.to_frame("refunded")
    .join(bad_capture_totals.rename("captured"), how="left")
    .fillna({"captured": 0})
)

over_refunded = refund_vs_capture[
    refund_vs_capture["refunded"] > refund_vs_capture["captured"]
]
assert "O-101" in over_refunded.index
~~~

Expected: O-101 bị phát hiện refund vượt capture. Đây là test fail có chủ đích; không giới hạn refund total về capture amount để che lỗi.

### 10.4. Cancelled order đã capture nhưng chưa refund

~~~python
refunds_without_o202 = successful_refunds.loc[
    successful_refunds["order_id"].ne("O-202")
]
refunds_o202 = (
    refunds_without_o202.groupby("order_id")["amount_kvnd"].sum()
)

mutated_financials = order_financials.copy()
mutated_financials["refunded_kvnd"] = (
    mutated_financials["order_id"].map(refunds_o202).fillna(0)
)
mutated_financials["net_collected_kvnd"] = (
    mutated_financials["captured_kvnd"]
    - mutated_financials["refunded_kvnd"]
)

outstanding_cancelled = mutated_financials.loc[
    mutated_financials["order_status"].eq("CANCELLED")
    & mutated_financials["captured_kvnd"].gt(
        mutated_financials["refunded_kvnd"]
    )
]

assert "O-202" in outstanding_cancelled["order_id"].tolist()
~~~

Expected: O-202 được phát hiện là cancelled với captured700 và refund0 trong mutated case. Đây là trạng thái cần theo dõi; không được đổi thành net collected0 bằng cách lọc cancelled orders.

### 10.5. Tháng zero và tháng chưa complete

- **Case A — verified zero:** March có calendar row, source watermark đã qua31/03, không có capture/refund. Kết quả count=0, amount=0.
- **Case B — incomplete:** March chưa có load completion marker. Kết quả phải NULL/INCOMPLETE; không được fill zero.
- **Case C — calendar row missing:** month spine không có March. Đây là lỗi coverage của calendar dimension, không phải tháng zero.

Test cần kiểm cả `month_spine` row count và completeness status, không chỉ kiểm monthly aggregate.

### 10.6. Test matrix và expected outcomes

| Test ID | Mutation/condition | Expected result | Severity |
|---|---|---|---|
| M01 | TX-204 exact duplicate | Deduplicate một logical capture; audit raw duplicate | WARN |
| M02 | TX-204 amount conflict | Quarantine key; block financial publish | FAIL |
| M03 | RF-101 exact duplicate | Audit/deduplicate theo refund contract | WARN |
| M04 | RF-101 payload conflict | Quarantine key; block financial publish | FAIL |
| M05 | Refund total lớn hơn capture | Flag order; block net collection publish | FAIL |
| M06 | Cancelled order trước capture | Captured=0, net=0 | PASS |
| M07 | Cancelled order sau capture, full refund | Capture/refund giữ trong ledger; net=0 | PASS |
| M08 | Cancelled order sau capture, chưa refund | Outstanding exception | WARN/FAIL theo SLA |
| M09 | Completed order full refund | Order status vẫn tách biệt; net=0 | PASS |
| M10 | Failed refund | Không trừ khỏi successful refunds | PASS |
| M11 | March verified zero | Giữ calendar row, count/amount=0 | PASS |
| M12 | March ingestion incomplete | NULL/INCOMPLETE, không fill zero | FAIL |
| M13 | Orphan refund/order | Quarantine hoặc grace period có kiểm soát | WARN/FAIL |
| M14 | Join payment/refund raw gây fanout | Grain test bắt row multiplication | FAIL |
| M15 | Thiếu March trong calendar spine | Calendar coverage test fail | FAIL |

Severity phụ thuộc policy vận hành. Một refund đang xử lý có thể là WARN trong SLA nhưng trở thành FAIL khi quá hạn hoặc ảnh hưởng báo cáo đã publish.

## 11. Kiểm thử bằng Python và pandas

Phần Python dưới đây tái tạo dữ liệu mẫu để kiểm tra các invariants. Code minh họa dùng pandas; trong dự án thực, cần đọc từ các model đã được phân quyền, cố định snapshot và lưu query/run ID.

### 11.1. Tạo input tables

~~~python
import pandas as pd

orders_raw = pd.DataFrame(
    [
        ("O-101", "2026-01-05", "2026-01-06 09:00", "COMPLETED", 1000),
        ("O-102", "2026-01-12", "2026-01-12 15:00", "COMPLETED", 500),
        ("O-103", "2026-01-13", "2026-01-14 10:00", "CANCELLED", 800),
        ("O-104", "2026-01-20", "2026-01-21 12:00", "COMPLETED", 300),
        ("O-105", "2026-01-22", "2026-01-22 18:00", "COMPLETED", 400),
        ("O-201", "2026-02-05", "2026-02-05 14:00", "COMPLETED", 600),
        ("O-202", "2026-02-09", "2026-02-10 09:00", "CANCELLED", 700),
        ("O-203", "2026-02-16", "2026-02-16 13:00", "COMPLETED", 200),
        ("O-204", "2026-02-20", "2026-02-20 09:00", "PROCESSING", 250),
        ("O-204", "2026-02-20", "2026-02-20 11:00", "COMPLETED", 250),
        ("O-401", "2026-04-03", "2026-04-03 12:00", "COMPLETED", 900),
        ("O-402", "2026-04-15", "2026-04-15 16:00", "COMPLETED", 150),
        ("O-403", "2026-04-18", "2026-04-19 08:00", "CANCELLED", 350),
    ],
    columns=[
        "order_id", "created_at", "updated_at",
        "order_status", "order_amount_kvnd"
    ],
)

payments_raw = pd.DataFrame(
    [
        ("TX-101", "O-101", "CAPTURE", "SUCCEEDED", 1000, "2026-01-05"),
        ("TX-102", "O-102", "CAPTURE", "SUCCEEDED", 500, "2026-01-12"),
        ("TX-103", "O-103", "AUTH", "SUCCEEDED", 800, "2026-01-13"),
        ("TX-104", "O-103", "VOID", "SUCCEEDED", 800, "2026-01-14"),
        ("TX-105", "O-104", "CAPTURE", "SUCCEEDED", 300, "2026-01-20"),
        ("TX-106", "O-105", "CAPTURE", "SUCCEEDED", 400, "2026-01-22"),
        ("TX-201", "O-201", "CAPTURE", "SUCCEEDED", 600, "2026-02-05"),
        ("TX-202", "O-202", "CAPTURE", "SUCCEEDED", 700, "2026-02-09"),
        ("TX-203", "O-203", "CAPTURE", "SUCCEEDED", 200, "2026-02-16"),
        ("TX-204", "O-204", "CAPTURE", "SUCCEEDED", 250, "2026-02-20"),
        ("TX-204", "O-204", "CAPTURE", "SUCCEEDED", 250, "2026-02-20"),
        ("TX-401", "O-401", "CAPTURE", "SUCCEEDED", 900, "2026-04-03"),
        ("TX-402", "O-402", "CAPTURE", "SUCCEEDED", 150, "2026-04-15"),
        ("TX-403", "O-403", "AUTH", "SUCCEEDED", 350, "2026-04-18"),
        ("TX-404", "O-403", "VOID", "SUCCEEDED", 350, "2026-04-19"),
    ],
    columns=[
        "transaction_id", "order_id", "type", "status",
        "amount_kvnd", "transaction_date"
    ],
)

refunds_raw = pd.DataFrame(
    [
        ("RF-101", "O-101", "SUCCEEDED", 200, "2026-01-08"),
        ("RF-102", "O-101", "SUCCEEDED", 100, "2026-02-03"),
        ("RF-104", "O-104", "SUCCEEDED", 300, "2026-01-25"),
        ("RF-105A", "O-105", "SUCCEEDED", 50, "2026-01-28"),
        ("RF-105B", "O-105", "SUCCEEDED", 50, "2026-01-30"),
        ("RF-202", "O-202", "SUCCEEDED", 700, "2026-02-12"),
        ("RF-203", "O-203", "FAILED", 40, "2026-02-18"),
        ("RF-204", "O-204", "SUCCEEDED", 25, "2026-02-22"),
        ("RF-401A", "O-401", "SUCCEEDED", 100, "2026-04-05"),
        ("RF-401B", "O-401", "SUCCEEDED", 200, "2026-04-10"),
    ],
    columns=["refund_id", "order_id", "status", "amount_kvnd", "refund_date"],
)
~~~

### 11.2. Canonicalize order snapshots

~~~python
orders_raw["created_at"] = pd.to_datetime(orders_raw["created_at"])
orders_raw["updated_at"] = pd.to_datetime(orders_raw["updated_at"])

orders_current = (
    orders_raw
    .sort_values(["order_id", "updated_at"])
    .drop_duplicates("order_id", keep="last")
)

assert len(orders_raw) == 13
assert orders_raw["order_id"].nunique() == 12
assert len(orders_current) == 12
assert orders_current["order_id"].is_unique

o204 = orders_current.loc[
    orders_current["order_id"].eq("O-204"), "order_status"
].item()
assert o204 == "COMPLETED"
~~~

### 11.3. Audit và deduplicate payment transactions

~~~python
payload_cols = [
    "order_id", "type", "status", "amount_kvnd", "transaction_date"
]

payload_variants = (
    payments_raw.groupby("transaction_id")[payload_cols]
    .nunique()
    .max(axis=1)
)

conflicting_tx_ids = payload_variants[payload_variants > 1].index
assert len(conflicting_tx_ids) == 0

payments_clean = payments_raw.drop_duplicates(
    subset="transaction_id",
    keep="first",
)

assert len(payments_raw) == 15
assert payments_raw["transaction_id"].nunique() == 14
assert len(payments_clean) == 14
assert payments_clean["transaction_id"].is_unique

captures = payments_clean.loc[
    payments_clean["type"].eq("CAPTURE")
    & payments_clean["status"].eq("SUCCEEDED")
].copy()
assert len(captures) == 10
assert captures["amount_kvnd"].sum() == 5000
~~~

Nếu `conflicting_tx_ids` không rỗng, dừng bước build financial facts và quarantine các keys đó. Không chạy `drop_duplicates(keep="first")` để che payload conflict.

### 11.4. Aggregate refunds và tạo order financial facts

~~~python
assert refunds_raw["refund_id"].is_unique

successful_refunds = refunds_raw.loc[
    refunds_raw["status"].eq("SUCCEEDED")
].copy()

assert len(successful_refunds) == 9
assert refunds_raw.loc[
    refunds_raw["status"].eq("FAILED"), "amount_kvnd"
].sum() == 40

capture_by_order = (
    captures.groupby("order_id", as_index=False)
    .agg(captured_kvnd=("amount_kvnd", "sum"))
)

refund_by_order = (
    successful_refunds.groupby("order_id", as_index=False)
    .agg(refunded_kvnd=("amount_kvnd", "sum"))
)

order_financials = (
    orders_current
    .merge(capture_by_order, on="order_id", how="left", validate="one_to_one")
    .merge(refund_by_order, on="order_id", how="left", validate="one_to_one")
)

order_financials[["captured_kvnd", "refunded_kvnd"]] = (
    order_financials[["captured_kvnd", "refunded_kvnd"]].fillna(0)
)

order_financials["net_collected_kvnd"] = (
    order_financials["captured_kvnd"]
    - order_financials["refunded_kvnd"]
)

assert len(order_financials) == 12
assert order_financials["order_id"].is_unique
assert order_financials["captured_kvnd"].sum() == 5000
assert order_financials["refunded_kvnd"].sum() == 1725
assert order_financials["net_collected_kvnd"].sum() == 3275
assert (order_financials["refunded_kvnd"]
        <= order_financials["captured_kvnd"]).all()
~~~

`validate="one_to_one"` khiến pandas báo lỗi nếu aggregate bên phải vẫn có nhiều hơn một row/order. Đây là kiểm tra grain hữu ích ngay tại bước join.

### 11.5. Monthly cash movement và calendar spine

~~~python
capture_events = captures.assign(
    month=pd.to_datetime(captures["transaction_date"])
        .dt.to_period("M").dt.to_timestamp(),
    capture_kvnd=captures["amount_kvnd"],
    refund_kvnd=0,
)[["month", "transaction_id", "capture_kvnd", "refund_kvnd"]]

refund_events = successful_refunds.assign(
    month=pd.to_datetime(successful_refunds["refund_date"])
        .dt.to_period("M").dt.to_timestamp(),
    capture_kvnd=0,
    refund_kvnd=successful_refunds["amount_kvnd"],
)[["month", "refund_id", "capture_kvnd", "refund_kvnd"]]

cash_events = pd.concat(
    [
        capture_events.rename(columns={"transaction_id": "event_id"}),
        refund_events.rename(columns={"refund_id": "event_id"}),
    ],
    ignore_index=True,
)

monthly = (
    cash_events.groupby("month", as_index=False)
    .agg(
        cash_event_count=("event_id", "nunique"),
        capture_kvnd=("capture_kvnd", "sum"),
        refund_kvnd=("refund_kvnd", "sum"),
    )
)

month_spine = pd.DataFrame(
    {"month": pd.date_range("2026-01-01", "2026-04-01", freq="MS")}
)

monthly_full = month_spine.merge(
    monthly, on="month", how="left", validate="one_to_one"
)

# Sample đã xác nhận complete qua snapshot; vì vậy NULL có nghĩa verified zero.
monthly_full[["cash_event_count", "capture_kvnd", "refund_kvnd"]] = (
    monthly_full[["cash_event_count", "capture_kvnd", "refund_kvnd"]]
    .fillna(0)
)

monthly_full["net_cash_movement_kvnd"] = (
    monthly_full["capture_kvnd"] - monthly_full["refund_kvnd"]
)

assert len(monthly_full) == 4
assert monthly_full["month"].dt.month.tolist() == [1, 2, 3, 4]
assert monthly_full["cash_event_count"].tolist() == [8, 7, 0, 4]
assert monthly_full["net_cash_movement_kvnd"].tolist() == [
    1600, 925, 0, 750
]
assert monthly_full["net_cash_movement_kvnd"].sum() == 3275
~~~

Nếu month completeness chưa được xác nhận, không dùng `fillna(0)` ở bước này. Giữ missing value và gắn trạng thái `INCOMPLETE` đến khi ingestion watermark đạt.

## 12. SQL mẫu tạo order-level financial facts

Lỗi fanout thường xảy ra khi join orders trực tiếp với payment transactions và refunds. Một order có nhiều transactions và nhiều refund rows; join đồng thời có thể tạo tích Descartes giữa hai bảng con.

### 12.1. Ví dụ fanout

O-101 có:
- Một capture1.000.
- Hai successful refunds:200 và100.

Join order với capture rồi với refund raw tạo hai rows cho cùng capture. Nếu cộng capture sau join, amount1.000 bị đếm thành2.000. Nếu order có hai captures và ba refunds, join có thể tạo sáu rows.

Không dùng `SUM(DISTINCT amount)` để chữa fanout. Hai transactions hợp lệ có thể có cùng amount; DISTINCT amount sẽ xóa một khoản tiền thật.

### 12.2. Quy tắc đúng

1. Canonicalize orders về một row/order cho snapshot hiện hành.
2. Kiểm tra transaction/refund keys; quarantine payload conflicts.
3. Deduplicate exact duplicate logical transactions.
4. Aggregate successful captures về một row/order.
5. Aggregate successful refunds về một row/order.
6. Join hai aggregate vào orders.
7. Kiểm tra refunds không vượt captured amount.
8. Tính net collected sau khi grain đã được bảo đảm.

### 12.3. SQL tạo order-level financial facts

~~~sql
WITH ranked_orders AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY updated_at DESC
        ) AS rn
    FROM orders_raw
),
orders_current AS (
    SELECT
        order_id,
        created_at,
        order_status,
        order_amount_kvnd
    FROM ranked_orders
    WHERE rn = 1
),
tx_conflicts AS (
    SELECT transaction_id
    FROM payment_transactions_raw
    GROUP BY transaction_id
    HAVING COUNT(DISTINCT order_id) > 1
        OR COUNT(DISTINCT type) > 1
        OR COUNT(DISTINCT status) > 1
        OR COUNT(DISTINCT amount_kvnd) > 1
        OR COUNT(DISTINCT transaction_date) > 1
),
tx_ranked AS (
    SELECT
        p.*,
        ROW_NUMBER() OVER (
            PARTITION BY transaction_id
            ORDER BY transaction_date, order_id
        ) AS rn
    FROM payment_transactions_raw AS p
    WHERE NOT EXISTS (
        SELECT 1
        FROM tx_conflicts AS c
        WHERE c.transaction_id = p.transaction_id
    )
),
payment_clean AS (
    SELECT *
    FROM tx_ranked
    WHERE rn = 1
),
refund_conflicts AS (
    SELECT refund_id
    FROM refunds_raw
    GROUP BY refund_id
    HAVING COUNT(DISTINCT order_id) > 1
        OR COUNT(DISTINCT status) > 1
        OR COUNT(DISTINCT amount_kvnd) > 1
        OR COUNT(DISTINCT refund_date) > 1
),
refund_ranked AS (
    SELECT
        r.*,
        ROW_NUMBER() OVER (
            PARTITION BY refund_id
            ORDER BY refund_date, order_id
        ) AS rn
    FROM refunds_raw AS r
    WHERE NOT EXISTS (
        SELECT 1
        FROM refund_conflicts AS c
        WHERE c.refund_id = r.refund_id
    )
),
refund_clean AS (
    SELECT *
    FROM refund_ranked
    WHERE rn = 1
),
capture_by_order AS (
    SELECT
        order_id,
        SUM(amount_kvnd) AS captured_kvnd,
        COUNT(*) AS successful_capture_count
    FROM payment_clean
    WHERE type = 'CAPTURE'
      AND status = 'SUCCEEDED'
    GROUP BY order_id
),
refund_by_order AS (
    SELECT
        order_id,
        SUM(amount_kvnd) AS refunded_kvnd,
        COUNT(*) AS successful_refund_count
    FROM refund_clean
    WHERE status = 'SUCCEEDED'
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.created_at,
    o.order_status,
    o.order_amount_kvnd,
    COALESCE(c.captured_kvnd, 0) AS captured_kvnd,
    COALESCE(c.successful_capture_count, 0) AS capture_count,
    COALESCE(r.refunded_kvnd, 0) AS refunded_kvnd,
    COALESCE(r.successful_refund_count, 0) AS refund_count,
    COALESCE(c.captured_kvnd, 0)
        - COALESCE(r.refunded_kvnd, 0) AS net_collected_kvnd
FROM orders_current AS o
LEFT JOIN capture_by_order AS c
  ON c.order_id = o.order_id
LEFT JOIN refund_by_order AS r
  ON r.order_id = o.order_id;
~~~

Các CTE conflict ở đây loại keys có payload không nhất quán khỏi kết quả tài chính. Trong pipeline thực tế, đồng thời phải xuất danh sách keys đó sang quarantine và theo dõi số lượng bị loại; không để exclusion diễn ra âm thầm. Query minh họa dùng `updated_at` để chọn order snapshot mới nhất; thêm source sequence khi timestamp có thể trùng. Materialize các CTE `orders_current`, `payment_clean` và `refund_clean` thành staging models; materialize kết quả cuối thành `order_financials` để các test ở mục9 có thể chạy độc lập. Chỉ COALESCE missing aggregates thành0 sau khi source completeness được xác nhận.

### 12.4. Kiểm tra kết quả order-level

Với sample, order-level financial facts phải có12 rows và các totals:
- Captured amount =5.000.
- Successful refund amount =1.725.
- Net collected amount =3.275.
- O-101 refunded300 qua hai refund records.
- O-105 refunded100 qua hai refund records.
- O-202 CANCELLED, captured700, refunded700, net0.
- O-103 CANCELLED, captured0, refunded0, net0.
- O-104 COMPLETED, captured300, refunded300, net0.
- O-203 có refund FAILED40 nhưng successful refund amount bằng0.

## 13. Phân loại đơn hủy và refund

### 13.1. Không loại đơn hủy khỏi payment ledger

Nếu loại toàn bộ CANCELLED orders khỏi báo cáo payments, sẽ mất:
- Captures đã xảy ra trước khi order bị hủy.
- Refunds phát sinh sau khi hủy.
- Số tiền đã thu nhưng chưa hoàn.
- Thông tin về lỗi vận hành hoặc trạng thái xử lý refund.

Giữ order status và payment/refund facts ở các cột riêng. Một cancelled order có thể có net collected0 sau refund, nhưng lịch sử cash movement vẫn có capture và refund.

### 13.2. Phân loại cancelled orders

| Trường hợp | Captured | Successful refund | Diễn giải |
|---|---:|---:|---|
| Cancelled before capture | 0 | 0 | Không có tiền đã thu |
| Cancelled after capture, full refund | >0 | = captured | Đã thu và hoàn hết |
| Cancelled after capture, partial refund | >0 | < captured | Còn số tiền chưa hoàn/đang xử lý |
| Cancelled after capture, no refund | >0 | 0 | Cần điều tra outstanding balance/refund workflow |

Trong sample, O-103 và O-403 thuộc nhóm đầu; O-202 thuộc nhóm thứ hai. Không có sample ở nhóm ba và bốn, nhưng pipeline phải có test cho các trường hợp này.

### 13.3. SQL tìm cancelled orders có capture

~~~sql
SELECT
    order_id,
    order_status,
    captured_kvnd,
    refunded_kvnd,
    net_collected_kvnd,
    CASE
        WHEN captured_kvnd = 0 THEN 'CANCELLED_BEFORE_CAPTURE'
        WHEN refunded_kvnd = captured_kvnd THEN 'CANCELLED_FULLY_REFUNDED'
        WHEN refunded_kvnd < captured_kvnd THEN 'CANCELLED_REFUND_OUTSTANDING'
        ELSE 'REFUND_EXCEEDS_CAPTURE'
    END AS cancellation_payment_case
FROM order_financials
WHERE order_status = 'CANCELLED';
~~~

`order_financials` ở đây là kết quả CTE/order-level model của mục trước. Nếu có refund pending, nên bổ sung cột pending amount riêng; không gộp pending vào successful refund.

### 13.4. Kiểm tra amount constraints

Các điều kiện cần cảnh báo/fail:
- captured amount âm.
- refund amount âm hoặc bằng0 khi contract không cho phép.
- successful refunds lớn hơn captured.
- order amount lệch capture ngoài tolerance được duyệt.
- completed order không có capture nhưng vẫn được tính vào collected sales.
- cancelled order có capture nhưng chưa có refund theo policy.
- refund thành công không có parent order hoặc không có payment reference hợp lệ.

Không phải mọi mismatch đều là lỗi. Partial capture, deposit, split tender, currency conversion và charge adjustment có thể hợp lệ nếu mô hình hỗ trợ. Hãy định nghĩa tolerance và exception policy cùng Finance/Payment owner.


## 14. Workflow, acceptance criteria và bàn giao

### 14.1. Thứ tự triển khai

1. **Freeze snapshot:** ghi snapshot_at, source watermarks và thời điểm dữ liệu hoàn tất.
2. **Audit raw keys:** thống kê repeated keys, exact duplicates và payload conflicts.
3. **Canonicalize orders:** chọn latest order version theo updated_at và tie-breaker ổn định.
4. **Quarantine conflicts:** không đưa transaction/refund keys có payload conflict vào financial model.
5. **Deduplicate exact delivery:** giữ một logical transaction/refund cho metrics, đồng thời lưu raw audit counts.
6. **Aggregate children:** tính successful captures và refunds riêng ở order grain.
7. **Build order financial facts:** join các aggregates vào orders_current với cardinality one-to-one.
8. **Run business checks:** cancellation cases, refund limits, orphan keys, order/capture mismatches.
9. **Build monthly cash movement:** dùng calendar spine và completeness gate.
10. **Reconcile:** đối chiếu order-level totals, transaction-month totals và source ledger.
11. **Run mutation tests:** xác nhận test bắt được duplicate conflict, over-refund và incomplete month.
12. **Publish/report:** chỉ phát hành sau khi severity FAIL đã được xử lý hoặc có exception approval.

### 14.2. Acceptance criteria cho sample

| Hạng mục | Expected | Điều kiện pass |
|---|---:|---|
| Canonical orders | 12 | Unique order_id |
| Raw order rows | 13 | O-204 có2 versions |
| Raw payment rows | 15 | 14 distinct transaction_id |
| Exact duplicate transaction keys | 1 key | TX-204 |
| Conflicting transaction keys | 0 | Không có payload conflict |
| Refund rows | 10 | 10 distinct refund_id |
| Successful refund rows | 9 | Failed row RF-203 bị loại khỏi sum |
| Successful capture transactions | 10 | Tổng5.000 |
| Successful refunds | 1.725 | Không tính failed/pending |
| Net collected | 3.275 | Capture trừ successful refunds |
| Cancelled orders | 3 | O-103, O-202, O-403 |
| Cancelled with outstanding captured balance | 0 | O-202 đã hoàn đủ |
| Monthly spine | 4 months | Jan–Apr đều xuất hiện |
| March cash events | 0 | Source complete và amount=0 |
| Reconciliation difference | 0 | Hai cách tổng hợp cùng scope |

### 14.3. Điều kiện chặn publish

Không phát hành financial metrics nếu:
- Có transaction/refund key conflict chưa được giải quyết.
- Refund thành công vượt captured amount.
- Join cardinality làm tăng order rows.
- Snapshot/source completeness chưa được xác nhận.
- Tháng cần báo cáo không có calendar row.
- Monthly cash movement và order-level net không reconcile, chưa có bridge giải thích.
- Một cancelled order có capture chưa hoàn nhưng bị loại khỏi exception report.
- Currency hoặc amount units bị trộn.

Một WARN có thể được chấp nhận khi có owner, SLA và note minh bạch. Một FAIL cần sửa dữ liệu/model hoặc có quyết định exception được phê duyệt trước khi publish.

### 14.4. Issue log mẫu

| Field | Ví dụ |
|---|---|
| issue_id | DQ-2026-004 |
| test_id | M02 |
| entity_key | TX-204 |
| severity | FAIL |
| detected_at | 2026-05-01T08:00:00Z |
| snapshot_id | payments_2026_04_v3 |
| evidence | Same transaction_id has different amount |
| impact | Capture total cannot be trusted |
| owner | Payment Data Owner |
| resolution | Confirm provider record; backfill canonical transaction |
| rerun_id | financial_validation_2026_05_02 |
| status | OPEN / RESOLVED / ACCEPTED_EXCEPTION |

Không ghi thông tin thanh toán nhạy cảm hoặc dữ liệu cá nhân không cần thiết vào issue log. Chỉ lưu identifiers nội bộ tối thiểu và evidence cần cho người có quyền điều tra.

### 14.5. Báo cáo bàn giao mẫu

**Kết quả:** PASS trên sample synthetic sau canonicalization và reconciliation.

**Phát hiện:** O-204 có hai order versions; TX-204 là exact duplicate ingestion; O-101/O-105/O-401 có nhiều partial refunds; O-202 bị hủy sau capture và được hoàn đủ; RF-203 failed nên không trừ vào net collected; March có zero transaction events và đã được xác nhận complete.

**Financial controls:** Captures5.000; successful refunds1.725; net collected3.275. Monthly cash movement Jan1.600, Feb925, Mar0, Apr750. Tổng monthly net khớp order-level net.

**Giới hạn:** Các số là dữ liệu hư cấu; net collected không phải accounting revenue; production cần chargeback, fees, tax, FX, pending refund, opening/closing balances và policy ghi nhận.

## 15. Bài tập thực hành

### Dữ kiện dùng cho câu1–25

Dùng case chính trong bài: 12 orders canonical; captured total5.000; successful refunds1.725; net collected3.275. O-103/O-403 bị hủy trước capture; O-202 bị hủy sau capture700 và refund đủ700; O-104 completed nhưng refund đủ300. O-101/O-105/O-401 có nhiều partial refunds. TX-204 là exact duplicate; O-204 có hai order versions; RF-203 failed refund40. Monthly cash movement Jan1.600, Feb925, Mar0, Apr750. Tất cả số tiền là nghìn đồng.

1. Nêu grain và primary key của orders, payment transactions và refunds.
2. Vì sao order_id lặp ở bảng order snapshot không tự động là duplicate sai?
3. Phân biệt exact duplicate delivery, versioned record và conflicting duplicate.
4. Tại sao order status không thể thay thế payment status?
5. Order CANCELLED trước capture có captured amount bằng bao nhiêu theo case?
6. O-202 có order status gì, captured bao nhiêu và refunded bao nhiêu?
7. Vì sao O-104 có status COMPLETED nhưng net collected bằng0?
8. Tính net collected của O-101.
9. Tính tổng refunds của O-105.
10. Vì sao RF-203 amount40 không được trừ khỏi net collected?
11. Tính total captured, successful refunds và net collected của toàn bộ sample.
12. Có bao nhiêu raw payment rows và bao nhiêu distinct transaction IDs?
13. Vì sao TX-204 chỉ được tính một lần?
14. Có bao nhiêu order rows sau khi chọn latest snapshot?
15. Tại sao không dùng SUM(DISTINCT amount) để sửa join fanout?
16. Vì sao phải aggregate refunds về order grain trước khi join vào orders?
17. Tính monthly net cash movement tháng01.
18. Tại sao monthly cash movement tháng02 khác order-cohort net collection tháng02?
19. Tính order-cohort net collection tháng01.
20. Vì sao tháng03 cần xuất hiện trong báo cáo với zero?
21. Khi nào NULL không được chuyển thành0?
22. Nêu ba điều kiện khiến pipeline phải chặn publish.
23. Vì sao một refund_id lặp cùng payload vẫn cần audit?
24. Một transaction_id lặp với amount khác nhau cần xử lý thế nào?
25. Nêu hai reconciliation equations của dự án.

26. **Tình huống độc lập:** một order bị hủy sau capture500, có refund thành công300 và refund pending200. Captured, successful refunded, pending refund và net collected cần được biểu diễn ra sao?
27. **Tình huống độc lập:** một order có hai capture thành công250 và250, cùng một refund thành công100. Vì sao không thể deduplicate theo order_id?
28. **Tình huống độc lập:** một refund thành công xuất hiện hai lần cùng refund_id, cùng amount và cùng timestamp. Cần kiểm tra gì trước khi giữ một row?
29. **Tình huống độc lập:** tháng05 không có transaction rows nhưng payment source chưa qua watermark cuối tháng. Báo cáo nên hiển thị gì?
30. Viết một đoạn bàn giao ngắn phân biệt kết quả kiểm thử, ngoại lệ còn mở và giới hạn của net collected.

## 16. Gợi ý tự đối chiếu và đáp án

1. `orders`: một hàng/order_id hiện hành; `payment_transactions`: một hàng/transaction_id; `refunds`: một hàng/refund_id.
2. Vì order table có thể lưu snapshot/version history; cần chọn latest version hoặc dựng lịch sử trạng thái theo thời gian.
3. Exact duplicate có cùng key và payload; versioned record là các trạng thái/phiên bản hợp lệ; conflicting duplicate có cùng key nhưng payload không nhất quán.
4. Order lifecycle và payment lifecycle độc lập. Order bị hủy vẫn có thể đã capture; order completed vẫn có thể được refund.
5. Captured=0 vì chưa có capture thành công; AUTH/VOID không phải tiền đã thu.
6. O-202 CANCELLED; captured700; successful refund700; net collected0.
7. Vì captured300 và successful refund300; order status không tự đổi chỉ vì refund.
8. O-101: captured1.000−refund300=700.
9. O-105:50+50=100.
10. Vì refund status FAILED; không phải tiền hoàn thành công.
11. Captured5.000; successful refunds1.725; net collected3.275.
12. 15 raw payment rows,14 distinct transaction IDs.
13. Hai raw rows cùng TX-204 có cùng payload nên là một logical capture được ingest lặp.
14. 12 canonical orders; O-204 chỉ còn latest snapshot.
15. Hai transactions khác nhau có thể cùng amount; SUM(DISTINCT amount) sẽ xóa một khoản hợp lệ và không giải quyết đúng grain.
16. Vì order có nhiều refund rows; pre-aggregate bảo đảm một row/order và tránh nhân capture/order amount khi join.
17. Jan:2.200−600=1.600.
18. Refund100 của O-101 xảy ra tháng02 nhưng thuộc order cohort tháng01; cash movement theo transaction date, order cohort theo created month.
19. Jan cohort:2.200−700=1.500.
20. Calendar spine giữ mọi tháng trong kỳ; zero chỉ được ghi sau khi source completeness đã xác nhận.
21. Khi source chưa load đủ, watermark chưa qua kỳ, batch lỗi hoặc dữ liệu đang backfill; khi đó NULL/INCOMPLETE đúng hơn zero.
22. Ví dụ: payload conflict chưa giải quyết; successful refunds vượt captures; month completeness chưa xác nhận; orphan financial records; reconciliation lệch chưa giải thích.
23. Để phát hiện retry ingestion, giữ audit raw rows và deduplicate đúng logical refund; nếu không, tiền hoàn có thể bị trừ hai lần.
24. Quarantine transaction_id, điều tra provider/source payload và không chọn ngẫu nhiên một record.
25. Tổng captured−tổng successful refunds=tổng net collected; tổng monthly net cash movement=tổng order-level net collected khi cùng scope/currency/snapshot.
26. Captured500; successful refunded300; pending refund200; net collected theo tiền đã hoàn thành công là200. Pending200 cần hiển thị riêng như outstanding refund, không trừ vào successful refund cho đến khi trạng thái thành công.
27. Vì hai transaction IDs khác nhau là hai lần capture hợp lệ; aggregate theo order_id sẽ cộng500. Deduplicate theo order_id sẽ làm mất một capture.
28. Kiểm provider refund reference/idempotency key, payload, source retry logs và trạng thái cuối; xác nhận cùng một logical refund trước khi deduplicate. Nếu payload khác, quarantine.
29. Hiển thị NULL/INCOMPLETE và completeness status; không fill0 vì chưa chứng minh tháng không có giao dịch.
30. Ví dụ: “Bộ kiểm thử pass trên snapshot đã complete; đã canonicalize 12 orders, loại exact duplicate TX-204 khỏi metric, captured5.000, successful refunds1.725 và net collected3.275. Không còn payload conflict hoặc refund vượt capture trong sample. Tháng03 được giữ trong calendar spine với zero sau khi watermark hoàn tất. Net collected là capture trừ successful refunds, chưa phản ánh fees, taxes, chargebacks hay accounting recognition.”

## 17. Checklist trước khi bàn giao

### 17.1. Source và grain

- [ ] Snapshot time, watermark và source completeness được ghi.
- [ ] Orders, transactions và refunds có grain/primary key rõ.
- [ ] Order versions được chọn theo deterministic ordering.
- [ ] Exact duplicates và payload conflicts được phân biệt.
- [ ] Conflicting keys được quarantine và có owner.
- [ ] Raw rows và audit counts được giữ để truy vết.
- [ ] Transaction/refund foreign keys được đối chiếu với orders.

### 17.2. Financial logic

- [ ] Chỉ CAPTURE thành công được tính vào captured amount.
- [ ] AUTH/VOID không bị tính như tiền đã thu.
- [ ] Chỉ refund SUCCEEDED được trừ khỏi net collected.
- [ ] Multiple partial refunds được cộng ở refund grain.
- [ ] Refund pending/failed được theo dõi riêng.
- [ ] Cancelled before capture và cancelled after capture được phân biệt.
- [ ] Refund total không vượt captured amount.
- [ ] Order amount, capture amount và net collected không bị gọi chung là revenue.
- [ ] Payments/refunds được pre-aggregate trước khi join vào orders.
- [ ] Join cardinality và order grain được kiểm tra.

### 17.3. Monthly reporting và reconciliation

- [ ] Calendar spine chứa đủ mọi tháng trong kỳ.
- [ ] Verified zero được phân biệt với missing/incomplete.
- [ ] Chỉ fill NULL thành0 sau completeness gate.
- [ ] Monthly cash movement dùng transaction/refund date.
- [ ] Order-cohort net collection dùng order month.
- [ ] Refund phát sinh ở tháng sau được gắn đúng theo từng view.
- [ ] Tổng captured−successful refunds khớp net collected.
- [ ] Tổng monthly net cash movement khớp order-level net trên cùng scope.
- [ ] Currency, units, snapshot và timezones thống nhất.

### 17.4. Test và communication

- [ ] SQL uniqueness, referential integrity và amount constraints pass.
- [ ] Python assertions pass trên sample.
- [ ] Mutation tests bắt được payload conflict và over-refund.
- [ ] Tháng incomplete không bị báo thành zero.
- [ ] Expected outputs được đối soát độc lập.
- [ ] Severity, owner, SLA và rerun ID được ghi.
- [ ] Exceptions còn mở được nêu trong báo cáo.
- [ ] Finance/Payment owner xác nhận semantics trước khi dùng cho reporting chính thức.

## 18. Tổng kết

Các edge cases trong capstone cho thấy số liệu giao dịch chỉ đáng tin khi grain, trạng thái và thời điểm được xác định đúng. Một order có thể có nhiều payment transactions và nhiều refund records; một order_id lặp có thể là version history; một transaction_id lặp có thể là retry ingestion hoặc payload conflict. Không thể xử lý tất cả bằng một lệnh DISTINCT hoặc bằng cách loại mọi đơn CANCELLED.

Với sample hư cấu, 12 orders canonical có tổng captured5.000, successful refunds1.725 và net collected3.275. O-103 và O-403 bị hủy trước capture; O-202 bị hủy sau capture và được hoàn đủ; O-104 hoàn đủ dù order status vẫn COMPLETED. O-101, O-105 và O-401 có nhiều partial refunds. TX-204 là exact duplicate delivery; O-204 có hai order snapshots; RF-203 là refund thất bại và không làm giảm net collected.

Monthly cash movement là1.600 trong tháng01,925 trong tháng02,0 trong tháng03 và750 trong tháng04. Tháng03 vẫn phải có trong báo cáo vì calendar spine giữ tháng và source đã được xác nhận complete. Refund100 của O-101 xảy ra tháng02 nhưng thuộc order cohort tháng01, vì vậy monthly cash movement và order-cohort net collection có thể khác nhau theo từng tháng dù tổng toàn kỳ vẫn khớp3.275.

**Ghi nhớ cuối capstone:** chọn grain trước khi join; tách order status khỏi payment/refund status; aggregate child tables trước khi nối; quarantine payload conflicts; chỉ trừ successful refunds; và chỉ gọi một tháng là zero khi đã xác nhận dữ liệu đầy đủ. Net collected là phép đo dòng tiền theo semantics đã định nghĩa, không tự động là doanh thu kế toán hoặc lợi nhuận.
