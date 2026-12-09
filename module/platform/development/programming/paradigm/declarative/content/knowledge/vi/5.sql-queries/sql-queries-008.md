# Truy vấn con, EXISTS và quan hệ giữa các truy vấn

## Mục tiêu

Sau bài này, bạn có thể:

- Nhận biết truy vấn con (*subquery*) và phân biệt truy vấn con vô hướng, truy vấn con trả về nhiều hàng và truy vấn con dạng bảng.
- Giải thích quan hệ giữa truy vấn ngoài và truy vấn trong, đặc biệt là truy vấn con tương quan (*correlated subquery*).
- Dùng `EXISTS` và `NOT EXISTS` để diễn đạt điều kiện tồn tại hoặc không tồn tại bản ghi liên quan.
- Phân biệt `IN`, `ANY`, `ALL`, `EXISTS` và các phép JOIN theo ngữ nghĩa.
- Hiểu tác động của NULL, tập kết quả rỗng và số hàng trả về đối với kết quả truy vấn.
- Đọc cách DBMS có thể biến đổi truy vấn con thành semi-join, anti-join hoặc phép toán khác; kiểm thử và đánh giá hiệu năng phù hợp.

## 1. Truy vấn con là gì?

**Truy vấn con** (*subquery*) là một câu truy vấn được đặt bên trong một câu truy vấn khác. Truy vấn chứa nó thường được gọi là **truy vấn ngoài** (*outer query*), còn câu truy vấn nằm bên trong là **truy vấn trong** (*inner query*).

Ví dụ, tìm các nhân viên có mức lương cao hơn mức lương trung bình của toàn công ty:

```sql
SELECT employee_id, full_name, salary
FROM employees
WHERE salary > (
    SELECT AVG(salary)
    FROM employees
);
```

Truy vấn trong tính mức lương trung bình. Truy vấn ngoài dùng giá trị đó làm điều kiện lọc nhân viên.

Có thể đọc theo quan hệ dữ liệu:

1. Tạo ra một giá trị trung bình từ bảng employees.
2. So sánh lương từng nhân viên với giá trị đó.
3. Trả về những nhân viên thỏa điều kiện.

Câu truy vấn mô tả mối quan hệ giữa kết quả truy vấn trong và truy vấn ngoài. Người viết không phải tự lấy kết quả trung gian vào biến, rồi viết vòng lặp duyệt từng nhân viên để kiểm tra.

Truy vấn con có thể xuất hiện trong nhiều vị trí của câu SQL. Vị trí sử dụng quyết định hình dạng kết quả mà truy vấn trong phải trả về.

## 2. Các dạng truy vấn con

### 2.1. Truy vấn con vô hướng

Truy vấn con vô hướng (*scalar subquery*) được dùng ở nơi SQL cần một giá trị đơn, chẳng hạn trong biểu thức SELECT hoặc điều kiện so sánh.

Ví dụ:

```sql
SELECT
    employee_id,
    full_name,
    salary,
    (
        SELECT AVG(salary)
        FROM employees
    ) AS company_avg_salary
FROM employees;
```

Truy vấn trong trả về một giá trị trung bình và giá trị đó được hiển thị cùng mỗi nhân viên.

Một scalar subquery phải trả về tối đa một hàng và một cột:

- Nếu trả về đúng một hàng, một cột, giá trị đó được dùng.
- Nếu không trả về hàng nào, giá trị scalar được xem là NULL.
- Nếu trả về nhiều hơn một hàng, DBMS thường báo lỗi vì biểu thức cần một giá trị đơn.

Ví dụ sau có thể gây lỗi nếu một phòng ban có nhiều nhân viên:

```sql
SELECT employee_id
FROM employees
WHERE salary = (
    SELECT salary
    FROM employees
    WHERE department_id = 10
);
```

Nếu mục tiêu là so sánh với tất cả mức lương trong phòng ban, hãy dùng IN hoặc một toán tử lượng từ như ANY/ALL. Nếu mục tiêu là lấy một giá trị đại diện, hãy xác định rõ quy tắc bằng aggregate, MIN/MAX hoặc sắp xếp kết hợp giới hạn hàng theo cú pháp DBMS.

Không nên dùng LIMIT 1 hoặc FETCH FIRST 1 ROW ONLY chỉ để tránh lỗi nhiều hàng nếu chưa xác định hàng nào là giá trị đúng về nghiệp vụ. Khi chọn một hàng, hãy chỉ rõ thứ tự có ý nghĩa.

