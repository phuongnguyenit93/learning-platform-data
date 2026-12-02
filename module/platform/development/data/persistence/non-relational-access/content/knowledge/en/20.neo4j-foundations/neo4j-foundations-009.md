# Kế hoạch truy vấn và chi phí mở rộng quan hệ

Một ứng dụng Java dùng Neo4j để đề xuất kỹ năng tiên quyết trong lộ trình học. Truy vấn Cypher sau trông rất ngắn:

```cypher
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
      -[:REQUIRES*1..5]->(dep:Skill)
RETURN DISTINCT dep.skillId;
```

Nhưng nếu mỗi kỹ năng dẫn đến hàng chục kỹ năng khác, số lượng cạnh và đường đi cần duyệt có thể tăng rất nhanh theo độ sâu. `DISTINCT` chỉ giúp loại bản ghi trùng **sau khi chúng đã được sinh ra ở một phần kế hoạch**; nó không mặc nhiên ngăn hệ quản trị đi qua các đường đi tốn kém. Ngoài ra, nếu điểm bắt đầu `s` không được tìm qua index phù hợp, truy vấn có thể còn tốn chi phí quét node trước cả khi duyệt cạnh đầu tiên.

Bài học thuộc chương **Neo4j căn bản** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`: học cách ứng dụng Java truy cập các mô hình NoSQL gồm MongoDB (document), Redis (key–value), Cassandra (wide-column) và Neo4j (graph), đồng thời đánh giá driver, đọc/ghi, chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi. Ở đây tập trung vào **kế hoạch thực thi Cypher và chi phí mở rộng quan hệ**: cách đọc `EXPLAIN`/`PROFILE`, chỉ mục cho node bắt đầu, cardinality/fan-out, `Expand(All)`/`Expand(Into)`, biến độ dài đường đi, supernode, lọc, giới hạn kết quả và tích hợp **Neo4j Java Driver 5.x**.

> **Ý chính:** Truy vấn graph không được đánh giá chỉ bằng số dòng Cypher hoặc số node trả về. Hãy hỏi: **bắt đầu tại node nào, bằng cách tìm nào, mỗi bước mở rộng có bao nhiêu cạnh, đi sâu bao nhiêu bước, tạo bao nhiêu hàng trung gian và lúc nào mới áp dụng lọc?**

## 1. Graph traversal có ưu thế, nhưng không miễn phí

Neo4j mô hình hóa dữ liệu thành **node**, **relationship** và **property**. Khi đã biết một node bắt đầu, đi qua những relationship trực tiếp của node đó thường rất tự nhiên. Điều này là lý do Neo4j phù hợp cho bài toán đề xuất, phụ thuộc kỹ năng, đường đi, phân quyền theo quan hệ và mạng lưới tương tác.

Tuy nhiên, “đi quan hệ nhanh” không đồng nghĩa “đi bao nhiêu cũng nhanh”. Một graph có hàng triệu node và hàng trăm triệu cạnh vẫn có thể phục vụ tốt truy vấn **một bước từ một node chọn lọc**, trong khi truy vấn **mở rộng năm hoặc sáu bước từ node cực lớn** tạo số lượng đường đi vượt khả năng của endpoint.

```mermaid
flowchart LR
  U["Skill: spring"] -->|REQUIRES| J["Skill: java"]
  U -->|REQUIRES| H["Skill: http"]
  J -->|REQUIRES| O["Skill: oop"]
  J -->|REQUIRES| C["Skill: collections"]
  O -->|REQUIRES| T["Skill: types"]
  C -->|REQUIRES| T
```

Trong graph trên, từ `spring` tới `types` có thể có **nhiều đường đi**. Nếu mục tiêu là “danh sách kỹ năng duy nhất”, ta không nên nhầm *số đường đi* với *số kỹ năng*. Nếu mục tiêu là “mọi lộ trình giải thích phụ thuộc”, bản thân số đường đi là kết quả cần kiểm soát bằng giới hạn độ sâu và chi phí.

### 1.1. Năm loại chi phí thường gặp

| Loại chi phí | Biểu hiện | Cách quan sát |
| --- | --- | --- |
| **Tìm node xuất phát** | Quét label hoặc tìm qua index | Operator `NodeByLabelScan`, `NodeIndexSeek`… |
| **Mở rộng relationship** | Đọc cạnh theo hướng/loại và sinh node kế tiếp | `Expand(All)`, `Expand(Into)`, các operator biến độ dài |
| **Cardinality trung gian** | Một hàng đầu vào tạo nhiều hàng đầu ra | `Rows`, `Estimated Rows` tại mỗi operator |
| **Tái xử lý/sắp xếp** | `DISTINCT`, `ORDER BY`, `collect`, join | `Distinct`, `Sort`, `Aggregation`, memory |
| **Giao tiếp/tài nguyên** | CPU, page cache, disk, memory, thời gian và kết nối | `DB Hits`, page cache, allocated memory, latency |

Không có một con số “mỗi relationship tốn X ms” phổ quát. Chi phí phụ thuộc dữ liệu, degree distribution, index, mô hình storage, trạng thái cache, query runtime, server hardware và tải đồng thời.

## 2. Bộ dữ liệu minh họa: kỹ năng và quan hệ tiên quyết

Giả sử nền tảng học tập lưu:

- `(:Skill {tenantId, skillId, name, active})`: một kỹ năng trong tenant.
- `(:Course {tenantId, courseId, title})`: khóa học.
- `(:User {tenantId, userId})`: người học.
- `(Skill)-[:REQUIRES]->(Skill)`: skill bên trái **yêu cầu** skill bên phải.
- `(User)-[:ENROLLED_IN]->(Course)` và `(Course)-[:TEACHES]->(Skill)`: quan hệ phục vụ gợi ý.

Trước tiên tạo index cho thao tác tìm node theo cặp `tenantId, skillId`:

```cypher
CREATE RANGE INDEX skill_identity_lookup IF NOT EXISTS
FOR (s:Skill)
ON (s.tenantId, s.skillId);
```

Index trên hai property hỗ trợ một số pattern tìm kiếm dựa trên cặp giá trị. Nếu nghiệp vụ còn cần **duy nhất** cặp khóa, range index đơn thuần **không** phải unique constraint; cần ràng buộc uniqueness được Neo4j edition/version hỗ trợ, đánh giá dữ liệu trùng trước khi tạo. Đừng tạo cả hai cấu trúc trùng chức năng mà không xem chỉ mục backing cho constraint.

Dữ liệu ví dụ (chỉ dùng trong môi trường luyện tập):

```cypher
UNWIND [
  {id: 'spring', name: 'Spring'},
  {id: 'java', name: 'Java'},
  {id: 'http', name: 'HTTP'},
  {id: 'oop', name: 'OOP'},
  {id: 'collections', name: 'Collections'},
  {id: 'types', name: 'Type systems'}
] AS item
MERGE (s:Skill {tenantId: 't1', skillId: item.id})
SET s.name = item.name, s.active = true;

MATCH (spring:Skill {tenantId: 't1', skillId: 'spring'})
MATCH (java:Skill {tenantId: 't1', skillId: 'java'})
MATCH (http:Skill {tenantId: 't1', skillId: 'http'})
MATCH (oop:Skill {tenantId: 't1', skillId: 'oop'})
MATCH (coll:Skill {tenantId: 't1', skillId: 'collections'})
MATCH (types:Skill {tenantId: 't1', skillId: 'types'})
MERGE (spring)-[:REQUIRES]->(java)
MERGE (spring)-[:REQUIRES]->(http)
MERGE (java)-[:REQUIRES]->(oop)
MERGE (java)-[:REQUIRES]->(coll)
MERGE (oop)-[:REQUIRES]->(types)
MERGE (coll)-[:REQUIRES]->(types);
```

**Lưu ý:** `MERGE` tự nó không phải cơ chế chống trùng tuyệt đối trước hai transaction đồng thời nếu chưa có constraint/chiến lược ghi an toàn. Trong production cần unique constraint trên khóa nghiệp vụ phù hợp, authorization và thao tác cập nhật có kiểm soát. Dữ liệu trong bài chỉ nhằm minh họa đường traversal.

### 2.1. Nhu cầu đọc

1. Tìm đúng skill `spring` của tenant `t1`.
2. Lấy kỹ năng yêu cầu **trực tiếp** của `spring`.
3. Lấy mọi kỹ năng có thể đi tới trong tối đa ba bước.
4. Tìm các đường phụ thuộc tới `types`.
5. Giải thích vì sao một query tìm nhiều đường đi có thể chậm hơn query chỉ tìm node đích.

Những nhu cầu này có thể dùng cùng schema nhưng **kế hoạch thực thi khác nhau**, vì mục tiêu output khác nhau.

## 3. Từ Cypher sang physical execution plan

Cypher mô tả **mẫu dữ liệu cần khớp**, không phải thủ tục bắt buộc “đọc node A rồi cạnh B” theo thứ tự bạn viết. Neo4j planner có thể chọn điểm xuất phát, thứ tự join, index và các operator; query runtime thực thi các operator đó.

```mermaid
flowchart TD
  Q["Cypher MATCH + WHERE + RETURN"] --> P["Planner: statistics, indexes, cost estimates"]
  P --> E["Execution plan: seek/scan, expand, join, filter"]
  E --> R["Runtime xử lý từng operator"]
  R --> O["Rows, DB hits, memory, response"]
