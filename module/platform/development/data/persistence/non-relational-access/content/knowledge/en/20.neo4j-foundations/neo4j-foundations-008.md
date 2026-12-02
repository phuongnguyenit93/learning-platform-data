# Giới hạn độ sâu duyệt để tránh kết quả tăng ngoài dự kiến

## 1. Vấn đề: truy vấn đồ thị có thể nở ra rất nhanh

Neo4j cho phép đi theo các quan hệ giữa những node. Đây là lợi thế lớn của mô hình graph: thay vì thực hiện nhiều phép nối ở phía ứng dụng, một truy vấn Cypher có thể tìm chuỗi kết nối giữa kho vận, trạm giao nhận, người dùng hoặc thiết bị. Tuy nhiên, chỉ cần bỏ giới hạn số bước đi, một truy vấn vốn chỉ định hiển thị “các điểm trung chuyển lân cận” có thể đi qua hàng chục nghìn đường đi, giữ nhiều kết quả trung gian và vượt ngân sách thời gian của HTTP API.

Ví dụ nghiệp vụ:

> Từ hub `HCM-01`, tìm các hub có thể đến trong **không quá 3 chặng** trên những tuyến đường đang hoạt động, chỉ trong phạm vi mạng vận chuyển của tenant đang đăng nhập.

Nếu viết truy vấn không giới hạn:

```cypher
MATCH p = (start:Hub {hubId: $hubId})-[:NEXT_HOP*1..]->(dest)
RETURN p
```

hệ thống có thể khám phá nhiều tuyến có độ dài tăng mãi theo phần graph liên thông. Khi đồ thị có chu trình, nhiều path khác nhau có thể dẫn đến cùng một destination, khiến số **path được xét** tăng mạnh ngay cả khi số **node đích** không tăng tương ứng.

Bài **“Giới hạn độ sâu duyệt để tránh kết quả tăng ngoài dự kiến”** thuộc chương **Neo4j căn bản**, module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Module giúp ứng dụng Java truy cập các kho NoSQL dạng document, key-value, wide-column và graph — MongoDB, Redis, Cassandra, Neo4j — đồng thời thiết kế đọc/ghi và đánh giá chỉ mục, giao dịch, tính nhất quán, mở rộng và xử lý lỗi. Trọng tâm bài này là **giới hạn số bước đi trên graph**, không phải thiết kế một cơ chế phân trang tổng quát cho mọi kho.

Sau bài học, bạn có thể:

1. Phân biệt **node**, **relationship**, **path**, **hop/depth** và số hàng kết quả của Cypher.
2. Viết phép duyệt có biên `*1..3` thay cho đường đi độ dài không giới hạn.
3. Hiểu vì sao **`LIMIT` không thay thế giới hạn độ sâu**, còn `DISTINCT` không tự tránh chi phí sinh path.
4. Cố định node xuất phát theo index/constraint, hướng quan hệ, loại quan hệ và điều kiện tenant.
5. Phân biệt “trả node có thể đến”, “liệt kê các đường đi” và “tìm đường ngắn nhất”.
6. Chống phình kết quả do branching factor, chu trình, nhiều đường tới cùng node và biến đổi `OPTIONAL MATCH`.
7. Viết Java adapter bằng Neo4j Java Driver có depth whitelist, giới hạn số hàng, deadline và mapping lỗi.
8. Đo `EXPLAIN`/`PROFILE`, lập test phản ví dụ và xác định khi nào phải dùng read model riêng.

## 2. Các khái niệm phải tách bạch trước khi viết Cypher

Một path là một chuỗi node được nối bởi relationships, ví dụ:

```text
(HCM-01) -[NEXT_HOP]-> (HCM-02) -[NEXT_HOP]-> (DNG-01)
   node           node                   node

             2 relationships = 2 hops
                  1 path
```

| Khái niệm | Trong ví dụ | Ý nghĩa cho hiệu năng |
| --- | --- | --- |
| Node | Hub HCM-01, HCM-02, DNG-01 | Số node duy nhất trên graph không bằng số path |
| Relationship | Mỗi cạnh `NEXT_HOP` | Nhiều cạnh/cấu hình có thể nối cùng cặp node |
| Path | Một chuỗi đi từ start tới end | Nhiều path có thể kết thúc ở **cùng end** |
| Hop/depth | Số relationships được duyệt | Biên độ sâu càng lớn, tập ứng viên thường càng tăng |
| Branching factor | Số cạnh mở rộng trung bình tại một bước | Dữ liệu thực có skew/hub cực nhiều cạnh |
| Result row | Một bản ghi Cypher `RETURN` | Có thể là một path, node, cặp node, hoặc dòng tổng hợp |
| Memory/time budget | Tài nguyên dành cho query | Chi phí tạo path có thể lớn hơn số hàng cuối |

Cần hỏi rõ **đơn vị người dùng cần thấy**: danh sách hub có thể đến, danh sách các tuyến cụ thể, hay chỉ một đường đi ngắn nhất tới hub được chỉ định? Ba API này có thể dùng cú pháp giống nhau ở đoạn `MATCH` nhưng khác rất lớn về số bản ghi, chi phí và hợp đồng trả kết quả.

### 2.1. Tính thử mức nở theo số nhánh

Trong mô hình cây lý tưởng, nếu mỗi node có khoảng `b` cạnh mở rộng và mọi nhánh đều mới, số ứng viên path từ độ sâu 1 tới `d` được xấp xỉ:

\[
P(d) \approx \sum_{k=1}^{d} b^k
\]

Với `b = 4`:

| Độ sâu tối đa | Tổng đường đi ứng viên ước lượng |
| --- | ---: |
| 1 | 4 |
| 2 | 4 + 16 = 20 |
| 3 | 4 + 16 + 64 = 84 |
| 4 | 4 + 16 + 64 + 256 = 340 |
| 6 | 5.460 |
| 8 | 87.380 |

Đây là **mô hình minh họa**, không phải con số Neo4j bảo đảm: graph có thể lặp node, có nhiều quan hệ cùng cặp, degree thay đổi mạnh, predicate lọc nhánh hoặc quan hệ không hợp lệ trong một path. Tuy vậy nó cho thấy việc tăng độ sâu từ 4 lên 8 không phải “gấp đôi công việc”.

Ở một supernode có hàng chục nghìn quan hệ, chỉ cần duyệt một bước cũng có thể rất nặng. Độ sâu nhỏ là **cần thiết nhưng chưa đủ** để bảo vệ query.

## 3. Thiết lập graph ví dụ: mạng các hub giao vận

Ta tạo các node `Hub` và quan hệ có hướng `NEXT_HOP`. Các ví dụ giả định Neo4j/Cypher hỗ trợ cú pháp được dùng, thường thấy ở Neo4j 5.x; dự án thật cần xác minh đúng phiên bản database/Java Driver đang triển khai.

```cypher
CREATE CONSTRAINT hub_identity IF NOT EXISTS
FOR (h:Hub)
REQUIRE (h.tenantId, h.hubId) IS UNIQUE;
```

Constraint này bảo vệ danh tính hub trong từng tenant và tạo khả năng tìm node xuất phát hiệu quả khi truy vấn có đủ hai property. Nó **không tự cấm** quan hệ nối hai tenant khác nhau; ứng dụng phải đảm bảo bất biến ấy khi ghi.

Tạo dữ liệu test:

```cypher
MERGE (a:Hub {tenantId: 'SHOP-A', hubId: 'A'})
SET a.city = 'Hồ Chí Minh'
MERGE (b:Hub {tenantId: 'SHOP-A', hubId: 'B'})
SET b.city = 'Bình Dương'
MERGE (c:Hub {tenantId: 'SHOP-A', hubId: 'C'})
SET c.city = 'Đồng Nai'
MERGE (d:Hub {tenantId: 'SHOP-A', hubId: 'D'})
SET d.city = 'Đà Nẵng'
MERGE (e:Hub {tenantId: 'SHOP-A', hubId: 'E'})
SET e.city = 'Hà Nội'
MERGE (a)-[:NEXT_HOP {active: true}]->(b)
MERGE (a)-[:NEXT_HOP {active: true}]->(c)
MERGE (b)-[:NEXT_HOP {active: true}]->(d)
MERGE (c)-[:NEXT_HOP {active: true}]->(d)
MERGE (d)-[:NEXT_HOP {active: true}]->(e)
MERGE (e)-[:NEXT_HOP {active: true}]->(a);
```

Sơ đồ:

```mermaid
flowchart LR
    A((A)) --> B((B))
    A --> C((C))
    B --> D((D))
    C --> D
    D --> E((E))
    E --> A
```

Có **hai path khác nhau** từ A đến D:

- `A → B → D`
- `A → C → D`

D là một node đích nhưng xuất hiện trong hai kết quả path nếu `RETURN p`. Đồng thời `E → A` tạo **chu trình**, cho thấy tại sao cần giới hạn độ sâu và cân nhắc lặp node.

