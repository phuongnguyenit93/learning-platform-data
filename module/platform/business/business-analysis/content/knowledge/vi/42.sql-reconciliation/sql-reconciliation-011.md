# Chốt kỳ theo thời điểm nghiệp vụ và xử lý bản ghi đến sau giờ chốt

Một báo cáo chốt đúng không chỉ cần đúng phép cộng. Nó phải trả lời được hai câu hỏi khác nhau: **giao dịch thuộc kỳ nào** và **tại lần chốt này hệ thống đã biết những gì**. Nhầm hai câu hỏi sẽ làm khoản hoàn đến muộn bị bỏ sót hoặc bị ghi sang sai ngày.

Trong phân tích nghiệp vụ, BA cần đặc tả cả hai mốc, cách chạy bổ sung và người quyết định phát hành kết quả. Bài này dùng một bộ dữ liệu SQL chỉ đọc để biến các quy tắc ấy thành kết quả có thể kiểm chứng.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Phân biệt thời điểm phát sinh nghiệp vụ với thời điểm hệ thống nhận dữ liệu.
- Đặt ranh giới kỳ và ranh giới dữ liệu bằng điều kiện nhỏ hơn, không dùng “cuối ngày” mơ hồ.
- Chạy lại cùng kỳ với cửa sổ nhận dữ liệu rộng hơn mà không tính trùng.
- Giải thích chênh lệch do dữ liệu đến muộn, thay vì tự kết luận đó là thất thoát tiền.
- Lưu hai phiên bản chốt có thể tái lập và giao từng ngoại lệ cho đúng bên xử lý.

## 2. Hai đồng hồ, hai mục đích

| Khái niệm | Câu hỏi được trả lời | Trường/mốc trong bài |
|---|---|---|
| Thời điểm nghiệp vụ | Khoản hoàn thực sự phát sinh lúc nào? | `occurred_at` |
| Thời điểm tiếp nhận | Hệ thống nhận thông báo lúc nào? | `received_at` |
| Cuối kỳ nghiệp vụ | Giao dịch phát sinh trước mốc nào thuộc kỳ này? | 00:00 ngày 01/07/2026 |
| Giới hạn nhận dữ liệu của lần chạy | Lần chạy được phép dùng những thông báo đã nhận trước mốc nào? | 00:00 hoặc 08:00 ngày 01/07/2026 |

Mọi thời điểm trong bài là giờ Việt Nam, UTC+07:00. Hai lần chạy đều giữ nguyên điều kiện nghiệp vụ:

```text
occurred_at < 2026-07-01 00:00
```

Chỉ điều kiện tiếp nhận thay đổi:

```text
Lần đầu:     received_at < 2026-07-01 00:00
Lần bổ sung: received_at < 2026-07-01 08:00
```

Vì vậy, một khoản hoàn phát sinh lúc 23:58 ngày 30/06 nhưng nhận lúc 07:00 ngày 01/07 vẫn thuộc kỳ 30/06. Khoản đó chưa có trong lần đầu, nhưng có trong lần bổ sung.

**Mốc 08:00 không kéo dài kỳ nghiệp vụ thêm tám giờ.** Nó chỉ cho phép nhận thêm bằng chứng về cùng kỳ cũ.

### Ranh giới phải có nghĩa chính xác

- “Trước 00:00” nghĩa là nhỏ hơn 00:00; đúng 00:00 không thuộc phạm vi đó.
- Một thông báo nhận đúng 08:00 không được tính trong lần bổ sung “nhận trước 08:00”.
- Không thay điều kiện bằng `<= '2026-06-30 23:59:59'`: cách này dễ bỏ dữ liệu có phần lẻ giây.
- Nếu dữ liệu lưu UTC, hãy quy đổi mốc giờ Việt Nam sang UTC trước khi so sánh. Đừng để cấu hình múi giờ ngầm của phiên SQL quyết định kỳ.
- Mẫu chỉ đặt mốc kết thúc vì các giao dịch được cung cấp đã thuộc tình huống ngày 30/06. Với kho dữ liệu nhiều ngày, phải thêm đầu kỳ: `period_start <= occurred_at AND occurred_at < period_end`.

