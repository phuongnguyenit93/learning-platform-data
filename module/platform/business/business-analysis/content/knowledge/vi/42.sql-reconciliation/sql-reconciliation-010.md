# Đối chiếu giao dịch thiếu, thừa và lệch tiền giữa hai nguồn

## Mục tiêu

Trong Business Analysis, đối soát không chỉ là viết một phép nối SQL. BA cần thống nhất “một giao dịch” là gì, tiền nào được tính, chốt theo thời gian nào và ai có trách nhiệm xử lý ngoại lệ. Một truy vấn chạy thành công vẫn có thể sai nghiệp vụ nếu cộng một khoản hoàn hai lần hoặc bỏ mất mã chỉ có ở một nguồn.

Sau bài này, bạn có thể:

- Đưa hai nguồn về cùng cấp dữ liệu: một dòng cho mỗi đơn hàng.
- Phân biệt thiếu bản ghi, bản ghi chỉ có ở nguồn còn lại và lệch số tiền.
- Ngăn nhân dòng khi nối, phân biệt thông báo gửi lại với khoản hoàn thật.
- Đối soát hai lần nhận dữ liệu mà vẫn giữ nguyên kỳ nghiệp vụ.
- Chuyển kết quả thành danh sách tra soát có người xử lý và điều kiện nghiệm thu.

## 1. Thỏa thuận nghiệp vụ trước khi so sánh

### 1.1. Chọn cấp dữ liệu và khóa đúng

| Dữ liệu | Một dòng đại diện cho | Khóa và quy tắc cần giữ |
|---|---|---|
| Đơn hàng | Một đơn | `order_id` duy nhất |
| Lần thử thanh toán | Một lần thử, không nhất thiết thu được tiền | `attempt_id` duy nhất; chỉ trạng thái `PAID` đóng góp tiền |
| Thông báo hoàn tiền | Một thông báo, có thể được gửi lại | `event_id` xác định một nội dung nghiệp vụ bất biến |
| Khoản hoàn thật | Một nghĩa vụ hoàn đã thực hiện | `refund_id` thuộc đúng một đơn và một số tiền |
| Bảng kê đối tác | Số ròng đối tác của một đơn | Tối đa một dòng cho mỗi `order_id` trong bài |

Nhiều lần thử không đồng nghĩa nhiều lần thu. Nhiều thông báo không đồng nghĩa nhiều khoản hoàn. Ngược lại, hai khoản hoàn khác mã vẫn là hai khoản thật dù số tiền bằng nhau.

Ví dụ riêng về gửi trùng: đơn 900.000 đồng có hai khoản hoàn thật 300.000 và 200.000 đồng. Yêu cầu của khoản thứ hai được gửi lại nhưng vẫn nhận diện là cùng khoản hoàn. Tổng hoàn là 500.000 đồng, ròng là 400.000 đồng, không phải 200.000 đồng. Để kiểm tra SQL trong tình huống ở phần 4, ta dùng một bộ dữ liệu khác: D1 hoàn hai khoản **100.000 đồng**; không cộng dữ kiện của hai ví dụ vào nhau.

### 1.2. Chốt công thức và quy ước

Trong bài, mọi số tiền là VND nguyên, dương ở các giao dịch đầu vào, không phí, và các khoản hoàn đều thành công:

```text
Tiền thu của đơn = tổng amount của các lần thử PAID
Tiền hoàn của đơn = tổng amount của các refund_id hợp lệ, mỗi khoản một lần
Ròng nội bộ = tiền thu − tiền hoàn
Chênh lệch = ròng nội bộ − ròng đối tác
```

- Chênh lệch dương: nội bộ ghi nhận ròng cao hơn đối tác.
- Chênh lệch âm: nội bộ ghi nhận ròng thấp hơn đối tác.
- Chênh lệch bằng 0 chưa đủ kết luận khớp nếu một nguồn không có bản ghi.
- Không dùng số thực gần đúng cho tiền. Với dữ liệu thực tế, chọn kiểu số nguyên đủ lớn hoặc kiểu thập phân chính xác theo đơn vị tiền.

