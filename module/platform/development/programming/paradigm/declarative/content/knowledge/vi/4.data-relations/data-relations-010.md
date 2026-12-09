# Đại số quan hệ và vai trò nền tảng cho tối ưu hóa truy vấn

SQL cho phép mô tả tập dữ liệu cần lấy bằng các mệnh đề như `SELECT`, `FROM`, `WHERE`, `JOIN` và `GROUP BY`. Người viết nêu dữ liệu và điều kiện mong muốn, còn hệ quản trị cơ sở dữ liệu quyết định cách đọc bảng, kết hợp dữ liệu và tạo kết quả. Để thực hiện việc đó, hệ quản trị cần một mô hình toán học mô tả các phép toán trên quan hệ. Mô hình nền tảng đó là **đại số quan hệ** (*relational algebra*).

Đại số quan hệ cung cấp một tập phép toán có thể kết hợp thành biểu thức. Mỗi biểu thức nhận một hoặc nhiều quan hệ làm đầu vào và tạo ra một quan hệ làm đầu ra. Vì các phép toán có ngữ nghĩa rõ ràng, hệ quản trị có thể biến đổi biểu thức thành những biểu thức tương đương, rồi chọn kế hoạch thực thi có chi phí phù hợp. Đây là nền tảng quan trọng của tối ưu hóa truy vấn khai báo.

## 1. Quan hệ là gì?

Trong mô hình quan hệ, dữ liệu được tổ chức thành các quan hệ (*relations*). Có thể hình dung một quan hệ như một bảng có tên cột và các bộ giá trị (*tuples*):

**CUSTOMER**

| customer_id | name | city |
|---|---|---|
| C01 | An | Hà Nội |
| C02 | Bình | Đà Nẵng |
| C03 | Chi | Hà Nội |

**ORDERS**

| order_id | customer_id | status | total |
|---|---|---|---:|
| O10 | C01 | PAID | 500000 |
| O11 | C02 | PENDING | 300000 |
| O12 | C01 | PAID | 250000 |
| O13 | C03 | PAID | 700000 |

Một quan hệ có hai phần quan trọng:

- **Lược đồ quan hệ** (*relation schema*) mô tả tên quan hệ, thuộc tính và miền giá trị của từng thuộc tính. Ví dụ `ORDERS(order_id, customer_id, status, total)`.
- **Thể hiện quan hệ** (*relation instance*) là tập các bộ dữ liệu hiện có tại một thời điểm.

Theo mô hình quan hệ cổ điển, một quan hệ là một tập hợp các bộ, nên không có hai bộ trùng nhau và thứ tự các bộ không có ý nghĩa. Thứ tự cột cũng được xác định bởi lược đồ, còn thứ tự hàng không phải một thuộc tính của quan hệ.

SQL trong thực tế thường dùng ngữ nghĩa đa tập (*bag* hoặc *multiset*): một truy vấn có thể trả về nhiều hàng giống nhau. `SELECT` không có `DISTINCT` thường giữ các bản sao. SQL cũng có `NULL` để biểu diễn thông tin chưa biết hoặc không áp dụng, trong khi đại số quan hệ cổ điển thường giả định các giá trị được xác định trong miền. Vì vậy, đại số quan hệ là nền tảng lý thuyết rất hữu ích, nhưng không phải mọi quy tắc của mô hình tập cổ điển đều có thể áp dụng nguyên xi cho mọi truy vấn SQL.

## 2. Các phép toán cơ bản của đại số quan hệ

Các phép toán có thể chia thành phép một ngôi, nhận một quan hệ, và phép hai ngôi, kết hợp hai quan hệ. Ký hiệu dưới đây là cách viết phổ biến trong giáo trình; một số tài liệu có thể dùng biến thể khác.

### 2.1. Chọn hàng — Selection

Phép chọn, ký hiệu σ (*sigma*), lọc các bộ thỏa một điều kiện:

\[
\sigma_{status='PAID'}(ORDERS)
\]

Kết quả chỉ gồm những đơn hàng có trạng thái `PAID`. Trong SQL:

```sql
SELECT order_id, customer_id, status, total
FROM orders
WHERE status = 'PAID';
```

