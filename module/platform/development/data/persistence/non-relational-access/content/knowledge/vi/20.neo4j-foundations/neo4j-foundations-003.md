# Mẫu truy vấn đường đi và lựa chọn điểm bắt đầu có chỉ mục

## 1. Bài toán: đi qua graph nhưng phải biết bắt đầu từ đâu

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java học cách làm việc với các mô hình lưu trữ NoSQL: MongoDB cho document, Redis cho key-value, Cassandra cho wide-column và **Neo4j cho graph**. Bài học trong chương **Neo4j căn bản** tập trung vào hai kỹ năng gắn liền nhau:

1. Viết các **mẫu đường đi** (*path patterns*) đúng ý nghĩa nghiệp vụ bằng Cypher.
2. Chọn **điểm bắt đầu có tính chọn lọc cao, được hỗ trợ bởi chỉ mục**, rồi mới mở rộng quan hệ trên graph.

Giả sử nền tảng nội dung có hàng triệu người dùng, bài viết và chủ đề. API cần trả lời:

- “Người dùng `u-42` đang theo dõi những tác giả nào?”
- “Các bài viết về `java` do những người tôi theo dõi xuất bản là gì?”
- “Người dùng nào cách tôi nhiều nhất ba quan hệ `FOLLOWS`?”
- “Có đường giới thiệu ngắn nhất giữa hai tài khoản không?”

Một câu lệnh Cypher có thể rất ngắn:

```cypher
MATCH p = (a:User)-[:FOLLOWS*1..3]->(b:User)
RETURN p;
```

Nhưng nếu không chỉ ra `a` là ai, truy vấn có thể bắt đầu từ **rất nhiều User nodes** và mở rộng số đường đi theo bậc quan hệ. Thêm `LIMIT 10` ở cuối **không bảo đảm** hệ thống chỉ duyệt mười đường đi. Cách viết phù hợp hơn bắt đầu từ một người dùng xác định:

```cypher
MATCH (a:User {tenantId: $tenantId, userId: $userId})
MATCH p = (a)-[:FOLLOWS*1..3]->(b:User)
WHERE all(n IN nodes(p) WHERE n.tenantId = $tenantId)
RETURN b.userId AS reachableUser, min(length(p)) AS hopCount
ORDER BY hopCount ASC, reachableUser ASC
LIMIT $limit;
```

Nếu có **composite index/uniqueness constraint** trên `User(tenantId, userId)`, Neo4j có thể dùng nó để tìm nhanh một nút gốc, sau đó mở rộng các cạnh theo mẫu. Tuy nhiên, **planner quyết định kế hoạch thực thi**; muốn khẳng định đã dùng index phải kiểm tra `EXPLAIN`/`PROFILE`.

### 1.1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Đọc và viết mẫu `(node)-[:TYPE]->(node)`, chuỗi nhiều hop, đường đi có biến và bộ lọc.
2. Phân biệt đường đi cố định, độ dài biến thiên, tìm đường ngắn nhất và truy vấn kết quả duy nhất.
3. Hiểu **node index seek**, độ chọn lọc của điểm neo (*anchor*) và chi phí mở rộng quan hệ (*graph traversal*).
4. Thiết kế constraint/index hỗ trợ `MATCH` bằng khóa nghiệp vụ thay vì quét toàn graph.
5. Giới hạn độ sâu, hướng, loại quan hệ, tenant và số kết quả để tránh path explosion.
6. Dùng `EXPLAIN` và `PROFILE` để kiểm tra plan, cardinality, DB hits và operator tốn kém.
7. Thực hiện query tham số hóa bằng Neo4j Java Driver, đọc kết quả, quản lý transaction và kiểm thử.
8. Chọn graph traversal khi phù hợp, thay vì cố biến Redis/Cassandra/MongoDB thành graph engine.

## 2. Mô hình đồ thị thực hành

Graph được tạo từ **node** có label/property và **relationship** có type, hướng và property. Ví dụ:

```mermaid
flowchart LR
    U42["User u-42"] -->|FOLLOWS| U51["User u-51"]
    U51 -->|FOLLOWS| U90["User u-90"]
    U42 -->|FOLLOWS| U73["User u-73"]
    U51 -->|AUTHORED| P1["Article a-1"]
    U73 -->|AUTHORED| P2["Article a-2"]
    P1 -->|TAGGED_WITH| T["Topic java"]
    P2 -->|TAGGED_WITH| T
```

Giả định schema:

| Đối tượng | Các thuộc tính minh họa | Ý nghĩa |
|---|---|---|
| `(:User)` | `tenantId`, `userId`, `displayName`, `status` | Người dùng thuộc tenant |
| `(:Article)` | `tenantId`, `articleId`, `title`, `publishedAt` | Bài viết |
| `(:Topic)` | `tenantId`, `slug` | Chủ đề có định danh |
| `[:FOLLOWS]` | `since`, `active` | User theo dõi một User khác |
| `[:AUTHORED]` | `createdAt` | User là tác giả Article |
| `[:TAGGED_WITH]` | Có thể không cần property | Article thuộc Topic |

Một User có thể có nhiều quan hệ FOLLOWS; một Article có thể có nhiều Topic. Quyết định hướng quan hệ cần được ghi rõ: `(follower)-[:FOLLOWS]->(followed)`, không đảo chiều trong query chỉ vì thấy kết quả trống.

### 2.1. Tạo constraint cho khóa nghiệp vụ

Neo4j có uniqueness constraint và range/text/point/full-text/vector index theo những khả năng/phiên bản tương ứng. Đối với lookup bằng khóa xác định, một composite uniqueness constraint thường là nền tảng:

```cypher
CREATE CONSTRAINT user_identity IF NOT EXISTS
FOR (u:User)
REQUIRE (u.tenantId, u.userId) IS UNIQUE;

CREATE CONSTRAINT article_identity IF NOT EXISTS
FOR (a:Article)
REQUIRE (a.tenantId, a.articleId) IS UNIQUE;

CREATE CONSTRAINT topic_identity IF NOT EXISTS
FOR (t:Topic)
REQUIRE (t.tenantId, t.slug) IS UNIQUE;
```

Với Neo4j 5.x và tính năng được hỗ trợ, uniqueness constraint tạo index backing phù hợp để tìm nút theo các property khóa. **Uniqueness không đồng nghĩa mọi property bắt buộc phải có mặt**: nếu nghiệp vụ cần property tồn tại trên mọi node, hãy dùng validation tại application và cân nhắc key/existence constraint theo edition/phiên bản được cấp phép.

Đừng tạo thêm một index trùng chính xác với backing index của constraint mà không có lý do vận hành. Cần xác minh khả năng, edition, số lượng dữ liệu và quy trình tạo index của deployment thực tế.

### 2.2. Seed dữ liệu nhỏ để chạy ví dụ

Các query bên dưới minh họa dữ liệu một tenant. Chạy trên database học tập, không chạy seed trùng vào production:

```cypher
MERGE (u42:User {tenantId: 't-7', userId: 'u-42'})
SET u42.displayName = 'An', u42.status = 'ACTIVE'
MERGE (u51:User {tenantId: 't-7', userId: 'u-51'})
SET u51.displayName = 'Binh', u51.status = 'ACTIVE'
MERGE (u73:User {tenantId: 't-7', userId: 'u-73'})
SET u73.displayName = 'Chi', u73.status = 'ACTIVE'
MERGE (u90:User {tenantId: 't-7', userId: 'u-90'})
SET u90.displayName = 'Dung', u90.status = 'ACTIVE'

MERGE (u42)-[:FOLLOWS]->(u51)
MERGE (u42)-[:FOLLOWS]->(u73)
MERGE (u51)-[:FOLLOWS]->(u90);
```

Tiếp tục thêm Article/Topic:

```cypher
MATCH (u51:User {tenantId: 't-7', userId: 'u-51'})
MATCH (u73:User {tenantId: 't-7', userId: 'u-73'})
MERGE (p1:Article {tenantId: 't-7', articleId: 'a-1'})
SET p1.title = 'Neo4j cho Java', p1.publishedAt = datetime('2026-11-28T09:00:00Z')
MERGE (p2:Article {tenantId: 't-7', articleId: 'a-2'})
SET p2.title = 'Redis thực hành', p2.publishedAt = datetime('2026-11-29T09:00:00Z')
MERGE (topic:Topic {tenantId: 't-7', slug: 'java'})
MERGE (u51)-[:AUTHORED]->(p1)
MERGE (u73)-[:AUTHORED]->(p2)
MERGE (p1)-[:TAGGED_WITH]->(topic)
MERGE (p2)-[:TAGGED_WITH]->(topic);
```

Các cú pháp `MERGE` minh họa **đường tạo dữ liệu ở graph học tập**. Trong production, nếu không có uniqueness constraint thích hợp, `MERGE` có thể tạo duplicate node dưới concurrency. Nếu relationship có identity/property riêng, phải xác định tính duy nhất của relationship theo nghiệp vụ; không mặc nhiên xem một pattern MERGE phức tạp là bộ khóa toàn hệ.

## 3. Cú pháp mẫu đường đi trong Cypher

Cypher mô tả các **mẫu node và relationship**. Query engine tìm những giá trị đồ thị khớp mẫu, rồi thực hiện lọc, gom nhóm, sắp xếp và trả kết quả.

### 3.1. Một hop: đọc quan hệ có hướng

```cypher
MATCH (me:User {tenantId: $tenantId, userId: $userId})
MATCH (me)-[:FOLLOWS]->(author:User)
WHERE author.tenantId = $tenantId
RETURN author.userId AS authorId, author.displayName AS name
ORDER BY authorId;
```

Mẫu `(me)-[:FOLLOWS]->(author)` có nghĩa **me theo dõi author**, không phải author theo dõi me.

Đảo hướng:

```cypher
MATCH (me:User {tenantId: $tenantId, userId: $userId})
MATCH (follower:User)-[:FOLLOWS]->(me)
WHERE follower.tenantId = $tenantId
RETURN follower.userId AS followerId;
```

### 3.2. Quan hệ không quan tâm hướng

```cypher
MATCH (a:User {tenantId: $tenantId, userId: $userId})
MATCH (a)-[:FOLLOWS]-(neighbor:User)
WHERE neighbor.tenantId = $tenantId
RETURN DISTINCT neighbor.userId AS neighborId;
```

Không có mũi tên `->` hay `<-`, query khớp FOLLOWS theo cả hai hướng. Điều này **không làm quan hệ trong graph trở thành vô hướng**; chỉ là yêu cầu match của truy vấn. Nếu có nhiều relationships hoặc hai hướng cùng tồn tại, có thể gặp nhiều rows cho một neighbor; `DISTINCT` loại duplicate ở projection được chọn.

### 3.3. Hai hoặc nhiều hop cố định

```cypher
MATCH (me:User {tenantId: $tenantId, userId: $userId})
MATCH (me)-[:FOLLOWS]->(friend:User)-[:FOLLOWS]->(candidate:User)
WHERE friend.tenantId = $tenantId
  AND candidate.tenantId = $tenantId
  AND candidate.userId <> $userId
RETURN DISTINCT candidate.userId AS candidateId;
```

Đây là **hai hop**, không phải “bạn bè” theo nghĩa quan hệ đối xứng; nó tìm người được người tôi theo dõi tiếp tục theo dõi. Nếu một candidate được hai friend dẫn đến, query ban đầu tạo **hai path matches**. `DISTINCT` giúp chỉ trả một ID.

### 3.4. Mẫu nhiều loại quan hệ

Muốn từ User qua Article đến Topic:

```cypher
MATCH (me:User {tenantId: $tenantId, userId: $userId})
MATCH (me)-[:FOLLOWS]->(author:User)
      -[:AUTHORED]->(article:Article)
      -[:TAGGED_WITH]->(topic:Topic)
WHERE author.tenantId = $tenantId
  AND article.tenantId = $tenantId
  AND topic.tenantId = $tenantId
  AND topic.slug = $slug
RETURN DISTINCT article.articleId AS id, article.title AS title
ORDER BY id;
```

Các mối quan hệ được match **đúng thứ tự và hướng**. Đây là pattern graph đặc trưng mà một SQL join hay truy vấn bằng ID có thể mô phỏng, nhưng Neo4j cung cấp ngôn ngữ trực tiếp cho đường nối giữa các node.

