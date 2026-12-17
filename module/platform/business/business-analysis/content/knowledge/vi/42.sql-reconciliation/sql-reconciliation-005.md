# Phát hiện dòng bị nhân khi nối hai quan hệ một–nhiều

## Mục tiêu của bài học

Trong SQL đối soát nghiệp vụ, một truy vấn có thể chạy thành công nhưng trả sai tiền vì phép nối đã nhân bản các dòng. Bài học này giúp Business Analyst (BA):

- Nhận diện mức chi tiết của dữ liệu trước khi nối.
- Dùng số dòng và khóa nghiệp vụ để phát hiện hiện tượng nhân dòng.
- Phân biệt thông báo gửi lại với khoản hoàn thật.
- Tổng hợp từng nhánh về một dòng cho mỗi đơn rồi mới đối chiếu.
- Viết tiêu chí nghiệm thu để một báo cáo sai cấu trúc không được phát hành.

Trọng tâm là quan hệ giữa **đơn hàng, lần thử thanh toán và sự kiện hoàn tiền**. Đây là công việc BA cần làm khi xác nhận công thức nghiệp vụ, trao đổi với kỹ sư dữ liệu và giải thích sai lệch cho kế toán, không chỉ là sửa cú pháp SQL.

## 1. Vì sao nối đúng khóa vẫn có thể sai?

Giả sử một đơn có hai lần thử thanh toán và ba dòng thông báo hoàn tiền. Hai nhánh đều có quan hệ một–nhiều với đơn:

```text
                         ┌── 2 lần thử thanh toán
1 đơn hàng ──────────────┤
                         └── 3 thông báo hoàn tiền
```

Nếu nối cả hai nhánh theo `order_id`, mỗi lần thử khớp với cả ba thông báo. Kết quả có:

```text
2 × 3 = 6 dòng
```

Đây không phải sáu giao dịch mới. Đó là sáu **cặp khớp** do phép nối tạo ra. SQL không biết rằng người viết muốn cộng tiền thanh toán và tiền hoàn theo hai tập độc lập.

Với một đơn có `a` lần thử và `r` dòng hoàn:

- Hai phép `INNER JOIN` tạo `a × r` dòng khi cả hai nhánh đều có dữ liệu.
- Hai phép `LEFT JOIN` từ đơn tạo `MAX(a,1) × MAX(r,1)` dòng trong cấu trúc này.
- Nếu một bảng nối thêm không duy nhất theo khóa, nó có thể tiếp tục nhân kết quả.

Công thức trên dành cho trường hợp các nhánh độc lập đều nối trực tiếp theo mã đơn. Không dùng máy móc cho một chuỗi quan hệ có khóa phụ hoặc điều kiện nối khác.

### Xác định mức chi tiết trước khi viết JOIN

“Mức chi tiết” là một dòng đang đại diện cho cái gì.

| Tập dữ liệu | Một dòng đại diện cho | Khóa cần hiểu |
|---|---|---|
| `orders` | Một đơn hàng | `order_id` |
| `attempts` | Một lần thử thanh toán | `attempt_id` |
| `refund_events` | Một lần nhận thông báo hoàn | Không giả định `event_id` duy nhất trong dữ liệu nhận |
| Khoản hoàn đã chuẩn hóa | Một khoản hoàn thật | `refund_id` |
| `statement` | Một dòng kê ròng của đối tác cho một đơn | `order_id`, tối đa một dòng mỗi đơn |

Một mã sự kiện có thể được gửi lại. Hai mã sự kiện khác nhau cũng có thể cùng báo một khoản hoàn. Vì vậy, **số dòng nhận, số sự kiện và số khoản hoàn là ba con số khác nhau**.

## 2. Tình huống thực hành: cửa hàng Minh An

Đối soát các giao dịch phát sinh trước **00:00 ngày 01/07/2026, giờ Việt Nam**.