```

Hai bản Cypher nhìn gần giống nhau có thể có hiệu năng rất khác vì một query bắt đầu từ node chọn lọc qua index, còn query kia bắt đầu từ hàng triệu node có cùng label. Ngay cả query plan tốt trên dataset mẫu cũng có thể xuống cấp khi degree distribution thay đổi.

### 3.1. `EXPLAIN` và `PROFILE` khác nhau

```cypher
EXPLAIN
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
      -[:REQUIRES]->(dep:Skill)
RETURN dep.skillId;

PROFILE
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
      -[:REQUIRES]->(dep:Skill)
RETURN dep.skillId;
```

- **`EXPLAIN`** cho kế hoạch dự kiến, **không thực thi query**. Hữu ích để xem có index seek, scan, expand và join nào được dự đoán.
- **`PROFILE`** **thực thi query** và thu thống kê thực tế như Rows/DB Hits, tùy runtime và phiên bản. Chỉ dùng trên workload/dataset có thể chịu tải.
- **Cảnh báo nghiêm trọng:** `PROFILE` đối với query **ghi** thực sự có thể thay đổi dữ liệu. Không chạy `PROFILE CREATE`, `PROFILE MERGE`, `PROFILE DELETE` trên production chỉ để “xem kế hoạch”. Muốn xem plan của query ghi trước khi chạy, dùng `EXPLAIN` và quy trình test/migration phù hợp.

Một bản `EXPLAIN` có ước lượng tốt chưa chứng minh p99 production đạt SLO; `PROFILE` một lần cũng chưa thay thế benchmark có tải và độ lệch dữ liệu thực.

### 3.2. Các trường đọc khi mở plan

| Trường trong plan | Câu hỏi phải hỏi |
| --- | --- |
| Operator | Neo4j đang seek, scan, expand, join, sort, aggregate hay materialize? |
| `Estimated Rows` | Planner cho rằng sẽ có bao nhiêu bản ghi ở bước này? |
| `Rows` | Thực tế có bao nhiêu row đi qua operator khi profile? |
| `DB Hits` | Bao nhiêu truy cập tới storage theo quy tắc metric của runtime? |
| Page cache hits/misses (nếu hiện) | Bao nhiêu truy cập được cache và bao nhiêu cần I/O? |
| Time/memory (nếu runtime hỗ trợ) | Bước nào có thể chi phối CPU/memory? |
| Details/variables | Operator áp dụng lên label, relationship type, property hoặc biến nào? |

Tên operator, availability của metric và cách hiện plan có thể **khác theo Neo4j 4.x/5.x, query runtime hoặc phiên bản**. Không xây logic monitoring dựa cứng vào tên một operator mà không pin version.

## 4. Các operator nền tảng: tìm điểm bắt đầu trước khi duyệt cạnh

Một kế hoạch graph thường cần tìm **node đầu vào** trước, rồi mở rộng relationship. Những operator hay gặp:

| Operator / nhóm operator | Ý nghĩa khái quát | Dấu hiệu |
| --- | --- | --- |
| `NodeIndexSeek` (hoặc biến thể) | Tìm node theo điều kiện có index | Thường tốt cho khóa chọn lọc |
| `NodeIndexScan` | Duyệt phần index theo ngữ nghĩa truy vấn | Có thể đọc nhiều entry |
| `NodeByLabelScan` | Quét các node của một label | Rủi ro nếu label chứa hàng triệu node |
| `AllNodesScan` | Quét toàn bộ node | Không thích hợp cho API nóng thiếu scope |
| `Filter` | Loại row không thỏa điều kiện | Lọc sau khi expand có thể đã trả giá traversal |
| `Expand(All)` | Từ node đã biết, đi theo quan hệ tới node chưa ràng buộc | Số row tăng theo số relationship khớp |
| `Expand(Into)` | Kiểm tra quan hệ giữa **hai node đã được ràng buộc** | Có thể tránh sinh mọi node hàng xóm khi hai đầu đã biết |
| `VarLengthExpand` / biến thể | Duyệt mẫu relationship có độ dài thay đổi | Có thể sinh lượng path lớn theo depth |
| `CartesianProduct` | Kết hợp các nhóm row độc lập | Cardinality có thể nhân lên rất mạnh |
| `Sort`, `Distinct`, `Aggregation` | Sắp xếp/loại trùng/nhóm | Có thể giữ dữ liệu trung gian trong memory |

`NodeIndexSeek` không bảo đảm query tốt toàn bộ. Nếu index xác định một node rồi `Expand(All)` đi qua hàng triệu cạnh, **bước mở rộng** có thể vẫn là nút thắt.

### 4.1. Một truy vấn Cypher có thể chọn đường đi khác thứ tự viết

```cypher
MATCH (user:User)-[:ENROLLED_IN]->(course:Course)
      -[:TEACHES]->(skill:Skill)
WHERE user.tenantId = $tenantId
  AND user.userId = $userId
RETURN skill.skillId;
```

Planner có thể xuất phát từ `User` nếu index `(tenantId,userId)` chọn lọc; hoặc chọn chiến lược khác nếu thống kê cho thấy phù hợp. Thay vì đoán “MATCH viết từ trái sang phải nên Neo4j chạy từ trái”, hãy **đọc actual plan**.

### 4.2. Label scan không luôn là lỗi

Nếu label chỉ có mười node, scan có thể rẻ hơn dùng index. Ngược lại, với hàng triệu `:User`, `NodeByLabelScan` trên API lookup theo user ID là tín hiệu cần điều tra. Không ép index bằng hint trước khi đo selectivity, pattern và cấu hình planner.

## 5. Dùng index và điều kiện chọn lọc để neo truy vấn

Một điểm bắt đầu **anchor** lý tưởng có thể tìm theo khóa nghiệp vụ cụ thể, ví dụ `tenantId` và `skillId`:

```cypher
MATCH (s:Skill)
WHERE s.tenantId = $tenantId
  AND s.skillId = $skillId
RETURN s.name;
```

Khi có index phù hợp và thống kê hữu ích, Neo4j có thể chọn `NodeIndexSeek` hoặc một biến thể dùng index. Với query này, cardinality kỳ vọng thường gần 1 khi cặp khóa là duy nhất, còn điều kiện chỉ theo `active=true` có thể trả số node rất lớn.

### 5.1. Index theo điểm neo, không phải index “mọi property”

```cypher
CREATE RANGE INDEX skill_identity_lookup IF NOT EXISTS
FOR (s:Skill)
ON (s.tenantId, s.skillId);

