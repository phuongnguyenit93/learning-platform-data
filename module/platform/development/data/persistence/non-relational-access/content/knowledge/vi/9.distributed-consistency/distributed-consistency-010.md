# Kiểm chứng bảo đảm thực tế theo cấu hình, topology và loại thao tác

Một ứng dụng Java có thể ghi dữ liệu thành công, nhận phản hồi `ACK` từ database, rồi ngay sau đó đọc thấy giá trị cũ hoặc gặp tình huống một thao tác đã được thực hiện nhưng client bị timeout. Điều đó không nhất thiết chứng minh database bị lỗi: bảo đảm quan sát được còn phụ thuộc **loại thao tác**, **cấu hình đọc/ghi**, **topology và quá trình failover**, **phạm vi giao dịch**, cùng **đường truy cập của client**.

Bài học thuộc chương **Nhất quán phân tán** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Trong ứng dụng Java truy cập NoSQL document (MongoDB), key–value (Redis), wide-column (Cassandra) và graph (Neo4j), ta không nên kết luận một hệ “strong” hay “eventual” chỉ dựa trên tên sản phẩm. Bảo đảm cần được diễn đạt thành một **hợp đồng có thể kiểm chứng** trên workload, cấu hình driver/server và các kịch bản lỗi cụ thể.

Sau bài học, người học có thể:

- Phân biệt tính nguyên tử, mức cách ly, độ bền, tính hiển thị và thứ tự thao tác; không gộp tất cả thành một nhãn “nhất quán”.
- Ghi nhận rõ endpoint, read/write concern hoặc consistency level, replica placement, read routing, transaction và retry policy của mỗi truy vấn.
- Thiết kế phép thử có **oracle** để kiểm tra read-after-write, cập nhật đồng thời, failover, timeout và phục hồi.
- Áp dụng kiến thức vào MongoDB, Redis, Cassandra và Neo4j bằng ví dụ Java hoặc truy vấn thực tế.
- Nhận diện giới hạn của việc kiểm thử phân tán: một kịch bản PASS không chứng minh mọi lịch sử thực thi đều an toàn, còn một cấu hình giống tên có thể hoạt động khác khi topology đổi.

## 1. Chuyển phát biểu chung thành hợp đồng có thể đo

Thay vì ghi “đơn hàng được lưu nhất quán”, hãy viết yêu cầu như sau:

> Với đơn `O-17`, sau khi lệnh chuyển trạng thái từ `CREATED` sang `PAID` trả thành công cho client A, một yêu cầu đọc trạng thái từ client B phải thấy `PAID` trong đường đọc đã định nghĩa; hai yêu cầu chuyển trạng thái có điều kiện cùng phiên bản cũ không được đồng thời thành công.

Phát biểu này vẫn cần bổ sung: client B đọc primary hay secondary, có thuộc cùng session không, độ trễ tối đa cho phép là bao lâu, và trường hợp yêu cầu trước trả **timeout** được xử lý ra sao.

| Khía cạnh cần phân biệt | Câu hỏi kiểm chứng | Ví dụ lỗi thường bị hiểu nhầm |
| --- | --- | --- |
| **Atomicity** | Một thao tác có thể áp dụng một phần không? Phạm vi một document, một key, một partition hay nhiều thực thể? | Một document cập nhật nguyên tử nhưng cache bên ngoài chưa cập nhật |
| **Isolation/concurrency** | Hai transaction/chỉnh sửa đồng thời nhìn thấy gì? Có lost update hoặc write skew không? | Cả hai client đọc `version=5` rồi cùng ghi |
| **Visibility/read consistency** | Ghi đã xác nhận có thể được đọc ở đâu, lúc nào và bởi ai? | Read replica chưa nhận bản mới |
| **Durability/failover** | Dữ liệu được xác nhận có tồn tại sau khi node/primary thất bại không? | Bản ghi trên primary cũ chưa được nhân bản đầy đủ |
| **Ordering/causality** | Ghi B phụ thuộc kết quả ghi A thì người đọc có thể thấy B trước A không? | Feed cập nhật trước trạng thái nguồn |
| **Cross-store consistency** | Bản chiếu/cache ở kho khác theo kịp nguồn trong bao lâu? | MongoDB đã cập nhật, Redis vẫn trả giá cũ |
| **Ambiguous outcome** | Khi timeout, có thể xác định server đã thực hiện hay chưa không? | Client retry `INCR` tạo số đếm hai lần |

### Bốn dạng yêu cầu thường gặp

- **Read-your-writes:** client vừa ghi thành công sau đó đọc lại phải thấy thay đổi, theo phạm vi session/đường đọc đã quy định.
- **Monotonic reads:** cùng một tác nhân không nhìn thấy dữ liệu lùi từ phiên bản mới về phiên bản cũ khi đổi node đọc.
- **Causal consistency:** nếu hành động B xảy ra vì đã thấy A, các quan sát tiếp theo cần tôn trọng quan hệ nhân quả đó.
- **Linearizability:** các thao tác quan sát như thể xảy ra nguyên tử tại một điểm giữa lúc gọi và lúc trả lời, theo thứ tự thời gian thực. Đây là yêu cầu mạnh hơn read-your-writes và không tự có ở mọi loại truy vấn.

Các mức này không tự suy ra từ cụm từ “replicated”, “transaction” hay “quorum”. Một cơ chế đảm bảo tính nguyên tử của **một lệnh** có thể không bảo đảm thứ tự quan sát giữa các client hoặc giao dịch giữa hai kho dữ liệu.

## 2. Cấu hình, topology và thao tác phải cùng xuất hiện trong kết luận

Một kết luận có ý nghĩa nên được ghi dưới dạng:

```text
Bảo đảm được kiểm tra:
  Workload: ghi trạng thái đơn có điều kiện version, rồi đọc lại theo ID
  Engine/version: ghi phiên bản chính xác trong hồ sơ thử
  Topology: 3 replica trong 1 vùng; cách chia node/zone đã ghi nhận
  Write path: application -> driver -> node nhận ghi -> replicas
  Read path: application -> driver -> primary hoặc replica được chỉ định
  Setting: read/write concern hoặc consistency level, timeout, retry policy
  Failure: bình thường; ngắt replica; mất leader; network partition
  Oracle: không mất ACKed write; không hai CAS cùng thành công; đọc theo SLO
  Kết quả: pass/fail/inconclusive và log thời điểm/version
```

