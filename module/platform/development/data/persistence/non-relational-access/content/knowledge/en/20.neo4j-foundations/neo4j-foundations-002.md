# Định danh nghiệp vụ và ràng buộc duy nhất

Một ứng dụng Java lưu hai khách hàng có mã `C-102` và `C-103` vào Neo4j. Sau một lần đồng bộ bị timeout, consumer nhận lại sự kiện tạo khách hàng `C-102`. Nếu nó thực hiện `CREATE (c:Customer {...})` lần nữa mà không kiểm tra định danh, đồ thị sẽ có **hai node cùng đại diện cho một khách hàng**. Khi một đơn hàng liên kết với node thứ nhất nhưng màn hình hỗ trợ đọc node thứ hai, hệ thống có thể báo sai số đơn, đếm trùng hoặc tạo các đường đi không nhất quán.

Giải pháp không phải dùng ID nội bộ của Neo4j như mã khách hàng, cũng không phải chỉ kiểm tra `MATCH` rồi mới `CREATE` ở Java. Cần một **định danh nghiệp vụ ổn định**, một **ràng buộc duy nhất ở database**, giao thức **MERGE/transaction**, và chính sách xử lý **retry, xóa mềm, đổi định danh, dữ liệu nhiều tenant**.

Bài thuộc chương **Neo4j căn bản** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Trong module này, ứng dụng Java tìm hiểu cách truy cập document, key–value, wide-column và graph bằng MongoDB, Redis, Cassandra, Neo4j, đồng thời đánh giá truy vấn, chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi. Nội dung tập trung vào định danh của **node và relationship trong Neo4j**, nhưng cũng đặt chúng trong luồng đồng bộ dữ liệu từ những hệ khác: business ID phải có cùng ý nghĩa khi sự kiện được phát lại và khi các read model phục hồi.

Sau bài học, người học có thể:

- Phân biệt **business key**, **surrogate/application ID**, **ID nội bộ Neo4j** và **idempotency key**.
- Thiết kế định danh ổn định cho node `Customer`, `Order`, `Product` và các relationship với dữ liệu đa tenant.
- Khai báo, xem và kiểm tra **unique constraints** đơn thuộc tính hoặc nhiều thuộc tính bằng Cypher; hiểu giới hạn đối với thuộc tính thiếu/null.
- Dùng `MERGE` đúng phạm vi, tránh tạo node/relationship trùng khi retry hoặc khi có nhiều writer.
- Viết Java Neo4j Driver sử dụng truy vấn tham số, transaction function, kiểm tra outcome và quản lý vòng đời session/driver.
- Lập quy trình phát hiện dữ liệu trùng, backfill, áp constraint, xóa mềm, thay đổi khóa và kiểm thử đồng thời/failover.

## 1. Cùng một node có thể có nhiều loại định danh

Neo4j là property graph: node có label và properties, relationship có type, properties và hai đầu mút. Một node cần được truy cập từ các API, event, cache hoặc hệ thống khác nên có định danh **gắn với ý nghĩa nghiệp vụ**, không chỉ vị trí lưu trữ.

| Loại định danh | Ví dụ | Dùng để làm gì | Không nên sử dụng thế nào |
| --- | --- | --- | --- |
| **Business ID** | `customerId="C-102"` | Cùng khách hàng trong mọi lần đồng bộ/tra cứu | Không chọn một thuộc tính dễ đổi như tên hiển thị |
| **Application-generated ID** | UUID hoặc ULID bất biến | Khóa ổn định khi không có ID bên ngoài đáng tin | Không tạo mới UUID trong mỗi lần retry cùng event |
| **Composite/scoped business key** | `(tenantId="T-1", customerId="C-102")` | Định danh duy nhất trong phạm vi tenant | Không quên tenant khi đối chiếu quan hệ |
| **Neo4j internal identifier** | `id(n)` / `elementId(n)` | Định danh phần tử theo semantics của Neo4j, hữu ích trong phạm vi thích hợp | Không coi là định danh nghiệp vụ bền vững qua di chuyển, xóa/tạo lại hoặc xuất nhập dữ liệu |
| **Operation/event ID** | `eventId="evt-9001"` | Khử trùng lặp **một ý định cập nhật** | Không coi event ID là customer ID hoặc order ID |
| **Natural key có thể đổi** | Email, số điện thoại, slug | Tìm kiếm và đôi khi ràng buộc riêng theo chính sách | Không mặc nhiên dùng làm khóa vĩnh viễn của node |

### ID nội bộ không phải khóa nghiệp vụ

Ví dụ:

```cypher
MATCH (c:Customer {tenantId: 'T-1', customerId: 'C-102'})
RETURN
  c.customerId AS businessId,
  id(c) AS legacyInternalId,
  elementId(c) AS neo4jElementId;
```

`id()` là hàm ID nội bộ cũ và đã được khuyến nghị thay bằng `elementId()` trong các phiên bản Neo4j hiện đại. `elementId()` trả chuỗi định danh phần tử của Neo4j nhưng **không có hợp đồng là khóa nghiệp vụ vĩnh viễn**, đặc biệt khi dữ liệu bị xóa, tạo lại, import/export hoặc di chuyển. Neo4j không đảm bảo mapping ID nội bộ ↔ phần tử ổn định vượt những phạm vi mà tài liệu của phiên bản quy định.

**Không** gửi `id(c)`/`elementId(c)` tới hệ thống thanh toán, MongoDB, Kafka hoặc ứng dụng di động như ID chính thức của khách. Hãy trả `customerId` do nghiệp vụ quản lý, kèm tenant scope khi cần.

### Identity khác các thuộc tính mô tả

Khách `C-102` có thể thay `displayName`, đổi email hoặc chuyển hạng thành viên. Nếu mỗi lần thay tên lại tạo node mới, thì lịch sử mua hàng bị tách thành nhiều danh tính. Vì thế:

- `customerId` nên ổn định sau khi cấp.
- `displayName` là thuộc tính có thể thay đổi.
- Email là một thuộc tính có thể cần unique **theo chính sách**, nhưng không mặc nhiên là ID.
- `eventId` dùng để chống replay, không thay thế `customerId`.

## 2. Chọn business key trước khi viết Cypher

Một business key tốt nên đáp ứng:

1. **Ổn định:** không thay đổi khi đổi tên, cập nhật địa chỉ, sắp xếp danh mục.
2. **Xác định nguồn cấp:** do service có thẩm quyền tạo hoặc xác thực, không tin chuỗi do client tự khai.
3. **Rõ phạm vi:** duy nhất toàn hệ, theo tenant, theo cửa hàng hay trong một aggregate?
4. **Dùng lại được:** cùng thực thể và cùng retry luôn mang cùng khóa.
5. **Tương thích migration:** có cách map ID legacy sang ID mới, không phá quan hệ hiện hữu.
6. **Không lộ dữ liệu nhạy cảm:** không mặc nhiên dùng email, số định danh cá nhân hoặc access token làm node key.
7. **Phân biệt trùng khóa và trùng yêu cầu:** cùng key nhưng payload khác phải có đường báo xung đột.

### Ví dụ một mô hình bán hàng

