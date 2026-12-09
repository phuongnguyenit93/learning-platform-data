# Phân tích một đặc tả chậm hoặc sai bằng dữ liệu, kế hoạch và minh chứng chạy

## 1. Mục tiêu bài thực hành

Trong bài lab này, bạn sẽ điều tra một báo cáo doanh thu theo khách hàng. Query ban đầu chạy chậm và trả về số tiền sai. Nhiệm vụ là dùng dữ liệu, execution plan và số liệu runtime để xác định từng nguyên nhân, sửa chúng có kiểm chứng và ghi lại bằng chứng đủ để người khác tái hiện kết luận.

Sau bài lab, bạn có thể:

- Tạo một dataset nhỏ có expected result rõ ràng và một dataset lớn hơn để quan sát hiệu năng.
- Phân biệt lỗi semantics với vấn đề hiệu năng.
- Đọc estimated rows, actual rows, loops, buffers và thời gian trong execution plan.
- Nhận diện JOIN fan-out do hai quan hệ one-to-many.
- Viết predicate theo khoảng thời gian để index có thể được sử dụng.
- Sửa query bằng EXISTS khi ý định là kiểm tra sự tồn tại.
- Đối chiếu kết quả sau sửa với một reference calculation.
- Lưu execution manifest để tái chạy và so sánh.

Bài lab dùng PostgreSQL và SQL làm ví dụ chính. Cuối bài có phần liên hệ cách thu thập evidence tương ứng trong Java Stream, logic/rule, constraint solver, DSL và desired-state controller.

## 2. Tình huống nghiệp vụ

Một nhóm phân tích cần báo cáo doanh thu theo khách hàng trong một ngày, với định nghĩa:

- Chỉ xét đơn hàng thuộc tenant 7.
- Chỉ xét đơn hàng có trạng thái PAID.
- Chỉ xét ngày 01-12-2026 theo múi giờ Asia/Ho_Chi_Minh.
- Đơn hàng phải có ít nhất một dòng hàng SKU-A.
- Đơn hàng phải có ít nhất một payment ở trạng thái CAPTURED.
- Mỗi đơn hàng được tính đúng một lần, bất kể có bao nhiêu dòng SKU-A hoặc bao nhiêu payment CAPTURED.
- Doanh thu là orders.total. Bài lab giả định đây là số tiền chuẩn của đơn hàng; không cộng payment.amount.

Định nghĩa cuối cùng rất quan trọng. Nếu nghiệp vụ muốn tính tổng tiền đã capture, phép tính phải dựa trên payment.amount và quy tắc partial capture/refund. Trong lab này, payment chỉ là điều kiện xác nhận đơn hàng có thanh toán thành công.

## 3. Sơ đồ quan hệ dữ liệu

~~~text
orders
  id (PK)
  tenant_id
  customer_id
  status
  created_at
  total
    | 1
    +--------------------< order_items
    |                       id (PK)
    |                       order_id (FK)
    |                       sku
    |                       qty
    |                       unit_price
    |
    +--------------------< payments
                            id (PK)
                            order_id (FK)
                            status
                            amount
~~~

Một order có thể có nhiều order_items và nhiều payments. Nếu JOIN cả hai quan hệ trước khi aggregate, một order có thể xuất hiện nhiều lần trong tập kết quả trung gian.

## 4. Chuẩn bị môi trường

Dùng một database thử nghiệm hoặc schema riêng, không chạy phần tạo/xóa dữ liệu trong schema production. Các câu lệnh sau dành cho PostgreSQL 12 trở lên.

~~~sql
CREATE SCHEMA IF NOT EXISTS declarative_diagnostic_lab;
SET search_path TO declarative_diagnostic_lab;

CREATE TABLE orders (
    id          bigint PRIMARY KEY,
    tenant_id   bigint NOT NULL,
    customer_id bigint NOT NULL,
    status      text NOT NULL
                CHECK (status IN ('PAID', 'PENDING', 'CANCELLED')),
    created_at  timestamptz NOT NULL,
    total       numeric(12, 2) NOT NULL CHECK (total >= 0)
);

CREATE TABLE order_items (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id   bigint NOT NULL REFERENCES orders(id),
    sku        text NOT NULL,
    qty        integer NOT NULL CHECK (qty > 0),
    unit_price numeric(12, 2) NOT NULL CHECK (unit_price >= 0)
);

CREATE TABLE payments (
    id      bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id bigint NOT NULL REFERENCES orders(id),
    status  text NOT NULL CHECK (status IN ('CAPTURED', 'FAILED')),
    amount  numeric(12, 2) NOT NULL CHECK (amount >= 0)
);
~~~

Nếu chạy lại lab trong schema riêng, chỉ xóa các bảng do lab tạo trước khi chạy lại phần setup. Không dùng lệnh DROP trên schema có dữ liệu của ứng dụng khác.

## 5. Tạo fixture nhỏ có expected result

Bắt đầu với năm đơn hàng có thể tính kết quả bằng tay.

~~~sql
INSERT INTO orders
    (id, tenant_id, customer_id, status, created_at, total)
VALUES
    (101, 7, 10, 'PAID',    TIMESTAMPTZ '2026-12-01 03:00:00+00', 100.00),
    (102, 7, 10, 'PAID',    TIMESTAMPTZ '2026-12-01 04:00:00+00',  80.00),
    (103, 7, 20, 'PAID',    TIMESTAMPTZ '2026-12-01 05:00:00+00',  50.00),
    (104, 7, 20, 'PAID',    TIMESTAMPTZ '2026-12-01 18:00:00+00', 200.00),
    (105, 7, 30, 'PENDING', TIMESTAMPTZ '2026-12-01 06:00:00+00',  70.00);