CREATE RANGE INDEX active_courses_by_tenant IF NOT EXISTS
FOR (c:Course)
ON (c.tenantId, c.active);
```

Chỉ tạo khi query pattern và đo lường chứng minh cần thiết. Index chiếm bộ nhớ/đĩa và tăng chi phí ghi. Một index trên `Skill.name` không tự giúp query tìm `Skill.skillId`. Một index theo cặp `tenantId,skillId` cần được xét theo **điều kiện thực tế**, không giả định mọi phép lọc, sort hay prefix đều được tối ưu như một index quan hệ đa năng.

### 5.2. Index trên node và relationship không thay thế nhau

Neo4j có các loại index trên node và, trong những phiên bản tương ứng, index cho **relationship property**. Tuy nhiên:

- Đường `(s)-[:REQUIRES]->(dep)` sau khi biết `s` thường dựa vào các relationship kề node, không phải tự động nhờ một index trên `dep.name`.
- Nếu query chỉ bắt đầu từ `relationship property`, cơ chế/index khác có thể có ích tùy phiên bản.
- Index giúp **tìm điểm bắt đầu hoặc tập ứng viên**, không tự làm số cạnh của một supernode giảm đi.
- Relationship type, hướng và điều kiện nối là một phần quan trọng của access pattern.

### 5.3. Ràng buộc uniqueness quan trọng hơn cảm giác “MERGE là đủ”

Một hệ multi-tenant dùng `skillId` có thể trùng giữa các tenant, nên khóa nghiệp vụ là `(tenantId,skillId)`. Một range index cải thiện tìm kiếm, nhưng không ngăn dữ liệu trùng. Để bảo vệ uniqueness khi hai transaction tạo cùng skill đồng thời, cần **constraint phù hợp** với khả năng Neo4j edition/version và quy trình tạo/migration đã kiểm chứng.

Trong các thao tác cập nhật quan trọng, phải kết hợp transaction và constraint, không coi `MERGE` đơn thuần là hàng rào concurrency tuyệt đối.

## 6. Cardinality: số row có thể nhân theo bậc của graph

Giả sử một node có trung bình `b` quan hệ `REQUIRES` đi ra, và đường đi được duyệt sâu tối đa `d` bước. Trong một cây gần như không có trùng/cycle, số lần mở rộng có thể xấp xỉ:

\[
b+b^2+\cdots+b^d
\]

| Fan-out trung bình `b` | Depth `d` | Số kết quả ở các mức 1..d, theo mô hình cây |
| ---: | ---: | ---: |
| 3 | 2 | 3 + 9 = 12 |
| 5 | 3 | 5 + 25 + 125 = 155 |
| 10 | 4 | 10 + 100 + 1.000 + 10.000 = 11.110 |
| 20 | 4 | 20 + 400 + 8.000 + 160.000 = 168.420 |
| 50 | 3 | 50 + 2.500 + 125.000 = 127.550 |

Đây là **trực giác về sự bùng nổ số đường đi**, không phải công thức dự báo chính xác cho mọi query Neo4j. Graph có node trùng, cycle, relationship lặp, hướng/loại khác nhau, điều kiện lọc và tối ưu của runtime; số endpoint khác nhau có thể thấp hơn số **path** được tìm. Nhưng table cho thấy vì sao tăng depth từ 3 lên 4 với fan-out lớn có thể khiến chi phí nhảy theo cấp số nhân.

### 6.1. Tìm 1.000 node đích không đồng nghĩa chỉ tạo 1.000 row

```cypher
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
MATCH p = (s)-[:REQUIRES*1..4]->(dep:Skill)
RETURN DISTINCT dep.skillId;
```

Có thể có 1.000 `dep` duy nhất nhưng hàng chục nghìn đường đi `p` đến chúng. `DISTINCT` loại trùng kết quả nhưng không nhất thiết tránh sinh nhiều path trong các operator trước đó.

**Nếu mục tiêu là reachability**, tránh bắt buộc trả cả đối tượng `p` khi không cần. Nếu cần từng lộ trình cụ thể, phải **giới hạn** số đường và chấp nhận rằng output bản thân có thể rất lớn.

### 6.2. Cardinality estimate lệch tạo kế hoạch kém

Planner dựa trên thống kê/selectivity để ước lượng số row. Nếu phần lớn node có degree 2 nhưng 1% node có degree 100.000, một giá trị trung bình có thể che rủi ro **supernode**. Plan tối ưu với node bình thường chưa chắc tối ưu với node nổi tiếng hoặc tenant lớn.

Khi profile, so sánh **Estimated Rows vs Rows** ở đúng operator phát sinh chênh lệch, thay vì chỉ nhìn tổng thời gian truy vấn.

## 7. `Expand(All)` và `Expand(Into)`: biết một đầu hay biết cả hai đầu

Giả sử đã biết skill `spring`, cần lấy các dependency trực tiếp:

```cypher
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
      -[:REQUIRES]->(dep:Skill)
RETURN dep.skillId;
```

Sau khi tìm `s` bằng index, kế hoạch có thể dùng **`Expand(All)`**: duyệt cạnh `REQUIRES` từ `s` và trả các node đích. Với degree 20, thường có khoảng 20 candidate (trừ điều kiện khác). Với degree 500.000, cùng một dòng Cypher có thể tạo rất nhiều hàng.

Trường hợp biết **hai node cụ thể**:

```cypher
MATCH (a:Skill {tenantId: $tenantId, skillId: $fromId})
MATCH (b:Skill {tenantId: $tenantId, skillId: $toId})
MATCH (a)-[:REQUIRES]->(b)
RETURN count(*) AS edgeCount;
```

Kế hoạch có thể chọn **`Expand(Into)`** để kiểm tra có quan hệ giữa hai node đã được ràng buộc mà không cần sinh mọi node hàng xóm làm kết quả trung gian. Nhưng **không ép** Neo4j chắc chắn dùng `Expand(Into)`: planner có thể chọn cách khác theo thống kê, index và version.

### 7.1. So sánh hai câu hỏi nghiệp vụ

| Câu hỏi | Tập kết quả | Mẫu truy vấn |
| --- | --- | --- |
| “Skill X yêu cầu những skill nào?” | Tất cả láng giềng ở chiều `REQUIRES` | Mở rộng một bước từ X |
| “X có yêu cầu trực tiếp Y không?” | Có/không hoặc số cạnh giữa hai node đã biết | Tìm cả X, Y và kiểm tra quan hệ |
| “X phụ thuộc gián tiếp Y trong 4 bước không?” | Reachability trong depth bound | Bounded path/existence |
| “Hãy trả mọi đường từ X đến Y” | Một tập path có thể rất lớn | Cần giới hạn depth và cardinality |

Đừng trả **mọi path** khi endpoint chỉ cần boolean “có đường đi hay không”. Cần đặt mục tiêu output trước khi tối ưu câu Cypher.

## 8. Lọc trước hoặc sau khi expand và giới hạn quyền truy cập

Một mẫu có thể gây tốn kém:

```cypher
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
      -[:REQUIRES*1..4]->(dep:Skill)
WHERE dep.active = true
RETURN DISTINCT dep.skillId;
```

Nếu `active=false` xuất hiện nhiều ở các node trung gian, chỉ lọc **node kết thúc** chưa chắc ngăn việc mở rộng qua những node trung gian không mong muốn. Ngoài ra, với hệ multi-tenant, lọc `tenantId` ở `s` **không có nghĩa** mọi node `dep` và mọi node trung gian đều thuộc tenant đó.

### 8.1. Bộ lọc có thể được đẩy sớm, nhưng phụ thuộc biến

Nếu điều kiện chỉ dùng `s.tenantId` và `s.skillId`, planner có thể chọn node đã được index lọc sớm. Điều kiện về `dep` chỉ đánh giá được khi `dep` xuất hiện (hoặc khi planner có cách bắt đầu từ phía đó); điều kiện trên property của **từng node trung gian** cần được biểu diễn rõ trong logic traversal.

Đừng viết `WHERE` sau `MATCH` rồi mặc định “Cypher chắc chắn lọc xong tất cả trước khi expand”. Trên thực tế cần xem **physical plan**, vị trí `Filter` và các rows.

### 8.2. Tenant isolation không đến từ index

Trong hệ multi-tenant, cần:

1. Lấy `tenantId` từ **ngữ cảnh xác thực**, không tin query param bất kỳ.
2. Xác thực quyền nhìn thấy node gốc và loại relationship được phép đi.
3. Bảo đảm quá trình ghi cạnh không nối sang tenant khác trái chính sách.
4. Kiểm tra cả node trung gian khi path dài; chỉ lọc điểm đầu/cuối là không đủ cho mọi mô hình.
5. Không cấp raw Cypher từ request người dùng nếu endpoint chỉ cần một mẫu truy vấn cố định.

Ví dụ kiểm tra toàn bộ node trên path (**đúng về điều kiện trả kết quả**, nhưng có thể phải mở rộng rồi mới lọc, do đó phải đo chi phí):

```cypher
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
MATCH p = (s)-[:REQUIRES*1..3]->(dep:Skill)
WHERE all(n IN nodes(p) WHERE n.tenantId = $tenantId)
RETURN DISTINCT dep.skillId
LIMIT 50;
```

Đây **không phải biện pháp duy nhất** cho authorization: ngay cả khi đường trả kết quả đúng tenant, traversal vẫn có thể đi qua cạnh/nút sai phạm vi trước khi lọc; tốt hơn là áp quy tắc tenant khi **tạo relationship** và thiết kế access pattern/điều kiện sớm theo khả năng. Kiểm tra quyền ở cả tầng ứng dụng và mô hình dữ liệu.

## 9. Quan hệ biến độ dài: depth nhỏ khác depth không giới hạn

Để lấy dependency trong tối đa ba bước:

```cypher
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
MATCH p = (s)-[:REQUIRES*1..3]->(dep:Skill)
RETURN dep.skillId AS dependencyId, length(p) AS hops;
```

Cấu trúc `*1..3` nghĩa là mối quan hệ lặp từ **1 đến 3 cạnh** theo cú pháp Cypher variable-length cổ điển (được hỗ trợ trong các phiên bản tương ứng). Nó không đồng nghĩa query sẽ duyệt ít hơn số cạnh trong graph; nó chỉ đặt **giới hạn chiều sâu**.

Không nên tùy tiện dùng mẫu không giới hạn trên graph lớn:

```cypher
// Nguy hiểm nếu graph lớn và có nhiều đường:
MATCH p = (s:Skill {tenantId: $tenantId, skillId: $skillId})
          -[:REQUIRES*]->(dep:Skill)