### 2.2. Truy vấn con trả về nhiều hàng

Truy vấn con nhiều hàng thường được dùng với IN, ANY/SOME, ALL hoặc EXISTS.

Ví dụ tìm nhân viên làm việc trong các phòng ban ở Hà Nội:

```sql
SELECT employee_id, full_name
FROM employees
WHERE department_id IN (
    SELECT department_id
    FROM departments
    WHERE city = 'Ha Noi'
);
```

Truy vấn trong tạo danh sách mã phòng ban. Truy vấn ngoài giữ nhân viên có mã phòng ban thuộc danh sách đó.

IN diễn đạt quan hệ thành viên: giá trị ở truy vấn ngoài có nằm trong tập giá trị của truy vấn trong hay không.

### 2.3. Truy vấn con dạng bảng

Truy vấn con trong mệnh đề FROM tạo một quan hệ trung gian, thường được gọi là **derived table**:

```sql
SELECT
    d.department_id,
    d.avg_salary
FROM (
    SELECT
        department_id,
        AVG(salary) AS avg_salary
    FROM employees
    GROUP BY department_id
) AS d
WHERE d.avg_salary > 30000000;
```

Truy vấn trong tổng hợp lương theo phòng ban. Truy vấn ngoài lọc trên kết quả tổng hợp.

Derived table được dùng như một nguồn dữ liệu trong truy vấn ngoài. Nhiều DBMS yêu cầu đặt alias cho truy vấn con trong FROM. Alias giúp tham chiếu đến các cột và làm rõ ranh giới của quan hệ trung gian.

### 2.4. CTE: truy vấn con có tên

CTE (*Common Table Expression*) dùng WITH để đặt tên cho một kết quả truy vấn, giúp chia câu SQL thành các phần có ý nghĩa:

```sql
WITH department_salary AS (
    SELECT
        department_id,
        AVG(salary) AS avg_salary
    FROM employees
    GROUP BY department_id
)
SELECT department_id, avg_salary
FROM department_salary
WHERE avg_salary > 30000000;
```

CTE có thể giúp truy vấn dễ đọc, dễ kiểm tra và tái sử dụng tên kết quả trong cùng câu lệnh. Tuy nhiên, CTE không mặc nhiên là một bảng tạm được lưu vật lý. DBMS có thể nội tuyến, vật hóa hoặc biến đổi nó tùy hệ quản trị, phiên bản và cấu trúc truy vấn.

## 3. Truy vấn con tương quan và không tương quan

### 3.1. Truy vấn con không tương quan

Truy vấn con không tương quan (*uncorrelated subquery*) không tham chiếu đến cột của truy vấn ngoài.

Ví dụ:

```sql
SELECT employee_id, full_name, salary
FROM employees
WHERE salary > (
    SELECT AVG(salary)
    FROM employees
);
```

Truy vấn trong chỉ đọc bảng employees để tính trung bình. Nó không phụ thuộc vào từng hàng của truy vấn ngoài.

Về mặt logic, kết quả của truy vấn trong có thể được xác định độc lập. DBMS có thể tính trước, vật hóa, nội tuyến hoặc chọn cách thực thi khác nếu bảo toàn kết quả. Không nên giả định nó luôn chạy đúng một lần; hãy xem kế hoạch và hợp đồng của hệ quản trị.

### 3.2. Truy vấn con tương quan

Truy vấn con tương quan (*correlated subquery*) tham chiếu đến một hoặc nhiều cột từ truy vấn ngoài.

Ví dụ, tìm nhân viên có lương cao hơn mức lương trung bình của chính phòng ban họ:

```sql
SELECT
    e.employee_id,
    e.full_name,
    e.department_id,
    e.salary
FROM employees AS e
WHERE e.salary > (
    SELECT AVG(e2.salary)
    FROM employees AS e2
    WHERE e2.department_id = e.department_id
);
```

Điều kiện `e2.department_id = e.department_id` dùng alias `e` của truy vấn ngoài. Kết quả truy vấn trong phụ thuộc phòng ban của nhân viên đang được xét.

Cách hiểu logic đơn giản:

1. Xét một nhân viên ở truy vấn ngoài.
2. Tìm mức lương trung bình của phòng ban tương ứng.
3. So sánh lương nhân viên với mức trung bình đó.
4. Giữ nhân viên nếu điều kiện đúng.

Đây là cách diễn giải ngữ nghĩa giúp người đọc hiểu truy vấn. Nó không khẳng định DBMS bắt buộc phải thực thi truy vấn con độc lập một lần cho từng hàng. Bộ tối ưu có thể biến đổi truy vấn tương quan thành JOIN, aggregate kết hợp hoặc một kế hoạch khác.

### 3.3. Phạm vi tên và alias

Trong truy vấn lồng nhau, alias giúp xác định cột thuộc phạm vi nào:

```sql
SELECT e.employee_id
FROM employees AS e
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.employee_id = e.employee_id
);
```

- `e.employee_id` thuộc truy vấn ngoài.
- `o.employee_id` thuộc truy vấn trong.
- Điều kiện liên kết tạo ra quan hệ giữa hai cấp truy vấn.

Nên dùng alias ngắn, rõ và luôn ghi tiền tố bảng khi có cột trùng tên. Điều này tránh nhầm lẫn khi thêm bảng hoặc lồng thêm cấp truy vấn.

## 4. EXISTS: kiểm tra có hàng phù hợp hay không

EXISTS là điều kiện đúng khi truy vấn con trả về ít nhất một hàng. Nó biểu diễn lượng từ tồn tại trong logic:

```text
EXISTS(subquery) = TRUE
nếu subquery có ít nhất một hàng
```

Ví dụ tìm khách hàng đã từng đặt hàng:

```sql
SELECT
    c.customer_id,
    c.customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
```

Truy vấn trong tìm đơn hàng thuộc khách hàng đang xét. Nếu tồn tại ít nhất một đơn hàng phù hợp, EXISTS là TRUE và khách hàng được giữ lại.

### 4.1. Vì sao thường viết SELECT 1?

Trong EXISTS, điều quan trọng là truy vấn con có trả về hàng hay không. Giá trị trong danh sách SELECT không được dùng để tạo dữ liệu kết quả cho truy vấn ngoài.

Các cách sau thường có cùng ý nghĩa đối với EXISTS:

```sql
EXISTS (SELECT 1 FROM orders o WHERE ...)
EXISTS (SELECT * FROM orders o WHERE ...)
EXISTS (SELECT NULL FROM orders o WHERE ...)
```

Ngay cả `SELECT NULL` cũng có thể làm EXISTS đúng nếu truy vấn trả về một hàng. Viết `SELECT 1` là quy ước dễ đọc vì nhấn mạnh rằng ta chỉ kiểm tra sự tồn tại.

### 4.2. EXISTS không nhân bản hàng ngoài

Giả sử một khách hàng có 20 đơn hàng. Truy vấn dùng EXISTS ở trên vẫn trả về một hàng khách hàng, miễn là truy vấn ngoài có một hàng cho khách hàng đó.

Nếu thay bằng JOIN:

```sql
SELECT
    c.customer_id,
    c.customer_name
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id;
```

khách hàng có 20 đơn hàng có thể xuất hiện 20 lần. JOIN ghép các hàng phù hợp; EXISTS chỉ kiểm tra có ít nhất một hàng phù hợp.

Nếu mục tiêu là lọc khách hàng theo sự tồn tại của đơn hàng, EXISTS thường diễn đạt đúng ý định hơn và tránh phải dùng DISTINCT để loại các bản sao phát sinh từ JOIN.

### 4.3. EXISTS và điều kiện nhiều tầng

Có thể lồng nhiều điều kiện tồn tại:

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND EXISTS (
          SELECT 1
          FROM order_items AS i
          WHERE i.order_id = o.order_id
            AND i.quantity > 10
      )
);
```

Truy vấn chọn khách hàng có đơn hàng chứa ít nhất một mặt hàng với số lượng lớn hơn 10.

Khi lồng nhiều cấp, hãy đặt alias và điều kiện liên kết rõ ràng. Nếu truy vấn trở nên khó đọc, CTE hoặc một cách tổ chức truy vấn khác có thể làm rõ từng quan hệ trung gian.

## 5. NOT EXISTS: kiểm tra không có hàng phù hợp

NOT EXISTS đúng khi truy vấn con không trả về hàng nào.

Ví dụ tìm khách hàng chưa từng đặt hàng:

```sql
SELECT
    c.customer_id,
    c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
