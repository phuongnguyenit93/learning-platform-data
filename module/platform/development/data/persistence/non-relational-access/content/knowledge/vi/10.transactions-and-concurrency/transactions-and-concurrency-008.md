# Thao tác trên nhiều kho và lý do không thể mặc nhiên dùng một giao dịch chung

## 1. Một nghiệp vụ, nhiều hệ lưu trữ: điều gì có thể xảy ra?

Giả sử dịch vụ đặt hàng Java làm bốn việc khi khách xác nhận một đơn:

1. Ghi trạng thái đơn <code>CONFIRMED</code> vào **MongoDB**.
2. Cập nhật bản sao đơn trong **Redis** để màn hình đọc nhanh.
3. Ghi lịch sử hoạt động vào **Cassandra**.
4. Cập nhật quan hệ khách hàng–sản phẩm trong **Neo4j**.

Mã ban đầu có thể trông rất hợp lý:

~~~java
void confirmOrder(String orderId) {
    mongoOrders.markConfirmed(orderId);
    redisOrderCache.evict(orderId);
    cassandraActivities.recordConfirmed(orderId);
    neo4jRelationships.linkOrderProducts(orderId);
}
~~~

Nhưng nếu MongoDB commit thành công, Redis bị timeout và hàm ném exception, **MongoDB có tự rollback không?** Không. Nếu Redis thành công, Cassandra thất bại, **lệnh rollback của một session Neo4j có đảo lại hai hệ trước không?** Cũng không.

Đây là bản chất của **giao dịch xuyên nhiều kho dữ liệu (cross-store transaction)**: nhiều hệ thống có vòng đời kết nối, nhật ký ghi, giao thức đồng thuận, tính năng giao dịch và miền lỗi độc lập. Mỗi lệnh có thể đạt bảo đảm riêng mà **toàn bộ nghiệp vụ vẫn chỉ hoàn thành một phần**.

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, Java truy cập MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph), đồng thời đánh giá nhất quán, giao dịch, mở rộng và xử lý lỗi. Bài thuộc chương **Giao dịch và đồng thời** giải thích vì sao không nên biến bốn lời gọi driver thành một giao dịch chung bằng cách đặt chúng trong một phương thức Java hoặc gắn một annotation giao dịch.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Xác định chính xác **ranh giới nguyên tử (atomicity boundary)** của mỗi kho dữ liệu.
- Phân biệt **transaction tại một datastore**, **giao thức commit phân tán**, **eventual consistency**, **saga** và **outbox**.
- Mô tả các kiểu lỗi gây ra trạng thái cập nhật một phần; phân tích trường hợp timeout mà kết quả chưa xác định.
- Thiết kế MongoDB làm nguồn sự thật, Redis/Cassandra/Neo4j làm cache hoặc read projection, với hợp đồng nhất quán rõ ràng.
- Hiện thực luồng Java dùng **transaction nội bộ + transactional outbox**, xử lý sự kiện lặp và không theo thứ tự.
- Thiết kế **bù trừ nghiệp vụ**, retry an toàn, đối soát và kiểm thử lỗi.
- Giải thích vì sao một cơ chế có tên “transaction”, “batch”, “quorum” hoặc “exactly once” không tự động bảo đảm atomicity toàn hệ thống.

## 2. Cần phân biệt ba ranh giới của tính đúng đắn

| Ranh giới | Câu hỏi cần hỏi | Ví dụ |
|---|---|---|
| **Trong một đối tượng/đơn vị dữ liệu** | Một thao tác có nguyên tử tại phạm vi này không? | Cập nhật có điều kiện một document MongoDB |
| **Trong một datastore** | Những bản ghi nào có thể tham gia cùng một transaction được engine hỗ trợ? | Transaction MongoDB giữa document đơn hàng và document outbox trong cùng deployment hợp lệ |
| **Xuyên nhiều datastore/dịch vụ** | Có một giao thức chung để tất cả cùng commit hoặc cùng abort không? | MongoDB + Redis + Cassandra + Neo4j: **không được giả định** |

Một transaction đúng nghĩa có các thuộc tính nhất định ở phạm vi mà engine tuyên bố hỗ trợ. **Atomicity** nghĩa là phần việc bên trong ranh giới ấy được commit/abort theo bảo đảm của engine. **Isolation** quyết định các thao tác đồng thời có thể quan sát gì. **Durability** liên quan dữ liệu đã xác nhận có sống sót qua lỗi theo chính sách nào.

Không nên suy rằng:

~~~text
@Transactional
public void confirm() {
    writeMongo();
    writeRedis();
    writeCassandra();
    writeNeo4j();
}
~~~

sẽ khiến bốn datastore trở thành một nhóm cùng commit hoặc cùng rollback. Một transaction manager thường quản lý **resource đã đăng ký và thực sự tham gia giao thức**, không biến các network call bên trong cùng phương thức thành giao dịch nguyên tử. Cần kiểm tra cụ thể transaction manager, driver, resource adapter, cơ chế enlistment và rollback của phiên bản công nghệ đang sử dụng.

### 2.1. ACID không có nghĩa ACID xuyên mọi hệ thống

Một transaction MongoDB có thể bao trùm những thay đổi được phép trong MongoDB; Neo4j quản lý transaction graph riêng; Redis và Cassandra có mô hình đặc thù. Nếu mỗi hệ commit độc lập, ta có thể có **bốn transaction cục bộ thành công hoặc thất bại riêng**, không phải một transaction toàn cục.

### 2.2. Thực thi tuần tự không có nghĩa commit nguyên tử

Java gọi từng phương thức theo thứ tự chỉ tạo **thứ tự lời gọi**. Khi bước hai thất bại, bước một đã commit vẫn tồn tại. Ngoài ra, khi timeout, lệnh có thể vẫn đang xử lý hoặc đã được server áp dụng nhưng client không nhận được phản hồi. Điều này làm cho rollback thủ công sau exception không thể là bằng chứng chắc chắn của all-or-nothing.

### 2.3. Hai dạng dữ liệu thường có vai trò khác nhau

Trong ví dụ đơn hàng:

- **Nguồn sự thật (system of record):** trạng thái nghiệp vụ được xác nhận, chẳng hạn document <code>Order</code> trong MongoDB.
- **Bản chiếu/đường đọc bổ sung (projection):** Redis cache, Cassandra activity stream và Neo4j quan hệ để phục vụ access pattern.

Nếu ba nơi sau chỉ là projection có thể tái tạo, không nhất thiết phải commit đồng thời. Hệ thống có thể chọn **eventual consistency có kiểm soát**, nêu rõ độ trễ, xử lý lỗi và cơ chế khôi phục. Nếu một kho thực sự mang **bất biến tài chính hoặc tồn kho**, phải phân tích khác; không được gọi mọi nơi là cache để né yêu cầu giao dịch.

## 3. Hỗ trợ giao dịch của MongoDB, Redis, Cassandra và Neo4j khác nhau thế nào?

| Công nghệ | Đơn vị hỗ trợ nguyên tử/giao dịch tiêu biểu | Điều **không** tự cung cấp |
|---|---|---|
| **MongoDB** | Thao tác trên một document là nguyên tử; hỗ trợ multi-document transaction ở deployment phù hợp | Không tự commit cùng Redis, Cassandra, Neo4j hoặc hệ thống thanh toán |
| **Redis** | Lệnh Redis đơn lẻ có tính nguyên tử theo ngữ nghĩa lệnh; <code>MULTI/EXEC</code>, <code>WATCH</code> và script cho một số chuỗi thao tác trên phạm vi Redis được hỗ trợ | Không có rollback ACID tổng quát cho lệnh đã chạy trong <code>EXEC</code>; không biến Redis + MongoDB thành một transaction |
| **Cassandra** | Ghi ở phạm vi cell/row theo semantics của Cassandra; conditional update qua LWT; batch có các bảo đảm riêng, không tương đương transaction cô lập kiểu RDBMS | Không có transaction đa kho; <code>BATCH</code> không tự cung cấp isolation/serializability toàn cục |
| **Neo4j** | Transaction cho dữ liệu graph trong phạm vi database/cluster mà sản phẩm hỗ trợ; constraint, managed transaction | Không rollback MongoDB, Redis hoặc Cassandra bằng transaction Neo4j |

