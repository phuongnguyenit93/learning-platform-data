# Kiểm thử topology cần thiết cho giao dịch hoặc khả năng chịu lỗi

Trong một ứng dụng Java dùng NoSQL, kiểm thử một database chạy đơn lẻ thường đủ để xác nhận thao tác CRUD, mapping dữ liệu hoặc truy vấn cơ bản. Nhưng một số cam kết của ứng dụng chỉ tồn tại khi database được triển khai dưới **topology phù hợp**: MongoDB cần replica set hoặc sharded cluster để chạy giao dịch nhiều tài liệu; Redis Sentinel/Cluster mới bộc lộ thay đổi vai trò node và chuyển hướng kết nối; Cassandra phải có nhiều replica mới kiểm tra được consistency level; Neo4j phải có cluster mới kiểm tra được routing và chuyển vai trò ghi.

Chủ đề này hướng dẫn chọn và kiểm thử topology cho các đường đọc/ghi của Java tới MongoDB, Redis, Cassandra và Neo4j. Trọng tâm là chứng minh các bất biến dữ liệu và hành vi phục hồi khi một node hoặc đường mạng gặp sự cố. Bài viết không giả định rằng cứ khởi chạy nhiều container là đã kiểm thử được khả năng chịu lỗi.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt topology đủ để **thực thi một tính năng** với topology đủ để **chứng minh khả năng chịu lỗi**.
2. Chọn số node, vai trò node, replication factor, consistency level và cấu hình Java driver phù hợp với giả thuyết kiểm thử.
3. Thiết kế kịch bản giao dịch thành công, rollback, kết quả commit không rõ ràng, failover, mất quorum, chuyển hướng truy vấn và đọc dữ liệu sau khi ghi.
4. Dựng một bài kiểm thử tích hợp MongoDB với JUnit 5 và Testcontainers, đồng thời phác thảo các bài kiểm thử nhiều node cho Redis, Cassandra và Neo4j.
5. Viết assertion có thời hạn, thu thập bằng chứng và tách lỗi của ứng dụng khỏi lỗi do môi trường kiểm thử.

## 2. Topology là một phần của điều kiện kiểm thử

**Topology** mô tả tập node và quan hệ giữa chúng: số node, vai trò primary/replica hoặc leader/follower, cách bầu chọn, vùng triển khai, replication factor, tuyến kết nối và khả năng nhìn thấy nhau qua mạng. Bên cạnh topology của máy chủ còn có **topology nhìn từ client**: Java driver có biết các node, có tự khám phá primary mới và có định tuyến đúng request hay không?

Ví dụ, một ca kiểm thử ghi đơn hàng và sự kiện outbox vào hai collection có thể chạy đúng trên MongoDB replica set một node. Kết quả ấy chứng minh đường mã giao dịch hoạt động, nhưng **không** chứng minh ứng dụng tiếp tục phục vụ khi primary ngừng hoạt động. Muốn kiểm thử failover, phải có thêm thành viên đủ điều kiện bầu chọn và một client có khả năng tái khám phá primary.

Mỗi bài kiểm thử nên khai báo đủ năm thành phần:

| Thành phần | Câu hỏi phải trả lời | Ví dụ |
|---|---|---|
| Bất biến | Điều gì bắt buộc đúng đối với dữ liệu? | Đã commit đơn hàng thì sự kiện outbox tương ứng phải tồn tại |
| Topology | Cần tối thiểu những node, vai trò, cấu hình nào? | Replica set MongoDB có ba thành viên mang dữ liệu |
| Hành động | Ghi/đọc trong điều kiện nào? | Ghi với write concern majority, sau đó đọc lại |
| Sự cố | Phá vỡ điều kiện nào, vào thời điểm nào? | Cho primary ngừng hoạt động sau khi nhận xác nhận commit |
| Oracle | Dựa vào bằng chứng nào để kết luận pass/fail? | Dữ liệu duy nhất, trạng thái election, kết quả truy vấn sau khi hội tụ |

Không được lấy một trong các dấu hiệu sau làm bằng chứng duy nhất: cổng TCP đã mở, container báo running, có log "started", driver không ném exception, hoặc request retry cuối cùng trả về thành công. Database có thể chưa đạt quorum, chưa hoàn tất bầu chọn, đang phục hồi dữ liệu hoặc client vẫn giữ địa chỉ node cũ.

## 3. Chọn topology theo điều muốn chứng minh

