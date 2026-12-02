# Phạm vi tải quan hệ và nguy cơ lưu cả đồ thị ngoài dự kiến

Một lập trình viên Java viết `skillRepository.findById(skillId)` để lấy tên kỹ năng, sau đó trả thẳng entity dưới dạng JSON. Entity có `@Relationship(type = "REQUIRES")` trỏ tới những kỹ năng tiên quyết; các kỹ năng đó lại tham chiếu những kỹ năng khác. API vốn chỉ cần một tên có thể vô tình **tải một object graph lớn**, chiếm bộ nhớ và sinh JSON khổng lồ. Rủi ro thứ hai thường nghiêm trọng hơn: code dựng một entity chỉ chứa vài trường để cập nhật tên rồi gọi `save`, nhưng không phân biệt đầy đủ giữa **quan hệ chưa tải** và **quan hệ bị cố ý xóa**. Tùy phiên bản, mapping và hình dạng graph, việc lưu entity có thể lan sang những node/relationship liên quan hoặc đồng bộ quan hệ ngoài ý định.

Vì vậy, trong Java–Neo4j, **phạm vi đọc** và **phạm vi ghi** là hai hợp đồng phải thiết kế riêng. Truy vấn trả một node không đồng nghĩa mọi quan hệ của node đó cần được mang về Java; việc lưu một entity có collection quan hệ cũng không đương nhiên chỉ cập nhật đúng một property của node gốc.

Bài thuộc chương **Java và Neo4j**, module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Module học cách ứng dụng Java truy cập các hệ NoSQL document (MongoDB), key–value (Redis), wide-column (Cassandra) và graph (Neo4j), đồng thời đánh giá driver, đọc/ghi, chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi. Nội dung này đi sâu vào **Neo4j Java Driver 5.x, Spring Data Neo4j (SDN 6+/7+), Cypher, DTO/projection, quan hệ được ánh xạ và thao tác lưu có phạm vi**. Các API có thể thay đổi theo phiên bản; cần đối chiếu dự án thực tế, đặc biệt khi phân biệt SDN hiện đại với thư viện Neo4j-OGM/SDN đời cũ.

> **Nguyên tắc cốt lõi:** Chỉ tải đúng graph mà use case cần và chỉ ghi đúng node/relationship mà nghiệp vụ định thay đổi. Không dùng một entity mang nhiều `@Relationship` làm đồng thời **read model, write command và HTTP response** nếu chưa xác định chính xác hành vi mapping/lưu.

## 1. Ba phạm vi phải kiểm soát độc lập

Khi một request hỏi “kỹ năng Java có những điều kiện tiên quyết gì?”, có ít nhất ba ranh giới:

1. **Phạm vi truy vấn ở Neo4j:** Cypher bắt đầu tại node nào, đi qua relationship type/hướng gì, sâu bao nhiêu hop, tạo bao nhiêu kết quả?
2. **Phạm vi dữ liệu trong Java:** Neo4j Driver đưa những giá trị nào vào `Record`; Spring Data Neo4j ánh xạ những node/relationship nào vào object graph?
3. **Phạm vi thao tác khi lưu:** một lệnh `SET`/`MERGE` cụ thể thay đổi điều gì; `repository.save(entity)` sẽ diễn giải quan hệ đang có trong object graph như thế nào?

```mermaid
flowchart LR
  HTTP["GET /skills/{id}"] --> Q["Cypher MATCH / RETURN"]
  Q --> N["Neo4j node + relationships được truy vấn"]
  N --> M["Mapping: Record / Entity / Projection"]
  M --> DTO["HTTP DTO nhỏ, có giới hạn"]
  W["PATCH /skills/{id}"] --> C["Command cập nhật rõ trường và cạnh"]
  C --> DB["Neo4j transaction"]
  M -. "Nguy cơ: save graph chưa đủ ngữ cảnh" .-> DB
```

| Lớp | Ví dụ phạm vi đúng | Khi phạm vi bị mở quá rộng |
| --- | --- | --- |
| **Truy vấn** | Một `Skill` theo tenant + ID, tối đa 20 prerequisite trực tiếp | `*1..10` từ supernode tạo hàng triệu path |
| **Ánh xạ** | `SkillSummary(skillId,name)` | Entity có nhiều `@Relationship` lồng nhau, object graph lớn |
| **Response** | Danh sách ID và tên có giới hạn | JSON tuần tự hóa entity có vòng tham chiếu |
| **Ghi** | `SET s.name = $name` cho đúng root | `save(partialEntity)` có nguy cơ đồng bộ collection quan hệ thiếu |
| **Kiến trúc** | Neo4j là graph projection, source of truth rõ ràng | Lưu rộng graph rồi cập nhật các datastore khác mà không có transaction chung |

**Tải graph** là vấn đề runtime và hiệu năng; **lưu graph** là vấn đề tính đúng đắn dữ liệu. Một cách khắc phục chỉ tối ưu `PROFILE` chưa chắc bảo vệ thao tác `save` khỏi xóa/ghi quan hệ sai.

## 2. Mô hình dữ liệu bài tập: lộ trình học có quan hệ nhiều tầng

Giả sử graph lưu ba loại node:

- `(:Skill {tenantId,skillId,name,active})` — kỹ năng.
- `(:Course {tenantId,courseId,title})` — khóa học.
- `(:Learner {tenantId,learnerId})` — người học.

Các quan hệ:

- `(Skill)-[:REQUIRES]->(Skill)`: kỹ năng bên trái yêu cầu kỹ năng bên phải.
- `(Course)-[:TEACHES]->(Skill)`: khóa học dạy kỹ năng.
- `(Learner)-[:ENROLLED_IN]->(Course)`: người học đăng ký khóa học.

```mermaid
flowchart LR
  L["Learner: u42"] -->|ENROLLED_IN| C["Course: spring101"]
  C -->|TEACHES| S["Skill: spring"]
  S -->|REQUIRES| J["Skill: java"]
  S -->|REQUIRES| H["Skill: http"]
  J -->|REQUIRES| O["Skill: oop"]
  J -->|REQUIRES| K["Skill: collections"]
  O -->|REQUIRES| T["Skill: types"]
  K -->|REQUIRES| T
```

Một request chỉ cần tên `spring` không cần đi tới `types`. Một request lấy prerequisite **một bước** không cần đi tiếp từ `java` tới `oop`; một request tính lộ trình **nhiều bước** thì phải định nghĩa rõ độ sâu và số path được phép sinh.

### 2.1. Chuẩn bị đường tìm node chính xác

```cypher
CREATE RANGE INDEX skill_lookup IF NOT EXISTS
FOR (s:Skill)
ON (s.tenantId, s.skillId);
```

Đây là **range index**, giúp hỗ trợ tra cứu; nó **không** tự đảm bảo uniqueness. Nếu `(tenantId,skillId)` là khóa nghiệp vụ phải duy nhất, cần constraint có ngữ nghĩa phù hợp và khả năng được hỗ trợ theo phiên bản/edition, đồng thời xử lý dữ liệu trùng trước khi tạo. Câu `MERGE` trên node không thể thay cho cơ chế ràng buộc concurrency đã được xác minh.

### 2.2. Phải ràng buộc tenant ở mọi đường truy cập

Hai tenant có thể cùng `skillId=java`. Một truy vấn chỉ theo `skillId` có thể khớp nhiều node và mở rộng quan hệ ở những tenant khác.

```cypher
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
RETURN s.skillId AS id, s.name AS name;
```

Trong Java, `tenantId` phải lấy từ **ngữ cảnh xác thực/ủy quyền**, không tin query parameter chưa kiểm tra. Khi traversal đi qua nhiều hop, chính sách tenant phải bảo vệ cả các **node trung gian**, hoặc kiến trúc ghi phải bảo đảm không thể tạo cạnh cross-tenant trái phép. Chỉ lọc root là chưa đủ cho mọi đồ thị.

## 3. Native Neo4j Java Driver không tự tải mọi quan hệ của một node

Neo4j Java Driver gửi Cypher và nhận các `Record`/`Value` theo những biến mà query `RETURN`. Một query:

```cypher
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
RETURN s.name AS name;
```

chỉ trả giá trị `name`, **không tự gọi tiếp** để tải `REQUIRES`, `TEACHES` hoặc toàn bộ graph. Nếu `RETURN s`, record chứa một giá trị node với metadata/properties theo semantics của driver; nó **không tự biến thành object graph với mọi neighbor node và relationship**.

Muốn có relationships, phải yêu cầu trong Cypher:

```cypher
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
MATCH (s)-[r:REQUIRES]->(dep:Skill)
RETURN s, r, dep;
```

Lúc đó kết quả có thể có nhiều records cùng chứa `s`, vì mỗi relationship khớp sinh ra một row. Nếu Java materialize tất cả `Record`, sẽ tốn memory theo **số hàng trả về**, không chỉ theo một node root.

### 3.1. Không nhầm kết quả `RETURN s` với lazy loading

Native driver không có cơ chế ORM/JPA tự động để `s.getPrerequisites()` gọi DB ngầm. Node trong `Record` có những property được truy xuất từ giá trị trả về; nó không chứa collection các node khác chỉ vì trong database có relationship. Bạn tự quyết định khi nào cần thêm query.

