# Mức xác nhận ghi khác với việc đã đồng bộ mọi bản sao

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **xác nhận ghi** (*write acknowledgement*), **độ bền** (*durability*), **sao chép dữ liệu** (*replication*), **đã áp dụng trên bản sao** (*apply*) và **khả năng đọc thấy dữ liệu mới** (*read visibility*).
- Giải thích tại sao client nhận `success` **không đồng nghĩa** mọi replica, cache, chỉ mục và mô hình đọc đã chứa phiên bản mới.
- Lựa chọn và diễn giải write concern, read concern hoặc consistency level của MongoDB, Redis, Cassandra và Neo4j theo yêu cầu nghiệp vụ.
- Thiết kế đường đọc/ghi Java xử lý replica lag, ghi chưa rõ kết quả sau timeout, retry, idempotency và chuyển đổi leader.
- Đặt ra tiêu chí đo độ trễ sao chép, kiểm thử lỗi mạng và xác nhận tính đúng đắn trước khi sử dụng dữ liệu ở quyết định quan trọng.

## 1. Bài toán: đã nhận ACK, tại sao đọc lại vẫn thấy dữ liệu cũ?

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java làm việc với NoSQL theo mô hình document, key-value, wide-column và graph, thường qua MongoDB, Redis, Cassandra hoặc Neo4j. Để đạt khả năng mở rộng và sẵn sàng cao, các hệ này có thể duy trì **nhiều bản sao dữ liệu** trên những node khác nhau.

Một ứng dụng bán hàng có hai thao tác:

1. Đánh dấu đơn `o-117` từ `NEW` sang `PAID`.
2. Sau khi API cập nhật trả thành công, một màn hình khác đọc đơn từ một replica và vẫn thấy `NEW`.

Đó không nhất thiết là lỗi driver. Có thể **mức xác nhận mà thao tác ghi yêu cầu thấp hơn mức đồng bộ mà đường đọc cần**.

~~~mermaid
sequenceDiagram
    participant App as Java API
    participant P as Primary/Leader
    participant R1 as Replica A
    participant R2 as Replica B
    App->>P: Ghi status = PAID
    P->>P: Áp dụng ghi cục bộ
    P-->>App: ACK theo chính sách ghi
    Note over App,R2: ACK này chưa chứng minh mọi replica đã bắt kịp
    App->>R2: Đọc đơn ngay sau ACK
    R2-->>App: status = NEW (bản cũ)
    P-->>R1: Sao chép và áp dụng ghi
    P-->>R2: Sao chép và áp dụng ghi
    App->>R2: Đọc lại sau khi R2 bắt kịp
    R2-->>App: status = PAID
~~~

Sơ đồ chỉ minh họa một cấu hình có thể ACK trước khi mọi replica bắt kịp; **không mô tả chính xác thuật toán của tất cả database**. Một hệ khác có thể đợi quorum trước khi ACK, hoặc dùng cơ chế đồng thuận thay vì chỉ truyền thay đổi từ primary sang secondary.

Điều cốt lõi là **hợp đồng của ACK phải được đọc cùng chính sách ghi và đọc**, không suy ra chỉ từ HTTP `200 OK` hay sự tồn tại của một bản sao.

## 2. Năm mốc riêng biệt trong vòng đời ghi dữ liệu

Hãy hình dung một thao tác ghi `status = PAID` có các mốc:

| Mốc | Điều xảy ra | Điều **chưa** thể suy ra |
| --- | --- | --- |
| **Received** | Một node nhận request | Dữ liệu đã được lưu thành công |
| **Local applied/accepted** | Node xử lý thay đổi ở phạm vi cục bộ | Các node khác đã nhận thay đổi |
| **Durability acknowledgement** | Đạt điều kiện độ bền mà backend/cấu hình yêu cầu | Tất cả replica đã áp dụng, mọi bản sao ngoài hệ đã cập nhật |
| **Replication acknowledgement** | Đạt số replica hoặc quorum được yêu cầu | Các replica còn lại đều đã bắt kịp |
| **Read visibility / convergence** | Đường đọc được chỉ định thấy phiên bản mới; có thể dần hội tụ rộng hơn | Một ACK đơn lẻ chứng minh mọi cache, index ngoài hệ và vùng địa lý đều đồng bộ |

Các mốc không luôn xảy ra theo đúng một thứ tự tuyệt đối: mỗi database có semantics khác nhau về ghi log, commit, apply và phản hồi. Một ACK có thể bao hàm nhiều mốc, nhưng chỉ **trong phạm vi đã cấu hình**.

### 2.1. ACK được cấp tại đâu?

Ba mức trực giác phổ biến:

~~~text
                3 node lưu bản sao: A, B, C

t0  A = NEW          B = NEW          C = NEW
t1  A = PAID         B = NEW          C = NEW
     | ACK 1 node có thể trả ở đây.

t2  A = PAID         B = PAID         C = NEW
     | ACK quorum 2/3 có thể trả ở đây.

t3  A = PAID         B = PAID         C = PAID
     | Tất cả 3 bản sao trong ví dụ đã bắt kịp.
~~~

Tại `t2`, có **đa số đã xử lý** nhưng C vẫn cũ. Một client đọc trực tiếp C không có cơ chế ràng buộc thêm vẫn có thể thấy `NEW`. Cũng cần phân biệt “replica đã nhận bản ghi” với “replica đã ghi bền vững hoặc cho phép đọc phiên bản đó”: chi tiết phụ thuộc sản phẩm và chế độ replication.

### 2.2. Độ bền không phải độ mới khi đọc

**Durability** hỏi: *Nếu node hoặc tiến trình bị lỗi, dữ liệu được giữ lại theo mức bảo đảm nào?*

**Consistency/read visibility** hỏi: *Một phép đọc tại thời điểm cụ thể sẽ quan sát phiên bản nào?*

Một hệ có thể:

- Đã ghi bền vững trên nhiều node nhưng một replica phục vụ đọc chưa áp dụng bản mới.
- Cho phép đọc rất nhanh từ bộ nhớ trên một node nhưng bản ghi chưa vượt qua mức độ bền cần thiết khi node đó gặp sự cố.
- Đọc qua một cache hoặc projection ở ngoài cluster và thấy dữ liệu cũ dù write concern của cluster đã thành công.

Vì vậy không nên dùng từ **“đã đồng bộ”** mà không nói rõ: *đồng bộ đến những node nào, đến giai đoạn nhận hay áp dụng, trong cluster nào, trong bao lâu và với loại đường đọc nào*.

### 2.3. Replication factor khác số bản sao đã xác nhận

**Replication factor (RF)** cho biết hệ thống được thiết kế để duy trì bao nhiêu bản sao của dữ liệu trong phạm vi đã quy định. Nó không phải số bản sao đã ACK cho **một lần ghi cụ thể**.

Với RF = 3:

- Mức ACK = 1 không đồng nghĩa chỉ có một replica vĩnh viễn.
- Mức ACK = 2 không đồng nghĩa replica thứ ba đã nhận bản mới.
- RF = 3 không chứng minh lúc nào cũng đủ ba node khỏe mạnh.
- RF = 3 trong một datacenter khác với cấu hình bản sao phân tán trên nhiều datacenter.

Ngoài ra, có thể tồn tại Redis cache, search index, event consumer hoặc bảng projection **không phải replica của cùng cơ sở dữ liệu**. ACK của database nguồn không bao hàm các bản sao logic đó.

## 3. Write acknowledgement, read consistency và các bảo đảm về thứ tự

### 3.1. Phía ghi: yêu cầu điều kiện hoàn thành

Một **write concern** hoặc **write consistency level** thường diễn đạt: *trước khi trả thành công, hệ cần nhận được phản hồi hoặc đạt điều kiện nào từ nhóm node liên quan?*

Yêu cầu mạnh hơn thường tăng số trường hợp phải chờ, tăng độ trễ hoặc làm giảm tính sẵn sàng khi node mất kết nối. Nhưng **không phải các hệ thống có cùng tên `QUORUM` hay `MAJORITY` đều có cùng thuật toán**.

### 3.2. Phía đọc: chọn node và mức dữ liệu được phép quan sát

Đường đọc cũng có hợp đồng:

- Đọc từ primary/leader hay từ replica/follower?
- Đọc bằng yêu cầu một replica, quorum hay cơ chế bảo đảm riêng?
- Có cần **read-your-writes** (tự đọc thấy ghi của chính mình) không?
- Có cần **monotonic reads** (không thấy phiên bản cũ hơn sau khi đã thấy bản mới) không?
- Có cần **linearizable read** cho quyết định nhạy cảm không?

Hai request có thể dùng **cùng database**, nhưng một request đọc primary và request kia đọc secondary. Khi đó việc một request thấy `PAID` không bảo đảm request kia cũng thấy `PAID` ngay.

### 3.3. Các thuật ngữ dễ bị đánh đồng

| Thuật ngữ | Ý nghĩa ngắn gọn | Không nên hiểu thành |
| --- | --- | --- |
| **Eventual consistency** | Khi ngừng thay đổi và các điều kiện hội tụ được đáp ứng, replica có thể đi đến cùng trạng thái | “Chắc chắn đồng bộ trong 1 giây” |
| **Read-your-writes** | Một phiên/client có cách quan sát chính ghi của mình | Mọi client trên mọi replica đã thấy ngay |
| **Monotonic reads** | Trong một chuỗi đọc có bảo đảm, sau khi thấy phiên bản mới sẽ không quay lại bản cũ | Mọi đọc ở mọi nơi luôn mới |
| **Causal consistency** | Giữ thứ tự nhân quả giữa các thao tác/quan sát được liên kết đúng cách | Giao dịch nguyên tử xuyên MongoDB, Redis và Cassandra |
| **Linearizability** | Thao tác có thể được quan sát như có hiệu lực ở một điểm giữa lúc bắt đầu và kết thúc, phù hợp thứ tự thời gian thực | Tương đương chỉ với “đa số ACK” trong mọi hệ |
| **Durability** | Dữ liệu tồn tại sau các loại sự cố đã được thiết kế bảo vệ | Replica nào cũng đã phục vụ đọc phiên bản mới |

**Mức ghi mạnh không tự động tạo mức đọc mạnh.** Cần xét cả write setting, read setting, session/cursor/bookmark, định tuyến node và semantics của engine.

## 4. MongoDB: `w:1`, `w:"majority"` và việc đọc secondary

MongoDB replica set là ví dụ dễ quan sát về khác biệt giữa ACK và đồng bộ mọi bản sao. Một primary nhận ghi; các secondary sao chép và áp dụng các thay đổi theo cơ chế replica set.

### 4.1. Các mức write concern cần phân biệt

| Thiết lập | Hướng hiểu thực tế | Hệ quả |
| --- | --- | --- |
| `w:0` | Không chờ xác nhận ghi từ server theo hợp đồng unacknowledged | Client có thể không nhận biết một số lỗi ghi; không phù hợp các bất biến quan trọng |
| `w:1` | Chờ primary xác nhận thao tác theo cấu hình | Secondary có thể chưa nhận; một số kịch bản failover có rủi ro rollback ghi chưa đủ điều kiện |
| `w:"majority"` | Chờ điều kiện acknowledgement trên đa số thành viên dữ liệu phù hợp theo semantics replica set | Không yêu cầu **tất cả** secondary đã bắt kịp |
| `j:true` | Yêu cầu mức xác nhận liên quan đến journal theo cơ chế/cấu hình lưu trữ | Không phải “đồng bộ mọi replica”; cần đọc cùng `w` và các giới hạn cấu hình |

Độ bền thực tế của `w:"majority"` kết hợp journal phụ thuộc engine và cấu hình (ví dụ cơ chế journaling cho majority). Không nên diễn giải write concern bằng một câu “luôn bất khả mất dữ liệu trong mọi thảm họa” không có phạm vi lỗi và chính sách backup.

Ví dụ mong muốn đa số ACK:

~~~javascript
db.orders.updateOne(
  { _id: "o-117", tenantId: "shop-a", version: 7 },
  { $set: { status: "PAID" }, $inc: { version: 1 } },
  { writeConcern: { w: "majority", wtimeout: 5000 } }
);
~~~

Ý định là chỉ coi kết quả ghi thành công khi điều kiện write concern yêu cầu đạt được. Nếu hết thời hạn `wtimeout`, thao tác **có thể đã được primary áp dụng** nhưng chưa đạt xác nhận mong muốn; ứng dụng phải coi kết quả là **chưa rõ** thay vì khẳng định không ghi.

`version` trong filter là biện pháp optimistic concurrency, độc lập với write concern. Một thao tác có `w:"majority"` vẫn có thể thực hiện một cập nhật nghiệp vụ sai nếu không bảo vệ điều kiện chuyển trạng thái.

### 4.2. Đọc từ secondary vẫn có thể trễ

Giả sử ghi đạt `w:"majority"` trên replica set có ba bản sao. Một secondary thứ ba chưa áp dụng bản ghi:

~~~text
Primary:      status=PAID, version=8
Secondary A:  status=PAID, version=8
Secondary B:  status=NEW,  version=7  <-- còn trễ
~~~

Ngay sau ACK, một read có `readPreference: secondary` có thể tới Secondary B và thấy bản cũ. **Đa số xác nhận ghi không biến mọi secondary thành nơi đọc mới nhất.**

Đường đọc còn chịu tác động của **read concern**:

- `local`: đọc dữ liệu khả dụng trên node đang phục vụ theo semantics của cấp local; không chứng minh dữ liệu đã được majority-committed.
- `majority`: chỉ trả dữ liệu thỏa điều kiện majority-committed theo semantics MongoDB; **không đồng nghĩa** đọc phiên bản mới nhất theo thời gian thực từ bất kỳ secondary nào.
- `linearizable`: bảo đảm đặc biệt cho một số thao tác đọc trên primary khi được sử dụng với điều kiện hỗ trợ và cấu hình phù hợp; có chi phí/giới hạn và không phải lựa chọn mặc định cho mọi query.

**Read concern** và **read preference** không phải một thứ. Có `readConcern: "majority"` nhưng vẫn định tuyến tới secondary đang trễ thì không thể tự suy ra *read-your-writes*.

### 4.3. Java Sync Driver: chọn mức ACK cho đường ghi

~~~java
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

final class MongoPaymentWriter {
    private final MongoCollection<Document> orders;

    MongoPaymentWriter(MongoCollection<Document> source) {
        this.orders = source.withWriteConcern(
                WriteConcern.MAJORITY.withJournal(true));
    }

    UpdateResult markPaid(
            String tenantId, String orderId, long expectedVersion) {
        return orders.updateOne(
                Filters.and(
                        Filters.eq("_id", orderId),
                        Filters.eq("tenantId", tenantId),
                        Filters.eq("version", expectedVersion)),
                Updates.combine(
                        Updates.set("status", "PAID"),
                        Updates.inc("version", 1L)));
    }
}
~~~

Ví dụ dùng Java Sync Driver, giả định `_id` là string, `version` kiểu số nguyên và collection được cấu hình với replica set hỗ trợ yêu cầu viết. Trong sản xuất:

1. `matchedCount == 0` có thể do không có đơn, sai tenant hoặc version đã thay đổi; phải phân loại theo API.
2. Chỉ phản hồi “đã ghi đạt yêu cầu” khi lời gọi thực sự thành công **theo write concern đã chọn**.
3. Timeout hoặc write concern error có thể mang tính **uncertain outcome**. Không tự sinh ID mới rồi tạo lại đơn.
4. Không dùng write concern của một collection để ngụ ý Redis cache hoặc các projection khác đã cập nhật.

### 4.4. Read-your-writes và causal session

MongoDB hỗ trợ **causal consistency** cho một số chuỗi thao tác có session và điều kiện read/write concern thích hợp. Một session có thể giúp một client duy trì ngữ cảnh nhân quả giữa ghi và đọc. Nhưng:

- Phải **dùng đúng session** hoặc truyền ngữ cảnh hợp lệ, không chỉ tạo các connection rời rạc.
- Đọc qua một secondary có thể phải **đợi replica bắt kịp** điều kiện của session, dẫn đến latency hoặc timeout.
- Trình tự đọc không tự bao gồm dữ liệu đã được ghi sang Redis, Elasticsearch hay Cassandra.
- Nếu cần chính sách đọc mạnh hơn, phải xét thêm read preference, read concern và đặc tính thao tác.

Ví dụ logic cấp ứng dụng:

~~~text
POST /orders/o-117/pay
  -> MongoDB write với majority acknowledgement
  -> API trả orderId + version=8

GET /orders/o-117
  -> đọc qua đường bảo đảm đủ độ mới theo contract
     (primary hoặc session nhân quả phù hợp)
  -> không đọc tùy ý một secondary đang trễ rồi kết luận bị mất ghi
~~~

## 5. Redis: primary ACK, replication bất đồng bộ và `WAIT`

Redis thường được dùng làm cache, bộ đếm, phiên hoặc một mô hình đọc tốc độ cao. Trong mô hình Redis có replica, **replication từ primary sang replica về cơ bản là bất đồng bộ**. Một lệnh `SET` được xác nhận bởi primary không chứng minh replica đã nhận hoặc lưu bền dữ liệu mới.

### 5.1. Thành công của `SET` nghĩa là gì?

~~~redis
SET order:shop-a:o-117:status PAID
~~~

Khi client nhận `OK`, thao tác đã được server xử lý thành công theo semantics lệnh và cấu hình kết nối. Điều đó **không đồng nghĩa**:

- Một Redis replica bất kỳ đã áp dụng lệnh.
- Dữ liệu đã được fsync lên đĩa trên mọi node.
- Failover sẽ luôn chọn đúng bản sao đã nhận lệnh mới.
- MongoDB là nguồn đơn hàng đã thay đổi.

Nếu một ứng dụng dùng Redis làm cache, dữ liệu đúng nhất vẫn có thể là MongoDB hoặc database nguồn khác; `SET` thành công ở Redis chỉ chứng minh trạng thái cache theo hợp đồng của nó.

### 5.2. `WAIT` đợi bao nhiêu replica đã nhận thay đổi?

Redis có lệnh `WAIT` để chờ một số replica xác nhận đã xử lý luồng replication đến offset liên quan của các lệnh ghi trước đó trên cùng connection:

~~~redis
SET order:shop-a:o-117:status PAID
WAIT 1 1000
~~~

Trong ví dụ, yêu cầu đợi **ít nhất một replica** báo đã nhận thay đổi theo cơ chế lệnh, tối đa khoảng **1.000 ms**. Kết quả của `WAIT` là **số replica đã xác nhận**, có thể nhỏ hơn số yêu cầu khi hết thời gian. Các lệnh cần được thực thi trong đúng ngữ cảnh kết nối để offset được theo dõi như dự kiến.

Điều `WAIT` **không** đảm bảo:

- Dữ liệu đã được fsync bền vững trên tất cả node.
- Redis đã trở thành cơ sở dữ liệu nhất quán mạnh với transaction đồng thuận.
- Replica mà client sẽ đọc sau đó nhất định là replica vừa ACK.
- Hệ thống sẽ không mất một ghi đã ACK trong mọi kịch bản failover.

Ngay cả khi `WAIT` đạt số replica yêu cầu, **cơ chế failover và persistence của Redis vẫn phải được đánh giá độc lập**. Khi yêu cầu bền vững cao, cần xem AOF/RDB, chính sách fsync, cấu hình replica và phương án sao lưu/khôi phục; đừng dùng riêng `WAIT` làm chứng chỉ không thể mất dữ liệu.

### 5.3. AOF/RDB và sao chép là các trục khác nhau

| Cơ chế | Giúp giải quyết | Không tự giải quyết |
| --- | --- | --- |
| AOF | Lưu các thao tác để khôi phục theo chính sách persistence | Mọi replica đã cập nhật, đọc được phiên bản mới tức thời |
| RDB snapshot | Có ảnh chụp dữ liệu theo thời điểm snapshot | Những ghi sau snapshot chắc chắn còn sau crash |
| Replication | Tăng khả năng phục vụ và tạo bản sao | ACK primary biến thành commit đồng thuận toàn cluster |
| `WAIT` | Đợi mức phản hồi replication nhất định | Độ bền fsync và bảo đảm failover tuyệt đối |
| TTL | Tự hết hạn dữ liệu theo chính sách cache | Đảm bảo bản ghi nghiệp vụ có thẩm quyền tồn tại |

