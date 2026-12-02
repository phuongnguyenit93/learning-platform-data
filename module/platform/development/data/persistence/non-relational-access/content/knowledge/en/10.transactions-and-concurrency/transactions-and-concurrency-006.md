# Phạm vi cô lập, khả năng đọc lại và giới hạn của từng loại giao dịch

Khi ứng dụng Java thực hiện hai lệnh đọc liên tiếp, liệu chúng có nhìn thấy **cùng một trạng thái dữ liệu**? Nếu một luồng khác cập nhật bản ghi giữa hai lần đọc, kết quả có thay đổi không? Nếu cập nhật đơn hàng và tồn kho trong một transaction, những người dùng khác có thể quan sát trạng thái mới ở thời điểm nào? Các câu hỏi đó không thể trả lời bằng từ “NoSQL” hay chỉ dựa trên việc driver có phương thức `transaction()`.

Bài thuộc chương **Giao dịch và đồng thời** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`, nghiên cứu cách ứng dụng Java truy cập MongoDB (document), Redis (key–value), Cassandra (wide-column) và Neo4j (graph). Trọng tâm là **phạm vi nguyên tử và cô lập**, **khả năng đọc lại dữ liệu nhất quán** và **giới hạn của từng kiểu giao dịch**, kèm hệ quả cho thiết kế đọc/ghi, chỉ mục, tính nhất quán phân tán, mở rộng và xử lý lỗi.

## 1. Phân biệt nguyên tử, cô lập, bền vững và độ mới

Cụm từ *transaction* dễ gây nhầm lẫn vì mỗi hệ quản trị cung cấp một tập bảo đảm khác nhau. Trước khi gọi driver, hãy tách các yêu cầu:

| Thuộc tính | Câu hỏi nghiệp vụ | Ví dụ |
| --- | --- | --- |
| **Atomicity – tính nguyên tử** | Một nhóm thay đổi có được áp dụng toàn bộ hoặc không thay đổi gì không? | Chuyển trạng thái đơn hàng và trừ tồn kho phải đi cùng nhau |
| **Isolation – tính cô lập** | Các thao tác đồng thời có thể thấy những trạng thái trung gian nào? | Hai người cùng đặt món cuối cùng trong kho có cùng thành công không? |
| **Consistency – tính hợp lệ** | Các bất biến nghiệp vụ có còn đúng sau giao dịch? | `stock >= 0`, không có hai người sở hữu cùng email trong tenant |
| **Durability – tính bền vững** | Khi đã được xác nhận, ghi được bảo vệ đến đâu trước lỗi node/failover? | Đã trả “đã thanh toán” thì không được mất trạng thái vô cớ |
| **Read freshness – độ mới khi đọc** | Lần đọc có thấy cập nhật đã xảy ra ở nút/phiên khác chưa? | Trang tiến độ ngay sau ghi không hiển thị dữ liệu cũ |

**Lưu ý:** *Consistency* trong ACID nói về bất biến hợp lệ của dữ liệu, còn *consistency level* trong Cassandra hoặc *read concern* của MongoDB liên quan đến mức/phạm vi xác nhận và đọc phân tán. Chúng có liên quan nhưng không đồng nghĩa.

**Tính nguyên tử không tự suy ra cô lập mạnh.** Redis có thể thực thi một lệnh đơn theo cách nguyên tử mà không bảo đảm hai lệnh `GET` riêng biệt đọc cùng phiên bản. Cassandra có thể áp dụng điều kiện LWT cho một khóa mà không cung cấp một transaction tổng quát cho nhiều bảng/partition. Neo4j hỗ trợ transaction ACID nhưng mặc định không có nghĩa mọi chuỗi đọc được giữ ở mức *repeatable read*. MongoDB có multi-document transaction nhưng snapshot được đọc bên trong transaction cũng có những giới hạn đối với dữ liệu vừa bị bên ngoài thay đổi.

## 2. Điều gì có thể xảy ra khi hai luồng truy cập đồng thời?

Xét tài khoản điểm của học viên `u42` đang có `100` điểm. Hai request chạy cùng lúc: `T1` muốn trừ 80 điểm, `T2` muốn trừ 40 điểm.

### 2.1. Lost update – ghi đè thay đổi của nhau

```text
Thời điểm   T1                               T2
---------   -----------------------------    -----------------------------
t0          đọc balance = 100
t1                                           đọc balance = 100
t2          tính balance = 20
t3                                           tính balance = 60
t4          ghi balance = 20
t5                                           ghi balance = 60
Kết quả:    thay đổi của T1 bị ghi đè; không phản ánh hai thao tác đúng.
```

Một transaction riêng cho mỗi request **không tự bảo đảm** giải quyết được lost update nếu ứng dụng tách phép đọc/tính/ghi và mức cô lập không đủ hoặc không dùng điều kiện phù hợp. Có thể dùng phép ghi nguyên tử có điều kiện ở datastore, so khớp phiên bản, khóa hoặc transaction đáp ứng bất biến cần giữ.

### 2.2. Non-repeatable read – đọc lại không ra cùng kết quả

```text
T1: BEGIN
T1: SELECT progress -> IN_PROGRESS
T2: UPDATE progress -> COMPLETED; COMMIT
T1: SELECT progress -> COMPLETED
T1: COMMIT
```

Trong một mức cô lập cho phép nhìn thấy các commit mới giữa các statement, hai lần đọc cùng một đối tượng có thể trả hai giá trị khác nhau. Đây là **non-repeatable read**. Nếu ứng dụng cần tính toán nhiều bước trên **một ảnh chụp ổn định**, phải có mức/kiểu transaction phù hợp hoặc kiểm tra điều kiện lại ngay trước khi ghi.

### 2.3. Phantom và write skew

- **Phantom:** T1 truy vấn “bao nhiêu người đăng ký lớp” rồi T2 thêm người mới; khi T1 chạy lại truy vấn, tập hàng khác đi dù các hàng cũ chưa đổi. Không thể khắc phục bằng việc chỉ khóa một hàng đã đọc.
- **Write skew:** Hai giao dịch đọc cùng một tập điều kiện, rồi mỗi giao dịch cập nhật **một đối tượng khác nhau**. Từng bản ghi không bị ghi đè, nhưng bất biến trên toàn tập bị phá. Ví dụ phải luôn có ít nhất một bác sĩ trực, nhưng hai bác sĩ cùng kiểm tra “còn người khác trực” rồi cùng tự bỏ ca.

**Snapshot isolation không nhất thiết là serializable.** Snapshot có thể ngăn một số thay đổi quan sát giữa chừng, nhưng với bất biến phụ thuộc nhiều tài liệu/node/partition, vẫn cần cơ chế kiểm tra/xung đột phù hợp: khóa, ghi có điều kiện lên cùng đơn vị kiểm soát, ràng buộc duy nhất, hoặc transaction với mức cô lập thực sự đủ mạnh.

### 2.4. Bảng nhận biết các bất thường

| Bất thường | Dấu hiệu | Hướng phòng tránh thường gặp |
| --- | --- | --- |
| Dirty read | Đọc thay đổi chưa commit của luồng khác | Mức cô lập không cho đọc dữ liệu chưa commit |
| Non-repeatable read | Đọc cùng đối tượng hai lần trong một transaction nhưng giá trị đổi | Snapshot/repeatable read trong phạm vi được hỗ trợ |
| Phantom | Lặp lại điều kiện truy vấn và thấy thêm/bớt đối tượng | Serializable/predicate protection hoặc khóa/thiết kế dữ liệu thích hợp |
| Lost update | Một cập nhật ghi đè cập nhật khác | Atomic update, optimistic version check, locking |
| Write skew | Hai ghi khác đối tượng làm sai bất biến tổng thể | Cơ chế serialize đúng bất biến; không chỉ kiểm tra từng dòng |
| Stale read | Đọc từ replica/read model chưa bắt kịp commit | Chính sách nguồn đọc, quorum/causal bookmark hoặc độ mới được kiểm soát |

*Dirty read*, *non-repeatable read* và *phantom* mô tả sự cô lập giữa các transaction; *stale read* còn có thể xảy ra **ngoài transaction** do replica hoặc cache chậm đồng bộ. Đừng dùng cùng một biện pháp cho mọi vấn đề.

## 3. “Đọc lại” có ba nghĩa cần làm rõ

Khi nghe yêu cầu “đọc lại phải giống”, trước tiên hãy hỏi **giống trong phạm vi nào**:

1. **Repeatable read trong cùng transaction:** Hai lần đọc cùng dữ liệu trong một giao dịch có thấy cùng phiên bản không, kể cả khi giao dịch khác đã commit?
2. **Read-your-writes trong một chuỗi thao tác:** Sau khi Java đã ghi thành công, lần đọc tiếp theo của chính request/session có quan sát được thay đổi đó không, nhất là khi đọc qua replica?
3. **Đọc lại sau lỗi/retry:** Khi client nhận timeout và tra cứu lại, có thể biết giao dịch trước **đã commit** hay chưa, hay chỉ đang thấy một bản sao cũ?

Ví dụ sau nêu rõ hai mốc:

```mermaid
sequenceDiagram
    participant J as Java service
    participant DB as Primary / transaction writer
    participant R as Replica / read model
    J->>DB: Ghi state=COMPLETED, version=8
    DB-->>J: Xác nhận theo write policy
    Note over DB,R: Replica chưa áp dụng version 8
    J->>R: Đọc ngay sau ghi
    R-->>J: IN_PROGRESS, version=7
    J->>DB: Đọc trên đường có bảo đảm phù hợp
    DB-->>J: COMPLETED, version=8
