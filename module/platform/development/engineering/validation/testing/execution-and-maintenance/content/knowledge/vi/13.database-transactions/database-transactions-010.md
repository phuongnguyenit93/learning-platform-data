# Tránh test phụ thuộc vào thứ tự bản ghi không được bảo đảm

Một truy vấn cơ sở dữ liệu có thể trả về cùng một tập bản ghi nhưng theo thứ tự khác nhau giữa hai lần chạy. Điều này không nhất thiết là lỗi của database. Nếu câu lệnh SELECT không có ORDER BY ở cấp truy vấn ngoài cùng, SQL không cam kết thứ tự các hàng. Database có thể chọn index scan, sequential scan, parallel plan hoặc kế hoạch thực thi khác tùy dữ liệu, thống kê, phiên bản và tải hệ thống.

Test dựa vào thứ tự ngầm định thường chạy ổn trong môi trường phát triển rồi thất bại ở CI, sau khi thêm index, đổi dữ liệu hoặc nâng cấp database. Ví dụ, test mong bản ghi mới nhất luôn đứng đầu chỉ vì nó được insert cuối cùng. Khi optimizer đổi kế hoạch, kết quả có thể đảo thứ tự dù dữ liệu hoàn toàn đúng.

Muốn test ổn định, trước hết phải xác định thứ tự có phải một phần của hợp đồng hay không. Nếu nghiệp vụ yêu cầu thứ tự, truy vấn cần ORDER BY đủ xác định. Nếu thứ tự không quan trọng, assertion nên so sánh nội dung mà không phụ thuộc vị trí phần tử, đồng thời vẫn giữ khả năng phát hiện bản ghi thiếu hoặc trùng.

## Kết quả học tập

Sau bài học, người học có thể:

- Giải thích vì sao database không bảo đảm thứ tự hàng nếu thiếu ORDER BY.
- Nhận diện thứ tự không ổn định do index, execution plan, join, GROUP BY, DISTINCT và phân trang.
- Viết ORDER BY với tie-breaker duy nhất khi cần thứ tự xác định.
- Thiết kế pagination ổn định bằng thứ tự đầy đủ và hiểu giới hạn của OFFSET.
- Phân biệt yêu cầu thứ tự nghiệp vụ với thứ tự chỉ phục vụ hiển thị.
- Chọn assertion phù hợp: list, set, multiset hoặc so sánh sau khi sắp xếp.
- Kiểm thử truy vấn và API mà không vô tình phụ thuộc vào thứ tự không được cam kết.
- Điều tra flaky test do thứ tự dữ liệu thay đổi giữa các lần chạy.

## 1. Vì sao thứ tự hàng không được bảo đảm?

Trong mô hình quan hệ, dữ liệu được mô tả bằng quan hệ chứ không theo thứ tự. Kết quả truy vấn SQL thường có semantics multiset (bag), nghĩa là có thể chứa các hàng trùng; dù là tập hay multiset thì bản thân kết quả cũng không có thứ tự tự nhiên. Chỉ khi truy vấn chỉ định thứ tự bằng ORDER BY ở cấp kết quả cuối cùng, ứng dụng mới có thể dựa vào thứ tự được yêu cầu.

Ví dụ:

~~~sql
SELECT order_id, created_at, status
FROM orders
WHERE customer_id = 42;
~~~

Truy vấn trên không quy định bản ghi nào phải xuất hiện trước. Một lần chạy có thể trả về O-10, O-12, O-11; lần khác có thể trả về O-11, O-10, O-12. Cả hai kết quả đều hợp lệ nếu cùng chứa đúng các hàng thỏa điều kiện.

Database được tự do chọn cách đọc dữ liệu hiệu quả. Thứ tự quan sát được có thể thay đổi khi:

- Optimizer chọn index khác hoặc chuyển giữa index scan và sequential scan.
- Thống kê dữ liệu thay đổi khiến execution plan được lập lại.
- Có thêm hoặc xóa index.
- Dữ liệu được insert, update, delete hoặc vacuum/reorganize.
- Truy vấn chạy song song và các worker trả hàng theo thời điểm khác nhau.
- Database được nâng cấp hoặc cấu hình tài nguyên thay đổi.
- Join hoặc truy vấn con tạo ra một kế hoạch khác.

Thứ tự hiện tại trong một môi trường không phải cam kết của database. Không nên dựa vào thứ tự quan sát được khi chưa có ORDER BY rõ ràng.

### 1.1. Primary key không tự tạo thứ tự kết quả

Primary key bảo đảm tính duy nhất và không null theo constraint của bảng. Nó không buộc SELECT trả hàng theo thứ tự tăng dần của khóa chính.

Ngay cả khi giá trị ID được cấp tăng dần, database vẫn có thể trả về ID 105 trước ID 102. Thứ tự cấp ID cũng không nhất thiết phản ánh thời điểm commit, thứ tự nghiệp vụ hoặc thứ tự cập nhật.

Nếu muốn theo ID tăng dần, phải viết rõ:

