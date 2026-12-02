# Tính nhất quán theo khóa, phiên hoặc phạm vi giao dịch

## 1. Câu hỏi thật sự đằng sau “đọc ngay sau khi ghi”

Giả sử ứng dụng Java gửi lệnh đổi trạng thái đơn hàng `O-42` từ `PENDING` thành `PAID`. Database trả về thành công. Ngay sau đó, giao diện tải lại đơn và vẫn thấy `PENDING`.

Có nhiều nguyên nhân có thể xảy ra:

- Lệnh ghi đã được xác nhận bởi **một node**, nhưng lệnh đọc được phục vụ bởi **replica chưa theo kịp**.
- Ứng dụng đọc từ Redis cache hoặc Cassandra/Neo4j read model cập nhật **bất đồng bộ**.
- Client mở request mới và không mang theo **thông tin về phiên bản vừa ghi**.
- Lệnh ghi cập nhật một document/key, trong khi màn hình ghép dữ liệu từ **nhiều đối tượng hoặc nhiều hệ thống**.
- Kết nối bị timeout: client **không biết chắc** lệnh đã được áp dụng hay chưa.

Vì vậy, câu nói “hệ thống có tính nhất quán” chưa đủ để thiết kế. Phải hỏi cụ thể: **giá trị nào, trên khóa nào, cho ai đọc, vào thời điểm nào và dưới ranh giới giao dịch nào?**

Trong chương **Nhất quán phân tán** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, bài này tập trung vào ba phạm vi:

1. **Theo khóa hoặc bản ghi:** một thay đổi đối với một key/document/aggregate được quan sát như thế nào?
2. **Theo phiên:** một người gọi có được bảo đảm thấy tiến độ đọc/ghi của chính mình qua nhiều thao tác không?
3. **Theo phạm vi giao dịch:** khi nhiều dữ liệu phải đổi cùng nhau, những trạng thái nào có thể được quan sát trước và sau commit?

Chúng ta sẽ so sánh cách ứng dụng Java làm việc với **MongoDB (document), Redis (key–value), Cassandra (wide-column) và Neo4j (graph)**, xét tới driver, thao tác đọc/ghi, transaction, chỉ mục, đồng bộ và xử lý lỗi. Các bảo đảm cụ thể luôn phụ thuộc **phiên bản sản phẩm, topology và cấu hình thực tế**.

## 2. Phân biệt phạm vi nhất quán với mức độ nhất quán

**Phạm vi** trả lời “bảo đảm áp dụng cho tập dữ liệu/thao tác nào?”. **Mức độ** trả lời “các bên có thể quan sát thứ tự và thời điểm cập nhật ra sao?”. Hai trục này không được đồng nhất.

| Phạm vi | Đơn vị liên quan | Ví dụ câu hỏi | Điều không tự được bảo đảm |
|---|---|---|---|
| **Key / document / row** | Một khóa hoặc một bản ghi theo định nghĩa database | Đổi version của `O-42` có nguyên tử không? | Hai khóa thay đổi đồng thời, đọc từ replica khác luôn mới |
| **Partition / aggregate** | Tập dữ liệu có cùng phạm vi khóa phân vùng hoặc bất biến nghiệp vụ | Các thay đổi của một khách hàng có cùng ranh giới không? | Mọi partition của Cassandra hay mọi aggregate tự thành một transaction |
| **Session** | Chuỗi thao tác có quan hệ nhân quả của một client | Sau khi tôi ghi version 8, tôi có thể đọc lại version 7 không? | Người dùng khác hoặc request thiếu context tự thấy version 8 |
| **Transaction** | Nhóm thao tác đã được database chấp nhận trong một transaction | Chuyển tiền: trừ A và cộng B có xuất hiện cùng nhau không? | Ghi qua hai database độc lập cùng commit nguyên tử |
| **Nhiều dịch vụ / read models** | MongoDB nguồn, Redis cache, Cassandra timeline, Neo4j graph | Sau khi đơn PAID, tất cả màn hình đã cập nhật chưa? | Giao dịch ACID xuyên nhiều hệ thống chỉ vì cùng đi qua một Java service |

Trong thực tế, **ranh giới nghiệp vụ và ranh giới lưu trữ có thể khác nhau**. Một aggregate `Order` có thể nằm trong một MongoDB document, hoặc trải qua nhiều document. Một Redis key có thể chứa JSON toàn đơn, nhưng việc đồng bộ key đó với bảng đơn ở hệ khác vẫn là bài toán riêng.

### 2.1. Một phép ghi, ba kiểu quan sát

~~~mermaid
sequenceDiagram
    participant C as Java Client
    participant P as Primary / nguồn
    participant R as Replica
    participant V as Read Model
    C->>P: Ghi O-42, version=8
    P-->>C: Write acknowledged
    Note over P,R: Replica có thể chưa nhận version 8
    Note over P,V: Projection có thể đang xử lý event
    C->>R: Đọc O-42
    R-->>C: version=7 (nếu mức đọc cho phép)
    C->>V: Đọc O-42
    V-->>C: version=7 (projection lag)
    C->>P: Đọc nguồn theo bảo đảm phù hợp
    P-->>C: version=8
~~~

Sơ đồ minh họa **một triển khai cho phép replica/read model trễ**. Nó không khẳng định mọi chế độ đọc hay mọi hệ thống đều trả phiên bản cũ. Cần xem read preference, read concern, consistency level hoặc bookmark được cấu hình.

## 3. Các mô hình nhất quán thường gặp

### 3.1. Linearizability: quan sát như một thời điểm tức thời

Đối với đối tượng dữ liệu thuộc phạm vi được bảo đảm, một lịch sử **linearizable** có thể được xem như các thao tác xảy ra nguyên tử theo một thứ tự duy nhất, **tôn trọng thứ tự thời gian thực**: nếu A hoàn tất trước khi B bắt đầu, B không thể được sắp trước A trong lịch sử đó.

Điều này mạnh hơn việc “mỗi lệnh cập nhật một giá trị là atomic”. Một lệnh `INCR` có thể atomic trên server, nhưng nếu đọc một replica bất đồng bộ hoặc sau failover mất ghi đã xác nhận thì không thể tự suy ra linearizability end-to-end cho API.

Linearizability thường được bàn theo **một đối tượng/key**; linearizable cho từng key riêng rẽ không tự giải quyết một bất biến cần **nhiều key đổi cùng nhau**.

### 3.2. Sequential consistency: cùng một thứ tự, không nhất thiết theo thời gian thực

Các thao tác quan sát được theo một thứ tự chung phù hợp với **thứ tự chương trình của từng client**, nhưng không nhất thiết tôn trọng toàn bộ thứ tự thời gian thực giữa các client. Đừng nhầm mô hình này với giao dịch serializable: một thứ mô tả hành vi của các thao tác, thứ kia là tính tương đương với lịch thực thi tuần tự của các **transaction**.

### 3.3. Causal consistency: giữ quan hệ nhân quả

Nếu hành động B xảy ra **do đã quan sát** hành động A, hệ thống cần duy trì thứ tự phụ thuộc đó. Các hành động **không có quan hệ nhân quả** có thể được nhìn thấy theo các thứ tự khác nhau. Ví dụ, người dùng đăng bình luận trả lời một bài viết: không nên thấy bình luận phụ thuộc vào bài viết trước khi thấy bài viết tương ứng theo chính sách causal.

