# Dùng GROUP BY và HAVING để tìm mã sự kiện xuất hiện nhiều lần

Trong đối soát nghiệp vụ, một dòng dữ liệu không nhất thiết là một giao dịch mới. Đối tác có thể gửi lại thông báo khi chưa nhận được phản hồi; hai khoản hoàn khác nhau cũng có thể có cùng số tiền. Nếu BA coi mọi dòng là tiền mới hoặc coi mọi mã lặp là lỗi, bảng đối soát đều có thể sai.

Bài này tập trung vào một việc: dùng `GROUP BY` và `HAVING` để tìm mã sự kiện xuất hiện nhiều lần, rồi phân biệt gửi lại hợp lệ với xung đột dữ kiện. Đây là bước kiểm soát trước khi cộng tiền và phát hành kết quả đối soát.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Chọn đúng khóa cần kiểm tra: mã sự kiện, mã khoản hoàn hay mã đơn.
- Đếm số dòng của từng mã trong đúng phạm vi chốt.
- Giải thích vì sao một mã có hai dòng chưa đủ để kết luận hoàn tiền hai lần.
- Kiểm tra những dữ kiện phải bất biến của sự kiện và khoản hoàn.
- Chuyển kết quả SQL thành danh sách cần xác minh, trách nhiệm xử lý và điều kiện được chốt.

BA không chỉ giao một truy vấn cho đội kỹ thuật. BA cần đặc tả được “lặp theo khóa nào”, “trong khoảng dữ liệu nào” và “phải làm gì khi tìm thấy”.

## 2. Chốt ý nghĩa của khóa trước khi viết SQL

| Trường | Ý nghĩa trong tình huống | Có thể xuất hiện nhiều dòng không? |
|---|---|---|
| `order_id` | Một đơn hàng | Có, vì một đơn có thể có nhiều khoản hoàn |
| `refund_id` | Một khoản hoàn thật | Có, vì nhiều sự kiện hoặc lần gửi lại có thể cùng báo khoản hoàn ấy |
| `event_id` | Một sự kiện do nguồn gửi định danh | Có, nếu nguồn gửi lại nguyên mã |
| `received_at` | Thời điểm hệ thống nhận một bản thông báo | Có thể khác giữa các lần gửi lại |

Quy ước dữ liệu bắt buộc:

1. Số tiền là VND nguyên dương. Kiểm tra điều kiện này trước khi phân tích mã lặp hoặc cộng tiền. Dữ liệu mẫu bên dưới đã thỏa mãn.
2. Một `event_id` chỉ được gắn với một bộ `refund_id, order_id, amount, occurred_at`.
3. Một `refund_id` chỉ thuộc một `order_id` và một `amount`.
4. `received_at` không thuộc bộ dữ kiện bất biến của sự kiện.
5. Kiểm tra trên dữ liệu thuộc phạm vi của từng lần chốt. Nếu có xung đột, báo toàn bộ đơn liên quan và dừng phát hành bảng đối soát cho tới khi xác minh.

Như vậy, có ít nhất ba câu hỏi khác nhau:

- Mã sự kiện nào có nhiều bản nhận? Nhóm theo `event_id`.
- Các bản cùng mã có kể cùng một sự kiện không? Kiểm tra bộ dữ kiện bất biến.
- Nhiều sự kiện có đang cùng báo một khoản hoàn không? Kiểm tra tiếp `refund_id`.

### Ví dụ nhập môn độc lập

Một đơn 900.000 đồng có hai khoản hoàn thật: 300.000 đồng và 200.000 đồng. Thông báo của khoản hoàn thứ hai được gửi lại.

| Bản nhận | Mã sự kiện | Mã khoản hoàn | Số tiền |
|---|---|---|---:|
| 1 | V1 | H1 | 300.000 |
| 2 | V2 | H2 | 200.000 |
| 3 | V2 | H2 | 200.000 |

Nhóm theo mã sự kiện sẽ tìm thấy V2 có hai bản. Nếu các dữ kiện bất biến giống nhau, khoản H2 vẫn chỉ được tính một lần. Tổng hoàn thật là 500.000 đồng, ròng còn 400.000 đồng, không phải 200.000 đồng.