| Entity | Khóa đề xuất | Vì sao |
| --- | --- | --- |
| `Customer` | `(tenantId, customerId)` | Customer ID có thể trùng giữa các tenant |
| `Order` | `(tenantId, orderId)` | Bản ghi đơn cần phân biệt theo tenant |
| `Product` | `(tenantId, sku)` hoặc `(catalogId, productId)` | SKU có thể dùng lại trong những danh mục khác nhau |
| `AppliedEvent` | `(tenantId, eventId)` | Consumer nhận lại cùng event chỉ áp dụng một lần trong phạm vi đã định |
| `Category` | `(tenantId, categoryId)` | Tên danh mục có thể đổi và có thể trùng |
| `HAS_ITEM` relationship | `(tenantId, orderItemId)` nếu một item/event có nhiều thông tin riêng | Cần ID riêng nếu có nhiều cạnh hợp lệ giữa cùng hai node |

Dấu ngoặc trong cột “khóa” biểu diễn tuple, không phải chuỗi bắt buộc phải tự nối. Trong Neo4j có thể đặt **composite uniqueness constraint** trực tiếp trên hai property. Nếu cần chuyển key xuyên hệ (MongoDB/Redis/Cassandra), hãy sử dụng một representation chuẩn hóa, không ghép chuỗi dễ va chạm như `tenantId + ":" + entityId` nếu các phần tử cho phép chứa dấu phân cách mà không có escape.

### Natural key: có vẻ tiện nhưng có thể đổi

Giả sử ban đầu một khách đăng ký bằng `minh@example.com`, sau đó đổi sang `minh.new@example.com`. Nếu dùng email làm khóa chính của node, mọi event từ hệ khác đang trỏ email cũ cần cập nhật và có thể tạo hai customer node. Thiết kế tốt hơn là cấp `customerId` ổn định và dùng `normalizedEmail` cho tra cứu hoặc unique **nếu nghiệp vụ thật sự yêu cầu**.

Với email/username/slug, phải định nghĩa quy tắc chuẩn hóa ở **một chỗ**: trim, Unicode normalization, quy tắc chữ hoa–thường, ký tự hợp lệ và thay đổi định danh. Không áp `toLower()` đơn giản cho mọi loại business key nếu hệ nguồn phân biệt chữ hoa/thường. Việc chuẩn hóa phải là một phần của hợp đồng API và migration, không tùy hứng ở từng consumer.

## 3. Unique constraint: bảo vệ khóa ở database, không chỉ ở Java

Neo4j có **property uniqueness constraint** để bảo đảm không có hai node cùng label với cùng giá trị khóa thuộc phạm vi constraint. Ví dụ Neo4j 5.x sử dụng cú pháp:

```cypher
CREATE CONSTRAINT customer_key IF NOT EXISTS
FOR (c:Customer)
REQUIRE (c.tenantId, c.customerId) IS UNIQUE;
```

Tương tự:

```cypher
CREATE CONSTRAINT order_key IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.orderId) IS UNIQUE;

CREATE CONSTRAINT product_key IF NOT EXISTS
FOR (p:Product)
REQUIRE (p.tenantId, p.sku) IS UNIQUE;

CREATE CONSTRAINT applied_event_key IF NOT EXISTS
FOR (e:AppliedEvent)
REQUIRE (e.tenantId, e.eventId) IS UNIQUE;
```

**Ý nghĩa:** trong cùng database Neo4j, nếu hai node mang label `Customer` đều có cặp `(tenantId, customerId) = ("T-1", "C-102")` thì việc tạo/ghi cặp trùng phải bị từ chối theo semantics constraint. Một customer `("T-2", "C-102")` vẫn hợp lệ vì cặp composite khác.

### Một số điều constraint không làm thay

- Không kiểm tra `tenantId` đã được caller ủy quyền hay chưa.
- Không tự tạo khách hàng khi một order tham chiếu customer chưa tồn tại.
- Không tạo **foreign-key constraint** giữa `Order` và `Customer`.
- Không cấm một `Order` có hai quan hệ `PLACED_BY` tới hai khách khác nhau nếu không có mô hình/kiểm tra tương ứng.
- Không đảm bảo uniqueness **xuyên các label khác nhau**, ví dụ `Customer` và `ArchivedCustomer` dùng cùng mã, trừ khi có thiết kế nhãn/constraint chung phù hợp.
- Không bảo vệ dữ liệu của **database hoặc cluster khác** nếu chỉ tạo constraint ở một database.
- Không tự giải quyết dữ liệu lỗi đang tồn tại trước lúc áp constraint.

### Ràng buộc đơn thuộc tính

Nếu `eventId` được cấp duy nhất **toàn bộ hệ thống**, có thể dùng:

```cypher
CREATE CONSTRAINT global_event_id IF NOT EXISTS
FOR (e:ExternalEvent)
REQUIRE e.eventId IS UNIQUE;
```

Nhưng với dữ liệu multi-tenant, `eventId="42"` có thể hợp lệ ở nhiều hệ nguồn. Cần tránh chọn global uniqueness chỉ để “dễ tạo constraint” nếu hợp đồng thật là duy nhất theo tenant/source.

### Constraint thường có index phục vụ tra cứu

Unique constraint của Neo4j được hỗ trợ bởi cấu trúc index tương ứng để kiểm tra uniqueness và tìm node theo property. Với truy vấn theo đúng business key, đây thường là điểm xuất phát tốt:

```cypher
MATCH (c:Customer {tenantId: $tenantId, customerId: $customerId})
RETURN c.displayName AS displayName;
```

Không tự tạo thêm một index trùng hệt chỉ vì đã có unique constraint. Dù constraint/index tồn tại, truy vấn có thể chậm do filter khác, traversals rộng, bản ghi nóng hoặc server load; phải đo bằng `EXPLAIN` và `PROFILE`.

## 4. Null, thiếu thuộc tính và node key constraint

Một hiểu nhầm nguy hiểm là: “đặt `IS UNIQUE` thì mọi node thuộc label bắt buộc có khóa”. **Không đúng.** Ràng buộc uniqueness dựa trên property values không tự áp yêu cầu tồn tại cho tất cả node. Với composite uniqueness, các node thiếu một hoặc nhiều property của bộ khóa có thể không bị constraint loại bỏ theo ngữ nghĩa Neo4j.

Ví dụ có thể vẫn tồn tại những node như:

```cypher
CREATE (:Customer {displayName: 'Guest A'});
CREATE (:Customer {tenantId: 'T-1', displayName: 'Guest B'});
```

Nếu ứng dụng giả định mọi `Customer` đều có `customerId`, các node thiếu khóa này tạo ra dữ liệu không định danh được, dù unique constraint trên `(tenantId, customerId)` đã được khai báo.

### Cách xử lý tồn tại thuộc tính

Tùy edition và phiên bản Neo4j, có thể dùng **property existence constraint** hoặc **node key constraint** (kết hợp bắt buộc tồn tại và duy nhất). Chẳng hạn với edition/phiên bản hỗ trợ node key:

```cypher
CREATE CONSTRAINT customer_node_key IF NOT EXISTS
FOR (c:Customer)
REQUIRE (c.tenantId, c.customerId) IS NODE KEY;
```

**Không khai báo cả `customer_key` và `customer_node_key` như hai yêu cầu mặc định trong cùng migration**; chọn constraint phù hợp với phiên bản, edition và trạng thái dữ liệu. Node key/property existence có những giới hạn cấp phép/hỗ trợ tùy phiên bản hoặc nhà cung cấp; cần xác nhận trước khi dùng. Nếu deployment không có tính năng cần thiết, ứng dụng phải validate bắt buộc ở biên ghi và chạy kiểm tra integrity định kỳ, nhưng validation ứng dụng không hoàn toàn tương đương ràng buộc bắt buộc tại server.

### Null trong MERGE

