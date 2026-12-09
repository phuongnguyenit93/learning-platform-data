# Phân biệt hợp thành ý nghĩa với ghép nối chuỗi ký tự

Khi một ứng dụng cần kết hợp nhiều điều kiện, có hai cách làm dễ bị nhầm lẫn. Cách thứ nhất là ghép các đoạn văn bản lại với nhau, chẳng hạn nối chuỗi SQL hoặc biểu thức DSL. Cách thứ hai là kết hợp các đặc tả có cấu trúc và quy tắc rõ ràng, chẳng hạn AND hai predicate, ghép hai node trong query tree hoặc kết hợp hai schema bằng allOf.

Hai cách có thể tạo ra văn bản cuối cùng trông giống nhau, nhưng không có cùng mức bảo đảm. Ghép chuỗi chỉ thao tác trên ký tự; nó không tự hiểu kiểu dữ liệu, phạm vi biểu thức, thứ tự ưu tiên toán tử, tham số, quan hệ bảng hoặc ý nghĩa của từng điều kiện. Hợp thành ngữ nghĩa kết hợp các thành phần theo quy tắc của miền: A AND B là giao của hai điều kiện, một query node có kiểu chỉ nhận các operand hợp lệ, còn một schema union xác định rõ instance được phép thuộc biến thể nào.

Trong lập trình khai báo, specification là mô tả ý định có thể được engine diễn giải. Hợp thành tốt giữ được cấu trúc và ý nghĩa của từng phần, giúp kiểm tra, tối ưu, tái sử dụng và sinh ra biểu diễn cuối cùng một cách an toàn. Bài này tập trung vào sự khác nhau giữa **composition theo semantics** và **concatenation theo văn bản**, đặc biệt trong predicate Java, SQL, query builder, DSL và schema.

## 1. Ghép chuỗi chỉ biết ký tự, không biết ý nghĩa

Giả sử màn hình tìm kiếm đơn hàng có hai điều kiện:

- Chỉ lấy đơn hàng đã thanh toán.
- Tổng tiền lớn hơn 500.000 đồng.

Một cách ghép SQL trực tiếp:

~~~java
String where = "status = 'PAID'";
where += " AND total > 500000";

String sql = "SELECT * FROM orders WHERE " + where;
~~~

Đoạn mã tạo ra một chuỗi SQL. Chuỗi đó có thể chạy được trong ví dụ đơn giản, nhưng chương trình không có cấu trúc riêng để biết status là enum, total là decimal, hai điều kiện được nhóm ra sao hoặc giá trị nào là dữ liệu đầu vào của người dùng.

Khi thêm bộ lọc tùy chọn, mã thường phát triển thành nhiều nhánh nối chuỗi:

~~~java
String where = "WHERE 1 = 1";

if (status != null) {
    where += " AND status = '" + status + "'";
}
if (minTotal != null) {
    where += " AND total >= " + minTotal;
}
if (customerName != null) {
    where += " AND customer_name LIKE '%" + customerName + "%'";
}
~~~

Ở đây, dữ liệu và cú pháp SQL bị trộn lẫn. Nếu giá trị chứa dấu nháy hoặc đoạn SQL đặc biệt, truy vấn có thể bị lỗi hoặc bị chèn thêm điều kiện ngoài ý muốn. Ngoài ra, việc tự ghép chuỗi khiến logic dấu ngoặc, khoảng trắng, alias và thứ tự ưu tiên phải được quản lý thủ công.

Ghép chuỗi vẫn là thao tác hợp lệ để tạo văn bản. Vấn đề là xem chuỗi văn bản như thể nó đã là một specification có kiểu và đã được xác thực.

## 2. Hợp thành ngữ nghĩa kết hợp các điều kiện theo đại số của chúng

Một predicate mô tả điều kiện đúng/sai trên một giá trị. Hai predicate có thể được kết hợp bằng các toán tử logic:

~~~java
import java.math.BigDecimal;
import java.util.function.Predicate;

Predicate<Order> paid =
    order -> order.status() == OrderStatus.PAID;

Predicate<Order> highValue =
    order -> order.total().compareTo(new BigDecimal("500000")) > 0;

Predicate<Order> eligible = paid.and(highValue);
~~~

eligible có nghĩa một Order chỉ được chọn nếu cả paid và highValue đều đúng. Chương trình kết hợp hai đối tượng predicate bằng API có semantics xác định, không phải tự ghép hai đoạn Java source thành chuỗi.

