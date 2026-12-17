# Phân biệt INNER JOIN và LEFT JOIN khi đơn chưa có thanh toán

## Mục tiêu

Sau bài này, bạn có thể:

- Chọn kiểu nối theo tập đơn cần kiểm tra, thay vì theo thói quen viết SQL.
- Giữ lại đơn chưa có lần thử thanh toán và phân biệt nó với đơn chưa có lần thanh toán thành công.
- Đặt điều kiện `PAID` đúng chỗ, đếm đúng lần thử và tránh coi dòng giữ lại của `LEFT JOIN` là giao dịch thật.
- Diễn đạt tiêu chí đối soát để BA, kỹ thuật và vận hành cùng hiểu một kết quả.

Trong phân tích nghiệp vụ, một dòng không xuất hiện có thể chính là vấn đề cần tìm. Báo cáo “tất cả đơn đã tạo nhưng chưa thu được tiền” sẽ sai ngay từ phạm vi nếu truy vấn loại những đơn không có thanh toán.

## 1. Chọn tập cần bảo toàn trước khi chọn JOIN

Giả sử có hai bảng:

- `orders`: mỗi dòng là một đơn, khóa là `order_id`.
- `attempts`: mỗi dòng là một lần thử thanh toán, khóa là `attempt_id`. Một đơn có thể có nhiều lần thử.

Hai bảng có quan hệ **một đơn → không, một hoặc nhiều lần thử**.

| Câu hỏi nghiệp vụ | Tập phải xuất hiện trong kết quả | Cách nối thích hợp |
|---|---|---|
| Những đơn nào có lần thử thanh toán? | Chỉ các đơn khớp ít nhất một lần thử | `orders INNER JOIN attempts` |
| Mọi đơn có những lần thử nào, kể cả chưa thử? | Tất cả đơn nội bộ | `orders LEFT JOIN attempts` |
| Mọi đơn có lần thanh toán thành công nào? | Tất cả đơn; phần thanh toán có thể trống | `LEFT JOIN`, điều kiện `PAID` trong `ON` |
| Đơn nào chưa có lần thử? | Các đơn không khớp bản ghi lần thử nào | `LEFT JOIN` rồi lọc khóa phía phải là `NULL` |

**INNER JOIN** chỉ trả các cặp dòng thỏa điều kiện nối. Nếu một đơn không có lần thử tương ứng, đơn đó biến mất khỏi kết quả.

**LEFT JOIN** trả mọi dòng bên trái. Khi không có dòng bên phải thỏa điều kiện nối, SQL tạo một dòng kết quả với các cột bên phải là `NULL`. Đây không phải một giao dịch mới.

Cả hai kiểu nối đều có thể trả nhiều dòng cho một đơn. `LEFT JOIN` bảo toàn sự hiện diện của đơn, **không bảo đảm mỗi đơn chỉ còn một dòng**.

## 2. Dữ liệu thực hành: phần đơn và lần thử của Minh An

Cửa hàng Minh An chốt giao dịch phát sinh trước **00:00 ngày 01/07/2026, giờ Việt Nam**. Trong phần dữ liệu này, mọi lần thử đều trước giờ chốt; chỉ `PAID` được tính tiền. Tiền là VND nguyên, không phí, các trường đều có giá trị.

Bài này chỉ khảo sát quan hệ đơn – lần thử. Tiền đã thu chưa trừ hoàn không phải ròng nội bộ của toàn bài đối soát. Việc nhận thêm sự kiện hoàn vào lần chốt bổ sung không làm thay đổi các dòng `orders` và `attempts` dưới đây.

### Đơn hàng

| order_id | amount |
|---|---:|
| D1 | 900000 |
| D2 | 500000 |
| D3 | 300000 |
| D4 | 200000 |

### Lần thử thanh toán

| attempt_id | order_id | state | amount |
|---|---|---|---:|
| A1 | D1 | FAILED | 900000 |
| A2 | D1 | PAID | 900000 |
| A3 | D2 | PAID | 500000 |
| A4 | D4 | PAID | 200000 |

D1 có lần thất bại rồi lần thành công. Không được tính cả hai lần thành tiền đã thu. D3 là một đơn có thật nhưng chưa có lần thử.

Dùng khối CTE sau làm đầu mỗi truy vấn. Ghép **một** câu `SELECT` trong các phần tiếp theo ngay sau dấu ngoặc cuối; không đặt dấu chấm phẩy giữa CTE và `SELECT`.