Thông tin nhân quả có thể được chuyển bằng **session token, timestamp logic, bookmark, operation time hoặc version**, tùy công nghệ. Một số driver hỗ trợ trực tiếp; một số cần ứng dụng tự quản lý.

### 3.4. Eventual consistency: sẽ hội tụ nếu không còn cập nhật

Khi không có ghi mới và các điều kiện vận hành cần thiết được khôi phục, replica/projection cuối cùng có thể hội tụ về dữ liệu nhất quán. **Eventual** không mặc định là “trễ tối đa 100 ms” hoặc “đọc lại ngay sẽ thấy”. Muốn có giới hạn thời gian cụ thể cần **SLO về độ trễ đồng bộ**, cơ chế đo và hành vi khi SLO không đạt.

### 3.5. Session guarantees: tập bảo đảm cho một chuỗi thao tác

Các bảo đảm thường được mô tả gồm:

| Bảo đảm | Ý nghĩa với một phiên thao tác | Ví dụ |
|---|---|---|
| **Read-your-writes (RYW)** | Sau khi ghi thành công, những lần đọc tiếp theo trong phạm vi bảo đảm không bỏ qua ghi của chính phiên | Vừa đổi `status=PAID`, tải lại không thấy `PENDING` |
| **Monotonic reads** | Phiên không quan sát trạng thái cũ hơn sau khi đã nhìn thấy trạng thái mới hơn | Đã thấy version 8, lần đọc tiếp không quay về 7 |
| **Monotonic writes** | Các ghi của cùng phiên được áp dụng theo thứ tự nhân quả/chương trình cần thiết | Đổi `PENDING→PAID`, rồi `PAID→SHIPPED` không bị đảo ngược |
| **Writes-follow-reads** | Ghi sau một lần đọc được sắp đặt sau dữ liệu mà phiên đã quan sát | Ra quyết định dựa trên version 8 không bị thực thi như chưa từng thấy version 8 |

Các bảo đảm này **không tự phát sinh chỉ vì hai HTTP request có cùng cookie đăng nhập**. Cần có tuyến đọc, token/bookmark, policy đồng bộ và sự hỗ trợ từ storage/driver tương ứng.

## 4. Theo khóa: tính nguyên tử, thứ tự và phiên bản

### 4.1. Một key là ranh giới phổ biến nhưng không phải ranh giới duy nhất

Với một bộ đếm lưu bằng Redis String, lệnh `INCR` trên một key là thao tác atomic theo ngữ nghĩa server. Với MongoDB, cập nhật một document dùng `$inc`, `$set` hoặc filter có điều kiện là atomic trong phạm vi document. Với Cassandra, có các thao tác theo hàng/partition và LWT cho điều kiện cụ thể. Với Neo4j, ranh giới thường là **transaction trên node/relationship**, không nên tự ép khái niệm “một key” vào mọi graph update.

Giới hạn quan trọng: **atomic write** không tương đương với **read-your-writes qua mọi replica**, càng không đồng nghĩa “mọi người dùng nhìn thấy cùng một phiên bản tức thời”.

### 4.2. Trường hợp lost update: vì sao version quan trọng?

Hai client cùng đọc trạng thái đơn ở version 7 rồi cùng sửa:

~~~text
T0: Order O-42 = {status: PENDING, version: 7}
T1: Client A đọc version 7
T2: Client B đọc version 7
T3: Client A cập nhật PAID và tăng version lên 8
T4: Client B cố ghi CANCELLED dựa trên version 7
~~~

Nếu B ghi vô điều kiện, nó có thể ghi đè quyết định của A. Dùng **compare-and-set (CAS)** hoặc một **conditional update**:

~~~text
update where id = O-42 AND version = 7
set status = CANCELLED, version = 8
~~~

Lệnh B bị từ chối khi A đã đổi version. Đây là kiểm soát **cạnh tranh ghi trên đối tượng**, không tự đảm bảo khi đọc từ replica khác sẽ nhìn thấy version 8.

### 4.3. Version của một đối tượng không phải đồng hồ toàn hệ thống

Một `orderVersion = 8` chỉ có thứ tự với các version của **cùng đơn**, nếu mọi đường ghi đều tăng phiên bản đúng. Không thể so trực tiếp `order O-42 version 8` với `order O-43 version 12` để biết cái nào xảy ra sau trong thời gian thực.

Tương tự, timestamp do máy ứng dụng tự gán có thể lệch đồng hồ. Muốn tạo ranh giới nhân quả hoặc thứ tự tổng quát, cần cơ chế được định nghĩa rõ: log offset, database operation time, transaction ID, bookmark hoặc quy trình đồng bộ tương ứng.

## 5. Theo phiên: giữ tiến độ người dùng khi di chuyển giữa các node

Một “phiên” trong bài này là **chuỗi thao tác có liên hệ cần giữ tiến độ quan sát**, không nhất thiết là HTTP session hoặc TCP connection. Session của MongoDB, session của Neo4j và token tự định nghĩa của một HTTP API **không tự tương đương**.

### 5.1. Tại sao cùng người dùng vẫn đọc phiên bản cũ?

~~~mermaid
flowchart LR
    A["POST /orders/O-42/pay"] --> W["Order Service: commit v8"]
    W --> C["Response: status=PAID, version=8"]
    C --> D["GET /orders/O-42 trên request mới"]
    D --> P["Read router"]
    P --> R[("Read replica v7")]
    R --> U["Giao diện hiện PENDING"]
~~~

Nếu GET không truyền thông tin về version vừa được ghi, router có thể chọn nguồn đọc không đáp ứng bảo đảm RYW. Một thiết kế có thể:

1. **Trả trạng thái vừa ghi** trong response của POST và dùng nó để cập nhật giao diện ngay.
2. Đọc **nguồn có thẩm quyền** với read policy phù hợp khi người dùng cần trạng thái mới nhất.
3. Truyền `minVersion=8` sang API đọc, chỉ trả từ read model nếu phiên bản tương ứng **đã được áp dụng**; nếu chưa, đợi có timeout hoặc fallback.
4. Khi storage hỗ trợ **causal session/bookmark**, duy trì và chuyển context theo cơ chế chính thức của driver.

Các lựa chọn không tương đương hoàn toàn. Trả giá trị từ POST có thể tạo trải nghiệm tức thời nhưng **không phải chứng minh** mọi GET sau đó đã thấy v8. Fallback về nguồn có thể đúng hơn nhưng tăng tải/độ trễ.

### 5.2. `minVersion` cần được áp dụng đúng phạm vi

Một API có thể quy định:

~~~http
POST /orders/O-42/pay

200 OK
{
  "orderId": "O-42",
  "status": "PAID",
  "version": 8
}

GET /orders/O-42?minVersion=8
~~~

Ví dụ HTTP là **hợp đồng ứng dụng tự thiết kế**, không phải tính năng mặc định của MongoDB hay Redis.

Nếu projection trả `version=7`, API có thể đợi tối đa 150 ms, rồi đọc nguồn theo policy, hoặc trả trạng thái “đang đồng bộ” theo hợp đồng công bố. **Không tạo vòng polling không giới hạn** chỉ để đạt minVersion; client có thể mất kết nối, nguồn có thể đang lỗi hoặc sự kiện cập nhật đã thất lạc.