Neo4j không lưu property với giá trị `null` như một property bình thường; thao tác đặt property thành null có thể làm property biến mất. `MERGE` với một khóa có giá trị null thường không thể tạo một node pattern hợp lệ:

```cypher
// Sai: customerId null sẽ dẫn đến lỗi cho MERGE property.
MERGE (c:Customer {tenantId: 'T-1', customerId: null})
RETURN c;
```

Vì vậy:

- Validate `tenantId`/`customerId` không rỗng/null trước khi gọi driver.
- Quy định xử lý guest/anonymous bằng mô hình riêng nếu không có customer ID, không tạo `Customer` mồ côi.
- Không cho phép update xóa key business bằng `SET c.customerId = null` nếu còn dùng nó để liên kết.
- Test sự khác nhau giữa ID thiếu, chuỗi rỗng, khoảng trắng, biến thể chữ hoa/thường và giá trị có Unicode.

### Truy vấn kiểm tra dữ liệu thiếu key

```cypher
MATCH (c:Customer)
WHERE c.tenantId IS NULL OR c.customerId IS NULL
RETURN count(c) AS missingKeyNodes;
```

Trong Cypher, kiểm tra `IS NULL` có thể phát hiện property thiếu. Đừng tự động xóa các node này trong một migration chưa biết chúng đang mang relationship nào và có thể là dữ liệu legacy cần giữ.

## 5. MERGE đúng cách: xác định node bằng khóa bất biến

`MERGE` tìm pattern khớp nếu có, và tạo nếu chưa có theo semantics Cypher trong transaction. Đó là công cụ hữu ích để triển khai idempotent **ở mức graph pattern**, nhưng không nên hiểu nó như câu lệnh “upsert mọi dữ liệu bất kỳ mà không cần constraint”.

Một query tạo hoặc lấy customer:

```cypher
MERGE (c:Customer {
  tenantId: $tenantId,
  customerId: $customerId
})
ON CREATE SET
  c.displayName = $displayName,
  c.createdAt = datetime(),
  c.version = 1
RETURN
  c.tenantId AS tenantId,
  c.customerId AS customerId,
  c.displayName AS displayName,
  c.version AS version;
```

Với unique constraint `customer_key`:

- Nếu chưa có customer, lệnh có thể tạo node đúng cặp khóa.
- Nếu đã có, lệnh match node đó và trả lại.
- Nếu hai writer đồng thời cố tạo cùng khóa, **constraint là lớp bảo vệ không có hai node trùng được commit**; một writer có thể gặp lỗi cạnh tranh/constraint hoặc driver có thể phải retry theo semantics phù hợp.
- `ON CREATE SET` chỉ cập nhật thuộc tính khi node vừa được tạo. Nó tránh việc một event cũ replay làm ghi đè `displayName` hiện tại.
- `ON MATCH SET` nếu sử dụng phải có chính sách version/nguồn dữ liệu, không tự ghi đè tất cả field nhận được.

### Sai lầm: đưa thuộc tính có thể đổi vào mẫu MERGE

**Sai:**

```cypher
MERGE (c:Customer {
  tenantId: $tenantId,
  customerId: $customerId,
  displayName: $displayName
})
RETURN c;
```

Nếu customer `("T-1","C-102")` đã có tên `"Minh"` nhưng request mới đưa `"Minh Anh"`, toàn bộ map trong `MERGE` không match; lệnh có thể cố tạo một node mới cùng business key và bị unique constraint từ chối. Nếu không có constraint, nó có thể tạo **node trùng**. Vì vậy, chỉ đưa **các thuộc tính định danh ổn định** vào pattern của `MERGE`.

### Sai lầm: kiểm tra rồi CREATE ở hai request riêng

```text
Thread A: MATCH key -> không có node
Thread B: MATCH key -> không có node
Thread A: CREATE Customer(key)
Thread B: CREATE Customer(key)
```

Không có unique constraint, cả A và B có thể tạo node trùng. Một kiểm tra trong Java trước khi ghi **không là khóa phân tán**. Với constraint, ít nhất một thao tác trùng bị chặn; application phải xử lý kết quả cạnh tranh và kiểm tra payload thay vì báo cả hai thành công không cần bằng chứng.

### Cách xử lý thay đổi thuộc tính

Để cập nhật `displayName` cần một use case riêng:

```cypher
MATCH (c:Customer {tenantId: $tenantId, customerId: $customerId})
WHERE c.version = $expectedVersion
SET
  c.displayName = $newDisplayName,
  c.version = c.version + 1,
  c.updatedAt = datetime()
RETURN c.version AS newVersion;
```

Nếu không có record, có thể do không tìm thấy customer hoặc version không khớp; repository cần phân loại theo hợp đồng (đọc lại nếu cần) thay vì coi đó là database outage. Conditional update bảo vệ lost update ở mức phiên bản, trong khi unique constraint bảo vệ tính duy nhất của danh tính.

## 6. MERGE relationship: ràng buộc hai đầu mút trước

Giả sử một order thuộc đúng một customer, graph có cấu trúc:

```text
(:Customer {tenantId, customerId})
             ^
             | :PLACED_BY
             |
(:Order {tenantId, orderId})
             |
             +--[:CONTAINS {quantity, orderItemId}]--> (:Product {tenantId, sku})
```

Một pattern đúng cho quan hệ `PLACED_BY` là **match node theo khóa đã ràng buộc trước**, rồi mới MERGE relationship:

```cypher
MATCH (o:Order {tenantId: $tenantId, orderId: $orderId})
MATCH (c:Customer {tenantId: $tenantId, customerId: $customerId})
MERGE (o)-[:PLACED_BY]->(c)
RETURN o.orderId AS orderId, c.customerId AS customerId;
```

Nếu cả hai node tồn tại đúng một lần theo unique constraints, câu lệnh trên tránh tạo thêm một relationship giống hệt khi chạy lại trong điều kiện phù hợp. Nhưng cần hiểu giới hạn:

- Nếu một node không tồn tại, `MATCH` không có row; không có relationship nào được tạo. Đây có thể là **missing reference**, không phải “đã thành công”.
- Nếu một order đã trỏ tới customer khác, `MERGE (o)-[:PLACED_BY]->(c)` với customer mới **có thể tạo thêm relationship khác**. Không có ràng buộc đơn giản nào ở đây tự đảm bảo “mỗi Order chỉ có đúng một PLACED_BY”.
- Với nhiều event cạnh tranh, thiết kế giao thức cập nhật trạng thái, khóa hoặc canonical owner và transaction phù hợp.
- Phải lọc **cùng tenant ở cả hai đầu mút**, không chỉ xác thực tenant của Order rồi nối customer ở tenant khác.

### Không MERGE một pattern đồ thị lớn một cách tùy tiện

Ví dụ:

```cypher
MERGE (o:Order {tenantId: $tenantId, orderId: $orderId})
      -[:PLACED_BY]->
      (c:Customer {tenantId: $tenantId, customerId: $customerId});
```

Ở đây `MERGE` áp dụng cho **toàn pattern**. Nếu toàn pattern chưa tồn tại nhưng từng node đã có, semantics tạo/match có thể không giống dự định “MERGE từng node trước, rồi MERGE relationship”. Trong các trường hợp phối hợp constraint, việc tạo lại phần tử hay lỗi uniqueness có thể gây kết quả bất ngờ. Hãy tách:

```cypher
MERGE (o:Order {tenantId: $tenantId, orderId: $orderId})
MERGE (c:Customer {tenantId: $tenantId, customerId: $customerId})
MERGE (o)-[:PLACED_BY]->(c)
RETURN o, c;
```