Phải kiểm tra dữ liệu đầu vào trước khi tính: khóa bắt buộc, tiền nguyên dương, trạng thái hợp lệ và khóa đơn không mồ côi. Mẫu bài đã cho các trường có giá trị và các giao dịch hợp lệ về số tiền. Truy vấn mẫu tập trung vào tính duy nhất, xung đột và đối soát, không thay thế toàn bộ kiểm tra chất lượng dữ liệu trong hệ thống thật.

### 1.3. Phân biệt thiếu bản ghi với giá trị bằng không

Không có dòng bảng kê khác với có dòng bảng kê mang số ròng 0. Vì vậy:

- Dùng sự tồn tại của khóa nguồn để phân loại thiếu/thừa.
- Giữ `external_net` là `NULL` nếu không có dòng đối tác.
- Có thể tạm coi phần tiền không có ở một nguồn là 0 để lượng hóa chênh lệch, nhưng phải giữ cờ ngoại lệ. Đây không phải bằng chứng đối tác xác nhận số 0.

“Thừa” ở đây chỉ là mã có ở một nguồn nhưng không có ở nguồn còn lại. Chưa được kết luận thu thừa hoặc gian lận khi chưa xác minh.

## 2. Trình tự đối soát an toàn

```text
Xác định kỳ nghiệp vụ và cửa sổ nhận dữ liệu
    → kiểm tra khóa, tiền và xung đột
    → chuẩn hóa từng nguồn về một dòng/đơn
    → lấy hợp tất cả mã cần đối chiếu
    → nối các bảng đã chuẩn hóa
    → tính ròng, chênh lệch và lý do
    → giao ngoại lệ, lưu bằng chứng, chạy lại có phiên bản
```

### 2.1. Hai loại thời gian không được đánh đồng

- `occurred_at`: thời điểm nghiệp vụ phát sinh, quyết định khoản hoàn thuộc kỳ nào.
- `received_at`: thời điểm hệ thống nhận dữ liệu, quyết định lần chạy nào đã biết khoản hoàn đó.

Dùng điều kiện nhỏ hơn mốc kết thúc, không dùng “đến 23:59” vì dễ bỏ mất phần giây cuối ngày. Trong bài, tất cả thời điểm đều là giờ Việt Nam; SQL biểu diễn bằng `TIMESTAMP` không kèm múi giờ và được hiểu theo quy ước này. Khi triển khai với dữ liệu UTC hoặc nhiều múi giờ, phải chuyển các mốc về cùng hệ quy chiếu trước khi lọc.

Một khoản hoàn phát sinh trước giờ chốt nhưng đến muộn chỉ xuất hiện ở bản đối soát bổ sung. Không sửa thời điểm phát sinh để ép nó sang kỳ khác.

### 2.2. Kiểm tra xung đột trước khi khử trùng

Trong phạm vi dữ liệu đã nhận của mỗi lần chốt:

1. Một `event_id` chỉ gắn với đúng một bộ `refund_id, order_id, amount, occurred_at`. Khác `received_at` khi gửi lại là hợp lệ.
2. Một `refund_id` chỉ gắn với đúng một `order_id` và một `amount`, kể cả khi được báo bằng nhiều `event_id`.
3. Nếu có xung đột, báo **mọi đơn liên quan**, dừng phát hành toàn bộ bảng đối soát có số tiền cho tới khi xác minh.

Không dùng “bản đến sau thắng”, `MAX(amount)` hoặc `DISTINCT` để che xung đột. Chỉ sau khi vượt qua kiểm tra mới được gộp thông báo về khoản hoàn thật.

### 2.3. Chống nhân dòng bằng cách tổng hợp trước khi nối

Nếu một đơn có hai lần thử và ba thông báo hoàn, nối trực tiếp theo `order_id` tạo 2 × 3 = 6 dòng. Tổng tiền ở cả hai bên có thể bị nhân lên.

Không sửa bằng `SUM(DISTINCT amount)`: hai khoản hoàn thật cùng giá trị sẽ bị gộp nhầm. Khử trùng theo nhận diện nghiệp vụ, rồi mới `SUM`.

