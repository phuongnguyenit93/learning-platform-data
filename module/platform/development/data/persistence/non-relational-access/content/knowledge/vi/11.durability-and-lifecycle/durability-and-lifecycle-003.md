# Độ bền trên một nút khác với khả năng sống sót khi mất nhiều nút

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — truy cập dữ liệu NoSQL từ Java qua MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph), cùng những đánh đổi về chỉ mục, tính nhất quán, giao dịch, mở rộng và xử lý lỗi.  
> **Chương:** Độ bền và vòng đời. Bài này phân biệt **một nút đã ghi dữ liệu bền xuống thiết bị lưu trữ** với **cả hệ thống vẫn giữ được dữ liệu khi một hoặc nhiều nút bị mất**, đồng thời làm rõ thời điểm xác nhận ghi, sao chép, failover, backup và phục hồi.

Giả sử API Java tạo đơn hàng `ord-104` và nhận thông báo “ghi thành công”. Vài giây sau, máy chủ dữ liệu bị mất điện. Đơn hàng còn hay không? Nếu ổ đĩa của cả máy bị hỏng? Nếu hai máy trong cụm ba nút cùng biến mất? Nếu toàn bộ vùng triển khai bị ngắt? Câu trả lời **không thể suy ra chỉ từ việc lệnh `insertOne`, `SET` hay `CREATE` trả thành công**: nó phụ thuộc cơ chế ghi xuống đĩa, phạm vi sao chép đã xác nhận, cấu trúc cụm và kiểu sự cố.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **độ bền cục bộ** (local durability), **độ bền nhờ replica**, **khả năng sẵn sàng khi failover**, **backup** và **khả năng phục hồi sau thảm họa**.
2. Giải thích các mốc của một thao tác ghi: nhận request, lưu trong bộ nhớ, ghi log, `fsync`, sao chép, xác nhận quorum và phản hồi ứng dụng.
3. Đọc chính xác ý nghĩa của MongoDB `writeConcern`/journal, Redis AOF/RDB/`WAIT`, Cassandra commit log/replication factor/consistency level và Neo4j transaction log/cluster.
4. Không đánh đồng ACK, consistency, isolation, replication, backup và số node đang hoạt động; nêu rõ **những sự cố mà một bảo đảm thực sự chịu được**.
5. Thiết kế Java client xử lý timeout sau khi ghi, retry/idempotency, cập nhật cache và phục hồi mà không tự nhân đôi hiệu ứng nghiệp vụ.
6. Lập ma trận mất một nút, nhiều nút, một vùng, hỏng ổ đĩa và lỗi logic; đo RPO/RTO và thử khôi phục từ bản sao lưu.

## 2. Cần phân biệt năm câu hỏi về dữ liệu “còn sống”

| Câu hỏi | Khái niệm | Ví dụ |
| --- | --- | --- |
| **Sau khi server process crash, ghi đã ACK có còn không?** | Độ bền tại nút, transaction/append log và quy tắc flush | Data đã bền trên ổ đĩa có thể replay sau restart |
| **Nếu mất hẳn một máy/ổ đĩa, dữ liệu còn ở đâu khác?** | Replication/failure domain | Ít nhất một replica khác đã lưu bản ghi cần thiết |
| **Nếu nhiều máy mất cùng lúc, dữ liệu có thể phục hồi đủ không?** | Số bản sao, quorum và phân bố replica | Cụm ba nút có hai nút lưu ghi chưa chắc chịu được mất tùy ý hai nút |
| **Dữ liệu còn nhưng hệ có phục vụ request ngay không?** | Availability, leader election, routing | Dữ liệu còn trên một replica nhưng quorum bầu leader bị mất |
| **Nếu xóa nhầm hoặc ransomware làm hỏng toàn bộ replica?** | Backup, versioning, point-in-time recovery | Phục hồi từ bản sao độc lập, đã được kiểm chứng |

**Độ bền (durability)** và **sẵn sàng (availability)** không đồng nghĩa. Một cụm có thể tạm ngừng nhận ghi vì không đủ quorum nhưng dữ liệu đã commit vẫn an toàn. Ngược lại, một hệ thống còn trả request sau failover không chứng minh mọi ghi vừa ACK đều còn tồn tại.

### 2.1. Định nghĩa failure model trước khi hứa

Một cam kết kiểu “không mất dữ liệu” thiếu phạm vi. Tối thiểu cần nói rõ:

- **Loại lỗi:** restart process, mất điện, kernel panic, hỏng ổ đĩa, xóa máy ảo, nhiều node cùng mất, mất availability zone, mất region, lỗi vận hành hoặc xóa nhầm.
- **Thời điểm lỗi:** trước/đúng lúc/sau khi ACK; giữa các pha replication hoặc leader election.
- **Số lỗi đồng thời:** một nút bất kỳ, hai nút bất kỳ hay cả một failure domain.
- **Mức xác nhận:** ghi vào RAM, OS page cache, journal/AOF, replica memory, replica disk hay quorum commit theo giao thức?
- **Tập dữ liệu cần giữ:** đơn hàng đã xác nhận, cache có thể tái tạo, event log, backup và dữ liệu đã hết thời hạn lưu giữ.
- **Giới hạn thời gian:** RPO/RTO và yêu cầu ứng dụng có thể đọc lại sau khi cluster được khôi phục.

## 3. Một lệnh ghi đi qua các mốc khác nhau

```mermaid
sequenceDiagram
    participant J as Java application
    participant P as Primary/Coordinator
    participant D as Local disk
    participant R as Replica node
    J->>P: WRITE operationId=R42
    P->>P: Validate và cập nhật state/buffer
    P->>D: Append log; flush theo cấu hình
    P->>R: Replicate hoặc điều phối ghi
    R-->>P: ACK theo cơ chế replica
    P-->>J: ACK theo write concern/CL
    Note over J,R: Mốc ACK và fsync/replica ACK có thể khác thứ tự tùy engine
```

Đây là **mô hình khái niệm**, không phải thứ tự bắt buộc của bốn engine. Một số hệ xác nhận sau nhiều replica; hệ khác có thể trả về trước khi một replica xa nhận dữ liệu; một số thao tác còn chờ transaction log được flush. Điều cần tra trong cấu hình là **mốc nào khiến client được ACK**.

