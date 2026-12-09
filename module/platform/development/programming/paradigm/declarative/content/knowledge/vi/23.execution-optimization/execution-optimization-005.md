# Đổi thứ tự kết nối hoặc xử lý theo quan hệ phụ thuộc

Trong lập trình khai báo, người viết mô tả dữ liệu cần lấy, điều kiện cần thỏa hoặc trạng thái cần đạt. Engine có quyền chọn cách thực thi để giảm thời gian, bộ nhớ và chi phí I/O, miễn là kết quả vẫn giữ đúng ngữ nghĩa của đặc tả. Một quyết định tối ưu quan trọng là đổi thứ tự kết nối (join) hoặc thứ tự xử lý các điều kiện và bước tính toán.

Đổi thứ tự có thể giảm mạnh lượng dữ liệu trung gian. Ví dụ, nếu một truy vấn cần kết nối bốn bảng, engine thường không phải kết nối theo đúng thứ tự bảng được viết trong FROM. Nó có thể lọc bảng nhỏ trước, kết nối với bảng có tính chọn lọc cao hoặc chọn thuật toán join phù hợp.

Tuy nhiên, không phải mọi thao tác đều có thể hoán đổi. Một bước có thể phụ thuộc kết quả của bước khác; một phép nối có thể làm thay đổi cách xử lý NULL; một hàm có thể có tác dụng phụ hoặc phụ thuộc thứ tự gọi. Vì vậy, tối ưu cần đồng thời hiểu **quan hệ tương đương ngữ nghĩa**, **quan hệ phụ thuộc dữ liệu** và **chi phí thực thi**.

## 1. Hai lý do để đổi thứ tự

Có hai vấn đề cần phân biệt.

**Tối ưu thứ tự các phép toán tương đương:** Engine chọn một thứ tự khác nhưng vẫn bảo toàn kết quả theo ngữ nghĩa của ngôn ngữ. Đây là trường hợp phổ biến trong tối ưu truy vấn quan hệ, đặc biệt với inner join và các predicate thuần.

**Sắp lịch theo quan hệ phụ thuộc:** Một thao tác chỉ có thể chạy sau khi dữ liệu mà nó cần đã sẵn sàng. Engine phải tuân theo các quan hệ trước-sau này. Trong đồ thị phụ thuộc, nếu B cần đầu ra của A thì A phải xảy ra trước B.

Hai việc có thể xuất hiện cùng lúc. Engine tìm một thứ tự hợp lệ trong số các thứ tự được ngữ nghĩa cho phép, rồi chọn thứ tự có chi phí ước tính thấp.

### 1.1. Ví dụ về thứ tự join

Giả sử một báo cáo cần lấy đơn hàng gần đây của khách hàng đang hoạt động, chỉ gồm sản phẩm thuộc nhóm sách:

~~~sql
SELECT c.customer_id, SUM(oi.quantity * oi.unit_price) AS book_total
FROM customers c
JOIN orders o
  ON o.customer_id = c.customer_id
JOIN order_items oi
  ON oi.order_id = o.order_id
JOIN products p
  ON p.product_id = oi.product_id
WHERE c.status = 'ACTIVE'
  AND o.created_at >= DATE '2026-01-01'
  AND p.category = 'BOOKS'
GROUP BY c.customer_id;
~~~

Truy vấn mô tả tập kết quả và các điều kiện. Nó không yêu cầu database phải đọc customers trước, rồi orders, order_items và products theo đúng thứ tự văn bản. Optimizer có thể chọn kế hoạch vật lý khác nếu kế hoạch đó tương đương và rẻ hơn.

### 1.2. Ví dụ về phụ thuộc giữa các bước

Một pipeline xử lý đơn hàng có các bước:

~~~text
Đọc đơn hàng
    |
    v
Tính tổng tiền
    |
    v
Kiểm tra hạn mức
    |
    v
Tạo quyết định giảm giá
    |
    v
Lưu kết quả
~~~

Kiểm tra hạn mức cần tổng tiền, vì vậy không thể chạy trước khi tổng tiền được tính. Nhưng bước đọc thông tin khách hàng có thể chạy song song với bước đọc dòng hàng nếu cả hai độc lập. Quan hệ phụ thuộc cho biết bước nào bắt buộc trước; nó không áp đặt thứ tự cho các bước không liên quan.

## 2. Biểu diễn quan hệ phụ thuộc

Có thể mô hình hóa mỗi thao tác như một node trong đồ thị có hướng. Cạnh A → B nghĩa là B cần đầu ra hoặc điều kiện do A cung cấp.

~~~text
ReadOrder ---------> CalculateTotal ---------> CheckCredit
                         |                         |
                         v                         v
ReadCustomer -------------------------------> BuildDecision
                                                   |
ReadPolicy ---------------------------------------+
                                                   |
                                                   v
                                               Persist