```sql
WITH orders(order_id, amount) AS (
  VALUES ('D1',900000),('D2',500000),
         ('D3',300000),('D4',200000)
), attempts(attempt_id, order_id, state, amount) AS (
  VALUES ('A1','D1','FAILED',900000),
         ('A2','D1','PAID',900000),
         ('A3','D2','PAID',500000),
         ('A4','D4','PAID',200000)
)
```

Trước khi tính tiền, hợp đồng dữ liệu cần xác nhận số tiền là số nguyên dương, khóa có giá trị và đơn vị là VND. Dữ liệu mẫu đã thỏa các điều kiện đó. Không dùng `JOIN` để che lỗi khóa lặp hay số tiền không hợp lệ.

## 3. INNER JOIN: chỉ giữ các đơn có lần thử

```sql
SELECT o.order_id, o.amount AS order_amount,
       a.attempt_id, a.state, a.amount AS attempt_amount
FROM orders o
INNER JOIN attempts a ON o.order_id = a.order_id
ORDER BY o.order_id, a.attempt_id;
```

Kết quả có **4 dòng nhưng chỉ 3 mã đơn**:

| order_id | order_amount | attempt_id | state | attempt_amount |
|---|---:|---|---|---:|
| D1 | 900000 | A1 | FAILED | 900000 |
| D1 | 900000 | A2 | PAID | 900000 |
| D2 | 500000 | A3 | PAID | 500000 |
| D4 | 200000 | A4 | PAID | 200000 |

D3 không xuất hiện. Vì vậy, không thể nhìn kết quả này rồi kết luận “không có đơn chưa thanh toán”.

Điểm dễ nhầm là số dòng kết quả bằng số đơn nguồn: cả hai đều là 4. Tuy nhiên, D1 bị lặp và D3 bị mất. **Đếm tổng dòng chưa đủ; phải kiểm tra cả mã đơn và mức chi tiết của mỗi dòng.**

Truy vấn này phù hợp khi người dùng thật sự muốn danh sách lần thử gắn với đơn nội bộ. Nó không phù hợp làm nền cho danh sách mọi đơn cần đối soát.

## 4. LEFT JOIN: giữ D3 nhưng không tự gom D1

Chỉ đổi `INNER JOIN` thành `LEFT JOIN`:

```sql
SELECT o.order_id, o.amount AS order_amount,
       a.attempt_id, a.state, a.amount AS attempt_amount
FROM orders o
LEFT JOIN attempts a ON o.order_id = a.order_id
ORDER BY o.order_id, a.attempt_id;
```

Kết quả có **5 dòng, đủ 4 mã đơn**:

| order_id | order_amount | attempt_id | state | attempt_amount |
|---|---:|---|---|---:|
| D1 | 900000 | A1 | FAILED | 900000 |
| D1 | 900000 | A2 | PAID | 900000 |
| D2 | 500000 | A3 | PAID | 500000 |
| D3 | 300000 | NULL | NULL | NULL |
| D4 | 200000 | A4 | PAID | 200000 |

Ở dòng D3:

- `o.amount = 300000` là giá trị đơn, không phải tiền đã thu.
- `a.amount IS NULL` nghĩa là không có lần thử khớp, không phải một lần thanh toán trị giá 0.
- `a.attempt_id IS NULL` là bằng chứng không khớp trong dữ liệu đã nhận, vì khóa lần thử nguồn được quy định không rỗng.

Ở D1, giá trị đơn xuất hiện hai lần. Nếu cộng `o.amount` sau phép nối này, tổng sẽ thành **2800000**, thay vì tổng giá trị bốn đơn là **1900000**. Đó là lỗi nhân dòng, không phải phát sinh thêm doanh thu.

### Tìm đúng đơn chưa có lần thử

```sql
SELECT o.order_id, o.amount
FROM orders o
LEFT JOIN attempts a ON o.order_id = a.order_id
WHERE a.attempt_id IS NULL
ORDER BY o.order_id;
```

Kết quả là D3, số tiền đơn 300000.

Dùng `IS NULL`, không dùng `= NULL`. Điều kiện so sánh bằng với `NULL` không trả về đúng theo cách so sánh giá trị thông thường.

## 5. Điều kiện PAID trong ON và WHERE không có cùng ý nghĩa

Yêu cầu “hiện mọi đơn, kèm lần thanh toán thành công nếu có” cần giữ cả đơn không có lần `PAID`.

### Cách giữ mọi đơn: điều kiện trạng thái trong ON

```sql
SELECT o.order_id,
       a.attempt_id,
       a.amount AS paid_amount
FROM orders o
LEFT JOIN attempts a
  ON o.order_id = a.order_id
 AND a.state = 'PAID'
ORDER BY o.order_id, a.attempt_id;
```

