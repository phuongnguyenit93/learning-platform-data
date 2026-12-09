# SELECT, FROM và WHERE theo ý nghĩa logic của truy vấn

Trong SQL, một câu truy vấn cơ bản thường có dạng `SELECT ... FROM ... WHERE ...`. Ba mệnh đề này đảm nhiệm ba vai trò khác nhau: `FROM` xác định nguồn dòng cần xét, `WHERE` giữ lại những dòng thỏa điều kiện, còn `SELECT` xác định các biểu thức và cột xuất hiện trong kết quả.

Để đọc truy vấn chính xác, cần phân biệt **thứ tự viết cú pháp** với **thứ tự xử lý logic**. Văn bản SQL bắt đầu bằng `SELECT`, nhưng khi diễn giải ý nghĩa của một truy vấn đơn giản, ta hình dung hệ thống lấy nguồn từ `FROM`, lọc dòng bằng `WHERE`, rồi tạo các cột kết quả bằng `SELECT`. Đây là mô hình ngữ nghĩa giúp suy luận về kết quả; bộ tối ưu có thể chọn kế hoạch vật lý khác nếu vẫn bảo toàn ngữ nghĩa.

## 1. Mô hình ba bước: nguồn, lọc và chiếu

Hãy xem bảng `orders` có các cột `order_id`, `customer_id`, `status` và `amount`:

| order_id | customer_id | status | amount |
| ---: | --- | --- | ---: |
| 101 | C01 | PAID | 500000 |
| 102 | C02 | PENDING | 300000 |
| 103 | C01 | PAID | 250000 |
| 104 | C03 | CANCELLED | 150000 |
| 105 | C02 | PAID | 300000 |
| 106 | C04 | PAID | NULL |

Yêu cầu: lấy mã đơn, mã khách hàng và số tiền của các đơn đã thanh toán có số tiền ít nhất 200000.

```sql
SELECT order_id, customer_id, amount
FROM orders
WHERE status = 'PAID'
  AND amount >= 200000;
```

Có thể đọc truy vấn theo ba câu hỏi:

1. `FROM orders`: dữ liệu được lấy từ nguồn nào?
2. `WHERE status = 'PAID' AND amount >= 200000`: dòng nào đủ điều kiện được giữ lại?
3. `SELECT order_id, customer_id, amount`: với mỗi dòng còn lại, cần đưa những giá trị nào vào kết quả?

Kết quả gồm các đơn 101, 103 và 105. Đơn 102 và 104 bị loại vì trạng thái không phải `PAID`. Đơn 106 có trạng thái `PAID`, nhưng phép so sánh `amount >= 200000` cho kết quả `UNKNOWN` do `amount` là `NULL`; `WHERE` không giữ dòng này.

Đây chính là cách nhìn khai báo: truy vấn mô tả tập dòng và hình dạng kết quả cần nhận. Người viết không chỉ định cơ sở dữ liệu phải đọc từng dòng theo thứ tự nào, dùng chỉ mục gì hay lưu các dòng trung gian ở đâu.

## 2. FROM: xác định nguồn dòng

`FROM` chỉ ra bảng, view, CTE, bảng dẫn xuất hoặc tổ hợp nguồn mà truy vấn sẽ xét. Trong mô hình quan hệ, ta có thể xem nguồn này như một quan hệ đầu vào. Trong SQL thực tế, kết quả trung gian thường có ngữ nghĩa đa tập (*bag*), nghĩa là một dòng có thể xuất hiện nhiều lần.

### 2.1. Một bảng làm nguồn

```sql
SELECT order_id, status
FROM orders;
```

Truy vấn lấy các dòng từ `orders`, rồi chọn hai cột để hiển thị. Không có `WHERE`, nên không có điều kiện lọc dòng. Nếu bảng có 1000 dòng, truy vấn về mặt logic xét tất cả các dòng đó, dù engine có thể dùng chỉ mục, partition pruning hoặc cách đọc khác để thực thi.

### 2.2. Bí danh bảng và định danh cột

