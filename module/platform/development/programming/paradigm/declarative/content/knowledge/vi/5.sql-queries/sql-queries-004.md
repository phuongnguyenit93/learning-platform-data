# GROUP BY, HAVING và phân biệt lọc trước hoặc sau tổng hợp

Trong **Declarative Programming (lập trình khai báo)**, SQL cho phép mô tả tập dữ liệu cần nhận được bằng điều kiện, phép nhóm và hàm tổng hợp. Khi viết báo cáo hoặc truy vấn phân tích, hai mệnh đề `WHERE` và `HAVING` thường xuất hiện cùng nhau nhưng hoạt động ở hai mức khác nhau: **`WHERE` lọc từng hàng trước khi nhóm; `HAVING` lọc từng nhóm sau khi tổng hợp**.

Phân biệt đúng hai mốc này quyết định ý nghĩa của truy vấn. Nếu lọc quá sớm, ta có thể vô tình loại bỏ những dòng vẫn cần đóng góp vào tổng. Nếu lọc quá muộn, engine có thể phải nhóm và tính toán trên nhiều dữ liệu hơn mức cần thiết. Mục tiêu là diễn đạt đúng yêu cầu trước, sau đó để hệ quản trị cơ sở dữ liệu chọn kế hoạch thực thi phù hợp mà vẫn bảo toàn kết quả.

```mermaid
flowchart TD
    A[FROM và JOIN<br/>Tạo tập hàng đầu vào] --> B[WHERE<br/>Lọc từng hàng]
    B --> C[GROUP BY<br/>Chia hàng thành các nhóm]
    C --> D[Hàm tổng hợp<br/>COUNT, SUM, AVG, MIN, MAX]
    D --> E[HAVING<br/>Lọc các nhóm theo kết quả tổng hợp]
    E --> F[SELECT<br/>Tạo các cột kết quả]
    F --> G[ORDER BY<br/>Sắp xếp kết quả nếu được yêu cầu]
```

## 1. Vì sao cần nhóm và tổng hợp?

Một bảng giao dịch thường lưu mỗi giao dịch trên một hàng. Nhưng câu hỏi nghiệp vụ có thể yêu cầu thông tin ở mức khách hàng, sản phẩm, tháng hoặc khu vực. Ví dụ:

- Mỗi khách hàng đã đặt bao nhiêu đơn?
- Doanh thu của từng cửa hàng trong tháng là bao nhiêu?
- Sản phẩm nào được bán trên 100 lần?
- Khu vực nào có giá trị đơn hàng trung bình cao hơn một ngưỡng?

Các câu hỏi này cần gom nhiều hàng thành nhóm, rồi tính một giá trị đại diện cho mỗi nhóm. `GROUP BY` xác định **ranh giới nhóm**; hàm tổng hợp tính **giá trị của nhóm**.

Giả sử bảng `orders` có các cột `order_id`, `customer_id`, `status`, `total_amount` và `created_at`:

| order_id | customer_id | status | total_amount |
|---:|---|---|---:|
| 101 | A | PAID | 1.200.000 |
| 102 | A | PAID | 800.000 |
| 103 | A | PENDING | 900.000 |
| 104 | B | PAID | 4.500.000 |
| 105 | B | PAID | 600.000 |
| 106 | C | PAID | 500.000 |

Nếu cần tổng số tiền đã thanh toán theo khách hàng, ta phải loại đơn chưa thanh toán, gom các hàng còn lại theo `customer_id`, rồi tính tổng `total_amount`.

```sql
SELECT
    customer_id,
    COUNT(*) AS paid_order_count,
    SUM(total_amount) AS paid_revenue
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
```

Kết quả có một hàng cho mỗi khách hàng có ít nhất một đơn `PAID`:

| customer_id | paid_order_count | paid_revenue |
|---|---:|---:|
| A | 2 | 2.000.000 |
| B | 2 | 5.100.000 |
| C | 1 | 500.000 |

