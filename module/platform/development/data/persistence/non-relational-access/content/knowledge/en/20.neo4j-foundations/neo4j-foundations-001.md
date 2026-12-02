# Đỉnh, quan hệ có hướng, nhãn và thuộc tính trong đồ thị

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — học cách ứng dụng Java truy cập các mô hình NoSQL document, key-value, wide-column và graph bằng MongoDB, Redis, Cassandra, Neo4j; thực hành thiết kế thao tác đọc/ghi, đồng thời đánh giá chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi.  
> **Chương:** Neo4j căn bản. Bài này giới thiệu các thành phần của **property graph** trong Neo4j: **đỉnh (node), quan hệ có hướng (relationship), nhãn (label), loại quan hệ (relationship type) và thuộc tính (property)**, từ cách mô hình hóa đến truy vấn Cypher và truy cập qua Java Driver.

Một ứng dụng bán hàng cần trả lời: “Khách hàng Lan đã đặt những đơn nào, mỗi đơn chứa sản phẩm gì, và số lượng từng sản phẩm?”. Với document database, có thể nhúng danh sách vào document hoặc lưu ID để truy vấn tiếp. Với Redis, có thể thiết kế key/Set theo đường truy cập. Với Cassandra, cần thiết kế bảng theo query pattern và partition key. Với **Neo4j**, mối liên hệ giữa thực thể được biểu diễn **trực tiếp bằng cạnh có hướng và có thể có thuộc tính**.

Tuy nhiên, mô hình graph **không tự bảo đảm** dữ liệu đúng, truy vấn nhanh hay quan hệ duy nhất. Nếu tạo node thiếu định danh ổn định, dùng `CREATE` thay `MATCH/MERGE` thiếu kiểm soát hoặc bỏ lọc tenant, hệ thống có thể tạo trùng khách hàng, nối nhầm đơn hàng hoặc duyệt đồ thị với fan-out rất lớn.

**Câu hỏi nền tảng:** “Thực thể nào nên là node, mối quan hệ nào cần là relationship có hướng, label/type diễn đạt điều gì, property nào thuộc về node hoặc relationship, và Java sẽ đọc/ghi chúng với giới hạn nào?”

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **node** (đỉnh), **relationship** (cạnh có hướng), **label** (nhãn của node), **relationship type** (loại của cạnh) và **property** (dữ liệu key–value).
2. Mô tả vì sao một relationship có **start node, end node và đúng một type**; tại sao mẫu truy vấn không chỉ rõ hướng vẫn có thể khớp cạnh có hướng được lưu.
3. Biểu diễn một bài toán Java/NoSQL thành đồ thị đơn giản có định danh nghiệp vụ, labels, types và properties phù hợp.
4. Viết Cypher cơ bản với `CREATE`, `MATCH`, `WHERE`, `RETURN`, `MERGE`, `SET`, `REMOVE`, `DELETE` và `DETACH DELETE`.
5. Hiểu property trên node và relationship; phân biệt field vắng mặt với `null` và nhận diện giới hạn lưu map/object lồng nhau như một property đơn lẻ.
6. Đọc các mẫu quan hệ một chiều, chiều ngược, không chỉ hướng, nhiều bước và có giới hạn độ sâu.
7. Dùng Neo4j Java Driver để thực thi Cypher có tham số, quản lý session/transaction và đọc result theo kiểu dữ liệu.
8. Nhận biết nhu cầu uniqueness constraint, tenant isolation, index, version/idempotency và giới hạn hiệu năng khi duyệt đồ thị lớn.
9. Kiểm thử trường hợp quan hệ sai hướng, node trùng, cạnh trùng, property thiếu và truy vấn không giới hạn.

## 2. Trực giác về mô hình property graph

Neo4j tổ chức dữ liệu thành các **node** đại diện cho thực thể và **relationship** nối giữa các node. Cả node và relationship đều có thể mang **properties**. Node có thể mang nhiều labels, còn mỗi relationship có một **type**.

Ví dụ nghiệp vụ:

```mermaid
flowchart LR
    C["Customer\nid=cust-42\nname=Lan"]
    O["Order\nid=ord-104\nstatus=PAID"]
    P["Product\nsku=SKU-7\nname=Bàn phím"]
    C -->|"PLACED"| O
    O -->|"CONTAINS\nquantity=2"| P
```

Đọc sơ đồ:

- Node `Customer` biểu diễn một khách hàng.
- Node `Order` biểu diễn một đơn hàng.
- Node `Product` biểu diễn một sản phẩm.
- Relationship `PLACED` hướng từ **Customer → Order** diễn đạt “khách hàng đặt đơn”.
- Relationship `CONTAINS` hướng từ **Order → Product** diễn đạt “đơn chứa sản phẩm”; property `quantity` thuộc về **lần xuất hiện của sản phẩm trong đơn**, không nhất thiết thuộc về sản phẩm toàn cục.

### 2.1. Biểu diễn bằng Cypher

```cypher
(c:Customer {id: "cust-42", name: "Lan"})
    -[:PLACED]->
(o:Order {id: "ord-104", status: "PAID"})
    -[:CONTAINS {quantity: 2}]->
(p:Product {sku: "SKU-7", name: "Bàn phím"})
```

Đây là **một mẫu graph (pattern)** để minh họa hình dạng dữ liệu, chưa phải một statement thực thi độc lập. Trong truy vấn thật, thêm `MATCH` hoặc `CREATE`, cùng tham số và điều kiện xác định đối tượng.

### 2.2. Property graph khác bảng hoặc object lồng nhau ra sao?

| Khái niệm | Neo4j property graph | Cách suy nghĩ tương ứng ở hệ khác |
| --- | --- | --- |
| Thực thể | Node mang một hoặc nhiều labels | Row hoặc document |
| Định danh | Property nghiệp vụ và constraint; node cũng có identity nội bộ | Primary key, `_id`, key |
| Liên kết | Relationship có hướng và type rõ ràng | Foreign key, reference ID, join |
| Dữ liệu thuộc liên kết | Properties của relationship | Join table có thêm cột, object liên kết |
| Truy vấn mối liên hệ | Cypher pattern/traversal | JOIN, lookup theo ID, các bảng truy vấn dựng sẵn |
| Sắp xếp/phân trang | `ORDER BY`/`LIMIT` trên kết quả truy vấn | Query sort/page của nguồn dữ liệu |

Không nên kết luận graph luôn nhanh hơn SQL hoặc document database. Ưu thế phụ thuộc **cách dữ liệu được kết nối và các đường truy vấn thực tế**, kích thước graph, cardinality, index và cách giới hạn traversal.

## 3. Node: đỉnh đại diện cho thực thể

Một node có thể biểu diễn khách hàng, tài khoản, đơn hàng, thiết bị, hệ thống, service hoặc khái niệm miền nghiệp vụ khác.

Trong Cypher:

```cypher
(c:Customer {id: "cust-42", name: "Lan"})
```

- `c` là **biến** dùng trong một statement, không phải tên lưu cố định của node trong database.
- `:Customer` là **label**.
- `id` và `name` là **properties**.
- Node thực tế tồn tại sau thao tác tạo phù hợp, chẳng hạn `CREATE`, không phải vì bạn chỉ viết mẫu pattern trong tài liệu.

### 3.1. Một node có thể có nhiều labels

```cypher
CREATE (c:Customer:VerifiedCustomer {
  tenantId: "tenant-a",
  id: "cust-42",
  name: "Lan"
})
RETURN labels(c) AS labels, c.id AS customerId;
```

Node trên mang **hai nhãn** `Customer` và `VerifiedCustomer`. Label có thể giúp truy vấn, tổ chức dữ liệu, xây index/constraint và diễn đạt vai trò/phân loại.

**Nhiều label không có nghĩa node là hai bản sao**. Đó vẫn là một node với identity và properties của nó. Với hệ thống phân quyền, label `VerifiedCustomer` không tự xác thực người dùng; đó chỉ là metadata trong database, phải được cập nhật theo quy tắc nghiệp vụ.

### 3.2. Node có thể không có label

Một node có thể không có label; cú pháp như `()` có thể khớp node bất kỳ. Nhưng trong một dịch vụ lớn, **labels rõ ràng** giúp truy vấn theo loại thực thể, áp ràng buộc, kiểm soát mô hình và tránh scan toàn đồ thị.

