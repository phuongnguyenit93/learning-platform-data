# Xử lý xung đột và chính sách phân giải của từng kho

## 1. Xung đột dữ liệu phân tán là gì?

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java có thể lưu dữ liệu vào MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph). Bốn kho cung cấp các mô hình truy cập, cơ chế nhân bản, giao dịch và cách xử lý cập nhật đồng thời khác nhau. Vì thế, **không thể lấy một chính sách phân giải xung đột duy nhất áp cho mọi kho**.

Xét dịch vụ đặt hàng: hai request cùng đọc `available = 1` cho sản phẩm `p-42`, rồi đều muốn đặt một chiếc. Nếu cả hai cùng ghi `available = 0` mà không kiểm tra trạng thái đã đọc, hệ thống có thể xác nhận **hai đơn hàng cho một đơn vị tồn kho**. Kết quả cuối là 0 nghe có vẻ đúng nhưng **quyết định nghiệp vụ đã sai**.

Một ví dụ khác: hai thiết bị chỉnh sửa tên hiển thị của cùng người dùng khi bị mất kết nối. Khi đồng bộ lại, cần chọn giữa “bản sửa cuối”, “phiên bản cao hơn”, yêu cầu người dùng quyết định hoặc hợp nhất theo quy tắc nghiệp vụ. Tùy kho, việc ghi nhận hai phiên bản và giải quyết chúng xảy ra ở các lớp khác nhau.

### 1.1. Ba cấp độ xung đột cần tách biệt

| Cấp độ | Ví dụ | Câu hỏi cần trả lời |
|---|---|---|
| **Tranh chấp ghi đồng thời** | Hai instance Java cùng cập nhật số dư/tồn kho | Làm sao ngăn lost update, ghi trùng hoặc phá bất biến? |
| **Xung đột bản sao và thời gian** | Ghi đến replica khác nhau, cập nhật đến không cùng thứ tự | Kho quyết định giá trị quan sát được bằng timestamp, thứ tự commit hay cơ chế đồng thuận nào? |
| **Xung đột nghiệp vụ/liên kho** | MongoDB đã ghi đơn, Redis còn cache cũ, Neo4j chưa nhận sự kiện | Nguồn dữ liệu nào có thẩm quyền, sự kiện được phát lại và hợp nhất thế nào? |

**Một ghi thành công không đồng nghĩa xung đột đã được phân giải đúng về mặt nghiệp vụ.** Database có thể lưu hợp lệ nhưng ứng dụng đã đưa ra hai quyết định trên cùng một lượng tài nguyên. Ngược lại, một lần ghi bị từ chối do revision không khớp là **tín hiệu hữu ích**, không phải lỗi cần retry mù.

## 2. Ngôn ngữ chung để phân tích xung đột

Trước khi chọn driver hoặc annotation Spring Data, cần thống nhất các khái niệm:

- **Lost update:** hai bên đọc cùng trạng thái, bên ghi sau vô tình ghi đè cập nhật của bên ghi trước.
- **Write skew:** hai giao dịch đọc các trạng thái liên quan rồi thay đổi các bản ghi khác nhau, khiến một bất biến xuyên bản ghi bị vi phạm; không phải mọi cơ chế chống lost update đều loại được write skew.
- **Duplicate effect:** timeout hoặc retry khiến một tác vụ có tác dụng phụ chạy hai lần.
- **Stale read:** lần đọc nhìn thấy dữ liệu cũ hơn giá trị đã được ghi ở một nơi khác.
- **Conflict detection:** phát hiện dữ liệu đã thay đổi bằng revision, điều kiện ghi, uniqueness constraint, lock, transaction conflict hoặc cơ chế đồng thuận.
- **Conflict resolution:** quyết định giữ giá trị nào, gộp thế nào hoặc yêu cầu xử lý thủ công.
- **Idempotency:** chạy lại cùng yêu cầu không tạo tác dụng nghiệp vụ mới sau lần thực hiện thành công đầu tiên.

### 2.1. Timeline của lost update

```text
Thời gian      Request A                       Request B
T1             Đọc stock = 5
T2                                             Đọc stock = 5
T3             Tính stock = 4
T4                                             Tính stock = 4
T5             Ghi stock = 4
T6                                             Ghi stock = 4

Kết quả: stock = 4 dù đã có hai yêu cầu trừ 1.
```

Có thể giải quyết theo nhiều cách, tùy tính chất thao tác:

1. **Lệnh cập nhật nguyên tử:** thực hiện giảm số lượng và kiểm tra không âm trong một lệnh hoặc một transaction phù hợp.
2. **Optimistic concurrency control (OCC):** thêm điều kiện `revision = expectedRevision`, chỉ một writer thắng; bên còn lại đọc lại và quyết định.
3. **Transaction/lock:** đảm bảo các thao tác đọc/ghi liên quan được đồng bộ trong phạm vi datastore.
4. **Thiết kế dữ liệu tránh tranh chấp:** tách đối tượng nóng, dùng append-only event hoặc cơ chế cấp phát nguồn lực thích hợp.

Lựa chọn không chỉ dựa trên “kho nào nhanh hơn”, mà dựa trên **bất biến phải bảo vệ**. Với bộ đếm số lượt xem, có thể chấp nhận một số sai lệch trong một mô hình đã được định nghĩa; với tiền hoặc tồn kho, không được mặc nhiên coi mất cập nhật là hợp lệ.

### 2.2. Revision, schema version và timestamp không thay nhau được

| Trường | Vai trò | Có thể dùng như thế nào |
|---|---|---|
| `revision` | Phát hiện một aggregate đã thay đổi | Compare-and-set: chỉ ghi nếu revision bằng giá trị vừa đọc |
| `schemaVersion` | Biết cấu trúc dữ liệu để giải mã | Chọn mapper v1/v2; không dùng thay OCC |
| `updatedAt` | Thời gian ghi nhận cập nhật | Hiển thị, lọc, kiểm tra độ mới; không tự là khóa chống xung đột |
| Request/event ID | Nhận diện một tác vụ nghiệp vụ | Deduplicate khi retry hoặc phát lại |
| Log sequence/offset | Xác định vị trí trong một dòng sự kiện | Thứ tự xử lý theo partition/aggregate trong phạm vi được bảo đảm |

Clock của hai máy có thể lệch; một timestamp “muộn hơn” chưa chắc đại diện cho quyết định nghiệp vụ đúng hơn. **Last-write-wins (LWW) là một chính sách**, không phải định nghĩa của dữ liệu nhất quán.

## 3. Quy trình chọn chính sách phân giải trước khi viết code

Cần làm rõ năm câu hỏi:

1. **Đối tượng nào được bảo vệ?** Một field, document, key, row/partition, node, relationship hay bất biến xuyên nhiều bản ghi?
2. **Loại tranh chấp là gì?** Hai request đồng thời, replica lag, thao tác offline, retry do timeout hay cập nhật từ hai hệ thống?
3. **Bảo đảm mong muốn là gì?** Không bán quá tồn kho, không ghi đè sửa đổi, có thể chấp nhận eventual consistency, hay cần quyền của một người sở hữu quyết định?
4. **Điểm kiểm tra xung đột nằm ở đâu?** Filter update, CAS, transaction, constraint, queue, workflow hoặc logic nghiệp vụ?
5. **Nếu xung đột xảy ra thì làm gì?** Từ chối với mã `409 CONFLICT`, đọc lại và thử, gộp field độc lập, giữ phiên bản cạnh tranh để hòa giải, hoặc gửi xử lý thủ công?

```mermaid
flowchart TD
    A[Nhận lệnh ghi] --> B{Bất biến nghiệp vụ?}
    B -->|Một thực thể| C[Atomic update / CAS]
    B -->|Nhiều thực thể cùng kho| D[Đánh giá transaction và isolation]
    B -->|Nhiều kho| E[Chọn nguồn có thẩm quyền và workflow]
    C --> F{Xung đột?}
    D --> F
    E --> G[Outbox, consumer idempotent, reconciliation]
    F -->|Không| H[Trả kết quả thành công]
    F -->|Có| I[Phân loại và áp dụng chính sách nghiệp vụ]
    I --> J[Reject / retry có giới hạn / merge / manual review]
```

Đây là sơ đồ quyết định nghiệp vụ, không hàm ý mọi kho hỗ trợ một transaction hoặc CAS có cùng ngữ nghĩa.

## 4. MongoDB: cập nhật nguyên tử, điều kiện ghi và transaction