Đích cần đạt trước phép nối cuối:

- `collected`: một dòng/đơn, giữ số lần thử và tổng tiền `PAID`.
- `refunded`: một dòng/đơn, tổng các khoản hoàn thật.
- `statement`: một dòng/đơn theo hợp đồng dữ liệu.

Lấy `orders UNION statement` làm tập mã đối chiếu để không mất đơn chưa có lần thử và mã chỉ có ở đối tác. Với bộ mẫu, mọi giao dịch nội bộ đều thuộc đơn đã biết. Trong hệ thống thật, nếu không bảo đảm điều đó, phải kiểm tra mã mồ côi hoặc bổ sung mã từ nguồn giao dịch vào tập đối chiếu; không âm thầm loại chúng.

## 3. Phân loại kết quả và hành động

| Lý do | Điều kiện trong bài | Cần làm gì |
|---|---|---|
| `MATCH` | Có dữ liệu hai bên, ròng bằng nhau | Ghi nhận khớp trong phạm vi lần chạy |
| `MISMATCH` | Có dữ liệu hai bên, ròng khác nhau | Đối chiếu giao dịch gốc, hoàn tiền và quy tắc lập bảng kê |
| `NO_ATTEMPT` | Có đơn nhưng chưa có lần thử thanh toán | Kiểm tra đơn hủy/chưa thanh toán hay thiếu dữ liệu |
| `MISSING_STATEMENT` | Có đơn và lần thử nhưng không có dòng đối tác | Kiểm tra lô bảng kê, ánh xạ mã và dữ liệu thiếu |
| `EXTERNAL_ONLY` | Có dòng đối tác nhưng không có đơn nội bộ | Tra mã gốc và nguồn phát sinh trước khi ghi nhận điều chỉnh |
| `REFUND_CONFLICT` | Nội dung sự kiện/khoản hoàn mâu thuẫn | Dừng phát hành bảng tiền, xác minh dữ liệu hoàn tiền |

Một đơn có thể có nhiều vấn đề. Truy vấn bài học chọn một lý do chính theo thứ tự: chỉ đối tác → chưa có lần thử → thiếu bảng kê → lệch tiền → khớp. Vì thế D3 có cả tình trạng chưa có lần thử và không có bảng kê nhưng lý do chính là `NO_ATTEMPT`. Khi vận hành, có thể giữ thêm các cờ độc lập để không mất thông tin.

## 4. Thực hành: cửa hàng Minh An, kỳ ngày 30/06/2026

### Dữ kiện

Chốt nghiệp vụ phát sinh **trước 00:00 ngày 01/07/2026**, giờ Việt Nam.

- Lần đầu: chỉ dùng dữ liệu nhận **trước 00:00 ngày 01/07/2026**.
- Lần bổ sung: nhận thêm dữ liệu **trước 08:00 cùng ngày**, không thay đổi kỳ nghiệp vụ.
- Mỗi `order_id` là một đơn, mỗi `attempt_id` là một lần thử. Mọi lần thử đều trước giờ chốt; chỉ `PAID` được tính tiền.
- Mỗi `refund_id` là một khoản hoàn thật, các khoản hoàn đều thành công.
- Một sự kiện có thể được gửi lại nguyên mã. Nội dung bất biến và quy tắc xung đột áp dụng như phần 2.
- Bảng kê có tối đa một dòng/đơn. Tiền VND nguyên, không phí; các trường mẫu đều có giá trị.

| Đơn | Giá trị đơn | Các lần thử |
|---|---:|---|
| D1 | 900.000 | A1: FAILED 900.000; A2: PAID 900.000 |
| D2 | 500.000 | A3: PAID 500.000 |
| D3 | 300.000 | Chưa có |
| D4 | 200.000 | A4: PAID 200.000 |