~~~

Trong ví dụ này:

- CalculateTotal cần dữ liệu từ ReadOrder.
- CheckCredit cần tổng tiền và thông tin hạn mức.
- BuildDecision cần kết quả kiểm tra tín dụng, thông tin khách hàng và chính sách.
- Persist cần quyết định đã được tạo.

ReadCustomer và ReadPolicy có thể chạy song song với ReadOrder nếu nguồn dữ liệu, giới hạn tài nguyên và hợp đồng của chúng cho phép.

### 2.1. Topological order

Nếu đồ thị phụ thuộc không có chu trình, có thể dùng topological sort để tìm một thứ tự thực thi hợp lệ. Có thể có nhiều thứ tự hợp lệ vì các node độc lập có thể đổi chỗ.

Ví dụ với các cạnh:

~~~text
A -> C
B -> C
C -> D
~~~

Các thứ tự A, B, C, D và B, A, C, D đều hợp lệ. Cả hai đều giữ A và B trước C, đồng thời giữ C trước D.

Topological sort chỉ bảo đảm tuân thủ phụ thuộc. Nó không tự tìm thứ tự nhanh nhất. Để tối ưu, scheduler còn cần thông tin chi phí, tài nguyên, độ trễ và khả năng chạy song song.

### 2.2. Chu trình phụ thuộc

Nếu có:

~~~text
A -> B
B -> C
C -> A
~~~

không có topological order. Đây có thể là lỗi thiết kế, hoặc là một bài toán lặp cần ngữ nghĩa fixed point riêng. Engine không nên tự bỏ một cạnh để tiếp tục chạy. Nó cần báo chu trình và các thao tác liên quan, trừ khi DSL định nghĩa rõ cách giải chu trình.

### 2.3. Phụ thuộc dữ liệu và phụ thuộc thứ tự

Hai loại phụ thuộc thường gặp:

- **Phụ thuộc dữ liệu:** B cần giá trị do A tạo ra, chẳng hạn phép tính tổng cần danh sách dòng hàng.
- **Phụ thuộc thứ tự hoặc tác dụng phụ:** hai thao tác cùng ghi một tài nguyên, gửi message hoặc thay đổi trạng thái và cần một thứ tự được quy định.

Phụ thuộc dữ liệu có thể biểu diễn qua đầu vào/đầu ra. Phụ thuộc tác dụng phụ cần mô hình hóa tài nguyên bị đọc/ghi, transaction hoặc thứ tự nghiệp vụ. Chỉ nhìn vào kiểu dữ liệu trả về là chưa đủ để phát hiện mọi xung đột.

## 3. Đại số quan hệ và quyền đổi thứ tự join

Database quan hệ cung cấp các phép toán có thể được biến đổi theo những quy tắc đại số. Optimizer sử dụng các quy tắc này để tìm kế hoạch tương đương.

### 3.1. Tính giao hoán của inner join

Với inner join và điều kiện được chuyển đổi tương ứng, thứ tự hai đầu vào có thể hoán đổi:

\[
A \bowtie B \equiv B \bowtie A
\]

Ví dụ:

~~~sql
SELECT c.customer_id, o.order_id
FROM customers c
JOIN orders o
  ON o.customer_id = c.customer_id;
~~~

về quan hệ kết quả tương đương với:

~~~sql
SELECT c.customer_id, o.order_id
FROM orders o
JOIN customers c
  ON c.customer_id = o.customer_id;
~~~

Optimizer có thể chọn đọc orders trước hoặc customers trước. Kết quả logic vẫn chứa các cặp hàng thỏa điều kiện join.

### 3.2. Tính kết hợp của inner join

Inner join cũng có tính kết hợp trong điều kiện phù hợp:

\[
(A \bowtie B) \bowtie C \equiv A \bowtie (B \bowtie C)
\]

Hai biểu thức tạo cùng quan hệ kết quả khi giữ nguyên các điều kiện join tương ứng. Nhưng kích thước dữ liệu trung gian có thể rất khác.

Ví dụ, nếu C có predicate rất chọn lọc, kết nối C với B trước có thể giảm số hàng trước khi nối với A. Một kế hoạch khác có thể tốt hơn nếu A và B có index phù hợp hoặc một bảng rất nhỏ.

### 3.3. Bag semantics và thứ tự hàng

SQL thường dùng bag semantics: kết quả có thể chứa các hàng trùng lặp. Việc đổi thứ tự inner join cần giữ đúng số lần xuất hiện của mỗi tổ hợp hàng, không được tự ý thêm DISTINCT hoặc loại bỏ duplicate.