Đây là ví dụ độc lập. Phần thực hành Minh An bên dưới dùng bộ số khác: D1 có hai khoản hoàn thật bằng nhau, mỗi khoản 100.000 đồng. Không ghép các khoản hoàn của hai ví dụ.

## 3. GROUP BY và HAVING làm hai việc gì?

`GROUP BY` gom các dòng có cùng giá trị khóa thành nhóm. `COUNT(*)` đếm số dòng trong mỗi nhóm. `HAVING` lọc kết quả sau khi nhóm đã được tạo.

```sql
SELECT event_id, COUNT(*) AS received_rows
FROM refund_events
GROUP BY event_id
HAVING COUNT(*) > 1;
```

Cách đọc: “Trong bảng này, trả về những mã sự kiện có hơn một dòng.”

- `WHERE` chọn dòng đầu vào, chẳng hạn chỉ dữ liệu đã nhận trước giờ chốt.
- `GROUP BY` chia các dòng còn lại theo mã.
- `HAVING` giữ lại nhóm thỏa điều kiện đếm.

Không dùng `WHERE COUNT(*) > 1`: tại bước lọc dòng đầu vào, kết quả tổng hợp theo nhóm chưa được tính.

### Vì sao không nhóm theo tất cả các cột?

Nếu nhóm thêm `received_at`, mỗi lần nhận khác giờ có thể thành một nhóm riêng. Một mã gửi lại hai lần lúc 10:01 và 10:02 sẽ bị chia thành hai nhóm có một dòng. Khi đó `HAVING COUNT(*) > 1` không còn trả lời câu hỏi “mã sự kiện nào xuất hiện nhiều lần”.

Nếu nhóm theo `event_id, amount`, hai bản cùng mã nhưng khác số tiền cũng bị tách nhóm. Đây chính là loại xung đột cần tìm, không phải loại nên che khuất bằng cách đổi khóa nhóm.

Hãy nhóm theo khóa đang cần kiểm tra, sau đó dùng phép đếm hoặc đếm giá trị khác nhau để kiểm tra các thuộc tính của khóa đó.

## 4. Đề thực hành: thông báo hoàn tiền của Minh An

Chốt nghiệp vụ ngày 30/06/2026 theo giờ Việt Nam:

- Kỳ nghiệp vụ chỉ lấy sự kiện phát sinh trước 00:00 ngày 01/07/2026.
- Lần đầu chỉ dùng dữ liệu đã nhận trước 00:00 ngày 01/07/2026.
- Lần bổ sung dùng dữ liệu đã nhận trước 08:00 cùng ngày, không đổi kỳ nghiệp vụ.
- Các khoản hoàn đều thành công. Các trường trong mẫu đều có giá trị.
- D1 đã thu 900.000 đồng; D2 đã thu 500.000 đồng.

| event_id | refund_id | order_id | amount | occurred_at | received_at |
|---|---|---|---:|---|---|
| E1 | R1 | D1 | 100.000 | 30/06 10:00 | 30/06 10:01 |
| E1 | R1 | D1 | 100.000 | 30/06 10:00 | 30/06 10:02 |
| E2 | R2 | D1 | 100.000 | 30/06 11:00 | 30/06 11:01 |
| E3 | R3 | D2 | 50.000 | 30/06 23:58 | 01/07 07:00 |

### Khối dữ liệu SQL dùng chung

Mỗi truy vấn tiếp theo được ghép ngay sau khối `WITH` này. Mỗi lần chạy chỉ dùng một câu `SELECT` cuối. Muốn chạy lần đầu, đổi `receipt_cutoff` từ 08:00 thành 00:00.

Các mốc thời gian của mẫu đều là giờ Việt Nam, cùng định dạng `YYYY-MM-DD HH:MM`. Trong hệ thống thật, dùng kiểu thời gian và múi giờ đã thống nhất; không trộn chuỗi giờ Việt Nam với timestamp UTC mà chưa chuyển đổi.

