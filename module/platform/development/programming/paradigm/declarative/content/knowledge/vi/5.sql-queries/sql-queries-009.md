# CTE và cách đặt tên cho các bước của đặc tả

Khi một truy vấn SQL phải thực hiện nhiều phép biến đổi, việc viết tất cả trong một biểu thức lồng nhau có thể khiến người đọc khó nhận ra ý nghĩa của từng phần. *Common Table Expression* (CTE) cho phép đặt tên cho một kết quả trung gian ngay trong câu lệnh bằng mệnh đề `WITH`. Nhờ đó, truy vấn có thể được tổ chức thành các bước có tên, mỗi bước mô tả một phần của đặc tả.

CTE đặc biệt hữu ích khi cần diễn đạt một quy trình dữ liệu theo các ý nghĩa như “đơn hàng hợp lệ”, “doanh thu theo khách hàng”, “khách hàng đủ điều kiện” hoặc “xếp hạng kết quả”. Tên CTE biến một biểu thức truy vấn thành một thành phần có thể được đọc như một khái niệm nghiệp vụ.

Tuy nhiên, CTE là cấu trúc tổ chức và đặt tên trong một câu lệnh SQL. Nó không mặc nhiên tạo bảng tạm, không bảo đảm dữ liệu trung gian được lưu vật lý, và cũng không buộc engine thực thi đúng thứ tự văn bản từ trên xuống. Bộ tối ưu vẫn có thể biến đổi kế hoạch nếu bảo toàn ngữ nghĩa của truy vấn.

## 1. CTE là gì?

CTE là một kết quả truy vấn có tên, được khai báo trong phần `WITH` và có phạm vi sử dụng trong câu lệnh đi kèm. Cú pháp khái quát:

```sql
WITH cte_name AS (
    SELECT ...
    FROM ...
    WHERE ...
)
SELECT ...
FROM cte_name;
```

`cte_name` là tên của biểu thức bảng chung. Câu lệnh chính có thể tham chiếu tên đó như một nguồn dữ liệu, tương tự cách tham chiếu bảng hoặc view trong phạm vi truy vấn.

CTE giúp tách một truy vấn lớn thành các phần có ý nghĩa. Người viết mô tả mỗi bước bằng một truy vấn con được đặt tên, rồi kết hợp các bước ở câu lệnh cuối.

### 1.1. Ví dụ đầu tiên

Giả sử cần lấy các đơn hàng đã thanh toán có giá trị từ 1.000.000 trở lên:

```sql
WITH eligible_orders AS (
    SELECT order_id, customer_id, amount
    FROM orders
    WHERE status = 'PAID'
      AND amount >= 1000000
)
SELECT order_id, customer_id, amount
FROM eligible_orders;
```

Tên `eligible_orders` cho biết kết quả trung gian chứa các đơn hàng đủ điều kiện. Truy vấn chính có thể tập trung vào việc sử dụng tập dữ liệu đó.

Nếu không dùng CTE, có thể viết trực tiếp:

```sql
SELECT order_id, customer_id, amount
FROM orders
WHERE status = 'PAID'
  AND amount >= 1000000;
```

Với ví dụ ngắn, hai cách không khác nhiều về khả năng đọc. CTE có ích hơn khi kết quả trung gian có ý nghĩa riêng, được dùng nhiều lần trong cùng câu lệnh hoặc truy vấn có nhiều giai đoạn cần đặt tên.

## 2. CTE đặt tên cho các bước của đặc tả

Hãy xem một truy vấn báo cáo doanh thu theo khách hàng. Yêu cầu gồm các phần:

1. Chọn các đơn hàng đã thanh toán.
2. Tính tổng tiền theo từng khách hàng.
3. Chỉ giữ khách hàng có tổng tiền đạt ngưỡng.
4. Xếp hạng khách hàng theo tổng tiền giảm dần.
5. Trả về một số khách hàng đứng đầu.

Có thể diễn đạt các bước bằng CTE:

```sql
WITH paid_orders AS (
    SELECT order_id, customer_id, amount
    FROM orders
    WHERE status = 'PAID'
),
customer_revenue AS (
    SELECT customer_id, SUM(amount) AS total_revenue
    FROM paid_orders
    GROUP BY customer_id
),
qualified_customers AS (
    SELECT customer_id, total_revenue
    FROM customer_revenue
    WHERE total_revenue >= 10000000
),
ranked_customers AS (
    SELECT
        customer_id,
        total_revenue,
        ROW_NUMBER() OVER (
            ORDER BY total_revenue DESC, customer_id
        ) AS revenue_rank
    FROM qualified_customers
)
SELECT customer_id, total_revenue, revenue_rank
FROM ranked_customers
WHERE revenue_rank <= 10
ORDER BY revenue_rank;
```

Các tên CTE cho thấy ý nghĩa của từng bước: `paid_orders`, `customer_revenue`, `qualified_customers` và `ranked_customers`. Khi đọc truy vấn, ta có thể theo dõi sự chuyển đổi từ tập đơn hàng sang doanh thu khách hàng, rồi sang tập khách hàng đủ điều kiện và cuối cùng là bảng xếp hạng.

Trong ví dụ, `ROW_NUMBER()` tạo thứ hạng duy nhất theo thứ tự được nêu. `customer_id` là tiêu chí phụ để kết quả có thứ tự xác định khi nhiều khách hàng có cùng doanh thu. Nếu nghiệp vụ muốn đồng hạng khi doanh thu bằng nhau, có thể cân nhắc `RANK()` hoặc `DENSE_RANK()`; cách chọn hàm xếp hạng làm thay đổi ý nghĩa kết quả.

### 2.1. Tên CTE nên mô tả ý nghĩa dữ liệu

Tên tốt thường trả lời câu hỏi: “Tập dữ liệu này đại diện cho điều gì?”

Tên có ý nghĩa:

- `paid_orders`: đơn hàng đã thanh toán.
- `monthly_revenue`: doanh thu theo tháng.
- `eligible_customers`: khách hàng đáp ứng điều kiện.
- `ranked_products`: sản phẩm đã được xếp hạng.
- `latest_status_per_order`: trạng thái mới nhất của từng đơn.

Tên kém rõ nghĩa:

- `step1`, `temp2`, `data3`.
- `query_a`, `result_b`.
- `filtered`, `joined` nếu không nói rõ dữ liệu được lọc hoặc nối theo ý nghĩa nào.

Tên CTE không chỉ đánh dấu thứ tự. Nó là một phần của tài liệu đặc tả. Nếu tên mô tả nghiệp vụ, người đọc có thể hiểu mục đích của bước mà không phải suy luận từ từng điều kiện SQL.

### 2.2. Đặt tên theo vai trò, không theo chi tiết thực thi

Tên như `orders_after_index_scan` hoặc `rows_from_partition_4` gắn truy vấn với một kế hoạch vật lý hoặc cách lưu trữ cụ thể. Bộ tối ưu có thể đổi kế hoạch mà không đổi ngữ nghĩa. Nên đặt tên theo ý nghĩa dữ liệu, chẳng hạn `recent_paid_orders` hoặc `orders_in_reporting_period`.

### 2.3. Một CTE nên có một ý nghĩa dễ tóm tắt

Nếu một CTE vừa lọc dữ liệu, vừa tính nhiều chỉ số, vừa áp dụng nhiều quy tắc phân loại, vừa xếp hạng, tên gọi sẽ khó phản ánh hết vai trò. Có thể tách thành các CTE nhỏ hơn nếu việc tách giúp làm rõ các giai đoạn của đặc tả.

Ngược lại, không cần tạo một CTE cho mọi phép toán nhỏ. Nếu việc tách khiến truy vấn bị chia thành quá nhiều tên trung gian mà không tăng khả năng hiểu, có thể giữ các biểu thức đơn giản gần nơi sử dụng.

## 3. Nhiều CTE và quan hệ phụ thuộc

Một mệnh đề `WITH` có thể khai báo nhiều CTE, phân tách bằng dấu phẩy. CTE phía sau có thể tham chiếu các CTE đã khai báo trước đó theo quy tắc của dialect.