### 3.5. Đặt tên một path

```cypher
MATCH (me:User {tenantId: $tenantId, userId: $userId})
MATCH path = (me)-[:FOLLOWS*1..3]->(candidate:User)
WHERE all(n IN nodes(path) WHERE n.tenantId = $tenantId)
RETURN candidate.userId AS candidateId,
       length(path) AS hops,
       [n IN nodes(path) | n.userId] AS userSequence
ORDER BY hops, candidateId
LIMIT $limit;
```

`path` là một giá trị đường đi gồm node và relationship được match. Các hàm liên quan:

| Biểu thức | Trả về | Lưu ý |
|---|---|---|
| `length(path)` | Số relationship trong path | **Không phải** số node; path 3 hop có 4 node |
| `nodes(path)` | List các node theo path | Có thể có node lặp trong một số kiểu path |
| `relationships(path)` | List relationship theo path | Phụ thuộc pattern/traversal |
| `[n IN nodes(path) \| n.userId]` | Danh sách business IDs của node | Đừng trả toàn bộ node nếu API chỉ cần ID |
| `all(n IN nodes(path) WHERE ...)` | Điều kiện mọi node trên path | Quan trọng với tenant/security, nhưng không đảm bảo được push down sớm |
| `none(r IN relationships(path) WHERE ...)` | Điều kiện không relationship nào thỏa predicate | Dùng khi cần loại quan hệ vô hiệu |

Truy vấn đường đi trả **path matches**, không tự trả duy nhất mỗi endpoint. Một endpoint có thể có nhiều path khác nhau, kể cả khác độ dài.

## 4. Lựa chọn điểm bắt đầu có chỉ mục

Với cùng một graph, khác biệt lớn về hiệu năng thường nằm ở **tập node ban đầu**. Nếu Neo4j phải xét 10 triệu User nodes rồi mở rộng từng người, số đường đi ứng viên có thể rất lớn. Nếu query tìm đúng một User bằng khóa duy nhất trước, bước traversal bắt đầu từ **một anchor nhỏ**.

### 4.1. Anti-pattern: không ràng buộc nút xuất phát

```cypher
// Phản mẫu cho API gợi ý của MỘT người dùng.
MATCH p = (u:User)-[:FOLLOWS*1..3]->(candidate:User)
WHERE candidate.status = 'ACTIVE'
RETURN candidate.userId
LIMIT 20;
```

Query trên không chỉ rõ `u`; nó mô tả **mọi User là nguồn xuất phát**. Nếu mục tiêu API chỉ là gợi ý cho người dùng `u-42`, hãy bổ sung điều kiện vào **điểm neo**.

```cypher
MATCH (source:User {tenantId: $tenantId, userId: $userId})
MATCH p = (source)-[:FOLLOWS*1..3]->(candidate:User)
WHERE candidate.tenantId = $tenantId
  AND candidate.status = 'ACTIVE'
  AND all(n IN nodes(p) WHERE n.tenantId = $tenantId)
RETURN candidate.userId AS candidateId,
       min(length(p)) AS minHops
ORDER BY minHops ASC, candidateId ASC
LIMIT $limit;
```

Neo4j có thể dùng unique backing index của `User(tenantId, userId)` để tìm một source. **Không bảo đảm tuyệt đối planner luôn bắt đầu theo thứ tự câu lệnh trong văn bản.** Cypher là ngôn ngữ khai báo; query planner chọn join order, access methods và traversal operators dựa trên metadata, thống kê, biểu thức và khả năng tối ưu.

### 4.2. Cách chỉ mục phục vụ node lookup

Ví dụ constraint:

```cypher
CREATE CONSTRAINT user_identity IF NOT EXISTS
FOR (u:User)
REQUIRE (u.tenantId, u.userId) IS UNIQUE;
```

Lookup bằng **đầy đủ các thành phần khóa**:

```cypher
MATCH (u:User {tenantId: $tenantId, userId: $userId})
RETURN u.displayName;
```

Một plan phù hợp có thể chứa operator kiểu `NodeUniqueIndexSeek` hoặc các loại index seek tương ứng. Để chứng minh cần chạy `EXPLAIN`/`PROFILE` trên server đang sử dụng, vì tên operator và cách planner chọn access path có thể khác theo phiên bản.

Nếu chỉ lọc `u.status = 'ACTIVE'`, thống kê và index hiện tại có thể khiến planner dùng `NodeByLabelScan` hoặc một index khác. Nếu phần lớn User đều ACTIVE, lọc status có **độ chọn lọc thấp**; nó không thay thế lookup ID chính xác.

### 4.3. Độ chọn lọc (*selectivity*) quan trọng hơn việc “có index”

| Predicate | Độ chọn lọc có thể có | Cách nghĩ về index |
|---|---|---|
| `tenantId = 't-7' AND userId = 'u-42'` | Rất cao nếu unique theo cặp | Điểm neo tốt cho request cá nhân |
| `tenantId = 't-7'` | Tùy số User của tenant | Tenant lớn vẫn có thể sinh rất nhiều node |
| `status = 'ACTIVE'` | Thường thấp nếu 95% active | Có index chưa chắc đáng dùng |
| `articleId = 'a-1'` kèm tenant | Rất cao nếu unique | Điểm neo tốt cho bài viết cụ thể |
| `topic.slug = 'java'` kèm tenant | Cao ở mức node Topic | Tìm Topic nhanh nhưng cạnh TAGGED_WITH có thể rất nhiều |
| `publishedAt >= $from` | Tùy khoảng thời gian | Index/range seek có thể hữu ích cho truy vấn gần đây |
| `displayName CONTAINS 'an'` | Phụ thuộc index và kiểu predicate | Không mặc định dùng được equality/range index theo cách mong muốn |

**Một index lookup rẻ không bảo đảm toàn truy vấn rẻ**. Ví dụ chỉ có một `Topic('java')`, nhưng Topic đó liên kết với năm triệu bài viết. Bắt đầu từ Topic bằng index rất nhanh; **mở rộng 5 triệu TAGGED_WITH relationships** vẫn tốn kém. Khi đó có thể tốt hơn nếu bắt đầu từ một User có 10 bài viết rồi lọc Topic.

### 4.4. Chọn neo từ đầu nào?

Truy vấn “các bài viết về Java do người tôi theo dõi viết” có ít nhất hai tập anchor hợp lý:

**Phương án A — từ người dùng cụ thể:**

```cypher
MATCH (me:User {tenantId: $tenantId, userId: $userId})
MATCH (me)-[:FOLLOWS]->(author:User)
      -[:AUTHORED]->(article:Article)
      -[:TAGGED_WITH]->(topic:Topic)
WHERE author.tenantId = $tenantId
  AND article.tenantId = $tenantId
  AND topic.tenantId = $tenantId
  AND topic.slug = $topicSlug
RETURN DISTINCT article.articleId AS articleId;
```

**Phương án B — từ chủ đề cụ thể:**

```cypher
MATCH (topic:Topic {tenantId: $tenantId, slug: $topicSlug})
MATCH (topic)<-[:TAGGED_WITH]-(article:Article)
      <-[:AUTHORED]-(author:User)
      <-[:FOLLOWS]-(me:User)
WHERE me.tenantId = $tenantId
  AND me.userId = $userId
  AND author.tenantId = $tenantId
  AND article.tenantId = $tenantId
RETURN DISTINCT article.articleId AS articleId;
```

Hai mẫu có cùng ý tưởng kết quả nhưng điều kiện lựa chọn có thể khác:

- User theo dõi 5 author, mỗi author có 10 bài → mở rộng từ User thường nhỏ.
- User theo dõi 200.000 author nhưng Topic chỉ có 20 bài → có thể mở rộng từ Topic tốt hơn.
- Topic 'java' có hàng triệu bài → index Topic không tự khiến traversal từ Topic tốt.
- Nếu một phía có tính chọn lọc rất cao, có thể neo **hai đầu** và để planner chọn chiến lược kết nối.

Đừng kết luận phương án nào tối ưu chỉ từ vị trí dòng `MATCH`. **Cypher planner có thể reorder patterns**. So sánh plan, cardinalities, query parameters và tải thật trước khi quyết định query hint.

### 4.5. INDEX HINT chỉ nên là công cụ cuối

Cypher có syntax gợi ý index theo khả năng phiên bản, ví dụ:

```cypher
MATCH (u:User)
USING INDEX u:User(tenantId, userId)
WHERE u.tenantId = $tenantId
  AND u.userId = $userId
RETURN u.userId;
```

Hint yêu cầu planner xem xét một cách dùng index có điều kiện; **không tạo index**, không làm dữ liệu có chọn lọc hơn và có thể khiến query lỗi/plan xấu nếu index không tồn tại hoặc thay đổi. Ưu tiên sửa schema/index/stats và predicate trước, chỉ dùng hint sau khi `EXPLAIN`/`PROFILE` chứng minh planner cần được hướng dẫn và đã kiểm thử phiên bản Neo4j cụ thể.

## 5. Điều kiện nào thực sự dùng được index?

Index trên node property hỗ trợ **tìm node xuất phát** hoặc giới hạn tập node ứng viên. Không có một “index đường đi ba hop” tự động bảo đảm mọi traversal ba hop là O(1).

### 5.1. Equality và composite predicate

```cypher
MATCH (u:User)
WHERE u.tenantId = $tenantId
  AND u.userId = $userId
RETURN u;
```

Với unique backing index trên cả hai property, đây là pattern lookup rõ ràng. Một query chỉ cung cấp `userId` mà thiếu tenant có thể không khai thác composite index theo cách tương đương, đồng thời vi phạm phân quyền nếu userId chỉ unique trong tenant.

Đừng thay `tenantId` bằng một String hardcode trong Java; truyền bằng parameter và kiểm tra nó lấy từ principal đã xác thực.

### 5.2. Range theo ngày hoặc số

```cypher
CREATE INDEX article_published IF NOT EXISTS
FOR (a:Article)
ON (a.tenantId, a.publishedAt);
```

Truy vấn:

```cypher
MATCH (a:Article)
WHERE a.tenantId = $tenantId
  AND a.publishedAt >= datetime($fromIso)
  AND a.publishedAt < datetime($toIso)
RETURN a.articleId, a.publishedAt
ORDER BY a.publishedAt DESC
LIMIT $limit;
```

Một range index có thể hỗ trợ các điều kiện phù hợp theo phiên bản. Tuy nhiên, nếu query vừa phải xét quan hệ `AUTHORED`/`TAGGED_WITH`, planner vẫn cần kết nối node được index với traversal. Hãy xem plan có dùng `NodeIndexSeekByRange`/operator tương đương và có bước sort tốn kém hay không.

### 5.3. Tách hàm tính toán khỏi thuộc tính được lọc khi có thể

Ví dụ:

```cypher
// Có thể khó tận dụng index trên a.publishedAt hơn.
MATCH (a:Article)
WHERE date(a.publishedAt) = date($day)
RETURN a.articleId;
```

Nếu muốn bài viết trong một ngày, có thể chuyển điều kiện thành **khoảng thời gian** được tính trước ở application:

```cypher
MATCH (a:Article)
WHERE a.tenantId = $tenantId
  AND a.publishedAt >= $startDateTime
  AND a.publishedAt < $endDateTime
RETURN a.articleId;
```

Ở đây `$startDateTime`/`$endDateTime` phải được driver truyền đúng kiểu Neo4j temporal tương thích với property (ví dụ `ZonedDateTime`), không tự đổi một timestamp sang String có thứ tự lexicographic khác. Lựa chọn này giúp predicate bám trực tiếp vào property có index; **kiểm tra kế hoạch** vì không phải mọi hàm đều khiến index bị bỏ qua trong mọi phiên bản.

### 5.4. Index không tự bảo vệ quan hệ chéo tenant

Constraint `User(tenantId, userId)` đảm bảo lookup theo tenant, nhưng graph vẫn có thể chứa:

```text
(:User {tenantId:'t-7'})-[:FOLLOWS]->(:User {tenantId:'t-8'})
```