| Sự kiện | Khoản hoàn | Đơn | Tiền hoàn | Phát sinh | Nhận |
|---|---|---|---:|---|---|
| E1 | R1 | D1 | 100.000 | 30/06 10:00 | 30/06 10:01 |
| E1 | R1 | D1 | 100.000 | 30/06 10:00 | 30/06 10:02 |
| E2 | R2 | D1 | 100.000 | 30/06 11:00 | 30/06 11:01 |
| E3 | R3 | D2 | 50.000 | 30/06 23:58 | 01/07 07:00 |

Tất cả thời điểm trong bảng thuộc năm 2026. Ròng đối tác: D1 = 700.000; D2 = 440.000; D9 = 80.000. Không có dòng bảng kê cho D3 và D4.

### Yêu cầu tự làm

1. Viết truy vấn chỉ đọc trả đủ năm mã D1, D2, D3, D4, D9 cho cả hai mốc nhận dữ liệu.
2. Kiểm tra mã lặp bằng `GROUP BY ... HAVING`. Phân biệt lặp hợp lệ và xung đột.
3. Đếm số dòng sau từng phép nối, giải thích vì sao số tiền không bị nhân.
4. Trả số lần thử, tiền thu, tiền hoàn, ròng nội bộ, ròng đối tác, chênh lệch và lý do.
5. Giải thích từng ngoại lệ, đề xuất người xử lý và bằng chứng cần thu thập.
6. Thử riêng từng biến thể dưới đây; mỗi ca chỉ thay dòng E1 nhận lúc 10:02 của dữ liệu gốc. Không cộng dồn các ca.

| Ca | Thay đổi độc lập |
|---|---|
| X1 | Đổi tiền thành 120.000 |
| X2 | Giữ tiền 100.000, đổi đơn thành D2 |
| X3 | Đổi mã sự kiện thành E4 và đơn thành D2, vẫn giữ R1 |
| X4 | Chỉ đổi thời điểm phát sinh thành 30/06 10:01 |
| X5 | Chỉ đổi mã sự kiện thành E4, giữ nguyên toàn bộ dữ kiện của R1 |

Với mỗi ca, ghi toàn bộ mã đơn phải tra soát và cho biết dữ liệu có đủ điều kiện phát hành bảng đối soát hay đang bị chặn.

---

## 5. Tự đối chiếu: truy vấn tham khảo

Truy vấn dưới dùng cú pháp CTE và `VALUES` theo PostgreSQL, không sửa dữ liệu. Mốc nhận đang là 08:00 cho lần bổ sung. Chạy lần đầu bằng cách đổi **chỉ** `received_end` thành `TIMESTAMP '2026-07-01 00:00'`; giữ nguyên `business_end`.

```sql
WITH
params(business_end, received_end) AS (
  VALUES (
    TIMESTAMP '2026-07-01 00:00',
    TIMESTAMP '2026-07-01 08:00'
  )
),
orders(order_id, amount) AS (
  VALUES ('D1',900000),('D2',500000),('D3',300000),('D4',200000)
),
attempts(attempt_id, order_id, state, amount) AS (
  VALUES ('A1','D1','FAILED',900000),
         ('A2','D1','PAID',900000),
         ('A3','D2','PAID',500000),
         ('A4','D4','PAID',200000)
),
refund_events(event_id, refund_id, order_id, amount,
              occurred_at, received_at) AS (
  VALUES
    ('E1','R1','D1',100000,
     TIMESTAMP '2026-06-30 10:00', TIMESTAMP '2026-06-30 10:01'),
    ('E1','R1','D1',100000,
     TIMESTAMP '2026-06-30 10:00', TIMESTAMP '2026-06-30 10:02'),
    ('E2','R2','D1',100000,
     TIMESTAMP '2026-06-30 11:00', TIMESTAMP '2026-06-30 11:01'),
    ('E3','R3','D2',50000,
     TIMESTAMP '2026-06-30 23:58', TIMESTAMP '2026-07-01 07:00')
),
statement(order_id, net) AS (
  VALUES ('D1',700000),('D2',440000),('D9',80000)
),
in_scope AS (
  SELECT r.*
  FROM refund_events r
  CROSS JOIN params p
  WHERE r.occurred_at < p.business_end
    AND r.received_at < p.received_end
),
bad_events AS (
  SELECT event_id
  FROM in_scope
  GROUP BY event_id
  HAVING COUNT(DISTINCT refund_id) > 1
      OR COUNT(DISTINCT order_id) > 1
      OR COUNT(DISTINCT amount) > 1
      OR COUNT(DISTINCT occurred_at) > 1
),
bad_refunds AS (
  SELECT refund_id
  FROM in_scope
  GROUP BY refund_id
  HAVING COUNT(DISTINCT order_id) > 1
      OR COUNT(DISTINCT amount) > 1
),
blocked_orders AS (
  SELECT DISTINCT order_id
  FROM in_scope
  WHERE event_id IN (SELECT event_id FROM bad_events)
     OR refund_id IN (SELECT refund_id FROM bad_refunds)
),
collected AS (
  SELECT order_id,
         COUNT(*) AS tries,
         SUM(CASE WHEN state = 'PAID' THEN amount ELSE 0 END) AS paid
  FROM attempts
  GROUP BY order_id
),
unique_refunds AS (
  SELECT DISTINCT refund_id, order_id, amount
  FROM in_scope
),
refunded AS (
  SELECT order_id, SUM(amount) AS returned
  FROM unique_refunds
  GROUP BY order_id
),
ids AS (
  SELECT order_id FROM orders
  UNION
  SELECT order_id FROM statement
),
balance AS (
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
ORDER BY order_id;
```