Có thể đặt bí danh để câu truy vấn gọn và làm rõ nguồn của cột:

```sql
SELECT o.order_id, o.amount
FROM orders AS o
WHERE o.status = 'PAID';
```

`o` là bí danh của nguồn `orders`. Khi truy vấn nhiều bảng có cột trùng tên như `id`, nên viết tên cột kèm bí danh, ví dụ `o.id` hoặc `c.id`, để tránh nhập nhằng và thể hiện rõ cột đến từ đâu.

### 2.3. Nhiều nguồn và phép kết hợp

Khi truy vấn cần dữ liệu từ nhiều bảng, `FROM` kết hợp các nguồn. Cách phổ biến là viết phép `JOIN` tường minh:

```sql
SELECT o.order_id, c.customer_name
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
WHERE o.status = 'PAID';
```

Về ý nghĩa, `FROM` cùng `JOIN ... ON` tạo các dòng kết hợp giữa đơn hàng và khách hàng theo khóa liên kết. `WHERE` sau đó lọc các dòng kết hợp theo trạng thái đơn. `SELECT` chiếu kết quả thành mã đơn và tên khách hàng.

Nếu đưa nhiều bảng vào `FROM` mà không nêu điều kiện kết hợp, ta có thể tạo tích Descartes: mỗi dòng của nguồn thứ nhất kết hợp với mỗi dòng của nguồn thứ hai. Số dòng trung gian có thể tăng rất lớn. Dùng `JOIN` và điều kiện `ON` rõ ràng giúp diễn đạt quan hệ kết hợp chính xác hơn.

### 2.4. ON và WHERE trong phép nối ngoài

Với `INNER JOIN`, điều kiện trong `ON` và một số điều kiện tương ứng đặt ở `WHERE` có thể cho cùng kết quả. Nhưng với `LEFT JOIN`, vị trí điều kiện có thể làm thay đổi ý nghĩa.

```sql
-- Giữ mọi khách hàng; chỉ ghép đơn đã thanh toán nếu có.
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
 AND o.status = 'PAID';
```

Điều kiện trạng thái nằm trong `ON`, nên khách hàng không có đơn đã thanh toán vẫn xuất hiện với các cột đơn hàng mang `NULL`.

```sql
-- Chỉ giữ dòng kết quả có đơn đã thanh toán.
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE o.status = 'PAID';
```

Ở truy vấn thứ hai, các dòng không ghép được có `o.status = NULL`; điều kiện `WHERE` trở thành `UNKNOWN` và loại chúng. Kết quả vì thế không còn giữ những khách hàng không có đơn đã thanh toán. Đặt điều kiện ở `ON` hay `WHERE` là quyết định ngữ nghĩa, không chỉ là cách trình bày.

## 3. WHERE: xác định dòng nào được giữ

`WHERE` nhận một biểu thức điều kiện, thường được gọi là predicate. Với mỗi dòng ứng viên từ nguồn `FROM`, hệ quản trị đánh giá điều kiện. Trong logic SQL:

- `TRUE`: giữ dòng.
- `FALSE`: loại dòng.
- `UNKNOWN`: loại dòng.

Vì thế, câu “WHERE loại các dòng sai” chưa đầy đủ. `WHERE` chỉ giữ các dòng mà predicate cho kết quả `TRUE`.

### 3.1. So sánh và kết hợp điều kiện

```sql
SELECT order_id, amount
FROM orders
WHERE status = 'PAID'
  AND amount >= 200000;
```

`AND` yêu cầu cả hai điều kiện đều đúng. `OR` cho phép một trong các điều kiện đúng; `NOT` phủ định kết quả logic. Khi kết hợp nhiều toán tử, nên dùng dấu ngoặc để thể hiện rõ ý định:

```sql
SELECT order_id
FROM orders
WHERE status = 'PAID'
  AND (amount >= 500000 OR customer_id = 'C02');
```

Truy vấn trên lấy đơn đã thanh toán và đồng thời thỏa ít nhất một trong hai điều kiện về số tiền hoặc khách hàng.