Khi sử dụng version/token từ client, server phải kiểm tra **quyền truy cập đúng đối tượng** và không coi token là bằng chứng người dùng được phép xem/ghi dữ liệu. Token cũng cần giới hạn định dạng, kích thước và tính hợp lệ để ngăn yêu cầu bất khả thi như `minVersion=999999999999` gây giữ tài nguyên vô hạn.

### 5.3. Monotonic reads cần theo dõi phiên bản đã thấy

Trường hợp:

~~~text
GET #1 -> replica A, orderVersion=11
GET #2 -> replica B, orderVersion=9
~~~

Nếu ứng dụng hứa **monotonic reads**, GET #2 không được âm thầm trả bản thấp hơn 11. Các cách làm gồm:

- Theo dõi **watermark/last-seen version** của mỗi đối tượng quan trọng và áp dụng `minVersion`.
- Chọn đường đọc có ràng buộc phiên/bookmark được driver hỗ trợ.
- Ghim một tuyến đọc phù hợp, nhưng chỉ **sticky routing** không phải luôn là bảo đảm nếu node mất, failover hoặc cache chưa theo kịp.

Mỗi lựa chọn có chi phí lưu trạng thái, độ trễ và điều kiện lỗi. Với danh sách gồm nhiều object, cần hợp đồng riêng: một `lastSeenVersion` đơn lẻ thường không đủ để đảm bảo thứ tự của tất cả object khác nhau.

## 6. Theo giao dịch: nhiều thay đổi được quan sát thế nào?

Một transaction có thể gom các thao tác có liên hệ để commit hoặc rollback theo cơ chế lưu trữ. Tuy nhiên **atomicity và isolation là hai chiều khác nhau**:

- **Atomicity:** trong phạm vi được bảo đảm, mọi thay đổi của transaction được commit cùng nhau hoặc không commit.
- **Isolation:** các transaction đồng thời có thể nhìn thấy tác động của nhau và tạo những trạng thái trung gian nào.
- **Durability:** dữ liệu sau commit có chịu được một số kiểu lỗi hay không, phụ thuộc policy và hệ thống.

### 6.1. Ví dụ chuyển tiền

~~~text
Account A: balance = 100
Account B: balance = 50

Transaction T:
  A.balance -= 30
  B.balance += 30

Sau commit mong muốn:
  A = 70, B = 80
~~~

Nếu hai cập nhật diễn ra trên **hai key độc lập không có transaction**, client khác có thể đọc trạng thái `A=70, B=50`, hoặc một lệnh thất bại làm tổng tiền sai. Với transaction nhiều đối tượng có isolation phù hợp, thay đổi của T sẽ không hiện như hai trạng thái commit độc lập trong phạm vi bảo đảm.

Nhưng ngay cả khi transaction hỗ trợ **snapshot isolation**, một số bất biến giữa các dữ liệu có thể gặp **write skew** dưới các transaction đồng thời nếu không được bảo vệ bằng lock, cập nhật có điều kiện hoặc mức isolation thích hợp. Không đồng nhất “có transaction” với “serializable trong mọi trường hợp”.

### 6.2. Giao dịch ở một database không bao gồm bản sao ngoài database

~~~mermaid
flowchart LR
    A["Java command handler"] --> B["Transaction của MongoDB"]
    B --> O[("orders")]
    B --> X[("outbox")]
    X --> E["Relay + message broker"]
    E --> R[("Redis read model")]
    E --> C[("Cassandra timeline")]
    E --> N[("Neo4j graph")]
~~~

Giả sử trạng thái đơn và bản ghi outbox được commit cùng **một MongoDB transaction hợp lệ**. Điều đó giúp ghi cùng nhau trong MongoDB, nhưng **không** làm Redis/Cassandra/Neo4j cập nhật nguyên tử với MongoDB. Projection thường có trạng thái trễ; consumer cần idempotency, retry, checkpoint và cơ chế đối soát.

Nếu nghiệp vụ buộc ba dịch vụ độc lập cùng đưa ra quyết định như một đơn vị, cần thiết kế cơ chế phối hợp/saga/compensation hoặc điều chỉnh ranh giới nguồn có thẩm quyền, không chỉ thêm `@Transactional` vào một phương thức Java.

## 7. MongoDB: document atomicity, causal session và transaction

MongoDB cho phép cập nhật nguyên tử **một document**. Các bảo đảm đọc/ghi còn phụ thuộc **write concern, read concern, read preference, session và transaction**. Việc driver có thể đọc từ secondary không có nghĩa secondary đã theo kịp mọi thao tác.

### 7.1. Một document: CAS theo version

~~~javascript
db.orders.updateOne(
  { _id: "O-42", version: 7 },
  {
    $set: { status: "PAID" },
    $inc: { version: 1 }
  }
)
~~~

Kết quả `matchedCount=1` cho biết điều kiện đã khớp và thao tác cập nhật được áp dụng theo chính sách ghi có hiệu lực; `matchedCount=0` có thể do không tồn tại hoặc version đã đổi. Mọi đường ghi có thẩm quyền phải tuân theo quy tắc version, nếu không CAS bị phá vỡ bởi lệnh ghi thay thế không điều kiện.

Tính nguyên tử trong một document không giải quyết **đọc từ secondary trễ**, cũng không mở rộng tự động đến nhiều document.

### 7.2. Causal session và majority concern

MongoDB Java Sync Driver có **client session**. Để sử dụng các bảo đảm causal consistency được tài liệu MongoDB mô tả (bao gồm read-your-writes, monotonic reads, monotonic writes và writes-follow-reads), cần cấu hình và sử dụng đúng điều kiện, trong đó thường bao gồm **majority write concern** và **majority read concern** cho các thao tác được phối hợp trong session, đồng thời thực hiện chúng theo thứ tự phù hợp.

~~~java
import com.mongodb.ClientSessionOptions;
import com.mongodb.ReadConcern;
import com.mongodb.WriteConcern;
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

final class CausalOrderWorkflow {
    private final MongoClient client;
    private final MongoCollection<Document> orders;

    CausalOrderWorkflow(MongoClient client) {
        this.client = client;
        MongoDatabase database = client.getDatabase("app");
        this.orders = database.getCollection("orders")
            .withWriteConcern(WriteConcern.MAJORITY)
            .withReadConcern(ReadConcern.MAJORITY);
    }

    Document payAndRead(String id, long expectedVersion) {
        ClientSessionOptions options = ClientSessionOptions.builder()
            .causallyConsistent(true)
            .build();

        try (ClientSession session = client.startSession(options)) {
            UpdateResult result = orders.updateOne(
                session,
                and(eq("_id", id), eq("version", expectedVersion)),
                combine(set("status", "PAID"), inc("version", 1L))
            );
            if (result.getMatchedCount() != 1L) {
                throw new IllegalStateException(
                    "Order absent or version conflict"
                );
            }
            return orders.find(session, eq("_id", id)).first();
        }
    }
}
~~~

Ví dụ giả định MongoDB được triển khai với topology hỗ trợ các cơ chế tương ứng, credential và timeout đã được cấu hình, đơn tồn tại và chuyển trạng thái hợp lệ theo domain. **Bản thân client session không phải transaction nhiều document**; đoạn trên là thao tác update một document rồi đọc lại qua cùng session.

