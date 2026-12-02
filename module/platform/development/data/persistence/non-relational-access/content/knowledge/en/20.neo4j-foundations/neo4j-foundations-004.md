# Cypher với MATCH, CREATE, MERGE, SET và DELETE

## 1. Từ dữ liệu dạng bảng và document sang truy vấn đồ thị

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java tiếp cận nhiều mô hình NoSQL: MongoDB lưu document, Redis cung cấp truy cập key-value, Cassandra tối ưu các access pattern wide-column và **Neo4j** lưu dữ liệu theo mô hình **property graph**. Bài thuộc chương **Neo4j căn bản**, tập trung vào năm mệnh đề Cypher nền tảng: **MATCH, CREATE, MERGE, SET và DELETE**.

Giả sử Order Service muốn trả lời:

1. Khách hàng nào đã đặt một đơn hàng cụ thể?
2. Một khách đã đặt những đơn nào, theo thứ tự mới nhất?
3. Sản phẩm nào thường được cùng mua với sản phẩm đang xem?
4. Khi nhận sự kiện <code>OrderPlaced</code> lần nữa, làm sao tránh tạo thêm customer/order/relationship trùng?
5. Khi cần xóa một order projection hoặc xóa các quan hệ cũ, làm thế nào tránh xóa nhầm dữ liệu của tenant khác?

Đây là những câu hỏi mà **quan hệ giữa các thực thể** là phần quan trọng của đường đọc. Neo4j cho phép mô tả một mẫu quan hệ trực tiếp trong Cypher, thay vì buộc application tự lấy nhiều danh sách ID rồi ghép ở Java.

### Mục tiêu học tập

Sau bài học, người học có thể:

- Mô hình hóa node, label, relationship, relationship type, direction và properties.
- Đọc đúng cú pháp Cypher cho node/relationship patterns, biến và tham số.
- Dùng <code>MATCH</code> và <code>OPTIONAL MATCH</code> để đọc đồ thị với filter, projection, sort và limit.
- Hiểu <code>CREATE</code> **luôn tạo** các thực thể được chỉ định và khi nào điều này gây duplicate.
- Sử dụng <code>MERGE</code> để match-or-create mẫu, <code>ON CREATE SET</code> và <code>ON MATCH SET</code> để kiểm soát cập nhật.
- Giải thích vì sao <code>MERGE</code> **không tự bảo đảm** business uniqueness trong mọi tình huống concurrent.
- Dùng <code>SET</code>, <code>REMOVE</code> và null đúng với semantics Neo4j.
- Phân biệt <code>DELETE</code> relationship/node và <code>DETACH DELETE</code>.
- Thiết kế query parameterized, unique constraints/index, transaction boundary và tenant scoping.
- Thực thi bằng Neo4j Java Driver, quản lý <code>Driver</code>, <code>Session</code>, transaction retries và result consumption.
- Kiểm tra kế hoạch <code>EXPLAIN</code>/<code>PROFILE</code>, viết integration test và xác định ranh giới giữa Neo4j với các kho dữ liệu khác.

## 2. Property graph: các thành phần cần nhớ

Một property graph gồm:

- **Node:** thực thể như khách hàng, đơn hàng, sản phẩm.
- **Label:** nhãn phân loại node, ví dụ <code>:Customer</code>, <code>:Order</code>, <code>:Product</code>. Một node có thể có nhiều label.
- **Relationship:** cạnh có hướng nối hai node, ví dụ <code>:PLACED</code>, <code>:CONTAINS</code>, <code>:FOLLOWS</code>.
- **Relationship type:** tên loại cạnh; mỗi relationship có một type.
- **Properties:** cặp key–value trên node/relationship, ví dụ <code>customerId</code>, <code>status</code>, <code>quantity</code>.
- **Path:** một chuỗi node/relationship được nối theo pattern.

Ví dụ ý tưởng:

~~~mermaid
flowchart LR
    C["Customer: tenant-a / cust-01"] -->|PLACED| O1["Order: ord-101"]
    C -->|PLACED| O2["Order: ord-102"]
    O1 -->|CONTAINS quantity=2| P1["Product: P-101"]
    O1 -->|CONTAINS quantity=1| P2["Product: P-102"]
    O2 -->|CONTAINS quantity=1| P1
~~~

Trong Cypher, node được vẽ bằng ngoặc đơn <code>()</code> và quan hệ bởi <code>-[:TYPE]-&gt;</code>. Dấu mũi tên thể hiện hướng lưu quan hệ. Neo4j có thể match quan hệ theo chiều ngược hoặc không phân biệt hướng nếu pattern cho phép, nhưng **hướng phải được xác định nhất quán trong mô hình nghiệp vụ**.

### 2.1. Tên định danh nghiệp vụ nên rõ ràng

Một khách có <code>customerId="cust-01"</code> chưa chắc là cùng thực thể ở mọi tenant. Trong hệ multi-tenant, identity có thể là cặp:

~~~text
(tenantId = tenant-a, customerId = cust-01)
(tenantId = tenant-b, customerId = cust-01)
~~~

Đó là **hai Customer khác nhau**. Cần quyết định rõ loại node, khóa nghiệp vụ và ranh giới tenant từ đầu; sau này <code>MATCH</code>/<code>MERGE</code> phụ thuộc vào những lựa chọn ấy.

### 2.2. Neo4j graph không thay mọi kho dữ liệu khác

Giả sử MongoDB giữ order authoritative, Redis giữ cache sản phẩm, Cassandra lưu activity timeline và Neo4j là projection cho quan hệ mua hàng. Một <code>CREATE</code>/<code>MERGE</code> trong Neo4j không tự tạo cùng transaction với MongoDB, Redis và Cassandra. Điều đó quyết định chiến lược nhận sự kiện, idempotency, xử lý retry và reconciliation ở các phần sau.

## 3. Cấu trúc một câu Cypher

Một câu đọc thường có dạng:

~~~cypher
MATCH (c:Customer)-[:PLACED]->(o:Order)
WHERE c.tenantId = $tenantId
  AND c.customerId = $customerId
RETURN o.orderId AS orderId,
       o.status AS status
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

Ý nghĩa:

| Thành phần | Tác dụng |
|---|---|
| <code>MATCH</code> | Tìm pattern có trong đồ thị |
| <code>(c:Customer)</code> | Biến <code>c</code> đại diện node mang label Customer |
| <code>-[:PLACED]-&gt;</code> | Quan hệ có type PLACED, hướng Customer → Order |
| <code>(o:Order)</code> | Biến <code>o</code> đại diện node Order |
| <code>WHERE</code> | Lọc kết quả match |
| <code>$tenantId</code> | Tham số do Java/driver truyền, không nối literal vào query |
| <code>RETURN</code> | Chọn giá trị đưa về client |
| <code>AS</code> | Đặt alias cho field kết quả |
| <code>ORDER BY</code> | Sắp xếp kết quả |
| <code>LIMIT</code> | Giới hạn số bản ghi trả |

Cypher không phải SQL, nhưng một số từ khóa nhìn quen thuộc. Điểm cốt lõi là **pattern matching của node và relationship**, không phải tự động join theo foreign key.

### 3.1. Biến chỉ có hiệu lực trong phạm vi query

Trong <code>MATCH (c:Customer)</code>, <code>c</code> là tên biến nội bộ của câu query, không phải tên node trên disk. Tương tự <code>o</code> là node match, không đồng nghĩa một Java object. Khi dùng <code>WITH</code> để thay đổi pipeline, chỉ các biến còn được đưa qua <code>WITH</code> mới có thể được tham chiếu ở scope tiếp theo.

### 3.2. Label và relationship type không phải string value bình thường

<code>:Customer</code> là label, <code>:PLACED</code> là relationship type, còn <code>c.customerId</code> là property. Các định danh cấu trúc này không thể mặc định được bind bằng cùng cơ chế <code>$value</code> như một giá trị scalar ở mọi phiên bản Neo4j. Khi cần cấu trúc động, hãy dùng cú pháp được phiên bản Neo4j hỗ trợ hoặc whitelist các identifier cố định; không nối input người dùng không kiểm soát vào query string.

### 3.3. Tính định hướng của quan hệ

~~~cypher
MATCH (c:Customer)-[:PLACED]->(o:Order)
RETURN c.customerId, o.orderId;
~~~

khác với:

~~~cypher
MATCH (o:Order)-[:PLACED]->(c:Customer)
RETURN c.customerId, o.orderId;
~~~

nếu dữ liệu thực được lưu hướng Customer → Order. Muốn match bất kể hướng có thể viết:

~~~cypher
MATCH (c:Customer)-[:PLACED]-(o:Order)
RETURN c.customerId, o.orderId;
~~~

Nhưng chỉ dùng pattern không hướng nếu đúng nghĩa nghiệp vụ; làm vậy có thể che giấu dữ liệu được tạo sai hướng hoặc tăng tập match không cần thiết.

## 4. Tạo dữ liệu mẫu và bảo đảm khóa nghiệp vụ

Trước khi minh họa các câu lệnh, xác định mô hình:

~~~text
Customer:
  label: Customer
  key: tenantId + customerId
  other properties: name, createdAt

Order:
  label: Order
  key: tenantId + orderId
  other properties: status, totalCents, createdAt

Product:
  label: Product
  key: tenantId + sku
  other properties: name, category

Relationship:
  (Customer)-[:PLACED]->(Order)
  (Order)-[:CONTAINS {quantity}]->(Product)
~~~

Với Neo4j 5.x, có thể định nghĩa unique constraints trên các business keys (kiểm tra cú pháp/Edition theo version môi trường):

~~~cypher
CREATE CONSTRAINT customer_identity IF NOT EXISTS
FOR (c:Customer)
REQUIRE (c.tenantId, c.customerId) IS UNIQUE;
~~~

~~~cypher
CREATE CONSTRAINT order_identity IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.orderId) IS UNIQUE;
~~~

~~~cypher
CREATE CONSTRAINT product_identity IF NOT EXISTS
FOR (p:Product)
REQUIRE (p.tenantId, p.sku) IS UNIQUE;
~~~

Các ràng buộc này giúp ngăn hai node cùng label có **cùng bộ giá trị khóa** khi các giá trị có mặt và thuộc phạm vi constraint. **Composite uniqueness không tự biến tất cả key properties thành bắt buộc hiện diện** trong mọi cấu hình. Nếu dữ liệu bắt buộc không được thiếu, cần validate ở application và cân nhắc existence/key constraints phù hợp với phiên bản và edition của Neo4j.

### 4.1. Vì sao constraint phải có trước khi concurrent MERGE?

<code>MERGE</code> tìm pattern và tạo nếu không tìm thấy. Khi nhiều transaction đồng thời thao tác một business key, nếu không có constraint phù hợp, không nên xem <code>MERGE</code> là bằng chứng duy nhất về global uniqueness. Unique constraint bảo vệ invariant phía database; khi có contention, transaction có thể nhận conflict/constraint error và ứng dụng phải xử lý retry theo đúng loại lỗi.

### 4.2. DDL không nên chạy trong mọi request

<code>CREATE CONSTRAINT</code> có thể phải quét dữ liệu/index và thất bại nếu đã có duplicate. Chạy trong quy trình migration có owner, đo tác động và xây plan dọn dữ liệu trùng trước khi bật constraint; không để hàng trăm pod tự chạy DDL lúc khởi động rồi nhận traffic ngay khi schema chưa sẵn sàng.

### 4.3. Không dựa vào elementId làm khóa kinh doanh