Điểm quan trọng:

- `COUNT(*)` trong `collected` đếm cả lần thử thất bại; chỉ nhánh `PAID` đóng góp tiền.
- `unique_refunds` nhận diện khoản hoàn bằng mã và nội dung đã kiểm tra, không khử trùng theo số tiền.
- `bad_events` kiểm tra tính bất biến của thông báo; `bad_refunds` phát hiện cùng khoản hoàn bị gắn sang đơn/số tiền khác ngay cả với mã sự kiện mới.
- `WHERE NOT EXISTS` là cổng chặn toàn cục: có bất kỳ xung đột nào thì không trả bảng số tiền cho các đơn còn lại. Đầu ra chỉ gồm đơn liên quan, số liệu để `NULL`, lý do `REFUND_CONFLICT`.
- Đầu vào đã giả định không có `NULL`. Nếu triển khai trên dữ liệu chưa được kiểm tra, phải kiểm tra trường bắt buộc trước; `COUNT(DISTINCT ...)` không tính `NULL`.

### Kiểm tra mã lặp và số dòng

Để chạy các kiểm tra sau, giữ cùng khối `WITH` ở trên và **thay câu SELECT cuối** bằng từng truy vấn. Mỗi lần chạy chỉ dùng một câu SELECT cuối.

Tìm mã sự kiện nhận nhiều lần:

```sql
SELECT event_id, COUNT(*) AS received_rows
FROM in_scope
GROUP BY event_id
HAVING COUNT(*) > 1;
```

Với dữ liệu gốc ở cả hai mốc, E1 có hai dòng. Đây chỉ là ứng viên cần kiểm tra, không phải kết luận xung đột. Hai bản E1 gốc khác giờ nhận nhưng cùng nội dung nên được phép gộp.

Kiểm tra nhiều dòng cùng báo một khoản hoàn:

```sql
SELECT refund_id, COUNT(*) AS received_rows,
       COUNT(DISTINCT event_id) AS event_codes
FROM in_scope
GROUP BY refund_id
HAVING COUNT(*) > 1;
```

R1 có hai dòng nhưng một mã sự kiện trong dữ liệu gốc. Với X5, R1 có hai mã sự kiện nhưng vẫn cùng đơn, cùng tiền, nên vẫn chỉ là một khoản hoàn.

Kiểm tra giả định bảng kê không lặp:

```sql
SELECT order_id, COUNT(*) AS statement_rows
FROM statement
GROUP BY order_id
HAVING COUNT(*) > 1;
```

