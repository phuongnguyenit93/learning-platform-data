# Tổng hợp số tiền đã thu và đã hoàn trước khi nối theo đơn

## Mục tiêu và tình huống sử dụng

Trong BUSINESS_ANALYSIS, truy vấn đối soát phải thể hiện đúng quy tắc nghiệp vụ, không chỉ chạy ra một tổng tiền. Khi một đơn có nhiều lần thử thanh toán và nhiều thông báo hoàn tiền, nối trực tiếp hai bảng chi tiết có thể nhân bản số tiền. Bảng kết quả vẫn trông hợp lý nhưng sai ngay từ mức hạt dữ liệu.

Sau bài này, bạn có thể:

- Phân biệt một đơn, một lần thử, một sự kiện và một khoản hoàn thực.
- Tổng hợp tiền thu và tiền hoàn thành hai tập độc lập, mỗi tập tối đa một dòng cho mỗi đơn.
- Kiểm tra mã trùng, xung đột và số dòng qua từng phép nối.
- Tạo bảng đối soát giữ được đơn chưa có giao dịch, đơn thiếu bảng kê và mã chỉ có ở đối tác.
- Giải thích chênh lệch, bằng chứng cần lưu và bên chịu trách nhiệm xử lý.

Trọng tâm là **tổng hợp trước, nối sau**. Không dùng `DISTINCT` để che một phép nối sai và không tự chọn phiên bản sự kiện đến sau khi dữ liệu mâu thuẫn.

## 1. Mỗi bảng đang đếm thứ gì?

“Mức hạt” là ý nghĩa của một dòng. Trước khi viết SQL, BA cần thống nhất mức hạt và khóa với người quản lý dữ liệu.

| Tập dữ liệu | Một dòng đại diện cho | Khóa hoặc quy tắc cần giữ |
|---|---|---|
| `orders` | Một đơn hàng | `order_id` duy nhất |
| `attempts` | Một lần thử thanh toán | `attempt_id` duy nhất; nhiều lần thử có thể thuộc một đơn |
| `refund_events` | Một lần nhận thông báo về khoản hoàn | Có thể nhận lại nguyên `event_id` |
| Khoản hoàn chuẩn hóa | Một khoản tiền thực sự đã hoàn | `refund_id` xác định một đơn và một số tiền |
| `statement` | Ròng của một đơn theo đối tác | Tối đa một dòng cho mỗi `order_id` |

Sự kiện và khoản hoàn không phải một khái niệm:

- Hai lần nhận cùng `event_id` có thể chỉ là gửi lại.
- Hai `event_id` khác nhau cũng có thể cùng báo một `refund_id`.
- Hai `refund_id` khác nhau có thể hoàn đúng cùng một số tiền.

Do đó, không được lấy số dòng thông báo làm số khoản hoàn hoặc lấy số tiền làm khóa khoản hoàn.

### Ví dụ cơ chế độc lập

Một đơn 900.000 đồng đã thu thành công, có hai khoản hoàn thật 300.000 và 200.000 đồng. Yêu cầu thứ hai được gửi trùng nhưng vẫn mang cùng định danh khoản hoàn. Tiền hoàn đúng là 500.000, ròng là 400.000 đồng, không phải 200.000 đồng do cộng khoản 200.000 hai lần.

Ví dụ này độc lập với bộ Minh An bên dưới. Trong bộ Minh An, hai khoản hoàn của D1 là **100.000 và 100.000 đồng**, không thay bằng 300.000 và 200.000.

## 2. Vì sao nối chi tiết làm tiền bị nhân lên?

Giả sử một đơn có `m` lần thử và `n` dòng thông báo hoàn. Nối theo `order_id` tạo ra `m × n` cặp nếu cả hai phía đều có dữ liệu.

Với D1 trong bộ Minh An:

- Hai lần thử: A1 thất bại và A2 đã trả tiền.
- Ba thông báo trong lần chốt đầu: E1 được nhận hai lần và E2 một lần.
- Phép nối trực tiếp tạo **2 × 3 = 6 dòng** cho riêng D1.

| Lần thử | Thông báo nhận được | Tiền thu được tính nếu chỉ cộng PAID | Tiền hoàn trên dòng nối |
|---|---|---:|---:|
| A1, FAILED | E1, lần nhận 10:01 | 0 | 100.000 |
| A1, FAILED | E1, lần nhận 10:02 | 0 | 100.000 |
| A1, FAILED | E2 | 0 | 100.000 |
| A2, PAID | E1, lần nhận 10:01 | 900.000 | 100.000 |
| A2, PAID | E1, lần nhận 10:02 | 900.000 | 100.000 |
| A2, PAID | E2 | 900.000 | 100.000 |
| **Tổng sai** | | **2.700.000** | **600.000** |

