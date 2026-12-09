# Đẩy điều kiện lọc về sớm và điều kiện để làm đúng

## 1. Ý tưởng của việc đẩy điều kiện lọc

Một truy vấn thường đọc dữ liệu, kết hợp các nguồn, lọc bản ghi, tính toán và tạo kết quả. Nếu engine chỉ lọc sau khi đã đọc và chuyển toàn bộ dữ liệu qua nhiều tầng, nó có thể tiêu tốn bộ nhớ, CPU và băng thông không cần thiết.

Predicate pushdown là kỹ thuật đưa điều kiện lọc đến gần nguồn dữ liệu hơn, thường là xuống dưới các phép toán trong query plan hoặc xuống database/connector. Mục tiêu là loại bỏ những bản ghi không cần thiết càng sớm càng tốt để các bước sau xử lý ít dữ liệu hơn.

Ví dụ, thay vì tải toàn bộ đơn hàng về ứng dụng rồi lọc:

~~~text
Database: Scan 10,000,000 orders
       |
       v
Transfer 10,000,000 rows
       |
       v
Application: Filter status = PAID
       |
       v
Return 80,000 rows
~~~

engine có thể đẩy điều kiện xuống database:

~~~text
Database: Scan / Index Scan
       |
       v
Filter status = PAID
       |
       v
Transfer 80,000 rows
       |
       v
Application: Continue processing
~~~

Nếu điều kiện được thực hiện đúng ở database, số row truyền qua network có thể giảm mạnh. Tuy nhiên, việc di chuyển predicate chỉ hợp lệ khi kết quả và hành vi quan sát được vẫn tương đương.

## 2. Predicate là gì?

Predicate là biểu thức đánh giá một điều kiện trên một giá trị hoặc một bản ghi. Trong truy vấn quan hệ, predicate thường trả lời một row có được giữ lại hay không.

Ví dụ:

~~~sql
WHERE status = 'PAID'
  AND total >= 100
  AND created_at >= DATE '2026-01-01'
~~~

Mỗi điều kiện là một predicate:

- status = PAID.
- total >= 100.
- created_at >= ngày bắt đầu.

Predicate có thể tham chiếu một nguồn dữ liệu hoặc nhiều nguồn. Ví dụ order.customer_id = customer.id tham chiếu cả hai phía của một join.

Khi phân tích pushdown, cần biết predicate phụ thuộc vào những cột nào, kiểu dữ liệu nào, function nào và semantics nào.

## 3. Filter trong đại số quan hệ

Trong đại số quan hệ, phép chọn (selection) thường được ký hiệu bằng sigma:

\[
\sigma_p(R)
\]

Nghĩa là giữ các tuple của relation R thỏa predicate p.

Nếu R có một triệu row nhưng chỉ có 2% thỏa p, kết quả của selection còn khoảng 20.000 row. Các phép join, aggregate hoặc sort sau đó có thể làm việc trên tập nhỏ hơn.

Một quy tắc cơ bản:

\[
\sigma_p(R \Join S)
\]

có thể được viết lại thành:

\[
\sigma_p(R) \Join S
\]

nếu predicate p chỉ tham chiếu thuộc tính của R và phép biến đổi bảo toàn semantics của phép join đang xét.

Đây là nền tảng của filter pushdown. Điều kiện quan trọng nằm ở cụm từ nếu: không phải mọi predicate đều có thể di chuyển qua mọi operator.

## 4. Đẩy filter qua phép scan

Với một relation hoặc table scan, filter thường có thể được gắn trực tiếp vào bước đọc:

~~~text
Filter(status = PAID)
       |
       v
Scan(orders)
~~~

Thay vì tạo toàn bộ row rồi lọc ở một node riêng, backend có thể:

- Dùng index để tìm row phù hợp.
- Đọc ít partition hơn.
- Bỏ qua page hoặc row group không thể thỏa điều kiện.
- Yêu cầu storage chỉ giải mã các cột cần thiết.
- Trả ít row qua network.

Đây là trường hợp dễ thấy nhất của pushdown, nhưng hiệu quả thực tế phụ thuộc index, statistics, layout dữ liệu và cách backend thực hiện.

## 5. Tách predicate theo nguồn dữ liệu

Giả sử truy vấn join Order và Customer:

~~~sql
SELECT o.id, c.name
FROM orders AS o
JOIN customers AS c ON c.id = o.customer_id
WHERE o.status = 'PAID'
  AND c.country = 'VN'
  AND o.total >= c.minimum_order_total;
~~~

Có thể chia predicate thành:

- Predicate chỉ dùng Order: o.status = PAID.
- Predicate chỉ dùng Customer: c.country = VN.
- Predicate dùng cả hai: o.total >= c.minimum_order_total.

Với inner join, hai predicate đầu có thể được đẩy xuống phía relation tương ứng:

~~~text
Join
  / \
 /   \
R     S

becomes:

Join
  / \
 /   \
Filter(R)  Filter(S)
~~~

Predicate tham chiếu cả hai phía vẫn cần được đánh giá tại join hoặc tại một tầng sau khi cả hai phía đã có mặt.

Việc tách conjunct cần giữ đúng semantics của AND, NULL và các biểu thức có thể gây lỗi. Không được tách tùy tiện nếu expression không thuần hoặc evaluation order là một phần hợp đồng.

## 6. Điều kiện đẩy filter qua inner join

Với inner join R ⋈ S theo điều kiện theta, nếu p chỉ tham chiếu cột của R thì:

\[
\sigma_p(R \Join_\theta S)
\equiv
(\sigma_p(R)) \Join_\theta S
\]

Tương tự, nếu q chỉ tham chiếu cột của S:

\[
\sigma_q(R \Join_\theta S)
\equiv
R \Join_\theta (\sigma_q(S))
\]

Khi predicate có thể được chia thành pR, pS và pRS:

\[
\sigma_{p_R \land p_S \land p_{RS}}(R \Join_\theta S)
\]

có thể được triển khai như:

\[
(\sigma_{p_R}(R)) \Join_{\theta \land p_{RS}} (\sigma_{p_S}(S))
\]

