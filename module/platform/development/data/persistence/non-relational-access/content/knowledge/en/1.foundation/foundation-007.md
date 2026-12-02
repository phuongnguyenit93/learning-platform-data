# Các khái niệm cần biết: khóa, tài liệu, phân vùng, bản sao và chỉ mục

Khi ứng dụng Java truy cập NoSQL, năm khái niệm **khóa (key)**, **tài liệu (document)**, **phân vùng (partition/shard)**, **bản sao (replica)** và **chỉ mục (index)** quyết định dữ liệu được tổ chức như thế nào, một truy vấn phải đi đến đâu, và điều gì xảy ra khi dữ liệu lớn lên hoặc một máy chủ gặp sự cố. Chúng xuất hiện trong MongoDB, Redis, Cassandra và Neo4j nhưng có cách thể hiện khác nhau. Hiểu đúng sự khác biệt giúp chọn cấu trúc dữ liệu, driver và cách đọc/ghi phù hợp với yêu cầu nghiệp vụ.

## 1. Bức tranh tổng thể

Giả sử một hệ thống có người dùng `u42`, cần lưu hồ sơ, danh sách hoạt động và các mối quan hệ theo dõi:

- **Khóa** giúp xác định hoặc định tuyến đến dữ liệu của `u42`.
- **Tài liệu** có thể gom các trường của hồ sơ vào một đơn vị đọc/ghi.
- **Phân vùng** quyết định dữ liệu nào được đặt cùng nhau và được phân phối đến các nút nào khi mở rộng.
- **Bản sao** duy trì nhiều bản dữ liệu để tăng khả năng sẵn sàng và chịu lỗi.
- **Chỉ mục** tạo đường tra cứu hiệu quả cho các điều kiện truy vấn thay vì phải xem toàn bộ bản ghi.

| Mô hình | Hệ quản trị tiêu biểu | Đơn vị dữ liệu thường gặp | Cách truy cập nổi bật |
| --- | --- | --- | --- |
| Document | MongoDB | Tài liệu BSON trong collection | Tìm theo `_id` hoặc trường được lập chỉ mục; lọc, sắp xếp, tổng hợp |
| Key–value | Redis | Khóa ánh xạ đến chuỗi, hash, list, set, sorted set... | Truy cập trực tiếp qua khóa; thao tác theo kiểu dữ liệu |
| Wide-column | Cassandra | Hàng được tổ chức trong các partition và sắp theo clustering column | Truy vấn hiệu quả khi biết partition key và phạm vi clustering key |
| Graph | Neo4j | Node, relationship và property | Tìm điểm bắt đầu, rồi duyệt các quan hệ theo mẫu đồ thị |

**Điểm cần nhớ:** NoSQL là một nhóm mô hình lưu trữ; không có một kiểu khóa, một thuật toán phân vùng hay một cơ chế chỉ mục chung cho tất cả các hệ.

## 2. Khóa: định danh và định tuyến dữ liệu

### 2.1. Không phải khóa nào cũng làm cùng một việc

Một hệ thống có thể có nhiều loại khóa:

| Khái niệm | Mục đích | Ví dụ |
| --- | --- | --- |
| Khóa định danh | Xác định một đối tượng hay bản ghi | `_id: "u42"` trong MongoDB |
| Khóa truy cập | Tên dùng để lấy giá trị trực tiếp | `user:u42:profile` trong Redis |
| Partition key | Xác định phân vùng logic hoặc cách định tuyến dữ liệu | `(tenant_id, user_id, event_month)` trong Cassandra |
| Clustering key | Xác định thứ tự và phân biệt các hàng bên trong một partition | `(occurred_at, event_id)` trong Cassandra |
| Shard key | Giúp phân phối và định tuyến tài liệu giữa các shard | Một hoặc nhiều trường của collection MongoDB được sharding |
| Khóa nghiệp vụ | Giá trị có ý nghĩa trong miền nghiệp vụ | `email`, `orderCode`; có thể thay đổi theo thời gian |