Với cấu hình và phiên bản Redis hỗ trợ những cơ chế chờ persistence bổ sung, cần xem chính xác hợp đồng lệnh và topology trước khi dùng. Không nhập nhằng **ACK replication** với **ACK lưu bền**.

### 5.4. Cache không được quyết định một giao dịch đã hoàn tất

Ví dụ hệ bán hàng:

~~~text
MongoDB: order PAID (nguồn có thẩm quyền)
Redis:   order NEW  (cache chưa được invalidated)
~~~

Với trang danh sách đơn hàng cho người dùng, dữ liệu cũ trong thời gian ngắn có thể chấp nhận được nếu hợp đồng chỉ yêu cầu gần thời gian thực. Nhưng với endpoint “cho phép xuất hàng nếu đã thanh toán”, **không nên dựa độc quyền vào cache chưa có bảo đảm độ mới**.

Giải pháp thường là ghi nguồn trước, phát sự kiện qua outbox/CDC, dùng consumer idempotent để invalidation hoặc cập nhật cache và **đọc nguồn** khi ra quyết định nghiệp vụ quan trọng.

## 6. Cassandra: `ONE`, `QUORUM`, `ALL` không có nghĩa “mọi nơi đã mới”

Cassandra sử dụng nhiều replica cho một partition theo **replication strategy**, và ứng dụng có thể chọn **consistency level** cho mỗi truy vấn đọc hoặc ghi. Đây là mô hình khác MongoDB replica set nhưng rất phù hợp để phân biệt mức ACK.

### 6.1. Ví dụ RF = 3 trên một datacenter

Giả sử một partition có ba replica A, B và C:

| Consistency level của WRITE | Điều kiện trực giác với RF=3 | Đánh đổi |
| --- | --- | --- |
| `ONE` | Một replica đáp ứng điều kiện ghi | Độ trễ/khả năng sẵn sàng thường tốt hơn; ít replica xác nhận hơn |
| `QUORUM` | Đa số replica: 2/3 | Đợi nhiều replica hơn; không phải toàn bộ |
| `ALL` | Đợi tất cả 3 replica liên quan | Điều kiện chặt hơn, giảm sẵn sàng nếu một replica không đáp ứng |
| `LOCAL_QUORUM` | Quorum trong datacenter địa phương | Phụ thuộc RF tại datacenter đó; không nói remote DC đã bắt kịp |

Trong triển khai nhiều datacenter, phải xác định RF **theo từng datacenter**, kiểu replication strategy và sự khác biệt giữa `QUORUM`, `LOCAL_QUORUM`, `EACH_QUORUM`. Ví dụ `LOCAL_QUORUM` không chứng minh các replica ở datacenter xa đã áp dụng bản ghi.

**Lưu ý:** phép đếm số node ACK ở đây là cách diễn giải mức consistency phổ biến trong Cassandra, không phải cam kết rằng dữ liệu đã được sao lưu ngoài cluster, mọi bảng projection đã đồng bộ hoặc mọi consumer đã đọc thấy giá trị mới.

### 6.2. Read CL và Write CL phải được cân nhắc cùng nhau

Với RF = 3, một cách hiểu quen thuộc là chọn `W = QUORUM (2)` và `R = QUORUM (2)` để có **giao nhau giữa tập replica tham gia**. Công thức trực giác:

\[
R + W > RF
\]

Khi các điều kiện của mô hình replica và thao tác được thỏa mãn, điều này giúp tránh một phép đọc chỉ gặp các bản sao hoàn toàn không tham gia ghi.

Nhưng **không được suy ra tự động rằng mọi thao tác đã tuyến tính hóa theo thời gian thực**:

- Cassandra thông thường dùng cơ chế đối chiếu phiên bản theo timestamp và các quy tắc giải quyết xung đột; ghi đồng thời hoặc timestamp sai có thể làm kết quả khác kỳ vọng nghiệp vụ.
- Trạng thái replica, topology, repair, read reconciliation, timeout và loại thao tác ảnh hưởng hành vi cụ thể.
- Thao tác **lightweight transaction (LWT)** dùng cơ chế điều kiện/đồng thuận riêng, không đồng nghĩa chỉ tăng CL của một regular write.
- Bảng đọc khác hoặc dữ liệu được sao chép ngoài Cassandra không nằm trong cùng bất biến quorum của partition nguồn.

Vì vậy, bất biến kiểu “không được tạo hai đơn có cùng mã” không nên chỉ dựa vào `QUORUM`. Cần dùng khóa/bảng và thao tác có điều kiện phù hợp, kiểm tra `[applied]` của LWT và thiết kế idempotency.

### 6.3. CQL theo mẫu truy vấn

~~~sql
CREATE TABLE orders_by_id (
    tenant_id text,
    order_id uuid,
    status text,
    version bigint,
    PRIMARY KEY ((tenant_id, order_id))
);
~~~

Lệnh ghi:

~~~sql
UPDATE orders_by_id
SET status = 'PAID', version = 8
WHERE tenant_id = 'shop-a'
  AND order_id = d2c0f959-d9a6-4307-a44e-aa1396d0501c
IF version = 7;
~~~

`IF version = 7` là một **conditional update (LWT)**, khác với regular update chỉ mang CL `QUORUM`. Khi LWT trả `[applied] = false`, điều kiện không đạt: có thể đã có bản ghi mới hơn. Khi timeout, không được mặc định `[applied] = false` vì kết quả lúc đó có thể chưa rõ.

### 6.4. Java Driver 4: chọn CL cho từng lời gọi

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.UUID;

final class CassandraOrderReader {
    private final CqlSession session;
    private final PreparedStatement statement;

    CassandraOrderReader(CqlSession session) {
        this.session = session;
        this.statement = session.prepare("""
            SELECT status, version
            FROM orders_by_id
            WHERE tenant_id = ? AND order_id = ?
            """);
    }

    Row readWithLocalQuorum(String tenantId, UUID orderId) {
        BoundStatement bound = statement
                .bind(tenantId, orderId)
                .setConsistencyLevel(
                        DefaultConsistencyLevel.LOCAL_QUORUM);
        return session.execute(bound).one();
    }
}
~~~

Ví dụ này giả định schema như phần trên và cấu hình RF tại datacenter phù hợp. Trong hệ thống thật cần:

- Chọn **read consistency** theo độ mới cần thiết, không chỉ theo chi phí request.
- Cấu hình request deadline, retry policy và execution profile có kiểm soát.
- Với write conditional/LWT, dùng thêm **serial consistency** phù hợp để diễn đạt điều kiện của LWT; không áp dụng máy móc regular CL cho mọi thao tác điều kiện.
- Kiểm tra cả kết quả rỗng, lỗi unavailable/timeout và trường hợp dữ liệu đã được ghi ở một phần replica.