RETURN p;
```

Một traversal có thể trả một lượng lớn path, gây tăng memory và thời gian phản hồi. Độ sâu nên được giới hạn theo **yêu cầu nghiệp vụ** và benchmark; không cho client đưa một số depth bất kỳ vượt mức được phê duyệt.

### 9.1. Cùng node đích, nhiều đường khác nhau

Trong graph mẫu, `types` có thể đi từ `spring` qua `java → oop` hoặc `java → collections`. Khi trả mọi đường:

```cypher
MATCH (s:Skill {tenantId: 't1', skillId: 'spring'})
MATCH (t:Skill {tenantId: 't1', skillId: 'types'})
MATCH p = (s)-[:REQUIRES*1..4]->(t)
RETURN [n IN nodes(p) | n.skillId] AS pathIds;
```

Hai đường có cùng điểm đầu và điểm cuối vẫn là **hai kết quả path**. Với kiểu variable-length truyền thống, một relationship thường không được dùng lặp lại trong **cùng một path**, nhưng node có thể xuất hiện lại tùy cấu trúc graph; không tự xem tất cả paths là simple paths không lặp node. Các hình thức quantified path/new syntax có semantics phụ thuộc phiên bản, cần kiểm tra riêng.

### 9.2. Depth là ngưỡng nghiệp vụ, không phải chỉ để hết timeout

Nếu một kỹ năng chỉ được phép có tối đa 3 cấp prerequisite, `*1..3` là ràng buộc mô hình hợp lý. Nếu hệ cần tìm đường 20 bước, việc giảm xuống 3 chỉ để query hết chậm sẽ tạo **kết quả sai**. Trong trường hợp đó cần thiết kế khác: đường tính trước, read model reachability, công cụ graph algorithm hoặc chạy job có ngân sách riêng.

## 10. Supernode, fan-out và phân phối degree lệch

Một `User` bình thường có 10 quan hệ `FOLLOWS`, nhưng tài khoản “tác giả phổ biến” có thể có 2 triệu follower. Một `Skill` gốc như “Java” có thể được hàng chục nghìn skill/lesson nhắc đến. Đây là dạng **supernode** hoặc node bậc rất cao theo một loại/hướng relationship.

| Mẫu truy vấn | Điểm nóng tiềm ẩn | Hậu quả |
| --- | --- | --- |
| `(u)-[:FOLLOWS]->(v)` | User theo dõi rất nhiều account | Nhiều neighbor rows |
| `(u)<-[:FOLLOWS]-(v)` | User nổi tiếng được rất nhiều account theo dõi | Rất nhiều cạnh đầu vào |
| `(s)<-[:REQUIRES]-(dependent)` | Skill nền tảng có lượng phụ thuộc lớn | Traversal ngược có fan-out khổng lồ |
| `(course)<-[:ENROLLED_IN]-(u)` | Course có hàng triệu người học | Duyệt tất cả enrollment để lấy top N có thể đắt |
| `(root)-[:REQUIRES*1..5]->(dep)` | Nhiều node trung gian có degree lớn | Số path tăng theo cấp số nhân |

### 10.1. Chiều quan hệ quyết định điều gì được quét

Nếu chỉ cần “skill X yêu cầu gì”, dùng hướng `(X)-[:REQUIRES]->(dep)`. Nếu cần “ai phụ thuộc vào X”, dùng hướng ngược `(other)-[:REQUIRES]->(X)`. Số cạnh đi ra và đi vào có thể chênh lệch rất lớn. **Không bỏ dấu mũi tên** rồi vô tình duyệt cả hai hướng nếu nghiệp vụ đã biết chính xác hướng.

### 10.2. Phân tầng/bucket có thể giúp nhưng tạo trade-off

Nếu một course có quá nhiều enrollment và API luôn truy vấn “enrollment mới theo tháng”, có thể:

- Lưu thời gian trên quan hệ và tạo access path tương ứng khi phù hợp.
- Tách mô hình hoặc thêm node bucket theo ngày/tháng để điều hướng tới tập nhỏ hơn.
- Duy trì projection theo `(tenant,course,month)` phục vụ dashboard.
- Phân biệt truy vấn “đếm tất cả” và “liệt kê 20 mới nhất” — không bắt đầu bằng việc duyệt mọi quan hệ rồi mới `ORDER BY`.

Nhưng **không** tách node/bucket chỉ theo suy đoán: cần đo chi phí write, traversal thêm hop, đồng bộ, dedupe và tính nhất quán của projection.

### 10.3. Mở rộng từ supernode có thể vẫn hợp lý khi output bản thân rất lớn

Nếu yêu cầu là xuất **toàn bộ hai triệu follower** vào một job nền, đọc nhiều quan hệ có thể là chi phí bắt buộc của bài toán. Sai lầm nằm ở chỗ chạy nó trong HTTP request có deadline 500 ms, hoặc trả tất cả dữ liệu cùng lúc trong một list Java mà không phân trang/streaming.
## 11. `OPTIONAL MATCH` và tích số hàng ngoài ý muốn

`OPTIONAL MATCH` là phép ghép có tính chất “nếu không khớp, giữ hàng gốc và điền null cho biến mới”. Nhưng nếu **có nhiều quan hệ khớp**, nó vẫn sinh **nhiều hàng**. Hai nhánh optional độc lập cùng xuất phát từ một node có thể nhân số kết quả theo số cạnh từng nhánh.

Giả sử `Course c17` có 10 skill được dạy và 100 user đăng ký. Truy vấn:

```cypher
MATCH (c:Course {tenantId: $tenantId, courseId: $courseId})
OPTIONAL MATCH (c)-[:TEACHES]->(s:Skill)
OPTIONAL MATCH (c)<-[:ENROLLED_IN]-(u:User)
RETURN c.courseId, s.skillId, u.userId;
```

Nếu cả hai nhánh đều khớp, có thể tạo **10 × 100 = 1.000 row** cho một course. Nếu dùng `collect(s)` và `collect(u)` một cách ngây thơ ở cuối, các phần tử có thể xuất hiện lặp lại rất nhiều lần.

### 11.1. Khi cần hai danh sách độc lập

Có thể gom các nhánh **riêng** bằng các subquery được thiết kế phù hợp phiên bản Cypher, hoặc thực hiện hai query có phạm vi rõ ràng. Ví dụ đơn giản, dùng hai request Cypher đọc riêng:

```cypher
MATCH (c:Course {tenantId: $tenantId, courseId: $courseId})
      -[:TEACHES]->(s:Skill)
RETURN s.skillId;

MATCH (c:Course {tenantId: $tenantId, courseId: $courseId})
      <-[:ENROLLED_IN]-(u:User)
