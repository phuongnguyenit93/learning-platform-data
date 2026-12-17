# Tách bản gửi lại khỏi xung đột cùng mã nhưng khác nội dung

Trong đối soát SQL, hai dòng giống nhau chưa chắc là hai giao dịch; hai dòng cùng mã cũng chưa chắc là bản gửi lại hợp lệ. BA cần chốt **mã nào nhận diện việc gì**, những dữ kiện nào không được thay đổi, và khi nào phải dừng phát hành kết quả để xác minh.

Bài này thuộc nội dung SQL đối soát nghiệp vụ của BUSINESS_ANALYSIS. Mục tiêu là biến quy tắc dữ liệu thành truy vấn chỉ đọc và tiêu chí nghiệm thu rõ ràng, thay vì chữa số tổng cho “khớp”.

## 1. Phân biệt ba cấp độ

- **Lần nhận thông báo:** một dòng dữ liệu đã nhận. Đối tác có thể gửi lại nên số dòng không phải số khoản hoàn.
- **Sự kiện nghiệp vụ:** nhận diện bởi `event_id`. Gửi lại cùng mã chỉ hợp lệ khi nội dung nghiệp vụ không đổi.
- **Khoản hoàn thật:** nhận diện bởi `refund_id`. Nhiều sự kiện khác mã có thể cùng báo một khoản hoàn; khoản đó vẫn chỉ được tính một lần.

Ví dụ độc lập: đơn 900.000 đồng có hai khoản hoàn thật 300.000 và 200.000 đồng, thông báo cho khoản thứ hai gửi trùng. Tổng hoàn là 500.000, ròng là 400.000, không phải 200.000. Muốn tính được như vậy phải nhận diện khoản hoàn, không chỉ đếm thông báo.

Bộ dữ liệu Minh An bên dưới là một tình huống riêng: D1 cũng có giá trị 900.000 đồng nhưng hai khoản hoàn thật đều là 100.000 đồng. Không cộng tiền giữa hai ví dụ.

### Hợp đồng dữ liệu quyết định thế nào là xung đột

| Mã kiểm tra | Dữ kiện bắt buộc nhất quán trong phạm vi đã nhận | Dữ kiện không dùng để kết luận xung đột của mã đó |
|---|---|---|
| `event_id` | `refund_id, order_id, amount, occurred_at` | `received_at` |
| `refund_id` | `order_id, amount` | Mã sự kiện khác nhau; thời điểm nhận thông báo |

Theo hợp đồng này:

1. Cùng E1, cùng R1, cùng đơn, tiền và giờ phát sinh, chỉ khác giờ nhận: bản gửi lại hợp lệ.
2. Cùng E1 nhưng tiền khác hoặc giờ phát sinh khác: xung đột sự kiện.
3. Khác mã sự kiện nhưng cùng R1, cùng đơn và tiền: có thể là nhiều thông báo của một khoản hoàn, chỉ tính R1 một lần.
4. Khác mã sự kiện nhưng cùng R1 được gán sang đơn khác hoặc số tiền khác: xung đột khoản hoàn.

`occurred_at` là lúc sự kiện phát sinh; `received_at` là lúc hệ thống nhận được thông báo. Nhận muộn không tự biến sự kiện thành giao dịch của kỳ sau. Ngược lại, “đến sau” không chứng minh bản ghi đó đúng hơn.

Mọi số tiền trong mẫu là VND nguyên dương, không có phí và các trường đều có giá trị. Khi dùng dữ liệu thật, phải kiểm tra số tiền là số nguyên dương trước; một số tiền hợp lệ vẫn có thể mâu thuẫn với phiên bản khác của cùng mã.

## 2. Thứ tự xử lý an toàn

Thực hiện theo thứ tự:

1. **Khoanh phạm vi:** áp dụng đồng thời mốc phát sinh nghiệp vụ và mốc dữ liệu đã nhận.
2. **Kiểm tra xung đột trên dữ liệu còn nguyên:** xét cả `event_id` và `refund_id`.
3. **Nếu có xung đột:** thu thập tất cả đơn liên quan, ngừng phát hành bảng đối soát của lần chốt đó.
4. **Nếu không có xung đột:** gom về một dòng cho mỗi khoản hoàn, sau đó mới cộng tiền theo đơn.
5. Tổng hợp các lần thử thanh toán riêng, rồi mới nối các bảng tổng hợp để đối chiếu.

Không dùng `ROW_NUMBER() ... ORDER BY received_at DESC` để tùy ý chọn bản mới nhất. Không loại dòng trước rồi mới kiểm tra, vì có thể xóa mất bằng chứng mâu thuẫn.

Cũng không dùng `SUM(DISTINCT amount)` để loại hoàn trùng. Hai khoản hoàn khác mã vẫn có thể bằng tiền nhau: R1 và R2 đều 100.000 đồng phải được tính thành 200.000 đồng.

## 3. Bài thực hành: giao dịch ngày 30/06 của Minh An

### Dữ kiện và yêu cầu

Có bốn đơn D1–D4. Mỗi `attempt_id` là một lần thử thanh toán; chỉ trạng thái PAID được tính tiền. Các lần thử đều thuộc kỳ này và các khoản hoàn đều thành công. Bảng kê đối tác có tối đa một dòng cho mỗi đơn.

Hai lần chốt cùng giữ kỳ nghiệp vụ **phát sinh trước 00:00 ngày 01/07/2026, giờ Việt Nam**:

- Lần đầu: chỉ dùng dữ liệu nhận trước 00:00 cùng ngày.
- Lần bổ sung: nhận thêm dữ liệu trước 08:00 cùng ngày, không đổi kỳ phát sinh.

Các mốc dùng điều kiện `<`: bản ghi đúng tại mốc không thuộc cửa sổ. E3 phát sinh lúc 23:58 ngày 30/06 nhưng được nhận lúc 07:00 ngày 01/07.

Hãy:

1. Tìm mã xuất hiện nhiều lần và phân loại bản gửi lại hay xung đột.
2. Viết kiểm tra xung đột cho cả mã sự kiện và mã khoản hoàn.
3. Nếu không có xung đột, tính thanh toán, hoàn, ròng và chênh lệch cho D1, D2, D3, D4, D9 ở hai mốc.
4. Nếu có xung đột, chỉ trả các đơn phải xác minh, lý do `REFUND_CONFLICT` và để trống toàn bộ cột số.
5. Ghi người xử lý cùng bằng chứng cần chuyển, không tự quyết định phiên bản nào đúng.

### Dữ liệu và truy vấn chỉ đọc

Truy vấn dưới dùng cú pháp PostgreSQL. Các giá trị `TIMESTAMP` là giờ địa phương Việt Nam, không kèm múi giờ; không so trực tiếp chúng với dữ liệu UTC mà chưa thống nhất cách chuyển đổi. Các literal có thêm kiểu thời gian, còn mã, tiền và thời điểm giữ đúng dữ liệu đề bài.

Đổi duy nhất `received_before` từ 08:00 thành 00:00 để chạy lần đầu.