SQL cũng không bảo đảm thứ tự hàng nếu truy vấn không có ORDER BY. Vì vậy, hai kế hoạch vật lý có thể trả hàng theo thứ tự khác nhau mà vẫn thỏa ngữ nghĩa truy vấn. Nếu ứng dụng cần thứ tự xác định, phải mô tả bằng ORDER BY với khóa sắp xếp đủ để phân biệt các hàng cần phân biệt.

## 4. Vì sao join order ảnh hưởng hiệu năng?

Chi phí thường tăng khi engine tạo và xử lý tập trung gian lớn. Nếu kết nối hai bảng lớn trước khi áp dụng điều kiện chọn lọc, engine có thể phải xử lý hàng triệu hàng dù kết quả cuối chỉ có vài nghìn hàng.

Ví dụ minh họa số liệu:

| Nguồn dữ liệu | Số hàng ban đầu | Số hàng sau lọc |
|---|---:|---:|
| customers | 1.000.000 | 400.000 khách hàng ACTIVE |
| orders | 10.000.000 | 300.000 đơn từ ngày cần báo cáo |
| products | 100.000 | 5.000 sản phẩm thuộc BOOKS |
| order_items | 30.000.000 | Phụ thuộc vào các đơn và sản phẩm đã chọn |

Các con số này chỉ minh họa. Số hàng sau join còn phụ thuộc phân bố khóa, số lượng dòng trung bình, độ trùng lặp và tương quan giữa các cột.

Một kế hoạch có thể:

1. Lọc products theo category để thu tập sản phẩm sách nhỏ hơn.
2. Join tập sản phẩm với order_items.
3. Lọc orders theo ngày và join với dòng hàng phù hợp.
4. Join customers và lọc trạng thái ACTIVE.
5. Group và tính tổng.

Kế hoạch khác có thể bắt đầu từ orders nếu bộ lọc ngày rất chọn lọc hoặc có index tốt. Không có thứ tự cố định tối ưu cho mọi dữ liệu và mọi hệ quản trị.

### 4.1. Cardinality

Cardinality là số hàng mà một bảng, biểu thức hoặc node trong execution plan được ước tính hoặc tạo ra.

Optimizer ước lượng cardinality dựa trên:

- Số hàng và kích thước bảng.
- Statistics về số giá trị phân biệt (NDV).
- Histogram và phân bố giá trị.
- Tỷ lệ NULL.
- Selectivity của predicate.
- Thống kê về index và khóa.
- Ước lượng số hàng khớp khi join.

Cardinality sai có thể khiến optimizer chọn sai join order hoặc thuật toán join. Ví dụ optimizer nghĩ một filter chỉ giữ 80% hàng nhưng thực tế chỉ giữ 1%, dẫn đến kế hoạch không phù hợp.

### 4.2. Selectivity

Selectivity là tỷ lệ hàng còn lại sau một điều kiện lọc. Nếu một bảng có 1.000.000 hàng và predicate giữ 10.000 hàng, selectivity xấp xỉ 1%.

Predicate có selectivity thấp thường có khả năng giảm dữ liệu mạnh. Tuy nhiên, điều kiện có selectivity tốt không nhất thiết luôn phải chạy trước: chi phí đọc nguồn, index, khả năng pushdown và chi phí truyền dữ liệu cũng quan trọng.

### 4.3. Intermediate result

Kết quả trung gian là dữ liệu được tạo ra giữa các phép toán. Engine cần xem xét:

- Số hàng trung gian.
- Độ rộng mỗi hàng.
- Bộ nhớ cần để giữ hoặc hash dữ liệu.
- Chi phí ghi spill ra đĩa khi thiếu bộ nhớ.
- Dữ liệu cần truyền qua mạng trong hệ phân tán.

Giảm số hàng và số cột sớm thường hữu ích, nhưng phép biến đổi phải bảo toàn ngữ nghĩa và không làm mất dữ liệu cần cho bước sau.

## 5. Predicate pushdown và projection pushdown

Một cách giảm dữ liệu trước join là đẩy điều kiện lọc về gần nguồn dữ liệu.

### 5.1. Predicate pushdown

Truy vấn:

~~~sql
SELECT c.customer_id, o.order_id
FROM customers c
JOIN orders o
  ON o.customer_id = c.customer_id
WHERE c.status = 'ACTIVE'
  AND o.created_at >= DATE '2026-01-01';
~~~

Optimizer có thể thực hiện filter trên customers và orders trước khi join:

~~~text
Filter customers.status = ACTIVE
              |
              v
         customers'

Filter orders.created_at >= date
              |
              v
           orders'

customers' JOIN orders'
~~~

Predicate pushdown giảm số hàng đi vào join nếu điều kiện có thể đánh giá tại nguồn. Với database liên kết hoặc hệ thống phân tán, nó còn có thể giảm dữ liệu phải truyền qua mạng.

### 5.2. Projection pushdown