Kết quả mẫu rỗng. Tương tự, kiểm tra `orders.order_id` và `attempts.attempt_id` bằng cùng mẫu `GROUP BY ... HAVING COUNT(*) > 1`. Không tự cộng các dòng bảng kê lặp khi chưa biết đó là dòng chi tiết hợp lệ hay lỗi gửi trùng.

Đếm sau từng phép nối cuối:

```sql
SELECT '0_ids' AS step, COUNT(*) AS row_count FROM ids
UNION ALL
SELECT '1_orders', COUNT(*)
FROM ids i LEFT JOIN orders o ON i.order_id = o.order_id
UNION ALL
SELECT '2_collected', COUNT(*)
FROM ids i
LEFT JOIN orders o ON i.order_id = o.order_id
LEFT JOIN collected c ON i.order_id = c.order_id
UNION ALL
SELECT '3_refunded', COUNT(*)
FROM ids i
LEFT JOIN orders o ON i.order_id = o.order_id
LEFT JOIN collected c ON i.order_id = c.order_id
LEFT JOIN refunded r ON i.order_id = r.order_id
UNION ALL
SELECT '4_statement', COUNT(*)
FROM ids i
LEFT JOIN orders o ON i.order_id = o.order_id
LEFT JOIN collected c ON i.order_id = c.order_id
LEFT JOIN refunded r ON i.order_id = r.order_id
LEFT JOIN statement s ON i.order_id = s.order_id
ORDER BY step;
```

Tất cả các bước trên phải giữ **5 dòng** ở cả hai mốc. Các tập trung gian có kích thước:

| Tập dữ liệu | Lần đầu 00:00 | Bổ sung 08:00 |
|---|---:|---:|
| `in_scope`: thông báo trong phạm vi | 3 | 4 |
| `collected`: đơn có lần thử | 3 | 3 |
| `unique_refunds`: khoản hoàn thật | 2 | 3 |
| `refunded`: đơn có hoàn | 1 | 2 |
| `ids`, `balance`: mã đối chiếu | 5 | 5 |
| `blocked_orders` với dữ liệu gốc | 0 | 0 |

Để thấy lỗi nối thẳng, nếu bắt đầu từ `orders`, `LEFT JOIN attempts` tạo 5 dòng; nối tiếp `LEFT JOIN in_scope` theo đơn tạo 9 dòng ở cả hai mốc. Riêng D1 chiếm 6 dòng. Nối thêm bảng kê duy nhất theo đơn vẫn là 9 dòng. Số dòng cuối không đổi không chứng minh tiền đúng: sai lệch đã hình thành ở phép nối nhiều-nhiều trước đó.

## 6. Tự đối chiếu: kết quả và nguyên nhân

Dấu “—” dưới đây là không có dòng bảng kê, tương ứng `NULL`, không phải số 0 được đối tác xác nhận. Các cột tiền đều là VND.

### Lần đầu: nhận trước 00:00 ngày 01/07

| Mã | Lần thử | Thu | Hoàn | Ròng nội bộ | Ròng đối tác | Chênh lệch | Lý do |
|---|---:|---:|---:|---:|---:|---:|---|
| D1 | 2 | 900.000 | 200.000 | 700.000 | 700.000 | 0 | MATCH |
| D2 | 1 | 500.000 | 0 | 500.000 | 440.000 | +60.000 | MISMATCH |
| D3 | 0 | 0 | 0 | 0 | — | 0 | NO_ATTEMPT |
| D4 | 1 | 200.000 | 0 | 200.000 | — | +200.000 | MISSING_STATEMENT |
| D9 | 0 | 0 | 0 | 0 | 80.000 | −80.000 | EXTERNAL_ONLY |

Tổng thu 1.600.000; tổng hoàn 200.000; tổng ròng nội bộ 1.400.000; tổng ròng đối tác 1.220.000; tổng chênh **+180.000**.

### Lần bổ sung: nhận trước 08:00 ngày 01/07

