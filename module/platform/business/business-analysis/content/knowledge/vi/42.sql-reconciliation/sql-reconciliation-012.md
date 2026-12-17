# Thực hành lập bảng đối soát SQL và truy nguyên chênh lệch theo mã giao dịch

## Mục tiêu và đầu ra

Trong nghiệp vụ Business Analysis, bảng đối soát không chỉ cho biết tổng tiền có khớp hay không. BA phải xác định đúng đơn vị dữ liệu, quy tắc ghi nhận tiền, thời điểm chốt và người chịu trách nhiệm cho từng ngoại lệ. Bài thực hành này thuộc chương **SQL đối soát nghiệp vụ**, sử dụng dữ liệu giả lập của cửa hàng Minh An để chuyển những quy tắc đó thành truy vấn chỉ đọc.

Sau bài này, bạn có thể:

- Tránh nhân tiền khi nối nhiều lần thử thanh toán với nhiều thông báo hoàn tiền.
- Phân biệt thông báo gửi lại, khoản hoàn thật và xung đột dữ liệu.
- Lập cùng một kỳ nghiệp vụ ở hai thời điểm nhận dữ liệu.
- Giải thích từng sai lệch theo mã đơn và lập hồ sơ chuyển xử lý có bằng chứng.

Sản phẩm nộp gồm truy vấn, số dòng sau từng phép nối, hai bảng đối soát đủ năm mã, kết quả các ca kiểm tra độc lập và bảng phân công xử lý. Các câu lệnh trong bài chỉ đọc dữ liệu; không sửa tiền hoặc trạng thái giao dịch để làm cho số liệu khớp.

## 1. Chốt quy tắc trước khi viết SQL

### Đơn vị dữ liệu và khóa nhận diện

| Nguồn | Một dòng thể hiện điều gì? | Khóa hoặc quy tắc cần giữ |
|---|---|---|
| `orders` | Một đơn hàng | Mỗi `order_id` là một đơn |
| `attempts` | Một lần thử thanh toán | Mỗi `attempt_id` là một lần thử; chỉ `PAID` được tính tiền |
| `refund_events` | Một thông báo về khoản hoàn | Có thể gửi lại cùng `event_id`; không đồng nghĩa phát sinh thêm tiền hoàn |
| `statement` | Ròng đối tác theo đơn | Tối đa một dòng cho mỗi `order_id` |

Một `event_id` chỉ được gắn với một bộ **refund_id, order_id, amount, occurred_at**. Khi gửi lại, `received_at` có thể khác. Nhiều sự kiện khác mã có thể cùng báo một khoản hoàn, nhưng một `refund_id` chỉ thuộc **một đơn và một số tiền**.

Vì vậy, cần kiểm tra xung đột trước khi gộp khoản hoàn. Khi có xung đột trong phạm vi dữ liệu đã nhận của lần chốt, phải báo toàn bộ đơn liên quan và **dừng phát hành cả bảng đối soát**, không chỉ bỏ riêng dòng lỗi.

Tiền trong bài là VND nguyên, không có phí; các trường đầu vào đều có giá trị. Không làm tròn tiền, không suy ra khoản phí để giải thích phần lệch. Giá trị tiền thu hoặc hoàn trong mẫu đều là số nguyên dương.

> Ví dụ độc lập về gửi trùng trong bối cảnh mô-đun: đơn 900.000 đồng đã thu đủ, có hai khoản hoàn thật 300.000 và 200.000 đồng; yêu cầu cho khoản thứ hai gửi trùng vẫn chỉ được tính khoản 200.000 một lần. Ròng là 400.000 đồng. Bộ SQL của Minh An bên dưới dùng **hai khoản hoàn khác là 100.000 và 100.000 đồng** cho D1. Không thay số hoặc cộng hai ví dụ với nhau.

### Hai mốc thời gian có hai ý nghĩa

- **Kỳ nghiệp vụ:** chỉ lấy khoản hoàn có `occurred_at < '2026-07-01 00:00'`.
- **Lần chốt đầu:** chỉ biết dữ liệu có `received_at < '2026-07-01 00:00'`.
- **Lần bổ sung:** nhận thêm dữ liệu có `received_at < '2026-07-01 08:00'`, nhưng giữ nguyên điều kiện kỳ nghiệp vụ.