~~~sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = 42
ORDER BY order_id ASC;
~~~

### 1.2. Thứ tự vật lý không phải hợp đồng

Không nên giả định hàng được lưu cạnh nhau trên đĩa sẽ được trả về cạnh nhau trong kết quả. Database có thể tổ chức lại trang dữ liệu, đọc qua index hoặc kết hợp nhiều nguồn. Thứ tự vật lý có thể thay đổi mà không cần thay đổi dữ liệu logic.

Các khái niệm như thứ tự insert, thứ tự ID, thứ tự trong file dump hoặc thứ tự xuất hiện trong một lần chạy thử không thay thế ORDER BY.

## 2. ORDER BY là nơi xác định thứ tự kết quả

ORDER BY chỉ định biểu thức dùng để sắp xếp hàng trong kết quả truy vấn. Có thể sắp xếp tăng dần ASC hoặc giảm dần DESC.

~~~sql
SELECT order_id, created_at, status
FROM orders
WHERE customer_id = 42
ORDER BY created_at DESC;
~~~

Truy vấn này yêu cầu đơn hàng có created_at lớn hơn xuất hiện trước. Tuy nhiên, nếu nhiều hàng có cùng timestamp, thứ tự giữa những hàng đó vẫn chưa được xác định.

### 2.1. Thứ tự cần có tie-breaker

ORDER BY không tự động tạo thứ tự toàn phần nếu các biểu thức sắp xếp có thể bằng nhau. Để kết quả xác định, cần thêm một tiêu chí phân xử (tie-breaker) duy nhất, thường là primary key.

~~~sql
SELECT order_id, created_at, status
FROM orders
WHERE customer_id = 42
ORDER BY created_at DESC, order_id DESC;
~~~

created_at xác định thứ tự nghiệp vụ chính; order_id phân xử khi nhiều đơn có cùng thời điểm. Nếu order_id là duy nhất, mỗi hàng có vị trí xác định trong thứ tự kết quả.

Một thứ tự đầy đủ cần đáp ứng:

- Các biểu thức sắp xếp phản ánh quy tắc nghiệp vụ.
- Các trường hợp bằng nhau được phân xử bằng tiêu chí bổ sung.
- Tiêu chí cuối cùng tạo thứ tự duy nhất trên tập kết quả.
- Quy tắc null và collation được xác định nếu chúng ảnh hưởng đến kết quả.

Không phải lúc nào cũng cần sắp xếp theo primary key. Hãy chọn tie-breaker duy nhất phù hợp với khóa duy nhất của hàng hoặc tổ hợp khóa duy nhất trong kết quả.

### 2.2. Nhiều biểu thức ORDER BY

Các biểu thức được áp dụng theo thứ tự từ trái sang phải. Database so sánh biểu thức đầu tiên; chỉ khi hai hàng bằng nhau ở biểu thức đó mới xét biểu thức tiếp theo.

~~~sql
SELECT ticket_id, priority, created_at
FROM support_tickets
ORDER BY priority DESC, created_at ASC, ticket_id ASC;
~~~

Ví dụ này xếp ưu tiên cao trước, trong cùng mức ưu tiên thì ticket cũ trước, cuối cùng dùng ticket_id để phân xử. Nếu ticket_id duy nhất, thứ tự được xác định đầy đủ.

### 2.3. ORDER BY trong truy vấn ngoài cùng

ORDER BY trong truy vấn con, CTE hoặc view không mặc nhiên bảo đảm thứ tự của kết quả truy vấn ngoài cùng. Nếu truy vấn ngoài cùng không có ORDER BY, caller vẫn không nên dựa vào thứ tự trả về.

~~~sql
WITH recent_orders AS (
    SELECT order_id, created_at
    FROM orders
    WHERE customer_id = 42
    ORDER BY created_at DESC
)
SELECT order_id, created_at
FROM recent_orders;
~~~

Để cam kết thứ tự kết quả cuối, viết ORDER BY ở truy vấn ngoài cùng:

~~~sql
WITH recent_orders AS (
    SELECT order_id, created_at
    FROM orders
    WHERE customer_id = 42
)
SELECT order_id, created_at
FROM recent_orders
ORDER BY created_at DESC, order_id DESC;
~~~

### 2.4. ORDER BY trong window function

ORDER BY trong mệnh đề OVER của window function xác định thứ tự dùng để tính cửa sổ, chẳng hạn ROW_NUMBER, RANK hoặc LAG. Nó không tự sắp xếp thứ tự hàng được trả về cuối cùng.

~~~sql
SELECT
    order_id,
    customer_id,
    ROW_NUMBER() OVER (
        PARTITION BY customer_id
        ORDER BY created_at DESC, order_id DESC
    ) AS position
FROM orders;
~~~

Nếu ứng dụng cần nhận kết quả theo customer rồi theo vị trí, truy vấn vẫn cần ORDER BY ngoài cùng:

~~~sql
SELECT
    order_id,
    customer_id,
    ROW_NUMBER() OVER (
        PARTITION BY customer_id
        ORDER BY created_at DESC, order_id DESC
    ) AS position
FROM orders
ORDER BY customer_id ASC, position ASC;
~~~

## 3. Những câu lệnh không tự bảo đảm thứ tự

Một số cấu trúc SQL dễ khiến người viết test nghĩ rằng dữ liệu đã được sắp xếp.

| Cấu trúc | Điều được bảo đảm | Điều không được bảo đảm |
|---|---|---|
| WHERE | Chọn các hàng thỏa điều kiện | Thứ tự hàng |
| GROUP BY | Gom hàng theo nhóm | Thứ tự các nhóm |
| DISTINCT | Loại hàng trùng theo biểu thức chọn | Thứ tự hàng còn lại |
| JOIN | Kết hợp hàng theo điều kiện join | Thứ tự hàng từ bảng trái/phải |
| UNION | Kết hợp và loại trùng theo semantics của UNION | Thứ tự kết quả |
| UNION ALL | Nối các kết quả và giữ trùng | Thứ tự cuối được bảo đảm nếu không có ORDER BY ngoài cùng |
| LIMIT / FETCH FIRST | Giới hạn số hàng được trả về | Hàng nào được chọn nếu không có thứ tự xác định |
| Window ORDER BY | Xác định thứ tự tính trong cửa sổ | Thứ tự kết quả cuối |

### 3.1. GROUP BY không phải cách sắp xếp

~~~sql
SELECT status, COUNT(*) AS total
FROM orders
GROUP BY status;
~~~

Kết quả có thể liệt kê pending trước paid hoặc paid trước pending. Nếu báo cáo yêu cầu status theo thứ tự chữ cái:

~~~sql
SELECT status, COUNT(*) AS total
FROM orders
GROUP BY status
ORDER BY status ASC;
~~~

Nếu thứ tự là thứ tự nghiệp vụ riêng, hãy định nghĩa rõ bằng CASE hoặc bảng thứ tự thay vì dựa vào thứ tự chữ.

### 3.2. JOIN có thể tạo ra nhiều hàng

~~~sql
SELECT o.order_id, i.item_id
FROM orders o
JOIN order_items i ON i.order_id = o.order_id
WHERE o.customer_id = 42;
~~~

Truy vấn trên có thể trả về nhiều item cho mỗi order. Không có thứ tự mặc định giữa order hoặc item. Nếu cần nhóm theo đơn hàng và thứ tự item:

~~~sql
SELECT o.order_id, i.item_id, i.position
FROM orders o
JOIN order_items i ON i.order_id = o.order_id
WHERE o.customer_id = 42
ORDER BY o.order_id ASC, i.position ASC, i.item_id ASC;
~~~

Nếu position có thể trùng, item_id là tie-breaker. Nếu test chỉ kiểm tra quan hệ order-item, có thể so sánh các cặp khóa mà không cần ép một thứ tự hiển thị.

### 3.3. LIMIT không tự chọn bản ghi mới nhất

~~~sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = 42
LIMIT 10;
~~~

Truy vấn này lấy tối đa 10 hàng nhưng không xác định đó là 10 đơn mới nhất, cũ nhất hay bất kỳ nhóm cụ thể nào. Muốn lấy 10 đơn mới nhất:

~~~sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = 42
ORDER BY created_at DESC, order_id DESC
LIMIT 10;
~~~

Không có ORDER BY, tập hàng được LIMIT chọn có thể đổi khi execution plan hoặc dữ liệu thay đổi.

## 4. NULL, collation và biểu thức sắp xếp

Ngay cả khi đã có ORDER BY, một số chi tiết vẫn có thể làm kết quả khác nhau giữa hệ quản trị hoặc cấu hình.

### 4.1. Giá trị NULL

Vị trí của NULL trong thứ tự có thể phụ thuộc hệ quản trị và cú pháp. Một số hệ quản trị hỗ trợ NULLS FIRST hoặc NULLS LAST:

~~~sql
SELECT task_id, due_at
FROM tasks
ORDER BY due_at ASC NULLS LAST, task_id ASC;
~~~

Nếu cần tính tương thích giữa các hệ quản trị, có thể biểu diễn quy tắc null bằng CASE:

~~~sql
SELECT task_id, due_at
FROM tasks
ORDER BY
    CASE WHEN due_at IS NULL THEN 1 ELSE 0 END ASC,
    due_at ASC,
    task_id ASC;
~~~

Trong ví dụ, giá trị không null được xếp trước; giá trị null ở cuối. task_id phân xử các hàng còn lại. Cần chọn quy tắc null theo hợp đồng thực tế của ứng dụng.

### 4.2. Collation và so sánh chuỗi

Thứ tự chuỗi phụ thuộc collation, locale, quy tắc phân biệt hoa/thường và dấu. Ví dụ, các giá trị tiếng Việt có dấu hoặc các chuỗi khác chữ hoa/chữ thường có thể được sắp xếp khác nhau theo collation.