Lọc chỉ các lần thử PAID trước phép nối vẫn chưa đủ: A2 còn lặp ba lần theo ba thông báo. Xử lý trùng thông báo trước nhưng vẫn nối hai bảng nhiều dòng cũng chưa đủ: hai lần thử kết hợp hai khoản hoàn vẫn tạo bốn dòng.

### Vì sao SUM(DISTINCT amount) không sửa được?

D1 có R1 = 100.000 và R2 = 100.000. Đây là hai khoản hoàn khác nhau nên phải cộng thành 200.000. `SUM(DISTINCT amount)` chỉ thấy một giá trị 100.000 và bỏ mất một khoản hoàn thật.

Tương tự, `SUM(DISTINCT paid_amount)` có thể làm mất hai giao dịch thu hợp lệ có cùng số tiền. Cần nhận diện giao dịch bằng **khóa nghiệp vụ**, rồi mới cộng tiền.

## 3. Quy trình đúng: chốt phạm vi, kiểm tra, chuẩn hóa, tổng hợp, nối

### 3.1. Khóa hai mốc thời gian riêng

Bộ Minh An dùng giờ Việt Nam và kỳ nghiệp vụ trước 00:00 ngày 01/07/2026:

- `occurred_at`: lúc khoản hoàn phát sinh, quyết định thuộc kỳ nghiệp vụ nào.
- `received_at`: lúc hệ thống nhận dữ liệu, quyết định có được biết tại lần chốt này hay chưa.

Lần đầu chỉ nhận dữ liệu trước 00:00. Lần bổ sung nhận dữ liệu trước 08:00 cùng ngày nhưng **không đổi mốc nghiệp vụ**.

Dùng điều kiện `<`, không dùng `<=`: dữ liệu đúng bằng mốc không thuộc cửa sổ “trước mốc”. E3 phát sinh lúc 23:58 ngày 30/06 nhưng nhận lúc 07:00 ngày 01/07, nên chỉ xuất hiện ở lần bổ sung.

Mọi lần thử thanh toán trong bộ mẫu đều diễn ra trước giờ chốt. Hệ thống thật cần mốc phát sinh và mốc nhận tương ứng cho các nguồn khác; không suy rằng một bảng hoàn tiền có cột thời gian thì bảng thu tiền tự động đã đúng kỳ.

### 3.2. Kiểm tra hợp lệ trước khi cộng tiền

Ở dữ liệu nguồn của bài, số tiền phải là VND nguyên dương. Khi tiếp nhận dữ liệu thật, kiểm tra kiểu số, tính nguyên và điều kiện lớn hơn 0 trước khi tổng hợp. Các số ròng và chênh lệch là kết quả tính toán nên có thể bằng 0 hoặc âm.

Bộ mẫu đã bảo đảm:

- Mỗi `attempt_id` là một lần thử, chỉ `PAID` được tính tiền.
- Tất cả các khoản hoàn đều thành công.
- Mỗi `order_id` trong bảng đơn là duy nhất; bảng kê có tối đa một dòng mỗi đơn.
- Các trường đều có giá trị; mã đơn trong lần thử và hoàn tiền đều có trong bảng đơn.

Nếu các cam kết này không được bảo đảm ở nguồn thật, phải kiểm tra và báo lỗi trước. Không để `COALESCE` hay tổng hợp biến dữ liệu lỗi thành số 0 có vẻ hợp lệ.

Với các thông báo hoàn nằm trong phạm vi của lần chốt, kiểm tra hai bất biến:

1. Một `event_id` chỉ có một bộ `(refund_id, order_id, amount, occurred_at)`.
2. Một `refund_id` chỉ thuộc một `order_id` và một `amount`.

`received_at` có thể khác khi gửi lại nên không nằm trong bất biến thứ nhất. Các sự kiện khác nhau của cùng một khoản hoàn không bị coi là xung đột chỉ vì thời điểm phát sinh khác nhau; ràng buộc của bộ mẫu đối với `refund_id` chỉ gồm đơn và số tiền.

Nếu vi phạm, báo **tất cả đơn liên quan** và dừng phát hành bảng đối soát toàn kỳ tại lần chốt đó. Không lấy MAX, MIN hoặc bản nhận sau để tự quyết định dữ kiện nào đúng.