Đơn `PENDING` của A không tham gia phép tổng hợp vì đã bị `WHERE` loại trước khi nhóm.

## 2. GROUP BY: xác định các nhóm

`GROUP BY` chia tập hàng đầu vào thành các nhóm dựa trên một hoặc nhiều biểu thức. Các hàng có cùng giá trị của khóa nhóm được đưa vào cùng nhóm. Sau đó, truy vấn có thể tính các hàm tổng hợp cho từng nhóm.

### Nhóm theo một cột

```sql
SELECT customer_id, COUNT(*) AS order_count
FROM orders
GROUP BY customer_id;
```

Truy vấn tạo một nhóm cho mỗi `customer_id` và đếm số hàng trong nhóm. Nếu một khách hàng có 20 đơn, kết quả của khách hàng đó vẫn chỉ là một hàng với `order_count = 20`.

### Nhóm theo nhiều cột

```sql
SELECT
    customer_id,
    status,
    COUNT(*) AS order_count,
    SUM(total_amount) AS amount_sum
FROM orders
GROUP BY customer_id, status;
```

Khóa nhóm ở đây là cặp `(customer_id, status)`. Khách hàng A có thể tạo hai nhóm khác nhau: `(A, PAID)` và `(A, PENDING)`. Nhóm theo nhiều cột có nghĩa là mọi giá trị khóa trong nhóm phải khớp nhau theo quy tắc so sánh của hệ quản trị.

### Nhóm theo biểu thức

Có thể nhóm theo biểu thức như tháng tạo đơn hoặc loại sản phẩm:

```sql
SELECT
    EXTRACT(YEAR FROM created_at) AS order_year,
    EXTRACT(MONTH FROM created_at) AS order_month,
    COUNT(*) AS order_count
FROM orders
GROUP BY
    EXTRACT(YEAR FROM created_at),
    EXTRACT(MONTH FROM created_at);
```

Khi nhóm theo biểu thức ngày giờ, cần thống nhất múi giờ và cách xác định kỳ. Một giao dịch sát ranh giới ngày hoặc tháng có thể thuộc kỳ khác nếu chuyển múi giờ trước khi nhóm.

### GROUP BY làm thay đổi mức chi tiết của kết quả

Trước khi nhóm, mỗi hàng thường biểu diễn một giao dịch. Sau `GROUP BY customer_id`, mỗi hàng kết quả biểu diễn một khách hàng. Đây là thay đổi *granularity* (mức chi tiết). Vì vậy, cột không nằm trong khóa nhóm thường không thể xuất hiện độc lập trong `SELECT`, trừ khi nó được tổng hợp hoặc hệ quản trị cho phép dựa trên một phụ thuộc hàm đã xác định.

Ví dụ sau không hợp lệ trong SQL chuẩn vì `status` không nằm trong khóa nhóm và cũng không được tổng hợp:

```sql
-- Không hợp lệ trong SQL chuẩn:
SELECT customer_id, status, SUM(total_amount)
FROM orders
GROUP BY customer_id;
```

Một khách hàng có thể có nhiều trạng thái đơn, nên không có một giá trị `status` duy nhất để hiển thị cho cả nhóm. Hãy thêm `status` vào `GROUP BY`, hoặc xác định quy tắc tổng hợp phù hợp nếu yêu cầu nghiệp vụ thực sự cần một giá trị đại diện.

## 3. Các hàm tổng hợp thường dùng

Hàm tổng hợp nhận nhiều giá trị trong một nhóm và tạo ra một giá trị:

| Hàm | Ý nghĩa | Ví dụ sử dụng |
|---|---|---|
| `COUNT(*)` | Đếm số hàng trong nhóm | Số đơn của khách hàng |
| `COUNT(column)` | Đếm số hàng có giá trị cột khác `NULL` | Số đơn có ghi nhận số tiền |
| `COUNT(DISTINCT column)` | Đếm số giá trị khác nhau, bỏ qua `NULL` | Số sản phẩm khác nhau đã bán |
| `SUM(column)` | Tính tổng các giá trị khác `NULL` | Tổng doanh thu |
| `AVG(column)` | Tính trung bình các giá trị khác `NULL` | Giá trị đơn trung bình |
| `MIN(column)` | Giá trị nhỏ nhất khác `NULL` | Đơn có giá trị thấp nhất |
| `MAX(column)` | Giá trị lớn nhất khác `NULL` | Đơn có giá trị cao nhất |

