# Chỉ rõ các giả định về thứ tự, null, dữ liệu trùng và tính xác định

Một đặc tả khai báo mô tả tập kết quả, điều kiện hoặc trạng thái mong muốn mà không buộc engine phải thực hiện từng bước theo một trình tự cụ thể. Điều này tạo cơ hội cho optimizer, query planner, stream runtime hoặc constraint solver chọn cách thực thi phù hợp. Nhưng quyền tự do đó chỉ an toàn khi hợp đồng của chương trình nói rõ những đặc tính nào có ý nghĩa đối với người gọi.

Trong design review, bốn câu hỏi thường bị bỏ qua là:

1. Kết quả có cần một thứ tự xác định không?
2. Giá trị NULL, absent hoặc unknown có ý nghĩa gì?
3. Dữ liệu trùng là hợp lệ, cần giữ hay cần loại bỏ?
4. Cùng một đầu vào có phải luôn tạo cùng một kết quả quan sát được không?

Nếu câu trả lời chỉ nằm trong suy đoán của người viết, hệ thống có thể chạy đúng trên dữ liệu mẫu nhưng đổi hành vi khi database đổi execution plan, stream chuyển sang parallel, solver tìm nghiệm theo thứ tự khác hoặc dữ liệu thực xuất hiện NULL và duplicate.

Bài này xây dựng một khung design review cho SQL, Java Stream, logic/constraint và DSL. Mục tiêu là chuyển các giả định ngầm thành hợp đồng có thể đọc, kiểm thử và bảo trì.

## 1. Bốn nhóm giả định cần review

| Khía cạnh | Câu hỏi phải trả lời | Lỗi khi bỏ ngỏ |
|---|---|---|
| Thứ tự | Thứ tự nào được bảo đảm và ở lớp nào? | Kết quả đổi thứ tự giữa các lần chạy |
| NULL/absent/unknown | Giá trị thiếu được hiểu và lan truyền thế nào? | Bản ghi bị lọc hoặc được chấp nhận ngoài dự kiến |
| Duplicate | Hai phần tử giống nhau có phải là hai sự kiện riêng không? | Đếm sai, mất dữ liệu hoặc nhân bản kết quả join |
| Tính xác định | Cùng input và context có cho cùng output không? | Test chập chờn, replay khác kết quả, khó tái hiện lỗi |

Bốn khía cạnh liên quan nhau nhưng không thay thế nhau. Thêm ORDER BY làm thứ tự rõ hơn nhưng không giải quyết duplicate. Dùng DISTINCT có thể loại hàng trùng nhưng không xác định thứ tự. COALESCE có thể thay NULL nhưng không chứng minh kết quả deterministic nếu đầu vào còn phụ thuộc thời gian hoặc dữ liệu ngoài.

### 1.1. Phân biệt semantics và execution plan

Một đặc tả có thể không quy định engine phải đọc bảng nào trước, dùng hash join hay nested loop, hoặc chạy nhánh nào trước. Đó là chi tiết execution plan. Tuy nhiên, nếu người dùng cần kết quả sắp theo thời gian, giữ duplicate hoặc xử lý NULL theo một quy tắc cụ thể, đó là semantics quan sát được và phải được mô tả.

Design review cần phân biệt:

- **Điều được phép thay đổi:** thứ tự thực thi nội bộ, cách phân vùng, thuật toán join hoặc cách chia batch nếu kết quả quan sát vẫn tương đương.
- **Điều phải được bảo toàn:** tập phần tử, multiplicity, thứ tự đã cam kết, cách xử lý giá trị thiếu, quyết định nghiệp vụ và side effect có thứ tự.

## 2. Giả định về thứ tự

Không nên mặc định rằng thứ tự xuất hiện trong source cũng là thứ tự kết quả hoặc thứ tự thực thi.

### 2.1. SQL: không có thứ tự nếu không yêu cầu

SQL mô tả quan hệ kết quả. Một truy vấn không có ORDER BY không bảo đảm thứ tự hàng:

~~~sql
SELECT id, created_at, total_amount
FROM orders
WHERE status = 'PAID';
~~~

Database có thể trả hàng theo index scan, table scan, parallel scan, join plan hoặc một kế hoạch khác. Thứ tự có thể đổi khi statistics, index, dữ liệu hoặc phiên bản database thay đổi.

Nếu thứ tự là một phần hợp đồng, phải ghi rõ:

~~~sql
SELECT id, created_at, total_amount
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, id DESC;
~~~

created_at xác định thứ tự nghiệp vụ chính; id là khóa phụ để phá hòa khi nhiều đơn có cùng timestamp. Nếu chỉ ORDER BY created_at, các hàng cùng thời điểm vẫn có thể đổi vị trí tương đối.

### 2.2. LIMIT/OFFSET cần thứ tự ổn định

Truy vấn sau không xác định bản ghi nào được lấy:

~~~sql
SELECT id, total_amount
FROM orders
LIMIT 20;
~~~

Thêm LIMIT mà không có ORDER BY không tạo ra một trang ổn định. Ngay cả khi có ORDER BY trên cột không duy nhất, ranh giới trang vẫn có thể thay đổi giữa các lần chạy.