- Lần chốt đầu: chỉ dùng dữ liệu nhận trước 00:00 cùng ngày.
- Lần bổ sung: nhận thêm dữ liệu trước 08:00 cùng ngày nhưng không đổi kỳ nghiệp vụ.
- Tiền giả lập bằng VND nguyên, không phí. Mọi trường trong mẫu đều có giá trị.
- Mỗi `order_id` là một đơn, mỗi `attempt_id` là một lần thử. Mọi lần thử đều trước giờ chốt; chỉ `PAID` được tính tiền.
- Mỗi `refund_id` là một khoản hoàn thật, các khoản hoàn đều thành công.
- Một `event_id` chỉ được gắn với một bộ `refund_id, order_id, amount, occurred_at`. Giờ nhận được phép khác khi gửi lại.
- Một `refund_id` chỉ thuộc một đơn và một số tiền, dù có thể được báo bằng nhiều sự kiện.
- Nếu phát hiện xung đột trong phạm vi lần chốt, báo toàn bộ đơn liên quan và dừng phát hành **cả bảng đối soát** cho tới khi xác minh.

Các chuỗi thời gian dưới đây đều dùng cùng giờ Việt Nam và cùng định dạng ISO. Trong bài, so sánh chuỗi theo định dạng này cho đúng thứ tự thời gian. Với dữ liệu thật, cần thống nhất kiểu timestamp và múi giờ trước khi áp dụng.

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

Đây là phần khai báo CTE dùng chung. Để chạy một ví dụ, nối **một** phần truy vấn tương ứng bên dưới vào cuối khối này. Không nối nhiều câu truy vấn minh họa thành một câu SQL.

### Đề luyện tập

Chưa xem phần tự đối chiếu, hãy thực hiện bằng truy vấn chỉ đọc:

1. Đếm số dòng sau khi lấy đơn, sau khi nối lần thử, sau khi nối thông báo hoàn và sau khi nối bảng kê. Làm cho cả hai mốc nhận.
2. Với D1, liệt kê các cặp `attempt_id–event_id`. Giải thích vì sao có sáu dòng nhưng không có sáu khoản hoàn.
3. Tìm mã lặp bằng `GROUP BY` và `HAVING`. Chỉ ra đâu là gửi lại hợp lệ, đâu là hai khoản hoàn khác nhau có cùng số tiền.
4. Sửa truy vấn để mỗi nhánh còn tối đa một dòng mỗi đơn trước khi nối.
5. Xuất đủ D1, D2, D3, D4, D9 ở cả hai mốc. Chênh lệch bằng ròng nội bộ trừ ròng đối tác; nêu người cần xử lý từng ngoại lệ.
6. Thử riêng hai biến thể từ dữ liệu gốc:
   - X1: chỉ đổi số tiền của bản E1 nhận lúc 10:02 thành 120.000.
   - X5: chỉ đổi mã sự kiện của bản đó thành E4, giữ toàn bộ dữ kiện của R1.
   
   Mỗi biến thể bắt đầu lại từ dữ liệu gốc. Nêu có được phát hành bảng đối soát không.

Đầu ra cần có truy vấn, bảng đếm dòng, bảng năm mã và giải thích. Không dùng cập nhật hay xóa dữ liệu để làm cho các tổng khớp nhau.

## 3. Tự đối chiếu: chứng minh điểm nhân dòng

### 3.1. Đếm sau từng phép nối

Nối đoạn dưới vào khối CTE dữ liệu. Đây là truy vấn **chẩn đoán**, không phải truy vấn tính tiền đúng:

```sql
, in_scope AS (
  SELECT *
  FROM refund_events
  WHERE occurred_at < '2026-07-01 00:00'
    AND received_at < '2026-07-01 08:00'
), j_attempt AS (
  SELECT o.order_id, a.attempt_id
  FROM orders o
  LEFT JOIN attempts a ON a.order_id = o.order_id
), j_refund AS (
  SELECT j.order_id, j.attempt_id, r.event_id, r.refund_id
  FROM j_attempt j
  LEFT JOIN in_scope r ON r.order_id = j.order_id
), j_statement AS (
  SELECT j.order_id, j.attempt_id, j.event_id, j.refund_id, s.net
  FROM j_refund j
  LEFT JOIN statement s ON s.order_id = j.order_id
)
SELECT 1 AS step_no, 'orders' AS stage, COUNT(*) AS row_count FROM orders
UNION ALL
SELECT 2, 'join attempts', COUNT(*) FROM j_attempt
UNION ALL
SELECT 3, 'join refund_events', COUNT(*) FROM j_refund
UNION ALL
SELECT 4, 'join statement', COUNT(*) FROM j_statement
ORDER BY step_no;
```

Chạy lại với mốc nhận 00:00 cho lần đầu:

| Bước | Lần đầu, nhận trước 00:00 | Bổ sung, nhận trước 08:00 |
|---|---:|---:|
| `orders` | 4 | 4 |
| Sau nối `attempts` | 5 | 5 |
| Sau nối `in_scope` | 9 | 9 |
| Sau nối `statement` | 9 | 9 |

D3 không có lần thử vẫn chiếm một dòng do `LEFT JOIN`. Không diễn giải dòng giữ chỗ đó là một lần thử thật.

Ở cả hai mốc, D1 đóng góp sáu dòng sau phép nối hoàn. Trong lần bổ sung, E3 được thêm cho D2 nhưng tổng số dòng nối vẫn là chín: D2 trước đó có một dòng giữ chỗ không có hoàn, nay có một dòng hoàn thật. **Số dòng không tăng không chứng minh rằng dữ liệu hoặc số tiền không đổi.**

### 3.2. Nhìn vào một đơn thay vì chỉ nhìn tổng

D1 có hai lần thử và ba thông báo:

| Lần thử | Trạng thái | Thông báo khớp | Khoản hoàn |
|---|---|---|---|
| A1 | FAILED | E1, bản nhận 10:01 | R1 |
| A1 | FAILED | E1, bản nhận 10:02 | R1 |
| A1 | FAILED | E2 | R2 |
| A2 | PAID | E1, bản nhận 10:01 | R1 |
| A2 | PAID | E1, bản nhận 10:02 | R1 |
| A2 | PAID | E2 | R2 |

Nếu tính tổng ngay trên sáu dòng:

- Tiền `PAID` của A2 bị cộng ba lần: 2.700.000.
- Mỗi dòng thông báo hoàn bị lặp theo hai lần thử: tổng hoàn thành 600.000.
- Ròng sai thành 2.100.000 thay vì 700.000.

Ngay cả khi bỏ bản E1 gửi lại trước khi nối, D1 vẫn có hai lần thử nhân với hai khoản hoàn, tức bốn dòng. Khi đó tiền thu thành 1.800.000, tiền hoàn thành 400.000, ròng thành 1.400.000. **Khử thông báo trùng không thay thế việc xử lý hai quan hệ một–nhiều.**

## 4. Tìm mã lặp nhưng chưa vội xóa trùng

Dùng cùng `in_scope` như trên, rồi chọn một trong các truy vấn kiểm tra:

```sql
-- Tìm sự kiện được nhận nhiều lần.
SELECT event_id, COUNT(*) AS received_rows
FROM in_scope
GROUP BY event_id
HAVING COUNT(*) > 1;
```

Dữ liệu gốc trả E1 với hai dòng. Điều đó chỉ chứng minh mã được lặp, chưa chứng minh có lỗi.

```sql
-- Xem một khoản hoàn được thông báo bao nhiêu lần, qua mấy sự kiện.
SELECT refund_id,
       COUNT(*) AS received_rows,
       COUNT(DISTINCT event_id) AS event_count
FROM in_scope
GROUP BY refund_id
HAVING COUNT(*) > 1;
```

Dữ liệu gốc trả R1 với hai dòng và một mã sự kiện. R2 cũng có số tiền 100.000 nhưng là **khoản hoàn khác**.

### Hai lỗi sửa nhanh cần tránh