```sql
WITH
base_orders AS (
    SELECT order_id, customer_id, amount, created_at
    FROM orders
    WHERE created_at >= DATE '2026-01-01'
),
paid_orders AS (
    SELECT order_id, customer_id, amount, created_at
    FROM base_orders
    WHERE amount > 0
),
customer_totals AS (
    SELECT customer_id, SUM(amount) AS total_amount
    FROM paid_orders
    GROUP BY customer_id
)
SELECT customer_id, total_amount
FROM customer_totals
ORDER BY total_amount DESC;
```

Ví dụ trên chỉ minh họa quan hệ phụ thuộc giữa các bước. Nếu muốn lọc đơn đã thanh toán, cần đưa điều kiện `status = 'PAID'` vào `paid_orders`; tên CTE phải phản ánh chính xác điều kiện thực tế. Trong truy vấn này, tên `paid_orders` chưa đúng với nội dung đang lọc chỉ theo số tiền dương, vì vậy nên đổi thành `positive_amount_orders` hoặc bổ sung điều kiện trạng thái.

Phiên bản với tên khớp nội dung:

```sql
WITH
base_orders AS (
    SELECT order_id, customer_id, amount, created_at
    FROM orders
    WHERE created_at >= DATE '2026-01-01'
),
positive_amount_orders AS (
    SELECT order_id, customer_id, amount, created_at
    FROM base_orders
    WHERE amount > 0
),
customer_totals AS (
    SELECT customer_id, SUM(amount) AS total_amount
    FROM positive_amount_orders
    GROUP BY customer_id
)
SELECT customer_id, total_amount
FROM customer_totals
ORDER BY total_amount DESC;
```

Một quy tắc quan trọng: tên phải khớp với ngữ nghĩa thật của truy vấn. Tên gây hiểu nhầm có thể nguy hiểm hơn tên trung tính vì nó khiến người đọc tin vào một điều kiện không tồn tại.

### 3.1. Xác định thứ tự phụ thuộc

Trong CTE không đệ quy thông thường, nên khai báo các bước theo quan hệ phụ thuộc từ dữ liệu nền đến dữ liệu dẫn xuất:

```text
base_data
    |
    v
filtered_data
    |
    v
aggregated_data
    |
    v
final_result
```

Tên và thứ tự khai báo giúp người đọc hiểu luồng đặc tả. Tuy nhiên, đây không phải cam kết rằng engine sẽ vật lý hóa và chạy tuần tự từng CTE theo đúng thứ tự văn bản.

### 3.2. Dùng lại một CTE

Một CTE có thể được tham chiếu nhiều lần trong cùng câu lệnh:

```sql
WITH regional_orders AS (
    SELECT order_id, customer_id, region, amount
    FROM orders
    WHERE status = 'PAID'
)
SELECT ...
FROM regional_orders AS a
JOIN regional_orders AS b
  ON a.region = b.region;
```

Ví dụ này chỉ minh họa khả năng tham chiếu cùng tên nhiều lần; nếu nối một tập với chính nó, cần thêm điều kiện phù hợp để tránh ghép một dòng với chính nó hoặc tạo số dòng ngoài ý muốn. Việc một CTE được tham chiếu nhiều lần có được tính lại, chia sẻ kết quả hay vật lý hóa phụ thuộc engine và kế hoạch tối ưu.

## 4. CTE và truy vấn con: chọn cách tổ chức phù hợp

Truy vấn con (*subquery*) đặt một truy vấn bên trong truy vấn khác. CTE đặt tên cho một biểu thức truy vấn ở phần đầu câu lệnh, rồi cho phép truy vấn chính tham chiếu nó.

Hai cách có thể biểu đạt cùng một phép biến đổi:

```sql
SELECT customer_id, total_amount
FROM (
    SELECT customer_id, SUM(amount) AS total_amount
    FROM orders
    WHERE status = 'PAID'
    GROUP BY customer_id
) AS customer_totals
WHERE total_amount >= 10000000;
```

Viết bằng CTE:

```sql
WITH customer_totals AS (
    SELECT customer_id, SUM(amount) AS total_amount
    FROM orders
    WHERE status = 'PAID'
    GROUP BY customer_id
)
SELECT customer_id, total_amount
FROM customer_totals
WHERE total_amount >= 10000000;
```

CTE thường dễ đọc hơn khi có nhiều giai đoạn hoặc khi một kết quả trung gian cần được tham chiếu nhiều lần. Subquery có thể gọn hơn khi chỉ có một phép lồng đơn giản và không cần tên riêng.