```

Một transaction có snapshot nhất quán cho các lệnh bên trong nó **không** tự đảm bảo mọi replica ngoài transaction đã nhìn thấy commit. Ngược lại, đọc từ primary để tránh replica lag **không** tự tạo repeatable read nếu mỗi statement diễn ra ở một thời điểm khác.

### 3.1. Phạm vi là yếu tố quyết định

| Ranh giới | Có thể cần bảo đảm gì? | Điều không được tự suy ra |
| --- | --- | --- |
| Một lệnh ghi trên một đối tượng | Không có trạng thái ghi nửa chừng của đối tượng đó | Nhiều lệnh khác nhau cùng nguyên tử |
| Một transaction của một database | Atomicity/isolation theo tài liệu và cấu hình hệ đó | Hai database cùng commit hoặc rollback |
| Một session có mốc nhân quả | Read-your-writes/causal ordering trong điều kiện hỗ trợ | Replica không có độ trễ |
| Hai HTTP request đến hai service | Theo dõi operation ID/version/bookmark giữa các lần gọi | Request sau tự sử dụng session của request trước |
| Một workflow nhiều datastore | Tiến trình nghiệp vụ có khả năng bù trừ, idempotent, đối soát | Có sẵn ACID phân tán cho mọi kho dữ liệu |

## 4. So sánh các loại giao dịch trong bốn hệ quản trị

| Công nghệ / primitive | Phạm vi chính | Cô lập hoặc tính nguyên tử cần hiểu | Giới hạn nổi bật |
| --- | --- | --- | --- |
| **MongoDB** – một thao tác update một document | Một BSON document | Ghi một document là nguyên tử, kể cả nhiều trường con | Không tự áp dụng cho nhiều document |
| **MongoDB** – multi-document transaction | Nhiều document/collection trong deployment được hỗ trợ | Atomic commit; snapshot read và xử lý xung đột ghi theo cơ chế transaction | Chi phí lớn hơn, thời gian sống/size/tài nguyên, đọc snapshot có thể cũ, retry commit |
| **Redis** – một lệnh | Một thao tác server, theo key/cấu trúc dữ liệu | Lệnh được xử lý nguyên tử trên instance liên quan | Không giao dịch nhóm nhiều lệnh ở tầng Java nếu gọi riêng |
| **Redis** – `MULTI/EXEC`, `WATCH`, script | Nhóm lệnh trên server; có ràng buộc slot ở Redis Cluster | `EXEC` thực thi các lệnh đã xếp hàng liên tục; `WATCH` cho CAS; script nguyên tử trong phạm vi được hỗ trợ | Không rollback toàn bộ khi một lệnh chạy lỗi; replica vẫn có thể trễ |
| **Cassandra** – ghi CQL thông thường | Mutation theo khóa/partition, không phải transaction tổng quát | Ghi có mức consistency; merge theo quy tắc timestamp | `INSERT/UPDATE` thường là upsert; không bảo đảm serializable xuyên partition |
| **Cassandra** – LWT / điều kiện `IF` | Điều kiện trên dữ liệu/partition được phép | CAS có đồng thuận trong phạm vi áp dụng, phản hồi `[applied]` | Tốn thêm vòng điều phối; không tạo ACID tùy ý cho nhiều bảng/partition |
| **Cassandra** – `BATCH` | Nhóm mutation CQL được hỗ trợ | Có cơ chế atomic batch riêng; cần xét logged/unlogged, cùng hay khác partition | Không phải transaction cô lập nhiều partition hay giải pháp tối ưu tốc độ hàng loạt mặc định |
| **Neo4j** – transaction | Các thay đổi graph trong một database transaction | ACID; mặc định read committed; constraint và khóa cho các xung đột cần thiết | Không tự nâng lên serializable; read-your-writes giữa session/nút có thể cần bookmark |

Bảng nhằm chỉ ra **ngữ nghĩa khác nhau**, không hàm ý mọi giải pháp có độ bền, tốc độ, khả năng chịu lỗi hoặc phạm vi đồng thuận ngang nhau. Một kiến trúc tích hợp tốt phải ghi rõ **bảo đảm của thao tác**, không dán nhãn “transactional” lên repository chung mà không mô tả phạm vi.

## 5. MongoDB: một document nguyên tử khác transaction nhiều document

### 5.1. Cập nhật có điều kiện trên một document

Giả sử một document quản lý hàng tồn:

```javascript
{
  _id: "product-p10",
  stock: 5,
  version: 9
}
```

Nếu khách muốn mua 2 sản phẩm, có thể kiểm tra số dư ngay trong điều kiện ghi:

```javascript
db.inventory.updateOne(
  { _id: "product-p10", stock: { $gte: 2 }, version: 9 },
  { $inc: { stock: -2, version: 1 } }
);
```

Bộ lọc và cập nhật cùng document là nguyên tử. Khi hai client cùng thử với `version: 9`, một client có thể cập nhật được, client khác nhận `matchedCount = 0`; client còn lại cần đọc lại để xác định stock không đủ hay version đã đổi. Đây là kiểm soát đồng thời theo điều kiện, không cần mở multi-document transaction nếu toàn bộ bất biến cần giữ nằm trong **một document**.

### 5.2. Khi cần transaction nhiều document

Giả sử đơn hàng cần chuyển `PENDING -> CONFIRMED` **và** trừ tồn kho trong collection riêng. Nếu hai cập nhật phải cùng commit hoặc cùng rollback, thao tác một document riêng lẻ không đủ.

```mermaid
flowchart TD
    A[Start MongoDB transaction] --> B[Đổi PENDING thành CONFIRMED theo điều kiện]
    B --> C[Trừ stock nếu stock đủ]
    C --> D{Hai thao tác đều khớp?}
    D -->|Có| E[Commit transaction]
    D -->|Không| F[Abort / rollback]
    E --> G[Ứng dụng trả kết quả đã xác nhận]
    F --> H[Trả xung đột/hết hàng theo hợp đồng]