Nếu truy vấn chỉ cần customer_id, order_id và created_at, engine có thể tránh đọc hoặc truyền các cột không cần thiết.

~~~sql
SELECT c.customer_id, o.order_id
FROM customers c
JOIN orders o
  ON o.customer_id = c.customer_id
WHERE o.created_at >= DATE '2026-01-01';
~~~

Projection pushdown giảm độ rộng hàng trung gian. Nó đặc biệt hữu ích khi bảng có nhiều cột lớn như JSON, văn bản dài hoặc dữ liệu nhị phân.

### 5.3. Không phải predicate nào cũng đẩy được

Một predicate có thể không đẩy được nếu:

- Nó phụ thuộc kết quả của phép aggregate.
- Nó tham chiếu nhiều bảng chưa được join.
- Nó chứa hàm không thể thực thi tại nguồn.
- Nguồn dữ liệu không hỗ trợ phép toán đó.
- Việc đẩy predicate làm thay đổi semantics của outer join hoặc phép toán khác.

Optimizer chỉ được đẩy điều kiện khi chứng minh được phép biến đổi tương đương.

## 6. Outer join và các ranh giới không thể đổi tùy ý

Inner join có nhiều quy tắc hoán đổi và kết hợp. Outer join phức tạp hơn vì nó giữ lại hàng không khớp và tạo giá trị NULL cho phía thiếu.

### 6.1. LEFT JOIN không tương đương với INNER JOIN

~~~sql
SELECT c.customer_id, o.order_id
FROM customers c
LEFT JOIN orders o
  ON o.customer_id = c.customer_id;
~~~

Truy vấn giữ khách hàng kể cả khi họ không có đơn hàng. Các cột của orders khi đó là NULL.

Nếu thêm:

~~~sql
WHERE o.status = 'PAID'
~~~

thì các hàng không có đơn hàng bị loại vì điều kiện cho kết quả UNKNOWN. Truy vấn có thể có hành vi giống inner join đối với predicate đó.

### 6.2. Điều kiện trong ON và WHERE khác nhau

Hai truy vấn sau không tương đương:

~~~sql
SELECT c.customer_id, o.order_id
FROM customers c
LEFT JOIN orders o
  ON o.customer_id = c.customer_id
 AND o.status = 'PAID';
~~~

~~~sql
SELECT c.customer_id, o.order_id
FROM customers c
LEFT JOIN orders o
  ON o.customer_id = c.customer_id
WHERE o.status = 'PAID';
~~~

Truy vấn thứ nhất giữ mọi khách hàng và chỉ ghép đơn hàng PAID. Truy vấn thứ hai loại khách hàng không có đơn hàng PAID. Đưa predicate từ ON xuống WHERE làm thay đổi kết quả.

### 6.3. Các cấu trúc khác giới hạn phép đổi thứ tự

Optimizer cần thận trọng với:

- LEFT, RIGHT và FULL OUTER JOIN.
- LATERAL hoặc correlated subquery phụ thuộc hàng từ phía trước.
- Window function có partition hoặc ordering cụ thể.
- LIMIT/OFFSET khi thứ tự đầu vào có ý nghĩa.
- Aggregate và HAVING.
- Set operation như UNION, INTERSECT hoặc EXCEPT khi có quy tắc duplicate riêng.
- Hàm volatile hoặc hàm có tác dụng phụ.

Một số phép biến đổi vẫn có thể hợp lệ trong các trường hợp cụ thể, nhưng không thể áp dụng quy tắc inner join một cách máy móc.

## 7. Chọn thuật toán join sau khi chọn thứ tự

Join order và join algorithm là hai quyết định liên quan nhưng khác nhau.

### 7.1. Nested loop join

Nested loop thường lặp qua một đầu vào và tìm hàng khớp ở đầu vào còn lại. Nó có thể hiệu quả khi:

- Một phía rất nhỏ.
- Phía còn lại có index phù hợp.
- Số lần tra cứu ít.

Nếu cả hai phía lớn và không có index hữu ích, nested loop có thể rất tốn kém.

### 7.2. Hash join

Hash join thường xây hash table từ một phía, rồi dò từng hàng của phía còn lại. Nó phù hợp với nhiều equi-join khi có đủ bộ nhớ.

Kích thước phía build quan trọng. Nếu optimizer chọn một tập lớn để xây hash table, chi phí bộ nhớ tăng và có thể phải spill ra đĩa.

### 7.3. Merge join

Merge join tận dụng hai đầu vào đã được sắp xếp theo khóa join. Nó có thể hiệu quả khi dữ liệu đã có thứ tự hoặc index phù hợp, nhưng chi phí sort có thể lớn nếu phải sắp xếp cả hai phía.

### 7.4. Join order và algorithm được chọn cùng nhau

Một join order có vẻ tốt với hash join có thể không tốt với nested loop. Optimizer thường đánh giá tổ hợp:

- Thứ tự các bảng.
- Thuật toán join.
- Index hoặc access path.
- Filter và projection.
- Thứ tự sort hoặc aggregate.

Kế hoạch tốt nhất là kế hoạch có tổng chi phí ước tính thấp trong giới hạn tài nguyên và ràng buộc ngữ nghĩa.

## 8. Cost model của optimizer

Optimizer thường so sánh nhiều execution plan bằng cost model. Chi phí có thể bao gồm:

- CPU để so sánh, hash, sort và đánh giá biểu thức.
- I/O để đọc index, page và dữ liệu.
- Bộ nhớ cho hash table, sort và intermediate result.
- Chi phí spill ra đĩa.
- Chi phí mạng và shuffle trong hệ phân tán.
- Số lần gọi hàm hoặc truy cập nguồn ngoài.

Cost là ước lượng tương đối theo mô hình và thống kê, không phải cam kết thời gian thực tế.

### 8.1. Statistics cần được cập nhật

Statistics cũ có thể làm optimizer ước lượng sai cardinality. Khi dữ liệu thay đổi lớn, phân bố giá trị đổi hoặc bảng tăng nhanh, kế hoạch cũ có thể trở nên kém hiệu quả.

Tùy hệ quản trị, cần thu thập hoặc cập nhật statistics bằng cơ chế quản trị phù hợp. Không nên chạy lệnh cập nhật statistics tùy tiện trên production nếu chưa hiểu tác động vận hành.

### 8.2. Data skew và tương quan

Giả định các giá trị phân bố đều có thể sai. Ví dụ một category chiếm 70% sản phẩm, còn các category khác rất nhỏ. Một customer có thể có hàng triệu orders trong khi phần lớn khách hàng chỉ có vài đơn.

Nếu optimizer không nắm được skew hoặc tương quan giữa các cột, nó có thể ước lượng sai số hàng sau filter và join. Histogram, extended statistics hoặc thống kê chuyên biệt có thể cải thiện tùy hệ quản trị.

### 8.3. Chi phí ước lượng và chi phí thực tế

EXPLAIN cho biết kế hoạch và các ước lượng. EXPLAIN ANALYZE (hoặc cơ chế tương đương của hệ quản trị) có thể chạy truy vấn và cho biết số hàng, thời gian hoặc số lần thực thi thực tế.

Khi đọc plan, hãy so sánh estimated rows với actual rows tại từng node. Sai lệch lớn thường là manh mối quan trọng hơn việc chỉ nhìn tổng thời gian.

## 9. Đổi thứ tự trong Java Stream

Java Stream cho phép mô tả pipeline xử lý dữ liệu. Một số phép toán có thể được đổi thứ tự nếu chúng thuần, không phụ thuộc thứ tự và bảo toàn encounter order hoặc kết quả được quan sát.

Ví dụ:

~~~java
List<Order> result = orders.stream()
    .filter(Order::isActive)
    .filter(order -> order.total().compareTo(minimum) >= 0)
    .toList();
~~~

Hai filter độc lập có thể đổi vị trí nếu cả hai predicate thuần và chỉ kiểm tra dữ liệu của cùng một order:

~~~java
List<Order> result = orders.stream()
    .filter(order -> order.total().compareTo(minimum) >= 0)
    .filter(Order::isActive)
    .toList();
~~~

Hai pipeline giữ cùng tập phần tử và encounter order. Nhưng thời gian chạy có thể khác nếu một predicate rẻ hơn hoặc loại nhiều phần tử hơn.

### 9.1. Chi phí và selectivity của filter

Giả sử:

- Predicate A kiểm tra trạng thái, tốn 1 đơn vị chi phí và loại 20% phần tử.
- Predicate B kiểm tra một biểu thức phức tạp, tốn 10 đơn vị chi phí và loại 90% phần tử.

Nếu chạy A trước, B được gọi trên 80% phần tử. Nếu chạy B trước, A được gọi trên 10% phần tử. Tổng chi phí dự kiến có thể khác đáng kể.

Với chi phí và selectivity đã biết, có thể ước lượng:

\[
Cost(A \rightarrow B) = C_A + s_A C_B
\]

Trong đó \(C_A\), \(C_B\) là chi phí mỗi lần đánh giá và \(s_A\) là selectivity của A, tức tỷ lệ phần tử còn lại sau khi A chạy. Nếu A loại 20% phần tử thì \(s_A = 0.8\), do đó B chỉ cần chạy trên khoảng 80% đầu vào. Công thức đơn giản này giả định mỗi phần tử được xử lý độc lập, không có overhead khác và các predicate thuần.

Java Stream không hứa hẹn tự động sắp xếp lại các filter của người dùng theo cost model này. Người thiết kế pipeline cần cân nhắc thứ tự, đo đạc và giữ ngữ nghĩa.