Ví dụ kết hợp nhiều hàm:

```sql
SELECT
    customer_id,
    COUNT(*) AS order_count,
    COUNT(total_amount) AS known_amount_count,
    SUM(total_amount) AS total_amount,
    AVG(total_amount) AS average_amount,
    MIN(total_amount) AS smallest_order,
    MAX(total_amount) AS largest_order
FROM orders
GROUP BY customer_id;
```

### COUNT(*) và COUNT(column) không giống nhau

`COUNT(*)` đếm tất cả hàng trong nhóm, kể cả hàng có cột `NULL`. `COUNT(total_amount)` chỉ đếm hàng mà `total_amount` khác `NULL`. Nếu một khách hàng có bốn đơn, trong đó một đơn chưa có số tiền, hai hàm có thể trả về 4 và 3.

### SUM và AVG xử lý NULL

Các hàm `SUM`, `AVG`, `MIN` và `MAX` thường bỏ qua giá trị `NULL`. `SUM` hoặc `AVG` có thể trả `NULL` nếu không có giá trị khác `NULL` để tính. Nếu nghiệp vụ coi thiếu dữ liệu là 0, có thể dùng `COALESCE`, nhưng chỉ khi quy tắc đó đã được xác nhận:

```sql
SELECT
    customer_id,
    SUM(COALESCE(total_amount, 0)) AS amount_treating_missing_as_zero
FROM orders
GROUP BY customer_id;
```

Thay `NULL` bằng 0 làm thay đổi ý nghĩa dữ liệu. “Không biết số tiền” không nhất thiết tương đương “số tiền bằng 0”. Cần chọn quy tắc có chủ đích và kiểm thử nó.

## 4. WHERE: lọc hàng trước khi tổng hợp

`WHERE` đánh giá điều kiện trên từng hàng sau khi hình thành nguồn dữ liệu từ `FROM` và `JOIN`, nhưng trước `GROUP BY`. Những hàng không thỏa điều kiện không tham gia nhóm và không đóng góp vào các hàm tổng hợp.

Ví dụ, chỉ tính doanh thu từ đơn đã thanh toán trong năm 2026:

```sql
SELECT
    customer_id,
    SUM(total_amount) AS paid_revenue
FROM orders
WHERE status = 'PAID'
  AND created_at >= DATE '2026-01-01'
  AND created_at < DATE '2027-01-01'
GROUP BY customer_id;
```

Các điều kiện trong `WHERE` là điều kiện ở cấp hàng: trạng thái của từng đơn và ngày tạo của từng đơn. Chúng xác định những giao dịch nào được phép đóng góp vào tổng doanh thu.

`WHERE` phù hợp với:

- Điều kiện theo thuộc tính của từng bản ghi.
- Giới hạn khoảng thời gian hoặc phạm vi dữ liệu đầu vào.
- Loại bỏ bản ghi không hợp lệ hoặc không thuộc phạm vi báo cáo.
- Điều kiện nối hoặc điều kiện nguồn dữ liệu được đặt trong `JOIN`/`ON` khi phù hợp.

Không thể đặt trực tiếp một điều kiện tổng hợp như `SUM(total_amount) > 5000000` trong `WHERE`, vì tổng theo nhóm chưa được tính ở giai đoạn này. Muốn lọc theo tổng, dùng `HAVING` hoặc truy vấn ngoài trên kết quả đã tổng hợp.

## 5. HAVING: lọc nhóm sau khi tổng hợp

`HAVING` đánh giá điều kiện trên mỗi nhóm sau khi `GROUP BY` đã tạo nhóm và các giá trị tổng hợp đã được xác định. Điều kiện có thể dựa trên khóa nhóm hoặc hàm tổng hợp.

