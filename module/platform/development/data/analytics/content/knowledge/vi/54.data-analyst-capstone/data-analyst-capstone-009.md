# Tìm phép JOIN làm tổng thu đơn A tăng từ 100 lên 200 và sửa bằng cách tổng hợp trước

Một báo cáo thanh toán cho thấy đơn A có tổng thu 200, trong khi hệ thống đơn hàng chỉ ghi nhận giá trị 100. Nhóm phân tích kiểm tra payment ledger và thấy đơn A thực ra có hai lần capture: 60 và 40. Hai lần capture là hợp lệ vì khách thanh toán thành hai phần. Sai lệch xuất hiện khi truy vấn JOIN một dòng đơn hàng với hai dòng thanh toán rồi cộng lại order_amount: giá trị 100 của đơn A bị lặp hai lần, thành 200.

Đây là lỗi **join fanout**. Phép JOIN có thể đúng về mặt cú pháp và vẫn làm sai tổng hợp nếu grain của hai bảng khác nhau. Cách sửa là xác định grain của kết quả cần báo cáo, tổng hợp bảng phía nhiều dòng về đúng grain trước, sau đó mới JOIN. Dự án này hướng dẫn tái hiện lỗi, tìm đúng phép JOIN gây nhân dòng, phân biệt order value với net payment, viết truy vấn sửa và kiểm tra các bất biến để ngăn lỗi quay lại.

Bài **“Tìm phép JOIN làm tổng thu đơn A tăng từ 100 lên 200 và sửa bằng cách tổng hợp trước”** thuộc chương **Dự án tổng hợp Data Analyst** của module **DATA_ANALYTICS**. Module giúp chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

> **Nguyên tắc cốt lõi:** Trước khi JOIN, hãy viết ra mỗi dòng của từng bảng đại diện cho điều gì, khóa nào là duy nhất và kết quả cần có một dòng ở grain nào. Nếu hai bảng đều có nhiều dòng cho cùng khóa JOIN, phải xử lý cardinality trước khi cộng các chỉ số ở cấp đơn hàng.

*Đơn vị tiền, order ID, payment event và số liệu trong dự án là dữ liệu giả lập. Các giá trị 100, 60 và 40 được dùng như đơn vị tiền minh họa, không đại diện cho một loại tiền cụ thể.*

## Mục tiêu học tập

Sau bài, người học có thể:

1. Xác định grain của bảng orders, payment events và bảng kết quả.
2. Giải thích quan hệ one-to-one, one-to-many và many-to-many.
3. Tái hiện lỗi khiến order A tăng từ 100 lên 200 sau JOIN.
4. Phân biệt số dòng bị nhân với số tiền thực sự phát sinh.
5. Tìm JOIN nào trong pipeline tạo ra fanout bằng cách kiểm tra từng bước.
6. Hiểu vì sao SUM(DISTINCT amount) và COUNT(DISTINCT order_id) không sửa được mọi lỗi.
7. Tổng hợp bảng phía nhiều dòng về một dòng mỗi order trước khi JOIN.
8. Tách order value, gross captures và net payment thành các metric riêng.
9. Xử lý capture, refund, chargeback, pending và failed theo đúng ý nghĩa.
10. Kiểm tra orphan keys, duplicate keys, join coverage và reconciliation invariants.
11. Dùng SQL và pandas để tái hiện, sửa và xác minh kết quả.
12. Viết kết luận có thể kiểm toán, giải thích được nguyên nhân và tác động.

## 1. Bối cảnh và câu hỏi kinh doanh

Finance nhận báo cáo tổng giá trị đơn hàng từ bảng orders, trong khi nhóm Payments báo cáo số tiền đã capture từ payment provider. Khi đối chiếu một đơn cụ thể, đơn A có giá trị 100 nhưng báo cáo sau JOIN hiển thị 200.

Nhóm Analytics cần trả lời:

- Đơn A có thực sự được thu 200 hay chỉ có giá trị đơn hàng bị lặp?
- Có bao nhiêu payment events gắn với đơn A?
- JOIN nào đã biến một dòng order thành nhiều dòng?
- Những đơn khác có bị nhân số tiền tương tự không?
- Tổng order value và tổng net payment là bao nhiêu?
- Làm thế nào để JOIN hai nguồn mà mỗi đơn chỉ xuất hiện một lần trong bảng báo cáo?
- Những kiểm tra nào cần chạy để bảo đảm lỗi không tái diễn?

### 1.1. Phạm vi metric

Trong bài này, cần phân biệt ba đại lượng:

| Metric | Định nghĩa | Grain nguồn |
| --- | --- | --- |
| **Order value** | Giá trị đơn hàng theo snapshot nghiệp vụ | Một dòng mỗi order |
| **Gross captures** | Tổng capture đã POSTED | Một hoặc nhiều payment events mỗi order |
| **Net payment** | Capture trừ refund và chargeback đã POSTED | Tổng hợp payment events về order |

Không gọi cả ba đại lượng là “doanh thu” nếu chưa có metric contract. Order value không nhất thiết bằng số tiền đã thu; net payment cũng chưa chắc bằng doanh thu kế toán hoặc payout cho đối tác.

### 1.2. Kết quả cần đạt