~~~sql
SELECT id, created_at
FROM orders
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 40;
~~~

Với dữ liệu lớn hoặc thay đổi liên tục, keyset pagination thường ổn định và hiệu quả hơn offset:

~~~sql
SELECT id, created_at
FROM orders
WHERE (created_at, id) < (:lastCreatedAt, :lastId)
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

Ví dụ dùng so sánh tuple theo cú pháp được hỗ trợ bởi một số database; với hệ quản trị khác, có thể viết điều kiện tương đương bằng AND/OR. Khóa sắp xếp phải tạo thứ tự toàn phần và có semantics nhất quán với NULL.

### 2.3. Java Stream: encounter order

Stream từ một nguồn có encounter order, chẳng hạn List, thường giữ thứ tự đó trong các operation có hợp đồng bảo toàn thứ tự:

~~~java
List<String> names = users.stream()
    .filter(User::isActive)
    .map(User::name)
    .toList();
~~~

Nếu nguồn là List có thứ tự, kết quả của pipeline này giữ thứ tự encounter của các phần tử còn lại.

Một số operation thể hiện lựa chọn khác:

- findFirst() chọn phần tử đầu theo encounter order nếu stream có thứ tự.
- findAny() cho phép lấy bất kỳ phần tử phù hợp nào.
- forEach() không bảo đảm thứ tự hành động trong parallel stream.
- forEachOrdered() giữ thứ tự encounter khi thực hiện hành động, có thể hạn chế khả năng song song.
- unordered() bỏ ràng buộc encounter order để runtime có thêm tự do tối ưu.

Nếu nghiệp vụ cần phần tử mới nhất, không nên dựa vào vị trí hiện tại trong collection; hãy sort theo khóa thời gian và tie-breaker rõ ràng.

### 2.4. Sorting cần tie-breaker

Một comparator chỉ so sánh một trường có thể trả về 0 cho nhiều phần tử. Nếu thứ tự tương đối của các phần tử bằng nhau có ý nghĩa, hãy thêm khóa phụ:

~~~java
Comparator<Order> orderComparator =
    Comparator.comparing(Order::createdAt)
        .thenComparing(Order::id);

List<Order> ordered = orders.stream()
    .sorted(orderComparator.reversed())
    .toList();
~~~

Đoạn mã minh họa việc sắp xếp theo createdAt và id. Nếu một trường có thể null, comparator phải định nghĩa rõ nullsFirst hoặc nullsLast; không để một lần so sánh ném NullPointerException ngoài dự kiến.

### 2.5. Logic và constraint solver

Một truy vấn logic có thể có nhiều nghiệm. Thứ tự solver tìm hoặc trả nghiệm thường không phải hợp đồng trừ khi ngôn ngữ hoặc API cam kết rõ.

Ví dụ bài toán xếp lịch có thể có nhiều lịch thỏa mọi constraint. Nếu ứng dụng cần lịch có chi phí thấp nhất, phải mô tả objective. Nếu nhiều nghiệm có cùng objective, cần tie-breaker hoặc chấp nhận rằng bất kỳ nghiệm tối ưu nào cũng hợp lệ.

Không nên dùng thứ tự nghiệm tình cờ của solver để chọn người thắng, ưu tiên giao dịch hoặc quyết định tài chính.

### 2.6. Phân biệt thứ tự thực thi với thứ tự side effect

Engine có thể đổi thứ tự các biểu thức thuần nếu phép biến đổi bảo toàn semantics. Nhưng nếu mỗi biểu thức ghi log, gửi message, cập nhật bộ đếm hoặc gọi API, thứ tự gọi có thể quan sát được.

Trong review, hãy hỏi:

- Biểu thức có thuần không?
- Có side effect không?
- Số lần gọi có được bảo đảm không?
- Có yêu cầu thứ tự side effect không?
- Có thể retry hoặc chạy song song không?

Nếu cần thứ tự side effect, mô hình hóa nó trong workflow hoặc transaction rõ ràng thay vì hy vọng engine giữ thứ tự source.

## 3. Giả định về NULL, absent và unknown

“Không có giá trị” có thể biểu diễn nhiều trạng thái khác nhau. Trước khi viết query hoặc rule, phải xác định những trạng thái đó có ý nghĩa gì.

### 3.1. SQL dùng logic ba giá trị

Trong SQL, phép so sánh với NULL thường cho UNKNOWN thay vì TRUE hoặc FALSE:

| Biểu thức | Kết quả |
|---|---|
| 5 = 5 | TRUE |
| 5 = 7 | FALSE |
| 5 = NULL | UNKNOWN |
| NULL = NULL | UNKNOWN |
| 5 <> NULL | UNKNOWN |

WHERE chỉ giữ hàng có điều kiện TRUE. Hàng cho kết quả FALSE hoặc UNKNOWN đều bị loại.

Ví dụ:

~~~sql
SELECT id
FROM customers
WHERE region <> 'NORTH';
~~~

Khách hàng có region NULL không được chọn bởi điều kiện này. Nếu nghiệp vụ muốn bao gồm cả region chưa biết, phải viết rõ:

~~~sql
SELECT id
FROM customers
WHERE region <> 'NORTH'
   OR region IS NULL;
~~~

### 3.2. NOT IN và NULL

Một bẫy phổ biến:

~~~sql
SELECT id
FROM orders
WHERE customer_id NOT IN (10, 20, NULL);
~~~

Nếu danh sách NOT IN chứa NULL, phép so sánh có thể trở thành UNKNOWN cho các giá trị không khớp; kết quả thường không như ý định “loại 10 và 20”. Nếu muốn loại các giá trị cụ thể, bảo đảm danh sách không có NULL hoặc dùng NOT EXISTS với quan hệ rõ ràng:

~~~sql
SELECT o.id
FROM orders o
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_customers b
    WHERE b.customer_id = o.customer_id
);
~~~

Nếu o.customer_id có thể NULL, vẫn cần quyết định NULL có được xem là không bị chặn hay là không đủ thông tin. NOT EXISTS không tự chọn chính sách nghiệp vụ thay cho người thiết kế.

### 3.3. Outer join tạo NULL do thiếu hàng khớp

LEFT JOIN giữ hàng bên trái ngay cả khi không có hàng bên phải:

~~~sql
SELECT c.id, o.id AS order_id
FROM customers c
LEFT JOIN orders o
  ON o.customer_id = c.id;
~~~

Khi khách hàng không có đơn hàng, order_id là NULL do outer join tạo ra. Đây khác với một hàng orders tồn tại nhưng cột id có dữ liệu NULL, dù trong thiết kế tốt id thường là khóa không null.

Predicate đặt ở ON và WHERE có thể tạo kết quả khác:

~~~sql
-- Giữ mọi customer, chỉ ghép order PAID
SELECT c.id, o.id
FROM customers c
LEFT JOIN orders o
  ON o.customer_id = c.id
 AND o.status = 'PAID';
~~~

~~~sql
-- Chỉ giữ customer có order PAID
SELECT c.id, o.id
FROM customers c
LEFT JOIN orders o
  ON o.customer_id = c.id
WHERE o.status = 'PAID';
~~~

Ở truy vấn thứ hai, hàng không có order có o.status NULL; điều kiện WHERE cho UNKNOWN nên bị loại. Review phải xác định ý định “giữ tất cả bên trái” hay “chỉ giữ hàng có match”.

### 3.4. Aggregate và NULL

Một số aggregate bỏ qua NULL:

- COUNT(*) đếm hàng.
- COUNT(column) đếm giá trị non-NULL trong column.
- SUM(column) thường bỏ qua NULL; nếu không có giá trị non-NULL, kết quả có thể là NULL.
- AVG(column) tính trên giá trị non-NULL.

Ví dụ:

~~~sql
SELECT
    COUNT(*) AS row_count,
    COUNT(discount_amount) AS known_discount_count,
    SUM(discount_amount) AS discount_sum
FROM order_items;
~~~

Nếu discount_amount NULL mang nghĩa “chưa biết”, dùng COALESCE(discount_amount, 0) có thể biến “chưa biết” thành “không có giảm giá”. Chỉ thay NULL bằng 0 khi nghiệp vụ xác nhận hai trạng thái tương đương.

### 3.5. COALESCE không phải cách sửa NULL chung

COALESCE hữu ích khi có default rõ:

~~~sql
SELECT COALESCE(display_name, legal_name) AS name
FROM customers;
~~~

Nhưng nó có thể che mất khác biệt giữa không được cung cấp, chưa được đồng bộ, không áp dụng, người dùng chủ ý xóa hoặc dữ liệu bị lỗi. Trước khi dùng COALESCE, hãy ghi rõ ý nghĩa của NULL và vì sao giá trị thay thế tương đương về nghiệp vụ.

### 3.6. Java null và Optional

Java thường dùng null để biểu diễn không có reference, nhưng null không tự mang semantics của SQL UNKNOWN.

Optional có thể biểu diễn một giá trị có hoặc không có:

~~~java
Optional<Customer> customer = repository.findById(id);
~~~

Optional.empty() không cho biết nguyên nhân là không tồn tại, chưa tải, bị ẩn theo quyền hay nguồn dữ liệu không xác định; các trường hợp đó cần kiểu kết quả hoặc lỗi riêng nếu nghiệp vụ cần phân biệt.

Với collection, hãy quyết định collection null có hợp lệ không, collection rỗng có nghĩa là không có phần tử hay chưa được cung cấp, và phần tử null bên trong collection có được phép không. Thường nên chuẩn hóa collection thành collection không null và dùng rỗng cho “không có phần tử”, nếu không cần biểu diễn trạng thái absent riêng.

### 3.7. Null ordering phải được quy định

Database có thể khác nhau về vị trí NULL khi ORDER BY ASC/DESC. Một số hệ quản trị hỗ trợ NULLS FIRST hoặc NULLS LAST; hệ khác có quy tắc mặc định riêng.

Nếu thứ tự có ý nghĩa, hãy chỉ rõ null ordering hoặc chuẩn hóa khóa sắp xếp bằng biểu thức tương thích. Trong Java, dùng Comparator.nullsFirst hoặc Comparator.nullsLast.