Nếu policy không cho cross-tenant relationship, code ghi phải từ chối tạo quan hệ như vậy. Query đọc cũng phải enforce tenant cho các node trung gian/đích khi cần; **index trên node đầu không biến toàn path thành cùng tenant**.

## 6. Đường đi độ dài cố định và độ dài biến thiên

### 6.1. Một hop có cardinality dễ dự đoán hơn

```cypher
MATCH (u:User {tenantId: $tenantId, userId: $userId})
MATCH (u)-[:FOLLOWS]->(v:User)
WHERE v.tenantId = $tenantId
RETURN v.userId AS followedId
ORDER BY followedId
LIMIT $limit;
```

Nếu `u` có 50 quan hệ FOLLOWS, bước mở rộng đầu ra sẽ có số rows theo các quan hệ khớp, trước khi lọc/loại duplicate. Truy vấn có giới hạn một hop thường dễ tối ưu và quan sát hơn truy vấn nhiều hop không giới hạn.

### 6.2. Hai hoặc ba hop cố định

```cypher
MATCH (u:User {tenantId: $tenantId, userId: $userId})
MATCH (u)-[:FOLLOWS]->(a:User)
      -[:FOLLOWS]->(b:User)
WHERE a.tenantId = $tenantId AND b.tenantId = $tenantId
RETURN b.userId AS id, count(*) AS pathCount
ORDER BY pathCount DESC, id
LIMIT $limit;
```

`pathCount` đo **số đường đi hai hop** từ user gốc đến b trong phạm vi dữ liệu khớp, không phải số “bạn bè duy nhất” hay số người tin cậy tuyệt đối. Nếu có duplicate relationships hoặc nhiều đường khác nhau, count tăng theo những matches đó.

### 6.3. Đường đi độ dài biến thiên, có giới hạn

```cypher
MATCH (start:User {tenantId: $tenantId, userId: $userId})
MATCH p = (start)-[:FOLLOWS*1..3]->(target:User)
WHERE target.tenantId = $tenantId
  AND all(n IN nodes(p) WHERE n.tenantId = $tenantId)
RETURN target.userId AS id, length(p) AS hops
ORDER BY hops ASC, id ASC
LIMIT $limit;
```

Trong syntax Cypher `*1..3` của variable-length relationships:

- `1` là số hop nhỏ nhất, `3` là lớn nhất.
- `*0..3` có thể gồm đường dài 0 (source trùng target) nếu những điều kiện khác cho phép.
- `*1..` là **không có upper bound tường minh**, nguy hiểm khi graph lớn hoặc nhiều cycle.
- Hướng `->` vẫn có hiệu lực trên mọi relationship trong pattern.
- Có thể có nhiều paths cùng endpoint, kể cả path dài 2 và 3.

Neo4j/Cypher có quy tắc path uniqueness ở mức relationship trong một pattern match; với kiểu variable-length cơ bản, **không mặc nhiên cấm node xuất hiện lại** trong cùng path. Tùy version và loại quantified path pattern, chi tiết uniqueness có thể khác; khi nghiệp vụ cấm quay lại node cũ, phải đặt ràng buộc phù hợp, không suy từ `*1..3`.

### 6.4. Vòng lặp và rủi ro nổ số path

Một graph có cycles:

```text
u-42 -> u-51 -> u-90 -> u-42
```

Truy vấn `*1..3` vẫn có thể đi đến node gốc sau ba hop theo một đường không lặp relationship. Nếu không muốn trả source:

```cypher
MATCH (start:User {tenantId: $tenantId, userId: $userId})
MATCH p = (start)-[:FOLLOWS*1..3]->(other:User)
WHERE other.userId <> $userId
  AND all(n IN nodes(p) WHERE n.tenantId = $tenantId)
RETURN DISTINCT other.userId AS id;
```

Điều kiện endpoint **không ngăn** path đi qua một node rồi quay lại nó ở giữa đường. Nếu yêu cầu mỗi node xuất hiện tối đa một lần, cần áp ràng buộc cho toàn `nodes(p)`, hoặc dùng kiểu pattern/path selection được hỗ trợ với semantics đó.

Một ví dụ mô tả điều kiện kiểm tra node duy nhất:

```cypher
MATCH (start:User {tenantId: $tenantId, userId: $userId})
MATCH p = (start)-[:FOLLOWS*1..3]->(other:User)
WHERE all(n IN nodes(p) WHERE n.tenantId = $tenantId)
  AND all(n IN nodes(p)
          WHERE single(m IN nodes(p) WHERE m = n))
RETURN p
LIMIT $limit;
```

Đây là **post-filter** trên path đã được sinh và có thể tốn CPU/memory; không phải cơ chế prune các path trước khi expand trong mọi plan. Khi traversal sâu, hãy tìm hiểu quantified path patterns, inline predicates hoặc graph algorithms được phiên bản Neo4j hỗ trợ để giới hạn **trong quá trình mở rộng**, thay vì đợi sinh hàng triệu paths rồi mới lọc.

### 6.5. LIMIT không thay độ sâu tối đa

```cypher
MATCH p = (u:User)-[:FOLLOWS*]->(v:User)
RETURN p
LIMIT 10;
```

Đây là phản mẫu điển hình: không có anchor, không có upper bound, không giới hạn loại User/tenant, và có thể phải duyệt một không gian đường đi khổng lồ dù chỉ trả 10 paths. Thậm chí với anchor tốt, **bậc quan hệ trung bình** có thể khiến số path tăng nhanh theo số hop.

Ước lượng thô: nếu mỗi node có trung bình 50 cạnh theo hướng đang xét, số walk ứng viên sau 3 hop có thể cỡ `50³ = 125.000` trước khi dedup/filter; sau 5 hop có thể tới `50⁵ = 312.500.000`. Đây là minh họa **bậc tăng trưởng**, không phải công thức số path chính xác vì graph có cycle, degree skew, điều kiện và uniqueness.

**Quy tắc API:** luôn có giới hạn hops và giới hạn tài nguyên, ưu tiên anchor qua unique index, phân quyền path, kết quả tối thiểu và timeout/retry budget rõ ràng.

## 7. Tìm đường đi ngắn nhất: kết quả đúng không tự đồng nghĩa chi phí thấp

Không phải mọi query đường đi đều có cùng mục tiêu:

- **Liệt kê các path phù hợp:** muốn biết các chuỗi quan hệ cụ thể.
- **Lấy các endpoint có thể tới:** chỉ cần biết node đích nào reachable.
- **Tìm ít hop nhất:** cần đường đi có số relationship nhỏ nhất.
- **Tìm chi phí nhỏ nhất:** mỗi cạnh có trọng số khác nhau; số hop không tương đương tổng trọng số.

### 7.1. shortestPath theo số hop

Giả sử cần tìm đường liên kết ngắn nhất giữa hai User trong cùng tenant:

```cypher
MATCH (source:User {tenantId: $tenantId, userId: $fromUserId})
MATCH (target:User {tenantId: $tenantId, userId: $toUserId})
MATCH p = shortestPath((source)-[:FOLLOWS*..6]-(target))
WHERE all(n IN nodes(p) WHERE n.tenantId = $tenantId)
RETURN length(p) AS hops,
       [n IN nodes(p) | n.userId] AS route;
```

Mẫu không chỉ định hướng `-[:FOLLOWS]-`, nên xem quan hệ FOLLOWS theo **hai hướng**. Nếu business muốn chuỗi theo dõi một chiều, phải dùng `-[:FOLLOWS]->`. `*..6` giới hạn số hop tối đa 6.

Với `shortestPath`, kết quả là một shortest path theo số hop được engine tìm trong tập pattern hợp lệ. Nếu có nhiều shortest paths cùng độ dài, đừng hứa đường được trả luôn giống nhau qua mọi dữ liệu, engine plan hoặc phiên bản. API cần ổn định tuyệt đối nên định nghĩa tie-breaker hoặc cơ chế chọn đường được hỗ trợ.

### 7.2. Hai điểm đầu/cuối nên có index

Ở query trên, cả source và target đều có predicate `tenantId + userId` với unique backing index. Đây là cơ hội để planner tìm **hai endpoint cụ thể** rồi đánh giá path giữa chúng.

Ngược lại:

```cypher
// Phản mẫu nếu muốn đường giữa HAI user xác định.
MATCH p = shortestPath((a:User)-[:FOLLOWS*]-(b:User))
RETURN p
LIMIT 1;
```

Query này thiếu điều kiện giới hạn cả hai endpoint; nó có thể có không gian tìm kiếm rất lớn và semantics không phù hợp với API. Cần giới hạn độ sâu và xác định đầu/cuối.

### 7.3. Điều kiện trên toàn path có thể làm tìm shortest path khó hơn

Khi bổ sung điều kiện như:

```cypher
WHERE all(n IN nodes(p) WHERE n.tenantId = $tenantId)
  AND all(r IN relationships(p) WHERE r.active = true)
```

query planner phải xét xem predicate nào có thể được kiểm tra **trong lúc tìm đường**, predicate nào chỉ kiểm tra khi đã có path. Một số cấu hình shortest-path có thể phải sử dụng chiến lược tìm kiếm tốn kém hơn hoặc fallback khi điều kiện không thể được xử lý hiệu quả.

**Điểm bảo mật:** không loại bỏ tenant/authorization checks để “ép shortest path chạy nhanh”. Nếu chi phí quá cao, cần thay đổi mô hình lưu/quan hệ, dùng inline predicates/path search syntax phù hợp phiên bản, hoặc giới hạn search/reject request. Không trả path xuyên tenant rồi chỉ ẩn ID trong response; graph traversal đó vẫn có thể tiết lộ khả năng kết nối.

### 7.4. Một shortest path và tất cả shortest paths khác nhau

Cypher có những cơ chế như `shortestPath` và `allShortestPaths` (cùng các cú pháp path-selection mới ở phiên bản tương ứng). Nếu có một nghìn shortest paths cùng độ dài giữa hai node, trả **tất cả** có thể tốn bộ nhớ/network đáng kể. Cần xác định đúng nhu cầu:

| Yêu cầu | Dạng giải pháp cần xem xét |
|---|---|
| Chỉ cần một tuyến ít hop | Một shortest path với upper bound |
| Cần biết độ dài tối thiểu | Trả `length(p)`, không nhất thiết trả toàn path |
| Cần mọi tuyến ít hop | All-shortest-path query kèm tài nguyên/kết quả có giới hạn |
| Cần tuyến có **tổng trọng số nhỏ nhất** | Thuật toán weighted shortest path phù hợp, không chỉ `shortestPath` theo hop |
| Cần top-k tuyến có ràng buộc phức tạp | Xác định rõ thuật toán, path uniqueness, bound và cost |

### 7.5. Đường “ít hop” không phải “rẻ nhất”

Ví dụ graph vận chuyển:

```text
A --cost:100--> B
A --cost:10--> C --cost:10--> B
```

Ít hop nhất từ A đến B là một cạnh, chi phí 100. Đường hai cạnh qua C có tổng chi phí 20. Nếu yêu cầu **đường chi phí thấp nhất**, phải sử dụng thuật toán trọng số, chẳng hạn khả năng phù hợp của **Neo4j Graph Data Science (GDS)**/Dijkstra khi được cài đặt và có quyền sử dụng, hoặc một cơ chế khác có semantics tương ứng.

**GDS không phải tính năng có thể giả định tồn tại trong mọi Neo4j deployment.** Nó có cấu hình, graph projection, version, memory và quyền riêng. Không viết `shortestPath` theo hop rồi đặt nhãn kết quả “tuyến rẻ nhất”.

## 8. Giới hạn tập đường đi và loại bỏ duplicate đúng chỗ

Truy vấn traversal có thể tạo **nhiều hàng cho cùng một node đích**. Điều này ảnh hưởng cả tính đúng và chi phí.

### 8.1. DISTINCT endpoint khác DISTINCT path

```cypher
MATCH (me:User {tenantId: $tenantId, userId: $userId})
MATCH p = (me)-[:FOLLOWS*1..3]->(other:User)
WHERE all(n IN nodes(p) WHERE n.tenantId = $tenantId)
RETURN DISTINCT other.userId AS id;
```

Trả một row cho mỗi ID khác nhau, dù có nhiều paths tới cùng endpoint.