```

Đây là cách diễn đạt anti-join: giữ hàng phía ngoài nếu không có hàng tương ứng ở phía trong.

### 5.1. Điều kiện liên kết quyết định ý nghĩa

Nếu bỏ điều kiện liên kết:

```sql
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders
);
```

truy vấn con kiểm tra toàn bảng orders. Nếu bảng orders có ít nhất một hàng, NOT EXISTS là FALSE cho mọi khách hàng. Nếu orders rỗng, mọi khách hàng đều được giữ.

Đây không phải truy vấn “khách hàng chưa đặt hàng”. Muốn kiểm tra theo từng khách hàng, cần liên kết khóa:

```sql
WHERE o.customer_id = c.customer_id
```

### 5.2. NOT EXISTS và NOT IN khi có NULL

Một lỗi phổ biến là dùng NOT IN khi truy vấn con có thể trả về NULL:

```sql
SELECT c.customer_id
FROM customers AS c
WHERE c.customer_id NOT IN (
    SELECT o.customer_id
    FROM orders AS o
);
```

Nếu tập giá trị bên trong chứa NULL, biểu thức NOT IN có thể trở thành UNKNOWN đối với những mã không khớp. WHERE chỉ giữ hàng có điều kiện TRUE, nên kết quả có thể rỗng hoặc thiếu hàng ngoài dự kiến.

NOT EXISTS thường dễ kiểm soát hơn:

```sql
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
```

Tuy nhiên, hãy xác định rõ cách xử lý khi chính `c.customer_id` là NULL. Với phép so sánh bằng thông thường, NULL không bằng NULL. Nếu nghiệp vụ muốn xem hai NULL là tương đương, cần dùng phép so sánh null-safe theo cú pháp DBMS hỗ trợ.

## 6. IN, ANY, SOME và ALL

### 6.1. IN: giá trị có thuộc tập kết quả hay không

```sql
SELECT employee_id, full_name
FROM employees
WHERE department_id IN (
    SELECT department_id
    FROM departments
    WHERE city = 'Da Nang'
);
```

IN kiểm tra xem giá trị ở truy vấn ngoài có bằng một trong các giá trị của truy vấn trong hay không. Truy vấn con dùng với IN thường trả về một cột, có thể nhiều hàng.

IN phù hợp khi điều kiện nghiệp vụ là thành viên của một tập giá trị.

### 6.2. ANY và SOME

ANY đúng nếu phép so sánh đúng với ít nhất một giá trị trong tập con. SOME là từ đồng nghĩa được SQL hỗ trợ trong nhiều hệ quản trị.

Ví dụ tìm nhân viên có lương cao hơn ít nhất một nhân viên ở phòng ban 20:

```sql
SELECT employee_id, full_name, salary
FROM employees
WHERE salary > ANY (
    SELECT salary
    FROM employees
    WHERE department_id = 20
);
```

Điều kiện tương đương về ý tưởng với việc có ít nhất một giá trị trong tập con nhỏ hơn salary của nhân viên ngoài.

### 6.3. ALL

ALL đúng nếu phép so sánh đúng với mọi giá trị trong tập con.

Ví dụ tìm nhân viên có lương cao hơn tất cả nhân viên phòng ban 20:

```sql
SELECT employee_id, full_name, salary
FROM employees
WHERE salary > ALL (
    SELECT salary
    FROM employees
    WHERE department_id = 20
);
```

Có thể hiểu:

- `> ANY`: lớn hơn ít nhất một giá trị.
- `> ALL`: lớn hơn mọi giá trị.

Không được nhầm `> ALL` với `> ANY`. Hai điều kiện có thể cho kết quả rất khác nhau.

### 6.4. Tập rỗng và giá trị NULL

Với tập con rỗng:

- `x = ANY (empty set)` là FALSE.
- `x = ALL (empty set)` là TRUE.

Đây là hệ quả của lượng từ tồn tại và lượng từ phổ quát: không có phần tử nào làm điều kiện đúng cho ANY; còn không có phần tử nào vi phạm điều kiện cho ALL.

Nếu tập con chứa NULL, kết quả có thể là UNKNOWN khi không có phép so sánh nào cho kết quả quyết định. Điều này ảnh hưởng đến WHERE vì UNKNOWN không được giữ như TRUE.

Vì vậy, khi dùng IN, NOT IN, ANY hoặc ALL, hãy kiểm tra:

- Tập con có thể rỗng không?
- Cột trả về có thể chứa NULL không?
- Giá trị ở truy vấn ngoài có thể NULL không?
- Kết quả UNKNOWN có phù hợp với yêu cầu nghiệp vụ không?

## 7. Truy vấn con trong các vị trí của câu SQL

### 7.1. Trong WHERE

WHERE thường dùng truy vấn con để lọc theo tập giá trị, giá trị tổng hợp hoặc sự tồn tại:

```sql
SELECT p.product_id, p.product_name
FROM products AS p
WHERE p.price > (
    SELECT AVG(price)
    FROM products
);
```

Đây là scalar subquery dùng trong biểu thức so sánh.

### 7.2. Trong SELECT

Có thể dùng scalar subquery để tạo một cột tính toán:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    (
        SELECT COUNT(*)
        FROM orders AS o
        WHERE o.customer_id = c.customer_id
    ) AS order_count
FROM customers AS c;
```