## 3. Tình huống: cửa hàng Minh An

Đối soát các giao dịch phát sinh trước 00:00 ngày 01/07/2026. Lần đầu dùng dữ liệu đã nhận trước 00:00; lần bổ sung dùng dữ liệu đã nhận trước 08:00 cùng ngày.

### Giả định và hợp đồng dữ liệu

- Tiền là VND nguyên, không phí. Số tiền từng đơn, lần thu và khoản hoàn trong mẫu là số nguyên dương; không nhầm điều kiện này với số ròng hoặc chênh lệch, vốn có thể bằng 0 hoặc âm.
- Mỗi `order_id` là một đơn; mỗi `attempt_id` là một lần thử thanh toán. Mọi lần thử trong mẫu xảy ra trước giờ chốt, chỉ `PAID` được tính vào tiền thu.
- Mỗi `refund_id` là một khoản hoàn thật, tất cả khoản hoàn đều thành công.
- Một `event_id` có thể được gửi lại. Các bản của cùng mã phải có cùng `refund_id`, `order_id`, `amount`, `occurred_at`; `received_at` được phép khác.
- Nhiều mã sự kiện có thể cùng báo một khoản hoàn, nhưng một `refund_id` chỉ thuộc một đơn và một số tiền.
- Bảng kê đối tác có tối đa một dòng trên mỗi đơn. Các trường trong mẫu đều có giá trị.
- Bảng đơn, lần thử và bảng kê được giữ nguyên ở hai lần chạy. Phần thay đổi ở đây chỉ là phạm vi nhận thông báo hoàn tiền.

Một thông báo đến muộn không đồng nghĩa với một khoản hoàn mới. Trước khi cộng tiền, phải xác định được nó là khoản thật mới, bản gửi lại hợp lệ hay thông tin xung đột.

### Dữ liệu nguồn

**Đơn và lần thử thanh toán**

| order_id | Giá trị đơn | Các lần thử |
|---|---:|---|
| D1 | 900.000 | A1 FAILED 900.000; A2 PAID 900.000 |
| D2 | 500.000 | A3 PAID 500.000 |
| D3 | 300.000 | Không có |
| D4 | 200.000 | A4 PAID 200.000 |

**Thông báo hoàn tiền**

| event_id | refund_id | order_id | amount | occurred_at | received_at |
|---|---|---|---:|---|---|
| E1 | R1 | D1 | 100.000 | 30/06 10:00 | 30/06 10:01 |
| E1 | R1 | D1 | 100.000 | 30/06 10:00 | 30/06 10:02 |
| E2 | R2 | D1 | 100.000 | 30/06 11:00 | 30/06 11:01 |
| E3 | R3 | D2 | 50.000 | 30/06 23:58 | 01/07 07:00 |

Tất cả các thời điểm ở bảng trên thuộc năm 2026. Hai dòng E1 là cùng sự kiện được gửi lại, không phải hai khoản hoàn. R1 và R2 là hai khoản hoàn thật khác nhau dù có cùng số tiền.

**Bảng kê đối tác**

| order_id | Ròng đối tác |
|---|---:|
| D1 | 700.000 |
| D2 | 440.000 |
| D9 | 80.000 |

Không được giới hạn tập mã đầu ra vào các đơn có thanh toán thành công. Cần giữ cả D3 chưa có lần thử và D9 chỉ xuất hiện ở đối tác.

## 4. Quy tắc tính và trình tự chốt

```text
Tiền thu = tổng amount của các lần thử PAID
Tiền hoàn = tổng amount của các refund_id hợp lệ, không trùng, trong phạm vi lần chạy
Ròng nội bộ = tiền thu − tiền hoàn
Chênh lệch = ròng nội bộ − ròng đối tác
```