Ví dụ: chỉ lấy khách hàng có ít nhất hai đơn đã thanh toán và doanh thu đã thanh toán vượt năm triệu:

```sql
SELECT
    customer_id,
    COUNT(*) AS paid_order_count,
    SUM(total_amount) AS paid_revenue
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
HAVING COUNT(*) >= 2
   AND SUM(total_amount) > 5000000;
```

Trên dữ liệu minh họa ở phần đầu, khách hàng A có hai đơn nhưng tổng chỉ là 2.000.000 nên không đạt ngưỡng doanh thu. B có hai đơn và tổng 5.100.000 nên được giữ lại. C chỉ có một đơn nên không đạt điều kiện số lượng.

Kết quả:

| customer_id | paid_order_count | paid_revenue |
|---|---:|---:|
| B | 2 | 5.100.000 |

Điều kiện `COUNT(*) >= 2` và `SUM(total_amount) > 5000000` được đánh giá trên mỗi nhóm, vì thế thuộc `HAVING`.

### HAVING có thể lọc theo khóa nhóm

Một điều kiện `HAVING` không nhất thiết phải chứa hàm tổng hợp. Ví dụ:

```sql
SELECT customer_id, COUNT(*) AS order_count
FROM orders
GROUP BY customer_id
HAVING customer_id <> 'TEST';
```

Điều kiện này hợp lệ vì `customer_id` là khóa nhóm. Tuy nhiên, nếu điều kiện chỉ lọc giá trị của từng hàng và có thể đặt trong `WHERE`, thông thường nên đặt ở `WHERE` để loại hàng trước khi nhóm. Điều đó diễn đạt đúng mức dữ liệu và có thể giảm công việc tổng hợp.

## 6. WHERE và HAVING: khác nhau ở thời điểm và đối tượng lọc

| Tiêu chí | WHERE | HAVING |
|---|---|---|
| Đối tượng | Hàng riêng lẻ | Nhóm hàng |
| Thời điểm logic | Trước `GROUP BY` | Sau `GROUP BY` và tổng hợp |
| Điều kiện điển hình | `status = 'PAID'` | `SUM(total_amount) > 5000000` |
| Có thể dùng hàm tổng hợp? | Không dùng trực tiếp trong điều kiện `WHERE` của cùng cấp truy vấn | Có thể dùng hàm tổng hợp |
| Tác động | Quyết định hàng nào đóng góp vào nhóm | Quyết định nhóm nào xuất hiện trong kết quả |

Hãy nhớ bằng hai câu hỏi:

- “Bản ghi này có được tính vào báo cáo không?” → `WHERE`.
- “Sau khi tính xong, nhóm này có đủ điều kiện xuất hiện không?” → `HAVING`.

## 7. Vì sao chuyển điều kiện giữa WHERE và HAVING có thể làm sai kết quả?

Xét yêu cầu: tính doanh thu từ tất cả đơn đã thanh toán của từng khách hàng, rồi chỉ giữ khách hàng có tổng doanh thu lớn hơn ba triệu.

Truy vấn đúng:

```sql
SELECT customer_id, SUM(total_amount) AS revenue
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
HAVING SUM(total_amount) > 3000000;
```

Giả sử khách hàng A có hai đơn đã thanh toán: 1.200.000 và 2.000.000. Tổng của A là 3.200.000 nên đạt điều kiện.

Nếu cố thay điều kiện tổng bằng lọc hàng `total_amount > 3000000` trong `WHERE`:

```sql
-- Đây là một yêu cầu khác, không tương đương truy vấn trên.
SELECT customer_id, SUM(total_amount) AS revenue
FROM orders
WHERE status = 'PAID'
  AND total_amount > 3000000
GROUP BY customer_id;
```

