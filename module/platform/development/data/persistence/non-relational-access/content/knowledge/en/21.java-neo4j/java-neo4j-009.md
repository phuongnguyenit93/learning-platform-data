# Truy vấn tùy chỉnh, projection và ánh xạ kết quả

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — học cách ứng dụng Java truy cập và thiết kế đọc/ghi trên các mô hình NoSQL document, key-value, wide-column và graph, với MongoDB, Redis, Cassandra và Neo4j; đồng thời xem xét chỉ mục, tính nhất quán, giao dịch, mở rộng và lỗi.  
> **Chương:** Java và Neo4j. Bài này đào sâu **truy vấn Cypher tùy chỉnh**, **projection** (chỉ trả đúng dữ liệu cần thiết) và **ánh xạ kết quả** vào kiểu Java an toàn, trong cả **Neo4j Java Driver** và **Spring Data Neo4j**.

Một API cần trả “20 đơn gần nhất của khách hàng, kèm trạng thái, tổng tiền và số dòng hàng”. Nếu Java chạy `MATCH (o:Order) RETURN o` rồi trả nguyên node, API có thể làm lộ thông tin không cần thiết, kéo nhiều dữ liệu và phụ thuộc trực tiếp vào cấu trúc graph. Nếu API `MATCH (o)-[:CONTAINS]->(p) RETURN o, p`, mỗi đơn có nhiều sản phẩm sẽ sinh nhiều dòng; mapper lấy `record.single()` hoặc ánh xạ một dòng thành một đơn có thể sai. Nếu người viết chỉ trả vài property nhưng lại yêu cầu framework dựng một **entity có đầy đủ relationships**, kết quả có thể thiếu dữ liệu hoặc không có hình dạng phù hợp.

**Thông điệp trung tâm:** Hãy thiết kế theo thứ tự **câu hỏi nghiệp vụ → hình dạng các dòng Cypher trả về → kiểu DTO/projection Java → quy tắc mapping → giới hạn truy vấn và kiểm thử**. Không nên viết mapper theo giả định “mỗi query chắc chắn trả đúng một node” khi Cypher chưa bảo đảm điều đó.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Phân biệt **custom Cypher query**, **entity mapping**, **interface/DTO projection** và **mapping thủ công từ `Record`/`Value`**.
2. Viết `MATCH`, `OPTIONAL MATCH`, `WITH`, `RETURN`, `collect`, `DISTINCT`, `ORDER BY` và `LIMIT` để kiểm soát hình dạng kết quả.
3. Tránh lỗi nhân bản dòng khi một node có nhiều relationship, sai số lượng do aggregation và lỗi `single()` khi query trả 0 hoặc nhiều record.
4. Dùng Neo4j Java Driver để biến các scalar, temporal values, list/map, node, relationship và path thành DTO Java có kiểm tra null và kiểu.
5. Dùng Spring Data Neo4j với `@Node`, `@Id`, `@Relationship`, repository `@Query` và projection phù hợp; hiểu giới hạn khi custom query chỉ trả một phần graph.
6. Xử lý query parameters, tenant isolation, nullable fields, scalar types, pagination và dữ liệu có số lượng lớn một cách rõ ràng.
7. Phân biệt transaction/session lifecycle với việc materialize result và không để cursor/result sống sau khi đóng tài nguyên.
8. Kiểm tra hiệu năng bằng `EXPLAIN`/`PROFILE`, index trên điểm bắt đầu, fan-out, response size và p95/p99.
9. Viết integration tests xác nhận nội dung dữ liệu, cardinality, kiểu DTO, authorization và các tình huống thiếu quan hệ.

## 2. Ba lớp khác nhau: query, projection và mapping

Một luồng đọc dữ liệu từ graph:

```mermaid
flowchart LR
    A["API request\ncustomerId / tenant"] --> B["Service\nvalidate + authorize"]
    B --> C["Cypher custom query\nMATCH / WHERE / RETURN"]
    C --> D["Neo4j Result\nRecord / Value"]
    D --> E["Mapper hoặc SDN projection"]
    E --> F["DTO\nOrderSummary / OrderDetails"]
    F --> G["JSON response\nđúng field"]
```

- **Custom query:** Diễn đạt *cần tìm dữ liệu nào và kết hợp thế nào* trên graph.
- **Projection:** Chọn *những cột/field nào của kết quả sẽ xuất hiện ở tầng ứng dụng/API*, có thể là scalar, map, DTO hoặc một phần dữ liệu entity.
- **Mapping:** Quyết định *đổi các giá trị Neo4j thành kiểu Java gì*, ví dụ `Value.asString()`, `asLong()`, `asList(...)`, `asNode()` hoặc cơ chế entity mapping của Spring Data Neo4j.

Ví dụ một dòng kết quả:

```cypher
RETURN o.id AS orderId,
       o.status AS status,
       count(p) AS productCount;
```

Đây là **projection ở mức Cypher**. Một record có các key `orderId`, `status`, `productCount`. Java có thể ánh xạ thành:

```java
record OrderSummary(
    String orderId,
    String status,
    long productCount
) {}
```

Nếu Cypher thay alias `productCount` thành `items` mà mapper vẫn gọi `record.get("productCount")`, lỗi mapping xảy ra dù database có dữ liệu đúng.

### 2.1. Khi nào dùng entity, khi nào dùng DTO?

| Nhu cầu | Dạng trả về nên cân nhắc | Lý do |
| --- | --- | --- |
| Tải aggregate để cập nhật trong Neo4j | Entity được mapping đầy đủ theo mục đích | Cần identity và các relationship liên quan đến invariant |
| Danh sách 20 đơn kèm hai field | DTO/closed interface projection | Không tải property không cần |
| Dashboard `count/sum` | Scalar/record DTO | Không có một entity tương ứng cho giá trị tổng hợp |
| Truy vấn nhiều bước trả path | DTO/graph-specific view | Path không tự là entity của một node |
| API có danh sách sản phẩm mỗi đơn | DTO lồng nhau qua `collect` hoặc ánh xạ grouping | Một Order có nhiều Product, không có quan hệ 1-1 với row |
| Dữ liệu đọc cực lớn | Xử lý result theo batch/stream | Không gọi `list()` rồi giữ toàn bộ trong heap |

**Quy tắc:** Dùng entity cho **mô hình lưu trữ**, DTO/projection cho **hợp đồng đọc**. Chúng có thể trùng trong CRUD nhỏ, nhưng không mặc nhiên là cùng một thứ.

## 3. Graph mẫu và định danh nghiệp vụ

Giả sử hệ bán hàng có:

```mermaid
flowchart LR
    C["Customer\nid=cust-42"] -->|"PLACED"| O["Order\nid=ord-104\nstatus=PAID"]
    O -->|"CONTAINS\nlineId=line-1\nquantity=2"| P1["Product\nsku=SKU-7"]
    O -->|"CONTAINS\nlineId=line-2\nquantity=1"| P2["Product\nsku=SKU-8"]
```

Một đơn hàng có thể có **nhiều** cạnh `CONTAINS`. Mỗi cạnh mang `lineId` và `quantity`, còn tên/số SKU thuộc Product. Mục tiêu thiết kế API:

```json
{
  "orderId": "ord-104",
  "status": "PAID",
  "lines": [
    { "lineId": "line-1", "sku": "SKU-7", "quantity": 2 },
    { "lineId": "line-2", "sku": "SKU-8", "quantity": 1 }
  ]
}
```

Đây là **JSON response** mong muốn, không phải cách Neo4j lưu một object lồng nhau trong property của Order. Trong graph, `lines` được dựng từ các relationships.

### 3.1. Ràng buộc định danh cơ bản

Ví dụ chọn `Order.id`, `Customer.id` và `Product.sku` là **unique toàn database**; mọi query vẫn có `tenantId` để áp ranh giới truy cập:

```cypher
CREATE CONSTRAINT order_id_unique IF NOT EXISTS
FOR (o:Order) REQUIRE o.id IS UNIQUE;

CREATE CONSTRAINT customer_id_unique IF NOT EXISTS
FOR (c:Customer) REQUIRE c.id IS UNIQUE;

CREATE CONSTRAINT product_sku_unique IF NOT EXISTS
FOR (p:Product) REQUIRE p.sku IS UNIQUE;
```