### 3.8. Logic variable không phải SQL NULL

Trong logic programming, một biến chưa được ràng buộc có nghĩa là chưa biết giá trị nào thỏa điều kiện. Nó không nhất thiết tương đương một giá trị NULL.

Trong constraint solver:

- Biến có thể chưa được gán nhưng có miền giá trị.
- Solver thu hẹp miền qua constraint.
- Có thể có một nghiệm, nhiều nghiệm hoặc không có nghiệm.
- Trạng thái unknown có thể là solver chưa hoàn tất, không phải dữ liệu null.

Không nên ánh xạ unbound variable, unknown result và null thành cùng một trạng thái nếu hệ thống cần phân biệt chúng.

## 4. Giả định về dữ liệu trùng

Dữ liệu trùng có thể là lỗi, nhưng cũng có thể là dữ liệu hợp lệ. Một đơn hàng có nhiều dòng cùng sản phẩm, hai event giống payload nhưng khác event ID, hoặc hai khách hàng trùng tên không nhất thiết là cùng một thực thể.

### 4.1. SQL thường dùng bag semantics

SQL thường giữ duplicate theo bag/multiset semantics. Ví dụ:

~~~sql
SELECT status
FROM orders;
~~~

Nếu 100 đơn có status PENDING, kết quả có thể chứa PENDING 100 lần. SQL không tự loại duplicate.

UNION thường loại duplicate; UNION ALL giữ duplicate:

~~~sql
SELECT customer_id FROM web_orders
UNION ALL
SELECT customer_id FROM store_orders;
~~~

Nếu cùng một khách hàng có đơn ở cả hai nguồn, customer_id có thể xuất hiện hai lần. Dùng UNION khi cần tập giá trị duy nhất sẽ thay đổi multiplicity và có chi phí loại trùng.

### 4.2. Join có thể nhân số hàng

Giả sử một khách hàng có ba đơn hàng và mỗi đơn có bốn dòng hàng. Join customers, orders và order_items có thể tạo mười hai hàng cho khách hàng đó.

Nếu sau đó đếm orders bằng COUNT(*), kết quả có thể là 12 thay vì 3. Có thể cần:

~~~sql
SELECT c.id, COUNT(DISTINCT o.id) AS order_count
FROM customers c
JOIN orders o ON o.customer_id = c.id
JOIN order_items i ON i.order_id = o.id
GROUP BY c.id;
~~~

COUNT(DISTINCT o.id) đúng khi mục tiêu là số đơn hàng duy nhất. Nếu mục tiêu là số dòng hàng, COUNT(*) có thể mới là đúng. Review cần xác định đơn vị đếm.

### 4.3. DISTINCT có thể che lỗi mô hình dữ liệu

Thêm DISTINCT để loại hàng lặp có thể làm kết quả trông đúng nhưng che join condition sai hoặc cardinality ngoài dự kiến. Trước khi dùng DISTINCT, hỏi:

- Duplicate có hợp lệ theo mô hình dữ liệu không?
- Có phải join thiếu khóa hoặc thiếu predicate không?
- Cần đếm entity, event hay dòng kết quả?
- Việc loại trùng có làm mất thông tin hợp lệ không?

Không dùng DISTINCT như một biện pháp sửa lỗi mặc định.

### 4.4. Unique constraint và NULL

Unique constraint giúp bảo đảm một khóa không bị lặp, nhưng cách database xử lý nhiều NULL trong cột unique có thể khác nhau. Nhiều hệ quản trị cho phép nhiều NULL vì NULL không được xem là bằng nhau theo semantics của unique; một số hệ có tùy chọn hoặc hành vi khác.

Nếu yêu cầu “mỗi bản ghi phải có email duy nhất và không được thiếu”, thường cần cả NOT NULL lẫn UNIQUE. Nếu NULL được phép và chỉ các giá trị đã biết phải duy nhất, hãy kiểm tra semantics của engine mục tiêu.

### 4.5. Java Stream và duplicate

List giữ nhiều phần tử bằng nhau. distinct() loại phần tử trùng theo equals() và hashCode():

~~~java
List<String> names = List.of("An", "Bình", "An");

List<String> uniqueNames = names.stream()
    .distinct()
    .toList();
~~~

Kết quả có một phần tử An và một phần tử Bình. Với object domain, kết quả phụ thuộc cách định nghĩa equality. Nếu Order.equals() chỉ so sánh amount, hai đơn hàng khác ID có thể bị xem là duplicate ngoài ý muốn.

toSet() cũng loại duplicate theo semantics của Set. Nếu cần giữ thứ tự và duplicate, dùng List. Nếu cần duy nhất theo business key, hãy dùng key tường minh thay vì dựa vào equals không phù hợp.

### 4.6. Logic programming và tập sự kiện

Một số hệ Datalog hoặc logic engine dùng set semantics cho fact: cùng một fact được thêm nhiều lần vẫn chỉ là một fact logic. Một số hệ thống xử lý stream hoặc event lại dùng bag semantics, nơi hai event cùng payload vẫn là hai lần xảy ra.

Phải xác định identity của fact/event:

- Hai bản ghi cùng nội dung có phải cùng một sự kiện?
- Event ID có duy nhất không?
- Deduplication window là bao lâu?
- Duplicate đến sau thời gian window xử lý thế nào?
- Có cần lưu mọi lần phát lại để audit không?

Không được loại duplicate chỉ dựa vào payload nếu hai hành động giống nhau vẫn có thể là hai sự kiện hợp lệ.

### 4.7. Idempotency khác với deduplication

Idempotent operation có thể được thực hiện nhiều lần mà trạng thái cuối vẫn tương đương với một lần thực hiện. Deduplication loại bỏ lần xuất hiện lặp theo một khóa hoặc chính sách.

Ví dụ, xử lý payment command với idempotency key giúp retry cùng command không tạo khoản charge thứ hai. Nhưng hai command khác key với cùng số tiền có thể là hai giao dịch hợp lệ.

Design review cần nói rõ khóa idempotency, phạm vi thời gian lưu khóa và phản hồi khi key được gửi lại.

## 5. Tính xác định và khả năng tái lập

Một hệ thống deterministic khi cùng input, cùng context và cùng phiên bản semantics tạo cùng kết quả quan sát được. Cần định nghĩa rõ “cùng input” gồm những gì.

### 5.1. Nguồn gây nondeterminism

Các nguồn thường gặp:

- Thứ tự hàng không được quy định.
- Collection hoặc map không bảo đảm iteration order.
- findAny() hoặc xử lý parallel.
- Hàm đọc thời gian hiện tại.
- Random number generator.
- Dữ liệu ngoài thay đổi giữa các lần gọi.
- Environment variable hoặc configuration thay đổi.
- Solver có nhiều nghiệm tương đương.
- Floating-point arithmetic phụ thuộc thứ tự cộng.
- Side effect cạnh tranh giữa nhiều thread.
- Retry và message delivery trùng.

### 5.2. Hàm thuần giúp kết quả xác định

Hàm thuần có hai đặc tính:

- Cùng input luôn trả cùng output.
- Không tạo side effect có thể quan sát.

Ví dụ:

~~~java
BigDecimal calculateTax(
    BigDecimal subtotal,
    BigDecimal rate
) {
    return subtotal.multiply(rate);
}
~~~

Hàm này có thể tái lập nếu hai đầu vào giống nhau và quy tắc scale/rounding được xác định ở nơi sử dụng.

Ngược lại, hàm gọi Instant.now(), Math.random() hoặc đọc remote configuration có thể cho kết quả khác dù đối số truyền vào giống nhau. Hãy đưa clock, random source hoặc configuration snapshot thành dependency rõ ràng.

### 5.3. Thời gian và timezone

Nếu rule phụ thuộc “hôm nay”, cần xác định:

- Múi giờ nào quyết định ngày?
- Dùng thời điểm request, thời điểm commit hay thời điểm xử lý?
- Khi replay event, dùng thời gian lịch sử hay thời gian hiện tại?
- Daylight saving time có liên quan không?

Nên truyền Clock hoặc timestamp nghiệp vụ vào logic thay vì đọc system clock rải rác. Lưu thời điểm đã áp dụng nếu cần tái lập quyết định lịch sử.

### 5.4. Random và solver

Random có thể cần cho mô phỏng hoặc chọn mẫu. Khi kết quả phải tái lập, lưu seed hoặc inject generator có seed xác định.

Solver có thể trả một trong nhiều nghiệm hợp lệ. Nếu chỉ cần bất kỳ nghiệm nào, ghi rõ hợp đồng đó. Nếu cần nghiệm ổn định, hãy:

- Định nghĩa objective function.
- Thêm tie-breaker xác định.
- Cố định version solver và cấu hình liên quan nếu cần tái lập.
- Lưu nghiệm đã chọn và metadata để audit.

Không dựa vào thứ tự nội bộ mà solver tình cờ trả về.

### 5.5. Floating-point và phép reduce song song

Phép cộng số thực dấu phẩy động không có tính kết hợp tuyệt đối do làm tròn:

\[
(a+b)+c \ne a+(b+c)
\]

Trong parallel stream, runtime có thể chia dữ liệu thành nhóm và gộp theo thứ tự khác. Kết quả tổng có thể sai khác ở các chữ số cuối.

Với tiền tệ, thường dùng BigDecimal hoặc kiểu decimal của database và quy tắc scale/rounding rõ. Với BigDecimal, tránh làm tròn ở từng bước nếu nghiệp vụ yêu cầu tổng chính xác rồi mới làm tròn một lần ở ranh giới đã định.

### 5.6. Map và collection order

Không dựa vào thứ tự duyệt của HashMap hoặc HashSet nếu hợp đồng cần thứ tự. Nếu cần thứ tự, dùng collection có bảo đảm tương ứng hoặc sort theo khóa rõ ràng trước khi serialize, render hoặc tạo hash.

Ngay cả khi một implementation hiện tại cho thứ tự ổn định trong test, đó không nhất thiết là cam kết API của kiểu dữ liệu.

## 6. Bảo toàn ngữ nghĩa khi optimizer đổi cách thực thi