```cypher
MATCH (n)
RETURN count(n) AS nodeCount;
```

Đây là truy vấn trên toàn bộ tập node; không nên đưa vào đường nóng của API chỉ vì cú pháp đơn giản. Với request cụ thể, bắt đầu bằng label và property có index/constraint:

```cypher
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
RETURN c.name AS name;
```

## 4. Relationship: cạnh có hướng và có loại

Trong property graph Neo4j, relationship có:

1. Một **node bắt đầu** (start node).
2. Một **node kết thúc** (end node).
3. **Đúng một relationship type**.
4. Có thể có properties, cũng có thể không có.

Ví dụ:

```cypher
(c)-[:PLACED]->(o)
```

nghĩa là relationship `PLACED` được lưu theo chiều **c → o**. Khi nhìn từ o quay về c:

```cypher
(o)<-[:PLACED]-(c)
```

Đây là **cùng một hướng lưu trữ**, chỉ là cách viết mẫu từ phía khác.

### 4.1. Ba mẫu khớp relationship

```cypher
// Khớp quan hệ PLACED từ c tới o.
MATCH (c:Customer)-[:PLACED]->(o:Order)
RETURN c.id, o.id;

// Khớp cùng hướng nhưng viết từ phía Order.
MATCH (o:Order)<-[:PLACED]-(c:Customer)
RETURN o.id, c.id;

// Không ràng buộc hướng khi khớp.
MATCH (a)-[:PLACED]-(b)
RETURN a, b;
```

**Quan trọng:** Mẫu `-[:PLACED]-` “không chỉ hướng” chỉ nói **truy vấn có thể đi hai chiều**; nó **không tạo relationship vô hướng trong database**. Relationship vẫn được lưu với start node và end node cụ thể.

Nếu ứng dụng cần quan hệ xã hội có tính đối xứng (“hai người là bạn bè”), có thể:

- Chọn **một relationship có hướng** với quy ước canonical và truy vấn cả hai chiều khi cần.
- Lưu **hai relationship đối hướng** nếu domain thực sự cần từng chiều riêng.
- Tạo node trung gian biểu diễn một quan hệ có metadata/vòng đời phức tạp.

Lựa chọn phải được định nghĩa trong mô hình. Đừng tạo cả hai hướng chỉ vì nghĩ Neo4j có loại “cạnh vô hướng”.

### 4.2. Relationship phải có type, nhưng không có nhiều type đồng thời

`:PLACED`, `:CONTAINS`, `:FOLLOWS` và `:OWNS` là ví dụ **relationship types**. Mỗi relationship cụ thể có **một** type. Muốn diễn đạt hai hành vi khác nhau giữa cùng cặp node, có thể tạo **hai relationship riêng**, mỗi cái mang một type.

Node có thể mang nhiều labels; relationship không đồng nhất với một node có nhiều labels.

### 4.3. Có thể có self-loop và nhiều cạnh song song

```cypher
CREATE (u:User {id: "u-self"})
CREATE (u)-[:REFERS_TO]->(u);
```

Đây là **self-loop**, một relationship từ node tới chính nó.

Neo4j cũng cho phép **nhiều relationship** giữa cùng cặp node, có thể cùng type:

```cypher
MATCH (a:User {id: "u1"}), (b:User {id: "u2"})
CREATE (a)-[:FOLLOWS {source: "import"}]->(b)
CREATE (a)-[:FOLLOWS {source: "api"}]->(b);
```

Đây là hai relationship khác nhau (giả sử hai node tồn tại). Nếu nghiệp vụ chỉ cho phép **một lần follow từ A tới B**, ứng dụng phải áp quy tắc chống trùng, không coi type và hai endpoints tự tạo một unique constraint.

### 4.4. Một relationship có properties của chính nó

```cypher
MATCH (o:Order {id: "ord-104"})
MATCH (p:Product {sku: "SKU-7"})
CREATE (o)-[line:CONTAINS {
  quantity: 2,
  unitPriceMinor: 1999
}]->(p)
RETURN type(line) AS relationType,
       line.quantity AS quantity;
```

`quantity` và `unitPriceMinor` thuộc về **dòng hàng của đơn**, không phải là `p.currentPriceMinor` của sản phẩm. Giá sản phẩm hiện tại có thể thay đổi, nhưng giá đã áp dụng khi đặt hàng cần một nơi lưu snapshot theo hợp đồng.

Nếu dòng hàng có danh tính riêng, nhiều trạng thái, voucher/điều chỉnh, lifecycle và quan hệ tới kho, cân nhắc mô hình `(:Order)-[:HAS_LINE]->(:OrderLine)-[:FOR_PRODUCT]->(:Product)` thay vì nhồi quá nhiều metadata vào relationship.

## 5. Label khác relationship type và property thế nào?

Ba khái niệm dễ bị lẫn:

| Thành phần | Gắn với | Công dụng | Ví dụ |
| --- | --- | --- | --- |
| **Label** | Node | Phân loại hoặc vai trò của node | `:Customer`, `:VIP` |
| **Relationship type** | Relationship | Diễn đạt ý nghĩa của liên kết | `:PLACED`, `:CONTAINS` |
| **Property** | Node hoặc relationship | Giá trị dữ liệu cho thực thể/liên kết | `name`, `status`, `quantity` |

Ví dụ:

```cypher
CREATE (c:Customer:VIP {
  id: "cust-42",
  name: "Lan",
  active: true
})
CREATE (o:Order {
  id: "ord-104",
  status: "PAID"
})
CREATE (c)-[r:PLACED {channel: "web"}]->(o);
```

- `Customer` và `VIP` là labels trên c.
- `PLACED` là type của r.
- `channel` là property của r.
- `status` là property của o.

**Quy tắc mô hình hóa:** Dùng label cho các nhóm phân loại có ý nghĩa truy vấn/index/constraint; dùng property cho giá trị cụ thể/biến đổi thường xuyên; dùng relationship type khi một kiểu kết nối có ý nghĩa độc lập. Không có một công thức cứng nhắc áp cho mọi domain.

### 5.1. Label không thay thế authorization

Gắn `:TenantA` lên node **không tự ngăn** service của tenant B đọc node đó nếu query và quyền database cho phép. Tenant isolation đòi hỏi thiết kế ở identity/query/security boundary, không chỉ một nhãn tên tenant.

### 5.2. Type không thay thế quy tắc hướng

`FOLLOWS` thường có hướng: A theo dõi B không tự suy ra B theo dõi A. `MARRIED_TO` hay `CONNECTED_TO` có thể mang nghĩa đối xứng trong miền, nhưng hướng vật lý vẫn tồn tại; query phải tuân theo quy ước đã chọn.

### 5.3. Tên label/type là phần cấu trúc query

Trong các mẫu Cypher thông thường, dùng label/type đã xác định trong query tĩnh, chẳng hạn `MATCH (c:Customer)` hoặc `MATCH (a)-[:PLACED]->(b)`. Khi xây query động từ input người dùng, **không nối chuỗi trực tiếp** để tạo label/type hoặc property key chưa được kiểm soát. Thư viện/phiên bản Cypher có thể hỗ trợ một số cú pháp động, nhưng vẫn cần **allowlist, validation và phân quyền**, không coi parameter binding cho giá trị là cơ chế cho phép mọi cấu trúc tùy ý.

## 6. Property: dữ liệu key–value trên node và relationship

Một property có **tên** và một **giá trị thuộc kiểu được Neo4j hỗ trợ**. Node và relationship đều có thể có nhiều properties.

Ví dụ tạo một node:

```cypher
CREATE (p:Product {
  sku: "SKU-7",
  name: "Bàn phím cơ",
  active: true,
  stock: 12,
  priceMinor: 1999,
  tags: ["keyboard", "usb-c"],
  listedAt: datetime("2026-11-29T08:00:00Z")
})
RETURN p;
```

Một số kiểu thường gặp:

- String, Boolean, các kiểu số phù hợp, ví dụ integer/float theo semantics Neo4j.
- Ngày/giờ và duration với các hàm/cấu trúc temporal được hỗ trợ.
- Spatial point khi bài toán có vị trí.
- List các giá trị property phù hợp với ràng buộc kiểu và tính đồng nhất của list theo phiên bản.