Không dùng cùng một `ClientSession` đồng thời trên nhiều thread; phiên thao tác cần được phối hợp tuần tự và quản lý vòng đời đúng. `MongoClient` là đối tượng dùng chung phù hợp cho ứng dụng, còn session nên gắn với workflow được quản lý.

**Phân biệt:** `ReadConcern.MAJORITY` không tự đồng nghĩa với `ReadConcern.LINEARIZABLE`. MongoDB có chế độ linearizable read concern với những điều kiện và giới hạn riêng cho thao tác đọc phù hợp trên primary; không coi majority read hoặc causal session là linearizable cho mọi truy vấn, mọi node và mọi transaction.

### 7.3. Khi phải đổi nhiều document

Nếu thay đổi `orders` và `outbox` cần commit cùng nhau, dùng transaction MongoDB ở topology hỗ trợ. Kiểm tra:

- Mỗi thao tác tham gia **cùng session và transaction**.
- Định nghĩa `readConcern`, `writeConcern`/commit concern theo mức cần thiết và giới hạn cụ thể.
- Xử lý lỗi commit không rõ kết quả (*unknown transaction commit result*) và retry phù hợp với nhãn lỗi/driver.
- Không gây tác dụng phụ ngoài MongoDB bên trong đoạn logic có thể bị thực hiện lại.
- Hiểu isolation được cung cấp (chẳng hạn snapshot) và các bất biến cần xử lý xung đột riêng.

Không được suy từ “hai `updateOne` nằm trong một hàm Java” rằng chúng được commit nguyên tử với nhau.

## 8. Redis: lệnh nguyên tử trên primary không đồng nghĩa replica cập nhật ngay

Redis có nhiều primitive atomic trên server như `INCR`, `SET NX`, `SADD`. Đường đọc/ghi từ một primary có thể thấy tác động của lệnh đã được áp dụng theo thứ tự thực thi của primary. Nhưng Redis thường sử dụng **replication bất đồng bộ**, và kết quả khi đọc replica hoặc sau failover cần được xem xét riêng.

### 8.1. Ghi rồi đọc ở cùng đường primary

~~~java
import io.lettuce.core.api.sync.RedisCommands;

final class RedisCounterReader {
    private final RedisCommands<String, String> redis;

    RedisCounterReader(RedisCommands<String, String> redis) {
        this.redis = redis;
    }

    long incrementThenRead(String counterKey) {
        long afterIncrement = redis.incr(counterKey);
        String observed = redis.get(counterKey);
        if (observed == null) {
            throw new IllegalStateException("Counter disappeared");
        }
        long current = Long.parseLong(observed);
        if (current < afterIncrement) {
            throw new IllegalStateException(
                "Observed value regressed on this read path"
            );
        }
        return current;
    }
}
~~~

Ví dụ giả định các lệnh được gửi tuần tự tới **cùng primary**, key đang lưu số nguyên hợp lệ và **không có ghi giảm/xóa hợp lệ từ tác nhân khác**. Nếu có writer khác tăng sau lệnh đầu, `GET` có thể trả **lớn hơn** `afterIncrement`; hai lệnh không phải một snapshot transaction. Mã kiểm tra regression chỉ là minh họa theo tiền đề của ví dụ, không phải phép phát hiện mọi lỗi nhất quán của Redis.

Khi dùng `RedisAsyncCommands`, thứ tự và completion của pipeline cần được chờ/ghép đúng; không gọi `GET` với kỳ vọng phụ thuộc vào `INCR` nếu workflow chưa quản lý thứ tự mà client/driver bảo đảm.

### 8.2. Replica, failover và độ bền

Nếu `SET key v8` đã được primary xác nhận, một replica chưa áp dụng thay đổi có thể trả `v7` khi ứng dụng chủ động đọc replica. Khi primary hỏng, trạng thái được failover phụ thuộc replication/persistence và chính sách vận hành; **ack từ primary không mặc định bảo đảm sẽ không mất dữ liệu trong mọi lỗi**.

Các lệnh/cơ chế chờ xác nhận replica hay persistence (nếu phiên bản và topology hỗ trợ) có thể giảm một số rủi ro, nhưng cần kiểm chứng **chính xác chúng bảo đảm điều gì**. Không dùng chúng như một thay thế cho transaction phân tán hoặc cam kết tuyệt đối không mất dữ liệu.

### 8.3. Giao dịch/script Redis khác session bảo đảm của API

`MULTI`/`EXEC`, `WATCH` và script cho phép tổ chức nhóm thao tác theo ngữ nghĩa Redis. Trong Redis Cluster, các key liên quan phải đáp ứng hạn chế hash-slot/cross-slot của cơ chế sử dụng. Chúng vẫn **không gộp** MongoDB source và Redis cache thành một transaction.

Với cache đọc từ Redis, cách đạt trải nghiệm read-your-writes có thể là **trả response từ nguồn**, **invalidation đúng lúc**, hoặc **đợi/fallback theo version**. Chỉ tăng TTL hay đưa mọi cache read về primary không tự làm projection theo kịp nguồn.

## 9. Cassandra: consistency level và ranh giới partition

Cassandra cung cấp **tunable consistency** qua consistency level (CL) cho từng thao tác, với replication theo topology. Một nguyên tắc thường được nhắc tới trong **một tập replica nhất định** là nếu số replica cần xác nhận ghi `W` và số replica cần phản hồi đọc `R` có giao nhau (`R + W > RF`), đường đọc có thể có cơ sở nhận được thông tin về ghi đã xác nhận, **khi các điều kiện của mô hình và triển khai được đáp ứng**.

Điều này **không đủ để khẳng định mọi đọc đều linearizable**, đặc biệt với concurrent writes, last-write-wins timestamp, lỗi, repair, phiên bản dữ liệu hoặc phạm vi nhiều datacenter. Với multi-datacenter, cần xác định `LOCAL_QUORUM` ứng với datacenter nào và replication factor trong DC đó.

### 9.1. Ví dụ `LOCAL_QUORUM`

Giả sử keyspace trong một datacenter có replication factor 3. Các thao tác sử dụng `LOCAL_QUORUM` khi phù hợp có thể yêu cầu phản hồi từ **đa số replica trong DC đó**. Mục tiêu là tăng bảo đảm và khả năng chịu lỗi trong phạm vi local DC, đổi lại độ trễ và yêu cầu replica sẵn sàng.

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

final class CassandraPreferenceReader {
    private final CqlSession session;

    CassandraPreferenceReader(CqlSession session) {
        this.session = session;
    }

    void updateAndRead(String userId, String city) {
        SimpleStatement update = SimpleStatement.builder(
                "UPDATE user_preferences SET city=? WHERE user_id=?"
            )
            .addPositionalValues(city, userId)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .build();
        session.execute(update);

        SimpleStatement read = SimpleStatement.builder(
                "SELECT city FROM user_preferences WHERE user_id=?"
            )
            .addPositionalValue(userId)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .build();
        Row row = session.execute(read).one();
        if (row == null) {
            throw new IllegalStateException("Preference missing");
        }
        String observedCity = row.getString("city");
        // So sánh theo hợp đồng nghiệp vụ, không suy ra linearizability.
    }
}
~~~

