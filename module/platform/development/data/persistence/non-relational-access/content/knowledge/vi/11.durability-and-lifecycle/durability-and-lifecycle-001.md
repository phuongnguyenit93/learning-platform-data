# Dữ liệu được xác nhận ghi khác với dữ liệu đã bền vững theo cấu hình

## 1. Một phản hồi “ghi thành công” thực sự có nghĩa gì?

Ứng dụng Java gửi một lệnh ghi tới MongoDB, Redis, Cassandra hoặc Neo4j. Driver trả về kết quả thành công, hệ thống gửi HTTP `200 OK` hay `201 Created` cho người dùng. Người dùng thường hiểu rằng dữ liệu của mình “đã được lưu và không thể mất”. Nhưng **kết quả ghi được xác nhận (acknowledged write)** và **dữ liệu đã bền vững (durable write)** không phải cùng một khái niệm.

Tùy sản phẩm, lệnh, cấu hình và kiến trúc triển khai, phản hồi thành công có thể đến sau một hoặc nhiều bước:

- Server nhận và xử lý yêu cầu trong bộ nhớ.
- Thay đổi được ghi vào vùng dữ liệu hoặc nhật ký ghi (write-ahead log/append-only log).
- Nhật ký được yêu cầu đồng bộ xuống thiết bị lưu trữ bền vững.
- Một số bản sao khác xác nhận đã nhận hoặc áp dụng thay đổi.
- Một giao dịch được commit theo ranh giới nguyên tử được hỗ trợ.
- Bản sao lưu hoặc bản sao phục hồi ở khu vực khác có thể khôi phục được thay đổi.

**Không thể suy ra tất cả các bước trên chỉ từ câu “driver không ném exception”.** Một số bước có thể xảy ra bất đồng bộ; một vài bước không nằm trong hợp đồng của lệnh đang dùng. Ngay cả dữ liệu đã đồng bộ xuống đĩa của một nút cũng có thể mất nếu cả thiết bị hoặc vùng lưu trữ đó bị phá hủy và không có bản sao độc lập.

Trong chương **Độ bền và vòng đời** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, bài này đi sâu vào ý nghĩa của các mốc ghi trên MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph). Mục tiêu là giúp bạn chọn driver và thiết kế đọc/ghi bằng Java với lời hứa về tính bền vững phù hợp dữ liệu nghiệp vụ, kiểm tra cơ chế replication, giao dịch, backup và xử lý lỗi.

Sau bài học, bạn cần trả lời được:

1. Khi phương thức `save` trả thành công, chính xác điều gì đã được xác nhận?
2. Nếu tiến trình database dừng ngay, mất điện, mất một node hoặc mất cả vùng lưu trữ, dữ liệu còn hay mất?
3. “Có ba replica” có đảm bảo một ghi vừa xác nhận sẽ tồn tại sau failover không?
4. Cấu hình persistence, consistency level, write concern, transaction và TTL thay đổi lời hứa như thế nào?
5. Khi client timeout, làm sao biết có cần thử lại mà không gây trùng tác dụng nghiệp vụ?

## 2. Chuỗi trạng thái từ yêu cầu ghi tới khôi phục

Hãy xét một lần ghi `shipment S-101 chuyển sang DELIVERED`.

```mermaid
sequenceDiagram
    participant Java as Java application
    participant P as Database node P
    participant R as Replica node R
    participant D as Durable storage
    Java->>P: Write shipment S-101 = DELIVERED
    P->>P: Validate and stage/modify state
    P->>D: Append journal / commit log
    opt Policy requires durable sync
        P->>D: Flush/sync under configured guarantees
    end
    opt Policy requires replica acknowledgments
        P->>R: Replicate operation
        R-->>P: Replica acknowledgment
    end
    P-->>Java: Success acknowledgment
    Note over Java,D: Timing and order vary by database and configuration
```

Sơ đồ chỉ diễn đạt **các mốc cần phân biệt**, không phải trình tự chính xác của mọi sản phẩm. Ví dụ một hệ thống có thể sao chép song song với ghi journal; mức đồng bộ xuống đĩa hoặc số replica xác nhận được quy định riêng.

### 2.1. Các thuật ngữ phải tách riêng

| Khái niệm | Câu hỏi nó trả lời | Điều nó **chưa** tự đảm bảo |
| --- | --- | --- |
| **Client sent** | Java đã gửi yêu cầu chưa? | Server đã nhận hoặc xử lý |
| **Server acknowledged** | Server phản hồi thành công theo chính sách yêu cầu? | Mọi replica đã đồng bộ đĩa hoặc bản sao lưu tồn tại |
| **Commit/atomicity** | Thay đổi thuộc giao dịch đã commit theo ranh giới của kho? | Chống được mọi kiểu mất thiết bị hoặc thiên tai |
| **Journal / commit-log append** | Thay đổi đã vào nhật ký phục hồi? | Nhật ký đã được đồng bộ xuống thiết bị bền vững |
| **Durable sync** | Lớp lưu trữ đã xác nhận đồng bộ theo cấu hình? | Có bản sao độc lập nếu mất thiết bị lưu trữ |
| **Replication acknowledgment** | Một hay nhiều replica đã phản hồi? | Các replica ấy đã flush xuống đĩa, nếu không có chính sách yêu cầu |
| **Failover survival** | Thay đổi còn nhìn thấy sau khi thay vai trò? | Có thể khôi phục sau mất cả cụm hoặc xóa nhầm |
| **Backup + restore** | Có đường khôi phục dữ liệu sau thảm họa? | Bản sao lưu chứa giao dịch mới nhất hoặc khôi phục tức thì |

Ví dụ: Redis có thể xác nhận `SET` sau khi dữ liệu thay đổi trong bộ nhớ; cấu hình AOF quyết định cách ghi bền. Cassandra có thể xác nhận theo consistency level khi đủ replica phản hồi, trong khi việc đồng bộ commit log ở mỗi replica chịu cấu hình riêng. MongoDB có thể chờ primary, majority và journaling theo `writeConcern`. Neo4j trả kết quả giao dịch đã commit theo cơ chế transaction log và cấu hình cluster. Những khác biệt này quyết định **điểm nào ứng dụng được phép gọi là “đã lưu bền”**.

### 2.2. Nhận được ACK không đồng nghĩa dữ liệu tồn tại mãi mãi

Một ghi đã bền theo cam kết có thể **biến mất hợp lệ** vì:

- TTL hoặc chính sách hết hạn được cấu hình.
- Retention xóa dữ liệu quá hạn.
- Người dùng hoặc job xóa dữ liệu có quyền.
- Chính sách compact/trim/eviction loại dữ liệu theo vòng đời.
- Giao dịch tiếp theo cập nhật/ghi đè/xóa đối tượng.
- Hệ thống phục hồi về bản snapshot cũ theo quy trình đã chấp nhận mất dữ liệu.

Vì vậy phải tách **độ bền trước sự cố** (*durability*) khỏi **vòng đời tồn tại** (*data lifecycle*) và **khả năng khôi phục** (*recoverability*).

## 3. Biến “dữ liệu phải bền” thành yêu cầu có thể kiểm thử

Không nên chỉ ghi “database phải durable” trong tài liệu kiến trúc. Hãy phân loại dữ liệu theo hậu quả khi mất một lần ghi đã được ứng dụng xác nhận.