### 9.2. Những phép toán phụ thuộc thứ tự

Không nên đổi thứ tự tùy tiện với:

- limit hoặc skip.
- findFirst và các thao tác short-circuit.
- sorted.
- takeWhile hoặc dropWhile.
- distinct khi equality hoặc dữ liệu quan sát có ý nghĩa.
- peek có side effect.
- forEach và forEachOrdered.

Ví dụ filter rồi limit có thể khác limit rồi filter:

~~~java
List<Integer> a = values.stream()
    .filter(x -> x % 2 == 0)
    .limit(5)
    .toList();

List<Integer> b = values.stream()
    .limit(5)
    .filter(x -> x % 2 == 0)
    .toList();
~~~

Pipeline đầu lấy tối đa năm số chẵn đầu tiên. Pipeline sau chỉ xem năm phần tử đầu rồi lọc số chẵn trong số đó. Kết quả có thể khác.

### 9.3. Predicate có tác dụng phụ

Nếu predicate tăng bộ đếm, ghi log, cập nhật database hoặc phụ thuộc thời điểm gọi, đổi thứ tự hoặc chạy song song có thể làm thay đổi hành vi quan sát được.

Stream pipeline nên dùng các hàm không can thiệp trạng thái bên ngoài. Nếu cần side effect, đưa nó vào bước riêng có hợp đồng và kiểm soát đồng bộ rõ ràng.

## 10. Đổi thứ tự và xử lý song song

Khi các thao tác độc lập, engine có thể thực thi song song thay vì chỉ đổi thứ tự tuần tự.

### 10.1. Điều kiện để chạy song song an toàn

Các nhánh có thể chạy đồng thời nếu:

- Không có phụ thuộc dữ liệu chưa được đáp ứng.
- Không ghi đè cùng trạng thái có thể quan sát.
- Các thao tác thuần hoặc có cơ chế đồng bộ rõ.
- Kết quả hợp nhất có tính chất phù hợp.
- Tài nguyên nguồn cho phép mức đồng thời đó.

Ví dụ đọc customer và đọc policy có thể song song; tính tổng đơn hàng và kiểm tra hạn mức vẫn cần thứ tự nếu kiểm tra hạn mức dùng tổng tiền.

### 10.2. Reduction cần tính kết hợp

Một phép reduce song song thường cần hàm kết hợp có tính kết hợp để cách chia nhóm dữ liệu không làm đổi kết quả:

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

Phép cộng số nguyên không tràn có tính kết hợp. Phép cộng floating-point có thể cho sai khác nhỏ do làm tròn khi thứ tự cộng thay đổi. Một phép trừ hoặc nối chuỗi có thể không phù hợp với cách gộp tùy ý.

Nếu kết quả cần chính xác theo một quy tắc số học cụ thể, phải chọn kiểu dữ liệu và phép reduce phù hợp thay vì mặc định rằng mọi phép kết hợp đều an toàn.

### 10.3. Encounter order

Parallel stream có thể xử lý phần tử theo nhiều thứ tự nội bộ. Nếu kết quả cần giữ thứ tự gặp ban đầu, phải dùng operation hoặc collector bảo đảm điều đó. Nếu không cần thứ tự, có thể cân nhắc bỏ ràng buộc encounter order để tăng cơ hội tối ưu.

Không được giả định side effect trong lambda sẽ xảy ra theo thứ tự phần tử đầu vào.

## 11. Join trong hệ phân tán

Với dữ liệu phân tán, join order còn ảnh hưởng lượng dữ liệu phải truyền qua mạng.

### 11.1. Broadcast join

Nếu một bảng dimension nhỏ, engine có thể broadcast bảng đó đến các worker xử lý bảng lớn. Mỗi worker thực hiện join cục bộ mà không cần shuffle toàn bộ bảng lớn.

### 11.2. Shuffle join

Nếu cả hai phía lớn, engine có thể phân vùng hai bảng theo join key rồi gửi các partition tương ứng đến cùng worker. Chi phí mạng và phân bố khóa trở nên quan trọng.

### 11.3. Skew trong join

Nếu một vài key xuất hiện rất nhiều, partition chứa key đó có thể lớn hơn hẳn các partition khác. Một worker bị quá tải trong khi worker khác rảnh.

Engine có thể dùng skew handling, salting hoặc chiến lược phân vùng khác tùy nền tảng. Việc chọn join order tốt không tự giải quyết mọi vấn đề skew.

## 12. Khi nào optimizer không thể tự do đổi thứ tự?

Một optimizer cần bảo toàn mọi kết quả quan sát được mà ngôn ngữ cam kết. Các yếu tố sau có thể hạn chế phép biến đổi:

| Yếu tố | Vì sao giới hạn đổi thứ tự? |
|---|---|
| Outer join | Giữ hàng không khớp và tạo NULL |
| Correlated subquery hoặc LATERAL | Phụ thuộc hàng của đầu vào bên ngoài |
| LIMIT/OFFSET | Tập phần tử được giữ phụ thuộc thứ tự |
| Window function | Phụ thuộc partition và ordering |
| Aggregate | Có thể thay đổi nhóm hoặc ngữ nghĩa khi đẩy điều kiện sai vị trí |
| Hàm volatile | Cùng biểu thức có thể cho kết quả khác ở mỗi lần gọi |
| Hàm có side effect | Số lần và thứ tự gọi có thể quan sát được |
| Exception hoặc lỗi chuyển đổi | Đổi thứ tự có thể làm lỗi xảy ra hoặc biến mất ở đầu vào khác |
| Ràng buộc tài nguyên | Kế hoạch song song hoặc trung gian có thể vượt giới hạn bộ nhớ |

Một số database có thể biến đổi những cấu trúc này khi có điều kiện chứng minh cụ thể. Quy tắc an toàn là phải dựa vào semantics của hệ quản trị và kế hoạch thực tế, không suy luận chỉ từ hình thức truy vấn.

## 13. Quy trình phân tích một quyết định đổi thứ tự

Trước khi đổi thứ tự thao tác, có thể đi qua các câu hỏi:

1. **Đầu ra có giống nhau không?** Xác định semantics cần bảo toàn, bao gồm duplicate, NULL và thứ tự quan sát.
2. **Có phụ thuộc dữ liệu không?** Xác định thao tác nào cần kết quả của thao tác nào.
3. **Có side effect không?** Kiểm tra ghi dữ liệu, gọi mạng, log, counter hoặc hàm volatile.
4. **Có thao tác nhạy với thứ tự không?** Xem LIMIT, sort, short-circuit, window hoặc reduction.
5. **Chi phí mỗi bước là bao nhiêu?** Ước lượng cardinality, selectivity, CPU, I/O, bộ nhớ và mạng.
6. **Có đủ statistics không?** Kiểm tra số liệu có phản ánh dữ liệu hiện tại và skew.
7. **Có thể chạy song song không?** Kiểm tra dependency, thread safety và giới hạn tài nguyên.
8. **Đo bằng cách nào?** So sánh execution plan và actual runtime trên dữ liệu đại diện.

## 14. Đọc và kiểm chứng execution plan

Với SQL, EXPLAIN cho biết cách optimizer dự định thực thi. Tên và định dạng plan tùy hệ quản trị, nhưng thường cần xem:

- Thứ tự scan và join.
- Join algorithm được chọn.
- Estimated rows tại mỗi node.
- Filter được áp dụng ở đâu.
- Index hoặc access path.
- Sort, aggregate và materialization.
- Chi phí bộ nhớ hoặc network nếu có.

Khi có thể, dùng EXPLAIN ANALYZE hoặc công cụ tương đương trên môi trường kiểm thử để xem actual rows và thời gian. Lệnh này có thể thực sự chạy truy vấn, do đó cần thận trọng với truy vấn ghi dữ liệu hoặc truy vấn nặng.

### 14.1. So sánh estimate với actual

Nếu một node ước tính 100 hàng nhưng thực tế trả 1.000.000 hàng, các quyết định phía sau có thể dựa trên giả định sai. Hãy truy ngược node đầu tiên có sai lệch lớn để tìm statistics hoặc predicate gây vấn đề.

### 14.2. Đo trên dữ liệu đại diện

Một kế hoạch nhanh trên bộ dữ liệu nhỏ có thể kém trên production. Kiểm thử cần phản ánh:

- Kích thước bảng.
- Tỷ lệ dữ liệu phổ biến và hiếm.
- Skew.
- Số lượng kết nối đồng thời.
- Cache nóng/lạnh.
- Giới hạn bộ nhớ và I/O.

Không nên tối ưu chỉ theo một lần chạy hoặc một bộ tham số.

## 15. Kiểm thử tính tương đương và hiệu năng

Tối ưu cần hai nhóm kiểm thử độc lập.

### 15.1. Kiểm thử đúng đắn

- So sánh kết quả của truy vấn gốc và truy vấn đã viết lại.
- Kiểm tra duplicate, NULL và hàng không khớp.
- Dùng dữ liệu biên: bảng rỗng, khóa trùng, giá trị null, skew.
- Kiểm tra thứ tự khi hợp đồng có ORDER BY hoặc encounter order.
- Kiểm tra số lần gọi và side effect nếu API cho phép chúng.

Với phép biến đổi do optimizer tự thực hiện, có thể dùng differential testing trên nhiều bộ dữ liệu sinh tự động để phát hiện trường hợp kết quả khác nhau.

### 15.2. Kiểm thử hiệu năng