| Mã | Lần thử | Thu | Hoàn | Ròng nội bộ | Ròng đối tác | Chênh lệch | Lý do |
|---|---:|---:|---:|---:|---:|---:|---|
| D1 | 2 | 900.000 | 200.000 | 700.000 | 700.000 | 0 | MATCH |
| D2 | 1 | 500.000 | 50.000 | 450.000 | 440.000 | +10.000 | MISMATCH |
| D3 | 0 | 0 | 0 | 0 | — | 0 | NO_ATTEMPT |
| D4 | 1 | 200.000 | 0 | 200.000 | — | +200.000 | MISSING_STATEMENT |
| D9 | 0 | 0 | 0 | 0 | 80.000 | −80.000 | EXTERNAL_ONLY |

Tổng thu vẫn 1.600.000; tổng hoàn 250.000; tổng ròng nội bộ 1.350.000; tổng ròng đối tác 1.220.000; tổng chênh **+130.000**.

Không đối soát chỉ bằng tổng: chênh dương và âm có thể bù nhau, trong khi từng đơn vẫn sai.

### Giải thích và phân công tra soát

| Mã | Nhận định có bằng chứng | Đầu mối đề xuất và việc cần làm |
|---|---|---|
| D1 | Hai khoản R1, R2 cùng 100.000; bản E1 gửi lại không tăng tiền hoàn. Hai nguồn khớp 700.000 | Nhóm thanh toán/hoàn tiền lưu quy tắc nhận diện và bằng chứng khử trùng |
| D2 | E3 thuộc kỳ 30/06 nhưng đến 07:00 ngày 01/07; giải thích 50.000 trong chênh 60.000 ban đầu. Còn 10.000 chưa được giải thích | Nhóm tích hợp điều tra dữ liệu đến muộn; kế toán phối hợp đầu mối đối tác xác minh phần 10.000 bằng chứng từ gốc |
| D3 | Có đơn nhưng chưa có lần thử. Không đủ bằng chứng để gọi là thu thiếu 300.000 | Vận hành đơn hàng xác minh đơn chưa thanh toán/hủy hay thiếu lần thử; không lấy giá trị đơn thay cho tiền đã thu |
| D4 | Có PAID 200.000, không có dòng bảng kê | Kế toán và đầu mối bảng kê kiểm tra lô, phạm vi ngày, ánh xạ mã; chưa kết luận đối tác nợ tiền |
| D9 | Đối tác ghi 80.000 cho mã không có trong danh sách đơn | Đầu mối đối tác và quản lý đơn truy chứng từ, kiểm tra mã sai hoặc thiếu đơn nội bộ; không tự tạo đơn để làm khớp |

Đây là phân công mẫu cho BA thỏa thuận với tổ chức, không phải khẳng định nguyên nhân gốc đã biết. BA làm rõ yêu cầu và điều phối bằng chứng; chủ hệ thống sửa dữ liệu tại nguồn theo quyết định được phê duyệt.

## 7. Tự đối chiếu: các biến thể xung đột

Các dòng được thay đều đã nhận trước cả hai mốc, nên kết luận về xung đột giống nhau ở lần đầu và lần bổ sung.

| Ca | Phát hiện | Đơn phải xác minh | Có được phát hành bảng số tiền? |
|---|---|---|---|
| X1 | E1 có hai số tiền; R1 cũng có hai số tiền | D1 | Không |
| X2 | E1/R1 gắn với hai đơn | D1, D2 | Không |
| X3 | E1 và E4 khác mã nhưng cùng R1 lại thuộc hai đơn | D1, D2 | Không |
| X4 | E1 có hai thời điểm phát sinh khác nhau | D1 | Không |
| X5 | E4 là thông báo khác mã nhưng vẫn mô tả cùng R1, cùng đơn, cùng tiền | Không có xung đột | Được tính như bản gốc ở mốc tương ứng |

Với X1–X4, truy vấn chỉ trả danh sách các đơn nêu trên, lý do `REFUND_CONFLICT`; mọi cột số là `NULL`. Không trả số tiền “tạm tính” cho D4, D9 hay đơn khác trong cùng bảng chốt.

X3 cho thấy vì sao chỉ kiểm tra trùng `event_id` là chưa đủ: E4 chưa xuất hiện trước đó, nhưng nội dung khoản R1 đã mâu thuẫn. X4 cho thấy thời điểm phát sinh thuộc nội dung bất biến của sự kiện, dù không làm thay đổi ngày nghiệp vụ.