Truy vấn con tương quan tính số đơn hàng cho từng khách hàng. Đây là cách viết trực quan, nhưng nếu số lượng khách hàng lớn, cần xem kế hoạch thực thi và cân nhắc aggregate trước rồi JOIN nếu phù hợp.

### 7.3. Trong FROM

Truy vấn con dạng bảng tạo nguồn dữ liệu trung gian:

```sql
SELECT d.department_id, d.employee_count
FROM (
    SELECT department_id, COUNT(*) AS employee_count
    FROM employees
    GROUP BY department_id
) AS d
WHERE d.employee_count >= 10;
```

Truy vấn trong tạo quan hệ tổng hợp theo phòng ban; truy vấn ngoài lọc quan hệ đó.

### 7.4. Trong HAVING

Truy vấn con có thể được dùng để so sánh kết quả nhóm với một giá trị hoặc tập kết quả khác:

```sql
SELECT department_id, AVG(salary) AS avg_salary
FROM employees
GROUP BY department_id
HAVING AVG(salary) > (
    SELECT AVG(salary)
    FROM employees
);
```

Truy vấn giữ các phòng ban có lương trung bình cao hơn trung bình toàn công ty.

### 7.5. Trong biểu thức DML

Truy vấn con cũng có thể cung cấp giá trị hoặc điều kiện cho UPDATE và DELETE:

```sql
UPDATE products
SET price = price * 1.05
WHERE category_id IN (
    SELECT category_id
    FROM categories
    WHERE category_name = 'Accessories'
);
```

Câu lệnh cập nhật giá cho sản phẩm thuộc danh mục Accessories. Với DML, cần xác nhận phạm vi hàng bị tác động và kiểm tra kết quả trong transaction theo quy trình an toàn của hệ thống.

## 8. Derived table, CTE và LATERAL

Các cách tổ chức truy vấn con có mức độ phụ thuộc khác nhau.

### 8.1. Derived table

Derived table nằm trong FROM và tạo một quan hệ trung gian:

```sql
SELECT x.customer_id, x.total_amount
FROM (
    SELECT customer_id, SUM(amount) AS total_amount
    FROM orders
    GROUP BY customer_id
) AS x
WHERE x.total_amount > 100000000;
```

Nó hữu ích khi cần tính toán một tập kết quả rồi truy vấn tiếp trên tập đó.

### 8.2. CTE

CTE đặt tên cho truy vấn con:

```sql
WITH customer_totals AS (
    SELECT customer_id, SUM(amount) AS total_amount
    FROM orders
    GROUP BY customer_id
)
SELECT customer_id, total_amount
FROM customer_totals
WHERE total_amount > 100000000;
```

CTE làm rõ cấu trúc logic và có thể được tham chiếu nhiều lần trong câu lệnh. Tuy nhiên, CTE không đảm bảo được vật hóa; cách tối ưu tùy DBMS.

### 8.3. LATERAL và APPLY

Một derived table thông thường trong FROM không phải lúc nào cũng được phép tham chiếu đến bảng đứng trước nó. Một số hệ quản trị hỗ trợ `LATERAL` hoặc cú pháp tương đương để cho phép truy vấn con trong FROM tham chiếu đến hàng từ nguồn trước.

Ví dụ với cú pháp LATERAL:

```sql
SELECT
    c.customer_id,
    recent.order_id,
    recent.created_at
FROM customers AS c
LEFT JOIN LATERAL (
    SELECT o.order_id, o.created_at
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
    ORDER BY o.created_at DESC
    FETCH FIRST 1 ROW ONLY
) AS recent ON TRUE;
```

Truy vấn con tìm đơn hàng mới nhất cho từng khách hàng. Cú pháp `LATERAL` được hỗ trợ trong một số DBMS; SQL Server có `CROSS APPLY` và `OUTER APPLY` cho nhu cầu tương tự. Cú pháp giới hạn hàng và cách viết join phụ thuộc hệ quản trị.

LATERAL hữu ích khi một nguồn dữ liệu trong FROM cần được tính dựa trên từng hàng của nguồn trước đó. Hãy kiểm tra khả năng hỗ trợ và kế hoạch thực thi của DBMS mục tiêu.

## 9. Quan hệ giữa truy vấn ngoài và truy vấn trong

Một câu truy vấn lồng nhau có thể có một trong các quan hệ sau:

| Quan hệ | Đặc điểm | Ví dụ |
|---|---|---|
| Không tương quan | Truy vấn trong không dùng cột truy vấn ngoài | So sánh với AVG toàn công ty |
| Tương quan | Truy vấn trong tham chiếu alias ở truy vấn ngoài | Tính AVG theo phòng ban của từng nhân viên |
| Tồn tại | Truy vấn ngoài chỉ cần biết có hàng phù hợp | EXISTS đơn hàng của khách hàng |
| Phủ định tồn tại | Truy vấn ngoài cần biết không có hàng phù hợp | NOT EXISTS đơn hàng |
| Tạo quan hệ trung gian | Truy vấn trong trả về bảng cho truy vấn ngoài | Derived table hoặc CTE |
| Truy vấn phụ thuộc theo hàng trong FROM | Nguồn sau tham chiếu nguồn trước | LATERAL hoặc APPLY |

Quan hệ tương quan là một phần của ngữ nghĩa. Nó cho phép truy vấn trong sử dụng dữ liệu từ phạm vi bên ngoài. Tuy nhiên, cách engine thực thi có thể khác với cách ta diễn giải câu SQL.

Ví dụ, một correlated EXISTS có thể được chuyển thành semi-join. Một correlated NOT EXISTS có thể được chuyển thành anti-semi-join. Một scalar subquery có thể được decorrelate thành JOIN với aggregate. Các biến đổi này có thể giúp engine xử lý nhiều hàng hiệu quả hơn.

## 10. Engine xử lý truy vấn con và tối ưu hóa

### 10.1. Diễn giải logic không đồng nghĩa chạy tuần tự từng cấp

Khi đọc SQL, ta thường nghĩ truy vấn ngoài chạy rồi gọi truy vấn trong cho từng hàng. Đây là cách hiểu logic hữu ích đối với correlated subquery, nhưng không nhất thiết là kế hoạch vật lý.

DBMS có thể:

- Tính trước một subquery không tương quan.
- Biến IN hoặc EXISTS thành semi-join.
- Biến NOT EXISTS thành anti-join.
- Chuyển scalar subquery thành JOIN với phép tổng hợp.
- Đẩy điều kiện lọc xuống gần nguồn dữ liệu.
- Vật hóa kết quả trung gian hoặc nội tuyến truy vấn con.
- Dùng chỉ mục để kiểm tra sự tồn tại nhanh hơn.

Bộ tối ưu chỉ được phép biến đổi khi giữ ngữ nghĩa quan sát được, bao gồm NULL, số hàng, phép tổng hợp và các điều kiện khác.

### 10.2. Semi-join và anti-semi-join

Semi-join giữ hàng từ phía ngoài nếu có ít nhất một hàng phù hợp ở phía trong. Nó không nhân bản hàng ngoài theo số lượng hàng khớp.

Đó là ý nghĩa của EXISTS:

```text
Outer row
   |
   +-- Có ít nhất một inner row phù hợp? -- Có --> Giữ outer row
                                      |
                                      Không --> Loại outer row
```

Anti-semi-join giữ hàng ngoài khi không có hàng phù hợp. Đó là ý nghĩa của NOT EXISTS.

Các tên toán tử trong execution plan khác nhau tùy DBMS, nhưng ý tưởng này giúp đọc kế hoạch và hiểu tại sao EXISTS không giống JOIN thông thường.