### 3.1. MongoDB

MongoDB có atomic update trên một document; nếu nhiều document trong cùng MongoDB cần commit cùng nhau, có thể xem xét session transaction, với yêu cầu deployment, topology, read/write concern và giới hạn transaction phù hợp.

Một điều cần nhớ: transaction bảo vệ **các operation thực sự được truyền cùng session**. Không đủ nếu chỉ có một biến <code>ClientSession</code> tồn tại nhưng các lời gọi collection quên truyền session vào.

### 3.2. Redis

<code>MULTI/EXEC</code> giúp thực hiện một nhóm lệnh theo cơ chế Redis trong một lần thực thi transaction; <code>WATCH</code> giúp kiểm tra optimistic concurrency. Nhưng một lỗi lệnh trong quá trình thực thi không có nghĩa Redis tự rollback mọi lệnh đã thực thi thành công trước đó. Khái niệm <code>DISCARD</code> hủy queue trước <code>EXEC</code>, không hoàn tác giao dịch đã chạy.

Redis Lua script cung cấp tính nguyên tử trong phạm vi thực thi lệnh Redis phù hợp, nhưng script không thể điều khiển commit của MongoDB hoặc dịch vụ bên ngoài. Cần xét thêm Redis Cluster: các thao tác nhiều key có ràng buộc về hash slot.

### 3.3. Cassandra

Cassandra <code>BATCH</code> hữu ích trong các tình huống ghi nhóm và có bảo đảm riêng, nhưng không tương đương transaction SQL với isolation đầy đủ. Logged batch có thể giúp các mutation trong batch được áp dụng cuối cùng theo cơ chế batchlog, chứ không cung cấp snapshot nhất quán cho mọi reader đang đọc nhiều partition.

Lightweight transaction (<code>IF</code>, <code>IF NOT EXISTS</code>) dùng giao thức nhất quán mạnh hơn cho điều kiện cụ thể. Nó có chi phí riêng và không tự biến một thao tác Cassandra thành transaction với Redis/MongoDB/Neo4j.

### 3.4. Neo4j

Neo4j Java Driver hỗ trợ transaction để ghi/đọc graph và ràng buộc bằng constraint. Managed transaction callback có thể được thực hiện lại khi driver retry lỗi tạm thời; không nhét việc gửi email, gọi API thanh toán hoặc cập nhật datastore khác trực tiếp vào callback mà không có cơ chế idempotency. Việc rollback graph không đảo lại lời gọi bên ngoài callback đã chạy.

## 4. Một lời gọi Java bốn bước có bao nhiêu điểm lỗi?

Giả sử logic ban đầu:

~~~mermaid
sequenceDiagram
    participant API as OrderService
    participant M as MongoDB
    participant R as Redis
    participant C as Cassandra
    participant N as Neo4j

    API->>M: 1. markConfirmed(order)
    M-->>API: COMMIT OK
    API->>R: 2. evict cache
    R-->>API: OK
    API->>C: 3. append activity
    C--xAPI: TIMEOUT
    Note over API,C: MongoDB và Redis có thể đã đổi
    Note over API,N: Neo4j chưa nhận lệnh
~~~

Ở thời điểm Cassandra timeout, không biết chắc hoạt động đã được ghi hay chưa. Nếu ứng dụng trả HTTP 500 và caller retry nguyên <code>confirmOrder()</code>, nó có thể ghi lặp hoạt động hoặc cập nhật version thêm một lần.

### 4.1. Ma trận lỗi minh họa

| Điểm lỗi | MongoDB | Redis | Cassandra | Neo4j | Vấn đề nghiệp vụ |
|---|---|---|---|---|---|
| Trước bước 1 | Chưa đổi | Chưa đổi | Chưa đổi | Chưa đổi | Có thể retry với cùng operation ID |
| Sau MongoDB commit | Đã đổi | Chưa đổi | Chưa đổi | Chưa đổi | Cache và read model chưa cập nhật |
| Sau Redis eviction | Đã đổi | Có thể miss | Chưa đổi | Chưa đổi | Lịch sử chưa xuất hiện |
| Cassandra timeout | Đã đổi | Có thể miss | **Chưa xác định** | Chưa đổi | Không thể suy kết quả từ exception |
| Neo4j timeout | Đã đổi | Đã xử lý | Đã xử lý hoặc chưa rõ | **Chưa xác định** | Không thể khẳng định toàn bộ thành công/thất bại |
| Client mất phản hồi sau tất cả | Có thể đã đổi | Có thể đã đổi | Có thể đã đổi | Có thể đã đổi | Caller retry dễ gây hiệu ứng trùng |

Ngay cả khi mỗi driver được cấu hình retry, việc retry độc lập ở từng tầng có thể tạo ra các trạng thái và số lần thực thi không dự đoán trước nếu nghiệp vụ không idempotent.

### 4.2. Vì sao “thất bại thì chạy ngược lại” chưa đủ?

Một phương án ngây thơ là:

~~~java
try {
    mongoOrders.markConfirmed(orderId);
    cassandraActivities.appendEvent(orderId);
} catch (Exception failure) {
    mongoOrders.markCreated(orderId); // Không an toàn.
    throw failure;
}
~~~

Giữa lúc confirm và rollback, một worker khác có thể đã ship hàng hoặc xử lý thanh toán. Việc trả trạng thái về <code>CREATED</code> có thể ghi đè một tiến trình hợp lệ. Lệnh rollback cũng có thể timeout, và không chắc ghi Cassandra đã thất bại.

Cần phân biệt **rollback của transaction cục bộ** với **bù trừ nghiệp vụ (compensation)**. Bù trừ là một hành động mới có điều kiện, có thể thất bại và không xóa được mọi tác động đã xảy ra (ví dụ email đã gửi, tiền đã chuyển, hệ thống bên ngoài đã phản hồi).

## 5. Vì sao không thể mặc định dùng transaction manager hoặc XA/2PC?

### 5.1. Giao thức commit hai pha (two-phase commit)

Một transaction phân tán kiểu 2PC cần các thành phần tham gia **cùng giao thức** và có khả năng giữ trạng thái chuẩn bị:

~~~mermaid
sequenceDiagram
    participant T as Transaction Coordinator
    participant A as Resource A
    participant B as Resource B

    T->>A: PREPARE
    T->>B: PREPARE
    A-->>T: VOTE YES
    B-->>T: VOTE YES
    Note over T: Ghi bền vững quyết định toàn cục
    T->>A: COMMIT
    T->>B: COMMIT
    A-->>T: ACK
    B-->>T: ACK
~~~

Nếu một bên vote NO, coordinator quyết định abort theo giao thức. Nếu coordinator hoặc đường mạng gặp lỗi sau giai đoạn prepare, các participant có thể phải giữ trạng thái chờ quyết định, làm giảm tính sẵn sàng và giữ tài nguyên. Cần nhật ký bền vững, phục hồi và timeout đúng giao thức.

XA là một hệ giao diện/protocol thường gặp trong phối hợp transaction nhiều resource hỗ trợ XA; nó **không** có nghĩa mọi NoSQL driver đều là XA resource. Bốn datastore đang xét không thể mặc nhiên được enlist vào cùng một XA transaction chỉ bằng một annotation Java.

### 5.2. Những điều phải kiểm tra nếu cân nhắc 2PC

1. Tất cả resource và driver có **thực sự hỗ trợ cùng protocol distributed commit** không?
2. Hỗ trợ đó có áp dụng cho chế độ cluster, major version và môi trường đang chạy không?
3. Điều gì xảy ra nếu coordinator chết sau PREPARE hoặc sau quyết định COMMIT?
4. Có khả năng khôi phục in-doubt transactions và giải phóng lock/tài nguyên không?
5. Độ trễ, throughput, vận hành recovery log và giới hạn thời gian có phù hợp SLA không?
6. Hệ thống thanh toán/email bên ngoài có tham gia giao thức hay chỉ có HTTP API độc lập?

