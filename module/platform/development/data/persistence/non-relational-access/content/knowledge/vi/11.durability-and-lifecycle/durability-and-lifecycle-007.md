# Dữ liệu không còn tồn tại khác với dữ liệu chưa đồng bộ tới bản sao

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **không tồn tại ở nguồn dữ liệu có thẩm quyền**, **đã xóa theo nghiệp vụ**, **đã hết hạn**, **cache miss** và **bản sao chưa bắt kịp**.
- Giải thích tại sao một câu truy vấn trả `null`, `Optional.empty()`, `nil` hoặc không có row **không đủ** để kết luận bản ghi không tồn tại trong toàn hệ thống.
- Nhận diện hai chiều của replica lag: **bản ghi vừa tạo chưa hiện ra** và **bản ghi đã xóa vẫn còn xuất hiện**.
- Áp dụng kiến thức về write acknowledgement, read consistency, TTL, tombstone, soft delete và change propagation khi truy cập MongoDB, Redis, Cassandra, Neo4j từ Java.
- Thiết kế hợp đồng đọc có ngữ nghĩa rõ ràng, sử dụng version, operation ID hoặc watermark khi có điều kiện để phân biệt dữ liệu cũ với dữ liệu thực sự vắng mặt.
- Xây dựng kế hoạch đối soát, kiểm thử lỗi mạng và giám sát độ trễ sao chép để hạn chế dữ liệu “sống lại” hoặc bị xóa nhầm.

## 1. Bài toán: cùng một ID nhưng mỗi nơi trả lời khác nhau

Module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** khảo sát các mô hình lưu trữ NoSQL gồm document, key-value, wide-column và graph, với các driver Java cho MongoDB, Redis, Cassandra, Neo4j. Trong một ứng dụng phân tán, dữ liệu của một đối tượng có thể xuất hiện dưới nhiều hình thức: bản ghi nguồn, replica, cache, bảng đọc phục vụ truy vấn hoặc node/quan hệ của một mô hình graph.

Giả sử dịch vụ tạo đơn hàng `o-117`, ghi thành công vào MongoDB rồi trả HTTP `201 Created`. Chỉ vài mili giây sau:

~~~text
MongoDB primary:        order o-117 đã tồn tại
MongoDB secondary B:    chưa áp dụng thay đổi
Redis cache:            chưa có key order:shop-a:o-117
Cassandra projection:   chưa có hàng tương ứng
Neo4j projection:       chưa có node/quan hệ của đơn
~~~

Nếu API đọc từ Redis gọi `GET` và nhận `nil`, hoặc truy vấn Neo4j không thấy node, câu trả lời chính xác có thể chỉ là **“đường đọc này chưa có dữ liệu”**. Nó không chứng minh “đơn hàng không tồn tại”.

Một trường hợp ngược lại xảy ra khi xóa đơn:

~~~text
MongoDB nguồn:          order o-117 đã được đánh dấu deleted
Redis cache:            còn payload cũ
Cassandra projection:   vẫn có hàng
Neo4j projection:       vẫn có quan hệ đến đơn
~~~

Lúc này một đường đọc cũ có thể trả dữ liệu của **đơn đã bị xóa theo nghiệp vụ**. Vì vậy, hai câu hỏi luôn cần tách:

1. **Dữ liệu thực sự còn tồn tại và hợp lệ tại nguồn có thẩm quyền không?**
2. **Nơi đang đọc đã quan sát và áp dụng đủ những thay đổi liên quan chưa?**

Không biết câu trả lời thứ hai thì không thể suy luận chắc chắn câu thứ nhất chỉ từ một lần đọc thất bại.

## 2. Từ “không có dữ liệu” tới các trạng thái có ý nghĩa

### 2.1. Các trạng thái thường bị gộp thành `null`

| Quan sát hoặc trạng thái | Ý nghĩa | Ví dụ | Có thể tự trả “không tồn tại” không? |
| --- | --- | --- | --- |
| **Never existed** | Khóa chưa từng được tạo trong phạm vi đang xét | Chưa có đơn `o-999` tại nguồn | Có thể kết luận *không tìm thấy tại thời điểm đọc* nếu đọc đúng nguồn và bảo đảm phù hợp |
| **Logically deleted** | Nguồn ghi nhận đối tượng đã bị xóa theo nghiệp vụ | `deletedAt != null`, trạng thái `DELETED` | Có, với API chỉ trả tài nguyên đang hoạt động; có thể cần 410 theo hợp đồng |
| **Physically removed** | Payload hoặc row/node đã bị loại khỏi nơi lưu | MongoDB `deleteOne`, Redis `DEL` | Cần xác nhận đó là nơi có thẩm quyền và không có đồng bộ còn trễ |
| **Expired** | Dữ liệu hết hạn theo TTL/lifecycle | Redis key hết TTL, Cassandra cell TTL | Tùy dữ liệu đó là cache hay nguồn có thẩm quyền |
| **Evicted** | Cache loại key do chính sách bộ nhớ | Redis evict key | Không: nguồn có thể vẫn còn |
| **Replica lag** | Bản sao chưa áp dụng phiên bản mới | Secondary vẫn ở version 7 khi nguồn ở 8 | Không |
| **Projection lag** | Read model chưa xử lý sự kiện mới | Cassandra bảng đọc thiếu đơn vừa tạo | Không |
| **Read filtered** | Query/ACL/status filter không chọn bản ghi | Lọc `deleted=false` hoặc sai tenant | Không, nếu chưa phân biệt lý do filter |
| **Unavailable/timeout** | Không đọc được vì sự cố | Node mất kết nối, quorum thiếu | Không |

**Không tìm thấy** là một **kết quả quan sát của truy vấn**, không tự động là sự thật toàn cục, vĩnh viễn về vòng đời thực thể. Ngay cả khi một lần đọc có thẩm quyền trả vắng mặt, một request khác vẫn có thể tạo thực thể sau thời điểm đó.

### 2.2. Ba tầng cần nêu rõ trong báo cáo lỗi

- **Source truth:** nơi bảo vệ bản ghi và bất biến nghiệp vụ; ví dụ MongoDB collection đơn hàng.
- **Replica/copy:** các node cùng tham gia lưu một dữ liệu trong một database cluster.
- **Derived read model:** cache Redis, bảng Cassandra, đồ thị Neo4j hoặc search index được đồng bộ từ nguồn.

Một secondary MongoDB và một Redis cache đều có thể trả dữ liệu cũ, nhưng **không có cùng cơ chế bảo đảm tính nhất quán**. Write concern của MongoDB không điều khiển tốc độ consumer cập nhật Redis, và `WAIT` của Redis cũng không khiến Cassandra hay Neo4j bắt kịp.

### 2.3. Không đánh đồng field vắng mặt và bản ghi vắng mặt

Hai trường hợp khác nhau:

~~~json
{"orderId":"o-117","note":null}
~~~

~~~text
Query orderId=o-117 -> 0 records
~~~

Trong MongoDB, `note` có thể **thiếu**, **có giá trị BSON null** hoặc **có giá trị khác**. Trong Cassandra và Neo4j, “null” có thể mang semantics xóa/vắng giá trị. Nhưng đó là tình trạng **một thuộc tính**, không nhất thiết nói thực thể `o-117` đã bị xóa.

Để kiểm tra vòng đời, cần định nghĩa riêng **khóa thực thể**, **trạng thái xóa** và **ngữ nghĩa trả về của query**.

## 3. Hai dòng thời gian đối xứng: tạo mới và xóa

### 3.1. Tạo mới: dữ liệu tồn tại ở nguồn nhưng bản sao chưa thấy

~~~mermaid
sequenceDiagram
    participant C as Java client
    participant P as Nguồn/primary
    participant R as Replica chậm
    C->>P: CREATE order o-117
    P->>P: Ghi, áp dụng điều kiện ACK
    P-->>C: Success (theo write concern)
    C->>R: GET order o-117
    R-->>C: Không tìm thấy
    Note over C,R: Vắng mặt tại R không chứng minh nguồn chưa có
    P-->>R: Replica nhận và áp dụng thay đổi
    C->>R: GET order o-117
    R-->>C: Order tồn tại
~~~