**Không nhầm property graph với document store**: Neo4j **không lưu trực tiếp một Map/object lồng nhau tùy ý** như một property của node giống BSON document. Khi cần cấu trúc phức tạp, bạn có thể làm phẳng property, tạo node liên quan hoặc serialize thành string có schema riêng; mỗi cách có đánh đổi về truy vấn, cập nhật và ràng buộc.

### 6.1. Một map có thể là tham số, chưa chắc là property

Hợp lệ khi dùng map để cấp các field cho node:

```cypher
CREATE (c:Customer)
SET c += {
  id: "cust-42",
  name: "Lan",
  active: true
}
RETURN c;
```

Ở đây `SET c += map` **trải các cặp key–value vào properties của node**. Nó không lưu nguyên một object map lồng nhau trong một property duy nhất.

Ví dụ không nên dùng như một property object:

```cypher
// Ý định sai nếu muốn lưu object Map như một property trực tiếp:
CREATE (c:Customer {profile: {city: "Hà Nội", zip: "100000"}});
```

Hãy dùng các property được làm phẳng như `profileCity`, `profileZip`, hoặc node `(:Customer)-[:HAS_PROFILE]->(:Profile)` khi cần quan hệ/metadata độc lập.

### 6.2. Property thiếu và null

Trong Neo4j, gán một property thành `null` thông thường có nghĩa **xóa property** đó:

```cypher
MATCH (c:Customer {id: "cust-42"})
SET c.phone = null
RETURN c.phone IS NULL AS hasNoPhone;
```

Tương tự:

```cypher
MATCH (c:Customer {id: "cust-42"})
REMOVE c.phone;
```

Với các property không tồn tại, phép truy cập `c.phone` trả `null`; điều kiện `IS NULL` kiểm tra trạng thái này. Không thiết kế hợp đồng dựa trên việc phân biệt “property tồn tại nhưng chứa null” với “property vắng mặt” như trong một số document stores; nếu cần ba trạng thái, biểu diễn bằng **property trạng thái riêng** hoặc node/mô hình rõ ràng.

### 6.3. Property không tự có ràng buộc kiểu nghiệp vụ

`priceMinor` âm, `quantity` bằng 0 hay `status` chứa chuỗi vô nghĩa vẫn có thể được ghi nếu ứng dụng và schema constraints không ngăn chặn. Một số edition/phiên bản Neo4j hỗ trợ thêm property type/existence constraints, nhưng phải kiểm tra khả năng triển khai. **Kiểu của giá trị trong graph không thay validation domain**.

## 7. Tạo đồ thị mẫu bằng CREATE

Xét mô hình bán hàng nhỏ gồm một khách hàng, một đơn và hai sản phẩm.

```cypher
CREATE (c:Customer {
  tenantId: "tenant-a",
  id: "cust-42",
  name: "Lan"
})
CREATE (o:Order {
  tenantId: "tenant-a",
  id: "ord-104",
  status: "PAID",
  createdAt: datetime("2026-11-29T08:00:00Z")
})
CREATE (p1:Product {
  tenantId: "tenant-a",
  sku: "SKU-7",
  name: "Bàn phím"
})
CREATE (p2:Product {
  tenantId: "tenant-a",
  sku: "SKU-8",
  name: "Chuột"
})
CREATE (c)-[:PLACED {channel: "web"}]->(o)
CREATE (o)-[:CONTAINS {quantity: 2, unitPriceMinor: 1999}]->(p1)
CREATE (o)-[:CONTAINS {quantity: 1, unitPriceMinor: 799}]->(p2)
RETURN c.id AS customerId,
       o.id AS orderId,
       p1.sku AS firstSku,
       p2.sku AS secondSku;
```

Đây là **một câu lệnh nhiều mệnh đề CREATE** minh họa. Chạy lại có thể tạo **node và relationship trùng nghiệp vụ** nếu chưa có ràng buộc duy nhất hoặc cơ chế idempotency. Đừng dán nguyên lệnh vào production nhiều lần.

### 7.1. Vì sao nên đặt identity nghiệp vụ rõ ràng?

Neo4j quản lý identity nội bộ và có các hàm như `elementId(n)` để tham chiếu phần tử trong ngữ cảnh truy vấn. Tuy nhiên, **ID nội bộ không phải contract định danh nghiệp vụ dài hạn**; không nên lưu chúng làm ID API bền vững hoặc làm foreign ID trong MongoDB/Redis/Cassandra.

Dùng property ổn định, ví dụ:

```text
Customer: (tenantId, id)
Order:    (tenantId, id)
Product:  (tenantId, sku)
```

Tùy topology và cách phân vùng miền nghiệp vụ, có thể dùng UUID toàn cục hoặc compound business key. Sau đó đặt uniqueness constraint để bảo vệ tính duy nhất khi nhiều writers đồng thời tạo node.

### 7.2. Tránh lấy tên làm khóa định danh

`MATCH (c:Customer {name: "Lan"})` có thể khớp **nhiều khách hàng**, kể cả cùng tenant; tên có thể đổi. Dùng `id` ổn định và `tenantId` từ ngữ cảnh xác thực, rồi dùng name như property hiển thị.

## 8. Ràng buộc duy nhất và index cho node

Một graph có nhiều mối quan hệ vẫn cần **schema constraints và index** để không tạo trùng node và để bắt đầu traversal từ đúng điểm.

Ví dụ Cypher trên các phiên bản Neo4j hỗ trợ cú pháp hiện đại:

```cypher
CREATE CONSTRAINT customer_tenant_id IF NOT EXISTS
FOR (c:Customer)
REQUIRE (c.tenantId, c.id) IS UNIQUE;

CREATE CONSTRAINT order_tenant_id IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.id) IS UNIQUE;

CREATE CONSTRAINT product_tenant_sku IF NOT EXISTS
FOR (p:Product)
REQUIRE (p.tenantId, p.sku) IS UNIQUE;
```

Đây là thao tác **schema migration**, không chạy mỗi HTTP request. Tạo constraint có thể thất bại khi dữ liệu cũ đang vi phạm tính duy nhất; cần làm sạch/đối soát dữ liệu trước.

Một số truy vấn theo thời gian có thể hưởng lợi từ index riêng:

```cypher
CREATE INDEX order_status_date IF NOT EXISTS
FOR (o:Order)
ON (o.tenantId, o.status, o.createdAt);
```

Tên index/cú pháp và loại index phụ thuộc Neo4j version và edition. Không tạo index cho mọi property bằng trực giác; dùng `EXPLAIN`/`PROFILE` và workload thực tế để kiểm tra chọn index.

### 8.1. Uniqueness có phạm vi label và property

Constraint trên `(c:Customer {tenantId,id})` bảo vệ **các Customer node** theo cặp khóa đó. Nó không tự ngăn một node khác mang label `ExternalCustomer` hoặc `Supplier` dùng cùng ID nếu không có ràng buộc tương ứng. Khi một node có nhiều labels, phải thiết kế quy tắc identity giữa các labels.

### 8.2. Constraint trên node không tự cấm cạnh trùng

Uniqueness của `Order.id` không có nghĩa mỗi Order chỉ có đúng một `PLACED` edge hoặc một edge `CONTAINS` cho mỗi sản phẩm. Mối quan hệ cardinality cần được bảo vệ bằng quy trình ghi, kiểm tra trạng thái hoặc mô hình có identity/constraint thích hợp. Không dùng node uniqueness như bằng chứng tự động về uniqueness của edges.

## 9. Đọc dữ liệu bằng MATCH và RETURN

`MATCH` là cách diễn đạt **mẫu graph cần tìm**. Có thể match node theo label/property và từ đó đi theo relationship.

### 9.1. Tìm đơn của một khách hàng

```cypher
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
      -[:PLACED]->(o:Order)
WHERE o.tenantId = $tenantId
RETURN o.id AS orderId,
       o.status AS status,
       o.createdAt AS createdAt
ORDER BY o.createdAt DESC, o.id DESC
LIMIT $limit;
```