### 3.1. Các lớp ghi phổ biến

| Lớp | Điều đã xảy ra | Nếu xảy ra sự cố |
| --- | --- | --- |
| Bộ nhớ ứng dụng/queue client | Request chưa đến server hoặc chưa xác nhận | Không thể gọi là “đã ghi” |
| RAM/buffer trên server | Server có bản cập nhật nhưng có thể chưa ghi bền | Process/máy mất nguồn có thể làm mất nếu không có log bền |
| OS page cache / append log chưa sync | Có dữ liệu cần flush, nhưng chưa chứng minh nằm bền trên thiết bị | Power loss có thể mất phần chưa được `fsync` |
| Log đã được đồng bộ theo hợp đồng của thiết bị | Có thể replay sau crash cục bộ nếu ổ còn nguyên | **Không** bảo vệ trước mất/ hỏng cả ổ |
| Một hoặc nhiều replica đã nhận ghi | Có nhiều bản sao logic | Replica ACK có thể chỉ là nhận vào bộ nhớ/log chưa fsync tùy hệ |
| Quorum commit theo giao thức | Một tập đủ lớn đã chấp thuận ghi | Giúp chống một số lỗi và chọn leader; không đồng nghĩa backup hay toàn vùng |
| Backup độc lập đã lưu một phiên bản | Có đường phục hồi ngoài cụm online | Backup có thể trễ, lỗi, bị xóa theo retention hoặc không restore được |

**Một nút ghi bền xuống đĩa** là một thuộc tính về crash recovery tại **nút đó**. Nó chưa trả lời việc mất hẳn nút/ổ đĩa. **Nhiều bản sao** nâng khả năng khôi phục trước lỗi phần cứng, nhưng chỉ an toàn trong những kịch bản mà ít nhất một bản sao nhất quán của ghi đã commit còn tồn tại và có cơ chế sử dụng nó đúng.

## 4. Độ bền cục bộ: journal, commit log, AOF, checkpoint

### 4.1. Vì sao cần write-ahead/append-only log?

Nhiều engine cập nhật cấu trúc trong bộ nhớ hoặc các trang dữ liệu, đồng thời ghi tuần tự một **log** để phát lại khi server khởi động lại. Chúng không nhất thiết viết lại toàn bộ file dữ liệu sau từng request.

```text
WRITE -> append log -> ACK theo cấu hình -> flush/checkpoint dữ liệu
                            |
                          crash
                            |
              restart -> replay log -> khôi phục
```

Tên gọi khác nhau:

- MongoDB dùng cơ chế storage engine và journal theo cấu hình triển khai.
- Redis có **AOF** (Append Only File) và/hoặc snapshot **RDB**; hành vi phụ thuộc chế độ persistence.
- Cassandra ghi vào **commit log** và memtable trước khi flush ra SSTable.
- Neo4j sử dụng **transaction log** và checkpoint/store files để khôi phục trạng thái giao dịch.

**Log tồn tại trên đĩa chưa đồng nghĩa bản ghi đã bền**: phải phân biệt append vào cache của hệ điều hành với flush/sync xuống thiết bị; hệ thống còn phụ thuộc độ tin cậy của ổ/volume và bộ điều khiển lưu trữ.

### 4.2. Từ khóa cần hiểu

- **`fsync`/flush:** Yêu cầu đồng bộ dữ liệu ghi xuống thiết bị theo semantics của hệ điều hành, hệ thống file và phần cứng; không thay thế kiểm chứng chất lượng tầng lưu trữ.
- **Checkpoint/snapshot:** Tạo điểm nền để rút ngắn replay hoặc phục hồi; snapshot định kỳ có thể bỏ lỡ thay đổi sau mốc chụp.
- **Write-ahead log (WAL):** Log được ghi theo quy tắc trước khi dữ liệu chính được cập nhật bền; mục tiêu là recovery và/hoặc replication.
- **Replication:** Sao chép state/log sang node khác. Việc replica nhận dữ liệu **chưa chắc đã fsync**.
- **Acknowledgement:** Thông báo tới client theo mức bảo đảm đã cấu hình, **không** phải một chuẩn chung của mọi driver.
- **Failover:** Chuyển vai trò/định tuyến sang node khác; việc failover thành công không nói đủ về ghi nào đã bền trước đó.

## 5. Replication, quorum và mất nhiều nút

Giả sử có ba replica `A`, `B` và `C`, mỗi replica đặt trên một máy riêng:

```text
RF = 3
Ghi X đã được xác nhận trên A và B
C chưa nhận X
```

Kết quả theo tình huống:

| Sự cố sau ACK | Trạng thái có thể có | Kết luận đúng |
| --- | --- | --- |
| Chỉ A mất, B và C còn | B có X | X còn bản sao để phục hồi nếu giao thức/khả năng truy cập cho phép |
| Chỉ C mất, A và B còn | A, B có X | Không mất X vì C chưa có X cũng không quan trọng |
| Cùng lúc A và B mất | Chỉ C còn, chưa có X | **Không thể khẳng định X còn** chỉ từ “hai replica đã ACK” |
| Hai nút bất kỳ mất | Có thể chỉ còn một bản sao tùy chọn | Độ bền trước *mọi cặp lỗi* cần giả định mạnh hơn về bản sao bền |
| A và B cùng AZ, AZ đó mất | C chưa có X | Phân bố ba máy chưa bảo vệ X nếu failure domain đặt sai |
| Các node không mất nhưng mạng bị chia | Dữ liệu vẫn có thể tồn tại ở nhiều phía | Hệ có thể từ chối ghi/đọc để tránh vi phạm nhất quán |

Một **quorum 2/3** giúp các tập quorum có giao nhau, điều rất hữu ích cho các giao thức điều phối/đồng thuận. Nhưng **không được biến công thức quorum thành lời hứa sống sót trước mất tùy ý hai nút** khi chỉ có hai nút ghi nhận dữ liệu hoặc khi ACK chưa đồng nghĩa durable disk.

### 5.1. Phải phân biệt quorum của hai kiểu kiến trúc