Neo4j có định danh nội bộ cho node/relationship và có <code>elementId()</code> phục vụ các trường hợp cụ thể, nhưng giá trị internal ID không nên là business key bền vững để phối hợp với MongoDB, Redis hoặc event stream. Dùng <code>customerId</code>, <code>orderId</code>, <code>eventId</code> ổn định và tenant scope rõ.

## 5. MATCH: tìm node theo label và properties

Một truy vấn chỉ tìm customer:

~~~cypher
MATCH (c:Customer)
WHERE c.tenantId = $tenantId
  AND c.customerId = $customerId
RETURN c.customerId AS customerId,
       c.name AS name;
~~~

Có thể dùng **map pattern** gọn hơn:

~~~cypher
MATCH (c:Customer {
  tenantId: $tenantId,
  customerId: $customerId
})
RETURN c.name AS name;
~~~

Hai cách mô tả cùng điều kiện equality thường gặp. Nếu đã có unique index trên <code>(tenantId,customerId)</code> và query phù hợp, engine có thể sử dụng index seek thay vì scan tất cả Customer; kiểm chứng bằng <code>EXPLAIN</code>/<code>PROFILE</code> thay vì giả định.

### 5.1. MATCH một relationship theo hướng

~~~cypher
MATCH (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})-[:PLACED]->(o:Order)
RETURN o.orderId AS orderId,
       o.status AS status,
       o.totalCents AS totalCents
ORDER BY o.createdAt DESC, o.orderId DESC
LIMIT $limit;
~~~

Trong ứng dụng nhiều tenant, nên bảo vệ thêm rằng **order cũng thuộc đúng tenant**:

~~~cypher
MATCH (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})-[:PLACED]->(o:Order {tenantId: $tenantId})
RETURN o.orderId AS orderId, o.status AS status
ORDER BY o.createdAt DESC, o.orderId DESC
LIMIT $limit;
~~~

Điều kiện trên node đích bảo vệ yêu cầu scoping nếu dữ liệu cũ từng có relationship sai tenant. Tuy nhiên việc **ngăn tạo relationship sai tenant** vẫn phải được xử lý ở write path; chỉ lọc ở read path không sửa dữ liệu.

### 5.2. MATCH chỉ trả những gì tồn tại

Nếu pattern không match, không có row tương ứng. Đừng nhầm “không có relationship” với “Customer không tồn tại”: query Customer→Order không có hàng dù Customer tồn tại nhưng chưa đặt đơn.

### 5.3. Tìm theo ID rồi đi dọc cạnh

~~~cypher
MATCH (o:Order {
    tenantId: $tenantId,
    orderId: $orderId
})
MATCH (c:Customer)-[:PLACED]->(o)
WHERE c.tenantId = $tenantId
RETURN c.customerId AS customerId,
       c.name AS name;
~~~

Việc tìm Order bằng business key trước thường tạo điểm xuất phát cụ thể, rồi pattern traversal tìm owner. Nhưng nếu dữ liệu hoặc quan hệ có thể bất nhất, cần quy tắc rõ về 0, 1 hay nhiều owner; không mặc định một quan hệ PLACED luôn duy nhất chỉ từ tên type.

## 6. MATCH nhiều bước, fan-out và biến path

Một query tìm khách đã mua sản phẩm nhất định:

~~~cypher
MATCH (c:Customer {tenantId: $tenantId})
      -[:PLACED]->(o:Order {tenantId: $tenantId})
      -[:CONTAINS]->(p:Product {
          tenantId: $tenantId,
          sku: $sku
      })
RETURN DISTINCT c.customerId AS customerId
LIMIT 100;
~~~

Dễ đọc nhưng cần chú ý:

- Một khách có thể mua sản phẩm trong nhiều đơn, dẫn tới duplicate rows trước <code>DISTINCT</code>.
- Các node Order/Product có thể có fan-out lớn; chi phí traversal tăng theo số quan hệ được duyệt.
- Nếu query bắt đầu từ toàn bộ Customer của tenant lớn thay vì Product SKU có index, planner có thể chọn một đường truy cập tốn kém; đo plan thực tế.
- <code>LIMIT 100</code> không tự làm truy vấn hiệu quả khi phải duyệt rất nhiều kết quả để DISTINCT hoặc sort.

### 6.1. Biến path

~~~cypher
MATCH path =
      (c:Customer {tenantId: $tenantId})
      -[:PLACED]->(o:Order)
      -[:CONTAINS]->(p:Product {sku: $sku})
WHERE o.tenantId = $tenantId
  AND p.tenantId = $tenantId
RETURN path
LIMIT 10;
~~~

Path có thể thuận tiện cho visualization và graph exploration, nhưng không nên trả cả path với nhiều properties nhạy cảm cho API nếu client chỉ cần vài IDs. Trong production, dùng projection có chủ đích để giới hạn payload và quyền truy cập.

### 6.2. Variable-length relationships và giới hạn traversal

Cypher có cú pháp để match quan hệ nhiều hop; cú pháp và khả năng quantified path patterns có thay đổi theo các phiên bản Neo4j. Với truy vấn nhiều hop, cần **giới hạn độ sâu, type và fan-out**, đồng thời theo dõi plan. Tránh cho client tự chọn số hop vô hạn vì một node có degree lớn có thể làm số path tăng rất nhanh.

### 6.3. Cartesian product khi MATCH không liên quan

~~~cypher
MATCH (c:Customer), (p:Product)
RETURN c.customerId, p.sku
LIMIT 10;
~~~

Đây có thể tạo tích Descartes của hai tập match. <code>LIMIT</code> nhỏ không chứng minh một truy vấn tổng thể không tốn kém, đặc biệt nếu kèm sort/aggregation. Khi có quan hệ giữa nodes, hãy biểu diễn pattern hoặc lọc bằng keys rõ; nếu thật sự cần cross product, định nghĩa giới hạn input/chi phí.

## 7. OPTIONAL MATCH: trả node dù quan hệ không tồn tại

Một API muốn trả Customer cùng Order gần nhất, kể cả Customer chưa có Order:

~~~cypher
MATCH (c:Customer {
  tenantId: $tenantId,
  customerId: $customerId
})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order {
  tenantId: $tenantId
})
RETURN c.customerId AS customerId,
       o.orderId AS orderId;
~~~

Khi Customer có tồn tại nhưng không có Order, <code>o</code> có thể là **null** trong kết quả. Khi Customer không tồn tại, cả phần MATCH ban đầu không tạo row. Đây là hai tình huống khác nhau.

### 7.1. Đặt WHERE đúng phạm vi OPTIONAL MATCH

Nếu điều kiện cho Order phải áp dụng **trong lúc optional match**, viết trong pattern hoặc gắn WHERE vào chính OPTIONAL MATCH:

~~~cypher
MATCH (c:Customer {
  tenantId: $tenantId,
  customerId: $customerId
})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
WHERE o.tenantId = $tenantId
  AND o.status = 'PAID'
RETURN c.customerId AS customerId,
       o.orderId AS paidOrderId;
~~~

Nếu chuyển WHERE sang một giai đoạn sau và lọc <code>o.status</code> không xử lý null, có thể vô tình loại bỏ Customer chưa có Order, khiến OPTIONAL MATCH mất ý nghĩa tương tự left outer join.

### 7.2. Không nhầm OPTIONAL MATCH với “một order”

Nếu Customer có 100 Order, query có thể trả 100 row. Muốn một Order mới nhất, cần một pattern subquery/aggregation/ordering phù hợp và kiểm soát fan-out, chứ không chỉ thêm <code>OPTIONAL</code>. Ví dụ có thể:

~~~cypher
MATCH (c:Customer {
  tenantId: $tenantId,
  customerId: $customerId
})
CALL (c) {
  OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
  WHERE o.tenantId = $tenantId
  RETURN o
  ORDER BY o.createdAt DESC, o.orderId DESC
  LIMIT 1
}
RETURN c.customerId AS customerId,
       o.orderId AS newestOrderId;
~~~

Đây là ví dụ **CALL subquery với biến scope mới trong Neo4j 5.x mới hơn**, cú pháp có thể phụ thuộc phiên bản. Nếu deployment chưa hỗ trợ scoped-variable syntax ấy, dùng cách import variables tương ứng theo version hoặc thay bằng query aggregation thích hợp. Với một Customer duy nhất, có thể dùng <code>OPTIONAL MATCH</code> rồi <code>WITH ... ORDER BY ... LIMIT 1</code>, nhưng cần thử điều kiện nhiều Customer trước khi dùng cho list API.

## 8. WHERE, parameters, null và so sánh kiểu

### 8.1. So sánh điều kiện

~~~cypher
MATCH (o:Order)
WHERE o.tenantId = $tenantId
  AND o.totalCents >= $minimumCents
  AND o.status IN ['PAID', 'SHIPPED']
RETURN o.orderId, o.totalCents
ORDER BY o.totalCents DESC
LIMIT $limit;
~~~

Cú pháp <code>AND</code>, <code>OR</code>, <code>NOT</code>, <code>IN</code> giúp lọc theo logic. Khi kết hợp AND/OR, dùng dấu ngoặc để diễn đạt rõ ưu tiên:

~~~cypher
WHERE o.tenantId = $tenantId
  AND (o.status = 'PAID' OR o.status = 'SHIPPED')
~~~

Không viết:

~~~cypher
WHERE o.tenantId = $tenantId
  AND o.status = 'PAID' OR o.status = 'SHIPPED'
~~~

rồi giả định mọi kết quả đều đã được tenant scoped. Nhánh SHIPPED có thể không được ràng buộc theo tenant như ý định.

### 8.2. Property null / missing

Trong Neo4j property graph, một property thông thường **không được lưu với giá trị null theo cách phân biệt với property không tồn tại**. <code>SET n.prop = null</code> làm property bị xóa, tương tự <code>REMOVE n.prop</code> về mục tiêu xóa property.

Để kiểm tra property tồn tại, dùng:

~~~cypher
MATCH (o:Order)
WHERE o.tenantId = $tenantId
  AND o.cancelledAt IS NOT NULL
RETURN o.orderId, o.cancelledAt;
~~~

Để kiểm tra thiếu:

~~~cypher
MATCH (o:Order)
WHERE o.tenantId = $tenantId
  AND o.cancelledAt IS NULL
RETURN o.orderId;
~~~

Không dùng <code>= null</code> hoặc <code>&lt;&gt; null</code> theo kiểu so sánh thường vì logic null của Cypher dùng <code>IS NULL</code>/<code>IS NOT NULL</code>. So sánh giữa property thiếu và giá trị thường có thể cho null/unknown, ảnh hưởng <code>WHERE</code>.

### 8.3. Tiền và thời gian

Nếu order lưu số nguyên <code>totalCents</code>, dùng parameter integer/long tương ứng. Không dùng số thực double cho phép tính tiền yêu cầu chính xác.

Với timestamp, Neo4j hỗ trợ temporal types như date/datetime/localdatetime. Quy định thống nhất lưu loại thời gian nào, timezone ra sao và Java chuyển đổi bằng kiểu nào. Không trộn string ISO với datetime rồi mong so sánh range/index cho kết quả giống nhau.

### 8.4. LIMIT và tham số

<code>LIMIT $limit</code> dùng tham số integer phù hợp; ứng dụng vẫn cần validate và giới hạn <code>limit</code> (ví dụ 1–100) trước khi gửi. Parameters tách data khỏi query syntax, **không tự giới hạn độ sâu traversal hay số row cần duyệt**.