Một ứng dụng sai có thể thấy lần đọc đầu “không có đơn” rồi **tạo lại đơn bằng ID mới**, dẫn đến hai thực thể. Một ứng dụng đúng giữ **ID/idempotency key ổn định** và đọc nguồn hoặc chờ replica theo cơ chế được hỗ trợ trước khi quyết định thử lại.

### 3.2. Xóa: nguồn đã xóa nhưng bản sao vẫn trả bản cũ

~~~mermaid
sequenceDiagram
    participant A as Java API
    participant P as Nguồn/primary
    participant R as Replica chậm
    A->>P: DELETE order o-117
    P->>P: Áp dụng xóa, ACK theo chính sách
    P-->>A: Success
    A->>R: GET order o-117
    R-->>A: Trả bản cũ
    Note over A,R: Có dữ liệu tại replica không chứng minh dữ liệu còn hợp lệ
    P-->>R: Replica áp dụng xóa
    A->>R: GET order o-117
    R-->>A: Không tìm thấy
~~~

Điều này quan trọng đối với dữ liệu nhạy cảm: người dùng đã bị thu hồi quyền nhưng cache hoặc replica còn giữ quyền cũ, hay đơn đã bị hủy nhưng một bảng đọc vẫn hiển thị như có thể giao hàng.

### 3.3. Vì sao “đợi vài giây” không phải hợp đồng nhất quán?

Độ trễ đồng bộ phụ thuộc:

- Băng thông, độ trễ mạng, phân vùng mạng và vị trí datacenter.
- Tải trên primary/replica, queue consumer và tiến độ apply.
- Chính sách read/write consistency, routing, timeout và failover.
- Trạng thái index, TTL, background jobs, compaction và repair.
- Lỗi sự kiện, retry, poison messages hoặc một consumer đã dừng.

Một `Thread.sleep(1000)` chỉ làm tăng thời gian; nó **không chứng minh** replica đã bắt kịp. Với yêu cầu cần biết một phiên bản cụ thể đã hiện diện, nên dùng **session/bookmark/version check, watermark hoặc đường đọc đủ bảo đảm** theo công nghệ thật.

## 4. Xác nhận ghi khác xác nhận mọi bản sao đã hội tụ

### 4.1. Nhận ACK ở quorum không đồng nghĩa tất cả node mới

Giả sử một bản ghi có ba replica:

~~~text
                 Replica A      Replica B      Replica C
Trước ghi:       version=7      version=7      version=7
Sau ghi bước 1:  version=8      version=7      version=7
Sau ghi bước 2:  version=8      version=8      version=7
Sau ghi bước 3:  version=8      version=8      version=8
~~~

Nếu hợp đồng ghi chỉ yêu cầu **hai trong ba** replica xác nhận, client có thể nhận ACK ở bước 2. Replica C vẫn ở version 7. Không thể chỉ dựa trên ACK đó để coi C đã sẵn sàng phục vụ read-your-writes.

Một số database có cơ chế quorum, một số có primary–secondary, một số có đồng thuận cho các loại transaction. **Không gán cùng semantics cho một từ “majority” ở mọi engine.**

### 4.2. Read concern, read preference và consistency level phải đi cùng nhau

| Câu hỏi | Điều cần thiết kế |
| --- | --- |
| “Lệnh ghi đã được node nào xác nhận?” | Write concern/consistency level |
| “Lệnh đã có độ bền theo phạm vi lỗi nào?” | Journal, persistence, commit semantics, quorum và backup |
| “Một lần đọc có thể vào node nào?” | Read preference, routing và topology |
| “Đọc thấy phiên bản nào?” | Read concern, read CL, causal token/bookmark, version |
| “Cache đã làm mới chưa?” | Invalidation/update event, watermark, TTL, retry |
| “Bản sao mới hơn bản khác?” | Replica lag, replication offset, applied version |

**Durability** là khả năng dữ liệu tồn tại sau các loại sự cố đã được thiết kế bảo vệ; **freshness/visibility** là mức mới của dữ liệu khi đọc. Một dữ liệu đã được ghi bền không tự xuất hiện tức thời trên mọi read model.

### 4.3. R + W lớn hơn RF: hữu ích nhưng không phải định lý áp dụng mọi nơi

Với hệ quorum-style như Cassandra, công thức trực giác:

\[
R + W > RF
\]

cho biết các tập replica được dùng cho một phép đọc và một phép ghi có giao nhau khi cùng xét đúng phạm vi và điều kiện. Nhưng:

- Giao nhau không tự tạo **linearizability** cho mọi cập nhật có tranh chấp.
- Timestamp, các bản ghi đồng thời, read reconciliation, repair và topology ảnh hưởng kết quả cụ thể.
- Không áp công thức trực tiếp lên Redis primary–replica hay một projection được đồng bộ bằng event.
- Một read từ cache ngoài database không được tính vào `R` trong công thức.

Phải xác định **nguồn nào**, **partition nào**, **datacenter nào** và **loại thao tác nào** đang được đo.

## 5. Xóa logic, xóa vật lý, TTL và tombstone

### 5.1. Xóa logic (*soft delete*)

Nguồn vẫn giữ một bản ghi mang trạng thái đã xóa:

~~~json
{
  "orderId": "o-117",
  "tenantId": "shop-a",
  "status": "DELETED",
  "deletedAt": "2026-11-29T09:00:00Z",
  "version": 12
}
~~~

Ưu điểm:

- Có bằng chứng rõ **thực thể đã tồn tại và đã được xóa**, khác với chưa từng tồn tại.
- Consumer đến muộn có thể đối chiếu `version=12` với bản cũ `version=11`.
- Hỗ trợ thời gian lưu giữ, audit, khôi phục có kiểm soát và phòng chống một event cũ “tạo lại” entity.

Đánh đổi:

- Query phải lọc `deletedAt == null` hoặc `status != DELETED` theo hợp đồng.
- Index, uniqueness và danh sách phân trang cần xử lý bản ghi đã xóa.
- Việc lưu metadata của đối tượng đã xóa phải tuân thủ retention, quyền riêng tư và chính sách xóa dữ liệu.

**Soft delete không thay thế nghĩa vụ xóa thật** khi có yêu cầu pháp lý hoặc chính sách dữ liệu. Có thể giữ **tombstone tối thiểu, không chứa dữ liệu nhạy cảm** trong một thời gian phù hợp rồi dọn khi đủ điều kiện.

### 5.2. Xóa vật lý (*hard delete*)

Khi database thật sự xóa một document/row/node hoặc key, đường đọc có thể trả không có dữ liệu. Tuy nhiên:

1. Replica khác có thể chưa áp dụng thao tác xóa.
2. Backup/snapshot có thể vẫn chứa dữ liệu theo chính sách retention.
3. Projection/caches có thể còn bản cũ.
4. Một event đến sai thứ tự có thể tạo lại representation cũ nếu không có version/tombstone chống lại.

**Không còn trên primary** là một quan sát hữu ích, nhưng chưa chứng minh không còn ở mọi bản sao và bản sao lưu.

### 5.3. TTL không phải một mốc xóa đồng bộ tuyệt đối

**TTL (time to live)** chỉ ra thời hạn tồn tại hoặc hạn sử dụng dữ liệu, nhưng cách thực thi khác nhau:

- Redis xử lý expiration theo cơ chế của key và có thể xóa do eviction riêng.
- MongoDB TTL index có background process xóa document; thời điểm xóa vật lý **không bảo đảm xảy ra đúng mili giây hết hạn**.
- Cassandra TTL khiến các giá trị hết hạn không còn được coi là live và có thể tạo tombstone/ảnh hưởng compaction.
- Neo4j không có một TTL property mặc định tương đương cho mọi node trong core Cypher; cần job/lifecycle logic nếu nghiệp vụ yêu cầu.

Phải phân biệt **đã quá hạn để phục vụ nghiệp vụ** với **đã dọn vật lý khỏi mọi nơi lưu trữ**.

### 5.4. Tombstone là bằng chứng xóa, không chỉ rác cần dọn

Tombstone có thể được dùng để bảo đảm những replica nhận dữ liệu chậm biết rằng một giá trị trước đây đã bị xóa. Ở hệ có mô hình replication và reconciliation kiểu Cassandra, xóa quá sớm thông tin tombstone khi một replica chưa bắt kịp có thể dẫn đến **resurrection (zombie data)** trong những điều kiện lỗi/repair nhất định.

Ở tầng ứng dụng, event:

~~~json
{
  "eventId": "evt-902",
  "tenantId": "shop-a",
  "entityId": "o-117",
  "entityVersion": 12,
  "eventType": "OrderDeleted"
}
~~~

có thể là một dạng **logical tombstone** cho read model. Consumer không nên xóa hết thông tin `entityVersion` nếu vẫn có khả năng nhận event `OrderCreated`/`OrderUpdated` version 11 đến muộn.

## 6. MongoDB: document bị xóa khác secondary chưa bắt kịp

### 6.1. Tạo mới với majority write concern

Giả sử MongoDB là nguồn có thẩm quyền của đơn hàng. Ứng dụng có thể chọn `w:"majority"` khi ghi:

~~~javascript
db.orders.insertOne(
  {
    _id: "o-117",
    tenantId: "shop-a",
    status: "NEW",
    version: NumberLong(1)
  },
  { writeConcern: { w: "majority", wtimeout: 5000 } }
);
~~~

Một ACK majority **không** chứng minh tất cả secondary đã apply bản ghi. Nếu đọc qua `readPreference: secondary`, một secondary trễ có thể chưa có document. `wtimeout` cũng có thể khiến client không biết liệu ghi đã được primary áp dụng nhưng chưa đạt điều kiện ACK hay chưa.

Trong production, hãy cấu hình write concern theo API/driver và phiên bản deployment thực tế. Nếu chỉ cần ví dụ MongoDB Java Sync Driver:

~~~java
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import org.bson.Document;

final class MongoAuthoritativeOrders {
    private final MongoCollection<Document> orders;

    MongoAuthoritativeOrders(MongoCollection<Document> collection) {
        this.orders = collection.withWriteConcern(WriteConcern.MAJORITY);
    }

    void create(String tenant, String id) {
        orders.insertOne(new Document("_id", id)
                .append("tenantId", tenant)
                .append("status", "NEW")
                .append("version", 1L));
    }
}
~~~

Ví dụ không xử lý unique conflict/idempotency; trong triển khai thật cần **ID ổn định** và translator để phân loại trường hợp insert bị lặp hoặc timeout kết quả chưa rõ. `WriteConcern.MAJORITY` cũng không có nghĩa dữ liệu đã được ghi sang Redis.

### 6.2. Query `find()` không trả document: thiếu ở đâu?

Hai query có thể cho kết quả khác nhau trong một khoảng ngắn:

~~~javascript
// Câu 1: đọc primary với chính sách phù hợp.
db.orders.findOne({ _id: "o-117", tenantId: "shop-a" });

// Câu 2: cùng filter nhưng client được cấu hình đọc secondary.
// Có thể trả null nếu secondary chưa áp dụng bản ghi.
~~~

`readPreference` quyết định nơi được ưu tiên đọc; `readConcern` quyết định loại dữ liệu được phép quan sát theo semantics MongoDB. **`readConcern: "majority"` trên một secondary không tự chứng minh đó là phiên bản mới nhất theo thời gian thực**, và cũng không đồng nghĩa mọi secondary đã bắt kịp.

Để đảm bảo **read-your-writes**, cần xây đúng đường đọc: có thể đọc nguồn/primary với mức concern phù hợp hoặc dùng causal session cho chuỗi thao tác có các điều kiện được hỗ trợ. Một session nhân quả có thể khiến thao tác đọc đợi node đáp ứng tiến độ yêu cầu, thay vì trả ngay một bản cũ.

### 6.3. Soft delete để giữ bằng chứng phiên bản

Một thao tác có điều kiện trên một document:

~~~javascript
db.orders.updateOne(
  {
    _id: "o-117",
    tenantId: "shop-a",
    version: NumberLong(11),
    deletedAt: { $exists: false }
  },
  {
    $set: {
      status: "DELETED",
      deletedAt: ISODate("2026-11-29T09:00:00Z")
    },
    $inc: { version: NumberLong(1) }
  }
);
~~~

MongoDB update một document là thao tác nguyên tử theo semantics engine; filter version giúp ngăn xóa dựa trên snapshot cũ. Nếu `matchedCount=0`, có thể entity không tồn tại, đã bị xóa, sai tenant hoặc stale version. Cần đọc/đối soát có kiểm soát thay vì trả 404 mù quáng.

Khi API chỉ trả đơn đang hoạt động:

~~~javascript
db.orders.findOne({
  _id: "o-117",
  tenantId: "shop-a",
  deletedAt: { $exists: false }
});
~~~

Không có kết quả sau query này **không đủ** phân biệt “chưa từng có” với “đã soft delete”: filter cố ý che đối tượng đã xóa. Nếu API cần phân biệt (ví dụ 404 và 410), phải làm thêm bước tra metadata từ nguồn được phép đọc theo chính sách bảo mật.

### 6.4. Xóa cứng và TTL

~~~javascript
db.orders.deleteOne({ _id: "o-117", tenantId: "shop-a" });
~~~

Khi xóa cứng và không giữ tombstone, việc phân biệt “chưa từng tồn tại” với “đã xóa” có thể không còn khả thi nếu không có audit log/record lifecycle riêng. Secondary chưa áp dụng xóa vẫn có thể trả document cũ theo read routing.

Một collection dành cho dữ liệu tạm có thể dùng TTL index:

~~~javascript
db.temporaryTokens.createIndex(
  { expiresAt: 1 },
  { expireAfterSeconds: 0 }
);
~~~

Token đã quá thời hạn **phải bị từ chối bởi kiểm tra nghiệp vụ theo `expiresAt`**, kể cả nếu TTL worker chưa xóa document vật lý. Không dựa vào một TTL cleanup bất đồng bộ để quyết định token còn hợp lệ.

### 6.5. Change stream và mô hình đọc ngoài cluster

Nếu Redis/Cassandra/Neo4j được cập nhật từ MongoDB change stream hoặc outbox:

- Một write ACK trong MongoDB chưa có nghĩa consumer đã đọc event.
- Consumer có thể ngắt kết nối, replay event hoặc cần khôi phục token/tiến độ.
- Event tạo và event xóa phải có thứ tự/phiên bản có thể kiểm tra.
- Nếu resume không còn khả thi do cửa sổ lịch sử hoặc sự cố khác, cần **rebuild** và đối soát read model, không đơn giản bỏ qua sự kiện cũ.

Replication nội bộ MongoDB và cập nhật projection liên database là **hai kênh khác nhau**, phải đo lag riêng.

## 7. Redis: key không có không đồng nghĩa đối tượng đã biến mất

### 7.1. `GET nil`, TTL và eviction

~~~redis
GET order:shop-a:o-117
TTL order:shop-a:o-117
~~~

Với Redis string key:

- `GET` trả **nil** nếu key không có tại nơi đọc.
- `TTL` trả `-2` khi key không tồn tại theo quan sát hiện tại.
- `TTL` trả `-1` nếu key đang tồn tại nhưng không được gắn thời gian hết hạn.
- `TTL` trả số giây TTL còn lại đối với key có thời hạn.

**Quan trọng:** `GET` rồi `TTL` là hai lệnh có thể quan sát hai thời điểm khác nhau nếu key bị xóa, hết hạn hoặc được thay giữa chừng. Bộ đôi kết quả này **không đủ** để xác định nguyên nhân vắng mặt.

Một key không tồn tại có thể do:

1. Chưa từng được cache.
2. Cache vừa khởi động lại/chưa warm.
3. Key đã hết TTL.
4. Bị evict vì `maxmemory` policy.
5. Đã được chủ động `DEL`/`UNLINK` sau sự kiện xóa.
6. Đang đọc replica chưa nhận `SET`.
7. Prefix/key namespace do ứng dụng dựng sai.

Nếu Redis chỉ là cache, câu trả lời đúng sau `GET nil` thường là **cache miss, tìm nguồn có thẩm quyền**, chứ không phải HTTP 404 ngay.

### 7.2. Khi xóa key trên primary, replica vẫn có thể trả bản cũ

~~~redis
DEL order:shop-a:o-117
~~~

Primary xử lý lệnh xóa theo semantics Redis. Replica chưa bắt kịp luồng replication có thể vẫn chứa giá trị cũ. Nếu client đọc replica vì tối ưu hiệu năng, sau khi `DEL` thành công có thể vẫn thấy bản cũ trong một khoảng thời gian.