- `$tenantId`, `$customerId` và `$limit` là **tham số**, không nối trực tiếp vào query string.
- `MATCH` bắt đầu từ khách hàng đã xác định và đi theo cạnh `PLACED` đúng chiều.
- `WHERE` còn kiểm tra tenant trên Order, tránh trả nhầm dữ liệu liên tenant nếu graph bị nối sai.
- `RETURN` chọn các scalar cần thiết thay vì trả toàn bộ node có PII.
- `ORDER BY`/`LIMIT` là hợp đồng kết quả. Không có sort thì thứ tự các order không được bảo đảm.

### 9.2. Truy vấn nhiều bước

```cypher
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
      -[:PLACED]->(o:Order)
      -[line:CONTAINS]->(p:Product)
WHERE o.tenantId = $tenantId
  AND p.tenantId = $tenantId
RETURN o.id AS orderId,
       p.sku AS sku,
       p.name AS productName,
       line.quantity AS quantity,
       line.unitPriceMinor AS unitPriceMinor
ORDER BY o.id, p.sku
LIMIT $limit;
```

Kết quả có **một dòng cho mỗi đường khớp pattern**, không mặc định một dòng cho mỗi Order. Một order chứa hai product tạo ít nhất hai dòng. Nếu graph có nhiều relationship cùng type giữa cùng cặp node, số dòng có thể lớn hơn mong đợi.

### 9.3. Truy vấn chiều ngược

Muốn từ Product biết đơn hàng nào chứa nó:

```cypher
MATCH (p:Product {tenantId: $tenantId, sku: $sku})
      <-[:CONTAINS]-(o:Order)
WHERE o.tenantId = $tenantId
RETURN o.id AS orderId
ORDER BY o.id
LIMIT $limit;
```

Không cần tạo một cạnh đối hướng `PRODUCT_IN_ORDER` nếu domain chỉ cần đọc ngược từ mối quan hệ đã có. Cypher hỗ trợ duyệt lại hướng lưu trữ hiện có.

### 9.4. OPTIONAL MATCH khi một liên kết có thể vắng mặt

```cypher
MATCH (c:Customer {tenantId: $tenantId})
OPTIONAL MATCH (c)-[:REFERRED_BY]->(referrer:Customer)
WHERE referrer.tenantId = $tenantId
RETURN c.id AS customerId,
       referrer.id AS referrerId
LIMIT $limit;
```

`OPTIONAL MATCH` tương tự một phép nối tùy chọn: nếu không có nhánh phù hợp, các biến từ nhánh đó có thể là `null`. Không nhầm với `MATCH` bắt buộc, vốn loại những dòng không có liên kết. Cần đặt điều kiện của phần optional đúng vị trí và kiểm tra semantics để không vô tình biến kết quả trở thành chỉ những customer đã có referrer.

## 10. CREATE và MERGE: tạo mới khác tìm hoặc tạo

### 10.1. CREATE luôn có ý định tạo

```cypher
CREATE (c:Customer {
  tenantId: $tenantId,
  id: $customerId,
  name: $name
})
RETURN c;
```

Nếu chưa có uniqueness constraint, hai request trùng ý định có thể tạo **hai node**. Nếu constraint tồn tại, request thứ hai có thể bị lỗi unique key — ứng dụng cần đối soát dữ liệu chứ không tự bỏ lỗi hoặc sửa ID ngẫu nhiên.

### 10.2. MERGE cố tìm mẫu; nếu không khớp, tạo mẫu

```cypher
MERGE (c:Customer {
  tenantId: $tenantId,
  id: $customerId
})
ON CREATE SET
  c.name = $name,
  c.createdAt = datetime()
RETURN c;
```

`MERGE` dựa trên **pattern được chỉ định**, không phải phép “upsert toàn bộ object” bất chấp metadata. Chọn các property định danh ổn định làm phần match; dùng `ON CREATE SET`/`ON MATCH SET` theo hợp đồng.

Nếu đặt `name` là một phần của pattern:

```cypher
MERGE (c:Customer {
  tenantId: $tenantId,
  id: $customerId,
  name: $name
});
```

khi name đổi, pattern có thể không khớp node cũ và cố tạo node khác, hoặc vướng uniqueness constraint trên ID. Tên hiển thị **không phải identity** nên không đưa vào khóa `MERGE` nếu domain cho phép đổi tên.

### 10.3. MERGE toàn bộ đường đi có thể gây kết quả bất ngờ

Phân biệt:

```cypher
// Nguy hiểm nếu dự kiến luôn tái sử dụng từng endpoint:
// MERGE tìm đúng toàn bộ pattern trước khi tạo phần chưa khớp.
MERGE (c:Customer {id: $customerId})
      -[:PLACED]->
      (o:Order {id: $orderId});
```

với thiết kế kiểm soát:

```cypher
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
MATCH (o:Order {tenantId: $tenantId, id: $orderId})
MERGE (c)-[r:PLACED]->(o)
RETURN type(r) AS relationType;
```

Trường hợp thứ hai **xác định endpoints trước**, sau đó chỉ xử lý quan hệ giữa đúng hai node. Nếu endpoint không tồn tại thì `MATCH` không tạo node ngầm và query không trả bản ghi tương ứng.

**Lưu ý đồng thời:** `MERGE` hỗ trợ match/create trong transaction nhưng **không thay thế mọi uniqueness guarantee**, nhất là với relationship không có constraint/identity thích hợp khi nhiều writer cạnh tranh. Kiểm tra schema, tính duy nhất và xử lý retry theo hợp đồng ứng dụng.

## 11. SET, REMOVE: thay đổi label và property đúng ý định

### 11.1. Thêm hoặc thay property

```cypher
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
SET c.name = $newName,
    c.updatedAt = datetime()
RETURN c.id AS id, c.name AS name;
```

`SET` đặt giá trị property; nếu property chưa có, nó được thêm. Một lần `SET` trên node không tự cập nhật tất cả những node khác liên quan.

### 11.2. Cập nhật map: patch khác replace toàn bộ

```cypher
// Patch các property có trong map, giữ property khác.
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
SET c += $allowedChanges
RETURN c;
```

`SET c += $allowedChanges` cho phép cập nhật các property được cung cấp; map có thể chứa giá trị `null` mang ý nghĩa xóa property đó. Nếu `allowedChanges` lấy nguyên từ JSON request chưa validate, client có thể sửa `tenantId`, `id` hoặc vai trò nhạy cảm — đây là lỗi **mass assignment**. Chỉ xây map từ whitelist các field được phép.

Khác với:

```cypher
// Thay toàn bộ tập properties bằng map,
// có thể làm mất tenantId/id và các metadata khác.
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
SET c = $replacementProperties;
```

`SET c = map` thay **tập properties**, không thay label hay các relationship nối với node. Nó có thể làm mất business ID/tenant field và phá hợp đồng query. Dùng chỉ khi thực sự định replace đủ property set và đã validate toàn bộ.

### 11.3. Xóa property và nhãn

```cypher
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
REMOVE c.legacyPhone
SET c:VIP
RETURN labels(c) AS labels;
```

`REMOVE c.legacyPhone` xóa một property. `SET c:VIP` thêm label `VIP`; `REMOVE c:VIP` sẽ bỏ label mà không xóa node hoặc edges. Không nhầm “bỏ nhãn” với “xóa thực thể”.

### 11.4. Cập nhật property trên relationship

```cypher
MATCH (o:Order {tenantId: $tenantId, id: $orderId})
      -[line:CONTAINS]->
      (p:Product {tenantId: $tenantId, sku: $sku})
SET line.quantity = $quantity
RETURN line.quantity AS quantity;
```

Nếu graph có **hai relationship CONTAINS** giữa cùng Order/Product, mẫu này khớp và cập nhật cả hai. Đó có thể là bug mô hình dữ liệu. Trước khi update, định nghĩa “một line cho mỗi (order, sku)” hay “nhiều lines có ID riêng”; không dựa vào giả định database tự gộp edges.

## 12. Khi nào dùng node trung gian thay vì property của relationship?

Ví dụ quan hệ đơn–sản phẩm với `quantity` đơn giản có thể đặt trên relationship. Nhưng khi một dòng hàng có:

- `lineId` độc lập, có thể cập nhật/xóa theo ID.
- Nhiều lần giao hàng, hoàn trả, khuyến mãi.
- Tình trạng fulfillment riêng từng dòng.
- Quan hệ tới kho, kiện hàng, nhà cung cấp.
- Nhu cầu audit lịch sử hoặc authorization riêng.