MongoDB ghi trên **primary** của replica set theo cơ chế nhân bản của MongoDB; các thao tác ghi trên một document có tính nguyên tử ở cấp document. MongoDB không đưa ra quy tắc chung kiểu “hai document đồng thời sẽ được tự gộp trường” cho mọi trường hợp. Nếu cả hai request cùng thực hiện phép **replace** theo bản đọc cũ, ứng dụng vẫn có thể gặp lost update.

### 4.1. Dùng filter để bảo vệ một bất biến

Giả sử collection `inventory` chứa:

```json
{
  "_id": "p-42",
  "available": 1,
  "revision": 7
}
```

Câu lệnh MongoDB sau chỉ giảm một đơn vị khi lượng còn lại đủ:

```javascript
db.inventory.updateOne(
  { _id: "p-42", available: { $gte: 1 } },
  { $inc: { available: -1, revision: 1 } }
);
```

MongoDB kiểm tra điều kiện của lệnh update theo trạng thái document khi lệnh được áp dụng. Hai request cạnh tranh trên cùng document không thể **cùng** thành công khi cả hai đều cần điều kiện `available >= 1` nhưng chỉ còn một sản phẩm. Ứng dụng phải kiểm tra `matchedCount`: 1 là điều kiện khớp và thao tác đã được chấp nhận; 0 là không khớp hoặc document không tồn tại.

**Không tách thành “đọc available → tính available - 1 → ghi số mới”** nếu muốn dựa vào tính nguyên tử của điều kiện cập nhật.

### 4.2. Java Driver: atomic conditional update

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

final class InventoryWriter {
    static boolean reserveOne(
            MongoCollection<Document> inventory, String productId) {
        UpdateResult result = inventory.updateOne(
            Filters.and(
                Filters.eq("_id", productId),
                Filters.gte("available", 1)),
            Updates.combine(
                Updates.inc("available", -1),
                Updates.inc("revision", 1)));
        return result.getMatchedCount() == 1;
    }
}
```

Đoạn mã minh họa một lệnh đơn trên document và giả định `available`/`revision` là giá trị số nguyên. Trong hệ thống thật, cần write concern thích hợp, phân biệt lỗi mạng với `matchedCount = 0`, kiểm tra quyền theo tenant và quản lý client.

**Bẫy quan trọng:** nếu client bị timeout ngay sau khi lệnh thành công, nó có thể chưa nhận response. Tự gọi lại `$inc` **có thể trừ hai lần**. Tính atomic của một lệnh không đồng nghĩa tính idempotent của toàn bộ request. Khi nghiệp vụ phải chống tác dụng kép, cần request ID và cơ chế dedup ràng buộc với cập nhật kho trong phạm vi atomic/transaction thích hợp.

### 4.3. Compare-and-set bằng revision

Đối với cập nhật một giá trị không thể biểu diễn thành `$inc`, dùng revision:

```javascript
db.products.updateOne(
  { _id: "p-42", revision: 7 },
  {
    $set: { price: 1290000 },
    $inc: { revision: 1 }
  }
);
```

Nếu document đã lên revision 8, `matchedCount = 0`. Ứng dụng có thể trả `409 CONFLICT` với revision mới để người dùng xác nhận lại, hoặc tải bản mới rồi gộp các field độc lập theo một **chính sách nghiệp vụ rõ ràng**.

Spring Data MongoDB có cơ chế optimistic locking qua `@Version` cho những luồng lưu được hỗ trợ; muốn cơ chế này phát hiện lỗi đúng, phải kiểm tra quy tắc mapping, operation type, write concern và exception của phiên bản đang dùng. Một số bulk/native update có thể **không tự áp dụng** cùng quy tắc version nếu không thiết kế rõ.

### 4.4. Unique index và giao dịch nhiều document

Nếu yêu cầu “mỗi user chỉ được dùng một mã khuyến mãi một lần”, cần một ràng buộc cấp database phù hợp, ví dụ unique compound index trên `(campaignId, userId)`:

```javascript
db.coupon_uses.createIndex(
  { campaignId: 1, userId: 1 },
  { unique: true }
);
```

Hai request insert cùng cặp khóa sẽ không cùng tạo được hai document hợp lệ; phía thua nhận lỗi duplicate key để phân loại. Kiểm tra cụ thể index và dữ liệu cũ trước khi áp dụng unique constraint.

Khi thao tác cần cập nhật **nhiều document/collection**, MongoDB có transaction phù hợp với topology và cấu hình được hỗ trợ. Code cần dùng session/transaction đúng cách, xử lý retry cho lỗi transaction/transient conflict, đồng thời tránh phát tác dụng phụ bên ngoài trong phần logic có thể được thử lại.

Transaction đảm bảo theo phạm vi và isolation của MongoDB, **không tự rollback** thao tác Redis hoặc Neo4j bên ngoài. Khi commit gặp timeout hoặc trạng thái không chắc chắn, phải xử lý kết quả commit theo hướng dẫn driver, không tự tạo một giao dịch nghiệp vụ mới rồi lặp lại toàn bộ tác dụng phụ.

### 4.5. Replication và độ mới không phải conflict policy của field

Read concern, write concern, read preference và session ảnh hưởng độ bền ghi/độ mới đọc. Ví dụ, đọc từ secondary có thể thấy dữ liệu cũ hơn primary. Đọc stale rồi gửi một lệnh replace không có điều kiện version có thể làm mất thay đổi mới; giải pháp là **bảo vệ ghi**, không chỉ tăng mức read concern.

Không gán cho MongoDB chính sách “timestamp lớn hơn luôn thắng” ở tầng ứng dụng chỉ vì database có oplog hoặc thứ tự ghi trên primary. Khi xảy ra failover, còn cần xem xét write concern và các trường hợp ghi chưa đủ độ bền có thể bị rollback. Chọn bảo đảm theo yêu cầu nghiệp vụ và thử trong topology thực.

## 5. Redis: lệnh nguyên tử, optimistic transaction và khóa có thời hạn

Redis xử lý các lệnh trên một server theo ngữ nghĩa nguyên tử của từng lệnh; các cấu trúc như String, Hash, Set và Sorted Set có thao tác cập nhật chuyên biệt. Đây là cơ chế rất hữu ích để tránh lost update của những **thao tác có thể diễn đạt bằng lệnh Redis**, nhưng không đồng nghĩa nhiều thao tác Java trên nhiều key/kho đều là một transaction có rollback.

### 5.1. Lệnh nguyên tử thay cho read–modify–write

Với bộ đếm:

```text
SET pageview:42 0
INCR pageview:42
INCR pageview:42
GET pageview:42
```

Hai lệnh `INCR` làm bộ đếm tăng hai đơn vị, không có cửa sổ hai client cùng đọc 0 rồi cùng `SET 1`. Tuy nhiên **một request được retry hai lần có thể tăng hai lần**: `INCR` là thao tác atomic, không có tính idempotent theo request ID.

Với tồn kho, chỉ dùng `DECR` chưa ngăn giá trị âm. Có thể dùng Lua script hoặc Redis Function để **kiểm tra điều kiện rồi giảm trong cùng một thao tác phía server**:

```lua
-- KEYS[1]: khóa String lưu số lượng có thể đặt
local available = tonumber(redis.call('GET', KEYS[1]))
if available == nil then
  return -2  -- dữ liệu không tồn tại hoặc không phải số hợp lệ
end
if available < 1 then
  return 0   -- hết hàng
end
redis.call('DECR', KEYS[1])
return 1     -- đặt được một đơn vị
```

Script phải được gọi với danh sách key hợp lệ, đặt giới hạn thời gian chạy và xử lý lỗi phù hợp. Trong Redis Cluster, các key của thao tác nhiều key phải đáp ứng ràng buộc hash slot tương ứng; không giả định Lua cho phép transaction tùy ý xuyên các shard.

**Chú ý:** script này chỉ bảo vệ **một lần thực thi**, chưa deduplicate **một lệnh nghiệp vụ bị gửi lại**. Nếu connection timeout sau khi script trả về nhưng trước khi client nhận response, chạy lại có thể giảm thêm một lần. Phải có request ID và cơ chế lưu trạng thái xử lý cùng phạm vi atomic khi yêu cầu chống lặp.

### 5.2. WATCH/MULTI/EXEC và CAS kiểu Redis

Redis hỗ trợ cơ chế optimistic transaction: một client `WATCH` các key, đọc giá trị, rồi tạo giao dịch `MULTI`/`EXEC`. Nếu các key được theo dõi bị thay đổi trước lúc `EXEC`, Redis có thể hủy thực thi giao dịch, cho phép ứng dụng đọc lại và thử trong giới hạn.

```text
Client A                   Client B
WATCH stock:p-42
GET stock:p-42  => 5
                           DECR stock:p-42  => 4