Đoạn code giả định kiểu Order và OrderStatus của ứng dụng đã tồn tại. Predicate và BigDecimal là kiểu Java chuẩn; ví dụ chỉ minh họa cách kết hợp điều kiện.

Các toán tử cơ bản:

| Phép kết hợp | Ý nghĩa |
|---|---|
| A.and(B) | A và B đều đúng |
| A.or(B) | A hoặc B đúng |
| A.negate() | A không đúng |
| allOf(A, B, C) | Tất cả điều kiện phải đúng |
| anyOf(A, B, C) | Ít nhất một điều kiện đúng |

Với predicate thuần, các quy tắc đại số quen thuộc có thể áp dụng:

- AND có tính kết hợp: (A AND B) AND C tương đương A AND (B AND C).
- OR có tính kết hợp.
- AND và OR có tính giao hoán trong logic Boolean thuần: A AND B tương đương B AND A.
- true là phần tử đơn vị của AND; false là phần tử đơn vị của OR.
- Có thể áp dụng luật De Morgan: NOT (A AND B) tương đương NOT A OR NOT B.

Các quy tắc này tạo cơ sở để engine chuẩn hóa hoặc tối ưu specification. Tuy nhiên, chúng chỉ giữ nguyên ý nghĩa khi các biểu thức có semantics tương ứng và không dựa vào side effect hoặc thứ tự đánh giá.

## 3. Hợp thành không đồng nghĩa với gọi từng hàm theo thứ tự

Trong Java, Predicate.and và Predicate.or dùng short-circuit evaluation:

~~~java
Predicate<Order> eligible = paid.and(highValue);
~~~

Nếu paid trả false, highValue không cần được gọi. Nếu paid trả true, highValue mới được đánh giá. Đây là semantics của API Java.

Vì vậy, predicate nên thuần và không có side effect. Không nên viết:

~~~java
Predicate<Order> first = order -> {
    auditLog.add("checked status");
    return order.status() == OrderStatus.PAID;
};
~~~

Rồi giả định auditLog luôn có một entry cho mỗi order khi kết hợp với predicate khác. Short-circuit có thể làm nhánh sau không chạy; việc đổi thứ tự kết hợp có thể thay đổi side effect.

Trong SQL, optimizer có thể biến đổi thứ tự hoặc cách thực thi các điều kiện. Không được dựa vào việc điều kiện A chắc chắn được đánh giá trước B để bảo vệ một biểu thức có side effect hoặc có thể lỗi. SQL predicate nên biểu diễn điều kiện dữ liệu, không nên dùng thứ tự thực thi ngầm làm một phần logic nghiệp vụ.

## 4. Dấu ngoặc và precedence là một phần của semantics

Xét điều kiện:

~~~sql
tenant_id = ?
AND status = ?
OR total > ?
~~~

Theo precedence thông thường, AND được đánh giá trước OR. Biểu thức có nghĩa:

~~~sql
(tenant_id = ? AND status = ?)
OR total > ?
~~~

Nếu ý định là chỉ lấy dữ liệu thuộc tenant hiện tại, sau đó trong tenant đó chọn đơn đã thanh toán hoặc có tổng tiền cao, biểu thức đúng phải là:

~~~sql
tenant_id = ?
AND (status = ? OR total > ?)
~~~

Hai biểu thức không tương đương. Biểu thức thứ nhất có thể cho phép một đơn có total cao từ tenant khác lọt vào kết quả. Nếu điều kiện tenant là ranh giới bảo mật, lỗi nhóm ngoặc có thể trở thành lỗi rò rỉ dữ liệu.

Một AST hoặc query builder giữ node AND/OR và operand riêng có thể sinh dấu ngoặc phù hợp. Nếu ghép chuỗi, người viết phải tự bảo đảm mọi fragment có precedence đúng trong ngữ cảnh kết hợp.

## 5. Tham số hóa dữ liệu thay vì nội suy vào SQL

Không nối dữ liệu người dùng vào SQL. Dùng bind parameter:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.math.BigDecimal;

String sql = """
    SELECT id, status, total
    FROM orders
    WHERE status = ?
      AND total >= ?
    """;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, status.name());
    statement.setBigDecimal(2, minTotal);

    try (ResultSet rows = statement.executeQuery()) {
        // Đọc kết quả.
    }
}
~~~