thì node `OrderLine` có thể rõ ràng hơn:

```mermaid
flowchart LR
    O["Order ord-104"] -->|"HAS_LINE"| L["OrderLine line-1\nqty=2\nunitPriceMinor=1999"]
    L -->|"FOR_PRODUCT"| P["Product SKU-7"]
```

Một Cypher pattern:

```cypher
MATCH (o:Order {tenantId: $tenantId, id: $orderId})
MATCH (p:Product {tenantId: $tenantId, sku: $sku})
CREATE (line:OrderLine {
  tenantId: $tenantId,
  id: $lineId,
  quantity: $quantity,
  unitPriceMinor: $unitPriceMinor
})
CREATE (o)-[:HAS_LINE]->(line)
CREATE (line)-[:FOR_PRODUCT]->(p);
```

Cần uniqueness constraint phù hợp cho `OrderLine(tenantId,id)`. Ví dụ là thao tác tạo mới, không tự idempotent khi retry; nếu create thất bại giữa workflow, transaction Neo4j trong **cùng database** giúp bảo đảm các câu lệnh trong một managed transaction được commit/rollback cùng nhau theo chính sách. Các tác dụng phụ ngoài Neo4j vẫn cần idempotency/outbox.

**Nguyên tắc:** Khi một quan hệ có vòng đời/identity hoặc cần nhiều liên kết riêng, “biến quan hệ thành node” có thể giảm nhập nhằng.

## 13. Duyệt graph: pattern nhiều bước, đường đi và giới hạn

Một thế mạnh của graph database là biểu đạt các mối liên hệ nhiều bước:

```cypher
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
      -[:PLACED]->
      (o:Order)
      -[:CONTAINS]->
      (p:Product)
WHERE o.tenantId = $tenantId AND p.tenantId = $tenantId
RETURN DISTINCT p.sku AS sku
ORDER BY sku
LIMIT $limit;
```

`DISTINCT` giúp khử sản phẩm lặp nếu khách hàng mua cùng sản phẩm trong nhiều đơn. Không mặc định `DISTINCT` là miễn phí; nhiều đường đi hoặc nhiều mối quan hệ có thể tạo tập trung gian lớn trước khi dedupe.

### 13.1. Đường đi là gì?

Một **path** gồm chuỗi node và relationship khớp một pattern. Có thể đặt tên path:

```cypher
MATCH path = (c:Customer {tenantId: $tenantId, id: $customerId})
             -[:PLACED]->
             (o:Order)
             -[:CONTAINS]->
             (p:Product)
WHERE o.tenantId = $tenantId AND p.tenantId = $tenantId
RETURN length(path) AS hops,
       [n IN nodes(path) | labels(n)] AS nodeLabels,
       [r IN relationships(path) | type(r)] AS edgeTypes
LIMIT $limit;
```

- `length(path)` đếm **số relationship**, không phải số node.
- `nodes(path)` trả các node trên path.
- `relationships(path)` trả các relationship trên path.

Không nên trả toàn bộ path chứa thông tin nhạy cảm cho API công khai; chọn projection tối thiểu.

### 13.2. Đường đi độ dài biến thiên

Ví dụ mạng người theo dõi:

```cypher
MATCH (u:User {tenantId: $tenantId, id: $userId})
MATCH path = (u)-[:FOLLOWS*1..3]->(other:User)
WHERE other.tenantId = $tenantId
RETURN DISTINCT other.id AS suggestedUserId
ORDER BY suggestedUserId
LIMIT 100;
```

`*1..3` là cách viết variable-length traversal phổ biến trong Cypher trên các phiên bản hỗ trợ; các phiên bản mới có cú pháp quantified path patterns khác, cần đối chiếu phiên bản triển khai. Ý nghĩa ở đây là đi **1 tới 3 bước** theo hướng `FOLLOWS`.

**Cảnh báo lớn:** Chỉ cần tăng depth từ 3 lên 8, số đường đi có thể tăng bùng nổ nếu mỗi node có nhiều cạnh. `LIMIT 100` trên kết quả **không đảm bảo engine chỉ phải khám phá 100 path**. Cần giới hạn điểm bắt đầu, kiểu cạnh, độ sâu, predicate, cardinality và đo query plan.

### 13.3. Hướng không chỉ là cách vẽ mũi tên

Ở quan hệ `A -[:FOLLOWS]-> B`:

- Tìm những người A theo dõi: `(a)-[:FOLLOWS]->(b)`.
- Tìm ai theo dõi A: `(a)<-[:FOLLOWS]-(b)`.
- Tìm hàng xóm bất kể hướng: `(a)-[:FOLLOWS]-(b)`.

Ba truy vấn có **ý nghĩa nghiệp vụ khác nhau**. Không chọn mẫu không hướng chỉ vì nó “trả nhiều kết quả hơn”.

## 14. Cardinality và mô hình hóa đúng quan hệ

Khi thiết kế graph, cần phát biểu cardinality bằng ngôn ngữ miền:

| Quan hệ | Đầu nguồn | Đầu đích | Quy tắc nghiệp vụ ví dụ |
| --- | --- | --- | --- |
| `PLACED` | Customer | Order | Mỗi Order thuộc đúng một Customer; một Customer có nhiều Orders |
| `CONTAINS` | Order | Product | Mỗi Order có nhiều Products; mỗi Product thuộc nhiều Orders |
| `FOLLOWS` | User | User | Có hướng; A theo B không kéo theo B theo A |
| `MEMBER_OF` | User | Team | Một user có thể ở nhiều team; role thuộc membership |
| `DEPENDS_ON` | Service | Service | Có hướng; không nhất thiết đối xứng, có thể tạo chu trình |

**Neo4j lưu được nhiều quan hệ; nó không tự kiểm tra toàn bộ cardinality domain.** Ví dụ “mỗi Order chỉ thuộc một Customer” cần có quy tắc trong service, các lệnh cập nhật và kiểm thử. Nếu muốn chuyển chủ sở hữu Order, phải quyết định xóa/cập nhật cạnh cũ thế nào trong một transaction.

### 14.1. Không tạo fan-out vô hạn

Nếu một node Product có hàng triệu Order nối vào, query từ Product sang tất cả Orders có thể sinh số dòng rất lớn. “Hàm truy vấn chỉ có một MATCH” không có nghĩa công việc nhỏ. Có thể cần:

- Bắt đầu từ phía có predicate chọn lọc (ví dụ Order thuộc tenant và khoảng ngày).
- Giới hạn type/hướng/hop count.
- Phân trang có sort ổn định và index trên điểm bắt đầu.
- Thiết kế lại supernode hoặc thêm chiều phân loại/bucket nếu workload phù hợp.
- Dùng query aggregates/đường truy cập đã chuẩn hóa thay vì trả mọi path.

## 15. Java Neo4j Driver: kết nối, tham số và đọc đồ thị

Neo4j Java Driver cho phép chạy Cypher qua kết nối Bolt/Neo4j protocol, thường dùng `org.neo4j.driver.*`. API ví dụ dưới đây thuộc phong cách driver hiện đại với `Driver`, `Session` và **managed transactions** (`executeRead`, `executeWrite`); version cụ thể cần được quản lý cùng dependency/Neo4j server.

### 15.1. Tạo Driver đúng vòng đời

```java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

String uri = System.getenv("NEO4J_URI");
String user = System.getenv("NEO4J_USER");
String password = System.getenv("NEO4J_PASSWORD");

if (uri == null || user == null || password == null) {
    throw new IllegalStateException("Neo4j connection configuration missing");
}

try (Driver driver = GraphDatabase.driver(
        uri, AuthTokens.basic(user, password))) {

    driver.verifyConnectivity();

    try (Session session = driver.session(
            SessionConfig.forDatabase("neo4j"))) {
        // Chạy các query trong ví dụ dưới bằng session này.
    }
}
```

`Driver` quản lý tài nguyên và connection pool, nên tạo **một lần theo vòng đời ứng dụng** thay vì tạo trong mỗi HTTP request. Khối `try` minh họa chương trình độc lập. `Session` có vòng đời ngắn theo đơn vị công việc; không chia sẻ tùy tiện session giữa nhiều threads. Cấu hình TLS, timeout, routing, database và credential theo môi trường, không đặt secret trong code.