Với Spring Data Neo4j thì khác: một entity Java có `@Relationship`; câu query do framework tạo và cơ chế mapping có thể liên hệ các node phụ thuộc. **Không được suy diễn hành vi SDN từ native driver** hoặc ngược lại.

### 3.2. Một query native vẫn có thể tải “gần cả graph”

```cypher
MATCH p = (s:Skill {tenantId: $tenantId, skillId: $skillId})
          -[:REQUIRES*1..8]->(dep:Skill)
RETURN p;
```

Ở đây chính câu query yêu cầu các `Path` nhiều hop; việc native driver không tự lazy load **không bảo vệ** ứng dụng khỏi query rộng. Số path có thể tăng rất nhanh, đặc biệt nếu nhiều đường cùng tới một node. Nếu Java gọi `result.list()`, mọi record của kết quả sẽ được đưa vào collection trong bộ nhớ ở phạm vi truy vấn. Vấn đề nằm ở **Cypher + cách tiêu thụ kết quả**, không chỉ ORM.

## 4. Spring Data Neo4j: `@Relationship` mô tả object graph có thể được ánh xạ

Trong Spring Data Neo4j hiện đại (SDN 6+/7+), entity có thể khai báo relationship tới entity khác:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

import java.util.HashSet;
import java.util.Set;

@Node("Skill")
public class SkillEntity {
    @Id
    private String id; // ID kỹ thuật toàn cục do ứng dụng cấp.

    private String tenantId;
    private String skillId;
    private String name;

    @Relationship(
        type = "REQUIRES",
        direction = Relationship.Direction.OUTGOING
    )
    private Set<SkillEntity> prerequisites = new HashSet<>();

    // Constructors/getters/setters cho mapping.
}
```

Một object `SkillEntity` lúc này có thể trỏ tới nhiều `SkillEntity` khác qua `prerequisites`. Đối với code Java, đây là object graph có thể lớn/có vòng tham chiếu. Với repository:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

interface SkillRepository
        extends Neo4jRepository<SkillEntity, String> {
}
```

Bạn cần xác minh **câu Cypher mà repository thực sự phát** và cách entity được ánh xạ trong **phiên bản SDN đang dùng**. Một số truy vấn do framework sinh nhằm tải/cập nhật các quan hệ được khai báo, nhưng **không nên khẳng định một repository.findById luôn tải đúng N hop cho mọi mô hình và version**. SDN hiện đại không phải Hibernate JPA: không nên giả định có một proxy `LAZY` hoạt động giống Hibernate, cũng không dùng tùy tiện tham số `depth` từ Neo4j-OGM/SDN cũ.

### 4.1. Vì sao constructor và field trong entity quan trọng?

Nếu `prerequisites` được ánh xạ thành collection, entity biểu diễn một **trạng thái quan hệ** ở phía Java. Collection có thể:

- Chứa toàn bộ cạnh mong muốn theo một use case.
- Chỉ chứa một phần vì query/projection không tải hết.
- Rỗng do ứng dụng tự tạo entity mới, không phải do database thiếu cạnh.
- Bị thay thế trong quá trình mapping hoặc xử lý business logic.

**Bốn tình huống không tương đương.** Đặc biệt, collection rỗng của một entity mới không phải chứng cứ để xóa mọi relationship trên database. Khi code định dùng `save` với một object graph không đầy đủ, phải xét semantics của thư viện/phiên bản trước khi làm.

### 4.2. Quan hệ hai chiều trong Java không phải hai loại cạnh độc lập

Nếu model có cả:

```java
@Relationship(
    type = "REQUIRES",
    direction = Relationship.Direction.OUTGOING
)
private Set<SkillEntity> prerequisites;

@Relationship(
    type = "REQUIRES",
    direction = Relationship.Direction.INCOMING
)
private Set<SkillEntity> requiredBy;
```

đó là **hai hướng quan sát cùng loại relationship** trong graph. Không được tự hiểu rằng cần tạo hai quan hệ ngược chiều trong Neo4j cho cùng dependency. Trong Java, hai field có thể tạo vòng tham chiếu giữa các object. Việc trả thẳng entity ra JSON có nguy cơ **lặp vô hạn** hoặc sinh response phình to; cần DTO riêng.

## 5. Những kiểu truy vấn vô tình mở rộng graph

| Mẫu code/query | Ý định thường thấy | Chi phí/rủi ro thực tế |
| --- | --- | --- |
| `repository.findAll()` | Lấy danh sách để chọn tên | Có thể materialize nhiều entity, có thể tải graph theo mapping |
| `findById` rồi serialize entity | Trả một skill | Có thể serialize các quan hệ đã được ánh xạ, tạo vòng tham chiếu |
| `MATCH (n) RETURN n` | Xem dữ liệu thử | Quét toàn graph, trả rất nhiều node |
| `MATCH p=(a)-[*1..8]->(b) RETURN p` | Tìm liên quan | Nhiều hướng/type/hop và path, có nguy cơ bùng nổ |
| `OPTIONAL MATCH` nhiều nhánh one-to-many | Lấy thông tin và các quan hệ | Cardinality trung gian bị nhân |
| `RETURN collect(p)` | Gom mọi đường đi | Tạo danh sách khổng lồ trên server trước khi trả |
| `Result.list()` không giới hạn | Convert kết quả thành list | Giữ toàn bộ records trong Java heap |
| `save(entity)` trên graph cắt bớt | Sửa một property | Có nguy cơ ghi/đồng bộ relationship thiếu hoặc ghi lan sang entity liên quan |
| `saveAll` trên collection entity nhiều quan hệ | Batch ghi nhanh | Có thể tốn nhiều transaction/operations, mapping graph lớn và kết quả lỗi khó đối soát |

Không phải mọi mẫu trên **đều sai trong mọi trường hợp**: job export cần đọc nhiều dữ liệu, còn aggregate có thể cần mọi path. Sai là không có **giới hạn nghiệp vụ, ngân sách tài nguyên và hợp đồng ghi** tương ứng.

### 5.1. Đánh giá phạm vi bằng bốn con số

Với mỗi query/entity method, hãy xác định:

1. **Số root node** tối đa được đọc.
2. **Fan-out** ở mỗi relationship type/hướng.
3. **Độ sâu** tối đa và số paths/rows trung gian.
4. **Số records và bytes** tối đa phía Java/HTTP cần giữ.

Giả sử trung bình mỗi skill có 8 prerequisite và cho phép 5 hop, một đồ thị gần dạng cây có thể sinh cỡ:

\[
8 + 8^2 + 8^3 + 8^4 + 8^5 = 37\,448
\]

đường mở rộng/hàng theo mô hình trực giác. Trong graph thật, các node có thể hội tụ, có cycle, trùng paths và số cạnh phân bố lệch; vì thế **không** dùng con số này như dự báo chính xác. Nhưng nó cho thấy “chỉ một root” không đồng nghĩa “dữ liệu ít”.

## 6. Khi nào `RETURN p`, `RETURN nodes(p)` hoặc `RETURN dep` phù hợp?

Xét một đường `spring → java → collections`:

```cypher
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
MATCH p = (s)-[:REQUIRES*1..3]->(dep:Skill)
RETURN p;
```

Trả `p` yêu cầu kết quả path có node và relationship trên đường. Nếu API chỉ cần ID node đích, việc đưa path tới Java có thể thừa:

```cypher
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
MATCH (s)-[:REQUIRES*1..3]->(dep:Skill)
WHERE dep.tenantId = $tenantId
RETURN DISTINCT dep.skillId AS id;
```

Hai query trả **đơn vị kết quả khác nhau**:

- `RETURN p`: giải thích từng đường đi, có thể nhiều đường tới cùng một đích.
- `RETURN nodes(p)`: danh sách node trên mỗi path, vẫn có thể rất nhiều path.
- `RETURN dep`: một node value cho mỗi row khớp path, có thể trùng endpoint.
- `RETURN DISTINCT dep.skillId`: một ID cho mỗi endpoint khác nhau, nhưng **chi phí traversal trước DISTINCT vẫn tồn tại**.
- `RETURN count(DISTINCT dep)`: đếm số node đích khác nhau, không có nghĩa “đếm miễn phí” khi phải mở rộng.

Nếu UI chỉ cần cho biết **có đường phụ thuộc không**, một truy vấn existence có bounded depth thường truyền ít dữ liệu hơn trả mọi path. Nhưng existence cũng có thể tốn CPU khi root fan-out cao hoặc đích khó tìm.

### 6.1. Query dạng existence

```cypher
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
RETURN EXISTS {
  MATCH (s)-[:REQUIRES*1..3]->(dep:Skill)
  WHERE dep.tenantId = $tenantId
    AND dep.skillId = $targetId
} AS reachable;
```

Kiểu query này trả boolean thay vì danh sách path. Cần kiểm tra phiên bản Cypher/Neo4j thực tế và `EXPLAIN`/`PROFILE`. Quan trọng: điều kiện tenant trên root và endpoint **chưa đủ** nếu graph cho phép các node trung gian vượt tenant. Cần chính sách tạo cạnh an toàn và/hoặc điều kiện traversal phù hợp.

## 7. `LIMIT` không giới hạn toàn bộ đồ thị được duyệt

Ví dụ:

```cypher
MATCH (root:Skill {tenantId: $tenantId, skillId: $skillId})
MATCH (root)-[:REQUIRES*1..6]->(dep:Skill)
RETURN DISTINCT dep.skillId
ORDER BY dep.skillId
LIMIT 20;
```

Dù chỉ trả 20 ID, plan có thể phải sinh/khử trùng/sort một tập ứng viên khổng lồ. **`LIMIT 20` giới hạn output ở vị trí đặt nó, không cam kết chỉ duyệt 20 relationship.**

Một số biến thể có `LIMIT` và không có blocking sort/aggregation có thể dừng sớm tùy runtime. Không phát biểu “LIMIT không bao giờ giảm công việc” — hãy xem actual plan. Nhưng cũng không viết acceptance test chỉ kiểm tra output length rồi suy query luôn rẻ.

### 7.1. Giới hạn đúng ở nhiều tầng

| Tầng | Hạn mức cần có | Điều hạn mức không thay thế |
| --- | --- | --- |
| API | Max depth, max root IDs, max returned rows | Không thay plan của query đã viết quá rộng |
| Cypher | Bounded type/hướng/hop; output `LIMIT` | Không tự ngăn một bước expand supernode |
| Server | Transaction/query timeout và bảo vệ resource theo phiên bản | Timeout không sửa schema/query shape |
| Driver | Deadline, fetch size/consumption policy được hỗ trợ, concurrency | Không đảm bảo query trên server không đã tốn tài nguyên |
| Java | Memory budget, số DTO tối đa, không materialize graph lớn | Không kiểm soát hoàn toàn lượng việc ở database |
| HTTP | Response size/streaming/pagination | Không bảo đảm các trang là cùng snapshot giữa lần gọi |

Đặc biệt, **max depth phải áp ở query** chứ không chỉ cắt các path sau khi đã tải về Java. Cắt list ở controller sau `repository.findAll()` là **cắt quá muộn**.

## 8. `EXPLAIN` và `PROFILE` để xác định nơi mở rộng bùng nổ

```cypher
EXPLAIN
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
MATCH (s)-[:REQUIRES*1..4]->(dep:Skill)
RETURN DISTINCT dep.skillId
LIMIT 50;

PROFILE
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
MATCH (s)-[:REQUIRES*1..4]->(dep:Skill)
RETURN DISTINCT dep.skillId
LIMIT 50;
```

- **`EXPLAIN`** cho execution plan dự kiến mà không thực thi câu query.
- **`PROFILE`** thực thi query và cung cấp thống kê thực tế, như số Rows/DB Hits ở các operator theo runtime/version.
- **Không chạy `PROFILE` cho Cypher có `CREATE`/`MERGE`/`DELETE` trên production chỉ để xem plan**: câu query có ghi vẫn thực thi và có thể sửa dữ liệu.
- Plan có thể thay đổi do statistics, index, giá trị tham số, Neo4j runtime/version và phân bố degree.

| Tín hiệu | Cần xem gì |
| --- | --- |
| `NodeIndexSeek` so với `NodeByLabelScan` | Có tìm root theo khóa chọn lọc không? |
| `Expand(All)` | Từ mỗi root sinh bao nhiêu relationship/node? |
| `Expand(Into)` | Có đang kiểm tra cạnh giữa hai node đã biết? |
| `VarLengthExpand`/operator tương ứng | Số hàng trung gian có tăng mạnh theo hop? |
| `Filter` | Có loại phần lớn rows **sau** khi traversal tốn kém? |
| `Distinct`/`Aggregation` | Số rows trước khi loại trùng/nhóm? |
| `Sort`/`Top` | Có giữ tập lớn để sắp xếp trước limit? |
| `CartesianProduct` | Các mẫu MATCH có vô tình không nối nhau? |
| `DB Hits` | Số truy cập logic tới storage, **không** phải số lần đọc đĩa vật lý |
| `Estimated Rows` và actual `Rows` | Degree skew/supernode khiến planner ước lượng sai? |

Một node root có độ ra trung bình nhỏ nhưng một vài node có hàng trăm nghìn cạnh là trường hợp khó; phải profile cả **supernode**, không chỉ skill phổ biến thấp.

### 8.1. `OPTIONAL MATCH` có thể nhân row dù chỉ tải một root

```cypher
MATCH (c:Course {tenantId: $tenantId, courseId: $courseId})
OPTIONAL MATCH (c)-[:TEACHES]->(s:Skill)
OPTIONAL MATCH (c)<-[:ENROLLED_IN]-(u:Learner)
RETURN c.courseId, s.skillId, u.learnerId;
```

Một course dạy 15 skill và có 1.000 learner có thể sinh gần **15.000 rows** nếu cả hai nhánh đều khớp. Nếu Java map mỗi row thành một Course đầy đủ, chi phí trùng dữ liệu sẽ lớn hơn nhiều so với nhu cầu “tên course + số learner + danh sách 15 skill”.

Giải pháp: tách nhánh qua **subquery phù hợp version** hoặc hai query có phạm vi rõ; nếu chỉ cần count, không cần materialize learner entities. Không mặc định nhiều `OPTIONAL MATCH` nghĩa là “tải thêm nhẹ nhàng”.

## 9. Nguy cơ JSON serialization của entity có quan hệ vòng

Giả sử Java entity có `prerequisites` và `requiredBy`. Với graph `A REQUIRES B`, Java có thể chứa object A tham chiếu B và B tham chiếu A khi cả hai hướng được ánh xạ. Nếu trả thẳng entity cho Jackson:

```java
@GetMapping("/skills/{id}")
public SkillEntity getSkill(@PathVariable String id) {
    return repository.findById(id).orElseThrow();
}
```

Đoạn này **minh họa anti-pattern**, không phải controller nên dùng. Rủi ro:

- JSON serializer gặp tham chiếu vòng và có thể ném lỗi hoặc recursion sâu nếu cấu hình không bảo vệ.
- Một response có thể chứa entity graphs nhiều cấp thay vì vài field.
- Payload lớn, CPU serialize cao, Java heap tăng và P99 của endpoint vượt SLO.
- Schema entity nội bộ bị lộ qua API, gồm những property/relationship không được phép hiển thị.
- Lazy-loading behavior không được giả định như JPA; cấu hình serialization không thể thay thế query đúng phạm vi.

### 9.1. Dùng DTO dành riêng cho HTTP

```java
public record SkillSummary(
    String skillId,
    String name
) {}

public record PrerequisiteSummary(
    String skillId,
    String name,
    int directCount
) {}
```

Controller nên trả DTO được dựng **từ truy vấn nhỏ có chủ đích**, không nhận một entity graph lớn rồi dùng `@JsonIgnore` để che phần thừa. `@JsonIgnore` có thể giúp tránh lỗi serialization nhưng **không chắc giảm dữ liệu đã tải từ Neo4j**.

## 10. Spring Data Neo4j projections và custom query: ưu tiên đúng use case

Một repository có thể định nghĩa phương thức đọc hẹp:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;
import java.util.List;

interface SkillRepository extends Neo4jRepository<SkillEntity, String> {

    @Query("""
        MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
        RETURN s.skillId AS skillId, s.name AS name
        """)
    SkillNameView findSkillName(
        @Param("tenantId") String tenantId,
        @Param("skillId") String skillId
    );

    @Query("""
        MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
        MATCH (s)-[:REQUIRES]->(dep:Skill)
        WHERE dep.tenantId = $tenantId
        RETURN dep.skillId AS skillId, dep.name AS name
        ORDER BY skillId
        LIMIT $limit
        """)
    List<SkillNameView> findDirectPrerequisites(
        @Param("tenantId") String tenantId,
        @Param("skillId") String skillId,
        @Param("limit") long limit
    );
}

interface SkillNameView {
    String getSkillId();
    String getName();
}
```

Đây là **mẫu định hướng**; projection interface và cách ánh xạ alias từ một `@Query` tùy Spring Data Neo4j/Commons version, vì thế phải kiểm thử mapping thực của project. Khi muốn bảo đảm tuyệt đối loại dữ liệu được nạp, dùng DTO với query trả scalar và mapping tường minh qua native Driver hoặc `Neo4jClient`; đừng suy từ tên “projection” rằng framework luôn chỉ lấy đúng 2 field ở mọi tình huống.

### 10.1. Projections có thể làm giảm tải, nhưng phải đo

- **Closed interface projection:** có thể giúp giới hạn property cần đọc/mapping ở một số repository query; cơ chế tối ưu phụ thuộc thư viện, truy vấn và nested projection.
- **Nested projection:** nếu chứa `List<SkillProjection> prerequisites`, vẫn có thể khiến Cypher/mapping tải quan hệ tương ứng. Nó không tự giới hạn fan-out.
- **DTO custom query:** trả đúng scalar (ID/name) trong Cypher rồi map theo kết quả, dễ kiểm toán payload hơn.
- **Open projection/SpEL:** có thể cần entity backing hoặc tính toán trên object tùy cách sử dụng; đừng xem mọi projection là tối ưu tải.

Tóm lại, **đọc query thực tế** và dùng `EXPLAIN`/`PROFILE` để xác minh scope thay vì chỉ đọc Java return type.

## 11. Lưu entity graph: rủi ro xảy ra khi `save` không phải patch một property

Đây là trọng tâm khác với hiệu năng traversal: khi entity có `@Relationship`, thao tác `repository.save(entity)` không nhất thiết chỉ lưu các property scalar của root. Spring Data Neo4j phải xử lý trạng thái entity và **relationships được ánh xạ**, đồng thời có các quy tắc lưu graph theo phiên bản.

Xét tình huống:

```text
Database trước update:
  spring -[:REQUIRES]-> java
  spring -[:REQUIRES]-> http