Nếu hệ thống chỉ có ID unique **trong từng tenant**, hãy thay bằng composite constraints như `(tenantId, id)`, nhưng đồng thời điều chỉnh chiến lược identity của entity Spring Data Neo4j. Ví dụ `@Id String id` trong bài này giả định ID thực sự unique trên mọi tenant. Không được tạo constraint `id` toàn cục rồi cho phép các tenant dùng ID trùng nhau.

Không chạy DDL schema mỗi HTTP request; đưa vào migration/khởi tạo được quản lý.

### 3.2. Bản ghi thử nghiệm

```cypher
MERGE (c:Customer {id: "cust-42"})
ON CREATE SET c.tenantId = "tenant-a", c.name = "Lan";

MERGE (o:Order {id: "ord-104"})
ON CREATE SET o.tenantId = "tenant-a",
              o.status = "PAID",
              o.createdAt = datetime("2026-11-29T08:00:00Z");

MERGE (p1:Product {sku: "SKU-7"})
ON CREATE SET p1.tenantId = "tenant-a",
              p1.name = "Bàn phím";

MERGE (p2:Product {sku: "SKU-8"})
ON CREATE SET p2.tenantId = "tenant-a",
              p2.name = "Chuột";

MATCH (c:Customer {id: "cust-42"})
MATCH (o:Order {id: "ord-104"})
MERGE (c)-[:PLACED]->(o);

MATCH (o:Order {id: "ord-104"})
MATCH (p1:Product {sku: "SKU-7"})
MERGE (o)-[l1:CONTAINS {lineId: "line-1"}]->(p1)
ON CREATE SET l1.quantity = 2;

MATCH (o:Order {id: "ord-104"})
MATCH (p2:Product {sku: "SKU-8"})
MERGE (o)-[l2:CONTAINS {lineId: "line-2"}]->(p2)
ON CREATE SET l2.quantity = 1;
```

Đây chỉ là fixture cho môi trường test. `MERGE` theo một pattern **không tự tạo mọi bảo đảm uniqueness cạnh** khi concurrent writers hoặc data model có quan hệ trùng. Muốn line uniqueness bất biến, phải thiết kế identity, transaction/concurrency protocol hoặc mô hình `OrderLine` là node riêng.

## 4. Custom Cypher: trả đúng cột API yêu cầu

Truy vấn một danh sách đơn đã thanh toán của một khách hàng:

```cypher
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
      -[:PLACED]->
      (o:Order {tenantId: $tenantId})
WHERE o.status = $status
RETURN o.id AS orderId,
       o.status AS status,
       o.createdAt AS createdAt
ORDER BY createdAt DESC, orderId DESC
LIMIT $limit;
```

Điểm cần nhìn:

- `MATCH` xác định đường Customer → Order bằng relationship `PLACED` đúng chiều.
- `tenantId` được dùng cho **cả hai endpoints** theo hợp đồng; nó phải đến từ authentication/authorization đáng tin, không chỉ từ JSON body.
- `$customerId`, `$status` và `$limit` là **tham số**.
- `RETURN` tạo ba key output, với alias ổn định.
- `ORDER BY` quy định thứ tự; thêm `orderId` làm tie-breaker khi nhiều Order cùng thời điểm.
- `LIMIT` giới hạn **số dòng trả về**, không mặc định ngăn mọi traversal lớn trước đó.

**Không** viết:

```cypher
MATCH (c:Customer)-[:PLACED]->(o:Order)
RETURN c, o;
```

trong API đa tenant mà không có scope, điều kiện phân quyền và giới hạn response. Trả nguyên entity/graph có thể lộ PII hoặc tạo payload khổng lồ.

## 5. Query shape: mỗi relationship khớp có thể tạo thêm một dòng

Ví dụ:

```cypher
MATCH (o:Order {id: $orderId})
      -[line:CONTAINS]->
      (p:Product)
RETURN o.id AS orderId,
       p.sku AS sku,
       line.quantity AS quantity;
```

Với hai dòng hàng, query thường trả:

| orderId | sku | quantity |
| --- | --- | --- |
| ord-104 | SKU-7 | 2 |
| ord-104 | SKU-8 | 1 |

**Một Order không tương đương một Record**. Nếu mapper:

```java
var record = tx.run(query, params).single();
```

nó sẽ ném exception khi có **nhiều dòng**, dù truy vấn và dữ liệu hoàn toàn hợp lệ. Chọn đúng hợp đồng:

- **Danh sách dòng phẳng:** `List<OrderLineRow>`, mỗi record một line.
- **Một Order và danh sách lines:** Dùng `collect` ở Cypher hoặc grouping có kiểm soát trong Java.
- **Một Order duy nhất theo ID:** Query chỉ trả một dòng bằng aggregation, hoặc `single()` với invariant thật sự đã được chứng minh.
- **Một Order có thể thiếu:** Dùng `Optional`/xử lý 0 dòng, không coi `single()` là Optional.

### 5.1. DISTINCT không sửa mọi lỗi thiết kế

`DISTINCT` có thể khử những record có toàn bộ giá trị projection giống nhau. Nhưng:

```cypher
MATCH (o:Order)-[line:CONTAINS]->(p:Product)
RETURN DISTINCT o.id AS orderId;
```

trả mỗi Order một lần nhưng **làm mất thông tin từng line**. Nếu cần sum/count, hãy làm aggregation đúng ý nghĩa; không lạm dụng DISTINCT để che dữ liệu trùng bất hợp lệ.

### 5.2. Đừng nhân đôi dòng do nhiều OPTIONAL MATCH

Một query vừa lấy lines vừa lấy coupons:

```cypher
MATCH (o:Order {id: $orderId})
OPTIONAL MATCH (o)-[:CONTAINS]->(p:Product)
OPTIONAL MATCH (o)-[:USES_COUPON]->(cp:Coupon)
RETURN o.id, p.sku, cp.code;
```

Nếu có 3 sản phẩm và 2 coupon, kết quả có thể là **3 × 2 = 6 dòng**. Lệnh `count(p)` hoặc `sum(line.quantity)` đặt sau phép nhân có thể ra **sai số**. Cần **aggregate từng nhánh trước** rồi mới nối, hoặc dùng subquery thích hợp theo Cypher version.

## 6. collect và OPTIONAL MATCH: DTO lồng nhau mà vẫn giữ Order rỗng

Query trả một record cho một Order, dù Order chưa có Product:

```cypher
MATCH (o:Order {tenantId: $tenantId, id: $orderId})
OPTIONAL MATCH (o)-[line:CONTAINS]->
               (p:Product {tenantId: $tenantId})
WITH o,
     collect(
       CASE
         WHEN p IS NULL THEN null
         ELSE {
           lineId: line.lineId,
           sku: p.sku,
           quantity: line.quantity
         }
       END
     ) AS lines
RETURN o.id AS orderId,
       o.status AS status,
       lines AS lines;
```

Cần hiểu:

1. `OPTIONAL MATCH` giữ Order dù không có cạnh phù hợp.
2. Khi Product không khớp, `CASE` trả null; `collect` bỏ qua null, tạo danh sách rỗng khi không có line.
3. `WITH o, collect(...) AS lines` gom các dòng về một nhóm theo Order.
4. `RETURN` có một record cho Order tìm được.
5. Nếu Order không tồn tại, query vẫn trả **0 record** — không tự tạo Order rỗng.
6. Nếu có hai edges mang cùng `lineId`, `collect` giữ hai phần tử: mapper không được lặng lẽ gộp chúng nếu domain đòi mỗi line duy nhất.

Đặt filter tenant ở **mẫu Product** quan trọng: nếu đặt `WHERE p.tenantId = $tenantId` sai vị trí sau OPTIONAL MATCH, bạn có thể vô tình loại các dòng có Product null. Với query tùy chỉnh, cần test **Order không có Product** và **cạnh lỗi nối Product khác tenant**.

### 6.1. Khi cần nhiều danh sách con

Nếu cần cả lines và coupons, một chiến lược Cypher là gom từng nhánh trong subquery:

```cypher
MATCH (o:Order {tenantId: $tenantId, id: $orderId})

CALL (o) {
  OPTIONAL MATCH (o)-[line:CONTAINS]->(p:Product)
  WHERE p.tenantId = o.tenantId
  RETURN collect(
    CASE WHEN p IS NULL THEN null
         ELSE {lineId: line.lineId, sku: p.sku}
    END
  ) AS lines
}

CALL (o) {
  OPTIONAL MATCH (o)-[:USES_COUPON]->(cp:Coupon)
  WHERE cp.tenantId = o.tenantId
  RETURN collect(
    CASE WHEN cp IS NULL THEN null
         ELSE cp.code
    END
  ) AS couponCodes
}

RETURN o.id AS orderId,
       lines,
       couponCodes;
```