Không có quy tắc rằng CTE luôn nhanh hơn subquery. Nhiều hệ quản trị có thể biến đổi hai hình thức thành kế hoạch tương đương; hiệu năng cần được kiểm tra bằng execution plan và dữ liệu thực tế.

## 5. CTE không mặc nhiên là bảng tạm

Đây là điểm dễ hiểu sai nhất. CTE tạo một tên logic cho biểu thức truy vấn trong phạm vi câu lệnh. Nó không nhất thiết ghi kết quả trung gian ra đĩa hoặc lưu vào một bảng vật lý.

Tùy hệ quản trị và phiên bản, optimizer có thể:

- Inline CTE vào truy vấn sử dụng nó.
- Gộp hoặc đẩy điều kiện qua ranh giới CTE.
- Tính toán hoặc vật lý hóa kết quả trung gian khi có lợi.
- Chia sẻ hoặc tính lại biểu thức khi CTE được tham chiếu nhiều lần.

Các lựa chọn này phụ thuộc engine, cấu trúc truy vấn, số lần tham chiếu, hàm được dùng và các quy tắc tối ưu. Không nên suy ra hành vi vật lý chỉ từ việc truy vấn có từ khóa `WITH`.

### 5.1. Materialization và inline

*Materialization* là việc tạo và lưu kết quả trung gian để các bước khác sử dụng. *Inlining* là đưa biểu thức CTE vào truy vấn tham chiếu để optimizer có thể tối ưu chung.

Materialization có thể hữu ích khi một kết quả đắt tiền được dùng nhiều lần hoặc khi cần tạo ranh giới tính toán cụ thể. Nhưng nó cũng có thể tốn bộ nhớ/ghi đọc và ngăn optimizer đẩy bộ lọc xuống sớm.

Inlining có thể giúp optimizer kết hợp điều kiện, loại bỏ cột không cần thiết và chọn kế hoạch toàn cục. Nhưng nếu biểu thức bị tính lặp lại cho nhiều lần tham chiếu, chi phí có thể tăng.

Không có lựa chọn nào luôn tốt hơn. Cần xem tài liệu hệ quản trị và execution plan.

### 5.2. Cú pháp điều khiển vật lý hóa phụ thuộc dialect

Một số hệ quản trị cung cấp gợi ý hoặc từ khóa như `MATERIALIZED` và `NOT MATERIALIZED`. Ví dụ PostgreSQL hỗ trợ các từ khóa này cho CTE trong những phiên bản phù hợp. Không nên coi chúng là cú pháp SQL phổ quát; hãy kiểm tra dialect và phiên bản cụ thể trước khi sử dụng.

Nếu cần kết quả trung gian tồn tại độc lập giữa nhiều câu lệnh, có vòng đời rõ ràng hoặc có chỉ mục riêng, bảng tạm (*temporary table*) có thể phù hợp hơn CTE. CTE chỉ có phạm vi trong câu lệnh chứa nó.

## 6. Recursive CTE: mô tả quan hệ đệ quy

CTE đệ quy (*recursive CTE*) cho phép một truy vấn tham chiếu lại chính CTE đó. Nó hữu ích cho dữ liệu có cấu trúc phân cấp hoặc quan hệ cần duyệt nhiều bước như cây tổ chức, danh mục cha-con, đồ thị phụ thuộc hoặc quan hệ đường đi.

Một recursive CTE thường có hai phần:

- **Anchor member:** truy vấn cơ sở tạo ra các dòng ban đầu.
- **Recursive member:** truy vấn tham chiếu CTE để sinh thêm các dòng từ kết quả ở vòng trước.

Hai phần thường được nối bằng `UNION ALL` hoặc `UNION`, tùy ngữ nghĩa cần có và hệ quản trị hỗ trợ.

### 6.1. Ví dụ cây tổ chức

Giả sử bảng `employees` có `employee_id`, `employee_name` và `manager_id`. Muốn tìm toàn bộ cấp dưới của một quản lý:

```sql
WITH RECURSIVE subordinates AS (
    -- Anchor: nhân viên báo cáo trực tiếp cho quản lý 42.
    SELECT employee_id, employee_name, manager_id, 1 AS depth
    FROM employees
    WHERE manager_id = 42

    UNION ALL

    -- Recursive member: tìm cấp dưới của các nhân viên vừa tìm được.
    SELECT e.employee_id, e.employee_name, e.manager_id, s.depth + 1
    FROM employees AS e
    JOIN subordinates AS s
      ON e.manager_id = s.employee_id
)
SELECT employee_id, employee_name, manager_id, depth
FROM subordinates
ORDER BY depth, employee_id;
```

Anchor tạo lớp đầu tiên. Recursive member tìm những nhân viên có `manager_id` thuộc lớp đã tìm được, rồi tiếp tục mở rộng xuống các cấp sâu hơn. CTE `subordinates` đặt tên cho tập hợp đang được mở rộng qua từng vòng.

Ví dụ dùng `WITH RECURSIVE` theo cú pháp của PostgreSQL và nhiều hệ quản trị khác. SQL Server dùng cú pháp recursive CTE không có từ khóa `RECURSIVE`; các dialect có khác biệt về giới hạn đệ quy, cú pháp phát hiện chu trình và cách sắp xếp kết quả.

### 6.2. Điều kiện dừng

Đệ quy kết thúc khi recursive member không tạo thêm dòng nào. Với cây hữu hạn và quan hệ cha-con hợp lệ, quá trình mở rộng thường dừng khi đã đến các nút lá.

Nếu dữ liệu có chu trình, recursive CTE có thể tiếp tục sinh dòng mãi, đặc biệt khi dùng `UNION ALL`. Cần có cách xử lý chu trình phù hợp với dialect, chẳng hạn theo dõi đường đi, dùng tính năng `CYCLE` nếu được hỗ trợ, hoặc đặt giới hạn độ sâu có ý nghĩa nghiệp vụ.

Một giới hạn độ sâu có thể giúp bảo vệ truy vấn, nhưng nó làm thay đổi phạm vi kết quả: các nút sâu hơn giới hạn sẽ không được trả về. Hãy xem đây là một điều kiện của đặc tả và công khai giới hạn đó, không coi nó chỉ là tối ưu kỹ thuật.

### 6.3. UNION và UNION ALL trong đệ quy

`UNION` loại các dòng trùng theo toàn bộ danh sách cột của kết quả hợp nhất; `UNION ALL` giữ tất cả lần xuất hiện. Loại trùng có thể giúp ngăn lặp trong một số mô hình đồ thị hữu hạn, nhưng không tự động bảo đảm chống chu trình nếu mỗi vòng tạo ra một dòng khác.

Ví dụ, nếu recursive CTE mang thêm cột `depth`, cùng một nút có thể xuất hiện ở độ sâu khác nhau. Các dòng `(node, depth)` là khác nhau, nên `UNION` vẫn có thể giữ chúng và quá trình có thể tiếp tục. Cần chọn tập cột, điều kiện dừng và chiến lược phát hiện chu trình theo đúng ý nghĩa cần truy vấn.

### 6.4. Recursive CTE không phải lúc nào cũng là lựa chọn tốt nhất

Recursive CTE phù hợp khi quan hệ đệ quy có thể biểu diễn tự nhiên bằng truy vấn quan hệ và kích thước duyệt nằm trong giới hạn vận hành. Với đồ thị lớn, đường đi phức tạp, nhiều truy vấn lặp hoặc yêu cầu thuật toán chuyên biệt, có thể cần cân nhắc mô hình dữ liệu khác, xử lý ngoài database hoặc hệ quản trị đồ thị.

## 7. CTE và phạm vi tên

Tên CTE thường chỉ có hiệu lực trong câu lệnh chứa mệnh đề `WITH`. Sau khi câu lệnh kết thúc, tên đó không còn được tham chiếu như một bảng lâu dài.

```sql
WITH active_users AS (
    SELECT user_id, email
    FROM users
    WHERE enabled = TRUE
)
SELECT *
FROM active_users;

-- Một câu lệnh SQL độc lập sau đó không thể dùng active_users,
-- trừ khi nó tự khai báo lại CTE hoặc tham chiếu một đối tượng khác.
```