Trong khi đó:

```cypher
MATCH (me:User {tenantId: $tenantId, userId: $userId})
MATCH p = (me)-[:FOLLOWS*1..3]->(other:User)
WHERE all(n IN nodes(p) WHERE n.tenantId = $tenantId)
RETURN DISTINCT p;
```

trả các **path values khác nhau**, không có nghĩa mỗi endpoint duy nhất. Đừng dùng `DISTINCT p` khi API chỉ cần các ID gợi ý; nó có thể giữ nhiều cấu trúc path trong bộ nhớ.

### 8.2. Tính số hop tối thiểu cho từng endpoint

```cypher
MATCH (me:User {tenantId: $tenantId, userId: $userId})
MATCH p = (me)-[:FOLLOWS*1..3]->(other:User)
WHERE other.userId <> $userId
  AND all(n IN nodes(p) WHERE n.tenantId = $tenantId)
RETURN other.userId AS id,
       min(length(p)) AS hops
ORDER BY hops ASC, id ASC
LIMIT $limit;
```

`min(length(p))` giúp gom các đường đi tới cùng endpoint thành số hop tối thiểu **trong tập path đã match**. Dù kết quả gọn, engine vẫn có thể phải tìm và group **rất nhiều paths** trước khi `LIMIT`; không được coi aggregation là thuật toán BFS tối ưu cho mọi graph.

### 8.3. Đếm đường đi hay đếm node?

```cypher
MATCH (start:User {tenantId: $tenantId, userId: $userId})
MATCH p = (start)-[:FOLLOWS*2..2]->(other:User)
WHERE all(n IN nodes(p) WHERE n.tenantId = $tenantId)
RETURN count(p) AS numberOfPaths,
       count(DISTINCT other) AS uniqueEndpoints;
```

Hai giá trị có thể khác nhau rất lớn: hai friend có thể cùng theo dõi một người, tạo hai paths nhưng một endpoint.

### 8.4. Một số bộ lọc nên nằm gần bước mở rộng

Nếu relationship chỉ có hiệu lực khi `active = true`, mẫu hai hop có thể ràng buộc trực tiếp property của relationship:

```cypher
MATCH (me:User {tenantId: $tenantId, userId: $userId})
MATCH (me)-[r1:FOLLOWS {active: true}]->(a:User)
      -[r2:FOLLOWS {active: true}]->(b:User)
WHERE a.tenantId = $tenantId
  AND b.tenantId = $tenantId
RETURN DISTINCT b.userId;
```

So với match mọi relationship rồi lọc, đây là cách biểu đạt rõ nghiệp vụ. **Không khẳng định Neo4j luôn push down filter sớm**; hãy dùng `PROFILE` để quan sát số candidate relationships/rows trước và sau filter.

### 8.5. Thuộc tính relationship và tenant isolation

Nếu relationship có `active/since/weight`, query có thể sử dụng:

```cypher
MATCH (me:User {tenantId: $tenantId, userId: $userId})
MATCH (me)-[r:FOLLOWS]->(author:User)
WHERE author.tenantId = $tenantId
  AND coalesce(r.active, false) = true
  AND r.since >= datetime($sinceIso)
RETURN author.userId AS authorId, r.since AS followedSince;
```

Đừng mặc định index trên relationship property sẽ được dùng **khi mở rộng từ node đã biết**; plan có thể chọn traversal qua adjacency rồi filter relationship. Nếu yêu cầu là tìm mọi relationships theo một property rất chọn lọc, Neo4j có khả năng relationship property indexes theo phiên bản, nhưng cần xem plan và hướng truy vấn thực tế.

## 9. Đọc execution plan bằng EXPLAIN và PROFILE

Đối với truy vấn graph, **chỉ mục tốt trên node gốc** và **số nhánh mở rộng hợp lý** là hai mục tiêu khác nhau. Cypher query planner đưa ra execution plan với các operators nối tiếp/ghép nhau.

### 9.1. EXPLAIN không thực thi query

```cypher
EXPLAIN
MATCH (u:User {tenantId: $tenantId, userId: $userId})
MATCH (u)-[:FOLLOWS]->(v:User)
WHERE v.tenantId = $tenantId
RETURN v.userId;
```

`EXPLAIN` cho biết kế hoạch được dự kiến (operators, estimated rows, access path) **không thực thi truy vấn dữ liệu**. Phù hợp để so sánh cách Neo4j dự định thực hiện các mẫu và index.

### 9.2. PROFILE thực thi và thu thập số liệu

```cypher
PROFILE
MATCH (u:User {tenantId: $tenantId, userId: $userId})
MATCH (u)-[:FOLLOWS*1..3]->(v:User)
WHERE v.tenantId = $tenantId
RETURN DISTINCT v.userId
LIMIT $limit;
```

`PROFILE` **thực thi query** và bổ sung các số liệu như DB hits, rows/cardinality thực tế và operators tùy runtime/phiên bản. Nếu `PROFILE` một lệnh `CREATE`/`DELETE`, dữ liệu có thể bị thay đổi; chỉ chạy read query được cấp quyền trong môi trường phù hợp, giới hạn tài nguyên của truy vấn nặng.

### 9.3. Những operator nên nhận diện

| Operator/nhóm operator (tên có thể khác theo phiên bản) | Gợi ý ý nghĩa | Câu hỏi kiểm tra |
|---|---|---|
| `NodeUniqueIndexSeek` | Lookup bằng unique-backed index | Đã tìm đúng anchor duy nhất chưa? |
| `NodeIndexSeek`/`NodeIndexSeekByRange` | Lookup/range filter bằng index | Predicate có dùng được index thích hợp không? |
| `NodeByLabelScan`/`AllNodesScan` | Duyệt node theo label/tất cả | Vì sao phải quét nhiều node thay vì index seek? |
| `Expand(All)` | Mở rộng relationship đến node mới | Mỗi row đầu vào tạo bao nhiêu rows đầu ra? |
| `Expand(Into)` | Kiểm tra quan hệ giữa các node đã biết | Có thể neo cả hai đầu rồi kiểm tra edge không? |
| `VarLengthExpand(...)` | Mở rộng relationship độ dài biến thiên | Upper bound và branching factor đã đủ nhỏ chưa? |
| `Filter` | Loại rows không đạt điều kiện | Filter xuất hiện muộn sau bao nhiêu rows? |
| `CartesianProduct` | Ghép các tập không có quan hệ join | Có vô tình tạo tích Descartes không? |
| `Sort`/`Top` | Sắp xếp/giữ top kết quả | Có cần sort toàn bộ tập rất lớn không? |
| `Eager`/`Aggregation` | Materialize/group dữ liệu trong một số plan | Có dùng nhiều memory hoặc đợi upstream xong không? |
| `ProduceResults` | Trả kết quả ra client | Output nhỏ có che giấu nhiều intermediate rows không? |

Mỗi runtime Neo4j có thể hiển thị operators khác, chẳng hạn parallel runtimes hoặc pipeline variants. Mục tiêu là **đọc luồng rows**, không thuộc lòng một tập tên cố định.

### 9.4. Ví dụ đánh giá plan định tính

Một plan phù hợp có thể trông như:

```text
ProduceResults
  Top / Sort
    Distinct / Aggregation
      Filter tenant/status
        VarLengthExpand(FOLLOWS, 1..3)
          NodeUniqueIndexSeek(User tenantId+userId)
```

Nhìn thấy `NodeUniqueIndexSeek` là tích cực, nhưng nếu `VarLengthExpand` tạo 5 triệu rows rồi `Distinct` trả 20, query vẫn có thể chậm. Cần kiểm tra **DB hits**, rows từng bước, memory và thời gian tổng.

Ngược lại, một query chỉ có vài trăm node có thể chạy tốt với `NodeByLabelScan`; tạo index cho mọi property chưa chắc cải thiện tổng latency. Quyết định tối ưu hóa phải dựa trên **workload và dữ liệu thực**, không phải quy tắc “plan có scan là luôn sai”.

### 9.5. Làm sao giảm cardinality?

Ưu tiên theo thứ tự thực tế:

1. **Anchor:** lookup node có business key hoặc predicate rất chọn lọc.
2. **Hướng:** chỉ traverse đúng chiều relationship mà nghiệp vụ cần.
3. **Loại relationship:** dùng `:FOLLOWS` thay vì match bất kỳ relationship.
4. **Hop bound:** giữ `*1..3` thay vì `*` không giới hạn.
5. **Filter:** giới hạn tenant, trạng thái, thời gian, relationship property bằng predicate có cơ hội áp sớm.
6. **Projection:** chỉ trả ID/field cần thiết, không trả nguyên `p` nếu UI chỉ cần endpoint.
7. **Aggregation:** tránh `collect(p)` không giới hạn hoặc trả toàn bộ graph dưới dạng JSON.
8. **Rethink query:** nếu phải đi 8–10 hop trên graph rất lớn, xem xét precompute, cache/read model hoặc một thuật toán graph chuyên dụng.

**Không loại bỏ điều kiện phân quyền để đạt hiệu năng**. Nếu filter bảo mật không được áp sớm, thiết kế lại mô hình graph và đường truy cập phù hợp, không trả dữ liệu xuyên tenant rồi lọc ở frontend.

## 10. Sắp xếp, phân trang và tính ổn định của kết quả đường đi

API hiếm khi nên trả hàng triệu path values. Kể cả khi chỉ trả endpoint, cần xác định rõ **thứ tự** và **điều gì xảy ra khi graph thay đổi giữa các trang**.

### 10.1. ORDER BY trên khóa ổn định

Nếu yêu cầu “gợi ý người dùng theo số hop tăng dần”, query:

```cypher
MATCH (me:User {tenantId: $tenantId, userId: $userId})
MATCH p = (me)-[:FOLLOWS*1..3]->(other:User)
WHERE other.userId <> $userId
  AND all(n IN nodes(p) WHERE n.tenantId = $tenantId)
RETURN other.userId AS candidateId,
       min(length(p)) AS minHops
ORDER BY minHops ASC, candidateId ASC
LIMIT $limit;
```

`candidateId` là **tie-breaker** khi nhiều candidates cùng số hop. Nếu `userId` chỉ unique trong một tenant, query đã cố định tenant; trong một tập nhiều tenant, thứ tự và uniqueness phải gồm tenant key.

Không chỉ `ORDER BY minHops` rồi giả định những hàng có cùng số hop sẽ luôn xuất hiện cùng thứ tự. Một plan khác, index khác hoặc dữ liệu mới có thể đổi thứ tự trong nhóm tie.

### 10.2. SKIP/LIMIT có giới hạn nhưng bị dịch trang

```cypher
MATCH (me:User {tenantId: $tenantId, userId: $userId})
MATCH (me)-[:FOLLOWS]->(other:User)
WHERE other.tenantId = $tenantId
RETURN other.userId AS id
ORDER BY id
SKIP $offset
LIMIT $limit;
```

`SKIP`/`LIMIT` phù hợp cho dataset nhỏ hoặc màn hình tương tác đơn giản, nhưng:

- Deep offset có thể buộc engine xử lý/bỏ qua nhiều rows.
- Trong lúc client đọc trang 1 rồi trang 2, quan hệ FOLLOWS có thể được thêm/xóa.
- Một candidate mới đứng trước ranh giới trang có thể khiến trang sau **lặp** hoặc **bỏ sót** candidate.

**ORDER BY ổn định chỉ tạo thứ tự xác định cho một snapshot truy vấn**, không tự cố định một phiên bản graph xuyên nhiều request HTTP.

### 10.3. Keyset pagination cho đầu ra đã được sắp xếp

Khi danh sách endpoint được sắp theo khóa ổn định, một chiến lược là giữ tuple cuối của trang trước:

```cypher
MATCH (me:User {tenantId: $tenantId, userId: $userId})
MATCH p = (me)-[:FOLLOWS*1..3]->(other:User)
WHERE other.userId <> $userId
  AND all(n IN nodes(p) WHERE n.tenantId = $tenantId)
WITH other.userId AS id, min(length(p)) AS hops
WHERE $afterHops IS NULL
   OR hops > $afterHops
   OR (hops = $afterHops AND id > $afterId)
RETURN id, hops
ORDER BY hops ASC, id ASC
LIMIT $pageSize;
```