Truy vấn cuối cùng phải:
- Giữ đúng một dòng cho mỗi order trong bảng báo cáo.
- Giữ nguyên order value của mỗi đơn.
- Tổng hợp payment events theo quy tắc đã thống nhất.
- Không nhân tiền do JOIN.
- Phân biệt đơn không có payment event với đơn có payment event chưa hoàn tất.
- Báo riêng payment events không tìm thấy order.
- Cho phép tái tính kết quả từ dữ liệu nguồn và truy vấn.

## 2. Xác định grain trước khi JOIN

**Grain** là ý nghĩa của một dòng trong bảng. Mọi quyết định JOIN và aggregation phải bắt đầu từ grain.

### 2.1. Bảng orders

Giả định orders có một dòng cho mỗi order:

| order_id | order_amount |
| --- | ---: |
| A | 100 |
| B | 200 |
| C | 150 |

Grain: **một dòng mỗi order_id**.

Khóa order_id phải unique trong snapshot được dùng. Nếu bảng có nhiều phiên bản order, lịch sử trạng thái hoặc snapshot theo ngày, cần chọn đúng bản canonical trước khi coi order_id là unique.

### 2.2. Bảng payment_events

Một order có thể có nhiều payment events. Ví dụ:

| payment_event_id | order_id | event_type | event_status | amount |
| --- | --- | --- | --- | ---: |
| P1 | A | CAPTURE | POSTED | 60 |
| P2 | A | CAPTURE | POSTED | 40 |
| P3 | B | CAPTURE | POSTED | 200 |
| P4 | C | CAPTURE | POSTED | 150 |
| P5 | C | REFUND | POSTED | 20 |

Grain: **một dòng mỗi payment_event_id**.

order_id lặp trong bảng payment events là hợp lệ. Đơn A có hai lần capture; đơn C có một capture và một refund. Không được xóa các dòng này chỉ vì order_id xuất hiện nhiều lần.

### 2.3. Quan hệ giữa hai bảng

| Bảng trái | Bảng phải | Cardinality | Ý nghĩa |
| --- | --- | --- | --- |
| orders | payment_events | one-to-many | Một order có thể có nhiều payment events |
| orders | payment_by_order | one-to-one | Mỗi order có tối đa một dòng payment đã tổng hợp |
| payment_events | orders | many-to-one | Nhiều event cùng tham chiếu một order |

JOIN orders trực tiếp với payment_events tạo ra một dòng kết quả cho mỗi event phù hợp. Vì vậy, dữ liệu ở phía orders được lặp theo số payment events.

### 2.4. Một quy tắc cần ghi trước khi viết truy vấn

Hãy viết rõ:

- orders: một dòng/order.
- payment_events: một dòng/payment event.
- payment_by_order: một dòng/order sau aggregation.
- reconciliation_report: một dòng/order.

Nếu đầu ra cần một dòng/order, không được JOIN trực tiếp hai bảng ở grain order và event rồi cộng các cột order-level.

## 3. Tái hiện lỗi: đơn A từ 100 thành 200

### 3.1. Truy vấn gây lỗi

~~~sql
SELECT
    o.order_id,
    SUM(o.order_amount) AS reported_order_value
FROM orders AS o
JOIN payment_events AS p
    ON p.order_id = o.order_id
WHERE p.event_status = 'POSTED'
GROUP BY o.order_id;
~~~

Truy vấn không sai cú pháp. Lỗi nằm ở việc cộng o.order_amount sau khi order đã được nhân theo số payment events.

### 3.2. Bảng trung gian sau JOIN

Với dữ liệu mẫu, JOIN tạo ra:

| order_id | order_amount | payment_event_id | event amount |
| --- | ---: | --- | ---: |
| A | 100 | P1 | 60 |
| A | 100 | P2 | 40 |
| B | 200 | P3 | 200 |
| C | 150 | P4 | 150 |
| C | 150 | P5 | 20 |

Đơn A có hai dòng. order_amount = 100 xuất hiện hai lần.

Khi GROUP BY order:

| order_id | Số dòng sau JOIN | SUM(order_amount) sai |
| --- | ---: | ---: |
| A | 2 | 200 |
| B | 1 | 200 |
| C | 2 | 300 |
| **Tổng** | **5** | **700** |

Trong bảng nguồn, order value là 100 + 200 + 150 = 450. Sau JOIN, tổng bị thành 700 vì giá trị của A và C bị nhân.

### 3.3. Vì sao tổng của đơn A tăng chính xác từ 100 lên 200?

Đơn A có:
- Một dòng order: 100.
- Hai dòng payment events: 60 và 40.
- JOIN theo order_id tạo hai dòng kết quả.
- Mỗi dòng kết quả mang theo order_amount = 100.

Do đó:

\[
100 \times 2 = 200.
\]

Hai payment events không có nghĩa đơn hàng trị giá 200. Chúng là hai lần ghi nhận thanh toán cho cùng một đơn có order value 100.

### 3.4. Không nhầm payment event amount với order amount

Nếu cộng event amount thô:
- A: 60 + 40 = 100.
- B: 200.
- C: 150 + 20 = 170.

Tổng event amount thô là 470. Nhưng C có refund 20, nên net payment là 150 - 20 = 130. Tổng net payment là 100 + 200 + 130 = 430.

Cùng một bảng JOIN có thể chứa nhiều metric ở nhiều grain. Phải xác định cột nào là order-level, cột nào là event-level và cách tổng hợp từng cột.