DTO API nhận:
  { "name": "Spring Framework" }

Java dựng SkillEntity:
  id = "t1:spring"
  name = "Spring Framework"
  prerequisites = []  // field mặc định là collection rỗng

Repository:
  save(partialSkill)
```

**Sai lầm:** xem `prerequisites=[]` của object mới như một trạng thái không quan tâm/không thay đổi, trong khi persistence mapper có thể diễn giải nó như trạng thái quan hệ mong muốn. Tùy cơ chế SDN và tình trạng entity load, thao tác lưu có thể gây **xóa/đồng bộ các relationship hiện có** hoặc ghi các entity liên quan không mong đợi.

Không nên khẳng định tất cả SDN version luôn xóa mọi relationship rỗng; semantics phụ thuộc mapping, trạng thái object và đường save. **Nhưng chính sự không chắc chắn đó là lý do phải dùng lệnh patch có phạm vi rõ khi chỉ sửa scalar.**

### 11.1. Hiểm họa từ entity “cắt bớt” và truy vấn custom

Một custom `@Query` có thể chỉ trả root hoặc một phần relationship. Nếu ứng dụng coi object nhận được là **toàn bộ graph** rồi ghi lại:

1. Những quan hệ không được nạp có thể không có mặt trong object.
2. Mapper có thể không phân biệt “quan hệ không được tải” và “quan hệ muốn xóa” nếu code/snapshot không cung cấp thông tin tương ứng.
3. Một thao tác `save` có thể diễn giải **tập quan hệ không đầy đủ** thành trạng thái cuối.
4. Ứng dụng có thể bị mất cạnh hoặc phát sinh nhiều lệnh ghi ngoài ý định.

Do đó: **entity được tải phục vụ một projection hạn chế không phải là lệnh thay thế toàn bộ graph**. Với update một property, giữ command query chỉ update property. Với update quan hệ, phải định nghĩa rõ **add/remove/replace** và hậu điều kiện.

### 11.2. Rủi ro ghi lan theo đối tượng liên kết

Nếu object `root.prerequisites` chứa những `SkillEntity` khác, ORM/mapper có thể phải xử lý các node/relationships này theo save semantics. Một graph lớn hoặc có cycle khiến lượng công việc ghi và locking tăng, dù yêu cầu API chỉ đổi một tên. Khi update một relationship, không nên gắn toàn bộ graph của `root` rồi gọi save chỉ để “tiện”.

**Định nghĩa an toàn:** command nào thay đổi node nào, relationship nào, theo đúng direction/type, trong transaction nào, và khi request lặp thì có tạo side effect ngoài ý định không?
## 12. Sửa một property: câu Cypher có phạm vi rõ an toàn hơn lưu graph một phần

Khi HTTP `PATCH /skills/{id}` chỉ đổi `name`, hãy viết **mutation nhắm đúng root node**, không tạo entity với relationship collection rỗng rồi `save`.

```cypher
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
SET s.name = $newName
RETURN s.skillId AS skillId, s.name AS name;
```

Câu lệnh này không yêu cầu traversal `REQUIRES`, không dựng graph trong Java, không xóa relationship. Nếu hệ có version để chống ghi đè đồng thời, thêm điều kiện và tăng version:

```cypher
MATCH (s:Skill {
  tenantId: $tenantId,
  skillId: $skillId,
  version: $expectedVersion
})
SET s.name = $newName,
    s.version = s.version + 1
RETURN s.skillId AS skillId,
       s.name AS name,
       s.version AS version;
```

Khi không có row trả về, cần phân biệt **node không tồn tại**, **không có quyền** hoặc **version conflict** theo chính sách; không suy mọi trường hợp là `404`. Với hệ yêu cầu không cho concurrent writers làm sai version, xác minh lock/transaction semantics của Neo4j theo đường thực thi; một điều kiện đọc riêng rồi ghi ở transaction khác **không** bảo đảm CAS.

### 12.1. Java Driver: managed write transaction cho đúng trường

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Result;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.TransactionConfig;
import org.neo4j.driver.Values;

import java.time.Duration;

record SkillName(String skillId, String name) {}

final class SkillPatchAdapter {
    private final Driver driver;

    SkillPatchAdapter(Driver driver) {
        this.driver = driver;
    }

    SkillName rename(
            String tenantId,
            String skillId,
            String newName) {

        try (Session session =
                 driver.session(SessionConfig.forDatabase("neo4j"))) {

            return session.executeWrite(tx -> {
                Result result = tx.run("""
                    MATCH (s:Skill {
                      tenantId: $tenantId, skillId: $skillId
                    })
                    SET s.name = $newName
                    RETURN s.skillId AS skillId, s.name AS name
                    """, Values.parameters(
                    "tenantId", tenantId,
                    "skillId", skillId,
                    "newName", newName
                ));

                if (!result.hasNext()) {
                    throw new IllegalArgumentException(
                        "Skill not found or not accessible");
                }

                var row = result.next();
                return new SkillName(
                    row.get("skillId").asString(),
                    row.get("name").asString()
                );
            }, TransactionConfig.builder()
                .withTimeout(Duration.ofSeconds(2))
                .build());
        }
    }
}
```

**Giải thích:**

- `Driver` phải sống dài hạn, được tái sử dụng qua nhiều request; `Session` là đối tượng ngắn hạn và không dùng đồng thời trên nhiều thread.
- `executeWrite` quản lý write transaction; transaction callback có thể được **thử lại** khi gặp lỗi tạm thời mà driver cho phép. Vì thế không gửi email, publish event với ID mới hoặc cộng metric nghiệp vụ bên trong callback.
- Câu query dùng **tham số** thay vì ghép chuỗi từ input; label/type của query là phần cấu trúc do developer kiểm soát.
- Kết quả trả là DTO chứa đúng ID/name; không xuất node entity đầy đủ hay relationships ra JSON.
- `withTimeout` không thay thế overall HTTP deadline, thời gian chờ pool và retry policy.
- Code minh họa không giải quyết authorization đầy đủ: `tenantId` cần đến từ auth context và quyền sửa tên phải được kiểm tra trước/ở đường query thích hợp.
- Với patch quan trọng, cân nhắc `@Version`/version CAS và idempotency theo request; lệnh này chỉ cho thấy **phạm vi ghi**.

### 12.2. Đổi tên và đồng bộ projection ngoài Neo4j

Nếu MongoDB lưu nguồn chuẩn skill và Neo4j là read model, việc đổi tên trên Neo4j **không nên là command nguồn chuẩn**. Hãy ghi thay đổi trong MongoDB cùng event/outbox, rồi worker cập nhật Neo4j bằng ID/version cố định. Ngược lại, nếu Neo4j là nguồn chuẩn cho quan hệ skill, phải định nghĩa rõ những gì được commit ở Neo4j và cách đồng bộ Redis/Cassandra/MongoDB theo eventual consistency. Không có transaction Java ngầm bao trùm các datastore.

## 13. Thêm một relationship: không cần lưu lại toàn bộ danh sách prerequisite

Nghiệp vụ: skill `spring` vừa được cấu hình yêu cầu thêm skill `testing`. Một cách nguy hiểm là tải toàn bộ prerequisites, thêm phần tử vào `Set`, rồi gọi `save(root)` mà không kiểm soát graph sâu hoặc concurrent editors.

Cách có phạm vi rõ:

```cypher
MATCH (root:Skill {
  tenantId: $tenantId, skillId: $skillId
})
MATCH (dep:Skill {
  tenantId: $tenantId, skillId: $requiredSkillId
})
MERGE (root)-[:REQUIRES]->(dep)
RETURN root.skillId AS skillId,
       dep.skillId AS requiredSkillId;
```

**Ưu điểm:** query chỉ tìm **hai node theo khóa** và thêm/giữ **một quan hệ loại REQUIRES** giữa chúng. Nó không yêu cầu tải mọi relationship khác của root.

**Nhưng vẫn cần điều kiện:**

1. `root` và `dep` phải là node phù hợp, trong cùng tenant được phép.
2. Khóa nghiệp vụ phải được bảo vệ bằng constraint/version/transaction phù hợp để `MATCH` không khớp nhiều node trùng.
3. Nếu cặp node đã có nhiều cạnh `REQUIRES` trước đó, `MERGE` không tự dọn trùng lịch sử; cần kiểm tra dữ liệu.
4. Nếu hai transaction đồng thời tạo cạnh chưa có, `MERGE` không nên được xem là ràng buộc uniqueness tuyệt đối nếu chưa thiết kế locking/constraint phù hợp.
5. Nếu nghiệp vụ không cho phép dependency cycle, phải kiểm tra việc thêm cạnh có tạo chu trình không và xử lý race giữa hai writers. Một lần `MATCH path` ở ngoài transaction không đủ.
6. `MERGE` chỉ ngăn thao tác tạo mới khi pattern đã khớp theo semantics; nó không tự tạo idempotency cho side effects khác như thêm điểm/thông báo.

### 13.1. Xóa một relationship cụ thể