X5 vẫn tính R1 một lần; R2 là khoản hoàn khác nên vẫn được cộng. Kết quả hai mốc bằng dữ liệu gốc tại mốc tương ứng. Chỉ thay giờ nhận trong cùng cửa sổ cũng không tạo xung đột; nếu dịch giờ nhận qua ranh giới cửa sổ thì có thể thay lần chạy nhìn thấy sự kiện.

“Được phát hành” ở đây là vượt cổng kiểm tra xung đột để lập bảng đối soát **có ngoại lệ**. Không đồng nghĩa mọi giao dịch đã khớp hoặc đủ điều kiện khóa sổ tài chính: D2, D3, D4, D9 vẫn cần xử lý theo quy trình.

Khi gặp xung đột, gửi cả các phiên bản cho bên quản lý hoàn tiền xác minh, lưu quyết định và bằng chứng, rồi chạy lại cùng mốc nghiệp vụ/nhận dữ liệu trên bộ dữ liệu đã được xác nhận. Không chọn tùy ý bản đến sau.

## 8. Hồ sơ bàn giao và tiêu chí nghiệm thu của BA

Một kết quả dùng được cần có cả truy vấn, bảng kết quả và hồ sơ ngoại lệ:

- Mã lần chạy, kỳ nghiệp vụ, mốc nhận, múi giờ và phiên bản truy vấn.
- Phiên bản/ảnh chụp dữ liệu nguồn, số dòng đầu vào, số mã lặp và số dòng sau từng phép nối.
- Bảng đủ năm mã cho hai mốc, giải thích phần thay đổi do E3.
- Danh sách ngoại lệ, đầu mối chịu trách nhiệm, bằng chứng cần có và trạng thái xử lý.
- Quyết định xử lý xung đột tại nguồn, không chỉ một con số đã chỉnh trong báo cáo.

Có thể chuyển thành các tiêu chí nghiệm thu sau:

1. **Không mất mã:** D3 xuất hiện dù chưa có lần thử; D9 xuất hiện dù chỉ có ở đối tác.
2. **Không nhân tiền:** D1 có hai lần thử, thu 900.000, hoàn 200.000, ròng 700.000 ở cả hai mốc.
3. **Đúng thời gian:** E3 không có ở lần đầu, có ở lần bổ sung; kỳ nghiệp vụ không đổi.
4. **Không che dữ liệu thiếu:** D3/D4 có ròng đối tác `NULL`; D3 không được gắn `MATCH` dù delta bằng 0.
5. **Đúng dấu và tổng:** D4 +200.000, D9 −80.000; tổng chênh lần đầu +180.000, bổ sung +130.000.
6. **Chặn xung đột toàn cục:** X1/X4 báo D1; X2/X3 báo D1 và D2; không có bảng tiền cho bất kỳ đơn nào cho tới khi xác minh.
7. **Gộp đúng nhận diện:** X5 không làm tăng tổng hoàn; không dùng `SUM(DISTINCT amount)` để thay nhận diện khoản hoàn.
8. **Truy vết được:** mọi lần chạy lại giữ mốc chốt rõ ràng, có phiên bản dữ liệu và không xóa dấu vết của lần trước.

Sau khi thay đổi quy trình, BA có thể theo dõi số ngoại lệ chưa giải quyết, thời gian giải quyết, tỷ lệ dữ liệu đến muộn và số xung đột bị chặn trước khi phát hành. So sánh các chỉ số ở cùng cửa sổ nhận dữ liệu để đánh giá giá trị thực, thay vì chỉ nhìn số dòng “khớp” tăng lên.

## Ghi nhớ

Đối soát đáng tin bắt đầu từ khóa nghiệp vụ và mốc chốt, không bắt đầu từ phép `JOIN`. Kiểm tra xung đột trước, tổng hợp về cùng cấp dữ liệu sau, giữ đủ mã ở hai nguồn, rồi mới so tiền và giao việc xử lý.

