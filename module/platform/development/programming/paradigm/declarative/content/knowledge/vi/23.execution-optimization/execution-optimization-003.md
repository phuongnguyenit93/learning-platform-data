# Loại bỏ dữ liệu hoặc phép tính không cần thiết

Một đặc tả khai báo mô tả kết quả cần có, còn executor lựa chọn cách tạo ra kết quả đó. Vì engine biết cấu trúc phép tính và quan hệ phụ thuộc, nó có thể nhận ra một phần dữ liệu hoặc một phép tính không ảnh hưởng đến kết quả cuối cùng. Loại bỏ phần không cần thiết giúp giảm số hàng phải đọc, số cột phải truyền, số phép toán phải thực hiện, lượng bộ nhớ cần giữ và công việc phải phân phối giữa các worker.

Các kỹ thuật thường gặp gồm lọc dữ liệu sớm (*predicate pushdown*), chỉ đọc cột được dùng (*projection pruning*), bỏ nhánh không thể tạo kết quả (*dead branch elimination*), tính trước biểu thức hằng (*constant folding*), tránh tính lặp (*common subexpression elimination*), dừng sớm khi đã đủ kết quả (*short-circuit evaluation*) và cắt bỏ partition không liên quan (*partition pruning*).

Tối ưu chỉ đúng khi bảo toàn semantics. Một phép tính có vẻ không ảnh hưởng giá trị cuối vẫn có thể tạo exception, I/O, audit event hoặc thay đổi trạng thái. Một filter đẩy qua outer join có thể làm thay đổi kết quả `NULL`; bỏ một biểu thức không thuần có thể làm mất side effect. Vì vậy, engine cần biết kiểu, quan hệ dữ liệu, thứ tự được bảo đảm và effect của biểu thức trước khi loại bỏ hay di chuyển công việc.

## 1. Vì sao loại bỏ công việc không cần thiết?

Giả sử một báo cáo chỉ cần mã đơn hàng và tổng tiền của các đơn đã thanh toán. Nguồn `orders` có hàng chục triệu bản ghi và nhiều cột, nhưng kết quả chỉ dùng hai cột và một phần nhỏ số hàng.

Nếu engine đọc toàn bộ bảng, truyền mọi cột, rồi mới lọc và bỏ các trường thừa, nó thực hiện nhiều công việc hơn mức cần thiết. Nếu engine có thể áp dụng điều kiện gần nguồn dữ liệu và chỉ lấy cột cần dùng, chi phí có thể giảm đáng kể.

Lợi ích có thể xuất hiện ở nhiều tầng:

- **Storage:** ít page, row group hoặc partition được đọc hơn.
- **Network:** ít byte được truyền giữa database, worker hoặc service.
- **CPU:** ít biểu thức, phép so sánh, deserialize và conversion hơn.
- **Memory:** ít hàng/cột trung gian phải giữ.
- **Concurrency:** giảm thời gian chiếm worker, connection và lock.
- **Energy/cost:** giảm tài nguyên tiêu thụ và chi phí xử lý.

Không phải tối ưu nào cũng làm giảm mọi loại chi phí. Ví dụ một index scan có thể đọc ít page hơn nhưng phát sinh random I/O; materialize kết quả trung gian có thể tốn bộ nhớ nhưng giúp tránh tính lại. Cần dựa vào dữ liệu và execution plan để đánh giá.

## 2. Nhìn đặc tả như một đồ thị phụ thuộc

Executor có thể biểu diễn chương trình thành DAG hoặc expression tree. Node là nguồn dữ liệu, phép lọc, phép chiếu, phép kết hợp, phép tính hoặc output; cạnh cho biết node nào cần kết quả của node nào.

Ví dụ pipeline:

```mermaid
flowchart TD
    A[Scan orders] --> B[Filter status = PAID]
    B --> C[Compute total with tax]
    C --> D[Sort by createdAt]
    D --> E[Take first 20]
    E --> F[Project orderId and total]
```

Nếu output chỉ dùng `orderId` và `total`, engine có thể không cần giữ các cột khác. Nếu điều kiện lọc có thể được áp dụng tại storage, nó có thể giảm số hàng trước khi truyền lên. Nếu `total` chỉ cần tính cho 20 hàng đầu sau khi sắp xếp, engine có thể trì hoãn phép tính trong một số trường hợp, nhưng chỉ khi phép tính không ảnh hưởng đến sort hoặc điều kiện chọn hàng.

### 2.1. Logical plan và physical plan

Logical plan mô tả phép toán và quan hệ dữ liệu, ví dụ `Filter(Project(Scan))`. Physical plan chọn cách triển khai cụ thể như index scan, sequential scan, hash join, sort hoặc vectorized operator.

Các phép loại bỏ thường bắt đầu ở logical plan vì engine có thể chứng minh một node không cần thiết mà chưa phải chọn thiết bị hay thuật toán cụ thể. Sau đó physical planner quyết định cách thực hiện phần còn lại.

