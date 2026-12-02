# Phân biệt tạo mới bằng CREATE với tìm hoặc tạo bằng MERGE

## 1. Khi cùng một sự kiện được xử lý hai lần

Giả sử dịch vụ Java nhận sự kiện `OrderPaid` và muốn tạo quan hệ giữa khách hàng với sản phẩm trong Neo4j để gợi ý mua sắm. Một consumer đọc lại sự kiện sau khi mất kết nối với broker. Nếu lệnh ghi chỉ là `CREATE`, ứng dụng có thể tạo thêm một node hoặc relationship giống hệt bản đã tồn tại. Nhưng nếu dùng `MERGE` không đúng cách, ứng dụng **vẫn có thể tạo dữ liệu ngoài ý muốn hoặc gặp lỗi ràng buộc duy nhất**.

~~~cypher
// Lần chạy thứ nhất và thứ hai đều tạo một node mới.
CREATE (:Customer {customerId: 'C-71', name: 'An'});
CREATE (:Customer {customerId: 'C-71', name: 'An'});
~~~

Với dữ liệu mới và **không có constraint**, hai lệnh trên tạo ra **hai node khác nhau**, dù properties giống nhau. Ngược lại:

~~~cypher
// Khi có một node khớp pattern, MERGE dùng node đó.
MERGE (c:Customer {customerId: 'C-71'})
RETURN c;
~~~

Nếu chưa có node nào khớp, `MERGE` tạo mới; nếu đã có, `MERGE` khớp node hiện có. Nhưng nếu **đã tồn tại nhiều node khớp vì dữ liệu từng bị tạo trùng**, `MERGE` có thể khớp nhiều hàng — **không tự dọn dữ liệu trùng**.

Bài thuộc chương **Neo4j căn bản** trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Module tìm hiểu Java truy cập NoSQL gồm MongoDB (document), Redis (key–value), Cassandra (wide-column) và Neo4j (graph), từ lựa chọn driver đến thiết kế truy vấn, chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi. Trọng tâm của bài là **chọn đúng `CREATE` hoặc `MERGE` trong Cypher**, đặc biệt với graph projection nhận sự kiện từ các kho khác.

Sau bài học, bạn có thể:

- Giải thích chính xác semantics `CREATE`, `MATCH`, `MERGE` trên **node, relationship và pattern nhiều phần**.
- Dùng `ON CREATE SET` và `ON MATCH SET` để thiết lập thuộc tính đúng lúc.
- Thiết kế khóa định danh bất biến và **uniqueness constraints** để chống duplicate khi nhiều writer chạy đồng thời.
- Phân biệt `MERGE` idempotent trên **pattern** với **idempotency của toàn bộ command**.
- Viết Cypher có tham số và Java Neo4j Driver với managed transaction/retry hợp lý.
- Đánh giá index, query plan, concurrency, event replay và các tình huống lỗi thường gặp.

## 2. Ôn nhanh: node, relationship, label và property

Neo4j dùng mô hình **property graph**. Một node có thể mang label và properties; relationship kết nối hai node theo **hướng** và có relationship type/properties.

~~~cypher
CREATE (c:Customer {
  tenantId: 'T-01',
  customerId: 'C-71',
  displayName: 'An'
});

CREATE (p:Product {
  sku: 'BOOK-01',
  title: 'Java Fundamentals'
});
~~~

Một quan hệ:

~~~cypher
MATCH (c:Customer {customerId: 'C-71'})
MATCH (p:Product {sku: 'BOOK-01'})
CREATE (c)-[:VIEWED {at: datetime('2026-11-29T09:00:00Z')}]->(p);
~~~

Trong graph:

- `:Customer`, `:Product` là **labels** của node.
- `:VIEWED` là **type** của relationship.
- `tenantId`, `customerId`, `sku` và `at` là **properties**, không tự trở thành unique keys.
- Một cặp node có thể có **nhiều relationships cùng type** nếu ứng dụng tạo chúng; Neo4j không mặc định cấm.
- Hướng `(c)-[:VIEWED]->(p)` khác với chiều `(p)-[:VIEWED]->(c)` khi MATCH/MERGE pattern có hướng.

Để đảm bảo dữ liệu đúng, cần xác định **identity** của từng node/relationship theo nghiệp vụ, sau đó dùng `MERGE` và constraints theo identity đó. Việc “properties trông giống nhau” không phải quy tắc đảm bảo duy nhất trong graph.

## 3. So sánh CREATE, MATCH và MERGE

| Clause | Ý định | Khi chưa có pattern phù hợp | Khi đã có pattern phù hợp |
|---|---|---|---|
| `CREATE` | Tạo thực thể/quan hệ mới | Tạo mới | **Vẫn tạo mới** (hoặc lỗi nếu vi phạm constraint) |
| `MATCH` | Tìm pattern đã tồn tại | Không tạo; không có dòng match | Trả những dòng phù hợp |
| `MERGE` | Đảm bảo pattern tồn tại bằng cách tìm hoặc tạo | Tạo pattern tương ứng | Dùng pattern đã tìm được |

### 3.1. CREATE là mệnh lệnh tạo mới

~~~cypher
CREATE (x:Customer {customerId: 'C-71'})
RETURN x;
~~~

Chạy hai lần sẽ có hai node `Customer` với cùng `customerId` **nếu không có uniqueness constraint**. Cypher không tự suy rằng `customerId` là business key. Khi có uniqueness constraint, lần `CREATE` thứ hai **bị từ chối** thay vì biến thành cập nhật.

### 3.2. MATCH chỉ tìm, không tạo

~~~cypher
MATCH (x:Customer {customerId: 'C-71'})
RETURN x;
~~~

Nếu không có node, query trả **0 hàng**. Nếu có hai node trùng identity, query có thể trả hai hàng. Không giả định `MATCH` trả đúng một kết quả trừ khi schema và predicate hỗ trợ tính duy nhất đó.

### 3.3. MERGE tìm hoặc tạo đúng pattern

~~~cypher
MERGE (x:Customer {customerId: 'C-71'})
RETURN x;
~~~

Nếu không khớp, Neo4j tạo node; nếu khớp, sử dụng node tìm được. **`MERGE` không có nghĩa “update mọi field trong Map”**: nó chỉ tìm hoặc tạo theo **properties nằm ngay trong pattern**. Việc cập nhật dữ liệu khác cần `SET` hoặc `ON MATCH SET`/`ON CREATE SET`.

### 3.4. Không nhầm MERGE với “SQL UPSERT tùy ý”

`MERGE` vận hành theo **graph pattern**, không phải command “tìm theo ID rồi cập nhật mọi thuộc tính”. Nó có thể match **nhiều kết quả** khi dữ liệu trùng, có thể tạo **toàn bộ pattern** khi không tìm thấy toàn bộ, và có thể thất bại khi các uniqueness constraints xung đột với những phần pattern đã tồn tại.

**Kết luận ngắn:** `CREATE` dùng khi ý định thật sự là **tạo mới**, `MATCH` dùng khi bắt buộc thực thể **đã tồn tại**, còn `MERGE` dùng khi cần **đảm bảo một pattern có mặt**, với business identity và constraints rõ ràng.

## 4. Ví dụ trực quan: một node và hai lần chạy

Trong một database kiểm thử **rỗng**, chạy:

~~~cypher
CREATE (a:DemoUser {id: 'U-1', displayName: 'Lan'})
RETURN a.id AS id, a.displayName AS name;
~~~

Chạy lại sẽ tạo node thứ hai. Nếu tiếp theo:

~~~cypher
MATCH (u:DemoUser {id: 'U-1'})
RETURN count(u) AS howMany;
~~~

thì `howMany` có thể là **2**. Trong database thực có sẵn dữ liệu, giá trị phụ thuộc trạng thái trước đó.

So với:

~~~cypher
MERGE (u:DemoUser {id: 'U-2'})
RETURN u.id AS id;
~~~

Chạy tuần tự nhiều lần với cùng pattern, thông thường bạn sẽ thấy một node `U-2` được tạo rồi được match. Nhưng để bảo vệ **concurrent creation**, cần unique constraint trên `DemoUser(id)`; chỉ nhìn kết quả chạy tuần tự không chứng minh an toàn khi 100 threads cùng ghi.

### 4.1. Chú ý khi làm bài thực hành

Không dùng `MATCH (n) DETACH DELETE n` trên database đang có dữ liệu quan trọng để “dọn sạch cho tiện”. Tạo label/tenant/key riêng cho bài tập hoặc dùng database sandbox và dọn đúng node đã tạo sau khi kiểm chứng. Không thực thi bất kỳ lệnh CREATE/MERGE/DELETE thực tế nào khi đang chỉ soạn nội dung hướng dẫn.

## 5. MERGE kiểm tra toàn bộ pattern: không “ghép phần cũ vào phần mới”

Đây là điểm khác biệt quan trọng nhất khi làm việc với graph. Xét pattern:

~~~cypher
MERGE (c:Customer {customerId: 'C-71'})
      -[:PURCHASED]->
      (p:Product {sku: 'BOOK-01'});
~~~

Neo4j tìm **cả pattern Customer → PURCHASED → Product**. Nếu hai node đã tồn tại nhưng relationship chưa có, **pattern hoàn chỉnh không khớp**. Neo4j có thể cố tạo **cả pattern mới**, bao gồm node chưa được bind theo query, thay vì tự động tái sử dụng hai node giống tên đã có.

Nếu chưa có constraints, điều đó có thể tạo **Customer và Product trùng identity**; nếu đã có constraints trên `Customer(customerId)` và `Product(sku)`, nó có thể **báo conflict** vì không thể tạo node trùng key. Không vì thế mà coi `MERGE` hỏng — **mẫu query đã diễn đạt sai ý định**.

### 5.1. Cách đúng khi muốn dùng node sẵn có, thêm quan hệ nếu thiếu

~~~cypher
MATCH (c:Customer {customerId: $customerId})
MATCH (p:Product {sku: $sku})
MERGE (c)-[r:PURCHASED]->(p)
RETURN c.customerId AS customerId,
       p.sku AS sku,
       elementId(r) AS relationshipElementId;
~~~

Vì `c` và `p` đã được **bind bằng MATCH**, `MERGE` ở đây chỉ cần tìm hoặc tạo relationship giữa đúng hai node đó. Nếu một đầu mút không tồn tại, **MATCH trả không có dòng**, query không tự tạo khách hàng hoặc sản phẩm.