| Hệ lưu trữ | Topology tối thiểu cho tính năng | Topology để kiểm thử chịu lỗi | Điều dễ kết luận sai |
|---|---|---|---|
| **MongoDB** | Replica set **một node** đủ thực thi giao dịch nhiều tài liệu; standalone không đủ | Thường dùng **ba thành viên có dữ liệu và có quyền bầu chọn** để thử mất primary, bầu chọn và majority write | Giao dịch pass trên một node không chứng minh failover |
| **Redis** | Một node đủ kiểm tra MULTI/EXEC hoặc WATCH trong phạm vi một node | Sentinel: primary, replica và các Sentinel có quorum; Cluster: nhiều primary, thêm replica nếu cần thử promotion | Redis Cluster không tự biến thao tác trên nhiều hash slot thành một giao dịch |
| **Apache Cassandra** | Một node đủ kiểm tra driver/CQL và mô hình dữ liệu đơn giản | Ít nhất ba node, keyspace có replication factor phù hợp, ví dụ RF=3 để thử QUORUM khi mất một replica; nhiều datacenter nếu kiểm tra LOCAL_QUORUM theo DC | Một node không chứng minh được hành vi quorum; batch không tương đương transaction ACID tổng quát |
| **Neo4j** | Một server đủ kiểm tra ACID transaction và Cypher | Cluster có nhiều primary (thực hành thường dùng ba primary) để thử writer switch, routing và bookmark | Giao dịch trên một server không chứng minh Java driver theo kịp leader mới |

Các con số là **topology ví dụ cho mục tiêu kiểm thử**, không phải quy tắc triển khai duy nhất cho mọi phiên bản, tải và yêu cầu vận hành. Với kiểm thử failover thật, phải bảo đảm các node có vai trò và quyền bầu chọn thực sự; chỉ nhân bản container không bảo đảm điều đó.

### 3.1. MongoDB: replica set, transaction và primary election

MongoDB bảo đảm tính nguyên tử cho từng tài liệu. Nếu một nghiệp vụ cần cập nhật nhiều tài liệu/collection cùng giao dịch, hãy chạy trên **replica set hoặc sharded cluster** và dùng **ClientSession**. Trên một MongoDB standalone, ca kiểm thử CRUD có thể pass dù mã giao dịch nhiều tài liệu chưa được xác nhận.

Chia hai mức kiểm thử:

- **Transaction path**: replica set một node; chèn hai bản ghi cùng transaction, xác nhận commit tạo cả hai và abort không để lại bản ghi nào.
- **Failover path**: replica set nhiều node, thực hành ba thành viên có dữ liệu; xác nhận primary hiện tại, ghi với mức xác nhận phù hợp, gây step-down hoặc ngắt primary, đợi bầu chọn có giới hạn rồi xác minh dữ liệu sau kết nối lại.

Ở mức giao dịch, nên thử cả hai nhóm lỗi: **TransientTransactionError** có thể yêu cầu chạy lại toàn bộ transaction, còn **UnknownTransactionCommitResult** có thể cần thử lại commit hoặc tra cứu trạng thái bằng khóa nghiệp vụ. Không tự chạy lại toàn bộ nghiệp vụ nếu chưa xử lý nguy cơ tạo tác dụng phụ hai lần. Phương thức transaction callback của MongoDB Java driver hỗ trợ retry cho một số lỗi thích hợp, nhưng ứng dụng vẫn phải thiết kế các tác dụng phụ ngoài database sao cho an toàn.

Chú ý: write concern **majority** trên replica set một node không mô phỏng được durability khi mất primary. Kiểm thử nhiều node phải kiểm tra write concern thực tế, trạng thái replication và điều kiện election.

### 3.2. Redis: không đồng nhất transaction, replication và cluster

Redis **MULTI/EXEC** nhóm các lệnh để thực thi tuần tự mà không xen lệnh từ client khác trong lúc EXEC. Nó **không** cung cấp rollback tổng quát nếu một lệnh khi thực thi phát sinh lỗi; WATCH giúp kiểm tra điều kiện cập nhật lạc quan. Đây là các tính chất có thể thử trên một instance đơn lẻ.

Khả năng chịu lỗi là câu chuyện khác:

- **Redis Sentinel** theo dõi một primary và các replica, phát hiện lỗi và thúc đẩy chuyển vai trò. Kiểm thử cần nhiều Sentinel đủ quorum, replica có thể được promotion, và Java client cấu hình chế độ Sentinel (chẳng hạn Lettuce hoặc Jedis) để cập nhật địa chỉ primary.
- **Redis Cluster** chia key theo hash slot. Thử thao tác nhiều key ở các slot khác nhau phải dự kiến lỗi **CROSSSLOT** đối với các lệnh yêu cầu cùng slot; nếu nghiệp vụ cần nhiều key trong một thao tác, sử dụng hash tag phù hợp, ví dụ **order:{42}:state** và **order:{42}:lock**. Test client phải xử lý chuyển hướng MOVED/ASK.
- Khi thử **failover của Redis Cluster**, chỉ có nhiều primary là chưa đủ: shard được thử phải có replica có thể tiếp quản và cluster còn điều kiện đạt được trạng thái phục vụ.

Replication Redis mặc định là bất đồng bộ. Một write được primary xác nhận có thể chưa đến replica trước khi primary gặp sự cố. Lệnh WAIT xác nhận một số replica đã nhận write ở thời điểm chờ, nhưng **không biến Redis thành hệ thống giao dịch đồng thuận mạnh hoặc bảo đảm durability tuyệt đối**. Vì vậy, acceptance criteria phải nêu rõ mức mất dữ liệu cho phép theo thiết kế.

### 3.3. Cassandra: replica và consistency level quyết định kết quả

Giả sử một datacenter có ba Cassandra node và keyspace đặt **RF=3** theo chiến lược replication phù hợp. Với **QUORUM**, phép đọc/ghi cần phản hồi từ hai trên ba replica. Khi một replica ngừng hoạt động và hai replica còn lại khỏe mạnh, các phép đọc/ghi yêu cầu QUORUM có thể vẫn thành công; mất thêm replica thì không còn đủ quorum. Nếu hệ thống có nhiều datacenter, **LOCAL_QUORUM** tính trên replica của datacenter cục bộ, nên kiểm thử phải tạo đúng topology nhiều DC và cấu hình local DC trong Java driver.

Những kiểm thử nên có:

1. Ghi với consistency level yêu cầu, xác nhận đọc lại sau ghi ở consistency level tương ứng.
2. Dừng một replica và đo tính sẵn sàng của request QUORUM; phục hồi node và theo dõi trạng thái replica.
3. Dừng đủ số replica để mất quorum; xác nhận driver trả lỗi có thể phân loại, request dừng theo timeout và ứng dụng không ghi nhận kết quả thành công giả.
4. Nếu dùng **lightweight transaction (LWT)** với điều kiện IF, cho hai writer cạnh tranh cùng partition và xác nhận chỉ một điều kiện thắng. LWT dùng cơ chế đồng thuận theo phạm vi hỗ trợ, khác với batch nhiều partition.

**LOGGED BATCH không tạo ra transaction ACID nhiều partition theo nghĩa thông thường**: batch hỗ trợ thực thi và khôi phục các mutation liên quan, nhưng không cung cấp isolation tổng quát như một giao dịch trên MongoDB hoặc Neo4j. Không lấy việc batch trả thành công làm bằng chứng rằng mọi reader sẽ thấy tất cả thay đổi cùng một thời điểm.

### 3.4. Neo4j: giao dịch ACID, routing và causal consistency

Neo4j một server đủ để kiểm thử commit, rollback, ràng buộc và Cypher. Khi ứng dụng phụ thuộc khả năng chuyển primary, cần một **cluster** thực sự để kiểm tra bầu chọn writer, định tuyến đọc/ghi và việc đọc theo sau một lần ghi.

Với Neo4j Java Driver, URI dạng **neo4j://** cho phép driver sử dụng routing khi được cấu hình và server hỗ trợ; URI **bolt://** thường chỉ định kết nối trực tiếp tới endpoint. Các session và transaction function như **executeWrite**/**executeRead** hỗ trợ mô hình retry do driver quản lý. Ứng dụng phải tránh đặt tác dụng phụ không idempotent bên trong callback có thể chạy lại.

Trong kịch bản ghi trên writer cũ rồi chuyển vai trò, phải kiểm tra **bookmark/causal chain** khi kỳ vọng đọc được bản ghi vừa commit ở một session hoặc thành viên khác. Nếu không chuyển bookmark đúng cách, việc đọc từ một bản sao chậm có thể thấy dữ liệu cũ dù transaction ghi đã hoàn tất.

## 4. Thiết kế bài kiểm thử trước khi dựng cluster

