# Xác định mỗi dòng đại diện cho gì trước khi chọn khóa nối

Trong SQL đối soát nghiệp vụ, hai bảng có cùng cột `order_id` chưa chắc có thể nối trực tiếp rồi cộng tiền. Một bảng có thể ghi một đơn hàng, bảng khác ghi từng lần thanh toán, bảng khác nữa ghi từng thông báo hoàn tiền. Nếu bỏ qua sự khác nhau này, truy vấn vẫn chạy nhưng số tiền bị nhân lên.

Với BA, việc xác định **mỗi dòng đại diện cho gì** là một phần của đặc tả nghiệp vụ. Nó quyết định cách kỹ thuật tính tiền, cách kiểm thử dựng dữ liệu và cách vận hành giải thích chênh lệch. Bài này thuộc phạm vi BUSINESS_ANALYSIS: dùng dữ liệu để làm rõ yêu cầu đối soát, thay vì chỉ viết một câu SQL có kết quả trông hợp lý.

## 1. Mức hạt dữ liệu là lời cam kết về một dòng

**Mức hạt dữ liệu** (*grain*) mô tả đơn vị nghiệp vụ mà một dòng biểu diễn. Câu mô tả phải đủ cụ thể để trả lời: “Hai dòng này có thể cùng tồn tại hợp lệ không?”

Ví dụ:

- “Một dòng là một đơn hàng” khác với “một dòng là một lần thử thanh toán của đơn”.
- “Một dòng là một khoản hoàn thực sự” khác với “một dòng là một thông báo về khoản hoàn”.
- “Một dòng là ròng của một đơn trong bảng kê” khác với “một dòng là tổng tiền của cả ngày”.

Trước khi nối bảng, viết mức hạt bằng ngôn ngữ nghiệp vụ rồi mới chọn khóa. Không bắt đầu bằng việc tìm hai cột trùng tên.

### Bốn khái niệm không nên đánh đồng

| Khái niệm | Câu hỏi nó trả lời | Ví dụ |
|---|---|---|
| Mức hạt | Một dòng nói về đối tượng hoặc sự việc nào? | Một lần thử thanh toán |
| Khóa nhận diện | Dựa vào đâu biết hai dòng nói về cùng một sự việc? | `attempt_id` |
| Khóa nối | Dựa vào đâu liên hệ sự việc với đối tượng khác? | `attempts.order_id` nối với `orders.order_id` |
| Ràng buộc dữ liệu | Những tổ hợp nào không được phép cùng tồn tại? | Một `refund_id` không được thuộc hai đơn |

Một cột có thể là khóa duy nhất ở bảng này nhưng lặp hợp lệ ở bảng khác. `order_id` duy nhất trong bảng đơn hàng, nhưng có thể xuất hiện nhiều lần trong bảng lần thử. Đó không tự động là dữ liệu bẩn.

## 2. Tình huống: đối soát cửa hàng Minh An

Cửa hàng chốt nghiệp vụ phát sinh trước **00:00 ngày 01/07/2026 theo giờ Việt Nam**:

- Lần đầu chỉ dùng dữ liệu đã nhận trước 00:00 cùng ngày.
- Lần bổ sung dùng dữ liệu đã nhận trước 08:00 cùng ngày, nhưng **không mở rộng kỳ nghiệp vụ**.
- Mỗi đơn có thể có nhiều lần thử thanh toán; tất cả lần thử trong mẫu đã diễn ra trước giờ chốt. Chỉ trạng thái `PAID` được tính vào tiền thu.
- Tiền giả lập là VND nguyên, không phí. Các khoản hoàn trong mẫu đều thành công.
- Một thông báo có thể được gửi lại nguyên `event_id`, với giờ nhận khác nhau.
- Một `event_id` chỉ được gắn với một bộ `(refund_id, order_id, amount, occurred_at)`.
- Nhiều sự kiện có thể báo cùng một khoản hoàn. Một `refund_id` chỉ thuộc một đơn và một số tiền.
- Bảng kê đối tác có tối đa một dòng cho mỗi đơn trong kỳ đang xét. Mọi trường trong dữ liệu mẫu đều có giá trị.