Mẫu thứ hai vẫn cần định nghĩa **khi nào được phép tạo customer/order**. Trong một luồng liên kết đơn hiện hữu với khách hiện hữu, nên dùng `MATCH` cho cả hai thay vì tự tạo stub node không đầy đủ. Chọn `MERGE` node khi nghiệp vụ thật sự cho phép “create if absent”.

### Multiple labels và kiểm soát entity type

Một node có thể mang nhiều label. Constraint trên `:Customer` chỉ bảo vệ các node có label đó; chuyển node sang `:ArchivedCustomer` và xóa label `:Customer` có thể làm thay đổi phạm vi ràng buộc. Nếu cần business identity ổn định dù đổi trạng thái, nên **giữ label định danh** và dùng property `status`/`deletedAt` thay vì xóa label chính chỉ để archive mà không có migration plan.

## 7. Danh tính của relationship: không phải cạnh nào cũng chỉ có hai đầu mút

Trong graph, có những relationship đại diện cho **một quan hệ duy nhất** giữa hai node; cũng có relationship đại diện cho **nhiều sự kiện độc lập** giữa cùng hai node.

| Loại relationship | Ví dụ | Cách nhìn identity |
| --- | --- | --- |
| `PLACED_BY` | Order do một customer đặt | Thường tối đa một quan hệ hợp lệ cho mỗi Order, cần ràng buộc nghiệp vụ |
| `BELONGS_TO` | Product thuộc category | Có thể nhiều category hợp lệ; dùng đúng composite scope |
| `CONTAINS` | Order có các dòng hàng | Có thể nhiều line cho cùng Product với option/price khác nhau; cần `orderItemId` |
| `PURCHASED` | Customer mua Product tại thời điểm cụ thể | Nhiều lần mua hợp lệ; không được MERGE chỉ theo hai đầu mút |
| `TRANSFERRED_TO` | Một giao dịch/transfer giữa hai tài khoản | Mỗi transfer cần `transferId`/`operationId` riêng |

Nếu dùng:

```cypher
MERGE (c)-[:PURCHASED]->(p)
```

thì mọi lần mua sau giữa cùng hai node có thể bị gộp thành **một relationship**, làm mất lịch sử. Nếu nghiệp vụ cần nhiều lần mua, dùng một `Purchase` node có `purchaseId` duy nhất rồi nối đến customer/product, hoặc relationship có business key riêng:

```cypher
MATCH (c:Customer {tenantId: $tenantId, customerId: $customerId})
MATCH (p:Product {tenantId: $tenantId, sku: $sku})
MERGE (c)-[r:PURCHASED {tenantId: $tenantId, purchaseId: $purchaseId}]->(p)
ON CREATE SET r.purchasedAt = datetime(), r.quantity = $quantity
RETURN r.purchaseId AS purchaseId;
```

**Giới hạn:** pattern này vẫn cần bảo vệ uniqueness **toàn bộ các relationship `PURCHASED`** mang cùng business key; chỉ `MERGE` theo hai đầu mút không tự kiểm tra trường hợp cùng `purchaseId` đã được gắn với một cặp node khác. Các phiên bản Neo4j hiện đại hỗ trợ **relationship property uniqueness constraints** trong những điều kiện/phiên bản phù hợp:

```cypher
// Chỉ dùng nếu version/edition đang triển khai hỗ trợ
// relationship property uniqueness theo cú pháp này.
CREATE CONSTRAINT purchased_event_key IF NOT EXISTS
FOR ()-[r:PURCHASED]-()
REQUIRE (r.tenantId, r.purchaseId) IS UNIQUE;
```

Phải kiểm tra phiên bản Neo4j và các giới hạn constraint. Unique relationship property **không trực tiếp đồng nghĩa** một constraint về số lượng cạnh theo từng node hoặc về cặp đầu mút bất kỳ. Nếu quan hệ đại diện cho một giao dịch có lifecycle, amount, audit và nhiều kết nối, mô hình một `:Purchase` node định danh riêng đôi khi dễ kiểm soát hơn việc dồn mọi dữ liệu vào cạnh.

## 8. Java Neo4j Driver: tạo Driver một lần, Session theo đơn vị công việc

Neo4j Java Driver cho phép kết nối bằng `GraphDatabase.driver(...)`, tạo session theo database và chạy transaction function. Tương tự các driver phân tán khác, nên quản lý vòng đời **Driver lâu dài**, không khởi tạo driver cho mỗi HTTP request. `Session` là đối tượng nhẹ theo đơn vị công việc và không nên được chia sẻ đồng thời giữa nhiều luồng.

Ví dụ bootstrap:

```java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;

public final class Neo4jBootstrap {
    public static Driver open(String uri, String user, String password) {
        if (uri == null || uri.isBlank()) {
            throw new IllegalArgumentException("NEO4J_URI is required");
        }
        if (user == null || user.isBlank() || password == null) {
            throw new IllegalArgumentException("Neo4j credentials are required");
        }

        Driver driver = GraphDatabase.driver(
            uri, AuthTokens.basic(user, password));
        try {
            driver.verifyConnectivity();
            return driver;
        } catch (RuntimeException ex) {
            driver.close();
            throw ex;
        }
    }
}
```

Trong Spring, có thể đăng ký `Driver` như bean với destroy lifecycle, dùng dependency injection, cấu hình TLS/URI scheme theo deployment. Không hardcode mật khẩu; không in URI chứa credential hoặc kết quả truy vấn nhạy cảm trong log. URI có thể dùng scheme `bolt://` hoặc `neo4j://` và các biến thể bảo mật; **chọn theo topology/routing và chính sách TLS thực tế**, không đoán rằng một scheme sẽ tự thay đổi consistency.

### Repository dùng tham số và unique business key

```java
import java.util.Map;
import java.util.Objects;

import org.neo4j.driver.Driver;
import org.neo4j.driver.Record;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

public final class Neo4jCustomerRepository {
    private final Driver driver;
    private final String database;

    public Neo4jCustomerRepository(Driver driver, String database) {
        this.driver = Objects.requireNonNull(driver);
        this.database = Objects.requireNonNull(database);
    }

    public CustomerView createOrLoad(
            String tenantId, String customerId, String displayName) {
        requireKey(tenantId, "tenantId");
        requireKey(customerId, "customerId");
        requireKey(displayName, "displayName");

        try (Session session = driver.session(
                SessionConfig.forDatabase(database))) {
            return session.executeWrite(tx -> {
                Record row = tx.run(
                    "MERGE (c:Customer {" +
                    " tenantId: $tenantId, customerId: $customerId }) " +
                    "ON CREATE SET c.displayName = $displayName, " +
                    " c.createdAt = datetime(), c.version = 1 " +
                    "RETURN c.tenantId AS tenantId, " +
                    " c.customerId AS customerId, " +
                    " c.displayName AS displayName, c.version AS version",
                    Map.of(
                        "tenantId", tenantId,
                        "customerId", customerId,
                        "displayName", displayName
                    )
                ).single();

                return new CustomerView(
                    row.get("tenantId").asString(),
                    row.get("customerId").asString(),
                    row.get("displayName").asString(),
                    row.get("version").asLong()
                );
            });
        }
    }

    private static void requireKey(String key, String field) {
        if (key == null || key.isBlank()) {
            throw new IllegalArgumentException(field + " is required");
        }
    }

    public record CustomerView(
        String tenantId, String customerId,
        String displayName, long version
    ) {}
}
```