INSERT INTO order_items (order_id, sku, qty, unit_price)
VALUES
    (101, 'SKU-A', 1, 60.00),
    (101, 'SKU-A', 1, 40.00),
    (101, 'SKU-B', 1, 10.00),
    (102, 'SKU-A', 1, 80.00),
    (103, 'SKU-A', 1, 50.00),
    (104, 'SKU-A', 1, 200.00),
    (105, 'SKU-A', 1, 70.00);

INSERT INTO payments (order_id, status, amount)
VALUES
    (101, 'CAPTURED', 60.00),
    (101, 'CAPTURED', 40.00),
    (101, 'FAILED',    0.00),
    (102, 'CAPTURED', 80.00),
    (103, 'CAPTURED', 50.00),
    (104, 'CAPTURED', 200.00),
    (105, 'CAPTURED', 70.00);
~~~

Thời điểm 03:00 UTC ngày 01-12 tương ứng 10:00 cùng ngày ở Việt Nam. Order 104 ở 18:00 UTC tương ứng 01:00 ngày 02-12 tại Việt Nam. Order 105 có payment thành công nhưng status đơn hàng vẫn là PENDING.

Theo hợp đồng nghiệp vụ, tập order hợp lệ là 101, 102 và 103. Kết quả đúng:

| customer_id | order_count | revenue |
| ---: | ---: | ---: |
| 10 | 2 | 180.00 |
| 20 | 1 | 50.00 |

Tổng toàn báo cáo là 3 đơn hàng và 230.00. Order 104 nằm ngoài ngày địa phương; order 105 không có status PAID.

## 6. Tạo dữ liệu lớn để quan sát kế hoạch

Fixture nhỏ giúp xác nhận tính đúng. Nó không đủ để kết luận về hiệu năng vì planner có thể chọn sequential scan cho bảng nhỏ. Tạo thêm 200.000 đơn hàng ở các ngày tháng 11 để tăng kích thước dữ liệu, trong khi vẫn giữ năm order tháng 12 làm fixture kiểm tra.

~~~sql
INSERT INTO orders
    (id, tenant_id, customer_id, status, created_at, total)
SELECT
    g,
    1 + (g % 20),
    100 + (g % 5000),
    CASE WHEN g % 4 = 0 THEN 'PENDING' ELSE 'PAID' END,
    TIMESTAMPTZ '2026-11-01 00:00:00+00'
        + (g % 29) * INTERVAL '1 day'
        + (g % 24) * INTERVAL '1 hour',
    ((g % 100000) / 100.0)::numeric(12, 2)
FROM generate_series(1000, 200999) AS series(g);

INSERT INTO order_items (order_id, sku, qty, unit_price)
SELECT
    o.id,
    CASE WHEN n <= 2 THEN 'SKU-A' ELSE 'SKU-B' END,
    1,
    (o.total / 3)::numeric(12, 2)
FROM orders AS o
CROSS JOIN generate_series(1, 3) AS item_number(n)
WHERE o.id >= 1000;

INSERT INTO payments (order_id, status, amount)
SELECT
    o.id,
    'CAPTURED',
    CASE
        WHEN o.id % 11 = 0 AND payment_count.n = 1
            THEN round(o.total / 2, 2)
        WHEN o.id % 11 = 0
            THEN o.total - round(o.total / 2, 2)
        ELSE o.total
    END
FROM orders AS o
CROSS JOIN LATERAL generate_series(
    1,
    CASE WHEN o.id % 11 = 0 THEN 2 ELSE 1 END
) AS payment_count(n)
WHERE o.id >= 1000;
~~~

Dữ liệu lớn nằm từ ngày 01 đến hết ngày 29-11 UTC. Giới hạn này bảo đảm không có row bulk nào rơi vào ngày 01-12 theo giờ Việt Nam khi đổi timezone. Fixture ngày mục tiêu vì vậy tách biệt và có thể chạy lặp với cùng ID, cùng phân phối dữ liệu.

## 7. Tạo index và cập nhật statistics

~~~sql
CREATE INDEX orders_tenant_status_created_idx
    ON orders (tenant_id, status, created_at);

CREATE INDEX order_items_sku_order_idx
    ON order_items (sku, order_id);

CREATE INDEX payments_order_status_idx
    ON payments (order_id, status);

ANALYZE orders;
ANALYZE order_items;
ANALYZE payments;
~~~

Index orders có thứ tự tenant, status, created_at để hỗ trợ lọc bằng equality trên hai cột đầu và range trên cột ngày. Index order_items hỗ trợ tìm order có SKU-A; index payments hỗ trợ tìm payment theo order và status.

Index không bảo đảm planner luôn chọn index scan. Quyết định phụ thuộc statistics, selectivity, kích thước bảng, chi phí I/O và cấu hình. Hãy đọc plan thực tế thay vì suy luận chỉ từ việc index đã tồn tại.

## 8. Đặc tả ban đầu: chậm và có kết quả sai

~~~sql
SELECT
    o.customer_id,
    COUNT(*) AS joined_rows,
    SUM(o.total) AS revenue
FROM orders AS o
JOIN order_items AS i
    ON i.order_id = o.id
