# NULL và các tình huống dễ hiểu sai logic ba giá trị

## 1. NULL làm thay đổi cách đọc điều kiện SQL

Trong SQL, `NULL` biểu thị một giá trị không có mặt theo ngữ nghĩa của cột. Nó có thể đại diện cho thông tin chưa biết, chưa được cung cấp hoặc không áp dụng. Vì vậy, `NULL` không phải số 0, chuỗi rỗng hay một giá trị thông thường có thể đem so sánh bằng `=`.

Khi một phép so sánh thông thường nhận `NULL` làm toán hạng, kết quả thường là `UNKNOWN`. SQL dùng logic ba giá trị:

- `TRUE`: điều kiện đúng.
- `FALSE`: điều kiện sai.
- `UNKNOWN`: chưa thể xác định đúng hay sai.

Điều này ảnh hưởng trực tiếp đến `WHERE`, `JOIN`, `HAVING`, `CASE`, phép phủ định và các ràng buộc dữ liệu. Một truy vấn có thể chạy hoàn tất nhưng vẫn loại bỏ những hàng mà người viết tưởng rằng sẽ được giữ lại.

Ví dụ, bảng `employees` có `salary` như sau:

| employee_id | salary |
| --- | ---: |
| 1 | 60000 |
| 2 | 40000 |
| 3 | NULL |

Với hàng thứ ba, điều kiện `salary > 50000` không phải false mà là unknown. Trong `WHERE`, cả false và unknown đều không được chọn. Hiểu khác biệt này là nền tảng để tránh các lỗi SQL khó phát hiện.

## 2. Không dùng `= NULL` hoặc `<> NULL`

Hai biểu thức sau không kiểm tra null như người mới học SQL thường mong đợi:

```sql
WHERE manager_id = NULL
WHERE manager_id <> NULL
```

`NULL = NULL` và `NULL <> NULL` đều cho `UNKNOWN`. Vì vậy, các điều kiện trên không chọn được hàng có `manager_id` null.

Hãy dùng các predicate chuyên biệt:

```sql
-- Chọn hàng có giá trị null
WHERE manager_id IS NULL

-- Chọn hàng có giá trị không null
WHERE manager_id IS NOT NULL
```

`IS NULL` và `IS NOT NULL` trả về true hoặc false. Chúng kiểm tra trạng thái null của biểu thức thay vì so sánh giá trị theo toán tử bằng.

Một số hệ quản trị hỗ trợ `IS DISTINCT FROM` và `IS NOT DISTINCT FROM` để so sánh hai giá trị theo cách xử lý null an toàn. Theo cách này, hai null được xem là không phân biệt; một null và một giá trị không null được xem là khác nhau. Một số hệ quản trị có toán tử riêng như `<=>`. Cần kiểm tra cú pháp của dialect đang sử dụng.

```sql
-- So sánh null-safe ở hệ quản trị hỗ trợ cú pháp chuẩn
WHERE old_value IS DISTINCT FROM new_value
```

## 3. `WHERE` chỉ giữ hàng có kết quả TRUE

`WHERE` không giữ mọi hàng mà điều kiện “không sai”. Nó chỉ giữ hàng mà điều kiện là `TRUE`.

```sql
SELECT employee_id
FROM employees
WHERE salary > 50000;
```

| salary | `salary > 50000` | Được giữ? |
| ---: | --- | --- |
| 60000 | TRUE | Có |
| 40000 | FALSE | Không |
| NULL | UNKNOWN | Không |

Đây là lý do một hàng có dữ liệu chưa biết biến mất khỏi kết quả dù người viết chỉ nghĩ đến hai trường hợp đúng và sai.

Nếu yêu cầu nghiệp vụ là “lấy người có lương trên 50.000 hoặc chưa biết lương”, phải viết rõ:

```sql
SELECT employee_id
FROM employees
WHERE salary > 50000
   OR salary IS NULL;
```

Nếu yêu cầu là “lấy người chắc chắn không có lương trên 50.000”, cần xác định unknown có được xem là đạt điều kiện hay không. Không nên dùng `NOT` rồi giả định null tự động được xem là trường hợp ngược lại.