RETURN u.userId;
```

Hai query riêng không tự tạo snapshot chung; nếu một API cần đọc nhất quán hai danh sách trong **cùng transaction**, hãy chạy chúng trong cùng transaction/session theo read semantics được hỗ trợ. Còn nếu chỉ cần **count** thay vì danh sách toàn bộ, đừng tạo những mảng khổng lồ rồi gọi `size()`: hãy thiết kế query đếm có phạm vi rõ ràng và đo số quan hệ cần duyệt.

### 11.2. `WHERE` sau `OPTIONAL MATCH` cần hiểu ngữ nghĩa

Điều kiện được gắn với một `OPTIONAL MATCH` có thể lọc những mẫu quan hệ khớp mà vẫn giữ hàng gốc theo ngữ nghĩa optional. Nếu đặt `WHERE` tại một đoạn khác hoặc dùng biến null sai cách, có thể vô tình biến lựa chọn optional thành lọc bắt buộc và bỏ mất hàng gốc.

Ví dụ muốn giữ course ngay cả khi chưa có skill active:

```cypher
MATCH (c:Course {tenantId: $tenantId, courseId: $courseId})
OPTIONAL MATCH (c)-[:TEACHES]->(s:Skill)
WHERE s.active = true AND s.tenantId = $tenantId
RETURN c.courseId, s.skillId;
```

Kết quả có thể có một row với `s` bằng null nếu không có skill active phù hợp. Đừng thêm điều kiện `WHERE s.active=true` ở vị trí khác mà không xác định chính xác hành vi muốn có. Kiểm thử cả trường hợp course không có relationship.

## 12. `CartesianProduct`: hai mẫu không nối có thể nhân nhau

```cypher
MATCH (u:User {tenantId: $tenantId})
MATCH (s:Skill {tenantId: $tenantId})
RETURN u.userId, s.skillId;
```

Hai mẫu không có quan hệ nối. Với 10.000 user và 50.000 skill, tập tổ hợp logic có thể lên tới **500 triệu cặp**. Planner có thể chọn `CartesianProduct` hoặc kế hoạch kết hợp tương đương. Một `LIMIT 10` có thể giúp dừng sớm trong một số plan, nhưng **không sửa được mục tiêu query** nếu API thật sự cần cặp có quan hệ.

Nếu ý định là “skill mà user đang học”, viết đúng mẫu:

```cypher
MATCH (u:User {tenantId: $tenantId, userId: $userId})
      -[:ENROLLED_IN]->(c:Course)
      -[:TEACHES]->(s:Skill)
WHERE c.tenantId = $tenantId
  AND s.tenantId = $tenantId
RETURN DISTINCT s.skillId;
```

Truy vấn này dùng quan hệ để giới hạn cặp hợp lệ; `DISTINCT` vẫn có chi phí khi một skill được dạy bởi nhiều course. Nếu cần mọi (user, skill) trên toàn tenant, vẫn là yêu cầu rất lớn; dùng job/analytics theo ngân sách, không ép tất cả vào HTTP response.

### 12.1. Cartesian product có thể là chủ đích

Ví dụ tính mọi tổ hợp nhỏ giữa ba option và bốn variant có thể chủ đích tạo tích Descartes. Vấn đề là **cardinality không được kiểm soát**, không phải mọi operator `CartesianProduct` đều là bug. Cần hiểu kích thước hai phía và ngữ nghĩa query.

## 13. `DISTINCT`, `collect` và aggregation: lọc trùng không xóa chi phí traversal

Ví dụ muốn một danh sách kỹ năng phụ thuộc duy nhất:

```cypher
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
MATCH (s)-[:REQUIRES*1..4]->(dep:Skill)
RETURN DISTINCT dep.skillId AS dependencyId
ORDER BY dependencyId;
```

`DISTINCT` thường phải nhận đủ candidate được sinh ra từ traversal (trừ các tối ưu cụ thể) rồi duy trì tập giá trị duy nhất. Nếu 300.000 path dẫn tới 10.000 node khác nhau, trả 10.000 dòng không chứng minh chỉ có 10.000 bước mở rộng.

```cypher
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
MATCH (s)-[:REQUIRES*1..4]->(dep:Skill)
RETURN collect(DISTINCT dep.skillId) AS dependencies;
```

`collect` gom dữ liệu thành **một mảng**, có thể tốn nhiều bộ nhớ. Trong Java, nhận một mảng 100.000 ID rồi trả JSON cũng có thể vi phạm giới hạn response/heap. Hãy cân nhắc **pagination theo access pattern**, query reachability, hoặc read model được cập nhật với chính sách freshness rõ ràng.

### 13.1. `count(*)` khác `count(DISTINCT dep)`

```cypher
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
MATCH (s)-[:REQUIRES*1..3]->(dep:Skill)
RETURN count(*) AS matchedPaths,
       count(DISTINCT dep) AS uniqueDependencies;
```

`matchedPaths` trong mô hình này đếm số **row khớp đường đi**; `uniqueDependencies` đếm số node đích phân biệt. Hai giá trị có thể chênh lệch lớn. Chọn đúng đơn vị báo cáo là điều kiện trước cả việc tối ưu query.

## 14. `LIMIT` và `ORDER BY`: nhỏ ở đầu ra chưa chắc rẻ ở giữa

Hai query sau có ý nghĩa **khác nhau**:

```cypher
// Trả tối đa 20 dependency sau khi mở rộng.
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
MATCH (s)-[:REQUIRES*1..4]->(dep:Skill)
RETURN DISTINCT dep.skillId
LIMIT 20;

 // Trước tiên giới hạn số skill xuất phát, rồi mới mở rộng.