### 3.3. Tổng hợp hai nhánh độc lập

Nhánh thu tiền:

```sql
SELECT order_id,
       COUNT(*) AS tries,
       SUM(CASE WHEN state = 'PAID' THEN amount ELSE 0 END) AS paid
FROM attempts
GROUP BY order_id
```

`tries` gồm cả lần thử thất bại; `paid` chỉ gồm tiền PAID. Không tự dùng `MAX(amount)` thay tổng: quy tắc đang yêu cầu cộng những lần thu hợp lệ, không chọn một lần theo giá trị lớn nhất.

Nhánh hoàn tiền, **sau khi kiểm tra xung đột đạt yêu cầu**:

```sql
SELECT order_id, SUM(amount) AS returned
FROM (
  SELECT DISTINCT refund_id, order_id, amount
  FROM in_scope
) AS unique_refunds
GROUP BY order_id
```

Ở đây, `DISTINCT` áp dụng lên bộ có định danh khoản hoàn, không áp dụng riêng lên số tiền. Khi bất biến đã đúng, mỗi `refund_id` còn đúng một dòng, kể cả có nhiều sự kiện báo cùng khoản hoàn.

Cả hai nhánh sau tổng hợp đều có khóa `order_id`. Nối hai nhánh này vào tập mã cần đối soát không còn tạo tích số giữa hai bảng chi tiết.

### 3.4. Giữ đủ mã và phân biệt thiếu với bằng 0

Tập mã của bộ mẫu là hợp của `orders` và `statement`, không chỉ là các đơn đã thu tiền:

- Bắt đầu từ `attempts` sẽ bỏ D3 chưa có lần thử.
- Chỉ bắt đầu từ `orders` sẽ bỏ D9 chỉ có trên bảng kê.
- Dùng INNER JOIN với bảng kê sẽ bỏ D4 đang thiếu bảng kê.

Dùng LEFT JOIN từ tập mã chung. Chỉ thay NULL bằng 0 ở các tổng nội bộ khi không có giao dịch tương ứng. Giữ `external_net` là NULL khi chưa có bảng kê để không đánh đồng “chưa có dữ liệu đối tác” với “đối tác xác nhận ròng bằng 0”.

Công thức:

```text
internal_net = paid - returned
delta        = internal_net - external_net
```

Để lượng hóa mã thiếu ở một phía trong bài, quy ước riêng khi tính `delta`: phía đối tác chưa có dòng được tạm tính là 0. Cột lý do vẫn phải báo thiếu dữ liệu, không coi `delta = 0` là đã khớp.

## 4. Thực hành: tổng hợp và đối soát Minh An

### 4.1. Dữ liệu và yêu cầu

Dùng dữ liệu giả lập bên dưới. Tiền bằng VND nguyên, không phí. Bảng kê là cùng một bản cho cả hai lần chạy; chỉ cửa sổ nhận thông báo hoàn thay đổi.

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

Thực hiện trên bản dữ liệu giả lập bằng truy vấn chỉ đọc:

1. Tìm `event_id` nhận lặp bằng GROUP BY và HAVING. Giải thích vì sao chưa thể kết luận đó là khoản hoàn thêm.
2. Đếm dòng khi nối trực tiếp đơn, lần thử và thông báo; chỉ ra phần phình dòng của D1.
3. Tạo tổng thu và tổng hoàn độc lập trước khi nối.
4. Lập bảng năm mã D1, D2, D3, D4, D9 cho hai mốc nhận: 00:00 và 08:00 ngày 01/07/2026.
5. Nêu chênh lệch, lý do và bên xử lý. Phân biệt khoản phát sinh đúng kỳ nhưng đến muộn với khoản phát sinh sau kỳ.

**Hai kiểm thử độc lập, không cộng dồn:** mỗi lần chỉ thay bản E1 nhận lúc 10:02 trong dữ liệu gốc.

- X3: đổi `event_id` thành E4 và `order_id` thành D2, giữ R1 và số tiền 100.000.
- X5: chỉ đổi `event_id` thành E4, giữ toàn bộ dữ kiện của R1.

Dự đoán ca nào được xuất bảng số tiền, ca nào phải dừng, và mã đơn cần xác minh.

## 5. Tự đối chiếu: truy vấn tổng hợp trước khi nối

Nối phần SQL sau vào khối WITH ở mục 4.1. Chạy lần đầu với `received_cutoff = '2026-07-01 00:00'`. Lần bổ sung chỉ đổi giá trị này thành `'2026-07-01 08:00'`.