MULTI
SET stock:p-42 4
EXEC  => bị hủy do watched key đã thay đổi
```

Lưu ý các khác biệt quan trọng:

- `WATCH` được gắn với **connection cụ thể**; khi dùng Redis connection pool trong Java phải giữ đúng connection trong toàn bộ chu trình.
- `MULTI/EXEC` nhóm các lệnh theo cơ chế Redis; **không có rollback kiểu SQL** cho các lệnh đã thực thi nếu một lệnh bên trong gặp lỗi runtime.
- `WATCH` giúp phát hiện thay đổi theo key, **không diễn đạt được mọi bất biến nghiệp vụ** nếu dữ liệu liên quan ở nhiều kho.
- Cập nhật cùng key với contention cao có thể khiến nhiều lần retry thất bại. Cần giới hạn retry, backoff và trả lỗi rõ ràng khi không thể hoàn tất.

### 5.3. SET NX và distributed lock: không phải thuốc chữa mọi xung đột

Redis có thể dùng `SET lockKey token NX PX ttlMillis` để yêu cầu quyền sở hữu một khóa trong thời hạn thuê:

```text
SET lock:product:p-42 random-owner-token NX PX 5000
```

Một token ngẫu nhiên phân biệt owner; khi mở khóa, chỉ xóa nếu giá trị hiện tại vẫn bằng token đã cấp (thường bằng script/transaction nguyên tử), **không dùng `DEL lockKey` vô điều kiện**.

Nhưng lock có TTL tạo tình huống:

1. Client A lấy lock rồi bị pause lâu hơn 5 giây.
2. Lock hết hạn; client B lấy được lock mới và cập nhật dữ liệu.
3. A hoạt động lại và **vẫn thực hiện lệnh ghi cũ**, dù không còn sở hữu lock.

Vì vậy, ở hệ thống yêu cầu bất biến mạnh, cần đánh giá **fencing token tăng đơn điệu được phía tài nguyên đích kiểm tra**, hoặc dùng CAS/transaction ngay tại datastore có thẩm quyền. Lock chỉ ở Redis không tự tạo ra transaction phân tán với MongoDB, Cassandra hay Neo4j.

### 5.4. Replication, failover và chính sách xử lý xung đột

Với triển khai Redis primary/replica thông thường, replication có thể bất đồng bộ; một write được primary nhận chưa chắc đã được replica phản ánh ngay hoặc tồn tại sau mọi tình huống failover. Các cơ chế như `WAIT` có thể cải thiện bảo đảm replica xác nhận trong một số tình huống, nhưng **không biến Redis thành hệ thống giao dịch bền vững mạnh tương đương database khác trong mọi kịch bản**.

Trong một số sản phẩm/phiên bản Redis có **active-active/CRDT** hoặc khả năng multi-primary riêng, quy tắc hợp nhất dữ liệu còn phụ thuộc loại dữ liệu và sản phẩm. Không suy từ tính nguyên tử của lệnh Redis thông thường rằng mọi triển khai đa vùng đều dùng “last-write-wins” giống nhau.

**Trường hợp phù hợp:** bộ đếm tốc độ cao, rate limiter, cache, trạng thái phiên ngắn hạn. Nếu Redis chỉ là cache của dữ liệu có thẩm quyền ở MongoDB, xung đột cache được xử lý bằng **invalidate/refresh theo version/TTL**; không để cache tự quyết định rằng một lệnh đặt hàng thành công.

## 6. Cassandra: last-write-wins theo timestamp và lightweight transaction

Cassandra phân phối dữ liệu theo partition và nhân bản trên nhiều node. Với các **giá trị cột thông thường** ghi cạnh tranh, cơ chế hòa giải chủ yếu dựa trên **write timestamp** ở mức cell cùng các quy tắc xử lý giá trị/tombstone khi timestamp bằng nhau. Vì vậy Cassandra thường được mô tả là **last-write-wins (LWW) theo timestamp**, không phải “request đến node cuối cùng” hay “commit cuối theo đồng hồ toàn cục đáng tin cậy”.

### 6.1. LWW có thể đánh mất một cập nhật hợp lệ

Ví dụ hai client cập nhật cùng trường `display_name` của một hàng:

```text
Client A (timestamp 200): display_name = "An"
Client B (timestamp 201): display_name = "Bình"

Giá trị thắng trong hòa giải LWW: "Bình"
```

Nhưng nếu đồng hồ của client B chạy nhanh, `timestamp 201` có thể không đồng nghĩa B đã sửa sau khi nhìn thấy cập nhật của A. Một write có timestamp bất thường trong tương lai còn có thể khiến các update với timestamp thấp hơn gặp khó khăn trong việc thay thế giá trị đó.

Điều cần hiểu:

- Cassandra **không tự giữ lại cả hai phiên bản đồng thời để ứng dụng chọn** cho mọi field kiểu thường; theo chính sách của kho, một giá trị thắng trong quá trình hòa giải.
- LWW ở **mức cell** nên các cột trong cùng row có thể mang nguồn cập nhật khác nhau nếu các writer ghi những tập cột không giống nhau.
- Ghi `NULL`/xóa có thể tạo **tombstone**, tham gia quy tắc chống hồi sinh dữ liệu cũ; cấu hình TTL, compaction và repair ảnh hưởng chi phí và an toàn vận hành.
- Một số kiểu dữ liệu có semantics khác, chẳng hạn **counter**, collection hoặc thao tác conditional; không áp quy tắc “cứ timestamp cao là cộng dồn đúng” cho mọi loại dữ liệu.

Nếu nghiệp vụ là “hai thiết bị cùng sửa một trường, phải phát hiện và yêu cầu hợp nhất”, chỉ dùng write thường với LWW là **không đủ**; cần cách ghi revision/operation log hoặc conditional update phù hợp.

### 6.2. Consistency level không tự phân giải xung đột nghiệp vụ

Trong replication factor `RF = 3`, cấu hình `QUORUM` cho read/write là cách lựa chọn mức số replica tham gia. Trong những giả định thích hợp, điều kiện giao nhau `R + W > RF` giúp đọc/ghi có khả năng quan sát các cập nhật đã được xác nhận với mức nhất quán yêu cầu. Tuy nhiên:

- Không có nghĩa hai client đồng thời sửa cùng cột sẽ được database **cộng dồn** hoặc tự từ chối bên ghi sau.
- Không loại bỏ vấn đề **timestamp tranh chấp**, clock skew, request timeout, repair hoặc ghi có tính idempotent kém.
- Với multi-datacenter, phải phân biệt `QUORUM` toàn cụm và `LOCAL_QUORUM` theo datacenter, cùng cách định nghĩa replication.
- Không thể kết luận mọi tình huống là linearizable chỉ từ việc chọn `QUORUM`.

Mức consistency giúp xác định số replica tham gia phản hồi; **điều kiện nghiệp vụ** “chỉ chuyển trạng thái từ PENDING sang APPROVED đúng một lần” cần thêm cơ chế khác.

### 6.3. Lightweight transaction (LWT): compare-and-set

Cassandra hỗ trợ cập nhật có điều kiện theo cơ chế **lightweight transaction** (đồng thuận cho thao tác conditional). Ví dụ một bảng đơn giản:

```sql
CREATE TABLE order_state (
    order_id text PRIMARY KEY,
    status text,
    revision int
);

INSERT INTO order_state (order_id, status, revision)
VALUES ('o-100', 'PENDING', 1)
IF NOT EXISTS;
```

Khi chuyển trạng thái với revision đã đọc:

```sql
UPDATE order_state
SET status = 'APPROVED', revision = 2
WHERE order_id = 'o-100'
IF revision = 1;
```

Kết quả conditional write có thông tin như `[applied]`: `true` nếu điều kiện được chấp nhận, `false` nếu revision đã khác hoặc điều kiện không còn đúng. Ứng dụng phải đọc kết quả và phân biệt **xung đột hợp lệ** với lỗi kết nối/timeout không chắc chắn.

**Không dùng LWT mặc định cho mọi write:** nó có chi phí phối hợp cao hơn ghi thông thường. Dùng cho trường hợp thật sự cần CAS/bất biến, đặt giới hạn contention và theo dõi độ trễ. LWT bảo vệ phạm vi điều kiện trên partition liên quan theo semantics Cassandra; không tạo transaction ACID tổng quát trên mọi partition, bảng và datastore.

### 6.4. Java Driver 4: đọc kết quả CAS

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

final class OrderStateWriter {
    static boolean approve(
            CqlSession session, String orderId, int expectedRevision) {
        PreparedStatement ps = session.prepare(
            "UPDATE order_state " +
            "SET status = ?, revision = ? " +
            "WHERE order_id = ? IF revision = ?");

        ResultSet result = session.execute(ps.bind(
            "APPROVED",
            expectedRevision + 1,
            orderId,
            expectedRevision));

        Row row = result.one();
        if (row == null) {
            throw new IllegalStateException("Missing LWT result");
        }
        return row.getBoolean("[applied]");
    }
}
```