```

Ví dụ **MongoDB Java Sync Driver**. Đoạn mã giả định `mongoClient` đã cấu hình replica set/sharded cluster có hỗ trợ transaction, `orders` và `inventory` đến từ chính client/database tương thích, ID dùng chuỗi, và chỉ một xử lý thao tác trong session:

```java
import com.mongodb.TransactionOptions;
import com.mongodb.ReadConcern;
import com.mongodb.ReadPreference;
import com.mongodb.WriteConcern;
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import org.bson.Document;

MongoCollection<Document> orders = database.getCollection("orders");
MongoCollection<Document> inventory = database.getCollection("inventory");

TransactionOptions txOptions = TransactionOptions.builder()
    .readConcern(ReadConcern.SNAPSHOT)
    .writeConcern(WriteConcern.MAJORITY)
    .readPreference(ReadPreference.primary())
    .build();

try (ClientSession session = mongoClient.startSession()) {
    String result = session.withTransaction(() -> {
        long orderMatched = orders.updateOne(
            session,
            Filters.and(
                Filters.eq("_id", "o1001"),
                Filters.eq("status", "PENDING")
            ),
            Updates.set("status", "CONFIRMED")
        ).getMatchedCount();

        if (orderMatched != 1) {
            throw new IllegalStateException("Order is not PENDING");
        }

        long stockMatched = inventory.updateOne(
            session,
            Filters.and(
                Filters.eq("_id", "product-p10"),
                Filters.gte("stock", 2)
            ),
            Updates.inc("stock", -2)
        ).getMatchedCount();

        if (stockMatched != 1) {
            throw new IllegalStateException("Insufficient stock");
        }
        return "CONFIRMED";
    }, txOptions);
}
```

Trong ví dụ, exception từ callback dẫn đến abort nếu giao dịch chưa commit; ứng dụng thực tế cần **phân loại lỗi nghiệp vụ khác với lỗi hệ thống**. Driver có thể thử lại callback hoặc bước commit với các loại lỗi transaction tạm thời theo API và cấu hình của driver. **Không đặt gửi email, gọi thanh toán hoặc publish message bên ngoài MongoDB trong callback**: callback có thể chạy lại.

**Điểm cần hiểu về cô lập:** thao tác đọc trong một transaction có thể dựa trên một snapshot ổn định, nhưng điều đó không tự bảo đảm hành vi *serializable* cho mọi bất biến đọc nhiều tài liệu. Với dữ liệu đang bị sửa đồng thời, có thể phát sinh write conflict hoặc giao dịch phải retry; ứng dụng vẫn phải biểu đạt bất biến bằng điều kiện ghi/constraint đúng phạm vi. Đồng thời, một transaction có thể nhìn một snapshot **đã cũ** so với thay đổi ở ngoài transaction, nhất là khi transaction kéo dài.

### 5.3. Không dùng transaction như khóa toàn bộ cơ sở dữ liệu

Các rủi ro cần đo:

- **Thời gian giao dịch:** transaction kéo dài có thể tăng xung đột, lưu giữ phiên bản dữ liệu, sử dụng tài nguyên và rủi ro timeout.
- **Số document/shard:** ghi trên nhiều document/shard có chi phí phối hợp cao hơn một ghi nguyên tử.
- **Index và predicate:** điều kiện ghi cần hỗ trợ index/khóa phù hợp, nếu không tìm kiếm và ghi có thể tốn kém.
- **Write/read concern:** commit được xác nhận theo chính sách nào? Read trong transaction có snapshot đủ đúng nhu cầu không?
- **Unknown commit result:** lỗi mạng ở thời điểm commit không chứng minh transaction đã rollback; cần kiểm tra trạng thái theo `operationId` nếu nghiệp vụ quan trọng.

Nên ưu tiên đưa các trường **thực sự cập nhật cùng nhau** vào một document khi mô hình hợp lý; chỉ dùng transaction nhiều document nếu có bất biến liên đối tượng cần bảo đảm mà không thể xử lý bằng một thay đổi nguyên tử.

## 6. Redis: `MULTI/EXEC`, `WATCH` và ranh giới cô lập theo lệnh

Redis xử lý từng lệnh server theo kiểu nguyên tử trong phạm vi instance liên quan. Lệnh `HSET` đổi nhiều field có thể được xem như một thao tác; nhưng hai lời gọi `GET` và `SET` từ Java không được gộp thành một transaction chỉ vì chúng dùng cùng kết nối.

### 6.1. `MULTI/EXEC` nhóm lệnh, không có rollback kiểu SQL

```redis
MULTI
HSET order:o1001 state CONFIRMED
INCR metric:confirmedOrders
EXEC
```

Các lệnh được xếp hàng rồi thực thi theo thứ tự tại `EXEC` mà không bị lệnh của client khác chen vào **giữa các lệnh đã thực thi trong nhóm** trên instance tương ứng. Nhưng Redis transaction **không cung cấp cơ chế rollback toàn bộ** nếu một lệnh đang thực thi gặp lỗi kiểu dữ liệu: lệnh khác trong nhóm có thể đã chạy. Lỗi queue/syntax có thể khiến `EXEC` bị từ chối theo ngữ nghĩa khác; không được gộp mọi lỗi làm một kết quả.

Vì thế, nếu nghiệp vụ muốn “hai cập nhật hoặc không cập nhật gì”, phải xét các tiền điều kiện để tránh runtime error, hoặc dùng cấu trúc/script được thiết kế để kiểm tra đầy đủ trước khi thay đổi. Một Redis transaction không tự thay thế giao dịch ACID của MongoDB hoặc Neo4j.

### 6.2. `WATCH` tạo optimistic concurrency cho key

```redis
WATCH user:u42:points
GET user:u42:points
# Java kiểm tra giá trị và tính điểm mới
MULTI
SET user:u42:points 60
EXEC
```

Nếu key đang được `WATCH` bị client khác chỉnh sửa trong khoảng giữa `WATCH` và `EXEC`, `EXEC` có thể không áp dụng nhóm lệnh. Java phải phân biệt **transaction bị hủy do xung đột** với **timeout khi chưa biết kết quả**.

Một bản minh họa với **Lettuce sync API** và `StatefulRedisConnection<String,String>`, nên dùng kết nối không bị thread khác dùng chung cho transaction:

```java
import io.lettuce.core.TransactionResult;
import io.lettuce.core.api.sync.RedisCommands;