### 3.2. NULL và logic ba giá trị

`NULL` biểu thị giá trị thiếu hoặc chưa biết theo ngữ nghĩa SQL. Nó không giống số 0, chuỗi rỗng hay giá trị `FALSE`.

```sql
SELECT order_id
FROM orders
WHERE amount = NULL;
```

Đây không phải cách kiểm tra cột `amount` có `NULL`. Phép so sánh thông thường với `NULL` cho kết quả `UNKNOWN`. Hãy dùng:

```sql
SELECT order_id
FROM orders
WHERE amount IS NULL;
```

Tương tự, dùng `IS NOT NULL` để chọn dòng có giá trị đã biết.

Một điểm dễ nhầm là:

```sql
WHERE status <> 'PAID'
```

không giữ các dòng có `status IS NULL`, vì `NULL <> 'PAID'` cũng là `UNKNOWN`. Nếu nghiệp vụ muốn lấy cả trạng thái khác `PAID` lẫn trạng thái chưa biết, phải viết rõ:

```sql
WHERE status <> 'PAID'
   OR status IS NULL
```

Không nên tự động thay `NULL` bằng một giá trị giả định nếu điều đó làm thay đổi ý nghĩa nghiệp vụ. `COALESCE` có thể hữu ích khi đặc tả thật sự quy định giá trị thay thế, nhưng cần hiểu rằng nó biến một giá trị chưa biết thành một giá trị cụ thể cho phép tính.

### 3.3. WHERE lọc dòng trước khi chiếu kết quả

Trong mô hình logic của truy vấn đơn giản, `WHERE` làm việc trên các dòng từ `FROM`, trước khi `SELECT` tạo danh sách cột đầu ra. Vì vậy, bí danh được khai báo trong danh sách `SELECT` thường không dùng được trong `WHERE` của cùng cấp truy vấn:

```sql
-- Không nên giả định adjusted_amount có thể dùng trong WHERE.
SELECT amount * 1.1 AS adjusted_amount
FROM orders
WHERE adjusted_amount > 500000;
```

Trong nhiều hệ quản trị, truy vấn trên không hợp lệ vì `adjusted_amount` chưa thuộc phạm vi tên mà `WHERE` có thể tham chiếu. Có thể lặp lại biểu thức:

```sql
SELECT amount * 1.1 AS adjusted_amount
FROM orders
WHERE amount * 1.1 > 500000;
```

Hoặc đưa phép tính vào truy vấn con/CTE rồi lọc ở lớp ngoài:

```sql
WITH adjusted AS (
    SELECT order_id, amount * 1.1 AS adjusted_amount
    FROM orders
)
SELECT order_id, adjusted_amount
FROM adjusted
WHERE adjusted_amount > 500000;
```

Một số dialect có ngoại lệ hoặc phần mở rộng riêng. Khi viết SQL đa hệ quản trị, hãy dựa vào quy tắc phạm vi tên của dialect mục tiêu.

## 4. SELECT: xác định hình dạng và giá trị đầu ra

Danh sách `SELECT` là phép chiếu (*projection*) trong mô hình quan hệ: nó xác định những biểu thức nào được tính cho mỗi dòng còn lại. Biểu thức có thể là tên cột, phép toán, hàm, biểu thức điều kiện hoặc giá trị hằng.

```sql
SELECT
    order_id,
    customer_id,
    amount,
    amount * 1.1 AS adjusted_amount
FROM orders
WHERE status = 'PAID';
```

Với mỗi dòng được giữ lại, SQL trả về ba cột nguồn và một cột tính toán `adjusted_amount`. Bí danh sau `AS` đặt tên cho cột kết quả, giúp ứng dụng và người đọc hiểu ý nghĩa của biểu thức.

### 4.1. Chọn cột cụ thể thay vì luôn dùng dấu sao

```sql
SELECT *
FROM orders;
```