Một **khóa chính** không nhất thiết chỉ gồm một cột. Trong Cassandra, primary key gồm partition key và có thể có thêm clustering columns. Trong MongoDB, trường `_id` là định danh duy nhất trong collection và có chỉ mục `_id` mặc định. Với Redis, chính chuỗi khóa là điểm truy cập của phần lớn thao tác. Trong Neo4j, một node có định danh nội bộ, nhưng ứng dụng thường dùng property như `User.id` cùng ràng buộc duy nhất để định danh ổn định theo nghiệp vụ.

### 2.2. Thiết kế khóa từ truy vấn cần phục vụ

Một khóa tốt cần xét đồng thời **tính duy nhất**, **độ ổn định**, **mẫu truy cập** và **khả năng phân phối tải**. Ví dụ, dùng địa chỉ email làm định danh chính sẽ bất tiện khi người dùng đổi email. Một ID ổn định như `u42` có thể phù hợp hơn; email khi đó là thuộc tính được kiểm tra duy nhất riêng.

Đối với Redis, có thể quy ước namespace dễ đọc:

```text
user:u42:profile             -> hồ sơ đã tuần tự hóa
user:u42:session:7ab         -> thông tin phiên, có TTL
post:p808:likes             -> set các user ID đã thích
leaderboard:2026-11         -> sorted set điểm xếp hạng
```

`TTL` (thời gian sống) có thể khiến một khóa tự hết hạn. Vì vậy không nên mặc định rằng dữ liệu cache trong Redis luôn tồn tại hoặc có thể thay thế nguồn dữ liệu chính nếu ứng dụng chưa thiết kế cơ chế bền vững tương ứng.

Với Cassandra, giả sử API thường hỏi: “Lấy 20 hoạt động mới nhất của người dùng trong một tháng”. Một bảng được thiết kế *theo câu truy vấn* có thể là:

```sql
CREATE TABLE activity_by_user_month (
    tenant_id text,
    user_id text,
    event_month text,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    PRIMARY KEY ((tenant_id, user_id, event_month), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);

SELECT occurred_at, event_type
FROM activity_by_user_month
WHERE tenant_id = 't1'
  AND user_id = 'u42'
  AND event_month = '2026-11'
LIMIT 20;
```

Ở đây, ba cột trong hai lớp dấu ngoặc tròn `((...))` tạo thành **một partition key tổng hợp**; `occurred_at` và `event_id` là clustering columns. Truy vấn đi vào đúng partition và đọc theo thứ tự đã định. `event_month` giúp giới hạn kích thước mỗi partition; nếu một người dùng tạo quá nhiều sự kiện mỗi tháng, cần cân nhắc chia nhỏ theo tuần/ngày hoặc cách bucket khác. Không thể tùy tiện bỏ các điều kiện partition key rồi kỳ vọng Cassandra vẫn truy vấn nhanh như cơ sở dữ liệu quan hệ có thể quét bảng.

## 3. Tài liệu: gom dữ liệu theo một đơn vị sử dụng

Tài liệu là khái niệm trọng tâm của document database. MongoDB lưu tài liệu ở định dạng **BSON**, hỗ trợ các trường, giá trị lồng nhau và mảng. Một ví dụ hồ sơ:

```javascript
{
  _id: "u42",
  tenantId: "t1",
  displayName: "Lan",
  preferences: { language: "vi", theme: "dark" },
  addresses: [
    { label: "home", city: "Hà Nội" },
    { label: "office", city: "Đà Nẵng" }
  ]
}
```

Ứng dụng có thể lấy hồ sơ bằng một truy vấn theo `_id`, kể cả khi nội dung lồng nhiều cấp. Các trường trong hai tài liệu không bắt buộc phải giống hệt nhau, nhưng ứng dụng Java vẫn cần quy tắc schema, kiểm tra dữ liệu và chiến lược xử lý những phiên bản tài liệu cũ.

Hai cách mô hình hóa phổ biến:

- **Nhúng (embed):** Đặt `preferences`, các địa chỉ nhỏ và thường được đọc cùng hồ sơ ngay trong tài liệu. Có lợi cho lần đọc chung và cập nhật nguyên tử trong một tài liệu.
- **Tham chiếu (reference):** Lưu ID của đối tượng khác, ví dụ `authorId` trong bài viết. Phù hợp khi dữ liệu tăng không giới hạn, có vòng đời riêng, cần chia sẻ hoặc được truy vấn độc lập.