## 9. CREATE: tạo mới node và relationship

<code>CREATE</code> tạo mới những thực thể được chỉ định trong pattern. Nó **không tìm node đã có cùng properties** trước khi tạo. Đây là khác biệt đầu tiên phải nhớ trước khi viết API nhận sự kiện có retry.

~~~cypher
CREATE (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId,
    name: $name,
    createdAt: datetime()
})
RETURN c.customerId AS customerId;
~~~

Nếu chạy lại và không có constraint, có thể xuất hiện hai node mang cùng business key. Nếu đã có unique constraint, lần tạo trùng có thể thất bại bằng lỗi constraint; CREATE **không** tự biến thành upsert.

### 9.1. CREATE một pattern đầy đủ

~~~cypher
CREATE
    (c:Customer {
        tenantId: 'tenant-a',
        customerId: 'cust-demo',
        name: 'Sample customer'
    })-[:PLACED {
        source: 'demo'
    }]->(o:Order {
        tenantId: 'tenant-a',
        orderId: 'ord-demo',
        status: 'CREATED',
        totalCents: 259000
    })
RETURN c.customerId, o.orderId;
~~~

Lệnh trên tạo Customer mới, Order mới và relationship mới. **Nó không ghép order với Customer đã tồn tại.** Chỉ dùng cách này khi mong muốn tạo cả ba thực thể trong cùng transaction.

### 9.2. Tạo relationship giữa hai node đã có

~~~cypher
MATCH (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})
MATCH (o:Order {
    tenantId: $tenantId,
    orderId: $orderId
})
CREATE (c)-[r:PLACED {
    createdAt: $occurredAt
}]->(o)
RETURN c.customerId, o.orderId;
~~~

Câu này tìm endpoints trước rồi tạo relationship. Nếu chạy lại, CREATE có thể tạo **relationship song song cùng endpoints/type**, do property graph cho phép nhiều edges như vậy. Nếu business relationship phải duy nhất, dùng MERGE theo pattern phù hợp và kiểm soát đồng thời/idempotency.

### 9.3. CREATE khi nào hợp lý?

- Tạo thực thể/event mới thật sự khác nhau mỗi lần, có identity độc lập.
- Tạo dữ liệu thử nghiệm trên database cô lập.
- Import có plan deduplicate và unique constraints.
- Khi business yêu cầu insert-only, chấp nhận lỗi conflict và trả phản hồi phù hợp.

Đừng dùng CREATE không có guard để ghi lại một event sau timeout: client có thể không nhận phản hồi dù server đã commit, dẫn tới duplicate khi retry.

## 10. MERGE: match hoặc tạo theo **toàn bộ pattern**

<code>MERGE</code> kiểm tra pattern đã có hay chưa, tạo pattern nếu không match theo ngữ nghĩa Cypher. Với một node:

~~~cypher
MERGE (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})
RETURN c.customerId AS customerId;
~~~

Lệnh trên thường dùng như match-or-create Customer. Nhưng **MERGE không thay thế unique constraint khi nhiều transaction đồng thời**. Hãy ràng buộc business key phía database, giữ dữ liệu input hợp lệ và xử lý transient/constraint failures đúng.

### 10.1. Không MERGE trên field mutable

Sai:

~~~cypher
MERGE (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId,
    name: $name
})
RETURN c;
~~~

Nếu một người đổi tên, toàn bộ pattern khác đi. Neo4j có thể cố tạo node Customer mới hoặc báo vi phạm constraint thay vì sửa tên. Cách đúng:

~~~cypher
MERGE (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})
SET c.name = $name
RETURN c.customerId, c.name;
~~~

Khóa MERGE nên là **business identity bất biến**; tên, giá, trạng thái, thời điểm xem gần nhất là những field thay đổi theo nghiệp vụ.

### 10.2. ON CREATE SET và ON MATCH SET

~~~cypher
MERGE (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})
ON CREATE SET
    c.createdAt = $createdAt,
    c.name = $name
ON MATCH SET
    c.lastSeenAt = $seenAt
RETURN c.customerId,
       c.createdAt,
       c.lastSeenAt;
~~~

- <code>ON CREATE SET</code> áp dụng khi MERGE tạo node.
- <code>ON MATCH SET</code> áp dụng khi tìm thấy node.
- <code>SET</code> thường sau MERGE áp dụng bất kể match hay create cho những rows đi qua.
- Nếu mỗi retry truyền <code>seenAt=datetime()</code> mới, trạng thái cuối vẫn thay đổi; không thể tự tuyên bố entire operation idempotent.

Nếu cần xử lý event replay, dùng thời điểm từ **event gốc** thay vì tạo lại thời điểm ở consumer. Cần cả cơ chế ngăn sự kiện đến muộn ghi đè trạng thái mới.

### 10.3. MERGE không xóa duplicate legacy

Nếu trước đó đã có hai Customer với cùng key và không có constraint, MERGE có thể match nhiều nodes và nhân số dòng kết quả. Nó không tự dọn duplicates. Cần migration/deduplication trước khi bật unique constraints và chạy code mới.

### 10.4. Null ở khóa MERGE

Không xem <code>null</code> là wildcard. MERGE có property map chứa giá trị null ở identity có thể bị từ chối. Validate <code>tenantId</code>, <code>customerId</code>, <code>orderId</code> trước khi gửi command.

## 11. MERGE relationship: match endpoints trước

Một anti-pattern:

~~~cypher
MERGE (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})-[:PLACED]->(o:Order {
    tenantId: $tenantId,
    orderId: $orderId
})
RETURN c, o;
~~~

Đây là MERGE **toàn pattern**. Khi đã có Customer và Order nhưng chưa có PLACED, câu lệnh có thể cố tạo toàn mẫu, gây duplicate/constraint conflict thay vì tận dụng hai nodes một cách độc lập như mong muốn.

Hướng thường đúng hơn là xử lý endpoints riêng rồi MERGE relationship:

~~~cypher
MERGE (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})
ON CREATE SET c.name = $customerName

MERGE (o:Order {
    tenantId: $tenantId,
    orderId: $orderId
})
ON CREATE SET
    o.status = $status,
    o.totalCents = $totalCents

MERGE (c)-[r:PLACED]->(o)
ON CREATE SET r.createdAt = $occurredAt

RETURN c.customerId AS customerId,
       o.orderId AS orderId;
~~~

Unique constraints trên node identity giúp chống tạo trùng node dưới concurrency. Với relationship, MERGE và cơ chế locking/transaction phù hợp giúp diễn đạt ý định “một cạnh” trong trường hợp thường gặp, nhưng vẫn cần integration/concurrency tests và thiết kế identity riêng nếu nhiều relationships giữa cùng endpoints là hợp lệ.

### 11.1. MATCH endpoint bắt buộc tồn tại

Nếu không cho phép tạo Customer stub khi consumer nhận Order:

~~~cypher
MATCH (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})
MERGE (o:Order {
    tenantId: $tenantId,
    orderId: $orderId
})
ON CREATE SET o.status = $status
MERGE (c)-[:PLACED]->(o)
RETURN o.orderId;
~~~

Nếu Customer không tồn tại, MATCH trả 0 row và không có Order mới được tạo bởi pipeline này. Điều đó có thể là **đúng** nếu event yêu cầu Customer đã có, hoặc **sai** nếu event có đủ dữ liệu tạo Customer nhưng đến không theo thứ tự. Chọn theo ownership và event contract.

### 11.2. Relationship có event ID riêng

Nếu một Customer tương tác nhiều lần với cùng Order:

~~~cypher
MATCH (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})
MATCH (o:Order {
    tenantId: $tenantId,
    orderId: $orderId
})
MERGE (c)-[r:INTERACTED {
    eventId: $eventId
}]->(o)
ON CREATE SET r.occurredAt = $occurredAt
RETURN r.eventId;
~~~

Với identity toàn cục của event, cần đảm bảo uniqueness không chỉ trong cặp endpoints, chẳng hạn event node có unique constraint hoặc relationship constraint phù hợp nếu phiên bản/edition hỗ trợ. Không dùng <code>MERGE</code> trên eventId mà bỏ qua nguy cơ cùng eventId được tạo ở endpoints khác.

### 11.3. MERGE không giải quyết cập nhật đến trễ

Lần một nhận OrderPaid(version=8), lần hai replay OrderCreated(version=6). Nếu lệnh sau <code>MERGE</code> luôn <code>SET o.status = $status</code>, trạng thái có thể quay ngược. Dedupe identity và ordering/version là hai yêu cầu khác nhau. Cần version guard và test concurrency hoặc một consumer có thứ tự cùng reconciliation.

## 12. SET: cập nhật properties/labels

### 12.1. Gán một hoặc nhiều properties

~~~cypher
MATCH (o:Order {
    tenantId: $tenantId,
    orderId: $orderId
})
SET o.status = 'PAID',
    o.paidAt = $paidAt
RETURN o.orderId, o.status, o.paidAt;
~~~

Nếu không có Order match, câu query không update node nào. Zero affected rows không nói chính xác do không tồn tại ID, sai tenant, status filter hay mối quan hệ cần thiết không có.

### 12.2. SET += map giữ những property khác

~~~cypher
MATCH (o:Order {
    tenantId: $tenantId,
    orderId: $orderId
})
SET o += $updates
RETURN o.orderId, o.status;
~~~

<code>SET o += map</code> cập nhật các keys được cung cấp và để nguyên những keys khác. Nhưng nếu caller kiểm soát map không qua whitelist, họ có thể sửa <code>tenantId</code>, <code>orderId</code> hoặc trường quyền. Ngoài ra, property map chứa null có thể xóa property ấy. Hãy phân biệt omitted field với explicit null ở DTO PATCH.

### 12.3. SET = map thay toàn bộ property map

~~~cypher
MATCH (o:Order {
    tenantId: $tenantId,
    orderId: $orderId
})
SET o = $replacement
RETURN o;
~~~

Đây là hành vi **thay toàn bộ properties**. Nếu replacement thiếu <code>tenantId</code>/<code>orderId</code>, key nhận diện có thể biến mất hoặc query bị constraint từ chối. Không sử dụng với partial update do client gửi.

| Biểu thức | Ngữ nghĩa |
|---|---|
| <code>SET n.field = value</code> | Cập nhật một field |
| <code>SET n += map</code> | Thêm/đổi các keys trong map |
| <code>SET n = map</code> | Thay toàn bộ properties |
| <code>SET n.field = null</code> | Xóa property |
| <code>SET n:Label</code> | Thêm label |

### 12.4. SET label

~~~cypher
MATCH (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})
SET c:VipCustomer
RETURN labels(c) AS labels;
~~~

Label có thể dùng phân loại/index, nhưng không phải security boundary. Nếu VIP là state thay đổi thường xuyên, cân nhắc property <code>tier</code> hoặc rule quản lý thêm/xóa label; đánh giá ảnh hưởng tới index và dữ liệu.

### 12.5. Atomic update trong một transaction vẫn có retry risk

~~~cypher
MATCH (p:Product {
    tenantId: $tenantId,
    sku: $sku
})
SET p.viewCount = coalesce(p.viewCount, 0) + 1
RETURN p.viewCount AS viewCount;
~~~

Một statement update trong transaction Neo4j có ngữ nghĩa nguyên tử trong database, nhưng **không idempotent** nếu bị thực thi hai lần sau timeout. Dùng stable event IDs/deduplication nếu phải đếm chính xác theo từng logical event.