Kiểm tra xung đột trong phạm vi dữ liệu đã nhận của từng lần chốt. Nếu phát hiện xung đột, phải báo toàn bộ đơn liên quan và dừng phát hành bảng đối soát cho tới khi xác minh, không tự chọn bản đến sau.

### Dữ liệu để thực hành

Khối `WITH` sau là đầu vào chung cho các truy vấn trong bài. Đây là dữ liệu của riêng bài SQL đối soát: D1 có hai khoản hoàn thật R1 và R2, **mỗi khoản 100.000 đồng**.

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

Các chuỗi giờ trong mẫu có cùng định dạng ISO và cùng múi giờ nên có thể so sánh theo thứ tự chuỗi trong bài thực hành. Khi đưa thành yêu cầu triển khai, cần chốt kiểu timestamp và múi giờ rõ ràng, không phụ thuộc định dạng hiển thị hoặc cấu hình phiên kết nối.

### Bài tập trước khi đọc phần tự đối chiếu

1. Viết một câu mô tả mức hạt cho từng bảng; xác định khóa nhận diện và khóa nối.
2. Với D1, dự đoán số dòng khi nối lần thử với thông báo hoàn tiền theo đơn. Giải thích vì sao lọc `PAID` chưa đủ để sửa việc nhân tiền.
3. Thiết kế kết quả một dòng cho mỗi mã đơn xuất hiện ở nội bộ **hoặc** đối tác. Dự đoán số dòng sau mỗi phép nối.
4. Tính số khoản hoàn thật và tiền ròng ở hai mốc nhận dữ liệu. Không xóa R2 chỉ vì có số tiền bằng R1.
5. Giải thích vì sao một E4 mới có thể vẫn gây xung đột nếu nó báo R1 cho một đơn khác.

Chỉ dùng truy vấn đọc. Chưa sửa hay xóa dữ liệu gốc để làm cho tổng tiền khớp.

## 3. Tự đối chiếu: lập bản đồ mức hạt trước

| Tập dữ liệu | Một dòng đại diện cho | Khóa/điều kiện nhận diện | Quan hệ theo `order_id` |
|---|---|---|---|
| `orders` | Một đơn hàng | `order_id` duy nhất | Một đơn gốc |
| `attempts` | Một lần thử thanh toán | `attempt_id` duy nhất | Nhiều lần thử cho một đơn |
| `refund_events` | Một bản ghi thông báo được nhận | Có thể lặp `event_id` do gửi lại; không có mã dòng nhận riêng trong mẫu | Nhiều thông báo cho một đơn |
| Sự kiện hoàn đã khử gửi lại | Một sự kiện nghiệp vụ | `event_id`, sau khi kiểm tra tính nhất quán của dữ kiện | Nhiều sự kiện cho một đơn |
| Khoản hoàn chuẩn hóa | Một khoản hoàn thật | `refund_id`, sau khi kiểm tra đơn và số tiền | Nhiều khoản hoàn cho một đơn |
| `statement` | Tiền ròng đối tác ghi cho một đơn trong kỳ | `order_id` duy nhất trong kỳ mẫu | Không quá một dòng cho một đơn |
| Kết quả đối soát | Một mã đơn trong hợp của hai nguồn | `order_id` duy nhất | Một dòng để đối chiếu |

Bảng thông báo thô chưa phải bảng khoản hoàn. D1 có ba thông báo nhưng chỉ hai khoản hoàn:

| Dòng nhận | Sự kiện | Khoản hoàn | Ý nghĩa |
|---|---|---|---|
| Nhận lúc 10:01 | E1 | R1 | Báo khoản hoàn R1 |
| Nhận lúc 10:02 | E1 | R1 | Gửi lại E1, không phát sinh khoản hoàn mới |
| Nhận lúc 11:01 | E2 | R2 | Báo một khoản hoàn khác, dù số tiền bằng R1 |