### 2.2. Phân biệt tối ưu logic và tối ưu vật lý

Loại một cột không được dùng là tối ưu logic. Chọn index thay vì full table scan là lựa chọn vật lý. Hai việc có thể phối hợp: projection pruning làm row nhỏ hơn, khiến một physical operator trở nên rẻ hơn.

## 3. Điều kiện tiên quyết: biết chính xác điều gì được quan sát

Muốn loại bỏ một phép tính, engine phải biết nó không ảnh hưởng đến kết quả quan sát được. Điều đó phụ thuộc vào hợp đồng ngôn ngữ và effect của biểu thức.

Một biểu thức thường dễ tối ưu nếu nó:

- Thuần (*pure*): không đọc/ghi trạng thái bên ngoài và không tạo side effect.
- Xác định (*deterministic*): cùng input cho cùng kết quả theo semantics.
- Có kiểu và miền giá trị rõ.
- Không có exception quan sát được hoặc engine có quy tắc xử lý exception rõ.
- Không phụ thuộc thứ tự đánh giá trừ khi thứ tự đó được bảo toàn.

Ví dụ `price * quantity` với hai số hợp lệ thường có thể được tính khi cần. Một lời gọi `sendAuditEvent()` không thể bị bỏ chỉ vì giá trị trả về không được dùng. Một lời gọi `currentTime()` hoặc `random()` có thể cho kết quả khác giữa các lần đánh giá; gộp hoặc tính trước nó có thể làm đổi semantics.

### 3.1. Pure expression và effectful expression

Một DSL có thể gắn effect metadata cho node:

```text
Expression: order.total * taxRate
Effects: pure
Deterministic: true

Expression: paymentGateway.charge(order.id)
Effects: network.write, external-state-change
Deterministic: false
```

Optimizer có thể di chuyển, gộp hoặc loại biểu thức thuần khi luật biến đổi hợp lệ. Với biểu thức có effect, nó phải giữ số lần gọi và thứ tự theo hợp đồng, hoặc từ chối phép biến đổi.

### 3.2. Exception cũng là một phần semantics

Nếu `1 / denominator` có thể ném lỗi khi denominator bằng 0, loại bỏ biểu thức đó có thể làm một chương trình trước đây lỗi trở thành thành công. Ngược lại, di chuyển biểu thức lên trước filter có thể khiến lỗi xuất hiện ở hàng mà trước đó không được đánh giá.

Một optimizer chỉ được coi exception là không quan sát được nếu language contract cho phép hoặc chứng minh biểu thức không thể lỗi trong miền input đã xác thực.

## 4. Predicate pushdown: lọc càng gần nguồn dữ liệu càng tốt

Predicate pushdown di chuyển điều kiện lọc xuống gần nơi dữ liệu được đọc. Nếu database hoặc storage engine có thể thực hiện filter, ít hàng phải đi qua các operator phía trên.

Truy vấn ban đầu:

```sql
SELECT order_id, total
FROM orders
WHERE status = 'PAID'
  AND created_at >= DATE '2026-01-01';
```

Một logical plan có thể là:

```text
Project(order_id, total)
  Filter(status = 'PAID' AND created_at >= ...)
    Scan(orders)
```

Database có thể kết hợp predicate vào scan, dùng index hoặc partition metadata để bỏ qua phần dữ liệu không phù hợp. Trong plan thực tế, `Filter` có thể được hấp thụ vào `Index Scan` hoặc `Table Scan`.

### 4.1. Lọc trước khi join

Giả sử chỉ cần đơn hàng đã thanh toán của khách hàng đang hoạt động. Có thể lọc từng nguồn trước khi join nếu phép biến đổi bảo toàn semantics:

```sql
SELECT o.order_id, c.name
FROM orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.status = 'PAID'
  AND c.active = TRUE;
```

Logical plan tương đương có thể là:

```text
Join(o.customer_id = c.id)
  Filter(o.status = 'PAID')
    Scan(orders)
  Filter(c.active = TRUE)
    Scan(customers)
```

Nếu filter giảm số hàng trước join, hash table hoặc nested-loop work có thể giảm. Optimizer có thể ước lượng selectivity để quyết định thứ tự và vị trí filter.

### 4.2. Predicate pushdown qua projection

Nếu projection chỉ đổi tên hoặc chọn cột và predicate vẫn tham chiếu được cột nguồn, engine có thể đẩy filter xuống dưới projection bằng cách ánh xạ biểu thức về input. Nếu projection tạo biểu thức có semantics khác, cần kiểm tra khả năng tương đương trước khi đẩy.

### 4.3. Không phải filter nào cũng đẩy được

Filter có thể không đẩy xuống nếu:

- Nó phụ thuộc kết quả aggregate hoặc window ở phía trên.
- Nó dùng function chỉ tồn tại ở tầng application.
- Nó có side effect hoặc không xác định.
- Nó thay đổi semantics khi đổi thứ tự.
- Storage connector không hỗ trợ operator hoặc kiểu dữ liệu cần thiết.

Trong trường hợp connector chỉ hỗ trợ một phần predicate, engine có thể push phần được hỗ trợ xuống nguồn rồi giữ residual filter ở phía trên. Kết quả vẫn phải được kiểm tra bằng điều kiện đầy đủ.

## 5. Cẩn thận với outer join và NULL khi đẩy predicate

Predicate pushdown qua inner join thường dễ chứng minh hơn outer join. Với `LEFT JOIN`, điều kiện ở `WHERE` có thể loại các hàng không có match sau khi chúng được mở rộng thành `NULL`.

Ví dụ:

```sql
SELECT c.id, o.order_id
FROM customers c
LEFT JOIN orders o ON o.customer_id = c.id
WHERE o.status = 'PAID';
```

Điều kiện `o.status = 'PAID'` trong `WHERE` loại hàng mà `o.status` là `NULL`. Kết quả vì thế không giữ khách hàng không có đơn hàng phù hợp; về mặt kết quả, truy vấn có đặc tính gần với inner join đối với điều kiện này.

Nếu chuyển predicate vào `ON`:

```sql
SELECT c.id, o.order_id
FROM customers c
LEFT JOIN orders o
  ON o.customer_id = c.id
 AND o.status = 'PAID';
```

khách hàng không có đơn đã thanh toán vẫn xuất hiện với các cột `o` là `NULL`. Hai truy vấn không tương đương.

Optimizer cần xét null-rejecting predicate, join type và vị trí điều kiện. Không được di chuyển predicate qua outer join chỉ dựa trên tên cột hoặc hình thức cú pháp.

## 6. Projection pruning: chỉ giữ cột thực sự cần

Projection pruning loại các cột không được dùng ở những operator phía sau. Nếu query chỉ trả `order_id` và `total`, engine có thể không đọc `customer_note`, `internal_blob`, `shipping_address` hoặc các cột lớn khác.

Ví dụ:

```sql
SELECT order_id, total
FROM orders
WHERE status = 'PAID';
```

Các cột cần thiết cho phép tính là:

- `order_id` và `total` để tạo output.
- `status` để đánh giá predicate.

Các cột khác có thể bị loại khỏi scan nếu không có tác dụng phụ hoặc ràng buộc đặc biệt.

### 6.1. Cột trung gian vẫn có thể cần

Không phải cột nào không xuất hiện trong `SELECT` cũng có thể bỏ. Cột có thể được dùng trong:

- `WHERE`, `JOIN`, `GROUP BY`, `HAVING`.
- `ORDER BY`, window partition hoặc frame.
- Expression tạo cột output.
- Constraint hoặc policy kiểm soát truy cập.
- Operator phía sau chưa được loại khỏi plan.

Optimizer phải tính tập cột cần xuyên toàn DAG, không chỉ nhìn projection cuối.

### 6.2. Nested field pruning

Với JSON, struct hoặc record lồng nhau, engine có thể chỉ đọc `customer.address.city` thay vì toàn bộ object `customer`. Điều này hữu ích khi field lớn hoặc nằm trong columnar format có thể đọc riêng.

### 6.3. Projection pruning qua join

Nếu output không dùng bất kỳ field nào của một phía join, chưa chắc có thể loại phía đó: join có thể làm thay đổi số lượng hàng hoặc loại hàng. Chỉ khi chứng minh join không ảnh hưởng cardinality/semantics, hoặc có constraint đảm bảo quan hệ phù hợp, mới có thể loại bỏ.

## 7. Dead branch elimination: bỏ nhánh không thể ảnh hưởng kết quả

Dead branch elimination loại node hoặc nhánh không thể đóng góp vào output theo semantics của chương trình.

Ví dụ DSL:

```text
if false {
  expensiveQuery()
} else {
  return 42
}
```

Nếu điều kiện là literal `false`, nhánh đầu có thể bị loại mà không chạy `expensiveQuery()`, với điều kiện DSL định nghĩa nhánh không được đánh giá và không có hiệu ứng compile-time bắt buộc.

Một ví dụ khác là query có predicate mâu thuẫn:

```text
where age > 100 and age < 0
```

Nếu miền kiểu và semantics so sánh cho phép chứng minh điều kiện luôn false, optimizer có thể thay query bằng empty relation mà không scan nguồn.

### 7.1. Unreachable rule hoặc branch

Trong rule engine, một rule có điều kiện không thể thỏa dưới constraint đã biết có thể được loại khỏi execution plan. Tuy nhiên, nếu engine có semantics audit “rule nào đã được đánh giá”, việc bỏ rule có thể thay đổi audit output; effect đó cần được mô hình hóa.