Lập trình khai báo cho phép engine đổi execution plan. Review cần kiểm tra phép biến đổi có bảo toàn bốn đặc tính trên không.

### 6.1. Reordering predicate

Với hai predicate thuần và độc lập, optimizer có thể đổi thứ tự đánh giá nếu semantics cho phép. Nhưng nếu một predicate có thể ném exception, gọi hàm volatile hoặc có side effect, đổi thứ tự có thể làm thay đổi hành vi quan sát được.

Ví dụ, không nên dựa vào short-circuit để bảo vệ một phép chia có thể chia cho 0 nếu ngôn ngữ hoặc optimizer không cam kết thứ tự đánh giá. Hãy biểu diễn điều kiện an toàn bằng construct có semantics rõ hoặc dùng hàm kiểm tra an toàn.

### 6.2. Join reordering

Inner join thường có quy tắc giao hoán/kết hợp trong điều kiện phù hợp. Outer join, NULL, correlated subquery và duplicate semantics đặt ra giới hạn. Review cần xác minh kết quả tương đương theo bag semantics, không chỉ so sánh tập khóa duy nhất.

### 6.3. Parallel stream

Một collector hoặc reduction cho parallel execution cần đáp ứng hợp đồng associativity/combiner. Không dùng accumulator mutable không thread-safe hoặc dựa vào thứ tự gọi lambda.

Nếu kết quả cần encounter order, giữ stream có thứ tự và dùng operation phù hợp. Nếu không cần thứ tự, có thể bỏ ràng buộc để runtime tối ưu, nhưng phải xác minh consumer không phụ thuộc vào thứ tự tình cờ.

### 6.4. Constraint solver

Solver có thể thay đổi chiến lược tìm kiếm, heuristic hoặc thứ tự biến mà vẫn tìm được nghiệm hợp lệ. Nếu ứng dụng quan sát nghiệm đầu tiên, thay đổi heuristic có thể làm kết quả đổi.

Hãy xác định mục tiêu là:

- Bất kỳ nghiệm hợp lệ.
- Nghiệm tối ưu theo objective.
- Nghiệm tối ưu và ổn định theo tie-breaker.
- Tất cả nghiệm, không phụ thuộc thứ tự trả về.

Đừng nhầm “có nghiệm” với “có một nghiệm duy nhất”.

## 7. Ví dụ review một truy vấn và một pipeline

### 7.1. Truy vấn SQL chưa đủ hợp đồng

~~~sql
SELECT customer_id, total_amount
FROM orders
WHERE status <> 'CANCELLED'
LIMIT 50;
~~~

Review phát hiện:

- Không có ORDER BY: thứ tự 50 hàng không xác định.
- status NULL bị loại do điều kiện cho UNKNOWN; có chủ ý không?
- Duplicate customer_id có hợp lệ vì mỗi hàng là một order không?
- Nếu cần một hàng mỗi customer, tiêu chí chọn order nào?
- LIMIT 50 có ổn định khi dữ liệu mới được insert không?

Một phiên bản rõ hơn nếu muốn lấy 50 đơn gần nhất có status đã biết và không bị hủy:

~~~sql
SELECT id, customer_id, total_amount, created_at
FROM orders
WHERE status IS NOT NULL
  AND status <> 'CANCELLED'
ORDER BY created_at DESC, id DESC
LIMIT 50;
~~~

Nếu nghiệp vụ muốn bao gồm status NULL, phải thay điều kiện cho phù hợp. Không tự động coi NULL là trạng thái không bị hủy.

### 7.2. Pipeline Java có giả định ngầm

~~~java
Order selected = orders.parallelStream()
    .filter(Order::isEligible)
    .findAny()
    .orElseThrow();
~~~

Pipeline này chọn bất kỳ order eligible nào. Nếu nhiều order hợp lệ, kết quả có thể khác giữa các lần chạy. Nếu nghiệp vụ yêu cầu order ưu tiên cao nhất:

~~~java
Order selected = orders.stream()
    .filter(Order::isEligible)
    .min(
        Comparator.comparing(Order::priority)
            .thenComparing(Order::id)
    )
    .orElseThrow();
~~~

Ví dụ thứ hai định nghĩa tiêu chí chọn và tie-breaker; nó giả định số priority nhỏ hơn biểu thị mức ưu tiên cao hơn và priority không null. Nếu quy ước nghiệp vụ ngược lại hoặc priority có thể null, cần đổi comparator và khai báo null policy tương ứng.

## 8. Ma trận hợp đồng cần ghi trong design review

Với mỗi API, query, rule hoặc pipeline, hãy ghi rõ:

| Thuộc tính | Câu hỏi | Ví dụ hợp đồng |
|---|---|---|
| Ordering | Có thứ tự không? | createdAt DESC, id DESC |
| Tie-breaking | Nếu khóa bằng nhau thì sao? | ID duy nhất là khóa phụ |
| NULL | NULL có nghĩa gì? | Unknown; loại khỏi điều kiện hoặc xử lý riêng |
| Absent | Thiếu field có nghĩa gì? | Dùng default version 2 |
| Duplicate | Giữ hay loại? | Giữ từng order; deduplicate event theo eventId |
| Equality | Hai phần tử bằng nhau theo gì? | Order ID, không phải amount |
| Determinism | Cùng input có cùng output không? | Có với cùng policy version và clock snapshot |
| Time | Dùng thời điểm nào? | occurredAt của event |
| Random | Có dùng random không? | Seed được lưu để replay |
| Side effects | Có thứ tự bắt buộc không? | Ghi outbox cùng transaction |
| Parallelism | Có thể chạy song song không? | Chỉ với predicate thuần |
| Version | Semantics thuộc phiên bản nào? | ruleVersion = 3 |