Redis replication thường bất đồng bộ. `WAIT` có thể giúp chờ một số replica báo đã nhận các thay đổi trên connection liên quan:

~~~redis
DEL order:shop-a:o-117
WAIT 1 1000
~~~

Kết quả `WAIT` là số replica xác nhận theo cơ chế replication, có thể ít hơn số yêu cầu nếu hết thời gian. Nó **không biến Redis thành hệ thống nhất quán mạnh**, không bảo đảm fsync bền vững trên mọi node, cũng không đảm bảo một read sau đó sẽ được định tuyến tới đúng replica đã ACK.

### 7.3. Cache âm (*negative cache*) và rủi ro “không có dữ liệu” giả

Khi nguồn không tìm thấy bản ghi, ứng dụng đôi khi lưu một sentinel để không liên tục gọi nguồn:

~~~json
{
  "schemaVersion": 1,
  "kind": "NOT_FOUND",
  "checkedAt": "2026-11-29T09:00:00Z"
}
~~~

Negative cache **khác** Redis key không tồn tại. Nếu không phân biệt, một cache miss có thể bị hiểu thành một kết luận “đơn thật sự không tồn tại”.

Rủi ro: người dùng tạo đơn vài giây sau khi negative cache được ghi. Sentinel vẫn tồn tại tới khi hết TTL, khiến API tiếp tục trả not found dù nguồn đã có đơn.

Biện pháp:

- TTL negative cache ngắn, phù hợp mức chấp nhận dữ liệu cũ.
- Vô hiệu hóa sentinel khi nguồn tạo mới hoặc khôi phục đối tượng.
- Với tác vụ quan trọng, bỏ qua negative cache và đọc nguồn.
- Nếu có version/watermark đáng tin cậy, chỉ dùng negative cache khi nó thỏa độ mới được yêu cầu.
- Đừng giữ thông tin nhận dạng nhạy cảm trong key/sentinel ngoài chính sách lưu trữ.

### 7.4. Java: phân biệt cache miss và source not found

Ví dụ một service với port độc lập driver:

~~~java
import java.util.Optional;

record TenantId(String value) {}
record OrderId(String value) {}
record OrderView(String id, String status, long version) {}

interface OrderCache {
    Optional<OrderView> get(TenantId tenant, OrderId id);
    void put(TenantId tenant, OrderView order);
}

interface AuthoritativeOrders {
    Optional<OrderView> findActive(TenantId tenant, OrderId id);
}

final class OrderReader {
    private final OrderCache cache;
    private final AuthoritativeOrders source;

    OrderReader(OrderCache cache, AuthoritativeOrders source) {
        this.cache = cache;
        this.source = source;
    }

    Optional<OrderView> read(
            TenantId tenant, OrderId id, boolean requireFresh) {
        if (!requireFresh) {
            try {
                Optional<OrderView> cached = cache.get(tenant, id);
                if (cached.isPresent()) {
                    return cached;
                }
            } catch (CacheAccessException ex) {
                // Ghi metric/cảnh báo và fallback khi cache là phụ trợ.
            }
        }

        Optional<OrderView> actual = source.findActive(tenant, id);
        if (actual.isPresent()) {
            try {
                cache.put(tenant, actual.get());
            } catch (CacheAccessException ex) {
                // Đọc nguồn đã thành công; cache lỗi không che kết quả.
            }
        }
        return actual;
    }
}

final class CacheAccessException extends RuntimeException {
    CacheAccessException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

Ví dụ đặt chính sách “fresh” ở phía use case. **`requireFresh=true` chỉ có ý nghĩa nếu implementation của `source.findActive` thật sự sử dụng đường đọc/concern đủ bảo đảm.** Nếu source method cũng đọc một secondary trễ, cờ này chỉ là tên gọi, không chứng minh độ mới.

Code đơn giản hóa không xử lý **race khi fill cache**: một read cũ có thể được cache sau khi một write mới vừa invalidated. Trong sản xuất nên dùng version/generation, conditional cache write hoặc cơ chế làm mới có kiểm soát để không đưa payload cũ trở lại.

## 8. Cassandra: tombstone, TTL và replica chưa đồng bộ

### 8.1. Một lần SELECT trả không có row chứng minh điều gì?

Giả sử một bảng:

~~~sql
CREATE TABLE order_state_by_id (
    tenant_id text,
    order_id uuid,
    status text,
    version bigint,
    deleted boolean,
    PRIMARY KEY ((tenant_id, order_id))
);
~~~

Truy vấn:

~~~sql
SELECT status, version, deleted
FROM order_state_by_id
WHERE tenant_id = ? AND order_id = ?;
~~~

Nếu query ở consistency level `ONE` trả không có row, một replica được chọn có thể chưa nhận ghi tạo bản ghi. Ngược lại, khi xóa, một replica chưa nhận tombstone có thể vẫn lưu giá trị cũ và trả về record.

Cần xét **RF, topology, consistency level đọc/ghi, replica health, repair** và loại thao tác. `LOCAL_QUORUM` thường tăng số replica cần tham gia so với `ONE`, nhưng không tự bảo đảm một read ngoài đúng phạm vi consistency có thể thấy bản mới ngay; và không chứng minh projection ngoài Cassandra đã cập nhật.

### 8.2. Cassandra xóa bằng tombstone

~~~sql
DELETE FROM order_state_by_id
WHERE tenant_id = 'shop-a'
  AND order_id = 550e8400-e29b-41d4-a716-446655440000;
~~~

Trong Cassandra, xóa thường tạo **tombstone** thay vì ngay lập tức loại mọi dữ liệu khỏi mọi SSTable và mọi replica. Tombstone là tín hiệu để các bản sao biết rằng những giá trị cũ đã bị xóa. Sau đó, quá trình compaction và chính sách retention quyết định khi nào dữ liệu/tombstone được dọn vật lý.

Một sequence có thể là:

~~~text
Replica A: nhận ghi version 7; sau đó nhận DELETE (tombstone).
Replica B: nhận ghi version 7; chưa nhận DELETE vì mất mạng.
Replica C: nhận ghi version 7; nhận DELETE.

Nếu B trở lại rất muộn, cơ chế repair/reconciliation
phải giúp B biết xóa đã xảy ra.
~~~

Nếu hệ dọn tombstone quá sớm trong khi có replica chứa giá trị cũ chưa được sửa, dữ liệu cũ có nguy cơ **xuất hiện trở lại** trong các điều kiện nhất định. Đây là lý do không thể coi tombstone là dữ liệu rác có thể xóa ngay mà không đánh giá tình trạng replica/repair.

### 8.3. `gc_grace_seconds` và repair

`gc_grace_seconds` là một phần chính sách liên quan đến khoảng thời gian tombstone cần được giữ trước khi đủ điều kiện dọn trong compaction. Nhưng **đến hạn grace không đồng nghĩa tombstone sẽ lập tức bị xóa**, cũng không bảo đảm rằng cluster đã repair đầy đủ.

Cần:

- Hiểu phiên bản Cassandra và chiến lược compaction đang dùng.
- Bảo đảm lịch repair/anti-entropy thích hợp với khoảng grace và tình trạng node.
- Theo dõi các replica bị ngắt lâu, quá trình rebuild và các rủi ro dữ liệu cũ.
- Không đặt `gc_grace_seconds=0` một cách máy móc chỉ để giảm tombstone nếu chưa kiểm tra các điều kiện an toàn đặc thù của workload/topology.
- Theo dõi tombstone scan, đọc chậm, compaction và lượng dữ liệu xóa có TTL.

**TTL trong Cassandra** có thể tạo tombstone khi dữ liệu hết thời hạn. Một field/row không còn thấy khi đọc không đồng nghĩa ngay lập tức đã được loại vật lý khỏi tất cả SSTable hoặc mọi replica.

### 8.4. Trạng thái xóa logic cần được mô hình hóa nếu nghiệp vụ cần phân biệt

Một bảng CQL đã hard delete row không tự còn thông tin “vì sao không có row”. Nếu cần bảo toàn lifecycle cho projection và client, có thể **giữ row trạng thái**:

~~~sql
UPDATE order_state_by_id
SET deleted = true,
    status = 'DELETED',
    version = 12
WHERE tenant_id = 'shop-a'
  AND order_id = 550e8400-e29b-41d4-a716-446655440000
IF version = 11;
~~~

Lệnh điều kiện sử dụng **LWT** để bảo vệ version của row, có chi phí khác regular update. `[applied]=false` nghĩa điều kiện không đạt; timeout thì **kết quả chưa rõ**, không tự coi là false.

Nhờ giữ `deleted=true, version=12`, consumer có thể phân biệt một row `DELETED` đã được materialize với chưa có row do chưa xử lý event. Nhưng nếu phải xóa thực sự dữ liệu nhạy cảm, cần phân tách metadata tombstone tối thiểu khỏi payload cá nhân và xây retention phù hợp.

### 8.5. Java Driver 4: đọc có consistency level tường minh

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.Optional;
import java.util.UUID;

final class CassandraOrderStateReader {
    private final CqlSession session;
    private final PreparedStatement query;