trong điều kiện các biểu thức giữ nguyên kết quả và kiểu dữ liệu.

Lợi ích là giảm số row trước join. Nếu một phía giảm từ một triệu xuống vài nghìn row, join có thể cần ít bộ nhớ và CPU hơn.

## 7. Vì sao outer join cần cẩn trọng?

Outer join tạo row có giá trị NULL cho phía không tìm thấy bản ghi. Điều này khiến việc di chuyển predicate có thể thay đổi ý nghĩa.

Ví dụ:

~~~sql
SELECT o.id, p.status
FROM orders AS o
LEFT JOIN payments AS p ON p.order_id = o.id
WHERE p.status = 'PAID';
~~~

WHERE p.status = PAID loại các row mà p.status là NULL. Vì vậy kết quả chỉ giữ đơn hàng có payment đã thanh toán; về hiệu quả, điều kiện WHERE làm mất tác dụng giữ row không khớp của LEFT JOIN.

Nếu chỉ đẩy predicate xuống phía payments rồi bỏ WHERE:

~~~sql
SELECT o.id, p.status
FROM orders AS o
LEFT JOIN (
    SELECT *
    FROM payments
    WHERE status = 'PAID'
) AS p ON p.order_id = o.id;
~~~

kết quả sẽ giữ cả đơn hàng không có payment PAID với p.status là NULL. Đây là tập kết quả khác.

Do đó, không thể chỉ nhìn predicate thuộc bảng p rồi chuyển nó vào input phía phải và xóa điều kiện WHERE.

## 8. Predicate trong ON và WHERE của outer join

Vị trí điều kiện có ý nghĩa:

~~~sql
-- Điều kiện giới hạn những payment được ghép,
-- nhưng vẫn giữ mọi order.
SELECT o.id, p.id
FROM orders AS o
LEFT JOIN payments AS p
  ON p.order_id = o.id
 AND p.status = 'PAID';
~~~

So với:

~~~sql
-- Điều kiện lọc kết quả sau LEFT JOIN.
SELECT o.id, p.id
FROM orders AS o
LEFT JOIN payments AS p
  ON p.order_id = o.id
WHERE p.status = 'PAID';
~~~

Hai query không tương đương. Query đầu giữ order không có payment PAID; query sau loại chúng.

Predicate thuộc phía preserved side, ví dụ o.created_at >= cutoff, thường có thể được đẩy xuống input orders của LEFT JOIN mà vẫn giữ nghĩa. Predicate trên phía null-supplying side phải xét vị trí ON/WHERE và null-rejection trước khi rewrite.

Optimizer phải hiểu loại join và vai trò từng phía, không chỉ dựa trên tên cột.

## 9. Null-rejecting predicate

Một predicate là null-rejecting đối với một phía nếu khi các cột của phía đó được thay bằng NULL, predicate không thể cho kết quả TRUE.

Ví dụ:

~~~sql
p.status = 'PAID'
~~~

khi p.status là NULL cho kết quả UNKNOWN, không phải TRUE. Trong WHERE, chỉ TRUE được giữ nên row null-extended bị loại.

Optimizer có thể dùng tính chất này để biến một outer join thành inner join trong một số trường hợp. Nhưng việc rewrite cần xét toàn bộ biểu thức, bao gồm OR, IS NULL, COALESCE và các hàm liên quan.

Ví dụ:

~~~sql
WHERE p.status = 'PAID' OR p.id IS NULL
~~~

có thể giữ row không có payment. Không thể áp dụng cùng phép biến đổi như predicate p.status = PAID đơn lẻ.

## 10. Đẩy filter qua UNION

Với hai relation có cùng schema, phép selection có thể phân phối qua UNION:

\[
\sigma_p(R \cup S)
\equiv
\sigma_p(R) \cup \sigma_p(S)
\]

Ví dụ:

~~~sql
SELECT id, created_at FROM current_orders
UNION ALL
SELECT id, created_at FROM archived_orders;
~~~

Nếu bên ngoài lọc created_at >= cutoff, backend có thể đẩy cùng điều kiện vào cả hai nhánh:

~~~sql
SELECT id, created_at
FROM current_orders
WHERE created_at >= ?
UNION ALL
SELECT id, created_at
FROM archived_orders
WHERE created_at >= ?;
~~~

Phép biến đổi cần giữ cùng kiểu, timezone và semantics của cột ở hai nhánh. Với UNION (có loại duplicate), việc đẩy selection vẫn có thể hợp lệ nếu predicate áp dụng trên cùng output schema và thuần, nhưng cần phân biệt UNION với UNION ALL về chi phí và duplicate elimination.

## 11. Đẩy filter qua aggregation

Aggregation tạo row mới từ một nhóm row. Predicate tham chiếu cột nhóm có thể thường được đẩy xuống trước aggregation; predicate tham chiếu kết quả aggregate thường không thể.

Ví dụ:

~~~sql
SELECT customer_id, SUM(total) AS amount
FROM orders
GROUP BY customer_id
HAVING SUM(total) >= 1000;
~~~

Điều kiện SUM(total) >= 1000 phụ thuộc vào kết quả của nhóm. Không thể chuyển nó thành filter trên từng order mà giữ cùng ý nghĩa.

Ngược lại, nếu chỉ xét khách hàng ở một quốc gia và country là thuộc tính có sẵn trước group:

~~~sql
SELECT customer_id, SUM(total)
FROM orders
WHERE country = 'VN'
GROUP BY customer_id;
~~~

predicate country = VN được thực hiện trước aggregation.

## 12. Predicate trên grouping key và predicate trên aggregate

Giả sử:

~~~sql
SELECT country, COUNT(*) AS order_count
FROM orders
GROUP BY country
HAVING country = 'VN'
   AND COUNT(*) >= 100;
~~~

Điều kiện country = VN phụ thuộc vào grouping key, nên có thể chuyển thành WHERE trước GROUP BY trong trường hợp schema và semantics tương ứng.

Điều kiện COUNT(*) >= 100 phải ở sau aggregation vì nó đánh giá số row của nhóm.

Một optimizer có thể tách HAVING thành phần có thể pushdown và phần còn lại. Phải bảo đảm mọi biểu thức được chuyển đều chỉ dùng grouping key và có semantics tương đương.