### 6.5. Tại sao `ALL` cũng không đồng nghĩa đồng bộ mọi bản sao của ứng dụng?

Giả sử một ghi Cassandra đạt `ALL` cho partition `orders_by_id`. Điều này không nói rằng:

- Redis cache đã được làm mới.
- Bảng `orders_by_customer_day` do một consumer cập nhật đã bắt kịp.
- Kafka consumer xử lý xong sự kiện.
- Neo4j graph đã cập nhật quan hệ liên quan.
- Các snapshot backup ngoài cluster đã chứa thay đổi.

Tương tự, một write đạt `LOCAL_QUORUM` không đồng nghĩa mọi datacenter khác đã bắt kịp, ngay cả khi quá trình sao chép thường tiếp tục sau ACK.

## 7. Neo4j: transaction được xác nhận và bookmark cho đọc nhân quả

Neo4j có cách triển khai replication, transaction và routing phụ thuộc **phiên bản, edition và topology**. Với cluster, client có thể gửi transaction ghi đến một thành viên phù hợp, sau đó đọc qua những thành viên khác.

### 7.1. ACK giao dịch không phải ACK từ mọi nơi đọc

Một transaction ghi quan hệ:

~~~cypher
MATCH (o:Order {tenantId: $tenantId, uid: $orderId})
MATCH (s:Shipment {tenantId: $tenantId, uid: $shipmentId})
MERGE (o)-[:HAS_SHIPMENT]->(s)
RETURN o.uid AS orderId;
~~~

Khi transaction commit thành công, ứng dụng nhận kết quả theo các bảo đảm của cluster và cấu hình triển khai tương ứng. Điều đó không chứng minh rằng **mọi read replica hoặc consumer bên ngoài** đã áp dụng transaction và có thể trả kết quả mới ngay.

Đặc biệt, nếu ứng dụng dùng **read routing** để giảm tải node phục vụ ghi, một đọc kế tiếp có thể được thực hiện trên thành viên còn trễ.

### 7.2. Bookmark giúp nối mạch nhân quả giữa các session

Neo4j Driver hỗ trợ **bookmark**, biểu diễn tiến độ giao dịch được ghi nhận theo contract của driver. Khi session ghi thành công, ứng dụng có thể chuyển bookmark sang một session đọc liên quan để driver/cluster bảo đảm tính thứ tự nhân quả phù hợp hoặc chờ thành viên đọc bắt kịp.

~~~text
Session A (WRITE)
  -> CREATE/UPDATE quan hệ
  -> transaction commit
  -> nhận bookmark B

Session B (READ, truyền bookmark B)
  -> đợi nơi đọc đáp ứng tiến độ B nếu cần
  -> đọc quan hệ sau giao dịch A
~~~

Một bookmark **không tạo ra đồng bộ xuyên MongoDB/Redis/Cassandra**, không bảo đảm đọc tất cả các transaction đồng thời mới nhất nếu chúng không nằm trong quan hệ nhân quả được theo dõi, và không thay thế permission/constraint của graph.

Với API có yêu cầu read-your-writes, ứng dụng có thể dùng bookmark manager hoặc truyền bookmark theo chuỗi thao tác theo khả năng phiên bản driver. Cần đo khả năng **tăng latency khi reader đợi catch-up**; thời hạn chờ vẫn phải có giới hạn.

### 7.3. Constraint và tính nhất quán nghiệp vụ là vấn đề khác

Một transaction Neo4j được ACK ở mức mong muốn không đồng nghĩa dữ liệu nghiệp vụ chắc chắn hợp lệ. Nếu `Order.uid` phải duy nhất, hãy tạo uniqueness constraint thích hợp. Nếu quan hệ `HAS_SHIPMENT` phải tuân theo trạng thái đơn, cần validation và transaction kết hợp điều kiện. **Độ bền/replication** không thay cho **kiểm soát invariant**.

## 8. Bốn hệ thống, bốn kiểu bằng chứng về ACK

| Công nghệ | Một dạng ACK điển hình | Điều thường còn có thể xảy ra sau ACK | Cách đọc cần suy nghĩ thêm |
| --- | --- | --- | --- |
| MongoDB | Primary (`w:1`) hoặc majority (`w:"majority"`) xác nhận | Secondary khác chưa áp dụng; cache/projection ngoài cluster trễ | Read preference, read concern, session/causal consistency |
| Redis | Primary xử lý lệnh; `WAIT` có thể đợi thêm replica | Replication/persistence/failover có giới hạn; cache khác chưa cập nhật | Đọc replica có thể stale; nguồn có thẩm quyền nằm ngoài Redis |
| Cassandra | `ONE`, `LOCAL_QUORUM`, `QUORUM`, `ALL` theo topology | Replica ngoài scope/remote hoặc bảng đọc ngoài partition chưa cập nhật | Read CL, reconciliation, partition key, LWT khi có điều kiện |
| Neo4j | Transaction commit theo hợp đồng cluster/edition | Read member chưa bắt kịp, ứng dụng khác chưa đồng bộ | Read routing, bookmark, transaction boundary |

**Không xếp hạng các hệ chỉ bằng chữ `MAJORITY`, `QUORUM` hoặc `ALL`.** Hợp đồng chính xác cần xét thuật toán replication, loại thao tác, phạm vi datacenter, cấu hình persistence, đường đọc và phiên bản sản phẩm.

### 8.1. Độ mạnh thường đánh đổi với latency và availability

Yêu cầu ACK từ nhiều node có thể:

- Giảm rủi ro xác nhận quá sớm trước một số loại sự cố.
- Buộc thao tác chờ node chậm hoặc mạng giữa datacenter.
- Khi số node khỏe không đủ, trả lỗi/timeout thay vì xác nhận sớm.
- Tăng tail latency p95/p99 nếu replica có độ trễ không đều.

Không nên chọn `ALL` chỉ vì tên nghe “an toàn nhất”. Nếu một replica đang bảo trì khiến mọi ghi quan trọng bị treo, tổn thất về availability có thể vượt lợi ích. Lựa chọn cần xuất phát từ **RPO, RTO, SLO, phạm vi lỗi** và mức chấp nhận dữ liệu cũ của nghiệp vụ.

## 9. Khi timeout: kết quả ghi có thể chưa rõ

Đây là một trong những rủi ro lớn nhất khi ứng dụng Java truy cập kho dữ liệu phân tán.

~~~mermaid
sequenceDiagram
    participant Client as Java service
    participant DB as Database
    Client->>DB: UPDATE order status=PAID
    DB->>DB: Áp dụng thay đổi
    Note over Client,DB: Mạng gián đoạn trước khi ACK về đến client
    DB--xClient: ACK thất lạc
    Note over Client: Client nhận timeout, không biết đã ghi hay chưa