**Dùng `elementId(r)` cho mục đích quan sát nội bộ ngắn hạn**, không dùng element ID do Neo4j cấp làm business identity bền xuyên import/delete/recreate. Muốn idempotency theo sự kiện cần một `eventId` từ nghiệp vụ.

### 5.2. Cách đúng khi node có thể chưa tồn tại

~~~cypher
MERGE (c:Customer {tenantId: $tenantId, customerId: $customerId})
  ON CREATE SET c.displayName = $customerName
MERGE (p:Product {sku: $sku})
  ON CREATE SET p.title = $productTitle
MERGE (c)-[r:VIEWED]->(p)
  ON CREATE SET r.firstSeenAt = datetime($observedAt)
RETURN c.customerId AS customerId, p.sku AS sku;
~~~

Ba `MERGE` tách biệt lần lượt:

1. Tìm/tạo **Customer** theo identity.
2. Tìm/tạo **Product** theo identity.
3. Tìm/tạo **VIEWED relationship** giữa đúng hai node đã bind.

**Điều kiện:** ứng dụng đã xác định rằng “một quan hệ VIEWED duy nhất cho mỗi cặp Customer–Product” là đúng nghiệp vụ. Nếu cần ghi **mỗi lần xem** thành một event riêng, không dùng pattern `MERGE (c)-[:VIEWED]->(p)` không có event identity, vì nó sẽ gộp mọi lần xem thành một quan hệ.

~~~mermaid
flowchart TD
    A["Nhận event VIEWED"] --> B["MERGE Customer theo business key"]
    B --> C["MERGE Product theo SKU"]
    C --> D["MERGE (customer)-[:VIEWED]->(product)"]
    D --> E["ON CREATE SET firstSeenAt"]
    E --> F["Graph có node và quan hệ cần thiết"]
~~~

## 6. Relationship CREATE và MERGE: phân biệt event với trạng thái tồn tại

Một cặp khách hàng–sản phẩm có thể có rất nhiều sự kiện mua hoặc xem. Có ít nhất hai cách mô hình hóa, tương ứng với **hai ngữ nghĩa khác nhau**.

### 6.1. Quan hệ biểu diễn trạng thái “đã từng tương tác”

~~~cypher
MATCH (c:Customer {tenantId: $tenantId, customerId: $customerId})
MATCH (p:Product {sku: $sku})
MERGE (c)-[r:INTERESTED_IN]->(p)
  ON CREATE SET r.firstSeenAt = datetime($at)
RETURN r;
~~~

Ý nghĩa: giữa hai node này **cần tồn tại một cạnh INTERESTED_IN**, không quan tâm đã có bao nhiêu sự kiện view. Đọc graph để gợi ý sản phẩm liên quan có thể phù hợp.

### 6.2. Quan hệ biểu diễn một sự kiện có ID duy nhất

~~~cypher
MATCH (c:Customer {tenantId: $tenantId, customerId: $customerId})
MATCH (p:Product {sku: $sku})
MERGE (c)-[r:PURCHASED {eventId: $eventId}]->(p)
  ON CREATE SET r.orderId = $orderId,
                r.occurredAt = datetime($occurredAt)
RETURN r.eventId AS eventId;
~~~

Ý nghĩa: **mỗi event có một relationship identity**. Hai `PURCHASED` khác nhau cùng cặp Customer–Product có thể được biểu diễn nếu `eventId` khác. Retry cùng event ID trên cùng hai đầu mút không cần tạo relationship thứ hai khi pattern đã tồn tại.

Tuy nhiên nếu **event ID trùng nhưng đầu mút khác**, query có thể cố tạo một relationship khác. Nếu eventId cần unique **trên mọi PURCHASED relationships**, đặt **relationship property uniqueness constraint** tương ứng; khi dữ liệu xung đột, ứng dụng phải báo và đối soát thay vì ghi lặp. Đừng chọn một relationship `MERGE` không có khóa event rồi tin rằng nó giữ được timeline đầy đủ.

### 6.3. Hướng quan hệ là một phần của pattern

~~~cypher
MERGE (c)-[:FOLLOWS]->(p)
~~~

khác về ngữ nghĩa với:

~~~cypher
MERGE (p)-[:FOLLOWS]->(c)
~~~

Khi dữ liệu nghiệp vụ là **quan hệ không hướng**, vẫn phải chọn và duy trì một quy ước representation thích hợp. Không tự ghi hai chiều cho một quan hệ vì nghĩ graph “cần có hai cạnh”; nhiều truy vấn có thể đi theo cả hai hướng, và việc lưu cạnh dư có chi phí/khả năng đếm trùng.

## 7. ON CREATE SET và ON MATCH SET: hai nhánh khác nhau

`MERGE` cho phép thêm các hành động:

~~~cypher
MERGE (c:Customer {tenantId: $tenantId, customerId: $customerId})
ON CREATE SET
  c.createdAt = datetime($observedAt),
  c.displayName = $displayName,
  c.status = 'ACTIVE'
ON MATCH SET
  c.displayName = $displayName
RETURN c;
~~~

**Giải thích:**

- `ON CREATE SET` chỉ áp dụng khi `MERGE` thực sự **tạo** pattern này.
- `ON MATCH SET` chỉ áp dụng khi `MERGE` **tìm thấy** pattern.
- Property chứa trong chính pattern `MERGE` dùng để **nhận diện/match**. Property đặt trong `SET` được thay đổi theo ý định.
- `ON MATCH SET` không bắt buộc phải có; nếu chỉ cần đảm bảo tồn tại, một `MERGE` không kèm `SET` là đủ.

### 7.1. Tránh đặt field có thể thay đổi trong định danh MERGE

**Sai nếu `displayName` có thể đổi:**

~~~cypher
MERGE (c:Customer {
  tenantId: $tenantId,
  customerId: $customerId,
  displayName: $displayName
});
~~~

Nếu Customer `C-71` đã tồn tại với tên `An`, sau đó tên đổi thành `An Nguyen`, **toàn pattern mới không khớp**. Neo4j có thể cố tạo Customer thứ hai (nếu không có constraint) hoặc gặp uniqueness conflict trên business key (nếu có).

**Tốt hơn:**

~~~cypher
MERGE (c:Customer {
  tenantId: $tenantId,
  customerId: $customerId
})
ON CREATE SET c.createdAt = datetime($observedAt)
SET c.displayName = $displayName,
    c.updatedAt = datetime($observedAt);
~~~

Trường identity nên **ổn định**; trường presentation hoặc state có thể thay đổi nằm ngoài `MERGE` pattern. Tuy nhiên `SET` vô điều kiện như ví dụ vẫn có thể làm sự kiện **cũ đến muộn ghi đè dữ liệu mới**. Khi xử lý event có `sourceVersion`, cần guard version ở phần đồng bộ/projection.

### 7.2. Có nên cập nhật createdAt ở nhánh ON MATCH?

Thường không. `createdAt` nên phản ánh **lúc thực thể được tạo** và chỉ set ở `ON CREATE`. Nếu mỗi lần replay đặt lại createdAt bằng hiện tại, dữ liệu metadata không còn đáng tin. `lastSeenAt` có thể cần cập nhật, nhưng phải chọn **nguồn thời gian và quy tắc ordering** để event đến trễ không làm giá trị bị lùi.

## 8. Uniqueness constraints: MERGE không tự đảm bảo một business key là duy nhất

Khi chạy hai `MERGE` tuần tự, chúng thường tìm cùng node và không tạo trùng. Nhưng trong **hai transactions chạy đồng thời**, cả hai có thể cùng kiểm tra và nhận thấy chưa có node. Chỉ `MERGE` **không đủ để bảo đảm uniqueness của node theo một property**. Để đúng trong concurrency, đặt unique constraint trên business key.

Ví dụ Customer có identity duy nhất trong phạm vi tenant:

~~~cypher
CREATE CONSTRAINT customer_key IF NOT EXISTS
FOR (c:Customer)
REQUIRE (c.tenantId, c.customerId) IS UNIQUE;
~~~

Một sản phẩm có SKU duy nhất theo hệ thống:

~~~cypher
CREATE CONSTRAINT product_sku IF NOT EXISTS
FOR (p:Product)
REQUIRE p.sku IS UNIQUE;
~~~

Nếu `sku` chỉ duy nhất **bên trong từng tenant**, constraint đúng phải là `(tenantId,sku)` thay vì `sku` toàn hệ. **Constraint phải biểu diễn business identity**, không được suy tùy tiện từ ví dụ.

Với Neo4j hiện đại, property uniqueness constraint được hỗ trợ cho **node** và **relationship**:

~~~cypher
CREATE CONSTRAINT purchase_event_id IF NOT EXISTS
FOR ()-[r:PURCHASED]-()
REQUIRE r.eventId IS UNIQUE;
~~~

Constraint này giúp ngăn hai `PURCHASED` relationships cùng có `eventId` khi value tồn tại, kể cả nếu lệnh ghi đến từ những service khác nhau. Nếu có nhiều tenant dùng event ID chỉ duy nhất trong tenant, hãy xét **composite relationship uniqueness** trên `(r.tenantId,r.eventId)` và giữ tenantId trên relationship theo schema.

### 8.1. Uniqueness không đồng nghĩa bắt buộc tồn tại property

Property uniqueness constraint **không mặc định yêu cầu mọi node/relationship đều có property** được ràng buộc. Những đối tượng thiếu property có thể không nằm trong tập bị constraint kiểm tra uniqueness theo cách business cần. Khi phải bảo đảm **vừa có key, vừa unique**, xem **node key / relationship key constraints** hoặc property existence constraints theo edition và phiên bản Neo4j triển khai; một số key/existence constraints có yêu cầu edition/license khác uniqueness thông thường.

Không tự coi `CREATE CONSTRAINT ... IS UNIQUE` là schema validation đầy đủ cho `tenantId`, kiểu dữ liệu, giá trị rỗng hoặc quyền của caller. Cần validate từ application, kèm kiểm thử dữ liệu cũ/migration.

### 8.2. Constraint được tạo vào thời điểm nào?