### 7.2. Không loại nhánh chỉ vì thống kê nói ít khả năng xảy ra

Statistics chỉ giúp ước lượng xác suất, không chứng minh nhánh không thể xảy ra. Có thể chọn plan ít tốn kém dựa trên thống kê, nhưng không được bỏ nhánh có khả năng hợp lệ chỉ vì xác suất thấp.

## 8. Constant folding: tính trước biểu thức hằng

Constant folding tính biểu thức chỉ phụ thuộc literal hoặc giá trị hằng đã biết trong compilation context.

Ví dụ:

```text
where total > (100 * 2)
```

có thể được chuẩn hóa thành:

```text
where total > 200
```

Điều này giảm công việc ở runtime và có thể giúp optimizer nhận ra range predicate hoặc partition pruning.

### 8.1. Phải dùng đúng arithmetic semantics

Không được tính trước bằng kiểu số khác với kiểu executor. Ví dụ integer overflow có thể wrap, ném exception hoặc được kiểm tra tùy ngôn ngữ; decimal có precision/scale và rounding; floating-point có NaN, signed zero và sai số.

Nếu compile-time evaluator dùng số học arbitrary precision còn runtime dùng signed 32-bit, kết quả constant folding có thể khác. Hãy dùng cùng semantics hoặc từ chối fold khi không chứng minh được.

### 8.2. Constant không đồng nghĩa immutable runtime value

`CURRENT_TIMESTAMP`, `random()` hoặc `environment.lookup("region")` có thể trông như không nhận đối số nhưng không nhất thiết là compile-time constant. Chúng phụ thuộc thời gian, random state hoặc môi trường. Chỉ fold khi language contract xác định chúng là constant trong đúng execution scope.

### 8.3. Constant propagation

Nếu một biến được gán giá trị hằng và không bị thay đổi, optimizer có thể thay reference bằng literal:

```text
let region = "APAC"
filter(order.region == region)
```

thành:

```text
filter(order.region == "APAC")
```

Với mutable variable, capture-by-reference hoặc runtime parameter, việc thay thế cần được xem xét cẩn thận.

## 9. Common subexpression elimination: không tính lại cùng biểu thức

Nếu cùng một biểu thức thuần xuất hiện nhiều lần, engine có thể tính một lần rồi tái sử dụng:

```text
discounted = total * discountRate
taxable = total * discountRate + shipping
display = total * discountRate
```

Phần `total * discountRate` có thể được tính một lần và dùng ở nhiều node.

### 9.1. Điều kiện để gộp biểu thức

Các biểu thức chỉ có thể được gộp nếu:

- Cùng cấu trúc và cùng binding của mọi symbol.
- Cùng kiểu, precision và semantics.
- Không có side effect.
- Deterministic trong phạm vi tái sử dụng.
- Không phụ thuộc trạng thái có thể thay đổi giữa hai lần đánh giá.
- Việc gộp không làm đổi exception hoặc timing semantics được quan sát.

Ví dụ hai lời gọi `random()` không thể tự động gộp thành một giá trị duy nhất. Hai lời gọi `readCurrentBalance()` có thể trả kết quả khác nếu trạng thái thay đổi giữa lần gọi.

### 9.2. Scope của kết quả được memoize

Giá trị trung gian có thể được lưu trong một row, một query, một batch, một request hoặc toàn process. Phạm vi càng rộng, càng cần chứng minh input và context không đổi. Không được cache kết quả phụ thuộc tenant hoặc authorization rồi chia sẻ giữa caller khác.

## 10. Short-circuit evaluation và dừng sớm

Với biểu thức logic, engine có thể không đánh giá vế sau nếu vế trước đã quyết định kết quả.

Ví dụ:

```text
isAuthenticated(user) and hasPermission(user, resource)
```

Nếu vế đầu false và DSL dùng short-circuit `and`, vế sau không cần đánh giá. Điều này có thể tiết kiệm công việc và tránh truy cập resource không cần thiết.

Với `or`, nếu vế đầu true, vế sau có thể không cần chạy.

### 10.1. Short-circuit là semantics, không chỉ là tối ưu

Nếu vế sau có thể ném exception hoặc side effect, short-circuit quyết định chúng có xảy ra hay không. DSL phải công bố thứ tự đánh giá và short-circuit behavior. Optimizer không được đổi thứ tự các biểu thức có effect chỉ để giảm số lần đánh giá.

### 10.2. SQL three-valued logic

SQL có `TRUE`, `FALSE` và `UNKNOWN` do `NULL`. Các luật rút gọn boolean phải tuân theo three-valued logic, không được áp dụng máy móc luật Boolean hai giá trị.

Ví dụ `NULL = 5` cho `UNKNOWN`; `NOT UNKNOWN` vẫn là `UNKNOWN`. Optimizer phải giữ semantics này khi rút gọn predicate.