Ở trang đầu, `afterHops` có thể null; các trang tiếp theo truyền tuple `(hops, id)` đã được trả. Cần validate cursor thuộc **cùng tenant/source/filter**, giới hạn `pageSize` và bảo vệ cursor khỏi bị chỉnh sửa. Tuy nhiên:

- Một relationship mới có thể làm `hops` của candidate thay đổi giữa các trang.
- Node/relationship bị xóa có thể làm endpoint biến mất.
- Query vẫn có thể phải sinh và aggregate nhiều paths trước khi áp dụng keyset trên kết quả.
- Keyset làm rõ vị trí theo **thứ tự**, không tạo snapshot bất biến qua nhiều request.

Nếu sản phẩm cần một tập kết quả cố định để export/report, nên cân nhắc **materialize danh sách/cursor trên server với thời hạn phù hợp**, hoặc một cơ chế snapshot/versioning được thiết kế rõ. Không mở transaction Neo4j kéo dài qua nhiều phút chỉ để giữ một HTTP pagination session.

### 10.4. Path value không phải hợp đồng API lý tưởng

Trả:

```cypher
RETURN p
```

có thể gửi nhiều node/relationship properties, bao gồm trường nội bộ hoặc nhạy cảm. Với API công khai, thường nên trả:

```cypher
RETURN [n IN nodes(p) | n.userId] AS userIds,
       length(p) AS hopCount
```

hoặc chỉ `candidateId/hopCount`. Projection càng nhỏ, dữ liệu qua mạng và công việc deserialize trong Java càng ít. Nhưng projection nhỏ **không cứu được** traversal tạo hàng triệu rows trung gian; cần phối hợp tối ưu cả query plan.

## 11. Dùng Neo4j Java Driver để truy vấn từ anchor có index

Neo4j Java Driver (ví dụ dòng 5.x có các API tương ứng) cung cấp `Driver`, `Session`, transaction functions và parameterized Cypher. Driver giao tiếp theo protocol **Bolt** với topology được cấu hình; ứng dụng thường quản lý **một Driver lâu dài** và tạo Session ngắn hạn theo unit of work.

### 11.1. Cài đặt và vòng đời

Một ứng dụng Spring Boot có thể được framework quản lý Driver, nhưng ở mức Java Driver thuần, mô hình logic:

```java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;

// URI, username, secret phải lấy từ cấu hình an toàn,
// không hardcode trong source hoặc log.
Driver driver = GraphDatabase.driver(
    neo4jUri, AuthTokens.basic(neo4jUsername, neo4jSecret));

// Tại shutdown của ứng dụng:
driver.close();
```

Những biến cấu hình đã được đưa vào code từ môi trường được cấp quyền. Không tạo một `Driver` mới cho từng query. `Driver` có pooling/thread-safety theo contract của driver; còn `Session` là ngữ cảnh làm việc **không nên dùng đồng thời từ nhiều thread**.

### 11.2. Java record cho kết quả gọn

```java
record ReachableUser(String userId, long hops) {}
```

Một service trả danh sách người dùng cách tối đa ba hop, giữ anchor theo index:

```java
import java.util.List;
import java.util.Map;
import java.util.Objects;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Result;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

final class UserGraphQueries {
    private static final String REACHABLE_USERS = """
        MATCH (start:User {
            tenantId: $tenantId,
            userId: $userId
        })
        MATCH p = (start)-[:FOLLOWS*1..3]->(other:User)
        WHERE other.userId <> $userId
          AND all(n IN nodes(p) WHERE n.tenantId = $tenantId)
        RETURN other.userId AS id,
               min(length(p)) AS hops
        ORDER BY hops ASC, id ASC
        LIMIT $limit
        """;

    private final Driver driver;
    private final String databaseName;

    UserGraphQueries(Driver driver, String databaseName) {
        this.driver = Objects.requireNonNull(driver);
        this.databaseName = Objects.requireNonNull(databaseName);
    }

    List<ReachableUser> findReachable(
            String tenantId, String userId, int limit) {
        if (tenantId == null || tenantId.isBlank()
                || userId == null || userId.isBlank()
                || limit < 1 || limit > 100) {
            throw new IllegalArgumentException("Invalid graph query");
        }

        try (Session session = driver.session(
                SessionConfig.forDatabase(databaseName))) {
            return session.executeRead(tx -> {
                Result result = tx.run(
                    REACHABLE_USERS,
                    Map.of(
                        "tenantId", tenantId,
                        "userId", userId,
                        "limit", limit));

                // Tiêu thụ Result trong cùng transaction callback.
                return result.list(record ->
                    new ReachableUser(
                        record.get("id").asString(),
                        record.get("hops").asLong()));
            });
        }
    }
}
```

**Tại sao cách này đáng học?**

- `SessionConfig.forDatabase(databaseName)` chỉ rõ database thay vì phụ thuộc cấu hình mặc định khi có nhiều database.
- `executeRead` dùng transaction function cho read query; driver có thể retry callback khi transient error theo cơ chế của nó.
- `tx.run(query, Map.of(...))` truyền **parameters**, không nối chuỗi user input vào Cypher.
- Result được **tiêu thụ bên trong transaction callback** qua `result.list(...)`; tránh trả một `Result` còn lazy rồi đóng Session trước khi caller đọc.
- Trả DTO gồm hai trường, không trả node/path raw và không expose properties ngoài hợp đồng.
- Query vẫn có upper bound ba hop, filter tenant, giới hạn số rows output và tie-breaker.

Đây là ví dụ **đọc**. Phải kiểm tra quyền tenant/user ở tầng service trước khi gọi, vì chỉ nhìn tên tenant trong query không tự chứng minh caller được phép truy cập dữ liệu đó.

### 11.3. Đọc path khi thực sự cần tuyến

```java
import org.neo4j.driver.Record;
import org.neo4j.driver.types.Path;
import org.neo4j.driver.types.Node;
import java.util.ArrayList;
import java.util.List;

static List<String> userSequence(Record record) {
    Path path = record.get("path").asPath();
    List<String> ids = new ArrayList<>();
    for (Node node : path.nodes()) {
        ids.add(node.get("userId").asString());
    }
    return ids;
}
```

Ví dụ yêu cầu query `RETURN p AS path` và mọi node trong path có property `userId`. **Không áp dụng mù** cho path chứa Article/Topic; nếu có loại node khác, cần xử lý label/property hoặc xây projection riêng ngay trong Cypher.

### 11.4. Transaction callback có thể được gọi lại

Read transaction function có thể được driver retry khi gặp lỗi tạm thời phù hợp. Do đó:

- Callback nên **thuần theo mục đích đọc**, không gửi email, ghi analytics không idempotent hoặc tạo external side effect.
- Không dùng `executeRead` rồi chạy `CREATE/DELETE` chỉ vì code vẫn biên dịch; chọn read/write transaction function theo đúng loại thao tác.
- Nếu sử dụng streaming, reactive hoặc async APIs, phải quản lý result/session lifecycle theo **kiểu API được chọn**, không trộn blocking và reactive một cách ngẫu nhiên.
- Không coi một HTTP timeout là bằng chứng query server chưa chạy hoặc một write transaction chưa commit.

### 11.5. Giới hạn thời gian transaction

Khi query có nguy cơ traversal tốn kém, Java driver có thể truyền transaction config theo API được hỗ trợ:

```java
import java.time.Duration;
import org.neo4j.driver.TransactionConfig;

TransactionConfig config = TransactionConfig.builder()
    .withTimeout(Duration.ofSeconds(3))
    .build();

// Ví dụ gọi transaction function với timeout ở mức transaction:
// session.executeRead(tx -> { ... }, config);
```

Timeout là **hàng rào tài nguyên**, không phải giấy phép chạy query không giới hạn. Cũng cần giới hạn hops, output, đồng thời phía application có overall request budget, concurrency control và rate limiting. Một query quá phức tạp có thể vẫn tiêu tốn nhiều tài nguyên trước khi timeout được áp dụng.

## 12. Parameterization, Cypher plan cache và dynamic query

Neo4j dùng query planner và có thể tái sử dụng kế hoạch phù hợp. Query được tham số hóa thường có lợi:

```cypher
MATCH (u:User {tenantId: $tenantId, userId: $userId})
RETURN u.displayName;
```

Java truyền `tenantId/userId` qua parameters. **Không** tạo chuỗi:

```java
// PHẢN MẪU: userId có thể chứa Cypher syntax.
String query = "MATCH (u:User {userId: '" + userId +
    "'}) RETURN u";
```

Việc nối chuỗi gây nguy cơ injection, khó tái sử dụng query plan và làm input validation phức tạp.

### 12.1. Không parameterize label/type bằng cách thay tên biến thông thường

Các biểu diễn dynamic label/relationship type phụ thuộc phiên bản Cypher/Neo4j. Đừng giả định:

```cypher
// Không phải pattern parameter substitution truyền thống.
MATCH (n:$label)-[:$type]->(m)
RETURN m;
```

có thể chạy như `$userId` bình thường. Với một API chỉ hỗ trợ vài loại path được phép, cách đơn giản và an toàn là **chọn từ một tập query templates đã được kiểm soát**:

```java
enum TraversalKind {
    FOLLOWING,
    AUTHORED_ARTICLES
}

static String queryFor(TraversalKind kind) {
    return switch (kind) {
        case FOLLOWING -> """
            MATCH (u:User {tenantId:$tenantId,userId:$userId})
            MATCH (u)-[:FOLLOWS]->(v:User)
            WHERE v.tenantId=$tenantId
            RETURN v.userId AS id
            """;
        case AUTHORED_ARTICLES -> """
            MATCH (u:User {tenantId:$tenantId,userId:$userId})
            MATCH (u)-[:AUTHORED]->(a:Article)
            WHERE a.tenantId=$tenantId
            RETURN a.articleId AS id
            """;
    };
}
```

Nếu Neo4j phiên bản đang dùng hỗ trợ dynamic labels/types syntax đặc thù, cần kiểm tra tài liệu và plan của phiên bản đó. Dù có dynamic syntax, vẫn phải **allowlist giá trị** theo quyền người gọi; một query engine không tự thực thi authorization ở tầng nghiệp vụ.

### 12.2. Hop count do người dùng cung cấp

Không đưa trực tiếp một số `maxHops` do user nhập vào raw Cypher syntax bằng nối chuỗi:

```java
// KHÔNG làm khi maxHops đến từ input chưa kiểm soát.
String query = "MATCH p=(u)-[:FOLLOWS*1.." +
    maxHops + "]->(v) RETURN p";
```

Các phiên bản Cypher có khả năng biểu diễn variable-length/quantified patterns khác nhau. Trong một API căn bản, có thể chọn vài query templates với bounds cố định như `1..2`, `1..3`; kiểm tra `maxHops` theo allowlist 1–3 hoặc 1–4 và giới hạn query timeout. Không nhận con số 500 để “tìm tối đa 500 hop” chỉ vì Java parse được integer.

### 12.3. Database name, URI và ACL không phải parameter Cypher

Session database routing, Bolt URI, credentials và tenant authorization nằm **ngoài** parameter map của Cypher. Không lấy database name tùy ý từ query parameter HTTP nếu điều đó cho phép người dùng chọn database ngoài phạm vi được cấp. Sử dụng connection identity, role/privilege và application-level authorization để ngăn cross-tenant access.

## 13. Supernode, degree skew và mô hình hóa hướng truy vấn

Không phải mọi node có cùng loại đều có bậc quan hệ tương đương. Một user bình thường có 20 người theo dõi, còn tài khoản nổi tiếng có 10 triệu follower. Tính chất này gọi là **degree skew** và ảnh hưởng lớn tới traversal.

### 13.1. Từ neo được index tới supernode

```cypher
MATCH (celebrity:User {tenantId: $tenantId, userId: $celebrityId})
MATCH (follower:User)-[:FOLLOWS]->(celebrity)
WHERE follower.tenantId = $tenantId
RETURN follower.userId
LIMIT 20;
```