Từ đó có hai phép đổi mức hạt khác nhau:

- Khử gửi lại theo sự kiện giúp hiểu một sự kiện đã được nhận bao nhiêu lần.
- Chuẩn hóa theo khoản hoàn giúp tính tiền. Chỉ khử theo `event_id` chưa đủ khi nhiều sự kiện cùng báo một `refund_id`.

## 4. Vì sao một khóa nối đúng quan hệ vẫn làm sai tổng?

Xét riêng D1:

- `attempts` có 2 dòng: A1 thất bại và A2 đã thanh toán.
- `refund_events` có 3 dòng thông báo: E1, E1 gửi lại và E2.
- Nối trực tiếp theo `order_id` tạo **2 × 3 = 6 dòng**.

```sql
-- Nối tiếp sau khối WITH dữ liệu đầu vào.
SELECT a.attempt_id, a.state, a.amount AS attempt_amount,
       r.event_id, r.refund_id, r.amount AS refund_amount
FROM attempts a
JOIN refund_events r ON a.order_id = r.order_id
WHERE a.order_id = 'D1';
```

| Lần thử | Thông báo | Khoản hoàn |
|---|---|---|
| A1 | E1 nhận 10:01 | R1 |
| A1 | E1 nhận 10:02 | R1 |
| A1 | E2 | R2 |
| A2 | E1 nhận 10:01 | R1 |
| A2 | E1 nhận 10:02 | R1 |
| A2 | E2 | R2 |

Ở kết quả này:

- Cộng tiền lần thử có điều kiện `PAID` vẫn cho 2.700.000 đồng, vì A2 xuất hiện ba lần.
- Cộng tiền hoàn thô cho 600.000 đồng, vì mỗi thông báo bị lặp theo hai lần thử.
- Lọc bỏ A1 trước khi nối chỉ giảm còn ba dòng; tiền thu A2 vẫn bị lặp ba lần và thông báo E1 vẫn bị tính hai lần.

**Khóa nối mô tả đúng “cùng một đơn” không có nghĩa kết quả có đúng mức hạt để cộng tiền.** Đây là phép nối giữa hai tập chi tiết, tạo tích các dòng trong từng đơn.

### Vì sao `SUM(DISTINCT amount)` không sửa được?

`DISTINCT amount` coi hai giá trị số bằng nhau là một. Nó không biết đó là hai khoản hoàn khác nhau.

Với R1 = 100.000 và R2 = 100.000:

- Tổng đúng theo **hai khoản hoàn**: 200.000.
- `SUM(DISTINCT amount)`: 100.000, sai.
- Cộng ba thông báo thô của D1: 300.000, cũng sai.

Quy tắc cần viết trong đặc tả là: **mỗi `refund_id` hợp lệ được tính một lần**, không phải “mỗi số tiền chỉ được tính một lần”.

## 5. Kiểm tra khóa có hai tầng: lặp mã và xung đột dữ kiện

### 5.1. Tìm mã lặp để biết cần xem xét điều gì

Nối truy vấn sau vào khối `WITH` đầu vào:

```sql
SELECT event_id, COUNT(*) AS received_rows
FROM refund_events
WHERE occurred_at < '2026-07-01 00:00'
  AND received_at < '2026-07-01 08:00'
GROUP BY event_id
HAVING COUNT(*) > 1;
```

Kết quả là E1 với 2 dòng. Điều này chứng minh có lặp mã, **chưa chứng minh có lỗi**: cả hai dòng E1 trong dữ liệu gốc cùng bộ dữ kiện nghiệp vụ, chỉ khác giờ nhận.