Phép chọn không thay đổi các thuộc tính của quan hệ; nó chỉ giảm số bộ. Điều kiện có thể kết hợp bằng `AND`, `OR` và `NOT` trong phạm vi ngữ nghĩa được xác định.

### 2.2. Chiếu cột — Projection

Phép chiếu, ký hiệu π (*pi*), lấy ra một tập thuộc tính:

\[
\pi_{customer\_id,total}(ORDERS)
\]

Kết quả chỉ còn hai thuộc tính `customer_id` và `total`. Trong đại số quan hệ tập cổ điển, phép chiếu loại bỏ các bộ trùng nhau vì kết quả là một tập.

```sql
SELECT DISTINCT customer_id, total
FROM orders;
```

`DISTINCT` thể hiện rõ ngữ nghĩa loại bản sao. Nếu bỏ `DISTINCT`, SQL có thể giữ nhiều hàng có cùng cặp giá trị. Đây là một khác biệt cần nhớ khi chuyển đổi hoặc chứng minh tương đương giữa biểu thức đại số quan hệ và SQL.

### 2.3. Đổi tên — Rename

Phép đổi tên, thường ký hiệu ρ (*rho*), đổi tên quan hệ hoặc thuộc tính để tránh nhập nhằng và hỗ trợ biểu thức lồng nhau:

\[
\rho_{C(customer\_id, customer\_name, city)}(CUSTOMER)
\]

Trong SQL, bí danh (`AS`) thực hiện vai trò tương tự:

```sql
SELECT c.customer_id, c.name AS customer_name, c.city
FROM customers AS c;
```

Đổi tên không thay đổi các giá trị dữ liệu; nó thay đổi cách tham chiếu đến quan hệ hoặc thuộc tính trong biểu thức.

### 2.4. Hợp — Union

Phép hợp, ký hiệu ∪, lấy các bộ xuất hiện trong quan hệ thứ nhất hoặc quan hệ thứ hai:

\[
R \cup S
\]

Hai quan hệ phải tương thích hợp (*union-compatible*): có cùng số thuộc tính và các thuộc tính ở vị trí tương ứng có miền giá trị tương thích.

```sql
SELECT customer_id FROM online_customers
UNION
SELECT customer_id FROM store_customers;
```

`UNION` trong SQL loại bỏ bản sao. `UNION ALL` giữ bản sao và vì vậy có ngữ nghĩa đa tập.

### 2.5. Hiệu — Set Difference

Phép hiệu, ký hiệu `−`, lấy các bộ thuộc quan hệ thứ nhất nhưng không thuộc quan hệ thứ hai:

\[
R - S
\]

Ví dụ, tìm khách hàng chưa có đơn hàng:

```sql
SELECT customer_id FROM customers
EXCEPT
SELECT customer_id FROM orders;
```

Tên phép toán SQL tương đương có thể khác theo hệ quản trị, chẳng hạn `MINUS` ở một số hệ. Trong SQL, phép hiệu theo tập thường loại bản sao; cần kiểm tra cú pháp và ngữ nghĩa của hệ quản trị đang sử dụng.

### 2.6. Giao — Intersection

Phép giao, ký hiệu ∩, lấy các bộ xuất hiện trong cả hai quan hệ:

\[
R \cap S
\]

Ví dụ, tìm khách hàng vừa mua trực tuyến vừa mua tại cửa hàng:

```sql
SELECT customer_id FROM online_customers
INTERSECT
SELECT customer_id FROM store_customers;
```

`INTERSECT` có trong nhiều hệ quản trị hiện đại, nhưng mức hỗ trợ và các biến thể có thể khác nhau. Có thể diễn đạt cùng ý định bằng `EXISTS` hoặc phép join nếu cần tương thích rộng hơn.

### 2.7. Tích Descartes — Cartesian Product

Phép tích Descartes, ký hiệu ×, ghép mỗi bộ của quan hệ thứ nhất với mỗi bộ của quan hệ thứ hai:

\[
CUSTOMER \times ORDERS
\]

Nếu `CUSTOMER` có 3 bộ và `ORDERS` có 4 bộ thì tích có 12 cặp bộ. Trong SQL, tích thường xuất hiện khi liệt kê nhiều bảng mà không có điều kiện kết nối:

```sql
SELECT *
FROM customers c
CROSS JOIN orders o;
```