### 3.1. Kiểm tra dữ liệu mẫu bằng đường đi một bước

```cypher
MATCH (a:Hub {tenantId: 'SHOP-A', hubId: 'A'})
      -[:NEXT_HOP]->(neighbor:Hub)
RETURN neighbor.hubId AS hubId
ORDER BY hubId;
```

Kết quả kỳ vọng: B và C. Đây là đường đọc phù hợp nếu UI chỉ cần “hub kề trực tiếp”, không cần biến nó thành variable-length traversal.

**Đừng dùng `*1..10` chỉ để lấy láng giềng một bước.** Một query càng khớp với nhiệm vụ, càng dễ lập index và kiểm soát chi phí.

## 4. Cypher variable-length relationship: đặt biên ngay trong pattern

Trong Cypher, cách diễn đạt phổ biến cho duyệt quan hệ lặp là:

```cypher
MATCH p = (start:Hub {tenantId: 'SHOP-A', hubId: 'A'})
          -[:NEXT_HOP*1..3]->(dest:Hub)
RETURN
    dest.hubId AS destination,
    length(p) AS hops,
    [n IN nodes(p) | n.hubId] AS route
ORDER BY hops, destination;
```

`*1..3` nói rằng path có **từ 1 tới 3 relationships** thuộc loại `NEXT_HOP` theo hướng đã nêu.

- `*1..1`: chính xác một bước; thông thường có thể viết một relationship thường.
- `*1..3`: từ một đến ba bước.
- `*2..4`: từ hai tới bốn bước; không lấy láng giềng trực tiếp.
- `*0..3`: bao gồm path độ dài 0, nên **start có thể là end**.
- `*1..`: có giới hạn dưới nhưng **không có giới hạn trên**, cần tránh trong endpoint không có cơ chế ngân sách riêng.

Cú pháp quantified path patterns của Cypher mới có những cách biểu diễn khác và có thể giúp viết điều kiện lặp rõ hơn. Bài sử dụng cú pháp variable-length phổ biến để nhấn mạnh semantics về độ sâu; khi ứng dụng dùng phiên bản Cypher khác, cần đối chiếu tài liệu release, không tự sửa cú pháp chưa kiểm thử.

### 4.1. Độ sâu luôn đếm relationships, không phải nodes

Với `A → B → D`, `length(p)` bằng **2**; `size(nodes(p))` thường bằng **3**. Nếu người dùng nói “tối đa ba điểm trung chuyển” cần hỏi định nghĩa có tính điểm xuất phát/đích hay không. Với một API nói **tối đa ba chặng**, nên định nghĩa rõ chặng = một quan hệ `NEXT_HOP`.

Không biến yêu cầu “3 hub” thành `*1..3` một cách máy móc nếu số hub cần tính khác số hop.

### 4.2. Hướng quan hệ là một phần của phạm vi

So sánh:

```cypher
// Chỉ đi theo chiều định nghĩa.
MATCH (a:Hub)-[:NEXT_HOP*1..3]->(b:Hub)
RETURN count(*) AS directedPaths;
```

và:

```cypher
// Cho phép duyệt cả hai chiều ở mỗi bước.
MATCH (a:Hub)-[:NEXT_HOP*1..3]-(b:Hub)
RETURN count(*) AS undirectedPaths;
```

Truy vấn vô hướng có thể mở rộng ra rất nhiều nhánh mới và **không đúng** yêu cầu nếu tuyến đường chỉ cho phép vận chuyển một chiều. Một mối quan hệ hai chiều ở nghiệp vụ nên được mô hình hóa/công bố rõ thay vì bỏ mũi tên cho tiện.

### 4.3. Chỉ dùng đúng relationship types

```cypher
MATCH p = (a:Hub {tenantId: $tenantId, hubId: $hubId})
          -[:NEXT_HOP*1..3]->(dest:Hub)
RETURN p;
```

Câu này chỉ duyệt `NEXT_HOP`. Nếu thay bằng:

```cypher
MATCH p = (a:Hub {tenantId: $tenantId, hubId: $hubId})
          -[*1..3]->(dest)
RETURN p;
```

query có thể đi qua **mọi relationship type có hướng**, kể cả `AUDITED_BY`, `OWNED_BY`, `RELATED_TO` hoặc quan hệ phục vụ security/admin nếu graph có chúng. Độ sâu vẫn là 3 nhưng graph bị mở rộng mạnh và semantics trở nên không đáng tin.

**Giới hạn cả depth, direction và relationship types.** Nếu chỉ cần Hub → Hub, cần cân nhắc các ràng buộc label/tenant của node trung gian, không chỉ đặt `:Hub` ở endpoint.

## 5. `LIMIT` và `DISTINCT` không thay thế depth bound

Một anti-pattern:

```cypher
MATCH p = (a:Hub {tenantId: $tenantId, hubId: $hubId})
          -[:NEXT_HOP*1..]->(b)
RETURN p
LIMIT 20;
```

Developer có thể nghĩ `LIMIT 20` bảo đảm an toàn vì tối đa 20 rows. Thực tế:

- `LIMIT` giới hạn **hàng kết quả cuối** ở vị trí truy vấn ấy, không áp một biên trên chắc chắn cho từng path được khám phá.
- Khi có `DISTINCT`, `ORDER BY` hoặc `aggregation` trước `LIMIT`, engine có thể phải xét nhiều paths để khử trùng hoặc sắp xếp.
- Bộ tối ưu có thể sử dụng phép dừng sớm trong những plan cụ thể, nhưng **không có lời hứa chung** rằng `LIMIT` làm một traversal vô hạn trở nên an toàn.
- Path length không bị giới hạn trong cú pháp `*1..`. Một chuỗi nối rất dài vẫn có thể tạo path dài bất thường.

Cách có biên rõ hơn:

```cypher
MATCH p = (a:Hub {tenantId: $tenantId, hubId: $hubId})
          -[:NEXT_HOP*1..3]->(b:Hub)
RETURN p
LIMIT $maxRows;
```

Ở đây `*1..3` bảo vệ **độ sâu tối đa**, còn `LIMIT $maxRows` bảo vệ **số hàng trả**. Chúng giải quyết hai rủi ro khác nhau, và cả hai vẫn chưa phải giới hạn cứng cho mọi chi phí trung gian. Nếu cần `ORDER BY`, engine có thể phải xử lý thêm trước khi trả `maxRows` hàng.

### 5.1. Bộ lọc `WHERE length(p) <= 3` sau path không tương đương biên cấu trúc

Không nên viết:

```cypher
MATCH p = (a:Hub)-[:NEXT_HOP*1..]->(b)
WHERE length(p) <= 3
RETURN p;
```

Rồi giả định planner nhất định sẽ chuyển predicate thành traversal bound. Một query an toàn phải **diễn đạt biên trong pattern** được database hỗ trợ:

```cypher
MATCH p = (a:Hub)-[:NEXT_HOP*1..3]->(b)
RETURN p;
```

Optimizer có thể đẩy một số predicate xuống operator, nhưng đó là khả năng của execution plan cụ thể, không phải điều nên dựa vào để thiết kế hạn mức nghiệp vụ.

### 5.2. `RETURN DISTINCT b` không ngăn việc tạo nhiều paths

```cypher
MATCH p = (a:Hub {tenantId: $tenantId, hubId: $hubId})
          -[:NEXT_HOP*1..3]->(b:Hub)
RETURN DISTINCT b.hubId AS hubId;
```

Query chỉ trả mỗi destination một lần, nhưng engine vẫn có thể phải xét nhiều đường đi dẫn đến destination ấy. Với dữ liệu mẫu, A → B → D và A → C → D là **hai path** nhưng **một destination D**. Loại trùng ở kết quả giúp API gọn, không phải một phép đảm bảo chi phí mở rộng nhỏ.

Nếu use case chỉ quan tâm **tập hub lân cận** chứ không cần paths, hãy chọn mô hình truy vấn/operator và read model phù hợp; cân nhắc duyệt theo từng tầng có frontier/dedup (xem phần chiến lược) thay vì enumerate mọi path rồi `DISTINCT` ở cuối khi graph rất dày.

## 6. Đếm đường đi khác đếm node có thể đến

Xét ba truy vấn:

```cypher
// (1) Mỗi hàng là một path.
MATCH p = (a:Hub {tenantId: 'SHOP-A', hubId: 'A'})
          -[:NEXT_HOP*1..3]->(b:Hub)
RETURN [n IN nodes(p) | n.hubId] AS route;
```

```cypher
// (2) Chỉ lấy các destination khác nhau.
MATCH p = (a:Hub {tenantId: 'SHOP-A', hubId: 'A'})
          -[:NEXT_HOP*1..3]->(b:Hub)
RETURN DISTINCT b.hubId AS destination
ORDER BY destination;
```