Ví dụ, nhúng **toàn bộ** hàng triệu hoạt động vào mảng `activities` của tài liệu người dùng sẽ làm tài liệu phình to, việc cập nhật trở nên nặng và có thể vượt giới hạn kích thước tài liệu BSON của MongoDB (16 MiB). Tách hoạt động sang collection riêng hoặc một mô hình khác thường hợp lý hơn.

**Tính nguyên tử:** MongoDB bảo đảm thao tác ghi trên **một tài liệu** là nguyên tử, kể cả khi cập nhật nhiều trường trong tài liệu đó. Giao dịch nhiều tài liệu cũng được hỗ trợ, nhưng cần xem chi phí và phạm vi giao dịch. Không nên suy từ tính nguyên tử của một tài liệu thành tính nguyên tử cho mọi collection hoặc mọi cơ sở dữ liệu trong ứng dụng.

Khái niệm “document” không đồng nghĩa với mọi giá trị JSON. Redis có thể lưu chuỗi JSON hoặc cấu trúc khác dưới một khóa, nhưng khả năng truy vấn theo trường và chỉ mục phụ thuộc kiểu dữ liệu cùng những thành phần được triển khai. Cassandra lưu hàng theo partition và clustering columns, còn Neo4j ưu tiên node/relationship cho dữ liệu liên kết.

## 4. Phân vùng: dữ liệu nằm ở đâu khi mở rộng?

**Phân vùng** là cách chia dữ liệu thành các phần để bố trí, định tuyến và xử lý. Khi cần mở rộng theo chiều ngang, các phần này có thể được đặt trên nhiều nút hoặc shard. Cần phân biệt khái niệm phân vùng logic với đơn vị lưu trữ hay phân phối vật lý mà từng hệ quản trị dùng.

```mermaid
flowchart TD
    J[Ứng dụng Java] --> K[Chọn khóa định tuyến]
    K --> P1[Phân vùng A]
    K --> P2[Phân vùng B]
    K --> P3[Phân vùng C]
    P1 --> N1[Nút / nhóm nút 1]
    P2 --> N2[Nút / nhóm nút 2]
    P3 --> N3[Nút / nhóm nút 3]
```

Trong sơ đồ, cùng một khóa định tuyến phải dẫn đến đúng nơi chứa dữ liệu liên quan. Mỗi hệ có cách xác định nơi đó riêng:

| Công nghệ | Cách liên hệ với phân vùng |
| --- | --- |
| **MongoDB** | Collection được sharding dùng **shard key** để phân phối tài liệu; bộ định tuyến có thể nhắm tới shard phù hợp nếu bộ lọc có thông tin khóa đủ dùng. Truy vấn thiếu thông tin định tuyến có thể phải liên hệ nhiều shard. |
| **Redis Cluster** | Một khóa được ánh xạ vào **một trong 16.384 hash slot**; slot được phân bổ cho các node. Các thao tác nhiều khóa cần xét yêu cầu cùng slot; hash tag như `{u42}` giúp chủ động đặt các khóa liên quan cùng slot. |
| **Cassandra** | **Partition key** được băm thành token; cơ chế phân phối token và replication xác định các node chịu trách nhiệm. Các hàng trong một partition được sắp theo clustering columns. |
| **Neo4j** | Mô hình truy vấn cốt lõi là duyệt đồ thị. Không nên áp dụng máy móc shard key kiểu Cassandra/MongoDB cho Neo4j; khả năng phân phối dữ liệu phụ thuộc kiến trúc và phiên bản triển khai. |

### 4.1. Chọn khóa phân vùng có tác động đến hiệu năng

Giả sử hệ thống có nhiều tenant. Nếu chỉ dùng `tenant_id` làm partition key, toàn bộ hoạt động của một tenant lớn có thể dồn vào một partition rất lớn hoặc tạo điểm nóng. Thêm `user_id` và bucket thời gian giúp chia nhỏ tải, nhưng cũng buộc truy vấn phải biết các thành phần khóa này hoặc thực hiện nhiều lần đọc để tổng hợp.