## 13. Filter qua DISTINCT

Với predicate chỉ tham chiếu cột được giữ lại và có semantics ổn định:

\[
\sigma_p(\delta(R))
\equiv
\delta(\sigma_p(R))
\]

Trong đó delta là phép loại bỏ row trùng.

Ví dụ:

~~~sql
SELECT DISTINCT country
FROM customers
WHERE country = 'VN';
~~~

lọc country trước khi loại trùng có thể giảm dữ liệu phải xử lý.

Không thể đẩy predicate tham chiếu cột đã bị loại khỏi projection nếu không có cách biểu diễn tương đương. Cần xét biểu thức projection, NULL và collation dùng để xác định duplicate.

## 14. Filter qua LIMIT và TOP

Đây là một ranh giới dễ sai. Filter trước LIMIT không tương đương filter sau LIMIT trong trường hợp tổng quát.

Ví dụ:

~~~sql
SELECT *
FROM (
    SELECT *
    FROM orders
    ORDER BY created_at DESC
    LIMIT 10
) AS latest
WHERE status = 'PAID';
~~~

Ý nghĩa: lấy 10 đơn mới nhất, sau đó chỉ giữ những đơn đã thanh toán.

Nếu đẩy filter vào trong:

~~~sql
SELECT *
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC
LIMIT 10;
~~~

Ý nghĩa mới: lấy 10 đơn đã thanh toán mới nhất. Số lượng và tập kết quả có thể khác.

Chỉ được di chuyển qua LIMIT khi compiler chứng minh được điều kiện đặc biệt để hai thứ tự tương đương. Không được áp dụng quy tắc filter pushdown chung cho TOP, LIMIT hoặc FETCH.

## 15. Filter và ORDER BY

Nếu không có LIMIT hoặc một operator nhạy với thứ tự, filter thuần thường có thể di chuyển qua sort mà không đổi tập row:

\[
\sigma_p(sort_k(R))
\equiv
sort_k(\sigma_p(R))
\]

Thứ tự các row còn lại có thể giữ nguyên tương đối nếu sort có semantics ổn định. Nhưng nếu sort dùng expression volatile hoặc tie-break không xác định, cần xét riêng.

Khi kết hợp ORDER BY với LIMIT, việc đẩy filter qua ranh giới này thường không an toàn như đã nêu ở phần trước.

## 16. Filter qua window function

Window function tính giá trị dựa trên tập row trong partition hoặc frame. Lọc row trước khi tính window có thể thay đổi kết quả của các row còn lại.

Ví dụ:

~~~sql
SELECT *
FROM (
    SELECT
        order_id,
        customer_id,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY created_at
        ) AS position
    FROM orders
) AS ranked
WHERE position <= 3;
~~~

Điều kiện position <= 3 phải được áp dụng sau khi ROW_NUMBER đã được tính. Nếu lọc row nguồn trước khi window, thứ hạng sẽ thay đổi.

Predicate chỉ lọc toàn bộ partition theo một thuộc tính partition key đôi khi có thể được đẩy xuống trước window nếu bảo đảm không làm thay đổi các partition còn lại. Điều kiện cụ thể phụ thuộc window definition và output cần giữ.

## 17. Filter qua correlated subquery

Correlated subquery tham chiếu row của query ngoài:

~~~sql
SELECT c.id
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.id
      AND o.status = 'PAID'
);
~~~

Predicate o.status = PAID có thể được đẩy xuống scan orders. Nhưng điều kiện o.customer_id = c.id phụ thuộc row bên ngoài và là phần liên kết correlation.

Optimizer có thể decorrelate subquery thành semi-join hoặc một plan tương đương. Việc rewrite cần giữ semantics của EXISTS, NULL và duplicate.

Không nên chuyển correlated expression sang một filter độc lập nếu nó vẫn cần giá trị của outer row.

## 18. Filter qua projection

Nếu projection chỉ đổi tên hoặc giữ nguyên cột cần thiết, filter có thể được viết lại qua projection bằng cách thay output alias bằng biểu thức nguồn.

Ví dụ:

~~~sql
SELECT id, total AS amount
FROM orders
WHERE amount >= 100;
~~~

Query trên không portable vì nhiều SQL dialect không cho dùng alias SELECT trong WHERE cùng query block. Một DSL có thể cho phép alias ở scope riêng, nhưng compiler phải lower về biểu thức gốc hoặc tạo subquery.

Nếu projection tạo biểu thức:

~~~sql
SELECT id, total * tax_rate AS gross
FROM orders;
~~~

predicate gross >= 100 chỉ có thể push qua projection bằng cách thay gross bằng total * tax_rate, với điều kiện phép tính, kiểu số, rounding và null semantics được giữ nguyên.

## 19. Expression có thể lỗi khi đánh giá

Không phải biểu thức nào cũng an toàn khi di chuyển. Ví dụ:

~~~sql
WHERE is_numeric(raw_value)
  AND CAST(raw_value AS INTEGER) > 10
~~~

Người viết có thể kỳ vọng điều kiện is_numeric chạy trước CAST. Nhưng SQL optimizer không bảo đảm thứ tự đánh giá các conjunct theo thứ tự văn bản. CAST vẫn có thể được đánh giá với giá trị không hợp lệ tùy database và plan.

Nếu đưa CAST xuống gần scan hoặc thay đổi thứ tự filter, lỗi có thể xuất hiện ở row trước đó chưa bị đánh giá.

Cách tốt hơn là dùng hàm chuyển đổi an toàn được dialect hỗ trợ, lưu dữ liệu đã validate hoặc biểu diễn phép parse như một phép toán có kết quả Option/Result trong IR.

Không dựa vào thứ tự AND để bảo vệ một biểu thức có thể ném lỗi.

## 20. Volatile và non-deterministic functions

Các function như random(), current_timestamp hoặc function đọc trạng thái ngoài có thể không thuần.

Di chuyển hoặc đánh giá lại chúng có thể đổi kết quả:

- random() có thể trả giá trị khác mỗi lần gọi.
- current_timestamp có thể được định nghĩa theo statement, transaction hoặc lần gọi tùy engine.
- Function ngoài có thể đọc trạng thái thay đổi.
- Function có side effect có thể ghi log hoặc gọi dịch vụ.

Optimizer chỉ nên reorder hoặc duplicate expression khi semantics của function cho phép. Một cách an toàn là đánh dấu function bằng metadata như immutable, stable hoặc volatile theo mô hình của engine.

Nếu một giá trị thời gian cần nhất quán trong toàn truy vấn, truyền nó như parameter hoặc statement context thay vì để mỗi node tự đọc clock.

## 21. SQL ba giá trị logic và điều kiện pushdown

SQL predicate có thể cho TRUE, FALSE hoặc UNKNOWN. WHERE chỉ giữ row mà điều kiện là TRUE.

Ví dụ:

~~~sql
NULL = 5       -- UNKNOWN
NULL <> 5      -- UNKNOWN
NULL IS NULL   -- TRUE
~~~

Một rewrite hợp lệ phải giữ cách xử lý UNKNOWN. Các phép biến đổi Boolean hai giá trị không phải lúc nào cũng giữ nguyên khi có NULL.

Ví dụ, luật loại trừ trung gian trong Boolean hai giá trị:

~~~text
p OR NOT p
~~~

luôn cho TRUE trong logic hai giá trị. Nhưng nếu p là UNKNOWN trong SQL, biểu thức trên cũng là UNKNOWN, không phải TRUE. Vì vậy optimizer không thể áp dụng mọi luật Boolean hai giá trị mà bỏ qua NULL.

Ngược lại, hai biểu thức:

~~~sql
NOT (x = 5)
~~~

và:

~~~sql
x <> 5
~~~

cho cùng kết quả trong phép so sánh SQL thông thường, kể cả khi x là NULL (cả hai trả UNKNOWN). Ví dụ này cho thấy cần kiểm tra truth table của từng phép rewrite, không chỉ dựa vào hình thức.

IR nên biểu diễn nullability và semantics rõ ràng. Backend không nên giả định mọi predicate chỉ có true hoặc false.

## 22. Type coercion và phép chuyển đổi ngầm

Hai backend có thể ép kiểu khác nhau:

- String sang number.
- Integer sang decimal.
- Timestamp sang date.
- Text sang enum.
- Numeric có precision khác nhau.

Ví dụ cột text lưu số có thể được so sánh với literal numeric. Database có thể tự cast theo dialect. Khi predicate được đẩy xuống một connector khác, phép cast có thể không tồn tại hoặc có quy tắc lỗi khác.

Compiler cần:

- Resolve kiểu hai vế.
- Chèn cast tường minh vào IR khi semantics đã định nghĩa.
- Kiểm tra overflow và precision.
- Chỉ pushdown cast nếu backend có phép tương đương.
- Giữ residual filter nếu không thể dịch chính xác.

Không để mỗi backend tự suy luận coercion theo mặc định khác nhau.

## 23. Collation, case sensitivity và Unicode

So sánh chuỗi có thể phụ thuộc collation:

- Có phân biệt hoa thường không?
- Có phân biệt dấu không?
- Unicode được normalize theo dạng nào?
- Thứ tự sắp xếp dựa trên locale nào?
- Có coi hai chuỗi tương đương theo quy tắc ngôn ngữ không?

Java String.equals và database collation không phân biệt hoa thường có thể cho kết quả khác nhau.

Nếu DSL có predicate:

~~~text
customer.name == "Nguyen Van A"
~~~

thì semantics so sánh phải được xác định. Nếu SQL backend dùng collation khác với Java backend, không thể khẳng định hai kết quả tương đương.

Chỉ pushdown string predicate khi collation và normalization của source/backend tương thích, hoặc compiler có thể tạo phép so sánh tương đương rõ ràng.

## 24. Timezone và timestamp semantics

Điều kiện:

~~~text
createdAt >= startOfDay
~~~

phụ thuộc kiểu timestamp và timezone:

- Instant là một điểm trên timeline.
- LocalDateTime không có timezone.
- Timestamp without time zone và timestamp with time zone có semantics khác nhau theo database.
- startOfDay phải xác định timezone.

Khi đẩy predicate xuống database, compiler phải bind cùng một instant hoặc chuyển đổi theo timezone đã khai báo. Không dùng timezone mặc định của máy database thay cho context nghiệp vụ.

Nếu hai backend dùng precision timestamp khác nhau, so sánh ở biên microsecond/nanosecond có thể khác. Đây là trường hợp cần có test riêng.

## 25. Decimal precision và rounding

Một predicate trên tiền hoặc số thập phân có thể thay đổi nếu backend làm tròn khác:

~~~text
order.total >= 10.005
~~~

Java BigDecimal, SQL DECIMAL và connector có thể dùng precision/scale khác nhau. Nếu một backend cast về DECIMAL(10,2), giá trị có thể bị làm tròn hoặc từ chối.

Compiler phải biết:

- Precision và scale của field.
- Kiểu literal.
- Quy tắc cast.
- Rounding mode.
- Overflow behavior.

Không nên pushdown phép tính tài chính nếu chưa chứng minh được cùng semantics về độ chính xác.

## 26. Predicate pushdown tới connector hoặc nguồn dữ liệu ngoài

Trong hệ thống liên kết nhiều nguồn, query engine có thể gửi một phần điều kiện tới connector:

~~~text
Query engine
    |
    v
Logical plan
    |
    v
Connector capability check
    |
    +---- Supported predicates ----> Remote source
    |
    +---- Unsupported predicates --> Local residual filter
~~~

Ví dụ query engine đọc dữ liệu từ object storage, REST API, search service hoặc database ngoài. Connector có thể hỗ trợ một số phép so sánh và không hỗ trợ các function khác.

Compiler cần biết connector hỗ trợ:

- Comparison operators.
- AND/OR/NOT.
- IN và BETWEEN.
- Null checks.
- String functions.
- Date/time operations.
- Cast và decimal arithmetic.
- Collation hoặc timezone.
- Projection và aggregation.

Capability phải được khai báo theo phiên bản connector và source. Không giả định mọi nguồn có cùng semantics.