Tại sao phải đủ ba trục?

1. **Cấu hình:** MongoDB `w:1` khác `w:"majority"`; Cassandra `ONE` khác `LOCAL_QUORUM`; Redis `WAIT` không giống chỉ `SET`; Neo4j bookmark không giống đọc bất kỳ session nào trên follower chưa bắt kịp.
2. **Topology:** một node đơn không có tình huống replica lag; ba node trong cùng datacenter khác hai datacenter; Redis standalone, Sentinel và Cluster có đường failover khác nhau. Cấu hình mạng, placement và số replica quyết định hành vi khi mất node.
3. **Loại thao tác:** đọc theo khóa, cập nhật có điều kiện, tăng counter, transaction nhiều thực thể và tổng hợp số lượng có bảo đảm khác nhau. Một transaction commit thành công không đồng nghĩa một read model trong kho khác đã được cập nhật.

Vì thế, **đổi topology hoặc cấu hình phải được coi là thay đổi hợp đồng vận hành** cho đến khi đường truy cập quan trọng được kiểm tra lại.

### Ma trận ban đầu cho ứng dụng đặt hàng

| Hành động | Bất biến cần giữ | Phạm vi | Mức kiểm chứng tối thiểu |
| --- | --- | --- | --- |
| Tạo đơn có `orderId` cố định | Không tạo hai đơn từ một request idempotent | Một aggregate nguồn | Ghi lặp, mất phản hồi, retry |
| Chuyển `CREATED → PAID` | Không thanh toán/trừ tồn kho hai lần | Aggregate/giao dịch nghiệp vụ | Hai writer đồng thời, CAS, transaction |
| Đọc chi tiết sau ACK | Đọc đúng phiên bản theo đường đọc đã cam kết | Nguồn lưu đơn | Primary/replica, failover và session |
| Hiển thị danh sách/cache | Có thể chậm nhưng không vượt độ trễ đã công bố | Read model/Redis | Lag, out-of-order event, retry |
| Tổng hợp doanh thu | Không mất, không đếm lặp và có mốc chốt | Dữ liệu nguồn + kỳ báo cáo | Dedup, snapshot, reconciliation |
| Gợi ý quan hệ mua kèm | Chấp nhận cập nhật đến chậm | Graph projection | Bookmark nếu cần causal; độ trễ đồng bộ ngoài graph |

Không phải mọi truy vấn đều phải trả giá cho mức bảo đảm mạnh nhất. Mục tiêu là **dùng bảo đảm phù hợp với rủi ro nghiệp vụ và chứng minh nó trên đường đọc/ghi được triển khai thật**.

## 3. MongoDB: read concern, write concern, routing và transaction

Một cấu hình MongoDB replica set có nhiều lựa chọn kết hợp:

| Tùy chọn | Ý nghĩa thực tế | Điều chưa được tự bảo đảm |
| --- | --- | --- |
| `w:1` | Primary xác nhận ghi theo điều kiện của write concern này | Ghi đã ACK có thể bị rollback sau election trong một số kịch bản |
| `w:"majority"` | Ghi được đa số thành viên dữ liệu của replica set xác nhận theo semantics cấu hình | Không có nghĩa mọi secondary đã bắt kịp hoặc mọi read ở secondary sẽ thấy ngay |
| `readConcern: "local"` | Đọc dữ liệu cục bộ từ node được chọn | Dữ liệu nhìn thấy có thể chưa majority-committed; không mặc nhiên là snapshot ổn định |
| `readConcern: "majority"` | Đọc dữ liệu đã được đa số xác nhận theo read concern | Không bảo đảm kết quả là giá trị mới nhất tại mọi thời điểm thực |
| `readConcern: "snapshot"` | Đọc từ một snapshot nhất quán trong phạm vi sử dụng được hỗ trợ | Không làm transaction xuyên Redis/Cassandra/Neo4j |
| `readConcern: "linearizable"` | Có thể bảo đảm quan sát tuyến tính đối với đọc một document theo điều kiện hỗ trợ, dùng primary và các ràng buộc tương ứng | Không phải mặc định cho mọi truy vấn, không phải phép màu cho aggregation phân tán |

Các bảo đảm phụ thuộc phiên bản server, trạng thái replica set và các tùy chọn journaling/replication. Không nên mô tả `w:"majority"` chỉ bằng “đã ghi xuống tất cả đĩa” hay “mọi client ở mọi node đọc thấy tức thì”.

### Ghi và đọc cùng một document

```javascript
// Minh họa lệnh nghiệp vụ trên một collection đã được thiết kế có version.
db.orders.updateOne(
  { _id: "O-17", tenantId: "T-1", version: 4, status: "CREATED" },
  { $set: { status: "PAID" }, $inc: { version: 1 } }
);
```

Trong MongoDB, một lệnh update trên **một document** là nguyên tử. Với điều kiện `version` và `status` cùng nằm trong filter, hai writer cùng dựa vào `version=4` không thể **cùng** thành công cập nhật đúng document này theo cùng điều kiện. Khi kết quả `matchedCount=0`, adapter cần phân loại xung đột hoặc trạng thái không phù hợp.

Ví dụ Java Driver cấu hình explicit policy cho collection:

```java
import com.mongodb.ReadConcern;
import com.mongodb.ReadPreference;
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

public final class MongoOrderStateRepository {
    private final MongoCollection<Document> orders;

    public MongoOrderStateRepository(MongoCollection<Document> source) {
        this.orders = source
            .withWriteConcern(WriteConcern.MAJORITY)
            .withReadConcern(ReadConcern.MAJORITY)
            .withReadPreference(ReadPreference.primary());
    }

    public boolean markPaid(String tenantId, String orderId, long version) {
        UpdateResult result = orders.updateOne(
            and(eq("_id", orderId),
                eq("tenantId", tenantId),
                eq("status", "CREATED"),
                eq("version", version)),
            combine(set("status", "PAID"), inc("version", 1))
        );
        return result.getModifiedCount() == 1;
    }
}
```