Ba câu hỏi thiết kế quan trọng:

1. API thường đọc dữ liệu theo điều kiện nào? Có thể định tuyến trực tiếp bằng khóa đó không?
2. Khóa có phân bố đều theo số lượng bản ghi **và lưu lượng thực tế** không? Một khóa ít bản ghi vẫn có thể rất “nóng” nếu bị truy cập liên tục.
3. Kích thước một partition có thể tăng không giới hạn không? Nếu có, cần bucket, giới hạn, hoặc mô hình truy cập khác.

**Phân vùng không đồng nghĩa với sao lưu.** Chia tập dữ liệu thành ba phần giúp phân phối công việc, nhưng nếu mỗi phần chỉ có một bản và nút giữ phần đó lỗi thì dữ liệu có thể không truy cập được. Đó là lý do cần xem tiếp cơ chế bản sao.

## 5. Bản sao: tăng sẵn sàng và lựa chọn tính nhất quán

**Bản sao (replica)** là một bản dữ liệu được giữ trên một nút khác theo cơ chế của hệ thống. Mục tiêu thường là chịu lỗi, duy trì dịch vụ và đôi khi mở rộng khả năng đọc. Một partition có thể có nhiều replica; đây là hai trục khác nhau: **partition chia tập dữ liệu**, còn **replication nhân dữ liệu**.

```mermaid
flowchart LR
    P[Phân vùng hoạt động của u42] --> R1[Replica trên nút A]
    P --> R2[Replica trên nút B]
    P --> R3[Replica trên nút C]
```

| Công nghệ | Ví dụ cơ chế bản sao | Điều ứng dụng phải cân nhắc |
| --- | --- | --- |
| MongoDB | Replica set có primary và các secondary | `writeConcern`, `readConcern` và nơi đọc tác động đến độ bền, độ mới của dữ liệu và khả năng phục vụ khi lỗi. |
| Redis | Primary thường truyền cập nhật sang replica theo cơ chế bất đồng bộ | Replica có thể chậm hơn primary; việc chuyển vai trò khi lỗi không mặc nhiên bảo đảm không mất ghi gần nhất. |
| Cassandra | Dữ liệu partition được lưu trên nhiều node theo replication factor | Consistency level của từng thao tác, ví dụ `LOCAL_QUORUM`, quyết định số replica cần phản hồi theo topology đã cấu hình. |
| Neo4j | Triển khai cluster có các thành viên phối hợp duy trì cơ sở dữ liệu | Vai trò đọc/ghi, tính sẵn sàng và bảo đảm nhất quán phụ thuộc chế độ cluster và cấu hình cụ thể. |

Một ghi được xác nhận bởi một nút và ghi được xác nhận bởi đa số replica không có cùng mức bảo đảm khi xảy ra lỗi. Tương tự, đọc từ replica bất đồng bộ có thể trả kết quả cũ ngay sau khi ghi ở primary. Với ứng dụng Java, lựa chọn timeout, cơ chế retry và mức nhất quán cần xuất phát từ yêu cầu nghiệp vụ: ví dụ màn hình thống kê có thể chấp nhận trễ ngắn; kiểm tra quyền truy cập hoặc xử lý thanh toán thường yêu cầu quy tắc chặt chẽ hơn.

Các bảo đảm thực tế tùy hệ thống và cấu hình; không thể gọi chung mọi truy vấn của một NoSQL database là “eventually consistent” hoặc “strongly consistent”.

**Replica không thay thế backup.** Lệnh xóa nhầm hay dữ liệu bị ghi sai có thể được nhân sang tất cả replica. Khả năng phục hồi lịch sử vẫn cần bản sao lưu, kiểm tra khả năng khôi phục và chính sách lưu trữ phù hợp.

## 6. Chỉ mục: tìm đúng dữ liệu mà không quét tất cả

