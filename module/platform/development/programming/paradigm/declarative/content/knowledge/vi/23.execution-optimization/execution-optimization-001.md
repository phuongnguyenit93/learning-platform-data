# Phép biến đổi tương đương và nghĩa vụ bảo toàn kết quả

Trong lập trình khai báo, người viết mô tả dữ liệu cần lấy, điều kiện cần thỏa mãn hoặc trạng thái mong muốn. Engine có thể chọn kế hoạch thực thi khác với cách đặc tả được viết ra: đẩy phép lọc xuống nguồn, đổi thứ tự join, gộp các phép biến đổi, tính trước biểu thức, chạy các nhánh song song hoặc loại bỏ công việc không ảnh hưởng kết quả.

Những tối ưu này chỉ đúng khi phép biến đổi giữ nguyên ngữ nghĩa mà chương trình cam kết. Một truy vấn nhanh hơn nhưng làm mất dòng, đổi giá trị, thay đổi thứ tự đã cam kết, che giấu lỗi hoặc phát side effect khác là một triển khai sai. Vì vậy, mỗi phép biến đổi cần có một nghĩa vụ: chỉ áp dụng khi các điều kiện bảo toàn tương đương được đáp ứng.

Bài học này trình bày cách hiểu tương đương theo quan sát, các phép biến đổi đại số thường gặp trong SQL và Java Stream, những giới hạn do null, thứ tự, số học, lỗi và tác dụng phụ tạo ra, cùng cách chứng minh và kiểm thử tối ưu hóa.

## 1. Tối ưu hóa là thay đổi cách thực hiện, không đổi hợp đồng kết quả

Giả sử một đặc tả yêu cầu lấy các đơn hàng đã thanh toán có giá trị lớn hơn một ngưỡng, sau đó tính tổng theo khách hàng. Engine có thể:

- Lọc dữ liệu trước khi đưa vào bước tổng hợp.
- Chỉ đọc các cột cần thiết.
- Dùng index thay vì quét toàn bộ bảng.
- Đổi thứ tự join để giảm số dòng trung gian.
- Gộp nhiều phép biến đổi liên tiếp thành một vòng lặp.
- Chia dữ liệu thành nhiều partition để xử lý song song.

Đây là các thay đổi physical plan. Chúng được chấp nhận khi kết quả quan sát được vẫn phù hợp với đặc tả ban đầu.

```mermaid
flowchart TD
    A[Declarative specification] --> B[Logical plan]
    B --> C[Candidate rewrites]
    C --> D{Preserves semantics?}
    D -->|Yes| E[Cost and resource estimate]
    D -->|No| F[Reject rewrite]
    E --> G[Choose physical plan]
    G --> H[Execute]
```

Optimizer cần hai loại lý do khác nhau:

1. **Tính đúng:** phép biến đổi có bảo toàn semantics không?
2. **Tính có lợi:** kế hoạch mới có chi phí dự kiến thấp hơn không?

Một kế hoạch tương đương nhưng chậm hơn vẫn đúng, dù không phải lựa chọn tối ưu. Một kế hoạch nhanh nhưng không tương đương thì không được dùng.

## 2. Tương đương phải được định nghĩa theo những gì có thể quan sát

Hai chương trình không nhất thiết có cùng mã lệnh hoặc cùng số bước. Chúng tương đương nếu mọi quan sát thuộc hợp đồng đều giống nhau trong phạm vi điều kiện đã nêu.

Các quan sát có thể gồm:

- Giá trị trả về.
- Nội dung và số lần xuất hiện của từng phần tử trong kết quả.
- Thứ tự phần tử nếu thứ tự được bảo đảm.
- Lỗi hoặc ngoại lệ có thể quan sát.
- Thay đổi trạng thái, file, database hoặc hệ thống bên ngoài.
- Sự kiện được phát và thứ tự sự kiện nếu có hợp đồng ordering.
- Việc chương trình kết thúc hay không trong miền đầu vào được hỗ trợ.

Khái niệm này thường được gọi là **observational equivalence** (tương đương theo quan sát). Phạm vi quan sát phải được xác định trước. Ví dụ, nếu API chỉ cam kết trả về một tập kết quả không có thứ tự, thay đổi thứ tự nội bộ không làm vi phạm hợp đồng. Nếu API cam kết thứ tự theo `created_at`, đổi thứ tự đó là thay đổi semantics.

### 2.1. Tương đương giá trị và tương đương hành vi

Hai phép tính có thể trả cùng một con số nhưng không tương đương về hành vi:

```text
A: cập nhật số dư rồi ghi audit log
B: ghi audit log rồi cập nhật số dư
```

Giá trị cuối của số dư có thể giống nhau, nhưng log ghi nhận trạng thái tại thời điểm khác nhau. Nếu audit log là một phần của hợp đồng, thứ tự này có ý nghĩa.

Tương tự, hai truy vấn có thể trả cùng các giá trị nhưng khác số dòng do duplicate bị loại hoặc giữ lại. Cần so sánh đúng loại kết quả mà ngôn ngữ quy định.

### 2.2. Tương đương tuyệt đối và tương đương trong điều kiện

Một rewrite có thể chỉ đúng khi thỏa một số giả định:

- Biểu thức là thuần và không ném lỗi.
- Cột không chứa null.
- Hai quan hệ có khóa duy nhất.
- Không có thứ tự đầu ra được cam kết.
- Hàm tổng hợp có tính kết hợp.
- Connector hỗ trợ cùng semantics với engine.

Optimizer phải biết các giả định này có đúng hay không. Nếu không chứng minh được, nó cần giữ kế hoạch gốc hoặc chọn một rewrite an toàn hơn.

## 3. Phân biệt logical plan và physical plan

Logical plan biểu diễn ý nghĩa của đặc tả ở mức các phép toán: scan, filter, project, join, aggregate, sort. Physical plan mô tả cách thực hiện cụ thể: index scan, hash join, nested-loop join, hash aggregate, sort trên bộ nhớ hoặc sort ngoài bộ nhớ.

Ví dụ truy vấn:

```sql
SELECT customer_id, SUM(amount) AS total_amount
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
```

Logical plan khái quát:

```text
Aggregate by customer_id
        |
Filter status = 'PAID'
        |
Scan orders
```

Một physical plan có thể dùng index trên `status`, đọc các cột cần thiết rồi hash aggregate. Physical plan khác có thể quét bảng và dùng sort aggregate. Cả hai có thể thực hiện cùng logical query.

### 3.1. Tối ưu không nên phụ thuộc vào cách viết bề mặt

Hai truy vấn viết khác nhau có thể được chuẩn hóa thành cùng logical plan. Ngược lại, hai truy vấn trông gần giống có thể khác semantics do null, duplicate, thứ tự hoặc phạm vi outer join.

Optimizer nên dựa vào AST/logical plan có semantics rõ ràng thay vì áp dụng thay thế chuỗi văn bản đơn thuần.

### 3.2. Cost-based optimization đến sau kiểm tra tính đúng

Optimizer có thể ước lượng số dòng, độ rộng bản ghi, selectivity, chi phí I/O, CPU, memory và network. Những ước lượng đó giúp chọn giữa các kế hoạch tương đương.

Thống kê sai có thể khiến engine chọn kế hoạch chậm. Điều đó là vấn đề chất lượng tối ưu hóa; nó khác với rewrite sai semantics. Hai vấn đề cần được chẩn đoán riêng.

## 4. Đại số quan hệ cung cấp cơ sở cho nhiều phép rewrite

Các phép toán quan hệ như selection, projection, join và aggregation có quy tắc đại số. Optimizer có thể dùng các quy tắc đó để biến đổi logical plan.

Ký hiệu thường gặp:

- \(\sigma_p(R)\): chọn các dòng của quan hệ `R` thỏa predicate `p`.
- \(\pi_A(R)\): chiếu các cột trong tập `A`.
- \(R \bowtie_p S\): join hai quan hệ theo điều kiện `p`.
- \(R \cup S\): hợp hai quan hệ theo semantics tập hợp.

Trong SQL thực tế, cần nhớ rằng kết quả truy vấn thường có **bag/multiset semantics**: một dòng có thể xuất hiện nhiều lần. Đại số quan hệ cổ điển thường được trình bày theo set semantics, nên không phải mọi luật tập hợp đều chuyển thẳng sang SQL mà không xét duplicate.

## 5. Đẩy phép lọc xuống nguồn (predicate pushdown)

Predicate pushdown chuyển phép lọc gần nguồn dữ liệu hơn để giảm số dòng phải truyền qua các bước sau.

Trước:

```text
Project customer_id, amount
        |
Filter status = 'PAID'
        |
Scan orders
```

Sau:

```text
Project customer_id, amount
        |
Scan orders with predicate status = 'PAID'
```

Nếu connector có thể áp dụng predicate với cùng semantics, engine giảm lượng dữ liệu đọc hoặc truyền qua mạng.

### 5.1. Điều kiện để pushdown an toàn

- Predicate được đánh giá với cùng quy tắc null và kiểu dữ liệu.
- Connector và engine có semantics so sánh tương thích.
- Predicate không phụ thuộc side effect hoặc số lần gọi hàm.
- Việc đẩy predicate không làm thay đổi lỗi quan sát được theo hợp đồng.
- Nguồn dữ liệu áp dụng cùng collation, timezone và conversion rules liên quan.

### 5.2. Khác biệt collation có thể làm sai kết quả

Giả sử engine so sánh chuỗi phân biệt hoa/thường nhưng database nguồn dùng collation không phân biệt hoa/thường. Predicate `name = 'An'` có thể trả kết quả khác ở hai nơi.

Nếu engine đẩy predicate xuống database mà không kiểm tra collation, kết quả có thể thay đổi. Cách xử lý là chỉ pushdown khi semantics tương thích, hoặc giữ phép lọc ở engine.

### 5.3. Predicate có thể lỗi

Một biểu thức chuyển chuỗi sang số có thể lỗi với dữ liệu không hợp lệ. Nếu pushdown làm biểu thức được đánh giá trên nhiều dòng hơn hoặc theo thứ tự khác, lỗi có thể xuất hiện ở thời điểm khác.

Để rewrite an toàn, ưu tiên phép chuyển đổi có semantics lỗi rõ ràng, dùng safe cast hoặc xác thực dữ liệu trước. Không dựa vào thứ tự điều kiện trong `WHERE` để bảo vệ một phép tính có thể lỗi.

## 6. Projection pushdown: chỉ đọc các cột cần thiết