Khi thiếu một phía, truy vấn dưới đây dùng 0 để tính chỉ báo chênh lệch, nhưng vẫn giữ số đối tác là NULL và ghi rõ lý do. **Thiếu bản ghi không chứng minh giá trị thực tế bằng 0.**

Thứ tự xử lý:

1. Ghi nhận kỳ nghiệp vụ và giới hạn nhận dữ liệu của lần chạy.
2. Chọn thông báo theo cả hai điều kiện thời gian.
3. Kiểm tra xung đột định danh trong tập dữ liệu của lần chạy.
4. Nếu có xung đột, dừng phát hành toàn bộ bảng đối soát, trả các đơn liên quan để xác minh.
5. Nếu không có xung đột, gộp lần thử theo đơn và loại trùng khoản hoàn theo `refund_id`.
6. Tạo tập mã từ cả danh sách đơn lẫn bảng kê, rồi nối các bảng đã gộp.
7. Kiểm tra số dòng, tổng tiền và ngoại lệ; lưu kết quả cùng thông tin lần chạy.

Không lấy bản “đến sau cùng” để chữa xung đột. Giờ nhận chỉ cho biết lúc hệ thống biết một thông tin, không chứng minh thông tin đó đúng hơn.

## 5. Thực hành trước khi xem đáp án

Dùng dữ liệu trên, nộp:

1. Một truy vấn chỉ đọc có hai tham số thời gian.
2. Bảng năm mã D1, D2, D3, D4, D9 cho cả lần đầu và lần bổ sung.
3. Số dòng qua từng bước nối và số lượng thông báo/khoản hoàn được tính.
4. Giải thích vì sao D2 thay đổi, D1 không thay đổi, và vì sao D3 không được gọi là khớp.
5. Danh sách ngoại lệ, bên xử lý và bằng chứng cần bổ sung.

Trước khi chạy, tự dự đoán: khoản E3 làm ròng nội bộ tăng hay giảm? Chênh lệch D2 sẽ biến mất hoàn toàn hay chỉ giảm?

## 6. Truy vấn tham khảo chỉ đọc

Ví dụ dùng PostgreSQL. Các giá trị `TIMESTAMP` trong mẫu được hiểu thống nhất là giờ địa phương Việt Nam, không phải chuỗi để so sánh theo định dạng hiển thị. Không cần tạo bảng hay cập nhật nguồn.

Đầu tiên chạy với `received_before = 00:00`, sau đó chỉ đổi tham số ấy thành `08:00`. Giữ nguyên `business_end` ở cả hai lần.