## 4. `NOT` không biến UNKNOWN thành TRUE

Trong logic ba giá trị:

| A | NOT A |
| --- | --- |
| TRUE | FALSE |
| FALSE | TRUE |
| UNKNOWN | UNKNOWN |

Với `AND`, một vế false đủ làm cả biểu thức false; nếu không có false nhưng có unknown, kết quả là unknown:

| A | B | A AND B |
| --- | --- | --- |
| TRUE | TRUE | TRUE |
| TRUE | UNKNOWN | UNKNOWN |
| FALSE | UNKNOWN | FALSE |
| UNKNOWN | UNKNOWN | UNKNOWN |

Với `OR`, một vế true đủ làm cả biểu thức true; nếu không có true nhưng có unknown, kết quả là unknown:

| A | B | A OR B |
| --- | --- | --- |
| FALSE | FALSE | FALSE |
| FALSE | UNKNOWN | UNKNOWN |
| TRUE | UNKNOWN | TRUE |
| UNKNOWN | UNKNOWN | UNKNOWN |

Do đó:

```sql
NOT (salary > 50000)
```

không chọn hàng có `salary` null. Với hàng đó, `salary > 50000` là unknown và phủ định vẫn là unknown.

Một truy vấn thường gây hiểu nhầm:

```sql
SELECT employee_id
FROM employees
WHERE salary <= 50000;
```

Người viết có thể nghĩ đây là tập bù của `salary > 50000`. Nhưng hàng null không xuất hiện trong cả hai kết quả. Nếu muốn phân loại đầy đủ, cần thêm nhánh null:

```sql
SELECT employee_id,
       CASE
           WHEN salary > 50000 THEN 'ABOVE'
           WHEN salary <= 50000 THEN 'AT_OR_BELOW'
           ELSE 'UNKNOWN'
       END AS salary_band
FROM employees;
```

## 5. Bẫy `NOT IN` khi danh sách có NULL

Đây là một trong những lỗi SQL phổ biến nhất liên quan đến null.

```sql
SELECT customer_id
FROM customers
WHERE customer_id NOT IN (
    SELECT customer_id
    FROM blocked_customers
);
```

Giả sử `blocked_customers` có các mã `C01`, `C02` và một hàng null. Với khách hàng `C03`, không có mã nào khớp, nhưng phép so sánh với phần tử null cho unknown. Vì không có kết quả khẳng định toàn bộ điều kiện `NOT IN`, biểu thức có thể là unknown và hàng `C03` bị loại khỏi `WHERE`.

Có thể hiểu `x IN (a, b, c)` như một chuỗi phép so sánh kết hợp bằng OR; `NOT IN` là phủ định kết quả đó. Nếu không có phép so sánh nào true nhưng có phép so sánh unknown, kết quả vẫn unknown.

### Dùng NOT EXISTS cho phép loại trừ

Một cách diễn đạt thường phù hợp hơn:

```sql
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_customers AS b
    WHERE b.customer_id = c.customer_id
);
```

`NOT EXISTS` kiểm tra có hàng nào thỏa điều kiện tương quan hay không. Một hàng trong bảng `blocked_customers` có `customer_id` null không làm phép kiểm tra tồn tại trở thành unknown.

Tuy nhiên, nếu `c.customer_id` cũng có thể null, phép so sánh `b.customer_id = c.customer_id` không true. Khi đó `NOT EXISTS` có thể giữ hàng khách hàng thiếu mã. Nếu mã khách hàng là bắt buộc, hãy lọc rõ:

```sql
WHERE c.customer_id IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM blocked_customers AS b
      WHERE b.customer_id = c.customer_id
  );
```

`NOT EXISTS` thường là lựa chọn dễ suy luận cho anti-join, nhưng vẫn phải xác định chính sách đối với khóa null ở phía dữ liệu ngoài.

## 6. `IN`, `NOT IN`, `ANY` và `ALL` đều chịu ảnh hưởng của UNKNOWN

`IN` không phải lúc nào cũng trả true hoặc false. Nếu không có phần tử khớp nhưng danh sách có null, kết quả có thể là unknown:

```sql
SELECT 1
WHERE 7 IN (2, NULL);      -- UNKNOWN

SELECT 1
WHERE 7 IN (7, NULL);      -- TRUE
```

Trường hợp thứ hai vẫn true vì đã có một phép so sánh khớp. Null còn lại không làm mất kết quả true.

Các predicate lượng từ cũng có thể trả unknown:

```sql
value > ANY (subquery)
value > ALL (subquery)
```

`ANY` đúng nếu có ít nhất một phép so sánh true; `ALL` đúng nếu mọi phép so sánh đều true. Nếu không thể kết luận do các giá trị null và không có trường hợp quyết định true hoặc false, kết quả có thể là unknown. Khi dùng chúng để lọc, cần kiểm tra null trong tập con và ý nghĩa của tập rỗng.

Với tập con rỗng, `ANY` trả false vì không có phần tử nào thỏa; `ALL` trả true vì không có phần tử nào vi phạm. Đây là quy tắc logic của phép lượng từ, nhưng có thể gây bất ngờ nếu người viết nghĩ rằng tập rỗng phải luôn là “không có kết quả”.

## 7. `BETWEEN` và `NOT BETWEEN` cũng có thể là UNKNOWN

`BETWEEN` kiểm tra một giá trị nằm trong khoảng bao gồm hai biên. Về mặt logic, nó tương đương với điều kiện lớn hơn hoặc bằng cận dưới và nhỏ hơn hoặc bằng cận trên:

```sql
value BETWEEN low_value AND high_value
```

Nếu `value`, `low_value` hoặc `high_value` là null, một hoặc cả hai phép so sánh có thể thành unknown. `NOT BETWEEN` phủ định kết quả đó, nên unknown vẫn là unknown.

```sql
SELECT order_id
FROM orders
WHERE created_at NOT BETWEEN :from_time AND :to_time;
```

Nếu một trong hai tham số thời gian là null, truy vấn có thể không trả về hàng nào vì điều kiện không xác định. Nếu tham số là bắt buộc, nên kiểm tra trước khi gửi truy vấn; nếu không, phải định nghĩa rõ ý nghĩa của khoảng thiếu cận.

## 8. `LEFT JOIN`: điều kiện trong ON khác điều kiện trong WHERE

Với outer join, vị trí của predicate có thể thay đổi kết quả đáng kể.

Giả sử muốn lấy tất cả phòng ban và thông tin nhân viên đang hoạt động:

```sql
SELECT d.department_id, e.employee_id
FROM departments AS d
LEFT JOIN employees AS e
  ON e.department_id = d.department_id
 AND e.status = 'ACTIVE';
```

Điều kiện `e.status = 'ACTIVE'` nằm trong `ON`, nên nó quyết định hàng nhân viên nào được xem là khớp. Nếu phòng ban không có nhân viên đang hoạt động, hàng phòng ban vẫn xuất hiện và các cột của `employees` được điền null.

Nếu chuyển điều kiện sang `WHERE`:

```sql
SELECT d.department_id, e.employee_id
FROM departments AS d
LEFT JOIN employees AS e
  ON e.department_id = d.department_id
WHERE e.status = 'ACTIVE';
```

Các hàng không có nhân viên khớp có `e.status` null do null-extension. Điều kiện `e.status = 'ACTIVE'` khi đó là unknown, nên hàng bị loại. Truy vấn gần như biến phần kết quả của left join thành inner join đối với điều kiện này.

Quy tắc thực hành: đặt điều kiện dùng để xác định một hàng có khớp ở `ON`; đặt điều kiện dùng để lọc kết quả cuối ở `WHERE`. Nếu muốn giữ hàng bên trái không có hàng bên phải, hãy kiểm tra kỹ mọi predicate tham chiếu cột bên phải.

## 9. NULL trong JOIN không giống NULL do outer join tạo ra

Xét `LEFT JOIN`:

```sql
SELECT o.order_id, c.customer_id, c.customer_name
FROM orders AS o
LEFT JOIN customers AS c
  ON c.customer_id = o.customer_id;
```