```cypher
// (3) Trả hop count nhỏ nhất trong những path được xét.
MATCH p = (a:Hub {tenantId: 'SHOP-A', hubId: 'A'})
          -[:NEXT_HOP*1..3]->(b:Hub)
WITH b, min(length(p)) AS minimumHops
RETURN b.hubId AS destination, minimumHops
ORDER BY minimumHops, destination;
```

| Cách hỏi | Kết quả ý nghĩa | Chi phí cần cân nhắc |
| --- | --- | --- |
| Liệt kê paths | Có thể nhiều dòng cho cùng `b` | Dễ nở theo số tổ hợp cạnh |
| Distinct destinations | Một dòng cho mỗi node đích | Vẫn có thể xét nhiều paths để khử trùng |
| Minimum hops trong độ sâu D | Số bước ít nhất trong các path giới hạn | Có thể phải duyệt nhiều paths và aggregate |

Câu (3) **không tự đồng nghĩa với thuật toán shortest-path tối ưu**. Nó duyệt những paths hợp lệ trong phạm vi ba hops rồi lấy `min`. Nếu chỉ cần khoảng cách/đường ngắn nhất tới **một node đích được biết trước**, cân nhắc toán tử shortest path thích hợp (phần sau) thay vì enumerate mọi path rồi group.

### 6.1. Tư duy độ phức tạp khi có nhiều đường trùng nhau

Trong dữ liệu mẫu:
- A → B, A → C: hai paths độ sâu 1.
- A → B → D và A → C → D: hai paths độ sâu 2 nhưng cùng end D.
- A → B → D → E và A → C → D → E: hai paths độ sâu 3 nhưng cùng end E.

Nếu trả **mọi path**, có 6 kết quả cho depth 1..3. Nếu trả **destinations**, chỉ có B, C, D, E. Khi graph lớn hơn, sự khác biệt có thể rất lớn.

## 7. Giới hạn node xuất phát trước khi mở rộng

Một đường đọc tốt thường bắt đầu bằng **một node có danh tính ổn định**, tra được bằng index/constraint:

```cypher
MATCH (start:Hub {
    tenantId: $tenantId,
    hubId: $hubId
})
MATCH p = (start)-[:NEXT_HOP*1..3]->(dest:Hub)
RETURN dest.hubId AS destination,
       length(p) AS hops
LIMIT $maxRows;
```

Node đầu được xác định bằng cặp `(tenantId, hubId)` có constraint ở phần 3. Trái lại:

```cypher
MATCH p = (start:Hub)-[:NEXT_HOP*1..3]->(dest:Hub)
WHERE dest.city = $city
RETURN p;
```

có thể mở rộng từ **rất nhiều node xuất phát** trong graph trước khi lọc, tùy planner và index. Nếu use case đã biết một shipment/hub, phải dùng scope đó ngay.

### 7.1. Index giúp tìm điểm bắt đầu, không tự hạn chế fan-out

Composite constraint trên `(:Hub {tenantId, hubId})` giúp tìm `start`. Sau khi tìm được start, chi phí mở rộng còn phụ thuộc **số quan hệ gần start**, độ sâu và predicates. Một hub có 50.000 outgoing edges vẫn có thể tạo rất nhiều ứng viên ở depth 1, dù lookup start chỉ mất một index seek.

Hai việc cần đo độc lập:

1. Thời gian xác định node xuất phát (seek/scan).
2. Số quan hệ/path được mở rộng sau node ấy (expand/expand into/var-length expansion).

Đừng tạo thêm nhiều index trên properties của node đích rồi tin rằng tất cả chúng đều tự động giúp traversal đi qua hàng triệu quan hệ nhanh hơn. Query planner có thể chọn start từ đích nếu đủ chọn lọc trong một số queries; phải xem `EXPLAIN`.

## 8. Lọc tenant, label và trạng thái quan hệ đúng chỗ

Graph nhiều tenant cần ngăn traversal đi sang node/relationship ngoài phạm vi được phép. Filter **chỉ ở start và end** có thể không đủ nếu graph có đường trung gian vượt tenant:

```text
Hub A [tenant SHOP-A]
  -> Hub X [tenant SHOP-B]
  -> Hub D [tenant SHOP-A]
```

Nếu query chỉ kiểm tra `start.tenantId = SHOP-A` và `end.tenantId = SHOP-A`, nó có thể coi A → X → D là đường đi hợp lệ mặc dù **đi qua tenant khác**.

### 8.1. Ví dụ kiểm tra toàn bộ node và relationships của path

```cypher
MATCH p = (start:Hub {
    tenantId: $tenantId,
    hubId: $hubId
})-[:NEXT_HOP*1..3]->(dest:Hub)
WHERE all(n IN nodes(p)
          WHERE n:Hub AND n.tenantId = $tenantId)
  AND all(r IN relationships(p)
          WHERE r.active = true)
RETURN dest.hubId AS destination,
       length(p) AS hops
LIMIT $maxRows;
```

Các predicate diễn đạt rõ:

- Mọi node trong path đều có label `Hub` và cùng `tenantId`.
- Mọi relationship trong path phải đang active.
- Path có từ 1 đến 3 hops.

Đây là **ràng buộc tính đúng**, nhưng đừng mặc định `all(...)` trên một path đã tạo sẽ được planner đẩy xuống từng bước mở rộng một cách tối ưu. Một số phiên bản/ngữ cảnh Cypher hỗ trợ cách đặt inline predicates/quantified path patterns để prune sớm; nên xem query plan và cân nhắc mô hình relationship type phù hợp cho hot read path.

### 8.2. Bảo vệ graph ngay từ thao tác ghi

Cách phòng ngừa có giá trị hơn là không cho phép tạo quan hệ đi giữa hai tenant trong những type chỉ dùng nội bộ tenant:

- Kiểm tra cả hai endpoint thuộc cùng tenant trong transaction tạo relationship.
- Không nhận trực tiếp `tenantId` từ request body như nguồn xác thực.
- Giữ constraint/identity ổn định cho node.
- Có test cố tình tạo/simulate cross-tenant relationship và chứng minh reader không đi qua.
- Nếu có quan hệ cross-tenant hợp lệ (ví dụ kết nối giữa hai mạng công cộng), định nghĩa **relationship type và quyền riêng** thay vì trộn cùng `NEXT_HOP`.

Neo4j không tự áp dụng row-level security theo cách “mọi node có property tenantId đều được bảo vệ” chỉ vì property đó tồn tại. Bảo vệ truy vấn/ghi và account privileges của database là trách nhiệm kiến trúc.

### 8.3. Trạng thái active và phiên bản graph

Khi dữ liệu route được cập nhật, quan hệ có thể bị deactivate/đổi. Một path gồm ba edges cùng được đánh dấu active tại thời điểm đọc **không tự chứng minh lịch trình vận chuyển có thể thực thi thực tế**: có thể còn time windows, trọng lượng, khả năng hub, quy tắc nghiệp vụ. Với use case routing thật, các điều kiện ấy phải được mô hình hóa thành một hợp đồng đọc riêng và có kiểm soát version.

## 9. Chu trình và tính duy nhất của đường đi

Graph khác tree ở chỗ có thể có **cycle** và nhiều đường đến cùng một node.

Trong dữ liệu mẫu có `A → B → D → E → A`. Nếu truy vấn cho phép depth 4, `A` có thể xuất hiện lại là destination trên path độ dài 4.

### 9.1. Mặc định relationship uniqueness không đồng nghĩa node uniqueness

Trong Cypher `MATCH` variable-length relationship truyền thống, cùng một relationship thường không được tái sử dụng **trong cùng một path** theo ngữ nghĩa trail mặc định. Điều này **không nhất thiết cấm lặp lại node**: một cycle có thể trở về start bằng các relationships khác nhau.

Cần phân biệt:

- **Walk:** có thể lặp nodes/relationships theo định nghĩa toán học.
- **Trail:** không lặp relationship trong một path.
- **Simple path:** không lặp node trong một path.

Không viết code giả định mọi variable-length path là simple path. Nếu use case yêu cầu route không quay lại một hub đã qua, phải thêm ràng buộc phù hợp hoặc dùng thuật toán/traversal API có chính sách uniqueness rõ.

### 9.2. Kiểm tra mọi node trong path là duy nhất

Một predicate minh họa với built-in Cypher:

```cypher
MATCH p = (start:Hub {tenantId: $tenantId, hubId: $hubId})
          -[:NEXT_HOP*1..4]->(dest:Hub)
WHERE all(n IN nodes(p)
          WHERE single(m IN nodes(p) WHERE m = n))
RETURN [n IN nodes(p) | n.hubId] AS route,
       length(p) AS hops
LIMIT $maxRows;
```