**Lỗi 1: `SUM(DISTINCT amount)`.** Hàm này loại giá trị tiền giống nhau, không loại giao dịch trùng. Với R1 và R2 đều 100.000, nó chỉ cho 100.000 trong khi tổng hoàn thật là 200.000.

**Lỗi 2: `SELECT DISTINCT` sau khi cộng sai.** Khi đã tổng hợp trên các dòng bị nhân, phép loại dòng kết quả giống nhau không khôi phục được giao dịch ban đầu. Bỏ bớt cột khóa rồi `DISTINCT` còn có thể làm hai giao dịch hợp lệ trông giống nhau.

Cũng không dùng `SUM(DISTINCT` tiền thu`)` để chống nhân dòng. Trong mẫu, D1 chỉ có một lần `PAID`, nên cách đó có thể tình cờ cho số đúng. Nó không phải quy tắc tổng hợp theo khóa lần thử.

## 5. Mẫu sửa đúng: kiểm tra, chuẩn hóa, tổng hợp, rồi nối

Thiết kế đầu ra ở mức **một dòng mỗi đơn**. Trước khi nối, mọi nhánh tham gia tính tiền phải có cùng mức chi tiết hoặc có quan hệ duy nhất đã được chứng minh:

```text
attempts
  └─ GROUP BY order_id ──────────── collected: một dòng/đơn

refund_events trong cửa sổ nhận
  ├─ kiểm tra xung đột mã
  └─ chuẩn hóa theo refund_id
       └─ GROUP BY order_id ─────── refunded: một dòng/đơn

orders UNION statement ────────── ids: một dòng/mã
                                      │
                                      └─ nối các nhánh đã tổng hợp
```

Thứ tự có ý nghĩa:

1. **Giữ đúng cửa sổ dữ liệu:** mốc phát sinh xác định kỳ, mốc nhận xác định thông tin đã biết ở lần chốt.
2. **Kiểm tra xung đột trước khi cho phép phát hành:** không coi hai số tiền khác nhau của cùng khoản hoàn là hai khoản riêng.
3. **Chuẩn hóa khoản hoàn:** sau khi dữ liệu không xung đột, một `refund_id` chỉ được tính một lần.
4. **Tổng hợp độc lập:** thu tiền theo đơn; hoàn tiền theo đơn.
5. **Nối một–một:** lấy đủ mã cần đối soát rồi nối các tổng.
6. **Giữ cờ thiếu dữ liệu:** ô bảng kê bị thiếu khác với ròng đối tác bằng 0.

### Truy vấn tham chiếu

Nối đoạn này vào khối CTE dữ liệu ở mục 2. Mốc nhận đang đặt cho lần bổ sung; thay 08:00 bằng 00:00 để chạy lần đầu.