Hãy bắt đầu từ **hành vi người dùng**. Ví dụ một dịch vụ Java tiếp nhận đơn hàng: MongoDB lưu đơn hàng và outbox, Redis lưu trạng thái tạm thời, Cassandra lưu chuỗi sự kiện truy vấn, Neo4j lưu quan hệ giữa khách hàng và sản phẩm. Không có giao dịch nguyên tử xuyên cả bốn hệ lưu trữ; mỗi bài kiểm thử cần xác định ranh giới transaction thực tế.

Một đặc tả kiểm thử có thể viết theo dạng:

> **Given** MongoDB replica set có primary và hai secondary, Java driver đã khám phá topology, một orderId chưa tồn tại. **When** ứng dụng ghi đơn hàng cùng outbox với transaction và primary cũ mất kết nối ngay sau lúc commit được gửi đi. **Then** sau khi topology có primary mới, ứng dụng kiểm tra theo orderId và không tạo bản ghi trùng; kết quả giao dịch được phân loại là đã commit, chưa commit hoặc chưa rõ cần đối soát. Mọi lần đợi đều có giới hạn.

Phân biệt ba lớp assertion:

| Lớp | Cần xác minh | Không nên lấy làm bằng chứng thay thế |
|---|---|---|
| **Dữ liệu** | Số bản ghi, khóa duy nhất, phiên bản, giá trị cuối cùng, có/không có partial write | Chỉ thấy response HTTP 200 |
| **Topology** | Node nào là writer/primary, replica đã đồng bộ, quorum đủ hay thiếu, cluster sẵn sàng | Chỉ thấy container đang chạy |
| **Ứng dụng** | Driver tự định tuyến lại, timeout có giới hạn, retry đúng loại lỗi, idempotency được giữ | Chỉ thấy thư viện tự retry trong log |

Phải chọn **thời điểm gây lỗi**. Dừng primary **trước khi** gửi transaction chủ yếu kiểm tra fail-fast/retry trước commit; dừng **khi commit đang truyền** kiểm tra trạng thái commit không xác định; dừng **sau xác nhận commit** kiểm tra việc giữ dữ liệu đã được xác nhận. Ba trường hợp có ý nghĩa khác nhau và không nên gộp thành một assertion.

## 5. Thực hành Java: transaction cần replica set ngay cả khi chỉ có một node

Ví dụ sau dùng **JUnit 5**, **Testcontainers MongoDB module** và **MongoDB Java Sync Driver**. Với Testcontainers phiên bản **1.20.x**, lớp MongoDBContainer tạo một MongoDB replica set một node và cung cấp connection string qua getReplicaSetUrl(). Nếu dự án dùng Testcontainers 2.x, cần dùng đúng package/module của phiên bản đó.

~~~java
import static com.mongodb.client.model.Filters.eq;
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.UUID;

import com.mongodb.ReadConcern;
import com.mongodb.TransactionOptions;
import com.mongodb.WriteConcern;
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import org.bson.Document;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.MongoDBContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
class MongoTransactionTopologyIT {

    @Container
    static final MongoDBContainer mongo =
            new MongoDBContainer(DockerImageName.parse("mongo:7.0"));

    @Test
    void abortAndCommitRespectAtomicityAcrossCollections() {
        try (MongoClient client = MongoClients.create(mongo.getReplicaSetUrl());
             ClientSession session = client.startSession()) {

            MongoDatabase db = client.getDatabase("topology_it");
            MongoCollection<Document> orders = db.getCollection("orders");
            MongoCollection<Document> outbox = db.getCollection("outbox");

            TransactionOptions options = TransactionOptions.builder()
                    .readConcern(ReadConcern.SNAPSHOT)
                    .writeConcern(WriteConcern.MAJORITY)
                    .build();

            String abortedId = UUID.randomUUID().toString();
            session.startTransaction(options);
            orders.insertOne(session, new Document("_id", abortedId)
                    .append("state", "CREATED"));
            outbox.insertOne(session, new Document("_id", abortedId)
                    .append("event", "OrderCreated"));
            session.abortTransaction();

            assertEquals(0L, orders.countDocuments(eq("_id", abortedId)));
            assertEquals(0L, outbox.countDocuments(eq("_id", abortedId)));

            String committedId = UUID.randomUUID().toString();
            session.startTransaction(options);
            orders.insertOne(session, new Document("_id", committedId)
                    .append("state", "CREATED"));
            outbox.insertOne(session, new Document("_id", committedId)
                    .append("event", "OrderCreated"));
            session.commitTransaction();

            assertEquals(1L, orders.countDocuments(eq("_id", committedId)));
            assertEquals(1L, outbox.countDocuments(eq("_id", committedId)));
        }
    }
}
~~~