| Loại dữ liệu | Ví dụ | Cam kết cần đánh giá |
| --- | --- | --- |
| Giao dịch cốt lõi | Thanh toán, đơn hàng, giữ tồn kho | Mất ghi đã xác nhận có thể không chấp nhận; cần cơ chế xác nhận, đối soát và phục hồi phù hợp |
| Nhật ký nghiệp vụ quan trọng | Sự kiện giao nhận, thay đổi trạng thái | Cần biết có mất sự kiện không, thứ tự replay và khả năng kiểm toán |
| Hồ sơ người dùng | Địa chỉ, tùy chọn tài khoản | Xác định ngưỡng mất dữ liệu, khả năng phục hồi và tác động tới trải nghiệm |
| Dữ liệu phiên ngắn hạn | Session/temporary cart | Có thể chấp nhận mất một phần nếu hợp đồng nghiệp vụ cho phép |
| Cache tái tạo được | Bản sao giá sản phẩm, danh sách gợi ý | Có thể mất toàn bộ cache, miễn nguồn có thẩm quyền còn và rebuild được |
| Projection/phân tích | Graph quan hệ, bảng báo cáo | Có thể tạo lại từ nguồn/sự kiện nếu pipeline và dữ liệu nguồn còn đầy đủ |

Đối với từng luồng ghi, cần ghi ít nhất:

- **RPO (Recovery Point Objective):** trong sự cố được xác định, lượng dữ liệu tối đa được chấp nhận mất theo thời gian hoặc sự kiện, ví dụ `RPO = 0` đối với các ghi đã được xác nhận trong một lớp sự cố đã nêu.
- **RTO (Recovery Time Objective):** thời gian tối đa kỳ vọng để phục hồi chức năng sau sự cố.
- **Failure model:** dừng process, kernel crash, mất điện, mất một đĩa, mất một node, network partition, mất một vùng hay xóa nhầm.
- **Acknowledgment boundary:** mốc nào hệ thống trả “thành công” cho client.
- **Quy trình recovery:** tự failover, restart/replay journal, restore backup, rebuild projection hoặc đối soát sự kiện.
- **Bằng chứng:** thí nghiệm gây lỗi có kiểm soát chứng minh dữ liệu có thể đọc lại và các bất biến vẫn đúng.

`RPO = 0` phải gắn với **tập sự cố, phạm vi dữ liệu và điều kiện cấu hình cụ thể**; đó không phải một lời hứa tuyệt đối cho mọi thảm họa có thể tưởng tượng. Một backup hàng ngày cũng không thể tự chứng minh RPO bằng 0.

### 3.1. Đừng lẫn tính nguyên tử, nhất quán, cô lập và độ bền

Trong ACID:

- **Atomicity:** một giao dịch không được để lộ trạng thái hoàn tất một phần ngoài phạm vi bảo đảm.
- **Consistency:** bất biến dữ liệu được giữ khi giao dịch thực hiện đúng cùng các ràng buộc đã quy định.
- **Isolation:** giao dịch đồng thời quan sát/ảnh hưởng nhau theo mức cô lập.
- **Durability:** tác dụng của giao dịch đã commit tồn tại qua những loại lỗi đã được cam kết.

Một thao tác có thể **nguyên tử nhưng chưa bền qua mất điện** ở cấu hình không flush đủ; một ghi có thể được lưu bền trên một node nhưng **không có tính nguyên tử qua ba kho khác nhau**. Cần phân biệt từng thuộc tính khi chọn công nghệ.

## 4. Sơ đồ thời gian: bốn loại gián đoạn cho cùng một lần ghi

Giả sử client ghi `order-101 = paid` và nhận phản hồi. Sau đó xảy ra một trong bốn sự cố:

| Sự cố | Điều cần kiểm tra | Vì sao ACK có thể chưa đủ |
| --- | --- | --- |
| **Process crash** | Sau restart và replay nhật ký, trạng thái còn không? | Nếu ACK trước khi lưu bền, dữ liệu chỉ có trong RAM có thể mất |
| **Mất điện / OS crash** | Journal/commit log có thực sự được flush theo cấu hình? | Kernel page cache hoặc bộ điều khiển lưu trữ chưa bền |
| **Mất node/đĩa** | Bản sao khác có dữ liệu đủ mới và được chọn khi failover không? | Local fsync không bảo vệ khi thiết bị chứa dữ liệu bị phá hủy |
| **Mất cả site/cụm / xóa nhầm** | Restore từ backup/PITR và đối soát được đến đâu? | Replication có thể nhân bản cả lệnh xóa; backup có thể lùi thời gian |

Hai nhóm đánh đổi khác nhau:

1. **Độ bền trên một node:** WAL/AOF/commit log, fsync, loại ổ đĩa, persistence của volume, cấu hình nhóm flush.
2. **Khả năng sống sót khi mất node/site:** replication, xác nhận quorum, vùng lỗi độc lập, failover, backup và phục hồi thử nghiệm.

Số replica lớn không thay thế fsync; fsync trên một node cũng không thay thế replica/backup.

## 5. MongoDB: write concern quy định ngưỡng xác nhận

MongoDB có **write concern** để chỉ định mức xác nhận cần thiết cho thao tác ghi. Khi làm việc với replica set, các lựa chọn thường gặp là:

- `w: 1`: yêu cầu primary xác nhận đã xử lý ghi theo ngữ nghĩa của hệ thống; không chờ majority replica xác nhận.
- `w: "majority"`: chờ ghi được đa số thành viên có quyền biểu quyết phù hợp xác nhận theo cơ chế majority của deployment.
- `j: true`: yêu cầu xác nhận journaling theo cơ chế hỗ trợ, có ý nghĩa với mức bền trước crash ở phạm vi tương ứng.
- `wtimeout`: giới hạn thời gian chờ mức write concern; timeout không nhất thiết có nghĩa thao tác **chưa từng được áp dụng**.

Hành vi cụ thể của `majority` liên quan tới journaling chịu cấu hình và phiên bản MongoDB, bao gồm lựa chọn như `writeConcernMajorityJournalDefault` ở các triển khai có hỗ trợ. **Không được coi majority acknowledgment tự động tương đương mọi bản sao đã flush bền ở mọi cấu hình.** Phải kiểm tra thông số thực tế, write concern được thừa hưởng và cấu hình storage.

### 5.1. Ví dụ Java chỉ định write concern

Với synchronous MongoDB Java driver:

```java
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import java.util.concurrent.TimeUnit;

import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.set;

final class MongoShipmentWriter {
    private final MongoCollection<Document> collection;

    MongoShipmentWriter(MongoClient client) {
        WriteConcern concern = WriteConcern.MAJORITY
            .withJournal(true)
            .withWTimeout(5, TimeUnit.SECONDS);

        this.collection = client.getDatabase("shipping")
            .getCollection("shipments")
            .withWriteConcern(concern);
    }

    boolean updateStatus(String id, String status) {
        UpdateResult result = collection.updateOne(
            eq("_id", id),
            set("status", status)
        );
        return result.getMatchedCount() == 1;
    }
}
```

Đoạn mã minh họa cách **gắn ý định durability vào collection của adapter**. Nó giả định dữ liệu có `_id` đúng kiểu và thao tác chỉ sửa một document. Trong ứng dụng thực tế, nên kiểm tra cả điều kiện chuyển trạng thái, version/optimistic concurrency, quyền truy cập và idempotency.

Cần phân biệt:

- Lời gọi không ném exception có thể cho biết driver đã nhận ACK theo `writeConcern` **được áp dụng**.
- `matchedCount = 0` nghĩa là không có document thỏa điều kiện, **không** phải một lần ghi thành công có tác dụng.
- `modifiedCount = 0` có thể xuất hiện khi giá trị mới bằng giá trị cũ; không thể chỉ nhìn vào số modified để kết luận lệnh lỗi.
- Nếu driver nhận write concern timeout, thay đổi có thể đã được áp dụng ở một phần hệ thống; **không được retry nghiệp vụ không idempotent một cách mù quáng**.
- Chờ majority có thể làm tăng độ trễ hoặc trả lỗi khi cluster không đủ thành viên đáp ứng, thay vì ACK sớm như `w:1`.

### 5.2. Nếu primary ngừng hoạt động ngay sau ACK

Xét `w:1` khi primary trả ACK nhưng các secondary chưa nhận ghi. Nếu primary gặp sự cố trước khi ghi được bảo vệ theo cơ chế bầu chọn/replication, một bản ghi đã ACK có thể không xuất hiện ở primary mới hoặc bị rollback trong các điều kiện thích hợp.