### 12.6. Đừng ghi đè state theo event đến trễ

Nếu xử lý OrderCreated(version=6) sau OrderPaid(version=8), <code>SET o.status='CREATED'</code> có thể đưa state về quá khứ. Có thể lưu <code>lastAppliedVersion</code> và dùng conditional update với transaction/concurrency semantics phù hợp; cần viết test race trên Neo4j thật. MERGE node chỉ giải quyết tồn tại node, không giải quyết ordering.

## 13. REMOVE, NULL và xóa thuộc tính

Để xóa một property:

~~~cypher
MATCH (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})
REMOVE c.legacyFlag
RETURN c.customerId;
~~~

Một cách tương đương về ý định:

~~~cypher
MATCH (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})
SET c.legacyFlag = null
RETURN c.customerId;
~~~

Neo4j không lưu explicit null property tách biệt với missing property như một số document stores. Vì vậy <code>IS NULL</code> thường chỉ ra property không tồn tại/không có giá trị, còn <code>SET ... = null</code> loại bỏ property.

### 13.1. REMOVE label

~~~cypher
MATCH (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})
REMOVE c:VipCustomer
RETURN labels(c);
~~~

Label bị xóa nhưng node và relationships vẫn còn. Việc bỏ label ảnh hưởng tới constraint/index gắn label; không nên coi REMOVE label là cách né validation.

### 13.2. Privacy và anonymization

Nếu cần xóa PII, xóa một property email không tự đảm bảo mọi thông tin cá nhân đã bị xóa khỏi relationships, backup hoặc MongoDB/Cassandra projections khác. Cần data inventory, retention/legal policy và propagation/reconciliation, không chỉ một câu REMOVE.

## 14. DELETE vs DETACH DELETE

<code>DELETE</code> xóa node/relationship được chỉ định. Không tự động tháo tất cả cạnh khi xóa node.

### 14.1. Xóa một relationship

~~~cypher
MATCH (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})-[r:PLACED]->(o:Order {
    tenantId: $tenantId,
    orderId: $orderId
})
DELETE r;
~~~

Customer và Order vẫn tồn tại. Nếu có nhiều PLACED edges song song, pattern có thể match và xóa nhiều edges; muốn xóa một event riêng, phải định danh relationship bằng identity hợp lệ.

### 14.2. DELETE node không có relationship

~~~cypher
MATCH (o:Order {
    tenantId: $tenantId,
    orderId: $orderId
})
DELETE o;
~~~

Nếu Order còn bất kỳ relationship, DELETE node đơn thuần thường bị Neo4j từ chối. Lỗi này không nên được retry vô hạn; cần quyết định xóa edges trước hay đổi policy.

### 14.3. DETACH DELETE node và mọi quan hệ gắn với nó

~~~cypher
MATCH (o:Order {
    tenantId: $tenantId,
    orderId: $orderId
})
DETACH DELETE o;
~~~

Lệnh xóa Order **và toàn bộ relationships nối với Order**, kể cả edges không được đề cập trực tiếp trong MATCH. Các node Customer/Product ở đầu bên kia vẫn tồn tại.

| Câu lệnh | Phạm vi xóa |
|---|---|
| <code>DELETE r</code> | Một hoặc nhiều relationships được bind vào r |
| <code>DELETE n</code> | Node không còn relationships |
| <code>DETACH DELETE n</code> | Node cùng mọi relationships gắn với node |
| <code>REMOVE n.prop</code> | Chỉ property |
| <code>REMOVE n:Label</code> | Chỉ label |

### 14.4. Multi-tenant và xóa cạnh cross-tenant

Ngay cả khi <code>MATCH (o:Order {tenantId:$tenantId})</code> đã scope đúng node, <code>DETACH DELETE o</code> sẽ xóa tất cả edges gắn với node đó, có thể gồm cạnh tới node của tenant khác do bug dữ liệu trước đó. Phải hiểu data ownership và impact, không coi DETACH DELETE chỉ xóa relationships match trong một pattern con.

### 14.5. Retention và soft deletion

Nếu order cần audit/đối soát, cân nhắc soft-delete/status/retention thay vì xóa vật lý tức thì. Ngược lại, soft-delete không tự đáp ứng yêu cầu privacy khi dữ liệu phải bị loại bỏ; cần quy trình xóa toàn hệ và legal retention policy rõ.

## 15. Xóa có điều kiện và vận hành theo batch

Trước destructive operation: xác nhận authorization/tenant, kiểm tra candidates, ước lượng blast radius, backup/restore, chạy trong transaction/batch phù hợp và đối soát result counters.

Đếm candidates:

~~~cypher
MATCH (o:Order)
WHERE o.tenantId = $tenantId
  AND o.status = 'CANCELLED'
  AND o.createdAt < $cutoff
RETURN count(o) AS candidateOrders;
~~~

Count có thể đắt nếu thiếu index, và **count trước delete sau** không tự là một snapshot bất biến khi có concurrent writes.

### 15.1. Xóa theo batch giới hạn

~~~cypher
MATCH (o:Order)
WHERE o.tenantId = $tenantId
  AND o.status = 'CANCELLED'
  AND o.createdAt < $cutoff
WITH o
LIMIT $batchSize
DETACH DELETE o;
~~~

Chạy theo operational workflow có bounded batches, checkpoint và metrics. Mỗi transaction có thể quan sát tập candidates khác do dữ liệu đang thay đổi. Đừng xóa cả database khi chỉ muốn xóa records của một tenant.

### 15.2. Anti-pattern nghiêm trọng

~~~cypher
// DANGER: chỉ phù hợp reset test database cô lập có chủ đích.
MATCH (n)
DETACH DELETE n;
~~~

Không chạy lệnh trên trong production; nó có thể xóa **toàn bộ graph**. Quyền thực thi destructive queries phải được giới hạn theo application role và workflow.

### 15.3. Kết quả cập nhật và xóa

Neo4j Java Driver cung cấp <code>ResultSummary</code> và counters như <code>nodesDeleted</code>, <code>relationshipsDeleted</code>, <code>propertiesSet</code>. Ghi metric/cảnh báo nếu số lượng vượt mức dự kiến; không chỉ kiểm tra “không có exception” là đủ.

## 16. WITH, DISTINCT, aggregation và UNWIND

<code>WITH</code> chuyển các biến/giá trị sang giai đoạn tiếp theo trong query; nó giúp sắp xếp, giới hạn hoặc tổng hợp trước khi đi tiếp qua nhiều relationships.

### 16.1. Giới hạn Order trước khi đi tới Product

~~~cypher
MATCH (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})-[:PLACED]->(o:Order {tenantId: $tenantId})
WITH o
ORDER BY o.createdAt DESC, o.orderId DESC
LIMIT 20
MATCH (o)-[line:CONTAINS]->(p:Product {
    tenantId: $tenantId
})
RETURN o.orderId AS orderId,
       p.sku AS sku,
       line.quantity AS quantity;
~~~

Một Order có thể chứa nhiều Product, vì vậy output có thể **hơn 20 rows** dù giai đoạn WITH chỉ giữ 20 Orders. Nếu muốn một object Order kèm items, cần aggregate và kiểm soát kích thước dữ liệu.

### 16.2. DISTINCT khi nhiều đường đi dẫn tới cùng node

~~~cypher
MATCH (c:Customer {tenantId: $tenantId})
      -[:PLACED]->(o:Order {tenantId: $tenantId})
      -[:CONTAINS]->(p:Product {
          tenantId: $tenantId,
          sku: $sku
      })
RETURN DISTINCT c.customerId AS customerId
LIMIT 100;
~~~

Một Customer có thể mua cùng Product trong nhiều Orders. <code>DISTINCT</code> loại các customer IDs trùng ở kết quả, nhưng không làm các traversal trước đó trở nên miễn phí.

### 16.3. Đếm và tổng tiền không bị nhân vì duplicate paths

~~~cypher
MATCH (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})-[:PLACED]->(o:Order {tenantId: $tenantId})
WITH DISTINCT c, o
RETURN c.customerId AS customerId,
       count(o) AS orderCount,
       sum(o.totalCents) AS totalCents;
~~~

<code>WITH DISTINCT c, o</code> loại duplicate cặp Customer–Order trước khi count/sum, hữu ích nếu graph lịch sử chứa nhiều edges PLACED giữa cùng endpoints. Nếu viết <code>count(DISTINCT o)</code> nhưng vẫn <code>sum(o.totalCents)</code> ngay trên các rows chưa dedup, tổng có thể bị nhân sai.

### 16.4. COLLECT thành list

~~~cypher
MATCH (o:Order {
    tenantId: $tenantId,
    orderId: $orderId
})-[line:CONTAINS]->(p:Product {tenantId: $tenantId})
RETURN o.orderId AS orderId,
       collect({
         sku: p.sku,
         quantity: line.quantity
       }) AS items;
~~~

<code>collect</code> đưa nhiều rows thành list; hạn chế dung lượng nếu một Order có rất nhiều Product. Với Order không có CONTAINS, MATCH không trả Order; dùng OPTIONAL MATCH nếu API cần order với items trống.

### 16.5. UNWIND cho batch input

~~~cypher
UNWIND $products AS product
MERGE (p:Product {
    tenantId: $tenantId,
    sku: product.sku
})
ON CREATE SET p.createdAt = product.createdAt
SET p.name = product.name,
    p.category = product.category
RETURN count(p) AS processedRows;
~~~

<code>UNWIND</code> biến một list thành nhiều rows. Nó không tự dedupe SKU trùng hoặc phân định event nào mới hơn. Application nên validate/dedupe input, chọn rule version và chia batch có kích thước giới hạn thay vì gửi hàng triệu items vào một transaction.

## 17. EXPLAIN, PROFILE và hiệu năng graph traversal

Cypher đúng nghiệp vụ vẫn có thể chậm khi bắt đầu từ tập node lớn, đi qua node có degree rất cao, tạo Cartesian product hoặc sort/collect một tập quá lớn.

### 17.1. EXPLAIN không thực thi query; PROFILE có thực thi

~~~cypher
EXPLAIN
MATCH (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})-[:PLACED]->(o:Order {tenantId: $tenantId})
RETURN o.orderId, o.createdAt
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

<code>EXPLAIN</code> đưa ra kế hoạch mà không thực thi phần thân query. <code>PROFILE</code> thực thi query để cung cấp số liệu thực tế như rows và DB hits (tùy phiên bản/runtime).

**Cảnh báo:** PROFILE trên query <code>SET</code> hoặc <code>DETACH DELETE</code> **thực sự sửa/xóa dữ liệu**. Không dùng PROFILE một destructive query trên production chỉ để xem plan; dùng EXPLAIN hoặc chạy PROFILE trên database test cô lập.

### 17.2. Các thành phần của plan

| Operator/chỉ số | Điều cần hiểu |
|---|---|
| NodeByLabelScan | Tìm theo label, có thể duyệt nhiều nodes |
| NodeIndexSeek | Sử dụng index cho predicate phù hợp |
| NodeUniqueIndexSeek | Tra khóa định danh qua unique index |
| Expand / Expand(All) | Đi từ node theo edges |
| Filter | Loại các rows không phù hợp |
| Sort / Top | Sắp xếp/chọn top-N, có thể dùng memory |
| Eager | Có thể materialize rows khi tối ưu read/write dependencies |
| CartesianProduct | Kết hợp các tập không liên quan, dễ bùng số rows |
| Rows, DB Hits | Ước lượng/counter công việc từng stage |