Tích Descartes có thể rất lớn. Phép join có điều kiện thường được hiểu như tích Descartes rồi chọn các cặp thỏa điều kiện, nhưng hệ quản trị không nhất thiết thực hiện bằng cách tạo toàn bộ tích trước.

### 2.8. Kết — Join

Phép kết nối kết hợp các bộ từ hai quan hệ khi điều kiện liên kết đúng. Theta join có dạng:

\[
R \bowtie_{R.a=S.b} S
\]

Ví dụ, ghép đơn hàng với khách hàng:

```sql
SELECT o.order_id, c.name, o.total
FROM orders o
JOIN customers c
  ON c.customer_id = o.customer_id;
```

Một equi-join là theta join dùng điều kiện bằng. Natural join tự ghép theo các thuộc tính trùng tên và loại một bản sao của thuộc tính ghép trong kết quả; cách này có thể khó đọc và dễ thay đổi ý nghĩa khi lược đồ thay đổi. Trong ứng dụng thực tế, `JOIN ... ON` thường tường minh hơn.

### 2.9. Chia — Division

Phép chia, ký hiệu ÷, dùng cho các câu hỏi dạng “đối tượng nào liên kết với tất cả phần tử trong một tập?”. Giả sử có quan hệ `ENROLL(student_id, course_id)` và `REQUIRED(course_id)`. Biểu thức:

\[
ENROLL \div REQUIRED
\]

trả về các sinh viên đã đăng ký mọi khóa học trong tập `REQUIRED`. Phép chia ít xuất hiện trực tiếp trong SQL, nhưng có thể diễn đạt bằng `NOT EXISTS` lồng nhau:

```sql
SELECT s.student_id
FROM students s
WHERE NOT EXISTS (
    SELECT 1
    FROM required r
    WHERE NOT EXISTS (
        SELECT 1
        FROM enroll e
        WHERE e.student_id = s.student_id
          AND e.course_id = r.course_id
    )
);
```

Ý nghĩa là không tồn tại khóa học bắt buộc nào mà sinh viên chưa đăng ký. Cách diễn đạt này minh họa sức mạnh của đại số quan hệ và logic quan hệ trong việc biểu diễn điều kiện phổ quát “với mọi”.

### 2.10. Gom nhóm và tổng hợp

Đại số quan hệ cơ bản thường được mở rộng bằng phép nhóm và tổng hợp, ký hiệu γ (*gamma*) trong nhiều tài liệu. Ví dụ:

\[
\gamma_{customer\_id;\ SUM(total)\rightarrow revenue}(ORDERS)
\]

Biểu thức nhóm đơn hàng theo khách hàng và tính tổng doanh thu của từng nhóm:

```sql
SELECT customer_id, SUM(total) AS revenue
FROM orders
GROUP BY customer_id;
```

Đây là mở rộng đại số quan hệ thường dùng trong xử lý truy vấn. Các phép tổng hợp như `COUNT`, `SUM`, `AVG`, `MIN`, `MAX` có quy tắc riêng về tập rỗng, `NULL` và bản sao trong SQL.

## 3. Từ SQL đến biểu thức đại số quan hệ

Xét yêu cầu: tìm tên khách hàng và mã đơn của các đơn đã thanh toán có giá trị từ 400.000 trở lên.

```sql
SELECT c.name, o.order_id
FROM customers c
JOIN orders o
  ON o.customer_id = c.customer_id
WHERE o.status = 'PAID'
  AND o.total >= 400000;
```

Có thể mô tả logic truy vấn bằng biểu thức đại số quan hệ:

\[
\pi_{name,order\_id}\Big(
  \sigma_{status='PAID' \land total\geq 400000}
  (CUSTOMER \bowtie_{CUSTOMER.customer\_id=ORDERS.customer\_id} ORDERS)
\Big)
\]

Đọc từ trong ra ngoài:

1. Kết nối khách hàng với đơn hàng theo `customer_id`.
2. Chọn những hàng có trạng thái `PAID` và tổng tiền ít nhất 400.000.
3. Chiếu ra hai thuộc tính `name` và `order_id`.

Đây là một biểu diễn logic của yêu cầu. Nó chưa chỉ định thuật toán cụ thể để join, cách đọc dữ liệu từ đĩa hay cấu trúc lưu trữ nào được dùng.