`single(...)` yêu cầu mỗi node của path chỉ xuất hiện một lần trong danh sách `nodes(p)`. Tuy nhiên đây có thể là phép kiểm tra **sau khi path được tạo**, có chi phí tăng theo độ dài path; nó không thay thế giới hạn depth hoặc cơ chế pruning sớm.

Không dùng `DISTINCT dest` để chứng minh path không có cycle: khử trùng đích là một khái niệm khác với tính đơn giản của từng path.

### 9.3. Khi nào cần giảm độ sâu vì cycle?

Trong graph có nhiều cycle và các node kết nối dày đặc, tăng depth từ 3 lên 6 có thể bùng nổ số path. Nếu nghiệp vụ chỉ cần phát hiện một mối liên hệ bất kỳ trong 3 hops, đặt tối đa 3 ngay ở API và query. Nếu cần tìm đường đi dài/thực sự tối ưu, dùng thuật toán đúng thay vì mở rộng depth tới 100 rồi hy vọng `LIMIT` cắt đủ nhanh.

## 10. Đường ngắn nhất và “tất cả đường” là hai câu hỏi khác nhau

Một request “tìm đường từ Hub A tới Hub E” thường **không** có nghĩa cần mọi path dài tối đa 10 hops. Nếu chỉ cần một đường đi với số hops ít nhất giữa hai endpoint đã biết, có thể cân nhắc `shortestPath` hoặc cú pháp shortest-path mới của Cypher ở release đang sử dụng.

Ví dụ bounded shortest path:

```cypher
MATCH (src:Hub {tenantId: $tenantId, hubId: $fromId}),
      (dst:Hub {tenantId: $tenantId, hubId: $toId})
MATCH p = shortestPath(
    (src)-[:NEXT_HOP*1..4]->(dst)
)
RETURN [n IN nodes(p) | n.hubId] AS route,
       length(p) AS hops;
```

Điều kiện giới hạn `*1..4` vẫn quan trọng: không cho query đi xa hơn yêu cầu nghiệp vụ. Query này tập trung vào một cặp endpoints, khác với duyệt **mọi destination** từ start.

**Cảnh báo:**

- `shortestPath` tìm theo số hops trong ngữ nghĩa mẫu, **không tự tối ưu trọng số** như thời gian/khoảng cách/chi phí vận chuyển.
- Nếu tất cả relationships phải active/cùng tenant, cần xác minh cách áp predicate để thuật toán shortest-path **chỉ đi trên graph hợp lệ**. Lọc path không hợp lệ sau khi đã tìm đường ngắn nhất có thể bỏ qua một đường hợp lệ dài hơn.
- Có thể có nhiều shortest paths cùng số hops; API trả một path hay mọi shortest paths là hợp đồng khác nhau.
- Nếu không có path trong biên, query có thể không trả dòng; đừng coi đó là bằng chứng tuyệt đối hai hubs không thể kết nối ở bất kỳ độ sâu nào.
- Quy tắc placement của predicates và khả năng fallback của planner thay đổi theo Cypher release: dùng `EXPLAIN/PROFILE` để đánh giá thay vì suy đoán.

### 10.1. Vì sao shortest-path không phải giải pháp cho mọi traversal?

Nếu muốn tìm **tất cả hub cách A tối đa 3 hops**, gọi shortest path riêng cho từng cặp (A, hub) có thể tốn nhiều query. Nếu muốn **mọi tuyến hợp lệ** phục vụ lựa chọn dịch vụ vận chuyển, một đường ngắn nhất theo hops lại bỏ mất nhiều route. Cần chọn toán tử theo bài toán, tránh dùng một thuật toán cho mọi kiểu truy vấn graph.

## 11. Thiết kế “ngân sách duyệt” trước khi cho người dùng chọn depth

Một API có tham số `maxDepth` phải có giới hạn ở phía server, không cho client tự gửi 1000.

Ví dụ chính sách:

| Tham số | Giá trị minh họa | Lý do |
| --- | --- | --- |
| `maxDepth` | 1–3, hard cap 4 với endpoint đặc biệt | Hạn chế nở theo số hop |
| `maxRows` | Tối đa 100 destination cards | Giới hạn response và heap Java |
| `maxTime` | Theo SLO của API, ví dụ vài trăm ms | Giới hạn query kéo dài |
| `tenantId` | Từ principal đã xác thực | Ngăn traversal ngoài quyền |
| `startId` | String/ID hợp lệ, tối đa độ dài | Tránh query bất thường, key collision |
| `relationshipTypes` | Whitelist tại server, không nhận raw Cypher | Giữ đúng graph semantics |
| `queryVariant` | Một trong các mẫu đã kiểm thử | Tránh tạo CQL/Cypher tùy ý |
| `resultKind` | NODE_SUMMARY, ROUTE_SAMPLE, SHORTEST | Tránh enumerate paths khi chỉ cần node |
| `concurrentQueries` | Quota theo service/tenant | Tránh nhiều truy vấn sâu đồng thời làm quá tải cluster |

Các số trên **chỉ là giá trị ví dụ**. Hạn mức thật cần đo theo degree distribution, dữ liệu graph, phần cứng, memory/CPU, p95/p99 và traffic.

### 11.1. Chiến lược “ngắn nhất cần thiết”

Nếu màn hình chỉ hiển thị các hubs kề trực tiếp, dùng đúng một hop. Nếu màn hình cần “có thể giao tới trong tối đa 3 chặng”, dùng depth tối đa 3. Nếu hỏi “có đường nối giữa hai hub không?” nhưng không cần enumerate route, cân nhắc **existence/shortest** query được thiết kế. Không tăng depth lên 20 chỉ để “không bỏ sót”, vì “không bỏ sót” cần được định nghĩa cùng cost và scope.

### 11.2. Không để biến số `maxDepth` trở thành Cypher injection

Trong pattern `*1..3`, phần độ sâu thường là một **literal trong cú pháp pattern**; không giả định có thể bind `*1..$depth` như một property value ở mọi Cypher version/driver. Đừng nối raw chuỗi của người dùng:

```java
// KHÔNG NÊN nếu depth đến từ request chưa kiểm soát:
String cypher = "MATCH p=(a)-[:NEXT_HOP*1.." +
    rawDepthFromHttp +
    "]->(b) RETURN p";
```

Một cách đơn giản, an toàn khi sản phẩm chỉ cho 1–4 hops là **whitelist query variants** với depth cố định, bind toàn bộ dữ liệu còn lại bằng parameters. Phần Java phía sau sẽ dùng mẫu này.

**Hạn mức ở query syntax phải được kiểm soát bởi server, không phải chỉ giới hạn trên giao diện người dùng.**


## 12. Neo4j Java Driver: bounded traversal an toàn từ Java

Ứng dụng nên dùng **Neo4j Java Driver** để quản lý kết nối Bolt, session, transaction, retries và kết quả. Các ví dụ sử dụng API thông dụng của Neo4j Java Driver 5.x; cần xác minh dependency/BOM theo bản thực tế.

### 12.1. Driver dùng lại, session có vòng đời ngắn

```java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

final class Neo4jBootstrap {
    static void example(
        String uri,
        String username,
        String password
    ) {
        try (Driver driver = GraphDatabase.driver(
                uri, AuthTokens.basic(username, password))) {

            try (Session session = driver.session(
                    SessionConfig.forDatabase("neo4j"))) {

                String result = session.executeRead(tx ->
                    tx.run("RETURN 'ready' AS message")
                      .single()
                      .get("message")
                      .asString()
                );
                System.out.println(result);
            }
        }
    }
}
```

Trong dịch vụ lâu dài, nên quản lý `Driver` như tài nguyên chung của ứng dụng để sử dụng connection pool/topology, tạo `Session` ngắn hạn theo đơn vị công việc và không chia sẻ `Session` tùy tiện giữa các threads. Code đóng `Driver` ở cuối chương trình nhỏ chỉ để minh họa vòng đời. URI/credentials, TLS và database selection phải đến từ cấu hình/secret management.

### 12.2. Chọn độ sâu từ whitelist, không nối trực tiếp input HTTP

Một endpoint có `maxDepth` là input từ người dùng không được ghép nguyên giá trị này vào Cypher query. Dùng các fragment tĩnh:

```java
import java.util.Map;

final class BoundedHubCypher {
    private static final Map<Integer, String> PATTERNS =
        Map.of(
            1, "*1..1",
            2, "*1..2",
            3, "*1..3",
            4, "*1..4"
        );

    static String queryFor(int requestedDepth) {
        String pattern = PATTERNS.get(requestedDepth);

        if (pattern == null) {
            throw new IllegalArgumentException(
                "maxDepth must be in 1..4");
        }

        return """
            MATCH (start:Hub {
                tenantId: $tenantId,
                hubId: $hubId
            })
            MATCH p = (start)-[:NEXT_HOP%s]->(dest:Hub)
            WHERE all(n IN nodes(p)
                      WHERE n:Hub AND n.tenantId = $tenantId)
              AND all(r IN relationships(p)
                      WHERE coalesce(r.active, false) = true)
            WITH dest, min(length(p)) AS hops
            RETURN dest.hubId AS hubId, hops
            ORDER BY hops ASC, hubId ASC
            LIMIT $rowLimit
            """.formatted(pattern);
    }
}
```