JOIN payments AS p
    ON p.order_id = o.id
WHERE o.tenant_id = 7
  AND lower(o.status) = 'paid'
  AND date_trunc(
        'day',
        o.created_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
      ) = TIMESTAMP '2026-12-01 00:00:00'
  AND i.sku = 'SKU-A'
  AND p.status = 'CAPTURED'
GROUP BY o.customer_id
ORDER BY o.customer_id;
~~~

Query có hai vấn đề độc lập:

1. Hàm lower và date_trunc được áp dụng lên cột lọc. Index thông thường trên status và created_at không trực tiếp lập chỉ mục cho biểu thức đó.
2. JOIN order_items và payments cùng lúc. Một order có hai dòng SKU-A và hai payment CAPTURED sẽ tạo bốn dòng trung gian. SUM(o.total) cộng tổng đơn hàng bốn lần.

Đừng vội sửa cả hai vấn đề trong một bước. Ta sẽ thay đổi từng yếu tố và thu evidence sau mỗi lần.

## 9. Dự đoán kết quả sai trước khi chạy

Với order 101:
- Có 2 dòng order_items khớp SKU-A.
- Có 2 payment khớp CAPTURED.
- JOIN tạo 2 × 2 = 4 dòng.
- total 100.00 bị cộng bốn lần thành 400.00.

Với order 102:
- Có 1 dòng SKU-A và 1 payment CAPTURED.
- JOIN tạo 1 dòng, total 80.00 được cộng một lần.

Với order 103:
- Có 1 dòng SKU-A và 1 payment CAPTURED.
- JOIN tạo 1 dòng, total 50.00 được cộng một lần.

Do đó query ban đầu trả về:

| customer_id | joined_rows | revenue |
| ---: | ---: | ---: |
| 10 | 5 | 480.00 |
| 20 | 1 | 50.00 |

Tổng sai là 530.00 thay vì 230.00. Phần sai lệch 300.00 đến từ order 101 bị tính thừa ba lần.

## 10. Thu execution plan của query ban đầu

~~~sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT
    o.customer_id,
    COUNT(*) AS joined_rows,
    SUM(o.total) AS revenue
FROM orders AS o
JOIN order_items AS i ON i.order_id = o.id
JOIN payments AS p ON p.order_id = o.id
WHERE o.tenant_id = 7
  AND lower(o.status) = 'paid'
  AND date_trunc(
        'day',
        o.created_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
      ) = TIMESTAMP '2026-12-01 00:00:00'
  AND i.sku = 'SKU-A'
  AND p.status = 'CAPTURED'
GROUP BY o.customer_id
ORDER BY o.customer_id;
~~~

EXPLAIN ANALYZE thực thi câu SELECT và ghi số liệu thực tế. Chạy trong môi trường lab, không dùng nó tùy tiện với statement có side effect hoặc workload nặng trên production.

Ghi lại:
- Plan node và join strategy.
- Estimated rows và actual rows.
- Loops ở từng node.
- Rows Removed by Filter.
- Shared hit/read buffers.
- Temp read/written nếu có.
- Actual time và planning time.

Plan có thể khác giữa phiên bản PostgreSQL hoặc môi trường. Điều cần học là cách đọc evidence, không phải ghi nhớ một plan node cố định.

## 11. Đọc estimated rows và actual rows

Estimated rows là số dòng planner dự đoán; actual rows là số dòng node thực sự xử lý trong lần chạy EXPLAIN ANALYZE.

Nếu chênh lệch lớn:
- Statistics có thể cũ.
- Dữ liệu có skew.
- Hai cột có tương quan mà statistics hiện tại không mô tả đủ.
- Predicate có biểu thức hoặc cast làm planner khó ước lượng.
- Parameter hoặc phân phối dữ liệu khác giả định.

Sai số cardinality có thể khiến planner chọn join order hoặc join method không phù hợp. Sau khi thay đổi dữ liệu, chạy ANALYZE và kiểm tra lại trước khi kết luận.

## 12. Đọc loops và số dòng thực tế

Một node có actual rows nhỏ nhưng loops rất lớn vẫn có thể tốn nhiều công việc. Với nested loop, inner node có thể được gọi lặp lại cho từng row từ outer node.

Khi đọc plan:
- Xem actual rows cùng loops, không chỉ một con số.
- Kiểm tra node nào tạo nhiều dòng hơn dự kiến.
- Tìm điểm fan-out sau join.
- So sánh số dòng trước và sau filter.
- Tìm Rows Removed by Join Filter hoặc Rows Removed by Filter.

Một node scan có nhiều dòng không nhất thiết là lỗi nếu query cần đọc phần lớn bảng. Cần đối chiếu với workload và selectivity.

## 13. Đọc buffers và thời gian

BUFFERS cho biết mức truy cập block:
- shared hit: block đã có trong shared buffers.
- shared read: block được đọc vào shared buffers.
- temp read/written: thao tác dùng temporary files, thường liên quan sort/hash spill.

Actual time là số liệu của lần chạy đó, chịu ảnh hưởng cache, tải hệ thống, I/O và concurrency. Không so hai query bằng một lần chạy duy nhất nếu chênh lệch nhỏ.

Cost trong EXPLAIN là đơn vị ước lượng nội bộ của planner, không phải mili giây. Không kết luận query nhanh hơn chỉ vì cost nhỏ hơn mà bỏ qua actual time và buffers.