### 15.2. Đọc dữ liệu với Cypher parameters

```java
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import java.util.List;
import java.util.Map;

record OrderView(String orderId, String status) {}

String cypher = """
    MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
          -[:PLACED]->(o:Order)
    WHERE o.tenantId = $tenantId
    RETURN o.id AS orderId, o.status AS status
    ORDER BY o.createdAt DESC, o.id DESC
    LIMIT $limit
    """;

try (Session session = driver.session(
        SessionConfig.forDatabase("neo4j"))) {

    List<OrderView> orders = session.executeRead(tx ->
        tx.run(cypher, Map.of(
            "tenantId", tenantId,
            "customerId", customerId,
            "limit", 20
        )).list(record -> new OrderView(
            record.get("orderId").asString(),
            record.get("status").asString()
        ))
    );

    for (OrderView order : orders) {
        System.out.println(order);
    }
}
```

`tenantId` phải lấy từ ngữ cảnh đã xác thực; `customerId` được validate theo miền; status ở đây được giả định là String không null. Nếu property có thể null, cần kiểm tra `Value.isNull()` hoặc ánh xạ tùy chọn phù hợp.

**Tại sao dùng tham số?** Chúng tách dữ liệu khỏi cú pháp, hạn chế injection và cho phép database nhận diện query shape. Không dựng Cypher bằng cách nối `customerId` do người dùng nhập trực tiếp vào dấu nháy.

### 15.3. Đọc node, relationship và property theo kiểu

Khi query thực sự cần đối tượng graph:

```java
String q = """
    MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
          -[rel:PLACED]->(o:Order)
    WHERE o.tenantId = $tenantId
    RETURN c, rel, o
    LIMIT 10
    """;

try (Session session = driver.session()) {
    session.executeRead(tx -> {
        tx.run(q, Map.of(
            "tenantId", tenantId, "customerId", customerId
        )).list(record -> {
            var customer = record.get("c").asNode();
            var relationship = record.get("rel").asRelationship();
            var order = record.get("o").asNode();

            String id = customer.get("id").asString();
            String type = relationship.type();
            String orderId = order.get("id").asString();
            return id + " -" + type + "-> " + orderId;
        }).forEach(System.out::println);
        return null;
    });
}
```

Các kiểu `Node`/`Relationship`/`Path` trong driver là **giá trị đọc từ query**, không phải entity đang được ORM theo dõi để tự lưu khi Java sửa object. Muốn cập nhật, gửi một Cypher mutation trong transaction. Không dùng `elementId()` như foreign business ID bền trong các service khác.

## 16. Java Neo4j Driver: ghi quan hệ trong transaction

Nếu Customer và Order đã tồn tại và business rule cho phép nối chúng:

```java
import java.util.Map;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

String createRelation = """
    MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
    MATCH (o:Order {tenantId: $tenantId, id: $orderId})
    MERGE (c)-[placed:PLACED]->(o)
    RETURN type(placed) AS relationType
    """;

try (Session session = driver.session(
        SessionConfig.forDatabase("neo4j"))) {

    String relationType = session.executeWrite(tx -> {
        var result = tx.run(createRelation, Map.of(
            "tenantId", tenantId,
            "customerId", customerId,
            "orderId", orderId
        ));
        return result.single()
            .get("relationType")
            .asString();
    });
}
```

`single()` yêu cầu query trả **đúng một record**; nếu endpoint không tồn tại, `MATCH` không trả record và code phải map lỗi thành kết quả domain thích hợp. Constraint đảm bảo định danh của Customer/Order là unique trước khi coi hai MATCH là đủ chặt.

### 16.1. Managed transaction có thể retry callback

Một số lỗi transient có thể khiến driver chạy lại callback `executeWrite` theo chính sách retry. Vì vậy:

- Truyền ID ổn định, không tạo random business ID mới **bên trong callback** khi retry có thể lặp.
- Không gửi email, gọi payment hoặc publish message từ trong callback nếu những side effects đó không idempotent.
- Dùng uniqueness constraints, kiểm soát endpoint và event/operation ID nếu API cần retry.
- Dù một transaction Neo4j commit thành công, response có thể mất sau commit; **unknown outcome** vẫn phải xử lý ở tầng ứng dụng.

### 16.2. Graph transaction không mở rộng sang các hệ NoSQL khác

Neo4j transaction có thể tạo node và relationship trong **cùng Neo4j database** với atomicity theo tính năng hỗ trợ. Nó không đồng thời commit MongoDB order, Redis cache, Cassandra event và email gateway. Nếu cần đồng bộ nhiều kho, chọn **source of truth**, outbox/event transport, consumer idempotency và reconciliation theo nghiệp vụ.

### 16.3. Bảo vệ cardinality và version

Ví dụ `MERGE (c)-[:PLACED]->(o)` không tự chứng minh “Order o chỉ thuộc c”. Nếu một Customer khác đã có cạnh `PLACED` tới cùng Order, query vẫn có thể tạo thêm cạnh. Trước khi tạo, cần kiểm tra owner hiện tại hoặc mô hình hóa owner ID trên Order với unique/conditional update trong một transaction nhất quán, kiểm thử cạnh tranh và áp dụng locking/constraints phù hợp khi cần.

## 17. Xóa node, quan hệ và nhãn: phân biệt rõ mức ảnh hưởng

### 17.1. Xóa relationship riêng

```cypher
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
      -[r:REFERRED_BY]->
      (ref:Customer {tenantId: $tenantId, id: $referrerId})
DELETE r;
```

Lệnh chỉ xóa các relationship được match, **không xóa node c hoặc ref**. Cần chắc chắn hướng và cardinality; nếu có nhiều cạnh cùng type giữa hai endpoints, lệnh có thể xóa nhiều hơn dự kiến.

### 17.2. DELETE node còn cạnh sẽ không thành công theo quy tắc thông thường

```cypher
MATCH (o:Order {tenantId: $tenantId, id: $orderId})
DELETE o;
```

Nếu node o vẫn có relationship, xóa trực tiếp node không tự cascade tất cả edges và thường thất bại. Đây là cơ chế bảo vệ một dạng xóa nhầm, không thay cho authorization.

### 17.3. DETACH DELETE nguy hiểm nếu không định nghĩa phạm vi

```cypher
MATCH (o:Order {tenantId: $tenantId, id: $orderId})
DETACH DELETE o;
```

`DETACH DELETE` xóa node **và tất cả relationship nối vào node**. Nó không tự xóa các node khác ở phía bên kia, nhưng mất toàn bộ edges tới Order, có thể ảnh hưởng lịch sử, audit hoặc projection. Với nghiệp vụ cần giữ lịch sử, dùng trạng thái `CANCELLED`/`deletedAt` (soft delete) và chính sách retention thay vì hard delete ngay.

### 17.4. REMOVE label không xóa node

```cypher
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
REMOVE c:VIP
RETURN labels(c) AS labels;
```

Đây chỉ thay đổi label. Nếu `:VIP` được dùng cho query/index/role nghiệp vụ, thay đổi có tác động logic đáng kể dù không xóa node.

## 18. Truy vấn hiệu quả: từ điểm bắt đầu tới fan-out

Đồ thị dễ dẫn tới các truy vấn “ngắn nhưng đắt”:

```cypher
MATCH (a)-[r]->(b)
RETURN a, r, b;
```

Mẫu trên có thể duyệt rất nhiều relationship và trả payload lớn; không dùng cho API production không có scope. Nên chọn điểm bắt đầu theo business key:

```cypher
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
      -[:PLACED]->(o:Order)
WHERE o.tenantId = $tenantId
RETURN o.id AS orderId
ORDER BY o.createdAt DESC, o.id DESC
LIMIT 20;
```

### 18.1. Dùng EXPLAIN và PROFILE đúng mục đích

```cypher
EXPLAIN
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
      -[:PLACED]->(o:Order)
RETURN o.id
LIMIT 20;
```

`EXPLAIN` mô tả kế hoạch dự kiến mà không thực hiện query theo semantics giải thích kế hoạch. `PROFILE` thực thi để cung cấp thống kê runtime, nên thận trọng với query nặng hoặc mutation trong môi trường thật.