## 11. Limit pushdown và top-N optimization

Nếu chỉ cần 20 kết quả đầu theo một thứ tự xác định, engine có thể dùng top-N operator thay vì sort toàn bộ rồi mới lấy 20.

```sql
SELECT order_id, created_at
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

Một top-N operator có thể giữ một heap nhỏ gồm 20 hàng tốt nhất trong lúc scan, thay vì materialize và sort mọi hàng phù hợp.

### 11.1. Limit không thể đẩy qua mọi operator

Đẩy `LIMIT` xuống dưới join, aggregate, distinct hoặc sort có thể làm đổi tập kết quả. Ví dụ limit 20 đơn hàng trước join với customer không tương đương limit 20 sau join nếu join có thể loại hoặc nhân bản hàng.

### 11.2. Ordering phải xác định nếu cần kết quả ổn định

`ORDER BY created_at DESC` có thể có nhiều hàng trùng timestamp. Nếu cần top 20 ổn định, thêm tie-breaker duy nhất như `order_id`. Nếu không có ordering đủ xác định, “20 hàng đầu” có thể khác giữa các lần chạy và executor.

### 11.3. Limit pushdown trong phân tán

Mỗi partition có thể giữ top 20 local, rồi coordinator hợp nhất và chọn top 20 global. Đây là tối ưu hợp lệ cho top-N nếu comparator và tie-breaking nhất quán. Chỉ lấy 20 hàng đầu ở một partition rồi bỏ các partition khác là sai.

## 12. Partition pruning và constraint propagation

Partition pruning bỏ qua partition chắc chắn không chứa dữ liệu thỏa predicate.

Ví dụ bảng partition theo ngày:

```sql
SELECT order_id, total
FROM orders
WHERE order_date >= DATE '2026-03-01'
  AND order_date < DATE '2026-04-01';
```

Nếu partition metadata cho biết mỗi partition chứa một khoảng ngày, engine chỉ cần mở các partition giao với tháng 3. Nó không phải đọc partition của tháng khác.

### 12.1. Static và dynamic pruning

- **Static pruning:** predicate có giá trị hằng tại planning time, engine xác định partition cần đọc trước khi chạy.
- **Dynamic pruning:** giá trị lọc chỉ biết khi chạy, ví dụ key từ phía build của hash join; engine loại partition sau khi nhận giá trị runtime.

### 12.2. Constraint propagation

Nếu điều kiện cho biết `order_date` nằm trong tháng 3 và schema/constraint cho biết `year = 2026`, optimizer có thể suy ra giới hạn cho partition hoặc filter liên quan. Các suy luận phải dựa trên constraint đáng tin cậy, không phải dữ liệu mẫu có thể sai.

### 12.3. Partition pruning không thay thế row-level predicate

Pruning chỉ loại partition không thể có kết quả. Những partition còn lại vẫn cần filter ở mức row nếu điều kiện chưa được chứng minh cho toàn partition.

## 13. Join elimination: khi nào có thể bỏ một phép join?

Một join có thể không cần thiết nếu nó không đóng góp cột, không thay đổi cardinality và không tạo hiệu ứng quan sát được. Nhưng chỉ việc không chọn cột từ bảng bên phải chưa đủ để loại join.

Ví dụ nếu `orders.customer_id` có foreign key bắt buộc tham chiếu `customers.id`, và `customers.id` là unique, một inner join chỉ dùng để xác nhận tồn tại có thể được loại trong một số trường hợp nếu constraint được bảo đảm và không có row filtering bổ sung.

Ngược lại:

- Nếu foreign key không được enforce, join có thể loại các order mồ côi.
- Nếu phía join có nhiều match, join có thể nhân bản hàng.
- Nếu predicate hoặc policy dùng field phía đó, join vẫn cần.
- Nếu join gọi function có effect hoặc tham gia security policy, không thể bỏ tùy tiện.

Join elimination cần chứng minh từ uniqueness, referential integrity, nullability và semantics của join.

## 14. Loại dữ liệu không cần trong các pipeline khác SQL

Nguyên tắc loại bỏ dữ liệu không cần thiết áp dụng cho nhiều mô hình khai báo.

### 14.1. Java Stream

```java
long count = orders.stream()
    .filter(Order::isPaid)
    .map(Order::total)
    .filter(total -> total.signum() > 0)
    .count();