Một cách sắp xếp khác của cùng ý định là lọc đơn hàng trước khi kết nối:

\[
\pi_{name,order\_id}\Big(
  CUSTOMER \bowtie_{customer\_id}
  \sigma_{status='PAID' \land total\geq 400000}(ORDERS)
\Big)
\]

Nếu ngữ nghĩa được bảo toàn, biểu thức thứ hai có thể giúp giảm số đơn hàng cần tham gia join. Đây là ý tưởng của **đẩy phép chọn xuống dưới** (*selection pushdown*).

## 4. Các quy tắc tương đương giúp tối ưu hóa

Hai biểu thức đại số quan hệ tương đương nếu chúng tạo ra cùng kết quả theo ngữ nghĩa đang xét với mọi đầu vào hợp lệ. Tính tương đương cho phép optimizer thay đổi cách viết logic mà không làm thay đổi ý nghĩa truy vấn.

### 4.1. Kết hợp các phép chọn

Hai phép chọn liên tiếp có thể kết hợp thành một điều kiện:

\[
\sigma_{p}(\sigma_{q}(R)) = \sigma_{p\land q}(R)
\]

Ví dụ:

```sql
WHERE status = 'PAID'
  AND total >= 400000
```

thể hiện hai điều kiện lọc trên cùng quan hệ. Optimizer có thể đánh giá chúng cùng nhau hoặc tận dụng chỉ mục phù hợp.

### 4.2. Hoán đổi thứ tự các phép chọn

Trong ngữ nghĩa quan hệ cổ điển:

\[
\sigma_p(\sigma_q(R)) = \sigma_q(\sigma_p(R))
\]

Lọc theo trạng thái trước rồi lọc theo tổng tiền có cùng kết quả với thứ tự ngược lại. Optimizer có thể ưu tiên điều kiện có khả năng loại bỏ nhiều bộ hơn, hoặc điều kiện có thể tận dụng chỉ mục.

### 4.3. Đẩy phép chọn qua phép kết

Nếu điều kiện chỉ tham chiếu thuộc tính của một phía, có thể đẩy phép chọn xuống phía đó:

\[
\sigma_{p(R)}(R \bowtie S)
=
(\sigma_{p(R)}(R)) \bowtie S
\]

Ví dụ, lọc `ORDERS.status = 'PAID'` trước khi join với `CUSTOMER`. Nếu chỉ một phần nhỏ đơn hàng đã thanh toán, số bộ đưa vào join giảm đáng kể.

Với điều kiện dùng thuộc tính của cả hai phía, không thể đơn giản đẩy toàn bộ điều kiện xuống một phía. Optimizer cần tách điều kiện hoặc giữ nó tại vị trí phù hợp.

### 4.4. Đẩy phép chiếu xuống dưới

Nếu truy vấn chỉ cần một số cột, hệ thống có thể loại bỏ các cột không cần thiết càng sớm càng tốt. Ví dụ, truy vấn cuối chỉ cần `customer_id`, `name` và `order_id`; cột địa chỉ, số điện thoại hoặc ghi chú không cần thiết có thể không phải đọc hoặc truyền qua các bước trung gian.

Đây là **projection pushdown** hay **column pruning**. Nó đặc biệt có ích với bảng rộng, định dạng lưu trữ theo cột và các pipeline phân tán vì giảm lượng dữ liệu đọc, truyền và giữ trong bộ nhớ.

Tuy nhiên, phải giữ lại các thuộc tính cần cho điều kiện lọc, điều kiện join, sắp xếp, nhóm và biểu thức đầu ra. Chỉ loại cột khi chứng minh được chúng không còn cần ở bất kỳ bước nào.

### 4.5. Tính kết hợp và hoán đổi của phép join

Trong các điều kiện phù hợp của inner join:

\[
R \bowtie S = S \bowtie R
\]

và:

\[
(R \bowtie S) \bowtie T = R \bowtie (S \bowtie T)
\]

Những quy tắc này cho optimizer nhiều thứ tự kết hợp bảng khác nhau. Nếu một truy vấn join năm bảng, có thể tồn tại nhiều cây join logic cùng cho kết quả tương đương nhưng chi phí thực thi rất khác nhau.