**Phiên bản Cypher:** Cú pháp importing variables `CALL (o) { ... }` thuộc các phiên bản Neo4j mới; nếu server cũ chưa hỗ trợ, dùng cú pháp subquery import tương ứng hoặc tách query rồi gom dữ liệu ở service. Không chọn cú pháp chỉ vì tài liệu của phiên bản khác dùng được.

### 6.2. Lưu ý khi gom một danh sách quá lớn

`collect` tạo một list kết quả trong database. Nếu một Order có hàng triệu lines, một record khổng lồ vẫn gây tốn memory/network dù query chỉ trả **một dòng**. Khi số lượng có thể rất lớn, API nên phân trang line riêng hoặc dùng thiết kế khác, không nhét mọi relationship vào một JSON duy nhất.

## 7. Projection: đơn giản hóa hợp đồng dữ liệu, không chỉ giảm code

Hình dung hai endpoints:

```text
GET /orders?customerId=cust-42
=> OrderSummary:
   orderId, status, createdAt, lineCount

GET /orders/ord-104
=> OrderDetails:
   orderId, status, lines[]
```

Đừng ép cả hai dùng một `OrderEntity` có hàng chục properties và relationships. Mỗi endpoint có **query shape, size budget và DTO riêng**.

### 7.1. Projection scalar

```cypher
MATCH (o:Order {tenantId: $tenantId, id: $orderId})
RETURN o.id AS orderId;
```

Kết quả một scalar nằm trong một `Record`. Mapper nên dùng tên alias, không dựa vào index 0 nếu query có thể đổi thứ tự cột.

### 7.2. Projection count

```cypher
MATCH (o:Order {tenantId: $tenantId, id: $orderId})
OPTIONAL MATCH (o)-[line:CONTAINS]->
               (:Product {tenantId: $tenantId})
RETURN o.id AS orderId,
       count(line) AS lineCount;
```

`count(line)` đếm các relationship khác null. Nó có thể là 0 với Order không có dòng hàng, và 0 không đồng nghĩa Order không tồn tại. Trả row đúng theo MATCH gốc.

### 7.3. Projection map từ Cypher

```cypher
MATCH (o:Order {tenantId: $tenantId, id: $orderId})
RETURN o {
  .id,
  .status,
  createdAt: o.createdAt
} AS orderInfo;
```

`orderInfo` là **map trong kết quả query**, không phải một property Map lồng được lưu trực tiếp trên Order. Java có thể đọc map qua `Value.asMap()` hoặc ánh xạ kiểu tường minh. Nếu mục tiêu là API hợp đồng ổn định, giữ alias/key names rõ ràng và test shape.

## 8. Kiểu dữ liệu Neo4j và Java: khai báo hợp đồng trước khi map

Ví dụ Cypher trả nhiều kiểu:

```cypher
MATCH (o:Order {id: $orderId})
RETURN o.id AS id,
       o.status AS status,
       o.totalMinor AS totalMinor,
       o.paid AS paid,
       o.createdAt AS createdAt,
       labels(o) AS labels,
       properties(o) AS allProperties;
```

Bảng ánh xạ thực hành:

| Neo4j / Cypher value | Java Driver thường dùng | Cần chú ý |
| --- | --- | --- |
| String | `asString()` | Null hoặc thiếu alias phải xử lý riêng |
| Integer (Cypher) | `asLong()` | Có thể vượt `int`; `asInt()` khi miền phù hợp |
| Float | `asDouble()` | Không dùng double cho tiền chính xác |
| Boolean | `asBoolean()` | Missing/null không tự bằng false |
| `date` | `asLocalDate()` | Chỉ ngày, không có giờ/offset |
| `datetime` | `asZonedDateTime()` | Có timezone/offset; định nghĩa conversion sang `Instant` |
| `localdatetime` | `asLocalDateTime()` | Không có timezone; tránh đoán UTC |
| List | `asList(converter)` | Có thể chứa null và nhiều kiểu; kiểm tra mỗi phần tử |
| Map | `asMap()` hoặc converter | Xác minh type key/value; không cast mù |
| Node | `asNode()` | Driver graph value, không phải ORM entity |
| Relationship | `asRelationship()` | Chứa type, start/end element IDs, properties |
| Path | `asPath()` | Có segments/nodes/relationships; không tự là business DTO |
| Null | `Value.isNull()` | Khác với alias không tồn tại trong record |

Mỗi function `asXxx()` có điều kiện kiểu của nó; gọi `asLong()` trên String `"100"` không phải conversion nghiệp vụ được mặc định hỗ trợ. Từ Java Driver, hãy coi mapping failure là **lỗi contract/schema** cần quan sát, không ghi bừa giá trị mặc định để “chạy tiếp”.

### 8.1. Neo4j không có BigDecimal property kiểu decimal arbitrary precision chung

Với số tiền, dùng `amountMinor` kiểu integer (đơn vị nhỏ nhất, kiểm soát overflow) hoặc một biểu diễn decimal có schema riêng. Không lưu `double` rồi map `BigDecimal.valueOf(double)` để cam kết chính xác tài chính. Nếu cần tiền tệ đa đơn vị, kèm `currency` và quy tắc scale/rounding ở domain.

### 8.2. Node ID nội bộ khác business ID

`elementId(n)` và identity mà driver cung cấp là thông tin nội bộ của graph. Không dùng nó làm API ID dài hạn hoặc làm foreign key của MongoDB/Redis/Cassandra nếu không có hợp đồng đặc biệt. Cần `n.id`, `n.sku` hoặc business UUID riêng; constraint phù hợp bảo vệ uniqueness.

## 9. Java Driver: kết nối và vòng đời resource

Java Driver 5.x thường sử dụng `org.neo4j.driver.*`. Ví dụ cấu hình kết nối tối thiểu:

```java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;

String uri = System.getenv("NEO4J_URI");
String username = System.getenv("NEO4J_USER");
String password = System.getenv("NEO4J_PASSWORD");

if (uri == null || username == null || password == null) {
    throw new IllegalStateException("Neo4j configuration missing");
}

try (Driver driver = GraphDatabase.driver(
        uri,
        AuthTokens.basic(username, password))) {

    driver.verifyConnectivity();

    // Tạo Session ngắn cho mỗi đơn vị công việc.
    // Không đóng Driver sau mỗi HTTP request ở ứng dụng thật.
}
```

Trong service thật, `Driver` được quản lý như một bean/tài nguyên dùng chung trong vòng đời ứng dụng; `Session` không phải đối tượng thread-safe để dùng đồng thời trong nhiều requests. Chọn database rõ ràng và cấu hình TLS, credential, retry, timeout, pool theo môi trường.

### 9.1. Một session đọc có scope rõ

```java
import org.neo4j.driver.AccessMode;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

SessionConfig config = SessionConfig.builder()
    .withDatabase("neo4j")
    .withDefaultAccessMode(AccessMode.READ)
    .build();

try (Session session = driver.session(config)) {
    // session.executeRead(...) ở các ví dụ tiếp theo.
}
```

Khi dùng cluster, routing/read mode, bookmarks và replica lag có thể ảnh hưởng việc đọc sau ghi. `executeRead` không mặc nhiên mang snapshot của một transaction khác, cũng không tự cấp quyền cross-tenant.

## 10. Java Driver: ánh xạ một row scalar thành DTO

Định nghĩa DTO bất biến:

```java
import java.time.Instant;

record OrderSummary(
    String orderId,
    String status,
    Instant createdAt,
    long lineCount
) {}
```

Cypher chỉ trả các field cần dùng:

```cypher
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
      -[:PLACED]->
      (o:Order {tenantId: $tenantId})
OPTIONAL MATCH (o)-[line:CONTAINS]->
               (:Product {tenantId: $tenantId})
WITH o, count(line) AS lineCount
RETURN o.id AS orderId,
       o.status AS status,
       o.createdAt AS createdAt,
       lineCount
ORDER BY createdAt DESC, orderId DESC
LIMIT $limit;
```

Java mapping:

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Record;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import java.time.Instant;
import java.util.List;
import java.util.Map;