Mẫu dùng chuỗi ISO có cùng định dạng và cùng múi giờ Việt Nam nên thứ tự chuỗi trùng thứ tự thời gian trong bộ dữ liệu này. Khi triển khai, dùng kiểu thời gian và quy tắc múi giờ đã thống nhất với hệ quản trị dữ liệu; không so sánh chuỗi thời gian tùy ý từ nhiều định dạng.

```sql
, params(business_cutoff, received_cutoff) AS (
  VALUES ('2026-07-01 00:00', '2026-07-01 00:00')
), in_scope AS (
  SELECT e.*
  FROM refund_events e
  CROSS JOIN params p
  WHERE e.occurred_at < p.business_cutoff
    AND e.received_at < p.received_cutoff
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
           WHEN c.paid - COALESCE(r.returned, 0) <> s.net
             THEN 'MISMATCH'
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
ORDER BY order_id
```

### Cách đọc hàng rào xung đột

`WHERE NOT EXISTS` chặn **toàn bộ bảng số tiền**, không chỉ bỏ các đơn đang lỗi. Nhánh cuối chỉ xuất danh sách đơn cần xác minh với lý do REFUND_CONFLICT và các cột số để trống.

Các CTE tổng hợp không có quyền giải quyết mâu thuẫn. Dù hệ quản trị có tính toán trung gian, đầu ra số tiền vẫn không được phát hành khi có xung đột. Trong quy trình vận hành, cũng phải chặn bước phát hành ở cấp tác vụ, lưu bằng chứng và chỉ chạy lại sau khi dữ liệu đã được xác minh.

## 6. Đếm dòng để chứng minh phép nối an toàn

### 6.1. Phân biệt “nhận lặp” và “xung đột”

Giữ các CTE bên trên, thay câu SELECT cuối bằng:

```sql
SELECT event_id, COUNT(*) AS received_rows
FROM in_scope
GROUP BY event_id
HAVING COUNT(*) > 1
```

Ở cả hai lần chốt, E1 có hai dòng nhận. Tuy nhiên `bad_events` và `bad_refunds` đều rỗng ở dữ liệu gốc. Có lặp thông báo nhưng không có mâu thuẫn.

Để kiểm tra trùng khoản hoàn theo mọi thông báo:

```sql
SELECT refund_id, COUNT(*) AS notice_rows
FROM in_scope
GROUP BY refund_id
HAVING COUNT(*) > 1
```

R1 có hai thông báo trong dữ liệu gốc. Trong X5, hai mã E1 và E4 vẫn cùng báo R1, nên cũng không phải hai khoản hoàn.

### 6.2. Số dòng tại các lớp

Với dữ liệu gốc:

| Lớp dữ liệu | Lần đầu, trước 00:00 | Bổ sung, trước 08:00 |
|---|---:|---:|
| `orders` | 4 | 4 |
| `attempts` | 4 | 4 |
| `in_scope` | 3 | 4 |
| `unique_refunds` | 2 | 3 |
| `collected` | 3 | 3 |
| `refunded` | 1 | 2 |
| `ids` | 5 | 5 |

D1 có một dòng trong `collected` với `tries = 2, paid = 900000`, và một dòng trong `refunded` với `returned = 200000`. Số dòng đã giảm vì thay đổi mức hạt có chủ đích, không phải vì mất một khoản hoàn.

Giữ các CTE ở lời giải, thay SELECT cuối bằng phép đo sau:

```sql
SELECT '01_ids' AS stage, COUNT(*) AS row_count
FROM ids
UNION ALL
SELECT '02_join_orders', COUNT(*)
FROM ids i
LEFT JOIN orders o ON i.order_id = o.order_id
UNION ALL
SELECT '03_join_collected', COUNT(*)
FROM ids i
LEFT JOIN orders o ON i.order_id = o.order_id
LEFT JOIN collected c ON i.order_id = c.order_id
UNION ALL
SELECT '04_join_refunded', COUNT(*)
FROM ids i
LEFT JOIN orders o ON i.order_id = o.order_id
LEFT JOIN collected c ON i.order_id = c.order_id
LEFT JOIN refunded r ON i.order_id = r.order_id
UNION ALL
SELECT '05_join_statement', COUNT(*)
FROM ids i
LEFT JOIN orders o ON i.order_id = o.order_id
LEFT JOIN collected c ON i.order_id = c.order_id
LEFT JOIN refunded r ON i.order_id = r.order_id
LEFT JOIN statement s ON i.order_id = s.order_id
ORDER BY stage
```