    CassandraOrderStateReader(CqlSession session) {
        this.session = session;
        this.query = session.prepare("""
            SELECT status, version, deleted
            FROM order_state_by_id
            WHERE tenant_id = ? AND order_id = ?
            """);
    }

    Optional<Row> load(String tenantId, UUID orderId) {
        BoundStatement statement = query.bind(tenantId, orderId)
                .setConsistencyLevel(
                        DefaultConsistencyLevel.LOCAL_QUORUM);
        return Optional.ofNullable(session.execute(statement).one());
    }
}
~~~

Đây là minh họa đọc một partition với Java Driver 4. `Row` phải được **map thành kiểu miền** ở adapter thực tế. `Optional.empty()` chỉ có nghĩa query ở mức `LOCAL_QUORUM` theo cấu hình đã không trả row; nó không tự chứng minh bản ghi chưa từng tồn tại, cũng không cung cấp bằng chứng mọi projection ở hệ khác đã hội tụ.

Khi đọc `deleted`, cần kiểm tra `row.isNull("deleted")` trước nếu schema cho phép thiếu cột; không dùng primitive boolean và tự coi thiếu cột là false. Cũng cần kiểm tra RF trong datacenter đủ hỗ trợ `LOCAL_QUORUM`.

### 8.6. Đặc biệt chú ý dữ liệu “sống lại”

Hai loại “resurrection” cần phân biệt:

1. **Resurrection ở storage:** bản ghi cũ quay lại do tình trạng tombstone/replica/repair không được quản lý đúng.
2. **Resurrection ở application projection:** consumer nhận sự kiện `UPDATED(version=11)` sau `DELETED(version=12)` và ghi lại object cũ vì không kiểm tra version.

Loại thứ nhất là vấn đề vận hành và thuật toán lưu trữ; loại thứ hai có thể xảy ra **ngay cả khi Cassandra replication hoạt động đúng** nếu read model được cập nhật bằng event theo cách sai.

## 9. Neo4j: không thấy node và thiếu quan hệ là hai chuyện khác

### 9.1. Node có tồn tại nhưng đường duyệt không khớp

Giả sử một đơn có node `Order` và tùy chọn quan hệ vận chuyển:

~~~cypher
MATCH (o:Order {tenantId: $tenantId, uid: $orderId})
MATCH (o)-[:HAS_SHIPMENT]->(s:Shipment)
RETURN o.uid AS orderId, s.uid AS shipmentId;
~~~

Query trả 0 record có thể vì:

- Node `Order` không tồn tại tại nơi đọc.
- Node `Order` tồn tại nhưng **chưa có quan hệ `HAS_SHIPMENT`**.
- Quan hệ đã bị xóa.
- Đường đọc chưa bắt kịp transaction tạo node/quan hệ.
- Điều kiện tenant hoặc property không khớp.

Do đó, **không có kết quả từ một pattern nhiều quan hệ không đủ để kết luận node nguồn đã bị xóa**.

Để phân biệt thiếu quan hệ với thiếu node:

~~~cypher
MATCH (o:Order {tenantId: $tenantId, uid: $orderId})
OPTIONAL MATCH (o)-[:HAS_SHIPMENT]->(s:Shipment)
RETURN o.uid AS orderId,
       s.uid AS shipmentId;
~~~

Nếu `Order` tồn tại nhưng chưa có Shipment, bản ghi có `orderId` và `shipmentId=null` có thể là kết quả hợp lệ. Nếu có nhiều Shipment, kết quả có thể có nhiều record; port Java phải diễn đạt cardinality đúng.

### 9.2. Soft delete và hard delete trong graph

Ghi trạng thái xóa logic:

~~~cypher
MATCH (o:Order {tenantId: $tenantId, uid: $orderId})
SET o.deletedAt = datetime(),
    o.lifecycleState = 'DELETED',
    o.version = o.version + 1
RETURN o.uid AS orderId, o.version AS version;
~~~

Ví dụ là thao tác đơn giản; khi có cập nhật đồng thời, cần kiểm tra version và lock/transaction đúng cơ chế để tránh lost update. Đối tượng `Order` vẫn là một node, và một truy vấn lọc `lifecycleState='ACTIVE'` không thấy node **không chứng minh node đã hard delete**.

Xóa vật lý node cùng toàn bộ quan hệ:

~~~cypher
MATCH (o:Order {tenantId: $tenantId, uid: $orderId})
DETACH DELETE o;
~~~

`DETACH DELETE` xóa node và các quan hệ gắn với nó, có thể tạo tác động lớn lên graph. Không dùng thao tác này để giả lập việc chỉ gỡ một quan hệ hoặc xóa một property. Cần tuân thủ quyền xóa, retention/audit và chính sách khôi phục.

### 9.3. Bookmark giúp người đọc đợi transaction liên quan

Trong một Neo4j cluster có routing, session ghi và session đọc có thể được phục vụ bởi những thành viên khác nhau. Nếu reader cần thấy transaction vừa commit, **bookmark** giúp truyền ngữ cảnh nhân quả giữa các session theo semantics của Neo4j Driver.

~~~text
Session WRITE:
  UPDATE Order o-117
  COMMIT -> bookmark B

Session READ sử dụng B:
  yêu cầu nơi đọc đã theo kịp transaction B
  hoặc chờ/timeout theo cấu hình phù hợp
~~~

Bookmark không nói các consumer Redis/Cassandra đã áp dụng sự kiện, cũng không đồng nghĩa “mọi Neo4j node đã đồng bộ”. Nếu đọc không mang ngữ cảnh bookmark và được định tuyến tới thành viên chậm, kết quả có thể cũ theo topology/phiên bản triển khai.

Với API Java dùng Neo4j, một chiến lược là truyền bookmark qua request flow cần read-your-writes, hoặc dùng bookmark manager của driver khi phù hợp. Cần kiểm thử topology, session mode, transaction commit và deadline thực tế; không dùng `Thread.sleep` thay bookmark.

### 9.4. Property `null` không phải node đã xóa

Trong Neo4j, `SET o.note = null` loại bỏ **property `note`** khỏi node theo semantics Cypher. Node `Order` và các quan hệ của nó vẫn tồn tại. Vì vậy:

~~~cypher
MATCH (o:Order {uid: $orderId})
WHERE o.note IS NULL
RETURN o.uid;
~~~

không chứng minh đơn đã bị xóa. Tương tự, `OPTIONAL MATCH` tạo null ở kết quả projection không có nghĩa node/relationship đã bị xóa ở nguồn.

## 10. Mô hình kết quả đọc của Java: `FOUND`, `ABSENT`, `STALE`, `UNKNOWN`

Một adapter trả `Optional<OrderView>` rất đơn giản, nhưng nhiều use case cần nhiều bằng chứng hơn. Khi đọc từ cache hoặc projection, **không có row** và **chưa kịp xử lý event** không nên bị gộp.

### 10.1. Thiết kế typed outcome

~~~java
record OrderView(
        String tenantId, String orderId,
        String status, long version) {}

sealed interface OrderLookup
        permits Found, ConfirmedAbsent, NotReady, Unavailable {}

record Found(OrderView value, String source) implements OrderLookup {}

record ConfirmedAbsent(
        String source,
        String explanation) implements OrderLookup {}

record NotReady(
        String source,
        long requiredVersion,
        long observedVersion) implements OrderLookup {}

record Unavailable(String source, String reason)
        implements OrderLookup {}
~~~

Ý nghĩa:

- `Found`: nơi đọc có đối tượng và phiên bản quan sát được; vẫn cần đánh giá có đủ mới cho use case không.
- `ConfirmedAbsent`: hệ **đã thực hiện kiểm tra vắng mặt theo một hợp đồng được chỉ rõ** (nguồn, scope, consistency, trạng thái lifecycle). Không được phát kết quả này chỉ từ một Redis `GET nil`.
- `NotReady`: hệ có **bằng chứng một phiên bản yêu cầu đã tồn tại ở nguồn**, nhưng read model chưa đến phiên bản đó.
- `Unavailable`: không lấy được bằng chứng vì timeout, lỗi node hoặc thiếu quorum.

`ConfirmedAbsent` **không phải lời bảo đảm toàn thời gian** rằng một ID sẽ không bao giờ được tạo. Nó chỉ có giá trị trong phạm vi và thời điểm/điều kiện kiểm tra. `NotReady` cũng chỉ dùng được nếu có version hoặc tiến độ **đáng tin cậy**, không đoán từ việc query trả null.

### 10.2. Khi nào biết projection chưa bắt kịp?

Giả sử source sau tạo trả:

~~~json
{
  "orderId": "o-117",
  "version": 8,
  "operationId": "op-9001"
}
~~~

Một projection hoặc read service có thể theo dõi:

~~~text
requiredVersion(o-117) = 8
materializedVersion(o-117) = 7

=> có bằng chứng projection chưa theo kịp thay đổi này
~~~

Nhưng với bản ghi **chưa từng có trong projection**, không thể lúc nào cũng đọc `materializedVersion(o-117)`; khi đó cần một trong các cơ chế:

- Read model lưu **per-entity version/tombstone** tối thiểu.
- Consumer lưu **watermark** tiến độ xử lý đúng partition/stream liên quan và có thể chứng minh mọi sự kiện trước mốc đã được áp dụng.
- API mang **consistency token** từ write và kiểm tra read model đã đáp ứng token.
- Khi không có bằng chứng, chuyển sang **đọc nguồn** hoặc trả kết quả “chưa xác định”, thay vì đoán `ABSENT`.

Một con số “last event ID” trên toàn hệ không tự là watermark an toàn nếu các partition được xử lý song song và không có thứ tự toàn cục. Watermark phải gắn với **nguồn, partition/stream, điều kiện commit và cách áp dụng event** đã được định nghĩa.

### 10.3. Đường đọc quyết định HTTP response

| Tình huống | Trả lời hợp lý nếu API có hợp đồng tương ứng |
| --- | --- |
| Nguồn xác nhận không có tài nguyên tại thời điểm đọc | `404 Not Found` hoặc `410 Gone` khi trạng thái đã xóa được công bố |
| Cache miss, nguồn vẫn truy cập được | Đọc nguồn, không trả 404 từ cache |
| Read model có version cũ hơn version cần | Đợi trong deadline, fallback đọc nguồn, hoặc trả `202/đang đồng bộ` nếu API là workflow bất đồng bộ |
| Source mất kết nối, không thể chứng minh absent | `503` hoặc lỗi tương ứng, không giả thành 404 |
| Đã soft delete, API chỉ liệt kê active | Lọc khỏi danh sách, nhưng vẫn giữ metadata xóa theo quyền/retention |
| Token đã quá `expiresAt` dù TTL worker chưa dọn | Từ chối token theo thời gian nghiệp vụ |

`202 Accepted` mang ý nghĩa request đã được chấp nhận để xử lý bất đồng bộ; không phải mã mặc định cho mọi replica lag. Cách phản hồi phải được công bố rõ theo API.

### 10.4. Phân biệt lỗi hạ tầng với dữ liệu không tồn tại

Không viết:

~~~java
// Phản ví dụ: mọi exception đều biến thành dữ liệu không tồn tại.
try {
    return repository.findById(id);
} catch (Exception ignored) {
    return java.util.Optional.empty();
}
~~~

Một timeout, lỗi codec, thiếu quorum hoặc query sai phải được phân loại và báo metric. Biến mọi exception thành `Optional.empty()` có thể khiến ứng dụng **tạo trùng**, **xóa nhầm** hoặc **bỏ qua kiểm tra quyền**.

## 11. Ngăn dữ liệu sống lại khi đồng bộ nhiều kho

### 11.1. Event đến trễ và đến sai thứ tự

Nguồn phát ba event:

~~~text
v10: OrderCreated(o-117)
v11: OrderUpdated(o-117, status=PAID)
v12: OrderDeleted(o-117)
~~~

Nếu consumer xử lý theo thứ tự:

~~~text
v10 -> v12 -> v11
~~~

và chỉ làm:

~~~text
on UPDATE: UPSERT object
on DELETE: DELETE object
~~~

thì sau v12, event v11 đến trễ **tạo lại dữ liệu đã xóa**. Đây không phải replica lag bên trong một database mà là **lỗi xử lý thứ tự của application projection**.

### 11.2. Dùng version/tombstone cho consumer idempotent

Một chính sách:

~~~text
apply(event):
  state = projection.get(event.tenantId, event.entityId)