- Trong hệ **leader-based consensus** (ví dụ một số cấu hình cluster Neo4j), một entry được commit theo quy tắc quorum của log. Khả năng tiếp tục nhận ghi còn phụ thuộc có đủ thành viên bỏ phiếu để duy trì/bầu leader.
- Trong hệ **replicated storage có consistency level** (ví dụ Cassandra), ứng dụng chọn bao nhiêu replica cần trả lời khi đọc/ghi. Mức quorum có ý nghĩa khác với leader election của Raft; nó không tự cấp transaction nguyên tử nhiều partition.

Một node có thể có dữ liệu nhưng không đủ quorum để tạo commit mới. Đó là **mất khả năng phục vụ ghi**, không nhất thiết là **mất dữ liệu**.

### 5.2. Sự cố tương quan làm giảm giá trị của số replica

Ba replica trên cùng máy chủ vật lý, cùng ổ mạng hoặc cùng availability zone không tương đương ba replica thuộc ba miền lỗi độc lập. Cần đánh giá:

1. Node/máy chủ vật lý và ổ đĩa có độc lập không?
2. Replica thuộc các rack/AZ/region nào và mức rủi ro tương quan ra sao?
3. Cụm có thể route tới node còn sống không? DNS/driver có biết topology mới không?
4. Khi mất một AZ, còn đủ **quorum phục vụ** hay chỉ còn đủ dữ liệu để khôi phục?
5. Nếu nhiều bản sao cùng bị xóa bởi lệnh admin sai, cần backup phiên bản nào để khôi phục?

Không phải cứ “RF=3” là “chịu được hai node bất kỳ mà không mất ghi hoặc gián đoạn dịch vụ”.

## 6. MongoDB: journal, write concern và replica set

### 6.1. Phải nói rõ “ghi thành công” theo write concern nào

MongoDB cung cấp `writeConcern` để yêu cầu mức xác nhận ghi; các tham số quan trọng gồm:

| Cấu hình | Ý nghĩa gần đúng | Không được suy ra |
| --- | --- | --- |
| `w: 1` | Primary xác nhận ghi theo cơ chế của mình | Secondary đã nhận hoặc ghi còn sau mọi primary failover |
| `j: true` | Yêu cầu acknowledgement liên quan journal trên các thành viên theo semantics write concern | Bản ghi đã được sao chép sang nhiều máy hay tồn tại nếu ổ primary hỏng |
| `w: "majority"` | Đợi xác nhận từ đa số thành viên có quyền bỏ phiếu lưu dữ liệu theo semantics replica set/deployment | Tất cả replica đã có ghi; mọi thất bại đa node đều an toàn |
| `w: "majority", j: true` | Kết hợp đa số và điều kiện journal phù hợp để tăng cam kết với crash | Đây là backup độc lập hoặc giao dịch phân tán với Redis/Cassandra |
| `wtimeout` | Giới hạn thời gian chờ write concern | Timeout chứng minh ghi chưa xảy ra; thực tế outcome có thể chưa xác định |

Khi `writeConcernMajorityJournalDefault` bật, majority acknowledgement gắn với journal theo semantics tương ứng; vẫn nên **kiểm tra phiên bản, storage engine, topology và cấu hình thực tế**. `j:true` không biến một ghi `w:1` thành majority write.

Trong replica set có primary và secondary, ghi chỉ được primary nhận có thể bị rollback trong một số kịch bản failover nếu chưa được majority commit. Thiết kế đòi hỏi giữ chắc đơn hàng đã xác nhận thường chọn điều kiện write concern mạnh hơn, đồng thời phải tính chi phí latency/availability.

### 6.2. Java Sync Driver: biểu đạt mức bảo đảm khi ghi

```java
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.InsertOneResult;
import org.bson.Document;
import java.util.concurrent.TimeUnit;

MongoCollection<Document> orders = database
    .getCollection("orders")
    .withWriteConcern(
        WriteConcern.MAJORITY
            .withJournal(true)
            .withWTimeout(5, TimeUnit.SECONDS)
    );

Document order = new Document("_id", orderId)
    .append("status", "CONFIRMED")
    .append("amountMinor", amountMinor)
    .append("requestId", requestId);

InsertOneResult result = orders.insertOne(order);
if (!result.wasAcknowledged()) {
    throw new IllegalStateException("Write not acknowledged");
}
```

`database` là `MongoDatabase` được dùng lại; `orderId` và `requestId` được chuẩn hóa từ domain. Điều kiện `w=majority` và journal là **một lựa chọn hợp đồng nghiệp vụ**, không phải giá trị tối ưu cho mọi collection. Với dữ liệu cache/tạm, chi phí khác; với giao dịch nhiều document, cần cấu hình `TransactionOptions` và kiểm chứng behavior commit riêng.

**Quan trọng:** `insertOne` có thể ném `MongoWriteConcernException` hoặc timeout trong khi thao tác đã được áp dụng tại primary; retry với một `orderId` mới có thể tạo đơn thứ hai. Giữ ID nghiệp vụ ổn định, áp unique constraint và đọc trạng thái để phân loại kết quả chưa rõ.

### 6.3. Mất một nút, hai nút, hoặc một AZ

Xét replica set ba data-bearing voting members tại các failure domain độc lập, **majority là hai**. Sau khi ghi được majority ACK, mất một thành viên thường vẫn còn đường để duy trì majority (nếu hai còn sống liên lạc được). Nếu mất hai thành viên, thành viên còn lại không thể tự tạo majority để bầu primary/tiếp tục ghi; dù còn dữ liệu, availability giảm.

Khả năng phục hồi ghi cụ thể còn phụ thuộc những replica nào có bản ghi, tình trạng journal/ổ đĩa và việc thành viên cũ quay lại. Nếu phần cứng của **mọi replica từng nhận bản ghi** bị mất trước khi bản ghi có ở nơi khác, không thể suy ra rằng writeConcern sẽ cứu được dữ liệu đó. Đừng dùng số lượng node sống sót như một phép tính RPO đơn giản.