Mọi mốc đều theo giờ Việt Nam. Dấu `<` loại trừ đúng thời điểm biên. Mọi lần thử thanh toán trong mẫu đã diễn ra trước giờ chốt; các khoản hoàn đều thành công. Không tự đặt thêm điều kiện thời gian cho `attempts`, vì bảng mẫu không chứa trường đó.

E3 phát sinh lúc 23:58 ngày 30/06 nhưng đến lúc 07:00 ngày 01/07. Nó thuộc kỳ 30/06, song chỉ xuất hiện ở lần bổ sung. Sự khác biệt giữa hai lần chốt là **thông tin đã nhận**, không phải thay đổi định nghĩa kỳ.

### Công thức và quy ước thiếu dữ liệu

```text
paid         = tổng amount của các lần thử có state = PAID theo đơn
returned     = tổng amount của các refund_id hợp lệ, duy nhất theo đơn
internal_net = paid - returned
delta        = internal_net - COALESCE(external_net, 0)
```

`COALESCE(external_net, 0)` chỉ phục vụ phép tính chênh lệch trong bài. Nếu không có dòng bảng kê, cột `external_net` vẫn để `NULL`, không ghi thành số 0 như thể đối tác đã xác nhận. Một đơn có delta bằng 0 nhưng thiếu dữ liệu vẫn có thể chưa đủ căn cứ kết luận khớp.

## 2. Đề thực hành: dữ liệu Minh An ngày 30/06

Dùng khối `WITH` sau làm dữ liệu đầu vào. Các truy vấn ở phần sau được **nối tiếp vào khối này**, không thêm dấu chấm phẩy trước các CTE tiếp theo.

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

Các chuỗi ngày giờ của mẫu có cùng định dạng năm-tháng-ngày giờ:phút và cùng múi giờ, nên truy vấn mẫu so sánh chúng trực tiếp. Khi áp dụng cho nguồn thật, phải dùng kiểu thời gian và quy ước múi giờ thống nhất, thay vì mặc định mọi chuỗi có thể so sánh như mẫu.

### Nhiệm vụ cần hoàn thành

1. Lọc dữ liệu đúng kỳ và đúng cửa sổ nhận của từng lần chốt.
2. Tìm mã lặp bằng `GROUP BY` và `HAVING`; phân biệt gửi lại hợp lệ với xung đột.
3. Đếm số dòng sau từng phép nối, giải thích vì sao nối thẳng có thể làm sai tiền.
4. Lập bảng gồm `order_id, tries, paid, returned, internal_net, external_net, delta, reason` cho cả hai mốc. Không bỏ đơn chưa có lần thử hoặc mã chỉ ở đối tác.
5. Với từng ngoại lệ, ghi bằng chứng cần tra và vai trò xử lý. Không khẳng định nguyên nhân khi chưa có bằng chứng.

### Biến thể độc lập

Mỗi ca bắt đầu lại từ dữ liệu gốc và **chỉ thay bản E1 nhận lúc 10:02**. Không cộng dồn thay đổi giữa các ca.

| Ca | Thay đổi trên dòng đó |
|---|---|
| X1 | Đổi số tiền thành 120.000 |
| X2 | Giữ số tiền 100.000, đổi đơn thành D2 |
| X3 | Đổi mã sự kiện thành E4 và đơn thành D2, vẫn giữ R1 |
| X4 | Chỉ đổi thời điểm phát sinh thành 10:01 ngày 30/06 |
| X5 | Chỉ đổi mã sự kiện thành E4, giữ toàn bộ dữ kiện của R1 |

Ghi những đơn phải xác minh và cho biết có được phát hành bảng đối soát hay không. Chỉ đọc phần tự đối chiếu sau khi đã có kết quả của bạn.

---

## 3. Tự đối chiếu: kiểm tra số dòng và mã lặp

### Vì sao nối thẳng làm sai?

D1 có hai lần thử và ba thông báo hoàn trong cả hai cửa sổ. Nối `attempts` với `refund_events` theo `order_id` tạo **2 × 3 = 6 dòng** cho riêng D1.

Nếu cộng các dòng đó:

- Khoản thu 900.000 từ A2 bị lặp ba lần, thành 2.700.000.
- Ba thông báo 100.000 bị lặp theo hai lần thử, thành 600.000.
- `SUM(DISTINCT amount)` cho tiền hoàn chỉ còn 100.000, lại sai vì R1 và R2 là **hai khoản thật bằng nhau**.

Cần giữ đúng khóa nghiệp vụ, không dùng giá trị tiền làm khóa. Tổng hợp thanh toán về một dòng mỗi đơn; sau khi kiểm tra xung đột, gộp hoàn tiền theo `refund_id`, rồi cũng tổng hợp về một dòng mỗi đơn.

### Đo chuỗi nối chưa tổng hợp

Nối đoạn này vào khối dữ liệu. Thay mốc nhận 08:00 bằng 00:00 để kiểm tra lần đầu.

```sql
, in_scope AS (
  SELECT * FROM refund_events
  WHERE occurred_at < '2026-07-01 00:00'
    AND received_at < '2026-07-01 08:00'
), raw_1 AS (
  SELECT o.order_id, a.attempt_id
  FROM orders o
  LEFT JOIN attempts a ON a.order_id = o.order_id
), raw_2 AS (
  SELECT x.order_id, x.attempt_id, e.event_id
  FROM raw_1 x
  LEFT JOIN in_scope e ON e.order_id = x.order_id
), raw_3 AS (
  SELECT x.order_id, x.attempt_id, x.event_id, s.net
  FROM raw_2 x
  LEFT JOIN statement s ON s.order_id = x.order_id
)
SELECT 1 AS step, 'orders' AS stage, COUNT(*) AS rows_count FROM orders
UNION ALL
SELECT 2, 'orders + attempts', COUNT(*) FROM raw_1
UNION ALL
SELECT 3, 'previous + refund events', COUNT(*) FROM raw_2
UNION ALL
SELECT 4, 'previous + statement', COUNT(*) FROM raw_3
ORDER BY step;
```

| Bước | Số dòng lần đầu | Số dòng bổ sung | Diễn giải |
|---|---:|---:|---|
| `orders` | 4 | 4 | D1 đến D4 |
| Sau nối trái `attempts` | 5 | 5 | D1 hai dòng; D3 vẫn có một dòng với phần lần thử là NULL |
| Sau nối trái sự kiện trong phạm vi | 9 | 9 | D1 sáu dòng; D2, D3, D4 mỗi đơn một dòng |
| Sau nối trái `statement` | 9 | 9 | Mỗi đơn có tối đa một dòng bảng kê |

Ở lần bổ sung, dòng D2 có sự kiện E3 thay vì phần sự kiện là NULL, nên số dòng nối trái vẫn bằng 9. **Số dòng không tăng không chứng minh tiền đúng.** Chuỗi này còn bỏ D9 vì bắt đầu từ `orders`; đây là ví dụ chẩn đoán lỗi, không phải truy vấn phát hành.

### Tìm mã lặp không đồng nghĩa kết luận xung đột

Nối đoạn dưới vào khối dữ liệu gốc. Mốc nhận vẫn được thay tương ứng với từng lần chốt.

```sql
, in_scope AS (
  SELECT * FROM refund_events
  WHERE occurred_at < '2026-07-01 00:00'
    AND received_at < '2026-07-01 08:00'
)
SELECT 'event_id' AS key_type, event_id AS key_value, COUNT(*) AS messages
FROM in_scope
GROUP BY event_id
HAVING COUNT(*) > 1
UNION ALL
SELECT 'refund_id', refund_id, COUNT(*)
FROM in_scope
GROUP BY refund_id
HAVING COUNT(*) > 1;
```

Dữ liệu gốc cho E1 có hai thông báo, R1 có hai thông báo ở cả hai mốc. Những lần lặp này hợp lệ vì các trường bất biến không thay đổi. Đừng xóa dấu vết tiếp nhận; chỉ loại ảnh hưởng lặp khi tính tiền.

## 4. Truy vấn đối soát có chặn xung đột

Nối đoạn sau vào khối `WITH` dữ liệu gốc. Chạy với `received_at < '2026-07-01 00:00'` cho lần đầu, rồi đổi riêng điều kiện nhận sang 08:00 cho lần bổ sung.