`%s` chỉ được thay bằng fragment **do server code sở hữu** và ánh xạ từ số nguyên 1–4; không lấy raw text từ request. Dữ liệu `tenantId`, `hubId`, `rowLimit` vẫn được bind bằng parameters. Các phiên bản Cypher hỗ trợ quantified path patterns theo cú pháp riêng; không giả định mọi vị trí bound trong pattern đều nhận parameters như property values.

### 12.3. Adapter giới hạn rows, timeout và định dạng kết quả

```java
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import org.neo4j.driver.Driver;
import org.neo4j.driver.Record;
import org.neo4j.driver.Result;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.TransactionConfig;

record ReachableHub(String hubId, long minimumHops) {}

record ReachableHubWindow(
    List<ReachableHub> items,
    boolean truncated
) {}

final class HubTraversalReader {
    private static final int MAX_ROWS = 100;

    private final Driver driver;
    private final String database;

    HubTraversalReader(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    ReachableHubWindow findReachable(
        String authenticatedTenantId,
        String fromHubId,
        int requestedDepth,
        int requestedRows
    ) {
        if (requestedRows < 1 || requestedRows > MAX_ROWS) {
            throw new IllegalArgumentException(
                "requestedRows must be in 1..100");
        }
        if (authenticatedTenantId == null
            || authenticatedTenantId.isBlank()
            || fromHubId == null || fromHubId.isBlank()) {
            throw new IllegalArgumentException(
                "tenant and hub must be present");
        }

        String cypher =
            BoundedHubCypher.queryFor(requestedDepth);

        Map<String, Object> params = Map.of(
            "tenantId", authenticatedTenantId,
            "hubId", fromHubId,
            // One extra row detects truncation.
            "rowLimit", requestedRows + 1
        );

        TransactionConfig txConfig = TransactionConfig
            .builder()
            .withTimeout(Duration.ofMillis(500))
            .build();

        try (Session session = driver.session(
                SessionConfig.forDatabase(database))) {

            return session.executeRead(tx -> {
                Result result = tx.run(cypher, params);
                List<ReachableHub> rows = new ArrayList<>();

                while (result.hasNext()) {
                    Record record = result.next();
                    rows.add(new ReachableHub(
                        record.get("hubId").asString(),
                        record.get("hops").asLong()
                    ));
                }

                boolean more = rows.size() > requestedRows;
                if (more) {
                    rows.remove(rows.size() - 1);
                }

                return new ReachableHubWindow(
                    List.copyOf(rows), more
                );
            }, txConfig);
        }
    }
}
```

Những điểm đã được kiểm soát:
- Depth chỉ trong **1–4** và relationship type/hướng cố định.
- Start có tenant và ID, mọi node trong path phải đúng tenant/label, mọi edge phải active.
- Kết quả đã group theo destination và lấy minimum hops; không trả `Path` object khổng lồ.
- Số rows đến application tối đa `MAX_ROWS + 1`, một hàng cuối dùng để nhận biết `truncated`.
- Transaction có timeout minh họa và kết quả được tiêu thụ **bên trong transaction**, không mang `Result` ra ngoài session đã đóng.

**Giới hạn:** query vẫn có thể xử lý rất nhiều paths để group/sort trước `LIMIT`. `requestedRows=20` không chứng minh database chỉ xét 21 paths. Phải đo plan và kiểm soát bề rộng graph/degree nếu SLO không đạt.

### 12.4. `truncated` không phải continuation token ổn định

`truncated=true` chỉ cho biết trong **lần thực thi đó** có nhiều hơn số destinations được trả. Nó không phải page cursor. Nếu UI muốn hàng nghìn kết quả, dùng `SKIP` sâu có thể khiến server lặp lại việc duyệt và sort, đồng thời dễ thay đổi khi graph cập nhật giữa các HTTP requests.

Khi buộc xuất toàn bộ neighborhood lớn, cần thiết kế riêng read model, graph version/watermark hoặc batch checkpoint.

### 12.5. Callback `executeRead` có thể được retry

Neo4j managed read transactions như `executeRead` có khả năng retry khi gặp lỗi transient theo cấu hình driver. Callback nên **chỉ đọc dữ liệu và ánh xạ kết quả**; không gửi email, gọi thanh toán hoặc ghi MongoDB/Redis bên trong callback nếu thao tác ngoài đó không được bảo vệ bằng idempotency. Một callback bị gọi lại có thể tạo side effect hai lần.

## 13. Driver streaming/fetch size khác với giới hạn duyệt graph

Các giới hạn ở những tầng khác nhau:

| Cơ chế | Giới hạn gì? | Không tự giới hạn gì? |
| --- | --- | --- |
| `*1..3` trong Cypher | Số relationships trong mỗi path | Số edges có thể mở rộng ở supernode |
| `LIMIT $rowLimit` | Số rows sau các operator tương ứng | Chi phí group/sort/path enumeration trước đó |
| Driver fetch size | Batches records được truyền qua Bolt | Số paths database đã xét |
| Mapping Java một row/lần | Số objects đang giữ nếu không tích lũy | Query plan, network bytes tổng cộng |
| Transaction timeout | Thời gian hoạt động theo khả năng database/driver | Bảo đảm query luôn hoàn thành và có đầy đủ kết quả |
| API concurrency quota | Số requests nặng đang chạy | Chi phí của từng query nếu model sai |

Một method gọi `result.list()` với query không giới hạn vẫn có thể materialize rất nhiều results trong heap. Đừng coi driver fetch size là giải pháp cho một traversal vô hạn.

### 13.1. DTO trả ra ngoài thay vì driver objects

API public chỉ nên xuất:

```json
{
  "fromHubId": "A",
  "maxDepth": 3,
  "items": [
    {"hubId": "B", "minimumHops": 1},
    {"hubId": "C", "minimumHops": 1},
    {"hubId": "D", "minimumHops": 2},
    {"hubId": "E", "minimumHops": 3}
  ],
  "truncated": false
}
```

Không trả toàn bộ `Node`, `Relationship` hoặc `Path` cho JSON serializer vì có thể vô tình lộ properties nội bộ và tạo payload rất lớn. Với graph mẫu, D/E có hai đường tiếp cận nhưng mỗi destination chỉ xuất hiện một lần ở read model.

### 13.2. Timeout là một phần của ngân sách tổng

`withTimeout(Duration.ofMillis(500))` là ví dụ, không hứa server dừng mọi tác vụ đúng chính xác tại 500 ms khi network và cancellation có độ trễ. Cần căn chỉnh HTTP deadline, driver retry time, connection acquisition timeout, concurrent query quota và monitoring.

## 14. `EXPLAIN` và `PROFILE` giúp phát hiện nở kết quả trung gian

Dùng `EXPLAIN` để xem kế hoạch mà **không thực thi** query:

```cypher
EXPLAIN
MATCH p = (start:Hub {
    tenantId: $tenantId, hubId: $hubId
})-[:NEXT_HOP*1..3]->(dest:Hub)
WHERE all(n IN nodes(p)
          WHERE n.tenantId = $tenantId)
RETURN dest.hubId AS hubId,
       length(p) AS hops
LIMIT $rowLimit;
```

`PROFILE` thực thi và thu thập số liệu thực tế; chỉ chạy với truy vấn đã giới hạn trên môi trường test/staging hoặc nơi có ngân sách an toàn:

```cypher
PROFILE
MATCH p = (start:Hub {
    tenantId: $tenantId, hubId: $hubId
})-[:NEXT_HOP*1..3]->(dest:Hub)
WHERE all(n IN nodes(p)
          WHERE n.tenantId = $tenantId)
RETURN dest.hubId AS hubId,
       length(p) AS hops
LIMIT $rowLimit;
```

### 14.1. Cách đọc kế hoạch

| Operator/tín hiệu | Câu hỏi |
| --- | --- |
| Index seek hoặc tương đương | Start được định vị bằng constraint/index hay scan rộng? |
| NodeByLabelScan | Vì sao quét nhiều node? |
| VarLengthExpand/Expand | Số paths/edges thực tế mở rộng là bao nhiêu? |
| Estimated vs actual rows | Cardinality ước lượng có sai lệch nhiều không? |
| DB Hits | Operator nào truy cập dữ liệu nhiều nhất? |
| Sort/Top | `ORDER BY`/`LIMIT` có chặn sớm được hay phải xử lý nhiều rows? |
| Distinct/Aggregation | Có cần giữ nhiều paths để group/dedup không? |
| Memory | Query có đòi hỏi nhiều bộ nhớ trung gian? |
| p95/p99 | Độ trễ dưới tải đồng thời có đạt SLO? |