Đây là ví dụ Java Driver 4 với kết quả điều kiện `[applied]`. Nó không tự phân biệt trường hợp bản ghi chưa có với revision đã thay đổi; nếu cần trả thông điệp nghiệp vụ chính xác, ứng dụng phải đọc/kiểm tra thêm theo chính sách.

Khi gặp timeout, **không giả định LWT đã thất bại**. Một lần conditional write có thể đã được chấp nhận nhưng response bị mất. Đọc lại trạng thái hoặc ghi nhận operation ID/idempotency trong mô hình dữ liệu cần thiết. Với cập nhật revision, retry lại bằng cùng `expectedRevision` thường không tạo lần chuyển thứ hai, nhưng phải hiểu bản ghi hiện tại đã được chuyển bởi chính request hay bởi request cạnh tranh khác.

### 6.5. LWT, counter và yêu cầu giao dịch

Không chọn Cassandra **counter** chỉ vì muốn “cộng số an toàn” trong mọi bối cảnh; đặc điểm retry, idempotency và giới hạn thao tác của counter khác cột số thông thường. Nếu một lần ghi counter thành công nhưng client không nhận response, thử lại có thể làm tăng hai lần.

Đối với thay đổi có quan hệ nhiều hàng, có thể phải thiết kế dữ liệu theo aggregate/partition hoặc một workflow riêng. Batch của Cassandra không phải cơ chế transaction SQL tổng quát; đừng dùng batch để bảo đảm một bất biến xuyên nhiều partition mà không kiểm tra giới hạn thật.

## 7. Neo4j: giao dịch graph, constraint và xung đột quan hệ

Neo4j cung cấp transaction cho các thay đổi node và relationship, sử dụng cơ chế khóa và phát hiện lỗi tranh chấp theo semantics của graph database. Nó phù hợp cho các bất biến có thể biểu diễn và kiểm tra **trong một phạm vi giao dịch graph**. Nhưng transaction không tự đảm bảo một quy tắc nghiệp vụ nếu ứng dụng không đặt điều kiện hoặc constraint phù hợp.

### 7.1. Ràng buộc duy nhất là cách chống trùng thực thể

Ví dụ mỗi `User` có ID nghiệp vụ duy nhất:

```cypher
CREATE CONSTRAINT user_id_unique IF NOT EXISTS
FOR (u:User)
REQUIRE u.id IS UNIQUE;
```

Khi có hai request đồng thời tạo node với cùng `id`, constraint giúp ngăn tồn tại hai node vi phạm tính duy nhất. Thiết kế ID và ràng buộc tenant tùy miền dữ liệu; không chỉ thực hiện `MATCH` kiểm tra “chưa có” trong Java rồi `CREATE`, vì giữa hai lệnh có thể có một writer khác.

Cypher có `MERGE` để tìm hoặc tạo một pattern:

```cypher
MERGE (u:User {id: $userId})
ON CREATE SET u.displayName = $displayName
RETURN u.id AS id;
```

`MERGE` là thao tác hữu ích khi cần idempotent theo pattern, nhưng **không thay thế constraint**. Đặc biệt với quan hệ, pattern phức tạp và concurrency, cần kiểm tra phạm vi lock, uniqueness và cách xử lý lỗi cạnh tranh; không coi `MERGE` là một “transaction phân tán không bao giờ tạo trùng” cho toàn bộ graph.

### 7.2. Lost update đối với thuộc tính node

Giả sử hai người cùng sửa `profile.bio`:

```text
Request A đọc bio = "A" và quyết định đổi thành "B".
Request B cũng đọc bio = "A" và quyết định đổi thành "C".
Request A ghi "B"; Request B ghi "C".
```

Nếu ứng dụng cho phép cả hai ghi không kiểm tra revision, cập nhật trước có thể bị thay thế. Một giao dịch tuần tự hóa thao tác ghi không có nghĩa nó tự phát hiện xung đột **ý định sửa dựa trên trạng thái cũ**. Có thể áp dụng:

- Thuộc tính `revision` và điều kiện `WHERE u.revision = $expectedRevision` trước khi cập nhật.
- Một transaction Cypher có kiểm tra trạng thái, lock/isolation phù hợp và trả về số node cập nhật để xác định thành công.
- Chính sách gộp field hoặc yêu cầu người dùng giải quyết nếu hai thao tác cùng sửa một field không thể hợp nhất.

Ví dụ cập nhật có điều kiện:

```cypher
MATCH (u:User {id: $userId})
WHERE u.revision = $expectedRevision
SET u.displayName = $newName,
    u.revision = u.revision + 1
RETURN u.id AS id, u.revision AS revision;
```

**Giới hạn rất quan trọng:** một mẫu đọc điều kiện rồi ghi trên graph phải được xem xét theo cơ chế lock/isolation thực tế của Neo4j. Nếu nhiều transaction cạnh tranh trên cùng node và việc kiểm tra revision được thực hiện trước khi có khóa ghi, có thể cần cấu trúc truy vấn/locking bổ sung để bảo đảm kiểm tra và thay đổi như một CAS thật sự. **Đừng chỉ thấy `WHERE revision = ...` rồi coi nó tương đương thao tác CAS nguyên tử của mọi backend**. Với bất biến quan trọng, dùng transaction/locking được kiểm chứng bằng concurrency test hoặc cơ chế đảm bảo riêng của driver/framework.

### 7.3. Java Driver: managed transaction và retry

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import java.util.Map;