```sql
WITH refund_events(
  event_id, refund_id, order_id, amount, occurred_at, received_at
) AS (
  VALUES
    ('E1','R1','D1',100000,'2026-06-30 10:00','2026-06-30 10:01'),
    ('E1','R1','D1',100000,'2026-06-30 10:00','2026-06-30 10:02'),
    ('E2','R2','D1',100000,'2026-06-30 11:00','2026-06-30 11:01'),
    ('E3','R3','D2', 50000,'2026-06-30 23:58','2026-07-01 07:00')
), cutoffs(business_cutoff, receipt_cutoff) AS (
  VALUES ('2026-07-01 00:00','2026-07-01 08:00')
), in_scope AS (
  SELECT e.*
  FROM refund_events e
  CROSS JOIN cutoffs c
  WHERE e.occurred_at < c.business_cutoff
    AND e.received_at < c.receipt_cutoff
)
```

`cutoffs` có đúng một dòng, nên `CROSS JOIN` ở đây không nhân số bản thông báo. Dấu `<` có nghĩa là bản đúng tại mốc không thuộc cửa sổ này. Không đổi sang `<=` tùy ý.

### Nhiệm vụ

1. Đếm tổng số dòng và số mã sự kiện khác nhau trong mỗi lần chốt.
2. Tìm mã sự kiện xuất hiện nhiều lần, kèm số bản nhận và giờ nhận sớm nhất, muộn nhất.
3. Lấy lại toàn bộ bản gốc của mã lặp; đếm số dòng sau phép nối.
4. Kiểm tra riêng xung đột theo `event_id` và theo `refund_id`.
5. Giải thích đơn nào được tính hoàn bao nhiêu sau khi qua kiểm tra.
6. Thử các biến thể ở mục 8, ghi đơn cần xác minh và có được phát hành kết quả không.

Đừng xem phần tự đối chiếu trước khi thử viết truy vấn.

## 5. Truy vấn tìm mã lặp và lấy bằng chứng

### 5.1. Đếm đầu vào

Ghép câu sau vào khối `WITH`:

```sql
SELECT COUNT(*) AS received_rows,
       COUNT(DISTINCT event_id) AS distinct_events,
       COUNT(DISTINCT refund_id) AS distinct_refunds
FROM in_scope;
```

Ba con số đo ba thứ khác nhau. Không đổi tên `received_rows` thành “số giao dịch hoàn” vì dòng nhận chưa phải đơn vị tiền thật.

### 5.2. Tìm nhóm có nhiều hơn một bản nhận

```sql
SELECT event_id,
       COUNT(*) AS received_rows,
       MIN(received_at) AS first_received,
       MAX(received_at) AS last_received
FROM in_scope
GROUP BY event_id
HAVING COUNT(*) > 1
ORDER BY event_id;
```

`MIN` và `MAX` ở đây mô tả lịch sử nhận, không dùng để chọn bản nào là sự thật. Truy vấn này là danh sách ứng viên cần kiểm tra, chưa phải kết luận dữ liệu lỗi.

Có thể tính số bản dư của một nhóm bằng `COUNT(*) - 1`. Chỉ diễn giải đó là bản gửi lại dư sau khi đã xác nhận các dữ kiện bất biến không xung đột.

### 5.3. Lấy lại các dòng gốc

Nối thêm CTE và câu `SELECT` dưới đây sau khối `WITH` dùng chung. Dấu phẩy đầu tiên tiếp tục danh sách CTE.

```sql
, repeated_events AS (
  SELECT event_id
  FROM in_scope
  GROUP BY event_id
  HAVING COUNT(*) > 1
)
SELECT s.event_id, s.refund_id, s.order_id, s.amount,
       s.occurred_at, s.received_at
FROM in_scope s
JOIN repeated_events d ON s.event_id = d.event_id
ORDER BY s.event_id, s.received_at;
```

`repeated_events` có một dòng cho mỗi mã lặp. Vì vậy phép nối giữ lại các bản nhận của những mã đó, không tạo thêm tổ hợp ngoài dữ liệu gốc.