Bind parameter giữ phần dữ liệu tách khỏi cú pháp SQL. Giá trị không thể tự biến thành toán tử hoặc câu lệnh SQL. Database driver xử lý việc truyền giá trị theo kiểu phù hợp.

Parameter binding thường chỉ áp dụng cho **giá trị**, không dùng để thay tên bảng, tên cột, keyword hoặc hướng sort. Nếu người dùng chọn sort field, hãy ánh xạ qua allowlist:

~~~java
String sortColumn = switch (requestedSort) {
    case "created" -> "created_at";
    case "total" -> "total";
    default -> throw new IllegalArgumentException("Unsupported sort field");
};

String sql = "SELECT id, total FROM orders ORDER BY " + sortColumn;
~~~

Tên cột ở đây đến từ một tập giá trị cố định do ứng dụng kiểm soát. Không nối trực tiếp chuỗi tùy ý từ request vào cấu trúc SQL.

Text block trong ví dụ cần Java 15 trở lên. Switch expression trong ví dụ sort cần Java 14 trở lên; với toolchain cũ hơn, có thể dùng switch statement tương đương.

Parameter binding bảo vệ giá trị, nhưng chưa đủ để tạo một query composition tốt. Hệ thống vẫn cần quản lý kiểu, alias, dấu ngoặc, join, projection, pagination và quy tắc kết hợp fragment.

## 6. Query AST giữ cấu trúc thay vì giữ một chuỗi duy nhất

AST (Abstract Syntax Tree) là cây biểu diễn cấu trúc của một biểu thức. Một predicate query có thể được mô hình hóa như:

~~~text
And
├── Equal
│   ├── Column(status)
│   └── Parameter(PAID)
└── GreaterThan
    ├── Column(total)
    └── Parameter(500000)
~~~

Node And biết nó có hai operand; Equal biết so sánh một column với parameter; GreaterThan biết quan hệ thứ tự. Engine có thể kiểm tra kiểu và sinh SQL:

~~~sql
(status = ?) AND (total > ?)
~~~

Giá trị PAID và 500000 được giữ trong danh sách parameter riêng. Nếu đổi thứ tự node hoặc lồng thêm điều kiện, engine vẫn có đủ cấu trúc để sinh dấu ngoặc và bind parameter.

Một query AST có thể được xử lý qua nhiều bước:

1. Parse hoặc nhận các node specification.
2. Kiểm tra tên field, kiểu và operator hợp lệ.
3. Chuẩn hóa biểu thức và nhóm điều kiện.
4. Chọn join hoặc subquery phù hợp.
5. Sinh SQL cùng danh sách parameter.
6. Đưa truy vấn cho database driver thực thi.

Đây là điểm khác biệt quan trọng: engine có thể tối ưu cấu trúc vì nó hiểu node, trong khi một chuỗi SQL tùy ý chỉ có thể được parse lại sau khi đã ghép.

## 7. Query builder có kiểu làm rõ operand hợp lệ

Một API builder có thể biểu diễn query theo kiểu Java:

~~~java
QuerySpec<Order> spec = Query.from(Order.class)
    .where(allOf(
        equal(Order_.status, OrderStatus.PAID),
        greaterThan(Order_.total, new BigDecimal("500000"))
    ))
    .orderBy(descending(Order_.createdAt))
    .limit(50)
    .build();
~~~

Query, QuerySpec, allOf, equal và các field trong ví dụ minh họa một typed DSL; đây không phải API chuẩn của JDK. Generated static metamodel như Order_.total giúp compiler kiểm tra field và kiểu giá trị ở nhiều mức mà chuỗi field name không thể làm.

Một query builder tốt thường giữ riêng:

- Entity/table nguồn.
- Predicate tree.
- Projection/select list.
- Join graph.
- Grouping và aggregate.
- Sort order.
- Limit/offset hoặc cursor.
- Parameter values.

Những thành phần này có quy tắc tương tác riêng. Builder không nên chỉ nối các đoạn SQL rời rạc rồi hy vọng kết quả luôn hợp lệ.

## 8. Spring Data JPA Specification là ví dụ của predicate composition

Spring Data JPA cung cấp Specification<T> để mô tả điều kiện truy vấn theo Criteria API. Có thể kết hợp các specification bằng and, or và not:

~~~java
import java.math.BigDecimal;
import java.util.List;
import org.springframework.data.jpa.domain.Specification;