Cả năm giai đoạn đều phải có **5 dòng** ở cả hai mốc. Nếu số dòng tăng, ít nhất một tập bên phải chưa duy nhất theo `order_id`. Nếu dùng LEFT JOIN mà số dòng giảm, hãy tìm điều kiện WHERE loại những dòng không khớp.

Để thấy lỗi ở cách nối chi tiết, cũng giữ các CTE nhưng dùng:

```sql
SELECT o.order_id, COUNT(*) AS joined_rows
FROM orders o
LEFT JOIN attempts a ON o.order_id = a.order_id
LEFT JOIN in_scope e ON o.order_id = e.order_id
GROUP BY o.order_id
ORDER BY o.order_id
```

Kết quả là D1 = 6, D2 = 1, D3 = 1, D4 = 1, tổng 9 dòng ở cả hai mốc. E3 đến muộn thay dòng NULL ở nhánh hoàn của D2 bằng một dòng thật, nên tổng số dòng không tăng. **Số dòng không đổi không chứng minh dữ liệu không đổi**; phải kiểm tra cả khóa và tổng tiền.

## 7. Kết quả hai lần chốt

Đơn vị: VND. Ký hiệu “—” là NULL, tức chưa có dòng bảng kê, không phải đối tác xác nhận số 0.

### 7.1. Lần đầu: chỉ nhận dữ liệu trước 00:00 ngày 01/07/2026

| Mã đơn | Số lần thử | Đã thu | Đã hoàn | Ròng nội bộ | Ròng đối tác | Chênh lệch | Lý do |
|---|---:|---:|---:|---:|---:|---:|---|
| D1 | 2 | 900.000 | 200.000 | 700.000 | 700.000 | 0 | MATCH |
| D2 | 1 | 500.000 | 0 | 500.000 | 440.000 | +60.000 | MISMATCH |
| D3 | 0 | 0 | 0 | 0 | — | 0 | NO_ATTEMPT |
| D4 | 1 | 200.000 | 0 | 200.000 | — | +200.000 | MISSING_STATEMENT |
| D9 | 0 | 0 | 0 | 0 | 80.000 | −80.000 | EXTERNAL_ONLY |

Tổng tiền đã thu là 1.600.000, tổng hoàn được biết là 200.000, ròng nội bộ là 1.400.000. Tổng bảng kê là 1.220.000, nên tổng chênh theo quy ước là **+180.000**.

### 7.2. Bổ sung: nhận thêm dữ liệu trước 08:00 ngày 01/07/2026

| Mã đơn | Số lần thử | Đã thu | Đã hoàn | Ròng nội bộ | Ròng đối tác | Chênh lệch | Lý do |
|---|---:|---:|---:|---:|---:|---:|---|
| D1 | 2 | 900.000 | 200.000 | 700.000 | 700.000 | 0 | MATCH |
| D2 | 1 | 500.000 | 50.000 | 450.000 | 440.000 | +10.000 | MISMATCH |
| D3 | 0 | 0 | 0 | 0 | — | 0 | NO_ATTEMPT |
| D4 | 1 | 200.000 | 0 | 200.000 | — | +200.000 | MISSING_STATEMENT |
| D9 | 0 | 0 | 0 | 0 | 80.000 | −80.000 | EXTERNAL_ONLY |

Tổng tiền đã thu vẫn là 1.600.000. Tổng hoàn tăng lên 250.000, ròng nội bộ còn 1.350.000; tổng chênh còn **+130.000**.

E3 giải thích được 50.000 trong chênh lệch ban đầu của D2, không giải thích được 10.000 còn lại. Không được coi D2 đã khớp chỉ vì đã nhận một khoản hoàn đến muộn. Bộ mẫu không có phí nên cũng không tự gán 10.000 này thành phí.

### 7.3. Kết quả hai kiểm thử độc lập

| Ca | Kiểm tra phát hiện vấn đề | Đơn cần xác minh | Có phát hành bảng số tiền không? |
|---|---|---|---|
| X3 | R1 gắn cả D1 và D2; chỉ kiểm tra event_id sẽ bỏ sót vì E4 là mã mới | D1 và D2 | Không |
| X5 | E1 và E4 cùng mô tả đúng một R1, không mâu thuẫn | Không có | Có, giống dữ liệu gốc tại từng mốc |