Để kiểm đếm, giữ nguyên CTE `repeated_events` nhưng thay câu `SELECT` cuối bằng:

```sql
SELECT COUNT(*) AS detail_rows
FROM in_scope s
JOIN repeated_events d ON s.event_id = d.event_id;
```

Không nối hai bản bảng thô theo `order_id` chỉ để tìm mã lặp. Một đơn có nhiều lần thử thanh toán và nhiều thông báo hoàn sẽ tạo tích số dòng. Trong bộ tình huống này, D1 có hai lần thử và ba thông báo hoàn: nối trực tiếp hai tập theo đơn tạo sáu dòng, không phải sáu khoản hoàn.

## 6. Từ “xuất hiện nhiều lần” đến “có xung đột”

### 6.1. Kiểm tra dữ kiện bất biến của event_id

Ghép câu sau vào khối `WITH` dùng chung:

```sql
SELECT event_id,
       COUNT(*) AS received_rows,
       COUNT(DISTINCT refund_id) AS refund_versions,
       COUNT(DISTINCT order_id) AS order_versions,
       COUNT(DISTINCT amount) AS amount_versions,
       COUNT(DISTINCT occurred_at) AS occurred_versions
FROM in_scope
GROUP BY event_id
HAVING COUNT(DISTINCT refund_id) > 1
    OR COUNT(DISTINCT order_id) > 1
    OR COUNT(DISTINCT amount) > 1
    OR COUNT(DISTINCT occurred_at) > 1
ORDER BY event_id;
```

Với giả định các trường đều có giá trị, một thuộc tính có nhiều hơn một giá trị là đủ chứng minh cùng mã sự kiện đang kể hai phiên bản khác nhau.

Không đưa `COUNT(DISTINCT received_at) > 1` vào điều kiện xung đột. Việc nhận lại lúc khác là bình thường theo hợp đồng dữ liệu.

`COUNT(DISTINCT ...)` thường không đếm `NULL`. Nếu dữ liệu thật cho phép thiếu trường, cần quy tắc kiểm tra thiếu riêng trước bước này. Không lấy truy vấn của mẫu không có giá trị thiếu làm bằng chứng rằng dữ liệu thiếu đã hợp lệ.

### 6.2. Kiểm tra dữ kiện bất biến của refund_id

Chỉ kiểm tra `event_id` là chưa đủ. Hai mã sự kiện khác nhau có thể cùng khai một khoản hoàn nhưng gắn sang hai đơn khác nhau.

```sql
SELECT refund_id,
       COUNT(*) AS received_rows,
       COUNT(DISTINCT event_id) AS distinct_events,
       COUNT(DISTINCT order_id) AS order_versions,
       COUNT(DISTINCT amount) AS amount_versions
FROM in_scope
GROUP BY refund_id
HAVING COUNT(DISTINCT order_id) > 1
    OR COUNT(DISTINCT amount) > 1
ORDER BY refund_id;
```

Theo quy ước của bài, nhiều sự kiện cùng báo một `refund_id` không tự động là lỗi. Chỉ cần các sự kiện vẫn thống nhất về đơn và số tiền của khoản hoàn. Đừng thêm điều kiện “nhiều `event_id` là xung đột” khi nghiệp vụ không quy định như vậy.

### 6.3. Trả toàn bộ đơn liên quan để chặn phát hành

Ghép phần sau vào khối `WITH` dùng chung:

```sql
, bad_events AS (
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
  SELECT DISTINCT s.order_id
  FROM in_scope s
  WHERE s.event_id IN (SELECT event_id FROM bad_events)
     OR s.refund_id IN (SELECT refund_id FROM bad_refunds)
)
SELECT order_id, 'REFUND_CONFLICT' AS reason
FROM blocked_orders
ORDER BY order_id;
```

Nếu kết quả có ít nhất một dòng:

- Dừng phát hành toàn bộ bảng đối soát của lần chốt, không chỉ bỏ các đơn bị báo rồi phát hành phần còn lại.
- Chuyển mọi phiên bản liên quan cho bên quản lý hoàn tiền xác minh.
- Không công bố số tiền cuối cùng cho các đơn xung đột.
- Không tự chọn bản đến sau, bản có số tiền lớn hơn hoặc bản có vẻ “hợp lý hơn”.