Specification<Order> paid =
    (root, query, cb) ->
        cb.equal(root.get("status"), OrderStatus.PAID);

Specification<Order> highValue =
    (root, query, cb) ->
        cb.greaterThan(
            root.<BigDecimal>get("total"),
            new BigDecimal("500000"));

Specification<Order> searchable = paid.and(highValue);

List<Order> result = orderRepository.findAll(searchable);
~~~

paid và highValue mô tả predicate trên Criteria API. and tạo specification kết hợp; findAll là điểm repository thực thi query. Việc tạo specification chưa tự truy vấn database.

Ưu điểm là điều kiện có thể được đặt tên, kiểm thử riêng và tái sử dụng. Ví dụ paid, createdAfter(date) hoặc belongsToTenant(tenantId) có thể được kết hợp theo use case.

Trong code production, nên dùng static metamodel hoặc helper có kiểu thay vì chuỗi tên property nếu dự án hỗ trợ. Đồng thời, phải cẩn thận với join, fetch, distinct và count query; composition hai predicate đơn giản không đảm bảo hai specification có thể thêm join/fetch tùy ý mà không tạo query sai hoặc duplicate row.

## 9. Domain specification và query specification không hoàn toàn giống nhau

Tên Specification thường được dùng cho nhiều abstraction:

- **Domain specification** trả lời một đối tượng có thỏa một quy tắc nghiệp vụ không, ví dụ khách hàng có đủ điều kiện nâng hạng.
- **Query specification** mô tả điều kiện để database chọn các hàng, ví dụ đơn hàng có status PAID.
- **Validation specification** mô tả điều kiện một input hoặc object phải thỏa.
- **Policy specification** mô tả chính sách để một engine áp dụng, ví dụ retry hoặc quyền truy cập.

Chúng có thể dùng chung ý tưởng predicate và composition, nhưng không nên trộn semantics. Domain specification có thể gọi logic thuần trên object đã tải; query specification được dịch thành biểu thức database; validation specification tạo violation; policy specification có thể cần engine và lifecycle riêng.

Ví dụ, domain rule gọi customer.hasCreditLimitFor(amount) có thể phụ thuộc trạng thái aggregate. Không thể tự động chuyển mọi method Java như vậy thành SQL predicate. Nếu muốn thực thi trên database, cần mô tả quy tắc bằng cấu trúc mà query engine hiểu.

## 10. Hợp thành schema: allOf, anyOf và oneOf

Schema cũng có composition semantics rõ:

| Từ khóa | Ý nghĩa |
|---|---|
| allOf | Instance phải thỏa tất cả schema con |
| anyOf | Instance phải thỏa ít nhất một schema con |
| oneOf | Instance phải thỏa chính xác một schema con |
| not | Instance không được thỏa schema con |

Ví dụ, một hồ sơ cần thỏa cả schema định danh và schema liên hệ:

~~~json
{
  "allOf": [
    { "$ref": "#/$defs/identity" },
    { "$ref": "#/$defs/contact" }
  ]
}
~~~

Đây là hợp thành theo logic của validator. Nó không có nghĩa nối văn bản JSON của hai schema vào cùng một object, cũng không có nghĩa validator tự tạo một schema đã merge. Validator phải áp dụng tất cả schema con lên cùng instance; instance cần thỏa từng bộ ràng buộc.

Trong các phiên bản JSON Schema hiện đại, composition với allOf có thể tương tác tinh tế với additionalProperties vì mỗi schema con đánh giá properties theo phạm vi của nó. Nếu cần kiểm soát field bổ sung sau khi áp dụng các nhánh, hãy chọn dialect và từ khóa phù hợp (ví dụ unevaluatedProperties ở các draft hỗ trợ), rồi kiểm thử với validator thực tế.

Với oneOf, nếu instance vô tình khớp cả hai nhánh, kết quả vẫn không hợp lệ. Vì vậy, khi thiết kế union, cần discriminator hoặc điều kiện loại trừ nhau để các nhánh rõ ràng.

## 11. Cấu hình hợp thành cần quy tắc merge, không phải nối file

Hai file YAML có thể khai báo các phần cấu hình khác nhau:

~~~yaml
# base
service:
  timeout: 2s
  retries: 3
~~~

~~~yaml
# production override
service:
  timeout: 5s
~~~

Hệ thống cấu hình có thể merge thành:

~~~yaml
service:
  timeout: 5s
  retries: 3
~~~

Kết quả này phụ thuộc quy tắc merge của configuration engine: map có thể merge sâu, scalar có thể bị override, list có thể thay thế hoặc nối, null có thể mang nghĩa riêng. Nối hai file thành một chuỗi YAML không tự tạo ra semantics hợp nhất đúng.

Khi kết hợp config, phải quy định precedence, merge strategy theo từng loại dữ liệu, xử lý missing/null/empty và nguồn gốc giá trị cuối. Sau khi merge, bind vào typed configuration object và validate trước khi ứng dụng sử dụng.

## 12. Toán tử AND/OR trên dữ liệu có NULL

Logic Boolean trong Java thường có hai giá trị true/false. SQL có logic ba giá trị: TRUE, FALSE và UNKNOWN. So sánh với NULL thường cho UNKNOWN:

~~~sql
status = NULL
~~~

Không phải cách kiểm tra null; phải dùng IS NULL. Khi kết hợp predicate, UNKNOWN ảnh hưởng đến AND, OR và NOT. Ví dụ:

~~~sql
NOT (email = 'a@example.com')
~~~

Nếu email là NULL, biểu thức bên trong là UNKNOWN và NOT UNKNOWN vẫn là UNKNOWN. Hàng đó không được chọn bởi WHERE.

Do đó, không thể luôn thay thế query predicate bằng Java Predicate rồi kỳ vọng kết quả giống hệt nếu dữ liệu nullable. Cần định nghĩa semantics null và có thể dùng IS NULL, COALESCE hoặc predicate tường minh. Một query AST nên giữ được các operator SQL riêng thay vì giả định mọi điều kiện đều là Boolean hai giá trị.

## 13. Composition của join và exists cần giữ đúng phạm vi hàng

Một lỗi tinh vi xuất hiện khi kết hợp điều kiện trên collection con. Giả sử cần tìm đơn hàng có **một dòng hàng** vừa có product A vừa có quantity lớn hơn 10.

Ý nghĩa đúng là:

~~~sql
WHERE EXISTS (
    SELECT 1
    FROM order_line line
    WHERE line.order_id = orders.id
      AND line.product_code = ?
      AND line.quantity > ?
)
~~~

Nhưng nếu ghép hai điều kiện thành hai EXISTS riêng:

~~~sql
WHERE EXISTS (
    SELECT 1 FROM order_line line
    WHERE line.order_id = orders.id
      AND line.product_code = ?
)
AND EXISTS (
    SELECT 1 FROM order_line line
    WHERE line.order_id = orders.id
      AND line.quantity > ?
)
~~~

Đơn hàng có thể thỏa điều kiện thứ nhất bằng một dòng hàng và điều kiện thứ hai bằng một dòng hàng khác. Kết quả không còn yêu cầu cùng một line thỏa cả hai điều kiện.

Composition phải giữ scope và identity của biến. Trong logic, đây là khác biệt giữa:

~~~text
EXISTS line: (productIsA(line) AND quantityAbove10(line))
~~~

và:

~~~text
(EXISTS line: productIsA(line))
AND
(EXISTS line: quantityAbove10(line))
~~~

Hai biểu thức không tương đương. Query builder cần thể hiện rõ join alias, correlation và phạm vi EXISTS; không thể chỉ ghép hai fragment có cùng tên bảng.

## 14. Thứ tự kết hợp filter khác với thứ tự sort

Predicate AND/OR thuần có thể có luật giao hoán, nhưng các phần của query không phải lúc nào cũng giao hoán.

- WHERE lọc hàng trước khi kết quả được trả.
- ORDER BY xác định thứ tự quan sát của kết quả.
- LIMIT hoặc OFFSET chọn một phần kết quả theo thứ tự.
- GROUP BY thay đổi cấp độ dữ liệu bằng cách gom hàng.
- HAVING lọc nhóm sau khi aggregate.

Ví dụ:

~~~sql
SELECT *
FROM orders
ORDER BY created_at DESC
LIMIT 10;
~~~

Không tương đương với việc lấy 10 hàng tùy ý trước rồi mới sort chúng. Một builder cần lưu query clauses theo cấu trúc và sinh SQL theo grammar, không ghép chúng theo thứ tự các hàm được gọi một cách máy móc.