### 10.3. Chỉ mục và điều kiện tương quan

Với truy vấn:

```sql
SELECT c.customer_id
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
```

chỉ mục trên `orders(customer_id)` có thể giúp tìm đơn hàng phù hợp. Tuy nhiên, chỉ mục không bảo đảm truy vấn nhanh trong mọi trường hợp. Hiệu quả còn phụ thuộc số khách hàng, số đơn hàng, độ chọn lọc, phân bố dữ liệu, thống kê và kế hoạch thực thi.

Nếu correlated subquery phải tìm kiếm lặp lại mà không có đường truy cập phù hợp, chi phí có thể cao. Bộ tối ưu có thể chọn hash semi-join hoặc một chiến lược khác thay vì tra cứu từng hàng.

### 10.4. Scalar subquery và lỗi nhiều hàng

Scalar subquery có ràng buộc tối đa một hàng. Nếu truy vấn trong có thể trả về nhiều hàng, DBMS thường báo lỗi khi thực thi.

Có thể giải quyết theo đúng ý nghĩa:

- Dùng aggregate nếu cần một giá trị tổng hợp.
- Dùng IN/ANY/ALL nếu cần so sánh với nhiều giá trị.
- Dùng EXISTS nếu chỉ cần kiểm tra có bản ghi phù hợp.
- Chọn một hàng theo thứ tự xác định nếu nghiệp vụ yêu cầu bản ghi mới nhất hoặc ưu tiên cao nhất.

Đừng dùng aggregate hoặc LIMIT để che lỗi dữ liệu khi nghiệp vụ thực sự yêu cầu duy nhất. Nếu một khóa đáng lẽ phải duy nhất, cần kiểm tra ràng buộc dữ liệu.

## 11. Kiểm thử truy vấn con

Kiểm thử truy vấn con cần xác minh cả kết quả của truy vấn trong và cách nó ảnh hưởng đến truy vấn ngoài.

### 11.1. Kiểm tra số hàng của scalar subquery

Tạo các trường hợp:

- Truy vấn trong trả về đúng một hàng.
- Truy vấn trong không trả về hàng nào.
- Truy vấn trong trả về nhiều hàng.
- Aggregate trên tập rỗng.
- Dữ liệu trùng ở cột được giả định là duy nhất.

Xác nhận giá trị NULL hoặc lỗi nhiều hàng đúng với mong đợi.

### 11.2. Kiểm tra correlated subquery

Dùng các hàng ngoài có:

- Nhiều hàng liên quan.
- Không có hàng liên quan.
- Một hàng liên quan.
- Khóa NULL.
- Khóa trùng hoặc dữ liệu liên kết không toàn vẹn.

Đảm bảo truy vấn con tham chiếu đúng alias và đúng khóa liên kết.

### 11.3. Kiểm tra EXISTS và NOT EXISTS

Tạo dữ liệu có và không có bản ghi phù hợp. Kiểm tra:

- Một outer row khớp với một inner row.
- Một outer row khớp với nhiều inner row.
- Không có inner row.
- Inner row có giá trị NULL ở cột không được dùng trong điều kiện.
- Khóa liên kết có thể NULL.

Xác nhận EXISTS không nhân bản hàng ngoài và NOT EXISTS giữ đúng các hàng không có quan hệ phù hợp.

### 11.4. Kiểm tra IN, NOT IN, ANY và ALL

Kiểm thử tập con:

- Có một giá trị.
- Có nhiều giá trị.
- Rỗng.
- Chứa NULL.
- Có giá trị trùng.
- Có giá trị không tương thích kiểu.

So sánh kết quả với bảng chân trị ba giá trị của SQL: TRUE, FALSE và UNKNOWN.

### 11.5. So sánh các cách viết tương đương

Khi thay EXISTS bằng JOIN hoặc IN, hãy so sánh kết quả trên dữ liệu có duplicate và NULL. Dùng EXCEPT hai chiều hoặc truy vấn đếm theo khóa để phát hiện khác biệt; nếu cần giữ multiplicity, phải so sánh cả số lần xuất hiện.

## 12. Những hiểu lầm thường gặp

**“Truy vấn con tương quan chắc chắn chạy một lần cho mỗi hàng ngoài.”** Không đúng. Đó là cách diễn giải logic; DBMS có thể decorrelate và chuyển thành JOIN hoặc chiến lược khác.