~~~

Có ít nhất ba trường hợp:

1. Lệnh chưa đến database: không có thay đổi.
2. Lệnh đã được một phần hệ thống áp dụng nhưng chưa đạt mức ACK yêu cầu.
3. Lệnh đã đạt mức ACK/commit yêu cầu, chỉ phản hồi bị thất lạc.

Client thường **không thể phân biệt chắc chắn** các trường hợp này chỉ bằng một exception timeout. Vì vậy:

- **Không** suy ra timeout = database không ghi.
- **Không** tự sinh một `orderId` mới và tạo lại đơn ngay lập tức.
- **Không** retry vô hạn một toán tử tăng bộ đếm hoặc phát thông báo thanh toán.
- Cần truy vấn trạng thái theo ID ổn định, kiểm tra version hoặc tra cứu bảng idempotency.

### 9.1. Idempotency khác write concern

Write concern hỏi “bao nhiêu phần hệ thống cần ACK để trả thành công”. **Idempotency** hỏi “gửi lại cùng yêu cầu có tạo thêm tác động hay không”.

Ví dụ:

~~~text
POST /orders/o-117/pay
Idempotency-Key: pay-shop-a-o-117-v7

Nếu cùng yêu cầu được gửi lại:
  - Trả về kết quả đã xử lý, nếu đã hoàn tất.
  - Hoặc trả trạng thái đang xử lý theo hợp đồng.
  - Không thu tiền lần thứ hai.
~~~

Tùy hệ thống, idempotency key thường cần scope theo tenant, loại thao tác, payload fingerprint và chính sách lưu kết quả đủ bền vững. Một `SET NX` với TTL ngắn trong cache Redis **không tự bảo đảm** tính idempotent bền vững cho nghiệp vụ thanh toán.

### 9.2. Version giúp tránh mất cập nhật

Giả sử đơn ở `version = 7`. Hai request đều muốn thay đổi nó:

~~~text
Request A: WHERE id=o-117 AND version=7
Request B: WHERE id=o-117 AND version=7
~~~

Với thao tác điều kiện nguyên tử phù hợp:

- Một yêu cầu có thể cập nhật version thành 8.
- Yêu cầu còn lại không được âm thầm ghi đè phiên bản 8 bằng snapshot cũ.
- Ứng dụng đọc lại trạng thái và trả xung đột có nghĩa.

**Version/conflict detection** không được thay bằng majority ACK. Một thao tác ghi được sao chép đến mọi replica vẫn có thể là **một cập nhật sai nghiệp vụ** nếu người gọi dùng dữ liệu cũ hoặc bỏ kiểm tra điều kiện.

### 9.3. Retry chỉ an toàn nếu thao tác an toàn

| Loại thao tác | Retry sau timeout | Chú ý |
| --- | --- | --- |
| Đọc theo ID | Thường có thể | Deadline tổng, backoff và cấp đọc phù hợp |
| Ghi cùng ID và cùng payload bằng overwrite xác định | Có thể nếu invariant/idempotency được thiết kế đúng | Không sinh side effect ngoài khác nhau theo lần gọi |
| MongoDB `$inc` / Redis `INCR` | Không tự động | Có thể cộng hai lần |
| Tạo bản ghi ID ngẫu nhiên mỗi retry | Không an toàn | Dễ nhân bản thực thể |
| Cassandra conditional write | Cần xem kết quả và đối soát | Timeout không cho biết `[applied]` |
| Neo4j transaction callback có retry | Có thể theo khả năng driver | Callback không gửi email/ghi hệ khác không idempotent |
| Invalidate cache theo một key | Thường có thể | Không tạo lại dữ liệu cũ từ event đến sai thứ tự |

Một chính sách retry đúng phải có **giới hạn số lần**, **deadline**, **backoff với jitter**, phân loại lỗi có cấu trúc và kiểm soát số request đang chờ để không làm quá tải cluster đang suy yếu.

## 10. Thiết kế hợp đồng nhất quán ở tầng Java

Không nên để mọi use case gọi một method chung `repository.save()` mà không biết ACK ở mức nào. Một thiết kế rõ hơn tách **mục tiêu nghiệp vụ** và **chi tiết adapter**.

### 10.1. Diễn đạt mức yêu cầu thay vì phơi ra tên cấu hình của từng driver

~~~java
import java.util.UUID;

record TenantId(String value) {}
record OrderId(UUID value) {}

enum WriteRequirement {
    LOW_LATENCY,          // Chấp nhận mức ACK thấp hơn theo contract.
    REPLICATED_DURABLE    // Chờ mức replica/durability đã được quy định.
}

enum ReadRequirement {
    EVENTUAL_OK,          // Có thể đọc cache/replica trễ.
    READ_YOUR_WRITES,     // Cần giữ ngữ cảnh ghi trước đó.
    AUTHORITATIVE         // Ưu tiên nguồn/đường đọc có thẩm quyền.
}

record WriteReceipt(
        OrderId id,
        long newVersion,
        WriteRequirement requirementSatisfied) {}

interface OrderConsistencyPort {
    WriteReceipt markPaid(
            TenantId tenant, OrderId id,
            long expectedVersion,
            String idempotencyKey,
            WriteRequirement requirement);
}
~~~

`WriteRequirement.REPLICATED_DURABLE` chỉ là **nhãn chính sách ứng dụng**. Mỗi adapter phải định nghĩa chính xác sự ánh xạ của nó (ví dụ MongoDB majority+journal, hoặc consistency level cụ thể trên Cassandra); không được gán nhãn này nếu backend **không cung cấp mức bảo đảm đã định nghĩa**. Redis cache không nên được tuyên bố cung cấp sự bảo đảm tương đương một giao dịch nguồn bền vững chỉ nhờ `WAIT`.

Trường `requirementSatisfied` trong `WriteReceipt` nói điều kiện của **lời gọi ghi** đã đạt, không nói tất cả replica và consumer ngoài hệ đã đồng bộ. Nếu cần thể hiện kết quả ghi chưa rõ, dùng **một loại outcome riêng**, không tạo `WriteReceipt` giả.

### 10.2. Kết quả thành công, thất bại điều kiện và kết quả chưa rõ

~~~java
sealed interface WriteOutcome
        permits Applied, Conflict, UnknownOutcome {}

record Applied(long version) implements WriteOutcome {}
record Conflict(String reason) implements WriteOutcome {}
record UnknownOutcome(String operationId) implements WriteOutcome {}
~~~

Ví dụ:

- **Applied:** driver/adapter đã xác nhận thao tác đạt hợp đồng ACK yêu cầu.
- **Conflict:** một điều kiện cập nhật chắc chắn không đạt, chẳng hạn optimistic locking không khớp.
- **UnknownOutcome:** timeout/ngắt kết nối khiến ứng dụng không biết ghi đã commit chưa; cần đối soát bằng `operationId` và idempotency key.