Đặt schema constraint trong **database migration/rollout**, trước các consumer ghi graph theo `MERGE`. Khi tạo constraint trên graph đã có dữ liệu trùng, Neo4j phải quét/kiểm tra dữ liệu và **có thể từ chối tạo constraint**. Cần phát hiện, đối soát và làm sạch dữ liệu có kiểm soát trước, không chạy thao tác xóa hàng loạt để “cho constraint tạo được”.

Constraint cũng cung cấp một **index-backed access path** cho nhiều truy vấn theo business key. Tuy nhiên không mặc định mọi query dùng index lý tưởng; kiểm tra kế hoạch `EXPLAIN/PROFILE` trên workload thật.

## 9. MERGE và concurrency: node khác relationship ở đâu?

### 9.1. Concurrent MERGE node

Giả sử hai Java instances cùng nhận:

~~~cypher
MERGE (c:Customer {tenantId: 'T-01', customerId: 'C-71'})
RETURN c;
~~~

Không có constraint, hai transactions có thể cạnh tranh và tạo hai node cùng properties trong một số lịch thực thi. **Đặt constraint composite unique** để database ngăn sự tồn tại đồng thời của hai node cùng business key; một transaction có thể phải retry hoặc nhận lỗi phù hợp thay vì tạo duplicate.

Lỗi uniqueness khi writer khác thắng không nên được tự động đổi thành “thành công” khi chưa **kiểm tra lại node hiện tại và quyền/tenant**. Retry an toàn cần có cùng identity và cùng command intent.

### 9.2. Concurrent MERGE relationship với hai đầu đã bind

Neo4j có cơ chế **locking MERGE** cho quan hệ giữa hai node đã được bind. Ví dụ:

~~~cypher
MATCH (a:Customer {tenantId: $tenantId, customerId: $customerId})
MATCH (b:Product {sku: $sku})
MERGE (a)-[r:FAVORITES]->(b)
RETURN r;
~~~

Theo tài liệu Neo4j, khi chưa tìm thấy relationship và cả hai endpoint đã bind, thao tác `MERGE` có thể lấy **exclusive locks trên endpoint nodes** rồi kiểm tra lại, ngăn hai transaction đồng thời tạo hai relationship cùng pattern trong tình huống này. Đặc tính này **không đòi một uniqueness constraint trên cặp endpoint/type**.

Nhưng phải phân biệt:

- Nó **không sửa duplicate nodes** nếu `MATCH` tìm nhiều Customer hoặc Product có cùng key.
- Nó **không làm business key node unique**; cần constraint cho node.
- Nó **không bảo đảm event-level uniqueness** khi nhiều relationship khác properties/event ID có chủ đích.
- Nó không làm những thao tác **CREATE relationship** trở nên không trùng.
- Khi endpoint đã bị thay đổi/xóa hoặc transaction cạnh tranh, vẫn có thể có transient failures/deadlocks; cần policy retry và tính idempotent hợp lý.

### 9.3. Phạm vi transaction

Mỗi query ghi Cypher chạy trong transaction của Neo4j; application có thể gom nhiều clause/query liên quan trong **cùng transaction Neo4j**. Khả năng rollback và locking tồn tại **trong Neo4j**, không lan tự động tới MongoDB, Redis, Cassandra hoặc broker.

**Một transaction ở Neo4j không thay thế business ownership và outbox** khi dữ liệu đến từ dịch vụ khác.

## 10. MERGE với null, dữ liệu thiếu và giá trị identity không hợp lệ

Một lỗi thường gặp khi parameter không đầy đủ:

~~~cypher
MERGE (c:Customer {customerId: null});
~~~

**Không hợp lệ:** `MERGE` không chấp nhận property value `null` trong pattern. Khi Java gửi `$customerId=null`, query tương ứng cũng gặp lỗi. Hãy validate identity **trước khi gửi query**; không dùng `COALESCE($customerId,'unknown')` để hợp thức hóa dữ liệu thiếu, vì nhiều record khác nhau sẽ bị gộp vào một identity giả.

### 10.1. Null không phải một khóa để gộp

| Input | Nên làm | Không nên |
|---|---|---|
| `tenantId=null` | Từ chối/đưa vào dead-letter theo contract | Gộp vào tenant mặc định |
| `customerId=""` | Kiểm tra schema: thường từ chối chuỗi rỗng | Xem rỗng là ID hợp lệ vô điều kiện |
| `sku=null` | Không tạo quan hệ đến Product chưa xác định | `MERGE (p:Product {sku:null})` |
| `displayName=null` | Xử lý optional field theo policy | Đưa vào identity pattern |
| Event thiếu `eventId` | Đưa vào quarantine/đối soát | Sinh eventId mới cho mỗi lần retry |

Một property set thành `null` có semantics loại bỏ/không lưu property trong Cypher ở những ngữ cảnh cập nhật nhất định, nên cần xác định rõ giữa **“không cập nhật field”** và **“xóa field”**. Đặc biệt với `ON MATCH SET c.email = $email`, nếu `$email=null` thì có thể xóa property; điều này không phù hợp nếu event chỉ thiếu thông tin email nhưng không yêu cầu xóa.

### 10.2. Identity đổi kiểu cũng có thể tạo bản khác

`customerId: '42'` (String) và `customerId: 42` (Integer) là hai giá trị khác kiểu. Nếu một writer dùng String và writer khác dùng Long, `MERGE` có thể không match và làm phát sinh dữ liệu sai/constraint conflict. Chuẩn hóa kiểu và format ID tại application boundary; không gắn business identity vào `elementId()` do Neo4j quản lý.

## 11. MERGE với nhiều unique constraints và partial matches

Giả sử Customer có hai unique constraints độc lập:

~~~cypher
CREATE CONSTRAINT customer_id_unique IF NOT EXISTS
FOR (c:Customer) REQUIRE c.customerId IS UNIQUE;

CREATE CONSTRAINT customer_email_unique IF NOT EXISTS
FOR (c:Customer) REQUIRE c.email IS UNIQUE;
~~~

Rồi application chạy:

~~~cypher
MERGE (c:Customer {
  customerId: $customerId,
  email: $email
});
~~~

Nếu `customerId` đã thuộc node A còn `email` đã thuộc node B, **không có một node duy nhất** thỏa cả hai. Neo4j không được tùy tiện hợp nhất A và B; `MERGE` có thể **lỗi uniqueness constraint**. Tương tự, nếu node A đã có customerId nhưng email khác, pattern đầy đủ không match và tạo node mới sẽ vi phạm constraint.

**Thiết kế tốt hơn:** chọn một **canonical immutable key** (có unique constraint), dùng nó trong `MERGE`; các thuộc tính khác được validate/set theo policy. Nếu email cũng phải unique, hãy xử lý violation như một conflict nghiệp vụ, không sửa nó bằng cách bỏ constraint hoặc gộp nhầm hai khách hàng.

~~~cypher
MERGE (c:Customer {customerId: $customerId})
ON CREATE SET c.createdAt = datetime($at)
SET c.email = $email;
~~~

Lưu ý query này phù hợp khi customerId unique toàn hệ; với multi-tenant, cần thêm tenantId vào identity và thay constraints tương ứng. Việc `SET c.email` vẫn có thể bị constraint từ chối nếu email đã thuộc khách khác — và điều đó **đúng** khi hợp đồng đòi email unique.

## 12. CREATE hợp lý trong trường hợp nào?

`CREATE` không phải một lựa chọn “sai”; nó là primitive đúng khi business yêu cầu một **thực thể mới mỗi lần** và không cần lookup theo cùng pattern:

### 12.1. Tạo một event mới với identity đã sinh

~~~cypher
CREATE (e:DomainEvent {
  eventId: $eventId,
  eventType: 'ProductViewed',
  occurredAt: datetime($occurredAt)
})
RETURN e.eventId AS eventId;
~~~

Nếu mỗi lần gọi biểu diễn **một sự kiện hoàn toàn mới** và caller đã đảm bảo eventId chưa từng dùng, `CREATE` là cách thể hiện rõ ý định. Nếu cùng command có thể được gửi lại, `CREATE` với unique constraint sẽ lỗi ở lần hai; application cần **idempotent outcome lookup** hoặc chuyển sang `MERGE` theo eventId tùy contract.

### 12.2. Tạo một node hoặc relationship được phép trùng nội dung

Ví dụ mỗi phiên người dùng tạo một `Visit` riêng dù URL/title giống nhau:

~~~cypher
CREATE (v:Visit {
  visitId: $visitId,
  pageUrl: $url,
  occurredAt: datetime($at)
});
~~~

Ở đây `pageUrl` có thể trùng, nhưng `visitId` phải định danh phiên truy cập. Nếu chỉ dùng `MERGE (v:Visit {pageUrl:$url})`, ứng dụng sẽ **gộp nhiều lượt xem thành một**, làm sai thống kê.

### 12.3. Import một lần vào graph rỗng

Với dữ liệu đã sạch và import không có nguy cơ replay, `CREATE` có thể tránh lookup cho từng hàng và phù hợp. Nhưng vẫn phải có **quy trình kiểm tra uniqueness, dữ liệu trùng, khả năng restart và rollback**. Nếu import bị dừng giữa chừng rồi chạy lại, `CREATE` có thể nhân đôi graph; nhiều pipeline thực tế chọn `MERGE` cho job có khả năng chạy lại.

**Không chọn `MERGE` chỉ vì tên nghe “an toàn hơn”**. Câu hỏi trước tiên là: một command lặp lại có **cần cùng thực thể** hay biểu diễn **một sự kiện độc lập**?

## 13. MERGE của nhiều dòng: UNWIND, duplicates và giới hạn batch

Khi consumer nhận một lô khách hàng:

~~~cypher
UNWIND $customers AS item
MERGE (c:Customer {
  tenantId: item.tenantId,
  customerId: item.customerId
})
ON CREATE SET c.createdAt = datetime(item.createdAt)
SET c.displayName = item.displayName
RETURN count(c) AS processedRows;
~~~

Tham số `$customers` là **list of maps**. Chúng được xử lý thành các rows; mỗi row thực hiện `MERGE` phù hợp. Nếu input chứa hai bản ghi cho cùng key:

- Cùng node có thể được match nhiều lần trong một lệnh.
- `count(c)` đếm **số hàng xử lý**, không chứng minh có bấy nhiêu **node mới**.
- `ON CREATE SET` áp dụng khi node được tạo; các row sau có thể đi qua nhánh match.
- `SET` có thể thực thi nhiều lần trên node cùng key theo thứ tự row; nếu hai records bất đồng và thứ tự không được bảo đảm, kết quả có thể khó suy luận.