**Điều kiện để code giữ identity đúng:** database đã có `customer_key` uniqueness constraint; service đã xác thực/ủy quyền tenant, key đã được chuẩn hóa; transaction được Neo4j server hỗ trợ; và caller xử lý lỗi driver/timeout theo hợp đồng. `Map.of` không chấp nhận giá trị null, nên validation phải diễn ra trước.

`executeWrite` có thể **retry transaction function** cho một số lỗi tạm thời theo driver configuration. Callback phải không có side effect ngoài Neo4j như gửi email, gọi payment gateway hoặc phát Kafka trực tiếp không-idempotent. Nếu commit đã thành công nhưng client không nhận response, vẫn cần logic tra cứu business key/operation ID để xác định kết quả, không chỉ gọi lại mọi side effect.

### Một API cập nhật có version

```java
import java.util.Map;
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;

public final class Neo4jCustomerNameUpdater {
    private final Driver driver;
    private final String database;

    public Neo4jCustomerNameUpdater(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    public boolean updateName(
            String tenantId, String customerId,
            long expectedVersion, String newName) {
        try (var session = driver.session(
                SessionConfig.forDatabase(database))) {
            return session.executeWrite(tx -> {
                var result = tx.run(
                    "MATCH (c:Customer {" +
                    " tenantId: $tenantId, customerId: $customerId }) " +
                    "WHERE c.version = $expectedVersion " +
                    "SET c.displayName = $newName, " +
                    " c.version = c.version + 1 " +
                    "RETURN c.version AS newVersion",
                    Map.of(
                        "tenantId", tenantId,
                        "customerId", customerId,
                        "expectedVersion", expectedVersion,
                        "newName", newName
                    )
                );
                return result.hasNext();
            });
        }
    }
}
```

Ví dụ minh họa kết quả `true` nếu có row đã match được cập nhật, `false` nếu không; **chưa** phân biệt missing customer với version conflict. Trong production phải validate tenant/key/name, kiểm tra quyền, trả outcome rõ ràng và xác định retry semantics. Một update conflict là kết quả nghiệp vụ hợp lệ, không phải lỗi driver.

## 9. Race conditions: MERGE, constraint và transaction không thay thế nhau

Hai request cùng tạo `Customer(T-1,C-102)`:

```text
Worker A                     Neo4j                     Worker B
   |                           |                           |
   |--- MERGE Customer key --->|<--- MERGE Customer key ----|
   |                           |                           |
   |          uniqueness constraint + transaction           |
   |                           |                           |
   |<-- commit/response -------|------ commit/error ------->|
```

Nếu có unique constraint và transaction đúng, database phải giữ invariant **không hai node cùng khóa được commit**. Nhưng client không được kỳ vọng mọi lịch cạnh tranh luôn trả cùng một reply “OK”:

- Một writer có thể tạo node, writer còn lại match node sau đó.
- Trong một số tình huống cạnh tranh hoặc retry/routing, writer còn lại có thể gặp transient/constraint error và cần đọc lại/đối soát theo business key.
- Không tự retry mọi `ClientException`; syntax error, credential sai, validation failure hay payload conflict không được chữa bằng retry.
- Nếu response bị mất sau commit, outcome có thể chưa rõ; đọc lại key với đường consistency phù hợp và so payload.

### Constraint bảo vệ uniqueness, không bảo vệ tính tương đương payload

Giả sử hai sự kiện:

```json
{"tenantId":"T-1","customerId":"C-102","displayName":"Minh","version":3}
{"tenantId":"T-1","customerId":"C-102","displayName":"Minh Anh","version":2}
```

Cùng customer ID nhưng khác phiên bản và thuộc tính. Unique constraint chỉ bảo vệ **một node đại diện cho customer**, không quyết định event version nào nên thắng. Nếu consumer thực hiện `ON MATCH SET c.displayName = $displayName` không điều kiện, version 2 đến muộn có thể ghi đè dữ liệu version 3.

Ứng dụng cần:

1. Nhận biết nguồn có thẩm quyền và semantic version.
2. Chỉ áp dụng cập nhật khi event mới hơn version đã ghi theo một protocol phù hợp.
3. Đảm bảo check-and-set trong cùng transaction/statement và xử lý concurrent writers.
4. Có idempotency key/eventId cho event replay.
5. Kiểm tra trạng thái từ nguồn khi hai event cùng version nhưng payload khác nhau.

### Tính nhất quán khi đọc sau ghi

Trong Neo4j clustering, session/transaction và bookmarks hỗ trợ **causal consistency** theo những điều kiện được driver/server quy định. Nếu một service ghi vào cluster và API khác đọc từ replica/read router, cần truyền hoặc duy trì bookmark/causal context phù hợp khi hợp đồng yêu cầu read-your-writes. **Business ID/uniqueness constraint không tự bảo đảm** mọi replica đều có dữ liệu mới ngay.

## 10. Idempotency: entity ID và event ID phải được lưu đúng phạm vi

Trong module Java NoSQL, Neo4j thường nhận dữ liệu dẫn xuất từ MongoDB source-of-truth hoặc từ message broker. Consumer có thể nhận cùng sự kiện hai lần. Có hai bài toán độc lập:

1. **Node identity:** cùng customer/order phải không tạo node trùng.
2. **Event effect:** cùng `OrderPaid(eventId)` không được đếm tiền, thêm purchase event hay phát side effect hai lần.

`MERGE (o:Order {tenantId, orderId})` giúp bài toán đầu khi có constraint. Nó không tự xử lý tất cả tác động phụ của **một event** lên nhiều node/relationship.

### Ghi marker AppliedEvent trong cùng transaction Neo4j

Một protocol cho consumer `OrderPaid`:

```text
Event: (tenantId, eventId, orderId, customerId, version, payloadHash)
              |
              v
Neo4j transaction
  1. CREATE AppliedEvent(tenantId, eventId, payloadHash)
     - unique constraint bảo vệ trùng
  2. MATCH/MERGE Order theo (tenantId, orderId)
  3. MATCH Customer theo (tenantId, customerId)
  4. Tạo/cập nhật relationships và version theo nghiệp vụ
  5. COMMIT

Nếu eventId đã tồn tại:
  - đọc marker theo (tenantId, eventId)
  - so payloadHash/nguồn/version
  - SAME -> ALREADY_APPLIED
  - DIFFERENT -> IDEMPOTENCY_CONFLICT
```

Một lệnh khởi tạo marker:

```cypher
CREATE (e:AppliedEvent {
  tenantId: $tenantId,
  eventId: $eventId,
  payloadHash: $payloadHash,
  aggregateId: $orderId,
  aggregateVersion: $version,
  appliedAt: datetime()
})
RETURN e.eventId AS eventId;
```

`CREATE` trong transaction với unique constraint giúp **phát hiện event trùng** bằng lỗi vi phạm constraint. Không ghi thêm side effect trong transaction nếu bước tạo marker bị từ chối; transaction phải rollback. Một lần retry cùng event có thể nhận lỗi uniqueness vì **lần đầu đã commit**: catch/đối soát phải phân biệt điều đó với lỗi dữ liệu khác.

Cũng có thể dùng `MERGE` marker rồi kiểm tra rõ nhánh “new/already applied”, nhưng **không** mặc định `MERGE` trả node là bằng chứng lần này vừa tạo. Muốn định nghĩa nhánh mới và cũ, cần transaction/protocol tường minh, chống race và đối chiếu payload.