**Kết quả kỳ vọng:** nhánh abort không để lại bản ghi nào; nhánh commit xuất hiện đủ hai bản ghi. ID ngẫu nhiên tách dữ liệu kiểm thử. Bài này có thể chạy trên máy hoặc CI có Docker, và chỉ chứng minh **đường mã transaction và tính nguyên tử trong topology một node**.

Để chuyển sang kiểm thử khả năng chịu lỗi, cần thêm fixture replica set nhiều node, node có tên mạng mà MongoDB driver truy cập được, thao tác gây step-down/kill node có kiểm soát và assertion sau bầu chọn. Không biến bài kiểm thử đơn node ở trên thành "failover test" chỉ bằng cách gọi docker stop: một-node replica set không có thành viên khác để lên primary.

### 5.1. Tránh kiểm thử commit không rõ kết quả bằng cách retry mù

Giả sử Java gửi lệnh commit, nhưng kết nối mất trước khi client nhận phản hồi. Có thể transaction đã commit hoặc chưa. Một thiết kế an toàn gồm:

1. Đặt **orderId hoặc idempotency key** ổn định cho toàn bộ lần thực hiện nghiệp vụ, có unique constraint/index thích hợp.
2. Phân loại lỗi từ driver: lỗi trước commit khác với kết quả commit không xác định.
3. Khi retry không chắc chắn, truy vấn dữ liệu theo khóa ổn định và áp dụng quy tắc đối soát; thử lại commit theo hướng dẫn driver khi session còn hợp lệ.
4. Kiểm tra sau hội tụ rằng **không có hai đơn hàng hoặc hai outbox event cùng khóa nghiệp vụ**. Nếu có hệ thống tiêu thụ sự kiện, consumer cũng phải xử lý trùng lặp theo thiết kế.

Một transaction database không tự bảo vệ email, HTTP call, message publish hoặc thao tác ngoài database được thực hiện trong callback có thể retry. Những tác dụng phụ đó nên đi qua ranh giới rõ ràng như transactional outbox và consumer idempotent.

## 6. Bài kiểm thử nhiều node: kịch bản và oracle

Không nên đưa tất cả kịch bản vào một bài kiểm thử dài. Mỗi hàng dưới đây là một trường hợp có fixture, hành động và oracle riêng.

| Mã | Fixture | Hành động | Điều kiện pass |
|---|---|---|---|
| M1 | MongoDB replica set ba thành viên; Java driver biết các host; write concern majority | Commit bản ghi, dừng primary, đợi bầu chọn, đọc lại qua replica set URI | Dữ liệu đã nhận xác nhận majority vẫn tìm thấy; driver định tuyến được tới primary mới trong thời hạn quy định |
| M2 | MongoDB replica set nhiều node | Cắt kết nối đúng lúc commit và thử lại theo chính sách ứng dụng | Mỗi business key xuất hiện tối đa một lần; không suy diễn thất bại chỉ từ timeout |
| R1 | Redis Sentinel có primary, replica và đủ Sentinel cho quorum; Java client Sentinel-aware | Dừng primary rồi tiếp tục thao tác key | Có primary mới; client tự khám phá; thao tác hoàn thành trong thời hạn; dữ liệu mất/giữ đúng chính sách đã công bố |
| R2 | Redis Cluster có các hash slot phân bố lên nhiều primary | Truy cập key nằm ở slot khác nhau, sau đó thay đổi chủ sở hữu slot hoặc failover | Client xử lý MOVED/ASK; kiểm thử nhiều key cùng slot thành công; lệnh yêu cầu một slot với key khác slot bị từ chối đúng |
| C1 | Cassandra RF=3 trên ba node trong một DC; local DC cấu hình đúng | Ghi/đọc QUORUM khi một node dừng | Vẫn có đủ hai replica để phục vụ yêu cầu; dữ liệu đọc đúng |
| C2 | Cùng Cassandra topology, hai replica dừng | Gửi yêu cầu QUORUM với timeout xác định | Request báo thiếu khả dụng/quorum hoặc timeout hợp lệ, không trả thành công giả, không treo vô hạn |
| N1 | Neo4j cluster có nhiều primary; dùng neo4j:// | Ghi transaction, chuyển writer, tiếp tục ghi/đọc | Java driver định tuyến lại; transaction retry an toàn; dữ liệu nhất quán theo bookmark/causal chain |