Với sharded cluster, phải xét phạm vi từng shard và các thành phần cấu hình/định tuyến. Majority trên shard chịu ghi không phải một bảo đảm “toàn cluster có bản sao ở mọi khu vực”.

## 7. Redis: AOF/RDB khác replication và failover

Redis thường được dùng làm cache, nhưng đôi khi là nguồn trạng thái quan trọng. Chính sách persistence cần quyết định theo **mức mất dữ liệu được phép**, thay vì chỉ chọn Redis vì truy cập nhanh.

### 7.1. Các chế độ persistence

| Cơ chế | Đặc điểm | Cửa sổ mất dữ liệu cần xét |
| --- | --- | --- |
| Không persistence | Dữ liệu sống trong RAM của instance | Restart/mất node có thể mất toàn bộ nếu không có replica đủ dữ liệu |
| RDB snapshot | Tạo snapshot theo lịch/quy tắc cấu hình | Có thể mất các ghi sau snapshot cuối nếu chưa có cơ chế khác |
| AOF `appendfsync everysec` | Log lệnh, thường đồng bộ theo chu kỳ khoảng một giây | Có cửa sổ dữ liệu chưa fsync; không phải cam kết chính xác tuyệt đối “tối đa 1 giây” trong mọi lỗi |
| AOF `appendfsync always` | Đòi fsync thường xuyên hơn, tăng bền cục bộ với chi phí latency/throughput | Không bảo vệ nếu mất hẳn ổ hay tất cả replica; phần cứng vẫn có failure mode |
| RDB + AOF | Kết hợp cơ chế snapshot/replay theo cấu hình | Phục hồi phụ thuộc file còn nguyên, cấu hình và kiểm thử restore |

`appendfsync` là cấu hình server; Java không thể biến một cache Redis đang chạy chỉ với RDB thành hệ ghi bền bằng cách gọi `SET`. Ngoài persistence, còn có eviction policy và TTL: key có thể biến mất **theo thiết kế**, không phải vì lỗi durability.

### 7.2. Redis replication thường bất đồng bộ

Trong các triển khai Redis primary/replica phổ biến, primary có thể trả ACK trước khi replica nhận dữ liệu. Nếu primary mất ngay sau ACK và replica trễ được nâng thành primary, một phần thay đổi có thể không còn trên primary mới.

Lệnh:

```redis
SET order:104:status CONFIRMED
WAIT 1 1000
```

`WAIT 1 1000` đợi đến khi ít nhất một replica xác nhận đã nhận các ghi trước đó của **cùng client connection**, với timeout tính bằng mili giây. Nó trả về số replica đáp ứng; ứng dụng **phải đọc và kiểm tra** giá trị trả về, không coi đã đợi thì chắc chắn đủ replica.

**WAIT không đồng nghĩa fsync lên đĩa replica, cũng không biến Redis thành giao thức commit đồng thuận bảo vệ mọi failover.** Các phiên bản Redis có thêm cơ chế như `WAITAOF` để chờ trạng thái AOF khi phù hợp cấu hình, nhưng cần kiểm tra khả năng hỗ trợ, topology, semantics và tình huống failover thực tế trước khi đưa vào hợp đồng.

### 7.3. Java Lettuce: ACK của lệnh và phép đo từ ứng dụng

```java
import io.lettuce.core.api.StatefulRedisConnection;
import java.time.Duration;

String key = "cache:order:104";
String payload = "CONFIRMED";

// connection là StatefulRedisConnection<String, String> đang dùng lại.
String reply = connection.sync().setex(key, 300, payload);

if (!"OK".equals(reply)) {
    throw new IllegalStateException("Redis command failed");
}

// Không được suy ra SETEX đã fsync lên một replica khác.
// Nếu dùng WAIT, phải thực hiện qua cùng connection ngay sau ghi,
// kiểm tra số replicas ACK, và vẫn giữ caveat về durability/failover.
```

Đây là ví dụ dữ liệu **cache có TTL 300 giây**, nên mất key sau 300 giây là kết quả mong muốn. Nếu ghi số dư thanh toán, business contract phải mạnh hơn nhiều, và có thể cần **nguồn sự thật ở store khác** rồi tái dựng Redis khi cache bị mất.

### 7.4. Sentinel, Cluster và khả năng chịu lỗi

- **Sentinel** hỗ trợ phát hiện và đổi primary cho mô hình phù hợp, nhưng việc đổi vai trò không tự bảo đảm ghi bất đồng bộ cuối cùng đã tồn tại trên primary mới.
- **Redis Cluster** phân bố hash slots; muốn chịu mất một primary, slot cần replica có khả năng tiếp quản và điều kiện quorum/topology thích hợp. Không suy ra tất cả slots đều còn phục vụ nếu một phần node/zone mất.
- Nếu mất nhiều node cùng giữ bản sao của một slot, có thể mất dữ liệu hoặc mất khả năng phục vụ slot đó; cần kiểm tra replica placement và cluster policy.
- Khi Redis dùng làm cache, chiến lược tái tạo và giới hạn tải lên database nguồn sau cache loss cũng là một phần kế hoạch khôi phục.

## 8. Cassandra: commit log, replication factor và consistency level

Cassandra ghi mutation qua **commit log** và memtable, rồi flush thành SSTables. Mức xác nhận ghi phụ thuộc replication factor, consistency level, các replica đang phản hồi và cấu hình durable writes/commit log sync.

### 8.1. Phân biệt các lớp

- **`durable_writes` trong keyspace:** Cho biết mutation có sử dụng commit log theo cấu hình keyspace hay không; không phải số bản sao.
- **`commitlog_sync`** và kiểu sync/batch/periodic tương ứng: ảnh hưởng mốc đồng bộ log xuống đĩa và cửa sổ crash recovery. ACK từ replica không luôn tương đương `fsync` cho mutation riêng đó trong mọi cấu hình.
- **Replication factor (RF):** Số replica logic được bố trí theo replication strategy; nếu dùng `NetworkTopologyStrategy` cần quan tâm RF **theo datacenter**.
- **Consistency level (CL):** Mức phản hồi replica mà coordinator cần trước khi báo thành công; ví dụ `ONE`, `LOCAL_QUORUM`, `EACH_QUORUM` có tác động khác nhau tới độ trễ/khả năng phục vụ.
- **Hinted handoff/repair:** Cơ chế giúp replica trễ/hỏng bắt kịp theo điều kiện vận hành; **không** thay thế replica durable, backup, repair planning hay cơ chế recovery sau mọi lỗi.