Đây là ví dụ dùng **SimpleStatement và Cassandra Java Driver 4.x**. Giả định bảng `user_preferences` có `user_id text PRIMARY KEY` và `city text`, session có cấu hình keyspace và local DC đúng, và request hoàn tất thành công. Phải chọn CL theo **SLO, replication, lỗi chấp nhận được và mô hình cập nhật**, không mặc định `LOCAL_QUORUM` cho mọi lệnh.

Chỉ dùng cùng một `CqlSession` của driver không tự tạo một **causal session guarantee** tương đương với MongoDB session. Cần thiết kế CL/operation ordering/conditional writes và ứng dụng mang context phù hợp nếu có yêu cầu phiên xuyên nhiều request.

### 9.2. LWT để kiểm tra điều kiện thay vì chỉ tăng CL

Với `Order.version`, nếu nhiều writer phải cạnh tranh **đúng một lần theo expectedVersion**, tăng CL bình thường không tự tạo CAS. Có thể dùng lightweight transaction (LWT) qua `IF`:

~~~sql
UPDATE orders
SET status = 'PAID', version = 8
WHERE order_id = 'O-42'
IF version = 7;
~~~

Java:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

static boolean changeOrderConditionally(
    CqlSession session, String orderId, long expectedVersion
) {
    SimpleStatement conditional = SimpleStatement.builder(
            "UPDATE orders SET status=?, version=? " +
            "WHERE order_id=? IF version=?"
        )
        .addPositionalValues(
            "PAID", expectedVersion + 1, orderId, expectedVersion
        )
        .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
        .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL)
        .build();

    Row row = session.execute(conditional).one();
    if (row == null) {
        throw new IllegalStateException("Missing LWT result");
    }
    return row.getBoolean("[applied]");
}
~~~

Đoạn mã là **phương thức mẫu để đặt trong lớp** và giả định keyspace/table được cấu hình đúng. `LOCAL_SERIAL` xác định phạm vi phối hợp serial theo DC, phải tương thích với topology/chính sách; không lựa chọn một cách máy móc. LWT có thêm chi phí round trip và contention; chỉ dùng khi điều kiện nghiệp vụ thực sự yêu cầu.

**Không coi LWT là transaction ACID tổng quát trên nhiều partition** hay thay thế cho phối hợp nhiều dịch vụ. Với timeout của LWT, kết quả cũng có thể **chưa biết chắc** từ phía caller; cần cách tra cứu/đối soát an toàn, không retry bừa bãi tác dụng phụ.

### 9.3. Các phiên bản trong Cassandra

Cassandra sử dụng cơ chế hòa giải cập nhật và timestamp theo ngữ nghĩa cột; không phải mọi ghi tăng `version` bằng phép so sánh phía Java đều tránh được lost update. Với cập nhật thông thường nhiều writer, clock và timestamp có thể ảnh hưởng kết quả. Vì vậy một trường version **không tự trở thành CAS** nếu không đi cùng thao tác có điều kiện hoặc giao thức điều phối phù hợp.

## 10. Neo4j: transaction và causal consistency qua bookmark

Neo4j tổ chức đọc/ghi trong transaction của graph database, với các bảo đảm ACID theo phạm vi transaction và cấu hình hệ thống. Đối với cluster/routing, **bookmarks** hỗ trợ nối tiếp tiến độ nhân quả giữa các transaction: một lần đọc được yêu cầu ở vị trí đã đáp ứng bookmark tương ứng thay vì bị phục vụ bởi node chưa theo kịp.

### 10.1. Ghi và đọc nối tiếp trong một driver session

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.Values;

final class Neo4jOrderStatusWorkflow {
    private final Driver driver;

    Neo4jOrderStatusWorkflow(Driver driver) {
        this.driver = driver;
    }

    String changeThenRead(String orderId) {
        try (Session session = driver.session()) {
            session.executeWrite(tx -> {
                tx.run(
                    "MATCH (o:Order {id: $id}) " +
                    "SET o.status = $status " +
                    "RETURN o.status AS status",
                    Values.parameters("id", orderId, "status", "PAID")
                ).single();
                return null;
            });

            return session.executeRead(tx -> tx.run(
                "MATCH (o:Order {id: $id}) " +
                "RETURN o.status AS status",
                Values.parameters("id", orderId)
            ).single().get("status").asString());
        }
    }
}
~~~

Ví dụ dùng API `executeWrite`/`executeRead` của các phiên bản driver phù hợp. `MATCH` không tìm thấy node khiến `single()` báo lỗi; ứng dụng thật nên phân biệt không tồn tại và lỗi hệ thống. Session không nên dùng **đồng thời từ nhiều thread**. Tài khoản, routing URI, TLS, retry/timeout và connection pool cần được cấu hình riêng.

Managed transaction callback có thể được driver retry khi gặp lỗi transient phù hợp. Không đặt thao tác **gửi email, tính tiền, publish message trực tiếp** trong callback nếu không có kiểm soát idempotency và ranh giới giao dịch tương ứng.

### 10.2. Bookmarks xuyên request, session và dịch vụ

Nếu người dùng cập nhật đơn trong HTTP request A, rồi request B mở **Neo4j session khác**, muốn duy trì causal order cần **chuyển bookmark hoặc dùng bookmark manager được driver hỗ trợ** theo đúng cách. Dùng cùng tài khoản đăng nhập web không tự mang tiến độ transaction sang session mới.

Bookmarks là thông tin phối hợp tiến độ, **không phải credential hoặc bằng chứng được phân quyền**. Ứng dụng vẫn phải kiểm tra quyền trước khi đọc graph. Bookmarks cũng không khiến Redis/MongoDB projection cùng đạt tiến độ của Neo4j.

### 10.3. Transaction không tự che lỗi mô hình đồ thị

Một transaction có thể cập nhật nhiều node/cạnh cùng nhau trong Neo4j, nhưng:

- Cần constraint cho identity, ví dụ `Order.id` hoặc `User.id`.
- Nhiều transaction cạnh tranh trên cùng node/relationship có thể gặp lock wait hoặc deadlock.
- Với các bất biến phức tạp, phải kiểm thử lịch concurrent update/transaction thay vì suy từ cú pháp `MERGE`.
- Đọc quan hệ qua nhiều bước có thể tốn kém; transaction đúng không thay thế chỉ mục và query plan.

## 11. So sánh các bảo đảm của bốn kho theo từng phạm vi

| Phạm vi / câu hỏi | MongoDB | Redis | Cassandra | Neo4j |
|---|---|---|---|---|
| **Một bản ghi/key cập nhật nguyên tử?** | Một document update atomic | Lệnh đơn atomic theo server; script/transaction theo giới hạn | Semantics theo row/partition; LWT cho điều kiện cụ thể | Transaction trên graph |
| **Đọc sau ghi cùng client?** | Causal session khi dùng đúng concern và điều kiện | Đường primary tuần tự có thể thấy ghi; replica/failover là bài toán riêng | CL/ordering và chiến lược nghiệp vụ; không tự có causal session tương đương | Session/bookmark cho causal transaction chain |
| **Đọc từ replica khác?** | Phụ thuộc read preference, concern, causal context | Replica async có thể trễ | Phụ thuộc CL, replica sets, hòa giải và cạnh tranh | Routing + bookmark khi cần chờ tiến độ causal |
| **Ghi có điều kiện theo version?** | Filter version trong atomic update | Lua/WATCH và điều kiện trên key phù hợp | LWT `IF` | Transaction, constraint và chiến lược kiểm tra/khóa |
| **Nhiều dữ liệu cùng transaction?** | Multi-document transaction khi được hỗ trợ | Multi-command trong phạm vi Redis/cluster constraints; không như transaction RDBMS tổng quát | LWT/batch có phạm vi riêng, không transaction ACID tổng quát | Nhiều node/relationship trong một database transaction |
| **Chuyển token cho request sau?** | Causal session context và API theo khả năng driver; ứng dụng có thể dùng version | Tự thiết kế version/cache policy | Tự thiết kế version/CL hoặc dùng cơ chế có điều kiện | Bookmark/bookmark manager phù hợp |
| **Xuyên MongoDB–Redis–Cassandra–Neo4j?** | Không tự có | Không tự có | Không tự có | Không tự có |