Nếu test xác minh thứ tự tên hiển thị, cần dùng cùng collation với môi trường sản phẩm hoặc chỉ rõ collation trong truy vấn nếu database hỗ trợ. Không nên mong mọi hệ quản trị sắp xếp chuỗi giống hệt nhau khi cấu hình collation khác nhau.

### 4.3. Thời gian và múi giờ

Nếu sắp xếp theo timestamp, cần hiểu cột lưu thời điểm tuyệt đối hay thời gian địa phương không có múi giờ. Chuẩn hóa giá trị thời gian và dùng tie-breaker duy nhất khi nhiều hàng có cùng timestamp.

Không dùng thời gian tạo bản ghi làm tiêu chí duy nhất nếu độ phân giải timestamp không đủ phân biệt các hàng được tạo gần như đồng thời.

## 5. Tránh phụ thuộc vào thứ tự insert hoặc ID

Một test dễ mắc lỗi là tạo nhiều bản ghi rồi mong database trả lại theo thứ tự tạo:

~~~java
repository.save(orderA);
repository.save(orderB);
repository.save(orderC);

List<Order> actual = repository.findAll();

assertEquals(
    List.of(orderA, orderB, orderC),
    actual
);
~~~

Nếu phương thức findAll không quy định sort, assertion trên đang kiểm tra một thứ tự mà repository hoặc database không cam kết. Test có thể thất bại dù đủ cả ba đơn hàng.

Có hai cách sửa tùy hợp đồng.

Nếu thứ tự không quan trọng, so sánh nội dung không phụ thuộc vị trí:

~~~java
assertThat(actual)
    .extracting(Order::getId)
    .containsExactlyInAnyOrder(
        orderA.getId(),
        orderB.getId(),
        orderC.getId()
    );
~~~

Nếu nghiệp vụ yêu cầu thứ tự, định nghĩa sort trong truy vấn và kiểm tra chính thứ tự đó:

~~~java
List<Order> actual =
    repository.findAllByCustomerIdOrderByCreatedAtDescIdDesc(customerId);

assertEquals(
    List.of(orderC.getId(), orderB.getId(), orderA.getId()),
    actual.stream().map(Order::getId).toList()
);
~~~

Ví dụ thứ hai giả định createdAt và ID được chuẩn bị để tạo đúng thứ tự mong đợi. Trong test thực tế, nên đặt timestamp cố định thay vì dựa vào thời gian hệ thống hoặc tốc độ thực thi.

### 5.1. ID tăng dần không đồng nghĩa thứ tự nghiệp vụ

ID thường phục vụ định danh. ID được cấp trước có thể commit sau; transaction có thể rollback và để lại khoảng trống; nhiều node có thể sinh ID theo cách khác nhau. Vì vậy, không nên dùng ID làm đại diện cho thời điểm tạo nghiệp vụ trừ khi hệ thống định nghĩa rõ điều đó.

Nếu yêu cầu là mới nhất trước, hãy dùng timestamp hoặc trường nghiệp vụ thích hợp cùng một tie-breaker duy nhất. Nếu yêu cầu là thứ tự ưu tiên, hãy sắp xếp theo priority hoặc rank được lưu rõ ràng.

## 6. Chọn assertion theo đúng hợp đồng

Không phải test nào cũng cần so sánh List theo đúng thứ tự. Hãy chọn cấu trúc assertion phản ánh điều thực sự cần xác minh.

| Cách so sánh | Phù hợp khi | Có phát hiện phần tử trùng? |
|---|---|---|
| So sánh List theo vị trí | Thứ tự là một phần hợp đồng | Có |
| So sánh Set | Chỉ cần biết các giá trị duy nhất có mặt | Không giữ số lần xuất hiện |
| So sánh multiset/frequency map | Thứ tự không quan trọng nhưng số lần xuất hiện quan trọng | Có |
| Sắp xếp hai phía rồi so sánh List | Thứ tự không quan trọng và có comparator ổn định | Có |
| containsExactlyInAnyOrder | Cần đúng các phần tử và số lần xuất hiện, không quan tâm thứ tự | Có |

### 6.1. Khi thứ tự không thuộc hợp đồng

Nếu API chỉ cam kết trả về toàn bộ sản phẩm phù hợp mà không cam kết thứ tự, test nên kiểm tra membership và cardinality:

~~~java
assertThat(actual)
    .extracting(Product::getSku)
    .containsExactlyInAnyOrder("SKU-A", "SKU-B", "SKU-C");
~~~

Assertion này vẫn phát hiện thiếu hoặc thừa SKU và không phụ thuộc thứ tự. Với danh sách có thể chứa phần tử trùng, containsExactlyInAnyOrder vẫn kiểm tra số lần xuất hiện.

Không nên chuyển mọi kết quả thành Set nếu trùng lặp là lỗi cần phát hiện. Set loại bỏ phần tử trùng và có thể khiến test bỏ sót lỗi join làm nhân đôi hàng.