## 14. Kiểm tra cardinality sau từng JOIN

Chạy truy vấn chẩn đoán theo từng order:

~~~sql
SELECT
    o.id,
    COUNT(*) AS joined_rows,
    COUNT(DISTINCT i.id) AS matching_item_rows,
    COUNT(DISTINCT p.id) AS captured_payment_rows
FROM orders AS o
JOIN order_items AS i ON i.order_id = o.id
JOIN payments AS p ON p.order_id = o.id
WHERE o.tenant_id = 7
  AND o.status = 'PAID'
  AND o.created_at >= TIMESTAMPTZ '2026-11-30 17:00:00+00'
  AND o.created_at <  TIMESTAMPTZ '2026-12-01 17:00:00+00'
  AND i.sku = 'SKU-A'
  AND p.status = 'CAPTURED'
GROUP BY o.id
ORDER BY o.id;
~~~

Kết quả trên fixture:

| order_id | joined_rows | matching_item_rows | captured_payment_rows |
| ---: | ---: | ---: | ---: |
| 101 | 4 | 2 | 2 |
| 102 | 1 | 1 | 1 |
| 103 | 1 | 1 | 1 |

Công thức fan-out trong trường hợp này là số item khớp nhân với số payment khớp. COUNT(DISTINCT) ở truy vấn chẩn đoán chỉ dùng để quan sát cardinality; không biến SUM ở query gốc thành đúng.

## 15. Thay đổi thứ nhất: làm predicate có thể tận dụng index

Mốc ngày 01-12-2026 tại Asia/Ho_Chi_Minh tương ứng:
- Bắt đầu: 2026-11-30 17:00:00 UTC.
- Kết thúc chưa bao gồm: 2026-12-01 17:00:00 UTC.

Thay lower(status) bằng equality trên giá trị đã chuẩn hóa và thay date_trunc bằng khoảng nửa mở:

~~~sql
o.status = 'PAID'
AND o.created_at >= TIMESTAMPTZ '2026-11-30 17:00:00+00'
AND o.created_at <  TIMESTAMPTZ '2026-12-01 17:00:00+00'
~~~

Khoảng nửa mở tránh lỗi ở thời điểm cuối ngày và cho phép dùng index trên created_at. Không dùng BETWEEN với hai mốc cùng ngày nếu upper bound không bao phủ chính xác mọi độ chính xác timestamp.

Cách viết này giả định created_at lưu timestamptz và mốc ngày nghiệp vụ được xác định theo Asia/Ho_Chi_Minh. Nếu timezone nghiệp vụ thay đổi, hãy tạo hai boundary từ timezone được truyền vào, không hard-code UTC theo cảm tính.

## 16. Query trung gian: cải thiện predicate nhưng giữ JOIN

~~~sql
SELECT
    o.customer_id,
    COUNT(*) AS joined_rows,
    SUM(o.total) AS revenue
FROM orders AS o
JOIN order_items AS i ON i.order_id = o.id
JOIN payments AS p ON p.order_id = o.id
WHERE o.tenant_id = 7
  AND o.status = 'PAID'
  AND o.created_at >= TIMESTAMPTZ '2026-11-30 17:00:00+00'
  AND o.created_at <  TIMESTAMPTZ '2026-12-01 17:00:00+00'
  AND i.sku = 'SKU-A'
  AND p.status = 'CAPTURED'
GROUP BY o.customer_id
ORDER BY o.customer_id;
~~~

Chạy EXPLAIN ANALYZE và so với query ban đầu. Với fixture và index đã tạo, planner có cơ hội dùng index orders_tenant_status_created_idx để tìm phạm vi hẹp hơn.

Kết quả nghiệp vụ vẫn sai: customer 10 vẫn có revenue 480.00. Đây là điểm quan trọng của lab: tối ưu predicate giải quyết một vấn đề hiệu năng, nhưng không sửa semantics của JOIN.

## 17. Thay đổi thứ hai: diễn đạt ý định bằng EXISTS

Hợp đồng nói rằng order phải có ít nhất một item SKU-A và ít nhất một payment CAPTURED. Ta không cần ghép các row con vào output; chỉ cần kiểm tra sự tồn tại.

~~~sql
SELECT
    o.customer_id,
    COUNT(*) AS order_count,
    SUM(o.total) AS revenue
FROM orders AS o
WHERE o.tenant_id = 7
  AND o.status = 'PAID'
  AND o.created_at >= TIMESTAMPTZ '2026-11-30 17:00:00+00'
  AND o.created_at <  TIMESTAMPTZ '2026-12-01 17:00:00+00'
  AND EXISTS (
      SELECT 1
      FROM order_items AS i
      WHERE i.order_id = o.id
        AND i.sku = 'SKU-A'
  )
  AND EXISTS (
      SELECT 1
      FROM payments AS p
      WHERE p.order_id = o.id
        AND p.status = 'CAPTURED'
  )
GROUP BY o.customer_id
ORDER BY o.customer_id;
~~~

EXISTS biểu đạt semi-join semantics: order được giữ nếu có ít nhất một row phù hợp. Nhiều item hoặc payment phù hợp không làm order xuất hiện nhiều lần trong tập orders.

Kết quả mong đợi:

| customer_id | order_count | revenue |
| ---: | ---: | ---: |
| 10 | 2 | 180.00 |
| 20 | 1 | 50.00 |

## 18. Thu plan sau khi sửa semantics