Không gộp `UnknownOutcome` vào `Conflict` hay “not found”. Với nghiệp vụ có thu tiền hoặc cấp phát tồn kho, sai lầm này có thể tạo tác động kép nghiêm trọng.

### 10.3. Đường đọc sau ghi phải có contract

Một service có thể đặt chính sách:

~~~text
POST /orders/o-117/pay
  - Ghi vào nguồn có điều kiện và mức ACK phù hợp.
  - Trả version=8 và operationId.

GET /orders/o-117?consistency=authoritative
  - Đọc nguồn theo điều kiện có thẩm quyền.
  - Không đọc cache/projection không bảo đảm version >= 8.

GET /orders/o-117/summary
  - Có thể đọc Redis nếu chấp nhận trễ vài giây.
  - Kèm metadata/cache age nếu contract yêu cầu.
~~~

Không nên cho client tự chọn một mức bảo đảm mạnh mà backend không hỗ trợ. Nếu request yêu cầu đọc sau ghi nhưng không có cách truyền session/bookmark/version hoặc định tuyến đọc phù hợp, hệ thống phải **nêu giới hạn hoặc từ chối** thay vì trả kết quả cũ như thể đã bảo đảm.

### 10.4. Việc chọn mức ACK là quyết định của use case

| Chức năng | Mức ghi/đọc nên cân nhắc | Lý do |
| --- | --- | --- |
| Thanh toán, trừ tồn kho | Ghi có điều kiện và độ bền rõ; đọc nguồn đủ mới | Không được xử lý lặp hoặc quyết định từ bản cũ |
| Lưu giỏ hàng | Có thể chọn độ trễ thấp hơn tùy RPO và giá trị giỏ hàng | Chấp nhận đánh đổi có kiểm soát |
| Cache hiển thị tên sản phẩm | Đọc eventual từ Redis | Dữ liệu stale trong thời gian ngắn có thể chấp nhận |
| Timeline hoạt động | Có thể đọc projection có lag nếu API công bố | Ưu tiên khả năng mở rộng và throughput |
| Quản trị quyền truy cập | Dựa trên nguồn/chính sách cập nhật quyền đủ mới | Dữ liệu trễ có thể gây rò rỉ |

Đây là ví dụ về cách đặt câu hỏi, **không phải bảng cấu hình mặc định** cho mọi tổ chức. RPO/RTO, loại dữ liệu, topology và yêu cầu pháp lý mới quyết định mức cụ thể.

## 11. Đo replication lag và kiểm thử lỗi mạng

### 11.1. Nên quan sát gì?

| Chỉ số | Mục đích |
| --- | --- |
| **Write acknowledgement latency** p50/p95/p99 | Đo chi phí đạt mức ACK yêu cầu |
| **Replication/apply lag** theo node/nhóm | Biết replica nào đang chậm bắt kịp |
| **Read freshness/observed version** | Xác nhận client đọc thấy bản đủ mới |
| **Write concern / consistency timeout** | Biết số ghi chưa đạt mức ACK trong thời hạn |
| **Unavailable/quorum errors** | Phát hiện khi không đủ node thỏa điều kiện |
| **Unknown write outcomes** | Theo dõi số thao tác cần đối soát |
| **Retry count, retry budget** | Phát hiện retry storm |
| **Cache/projection lag** | Khác với replication lag của database nguồn |
| **Failover duration và rollback/reconciliation** | Đánh giá hành vi khi leader/primary thay đổi |

**Không đo mỗi độ trễ của API rồi kết luận cluster đã đồng bộ.** Một API nhanh có thể vì chỉ đợi primary; một API chậm có thể do node quorum xa hoặc do retry. Cần quan sát **điều kiện acknowledgement đã chọn** và **độ mới ở đường đọc thực tế**.

### 11.2. Bài kiểm thử mất kết nối

Trong môi trường thử nghiệm được cấp quyền, chuẩn bị ba loại dữ liệu:

1. Một lệnh **ghi có điều kiện** theo ID và `version`.
2. Một lệnh **đọc qua primary/leader hoặc mức đọc mạnh được hỗ trợ**.
3. Một lệnh **đọc qua replica/cache/projection** có thể trễ.

Thực hiện các kịch bản:

| Kịch bản | Điều cần quan sát | Tiêu chí đạt |
| --- | --- | --- |
| Tách một replica ra khỏi mạng trước ghi | Mức ACK nào vẫn thành công? | Kết quả đúng với mức cấu hình; không báo đồng bộ toàn bộ |
| Làm chậm một replica | p95/p99 ACK và độ mới đọc | Không hứa latency/độ mới ngoài hợp đồng |
| Đứt kết nối sau khi server xử lý ghi | Client nhận timeout | Có trạng thái unknown và đối soát idempotent |
| Đổi primary/leader sau `w:1` hoặc mức tương đương | Bản ghi có thể cần đối soát? | Không giả định ghi yếu luôn bền |
| Đọc một replica chưa bắt kịp | Có thể nhận bản cũ? | Đường đọc mạnh tránh trả kết quả vi phạm contract |
| Projection/cache cập nhật trễ | Dữ liệu UI và dữ liệu nghiệp vụ lệch | Use case quan trọng đọc đúng nguồn |
| Consumer nhận sự kiện hai lần/sai thứ tự | Trạng thái cuối có bị đảo lùi? | Dùng version và xử lý idempotent |

Không gây sự cố trên production chỉ để minh họa. Với MongoDB/Cassandra/Neo4j, kiểm thử phải dùng phiên bản, topology và cấu hình thực tế tương đương hệ dự kiến; mock không thể chứng minh replication/failover behavior.

### 11.3. Định nghĩa SLO cho dữ liệu mới

Một yêu cầu như “dữ liệu phải đồng bộ nhanh” khó kiểm chứng. Nên viết thành hai phần:

~~~text
Acknowledgement SLO:
  99% write đạt điều kiện ACK được chọn trong ngân sách 500 ms.

Read freshness SLO:
  99% lượt đọc qua projection nhìn thấy version mới
  trong vòng 3 giây sau ACK thành công của nguồn.
~~~

Các ngưỡng trên **chỉ là ví dụ**; phải được hiệu chỉnh theo tải, khu vực địa lý và mức độ ảnh hưởng của dữ liệu cũ. Ngoài p99, nên xác định hành vi khi SLO không đạt: fallback đọc nguồn, trả “đang xử lý”, chặn thao tác nhạy cảm hoặc cảnh báo vận hành.

## 12. Tình huống tổng hợp: đơn hàng, tồn kho và mô hình đọc

Một hệ thống thương mại điện tử dùng:

- **MongoDB:** lưu đơn hàng và trạng thái thanh toán có thẩm quyền.
- **Redis:** cache tóm tắt đơn để giao diện hiển thị nhanh.
- **Cassandra:** ghi sự kiện theo dõi tiến trình xử lý và các bảng đọc theo thời gian.
- **Neo4j:** lưu quan hệ giữa đơn, lô hàng và tuyến vận chuyển.

Người dùng vừa thanh toán đơn `o-117`. Sau khi Java service ghi MongoDB và trả `200 OK`, giao diện danh sách đọc Redis vẫn hiển thị `NEW`. Cùng lúc, Neo4j chưa có quan hệ lô hàng; bảng theo dõi Cassandra chưa nhận được sự kiện mới.

### 12.1. Câu hỏi

1. ACK của MongoDB `w:"majority"` chứng minh điều gì? Nó có chứng minh Redis, Cassandra và Neo4j đã đồng bộ không?
2. Nếu dùng `readPreference: secondary` ngay sau majority write, có thể đọc thấy `NEW` không? Cần thay đổi điều gì nếu API hứa read-your-writes?
3. Nếu Redis `SET` thành công, `WAIT 1 1000` trả `1`, có thể kết luận dữ liệu Redis bền vững sau mọi failover không?
4. Với Cassandra RF=3 trong một DC, `ONE` khác `QUORUM` thế nào? `LOCAL_QUORUM` có đảm bảo mọi replica ở datacenter khác đã cập nhật không?
5. Nếu Java nhận timeout khi ghi nhưng phiên bản MongoDB đã tăng từ 7 lên 8, nên làm gì trước khi retry?
6. Neo4j bookmark giúp giải quyết điều gì? Tại sao nó không thay thế idempotent consumer cập nhật các hệ khác?
7. Hãy thiết kế tiêu chí để biết một lần thanh toán đã hoàn tất về mặt nghiệp vụ, tách khỏi trạng thái “mọi mô hình đọc đã hội tụ”.

### 12.2. Hướng giải

**Câu 1:** `w:"majority"` đợi điều kiện xác nhận ghi trong MongoDB replica set theo policy; không đợi toàn bộ secondary và không chạm đến Redis/Cassandra/Neo4j. **Một lời gọi ghi thành công là thành công theo hợp đồng của nơi ghi**, không phải một transaction phân tán xuyên mọi thành phần.

**Câu 2:** có thể. Secondary chưa bắt kịp vẫn có thể trả bản cũ. Nếu endpoint cần read-your-writes, chọn đường đọc đủ độ mới (ví dụ primary cùng concern/session phù hợp) hoặc dùng causal session với đúng điều kiện và giới hạn thời gian; không đọc tùy ý cache/projection trễ.

**Câu 3:** không. `WAIT` giúp chờ phản hồi replication theo offset, không chứng minh đã fsync ở mọi node hoặc không thể mất ghi trong mọi sự cố/failover.

**Câu 4:** RF=3, `ONE` chờ một replica, `QUORUM` chờ đa số hai replica. `LOCAL_QUORUM` chỉ xét datacenter địa phương và RF tại đó; không cho phép kết luận các replica remote đã bắt kịp. Đối với một dữ liệu nguồn cần read consistency, phải cân nhắc kết hợp R và W trong đúng phạm vi.

**Câu 5:** timeout tạo kết quả chưa rõ. Dùng cùng `operationId`/idempotency key, đọc lại bản ghi nguồn theo ID và kiểm tra trạng thái/version trước khi thực hiện lại. Nếu thanh toán có side effect tới cổng thanh toán, phải tra trạng thái giao dịch qua hợp đồng idempotency của hệ thanh toán chứ không chỉ dựa vào version ở MongoDB.

**Câu 6:** bookmark giúp nối thứ tự nhân quả giữa các session Neo4j và có thể yêu cầu reader chờ tiến độ transaction cần thiết. Nó không điều khiển Redis hoặc Cassandra và không làm các sự kiện gửi lại trở thành tự động idempotent.

**Câu 7:** trước hết định nghĩa **nguồn bảo vệ bất biến thanh toán** và điều kiện thành công (ví dụ xác nhận từ provider, ghi kết quả và trạng thái đơn có bảo vệ idempotency/version). Khi nguồn đã đạt điều kiện đó, trả kết quả nghiệp vụ tương ứng. Redis/Cassandra/Neo4j có thể được cập nhật sau qua outbox/CDC; theo dõi `projectionLag` và cho phép đọc nguồn để xác minh giao dịch quan trọng. Đừng chuyển trạng thái thanh toán về “chưa thành công” chỉ vì cache còn cũ.

### 12.3. Mở rộng bài tập

Hãy định nghĩa một bảng kiểm tra:

| Mẫu truy vấn/lệnh | Nguồn dữ liệu | Mức ACK/độ mới yêu cầu | Hành vi khi replica/projection trễ |
| --- | --- | --- | --- |
| Thanh toán đơn | Nguồn nghiệp vụ và đối tác thanh toán | Ghi có điều kiện, idempotency và độ bền đã chọn | Không suy ra từ cache; đối soát khi timeout |
| Xem chi tiết đơn vừa thanh toán | MongoDB hoặc đường đọc đủ mới | Read-your-writes | Đọc nguồn/session nhân quả phù hợp |
| Xem danh sách đơn trên trang chủ | Redis projection | Eventual trong SLO công bố | Có thể hiển thị trạng thái cũ và cập nhật sau |
| Báo cáo sự kiện theo giờ | Cassandra bảng đọc | Chấp nhận lag có giới hạn | Ghi nhận độ trễ và watermark |
| Xem tuyến vận chuyển vừa gán | Neo4j | Causal read theo bookmark nếu cần | Chờ catch-up hoặc báo đang đồng bộ |

Người học nên tự lựa chọn SLO, timeout, retry budget và cấu hình trên **topology giả định cụ thể**, rồi mô tả thí nghiệm chứng minh từng lời hứa.

## Kết luận

**Mức xác nhận ghi** chỉ trả lời liệu thao tác đã đạt điều kiện ACK mà client và backend yêu cầu hay chưa. Nó **không tự khẳng định mọi bản sao, cache, projection hay hệ thống khác đã áp dụng dữ liệu mới**. MongoDB phân biệt `w:1`/`majority` và read concern; Redis có replication bất đồng bộ và `WAIT` với giới hạn rõ; Cassandra dùng consistency level gắn với RF và topology; Neo4j dùng transaction cùng bookmark để nối mạch đọc nhân quả. Khi viết ứng dụng Java, hãy thiết kế **cả đường ghi lẫn đường đọc**, giữ ID/version và idempotency, phân loại timeout là kết quả có thể chưa rõ, đo replication lag và chỉ tuyên bố mức bảo đảm đã được kiểm chứng trên cấu hình thực tế.