Chọn `w: "majority"` thường nhằm giảm rủi ro một ghi được xác nhận bị mất khi một số thành viên rời cụm; nó không thay thế khả năng lưu bền, khôi phục và các điều kiện cấu hình. Nếu cần tăng cam kết bền trên đĩa, cần xem xét journaling cùng mức xác nhận phù hợp.

Đối với thao tác nhiều document, muốn nguyên tử qua các document liên quan thì phải đánh giá **transaction** theo khả năng MongoDB. Một loạt lệnh `updateOne` riêng lẻ cùng dùng majority không tự tạo một transaction.

### 5.3. Đừng coi retryWrites là lời hứa “exactly once” của nghiệp vụ

`retryWrites` hỗ trợ một số thao tác driver đủ điều kiện khi gặp lỗi có thể thử lại trong điều kiện deployment tương ứng. Nó không bảo đảm cả quy trình `ghi đơn → gửi thông báo → gọi cổng thanh toán` chỉ tạo một hiệu ứng.

Nên có `requestId` hoặc `idempotencyKey` và ràng buộc duy nhất/phương thức truy vấn kết quả từ nguồn có thẩm quyền. Đặc biệt với timeout sau ghi, client chưa biết lệnh có commit hay chưa: phản hồi đúng có thể là **kết quả chưa xác định**, không đơn giản là “thất bại”.

## 6. Redis: phản hồi OK của SET và độ bền bộ nhớ là hai chuyện

Redis thường ưu tiên dữ liệu trong bộ nhớ để đạt độ trễ thấp. Lệnh như:

```redis
SET shipment:101 delivered
```

có thể được server xử lý và phản hồi `OK` khi thay đổi đã có trong trạng thái làm việc của Redis. Nhưng rủi ro mất dữ liệu sau restart phụ thuộc cách cấu hình **RDB snapshot, AOF (Append Only File), replication, độ bền của storage** và chính sách vận hành.

### 6.1. RDB: snapshot theo chu kỳ

RDB lưu ảnh chụp dữ liệu theo chính sách snapshot. Nếu tiến trình/host mất dữ liệu trước snapshot tiếp theo, những thay đổi gần đây có thể **không có trong snapshot cuối**. Vì thế RDB có thể phù hợp với dữ liệu chấp nhận một cửa sổ mất dữ liệu nhất định hoặc mục đích backup, nhưng không phải bằng chứng mọi lệnh được ACK đều bền tức thời.

Phải biết lần snapshot thành công gần nhất, vị trí file RDB, vùng lưu trữ và khả năng restore. Chỉ bật cấu hình save không đủ nếu snapshot lỗi do thiếu đĩa/quyền ghi mà hệ thống không giám sát.

### 6.2. AOF và chính sách fsync

Khi bật AOF, Redis ghi các thao tác thay đổi vào nhật ký có thể dùng để tái lập trạng thái. Cấu hình `appendfsync` quyết định yêu cầu đồng bộ:

| Chế độ | Ý tưởng | Đánh đổi điển hình |
| --- | --- | --- |
| `always` | Yêu cầu sync thường xuyên theo mỗi lần ghi theo cơ chế Redis hỗ trợ | Giảm cửa sổ mất dữ liệu khi crash, tăng chi phí I/O/latency |
| `everysec` | Yêu cầu sync theo chu kỳ gần một giây trong hoạt động bình thường | Cân bằng hiệu năng/độ bền; có cửa sổ thay đổi gần đây chưa sync |
| `no` | Để chính sách flush/sync do hệ điều hành và môi trường quyết định | Cửa sổ mất dữ liệu khó kiểm soát hơn |

Những mô tả trên là **hành vi kỳ vọng trong điều kiện bình thường**, không phải cam kết tuyệt đối về số byte sống sót khi mọi loại crash, hư thiết bị hoặc lỗi cấu hình.

Cũng phải kiểm tra độ bền của ổ đĩa, file AOF, khả năng AOF rewrite, dung lượng trống, cảnh báo persistence failure và thời gian restart/replay. Không nên lưu dữ liệu giao dịch không thể tái tạo vào Redis theo chế độ bộ nhớ thuần chỉ vì `SET` trả `OK`.

### 6.3. Replication và WAIT không phải fsync của mọi replica

Redis replication thường bất đồng bộ. Lệnh `WAIT` có thể đợi số replica xác nhận đã nhận/áp dụng các lệnh ghi trước đó của kết nối theo ngữ nghĩa Redis, nhưng **ACK replication không tự chứng minh dữ liệu đã được fsync trên đĩa của các replica**.

Một số phiên bản Redis có `WAITAOF` giúp chờ điều kiện ghi AOF tại local/replica được hỗ trợ; cú pháp và khả năng dùng phải kiểm tra theo phiên bản/triển khai thực tế. Kể cả khi có xác nhận AOF, vẫn cần thiết kế failover, phạm vi lỗi và backup; không được quảng bá một lệnh đơn lẻ là giao dịch bền qua mọi sự cố.

Ví dụ phân biệt logic:

```text
SET cart:101 ...       -> Redis nhận ghi và trả kết quả lệnh
WAIT ...               -> có thể đợi replica theo ngữ nghĩa lệnh
WAITAOF ...            -> nếu được hỗ trợ/cấu hình, đợi điều kiện AOF
Backup/restore test    -> chứng minh khả năng phục hồi của toàn hệ
```

Đây là các mốc khác nhau. Đừng viết code “nhận SET OK → tuyên bố đã có backup”.

### 6.4. Redis làm cache hay nguồn dữ liệu có thẩm quyền?

Nếu Redis chỉ cache `shipment status` lấy từ MongoDB, mất toàn bộ key sau restart có thể là sự cố khả dụng/hiệu năng nhưng **không làm mất trạng thái nguồn** nếu cache có thể được tạo lại. Nếu Redis lưu đơn hàng duy nhất mà không có nguồn khác, cùng một sự cố có thể là **mất dữ liệu nghiệp vụ**.

Vì thế không có cấu hình persistence duy nhất cho mọi Redis deployment:

- Cache tái tạo được: ưu tiên cache hit rate, TTL, eviction, giới hạn bộ nhớ và cách rebuild.
- Session quan trọng: cần xác định người dùng có chấp nhận bị đăng xuất sau failover/restart hay không.
- State có tác dụng nghiệp vụ: cần lựa chọn nguồn có thẩm quyền, chính sách AOF/replication/failover, idempotency và backup dựa trên RPO.
- Dữ liệu có TTL: nếu được lưu bền và restore, nó vẫn có thể hết hạn ngay sau restore theo thời điểm hết hạn đã đặt.

**Persistence không làm một giá trị TTL tồn tại mãi mãi.**

## 7. Cassandra: consistency level không phải cùng một cấu hình với commit log

Một thao tác ghi Cassandra thường liên quan tới coordinator và các replica sở hữu partition. Mỗi replica dùng các cấu trúc như **commit log** và **memtable**; dữ liệu được đưa xuống SSTable qua cơ chế flush/compaction theo vòng đời lưu trữ.

Hai chính sách quan trọng cần phân biệt:

1. **Consistency level của statement:** cần bao nhiêu replica xác nhận để client nhận kết quả thành công.
2. **Cấu hình commit-log durability:** mỗi replica ghi và đồng bộ nhật ký theo cấu hình nào, chẳng hạn chế độ `batch` hoặc `periodic` của `commitlog_sync` trong các triển khai Cassandra tương ứng.

Cần xem thêm `durable_writes` ở keyspace; với dữ liệu nghiệp vụ yêu cầu durability không nên tùy tiện tắt cơ chế ghi bền. Không đánh đồng ACK theo `LOCAL_QUORUM` với việc cả hai replica đã flush commit log xuống đĩa theo mọi cấu hình.