Tên operator và chi tiết plan thay đổi theo phiên bản Neo4j. Không viết logic dựa trên tên operator cố định; dùng nó để tìm điểm nghẽn trong query shape.

### 17.3. Điểm bắt đầu nên có tính chọn lọc

Nếu truy vấn người mua SKU P-101, unique constraint/index trên <code>(tenantId,sku)</code> có thể giúp tìm Product trước rồi đi ngược edges:

~~~cypher
MATCH (p:Product {
    tenantId: $tenantId,
    sku: $sku
})<-[:CONTAINS]-(o:Order {
    tenantId: $tenantId
})<-[:PLACED]-(c:Customer {
    tenantId: $tenantId
})
RETURN DISTINCT c.customerId AS customerId
LIMIT 100;
~~~

Planner có thể chọn đường khác dựa trên statistics; đo EXPLAIN/PROFILE trên dữ liệu đại diện. Nếu Product cực nóng và có hàng triệu edges, index seek node vẫn nhanh nhưng fan-out traversal có thể đắt. Cần time-window, precomputed summary hoặc đường dữ liệu khác cho use case đó.

### 17.4. Projection và giới hạn payload

Nếu client chỉ cần IDs và status, đừng trả toàn bộ nodes/paths chứa thông tin thanh toán, PII hay nhiều properties. Projection giảm bytes truyền và mapping work, nhưng không tự giảm số edges cần duyệt nếu query pattern chưa tối ưu.

## 18. An toàn truy vấn và giới hạn phạm vi

### 18.1. Parameters thay vì nối string

Đúng:

~~~cypher
MATCH (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})
RETURN c.name;
~~~

Sai:

~~~java
// ANTI-PATTERN: dữ liệu người dùng điều khiển cú pháp query.
String unsafe = "MATCH (c:Customer {customerId:'"
        + untrustedInput + "'}) RETURN c";
~~~

Parameterized values giúp chống injection ở vị trí giá trị và tái sử dụng query shape, nhưng không tự whitelist label/type/property names nếu ứng dụng tự ghép cấu trúc động. Hãy dùng những query templates cố định hoặc cú pháp dynamic identifiers được version hỗ trợ với validation rõ.

### 18.2. Tenant phải từ authentication context

~~~cypher
MATCH (c:Customer {
    tenantId: $authenticatedTenantId,
    customerId: $customerId
})-[:PLACED]->(o:Order {
    tenantId: $authenticatedTenantId
})
RETURN o.orderId;
~~~

Không lấy <code>tenantId</code> do caller tự khai báo làm cơ sở phân quyền. Scope các node liên quan và kiểm tra **write path** không tạo cross-tenant edges. Label/constraint không tự trở thành business authorization.

### 18.3. Giới hạn tài nguyên

Đặt upper bound cho LIMIT, depth của variable-length traversal, số phần tử UNWIND, kích thước payload, số paths/aggregate items, timeout và retry budget. Một query chống injection vẫn có thể phá SLA nếu quét đồ thị quá rộng.

Với destructive query, dùng account database có quyền hạn tối thiểu, transaction boundary rõ, audit và policy riêng. Không biến API HTTP công khai thành một giao diện Cypher console tùy ý.

## 19. Neo4j Java Driver: lifecycle, connection và Session

Java ứng dụng có thể dùng Neo4j Java Driver trực tiếp. Ví dụ dependency Maven:

~~~xml
<dependency>
    <groupId>org.neo4j.driver</groupId>
    <artifactId>neo4j-java-driver</artifactId>
</dependency>
~~~

Hoặc Gradle:

~~~groovy
dependencies {
    implementation("org.neo4j.driver:neo4j-java-driver")
}
~~~

Snippet dưới đây theo API **Neo4j Java Driver 5.x** phổ biến; phiên bản chính xác cần được quản lý theo BOM/dependency policy, Neo4j server và JDK tương ứng. Không tự coi nó là API mới nhất ở mọi major.

### 19.1. Kết nối trực tiếp

~~~java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

public class Neo4jHello {
    public static void main(String[] args) {
        String uri = "neo4j://localhost:7687";
        String password = System.getenv("NEO4J_PASSWORD");

        try (Driver driver = GraphDatabase.driver(
                uri, AuthTokens.basic("neo4j", password))) {

            driver.verifyConnectivity();

            try (Session session = driver.session(
                    SessionConfig.forDatabase("neo4j"))) {
                long result = session.run("RETURN 1 AS answer")
                        .single()
                        .get("answer")
                        .asLong();

                System.out.println(result);
            }
        }
    }
}
~~~

**Driver** được thiết kế để dùng chung, có pooling/routing; thường tồn tại theo lifecycle ứng dụng. **Session** là scope làm việc nhẹ, **không dùng đồng thời trên nhiều thread**; tạo và đóng theo request/job/transaction phù hợp. **Result** liên quan session/transaction và có thể lazy, nên map/consume trước khi đóng scope.

<code>verifyConnectivity()</code> chỉ kiểm tra kết nối cơ bản; không đảm bảo mọi label/constraint/query/privilege đều đúng. <code>neo4j://</code> thường biểu thị routing-aware mode; <code>bolt://</code> dùng kết nối trực tiếp theo cấu hình. Kiểm tra TLS/trust/credentials và topology thực tế.

### 19.2. Spring bean quản lý Driver

~~~java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class Neo4jDriverConfig {

    @Bean(destroyMethod = "close")
    Driver graphDriver() {
        String uri = System.getenv("NEO4J_URI");
        String username = System.getenv("NEO4J_USERNAME");
        String password = System.getenv("NEO4J_PASSWORD");
        return GraphDatabase.driver(
                uri, AuthTokens.basic(username, password));
    }
}
~~~

Mã minh họa ownership. Production cần validate cấu hình, secret manager, TLS, auth, connection pool, timeout và readiness. Nếu Spring Boot/Spring Data Neo4j đã cung cấp Driver bean, không tạo bean thứ hai vô tình. Repository **không đóng Driver trong mỗi request**.

### 19.3. Anti-pattern giữ Session trong singleton

~~~java
// SAI: nhiều HTTP threads dùng chung một Session.
class BadRepository {
    private final Session shared;

    BadRepository(Driver driver) {
        this.shared = driver.session();
    }
}
~~~

Đúng hơn: giữ Driver trong singleton, tạo Session cục bộ trong method rồi đóng bằng try-with-resources.

## 20. Java thực thi các thao tác Cypher cơ bản

### 20.1. MATCH với executeRead và DTO

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.Values;

import java.util.List;

record OrderSummary(
        String orderId,
        String status,
        long totalCents) {}

final class Neo4jOrderReader {
    private final Driver driver;

    Neo4jOrderReader(Driver driver) {
        this.driver = driver;
    }

    List<OrderSummary> recent(
            String tenantId,
            String customerId,
            int limit) {

        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit 1..100");
        }

        String cypher =
            "MATCH (c:Customer {tenantId: $tenantId, " +
            "customerId: $customerId})-[:PLACED]->" +
            "(o:Order {tenantId: $tenantId}) " +
            "RETURN o.orderId AS id, o.status AS status, " +
            "o.totalCents AS total " +
            "ORDER BY o.createdAt DESC, o.orderId DESC " +
            "LIMIT $limit";

        try (Session session = driver.session(
                SessionConfig.forDatabase("neo4j"))) {
            return session.executeRead(tx -> {
                var rs = tx.run(cypher, Values.parameters(
                        "tenantId", tenantId,
                        "customerId", customerId,
                        "limit", limit));

                return rs.list(r -> new OrderSummary(
                        r.get("id").asString(),
                        r.get("status").asString(),
                        r.get("total").asLong()));
            });
        }
    }
}
~~~

<code>executeRead</code> là managed transaction API có thể retry callback khi lỗi tạm thời theo policy driver. Chỉ map dữ liệu trong callback; không gọi gửi email/payment provider hoặc side effect khác trong đó. Nếu <code>totalCents</code> có thể missing, <code>asLong()</code> cần nullable contract và validation.

### 20.2. CREATE và xử lý uniqueness

~~~java
String cypher =
    "CREATE (c:Customer {tenantId: $tenantId, " +
    "customerId: $customerId, name: $name}) " +
    "RETURN c.customerId AS id";

try (Session session = driver.session(
        SessionConfig.forDatabase("neo4j"))) {

    String id = session.executeWrite(tx ->
            tx.run(cypher, Values.parameters(
                    "tenantId", tenantId,
                    "customerId", customerId,
                    "name", name))
              .single().get("id").asString());
}
~~~

Nếu có unique constraint phù hợp, CREATE trùng key có thể báo constraint violation; không bắt mọi exception rồi coi là duplicate. Nếu muốn match-or-create, dùng MERGE với key identity và xét concurrent failures.

### 20.3. MERGE endpoints rồi MERGE relationship

~~~java
String cypher =
    "MERGE (c:Customer {tenantId: $tenantId, " +
    "customerId: $customerId}) " +
    "ON CREATE SET c.name = $customerName " +
    "MERGE (o:Order {tenantId: $tenantId, " +
    "orderId: $orderId}) " +
    "ON CREATE SET o.status = $status, " +
    "o.totalCents = $totalCents " +
    "MERGE (c)-[r:PLACED]->(o) " +
    "ON CREATE SET r.createdAt = $occurredAt " +
    "RETURN o.orderId AS id";

try (Session session = driver.session(
        SessionConfig.forDatabase("neo4j"))) {

    String id = session.executeWrite(tx ->
            tx.run(cypher, Values.parameters(
                    "tenantId", tenantId,
                    "customerId", customerId,
                    "customerName", customerName,
                    "orderId", orderId,
                    "status", status,
                    "totalCents", totalCents,
                    "occurredAt", occurredAt))
              .single().get("id").asString());
}
~~~

<code>occurredAt</code> nên là temporal type Java được Neo4j Driver hỗ trợ và thống nhất với schema (ví dụ <code>OffsetDateTime</code>), không phải object tùy ý. Constraint, stable event IDs, ordering và retry policy vẫn cần được xem xét ngoài cú pháp MERGE.

### 20.4. SET có điều kiện

~~~java
String cypher =
    "MATCH (o:Order {tenantId: $tenantId, " +
    "orderId: $orderId, status: 'CREATED'}) " +
    "SET o.status = 'CONFIRMED' " +
    "RETURN o.orderId AS id";

try (Session session = driver.session(
        SessionConfig.forDatabase("neo4j"))) {

    boolean changed = session.executeWrite(tx ->
            tx.run(cypher, Values.parameters(
                    "tenantId", tenantId,
                    "orderId", orderId))
              .hasNext());
}
~~~

Nếu không trả row, có thể là ID không tồn tại, sai tenant hoặc trạng thái đã đổi. Với CAS nghiêm ngặt dưới đồng thời, không chỉ dựa vào một test nối tiếp; cần version guard/transaction/locking semantics được xác minh trên Neo4j thật.

### 20.5. DELETE với result counters

~~~java
String cypher =
    "MATCH (o:Order {tenantId: $tenantId, " +
    "orderId: $orderId}) DETACH DELETE o";

try (Session session = driver.session(
        SessionConfig.forDatabase("neo4j"))) {

    int deletedNodes = session.executeWrite(tx -> {
        var result = tx.run(cypher, Values.parameters(
                "tenantId", tenantId,
                "orderId", orderId));

        return result.consume()
                .counters()
                .nodesDeleted();
    });
}
~~~