Bảng là **định hướng chọn mô hình**, không phải bảng chứng nhận tính nhất quán cho mọi bản phát hành. Muốn hứa một bảo đảm trong API cần viết **điều kiện cấu hình và kiểm thử tương ứng**, không chỉ nêu tên database.

## 12. Giao dịch nguồn và các projection: xác định ai có quyền trả lời

Trong kiến trúc nhiều kho, câu hỏi “đọc có đúng không?” trước hết là câu hỏi **ai là nguồn có thẩm quyền**:

| Dữ liệu / quyết định | Nguồn có thẩm quyền gợi ý | Bản sao | Chế độ đọc phù hợp |
|---|---|---|---|
| Lệnh hủy/thanh toán đơn | Order Service + kho đơn | Redis order summary | Ghi và kiểm tra bất biến tại nguồn |
| Tồn kho có thể bán | Inventory Service + kho tồn kho | Cache hiển thị | Trước khi giữ/chốt hàng cần gọi nguồn có thẩm quyền |
| Dòng thời gian xem đơn | Nguồn sự kiện/trạng thái được quản lý | Cassandra timeline | Có thể eventual; cần công bố lag |
| Quan hệ phục vụ gợi ý | Chủ nghiệp vụ quan hệ | Neo4j read model nếu là projection | Có thể eventual nếu tính năng chấp nhận |
| Quyền truy cập bị thu hồi | Identity/Authorization service | Cache quyền | Phải có cơ chế thu hồi đáp ứng chính sách bảo mật, không chỉ đợi TTL |

Thành công của một **transaction nguồn** không làm các projection đồng bộ ngay. Một đường đọc có thể cung cấp **phản hồi tạm thời hoặc fallback** khi projection chưa đạt version yêu cầu. Không dùng Redis cache trễ để quyết định hành vi cần bất biến mạnh như trừ tồn kho, kiểm tra quyền hay chuyển tiền.

### 12.1. Bảo đảm theo version cho read model

Một projection theo đơn có thể lưu:

~~~json
{
  "orderId": "O-42",
  "status": "PAID",
  "sourceVersion": 8,
  "projectedAt": "2026-11-29T09:10:00Z"
}
~~~

Consumer cập nhật projection theo quy tắc **chỉ nhận phiên bản mới hơn** cho read model “trạng thái hiện tại”, với phép so sánh và ghi **nguyên tử tại kho đích**. Nếu event `version=7` đến sau event `version=8`, nó không được ghi đè `PAID`.

Đối với **timeline cần giữ đầy đủ sự kiện**, không được bỏ mọi event cũ chỉ vì đã thấy version mới; cần event ID, thứ tự, cơ chế phát hiện thiếu và idempotent append theo ngữ nghĩa lịch sử. Không áp cùng một quy tắc lên mọi projection.

## 13. Thiết kế API Java để diễn đạt yêu cầu nhất quán

Thay vì để controller tự chọn replica/database một cách tùy ý, application port nên nói rõ **ý định về độ mới** và khả năng quan sát của người gọi.

~~~java
import java.time.Duration;
import java.util.Optional;

record VersionedOrder(
    String orderId,
    String status,
    long sourceVersion
) {}

sealed interface ReadRequirement {
    record Eventual() implements ReadRequirement {}
    record AtLeastVersion(long version) implements ReadRequirement {
        public AtLeastVersion {
            if (version < 0) {
                throw new IllegalArgumentException("version must be >= 0");
            }
        }
    }
    record Authoritative() implements ReadRequirement {}
}

interface OrderReader {
    Optional<VersionedOrder> find(
        String orderId,
        ReadRequirement requirement,
        Duration budget
    );
}
~~~

Đây là hợp đồng **minh họa bằng Java hiện đại** (có sealed type và record), không phải API thư viện mặc định. Những tên như `Authoritative` cũng không nên bị giải thích thành “linearizable trong mọi topology”; adapter phải định nghĩa đường đọc và concern/CL cụ thể.

Các lựa chọn:

- `Eventual`: dùng Redis/Cassandra/Neo4j projection nếu đúng mục đích, có thể trả dữ liệu trễ với thông tin trạng thái phù hợp.
- `AtLeastVersion(v)`: chỉ trả từ projection nếu đã áp dụng v hoặc hơn **cho cùng order**; nếu chưa đạt, đợi trong budget hoặc fallback.
- `Authoritative`: dùng nguồn dữ liệu có thẩm quyền và cấu hình đọc phù hợp để phục vụ quyết định nghiệp vụ.

**Phần hiển thị API và hiệu lực bảo đảm phải thống nhất.** Nếu ứng dụng không thể đạt `AtLeastVersion(8)`, không được âm thầm trả version 7 như một thành công thông thường; chọn phản hồi timeout/stale rõ nghĩa hoặc fallback được phép.

### 13.1. Một chính sách đọc có timeout hữu hạn

~~~mermaid
flowchart TD
    A["GET order với minVersion=8"] --> B["Đọc projection"]
    B --> C{"sourceVersion >= 8?"}
    C -- "Có" --> D["Trả dữ liệu projection"]
    C -- "Chưa" --> E{"Còn trong time budget?"}
    E -- "Có" --> F["Đợi ngắn / theo dõi tiến độ có giới hạn"]
    F --> B
    E -- "Không" --> G{"Được phép đọc nguồn?"}
    G -- "Có" --> H["Đọc nguồn với read policy cần thiết"]
    G -- "Không" --> I["Trả stale/pending/timeout theo hợp đồng"]
~~~

Đây là **logic ứng dụng**, không phải lời hứa rằng mọi driver sẽ tự “đợi đến version 8”. Cần bounded polling, circuit breaker và deadline để không làm quá tải cache, nguồn hoặc hàng đợi khi consumer bị kẹt. Nếu read model không giữ version, phải bổ sung watermark/checkpoint phù hợp hoặc không quảng cáo kiểu đọc theo phiên bản.

### 13.2. Giao diện ghi phải nêu kết quả không chắc chắn

Một lệnh ghi có thể có các trạng thái kết quả:

- **APPLIED:** database xác nhận theo write policy.
- **REJECTED_CONFLICT:** điều kiện version/state không thỏa.
- **NOT_FOUND:** đối tượng không tồn tại, nếu xác định được rõ.
- **UNKNOWN_OUTCOME:** client timeout/mất kết nối và không biết server đã commit chưa.