static OrderSummary toOrderSummary(Record record) {
    var orderId = record.get("orderId").asString();
    var status = record.get("status").asString();
    var createdAtValue = record.get("createdAt");

    Instant createdAt = createdAtValue.isNull()
        ? null
        : createdAtValue.asZonedDateTime().toInstant();

    long lineCount = record.get("lineCount").asLong();

    return new OrderSummary(
        orderId, status, createdAt, lineCount
    );
}

static List<OrderSummary> findOrders(
    Driver driver, String tenantId,
    String customerId, long limit
) {
    if (limit < 1 || limit > 100) {
        throw new IllegalArgumentException("Invalid page size");
    }

    String cypher = """
        MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
              -[:PLACED]->(o:Order {tenantId: $tenantId})
        OPTIONAL MATCH (o)-[line:CONTAINS]->
                       (:Product {tenantId: $tenantId})
        WITH o, count(line) AS lineCount
        RETURN o.id AS orderId,
               o.status AS status,
               o.createdAt AS createdAt,
               lineCount
        ORDER BY createdAt DESC, orderId DESC
        LIMIT $limit
        """;

    try (Session session = driver.session(
            SessionConfig.forDatabase("neo4j"))) {

        return session.executeRead(tx ->
            tx.run(cypher, Map.of(
                "tenantId", tenantId,
                "customerId", customerId,
                "limit", limit
            )).list(record -> toOrderSummary(record))
        );
    }
}
```

Ở trên, `toOrderSummary` và `findOrders` là hai static methods trong cùng lớp mapper/service minh họa. `createdAt` nullable được chấp nhận trong DTO, nhưng production nên xác định có cho phép field thiếu hay không và không biến dữ liệu sai thành null âm thầm.

**Quan trọng:** `.list(...)` materialize kết quả **trong callback**, khi result/transaction còn sống. Không trả `Result` ra ngoài rồi mới gọi `.list()` khi session đã đóng.

### 10.1. Tại sao count(line) chưa chắc là số SKU khác nhau?

Nếu mỗi Order có hai line trỏ tới cùng một SKU, `count(line)=2` là số relationship/dòng hàng, không phải số Product distinct. Nếu muốn số SKU khác nhau:

```cypher
COUNT(DISTINCT p)
```

với `p` được bind trong pattern. Đặt tên DTO `lineCount` hoặc `distinctProductCount` tùy đúng ý nghĩa, không gọi chung `count` rồi đoán.

## 11. Java Driver: ánh xạ map/list lồng từ collect

Định nghĩa DTO:

```java
import java.util.List;

record OrderLineView(String lineId, String sku, long quantity) {}

record OrderDetails(
    String orderId,
    String status,
    List<OrderLineView> lines
) {}
```

Cypher trả đúng một record:

```cypher
MATCH (o:Order {tenantId: $tenantId, id: $orderId})
OPTIONAL MATCH (o)-[line:CONTAINS]->
               (p:Product {tenantId: $tenantId})
WITH o, collect(
  CASE WHEN p IS NULL THEN null
       ELSE {
         lineId: line.lineId,
         sku: p.sku,
         quantity: line.quantity
       }
  END
) AS lines
RETURN o.id AS orderId,
       o.status AS status,
       lines;
```

Java mapper:

```java
import org.neo4j.driver.Record;
import org.neo4j.driver.Value;
import java.util.List;

static OrderLineView toLineView(Value item) {
    if (item.isNull()) {
        throw new IllegalArgumentException("Unexpected null line");
    }

    var data = item.asMap();  // map key -> Java values
    var lineId = (String) data.get("lineId");
    var sku = (String) data.get("sku");
    var quantity = (Number) data.get("quantity");

    if (lineId == null || sku == null || quantity == null) {
        throw new IllegalStateException("Incomplete line projection");
    }

    return new OrderLineView(
        lineId, sku, quantity.longValue()
    );
}

static OrderDetails toDetails(Record record) {
    List<OrderLineView> lines =
        record.get("lines").asList(item -> toLineView(item));

    return new OrderDetails(
        record.get("orderId").asString(),
        record.get("status").asString(),
        List.copyOf(lines)
    );
}
```

Ví dụ giả định `toLineView` và `toDetails` là các static methods trong cùng class. `data.get(...)`/casts ở đây dựa trên **hợp đồng đúng kiểu của query fixture**; nếu schema có dữ liệu sai kiểu, mapper nên ném lỗi có ngữ cảnh thay vì âm thầm chuyển mọi giá trị bằng `toString()`. Không dùng `Map.of(...)` khi projection có thể chứa null vì method này không chấp nhận null keys/values.

### 11.1. Null và danh sách rỗng không giống nhau

- **Không có Order**: truy vấn trả **0 record**.
- **Có Order, không có Product**: record tồn tại, `lines = []` theo query `collect` ở trên.
- **Có line thiếu quantity**: map chứa `quantity=null` (hoặc trường thiếu), cần lỗi schema/validation hoặc chính sách default rõ.
- **Có Product khác tenant**: lọc ở pattern; không vô tình trả thông tin cross-tenant.

Đừng trả `OrderDetails(orderId=null, lines=[])` khi thực tế query không tìm được Order; đó là che khuất lỗi domain.

### 11.2. Khi mapping list có thứ tự nghiệp vụ

`collect` không tự tạo thứ tự line có ý nghĩa. Nếu API cần dòng hàng theo `line.position`, hãy sắp xếp **trước aggregation**:

```cypher
MATCH (o:Order {tenantId: $tenantId, id: $orderId})
OPTIONAL MATCH (o)-[line:CONTAINS]->(p:Product)
WITH o, line, p
ORDER BY line.position ASC, line.lineId ASC
WITH o, collect(
  CASE WHEN p IS NULL THEN null
       ELSE {lineId: line.lineId, sku: p.sku}
  END
) AS lines
RETURN o.id AS orderId, lines;
```

Kiểm tra query plan/phiên bản và dữ liệu thiếu `position`; nếu ordering là contract cứng, không để cả hai tiêu chí sort đều null cho nhiều line.

## 12. Khi trả node, relationship hoặc path thay vì scalar

Một custom query có thể trả graph values:

```cypher
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
      -[placed:PLACED]->(o:Order {tenantId: $tenantId})
RETURN c AS customer,
       placed AS relation,
       o AS order
LIMIT 10;
```

Neo4j Java Driver:

```java
var records = session.executeRead(tx ->
    tx.run(cypher, params).list(record -> {
        var customer = record.get("customer").asNode();
        var edge = record.get("relation").asRelationship();
        var order = record.get("order").asNode();

        return new RelationView(
            customer.get("id").asString(),
            edge.type(),
            order.get("id").asString()
        );
    })
);
```

`RelationView` là DTO tự định nghĩa, chẳng hạn `record RelationView(String customerId, String type, String orderId) {}`. Các đối tượng `Node` và `Relationship` do driver cung cấp là **giá trị kết quả**, không phải entity có thể tự ghi ngược như ORM. Muốn sửa graph, gửi Cypher trong write transaction.

### 12.1. Đường đi nhiều bước

```cypher
MATCH path = (c:Customer {tenantId: $tenantId, id: $customerId})
             -[:PLACED]->
             (o:Order)
             -[:CONTAINS]->
             (p:Product)
WHERE o.tenantId = $tenantId
  AND p.tenantId = $tenantId
RETURN path
LIMIT 30;
```

Mapper có thể dùng `record.get("path").asPath()` và duyệt các `nodes()`/`relationships()` hoặc segments theo API driver tương ứng. **Giới hạn độ dài/số path, loại cạnh và điều kiện tenant** trước khi biến cả graph thành response. `LIMIT 30` trên số path trả về không tự chứng minh engine duyệt ít dữ liệu.

### 12.2. Không lấy ID nội bộ làm khóa nghiệp vụ

Nếu DTO trả `elementId(order)`, các consumer khác có thể lưu nhầm ID đó làm khóa dài hạn. Ưu tiên `order.id`/business identifier có constraint, đặc biệt khi dữ liệu phải liên kết với MongoDB, Redis hoặc Cassandra.

## 13. Xử lý 0, 1 hay nhiều dòng một cách tường minh

Ba hàm/trường hợp thường gặp:

| Ý định | Phong cách Driver | Điều kiện cần nhớ |
| --- | --- | --- |
| Bắt buộc đúng một record | `result.single()` | Ném exception khi 0 hoặc nhiều |
| Có thể không có record | Kiểm tra `hasNext()` rồi `next()`; xác minh không có dòng thứ hai nếu cần | Không coi `single()` là Optional |
| Danh sách hữu hạn | `result.list(mapper)` | Materialize; cần LIMIT/giới hạn bộ nhớ |
| Xử lý lớn theo dòng | Lặp `hasNext()/next()` trong session/transaction | Không giữ cursor sau khi đóng resource |
| Scalar aggregation | `RETURN count(...) AS n`, map `asLong()` | Không nhầm một row count=0 với không có row |

Ví dụ lấy Optional an toàn và kiểm tra cardinality:

```java
import java.util.Optional;