**“EXISTS cần SELECT một cột không NULL.”** Không đúng. EXISTS chỉ kiểm tra có hàng hay không. SELECT 1 là quy ước dễ đọc.

**“EXISTS và JOIN luôn tương đương.”** Không đúng. JOIN có thể nhân bản hàng ngoài; EXISTS chỉ giữ hoặc loại hàng ngoài theo sự tồn tại.

**“NOT IN và NOT EXISTS luôn cho cùng kết quả.”** Không đúng khi có NULL hoặc khi cần giữ số lần xuất hiện khác nhau.

**“Scalar subquery luôn trả về một giá trị.”** Không đúng. Nó có thể trả về NULL khi không có hàng và có thể gây lỗi nếu có nhiều hàng.

**“IN loại trùng trong kết quả ngoài.”** Không đúng. IN là điều kiện lọc. Nếu truy vấn ngoài có nhiều hàng giống nhau, các hàng đó vẫn có thể được giữ.

**“CTE luôn được lưu thành bảng tạm.”** Không đúng. CTE là cách đặt tên cho biểu thức truy vấn; DBMS có thể nội tuyến hoặc vật hóa tùy hệ thống.

**“Truy vấn con càng lồng sâu càng khai báo.”** Không đúng. Mức độ khai báo đến từ việc mô tả quan hệ và kết quả. Lồng sâu quá mức có thể làm truy vấn khó đọc và khó tối ưu.

## 13. Quy trình chọn cách biểu diễn quan hệ giữa các truy vấn

Khi viết một truy vấn có truy vấn con, hãy xác định:

1. **Cần giá trị đơn hay tập giá trị?** Dùng scalar subquery cho một giá trị; IN, ANY hoặc ALL cho nhiều giá trị.
2. **Chỉ cần biết có hàng hay không?** Dùng EXISTS.
3. **Cần biết không có hàng phù hợp?** Dùng NOT EXISTS và xác định rõ cách xử lý NULL.
4. **Truy vấn trong có phụ thuộc hàng ngoài không?** Nếu có, xác định rõ alias và điều kiện tương quan.
5. **Kết quả truy vấn trong có cần dùng như một bảng?** Dùng derived table hoặc CTE.
6. **Có cần tham chiếu hàng trước trong FROM?** Kiểm tra hỗ trợ LATERAL hoặc APPLY.
7. **Có nguy cơ nhiều hàng trong scalar subquery không?** Kiểm tra tính duy nhất hoặc chọn đúng toán tử.
8. **Có NULL và hàng trùng không?** Kiểm thử theo ngữ nghĩa SQL ba giá trị và bag semantics.
9. **Engine thực thi ra sao?** Đọc EXPLAIN, kiểm tra semi-join, anti-join, scan, index access và số hàng ước lượng.
10. **Có thể đơn giản hóa mà giữ đúng ngữ nghĩa không?** Chỉ thay bằng JOIN, CTE hoặc cách viết khác sau khi kiểm thử kết quả.

## Kết luận

Truy vấn con cho phép một câu SQL dùng kết quả của câu truy vấn khác như một giá trị, một tập giá trị hoặc một quan hệ trung gian. Quan hệ giữa truy vấn ngoài và truy vấn trong có thể độc lập hoặc tương quan; truy vấn trong có thể cung cấp dữ liệu hoặc chỉ trả lời câu hỏi về sự tồn tại.

EXISTS và NOT EXISTS đặc biệt hữu ích khi cần kiểm tra có hoặc không có bản ghi liên quan. IN, ANY và ALL biểu diễn các dạng kiểm tra thành viên hoặc lượng từ trên tập giá trị. Scalar subquery phù hợp với biểu thức cần một giá trị, còn derived table và CTE giúp tổ chức quan hệ trung gian.

Khi thiết kế truy vấn, hãy xác định đúng dạng kết quả, điều kiện tương quan, số hàng có thể trả về và cách NULL ảnh hưởng đến logic. Sau đó, kiểm thử dữ liệu biên và đọc kế hoạch thực thi. DBMS có thể biến đổi truy vấn con thành JOIN hoặc chiến lược khác, nhưng mọi tối ưu phải giữ nguyên ngữ nghĩa mà câu SQL đã mô tả.