```sql
WITH params AS (
  SELECT TIMESTAMP '2026-07-01 00:00' AS business_end,
         TIMESTAMP '2026-07-01 00:00' AS received_before
), orders(order_id, amount) AS (
  VALUES ('D1',900000),('D2',500000),('D3',300000),('D4',200000)
), attempts(attempt_id,order_id,state,amount) AS (
  VALUES ('A1','D1','FAILED',900000),('A2','D1','PAID',900000),
         ('A3','D2','PAID',500000),('A4','D4','PAID',200000)
), refund_events(
  event_id,refund_id,order_id,amount,occurred_at,received_at
) AS (
  VALUES
    ('E1','R1','D1',100000,
     TIMESTAMP '2026-06-30 10:00',TIMESTAMP '2026-06-30 10:01'),
    ('E1','R1','D1',100000,
     TIMESTAMP '2026-06-30 10:00',TIMESTAMP '2026-06-30 10:02'),
    ('E2','R2','D1',100000,
     TIMESTAMP '2026-06-30 11:00',TIMESTAMP '2026-06-30 11:01'),
    ('E3','R3','D2',50000,
     TIMESTAMP '2026-06-30 23:58',TIMESTAMP '2026-07-01 07:00')
), statement(order_id,net) AS (
  VALUES ('D1',700000),('D2',440000),('D9',80000)
), in_scope AS (
  SELECT e.*
  FROM refund_events e CROSS JOIN params p
  WHERE e.occurred_at < p.business_end
    AND e.received_at < p.received_before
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
), joined_orders AS (
  SELECT i.order_id, o.order_id AS local_order_id
  FROM ids i
  LEFT JOIN orders o ON i.order_id = o.order_id
), joined_collected AS (
  SELECT j.*, c.order_id AS collected_order_id,
         COALESCE(c.tries,0) AS tries, COALESCE(c.paid,0) AS paid
  FROM joined_orders j
  LEFT JOIN collected c ON j.order_id = c.order_id
), joined_refunds AS (
  SELECT j.*, COALESCE(r.returned,0) AS returned
  FROM joined_collected j
  LEFT JOIN refunded r ON j.order_id = r.order_id
), balance AS (
  SELECT j.order_id, j.tries, j.paid, j.returned, s.net AS external_net,
         CASE
           WHEN j.local_order_id IS NULL THEN 'EXTERNAL_ONLY'
           WHEN j.collected_order_id IS NULL THEN 'NO_ATTEMPT'
           WHEN s.order_id IS NULL THEN 'MISSING_STATEMENT'
           WHEN j.paid - j.returned <> s.net THEN 'MISMATCH'
           ELSE 'MATCH'
         END AS reason
  FROM joined_refunds j
  LEFT JOIN statement s ON j.order_id = s.order_id
)
SELECT order_id, tries, paid, returned,
       paid - returned AS internal_net, external_net,
       paid - returned - COALESCE(external_net,0) AS delta, reason
FROM balance
WHERE NOT EXISTS (SELECT 1 FROM blocked_orders)
UNION ALL
SELECT order_id, NULL, NULL, NULL, NULL, NULL, NULL, 'REFUND_CONFLICT'
FROM blocked_orders
ORDER BY order_id;
```

### Vì sao phải kiểm tra trước khi khử trùng?

`DISTINCT refund_id, order_id, amount` chỉ an toàn sau cổng kiểm tra. Nếu cùng R1 có hai số tiền khác nhau, hai dòng đều tồn tại sau DISTINCT; cộng chúng sẽ biến dữ liệu lỗi thành tiền hoàn giả.

Với E1 của dữ liệu gốc, chỉ `received_at` khác nhau nên không xung đột. Giữ `occurred_at` trong kiểm tra định danh sự kiện: đổi thời điểm phát sinh không đơn thuần là thông báo tới muộn.

Nếu có `REFUND_CONFLICT`, truy vấn chỉ trả danh sách đơn cần xác minh và các cột số để trống. Không phát hành các dòng “có vẻ sạch” còn lại như một bảng chốt kỳ hoàn chỉnh.

### Kiểm tra số dòng thay vì chỉ nhìn tổng cuối

Để kiểm tra, giữ toàn bộ các CTE trên và **thay câu SELECT cuối** bằng:

```sql
SELECT '01_in_scope' AS step, COUNT(*) AS row_count FROM in_scope
UNION ALL
SELECT '02_unique_refunds', COUNT(*) FROM unique_refunds
UNION ALL
SELECT '03_collected', COUNT(*) FROM collected
UNION ALL
SELECT '04_refunded', COUNT(*) FROM refunded
UNION ALL
SELECT '05_ids', COUNT(*) FROM ids
UNION ALL
SELECT '06_joined_orders', COUNT(*) FROM joined_orders
UNION ALL
SELECT '07_joined_collected', COUNT(*) FROM joined_collected
UNION ALL
SELECT '08_joined_refunds', COUNT(*) FROM joined_refunds
UNION ALL
SELECT '09_balance', COUNT(*) FROM balance
ORDER BY step;
```