Nếu không có dòng nào, bước kiểm tra xung đột này đã qua. Điều đó không chứng minh mọi điều kiện đối soát khác đều đã qua; vẫn còn các kiểm tra về thanh toán, đơn thiếu giao dịch và bảng kê đối tác.

## 7. Chỉ sau kiểm tra mới chuẩn hóa về khoản hoàn thật

Sau khi cả hai kiểm tra xung đột đều không trả dòng, có thể đưa dữ liệu về một dòng cho mỗi khoản hoàn trước khi cộng theo đơn:

```sql
, unique_refunds AS (
  SELECT refund_id, order_id, amount
  FROM in_scope
  GROUP BY refund_id, order_id, amount
)
SELECT order_id,
       COUNT(*) AS real_refunds,
       SUM(amount) AS returned
FROM unique_refunds
GROUP BY order_id
ORDER BY order_id;
```

Đây là phần minh họa cộng tiền sau kiểm tra, không phải truy vấn tự chặn phát hành. Quy trình chạy phải bảo đảm không thực hiện bước công bố nếu bước 6 phát hiện xung đột.

Có hai tầng nhóm với hai mục tiêu:

1. `GROUP BY refund_id, order_id, amount` thu về khoản hoàn thật đã được xác nhận nhất quán.
2. `GROUP BY order_id` cộng các khoản hoàn của mỗi đơn.

Nếu có xung đột mà vẫn chạy bước này, các phiên bản khác nhau có thể còn thành nhiều dòng và tiếp tục bị cộng sai.

Không thay bằng `SUM(DISTINCT amount)`. Hàm đó chỉ loại các giá trị tiền bằng nhau, không hiểu mã khoản hoàn. Trong D1, R1 và R2 đều 100.000 đồng nhưng là hai khoản thật khác nhau: tổng hoàn phải là 200.000 đồng.

Cũng không chỉ loại bản trùng theo `event_id` rồi cộng mọi sự kiện. Trường hợp một khoản hoàn được báo bằng hai mã sự kiện khác nhau vẫn phải được tính một lần theo `refund_id`.

## 8. Biến thể độc lập để tự kiểm tra

Mỗi ca bắt đầu lại từ dữ liệu gốc. Chỉ thay dòng E1 nhận lúc 10:02, không cộng dồn các thay đổi.

| Ca | Thay đổi duy nhất hoặc bộ thay đổi của ca |
|---|---|
| X1 | Đổi số tiền thành 120.000 đồng |
| X2 | Giữ 100.000 đồng, đổi đơn thành D2 |
| X3 | Đổi mã sự kiện thành E4 và đơn thành D2, vẫn giữ R1 và 100.000 đồng |
| X4 | Chỉ đổi thời điểm phát sinh thành 10:01 ngày 30/06 |
| X5 | Chỉ đổi mã sự kiện thành E4, vẫn giữ toàn bộ dữ kiện của R1 |

Với mỗi ca, trả lời:

- Truy vấn tìm `event_id` xuất hiện nhiều lần còn trả mã nào?
- Có xung đột ở cấp `event_id`, `refund_id` hay cả hai?
- Những đơn nào phải xác minh?
- Được phát hành kết quả đối soát chưa?
- Nếu hợp lệ, khoản R1 được tính mấy lần?

## 9. Tự đối chiếu

### 9.1. Dữ liệu gốc ở hai mốc

| Chỉ tiêu | Nhận trước 00:00 ngày 01/07 | Nhận trước 08:00 ngày 01/07 |
|---|---:|---:|
| Số dòng trong `in_scope` | 3 | 4 |
| Số `event_id` khác nhau | 2 | 3 |
| Số `refund_id` khác nhau | 2 | 3 |
| Số nhóm mã sự kiện có nhiều dòng | 1 | 1 |
| Số dòng sau nối lấy chi tiết mã lặp | 2 | 2 |
| Số đơn bị chặn do xung đột | 0 | 0 |