final class Neo4jUserWriter {
    static String createIfAbsent(
            Driver driver, String userId, String displayName) {
        try (Session session = driver.session()) {
            return session.executeWrite(tx -> tx.run(
                "MERGE (u:User {id: $id}) " +
                "ON CREATE SET u.displayName = $name " +
                "RETURN u.id AS id",
                Map.of("id", userId, "name", displayName))
                .single().get("id").asString());
        }
    }
}
```

Managed transaction callback có thể được driver thử lại cho những lỗi transient được nhận diện. Vì vậy không phát email, trừ tiền bằng hệ thống ngoài, hoặc publish event **trực tiếp trong callback** rồi kỳ vọng driver chỉ chạy callback đúng một lần. Nếu lỗi uniqueness hoặc business conflict xảy ra, không phải mọi lỗi đều nên retry; phân loại theo mã lỗi và mục tiêu nghiệp vụ.

### 7.4. Xung đột tạo quan hệ

Hai request cùng cố tạo `(a)-[:FOLLOWS]->(b)`. Nếu ứng dụng dùng `CREATE`, có thể tạo các relationship trùng về mặt nghiệp vụ. Có thể dùng `MERGE` cho pattern quan hệ đã định danh và thiết kế constraint/locking hoặc mô hình hóa **một quan hệ được phép duy nhất cho mỗi cặp**. Nếu quan hệ mang operation ID riêng, cần định nghĩa quy tắc idempotency rõ ràng; không suy ra mọi relationship trong Neo4j tự có uniqueness theo cặp node.

Neo4j có cơ chế session/transaction và bookmark để phối hợp quan hệ nhân quả khi đọc/ghi trong cluster. Bookmark có thể giúp thực hiện yêu cầu đọc sau ghi trong phạm vi hỗ trợ, nhưng **không giải quyết xung đột nghiệp vụ xuyên MongoDB, Redis và Cassandra**.

## 8. So sánh chính sách xung đột giữa bốn kho

| Kho | Đơn vị bảo đảm đáng chú ý | Cơ chế phát hiện/chống xung đột | Giới hạn cần nhớ |
|---|---|---|---|
| **MongoDB** | Atomic update trong một document; transaction nhiều document khi được hỗ trợ | Filter có điều kiện, `$inc`, revision/`@Version`, unique index, transaction | Timeout không chắc chắn; stale read và write concern; ngoài kho không tự rollback |
| **Redis** | Atomic command và script/function trên server; optimistic transaction | `INCR`, Lua, `WATCH/MULTI/EXEC`, `SET NX` khi phù hợp | Retry có thể lặp tác dụng; lock TTL; replication/failover không mặc nhiên strong |
| **Cassandra** | Ghi phân tán, hòa giải cột theo timestamp; LWT conditional | LWW cho write thường; `IF NOT EXISTS`, `IF revision = ...` cho CAS | Clock/timestamp, tombstone, LWT tốn chi phí, không phải ACID xuyên partition tùy ý |
| **Neo4j** | Transaction trên graph, ràng buộc và lock theo dữ liệu graph | Unique constraint, transaction, điều kiện revision và mô hình hóa quan hệ | Graph contention, concurrency semantics, transaction retry callback và side effect ngoài kho |

**Không có một Spring Data annotation duy nhất để chuyển cùng một chính sách xung đột thành hành vi tương đương trên bốn backend.** Repository abstraction hỗ trợ tổ chức mã Java, nhưng phần lớn bảo đảm thật sự đến từ câu lệnh native, transaction manager, cấu trúc lưu trữ và topology của từng hệ.

## 9. Quy tắc phân giải xung đột ở tầng nghiệp vụ

Ngay cả khi datastore có LWW, unique constraint hoặc CAS, ứng dụng vẫn phải xác định **cập nhật nào hợp lệ** và xử lý xung đột ra sao. Có một số nhóm chính sách:

### 9.1. Reject: không tự đoán ý định của người dùng

Với hồ sơ cá nhân, khi hai bên sửa cùng trường `displayName` từ revision 10, có thể:

1. Request A thành công, revision lên 11.
2. Request B gửi `expectedRevision = 10` và nhận xung đột.
3. API trả mã `409 CONFLICT` hoặc cách biểu diễn phù hợp hợp đồng HTTP.
4. Client tải bản mới và hiển thị hai thay đổi để người dùng quyết định.

Chính sách này bảo toàn ý định tốt hơn LWW khi một ghi đè có thể làm mất nội dung người dùng đã sửa. Nếu request B chỉ chỉnh field độc lập khác với A, một **field-level merge có kiểm tra** có thể hữu ích; nhưng phải chứng minh các field thực sự độc lập về nghiệp vụ.

### 9.2. Merge: chỉ hợp nhất khi có phép toán được định nghĩa

Một số dữ liệu dễ hợp nhất hơn:

| Dữ liệu | Chiến lược có thể dùng | Cảnh báo |
|---|---|---|
| Tập tag do nhiều người thêm | Hợp nhất theo set, với quy tắc thêm/xóa rõ ràng | Xóa và thêm cùng tag đồng thời đòi hỏi semantics của tập, không chỉ phép union |
| Bộ đếm sự kiện | Tăng nguyên tử hoặc mô hình đếm phân tán thích hợp | Retry lặp tác dụng vẫn là vấn đề |
| Nội dung văn bản | Giữ cả hai phiên bản hoặc dùng OT/CRDT phù hợp | Gộp string theo “bản mới nhất” có thể làm mất chỉnh sửa |
| Địa chỉ giao hàng | Yêu cầu xác nhận hoặc dùng phiên bản của đơn hàng | Hai địa chỉ không thể tự hợp nhất bằng phép cộng |
| Trạng thái thanh toán | Máy trạng thái có transition hợp lệ và nguồn có thẩm quyền | Không nhận LWW nếu nó cho phép chuyển từ PAID ngược về PENDING |

Một chính sách merge tốt phải xác định tính **kết hợp**, **giao hoán** và **idempotent** trong những kịch bản phát lại mà hệ thống thực sự gặp. Một số CRDT có các tính chất hữu ích khi hợp nhất đa bản sao, nhưng **không phải mọi trường dữ liệu hoặc mọi Redis/Cassandra/MongoDB/Neo4j đều tự là CRDT**.

### 9.3. LWW: chỉ dùng khi chấp nhận được việc mất giá trị trước

LWW có thể phù hợp với dữ liệu có thể thay thế, như thuộc tính “màu chủ đề đang chọn” nếu người dùng chấp nhận giá trị cuối theo một quy tắc. Nhưng LWW thường **không phù hợp** với:

- Trừ tồn kho dựa trên số lượng cũ.
- Số dư và quyền lợi tài chính.
- Chấp thuận quyền/đồng ý pháp lý khi phải giữ lịch sử quyết định.
- Chuyển trạng thái có thứ tự bất biến, ví dụ `PAID` không được quay về `CREATED` tùy ý.

Nếu dùng LWW tại tầng nghiệp vụ, cần trả lời **thời điểm nào được coi là “last”** (timestamp của client, server, sequence của aggregate, thứ tự xử lý trong partition) và cách xử lý clock skew. Không chỉ viết “cập nhật mới nhất thắng” mà bỏ qua quy tắc xác định mới nhất.

### 9.4. Máy trạng thái và bất biến

Ví dụ đơn hàng chỉ cho phép:

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> RESERVED
    RESERVED --> PAID
    RESERVED --> CANCELLED
    PAID --> REFUND_REQUESTED
    REFUND_REQUESTED --> REFUNDED
```

Một lệnh `CANCEL` gửi lại sau khi trạng thái đã `PAID` không thể được quyết định bằng “timestamp nào lớn hơn” nếu hợp đồng không cho phép chuyển `PAID → CANCELLED`. Kho dữ liệu có thể hỗ trợ CAS trên `status` hoặc `revision`; **quy tắc transition** thuộc về nghiệp vụ.

Với các dòng sự kiện, nên phân biệt “nhận lại event cũ” với “có lệnh chuyển trạng thái mới”: cả hai có thể nhìn giống một thao tác ghi, nhưng xử lý khác nhau.

## 10. Retry sau timeout và idempotency: phần thường bị bỏ quên

Một request có thể gặp bốn tình huống:

| Tình huống | Server đã thực thi? | Client nhận được gì? | Cách xử lý |
|---|---|---|---|
| Lệnh bị từ chối trước khi ghi | Không | Lỗi xác định | Có thể sửa đầu vào hoặc báo xung đột |
| Lệnh thành công, response đến đủ | Có | Thành công | Ghi nhận kết quả |
| Lệnh thành công, response bị mất | Có | Timeout | **Không biết chắc**; phải kiểm tra/truy xuất kết quả trước khi thử lại thiếu kiểm soát |
| Lệnh chưa thực hiện nhưng kết nối lỗi | Không | Timeout/lỗi mạng | Có thể retry nếu phương thức được thiết kế an toàn |

Client thường không thể phân biệt hai hàng cuối **chỉ từ một timeout**. Vì thế, chính sách retry phải đi cùng tính idempotent của thao tác.

### 10.1. Hai loại idempotency

**Idempotent ở mức thao tác lưu trữ**: đặt một field về cùng một giá trị bằng `SET status = "APPROVED"` có thể cho giá trị cuối giống nhau sau khi gọi nhiều lần. Nhưng nó có thể làm mất kiểm tra revision hoặc ghi đè trạng thái mới nếu thiếu điều kiện.

**Idempotent ở mức nghiệp vụ**: cùng `requestId` đặt hàng hai lần chỉ được tạo **một đơn, một lần trừ tồn kho và một bản ghi thanh toán**. Yêu cầu này có thể cần idempotency record, unique constraint, transaction hoặc state machine trong phạm vi datastore có thẩm quyền.

Một hợp đồng HTTP có thể cho client cung cấp `Idempotency-Key`; backend gắn khóa với người gọi, loại thao tác và payload fingerprint. Nếu cùng khóa nhưng payload khác nhau, phải từ chối thay vì trả kết quả của một hành động không tương ứng.

### 10.2. Luồng xử lý một request có request ID

```mermaid
flowchart TD
    A[Receive requestId + command] --> B{Đã xử lý requestId?}
    B -->|Có| C[Trả lại kết quả đã lưu]
    B -->|Không| D[Kiểm tra bất biến / revision]
    D --> E{Điều kiện còn đúng?}
    E -->|Không| F[Business conflict, không retry mù]
    E -->|Có| G[Ghi mutation và idempotency record]
    G --> H[Trả kết quả đã ghi]
```

**Điểm thiết kế cốt lõi:** kiểm tra request ID và ghi business mutation phải được phối hợp **trong cùng ranh giới atomic khả thi**. Nếu kiểm tra ID trên Redis nhưng trừ tồn kho trên MongoDB không có cơ chế xử lý trạng thái trung gian, crash giữa hai lệnh vẫn có thể khiến request lặp hoặc bị coi sai là đã hoàn tất.