RedisCommands<String, String> commands = connection.sync();
String key = "user:u42:points";

commands.watch(key);
try {
    String current = commands.get(key);
    int oldPoints = current == null ? 0 : Integer.parseInt(current);

    if (oldPoints < 40) {
        commands.unwatch();
        throw new IllegalStateException("Not enough points");
    }

    commands.multi();
    commands.set(key, Integer.toString(oldPoints - 40));
    TransactionResult tx = commands.exec();
    if (tx.wasDiscarded()) {
        // Một thay đổi cạnh tranh khiến WATCH không còn hợp lệ.
        // Đọc trạng thái mới và retry có giới hạn nếu nghiệp vụ cho phép.
    }
} finally {
    // Nếu code thực tế rời transaction trước EXEC vì exception,
    // cần DISCARD khi đã MULTI và UNWATCH theo trạng thái kết nối.
}
```

**Giới hạn code:** ví dụ minh họa trình tự, không phải wrapper transaction hoàn thiện. Cần quản lý rõ trạng thái khi exception xảy ra **sau `MULTI` nhưng trước `EXEC`**, vì kết nối có thể đang giữ queue; dùng `DISCARD` hoặc hủy kết nối theo chính sách an toàn. Không chia sẻ kết nối đang ở `WATCH/MULTI` với request đồng thời khác. Phép kiểm tra/ghi trên Redis key chỉ giải quyết phạm vi key đó, không bảo đảm một cập nhật MongoDB đã hoàn thành.

### 6.3. Lua script hoặc function giúp kiểm tra và cập nhật trong một lần thực thi

```lua
-- KEYS[1] là khóa hash progress:u42:l17
-- ARGV[1] là version kỳ vọng; ARGV[2] là trạng thái mới
local current = redis.call('HGET', KEYS[1], 'version')
if current ~= ARGV[1] then
    return 0
end

redis.call('HSET', KEYS[1],
           'version', tostring(tonumber(ARGV[1]) + 1),
           'state', ARGV[2])
return 1
```

Script được thực thi nguyên tử đối với các lệnh khác trên Redis instance thích hợp, nhưng **không có rollback mặc định cho những thay đổi đã chạy nếu script gặp lỗi giữa chừng**. Trong Redis Cluster, các key của một script/transaction nhiều key phải thỏa quy tắc slot phù hợp. Lua xử lý một tập key Redis không kéo theo transaction trên Cassandra hoặc Neo4j.

Redis replication thường bất đồng bộ; dù lệnh/transaction trên primary thực thi nguyên tử, một client đọc replica có thể thấy trạng thái cũ. **Isolation của lệnh** và **freshness của bản đọc** vẫn là hai câu hỏi riêng.

## 7. Cassandra: điều kiện LWT khác `BATCH` và consistency level

Cassandra ưu tiên khả năng phân phối dữ liệu trên nhiều replica; các lệnh `INSERT` và `UPDATE` thông thường có **upsert semantics**. Câu lệnh `UPDATE` trên một partition không tự đóng vai trò transaction đọc-sửa-ghi serializable đối với các truy vấn đồng thời.

### 7.1. LWT: chỉ ghi khi điều kiện hiện tại thỏa

Ví dụ một user đăng ký lớp học và khóa nghiệp vụ là `(tenantId, classId, userId)`:

```sql
CREATE TABLE enrollment_by_class_user (
    tenant_id text,
    class_id text,
    user_id text,
    registered_at timestamp,
    PRIMARY KEY ((tenant_id, class_id, user_id))
);

INSERT INTO enrollment_by_class_user
  (tenant_id, class_id, user_id, registered_at)
VALUES ('t1', 'class17', 'u42', toTimestamp(now()))
IF NOT EXISTS;
```

Nếu điều kiện chưa có bản ghi được đáp ứng, Cassandra dùng LWT để thực hiện ghi theo điều kiện; nếu đã có, phản hồi đánh dấu `[applied] = false`. Một lần retry có thể nhận `[applied] = false` dù **lần thử trước của chính operation** đã thành công nhưng phản hồi bị mất. Để trả kết quả đúng, phải có khóa nghiệp vụ/`operationId` ổn định và bước kiểm tra lại với mức nhất quán thích hợp.

**Lưu ý schema:** trong ví dụ khóa chính chỉ có các thành phần partition key, nên mỗi cặp tenant/class/user xác định một partition riêng. Đây chỉ là mẫu cho **đăng ký duy nhất**; nếu API thường đọc danh sách học viên của một lớp, cần một bảng khác với partition key theo lớp và clustering key theo người học để đáp ứng truy vấn đó.

### 7.2. Java Driver 4.x và `[applied]`

```java
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

PreparedStatement claim = cqlSession.prepare("""
    INSERT INTO enrollment_by_class_user
      (tenant_id, class_id, user_id, registered_at)
    VALUES (?, ?, ?, ?) IF NOT EXISTS
    """);

ResultSet result = cqlSession.execute(claim.bind(
    "t1", "class17", "u42", java.time.Instant.now()));