Với X3, trả D1 và D2 có lý do REFUND_CONFLICT, mọi cột số NULL. Gửi cả hai phiên bản cho bên quản lý hoàn tiền xác minh theo quy trình đã được phê duyệt, lưu quyết định rồi chạy lại cùng mốc chốt. Không chọn tùy ý bản đến sau.

X5 vẫn chỉ cộng R1 một lần. Hai khoản thật R1 và R2 vẫn cộng thành 200.000 dù có cùng giá trị.

## 8. Từ bảng SQL sang đầu việc nghiệp vụ

| Mã | Diễn giải đúng | Bên xử lý chính và bằng chứng cần xem |
|---|---|---|
| D1 | Khớp sau khi loại thông báo lặp, không loại khoản hoàn thật | Nhóm đối soát lưu truy vết A1, A2, R1, R2 và quy tắc tính |
| D2 | Đến muộn giải thích 50.000; sau bổ sung vẫn lệch 10.000 | Kế toán/đối soát cùng bên thanh toán kiểm tra giao dịch thu, R3 và dòng bảng kê; chưa tự điều chỉnh |
| D3 | Chưa có lần thử; delta bằng 0 không phải bằng chứng đã khớp | Vận hành bán hàng/thanh toán xác minh đơn chưa thanh toán, bị hủy hay thiếu dữ liệu lần thử |
| D4 | Có thu 200.000 nhưng thiếu dòng bảng kê | Bên phụ trách nhập bảng kê kiểm tra phạm vi xuất, ánh xạ mã đơn và tình trạng đối soát với đối tác |
| D9 | Đối tác ghi nhận 80.000 nhưng không có đơn nội bộ | Nhóm tích hợp dữ liệu cùng đối soát xác minh mã đơn, nguồn phát sinh và ánh xạ; không tự tạo đơn để làm khớp |
| Đơn bị REFUND_CONFLICT | Dữ liệu không đủ nhất quán để xuất bảng số tiền | Bên quản lý hoàn tiền xác minh các phiên bản; nhóm tích hợp lưu nguyên thông báo và dấu thời gian |

Một cột `reason` chỉ thể hiện lý do ưu tiên trong CASE. Chẳng hạn D3 còn thiếu cả bảng kê nhưng được gắn NO_ATTEMPT trước. Nếu quy trình cần nhiều lỗi cho mỗi đơn, thiết kế danh sách kiểm tra riêng, không giả định một nhãn đã diễn tả mọi vấn đề.

Bàn giao đối soát cần lưu: kỳ nghiệp vụ, mốc nhận dữ liệu, bản bảng kê, phiên bản truy vấn, số dòng qua từng lớp và danh sách ngoại lệ. Hai lần chạy khác mốc nhận là hai phiên bản kết quả; không ghi đè bản đầu rồi làm mất dấu nguyên nhân thay đổi.

## 9. Tiêu chí nghiệm thu và lỗi cần tránh

Có thể dùng các tiêu chí sau để nghiệm thu yêu cầu với kỹ thuật và người dùng nghiệp vụ:

- Khi cùng sự kiện được gửi lại đúng nội dung, số tiền không tăng.
- Khi một khoản hoàn có thêm mã sự kiện nhưng không mâu thuẫn, số tiền không tăng.
- Khi có hai khoản hoàn khác nhau cùng số tiền, cả hai đều được cộng.
- Khi có nhiều lần thử, chỉ PAID làm tăng tiền thu; số lần thử vẫn phản ánh cả FAILED.
- Khi E3 đến trong cửa sổ bổ sung, chỉ D2 thay đổi về tiền; kỳ nghiệp vụ giữ nguyên.
- Khi có xung đột trong phạm vi đã nhận, không xuất bất kỳ dòng số tiền nào; trả đủ đơn liên quan.
- Kết quả dữ liệu gốc có đúng năm mã; mỗi phép LEFT JOIN sau tổng hợp vẫn giữ năm dòng.
- D3, D4 và D9 không bị mất vì điều kiện nối hoặc điều kiện lọc.
- Tổng chênh là +180.000 ở lần đầu và +130.000 ở lần bổ sung, nhưng vẫn phải xử lý từng ngoại lệ thay vì chỉ nhìn tổng.

**Ghi nhớ:** chuẩn hóa theo định danh nghiệp vụ, cộng riêng ở từng nhánh, rồi mới nối ở cùng mức hạt. SQL đúng phải bảo toàn cả số tiền lẫn ý nghĩa của những dòng chưa khớp.