Một vài cách tùy kho:

- **MongoDB:** một document chứa trạng thái xử lý hoặc transaction nội bộ kết hợp bản ghi idempotency với business update; unique constraint trên request ID.
- **Redis:** script/function kiểm tra dấu request rồi thực thi thay đổi trên key liên quan trong một thao tác nguyên tử, có chiến lược xử lý persistence và TTL.
- **Cassandra:** conditional insert/update theo partition và mô hình khóa phù hợp; tránh kết luận một LWT ở bảng A tự bảo vệ một write ở bảng B không cùng phạm vi.
- **Neo4j:** constraint cho request ID/entity và transaction graph chứa thay đổi liên quan; cân nhắc retry callback được driver chạy lại.

**Không đặt TTL quá ngắn** cho khóa idempotency khi nghiệp vụ cho phép retry hoặc event replay dài hơn TTL. Hết TTL có thể khiến một request cũ bị chấp nhận như mới. Với thanh toán hoặc lịch sử cần audit, nhiều hệ thống phải giữ dấu xử lý lâu dài hơn một cache.

### 10.3. Retry nào có thể thực hiện?

Phân biệt:

| Lỗi hoặc kết quả | Retry tự động? | Lý do |
|---|---|---|
| CAS/`revision` không khớp | Thường **không** retry cùng nội dung ngay | Đây là xung đột ý định; cần đọc lại/định nghĩa merge |
| Duplicate key đúng request ID | Truy vấn kết quả cũ và trả lại | Không tạo một operation mới |
| Transient transaction conflict | Có thể retry trong giới hạn | Phải tránh side effects ngoài transaction và bảo đảm callback an toàn khi chạy lại |
| Timeout của thao tác không idempotent | Chỉ sau khi có cơ chế kiểm tra/dedup | Không biết server đã thực hiện hay chưa |
| Unavailable replica/network tạm thời | Retry có giới hạn, backoff/jitter | Phải xét SLA và loại command |
| Sai schema, quyền, dữ liệu đầu vào | Không retry mù | Retry không sửa được nguyên nhân |

Không biến mọi `DataAccessException` hoặc driver timeout thành cùng một vòng `retryWhen`. Điều kiện retry của từng driver, mã lỗi và mức độ bền ghi phải được kiểm tra theo phiên bản/triển khai.

## 11. Xung đột khi cùng dữ liệu xuất hiện ở nhiều kho

Kiến trúc ứng dụng Java thường có **một nơi ghi có thẩm quyền** và những nơi chứa **bản sao cho truy vấn**:

- MongoDB giữ thông tin sản phẩm/đơn hàng.
- Redis cache tóm tắt sản phẩm.
- Cassandra giữ sự kiện hoặc lịch sử theo khóa/partition.
- Neo4j tạo read model về quan hệ/gợi ý.

Nếu MongoDB ghi thành công giá sản phẩm mới nhưng sự kiện cập nhật Redis thất bại, cache sẽ bị trễ. Đó là **xung đột về độ mới giữa các kho**, không phải hai bản ghi cùng hàng đang cạnh tranh trong MongoDB.

### 11.1. Chọn nguồn dữ liệu có thẩm quyền

Không cho cả MongoDB, Redis và Neo4j đồng thời tự quyết định “giá chuẩn” rồi dùng “timestamp mới nhất” để hòa giải theo cảm tính. Quy định rõ:

| Dữ liệu | Nguồn có thẩm quyền (ví dụ) | Bản sao/dẫn xuất |
|---|---|---|
| Giá và tình trạng sản phẩm | Product aggregate ở MongoDB | Redis catalog cache |
| Lịch sử click theo thiết bị | Bảng sự kiện Cassandra | Dashboard/aggregates |
| Quan hệ theo dõi | Neo4j graph được cập nhật qua service sở hữu quan hệ | Cache hoặc recommendation index |
| Trạng thái đặt hàng | Order aggregate trong transactional datastore đã chọn | Search/read model/notification |

Các lựa chọn trên **chỉ là một kiến trúc minh họa**, không phải quy tắc MongoDB luôn đúng hơn Cassandra. Điều bắt buộc là mỗi nhóm dữ liệu có một hợp đồng quyền ghi và nguồn chuẩn, rồi các bản sao tuân theo nó.

### 11.2. Outbox và consumer idempotent

Một cách giải quyết cập nhật liên kho là ghi business mutation và một **outbox event** trong cùng transaction của kho có thẩm quyền (khi kho/thiết kế hỗ trợ), sau đó publisher chuyển event tới consumer:

```mermaid
flowchart LR
    A[Java command handler] --> B[Transaction nguồn chính]
    B --> C[(Aggregate + Outbox)]
    C --> D[Publisher / CDC]
    D --> E[Message broker]
    E --> F[Redis projection consumer]
    E --> G[Neo4j graph consumer]
    E --> H[Cassandra event consumer]
```

Consumer cần xử lý **at-least-once delivery**: cùng event có thể đến lại, đến chậm, hoặc bị redeliver sau khi consumer đã xử lý thành công nhưng chưa xác nhận với broker. Không thiết kế hệ thống dựa trên giả định mọi message chỉ được xử lý đúng một lần xuyên tất cả các kho.

### 11.3. Phân giải sự kiện đến không đúng thứ tự

Ví dụ product `p-42` có revision nguồn:

```text
Event E10: revision = 10, price = 1.000.000
Event E11: revision = 11, price = 1.100.000

Consumer nhận E11 trước, E10 sau.
```

Nếu consumer đơn giản ghi “event đến sau cùng thắng”, Redis có thể bị ghi ngược về giá cũ. Cần chính sách:

1. Ghi `lastAppliedRevision` cùng projection.
2. Khi nhận event với revision **nhỏ hơn hoặc bằng** revision đang lưu, bỏ qua theo quy tắc đã định.
3. Nếu event mới hơn, kiểm tra điều kiện cập nhật trong **cùng thao tác nguyên tử của projection** để tránh hai consumer cạnh tranh.
4. Nếu business logic cần **xử lý mọi thay đổi** (ví dụ cộng delta), không thể chỉ nhảy từ revision 9 lên 11 rồi bỏ qua revision 10. Cần phát hiện khoảng trống, buffer/replay hoặc dựng lại từ snapshot nguồn.

Đối với projection dạng **full snapshot của một aggregate** (event chứa giá trị mới cuối cùng), có thể cho phép nhảy qua revision 10 để áp dụng 11 nếu hợp đồng cho phép. Đối với **delta event**, phải bảo đảm thứ tự và không mất bước chuyển.

### 11.4. So sánh version để cập nhật Redis cache

Một ví dụ logic dùng Redis Hash chứa `revision` và `price`; code cần thực hiện **kiểm tra và ghi trong một Lua script/Function**:

```lua
-- KEYS[1]: product cache hash
-- ARGV[1]: revision nguồn, ARGV[2]: price nguồn
local incoming = tonumber(ARGV[1])
local current = tonumber(redis.call('HGET', KEYS[1], 'revision'))
if current ~= nil and incoming <= current then
  return 0 -- event trùng hoặc cũ; không ghi ngược
end
redis.call('HSET', KEYS[1],
           'revision', ARGV[1],
           'price', ARGV[2])
return 1
```

Ví dụ giả định revision tăng đơn điệu trên **một aggregate do một nguồn có thẩm quyền** quản lý. Các giá trị revision được parse thành số Lua; với revision rất lớn cần chọn biểu diễn và so sánh tránh mất độ chính xác số nguyên trong môi trường Lua/Redis đang dùng. Quy tắc này không bảo vệ dữ liệu khác mà các event chưa gửi, và **không tự tạo một transaction** giữa Redis với nguồn phát sự kiện.

Nếu cache có TTL, cần quyết định có gia hạn TTL khi event mới đến không; không cho cache cũ tự hồi sinh sau khi đã được invalidate mà không kiểm tra revision/độ mới. Một chiến lược đơn giản hơn là **xóa cache theo event** rồi tải lại từ nguồn chuẩn khi được yêu cầu.

### 11.5. Xử lý xung đột liên kho bằng reconciliation

Không chỉ dựa vào event/retry tức thời. Cần cơ chế **reconciliation**:

- Quét hoặc lấy mẫu các aggregate nguồn và projection; so sánh revision/hash dữ liệu đã chuẩn hóa.
- Phát hiện projection bị thiếu, trễ hoặc lệch, rồi xây dựng lại theo quy tắc đã định.
- Theo dõi tuổi của event chưa xử lý, khoảng cách revision, dead-letter queue và số lần retry.
- Không cập nhật “bản sao mới hơn” bằng một snapshot nguồn cũ khi đang có event đồng thời; ghi theo điều kiện version.
- Thiết kế tác vụ có giới hạn tốc độ và idempotent; tránh làm quá tải kho khi phục hồi sau outage.

Đây là một lựa chọn quan trọng trong kiến trúc eventual consistency: **khả năng khôi phục sai lệch** thường quan trọng không kém việc có publisher đáng tin cậy.

## 12. Khung thiết kế Java: tách xung đột nghiệp vụ khỏi lỗi hạ tầng

Một adapter nên trả về kết quả đủ rõ để service phân biệt lệnh thành công, bất biến không còn đúng và trạng thái chưa xác định. Ví dụ:

```java
sealed interface WriteOutcome
    permits Applied, Conflict, AlreadyApplied, UnknownOutcome {}

record Applied(long newRevision) implements WriteOutcome {}
record Conflict(String code, long actualRevision)
    implements WriteOutcome {}
record AlreadyApplied(String operationId) implements WriteOutcome {}
record UnknownOutcome(String operationId) implements WriteOutcome {}

interface ProductCommandStore {
    WriteOutcome changePrice(
        String tenantId,
        String productId,
        long expectedRevision,
        long newPrice,
        String operationId);
}
```

Đây là **thiết kế interface**, không phải implementation dùng chung cho tất cả driver. Ý nghĩa:

- `Applied`: lệnh được xác nhận thành công theo mức bảo đảm đã công bố.
- `Conflict`: điều kiện nghiệp vụ hoặc revision không khớp; không retry tự động cùng payload.
- `AlreadyApplied`: cùng operation ID đã được xử lý; trả lại kết quả thích hợp theo hợp đồng.
- `UnknownOutcome`: response bị mất hoặc trạng thái commit chưa rõ; phải tra cứu/dedup trước khi quyết định thử lại.

Không mặc định mọi datastore đều trả được `actualRevision` từ một lệnh CAS thất bại. Adapter có thể cần đọc lại bản ghi hoặc trả một mã xung đột không kèm revision. Tương tự, `UnknownOutcome` không phải kết luận “database lỗi và không ghi”; nó biểu diễn **thiếu bằng chứng về kết quả**.

Một service có thể ánh xạ thành HTTP:

| Kết quả | Hướng phản hồi |
|---|---|
| Applied | 200/204 hoặc response chứa revision mới |
| Conflict | 409, kèm thông tin an toàn để người dùng tải lại |
| AlreadyApplied | Trả lại response của request gốc theo chính sách idempotency |
| UnknownOutcome | Trạng thái đang xử lý/không chắc chắn hoặc lỗi retryable được phân loại; hướng dẫn kiểm tra operation ID |

Không nên lộ trực tiếp driver exception, topology nội bộ hoặc chi tiết khóa database trong HTTP response. Log nên chứa operation ID, mã lỗi và logical dependency name, tránh in credential hoặc payload nhạy cảm.

## 13. Kiểm thử xung đột có chủ đích

Unit test với mock repository có thể kiểm tra phần mã Java rẽ nhánh theo `Conflict`, nhưng **không xác minh** tính nguyên tử hoặc ngữ nghĩa conflict của database thật. Hãy dùng integration test với các backend/driver tương ứng (có thể dùng Testcontainers nếu phù hợp) và tạo điều kiện cạnh tranh có kiểm soát.

| Tình huống kiểm thử | Điều cần chứng minh |
|---|---|
| Hai request giảm `available = 1` đồng thời trên MongoDB | Chỉ một cập nhật theo `available >= 1` thành công, số lượng không âm |
| Hai writer dùng cùng `expectedRevision = 7` | Không cùng được chấp nhận như hai lần sửa revision 7 |
| Timeout sau khi MongoDB đã xử lý `$inc` | Retry không trừ lần thứ hai nếu hợp đồng nghiệp vụ yêu cầu idempotency |
| Redis script kiểm tra tồn kho | Không trả thành công hai lần khi chỉ còn một đơn vị |
| Redis `WATCH` bị key khác ghi xen vào | Giao dịch bị hủy và caller phân loại đúng |
| Redis lock hết hạn khi worker bị pause | Worker cũ không được phép ghi sau chủ lock mới nếu bất biến yêu cầu fencing |
| Hai Cassandra write thường có timestamp khác nhau | Đánh giá giá trị thắng theo timestamp, không theo thứ tự response |
| Cassandra LWT với hai request cùng revision | Chỉ một conditional transition được áp dụng |
| Cassandra LWT timeout nhưng thực tế đã commit | Retry/kiểm tra trạng thái không ghi trùng tác dụng |
| Hai Neo4j transaction tạo User cùng ID | Constraint ngăn trùng node theo ID |
| Hai request tạo relationship hoặc đổi property | Không tạo dữ liệu trùng/đánh mất cập nhật trái chính sách; kiểm tra lock, constraint, revision |
| Event revision 11 đến trước revision 10 | Projection không bị ghi ngược khi nhận event cũ |
| Consumer xử lý một event hai lần | Không nhân đôi hiệu ứng nghiệp vụ |
| Broker bị ngắt sau commit nguồn | Outbox còn event để publish lại; reconciliation khôi phục projection trễ |

### 13.1. Một test cạnh tranh điển hình

Giả sử 100 thread cùng gọi `reserveOne(productId)` cho một sản phẩm có `available = 7`. Kỳ vọng:

```text
Initial available = 7
Concurrent reservation requests = 100

Applied = 7
Rejected by condition = 93
Final available = 0
```

Điều kiện áp dụng: mỗi request chỉ thực thi **một lần** và không có timeout/transport uncertainty làm lặp lời gọi; trong test cơ bản chỉ đo khả năng nguyên tử của conditional update. Nếu test thêm retry, cần operation ID và assertions về tác dụng đúng một lần ở tầng nghiệp vụ.

Test nên chạy nhiều vòng, thay đổi số connection và độ trễ, đồng thời chèn các tác vụ ghi/xóa cạnh tranh. Một lần test local PASS chưa chứng minh hành vi dưới failover, replica lag hoặc network partition. Trên môi trường có kiểm soát, có thể tạo lỗi mạng, restart node, tăng latency rồi xác minh bất biến và khả năng phục hồi.

### 13.2. Kiểm thử chính sách hòa giải sau khi nhận bản sao cũ

Thiết kế một sequence:

```text
Source aggregate revision = 20
Projection revision = 18

Consumer nhận event revision 20: projection trở thành 20.
Consumer nhận lại event revision 19: projection phải giữ 20.
Consumer nhận event revision 20 lần nữa: không tạo effect kép.
Consumer nhận event revision 21: projection trở thành 21.
```

Với full-snapshot event, chính sách bỏ qua revision 19 có thể đúng. Với delta event kiểu `increment quantity by 1`, bỏ qua bước 19 có thể khiến tổng sai; test phải phát hiện và yêu cầu replay/rebuild. **Không sử dụng một quy tắc revision chung cho snapshot và delta mà không định nghĩa semantics.**

### 13.3. Tiêu chí quan sát trong production

Những metrics có ý nghĩa:

- Tỉ lệ CAS thất bại, xung đột theo aggregate, p95/p99 của thao tác có điều kiện.
- Số retry và phân loại nguyên nhân; tỉ lệ timeout có kết quả không xác định.
- Số request deduplicate, idempotency key trùng với payload khác.
- Độ trễ replication và chênh lệch revision giữa nguồn chính với projection.
- Cassandra LWT contention/latency, timeout, tombstone và consistency-level failure.
- Redis key hot spot, script latency, lock lease expiration và lệnh có thể bị replay.
- Neo4j transient transaction errors, uniqueness violations, lock wait/deadlocks và retry.
- Số event trễ/sai thứ tự, khoảng trống sequence, DLQ và reconciliation repairs.

Không log toàn bộ payload tài chính hoặc dữ liệu cá nhân chỉ để điều tra conflict. Dùng ID nội bộ, logical dependency, revision, error code và trace/correlation ID theo chính sách bảo mật.

## 14. Những sai lầm phổ biến

