---
chapters:
  - "SQL đối soát nghiệp vụ"
---

# Đối soát giao dịch ngày 30/06 của cửa hàng Minh An

Tiền giả lập bằng VND nguyên, không phí. Mỗi order_id là một đơn, attempt_id là một lần thử, refund_id là một khoản hoàn thật. Một sự kiện có thể được gửi lại nguyên mã. Bảng kê đối tác có tối đa một dòng cho mỗi đơn. Các trường trong mẫu đều có giá trị.

Một event_id chỉ được gắn với một bộ gồm refund_id, order_id, amount và occurred_at. Giờ nhận received_at có thể khác khi gửi lại. Nhiều sự kiện có thể cùng báo một khoản hoàn, nhưng một refund_id chỉ thuộc một đơn và một số tiền. Kiểm tra trong phạm vi dữ liệu đã nhận của từng lần chốt. Nếu phát hiện xung đột, báo toàn bộ đơn liên quan và dừng phát hành bảng đối soát cho tới khi xác minh.

## Đề bài

Chốt các giao dịch phát sinh trước 00:00 ngày 01/07/2026 theo giờ Việt Nam. Lần chốt đầu chỉ tính dữ liệu đã nhận trước mốc này. Lần đối soát bổ sung nhận thêm dữ liệu trước 08:00 cùng ngày, giữ nguyên kỳ nghiệp vụ. Mọi lần thử đều diễn ra trước giờ chốt, chỉ PAID được tính tiền. Các khoản hoàn đều thành công.

Dùng các CTE sau với truy vấn chỉ đọc. Đếm số dòng sau từng phép nối. Tìm mã lặp bằng GROUP BY và HAVING. Đối chiếu cả đơn chưa có giao dịch và mã chỉ có ở đối tác. Chênh lệch bằng ròng nội bộ trừ ròng đối tác.

```sql
WITH orders(order_id, amount) AS (
  VALUES ('D1',900000),('D2',500000),('D3',300000),('D4',200000)
), attempts(attempt_id,order_id,state,amount) AS (
  VALUES ('A1','D1','FAILED',900000),('A2','D1','PAID',900000),
         ('A3','D2','PAID',500000),('A4','D4','PAID',200000)
), refund_events(event_id,refund_id,order_id,amount,occurred_at,received_at) AS (
  VALUES ('E1','R1','D1',100000,'2026-06-30 10:00','2026-06-30 10:01'),
         ('E1','R1','D1',100000,'2026-06-30 10:00','2026-06-30 10:02'),
         ('E2','R2','D1',100000,'2026-06-30 11:00','2026-06-30 11:01'),
         ('E3','R3','D2',50000,'2026-06-30 23:58','2026-07-01 07:00')
), statement(order_id,net) AS (
  VALUES ('D1',700000),('D2',440000),('D9',80000)
)
```

## Thử các biến thể độc lập

Mỗi lần chỉ thay bản E1 nhận lúc 10:02 trong dữ liệu gốc. Ghi mã đơn cần tra soát và cho biết có thể chốt kỳ hay chưa.

| Ca | Thay đổi |
|---|---|
| X1 | Đổi số tiền thành 120.000. |
| X2 | Giữ số tiền 100.000, đổi đơn thành D2. |
| X3 | Đổi mã sự kiện thành E4 và đơn thành D2, vẫn giữ R1. |
| X4 | Chỉ đổi thời điểm phát sinh thành 10:01 ngày 30/06. |
| X5 | Chỉ đổi mã sự kiện thành E4, vẫn giữ toàn bộ dữ kiện của R1. |

## Tự đối chiếu

Nối tiếp đoạn dưới vào khối WITH bên trên. Đổi giờ nhận 08:00 thành 00:00 để chạy lần đầu. Truy vấn kiểm tra xung đột trước khi trả kết quả. Nếu có xung đột, chỉ trả danh sách đơn phải xác minh với lý do REFUND_CONFLICT và để trống các cột số.