`*` yêu cầu lấy tất cả cột của nguồn trong phạm vi tương ứng. Cách này tiện khi khám phá dữ liệu, nhưng trong mã ứng dụng lâu dài có thể gây bất tiện: thêm cột vào bảng làm hình dạng kết quả thay đổi; thứ tự cột có thể ảnh hưởng đến đoạn mã phụ thuộc vị trí; dữ liệu không cần thiết cũng có thể bị truyền đi.

Khi biết rõ dữ liệu cần dùng, nên liệt kê cột:

```sql
SELECT order_id, customer_id, amount
FROM orders;
```

Danh sách tường minh làm rõ hợp đồng đầu ra và giảm phụ thuộc vào thay đổi schema không liên quan.

### 4.2. SELECT không tự động loại dòng trùng

SQL thường giữ số lần xuất hiện của dòng (*bag semantics*). Ví dụ:

```sql
SELECT customer_id
FROM orders
WHERE status = 'PAID';
```

Với dữ liệu minh họa ở đầu bài, kết quả có thể gồm `C01`, `C01`, `C02`, `C04`. Khách hàng `C01` xuất hiện hai lần vì có hai đơn đã thanh toán. Nếu muốn danh sách mã khách hàng duy nhất, phải viết:

```sql
SELECT DISTINCT customer_id
FROM orders
WHERE status = 'PAID';
```

`DISTINCT` là yêu cầu loại trùng riêng. Không nên nhầm phép chiếu trong SQL với phép chiếu trên tập hợp thuần túy trong đại số quan hệ cổ điển.

### 4.3. Biểu thức có thể phụ thuộc kiểu và NULL

Các phép toán trong `SELECT` tuân theo kiểu dữ liệu và quy tắc NULL. Ví dụ, `amount * 1.1` cho kết quả `NULL` nếu `amount` là `NULL`. Việc cộng, chia, ép kiểu hoặc gọi hàm ngày giờ cũng có thể phụ thuộc kiểu, độ chính xác và dialect.

Nếu nghiệp vụ yêu cầu coi số tiền thiếu là 0, hãy diễn đạt điều đó rõ ràng:

```sql
SELECT COALESCE(amount, 0) AS amount_for_report
FROM orders;
```

Đây là một quy tắc nghiệp vụ cụ thể, không phải cách SQL tự hiểu mọi `NULL` là 0.

## 5. Thứ tự viết và thứ tự xử lý logic

Thứ tự cú pháp của câu truy vấn cơ bản là:

```text
SELECT ...
FROM ...
WHERE ...
```

Để hiểu ý nghĩa, ta thường diễn giải theo thứ tự logic:

```text
FROM  ->  WHERE  ->  SELECT
nguồn     lọc        chiếu
```

Trong truy vấn có nối, phần `FROM` còn bao gồm việc tạo các dòng kết hợp theo quy tắc `JOIN` và `ON`. Các truy vấn có `GROUP BY`, `HAVING`, `DISTINCT`, `ORDER BY` hoặc giới hạn số dòng có thêm các giai đoạn logic tương ứng. Không nên áp dụng máy móc mô hình ba bước cho mọi truy vấn phức tạp mà bỏ qua các mệnh đề khác.

### 5.1. Thứ tự logic không phải lịch thực thi vật lý

Hệ quản trị cơ sở dữ liệu thường phân tích truy vấn, xây dựng biểu diễn nội bộ rồi chọn kế hoạch thực thi. Bộ tối ưu có thể đẩy điều kiện lọc xuống gần nguồn dữ liệu, dùng chỉ mục, đổi thứ tự nối hoặc chỉ đọc những cột cần thiết. Các bước vật lý này có thể khác thứ tự diễn giải logic.

Ví dụ, điều kiện `status = 'PAID'` có thể được áp dụng ngay khi đọc bảng để giảm số dòng trung gian. Điều đó vẫn tương đương với việc diễn giải `FROM` rồi `WHERE`, miễn là kết quả quan sát được tuân theo ngữ nghĩa truy vấn.

Do đó:

- Dùng thứ tự logic để hiểu kết quả và phạm vi tên.
- Dùng execution plan để hiểu cách engine thực sự thực thi.
- Không suy ra thứ tự đọc dòng hoặc thứ tự gọi hàm từ vị trí mệnh đề trong câu SQL.

## 6. Ví dụ đọc truy vấn từ yêu cầu nghiệp vụ

Giả sử yêu cầu là: “Lấy mã đơn, khách hàng và số tiền của các đơn đã thanh toán từ 200000 trở lên, sắp xếp mã đơn tăng dần”.

```sql
SELECT order_id, customer_id, amount
FROM orders
WHERE status = 'PAID'
  AND amount >= 200000
ORDER BY order_id ASC;
```

Ta phân rã yêu cầu:

| Thành phần nghiệp vụ | Mệnh đề SQL | Ý nghĩa |
| --- | --- | --- |
| Nguồn dữ liệu đơn hàng | `FROM orders` | Xét các dòng của bảng đơn hàng. |
| Đơn đã thanh toán | `status = 'PAID'` | Chỉ giữ dòng có trạng thái bằng `PAID`. |
| Số tiền tối thiểu | `amount >= 200000` | Chỉ giữ dòng có số tiền từ ngưỡng trở lên; `NULL` không thỏa. |
| Mã đơn, khách hàng, số tiền | `SELECT ...` | Xác định các cột đầu ra. |
| Mã đơn tăng dần | `ORDER BY order_id ASC` | Quy định thứ tự đầu ra. |

Nếu yêu cầu thay đổi thành “mỗi khách hàng chỉ xuất hiện một lần”, chỉ thêm `DISTINCT` vào danh sách `SELECT` có thể đáp ứng yêu cầu nếu chỉ cần danh sách mã khách hàng. Nhưng nếu vẫn muốn kèm số tiền của từng đơn, phải làm rõ muốn chọn đơn nào hoặc cần tổng hợp số tiền ra sao. Một đặc tả nghiệp vụ mơ hồ không thể được sửa chỉ bằng cách thêm từ khóa SQL.

## 7. Các lỗi thường gặp khi đọc SELECT, FROM và WHERE

| Lỗi hoặc giả định | Vì sao sai | Cách xử lý |
| --- | --- | --- |
| Nghĩ `SELECT` chạy trước vì đứng đầu câu. | Thứ tự cú pháp khác thứ tự diễn giải logic. | Phân tích nguồn `FROM`, lọc `WHERE`, rồi chiếu `SELECT`. |
| Nghĩ `WHERE column = NULL` kiểm tra giá trị thiếu. | So sánh với `NULL` cho `UNKNOWN`. | Dùng `IS NULL` hoặc `IS NOT NULL`. |
| Nghĩ `WHERE status <> 'PAID'` bao gồm cả NULL. | `UNKNOWN` bị loại khỏi kết quả. | Thêm `OR status IS NULL` nếu nghiệp vụ yêu cầu. |
| Nghĩ SELECT tự loại dòng trùng. | SQL giữ dòng trùng theo bag semantics. | Dùng `DISTINCT` khi thực sự cần. |
| Dùng bí danh SELECT trong WHERE cùng cấp. | WHERE được diễn giải trước danh sách SELECT. | Lặp biểu thức hoặc dùng truy vấn con/CTE. |
| Dùng `SELECT *` trong hợp đồng đầu ra ổn định. | Thay đổi schema có thể làm thay đổi hình dạng kết quả. | Liệt kê các cột cần thiết. |
| Đặt điều kiện tùy ý vào WHERE sau LEFT JOIN. | WHERE có thể loại dòng không ghép được và làm thay đổi ý nghĩa phép nối ngoài. | Xem xét đặt điều kiện ghép trong ON. |
| Tin thứ tự dòng khi không có ORDER BY. | SQL không cam kết thứ tự đó. | Viết ORDER BY với tiêu chí đủ phân biệt. |

## 8. Kiểm thử và tối ưu truy vấn cơ bản

Để xác nhận truy vấn đúng, nên kiểm tra cả kết quả và các trường hợp biên.