`ON` xác định bản ghi bên phải nào được xem là khớp. Nếu không có lần `PAID`, `LEFT JOIN` vẫn giữ đơn với các cột bên phải là `NULL`.

### Cách làm mất đơn chưa thu: điều kiện trạng thái trong WHERE

```sql
SELECT o.order_id,
       a.attempt_id,
       a.amount AS paid_amount
FROM orders o
LEFT JOIN attempts a ON o.order_id = a.order_id
WHERE a.state = 'PAID'
ORDER BY o.order_id, a.attempt_id;
```

`WHERE` lọc kết quả sau phép nối về mặt logic. Dòng D3 có `a.state = NULL`, không thỏa `a.state = 'PAID'`, nên bị loại. Với điều kiện này, kết quả chỉ còn các lần `PAID` khớp đơn, tương đương dùng `INNER JOIN` với điều kiện `PAID`.

| Vị trí điều kiện | Số dòng ở dữ liệu mẫu | D3 có còn không? |
|---|---:|---|
| `INNER JOIN`, không lọc trạng thái | 4 | Không |
| `LEFT JOIN`, không lọc trạng thái | 5 | Có |
| `LEFT JOIN ... ON ... AND state = 'PAID'` | 4 | Có |
| `LEFT JOIN ... WHERE state = 'PAID'` | 3 | Không |

Không sửa bằng mẹo `WHERE a.state = 'PAID' OR a.attempt_id IS NULL` nếu yêu cầu là giữ mọi đơn. Một đơn có lần thử nhưng tất cả đều `FAILED` sẽ có dòng khớp, không có khóa `NULL`, rồi vẫn bị loại. Dữ liệu hiện tại không có đơn thuộc trường hợp này; đó là lý do cần đặc tả cả trường hợp biên khi nghiệm thu.

### “Chưa có lần thử” khác “chưa có PAID”

Để tìm đơn chưa có lần thành công:

```sql
SELECT o.order_id, o.amount
FROM orders o
LEFT JOIN attempts a
  ON o.order_id = a.order_id
 AND a.state = 'PAID'
WHERE a.attempt_id IS NULL
ORDER BY o.order_id;
```

Với dữ liệu mẫu, hai câu hỏi đều trả D3. Nhưng chúng không đồng nghĩa:

- Nối tất cả lần thử rồi kiểm tra khóa `NULL`: chưa có bất kỳ lần thử nào.
- Chỉ nối lần `PAID` rồi kiểm tra khóa `NULL`: chưa có lần thanh toán thành công, có thể đã thử thất bại.

Không đặt tên cả hai kết quả là “chưa thử thanh toán”.

## 6. Đếm và cộng sau LEFT JOIN

Xét truy vấn:

```sql
SELECT o.order_id,
       COUNT(*) AS rows_after_join,
       COUNT(a.attempt_id) AS tries,
       SUM(CASE WHEN a.state = 'PAID'
                THEN a.amount ELSE 0 END) AS paid
FROM orders o
LEFT JOIN attempts a ON o.order_id = a.order_id
GROUP BY o.order_id
ORDER BY o.order_id;
```

Với D3, `COUNT(*) = 1` nhưng `COUNT(a.attempt_id) = 0`.

- `COUNT(*)` đếm mọi dòng kết quả, kể cả dòng được giữ lại với cột phải là `NULL`.
- `COUNT(a.attempt_id)` bỏ qua `NULL`, nên đếm số lần thử khớp.
- `SUM(CASE ...)` chỉ cộng tiền của lần `PAID`. Nhánh `ELSE 0` khiến D3 có tiền đã thu bằng 0.

Không dùng `COUNT(*)` để gọi là “số lần thanh toán” sau `LEFT JOIN`. Cũng không dùng `SUM(a.amount)` không xét trạng thái: A1 thất bại không tạo tiền đã thu.

### Một dòng mỗi đơn: tổng hợp trước rồi nối

Khi đầu ra cần một dòng trên mỗi đơn, hãy đưa bảng nhiều dòng về cùng mức chi tiết trước khi nối:

```sql
-- Ghép CTE này ngay sau CTE attempts, trước SELECT.
, collected AS (
  SELECT order_id,
         COUNT(*) AS tries,
         SUM(CASE WHEN state = 'PAID' THEN 1 ELSE 0 END) AS paid_count,
         SUM(CASE WHEN state = 'PAID' THEN amount ELSE 0 END) AS paid
  FROM attempts
  GROUP BY order_id
)
SELECT o.order_id,
       o.amount AS order_amount,
       COALESCE(c.tries, 0) AS tries,
       COALESCE(c.paid_count, 0) AS paid_count,
       COALESCE(c.paid, 0) AS paid,
       CASE WHEN c.order_id IS NULL THEN 'NO_ATTEMPT'
            WHEN c.paid_count = 0 THEN 'NO_PAID'
            ELSE 'HAS_PAID' END AS payment_status
FROM orders o
LEFT JOIN collected c ON o.order_id = c.order_id
ORDER BY o.order_id;
```

`collected` có tối đa một dòng mỗi đơn nên không nhân giá trị đơn khi nối về `orders`.

`COALESCE` giúp trình bày số tiền đã thu là 0 khi chưa có bản ghi tổng hợp; nó không tự phân loại nguyên nhân. Phân loại vẫn dựa trên sự hiện diện của khóa và số lần `PAID`.

Giới hạn của kết quả này:

- `HAS_PAID` nghĩa là có ít nhất một lần `PAID`, không tự chứng minh đã thu đúng bằng giá trị đơn.
- Nếu một đơn có nhiều lần `PAID`, truy vấn cộng tất cả các lần đó. Cần quy tắc nghiệp vụ để xác minh có thu thừa hay không.
- `paid` chưa trừ tiền hoàn. Không đổi tên cột này thành `internal_net`.

## 7. Bảo toàn bên trái chưa đủ cho toàn bộ đối soát

Trong bộ dữ liệu Minh An, bảng kê đối tác có:

| order_id | net |
|---|---:|
| D1 | 700000 |
| D2 | 440000 |
| D9 | 80000 |

`orders LEFT JOIN statement` giữ được D3 và D4 nhưng không thể tự sinh D9, vì D9 chỉ có ở bên phải. Nếu yêu cầu là đối chiếu mọi mã ở cả nội bộ lẫn đối tác, cần xác định tập mã rộng hơn:

```sql
-- Khi orders và statement đã được khai báo trong cùng khối WITH:
, ids AS (
  SELECT order_id FROM orders
  UNION
  SELECT order_id FROM statement
)
SELECT i.order_id,
       o.amount AS order_amount,
       s.net AS external_net
FROM ids i
LEFT JOIN orders o ON i.order_id = o.order_id
LEFT JOIN statement s ON i.order_id = s.order_id
ORDER BY i.order_id;
```

Tập `ids` có 5 mã: D1, D2, D3, D4, D9. Dùng `UNION` để mỗi mã chỉ xuất hiện một lần.

Đây mới là kiểm tra phạm vi hiện diện, chưa tính ròng hay chênh lệch. Khi nối thêm tiền hoàn, phải xác minh xung đột, khử lặp theo định danh khoản hoàn và tổng hợp về mỗi đơn trước khi nối. Đổi `INNER JOIN` thành `LEFT JOIN` không giải quyết được sự nhân dòng khi nối nhiều bảng chi tiết.

## 8. Bài thực hành tự làm

Chỉ dùng bốn đơn và bốn lần thử trong mục 2. Mỗi truy vấn là truy vấn chỉ đọc.

1. Viết hai truy vấn liệt kê lần thử: một dùng `INNER JOIN`, một dùng `LEFT JOIN`. Ghi số dòng và số mã đơn khác nhau sau mỗi phép nối.
2. Viết truy vấn giữ mọi đơn nhưng chỉ gắn lần `PAID`. Sau đó chuyển điều kiện trạng thái xuống `WHERE` và giải thích dòng bị mất.
3. Tìm đơn chưa có lần thử, rồi tìm đơn chưa có lần `PAID`. Ghi rõ ý nghĩa từng danh sách dù chúng hiện trùng nhau.
4. Tạo một dòng mỗi đơn với `tries`, `paid_count`, `paid` và `payment_status`. Không cộng tiền của lần thất bại.
5. Chứng minh vì sao không được dùng `COUNT(*)` làm số lần thử sau `LEFT JOIN` và không được cộng trực tiếp `o.amount` trên kết quả nối chi tiết.
6. Viết hai tiêu chí nghiệm thu: một cho sự hiện diện của D3, một cho cách tính tiền đã thu của D1. Nêu người cần xử lý nếu D3 chưa có lần thử là dấu hiệu bất thường.

Nộp truy vấn, bảng kết quả theo đơn và một giải thích ngắn về tập dữ liệu mà báo cáo bảo toàn.

## 9. Tự đối chiếu

### Kiểm tra số dòng và mức chi tiết