Chỉ mục (index) duy trì cấu trúc phụ giúp tìm giá trị theo điều kiện nhất định. Đổi lại, chỉ mục chiếm tài nguyên và thường khiến ghi/cập nhật tốn thêm chi phí. Có chỉ mục không có nghĩa mọi truy vấn đều tự động nhanh; truy vấn, độ chọn lọc, thứ tự trường và kế hoạch thực thi vẫn quan trọng.

### 6.1. Ví dụ MongoDB: chỉ mục theo mẫu truy vấn

API cần lấy 20 hoạt động mới nhất của một người dùng trong một tenant:

```javascript
db.activities.createIndex({ tenantId: 1, userId: 1, occurredAt: -1 });

db.activities
  .find({ tenantId: "t1", userId: "u42" })
  .sort({ occurredAt: -1 })
  .limit(20);
```

Chỉ mục ghép được thiết kế theo điều kiện lọc `tenantId`, `userId` và chiều sắp xếp `occurredAt`. Thứ tự các trường trong chỉ mục ảnh hưởng đến những truy vấn có thể dùng hiệu quả chỉ mục đó. Hãy dùng `explain()` để kiểm tra kế hoạch thực thi thay vì đoán hệ quản trị đã dùng chỉ mục hay chưa. Nếu collection được sharding, còn phải xem truy vấn có định tuyến hiệu quả bằng shard key không; **index** và **shard key** giải quyết hai bài toán có liên hệ nhưng khác nhau.

### 6.2. Chỉ mục trong từng mô hình

| Công nghệ | Cách truy xuất và lưu ý về chỉ mục |
| --- | --- |
| **MongoDB** | Có index `_id` mặc định; hỗ trợ nhiều loại index cho field, field ghép và dữ liệu đặc thù. Chọn chỉ mục dựa trên lọc, sắp xếp và tần suất truy vấn. |
| **Redis** | Truy cập bằng key là thao tác chính, thường rất nhanh. Muốn tìm “mọi user ở Hà Nội” có thể cần cấu trúc phụ do ứng dụng quản lý (set/sorted set) hoặc khả năng search/index của thành phần Redis được triển khai. Redis key lookup không tương đương index tùy ý theo mọi field. |
| **Cassandra** | Partition key và clustering columns quyết định đường đọc chính. Các cơ chế secondary index, chẳng hạn Storage-Attached Index (SAI) khi được hỗ trợ, có trường hợp hữu ích nhưng không loại bỏ nhu cầu thiết kế bảng theo truy vấn và giới hạn truy cập. |
| **Neo4j** | Index trên property giúp xác định node/relationship đầu vào cho truy vấn. Sau khi có điểm bắt đầu, engine có thể duyệt các cạnh; ràng buộc duy nhất thường được dùng cho ID nghiệp vụ. |

Ví dụ với Neo4j, có thể ràng buộc ID người dùng duy nhất và dùng nó làm điểm bắt đầu duyệt quan hệ:

```cypher
CREATE CONSTRAINT user_id_unique IF NOT EXISTS
FOR (u:User) REQUIRE u.id IS UNIQUE;

MATCH (u:User {id: 'u42'})-[:FOLLOWS]->(other:User)
RETURN other.id AS followedUserId
LIMIT 20;
```

Với Redis, nếu ứng dụng tự duy trì `users:city:hanoi` là set các user ID, nó phải cập nhật set khi user đổi thành phố. Một cập nhật profile thành công nhưng cập nhật set thất bại sẽ tạo **chỉ mục phụ không nhất quán**. Cần giải quyết bằng quy trình cập nhật phù hợp (chẳng hạn thao tác nguyên tử trong cùng điều kiện Redis cho phép, hoặc cơ chế đồng bộ và sửa sai).

### 6.3. Chỉ mục không sửa được mọi thiết kế dữ liệu

Các dấu hiệu cần xem xét lại thiết kế bao gồm: phải quét nhiều partition để trả một trang kết quả; phải tạo quá nhiều index cho từng biến thể truy vấn; thao tác ghi chậm rõ rệt khi thêm index; hay một giá trị khóa nhận phần lớn lưu lượng. Khi đó cần quay lại câu hỏi **API đọc theo cách nào**, **dữ liệu đặt cùng nhau ra sao** và **nên chọn mô hình lưu trữ nào**.