### Những giới hạn phải nhớ

- Nếu event marker và graph mutation nằm trong **cùng Neo4j transaction**, chúng commit/rollback cùng nhau trong phạm vi database hỗ trợ.
- Nếu marker lưu ở Redis còn graph mutation ở Neo4j, không có transaction ACID chung; consumer chết giữa hai bước có thể để trạng thái từng phần.
- Nếu publisher có thể gửi một operation cũ sau khi entity bị xóa/tái tạo, cần version và chính sách lifecycle.
- Unique constraint trong Neo4j **không** làm giao dịch MongoDB/Redis/Cassandra cũng commit.
- Nếu làm projection từ MongoDB, application có thể cần rebuild toàn graph; business IDs và event IDs ổn định giúp replay an toàn.

## 11. Xóa mềm, đổi khóa, hợp nhất node và vòng đời danh tính

### Xóa mềm có nên giải phóng business key?

Giả sử `Customer(T-1,C-102)` được xóa mềm bằng `deletedAt=datetime()`. Node vẫn tồn tại và vẫn thuộc label `Customer`; unique constraint vẫn **giữ chỗ** cho cặp `(tenantId, customerId)`. Điều này thường tốt nếu customer ID **không được tái sử dụng** trong cùng tenant.

Nếu nghiệp vụ cho phép tái sử dụng username/slug, cần phân biệt:

- **Immutable entity ID:** mã `customerId` vẫn duy nhất mọi thời điểm, kể cả khi deleted.
- **Mutable alias:** `username` có thể được giải phóng theo chính sách sau khi xóa, nhưng không được làm node hiện hữu bị đồng nhất nhầm với người mới.

Không tạo một composite key `(tenantId, username, deletedAt)` rồi mặc định nó áp quy tắc “unique chỉ với record đang hoạt động”; vì property `deletedAt` thiếu/null và semantics uniqueness, pattern đó có thể không bảo vệ đúng tập active. Nếu cần ràng buộc active-alias, hãy thiết kế **node alias riêng** hoặc thuộc tính chuẩn hóa/constraint/protocol có thể kiểm chứng theo phiên bản Neo4j, rồi thử cạnh tranh.

### Đổi định danh nghiệp vụ

Nếu customer ID từ hệ nguồn cần chuyển từ `legacy-22` sang `C-102`:

1. Xác định ID nào là nguồn chuẩn sau migration, có cần duy trì alias hay không.
2. Không tạo lại một customer node mới rồi bỏ node cũ nếu chưa chuyển mọi relationship.
3. Dùng migration transaction phù hợp để cập nhật property key hoặc gắn mapping `LegacyId` → `Customer`.
4. Kiểm tra unique constraint và tác động của thay đổi lên event consumers/foreign references.
5. Hỗ trợ đọc cả ID cũ và mới trong cửa sổ chuyển tiếp có giới hạn, rồi chấm dứt theo kế hoạch.

**Cảnh báo:** thay `customerId` trực tiếp có thể khiến các event đến muộn dùng ID cũ lại tạo customer node khác. Nên có một tầng mapping canonical ID và protocol versioned event.

### Hợp nhất hai node trùng

Nếu dữ liệu legacy đã có hai node `Customer` cùng business key, việc xóa một node chỉ để tạo constraint có thể làm mất order relationships, properties hoặc audit trail. Quy trình repair cần:

- Chọn canonical node theo nguồn có thẩm quyền và kiểm tra tenant.
- So các thuộc tính, phiên bản, relationship và constraint; phát hiện conflict.
- Tái nối các relationship hợp lệ có bảo vệ idempotency; không gộp những purchase events khác nhau.
- Ghi lại mapping old node → canonical business ID để phục vụ đối soát.
- Xóa/ẩn node dư **sau khi** kiểm chứng toàn bộ mối quan hệ và có khả năng rollback/migration plan.

Không tự chạy một truy vấn `DETACH DELETE` trên tất cả duplicate nodes trong production mà chưa định nghĩa semantics.

## 12. Migration: từ dữ liệu trùng tới constraint đang hoạt động

Khai báo unique constraint lên label đang có dữ liệu **trùng đúng property key** sẽ thất bại. Cần đo và làm sạch dữ liệu trước, nhất là khi ứng dụng cũ từng dùng `CREATE` không điều kiện.

### Bước 1: kiểm tra node thiếu khóa

```cypher
MATCH (c:Customer)
WHERE c.tenantId IS NULL OR c.customerId IS NULL
RETURN count(c) AS missingKeys;
```

### Bước 2: tìm các business key trùng

```cypher
MATCH (c:Customer)
WHERE c.tenantId IS NOT NULL AND c.customerId IS NOT NULL
WITH
  c.tenantId AS tenantId,
  c.customerId AS customerId,
  collect(c) AS candidates
WHERE size(candidates) > 1
RETURN
  tenantId,
  customerId,
  size(candidates) AS duplicateCount
ORDER BY duplicateCount DESC
LIMIT 50;
```

Đây là query audit minh họa; `collect(c)` trên một tập cực lớn có thể tốn bộ nhớ. Với database lớn, làm việc trên phạm vi tenant/bucket giới hạn, công cụ migration hoặc batch audit phù hợp. Không chạy `PROFILE` trên migration write nếu chưa hiểu nó **thực thi** truy vấn.

### Bước 3: backfill theo nguồn chuẩn

- Xác định entity type, tenant, business key, version và source mapping.
- Chuẩn hóa ID một cách nhất quán, không biến hai ID hợp lệ khác nhau thành cùng chuỗi.
- Tạo mapping cho node thiếu key, sửa dữ liệu duplicate theo protocol.
- Kiểm thử quan hệ/aggregate trước và sau migration.
- Quản lý các event đang ghi trong lúc migration: có thể cần cửa sổ bảo trì hoặc cơ chế dual-read/write có kiểm soát.

### Bước 4: tạo constraint

```cypher
CREATE CONSTRAINT customer_key IF NOT EXISTS
FOR (c:Customer)
REQUIRE (c.tenantId, c.customerId) IS UNIQUE;
```

Việc tạo constraint cần quét/kiểm tra dữ liệu và xây index; có thể tốn tài nguyên, cần được triển khai qua migration/ops được phép với rollback plan. `IF NOT EXISTS` giúp tránh lỗi khi tên/constraint tương thích đã tồn tại theo quy tắc Neo4j, nhưng **không thay thế xác minh schema thực tế**. Nếu constraint khác đã dùng cùng tên hoặc cấu hình không đúng ý, migration phải báo và cần giải quyết xung đột, không chỉ tiếp tục.

### Bước 5: xác minh schema

```cypher
SHOW CONSTRAINTS
YIELD name, type, entityType, labelsOrTypes, properties
RETURN name, type, entityType, labelsOrTypes, properties
ORDER BY name;
```

Output và tên field có thể khác theo phiên bản Neo4j; hãy tham chiếu tài liệu phiên bản triển khai. Kiểm tra constraint **đúng label, đúng property và đúng loại**, không chỉ có dòng tên `customer_key`.

### Bước 6: rollout ứng dụng

Đổi writer từ `CREATE` tự do hoặc check-then-create sang `MERGE`/transaction theo business key và để database constraint chặn bản ghi trùng. Tất cả điểm ghi, batch import, consumer, script sửa dữ liệu và job khôi phục phải tuân cùng hợp đồng; một endpoint cũ còn tạo node không khóa có thể tái làm hỏng tính toàn vẹn.