Constraint/index giúp tìm celebrity nhanh, nhưng để liệt kê follower có thể phải xét **rất nhiều quan hệ inbound**. `LIMIT` có thể giúp giới hạn output trong một số execution plans, nhưng không chứng minh toàn bộ query chi phí nhỏ nếu cần thêm sort/filter hoặc planner lựa chọn phương án khác.

Nếu API cần “20 follower mới nhất”, phải có dữ liệu thời gian và cách sắp xếp:

```cypher
MATCH (celebrity:User {tenantId: $tenantId, userId: $celebrityId})
MATCH (follower:User)-[follow:FOLLOWS]->(celebrity)
WHERE follower.tenantId = $tenantId
  AND follow.since IS NOT NULL
RETURN follower.userId AS followerId, follow.since AS since
ORDER BY since DESC, followerId ASC
LIMIT $limit;
```

Nếu celebrity có hàng triệu inbound relationships, thao tác sort trên những quan hệ mở rộng có thể tốn kém. **Một index của User.tenantId/userId không tự tạo thứ tự theo follow.since trên adjacency list.** Có thể cần read model chuyên dụng cho followers mới nhất, bucket theo thời gian hoặc truy vấn từ một điểm neo khác, tùy workload.

### 13.2. Hướng quan hệ là một phần của thiết kế

Với `(:User)-[:FOLLOWS]->(:User)`:

- “Tôi đang theo dõi ai?” → mở rộng **outgoing** từ tôi.
- “Ai theo dõi tôi?” → mở rộng **incoming** vào tôi.
- “Kết nối bất kỳ chiều?” → mẫu không hướng, có thể mở rộng nhiều hơn.

Không bỏ hướng để “query tổng quát hơn” nếu business chỉ cần một chiều. Việc dùng `-[:FOLLOWS]-` có thể tăng không gian match đáng kể và thay đổi semantics.

### 13.3. Cắt nhỏ quan hệ có thực sự giúp không?

Có thể mô hình hóa nhiều mối quan hệ qua node trung gian hoặc bucket:

```text
(:User)-[:OWNS_FOLLOW_BUCKET]->(:FollowBucket)
(:FollowBucket)-[:CONTAINS]->(:User)
```

Nhưng điều đó **tăng số hop** và có thể làm query phức tạp hơn. Không phải cứ gặp supernode là phải thêm bucket. Hãy đo:

1. Các query nào thực sự chậm (inbound, outbound, filter theo time?).
2. Bậc quan hệ phân bố thế nào (p50, p95, p99, max).
3. Có yêu cầu sắp xếp/pagination ổn định không?
4. Có thể dùng read model/materialized view riêng thay vì thay graph model cốt lõi không?
5. Mức đồng bộ dữ liệu dẫn xuất có thể chấp nhận là bao lâu?

Điểm neo có chỉ mục **là điều kiện cần trong nhiều query**, nhưng đối với supernode, phải quản lý cả **số lượng quan hệ được expand**.

### 13.4. Cartesian product không chủ ý

Một câu query:

```cypher
MATCH (u:User {tenantId: $tenantId})
MATCH (t:Topic {tenantId: $tenantId})
RETURN u.userId, t.slug
LIMIT 20;
```

Nếu không có quan hệ/join predicate ràng buộc hai tập, logic là **tích Descartes** các User và Topic trong tenant. Với 100.000 User và 1.000 Topic, tập ứng viên có thể lên tới 100 triệu cặp trước khi áp các bước khác.

Nếu mục tiêu là bài viết của người dùng được gắn topic, viết relationship pattern rõ:

```cypher
MATCH (u:User {tenantId: $tenantId, userId: $userId})
MATCH (u)-[:AUTHORED]->(a:Article)
      -[:TAGGED_WITH]->(t:Topic)
WHERE a.tenantId = $tenantId AND t.tenantId = $tenantId
RETURN a.articleId AS articleId, t.slug AS topic;
```

Một số truy vấn có Cartesian product có chủ đích (ví dụ tìm tất cả kết hợp của một tập nhỏ), nhưng trong traversal API thường phải kiểm tra vì nó có thể biểu thị **quên điều kiện nối**.

### 13.5. OPTIONAL MATCH không phải INNER JOIN

Một user không có bài viết vẫn có thể cần được trả trong API profile:

```cypher
MATCH (u:User {tenantId: $tenantId, userId: $userId})
OPTIONAL MATCH (u)-[:AUTHORED]->(a:Article)
WHERE a.tenantId = $tenantId
RETURN u.userId AS userId,
       count(a) AS articleCount;
```

`OPTIONAL MATCH` giữ row của u khi không có Article phù hợp, các biến tùy chọn có thể null. Nếu thêm filter `a.publishedAt > ...` ở một `WHERE` khác sau OPTIONAL theo cách loại toàn bộ row null, bạn có thể vô tình làm optional match cư xử giống inner join.

Với OPTIONAL MATCH, phải xem **WHERE được gắn với MATCH nào**, cách xử lý null và aggregation. Dùng nó khi thật sự muốn giữ entity gốc khi không có đường nối.

## 14. Bảo vệ tenant, dữ liệu cá nhân và tải truy vấn

Graph query có khả năng truy cập quan hệ nhiều bước, nên ranh giới bảo mật không chỉ là một filter ở node đầu.

### 14.1. Tenant-safe traversal cần nhiều lớp

Một thiết kế nhiều tenant nên:

1. **Xác thực** caller và suy ra tenant từ identity đã được tin cậy.
2. **Ủy quyền** cho loại traversal và resource gốc.
3. **Giới hạn các nodes/relationships** được phép xuất hiện trong path.
4. **Thiết kế đường ghi** không tạo cross-tenant edges sai policy.
5. **Phòng ngừa tài nguyên** với hop bounds, limit, timeout và concurrency/rate limiting.
6. **Giới hạn projection** tránh trả properties không thuộc hợp đồng API.

Ví dụ:

```cypher
MATCH (u:User {tenantId: $tenantId, userId: $userId})
MATCH p = (u)-[:FOLLOWS*1..3]->(other:User)
WHERE all(n IN nodes(p) WHERE n.tenantId = $tenantId)
RETURN DISTINCT other.userId AS id
LIMIT $limit;
```

Điều kiện `all(...)` là một hàng rào logic, **không nhất thiết có nghĩa engine chỉ mở rộng các node trong tenant** trước khi filter. Một graph chứa nhiều edges cross-tenant có thể gây cả vấn đề hiệu năng và bảo mật. Cần enforce invariant khi tạo relationship, không coi post-filter là toàn bộ giải pháp.

### 14.2. Relationship có thể tiết lộ thông tin dù node bị che

Giả sử User của tenant A có edge nối đến một node nhạy cảm thuộc tenant B. Nếu API cho phép hỏi “có kết nối nào tới user X không?” mà không kiểm tra quyền ở endpoint, việc trả true/false hoặc thời gian phản hồi cũng có thể tiết lộ cấu trúc graph. **Không chỉ ẩn `displayName` và cho rằng an toàn**.

Query cần quyết định tập nodes/edges hợp lệ và kiểm tra ở API/business layer. Neo4j có cơ chế role/privilege/access control theo edition; phải cấu hình đúng nhưng không thay thế chính sách authorization ứng dụng ở các thao tác nghiệp vụ.

### 14.3. Chặn query depth và output do client yêu cầu

Một API kiểu:

```text
GET /graph/reachable?userId=u-42&maxHops=1000&limit=1000000
```

không nên được phép tự do thực thi. Những rào chắn cần có:

- `maxHops` chỉ cho phép một tập nhỏ được xét hiệu năng, ví dụ 1–3.
- `limit` giới hạn cứng, ví dụ tối đa 100 candidates trong API tương ứng.
- Transaction/request timeout và giới hạn số request đồng thời.
- Rate limit per principal/tenant, đặc biệt đối với user gần supernode.
- Circuit breaking khi Neo4j cluster bị quá tải, không retry storm.
- Audit logical query type, không log toàn bộ properties, raw path hoặc token.

Các số trên là **minh họa**; ngân sách thật phải đo theo graph size, p95/p99 degree và SLA. Nếu sản phẩm có yêu cầu phân tích graph sâu, nên có workflow/batch analytics riêng thay vì bật 1000 hop trong request đồng bộ.

### 14.4. Đừng tạo index bừa bãi

Index tiêu tốn disk/memory và cần cập nhật khi node properties thay đổi. Nếu một workload chỉ truy cập Article qua `AUTHORED` từ User có unique key, một index phụ trên `Article.title` chưa chắc giúp. Xác định trước **predicate dùng để neo hoặc lọc lớn**, rồi tạo index/constraint phù hợp.

Việc thêm composite index có thể thay plan của query khác; kiểm tra `EXPLAIN`/`PROFILE` trước và sau trong môi trường dữ liệu đại diện. Với dữ liệu lớn, tạo index có chi phí vận hành, cần theo dõi thời gian population và trạng thái online.

## 15. Khi nào chọn Neo4j traversal thay vì truy cập các kho khác?

Trong kiến trúc nhiều kho của module, mỗi hệ giải quyết một nhóm truy cập tốt hơn:

| Truy vấn/nghiệp vụ | Kho thường đáng cân nhắc | Lý do |
|---|---|---|
| Tìm các User ở cách tối đa ba quan hệ FOLLOWS | **Neo4j** | Relationship traversal và path patterns là mô hình trực tiếp |
| Tìm con đường kết nối ngắn nhất giữa hai tài khoản | **Neo4j** | Graph traversal; cân nhắc độ sâu/thuật toán |
| Lấy hồ sơ Product theo ID, lọc nhiều thuộc tính document | **MongoDB** | Document và index/filter phù hợp |
| Cache danh sách gợi ý đã tính trước theo user | **Redis** | Key-value/read model với TTL và invalidation |
| Lưu event theo customer và khoảng thời gian khối lượng lớn | **Cassandra** | Partition/clustering cho access pattern có throughput cao |
| Quan hệ user–order đa hop và phân tích nhóm | **Neo4j** | Path matching/graph model chuyên biệt |

Điều này không có nghĩa graph database luôn nhanh hơn MongoDB cho mọi phép nối, hay Redis không thể giữ danh sách friends. Chọn theo **query thực tế, kích thước dữ liệu, consistency, update frequency và chi phí vận hành**.

### 15.1. Graph projection và source of truth

Giả sử Order chính được lưu trong MongoDB; Neo4j chỉ giữ:

```text
(:User)-[:PLACED]->(:Order)-[:CONTAINS]->(:Product)
```

MongoDB transaction lưu Order và outbox event. Consumer đọc event rồi tạo/cập nhật graph Neo4j. Khi đó:

- Neo4j là **projection/read model**, có thể trễ sau MongoDB commit.
- Truy vấn neo theo `Order(tenantId,orderId)` cần constraint/index phù hợp.
- Event có event ID/revision, consumer phải chịu được duplicate/out-of-order delivery.
- Khi graph thiếu edge hoặc lag, API không được lặng lẽ coi đó là bằng chứng “Order chưa tồn tại”.
- Phải có cách **rebuild/reconciliation** projection từ nguồn có thẩm quyền.

Không có transaction ACID tự động bao trùm MongoDB, Redis, Cassandra và Neo4j chỉ vì service Java gọi cả bốn driver trong một method.

### 15.2. Cập nhật cạnh có idempotency

Một mẫu tạo edge có thể là:

```cypher
MATCH (u:User {tenantId: $tenantId, userId: $userId})
MATCH (a:Article {tenantId: $tenantId, articleId: $articleId})
MERGE (u)-[r:BOOKMARKED]->(a)
ON CREATE SET r.createdAt = datetime()
RETURN r.createdAt AS createdAt;
```

Mẫu `MERGE` có thể giúp tránh tạo edge lặp khi **cùng pattern được xử lý tuần tự trong điều kiện phù hợp**, nhưng không phải giấy bảo đảm exactly-once cho mọi concurrency và mọi side effect. Khi event redelivery có thể xảy ra đồng thời, nên có ràng buộc định danh/transaction strategy phù hợp, chẳng hạn một bookmark identity riêng hoặc constraint được phiên bản Neo4j hỗ trợ, kết hợp idempotency trong ứng dụng.

### 15.3. Kết quả graph thay đổi liên tục