Đừng gộp `UNKNOWN_OUTCOME` thành `REJECTED_CONFLICT` hoặc `NOT_FOUND`; điều này có thể làm ứng dụng gửi lại một lệnh **không idempotent** như chuyển tiền, tăng counter hay tạo thanh toán.

## 14. Timeout, failover và retry có thể phá lời hứa nhất quán

### 14.1. Timeout không có nghĩa thao tác chưa chạy

~~~mermaid
sequenceDiagram
    participant API as Java Service
    participant DB as Database Primary
    API->>DB: Update O-42 to PAID (commandId=cmd-77)
    DB->>DB: Commit theo write policy
    DB--xAPI: ACK bị mất do network timeout
    Note over API: Kết quả ở client là UNKNOWN
    API->>DB: Tra cứu commandId/trạng thái nguồn
    DB-->>API: Xác nhận đã áp dụng hoặc trả trạng thái
~~~

Nếu không có command ID/idempotency protocol, **retry vô điều kiện** dễ gây tác dụng phụ lặp. Ngay cả khi dùng CAS theo version, retry có thể trả conflict vì **chính lần thử đầu đã thành công**; application cần đối chiếu theo command ID/trạng thái, không diễn giải conflict luôn là một user khác đã thắng.

### 14.2. Failover thay đổi tuyến đọc

Với MongoDB/Redis/Neo4j/Cassandra, failover hoặc chọn coordinator/node khác có thể thay đổi nguồn quan sát. Một session token/bookmark hoặc CL đúng giúp diễn đạt ràng buộc, nhưng:

- Node chưa đáp ứng có thể khiến lệnh **đợi hoặc lỗi** thay vì trả dữ liệu trễ, tùy cấu hình.
- Khi không đạt số replica cần thiết, request có thể bị từ chối để giữ mức bảo đảm.
- Một hệ thống ưu tiên **availability** trong phân vùng mạng có thể phải chấp nhận dữ liệu cũ hoặc lỗi nghiệp vụ được công bố.
- Không khẳng định một giao dịch commit thành công là không thể mất trong mọi tình huống nếu write concern/durability chưa được quy định.

### 14.3. Không trộn retry và bất biến

| Loại thao tác | Rủi ro khi retry | Cách kiểm soát |
|---|---|---|
| Đọc theo key | Có thể đọc node khác với dữ liệu cũ | Chuyển session/version context và kiểm tra read policy |
| `INCR` hoặc Cassandra counter | Áp dụng hai lần | Event ID/idempotency hoặc cơ chế thống kê chịu lặp |
| CAS theo version | Retry có thể báo conflict sau lần thành công trước | Command ID và xác minh trạng thái nguồn |
| Ghi nhiều document trong transaction | Commit outcome không rõ, lặp side effect ngoài DB | Retry theo semantics driver và tránh tác dụng phụ ngoài transaction |
| Consumer cập nhật projection | Event có thể đến lặp/sai thứ tự | Version, idempotent apply, replay, checkpoint |
| Giao dịch graph có callback retry | Callback có thể chạy lại | Không gọi dịch vụ ngoài không idempotent trong callback |

## 15. Đo và kiểm thử các bảo đảm đã hứa

Kiểm thử “đọc sau ghi trong môi trường local một node” **không chứng minh** session consistency trong cluster. Muốn đánh giá cần xây các lịch chạy có nhiều client và có failover, độ trễ replica, lỗi mạng và tải thực.

### 15.1. Ma trận tình huống tối thiểu

| Bài kiểm tra | Kết quả đúng cần xác định |
|---|---|
| Ghi v8, đọc ngay cùng đường nguồn | Có thấy v8 theo read/write policy đã công bố? |
| Ghi v8, đọc replica đang trễ | Được trả v7, đợi, fallback hay lỗi theo hợp đồng? |
| Một phiên đọc v8 rồi chuyển node | Có bao giờ trả v7 khi hứa monotonic reads? |
| Hai writer cùng expectedVersion=7 | Có chỉ một lệnh CAS được áp dụng? |
| Hai transaction cùng kiểm tra một bất biến đa bản ghi | Có xuất hiện write skew hay vi phạm invariant? |
| Timeout sau commit và client retry | Có trùng side effect không? |
| Projection nhận event v8 rồi v7 | Read model “latest state” có bị rollback? |
| Consumer bị ngừng 10 phút rồi chạy lại | Lag và backlog có hội tụ, có mất/nhân đôi event? |
| Failover khi session/bookmark cần tiến độ mới | Driver/API đợi, chuyển tuyến hoặc báo lỗi thế nào? |
| Người dùng bị thu hồi quyền và cache chưa theo kịp | Có đáp ứng chính sách revoke thay vì tin cache trễ? |

### 15.2. Quan sát bằng số liệu

- **Stale-read rate:** tỷ lệ GET trả phiên bản thấp hơn `minVersion` hoặc thấp hơn phiên bản đã biết theo định nghĩa rõ.
- **Session regression count:** số lần một phiên quan sát version giảm so với lần đọc trước.
- **Projection lag và oldest event age:** thời gian read model theo sau nguồn; cần theo dõi phân vị, không chỉ trung bình.
- **Read fallback rate:** tỷ lệ request từ projection phải chuyển về nguồn do lag.
- **Transaction conflict / abort / retry:** số xung đột CAS, LWT not-applied, deadlock hoặc retry callback.
- **Latency p50/p95/p99:** phân tách đường đọc eventual, có token, authoritative và transaction; đo cả tail latency.
- **Timeout/unknown outcome count:** tỷ lệ lệnh không biết kết quả từ phía client.
- **Pool/replica/coordinator health:** số connection chờ, topology changes, replica availability và lỗi CL.

Tag metrics nên dùng tập giá trị hữu hạn như `database`, `operation`, `readPolicy`, `outcome`. Tránh gắn `orderId` hoặc `userId` làm tag vì cardinality lớn và có thể gây lộ dữ liệu.

### 15.3. Kiểm thử lịch sử thay vì chỉ dữ liệu cuối

Nếu muốn tuyên bố một API **linearizable cho một key**, cần quan sát **thời điểm bắt đầu/kết thúc thao tác, kết quả và thứ tự thực tế** qua nhiều client, rồi đánh giá liệu lịch sử có thể được sắp thành một thứ tự linearizable không. Chỉ thấy giá trị cuối đúng không chứng minh bảo đảm đó.

Nếu muốn tuyên bố transaction nhiều bản ghi bảo vệ bất biến, hãy kiểm thử **hai transaction cạnh tranh đồng thời**, không chỉ chạy tuần tự. Các kịch bản lỗi quan trọng nên được thực hiện trong môi trường test được phép, tránh gây gián đoạn production.