~~~sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT
    o.customer_id,
    COUNT(*) AS order_count,
    SUM(o.total) AS revenue
FROM orders AS o
WHERE o.tenant_id = 7
  AND o.status = 'PAID'
  AND o.created_at >= TIMESTAMPTZ '2026-11-30 17:00:00+00'
  AND o.created_at <  TIMESTAMPTZ '2026-12-01 17:00:00+00'
  AND EXISTS (
      SELECT 1
      FROM order_items AS i
      WHERE i.order_id = o.id
        AND i.sku = 'SKU-A'
  )
  AND EXISTS (
      SELECT 1
      FROM payments AS p
      WHERE p.order_id = o.id
        AND p.status = 'CAPTURED'
  )
GROUP BY o.customer_id
ORDER BY o.customer_id;
~~~

Planner có thể biểu diễn EXISTS thành Nested Loop Semi Join, Hash Semi Join, SubPlan hoặc dạng tương đương. Tên node phụ thuộc phiên bản và chi phí. Điều cần xác nhận là semantics chỉ giữ một order một lần.

So sánh:
- Số order sau filter chính.
- Số row từ mỗi nhánh tồn tại.
- Actual rows và loops.
- Buffers đọc.
- Tổng thời gian.
- Output so với expected result.

## 19. Kiểm tra danh sách order trước khi aggregate

Một cách tạo oracle dễ đọc là lấy danh sách order hợp lệ trước:

~~~sql
SELECT
    o.id,
    o.customer_id,
    o.total
FROM orders AS o
WHERE o.tenant_id = 7
  AND o.status = 'PAID'
  AND o.created_at >= TIMESTAMPTZ '2026-11-30 17:00:00+00'
  AND o.created_at <  TIMESTAMPTZ '2026-12-01 17:00:00+00'
  AND EXISTS (
      SELECT 1 FROM order_items AS i
      WHERE i.order_id = o.id AND i.sku = 'SKU-A'
  )
  AND EXISTS (
      SELECT 1 FROM payments AS p
      WHERE p.order_id = o.id AND p.status = 'CAPTURED'
  )
ORDER BY o.id;
~~~

Expected order IDs: 101, 102, 103. Tổng total theo từng order là 100.00, 80.00 và 50.00.

Từ danh sách này, có thể tự cộng theo customer để kiểm tra query aggregate. Cách kiểm tra độc lập này dễ phát hiện lỗi fan-out hơn việc chỉ nhìn một con số tổng cuối.

## 20. Phân biệt sửa hiệu năng và sửa tính đúng

Tạo bảng so sánh ba lần chạy:

| Phiên bản | Predicate | Quan hệ con | Kết quả |
| --- | --- | --- | --- |
| Q0 | Hàm bọc cột | JOIN cả hai bảng | Sai, có fan-out |
| Q1 | Range predicate | JOIN cả hai bảng | Có thể nhanh hơn, vẫn sai |
| Q2 | Range predicate | EXISTS hai lần | Đúng theo contract |

Một thay đổi có thể cải thiện latency nhưng giữ nguyên bug. Ngược lại, sửa semantics bằng EXISTS có thể làm plan tốt hơn, nhưng cần đo chứ không được giả định.

Khi điều tra, ghi rõ mỗi thay đổi giải quyết giả thuyết nào và bằng chứng nào xác nhận giả thuyết đó.

## 21. Ghi lại số liệu runtime

Lập bảng và điền từ output EXPLAIN ANALYZE thực tế trên máy của bạn:

| Chỉ số | Q0 | Q1 | Q2 |
| --- | ---: | ---: | ---: |
| Planning time |  |  |  |
| Execution time |  |  |  |
| Shared hit blocks |  |  |  |
| Shared read blocks |  |  |  |
| Temp blocks written |  |  |  |
| Actual rows tại scan orders |  |  |  |
| Actual rows sau join/semi-join |  |  |  |
| Số order output trước aggregate |  |  |  |
| Revenue total | 530.00 | 530.00 | 230.00 |

Các số thời gian và buffers không có expected constant vì phụ thuộc máy, cache, phiên bản PostgreSQL và tải. Chỉ điền số liệu đo được, không sao chép số của người khác.

## 22. Thử nghiệm cold cache và warm cache

Lần chạy đầu có thể đọc nhiều block từ storage; lần tiếp theo có thể dùng shared buffers hoặc OS cache. Để so sánh công bằng:

1. Ghi riêng lần chạy đầu.
2. Chạy lại cùng query nhiều lần trong điều kiện tải tương tự.
3. Ghi median và range thay vì chỉ chọn lần nhanh nhất.
4. Không xóa cache hệ thống trên máy dùng chung.
5. Không chạy VACUUM hoặc thay đổi index giữa hai lần đo nếu mục tiêu là so query.

Không trộn số liệu cold cache của Q0 với warm cache của Q2. Nếu môi trường không cho phép kiểm soát cache, ghi rõ giới hạn của phép đo.

## 23. Kiểm tra tác động của statistics

Thử chạy ANALYZE rồi lấy lại plan. So sánh estimated rows và actual rows trước/sau.

Nếu estimate vẫn sai:
- Xem phân phối giá trị status và tenant_id.
- Xem cột có tương quan không.
- Xem data skew.
- Cân nhắc extended statistics phù hợp trong PostgreSQL.
- Kiểm tra query có cast hoặc expression khiến statistics không khớp.