CTE không phải view được lưu trong schema, và cũng không phải temporary table có vòng đời qua nhiều câu lệnh. Nếu cần tái sử dụng logic giữa nhiều câu lệnh hoặc nhiều ứng dụng, hãy cân nhắc view, bảng tạm, bảng staging hoặc một lớp truy vấn dùng chung.

### 7.1. Tên cột của CTE

Có thể đặt tên cột ngay sau tên CTE:

```sql
WITH customer_totals (customer_id, total_revenue) AS (
    SELECT customer_id, SUM(amount)
    FROM orders
    GROUP BY customer_id
)
SELECT customer_id, total_revenue
FROM customer_totals;
```

Đặt tên cột tường minh giúp làm rõ hợp đồng đầu ra của bước trung gian, nhất là khi biểu thức tổng hợp hoặc phép tính không tự có tên dễ hiểu. Số lượng và kiểu cột phải phù hợp với danh sách cột khai báo theo quy tắc của dialect.

## 8. Đặt tên CTE như đặt tên các bước của một đặc tả

Một quy ước đặt tên nhất quán làm truy vấn dễ đọc và dễ review hơn.

### 8.1. Tên theo danh từ hoặc cụm danh từ mô tả tập dữ liệu

Ưu tiên tên mô tả loại dữ liệu và trạng thái của nó:

- `source_orders`: dữ liệu đơn hàng nguồn.
- `recent_orders`: đơn hàng trong khoảng thời gian gần đây đã xác định.
- `paid_orders`: đơn hàng đã thanh toán.
- `customer_totals`: tổng hợp theo khách hàng.
- `eligible_customers`: khách hàng đáp ứng điều kiện.
- `ranked_customers`: khách hàng đã được xếp hạng.

Không dùng `recent` nếu không rõ “gần đây” được tính theo mốc nào. Có thể đặt tên cụ thể hơn như `orders_since_month_start` nếu mốc thời gian là một phần quan trọng của đặc tả.

### 8.2. Tên phải phản ánh điều kiện thật

Nếu CTE tên `paid_orders` nhưng chỉ lọc `amount > 0`, tên đó sai về ngữ nghĩa. Tên không thay thế điều kiện SQL. Hãy kiểm tra rằng mỗi danh từ và tính từ trong tên đều được hỗ trợ bởi truy vấn bên trong.

### 8.3. Tránh tên chỉ mô tả thứ tự

`step_1`, `step_2` và `step_3` không giúp người đọc hiểu nội dung. Khi thay đổi thứ tự hoặc thêm bước, các tên số dễ lỗi thời. Tên theo ý nghĩa vẫn đúng khi thứ tự tổ chức truy vấn được điều chỉnh.

### 8.4. Tránh tên quá chung hoặc quá dài

`data`, `result` hoặc `temp` không cho biết vai trò. Ngược lại, tên nhồi toàn bộ điều kiện như `customers_with_paid_orders_after_january_over_one_million` có thể khó đọc. Hãy tìm cụm từ nghiệp vụ ngắn nhất vẫn phân biệt được tập dữ liệu.

### 8.5. Tên cột và alias cũng là một phần của đặc tả

Đặt alias rõ nghĩa cho biểu thức:

```sql
SUM(amount) AS total_revenue
```

thường dễ hiểu hơn:

```sql
SUM(amount) AS value
```

Tên cột rõ nghĩa giúp CTE phía sau tham chiếu dữ liệu mà không phải lặp lại hoặc suy đoán ý nghĩa biểu thức.

## 9. CTE có thể hỗ trợ kiểm thử và review như thế nào?

CTE không tự tạo ranh giới kiểm thử độc lập như một hàm hay bảng vật lý, nhưng tên và cấu trúc bước có thể giúp xác định các thuộc tính cần kiểm tra.

Ví dụ với pipeline doanh thu:

- `paid_orders`: mọi dòng phải có trạng thái `PAID`.
- `customer_revenue`: mỗi khách hàng chỉ có một dòng sau khi nhóm.
- `qualified_customers`: mọi tổng doanh thu phải đạt ngưỡng.
- `ranked_customers`: thứ hạng phải tuân theo tổng doanh thu và quy tắc xử lý đồng hạng.