Ở M1, mệnh đề "dữ liệu đã nhận majority write vẫn tồn tại" cần được đánh giá trong điều kiện mạng và cấu hình đúng, với một primary mới được bầu bởi quorum. Ở R1, không thể mặc nhiên đòi hỏi mọi write đã ACK vẫn tồn tại sau failover bất đồng bộ. Ở C2, hệ thống phải **phản hồi lỗi rõ ràng** khi điều kiện không đủ; lỗi có kiểm soát cũng là một kết quả kiểm thử đúng.

### 6.1. Ví dụ thiết kế failover MongoDB

Một bài kiểm thử có thể thực hiện theo chuỗi:

~~~text
Khởi tạo replica set 3 node
  -> chờ 1 PRIMARY và 2 SECONDARY khỏe mạnh
  -> tạo dữ liệu theo orderId với majority write
  -> ghi nhận tên node PRIMARY hiện tại
  -> stop/step-down PRIMARY cũ
  -> thăm dò cho đến khi PRIMARY mới được bầu (có deadline)
  -> truy vấn bằng replica set connection string
  -> assert orderId tồn tại đúng một lần
  -> khôi phục node và xác nhận topology hồi phục
~~~

Điểm quan trọng là **driver phải dùng replica set connection string có khả năng khám phá thành viên**. Đối với môi trường container, hostname do server quảng bá phải phân giải và truy cập được từ JVM chạy test. Nếu test chạy trên host nhưng replica set chỉ công bố hostname nội bộ Docker, lỗi kết nối sẽ phản ánh fixture sai hơn là lỗi transaction của ứng dụng.

### 6.2. Ví dụ thiết kế Cassandra quorum

Với RF=3 trong một DC, QUORUM cần hai replica. Nên có ba pha độc lập:

| Pha | Replica khỏe | Request CL=QUORUM | Assertion |
|---|---:|---|---|
| Bình thường | 3/3 | Ghi rồi đọc | Thành công, giá trị đúng |
| Mất một node | 2/3 | Ghi rồi đọc | Có thể thành công khi hai replica còn lại sẵn sàng |
| Mất hai node | 1/3 | Ghi hoặc đọc | Không đủ replica, trả lỗi có giới hạn |

Fixture phải xác nhận đúng **replica thực sự phụ trách partition được truy vấn**, chứ không chỉ đếm tổng node của cluster. Với token placement và multi-DC, số node đang chạy trong toàn cluster không phải là số replica đủ điều kiện cho mọi key. Trước khi đọc để đánh giá consistency, kiểm tra schema agreement và trạng thái node ổn định.

### 6.3. Ví dụ thiết kế Redis Cluster và Neo4j routing

**Redis Cluster:** tạo hai key không có chung hash tag để kiểm chứng lệnh nhiều key có ràng buộc cùng slot bị từ chối; tạo hai key có chung hash tag để kiểm chứng đường mã hợp lệ. Sau đó chuyển quyền sở hữu slot hoặc gây failover của shard có replica, quan sát Java client cập nhật bản đồ slot và xử lý chuyển hướng. Không khẳng định mọi thao tác có thể retry an toàn: các lệnh không idempotent cần được xem xét riêng.

**Neo4j:** khởi tạo cluster, dùng URI routing, thực hiện executeWrite và ghi lại bookmark sau commit. Khi writer đổi, khởi tạo session đọc có bookmark phù hợp và kiểm chứng node đọc thấy dữ liệu đã commit. Phải xác nhận giao dịch chỉ tạo một quan hệ/đối tượng theo khóa nghiệp vụ nếu callback có thể chạy lại.

## 7. Tổ chức fixture và failure injection cho CI

### 7.1. Chuẩn bị và xác nhận trạng thái sẵn sàng

Có thể dùng Testcontainers cho bài kiểm thử đơn node và các container có thể ghép mạng; với topology nhiều node, Docker Compose/Testcontainers Compose hoặc một môi trường CI chuyên dụng thường giúp quản lý địa chỉ node, cấu hình cluster và vòng đời dễ hơn. **Pin phiên bản image** và driver trong CI để giảm biến động; bảo đảm tài nguyên máy đủ cho số node.