MATCH (s:Skill {tenantId: $tenantId, active: true})
WITH s ORDER BY s.skillId LIMIT 20
MATCH (s)-[:REQUIRES*1..4]->(dep:Skill)
RETURN DISTINCT dep.skillId;
```

Query thứ nhất tính dependency của **một skill** rồi giới hạn kết quả (có thể có tối ưu dừng sớm tùy plan). Query thứ hai chỉ tính dependency của **20 skill đầu tiên** trong tập active. Nếu sản phẩm muốn thống kê toàn tenant, đặt `LIMIT` trước traversal làm sai kết quả.

### 14.1. Sort sau expansion có thể blocking

```cypher
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
MATCH (s)-[:REQUIRES*1..4]->(dep:Skill)
RETURN DISTINCT dep.skillId, dep.name
ORDER BY dep.name
LIMIT 20;
```

Để biết 20 tên nhỏ nhất, Neo4j có thể phải xét một tập candidate lớn trước khi chọn top 20; optimizer/runtime có thể sử dụng các biến thể top-N, nhưng **không mặc nhiên** tránh chi phí sinh candidate. Index trên `dep.name` cũng không chắc phục vụ được `ORDER BY` sau một traversal theo root.

Nếu bài toán là “20 skill trực tiếp được thêm gần đây nhất”, hãy thiết kế cách lưu timestamp/quan hệ và đường đọc thích hợp, hoặc một projection theo root, thay vì mở rộng bốn bước rồi sort toàn tập.

### 14.2. Pagination không tạo snapshot bất biến

Một UI gọi page 1 rồi page 2 trong những transaction khác nhau có thể thấy graph thay đổi giữa hai lần, sinh thiếu/trùng item. `SKIP` lớn có thể tạo chi phí bỏ qua nhiều row; giới hạn sort phải ổn định với khóa phá hòa. Với traversal nặng, pagination chỉ ở cuối query không sửa được chi phí dựng candidate. Nếu sản phẩm cần snapshot logic, phải thiết kế version/freshness/đường đọc tương ứng.

## 15. Kiểm tra tồn tại quan hệ thay vì liệt kê mọi path

Đôi khi endpoint chỉ cần **có hay không** một quan hệ:

```cypher
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
RETURN EXISTS {
  MATCH (s)-[:REQUIRES]->(dep:Skill)
  WHERE dep.tenantId = $tenantId
    AND dep.skillId = $requiredId
} AS directlyRequires;
```

Đây là ví dụ dùng **existential subquery** trong các phiên bản Cypher có hỗ trợ. Query biểu đạt **boolean**, không yêu cầu tạo danh sách path để Java tự kiểm tra. Planner có thể tối ưu theo semantics tồn tại, nhưng vẫn phải xem kế hoạch, đặc biệt nếu node gốc có degree rất cao.

Nếu cần biết có đường đi trong tối đa ba bước:

```cypher
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
RETURN EXISTS {
  MATCH (s)-[:REQUIRES*1..3]->(dep:Skill)
  WHERE dep.tenantId = $tenantId
    AND dep.skillId = $requiredId
} AS requiresWithinThreeHops;
```

Điều kiện này chỉ xác minh tenant của **điểm cuối**, không bảo vệ các node trung gian nếu graph cho phép cross-tenant edges. Cần thêm ràng buộc dữ liệu khi ghi và/hoặc điều kiện traversal thích hợp. Đồng thời, `EXISTS` không hứa thời gian O(1): trên graph có fan-out lớn hoặc đường đi khó tìm, việc tìm kiếm vẫn tốn nhiều bước.

### 15.1. Không viết mọi query dạng path khi chỉ cần node

Nếu yêu cầu là danh sách ID dependency, `RETURN dep.skillId` có thể tránh tạo và chuyển cấu trúc path nặng qua mạng. Nếu cần lý do/đường chứng minh, mới trả nodes/relationships của path với **depth và số path giới hạn**. Output thiết kế đúng giúp giảm CPU và bytes truyền về Java.

## 16. Shortest path và các biểu thức path nâng cao

Các API tìm “con đường ngắn nhất từ kỹ năng A tới B” khác với “liệt kê mọi đường trong bốn bước”. Cypher có các dạng shortest-path tùy phiên bản; ví dụ với cú pháp truyền thống:

```cypher
MATCH (start:Skill {tenantId: $tenantId, skillId: $startId})
MATCH (goal:Skill {tenantId: $tenantId, skillId: $goalId})
MATCH p = shortestPath((start)-[:REQUIRES*..5]->(goal))
RETURN [n IN nodes(p) | n.skillId] AS pathSkillIds;
```

Mẫu này tìm một đường ngắn nhất trong **giới hạn độ sâu** cho phép, không liệt kê mọi path. Nhưng:

- Không tự coi shortest-path query luôn rẻ: graph dày, nhiều nhánh và ràng buộc phức tạp vẫn có thể đắt.
- Nếu cần trọng số khác nhau (giờ học, độ khó, chi phí), **ngắn nhất theo số cạnh** không tương đương tổng trọng số nhỏ nhất.
- Cypher và Neo4j có các cú pháp shortest path/quantified path mới trong những phiên bản tương ứng; cú pháp, predicate pushdown và planner có thể khác. Pin version và kiểm tra `EXPLAIN/PROFILE` trước khi sử dụng.
- Không dùng thư viện thuật toán graph hoặc Graph Data Science (GDS) theo giả định luôn có sẵn: GDS là thành phần có yêu cầu cài đặt/quyền/tài nguyên riêng, không phải mọi deployment đều bật.

### 16.1. Chu kỳ trong graph và độ sâu không giới hạn

Nếu đường phụ thuộc cho phép `A → B → C → A`, traversal có thể gặp node đã đi qua. Các kiểu path matching có quy tắc về lặp relationship/node theo phiên bản. Đừng giả định mọi path không lặp node hoặc `DISTINCT` sẽ phát hiện cycle từ đầu. Với mô hình prerequisite, chính sách **ngăn cycle khi ghi** có thể là một invariant nghiệp vụ, cần kiểm tra trước khi tạo cạnh và có transaction/race control phù hợp.

Nếu bài toán thật sự cần reachability trên graph cực lớn, cân nhắc:

1. Giới hạn hướng và type cạnh.
2. Chọn root và đích theo index.
3. Chỉ tìm sự tồn tại hoặc một shortest path thay vì mọi path.
4. Dùng read model transitive closure/định kỳ theo một tập truy vấn nếu chi phí cập nhật chấp nhận được.
5. Tách thành job nền có deadline/checkpoint hoặc sử dụng công cụ thuật toán được quản trị.
6. Đo mức độ nhạy với graph density và supernode.

## 17. Đọc `PROFILE` theo một quy trình tối ưu có thể lặp lại

Không chỉ nhìn query trả về nhanh hay chậm. Với một query có phạm vi rõ ràng:

```cypher
PROFILE
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
MATCH (s)-[:REQUIRES*1..3]->(dep:Skill)
WHERE dep.tenantId = $tenantId
RETURN DISTINCT dep.skillId
ORDER BY dep.skillId
LIMIT 20;
```

Hãy đọc operator từ nguồn tới kết quả và đặt từng câu hỏi:

| Bước | Câu hỏi chẩn đoán | Nếu bất thường |
| --- | --- | --- |
| Tìm `s` | Có `NodeIndexSeek` hay quét toàn `:Skill`? | Kiểm tra index, selectivity, tên property và cặp tenant–ID |
| Bước expand đầu | Một root sinh bao nhiêu row? | Kiểm tra degree/type/hướng |
| Bước mở rộng 2/3 | Row có nhảy từ hàng trăm lên hàng trăm nghìn? | Giảm phạm vi, thiết kế reachability/read model |
| `Filter` | Có loại phần lớn row chỉ **sau** expand? | Đánh giá predicate pushdown, mô hình dữ liệu và traversals |
| `Distinct` | Bao nhiêu row đầu vào so với distinct output? | Có nhiều path đến cùng node; cần đổi mục tiêu output? |
| `Sort`/`Top` | Có giữ tập trung gian rất lớn? | Xem top-N, index, thứ tự và nhu cầu sort |
| Tổng `DB Hits` | Storage access lớn hơn kỳ vọng? | Xem plan node/edge operations và page cache |
| Chênh lệch estimated/actual | Planner đánh giá sai degree/selectivity? | Kiểm tra thống kê, skew, supernode, version/runtime |

**DB Hits không phải số lần đọc đĩa vật lý.** Nó là metric truy cập logic tới storage của Neo4j; nhiều truy cập có thể được page cache đáp ứng. Đánh giá cùng page cache hits/misses, memory, CPU và latency dưới tải thật.

### 17.1. Số liệu benchmark phải so sánh công bằng

So sánh các biến thể query với cùng tập node, cùng tenant, depth, loại output và tham số. Tách **cold cache** khỏi **warm cache**; tránh kết luận từ một request đầu tiên khi JVM/page cache chưa ổn định. Trên Neo4j Cluster, đo cả routing/latency client, read replicas và tính mới dữ liệu khi phiên đọc có yêu cầu nhân quả.

Một query được tối ưu từ 800 ms còn 40 ms trên graph nhỏ chưa đảm bảo luôn 40 ms khi degree của root tăng gấp 1.000 lần. Benchmark phải có **phân bố degree lệch, supernode, graph cycle, dữ liệu trùng và tải đồng thời**.

## 18. Java Neo4j Driver 5.x: query có tham số, deadline và kết quả hữu hạn

Ví dụ Java dưới dùng **Neo4j Java Driver 5.x**. `Driver` có thể dùng lại lâu dài; `Session` là đơn vị làm việc ngắn và **không dùng đồng thời trên nhiều thread**. `executeRead` thực hiện managed read transaction, có thể retry theo chính sách khi gặp lỗi tạm thời; vì thế không đưa side effect ngoài database vào transaction callback.

```java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.TransactionConfig;
import org.neo4j.driver.Values;

import java.time.Duration;
import java.util.List;

record SkillDependency(String skillId, String name) {}

final class Neo4jSkillReader {
    private final Driver driver;

    Neo4jSkillReader(Driver driver) {
        this.driver = driver;
    }

    List<SkillDependency> directDependencies(
            String tenantId, String skillId, int requestedLimit) {
        int limit = Math.min(Math.max(requestedLimit, 1), 100);

        try (Session session =
                 driver.session(SessionConfig.forDatabase("neo4j"))) {

            return session.executeRead(tx -> tx.run("""
                MATCH (root:Skill {
                    tenantId: $tenantId, skillId: $skillId
                })
                MATCH (root)-[:REQUIRES]->(dep:Skill)
                WHERE dep.tenantId = $tenantId
                RETURN dep.skillId AS skillId, dep.name AS name
                ORDER BY skillId
                LIMIT $limit
                """, Values.parameters(
                    "tenantId", tenantId,
                    "skillId", skillId,
                    "limit", limit
                )).list(record -> new SkillDependency(
                    record.get("skillId").asString(),
                    record.get("name").asString("")
                )),
                TransactionConfig.builder()
                    .withTimeout(Duration.ofSeconds(2))
                    .build()
            );
        }
    }
}
```

**Điểm cần hiểu:**

- `Driver` được tạo ở composition root từ URI/credentials/TLS đáng tin cậy và đóng khi service shutdown. Không tạo driver mới cho mỗi HTTP request.
- `SessionConfig.forDatabase("neo4j")` là tên database **minh họa**, phải dùng database thật của deployment. Không coi tên database là cơ chế tenant isolation duy nhất.
- `tenantId` lấy từ authentication/authorization context; không cho caller tự chọn tenant khác. Kiểm tra thêm quyền đọc node/cạnh theo chính sách hệ thống.
- Dùng **parameter** cho giá trị, không ghép `skillId` vào chuỗi Cypher. Các phần query structure như relationship type hoặc label cần allowlist/schema design, không nội suy chuỗi user tùy ý.
- `LIMIT` giữ số bản ghi về Java hữu hạn, nhưng **không tự bảo đảm** lượng expansion nhỏ; cần đo `PROFILE` cho root có fan-out lớn.
- `.list(...)` materialize tất cả records của query trong memory: ở đây được giới hạn 100. Với xuất dữ liệu lớn, phải có chiến lược streaming/pagination và transaction lifecycle phù hợp.
- `withTimeout(2s)` là timeout transaction do driver/server hỗ trợ theo cấu hình; **không thay thế overall HTTP deadline**, thời gian chờ pool/connection, retry hoặc mapping.
- `executeRead` managed transaction có thể retry callback khi gặp lỗi transient. Code callback chỉ đọc Neo4j và map dữ liệu; không phát email, tạo event ID mới, cộng metric nghiệp vụ hoặc ghi sang Redis/MongoDB bên trong callback.

### 18.1. Tạo và quản lý driver

```java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;