Không tạo thêm index hoặc tăng statistics target theo phản xạ. Trước tiên xác định estimate sai ở node nào và nó dẫn đến quyết định plan nào.

## 24. Thử kiểm chứng bằng phép đếm từng giai đoạn

Có thể tách query thành các phép đếm để tìm nơi cardinality thay đổi:

~~~sql
WITH eligible_orders AS (
    SELECT id, customer_id, total
    FROM orders
    WHERE tenant_id = 7
      AND status = 'PAID'
      AND created_at >= TIMESTAMPTZ '2026-11-30 17:00:00+00'
      AND created_at <  TIMESTAMPTZ '2026-12-01 17:00:00+00'
),
with_sku AS (
    SELECT o.*
    FROM eligible_orders AS o
    WHERE EXISTS (
        SELECT 1 FROM order_items AS i
        WHERE i.order_id = o.id AND i.sku = 'SKU-A'
    )
),
with_capture AS (
    SELECT o.*
    FROM with_sku AS o
    WHERE EXISTS (
        SELECT 1 FROM payments AS p
        WHERE p.order_id = o.id AND p.status = 'CAPTURED'
    )
)
SELECT 'eligible_orders' AS stage, COUNT(*) AS rows FROM eligible_orders
UNION ALL
SELECT 'with_sku', COUNT(*) FROM with_sku
UNION ALL
SELECT 'with_capture', COUNT(*) FROM with_capture;
~~~

Với fixture, các stage có lần lượt 3, 3 và 3 order. CTE không bắt buộc phải materialize; planner có thể inline chúng. Ở đây CTE giúp diễn giải logic và kiểm tra cardinality, không phải lời hứa rằng mỗi stage sẽ là một bước vật lý riêng.

## 25. Đặt test assertions cho kết quả

Một test kiểm tra aggregate có thể chạy query trong CTE rồi đối chiếu:

~~~sql
WITH actual AS (
    SELECT
        o.customer_id,
        COUNT(*) AS order_count,
        SUM(o.total) AS revenue
    FROM orders AS o
    WHERE o.tenant_id = 7
      AND o.status = 'PAID'
      AND o.created_at >= TIMESTAMPTZ '2026-11-30 17:00:00+00'
      AND o.created_at <  TIMESTAMPTZ '2026-12-01 17:00:00+00'
      AND EXISTS (
          SELECT 1 FROM order_items AS i
          WHERE i.order_id = o.id AND i.sku = 'SKU-A'
      )
      AND EXISTS (
          SELECT 1 FROM payments AS p
          WHERE p.order_id = o.id AND p.status = 'CAPTURED'
      )
    GROUP BY o.customer_id
),
expected(customer_id, order_count, revenue) AS (
    VALUES
        (10::bigint, 2::bigint, 180.00::numeric),
        (20::bigint, 1::bigint,  50.00::numeric)
)
SELECT
    COALESCE(a.customer_id, e.customer_id) AS customer_id,
    a.order_count AS actual_count,
    e.order_count AS expected_count,
    a.revenue AS actual_revenue,
    e.revenue AS expected_revenue
FROM actual AS a
FULL JOIN expected AS e USING (customer_id)
WHERE a.order_count IS DISTINCT FROM e.order_count
   OR a.revenue IS DISTINCT FROM e.revenue
   OR a.customer_id IS NULL
   OR e.customer_id IS NULL;
~~~

Expected result của assertion là zero rows. Dùng IS DISTINCT FROM để so sánh có xét NULL rõ ràng. Nếu query trả về một row, đó là customer có giá trị hoặc cardinality không khớp.

## 26. Test property và edge cases

Sau fixture cố định, mở rộng test:
- Thêm một item SKU-B: revenue không đổi.
- Thêm một item SKU-A thứ hai: revenue không đổi.
- Thêm một payment FAILED: revenue không đổi.
- Thêm một payment CAPTURED thứ hai: revenue không đổi.
- Đổi status order từ PAID sang PENDING: order bị loại.
- Chuyển created_at qua đúng boundary UTC: order chuyển ngày theo timezone nghiệp vụ.
- Thêm order ở tenant khác: output tenant 7 không đổi.
- Thêm một order hợp lệ mới: revenue tăng đúng total của order đó.

Các property này phản ánh định nghĩa “mỗi order được tính một lần nếu thỏa điều kiện”. Chúng không áp dụng nếu business metric thay đổi sang tổng tiền của từng capture.

## 27. Java Stream: thu evidence ở từng stage

Nếu cùng logic được triển khai bằng Java Stream, reviewer cần kiểm tra pipeline và cardinality của từng phép biến đổi. Một cách viết dễ tạo fan-out là flatMap order sang các item khớp rồi flatMap tiếp sang payments; mỗi tổ hợp item-payment trở thành một phần tử.

Để giữ semantics “mỗi order một lần”, có thể lập hai tập order ID thỏa điều kiện rồi lọc orders:

~~~java
Set<Long> orderIdsWithSkuA = items.stream()
    .filter(item -> item.sku().equals("SKU-A"))
    .map(OrderItem::orderId)
    .collect(Collectors.toSet());

Set<Long> orderIdsWithCapture = payments.stream()
    .filter(payment -> payment.status() == PaymentStatus.CAPTURED)
    .map(Payment::orderId)
    .collect(Collectors.toSet());