  if state exists and event.version <= state.lastAppliedVersion:
      ignore event  # cũ hoặc đã xử lý

  if event.type == DELETE:
      projection.writeTombstone(
          entityId, lastAppliedVersion=event.version)
  else:
      projection.upsert(
          payload, lastAppliedVersion=event.version)
~~~

**Đây là pseudocode, không phải thuật toán hoàn chỉnh cho mọi event stream.** Phải bảo vệ **atomicity giữa kiểm tra version và cập nhật** bằng transaction/CAS phù hợp. Nếu chỉ đọc `lastAppliedVersion` rồi ghi vô điều kiện trong hai request đồng thời, vẫn có race.

Với event chứa **delta** thay vì snapshot đầy đủ, không thể tùy tiện bỏ qua v11 rồi áp v12 nếu v12 phụ thuộc vào v11. Cần phát hiện **khoảng trống version** (`lastAppliedVersion + 1 < event.version`), đợi event thiếu, replay hoặc rebuild từ nguồn. Nếu event là snapshot độc lập hoàn chỉnh, có thể áp phiên bản mới hơn trực tiếp khi hợp đồng cho phép.

### 11.3. Xóa rồi tạo lại cùng ID: bài toán ABA

~~~text
Generation 1: entity o-117, version 9 -> DELETED version 10
Generation 2: entity o-117 được tạo lại, version 1
Event DELETE generation 1 đến muộn
~~~

Nếu chỉ so version số, `10 > 1` có thể khiến consumer xóa nhầm thực thể mới. Hai phương án:

1. **Không tái sử dụng ID kỹ thuật** cho thực thể mới; tạo ID khác, giữ business key theo chính sách.
2. Dùng **generation/epoch ID** cùng version, hoặc số phiên bản tăng đơn điệu qua toàn bộ vòng đời cùng khóa.

Nếu cho phép recreate cùng business key, tombstone của thế hệ cũ phải được xử lý đúng scope; không được để event cũ ghi đè hoặc xóa thế hệ mới.

### 11.4. Đừng xóa dấu vết trước khi biết không còn event cũ

Một projection có thể giữ tombstone tối thiểu:

~~~json
{
  "tenantId": "shop-a",
  "entityId": "o-117",
  "generation": "gen-8",
  "lastAppliedVersion": 12,
  "deleted": true
}
~~~

Việc dọn tombstone cần gắn với **cửa sổ replay**, consumer lag, backup restore, thời gian retention và khả năng rebuild. Nếu xóa ngay tombstone, event cũ đến sau có thể được xem như lần tạo đầu tiên. Khi có yêu cầu xóa dữ liệu cá nhân, chỉ nên giữ metadata tối thiểu cần cho tính đúng đắn trong thời hạn hợp lệ.

### 11.5. Quy trình đối soát (*reconciliation*)

Ngoài việc xử lý event online, cần một đường khôi phục:

1. Đọc nguồn theo ID hoặc quét theo phạm vi có kiểm soát.
2. Lấy trạng thái lifecycle và version/generation có thẩm quyền.
3. So sánh với Redis/cache, bảng Cassandra hoặc graph Neo4j.
4. Ghi sửa bằng update có điều kiện/idempotent.
5. Ghi log và metric chênh lệch, retry có giới hạn.
6. Sau khi backfill/rebuild, xác minh watermark/cursor và các trường hợp xóa.

Không dựa vào một lần scan Redis/Cassandra/Neo4j để kết luận nguồn đã mất đối tượng. Mục tiêu của reconciliation là **đưa bản sao logic trở lại trạng thái đúng theo nguồn**, không tạo một nguồn sự thật mới từ dữ liệu cũ.

## 12. Tính nhất quán và quyền truy cập trong vòng đời dữ liệu

### 12.1. Thu hồi quyền cần đường đọc đủ mới

Giả sử quyền truy cập tài liệu được ghi nhận ở nguồn với `accessVersion=15` sau khi thu hồi. Redis cache còn `accessVersion=14` và vẫn cho phép truy cập.

Nếu một đường API chỉ kiểm tra cache cũ, người dùng có thể tiếp tục đọc dữ liệu sau khi bị thu hồi. Vì thế:

- Các quyết định bảo mật quan trọng cần **nguồn/đường xác thực đủ mới** hoặc cơ chế revocation đủ mạnh.
- Cache permission cần version, TTL và invalidation có thể giám sát.
- Read-after-revocation phải có tiêu chí độ mới rõ; không tự suy ra từ TTL.
- Không trả thông tin tồn tại của tài nguyên thuộc tenant khác chỉ vì muốn phân biệt `DELETED` với `NOT_FOUND`.

### 12.2. “Không tìm thấy” đôi khi là chính sách che thông tin

Một API có thể cố ý trả `404` cho cả “không tồn tại” và “không có quyền” để tránh làm lộ sự tồn tại của tài nguyên. Quy tắc này thuộc **security contract**, không phải sự thật nội bộ của database.

Trong log bảo mật và domain model, nên giữ phân loại đúng (với quyền truy cập log hạn chế). Không để một truy vấn `tenantId` sai hoặc một error bị bắt bừa phá hủy ý nghĩa nghiệp vụ.

### 12.3. Backup và restore không nằm ngoài vòng đời

Xóa dữ liệu khỏi nguồn không mặc nhiên xóa nó khỏi snapshot backup. Restore từ một backup cũ có thể đưa dữ liệu đã xóa trước đây trở lại nếu không áp lại các deletion event hoặc quy trình đồng bộ vòng đời.

Kế hoạch phục hồi phải trả lời:

- Backup giữ bao lâu và ai có quyền khôi phục?
- Sau restore, hệ xác minh phiên bản/tombstone ở đâu?
- Có cần replay các sự kiện xóa từ thời điểm backup đến hiện tại?
- Dữ liệu nhạy cảm đã xóa có được xuất hiện lại vào môi trường thử nghiệm không?
- Hệ nào là nguồn có thẩm quyền khi backup và projection không trùng nhau?

**Durability** không chỉ là giữ dữ liệu; còn là đảm bảo trạng thái **xóa/thu hồi** được duy trì đúng khi phục hồi.

## 13. Quan sát và kiểm thử: làm sao chứng minh sự khác biệt?

### 13.1. Những chỉ số cần theo dõi

| Nhóm | Chỉ số | Tác dụng |
| --- | --- | --- |
| Replica nội bộ | Replication/apply lag theo node hoặc nhóm | Xác định bản sao nào chưa bắt kịp |
| Độ mới đọc | Requested version vs observed version | Đo stale read theo use case |
| Projection | Consumer lag, watermark, event age | Tách lỗi consumer khỏi replication trong database |
| Xóa | Thời gian từ source delete đến cache/projection delete | Đo độ trễ thu hồi dữ liệu |
| TTL | Expired/evicted keys, TTL worker lag | Hiểu cache miss và dọn vật lý |
| Cassandra | Tombstone scans, compaction, repair status | Phát hiện tombstone/repair rủi ro |
| MongoDB | Write concern timeout, secondary lag, TTL cleanup | Đánh giá ACK, read routing và lifecycle |
| Redis | Replication offset/lag, cache hit/miss, eviction | Tách stale cache và absent |
| Neo4j | Catch-up latency, bookmark wait, transaction errors | Kiểm tra đọc sau ghi theo session |
| Đối soát | Số entity được sửa từ nguồn, mismatch theo version | Phát hiện resurrection và bỏ sót event |

Hạn chế metric labels có cardinality cao như raw order ID, tenant ID, cache key hoặc event payload; sử dụng operation name, backend, error kind và phân loại nhóm phù hợp. Log có correlation ID nhưng phải tránh lộ dữ liệu nhạy cảm.

### 13.2. Ma trận kiểm thử tối thiểu

| Kịch bản | Quan sát dễ nhầm | Bằng chứng cần kiểm tra |
| --- | --- | --- |
| Ghi mới nguồn rồi đọc secondary ngay | Không có row | Source đã ghi; secondary chưa bắt kịp |
| Xóa nguồn rồi đọc secondary chậm | Row vẫn còn | Source đã xóa; secondary lag |
| Redis key hết TTL | GET nil | Nguồn có thể vẫn có entity |
| Redis evict key vì thiếu bộ nhớ | GET nil | Không được trả 404 từ cache |
| Redis negative cache chưa hết TTL, nguồn vừa tạo | NOT_FOUND sentinel | Cần invalidation hoặc đọc nguồn |
| MongoDB TTL document quá hạn nhưng chưa bị dọn | Document còn trong DB | Nghiệp vụ phải kiểm tra `expiresAt` |
| Cassandra DELETE khi một replica offline | Node cũ còn value | Tombstone/repair phải làm hội tụ |
| Cassandra TTL hoặc tombstone đã dọn | Row không thấy | Không đồng nghĩa mọi backup đã xóa |
| Neo4j OPTIONAL MATCH không tìm quan hệ | `relationship=null` | Node gốc có thể vẫn tồn tại |
| Bookmark read đợi replica bắt kịp | Đọc chậm/timeout | Không giả thành entity missing |
| Event UPDATE v11 tới sau DELETE v12 | Object bị tạo lại | Kiểm tra version/generation của consumer |
| Restore từ backup cũ | Entity đã xóa xuất hiện lại | Replay deletion/reconciliation |
| Query filter sai tenant | Không thấy object | Không tiết lộ object thuộc tenant khác |
| Source timeout | Không có kết quả | Trả lỗi nguồn, không tự suy thành not found |

### 13.3. Thử nghiệm có kiểm soát

Trong môi trường test đã được cấp quyền:

1. Tạo một entity với ID ổn định và ghi nhận `version=1`.
2. Giới hạn hoặc làm chậm một replica/consumer, không thay đổi logic ứng dụng.
3. Tạo mới ở nguồn, sau đó đọc từ nguồn và read model; lưu `observedVersion` cùng timestamp.
4. Xóa logic bằng `version=2`, thử đọc từ các đường đang trễ.
5. Đưa replica/consumer hoạt động trở lại; đo **thời gian hội tụ**.
6. Phát lại một update cũ sau deletion để xác nhận tombstone/version ngăn resurrection.
7. Kiểm tra negative cache và TTL, kể cả tình huống tái tạo cùng business key.
8. Gây timeout ở đường đọc và xác nhận API không chuyển lỗi thành 404.

Kiểm thử trên mock chỉ có thể kiểm tra **hợp đồng ứng dụng**; không đủ chứng minh replication, failover, tombstone compaction hoặc bookmark behavior của backend thật. Cần chạy integration/failure test với phiên bản, topology và cấu hình gần môi trường mục tiêu.

### 13.4. SLO cho dữ liệu bị xóa và dữ liệu vừa tạo

Một hợp đồng cụ thể hơn “đồng bộ nhanh”:

~~~text
Nguồn:
  Mọi lệnh xóa quan trọng phải đạt điều kiện ACK được chọn
  hoặc trả trạng thái UNKNOWN kèm operation ID để đối soát.

Read-your-writes:
  Request GET cùng consistency token phải nhìn thấy version yêu cầu
  hoặc trả TIMEOUT/NOT_READY theo hợp đồng.

Projection:
  99% thay đổi lifecycle được materialize trong <= 3 giây.

Thu hồi quyền:
  Không phục vụ quyền đã thu hồi từ cache trễ vượt giới hạn bảo mật.
~~~

Các số liệu là **ví dụ để học cách đặt SLO**, không phải mục tiêu mặc định cho mọi hệ. Phải chọn ngưỡng theo yêu cầu nghiệp vụ, tải thực tế và phạm vi lỗi được chấp nhận. Với hệ quan trọng, cần có **hành vi khi SLO bị vi phạm**, như chuyển sang đọc nguồn, chặn thao tác nhạy cảm hoặc báo “đang đồng bộ”.

## 14. Bài tập tình huống: thiết bị đã bị thu hồi nhưng vẫn xuất hiện

Một hệ thống Java quản lý thiết bị:

- MongoDB là **nguồn hồ sơ** gồm `tenantId`, `deviceId`, `status`, `version`, `deletedAt`.
- Redis cache cấu hình và quyền truy cập thiết bị, TTL 60 giây.
- Cassandra lưu dữ liệu đo theo `tenantId + deviceId + dayBucket` và một bảng đọc thống kê.
- Neo4j mô hình hóa thiết bị thuộc khu vực và nhân viên chịu trách nhiệm.
- Dữ liệu giữa các hệ được đồng bộ qua một event worker.

Một thiết bị `pump-07` được xóa logic tại MongoDB ở `version=19`. Java API trả thành công, nhưng Redis còn cấu hình cũ, Cassandra vẫn hiển thị số liệu, Neo4j vẫn có quan hệ thiết bị–khu vực.

### 14.1. Câu hỏi cần giải

1. `GET` Redis trả payload cũ có chứng minh thiết bị vẫn đang hoạt động không?
2. Nếu Redis trả `nil`, điều đó có chứng minh thiết bị đã bị xóa ở MongoDB không?
3. Nếu một replica MongoDB trả document `status=ACTIVE` sau khi nguồn đã ghi `DELETED`, có nhất thiết là source write bị thất bại không?
4. Với Cassandra, dữ liệu đo lịch sử có phải luôn bị xóa cứng khi hồ sơ thiết bị bị xóa logic không? Ai quyết định retention?
5. Neo4j query `MATCH (d)-[:LOCATED_IN]->(a)` trả không có record, làm sao phân biệt thiếu node và thiếu quan hệ?
6. Nếu event `DeviceUpdated(version=18)` đến sau `DeviceDeleted(version=19)`, consumer nên làm gì?
7. Nếu cần thu hồi quyền điều khiển thiết bị ngay, đọc từ cache Redis có thể trễ 60 giây có đáp ứng được không?
8. Sau khi phục hồi từ backup cũ, làm sao tránh thiết bị đã xóa xuất hiện lại?

### 14.2. Hướng giải

**Câu 1:** không. Redis có thể chứa phiên bản 18 chưa được invalidated. Dùng nguồn/đường đủ mới cho quyết định thiết bị có được phép điều khiển hay không.

**Câu 2:** không. `nil` có thể do cache miss, TTL, eviction, restart hoặc replica lag; truy vấn nguồn có thẩm quyền khi cần kết luận.

**Câu 3:** không nhất thiết. Secondary có thể chưa áp dụng thao tác xóa; cần kiểm tra write concern, read preference và phiên bản quan sát.

**Câu 4:** không mặc định. Số liệu lịch sử có thể được giữ vì yêu cầu kiểm toán, hoặc phải xóa/anonymize vì retention và chính sách dữ liệu. Thiết kế lifecycle của hồ sơ và lịch sử đo **không nhất thiết giống nhau**.

**Câu 5:** query node gốc độc lập hoặc dùng `OPTIONAL MATCH` cho quan hệ; đồng thời xem bookmark/read routing để biết có stale read hay không.

**Câu 6:** không áp lại event cũ; consumer cần kiểm tra `version`/`generation` nguyên tử và giữ tombstone có thời hạn đủ an toàn cho replay.

**Câu 7:** không nên mặc định đáp ứng. Nếu thao tác điều khiển có rủi ro, cần quyết định quyền từ một nguồn hoặc cơ chế revocation có độ mới đủ mạnh, thay vì chỉ TTL của cache.

**Câu 8:** replay deletion events và/hoặc reconciliation từ nguồn lifecycle đúng thời điểm, đối soát version/generation trước khi mở phục vụ; không phát hành dữ liệu từ backup lỗi thời như nguồn cuối cùng.

### 14.3. Phác thảo API Java

Một API đọc dành cho thiết bị:

~~~java
record DeviceVersion(
        String tenantId, String deviceId,
        long generation, long version) {}

enum DeviceLifecycle {
    ACTIVE, DELETED
}

record DeviceSnapshot(
        DeviceVersion identity,
        DeviceLifecycle lifecycle,
        String configJson) {}

interface DeviceAuthoritativePort {
    java.util.Optional<DeviceSnapshot> findById(
            String tenantId, String deviceId);
}

interface DeviceProjectionPort {
    java.util.Optional<DeviceSnapshot> findById(
            String tenantId, String deviceId);
}
~~~

Hợp đồng bổ sung cần nói rõ:

- Đường đọc nào dùng khi UI chỉ cần hiển thị gần thời gian thực.
- Đường đọc nào dùng khi phải quyết định **có cho phép bật/tắt thiết bị**.
- `generation/version` được tạo và kiểm soát tại nguồn nào.
- Cách projection báo **không kịp version** thay vì trả `Optional.empty()`.
- Cách response phân biệt `DELETED`, `ABSENT` và `UNAVAILABLE` theo chính sách bảo mật.

Ở mức triển khai nghiêm ngặt, dùng typed outcome như mục 10 thay vì `Optional` đơn thuần cho những trường hợp cần tách absence, lag và lỗi.

## 15. Checklist khi thiết kế vòng đời dữ liệu phân tán

1. **Định nghĩa nguồn có thẩm quyền** cho mỗi bất biến và loại thực thể.
2. **Phân biệt không tồn tại, soft deleted, hard deleted, expired, evicted và not-yet-replicated** trong tài liệu API.
3. **Không suy diễn từ một cache miss** rằng nguồn không có bản ghi.
4. **Không suy diễn từ một replica cũ** rằng bản ghi đã xóa vẫn hợp lệ.
5. **Chọn đường đọc và mức nhất quán** theo nhu cầu, không chỉ chọn mức ACK ghi.
6. **Giữ ID/operation ID ổn định** để đối soát các lần ghi có kết quả chưa rõ.
7. **Có version/generation hoặc token phù hợp** nếu cần xác nhận dữ liệu đã bắt kịp.
8. **Giữ tombstone/lifecycle metadata có kiểm soát** để ngăn event cũ tạo lại dữ liệu đã xóa.
9. **Đừng dùng TTL làm điều kiện duy nhất** cho tính hợp lệ bảo mật hoặc mốc xóa chính xác.
10. **Tách replication lag nội bộ khỏi projection lag** do event/consumer.
11. **Áp update consumer bằng CAS/transaction**, không chỉ kiểm tra version trước rồi ghi vô điều kiện.
12. **Cân nhắc retention, backup, audit và xóa dữ liệu nhạy cảm** khi chọn soft/hard delete.
13. **Kiểm thử tạo/xóa với replica chậm**, retry, event đảo thứ tự, backup restore và thay leader.
14. **Theo dõi lag, unknown outcome, cache eviction, tombstone/repair và reconciliation** theo operation.
15. **Khi thiếu bằng chứng, trả UNKNOWN hoặc đọc nguồn**, không che lỗi hạ tầng thành not found.

## Kết luận

**Dữ liệu thật sự không còn tồn tại** và **dữ liệu chưa được đồng bộ đến nơi đang đọc** là hai trạng thái khác nhau, dù cả hai có thể tạo ra `null`, `nil` hoặc kết quả rỗng. Khi tạo mới, bản sao chậm có thể chưa thấy dữ liệu; khi xóa, bản sao chậm có thể vẫn trả dữ liệu đã bị thu hồi. MongoDB cần phối hợp write/read concern và read routing; Redis cần phân biệt cache miss, TTL, eviction và replication lag; Cassandra cần hiểu consistency level, tombstone, repair và vòng đời TTL; Neo4j cần tách node/relationship/property cùng bookmark cho đọc nhân quả. Trong ứng dụng Java, hãy mô tả rõ **nguồn sự thật, phiên bản, trạng thái lifecycle, độ mới cần thiết và cách đối soát**, để không tạo trùng thực thể, không làm sống lại dữ liệu đã xóa và không biến sự cố đồng bộ thành một kết luận sai về sự tồn tại của dữ liệu.