## 4. Truy tìm phép JOIN gây fanout

Trong pipeline thực tế, lỗi có thể xuất hiện ở một trong nhiều bước: JOIN order items, payment events, refunds, discounts, support tickets hoặc inventory snapshots. Không chỉ nhìn truy vấn cuối cùng; hãy kiểm tra cardinality từng bước.

### 4.1. Đếm dòng trước và sau từng JOIN

Với mỗi bước, ghi:

| Điểm kiểm tra | Câu hỏi |
| --- | --- |
| Input orders | Có bao nhiêu order rows và distinct order_id? |
| Input child table | Có bao nhiêu dòng mỗi order_id? |
| Sau JOIN | Bao nhiêu dòng mỗi order_id? |
| Sau aggregation | Grain có trở lại một dòng/order? |
| Tổng amount | Có tăng bất thường sau JOIN không? |

Một phép JOIN có thể tăng tổng row count mà vẫn đúng nếu mục tiêu là event-level report. Nó trở thành lỗi khi metric order-level bị cộng trên grain đã bị nhân.

### 4.2. Tìm khóa có nhiều bản ghi ở phía phải

~~~sql
SELECT
    order_id,
    COUNT(*) AS event_rows,
    COUNT(DISTINCT payment_event_id) AS distinct_event_ids
FROM payment_events
GROUP BY order_id
HAVING COUNT(*) > 1
ORDER BY event_rows DESC;
~~~

Kết quả giúp tìm các order có nhiều payment events. Đây là thông tin chẩn đoán, không phải danh sách duplicate cần xóa.

### 4.3. Kiểm tra khóa có unique ở bảng orders không

~~~sql
SELECT
    order_id,
    COUNT(*) AS order_rows
FROM orders
GROUP BY order_id
HAVING COUNT(*) > 1;
~~~

Nếu truy vấn trả về dòng, bảng orders không có một dòng/order như giả định. Có thể bảng chứa version history, snapshots, duplicate ingestion hoặc một grain khác. Phải xử lý nguồn order trước khi pre-aggregate payment events.

### 4.4. Định lượng fanout

~~~sql
SELECT
    o.order_id,
    COUNT(*) AS joined_rows,
    COUNT(DISTINCT p.payment_event_id) AS matched_events,
    MIN(o.order_amount) AS source_order_amount,
    SUM(o.order_amount) AS joined_order_amount
FROM orders AS o
JOIN payment_events AS p
    ON p.order_id = o.order_id
GROUP BY o.order_id
HAVING COUNT(*) > 1;
~~~

Với đơn A, joined_rows = 2, source_order_amount = 100, joined_order_amount = 200.

MIN(order_amount) ở đây chỉ dùng như phép chẩn đoán trong ví dụ, sau khi xác minh mỗi order có đúng một giá trị amount. Không dùng MIN/MAX để âm thầm chọn một giá trị khi nguồn có nhiều phiên bản khác nhau.

### 4.5. Lần theo pipeline từng JOIN một

Nếu pipeline có nhiều bảng, kiểm tra tuần tự:

1. Chạy truy vấn chỉ từ orders; lưu row count, distinct order count và tổng order value.
2. Thêm JOIN đầu tiên; so sánh số dòng và tổng order value.
3. Thêm JOIN tiếp theo; lặp lại kiểm tra.
4. Xác định bước đầu tiên làm một order xuất hiện nhiều dòng hơn dự kiến.
5. Xem bảng phía nhiều dòng có đúng grain hay không.
6. Kiểm tra liệu có nhiều bảng con cùng one-to-many tạo cross product.
7. Sửa tại grain phù hợp rồi kiểm tra lại toàn bộ pipeline.

Không chỉ nhìn tổng cuối cùng. Hai lỗi nhân dòng và lọc dòng có thể bù trừ nhau, làm tổng trông có vẻ đúng dù dữ liệu từng order vẫn sai.

## 5. Cách sửa: tổng hợp payment events trước khi JOIN

### 5.1. Tạo một dòng payment mỗi order

Tổng hợp các payment events về grain order_id trước khi nối với orders.

Quy tắc trong ví dụ:
- CAPTURE + POSTED: cộng amount.
- REFUND + POSTED: trừ amount.
- CHARGEBACK + POSTED: trừ amount.
- PENDING/FAILED: chưa tính vào net payment.
- VOID: không phải tiền đã capture.