```cypher
MATCH (root:Skill {
  tenantId: $tenantId, skillId: $skillId
})-[r:REQUIRES]->(dep:Skill {
  tenantId: $tenantId, skillId: $requiredSkillId
})
WITH collect(r) AS matchingRelationships
FOREACH (rel IN matchingRelationships | DELETE rel)
RETURN size(matchingRelationships) AS removedCount;
```

Câu này xóa **những cạnh REQUIRES khớp pattern** giữa hai node, không xóa root/dep và không quét/xóa tất cả prerequisites của root. Nếu có nhiều cạnh trùng, `removedCount` có thể lớn hơn 1; cần xác định policy trước khi cho phép duplicate.

**Cẩn thận `DETACH DELETE`:** nó có thể xóa node **và mọi relationship gắn với node đó**. Không dùng `DETACH DELETE root` để “xóa một liên kết” — có thể phá toàn bộ phần graph liên quan. Việc xóa node thực sự phải có workflow riêng, quyền và chính sách dữ liệu phù hợp.

### 13.2. Tạo relationship với property

Một số quan hệ có thông tin riêng, ví dụ `(:Learner)-[:ENROLLED_IN {status, joinedAt}]->(:Course)`. Không cần tải cả người học và danh sách mọi khóa để sửa trạng thái đăng ký:

```cypher
MATCH (u:Learner {
  tenantId: $tenantId, learnerId: $learnerId
})
-[enrollment:ENROLLED_IN]->
(c:Course {
  tenantId: $tenantId, courseId: $courseId
})
SET enrollment.status = $status
RETURN enrollment.status AS status;
```

Cách làm này giảm phạm vi của mutation và tránh sử dụng entity relationship collection làm nguồn sự thật cho một update nhỏ. Với schema cho phép một learner đăng ký course nhiều lần theo lịch sử, **khóa quan hệ nghiệp vụ** cần rõ hơn một cặp node.

## 14. Thay toàn bộ tập quan hệ là một operation khác với add/remove

Có các API khác nhau:

| API / ý định | Phạm vi | Cách phù hợp |
| --- | --- | --- |
| `PATCH /skills/spring/name` | Chỉ một property | `MATCH ... SET s.name` |
| `POST /skills/spring/prerequisites/testing` | Thêm đúng một cạnh | `MATCH` 2 node + `MERGE` 1 relationship |
| `DELETE /skills/spring/prerequisites/testing` | Xóa đúng một cạnh | `MATCH` cạnh có type/đích + `DELETE r` |
| `PUT /skills/spring/prerequisites` | **Thay thế toàn bộ tập** | Phải xác thực toàn bộ danh sách, version và transaction |
| `DELETE /skills/spring` | Xóa node theo policy | Workflow riêng, kiểm tra quyền/inbound edges và dữ liệu liên quan |

**`PUT` thay toàn bộ** là một thay đổi phá hủy có thể đúng nghiệp vụ nhưng phải được gọi tên đúng. Nếu client gửi danh sách rỗng, đó có phải lệnh xóa hết prerequisite hay do UI chỉ gửi một subset vì đang phân trang? Nếu server không biết, không được tự suy.

### 14.1. Quy trình replace an toàn hơn

Một thao tác replace cần:

1. Xác nhận client **thực sự** định thay toàn bộ tập quan hệ, không phải patch.
2. Yêu cầu `expectedVersion`/ETag để tránh người dùng B ghi đè các thay đổi của người dùng A.
3. Kiểm tra ID đầu vào, duplicate, giới hạn số lượng, tính hợp lệ của tenant và khóa tương ứng.
4. Đảm bảo những target node cần thiết tồn tại trước khi xóa quan hệ cũ.
5. Thực hiện xóa/tạo trong **một Neo4j write transaction** có ràng buộc concurrency và hậu điều kiện.
6. Tăng version/ghi audit hoặc operation ID đúng phạm vi commit.
7. Đối soát khi response timeout; retry không phát event phụ tùy ý.

Một câu Cypher thay toàn bộ collection phải được review với trường hợp danh sách rỗng và target không tồn tại. Ví dụ `UNWIND []` có thể làm pipeline không tạo row để chạy những clause phía sau; nếu xóa cạnh cũ trước đó, phải tránh trạng thái nửa vời/hiểu sai số lượng kết quả. Nên tách xác thực và kiểm soát version, chỉ apply change khi mọi precondition đã thỏa, không dựng entity object graph bị cắt rồi `save`.

### 14.2. Vì sao concurrency làm “tải rồi save” nguy hiểm?

```text
T0: Database root có prerequisites = {java, http}.
T1: Client A đọc graph: {java, http}.
T2: Client B thêm testing thành {java, http, testing}.
T3: Client A thay name trên entity cũ rồi save,
    mapper có thể đồng bộ graph dựa trên bản {java, http}.
T4: testing có nguy cơ bị mất nếu save semantics thay thế relations.
```

Đây là **kịch bản rủi ro phụ thuộc mapper/version**, không khẳng định mọi SDN implementation chắc chắn xóa cạnh ở T3. Điểm cốt lõi: không có **version/command scope** thì object graph cũ có thể không biểu diễn đúng ý định thay đổi. Với patch một property, lệnh `SET s.name` không cần quan tâm tập prerequisites.

## 15. Domain modeling: tách entity map, DTO và command

Một thiết kế dễ bảo trì có ba kiểu model:

```java
// DTO cho HTTP GET.
record SkillSummaryDto(String skillId, String name) {}

// DTO cho PATCH, chỉ chứa những field muốn đổi.
record RenameSkillCommand(
    String skillId,
    String newName,
    long expectedVersion
) {}

// DTO cho quan hệ cụ thể.
record AddPrerequisiteCommand(
    String skillId,
    String prerequisiteSkillId,
    String operationId
) {}
```

Entity graph `SkillEntity` có thể hữu ích cho thao tác domain cụ thể, nhưng **không** nên dùng trực tiếp làm payload patch từ client. Nếu client gửi JSON không có `prerequisites`, không để framework tự tạo collection rỗng rồi dùng object đó làm trạng thái quan hệ cuối cùng.

### 15.1. Có nên dùng `@Version` trong Spring Data Neo4j?

Spring Data có cơ chế optimistic locking qua version property được hỗ trợ ở những entity/mapping tương ứng. Nếu phiên bản dự án cho phép:

```java
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Skill")
class VersionedSkillEntity {
    @Id
    String id;

    String name;

    @Version
    Long version;
}
```

Ý tưởng: giảm nguy cơ **lost update** khi hai request cùng sửa entity dựa trên trạng thái cũ. Nhưng:

- `@Version` không cho phép bạn tùy ý lưu graph một phần mà mặc định an toàn.
- Kiểm tra rõ version được tăng và so sánh khi nào, dưới đường save/mutation nào và trong phiên bản SDN đang chạy.
- Custom Cypher update **không mặc nhiên** tự đi qua optimistic-lock logic của repository; nếu tự viết CQL/Cypher, phải tự bảo vệ precondition/version.
- Có thể cần chính sách version **theo aggregate root**, không chỉ theo từng node khi update nhiều cạnh.
- Cần phân biệt lỗi version conflict với driver timeout hoặc permission error.

**Version bảo vệ cạnh tranh, còn query scope bảo vệ việc không sửa những dữ liệu không thuộc yêu cầu.** Hai biện pháp bổ trợ nhau, không thay nhau.

## 16. Java Driver 5.x: đọc đúng DTO và giới hạn bộ nhớ

Với native driver, tốt nhất là **trả scalar đúng use case** và map ngay thành DTO. Ví dụ endpoint lấy tối đa 50 prerequisite trực tiếp (một hop):

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Result;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.TransactionConfig;
import org.neo4j.driver.Values;

import java.time.Duration;
import java.util.ArrayList;
import java.util.List;

record PrerequisiteDto(String skillId, String name) {}

final class PrerequisiteReader {
    private final Driver driver;

    PrerequisiteReader(Driver driver) {
        this.driver = driver;
    }