Kiểm tra mã thông báo gửi lặp bằng một lần chạy chẩn đoán khác, cũng thay SELECT cuối:

```sql
SELECT event_id, COUNT(*) AS messages
FROM in_scope
GROUP BY event_id
HAVING COUNT(*) > 1;
```

Kết quả E1 có hai thông báo không tự động có nghĩa là lỗi. Cần đối chiếu nội dung như hai CTE `bad_events` và `bad_refunds` đã làm.

## 7. Tự đối chiếu kết quả

### 7.1. Phạm vi dữ liệu của hai lần chạy

| Kiểm tra | Lần đầu, nhận trước 00:00 | Bổ sung, nhận trước 08:00 |
|---|---:|---:|
| Dòng thông báo trong in_scope | 3 | 4 |
| Khoản hoàn thật sau khử trùng | 2 | 3 |
| Đơn trong collected | 3 | 3 |
| Đơn trong refunded | 1 | 2 |
| Mã trong ids | 5 | 5 |
| Sau nối orders | 5 | 5 |
| Sau nối collected | 5 | 5 |
| Sau nối refunded | 5 | 5 |
| Sau nối statement | 5 | 5 |

Hai lần chạy đều không có xung đột. Đơn D1 luôn có hai lần thử và ba thông báo hoàn. Nếu nối thẳng attempts với refund_events theo đơn rồi cộng, riêng D1 tạo 2 × 3 = 6 dòng.

Gộp mỗi nguồn về một dòng trên mỗi đơn trước khi nối giúp giữ đúng năm mã đầu ra. Không dùng `SUM(DISTINCT amount)` để sửa phép nối: hai khoản R1 và R2 cùng 100.000 vẫn phải cộng thành 200.000.

### 7.2. Lần đầu: nhận trước 00:00 ngày 01/07/2026

Đơn vị tiền: VND. Dấu “—” biểu thị NULL ở bảng kê đối tác, không phải số 0 đã được xác nhận.

| Mã | Lần thử | Thu | Hoàn | Ròng nội bộ | Ròng đối tác | Chênh lệch | Lý do chính |
|---|---:|---:|---:|---:|---:|---:|---|
| D1 | 2 | 900.000 | 200.000 | 700.000 | 700.000 | 0 | MATCH |
| D2 | 1 | 500.000 | 0 | 500.000 | 440.000 | +60.000 | MISMATCH |
| D3 | 0 | 0 | 0 | 0 | — | 0 | NO_ATTEMPT |
| D4 | 1 | 200.000 | 0 | 200.000 | — | +200.000 | MISSING_STATEMENT |
| D9 | 0 | 0 | 0 | 0 | 80.000 | −80.000 | EXTERNAL_ONLY |

Tổng thu 1.600.000; tổng hoàn 200.000; ròng nội bộ 1.400.000; tổng ròng đối tác 1.220.000; tổng chênh lệch **+180.000**.

D2 chưa tính R3 vì E3 chưa được nhận trước mốc của lần đầu. Đây là kết quả đúng theo ảnh chụp dữ liệu lúc đó, không phải lý do để bỏ điều kiện giờ nhận.

### 7.3. Bổ sung: nhận trước 08:00 ngày 01/07/2026

| Mã | Lần thử | Thu | Hoàn | Ròng nội bộ | Ròng đối tác | Chênh lệch | Lý do chính |
|---|---:|---:|---:|---:|---:|---:|---|
| D1 | 2 | 900.000 | 200.000 | 700.000 | 700.000 | 0 | MATCH |
| D2 | 1 | 500.000 | 50.000 | 450.000 | 440.000 | +10.000 | MISMATCH |
| D3 | 0 | 0 | 0 | 0 | — | 0 | NO_ATTEMPT |
| D4 | 1 | 200.000 | 0 | 200.000 | — | +200.000 | MISSING_STATEMENT |
| D9 | 0 | 0 | 0 | 0 | 80.000 | −80.000 | EXTERNAL_ONLY |