Khi kết hợp nhiều sort specification, cần quy tắc rõ: append sort key, thay thế toàn bộ sort, hay ưu tiên sort do người dùng chọn. Khi kết hợp pagination, phải giữ thứ tự ổn định (thường có tie-breaker duy nhất) để tránh bản ghi bị lặp hoặc bỏ sót giữa các trang.

## 15. Parameter order và fragment composition

Một query fragment có thể chứa placeholder và danh sách giá trị. Nếu chỉ nối chuỗi SQL mà quên nối danh sách parameter đúng thứ tự, query có thể bind nhầm dữ liệu.

Ví dụ ý tưởng:

~~~text
Fragment A:
  SQL: status = ?
  params: [PAID]

Fragment B:
  SQL: total > ?
  params: [500000]

Combined:
  SQL: (status = ?) AND (total > ?)
  params: [PAID, 500000]
~~~

Nếu SQL fragment được ghép theo thứ tự B rồi A nhưng parameter list vẫn giữ A rồi B, giá trị sẽ bị gắn nhầm. Một fragment abstraction tốt gắn cú pháp với parameters, kiểu dữ liệu và metadata cần thiết, rồi cung cấp thao tác combine cùng nhau.

Với named parameters, cần xử lý tên trùng hoặc namespace riêng cho mỗi fragment. Nếu hai fragment cùng khai báo :status nhưng mang giá trị khác nhau, việc merge map có thể ghi đè một giá trị. Query engine nên rename parameter hoặc phát hiện collision thay vì âm thầm chọn một.

## 16. DSL cần parse thành cấu trúc trước khi kết hợp

Nếu người dùng nhập filter bằng DSL:

~~~text
status = PAID AND (total > 500000 OR priority = HIGH)
~~~

Không nên lấy chuỗi này nối trực tiếp vào SQL. Một pipeline an toàn hơn:

~~~text
DSL text
   |
   v
Tokenizer / Parser
   |
   v
Syntax tree (AST)
   |
   v
Type and field validation
   |
   v
Semantic specification
   |
   v
Query planner / SQL renderer
   |
   v
SQL + bound parameters
~~~

Parser xử lý grammar và precedence; type checker xác nhận field/operator tương thích; semantic layer kiểm tra quyền và giới hạn; renderer chuyển AST thành SQL với parameter binding.

Ví dụ, total > 'abc' có thể hợp cú pháp nhưng sai kiểu vì total là decimal. DROP TABLE orders có thể là SQL hợp lệ nhưng không nằm trong grammar filter được phép. Tách grammar của DSL khỏi SQL giúp không biến input người dùng thành quyền thực thi SQL tùy ý.

## 17. Whitelist và capability của DSL

Một DSL cho phép người dùng chọn field nên dùng danh mục field được công bố:

| Field DSL | Kiểu | Operator cho phép |
|---|---|---|
| status | OrderStatus | =, IN |
| total | BigDecimal | =, >, >=, <, <= |
| createdAt | Instant | >, >=, <, BETWEEN |
| customerName | String | =, CONTAINS |

Không phải field nào cũng cho phép mọi operator. Ví dụ, CONTAINS trên decimal không có ý nghĩa; IN trên một field có thể cần giới hạn số phần tử.

DSL cũng nên có giới hạn độ sâu AST, số lượng điều kiện, kích thước list và thời gian truy vấn. Một biểu thức có thể hợp cú pháp và đúng kiểu nhưng vẫn gây query quá đắt. Hợp thành ngữ nghĩa cần được kết hợp với authorization và resource limits.

## 18. Không để người dùng composition vượt qua điều kiện bảo mật

Giả sử hệ thống luôn phải giới hạn dữ liệu theo tenant hiện tại. Điều kiện tenant là một predicate do server kiểm soát; filter người dùng là predicate không tin cậy.

Ý nghĩa an toàn:

~~~text
tenantScope AND userFilter
~~~

Nếu userFilter là:

~~~text
status = PAID OR total > 500000
~~~

phải nhóm thành:

~~~text
tenantScope AND (status = PAID OR total > 500000)
~~~

Không được để userFilter có thể ghép OR ra ngoài tenant scope. Tốt nhất, server tạo một node bảo mật riêng rồi kết hợp bằng API AST, không cho client gửi trực tiếp một query string hoàn chỉnh có thể thay đổi cấu trúc.