Nếu một ô trong bảng chưa trả lời được, cần ghi rõ đó là quyết định đang mở và ai chịu trách nhiệm chốt.

## 9. Thiết kế test để phát hiện giả định ngầm

Test tốt cần cố tình tạo dữ liệu làm lộ giả định, thay vì chỉ dùng fixture thuận tiện.

### 9.1. Test ordering

- Tạo nhiều hàng có cùng timestamp.
- Tạo dữ liệu đủ để qua nhiều trang.
- Chạy query với index hoặc execution plan khác nếu có thể.
- Xác minh thứ tự có tie-breaker.
- Kiểm tra findFirst và findAny theo đúng hợp đồng.
- Chạy parallel pipeline để phát hiện phụ thuộc thứ tự side effect.

### 9.2. Test NULL

- Giá trị NULL ở từng cột nullable.
- Giá trị absent trong request.
- Explicit null trong PATCH.
- Giá trị 0, false và chuỗi rỗng.
- Outer join không có hàng khớp.
- NOT IN với danh sách có NULL.
- Aggregate trên tập rỗng hoặc toàn NULL.
- NULL sort theo quy tắc đã chọn.

### 9.3. Test duplicate

- Hai hàng cùng business key.
- Hai event cùng payload nhưng khác event ID.
- Join một-nhiều.
- Duplicate trong List và Set.
- distinct với equals/hashCode.
- UNION và UNION ALL.
- Retry cùng idempotency key.

### 9.4. Test determinism

- Chạy cùng input nhiều lần.
- Chạy trên thứ tự input khác nhau.
- Chạy tuần tự và song song.
- Cố định Clock và random seed.
- Thay đổi thứ tự map/collection.
- Replay event với cùng policy version.
- Kiểm tra solver khi có nhiều nghiệm tối ưu.
- Kiểm tra số học và rounding ở biên.

### 9.5. Property-based và differential testing

Property-based testing có thể sinh tập dữ liệu chứa duplicate, NULL, giá trị biên và thứ tự ngẫu nhiên. Sau đó kiểm tra các invariant:

- Sort theo comparator toàn phần luôn tạo cùng thứ tự cho cùng input.
- Full query và query viết lại trả cùng bag kết quả khi được tuyên bố tương đương.
- Incremental evaluation và full evaluation cho cùng kết quả.
- Deduplication chỉ gộp phần tử có cùng identity đã định nghĩa.
- Replay với cùng input snapshot và version tạo cùng decision.

Differential testing so sánh hai cách thực thi, chẳng hạn query gốc và query đã tối ưu, hoặc evaluator cũ và mới. Cần so sánh cả multiplicity, NULL và ordering nếu hợp đồng quy định, không chỉ so sánh set ID.

## 10. Checklist câu hỏi cho reviewer

### Thứ tự

- API có hứa thứ tự không?
- Query có ORDER BY không?
- ORDER BY có tie-breaker duy nhất không?
- LIMIT/OFFSET hoặc pagination có ổn định không?
- Stream có encounter order không?
- Có dùng findAny, unordered hoặc forEach parallel không?
- Solver có nhiều nghiệm không và có objective/tie-breaker không?

### NULL và dữ liệu thiếu

- Cột nào nullable?
- NULL nghĩa là unknown, not applicable hay intentionally cleared?
- Absent khác explicit null không?
- SQL three-valued logic có làm hàng bị loại không?
- NOT IN có thể nhận NULL không?
- Outer join tạo NULL có được xử lý riêng không?
- COALESCE có làm mất thông tin nghiệp vụ không?
- Logic variable unbound có bị nhầm với null không?

### Duplicate

- Dữ liệu dùng set hay bag semantics?
- Đơn vị identity là row, entity, event hay business key?
- Join có nhân hàng không?
- COUNT(*) hay COUNT(DISTINCT ...) đúng với nghiệp vụ?
- DISTINCT/UNION có loại dữ liệu hợp lệ không?
- equals/hashCode có đúng với identity cần deduplicate không?
- Retry cần idempotency key nào?

### Tính xác định

- Có phụ thuộc thời gian, random hoặc môi trường không?
- Có hàm volatile hoặc side effect không?
- Có phụ thuộc iteration order của collection không?
- Parallel reduction có associative và thread-safe không?
- Rounding và precision có quy định không?
- Cùng policy/schema version có tái lập được không?
- Có lưu input snapshot và metadata cần cho replay không?

## 11. Ghi nhận quyết định và xử lý ngoại lệ