Map<Long, BigDecimal> revenueByCustomer = orders.stream()
    .filter(order -> order.tenantId() == 7)
    .filter(order -> order.status() == OrderStatus.PAID)
    .filter(order -> !order.createdAt().isBefore(startInclusive))
    .filter(order -> order.createdAt().isBefore(endExclusive))
    .filter(order -> orderIdsWithSkuA.contains(order.id()))
    .filter(order -> orderIdsWithCapture.contains(order.id()))
    .collect(Collectors.groupingBy(
        Order::customerId,
        Collectors.mapping(
            Order::total,
            Collectors.reducing(BigDecimal.ZERO, BigDecimal::add)
        )
    ));
~~~

Đo số phần tử sau từng stage bằng các phép đếm riêng trên cùng fixture hoặc bằng instrumentation phù hợp. Không dựa vào side effect trong peek để tạo bằng chứng chính thức, nhất là khi pipeline có thể lazy hoặc parallel.

## 28. Logic/rule: dùng derivation trace thay cho query plan

Một rule engine có thể mô tả điều kiện đủ để order được tính:

~~~text
eligible_order(OrderId) :-
    order(OrderId, Tenant, Customer, PAID, CreatedAt, Total),
    tenant_is(Tenant, 7),
    in_local_day(CreatedAt, "2026-12-01", "Asia/Ho_Chi_Minh"),
    has_sku(OrderId, "SKU-A"),
    has_capture(OrderId).
~~~

Evidence cần có:
- Rule ID và version.
- Facts order, item và payment được dùng.
- Số fact đầu vào của từng predicate.
- Derivation cho mỗi eligible order.
- Cách engine xử lý fact trùng và negation.

Nếu rule engine dùng bag semantics hoặc giữ nhiều derivation, cần kiểm tra aggregation có đếm một order nhiều lần không. Một kết luận logic tồn tại không tự bảo đảm downstream aggregate chỉ nhận một record.

## 29. Constraint solver: witness và trạng thái giải

Nếu bài toán chuyển thành phân bổ hoặc tối ưu, evidence khác SQL:
- Model và constraint version.
- SAT/FEASIBLE/UNSAT/OPTIMAL/UNKNOWN status.
- Witness/assignment trả về.
- Objective value và bound.
- Unsat core nếu solver hỗ trợ.
- Seed, time budget và solver version.

Một witness cho thấy một nghiệm thỏa model; nó không chứng minh model biểu diễn đúng nghiệp vụ. Cần một evaluator độc lập kiểm tra các invariant quan trọng.

## 30. DSL: nối source location với plan

Với DSL, một execution evidence hữu ích cần liên kết:
- File và dòng của biểu thức.
- AST node hoặc stable expression ID.
- Typed IR.
- Logical operator.
- Physical operator.
- Runtime counters và diagnostics.

Khi optimizer rewrite, một physical operator có thể bắt nguồn từ nhiều biểu thức. Source mapping nên giữ nhiều nguồn thay vì chỉ ghi một dòng tùy ý.

## 31. Desired state: so desired, observed và action

Trong desired-state controller, không dùng EXPLAIN SQL để giải thích reconciliation. Evidence tương ứng là:
- Desired generation và spec version.
- Observed resource version và timestamp.
- Diff giữa desired và observed.
- Action plan được tạo.
- Kết quả apply.
- Observation sau apply.
- Condition và lỗi/retry.

Một action được chấp nhận chưa đồng nghĩa trạng thái đã hội tụ. Cần observation tiếp theo xác nhận điều kiện Ready.

## 32. Execution manifest để tái hiện

Ghi lại bối cảnh chạy cùng với kết quả:

~~~yaml
execution_id: lab-run-001
specification:
  id: paid-order-revenue
  version: 1
  query_variant: Q2
  source_hash: sha256:record-the-real-hash
data:
  fixture_version: 1
  generated_orders: 200000
  target_local_date: 2026-12-01
  timezone: Asia/Ho_Chi_Minh
database:
  engine: PostgreSQL
  version: record-the-installed-version
  schema: declarative_diagnostic_lab
  statistics_refreshed: true
indexes:
  - orders_tenant_status_created_idx
  - order_items_sku_order_idx
  - payments_order_status_idx
evidence:
  explain_analyze_file: record-the-plan-file
  result_checksum: record-the-result-checksum
~~~

Các giá trị dạng record-the... là chỗ người học điền từ môi trường thật. Không ghi credential, password hoặc secret vào manifest. Nếu dùng dữ liệu snapshot riêng, ghi ID và quyền truy cập của snapshot thay vì sao chép dữ liệu nhạy cảm vào file evidence.

## 33. Checklist khi so sánh hai lần chạy

Hai lần chạy chỉ so sánh được khi các yếu tố quan trọng tương đương:
- Cùng input snapshot hoặc cùng fixture generator/version.
- Cùng semantics và specification version.
- Cùng timezone, locale và collation.
- Cùng index và schema.
- Statistics được ghi nhận.
- Engine và connector version được ghi.
- Cache state và concurrency được ghi.
- Cùng tham số query.
- Cùng tiêu chí so sánh output.

Nếu một yếu tố khác, ghi nó thành biến độc lập trong thí nghiệm. Không kết luận optimizer regression khi đồng thời thay schema, data distribution và database version.

## 34. Đọc plan như bằng chứng, không như phán quyết

Plan là bằng chứng về cách engine dự kiến hoặc đã thực thi query. Nó không chứng minh query đúng về nghiệp vụ.