Các quy tắc trên không được áp dụng tùy tiện cho mọi loại join. Outer join, điều kiện có tác dụng phụ hoặc biểu thức không thuần có thể làm việc đổi thứ tự thay đổi kết quả. Optimizer phải dựa trên ngữ nghĩa chính xác của toán tử, không chỉ dựa vào hình dạng cú pháp.

### 4.6. Các quy tắc khác

Một số biến đổi thường gặp khác gồm:

- **Constant folding:** tính trước biểu thức chỉ chứa hằng số, chẳng hạn `2 * 60` thành `120`.
- **Predicate simplification:** rút gọn điều kiện logic, loại điều kiện dư thừa khi có thể chứng minh.
- **Common subexpression elimination:** nhận diện và tái sử dụng biểu thức con giống nhau khi ngữ nghĩa cho phép.
- **Subquery unnesting:** chuyển một số truy vấn con thành join hoặc semi-join để có thêm lựa chọn kế hoạch.
- **Join elimination:** bỏ một phép join khi ràng buộc khóa và khóa ngoại chứng minh nó không ảnh hưởng đến kết quả.

Mỗi phép biến đổi cần giữ nguyên ngữ nghĩa của truy vấn. Ví dụ, biểu thức có thể trả về `NULL`, có thể chứa bản sao hoặc có thể gọi hàm không xác định thì các luật rút gọn phải tính đến các yếu tố đó.

## 5. Vì sao ngữ nghĩa SQL cần được xét cẩn thận?

Đại số quan hệ cổ điển dựa trên tập hợp, trong khi SQL có nhiều đặc điểm mở rộng. Vì vậy, hai câu truy vấn nhìn có vẻ tương đương vẫn có thể khác kết quả.

### 5.1. Bản sao và DISTINCT

Giả sử hai đơn hàng của cùng một khách hàng có cùng giá trị `status`. Phép chiếu theo tập cổ điển chỉ giữ một bộ `('C01', 'PAID')`. SQL:

```sql
SELECT customer_id, status
FROM orders;
```

có thể trả nhiều hàng giống nhau. Chỉ khi dùng `DISTINCT` mới loại bỏ bản sao:

```sql
SELECT DISTINCT customer_id, status
FROM orders;
```

Do đó, luật biến đổi cần được chứng minh trong ngữ nghĩa tập hay đa tập tương ứng. Chẳng hạn, loại bỏ một phép `DISTINCT` có thể làm thay đổi kết quả; thêm `DISTINCT` cũng có thể phát sinh chi phí sắp xếp hoặc băm.

### 5.2. NULL và logic ba giá trị

SQL dùng logic ba giá trị trong điều kiện: `TRUE`, `FALSE` và `UNKNOWN`. So sánh `NULL = NULL` không trả về `TRUE`, mà là `UNKNOWN`. Mệnh đề `WHERE` chỉ giữ hàng có điều kiện là `TRUE`; hàng `FALSE` hoặc `UNKNOWN` đều bị loại.

Ví dụ:

```sql
SELECT *
FROM orders
WHERE status <> 'CANCELLED';
```

Hàng có `status IS NULL` không được giữ bởi điều kiện trên vì kết quả so sánh là `UNKNOWN`. Nếu nghiệp vụ muốn giữ cả giá trị chưa biết, phải viết điều kiện rõ ràng:

```sql
WHERE status <> 'CANCELLED'
   OR status IS NULL
```

Các phép biến đổi logic trong optimizer phải tôn trọng logic ba giá trị, đặc biệt khi đẩy điều kiện qua join, phủ định hoặc biểu thức con.

### 5.3. Outer join và vị trí điều kiện lọc

Điều kiện lọc đặt trong `ON` và trong `WHERE` có thể cho kết quả khác nhau với outer join. Ví dụ:

```sql
SELECT c.customer_id, o.order_id
FROM customers c
LEFT JOIN orders o
  ON o.customer_id = c.customer_id
 AND o.status = 'PAID';
```

Truy vấn giữ mọi khách hàng; đơn hàng chỉ được ghép nếu đã thanh toán. Khách chưa có đơn phù hợp vẫn xuất hiện với cột đơn hàng là `NULL`.