Cũng dùng `GROUP BY ... HAVING COUNT(*) > 1` để kiểm tra các khóa được cam kết duy nhất như `orders.order_id`, `attempts.attempt_id` và `statement.order_id`. Trong dữ liệu gốc, các kiểm tra đó không trả dòng. Nếu bảng kê thực tế chứa nhiều kỳ, không được mặc định `order_id` duy nhất toàn bảng: cần lọc kỳ hoặc định nghĩa lại khóa theo hợp đồng dữ liệu.

### 5.2. Xung đột là vi phạm ý nghĩa của mã

Hai ràng buộc trong bài phải được kiểm tra riêng:

1. `event_id → refund_id, order_id, amount, occurred_at`: một mã sự kiện không được đổi bất kỳ dữ kiện nào trong bộ này. `received_at` được phép khác khi gửi lại.
2. `refund_id → order_id, amount`: một khoản hoàn không được đổi đơn hoặc số tiền, kể cả được báo bằng mã sự kiện khác.

Mũi tên ở đây đọc là “mã bên trái xác định duy nhất dữ kiện bên phải”. Nó không có nghĩa `order_id` xác định duy nhất một khoản hoàn.

Không dùng “giữ dòng mới nhất” để giải quyết xung đột. Bản đến sau có thể là bản sai. BA cần xác định bên quản lý hoàn tiền là người xác minh dữ kiện, lưu quyết định rồi cho chạy lại cùng mốc chốt.

## 6. Đưa các tập về cùng mức hạt rồi mới nối

Chuỗi biến đổi đúng là:

1. Lọc các thông báo thuộc kỳ nghiệp vụ và cửa sổ nhận của lần chốt.
2. Kiểm tra ràng buộc sự kiện và khoản hoàn.
3. Gom lần thử thành một dòng mỗi đơn: đếm lần thử, chỉ cộng tiền `PAID`.
4. Chuẩn hóa khoản hoàn thành một dòng mỗi `refund_id`, rồi gom thành một dòng mỗi đơn.
5. Tạo tập mã đơn từ cả nội bộ và đối tác.
6. Nối các tập đã gom, lúc này mỗi phía có không quá một dòng cho mỗi mã đơn.

Không dùng `orders.amount` làm tiền đã thu. D3 có giá trị đơn 300.000 đồng nhưng chưa có lần thử thanh toán.

### Truy vấn mẫu chỉ đọc

Nối toàn bộ đoạn dưới vào khối `WITH` đầu vào. Mặc định là lần bổ sung 08:00. Để chạy lần đầu, **chỉ đổi điều kiện giờ nhận** từ `2026-07-01 08:00` thành `2026-07-01 00:00`; giữ nguyên điều kiện giờ phát sinh.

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
SELECT order_id, NULL, NULL, NULL, NULL, NULL, NULL,
       'REFUND_CONFLICT'