    List<PrerequisiteDto> findDirect(
            String tenantId,
            String skillId,
            int requestedLimit) {

        int limit = Math.max(1, Math.min(requestedLimit, 50));

        try (Session session =
                 driver.session(SessionConfig.forDatabase("neo4j"))) {

            return session.executeRead(tx -> {
                Result result = tx.run("""
                    MATCH (s:Skill {
                      tenantId: $tenantId,
                      skillId: $skillId
                    })
                    MATCH (s)-[:REQUIRES]->(dep:Skill)
                    WHERE dep.tenantId = $tenantId
                    RETURN dep.skillId AS skillId,
                           dep.name AS name
                    ORDER BY skillId
                    LIMIT $limit
                    """, Values.parameters(
                    "tenantId", tenantId,
                    "skillId", skillId,
                    "limit", limit
                ));

                List<PrerequisiteDto> rows = new ArrayList<>();
                while (result.hasNext()) {
                    var record = result.next();
                    rows.add(new PrerequisiteDto(
                        record.get("skillId").asString(),
                        record.get("name").asString("")
                    ));
                }
                return List.copyOf(rows);
            }, TransactionConfig.builder()
                .withTimeout(Duration.ofSeconds(2))
                .build());
        }
    }
}
```

**Ý nghĩa quan trọng:**

- Query chỉ mở rộng **một** quan hệ `REQUIRES` và trả hai scalar cần dùng.
- `LIMIT` được gửi tới Neo4j, không chỉ cắt danh sách ở controller sau khi đã tải dữ liệu.
- Method giới hạn input xuống 50; có thể cần giới hạn lớn hơn/nhỏ hơn theo dữ liệu và SLO. `LIMIT 50` vẫn không thay thế việc đo graph fan-out/ORDER BY.
- `Result` được tiêu thụ **bên trong transaction callback**; không trả live `Result` ra ngoài để truy cập sau khi transaction/session đã đóng.
- Driver xử lý Bolt streaming/flow control theo API; vòng lặp ở Java không tự đặt trần số relationship mà server phải xem để sort/filter. Query phải có scope hợp lý.
- `executeRead` có thể retry một callback không có side effect ngoài database theo chính sách, không bảo đảm hai lần đọc cho cùng kết quả nếu graph thay đổi.
- Driver được quản lý lifecycle ở composition root, session không chia sẻ đồng thời giữa requests.
- Mỗi request cần **overall deadline**, bulkhead và authorization — 2 giây transaction timeout chưa bao gồm mọi phần của HTTP path.

### 16.1. Khi nào `Result.list()` gây vấn đề?

```java
// Chống chỉ định nếu query có thể trả hàng triệu records:
var all = tx.run("""
    MATCH p = (s:Skill)-[:REQUIRES*1..8]->(dep:Skill)
    RETURN p
    """).list();
```

`list()` materialize toàn bộ records trong một Java collection. Nếu result set lớn, heap có thể tăng mạnh, gây GC pause hoặc `OutOfMemoryError`. Nó không nhất thiết tự “tải cả đồ thị” nếu query chỉ trả 20 records, nhưng kết hợp với **Cypher không giới hạn** là bẫy lớn.

Nếu muốn xuất dữ liệu rất lớn, chuyển thành **job/export có checkpoint, streaming có giới hạn, phân trang theo khóa** thay vì cố trả một `List<Path>` toàn bộ qua HTTP. Java memory cap chỉ bảo vệ một phần; phải thiết kế Cypher tránh traversals quá rộng.

## 17. Duyệt nhiều hop trong Java: depth phải là ràng buộc ở database

Một API `GET /skills/{id}/prerequisites?depth=4` có thể cho caller chọn chiều sâu. **Đừng nội suy thẳng `depth` vào chuỗi Cypher từ input** hoặc không giới hạn nó; cấu trúc query không thể được tham số hóa tùy ý ở mọi vị trí, đặc biệt ở cú pháp variable-length truyền thống.

Một cách minh họa là **allowlist các query template với độ sâu cố định**:

```java
static String queryForDepth(int depth) {
    return switch (depth) {
        case 1 -> """
            MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
            MATCH (s)-[:REQUIRES*1..1]->(dep:Skill)
            WHERE dep.tenantId = $tenantId
            RETURN DISTINCT dep.skillId AS id LIMIT 50
            """;
        case 2 -> """
            MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
            MATCH (s)-[:REQUIRES*1..2]->(dep:Skill)
            WHERE dep.tenantId = $tenantId
            RETURN DISTINCT dep.skillId AS id LIMIT 50
            """;
        case 3 -> """
            MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
            MATCH (s)-[:REQUIRES*1..3]->(dep:Skill)
            WHERE dep.tenantId = $tenantId
            RETURN DISTINCT dep.skillId AS id LIMIT 50
            """;
        default -> throw new IllegalArgumentException(
            "Unsupported traversal depth");
    };
}
```

Đây là **mẫu giới hạn input/structure**, không phải giải pháp tối ưu mọi path. Nếu Graph của bạn có node trung gian cross-tenant, cần thêm điều kiện/constraints thích hợp để tránh đi xuyên tenant. Nếu root là supernode, ngay cả depth 3 và LIMIT 50 vẫn có thể đắt; cần profiling.

### 17.1. Vì sao không “tải hết rồi cắt 3 mức ở Java”?

- Server có thể đã mở rộng nhiều hop và sinh lượng lớn rows.
- Driver có thể đã nhận nhiều path/relationship qua mạng.
- Mapper có thể dựng object graph sâu, tạo vòng tham chiếu.
- Controller cắt bớt field sau đó **không hoàn tác** chi phí đã phát sinh.
- Nếu dữ liệu cross-tenant đã được đưa vào object, còn tăng nguy cơ rò qua lỗi log/serialization.

**Cắt sớm** ở query/access pattern, không chỉ ở response, là nguyên tắc quan trọng.

## 18. Read-only projection và version/freshness khi graph được cập nhật

Khi Neo4j phục vụ graph đề xuất được đồng bộ bất đồng bộ từ MongoDB nguồn chuẩn, query có phạm vi nhỏ vẫn có thể trả **dữ liệu cũ** nếu consumer chưa áp dụng event mới. Điều này khác hoàn toàn “tải cả graph”.

Ví dụ:

```text
MongoDB commit:
  skillId=spring, version=18, added prerequisite=testing

Outbox:
  eventId=e901, version=18

Neo4j projection:
  root version=17, chưa có cạnh REQUIRES testing

Java đọc Neo4j:
  danh sách prerequisite hợp lệ trong graph hiện tại,
  nhưng stale so với MongoDB nguồn chuẩn.