## 27. Residual filter: phần điều kiện còn lại ở engine

Nếu chỉ một phần predicate được pushdown, phần chưa được hỗ trợ phải tiếp tục được thực hiện ở tầng engine:

~~~text
Original predicate:
  status = PAID
  AND customRiskScore(customer) >= 80

Remote source supports:
  status = PAID

Plan:
  Remote Scan with status = PAID
       |
       v
  Local residual filter:
       customRiskScore(customer) >= 80
~~~

Residual filter là điều kiện còn lại sau khi pushdown. Nó bảo đảm những predicate không được thực hiện ở nguồn vẫn được đánh giá.

Không được bỏ phần residual chỉ vì connector đã nhận một phần query. Nếu compiler không thể dịch một conjunct, nó phải giữ conjunct đó ở plan local hoặc từ chối query nếu không có cách thực thi đúng.

## 28. Partial pushdown và tính đầy đủ của kết quả

Một phép pushdown an toàn phải bảo đảm:

1. Mọi row bị remote source loại bỏ chắc chắn không thể thỏa predicate gốc.
2. Mọi row có thể thỏa predicate gốc vẫn được trả về để residual filter kiểm tra.
3. Kiểu dữ liệu và semantics so sánh không làm mất row hợp lệ.
4. Không có giới hạn remote như top-N hoặc page-size làm cắt mất candidate.
5. Pagination và continuation token vẫn duy trì tập kết quả đầy đủ.

Nếu remote source lọc quá chặt và trả về một tập con của những row có thể thỏa predicate gốc, các row hợp lệ đã bị loại sẽ không thể được local residual khôi phục.

Nếu remote filter là prefilter rộng hơn, tức trả về một tập bao gồm mọi row có thể thỏa predicate gốc và có thể kèm thêm row không phù hợp, local residual có thể loại các row dư. Đây là cách tiếp cận bảo thủ khi source không hỗ trợ chính xác toàn bộ semantics.

## 29. Partition pruning khác với predicate pushdown

Partition pruning loại bỏ toàn bộ partition không thể chứa row phù hợp. Predicate pushdown áp dụng điều kiện gần nơi đọc dữ liệu hơn.

Ví dụ bảng được partition theo ngày:

~~~text
orders/
  year=2025/month=12/
  year=2026/month=01/
  year=2026/month=02/
  year=2026/month=03/
~~~

Query:

~~~sql
WHERE created_at >= DATE '2026-02-01'
  AND created_at < DATE '2026-03-01'
~~~

có thể cho phép engine chỉ đọc partition tháng 02 nếu partition metadata và predicate tương thích.

Trong partition được chọn, engine vẫn có thể phải đọc và lọc row. Partition pruning giảm phạm vi scan; row-level predicate pushdown giảm dữ liệu bên trong phạm vi đó.

## 30. Index, zone map và row-group pruning

Các storage engine có thể bỏ qua dữ liệu bằng metadata:

- B-tree hoặc hash index xác định vị trí row phù hợp.
- Zone map lưu min/max của block.
- Column statistics giúp xác định block không thể thỏa predicate.
- Columnar row group có metadata cho từng cột.
- Bloom filter có thể loại block chắc chắn không chứa giá trị cần tìm.

Ví dụ một row group có total trong khoảng 10 đến 50. Predicate total >= 100 cho phép bỏ qua group đó.

Các kỹ thuật này khác nhau về độ chính xác:

- Index có thể định vị candidate row.
- Min/max metadata loại block chắc chắn không phù hợp.
- Bloom filter thường không có false negative nhưng có thể có false positive.

Pushdown chỉ là cơ hội để storage dùng các cơ chế đó; không bảo đảm mọi predicate đều tận dụng được index.

## 31. Sargability và hình dạng predicate

Predicate có thể đúng nhưng không tận dụng index nếu bọc cột trong function:

~~~sql
WHERE DATE(created_at) = DATE '2026-02-01'
~~~

Tùy database, biểu thức này có thể không dùng được index trên created_at.

Một dạng có thể sargable hơn:

~~~sql
WHERE created_at >= TIMESTAMP '2026-02-01 00:00:00'
  AND created_at <  TIMESTAMP '2026-02-02 00:00:00'
~~~

Điều kiện khoảng giữ semantics nếu timezone và precision được xác định đúng. Không nên tự viết lại nếu DATE(created_at) có semantics khác do timezone.

Các trường hợp khác:

- LIKE '%suffix' thường khó dùng B-tree index.
- Cast trên indexed column có thể cản index usage.
- OR trên nhiều cột có thể cần bitmap/index strategy.
- Range predicate có thể phù hợp với index hơn function call.

Sargability là thuộc tính liên quan đến khả năng backend dùng access path, không phải điều kiện để phép rewrite luôn đúng.

## 32. Selectivity và chi phí đánh giá

Selectivity là tỷ lệ row dự kiến còn lại sau predicate:

\[
selectivity(p) =
\frac{estimatedRowsAfterFilter}{estimatedRowsBeforeFilter}
\]

Predicate có selectivity 0.01 giữ lại khoảng 1% row. Predicate có selectivity 0.9 giữ lại khoảng 90%.

Tuy nhiên, filter có selectivity thấp chưa chắc luôn nên chạy trước. Cần xét:

- Chi phí đánh giá predicate.
- Có index hoặc partition pruning không.
- Dữ liệu phải giải mã bao nhiêu.
- Có thể thực hiện tại source với chi phí thấp không.
- Kết quả có giảm network transfer không.
- Predicate có thể chạy an toàn trước operator hiện tại không.

Một predicate rất đắt như gọi mô hình hoặc dịch vụ ngoài có thể không nên chạy trên hàng triệu row nếu một filter rẻ hơn có thể giảm dữ liệu trước.

## 33. Cost-based optimizer và statistics

Optimizer có thể ước lượng chi phí nhiều plan:

~~~text
Plan A:
  Scan all rows
  Filter locally
  Transfer large result

Plan B:
  Index/partition scan
  Filter at source
  Transfer small result
~~~

Ước lượng phụ thuộc:

- Row count.
- Histogram và data distribution.
- Distinct value count.
- Null fraction.
- Correlation giữa các cột.
- Index và partition metadata.
- Network cost.
- CPU/memory cost.
- Source latency và connector throughput.

Statistics cũ hoặc thiếu có thể khiến optimizer chọn sai. Cần cập nhật statistics và đối chiếu estimated rows với actual rows khi phân tích plan.

## 34. Thứ tự đánh giá nhiều predicate

Với predicate thuần, độc lập và không có lỗi quan sát được, optimizer có thể chọn thứ tự đánh giá theo cost/selectivity.

Ví dụ:

~~~text
P1: status == PAID
P2: expensiveRiskScore(customer) >= 80
P3: createdAt >= cutoff
~~~

Nếu P1 và P3 rẻ, có thể dùng chúng để giảm candidate trước khi gọi P2.

Nhưng không nên viết logic phụ thuộc vào việc P1 luôn chạy trước P2 chỉ vì source đặt P1 trước. SQL optimizer có quyền biến đổi biểu thức theo semantics.

Nếu P2 có side effect hoặc có thể ném lỗi với một số input, cần thiết kế function an toàn hoặc chuyển logic ra khỏi predicate. Không dùng thứ tự AND để bảo đảm function chỉ chạy sau một điều kiện guard.

## 35. Predicate có side effect không phù hợp với optimizer

Một predicate nên được mô hình hóa như phép tính thuần:

~~~java
boolean isEligible(Order order)
~~~

nếu optimizer được phép:

- Reorder.
- Duplicate.
- Pushdown.
- Cache result.
- Evaluate in parallel.

Một predicate gửi email, ghi audit hoặc gọi payment gateway không còn là điều kiện thuần. Đẩy nó qua join hoặc đánh giá lại có thể tạo side effect nhiều lần hoặc bỏ qua side effect.

Hãy tách decision khỏi action. Predicate xác định row hoặc đối tượng phù hợp; một tầng workflow riêng thực hiện command.

## 36. Bảo toàn security predicate

Một query nhiều tenant có thể luôn cần điều kiện:

~~~sql
tenant_id = :currentTenant
~~~

Đây là điều kiện bảo mật, không chỉ là filter tối ưu. Optimizer có thể pushdown nó để giảm dữ liệu, nhưng không được bỏ hoặc thay thế bằng một điều kiện do người dùng cung cấp.

Các nguyên tắc:

- Security predicate được gắn ở một tầng tin cậy.
- User predicate chỉ được kết hợp bằng AND theo contract.
- Không cho user override tenant scope.
- Mọi backend phải thực thi cùng access-control semantics.
- Residual filter không được làm lộ row trước khi áp dụng quyền.
- Explain/log không tiết lộ tenant data hoặc secret.

Nếu database có row-level security, cần xác định policy được áp dụng trong cùng session/role và connector có giữ identity context hay không.

Pushdown không được biến thành lỗ hổng bằng cách chuyển query sang một backend không áp dụng cùng security boundary.

## 37. Pushdown trong hệ thống phân tán

Trong query engine phân tán, dữ liệu có thể nằm ở nhiều node hoặc nguồn khác nhau:

~~~text
Coordinator
    |
    +----> Worker A / Source A
    |
    +----> Worker B / Source B
    |
    +----> Worker C / Source C
              |
              v
       Partial results
              |
              v
        Coordinator
~~~

Pushdown có thể giảm dữ liệu gửi từ source về coordinator. Nhưng cần xem xét:

- Các worker có cùng schema/version không?
- Snapshot có nhất quán không?
- Predicate có cùng semantics ở mọi source không?
- Pagination có bỏ sót row khi dữ liệu thay đổi không?
- Một source có trả kết quả stale không?
- Retry một partition có tạo duplicate không?

Khi source không hỗ trợ transaction snapshot chung, kết quả có thể là best-effort hoặc eventual-consistent. Hợp đồng query cần nói rõ.

## 38. Pushdown qua REST hoặc search API

Một REST API có thể hỗ trợ query parameters:

~~~http
GET /orders?status=PAID&createdAfter=2026-02-01
~~~

Connector có thể push các điều kiện này xuống server. Nhưng API có thể:

- Chỉ hỗ trợ một số filter.
- Giới hạn page size.
- Dùng semantics timezone khác.
- Không bảo đảm stable ordering khi phân trang.
- Áp dụng default filter hoặc permission riêng.
- Trả dữ liệu eventual-consistent.

Connector phải phân biệt filter đã được remote chấp nhận với filter vẫn cần local evaluation. Nếu API silently ignores một query parameter, compiler không được coi predicate đã pushdown thành công.

Nên kiểm tra capability qua contract hoặc response metadata đáng tin cậy, không suy đoán từ việc request HTTP trả 200.

## 39. Pushdown và pagination

Khi source phân trang, mỗi page có thể có continuation token. Nếu filter được áp dụng ở remote, token phải tiếp tục trên tập kết quả đã lọc.

Nếu local engine lọc sau khi nhận page, một page có thể không chứa đủ số row hợp lệ. Connector cần tiếp tục lấy page cho tới khi đủ kết quả hoặc hết dữ liệu.

Không được nhầm page size với LIMIT của truy vấn. Page size chỉ là kích thước lô truyền tải; LIMIT là giới hạn semantics của kết quả.

Nếu sort key không ổn định hoặc dữ liệu thay đổi giữa các page, có thể thiếu hoặc lặp row. Dùng stable ordering, cursor hoặc snapshot token nếu source hỗ trợ.

## 40. Connector negotiation và residual plan

Một giao thức pushdown nên trả lời:

- Predicate nào được chấp nhận?
- Predicate nào được chuyển đổi chính xác?
- Predicate nào bị từ chối?
- Remote source dùng collation/timezone/type nào?
- Projection nào được pushdown?
- Aggregation hoặc limit nào được hỗ trợ?
- Có thể xác nhận query đã áp dụng filter không?

Kết quả negotiation có thể là:

~~~text
Requested:
  status = PAID
  total >= 100 USD
  customRiskScore(customer) >= 80

Accepted remotely:
  status = PAID
  total >= 100 USD