Row first = result.one();
boolean created = first != null && first.getBoolean("[applied]");
```

`cqlSession` là session driver tái sử dụng; `Instant` phù hợp với cột timestamp theo codec trong driver 4.x. `created = false` chỉ có ý nghĩa khi đã nhận **kết quả hợp lệ**. Một exception `WriteTimeout` hoặc mất kết nối không được đổi thành `false` một cách tùy tiện: kết quả áp dụng có thể chưa xác định. LWT có thêm chi phí điều phối và cần xem xét `serial consistency` cùng mức consistency cho kết quả; không dùng bừa bãi cho mọi ghi.

### 7.3. `BATCH` không phải transaction tổng quát nhiều partition

Ví dụ cập nhật hai bảng truy vấn:

```sql
BEGIN LOGGED BATCH
  INSERT INTO enrollment_by_class_user
    (tenant_id, class_id, user_id, registered_at)
  VALUES ('t1', 'class17', 'u42', toTimestamp(now()));

  INSERT INTO enrollment_by_user
    (tenant_id, user_id, class_id)
  VALUES ('t1', 'u42', 'class17');
APPLY BATCH;
```

Đây là ví dụ giả định bảng `enrollment_by_user` được định nghĩa tương ứng. Logged batch có cơ chế hỗ trợ **atomicity của các mutation trong batch** khi hệ hoàn tất thực thi, nhưng **không cung cấp isolation tổng quát giữa nhiều partition**: người đọc có thể tạm quan sát một phần các mutation trong khi batch được áp dụng. Batch không đem lại rollback theo logic nghiệp vụ như một transaction SQL cho nhóm bảng tùy ý, và không được dùng như mẹo “gộp nhiều partition cho nhanh”. Các mutation cùng partition có đặc tính isolation khác và cần hiểu chính xác theo phiên bản/topology áp dụng.

Khi cần điều kiện tạo duy nhất và đồng thời cập nhật nhiều bảng denormalized, hãy phân biệt: **LWT bảo đảm điều kiện ở khóa nào**, bảng phụ được cập nhật bằng cơ chế nào, và ứng dụng sẽ sửa lệch khi một bước lỗi như thế nào.

### 7.4. `QUORUM`/`LOCAL_QUORUM` không thay thế transaction cô lập

Giả sử RF = 3 trong một datacenter, một ghi `LOCAL_QUORUM` cần phản hồi từ 2/3 replica và đọc `LOCAL_QUORUM` cũng đọc đủ số replica theo chính sách. Tập replica đáp ứng có giao nhau theo điều kiện tương ứng, cải thiện khả năng thấy cập nhật đã xác nhận. Nhưng điều đó **không làm các chuỗi đọc-sửa-ghi của hai client trở thành serializable**, nhất là khi có ghi đồng thời, timestamp resolution và nhiều partition. Nếu muốn *compare-and-set*, dùng LWT phù hợp, không suy ra từ CL.

Cassandra có các thao tác repair, tombstone và quy tắc đồng bộ; một bản đọc có CL hợp lý vẫn có thể chịu lỗi/timeout khi thiếu replica. Giao dịch đúng nghiệp vụ phải tính cả **khả năng phục vụ** khi dữ liệu phân tán.

## 8. Neo4j: transaction ACID vẫn có mức cô lập và giới hạn

Neo4j hỗ trợ transaction bao phủ các cập nhật node, relationship và property trong một database, có commit/rollback theo phạm vi giao dịch đó. Điều này hữu ích khi cần tạo node và quan hệ nhất quán. Tuy nhiên, **mức cô lập mặc định là read committed**, không tự bảo đảm repeatable read hoặc serializable cho mọi luồng.

### 8.1. Đọc lại cùng node trong một transaction

Xét tình huống:

```text
Transaction T1:
  MATCH (u:User {id: 'u42'}) RETURN u.displayName  -> "Lan"

Transaction T2:
  MATCH (u:User {id: 'u42'}) SET u.displayName = "Linh"
  COMMIT

Transaction T1:
  MATCH (u:User {id: 'u42'}) RETURN u.displayName  -> có thể thấy "Linh"
```

Đây là ví dụ về **non-repeatable read** ở một mức cô lập cho phép các commit mới giữa những lần đọc. Nếu use case thật sự cần snapshot ổn định hoặc bảo vệ bất biến qua nhiều statement, không thể chỉ đặt toàn bộ các lệnh trong `executeRead` rồi mặc định kết quả giữa hai lần giống nhau. Cần xem xét lại cách thiết kế truy vấn hoặc cơ chế khóa/bảo vệ tương ứng.

### 8.2. Khóa, uniqueness và read-modify-write

Ví dụ chuyển quyền sở hữu một đối tượng graph:

```cypher
CREATE CONSTRAINT user_id_unique IF NOT EXISTS
FOR (u:User) REQUIRE u.id IS UNIQUE;

MATCH (u:User {id: $userId})
SET u.lastSeenAt = datetime()
RETURN u.id, u.lastSeenAt;
```

Constraint trên `User.id` giúp bảo đảm uniqueness và tìm node nhanh; **không phải** một cơ chế serializable cho mọi bất biến gồm nhiều node/relationship. Nếu hai luồng đều đọc điều kiện “còn người quản trị khác” rồi mỗi luồng xóa một relationship riêng, hệ thống có thể gặp kiểu write skew nếu không có cách bảo vệ điều kiện toàn cục.

Với phép tăng số đếm, nên dùng dạng biểu thức cập nhật thuộc tính **ở trong cùng lệnh Cypher** thay vì đọc số trong Java rồi gửi lại giá trị tính từ snapshot cũ, đồng thời kiểm chứng semantics khóa ở phiên bản Neo4j sử dụng:

```cypher
MATCH (u:User {id: $userId})
SET u.loginCount = coalesce(u.loginCount, 0) + 1
RETURN u.loginCount AS newCount;
```

Lệnh trên thể hiện ý định tăng số đếm trên một node; nếu cần bảo đảm **mỗi operation chỉ tăng một lần**, vẫn phải có `operationId`/idempotency vì callback hoặc HTTP request có thể chạy lại sau lỗi mạng. Việc tăng tại server tránh một dạng lost update do giá trị được tính trước trong Java, nhưng không biến toàn bộ workflow thành serializable.

### 8.3. Managed transaction và điểm retry

Ví dụ **Neo4j Java Driver**:

```java
import org.neo4j.driver.Session;
import java.util.Map;