Ví dụ tạo keyspace ở môi trường thử (RF là thông số cần thiết kế thực tế):

```sql
CREATE KEYSPACE commerce
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
}
AND durable_writes = true;
```

Với `RF=3` tại `dc1`, `LOCAL_QUORUM` thường yêu cầu hai replica trong datacenter đó phản hồi. Điều này cải thiện mức xác nhận so với `LOCAL_ONE` nhưng **không bảo đảm mọi replica đã fsync** và không tự bảo vệ trước mất cả datacenter. Nếu dữ liệu cần tồn tại khi mất một DC, phải cấu hình replication **sang DC khác** và chính sách write/repair/DR phù hợp.

### 8.2. Java Driver 4: consistency cho một thao tác ghi

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import java.util.UUID;

PreparedStatement ps = session.prepare(
    "INSERT INTO events_by_account " +
    "(account_id, event_id, payload) VALUES (?, ?, ?)"
);

BoundStatement write = ps.bind(accountId, eventId, payload)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);

session.execute(write);
```

`session` là `CqlSession` đã được tạo với keyspace/datacenter phù hợp; bảng `events_by_account` có primary key tương ứng và `eventId` ổn định. Khi `session.execute` thành công, có mức phản hồi `LOCAL_QUORUM` theo semantics CQL trong datacenter; đừng tự ghi trong tài liệu sản phẩm rằng “hai ổ đĩa ở hai AZ khác nhau đã fsync” nếu chưa xác minh placement và commit-log configuration.

Nếu request timeout, coordinator có thể đã chuyển mutation cho một hoặc nhiều replica; retry cùng `eventId` cần semantics idempotency rõ ràng, đặc biệt khi dùng timestamp, counter, TTL hoặc ghi thêm event khác.

### 8.3. Tại sao “RF=3, W=2” chưa đủ?

Giả sử hai replica phản hồi một ghi ở `dc1`. Nếu hai replica đó cùng mất thiết bị lưu trữ còn replica thứ ba chưa nhận, dữ liệu không nhất thiết phục hồi được từ cụm đang sống. Ngay cả khi mọi replica cuối cùng sẽ đồng bộ trong tình huống bình thường, từ **eventual repair** không suy ra khả năng chịu mất nhiều node cùng lúc.

Khả năng đọc lại còn phụ thuộc replica được truy vấn, CL đọc, đồng bộ, tombstone và các cơ chế nhất quán. Lỗi nhất quán giữa replica, mất dữ liệu và giao diện tạm thời đọc thấy dữ liệu cũ là ba hiện tượng khác nhau.

### 8.4. TTL, tombstone và vòng đời

Cassandra thường dùng TTL/DELETE để hết hạn dữ liệu. Các deletion marker/tombstone cần được lan truyền và xử lý đúng vòng đời replica/repair; nếu node ở ngoài cụm quá lâu hoặc quy trình repair sai, các tình huống dữ liệu đã xóa **xuất hiện lại** có thể xảy ra. Cấu hình liên quan như `gc_grace_seconds` và chiến lược repair phải phù hợp retention và failure model, không tùy tiện rút ngắn để giảm tombstone.

**Độ bền không có nghĩa giữ dữ liệu mãi mãi**: hệ có thể xóa một cách chủ đích theo TTL, GDPR/chính sách privacy hoặc quy định lưu giữ. Những hành vi đó phải được tách khỏi mất dữ liệu do sự cố.

## 9. Neo4j: transaction log và quorum trong cluster

Neo4j duy trì transaction log để khôi phục sau crash và, ở các triển khai cluster có consensus, các thành viên tham gia điều phối/commit theo cơ chế của phiên bản và topology.

### 9.1. Các phạm vi cần kiểm tra

| Phạm vi | Câu hỏi |
| --- | --- |
| Một DBMS server | Transaction log đã được ghi theo chính sách durability chưa; backup/checkpoint ra sao? |
| Một graph database | Transaction có commit thành công không; nhiều node/relationship cùng transaction được bảo vệ thế nào? |
| Cụm có quorum | Log entry/transaction được commit theo quy tắc nào; có đủ voting members để bầu primary mới không? |
| Nhiều graph databases | Có cần atomicity xuyên database không? Transaction thường gắn với một database |
| Nhiều region/DR | Backup và topology nào phục hồi nếu cả một cluster/region mất? |

Số server trong cụm, số primary voting members, sự bố trí của các bản sao và chính sách failover quyết định khả năng chịu lỗi. Một cluster mất quorum có thể **ngừng ghi nhưng giữ dữ liệu đã commit**. Nếu các node có bản dữ liệu bền đều mất cùng lúc, đồng thuận không tự tạo lại dữ liệu từ nơi không còn bản sao.

### 9.2. Java Neo4j Driver: ghi và xử lý unknown outcome

```java
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import java.util.Map;