Cả hai lần, truy vấn tìm mã lặp trả:

| event_id | received_rows | first_received | last_received |
|---|---:|---|---|
| E1 | 2 | 2026-06-30 10:01 | 2026-06-30 10:02 |

Hai dòng E1 thống nhất về R1, D1, 100.000 đồng và thời điểm phát sinh 10:00. Đây là gửi lại hợp lệ. D1 có hai khoản hoàn thật R1 và R2, tổng 200.000 đồng; ròng sau hoàn là 700.000 đồng ở cả hai mốc.

E3 không có trong lần đầu vì nhận lúc 07:00 ngày 01/07. E3 có trong lần bổ sung vì đã nhận trước 08:00 và phát sinh trước mốc nghiệp vụ. D2 chưa ghi nhận hoàn ở lần đầu, nhưng có 50.000 đồng hoàn ở lần bổ sung; ròng nội bộ tương ứng là 500.000 và 450.000 đồng.

E3 không phải mã lặp. Việc số dòng đầu vào tăng từ ba lên bốn không đồng nghĩa xuất hiện lỗi trùng mới.

### 9.2. Kết quả các biến thể

| Ca | Mã sự kiện nhiều dòng | Kiểm tra phát hiện xung đột | Đơn phải xác minh | Phát hành được chưa? |
|---|---|---|---|---|
| X1 | E1 | E1 có hai số tiền; R1 cũng có hai số tiền | D1 | Chưa |
| X2 | E1 | E1 có hai đơn; R1 cũng thuộc hai đơn | D1, D2 | Chưa |
| X3 | Không có | R1 thuộc hai đơn dù E1 và E4 mỗi mã chỉ có một dòng | D1, D2 | Chưa |
| X4 | E1 | E1 có hai thời điểm phát sinh | D1 | Chưa |
| X5 | Không có | Không có xung đột; E1 và E4 cùng báo đúng một khoản R1 | Không có | Qua bước kiểm tra này |

Các bản thay đổi đều được nhận trước 00:00 và phát sinh trong kỳ, nên kết luận xung đột của mỗi ca giống nhau ở cả hai mốc. Việc E3 vào lần bổ sung không làm thay đổi các kết luận ấy.

X3 minh họa giới hạn quan trọng: truy vấn `GROUP BY event_id HAVING COUNT(*) > 1` không trả dòng, nhưng dữ liệu vẫn xung đột. Phải kiểm tra tiếp cấp khoản hoàn.

X4 không vi phạm quy tắc “một khoản hoàn thuộc một đơn và một số tiền”, nhưng vi phạm quy tắc bất biến của sự kiện. Vì vậy không được bỏ kiểm tra `occurred_at`.

X5 vẫn tính R1 đúng một lần. Cả hai mốc cho cùng số tiền như dữ liệu gốc ở mốc tương ứng. Chỉ đổi giờ nhận trong cùng cửa sổ, không đổi dữ kiện bất biến, cũng không tạo xung đột; đổi giờ nhận ra ngoài cửa sổ có thể làm thay đổi tập dữ liệu được xét.

## 10. Diễn đạt thành yêu cầu và tiêu chí nghiệm thu

Một đặc tả “hệ thống phải xử lý dữ liệu trùng” còn quá mơ hồ. Có thể viết rõ hơn:

> Trong mỗi lần chốt, hệ thống kiểm tra dữ liệu hoàn thuộc kỳ nghiệp vụ và đã nhận trước mốc nhận dữ liệu. Hệ thống báo các mã sự kiện có nhiều bản nhận, kiểm tra tính nhất quán của bộ dữ kiện sự kiện và khoản hoàn. Bản gửi lại hợp lệ không làm tăng tiền hoàn. Khi có xung đột, hệ thống liệt kê mọi đơn liên quan với lý do REFUND_CONFLICT và không phát hành bảng đối soát cho tới khi xác minh.

Các tiêu chí nghiệm thu có thể kiểm chứng:

| Đầu vào | Kết quả mong đợi |
|---|---|
| Hai dòng cùng E1, chỉ khác giờ nhận | E1 có hai bản nhận, không có xung đột, R1 tính một lần |
| Hai khoản R1 và R2 có cùng số tiền | Giữ cả hai khoản khi cộng tiền |
| E1 có hai số tiền khác nhau | Chặn phát hành, báo D1 |
| E1 và E4 cùng R1 nhưng khác đơn | Chặn phát hành, báo cả D1 và D2 |
| Cùng E1 nhưng khác thời điểm phát sinh | Chặn phát hành dù số tiền không đổi |
| Sự kiện nhận sau mốc đầu nhưng trước mốc bổ sung | Chỉ tham gia lần bổ sung nếu vẫn thuộc kỳ nghiệp vụ |

### Ai xử lý sau khi SQL phát hiện?

- **BA:** xác nhận quy tắc khóa, cửa sổ dữ liệu, cách phân loại và bằng chứng cần có; không tự quyết phiên bản tiền nào là đúng.
- **Bên quản lý hoàn tiền:** xác minh bản ghi nguồn và kết luận khoản hoàn thực tế, bao gồm các phiên bản liên quan đến tất cả đơn bị ảnh hưởng.
- **Đội tích hợp/dữ liệu:** cung cấp bản thông báo gốc, dấu thời gian nhận và dấu vết xử lý; sửa việc gửi hoặc nạp dữ liệu theo kết luận đã xác minh.
- **Người phụ trách đối soát:** giữ trạng thái chặn, lưu quyết định xác minh và chỉ phát hành khi các kiểm tra bắt buộc đã qua.

Sau xác minh, lưu vết kết luận rồi chạy lại với cùng kỳ nghiệp vụ và mốc nhận đã công bố. Không âm thầm chuyển sang dữ liệu mới nhất để làm biến mất lỗi của lần chốt cũ.

## 11. Những lỗi cần tránh

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Thấy `COUNT(*) > 1` là kết luận có hai khoản hoàn | Đếm bản nhận, không đếm khoản tiền thật | Đọc khóa nghiệp vụ và kiểm tra dữ kiện bất biến |
| Nhóm thêm giờ nhận khi tìm mã sự kiện lặp | Tách các bản gửi lại ra nhiều nhóm | Nhóm theo `event_id` |
| Nhóm theo đơn rồi coi nhóm nhiều dòng là lỗi | Một đơn được phép có nhiều khoản hoàn | Kiểm tra đúng cấp sự kiện và khoản hoàn |
| Chỉ kiểm tra event_id | Bỏ lọt một refund_id mâu thuẫn ở hai mã sự kiện | Kiểm tra thêm `refund_id` |
| Dùng `SUM(DISTINCT amount)` để bỏ trùng | Xóa nhầm hai khoản thật bằng tiền nhau | Chuẩn hóa theo mã khoản hoàn sau kiểm tra |
| Lấy bản nhận muộn nhất làm bản đúng | Thứ tự nhận không chứng minh tính đúng | Chuyển xung đột để xác minh |
| Dùng toàn bộ dữ liệu hiện có cho mọi lần chốt | Không tái hiện được kết quả tại từng mốc | Cố định kỳ nghiệp vụ và mốc nhận |
| Chỉ báo một đơn khi cùng mã lan sang hai đơn | Che khuất phạm vi ảnh hưởng | Lấy mọi đơn của nhóm khóa xung đột |

## 12. Bài nộp

Nộp các truy vấn chỉ đọc và một bản giải thích ngắn gồm:

1. Các con số kiểm đếm cho hai mốc nhận dữ liệu.
2. Danh sách mã sự kiện nhiều bản và các dòng gốc làm bằng chứng.
3. Kết quả hai kiểm tra xung đột.
4. Kết luận riêng cho X1–X5, không cộng dồn các ca.
5. Người xử lý, điều kiện gỡ chặn và mốc dùng để chạy lại.

Điểm cốt lõi: **GROUP BY và HAVING tìm ra nhóm đáng chú ý; hợp đồng dữ liệu mới quyết định nhóm ấy là gửi lại hợp lệ hay xung đột phải chặn.**