Vì vậy, **deduplicate/resolve conflicts trước khi UNWIND**, dùng source event version hoặc timestamp đáng tin để chọn bản nên áp dụng. Đừng phụ thuộc thứ tự ngẫu nhiên của input/parallelism để quyết định state mới nhất.

### 13.1. Batch lớn không vô hạn

Một transaction với 1 triệu dòng `UNWIND` có thể dùng nhiều memory, locks và transaction duration. Chia batch có giới hạn, đo throughput và lock contention. Một số phiên bản Neo4j hỗ trợ `CALL { ... } IN TRANSACTIONS` với giới hạn và ràng buộc nhất định; cần xem bản Cypher/driver đang dùng trước khi kết hợp với managed transaction ngoài. **Không suy transaction scope chỉ từ từ “batch”.**

Nếu import chạy song song nhiều workers, vẫn phải có **unique constraints trước khi chạy**, và chính sách retry/reconciliation khi gặp khóa nóng/deadlock. Có thể dùng query plan để xác nhận lookup theo index thay vì quét nhãn cho từng row.

## 14. Idempotency: MERGE pattern không bảo vệ mọi side effect

Một lệnh:

~~~cypher
MERGE (c:Customer {customerId: $customerId})
ON CREATE SET c.createdAt = datetime($at)
RETURN c;
~~~

có ý nghĩa “đảm bảo tồn tại node theo ID”, **thường phù hợp khi chạy lặp với cùng identity** (kèm uniqueness constraint). Nhưng lệnh sau **không idempotent**:

~~~cypher
MERGE (c:Customer {customerId: $customerId})
ON CREATE SET c.loyaltyPoints = 0
ON MATCH SET c.loyaltyPoints = c.loyaltyPoints + 10
RETURN c.loyaltyPoints;
~~~

Lần chạy đầu tạo node, lần chạy hai match và **cộng 10 điểm**. Retry làm thay đổi kết quả; dùng `MERGE` trong câu query **không biến phép cộng thành exactly-once**.

### 14.1. Tương tự với relationship

~~~cypher
MATCH (c:Customer {customerId: $customerId})
MATCH (p:Product {sku: $sku})
MERGE (c)-[r:VIEWED]->(p)
ON CREATE SET r.views = 1
ON MATCH SET r.views = r.views + 1;
~~~

Quan hệ vẫn một, nhưng field `views` có thể tăng nhiều lần khi event được gửi lại hoặc managed transaction callback được retry. Nếu cần đếm **mỗi event duy nhất một lần**, phải dùng event ID và cơ chế dedup/receipt, hoặc sự kiện được ghi bền tại nguồn rồi aggregate từ tập duy nhất.

### 14.2. Event ID, receipt và sourceVersion

Một sự kiện tích hợp tốt có thể mang:

~~~json
{
  "eventId": "evt-2026-00042",
  "tenantId": "T-01",
  "aggregateId": "O-1024",
  "aggregateVersion": 8,
  "eventType": "OrderPaid",
  "customerId": "C-71",
  "sku": "BOOK-01"
}
~~~

Để chống replay:

1. Gán **eventId ổn định tại nguồn**; không tạo eventId mới cho cùng sự kiện mỗi lần retry.
2. Đặt unique constraint phù hợp trên event receipt/node hoặc relationship event ID.
3. Khi consumer xử lý lại, kiểm tra receipt/trạng thái theo cùng eventId; không tạo effect mới.
4. Với projection latest-state, chỉ áp dụng event có `aggregateVersion` mới hơn version đã lưu cho đúng aggregate. Sự kiện đến muộn không được ghi lùi.
5. Nếu consumer crash sau commit Neo4j nhưng trước ACK broker, **redelivery là bình thường**. Cần đồng bộ hóa receipt và graph effect trong **một Neo4j transaction**.

## 15. Chọn model cho từng use case: không phải mọi thứ là MERGE

| Use case | Identity cần giữ | Cách ghi thường phù hợp | Vấn đề cần test |
|---|---|---|---|
| Customer profile | `(tenantId,customerId)` | `MERGE` node theo business key + `SET` fields | Unique constraint, profile update/version |
| Product catalog | `sku` hoặc `(tenantId,sku)` | `MERGE` node theo key | Product title thay đổi không tạo node mới |
| Một quan hệ “đã quan tâm” | Cặp Customer–Product | `MATCH endpoints` rồi `MERGE` relation | Đúng một relation trong concurrency |
| Mỗi lần mua riêng | `eventId` | `MERGE` relationship có eventId hoặc `CREATE` có receipt/constraint | Replay, nhiều purchases cùng cặp |
| Một phiên truy cập mới | `visitId` | `CREATE` cho mỗi visit unique, hoặc `MERGE` khi replay có thể xảy ra | Unique key vs repeated URL |
| Tích lũy lượt xem | Event unique rồi tổng hợp | Tránh `ON MATCH SET count=count+1` mù | Duplicate event và order |
| Import đồ thị sạch một lần | ID từ nguồn | `CREATE` nếu thật sự không replay, hoặc `MERGE` khi restart | Migration, partial restart |
| Đồng bộ latest status từ MongoDB | `(tenantId,orderId)` và sourceVersion | `MERGE` identity + atomic version guard | Event v7 đến sau v8 |
| Relationship snapshot cần duy nhất | Hai endpoint đã bind + type | `MERGE` relationship | Locks, endpoint uniqueness |

Không dùng `MERGE` trên toàn bộ map JSON từ MongoDB vì những trường mutable như `updatedAt`, `name`, `status` sẽ trở thành **một phần điều kiện match**, có thể gây tạo trùng hoặc vi phạm constraints.

## 16. Neo4j Java Driver: kết nối, tham số và transaction

Trong Java, nên dùng **Neo4j Java Driver** để làm việc với Cypher thông qua Bolt/routing URI. Lớp `Driver` thường được **tái sử dụng cho toàn vòng đời ứng dụng**, còn `Session` là một đơn vị làm việc cần đóng khi hoàn thành và không dùng đồng thời tùy ý giữa nhiều threads.

### 16.1. Ví dụ khởi tạo Driver

~~~java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;

public final class Neo4jConnectionDemo {
    public static void main(String[] args) {
        String uri = System.getenv("NEO4J_URI");
        String user = System.getenv("NEO4J_USER");
        String password = System.getenv("NEO4J_PASSWORD");

        if (uri == null || user == null || password == null) {
            throw new IllegalStateException(
                "Set NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD"
            );
        }

        try (Driver driver = GraphDatabase.driver(
            uri, AuthTokens.basic(user, password)
        )) {
            driver.verifyConnectivity();
            System.out.println("Neo4j connection ready");
        }
    }
}
~~~

Ở service thực:

- Tạo `Driver` một lần và tái sử dụng, đóng có kiểm soát khi shutdown.
- Cấu hình database tường minh, TLS/chứng chỉ, routing URI, max connection lifetime/pool và timeout theo topology.
- Dùng secret manager hoặc biến môi trường; không hardcode credentials trong bài học hoặc repo.
- Tách **authentication** tới Neo4j khỏi **authorization nghiệp vụ** của tenant/caller.
- Đừng tạo session rồi giữ qua nhiều HTTP requests hoặc chia sẻ một session mutable giữa nhiều concurrent workers.

Ví dụ dùng `neo4j://...` hay `neo4j+s://...` tùy deployment; chỉ chọn scheme/TLS policy tương thích server. Không vô hiệu hóa kiểm tra chứng chỉ chỉ để thử kết nối ở production.

### 16.2. Dùng executeWrite với MERGE có tham số

~~~java
import java.util.Map;
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;

public final class CustomerGraphAdapter {
    private final Driver driver;
    private final String databaseName;

    public CustomerGraphAdapter(
        Driver driver, String databaseName
    ) {
        this.driver = driver;
        this.databaseName = databaseName;
    }

    public String ensureCustomer(
        String tenantId, String customerId,
        String displayName, String observedAt
    ) {
        if (tenantId == null || tenantId.isBlank() ||
            customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException(
                "Customer business key required"
            );
        }

        String cypher = """
            MERGE (c:Customer {
              tenantId: $tenantId,
              customerId: $customerId
            })
            ON CREATE SET c.createdAt = datetime($observedAt)
            SET c.displayName = $displayName
            RETURN c.customerId AS id
            """;

        try (var session = driver.session(
            SessionConfig.forDatabase(databaseName)
        )) {
            return session.executeWrite(tx ->
                tx.run(cypher, Map.of(
                    "tenantId", tenantId,
                    "customerId", customerId,
                    "displayName", displayName,
                    "observedAt", observedAt
                )).single().get("id").asString()
            );
        }
    }
}
~~~

Ví dụ sử dụng Java text blocks (Java 17+), tham số kiểu map và **managed transaction `executeWrite`**. Trong production, cần thêm validation cho `displayName`/`observedAt` (vì `Map.of` không nhận null), xử lý exception/timeout và kiểm thử trường hợp Customer đã tồn tại. `observedAt` phải là chuỗi thời gian Neo4j có thể parse thành temporal value, chẳng hạn ISO 8601 có timezone.

**Identity** là `(tenantId,customerId)`; `displayName` không nằm trong `MERGE` pattern, nên đổi tên không tạo Customer mới. Cần có **composite uniqueness constraint** như phần 8 để bảo vệ dữ liệu dưới concurrency. Nếu một event cũ có tên cũ được xử lý muộn, `SET displayName` có thể ghi lùi giá trị; phần đồng bộ production cần kiểm tra `sourceVersion`.

### 16.3. Vì sao phải dùng tham số?

**Không làm:**

~~~java
String unsafe =
    "MERGE (c:Customer {customerId:'" + untrustedId + "'})";
~~~

Ghép dữ liệu người dùng vào Cypher làm tăng nguy cơ **Cypher injection**, lỗi escape và mất hiệu quả query-plan caching. Sử dụng `$customerId` và truyền parameters để server xử lý **giá trị** tách khỏi cú pháp query.

**Cẩn thận:** parameter hóa **giá trị property** không đồng nghĩa mọi **label, relationship type hoặc property name** đều có thể truyền theo đúng cách ở mọi phiên bản. Một số phiên bản Cypher hỗ trợ dynamic labels/types, nhưng policy nên dùng một tập tên schema **allowlist** và syntax đúng phiên bản thay vì nối chuỗi tùy ý từ input.