### 8.1. Kiểm thử ý nghĩa

- Có dòng thỏa tất cả điều kiện hay không?
- Có dòng không thỏa một điều kiện nhưng vẫn bị giữ lại không?
- Giá trị `NULL` trong cột lọc được xử lý đúng theo yêu cầu không?
- Dữ liệu trùng có cần giữ hay loại?
- Khi dùng JOIN, có giữ hoặc loại dòng không có bản ghi liên quan đúng như mong muốn không?
- Danh sách cột và bí danh đầu ra có đúng hợp đồng ứng dụng không?

Nên chuẩn bị dữ liệu có trạng thái khác nhau, giá trị ở ngay ngưỡng, giá trị `NULL`, mã khách hàng lặp và trường hợp không có dòng phù hợp.

### 8.2. Kiểm tra kế hoạch và hiệu năng

`EXPLAIN` hoặc công cụ execution plan của hệ quản trị giúp quan sát cách engine đọc dữ liệu, chọn chỉ mục, nối bảng và lọc dòng. Nếu truy vấn chậm, cần kiểm tra:

- Điều kiện lọc có chọn lọc đủ tốt không?
- Cột dùng để lọc hoặc nối có chỉ mục phù hợp không?
- Có phép ép kiểu hoặc hàm trên cột làm cản trở việc dùng chỉ mục không?
- JOIN có tạo tích trung gian lớn do thiếu điều kiện không?
- Truy vấn có đọc quá nhiều cột hoặc dòng không cần thiết không?

Không nên tối ưu chỉ dựa trên hình thức câu SQL. Hai truy vấn viết khác nhau có thể được tối ưu về cùng kế hoạch; ngược lại, cùng một câu SQL có thể có kế hoạch khác khi thống kê và dữ liệu thay đổi.

### 8.3. Kiểm thử tính ổn định

Nếu ứng dụng phụ thuộc thứ tự, hãy kiểm tra rằng `ORDER BY` có tiêu chí phân biệt đủ. Nếu ứng dụng phụ thuộc số dòng duy nhất, hãy kiểm tra `DISTINCT` hoặc quy tắc nhóm phù hợp. Nếu ứng dụng phụ thuộc giá trị thiếu, hãy kiểm tra cả `NULL` và giá trị thay thế.

## 9. Quy trình đọc một truy vấn SELECT cơ bản

Khi gặp truy vấn, hãy lần lượt trả lời:

1. `FROM` lấy dữ liệu từ bảng, view, CTE hay tổ hợp nguồn nào?
2. Các phép `JOIN` và điều kiện `ON` tạo những dòng kết hợp nào?
3. `WHERE` giữ dòng nào? Điều kiện có thể trả về `UNKNOWN` do `NULL` không?
4. `SELECT` tính những biểu thức nào và tạo ra các cột đầu ra nào?
5. Dòng trùng có được giữ không hay cần `DISTINCT`?
6. Có yêu cầu về thứ tự hoặc giới hạn số dòng không?
7. Engine có thể dùng kế hoạch vật lý nào và cần xem execution plan để xác nhận điều gì?

## Kết luận

`FROM`, `WHERE` và `SELECT` tạo nên nền tảng của truy vấn SQL: `FROM` xác định nguồn dòng, `WHERE` lọc theo predicate và `SELECT` chiếu các biểu thức thành kết quả. Ý nghĩa logic thường được hiểu theo thứ tự `FROM → WHERE → SELECT`, dù câu lệnh được viết theo thứ tự `SELECT → FROM → WHERE` và engine có thể tối ưu kế hoạch vật lý.

Đọc đúng ba mệnh đề này còn đòi hỏi hiểu bag semantics, `NULL` và logic ba giá trị, phạm vi tên, phép JOIN và thứ tự đầu ra. Khi đặc tả nghiệp vụ được chuyển thành các điều kiện rõ ràng, truy vấn dễ kiểm thử hơn và ít phụ thuộc vào hành vi tình cờ của hệ quản trị cơ sở dữ liệu.