```

Stream intermediate operations thường lazy. Pipeline chỉ cần duyệt đến terminal operation. Tuy nhiên, việc đổi thứ tự `filter` và `map` chỉ an toàn nếu phép map thuần, không ném lỗi quan sát được và kết quả filter tương đương.

Nếu terminal operation chỉ là `count`, một số pipeline có thể được tối ưu theo đặc tính source/operation. Không được dựa vào việc `peek` hoặc side effect trong intermediate operation chắc chắn chạy cho từng phần tử; Stream API cho phép implementation bỏ qua một số behavioral parameter khi kết quả vẫn đúng theo đặc tả terminal operation.

### 14.2. Logic/rule engine

Rule engine có thể loại rule không thể kích hoạt dựa trên fact schema, điều kiện mâu thuẫn hoặc dependency analysis. Nếu engine phải ghi audit mỗi khi rule được xem xét, việc loại rule cần giữ semantics audit hoặc ghi nhận bằng cơ chế khác.

### 14.3. Constraint solver

Solver có thể đơn giản hóa constraint hằng, loại biến không ảnh hưởng objective và phát hiện hệ ràng buộc vô nghiệm sớm. Tuy nhiên, cần phân biệt chứng minh `UNSAT` với timeout hoặc trạng thái `UNKNOWN`; không thể loại nhánh chỉ vì solver chưa tìm được nghiệm.

### 14.4. Desired-state configuration

Reconciler có thể bỏ qua resource không thay đổi bằng cách so sánh desired state với observed state. Có thể bỏ thao tác apply nếu digest/version giống nhau. Nhưng cần xét field được quản lý bởi controller khác, defaulting của API server và drift detection; một field không xuất hiện trong manifest không nhất thiết có nghĩa là không cần quản lý.

## 15. Dead code và dead data trong DSL

Dead code là biểu thức hoặc rule không thể được gọi/quan sát theo control flow và dependency graph. Dead data là trường hoặc giá trị trung gian không ảnh hưởng output, predicate, effect hay audit contract.

Ví dụ:

```text
let subtotal = order.total
let unusedLabel = "internal"
let tax = subtotal * taxRate
return tax
```

Nếu `unusedLabel` không được tham chiếu và declaration không có effect, compiler có thể bỏ declaration đó. Nếu việc khởi tạo `unusedLabel` gọi function có side effect hoặc có thể ném exception, không thể bỏ chỉ dựa trên việc giá trị không được dùng.

### 15.1. Liveness analysis

Compiler có thể phân tích biến nào còn “sống” vì giá trị của nó sẽ được dùng trên đường đi tới output. Assignment không bao giờ được đọc có thể bị loại nếu việc tính toán RHS không có effect cần giữ.

### 15.2. Dead store elimination

Nếu một biến được gán hai lần mà giá trị lần đầu không được đọc trước lần gán thứ hai, lần gán đầu có thể bị bỏ nếu RHS thuần và không có exception/effect quan sát được.

### 15.3. Unreachable code

Nhánh sau `return` không thể được thực thi trong control flow tuần tự thông thường. Tuy nhiên, trong DSL workflow hoặc rule engine, node có thể có trigger riêng; chỉ được loại khi graph và semantics chứng minh nó thực sự không thể được kích hoạt.

## 16. Operator fusion và tránh vật liệu hóa trung gian

Một pipeline có thể tạo nhiều collection trung gian:

```text
source
  -> filter
  -> map
  -> filter
  -> project