~~~sql
WITH payment_by_order AS (
    SELECT
        order_id,
        SUM(
            CASE
                WHEN event_status = 'POSTED'
                 AND event_type = 'CAPTURE'
                    THEN amount
                WHEN event_status = 'POSTED'
                 AND event_type IN ('REFUND', 'CHARGEBACK')
                    THEN -amount
                ELSE 0
            END
        ) AS net_payment,
        SUM(
            CASE
                WHEN event_status = 'POSTED'
                 AND event_type = 'CAPTURE'
                    THEN amount
                ELSE 0
            END
        ) AS gross_captures,
        COUNT(
            CASE
                WHEN event_status = 'POSTED' THEN payment_event_id
            END
        ) AS posted_event_count
    FROM payment_events
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.order_amount,
    COALESCE(p.net_payment, 0) AS net_payment,
    COALESCE(p.gross_captures, 0) AS gross_captures,
    COALESCE(p.posted_event_count, 0) AS posted_event_count
FROM orders AS o
LEFT JOIN payment_by_order AS p
    ON p.order_id = o.order_id
ORDER BY o.order_id;
~~~

CTE payment_by_order có tối đa một dòng/order vì đã GROUP BY order_id. Nếu orders.order_id cũng unique, JOIN cuối cùng giữ một dòng/order.

Ví dụ giả định mỗi order chỉ có một currency. Nếu một order có event ở nhiều currency, phải GROUP BY order_id và currency, sau đó JOIN theo cả hai khóa và đối chiếu với currency của order. Không cộng amount giữa các currency trước khi có quy tắc quy đổi FX được phê duyệt.

### 5.2. Kết quả sau pre-aggregation

| order_id | order_amount | gross_captures | net_payment | posted_event_count |
| --- | ---: | ---: | ---: | ---: |
| A | 100 | 100 | 100 | 2 |
| B | 200 | 200 | 200 | 1 |
| C | 150 | 150 | 130 | 2 |
| **Tổng** | **450** | **450** | **430** | **5** |

Đơn A trở lại đúng 100. Payment events vẫn được tính đầy đủ; không có capture nào bị xóa.

### 5.3. Vì sao dùng LEFT JOIN?

Nếu chỉ dùng INNER JOIN, các order chưa có payment event sẽ biến mất. Điều đó có thể làm báo cáo chỉ còn các order có payment.

Dùng LEFT JOIN từ orders giữ tất cả order trong population. Tuy nhiên, COALESCE(net_payment, 0) chỉ nên diễn giải là chưa có posted payment trong snapshot. Nếu payment feed chưa complete hoặc còn pending events, cần trạng thái riêng như PENDING_RECON, không kết luận đã thu 0.

### 5.4. Giữ trạng thái thanh toán để tránh diễn giải sai

Có thể bổ sung cờ:
- has_posted_payment
- has_pending_event
- has_failed_event
- has_review_exception
- ledger_watermark_complete

Sau đó phân loại:
- NO_PAYMENT_RECORDED: không có event liên quan và ledger đã complete.
- PENDING: còn event pending hoặc chưa qua watermark.
- MATCH: net payment khớp expected amount.
- SHORT: net payment thấp hơn expected.
- OVER: net payment cao hơn expected.
- REVIEW: có orphan, currency mismatch hoặc event lỗi cần điều tra.

Không đánh đồng “không có payment row” với “khách không trả tiền”.

## 6. Cạm bẫy khi có nhiều bảng phía nhiều dòng

Pre-aggregate một bảng là chưa đủ nếu JOIN nhiều bảng one-to-many cùng lúc.

### 6.1. Ví dụ order items và payment events

Giả sử đơn A có:
- Hai order items: 60 và 40.
- Hai payment events: capture 60 và capture 40.

Nếu JOIN orders → order_items → payment_events bằng order_id, kết quả có thể tạo:

| order_id | item_amount | payment_event | payment_amount |
| --- | ---: | --- | ---: |
| A | 60 | P1 | 60 |
| A | 60 | P2 | 40 |
| A | 40 | P1 | 60 |
| A | 40 | P2 | 40 |

Hai items nhân với hai payment events tạo bốn dòng. Tổng item amount bị thành 200; tổng payment amount cũng bị thành 200. Trong nguồn, cả hai tổng chỉ là 100.

Đây là **many-to-many fanout qua nhiều nhánh one-to-many**, dù từng quan hệ riêng lẻ có thể là one-to-many.

### 6.2. Tổng hợp từng nhánh về order trước khi JOIN

~~~sql
WITH item_totals AS (
    SELECT
        order_id,
        SUM(item_amount) AS item_total,
        COUNT(*) AS item_count
    FROM order_items
    GROUP BY order_id
),
payment_totals AS (
    SELECT
        order_id,
        SUM(
            CASE
                WHEN event_status = 'POSTED'
                 AND event_type = 'CAPTURE' THEN amount
                WHEN event_status = 'POSTED'
                 AND event_type IN ('REFUND', 'CHARGEBACK') THEN -amount
                ELSE 0
            END
        ) AS net_payment,
        COUNT(
            CASE WHEN event_status = 'POSTED'
                 THEN payment_event_id END
        ) AS posted_event_count
    FROM payment_events
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.order_amount,
    COALESCE(i.item_total, 0) AS item_total,
    COALESCE(i.item_count, 0) AS item_count,
    COALESCE(p.net_payment, 0) AS net_payment,
    COALESCE(p.posted_event_count, 0) AS posted_event_count
FROM orders AS o
LEFT JOIN item_totals AS i
    ON i.order_id = o.order_id
LEFT JOIN payment_totals AS p
    ON p.order_id = o.order_id;
~~~

Mỗi CTE phía nhiều dòng được đưa về một dòng/order. Các JOIN cuối là one-to-one theo order_id, với điều kiện bảng orders cũng unique.

### 6.3. Pre-aggregation không phải lúc nào cũng là đáp án

Có trường hợp cần giữ event-level rows, ví dụ:
- Phân tích thời gian giữa từng lần capture.
- Điều tra retry/idempotency.
- Đếm refund theo ngày event.
- Phân tích payment failure theo provider response.
- Theo dõi trạng thái từng event.

Khi đó, giữ grain event-level và không cộng cột order-level trên tập đã nhân. Có thể tạo hai bảng kết quả riêng ở hai grain hoặc dùng window/aggregate phù hợp, nhưng phải nói rõ grain của mỗi metric.

## 7. Những cách sửa sai thường gặp

### 7.1. Dùng SUM(DISTINCT order_amount)

~~~sql
SELECT SUM(DISTINCT o.order_amount)
FROM orders AS o
JOIN payment_events AS p
    ON p.order_id = o.order_id;
~~~

Đây không phải cách sửa đúng. SUM(DISTINCT amount) loại các giá trị trùng nhau, không loại duplicate theo order_id.

Nếu hai order khác nhau đều có order_amount = 100, SUM(DISTINCT order_amount) chỉ cộng 100 một lần thay vì 200. Kết quả sai theo cách khác.

### 7.2. Dùng COUNT(DISTINCT order_id) rồi cho rằng tổng đã đúng

COUNT(DISTINCT order_id) có thể trả đúng số order trong khi SUM(order_amount) vẫn bị nhân. Mỗi metric cần kiểm tra ở đúng grain của nó.

### 7.3. SELECT DISTINCT toàn bộ dòng sau JOIN

Nếu hai payment events khác nhau, các dòng sau JOIN vẫn khác nhau ở payment_event_id hoặc amount. SELECT DISTINCT không thể biết cột nào nên giữ một lần và cột nào cần cộng.

### 7.4. Chọn MAX/MIN amount để né fanout

MAX(order_amount) cho một order có thể trả đúng nếu nguồn bảo đảm order_id chỉ có một amount. Nhưng đó chỉ là cách lấy một giá trị order-level sau fanout, không sửa cấu trúc JOIN và không bảo đảm các metric event-level đúng. Nếu order có version hoặc amount thay đổi, MAX/MIN có thể che giấu lỗi.

### 7.5. Lọc một event bằng ROW_NUMBER mà không có business rule

Chọn ROW_NUMBER() = 1 trên payment events sẽ làm mất partial captures, refunds hoặc chargebacks hợp lệ. Chỉ chọn một event khi nghiệp vụ thực sự cần một event canonical, và phải có rule xác định event đó.

## 8. SQL: chẩn đoán và sửa trong một quy trình

Các truy vấn sau dùng cú pháp phổ biến của PostgreSQL. Điều chỉnh hàm/cú pháp theo warehouse thực tế.

### 8.1. Kiểm tra grain và key

~~~sql
-- Orders: expected one row per order_id.
SELECT
    COUNT(*) AS order_rows,
    COUNT(DISTINCT order_id) AS distinct_orders,
    COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_order_rows
FROM orders;

-- Payment events: expected one row per payment_event_id.
SELECT
    COUNT(*) AS event_rows,
    COUNT(DISTINCT payment_event_id) AS distinct_events,
    COUNT(*) - COUNT(DISTINCT payment_event_id) AS duplicate_event_rows
FROM payment_events;
~~~

### 8.2. Kiểm tra phân phối số event trên mỗi order

~~~sql
WITH events_per_order AS (
    SELECT
        order_id,
        COUNT(*) AS event_count
    FROM payment_events
    GROUP BY order_id
)
SELECT
    event_count,
    COUNT(*) AS order_count
FROM events_per_order
GROUP BY event_count
ORDER BY event_count;
~~~

### 8.3. Đối chiếu tổng trước và sau JOIN

~~~sql
WITH source_total AS (
    SELECT SUM(order_amount) AS order_value
    FROM orders
),
joined_total AS (
    SELECT SUM(o.order_amount) AS order_value_after_join
    FROM orders AS o
    JOIN payment_events AS p
        ON p.order_id = o.order_id
)
SELECT
    s.order_value,
    j.order_value_after_join,
    j.order_value_after_join - s.order_value AS fanout_difference
FROM source_total AS s
CROSS JOIN joined_total AS j;
~~~

Truy vấn này cho biết tổng bị thay đổi, nhưng chưa chỉ ra order nào gây ra chênh lệch. Dùng truy vấn theo order ở phần 4 để tìm các key bị nhân.

### 8.4. Kiểm tra orphan events

~~~sql
SELECT
    p.order_id,
    COUNT(*) AS orphan_event_count,
    SUM(p.amount) AS raw_event_amount
FROM payment_events AS p
LEFT JOIN orders AS o
    ON o.order_id = p.order_id
WHERE o.order_id IS NULL
GROUP BY p.order_id;
~~~

Orphan events cần được điều tra riêng. Không gán chúng vào một order gần giống chỉ để làm tổng khớp.

### 8.5. Kiểm tra output sau pre-aggregation

~~~sql
WITH payment_by_order AS (
    SELECT
        order_id,
        SUM(
            CASE
                WHEN event_status = 'POSTED'
                 AND event_type = 'CAPTURE' THEN amount
                WHEN event_status = 'POSTED'
                 AND event_type IN ('REFUND', 'CHARGEBACK') THEN -amount
                ELSE 0
            END
        ) AS net_payment
    FROM payment_events
    GROUP BY order_id
),
report AS (
    SELECT
        o.order_id,
        o.order_amount,
        COALESCE(p.net_payment, 0) AS net_payment
    FROM orders AS o
    LEFT JOIN payment_by_order AS p
        ON p.order_id = o.order_id
)
SELECT
    COUNT(*) AS report_rows,
    COUNT(DISTINCT order_id) AS distinct_orders,
    SUM(order_amount) AS order_value,
    SUM(net_payment) AS net_payment
FROM report;
~~~

Với sample, kết quả:
- report_rows = 3
- distinct_orders = 3
- order_value = 450
- net_payment = 430

## 9. Python/pandas: tái hiện fanout và xác minh cách sửa

Ví dụ dùng dữ liệu synthetic của bài. Không cần kết nối dữ liệu thật để hiểu và kiểm tra logic.

### 9.1. Tạo dataframes

~~~python
import pandas as pd

orders = pd.DataFrame({
    "order_id": ["A", "B", "C"],
    "order_amount": [100, 200, 150],
})

payment_events = pd.DataFrame({
    "payment_event_id": ["P1", "P2", "P3", "P4", "P5"],
    "order_id": ["A", "A", "B", "C", "C"],
    "event_type": ["CAPTURE", "CAPTURE", "CAPTURE", "CAPTURE", "REFUND"],
    "event_status": ["POSTED", "POSTED", "POSTED", "POSTED", "POSTED"],
    "amount": [60, 40, 200, 150, 20],
})

assert orders["order_id"].is_unique
assert payment_events["payment_event_id"].is_unique
~~~

### 9.2. Tái hiện lỗi JOIN

~~~python
joined = orders.merge(
    payment_events,
    on="order_id",
    how="inner",
    validate="one_to_many",
)

wrong_report = (
    joined.groupby("order_id", as_index=False)
    .agg(
        joined_rows=("payment_event_id", "count"),
        reported_order_value=("order_amount", "sum"),
    )
)

print(wrong_report)
~~~

Kết quả mong đợi:

| order_id | joined_rows | reported_order_value |
| --- | ---: | ---: |
| A | 2 | 200 |
| B | 1 | 200 |
| C | 2 | 300 |

validate="one_to_many" giúp kiểm tra quan hệ khi JOIN. Nó không tự sửa phép cộng sai; nó chỉ xác nhận rằng mỗi order bên trái có thể ghép với nhiều event bên phải.

### 9.3. Tổng hợp payment events trước khi JOIN

~~~python
sign = {
    "CAPTURE": 1,
    "REFUND": -1,
    "CHARGEBACK": -1,
}

posted = payment_events.loc[
    payment_events["event_status"].eq("POSTED")
].copy()

posted["signed_amount"] = (
    posted["amount"] * posted["event_type"].map(sign).fillna(0)
)
posted["capture_amount"] = posted["amount"].where(
    posted["event_type"].eq("CAPTURE"), 0
)

payment_by_order = (
    posted.groupby("order_id", as_index=False)
    .agg(
        gross_captures=("capture_amount", "sum"),
        net_payment=("signed_amount", "sum"),
        posted_event_count=("payment_event_id", "nunique"),
    )
)

report = orders.merge(
    payment_by_order,
    on="order_id",
    how="left",
    validate="one_to_one",
)

report[["gross_captures", "net_payment", "posted_event_count"]] = (
    report[["gross_captures", "net_payment", "posted_event_count"]]
    .fillna(0)
)

print(report)
~~~

### 9.4. Kiểm tra bất biến

~~~python
assert orders["order_id"].is_unique
assert payment_by_order["order_id"].is_unique
assert report["order_id"].is_unique
assert len(report) == len(orders)

assert report["order_amount"].sum() == 450
assert report["gross_captures"].sum() == 450
assert report["net_payment"].sum() == 430

order_a = report.loc[report["order_id"].eq("A")].iloc[0]
assert order_a["order_amount"] == 100
assert order_a["gross_captures"] == 100
assert order_a["net_payment"] == 100
~~~

Các assert này kiểm tra kết quả sample. Trong production, không hardcode 450 hoặc 430; so sánh với control totals được tạo độc lập từ nguồn đã được phê duyệt và snapshot tương ứng.

## 10. Thiết kế metric và báo cáo không gây hiểu nhầm

### 10.1. Đặt tên metric theo ý nghĩa

Tránh một cột chung tên revenue nếu chưa rõ nó đại diện điều gì. Ví dụ:

| Tên metric | Định nghĩa đề xuất |
| --- | --- |
| gross_order_value | Tổng order amount ở grain order |
| gross_capture_amount | Tổng capture POSTED ở grain event |
| net_payment_amount | Capture trừ refund/chargeback POSTED |
| open_payment_gap | Expected collectible trừ net payment, theo snapshot |
| payment_event_count | Số event POSTED |
| orders_with_multiple_events | Số order có hơn một payment event |

Gắn metric owner, definition, currency, time attribution và snapshot version.

### 10.2. Đừng cộng các metric khác grain trong cùng một bảng

Một bảng order-level có thể chứa:
- order amount.
- net payment đã aggregate.
- event count.
- số item đã aggregate.
- refund amount đã aggregate.

Nhưng không nên đưa raw payment events hoặc raw order item rows vào bảng order-level rồi cộng các cột order amount.

Nếu cần phân tích event-level, tạo bảng event-level riêng. Nếu cần dashboard order-level, dùng bảng một dòng/order. Có thể có nhiều data marts phục vụ nhiều câu hỏi.

### 10.3. Phân biệt ngày của order và ngày của payment

Một order tạo hôm nay có thể được capture ngày mai và refund tuần sau. Chọn đúng time attribution:
- Order value theo order created/confirmed date.
- Capture theo event date.
- Refund theo refund event date.
- Net payment theo transaction cohort hoặc cash movement period, tùy câu hỏi.

Không JOIN rồi group cả order amount và event amount theo cùng một ngày mà không định nghĩa metric. Một order-level amount lặp trên nhiều event dates có thể bị nhân trong báo cáo ngày.

## 11. Các kiểm soát để ngăn lỗi quay lại

### 11.1. Kiểm soát grain và uniqueness

Mỗi data model nên ghi:
- Grain statement.
- Primary/canonical key.
- Expected cardinality của mỗi relationship.
- Quy tắc xử lý duplicate.
- Owner của bảng và metric.

### 11.2. Kiểm tra fanout tự động

Một số kiểm tra có thể đưa vào pipeline:
- orders.order_id unique.
- payment_by_order.order_id unique.
- report.order_id unique.
- Số dòng report bằng số order đủ điều kiện khi dùng LEFT JOIN.
- Tổng order value sau pre-aggregation bằng control total từ orders.
- Net payment bằng control total từ payment events đã lọc.
- Orphan events được đếm và theo dõi riêng.
- Tỷ lệ order có nhiều payment events được monitor.

Nếu số dòng hoặc tổng tiền thay đổi bất thường sau một JOIN, pipeline nên fail hoặc chuyển trạng thái review thay vì phát hành dashboard.

### 11.3. Data tests cần có

| Test | Kỳ vọng | Khi fail |
| --- | --- | --- |
| orders unique key | Một dòng/order | Dừng và điều tra snapshot/version |
| payment_events unique event ID | Một dòng/event | Quarantine và idempotency review |
| payment_by_order unique key | Một dòng/order | Kiểm tra GROUP BY và key |
| report unique order ID | Một dòng/order | Dừng phát hành |
| Order value invariant | Trước/sau join bằng nhau | Tìm fanout/filter |
| Payment reconciliation | Control total khớp theo currency | Điều tra event/status/cutoff |
| Orphan rate | Trong threshold đã duyệt | Điều tra nguồn và mapping |
| Currency consistency | Không cộng khác currency | Tách currency hoặc FX policy |

### 11.4. Theo dõi thay đổi cardinality

Cardinality có thể đổi khi upstream schema thay đổi. Ví dụ, bảng orders trước đây có một dòng/order nhưng sau khi thêm snapshot hàng ngày có nhiều dòng/order. Truy vấn cũ vẫn chạy nhưng kết quả có thể bị nhân thêm lần nữa.

Khi source thay đổi:
- Cập nhật grain contract.
- Kiểm tra unique key.
- Kiểm tra join relationships.
- Chạy regression tests trên các control totals.
- Review các metric downstream chịu ảnh hưởng.
- Ghi version và ngày triển khai.

## 12. Bài tập độc lập

*Bài tập này dùng dữ liệu riêng, không cộng dồn vào ví dụ A/B/C ở phần trên.*

Một bảng orders có:

| order_id | order_amount |
| --- | ---: |
| X | 80 |
| Y | 120 |

Bảng payment_events có:

| payment_event_id | order_id | event_type | event_status | amount |
| --- | --- | --- | --- | ---: |
| E1 | X | CAPTURE | POSTED | 30 |
| E2 | X | CAPTURE | POSTED | 50 |
| E3 | Y | CAPTURE | POSTED | 120 |

### Câu hỏi

1. Grain của từng bảng là gì?
2. Nếu JOIN trực tiếp và SUM(order_amount) theo order, kết quả của X và Y là bao nhiêu?
3. Vì sao X tăng từ 80 lên 160?
4. Tổng order value trước JOIN là bao nhiêu?
5. Tổng order value sau JOIN là bao nhiêu?
6. Viết CTE tổng hợp payment events theo order trước khi JOIN.
7. Sau khi sửa, mỗi order có bao nhiêu dòng?
8. Vì sao SUM(DISTINCT order_amount) không phải cách sửa tổng quát?
9. Nếu một order có hai payment events cùng amount 50 nhưng hai event ID khác nhau, có được xóa một event không?
10. Nếu có thêm bảng order_items với hai dòng cho X, tại sao JOIN đồng thời items và payment events có thể tạo bốn dòng cho X?
11. Nêu ít nhất bốn data tests để bảo vệ báo cáo khỏi join fanout.
12. Viết kết luận ngắn cho Finance, phân biệt order value với payment amount.

## 13. Lời giải gợi ý

### 13.1. Tái hiện fanout

- orders: một dòng/order.
- payment_events: một dòng/payment event.
- X có hai payment events; Y có một event.

Sau JOIN:
- X xuất hiện hai lần, nên SUM(order_amount) = 80 + 80 = 160.
- Y xuất hiện một lần, nên SUM(order_amount) = 120.

Tổng order value nguồn là 80 + 120 = 200. Tổng sau JOIN là 160 + 120 = 280. Chênh lệch 80 chính là order value của X bị cộng lặp thêm một lần.

### 13.2. CTE sửa

~~~sql
WITH payment_by_order AS (
    SELECT
        order_id,
        SUM(
            CASE
                WHEN event_status = 'POSTED'
                 AND event_type = 'CAPTURE' THEN amount
                WHEN event_status = 'POSTED'
                 AND event_type IN ('REFUND', 'CHARGEBACK') THEN -amount
                ELSE 0
            END
        ) AS net_payment,
        COUNT(*) AS payment_event_count
    FROM payment_events
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.order_amount,
    COALESCE(p.net_payment, 0) AS net_payment,
    COALESCE(p.payment_event_count, 0) AS payment_event_count
FROM orders AS o
LEFT JOIN payment_by_order AS p
    ON p.order_id = o.order_id;
~~~

payment_by_order có tối đa một dòng/order. Nếu orders.order_id unique, kết quả có một dòng cho X và một dòng cho Y.

### 13.3. Vì sao không dùng DISTINCT amount?

DISTINCT áp dụng trên giá trị amount. Nếu X và Y cùng có order_amount = 80, SUM(DISTINCT order_amount) sẽ chỉ cộng 80 một lần dù có hai order khác nhau. Khóa định danh của order mới xác định một đơn; amount không phải khóa.

Hai payment events cùng amount 50 nhưng event ID khác nhau có thể là hai lần capture hợp lệ. Chỉ loại một event khi xác minh đó là duplicate theo provider event identity/idempotency rule.

### 13.4. Nhiều bảng con và kiểm soát

Hai item rows × hai payment event rows tạo bốn joined rows nếu cả hai nhánh được JOIN trực tiếp theo order_id. Hãy aggregate order_items và payment_events riêng về một dòng/order trước khi JOIN với orders.

Data tests gợi ý:
- orders unique theo order_id.
- payment_events unique theo payment_event_id.
- payment_by_order unique theo order_id.
- report unique theo order_id.
- Tổng order_amount sau JOIN bằng source control total.
- Orphan events và currency mismatch được báo riêng.

Kết luận mẫu:

> “Order X có giá trị 80 và hai payment captures 30 + 50. JOIN trực tiếp tạo hai dòng order-level nên báo cáo cộng order value thành 160, dù tổng giá trị đơn nguồn vẫn là 80. Sau khi tổng hợp payment events về một dòng/order rồi LEFT JOIN, order value toàn bộ là 200 và net payment cũng là 200 trong ví dụ này. Cần duy trì kiểm tra uniqueness, cardinality và control totals để ngăn lỗi fanout.”

## 14. Sản phẩm bàn giao và checklist nghiệm thu

### 14.1. Artifact

| Artifact | Nội dung |
| --- | --- |
| Grain contract | Grain, key, cardinality của từng bảng |
| Join diagnosis | Row counts và multiplicity trước/sau từng JOIN |
| Reproduction query | Truy vấn tạo ra A = 200 |
| Corrected query | Pre-aggregate payment events rồi JOIN |
| Reconciliation output | Order value, gross capture, net payment |
| Exception report | Duplicate key, orphan event, status cần review |
| Data tests | Unique key, row count, control totals, orphan rate |
| Decision note | Nguyên nhân, ảnh hưởng, sửa đổi và giới hạn |

### 14.2. Checklist

**Trước JOIN**
- [ ] Đã xác định grain mỗi bảng.
- [ ] Đã xác minh key unique ở bảng được kỳ vọng one-side.
- [ ] Đã xác định cardinality.
- [ ] Đã xác định metric nào ở order grain, metric nào ở event grain.
- [ ] Đã chốt filter status, currency và snapshot.

**Khi chẩn đoán**
- [ ] Có row count và distinct key trước/sau mỗi JOIN.
- [ ] Tìm được order có nhiều dòng ở bảng phía many-side.
- [ ] Tái hiện được order A từ 100 thành 200.
- [ ] Xác định chính xác JOIN đầu tiên gây fanout.
- [ ] Kiểm tra các nhánh one-to-many cùng tạo cross product.

**Sau khi sửa**
- [ ] Tổng hợp mỗi bảng con về đúng grain trước JOIN.
- [ ] Kiểm tra output unique theo order_id.
- [ ] Số order trong report khớp population đủ điều kiện.
- [ ] Order value giữ nguyên control total.
- [ ] Net payment tính đúng theo event status/type.
- [ ] Orphan events và exceptions được báo riêng.
- [ ] Không dùng SUM(DISTINCT amount) để che fanout.
- [ ] Có regression tests và owner.

## Ghi nhớ

Đơn A tăng từ 100 lên 200 vì một dòng order được JOIN với hai payment events. Đây là join fanout do hai bảng khác grain. Hai lần capture 60 và 40 là dữ liệu thanh toán hợp lệ; lỗi nằm ở việc cộng order_amount sau khi nó bị lặp.

Hãy xác định grain, kiểm tra cardinality, tái hiện fanout và tìm bước JOIN đầu tiên làm nhân dòng. Tổng hợp payment events về một dòng/order trước khi JOIN; nếu có nhiều bảng con, tổng hợp từng nhánh riêng. Đừng dùng SUM(DISTINCT amount) hoặc SELECT DISTINCT như một cách sửa chung.

Trong **DATA_ANALYTICS**, một con số đúng phải đi kèm grain đúng, metric definition rõ và kiểm tra có thể tái lập. Khi order value, captures và refunds được giữ ở đúng grain, báo cáo mới phản ánh đúng hoạt động kinh doanh và giúp Finance điều tra ngoại lệ có căn cứ.