<code>nodesDeleted()</code> đếm nodes, <code>relationshipsDeleted()</code> đếm relationships. Những counters này giúp phát hiện thao tác xóa rộng hơn dự kiến nhưng không thay thế authorization, preflight và audit.

## 21. Transaction, commit và retry trong Neo4j

### 21.1. Một query không phải một transaction đa kho

Neo4j hỗ trợ transaction trong database, nhưng việc transaction Neo4j đã commit không tự làm MongoDB, Redis hoặc Cassandra commit cùng. Nếu Order authoritative ở MongoDB, graph Neo4j nên được coi là **projection** được đồng bộ có kiểm soát trừ khi hệ thống định nghĩa ownership khác.

~~~mermaid
flowchart LR
    A["MongoDB Order + Outbox commit"] --> B["Event publisher"]
    B --> C["Graph projector Java"]
    C --> D["Neo4j transaction MERGE"]
    C --> E["Checkpoint / retry"]
    D --> F["Graph read API"]
    E --> C
~~~

Một thiết kế phổ biến là MongoDB transaction ghi Order và Outbox; publisher chuyển event, Java consumer MERGE nodes/edges trong Neo4j với stable event ID/version, rồi checkpoint sau khi transaction thành công. Khi consumer crash giữa commit và ACK, message có thể được xử lý lại: write path phải có idempotency.

### 21.2. executeRead và executeWrite

Với Neo4j Java Driver 5.x:

~~~java
try (Session session = driver.session(
        SessionConfig.forDatabase("neo4j"))) {

    List<String> ids = session.executeRead(tx ->
            tx.run(
                "MATCH (o:Order {tenantId:$tenantId}) " +
                "RETURN o.orderId AS id LIMIT $limit",
                Values.parameters(
                    "tenantId", tenantId,
                    "limit", 20))
              .list(r -> r.get("id").asString()));
}
~~~

Còn write callback:

~~~java
try (Session session = driver.session(
        SessionConfig.forDatabase("neo4j"))) {

    session.executeWrite(tx -> {
        tx.run(
            "MERGE (c:Customer {tenantId:$tenantId, " +
            "customerId:$customerId})",
            Values.parameters(
                "tenantId", tenantId,
                "customerId", customerId))
          .consume();

        tx.run(
            "MERGE (o:Order {tenantId:$tenantId, " +
            "orderId:$orderId})",
            Values.parameters(
                "tenantId", tenantId,
                "orderId", orderId))
          .consume();

        return null;
    });
}
~~~

Các lệnh trong **một managed transaction callback** thuộc cùng Neo4j transaction. Nếu callback bị ném exception, transaction có thể rollback theo semantics driver/database; commit và error handling vẫn phải được đánh giá theo failure model.

### 21.3. Callback có thể chạy lại

Managed transaction functions có khả năng **retry với transient errors** theo driver policy. Không gọi email, payment provider, Kafka producer không-idempotent hoặc cập nhật Redis/Cassandra trong callback rồi nghĩ Neo4j rollback sẽ đảo side effect ấy.

Thay vào đó:

1. Callback chỉ thực hiện Cypher database operations cần cùng transaction.
2. Event external được lưu/điều phối bằng cơ chế outbox và consumer idempotent nếu cần.
3. Lỗi sau commit nhưng trước ACK phải được xem là **unknown outcome**.
4. Retry chỉ khi command/workflow có thể xử lý lặp an toàn hoặc đã có dedupe.
5. Có timeout/deadline, backoff và classification transient/permanent errors.

### 21.4. Access mode và routing

Trong Neo4j cluster, driver routing có thể gửi read tới reader phù hợp và write tới writer/leader theo topology. Dùng <code>executeRead</code>/<code>executeWrite</code> hoặc access mode rõ thay vì dựa hoàn toàn vào mặc định và URI không rõ nghĩa. Routing không tự đồng nghĩa mọi reader đã có cùng snapshot ngay lập tức trong mọi failure scenario.

### 21.5. Bookmarks và causal consistency

Bookmarks giúp điều phối quan hệ nhân quả giữa các session/transactions trong những topology hỗ trợ. Chẳng hạn request A vừa ghi graph, request B muốn đọc ít nhất dữ liệu sau write đó: truyền/duy trì bookmark theo cơ chế driver tương ứng là một cách hỗ trợ read-your-writes giữa sessions.

Nhưng bookmark **chỉ áp dụng trong phạm vi Neo4j**, không tự chờ MongoDB outbox được projector xử lý, cũng không tự tạo transaction với Redis. Nếu response API cần “đơn vừa tạo phải thấy trong graph ngay”, thiết kế đồng bộ/đợi projection/checkpoint hoặc đọc từ nguồn authoritative thay vì chỉ dựa vào bookmark của một transaction chưa hề cập nhật Neo4j.

## 22. Đồng thời, uniqueness và event replay

### 22.1. Hai CREATE cùng business key

~~~text
Request A: CREATE Customer(tenant-a, cust-01)
Request B: CREATE Customer(tenant-a, cust-01)
~~~

Khi không có constraint, kết quả có thể là hai nodes trùng business key. Với unique constraint trên tuple, một transaction có thể thành công, request khác nhận lỗi conflict/constraint violation. Đây là lý do nên tạo constraint trước khi mở traffic có khả năng concurrency.

### 22.2. Hai MERGE đồng thời

~~~text
A: MERGE Customer(tenant-a,cust-01)
B: MERGE Customer(tenant-a,cust-01)
~~~

MERGE hữu ích cho match-or-create, nhưng không nên dựa vào nó đơn lẻ để hứa uniqueness ở mọi race. Constraint, transaction locking, chính sách retry và integration test mới là bộ bảo vệ có thể kiểm chứng. Nếu gặp constraint conflict trong race, ứng dụng có thể thử đọc lại node theo key sau khi xác định loại lỗi; không biến mọi exception thành success.

### 22.3. Trạng thái đơn theo event version

Giả sử projection nhận:

~~~text
OrderCreated:  eventId=e1, version=1, status=CREATED
OrderPaid:     eventId=e2, version=2, status=PAID
OrderShipped:  eventId=e3, version=3, status=SHIPPED
~~~

Nếu event version 2 đến sau version 3, một câu <code>SET o.status=$status</code> không kiểm tra có thể làm graph quay về PAID. Cần rule:

~~~text
Chỉ áp dụng cập nhật khi incomingVersion > storedVersion
Giữ nguyên hoặc đối soát khi incomingVersion <= storedVersion
~~~

Một mẫu Cypher thể hiện predicate:

~~~cypher
MATCH (o:Order {
    tenantId: $tenantId,
    orderId: $orderId
})
WHERE coalesce(o.lastAppliedVersion, -1) < $incomingVersion
SET o.status = $incomingStatus,
    o.lastAppliedVersion = $incomingVersion
RETURN o.orderId, o.lastAppliedVersion;
~~~

**Quan trọng:** predicate đọc rồi SET trong một query cần được test dưới cạnh tranh thực tế; nếu muốn strict linearizable compare-and-set, phải xét locking/isolation, concurrent writes và retry semantics theo Neo4j version. Không tuyên bố chỉ thêm WHERE là một CAS hoàn hảo dưới mọi lịch xen kẽ.

Một lựa chọn khác là serialize events theo orderId ở upstream, dùng transaction với lock phù hợp và reconciliation định kỳ; phần quan trọng là nêu rõ invariant, không chỉ có một dòng Cypher ngắn.

### 22.4. Graph projection nên có replay/rebuild

Nếu Neo4j bị xóa một Order hoặc có cạnh thiếu, service phải có phương án dựng lại từ MongoDB outbox/history (hoặc nguồn authoritative được chỉ định). Điều này đòi event retention, stable IDs, checkpoint, schema version và cách xử lý snapshot+delta; không tự suy read model luôn phục hồi được nếu event stream đã hết retention.

### 22.5. Transaction retry không tạo exactly-once side effects

Dù Neo4j transaction có tính nguyên tử, hai lần nhận cùng event trên queue vẫn có thể gọi callback hai lần; việc MERGE node/edge giúp giảm duplicate trong mô hình phù hợp, nhưng side effects như tăng counter, cập nhật thời gian hoặc gửi notification vẫn có thể lặp. Dùng operation ID, version, idempotent transaction design và outbox khi cần.

## 23. Neo4j, MongoDB, Redis, Cassandra: chọn đúng nơi lưu

| Câu hỏi nghiệp vụ | Nơi thường phù hợp | Lưu ý |
|---|---|---|
| Đọc document Order theo ID và cập nhật transaction | MongoDB | Source-of-truth nếu nghiệp vụ chọn |
| Cache sản phẩm/phiên đăng nhập với TTL | Redis | Eviction/failover/idempotency |
| Timeline hoạt động theo customer+month | Cassandra | Partition key, clustering order, buckets |
| Customer mua Product nào qua Orders | Neo4j | Traversal relationships, index bắt đầu |
| Tính số lượt xem đơn giản | Redis/Cassandra/analytics theo yêu cầu | Retry/đếm chính xác là bài toán riêng |
| Kiểm tra Order đã PAID ngay sau commit nguồn | MongoDB nếu authoritative | Neo4j projection có thể lag |
| Tìm nhiều-hop relationships | Neo4j | Bounded depth/fan-out, plan/ACL |

Không ép toàn bộ truy vấn vào Neo4j chỉ vì nó diễn đạt được MATCH, cũng không ép graph nhiều-hop thành hàng trăm Redis GET ở Java. Domain invariants và access patterns quyết định source-of-truth, các read models còn lại có thể eventual.

### 23.1. Vì sao dual-write khó?

~~~text
1. Ghi MongoDB Order: OK
2. Ghi Neo4j MERGE Order: timeout
3. Trả API response?
~~~

Nếu MongoDB đã commit nhưng Neo4j chưa cập nhật, một transaction Neo4j không rollback được MongoDB. Nếu Neo4j đã commit nhưng response mất, retry có thể áp dụng thêm side effects. Transactional outbox ở nguồn + idempotent graph projector giúp xác định event phải phát và xử lý lại; vẫn cần monitor projection lag/failed events/reconciliation.

### 23.2. Bookmarks không bảo đảm cross-store read-your-writes

Ngay sau MongoDB write, Neo4j graph query có thể chưa thấy relationship mới. Một Neo4j bookmark chỉ sắp xếp những Neo4j transactions đã có, không thể buộc projector chưa chạy tạo dữ liệu. API cần trả consistency contract rõ: đọc từ MongoDB nếu yêu cầu synchronous, chờ projection với timeout hoặc chấp nhận eventual consistency.

## 24. Integration test với Neo4j thật bằng Testcontainers

Mock Driver/Session chỉ cho biết code gọi query string nào; không chứng minh Cypher syntax, uniqueness constraints, MERGE concurrency, SET semantics, DETACH DELETE, null behavior hay planner thực.

### 24.1. JUnit 5 và Neo4jContainer

Ví dụ test chỉ dùng database container cô lập; dependency cần có JUnit 5, Neo4j Driver và Testcontainers Neo4j module tương thích.