try (Session session = neo4jDriver.session(
        SessionConfig.forDatabase("commerce"))) {
    session.executeWrite(tx -> {
        tx.run(
            "MERGE (o:Order {id: $id}) " +
            "SET o.status = $status",
            Map.of(
                "id", orderId,
                "status", "CONFIRMED"
            )
        ).consume();
        return null;
    });
}
```

`neo4jDriver` là Driver dùng lại; nên có uniqueness constraint phù hợp cho `Order.id`. `executeWrite` có thể retry callback trong các trường hợp lỗi transient, nên **không gọi dịch vụ bên ngoài trong callback**. Với phép ghi không idempotent như tăng tổng tiền/đếm số, cần cơ chế request ID/conditional logic riêng; dùng lại `orderId` trong `MERGE` chỉ là một phần của thiết kế.

Việc driver nhận kết quả commit thành công phải được diễn giải theo transaction log và cluster của phiên bản triển khai, không chuyển thành lời hứa “không mất dữ liệu dù hỏng hai vùng”. Read-your-writes trên các server khác còn liên quan routing và bookmarks, khác với khả năng phục hồi khi mất hẳn dữ liệu vật lý.

## 10. So sánh nhanh: một nút bền và cụm sống sót

| Cơ chế hoặc câu hỏi | MongoDB | Redis | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| Khôi phục crash cục bộ | Storage engine + journal | AOF/RDB theo cấu hình | Commit log + SSTable/memtable | Transaction log + store/checkpoint |
| Chọn độ mạnh khi ACK | `writeConcern` và `j` | Lệnh ACK, `WAIT`; persistence server | Write `consistency level` | Transaction commit theo DBMS/cluster |
| Bản sao dữ liệu | Replica set/shards | Replica/Sentinel/Cluster | RF theo datacenter/strategy | Cluster replicas với topology được hỗ trợ |
| Multi-node availability | Phụ thuộc đa số thành viên và routing | Phụ thuộc slot/primary/replica/failover | Phụ thuộc RF, CL, node/DC còn sống | Phụ thuộc voting quorum/leader và routing |
| Thất bại tương quan | Có nếu replica cùng failure domain | Có nếu slot replica cùng AZ | Có nếu RF không trải đủ DC/AZ | Có nếu voting/data replicas cùng failure domain |
| Lỗi logic/xóa nhầm | Replication cũng nhân bản lỗi | AOF/replica có thể ghi lại lệnh sai | Tombstone/delete cũng lan truyền | DELETE cũng được commit/replicate |
| Giải pháp phục hồi lịch sử | Backup/snapshot/PITR được cấu hình | RDB/AOF backup độc lập/khôi phục | Snapshot/backup/restore và repair | Backup/restore transaction-log strategy |

Các thuật ngữ “majority”, “quorum” hay “ACK” chỉ có ý nghĩa **trong giao thức của sản phẩm và cấu hình cụ thể**. Không đối chiếu bằng số nút thuần túy mà bỏ qua durable-log state hoặc failure domain.

## 11. Backup và DR: những việc replication không làm thay

Replication nhằm duy trì hệ thống đang chạy và sẵn sàng trước một số lỗi. Nó thường **sao chép cả lỗi người dùng/ứng dụng**, chẳng hạn:

- Kỹ sư xóa nhầm collection hoặc chạy lệnh `DEL` trên key quan trọng.
- Một deployment lỗi ghi đè 100.000 record bằng giá trị sai.
- Mã độc/misconfiguration xóa đồng thời dữ liệu của nhiều thành viên cụm.
- Dữ liệu bị mã hóa hoặc thay đổi trái phép theo credential bị đánh cắp.

Nếu lỗi logic đã được replicate, việc “chuyển sang replica khác” không đưa về trạng thái trước lỗi. Cần backup độc lập, versioning hoặc point-in-time restore khi được hỗ trợ.

### 11.1. RPO và RTO không phải cùng một con số

- **RPO (Recovery Point Objective):** Lượng dữ liệu theo thời gian tối đa được phép mất. Ví dụ `RPO <= 5 phút` nghĩa là khi phục hồi sau thảm họa có thể quay về một trạng thái cách thời điểm sự cố tối đa 5 phút trong giới hạn mục tiêu.
- **RTO (Recovery Time Objective):** Thời gian mục tiêu để khôi phục dịch vụ đến trạng thái phục vụ được chấp nhận. Ví dụ `RTO <= 30 phút`.
- **RPO/RTO mục tiêu** không tự được bảo đảm bởi việc đặt lịch backup; phải **đo từ diễn tập khôi phục**, gồm tải backup, apply log, dựng topology, xác minh ứng dụng, truy cập client và khôi phục quyền.

Ví dụ: backup mỗi sáu giờ không thể khẳng định `RPO 5 phút` nếu không có continuous log/archive/PITR tương ứng. Có ba replica online cũng không đủ khi cả ba bị xóa cùng lúc bởi cùng một quyền admin.

### 11.2. Backup/restore checklist

1. Xác định nguồn sự thật, bản sao, cache và dữ liệu có thể tái tạo.
2. Chọn lịch backup, retention, phiên bản và vị trí **tách failure domain** khỏi cụm production.
3. Bảo vệ backup bằng IAM tối thiểu, mã hóa, kiểm soát thao tác xóa và bản sao immutable khi chính sách cần.
4. Backup kèm metadata schema, keyspace/index, phiên bản engine/driver, configuration và khóa mã hóa cần phục hồi; không để secret trong tài liệu học.
5. Nếu cần consistency của snapshot khi nhiều bảng/collection hoặc service, xác định mốc chụp/log và phương án đối soát liên hệ giữa chúng.
6. Kiểm tra restore vào môi trường cô lập, chạy query đọc/ghi tiêu biểu, checksum/count/bất biến nghiệp vụ và các migration liên quan.
7. Đo RPO/RTO thực tế trong diễn tập; báo động khi backup thất bại, archive lag tăng hoặc không khôi phục được.
8. Kiểm tra retention và xóa dữ liệu: backup chứa thông tin cần xóa có thể chịu các yêu cầu pháp lý và lịch tiêu hủy riêng.

**Backup thành công** nhưng chưa từng thử restore **không đủ bằng chứng** cho khả năng phục hồi.

## 12. Hợp đồng lỗi và xử lý Java: ACK, timeout, retry

Một ứng dụng Java nên phân loại kết quả ghi như sau:

| Outcome tại client | Điều có thể kết luận | Hành động hợp lý |
| --- | --- | --- |
| Ghi được ACK theo policy đã chọn | Store đã đáp ứng điều kiện ACK tương ứng | Chuyển nghiệp vụ sang bước tiếp theo nếu chính sách cho phép |
| Lỗi validation trước khi gửi lệnh | Chưa có ghi từ thao tác này | Sửa request hoặc trả lỗi |
| Lỗi xác thực/phân quyền | Không có quyền để thực thi | Không tự retry vô hạn, kiểm tra cấu hình/role |
| Timeout/mất kết nối sau khi gửi lệnh | **Không biết** lệnh đã áp dụng bao nhiêu hoặc ACK bị mất | Đối soát bằng ID ổn định trước khi chạy lại side effect |
| Thiếu quorum/replica | Không đáp ứng được điều kiện ACK đang yêu cầu | Giữ nguyên yêu cầu về durability; cân nhắc availability và trạng thái ghi chưa rõ |
| Replica đọc dữ liệu cũ | Có thể là replication lag/consistency | Kiểm tra read policy và read-your-writes, không mặc định là mất ghi |

### 12.1. Mẫu xử lý nghiệp vụ idempotent

```java
record CreateOrder(
    String requestId,
    String orderId,
    long amountMinor
) {}