Projection pushdown loại bỏ các cột không cần thiết càng sớm càng tốt.

Ví dụ:

```sql
SELECT customer_id, SUM(amount)
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
```

Engine chỉ cần `customer_id`, `amount` và `status`. Những cột như `shipping_address`, `notes` hoặc `internal_metadata` không cần đọc nếu không được dùng ở bước sau.

Điều kiện an toàn:

- Không loại bỏ cột được dùng trong predicate, join, group, sort hoặc output.
- Không loại bỏ cột được dùng bởi expression hoặc UDF có contract phụ thuộc vào record đầy đủ.
- Connector phải trả đúng kiểu và semantics của các cột được giữ.
- Không làm thay đổi hành vi lỗi nếu việc đọc cột bị loại bỏ vốn có lỗi được cam kết quan sát.

Projection pushdown thường giảm I/O, memory và network transfer, đặc biệt với nguồn dạng columnar.

## 7. Đổi thứ tự join và các điều kiện bảo toàn

Với inner join, phép đổi thứ tự thường được dùng để giảm kích thước dữ liệu trung gian:

```sql
SELECT *
FROM orders o
JOIN customers c ON c.id = o.customer_id
JOIN regions r ON r.id = c.region_id;
```

Optimizer có thể chọn join `customers` với `regions` trước rồi nối kết quả với `orders`, nếu phép rewrite giữ nguyên semantics và điều kiện join.

### 7.1. Inner join có tính kết hợp trong điều kiện thích hợp

Với quan hệ và predicate phù hợp, có thể nhóm lại:

\[
(R \bowtie S) \bowtie T \equiv R \bowtie (S \bowtie T)
\]

Nhưng optimizer phải bảo toàn predicate tương ứng và không bỏ mất điều kiện join. Nếu có biểu thức lỗi, UDF volatile hoặc side effect trong điều kiện, việc đổi thứ tự đánh giá có thể làm hành vi khác.

### 7.2. Outer join không thể đổi thứ tự tùy tiện

`LEFT JOIN` giữ lại dòng bên trái không có dòng khớp và điền null cho cột bên phải. Đổi thành inner join hoặc di chuyển predicate qua biên outer join có thể làm mất các dòng không khớp.

Ví dụ:

```sql
SELECT c.id, o.id
FROM customers c
LEFT JOIN orders o ON o.customer_id = c.id
WHERE o.status = 'PAID';
```

Điều kiện `WHERE o.status = 'PAID'` loại các dòng có `o.status` là null, nên truy vấn này không giữ lại khách hàng không có đơn phù hợp. Đưa điều kiện vào `ON`:

```sql
SELECT c.id, o.id
FROM customers c
LEFT JOIN orders o
  ON o.customer_id = c.id
 AND o.status = 'PAID';
```

trả về cả khách hàng không có đơn PAID với các cột `o` là null. Hai truy vấn không tương đương.

### 7.3. Duplicate và cardinality

Join có thể nhân số dòng nếu một khóa bên phải khớp nhiều dòng. Không thể thay join bằng lookup một-một hoặc thêm `DISTINCT` chỉ vì dữ liệu kiểm thử hiện tại không có duplicate. Cần constraint hoặc bằng chứng về uniqueness trong schema.

## 8. Gộp và phân phối phép chiếu, lọc, tổng hợp

Một số phép biến đổi có thể được gộp hoặc phân phối để giảm dữ liệu trung gian.

Ví dụ, hai phép lọc:

```text
Filter status = 'PAID'
  -> Filter amount > 100
```

có thể gộp thành:

```text
Filter status = 'PAID' AND amount > 100
```

Điều này thường hợp lý với predicate thuần, tổng thể và có cùng semantics. Nếu một predicate có thể ném lỗi hoặc side effect, thứ tự đánh giá và short-circuit có thể quan sát được. Khi đó không thể tự động gộp mà không có điều kiện.

### 8.1. Aggregate pushdown

Nếu nguồn dữ liệu hỗ trợ cùng semantics tổng hợp, engine có thể yêu cầu nguồn trả kết quả tổng hợp thay vì toàn bộ record. Nhưng cần xét:

- Kiểu số và precision.
- Null và tập rỗng.
- Overflow.
- Duplicate.
- Timezone và collation nếu group key liên quan.
- Semantics của hàm tổng hợp tùy chỉnh.

### 8.2. Partial aggregation

Trong xử lý phân tán, mỗi partition có thể tính partial aggregate rồi engine kết hợp kết quả.

```text
Partition A -> partial sum A --+
                               +--> combine -> final sum
Partition B -> partial sum B --+
```

Phép kết hợp cần có identity và tính kết hợp phù hợp. Ví dụ phép cộng số nguyên không tràn có tính kết hợp; phép trừ thì không.

## 9. Bag semantics, duplicate và DISTINCT

SQL thường giữ duplicate trừ khi có `DISTINCT`. Điều này ảnh hưởng trực tiếp đến tính tương đương.

Ví dụ:

```sql
SELECT region FROM orders;
```

có thể trả `NORTH` nhiều lần. Truy vấn:

```sql
SELECT DISTINCT region FROM orders;
```

loại duplicate. Hai truy vấn không tương đương nếu người dùng quan sát số dòng hoặc multiplicity.