Đoạn mã **không** khẳng định toàn bộ ứng dụng đã linearizable: nó chỉ chọn policy của collection và bảo vệ cập nhật một document bằng điều kiện. Các truy vấn ở repository khác có thể dùng read preference/concern khác; transaction nhiều document lại có semantics riêng. Việc kiểm tra tính mới nhất vẫn phải nêu rõ đường đọc, deadline và pha failover.

### Kịch bản thử nên có

1. Khởi tạo replica set ba node; đo trạng thái ACK khi ghi `w:1` và `w:"majority"`.
2. Ngay sau khi ghi, đọc theo primary và secondary, ghi nhận phiên bản, read preference, read concern, thời điểm và client/session.
3. Dừng hoặc cô lập primary khi một ghi đang diễn ra; so sánh kết quả `ACK`, `timeout` và trạng thái thực sau election.
4. Cho hai Java client cùng cập nhật `version=4`; chỉ một CAS được chấp nhận.
5. Với transaction nhiều document, kiểm tra commit thành công, exception/ambiguous commit, retry callback và dữ liệu đọc bằng đúng read concern cần thiết.

**Lưu ý:** dùng đa số để xác nhận ghi và đọc đa số là hai cấu hình có ích, nhưng kết luận “mọi thao tác đều linearizable” sẽ quá mạnh. Muốn yêu cầu tuyến tính cho đọc một document, cần kiểm tra riêng read concern `linearizable`, điều kiện primary và write concern hỗ trợ theo tài liệu phiên bản đang chạy, cùng khả năng timeout khi primary chưa chứng minh được vị trí của mình.

## 4. Redis: atomic trên primary không đồng nghĩa không mất ghi sau failover

Redis standalone xử lý nhiều lệnh trên một instance theo cách nguyên tử ở mức lệnh; Lua script cũng được thực thi như một thao tác nguyên tử đối với các key thuộc phạm vi xử lý hợp lệ. Nhưng replication Redis truyền thống là **bất đồng bộ**. Do đó, `SET`/`INCR` trả thành công từ primary không bảo đảm replica được bầu mới đã nhận giá trị đó trong mọi tình huống.

| Cơ chế | Điều kiểm chứng | Giới hạn |
| --- | --- | --- |
| `SET key value` | Lệnh ghi trên node đang phục vụ thành công | ACK không mặc nhiên đồng nghĩa ghi bền qua failover |
| `INCR counter` | Một lần thực thi tăng atomically trên node | Retry sau timeout có thể tăng hai lần |
| `MULTI/EXEC` hoặc Lua script | Nhóm thao tác theo semantics Redis trên một node/slot hợp lệ | Không tạo transaction phân tán bền trên mọi replica |
| `WAIT replicas timeout` | Chờ số replica đã xác nhận offset replication trong giới hạn thời gian | Không nâng Redis thành hệ đồng thuận tuyến tính; failover/durability còn tùy topology |
| TTL/expiration | Key hết hạn theo chính sách | Không bảo đảm một read model ở kho khác đã ngừng phát lại giá trị cũ |

Ví dụ dùng Redis CLI để làm phép thử:

```text
SET order:O-17:status PAID
WAIT 1 1000
GET order:O-17:status
```

`WAIT 1 1000` yêu cầu chờ tối đa khoảng 1000 ms để có ít nhất một replica thừa nhận offset tương ứng của các ghi trước đó trên kết nối. **Giá trị trả về phải được kiểm tra**: nếu trả `0` khi cần `1`, ứng dụng không được giả định yêu cầu đã thỏa điều kiện replication. Ngay cả khi trả `1`, thao tác vẫn chưa được bảo đảm đồng thuận/durable tuyệt đối trong mọi failover; backup/AOF/sự cố nhiều node là những chiều khác.

### Đối chứng `INCR` và retry

```text
T0  Client A -> INCR orders:paid:2026-11-20
T1  Primary thực hiện, counter chuyển từ 40 thành 41
T2  Mất kết nối trước khi client A thấy phản hồi
T3  Client A retry cùng lệnh INCR
T4  Primary thực hiện lần hai, counter thành 42
```

Đây là lỗi ở **hợp đồng exactly-once của nghiệp vụ**, không phải ở tính nguyên tử từng lệnh. Một hướng xử lý là dùng event ID và Lua script kiểm tra đã xử lý rồi mới tăng counter:

```lua
-- KEYS[1] = event marker, KEYS[2] = daily counter
-- ARGV[1] = thời hạn marker tính bằng giây, phải đủ cho cửa sổ replay
if redis.call("SET", KEYS[1], "1", "NX", "EX", ARGV[1]) then
    return redis.call("INCR", KEYS[2])
end
return tonumber(redis.call("GET", KEYS[2]) or "0")
```

Nếu chạy trên Redis Cluster, các key trong script phải nằm cùng hash slot theo quy tắc của cluster; ví dụ marker và counter có cùng hash tag tenant/ngày. Script giúp kiểm soát một lần áp dụng trong **phạm vi dữ liệu còn tồn tại trên primary/replicas tương ứng**; nó không giải quyết kết quả bất định khi có mất trạng thái marker sau failover hoặc khi sự kiện được phát lại sau expiry. Bộ đếm tài chính cần một nguồn chuẩn và quy trình reconciliation, không chỉ dựa vào script cache.

### Điều nên thử trên topology thật

- Standalone: kiểm tra lệnh, Lua và timeout, nhưng **không thể** kiểm chứng failover replica.
- Primary–replica/Sentinel: ghi khi một replica chậm, cô lập primary trước/sau ACK, quan sát primary được bầu mới và khả năng mất trạng thái.
- Redis Cluster: kiểm tra mapping hash slot, chuyển hướng topology, lỗi `MOVED`/`ASK`, failover shard và hành vi lệnh nhiều key.
- Kiểm tra cả cấu hình persistence/AOF nếu dữ liệu cần phục hồi; liveness của process không tương đương dữ liệu đã được lưu bền.