| Công nghệ | Tín hiệu readiness cần kiểm tra | Cấu hình Java client cần khớp |
|---|---|---|
| MongoDB | rs.status/hello cho biết primary và secondary theo dự kiến; đủ voting majority | Connection string replica set, server selection timeout, read/write concern |
| Redis Sentinel/Cluster | Sentinel biết primary hoặc cluster_state:ok; các slot/node theo kỳ vọng | Chế độ Sentinel/Cluster, discovery, command timeout, retry policy |
| Cassandra | Node trạng thái UN, keyspace RF đã tạo, schema agreement | Contact points, local datacenter, consistency level, request timeout |
| Neo4j | Cluster có writer và các server được phân vai, routing hoạt động | URI neo4j://, authentication, session bookmark, transaction timeout |

Các lệnh quản trị nên chạy **trong phạm vi fixture** với quyền hạn riêng cho test. Không tùy tiện gây lỗi lên database dùng chung cho người khác. Mỗi ca kiểm thử phải có namespace hoặc khóa dữ liệu riêng, đồng thời biết chính xác container/node nào đang bị tác động.

### 7.2. Failure injection phải đúng với giả thuyết

Sử dụng sự cố được kiểm soát: dừng tiến trình database, step-down writer, ngắt một liên kết mạng, tăng latency hoặc làm rớt gói tin. **Kill node**, **partition mạng** và **làm chậm request** không tương đương: một node vẫn chạy có thể tiếp tục phục vụ nội bộ khi bị cô lập, trong khi network timeout khiến client không biết commit đã hoàn tất hay chưa.

Ghi nhận thời điểm bắt đầu và kết thúc fault, node bị tác động, thời gian bầu chọn, thời gian client phục hồi và mọi exception quan trọng. Đừng chạy các kịch bản phá mạng song song trên cùng cluster vì chúng có thể làm thay đổi tiền điều kiện của nhau.

### 7.3. Đợi trạng thái bằng deadline, không ngủ cố định

Election, replication, schema agreement và client topology refresh là bất đồng bộ. Cách đợi tốt là **poll một điều kiện quan sát được** cho đến deadline rồi thất bại với thông báo chứa trạng thái cuối cùng. Ví dụ dùng Awaitility trong JUnit:

~~~java
await()
    .atMost(Duration.ofSeconds(45))
    .pollInterval(Duration.ofMillis(500))
    .untilAsserted(() -> {
        assertTrue(topologyProbe.hasNewWritablePrimary());
        assertEquals(1L, orderRepository.countByBusinessId(orderId));
    });
~~~

Đoạn mã minh họa cách viết oracle; topologyProbe và orderRepository là adapter của **fixture kiểm thử**, không phải API sẵn có trong các driver. Giới hạn 45 giây chỉ là ví dụ: chọn deadline theo yêu cầu khả dụng và đặc tính CI, ghi rõ lý do nếu nâng giới hạn.

Nên phân biệt hai thời gian:

- **Thời gian ứng dụng được phép trả lời request**: theo timeout/SLO sản phẩm, thường ngắn hơn thời gian cluster hồi phục.
- **Thời gian cho fixture hồi phục và hội tụ**: để test quan sát bầu chọn, replication hoặc routing mà không tạo false negative.

Không được kéo dài timeout request vô hạn chỉ vì cluster cần thời gian để hoàn tất failover.

### 7.4. Dọn dẹp và cô lập dữ liệu

Mỗi test nên tạo business key riêng và làm sạch dữ liệu trong khối finally hoặc qua lifecycle của fixture. Khôi phục node đã dừng, reset chính sách chặn mạng và xác nhận cluster sẵn sàng trước ca tiếp theo. Nếu không hồi phục được, **đánh dấu fixture lỗi và dựng mới**; đừng để một ca hỏng kéo theo hàng chục kết quả âm tính giả.

Phân nhóm chạy CI theo chi phí:

1. **Nhanh:** unit test cho quy tắc retry/idempotency và integration test một node cho query, serialization, CRUD.
2. **Tích hợp theo tính năng:** MongoDB replica set một node cho transaction; Redis một node cho MULTI/EXEC; Neo4j một server cho ACID; Cassandra topology tối thiểu cho driver.
3. **Topology/fault suite:** nhiều node, fault injection, mất quorum, election và client routing; chạy ở job riêng có Docker/resource phù hợp.

## 8. Các lỗi thiết kế kiểm thử thường gặp