Design review không cần buộc mọi hệ thống phải có thứ tự, không NULL, không duplicate hoặc deterministic tuyệt đối. Có trường hợp bất kỳ thứ tự nào cũng hợp lệ, NULL là trạng thái nghiệp vụ, duplicate phải được giữ, hoặc solver được phép trả bất kỳ nghiệm tối ưu nào.

Điều bắt buộc là quyết định đó phải được nêu rõ:

- **Assumption:** điều đang được giả định.
- **Contract:** hành vi hệ thống cam kết.
- **Rationale:** lý do nghiệp vụ hoặc kỹ thuật.
- **Evidence:** test, constraint, schema hoặc tài liệu chứng minh.
- **Owner:** người chịu trách nhiệm khi giả định thay đổi.
- **Migration impact:** consumer hoặc dữ liệu cũ bị ảnh hưởng ra sao.

Ví dụ:

~~~text
Assumption:
    Order result may contain multiple rows per customer.

Contract:
    One row represents one order; duplicate customer_id is valid.

Evidence:
    order_id is unique; repository integration test covers two orders
    for the same customer.

Migration impact:
    Consumers must not use customer_id as a unique row key.
~~~

Ghi rõ giả định giúp người review sau này biết một hành vi là chủ ý hay chỉ là hệ quả tình cờ của implementation.

## 12. Quy trình design review

Một buổi review có thể đi theo trình tự:

1. Xác định output và side effect mà consumer quan sát.
2. Liệt kê nguồn dữ liệu và kiểu dữ liệu có thể thiếu.
3. Xác định identity và semantics của duplicate.
4. Chỉ rõ ordering contract và tie-breaker.
5. Liệt kê nguồn nondeterminism như clock, random, external data và parallelism.
6. Kiểm tra optimizer hoặc runtime có thể đổi thứ tự thực thi không.
7. Xác định invariant phải giữ sau mọi phép biến đổi.
8. Thiết kế test dữ liệu biên và test so sánh kết quả.
9. Ghi quyết định, owner và version.
10. Đánh giá tác động khi schema, engine hoặc policy thay đổi.

## 13. Những lỗi review thường gặp

**Giả định thứ tự từ source hoặc thứ tự vật lý.** SQL và engine khai báo có thể chọn kế hoạch khác.

**Dùng ORDER BY trên khóa không duy nhất rồi cho rằng kết quả ổn định.** Các hàng hòa có thể đổi vị trí.

**Coi NULL là false hoặc zero.** SQL có UNKNOWN và domain có thể cần phân biệt trạng thái chưa biết.

**Dùng COALESCE để che mọi NULL.** Có thể biến “chưa biết” thành “không có”.

**Dùng DISTINCT để sửa join.** Có thể che cardinality sai và làm mất duplicate hợp lệ.

**Dùng equals/hashCode không theo business identity.** Stream distinct hoặc Set có thể gộp nhầm entity.

**Dựa vào thứ tự solver hoặc findAny.** Nhiều nghiệm hợp lệ không có nghĩa nghiệm đầu tiên là ưu tiên nghiệp vụ.

**Chạy parallel với side effect.** Thứ tự và số lần thực thi có thể thay đổi.

**So sánh kết quả như set khi multiplicity có ý nghĩa.** Test có thể bỏ qua lỗi duplicate.

**Không lưu version hoặc input snapshot.** Không thể tái lập quyết định lịch sử sau khi policy hoặc default đổi.

## 14. Nhìn theo lập trình khai báo

Lập trình khai báo cho phép engine chọn cách thực thi và tối ưu dựa trên đặc tả. Để quyền tự do đó không làm thay đổi hành vi mà consumer dựa vào, đặc tả cần nói rõ những gì có ý nghĩa: thứ tự, giá trị thiếu, multiplicity và mức độ xác định.

SQL thường không bảo đảm thứ tự nếu thiếu ORDER BY và thường giữ duplicate theo bag semantics. Java Stream có encounter order tùy nguồn và operation; parallel execution không bảo đảm thứ tự side effect. Logic/constraint có thể có nhiều nghiệm và cần objective hoặc tie-breaker nếu ứng dụng quan sát nghiệm cụ thể. NULL, absent và unbound variable cũng là các trạng thái khác nhau tùy mô hình.

Review tốt không cố ép mọi công nghệ có cùng semantics. Nó xác định semantics của từng lớp, viết rõ điểm chuyển đổi giữa chúng và kiểm thử những trường hợp mà giả định ngầm dễ bị phá vỡ.

## 15. Kết luận

Thứ tự, NULL, duplicate và determinism là một phần của hợp đồng thiết kế, không phải chi tiết có thể để runtime tự quyết nếu người dùng quan sát được kết quả. Hãy quy định thứ tự và tie-breaker khi cần; phân biệt NULL, absent và unknown; xác định duplicate theo identity; và nêu rõ những nguồn khiến kết quả thay đổi giữa các lần chạy.

Khi các giả định được ghi thành contract, gắn với test dữ liệu biên và lưu cùng version của schema/policy, engine có thể tự do tối ưu những gì không ảnh hưởng semantics. Đó là cách giữ lợi ích của lập trình khai báo mà vẫn có kết quả dễ giải thích, kiểm thử và tái lập.