Tương tự, soft-delete predicate, row-level access, region boundary và quyền sở hữu resource cần được gắn ở tầng server có thẩm quyền. Không dựa vào việc UI ẩn filter hoặc client tự thêm tenantId.

## 19. Composition có thể cần chuẩn hóa và tối ưu

Khi specification được giữ ở dạng cấu trúc, engine có thể thực hiện các bước như:

- Loại bỏ điều kiện đơn vị, ví dụ A AND true thành A.
- Rút gọn điều kiện mâu thuẫn, ví dụ A AND NOT A thành false nếu semantics cho phép.
- Gộp các điều kiện cùng field thành range hoặc IN.
- Chuẩn hóa dấu ngoặc và precedence.
- Chia predicate thành điều kiện có thể đẩy xuống database và điều kiện phải xử lý ở ứng dụng.
- Chọn join, subquery hoặc index strategy phù hợp.

Tối ưu phải bảo toàn semantics. Ví dụ, A AND false có thể rút gọn thành false với Boolean logic thuần; nhưng nếu A có side effect hoặc có hành vi lỗi quan sát được, việc bỏ A có thể thay đổi hành vi. Vì vậy, specification khai báo nên mô tả điều kiện thuần và để side effect ở bước thực thi riêng.

## 20. Composition laws là công cụ kiểm tra

Một số luật có thể trở thành property test cho predicate builder:

| Luật | Quan hệ |
|---|---|
| Identity AND | A AND true = A |
| Identity OR | A OR false = A |
| Annihilator AND | A AND false = false |
| Annihilator OR | A OR true = true |
| Idempotence | A AND A = A; A OR A = A |
| De Morgan | NOT(A AND B) = NOT A OR NOT B |

Các luật này cần được đánh giá trên miền semantics mà builder cam kết. Với SQL, NULL và UNKNOWN làm một số phép biến đổi khác với Boolean hai giá trị. Với query có join, duplicate rows hoặc null extension, việc chuyển đổi giữa EXISTS, JOIN và DISTINCT cũng cần chứng minh tương đương.

Có thể tạo dữ liệu mẫu, chạy cả hai biểu thức trước/sau tối ưu và so sánh tập kết quả. Với DSL parser, property test có thể kiểm tra parse-render-parse hoặc xác nhận AST giữ precedence khi thêm ngoặc.

## 21. Phân biệt composition với merge và override

Composition thường kết hợp nhiều specification theo một phép toán có nghĩa. Merge/override thường hợp nhất các nguồn dữ liệu cấu hình theo precedence. Concatenation chỉ nối văn bản.

| Thao tác | Câu hỏi cần trả lời |
|---|---|
| Composition | Hai specification kết hợp theo phép toán nào? AND, OR, allOf, pipeline hay sequence? |
| Merge | Cùng một key xuất hiện ở nhiều nguồn thì hợp nhất ra sao? |
| Override | Nguồn nào có quyền thay thế giá trị nguồn khác? |
| Concatenation | Các chuỗi được nối theo thứ tự nào và ai bảo đảm cú pháp? |

Ví dụ, hai list config có thể được nối, thay thế hoặc merge theo key. Không có một semantics mặc định đúng cho mọi loại dữ liệu. Với predicate, ghép A và B có thể là AND hoặc OR; phải chọn rõ chứ không thể suy ra từ thứ tự nối chuỗi.

## 22. Khi nào ghép chuỗi vẫn chấp nhận được?

Ghép chuỗi phù hợp khi kết quả thực sự là văn bản và các thành phần đã được kiểm soát:

- Ghép log message hoặc nội dung hiển thị.
- Tạo tên file từ các segment đã chuẩn hóa.
- Tạo câu lệnh SQL từ các keyword/identifier nằm trong allowlist, trong khi dữ liệu vẫn bind parameter.
- Tạo tài liệu hoặc output text từ các đoạn nội dung.

Ngay cả khi dùng chuỗi, cần xác định encoding, escaping, delimiter, normalization và giới hạn độ dài. Nếu chuỗi biểu diễn một ngôn ngữ có grammar hoặc sẽ được thực thi, nên parse/validate hoặc dùng API cấu trúc thay vì nối trực tiếp dữ liệu không tin cậy.

Không phải mọi string concatenation đều là SQL injection. Rủi ro xuất hiện khi dữ liệu không tin cậy được đưa vào vị trí cú pháp hoặc khi code không kiểm soát grammar. Tuy vậy, query AST/parameter binding vẫn dễ kiểm tra và mở rộng hơn khi logic truy vấn phức tạp.