static Optional<OrderDetails> findOptionalDetails(
    org.neo4j.driver.Result result
) {
    if (!result.hasNext()) {
        return Optional.empty();
    }

    var first = result.next();

    if (result.hasNext()) {
        throw new IllegalStateException(
            "Expected at most one Order result"
        );
    }

    return Optional.of(toDetails(first));
}
```

Gọi helper này **trong** `executeRead` khi `Result` còn sống, không trả `Result` từ callback. Với truy vấn một Order theo khóa unique và một nhóm `collect` đúng, việc thấy nhiều row là dấu hiệu query shape hoặc schema đã đổi, không phải cơ hội “lấy hàng đầu tiên cho xong”.

## 14. Truy vấn tùy chỉnh qua Spring Data Neo4j

Spring Data Neo4j (SDN) cung cấp entity mapping và repository. Nó **không phải cùng API** với Neo4j Java Driver thuần, dù cả hai dùng Neo4j ở tầng dưới.

Các vai trò:

- `@Node` định nghĩa domain entity được map tới node.
- `@Id` đánh dấu identity của entity trong Spring Data.
- `@Property` cho phép map property name khác field name.
- `@Relationship` khai báo mối quan hệ entity; việc tải/mapping relationship phụ thuộc mapping model và query.
- `Neo4jRepository<T, ID>` cung cấp CRUD/derived queries.
- `@Query` cho phép viết Cypher cụ thể khi derived query không diễn đạt tốt hình dạng kết quả.
- Projection interface/DTO hỗ trợ giảm bề mặt dữ liệu, nhưng phải tuân quy tắc mapping của **phiên bản SDN** và query shape.

### 14.1. Một entity đơn giản

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Property;

@Node("Order")
public class OrderEntity {
    @Id
    private String id;       // ID unique toàn database trong ví dụ.
    private String tenantId;
    private String status;

    @Property("totalMinor")
    private Long totalMinor;

    protected OrderEntity() {
        // Spring Data mapping.
    }

    public String getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getStatus() { return status; }
    public Long getTotalMinor() { return totalMinor; }
}
```

Nếu dùng `@Id String id`, ví dụ này giả định `id` là property trên node và được khởi tạo theo logic ứng dụng. Khi dùng `@GeneratedValue`, composite identity, converter hoặc immutable records/entities, cách tạo/mapping khác và phải tuân theo phiên bản SDN. Không lấy `@Id` là bảo đảm duy nhất ở database nếu chưa có constraint phù hợp.

### 14.2. Repository và custom @Query trả node

```java
import java.util.List;
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface OrderRepository
        extends Neo4jRepository<OrderEntity, String> {

    @Query("""
        MATCH (o:Order)
        WHERE o.tenantId = $tenantId
          AND o.status = $status
        RETURN o
        ORDER BY o.id ASC
        LIMIT $limit
        """)
    List<OrderEntity> findByTenantAndStatus(
        @Param("tenantId") String tenantId,
        @Param("status") String status,
        @Param("limit") long limit
    );
}
```

Ở đây `RETURN o` trả **node** để SDN map thành `OrderEntity`. Nếu entity có thêm nhiều relationship được @Relationship mapping, **chỉ trả o** có thể không tải toàn bộ graph liên quan. Cần hiểu hợp đồng entity mapping của custom query; không tự giả định repository sẽ phát thêm query để điền mọi cạnh còn thiếu.

**Cảnh báo:** Đừng dùng entity chỉ được tải một phần relationship rồi gọi `save(entity)` vô thức như thể đó là aggregate đầy đủ: tùy mapping và chiến lược persistence, dữ liệu quan hệ có thể bị cập nhật ngoài ý định. Với read-only list API, DTO/projection thường phù hợp hơn.

### 14.3. Interface projection cho danh sách gọn

Ví dụ một **closed projection** yêu cầu các property cơ bản của Order:

```java
public interface OrderBrief {
    String getId();
    String getStatus();
    Long getTotalMinor();
}
```

Khi phiên bản Spring Data Neo4j hỗ trợ projection kiểu này cho query shape đã chọn, repository có thể trả:

```java
@Query("""
    MATCH (o:Order)
    WHERE o.tenantId = $tenantId
    RETURN o
    ORDER BY o.id ASC
    LIMIT $limit
    """)
List<OrderBrief> findOrderBriefs(
    @Param("tenantId") String tenantId,
    @Param("limit") long limit
);
```

**Lưu ý phiên bản:** Cách SDN áp projection với `@Query`, interface và entity graph cần được kiểm chứng bằng integration test trên phiên bản dự án. Dùng `RETURN o` cho projection dựa trên properties entity; **không** thay ngay thành `RETURN o.id AS id, o.status AS status` rồi mặc nhiên kỳ vọng mapping interface/DTO hoạt động y hệt ở mọi SDN release.

### 14.4. DTO projection cho giá trị tổng hợp

Khi query trả `count/sum` chứ không trả một node, cân nhắc DTO dựa trên constructor/record nếu mapping hỗ trợ ở phiên bản SDN:

```java
public record OrderMetrics(String status, long orderCount) {}
```

Query:

```cypher
MATCH (o:Order {tenantId: $tenantId})
RETURN o.status AS status,
       count(o) AS orderCount
ORDER BY status;
```

Đây là **scalar/aggregate result**, không phải graph entity. Nếu SDN phiên bản của dự án không ánh xạ trực tiếp row aliases vào DTO theo cơ chế đã chọn, dùng `Neo4jClient` với mapped query hoặc **Java Driver** để map `Record` tường minh. Đừng sửa schema entity chỉ để chứa `orderCount` là giá trị tính toán.

## 15. Neo4jClient: một cầu nối cho custom read model trong Spring

Spring Data Neo4j cũng cung cấp `Neo4jClient`, hữu ích khi muốn thực hiện custom Cypher và chủ động ánh xạ các cột nhưng vẫn nằm trong Spring infrastructure.

Ví dụ khái niệm (kiểm tra signature trên phiên bản SDN dự án):

```java
import java.util.List;
import org.springframework.data.neo4j.core.Neo4jClient;

record OrderMetrics(String status, long orderCount) {}

public List<OrderMetrics> countOrdersByStatus(
        Neo4jClient client, String tenantId) {

    return client.query("""
            MATCH (o:Order {tenantId: $tenantId})
            RETURN o.status AS status,
                   count(o) AS orderCount
            ORDER BY status
            """)
        .bind(tenantId).to("tenantId")
        .fetchAs(OrderMetrics.class)
        .mappedBy((typeSystem, record) ->
            new OrderMetrics(
                record.get("status").asString(),
                record.get("orderCount").asLong()
            )
        )
        .all()
        .stream()
        .toList();
}
```

Ở đây **mapper là tường minh**, không phải cố biến aggregate thành `OrderEntity`. `all()` thường trả collection và có thể materialize nhiều rows; với thống kê theo số status hữu hạn điều này phù hợp. Với kết quả lớn, cần phân trang/stream/batch tùy API được hỗ trợ.

### 15.1. Chọn Driver hay Neo4jClient/Repository?

| Cách đọc | Điểm mạnh | Giới hạn hoặc điều cần kiểm |
| --- | --- | --- |
| Java Driver `Result/Record/Value` | Full control, explicit mapping, dependency trực tiếp | Tự viết mapper/lifecycle và policy |
| SDN Repository derived query | Ít code cho CRUD và query đơn giản | Có thể không khớp custom aggregation/query shape |
| SDN Repository `@Query` | Cypher rõ, tích hợp mapping/transaction Spring | Phải trả shape mà mapper/projection nhận diện |
| SDN `Neo4jClient` | Custom Cypher + typed mapper trong Spring | Tùy version API, trách nhiệm mapper vẫn cần kiểm thử |
| SDN entity mapping đầy đủ | Có mô hình domain node/relationship rõ | Graph load/save phức tạp có thể tốn chi phí hoặc partial mapping |