## 17. Managed transaction retry và ranh giới side effect

Neo4j Java Driver có transaction functions `session.executeWrite(...)` và `session.executeRead(...)`. Theo tài liệu driver, managed transaction có thể **chạy lại callback** khi gặp lỗi được coi là transient, trong giới hạn retry time được cấu hình.

**Hệ quả:** callback phải chịu được việc thực thi lại. Không để callback vừa ghi Neo4j vừa thực hiện tác dụng phụ không idempotent ngoài transaction:

~~~java
// PHẢN VÍ DỤ: đừng gửi email trong managed transaction callback.
session.executeWrite(tx -> {
    tx.run("MERGE (c:Customer {customerId: $id})",
           Map.of("id", customerId));
    sendEmailNow(customerId); // Có thể thực hiện nhiều lần khi callback retry.
    return null;
});
~~~

`sendEmailNow` là pseudo method để chỉ ra lỗi thiết kế. Khi Neo4j transaction thất bại và callback được chạy lại, email đã gửi **không rollback** cùng transaction.

### 17.1. Một transaction chỉ nên chứa tác dụng của Neo4j

~~~java
try (var session = driver.session(
    SessionConfig.forDatabase("neo4j")
)) {
    session.executeWriteWithoutResult(tx -> {
        tx.run("""
            MERGE (p:Product {sku: $sku})
            ON CREATE SET p.title = $title
            """, Map.of(
                "sku", sku,
                "title", title
            )).consume();
    });
}
~~~

`executeWriteWithoutResult` diễn đạt callback không trả object; `consume()` đảm bảo query được xử lý trong phạm vi transaction trước khi callback hoàn tất. Trong service thật, thêm kiểm tra input, version, migration và lỗi. Không đưa HTTP call hoặc MongoDB/Redis writes vào callback Neo4j rồi nghĩ chúng cùng được rollback.

### 17.2. MERGE không luôn khử mọi retry

Nếu callback gồm `MERGE` nhưng `ON MATCH SET count = count+1`, retry sau khi một lần commit có thể thành công nhưng ACK bị mất sẽ **cộng thêm lần nữa** nếu application gửi lại command. Cũng vậy, một callback `CREATE` có thể tạo trùng nếu kết quả ghi không được xác minh rồi caller tự phát lại. Dùng **eventId/idempotency receipt** và giao thức đối soát phù hợp.

### 17.3. Một session cho một luồng công việc

Driver `Driver` là đối tượng dùng chung, nhưng `Session` không phải một container transaction dùng chung cho vô số concurrent calls. Khi cần chạy nhiều transactions song song, tạo session riêng theo phạm vi công việc; đặt giới hạn concurrent sessions/queries và đo pool wait. Đừng giữ session tới khi user trả lời UI; transaction nên ngắn.

## 18. Java: MERGE relationship giữa hai endpoint đã tồn tại

Mẫu adapter rõ ranh giới:

~~~java
import java.util.Map;
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;

final class InterestGraphAdapter {
    private final Driver driver;

    InterestGraphAdapter(Driver driver) {
        this.driver = driver;
    }

    boolean ensureInterest(
        String tenantId,
        String customerId,
        String sku,
        String occurredAt
    ) {
        String cypher = """
            MATCH (c:Customer {
              tenantId: $tenantId,
              customerId: $customerId
            })
            MATCH (p:Product {sku: $sku})
            MERGE (c)-[r:INTERESTED_IN]->(p)
            ON CREATE SET r.firstSeenAt = datetime($occurredAt)
            RETURN r.firstSeenAt AS firstSeenAt
            """;

        try (var session = driver.session(
            SessionConfig.forDatabase("neo4j")
        )) {
            return session.executeWrite(tx ->
                tx.run(cypher, Map.of(
                    "tenantId", tenantId,
                    "customerId", customerId,
                    "sku", sku,
                    "occurredAt", occurredAt
                )).hasNext()
            );
        }
    }
}
~~~

`true` ở ví dụ nghĩa **query trả được ít nhất một dòng relationship**, không phân biệt *vừa tạo* hay *đã tồn tại*. Nếu endpoint thiếu, `MATCH` trả 0 dòng và kết quả `false` — đó không tự động chứng minh “không tồn tại trong MongoDB nguồn”, vì Neo4j có thể chỉ là projection chưa cập nhật.

Nếu business yêu cầu **báo lỗi khi endpoint thiếu**, thay vì trả boolean, hãy kiểm tra `single()`/số kết quả và tạo exception domain phù hợp sau khi xác minh permission/source lag. Nếu graph đã có duplicate Customer nodes, `MATCH` có thể trả nhiều dòng; **điều kiện duy nhất của endpoint là trách nhiệm schema constraint**.

### 18.1. COUNT hay cờ created?

`hasNext()` là cờ “có kết quả”, không phải “đã tạo relationship mới”. Nếu cần biết query có tạo bao nhiêu node/relationship, Neo4j Driver cung cấp result summary counters; nhưng trong managed transaction và khi query match nhiều dòng, cần **đọc counters từ đúng query** và hiểu behavior với replay. Không dùng `createdAt` hoặc một boolean tự lưu lâu dài như tín hiệu “vừa tạo ở lần gọi hiện tại”.

## 19. Đồng bộ OrderPaid từ MongoDB vào Neo4j: đúng cả replay và version

Một kiến trúc phổ biến trong module này:

~~~mermaid
flowchart LR
    A["Java Order Service"] --> M[("MongoDB: authoritative Order")]
    M --> O[("MongoDB outbox")]
    O --> B["Relay / broker"]
    B --> C["Idempotent graph consumer"]
    C --> N[("Neo4j: Customer-Product graph")]
    B --> R[("Redis summary")]
    B --> D[("Cassandra timeline")]
~~~

Trong tình huống này:

- **MongoDB** quyết định trạng thái đơn và phát event sau commit.
- **Neo4j** phục vụ truy vấn quan hệ và đề xuất, có thể cập nhật trễ.
- **Redis** giữ cache trạng thái đọc nhanh nhưng không làm nguồn thanh toán.
- **Cassandra** lưu timeline phục vụ truy vấn theo khóa/partition.

**Không có distributed ACID transaction xuyên bốn kho** chỉ vì service Java dùng nhiều driver. Outbox và consumer idempotent giúp cuối cùng các projection phản ánh nguồn, nhưng còn cần metric lag và reconciliation.

### 19.1. Một event riêng cho mỗi lần mua

Giả sử event có `eventId` và khách/sản phẩm đã được đồng bộ hoặc cho phép tạo theo identity. Có thể sử dụng:

~~~cypher
MATCH (c:Customer {
  tenantId: $tenantId,
  customerId: $customerId
})
MATCH (p:Product {sku: $sku})
MERGE (e:AppliedOrderEvent {eventId: $eventId})
ON CREATE SET
  e.orderId = $orderId,
  e.tenantId = $tenantId,
  e.eventType = 'OrderPaid',
  e.aggregateVersion = $sourceVersion
WITH c, p, e
WHERE e.orderId = $orderId
  AND e.tenantId = $tenantId
  AND e.eventType = 'OrderPaid'
  AND e.aggregateVersion = $sourceVersion
MERGE (c)-[r:PURCHASED {eventId: $eventId}]->(p)
ON CREATE SET r.occurredAt = datetime($occurredAt)
RETURN e.eventId AS eventId, r.eventId AS relationEventId;
~~~

Mục đích:

1. Dùng một **receipt node** `AppliedOrderEvent(eventId)` với unique constraint, chứa identity và version của nguồn.
2. Nếu eventId đã có với payload/identity khác, điều kiện `WHERE` không thỏa → query trả 0 dòng. **Consumer phải coi 0 dòng là conflict và rollback transaction** (ví dụ gọi `single()` trong managed callback, để exception làm rollback), không ACK silently.
3. `MERGE` relationship theo eventId giữa hai endpoint đã bind; redelivery với cùng payload không tạo relationship thứ hai khi dữ liệu/constraint đúng.
4. Nếu endpoint chưa có, hai `MATCH` đầu trả 0 dòng; **consumer phải coi đó là lỗi dependency/projection lag**, không ACK thành công. Vì `MERGE receipt` nằm sau `MATCH`, nó không tạo receipt trong trường hợp endpoint thiếu.
5. Toàn query chạy trong **một transaction Neo4j**; nếu transaction rollback, receipt và relationship cùng rollback.

Đây là ví dụ minh họa một chiến lược; nó không tự giải quyết mọi trường hợp như **một event ID dùng cho nhiều product lines, conflict payload ở các field khác, thay đổi SKU, phiên bản schema hoặc GDPR delete**. Thực tế cần định nghĩa event identity cho từng effect (ví dụ `eventId + lineId`), unique constraints tương ứng và cơ chế reconciliation.

### 19.2. DDL constraint tương ứng

~~~cypher
CREATE CONSTRAINT applied_event_id IF NOT EXISTS
FOR (e:AppliedOrderEvent)
REQUIRE e.eventId IS UNIQUE;

CREATE CONSTRAINT purchase_event_id IF NOT EXISTS
FOR ()-[r:PURCHASED]-()
REQUIRE r.eventId IS UNIQUE;
~~~

Nếu `PURCHASED` của một đơn có **nhiều dòng hàng**, eventId một mình không thể unique trên mọi relationship; hãy dùng business identity ở cấp dòng hàng như `purchaseLineId` hoặc composite key. **Không làm mất relationship hợp lệ** chỉ vì chọn constraint hẹp hơn yêu cầu domain.

### 19.3. Latest-state projection phải có version guard

Nếu Neo4j có node `OrderView` chỉ lưu trạng thái mới nhất, một consumer nhận event v8 rồi event v7 sẽ có nguy cơ ghi lùi nếu dùng:

~~~cypher
// PHẢN VÍ DỤ: không ngăn event cũ đến trễ.
MERGE (o:OrderView {tenantId: $tenantId, orderId: $orderId})
SET o.status = $status,
    o.sourceVersion = $sourceVersion;
~~~

Một pattern đơn giản hơn có guard:

~~~cypher
MERGE (o:OrderView {tenantId: $tenantId, orderId: $orderId})
ON CREATE SET o.sourceVersion = -1
WITH o
WHERE o.sourceVersion < $sourceVersion
SET o.status = $status,
    o.sourceVersion = $sourceVersion
RETURN o.orderId AS orderId;
~~~

**Điều kiện version chỉ đủ nếu cả kiểm tra và ghi được thực hiện an toàn dưới concurrency.** Với hai writers cùng node, ứng dụng cần xác nhận locking/isolation của Neo4j và tránh read-modify-write race; có thể dùng locking update hoặc quy trình serialize theo aggregate. Phải kiểm thử hai events v7/v8 ghi đồng thời trên Neo4j cluster, **không mặc định một `WHERE` trước `SET` là CAS tuyệt đối**.

Ngoài ra, với `ON CREATE SET o.sourceVersion=-1`, không nên cho phép sự kiện có version âm hoặc null tùy ý. Nếu `WHERE` lọc hết dòng vì event cũ, consumer cần hiểu đây là **already superseded** chứ không phải MongoDB không có đơn.

## 20. EXPLAIN/PROFILE: MERGE phải tìm trước khi tạo

`CREATE` thường không cần tìm node đã tồn tại theo identity; `MERGE` phải **lookup** pattern. Khi graph lớn, một `MERGE` không có index/constraint phù hợp có thể quét nhiều node hoặc label, tốn CPU/DB hits.

~~~cypher
EXPLAIN
MERGE (c:Customer {
  tenantId: $tenantId,
  customerId: $customerId
})
ON CREATE SET c.createdAt = datetime($at);
~~~

`EXPLAIN` trả **kế hoạch dự kiến** mà không thực thi ghi. `PROFILE` chạy query và ghi nhận thống kê thực thi — **với CREATE/MERGE, PROFILE có thể ghi dữ liệu thật**. Không chạy `PROFILE CREATE...` hoặc `PROFILE MERGE...` trên production tùy tiện chỉ vì muốn nhìn DB hits.

### 20.1. Những operator cần quan sát

| Dấu hiệu trong plan | Câu hỏi |
|---|---|
| `NodeByLabelScan` hoặc dạng label scan | Có đang quét nhiều node cùng label để tìm business key? |
| `NodeIndexSeek` / `NodeUniqueIndexSeek` hoặc biến thể | Có dùng index/unique constraint để tìm identity? |
| `Merge` / create operator | Có phần tạo mới khi không match? |
| `Expand` / relationship matching | Có tìm relationship từ endpoint được bind? |
| `CartesianProduct` | Có join nhiều tập không liên quan/duplicate endpoints? |
| `Rows`, `DB Hits`, `Memory` | Công việc thực tế có tăng theo graph size? |

Tên operator thay đổi theo phiên bản/plan runtime. Hãy đọc **query plan đầy đủ**, input rows, indexes/constraints và lượng DB hits, không chỉ săn đúng một chuỗi operator.

### 20.2. Đừng đo một lần trong graph rỗng rồi khẳng định tối ưu

Trong graph 10 Customer nodes, label scan có thể đủ nhanh. Khi có hàng chục triệu nodes, query theo `tenantId,customerId` cần đường index tốt và constraint phù hợp. Kiểm chứng với dữ liệu phân bố đại diện, mix create/match, concurrency, cache warm/cold và p95/p99.

Khi dùng `UNWIND` hàng nghìn record, một lookup tốn nhiều DB hits **nhân lên theo mỗi row**. Compound unique constraint thường giúp lookup theo identity và giữ đúng invariant, nhưng nó cũng làm tăng chi phí index maintenance cho ghi. Cân bằng bằng benchmark thay vì chỉ thấy `NodeIndexSeek`.

## 21. Phân loại lỗi khi CREATE và MERGE

Một adapter Java cần tách **kết quả nghiệp vụ** khỏi **sự cố kỹ thuật**. `MERGE` không phải phép toán luôn thành công: conflict constraints, null trong identity, thiếu endpoint, deadlock hoặc mất kết nối đều có thể làm transaction thất bại.

| Tình huống | Dấu hiệu | Diễn giải và xử lý |
|---|---|---|
| `CREATE` trùng business key có unique constraint | Constraint validation error | Không tạo được đối tượng mới; có thể là duplicate/conflict |
| `MERGE` thiếu ID/null trong pattern | Invalid property/argument error | Dữ liệu đầu vào sai; không retry mù |
| `MERGE` theo hai unique properties trỏ tới hai nodes | Constraint conflict | Không có node duy nhất đáp ứng pattern; cần đối soát |
| `MATCH` endpoint trả 0 dòng | Query không trả kết quả | Graph chưa có endpoint/không có quyền/sai tenant/projection lag |
| `MERGE` tìm nhiều nodes do dữ liệu trùng | Nhiều dòng kết quả | Integrity issue; cần repair trước khi giả định uniqueness |
| Vi phạm relationship eventId unique | Constraint validation error | Duplicate event/identity xung đột; tra receipt |
| Deadlock hoặc transient database error | Driver exception transient | Managed transaction có thể retry theo policy |
| Network timeout sau khi gửi write | Client không xác định kết quả | **UNKNOWN_OUTCOME**; đọc lại theo business key/event ID |
| Transaction bị từ chối do quyền | Authorization error | Không retry như lỗi hạ tầng |
| Cypher syntax/runtime data type error | Client/statement/data error | Sửa query, schema hoặc payload |

### 21.1. Không làm: catch mọi lỗi rồi gọi CREATE

~~~java
// PHẢN VÍ DỤ.
try {
    ensureCustomerByMerge(...);
} catch (Exception ex) {
    createCustomerUnconditionally(...); // Càng dễ nhân đôi dữ liệu.
}
~~~

Việc `MERGE` thất bại do unique constraint, timeout hoặc permission không có nghĩa “không tồn tại, nên CREATE”. Cần phân loại lỗi, xác minh identity hiện tại, rồi chọn retry có điều kiện hoặc trả conflict.

### 21.2. Khi nào có thể trả 404?

Nếu `MATCH (c:Customer {id:$id})` không có dòng, chỉ chứng minh **không có node phù hợp ở graph theo query/permission hiện tại**. Trong hệ thống mà Neo4j là read model từ MongoDB, điều này **không chứng minh customer/order không tồn tại ở nguồn**. Có thể trả trạng thái projection pending/fallback tới nguồn hoặc 404 theo read contract, nhưng phải phân biệt rõ.

### 21.3. Khi nào trả HTTP 409/503?

- **409 Conflict** phù hợp khi ứng dụng xác định business identity bị trùng hoặc dữ liệu mâu thuẫn có thể được caller xử lý.
- **503 Service Unavailable** có thể phù hợp khi Neo4j tạm thời không thể phục vụ và request an toàn để thử lại sau.
- Nếu write timeout sau gửi có **unknown outcome**, response phải phản ánh không thể xác minh ngay, hoặc trả pending/reconciliation theo command contract; không mặc định “thất bại, cứ gửi lại CREATE”.

Không trích nguyên Neo4j connection URI, credentials, query chứa PII hoặc stack trace trong public API response.

## 22. Migrate graph từ CREATE sang MERGE an toàn

Một hệ thống đã dùng `CREATE` lâu ngày có thể có:

~~~cypher
(:Customer {tenantId:'T-01', customerId:'C-71', displayName:'An'})
(:Customer {tenantId:'T-01', customerId:'C-71', displayName:'An'})
(:Customer {tenantId:'T-02', customerId:'C-71', displayName:'Binh'})
~~~

Hai node đầu có cùng business key trong tenant T-01; node thứ ba hợp lệ vì tenant khác. Việc đổi query sang `MERGE` **không tự loại bỏ hai node trùng sẵn có**.

### 22.1. Quy trình repair có kiểm soát

1. Đóng băng hoặc điều tiết writer cũ có thể tiếp tục `CREATE` trùng.
2. Xác định **canonical identity**: ví dụ `(tenantId,customerId)`, type và quy tắc normalization.
3. Dùng query read-only để **phát hiện duplicate groups**, đánh giá quyền và dữ liệu liên kết.
4. Chọn canonical node theo tiêu chí nghiệp vụ (nguồn có thẩm quyền, version, trạng thái), không theo ID nội bộ tùy ý.
5. Migrate/relink các relationship cần giữ; bảo toàn lịch sử, constraint và quyền truy cập.
6. Đối soát số node/relationship trước–sau, lưu audit và rollback plan.
7. Chỉ tạo **uniqueness constraint** sau khi dữ liệu không còn vi phạm.
8. Triển khai query `MERGE` theo business key, theo dõi conflicts và thực thi lại verification.

Một query để **chỉ tìm** nhóm duplicate:

~~~cypher
MATCH (c:Customer)
WHERE c.tenantId IS NOT NULL
  AND c.customerId IS NOT NULL
WITH c.tenantId AS tenantId,
     c.customerId AS customerId,
     count(c) AS howMany
WHERE howMany > 1
RETURN tenantId, customerId, howMany
ORDER BY howMany DESC
LIMIT 100;
~~~

**Cảnh báo:** query này có thể phải quét nhiều node trong graph lớn. Chạy có kiểm soát ngoài giờ cao điểm nếu cần, và không tự động `DETACH DELETE` duplicate vì việc xóa còn xóa luôn relationships gắn với node, có thể làm mất lịch sử quan trọng.

### 22.2. Property khác nhau không có nghĩa được merge records mù quáng

Nếu hai Customer node cùng ID nhưng có email, trạng thái hoặc quyền khác nhau, không thể dùng `coalesce`/giá trị mới nhất theo thời gian ghi Neo4j một cách tùy tiện. Hỏi **nguồn dữ liệu có thẩm quyền** để quyết định canonical state và dựng lại graph projection khi cần. Việc sửa duplicate là một **migration dữ liệu**, không chỉ thao tác kỹ thuật chọn `MERGE`.

## 23. Hiệu năng và nguy cơ contention khi MERGE trên graph lớn

### 23.1. Một node nóng có thể là bottleneck

Nếu mọi event `VIEWED` của hàng triệu khách đều cập nhật một Product hub node với `ON MATCH SET p.viewCount = ...`, transaction contention và locking có thể tăng mạnh. Dù `MERGE` lookup nhanh nhờ index, **việc cập nhật cùng một hot node** vẫn có thể làm throughput bị giới hạn.

Các phương án:

- Lưu **event quan hệ riêng** theo event ID, tổng hợp view count bất đồng bộ theo window.
- Phân đoạn counter hoặc dùng Redis/Cassandra cho một số thống kê phù hợp, nhưng định nghĩa nguồn/độ chính xác.
- Tách thao tác “đảm bảo edge tồn tại” khỏi phép tăng thống kê không idempotent.
- Dùng bounded concurrency và batch size hợp lý cho consumer.

Đừng cố sửa lock contention bằng cách xóa unique constraints: như vậy chỉ làm dữ liệu trùng và chi phí query lớn hơn.

### 23.2. Khối lượng graph tăng theo identity đang được chọn

| Thiết kế | Số entity có thể tăng theo | Rủi ro |
|---|---|---|
| Một `INTERESTED_IN` cho mỗi cặp | Số cặp Customer–Product khác nhau | Hub Product degree lớn |
| Một `PURCHASED` cho mỗi event | Tổng số purchase events | Relationship count/retention lớn |
| Một `OrderEvent` node cho mỗi event | Tổng event count | Graph lớn, cần cleanup/rebuild policy |
| Customer theo `(tenantId,customerId)` | Tổng khách duy nhất theo tenant | Duplicate nếu thiếu constraints |
| Product chỉ theo `sku` toàn hệ | Tổng SKU global | Sai nếu SKU chỉ unique theo tenant |

Không có một cách mô hình “đúng cho mọi hệ”. Chọn theo **những traversal/truy vấn cần trả** và chi phí cập nhật, không chỉ theo việc `CREATE` hay `MERGE` dễ viết hơn.

### 23.3. Đo theo query shape

Đối với `MERGE Customer`, so sánh:

- Phần trăm **create vs match** trong workload.
- Thời gian truy vấn/transaction p50, p95, p99.
- DB hits và số hàng khi lookup, sử dụng index/constraint.
- Uniqueness conflicts, transient retries và lock waits.
- Số node/relationship tạo mới ngoài dự kiến.
- Kích thước batch, hot key, pool wait và transaction memory.

Không lấy `MERGE trả 1 row` làm bằng chứng nó đã tạo đúng một node hoặc chạy nhanh.

## 24. Kiểm thử CREATE/MERGE đúng nghĩa

Unit test chỉ mock câu query Java không chứng minh Neo4j thực thi constraints/locks. Cần integration test trên Neo4j test instance hoặc container đúng phiên bản.

### 24.1. Ma trận kiểm thử

| Test | Kỳ vọng |
|---|---|
| `CREATE Customer` hai lần không constraint | Có hai node trùng properties trong sandbox |
| `CREATE Customer` lần hai với unique constraint | Vi phạm constraint, không tạo node thứ hai |
| `MERGE Customer` hai lần tuần tự | Một identity node được dùng lại |
| 100 writer `MERGE Customer` cùng key | Unique constraint ngăn duplicate nodes |
| `MERGE` cùng ID nhưng displayName khác (displayName trong pattern) | Reproduce lỗi tạo trùng/constraint conflict |
| `MERGE` chỉ theo immutable ID + `SET displayName` | Đổi tên không tạo Customer mới |
| `MERGE` whole pattern khi hai endpoint đã có | Thấy nguy cơ tạo trùng node hoặc constraint conflict |
| `MATCH endpoints` rồi `MERGE relationship` | Không tạo endpoint mới, edge đúng khi endpoints tồn tại |
| Concurrent relationship `MERGE` với hai bound endpoints | Không tạo hai edge giống nhau trong tình huống được bảo vệ |
| Relationship `CREATE` hai lần | Có thể có hai relationships cùng type/ends |
| Hai `PURCHASED` event IDs khác nhau | Có hai edges hợp lệ nếu domain cho phép |
| Event replay cùng event ID | Không nhân effect hoặc count |
| Hai event IDs trùng nhưng payload khác | Phải báo conflict/đối soát |
| `MERGE` identity null | Error được phân loại thành invalid input |
| Hai unique constraints không thể thỏa đồng thời | Không tự gộp hai nodes khác nhau |
| Graph endpoint chưa đồng bộ từ nguồn | Không ACK nhầm event là đã xử lý |
| Event v8 đến trước v7 | Latest status không lùi về v7 |
| Neo4j callback bị retry | Không gửi email/charge tiền lần thứ hai |
| Neo4j timeout sau khi commit | UNKNOWN_OUTCOME, tra receipt trước retry |
| Constraint migration trên graph có duplicates | Thất bại/được xử lý có kiểm soát |
| PROFILE trên sandbox | Có plan/DB hits; không chạy ghi thử trên production |

### 24.2. Một ví dụ Java integration test có chủ đích

~~~java
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;

import static org.junit.jupiter.api.Assertions.assertEquals;

class CustomerMergeIntegrationTest {
    private Driver driver; // Inject từ test fixture/container.

    @Test
    void sameBusinessKeyShouldReuseNode() {
        String id = "test-C-71";
        String tenant = "test-T-01";
        try (var session = driver.session(
            SessionConfig.forDatabase("neo4j")
        )) {
            session.executeWriteWithoutResult(tx -> {
                tx.run("""
                    MERGE (c:TestCustomer {
                      tenantId: $tenant,
                      customerId: $id
                    })
                    """, Map.of("tenant", tenant, "id", id))
                    .consume();
            });
            session.executeWriteWithoutResult(tx -> {
                tx.run("""
                    MERGE (c:TestCustomer {
                      tenantId: $tenant,
                      customerId: $id
                    })
                    """, Map.of("tenant", tenant, "id", id))
                    .consume();
            });

            long count = session.executeRead(tx ->
                tx.run("""
                    MATCH (c:TestCustomer {
                      tenantId: $tenant,
                      customerId: $id
                    })
                    RETURN count(c) AS n
                    """, Map.of("tenant", tenant, "id", id))
                    .single().get("n").asLong()
            );
            assertEquals(1L, count);
        }
    }
}
~~~

Đây là **test skeleton chưa cấu hình Neo4j/Driver và chưa chạy**. Nó kiểm tra **repeated MERGE tuần tự**, không chứng minh an toàn khi concurrency; test concurrency riêng phải thêm unique constraint vào label `TestCustomer`, nhiều sessions/threads, barrier và chạy cùng key.

Để test có thể chạy lặp, cần namespace/ID ngẫu nhiên ổn định trong một test run, cleanup có chọn lọc và cơ chế isolation. Không xóa tất cả node của database chỉ vì test cần rỗng.

### 24.3. Không chỉ kiểm tra số node

Nếu toàn graph chỉ còn một Customer nhưng event replay đã cộng `views` hai lần, count node vẫn đúng mà hiệu ứng nghiệp vụ đã sai. Kiểm tra **node uniqueness, relationship uniqueness, properties, counters, version, event receipt và consumer ACK/replay**.

## 25. Bài tập thực hành: chọn CREATE, MATCH hay MERGE

**Bối cảnh:** một Learning Commerce Platform có MongoDB là nguồn đơn hàng, Redis cache tóm tắt, Cassandra lưu timeline, Neo4j lưu graph khách–sản phẩm. Sự kiện có thể giao **ít nhất một lần** và được xử lý lại khi consumer crash hoặc response bị mất. Một số tenant có chung customerId/SKU theo các quy tắc khác nhau.

### Bài A — Khách mới và khách cũ

Cho input:

~~~json
[
  {"tenantId":"T-01","customerId":"C-1","displayName":"An"},
  {"tenantId":"T-01","customerId":"C-1","displayName":"An Nguyen"},
  {"tenantId":"T-02","customerId":"C-1","displayName":"Binh"}
]
~~~

**Yêu cầu:**

1. Thiết kế identity đúng nếu customerId chỉ unique theo tenant.
2. Viết constraint composite unique.
3. Viết `MERGE` node không tạo Customer mới khi displayName đổi.
4. Nếu hai events đến sai thứ tự, đề xuất version guard/ordering để không cập nhật ngược tên.

### Bài B — Trùng khi dùng CREATE

~~~cypher
CREATE (:Product {sku:'BOOK-01',title:'Java'});
CREATE (:Product {sku:'BOOK-01',title:'Java'});
~~~

**Yêu cầu:** mô tả kết quả có/không có unique constraint `Product(sku)`. Nếu đã có hai node trùng, thay hai lệnh trên bằng `MERGE` có tự hợp nhất không? Hãy viết query read-only để kiểm tra duplicate groups.

### Bài C — MERGE toàn pattern gây tạo trùng

Graph đã có:

~~~text
(Customer C-71)        (Product BOOK-01)
          (chưa có PURCHASED relationship)
~~~

Một developer viết:

~~~cypher
MERGE (:Customer {customerId:'C-71'})
      -[:PURCHASED]->
      (:Product {sku:'BOOK-01'});
~~~

**Yêu cầu:** giải thích cơ chế tìm toàn pattern và nguy cơ khi thiếu unique constraints. Viết lại bằng `MATCH` hai đầu mút và `MERGE` quan hệ; nếu muốn tự tạo endpoint thiếu, dùng **ba MERGE tách biệt**.

### Bài D — Mỗi lượt xem hay trạng thái “đã xem”?

Khách C-71 xem BOOK-01 lúc 09:00, 09:05 và 09:30.

**Yêu cầu:** mô tả hai mô hình:

- Một cạnh `(Customer)-[:VIEWED]->(Product)` chỉ biểu diễn “đã từng xem”.
- Ba event IDs riêng, mỗi event có identity độc lập.

Với từng mô hình, chọn `CREATE` hoặc `MERGE`, chỉ rõ khóa định danh và cách xử lý replay. Nếu dùng `ON MATCH SET views=views+1`, điều gì xảy ra khi event 09:05 được gửi lại?

### Bài E — ON CREATE và ON MATCH

Viết một lệnh:

- Tìm/tạo Product theo SKU.
- Khi mới tạo đặt `createdAt` và `title`.
- Khi đã tồn tại chỉ cập nhật `title`, không ghi đè `createdAt`.
- Luôn trả `sku`.

**Yêu cầu nâng cao:** nếu sự kiện title version 8 đến sau version 9, lệnh `ON MATCH SET title` đơn thuần có đủ không? Thiết kế so sánh sourceVersion/owner.

### Bài F — Unique constraint xung đột

Graph có:

~~~text
Customer A: customerId='C-1', email='a@example.test'
Customer B: customerId='C-2', email='b@example.test'
~~~

Mỗi property customerId và email có unique constraint độc lập. Một request cố:

~~~cypher
MERGE (c:Customer {
  customerId: 'C-1',
  email: 'b@example.test'
});
~~~

**Yêu cầu:** giải thích vì sao không thể “MERGE” thành một Customer mà vẫn giữ hai constraints. Chọn canonical key; nêu cách trả business conflict và hành động đối soát thay vì bỏ constraint.

### Bài G — Java transaction callback và sự kiện lặp

Một consumer dùng:

~~~java
session.executeWrite(tx -> {
    tx.run(cypherWithMerge, parameters).consume();
    externalPaymentClient.charge(orderId);
    return null;
});
~~~

**Yêu cầu:** tìm lỗi về transaction retry và side effect. Viết lại kiến trúc sao cho payment được owner service thực hiện với idempotency key, còn Neo4j chỉ cập nhật projection từ outbox event.

### Bài H — Concurrent MERGE

100 workers cùng tạo `Customer(tenantId='T-01',customerId='C-71')` và thêm edge `INTERESTED_IN` tới Product BOOK-01.

**Yêu cầu:**

1. Đặt node uniqueness constraints phù hợp.
2. Sử dụng `MERGE` node Customer/Product và `MERGE` relationship trên **hai biến đã bind**.
3. Viết test barrier cho 100 transactions và kiểm tra count node/edge.
4. Phân loại transient lock conflict với uniqueness conflict/timeout.
5. Giải thích vì sao khóa relationship endpoint không thể thay thế unique key của Customer.

### Bài I — Event v8 đến trước v7

Sự kiện OrderPaid v8 làm graph đổi status, rồi event OrderPending v7 đến muộn.

**Yêu cầu:** thiết kế latest-state projection chỉ áp dụng phiên bản mới hơn, kiểm tra race giữa hai consumers và làm rõ Cassandra timeline có được giữ cả hai event hợp lệ không. Đừng giải quyết bằng cách đánh dấu mọi event v7 là “không tồn tại” hoặc xóa lịch sử.

### Hướng giải tham khảo

- **A:** identity `(tenantId,customerId)`, composite unique constraint. `MERGE` chỉ theo identity; `displayName` ở `SET` có guard version nếu event có thể đến trễ.
- **B:** `CREATE` luôn cố tạo node mới, constraint làm lần tạo trùng thất bại. `MERGE` không dọn dữ liệu đã trùng; phải audit/migrate.
- **C:** `MERGE` toàn pattern không tự tái sử dụng từng endpoint rời rạc. Bind endpoints bằng `MATCH` hoặc tách node `MERGE` trước.
- **D:** trạng thái “đã xem” dùng một relationship theo cặp; event log cần eventId. Increment khi `ON MATCH` bị tính hai lần nếu replay.
- **E:** `ON CREATE SET` chỉ set khi node được tạo; `ON MATCH SET` chỉ set khi khớp. Với event đến sai thứ tự, cần version guard.
- **F:** `MERGE` không tự hợp nhất Customer A/B; constraints mâu thuẫn cần trả conflict/đối soát.
- **G:** callback managed transaction có thể retry; không charge tiền bên trong. Owner xử lý thanh toán có idempotency, outbox truyền kết quả, Neo4j projector idempotent.
- **H:** unique constraints bảo vệ identity node; bound-endpoint relationship `MERGE` có locking behavior. Kiểm tra concurrency bằng Neo4j thật.
- **I:** graph latest-state phải có version gating an toàn; timeline giữ các sự kiện khác identity theo retention, không xóa lịch sử chỉ vì sự kiện mới đã đến.

## 26. Quy trình quyết định CREATE hay MERGE

~~~mermaid
flowchart TD
    A["Cần ghi dữ liệu vào Neo4j"] --> B{"Có business identity ổn định?"}
    B -- "Không" --> C["Xác định lại identity hoặc ý nghĩa mỗi event"]
    B -- "Có" --> D{"Mỗi lần gọi có phải tạo thực thể mới?"}
    D -- "Có" --> E["CREATE có identity mới; kiểm tra replay/constraint"]
    D -- "Không" --> F["MERGE theo identity ổn định"]
    F --> G{"Pattern gồm nhiều node/relationship?"}
    G -- "Có" --> H["MATCH/MERGE endpoints trước"]
    H --> I["MERGE relationship trên bound nodes"]
    G -- "Không" --> J["MERGE node"]
    I --> K["Unique constraints, version, eventId"]
    J --> K
    E --> K
    K --> L["Test concurrent writes + retries"]
~~~

**Hướng dẫn trong review code:**

1. Viết một câu **mô tả nghiệp vụ**: “một Customer duy nhất cho mỗi tenant+customerId” hay “một PurchaseEvent riêng cho mỗi eventId”.
2. Xác định **canonical identity** và viết constraint tương ứng.
3. Tách **immutable identifying properties** ra khỏi những mutable fields.
4. Chọn `CREATE` cho thực thể thực sự mới; `MERGE` cho pattern cần đảm bảo tồn tại.
5. Khi cần relationship, **bind hai endpoint** rồi mới `MERGE` cạnh; tránh whole-pattern MERGE khi muốn tái sử dụng node sẵn có.
6. Viết `ON CREATE SET` cho metadata chỉ nên gán lần đầu; `ON MATCH SET`/`SET` cho cập nhật đã qua validation/ordering.
7. Với event-driven system, bổ sung eventId, sourceVersion, transaction receipt và idempotent replay.
8. Kiểm tra Cypher plan, concurrent transactions, data migration và production rollout.

## 27. Checklist trước khi đưa CREATE/MERGE vào production

1. **Business meaning:** đang muốn “luôn tạo mới” hay “đảm bảo tồn tại”?
2. **Identity:** node/relationship có business key ổn định và rõ tenant scope?
3. **Constraints:** unique/index/existence/key constraints được tạo theo edition/version phù hợp?
4. **Legacy duplicates:** graph có sẵn nodes/relationships trùng trước migration không?
5. **MERGE pattern:** chỉ chứa immutable identity, không nhét `status`, `title`, `updatedAt` vào match key?
6. **Null validation:** mọi property trong MERGE identity đã non-null và đúng kiểu?
7. **Whole-pattern:** có đang MERGE cả path nhưng thật ra muốn tái sử dụng endpoints?
8. **Bound endpoints:** relationship MERGE được thực hiện sau MATCH/MERGE node tương ứng?
9. **Relationship identity:** một cạnh cho cặp hay một cạnh cho mỗi event; có eventId/lineId phù hợp?
10. **Direction:** hướng/type relationship có nhất quán với query domain?
11. **ON CREATE/ON MATCH:** createdAt, lastSeenAt, mutable fields được đặt đúng nhánh?
12. **Idempotency:** toàn command có side effect `SET count=count+1` hoặc external call không an toàn?
13. **Transaction:** callback Java driver có thể retry; side effect ngoài Neo4j được tách ra?
14. **Source of truth:** MongoDB/Neo4j/Redis/Cassandra được phân vai; Neo4j có thể là projection trễ?
15. **Event replay:** receipt event ID được lưu và kiểm tra payload, không ACK khi endpoint thiếu?
16. **Version:** event đến muộn không ghi lùi latest-state; concurrency guard được kiểm thử?
17. **Query performance:** `EXPLAIN`/`PROFILE` có được dùng đúng; index seek/DB hits phù hợp?
18. **Import:** UNWIND batch có size hữu hạn, deduplicate input và không tạo transaction vô hạn?
19. **Error handling:** phân biệt constraint, invalid input, not found, transient và timeout unknown outcome?
20. **Multi-tenant:** query và constraints có tenant scope, authorization không dựa chỉ trên label?
21. **Security:** dùng query parameters, allowlist cho dynamic schema, không log PII/credentials?
22. **Observability:** theo dõi create/match ratio, duplicate/conflict count, transaction retries, lag, p99?
23. **Tests:** có test concurrent MERGE node, bound relationship, replay, wrong event payload và migration?
24. **Rollback:** có kế hoạch sửa/chặn producer khi constraints hoặc query mới làm tăng lỗi?

## 28. Ghi nhớ

**`CREATE` luôn yêu cầu tạo mới** node/relationship và không kiểm tra có một pattern tương tự từ trước hay chưa; khi có unique constraint, nó có thể báo lỗi vì trùng business key. **`MERGE` tìm toàn bộ pattern rồi mới tạo nếu không có pattern phù hợp**; `MERGE` không tự hợp nhất duplicate nodes đã tồn tại và không tự coi tất cả properties là một lệnh “update”.

Với graph ứng dụng, hãy **MERGE node theo immutable business key, tạo unique constraint, rồi MATCH/MERGE relationship giữa những endpoint đã bind**. Dùng `ON CREATE SET` cho metadata chỉ có lúc tạo, `ON MATCH SET`/`SET` cho cập nhật theo quy tắc, và tránh đưa mutable properties vào identity.

Cuối cùng, **idempotency của toàn command không tự xuất hiện khi sử dụng `MERGE`**. Phép tăng count, side effect ngoài database, event replay và timeout sau commit vẫn cần eventId/receipt, version gating, transaction boundary và quy trình đối soát. Thiết kế tốt phải bảo đảm **đúng identity, đúng số node/cạnh, không mất dữ liệu lịch sử và phục hồi được khi nhiều Java writers cùng ghi hoặc broker gửi lại sự kiện**.

### Tài liệu tham khảo để đối chiếu phiên bản

- [Neo4j Cypher Manual — CREATE](https://neo4j.com/docs/cypher-manual/current/clauses/create/)
- [Neo4j Cypher Manual — MERGE](https://neo4j.com/docs/cypher-manual/current/clauses/merge/)
- [Neo4j Cypher Manual — Create constraints](https://neo4j.com/docs/cypher-manual/current/schema/constraints/create-constraints/)
- [Neo4j Java Driver Manual — Run your own transactions](https://neo4j.com/docs/java-manual/current/transactions/)
- [Neo4j Java Driver Manual — Coordinate parallel transactions and bookmarks](https://neo4j.com/docs/java-manual/current/bookmarks/)
- [Neo4j Java Driver Manual — Run queries](https://neo4j.com/docs/java-manual/current/query-simple/)