```sql
WITH params(period_end, received_before) AS (
  VALUES (TIMESTAMP '2026-07-01 00:00',
          TIMESTAMP '2026-07-01 08:00')
), orders(order_id, amount) AS (
  VALUES ('D1',900000),('D2',500000),('D3',300000),('D4',200000)
), attempts(attempt_id,order_id,state,amount) AS (
  VALUES ('A1','D1','FAILED',900000),('A2','D1','PAID',900000),
         ('A3','D2','PAID',500000),('A4','D4','PAID',200000)
), refund_events(event_id,refund_id,order_id,amount,occurred_at,received_at) AS (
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
  WHERE e.occurred_at < p.period_end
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
), balance AS (
  SELECT i.order_id,
         COALESCE(c.tries,0) AS tries,
         COALESCE(c.paid,0) AS paid,
         COALESCE(r.returned,0) AS returned,
         s.net AS external_net,
         CASE
           WHEN o.order_id IS NULL THEN 'EXTERNAL_ONLY'
           WHEN c.order_id IS NULL THEN 'NO_ATTEMPT'
           WHEN s.order_id IS NULL THEN 'MISSING_STATEMENT'
           WHEN c.paid - COALESCE(r.returned,0) <> s.net THEN 'MISMATCH'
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
       paid - returned - COALESCE(external_net,0) AS delta,
       reason
FROM balance
WHERE NOT EXISTS (SELECT 1 FROM blocked_orders)
UNION ALL
SELECT order_id, NULL, NULL, NULL, NULL, NULL, NULL, 'REFUND_CONFLICT'
FROM blocked_orders
ORDER BY order_id;
```

Đây là **cổng chặn toàn bảng**: chỉ một đơn xung đột cũng khiến nhánh kết quả số không được trả ra cho bất kỳ đơn nào. Nhánh còn lại chỉ trả danh sách đơn liên quan, không xuất số “tạm tin”. `NULL` ở cột số nghĩa là chưa được phát hành, không phải giá trị bằng 0.

Trong `unique_refunds`, dùng cả bộ `refund_id, order_id, amount` sau khi đã thiết lập điều kiện không có xung đột. Với dữ liệu sạch, mỗi `refund_id` chỉ còn đúng một bộ này. Đổi mã sự kiện không tạo thêm khoản hoàn.

### Truy vấn quan sát, không kết luận từ số dòng lặp

Giữ khối WITH ở trên và **thay phần SELECT cuối** bằng từng truy vấn sau, không nối chúng sau câu lệnh đã kết thúc.

Tìm mã sự kiện xuất hiện nhiều lần:

```sql
SELECT event_id, COUNT(*) AS received_rows
FROM in_scope
GROUP BY event_id
HAVING COUNT(*) > 1;
```

Kết quả E1 có hai dòng chỉ nói rằng mã lặp; chưa đủ để gọi là xung đột. Cần điều kiện khác biệt nội dung trong `bad_events`.

Đếm thông báo theo khoản hoàn:

```sql
SELECT refund_id, COUNT(*) AS received_rows
FROM in_scope
GROUP BY refund_id
HAVING COUNT(*) > 1;
```

R1 có hai dòng ở dữ liệu gốc. Trong X5 bên dưới, hai dòng này khác `event_id` nhưng vẫn báo đúng cùng một khoản.

Lấy toàn bộ phiên bản cần xác minh:

```sql
SELECT event_id, refund_id, order_id, amount, occurred_at, received_at
FROM in_scope
WHERE event_id IN (SELECT event_id FROM bad_events)
   OR refund_id IN (SELECT refund_id FROM bad_refunds)
ORDER BY refund_id, event_id, received_at, order_id;
```

Giữ cả phiên bản cũ và mới. Chỉ chuyển một dòng “đã chọn” sẽ làm người xử lý không thấy mâu thuẫn.

## 4. Tự đối chiếu dữ liệu gốc

### Kiểm tra số dòng và tránh nhân tiền

| Điểm kiểm tra | Lần đầu | Lần bổ sung |
|---|---:|---:|
| Dòng `in_scope` | 3 | 4 |
| Mã trong `bad_events` | 0 | 0 |
| Mã trong `bad_refunds` | 0 | 0 |
| Khoản hoàn trong `unique_refunds` | 2 | 3 |
| Dòng `collected` sau tổng hợp theo đơn | 3 | 3 |
| Dòng `refunded` sau tổng hợp theo đơn | 1 | 2 |
| Dòng `ids` | 5 | 5 |
| Sau từng LEFT JOIN trong `balance` | 5 | 5 |