| Sai lầm | Vì sao sai? | Hướng sửa |
|---|---|---|
| Tin rằng “MongoDB atomic” nghĩa là đọc–sửa–save tự an toàn | Atomic ở cấp thao tác không tự bảo vệ ý định dựa trên một bản đọc cũ | Conditional update, revision, unique index, transaction khi cần |
| Dùng `$inc` rồi retry vô hạn sau timeout | Thao tác có thể đã thành công và bị lặp | Operation ID, idempotency, xác minh trạng thái |
| Coi `SET NX` lock Redis là transaction trên nhiều kho | Lock hết hạn, worker cũ vẫn có thể ghi; thiếu ràng buộc tài nguyên đích | CAS/transaction tại nguồn, fencing khi cần |
| Dùng Redis `WATCH` nhưng đổi connection giữa các lệnh | Trạng thái watch không còn gắn với transaction mong muốn | Pin connection và kiểm tra transaction result |
| Nghĩ Cassandra QUORUM tự phát hiện mọi lost update | CL không thay thế CAS hoặc quy tắc nghiệp vụ | LWT hoặc thiết kế dữ liệu/operation phù hợp |
| Nghĩ Cassandra “last” là request đến cuối | Hòa giải chủ yếu theo timestamp từng cell | Quản lý timestamp, clock skew, điều kiện ghi |
| Dùng LWT cho mọi thao tác | Tăng chi phí phối hợp và contention không cần thiết | Chỉ dùng cho bất biến thật sự cần điều kiện |
| Dùng Neo4j MERGE mà không có constraint | Có thể không bảo đảm uniqueness mong muốn khi concurrency | Unique constraints, transaction/locking, kiểm thử |
| Retry managed transaction callback có side effect bên ngoài | Có thể gửi mail/event/thu tiền hai lần | Chỉ dùng thao tác giao dịch an toàn, outbox/event riêng |
| Lấy sự kiện đến sau làm bản mới hơn | Event có thể trễ hoặc đến sai thứ tự | Per-aggregate revision và áp dụng có điều kiện |
| Coi outbox đảm bảo exactly-once trên mọi hệ | Consumer có thể nhận/phát lại, projection chưa đồng bộ | Idempotent consumer, sequencing, reconciliation |
| Dùng `schemaVersion` làm OCC revision | Version cấu trúc không phản ánh mỗi lần ghi | Tách `schemaVersion` và `revision` |
| Chỉ kiểm tra kết quả cuối giống kỳ vọng | Hai tác dụng sai có thể ghi ra cùng giá trị cuối | Kiểm tra số lệnh được chấp nhận, lịch sử trạng thái và bất biến |

## 15. Bài tập và câu hỏi tự kiểm tra

### Bài tập 1 — MongoDB và Redis: hai yêu cầu giữ chỗ

Một sản phẩm có `available = 1`; API đặt hàng dùng MongoDB làm nguồn tồn kho, Redis cache số lượng hiển thị. Có hai request `R1` và `R2` đến đồng thời.

1. Vẽ timeline nếu cả hai cùng đọc số lượng rồi `save` lại số mới.
2. Viết MongoDB update có filter `available >= 1`; giải thích cách kiểm tra `matchedCount`.
3. Nếu response của R1 bị mất, thiết kế cơ chế operation ID để R1 retry mà không trừ lần nữa.
4. Redis cache được làm mới thế nào sau khi MongoDB đã commit? Nếu sự kiện invalidate cache bị mất, hệ thống khôi phục bằng cách nào?
5. Nếu Redis được dùng làm lock bổ sung, nêu tình huống lock hết hạn rồi R1 vẫn ghi muộn, và giải pháp bảo vệ ở nguồn có thẩm quyền.

### Bài tập 2 — Cassandra: timestamp và CAS

Bảng `order_state(order_id PRIMARY KEY, status, revision)` bắt đầu ở trạng thái `PENDING, revision = 3`. Hai worker muốn chuyển sang `APPROVED` và `CANCELLED`.

1. Nếu cả hai dùng update thường, mô tả vì sao LWW không tự đảm bảo transition hợp lệ.
2. Viết hai lệnh `UPDATE ... IF revision = 3`, xử lý kết quả `[applied]`.
3. Giải thích vì sao timeout của LWT không cho phép kết luận chắc chắn lệnh chưa thực thi.
4. Nếu mọi write dùng `LOCAL_QUORUM`, liệu có thể bỏ LWT khi vẫn cần điều kiện “chỉ một transition từ revision 3” không?
5. Đề xuất metric để nhận diện contention và hiệu năng suy giảm khi mọi worker cùng ghi một partition nóng.

### Bài tập 3 — Neo4j: quan hệ duy nhất và xung đột thuộc tính

Ứng dụng có node `User`, quan hệ `FOLLOWS` và thuộc tính `displayName`.

1. Tạo uniqueness constraint cho User ID.
2. Phân biệt hậu quả của `CREATE` so với `MERGE` khi hai request cùng tạo quan hệ; nói rõ vì sao cần transaction/constraint phù hợp.
3. Mô tả cách kiểm soát hai yêu cầu cùng sửa `displayName` dựa trên revision 5.
4. Giải thích vì sao không nên publish event trong managed transaction callback có thể retry.
5. Thiết kế test đồng thời và failover để bảo đảm graph không bị trùng hoặc mất dữ liệu.

### Bài tập 4 — Đồng bộ liên kho

Giả sử product `p-42` ở MongoDB có revision 12, Redis cache có revision 10; một event revision 12 đến trước event 11.

1. Với **full-snapshot event**, định nghĩa quy tắc áp dụng revision và vẽ timeline.
2. Với **delta event**, giải thích vì sao chỉ áp dụng revision 12 có thể sai và thiết kế cơ chế phát hiện khoảng trống.
3. Đề xuất outbox + consumer idempotent + reconciliation cho trường hợp publisher ngừng hoạt động 10 phút.
4. Nếu product bị xóa trong khi cache có TTL, định nghĩa tombstone/invalidate event và cách ngăn một event cũ tạo lại cache đã xóa.
5. Mô tả cách chọn nguồn dữ liệu có thẩm quyền khi MongoDB và Neo4j cùng chứa thông tin sản phẩm nhưng phục vụ truy vấn khác nhau.

### Câu hỏi tự kiểm tra

1. Lost update khác stale read và duplicate effect như thế nào?
2. MongoDB có bảo đảm `find → tính toán → save` không mất cập nhật chỉ nhờ atomic update ở cấp document không?
3. Vì sao atomic `INCR` của Redis vẫn có thể tăng hai lần khi request bị retry?
4. `WATCH` và `MULTI/EXEC` khác transaction SQL có rollback ở điểm nào?
5. Tại sao Redis lock TTL không đủ để bảo vệ một writer bị pause quá lâu?
6. “Last” trong Cassandra LWW được quyết định chủ yếu bằng điều gì? Vì sao clock skew nguy hiểm?
7. Khi nào nên dùng Cassandra LWT thay cho write thường?
8. Vì sao Neo4j `MERGE` không thay thế hoàn toàn constraint và kiểm thử concurrency?
9. Managed transaction callback được retry có ảnh hưởng gì đến side effects bên ngoài?
10. Outbox giải quyết phần nào của dual-write, và tại sao vẫn cần consumer idempotent?
11. Vì sao event revision 11 đến sau revision 12 không nên ghi ngược projection?
12. Trường hợp nào phải xử lý đủ từng event theo thứ tự thay vì chỉ giữ snapshot revision cao nhất?
13. Vì sao `UnknownOutcome` sau timeout phải khác `Conflict` do revision không khớp?
14. Những loại dữ liệu nào phù hợp với LWW, những loại nào phải bảo vệ bằng state transition hoặc CAS?

**Ghi nhớ:** Mỗi kho NoSQL có **đơn vị atomicity, cơ chế nhân bản, chính sách hòa giải và giới hạn transaction riêng**. MongoDB hỗ trợ update có điều kiện và versioning; Redis cung cấp atomic command/script và optimistic transaction; Cassandra hòa giải write thông thường chủ yếu bằng timestamp và dùng LWT cho điều kiện; Neo4j kết hợp graph transaction với constraint/lock. Với ứng dụng Java, cần tách xung đột kỹ thuật khỏi xung đột nghiệp vụ, định nghĩa trước chính sách reject/merge/retry, xây dựng idempotency cho timeout và dùng outbox cùng reconciliation khi có bản sao liên kho. **Không lấy một giá trị “cuối cùng” làm bằng chứng rằng mọi thao tác nghiệp vụ đã được xử lý chính xác.**