Nếu chuyển điều kiện thành `WHERE o.status = 'PAID'`, các hàng được bổ sung với `NULL` sẽ bị loại, khiến kết quả gần với inner join hơn. Do đó, không thể di chuyển mọi điều kiện qua mọi phép join mà không xét loại join và vị trí điều kiện.

### 5.4. Thứ tự, LIMIT và hàm không thuần

Quan hệ không có thứ tự. Nếu ứng dụng cần thứ tự cụ thể, SQL phải dùng `ORDER BY`. Hai truy vấn không có `ORDER BY` có thể trả các hàng theo thứ tự khác nhau tùy kế hoạch, chỉ mục hoặc cách lưu trữ.

Tương tự, `LIMIT`, `OFFSET`, hàm sinh số ngẫu nhiên, thời gian hiện tại hoặc hàm có tác dụng phụ có thể làm phép biến đổi thứ tự thay đổi kết quả quan sát được. Optimizer chỉ được đổi thứ tự khi bảo đảm hợp đồng ngữ nghĩa của truy vấn.

## 6. Từ biểu thức logic đến kế hoạch vật lý

Đại số quan hệ mô tả **cần tính kết quả nào**. Để thực thi, hệ quản trị cần chọn **cách tính cụ thể nào**. Một truy vấn có thể được xử lý qua các bước khái quát:

```mermaid
flowchart TD
    A[SQL do nguoi viet khai bao] --> B[Phan tich cu phap va kiem tra ngu nghia]
    B --> C[Bieu thuc dai so quan he / logical plan]
    C --> D[Bien doi va toi uu logic]
    D --> E[Lua chon physical operators]
    E --> F[Ke hoach thuc thi]
    F --> G[Doc du lieu va tinh ket qua]
```

Ví dụ, cùng một phép join logic có thể được thực hiện bằng nhiều thuật toán:

| Thuật toán join | Cách hoạt động khái quát | Thường phù hợp khi |
|---|---|---|
| Nested-loop join | Với mỗi hàng bên ngoài, tìm hàng khớp ở phía trong | Một phía nhỏ, hoặc phía trong có chỉ mục phù hợp |
| Hash join | Băm khóa của một phía rồi dò các hàng phía còn lại | Join bằng trên tập dữ liệu lớn, có thể cấp bộ nhớ cho bảng băm |
| Sort-merge join | Sắp xếp hai phía theo khóa rồi quét ghép | Dữ liệu đã có thứ tự hoặc chi phí sắp xếp hợp lý |

Tương tự, phép chọn có thể quét toàn bảng (*table scan*), dùng chỉ mục (*index scan*) hoặc đọc theo phân vùng. Các lựa chọn này là toán tử vật lý; chúng không làm thay đổi ý nghĩa logic của truy vấn.

## 7. Optimizer chọn kế hoạch như thế nào?

Một optimizer thường cân nhắc nhiều kế hoạch tương đương và ước tính chi phí của chúng. Chi phí có thể gồm lượng I/O, CPU, bộ nhớ, mạng, số hàng trung gian và độ trễ. Trong hệ thống phân tán, chi phí truyền dữ liệu giữa các nút có thể quan trọng hơn CPU.

### 7.1. Cardinality và selectivity

**Cardinality** là số bộ ước tính ở một bước của kế hoạch. **Selectivity** mô tả tỷ lệ bộ được giữ lại sau điều kiện lọc. Nếu bảng có 1.000.000 hàng và điều kiện có selectivity 0,01, optimizer có thể ước tính còn khoảng 10.000 hàng.

Ước tính này ảnh hưởng đến lựa chọn kế hoạch. Nếu một điều kiện lọc giảm dữ liệu rất mạnh, lọc trước join thường có lợi. Nếu điều kiện gần như không lọc gì, quét tuần tự có thể rẻ hơn việc truy cập chỉ mục và đọc nhiều trang rời rạc.

### 7.2. Thống kê dữ liệu

Optimizer sử dụng thống kê như:

- Số hàng và số trang của bảng.
- Số giá trị phân biệt của thuộc tính.
- Phân bố giá trị, histogram và tỷ lệ `NULL`.
- Thống kê tương quan giữa các thuộc tính nếu hệ quản trị hỗ trợ.
- Kích thước chỉ mục và thông tin phân vùng.