## 7. Ghép năm khái niệm vào bài toán ứng dụng Java

Giả sử một dịch vụ Java cần: hiển thị hồ sơ, lấy hoạt động gần đây, kiểm tra quan hệ theo dõi và tăng tốc truy vấn hồ sơ thường gặp. Bảng sau minh họa một số lựa chọn thiết kế, **không hàm ý phải dùng cả bốn cơ sở dữ liệu trong một sản phẩm**:

| Nhu cầu | Lựa chọn minh họa | Khóa / đơn vị dữ liệu | Điểm cần kiểm tra |
| --- | --- | --- | --- |
| Đọc/cập nhật hồ sơ có nhiều trường lồng nhau | MongoDB | Tài liệu `users` có `_id = "u42"` | Embed/reference, index và mức nguyên tử cần thiết |
| Cache hồ sơ tần suất đọc cao | Redis | `user:u42:profile` với TTL | Cache miss, hết hạn, làm mới, tính nhất quán với nguồn chính |
| 20 hoạt động mới nhất theo người dùng và tháng | Cassandra | Partition `(tenant_id, user_id, event_month)` | Kích thước partition, thứ tự clustering, consistency level |
| Liệt kê đối tượng mà user theo dõi | Neo4j | Node `User{id}` và cạnh `FOLLOWS` | Constraint/index cho điểm bắt đầu, hướng và độ sâu duyệt |

Một ví dụ nhỏ ở tầng Java cho thấy cấu trúc khóa ảnh hưởng trực tiếp đến lệnh driver. Các đoạn sau chỉ tập trung vào **đường truy cập dữ liệu**; việc tạo client, quản lý tài nguyên, xác thực và xử lý lỗi được lược bỏ:

**MongoDB Java sync driver — tìm theo định danh tài liệu:**

```java
MongoCollection<Document> users = mongoDatabase.getCollection("users");
Document profile = users.find(Filters.eq("_id", "u42")).first();
```

**Redis với Lettuce — lấy trực tiếp theo key:**

```java
RedisCommands<String, String> redis = connection.sync();
String cachedProfile = redis.get("user:u42:profile"); // Có thể null khi cache miss
```

**Cassandra Java driver — nêu đủ partition key:**

```java
PreparedStatement select = cqlSession.prepare(
    "SELECT occurred_at, event_type FROM activity_by_user_month " +
    "WHERE tenant_id = ? AND user_id = ? AND event_month = ? LIMIT 20");
ResultSet result = cqlSession.execute(select.bind("t1", "u42", "2026-11"));
```

**Neo4j Java driver — định vị node rồi duyệt quan hệ:**

```java
try (var session = neo4jDriver.session()) {
    var records = session.run(
        "MATCH (u:User {id: $id})-[:FOLLOWS]->(v:User) " +
        "RETURN v.id AS id LIMIT 20",
        Map.of("id", "u42")
    ).list();
}
```

Từ ví dụ này có thể thấy **driver Java không tự sửa được khóa dữ liệu thiết kế sai**. Một truy vấn Cassandra thiếu partition key, một lệnh MongoDB cần quét nhiều shard hoặc một truy vấn Neo4j bắt đầu từ quá nhiều node có thể chậm dù mã Java ngắn. Cần đánh giá kế hoạch truy vấn, số lần đi qua mạng và phạm vi dữ liệu cần đọc.

Khi triển khai thật, hãy xác định thêm: timeout và retry có an toàn khi thao tác ghi bị gửi lại không; ứng dụng có cần idempotency key không; mức nhất quán đọc/ghi nào phù hợp; và một API cần bao nhiêu lượt truy vấn đến các kho dữ liệu. Việc chia dữ liệu qua nhiều công nghệ tạo thêm chi phí đồng bộ, vận hành và quan sát lỗi.