~~~java
import org.junit.jupiter.api.Test;
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.Values;
import org.testcontainers.containers.Neo4jContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class CypherCrudIntegrationTest {

    @Container
    static final Neo4jContainer<?> NEO4J =
        new Neo4jContainer<>("neo4j:5.26")
            .withAdminPassword("test-password-123");

    @Test
    void mergeIsRepeatableAndDeleteIsScoped() {
        try (Driver driver = GraphDatabase.driver(
                NEO4J.getBoltUrl(),
                AuthTokens.basic("neo4j", "test-password-123"));
             Session session = driver.session(
                SessionConfig.forDatabase("neo4j"))) {

            session.run(
                "CREATE CONSTRAINT customer_identity IF NOT EXISTS " +
                "FOR (c:Customer) " +
                "REQUIRE (c.tenantId, c.customerId) IS UNIQUE")
                .consume();

            String upsert =
                "MERGE (c:Customer {tenantId:$tenantId, " +
                "customerId:$customerId}) " +
                "ON CREATE SET c.name=$name";

            for (int i = 0; i < 2; i++) {
                session.executeWrite(tx -> {
                    tx.run(upsert, Values.parameters(
                            "tenantId", "test-tenant",
                            "customerId", "cust-01",
                            "name", "A"))
                      .consume();
                    return null;
                });
            }

            long count = session.executeRead(tx ->
                tx.run(
                    "MATCH (c:Customer {tenantId:$tenantId, " +
                    "customerId:$customerId}) " +
                    "RETURN count(c) AS n",
                    Values.parameters(
                        "tenantId", "test-tenant",
                        "customerId", "cust-01"))
                  .single().get("n").asLong());

            assertEquals(1L, count);
        }
    }
}
~~~

Image tag và dependency là **minh họa**, không có nghĩa Neo4j 5.26 là bản mới nhất. Testcontainers yêu cầu Docker/container runtime và đủ tài nguyên. Test dùng constraint nên giữ namespace riêng hoặc database cô lập; không dùng <code>MATCH (n) DETACH DELETE n</code> trên database production trong bất kỳ test reset nào.

### 24.2. Bảng kiểm thử MATCH/CREATE/MERGE/SET/DELETE

| Nhóm | Setup/operation | Kết quả cần kiểm tra |
|---|---|---|
| MATCH | Customer đã có Order | Chỉ trả đúng Order thuộc tenant |
| MATCH miss | Customer không tồn tại | 0 rows, không giả lỗi network |
| OPTIONAL MATCH | Customer không có Order | Customer có row, o null |
| CREATE | Cùng business key 2 lần không constraint | Có khả năng duplicate |
| Constraint | CREATE cùng key sau unique constraint | Conflict được phân loại |
| MERGE | Chạy lại Customer MERGE 2 lần | Một node theo business key |
| MERGE rel | Chạy lại PLACED giữa hai endpoints | Không có duplicate theo hợp đồng |
| MERGE mutation | Customer đổi tên | Không tạo node mới do name thay đổi |
| ON CREATE SET | createdAt lần đầu | Retry không thay createdAt |
| ON MATCH SET | Update matching path | Chỉ thay những field dự định |
| SET += map | Partial update | Keys khác giữ nguyên |
| SET = map | Replacement test riêng | Phát hiện nguy cơ mất key/fields |
| SET null | Một property bị xóa | IS NULL/exists semantics đúng |
| REMOVE label | Bỏ VipCustomer | Node vẫn tồn tại |
| DELETE rel | Bỏ cạnh PLACED | Endpoints vẫn tồn tại |
| DELETE node có rel | Thử DELETE o | Operation bị từ chối/rollback |
| DETACH DELETE | Xóa Order | Node+edges bị xóa, Product còn |
| Scope tenant | Hai tenants có cùng customerId | Không cross-tenant leakage |
| Event replay | MERGE stable event ID | Không sinh bản sao logical event |
| Out of order | version3 trước version2 | State không rollback về version2 |
| Timeout retry | Commit đã xảy ra nhưng ACK mất | Đối soát theo key/version |

### 24.3. Test concurrency thực sự

Hai threads cùng MERGE <code>Customer(tenant-a,cust-01)</code> và một unique constraint phù hợp. Kiểm tra invariant “chỉ một node với business key”, đồng thời chấp nhận logic xử lý conflict/retry tùy transaction semantics. **Test nối tiếp hai lần MERGE không đủ chứng minh concurrency safety.**

Với state transition, tạo race giữa <code>PAID(version2)</code> và <code>SHIPPED(version3)</code>. Kết quả phải phù hợp contract regardless of arrival order. Nếu test thất bại, cần điều chỉnh serialization/locking/Cypher guard, không chỉ tăng retry.

### 24.4. Test destructive queries phải dùng scope an toàn

Tạo Customer, Order, Product trong một test database; xóa chỉ Order theo tenant+orderId, kiểm tra Customer/Product còn và các edges liên quan biến mất. Không reset production hoặc shared staging bằng lệnh DETACH DELETE không scope.

## 25. Quan sát vận hành và truy vết lỗi Cypher

| Metric / tín hiệu | Vì sao cần |
|---|---|
| Query latency p50/p95/p99 theo operation name | Phát hiện traversal hoặc sort chậm |
| Nodes created/deleted, relationships created/deleted | Kiểm soát blast radius và duplicate writes |
| Properties set, labels added/removed | Kiểm tra update volume |
| Constraint violations | Race, dữ liệu trùng, input sai |
| Transient retries và transaction errors | Biết callback đã bị retry |
| Connection pool wait/exhaustion | Phát hiện rò Session/chờ connection |
| Read/Write transaction durations | Timeout, contention, resource usage |
| PROFILE rows/DB hits | Tìm scan/cartesian/fan-out lớn |
| Graph projection lag | Độ trễ từ MongoDB outbox tới Neo4j |
| Dead letters/reconciliation mismatch | Event chưa áp dụng hoặc dữ liệu bị lệch |

### 25.1. Phân loại lỗi thay vì gom vào not-found

- **Không match:** MATCH trả 0 row khi query thành công.
- **Unique constraint violation:** business key đã tồn tại hoặc cạnh tranh, cần phản hồi phù hợp.
- **Syntax/type/parameter error:** query/code hoặc input schema sai, không retry vô hạn.
- **Transient/deadlock-like failure:** có thể retry theo driver policy và idempotency.
- **Connection/authentication error:** infrastructure/security; không giả là “Customer chưa có”.
- **Timeout sau write:** outcome chưa xác định, đối soát theo stable key/transaction.
- **Memory/expensive query:** giảm traversal, sắp xếp, collect, độ sâu và batch; thêm index nếu phù hợp.

Cần ghi operation name, duration, result counters, error class, retry count; tránh log raw password, URI credentials, các giá trị PII hoặc toàn bộ path graph chứa dữ liệu riêng tư.

### 25.2. Không dùng elementId cho log có tính cam kết dài hạn

elementId có thể hữu ích để chẩn đoán trong một phạm vi thao tác nhưng không nên làm business key hoặc external reference được dùng vĩnh viễn trong nhiều services. Log/tracing nên gắn stable business IDs với chính sách bảo vệ PII và giới hạn cardinality.

### 25.3. EXPLAIN trước khi deploy thay query shape

Khi cập nhật câu MATCH/WHERE/RETURN, thử EXPLAIN trên dữ liệu đại diện, kiểm tra có index seek, số edges/rows ước lượng, Cartesian product, sort/eager. Khi cần PROFILE cho query update/delete, dùng database test cô lập. Có canary để theo dõi latency và graph projection correctness sau rollout.

## 26. Những anti-pattern thường gặp

| Anti-pattern | Hậu quả | Hướng thay thế |
|---|---|---|
| Dùng CREATE cho event replay không guard | Customer/Order/relationship bị tạo trùng | MERGE theo stable identity, unique constraint, dedupe |
| MERGE với name/status/price mutable trong key map | Đổi field tạo node mới hoặc constraint conflict | MERGE theo identity, SET mutable fields |
| MERGE cả Customer–PLACED–Order trong một pattern khi endpoints đã có | Có thể cố tạo trùng endpoints | MATCH/MERGE endpoints trước, MERGE edge sau |
| Tin MERGE một mình bảo đảm uniqueness toàn cục dưới concurrency | Race/duplicate hoặc conflict không xử lý | Unique constraints và concurrency tests |
| Dùng internal elementId làm business key | Reference không có contract bền vững | Tenant-scoped stable IDs |
| Không validate tenantId/customerId trước MERGE | Null key/lỗi hoặc data leak | Validate key, auth-derived tenant |
| Chỉ scope node đầu của path | Có thể traverse tới node tenant khác do dữ liệu sai | Scope mọi node quan trọng; sửa write path |
| MATCH không có điểm bắt đầu chọn lọc | Label scan/traversal lớn | Unique index và selective pattern |
| MATCH hai tập độc lập | Cartesian product | Nối bằng pattern hoặc điều kiện cụ thể |
| Unbounded variable-length traversal | Số paths tăng cực lớn | Giới hạn hop, type, fan-out, deadline |
| RETURN toàn path khi client chỉ cần ID | Payload/PII quá nhiều | Projection DTO theo quyền |
| Coi OPTIONAL MATCH là đúng một row | Một-to-many tạo nhiều rows | Subquery/aggregation/limit có scope |
| Đặt WHERE khiến optional rows null bị lọc hết | Mất Customer không có Order | Đặt điều kiện vào OPTIONAL MATCH đúng scope |
| SET n = partialMap | Xóa các fields không được gửi | SET field hoặc SET += map đã whitelist |
| SET status theo event đến trễ | State rollback về phiên bản cũ | Version/order/reconciliation |
| SET count=count+1 rồi retry | Double count | Idempotency/event ID |
| DELETE node còn edges | Query bị lỗi | Xác định policy, DELETE edges hoặc DETACH DELETE |
| DETACH DELETE thay vì DELETE relationship | Xóa node và mọi edges ngoài ý định | DELETE r có scope |
| MATCH (n) DETACH DELETE n trong API | Xóa toàn database | Không cho destructive unscoped query |
| PROFILE destructive query production | Thực sự xóa/sửa dữ liệu | EXPLAIN, test database |
| Tạo Driver mỗi HTTP request | Connection pool/handshake overhead | Driver singleton |
| Giữ Session dùng chung nhiều threads | Sai lifecycle/thread safety | Session mỗi scope |
| Callback executeWrite gọi service ngoài Neo4j | Retry tạo side effects trùng | Transaction-only callback, outbox |
| Tin transaction Neo4j rollback MongoDB/Redis | Sai cross-store consistency | Ownership, outbox, saga/reconciliation |
| Chỉ mock driver trong test | Không phát hiện Cypher/constraint/race | Integration tests Neo4j thật |

### 26.1. Phân biệt “lỗi query” với “lỗi mô hình”

Nếu một câu MATCH cần quét hàng triệu nodes để trả 20 IDs, đổi driver API hoặc thêm <code>RETURN</code> projection đôi khi không đủ. Cần sửa điểm bắt đầu, index, schema relationship directions, fan-out và read model. Tương tự: nếu event processing tạo duplicate do không có stable business key, thay CREATE bằng MERGE chưa chắc đủ khi input key hoặc ordering không ổn định.

### 26.2. Trả lời câu hỏi “có bao nhiêu row bị thay đổi?”

Một Cypher query có thể match nhiều rows, lặp cùng node hoặc relationships. Metrics <code>propertiesSet</code> không luôn bằng số node nghiệp vụ khác nhau; counts được tính theo thay đổi cụ thể. Muốn biết chính xác số business entities ảnh hưởng, cần query return IDs/counters có contract, test edge duplicates và xác định transaction outcome.

## 27. Bài thực hành: Customer–Order–Product Graph