| Bước | Số dòng | Số mã đơn khác nhau | Nhận xét |
|---|---:|---:|---|
| `orders` | 4 | 4 | Một dòng mỗi đơn |
| `attempts` | 4 | 3 | D1 có hai lần thử |
| `orders INNER JOIN attempts` | 4 | 3 | Mất D3 |
| `orders LEFT JOIN attempts` | 5 | 4 | D1 hai dòng; D3 một dòng không khớp |
| `LEFT JOIN` chỉ gắn `PAID` trong `ON` | 4 | 4 | Giữ D3 với phần thanh toán trống |
| `LEFT JOIN` rồi `WHERE state = 'PAID'` | 3 | 3 | Mất D3 |
| `orders LEFT JOIN collected` | 4 | 4 | Một dòng mỗi đơn |

Chỉ có D3 trong danh sách chưa có lần thử và trong danh sách chưa có `PAID` của dữ liệu mẫu.

### Kết quả một dòng mỗi đơn

| order_id | order_amount | tries | paid_count | paid | payment_status |
|---|---:|---:|---:|---:|---|
| D1 | 900000 | 2 | 1 | 900000 | HAS_PAID |
| D2 | 500000 | 1 | 1 | 500000 | HAS_PAID |
| D3 | 300000 | 0 | 0 | 0 | NO_ATTEMPT |
| D4 | 200000 | 1 | 1 | 200000 | HAS_PAID |

Tổng tiền đã thu là **1600000**. Tổng giá trị đơn là **1900000**. Khoảng cách 300000 trong phần dữ liệu này nằm ở D3; không được lấy khoảng cách đó làm chênh lệch ròng với đối tác vì chưa xét hoàn tiền và bảng kê.

Ở truy vấn đếm sau nối chi tiết:

| order_id | rows_after_join | tries | paid |
|---|---:|---:|---:|
| D1 | 2 | 2 | 900000 |
| D2 | 1 | 1 | 500000 |
| D3 | 1 | 0 | 0 |
| D4 | 1 | 1 | 200000 |

Tổng `rows_after_join` là 5, còn tổng `tries` là 4. Cộng giá trị đơn trên 5 dòng sẽ tính D1 hai lần.

### Tiêu chí nghiệm thu và người xử lý

- **Giữ đủ tập đơn:** Với dữ liệu mẫu, báo cáo một dòng mỗi đơn phải có đúng D1–D4, mỗi mã một dòng. D3 có `tries = 0`, `paid = 0` và trạng thái `NO_ATTEMPT`; không được biến mất.
- **Đúng ý nghĩa tiền thu:** D1 có hai lần thử nhưng chỉ một lần `PAID`; tiền đã thu là 900000, không phải 1800000.
- **Không suy diễn quá dữ liệu:** D3 được đưa vào danh sách kiểm tra, không bị tự động đổi thành đơn hủy, gian lận hay thanh toán lỗi.

BA xác nhận phạm vi và tên trạng thái với chủ quy trình. Vận hành thanh toán kiểm tra D3 có đúng là chưa khởi tạo thanh toán hay không; kỹ thuật tích hợp kiểm tra nếu vận hành có bằng chứng đã thử nhưng dữ liệu chưa về. Kế toán chỉ dùng kết quả đã đủ quy tắc tính ròng cho bước đối soát tài chính, không coi bảng tiền thu này là bảng chốt cuối cùng.

## 10. Checklist trước khi bàn giao truy vấn

- Tập cần giữ là mọi đơn, chỉ đơn có giao dịch, hay mọi mã của cả hai phía?
- Dòng kết quả đang đại diện một đơn hay một lần thử?
- Điều kiện trên bảng phải đặt trong `ON` hay thực sự cần lọc bỏ dòng bằng `WHERE`?
- Khóa dùng kiểm tra không khớp có được bảo đảm không rỗng ở nguồn?
- Đã phân biệt `COUNT(*)`, số lần thử và số lần `PAID`?
- Bảng nhiều dòng đã được tổng hợp trước khi nối sang các bảng chi tiết khác?
- Tên cột có phân biệt giá trị đơn, tiền đã thu và ròng sau hoàn?
- Có tiêu chí kiểm tra D3 vẫn hiện diện và D1 không bị cộng tiền hai lần?

**Nguyên tắc cốt lõi:** chọn `JOIN` theo điều bạn không được phép bỏ sót. Với báo cáo phải giữ đơn chưa có thanh toán, bảo toàn tập đơn bằng `LEFT JOIN`, rồi kiểm soát điều kiện lọc và mức chi tiết trước khi đếm hoặc cộng.