## 16. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách sửa |
|---|---|---|
| “Update một document atomic nên mọi replica đọc được ngay” | Atomicity của write khác replication/read visibility | Định nghĩa read concern/preference và session policy |
| “Cùng HTTP cookie là một causal session” | Cookie không mang operation time/bookmark mặc định | Chuyển context/tokens hoặc áp dụng version contract |
| “Cassandra QUORUM nghĩa là luôn linearizable” | CL, timestamp, concurrent writers và LWT là vấn đề riêng | Xác định mô hình, dùng LWT khi cần CAS, kiểm thử |
| “Redis INCR atomic nên retry không thể đếm hai lần” | Mỗi lần INCR atomic nhưng tác dụng bị lặp | Command ID/idempotency hoặc chấp nhận số đếm xấp xỉ |
| “Đã có MongoDB transaction thì Redis cũng đúng ngay” | Giao dịch chỉ bao phủ nguồn được cấu hình | Outbox/projection lag và fallback |
| “Có Neo4j bookmark nên mọi database đều theo kịp” | Bookmark áp cho tiến độ Neo4j liên quan | Mỗi hệ có checkpoint/version riêng |
| “Snapshot isolation luôn bảo đảm mọi invariant” | Có thể có write skew tùy mô hình/isolation | Thử concurrency, khóa/CAS hoặc mức phù hợp |
| “Timeout tức là chưa commit” | Response có thể mất sau commit | Dùng unknown outcome và idempotency protocol |
| “Đọc primary là đủ cho mọi trạng thái mới” | Tùy failover/durability, đường nguồn, transaction và cache | Định nghĩa rõ đường đọc và điều kiện bảo đảm |
| “Tăng timeout giúp nhất quán hơn” | Giữ request chờ lâu hơn không sửa dữ liệu trễ/mất event | Đo lag, kiểm soát backlog, retry, fallback |

## 17. Bài tập tổng hợp

**Bối cảnh:** một dịch vụ Java quản lý đơn hàng. Order Service dùng MongoDB làm nguồn có thẩm quyền; Redis lưu cache trạng thái; Cassandra lưu timeline; Neo4j nhận sự kiện quan hệ khách–sản phẩm. Ứng dụng phục vụ 3.000 request/giây ở giờ cao điểm và có nhiều read replica. Người dùng nhấn “Thanh toán”, API trả `status=PAID, version=21`, nhưng request GET sau đó có lúc trả `PENDING, version=20`.

**Yêu cầu:**

1. Vẽ các phạm vi **document/key**, **session của người dùng** và **transaction nguồn** trong luồng cập nhật.
2. Chỉ ra những tuyến có thể gây stale read, tách đọc MongoDB secondary, Redis cache và Cassandra/Neo4j projection.
3. Đề xuất hợp đồng `GET /orders/{id}?minVersion=21` với time budget 200 ms. Nêu cách xử lý khi projection chỉ ở version 20 sau 200 ms.
4. Hai request đồng thời đổi trạng thái với `expectedVersion=20`: viết điều kiện CAS cho MongoDB và mô tả phản hồi mỗi request.
5. Thiết kế cách Order Service ghi trạng thái đơn và outbox cùng nhau, nhưng **không tuyên bố** Redis/Cassandra/Neo4j đã commit đồng thời.
6. So sánh việc dùng MongoDB causal session và Neo4j bookmark khi hai HTTP request được xử lý bởi **hai instance** Java khác nhau.
7. Nếu một cờ tồn kho lưu trong Cassandra cần conditional update, giải thích vì sao tăng `LOCAL_QUORUM` khác với dùng LWT `IF version`.
8. Mô tả kết quả có thể xảy ra nếu Redis primary xác nhận ghi nhưng failover trước khi replica nhận dữ liệu.
9. Lập một kế hoạch test có **failover, timeout sau commit, concurrent writes và projection lag**; nêu ba metric để giám sát SLO.

### Gợi ý giải

- `Order.version` thuộc một aggregate; dùng `updateOne({_id:id, version:20}, {$set:{status:"PAID"}, $inc:{version:1}})` và kiểm tra `matchedCount`. Chỉ một writer dựa trên version 20 thành công khi mọi đường ghi tuân thủ CAS.
- Session RYW không tự có chỉ vì user đăng nhập. Có thể trả `version=21` từ POST, rồi GET kiểm tra sourceVersion của read model; khi chưa theo kịp, **đọc nguồn theo read policy phù hợp** hoặc trả trạng thái chờ/lỗi rõ nghĩa.
- Transaction MongoDB ghi **đơn + outbox** trong cùng transaction nếu cấu hình hỗ trợ. Event được relay sau commit, projection xử lý lặp/sai thứ tự có kiểm soát; **không có giao dịch bốn database**.
- Cassandra `LOCAL_QUORUM` quy định số replica tham gia read/write; LWT `IF version` bổ sung điều kiện tranh chấp với cơ chế serial. Không suy ra hai tính năng có thể thay thế nhau.
- Neo4j bookmark/cơ chế bookmark manager hỗ trợ causal chain **trong Neo4j**; MongoDB causal session/operation context được duy trì theo cách MongoDB hỗ trợ. Cần chuyển ngữ cảnh qua request khi kiến trúc yêu cầu, không trộn token của hai hệ.
- Redis replica bất đồng bộ có thể chưa kịp nhận một ghi khi primary mất; phải xét cơ chế replication/persistence và khả năng stale/lost data theo triển khai.
- Theo dõi **stale read rate**, **projection lag p95/p99**, **read fallback hoặc timeout rate**. Test cả tình huống server đã commit nhưng client nhận timeout để đảm bảo command không bị thực thi lặp.

## 18. Checklist ra quyết định

Trước khi công bố mức nhất quán cho một API, hãy trả lời:

1. **Đơn vị cần bảo vệ** là một key/document, nhiều bản ghi, một partition hay toàn bộ nghiệp vụ?
2. **Nguồn có thẩm quyền** thuộc dịch vụ và kho dữ liệu nào?
3. **Read path** có đi qua primary, secondary, Redis cache, Cassandra projection hay Neo4j graph?
4. **Write acknowledgment** có mức durability/replication nào?
5. **Người đọc cần gì**: eventual, read-your-writes, monotonic reads, causal hay linearizable cho một đối tượng?
6. **Session context** được giữ và truyền qua những request/node nào?
7. **Transaction scope** bao phủ chính xác những thao tác nào, và isolation bảo vệ bất biến nào?
8. **Khi không đạt mức nhất quán**, API đợi, fallback, trả stale có nhãn hay báo lỗi?
9. **Timeout/failover/retry** có gây unknown outcome hoặc duplicate side effect không?
10. **Có test và metric** nào chứng minh bảo đảm đã công bố trong điều kiện tải và lỗi thực tế?

## 19. Ghi nhớ

**Nhất quán theo khóa** trả lời cách một đối tượng được cập nhật và quan sát; **nhất quán theo phiên** trả lời người dùng có giữ được tiến độ đọc/ghi của chính mình qua nhiều thao tác hay không; **nhất quán theo giao dịch** trả lời nhiều thay đổi có được commit và quan sát theo một ranh giới chung hay không. Chúng là các câu hỏi liên quan nhưng **không thể thay thế lẫn nhau**.

Trong ứng dụng Java truy cập MongoDB, Redis, Cassandra và Neo4j, hãy định nghĩa **nguồn có thẩm quyền, phạm vi dữ liệu, read/write policy, session/bookmark/version và transaction** trước khi chọn driver hoặc thêm cache. Kiểm thử concurrent writes, read replica lag, timeout, failover và retry; đo độ mới, xung đột và p99. Một hệ thống phân tán đáng tin không hứa “luôn nhất quán” chung chung, mà **hứa đúng bảo đảm có thể chứng minh và có cách ứng xử rõ khi bảo đảm đó chưa đạt**.