FROM blocked_orders
ORDER BY order_id;
```

`SELECT DISTINCT refund_id, order_id, amount` chỉ được dùng để tính tiền sau khi quy tắc nhất quán được bảo vệ bằng bước kiểm tra. Nếu cùng R1 có hai số tiền khác nhau, phép `DISTINCT` này vẫn giữ hai dòng; nó không có khả năng tự quyết dòng nào đúng. Cổng `NOT EXISTS` bảo đảm không phát hành bảng tiền khi có bất kỳ xung đột nào.

Trong mẫu mọi trường đều có giá trị. Nếu nguồn thực tế cho phép `NULL` ở khóa hoặc dữ kiện bắt buộc, phải kiểm tra thiếu dữ liệu riêng; `COUNT(DISTINCT ...)` không đếm `NULL`, nên không đủ để xác nhận tính hợp lệ.

### Tại sao dùng `UNION` cho danh sách đơn?

`ids` gồm D1, D2, D3, D4 và D9:

- Chỉ bắt đầu từ đơn nội bộ sẽ bỏ sót D9, mã chỉ có trên bảng kê.
- Bắt đầu từ các lần thanh toán sẽ bỏ sót D3, đơn chưa có lần thử.
- `UNION ALL` giữa đơn và bảng kê sẽ lặp D1, D2; các tập phía sau dù đã gom đúng vẫn bị lặp theo danh sách gốc.

Phạm vi bài xác định danh sách đối soát bằng hợp của đơn nội bộ và bảng kê. Với hệ thống thật, cần thêm yêu cầu kiểm tra giao dịch tham chiếu đến đơn không tồn tại, không âm thầm coi các mã đó đã được đối soát.

## 7. Đếm dòng sau từng phép nối là phép thử của thiết kế

Với dữ liệu gốc, số dòng trung gian phải giải thích được bằng mức hạt:

| Tập | Lần đầu 00:00 | Bổ sung 08:00 | Giải thích |
|---|---:|---:|---|
| `in_scope` | 3 | 4 | E3 đến lúc 07:00 chỉ vào lần bổ sung |
| `unique_refunds` | 2 | 3 | Khử hai bản nhận của R1 |
| `collected` | 3 | 3 | D1, D2, D4 có lần thử |
| `refunded` | 1 | 2 | Ban đầu chỉ D1 có hoàn; bổ sung thêm D2 |
| `ids` | 5 | 5 | Hợp hai nguồn theo đơn |
| `ids LEFT JOIN orders` | 5 | 5 | Phía đơn không có khóa lặp |
| Thêm `LEFT JOIN collected` | 5 | 5 | Đã gom một dòng mỗi đơn |
| Thêm `LEFT JOIN refunded` | 5 | 5 | Đã gom một dòng mỗi đơn |
| Thêm `LEFT JOIN statement` | 5 | 5 | Bảng kê tối đa một dòng mỗi đơn |

Để kiểm chứng, giữ nguyên các CTE của truy vấn mẫu và **thay phần SELECT cuối** bằng đoạn sau. Đây là truy vấn chẩn đoán số dòng, không phải bảng đối soát để phát hành.

```sql
SELECT 0 AS step, 'ids' AS stage, COUNT(*) AS rows_after_join
FROM ids
UNION ALL
SELECT 1, 'join_orders', COUNT(*)
FROM ids i
LEFT JOIN orders o ON i.order_id = o.order_id
UNION ALL
SELECT 2, 'join_collected', COUNT(*)
FROM ids i
LEFT JOIN orders o ON i.order_id = o.order_id
LEFT JOIN collected c ON i.order_id = c.order_id
UNION ALL
SELECT 3, 'join_refunded', COUNT(*)
FROM ids i
LEFT JOIN orders o ON i.order_id = o.order_id
LEFT JOIN collected c ON i.order_id = c.order_id
LEFT JOIN refunded r ON i.order_id = r.order_id
UNION ALL
SELECT 4, 'join_statement', COUNT(*)
FROM ids i
LEFT JOIN orders o ON i.order_id = o.order_id
LEFT JOIN collected c ON i.order_id = c.order_id
LEFT JOIN refunded r ON i.order_id = r.order_id
LEFT JOIN statement s ON i.order_id = s.order_id
ORDER BY step;
```

Nếu số dòng tăng từ 5 lên 6 tại một phép `LEFT JOIN` dự kiến nhiều-một, phía được nối có nhiều dòng cùng khóa hoặc điều kiện nối chưa đầy đủ. Hãy quay lại cam kết mức hạt tại bước đó. Không thêm `DISTINCT` vào kết quả cuối chỉ để che số dòng tăng.

Đếm dòng là tín hiệu, không phải bằng chứng duy nhất: hai lỗi “rơi một dòng” và “nhân một dòng” có thể bù nhau. Cần đồng thời kiểm tra khóa duy nhất, danh sách mã còn thiếu và giá trị từng đơn.

## 8. Kết quả tiền chứng minh đã giữ đúng đơn vị nghiệp vụ

Quy ước trong bài:

- Ròng nội bộ = tiền `PAID` − khoản hoàn thật.
- Chênh lệch = ròng nội bộ − ròng đối tác.
- Cột ròng đối tác để `NULL` nếu không có dòng bảng kê. Chỉ khi tính chênh lệch, dùng 0 cho phía vắng mặt theo quy ước bài; không được diễn giải `NULL` là đối tác đã xác nhận số 0.

### Lần đầu: chỉ nhận dữ liệu trước 00:00

| Đơn | Lần thử | Đã thu | Đã hoàn | Ròng nội bộ | Ròng đối tác | Chênh lệch | Lý do |
|---|---:|---:|---:|---:|---:|---:|---|
| D1 | 2 | 900.000 | 200.000 | 700.000 | 700.000 | 0 | MATCH |
| D2 | 1 | 500.000 | 0 | 500.000 | 440.000 | +60.000 | MISMATCH |
| D3 | 0 | 0 | 0 | 0 | NULL | 0 | NO_ATTEMPT |
| D4 | 1 | 200.000 | 0 | 200.000 | NULL | +200.000 | MISSING_STATEMENT |
| D9 | 0 | 0 | 0 | 0 | 80.000 | −80.000 | EXTERNAL_ONLY |

### Lần bổ sung: nhận thêm dữ liệu trước 08:00

| Đơn | Lần thử | Đã thu | Đã hoàn | Ròng nội bộ | Ròng đối tác | Chênh lệch | Lý do |
|---|---:|---:|---:|---:|---:|---:|---|
| D1 | 2 | 900.000 | 200.000 | 700.000 | 700.000 | 0 | MATCH |
| D2 | 1 | 500.000 | 50.000 | 450.000 | 440.000 | +10.000 | MISMATCH |
| D3 | 0 | 0 | 0 | 0 | NULL | 0 | NO_ATTEMPT |
| D4 | 1 | 200.000 | 0 | 200.000 | NULL | +200.000 | MISSING_STATEMENT |
| D9 | 0 | 0 | 0 | 0 | 80.000 | −80.000 | EXTERNAL_ONLY |

Tổng chênh lần đầu là +180.000 đồng; sau bổ sung là +130.000 đồng. E3 giải thích được 50.000 đồng của D2 nhưng không giải thích hết chênh lệch. Không đóng D2 là “khớp” chỉ vì đã tìm được một sự kiện đến muộn.

D3 có chênh lệch số học bằng 0 nhưng không phải `MATCH`. Cần giữ lý do `NO_ATTEMPT` để không nhầm “chưa có giao dịch” với “hai nguồn xác nhận cùng số tiền”. Trong truy vấn, lý do được ưu tiên theo thứ tự: chỉ đối tác, chưa có lần thử, thiếu bảng kê, lệch tiền, rồi mới khớp.

### Ba phép thử độc lập về ý nghĩa của khóa

Mỗi ca dưới đây chỉ thay **bản E1 nhận lúc 10:02** trong dữ liệu gốc; không cộng dồn các ca.

| Ca kiểm tra | Thay đổi | Kết luận |
|---|---|---|
| E1 đổi số tiền | Đổi 100.000 thành 120.000 | Xung đột cả dữ kiện sự kiện và khoản hoàn; báo D1, chưa được phát hành bảng đối soát |
| Mã sự kiện mới nhưng chuyển khoản hoàn sang đơn khác | Đổi thành E4, R1, D2, vẫn 100.000 | Không lặp mã E4 nhưng R1 thuộc hai đơn; báo D1 và D2, chưa được phát hành |
| Mã sự kiện mới, cùng khoản hoàn hợp lệ | Chỉ đổi E1 thành E4, giữ nguyên dữ kiện R1 | Hai sự kiện cùng báo R1; tính R1 một lần, kết quả tiền không đổi |

Chỉ đổi `occurred_at` của một bản E1 cũng vi phạm ràng buộc sự kiện, dù tổng tiền không đổi. Ngược lại, chỉ đổi giờ nhận trong cùng cửa sổ không phải xung đột. Như vậy, **khớp tổng tiền chưa chứng minh các khóa và dữ kiện đều đúng**.

## 9. Chuyển hiểu biết dữ liệu thành yêu cầu BA có thể nghiệm thu

Một đặc tả đối soát cần ghi được các quyết định sau, không chỉ đính kèm truy vấn:

| Nội dung đặc tả | Quyết định trong bài |
|---|---|
| Đơn vị của kết quả | Một dòng cho mỗi `order_id` thuộc hợp hai nguồn |
| Đơn vị của tiền thu | Lần thử có `state = 'PAID'`, sau đó cộng theo đơn |
| Đơn vị của tiền hoàn | `refund_id` hợp lệ, tính đúng một lần |
| Điều kiện thời gian | Giờ phát sinh quyết định kỳ; giờ nhận quyết định dữ liệu biết tại lần chốt |
| Thứ tự xử lý | Kiểm tra xung đột trước khi phát hành bảng tiền |
| Quy tắc vắng dữ liệu | Giữ mã đơn, cột đối tác `NULL`, gắn lý do rõ ràng |
| Dấu chênh lệch | Ròng nội bộ trừ ròng đối tác |
| Bằng chứng chạy lại | Lưu mốc chốt, cửa sổ nhận, phiên bản truy vấn và quyết định xử lý xung đột |

Trong triển khai thật, BA cũng cần hỏi liệu một đơn có thể có nhiều lần `PAID` hợp lệ hay không, chẳng hạn thanh toán chia đợt. Không tự đổi mức hạt thành “chỉ lấy một lần thanh toán mới nhất” nếu chưa có quy tắc đó.

### Phân công xử lý theo bằng chứng

- **Dữ kiện sự kiện/khoản hoàn xung đột:** bên quản lý hoàn tiền xác minh các phiên bản; nhóm tích hợp cung cấp dấu vết nhận. Lưu quyết định rồi chạy lại cùng mốc.
- **D2 còn lệch 10.000 sau bổ sung:** đội đối soát tài chính phối hợp đầu mối bảng kê tra số liệu, chưa giả định là phí vì bài đã nêu không phí.
- **D3 chưa có lần thử:** vận hành đơn hàng kiểm tra trạng thái nghiệp vụ; không tự ghi nhận 300.000 là tiền thu.
- **D4 thiếu bảng kê, D9 chỉ có đối tác:** đầu mối bảng kê và nhóm tích hợp kiểm tra phạm vi kỳ, mã ánh xạ và tính đầy đủ của dữ liệu.

Các vai trò trên là phân công đề xuất cho tình huống học tập, cần xác nhận với tổ chức khi viết RACI thực tế.

### Tiêu chí nghiệm thu tập trung vào mức hạt

- D1 có 2 lần thử, 3 thông báo nhưng chỉ 2 khoản hoàn thật, ròng 700.000 đồng.
- Hai khoản hoàn cùng 100.000 đồng không bị gộp thành một chỉ vì bằng tiền.
- Mỗi phép nối các tập đã gom giữ 5 dòng ở dữ liệu gốc.
- Kết quả không bỏ D3 và D9 vì thiếu dữ liệu ở một phía.
- E3 chỉ thay đổi lần bổ sung, không làm đổi kỳ nghiệp vụ.
- Khi xung đột liên quan hai đơn, cả hai mã được báo; toàn bộ bảng tiền bị chặn, không chỉ bỏ riêng dòng sai.
- Truy vấn không ghi, xóa hoặc cập nhật nguồn dữ liệu.

**Điểm nhớ:** hãy chọn khóa từ ý nghĩa của sự việc, rồi kiểm tra mức hạt sau từng bước. Để tính đúng tiền theo đơn, phải chuẩn hóa và gom các tập chi tiết về một dòng mỗi đơn trước khi nối, không sửa tổng sai bằng `DISTINCT` ở cuối.