// Đọc từ secret manager / environment đã kiểm soát.
String uri = configuration.neo4jUri();
String username = configuration.neo4jUsername();
String password = configuration.neo4jPassword();

Driver driver = GraphDatabase.driver(
    uri, AuthTokens.basic(username, password)
);
// Reuse driver; đóng driver khi shutdown, không trên mỗi query.
```

`configuration` là đối tượng cấu hình **giả định** trong ứng dụng, không phải biến được định nghĩa sẵn bởi Neo4j. Production cần TLS, routing, pool size, connection timeout và readiness đúng môi trường; không log password hoặc lưu literal credential trong repository.

### 18.2. Đọc execution plan từ Java

Ngoài Browser/cypher-shell, có thể chạy `EXPLAIN` và đọc thông tin plan summary qua driver:

```java
import org.neo4j.driver.summary.ResultSummary;

String query = """
    EXPLAIN
    MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
    MATCH (s)-[:REQUIRES]->(dep:Skill)
    RETURN dep.skillId AS id
    """;

try (Session session =
         driver.session(SessionConfig.forDatabase("neo4j"))) {
    ResultSummary summary = session.run(
        query, Values.parameters(
            "tenantId", "t1", "skillId", "spring"
        )
    ).consume();

    if (summary.hasPlan()) {
        System.out.println(summary.plan().operatorType());
        // Có thể duyệt children / arguments theo API driver phù hợp.
    }
}
```

`EXPLAIN` không thực thi lệnh MATCH, nên thích hợp để xem cấu trúc plan. Muốn đọc actual rows/DB Hits cần `PROFILE` **trên môi trường được phép chạy truy vấn**. Không xây endpoint public cho người dùng tự đưa Cypher rồi gọi `PROFILE`.

### 18.3. Tránh query không giới hạn tùy ý từ Java

Một method nhận `String cypherFromUser` rồi gửi thẳng xuống database là rủi ro cả **bảo mật** lẫn **chi phí**. Cách an toàn hơn là định nghĩa query cụ thể cho từng use case, giới hạn:

- Root ID/tenant từ nguồn tin cậy.
- Relationship type/hướng được allowlist.
- Max depth xác định trước hoặc chọn từ một tập template đã review.
- Limit tối đa cho rows/paths và số input IDs.
- Timeout, concurrency cap, retry budget, quyền tối thiểu.
- Phân biệt read transaction và write transaction.
- Metrics/trace cho query class, không log dữ liệu nhạy cảm.

## 19. Kết quả chưa rõ, retry và tính nhất quán trong Neo4j Cluster

Một truy vấn đọc thuần có thể retry khi lỗi mạng tạm thời nếu còn deadline và không có side effect; nhưng **retry cùng truy vấn không tự đảm bảo cùng kết quả** khi graph có giao dịch khác đang cập nhật. Một thao tác ghi `MERGE`/`CREATE` khi mất phản hồi có thể đã commit; nếu retry tạo cạnh với ID khác, có thể làm trùng nghiệp vụ.

| Tình huống | Kết quả quan sát | Hướng xử lý |
| --- | --- | --- |
| `MATCH` không có node phù hợp | Trả 0 records | Kết quả hợp lệ; phân biệt với timeout |
| Query traversal hết transaction timeout | Exception hoặc bị hủy theo khả năng server | Giảm fan-out/depth, kiểm tra plan, không tăng timeout vô hạn |
| Client mất kết nối sau write | Outcome có thể chưa rõ | Kiểm tra bằng operation ID/constraint, không replay create mù |
| Managed transaction callback retry | Callback có thể chạy lại | Không side effect ngoài Neo4j trong callback |
| Replica đọc sau write ở cluster | Có thể cần cơ chế causal/bookmark | Không tự hứa read-your-writes nếu phiên đọc không mang quan hệ nhân quả phù hợp |
| Path query trả quá nhiều row | Memory/network áp lực | Giới hạn output, thay query shape/read model |
| Node supernode gây p99 tăng | Vùng graph quá dày | Thay mô hình/đường truy cập, bulkhead riêng |

### 19.1. Bookmarks không sửa bài toán chi phí traversal

Neo4j Driver hỗ trợ **bookmarks** để mang thông tin causal giữa các session khi cần. Đây là cơ chế giúp phiên đọc sau quan sát một điểm commit trước đó theo khả năng cluster, **không** phải cách làm `Expand(All)` ít cạnh hơn, và không đảm bảo transaction trên MongoDB/Redis/Cassandra cùng hoàn tất.

Một kiến trúc có Neo4j projection được cập nhật bất đồng bộ từ outbox MongoDB vẫn phải theo dõi **độ trễ consumer/projection**, dù Neo4j bookmark bảo vệ thứ tự quan sát **bên trong Neo4j**. Hai khái niệm này không thay thế nhau.

### 19.2. Tài nguyên cho đường graph nóng

Nếu một query traversal tốn 300 ms khi chạy một mình, nhưng có 500 request/giây cùng đánh root supernode, database và connection pool có thể quá tải. Cần:

- Limit concurrency/in-flight per query class và timeout tổng.
- Cache kết quả reachability/đề xuất nếu chấp nhận stale, có TTL/invalidation.
- Read model được cập nhật theo sự kiện, có version/checkpoint.
- Backpressure, retry budget, circuit breaker và fallback theo nghiệp vụ.
- Quan sát p95/p99 theo **loại traversal, depth, bucket degree**, không chỉ label chung `neo4j.query`.

## 20. Quy trình tối ưu có thể kiểm chứng

Khi nhận một report “truy vấn Neo4j chậm”, quy trình tối thiểu:

1. **Chốt đúng câu hỏi nghiệp vụ.** Cần một boolean tồn tại, danh sách node, top N hay toàn bộ path?
2. **Ghi query và tham số tiêu biểu.** Phân biệt tenant nhỏ/tenant lớn, node bình thường/supernode.
3. **Đặt ranh giới.** Root cụ thể, relationship type/hướng, max depth, query timeout và max output.
4. **Chạy `EXPLAIN`.** Xác nhận không vô tình scan toàn graph, CartesianProduct hoặc expand rất rộng.
5. **Chạy `PROFILE` có kiểm soát.** Xem actual Rows/DB Hits, so với Estimated Rows, sort/aggregation/memory.
6. **Kiểm tra schema và chỉ mục.** Tìm root bằng index phù hợp, unique constraint khi cần, không tạo index bừa bãi.
7. **Đánh giá cardinality mỗi bước.** Có nhân hàng do `OPTIONAL MATCH`, đường đi trùng, node degree lớn?
8. **Tối ưu query shape.** Dùng existence thay mọi path, bounded depth, loại relationship không cần, giới hạn output đúng ngữ nghĩa.
9. **Đánh giá mô hình dữ liệu.** Có cần hướng cạnh khác, bucket, read model hay thuật toán graph nền?
10. **Benchmark theo phân bố thật.** Warm/cold cache, supernodes, nhiều concurrent queries, thay đổi graph.
11. **Kiểm tra Java.** Không materialize unbounded results, có deadline và không retry gây tải bão hòa.
12. **Theo dõi sau phát hành.** Tách read paths, projection lag, p99, memory, transaction timeout và rollback plan.

**Chẩn đoán theo triệu chứng:**

| Triệu chứng | Nguyên nhân thường cần kiểm tra |
| --- | --- |
| `NodeByLabelScan` lớn trước khi expand | Thiếu index/điều kiện anchor hoặc planner chọn scan |
| `Expand(All)` sinh hàng triệu rows | Root degree cao, relationship type/hướng quá rộng |
| `VarLengthExpand` tăng rất nhanh qua từng hop | Depth/fan-out, cycle, nhiều path đến cùng node |
| `Distinct` nhận rất nhiều row nhưng trả ít | Nhiều path trùng endpoint, cần đổi mục tiêu output |
| `CartesianProduct` | Mẫu MATCH không kết nối hoặc tích có chủ đích nhưng quá lớn |
| `OPTIONAL MATCH` làm nở rows | Nhiều nhánh one-to-many độc lập tạo tích |
| `Sort` tốn memory | Sắp xếp sau khi sinh quá nhiều candidate |
| Query nhanh ở lab, chậm ở production | Degree skew, index statistics, cache và concurrent load |
| Java hết heap khi đọc graph | `Result.list`/`collect` không giới hạn, serialization lớn |
| Cùng query trả dữ liệu khác sau retry | Graph thay đổi hoặc replication/freshness, không nhất thiết lỗi driver |

## 21. Bài tập thực hành: lộ trình học và kỹ năng tiên quyết

Nền tảng có 50.000 skill, 2 triệu relationship `REQUIRES`, nhiều tenant và các skill phổ biến có bậc quan hệ rất cao. Người dùng muốn xem gợi ý lộ trình. Các endpoint:

1. `GET /skills/{id}/prerequisites?depth=3`: trả skill tiên quyết duy nhất trong ba hop.
2. `GET /skills/{id}/requires/{otherId}`: trả boolean cho quan hệ trực tiếp.
3. `GET /skills/{id}/dependency-paths/{otherId}`: trả tối đa 10 đường giải thích có chiều dài không vượt 5.
4. `GET /courses/{id}/students-and-skills`: trả số học viên và danh sách skill dạy trong course.
5. `GET /admin/graph/export`: export rất nhiều cạnh phục vụ job nền, không đi qua HTTP user thông thường.

**Yêu cầu:**

1. Thiết kế index cho `(:Skill {tenantId,skillId})`. Index này có tự đảm bảo uniqueness không?
2. Viết query cho (1) với root theo tenant và giới hạn depth. Kết quả `DISTINCT dep` có nghĩa gì?
3. So sánh số lượng path trong cây fan-out 10, depth 4 với số node đích phân biệt khi có đường gộp.
4. Dùng `EXPLAIN` để xác định plan seek/scan root; dùng `PROFILE` để tìm operator sinh nhiều rows nhất.
5. Viết query (2) dùng pattern checking/`EXISTS` thay vì liệt kê rồi `collect` tất cả neighbor.
6. Với (3), vì sao `LIMIT 10` sau khi tạo nhiều path chưa chắc đáp ứng deadline? Cần giới hạn gì khác?
7. Vì sao hai `OPTIONAL MATCH` một course sang 1000 students và 15 skills có thể tạo ~15.000 row?
8. Chỉ ra chỗ `CartesianProduct` nếu query MATCH toàn user và toàn skill mà không có cạnh nối.
9. Nếu skill “Java” được hàng triệu skill khác `REQUIRES`, chiều cạnh nào tạo supernode hot khi hỏi “ai phụ thuộc Java”?
10. Kiểm tra dữ liệu có cycle `A→B→C→A`. Giới hạn depth và ngữ nghĩa path nào phải được xác định?
11. Viết method Java Driver 5.x nhận `tenantId` từ auth context, sử dụng parameter, `executeRead`, max depth/limit và timeout.
12. Thử hai tenant có cùng `skillId`; kiểm tra query không rò node/cạnh của tenant khác.
13. Nếu Java timeout rồi retry một query đọc, có chắc vẫn nhận cùng result set không?
14. Nếu nguồn MongoDB cập nhật skill rồi projector Neo4j còn chậm, bookmark Neo4j có giải quyết lag nguồn không?
15. Đề xuất metric khi route (1) bị p99 tăng do degree skew; đề xuất điều kiện đưa traversal nặng sang job nền.

### 21.1. Hướng dẫn đối chiếu

- **Root:** tìm `Skill` theo tenant + skill ID bằng index/constraint đã xác minh. Không scan mọi `Skill` rồi lọc Java.
- **Depth:** dùng bounded traversal theo nghiệp vụ; phân biệt đường `p` với node `dep` và tránh trả path khi không cần.
- **Đếm:** fan-out 10, depth 4 có thể sinh khoảng `10+100+1000+10000=11110` lần mở rộng/kết quả theo giả định cây không gộp. Graph thực còn cycle/duplicate/path semantics.
- **Boolean:** dùng existence/direct edge check; hai node được neo có thể giúp plan giảm candidate.
- **Course:** không ghép hai nhánh `OPTIONAL MATCH` one-to-many rồi `collect` lặp vô tình. Tách branch hoặc dùng subquery đúng version.
- **Tenant:** kiểm tra root, destination và cả trung gian khi đi path; quan trọng hơn là chặn cạnh cross-tenant trái phép lúc ghi.
- **Sự cố:** Java timeout không tự chỉ ra vấn đề là index, graph fan-out hay network; đọc plan và metrics rồi mới đổi policy.
- **Báo cáo:** `EXPLAIN` không chạy query, `PROFILE` có chạy; không profile query ghi trên production chỉ để xem plan.

## 22. Checklist và kết luận

Trước khi phát hành một API graph từ Java, xác nhận:

1. **Đúng mục tiêu:** cần node, path, shortest path, count hay boolean? Có đang trả thừa dữ liệu?
2. **Điểm bắt đầu:** có root được neo bởi khóa chọn lọc/index phù hợp?
3. **Phạm vi bảo mật:** tenant và quyền truy cập áp dụng cho root, đích và path trung gian?
4. **Mẫu quan hệ:** hướng và type cạnh có chính xác; không duyệt ngược/cả hai hướng vô tình?
5. **Độ sâu:** có giới hạn cụ thể khi variable-length traversal; có chính sách cycle/duplicate paths?
6. **Fan-out:** root/supernode có degree cao nhất bao nhiêu, chứ không chỉ degree trung bình?
7. **Cardinality:** operator nào nhân rows; `DISTINCT`/`collect`/`OPTIONAL MATCH` có tạo dữ liệu trung gian quá lớn?
8. **Cartesian:** các mẫu MATCH đã nối qua điều kiện/cạnh thực sự theo nghiệp vụ?
9. **Sort/limit:** LIMIT đặt ở đâu, có đổi semantics; ORDER BY có blocking hoặc đòi scan candidate?
10. **Plan:** đã xem `EXPLAIN` và `PROFILE` ở môi trường phù hợp; ghi Rows/DB Hits và estimated vs actual?
11. **Index:** index/unique constraint được tạo trên database thật và được chọn cho query nóng?
12. **Tài nguyên:** có giới hạn result rows, bytes, memory, transaction timeout và concurrency?
13. **Java Driver:** driver reuse, session lifecycle đúng, parameter binding, managed read callback không side effect?
14. **Retry/consistency:** đọc replica/bookmark, unknown outcome, projection lag và retry budget đã rõ?
15. **Vận hành:** test supernode, cycle, tenant khác, large graph, high concurrency và kế hoạch rollback?
16. **Kiến trúc:** nếu traversal quá đắt cho HTTP, đã cân nhắc read model/job nền/GDS trong ranh giới phù hợp?

**Ghi nhớ:** **Neo4j tối ưu cho các truy vấn theo quan hệ có đường truy cập rõ ràng**, nhưng chi phí có thể bùng nổ khi mở rộng từ node bậc cao hoặc đi nhiều bước. Chỉ mục giúp tìm **điểm neo**, không xóa số relationship phải duyệt. `EXPLAIN` cho biết kế hoạch dự kiến; `PROFILE` cho biết những operator đã tiêu tốn hàng/DB hits thực tế. Để một truy vấn Cypher vừa đúng vừa bền vững, hãy kiểm soát **điểm bắt đầu, hướng/type, độ sâu, cardinality, quyền truy cập, kích thước đầu ra và deadline**; sau đó chứng minh bằng dữ liệu và tình huống tải thực tế.

### Tài liệu tham khảo định hướng

- Neo4j Cypher Manual — Query tuning và execution plans: https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/
- Neo4j Cypher Manual — EXPLAIN và PROFILE: https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/execution-plans/
- Neo4j Cypher Manual — Variable-length patterns, shortest path và quantified paths: https://neo4j.com/docs/cypher-manual/current/patterns/
- Neo4j Java Driver Manual — Transactions, sessions, routing, bookmarks: https://neo4j.com/docs/java-manual/current/
- Neo4j Operations Manual — Monitoring và tài nguyên: https://neo4j.com/docs/operations-manual/current/