```sql
, in_scope AS (
  SELECT *
  FROM refund_events
  WHERE occurred_at < '2026-07-01 00:00'
    AND received_at < '2026-07-01 08:00'
), bad_events AS (
  SELECT event_id
  FROM in_scope
  GROUP BY event_id
  HAVING COUNT(DISTINCT refund_id) > 1
      OR COUNT(DISTINCT order_id) > 1
      OR COUNT(DISTINCT amount) > 1
      OR COUNT(DISTINCT occurred_at) > 1
), bad_refunds AS (
  SELECT refund_id
  FROM in_scope
  GROUP BY refund_id
  HAVING COUNT(DISTINCT order_id) > 1
      OR COUNT(DISTINCT amount) > 1
), blocked_orders AS (
  SELECT DISTINCT order_id
  FROM in_scope
  WHERE event_id IN (SELECT event_id FROM bad_events)
     OR refund_id IN (SELECT refund_id FROM bad_refunds)
), collected AS (
  SELECT order_id,
         COUNT(*) AS tries,
         SUM(CASE WHEN state = 'PAID' THEN amount ELSE 0 END) AS paid
  FROM attempts
  GROUP BY order_id
), unique_refunds AS (
  SELECT DISTINCT refund_id, order_id, amount
  FROM in_scope
), refunded AS (
  SELECT order_id, SUM(amount) AS returned
  FROM unique_refunds
  GROUP BY order_id
), ids AS (
  SELECT order_id FROM orders
  UNION
  SELECT order_id FROM statement
), balance AS (
  SELECT i.order_id,
         COALESCE(c.tries, 0) AS tries,
         COALESCE(c.paid, 0) AS paid,
         COALESCE(r.returned, 0) AS returned,
         s.net AS external_net,
         CASE
           WHEN o.order_id IS NULL THEN 'EXTERNAL_ONLY'
           WHEN c.order_id IS NULL THEN 'NO_ATTEMPT'
           WHEN s.order_id IS NULL THEN 'MISSING_STATEMENT'
           WHEN c.paid - COALESCE(r.returned, 0) <> s.net THEN 'MISMATCH'
           ELSE 'MATCH'
         END AS reason
  FROM ids i
  LEFT JOIN orders o ON i.order_id = o.order_id
  LEFT JOIN collected c ON i.order_id = c.order_id
  LEFT JOIN refunded r ON i.order_id = r.order_id
  LEFT JOIN statement s ON i.order_id = s.order_id
)
SELECT order_id, tries, paid, returned,
       paid - returned AS internal_net,
       external_net,
       paid - returned - COALESCE(external_net, 0) AS delta,
       reason
FROM balance
WHERE NOT EXISTS (SELECT 1 FROM blocked_orders)

UNION ALL

SELECT order_id, NULL, NULL, NULL, NULL, NULL, NULL, 'REFUND_CONFLICT'
FROM blocked_orders
ORDER BY order_id;
```

Điểm cần đọc kỹ:

- `bad_events` kiểm tra dữ kiện cố định của mã sự kiện, không kiểm tra `received_at` vì giờ nhận khác nhau là hợp lệ khi gửi lại.
- `bad_refunds` kiểm tra khóa khoản hoàn. Chỉ kiểm tra `event_id` sẽ bỏ lọt cùng R1 bị gắn sang đơn khác bằng một mã sự kiện mới.
- `unique_refunds` không giữ `event_id`: nhiều sự kiện hợp lệ cùng báo R1 vẫn chỉ tạo một khoản hoàn.
- `COUNT(*)` trong `collected` chạy trên bảng lần thử trước khi nối nên D1 có đúng hai lần thử.
- `UNION`, không phải `UNION ALL`, tạo danh sách mã duy nhất. Nhờ lấy cả bảng kê, D9 không bị mất.
- Điều kiện `NOT EXISTS` là cổng chặn toàn bộ phần số nếu có xung đột. Chỉ xuất các đơn liên quan với lý do `REFUND_CONFLICT`, các cột số để trống.
- Các phép `COUNT(DISTINCT ...)` ở đây dựa trên giả định các trường đều có giá trị. Không bê nguyên kiểm tra này sang nguồn có NULL mà chưa bổ sung kiểm tra trường bắt buộc.

Các nguồn trong mẫu có mã giao dịch thuộc đơn nội bộ; mã chỉ ở đối tác là D9. Khi mở rộng nguồn thật, cần kiểm tra riêng giao dịch có mã đơn không tồn tại, thay vì mặc định danh sách `orders UNION statement` luôn bao phủ mọi nguồn.

### Kiểm tra lại mức chi tiết sau khi sửa

| Tập/bước | Lần đầu | Bổ sung | Ý nghĩa |
|---|---:|---:|---|
| `in_scope` | 3 | 4 | Số dòng thông báo đã nhận |
| `unique_refunds` | 2 | 3 | Số khoản hoàn thật sau chuẩn hóa |
| `collected` | 3 | 3 | D1, D2, D4 có lần thử |
| `refunded` | 1 | 2 | Số đơn có hoàn |
| `ids` | 5 | 5 | D1, D2, D3, D4, D9 |
| `ids LEFT JOIN orders` | 5 | 5 | Không tăng số dòng |
| Nối tiếp `collected` | 5 | 5 | Không tăng số dòng |
| Nối tiếp `refunded` | 5 | 5 | Không tăng số dòng |
| Nối tiếp `statement` | 5 | 5 | Không tăng số dòng |