Một rewrite cần bảo toàn multiplicity, không chỉ tập giá trị phân biệt. Tương tự, `UNION` loại duplicate, còn `UNION ALL` giữ duplicate. Thay `UNION ALL` bằng `UNION` là thay đổi semantics.

## 10. Null và logic ba giá trị trong SQL

SQL dùng logic ba giá trị cho nhiều biểu thức: `TRUE`, `FALSE` và `UNKNOWN`. So sánh `NULL = 5` thường cho `UNKNOWN`, không phải `FALSE`.

Trong `WHERE`, chỉ dòng có predicate `TRUE` được giữ; `FALSE` và `UNKNOWN` đều bị loại. Điều này ảnh hưởng các phép biến đổi logic.

Ví dụ:

```sql
WHERE NOT (status = 'PAID')
```

không giữ dòng có `status IS NULL`, vì `status = 'PAID'` là `UNKNOWN` và `NOT UNKNOWN` vẫn là `UNKNOWN`.

Nếu thay bằng:

```sql
WHERE status <> 'PAID'
```

thì kết quả vẫn loại null theo semantics thông thường. Nhưng nếu rewrite thêm `OR status IS NULL`, tập kết quả thay đổi.

Optimizer phải dùng quy tắc logic ba giá trị, không áp dụng máy móc các luật Boolean hai giá trị.

### 10.1. `NOT IN` và null

`NOT IN` có thể cho kết quả `UNKNOWN` nếu danh sách hoặc subquery chứa null. Chuyển `NOT IN` thành `NOT EXISTS` không phải lúc nào cũng tương đương nếu null không được xử lý giống nhau.

### 10.2. Null trong phép nối

Điều kiện `a.key = b.key` không khớp hai giá trị null theo semantics SQL thông thường. Nếu dùng null-safe equality hoặc `IS NOT DISTINCT FROM`, semantics khác đi. Rewrite join phải giữ đúng loại phép so sánh.

## 11. Thứ tự đầu ra là một phần của hợp đồng khi được khai báo

SQL không bảo đảm thứ tự dòng nếu không có `ORDER BY`. Optimizer có thể đổi index, join plan, parallel worker hoặc cách quét bảng và làm thứ tự vật lý thay đổi.

Nếu ứng dụng cần thứ tự ổn định, phải khai báo:

```sql
SELECT order_id, created_at
FROM orders
ORDER BY created_at, order_id;
```

Khóa phụ `order_id` tạo thứ tự xác định khi nhiều dòng có cùng `created_at`.

### 11.1. `LIMIT` và `ORDER BY`

`LIMIT 10` không có `ORDER BY` có thể trả về 10 dòng bất kỳ theo kế hoạch thực thi. Không được giả định nó lấy 10 dòng đầu theo thứ tự chèn.

Nếu đổi thứ tự phép lọc, join hoặc scan trước `LIMIT`, tập dòng được chọn có thể thay đổi. Optimizer cần giữ semantics của toàn bộ truy vấn, bao gồm limit/top-N.

### 11.2. Window function

Window function có `ORDER BY` trong `OVER(...)` định nghĩa thứ tự cho phép tính cửa sổ. Đó là semantics riêng với `ORDER BY` cuối truy vấn, vốn xác định thứ tự dòng trả về. Không được nhầm hai loại thứ tự này.

## 12. Java Stream: các phép biến đổi chỉ tương đương khi giữ encounter order và semantics

Java Stream cung cấp các phép `filter`, `map`, `flatMap`, `sorted`, `distinct`, `limit`, `skip` và reduction. Nhiều phép có thể được pipeline hoặc tối ưu, nhưng không phải mọi phép đều đổi chỗ được.

Ví dụ:

```java
List<String> result = names.stream()
    .filter(name -> name.startsWith("A"))
    .map(String::toUpperCase)
    .toList();
```

Nếu đảo `filter` và `map`:

```java
List<String> result = names.stream()
    .map(String::toUpperCase)
    .filter(name -> name.startsWith("A"))
    .toList();
```

Hai pipeline này có thể cho cùng kết quả với hàm `toUpperCase` và predicate tương ứng trong một miền dữ liệu cụ thể, nhưng không phải phép rewrite đúng tổng quát cho mọi predicate. Ví dụ predicate phân biệt hoa/thường có thể làm kết quả khác.

### 12.1. Điều kiện đổi chỗ `filter` và `map`

Đặt `f: A -> B` là mapper và `p: A -> boolean`, `q: B -> boolean` là predicate. Hai pipeline:

```text
filter(p).map(f)
map(f).filter(q)
```

có thể tương đương nếu với mọi đầu vào thuộc miền hỗ trợ:

\[
p(x) \Leftrightarrow q(f(x))
\]

và `f`, `p`, `q` không có side effect, không phụ thuộc số lần gọi và không tạo lỗi quan sát khác. Điều kiện này là một nghĩa vụ chứng minh, không phải giả định mặc định.

### 12.2. Gộp hai filter

```java
stream.filter(p).filter(q)
```

có thể được biểu diễn thành:

```java
stream.filter(x -> p.test(x) && q.test(x))
```

Với predicate thuần, cùng semantics Boolean và short-circuit, kết quả giữ nguyên. Nếu predicate có side effect hoặc ném lỗi, thứ tự và số lần gọi cần được xem xét.

### 12.3. Không đổi `limit` tùy tiện