```

Nếu mỗi bước tạo một danh sách mới, engine phải cấp phát và đọc/ghi nhiều lần. Operator fusion kết hợp các bước thành một vòng lặp hoặc operator pipeline để xử lý mỗi phần tử một lần.

Ví dụ logic tương đương:

```java
for (Order order : orders) {
    if (!order.isPaid()) continue;

    Money total = order.total();
    if (total.signum() <= 0) continue;

    output.add(new OrderSummary(order.id(), total));
}
```

Đây là hình dạng thực thi minh họa cho pipeline khai báo. Fusion có thể giảm allocation và memory traffic, nhưng phải giữ semantics về exception, ordering, cancellation và side effect.

### 16.1. Fusion không phải lúc nào cũng tốt

Materialization đôi khi hữu ích nếu kết quả trung gian được dùng nhiều lần, cần spill ra disk, tạo checkpoint hoặc tách stage phân tán. Fusion có thể làm code khó tối ưu hơn hoặc giữ tài nguyên lâu hơn. Optimizer cần cân bằng chi phí, không áp dụng fusion như luật tuyệt đối.

## 17. Cắt bớt dữ liệu truyền qua ranh giới phân tán

Trong distributed execution, dữ liệu đi qua network thường đắt hơn thao tác trong một worker. Có thể:

- Đẩy filter xuống worker gần dữ liệu.
- Chỉ truyền cột cần cho bước sau.
- Partial aggregate ở worker rồi merge kết quả.
- Dùng runtime filter để bỏ dữ liệu không khớp join key.
- Giới hạn top-N local trước khi merge global theo thuật toán đúng.

Ví dụ tổng doanh thu theo region có thể tính partial sum ở từng partition rồi gửi các cặp `(region, partialSum)` về coordinator thay vì gửi mọi order. Phép cộng có tính kết hợp và kết quả được định nghĩa phù hợp thì partial aggregation giữ semantics.

Với floating-point, thứ tự cộng có thể làm thay đổi sai số. Nếu yêu cầu bitwise deterministic, cần quy định reduction order hoặc dùng số học phù hợp.

## 18. Optimizer cần statistics nhưng không được nhầm estimate với chứng minh

Statistics như row count, distinct value count, null fraction, histogram và partition metadata giúp optimizer chọn plan ít tốn kém. Chúng thường là ước lượng, có thể lỗi thời.

Phân biệt:

- **Proof/constraint:** chứng minh một giá trị hoặc nhánh không thể xảy ra theo schema/constraint được enforce.
- **Estimate/statistics:** ước lượng số hàng hoặc selectivity để so sánh chi phí.

Estimate có thể khiến optimizer chọn hash join thay vì nested loop, nhưng không được dùng để bỏ dữ liệu có khả năng hợp lệ. Nếu statistics sai, query vẫn phải trả kết quả đúng; chỉ hiệu năng có thể kém.

### 18.1. Statistics stale

Sau khi dữ liệu thay đổi lớn, histogram hoặc row count cũ có thể dẫn tới cardinality estimate sai. Cần cơ chế analyze/refresh statistics và theo dõi chênh lệch estimated rows với actual rows.

### 18.2. Adaptive optimization

Một số engine điều chỉnh plan khi chạy dựa trên cardinality thực tế. Adaptive plan có thể đổi join strategy hoặc bật dynamic pruning. Mọi thay đổi vẫn phải giữ semantics và tôn trọng effect/transaction contract.

## 19. Explain plan: xác minh dữ liệu và phép tính đã bị loại

Không nên đánh giá tối ưu chỉ qua SQL hoặc DSL source. Hãy xem logical/physical plan để biết engine đã áp dụng điều gì.

Các câu hỏi hữu ích:

- Predicate có được push xuống scan không?
- Cột nào thực sự được đọc?
- Có partition nào bị loại không?
- Join có được loại hoặc đổi thứ tự không?
- Có sort toàn bộ hay top-N?
- Intermediate data có được materialize hoặc spill không?
- Estimated rows và actual rows chênh lệch bao nhiêu?
- Operator nào chiếm nhiều thời gian hoặc đọc nhiều byte nhất?

Trong SQL, `EXPLAIN` thường cho biết plan mà không chạy query; `EXPLAIN ANALYZE` có thể thực sự chạy query và thu số liệu thực tế, vì vậy cần thận trọng với câu lệnh có tác dụng phụ hoặc query tốn tài nguyên. Cú pháp và semantics tùy DBMS.

## 20. Đo lường lợi ích và regression

So sánh trước/sau tối ưu trên cùng dữ liệu và môi trường:

| Chỉ số | Ý nghĩa |
|---|---|
| Rows scanned | Số hàng nguồn được đọc |
| Rows emitted | Số hàng đi qua operator |
| Bytes read/transferred | Lượng dữ liệu I/O hoặc network |
| CPU time | Thời gian xử lý CPU |
| Wall-clock latency | Thời gian hoàn tất quan sát từ caller |
| Peak memory | Bộ nhớ cao nhất |
| Spill bytes | Dữ liệu trung gian phải ghi ra storage |
| Allocations | Số/lượng cấp phát object hoặc buffer |
| Cache hit / remote calls | Tác động lên các dependency khác |

### 20.1. Dùng workload đại diện

Một query với dữ liệu nhỏ có thể không cho thấy lợi ích của predicate pushdown. Hãy dùng dữ liệu có phân bố, độ chọn lọc, skew, null và kích thước gần thực tế.

### 20.2. Kiểm tra correctness trước hiệu năng

So sánh output của plan tối ưu với plan tham chiếu trên cùng snapshot. Kiểm tra số hàng, nội dung, thứ tự nếu có cam kết, exception và side effect. Một plan nhanh nhưng bỏ nhầm hàng không phải tối ưu hợp lệ.

### 20.3. Regression guard

Có thể lưu plan shape hoặc ngưỡng metric cho workload quan trọng. Tránh khóa cứng mọi node physical plan nếu optimizer có thể chọn plan khác nhưng vẫn đúng và hiệu năng tương đương. Ưu tiên kiểm tra các đặc tính quan trọng như partition pruning, scan bytes hoặc latency budget.

## 21. Những trường hợp optimizer không được loại bỏ hoặc di chuyển

Hãy thận trọng với:

- Function có side effect như ghi audit, gửi message hoặc cập nhật trạng thái.
- Function không xác định như random hoặc thời gian hiện tại.
- Biểu thức có exception quan sát được.
- Truy cập dữ liệu có authorization hoặc row-level security.
- Biểu thức phụ thuộc thứ tự đánh giá.
- Outer join và predicate có liên quan đến `NULL`.
- Aggregate/window khi chưa chứng minh phép biến đổi tương đương.
- UDF có semantics hoặc effect chưa được khai báo.
- Approximate computation nếu caller yêu cầu exact result.
- Constraint/statistics không được enforce hoặc có thể stale.

Nếu không chứng minh được phép biến đổi an toàn, giữ nguyên biểu thức hoặc yêu cầu người dùng bật một semantics mode rõ ràng. Không nên giả định mọi function trong DSL đều thuần.

## 22. Kiểm thử các phép loại bỏ và pushdown

Một bộ test cần xác minh cả kết quả và việc executor thực sự tránh công việc.

| Kỹ thuật | Test correctness | Test hiệu quả |
|---|---|---|
| Predicate pushdown | Kết quả bằng plan không pushdown | Ít rows/bytes qua boundary hơn |
| Projection pruning | Output và predicate giữ nguyên | Ít cột/byte được đọc |
| Dead branch elimination | Không đổi kết quả và effect contract | Nhánh không được thực thi |
| Constant folding | Giá trị bằng runtime evaluation | Ít operator runtime hơn |
| Common subexpression elimination | Kết quả/exception tương đương | Pure expression được tính ít lần hơn |
| Short-circuit | Truth value và evaluation order đúng | Vế không cần thiết không được gọi |
| Limit/top-N pushdown | Tập top-N và tie-breaking đúng | Ít hàng sort/materialize hơn |
| Partition pruning | Không bỏ partition có hàng hợp lệ | Chỉ scan partition cần thiết |
| Join elimination | Cardinality và output không đổi | Join operator thực sự bị loại |
| Operator fusion | Kết quả, ordering và effect tương đương | Ít intermediate allocation hơn |

### 22.1. Test biên semantics

Bao gồm `NULL`, empty input, duplicate key, overflow, division by zero, timezone, tie trong sort, outer join không match, function không thuần và lỗi giữa pipeline.

### 22.2. Test plan và test kết quả

Test kết quả xác minh semantics. Test plan xác minh optimizer đã áp dụng một chiến lược mong đợi. Hai loại test bổ sung cho nhau: plan shape có thể đổi giữa các version, còn output correctness là yêu cầu bắt buộc.

### 22.3. Differential testing

Chạy cùng đặc tả qua interpreter tham chiếu hoặc plan không tối ưu và plan tối ưu, rồi so sánh kết quả. Với hệ thống phân tán hoặc nhiều executor, differential test giúp phát hiện khác biệt về null, ordering, precision và function semantics.

## 23. Checklist loại bỏ dữ liệu và phép tính không cần thiết

1. Output thực sự cần những field nào?
2. Predicate nào có thể áp dụng gần nguồn dữ liệu hơn?
3. Có thể prune partition, row group hoặc index range nào không?
4. Cột trung gian nào cần cho filter, join, grouping, ordering và security policy?
5. Có nhánh nào được chứng minh không thể tạo kết quả không?
6. Có biểu thức hằng nào có thể fold theo đúng arithmetic semantics không?
7. Có pure subexpression nào lặp lại và có thể tính một lần không?
8. Short-circuit và thứ tự đánh giá có được ngôn ngữ bảo đảm không?
9. Limit/top-N có thể pushdown mà không đổi join, aggregate, distinct hoặc ordering không?
10. Join có thể loại dựa trên uniqueness và referential integrity được enforce không?
11. Có function nào không thuần, không xác định hoặc có thể ném exception không?
12. Predicate có thể di chuyển qua outer join mà vẫn giữ `NULL` semantics không?
13. Constraint dùng để loại dữ liệu có được bảo đảm ở runtime không?
14. Statistics chỉ đang giúp chọn plan hay bị dùng sai như proof?
15. Optimizer có giữ source mapping và diagnostic sau transform không?
16. Explain/actual metrics có xác nhận số hàng, cột và byte đã giảm không?
17. Output, exception và side effect có tương đương trước/sau tối ưu không?
18. Đã test dữ liệu rỗng, null, duplicate, skew, boundary và concurrency chưa?

Loại bỏ dữ liệu hoặc phép tính không cần thiết là cách executor giảm công việc mà vẫn giữ nguyên kết quả được đặc tả. Predicate pushdown, projection pruning, dead branch elimination, constant folding, common subexpression elimination, short-circuit, partition pruning và operator fusion hoạt động ở các tầng khác nhau của execution graph. Mọi phép biến đổi phải dựa trên semantics, kiểu, effect và constraint có thể tin cậy; statistics chỉ giúp chọn plan, không chứng minh dữ liệu có thể bị bỏ. Khi kết hợp validation, explain plan, đo lường và differential testing, hệ thống có thể xử lý ít dữ liệu hơn mà vẫn bảo toàn hành vi đã cam kết.