Để đếm sau từng phép nối, thay SELECT cuối bằng `SELECT COUNT(*)` trên `ids`, rồi lần lượt thêm các LEFT JOIN như trong `balance`. Mỗi bảng phía phải đã có tối đa một dòng cho mỗi đơn nên số dòng không tăng.

Riêng D1 có hai lần thử và ba thông báo hoàn trong cả hai cửa sổ. Nối thẳng `attempts` với `in_scope` theo `order_id` tạo **6 dòng**. Tiền PAID sẽ bị lặp theo thông báo, tiền hoàn sẽ bị lặp theo lần thử. Đổi kiểu SUM không khắc phục được việc chọn sai cấp độ dữ liệu.

### Lần đầu: nhận trước 00:00 ngày 01/07

Tiền dưới đây đều bằng VND. Dấu “—” biểu diễn `NULL` trong bảng kê, không phải đối tác đã xác nhận bằng 0.

| Đơn | Lần thử | Đã thu | Đã hoàn | Ròng nội bộ | Ròng đối tác | Chênh lệch | Lý do |
|---|---:|---:|---:|---:|---:|---:|---|
| D1 | 2 | 900.000 | 200.000 | 700.000 | 700.000 | 0 | MATCH |
| D2 | 1 | 500.000 | 0 | 500.000 | 440.000 | +60.000 | MISMATCH |
| D3 | 0 | 0 | 0 | 0 | — | 0 | NO_ATTEMPT |
| D4 | 1 | 200.000 | 0 | 200.000 | — | +200.000 | MISSING_STATEMENT |
| D9 | 0 | 0 | 0 | 0 | 80.000 | −80.000 | EXTERNAL_ONLY |

Tổng chênh lệch là +180.000. R1 chỉ tính một lần dù E1 được nhận hai lần; R2 vẫn tính thêm 100.000 vì là khoản hoàn khác. E3 chưa được nhận nên chưa được đưa vào lần này.

### Lần bổ sung: nhận trước 08:00, cùng kỳ nghiệp vụ

| Đơn | Lần thử | Đã thu | Đã hoàn | Ròng nội bộ | Ròng đối tác | Chênh lệch | Lý do |
|---|---:|---:|---:|---:|---:|---:|---|
| D1 | 2 | 900.000 | 200.000 | 700.000 | 700.000 | 0 | MATCH |
| D2 | 1 | 500.000 | 50.000 | 450.000 | 440.000 | +10.000 | MISMATCH |
| D3 | 0 | 0 | 0 | 0 | — | 0 | NO_ATTEMPT |
| D4 | 1 | 200.000 | 0 | 200.000 | — | +200.000 | MISSING_STATEMENT |
| D9 | 0 | 0 | 0 | 0 | 80.000 | −80.000 | EXTERNAL_ONLY |

Tổng chênh lệch còn +130.000. D2 giảm lệch 50.000 do E3 đến muộn; vẫn còn lệch 10.000 cần tra soát, không được kết luận đã khớp.

Công thức trong bài là:

- Ròng nội bộ = tiền PAID − tổng khoản hoàn thật.
- Chênh lệch = ròng nội bộ − ròng đối tác.
- Khi thiếu dòng đối tác, dùng 0 **chỉ để tính chênh lệch**, đồng thời giữ cờ thiếu dữ liệu. Vì vậy D3 có chênh 0 vẫn không phải MATCH.

## 5. Thực hành các biến thể độc lập

Mỗi ca bắt đầu lại từ dữ liệu gốc. **Chỉ sửa dòng E1 nhận lúc 10:02**; không áp dụng nối tiếp X1 rồi X2. Các dòng bị sửa vẫn thuộc cả hai cửa sổ nhận trong bài.