```java
stream.filter(p).limit(10)
```

khác với:

```java
stream.limit(10).filter(p)
```

Pipeline đầu lấy tối đa 10 phần tử thỏa `p`; pipeline sau chỉ xét 10 phần tử đầu rồi lọc. Tập kết quả có thể ít hơn và khác nhau.

### 12.4. `sorted`, `distinct` và encounter order

`sorted` thay đổi thứ tự theo comparator. `distinct` loại các phần tử trùng theo semantics equality. Đưa `limit` trước hoặc sau những operation này thường làm thay đổi tập phần tử được giữ.

Nếu nguồn không có encounter order, không nên hứa thứ tự ổn định. Nếu có encounter order và API yêu cầu giữ nó, rewrite phải tôn trọng đặc tính đó hoặc dùng operation có semantics thứ tự rõ.

## 13. Parallel reduction đòi hỏi tính kết hợp và identity đúng

Một reduction song song chia dữ liệu thành các nhóm, tính partial result rồi kết hợp. Điều này chỉ đúng khi phép toán đáp ứng các điều kiện của reduction.

Với phép kết hợp `⊕` và identity `e`:

\[
e \oplus x = x \quad\text{và}\quad x \oplus e = x
\]

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

Ví dụ cộng số nguyên trong miền không tràn có identity 0 và tính kết hợp. Phép trừ không có tính kết hợp:

\[
(10 - 3) - 2 = 5
\]

\[
10 - (3 - 2) = 9
\]

Không thể dùng phép trừ làm combiner song song rồi mong kết quả luôn giống reduction tuần tự.

### 13.1. Số thực dấu phẩy động

Số thực dấu phẩy động có sai số làm tròn. Do đó:

\[
(a+b)+c
\]

có thể khác bit với:

\[
a+(b+c)
\]

Ví dụ khi một số rất lớn được cộng với hai số nhỏ, thứ tự cộng có thể làm mất phần đóng góp nhỏ. Parallel reduction có thể tạo thứ tự nhóm khác với tuần tự.

Nếu hợp đồng cho phép sai số trong tolerance đã định nghĩa, đây có thể là tối ưu chấp nhận được. Nếu cần kết quả tái lập bit-for-bit, phải dùng thuật toán cộng xác định hoặc cách biểu diễn số phù hợp, ví dụ decimal/fixed-point trong miền tiền tệ.

### 13.2. Collector và mutable reduction

Collector phải đáp ứng contract về supplier, accumulator, combiner và characteristics. Không nên chia sẻ một mutable container giữa nhiều worker nếu collector không được thiết kế cho concurrency.

Một mutable reduction đúng cách thường tạo container riêng cho partition rồi kết hợp chúng. Việc dùng một `ArrayList` bên ngoài và gọi `add` trong `parallelStream().forEach(...)` không phải cách thay thế an toàn.

## 14. Purity và totality là điều kiện thuận lợi cho rewrite

Một hàm thuần (*pure function*) có kết quả chỉ phụ thuộc đầu vào và không thay đổi trạng thái bên ngoài. Một hàm toàn phần (*total function*) có kết quả xác định cho mọi đầu vào thuộc miền kiểu được công bố.

Hai đặc tính này giúp optimizer dễ chứng minh phép biến đổi:

- Có thể tính trước hoặc memoize kết quả.
- Có thể gộp nhiều phép biến đổi.
- Có thể đổi thứ tự các phép độc lập nếu các điều kiện dữ liệu phù hợp.
- Có thể chạy song song mà không tranh chấp trạng thái do hàm tạo ra.
- Có thể loại bỏ phép tính nếu kết quả không được dùng.

### 14.1. Hàm không thuần

Ví dụ:

```java
int nextSequence() {
    return sequence.incrementAndGet();
}
```

Gọi hàm hai lần tạo hai giá trị khác nhau. Optimizer không được coi hai lời gọi là cùng một biểu thức có thể tính một lần rồi tái sử dụng.

### 14.2. Hàm có thể lỗi

```java
int parse(String value) {
    return Integer.parseInt(value);
}
```

Hàm này thuần theo nghĩa không có side effect nhưng không total trên mọi chuỗi: nó có thể ném `NumberFormatException`. Đẩy phép gọi lên trước một bộ lọc có thể khiến lỗi xuất hiện ở dòng mà kế hoạch ban đầu không đánh giá.

### 14.3. Hàm phụ thuộc môi trường

Hàm đọc clock, random, locale mặc định, timezone mặc định hoặc biến môi trường có thể trả kết quả khác nhau theo thời điểm và môi trường. Nếu optimizer muốn tính trước hoặc cache, các yếu tố đó phải được đưa vào context hoặc được đánh dấu là volatile.

## 15. Dead-code elimination và constant folding

Compiler và engine có thể loại bỏ biểu thức không ảnh hưởng kết quả hoặc tính trước biểu thức hằng.

Ví dụ constant folding:

```text
where amount > (10 * 5)
```

có thể thành:

```text
where amount > 50
```

Dead-code elimination có thể loại một phép tính không được dùng:

```java
int unused = 10 * 20;
return total;
```

Nhưng nếu biểu thức bị loại có thể ném lỗi, ghi log, cập nhật trạng thái hoặc gọi hàm volatile, việc loại bỏ có thể thay đổi hành vi.