| Sai lầm | Vì sao gây hiểu lầm | Cách chỉnh |
|---|---|---|
| Chạy MongoDB standalone rồi kết luận transaction nhiều tài liệu ổn | Không dùng đúng topology hỗ trợ tính năng | Chạy replica set kể cả ở bài integration test một node |
| Chạy replica set một node và báo "đã kiểm thử failover" | Không có node khác để bầu primary mới | Dùng topology có quorum và thành viên có thể lên primary |
| Chỉ assert request không lỗi | Không phát hiện mất dữ liệu, duplicate hoặc partial write | Assert dữ liệu qua ID ổn định, version/unique key và ràng buộc nghiệp vụ |
| Redis Cluster gồm nhiều primary nhưng không có replica | Không có node thay thế khi shard primary ngừng | Thêm replica cho shard cần thử failover |
| Mặc định MULTI/EXEC có rollback giống database quan hệ | Redis không rollback các lệnh đã thực thi nếu một lệnh gây runtime error | Thử lỗi giữa các lệnh và thiết kế nghiệp vụ bù/idempotency |
| Dùng một Cassandra node để suy ra hành vi QUORUM/RF=3 | Không có replica thực tế cho fault scenario | Tạo keyspace RF và đủ node, kiểm tra replica placement |
| Xem logged batch Cassandra như transaction nhiều partition có isolation | Đặc tính batch và transaction khác nhau | Kiểm tra LWT hoặc thiết kế ràng buộc nhất quán phù hợp |
| Cấu hình Neo4j bolt:// trỏ thẳng writer cũ khi thử failover | Driver có thể không khám phá writer mới theo mục tiêu test | Dùng routing URI và kiểm tra bookmark/transaction retry |
| Thread.sleep vài giây rồi assert | Thời gian CI và election thay đổi theo tải | Poll theo trạng thái tới deadline, ghi trạng thái khi fail |
| Retry mọi lỗi và mọi thao tác | Dễ lặp lại hiệu ứng ngoài database hoặc ghi trùng | Phân loại lỗi, dùng idempotency key, retry có giới hạn |

## 9. Bài thực hành tự đánh giá

**Bài A — MongoDB transaction path:** chuyển một integration test Java từ MongoDB standalone sang MongoDBContainer replica set một node. Viết hai assertion: abort không để lại order/outbox; commit để lại đúng một bản ghi mỗi collection. Ghi rõ vì sao kết quả này chưa nói gì về failover.

**Bài B — Cassandra quorum:** dựng ba node, RF=3; chứng minh kết quả đọc/ghi QUORUM khi đủ ba node, khi mất một node và khi mất hai node. Báo cáo token/replica của partition đã dùng, exception khi không đủ quorum và thời hạn request.

**Bài C — Khôi phục sau thay đổi writer:** chọn MongoDB replica set nhiều node, Redis Sentinel hoặc Neo4j cluster. Dùng cùng một Java client được cấu hình khám phá topology để ghi, gây sự cố trên writer và ghi/đọc lại. Báo cáo thời gian gián đoạn quan sát được, kết quả dữ liệu và số lần retry. Nêu rõ hành vi nào là bảo đảm theo thiết kế, hành vi nào chỉ được quan sát trong lần chạy này.

Mẫu biên bản tối thiểu cho mỗi kịch bản:

~~~text
test_id:
service_and_driver_versions:
topology: nodes, roles, DC, RF/slots/replica-set, connection URI mode
preconditions: healthy nodes, quorum, unique business key
operation_and_consistency: transaction / CL / read-write concern
fault: target, trigger point, duration
deadlines: request timeout, topology recovery timeout
observed: driver errors, retries, topology transitions, elapsed times
data_assertions: row count, value, uniqueness, read-after-write
result: PASS / FAIL / FIXTURE_ERROR
evidence: test log, database status, trace/metrics, CI run
~~~

## 10. Tiêu chí hoàn thành

Một bộ kiểm thử topology có giá trị khi người đọc có thể trả lời được: **mục tiêu nghiệp vụ là gì, topology nào được dựng, sự cố nào đã xảy ra, bất biến nào được kiểm tra và bằng chứng nào chứng minh kết quả**. Mỗi bài kiểm thử phải thất bại có ý nghĩa khi điều kiện cần bị phá vỡ, đồng thời không đánh đồng lỗi fixture với lỗi tính đúng đắn của ứng dụng.

Với module truy cập NoSQL bằng Java, quy tắc thực hành là: dùng topology đơn giản nhất có thể kiểm tra **đúng tính năng đang cần**, sau đó bổ sung fixture nhiều node riêng cho các cam kết về quorum, replication, election, routing và failover. Khi thiết kế như vậy, bộ test giúp phát hiện lỗi giao dịch, lỗi retry và lỗi định tuyến trước khi chúng bộc lộ trong vận hành.