Operator names có thể khác theo Neo4j release/runtime. Đừng kết luận chỉ từ một operator, mà cần xem **rows trung gian** trước `LIMIT` và mức truy cập DB.

### 14.2. Bộ so sánh hiệu năng

Trên dataset đại diện, so sánh:

1. Depth 1, 2, 3, 4 trên cùng start.
2. Có/không chỉ định relationship type.
3. Directed `->` với undirected `-`.
4. Trả path vs distinct destination vs minimum hops.
5. Anchor theo unique key vs query từ mọi start.
6. Có/không filter active, tenant và intermediate labels.
7. Node degree thấp vs một supernode.
8. Graph có cycle, diamond và nhiều parallel relationships.
9. Query có group/sort và `LIMIT`.
10. Bounded shortest-path tới một đích cố định.

Ngoài `PROFILE`, đo Java heap, CPU/GC, connection pool, payload và latency đầu-cuối. Một plan trên graph chỉ có 5 nodes không chứng minh graph hàng triệu edges cũng đạt SLO.

## 15. Supernode: depth 1 vẫn có thể gây quá tải

Độ sâu bị chặn không có nghĩa bề rộng nhỏ. Trong graph thực, một hub tổng có thể có 50.000 outgoing edges; từ đó depth 2 có thể mở rộng hàng trăm nghìn hoặc hàng triệu path candidates.

```text
depth 1: 50.000 neighbors
depth 2: mỗi neighbor lại có nhiều outgoing edges
depth 3: các paths có thể tăng nhanh hơn số unique nodes
```

Những cách kiểm soát:
- Thu hẹp relationship type, direction, service và time window ngay ở nghiệp vụ.
- Tránh enumerate paths khi chỉ cần tập reachable nodes.
- Có quota theo degree loại node/tenant hoặc buộc thêm filter cho supernode.
- Xây **read model** precomputed cho neighborhood được hỏi thường xuyên nếu cho phép stale.
- Duyệt theo frontier BFS với visited-set và một **edge/node budget** rõ ràng nếu use case cho phép.
- Giới hạn concurrent queries, deadline và bộ nhớ; đo degree p50/p95/p99.

Một query có `LIMIT 20` sau `ORDER BY` vẫn có thể phải tạo/group rất nhiều paths. Muốn ngân sách edge expansions thật sự, cần thuật toán/traversal phù hợp chứ không chỉ giảm rows cuối.

### 15.1. Frontier BFS khi chỉ cần distinct reachable nodes

Ý tưởng:

```text
visited = {start}
frontier = {start}
for hop in 1..maxDepth:
    next = unique neighbors of frontier under policy
    next = next minus visited
    enforce edge/node/time budget
    visited += next
    frontier = next
    if frontier empty: break
return visited - {start}
```

Đây là **thuật toán khái niệm**, không phải implementation production. Nếu dùng nhiều queries theo frontier ở Java, cần hạn chế round trips, số node trong `IN`, visited-set RAM và số edges được xem trước khi quota kích hoạt. Không triển khai ngây thơ thành N+1 queries không kiểm soát.

## 16. APOC và GDS là tiện ích tùy chọn, không phải Neo4j core mặc định

Các plugin/thư viện như APOC và Graph Data Science (GDS) có thể cung cấp path expansion, BFS/DFS, uniqueness policy và các thuật toán chuyên biệt.

Nhưng:
- Deployment có thể chưa cài plugin hoặc chặn procedure bằng ACL.
- Phiên bản APOC/GDS phải phù hợp Neo4j release/edition.
- Graph projection/algorithm có chi phí bộ nhớ và vòng đời riêng.
- Không tự suy rằng `limit`, `maxLevel` và `uniqueness` của procedure tương đương với một ngân sách edge expansions cứng.
- Kết quả của `NODE_GLOBAL` khác với việc liệt kê **mọi path**.

Ví dụ **chỉ dùng nếu APOC đã được triển khai và cho phép**:

```cypher
MATCH (start:Hub {
    tenantId: $tenantId,
    hubId: $hubId
})
CALL apoc.path.expandConfig(start, {
    relationshipFilter: 'NEXT_HOP>',
    minLevel: 1,
    maxLevel: 3,
    uniqueness: 'NODE_GLOBAL',
    bfs: true,
    limit: 100
}) YIELD path
RETURN last(nodes(path)).hubId AS destination,
       length(path) AS hops;
```

Điều kiện tenant và route active phải được bảo vệ trong mô hình/đường duyệt; **lọc cuối cùng** sau expansion có thể vừa tốn công việc vừa làm sai cách đánh giá đường hợp lệ khi chọn global uniqueness. Bản production cần test các flags/ACL và giải pháp tenant-specific thật, không copy nguyên ví dụ.

GDS có thể phù hợp để phân tích trên graph lớn, nhưng graph projection in-memory và việc đồng bộ dữ liệu có chi phí. Không coi GDS là một endpoint realtime miễn phí hoặc bảo đảm graph projection mới nhất sau mỗi update nguồn.

## 17. “Tất cả đường đi” hay “một đường minh họa” là hợp đồng khác nhau

| Hợp đồng API | Kết quả | Lưu ý |
| --- | --- | --- |
| Reachable hub summary | Một dòng/hub, minimum hops | Không trả route cụ thể |
| One shortest path | Một route giữa hai endpoints | Tối ưu số hops, không phải trọng số |
| All shortest paths | Nhiều route ngắn nhất bằng nhau | Có thể vẫn rất nhiều |
| Top-K routes | Tối đa K theo ranking xác định | Cần thuật toán/budget và định nghĩa ranking |
| Sample routes | Một số routes minh họa | Không thể tuyên bố “đã liệt kê tất cả” |
| Reachability boolean | Có đường trong depth D hay không | Cần tối ưu existence/shortest khi phù hợp |

Tránh:

```cypher
MATCH p = (a:Hub {tenantId: $tenantId, hubId: $hubId})
          -[:NEXT_HOP*1..4]->(dest:Hub)
WITH dest, collect(p) AS allPaths
RETURN dest.hubId AS destination, allPaths;
```

`collect(p)` có thể giữ **mọi path** trong bộ nhớ theo destination. Sau đó trả list lớn hoặc `UNWIND` trở lại từng path chỉ làm tăng chi phí trung gian. Nếu chỉ muốn một tuyến minh họa, chọn rõ tiêu chí thay vì dùng `head(collect(p))` rồi tuyên bố nó tối ưu.


## 18. Phân trang và graph thay đổi giữa nhiều HTTP requests

Một query có `ORDER BY hops, hubId LIMIT 20` không tự có continuation token. Dùng `SKIP 20`, `SKIP 40` có thể khiến Neo4j lặp lại việc enumerate/group/sort nhiều paths trước khi bỏ những rows đầu.

Nếu trong lúc người dùng cuộn:
- Một hub mới được kết nối.
- Một relationship bị deactivate.
- Một route ngắn hơn xuất hiện và đổi `minimumHops`.
- Một hub bị xóa hoặc chuyển trạng thái.

thì vị trí và sort order của kết quả có thể thay đổi. Offset có thể gây **lặp hoặc bỏ sót destination**. Keyset dựa trên `(minimumHops, hubId)` cũng không tạo snapshot nếu `minimumHops` là giá trị tính từ graph đang thay đổi.

### 18.1. Khi sản phẩm buộc duyệt một tập reachable rất lớn

Các lựa chọn đáng đánh giá:

1. Giới hạn export theo từng khu vực, hub type hoặc mức depth rõ ràng.
2. Dựng reachable-set read model ở một graph version/watermark, có TTL hợp lý.
3. Tạo batch job có checkpoint, deduplicate và resource budget.
4. Sử dụng thuật toán traversal có visited-set/limits thích hợp.
5. Cho phép tính toán bất đồng bộ theo một trạng thái đã được ghi nhận và trả job ID.

Nếu dùng Redis để giữ cursor/checkpoint của job, không đưa state quan trọng duy nhất vào vùng cache có policy `allkeys-lru` mà không có cơ chế phục hồi. Khả năng Redis eviction hay TTL hết hạn là một phần của hợp đồng cursor.

### 18.2. Không nhầm truncated với timeout

Có những trạng thái khác nhau:

| Trạng thái | Bằng chứng | Phản hồi cần có |
| --- | --- | --- |
| Không có đường trong tối đa 3 hops | Query kết thúc thành công với 0 rows | `items=[]`, phạm vi depth rõ |
| Đã trả giới hạn tối đa | Query kết thúc thành công và còn kết quả | `truncated=true`, không nói là đầy đủ |
| Timeout | Database không hoàn thành query trong ngân sách | Lỗi có thể retry/thu hẹp truy vấn; **không** trả [] |
| Không có quyền đọc hub | Identity/authorization từ chối | Forbidden/not-found theo chính sách bảo mật |
| Depth ngoài whitelist | Validation chặn từ đầu | Bad request |
| Graph đang đồng bộ chậm | Projection chưa tới version yêu cầu | Trả thông tin lag hoặc yêu cầu đọc nguồn phù hợp |

Việc query trả ít hơn `maxRows` trong một lần thực thi không chứng minh toàn bộ đồ thị sẽ luôn giống vậy; phiên bản graph có thể thay đổi ngay sau đó.

## 19. Tính nhất quán, giao dịch và độ mới từ các kho khác

Neo4j Java Driver chạy query trong transaction. Một transaction đọc có semantics nhất quán của Neo4j, nhưng **nhiều HTTP requests riêng** không tự chia sẻ một snapshot bất biến của toàn bộ graph.

### 19.1. Bookmarks khác với cross-store projection watermark

Neo4j Driver có bookmark/causal chaining theo khả năng deployment, giúp điều phối việc nhìn thấy các transaction Neo4j. Nhưng nếu Neo4j là **graph projection** được tạo từ sự kiện nguồn ở MongoDB/Cassandra:

- MongoDB có thể đã commit trạng thái đơn hàng mới.
- Event/outbox consumer có thể vẫn đang xử lý.
- Neo4j projection có thể chưa tạo/xóa quan hệ tương ứng.
- Một Neo4j bookmark không tự chứng minh projection đã xử lý tới **source version** cần thiết.

Muốn đọc đúng mức độ mới, phải theo dõi version/watermark của nguồn và tiến độ consumer. Có thể chấp nhận eventual consistency cho UI khám phá tuyến; không dùng một graph projection trễ như nguồn duy nhất cho thao tác phải bảo đảm tuyến đang hoạt động ngay lúc xác nhận.

### 19.2. Validation ở đường ghi quan trọng như bounded query

Một cuộc nhập dữ liệu tạo nhầm 10.000 cạnh `NEXT_HOP` từ một hub có thể làm mọi query depth 2–4 chậm đột biến. Đường ghi nên:
- Kiểm tra tenant ở cả hai endpoint.
- Tránh duplicate relationships không chủ đích.
- Định nghĩa quan hệ active/time window.
- Bảo vệ danh tính node bằng constraint.
- Ghi nhận degree distribution và kiểm tra outliers.
- Giữ mô hình graph khớp với các đường đọc đã định nghĩa.

Không thể sửa một graph modeling sai bằng cách tăng timeout hoặc làm driver fetch nhiều records hơn.

## 20. Bảo mật, validation và xử lý lỗi ở Java API

### 20.1. Không cho client gửi Cypher tùy ý

Một DTO request nên diễn đạt đúng những tham số sản phẩm chấp nhận:

```java
record ReachabilityRequest(
    String fromHubId,
    int maxDepth,
    int maxRows
) {}
```

Server cần xác thực người dùng và tenant, kiểm tra quyền với hub nguồn, validate depth/limit/ID, chọn query template whitelist, bind values, giới hạn deadline/concurrency và chỉ trả DTO chứa dữ liệu công khai.

Không cho client chọn một relationship type bất kỳ bằng cách nối text vào Cypher. Ngay cả khi dữ liệu truyền vào có vẻ chỉ là tên label, nếu đó là **phần cấu trúc query**, không được coi như một value parameter thông thường.

### 20.2. Lỗi đọc không phải kết quả rỗng

Một anti-pattern:

```java
// Ví dụ sai: che lỗi timeout và mapping.
List<ReachableHub> unsafeRead() {
    try {
        return queryNeo4j();
    } catch (Exception ignored) {
        return List.of();
    }
}
```

Một timeout có thể khiến API báo “không có tuyến”, dẫn đến hủy chuyến hợp lệ. Cần phân loại:

| Lỗi | Ý nghĩa | Cách xử lý |
| --- | --- | --- |
| Query thành công, 0 rows | Không có path trong **phạm vi query** | Trả empty thành công |
| Node start không có/quyền bị từ chối | Không được xem graph đó | Not-found/forbidden theo policy |
| Depth/limit sai | Input ngoài hợp đồng | Validation error |
| Timeout/resource exceeded | Query chưa hoàn tất | Có thể retry có kiểm soát, thu hẹp phạm vi |
| Transient connection/topology error | Hạ tầng tạm unavailable | Retry budget, backoff, monitoring |
| Auth/database privilege error | Thiếu quyền | Sửa policy, không dùng account đặc quyền thay thế |
| Record decode/schema error | Graph không đúng mô hình mong đợi | Báo lỗi dữ liệu, không bỏ qua node |

Khi `executeRead` được retry, callback phải không có side effect ngoài Neo4j. Nếu cần cập nhật Redis/MongoDB sau khi tìm path, làm ở workflow riêng với idempotency/operation ID phù hợp.

### 20.3. Timeout bảo vệ dịch vụ nhưng không sửa truy vấn sai

Một query có depth 4 vẫn có thể tạo hàng triệu ứng viên nếu có supernode. Timeout chỉ dừng tác vụ lỗi hoặc quá chậm; ứng dụng cần giảm work từ **mô hình dữ liệu và điều kiện traversal**, không dùng timeout như cách tối ưu duy nhất. Đặt quota đồng thời theo tenant/use case để một nhóm requests nặng không làm cạn tài nguyên chung.

## 21. Ma trận kiểm thử để phát hiện tăng kết quả bất thường

Dùng Neo4j test instance/container với graph có diamond, cycle và supernode. Không chạy thử nghiệm tạo tải lớn trên production.

| ID | Kịch bản | Kết quả dự kiến |
| --- | --- | --- |
| G01 | Start A, depth 1 | Chỉ B, C, minimumHops=1 |
| G02 | Start A, depth 2 | B, C, D; D là một destination |
| G03 | Start A, depth 3 | B, C, D, E; E có 3 hops |
| G04 | Trả mọi paths từ A depth 1..3 | 6 path rows trên dữ liệu mẫu |
| G05 | `DISTINCT dest` | Không trả D hoặc E hai lần |
| G06 | `*0..3` | Có zero-hop path tới A |
| G07 | Cycle E → A với depth 4 | Có path quay về start A |
| G08 | Thêm relationship `AUDITED_BY` | Query `NEXT_HOP` không đi theo nó |
| G09 | Bỏ hướng cạnh trong query | Kết quả khác, test phát hiện semantics sai |
| G10 | Start ID không tồn tại | Kết quả và mã lỗi theo hợp đồng |
| G11 | Depth 100 từ HTTP | Bị Java whitelist từ chối trước Cypher |
| G12 | Row limit 2 | Tối đa 2 hubs và `truncated=true` khi còn |
| G13 | Graph nhiều nhánh với `LIMIT 2` | PROFILE vẫn cho thấy work trung gian |
| G14 | Nhiều paths cùng đích | `min(length(p))` đúng |
| G15 | Supernode degree lớn | Theo dõi DB Hits, latency và timeouts |
| G16 | Một path qua node tenant khác | Bị loại, không vượt scope |
| G17 | Edge `active=false` | Không dùng route inactive |
| G18 | Node trung gian không có label `Hub` | Bị lọc theo schema policy |
| G19 | Simple path predicate và cycle | Không lặp node theo điều kiện |
| G20 | Shortest A→E với depth 2 và 3 | Depth 2 không có, depth 3 có |
| G21 | Nhiều shortest paths cùng độ dài | Hợp đồng one/all shortest được xác định |
| G22 | Graph đổi giữa hai API pages | Không giả định snapshot |
| G23 | Driver timeout | Không chuyển lỗi thành `items=[]` |
| G24 | Managed transaction callback retry | Không nhân đôi external effect |
| G25 | Start không có index/constraint | EXPLAIN cho thấy plan kém |
| G26 | APOC procedure không có/không được cấp quyền | Feature optional báo rõ |
| G27 | Projection trễ sau MongoDB commit | Không coi Neo4j bookmark là source watermark |
| G28 | Bulk import duplicate relations | Cảnh báo degree growth/plan kém |
| G29 | Hai tenant có cùng `hubId` | Không truy cập chéo tenant |
| G30 | API trả DTO thay `Path` | Không lộ properties nội bộ |

### 21.1. Oracle BFS thuần Java cho graph test nhỏ