- Đo thời gian thực thi nhiều lần và quan sát độ biến thiên.
- Đo actual rows, buffer reads, CPU, memory và network.
- Theo dõi spill, sort và lượng dữ liệu trung gian.
- Kiểm tra cả trường hợp tham số chọn lọc cao và thấp.
- Đảm bảo kế hoạch không suy giảm nghiêm trọng khi dữ liệu tăng.

Không nên đánh đổi tính đúng đắn để đạt một execution time thấp hơn.

## 16. Những lỗi thường gặp

**Cho rằng thứ tự bảng trong FROM luôn là thứ tự thực thi.** Optimizer thường có quyền chọn một join order khác.

**Chọn join order chỉ dựa trên bảng nhỏ nhất.** Cardinality sau filter, index, selectivity, độ rộng hàng và chi phí thuật toán đều ảnh hưởng.

**Đẩy predicate qua LEFT JOIN mà không xét NULL.** Điều kiện trong ON và WHERE có thể tạo kết quả khác nhau.

**Đổi thứ tự filter có side effect.** Số lần gọi hoặc thứ tự quan sát được có thể thay đổi.

**Đổi limit và filter.** Tập phần tử được giữ có thể khác.

**Chạy song song dù có ghi chung trạng thái.** Có thể phát sinh race condition hoặc kết quả không xác định.

**Tin tuyệt đối vào estimated rows.** Statistics cũ, skew và tương quan có thể làm estimate sai.

**Chỉ đo trên dữ liệu nhỏ.** Kế hoạch tốt ở quy mô nhỏ có thể tạo intermediate result rất lớn khi dữ liệu tăng.

**Nhầm topological order với thứ tự tối ưu.** Topological sort chỉ tìm thứ tự hợp lệ; cost model mới giúp chọn thứ tự có chi phí thấp.

## 17. Quy trình thiết kế và tối ưu

1. Viết đặc tả kết quả và xác định mọi semantics quan sát được.
2. Xác định các phép join, filter, projection và phép tính.
3. Xây đồ thị phụ thuộc dữ liệu và tác dụng phụ.
4. Xác định các phép biến đổi tương đương được phép.
5. Thu thập statistics và ước lượng cardinality/selectivity.
6. Tạo các kế hoạch ứng viên tuân thủ ràng buộc.
7. Ước lượng CPU, I/O, memory, network và intermediate result.
8. Chọn kế hoạch có cost phù hợp với tài nguyên và mục tiêu.
9. Kiểm chứng semantics bằng test dữ liệu biên.
10. Đo actual plan trên dữ liệu đại diện.
11. Theo dõi sai lệch giữa estimate và actual.
12. Cập nhật statistics hoặc điều chỉnh mô hình khi cần.

## 18. Nhìn theo lập trình khai báo

Đặc tả khai báo cho engine quyền lựa chọn cách thực thi, nhưng quyền đó có giới hạn bởi ngữ nghĩa và quan hệ phụ thuộc. Inner join và predicate thuần thường có nhiều cơ hội hoán đổi; outer join, giới hạn thứ tự, hàm volatile và side effect đặt ra các ranh giới khác.

Optimizer kết hợp các quy tắc tương đương với cost model để chọn execution plan. Scheduler sử dụng đồ thị phụ thuộc để bảo đảm dữ liệu sẵn sàng trước khi một bước chạy, đồng thời có thể chạy song song các nhánh độc lập. Hai cơ chế này cùng giúp engine tối ưu mà vẫn giữ đúng hợp đồng của chương trình.

Người thiết kế cần mô tả rõ phụ thuộc, giữ các phép tính có thể tối ưu ở dạng thuần, cập nhật statistics và kiểm chứng bằng execution plan cùng kết quả thực tế. Khi đó, việc đổi thứ tự trở thành quyết định có cơ sở về ngữ nghĩa, dữ liệu và chi phí.

## 19. Kết luận

Đổi thứ tự join hoặc xử lý có thể giảm dữ liệu trung gian và chi phí thực thi, nhưng chỉ hợp lệ khi bảo toàn kết quả và tuân thủ các quan hệ phụ thuộc. Inner join và predicate thuần thường cho phép nhiều phép biến đổi; outer join, LIMIT, window function, hàm volatile và tác dụng phụ có thể giới hạn quyền tối ưu.

Đồ thị phụ thuộc xác định những bước bắt buộc trước-sau; topological order tìm thứ tự hợp lệ. Cost model dựa trên cardinality, selectivity, CPU, I/O, bộ nhớ và mạng giúp chọn kế hoạch tốt trong các thứ tự hợp lệ đó. Cần kiểm chứng bằng test tương đương, execution plan và số liệu thực tế thay vì chỉ dựa vào thứ tự văn bản hoặc ước lượng của optimizer.