```

Để trả UI rõ ràng:

- Chỉ lưu/hiển thị `projectionVersion`/checkpoint khi thực sự có dữ liệu để xác minh.
- Đặt freshness budget: gợi ý có thể trễ vài giây hay nghiệp vụ cần đọc sau ghi tức thời?
- Nếu cần kết quả authoritative, đi tới nguồn chuẩn hoặc đợi checkpoint theo hợp đồng thích hợp, không chỉ bật timeout dài hơn.
- Neo4j bookmarks giúp liên kết nhân quả **giữa các session/giao dịch Neo4j** theo khả năng cluster; chúng không làm event MongoDB chưa tới Neo4j được tự áp dụng.
- Khi replay event, dùng `eventId` và version để tránh projection ghi lùi.

### 18.1. Tách consistency trong graph và consistency của projection

Một transaction Neo4j đã commit relation `spring REQUIRES testing` có thể được đọc lại theo bookmark/causal policy trong Neo4j cluster. Nhưng nếu Neo4j chưa nhận event ngoài hệ thống, bookmark không thể tạo dữ liệu chưa được ghi. Truy vấn graph đúng phạm vi và bảo đảm freshness là **hai ràng buộc độc lập**.

## 19. Retry, timeout và kết quả ghi chưa xác định

Java Driver có managed transactions, nhưng việc không nhận response **không bảo đảm** transaction chưa commit. Khi một network timeout xảy ra sau lời gọi ghi, client có thể không biết chắc trạng thái đã được lưu.

| Tình huống | Quan sát | Cần xử lý |
| --- | --- | --- |
| Query scalar trả rỗng | Không có node/quan hệ khớp trong lần đọc | Dữ liệu rỗng hợp lệ; kiểm tra quyền |
| Query traversal timeout | Không có kết quả trong thời hạn | Xem plan, fan-out, index, concurrency; không tăng timeout vô hạn |
| Lưu một cạnh rồi connection reset | Commit outcome có thể chưa rõ | Tra cứu theo operation ID/khóa nghiệp vụ, không tạo cạnh mới mù |
| Managed callback được retry | Code callback có thể thực thi thêm lần | Không side effect ngoài database bên trong callback |
| `MERGE` nhận trùng node vì thiếu constraint | Đường tìm root không còn duy nhất | Sửa dữ liệu/constraint, không coi MERGE chống trùng tuyệt đối |
| `save(partialEntity)` ghi sai phạm vi | Quan hệ có thể bị đồng bộ ngoài ý định | Chuyển sang patch/query cụ thể, test semantics mapper |
| Serialize graph entity gặp cycle | JSON lỗi hoặc response rất lớn | Tách DTO, không trả entity đầy đủ |
| Xóa bằng `DETACH DELETE` | Các cạnh gắn node bị xóa | Không dùng để sửa một quan hệ đơn lẻ |
| Neo4j projection chưa bắt kịp MongoDB | UI thấy graph cũ | Theo dõi checkpoint, replay và dữ liệu nguồn |
| Connection pool đầy vì query nặng | Latency p99 tăng/timeout | Bulkhead, limit in-flight và tối ưu query |

### 19.1. Mẫu idempotency cho một relationship add

Nghiệp vụ `AddPrerequisite(skillId,depId,operationId)` cần một **operation ID ổn định** giữa các lần gửi. Bản thân `MERGE (root)-[:REQUIRES]->(dep)` giúp tránh tạo thêm cạnh nếu cùng pattern đã tồn tại trong trạng thái đọc được, nhưng không tự loại trùng thông báo, audit event hay side effects ngoài Neo4j.

Một thiết kế mạnh hơn cần:

1. Bảo vệ uniqueness cho node (và relationship ID nếu nghiệp vụ cần).
2. Ghi nhận `operationId`/payload hash ở nơi có ranh giới commit phù hợp.
3. Nếu retry nhận trạng thái đã tồn tại, kiểm tra đó **chính là cùng ý định**, không phải một operation khác.
4. Phân biệt lời gọi thêm cạnh với lời gọi **replace toàn tập**; độ idempotent khác nhau.
5. Nếu phải đồng bộ sang Redis/Cassandra/MongoDB, dùng event/outbox với dedupe ở consumer; Neo4j transaction không commit đa hệ.

Không tuyên bố “exactly once” chỉ vì Java callback có retry policy hoặc `MERGE` trông idempotent.
## 20. Giới hạn kết nối, memory, concurrency và thời gian query

Khi một API vô tình tải nhiều relationship, vấn đề không chỉ là thời gian chạy Cypher. Hệ thống có thể phải giữ nhiều tài nguyên:

- **Neo4j server:** CPU traversal, storage/page cache, memory cho sort/aggregation/path enumeration, transaction state và kết nối.
- **Java Driver:** luồng Bolt, các records đang chờ tiêu thụ, session/transaction còn mở và connection pool.
- **Java heap:** entity graph, `List<Record>`, DTO collection, JSON serialization buffer và cache ứng dụng.
- **HTTP gateway/client:** response bytes lớn, timeout, kết nối lâu và áp lực retry.

Nếu 100 request đồng thời đều mở rộng 50.000 relationship, việc giới hạn mỗi response còn 20 item **ở cuối controller** không chặn lượng việc đã tới Neo4j.

### 20.1. Kế hoạch bảo vệ theo workload

| Workload | Mức tải phù hợp | Biện pháp |
| --- | --- | --- |
| Xem tên skill | Một node, vài scalar | Query index-anchored, DTO nhỏ, timeout ngắn |
| Danh sách prerequisite trực tiếp | Một hop, bounded response | Query cố định và limit; profile supernode |
| Lộ trình 2–3 hop | Bounded traversal, có fan-out budget | Depth allowlist, timeout, execution plan và caching phù hợp |
| Xuất mọi quan hệ của tenant | Job nền có thể rất lớn | Streaming, checkpoint, admission control và audit |
| Patch tên | Một root, vài property | Targeted `SET` + version/permission |
| Thêm một prerequisite | Một root, một đích, một cạnh | Targeted `MERGE`/constraint, dedupe operation ID |
| Replace toàn bộ prerequisites | Aggregate-level mutation phá hủy | Full validation, expectedVersion, transaction và rollback/đối soát |

Cần một **overall deadline** từ HTTP ingress đến response, không chỉ transaction timeout. Tách bulkhead cho query traversal nặng khỏi point lookup và update quan trọng, tránh export/job nền làm hết connection của API thiết yếu.

### 20.2. Không dùng connection pool để thay mọi loại backpressure

Pool giới hạn số connection trong một chừng mực nhưng một connection/transaction dài có thể giữ tài nguyên lớn. Với query Java có nhiều records và xử lý chậm:

- Số result đang chờ có thể tăng tùy cơ chế driver/Bolt/fetch.
- Transaction/session kéo dài sẽ giữ resource.
- Nếu Java làm network call ra Redis/MongoDB trong vòng đọc từng record, database resource có thể bị giữ trong suốt các cuộc gọi ngoài.
- Một cancel ở Java không bảo đảm server chưa thực hiện bất kỳ phần công việc nào.

Do đó, ánh xạ DTO nhanh và tiêu thụ dữ liệu trong phạm vi transaction ngắn, sau đó thực hiện những tác vụ ngoài DB theo cơ chế được thiết kế. Với tập lớn, dùng job/stream có giới hạn và checkpoint thay vì mở transaction rất lâu để chạy mọi thứ.

## 21. Ma trận kiểm thử: đọc đúng phạm vi và ghi không làm mất quan hệ

Không chỉ test controller trả status 200. Cần kiểm tra **trạng thái graph trước và sau**, SQL/Cypher thực tế, lượng record và số cạnh.

| Kiểm thử | Dữ liệu/điều kiện | Kỳ vọng |
| --- | --- | --- |
| Đọc skill summary | Root có 100 prerequisite | Query trả ID/name; không yêu cầu trả 100 node liên quan |
| Đọc prerequisite một hop | Root có 5 cạnh | Chỉ trả tối đa limit, đúng direction/type |
| Root supernode | Root có 100.000 cạnh | Không làm vượt memory, deadline và p99 đã định |
| Truy vấn depth=3 | Graph có chu trình và nhiều đường tới một đích | Chặn depth vượt allowlist, phân biệt unique node vs path |
| Chuỗi `OPTIONAL MATCH` | Course có 15 skill và 1.000 learner | Phát hiện 15.000 rows thay vì hai danh sách độc lập |
| `findAll()` entity lớn | 50.000 node có relationship map | Không đưa vào đường HTTP nóng; sử dụng query/projection phù hợp |
| Jackson serialize entity hai chiều | `A REQUIRES B` và reverse mapping | Không trả graph entity trực tiếp; DTO nhỏ, không recursion |
| Patch tên | Root có `{java,http}` | Sau đổi tên vẫn đúng hai cạnh |
| Add `testing` | Root có `{java,http}` | Sau ghi là `{java,http,testing}`, không mất cạnh cũ |
| Remove `http` | Root có `{java,http,testing}` | Chỉ `http` biến mất; không xóa node Skill http |
| Partial entity save | Tạo entity chỉ có ID/name, collection rỗng | Test riêng SDN version: phát hiện mọi mutation relation ngoài ý định |
| Concurrent writers | A đổi tên, B thêm prerequisite | Không mất update của B; version/transaction đúng hợp đồng |
| Replace với expectedVersion cũ | B đã thêm cạnh trước A | A bị conflict, không xóa cạnh B mới thêm |
| Cross-tenant traversal | Cạnh dữ liệu thử vô tình nối t1 sang t2 | API không trả/ghi dữ liệu t2; kiểm tra trung gian |
| Lỗi write sau commit trước reply | Mất response theo fault injection | Unknown outcome được đối soát bằng operation ID |
| Projection lag | Source event version 18, Neo4j version 17 | Không khẳng định Neo4j đã mới bằng nguồn |
| Performance regression | Dữ liệu degree skew, cache lạnh/nóng | `PROFILE`/metrics phát hiện rows/DB hits tăng |

### 21.1. Test kỹ thuật đơn giản: sửa tên không được xóa cạnh

Trước khi gọi API:

```cypher
MATCH (s:Skill {tenantId: 't1', skillId: 'spring'})
      -[:REQUIRES]->(dep:Skill)
RETURN collect(dep.skillId) AS before;
```

Giả sử `before` là `["http","java"]` (thứ tự không được bảo đảm nếu không sort). Gọi endpoint sửa tên:

```text
PATCH /skills/spring/name
Body: {"name":"Spring Framework"}
```

Sau đó chạy:

```cypher
MATCH (s:Skill {tenantId: 't1', skillId: 'spring'})
      -[:REQUIRES]->(dep:Skill)
RETURN collect(dep.skillId) AS after;
```

So sánh **tập** ID: phải giống nhau. Kiểm tra thêm count/số cạnh trùng khi schema cho phép parallel relationships. Nếu test dùng `save(partialEntity)` cho kết quả khác, đó là bằng chứng cần thay đường cập nhật hoặc làm rõ mapping semantics trước khi đưa production.

### 21.2. Test đường đọc bằng record count và plan

Với lookup `GET /skills/spring`, kỳ vọng Cypher chỉ trả đúng scalar cần thiết; `PROFILE` nên cho đường seek root phù hợp và **không có traversal không cần thiết**. Với API list dependency, đặt dữ liệu có degree phân bố lệch; đo actual `Rows`, `DB Hits` và latency p99. Nếu query trả 20 nhưng `VarLengthExpand` đã sinh 200.000 hàng trước `DISTINCT`, coi đó là tín hiệu rủi ro hiệu năng.

### 21.3. Kết hợp unit test và integration test

Unit test có thể kiểm tra:

- Chặn `depth=0` hoặc `depth=100`, chỉ chọn query template được allowlist.
- Mapper chuyển một `Record` chỉ có `skillId/name` thành DTO, không cần entity graph.
- Service phân biệt `not found`, `conflict` và `unknown outcome`.
- Command patch không mang collection quan hệ rỗng mang tính thay thế.

Nhưng **unit test không xác minh được** câu query SDN sinh ra, hành vi `save` với relationship chưa tải hoặc việc Neo4j planner có chọn index/traversal như dự kiến. Phải có integration test trên phiên bản Neo4j/SDN tương ứng, với dữ liệu vòng, nhiều cạnh, tenant khác và concurrent transaction.

## 22. Bài tập thực hành: API đồ thị học tập với hai lỗi ẩn

Nền tảng học tập Java dùng Neo4j lưu skill graph. Mỗi kỹ năng có thể yêu cầu nhiều prerequisite. Một số node phổ biến có hàng trăm nghìn quan hệ theo hướng ngược. Nhóm backend đang triển khai:

```java
// Anti-pattern: trả entity trực tiếp, không giới hạn quan hệ.
@GetMapping("/skills/{id}")
public SkillEntity read(@PathVariable String id) {
    return repository.findById(id).orElseThrow();
}