```java
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

final class ReachabilityOracle {
    static Map<String, Integer> minimumHops(
        String source,
        Map<String, Set<String>> outgoing,
        int maxDepth
    ) {
        Map<String, Integer> found = new HashMap<>();
        Set<String> visited = new HashSet<>();
        Set<String> frontier = Set.of(source);
        visited.add(source);

        for (int depth = 1; depth <= maxDepth; depth++) {
            Set<String> next = new HashSet<>();

            for (String node : frontier) {
                for (String neighbor : outgoing.getOrDefault(
                    node, Set.of()
                )) {
                    if (visited.add(neighbor)) {
                        next.add(neighbor);
                        found.put(neighbor, depth);
                    }
                }
            }

            frontier = next;
            if (frontier.isEmpty()) {
                break;
            }
        }

        return found;
    }
}
```

Oracle BFS trả **mỗi reachable node khác start một lần**, theo hop nhỏ nhất từ start. Với graph mẫu và depth 3: B=1, C=1, D=2, E=3.

**Khác biệt cần test:** query Cypher `*1..4` có thể trả lại start A do cycle; oracle đã đánh dấu start là visited nên không đưa A vào results. Nếu API không cho phép trả start như destination, thêm điều kiện `dest <> start` vào Cypher, rồi so sánh với oracle theo cùng semantics. Không coi hai cách tính khác nhau này là lỗi driver.

### 21.2. Test tích hợp thật khác với mock

Một driver mock có thể trả rows như ý, nhưng không chứng minh:
- Cypher tạo đúng sáu paths trên graph mẫu.
- Cypher `*1..3` cư xử đúng với cycles và parallel relationships.
- Composite uniqueness constraint đã được tạo.
- Shortest-path có cùng predicates/mức chi phí dự kiến.
- Tenant filter không vượt qua node trung gian.
- `EXPLAIN` thực sự dùng index seek ở start.
- APOC tồn tại và được ACL cho phép ở deployment.
- Neo4j Java Driver timeout/managed retry được mapping đúng.

Dùng integration tests trên database version tương thích với dữ liệu graph có nhánh, chu trình và hub cực nhiều edges. Bộ dữ liệu 5 nodes chỉ giúp kiểm tra correctness, không chứng minh performance với graph production.

## 22. Bài thực hành: tìm hub trong ba chặng với ngân sách chặt

Một dịch vụ Java sử dụng MongoDB làm nguồn đơn hàng, Cassandra lưu lịch sử scan, Redis cache tracking và Neo4j duy trì **graph projection tuyến giao vận**. Yêu cầu UI: tìm hubs có thể đến từ hub hiện tại trong **không quá ba chặng**, đồng thời một API khác cần một **shortest path** tới hub đích đã định danh.

Điều kiện:
- Graph đa tenant; mọi node trung gian phải đúng tenant.
- Chỉ đi theo `NEXT_HOP` đang active và đúng hướng.
- `maxDepth` do caller chọn trong 1..3; depth 4 chỉ được phép cho use case/quyền đặc biệt.
- Tối đa 100 destination cards; trả `minimumHops` và `truncated`.
- Query có deadline, monitoring và concurrency quota.
- Không trả mọi path object hay dữ liệu nội bộ.
- Neo4j projection có thể trễ sau commit ở MongoDB.

**Nhiệm vụ:**

1. Tạo graph có diamond và cycle, giải thích số path khác số unique destinations.
2. Viết constraint danh tính hub `(tenantId, hubId)` và quan hệ đúng chiều.
3. Viết Cypher cho depth 1, 2, 3; giải thích `*0..3` và `*1..`.
4. Dùng phản ví dụ chứng minh `LIMIT` không đủ để bảo vệ traversal depth.
5. Viết query trả mỗi hub một lần và `minimumHops`, đồng thời kiểm tra tenant/active ở toàn path.
6. Tạo một quan hệ cross-tenant sai; kiểm tra reader không đi qua.
7. Thực hiện whitelist độ sâu trong Java; bind `tenantId/hubId/rowLimit`.
8. Viết adapter Neo4j Driver dùng `executeRead`, DTO, timeout và giới hạn rows.
9. Viết bounded shortest-path từ một endpoint tới một endpoint đã biết; so sánh với enumerate-all-paths.
10. Dùng `EXPLAIN/PROFILE` trên graph supernode để chỉ ra index seek, expansion rows, DB hits và sort/aggregation cost.
11. Lập 10+ integration tests về depth, direction, cycle, tenant, active, timeout, truncation và schema.
12. Nếu cần trả 10.000 reachable destinations, đề xuất materialized read model hoặc batch checkpoint thay vì `SKIP` sâu.
13. Nêu cách dùng source watermark/version để thông báo lag của Neo4j graph projection.
14. Thiết kế bốn trạng thái HTTP khác nhau khi không có đường, truncated, timeout và forbidden.

**Tiêu chí đạt:** câu trả lời phải tách **tập hubs** và **tập paths**, giới hạn depth ngay trong query, giới hạn cardinality/time ở nhiều lớp, kiểm tra graph cycle/supernode/tenant và không dùng `LIMIT` như một bảo đảm duyệt ít cạnh.

## 23. Checklist trước khi triển khai bounded traversal Neo4j

1. **Đơn vị kết quả rõ:** node đích, một route, mọi paths, shortest path hay reachability boolean?
2. **Anchored start:** tìm từ node xác định bằng constraint/index thay vì toàn graph không cần thiết.
3. **Giới hạn depth trong pattern:** dùng `*1..D`, D do server kiểm soát.
4. **Định nghĩa hop:** đếm relationships, không nhầm với số nodes; zero-hop có thể trả start.
5. **Giới hạn loại/hướng quan hệ:** whitelist đúng nghiệp vụ.
6. **Bảo vệ tenant:** start, node trung gian, end và quyền request đều nằm trong phạm vi.
7. **Kiểm tra thời hiệu:** trạng thái active, validity và version của route.
8. **Hiểu cycles/uniqueness:** trail không luôn là simple path; `DISTINCT end` khác dedup path.
9. **Không nhầm `LIMIT` với work budget:** row cap, deadline, concurrency quota, supernode policy.
10. **Không gom vô hạn:** tránh `collect(p)` hoặc `result.list()` trên query lớn.
11. **Trả DTO tối thiểu:** không expose raw Neo4j nodes/relationships/path metadata.
12. **Có kế hoạch thực thi:** `EXPLAIN`, `PROFILE` ở môi trường an toàn và benchmark fan-out.
13. **Không dựa toàn bộ vào index:** index start không tự giảm degree ở mọi bước.
14. **Công bố truncated:** giới hạn rows không có nghĩa đã liệt kê đầy đủ.
15. **Không hứa snapshot qua HTTP requests:** graph có thể đổi giữa các lần đọc.
16. **Shortest path đúng mục tiêu:** min hops khác weighted route và cần lọc hợp lệ đúng chỗ.
17. **Plugin chỉ là tùy chọn:** APOC/GDS availability và ACL phải được xác minh.
18. **Timeout/retry có giới hạn:** không che timeout thành empty result.
19. **Test phản ví dụ:** diamond, cycles, supernodes, tenant bridge, inactive edges, graph drift.
20. **Hiểu độ mới cross-store:** Neo4j bookmark khác source projection watermark.
21. **Đường ghi đúng:** tránh duplicate/cross-tenant edges và đo degree growth.
22. **Có chiến lược khi quá đắt:** precomputed reachability, BFS bounded hoặc read model phù hợp.

### 23.1. Tài liệu kỹ thuật tham khảo

- [Neo4j Cypher Manual](https://neo4j.com/docs/cypher-manual/current/): variable-length patterns, quantified path patterns, shortest path, planner và performance.
- [Neo4j Java Driver Manual](https://neo4j.com/docs/java-manual/current/): sessions, managed transactions, parameters, retries và result consumption.
- [Neo4j Operations Manual](https://neo4j.com/docs/operations-manual/current/): security, query timeout, resource limits và monitoring.
- [APOC Documentation](https://neo4j.com/docs/apoc/current/): path expansion, uniqueness và optional procedures.
- [Neo4j Graph Data Science](https://neo4j.com/docs/graph-data-science/current/): graph algorithms và in-memory projections cho các tác vụ phù hợp.

Cú pháp Cypher và hành vi planner/driver có thể thay đổi giữa các releases. Hãy dùng tài liệu **đúng version đang triển khai** và integration tests để xác minh, không mặc định plugin tùy chọn có trên mọi database.

**Kết luận:** giới hạn độ sâu là **ràng buộc tính đúng lẫn kiểm soát chi phí** trong truy vấn graph. Một bounded traversal cần có start xác định, relationship type/hướng phù hợp, biên số hop ngay trong pattern, policy về cycle và duplicate paths, thêm giới hạn rows, thời gian và tải đồng thời. `LIMIT` và `DISTINCT` chỉ xử lý hình dạng kết quả; chúng **không thay thế** giới hạn duyệt. Trong ứng dụng Java, hãy dùng Cypher templates whitelist, DTO tối thiểu, `EXPLAIN/PROFILE` và kiểm thử graph nhiều nhánh trước khi triển khai production.