Một plan nhanh vẫn có thể trả doanh thu sai. Một plan có sequential scan không nhất thiết xấu nếu query cần đọc phần lớn bảng. Một nested loop không nhất thiết chậm nếu outer relation nhỏ và inner lookup có index.

Kết luận cần ghép:
1. Contract và expected result.
2. Dữ liệu và cardinality.
3. Logical/physical plan.
4. Runtime metrics.
5. Test assertions.
6. Replay manifest.

## 35. Bài tập mở rộng

Hoàn thành các thử nghiệm sau và lưu output:

**A. Bỏ index trên orders**

Tạo một bản benchmark trong schema/database lab riêng khi không có orders_tenant_status_created_idx. So sánh Q1 và Q2. Ghi node scan, buffers và actual time. Khôi phục index sau thử nghiệm.

**B. Đổi ngày truy vấn**

Chạy cho ngày tháng 11 có dữ liệu bulk. So sánh số row được chọn và plan. Quan sát khi selectivity tăng, planner có thể chọn scan khác.

**C. Thay EXISTS bằng DISTINCT**

Viết một biến thể JOIN rồi aggregate theo order ID trước khi aggregate theo customer. So sánh semantics và chi phí với EXISTS. Xác định trường hợp nào cần dữ liệu chi tiết từ item/payment thay vì chỉ kiểm tra sự tồn tại.

**D. Kiểm tra nhiều currency**

Thêm currency vào orders. Chứng minh rằng không thể cộng amount của USD và EUR thành một revenue tổng nếu chưa có quy tắc quy đổi và tỷ giá tại thời điểm giao dịch.

**E. Thêm partial refund**

Định nghĩa lại metric thành net captured amount trừ refund. Viết contract mới, fixture mới và expected result mới. Không sửa query cũ mà không thay acceptance criteria.

## 36. Phiếu ghi kết quả thực hành

Nộp một báo cáo ngắn gồm:

| Mục | Evidence cần ghi |
| --- | --- |
| Contract | Định nghĩa chính xác một order được tính |
| Baseline | Output Q0 và execution plan |
| Cardinality | Số item/payment match trên từng order |
| Giả thuyết hiệu năng | Predicate hoặc operator gây công việc lớn |
| Q1 | Plan và output sau khi sửa predicate |
| Q2 | Plan và output sau khi thay JOIN bằng EXISTS |
| Correctness | Expected vs actual và assertion result |
| Performance | Actual time, buffers, rows, loops |
| Replay | Manifest và fixture version |
| Kết luận | Nguyên nhân, sửa đổi và giới hạn còn lại |

Mỗi kết luận phải trỏ tới một bằng chứng cụ thể: dòng plan, output query, test assertion hoặc manifest field.

## 37. Tiêu chí hoàn thành

Bài lab đạt khi:
- Tạo được fixture và xác nhận expected result bằng tay.
- Giải thích được vì sao order 101 bị nhân bốn lần.
- Phân biệt được predicate chậm với JOIN làm sai tổng.
- Thu được EXPLAIN ANALYZE cho Q0, Q1 và Q2.
- Không tuyên bố một plan node cố định sẽ xuất hiện trên mọi máy.
- Q1 được nhận diện là có thể nhanh hơn nhưng vẫn sai.
- Q2 trả đúng 2 nhóm: customer 10 có 2 order và 180.00; customer 20 có 1 order và 50.00.
- Assertion trả về zero rows.
- Execution manifest có đủ version và bối cảnh cần thiết để tái hiện.
- Báo cáo chỉ rõ các giả định nghiệp vụ và giới hạn phép đo.

## 38. Những lỗi thường gặp khi điều tra

- Chỉ nhìn tổng cuối mà không kiểm tra row trung gian.
- Dùng DISTINCT để che duplicate mà chưa xác định quan hệ nào tạo fan-out.
- Thấy index tồn tại rồi kết luận planner phải dùng nó.
- So sánh một lần chạy cold cache với một lần warm cache.
- Đọc cost như đơn vị thời gian.
- Chỉ nhìn estimated rows mà bỏ qua actual rows và loops.
- Sửa performance rồi quên kiểm tra expected result.
- Dùng EXPLAIN ANALYZE với statement có side effect mà không đánh giá tác động.
- Ghi kết quả nhưng không lưu snapshot, query version hoặc timezone.
- Coi output giống nhau về số dòng là đủ, dù giá trị và key khác nhau.

## Kết luận

Điều tra một đặc tả chậm hoặc sai cần phối hợp ba lớp bằng chứng. Dữ liệu và expected result xác định semantics; logical/physical plan cho thấy engine biến đặc tả thành công việc gì; runtime metrics cho thấy công việc thực tế tiêu tốn tài nguyên ra sao. Trong lab này, range predicate giải quyết đường lọc khó dùng index, còn EXISTS giải quyết fan-out do JOIN hai quan hệ one-to-many. Hai thay đổi giải quyết hai giả thuyết khác nhau và phải được kiểm tra riêng.

Cách làm này áp dụng rộng hơn SQL. Java Stream cần quan sát cardinality từng stage và tính thuần; rule engine cần derivation trace; solver cần witness cùng trạng thái giải; DSL cần source mapping tới operator; desired-state controller cần desired/observed diff và action history. Khi expected result, evidence chạy và execution manifest được lưu cùng nhau, một kết luận kỹ thuật có thể được kiểm tra và tái hiện thay vì chỉ dựa vào cảm giác rằng query đã nhanh hơn.