Nếu `c.customer_name` null, có ít nhất hai khả năng:

1. Có hàng khách hàng khớp, nhưng tên khách hàng trong dữ liệu vốn null.
2. Không có hàng khách hàng khớp; toàn bộ cột phía `customers` được bổ sung null bởi outer join.

Chỉ nhìn `customer_name` thì không phân biệt được hai trường hợp. Nếu cần phân biệt, hãy lấy một khóa phía phải được bảo đảm `NOT NULL` khi hàng tồn tại:

```sql
SELECT o.order_id,
       c.customer_id,
       CASE
           WHEN c.customer_id IS NULL THEN 'NO_MATCH'
           ELSE 'MATCHED'
       END AS customer_match
FROM orders AS o
LEFT JOIN customers AS c
  ON c.customer_id = o.customer_id;
```

Ví dụ này giả định `customers.customer_id` là khóa không null. Nếu khóa không bảo đảm điều đó, hãy chọn một cột khác có ràng buộc `NOT NULL`.

## 10. `CASE WHEN` chỉ chọn nhánh có điều kiện TRUE

Trong searched CASE, một nhánh `WHEN` chỉ được chọn khi điều kiện là true. False và unknown đều không chọn nhánh đó.

```sql
CASE
    WHEN salary > 50000 THEN 'HIGH'
    WHEN salary <= 50000 THEN 'LOW'
    ELSE 'UNKNOWN'
END
```

Nếu salary null, hai điều kiện đều unknown, nên kết quả là `UNKNOWN` từ nhánh `ELSE`.

Một bẫy khác là simple CASE:

```sql
CASE manager_id
    WHEN NULL THEN 'NO_MANAGER'
    ELSE 'HAS_MANAGER'
END
```

Không nên dùng dạng này để kiểm tra null vì nó dựa trên so sánh bằng thông thường. Hãy dùng searched CASE:

```sql
CASE
    WHEN manager_id IS NULL THEN 'NO_MANAGER'
    ELSE 'HAS_MANAGER'
END
```

Nếu bỏ `ELSE`, SQL trả null khi không có nhánh nào được chọn. Điều này có thể khiến null xuất hiện trong kết quả dù dữ liệu nguồn không null.

## 11. NULL và các hàm tổng hợp

Các hàm tổng hợp thường bỏ qua giá trị null ở biểu thức đầu vào, nhưng `COUNT(*)` vẫn đếm hàng:

| Biểu thức | Hành vi |
| --- | --- |
| `COUNT(*)` | Đếm tất cả hàng |
| `COUNT(amount)` | Đếm hàng có amount không null |
| `SUM(amount)` | Cộng các amount không null |
| `AVG(amount)` | Tính trung bình trên các amount không null |
| `MIN(amount)`, `MAX(amount)` | Tìm min/max trong các giá trị không null |

Với tập không có giá trị đầu vào không null, `SUM`, `AVG`, `MIN`, `MAX` thường trả null; `COUNT` trả 0. Cần phân biệt:

- Không có hàng nào.
- Có hàng nhưng mọi giá trị cột đều null.
- Có giá trị và tổng bằng 0.

Ba trường hợp này có thể mang ý nghĩa nghiệp vụ khác nhau.

Ví dụ:

```sql
SELECT
    COUNT(*) AS rows_seen,
    COUNT(amount) AS known_amounts,
    SUM(amount) AS total_amount,
    COALESCE(SUM(amount), 0) AS display_total
FROM payments;
```

`display_total` có thể tiện cho giao diện báo cáo, nhưng nó gộp “không có khoản thanh toán đã biết” thành 0. Nếu quyết định nghiệp vụ cần phân biệt hai trạng thái, hãy giữ thêm `rows_seen` và `known_amounts` hoặc một cờ trạng thái.

### `SUM(COALESCE(...))` và `COALESCE(SUM(...))` khác nhau

Hai biểu thức sau không phải lúc nào cũng có cùng ý nghĩa:

```sql
SUM(COALESCE(amount, 0))
COALESCE(SUM(amount), 0)
```