Một compiler chỉ có thể bỏ biểu thức khi chứng minh rằng giá trị và hiệu ứng của nó không được quan sát theo semantics ngôn ngữ.

### 15.1. Constant folding phải giữ semantics số học

Nếu DSL định nghĩa overflow theo kiểu wraparound, checked error hoặc arbitrary precision, constant folding phải dùng đúng quy tắc đó. Không được dùng kiểu số của compiler host có semantics khác rồi ghi literal kết quả vào AST.

### 15.2. Không đánh giá sớm biểu thức phụ thuộc dữ liệu

Một biểu thức có thể trông hằng ở cấp query nhưng phụ thuộc session, parameter, current user hoặc thời điểm chạy. Chỉ tính trước khi mọi đầu vào đã cố định và hợp đồng cho phép.

## 16. Common subexpression elimination và memoization

Common subexpression elimination (CSE) tìm các biểu thức giống nhau để tránh tính lặp.

Ví dụ:

```text
select tax(amount) + tax(amount)
```

có thể tính `tax(amount)` một lần rồi dùng lại nếu hàm thuần, xác định và không có lỗi/side effect khác nhau theo lần gọi.

Không được áp dụng CSE mặc định với hàm:

- Đọc clock hoặc random.
- Ghi log hoặc metric có ý nghĩa quan sát.
- Gọi dịch vụ ngoài.
- Phụ thuộc mutable global state.
- Có thể trả kết quả khác theo số lần gọi.

Memoization còn cần khóa cache bao gồm tất cả đầu vào ảnh hưởng kết quả, phiên bản policy và context cần thiết. Nếu bỏ sót tenant, locale hoặc thời điểm, cache có thể trả kết quả của ngữ cảnh khác.

## 17. Đánh giá sớm (short-circuit) và thay đổi số lần thực thi

Biểu thức Boolean thường có short-circuit:

```java
isValid(item) && expensiveCheck(item)
```

Nếu `isValid` là false, `expensiveCheck` không được gọi trong semantics Java của `&&`. Thay bằng một phép tính eager hoặc đảo thứ tự có thể khiến hàm thứ hai được gọi dù không cần.

Trong DSL, cần phân biệt toán tử có bảo đảm short-circuit với toán tử chỉ biểu diễn logic theo nghĩa toán học. Nếu biểu thức có side effect hoặc có thể lỗi, khác biệt này rất quan trọng.

Ví dụ, không nên dựa vào:

```text
where denominator != 0 AND numerator / denominator > 2
```

nếu DSL không cam kết thứ tự đánh giá predicate. Hãy dùng phép chia an toàn hoặc biểu thức `CASE`/guard có semantics được bảo đảm.

## 18. Rewrite qua ranh giới transaction và side effect

Các phép tính thuần có thể dễ dàng tái cấu trúc hơn các command thay đổi trạng thái.

Ví dụ:

```text
A: tính tổng đơn hàng
B: kiểm tra hạn mức
C: ghi đơn hàng
D: gửi email xác nhận
```

Nếu A và B độc lập, engine có thể chạy song song. Nhưng C cần kết quả hợp lệ của A và B; D thường cần trạng thái commit phù hợp.

Không thể đẩy D lên trước C chỉ vì email send có thể chạy đồng thời. Nếu C thất bại, email xác nhận sẽ sai.

### 18.1. Transaction không bao phủ tác dụng phụ ngoài

Rollback database không tự thu hồi email, HTTP request hoặc message đã gửi. Optimizer không được giả định những hành động này có thể đảo ngược như một phép tính thuần.

### 18.2. Retry và exactly-once

Một phép rewrite hoặc retry có thể làm command được gọi nhiều lần. Với side effect ngoài, cần idempotency key, outbox, deduplication hoặc compensation phù hợp. Không nên hứa exactly-once nếu hệ thống chỉ cung cấp at-least-once delivery.

### 18.3. Đánh dấu effect trong IR hoặc DSL

Một engine có thể gắn effect metadata cho stage: pure, read, write, external, nondeterministic. Optimizer dùng metadata và contract để giới hạn phép rewrite. Metadata chỉ có ích khi implementation khai báo trung thực và engine kiểm soát được capability thực tế.

## 19. Các phép rewrite thường gặp và điều kiện an toàn

| Phép biến đổi | Lợi ích | Nghĩa vụ bảo toàn |
| --- | --- | --- |
| Predicate pushdown | Giảm dòng truyền qua pipeline | Giữ semantics so sánh, null, collation, lỗi và side effect. |
| Projection pushdown | Giảm cột đọc và bộ nhớ | Giữ mọi cột cần cho filter/join/group/output và UDF contract. |
| Inner join reordering | Giảm kích thước trung gian | Giữ predicate, multiplicity, null semantics và hành vi biểu thức. |
| Filter fusion | Giảm stage/loop | Predicate tương đương; giữ short-circuit, lỗi và số lần gọi quan sát được. |
| Constant folding | Tính hằng trước runtime | Giữ semantics kiểu số, overflow, exception và môi trường. |
| Common subexpression elimination | Tránh tính lặp | Biểu thức thuần, xác định và không có effect quan sát. |
| Partial aggregation | Phân tán công việc | Combiner có identity/tính kết hợp; giữ null, precision và multiplicity. |
| Parallel execution | Tăng throughput | Không vi phạm dependency, ordering, thread safety và effect contract. |
| Dead-code elimination | Bỏ công việc không cần | Biểu thức không có effect/lỗi được cam kết quan sát. |
| Limit pushdown | Giảm dữ liệu đọc | Giữ ordering, duplicate và semantics của top-N. |