**Đừng trộn hai framework trong cùng một đường ghi mà không biết transaction manager nào quản lý transaction.** Chạy raw Driver session riêng bên trong một Spring transaction không tự chắc chắn tham gia cùng transaction do Spring Data Neo4j quản lý. Với read model đơn giản, chọn **một cơ chế** rõ ràng và thống nhất.

## 16. Partial graph, entity mapping và lỗi “thiếu quan hệ”

Một Order có hai `CONTAINS` edges. Truy vấn:

```cypher
MATCH (o:Order {id: $orderId})
RETURN o;
```

trả node nhưng **không trả các relationships** trong row. Nếu SDN entity khai báo:

```java
@Relationship(type = "CONTAINS", direction =
    Relationship.Direction.OUTGOING)
private List<ProductEntity> products;
```

thì không thể suy rằng custom `RETURN o` đã mang mọi relationship cần thiết. Spring Data Neo4j hỗ trợ mapping graph theo cấu trúc kết quả và metadata của entity; một custom query muốn load entity graph phải **trả hình dạng node/relationship phù hợp**, dựa vào tài liệu đúng phiên bản và integration test.

### 16.1. Không “bổ sung” relationship tùy tiện từ DTO

Một API đọc danh sách chỉ cần `OrderSummary` nên trả `OrderSummary`, không cần load `OrderEntity` rồi gọi save. Entity mapping thích hợp khi tầng write phải quản lý relationship lifecycle và domain invariants.

### 16.2. Relationship có properties phải có mô hình riêng khi cần

Nếu `CONTAINS` có `quantity`/`lineId`, dùng DTO projection của line hoặc SDN `@RelationshipProperties` khi mapping đầy đủ. Một danh sách `List<ProductEntity>` không tự biểu diễn quantity của từng edge. Đừng đưa quantity của một đơn vào `Product.quantity` toàn cục.

### 16.3. Vòng lặp graph và payload

Một Customer có nhiều Orders, mỗi Order lại trỏ Customer, Products và các đường khác. Tự serialize graph entities thành JSON có thể tạo recursion, response khổng lồ hoặc lộ dữ liệu nhạy cảm. Tạo DTO có depth và field list rõ ràng cho API; không rely vào object graph mặc định.

## 17. Truy vấn phân trang và thứ tự ổn định

Danh sách theo `createdAt`:

```cypher
MATCH (o:Order {tenantId: $tenantId})
RETURN o.id AS id,
       o.status AS status,
       o.createdAt AS createdAt
ORDER BY createdAt DESC, id DESC
SKIP $skip
LIMIT $limit;
```

Điểm cần nhớ:

- `SKIP` là offset pagination; offset sâu thường có chi phí tăng và dữ liệu có thể dịch chuyển giữa hai trang khi writer thay đổi.
- Thứ tự nên có tie-breaker unique như `id` để các dòng có `createdAt` bằng nhau không đổi chỗ bất định.
- Nếu kết quả query gồm nhiều row trên mỗi Order do relationship expansion, `LIMIT` giới hạn **rows** chứ không phải số Orders.
- `count(*)` trong query nhiều relationship có thể đếm số edges/paths thay vì số Orders; xác định `count(DISTINCT o)` hoặc aggregate từ node đúng phạm vi.
- Khi trả `Page<T>` qua Spring Data repository, cần hiểu count query/sort/paging integration của **phiên bản SDN**; với custom query, kiểm chứng count riêng thay vì mặc định page metadata luôn đúng.

### 17.1. Seek/keyset pagination

Với dữ liệu rất lớn, có thể dùng keyset theo cặp sort:

```cypher
MATCH (o:Order {tenantId: $tenantId})
WHERE o.createdAt < $lastCreatedAt
   OR (o.createdAt = $lastCreatedAt AND o.id < $lastId)
RETURN o.id AS id,
       o.createdAt AS createdAt,
       o.status AS status
ORDER BY createdAt DESC, id DESC
LIMIT $limit;
```

Đây là cursor theo **giá trị business sort**, không phải cursor nội bộ Neo4j. First page không có last cursor thì dùng query khác/nhánh điều kiện rõ. Token paging nên chứa tenant, filter/sort và được ký/validate để không thể giả mạo truy cập tenant khác.

**Keyset không tạo snapshot**: Order được chèn/sửa trong lúc phân trang có thể xuất hiện hoặc biến mất theo semantics của filter/time. Nếu cần kết quả nhất quán tại một thời điểm, phải thiết kế hợp đồng đọc/transaction phù hợp chứ không chỉ thay OFFSET bằng keyset.

### 17.2. Index theo query shape

Một index ứng viên tùy query và phiên bản Neo4j:

```cypher
CREATE INDEX order_tenant_created IF NOT EXISTS
FOR (o:Order)
ON (o.tenantId, o.createdAt);
```

Index giúp chọn node theo predicate/order trong những tình huống phù hợp, nhưng không tự giải quyết fan-out trên các relationships. Cần xem `EXPLAIN`/`PROFILE` và số liệu thật; nếu API cần sort dựa trên field ở edge, có thể phải đổi query/model.

## 18. Bảo mật: Cypher parameters không thay thế quyền truy cập

Một custom query có tham số vẫn có thể rò dữ liệu:

```cypher
MATCH (o:Order)
WHERE o.status = $status
RETURN o;
```

Nếu endpoint không lọc tenant, việc parameterize `$status` chỉ chống nối string sai/injection; **không** ngăn trả Orders thuộc tenant khác. Cần:

1. Lấy `tenantId` từ context đã xác thực và kiểm tra quyền.
2. Scope cả node bắt đầu và node đi qua quan hệ, không chỉ Customer đầu tiên.
3. Không cho client gửi nguyên Cypher hoặc label/type tùy ý vào query backend.
4. Dùng allowlist khi cần sort theo tên property hoặc chọn relationship types động.
5. Trả DTO chỉ với field đã được phép, tránh `RETURN n` khi node có PII.
6. Trên Neo4j, đặt quyền database/role theo mô hình triển khai; không coi filter client-side là lớp duy nhất.

### 18.1. Không nối tên field/sort từ request trực tiếp

Sai:

```java
String cypher = "MATCH (o:Order) RETURN o ORDER BY o."
    + request.getSortField();
```

Tên field có thể làm thay đổi cấu trúc Cypher. Thay bằng allowlist mapping cố định `createdAt`/`id`/`status`, có validation và query shape rõ. Dữ liệu dùng parameter binding; cấu trúc truy vấn không được xây từ input không tin cậy.

## 19. Hiệu năng: projection tiết kiệm dữ liệu nhưng không sửa query tệ

Trả ba property thay vì một node lớn có thể giảm bytes truyền và heap. Tuy vậy, query:

```cypher
MATCH (a)-[:FOLLOWS*1..6]->(b)
RETURN b.id AS id
LIMIT 20;
```

vẫn có thể phải duyệt rất nhiều paths trước khi chọn 20 record. **Projection tối giản không thay thế việc hạn chế graph traversal**.

### 19.1. EXPLAIN và PROFILE

```cypher
EXPLAIN
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
      -[:PLACED]->(o:Order)
RETURN o.id AS orderId, o.createdAt AS createdAt
ORDER BY createdAt DESC
LIMIT 20;
```

`EXPLAIN` cung cấp plan dự kiến. `PROFILE` thực thi để lấy statistics; nếu query có mutation, PROFILE **có thể chạy mutation đó**, nên không dùng bừa trên production.

Những điểm cần đánh giá:

- Node được tìm bằng index seek hay node/label scan?
- Expansion qua relationship nào, số records tăng thế nào?
- Có cartesian product do hai patterns độc lập hoặc nhiều OPTIONAL MATCH?
- Có aggregation/sort trên tập trung gian quá lớn?
- Database hits, allocated memory, số rows thực tế, bytes/network và Java heap.
- p95/p99 latency của endpoint và impact trên các query khác.

### 19.2. Đo chi phí mapper

- `record.get(alias)` và chuyển đổi value có thể gây exception nếu schema thay đổi.
- `asMap()`/`asList()` tạo cấu trúc Java; response rất lớn gây GC.
- `list()` giữ mọi DTO trong bộ nhớ.
- JSON serialization của nested DTO có thể tạo bottleneck sau khi database đã trả kết quả.
- Query N+1 (lấy 100 Orders rồi mỗi Order lại query Products riêng) có thể đắt hơn một query theo batch hoặc DTO projection có giới hạn.