### 7.1. Ví dụ RF=3, LOCAL_QUORUM

Giả sử dữ liệu được replication với `RF=3` trong một data center và ứng dụng dùng `LOCAL_QUORUM`. Khi hai replica đáp ứng điều kiện xác nhận, coordinator có thể trả thành công theo consistency level của thao tác.

```text
Replica A: đã nhận ghi và trả ACK
Replica B: đã nhận ghi và trả ACK
Replica C: chưa nhận hoặc chưa xử lý xong

LOCAL_QUORUM trong DC này: đủ 2/3 ACK
```

Nhưng câu hỏi **“nếu cả hệ thống mất điện trước lần đồng bộ commit log tiếp theo thì sao?”** là câu hỏi khác với **“đã có hai replica ACK chưa?”**. Câu trả lời tùy chính sách commit log, thiết bị lưu trữ, loại lỗi và cách khởi động lại.

Nếu chỉ dùng `LOCAL_ONE`, một replica xác nhận có thể đủ cho ứng dụng tiếp tục, nhưng mất đúng replica ấy trước khi các bản sao khác theo kịp có thể làm tăng rủi ro với ghi vừa ACK. Ngược lại, quorum cao hơn làm tăng số replica cần xác nhận nhưng có thể làm giảm khả dụng và tăng độ trễ dưới sự cố.

### 7.2. Java code: đặt consistency level khi ghi

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

final class CassandraShipmentEventWriter {
    private final CqlSession session;

    CassandraShipmentEventWriter(CqlSession session) {
        this.session = session;
    }

    void append(
        String shipmentId,
        java.time.Instant occurredAt,
        java.util.UUID eventId,
        String eventType
    ) {
        SimpleStatement statement = SimpleStatement.newInstance(
                "INSERT INTO shipment_events "
                + "(shipment_id, occurred_at, event_id, event_type) "
                + "VALUES (?, ?, ?, ?)",
                shipmentId, occurredAt, eventId, eventType)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);

        session.execute(statement);
    }
}
```

Ví dụ giả định bảng có các cột đã nêu và khóa phân vùng/clustering phù hợp với mẫu truy cập. Nó chỉ minh họa lựa chọn **mức replica acknowledgment**. Java driver không tự thay đổi chính sách `commitlog_sync` của mọi node vì gọi `setConsistencyLevel`.

Khi dùng Cassandra, cũng cần xét:

- Node nào được chọn làm coordinator và local DC đã được cấu hình đúng chưa.
- Hint có thể giúp hoàn thiện replication khi node quay lại nhưng **hinted handoff không phải backup hoặc bảo đảm không mất dữ liệu**.
- Repair/anti-entropy giúp xử lý chênh lệch bản sao theo cơ chế cụ thể; không thay thế log durability và chính sách backup.
- TTL, tombstone, compaction và gc grace có thể ảnh hưởng vòng đời/xóa dữ liệu; tránh nhầm “không đọc thấy nữa” với “đĩa đã xóa vật lý ngay”.
- Chọn consistency level phù hợp không tự biến nhiều INSERT riêng thành một transaction nhiều partition tuyến tính hóa.

### 7.3. Cẩn trọng với timeout và mutation được thực thi một phần

Nếu ghi `LOCAL_QUORUM` bị timeout, có thể một replica đã nhận ghi, hoặc cả hai đã nhận nhưng phản hồi tới Java bị mất. Không nên kết luận “chưa ghi” và phát một event mới với ID khác. Dùng `eventId` ổn định, upsert theo key phù hợp hoặc cơ chế chống trùng ở phía nghiệp vụ; sau đó đối soát bằng truy vấn ở mức nhất quán được lựa chọn.

Các thao tác LWT (nếu dùng để bảo vệ điều kiện ghi) có ngữ nghĩa và chi phí riêng, không thể thay bằng việc tăng consistency level của một `INSERT` thông thường.

## 8. Neo4j: commit thành công, transaction log và độ bền của cluster

Neo4j được thiết kế cho giao dịch, có transaction log và cơ chế phục hồi tương ứng. Khi dùng Neo4j Java Driver, một **managed write transaction** có thể commit thành công theo chế độ của database; đó là mức bảo đảm mạnh hơn việc chỉ gửi lệnh Cypher tới một socket mà không kiểm tra kết quả.

Tuy nhiên, phải phân biệt:

- **Commit acknowledgement:** giao dịch được commit theo cấu hình của database và deployment.
- **Độ bền cục bộ:** transaction log/storage engine duy trì khả năng phục hồi qua những lỗi được hỗ trợ.
- **Độ bền khi thay node/cluster:** tùy topology, cơ chế leader/writer, replication và trạng thái thành viên của cluster.
- **Khôi phục sau thảm họa:** vẫn cần backup, lưu giữ transaction logs và chạy thử quy trình restore theo khả năng sản phẩm.
- **Projection ngoài Neo4j:** nếu graph được cập nhật từ event MongoDB/Cassandra, commit thành công trong Neo4j không chứng minh event của nguồn nghiệp vụ đã được sinh/khôi phục đầy đủ.

### 8.1. Java code: quan sát ranh giới giao dịch

```java
import java.util.Map;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

final class Neo4jShipmentGraphWriter {
    private final Driver driver;

    Neo4jShipmentGraphWriter(Driver driver) {
        this.driver = driver;
    }