// Anti-pattern: dùng cùng entity cho PATCH.
@PatchMapping("/skills/{id}")
public SkillEntity patch(
        @PathVariable String id,
        @RequestBody SkillEntity input) {
    input.setId(id);
    return repository.save(input);
}
```

Với mapping `@Relationship(REQUIRES)` trên `SkillEntity`, request PATCH chỉ gửi tên. Đồng thời, một user khác vừa thêm prerequisite `testing`.

**Câu hỏi:**

1. Chỉ ra hai lỗi độc lập của API `GET` và `PATCH` phía trên.
2. Phân biệt chi phí Cypher traversal với chi phí SDN materialization và Jackson serialization.
3. Giải thích vì sao `repository.findById` không có hợp đồng “chỉ tải hai property” chỉ từ chữ ký trả entity.
4. Viết Cypher trả `skillId,name` của node theo `tenantId,skillId`, không yêu cầu cạnh.
5. Viết Cypher trả tối đa 20 prerequisite trực tiếp, đúng hướng `REQUIRES` và giới hạn tenant.
6. Viết Java Driver 5.x `executeRead` để map result thành `SkillSummaryDto` có kích thước hữu hạn.
7. Vì sao gọi `Result.list()` cho query `RETURN p` nhiều hop có thể gây `OutOfMemoryError`?
8. So sánh `RETURN p`, `RETURN dep` và `RETURN DISTINCT dep.skillId` về đơn vị output và chi phí trung gian.
9. Viết `PATCH` chỉ đổi `name` bằng Cypher `SET`; chứng minh graph edges không thay đổi.
10. Với operation “thêm prerequisite testing”, vì sao nên dùng `MERGE` cạnh có chủ đích thay vì save lại cả collection?
11. Với operation “thay toàn bộ prerequisite”, cần expected version, validation, authorization và transaction như thế nào?
12. Giải thích chuyện gì có thể xảy ra khi client A save một entity đọc cũ sau khi client B đã thêm cạnh.
13. Trong mô hình hai chiều `prerequisites`/`requiredBy`, vì sao trả entity trực tiếp có thể gây vòng JSON?
14. Nếu graph có cycle `spring→java→oop→spring`, cần giới hạn độ sâu và xử lý traversal như thế nào?
15. Vì sao `LIMIT 20` sau `DISTINCT` không đảm bảo server chỉ duyệt 20 cạnh?
16. Khi API trả nhiều rows do hai `OPTIONAL MATCH` độc lập, làm sao phát hiện và sửa?
17. Nếu Neo4j là projection từ MongoDB outbox, bookmark Neo4j có giúp consumer bắt kịp event chưa xử lý không?
18. Thiết kế fault injection cho lỗi mất response sau khi tạo cạnh; làm sao retry không nhân đôi nghiệp vụ?
19. Đo những metric nào để phát hiện query plan regression, heap cao hoặc pool cạn?
20. Viết checklist code review để ngăn sử dụng `findAll()` hoặc `save(partialEntity)` bừa bãi.

### 22.1. Gợi ý lời giải

- **GET:** dùng DTO/projection với query trả scalar; query root theo tenant ID và skill ID, không tải entity graph chỉ để hiển thị hai trường. Đặt limit, deadline, kiểm thử JSON không lộ dữ liệu/chu kỳ.
- **PATCH:** dùng `MATCH ... SET s.name` (hoặc mutation có version) để không đồng bộ relationship collection không thuộc ý định. Entity JSON của client **không** phải trạng thái graph đầy đủ.
- **Add/remove:** thao tác đúng một cạnh trong transaction, target IDs và tenant được kiểm tra. Không dùng `DETACH DELETE` để xóa một cạnh.
- **Replace:** tên API phải thể hiện semantics thay toàn tập; cần preflight, version và test đồng thời. Không để UI chỉ gửi một page quan hệ rồi server hiểu là toàn tập mới.
- **Traversal:** root index-anchored, hướng/type đúng, bounded depth; `PROFILE` xem rows/DB hits tại Expand và Distinct.
- **Lưu:** kiểm thử cùng đúng SDN version và entity shape, vì load/save semantics có thể khác. Khi timeout, đối soát dựa trên operation ID/payload chứ không retry vô hạn.
- **Read model:** nếu Neo4j trễ hơn MongoDB source, dùng checkpoint/version và replay; bookmarks chỉ giải quyết quan hệ nhân quả trong Neo4j theo phạm vi hỗ trợ.

## 23. Checklist phát hành: kiểm soát graph theo use case

1. **Đọc hay ghi?** Đây là query hiển thị, traversal, patch node, add/remove relationship hay replace toàn bộ?
2. **Đúng mục tiêu?** Có cần node/property, path, count hay boolean? Có đang trả dư entity graph?
3. **Đúng điểm neo?** Tìm root bằng tenant và ID với index/constraint phù hợp?
4. **Đúng quan hệ?** Type, direction, depth và trung gian đã được giới hạn theo nghiệp vụ?
5. **Cardinality?** Có đo degree skew/supernode, actual Rows và DB Hits tại Expand?
6. **Hàng trung gian?** `OPTIONAL MATCH`, `CartesianProduct`, `DISTINCT` và sort có làm nở dữ liệu?
7. **Kết quả?** Giới hạn rows/bytes ở Cypher, không chỉ cắt `List` sau khi tải?
8. **Mapping?** Native Driver trả Record/Value hay SDN map `@Relationship`? Có kiểm chứng query sinh ra?
9. **Lazy loading?** Có đang giả định JPA proxy/depth API đời cũ mà SDN hiện đại không bảo đảm?
10. **DTO?** HTTP không trả entity hai chiều, tránh vòng JSON và lộ field nhạy cảm?
11. **Patch?** Chỉ sửa field được yêu cầu; không gọi `save` trên entity graph không đầy đủ?
12. **Relations?** Add/remove một cạnh khác hẳn replace toàn tập; các API có rõ semantics?
13. **Concurrency?** Version/transaction/constraint bảo vệ người dùng ghi đồng thời?
14. **Idempotency?** Operation ID ổn định, retry không tạo side effect lặp hoặc làm mất cạnh?
15. **Exception?** Phân biệt empty result, version conflict, timeout và unknown commit outcome?
16. **Transaction?** Managed callback không tạo event/side effects ngoài DB mà driver có thể retry?
17. **Deadline?** Query timeout và overall request deadline, memory budget, bulkhead và cancellation rõ?
18. **Bảo mật?** Tenant và quyền từ auth context; các node trung gian và target đúng phạm vi?
19. **Mở rộng?** Có job/export riêng cho traversal lớn; không chiếm toàn connection pool API?
20. **Khác datastore?** Neo4j source hay projection của MongoDB/Cassandra/Redis; freshness và replay thế nào?
21. **Kiểm chứng?** Integration test SDN save, concurrent writers, large graph, cycles, supernodes và tenant isolation?
22. **Vận hành?** p95/p99, graph degree, DB Hits, heap/GC, pool, write conflicts và projection lag được theo dõi?

## 24. Kết luận

**Tải graph đúng phạm vi** và **lưu graph đúng phạm vi** là hai yêu cầu bắt buộc khi tích hợp Neo4j với Java. Native Neo4j Driver chỉ trả những giá trị Cypher yêu cầu, nhưng một query `RETURN p` nhiều hop hoặc `Result.list()` không giới hạn vẫn có thể tải lượng path khổng lồ. Với Spring Data Neo4j, `@Relationship` làm entity có ý nghĩa object graph; việc đọc/lưu entity có thể kéo theo những node/cạnh liên quan tùy query và mapping. Vì thế, dùng `repository.findById`/`findAll` hay `save(partialEntity)` mà không kiểm tra dữ liệu tải và semantics lưu là rủi ro cả hiệu năng lẫn toàn vẹn graph.

Đường tiếp cận tốt là **mỗi use case một hợp đồng**: query index-anchored trả DTO nhỏ cho đọc, traversal có type/hướng/depth/budget rõ, và command Cypher nhắm đúng property/cạnh cho ghi. Dùng `EXPLAIN`/`PROFILE` đo chi phí thật; phân biệt patch, add/remove và replace; dùng transaction, version, constraint, operation ID và đối soát unknown outcome. Trong nền tảng có MongoDB, Redis, Cassandra và Neo4j, còn phải xác định source of truth và freshness: một graph được tải hiệu quả vẫn có thể stale nếu projection chưa được cập nhật.

Một API Java–Neo4j đáng tin cậy không chỉ trả đúng dữ liệu hôm nay; nó phải chứng minh rằng **không vô tình đọc quá nhiều quan hệ, không làm mất quan hệ khi lưu, không rò dữ liệu tenant khác và vẫn vận hành được khi graph lớn hoặc có sự cố**.

### Tài liệu tham khảo chính thức

- Neo4j Java Driver Manual — Sessions, transaction functions, result processing, bookmarks: https://neo4j.com/docs/java-manual/current/
- Neo4j Cypher Manual — MATCH patterns, variable-length paths và subqueries: https://neo4j.com/docs/cypher-manual/current/patterns/
- Neo4j Cypher Manual — Execution plans, EXPLAIN và PROFILE: https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/execution-plans/
- Spring Data Neo4j Reference — Mapping, relationships, repository methods, projections và saving entities: https://docs.spring.io/spring-data/neo4j/reference/
- Spring Data Neo4j Javadoc — @Node và @Relationship: https://docs.spring.io/spring-data/neo4j/docs/current/api/
- Neo4j Operations Manual — Query monitoring và resource configuration: https://neo4j.com/docs/operations-manual/current/