### 6.2. Khi cần so sánh sau khi sắp xếp

Có thể sắp xếp cả expected và actual theo cùng một comparator xác định:

~~~java
Comparator<OrderView> byId =
    Comparator.comparing(OrderView::id);

List<OrderView> expectedSorted =
    expected.stream().sorted(byId).toList();

List<OrderView> actualSorted =
    actual.stream().sorted(byId).toList();

assertEquals(expectedSorted, actualSorted);
~~~

Comparator phải tạo thứ tự ổn định. Nếu khóa được dùng trong comparator không duy nhất, hãy thêm tie-breaker. Việc sắp xếp trong test chỉ phù hợp khi thứ tự không thuộc hợp đồng; nó không được che một lỗi sắp xếp mà sản phẩm có trách nhiệm cung cấp.

### 6.3. Khi thứ tự là hành vi cần kiểm tra

Nếu sản phẩm cam kết ưu tiên đơn mới nhất, kết quả tìm kiếm theo relevance hoặc danh sách theo mức độ nghiêm trọng, test phải kiểm tra thứ tự. Trong trường hợp đó:

- Truy vấn hoặc tầng ứng dụng phải định nghĩa quy tắc sắp xếp.
- Test phải tạo dữ liệu phân biệt được các vị trí.
- Dữ liệu bằng nhau ở tiêu chí chính phải có tie-breaker.
- Assertion phải kiểm tra sequence thực tế.

Đừng làm cho test không phụ thuộc thứ tự bằng cách chuyển sang assertion không thứ tự khi thứ tự chính là chức năng cần xác minh.

## 7. Pagination cần thứ tự xác định

Pagination là nơi thiếu ORDER BY dễ gây lỗi nhất. Nếu truy vấn dùng LIMIT/OFFSET hoặc Pageable mà không có thứ tự đầy đủ, cùng một bản ghi có thể xuất hiện ở nhiều trang hoặc bị bỏ sót.

Ví dụ truy vấn không an toàn:

~~~sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = 42
LIMIT 20 OFFSET 20;
~~~

Database không có quy tắc xác định 20 hàng nào nằm ở trang thứ hai. Thứ tự có thể đổi giữa hai truy vấn.

Thêm thứ tự đầy đủ:

~~~sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = 42
ORDER BY created_at DESC, order_id DESC
LIMIT 20 OFFSET 20;
~~~

### 7.1. Vì sao tie-breaker quan trọng với pagination?

Giả sử nhiều đơn có cùng created_at. Nếu chỉ ORDER BY created_at DESC, database vẫn có quyền đổi thứ tự giữa các đơn đồng timestamp. Khi trang đầu và trang sau được lấy ở các thời điểm khác nhau, một đơn có thể bị lặp hoặc bỏ qua tại ranh giới trang.

Thêm order_id duy nhất tạo thứ tự ổn định hơn:

~~~sql
ORDER BY created_at DESC, order_id DESC
~~~

### 7.2. OFFSET vẫn có thể dịch chuyển khi dữ liệu thay đổi

Ngay cả với thứ tự đầy đủ, OFFSET pagination có thể thay đổi vị trí khi có hàng mới được thêm hoặc hàng cũ bị xóa giữa các lần lấy trang. Ví dụ, trang đầu được lấy, sau đó một đơn mới xuất hiện ở đầu danh sách; khi lấy OFFSET 20, một hàng có thể dịch sang trang khác.

Nếu yêu cầu duyệt một tập dữ liệu lớn và có thay đổi đồng thời, hãy cân nhắc:

- Snapshot hoặc transaction có isolation phù hợp nếu cần duyệt cùng một ảnh chụp dữ liệu.
- Keyset pagination dựa trên khóa sắp xếp cuối cùng của trang trước.
- Token continuation chứa các tiêu chí sort và giá trị cursor.

### 7.3. Keyset pagination

Với thứ tự tăng dần theo created_at và order_id, trang tiếp theo có thể dùng cursor từ hàng cuối trang trước:

~~~sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = :customerId
  AND (
      created_at > :lastCreatedAt
      OR (
          created_at = :lastCreatedAt
          AND order_id > :lastOrderId
      )
  )
ORDER BY created_at ASC, order_id ASC
LIMIT 20;
~~~

Điều kiện cursor phải khớp chính xác hướng sắp xếp và quy tắc null. Ví dụ trên giả định created_at không null và order_id là duy nhất. Với DESC, toán tử so sánh cần đổi tương ứng. Nếu sort có nhiều trường hoặc có NULL, cần mở rộng điều kiện cursor theo đúng thứ tự từ điển.

Keyset pagination tránh chi phí bỏ qua một số lượng lớn hàng và giảm hiện tượng dịch chuyển do insert ở phía trước cursor. Nó không tự tạo snapshot nhất quán nếu dữ liệu sort key bị cập nhật hoặc bản ghi bị xóa; cần xác định semantics của API.

## 8. ORM và thứ tự collection