Biểu thức thứ nhất thay mỗi amount null bằng 0 trước khi cộng. Biểu thức thứ hai cộng các giá trị không null rồi thay kết quả tổng hợp null bằng 0. Chúng có thể cho cùng kết quả số trong nhiều trường hợp, nhưng không có cùng ý nghĩa khi phân tích dữ liệu thiếu hoặc khi kết hợp với các phép tổng hợp khác. Hãy chọn dựa trên chính sách dữ liệu, không chỉ dựa trên kết quả hiển thị.

Một khác biệt dễ thấy là tập đầu vào rỗng: `SUM(COALESCE(amount, 0))` vẫn tổng hợp trên không hàng và trả null; `COALESCE(SUM(amount), 0)` đổi kết quả tổng hợp null thành 0. Nếu có hàng nhưng tất cả `amount` đều null, biểu thức thứ nhất cộng các số 0 và cho 0; biểu thức thứ hai cũng nhận `SUM(amount)` là null rồi đổi thành 0. Dù số cuối có thể giống nhau, biểu thức thứ hai cũng xử lý trường hợp không có hàng.

## 12. `GROUP BY`, `DISTINCT` và set operation có quy tắc riêng

Trong SQL, các hàng có null ở cùng tổ hợp cột nhóm được gom vào cùng một nhóm. Vì vậy:

```sql
SELECT department_id, COUNT(*)
FROM employees
GROUP BY department_id;
```

có thể tạo một nhóm `department_id` null. Điều này không mâu thuẫn với việc `NULL = NULL` là unknown; quy tắc gom nhóm không phải phép so sánh bằng thông thường.

`DISTINCT`, `UNION` (không có `ALL`), `INTERSECT` và `EXCEPT` cũng có quy tắc xử lý trùng lặp riêng. Trong quá trình loại trùng, các null ở cùng vị trí được xử lý như không phân biệt để xác định bản sao. Không nên suy ra hành vi của các phép toán tập hợp từ `=`.

## 13. Sắp xếp NULL và phân trang

Thứ tự null mặc định có thể khác giữa các hệ quản trị. Một truy vấn:

```sql
SELECT employee_id, salary
FROM employees
ORDER BY salary;
```

không nên được dùng nếu ứng dụng phụ thuộc vào vị trí của null mà chưa kiểm tra dialect. Một số hệ hỗ trợ `NULLS FIRST` và `NULLS LAST`:

```sql
ORDER BY salary ASC NULLS LAST, employee_id ASC
```

Nếu dialect không hỗ trợ cú pháp này, có thể dùng biểu thức `CASE` để đặt nhóm null trước hoặc sau. Khi phân trang, cần có tiêu chí sắp xếp ổn định, bao gồm khóa phụ duy nhất. Nếu không, các hàng có cùng khóa sắp xếp có thể đổi thứ tự giữa các lần chạy.

## 14. NULL trong CHECK, UNIQUE, PRIMARY KEY và FOREIGN KEY

### CHECK có thể chấp nhận UNKNOWN

Một điểm rất dễ bỏ sót: trong SQL, một ràng buộc `CHECK` thường chỉ từ chối hàng khi biểu thức là false. Nếu biểu thức là true hoặc unknown, hàng có thể được chấp nhận.

```sql
CREATE TABLE products (
    price DECIMAL(12, 2),
    CHECK (price > 0)
);
```

Ràng buộc trên không nhất thiết cấm `price` null, vì `NULL > 0` là unknown. Nếu giá bắt buộc phải có và lớn hơn 0, hãy kết hợp:

```sql
CREATE TABLE products (
    price DECIMAL(12, 2) NOT NULL,
    CHECK (price > 0)
);
```

Hoặc đưa điều kiện `IS NOT NULL` vào CHECK, dù `NOT NULL` thường diễn đạt mục đích rõ hơn.

### UNIQUE và nhiều giá trị NULL

Hành vi của `UNIQUE` khi có nhiều null khác nhau giữa các hệ quản trị và tùy chọn của chúng. Có hệ cho phép nhiều null trong cột unique; có hệ coi các null là không phân biệt trong một số dạng unique constraint/index và chỉ cho phép một trường hợp. Một số engine cung cấp tùy chọn điều khiển cách xử lý null.