Để tự đo, giữ các CTE của truy vấn tham chiếu và thay phần SELECT cuối bằng phép đếm sau từng bước nối tương tự mục 3. Mỗi bảng tổng hợp phải không có kết quả khi kiểm tra:

```sql
SELECT order_id, COUNT(*) AS row_count
FROM collected
GROUP BY order_id
HAVING COUNT(*) > 1;
```

Lặp lại kiểm tra cho `refunded`, `ids` và bảng kê theo đúng khóa. Chỉ nhìn tổng tiền cuối không đủ để xác nhận mức chi tiết.

## 6. Kết quả số và cách diễn giải

Đơn vị: VND. Dấu “—” ở cột đối tác nghĩa là không có dòng bảng kê, không phải dòng ròng bằng 0.

### Lần đầu: nhận trước 00:00 ngày 01/07/2026

| Mã | Lần thử | Thu PAID | Hoàn | Ròng nội bộ | Ròng đối tác | Chênh lệch | Lý do |
|---|---:|---:|---:|---:|---:|---:|---|
| D1 | 2 | 900.000 | 200.000 | 700.000 | 700.000 | 0 | MATCH |
| D2 | 1 | 500.000 | 0 | 500.000 | 440.000 | +60.000 | MISMATCH |
| D3 | 0 | 0 | 0 | 0 | — | 0 | NO_ATTEMPT |
| D4 | 1 | 200.000 | 0 | 200.000 | — | +200.000 | MISSING_STATEMENT |
| D9 | 0 | 0 | 0 | 0 | 80.000 | −80.000 | EXTERNAL_ONLY |

Tổng ròng nội bộ 1.400.000; tổng ròng đối tác 1.220.000; tổng chênh +180.000.

### Lần bổ sung: nhận trước 08:00, cùng kỳ nghiệp vụ

| Mã | Lần thử | Thu PAID | Hoàn | Ròng nội bộ | Ròng đối tác | Chênh lệch | Lý do |
|---|---:|---:|---:|---:|---:|---:|---|
| D1 | 2 | 900.000 | 200.000 | 700.000 | 700.000 | 0 | MATCH |
| D2 | 1 | 500.000 | 50.000 | 450.000 | 440.000 | +10.000 | MISMATCH |
| D3 | 0 | 0 | 0 | 0 | — | 0 | NO_ATTEMPT |
| D4 | 1 | 200.000 | 0 | 200.000 | — | +200.000 | MISSING_STATEMENT |
| D9 | 0 | 0 | 0 | 0 | 80.000 | −80.000 | EXTERNAL_ONLY |

Tổng ròng nội bộ 1.350.000; tổng ròng đối tác 1.220.000; tổng chênh +130.000.

Khoản hoàn E3 phát sinh trong kỳ nhưng đến muộn. Nó làm D2 giảm chênh 50.000 trong lần bổ sung; không làm thay đổi kỳ phát sinh. Phần chênh 10.000 còn lại chưa có dữ kiện giải thích, không được tự gán là phí vì đề đã giả định không phí.

Theo quy ước truy vấn, bảng kê bị thiếu được dùng giá trị 0 **chỉ khi tính delta**. Cờ thiếu dữ liệu vẫn phải giữ. D3 có delta bằng 0 nhưng không được đánh dấu MATCH. Một cột `reason` có thứ tự ưu tiên nên D3 nhận NO_ATTEMPT dù đồng thời không có dòng bảng kê; nếu vận hành cần đầy đủ mọi ngoại lệ, nên bổ sung các cờ độc lập.

### Người cần xử lý