## 20. Khi nào optimizer cần từ chối rewrite?

Một rewrite nên bị từ chối hoặc chỉ áp dụng dưới guard khi:

- Không biết kiểu hoặc nullability đủ để chứng minh.
- Connector có semantics khác engine.
- Biểu thức có side effect hoặc nondeterminism không được kiểm soát.
- Thứ tự đầu ra được cam kết nhưng rewrite làm thay đổi.
- Hàm có thể lỗi và việc đổi vị trí đánh giá làm thay đổi lỗi quan sát.
- Phép toán không kết hợp nhưng bị chia nhỏ để reduction song song.
- Không chứng minh được uniqueness/cardinality cần thiết.
- Thay đổi transaction boundary hoặc thứ tự commit.
- Không có bằng chứng rằng rewrite giữ bag multiplicity.

Giữ kế hoạch gốc là một lựa chọn đúng khi optimizer thiếu thông tin. Tối ưu hóa nên bảo thủ với tính đúng và linh hoạt với chi phí.

## 21. Chứng minh tính tương đương

Có nhiều mức bằng chứng:

### 21.1. Luật đại số đã được chứng minh

Optimizer có thể áp dụng luật rewrite đã được chứng minh cho một semantics cụ thể, ví dụ tính kết hợp của inner join dưới điều kiện xác định.

Luật cần ghi rõ giả định: set hay bag semantics, null behavior, purity và miền kiểu.

### 21.2. Guard dựa trên metadata

Một rewrite có thể chỉ an toàn nếu cột `customer_id` là unique hoặc hàm được đánh dấu deterministic. Optimizer kiểm tra constraint/metadata trước khi áp dụng.

Metadata cần đáng tin cậy. Nếu schema khai báo unique nhưng dữ liệu thực tế vi phạm và engine không kiểm soát constraint, phép rewrite có thể sai.

### 21.3. Equivalence checking

Với DSL hoặc compiler nhỏ, có thể so sánh hai biểu thức bằng symbolic reasoning, SMT solver hoặc kiểm tra AST đã chuẩn hóa. Kỹ thuật phù hợp phụ thuộc độ phức tạp của ngôn ngữ và miền dữ liệu.

### 21.4. Differential testing

Chạy cùng đầu vào qua kế hoạch gốc và kế hoạch đã rewrite, sau đó so sánh kết quả và effect log. Cách này hữu ích để tìm bug nhưng không thay thế chứng minh tổng quát cho mọi đầu vào.

## 22. Kiểm thử tối ưu hóa

Một bộ kiểm thử nên bao gồm nhiều lớp.

### 22.1. Unit test cho từng luật rewrite

Với mỗi luật, kiểm tra:

- Pattern AST đầu vào.
- Điều kiện guard.
- AST đầu ra mong đợi.
- Trường hợp không được rewrite.
- Idempotence của optimizer nếu luật được áp dụng lặp.

### 22.2. Semantic equivalence test

Sinh dữ liệu có:

- Duplicate.
- Null và missing.
- Giá trị biên.
- Chuỗi Unicode/collation khác nhau.
- Số lớn, số âm, overflow và precision.
- Dữ liệu không theo giả định uniqueness.
- Lỗi parse hoặc conversion.

Chạy logical plan gốc và plan tối ưu, so sánh theo semantics thật: bag equality, ordered equality khi có order, lỗi và effect khi chúng thuộc hợp đồng.

### 22.3. Property-based testing

Với luật `filter(p).filter(q) -> filter(p && q)`, sinh nhiều đầu vào và predicate thuần để kiểm tra hai pipeline có cùng output.

Với partial aggregation, sinh nhiều cách chia partition và xác nhận kết quả cuối tương đương trong tolerance hoặc exactness contract đã định nghĩa.

### 22.4. Differential testing với engine nguồn

Nếu engine đẩy query xuống database hoặc connector, so sánh:

- Chạy biểu thức tại engine.
- Chạy biểu thức đã pushdown tại nguồn.

Fixture cần kiểm tra collation, timezone, decimal, null và conversion. Nếu khác semantics, connector capability phải phản ánh điều đó để optimizer không pushdown phép tương ứng.

### 22.5. Regression test

Mỗi bug rewrite được tìm thấy cần có fixture tái hiện. Giữ lại query, dữ liệu nhỏ, plan trước/sau và expected result để ngăn lỗi quay lại.

## 23. Tách kiểm tra tính đúng khỏi benchmark hiệu năng

Benchmark trả lời “kế hoạch nào nhanh hơn trong điều kiện đo?”. Nó không chứng minh hai kế hoạch tương đương.

Quy trình phù hợp:

1. Kiểm tra rewrite giữ semantics.
2. Đo chi phí và hiệu năng trên workload đại diện.
3. Kiểm tra kế hoạch có ổn định với thống kê/dữ liệu khác nhau không.
4. Theo dõi latency, throughput, memory, spill, I/O và network.
5. Đánh giá regression và biến động theo phiên bản engine.