User thêm/bỏ FOLLOWS trong khi recommendation job đang chạy; một path ở Neo4j có thể biến mất trước khi API gọi service khác. Đây là hệ quả của graph **mutable**. Nếu business cần quyết định có giá trị pháp lý/tài chính, đừng xác nhận chỉ dựa trên một traversal snapshot cũ; phải thực hiện kiểm tra bất biến ở nguồn có thẩm quyền và ranh giới transaction phù hợp.

Với recommendation/feed, eventual consistency có thể chấp nhận. Với quyền truy cập, xác thực hoặc thanh toán, phải đặc tả mức nhất quán và refresh/revocation policy rõ ràng.

## 16. Kiểm thử Cypher path patterns và điểm neo có chỉ mục

Một integration test không nên chỉ assert số dòng Java trả về. Nó cần kiểm tra **đường đi đúng hướng, đúng độ sâu, đúng tenant**, index đã tồn tại, hành vi với cycle/duplicate path và độ ổn định dưới cardinality lớn.

### 16.1. Test chức năng trên graph nhỏ

Với dữ liệu seed ở mục 2:

```text
u-42 -> u-51 -> u-90
  |
  +----> u-73
```

Query:

```cypher
MATCH (start:User {tenantId: 't-7', userId: 'u-42'})
MATCH p = (start)-[:FOLLOWS*1..3]->(target:User)
WHERE target.userId <> 'u-42'
  AND all(n IN nodes(p) WHERE n.tenantId = 't-7')
RETURN target.userId AS id, min(length(p)) AS hops
ORDER BY hops ASC, id ASC;
```

Kỳ vọng trên graph seed chưa có relationship mới:

| ID | Số hop tối thiểu |
|---|---:|
| `u-51` | 1 |
| `u-73` | 1 |
| `u-90` | 2 |

Nếu query trả `u-90` ở hop 1, có thể dữ liệu test có quan hệ trực tiếp ngoài seed. Nếu trả `u-42`, cần xem lại điều kiện exclude source/chu kỳ. **Không dùng database dùng chung có dữ liệu biến động để assert graph cố định**.

### 16.2. Tạo cycle để kiểm tra path semantics

Trong database test riêng:

```cypher
MATCH (u90:User {tenantId: 't-7', userId: 'u-90'})
MATCH (u42:User {tenantId: 't-7', userId: 'u-42'})
MERGE (u90)-[:FOLLOWS]->(u42);
```

Giờ path `u-42 → u-51 → u-90 → u-42` tồn tại. Kiểm tra:

1. `*1..3` có thể match path quay về source không?
2. Condition `target.userId <> 'u-42'` có loại source khỏi output không?
3. Điều kiện node không lặp (nếu có) ảnh hưởng kết quả thế nào?
4. `count(p)` và `count(DISTINCT target)` còn bằng nhau không?
5. Nếu thay `->` bằng quan hệ vô hướng, có phát sinh thêm path/chi phí không?

Đừng seed cycle vào production. Khi test cleanup, nếu có nhiều người sử dụng chung test database, dùng tenant/test IDs riêng hoặc reset một database/fixture dành riêng.

### 16.3. Kiểm chứng index thực sự online

Sau khi tạo constraints:

```cypher
SHOW CONSTRAINTS;
SHOW INDEXES;
```

Kiểm tra index backing constraint đã sẵn sàng theo phiên bản, rồi dùng:

```cypher
EXPLAIN
MATCH (u:User {tenantId: $tenantId, userId: $userId})
RETURN u;
```

Một plan tốt thường có index seek cho khóa này. Nếu thấy LabelScan trong khi dataset lớn và index đã tạo, kiểm tra:

- Property và label có đúng tên/case không?
- Giá trị parameter có đúng kiểu không?
- Predicate có bao phủ composite key cần thiết không?
- Index đã online/chạy population xong chưa?
- Có sự khác biệt về statistics/cardinality hoặc engine/version không?

Kế hoạch trên dataset nhỏ có thể khác production. Không kết luận index “không hiệu quả” chỉ từ database test chứa 4 User.

### 16.4. Ma trận kiểm thử nâng cao

| Tình huống | Điều cần xác minh |
|---|---|
| Source user có composite key hợp lệ | Lookup đúng một node trong tenant |
| Source không tồn tại | Query trả rỗng, không quét/đoán User khác |
| Hai tenants cùng có `userId = 'u-42'` | Lookup với tenant không trộn dữ liệu |
| Có relationship cross-tenant do dữ liệu lỗi | API không trả path đi qua tenant khác |
| Quan hệ theo dõi bị đảo chiều | Query một hop không trả người theo dõi ngược |
| Một endpoint có hai paths | `DISTINCT endpoint`/`min(length(p))` trả đúng số kết quả |
| Cycle ba hop | Không rơi vào loop vô hạn; policy node uniqueness đúng |
| Path 0 hop | `*0..3` có hành vi đúng hợp đồng, tránh tự gợi ý chính source |
| Tăng maxHops từ 2 lên 3 | Đo cardinality/DB hits tăng và áp giới hạn hợp lý |
| Source là supernode | Query không vượt timeout/bộ nhớ; p99 nằm trong SLA hoặc bị từ chối an toàn |
| Topic rất phổ biến nhưng user ít follows | So sánh planner anchor ở User và Topic |
| Topic ít phổ biến, user rất nhiều follows | So sánh plan/chi phí với các phân bố cardinality khác |
| Hai endpoints có unique index | Tìm shortest path không bắt đầu từ toàn label |
| Có nhiều shortest paths bằng độ dài | Không phụ thuộc path được chọn nếu business không định nghĩa tie-break |
| Thêm/xóa FOLLOWS giữa trang 1 và 2 | Hiểu và test nguy cơ duplicate/skip |
| Reader gặp transient database failure | Java transaction function xử lý theo retry policy, không side effect |
| Query result lớn | Driver tiêu thụ/stream có giới hạn, session lifecycle đúng |
| Thêm index khi có tải ghi | Đo ảnh hưởng write latency, disk và plan |
| Thử injection qua `userId`/`slug` | Query parameters giữ input là giá trị, không thành Cypher syntax |

### 16.5. Test Java Driver ở mức service

Có thể viết test với JUnit 5, Neo4j instance riêng và service `UserGraphQueries` ở mục 11:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.List;

class UserGraphQueriesTest {
    private final UserGraphQueries queries;

    // Fixture khởi tạo Neo4j Driver, database và graph seed riêng
    // trong phần setup của test integration thực tế.
    UserGraphQueriesTest(UserGraphQueries queries) {
        this.queries = queries;
    }

    @Test
    void traversesFromIndexedUserAndReturnsMinHops() {
        List<ReachableUser> found =
            queries.findReachable("t-7", "u-42", 10);
        assertEquals(List.of(
            new ReachableUser("u-51", 1),
            new ReachableUser("u-73", 1),
            new ReachableUser("u-90", 2)
        ), found);
    }
}
```

Đây là **khung minh họa ý định test**, không phải một test tự chạy hoàn chỉnh: constructor có dependency `UserGraphQueries` phải được fixture/test framework cung cấp, và dữ liệu seed phải được tạo trong database test sạch. Nếu dùng JUnit 5 không cấu hình dependency injection, một test class có constructor tham số như trên sẽ không được khởi tạo tự động. Có thể đặt setup bằng `@BeforeEach`/factory phù hợp hoặc dùng Spring Boot integration test với dependency injection; **không dùng đoạn khung này nguyên xi mà bỏ qua fixture**.

Một cấu hình test production-grade nên bổ sung:

- Neo4j test instance/Neo4j Test Harness hoặc Testcontainers có version tương thích.
- Constraint/index creation trong migration setup.
- Seed và cleanup có transaction, mỗi test độc lập.
- Assertion về *khóa business và thứ tự* khi API yêu cầu kết quả ổn định.
- Test `EXPLAIN/PROFILE` với dữ liệu lớn đại diện thay vì assert cứng tên operator nhỏ lẻ qua mọi version.

### 16.6. Benchmark thực tế phải thay đổi phân bố degree

Ít nhất ba dataset:

1. **Sparse graph:** 100.000 User, mỗi User theo dõi 2–5 người.
2. **Medium graph:** 100.000 User, trung bình 30–50 follows, có cycles.
3. **Skewed graph:** đa số User có vài follow, 0,1% User có hàng trăm nghìn inbound links.

Cho mỗi dataset, so sánh:

- Query không anchor và query anchor bằng indexed `tenantId + userId`.
- Một hop, hai hop, ba hop.
- Có/không có `status`/`tenant` filter.
- `RETURN p` và `RETURN candidateId,min(hops)`.
- Query từ User và query từ Topic ở các phân bố phổ biến khác nhau.
- Shortest path từ hai endpoints được index và các điểm có degree khác nhau.

Đo **latency p50/p95/p99, DB hits, rows trung gian, heap/page cache, CPU và bytes trả về**. Không chỉ đo số milliseconds của lần query thứ hai đã warm cache; chạy cả workload song song và tình huống page cache chưa nóng nếu phù hợp.

## 17. Các lỗi thiết kế thường gặp

| Nhận định hoặc cách làm sai | Hậu quả | Hướng sửa |
|---|---|---|
| “Có index trên User nên mọi truy vấn ba hop đều nhanh” | Expansions vẫn có thể sinh hàng triệu paths | Đo degree, bound hops và PROFILE cardinality |
| “Viết MATCH đầu tiên là Neo4j phải bắt đầu từ đó” | Planner có thể reorder access paths | Kiểm tra EXPLAIN/PROFILE, tối ưu predicate và indexes |
| “Cùng tenantId ở source nên toàn path cùng tenant” | Có thể đi qua cross-tenant relationships | Kiểm tra nodes/edges trên path và enforce ở write side |
| “Có LIMIT 10 thì engine chỉ cần xét 10 paths” | Sort/aggregation/filter có thể cần rất nhiều intermediate rows | Giới hạn traversal ngay từ đầu, tối ưu theo plan |
| “* không giới hạn luôn ổn trên graph có cycle” | Path explosion, timeout, memory pressure | Giới hạn hop và loại quan hệ |
| “DISTINCT p trả mỗi endpoint một lần” | Nhiều paths khác nhau vẫn cùng endpoint | `DISTINCT endpointId` hoặc `min(length(p))` theo mục tiêu |
| “ORDER BY hops là thứ tự ổn định tuyệt đối” | Tie không xác định khi nhiều node cùng hop | Thêm business key tie-breaker |
| “SKIP/LIMIT cho snapshot xuyên nhiều HTTP request” | Graph thay đổi làm lặp/bỏ sót kết quả | Keyset/cursor có scope hoặc materialized snapshot |
| “shortestPath luôn tìm tổng trọng số nhỏ nhất” | Ít hop khác chi phí nhỏ nhất | Dùng thuật toán weighted path phù hợp |
| “Tìm Topic bằng index nên expand từ Topic luôn tốt” | Topic phổ biến có hàng triệu bài | So sánh anchor selectivity và fan-out |
| “Không chỉ định hướng sẽ cho cùng kết quả với có hướng” | Quan hệ có thể bị traverse hai chiều | Dùng đúng hướng theo nghiệp vụ |
| “OPTIONAL MATCH và MATCH giống nhau” | Có thể làm mất user không có article | Hiểu null semantics/WHERE placement |
| “Cypher String nối từ user input dễ viết hơn parameters” | Query injection/plan cache kém | Dùng parameters, allowlist labels/types |
| “Result có thể trả ra sau khi đóng Session” | Lazy result chưa được consume | Materialize hoặc stream đúng lifecycle |
| “Session có thể chia sẻ giữa mọi HTTP threads” | Vượt hợp đồng concurrency của driver | Một Session ngắn hạn theo unit of work |
| “executeRead callback chỉ chạy một lần” | Driver có thể retry khi lỗi transient | Giữ callback thuần, không side effect |
| “Index đảm bảo uniqueness trên mọi tenant nếu chỉ có index thường” | Có thể tạo duplicate business IDs | Uniqueness constraint theo tenant+ID |
| “MERGE luôn chặn duplicate edge trong mọi cạnh tranh” | Concurrency và pattern identity có thể gây duplicate | Constraint/transaction/idempotency phù hợp |
| “Trả node/path raw an toàn vì frontend sẽ lọc” | Lộ properties/quan hệ không được phép | Authorization và projection tại backend |
| “Neo4j transaction tự cập nhật Redis, Cassandra, MongoDB” | Cross-store inconsistency | Source of truth, outbox, idempotent consumers |

## 18. Checklist thiết kế truy vấn đường đi

Trước khi đưa một traversal query vào API production, hãy kiểm tra:

1. **Câu hỏi nghiệp vụ:** cần endpoint, một path, mọi paths, shortest hop hay minimum weighted cost?
2. **Anchor:** có xác định source/target từ business key được index không?
3. **Index:** unique constraint/range index có đúng label/property/cặp khóa và đã online chưa?
4. **Hướng và type:** chỉ đi những relationship đúng semantics hay đang dùng pattern quá rộng?
5. **Hop bound:** giới hạn trên đã được định nghĩa/benchmark chưa?
6. **Tenant/authorization:** mọi node trung gian và endpoint có tuân thủ chính sách không?
7. **Cardinality:** supernodes, cycles, degree skew và duplicate paths đã được tính đến chưa?
8. **Projection:** kết quả chỉ chứa field cần thiết, không trả raw path/properties nhạy cảm?
9. **Order/pagination:** có tie-breaker và hợp đồng dữ liệu thay đổi giữa trang không?
10. **Plan:** đã xem EXPLAIN/PROFILE trên dataset đại diện, đo rows, DB hits, Sort/Expand chưa?
11. **Java lifecycle:** Driver tái sử dụng, Session ngắn hạn, Result được consume và callback an toàn khi retry?
12. **Resource budget:** limit, timeout, concurrent query cap, monitoring p95/p99 đã có chưa?
13. **Read model:** nếu query quá sâu/quá nặng, có hướng precompute, cache hoặc GDS phù hợp?
14. **Consistency:** graph là nguồn chuẩn hay projection có thể trễ từ MongoDB/Cassandra?
15. **Tests:** có test missing source, cross tenant, cycle, duplicate paths, supernode và injection chưa?

## 19. Bài tập thực hành

### Bài tập 1 — Viết mẫu truy vấn từ một điểm neo

Cho graph:

```text
(:User {tenantId, userId})
  -[:FOLLOWS]->