Không đơn nào của A vượt ba triệu nên cả hai đơn bị loại trước khi nhóm. A không xuất hiện, dù tổng hai đơn vượt ngưỡng. Ta đã đổi câu hỏi từ “tổng nhóm có vượt ba triệu không?” thành “có hàng riêng lẻ nào vượt ba triệu không?”.

Ngược lại, nếu yêu cầu là “chỉ cộng những đơn có giá trị trên một triệu, rồi lấy khách hàng có tổng phần đơn đó trên ba triệu”, thì điều kiện `total_amount > 1000000` thuộc `WHERE` và `HAVING` vẫn kiểm tra tổng của các hàng còn lại. Ý nghĩa phụ thuộc vào câu hỏi nghiệp vụ, không phụ thuộc vào việc điều kiện trông giống nhau.

## 8. Thứ tự xử lý logic của một truy vấn nhóm

Một mô hình đơn giản để đọc truy vấn SQL có `GROUP BY` là:

1. `FROM` và `JOIN`: xác định nguồn hàng và kết hợp các bảng.
2. `WHERE`: loại các hàng không thuộc phạm vi.
3. `GROUP BY`: phân chia hàng còn lại thành nhóm.
4. Tính hàm tổng hợp và áp dụng `HAVING`: tạo số liệu nhóm rồi loại nhóm không đạt.
5. `SELECT`: tạo biểu thức và cột kết quả.
6. `DISTINCT`: loại các dòng kết quả trùng nếu được yêu cầu.
7. `ORDER BY`: sắp xếp kết quả.
8. `LIMIT`/`OFFSET` hoặc cú pháp phân trang tương ứng: giới hạn phần kết quả trả về.

Đây là **thứ tự logic** để hiểu ý nghĩa truy vấn, không phải cam kết rằng engine thực hiện vật lý đúng tuần tự như vậy. Optimizer có thể đổi thứ tự phép toán, dùng chỉ mục, chọn thuật toán nhóm hoặc đẩy điều kiện xuống nguồn nếu vẫn bảo toàn ngữ nghĩa.

Vì `SELECT` được xét sau `HAVING` trong mô hình logic, một số hệ quản trị không cho dùng bí danh được tạo trong `SELECT` ở `HAVING`. Để truy vấn dễ chuyển đổi giữa các hệ quản trị, hãy lặp lại biểu thức tổng hợp trong `HAVING` hoặc tách bước tổng hợp thành CTE/subquery. Khả năng dùng bí danh và quy tắc về biểu thức không nằm trong `GROUP BY` có khác biệt giữa các dialect.

## 9. Một số mẫu truy vấn thường gặp

### Đếm khách hàng theo trạng thái đơn

```sql
SELECT status, COUNT(*) AS order_count
FROM orders
GROUP BY status
ORDER BY order_count DESC;
```

Truy vấn tạo một nhóm cho mỗi trạng thái. Nếu `status` có `NULL`, các hàng có giá trị khóa nhóm `NULL` được gom vào cùng một nhóm theo quy tắc nhóm của SQL.

### Tìm sản phẩm bán nhiều hơn 100 đơn vị

```sql
SELECT product_id, SUM(quantity) AS units_sold
FROM order_items
WHERE item_status = 'CONFIRMED'
GROUP BY product_id
HAVING SUM(quantity) > 100
ORDER BY units_sold DESC;
```

`WHERE` chọn các dòng chi tiết được xác nhận; `HAVING` chọn sản phẩm có tổng số lượng vượt 100.

### Tìm tháng có doanh thu cao

```sql
SELECT
    EXTRACT(YEAR FROM created_at) AS order_year,
    EXTRACT(MONTH FROM created_at) AS order_month,
    SUM(total_amount) AS revenue
FROM orders
WHERE status = 'PAID'
GROUP BY
    EXTRACT(YEAR FROM created_at),
    EXTRACT(MONTH FROM created_at)
HAVING SUM(total_amount) >= 100000000
ORDER BY order_year, order_month;
```

Truy vấn lọc đơn trước, tổng hợp theo năm và tháng, rồi chỉ giữ các kỳ có doanh thu đạt ngưỡng.