| Ngoại lệ | Hành động và đầu mối phù hợp |
|---|---|
| D1 bị nhân dòng trong truy vấn nháp | Kỹ sư phụ trách truy vấn sửa cấu trúc; BA xác nhận mức chi tiết và nghiệm thu lại số tiền |
| D2 đến muộn rồi vẫn lệch 10.000 | Đội tích hợp xác minh độ trễ E3; kế toán đối soát phối hợp đầu mối đối tác tìm phần lệch còn lại |
| D3 chưa có lần thử | Vận hành đơn hàng hoặc thanh toán xác minh đơn chưa thanh toán hay thiếu ghi nhận, không suy đoán đã thu tiền |
| D4 thiếu bảng kê | Kế toán đối soát tra nguồn bảng kê cùng đầu mối đối tác; không tự ghi đối tác bằng 0 |
| D9 chỉ ở đối tác | Kế toán đối soát kiểm tra mã tham chiếu với đối tác và nguồn đơn hàng |
| Xung đột mã hoàn/sự kiện | Bên quản lý hoàn tiền xác minh các phiên bản; BA ghi lại quyết định và tiêu chí chạy lại |

BA chịu trách nhiệm làm rõ quy tắc và bằng chứng nghiệm thu; không tự chọn một phiên bản dữ liệu tài chính để ép khớp báo cáo.

## 7. Kết quả hai biến thể độc lập

### X1: cùng E1 nhưng số tiền đổi thành 120.000

E1 có hai bộ dữ kiện khác nhau; R1 cũng mang hai số tiền. Cả hai kiểm tra đều phát hiện xung đột. Kết quả chỉ trả:

| Mã đơn | Các cột số | Lý do |
|---|---|---|
| D1 | NULL | REFUND_CONFLICT |

Không phát hành bảng năm mã, kể cả các mã không bị xung đột. Gửi cả hai phiên bản cho bên quản lý hoàn tiền, lưu vết quyết định rồi chạy lại cùng mốc chốt. Không chọn tùy ý bản nhận sau và không cộng 100.000 với 120.000.

### X5: đổi E1 bản nhận 10:02 thành E4, giữ nguyên dữ kiện R1

E1 và E4 cùng báo R1 hợp lệ. Không có xung đột, R1 vẫn được tính một lần. Hai mốc cho kết quả như dữ liệu gốc ở mốc tương ứng.

Đây là lý do cần hai lớp xử lý khác nhau:

- **Kiểm tra tính nhất quán của khóa:** dữ kiện có mâu thuẫn hay không?
- **Chuẩn hóa để tính tiền:** có bao nhiêu khoản hoàn thật, không phải có bao nhiêu thông báo?

## 8. Checklist nghiệm thu của BA

Trước khi chấp nhận một truy vấn đối soát có nhiều phép nối, cần trả lời được:

- [ ] Một dòng của từng nguồn và một dòng đầu ra đại diện cho đối tượng gì?
- [ ] Khóa nào là khóa thông báo, khóa nào là khóa giao dịch thật?
- [ ] Có số dòng sau từng phép nối và có giải thích cho mỗi thay đổi không?
- [ ] Mỗi nhánh đã tổng hợp về một dòng mỗi đơn trước khi nối tính tiền chưa?
- [ ] D1 có đúng hai lần thử, hai khoản hoàn thật và ròng 700.000 ở cả hai mốc không?
- [ ] Hai khoản hoàn có cùng số tiền vẫn được cộng đủ không?
- [ ] X5 không làm thay đổi tiền và X1 chặn phát hành toàn bộ bảng không?
- [ ] D3 không mất vì INNER JOIN, D9 không mất vì chỉ lấy danh sách đơn nội bộ?
- [ ] Dữ liệu thiếu khác với giá trị 0; có đầu mối xử lý cho từng ngoại lệ?
- [ ] Lần đầu và lần bổ sung giữ nguyên mốc nghiệp vụ, chỉ đổi mốc dữ liệu nhận?

**Nguyên tắc chốt:** không sửa một tổng tiền bị nhân bằng cách loại các giá trị tiền giống nhau. Hãy chứng minh khóa và mức chi tiết, tổng hợp từng nhánh độc lập, rồi mới nối để đối soát.