(:User)
  -[:AUTHORED]->
(:Article {tenantId, articleId, publishedAt})
  -[:TAGGED_WITH]->
(:Topic {tenantId, slug})
```

Yêu cầu trả tối đa 20 bài viết được viết bởi người `u-42` theo dõi, thuộc Topic `java`.

1. Viết query neo từ `User(tenantId,userId)`.
2. Chỉ rõ hướng `FOLLOWS`, `AUTHORED` và `TAGGED_WITH`.
3. Giới hạn tenant trên các node trung gian và endpoint.
4. Trả `articleId`, `title`, `publishedAt`, không trả path raw.
5. Sắp xếp theo `publishedAt DESC` và dùng `articleId` làm tie-breaker.
6. Xác định index/constraint tối thiểu cho điểm neo; giải thích vì sao một Index Topic không chắc giúp hơn.

### Bài tập 2 — Hai nguồn anchor cạnh tranh

Một dataset có:

```text
Tenant A:
  User u-42 theo dõi 10 tác giả.
  Topic java được gắn vào 2.000.000 Article.

Tenant B:
  User u-99 theo dõi 200.000 tác giả.
  Topic niche được gắn vào 12 Article.
```

Hãy:

1. Đề xuất hai Cypher queries cùng semantics nhưng một query biểu diễn từ User, một từ Topic.
2. Dự đoán điểm neo có lợi hơn cho mỗi tenant và giải thích giả định.
3. Dùng `EXPLAIN` để xem planner chọn index nào.
4. Dùng `PROFILE` trên dữ liệu đại diện để đo DB hits/rows/latency.
5. Giải thích vì sao thứ tự dòng `MATCH` trong code không buộc Neo4j sử dụng anchor bạn muốn.

### Bài tập 3 — Path explosion và cycle

Graph có bậc outgoing FOLLOWS trung bình 40 và một số User có 100.000 follower.

1. Ước lượng sơ bộ số walk ứng viên ở 2, 3 và 4 hop nếu bỏ qua overlaps.
2. So sánh `[:FOLLOWS*1..3]` với `[:FOLLOWS*]`.
3. Thêm một cycle có thể quay về User gốc; query loại source khỏi output.
4. Phân biệt **node xuất hiện lặp** với **relationship xuất hiện lặp** theo pattern semantics.
5. Tạo query `RETURN count(p), count(DISTINCT endpoint)` và giải thích kết quả.
6. Nêu cách giới hạn tài nguyên nếu User gốc là supernode.

### Bài tập 4 — Shortest path và độ dài đường

Hai User `u-42` và `u-90` có một đường gồm 2 hop; đồng thời tồn tại một đường khác gồm 3 hop.

1. Viết query tìm một shortest path với upper bound 6.
2. Giải thích vì sao `length(p)` trả số relationship.
3. Điều gì xảy ra nếu có hai shortest paths dài 2?
4. Nếu relationships có property `cost` là trọng số dương, vì sao ít hop nhất chưa chắc chi phí nhỏ nhất?
5. Khi nào nên cân nhắc GDS/weighted shortest-path algorithm?
6. Nếu có đường cross-tenant ngắn hơn, API có được phép chọn nó không? Đề xuất policy và kiểm thử.

### Bài tập 5 — Lựa chọn index và đọc plan

Đội phát triển có constraint:

```cypher
CREATE CONSTRAINT user_identity IF NOT EXISTS
FOR (u:User)
REQUIRE (u.tenantId, u.userId) IS UNIQUE;
```

Hãy:

1. Viết query lookup một user bằng cả hai property.
2. Viết query chỉ lọc `status = 'ACTIVE'`; giải thích vì sao có thể quét nhiều User.
3. Tìm operator index seek và expand trong một plan mẫu.
4. Phân biệt estimated rows của `EXPLAIN` với actual rows/DB hits của `PROFILE`.
5. Nếu query trả 20 candidates nhưng VarLengthExpand tạo 500.000 rows, nêu ba biện pháp giảm chi phí.

### Bài tập 6 — Java service với Neo4j Driver

Hiện thực `GET /users/{id}/reachable?maxHops=3&limit=30`:

1. Tạo một `Driver` dùng lâu dài và Session ngắn hạn theo request.
2. Chỉ cho `maxHops` thuộc allowlist đã benchmark (ví dụ 1, 2, 3).
3. Dùng parameter map, không nối raw user ID vào Cypher.
4. Giới hạn tenant và authorization theo identity đã xác thực.
5. Trả DTO `{userId, minHops}` với sắp xếp ổn định.
6. Tiêu thụ `Result` trong transaction callback và không chia sẻ Session giữa nhiều threads.
7. Xử lý timeout/transient error không tạo tác dụng phụ.
8. Viết test cho missing source, cross-tenant path, cycle và kết quả duplicate.

### Bài tập 7 — Neo4j là read model của MongoDB Order

MongoDB là source of truth của Order; Neo4j lưu graph User–Order–Product để truy vấn giới thiệu sản phẩm.

1. Định nghĩa uniqueness constraint `Order(tenantId, orderId)` và User key.
2. Thiết kế event ID/revision từ outbox.
3. Viết Cypher tạo/cập nhật relationship `PLACED` hoặc `CONTAINS` khi consumer nhận sự kiện.
4. Mô tả cách xử lý duplicate/reordered events mà không nhân đôi relationship.
5. Khi Neo4j projection chậm 30 giây, API có thể trả gì cho user mới đặt hàng?
6. Nếu Neo4j cần rebuild, có thể lấy dữ liệu nào từ MongoDB và theo thứ tự nào?

### Bài tập 8 — Kiểm thử hai trang kết quả

API trả các User reachable theo `(minHops ASC, userId ASC)`.

1. Viết query trang 1 với limit 10.
2. Tạo một candidate có cùng minHops nhưng userId nhỏ hơn một candidate ở cuối trang 1.
3. Kiểm tra `SKIP/LIMIT` ở trang 2 có duplicate/skip hay không.
4. Viết keyset cursor dựa trên `(minHops, userId)`.
5. Nêu giới hạn của keyset khi một relationship mới làm minHops thay đổi.
6. Đề xuất cách materialize danh sách khi báo cáo yêu cầu snapshot cố định.

### Câu hỏi tự kiểm tra

1. Điểm bắt đầu (*anchor*) có chỉ mục giúp giảm chi phí ở bước nào?
2. Vì sao tìm Topic bằng unique index vẫn có thể tạo traversal rất tốn?
3. Ý nghĩa của `(a)-[:FOLLOWS]->(b)` khác `(a)<-[:FOLLOWS]-(b)` thế nào?
4. Một mẫu `(a)-[:FOLLOWS]-(b)` có làm thay đổi hướng cạnh được lưu không?
5. `*1..3` khác `*0..3` và `*1..` ở điểm nào?
6. `length(p)` đếm node hay relationship?
7. Vì sao cùng một endpoint có thể xuất hiện nhiều lần khi trả path matches?
8. `DISTINCT p` khác `DISTINCT endpointId` thế nào?
9. Tại sao `min(length(p))` không tự là thuật toán shortest path tối ưu cho mọi graph?
10. `shortestPath` theo hop có tìm tổng chi phí cạnh nhỏ nhất không?
11. Khi nào nên neo cả source và target?
12. Vì sao không thể dựa vào thứ tự viết `MATCH` để khẳng định planner chọn index?
13. Khác biệt chính giữa `EXPLAIN` và `PROFILE` là gì?
14. Operator `NodeByLabelScan` và `NodeUniqueIndexSeek` gợi ý điều gì?
15. Nếu có `VarLengthExpand` trả hàng triệu rows nhưng LIMIT 10, điều gì có thể là nút thắt?
16. Một User của tenant A có cạnh đến User tenant B; chỉ lọc source theo tenant có đủ bảo mật không?
17. Vì sao query parameterization không tự bảo vệ quyền truy cập tenant?
18. Vì sao không nên trả `Result` lazy sau khi đóng Session?
19. Java `executeRead` callback có thể chạy lại không, và điều gì không nên đặt trong callback?
20. Khi nào graph nên là projection có thể trễ thay vì nguồn giao dịch chính?

## 20. Kết luận và nguyên tắc ghi nhớ

**Mẫu đường đi quyết định Neo4j phải duyệt các quan hệ nào; điểm bắt đầu có chỉ mục quyết định Neo4j bắt đầu từ bao nhiêu node ứng viên.** Một truy vấn graph tốt thường:

- Neo theo khóa nghiệp vụ **có constraint/index** như `User(tenantId,userId)` hoặc `Topic(tenantId,slug)`.
- Chỉ định đúng **hướng và loại relationship**.
- **Giới hạn hops** và chọn một thuật toán phù hợp mục tiêu: endpoint, path cụ thể, shortest hop hay weighted shortest path.
- Lọc tenant/authorization trên **toàn phạm vi dữ liệu được duyệt**, đồng thời ngăn tạo cross-tenant edges tại đường ghi.
- Trả projection nhỏ, dùng tie-breaker và hợp đồng pagination rõ ràng.
- Kiểm tra **EXPLAIN/PROFILE**, đặc biệt DB hits và số rows sau Expand/VarLengthExpand.
- Đo ảnh hưởng của **supernodes, cycles, degree skew** và thay đổi graph qua thời gian.
- Trong Java, dùng **Driver lâu dài**, Session ngắn hạn, query tham số hóa, transaction callback an toàn khi retry và DTO vừa đủ.

Trong hệ sử dụng MongoDB, Redis, Cassandra và Neo4j, hãy giữ ranh giới nhất quán rõ ràng: Neo4j phù hợp cho **relationship traversal** và graph query, nhưng không thay thế transaction tại nguồn có thẩm quyền ở kho khác. Một **index lookup nhanh không đồng nghĩa một traversal sâu sẽ rẻ**; tối ưu tốt phải kết hợp anchor, path bound, query plan, bảo mật và giới hạn tài nguyên.