try (Session session = neo4jDriver.session()) {
    long updated = session.executeWrite(tx -> {
        var record = tx.run("""
            MATCH (u:User {id: $userId})
            SET u.loginCount = coalesce(u.loginCount, 0) + 1
            RETURN u.loginCount AS count
            """, Map.of("userId", "u42")).single();

        return record.get("count").asLong();
    });
}
```

`executeWrite` dùng managed transaction, có thể **retry callback** khi driver nhận lỗi tạm thời phù hợp. Vì vậy:

- Không gửi email, gọi HTTP đến dịch vụ khác hoặc ghi cache bên ngoài trong callback.
- Dùng tham số hóa Cypher, không ghép chuỗi từ đầu vào người dùng.
- Tạo `Driver` lâu dài, `Session` theo tác vụ và đóng đúng vòng đời.
- Khi cần quan sát ghi ở một session hoặc instance khác trong cluster, dùng **bookmark/causal chaining** theo API driver; bookmark giúp thứ tự nhân quả, **không biến read committed thành repeatable read trong một transaction**.

Với logic quan trọng phụ thuộc nhiều node, cần kiểm tra điều kiện tranh chấp, transaction isolation và khóa/constraint phù hợp bằng integration test; một giao dịch có thể commit thành công nhưng vẫn vi phạm bất biến nghiệp vụ nếu bất biến không được biểu đạt đủ mạnh.

## 9. Giới hạn cô lập khi dữ liệu nằm trên nhiều datastore

Một ứng dụng có thể lưu đơn hàng trong MongoDB, session/cache trong Redis, feed hoạt động trong Cassandra và mối quan hệ học viên trong Neo4j. **Không có giao dịch ACID chung mặc định** chỉ vì cả bốn driver đều có API transaction hoặc ghi có điều kiện.

Ví dụ user hoàn thành bài học:

1. MongoDB cập nhật `progress(u42,l17) = COMPLETED`.
2. Redis tăng `completedCount`.
3. Cassandra ghi lịch sử.
4. Neo4j tạo relationship `(:User)-[:COMPLETED]->(:Lesson)`.

Nếu Java chết sau bước 1 và trước bước 2, dữ liệu sẽ lệch. Nếu retry toàn bộ workflow, Redis có thể tăng đếm hai lần trong khi MongoDB đã hoàn thành bài từ lần trước.

```mermaid
sequenceDiagram
    participant API as Java API
    participant M as MongoDB nguồn chuẩn
    participant O as Outbox/worker
    participant R as Redis cache
    participant C as Cassandra feed
    participant N as Neo4j graph
    API->>M: Conditional progress update + durable event
    M-->>API: Đã xác nhận theo write policy
    O->>M: Lấy event chưa xử lý
    O->>R: Apply if event version is newer
    O->>C: Insert event theo eventId cố định
    O->>N: MERGE relationship theo định danh
    O->>M: Mark/checkpoint đã phân phối
```

Mẫu **transactional outbox** giúp ghi trạng thái chuẩn và sự kiện cần phát **trong cùng ranh giới commit có thể bảo đảm** (ví dụ trong MongoDB multi-document transaction nếu dùng collection outbox; hoặc một mô hình lưu dấu cùng document). Worker sau đó chuyển sự kiện đến các kho khác với **at-least-once delivery**, xử lý trùng bằng ID/version. Nếu không thể ghi đồng thời nội dung và outbox một cách nguyên tử, vẫn có khoảng trống mất sự kiện cần thiết kế bổ sung.

**Saga/compensation** phù hợp khi workflow gồm nhiều bước không có transaction chung và có khả năng bù trừ; bù trừ không phải rollback ACID tức thời. Ví dụ “hoàn tiền” là một nghiệp vụ mới có log/audit, không xóa được mọi hệ quả bên ngoài của việc thanh toán trước đó. Các API phải định nghĩa **trạng thái trung gian**, điều kiện retry và bước đối soát.

### 9.1. Đọc lại sau khi một phần hệ thống chưa đồng bộ

Giả sử MongoDB có `progress.version = 8` nhưng Redis cache vẫn là `7`. Kết quả đọc tùy luồng:

- Trang xác nhận vừa hoàn thành cần **đọc nguồn chuẩn hoặc đường bảo đảm read-your-writes**; không suy rằng Redis có thể cung cấp dữ liệu mới chỉ vì nó đang hoạt động.
- Dashboard có thể dùng Redis nếu hợp đồng cho phép trễ, nhưng nên mang `version` hoặc `updatedAt` để nhận biết độ mới và tránh sự kiện cũ ghi đè cache mới.
- Một API phân quyền không nên quyết định từ projection trễ nếu cần hiệu lực cấp/thu hồi ngay.
- Nếu transaction MongoDB đã commit nhưng worker chưa phát sự kiện, phải có đường **replay** từ checkpoint và theo dõi độ trễ, không bắt người dùng nhấn lại thao tác nghiệp vụ.

Khả năng đọc lại nhất quán **trong một transaction** và khả năng đọc lại **sau khi dữ liệu lan qua nhiều hệ** là hai tầng thiết kế khác nhau.

## 10. Java API nên biểu đạt yêu cầu cô lập như thế nào?

Một repository dùng chung kiểu `save(entity)` hoặc `findById(id)` không nói đủ:

- Khi hai client tranh chấp, một bên có nhận conflict hay không?
- Kết quả đọc phải là snapshot nào?
- Một thao tác ghi dùng optimistic concurrency hay transaction nhiều đối tượng?
- Khi mất phản hồi commit, API trả kết quả gì và đối soát thế nào?

Ví dụ phân tách hợp đồng:

```java
enum ConfirmStatus {
    CONFIRMED, ALREADY_CONFIRMED, CONFLICT
}

record ProgressSnapshot(String userId, String lessonId,
                        String state, long version) {}

interface ProgressCommandPort {
    // Một operationId gắn với ý định nghiệp vụ, ổn định khi retry.
    ConfirmStatus confirmIfVersion(
        String userId, String lessonId,
        long expectedVersion, String operationId);
}

interface ProgressQueryPort {
    // Đọc sau ghi phải đáp ứng freshness đã cam kết.
    ProgressSnapshot readAuthoritative(
        String userId, String lessonId);