Residual locally:
  customRiskScore(customer) >= 80
~~~

Plan phải ghi rõ phần nào chạy ở đâu. Nếu remote từ chối một điều kiện bắt buộc vì không có fallback local, query cần fail thay vì trả kết quả không đầy đủ.

## 41. Khi pushdown không có lợi

Pushdown không luôn làm query nhanh hơn:

- Predicate remote quá tốn CPU.
- Source không có index và phải scan toàn bộ dữ liệu.
- Remote source bị giới hạn throughput.
- Gửi nhiều request nhỏ gây overhead.
- Predicate làm mất khả năng dùng cache hoặc materialized view.
- Connector dịch query thành nhiều call tuần tự.
- Network latency cao hơn chi phí lọc local trên tập dữ liệu nhỏ.

Optimizer nên ước lượng tổng cost:

\[
Cost =
SourceScan + RemoteFilter + Transfer + LocalFilter + Downstream
\]

Không chỉ so sánh số row bị loại. Cần đo thời gian, CPU, network, số request và độ trễ tail.

## 42. Materialized view và precomputed filter

Nếu cùng predicate hoặc tập dữ liệu con được sử dụng thường xuyên, materialized view hoặc index có thể hiệu quả hơn việc đánh giá lại mỗi lần.

Ví dụ:

~~~sql
CREATE MATERIALIZED VIEW paid_orders AS
SELECT id, customer_id, total, created_at
FROM orders
WHERE status = 'PAID';
~~~

Query có thể đọc view đã materialize. Nhưng phải quản lý freshness và refresh policy. Một view stale có thể trả kết quả sai so với query trên dữ liệu hiện tại.

Materialized view là một chiến lược lưu trữ/tính trước; predicate pushdown là một phép tối ưu plan. Chúng có thể phối hợp nhưng không phải cùng một kỹ thuật.

## 43. Quan sát query plan

Để biết predicate có thực sự được pushdown, cần xem plan:

~~~text
RemoteScan(orders)
  pushedFilters:
    status = PAID
    total >= 100 USD
  outputColumns:
    id, customer_id, total

RemoteScan(customers)
  outputColumns:
    id, risk_factors

Join:
  orders.customer_id = customers.id

LocalFilter:
  customRiskScore(customer) >= 80

Project:
  id, total
~~~

Plan tốt nên hiển thị:

- Pushed filters.
- Residual filters.
- Source/connector thực thi.
- Estimated rows và actual rows.
- Columns được đọc.
- Partition được chọn/bỏ.
- Index hoặc access path.
- Network bytes.
- Thời gian từng stage.

Nếu explain chỉ hiển thị một Filter node chung, cần xem thêm query do connector gửi hoặc explain của database.

## 44. EXPLAIN và EXPLAIN ANALYZE

EXPLAIN thường hiển thị plan được database dự kiến dùng. EXPLAIN ANALYZE thường thực thi query và bổ sung số liệu thực tế; cú pháp và tác dụng cụ thể phụ thuộc database.

Ví dụ dạng khái niệm:

~~~sql
EXPLAIN
SELECT id
FROM orders
WHERE status = 'PAID';
~~~

Khi cần actual rows:

~~~sql
EXPLAIN ANALYZE
SELECT id
FROM orders
WHERE status = 'PAID';
~~~

EXPLAIN ANALYZE có thể thực sự chạy query và gây tải lên hệ thống. Chỉ dùng trên môi trường và dữ liệu phù hợp; với query có side effect hoặc function không thuần, cần đánh giá trước.

So sánh estimated rows với actual rows để phát hiện statistics sai hoặc cardinality estimation kém.

## 45. Kiểm thử correctness của predicate pushdown

Một cách kiểm tra là so sánh kết quả giữa:

1. Query gốc chạy với filter ở tầng ngoài.
2. Query đã rewrite với filter được pushdown.

Trên cùng snapshot dữ liệu, kết quả phải tương đương theo contract.

Test cần bao gồm:

- Row khớp và không khớp.
- NULL ở mọi cột liên quan.
- Giá trị biên.
- Duplicate rows.
- Outer join không có match.
- Empty relation.
- Decimal precision.
- Timezone và timestamp boundary.
- Collation/case sensitivity.
- Predicate có cast hoặc function.
- Pagination và limit.

Không chỉ so sánh số lượng row. Hãy so sánh tập kết quả, duplicate semantics, null và ordering nếu ordering thuộc contract.

## 46. Differential testing giữa local và remote execution

Nếu connector có thể chạy predicate local và remote, tạo cùng dữ liệu thử rồi so sánh:

~~~text
Test data snapshot
       |
       +--------------------+
       |                    |
       v                    v
Local evaluator        Remote pushdown
       |                    |
       v                    v
Local result           Remote result
       |                    |
       +---------+----------+
                 |
                 v
          Compare semantics
~~~

Các trường hợp nên có:

- String collation khác nhau.
- NULL và missing field.
- Cast thất bại.
- Decimal overflow.
- Unit conversion.
- Date/time timezone.
- Function được hỗ trợ một phần.
- OR kết hợp predicate hỗ trợ và không hỗ trợ.
- Page boundary và source mutation.

Nếu remote result là superset có chủ đích, local residual phải tạo ra kết quả cuối tương đương query gốc. Nếu remote result là subset do lọc quá chặt, residual không thể sửa được.

## 47. Kiểm thử tính tương đương bằng dữ liệu ngẫu nhiên

Property-based testing có thể sinh relation nhỏ với:

- Nhiều giá trị trùng.
- NULL.
- Phân phối skew.
- Chuỗi Unicode.
- Timestamp sát biên.
- Decimal với scale khác nhau.

Sau đó chạy query gốc và query đã rewrite, so sánh kết quả.

Với outer join, aggregation và limit, generator cần tạo cả trường hợp có/không có match, nhóm rỗng, nhiều row cùng key và thứ tự tie.

Các test này thường phát hiện lỗi rewrite mà ví dụ dữ liệu đơn giản không bao phủ.

## 48. Đo hiệu năng một cách có kiểm soát

Benchmark pushdown nên đo:

- Rows scanned tại source.
- Rows returned từ source.
- Rows bị residual filter loại.
- Bytes truyền qua network.
- CPU ở source và coordinator.
- Số request/page.
- Database execution time.
- Application processing time.
- Peak memory.
- P50/P95/P99 latency.

So sánh trên cùng data snapshot, cùng cache condition và workload tương đương. Chạy cả warm-cache và cold-cache nếu đó là hai trạng thái vận hành quan trọng.

Một lần chạy nhanh hơn chưa đủ kết luận. Cần lặp lại và kiểm tra biến thiên, đặc biệt với query phân tán hoặc source ngoài.

## 49. Ví dụ end-to-end: lọc đơn hàng trước khi join

Yêu cầu: lấy đơn hàng đã thanh toán trong 30 ngày gần nhất, cùng tên khách hàng.

Query:

~~~sql
SELECT o.id, o.total, c.name
FROM orders AS o
JOIN customers AS c
  ON c.id = o.customer_id
WHERE o.status = 'PAID'
  AND o.created_at >= ?
  AND c.country = 'VN';
~~~

Logical plan ban đầu:

~~~text
Project(o.id, o.total, c.name)
       |
Filter(o.status = PAID
       AND o.created_at >= cutoff
       AND c.country = VN)
       |
Join(o.customer_id = c.id)
      / \
Orders Customers
~~~

Plan đã pushdown:

~~~text
Project(o.id, o.total, c.name)
       |
Join(o.customer_id = c.id)
      / \
     /   \
Filter   Filter
Orders   Customers
status   country
= PAID   = VN
and
created_at >= cutoff
~~~

Điều kiện trên orders và customers được áp dụng trước inner join. Join vẫn dùng khóa customer_id/id. Nếu tất cả phép so sánh giữ semantics và predicate thuần, hai plan cho cùng kết quả.

## 50. Điều kiện để phép rewrite đúng

Trước khi pushdown, compiler hoặc optimizer nên xác minh:

1. Predicate chỉ tham chiếu các cột có sẵn ở vị trí mới.
2. Predicate có thể được biểu diễn chính xác ở backend đích.
3. Kiểu dữ liệu, cast và đơn vị không đổi semantics.
4. NULL/UNKNOWN được xử lý giống nhau.
5. Collation, timezone và precision tương thích.
6. Operator không tạo side effect hoặc phụ thuộc evaluation order.
7. Phép toán qua join/aggregate/window/limit có luật rewrite hợp lệ.
8. Outer join giữ đúng null-extension và preserved rows.
9. Connector không loại nhầm row trước residual filter.
10. Pagination và snapshot không làm mất hoặc lặp dữ liệu.
11. Security predicate vẫn được áp dụng ở boundary tin cậy.
12. Plan có thể giải thích phần pushdown và residual.

Nếu không chứng minh được điều kiện cần thiết, giữ predicate ở vị trí ban đầu hoặc từ chối pushdown. Không nên ưu tiên hiệu năng hơn correctness.

## 51. Những anti-pattern thường gặp

| Anti-pattern | Rủi ro | Cách khắc phục |
| --- | --- | --- |
| Đẩy mọi WHERE xuống scan | Đổi semantics qua LIMIT/outer join | Dùng luật rewrite theo operator |
| Chuyển predicate outer-join từ WHERE vào ON | Giữ lại row NULL không mong muốn | Phân tích preserved/null-supplying side |
| Đẩy HAVING aggregate xuống WHERE | Thay đổi tập nhóm | Tách predicate trên grouping key và aggregate |
| Dựa vào thứ tự AND để tránh lỗi | Optimizer có thể reorder | Dùng conversion an toàn |
| Bỏ residual filter | Trả row không thỏa query gốc | Giữ phần chưa pushdown |
| Tin HTTP 200 là filter đã áp dụng | Source có thể bỏ qua parameter | Xác minh capability/response contract |
| Pushdown khác collation | Kết quả local/remote khác | Chuẩn hóa semantics hoặc giữ local |
| Coi LIMIT như page size | Mất row hoặc đổi kết quả | Phân biệt result limit và transport paging |
| Bỏ tenant predicate khi rewrite | Rò dữ liệu tenant | Bảo vệ security filter ở trusted layer |
| Chỉ đo số row | Bỏ qua CPU/network/latency | Đo end-to-end và từng stage |

## 52. Checklist review predicate pushdown

Khi review một rewrite hoặc query plan, hãy hỏi:

- Predicate đang nằm trước hay sau operator nào?
- Nó phụ thuộc vào cột nào?
- Có thể tách thành predicate theo từng input không?
- Operator là inner join, outer join, aggregate, distinct, window hay limit?
- Có NULL hoặc missing values không?
- Có cast, function, collation hoặc timezone phụ thuộc backend không?
- Predicate có thuần và deterministic không?
- Backend công bố capability chính xác không?
- Có residual filter không?
- Remote source có bảo đảm pagination và snapshot không?
- Security filter có còn được áp dụng không?
- Explain plan cho thấy filter thực sự chạy ở đâu?
- Test đã so sánh kết quả gốc và kết quả rewrite chưa?
- Benchmark có dùng dữ liệu đại diện và đo network/CPU không?

## Kết luận

Đẩy điều kiện lọc về sớm giúp giảm row phải đọc, join, aggregate, truyền qua network và xử lý ở các tầng sau. Với scan và inner join, nhiều predicate có thể được pushdown khi chúng chỉ tham chiếu input tương ứng và giữ nguyên semantics. Với outer join, aggregation, window, DISTINCT, LIMIT và correlated subquery, cần các luật rewrite riêng.

Một phép pushdown chỉ đúng khi bảo toàn kiểu dữ liệu, NULL, collation, timezone, precision, evaluation behavior, pagination, snapshot và security boundary. Khi backend chỉ hỗ trợ một phần predicate, phần còn lại phải được giữ dưới dạng residual filter; không được bỏ điều kiện hoặc để source lọc quá chặt làm mất row hợp lệ. Hãy kết hợp capability negotiation, explain plan, differential testing và benchmark để đạt hiệu năng tốt mà không thay đổi kết quả nghiệp vụ.