Nếu yêu cầu nghiệp vụ là mọi hàng đều phải có giá trị duy nhất, hãy kết hợp `NOT NULL` với `UNIQUE`. Nếu cần nhiều null nhưng các giá trị đã biết phải duy nhất, hãy kiểm tra hành vi cụ thể của hệ quản trị đang dùng.

### PRIMARY KEY

Khóa chính xác định định danh duy nhất của hàng và không được null. Khai báo `PRIMARY KEY` thường bao gồm cả tính duy nhất và không null. Không cần dựa vào hành vi unique đối với null để thay thế khóa chính.

### FOREIGN KEY

Với khóa ngoại nullable, giá trị null thường không cần tham chiếu đến hàng cha theo chế độ mặc định của nhiều hệ quản trị. Với khóa ngoại nhiều cột, quy tắc khi chỉ một phần cột null phụ thuộc chế độ match và mức hỗ trợ của engine. Nếu nghiệp vụ yêu cầu hoặc tất cả thành phần phải có hoặc tất cả phải null, cần kiểm tra khả năng `MATCH FULL` của hệ quản trị hoặc bổ sung ràng buộc tương ứng.

## 15. NULL trong điều kiện cập nhật và xóa dữ liệu

Các predicate trong `UPDATE` và `DELETE` cũng tuân theo logic ba giá trị. Ví dụ:

```sql
UPDATE employees
SET bonus = 0
WHERE bonus <> 0;
```

Hàng có `bonus` null không được cập nhật vì `NULL <> 0` là unknown. Nếu ý định là đặt cả giá trị chưa biết về 0, phải viết:

```sql
UPDATE employees
SET bonus = 0
WHERE bonus <> 0
   OR bonus IS NULL;
```

Trước khi chạy cập nhật hoặc xóa trên dữ liệu thật, nên chạy một câu `SELECT` với cùng điều kiện để kiểm tra tập hàng bị tác động. Đây là cách đơn giản để phát hiện việc null khiến predicate chọn thiếu hoặc chọn thừa hàng.

## 16. NULL trong biểu thức số học và chuỗi

Nhiều phép toán thông thường lan truyền null:

```sql
NULL + 5       -- NULL
NULL * 10      -- NULL
NULL / 2       -- NULL
```

Vì vậy, biểu thức `quantity * unit_price` cho null nếu một trong hai cột null. Điều này có thể phù hợp nếu tổng tiền chưa thể tính; cũng có thể cần xử lý rõ nếu một trường null mang nghĩa “không phát sinh”.

Hành vi nối chuỗi có khác biệt giữa các hệ quản trị và toán tử. Một số phép nối lan truyền null; một số hàm hoặc toán tử có thể xử lý khác. Đừng giả định null tự biến thành chuỗi rỗng. Dùng `COALESCE` khi muốn thay thế có chủ ý và kiểm tra dialect.

`NULLIF(a, b)` trả null khi hai biểu thức bằng nhau, ngược lại trả `a`. Nó thường được dùng để tránh chia cho 0:

```sql
SELECT revenue / NULLIF(quantity, 0) AS unit_revenue
FROM sales;
```

Nếu quantity bằng 0, mẫu số thành null và kết quả phép chia thành null thay vì lỗi chia cho 0 ở những hệ quản trị hỗ trợ cách tính này. Nếu quantity vốn null, kết quả cũng null; cần giữ ý nghĩa của hai trường hợp nếu nghiệp vụ phân biệt chúng.

## 17. Bẫy logic khi viết điều kiện nhiều nhánh

Giả sử cần phân loại hồ sơ thành hợp lệ khi `score >= 70`, không hợp lệ khi `score < 70`, và chờ đánh giá nếu chưa có điểm:

```sql
CASE
    WHEN score >= 70 THEN 'VALID'
    WHEN score < 70 THEN 'INVALID'
    ELSE 'PENDING'
END
```

Ở đây null rơi vào `PENDING`. Nếu người viết chỉ viết:

```sql
WHERE NOT (score >= 70)
```