record OrderWriteResult(
    String orderId,
    String state
) {}

// Pseudo-code logic ứng dụng, không phụ thuộc một NoSQL cụ thể.
OrderWriteResult createOrder(CreateOrder request) {
    validate(request);

    try {
        // Lưu dưới điều kiện unique trên requestId/orderId.
        // Dùng ACK/durability policy phù hợp nghiệp vụ.
        return repository.createIfAbsent(request);
    } catch (TransientWriteException uncertain) {
        // Có thể store đã commit nhưng response bị mất.
        return repository.findByRequestId(request.requestId())
            .orElseThrow(() -> uncertain);
    }
}
```

`TransientWriteException`, `repository` và `validate` là **khái niệm minh họa**, không phải API chuẩn có sẵn của một driver. Trong thực tế, truy vấn đối soát cũng có thể bị timeout hoặc đọc replica chưa cập nhật; lúc ấy phải trả trạng thái **PENDING/UNKNOWN** theo API contract và cho phép kiểm tra lại bằng `requestId`, thay vì coi không tìm thấy là bằng chứng ghi chưa xảy ra.

### 12.2. Không tự giảm độ bền khi hệ gặp lỗi

Khi cluster không đủ replica/quorum, một “giải pháp” nguy hiểm là âm thầm chuyển từ `majority` sang `w:1` hoặc từ `LOCAL_QUORUM` sang `ONE` để trả thành công. Điều đó **thay đổi hợp đồng dữ liệu** mà người dùng không biết. Nếu hệ phải ưu tiên availability, cần quyết định sản phẩm rõ ràng, ví dụ:

- Từ chối xác nhận đơn hàng khi độ bền không đạt; giữ request ở trạng thái có thể retry.
- Cho phép cache mất và dựng lại từ nguồn sự thật.
- Tiếp nhận event vào hàng đợi bền riêng đã được thiết kế, trả `202 Accepted` theo nghĩa “đã nhận”, **không** đồng nghĩa “đã commit đơn hàng”.
- Trả kết quả chưa xác định với operation ID và endpoint tra cứu, thay vì tạo trạng thái thành công giả.

## 13. Thiết kế thí nghiệm mất nút và đối soát dữ liệu

Thử nghiệm phá hủy chỉ thực hiện trên **môi trường được cấp phép**, có snapshot/backup riêng và phương án khôi phục. Không tắt node production tùy tiện. Chuẩn bị dataset có các thao tác đánh dấu bằng `requestId`, ghi timestamps tại client và store, rồi so sánh sau khi cụm phục hồi.

| Tình huống thử | Trước lỗi | Sau lỗi cần kiểm tra |
| --- | --- | --- |
| Restart process sau ACK | Ghi với persistence policy cấu hình | Dữ liệu còn khi mở lại node và replay log? |
| Mất điện mô phỏng trước `fsync` | Ghi khi log sync theo chu kỳ | Có cửa sổ write mất, tương ứng mức policy nào? |
| Xóa/mất hẳn ổ của một node | Đã ACK với replication policy đã khai báo | Replica nào còn dữ liệu, có thể phục hồi/đọc lại không? |
| Mất primary ngay sau `w:1` ACK MongoDB | Replica chưa chắc đã nhận | Có rollback khi bầu primary mới? |
| Mất một thành viên sau majority ACK | Ghi với đủ thành viên/đa số | Còn quorum ghi và bản sao đủ phục vụ không? |
| Mất hai trong ba node | Biết cụ thể replica nào nhận ghi | Dữ liệu còn ở đâu; có đủ quorum để phục vụ hay chỉ để phục hồi? |
| Redis primary crash trước replica catch-up | SET vừa trả thành công, replica trễ | Key còn sau Sentinel/Cluster failover không? |
| Cassandra CL ONE so với LOCAL_QUORUM | RF=3, thử từng CL và trạng thái replica | Write ACK và khả năng đọc lại theo read CL có khác không? |
| Neo4j cluster mất quorum | Commit graph transaction trước lỗi | Dữ liệu có còn trên log, hệ có tiếp tục ghi được không? |
| Network partition | Chia nhóm node/quorum | Phía nào có thể ghi, có split-brain hoặc trạng thái chưa rõ không? |
| Mất một AZ | Replica/voting placement đã ghi nhận | Có mất dữ liệu hay mất availability, thời gian phục hồi? |
| Xóa nhầm dữ liệu | Lệnh DELETE được replicate | Backup độc lập khôi phục được phiên bản trước lỗi? |
| Hỏng bản backup gần nhất | Thử restore nhiều bản theo retention | Có đường phục hồi khả thi và RPO/RTO thật là bao nhiêu? |
| Timeout sau commit | Chặn ACK ở proxy | App không tạo duplicate khi retry cùng request ID? |
| TTL hết hạn | Ghi cache/event có expiration | Dữ liệu biến mất đúng chính sách, không báo lỗi durability giả |

### 13.1. Chỉ số cần thu

- **Acknowledged writes vs recovered writes:** Bao nhiêu `requestId` được ACK trước khi lỗi, bao nhiêu còn truy vấn được sau khi phục hồi?
- **Replication lag:** Độ trễ/độ sâu log của secondary/replica; lưu ý cách đo và metric tùy store.
- **Commit-log/AOF/journal sync lag:** Mốc ghi gần nhất đã flush theo cấu hình là lúc nào?
- **Quorum availability:** Bao lâu hệ không nhận được write với mức policy hiện hành?
- **RPO/RTO đo thực tế:** Mốc cuối dữ liệu phục hồi và thời điểm API phục vụ trở lại.
- **Failover latency và read-after-write:** Sau đổi primary, client có đọc thấy dữ liệu mới theo consistency contract không?
- **Backup/restore health:** Tuổi bản backup, archive gap, thời gian restore, kiểm tra tính hợp lệ và báo lỗi.

Cần lưu topology, version, setting thực tế và failure injection timeline của mỗi lần thử. Một lần test thành công với ba node trên cùng máy không cho phép kết luận sẽ sống sót khi mất toàn AZ.

## 14. Bài tập thiết kế và phản biện

**Bối cảnh:** Một hệ thống Java vận hành bốn thành phần:

- **MongoDB:** Đơn hàng đã thanh toán, người dùng mong không mất sau khi API trả `CONFIRMED`.
- **Redis:** Cache giỏ hàng và session, có thể tái tạo một phần; muốn phục vụ nhanh khi một node fail.
- **Cassandra:** Event log lớn, lưu nhiều tháng, triển khai theo hai datacenter.
- **Neo4j:** Graph quan hệ khách hàng và đơn hàng, phục vụ truy vấn phân tích; có thể xây dựng lại một số quan hệ từ event log.

### Bài tập A — Phân loại mức độ bền

Với mỗi nguồn dữ liệu, điền:

```text
dataOwner / sourceOfTruth:
ACK_required:
localPersistence:
replicationFactor_and_placement:
failure_model: process / disk / node / AZ / region
max_acknowledged_data_loss:
availability_during_failover:
RPO / RTO:
backup_and_restore_plan:
test_evidence:
```

Nêu rõ tại sao Redis cache có thể có policy khác đơn hàng MongoDB, và tại sao event Cassandra liên vùng cần lựa chọn mức consistency theo yêu cầu **chịu mất một DC** (không chỉ theo độ trễ). Nếu Neo4j graph có thể tái dựng từ log, thời gian tái dựng có thể chi phối RTO.

### Bài tập B — Ma trận sự cố ba nút

Giả sử `A, B, C` độc lập theo máy; ghi `X` chỉ có ở `A` và `B` khi trả ACK. Hãy giải thích kết quả khi mất: `A`, `C`, `A+B` và `B+C`. Tách **“X còn ở ít nhất một nơi”** với **“cụm còn quorum để ghi tiếp”**. Sau đó đổi giả định: cả ba cùng một AZ; hãy giải thích vì sao số replica không giải quyết được mất toàn AZ.

### Bài tập C — Java và timeout sau commit

Giữ cùng `requestId` khi tạo đơn. Mô phỏng ghi thành công ở MongoDB nhưng response tới Java bị mất. Thiết kế:

1. Unique constraint trên `requestId` hoặc `orderId`.
2. Trạng thái `PENDING/CONFIRMED/UNKNOWN` và endpoint đối soát.
3. Quy tắc retry tránh gửi payment/email hai lần.
4. Mức xác nhận ghi cho đơn hàng khác với cache.
5. Test sau failover: so sánh tất cả `requestId` đã được ACK với dữ liệu phục hồi.

### Bài tập D — Backup và diễn tập khôi phục

Đặt mục tiêu thử nghiệm `RPO 5 phút, RTO 30 phút` cho một dịch vụ. Đề xuất lịch backup/PITR, nơi lưu ở failure domain khác, chính sách giữ bản, cách khôi phục khóa mã hóa và phép đo. Nếu diễn tập thực tế mất 50 phút, có được báo “đạt RTO 30 phút” chỉ vì có ba replica không? Vì sao?

**Tiêu chí chấm:** Lời giải phải tách local disk durability, replica acknowledgement, multi-node quorum, service availability, backup và trạng thái outcome chưa rõ. Không chấp nhận câu “RF=3 nên không thể mất dữ liệu” nếu không có placement, ACK policy và failure model.

## 15. Checklist trước khi đưa cấu hình durability vào production

- [ ] Phân loại cache, nguồn sự thật và dữ liệu lịch sử; không áp một policy cho mọi workload.
- [ ] Định nghĩa ACK theo từng write concern/consistency level, mốc log sync và số replica được yêu cầu.
- [ ] Phân biệt `fsync` một nút với mất cả disk/node, mất nhiều node và mất AZ/region.
- [ ] Kiểm tra vị trí replica/voting members và các failure domain chung.
- [ ] Ghi rõ ảnh hưởng khi mất quorum: còn dữ liệu nhưng có thể không còn phục vụ ghi.
- [ ] Redis AOF/RDB/TTL/eviction và replication được cấu hình theo mục đích, không mặc định dùng cache như nguồn sự thật bền.
- [ ] MongoDB write concern/journal phù hợp với dữ liệu nghiệp vụ và cơ chế failover.
- [ ] Cassandra RF, DC, CL, commit-log sync, repair/TTL được xét cùng nhau.
- [ ] Neo4j transaction log, quorum/leader, database routing và backup được kiểm tra theo topology.
- [ ] Có requestId/idempotency và cách xác minh timeout sau commit.
- [ ] Có backup độc lập, retention, mã hóa và diễn tập restore để chứng minh RPO/RTO.
- [ ] Đã thực nghiệm mất process, mất node, nhiều node, network partition, AZ và lỗi xóa nhầm trên môi trường được phép.
- [ ] Theo dõi replication lag, disk sync, write timeouts, quorum availability, failover và độ tuổi backup.
- [ ] Chính sách TTL/xóa dữ liệu và retention được phân biệt với sự cố mất dữ liệu ngoài dự kiến.

**Kết luận:** “Đã ghi bền ở một nút” chỉ trả lời câu hỏi **nút đó có thể phục hồi sau crash khi lưu trữ cục bộ còn nguyên**. “Sống sót khi mất nhiều nút” đòi hỏi **đủ bản sao bền ở các failure domain độc lập, quy tắc xác nhận/đồng thuận phù hợp và đường khôi phục đã được kiểm thử**. Không có một cờ `durable=true` chung giải quyết mọi failure mode: lựa chọn MongoDB, Redis, Cassandra hay Neo4j phải gắn với hợp đồng ACK, RPO/RTO và dữ liệu thực sự cần được bảo vệ.