Thống kê cũ hoặc thiếu có thể làm cardinality estimate sai. Khi đó, optimizer có thể chọn thứ tự join hoặc thuật toán join không phù hợp. Cập nhật thống kê và kiểm tra kế hoạch thực thi là bước quan trọng khi truy vấn chậm bất thường.

### 7.3. Cost-based optimization

Trong tối ưu dựa trên chi phí (*cost-based optimization*), optimizer tạo hoặc khảo sát các phương án, ước tính chi phí và chọn phương án có chi phí thấp theo mô hình của hệ quản trị. Chi phí ước tính không phải thời gian chạy được bảo đảm. Nó là mô hình dự đoán dựa trên thống kê, cấu hình, tài nguyên và giả định về dữ liệu.

Không phải optimizer nào cũng khảo sát toàn bộ kế hoạch có thể. Số cách kết hợp join tăng rất nhanh theo số bảng, nên hệ thống thường dùng quy hoạch động, quy tắc tìm kiếm, heuristic hoặc giới hạn không gian tìm kiếm.

### 7.4. Kế hoạch tĩnh và thích nghi

Một số hệ quản trị chọn kế hoạch trước khi thực thi. Một số hệ thống có thể điều chỉnh trong khi chạy nếu phát hiện ước tính khác xa thực tế, chẳng hạn đổi chiến lược join hoặc phân phối công việc. Khả năng này phụ thuộc vào hệ quản trị và cấu hình.

Vì vậy, hai lần chạy cùng một câu SQL có thể dùng kế hoạch khác nhau khi thống kê, tham số, dữ liệu hoặc tải hệ thống thay đổi. Nếu kết quả tuân thủ cùng ngữ nghĩa, khác biệt kế hoạch không phải lỗi. Điều cần kiểm soát là tính đúng và chi phí thực tế.

## 8. Khóa, phụ thuộc và ràng buộc giúp optimizer suy luận

Lược đồ dữ liệu không chỉ mô tả kiểu cột. Khóa và ràng buộc còn cung cấp thông tin về quan hệ giữa các bộ, giúp kiểm tra dữ liệu và hỗ trợ tối ưu.

- **Primary key:** xác định duy nhất một bộ trong quan hệ.
- **Unique constraint:** yêu cầu giá trị hoặc tổ hợp giá trị không trùng theo quy tắc hệ quản trị.
- **Foreign key:** bảo đảm giá trị tham chiếu trỏ đến một khóa hợp lệ, trong phạm vi ràng buộc được bật và kiểm tra.
- **Functional dependency:** mô tả quan hệ xác định giữa các thuộc tính, ví dụ `customer_id → name` nếu mỗi mã khách hàng xác định một tên trong lược đồ đang xét.
- **Check constraint:** giới hạn giá trị hợp lệ, ví dụ `total >= 0`.

Nếu optimizer biết `orders.customer_id` tham chiếu đến khóa duy nhất của `customers.customer_id`, nó có thể suy luận rằng mỗi đơn hàng ghép với tối đa một khách hàng. Trong một số trường hợp, nếu truy vấn không dùng thuộc tính nào từ bảng khách hàng và ràng buộc bảo đảm quan hệ, optimizer có thể loại bỏ join mà không đổi kết quả. Khả năng thực tế phụ thuộc hệ quản trị, tính hợp lệ của ràng buộc và ngữ nghĩa truy vấn.

Ràng buộc sai, không được kiểm tra hoặc không phản ánh dữ liệu thực có thể khiến giả định tối ưu hóa không còn đúng. Không nên khai báo khóa ngoại hoặc tính duy nhất chỉ để “giúp optimizer” nếu dữ liệu nghiệp vụ không bảo đảm các điều kiện đó.

## 9. Đọc và đánh giá kế hoạch truy vấn

Khi truy vấn chậm, cần xem kế hoạch thực thi thay vì chỉ rút ngắn câu SQL. Các công cụ như `EXPLAIN` hoặc `EXPLAIN ANALYZE` (tên và hành vi tùy hệ quản trị) cho biết các toán tử, thứ tự join, ước tính số hàng và đôi khi cả số liệu thực tế.

Ví dụ cú pháp thường gặp:

```sql
EXPLAIN
SELECT c.name, o.order_id
FROM customers c
JOIN orders o
  ON o.customer_id = c.customer_id
WHERE o.status = 'PAID'
  AND o.total >= 400000;
```