Redis phù hợp làm cache/giá trị ngắn hạn với nguồn dữ liệu có thẩm quyền ở nơi khác trong nhiều kiến trúc. Nếu dùng Redis làm nguồn chính, phải thiết kế mức rủi ro mất dữ liệu, cơ chế replication/persistence và kiểm thử tương xứng, thay vì giả định cache semantics luôn đủ.

## 5. Cassandra: consistency level, replica factor, LWT và xung đột ghi

Cassandra thường cho phép chọn **consistency level theo từng request**. Ví dụ trong một datacenter có replication factor `RF=3`:

| Mức | Số replica trả lời yêu cầu thông thường (khái quát) | Nhận định |
| --- | --- | --- |
| `ONE` / `LOCAL_ONE` | Một replica phù hợp | Độ sẵn sàng/độ trễ có thể tốt, nhưng dễ quan sát bản ghi chưa đồng bộ |
| `QUORUM` | Đa số replica phù hợp theo phạm vi yêu cầu | Có điểm giao nhau giữa tập đọc/ghi khi cùng cấu hình và giả định phù hợp |
| `LOCAL_QUORUM` | Đa số replica trong **datacenter local** | Thường dùng khi muốn tối ưu trong một DC; không có nghĩa DC khác đã bắt kịp |
| `ALL` | Tất cả replica trong phạm vi consistency tương ứng | Nhạy với một replica không phản hồi; không tạo transaction toàn cục |

Trong ví dụ đơn DC `RF=3`, đọc và ghi đều ở `QUORUM` cần `2` xác nhận mỗi chiều. Công thức trực giác `R + W > RF` cho thấy hai tập replica phải giao nhau khi dùng cùng membership, có dữ liệu và cơ chế hòa giải thích hợp. Nhưng công thức đó **không đủ để kết luận mọi thao tác linearizable**: còn timestamp, ghi cạnh tranh, topology đa DC, repair, tombstone, timeout và LWT.

Trong nhiều workload Cassandra, ghi đồng thời được hòa giải theo timestamp (**last-write-wins** ở cấp cell). Đồng hồ hoặc timestamp client không nhất quán có thể khiến giá trị cũ thắng giá trị mới. Nếu cần “chỉ thay đổi khi version vẫn là 4”, consistency level quorum thông thường **không phải** thay thế cho conditional update.

### Java Driver với LOCAL_QUORUM

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;

public final class CassandraOrderQueries {
    private final CqlSession session;
    private final PreparedStatement byId;

    public CassandraOrderQueries(CqlSession session) {
        this.session = session;
        this.byId = session.prepare(
            "SELECT status, version FROM orders_by_id " +
            "WHERE tenant_id=? AND order_id=?"
        );
    }

    public String readStatus(String tenantId, String orderId) {
        var stmt = byId.bind(tenantId, orderId)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);
        Row row = session.execute(stmt).one();
        return row == null ? null : row.getString("status");
    }
}
```

Câu lệnh chuẩn bị phải khớp schema và khóa partition thật. `LOCAL_QUORUM` chỉ có ý nghĩa như mong muốn khi datacenter của `CqlSession` và replication strategy đã được cấu hình đúng; chọn sai local DC là lỗi chức năng, không chỉ lỗi hiệu năng.

### Conditional update bằng lightweight transaction

Ví dụ CQL:

```sql
UPDATE orders_by_id
SET status='PAID', version=5
WHERE tenant_id='T-1' AND order_id='O-17'
IF version=4;
```

Điều kiện `IF` sử dụng lightweight transaction (LWT, dựa trên Paxos). Một request có thể cấu hình **regular consistency level** cho pha đọc/ghi liên quan và **serial consistency level** (`SERIAL` hoặc `LOCAL_SERIAL`) cho bước đồng thuận. Chúng không thay thế nhau và phải tương thích topology/khả năng chịu lỗi của workload.

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

SimpleStatement update = SimpleStatement.newInstance(
    "UPDATE orders_by_id SET status=?, version=? " +
    "WHERE tenant_id=? AND order_id=? IF version=?",
    "PAID", 5L, "T-1", "O-17", 4L
).setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
 .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);

Row result = session.execute(update).one();
boolean applied = result != null && result.getBoolean("[applied]");
```

Ví dụ nằm trong ngữ cảnh có `CqlSession session` hợp lệ. Nếu `applied=false`, không được coi ghi đã thực hiện. Khi timeout hoặc kết quả không rõ, phải xác minh trạng thái và cân nhắc retry/idempotency; đừng biến mọi failure thành “chưa ghi”.

LWT giúp điều kiện cạnh tranh trong phạm vi khóa/thao tác được hỗ trợ. Nó **không** tạo giao dịch ACID nhiều partition tổng quát hoặc đồng bộ các bảng read model ngoài Cassandra. Counter type, batch và thao tác thông thường có những quy tắc khác cần kiểm chứng riêng.

### Các bài test Cassandra quan trọng

1. Với `RF=3` và `LOCAL_QUORUM`, ghi rồi đọc cùng một partition khi mọi node bình thường; sau đó làm một replica chậm và xác định latency/kết quả.
2. Ghi `LOCAL_ONE`, đọc `LOCAL_ONE` trên đường chọn replica khác; quan sát stale read nếu có, nhưng không mặc định mỗi lần thử đều tái tạo được.
3. Hai writer cùng `IF version=4`: không được cả hai `applied=true` trên cùng bản ghi theo điều kiện đó.
4. Multi-DC: ghi/đọc local quorum ở DC A, đọc từ DC B khi replication chậm; ghi rõ semantics cross-DC.
5. Thử xóa/TTL và sửa replica sau thời gian gián đoạn; quan sát tombstone, read repair/repair và nguy cơ dữ liệu cũ xuất hiện trong điều kiện vận hành không an toàn.

## 6. Neo4j: giao dịch ACID trong database, bookmarks và đường routing

Neo4j có transaction cho các node/relationship trong một database. Trong cluster, session đọc có thể được route tới thành viên đọc; điều quan trọng là phân biệt:

- **Một transaction thành công**: quy tắc cập nhật trong database được commit theo semantics transaction và cluster.
- **Causal read-after-write**: session đọc sau ghi ở một thành viên khác cần mang ngữ cảnh nhân quả (bookmark) hoặc sử dụng cơ chế API hỗ trợ.
- **Nhất quán giữa hai database hoặc hai sản phẩm**: transaction Neo4j không tự atomically commit MongoDB, Redis hay Cassandra.

Ví dụ một giao dịch cập nhật trạng thái đơn và quan hệ liên quan bằng Java Driver:

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import static org.neo4j.driver.Values.parameters;

public final class Neo4jOrderWriter {
    private final Driver driver;
    private final String database;

    public Neo4jOrderWriter(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    public void markPaid(String tenantId, String orderId) {
        try (Session session =
                 driver.session(SessionConfig.forDatabase(database))) {
            session.executeWrite(tx -> {
                tx.run(
                    "MATCH (o:Order {tenantId:$tenantId, id:$orderId}) " +
                    "SET o.status='PAID'",
                    parameters("tenantId", tenantId, "orderId", orderId)
                ).consume();
                return null;
            });
        }
    }
}
```

Hợp đồng ví dụ chỉ minh họa transaction và parameters; nó chưa có điều kiện trạng thái/version, quyền truy cập hoặc kiểm tra node không tồn tại. Đối với nghiệp vụ chuyển trạng thái có tranh chấp, cần kiểm chứng locking và dùng transaction/conditional semantics đủ mạnh để tránh lost update; không coi mọi lệnh `SET` đều thực hiện CAS.

### Bookmark và kiểm chứng causal chain

Khi Java client viết trong session A, sau đó tạo session B cho một đường đọc có thể tới follower, có thể truyền bookmark từ session ghi sang session đọc bằng cơ chế `Bookmark`/`SessionConfig` hoặc bookmark manager tương ứng phiên bản driver. Ý tưởng:

```text
Session A:
  executeWrite(tx cập nhật Order)
  -> commit thành công -> nhận bookmark B

Session B:
  tạo với bookmark B
  -> executeRead(query Order)
  -> bảo đảm thực thi sau khi đã quan sát tiến độ cần thiết
```

Bookmark giúp ràng buộc thứ tự nhân quả của những transaction có quan hệ, **không** tự đồng bộ event của Redis hay Cassandra. Nếu session không nhận bookmark và được route đến một replica chậm, nó có thể đọc trạng thái chưa bắt kịp tùy topology và chính sách. Đặc biệt, cần phân biệt `bolt://` direct với `neo4j://` routing, database được chọn và bảo đảm của loại deployment.

### Những phép thử quan trọng

- Tạo cluster theo topology được hỗ trợ; đo transaction thành công khi thành viên leader và follower hoạt động bình thường.
- Viết ở một session, đọc từ session khác có và không có bookmark; kiểm tra read-your-writes/causal chain.
- Thực hiện hai transaction cùng cập nhật một node/quan hệ, dùng quy tắc phiên bản/lock cần thiết và kiểm tra lịch sử thực thi.
- Dừng leader hoặc gây lỗi route khi transaction đang commit; quan sát driver retry function và kết quả thật.
- Kiểm tra transaction function không gửi email, thanh toán hay publish side effect không-idempotent mỗi khi retry.

Các API session, bookmark và cơ chế routing thay đổi theo phiên bản driver và loại cluster. Khi viết integration test, phải ghi rõ version, database và endpoint của từng loại session để tránh diễn giải kết quả nhầm.

## 7. Đọc đa nguồn: không có một “quorum” chung cho cả bốn kho

Xét một ứng dụng Java:

```text
MongoDB Order (nguồn trạng thái)
     |
     | cập nhật PAID + phát event từ outbox
     v
Message broker / CDC
     |------------------|----------------------|
     v                  v                      v
Redis order summary   Cassandra event feed    Neo4j graph projection
     |                  |                      |
     +------------------+----------------------+
                        |
                        v
                 API / dashboard
```

MongoDB có thể đã xác nhận giao dịch nguồn trong khi Redis, Cassandra và Neo4j chưa cập nhật. Dù mỗi kho được cấu hình “quorum” hoặc “majority” riêng, **không tồn tại một phép cộng cấu hình nào biến chúng thành giao dịch nguyên tử xuyên sản phẩm**.

Có thể định nghĩa hai đường đọc:

- `GET /orders/{id}/status`: trả từ nguồn chuẩn khi yêu cầu trạng thái vừa ghi/đủ mới.
- `GET /customers/{id}/recent-orders`: trả từ read model, công bố độ trễ cập nhật và có đường fallback nếu yêu cầu nghiệp vụ cần chính xác hơn.

### Outbox, idempotency và version

Một quy trình phối hợp thường gồm:

1. Ghi aggregate và outbox entry trong cùng giao dịch nguồn nếu cơ chế lưu trữ và kiến trúc cho phép.
2. Worker chuyển outbox thành thông điệp, có thể gửi lại khi timeout.
3. Consumer đọc `eventId`, `aggregateId`, `version`; bỏ qua message đã áp dụng hoặc version cũ.
4. Đánh dấu tiến độ/watermark cho read model; theo dõi độ trễ và cung cấp công cụ replay/reconcile.
5. Với cache, không để event `version=8` làm “hồi sinh” giá trị đã bị xóa ở `version=9`; có thể cần tombstone có version, conditional cache write hoặc kiểm tra nguồn.

Cơ chế này cho phép **eventual convergence có kiểm soát**, nhưng không tạo tuyến tính tức thời cho một API đọc kết hợp nhiều kho. Nếu nghiệp vụ thực sự cần bất biến xuyên hai đối tượng, nên ưu tiên giữ chúng trong ranh giới một aggregate/giao dịch có bảo đảm phù hợp trước khi thiết kế phân tán.

### Outcome không xác định phải là trạng thái thiết kế sẵn

Khi Java nhận timeout từ MongoDB, Cassandra LWT, Redis script hoặc Neo4j transaction commit, **server có thể đã thực hiện thao tác**. Có ít nhất ba tình huống:

- Yêu cầu chưa đến server.
- Server đang thực hiện hoặc đã thực hiện, phản hồi chưa đến.
- Server từ chối trước khi thực hiện.

Vì vậy, retry tự động chỉ an toàn nếu thao tác idempotent hoặc có cơ chế kiểm tra/chống trùng. Với thanh toán, cần `operationId` và khóa nghiệp vụ duy nhất; với chuyển trạng thái, dùng version/CAS; với tăng counter, lưu marker hoặc tính lại nguồn; với callback transaction, tránh side effect ngoài database.

## 8. Thiết kế phép thử nhất quán: lịch sử có oracle

Kiểm thử phân tán có giá trị khi nó tạo ra **lịch sử đủ quan sát** và có quy tắc pass/fail độc lập với điều ta hy vọng engine làm được.

Một bản ghi thao tác có thể lưu:

```json
{
  "operationId": "op-104",
  "clientId": "client-A",
  "type": "CAS_UPDATE",
  "key": "T-1:O-17",
  "expectedVersion": 4,
  "requestedStatus": "PAID",
  "invokeTimeNanos": 1020400,
  "completeTimeNanos": 1021800,
  "result": "ACK",
  "observedVersion": 5,
  "readPath": "primary",
  "consistencyConfig": "majority",
  "topologyEpoch": "term-8"
}
```

Số thời gian trong ví dụ là đồng hồ monotonic **của một tiến trình đo**; khi gom log nhiều máy, không được so thứ tự thời gian thực chỉ bằng đồng hồ cục bộ chưa đồng bộ. Có thể dùng một coordinator đo theo cùng clock, operation correlation, hoặc công cụ kiểm tra lịch sử có mô hình clock rõ ràng.

### Các oracle thiết yếu

1. **No duplicate success for same CAS version:** khi hai client thay `version=4` thành hai trạng thái khác nhau, không được cả hai cùng được xác nhận thành công trên cùng aggregate theo đúng hợp đồng CAS.
2. **Read-after-write:** nếu yêu cầu ghi có ACK và hợp đồng đường đọc hứa read-your-writes, yêu cầu đọc bắt đầu sau đó phải thấy phiên bản ít nhất bằng phiên bản đã ghi.
3. **No lost acknowledged write:** sau failover đã hoàn tất và cluster ổn định, các ghi được bảo vệ bởi mức durability đã chọn không được biến mất trái cam kết.
4. **Causal order:** nếu B được phát sinh sau khi quan sát A, một reader theo causal chain đã định nghĩa không được thấy B mà thiếu tiền đề A.
5. **Convergence:** khi ngừng ghi và hạ tầng ổn định, các replica/read model eventually phải đồng bộ; thời gian hội tụ được đo theo SLO của ứng dụng, không tự được bảo đảm bởi từ “eventual”.
6. **Idempotency:** cùng `operationId` replay nhiều lần không tạo nhiều tác dụng phụ nghiệp vụ.

Các oracle trên cần **ràng buộc tiền đề**: một phép đọc bình thường từ replica eventually consistent không vi phạm một hợp đồng chưa từng hứa immediate read-your-writes; tương tự, một read model có SLO lag 30 giây không nên bị đánh trượt vì vẫn stale sau 100 ms.

### Thử nghiệm với giá trị có phiên bản

Sử dụng trạng thái đơn giản:

```text
record = { id: "O-17", state: "CREATED", version: 0 }

Writer A: CAS expectedVersion=0 -> state="PAID", version=1
Writer B: CAS expectedVersion=0 -> state="CANCELLED", version=1
Reader C: đọc qua đường routing được chỉ định

Kỳ vọng:
  Có tối đa một CAS thành công
  Trạng thái ổn định khớp winner hợp lệ
  Reader có ràng buộc nhân quả quan sát đúng phiên bản
  Retry sau timeout không tạo thêm transition độc lập
```

Không chỉ đếm response `200`. Cần đọc lại trạng thái cuối cùng, kiểm tra event log/outbox và phân biệt các kết quả `ACK`, `rejected`, `timeout/unknown`.

## 9. Ma trận fault injection theo cấu hình và topology

| Thử nghiệm | Điều kiện/thao tác | Điều cần quan sát | Kết luận có thể rút ra |
| --- | --- | --- | --- |
| Bình thường | Ghi rồi đọc trên đường mặc định | Version, latency, read node | Baseline; chưa chứng minh failover |
| Secondary/follower chậm | Giới hạn network/CPU của replica | Replica lag, stale read, latency | Hành vi đọc khi replica chậm |
| Mất primary/leader trước ACK | Kill/cô lập leader khi ghi đang bay | Lệnh trả gì, leader mới có trạng thái nào | Đường failure và ambiguous outcome |
| Mất primary/leader sau ACK | Ghi ACK rồi gây failover | ACKed write còn không, thời gian phục hồi | Durability theo policy đang thử |
| Chia mạng nhiều nhóm | Một nhóm còn quorum, nhóm kia không | Availability, lỗi/quá hạn, ghi mới ở đâu | Trade-off availability/consistency |
| Hai CAS đồng thời | Barrier bắt đầu cùng lúc | Số thao tác applied, final state | Chống lost update theo semantics cụ thể |
| Retry sau timeout | Drop response nhưng giữ request | Dữ liệu/sự kiện bị nhân đôi không | Tính idempotency của đường ghi |
| Client đổi read node | Primary/replica/DC hoặc routing khác | Version không giảm nếu có guarantee | Read-your-writes/monotonic reads |
| Replica phục hồi | Ngừng ghi, bật replica lại | Thời gian convergence, repair | Tính nhất quán cuối cùng và giới hạn SLO |
| Read model đến muộn | Dừng consumer hoặc đảo thứ tự event | Cache/read model có lùi version không | Replay, tombstone, outbox correctness |

**Chỉ tiêm lỗi ở môi trường kiểm thử được cấp quyền**, không áp đặt trên cluster dùng chung hoặc production nếu chưa có kế hoạch và cơ chế khống chế rủi ro. Thử mạng ở tầng proxy có thể cho phép chọn chính xác giai đoạn “request đã tới server nhưng response bị chặn”, điều khó tái tạo bằng cách chỉ tắt database.

Một phép thử cần tối thiểu ba lần quan sát: **trước lỗi**, **khi lỗi đang xảy ra** và **sau khi topology ổn định**. Nếu chỉ đọc một lần trong lúc failover, con số không phản ánh được việc dữ liệu có hồi phục/hội tụ hay không.

### Kết quả INCONCLUSIVE là hợp lệ

Một timeout xảy ra trước khi hệ thống ghi log đủ thông tin có thể không xác định được lệnh đã commit. Nếu không có operation ID, log nguồn hoặc event audit, kết quả phải là **inconclusive** chứ không được tự gán PASS/FAIL. Thiết kế quan sát tốt là phần thiết yếu của phép thử nhất quán.

## 10. Java: cách lập harness kiểm chứng thay vì chỉ viết happy path

Hãy dùng driver thật, client riêng, số lần thử có giới hạn và lưu lại các dữ kiện cần đối soát. Một ví dụ kiểm tra CAS ở tầng ứng dụng:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class ConcurrentCasScenario {
    public interface VersionedStore {
        boolean change(String id, long expectedVersion, String newState);
        State read(String id);
    }

    public record State(String state, long version) {}

    public static void run(VersionedStore store, String id) throws Exception {
        CountDownLatch gate = new CountDownLatch(1);
        ExecutorService workers = Executors.newFixedThreadPool(2);
        try {
            Future<Boolean> a = workers.submit(() -> {
                gate.await();
                return store.change(id, 0, "PAID");
            });
            Future<Boolean> b = workers.submit(() -> {
                gate.await();
                return store.change(id, 0, "CANCELLED");
            });

            gate.countDown();
            boolean resultA = a.get();
            boolean resultB = b.get();
            if (resultA && resultB) {
                throw new AssertionError("Both CAS updates succeeded");
            }

            State after = store.read(id);
            System.out.printf(
                "A=%s B=%s final=%s version=%d%n",
                resultA, resultB, after.state(), after.version()
            );
        } finally {
            workers.shutdownNow();
        }
    }
}
```

**Tiền đề:** trước mỗi run, store chứa đúng record `{id, version=0, state=CREATED}` và mọi writer trong thử nghiệm tuân hợp đồng CAS. Mẫu trên chỉ bắt lỗi “hai CAS cùng trả thành công”; một lần cả hai thất bại hoặc việc đọc trả sai vẫn cần oracle/báo cáo chi tiết khác. Với test có timeout, cần `Future.get(timeout, unit)`, thời hạn cho driver và quy trình dọn tài nguyên; không để harness treo vô hạn.

### Thiết kế logger không làm sai phép đo

Với mỗi thao tác, ghi:

- ID thao tác, ID client, key/tenant, expected/observed version và trạng thái.
- Thời điểm gọi/trả theo đồng hồ đo được, thời gian chờ và loại kết quả (ACK, conflict, timeout, auth error).
- Tùy chọn consistency, read preference, execution profile, transaction/session/bookmark khi có.
- Node/DC/shard/replica được truy cập nếu driver cung cấp thông tin phù hợp; thay đổi topology epoch/election.
- Correlation ID nối log Java, database, message broker và consumer read model.

Không log mật khẩu, token, URI chứa secret hoặc toàn bộ payload có dữ liệu cá nhân. Khi log nhiều tiến trình, cần có chiến lược đồng bộ/quan hệ thời gian; nếu không, chỉ dùng timestamp tuyệt đối để chứng minh linearizability là không đáng tin.

### Chỉ chạy kiểm thử có mục tiêu

Unit test của repository mock có thể xác nhận rằng code **đặt** `LOCAL_QUORUM` hoặc `WriteConcern.MAJORITY`, nhưng không chứng minh engine thực thi theo mong đợi khi network partition. Integration test với replica set/cluster thật là mức tối thiểu cho hành vi driver/topology; chaos test mới có thể kiểm tra failover và dữ liệu đến muộn. Không dùng hàng trăm lần run bình thường để thay thế test đúng tình huống lỗi.

## 11. Cách báo cáo kết quả và giới hạn của kết luận

Một báo cáo kiểm chứng nên có cấu trúc:

| Trường báo cáo | Nội dung |
| --- | --- |
| `Test ID` | `RWY-01` |
| `Business invariant` | “Không hai yêu cầu thanh toán cùng version được commit” |
| `Database/version` | Product, driver version và server version cụ thể |
| `Topology` | Số node, RF, DC/zone, replica placement, routing |
| `Configuration` | Read/write concern, CL/serial CL, retry policy, timeout, pool |
| `Operation` | CAS update cho `orderId`, expected version |
| `Fault` | Primary kill sau ACK, delay replica, response drop, v.v. |
| `Oracle` | Nhiều nhất một applied; trạng thái bền sau failover |
| `Evidence` | Trace, log, operation IDs, timestamps, server metrics |
| `Outcome` | PASS / FAIL / INCONCLUSIVE |
| `Scope` | Đúng với cấu hình/topology/workload đã chạy, không suy rộng vô điều kiện |

**Không kết luận từ một test PASS rằng engine “luôn linearizable”.** Kiểm thử chỉ lấy mẫu một phần lịch sử thực thi. Với yêu cầu nghiêm ngặt, cần kết hợp hợp đồng từ tài liệu phiên bản, phân tích thiết kế, thử lỗi có hệ thống, kiểm tra lịch sử concurrency/linearizability và đo telemetry trong vận hành.

Các chỉ số vận hành nên được theo dõi lâu dài: stale-read rate đo bằng version, replica lag, failover duration, unknown-write outcomes, CAS conflicts, LWT latency, duplicate event rate, read model lag, thời gian hội tụ và số lần reconciliation không khớp. Những chỉ số này cho thấy liệu bảo đảm đã thiết kế có còn phù hợp khi tải, schema, topology và phiên bản driver thay đổi.

### Những hiểu lầm cần tránh

| Câu khẳng định sai hoặc thiếu điều kiện | Sửa thành |
| --- | --- |
| “MongoDB dùng majority nên mọi read đều mới nhất” | Phải chỉ rõ read concern, read preference, session và thao tác đọc |
| “Redis `WAIT` biến mọi ghi thành đồng thuận bền vững” | `WAIT` chỉ chờ replica acknowledgment theo semantics Redis, không loại bỏ mọi rủi ro mất ghi |
| “Cassandra `QUORUM` = ACID transaction” | Quorum là cấu hình phản hồi replica; conditional write cần LWT, còn transaction nhiều partition có giới hạn |
| “Neo4j commit xong thì Redis cache phải cập nhật” | Giao dịch Neo4j không đồng bộ cache ở sản phẩm khác |
| “Timeout nghĩa là chưa commit” | Kết quả có thể không xác định; cần idempotency/đối soát |
| “Một secondary luôn stale” | Có thể đã bắt kịp; cần test điều kiện gây chậm và đo phiên bản |
| “Test pass 100 lần là chứng minh không còn race condition” | Cần oracle, lịch sử đủ thông tin, fault injection và phân tích phạm vi bảo đảm |
| “Có transaction là không cần định nghĩa invariant” | Transaction có phạm vi và mức cách ly cụ thể; invariant phải được mô tả và kiểm tra |

## 12. Bài tập tình huống: một đơn, bốn hệ lưu trữ

Một nền tảng Java bán hàng có các thành phần:

- **MongoDB** lưu `Order` làm nguồn chuẩn; mỗi đơn có `orderId`, `status` và `version`. Có replica set ba thành viên.
- **Redis** cache bản tóm tắt đơn và bộ đếm số đơn đã thanh toán theo ngày. Có replication và failover.
- **Cassandra** lưu lịch sử sự kiện của đơn trong bảng theo `tenantId + orderId + dayBucket`; một datacenter có `RF=3`.
- **Neo4j** lưu quan hệ `Customer-[:PLACED]->Order` phục vụ truy vấn graph; dùng cluster với routing.

Yêu cầu nghiệp vụ:

1. Trong khi hai client cùng chuyển `CREATED → PAID`, **chỉ một** request được chấp nhận; thanh toán ngoài hệ thống không được thực hiện hai lần.
2. Sau khi API báo thanh toán thành công, `GET /orders/{id}` phải trả trạng thái nguồn mới theo đường đọc đã thiết kế.
3. Dashboard đếm số đơn theo ngày có thể chậm **tối đa 30 giây** trong điều kiện vận hành được nêu, nhưng không được nhân đôi sự kiện sau retry.
4. Tính năng gợi ý từ Neo4j chấp nhận đồng bộ chậm, nhưng người dùng không được nhìn thấy trạng thái đơn trong graph như kết quả kế toán có thẩm quyền.
5. Hệ thống phải định nghĩa điều xảy ra nếu MongoDB ACK thành công nhưng quá trình đồng bộ Redis/Cassandra/Neo4j thất bại.

**Nhiệm vụ thực hành:**

- Lập bảng gồm `operation`, `configuration`, `topology`, `guarantee`, `failure` và `oracle` cho từng chức năng.
- Đề xuất MongoDB conditional update theo `version`, write concern và read path cần kiểm chứng; thử failover trước/sau ACK.
- Nêu vì sao Redis `INCR`/`WAIT` không tự bảo đảm counter nghiệp vụ chính xác; thiết kế event ID, khử trùng lặp hoặc reconciliation.
- So sánh Cassandra `LOCAL_ONE`, `LOCAL_QUORUM` và LWT cho các thao tác khác nhau; giải thích tại sao lưu sự kiện và đếm sự kiện là hai vấn đề riêng.
- Giải thích bookmark Neo4j giúp ích cho causal read **bên trong graph** và tại sao không giải quyết đồng bộ từ MongoDB.
- Viết ít nhất năm kịch bản test: hai writer đồng thời, response loss, failover primary, read replica trễ, consumer xử lý event lặp/đảo thứ tự. Nêu cách phân biệt FAIL với INCONCLUSIVE.

**Gợi ý đáp án:**

1. Giữ chuyển trạng thái có điều kiện trên một document MongoDB hoặc giao dịch nguồn phù hợp và đảm bảo operation ID cho bước thanh toán bên ngoài; chỉ CAS thành công chưa đủ chống gọi cổng thanh toán hai lần nếu hai request đều gọi gateway **trước** CAS.
2. Đường đọc trạng thái quan trọng dùng nguồn và read/write concern rõ ràng; kiểm chứng read-after-write khi read primary, khi failover và theo deadline. Không suy ra read ở mọi secondary đã cập nhật tức thời.
3. Lưu event/outbox cùng giao dịch nguồn khi khả thi; consumer xử lý theo `eventId`/`version`, cập nhật cache và history, theo dõi lag, replay và đối soát. `WAIT` có thể hỗ trợ kiểm tra acknowledgment replication nhưng không thay thế source of truth.
4. Với Cassandra RF=3, `LOCAL_QUORUM` có yêu cầu hai replica local phản hồi trong cấu hình đơn DC; LWT dành cho conditional update khi cần, không mặc định cho mọi event insert. Cần có khóa sự kiện riêng để chống duplicate tại nguồn.
5. Với Neo4j, dùng bookmark trong chuỗi session khi cần causal reads; graph projection có thể chưa có đơn mới vì nó phụ thuộc consumer ngoài Neo4j.
6. Khi timeout hoặc không có log đủ bằng chứng commit, trả `UNKNOWN/INCONCLUSIVE` và tra cứu operation ID hoặc trạng thái nguồn. Báo cáo PASS chỉ trong phạm vi topology/cấu hình đã kiểm tra; tiếp tục quan sát khi nâng cấp và thay đổi topology.

**Điểm cần nhớ:** bảo đảm phân tán không nằm trong một tên gọi “strong” hay “eventual”, mà ở **tổ hợp cấu hình + topology + thao tác + lịch sử lỗi**. Muốn tin cậy một truy vấn hoặc lệnh ghi của Java, hãy định nghĩa invariant, chọn đúng cơ chế của từng engine, thu thập lịch sử có oracle và kiểm thử cả hành vi bình thường lẫn khi hệ thống đang thay đổi leader, replica hoặc kết nối.