Không tối ưu chỉ bằng cách dùng projection interface mà bỏ qua số query, cardinality và dữ liệu cần serialize.

## 20. Streaming, batching và lifecycle của Result

Với danh sách nhỏ (ví dụ 20 Orders), `.list(mapper)` hoàn toàn hợp lý. Với job export hàng triệu records, nó có thể gây OOM.

Một cách xử lý tuần tự trong phạm vi transaction:

```java
try (Session session = driver.session(
        SessionConfig.forDatabase("neo4j"))) {

    session.executeRead(tx -> {
        var result = tx.run(
            """
            MATCH (o:Order {tenantId: $tenantId})
            RETURN o.id AS id, o.status AS status
            ORDER BY id
            """,
            Map.of("tenantId", tenantId)
        );

        long rows = 0;
        while (result.hasNext()) {
            var record = result.next();
            processRow(record.get("id").asString(),
                       record.get("status").asString());
            rows++;
        }
        return rows;
    });
}
```

`processRow` **phải là xử lý đọc, không có side effect không idempotent** nếu đặt bên trong `executeRead`, vì managed transaction callback có thể được retry sau transient failure. Nếu cần đẩy dữ liệu ra HTTP stream/file/message sink, không trộn external side effect trong callback có thể retry; thiết kế phân trang/batch, checkpoint và idempotency riêng.

**Chú ý:** Một transaction đọc cực dài có thể giữ tài nguyên server, làm chậm công việc khác hoặc timeout. Dùng batch theo keyset/query snapshot policy khi khối lượng lớn; kiểm tra driver reactive/backpressure nếu chọn reactive stack.

### 20.1. Đừng giữ Result/Record graph context không cần thiết

`Result` là cursor/lifecycle gắn với transaction/session. Trả DTO đã materialize ra ngoài để service/controller xử lý; không giữ `Result` rồi gọi `next()` sau khi session đã đóng. Bản thân `Record` chứa các giá trị, nhưng nếu muốn tránh phụ thuộc driver ở API layer, nên map ngay sang DTO.

## 21. Giao dịch, consistency và truy vấn tùy chỉnh

Một request đọc summary từ Neo4j rồi cập nhật MongoDB không có một transaction ACID chung:

```text
Neo4j read: trạng thái ASSIGNED_TO=B
MongoDB read: projection vẫn ASSIGNED_TO=A
Redis cache: giá trị cũ A
```

Nếu Neo4j là source of truth, MongoDB/Redis có thể chậm do consumer lag. Nếu MongoDB là source of truth, Neo4j có thể là projection chưa cập nhật. **Projection đúng kiểu Java** không đồng nghĩa **dữ liệu mới nhất toàn hệ thống**.

### 21.1. Đọc sau ghi trong Neo4j

Dùng `executeWrite` rồi `executeRead` trong các sessions khác nhau có thể cần bookmark/causal consistency theo topology, routing và driver version. Bookmark hỗ trợ read-your-writes theo hợp đồng Neo4j, không tự đồng bộ Redis/MongoDB/Cassandra.

### 21.2. Khi custom query phục vụ update

Không dùng một entity partial projection làm nguồn thay toàn bộ aggregate nếu có nhiều writers. Các lệnh cập nhật cần đúng transaction, version/constraint/locking theo business invariant. Một DTO chỉ có `id` và `status` không tự chứa `version` hoặc mọi relationship để có thể save an toàn.

## 22. Lỗi thường gặp và cách sửa

| Lỗi | Dấu hiệu | Cách xử lý |
| --- | --- | --- |
| Sai alias | `record.get("orderId")` lỗi dù query chạy | Alias cố định, test query/mapper cùng nhau |
| Query trả 0 nhưng dùng `single()` | Exception khi node thiếu | Optional/404 theo hợp đồng |
| Query trả nhiều mà dùng `single()` | Exception khi Order có nhiều lines | `collect` hoặc list DTO phù hợp |
| Cartesian product do nhiều nhánh | Count/sum tăng bất thường | Aggregate từng nhánh hoặc subquery |
| `collect` quá lớn | RAM DB/JVM và network tăng | Phân trang relationship riêng |
| `count(*)` sai | Đếm paths/edges thay vì Orders | `count(DISTINCT o)` hoặc query từ đúng node |
| Mất Order không có Product | Dùng `MATCH` bắt buộc | `OPTIONAL MATCH` + collect null-aware |
| `record.get(alias).asLong()` trên String | Lỗi kiểu | Chuẩn hóa schema và mapper |
| Timezone sai | `localdatetime` bị gán UTC vô căn cứ | Chọn datetime + Instant conversion rõ |
| Price tính bằng float | Sai decimal sau aggregate | Integer minor units/scale rõ |
| List/order không ổn định | Mỗi lần response thứ tự khác | `ORDER BY` trước collect/paging |
| Interface projection thiếu field | Giá trị null hoặc mapping lỗi | RETURN shape đúng SDN version |
| Entity partial được save lại | Relationships bị biến đổi ngoài dự kiến | DTO read model, mapping đầy đủ cho write |
| Java Driver Result bị dùng sau close | Cursor/session error | Materialize trong callback |
| N+1 truy vấn | Latency tăng theo số Order | Query theo batch hoặc collect/projection |
| Tenant leak | Một branch không lọc tenant | Scope mọi endpoints và authorization |
| Sort field nối từ request | Cypher injection/structure drift | Allowlist query shape |
| Keyset paging bỏ sót item mới | Dữ liệu thay đổi khi phân trang | Nói rõ không có snapshot, dùng sync contract |
| Query RETURN node rất lớn | API lộ PII hoặc payload quá lớn | Scalar/DTO projection tối thiểu |
| Transaction callback gọi external API | Side effect có thể lặp khi retry | Outbox/idempotency, tách khỏi callback |
| Driver/SDN version khác ví dụ | Mapping/syntax/API lỗi | Pin versions và integration test |

## 23. Kiểm thử tích hợp cho custom query và mapper

Chỉ unit test DTO constructor không chứng minh Cypher trả đúng số dòng. Cần chạy integration tests trên Neo4j test instance cùng version, constraints và schema như production. Dữ liệu thử phải có graph đa dạng hơn “một Order một Product”.

| Test | Fixture | Kỳ vọng |
| --- | --- | --- |
| Query một Order | Order tồn tại với unique ID | Một record hoặc DTO đúng |
| Order thiếu | Không có Order theo ID | Optional/404, không trả object giả |
| Order có 0 lines | Không có `CONTAINS` | `lines=[]`, Order vẫn tồn tại |
| Order có 2 lines | Hai relationships | Query line phẳng trả hai rows; details collect trả một Order + 2 lines |
| Hai lines cùng SKU | Hai lineId khác nhau | Không bị `DISTINCT` làm mất dòng hợp lệ |
| Hai optional branches | 3 lines + 2 coupons | Không nhân sai count/sum thành 6 |
| Null property | Order chưa có `createdAt` | Mapper thực hiện nullable policy rõ |
| Schema sai kiểu | `quantity="2"` thay vì integer | Mapping lỗi có ngữ cảnh, không silent cast |
| DateTime offset | Zoned datetime có offset khác UTC | Java Instant tương ứng đúng mốc |
| Query aliases đổi | `orderId` thành `id` | Test thất bại để phát hiện drift |
| Tenant A/B | Có edge nối sai tenant | Không trả thông tin tenant khác |
| Missing end node | Customer có edge lỗi/thiếu data | Query và mapping hành xử theo policy |
| Custom SDN @Query | Entity/projection trên cùng fixture | Fields map đúng theo version SDN |
| Partial entity | Entity @Relationship có child nhưng RETURN chỉ root | Test load/save policy, không tự suy đủ graph |
| Pagination tie | Hai Order trùng createdAt | Stable order nhờ ID tie-breaker |
| Deep offset | 10.000+ Orders | Đo latency, cân nhắc keyset |
| Supernode | Customer có hàng trăm nghìn Orders | Projection không che fan-out, p99 budget |
| N+1 | 100 Orders và lines | Kiểm tra số Cypher queries thực tế |
| Driver resource | Close session sau executeRead | DTO dùng được; không giữ Result |
| Retry callback | Transient read/write failure | Không external side effect lặp |
| Read-after-write cluster | Hai sessions và bookmark | Causal visibility theo cấu hình |
| Projection bảo mật | Customer có email/phone | API chỉ trả field được phép |