    void setStatus(String shipmentId, String status) {
        try (Session session = driver.session(
                SessionConfig.forDatabase("neo4j"))) {
            session.executeWrite(tx -> {
                tx.run(
                    "MERGE (s:Shipment {id: $id}) "
                    + "SET s.status = $status",
                    Map.of("id", shipmentId, "status", status)
                ).consume();
                return null;
            });
        }
    }
}
```

Ví dụ giả định có ràng buộc duy nhất trên `Shipment.id` để tránh node trùng khi có ghi đồng thời; sử dụng `MERGE` một mình không thay thế tất cả ràng buộc dữ liệu. Phương thức `executeWrite` có thể chạy lại callback trên một số lỗi có thể retry theo cơ chế driver. Vì thế:

- Không gửi email hay gọi API thanh toán **bên trong callback** nếu không có cơ chế idempotency phù hợp.
- Xử lý lỗi commit/timeouts như các tình huống có thể **không biết chắc kết quả**.
- Không coi một commit Neo4j là giao dịch nguyên tử với một ghi Redis/MongoDB/Cassandra riêng biệt.
- Đọc sau ghi trong cluster có thể cần bookmark/causal context theo API và triển khai; điều đó là **bảo đảm quan sát** khác với độ bền của ghi.

Neo4j có nhiều phiên bản, chế độ triển khai và cơ chế clustering. Khi cam kết RPO/RTO cho production, phải kiểm tra đúng tài liệu tương ứng deployment thay vì suy từ việc ứng dụng gọi `executeWrite`.

## 9. Bảng đối chiếu: cấu hình nào quyết định mốc ACK?

| Kho dữ liệu | Lệnh Java thấy thành công thường nói gì? | Cấu hình cần xác minh trước khi hứa durability |
| --- | --- | --- |
| MongoDB | Write concern của thao tác được thỏa mãn | `w`, `j`, journaling, replication set, cấu hình majority, timeout, storage |
| Redis | Lệnh được Redis chấp nhận theo giao thức và trạng thái instance | RDB/AOF, `appendfsync`, replica, `WAIT`/`WAITAOF` nếu hỗ trợ, eviction/TTL, disk |
| Cassandra | Đủ replica phản hồi theo statement consistency level | RF, local DC, consistency level, `durable_writes`, `commitlog_sync`, storage, repair |
| Neo4j | Transaction đã kết thúc/commit theo driver/database khi callback trả thành công | Transaction log, transaction commit, cluster topology, storage, backup, log retention |
| Bản sao/projected read model | Pipeline đã áp dụng một phần dữ liệu đến nơi đọc | Event delivery, offset, idempotency, replay, watermark, nguồn có thẩm quyền |

Không thể xếp hạng “database X luôn bền hơn database Y” chỉ từ lệnh ghi hoặc sơ đồ số node. Một phép so sánh công bằng phải định nghĩa **cùng loại dữ liệu, cùng failure model và cùng ngưỡng xác nhận**. Những phương án không thể đáp ứng RPO bắt buộc nên bị loại trước khi so độ trễ/chi phí.

## 10. Timeout, ACK thất lạc và hệ quả của retry

Một trong các lỗi nghiệp vụ nguy hiểm nhất là diễn giải `timeout` thành “chắc chắn không có ghi”.

Giả sử client Java gọi dịch vụ giữ tồn kho:

```text
t0  Client gửi requestId=R-101, reserve 2 items
t1  Database ghi và xác nhận theo cấu hình
t2  Server cập nhật nguồn có thẩm quyền
t3  Mạng làm mất phản hồi tới Java
t4  Java nhận timeout và không biết trạng thái request
```

Có thể xảy ra hai kết quả khác nhau từ góc nhìn client: yêu cầu chưa commit, hoặc yêu cầu đã commit nhưng ACK thất lạc. Khi ứng dụng tự tạo `requestId=R-102` rồi thử lại, nó có thể giữ hàng lần thứ hai.

### 10.1. Thiết kế ghi lặp an toàn

Một cách tiếp cận:

1. Tạo **idempotency key** cho *ý định nghiệp vụ* trước lần gửi đầu tiên.
2. Ghi trạng thái yêu cầu và hiệu ứng dưới ranh giới nguyên tử được hệ thống hỗ trợ.
3. Khi timeout, truy vấn theo **cùng** idempotency key với đường đọc đủ bảo đảm.
4. Nếu đã hoàn thành, trả lại kết quả đã ghi; nếu chưa hoàn thành/không thể kết luận, áp dụng retry hoặc đối soát có giới hạn.
5. Có unique constraint / conditional write / transaction phù hợp để hai request đồng thời cùng key không tạo hai hiệu ứng.

Ví dụ pseudocode:

```java
ReservationReceipt reserveSafely(
    String requestId, String sku, int quantity
) {
    // Pseudocode: thao tác này phải nguyên tử tại nguồn có thẩm quyền.
    return reservationStore.createOrLoadByRequestId(
        requestId, sku, quantity
    );
}
```

Tên phương thức ở trên **không chứng minh tính nguyên tử**: adapter phải thực thi nó bằng khả năng thực sự của kho, và cần test khi hai luồng chạy đồng thời. Một `upsert` có điều kiện sai khóa vẫn có thể tạo hai bản ghi.

### 10.2. Ba loại lỗi cần tách

| Lỗi | Ý nghĩa | Hành động |
| --- | --- | --- |
| Input bị từ chối trước khi gửi | Không có thao tác ghi hợp lệ | Sửa dữ liệu/quyền, không retry cùng lỗi |
| Server xác nhận thao tác bị từ chối | Có phản hồi rõ về conflict/validation/condition | Áp dụng quy tắc nghiệp vụ theo kết quả |
| Timeout hoặc mất kết nối sau khi gửi | **Không rõ** ghi đã thành công hay chưa | Đối soát/idempotency trước khi thử lại |

Có thể có những mã lỗi sản phẩm cho biết thêm chi tiết, nhưng không được chuyển **mọi exception** thành `false` hay `Optional.empty()`. Cũng không dùng “đọc từ replica bất kỳ không thấy dữ liệu” làm bằng chứng thao tác chưa commit: replica có thể chậm cập nhật.


## 11. Vòng đời dữ liệu: lưu bền không có nghĩa giữ mãi

Bên cạnh độ bền trước crash, một hệ thống phải quy định **dữ liệu tồn tại trong bao lâu**, khi nào được xóa và điều gì xảy ra với bản sao, nhật ký hoặc backup.

```mermaid
flowchart LR
    W[Write acknowledged] --> A[Active records]
    A -->|Replication| R[Replicas]
    A -->|Backup / snapshots| B[Backup copies]
    A -->|TTL / retention / delete| D[Logically removed]
    D --> C[Compaction / cleanup]
    B --> X[Backup retention expiry]
    C --> P[Physical reclamation varies]
    X --> P
```

Sơ đồ chỉ minh họa các đường quản lý; không phải mọi kho đều có cùng cách compact, backup hay xóa vật lý.

### 11.1. TTL, expiration và eviction không đồng nghĩa

| Cơ chế | Ý nghĩa | Điều cần tránh hiểu sai |
| --- | --- | --- |
| **TTL** | Giá trị hết hiệu lực sau một khoảng hoặc thời điểm theo quy tắc kho | Không phải cam kết xóa vật lý chính xác tại microsecond hết hạn |
| **Retention** | Chính sách giữ dữ liệu theo mục đích nghiệp vụ/quy định | Không bảo đảm bản sao và backup đồng thời bị xóa ngay |
| **Eviction** | Đuổi dữ liệu vì áp lực bộ nhớ/dung lượng hoặc chính sách cache | Không nên coi là bằng chứng dữ liệu đã hoàn thành vòng đời nghiệp vụ |
| **Logical delete / tombstone** | Đánh dấu dữ liệu đã bị xóa để các replica và bộ đọc tuân thủ | Không chắc các byte đã biến mất khỏi log, SSTable, snapshot |
| **Compaction / garbage collection** | Thu hồi các phiên bản và dữ liệu không còn cần thiết theo chính sách engine | Thời gian không nhất thiết trùng với thao tác delete |
| **Backup expiry** | Hết thời hạn giữ bản sao lưu | Phải kiểm chứng đường xóa, quyền truy cập và khả năng khôi phục |

Ví dụ Redis có cơ chế expiration và eviction; một key có thể biến mất vì TTL hoặc vì chính sách bộ nhớ, nhưng hai nguyên nhân cần được phân biệt trong telemetry. MongoDB TTL index xóa document dựa trên công việc chạy nền, không hứa xóa ngay đúng thời điểm giới hạn được vượt qua. Cassandra TTL thường liên quan tombstone và vòng đời SSTable/compaction; dữ liệu hết TTL có thể vẫn tồn tại vật lý trong một thời gian. Neo4j không nên được giả định có cơ chế tự xóa property/node theo TTL giống Redis nếu ứng dụng chưa triển khai quy trình phù hợp.

### 11.2. Dữ liệu được restore có còn “hết hạn” không?

Giả sử giỏ hàng Redis có TTL 30 phút. Bản backup được tạo lúc 10:00, key hết hạn lúc 10:15, hệ thống restore vào 11:00. Dù backup đã từng lưu key, **quy tắc expiration** có thể làm key hết hạn sau restore; không được thiết kế quy trình như thể mọi dữ liệu có trong backup sẽ sống lại và tồn tại mãi.

Đối với cơ sở dữ liệu khác, restore về snapshot trước khi một thao tác delete xảy ra có thể khiến dữ liệu bị xóa trước đó **xuất hiện lại** nếu không có cơ chế replay deletion/tombstone hoặc quy trình đối soát. Vì thế quy trình khôi phục cần hiểu cả **thời điểm backup** lẫn **các thay đổi xảy ra sau backup**.

### 11.3. Bản sao lưu và quyền xóa dữ liệu

Khi yêu cầu xóa dữ liệu cá nhân hoặc tuân thủ thời hạn lưu:

1. Xác định nguồn chính, replica, cache, bản ghi sự kiện, bản sao phân tích và backup liên quan.
2. Mô tả chính sách xóa/hết hạn với từng loại kho.
3. Xác định liệu phục hồi từ backup cũ có tái xuất hiện bản ghi đã xóa hay không.
4. Có quy trình áp dụng lại deletion requests sau restore khi cần.
5. Kiểm tra log, journal, snapshot, file tạm và bản sao bên thứ ba theo chính sách bảo mật.
6. Không khẳng định “đã xóa vật lý toàn bộ” chỉ vì một truy vấn không còn trả bản ghi.

Durability bảo vệ dữ liệu khi lỗi; retention và xóa dữ liệu là cơ chế **quản trị vòng đời**. Cả hai phải được kiểm thử, vì giữ dữ liệu quá lâu cũng có thể là sai yêu cầu nghiệp vụ hoặc pháp lý.

## 12. Replication, backup và point-in-time recovery giải quyết các rủi ro khác nhau

### 12.1. Replication không phải backup

Replication giúp tăng khả năng đọc/ghi hoặc sống sót khi một số node hỏng. Nhưng nếu một thao tác xóa nhầm được replicate thành công tới mọi replica, hệ thống vẫn mất dữ liệu cần thiết. Nếu lỗi logic cập nhật sai trạng thái hàng loạt, replication cũng có thể sao chép trạng thái sai.

Backup là **bản sao khôi phục có mốc thời gian và chính sách lưu giữ riêng**, được thiết kế để bảo vệ trước các sự cố như xóa nhầm, hỏng dữ liệu logic, mất nhiều node hoặc thảm họa. Backup có thể có độ trễ và phải kiểm chứng restore mới biết dùng được.

```text
Replica:       phục vụ liên tục hoặc thay node khi lỗi
Journal/WAL:   phục hồi trạng thái commit trên node/engine tương ứng
Backup:        khôi phục một tập dữ liệu từ một mốc đã lưu
PITR:          dùng snapshot + nhật ký thay đổi để phục hồi tới
               một thời điểm được hỗ trợ trong cửa sổ lưu giữ