Có thể kiểm thử truy vấn cuối bằng bộ dữ liệu nhỏ đã biết kết quả, hoặc tạm chạy một truy vấn kiểm tra trên từng CTE trong quá trình phát triển. Khi kiểm tra riêng một CTE, cần giữ nguyên định nghĩa và tham số đầu vào để tránh vô tình kiểm thử một logic khác.

### 9.1. Kiểm tra trường hợp biên

- Không có dòng nguồn.
- Có giá trị `NULL` trong cột lọc hoặc cột tổng hợp.
- Nhiều dòng trùng khóa nhóm.
- Giá trị đúng bằng ngưỡng lọc.
- Nhiều dòng có cùng giá trị xếp hạng.
- Recursive CTE gặp nút không có con, chu trình hoặc dữ liệu thiếu liên kết.
- Kết quả trung gian được tham chiếu nhiều lần.

### 9.2. Tên bước không chứng minh bước đúng

Một CTE tên `eligible_customers` vẫn có thể lọc sai. Cần kiểm tra điều kiện thực tế, không chỉ đọc tên. Tên giúp diễn giải ý định; kiểm thử xác nhận việc triển khai ý định đó.

## 10. Hiệu năng và execution plan

CTE giúp tổ chức truy vấn về mặt logic, nhưng không phải kỹ thuật tối ưu hiệu năng tự động. Một truy vấn dùng nhiều CTE có thể nhanh, chậm hoặc tương đương với truy vấn không dùng CTE tùy engine và dữ liệu.

Khi truy vấn chậm, hãy xem:

- Execution plan có inline hay materialize CTE không?
- Điều kiện lọc có được đẩy xuống nguồn sớm không?
- CTE có được tham chiếu nhiều lần và tính toán lặp lại không?
- Các phép join, group, sort và window function có tạo dữ liệu trung gian lớn không?
- Chỉ mục và thống kê có hỗ trợ điều kiện lọc, nối và sắp xếp không?
- Recursive CTE có mở rộng quá nhiều nút hoặc gặp chu trình không?

Không nên chia CTE chỉ để “ép engine chạy từng bước”, trừ khi dialect có cơ chế cụ thể và execution plan xác nhận tác động đó. Nếu cần lưu kết quả trung gian, chỉ mục riêng hoặc tái sử dụng qua nhiều câu lệnh, hãy đánh giá temporary table hoặc bảng staging.

## 11. CTE, view và temporary table

Các cấu trúc này đều có thể đặt tên cho dữ liệu hoặc logic truy vấn, nhưng phạm vi và vòng đời khác nhau.

| Cấu trúc | Phạm vi | Dữ liệu vật lý | Trường hợp thường dùng |
| --- | --- | --- | --- |
| CTE | Một câu lệnh | Không mặc nhiên lưu vật lý | Chia truy vấn thành các bước có tên; đệ quy. |
| Subquery | Một biểu thức truy vấn | Không mặc nhiên lưu vật lý | Phép lồng đơn giản, dùng một lần. |
| View | Được định nghĩa trong schema và tái sử dụng giữa các câu lệnh | View thường lưu định nghĩa; materialized view lưu kết quả theo cơ chế riêng | Logic truy vấn dùng chung. |
| Temporary table | Theo session, transaction hoặc phạm vi do DB quy định | Có lưu dữ liệu trung gian | Nhiều câu lệnh cần dùng lại kết quả, cần chỉ mục hoặc kiểm soát vòng đời. |

Materialized view là một đối tượng riêng với quy tắc làm mới dữ liệu. Không nên nhầm nó với một CTE chỉ vì cả hai đều có thể đại diện cho kết quả truy vấn.

## 12. Những lưu ý về dialect và khả năng tương thích

CTE được hỗ trợ rộng rãi trong các hệ quản trị hiện đại, nhưng cú pháp và tính năng cụ thể khác nhau:

- Từ khóa `WITH RECURSIVE` có ở PostgreSQL và nhiều hệ quản trị khác; SQL Server dùng cú pháp recursive CTE không có từ `RECURSIVE`.
- Cú pháp kiểm soát materialization khác nhau; `MATERIALIZED`/`NOT MATERIALIZED` không phải phần mở rộng phổ quát.
- Cú pháp phát hiện chu trình, giới hạn đệ quy và quy tắc đệ quy có khác biệt.
- Khả năng dùng CTE trong `INSERT`, `UPDATE`, `DELETE` hoặc nhiều câu lệnh phụ thuộc hệ quản trị.
- Quy tắc tham chiếu CTE khác, đặc biệt với CTE đệ quy hoặc CTE được tham chiếu lặp lại.