### 23.1. Kịch bản kiểm thử cardinality tối thiểu

```text
Given:
  Order ord-104 có lines:
    line-1 -> SKU-7 quantity 2
    line-2 -> SKU-8 quantity 1
  Order ord-105 không có lines
When:
  Chạy list query và detail query
Then:
  Detail(ord-104).lines.size == 2
  Detail(ord-105).lines.size == 0
  Detail(ord-104).orderId == "ord-104"
  Không có duplicate Order DTO do join expansion
  Mapper không đọc sai alias hoặc kiểu quantity
```

### 23.2. Kịch bản tenant boundary

```text
Given:
  Customer tenant-a được phép xem Order tenant-a
  Có Product tenant-b bị nối nhầm tới Order tenant-a
When:
  API lấy OrderDetails của tenant-a
Then:
  Không trả SKU/PII của Product tenant-b
  Có log/metric để điều tra edge sai tenant nếu phù hợp
  Không sửa graph tự động chỉ vì đang đọc
```

### 23.3. Kịch bản mapping null rõ ràng

Một property có thể thiếu trong một số node cũ. Test cả **không tồn tại**, **value đúng kiểu** và **value sai kiểu**. Quy định mapper trả null/Optional cho trường thật sự optional; với `id`, `quantity`, `currency` bắt buộc, để fail có thông tin thay vì phát JSON sai nghiệp vụ.

## 24. Bài tập thực hành

**Bối cảnh:** Một ứng dụng Java dùng Neo4j làm graph truy vấn Customer → Order → Product. MongoDB là nguồn sự thật của order document, Redis là cache và Cassandra lưu event theo partition. Đồ thị Neo4j là read model có thể chậm hơn source of truth; mọi API phải tôn trọng tenant.

### Bài tập A — Chọn query shape và projection

Thiết kế ba endpoints:

1. `GET /customers/{id}/orders` trả `OrderSummary(orderId, status, createdAt, lineCount)`.
2. `GET /orders/{id}` trả `OrderDetails(orderId, status, lines[])`.
3. `GET /analytics/order-statuses` trả `OrderMetrics(status, orderCount)`.

Với mỗi endpoint, nêu query Cypher, aliases, kiểu kết quả Java, điều kiện tenant, phương án khi không có data và giới hạn response. Giải thích vì sao trả `OrderEntity` cho cả ba endpoint không nhất thiết tốt.

### Bài tập B — Neo4j Java Driver

Cài đặt `OrderSummary` và `OrderDetails` bằng records. Dùng `Session.executeRead`, parameters và `Record`/`Value` để map:

- String và long.
- `datetime` → `Instant`.
- List of maps từ `collect` → `List<OrderLineView>`.
- Một Order không có lines.
- `single()` khi query thật sự đúng một row và Optional khi Order không tồn tại.

Viết test khi alias bị đổi và quantity mang kiểu String.

### Bài tập C — Spring Data Neo4j

Tạo `OrderEntity` tối thiểu với `@Node`/`@Id`, repository có `@Query` trả entity theo tenant/status và thử interface projection `OrderBrief` với phiên bản SDN dự án. So sánh với `Neo4jClient` mapped DTO từ query aggregate. Giải thích khi nào nên tránh save entity chỉ được tải một phần graph.

### Bài tập D — Hai quan hệ gây nhân dữ liệu

Một Order có 3 lines và 2 coupons. Viết query sai dùng hai `OPTIONAL MATCH` liên tiếp rồi `count` hoặc `sum`; chứng minh sai số. Sau đó sửa bằng aggregation theo nhánh/subquery và viết assertion cho số lines, số coupons, tổng quantity.

### Bài tập E — Pagination và hiệu năng

Cho 1 triệu Orders, 10 triệu CONTAINS edges. So sánh:

- `MATCH (o:Order) RETURN o` không scope.
- Query theo tenant có projection và LIMIT 20.
- Query có SORT/TIE breaker và SKIP sâu.
- Keyset pagination theo `(createdAt,id)`.
- Query đọc mọi lines bằng `collect` của supernode.

Dùng `EXPLAIN`/`PROFILE` có kiểm soát để đo rows, DB hits, memory, index seek, expansion và p95/p99. Nêu rõ projection giúp gì và **không** giúp gì.

### Bài tập F — Độ nhất quán đa kho

MongoDB cập nhật Order thành PAID, nhưng Neo4j projection còn PENDING. Java trả dữ liệu nào cho API thanh toán và API đề xuất sản phẩm? Chỉ rõ source of truth, event/outbox, idempotent consumer, lag và cách thông báo eventual consistency thay vì coi projection “là trạng thái chính xác mới nhất”.

**Tiêu chí chấm:** Bài làm chứng minh được **query trả đúng số dòng**, projection đúng field/kiểu, mapper xử lý null/list/temporal, không có lỗi cross-tenant, và không nhầm entity graph với DTO đọc hoặc snapshot liên kho.

## 25. Checklist trước khi dùng custom query trong production

- [ ] Đã nêu rõ API cần entity graph hay DTO/projection scalar.
- [ ] Custom Cypher có đúng filter, direction của relationship và tenant scope cho mọi endpoints.
- [ ] Alias `RETURN` được giữ ổn định và mapping được test.
- [ ] `MATCH`/`OPTIONAL MATCH` được chọn đúng cho quan hệ bắt buộc/tùy chọn.
- [ ] Biết khi nào một node tạo nhiều records do relationship fan-out.
- [ ] Có aggregation `collect`/`count` đúng, không đếm nhầm do multiple joins/cartesian product.
- [ ] Query nested lists có size limit và sắp xếp nếu ordering là contract.
- [ ] Mapper `Record/Value` xử lý 0/1/nhiều dòng có chủ đích.
- [ ] Null, missing field, giá trị sai kiểu và numeric overflow được xử lý rõ.
- [ ] Datetime/timezone và số tiền có Java type cùng quy ước lưu trữ phù hợp.
- [ ] Không dùng internal graph element ID làm business ID dài hạn.
- [ ] Java Driver Session/Result đúng lifecycle, không trả cursor sống ra ngoài callback.
- [ ] `executeRead`/`executeWrite` callbacks không chứa external side effect không idempotent.
- [ ] SDN entity `@Query` trả graph shape đúng; không gọi save vô thức với entity mapping partial.
- [ ] Spring Data projections/DTO/Neo4jClient được kiểm chứng theo phiên bản thực dùng.
- [ ] Query parameters dùng cho values; dynamic labels/sorts/types có allowlist, không nối input tùy ý.
- [ ] Response chỉ chứa field được phân quyền; không trả node đầy PII khi không cần.
- [ ] Pagination có sort ổn định và policy rõ khi dữ liệu thay đổi; không coi keyset là snapshot.
- [ ] Index trên điểm bắt đầu và query plan `EXPLAIN`/`PROFILE` được đo theo workload.
- [ ] Kiểm tra N+1, supernode fan-out, `collect` list khổng lồ, JVM heap/GC, p95/p99.
- [ ] Integration tests có Order rỗng, nhiều lines, nhiều nhánh optional, tenant khác, null và concurrency cần thiết.
- [ ] Xác định source of truth và projection lag khi MongoDB/Redis/Cassandra/Neo4j đồng bộ bất đồng bộ.
- [ ] Có policy logs/metrics/correlation ID, không ghi payload PII hoặc credential.
- [ ] Mọi tối ưu hóa đều được so sánh với **tính đúng đắn của dữ liệu trả về**, không chỉ số mili giây.

**Tiêu chí hoàn thành:** Khi gặp một truy vấn Cypher tùy chỉnh từ Java, bạn phải trả lời được **(1)** mỗi record biểu diễn một node, một relationship hay một nhóm dữ liệu, **(2)** projection/alias nào tạo ra hợp đồng DTO, **(3)** cách mapping chuẩn các giá trị String/number/datetime/null/list, **(4)** vì sao custom query trên nhiều relationships có thể làm nhân dòng hoặc mất Order không có cạnh, **(5)** cách giữ đúng tenant, phân trang, hiệu năng và transaction scope. Nếu trả lời được bằng code và integration test, bạn đã có nền tảng dùng truy vấn tùy chỉnh, projection và ánh xạ kết quả một cách an toàn trong ứng dụng Java với Neo4j.