**Bối cảnh:** Order Service dùng MongoDB làm nguồn sự thật; Neo4j là read model cho truy vấn quan hệ khách hàng, đơn hàng, sản phẩm. Java consumer nhận sự kiện từ outbox và cập nhật graph. Redis có thể giữ cache, Cassandra lưu timeline hoạt động; không có transaction tự động xuyên bốn kho.

### Phần A — Thiết kế graph

Mô hình:

~~~text
(:Customer {
  tenantId,
  customerId,
  name,
  lastAppliedVersion
})

(:Order {
  tenantId,
  orderId,
  status,
  totalCents,
  createdAt,
  lastAppliedVersion
})

(:Product {
  tenantId,
  sku,
  name,
  category
})

(:Customer)-[:PLACED]->(:Order)
(:Order)-[:CONTAINS {quantity}]->(:Product)
~~~

Yêu cầu: giải thích key identity, direction, labels và properties; xác định field nào có thể thay đổi và field nào phải bất biến. Viết composite unique constraints cho Customer, Order và Product theo tenant.

### Phần B — MATCH và OPTIONAL MATCH

Thực hiện:

1. Tìm Customer theo <code>(tenantId,customerId)</code>.
2. Lấy 20 Orders mới nhất của Customer, sorted by createdAt DESC + orderId DESC.
3. Trả Customer kể cả khi chưa có Orders bằng OPTIONAL MATCH.
4. Tìm những Customer từng mua một SKU, tránh customer duplicates.
5. Lấy tất cả Product của một Order kèm quantity của CONTAINS.
6. Tìm Orders PAID có totalCents tối thiểu, với tenant scope đúng ở cả hai nhánh AND/OR nếu cần.
7. Chỉ RETURN những fields DTO sử dụng, không trả toàn path chứa PII.

Với từng query, giải thích số rows có thể trả (0, 1 hoặc nhiều) và khi nào cần DISTINCT, COLLECT hoặc limit/fan-out.

### Phần C — CREATE và MERGE

1. Dùng CREATE tạo Customer mới; chạy lại trên test database và xem kết quả khi chưa có constraint, sau đó thử với constraint.
2. Dùng MERGE chỉ trên Customer identity; SET name sau MERGE.
3. Tạo Order bằng MERGE với tenant+orderId.
4. Tạo PLACED giữa hai endpoints đã match/merge, không MERGE cả pattern như một identity duy nhất.
5. Tạo CONTAINS cho Order và Product; định nghĩa rõ liệu một Order có thể có nhiều lines cùng SKU không.
6. Replay cùng <code>OrderPlaced</code> event hai lần; yêu cầu graph không bị nhân node/edge theo business contract.
7. Cho hai workers đồng thời MERGE Customer cùng key và xác minh constraint giữ uniqueness.

### Phần D — SET, REMOVE và state updates

1. Chuyển Order từ CREATED sang PAID, ghi paidAt từ event nguồn.
2. Dùng SET += map chỉ cho các field được whitelist; test client cố sửa tenantId phải bị từ chối.
3. Phân biệt SET n = map và SET n += map bằng một bản ghi test có các extra fields.
4. Dùng REMOVE để bỏ legacyFlag và VipCustomer label mà không xóa node.
5. Phát lại hai sự kiện version=3 rồi version=2, không cho status trở về version cũ.
6. Test SET null với field optional và xác minh IS NULL/IS NOT NULL.

### Phần E — DELETE và policy

1. Xóa một PLACED relationship, kiểm tra Customer/Order vẫn còn.
2. Thử DELETE Order có CONTAINS/PLACED và quan sát lỗi.
3. Thử DETACH DELETE trên một Order **trong test database**, kiểm tra các edges biến mất và Product/Customer nodes còn.
4. Viết batch cleanup với tenant/status/cutoff, giới hạn batchSize và metric number of changes.
5. Giải thích vì sao không được chạy <code>MATCH (n) DETACH DELETE n</code> trên database đang phục vụ người dùng.

### Phần F — Java Driver

Tạo port:

~~~java
interface OrderGraphPort {
    void upsertOrderPlaced(
            String tenantId,
            String customerId,
            String customerName,
            String orderId,
            long totalCents,
            java.time.OffsetDateTime occurredAt);

    java.util.List<OrderSummary> latestOrders(
            String tenantId,
            String customerId,
            int limit);

    boolean updateStatus(
            String tenantId,
            String orderId,
            String status,
            long eventVersion);

    long deleteOrder(
            String tenantId,
            String orderId);
}
~~~

Điều kiện triển khai:

- Inject một Driver singleton; mỗi method tạo Session riêng theo database, đóng sau khi map/consume results.
- Dùng parameterized Cypher; không nối tenant/customer/label tùy ý vào query text.
- Dùng <code>executeRead</code> cho đọc, <code>executeWrite</code> cho một nhóm update có cùng transaction.
- Không gửi email/Kafka/Redis write không-idempotent bên trong callbacks có thể retry.
- Có unique constraints và event-version policy.
- <code>deleteOrder</code> chỉ xóa đúng tenant/order và trả counters rõ.
- Có logging/metrics theo operation name, không log raw PII hoặc password.
- Thử Neo4j failover/timeout bằng môi trường test phù hợp, không suy từ một node đơn lẻ.

### Phần G — Kiểm thử và báo cáo

| Tiêu chí | Bằng chứng yêu cầu |
|---|---|
| Graph model | Node labels, relationship types, direction, identity |
| Constraints | Unique keys theo tenant và xử lý race |
| MATCH | Pattern/path filtering, cardinality, projection |
| OPTIONAL MATCH | Có Customer nhưng không có Order |
| CREATE | Ý nghĩa tạo mới, duplicate/conflict |
| MERGE | Identity-only, ON CREATE/ON MATCH, edge idempotency |
| SET | Partial update, null/REMOVE, version |
| DELETE | DELETE relationship vs DETACH DELETE node |
| Performance | EXPLAIN/PROFILE, index seek, DB hits, fan-out |
| Security | Tenant scope trên path, quyền ghi/xóa |
| Java lifecycle | Driver singleton, Session per operation |
| Retry | Managed tx callback có thể chạy lại, stable event ID |
| Multi-store | MongoDB source, Neo4j projection lag/reconciliation |
| Integration | Testcontainers, concurrency, null, duplicate, delete |

**Tiêu chí đạt:** sinh graph đúng contract nghiệp vụ, không tạo duplicate nodes/edges khi event replay, ngăn cross-tenant query/write, không xóa nhầm relationship hoặc node, có bằng chứng các đường đọc được index/traversal hợp lý và integration tests trên Neo4j thực.

## 28. Câu hỏi tự đánh giá

1. Property graph có những thành phần nào?
2. Label khác relationship type và property ra sao?
3. Trong <code>(c:Customer)-[:PLACED]-&gt;(o:Order)</code>, hướng cạnh nói gì?
4. <code>MATCH</code> khác <code>CREATE</code> ở hành vi tìm/tạo?
5. Câu MATCH theo Customer→Order trả gì khi Customer chưa có Order?
6. Khi nào dùng <code>OPTIONAL MATCH</code>?
7. Vì sao đặt WHERE sai phạm vi có thể làm mất rows của OPTIONAL MATCH?
8. MATCH không hướng có rủi ro gì khi dữ liệu edge được tạo sai chiều?
9. Vì sao nên bắt đầu graph query từ business key có unique index?
10. <code>LIMIT 20</code> có tự làm traversal toàn graph rẻ không?
11. Một query với hai MATCH độc lập có thể tạo Cartesian product như thế nào?
12. <code>DISTINCT</code> loại trùng kết quả nhưng không nhất thiết giảm chi phí traversal ở đâu?
13. Khi nào cần COLLECT và vì sao nó có thể làm memory tăng?
14. <code>WITH</code> thay đổi scope biến và cardinality thế nào?
15. <code>UNWIND</code> có tự dedupe list input không?
16. CREATE cùng business key hai lần khi không có constraint có thể gây gì?
17. Nếu có constraint, CREATE trùng sẽ thành MERGE hay báo lỗi?
18. MERGE match hoặc tạo theo **pattern** có nghĩa gì?
19. Vì sao không MERGE Customer trên cả ID và name mutable?
20. ON CREATE SET khác ON MATCH SET ở điều kiện thực thi nào?
21. Vì sao MERGE full Customer–PLACED–Order không tương đương ba MERGE riêng?
22. Tại sao phải match/merge endpoints rồi mới MERGE relationship?
23. MERGE một node có xóa được duplicates đã có từ trước không?
24. Vì sao MERGE không tự giải quyết out-of-order event updates?
25. Unique constraint trên (tenantId,customerId) có tự bắt buộc property presence không?
26. <code>SET n += map</code> khác <code>SET n = map</code> như thế nào?
27. SET property bằng null có ý nghĩa gì trong Neo4j?
28. REMOVE label khác DETACH DELETE node như thế nào?
29. Tại sao status counter tăng một lần có thể thành hai lần khi retry?
30. DELETE một node đang có relationship có kết quả gì?
31. DETACH DELETE xóa những thực thể nào, và không tự xóa những node nào?
32. Vì sao DETACH DELETE cần hiểu edges cross-tenant/ownership?
33. Soft delete có luôn đủ đáp ứng privacy erasure requirements không?
34. EXPLAIN và PROFILE khác nhau ở chỗ thực thi query không?
35. Vì sao PROFILE destructive query trên production nguy hiểm?
36. NodeIndexSeek khác NodeByLabelScan ở đường truy cập nào?
37. Index lookup nhanh có bảo đảm traversal của một supernode cũng nhanh không?
38. Vì sao không dùng Neo4j elementId làm business ID bền vững?
39. Driver và Session Neo4j Java khác nhau ở thread safety/lifecycle?
40. executeRead/executeWrite transaction callback có thể chạy lại không?
41. Vì sao không gọi payment API bên trong executeWrite callback?
42. Causal bookmark có buộc MongoDB outbox đã project sang Neo4j không?
43. Khi nào query graph ngay sau MongoDB commit có thể đọc dữ liệu stale?
44. MERGE khi replay event có đủ để tạo exactly-once side effects không?
45. Tại sao cần event version hoặc ordering policy?
46. Null/missing properties ảnh hưởng WHERE thế nào?
47. Khi nào LIMIT và parameterization vẫn chưa đủ bảo vệ khỏi query tốn tài nguyên?
48. Mock Neo4j Driver không kiểm chứng được semantics nào?
49. Khi chạy DELETE trong batch, tại sao count trước đó không tự tạo snapshot?
50. Những metric nào giúp phát hiện fan-out, duplicate edges và projection lag?

**Kết luận:** Cypher diễn đạt đồ thị thông qua patterns: **MATCH** tìm node/relationship, **CREATE** luôn tạo đối tượng mới, **MERGE** match-or-create một pattern, **SET** cập nhật properties/labels, còn **DELETE** và **DETACH DELETE** có phạm vi xóa khác nhau. Dùng các lệnh ấy đúng cần xác định business identity, direction, tenant scope, uniqueness constraints và ý nghĩa của từng transaction. Trong Java, Driver được tái sử dụng còn Session có vòng đời theo một scope công việc; các query phải parameterized, có transaction/retry policy và kết quả được kiểm chứng bằng Neo4j thật. Khi Neo4j kết hợp MongoDB, Redis, Cassandra, không được nhầm tính nguyên tử trong một graph transaction với giao dịch chung giữa các kho; dữ liệu xuyên kho cần ownership, event IDs, idempotency và reconciliation rõ ràng.