## 13. Hiệu năng: uniqueness không loại bỏ chi phí graph traversal

Một `Customer` đã có business key/index tốt giúp truy vấn tìm **điểm bắt đầu** của traversal:

```cypher
MATCH (c:Customer {tenantId: $tenantId, customerId: $customerId})
MATCH (o:Order)-[:PLACED_BY]->(c)
RETURN o.orderId AS orderId, o.status AS status
ORDER BY o.createdAt DESC
LIMIT 20;
```

Unique constraint có thể giúp tìm đúng một customer, nhưng nếu customer có hàng triệu order relationships, traversal, sort và limit vẫn có thể tốn tài nguyên. Một index trên `Order.createdAt` không tự đảm bảo server tránh toàn bộ chi phí sắp xếp sau traversal. Cần đánh giá cardinality thực tế và cách truy vấn.

### EXPLAIN và PROFILE

```cypher
EXPLAIN
MATCH (c:Customer {tenantId: 'T-1', customerId: 'C-102'})
RETURN c.displayName;
```

`EXPLAIN` phân tích kế hoạch mà không thực thi truy vấn. `PROFILE` thực thi truy vấn và thu thống kê hoạt động; **không dùng PROFILE trên truy vấn ghi/sửa/xóa trong production** chỉ để xem plan mà không hiểu tác dụng phụ.

Các tín hiệu đáng kiểm tra:

| Tín hiệu | Ý nghĩa cần hỏi |
| --- | --- |
| Index seek/unique lookup | Query có tận dụng constraint/index theo đúng business key không? |
| Label scan | Có phải tìm quá nhiều node rồi mới filter không? |
| Estimated vs actual rows | Cardinality có sai lệch lớn và làm plan kém hiệu quả không? |
| Expand/traversal rows | Có nổ số kết quả khi đi qua quan hệ 1:N/N:N không? |
| Sort và memory | Có sort lượng lớn dữ liệu chỉ để trả top-N không? |
| DB hits/latency | Có đáp ứng P95/P99 dưới tải thực thay vì chỉ test một node không? |

### Khi nào bổ sung index?

Một query tra cứu khách bằng `normalizedEmail` có thể cần index riêng nếu workload thường xuyên dùng nó:

```cypher
CREATE INDEX customer_email_lookup IF NOT EXISTS
FOR (c:Customer)
ON (c.tenantId, c.normalizedEmail);
```

Chỉ index này **không** tự cấm hai khách cùng email. Nếu nghiệp vụ cần uniqueness theo email ở phạm vi tenant, phải chọn unique constraint riêng, đồng thời giải quyết tính mutable, missing/null và soft delete. Đừng vừa tạo một index tra cứu trùng hệt một unique constraint đang dùng mà chưa kiểm tra chi phí và mục đích.

## 14. Multi-tenancy, authorization và ranh giới xuyên hệ

Một unique constraint theo `(tenantId, customerId)` không phải cơ chế phân quyền. Caller `T-1` không được tự gửi `tenantId="T-2"` rồi truy vấn dữ liệu tenant khác chỉ vì cặp khóa hợp lệ.

### Truy vấn an toàn bắt đầu từ tenant được xác thực

```cypher
MATCH (c:Customer {
  tenantId: $authorizedTenant,
  customerId: $customerId
})
RETURN c.customerId, c.displayName;
```

Giá trị `authorizedTenant` phải do backend xác định qua authentication/authorization. Không nối Cypher từ chuỗi không tin cậy:

```java
// SAI: ghép input trực tiếp vào query text.
String cypher = "MATCH (c:Customer {customerId:'" +
    userSuppliedId + "'}) RETURN c";
```

Thay bằng tham số `$customerId` cùng `Map.of(...)` trong Java Neo4j Driver, và whitelist các label/relationship type nếu ứng dụng hỗ trợ loại truy vấn động. Business key có tenant scope cũng phải có trong **event consumers, REST APIs, cache keys, migration và reconciliation**.

### Không cho cạnh “bắc cầu” qua tenant ngoài ý muốn

Ví dụ `(:Order {tenantId:'T-1'})-[:PLACED_BY]->(:Customer {tenantId:'T-2'})` là quan hệ sai về nghiệp vụ, dù hai node đều hợp lệ theo unique constraints của riêng chúng. Khi tạo edge, match hai đầu theo cùng `authorizedTenant` và validate rule. Nếu một số quan hệ xuyên tenant là hợp pháp (ví dụ cộng tác giữa tổ chức), phải mô hình hóa quyền, loại quan hệ và phạm vi dữ liệu tường minh, không bỏ kiểm tra tenant tùy ý.

### Khi Neo4j chỉ là read model

Nếu hệ thống dùng MongoDB làm nguồn chuẩn cho Order và Redis làm cache, Neo4j có thể lưu quan hệ khách–đơn để phục vụ gợi ý. Dòng đồng bộ:

```text
MongoDB source transaction
  Order + Outbox(eventId, tenantId, orderId, customerId, version)
                |
                v
          Event publisher
                |
                v
Neo4j consumer transaction
  AppliedEvent unique marker
  MERGE Order/Customer theo business keys
  MERGE relationships đúng business semantics
                |
                v
          Read model phục vụ API
```

Một event có thể đến muộn, đảo thứ tự, phát lại hoặc mất ACK. Unique business keys giúp giảm node trùng; `eventId` và version xử lý lặp/ordering; transaction Neo4j bảo vệ marker và graph mutations trong cùng database. Nhưng không có **một transaction ACID chung** cho MongoDB, Redis, Cassandra và Neo4j. Đặt freshness SLA/lag watermark và đối soát khi graph chưa bắt kịp nguồn.

## 15. Kiểm thử uniqueness, concurrency và migration

Một bộ test đáng tin không chỉ kiểm tra `CREATE CONSTRAINT` chạy không lỗi. Nó phải tạo nhiều writer, dữ liệu thiếu key, replay event và quan sát state sau failover.

| Test | Thiết lập | Oracle |
| --- | --- | --- |
| Tạo customer mới | Có constraint, khóa `(T-1,C-102)` chưa tồn tại | Một node được tạo với đúng key |
| Retry cùng customer | Gọi `MERGE` nhiều lần với cùng key | Vẫn một node, không làm hỏng thuộc tính bất biến |
| Hai tenant cùng customer ID | `(T-1,C-102)` và `(T-2,C-102)` | Hai node hợp lệ, truy vấn tenant không lẫn |
| Hai writer đồng thời | Barrier cho hai transaction tạo cùng khóa | Không thể commit hai node trùng; lỗi cạnh tranh được phân loại |
| Thiếu tenant hoặc customer ID | `MERGE` với null/blank và node legacy thiếu property | Reject input; audit phát hiện node thiếu key |
| Cùng key khác payload | Event retry với hash khác | Báo idempotency/data conflict, không lặng lẽ ghi đè |
| Đổi displayName | Giữ customerId, cập nhật với expectedVersion | Không tạo node thứ hai; lost update được chặn |
| Event version đến đảo | Version 9 rồi version 8 | Không ghi lùi graph projection |
| Relationship replay | Tạo `PLACED_BY` hai lần | Không thêm cạnh trùng nếu logic kỳ vọng một cạnh |
| Hai đầu mút khác tenant | Order T-1, Customer T-2 | Query/authorization từ chối liên kết sai |
| Purchase lặp hợp lệ | Hai lần mua khác `purchaseId` cùng Customer/Product | Hai giao dịch vẫn phân biệt, không bị MERGE gộp |
| Same purchaseId khác endpoints | Hai writer nối purchase ID với hai cặp node | Unique relationship/event marker bắt trùng hoặc báo conflict |
| Soft delete | Customer deletedAt nhưng ID chưa giải phóng | Unique key vẫn được bảo vệ theo chính sách |
| Duplicates trước migration | Legacy có hai Customer cùng cặp khóa | Tạo constraint thất bại có kiểm soát; repair không làm mất relationships |
| Outbox replay | Cùng `eventId` phát hai lần | Marker + mutation chỉ cho một hiệu lực trong phạm vi cam kết |
| Commit response loss | Proxy chặn ACK sau transaction ghi | Outcome UNKNOWN; đối soát theo event ID/key |
| Cluster read routing | Ghi rồi đọc qua replica/sessions khác | Causal/bookmark/read-your-writes đáp ứng hợp đồng hoặc timeout rõ |
| Neo4j process restart/failover | Thử trên cluster cho phép | Kiểm chứng dữ liệu đã commit và hành vi retry theo topology |