### Tổng hợp qua phép JOIN

```sql
SELECT
    c.region,
    COUNT(o.order_id) AS paid_order_count,
    SUM(o.total_amount) AS revenue
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.customer_id
WHERE o.status = 'PAID'
GROUP BY c.region
HAVING SUM(o.total_amount) > 10000000;
```

Kết quả ở mức vùng. Cần kiểm tra khóa nối có làm nhân bản hàng hay không. Nếu một khách hàng nối với nhiều dòng địa chỉ hoặc nhiều bản ghi phân loại, số lượng và tổng tiền có thể bị nhân lên. Trước khi nhóm, phải hiểu cardinality của quan hệ và điều kiện `JOIN`.

## 10. NULL và nhóm không có dữ liệu

SQL dùng logic ba giá trị trong điều kiện: `TRUE`, `FALSE` và `UNKNOWN`. `WHERE` và `HAVING` chỉ giữ những hàng hoặc nhóm mà điều kiện đánh giá là `TRUE`; `FALSE` và `UNKNOWN` đều bị loại.

Ví dụ:

```sql
SELECT customer_id, SUM(total_amount) AS revenue
FROM orders
GROUP BY customer_id
HAVING SUM(total_amount) > 0;
```

Nếu mọi `total_amount` trong một nhóm đều `NULL`, `SUM(total_amount)` có thể là `NULL`; so sánh `NULL > 0` cho `UNKNOWN`, nên nhóm không qua `HAVING`. Nếu nghiệp vụ muốn coi tổng thiếu là 0, có thể viết `HAVING COALESCE(SUM(total_amount), 0) > 0`, nhưng cần xác nhận ý nghĩa thay thế.

Một truy vấn tổng hợp không có `GROUP BY` thường xử lý toàn bộ tập hàng như một nhóm duy nhất. Trên đầu vào rỗng, `COUNT(*)` trả 0, còn `SUM`, `AVG`, `MIN` và `MAX` thường trả `NULL`. Với `GROUP BY`, nếu không có hàng đầu vào thì không có nhóm nào được tạo, vì vậy kết quả không có hàng. Phân biệt này quan trọng khi xử lý báo cáo không có giao dịch.

## 11. HAVING, truy vấn con và CTE

`HAVING` là cách trực tiếp để lọc kết quả nhóm. Đôi khi có thể tách bước tổng hợp thành CTE hoặc subquery rồi lọc ở truy vấn ngoài. Cách này hữu ích khi cần dùng kết quả tổng hợp nhiều lần, đặt bí danh dễ đọc hoặc kết hợp với các phép toán tiếp theo.

```sql
WITH customer_revenue AS (
    SELECT
        customer_id,
        COUNT(*) AS paid_order_count,
        SUM(total_amount) AS paid_revenue
    FROM orders
    WHERE status = 'PAID'
    GROUP BY customer_id
)
SELECT customer_id, paid_order_count, paid_revenue
FROM customer_revenue
WHERE paid_order_count >= 2
  AND paid_revenue > 5000000;
```

Điều kiện ở truy vấn ngoài được đánh giá trên các hàng đã tổng hợp trong CTE. Về ý nghĩa, nó tương đương với điều kiện `HAVING` trong ví dụ trước. Tuy nhiên, CTE không mặc định luôn được vật chất hóa thành bảng tạm; engine có thể inline hoặc tối ưu theo cách riêng của hệ quản trị.

## 12. GROUP BY khác với window function

`GROUP BY` gom nhiều hàng thành một hàng cho mỗi nhóm. Window function tính giá trị trên một cửa sổ hàng nhưng vẫn giữ lại từng hàng đầu vào trong kết quả.

Ví dụ dùng `GROUP BY`:

```sql
SELECT customer_id, SUM(total_amount) AS customer_total
FROM orders
GROUP BY customer_id;
```

Mỗi khách hàng chỉ xuất hiện một lần.

Ví dụ dùng window function:

```sql
SELECT
    order_id,
    customer_id,
    total_amount,
    SUM(total_amount) OVER (PARTITION BY customer_id) AS customer_total
FROM orders;
```

Mỗi đơn hàng vẫn là một hàng; `customer_total` được lặp trên các hàng cùng khách hàng. Nếu cần xem chi tiết từng giao dịch cùng tổng nhóm, window function phù hợp hơn. Nếu chỉ cần một dòng cho mỗi nhóm, `GROUP BY` là lựa chọn tự nhiên.

## 13. Engine thực thi và tối ưu truy vấn nhóm

Hệ quản trị cơ sở dữ liệu thường phân tích truy vấn thành một cây toán tử hoặc kế hoạch thực thi. Với truy vấn nhóm, các chiến lược vật lý thường gặp gồm:

- **Hash aggregation:** dùng cấu trúc băm theo khóa nhóm để tích lũy số liệu. Thường hữu ích khi dữ liệu không được sắp xếp theo khóa nhóm và bộ nhớ đủ đáp ứng.
- **Sort-based aggregation:** sắp xếp theo khóa nhóm rồi xử lý các hàng liên tiếp có cùng khóa. Có thể tận dụng dữ liệu đã được sắp xếp hoặc chỉ mục phù hợp.
- **Partial aggregation:** tổng hợp một phần ở các phân vùng hoặc node, sau đó kết hợp kết quả trung gian. Cách này thường gặp trong xử lý song song và phân tán.

Optimizer có thể đẩy điều kiện trên cột nguồn xuống trước bước nhóm, chọn chỉ mục, giảm cột cần đọc hoặc thay đổi thứ tự phép nối. Điều kiện trên khóa nhóm đôi khi có thể được chuyển từ `HAVING` sang `WHERE` nếu phép biến đổi tương đương và không làm thay đổi hành vi quan sát. Điều kiện chứa `SUM`, `COUNT` hoặc `AVG` thường phải được kiểm tra sau khi có giá trị nhóm.

Một số yếu tố ảnh hưởng hiệu năng:

- Số lượng nhóm và độ phân tán của khóa nhóm.
- Số hàng đầu vào sau `WHERE`.
- Kích thước dữ liệu và số cột cần giữ trong lúc tổng hợp.
- Chỉ mục, thống kê và thứ tự vật lý của dữ liệu.
- Bộ nhớ dành cho hash table hoặc sort; nếu thiếu bộ nhớ, engine có thể spill ra đĩa.
- Khả năng tổng hợp cục bộ rồi kết hợp trong hệ thống song song.

Không nên đoán kế hoạch chỉ từ cú pháp. Dùng `EXPLAIN` hoặc công cụ tương ứng để xem kế hoạch thực tế, sau đó đo trên dữ liệu đại diện.

## 14. Những lỗi và nhầm lẫn thường gặp

| Lỗi hoặc nhầm lẫn | Cách hiểu đúng |
|---|---|
| Đặt `SUM(...) > ...` trong `WHERE` | Điều kiện tổng hợp thuộc `HAVING` hoặc truy vấn ngoài sau khi nhóm. |
| Đưa điều kiện hàng vào `HAVING` dù có thể lọc sớm | Dùng `WHERE` để loại hàng trước nhóm, giúp ý nghĩa rõ và thường giảm chi phí. |
| Chọn cột không nằm trong `GROUP BY` và không tổng hợp | Mỗi nhóm có thể có nhiều giá trị cột đó; cần thêm khóa nhóm hoặc quy tắc tổng hợp. |
| Nghĩ `GROUP BY` tự sắp xếp kết quả | Không có `ORDER BY` thì thứ tự đầu ra không được bảo đảm. |
| Nghĩ `COUNT(column)` đếm mọi hàng | `COUNT(column)` bỏ qua `NULL`; dùng `COUNT(*)` để đếm hàng. |
| Chuyển ngưỡng tổng doanh thu thành ngưỡng từng đơn | Hai điều kiện có ý nghĩa khác nhau và có thể tạo kết quả khác. |
| Bỏ qua ảnh hưởng của JOIN trước GROUP BY | JOIN có thể nhân bản hàng, làm sai `COUNT` và `SUM`. |
| Coi `NULL` là 0 | `NULL` có ngữ nghĩa riêng; chỉ thay bằng 0 khi quy tắc nghiệp vụ yêu cầu. |
| Nghĩ CTE luôn là bảng tạm vật lý | Engine có thể inline hoặc tối ưu CTE tùy hệ quản trị và truy vấn. |