## 8. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
| --- | --- |
| “Có primary key thì luôn tìm nhanh theo mọi thuộc tính.” | Khóa giúp đường truy cập mà hệ thống thiết kế cho nó; tìm theo field khác có thể cần index hoặc bảng/mô hình bổ sung. |
| “Document giống một hàng SQL, cứ nhúng mọi quan hệ vào.” | Nhúng thuận tiện cho dữ liệu có vòng đời chung và kích thước hợp lý; tập con tăng không giới hạn có thể cần tách. |
| “Partition key càng ít cột càng tốt.” | Cần cân bằng khả năng định tuyến, phân bố tải và kích thước partition; khóa quá thô có thể gây điểm nóng. |
| “Ba replica nghĩa là ba shard.” | Shard/partition chia dữ liệu; replica lưu các bản của phần dữ liệu đó. |
| “Có replica thì không cần backup.” | Sự cố logic như xóa nhầm vẫn có thể lan đến toàn bộ replica. |
| “Index luôn giúp ghi và đọc nhanh hơn.” | Index thường giúp những truy vấn phù hợp, nhưng tiêu thụ tài nguyên và tăng chi phí duy trì khi ghi. |
| “Mọi NoSQL đều không có giao dịch hoặc chỉ nhất quán cuối cùng.” | Khả năng giao dịch và nhất quán phụ thuộc hệ quản trị, loại thao tác và cấu hình cụ thể. |

## 9. Bài tập vận dụng

Xét hệ thống có API: `GET /tenants/{tenantId}/users/{userId}/activities?month=2026-11` trả 20 sự kiện mới nhất; `GET /users/{id}` lấy hồ sơ; và `GET /users/{id}/following` trả các tài khoản đang theo dõi.

1. **Xác định khóa:** Với API hoạt động, trường nào là partition key và trường nào là clustering key trong bảng Cassandra ở mục 2? Vì sao cần `event_month`?
2. **Thiết kế tài liệu:** Nên nhúng một số địa chỉ nhỏ vào tài liệu hồ sơ hay nhúng toàn bộ lịch sử hoạt động? Giải thích bằng kích thước, cách đọc và vòng đời dữ liệu.
3. **Phân vùng và điểm nóng:** Nếu một user có hàng triệu hoạt động mỗi ngày, `event_month` có còn đủ để kiểm soát kích thước partition không? Có thể chia nhỏ như thế nào?
4. **Bản sao:** Nếu một node Redis replica chậm cập nhật, kết quả đọc ngay sau khi ghi vào primary có thể khác nhau thế nào? Việc có replica có giúp khôi phục một lệnh xóa nhầm không?
5. **Chỉ mục:** Với truy vấn MongoDB lọc theo `tenantId`, `userId` và sắp xếp theo `occurredAt` giảm dần, hãy đề xuất chỉ mục và cách kiểm tra nó được dùng.

**Gợi ý đối chiếu:** (1) Partition key là `(tenant_id, user_id, event_month)`, clustering key là `(occurred_at, event_id)`; bucket thời gian giới hạn quy mô mỗi partition. (2) Nhúng dữ liệu nhỏ, thường đọc cùng nhau; tách lịch sử tăng liên tục. (3) Cân nhắc bucket theo ngày/giờ hoặc bucket tải và điều chỉnh truy vấn cho phù hợp. (4) Đọc replica có thể thấy dữ liệu cũ; replica không thay thế backup. (5) Có thể dùng `{ tenantId: 1, userId: 1, occurredAt: -1 }` rồi xem kế hoạch bằng `explain()`.

## 10. Ghi nhớ để chuyển sang thiết kế truy cập NoSQL

Trước khi chọn driver hay viết repository cho Java, hãy mô tả **các truy vấn quan trọng và tần suất của chúng**, rồi quyết định khóa định danh, cách gom dữ liệu thành document/partition, chiến lược phân phối và replication, cùng những index thực sự cần thiết. Luôn kiểm tra trường hợp dữ liệu lớn, khóa nóng, replica trễ và truy vấn không có đường định tuyến rõ ràng. Chính các quyết định này xác định phần lớn chi phí và độ tin cậy của việc đọc/ghi với MongoDB, Redis, Cassandra và Neo4j.