Khi viết truy vấn cần chạy trên nhiều hệ quản trị, hãy xác định phiên bản tối thiểu và kiểm thử trên từng dialect. Không nên giả định một câu SQL có `WITH` sẽ chạy giống hệt ở mọi nơi.

## 13. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu chính xác hơn |
| --- | --- |
| CTE là bảng tạm. | CTE là biểu thức truy vấn có tên trong phạm vi một câu lệnh; không mặc nhiên lưu vật lý. |
| Engine chạy CTE tuần tự theo thứ tự viết. | Thứ tự khai báo thể hiện quan hệ logic; optimizer có thể biến đổi kế hoạch. |
| Mỗi CTE luôn được tính đúng một lần. | Inline, materialization, chia sẻ hay tính lại phụ thuộc engine và kế hoạch. |
| CTE luôn nhanh hơn subquery. | Hiệu năng phụ thuộc optimizer, dữ liệu và cách tham chiếu. |
| Tên CTE đủ để bảo đảm ý nghĩa. | Điều kiện SQL mới quyết định tập dữ liệu; tên chỉ giúp diễn giải. |
| `UNION` luôn ngăn recursive CTE lặp vô hạn. | Loại trùng trên toàn bộ dòng; cột thay đổi như depth có thể khiến mỗi vòng vẫn sinh dòng mới. |
| Giới hạn độ sâu chỉ là tối ưu kỹ thuật. | Nó có thể loại kết quả sâu hơn và do đó là một phần của đặc tả. |
| CTE có thể dùng ở câu lệnh sau. | CTE chỉ có phạm vi trong câu lệnh khai báo nó. |

## 14. Quy trình thiết kế một truy vấn nhiều bước bằng CTE

Khi cần chia một truy vấn thành các giai đoạn, hãy làm theo trình tự:

1. **Viết yêu cầu nghiệp vụ thành các bước:** lọc, kết hợp, tổng hợp, kiểm tra điều kiện, xếp hạng hoặc chọn kết quả.
2. **Xác định dữ liệu vào/ra của từng bước:** mỗi bước cần cột nào và tạo ra cột nào?
3. **Đặt tên theo ý nghĩa:** tên phản ánh đúng tập dữ liệu hoặc trạng thái sau phép biến đổi.
4. **Khai báo theo quan hệ phụ thuộc:** bước nền trước, bước dẫn xuất sau.
5. **Kiểm tra logic từng bước:** điều kiện lọc, `NULL`, nhóm, đồng hạng và thứ tự có đúng không?
6. **Xác định có đệ quy không:** nếu có, nêu rõ anchor, bước mở rộng và điều kiện dừng/chống chu trình.
7. **Xem xét giới hạn vật lý:** không giả định materialization; kiểm tra execution plan nếu hiệu năng quan trọng.
8. **Kiểm thử kết quả cuối và các trường hợp biên:** xác nhận tên, điều kiện và đầu ra đều khớp đặc tả.

## Kết luận

CTE cho phép đặt tên cho các kết quả trung gian trong một câu lệnh SQL, nhờ đó một truy vấn nhiều bước có thể được đọc như một đặc tả gồm các giai đoạn có ý nghĩa. Tên tốt giúp người đọc hiểu tập dữ liệu đang đại diện cho điều gì, theo dõi quan hệ phụ thuộc và review từng điều kiện dễ hơn.

CTE vẫn là cấu trúc logic trong phạm vi câu lệnh. Nó không mặc nhiên là bảng tạm, không bảo đảm engine chạy tuần tự theo thứ tự khai báo và không tự làm truy vấn nhanh hơn. Với CTE đệ quy, cần xác định anchor, quy tắc mở rộng và cách kết thúc hoặc phát hiện chu trình. Khi hiểu rõ các giới hạn này, ta có thể dùng CTE để tổ chức đặc tả SQL sáng rõ mà vẫn đánh giá đúng ngữ nghĩa và kế hoạch thực thi.