Khi đọc kế hoạch, hãy chú ý:

1. Bảng nào được đọc trước và vì sao?
2. Điều kiện lọc có được áp dụng sớm không?
3. Có quét toàn bảng trong khi chỉ mục phù hợp có thể giúp ích không?
4. Số hàng ước tính có khác nhiều so với số hàng thực tế không?
5. Join dùng nested-loop, hash hay sort-merge; lựa chọn đó có phù hợp kích thước dữ liệu không?
6. Có bước sort, hash hoặc materialize tốn bộ nhớ hay ghi tạm ra đĩa không?
7. Dữ liệu có bị truyền qua mạng hoặc phân vùng lại quá nhiều không?

`EXPLAIN ANALYZE` ở một số hệ quản trị thực sự chạy câu truy vấn. Với câu lệnh có tác dụng phụ hoặc dữ liệu lớn, cần hiểu hành vi và môi trường trước khi dùng. Không nên chạy thử một câu `UPDATE` hoặc `DELETE` trên dữ liệu thật chỉ để xem kế hoạch mà không có biện pháp kiểm soát.

## 10. Một quy trình tư duy khi tối ưu truy vấn

Khi cần cải thiện một truy vấn, có thể đi theo trình tự:

1. **Xác định kết quả đúng:** viết rõ hàng, cột, điều kiện, bản sao và thứ tự mà ứng dụng thực sự cần.
2. **Hiểu lược đồ:** kiểm tra khóa, khóa ngoại, kiểu dữ liệu, `NULL`, phân vùng và chỉ mục hiện có.
3. **Đọc kế hoạch hiện tại:** xem toán tử, cardinality ước tính, chi phí và số liệu thực tế nếu có.
4. **Tìm điểm tốn kém:** lọc muộn, join tạo nhiều hàng trung gian, quét dữ liệu rộng, sort lớn hoặc truyền dữ liệu nhiều.
5. **Xem các biến đổi logic hợp lệ:** selection pushdown, projection pruning, rút gọn điều kiện, thay đổi cách diễn đạt join hoặc loại bỏ công việc dư thừa.
6. **Kiểm tra kế hoạch mới:** so sánh toán tử, ước tính và thời gian trên dữ liệu đại diện.
7. **Xác minh tương đương:** so sánh kết quả trên trường hợp bình thường, rỗng, trùng, `NULL` và dữ liệu biên.

Không nên tối ưu bằng cách viết lại SQL chỉ để có vẻ ngắn hơn. Một câu truy vấn rõ ràng thường giúp cả người đọc lẫn optimizer hiểu ý định. Hãy thay đổi khi có bằng chứng về chi phí và xác minh rằng ngữ nghĩa không đổi.

## 11. Checklist về đại số quan hệ và tối ưu hóa

1. Quan hệ đầu vào, thuộc tính và miền giá trị là gì?
2. Truy vấn cần chọn hàng, chiếu cột, kết, hợp, hiệu hay nhóm dữ liệu?
3. Có cần giữ bản sao hay loại bản sao?
4. Điều kiện có liên quan đến `NULL`, outer join, thứ tự hoặc `LIMIT` không?
5. Có thể đẩy phép chọn hoặc phép chiếu xuống sớm hơn không?
6. Có nhiều thứ tự join tương đương và kế hoạch nào có thể giảm dữ liệu trung gian?
7. Optimizer đang dùng thống kê và ràng buộc nào để ước tính cardinality?
8. Kế hoạch vật lý dùng scan, index, nested-loop, hash hay sort-merge?
9. Số hàng thực tế có khác xa ước tính không?
10. Kết quả sau tối ưu đã được kiểm tra trên các trường hợp biên chưa?

Đại số quan hệ tạo ra ngôn ngữ toán học để diễn đạt phép toán trên dữ liệu và chứng minh những cách viết tương đương. Nhờ đó, hệ quản trị có thể tách ý định truy vấn khỏi cách thực thi, biến đổi kế hoạch logic và chọn thuật toán vật lý phù hợp. Hiểu các phép toán và giới hạn ngữ nghĩa của chúng giúp lập trình viên viết truy vấn rõ ràng, đánh giá kế hoạch có cơ sở và tránh những tối ưu làm thay đổi kết quả.