**Chốt ý:** 2PC có thể là giải pháp hợp lệ trong hệ sinh thái resource hỗ trợ, nhưng không phải một đặc tính mặc định của mọi hệ NoSQL và cũng không loại bỏ trade-off về lỗi, khả dụng và vận hành.

## 6. Thiết kế thay thế: một nguồn sự thật và các bản chiếu có thể khôi phục

Với hệ thống đơn hàng giả định, ta có thể chọn:

| Thành phần | Vai trò | Có cần commit cùng MongoDB không? |
|---|---|---|
| **MongoDB orders** | Nguồn sự thật cho trạng thái, version và bất biến đơn | Các thay đổi thuộc cùng MongoDB có thể dùng transaction |
| **MongoDB outbox** | Hàng sự kiện bền vững mô tả thay đổi vừa commit | **Có**: ghi cùng transaction MongoDB |
| **Redis order cache** | Bản sao đọc nhanh; được phép miss/stale trong giới hạn | Không; có thể invalidate/rebuild |
| **Cassandra customer activity** | Read model cho lịch sử theo partition, throughput cao | Không; nhận sự kiện và cập nhật bất đồng bộ |
| **Neo4j order/product graph** | Projection phục vụ truy vấn quan hệ | Không; nhận sự kiện và cập nhật bất đồng bộ |

~~~mermaid
flowchart TB
    A[Java Command API] --> T["MongoDB transaction"]
    T --> O[(Orders: nguồn sự thật)]
    T --> X[(Outbox events)]
    X --> P[Outbox relay / publisher]
    P --> E[(Event transport)]
    E --> C[Redis cache consumer]
    E --> D[Cassandra activity consumer]
    E --> G[Neo4j graph consumer]
    C --> R[(Redis)]
    D --> W[(Cassandra)]
    G --> N[(Neo4j)]
~~~

Mỗi đường đi sau outbox có thể chậm hoặc retry độc lập. Hệ thống không tuyên bố mọi projection đã cập nhật ngay khi lệnh ghi chính thành công. Thay vào đó, nó cung cấp:

- Trạng thái chính chính xác theo mức bảo đảm của MongoDB.
- Sự kiện mô tả thay đổi được lưu **cùng transaction** với trạng thái chính.
- Các consumer có thể xử lý lại không sinh hiệu ứng nghiệp vụ trùng.
- Cơ chế kiểm tra độ trễ, lỗi và tái xây dựng projection.

Một lựa chọn kiến trúc tốt phải nêu **được phép stale đến mức nào**, UI cần hiển thị trạng thái gì khi đang chờ đồng bộ và ai chịu trách nhiệm sửa sự sai khác.

## 7. Transactional outbox: giải bài toán ghi trạng thái và phát sự kiện

### 7.1. Bẫy của dual write

Đoạn sau vẫn có cửa sổ lỗi:

~~~java
orders.markConfirmed(orderId); // Commit ở MongoDB
eventBus.publish(event);       // Có thể lỗi, timeout, process crash
~~~

Nếu ghi đơn thành công rồi process chết trước <code>publish</code>, downstream không biết cần cập nhật. Đảo thứ tự cũng không an toàn: publish trước rồi MongoDB ghi lỗi có thể khiến consumer xử lý một sự kiện của trạng thái chưa từng commit.

### 7.2. Cùng transaction cho Order và Outbox ở MongoDB

Tạo hai collection <code>orders</code> và <code>outbox_events</code> trong một deployment MongoDB hỗ trợ transaction; outbox lưu một sự kiện với ID duy nhất, version và payload.

Ví dụ document:

~~~javascript
// orders
{
  _id: "ord-17",
  status: "CREATED",
  version: NumberLong(7)
}

// outbox_events
{
  _id: "evt-ord-17-confirm-v8",
  type: "OrderConfirmed",
  aggregateId: "ord-17",
  aggregateVersion: NumberLong(8),
  payload: {
    orderId: "ord-17",
    newStatus: "CONFIRMED"
  },
  createdAt: ISODate("2026-11-29T03:15:30Z"),
  publishedAt: null
}
~~~

<code>outbox_events._id</code> là duy nhất theo MongoDB; cần quy ước ID sự kiện ổn định khi retry. Trong production nên dùng event ID/operation ID có tính duy nhất cao, payload có <code>schemaVersion</code>, và xem xét index cho các outbox chưa publish theo chiến lược relay đã chọn.

### 7.3. Java Sync Driver: cập nhật có điều kiện và ghi outbox trong một transaction

Ví dụ minh họa MongoDB Java Sync Driver; <code>MongoClient</code> và hai collection do composition root tạo và quản lý. Phần lựa chọn read/write concern, transaction options, retry, lỗi commit chưa xác định và index phải được cấu hình/kiểm thử theo deployment.

~~~java
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import java.time.Instant;
import java.util.Date;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

final class MongoOrderCommand {
    private final MongoClient client;
    private final MongoCollection<Document> orders;
    private final MongoCollection<Document> outbox;

    MongoOrderCommand(
            MongoClient client,
            MongoCollection<Document> orders,
            MongoCollection<Document> outbox) {
        this.client = client;
        this.orders = orders;
        this.outbox = outbox;
    }

    boolean confirm(
            String orderId,
            long expectedVersion,
            String stableEventId,
            Instant commandTime) {

        // Mọi lần thử của cùng operation dùng cùng stableEventId.
        try (ClientSession session = client.startSession()) {
            return session.withTransaction(() -> {
                UpdateResult updated = orders.updateOne(
                        session,
                        and(
                            eq("_id", orderId),
                            eq("status", "CREATED"),
                            eq("version", expectedVersion)
                        ),
                        combine(
                            set("status", "CONFIRMED"),
                            inc("version", 1L)
                        )
                );

                if (updated.getModifiedCount() != 1) {
                    return false;
                }

                Document event = new Document(
                        "_id", stableEventId)
                    .append("type", "OrderConfirmed")
                    .append("aggregateId", orderId)
                    .append("aggregateVersion", expectedVersion + 1)
                    .append("payload", new Document(
                            "orderId", orderId)
                        .append("newStatus", "CONFIRMED"))
                    .append("createdAt", Date.from(commandTime))
                    .append("publishedAt", null);

                outbox.insertOne(session, event);
                return true;
            });
        }
    }
}
~~~

**Phạm vi nguyên tử:** câu cập nhật <code>orders</code> và lệnh <code>outbox.insertOne</code> đều truyền cùng <code>session</code>, nên có thể commit/abort cùng một transaction MongoDB trong cấu hình được hỗ trợ. Redis, Cassandra và Neo4j **không nằm trong transaction này**.

**Kiểm soát đồng thời:** filter kiểm tra cả <code>status</code> và <code>version</code> ngay lúc ghi. Hai writer cùng <code>expectedVersion=7</code> không được giả định cùng thắng; cần kiểm thử kết quả khi cạnh tranh và các lỗi write conflict phù hợp.

**Giới hạn quan trọng của mã mẫu:**

- <code>withTransaction</code> có logic retry phù hợp cho một số lỗi transient/commit; callback có thể chạy lại. Không đặt side effect ngoài MongoDB trong callback.
- Nếu commit đã xảy ra nhưng client không nhận được phản hồi, kết quả phía caller có thể **chưa xác định**. Không coi exception là bằng chứng “chưa confirm”.
- <code>false</code> nghĩa là điều kiện lọc không match trong một lần thực thi nhìn thấy; không tự phân biệt đơn không tồn tại, đã CONFIRMED hay version sai.
- Dùng <code>stableEventId</code> và operation ID thống nhất để **đối soát sau timeout**. Ví dụ có thể tra outbox/document rồi trả trạng thái tương ứng.
- Chọn write concern, durability, timeout, transaction lifetime và schema index phù hợp; đừng mặc định mọi MongoDB deployment đều hỗ trợ transaction cùng điều kiện vận hành.

### 7.4. Sau commit, relay đọc outbox để phát sự kiện

Relay là một process riêng hoặc worker chạy theo lịch:

~~~text
LOOP:
  1. Lấy một nhóm outbox chưa publish hoặc chưa được claim hợp lệ
  2. Phát sự kiện tới event transport
  3. Khi publisher xác nhận, đánh dấu publishedAt
  4. Nếu thất bại, backoff rồi retry
  5. Giám sát age của event cũ nhất, retry và dead-letter
~~~

Phải thiết kế claim/lease khi có nhiều worker. Nếu chỉ chạy hai relay đọc cùng một sự kiện mà không claim, cả hai có thể publish lặp; kể cả có claim, publish thành công rồi crash trước bước đánh dấu <code>publishedAt</code> vẫn có thể tạo **duplicate**.

**Đây là đặc tính bình thường của at-least-once delivery**; đừng cố chứng minh exactly-once end-to-end chỉ từ việc “đã đánh dấu published”.

### 7.5. Những ranh giới của outbox

Transactional outbox bảo đảm trạng thái chính và **ý định phát sự kiện** được ghi cùng transaction cục bộ. Nó không tự bảo đảm:

- Broker luôn sẵn sàng.
- Mỗi consumer chỉ nhận đúng một bản sao sự kiện.
- Mỗi projection đã cập nhật vào lúc HTTP trả thành công.
- Event không bị xử lý ngược thứ tự khi nhiều worker chạy.
- Không có mất mát do outbox bị xóa quá sớm hoặc relay bị lỗi kéo dài.

Đó là lý do outbox phải đi cùng idempotent consumer, version/order handling, retention và reconciliation.

## 8. Inbox, idempotency và event có thể bị lặp

Một consumer nhận <code>OrderConfirmed(eventId=E1, version=8)</code> có thể nhận lại E1 sau retry hoặc do transport phát lại. Nếu lần thứ hai tạo thêm một bản ghi hoạt động hay cộng lại số đếm, hệ thống bị double-apply.

### 8.1. Cần một danh tính nghiệp vụ ổn định

Phân biệt:

- <code>commandId</code> hoặc idempotency key của HTTP request.
- <code>eventId</code> của một sự kiện đã commit.
- <code>aggregateId</code> và <code>aggregateVersion</code> của đối tượng nghiệp vụ.
- <code>deliveryAttempt</code> của transport.

<code>deliveryAttempt</code> khác nhau cho cùng một sự kiện **không được** dùng làm deduplication key. Một command retry sau timeout cũng cần tái sử dụng idempotency key ban đầu thay vì sinh ID hoàn toàn mới.

### 8.2. Mẫu inbox trong cùng datastore đích

Khi có thể, consumer ghi dấu nhận event và cập nhật projection **trong cùng transaction của datastore đích**:

~~~text
CONSUME event E1:
  BEGIN local transaction in target store
    INSERT inbox_receipt(consumer="graph", eventId=E1)
      with unique key
    APPLY projection change if version is appropriate
  COMMIT
  ACK transport
~~~

Nếu receipt đã tồn tại, consumer kết luận E1 được xử lý trước đó và ACK theo chính sách. Nếu việc ghi receipt và cập nhật projection xảy ra ở **hai datastore khác nhau**, ta lại gặp dual-write. Khi datastore đích không hỗ trợ transaction cần thiết, dùng thao tác idempotent/tự kiểm tra version hoặc cơ chế đối soát có kiểm soát; không tự tuyên bố mọi consumer có atomic inbox.

### 8.3. Cassandra: thiết kế event theo primary key

Nếu lịch sử hoạt động Cassandra có primary key ổn định theo <code>eventId</code>, ghi cùng event nhiều lần có thể cho cùng hình dạng dữ liệu cuối. Nhưng:

- Cassandra giải quyết ghi đồng thời theo cơ chế version/timestamp; không nên suy “cứ upsert là exactly once” cho mọi phép tăng số đếm.
- Không dùng mỗi lần retry một UUID mới.
- Nếu xử lý cả event version 8 và version 9, phải xác định cách bảo toàn thứ tự hiển thị và semantics của trạng thái hiện tại.
- Ghi inbox/marker và một read model khác partition cần phân tích bảo đảm transaction thực tế, không lẫn với <code>BATCH</code> như full ACID transaction.

Ví dụ table append-only:

~~~sql
CREATE TABLE shop.activity_by_customer_month (
    customer_id text,
    month_bucket text,
    occurred_at timestamp,
    event_id uuid,
    order_id text,
    kind text,
    PRIMARY KEY (
        (customer_id, month_bucket),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id ASC
);
~~~

Thống nhất key và <code>eventId</code> xuyên retry giúp tránh ghi trùng row **nếu** mọi thành phần primary key đều giữ nguyên; <code>occurred_at</code> cũng phải ổn định, không lấy thời gian xử lý lại làm timestamp event mới.

### 8.4. Redis: không thể cập nhật cache cũ đè cache mới

Hai event của cùng đơn có thể đến ngược thứ tự:

~~~text
E8: order version 8, status CONFIRMED
E9: order version 9, status SHIPPED

Consumer xử lý E9 trước E8.
Nếu E8 ghi cache sau cùng -> cache bị "lùi" về CONFIRMED.
~~~

Có thể chọn chỉ **xóa cache** mỗi khi nhận event, rồi đọc lại từ nguồn khi cache miss. Nhưng một request song song có thể đọc trạng thái cũ trước invalidate và ghi cache cũ sau invalidate. Với yêu cầu chống lùi version, cần dùng **version-aware write**, CAS/script phù hợp hoặc cơ chế bypass source-of-truth trên đường đọc quan trọng.

Một thao tác <code>SET</code> Redis bình thường không bảo đảm “chỉ ghi nếu version mới hơn” trừ khi logic đó được thực hiện nguyên tử theo cơ chế hỗ trợ.

### 8.5. Neo4j: MERGE và constraint không phải dedupe toàn hệ thống

Với Neo4j, <code>MERGE</code> theo business ID kết hợp uniqueness constraint giúp tránh sinh node duplicate trong phạm vi graph:

~~~cypher
CREATE CONSTRAINT order_id_unique IF NOT EXISTS
FOR (o:Order)
REQUIRE o.id IS UNIQUE;
~~~

Projection có thể lưu <code>aggregateVersion</code>. Khi nhận event cũ hơn trạng thái đã có, không được ghi đè node mới bằng dữ liệu cũ. Phép kiểm tra version và cập nhật phải thực hiện theo một cơ chế đồng thời phù hợp, không dùng “đọc version rồi ghi” qua hai transaction rời.

Nếu mỗi event cần thêm một relationship, cần định danh relationship theo sự kiện hoặc tạo node event có unique key để consumer có cách nhận biết đã áp dụng trước đó. Không mặc định <code>MERGE</code> trên một pattern thiếu constraint sẽ loại mọi race khi nhiều consumer chạy đồng thời.

## 9. Sự kiện đến trễ hoặc đảo thứ tự: cần hợp đồng về version

At-least-once transport có thể làm event bị lặp; nhiều partition/consumer có thể khiến event của một aggregate bị xử lý ngoài thứ tự. Các strategy phổ biến:

| Chiến lược | Khi dùng | Giới hạn |
|---|---|---|
| **Version-guarded projection** | Projection là trạng thái cuối của aggregate | Phải kiểm tra và cập nhật version nguyên tử tại đích |
| **Append-only event log** | Lịch sử cần giữ mọi event | Truy vấn phải xử lý thứ tự và duplicate theo event ID |
| **Per-key ordered transport** | Muốn giữ thứ tự trong một luồng theo aggregate ID | Không tự tạo thứ tự toàn cục; lỗi/replay vẫn cần idempotency |
| **Rebuild từ source-of-truth** | Projection có thể tái tạo | Cần watermark/checkpoint và giới hạn tải rebuild |
| **Conditional compare-and-set** | Không chấp nhận version lùi | Cần cơ chế được datastore đích hỗ trợ |

Ví dụ contract sự kiện:

~~~json
{
  "eventId": "evt-ord-17-v8",
  "schemaVersion": 1,
  "aggregateType": "Order",
  "aggregateId": "ord-17",
  "aggregateVersion": 8,
  "type": "OrderConfirmed",
  "occurredAt": "2026-11-29T03:15:30Z",
  "data": {
    "status": "CONFIRMED"
  }
}
~~~

Không nhầm <code>occurredAt</code> với thứ tự bắt buộc của event. Đồng hồ trên các node có thể lệch; nếu cần thứ tự theo aggregate, version hoặc log offset có bảo đảm rõ ràng đáng tin hơn timestamp tường.

### 9.1. Bỏ event cũ có luôn an toàn?

Nếu projection là một snapshot trạng thái đơn, bỏ E8 sau khi đã áp dụng E9 có thể hợp lý. Nhưng nếu E8 chứa dữ kiện lịch sử duy nhất, bỏ nó sẽ làm mất sự kiện. Vì vậy, chính sách xử lý out-of-order phụ thuộc projection:

- **Current state projection:** thường dùng version guard.
- **Activity history:** dùng event ID và lưu đầy đủ, sau đó sắp xếp theo tiêu chí đã định.
- **Counter/aggregate:** cần khả năng dedupe riêng, không cộng lại cùng event.
- **Graph relationship:** xác định node/cạnh tồn tại sau mỗi event và có cần xử lý deletion/compensation hay không.

## 10. Saga: điều phối nhiều bước nghiệp vụ có thể bù trừ

Transactional outbox giải quyết **lưu state + ý định phát event**. Saga giải quyết một vấn đề rộng hơn: quy trình dài gồm nhiều transaction cục bộ và các bước có thể cần **bù trừ nghiệp vụ** khi một bước thất bại.

### 10.1. Ví dụ xác nhận đơn và thu tiền

Một workflow thực tế có thể gồm:

1. Tạo đơn ở trạng thái <code>PENDING</code>.
2. Gửi yêu cầu giữ hàng đến inventory service bằng idempotency key.
3. Gửi yêu cầu thanh toán đến payment provider bằng idempotency key.
4. Khi cả điều kiện tồn kho và thanh toán thỏa, chuyển đơn sang <code>CONFIRMED</code>.
5. Phát <code>OrderConfirmed</code> để cập nhật Redis/Cassandra/Neo4j.

Nếu thanh toán bị từ chối, có thể **giải phóng giữ hàng** và chuyển đơn sang <code>REJECTED</code>. Nếu thanh toán thành công nhưng giữ hàng hết hạn, cần quy trình nghiệp vụ rõ như hoàn tiền/đặt hàng chờ, không mặc định có thể rollback lệnh charge đã thực thi.

~~~mermaid
flowchart TD
    A["Order PENDING"] --> B["Reserve inventory"]
    B -->|Succeeded| C["Request payment"]
    B -->|Failed| R["Order REJECTED"]
    C -->|Succeeded| D["Order CONFIRMED"]
    C -->|Failed| E["Release inventory"]
    E --> F["Order REJECTED / Manual review"]
    C -->|Timeout: uncertain| U["Check payment status by idempotency key"]
    U -->|Confirmed| D
    U -->|Failed| E
    U -->|Still unknown| Q["PENDING_REVIEW; retry reconciliation"]
~~~

Đây là sơ đồ minh họa. Một workflow sản xuất còn cần xử lý timeout/unknown outcome của reserve inventory và compensation. Không được phát lệnh “charge again” chỉ vì lần trước không trả phản hồi.

### 10.2. Saga orchestration và choreography

| Mô hình | Cách hoạt động | Ưu điểm | Rủi ro |
|---|---|---|---|
| **Orchestration** | Một thành phần điều phối trạng thái và gửi command cho từng bước | Dễ theo dõi trạng thái và bù trừ trung tâm | Orchestrator cần bảo đảm độ bền, recovery, timeout và không thành nút nghẽn |
| **Choreography** | Các dịch vụ phản ứng với event và phát event tiếp theo | Ít điều phối trung tâm, thành phần tách biệt | Khó nhìn toàn bộ luồng, vòng phụ thuộc và phát hiện stuck saga |

Dù chọn mô hình nào, **mỗi bước có transaction cục bộ riêng**. Saga không cung cấp ACID isolation trên toàn bộ chuỗi. Trong khoảng thời gian xử lý, hệ thống có thể thấy <code>PENDING</code>, <code>RESERVED</code>, <code>PAYMENT_REQUESTED</code> trước khi đạt trạng thái cuối.

### 10.3. Compensation không phải phép nghịch đảo kỹ thuật hoàn hảo

- Thu tiền → refund: có phí, thời gian chờ, giới hạn pháp lý hoặc sự cố mới.
- Gửi email → không thể “thu hồi” chắc chắn email đã đến hộp thư.
- Tăng lượt xem → giảm lại có thể sai nếu event khác đã xảy ra.
- Xóa quan hệ graph → phải xác định quan hệ đang đại diện sự kiện nào trước khi xóa.

Mỗi compensation là một hành động nghiệp vụ **mới**, cần ID ổn định, điều kiện trước, state machine và khả năng retry/đối soát. Khi bù trừ cũng thất bại, cần trạng thái manual review hoặc tiến trình khôi phục đã thiết kế.

## 11. Phân biệt atomicity và isolation ở quá trình đa kho

Ngay cả khi các projection được đồng bộ cuối cùng, application vẫn có thể đọc một **tổ hợp trạng thái không cùng phiên bản**.

Ví dụ tại một thời điểm:

~~~text
MongoDB: Order.status = SHIPPED, version = 9
Redis:   Order.status = CONFIRMED, version = 8
Cassandra activity: đã có event SHIPPED (v9)
Neo4j graph: còn ở version 7
~~~

Một endpoint tổng hợp dữ liệu từ cả bốn nơi có thể trả một bức tranh “lai” giữa các phiên bản. Đây là vấn đề **read consistency across stores**, không thể sửa chỉ bằng transaction lúc ghi ở MongoDB.

### 11.1. Các lựa chọn hợp đồng đọc

1. **Đọc authoritative:** endpoint quan trọng đọc trạng thái chính từ MongoDB, các projection chỉ bổ sung dữ liệu không quyết định bất biến.
2. **Đọc eventual:** giao diện chấp nhận dữ liệu trễ và hiển thị trạng thái “đang cập nhật” hoặc thông tin thời gian cập nhật cuối.
3. **Version gate:** nếu projection có version thấp hơn yêu cầu, trả pending/retry sau, hoặc fallback sang nguồn chính.
4. **Snapshot/materialized view đồng bộ theo workflow:** chỉ publish một snapshot tổng hợp sau khi đã xác minh các thành phần cần thiết đạt điều kiện; phải có cơ chế điều phối và timeout.
5. **Causal/session context:** truyền version/watermark mà caller cần thấy; tránh ngầm hứa mọi datastore tự hỗ trợ causal read xuyên hệ.

Không có một mức nhất quán duy nhất phù hợp cho mọi trang. Trang lịch sử hoạt động có thể chấp nhận trễ, còn xác nhận thanh toán phải dựa trên nguồn có bất biến đã được kiểm soát.

### 11.2. Phân trang xuyên nhiều kho

Nếu API gộp lịch sử từ Cassandra với dữ liệu quan hệ Neo4j rồi phân trang, cần xác định điều kiện sắp xếp, watermark và consistency. Cursor mỗi datastore không tự tạo snapshot nguyên tử chung. Một trang có thể dựa trên Cassandra version 9 và Neo4j version 7; hợp đồng API phải nêu giới hạn hoặc xây một read model thống nhất cho truy vấn này.

## 12. Concurrency: ngăn ghi đè, ghi trùng và chuyển trạng thái sai

### 12.1. Optimistic concurrency control (OCC)

Một thao tác ghi trạng thái đơn cần cập nhật có điều kiện:

~~~text
expected state: CREATED
expected version: 7

update if both conditions still match:
  status  -> CONFIRMED
  version -> 8
~~~

Ở MongoDB, filter và update trên cùng document có thể làm việc này nguyên tử. Ở Cassandra, thao tác có điều kiện cần LWT nếu yêu cầu CAS. Với Neo4j, cần transaction/constraint và cách cập nhật có đồng bộ phù hợp. Redis có thể dùng <code>WATCH</code>/<code>MULTI</code> hoặc script cho thao tác điều kiện trong phạm vi Redis.

Đừng thực hiện “đọc version → kiểm tra Java → ghi không điều kiện” rồi coi đó là OCC. Hai writer có thể cùng đọc version 7 và cả hai ghi đè.

### 12.2. Idempotency và version giải hai vấn đề khác nhau

- **Idempotency key:** một yêu cầu nghiệp vụ lặp lại không tạo hiệu ứng mới lần thứ hai.
- **Version/expected state:** hai yêu cầu khác nhau cạnh tranh trên cùng đối tượng không được âm thầm ghi đè nhau.

Cần cả hai khi API có retry và thao tác đồng thời. Một request với cùng idempotency key nhưng payload khác phải được xem là xung đột hoặc lỗi theo hợp đồng, không tự sử dụng kết quả cũ cho nội dung mới.

### 12.3. Exactly-once end-to-end là một khẳng định rất mạnh

Một broker hoặc framework có thể cung cấp exactly-once processing trong một phạm vi cụ thể (ví dụ transaction nội bộ của broker). Nhưng khi consumer gọi MongoDB, Cassandra, Redis, Neo4j hoặc một HTTP payment API, phải phân tích riêng atomicity giữa **offset acknowledgment** và **hiệu ứng ở kho đích**.

Mẫu thực dụng là:

~~~text
At-least-once delivery
+ stable operation/event IDs
+ idempotent or conditionally guarded handlers
+ durable retry/retention
+ reconciliation
= business effect có thể đạt "effectively once" theo định nghĩa kiểm chứng
~~~

Không nên gắn nhãn “exactly once” khi chưa định nghĩa rõ bất biến nào được bảo đảm, ở phạm vi nào, dưới những lỗi nào.

## 13. Retry, timeout và kết quả chưa xác định

Đối với mỗi lời gọi Java đến datastore hoặc dịch vụ ngoài, cần phân biệt:

| Tình huống | Có thể kết luận | Không được kết luận |
|---|---|---|
| Lỗi validation trước khi gửi | Lệnh không được gửi bởi lần thử đó | Mọi lần thử trước chưa từng ghi |
| Server trả conflict có điều kiện rõ | Điều kiện lần thử đó không được áp dụng | Không có thay đổi nào từ request khác |
| Timeout khi chưa nhận phản hồi ghi | Kết quả client **chưa xác định** | “Database chắc chắn rollback” |
| Lỗi kết nối trước khi có thể gửi byte | Có thể là lỗi trước gửi nếu được xác minh theo driver | Không suy từ một exception chung rằng chưa gửi |
| Client nhận commit success | Transaction đã hoàn tất theo mức bảo đảm cấu hình | Mọi projection và broker đã cập nhật |

### 13.1. Chính sách retry an toàn

1. Dùng **operation ID ổn định** qua mọi lần thử.
2. Chỉ retry khi thao tác có khả năng idempotent hoặc đã có cơ chế đối soát.
3. Áp dụng exponential backoff có jitter, số lần thử hữu hạn và deadline tổng.
4. Phân biệt conflict, permanent validation, transient connection và unknown outcome.
5. Tránh retry nhiều tầng không kiểm soát: HTTP client, service, driver, broker consumer có thể cùng retry.
6. Khi mất khả năng phân định kết quả, chuyển workflow sang trạng thái kiểm tra hoặc manual review thay vì tự tạo hiệu ứng mới.

### 13.2. Mongo transaction callback và side effect

Không đặt <code>eventBus.publish</code> hay <code>paymentClient.charge</code> bên trong <code>withTransaction</code> callback. Driver có thể chạy lại callback khi gặp lỗi transient; MongoDB rollback được ghi trong session nhưng không rollback được network call ngoài MongoDB.

Cần đặt side effect sau khi transaction chính commit và đã được lưu thành **outbox event**, rồi xử lý bằng relay/consumer idempotent.

## 14. Chọn chiến lược theo yêu cầu nhất quán

| Bài toán | Cơ chế nên xem xét | Lý do |
|---|---|---|
| Cập nhật một document đơn | Atomic conditional update MongoDB | Đơn giản, tránh transaction nhiều document khi không cần |
| Ghi Order và outbox trong cùng MongoDB | Multi-document transaction MongoDB | Không để trạng thái chính commit mà thiếu ý định phát sự kiện |
| Đồng bộ Redis cache với MongoDB | Cache-aside/invalidation bằng event, TTL, version | Cache tái tạo được; chấp nhận khoảng stale có giới hạn |
| Ghi lịch sử Cassandra theo event | Stable event ID, append-only read model, replay | Có thể cập nhật bất đồng bộ, chịu được duplicate |
| Duy trì graph Neo4j từ sự kiện | Transaction graph, constraint, version guard | Bảo đảm tính đúng đắn trong graph mà không tạo 2PC |
| Thanh toán + giữ hàng + xác nhận đơn | Saga, state machine, compensation, idempotency | Quy trình dài, nhiều resource không chung transaction |
| Tính toán báo cáo xuyên bốn kho | Read model chuyên biệt hoặc version watermark | Không giả định một snapshot đa kho |
| Cần strict atomicity trên nhiều resource | Đánh giá gom dữ liệu vào cùng transactional boundary hoặc protocol distributed commit được hỗ trợ | Không thể tạo bảo đảm bằng tên hàm/annotation |

Một quyết định hợp lệ có thể là **giảm số kho dữ liệu chịu trách nhiệm cho một bất biến**. Nếu tính đúng của nghiệp vụ đòi đồng thời cập nhật hai đối tượng, trước tiên xem có thể đặt chúng trong **cùng datastore/cùng aggregate** hay không, rồi mới cân nhắc distributed workflow.

## 15. Quan sát hệ thống eventual consistency

Nếu ba projection đồng bộ bất đồng bộ, “không có exception” không đủ để biết chúng đã bắt kịp nguồn chính.

### 15.1. Các metric nên thu thập

| Nhóm | Metric / bằng chứng | Ý nghĩa |
|---|---|---|
| Order command | Success/conflict/timeout, version, operation ID | Ghi nguồn chính có đúng bất biến không |
| MongoDB transaction | Retry, abort, commit unknown outcome | Phát hiện transaction bất định hoặc tranh chấp |
| Outbox | Số event pending, tuổi event cũ nhất, publish latency, retry count | Có sự kiện bị kẹt hoặc phát trễ không |
| Event transport | Consumer lag, redelivery, dead-letter, partition backlog | Có fan-out thất bại hoặc duplicate tăng không |
| Redis projection | Cache miss/hit, stale version, invalidation lag | Read cache có kịp nguồn chính không |
| Cassandra projection | Event lag, write timeout, duplicate, partition hotspots | Activity read model có thiếu hoặc bị chậm không |
| Neo4j projection | Projection version, transaction errors, constraint failures | Graph có theo kịp và nhất quán nội bộ không |
| Reconciliation | Drift count, thời gian sửa, số bản ghi không thể tự sửa | Đo tính đúng cuối cùng thay vì chỉ giả định |

Tránh dùng order ID/customer ID làm label metric vì tạo cardinality cao và có thể lộ thông tin. Dùng trace ID, operation type và event ID trong log được kiểm soát truy cập, có chính sách bảo vệ dữ liệu.

### 15.2. Trạng thái UI cần phản ánh độ mới

Nếu lệnh confirm đã commit MongoDB nhưng activity chưa được chiếu sang Cassandra, API có thể trả:

~~~json
{
  "orderId": "ord-17",
  "status": "CONFIRMED",
  "version": 8,
  "activityProjection": "PENDING"
}
~~~

Đây chỉ là một mô hình API minh họa. Hệ thống cần xác định ai có quyền xem trạng thái pending và khi nào có thể xác minh projection đã bắt kịp, thay vì mãi mãi báo pending từ một biến không được cập nhật.

Không hiển thị “đã hoàn tất toàn bộ hệ thống” chỉ vì bước ghi nguồn chính thành công nếu nghiệp vụ thực sự yêu cầu một bước bổ sung trước khi xác nhận cho người dùng.

## 16. Reconciliation: sửa sai khác thay vì tin rằng event không bao giờ mất

Đối soát (reconciliation) so sánh nguồn sự thật và các projection theo một quy tắc đo được:

~~~text
for each Order changed since last checkpoint:
    expectedVersion = MongoDB order.version

    redisVersion = cache.version (nếu còn key)
    cassandraEvents = events for order
    neo4jVersion = graph.order.aggregateVersion

    if projection is behind or inconsistent:
        schedule safe rebuild / replay
        record remediation result
~~~

Đây là pseudocode; production phải có pagination, checkpoint, giới hạn tải, cách xử lý tombstone/delete, thay đổi schema và race giữa scan với write mới.

### 16.1. Checkpoint có thể tin cậy

Nếu dùng timestamp <code>updatedAt</code> làm checkpoint, đồng hồ lệch hoặc các bản ghi cùng timestamp có thể gây bỏ sót. Cân nhắc event position/sequence, change stream resume token hoặc checkpoint có tie-breaker rõ ràng và khả năng replay chồng lấn an toàn.

### 16.2. Cơ chế sửa theo từng kho

- **Redis:** evict và đọc lại nguồn; nếu cần, ghi lại cache với version guard và TTL.
- **Cassandra:** replay event theo ID ổn định, tránh phép cộng không idempotent; rebuild partition theo kế hoạch khi cần.
- **Neo4j:** upsert node/relationship theo business ID, constraint và version; xử lý xóa/compensation bằng event riêng.
- **MongoDB:** tra state/idempotency key, xác minh outbox đã có; xử lý transaction timeout theo bằng chứng thay vì chạy lại logic bất kỳ.

### 16.3. DLQ và manual review

Dead-letter queue không phải nơi được phép quên sự kiện. Mỗi loại lỗi cần có owner, chính sách retry, cách khắc phục payload/schema, khả năng replay và tiêu chí đóng incident. Với payment hoặc dữ liệu có nghĩa vụ pháp lý, phải lưu bằng chứng và thiết kế manual review rõ ràng.

## 17. Kiểm thử lỗi xuyên nhiều kho

### 17.1. Những bài test unit chưa đủ

Mock <code>redisCache.evict()</code> trả success chỉ chứng minh logic nhánh Java. Nó không kiểm tra Mongo transaction thực, outbox relay, duplicate delivery, Cassandra eventual replication hay Neo4j constraint.

Cần kết hợp unit test cho state machine/decision với integration test dùng datastore thật và fault injection cho giao tiếp.

### 17.2. Ma trận kiểm thử đề xuất

| Kịch bản | Cách gây lỗi / cạnh tranh | Bất biến kỳ vọng |
|---|---|---|
| Mongo commit trước khi relay chạy | Tạm dừng relay | Order có trạng thái mới và outbox tồn tại cùng nhau |
| Transaction Mongo abort | Gây write conflict hoặc lỗi có kiểm soát | Không có outbox của thay đổi chưa commit |
| Crash sau publish, trước mark published | Ngắt relay ở đúng điểm | Event có thể phát lại; consumer không double-apply |
| Hai consumer nhận cùng event | Gửi E1 hai lần song song | Projection cuối cùng đúng một hiệu ứng theo contract |
| E9 đến trước E8 | Thay đổi thứ tự nhận | Current-state projection không lùi version |
| Redis unavailable | Chặn Redis trong khi source Mongo vẫn hoạt động | Nguồn chính vẫn đúng; cache fallback theo chính sách, không bão tải |
| Cassandra write timeout | Chặn phản hồi sau khi gửi | Retry/đối soát không tạo history duplicate |
| Neo4j transaction lỗi | Mất kết nối hoặc conflict | Graph có thể replay và đạt version kỳ vọng |
| Payment timeout sau charge | Bỏ phản hồi từ provider nhưng giữ charge | Không charge lần hai với operation ID khác |
| Compensation thất bại | Chặn release/refund | Saga ở trạng thái cần retry hoặc manual review, không báo đã rollback hoàn toàn |
| Nhiều writer cùng expectedVersion | Chạy song song confirm/cancel | Không có cả hai chuyển trạng thái không tương thích cùng thành công |
| Xóa/TTL lệch giữa các kho | Dọn cache trước read model | Không tái sinh dữ liệu đã xóa do replay cũ không có guard |

### 17.3. Một chuỗi test tích hợp có thể lặp

~~~text
GIVEN Order(ord-17): CREATED, version=7
AND no related outbox/projection for version=8

WHEN confirm(ord-17, expectedVersion=7, commandId=C1)
THEN Mongo order = CONFIRMED, version=8
AND Mongo outbox contains exactly one event for C1

WHEN relay publishes same event twice
THEN Cassandra history contains one logical event E8
AND Neo4j order projection reaches version=8
AND Redis does not serve an older version as authoritative

WHEN replay E8 after E9 has been applied
THEN current-state projections remain at version >= 9

WHEN client repeats C1 after an uncertain response
THEN no second confirm business effect is produced
~~~

Mỗi assertion phải được kiểm tra theo dữ liệu và mô hình lưu trữ thực. Nếu projection eventual, test có thể chờ một **điều kiện trạng thái có deadline** thay vì <code>sleep(2000)</code> rồi mặc định việc đồng bộ đã hoàn thành.

Trong test tích hợp, ghi phiên bản server/driver, topology, consistency settings, thứ tự fault injection, outcome và trace log. Không suy từ một lần test xanh rằng hệ thống có strict atomicity đa kho.

## 18. Runbook khi phát hiện trạng thái lệch giữa MongoDB, Redis, Cassandra và Neo4j

Khi người dùng báo đơn đã xác nhận nhưng lịch sử/graph chưa cập nhật:

1. **Xác định authoritative state:** lấy order và version từ MongoDB theo read concern/hợp đồng phù hợp; không dùng Redis cache làm bằng chứng duy nhất.
2. **Kiểm tra transaction/outbox:** event của version đó đã commit hay chưa? Có event duplicate hoặc payload sai schema không?
3. **Kiểm tra relay:** outbox có pending, lease hết hạn, retry, publication error hoặc broker ack chưa rõ không?
4. **Kiểm tra consumer:** event bị dead-letter, xử lý sai thứ tự, receipt trùng hoặc lỗi constraint/Cassandra timeout không?
5. **So sánh projection version:** Redis, Cassandra, Neo4j đang ở version nào; có cần replay hay rebuild?
6. **Chọn khắc phục an toàn:** replay event với ID cũ, repair projection, evict cache; không phát command nghiệp vụ mới không có căn cứ.
7. **Xác minh sau sửa:** so sánh dữ liệu và chứng minh không có double charge/lost update hoặc xóa nhầm.
8. **Phòng ngừa:** bổ sung alert backlog/lag, test injection và giới hạn retention phù hợp.

Nếu lỗi liên quan thanh toán đã thực sự charge nhưng MongoDB chưa phản ánh, cần đối soát với payment provider qua idempotency key/transaction reference; không tạo charge mới hoặc đánh dấu thất bại chỉ vì MongoDB chưa có dữ liệu.

## 19. Quy trình ra quyết định kiến trúc

Trước khi triển khai một bước “ghi vào bốn nơi”, trả lời theo thứ tự:

1. **Bất biến là gì?** Ví dụ không thể có hai lần thanh toán cho một order; hay chỉ yêu cầu cache không quá cũ?
2. **Nơi nào sở hữu bất biến?** Có thể đặt đủ dữ liệu cần kiểm tra trong một aggregate/transaction cục bộ không?
3. **Nơi nào là projection tái tạo?** Mức stale chấp nhận và chiến lược rebuild là gì?
4. **Có external side effect không?** Thanh toán, email, inventory service cần idempotency và compensation thế nào?
5. **Cần atomicity hay eventual consistency?** Ai được thấy trạng thái trung gian, giao diện báo thế nào?
6. **Giao thức đồng bộ dữ liệu nào?** Transactional outbox, CDC, inbox, saga hoặc một resource manager thực sự hỗ trợ distributed commit?
7. **Ai chịu trách nhiệm lỗi?** Retry budget, timeout, DLQ, reconciliation và manual review thuộc team nào?
8. **Kiểm chứng bằng gì?** Test concurrent, network loss, crash point và tiêu chí chấp nhận trong production?

### Ví dụ quyết định ngắn (ADR)

> **Bối cảnh:** Đơn hàng nằm ở MongoDB, Redis là cache, Cassandra và Neo4j phục vụ đọc chuyên biệt. Khách cần thấy trạng thái đơn chính xác ngay sau confirm, còn lịch sử và gợi ý có thể trễ trong giới hạn được công bố.
>
> **Quyết định:** MongoDB giữ Order aggregate và transactional outbox. Java ghi Order + event trong cùng Mongo transaction với version guard và operation ID. Relay phát event at-least-once; các consumer dùng event ID/version, idempotent processing và reconciliation. Redis không là nguồn sự thật.
>
> **Không cam kết:** Không có một transaction chung bao trùm bốn kho; không có snapshot tức thời chung, không có exactly-once delivery end-to-end.
>
> **Rủi ro và biện pháp:** Event duplicate/out-of-order, relay downtime, projection lag, timeout chưa rõ kết quả. Kiểm soát bằng bounded retry, version, inbox/conditional write, metrics, DLQ và replay.
>
> **Khi xem xét lại:** Nếu tính đúng của một bất biến yêu cầu dữ liệu của nhiều kho đồng thời commit và không chấp nhận trạng thái trung gian, phải thiết kế lại ownership hoặc chọn giải pháp transaction phù hợp với tất cả resource thật sự tham gia.

## 20. Bài tập thực hành: Order Confirmation Across Stores

**Bối cảnh:** xây một service Java nhỏ với MongoDB làm nguồn đơn hàng, Redis làm cache, Cassandra lưu lịch sử và Neo4j lưu quan hệ khách–đơn. Mục tiêu là chứng minh hệ thống **không cần giả vờ có transaction đa kho**, nhưng vẫn khôi phục được và bảo vệ bất biến nghiệp vụ.

### Phần A — Mô hình hóa

1. Viết bảng vai trò cho từng datastore: source-of-truth hay projection, key, TTL, consistency và khả năng rebuild.
2. Xác định trạng thái <code>CREATED → CONFIRMED</code> và phiên bản tăng duy nhất một lần.
3. Định nghĩa <code>commandId</code>, <code>eventId</code>, <code>aggregateVersion</code> và luật xử lý duplicate/out-of-order.
4. Nêu độ trễ chấp nhận cho Redis/Cassandra/Neo4j và hành vi API khi projection chưa kịp.

### Phần B — Hiện thực Java

1. Tạo MongoDB collection <code>orders</code> và <code>outbox_events</code>, thêm constraint/index phù hợp.
2. Viết transaction cập nhật Order có điều kiện version và thêm một outbox event trong cùng session.
3. Viết relay đọc outbox, phát event qua transport đã chọn; giả lập publish lại khi crash trước mark published.
4. Viết Redis projection handler có TTL/invalidation và version guard hoặc fallback thích hợp.
5. Viết Cassandra activity handler dùng <code>eventId</code> làm thành phần key ổn định.
6. Viết Neo4j projection handler có uniqueness constraint và chính sách version.
7. Thêm dead-letter/retry, chỉ số backlog và một tác vụ reconciliation đơn giản.

### Phần C — Tạo lỗi có chủ đích

- Ngắt Redis khi confirm vừa commit MongoDB.
- Làm relay publish event hai lần.
- Gửi event version 9 trước version 8.
- Ngắt Cassandra sau khi server nhận write nhưng trước client nhận phản hồi.
- Gây lỗi Neo4j tạm thời rồi chạy replay.
- Chạy hai request confirm/cancel đồng thời với cùng expectedVersion.
- Thử rollback thủ công theo cách ngây thơ và giải thích vì sao không an toàn.

### Phần D — Báo cáo

| Tiêu chí | Bằng chứng cần nộp |
|---|---|
| Atomicity cục bộ | Order và outbox cùng commit/abort |
| Đồng thời | Version guard ngăn ghi đè |
| Idempotency | Một command/event lặp không tạo hiệu ứng mới |
| Độ mới dữ liệu | Version/lag của Redis, Cassandra, Neo4j |
| Chịu lỗi | Replay sau crash, timeout, duplicate và out-of-order |
| Khôi phục | Reconciliation sửa projection sai |
| Ranh giới | Tài liệu nêu rõ nơi không có atomicity xuyên kho |
| Quan sát | Trace, backlog, dead-letter, retry và thời gian hội tụ |

**Tiêu chí đạt:** hệ thống có thể tạm thời không đồng bộ giữa các projection nhưng không vi phạm bất biến của nguồn chính; khi lỗi được sửa, các projection có đường hội tụ/đối soát rõ; không có phát biểu sai rằng annotation hay transaction cục bộ có thể rollback toàn bộ MongoDB, Redis, Cassandra và Neo4j.

## 21. Câu hỏi tự đánh giá

1. Vì sao một phương thức Java gọi bốn driver theo thứ tự không tạo ra atomicity xuyên bốn datastore?
2. Trong MongoDB, điều kiện nào khiến hai cập nhật Order và outbox thật sự cùng transaction?
3. Redis <code>MULTI/EXEC</code> khác transaction MongoDB đa document ở những giới hạn nào? Có rollback tất cả lệnh đã thực thi khi một lệnh lỗi không?
4. Vì sao Cassandra <code>BATCH</code> không thể được xem như transaction serializable xuyên nhiều hệ?
5. Neo4j rollback có hoàn tác được việc Redis đã xóa cache hoặc email đã gửi không?
6. Nếu MongoDB commit thành công rồi process crash trước khi publish event, outbox giải quyết tình huống nào?
7. Vì sao outbox vẫn có khả năng phát cùng event hai lần?
8. Khi consumer ghi receipt ở Redis và projection ở Neo4j, có thể khẳng định hai thao tác là nguyên tử không?
9. Vì sao event ID và aggregate version phục vụ hai mục tiêu khác nhau?
10. Khi event version 9 đến trước version 8, nên xử lý thế nào nếu projection là trạng thái cuối? Nếu projection là lịch sử sự kiện thì sao?
11. Vì sao saga compensation không hoàn toàn giống rollback transaction?
12. Nếu payment provider đã charge nhưng client nhận timeout, cần xử lý thế nào để tránh double charge?
13. Tại sao endpoint tổng hợp dữ liệu từ MongoDB, Redis và Neo4j có thể trả nhiều version khác nhau?
14. Khi nào cần cân nhắc thật sự một giao thức distributed commit, và những resource nào phải tham gia?
15. Vì sao không nên đặt <code>paymentClient.charge()</code> trong callback managed transaction có thể retry?
16. Làm sao kiểm thử lỗi “publish thành công nhưng relay chưa đánh dấu đã publish”?
17. Reconciliation khác retry tức thời ở mục đích gì?
18. Vì sao một cache TTL không chứng minh dữ liệu ở nguồn chính đã bị xóa hoặc chưa từng tồn tại?
19. Những metric nào giúp phát hiện projection bị kẹt nhiều giờ dù API confirm vẫn thành công?
20. Nếu một bất biến không thể chấp nhận bất kỳ trạng thái trung gian nào, nên đặt câu hỏi kiến trúc nào trước khi chọn saga?

**Kết luận:** **giao dịch cục bộ chỉ bao trùm những thay đổi thực sự thuộc resource và giao thức của nó**. Khi Java phối hợp MongoDB, Redis, Cassandra và Neo4j, các commit, timeout và lỗi diễn ra độc lập. Thay vì mặc định có một giao dịch chung, cần xác định nguồn sự thật, dùng transaction cục bộ cho bất biến, transactional outbox cho sự kiện, idempotent consumer cho xử lý lặp, saga cho quy trình nghiệp vụ nhiều bước và reconciliation cho sai khác kéo dài. Hệ thống đáng tin cậy không phải là hệ thống không bao giờ thấy trạng thái trung gian, mà là hệ thống **biết rõ trạng thái nào được phép, bảo đảm nào đã cam kết và cách phục hồi khi mọi thứ không đi theo luồng thuận lợi**.