| Ca | Thay đổi duy nhất trên dòng được chọn |
|---|---|
| X1 | Đổi tiền từ 100.000 thành 120.000. |
| X2 | Giữ tiền 100.000, đổi đơn từ D1 thành D2. |
| X3 | Đổi mã sự kiện thành E4 và đơn thành D2, vẫn giữ R1 và tiền 100.000. |
| X4 | Chỉ đổi thời điểm phát sinh thành 10:01 ngày 30/06. |
| X5 | Chỉ đổi mã sự kiện thành E4, giữ nguyên toàn bộ dữ kiện của R1. |

Trước khi đọc đáp án, hãy ghi cho mỗi ca:

- Mã nào vi phạm bất biến nào?
- Những đơn nào phải xác minh?
- Cổng chặn có cho phát hành bảng đối soát không?
- Người xử lý cần nhìn thấy những phiên bản nào?

### Tự đối chiếu các biến thể

| Ca | Xung đột sự kiện | Xung đột khoản hoàn | Đơn phải xác minh | Kết quả của lần chốt |
|---|---|---|---|---|
| X1 | E1 có hai số tiền | R1 có hai số tiền | D1 | Chặn phát hành bảng số |
| X2 | E1 có hai đơn | R1 thuộc hai đơn | D1, D2 | Chặn phát hành bảng số |
| X3 | Không: E1 và E4 mỗi mã có một bộ nội dung | R1 thuộc hai đơn | D1, D2 | Chặn phát hành bảng số |
| X4 | E1 có hai thời điểm phát sinh | Không | D1 | Chặn phát hành bảng số |
| X5 | Không | Không | Không | Qua cổng xung đột; kết quả số giống dữ liệu gốc ở từng mốc |

X3 chứng minh kiểm tra mỗi `event_id` là chưa đủ. E4 là mã mới, nhưng nó không được phép chuyển R1 sang D2.

X4 chứng minh không thể chỉ so đơn và tiền cho mọi loại mã. Giờ phát sinh là một phần nội dung bất biến của **sự kiện** E1 theo đề bài.

X5 chứng minh không thể đếm `event_id` để tính số khoản hoàn: hai sự kiện E1 và E4 cùng báo R1 vẫn chỉ có một khoản hoàn R1.

Với X1 và X4, truy vấn trả một dòng D1, lý do REFUND_CONFLICT, các cột số NULL. Với X2 và X3, trả hai dòng D1 và D2 tương tự. Các đơn không bị xung đột không được trả kèm bảng số trong lần chốt đang bị chặn.

“Qua cổng xung đột” ở X5 nghĩa là có thể phát hành **bảng đối soát và danh sách sai lệch**. Không có nghĩa kỳ đã được xác nhận khớp hoàn toàn: D2, D3, D4, D9 vẫn cần xử lý theo dữ liệu gốc.

## 6. BA đặc tả cách xử lý, không chỉ viết SQL

### Hồ sơ tra soát tối thiểu

Khi có xung đột, chuyển cho bên quản lý hoàn tiền:

- `event_id`, `refund_id` và toàn bộ `order_id` liên quan.
- Cả hai hoặc mọi phiên bản đã nhận, gồm tiền, giờ phát sinh và giờ nhận.
- Trường nào vi phạm hợp đồng dữ liệu; không chỉ ghi chung “trùng”.
- Mốc phát sinh, mốc nhận và mã lần chốt để tái lập đúng tập dữ liệu.
- Trạng thái “chờ xác minh, chưa phát hành số đối soát”.

Bên quản lý hoàn tiền xác minh khoản thật và bản ghi hợp lệ; đội tích hợp kiểm tra vì sao nguồn hoặc luồng tiếp nhận tạo phiên bản mâu thuẫn. BA làm rõ quy tắc và tiêu chí nghiệm thu; không thay chủ dữ liệu phán quyết bản nào đúng.

Sau xác minh, lưu quyết định, người chịu trách nhiệm và bằng chứng. Chạy lại **cùng mốc chốt** trên dữ liệu đã được xử lý có kiểm soát; không sửa âm thầm lịch sử hoặc thay mốc nhận để làm lỗi biến mất.

### Phân công các sai lệch khi dữ liệu gốc không có xung đột