Quan sát các operator/chi phí tùy version:

- `NodeIndexSeek`, `NodeByLabelScan`/các dạng scan tương ứng: Neo4j bắt đầu tìm node ở đâu?
- `Expand`/`Expand(All)` và operator liên quan: có mở rộng qua rất nhiều relationships không?
- `Filter`: điều kiện được áp sớm hay sau khi sinh tập trung gian lớn?
- Cardinality ước tính và thực tế, số database hits, memory, sort.
- Page cache, p95/p99 ở Java và response size.

Tên operator và cấu trúc plan có thể thay đổi theo version/runtime. Không đánh giá query chỉ bằng việc có dùng index hay không; một starting node có hàng triệu neighbors vẫn có thể tạo fan-out lớn.

### 18.2. Hạn chế dữ liệu trả về

`RETURN c` trả node với nhiều properties; dễ làm lộ thông tin riêng tư hoặc kéo payload lớn. API thường nên trả projection scalar/DTO:

```cypher
RETURN c.id AS customerId, c.name AS name;
```

Đừng `collect` tất cả relationships của supernode trong một list lớn chỉ để xử lý phân trang ở Java. Nên phân trang với thứ tự ổn định và mô hình truy cập phù hợp.

## 19. Tính đúng đắn, quyền truy cập và giao dịch

### 19.1. Quan hệ có thể nối nhầm tenant nếu không kiểm tra hai đầu

Giả sử một query nguy hiểm:

```cypher
MATCH (c:Customer {id: $customerId})
MATCH (o:Order {id: $orderId})
MERGE (c)-[:PLACED]->(o);
```

Nếu IDs chỉ unique **trong tenant**, có thể match sai khách hàng/đơn hàng. Nếu match nhiều nodes, còn có thể tạo nhiều cặp liên kết.

Mẫu an toàn hơn yêu cầu scope rõ:

```cypher
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
MATCH (o:Order {tenantId: $tenantId, id: $orderId})
MERGE (c)-[:PLACED]->(o);
```

`tenantId` phải lấy từ identity đã xác thực và được kiểm tra quyền tại tầng ứng dụng/database. Điều kiện tenant trên query là **một lớp bảo vệ**, không thay mọi security control. Với node/relationship liên tenant hợp lệ, phải có chính sách và authorization rõ, không mở rộng tự động.

### 19.2. Null, uniqueness và dữ liệu thiếu

Constraint duy nhất theo property không đồng nghĩa mọi node đều **bắt buộc có đầy đủ property**: quy tắc unique với missing/null khác quy tắc existence. Cần validation/constraint tương ứng theo version/edition nếu nghiệp vụ đòi tenantId/id luôn có mặt.

### 19.3. Atomicity trong graph không phải exactly-once API

Lệnh tạo node/relationship trong một transaction Neo4j có thể được commit một lần, nhưng HTTP client có thể timeout sau khi database đã commit rồi gửi lại POST. Nếu backend sinh order ID mới mỗi lần retry, vẫn có thể tạo hai Order. Dùng operation ID ổn định, unique business keys và đối soát outcome; không gọi `CREATE` tùy tiện khi request lặp.

### 19.4. Không trộn business invariants vào hướng cạnh một cách ngầm định

Ví dụ nếu một hệ dùng `(:Order)-[:PLACED_BY]->(:Customer)` nhưng hệ khác dùng `(:Customer)-[:PLACED]->(:Order)`, cả hai có thể mô tả cùng ý nghĩa, song query không thể tùy tiện thay type/hướng rồi kỳ vọng giống nhau. Cần có **graph schema contract** thống nhất giữa writers/readers, mapping Java và migrations.

## 20. Lỗi thường gặp và cách nhận diện

| Lỗi | Vì sao sai | Biện pháp |
| --- | --- | --- |
| Nhầm node label với relationship type | Label phân loại node, type biểu đạt cạnh | Đọc pattern và dùng `labels(n)`/`type(r)` |
| Nghĩ Neo4j lưu quan hệ vô hướng | Relationship luôn có start/end | Quy ước hướng và chọn match không chỉ hướng khi thích hợp |
| Dùng tên người làm khóa unique | Tên có thể trùng hoặc đổi | Business ID ổn định + constraint |
| Tin `elementId` là ID API bền | Là identity nội bộ, không phải business contract | Lưu `id`/`sku` độc lập |
| Chạy lại `CREATE` không có idempotency | Tạo node/edge trùng | Unique constraints, operation ID, đối soát |
| `MERGE` toàn pattern gồm cả field thay đổi | Không match node cũ khi field đổi | MERGE trên identity, SET metadata |
| `MERGE` với endpoints chưa match | Có thể tạo pattern không như ý | Match endpoints trước rồi xử lý relationship |
| Cho rằng MERGE luôn cấm cạnh trùng | Cần ràng buộc/concurrency strategy | Kiểm thử concurrent writes và cardinality |
| Dùng `SET n = map` như patch | Có thể xóa property khác | `SET n += map` với whitelist |
| Lưu Map lồng nhau thành property | Không phải kiểu property tùy ý | Flatten hoặc node liên kết |
| Nhầm `null` với value lưu độc lập | Property null thường đồng nghĩa bị xóa | Mô hình thêm trạng thái nếu cần |
| MATCH không hướng khi cần đúng hướng | Có thể trả links ngược nghĩa | Dùng `->` hoặc `<-` chính xác |
| Không lọc tenant ở endpoint | Có thể nối/đọc nhầm dữ liệu | Scope/authorization trên tất cả đầu liên quan |
| Duyệt path không giới hạn | Fan-out/chi phí bùng nổ | Điểm bắt đầu chọn lọc, hop bound, đo plan |
| Nghĩ LIMIT luôn giới hạn công việc nội bộ | Có thể mở rộng nhiều path trước limit | EXPLAIN/PROFILE, chỉnh query/model |
| OPTIONAL MATCH bị dùng như MATCH | Bỏ sót entity không có link | Kiểm tra null và điều kiện optional |
| DETACH DELETE theo filter rộng | Xóa cả node và edges liên quan | Filter theo unique ID, dry-run/approval |
| Sửa object Node của Java driver rồi mong DB lưu | Driver value không phải ORM entity managed | Gửi Cypher mutation tường minh |
| Gọi external API trong executeWrite callback | Callback có thể retry | Outbox/idempotency, tách side effect |
| Không kiểm tra replica/routing/failover | Đọc/ghi có thể lỗi hoặc outcome chưa rõ | Cấu hình driver và chính sách đối soát |

## 21. Kiểm thử mô hình graph và Java access

| Kịch bản | Thiết lập/thao tác | Tiêu chí kỳ vọng |
| --- | --- | --- |
| Một node nhiều labels | `Customer:VIP` | Vẫn là một node, `labels(n)` phản ánh hai nhãn |
| Quan hệ có hướng | `Customer -[:PLACED]-> Order` | Match đúng chiều trả kết quả; chiều ngược với mẫu sai không khớp |
| Match không chỉ hướng | `(a)-[:PLACED]-(b)` | Trả link bất kể hướng lưu, không tạo cạnh mới |
| Relationship properties | `CONTAINS(quantity=2)` | Đọc `line.quantity` đúng, không nhầm Product stock |
| Nhiều edges cùng endpoints | Tạo hai `PLACED` cạnh trùng | Test cho thấy cardinality không tự unique |
| Constraint composite | Hai Customer cùng `tenantId,id` | Writer thứ hai bị từ chối/đối soát |
| MERGE identity | Gọi lại cùng `tenantId,id`, name đổi | Không tạo node thứ hai; metadata được cập nhật theo policy |
| CREATE sau timeout | Commit thành công, response mất | Retry cùng business ID không tạo duplicate |
| SET += và SET = | Entity có nhiều properties | Patch giữ field khác; replace có thể xóa field |
| Property null | `SET c.phone=null` | Property bị gỡ, kiểm tra `IS NULL` |
| OPTIONAL MATCH | Customer chưa có referrer | Vẫn trả customer, referrer null |
| Multi-hop MATCH | Customer → Order → Product | Trả đúng đường/hướng và số lượng |
| Variable-length path | Graph có chu trình/hub lớn | Có hop bound, không vô hạn, theo dõi fan-out |
| Delete relationship | Xóa một `r` | Node ở hai phía vẫn tồn tại |
| DETACH DELETE | Xóa Order có cạnh | Order và edges mất, Product/Customer còn |
| Tenant boundary | Customer A và Order B khác tenant | Không nối/đọc trái phép |
| Java session lifecycle | Đọc query bằng executeRead | Session đóng sau scope, driver tái sử dụng |
| Driver transient retry | Callback executeWrite được chạy lại | Không tạo external side effect lặp |
| Concurrent relationship creation | Hai worker cùng tạo edge | Không phá cardinality theo business rule |
| Query performance | Starting node thường và supernode | Đo DB hits/fan-out, p95/p99 và memory |