Rebuild:       tạo lại cache/projection từ nguồn có thẩm quyền
```

PITR không mặc nhiên tồn tại cho mọi dịch vụ NoSQL hay mọi edition. Cần kiểm tra hỗ trợ, thời hạn lưu log, tính nhất quán của snapshot và quy trình thao tác theo đúng deployment.

### 12.2. Backup thành công không chứng minh restore thành công

Một bài kiểm tra backup có giá trị phải thực hiện **restore trong môi trường riêng** và kiểm tra:

- File backup đọc được, metadata phù hợp và quyền khôi phục hợp lệ.
- Schema, chỉ mục, tài khoản/truy cập và version tương thích.
- Dữ liệu quan trọng có đủ hay không: sự kiện, giao dịch, mã trạng thái và version.
- Có thể áp dụng nhật ký để đạt recovery point mục tiêu không.
- Các bản ghi TTL đã hết hạn được xử lý đúng sau restore không.
- Các projection/caches được rebuild theo thứ tự và idempotency đúng không.
- Thời gian thực tế từ lúc phát hiện sự cố tới khi phục vụ lại đạt RTO không.
- Quy trình khôi phục không ghi đè nhầm môi trường sản xuất.

Đừng dừng ở thông báo `backup completed` trong dashboard. Một bản sao lưu không thể restore an toàn dưới áp lực sự cố không đáp ứng mục tiêu phục hồi.

### 12.3. Backup ở nhiều kho cần ranh giới nhất quán

Hệ thống giao vận có thể đồng thời dùng MongoDB làm nguồn đơn hàng, Cassandra cho sự kiện quét, Redis làm cache và Neo4j làm graph projection.

Nếu chụp backup MongoDB lúc 12:00 nhưng Cassandra lúc 11:55, Neo4j lúc 12:02, các bộ dữ liệu có thể mô tả những trạng thái **khác nhau**. Một backup theo từng kho riêng lẻ không tự tạo snapshot nguyên tử cho toàn ứng dụng.

Phương pháp kiến trúc có thể là:

- Chọn **nguồn có thẩm quyền** và định nghĩa một mốc sự kiện/sequence để khôi phục.
- Khôi phục nguồn trước; từ sự kiện và log còn giữ, replay/rebuild các read model.
- Lưu checkpoint của consumer để biết đã áp dụng đến đâu.
- Yêu cầu consumer xử lý event trùng, sai thứ tự và sự kiện đến muộn theo quy tắc rõ.
- Kiểm chứng bất biến ứng dụng sau restore, không chỉ số bản ghi trong từng database.

Nếu dữ liệu không thể tái tạo mà chỉ có ở một projection, phải thay đổi thiết kế hoặc backup nó như dữ liệu có thẩm quyền tương ứng; không tự gắn nhãn “cache” cho một kho chứa thông tin duy nhất.

## 13. Ghi nhiều kho không có nghĩa một transaction xuyên kho

Giả sử một luồng `confirmDelivery` làm ba việc:

1. Cập nhật trạng thái đơn hàng trong MongoDB.
2. Ghi lịch sử vào Cassandra.
3. Cập nhật graph quan hệ trong Neo4j và invalidate cache Redis.

Ngay cả khi **mỗi** lời gọi có xác nhận ghi mạnh trong kho riêng, hệ thống vẫn có thể dừng sau bước 1, trước bước 2 và 3. Không có giao dịch nguyên tử xuyên tất cả kho chỉ nhờ đặt `majority` ở MongoDB và `LOCAL_QUORUM` ở Cassandra.

Một thiết kế khả dĩ:

```mermaid
flowchart TB
    API[Java confirmDelivery] --> TX[Commit state + outbox atomically]
    TX --> AUTH[(Authoritative database)]
    AUTH --> REL[Outbox relay]
    REL --> EVENT[Durable event transport]
    EVENT --> CS[Cassandra event projection]
    EVENT --> NG[Neo4j graph projection]
    EVENT --> RC[Redis cache invalidation]
    CS --> MON[Consumer offsets / reconciliation]
    NG --> MON
    RC --> MON
```

Điều kiện trọng yếu của **transactional outbox** là thay đổi nghiệp vụ và bản ghi outbox được ghi trong **cùng ranh giới giao dịch** của nguồn hỗ trợ. Relay có thể gửi trùng khi bị lỗi sau khi phát sự kiện nhưng trước khi đánh dấu đã phát. Do đó consumer phải có xử lý lặp an toàn theo `eventId`/`operationId` và có phương án replay.

### 13.1. Mốc “đã ghi thành công” của API phải minh bạch

Có ba loại phản hồi nghiệp vụ khác nhau:

- **Command accepted:** hệ thống nhận yêu cầu để xử lý, ví dụ HTTP `202 Accepted`, nhưng chưa kết luận hiệu ứng đã commit.
- **Authoritative committed:** dữ liệu tại nguồn có thẩm quyền đã commit theo chính sách; projection/cache khác có thể chưa theo kịp.
- **Fully propagated:** các projection bắt buộc đã đạt checkpoint quy định; nếu nghiệp vụ thật sự cần mốc này, phải theo dõi và chờ có giới hạn.

Không nên hiển thị “đã cập nhật ở tất cả hệ thống” khi mới chỉ có commit tại nguồn. Đồng thời, không nhất thiết bắt HTTP request chờ mọi projection nếu màn hình công khai cho phép eventual consistency; cần mô tả chính xác lời hứa.

### 13.2. Sự kiện trùng và trạng thái xung đột

Một consumer nên cân nhắc:

- `eventId` đủ để nhận biết một sự kiện đã áp dụng.
- `aggregateVersion` hoặc sequence đảm bảo sự kiện cũ không ghi đè trạng thái mới.
- Phép ghi có điều kiện hoặc transaction bảo vệ checkpoint cùng tác dụng.
- Replay không tạo lại thông báo, điểm thưởng, khoản thanh toán hoặc các side effect bên ngoài.
- Dead-letter/retry có giới hạn và quy trình vận hành khi event không thể giải mã.

Không cần mọi projection phải có giao dịch xuyên kho; nhưng phải có **cơ chế cuối cùng hội tụ và đối soát có thể kiểm chứng**.

## 14. Thiết kế Java: diễn đạt kỳ vọng durability theo use case

Một phương thức `save(Object)` không nói rõ ứng dụng đang chờ điều gì. Có thể tách use case và adapter theo ý nghĩa ghi:

```java
import java.time.Instant;