    // Đọc cho dashboard, chấp nhận trễ theo hợp đồng.
    ProgressSnapshot readForDashboard(
        String userId, String lessonId);
}
```

**Đây là cổng minh họa**, không phải API sẵn có của mọi driver. Adapter MongoDB có thể dùng conditional update trên document; Cassandra có thể dùng LWT theo partition; Neo4j có thể dùng transaction với điều kiện và khóa phù hợp; Redis có thể là cache/read model chứ không làm nguồn chuẩn. Nếu adapter không thể đáp ứng semantics được cam kết, **không** triển khai giả bằng cách `findById` rồi `save` hai lệnh độc lập.

Phân loại kết quả kỹ thuật và nghiệp vụ:

| Kết quả | Ý nghĩa | Xử lý thường gặp |
| --- | --- | --- |
| `APPLIED` / `COMMITTED` | Đã nhận xác nhận thành công theo chính sách đã chọn | Trả kết quả, cập nhật mốc đọc phù hợp |
| `CONFLICT` / `NOT_APPLIED` | Server đã xử lý điều kiện nhưng từ chối áp dụng | Đọc lại, báo `409 Conflict` hoặc yêu cầu thử lại hợp lệ |
| `NOT_FOUND` | Đã đọc/định vị hợp lệ mà đối tượng không tồn tại | Trả `404` theo API, không trộn với timeout |
| `UNAVAILABLE` | Không đủ điều kiện phục vụ trong deadline | Trả lỗi có thể phục hồi, không hạ mức nhất quán vô điều kiện |
| `UNKNOWN_OUTCOME` | Mất phản hồi ở điểm có thể đã commit | Đối soát theo operation ID, không làm lại side effect mù |

Một trường hợp `CONFLICT` là kết quả đã biết khi có response hợp lệ; `UNKNOWN_OUTCOME` là **thiếu thông tin**. Đọc lại một replica có thể stale không đủ để kết luận transaction trước đó rollback.

## 11. Retry và giao dịch có thể làm hỏng tính idempotent nếu không cẩn thận

Một số hành động trông an toàn khi retry nhưng không hẳn vậy:

| Hành động | Lặp lại có thể gây gì? | Cách kiểm soát |
| --- | --- | --- |
| MongoDB `$set: {state: "COMPLETED"}` | Trạng thái có thể giữ nguyên, nhưng event/version/timestamp đi kèm có thể thay đổi | Điều kiện version/state, ghi `operationId` theo cùng ranh giới |
| MongoDB transaction callback | Callback có thể được driver gọi lại trước khi commit | Không tạo side effect ngoài DB trong callback, xử lý commit không rõ kết quả |
| Redis `INCR` | Tăng hai lần | Idempotency store hoặc áp dụng event version có điều kiện |
| Redis `MULTI/EXEC` mất phản hồi | Có thể đã thực thi nhóm lệnh trước khi mất mạng | Tra cứu trạng thái/operation ID, không mặc định rollback |
| Cassandra `IF NOT EXISTS` | Retry có thể trả `[applied]=false` sau lần đầu tạo thành công | So sánh khóa/owner/operation ID sau khi đọc đủ mới |
| Neo4j `executeWrite` | Managed transaction retry có thể gọi callback lại | Chỉ có thao tác driver an toàn trong callback |
| Worker cập nhật nhiều datastore | Một số projection đã cập nhật, số khác chưa | Outbox, checkpoint, consumer idempotent và đối soát |

**Idempotency** có hai tầng: (1) trạng thái cuối của datastore không bị thay đổi thêm khi lặp cùng operation; (2) toàn bộ kết quả nghiệp vụ (phản hồi, điểm số, thông báo, tiền) cũng không bị lặp ngoài ý muốn. Một conditional update có thể giải quyết tầng (1) mà chưa tự động giải quyết tầng (2).

Trong API quan trọng, dùng `operationId` do client/server tạo ổn định cho một ý định, có **uniqueness** và ràng buộc payload thích hợp. Một request lặp cùng ID nhưng payload khác phải được từ chối. Nếu key có TTL, cần đảm bảo cửa sổ khử trùng đủ dài và hiểu điều gì xảy ra khi key hết hạn.

## 12. Hiệu năng, index, partition và giao dịch dài

Isolation mạnh hơn thường có **chi phí** vì phải đồng bộ, kiểm tra xung đột hoặc lưu giữ phiên bản dữ liệu. Tối ưu hóa cần bám theo bất biến nghiệp vụ, không chọn transaction toàn cục chỉ vì “an toàn hơn”.

| Thiết kế | Lợi ích | Chi phí hoặc nguy cơ |
| --- | --- | --- |
| Gộp bất biến vào một MongoDB document | Một update nguyên tử, không cần multi-document transaction | Document lớn, hot document, phải thiết kế dữ liệu cùng vòng đời |
| Multi-document transaction ngắn | Cùng commit hoặc abort nhiều document | Write conflict, tài nguyên snapshot, retry, chi phí cross-shard |
| Redis atomic command / script | Kiểm tra và ghi nhanh ở phạm vi key/slot phù hợp | Hot key, script dài chặn các lệnh khác, không rollback ngoài phạm vi |
| Redis `WATCH/MULTI/EXEC` | Optimistic concurrency qua nhiều thao tác | Nhiều xung đột phải retry, quản lý connection state |
| Cassandra LWT | Bảo đảm điều kiện ghi theo phạm vi được hỗ trợ | Thêm round-trip/đồng thuận, hot partition, giảm throughput khi tranh chấp |
| Cassandra denormalized tables/batch | Hỗ trợ nhiều mẫu truy cập | Nhiều nơi cập nhật, không có isolation xuyên partition mặc định |
| Neo4j ACID transaction | Cập nhật graph nhiều node/relationship nhất quán theo transaction | Lock contention, deadlock/retry, fan-out và chi phí truy vấn |
| Eventual read model / saga | Không giữ transaction dài xuyên datastore | Dữ liệu trễ, trạng thái trung gian, cần checkpoint/reconcile |

Một transaction MongoDB hoặc Neo4j chứa hàng chục nghìn thao tác mạng/CPU ngoài database sẽ dễ gặp timeout và xung đột. Tránh đưa lời gọi HTTP bên ngoài vào transaction; chuẩn bị dữ liệu trước, giữ thời gian commit ngắn, dùng outbox cho side effect ngoài hệ.

Chỉ mục giúp tìm các đối tượng cần khóa/ghi nhanh hơn, nhưng **index không tự mang lại isolation**. Với Cassandra phải thiết kế partition key cho điều kiện LWT; với Neo4j dùng unique constraint cho ID và giới hạn traversal; với Redis tránh một key chứa toàn bộ hoạt động của hàng triệu user; với MongoDB cân nhắc shard key để giảm phạm vi phối hợp.

## 13. Kịch bản kiểm thử đồng thời và khả năng đọc lại

Unit test mock repository hiếm khi tái hiện được race condition. Cần integration test với cơ sở dữ liệu thật và khả năng điều khiển thứ tự hai client, cùng test mất kết nối tại lúc commit.

| Trường hợp | Cách kiểm chứng |
| --- | --- |
| Hai client cùng giảm tồn kho còn 1 sản phẩm | Tổng số đơn thành công không vượt stock; không có số âm |
| Hai luồng cùng tạo đăng ký với một khóa | Chỉ một thao tác create-if-absent thành công; retry đúng owner không bị hiểu sai |
| MongoDB read snapshot trong transaction | Các lần đọc thuộc transaction có semantics mong muốn; đọc ngoài transaction không được suy là cùng snapshot |
| MongoDB commit bị mất phản hồi | Không trừ tồn kho hai lần; tra được trạng thái theo operation ID |
| Redis `WATCH` nhận ghi cạnh tranh | `EXEC` bị hủy theo điều kiện; adapter phân biệt với mất kết nối |
| Redis `EXEC` có runtime error ở một command | Các lệnh khác đã chạy được kiểm tra; không giả định rollback |
| Cassandra LWT hai client cùng `IF NOT EXISTS` | Phản hồi `[applied]` theo đúng điều kiện; trường hợp timeout cần đối soát |
| Cassandra logged batch qua nhiều partition | Không giả định mọi reader luôn thấy cả nhóm cùng lúc |
| Neo4j hai transaction thay cùng node/relationship | Kết quả giữ uniqueness/bất biến; xung đột/deadlock được xử lý |
| Neo4j hai lần đọc trong read committed | Không tự yêu cầu repeatable read nếu không thiết kế bảo vệ |
| Worker chết sau ghi một read model nhưng trước ACK | Replay không nhân đôi số đếm, các hệ cuối cùng hội tụ theo version |

Nên quan sát **tỷ lệ conflict, transaction retry, thời gian giữ lock, timeout, commit không rõ kết quả, p95/p99, replica lag và consumer backlog**. Các log có thể giữ `operationId`/request correlation nhưng không ghi thông tin nhạy cảm, password hoặc payload chứa dữ liệu cá nhân.

### 13.1. Đừng biến test xanh thành kết luận “mọi race đã được loại bỏ”

Chạy hai thread vài lần có thể không gặp race condition vì lịch thực thi thuận lợi. Hãy dùng điểm đồng bộ (barrier/latch) để ép các thao tác xen kẽ, thay đổi độ trễ mạng, retry và số lượng client; kiểm chứng bất biến cuối cùng qua một **đường đọc có độ mới phù hợp**. Kiểm tra cả trường hợp dữ liệu không tồn tại, version đổi trước khi commit, và primary failover đúng lúc client chờ phản hồi.

## 14. Bài tập vận dụng: đăng ký lớp học với một ghế cuối

Hệ thống học tập Java có lớp `class17` còn **1 chỗ**. Người dùng `u42` và `u43` đăng ký đồng thời. Khi một lượt đăng ký thành công, hệ thống cần:

1. Ghi danh sách đăng ký với khóa duy nhất `(classId, userId)`.
2. Giảm `remainingSeats`, không bao giờ dưới 0.
3. Phát một sự kiện `EnrollmentConfirmed` để cập nhật Redis cache, Cassandra activity feed và Neo4j quan hệ học viên–lớp.
4. Khi API nhận timeout sau lệnh ghi, client có thể gửi lại cùng `operationId`.
5. Trang kết quả ngay sau đăng ký phải thấy đúng trạng thái đã được xác nhận; dashboard thống kê có thể trễ.

**Yêu cầu thiết kế:**

- Trên MongoDB, hãy chọn giữa **gộp dữ liệu trong một document có điều kiện** và **multi-document transaction**. Mỗi phương án bảo đảm bất biến `remainingSeats >= 0` bằng cách nào? Nếu nhiều người đăng ký cùng lúc, đường nào dễ trở thành hot document?
- Nếu dùng Cassandra làm nguồn đăng ký, LWT `IF NOT EXISTS` cho từng `(classId,userId)` đã đủ để ngăn **hai user khác nhau** cùng lấy ghế cuối chưa? Nếu không, cần cơ chế điều phối tồn kho/chỗ như thế nào?
- Nếu dùng Redis `WATCH/MULTI/EXEC` để giữ chỗ tạm, khóa và TTL được thiết kế ra sao? Vì sao Redis transaction một mình không đảm bảo đăng ký đã commit ở MongoDB?
- Trong Neo4j, tạo `(:User)-[:ENROLLED]->(:Class)` trong một transaction có bảo vệ được `remainingSeats` nằm ở MongoDB không? Cần cơ chế đồng bộ sự kiện nào?
- Nếu Java bị mất phản hồi sau commit, API có thể trả gì? Làm sao tìm theo `operationId` để tránh hai lần giảm chỗ?
- Khi dashboard đọc Redis trễ version, cần trả kết quả nào cho API xác nhận vừa đăng ký? Khi nào nên đọc nguồn chuẩn?

**Gợi ý lời giải:** Đặt **nguồn chuẩn** cho quota chỗ còn lại; dùng một cập nhật có điều kiện đủ mạnh trên **cùng đối tượng quota**, hoặc multi-document transaction bảo vệ quota và đăng ký trong cùng database; đồng thời dùng khóa idempotency duy nhất để phân biệt retry. Hai LWT độc lập trên hai user khác nhau **không tự bảo đảm** bất biến tổng số ghế khi quota nằm ở khóa khác. Ghi sự kiện/outbox bền vững trong phạm vi commit được bảo đảm, worker cập nhật Redis/Cassandra/Neo4j idempotent. Trang xác nhận dùng đường đọc đáp ứng read-your-writes; dashboard chỉ dùng projection trễ nếu hợp đồng cho phép.

## 15. Checklist trước khi chọn transaction

1. **Bất biến:** Điều gì tuyệt đối không được sai — số dư, uniqueness, trạng thái, quyền hay chỉ là bộ đếm hiển thị?
2. **Đơn vị dữ liệu:** Bất biến nằm trong một document/key/partition/node hay trải qua nhiều đối tượng?
3. **Cô lập:** Hai transaction đồng thời có thể gây lost update, phantom hoặc write skew không? Có cần snapshot, lock, CAS hay mức bảo đảm mạnh hơn?
4. **Đọc lại:** Yêu cầu là repeatable read **trong transaction**, read-your-writes **sau commit**, hay đối soát kết quả **sau timeout**?
5. **Phạm vi hệ quản trị:** Primitive của MongoDB/Redis/Cassandra/Neo4j thực sự bảo đảm điều gì và **không bảo đảm điều gì**?
6. **Lỗi:** Client sẽ làm gì nếu xung đột, timeout, commit không rõ kết quả, failover hoặc replica/read model chưa bắt kịp?
7. **Vận hành:** Transaction dài bao lâu, bao nhiêu nút/shard/partition tham gia, tải ghi và chỉ mục ảnh hưởng thế nào?
8. **Ngoài phạm vi DB:** Side effect qua hệ khác cần outbox, saga, idempotency và checkpoint nào?

## 16. Kết luận

**Không có một giao dịch NoSQL chung cho mọi mô hình.** MongoDB cung cấp atomic update trên document và multi-document transaction có snapshot; Redis có lệnh nguyên tử, `MULTI/EXEC`, `WATCH` và script trong phạm vi riêng; Cassandra dùng ghi theo partition, LWT cho điều kiện và batch với giới hạn isolation; Neo4j hỗ trợ giao dịch ACID trên graph nhưng mặc định read committed.

Khi lập trình Java, hãy **viết rõ yêu cầu cô lập và khả năng đọc lại trước khi chọn lệnh**. Phân biệt repeatable read trong transaction, đọc được ghi của chính mình sau commit và đọc để đối soát một thao tác chưa rõ kết quả. Luôn đặt bất biến đúng phạm vi, xử lý xung đột/retry có giới hạn, đo chi phí và thiết kế phục hồi cho những cập nhật vượt qua ranh giới một datastore.