Test nên dùng Neo4j test instance có phiên bản phù hợp, constraint được triển khai, dataset có cả graph nhỏ và node bậc cao. Không chỉ mock kết quả Java Driver rồi kết luận graph model đã chính xác; các trường hợp unique, concurrent MERGE và query plan cần kiểm chứng trên database thật.

## 22. Bài tập thực hành

**Bối cảnh:** Xây dựng hệ bán hàng Java với Neo4j để truy vấn khách hàng–đơn hàng–sản phẩm. MongoDB giữ document đơn hàng gốc, Redis làm cache, Cassandra lưu event; Neo4j phục vụ các truy vấn liên hệ. Phải chỉ rõ hệ nào là **source of truth** và cách đồng bộ projection.

### Bài tập A — Vẽ property graph

Mô hình hóa:

```text
Customer(cust-42, tenant-a, Lan)
Order(ord-104, tenant-a, PAID)
Product(SKU-7, tenant-a, Bàn phím)
Product(SKU-8, tenant-a, Chuột)
OrderLine(line-1, qty=2, unitPriceMinor=1999)
OrderLine(line-2, qty=1, unitPriceMinor=799)
```

Yêu cầu:

1. Vẽ node, labels, hướng các relationships và properties.
2. So sánh mô hình `CONTAINS` có property với mô hình dùng node `OrderLine`.
3. Chọn khóa unique theo tenant cho từng loại node.
4. Giải thích vì sao `quantity` không nên đặt lên Product toàn cục.
5. Xác định khi nào `VIP` là label, khi nào `membershipTier` là property.

### Bài tập B — Viết Cypher đọc và ghi

1. Tạo các nodes bằng `CREATE` cho dữ liệu test.
2. Tạo constraints cần thiết và viết `MERGE` trên business identity.
3. Tạo cạnh `PLACED` theo đúng chiều và cạnh `CONTAINS` có quantity.
4. Từ Customer truy vấn tất cả Orders; từ Product truy vấn ngược các Orders.
5. Thêm `OPTIONAL MATCH` để trả Customer chưa có referrer.
6. Viết `MATCH path = ...` và lấy `length(path)`, `nodes(path)`, `relationships(path)`.
7. Chỉ cập nhật `line.quantity`, chứng minh không làm thay `p.name`.
8. So sánh hậu quả của `SET c += map` và `SET c = map`.

### Bài tập C — Java Driver và tenant isolation

Viết repository Java:

```text
findOrdersOfCustomer(tenantId, customerId, limit)
listProductsInOrder(tenantId, orderId, limit)
linkCustomerToOrder(tenantId, customerId, orderId)
changeCustomerDisplayName(tenantId, customerId, newName)
```

Dùng tham số Cypher, `SessionConfig.forDatabase`, `executeRead`/`executeWrite`, DTO và constraints. Kiểm thử tenant A không thể đọc hoặc nối Order tenant B, ngay cả khi ID giống nhau ở hai tenant.

### Bài tập D — Xử lý node/edge trùng và retry

Tạo 2 requests đồng thời nối cùng Customer và Order. Khi request thứ nhất đã commit nhưng Java timeout, request thứ hai retry:

- Nêu điều kiện nào giúp không tạo node mới trùng.
- Nêu vì sao unique node ID chưa chứng minh không có hai `PLACED` relationships.
- Thiết kế operation ID, state/constraint hoặc logic transaction để bảo vệ cardinality.
- Không gọi email/payment trong callback có thể retry.
- Mô tả đường đối soát nếu không biết transaction đầu có commit hay chưa.

### Bài tập E — Đo đường truy vấn

Tạo một Product có hàng trăm nghìn Order nối tới, và một Product khác chỉ vài Orders. So sánh query từ Product với query bắt đầu từ Order/Customer có filter chọn lọc. Dùng `EXPLAIN`/`PROFILE` để quan sát starting seek, expansion, cardinality, DB hits và p95/p99 của Java. Trả lời vì sao `LIMIT 20` không mặc định giải quyết fan-out.

**Tiêu chí chấm:** Bài làm phải phân biệt **node/relationship/label/type/property**, biểu diễn đúng **hướng và cardinality**, có định danh/tenant constraints, Cypher chạy theo query shape cụ thể và Java code không lẫn business effect với callback retry.

## 23. Checklist trước khi đưa mô hình Neo4j vào production

- [ ] Mỗi loại thực thể có node label rõ, định danh nghiệp vụ ổn định và quy tắc tenant.
- [ ] Relationship có hướng **được định nghĩa bằng ngôn ngữ nghiệp vụ**, không chỉ để trang trí sơ đồ.
- [ ] Relationship type mô tả một ý nghĩa cụ thể; node có thể có nhiều labels, mỗi edge có một type.
- [ ] Property thuộc đúng node hoặc relationship; không lưu object/map lồng tùy ý như property đơn lẻ.
- [ ] Phân biệt property thiếu/null, type dữ liệu, migration và optional values.
- [ ] Đã xác định cardinality: bao nhiêu Customer cho một Order, bao nhiêu line cho một SKU, có cho phép multi-edge không.
- [ ] Có unique constraints/index cho business ID; không dùng `elementId` làm khóa API dài hạn.
- [ ] `CREATE` chỉ dùng cho ý định tạo mới; `MERGE` chỉ dựa trên identity, với ràng buộc phù hợp.
- [ ] Khi nối relationship, match và xác minh endpoints trước; không MERGE toàn pattern thiếu kiểm soát.
- [ ] Patch property với whitelist; không dùng `SET n = map` khi chỉ định sửa một trường.
- [ ] Mọi query/mutation có tenant scope và authorization theo các endpoint liên quan.
- [ ] Câu query định nghĩa rõ hướng cạnh; mẫu không chỉ hướng chỉ dùng khi business cho phép.
- [ ] Traversal có điểm bắt đầu chọn lọc, loại cạnh/độ sâu giới hạn và đo fan-out.
- [ ] Query trả projection tối thiểu, sort/limit có chủ đích và không làm lộ PII.
- [ ] `OPTIONAL MATCH`/`DISTINCT`/đếm path được đánh giá theo cardinality thật.
- [ ] Java Driver dùng tham số, connection pool và vòng đời `Driver`/`Session` đúng.
- [ ] Callback `executeWrite` không chứa external side effect không idempotent; có xử lý retry/timeout.
- [ ] Khi xóa, phân biệt `DELETE r`, `DELETE n`, `DETACH DELETE n` và `REMOVE n:Label`.
- [ ] Graph transaction được hiểu đúng phạm vi; multi-store cần outbox/reconciliation.
- [ ] Có test hướng sai, thiếu cạnh, multi-edge, unique constraint, race, tenant boundary và supernode.
- [ ] Query plan `EXPLAIN`/`PROFILE` và p95/p99/DB hits được đo trước khi mở rộng workload.

**Tiêu chí hoàn thành:** Người học có thể nhìn vào một biểu thức Cypher như `(c:Customer)-[r:PLACED]->(o:Order)` và giải thích chính xác **c/o là node, Customer/Order là labels, r là relationship biến, PLACED là type, mũi tên là hướng lưu trữ**; đồng thời biết nơi đặt properties, cách dùng business ID và constraints, cách match/ghi từ Java và những giới hạn khi traversal, retry hoặc nối nhiều tenant. Đó là nền tảng cần thiết để thiết kế truy vấn và bảo toàn tính đúng đắn của một graph Neo4j trong hệ Java NoSQL.