record ShipmentId(String value) {}
record WriteCommandId(String value) {}

record StateChange(
    ShipmentId shipmentId,
    WriteCommandId requestId,
    String targetStatus,
    long expectedVersion
) {}

record CommitReceipt(
    ShipmentId shipmentId,
    long committedVersion,
    Instant committedAt
) {}

// Hợp đồng: chỉ trả CommitReceipt khi source of truth
// đã xác nhận trạng thái theo mức đã công bố.
// Không hứa các projection khác đã đồng bộ.
interface ShipmentCommandStore {
    CommitReceipt commitStatusChange(StateChange command);
}
```

Với hợp đồng này, adapter phải quyết định cụ thể:

- `expectedVersion` được kiểm tra **nguyên tử** với thao tác ghi bằng cơ chế nào?
- `requestId` có ràng buộc duy nhất và kết quả trả lại cho lần gửi trùng không?
- `committedVersion` được sinh bởi nguồn có thẩm quyền hay client tự đoán?
- Cấu hình MongoDB/Redis/Cassandra/Neo4j nào đáp ứng mức ACK đã tuyên bố?
- Nếu write concern/commit timeout, trả loại lỗi **outcome unknown** hay **definite rejection**?
- Khi client cần đọc sau ghi, làm sao dùng version/causal context để không nhìn thấy giá trị cũ?
- Khi mạng đứt nhưng database đã commit, lúc retry làm sao nhận cùng receipt?

Một interface Java chỉ tổ chức lời hứa; cấu hình adapter, transaction và test mới chứng minh được lời hứa đó. **Không** cho use case tùy ý hạ write concern hoặc durability để giảm latency khi đang xử lý lệnh thanh toán.

### 14.1. Ví dụ Redis Java: OK chưa phải bản sao lưu

Với Lettuce Java client, ví dụ minh họa ở môi trường local:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

final class RedisAckExample {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create(
            "redis://localhost:6379"
        );

        try (StatefulRedisConnection<String, String> conn =
                 client.connect()) {
            String result = conn.sync().set(
                "shipment:101", "delivered"
            );

            System.out.println(result); // Thường là OK
            // KHÔNG được suy ra từ OK rằng AOF đã fsync,
            // replica đã ghi bền hay backup đã chứa giá trị.
        } finally {
            client.shutdown();
        }
    }
}
```

Đoạn mã trên chỉ xác nhận kết quả lệnh Redis theo ngữ nghĩa hiện tại. Muốn tuyên bố durability cao hơn, phải thiết kế và kiểm tra **cấu hình server cùng khả năng khôi phục**. Không đặt mật khẩu Redis vào URI cố định trong mã; trong môi trường thật phải dùng secret management, TLS và quyền tối thiểu.

### 14.2. Một kết quả ghi nên mang bằng chứng gì?

Nếu API cần read-your-writes hoặc đối soát sau timeout, `CommitReceipt` có thể mang `requestId`, version của entity, định danh nguồn ghi và trạng thái nghiệp vụ. Nhưng không nên bịa một thuộc tính `isDurableForever=true`: lời hứa durability phải nằm trong hợp đồng rõ ràng với cấu hình thực tế.

Đối với những thao tác nhận xử lý bất đồng bộ, nên trả `operationId` và trạng thái `PENDING` rõ ràng; khi client kiểm tra lại, server truy vấn nguồn có thẩm quyền hoặc trạng thái workflow đã commit. Trả HTTP 200 chỉ vì đã đưa một event vào RAM của process chưa đủ để tuyên bố nghiệp vụ hoàn tất.

## 15. Thử nghiệm crash, mất node và phục hồi: không chỉ kiểm tra ACK

Để kiểm chứng durability, phải kiểm tra **dữ liệu sau sự cố**, không chỉ log cho thấy server từng trả thành công. Dùng môi trường thử nghiệm được phép; không chủ động tắt hoặc phá hủy tài nguyên production.

### 15.1. Ma trận thí nghiệm

| ID | Tình huống | Điều phải đo/kiểm chứng |
| --- | --- | --- |
| D1 | Ghi 1.000 bản ghi có requestId; ACK rồi restart process có kiểm soát | Số request ACK, số bản ghi đọc lại, version và tính duy nhất |
| D2 | Ghi liên tục rồi dừng process bất ngờ trong test | Các ghi đã ACK nào còn sau phục hồi, ở cấu hình nào |
| D3 | Giả lập mất điện/volume theo môi trường test | Khác biệt giữa journal append, fsync và disk durability |
| D4 | MongoDB primary ngừng sau ghi `w:1` | Có thể rollback/mất ghi đã ACK trong điều kiện nào |
| D5 | MongoDB `majority` và journaling theo cấu hình | Mức sống sót qua failover, latency, write concern timeout |
| D6 | Redis RDB-only và AOF `everysec`/`always` ở cùng tải | Cửa sổ dữ liệu có thể mất, thời gian replay, ảnh hưởng p95/p99 |
| D7 | Redis replica failover sau `SET` / `WAIT` | Replica đã ACK có đủ dữ liệu cho kết quả mong muốn không |
| D8 | Cassandra ghi `LOCAL_ONE` so với `LOCAL_QUORUM` | Số replica ACK, thay đổi ở DC, lỗi và dữ liệu phục hồi |
| D9 | Cassandra thay đổi `commitlog_sync` trong môi trường test | Khác biệt về sync/latency/durability theo cấu hình |
| D10 | Neo4j writer mất kết nối trong giao dịch | Giao dịch nào commit, client nào nhận timeout, kết quả sau failover |
| D11 | Khôi phục backup cũ sau khi đã delete hoặc expire dữ liệu | TTL, tombstone/deletion và dữ liệu có bị “sống lại” trái ý không |
| D12 | Khôi phục MongoDB nguồn và rebuild Redis/Cassandra/Neo4j | Projection hội tụ đúng theo checkpoint, không tạo side effect trùng |
| D13 | Cố tình xóa nhầm dữ liệu trong test rồi restore | Backup độc lập có khôi phục được dữ liệu đã replicate xóa không |
| D14 | Ghi nhận ACK nhưng mất toàn bộ node/storage trong một failure domain | RPO và cơ chế phục hồi thực tế, không dựa vào số lượng node trên sơ đồ |

Có thể thu hẹp test theo công nghệ thật sự đang dùng. Nếu không có khả năng tạo lỗi mất điện thực tế, hãy mô tả rõ **giới hạn của phép thử** thay vì tuyên bố đã chứng minh chịu power loss chỉ từ việc restart process.

### 15.2. Lập một sổ đối chiếu ghi trước khi gây lỗi

Mỗi request thử nghiệm nên có một mã duy nhất, ví dụ:

```text
requestId, businessKey, expectedVersion, startTime, responseStatus
R-101, S-101, 11, 2026-11-29T09:00:00Z, ACK
R-102, S-102, 12, 2026-11-29T09:00:01Z, TIMEOUT
R-103, S-103, 13, 2026-11-29T09:00:02Z, ACK
```

Sau khi phục hồi, dùng truy vấn **đúng mức nhất quán đã thiết kế**, so sánh:

- Ghi **đã ACK** nhưng không khôi phục được (vi phạm kỳ vọng nếu nằm trong phạm vi bảo đảm).
- Ghi **timeout** nhưng xuất hiện sau phục hồi (chứng minh timeout không có nghĩa “chưa commit”).
- Các request bị áp dụng trùng, sai version hoặc mất một phần bất biến.
- Event/outbox nào chưa được projection áp dụng và mất bao lâu để theo kịp.
- Độ trễ và số lỗi trong các cửa sổ trước, trong và sau failover.

Nhớ rằng một bản ghi không còn sau khôi phục có thể đã **hết hạn hợp lệ theo TTL**. Khi đo dữ liệu mất ngoài ý muốn, phải tách trường hợp hết hạn/xóa đúng chính sách.