ORM thường ánh xạ kết quả truy vấn thành List, Set hoặc collection của entity. Kiểu collection không tự tạo cam kết về thứ tự database.

### 8.1. findAll không đồng nghĩa ORDER BY

Một phương thức repository tên findAll thường chỉ biểu thị lấy tất cả hàng. Nếu không khai báo Sort hoặc OrderBy trong query, không nên dựa vào thứ tự List được trả về.

Ví dụ Spring Data JPA:

~~~java
List<Order> findAllByCustomerId(Long customerId);
~~~

Phương thức này không thể hiện quy tắc sort. Nếu cần thứ tự:

~~~java
List<Order> findAllByCustomerIdOrderByCreatedAtDescIdDesc(
    Long customerId
);
~~~

Hoặc truyền Sort rõ ràng:

~~~java
repository.findAllByCustomerId(
    customerId,
    Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id")
    )
);
~~~

Tên thuộc tính và cách khai báo cần khớp entity và phiên bản Spring Data đang dùng.

### 8.2. Collection association

Một quan hệ one-to-many hoặc many-to-many được ánh xạ thành List không tự đảm bảo thứ tự nếu mapping không định nghĩa thứ tự. Nếu thứ tự là dữ liệu nghiệp vụ, cần lưu một trường position/rank và dùng cơ chế mapping/query phù hợp.

Với JPA, @OrderBy chỉ định thứ tự truy vấn collection theo thuộc tính. @OrderColumn lưu vị trí của phần tử trong danh sách và có thể phát sinh cập nhật vị trí khi collection thay đổi. Hai annotation này có ý nghĩa khác nhau; chọn theo việc thứ tự có được tính từ thuộc tính hay được lưu như một phần dữ liệu.

### 8.3. Map, Set và List

- Set thường biểu đạt tập phần tử và không nên được dùng để chứng minh thứ tự.
- HashMap không cam kết thứ tự duyệt.
- LinkedHashMap giữ thứ tự insertion của map trong bộ nhớ, nhưng không bảo đảm thứ tự database nếu dữ liệu ban đầu được nạp từ query không có ORDER BY.
- TreeMap sắp xếp theo comparator của key, không theo thứ tự trả về từ database.
- List giữ thứ tự phần tử được thêm vào, nhưng thứ tự ban đầu có thể không được database cam kết.

Kiểu collection chỉ cho biết cách cấu trúc dữ liệu xử lý phần tử sau khi nhận chúng. Nó không thay thế hợp đồng sắp xếp ở nguồn.

## 9. Thứ tự trong API và tầng ứng dụng

API có thể có một trong hai hợp đồng:

1. Kết quả không có thứ tự xác định; caller chỉ nên dựa vào tập phần tử.
2. Kết quả được sắp xếp theo quy tắc cụ thể; server phải duy trì thứ tự đó.

Hợp đồng nên được thể hiện trong tài liệu API, query parameter sort hoặc tên endpoint. Nếu API cho phép sort động, cần xác định:

- Các trường được phép sort.
- Hướng ASC/DESC.
- Thứ tự mặc định nếu caller không truyền sort.
- Tie-breaker để thứ tự xác định.
- Quy tắc null và collation nếu có.
- Hành vi khi trường sort không hợp lệ.

Nếu thứ tự được áp dụng ở tầng ứng dụng sau khi lấy dữ liệu, cần chắc chắn toàn bộ tập dữ liệu cần sắp xếp đã được tải. Không thể lấy 20 hàng tùy ý từ database rồi sort chúng trong bộ nhớ để đại diện cho 20 hàng đầu tiên theo thứ tự toàn cục.

Ví dụ sai về ý tưởng:

1. Lấy bất kỳ 20 đơn hàng từ database.
2. Sắp xếp 20 đơn đó theo createdAt.
3. Trả về như thể đó là 20 đơn mới nhất.

Để tìm đúng 20 đơn mới nhất, việc sort và giới hạn phải được thực hiện trong query hoặc một tầng có quyền truy cập toàn bộ tập dữ liệu.

## 10. Thiết kế fixture để test thứ tự có thể tái lập

Test cần dữ liệu tạo ra được các trường hợp sắp xếp rõ ràng:

- Nhiều hàng có cùng giá trị ở trường sort chính.
- Giá trị null nếu quy tắc hỗ trợ null.
- Chuỗi có chữ hoa, chữ thường hoặc dấu nếu collation quan trọng.
- Timestamp giống nhau để kiểm tra tie-breaker.
- Hàng có cùng priority nhưng ID khác nhau.
- Tập dữ liệu đủ lớn để đi qua ranh giới trang.

Không nên dùng sleep để tạo khoảng cách timestamp giữa các bản ghi. Sleep làm test chậm và vẫn không bảo đảm độ phân giải đồng hồ. Hãy gán timestamp cố định trực tiếp trong fixture hoặc dùng clock giả lập.

Ví dụ:

~~~sql
INSERT INTO orders(order_id, customer_id, created_at, status)
VALUES
    (101, 42, TIMESTAMP '2026-03-01 10:00:00', 'pending'),
    (102, 42, TIMESTAMP '2026-03-01 10:00:00', 'paid'),
    (103, 42, TIMESTAMP '2026-02-28 09:00:00', 'cancelled');
~~~

Hai hàng đầu có cùng created_at, nên test sort theo created_at cần xác minh tie-breaker order_id. Nếu chỉ tạo timestamp khác nhau, test có thể vô tình không phát hiện việc thiếu tie-breaker.

### 10.1. Cô lập dữ liệu test

Mỗi test nên dùng customer ID hoặc namespace riêng để truy vấn không nhận dữ liệu từ test khác. Cleanup phải xóa đúng dữ liệu thuộc test. Nếu chạy song song, không dùng ID cố định có thể xung đột giữa worker.

Khi test thứ tự, đừng dựa vào việc bảng đang trống hoặc database hiện chỉ có vài hàng. Tạo rõ tập dữ liệu cần kiểm tra và lọc truy vấn theo khóa của test.

### 10.2. Dùng clock cố định

Nếu code tạo createdAt bằng đồng hồ hệ thống, test có thể nhận các timestamp khác nhau tùy tốc độ thực thi. Dùng Clock được inject hoặc gán timestamp cố định giúp kiểm tra tie-breaker và ranh giới thời gian ổn định hơn.

## 11. Ví dụ: kiểm tra kết quả không phụ thuộc thứ tự

Giả sử test xác minh một customer có đúng ba sản phẩm đang hoạt động. API không cam kết thứ tự. Test nên kiểm tra tập SKU và số lần xuất hiện:

~~~java
List<ProductView> actual = service.findActiveProducts(customerId);

assertThat(actual)
    .extracting(ProductView::sku)
    .containsExactlyInAnyOrder("SKU-A", "SKU-B", "SKU-C");
~~~

Nếu API cam kết sắp xếp theo tên tăng dần và ID tăng dần để phân xử:

~~~java
List<ProductView> actual = service.findActiveProductsSorted(customerId);

assertThat(actual)
    .extracting(ProductView::name, ProductView::id)
    .containsExactly(
        tuple("Alpha", 101L),
        tuple("Alpha", 102L),
        tuple("Beta", 103L)
    );
~~~

Test thứ hai kiểm tra cả thứ tự và tie-breaker. Nếu API chỉ cam kết sort theo name nhưng không cam kết thứ tự giữa hai hàng cùng tên, assertion theo toàn bộ sequence có thể quá chặt. Khi đó, hợp đồng cần được làm rõ: hoặc thêm ID làm tie-breaker, hoặc test chỉ xác minh nhóm tên và không khẳng định thứ tự bên trong nhóm.

## 12. Ví dụ: kiểm tra pagination không lặp và không bỏ sót

Giả sử có 45 bản ghi và page size là 20. Với ORDER BY created_at DESC, id DESC, test có thể lấy ba trang rồi xác minh:

- Mỗi trang có số hàng dự kiến.
- ID trong từng trang tuân theo thứ tự.
- Không có ID lặp giữa các trang.
- Hợp của các trang chứa đúng 45 ID đã tạo.
- Ranh giới giữa trang này và trang kế tiếp tuân theo comparator.

Không chỉ kiểm tra page 0 và page 1 riêng biệt; hãy kiểm tra toàn bộ chuỗi trang để phát hiện lỗi tại ranh giới.

Ví dụ logic kiểm tra trong Java:

~~~java
List<Long> allIds = new ArrayList<>();

for (int page = 0; page < 3; page++) {
    Page<OrderView> result =
        service.findOrders(customerId, PageRequest.of(
            page,
            20,
            Sort.by(
                Sort.Order.desc("createdAt"),
                Sort.Order.desc("id")
            )
        ));

    allIds.addAll(
        result.getContent().stream()
            .map(OrderView::id)
            .toList()
    );
}

assertEquals(45, allIds.size());
assertEquals(45, new HashSet<>(allIds).size());
assertThat(allIds).containsExactlyElementsOf(expectedIdsInSortOrder);
~~~

Ví dụ giả định dataset không thay đổi trong lúc lấy trang và expectedIdsInSortOrder được tạo theo cùng quy tắc sort. Nếu có concurrent insert/delete, cần xác định API mong muốn snapshot consistency hay chỉ best-effort pagination; test phải phản ánh đúng semantics đó.

## 13. Điều tra flaky test do thứ tự

Khi test chỉ thất bại thỉnh thoảng hoặc chỉ trên CI, hãy xem xét thứ tự kết quả như một nguyên nhân có thể xảy ra.

Các dấu hiệu:

- Assertion so sánh hai List theo vị trí dù query không có ORDER BY.
- Test pass khi chạy riêng nhưng fail khi chạy cả suite.
- Thêm index hoặc thay đổi dữ liệu làm test bắt đầu fail.
- Test phụ thuộc vào ID tăng dần hoặc thứ tự insert.
- Kết quả khác nhau giữa database engine hoặc phiên bản.
- Lỗi chỉ xuất hiện khi query chạy song song hoặc dataset lớn.
- Trang đầu/trang sau đôi khi lặp hoặc bỏ sót bản ghi.