```sql
, in_scope AS (
  SELECT * FROM refund_events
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
  SELECT order_id, COUNT(*) AS tries,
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

### Những điểm cần đọc được trong truy vấn

- `bad_events` bắt thay đổi nội dung của cùng một mã sự kiện; giờ nhận khác nhau không phải xung đột.
- `bad_refunds` bắt cùng mã hoàn gắn với nhiều đơn hoặc nhiều số tiền, kể cả khi mã sự kiện khác nhau.
- `tries` tính cả lần thử thất bại. `paid` không tính tiền của lần thất bại.
- `unique_refunds` giữ một bộ refund–đơn–tiền. Khi không có xung đột, mỗi `refund_id` chỉ còn một dòng, kể cả được thông báo qua nhiều mã sự kiện.
- `ids` dùng `UNION` để lấy hợp các mã từ đơn hàng và bảng kê, gồm cả D3 và D9. Trong dữ liệu được giao, mọi lần thử và khoản hoàn đều thuộc đơn trong `orders`.
- `WHERE NOT EXISTS` chặn toàn bộ phần số nếu có bất kỳ đơn bị chặn. Khi ấy, đầu ra chỉ là danh sách đơn phải xác minh, lý do `REFUND_CONFLICT` và các cột số NULL.

Không thay kiểm tra xung đột bằng chọn bản có `received_at` lớn nhất. Bản đến sau chưa được xác nhận là bản đúng. Việc khử lặp cũng không phải cho phép bỏ qua bất đồng dữ liệu.

### Kiểm tra số dòng của đường nối đã tổng hợp

Để đo từng phép nối của truy vấn đúng, giữ toàn bộ khối CTE đến hết `balance`, rồi **thay SELECT cuối** bằng:

```sql
SELECT 1 AS step, 'ids' AS stage, COUNT(*) AS rows_count
FROM ids
UNION ALL
SELECT 2, 'ids + orders', COUNT(*)
FROM ids i
LEFT JOIN orders o ON i.order_id = o.order_id
UNION ALL
SELECT 3, 'previous + collected', COUNT(*)
FROM ids i
LEFT JOIN orders o ON i.order_id = o.order_id
LEFT JOIN collected c ON i.order_id = c.order_id
UNION ALL
SELECT 4, 'previous + refunded', COUNT(*)
FROM ids i
LEFT JOIN orders o ON i.order_id = o.order_id
LEFT JOIN collected c ON i.order_id = c.order_id
LEFT JOIN refunded r ON i.order_id = r.order_id
UNION ALL
SELECT 5, 'previous + statement', COUNT(*)
FROM ids i
LEFT JOIN orders o ON i.order_id = o.order_id
LEFT JOIN collected c ON i.order_id = c.order_id
LEFT JOIN refunded r ON i.order_id = r.order_id
LEFT JOIN statement s ON i.order_id = s.order_id
ORDER BY step;
```

Cả năm bước đều phải trả số dòng **5** ở mỗi mốc với dữ liệu gốc. `collected` có ba dòng, `refunded` có một dòng ở lần đầu và hai dòng ở lần bổ sung. Vì mỗi nguồn đã đưa về tối đa một dòng mỗi đơn, nối trái không nhân số dòng của tập mã gốc.

Đây là phép đo phục vụ chẩn đoán, không phải bảng đối soát đã được phép phát hành khi có xung đột.

## 5. Kết quả tự đối chiếu cho hai mốc

Các bảng dưới viết số tiền không có dấu phân cách để dễ kiểm tra với đầu ra SQL. Đơn vị là VND; NULL nghĩa là không có dòng bảng kê.

### Lần đầu: dữ liệu nhận trước 00:00 ngày 01/07/2026

| order_id | tries | paid | returned | internal_net | external_net | delta | reason |
|---|---:|---:|---:|---:|---:|---:|---|
| D1 | 2 | 900000 | 200000 | 700000 | 700000 | 0 | MATCH |
| D2 | 1 | 500000 | 0 | 500000 | 440000 | 60000 | MISMATCH |
| D3 | 0 | 0 | 0 | 0 | NULL | 0 | NO_ATTEMPT |
| D4 | 1 | 200000 | 0 | 200000 | NULL | 200000 | MISSING_STATEMENT |
| D9 | 0 | 0 | 0 | 0 | 80000 | -80000 | EXTERNAL_ONLY |

Tổng thu là 1.600.000, tổng hoàn đã biết là 200.000, ròng nội bộ là 1.400.000. Tổng bảng kê là 1.220.000. Tổng chênh theo quy ước của bài là **+180.000**.

### Lần bổ sung: dữ liệu nhận trước 08:00 cùng ngày

| order_id | tries | paid | returned | internal_net | external_net | delta | reason |
|---|---:|---:|---:|---:|---:|---:|---|
| D1 | 2 | 900000 | 200000 | 700000 | 700000 | 0 | MATCH |
| D2 | 1 | 500000 | 50000 | 450000 | 440000 | 10000 | MISMATCH |
| D3 | 0 | 0 | 0 | 0 | NULL | 0 | NO_ATTEMPT |
| D4 | 1 | 200000 | 0 | 200000 | NULL | 200000 | MISSING_STATEMENT |
| D9 | 0 | 0 | 0 | 0 | 80000 | -80000 | EXTERNAL_ONLY |

Tổng thu giữ nguyên 1.600.000; tổng hoàn tăng lên 250.000, nên ròng nội bộ còn 1.350.000. Tổng chênh là **+130.000**:

```text
0 + 10000 + 0 + 200000 - 80000 = 130000
```

Phần thay đổi giữa hai lần là E3, làm chênh D2 giảm 50.000. Nó không giải thích được 10.000 còn lại. Không được kết luận “D2 đã khớp sau nhận dữ liệu muộn”.

`reason` là mã phân loại theo thứ tự ưu tiên trong CASE, không phải danh sách toàn bộ vấn đề. D3 vừa chưa có lần thử, vừa không có bảng kê; truy vấn hiển thị `NO_ATTEMPT` vì điều kiện đó được xét trước. Delta bằng 0 của D3 không biến nó thành `MATCH`.

## 6. Kết quả các biến thể xung đột

| Ca | Kiểm tra phát hiện | Đơn phải xác minh | Có phát hành bảng số không? |
|---|---|---|---|
| X1 | E1 có hai số tiền; R1 cũng có hai số tiền | D1 | Không |
| X2 | E1 có hai đơn; R1 cũng có hai đơn | D1, D2 | Không |
| X3 | R1 có hai đơn dù E1 và E4 là hai mã khác nhau | D1, D2 | Không |
| X4 | E1 có hai thời điểm phát sinh | D1 | Không |
| X5 | Không vi phạm các ràng buộc bất biến | Không có | Có, kết quả bằng dữ liệu gốc ở mốc tương ứng |

Trong X1–X4, truy vấn chỉ trả một hoặc hai dòng `REFUND_CONFLICT` nêu trên, tất cả cột số để NULL. Không trả thêm các dòng có số của những đơn còn lại. Những dòng bị thay đều nằm trong cả hai cửa sổ nhận, nên quyết định chặn giống nhau ở cả hai mốc.

X3 cho thấy vì sao chỉ kiểm tra `event_id` là chưa đủ: E4 mới xuất hiện lần đầu, nhưng nó gắn R1 sang D2 trong khi R1 đã thuộc D1. X5 lại là trường hợp khác: hai mã sự kiện có thể cùng thông báo R1 của D1 với cùng số tiền; R1 vẫn chỉ được tính một lần.

Với X4, bộ dữ kiện bất biến của **sự kiện E1** thay đổi dù bộ đơn–tiền của R1 không đổi. Không được bỏ kiểm tra `occurred_at` chỉ vì tổng tiền có vẻ không bị ảnh hưởng. Nếu chỉ đổi `received_at` nhưng vẫn ở cùng cửa sổ nhận, điều đó không tạo xung đột hay thay đổi tiền.

## 7. Truy nguyên chênh lệch và giao đúng người xử lý

Tên vai trò dưới đây là phân công đề xuất cho bài thực hành. Khi áp dụng thật, BA cần xác nhận người sở hữu từng nguồn và quyền ra quyết định; người viết SQL không mặc nhiên được chỉnh giao dịch.

| Mã hoặc nhóm | Điều đã chứng minh | Bằng chứng cần tra tiếp | Vai trò xử lý chính |
|---|---|---|---|
| D1 | Ròng 700.000 khớp; A1 thất bại; E1 được gửi lại; R1 và R2 là hai khoản thật | Lưu đường nối từ đơn → A2 → R1/R2 → bảng kê | Người phụ trách đối soát lưu kết quả, không cần tạo điều chỉnh |
| D2 | E3 đến muộn giải thích 50.000; vẫn còn lệch 10.000 sau bổ sung | Chi tiết cấu thành ròng 440.000, chứng từ thu/hoàn tương ứng kỳ, lịch tiếp nhận E3 | Kế toán đối soát làm việc với đầu mối bảng kê; đội tích hợp xác minh đường nhận E3 |
| D3 | Chưa có lần thử trong dữ liệu; không có dòng bảng kê | Vòng đời đơn, trạng thái chờ/hủy, bằng chứng đã hoặc chưa phát sinh yêu cầu thanh toán | Chủ hệ thống đơn hàng phối hợp chủ hệ thống thanh toán |
| D4 | Có PAID 200.000 nhưng không có dòng bảng kê | Phạm vi trích xuất bảng kê, kỳ ghi nhận và mã tham chiếu phía đối tác | Kế toán đối soát và đầu mối dữ liệu bảng kê |
| D9 | Chỉ có ở bảng kê với ròng 80.000 | Ánh xạ mã đơn, nguồn phát sinh, khả năng thiếu dữ liệu đơn nội bộ | Đầu mối bảng kê phối hợp chủ dữ liệu đơn hàng |
| X1–X4 | Có dữ liệu hoàn tiền bất đồng; chưa thể xác định bản đúng | Cả hai phiên bản, mã sự kiện/mã hoàn, thời điểm nhận và nguồn phát sinh | Bên quản lý hoàn tiền xác minh; đội tích hợp bảo toàn bằng chứng |

Mỗi phiếu tra soát nên có:

- Mã lần chạy, kỳ nghiệp vụ, mốc nhận dữ liệu và phiên bản truy vấn.
- Mã đơn, mã lần thử/mã hoàn/mã sự kiện liên quan; số liệu nội bộ và đối tác.
- Điều đã quan sát tách khỏi giả thuyết, ví dụ “không có dòng bảng kê D4” thay vì “đối tác làm mất giao dịch”.
- Người xử lý, trạng thái và quyết định đã được xác nhận.

Với xung đột, gửi cả hai phiên bản cho bên quản lý hoàn tiền xác minh, lưu vết quyết định rồi chạy lại cùng mốc chốt. Không chọn tùy ý bản đến sau. Với dữ liệu đến muộn, giữ kết quả lần đầu và ghi rõ bản bổ sung; không âm thầm thay lịch sử báo cáo.

## 8. Tiêu chí nghiệm thu bài làm

- [ ] Hai lần chạy giữ cùng kỳ nghiệp vụ; chỉ thay mốc dữ liệu đã nhận.
- [ ] Mã lặp được tìm bằng GROUP BY/HAVING; có cả kiểm tra nội dung sự kiện và nội dung khoản hoàn.
- [ ] Có số dòng sau từng phép nối, giải thích được D1 tạo sáu dòng khi nối thẳng.
- [ ] Tiền PAID không lặp theo số thông báo; không dùng SUM(DISTINCT amount) để khử lặp khoản hoàn.
- [ ] Mỗi bảng dữ liệu gốc có đúng D1, D2, D3, D4, D9.
- [ ] D2 lệch 60.000 ở lần đầu và 10.000 sau bổ sung; tổng chênh lần bổ sung là +130.000.
- [ ] NULL của bảng kê thiếu không bị diễn giải thành xác nhận số dư bằng 0.
- [ ] X1–X4 chặn phát hành toàn bảng; X5 vẫn tính R1 một lần.
- [ ] Mỗi ngoại lệ có người xử lý và bằng chứng cần bổ sung, không sửa dữ liệu chỉ để đạt trạng thái MATCH.

**Điểm cốt lõi:** một bảng đối soát đáng tin phải giải thích được từ mã nghiệp vụ đến số tiền, kể cả dữ liệu chưa đến, dữ liệu gửi lại và dữ liệu tự mâu thuẫn. Tổng tiền khớp không thay thế được các kiểm tra đó.