### Ví dụ một bài test race có barrier

```text
Seed: không có Customer(T-1, C-102)
Constraint: customer_key đã tồn tại

Worker A                  Worker B
  prepare key                prepare key
  wait barrier               wait barrier
  MERGE Customer             MERGE Customer
  commit                    commit / transient-conflict

Sau khi cả hai hoàn tất:
  MATCH (c:Customer {tenantId:'T-1',customerId:'C-102'})
  RETURN count(c) AS found

Assert: found = 1
Assert: không có node thiếu key, không có cross-tenant edge
Assert: lỗi writer thứ hai (nếu có) được xử lý theo rule retry/đối soát
```

Dùng test Neo4j thật hoặc Testcontainers theo edition/version được dùng. Mock repository có thể kiểm tra luồng xử lý Java nhưng không chứng minh uniqueness khi hai transaction cạnh tranh. Với cluster/failover, một container đơn node không chứng minh routing và causal consistency.

### Phân loại kết quả kiểm thử

- **PASS:** sau khi cả hai writer/consumer hoàn tất và đối soát, dữ liệu giữ invariant với đủ bằng chứng.
- **FAIL:** tìm thấy hai node cùng business key, quan hệ tenant sai, event replay tạo tác dụng trùng hoặc migration làm mất liên kết.
- **INCONCLUSIVE:** timeout tại commit khiến chưa biết kết quả hoặc fault injection không tạo được tình huống cần test; phải thêm operation ID, trace và readback đáng tin.

Log nên giữ `operationId`, loại entity, constraint name/code, phiên bản event, thời gian query và mã lỗi đã làm sạch. Không log secret, toàn bộ payload nhạy cảm hoặc dùng business ID có cardinality lớn làm metric label. Theo dõi duplicate-key conflicts, orphan relationships, missing-key nodes, projection lag, transient retry attempts và P95/P99 latency.

## 16. Bài tập tổng hợp: định danh khách, đơn và sản phẩm cho Java

Một hệ thống Java có MongoDB lưu đơn hàng và outbox, Redis cache, Cassandra lưu lịch sử sự kiện, Neo4j lưu quan hệ khách–đơn–sản phẩm. Các sự kiện gửi tới Neo4j có thể bị retry hoặc đến không theo thứ tự.

Dữ liệu ví dụ:

```json
{
  "eventId": "evt-9001",
  "tenantId": "T-1",
  "eventType": "OrderPaid",
  "orderId": "O-17",
  "customerId": "C-102",
  "items": [
    {"orderItemId": "I-1", "sku": "SKU-A", "quantity": 2},
    {"orderItemId": "I-2", "sku": "SKU-A", "quantity": 1}
  ],
  "aggregateVersion": 5
}
```

**Yêu cầu thực hành:**

1. Chọn business key cho `Customer`, `Order`, `Product`, `AppliedEvent` và đơn vị `OrderItem`. Giải thích vì sao hai dòng cùng SKU phải vẫn có thể là hai order items hợp lệ.
2. Viết Cypher tạo composite unique constraints cho node theo tenant; xác định khi nào cần relationship key hoặc `OrderItem` node.
3. Viết `MERGE Customer` chỉ với khóa bất biến, `ON CREATE SET` metadata, rồi viết use case riêng cập nhật tên theo version. Giải thích lỗi khi đưa `displayName` vào pattern `MERGE`.
4. Tạo `PLACED_BY` bằng cách match hai đầu mút đã tồn tại; xử lý trường hợp customer không có hoặc thuộc tenant khác.
5. Giải thích tại sao `id(n)`/`elementId(n)` không được dùng làm khóa trao đổi lâu dài với MongoDB hoặc ứng dụng di động.
6. Thiết kế event consumer: transaction Neo4j ghi `AppliedEvent(eventId)` cùng mutations, xác minh payload khi retry, xử lý version đến muộn.
7. Viết Java Neo4j Driver với `GraphDatabase.driver`, `SessionConfig.forDatabase`, `executeWrite` và query parameters; không tạo driver cho mỗi request.
8. Tạo test hai writer cùng customer ID; test event replay; test cùng purchase ID nhưng khác hai endpoints; test xóa mềm và thay đổi email.
9. Mô tả migration khi graph legacy có node Customer trùng ID và hàng chục relationship; làm sao backfill, hợp nhất, áp constraint mà không xóa nhầm lịch sử?
10. Trình bày vì sao transaction ở Neo4j không bao gồm MongoDB/Redis/Cassandra, cách theo dõi lag và reconciliation để tránh graph projection sai.

**Gợi ý đối chiếu:**

- Dùng `(tenantId, customerId)`, `(tenantId, orderId)`, `(tenantId, sku)` và `(tenantId, eventId)` làm composite keys cho các node. Với hai item cùng SKU nhưng khác `orderItemId`, không `MERGE` tất cả vào một cạnh nếu cần giữ quantity/price từng dòng.
- Unique constraint loại duplicate nodes có cùng key nhưng không tạo foreign key, không bảo đảm số lượng `PLACED_BY` cho mỗi order, không kiểm tra quyền tenant.
- `MERGE` dùng khóa định danh ổn định; update mutable fields phải theo protocol/version riêng. Multi-tenant access lọc cả hai đầu mút và dùng tenant được xác thực.
- Event replay: marker unique theo event ID nằm cùng Neo4j transaction với graph mutation, đọc lại marker và so hash khi có duplicate. Các read model khác cập nhật theo đường riêng, không nằm trong một commit xuyên kho.
- Với dữ liệu legacy trùng, phải audit, chọn canonical node, chuyển relationship hợp lệ, xác minh rồi mới tạo constraint. Không tự `DETACH DELETE` theo một truy vấn ngắn thiếu kiểm chứng.
- Java driver dùng một `Driver` lâu dài và session theo operation, xử lý lỗi commit/transaction retry có idempotency; business ID mới là tham chiếu bền vững qua hệ thống.

**Điểm cần nhớ:** **định danh nghiệp vụ** trả lời “đây là thực thể nào”, **unique constraint** bảo vệ “không có hai phần tử cùng key trong phạm vi được định nghĩa”, còn **MERGE và transaction** điều phối cách tạo, liên kết và cập nhật khi nhiều writer cạnh tranh. Không dùng ID nội bộ Neo4j thay business key, không dùng email dễ đổi làm định danh bất biến, và không xem uniqueness là sự thay thế cho authorization, idempotency, kiểm soát version hay consistency xuyên các kho NoSQL.