Tổng thu vẫn 1.600.000; tổng hoàn thành 250.000; ròng nội bộ 1.350.000; bảng kê vẫn 1.220.000; tổng chênh lệch **+130.000**.

Chỉ D2 thay đổi:

```text
Hoàn:        0 → 50.000
Ròng nội bộ: 500.000 → 450.000
Chênh lệch:  +60.000 → +10.000
Tổng chênh:  +180.000 → +130.000
```

Dữ liệu đến muộn giải thích được 50.000, không giải thích được toàn bộ 60.000. Phần 10.000 còn lại cần tiếp tục tra soát, không gán nhãn MATCH và không tự tạo phí vì tình huống đã quy định không phí.

D3 có chênh bằng 0 do cách tính với phía thiếu, nhưng vẫn là NO_ATTEMPT. Quy tắc lý do trong truy vấn ưu tiên: chỉ ở đối tác → chưa có lần thử → thiếu bảng kê → lệch số → khớp. D3 đồng thời không có trên bảng kê; một mã lý do chính không thay thế toàn bộ dấu hiệu cần điều tra.

## 8. Chạy bổ sung mà không phá lịch sử

Một lần bổ sung nên được quản lý như **phiên bản mới của cùng kỳ**, không âm thầm ghi đè kết quả cũ.

| Thuộc tính | Phiên bản V1 | Phiên bản V2 |
|---|---|---|
| Kỳ nghiệp vụ | Phát sinh trước 01/07/2026 00:00 | Giữ nguyên |
| Múi giờ | Việt Nam, UTC+07:00 | Giữ nguyên |
| Nhận dữ liệu trước | 01/07/2026 00:00 | 01/07/2026 08:00 |
| Tổng chênh lệch mẫu | +180.000 | +130.000 |
| Thay đổi đã giải thích | Chưa có E3 | R3 của D2 được bổ sung, tác động −50.000 |

Cần lưu thêm mã lần chạy, thời điểm thực thi, phiên bản truy vấn/quy tắc, tham chiếu ảnh chụp nguồn và người duyệt phát hành. Thời điểm thực thi có thể muộn hơn giới hạn nhận dữ liệu; đừng lấy giờ chạy thay cho tham số đã cam kết.

**Điều kiện để tái lập:** nguồn phải giữ lịch sử tiếp nhận hoặc có ảnh chụp phù hợp. Chỉ giữ “trạng thái mới nhất” rồi lọc lại theo ngày không bảo đảm tái tạo được V1.

Khi chạy bổ sung theo cách tính lại toàn bộ:

- Chọn toàn bộ dữ liệu nhận trước 08:00 thuộc kỳ cũ, không chỉ chọn các thông báo nhận từ 00:00 đến 08:00.
- Khử trùng trên toàn bộ phạm vi ấy. Không cộng thẳng một “lô bổ sung” vào kết quả cũ nếu chưa biết lô có gửi lại R1, R2 hay không.
- Giữ V1 để giải thích những gì đã biết khi chốt đầu; đánh dấu rõ V2 thay thế cho mục đích sử dụng nào theo quy trình được phê duyệt.
- Thực thi lại cổng kiểm tra xung đột. V1 không có xung đột không bảo đảm V2 cũng sạch.
- Không gửi yêu cầu hoàn tiền mới và không cập nhật sổ nguồn từ truy vấn đối soát. Bài này chỉ xác định khác biệt.

Một thông báo đến sau 08:00 nhưng thuộc kỳ 30/06 phải đi vào cơ chế bổ sung tiếp theo hoặc quy trình điều chỉnh đã thống nhất. Không tự đẩy nó sang kỳ 01/07 chỉ để bảng 30/06 không thay đổi. Kỳ báo cáo nghiệp vụ và kỳ hạch toán điều chỉnh có thể là hai quyết định khác nhau; BA cần để chủ sở hữu nghiệp vụ xác nhận.