Không nên chọn rewrite chỉ vì benchmark trên một dataset nhỏ nhanh hơn. Cardinality, skew, cache state và concurrency có thể làm kết quả khác.

## 24. Ví dụ xuyên suốt: tối ưu truy vấn doanh thu

Truy vấn ban đầu:

```sql
SELECT c.region, SUM(o.amount) AS revenue
FROM customers c
JOIN orders o ON o.customer_id = c.id
WHERE c.active = TRUE
  AND o.status = 'PAID'
GROUP BY c.region;
```

Optimizer có thể:

1. Đẩy `o.status = 'PAID'` gần scan `orders`.
2. Đẩy `c.active = TRUE` gần scan `customers`.
3. Chỉ đọc `customer_id`, `id`, `region`, `amount`, `status`, `active`.
4. Chọn thứ tự inner join dựa trên cardinality ước lượng.
5. Dùng partial aggregation nếu semantics và kiểu `SUM` cho phép.

Các điều kiện cần kiểm tra:

- `active` và `status` có cùng semantics Boolean/String tại nguồn không?
- `amount` có cùng precision và overflow behavior không?
- Join có giữ duplicate đúng không?
- `customer_id` có null và join equality xử lý như SQL không?
- `SUM` bỏ qua null như hợp đồng SQL không?
- Nếu chạy song song, kết quả Decimal có chính xác hoặc sai số nằm trong tolerance nào?
- Có UDF hoặc side effect nào bị đổi số lần gọi không?

Nếu một connector không bảo đảm cùng collation hoặc decimal semantics, chỉ pushdown các phép đã được chứng minh tương thích. Phần còn lại giữ tại engine.

## 25. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu chính xác hơn |
| --- | --- |
| Hai biểu thức cùng trả một giá trị trong ví dụ là tương đương. | Cần bảo toàn trên toàn miền đầu vào và mọi quan sát thuộc hợp đồng. |
| SQL có thể đổi mọi phép toán vì không viết thứ tự. | Null, duplicate, outer join, limit, window và effect vẫn ràng buộc rewrite. |
| Quan hệ SQL luôn là set. | SQL thường giữ duplicate theo bag semantics. |
| `WHERE` đánh giá điều kiện từ trái sang phải. | Optimizer có thể thay đổi kế hoạch; không dựa vào thứ tự predicate để bảo vệ biểu thức lỗi. |
| Đổi chỗ `filter` và `map` luôn an toàn. | Cần predicate tương ứng và mapper/predicate thuần, không lỗi ngoài hợp đồng. |
| Parallel reduction chỉ cần combiner có cùng kiểu. | Cần identity và tính kết hợp; mutable state phải an toàn. |
| Cộng số thực có tính kết hợp chính xác. | Sai số làm tròn khiến thứ tự nhóm có thể đổi kết quả. |
| Có thể loại bỏ phép tính không dùng kết quả. | Chỉ khi phép tính không có effect hoặc lỗi quan sát được. |
| Pushdown luôn tốt hơn. | Chỉ tốt khi semantics tương thích và chi phí thực sự giảm. |
| Benchmark nhanh hơn chứng minh rewrite đúng. | Benchmark đo chi phí, không chứng minh tương đương. |
| Khi không chắc, optimizer nên thử rewrite. | Khi không chứng minh được điều kiện, giữ plan an toàn. |

## 26. Quy trình đánh giá một phép biến đổi

Với mỗi rewrite mới, hãy đi theo các bước:

1. **Nêu mục tiêu tối ưu:** giảm scan, memory, network, CPU hay số stage?
2. **Định nghĩa semantics gốc:** kiểu, null, duplicate, order, lỗi và effect.
3. **Viết quy tắc biến đổi:** AST/logical plan trước và sau.
4. **Liệt kê giả định:** purity, totality, uniqueness, collation, precision hoặc capability.
5. **Tạo guard:** chỉ áp dụng khi metadata và runtime contract chứng minh giả định đúng.
6. **Kiểm tra quan sát:** output, multiplicity, order, error và side effect.
7. **Kiểm thử:** unit, property-based, differential và regression.
8. **Benchmark:** đo trên workload và dữ liệu đại diện.
9. **Quan sát production:** plan, latency, cardinality estimate, spill và lỗi.
10. **Giữ fallback:** khi không đủ thông tin, dùng kế hoạch không rewrite.

## Kết luận

Phép biến đổi tối ưu chỉ hợp lệ khi bảo toàn ngữ nghĩa mà chương trình cam kết cho người quan sát. Ngữ nghĩa đó có thể bao gồm giá trị, multiplicity, thứ tự được bảo đảm, lỗi, termination và tác dụng phụ. Logical plan cung cấp nền tảng để optimizer áp dụng các luật đại số; physical plan lựa chọn cách thực thi dựa trên chi phí.

Predicate/projection pushdown, join reordering, filter fusion, constant folding, common subexpression elimination và parallel aggregation đều cần điều kiện đúng cụ thể. Null, bag semantics, outer join, order/limit, số học dấu phẩy động, hàm không thuần và transaction boundary có thể làm một rewrite tưởng hợp lý trở nên sai. Hãy nêu giả định, kiểm tra guard, kiểm thử tương đương rồi mới đo hiệu năng. Khi chưa chứng minh được, giữ kế hoạch an toàn là lựa chọn đúng của engine.