### 15.3. Chọn phép đo theo lời hứa trước khi tối ưu tốc độ

Một bộ chỉ số hữu ích:

- Tỷ lệ ghi được ACK với từng write concern/consistency level.
- `p50/p95/p99` độ trễ ghi đầu cuối, bao gồm retry có kiểm soát.
- Số sự kiện `unknown write outcome` và thời gian đối soát.
- Số bản ghi đã ACK không tồn tại sau phép thử lỗi trong phạm vi hợp đồng.
- Trễ replication, trễ AOF/fsync, lỗi commit log hoặc transaction log theo metric khả dụng.
- Thời điểm backup cuối cùng, backup lag và kết quả restore định kỳ.
- RPO thực tế, RTO thực tế trong từng kịch bản test.
- Thời gian khôi phục read models, backlog event và tỷ lệ event được replay.
- Số thao tác xóa/TTL chậm hơn yêu cầu hoặc dữ liệu xuất hiện lại sau restore.

Một dashboard chỉ có `write_latency` không cho biết một ACK có còn sống sau crash hay không. Ngược lại, chỉ xem `replication lag` không chứng minh file backup có thể restore.

## 16. Các hiểu lầm thường gặp

| Nhận định sai | Vì sao sai | Cách sửa |
| --- | --- | --- |
| “Driver trả success nên chắc đã xuống đĩa” | ACK phụ thuộc cấu hình và sản phẩm | Xác định mức xác nhận, journaling/AOF/commit log |
| “Có 3 replica nên không thể mất dữ liệu” | Replication có thể async; các replica có thể chung failure domain | Kiểm tra replica ACK, sync, placement, failover, backup |
| “Quorum nghĩa là mọi node đều fsync” | Quorum đếm xác nhận, sync là chính sách khác | Tách CL/write concern khỏi cấu hình lưu trữ từng node |
| “Redis WAIT đảm bảo dữ liệu bền khi mất điện” | Replication ACK không đồng nghĩa disk flush | Kiểm tra AOF, `appendfsync`, WAITAOF khi có, backup |
| “RDB có rồi nên mọi lệnh vừa ACK đều còn” | Snapshot theo chu kỳ có thể lùi thời gian | Đo recovery point từ snapshot thật |
| “Cassandra đã ghi memtable nên không cần commit log” | Memtable là cấu trúc bộ nhớ | Xem `durable_writes`, commit log và cấu hình sync |
| “MongoDB majority mặc định giống j:true ở mọi nơi” | Journaling majority có điều kiện cấu hình/version | Kiểm tra write concern và storage cụ thể |
| “Neo4j transaction thành công tức là Redis cũng đã cập nhật” | Không có transaction xuyên kho tự động | Outbox/event và consumer idempotent |
| “Backup thay được replica cho độ sẵn sàng” | Restore cần thời gian, không phục vụ online tức thì | Tách HA, RTO và backup/PITR |
| “Delete rồi sẽ không còn byte nào trên đĩa” | Log, SSTable, snapshot và backup có vòng đời riêng | Chính sách retention, compact, key management, kiểm chứng |
| “Timeout nghĩa là server chưa làm gì” | Phản hồi có thể mất sau commit | Dùng request ID, tra cứu và retry an toàn |
| “Dữ liệu durable sẽ tồn tại mãi” | TTL, retention, eviction và xóa có chủ đích | Phân biệt durability với lifecycle |

## 17. Bài tập tình huống: xác nhận giao hàng qua bốn kho

Giả sử một hệ thống Java xử lý sự kiện giao hàng. Kiến trúc:

- MongoDB lưu trạng thái cuối của shipment và là **nguồn có thẩm quyền**.
- Cassandra lưu lịch sử scan theo thiết bị và ngày.
- Redis giữ cache 15 phút phục vụ màn hình theo dõi.
- Neo4j là projection của mạng lưới liên kết shipment–warehouse.
- Ứng dụng chỉ được thông báo **“Đã giao thành công”** sau khi trạng thái gốc được xác nhận theo chính sách đã công bố; projection có thể chậm cập nhật.

Bạn cần thiết kế:

1. **Hợp đồng ghi:** khi nào Java trả `CommitReceipt`, mức `writeConcern`/journal cho MongoDB và cách xử lý `matchedCount=0`?
2. **Idempotency:** nếu POST được gửi hai lần với cùng `requestId`, làm sao không phát sinh hai lần tính điểm/hoàn phí?
3. **Sao chép dữ liệu:** outbox/event từ nguồn gốc tới Cassandra, Redis, Neo4j; consumer xử lý event lặp và sai thứ tự thế nào?
4. **Độ bền theo mức lỗi:** process crash, primary failover, mất ổ đĩa, mất toàn region — RPO/RTO nào hợp lệ?
5. **Lifecycle:** Redis TTL hết hạn, Cassandra TTL/tombstone (nếu có), MongoDB dữ liệu đơn cần giữ bao lâu, Neo4j projection có thể rebuild bằng nguồn nào?
6. **Backup/restore:** nếu khôi phục MongoDB tới mốc trước một lệnh xóa hợp lệ, làm sao áp dụng lại yêu cầu xóa?
7. **Kiểm thử:** lập ít nhất sáu test case cho ACK, timeout, failover, restore, replay và xóa dữ liệu.
8. **Quyết định chi phí/latency:** nếu thời gian chờ majority+journaling lớn hơn SLO, bạn sẽ điều chỉnh SLO/thiết kế nào, thay vì lén giảm ngưỡng durability?

**Gợi ý đánh giá:** một lời giải đạt yêu cầu phải phân biệt “source committed” với “projection caught up”, chỉ rõ trường hợp timeout không xác định, và không nhầm replication với khả năng restore.

## 18. Checklist trước khi khẳng định một ghi đã bền vững

Với từng hành động ghi quan trọng, xác minh:

1. **Ý nghĩa của phản hồi:** ACK theo mức nào, trong những điều kiện nào?
2. **Phạm vi nguyên tử:** một key, document, partition, transaction hay nhiều dịch vụ?
3. **Chính sách lưu trữ:** journal/WAL/AOF/commit log có được đồng bộ phù hợp với failure model không?
4. **Replication:** bao nhiêu replica xác nhận và các bản sao có độc lập failure domain không?
5. **Mức lỗi phải chịu:** process crash, power loss, mất node/đĩa/site được kiểm thử riêng.
6. **RPO và RTO:** có mục tiêu cụ thể, bằng chứng từ recovery test và người chịu trách nhiệm không?
7. **Backup/PITR:** có bản sao độc lập, lịch restore test và quy trình rebuild projection không?
8. **Timeout/unknown outcome:** có idempotency key và cách đối soát theo nguồn có thẩm quyền không?
9. **Vòng đời:** TTL, retention, eviction, tombstone và backup expiry được định nghĩa đúng chưa?
10. **Đọc sau ghi:** màn hình quan trọng có cơ chế không hiển thị phiên bản cũ sai cam kết không?
11. **Quan sát:** có metric persistence failure, replica lag, restore result, dữ liệu mất và yêu cầu không rõ trạng thái không?
12. **Kiểm thử chấp nhận:** các ACK đã ghi lại được kiểm chứng sau lỗi, không chỉ trong lúc cụm khỏe.

**Kết luận:** một kết quả “ghi đã được xác nhận” chỉ có ý nghĩa theo **mức xác nhận, cấu hình lưu bền, topology và phạm vi sự cố đã nêu**. Ứng dụng Java chỉ nên hứa “đã lưu bền” khi biết lời hứa đó được hệ thống thực thi và có thể kiểm chứng sau crash/failover. Ngay cả khi có replication, journaling và transaction, vẫn cần backup/restore và chính sách vòng đời để dữ liệu tồn tại — hoặc được xóa — đúng với yêu cầu nghiệp vụ.