## 9. Giao ngoại lệ cho người xử lý

| Mã/vấn đề | Kết luận được phép nêu | Bên xử lý đề xuất | Bằng chứng cần lấy |
|---|---|---|---|
| D2, E3 đến muộn | Nhận R3 lúc 07:00 làm giảm lệch 50.000 | Đội tích hợp cùng bên quản lý hoàn tiền | Thời điểm phát sinh/tiếp nhận, mã R3/E3, dấu vết gửi và nhận |
| D2 còn lệch 10.000 | Chưa khớp sau bổ sung | Kế toán đối soát và đầu mối đối tác | Chi tiết cấu thành ròng 440.000 và đối chiếu thu/hoàn |
| D3 chưa có lần thử | Chưa có cơ sở coi đơn đã thu tiền | Vận hành đơn hàng/thanh toán | Trạng thái đơn, có yêu cầu thanh toán hay không |
| D4 thiếu bảng kê | Có thu nội bộ 200.000 nhưng chưa thấy phía đối tác | Kế toán đối soát, đối tác cung cấp bảng kê | Phạm vi bảng kê, mã tham chiếu, kỳ ghi nhận |
| D9 chỉ ở đối tác | Chưa tìm thấy đơn nội bộ tương ứng | Vận hành dữ liệu/đối tác và kế toán | Ánh xạ mã đơn, nguồn giao dịch, chứng từ liên quan |
| Bất kỳ xung đột refund/event | Chưa được phát hành bảng chốt | Bên quản lý hoàn tiền xác minh, chủ sở hữu đối soát duyệt | Toàn bộ phiên bản liên quan và quyết định có lưu vết |

Đây là phân vai cho tình huống học tập, cần ánh xạ sang chức danh thực tế khi đặc tả hệ thống. BA làm rõ quy tắc, tiêu chí và bằng chứng; không tự quyết định bản dữ liệu nào là sự thật tài chính.

Theo dõi độ trễ nhận dữ liệu tách khỏi chênh lệch tiền: ví dụ số khoản đến sau lần đầu, số tiền ảnh hưởng, thời gian từ phát sinh đến tiếp nhận và số ngoại lệ còn mở. Với mẫu này có một khoản hoàn thật đến muộn làm thay đổi kết quả giữa hai lần chốt; hai bản gửi E1 không phải hai khoản đến muộn.

## 10. Tiêu chí nghiệm thu ngắn gọn

- **Đúng kỳ:** E3 phát sinh 30/06 vẫn được tính cho kỳ cũ khi đã có trước giới hạn nhận bổ sung.
- **Đúng ảnh chụp:** V1 không dùng E3 dù chạy truy vấn sau 07:00; V2 có E3 vì giới hạn nhận là 08:00.
- **Đúng ranh giới:** phát sinh đúng 00:00 không thuộc kỳ cũ; nhận đúng mốc của lần chạy không được tính trong lần đó.
- **Không tính trùng:** E1 gửi lại không làm tăng tiền hoàn; R1 và R2 vẫn tính đủ 200.000.
- **Không mất mã:** mỗi lần có đủ năm mã, mọi bước nối trên tập đã gộp giữ năm dòng.
- **Không che lỗi:** D3 không bị coi là khớp vì chênh 0; D2 sau bổ sung vẫn lệch 10.000.
- **Có cổng chặn:** xung đột làm dừng phát hành toàn bộ bảng, không chọn tùy ý bản đến sau.
- **Có thể giải trình:** giữ được hai phiên bản, tham số, quy tắc và bằng chứng nguồn.

Điểm mấu chốt: **giữ kỳ theo thời điểm nghiệp vụ, giữ phiên bản theo những gì đã nhận**. Dữ liệu đến muộn làm thay đổi mức độ đầy đủ của bằng chứng, không tự thay đổi ngày phát sinh giao dịch.