| Tình huống | Đầu mối xử lý đề xuất | Câu hỏi cần trả lời |
|---|---|---|
| D1, thông báo E1 gửi lại hợp lệ | Đội tích hợp | Luồng nhận có bảo đảm một khoản chỉ được tính một lần không? |
| D2, E3 nhận muộn và còn lệch 10.000 sau bổ sung | Vận hành thanh toán cùng đầu mối đối tác | Thiếu dữ liệu hay khác số ghi nhận? Chưa có bằng chứng để tự điều chỉnh 10.000. |
| D3 chưa có lần thử | Vận hành đơn hàng | Đơn chưa thanh toán hay thiếu ghi nhận lần thử? |
| D4 thiếu bảng kê | Đầu mối đối soát đối tác | D4 có bị thiếu trong bảng kê của kỳ không? |
| D9 chỉ có ở đối tác | Đầu mối đối tác và quản lý mã đơn nội bộ | Mã thuộc nguồn nào, có ánh xạ sai hoặc thiếu đơn nội bộ không? |
| X1–X4 có xung đột | Quản lý hoàn tiền, phối hợp đội tích hợp | Phiên bản nào được xác minh và cần sửa nguồn thế nào? |

Đây là vai trò cần thống nhất khi đặc tả; không giả định tên phòng ban của một tổ chức cụ thể.

## 7. Tiêu chí nghiệm thu có thể kiểm chứng

1. Gửi lại E1 với chỉ `received_at` khác trong cùng cửa sổ không làm đổi tổng hoàn hoặc tạo REFUND_CONFLICT.
2. R1 và R2 cùng 100.000 được cộng thành 200.000; không bị gộp vì bằng tiền.
3. Cùng `event_id` đổi một trong bốn trường bất biến sẽ bị phát hiện.
4. Cùng `refund_id` đổi đơn hoặc tiền dù dùng mã sự kiện mới vẫn bị phát hiện.
5. Khi một mã liên quan nhiều đơn, trả đủ mọi đơn liên quan, không chỉ đơn trên bản đến sau.
6. Có ít nhất một xung đột thì không trả bất kỳ dòng số đối soát nào; chỉ trả đơn bị chặn với các cột số NULL.
7. Lần đầu không thấy E3; lần bổ sung thấy E3 và giảm chênh D2 đúng 50.000, không đổi kỳ phát sinh.
8. Hai lần chốt chỉ kiểm tra xung đột trong phần dữ liệu đã nhận của từng lần. Xung đột đến sau không được gán như thể đã biết ở lần trước.
9. Đếm sau mỗi phép nối cho thấy năm mã được giữ lại; D3 và D9 không biến mất vì dùng INNER JOIN.
10. Bảng kết quả không gắn MATCH cho một dòng chỉ vì chênh lệch bằng 0 khi bằng chứng giao dịch hoặc bảng kê còn thiếu.

### Lỗi cần tránh khi đưa vào đặc tả

- “Trùng mã thì bỏ dòng sau”: làm mất xung đột và không có căn cứ nghiệp vụ.
- “Luôn lấy bản nhận cuối”: nhầm thứ tự vận chuyển với độ đúng của dữ liệu.
- “Mỗi sự kiện là một khoản hoàn”: tính thừa khi nhiều sự kiện cùng báo R1.
- “Cùng tiền thì là trùng”: gộp nhầm R1 với R2.
- “Không xung đột là đã khớp”: bỏ qua các sai lệch tiền và thiếu bản kê.
- “Có xung đột thì bỏ riêng dòng lỗi, vẫn phát hành phần còn lại”: trái cổng chặn toàn bảng của tình huống này.

**Điểm cốt lõi:** chỉ loại bản gửi lại khi đã chứng minh nội dung nhất quán. Khi định danh mâu thuẫn, dừng phát hành số, giữ đủ bằng chứng và để đúng chủ dữ liệu xác minh.