Quy trình điều tra:

1. Ghi lại SQL thực tế và tham số truy vấn.
2. Kiểm tra có ORDER BY ở truy vấn ngoài cùng không.
3. Kiểm tra các trường sort có tạo thứ tự duy nhất không.
4. Kiểm tra LIMIT, OFFSET hoặc pagination có dùng cùng sort không.
5. So sánh tập ID thực tế thay vì chỉ nhìn vị trí trong log.
6. Kiểm tra dữ liệu fixture, timestamp, null và collation.
7. Xem execution plan khi cần xác định vì sao thứ tự quan sát thay đổi.
8. Chạy test lặp lại trên dataset cố định và nhiều cấu hình có liên quan.

Không nên sửa flaky test bằng cách retry nhiều lần cho đến khi pass. Retry có thể che giấu việc query không có hợp đồng thứ tự rõ ràng. Hãy sửa query hoặc assertion theo đúng ý nghĩa nghiệp vụ.

## 14. Những sai lầm thường gặp

- **Giả định SELECT trả hàng theo thứ tự insert:** database không cam kết điều đó.
- **Cho rằng primary key tự sắp xếp kết quả:** khóa duy nhất không đồng nghĩa thứ tự kết quả.
- **ORDER BY trên trường không duy nhất:** các hàng bằng nhau vẫn có thể đổi chỗ.
- **Dùng LIMIT không có ORDER BY:** tập hàng được chọn không xác định.
- **Có ORDER BY trong subquery nhưng thiếu ở query ngoài:** thứ tự cuối vẫn chưa được cam kết.
- **Cho rằng GROUP BY hoặc DISTINCT tự sắp xếp:** chúng không thay thế ORDER BY.
- **Chuyển List thành Set để làm test xanh:** có thể che mất bản ghi trùng.
- **Sort trong bộ nhớ sau khi đã LIMIT:** không tìm được top-N toàn cục.
- **Dùng timestamp hiện tại làm thứ tự duy nhất:** độ phân giải thời gian có thể tạo tie.
- **Không xét NULL và collation:** kết quả có thể khác theo database hoặc cấu hình.
- **Pagination không có tie-breaker:** trang có thể lặp hoặc bỏ sót hàng.
- **Sort dữ liệu trong test dù thứ tự là chức năng cần kiểm tra:** assertion không còn xác minh hợp đồng.

## Checklist tránh phụ thuộc vào thứ tự không được bảo đảm

- [ ] Xác định thứ tự có phải một phần của hợp đồng nghiệp vụ/API không.
- [ ] Mọi query cần thứ tự đều có ORDER BY ở cấp ngoài cùng.
- [ ] ORDER BY có tie-breaker duy nhất khi trường sort chính có thể trùng.
- [ ] Quy tắc ASC/DESC, NULL và collation được xác định khi có liên quan.
- [ ] LIMIT, OFFSET và pagination dùng thứ tự đầy đủ, ổn định.
- [ ] Query con, CTE và window function không bị nhầm là sắp xếp kết quả cuối.
- [ ] ORM repository method khai báo Sort/OrderBy nếu cần thứ tự.
- [ ] Association collection có mapping thứ tự nếu thứ tự là dữ liệu nghiệp vụ.
- [ ] Assertion dùng List khi cần kiểm tra sequence.
- [ ] Assertion dùng so sánh không thứ tự khi vị trí không thuộc hợp đồng.
- [ ] Không dùng Set nếu cần phát hiện số lần xuất hiện trùng.
- [ ] Fixture tạo tie ở trường sort chính để kiểm tra tie-breaker.
- [ ] Timestamp và dữ liệu thời gian được kiểm soát, không phụ thuộc sleep.
- [ ] Test pagination kiểm tra lặp, thiếu và ranh giới giữa các trang.
- [ ] Dataset được cô lập theo test/worker.
- [ ] Báo cáo lưu SQL, tham số và tập ID để điều tra flaky test.

## Kết luận

Database không cam kết thứ tự hàng nếu truy vấn không chỉ định ORDER BY ở cấp kết quả cuối. ORDER BY trên trường không duy nhất vẫn để lại thứ tự chưa xác định giữa các hàng bằng nhau, vì vậy cần tie-breaker duy nhất khi ứng dụng yêu cầu kết quả ổn định. Với test không kiểm tra thứ tự, hãy so sánh tập phần tử hoặc multiset để vẫn phát hiện thiếu và trùng. Với API có cam kết sort hoặc pagination, hãy định nghĩa thứ tự đầy đủ ở query và kiểm tra sequence theo đúng hợp đồng. Khi dữ liệu fixture, truy vấn và assertion cùng thể hiện rõ yêu cầu thứ tự, test sẽ ít flaky và kết quả dễ truy vết hơn.