thì hồ sơ null không được chọn. Hai đoạn không diễn đạt cùng một ý định.

Khi kết hợp nhiều predicate, hãy lập bảng trường hợp gồm giá trị thường, null và biên. Đặc biệt chú ý:

- `NOT (A OR B)` và `NOT A AND NOT B` vẫn cần đánh giá trong logic ba giá trị.
- `A AND B` có thể false dù một vế unknown.
- `A OR B` có thể true dù một vế unknown.
- Một nhánh `WHEN` chỉ được chọn nếu điều kiện true.

Đừng suy luận về null bằng trực giác của logic hai giá trị khi đọc truy vấn SQL.

## 18. Cách viết truy vấn an toàn hơn với NULL

Trước khi hoàn thiện truy vấn, hãy tự trả lời:

1. Cột nào cho phép null và null có ý nghĩa nghiệp vụ gì?
2. Điều kiện nào có thể trả unknown?
3. Hàng unknown cần bị loại, được giữ hay được phân loại riêng?
4. Có `NOT IN` nào nhận tập con có thể chứa null không?
5. Có predicate bên phải trong `WHERE` làm mất hàng của `LEFT JOIN` không?
6. `COUNT(*)` hay `COUNT(column)` mới đúng ý nghĩa cần đếm?
7. `COALESCE` có đang gộp “chưa biết” thành một giá trị đã xác nhận không?
8. CHECK, UNIQUE và FOREIGN KEY có hành vi null đúng với hợp đồng không?
9. Thứ tự null và phân trang có ổn định trên hệ quản trị đích không?

Một cách thực hành hữu ích là tạo bộ dữ liệu kiểm thử nhỏ chứa ít nhất một giá trị bình thường, một giá trị biên, một null và một hàng không khớp. Chạy truy vấn trên bộ dữ liệu đó và ghi rõ kết quả mong đợi cho từng hàng.

## 19. Bộ ca kiểm thử mẫu

Với một cột `score`, có thể kiểm thử các predicate sau:

| score | `score > 50` | `NOT (score > 50)` | `score IS NULL` |
| ---: | --- | --- | --- |
| 80 | TRUE | FALSE | FALSE |
| 50 | FALSE | TRUE | FALSE |
| 20 | FALSE | TRUE | FALSE |
| NULL | UNKNOWN | UNKNOWN | TRUE |

Với `NOT IN`, nên có các ca:

- Danh sách không chứa null và có phần tử khớp.
- Danh sách không chứa null và không có phần tử khớp.
- Danh sách có null và có phần tử khớp.
- Danh sách có null và không có phần tử khớp.
- Giá trị bên trái là null.
- Tập con rỗng.

Với `LEFT JOIN`, nên kiểm thử:

- Có hàng khớp và cột mô tả có giá trị.
- Có hàng khớp nhưng cột mô tả null.
- Không có hàng khớp.
- Khóa nối phía trái null.
- Điều kiện phía phải được đặt trong `ON` và trong `WHERE`.

Với constraint, nên kiểm thử một hàng null qua CHECK, UNIQUE, PRIMARY KEY và FOREIGN KEY trên chính hệ quản trị triển khai. Không giả định hành vi của một dialect áp dụng cho dialect khác.

## Kết luận

SQL dùng logic ba giá trị để biểu diễn kết quả chưa xác định do `NULL`. Vì `WHERE`, `HAVING` và điều kiện `ON` chỉ chọn trường hợp true, unknown thường làm hàng không được giữ. Các tình huống dễ sai nhất gồm so sánh `= NULL`, phủ định điều kiện, `NOT IN`, predicate trong outer join, CASE, aggregate và constraint.

Muốn truy vấn đúng ý định, hãy định nghĩa ý nghĩa nghiệp vụ của null, viết predicate null-safe khi cần, phân biệt điều kiện nối với điều kiện lọc, và kiểm thử các trường hợp có null ở cả hai phía. Việc đọc đúng logic ba giá trị giúp truy vấn không chỉ chạy được mà còn trả về đúng tập dữ liệu mà nghiệp vụ yêu cầu.