## 23. Kiểm thử composition theo ý nghĩa

Kiểm thử không chỉ nên so sánh chuỗi SQL được sinh ra. Cần xác nhận semantics của specification:

1. Kết hợp AND chỉ trả về phần tử thỏa tất cả điều kiện.
2. Kết hợp OR trả về phần tử thỏa ít nhất một điều kiện.
3. Dấu ngoặc và precedence được giữ đúng.
4. Parameter values được bind đúng thứ tự hoặc đúng tên.
5. Field/operator sai kiểu bị từ chối trước khi thực thi.
6. Input DSL không thể tạo node hoặc identifier ngoài allowlist.
7. Tenant/security predicate luôn được nhóm ở ngoài user filter.
8. Join/EXISTS giữ đúng scope của từng biến và hàng liên quan.
9. Null semantics khớp với database thật.
10. Sort, grouping, limit và pagination có thứ tự composition được định nghĩa.
11. Tối ưu AST không thay đổi tập kết quả.
12. Hai specification có thể tái sử dụng mà không sửa state lẫn nhau.

Với SQL, integration test trên database tương thích môi trường triển khai thường cần thiết vì dialect, NULL semantics, collation và optimizer có thể khác nhau giữa các hệ quản trị. Unit test builder vẫn hữu ích để kiểm tra AST và parameter list trước khi chạy.

## 24. Những lỗi thiết kế thường gặp

- Nối trực tiếp input người dùng vào SQL hoặc DSL thực thi.
- Ghép fragment mà không giữ parameter values và thứ tự bind.
- Quên dấu ngoặc khi kết hợp AND/OR.
- Giả định thứ tự đánh giá predicate trong SQL.
- Đặt side effect vào Java Predicate hoặc callback có thể short-circuit.
- Dùng string field name tùy ý thay vì allowlist hoặc metamodel.
- Kết hợp hai EXISTS riêng trong khi nghiệp vụ yêu cầu cùng một child row thỏa cả hai điều kiện.
- Dùng JOIN làm nhân bản hàng nhưng quên distinct hoặc pagination semantics.
- Ghép ORDER BY, LIMIT, GROUP BY như các đoạn text không có grammar.
- Để filter client OR vượt ra ngoài tenant/security predicate.
- Coi SQL NULL như Boolean false.
- Dùng domain specification như thể có thể tự động dịch thành SQL.
- Tối ưu AST mà không kiểm tra semantics trước và sau.
- Dùng merge/override như thể chúng đồng nghĩa với composition.

## 25. Cách đọc một API composition

Khi xem một query builder, predicate API, schema DSL hoặc specification framework, hãy hỏi:

1. Mỗi thành phần là object có kiểu hay chỉ là chuỗi?
2. Phép kết hợp được định nghĩa rõ là AND, OR, allOf, sequence hay merge?
3. Precedence và scope được biểu diễn như thế nào?
4. Có giữ parameter values riêng với câu lệnh không?
5. Field và operator được kiểm tra kiểu hoặc allowlist ở đâu?
6. Semantics null có giống với miền dữ liệu mục tiêu không?
7. Composition có thể thay đổi thứ tự hoặc bỏ qua một nhánh không?
8. Callback có side effect hoặc phụ thuộc thứ tự đánh giá không?
9. Query clauses như join, sort, grouping và pagination được kết hợp theo quy tắc nào?
10. Security/tenant scope được áp dụng ở tầng có thẩm quyền nào?
11. Engine có thể chuẩn hóa hoặc tối ưu cấu trúc mà vẫn giữ kết quả không?
12. Có test chứng minh tính tương đương của các phép biến đổi không?

Hợp thành ý nghĩa giữ lại cấu trúc, kiểu và quy tắc của từng specification; ghép nối chuỗi chỉ kết hợp ký tự. Khi dùng predicate algebra, AST, query builder hoặc schema composition, engine có thể kiểm tra operand, giữ precedence, bind dữ liệu và tối ưu mà vẫn bảo toàn hợp đồng. Khi phải tạo văn bản, hãy kiểm soát grammar và tách dữ liệu khỏi cú pháp. Phân biệt rõ hai cách này giúp các đặc tả có thể được kết hợp, tái sử dụng và thực thi an toàn mà không làm mất ý nghĩa ban đầu.