```sql
, in_scope AS (
  SELECT * FROM refund_events
  WHERE occurred_at < '2026-07-01 00:00' AND received_at < '2026-07-01 08:00'
), bad_events AS (
  SELECT event_id FROM in_scope GROUP BY event_id
  HAVING COUNT(DISTINCT refund_id) > 1 OR COUNT(DISTINCT order_id) > 1
      OR COUNT(DISTINCT amount) > 1 OR COUNT(DISTINCT occurred_at) > 1
), bad_refunds AS (
  SELECT refund_id FROM in_scope GROUP BY refund_id
  HAVING COUNT(DISTINCT order_id) > 1 OR COUNT(DISTINCT amount) > 1
), blocked_orders AS (
  SELECT DISTINCT order_id FROM in_scope
  WHERE event_id IN (SELECT event_id FROM bad_events)
     OR refund_id IN (SELECT refund_id FROM bad_refunds)
), collected AS (
  SELECT order_id, COUNT(*) AS tries,
         SUM(CASE WHEN state='PAID' THEN amount ELSE 0 END) AS paid
  FROM attempts GROUP BY order_id
), unique_refunds AS (
  SELECT DISTINCT refund_id, order_id, amount FROM in_scope
), refunded AS (
  SELECT order_id, SUM(amount) AS returned FROM unique_refunds GROUP BY order_id
), ids AS (
  SELECT order_id FROM orders UNION SELECT order_id FROM statement
), balance AS (
  SELECT i.order_id, COALESCE(c.tries,0) AS tries, COALESCE(c.paid,0) AS paid,
         COALESCE(r.returned,0) AS returned, s.net AS external_net,
         CASE WHEN o.order_id IS NULL THEN 'EXTERNAL_ONLY'
              WHEN c.order_id IS NULL THEN 'NO_ATTEMPT'
              WHEN s.order_id IS NULL THEN 'MISSING_STATEMENT'
              WHEN c.paid-COALESCE(r.returned,0) <> s.net THEN 'MISMATCH'
              ELSE 'MATCH' END AS reason
  FROM ids i LEFT JOIN orders o ON i.order_id=o.order_id
  LEFT JOIN collected c ON i.order_id=c.order_id
  LEFT JOIN refunded r ON i.order_id=r.order_id
  LEFT JOIN statement s ON i.order_id=s.order_id
)
SELECT order_id, tries, paid, returned, paid-returned AS internal_net, external_net,
       paid-returned-COALESCE(external_net,0) AS delta, reason
FROM balance WHERE NOT EXISTS (SELECT 1 FROM blocked_orders)
UNION ALL
SELECT order_id, NULL, NULL, NULL, NULL, NULL, NULL, 'REFUND_CONFLICT'
FROM blocked_orders
ORDER BY order_id
```

- D1 có 2 lần thử và 3 thông báo. Nối thẳng hai bảng theo đơn tạo 6 dòng. SUM(DISTINCT amount) trên tiền hoàn chỉ cho 100.000 dù có hai khoản thật bằng nhau. Ròng đúng là 700.000.
- D2 lệch 60.000 ban đầu và còn 10.000 sau E3. D3 chưa có lần thử. D4 thiếu trên bảng kê, chênh +200.000. D9 chỉ ở đối tác, chênh −80.000. Tổng chênh sau bổ sung là +130.000.
- X1 và X4 chặn D1. X2 và X3 chặn cả D1 lẫn D2. Với X3, chỉ kiểm tra event_id sẽ bỏ lọt xung đột vì E4 chưa từng xuất hiện. Gửi cả hai phiên bản cho bên quản lý hoàn tiền xác minh, lưu vết quyết định rồi chạy lại cùng mốc chốt. Không chọn tùy ý bản đến sau.
- X5 vẫn tính R1 đúng một lần. Cả hai mốc cho cùng kết quả như dữ liệu gốc ở mốc tương ứng. Chỉ thay giờ nhận trong cùng cửa sổ cũng không phải xung đột.

Nộp truy vấn, bảng năm mã cho cả hai mốc, giải thích từng sai lệch và người xử lý.