## 15. Quy trình thiết kế và kiểm thử truy vấn tổng hợp

Khi viết truy vấn có `GROUP BY` và `HAVING`, hãy đi theo trình tự:

1. **Xác định mức kết quả:** mỗi hàng cuối đại diện cho đơn hàng, khách hàng, sản phẩm, ngày hay nhóm nào?
2. **Xác định nguồn và khóa nối:** kiểm tra quan hệ `FROM`/`JOIN`, cardinality và nguy cơ nhân bản hàng.
3. **Xác định điều kiện cấp hàng:** trạng thái, khoảng ngày, loại bản ghi hoặc quyền truy cập nào cần đặt trong `WHERE`/`JOIN`?
4. **Xác định khóa nhóm:** một cột, nhiều cột hay biểu thức thời gian/phân loại?
5. **Xác định số liệu nhóm:** `COUNT`, `SUM`, `AVG`, `MIN`, `MAX` hay biểu thức tổng hợp nào cần tính?
6. **Xác định điều kiện cấp nhóm:** ngưỡng tổng, số lượng tối thiểu hoặc trung bình cần đạt nào thuộc `HAVING`?
7. **Xác định đầu ra và thứ tự:** chọn cột, alias, xử lý `NULL`, loại trùng và `ORDER BY`.
8. **Kiểm thử dữ liệu biên:** không có hàng, một nhóm, nhiều nhóm, dòng trùng, `NULL`, giá trị sát ngưỡng và JOIN một-nhiều.
9. **Kiểm tra kế hoạch và hiệu năng:** xem execution plan, số hàng ước tính/thực tế, chi phí nhóm và mức sử dụng bộ nhớ.

Một bộ dữ liệu kiểm thử tốt nên có ít nhất một nhóm đạt, một nhóm không đạt, một nhóm có nhiều hàng, một hàng bị `WHERE` loại và trường hợp giá trị tổng nằm đúng ngưỡng. Điều này giúp phát hiện lỗi đặt điều kiện sai tầng.

## 16. Câu hỏi tự kiểm tra

Cho bảng `orders` có `order_id`, `customer_id`, `status`, `total_amount` và `created_at`. Hãy viết truy vấn để tìm khách hàng có ít nhất ba đơn đã thanh toán trong năm 2026 và tổng giá trị các đơn đó lớn hơn 10 triệu đồng.

Sau đó giải thích:

- Điều kiện nào thuộc `WHERE`, điều kiện nào thuộc `HAVING`? Vì sao?
- Nếu chuyển `SUM(total_amount) > 10000000` thành `total_amount > 10000000` trong `WHERE`, câu hỏi nghiệp vụ đã thay đổi thế nào?
- Nếu `total_amount` có thể là `NULL`, `COUNT(*)`, `COUNT(total_amount)` và `SUM(total_amount)` có thể khác nhau ra sao?
- Nếu JOIN thêm bảng chi tiết sản phẩm trước khi nhóm theo khách hàng, điều gì có thể xảy ra với tổng doanh thu?
- Nếu cần hiển thị từng đơn hàng cùng tổng doanh thu khách hàng, nên dùng `GROUP BY` hay window function?

Khi luôn xác định rõ hàng nào được đưa vào nhóm, nhóm nào được giữ sau tổng hợp và mỗi hàng kết quả đại diện cho điều gì, ta sẽ viết được truy vấn SQL đúng ý nghĩa nghiệp vụ, dễ kiểm tra và có cơ sở để tối ưu.
