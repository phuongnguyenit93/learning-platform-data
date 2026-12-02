# ClientSession và điều kiện hỗ trợ giao dịch theo topology

## 1. Bài toán: một lệnh ghi thành công chưa đủ cho cả quy trình

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java học cách truy cập các mô hình NoSQL gồm document, key-value, wide-column và graph. **MongoDB** lưu document trong collection và cung cấp thao tác nguyên tử trên từng document, đồng thời hỗ trợ **multi-document transaction** khi topology và phiên bản triển khai đáp ứng điều kiện. Bài học thuộc chương **MongoDB căn bản** tập trung vào đối tượng `ClientSession` của MongoDB Java Driver, phạm vi giao dịch và những giới hạn thường bị bỏ qua khi chạy từ máy phát triển đến cluster.

Giả sử dịch vụ đặt hàng cần thực hiện ba thay đổi:

1. Giảm `available` của một sản phẩm trong collection `inventory`.
2. Tạo một document trong `orders`.
3. Tạo một sự kiện trong `outbox` để dịch vụ khác cập nhật Redis cache, Cassandra event store hoặc Neo4j graph.

Nếu mỗi thao tác được gửi thành một lệnh độc lập, tình huống mất kết nối sau bước 1 có thể để lại tồn kho đã trừ nhưng không có đơn hàng. Nếu cả ba thao tác **ở cùng một MongoDB deployment hỗ trợ transaction**, ta có thể nhóm chúng trong một giao dịch để commit hoặc abort như một đơn vị.

```mermaid
flowchart TD
    A[Java service nhận đặt hàng] --> B[ClientSession + transaction]
    B --> C[Giảm tồn kho có điều kiện]
    C --> D[Insert Order]
    D --> E[Insert Outbox event]
    E --> F{Commit thành công?}
    F -->|Có| G[Ba thay đổi trở thành một kết quả commit]
    F -->|Không| H[Abort / phân loại kết quả chưa rõ]
    G --> I[Worker phát Outbox đến kho khác]
```

**Cảnh báo:** transaction MongoDB **không** tự bao trùm Redis, Cassandra, Neo4j, HTTP payment provider hoặc message broker. Outbox là cách ghi lại ý định phát sự kiện **trong transaction MongoDB**, còn việc gửi và tiêu thụ sự kiện cần retry/idempotency riêng.

### 1.1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích `ClientSession` dùng để làm gì và nó khác một transaction đang chạy như thế nào.
- Phân biệt MongoDB **standalone**, **replica set** và **sharded cluster** về điều kiện hỗ trợ transaction.
- Dùng MongoDB Sync Java Driver để truyền session vào các lệnh và commit transaction có kiểm soát.
- Chọn read concern, write concern, read preference và quản lý session theo request.
- Phân loại các lỗi transaction, đặc biệt tình huống **commit có thể đã thành công nhưng client nhận timeout**.
- Hiểu phạm vi cấu hình Spring Data MongoDB, giới hạn hiệu năng và cách kiểm thử trên topology thật.

## 2. Các khái niệm nền tảng

### 2.1. ClientSession là logical session của client

`ClientSession` là đối tượng Java đại diện một **logical session** để driver nhóm các thao tác có ngữ cảnh phiên làm việc. MongoDB có những khả năng gắn với session như causal consistency, retryable operations và transaction. Tuy nhiên:

> **Có `ClientSession` không đồng nghĩa có transaction.** Chỉ khi bắt đầu transaction và gửi các lệnh trong session đó, những lệnh phù hợp mới thuộc cùng một giao dịch.

Một session có thể tồn tại mà chưa bắt đầu transaction:

```java
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import org.bson.Document;

try (ClientSession session = mongoClient.startSession()) {
    Document product = database.getCollection("products")
        .find(session, new Document("_id", productId))
        .first();
    // Đây là một thao tác dùng session, chưa phải multi-document transaction.
}
```

Trong ví dụ, `mongoClient`, `database` và `productId` đã được tạo trong ứng dụng. Session được đóng bằng `try-with-resources` để tránh giữ tài nguyên phiên không cần thiết. Có thể dùng session cho nhiều thao tác tuần tự, nhưng không nên chia sẻ một session cho các request độc lập hoặc cho các luồng concurrent.

### 2.2. Các thao tác cần tách bạch

| Khái niệm | Đơn vị/ý nghĩa | Khi nào dùng? |
|---|---|---|
| Atomic update một document | Một lệnh phù hợp tác động nguyên tử lên một document | Trừ tồn kho bằng filter `available >= 1` và `$inc` |
| Logical session | Ngữ cảnh của các thao tác liên quan | Causal consistency, transaction, truy vết thứ tự logic |
| Transaction | Nhóm các thao tác MongoDB được commit/abort cùng nhau theo semantics hỗ trợ | Thay đổi nhiều document/collection cần đồng bộ |
| Retryable write | Driver có thể thử lại một số lệnh theo điều kiện được hỗ trợ | Xử lý lỗi mạng ngắn hạn trên thao tác phù hợp |
| Transaction retry | Thử lại phần công việc hoặc commit theo error label | Xung đột ghi hoặc trạng thái commit chưa rõ |
| Outbox | Ghi record sự kiện cùng business mutation | Đồng bộ các hệ khác theo eventual consistency |

**Single-document atomicity vẫn rất quan trọng.** Không mở transaction nhiều document chỉ để làm một lệnh `updateOne` có điều kiện vốn đã bảo vệ được một bất biến trên một document. Transaction tăng thời gian giữ tài nguyên, chi phí phối hợp và số trường hợp cần xử lý lỗi.

### 2.3. Session không phải connection được giữ vĩnh viễn

Một MongoDB Java Driver thường dùng `MongoClient` và **connection pool** để quản lý kết nối. Logical session không nên được hiểu là “một TCP connection riêng mãi mãi”; driver quản lý lựa chọn server/kết nối theo trạng thái và từng thao tác. Transaction có những yêu cầu định tuyến/kết nối riêng do driver thực hiện.

Quy tắc ứng dụng: dùng **một `MongoClient` lâu dài được quản lý theo lifecycle**, lấy session ngắn hạn theo tác vụ, truyền session cho mọi lệnh thuộc transaction và đóng session đúng lúc. Không tạo `MongoClient` mới cho mỗi HTTP request.

## 3. Điều kiện hỗ trợ transaction phụ thuộc topology

Đây là điểm cốt lõi của bài: **cùng một đoạn Java dùng `startTransaction()` có thể chạy trên replica set nhưng thất bại trên MongoDB standalone**.

| Topology | Có hỗ trợ multi-document transaction? | Ý nghĩa thực hành |
|---|---|---|
| **Standalone `mongod`** | **Không** | Có thể dùng các lệnh atomic trên một document; không kiểm thử transaction nhiều document trên standalone |
| **Replica set** | **Có**, khi server/driver/feature compatibility phù hợp | Thích hợp cho giao dịch giữa các document/collection trong deployment; có thể chạy single-node replica set để học |
| **Sharded cluster qua `mongos`** | **Có**, với phiên bản/tính năng hỗ trợ giao dịch phân tán | Có thể có transaction xuyên shard, nhưng thêm phối hợp, giới hạn và chi phí |
| Managed MongoDB deployment | Phụ thuộc topology, phiên bản, loại dịch vụ và cấu hình thực tế | Xác nhận khả năng transaction được nhà cung cấp hỗ trợ, không suy từ tên thương mại |

Lịch sử hỗ trợ: multi-document transaction xuất hiện trên **replica set từ MongoDB 4.0** và **sharded cluster từ MongoDB 4.2**. Các giới hạn/khả năng chi tiết có thể thay đổi theo server version và Feature Compatibility Version (FCV); cần kiểm tra tài liệu khớp chính phiên bản đang vận hành.

### 3.1. Standalone khác single-node replica set

Hai môi trường đều có thể chạy **một tiến trình `mongod`**, nhưng cấu hình topology khác nhau:

```text
Standalone:
  mongod chạy không kích hoạt replica set
  -> Không hỗ trợ multi-document transaction.

Single-node replica set:
  mongod được cấu hình replSetName
  replica set đã được khởi tạo (rs.initiate)
  -> Có thể thực hành transaction với topology replica set.
```

**Single-node replica set là lựa chọn học tập, không phải thiết kế high availability.** Nó vẫn chỉ có một bản dữ liệu chính. Đừng nhầm “transaction chạy được” với “đã có khả năng chịu mất node hoặc có RPO phù hợp production”.

### 3.2. Vì sao sharded cluster phức tạp hơn?

Một transaction trên sharded cluster có thể liên quan nhiều shard. Driver gửi lệnh qua router `mongos` và hệ thống cần điều phối commit theo cơ chế của MongoDB. Chi phí và khả năng xảy ra lỗi tăng theo số shard/bản ghi và thời gian giao dịch.

Đối với dữ liệu nhiều tenant, thiết kế **shard key**, query filter và phạm vi aggregate sao cho một transaction thường có thể nhắm tới ít shard, nếu phù hợp nghiệp vụ. Nhưng:

- Không coi mọi transaction đều local chỉ vì đã dùng shard key ở một query.
- Không truy cập trực tiếp từng shard và tự nghĩ rằng Java có một transaction xuyên chúng; dùng topology kết nối được hỗ trợ, thường qua `mongos`.
- Không giả định mọi thao tác quản trị, tạo collection/index hoặc thay shard key đều được phép trong bất kỳ giao dịch nào; giới hạn phụ thuộc server version, phân vùng và thao tác.

### 3.3. Replica set và yêu cầu primary

Trong transaction MongoDB thông thường, các thao tác cần được định tuyến theo semantics **read preference primary**. Cấu hình read preference để transaction chạy qua secondary có thể không được hỗ trợ. Nếu ứng dụng đang dùng `secondaryPreferred` cho workload đọc thông thường, cần **thiết lập primary ở session/transaction hoặc luồng giao dịch** thay vì sao chép nguyên cấu hình đọc vào transaction.

MongoDB tự quản lý election và replication theo topology. Khi primary đổi trong lúc transaction, client có thể nhận transient error hoặc trạng thái commit chưa xác định; yêu cầu này sẽ được xử lý bằng transaction retry, kiểm tra operation ID và lựa chọn write concern phù hợp.

## 4. Kiểm tra topology trước khi kết luận “MongoDB hỗ trợ transaction”

Một phép kiểm tra nhanh bằng `mongosh`:

```javascript
db.adminCommand({ hello: 1 });
```

Phản hồi có thể chứa những dấu hiệu:

| Dấu hiệu `hello` | Gợi ý topology |
|---|---|
| `setName` | Kết nối đến một thành viên replica set |
| `msg: "isdbgrid"` | Kết nối qua router `mongos` của sharded cluster |
| Không có dấu hiệu replica set hoặc `mongos` | Có thể là standalone; cần kiểm tra cấu hình thực tế |

Đây là dấu hiệu chẩn đoán ban đầu, **không phải kiểm tra đủ mọi precondition**. Vẫn cần xác nhận cluster đã healthy, phiên bản server/driver hỗ trợ, quyền truy cập, FCV và cách URI phân giải host/replica set. Nếu một công cụ kết nối trực tiếp tới shard member hoặc proxy đặc biệt, việc suy luận từ một response đơn lẻ có thể thiếu ngữ cảnh.

Ví dụ chẩn đoán trong Java:

```java
import org.bson.Document;

Document hello = mongoClient
    .getDatabase("admin")
    .runCommand(new Document("hello", 1));

String replicaSetName = hello.getString("setName");
String message = hello.getString("msg");

if ("isdbgrid".equals(message)) {
    System.out.println("Connected through mongos");
} else if (replicaSetName != null) {
    System.out.println("Replica set detected");
} else {
    System.out.println("No replica set/mongos marker; inspect topology");
}
```

Ví dụ chỉ dùng thông tin topology **không nhạy cảm** để chẩn đoán; không in toàn bộ server config hoặc URI chứa mật khẩu. Nếu user role không được phép chạy command hoặc kết nối lỗi, không tự biến lỗi đó thành kết luận “standalone”.

### 4.1. Cấu hình môi trường học tập

Ví dụ lý thuyết cho MongoDB chạy local:

```bash
# Khởi động mongod có bật cơ chế replica set trong môi trường local.
mongod --dbpath /path/to/mongo-data --replSet rs0 --port 27017

# Kết nối bằng mongosh, sau đó khởi tạo nếu chưa cấu hình.
mongosh --port 27017
```

Trong phiên `mongosh`:

```javascript
rs.initiate();
rs.status();
```

Ứng dụng Java có thể kết nối bằng URI minh họa:

```text
mongodb://localhost:27017/?replicaSet=rs0
```

**Không chạy `rs.initiate()` lặp trên replica set đã được khởi tạo.** Trong môi trường Docker/Kubernetes, hostname/port được quảng bá trong replica-set configuration phải **được Java app resolve và truy cập được**. Nếu replica set quảng bá `localhost` bên trong container, một client ở container khác có thể không kết nối được dù `mongosh` chạy trong container đó hoạt động. Giải pháp là cấu hình tên host phù hợp topology và kiểm tra discovery; không “sửa” bằng cách tắt replica set rồi kỳ vọng transaction vẫn chạy.

Môi trường production còn cần authentication, TLS, secret management, monitoring, health check và backup. URI thật không nên hardcode credential hoặc bật logging ở mức làm lộ username/password.

## 5. Phạm vi và ngữ nghĩa của transaction MongoDB

Một transaction có thể chứa nhiều thao tác CRUD được hỗ trợ trên các document và collection **thuộc cùng MongoDB deployment**. Trong giới hạn được hỗ trợ, transaction có thể:

- Đọc các document liên quan rồi thực hiện các thay đổi như insert/update/delete.
- Bảo đảm các thay đổi đã nằm trong transaction được commit cùng nhau hoặc bị abort, thay vì để lộ một phần kết quả đã commit.
- Phát hiện những tranh chấp theo cơ chế transaction/storage engine, khiến một giao dịch có thể phải abort và thử lại.
- Dùng read concern và write concern ở **mức transaction** để yêu cầu ngữ nghĩa đọc/ghi phù hợp.

Nhưng transaction **không**:

- Tự ngăn tất cả lỗi nghiệp vụ nếu ứng dụng không kiểm tra điều kiện hoặc bất biến.
- Là khóa phân tán phủ toàn bộ các request và các datastore khác nhau.
- Tự deduplicate một HTTP request nếu response bị mất rồi người dùng gửi lệnh mới.
- Đảm bảo các query rất lớn hoặc transaction kéo dài vô hạn không ảnh hưởng đến tài nguyên cluster.
- Bảo đảm ứng dụng đã gửi email, thanh toán hoặc event broker đúng một lần.

### 5.1. ACID không thay thế thiết kế ràng buộc nghiệp vụ

Ví dụ hai đơn hàng cùng muốn mua sản phẩm `p-42` với tồn kho bằng 1. Một cách sai là hai request cùng đọc `available = 1`, sau đó chỉ insert hai Order khác nhau mà **không cập nhật/kiểm tra cùng một nguồn tồn kho**. Hai transaction có thể cùng chèn hai document Order riêng và không tranh chấp ghi trên tài nguyên chung.

Để ngăn bán quá tồn kho, phải giữ một **điểm điều kiện ghi**:

```javascript
db.inventory.updateOne(
  { _id: "p-42", available: { $gte: 1 } },
  { $inc: { available: -1 } }
);
```

Trong transaction, nếu điều kiện không khớp thì code cần coi đó là **không thể cấp phát**, abort cả transaction và không tạo Order. Tại mức logic, đây là bảo vệ bất biến, còn transaction là cơ chế kết hợp phép trừ tồn kho với thao tác tạo đơn.

### 5.2. Những thao tác thường cần được chuẩn bị ngoài transaction

Thực tế triển khai nên **tạo collection, index và validation rules trước** khi xử lý đơn hàng. MongoDB hỗ trợ một số thao tác tạo collection/index trong transaction ở những phiên bản và điều kiện nhất định, nhưng các giới hạn với sharded cluster, catalog changes và lock có thể khác nhau. Không dựa vào việc ứng dụng “tự tạo index ngay giữa transaction đặt hàng”.

Đối với truy vấn hỗ trợ giao dịch, cần thiết kế index phục vụ filter và update. Ví dụ:

```javascript
// Giả định mỗi sản phẩm có một _id duy nhất.
db.inventory.createIndex({ tenantId: 1, sku: 1 }, { unique: true });

// Ngăn một operation ID tạo nhiều outbox event cùng loại.
db.outbox.createIndex(
  { tenantId: 1, operationId: 1 },
  { unique: true }
);
```

Unique index cần được đánh giá theo phạm vi business key. Nếu `_id` là mã đơn không có tiền tố tenant, ứng dụng phải có quy tắc đảm bảo không trùng giữa tenant hoặc dùng khóa ghép. Không cho request gửi từ client tự chọn tenant ở query mà chưa kiểm tra quyền.

## 6. Vòng đời ClientSession và transaction trong Java

Các bước logic:

```text
1. Tạo MongoClient dùng lâu dài, kết nối topology hợp lệ.
2. startSession() để có ClientSession riêng của tác vụ.
3. Bắt đầu transaction với TransactionOptions phù hợp.
4. Thực thi mọi lệnh thuộc transaction qua cùng ClientSession.
5. Commit; nếu có lỗi, phân loại giữa abort, retry và unknown commit.
6. Đóng ClientSession bằng try-with-resources.
```

### 6.1. Phải truyền session vào **mọi** câu lệnh

Một lỗi phổ biến:

```java
try (ClientSession session = mongoClient.startSession()) {
    session.startTransaction();
    orders.insertOne(session, orderDocument); // Có transaction.
    outbox.insertOne(eventDocument);           // KHÔNG truyền session!
    session.commitTransaction();
}
```

Trong ví dụ, `outbox.insertOne(eventDocument)` là lệnh **ngoài transaction**. Nếu transaction bị abort, outbox event vẫn có thể đã được ghi, gây thông tin “đã tạo đơn” sai. Phiên bản đúng:

```java
try (ClientSession session = mongoClient.startSession()) {
    session.startTransaction();
    try {
        orders.insertOne(session, orderDocument);
        outbox.insertOne(session, eventDocument);
        session.commitTransaction();
    } catch (RuntimeException failure) {
        // Chỉ minh họa đường abort khi transaction chưa commit;
        // không dùng logic này để kết luận một commit timeout đã thất bại.
        if (session.hasActiveTransaction()) {
            session.abortTransaction();
        }
        throw failure;
    }
}
```

Đây là **ví dụ vòng đời cơ bản**, chưa cài đầy đủ chính sách retry/unknown commit. Khi `commitTransaction()` ném lỗi mạng, commit có thể đã thành công; không được tự coi gọi `abortTransaction()` sau đó là bằng chứng đã rollback. Trong production thường ưu tiên convenience API `withTransaction` và xử lý kết quả chưa chắc chắn ở mức command.

### 6.2. Không chạy đồng thời nhiều thao tác trên một session

Một `ClientSession` đại diện một ngữ cảnh transaction tuần tự. Đừng chia sẻ session giữa các thread/HTTP request, dùng `parallelStream()` để gọi hàng loạt thao tác trên cùng session hoặc chạy nhiều reactive streams đồng thời trong cùng transaction rồi kỳ vọng driver tự sắp xếp đúng.

Điều này đặc biệt cần nhớ với Java:

```java
// KHÔNG áp dụng kiểu này với cùng một ClientSession.
productIds.parallelStream().forEach(id -> {
    inventory.updateOne(session, /* filter */, /* update */);
});
```

Đoạn trên là **ví dụ phản mẫu, không phải code hoàn chỉnh để biên dịch**. Thay vào đó, thực hiện tuần tự trong cùng transaction nếu thật sự cần, hoặc tổ chức lại dữ liệu để thao tác theo aggregate/atomic update. Đừng làm transaction rất dài chỉ để cập nhật hàng nghìn document độc lập.

### 6.3. Một session có thể dùng cho nhiều transaction?

Session có thể được dùng cho các thao tác hoặc transaction **tuần tự** theo API được hỗ trợ, nhưng mỗi transaction có vòng đời bắt đầu–commit/abort riêng. Không bắt đầu transaction mới khi transaction cũ còn active. Không lưu session vào singleton repository hoặc truyền nó qua message queue: transaction là phần của tương tác driver và topology, không phải token nghiệp vụ có thể lưu lâu dài.

## 7. Ví dụ Java đầy đủ: tồn kho, đơn hàng và outbox

Giả định hệ thống có ba collection `inventory`, `orders` và `outbox` đã được tạo. `inventory` lưu:

```json
{
  "_id": "p-42",
  "tenantId": "tenant-7",
  "available": 5,
  "revision": 9
}
```

Mỗi HTTP request có một `operationId` ổn định và một `orderId` được xác định **trước khi transaction callback chạy**, tránh tạo ID mới mỗi lần driver thử lại callback.

### 7.1. Phương thức service dùng `withTransaction`

```java
import com.mongodb.ReadConcern;
import com.mongodb.ReadPreference;
import com.mongodb.TransactionOptions;
import com.mongodb.WriteConcern;
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

record PlaceOrderCommand(
    String tenantId,
    String productId,
    String orderId,
    String operationId
) {}

final class OutOfStockException extends RuntimeException {
    OutOfStockException() {
        super("Product unavailable");
    }
}

final class MongoOrderService {
    private final MongoClient client;
    private final MongoDatabase database;

    MongoOrderService(MongoClient client, MongoDatabase database) {
        this.client = client;
        this.database = database;
    }

    String placeOrder(PlaceOrderCommand command) {
        // command và quyền truy cập đã được validate bên ngoài.
        MongoCollection<Document> inventory =
            database.getCollection("inventory");
        MongoCollection<Document> orders =
            database.getCollection("orders");
        MongoCollection<Document> outbox =
            database.getCollection("outbox");

        TransactionOptions options = TransactionOptions.builder()
            .readConcern(ReadConcern.SNAPSHOT)
            .writeConcern(WriteConcern.MAJORITY)
            .readPreference(ReadPreference.primary())
            .build();

        try (ClientSession session = client.startSession()) {
            return session.withTransaction(() -> {
                UpdateResult reserved = inventory.updateOne(
                    session,
                    Filters.and(
                        Filters.eq("_id", command.productId()),
                        Filters.eq("tenantId", command.tenantId()),
                        Filters.gte("available", 1)),
                    Updates.combine(
                        Updates.inc("available", -1),
                        Updates.inc("revision", 1)));

                if (reserved.getMatchedCount() != 1) {
                    throw new OutOfStockException();
                }

                orders.insertOne(session, new Document()
                    .append("_id", command.orderId())
                    .append("tenantId", command.tenantId())
                    .append("productId", command.productId())
                    .append("status", "CREATED")
                    .append("operationId", command.operationId()));

                outbox.insertOne(session, new Document()
                    .append("_id", command.operationId())
                    .append("tenantId", command.tenantId())
                    .append("type", "OrderCreated")
                    .append("orderId", command.orderId())
                    .append("state", "NEW"));

                return command.orderId();
            }, options);
        }
    }
}
```

**Đọc ví dụ theo đúng phạm vi:**

- Mọi thao tác ghi đều truyền `session`; cả ba thay đổi thuộc transaction nếu server hỗ trợ.
- Nếu `reserved.getMatchedCount() != 1`, callback ném một lỗi nghiệp vụ; transaction không được commit một Order mới.
- `orderId`/`operationId` cố định giúp unique key phát hiện lần gửi trùng; nhưng mã trên **chưa cài đầy đủ replay HTTP response** khi duplicate hoặc commit timeout.
- Collection `orders` và `outbox` cần khóa/unique index đúng logic. Trong ví dụ `_id` phải duy nhất trên từng collection; ứng dụng cần chuẩn hóa ID có tenant scope để tránh va chạm.
- `withTransaction` có thể **gọi lại callback** khi gặp lỗi transient phù hợp; không sinh ID khác nhau, gọi thanh toán, gửi email hoặc thực hiện thao tác Redis bên trong callback.
- Nếu thao tác với một sản phẩm đang bị tranh chấp, có thể xảy ra write conflict/abort; phải đo latency và xử lý retry có giới hạn.

### 7.2. Trách nhiệm tầng API sau transaction

```text
HTTP request (tenant, operationId, payload)
    |
    v
Xác thực, kiểm tra fingerprint + idempotency
    |
    v
placeOrder() trong MongoDB transaction
    |
    +-- commit được xác nhận  --> trả orderId, ghi nhận receipt
    |
    +-- không đủ tồn kho     --> phản hồi lỗi nghiệp vụ
    |
    +-- duplicate ID/key    --> đọc operation hiện có và đối chiếu
    |
    +-- timeout/commit chưa rõ --> tra cứu theo operationId
```

Để replay kết quả nguyên vẹn qua nhiều lần retry HTTP, có thể đưa **receipt** (fingerprint, status, resource ID) vào cùng transaction thay vì chỉ outbox event, hoặc dùng business document có unique operationId đủ để tra cứu. Không lấy `MongoOrderService` trên làm hệ thống thanh toán exactly-once hoàn chỉnh.

### 7.3. Kiểm tra transaction thực sự abort

Trong test với một môi trường replica set:

1. Ghi `inventory.available = 0` cho sản phẩm.
2. Gọi `placeOrder`, kỳ vọng `OutOfStockException`.
3. Kiểm tra **không có** Order mới và **không có** Outbox event cho operation.
4. Đổi `available = 1`, gọi với operation ID mới, kỳ vọng Order và Outbox được tạo đồng thời.
5. Thử trùng `operationId` và kiểm tra unique constraint/logic replay; không để tồn kho bị trừ thêm lần nữa.

Khi câu lệnh thứ hai/ba trong transaction thất bại (ví dụ lỗi duplicate key), **lần update đầu phải được rollback**. Nếu outbox vẫn tồn tại sau khi transaction lỗi, cần kiểm tra xem có quên truyền session cho một lệnh hay không.

## 8. Read concern, write concern và read preference trong transaction

Ba cấu hình này phục vụ **ba mục đích khác nhau**:

| Cấu hình | Hỏi điều gì? | Ví dụ |
|---|---|---|
| `readConcern` | Những phiên bản dữ liệu nào được transaction phép đọc quan sát? | `SNAPSHOT` |
| `writeConcern` | Điều kiện xác nhận/độ bền ghi và commit là gì? | `MAJORITY` |
| `readPreference` | Driver định tuyến đọc đến loại thành viên nào? | `primary` trong transaction |

### 8.1. Read concern `SNAPSHOT`

`ReadConcern.SNAPSHOT` nhằm cung cấp một cách nhìn nhất quán theo snapshot cho các thao tác được hỗ trợ trong transaction. Khi kết hợp với commit write concern phù hợp (thường `majority`), bảo đảm về dữ liệu majority-committed của snapshot được xác định rõ hơn theo semantics MongoDB.

Nhưng:

- Snapshot **trong một transaction** không tự là snapshot xuyên hai HTTP request khác nhau.
- Một transaction có snapshot không tự loại bỏ tất cả **write skew** hoặc xung đột logic nếu hai writer thay đổi những document độc lập và không có constraint chung.
- Thực hiện query trên một collection, kết thúc transaction, rồi mở transaction mới có thể quan sát một trạng thái mới.
- Transaction không làm dữ liệu ở Redis/Cassandra/Neo4j có cùng snapshot với MongoDB.

### 8.2. Write concern `MAJORITY` ở mức commit

Với transaction, đặt write concern ở **transaction options**, không gắn một write concern khác cho từng lệnh bên trong rồi kỳ vọng mọi lệnh dùng mức riêng. Ví dụ:

```java
TransactionOptions options = TransactionOptions.builder()
    .readConcern(ReadConcern.SNAPSHOT)
    .writeConcern(WriteConcern.MAJORITY)
    .readPreference(ReadPreference.primary())
    .build();
```

Mức `majority` có ý nghĩa lớn đối với độ bền của commit khi replica set failover, nhưng không thay thế backup, idempotency, transaction error handling hoặc phục hồi sau thao tác xóa nhầm đã được nhân bản. Hành vi chi tiết còn liên quan topology, journaling và phiên bản.

Nếu lựa chọn `w:1` hoặc một cấu hình khác cho commit, cần đánh giá rõ rủi ro sau failover/rollback, không chỉ thấy độ trễ thấp hơn rồi coi mọi kết quả đã được xác nhận là bất biến.

### 8.3. Causal consistency của session không phải transaction

Một logical session có thể hỗ trợ **causally consistent operations** khi cấu hình/thực thi đáp ứng điều kiện, hữu ích cho một số bảo đảm thứ tự như read-your-writes. Với MongoDB, các bảo đảm nhân quả thường cần kết hợp read concern `majority` và write concern `majority` theo semantics được tài liệu hóa.

Điều đó khác với snapshot isolation: **causal consistency không đóng băng cả tập dữ liệu** và không tự biến các thao tác lẻ thành một multi-document transaction. Chọn kỹ yêu cầu: chỉ cần nhìn thấy lần ghi trước, cần đọc nhất quán trong một transaction, hay cần phục hồi qua crash/region failure.

## 9. Lỗi transaction và retry: không xử lý như một lỗi CRUD bình thường

Trong hệ phân tán, một exception khi thực hiện transaction có thể xuất phát từ:

- **Lỗi nghiệp vụ xác định:** không đủ tồn kho, ID đã tồn tại, dữ liệu vi phạm constraint.
- **Tranh chấp dữ liệu:** write conflict hoặc transaction phải abort vì snapshot không còn phù hợp với một số thao tác ghi.
- **Lỗi hạ tầng tạm thời:** network reset, primary step-down, election, lựa chọn server thất bại.
- **Commit không xác định kết quả:** server có thể đã commit nhưng response hoặc ACK bị mất.
- **Lỗi cấu hình/topology:** standalone, không đủ quyền, transaction option không được hỗ trợ, cluster không sẵn sàng.

Mỗi loại yêu cầu chính sách khác nhau. **Không viết `catch (Exception e) { retry(); }` cho mọi trường hợp.**

### 9.1. Hai error label đặc biệt

MongoDB Driver có cơ chế **error labels** để hỗ trợ transaction error handling. Hai nhãn cần nhận diện:

| Error label | Ý nghĩa ở mức khái niệm | Hướng xử lý |
|---|---|---|
| `TransientTransactionError` | Có lỗi transient trong quá trình transaction, giao dịch có thể cần thực hiện lại | Thử lại **toàn transaction** nếu idempotency/side effects/timeout budget cho phép |
| `UnknownTransactionCommitResult` | Kết quả của thao tác commit chưa rõ | Thử lại **commit của cùng transaction** theo protocol driver hoặc đối chiếu bằng operation ID; không tự chạy một lệnh nghiệp vụ mới |

**Điểm phân biệt cốt lõi:** retry toàn bộ callback và retry commit là **hai thao tác khác nhau**. Nếu commit thành công nhưng mất response, chạy lại callback như một yêu cầu tạo đơn hoàn toàn mới có thể tạo tác dụng kép nếu business identity không ổn định.

Ví dụ đọc label của một ngoại lệ:

```java
import com.mongodb.MongoException;

void inspectTransactionFailure(MongoException error) {
    if (error.hasErrorLabel("UnknownTransactionCommitResult")) {
        // Không kết luận giao dịch đã abort.
        // Theo cơ chế driver, retry commit hoặc tra operation ID.
    } else if (error.hasErrorLabel("TransientTransactionError")) {
        // Cân nhắc retry toàn transaction theo giới hạn đã định.
    } else {
        // Phân loại lỗi nghiệp vụ, quyền, schema hoặc lỗi hệ thống khác.
    }
}
```

Nhãn lỗi là một **tín hiệu để phân loại**, không có nghĩa cứ gắn nhãn nào cũng được phép retry không giới hạn. Cần theo tài liệu driver/server khớp phiên bản và xử lý đúng loại exception trong stack Java của ứng dụng.

### 9.2. Convenience API `withTransaction` làm gì?

Trong Sync Java Driver, `ClientSession.withTransaction(...)` hỗ trợ vòng đời transaction và xử lý một số lỗi transient/unknown commit theo protocol của driver. Nó giúp tránh tự viết sai các vòng retry phức tạp, nhưng **callback có thể chạy nhiều lần**.

Do đó, callback phải:

1. Chỉ thực hiện các lệnh MongoDB phù hợp trong **cùng session**.
2. Không tạo side effect bên ngoài như gửi email, gọi HTTP thanh toán hoặc cập nhật Redis.
3. Giữ business ID/operation ID **ổn định** qua mọi lần callback được thử lại.
4. Ném lỗi để abort khi bất biến nghiệp vụ không đạt; không nuốt exception rồi trả thành công.
5. Tránh đọc một nguồn không ổn định ở ngoài transaction rồi giả định dữ liệu đó nằm cùng snapshot.

Một lưu ý quan trọng: `withTransaction` **không** biến callback bất kỳ thành idempotent end-to-end. Nếu callback tạo một timestamp/ID mới mỗi lần gọi, phản hồi HTTP sau cùng có thể không tương ứng với ID đã dùng ở một tác dụng phụ trước đó. Tạo command identity và dữ liệu cần giữ ổn định trước khi vào callback.

### 9.3. Manual transaction khi cần kiểm soát riêng

Có những tình huống cần dùng `startTransaction`, `commitTransaction` và `abortTransaction` trực tiếp, ví dụ framework xây một transaction abstraction. Khi đó:

```text
BEGIN
  Chạy các lệnh trong session.
  Nếu có lỗi pre-commit -> abort theo semantics hỗ trợ.
  Nếu có TransientTransactionError -> retry toàn transaction có giới hạn.
  Nếu commit có UnknownTransactionCommitResult ->
      retry commit đúng protocol, không tự coi transaction thất bại.
  Nếu commit được xác nhận -> trả kết quả.
END
```

Đừng cố tự khôi phục một transaction đã mất session hoặc đã bị hủy bằng cách gửi lại lệnh commit từ một session mới bất kỳ. Commit retry phải tuân theo nhận dạng transaction và session của driver; nếu session cũ không còn khả dụng, dùng **operation ID/receipt** để kiểm tra tác dụng đã xảy ra.

### 9.4. Timeout và write concern không phải “bằng chứng chưa ghi”

Giả sử:

```text
T1  Java gửi commitTransaction().
T2  MongoDB primary chấp nhận commit.
T3  Phản hồi bị mất do network reset.
T4  Java nhận timeout.
```

Tại T4, lệnh có thể đã được commit. **Không** mở session mới, tạo `orderId` mới và chạy lại toàn bộ quy trình như thể đơn chưa từng được tạo. Thiết kế đúng:

- Giữ một `operationId` ổn định cho lệnh nghiệp vụ.
- Có unique key hoặc receipt phù hợp trong MongoDB.
- Khi kết quả commit không rõ, tra cứu theo operation ID với chính sách đọc nhất quán thích hợp.
- Nếu không thấy dữ liệu, không vội kết luận thất bại nếu môi trường có failover/replica lag; áp dụng quy trình retry/reconciliation và thời hạn rõ ràng.

Transaction là **cơ chế nguyên tử trong database**, còn idempotency key là cách nhận diện **một ý định nghiệp vụ qua nhiều lần HTTP gọi lại**. Hai cơ chế bổ sung nhau.

### 9.5. Retry budget, backoff và lỗi không nên retry

Một chính sách thực tế cần tổng thời gian xử lý, số lần thử và giới hạn tài nguyên. Có thể dùng retry có backoff/jitter ở tầng thích hợp khi lỗi được phân loại transient, nhưng không retry vô hạn:

| Tình huống | Có nên retry transaction? | Lý do |
|---|---|---|
| `TransientTransactionError` | Có thể, theo protocol và budget | Xung đột/điều kiện tạm thời |
| `UnknownTransactionCommitResult` | Retry commit hoặc xác minh outcome | Không biết commit có thành công không |
| Không đủ tồn kho | Không cùng lệnh một cách mù quáng | Lỗi nghiệp vụ; cần thay đổi điều kiện/yêu cầu |
| Duplicate key của `operationId` | Không tạo orderId mới để vượt qua | Có thể request đã thực hiện trước |
| Standalone không hỗ trợ transaction | Không | Phải sửa topology/cấu hình |
| Permission denied | Không | Cần quyền hợp lệ, không phải retry |
| Lỗi schema/validation | Không | Đầu vào hoặc code phải sửa |
| Quá giới hạn transaction/dung lượng cache | Không retry vô hạn | Cần giảm scope hoặc thiết kế lại transaction |

Nếu thao tác nhiều bước có thể mất hàng phút, thay vì kéo dài transaction đến khi user chờ hết HTTP timeout, nên tách thành command có ID và workflow bất đồng bộ.

## 10. Spring Data MongoDB và `@Transactional`

Spring Data MongoDB cung cấp abstraction để dùng transaction, nhưng **không làm mất yêu cầu topology**. Một ứng dụng chạy bằng `MongoTemplate` hoặc repository vẫn không thể thực hiện MongoDB multi-document transaction trên standalone chỉ vì đã thêm `@Transactional`.

### 10.1. Cấu hình transaction manager (imperative/synchronous)

Ví dụ Spring Boot sử dụng MongoDB driver synchronous:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.MongoDatabaseFactory;
import org.springframework.data.mongodb.MongoTransactionManager;

@Configuration
class MongoTransactionConfiguration {

    @Bean
    MongoTransactionManager mongoTransactionManager(
            MongoDatabaseFactory factory) {
        return new MongoTransactionManager(factory);
    }
}
```

Khi transaction manager được chọn, Spring Data có thể gắn `ClientSession` với transaction context để các thao tác `MongoTemplate` tham gia cùng transaction. Phải chắc chắn các repository/template sử dụng **cùng MongoDB transaction manager và MongoDB deployment**.

Ví dụ service:

```java
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class SpringOrderService {
    private final MongoTemplate template;

    SpringOrderService(MongoTemplate template) {
        this.template = template;
    }

    @Transactional(transactionManager = "mongoTransactionManager")
    public String place(String tenantId, String productId,
                        String orderId, String operationId) {
        Query filter = Query.query(
            Criteria.where("_id").is(productId)
                .and("tenantId").is(tenantId)
                .and("available").gte(1));
        UpdateResult stock = template.updateFirst(
            filter, new Update().inc("available", -1),
            "inventory");

        if (stock.getMatchedCount() != 1) {
            throw new OutOfStockException();
        }

        template.insert(new Document("_id", orderId)
            .append("tenantId", tenantId)
            .append("status", "CREATED"), "orders");

        template.insert(new Document("_id", operationId)
            .append("orderId", orderId)
            .append("type", "OrderCreated"), "outbox");

        return orderId;
    }
}
```

Ví dụ giả định `MongoTransactionManager` đã được khai báo, method `place` được gọi qua Spring-managed proxy, các collection/index tồn tại và code xử lý duplicate/timeout ở lớp ngoài. `OutOfStockException` là runtime exception đã được định nghĩa ở phần ví dụ Java trước; Spring transaction mặc định rollback khi runtime exception được ném qua boundary.

### 10.2. Các bẫy khi dùng Spring transaction

- **Self-invocation:** một method trong cùng bean tự gọi method gắn `@Transactional` có thể không đi qua proxy theo cơ chế Spring proxy mặc định; transaction có thể không được kích hoạt như mong muốn.
- **Sai transaction manager:** nếu có nhiều datasource/manager, phải chỉ rõ manager cho MongoDB, không dùng nhầm manager của JDBC.
- **Trộn driver trực tiếp với template:** nếu dùng `MongoClient` raw mà không truyền session đang được Spring transaction quản lý, thao tác đó có thể đứng ngoài transaction.
- **Swallow exception:** bắt lỗi rồi trả kết quả bình thường có thể làm transaction được commit với trạng thái nghiệp vụ chưa đầy đủ.
- **Rollback rules:** lỗi checked exception và custom rollback policy có thể không được xử lý giống runtime exception; xác định `rollbackFor` nếu thật sự cần.
- **Async/thread boundary:** logic trên thread khác không mặc nhiên thừa hưởng transaction context imperative của thread hiện tại.
- **Truy vấn qua kho khác:** `@Transactional` của MongoDB không tự đồng bộ commit với Redis, Cassandra hoặc Neo4j.

Với code có outbox, ghi record sự kiện qua **cùng template/database/transaction** rồi để publisher chạy **sau commit** bằng một worker riêng. Đừng gửi event đến message broker ngay trong method và kỳ vọng broker tự rollback khi MongoDB abort.

### 10.3. Reactive MongoDB dùng transaction context khác

Ứng dụng Reactive MongoDB có thể dùng `ReactiveMongoTransactionManager` với `ReactiveMongoDatabaseFactory`. Transaction/session được truyền qua **Reactor context** của reactive pipeline, khác với binding thread-local của mô hình imperative.

Một cấu hình khái niệm:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.ReactiveMongoDatabaseFactory;
import org.springframework.data.mongodb.ReactiveMongoTransactionManager;

@Configuration
class ReactiveMongoTxConfiguration {
    @Bean
    ReactiveMongoTransactionManager reactiveMongoTransactionManager(
            ReactiveMongoDatabaseFactory factory) {
        return new ReactiveMongoTransactionManager(factory);
    }
}
```

Nếu dùng reactive stack:

- Không tự gọi `subscribe()` trong giữa business pipeline rồi kỳ vọng các thao tác ngoài luồng đó tham gia cùng transaction.
- Không trộn mã blocking/sync một cách tùy tiện với reactive session.
- Không chạy song song nhiều database operations trong cùng MongoDB transaction/session khi driver không hỗ trợ.
- Kiểm tra method có được subscribe trong transaction boundary hay không; tạo publisher nhưng không subscribe chưa thực thi thao tác.

**Chọn một mô hình thực thi nhất quán** theo framework/driver, kiểm thử trên replica set và xác nhận transaction commit/abort bằng trạng thái database thật.

## 11. Đánh đổi hiệu năng và giới hạn vận hành

Transaction nhiều document giúp biểu diễn một bất biến nhưng **không miễn phí**. Các tác động có thể gồm:

- Giữ snapshot/tài nguyên lâu hơn, làm tăng áp lực memory/cache và thời gian xử lý dữ liệu.
- Tăng nguy cơ write conflict khi nhiều request sửa cùng document nóng.
- Giữ hoặc phải chờ lock trong một số thao tác, khiến tail latency tăng.
- Tăng chi phí điều phối khi transaction trải nhiều shard trong sharded cluster.
- Tăng dữ liệu transaction cần ghi, replicate hoặc commit, đặc biệt khi thay đổi nhiều document.
- Tạo trạng thái chưa rõ sau failover/timeout, khiến ứng dụng phải tra cứu và retry.

### 11.1. Transaction nên ngắn và có giới hạn

MongoDB có các tham số/giới hạn liên quan **thời gian sống transaction** (ví dụ `transactionLifetimeLimitSeconds`), dung lượng cần thiết, thao tác được hỗ trợ và hành vi transaction quá lớn. Giá trị mặc định/các giới hạn chi tiết có thể thay đổi theo server version, topology và dịch vụ quản lý; không hardcode kỳ vọng “transaction có thể chạy nhiều phút”.

Quy tắc triển khai:

1. Tính toán/validate không cần database nên thực hiện **trước** transaction khi an toàn.
2. Transaction chỉ chứa những thao tác cần atomicity, không gọi HTTP ngoài, không chờ người dùng xác nhận.
3. Filter/index phải đủ tốt để không biến transaction thành một full scan dài.
4. Giảm số document/collection/shard tham gia khi phù hợp thiết kế domain.
5. Đo contention, latency và kết quả retry ở tải thật; không chỉ chạy happy path.

### 11.2. Khi nào nên tránh multi-document transaction?

| Nhu cầu | Phương án cân nhắc |
|---|---|
| Trừ một số lượng có điều kiện trên một document | Một `updateOne` atomic với `$inc` và filter |
| Thêm event log không cần đồng bộ với nhiều aggregate | Lệnh insert có unique operation ID |
| Ghi lại một aggregate document có nhiều trường | Thiết kế aggregate và update trên một document |
| Đồng bộ cache/read model ngoài MongoDB | Outbox + idempotent consumer; transaction MongoDB chỉ chứa nguồn và outbox |
| Quy trình nhiều phút/chờ thanh toán ngoài | Command state machine/Saga/workflow có compensation |
| Sửa nhiều tenant không liên quan | Cân nhắc batch có kiểm soát thay vì một transaction khổng lồ |

Đây là các hướng thiết kế, không phải quy tắc tránh transaction bằng mọi giá. Nếu một bất biến thực sự cần nhiều document cùng commit, transaction là công cụ phù hợp khi phạm vi và topology cho phép.

## 12. Checklist topology: từ local đến production

Cùng một ứng dụng Java có thể cần điều chỉnh cấu hình khi chuyển môi trường:

| Hạng mục | Local thử nghiệm | Replica set production | Sharded cluster |
|---|---|---|---|
| MongoDB topology | Nên dùng single-node replica set nếu cần test transaction | Replica set nhiều member đủ điều kiện bầu primary | Kết nối qua `mongos` hoặc endpoint router được hỗ trợ |
| URI | Có `replicaSet=rs0` và host phù hợp | Seed list/discovery, TLS/auth, replicaSet name thích hợp | URI router/discovery theo deployment |
| Quyền | Role được cấp trên các collection thao tác | Nguyên tắc quyền tối thiểu, secret rotation | Quyền trên namespace/shard data liên quan |
| Write concern | Kiểm tra tính năng và hành vi logic | Chọn mức xác nhận phù hợp SLA | Đánh giá commit xuyên shard và topology |
| Read concern | Thử `SNAPSHOT` và đọc sau commit | Chọn theo mức nhất quán cần thiết | Kiểm tra hỗ trợ và chi phí distributed transaction |
| Index/filter | Dữ liệu test nhỏ, cần index đại diện | Theo tenant, aggregate và điều kiện update | Xem shard key targeting và phạm vi các shard |
| Retry | Test timeout/transient error | Kiểm tra primary step-down, conflict, unknown commit | Kiểm tra lỗi router/shard và commit phối hợp |
| Backup/monitoring | Khởi tạo lại được dữ liệu mẫu | Backup, failover drill, RPO/RTO | Backup và khôi phục nhất quán với cluster lớn |

**Không chỉ kiểm tra `rs.status()` rồi khẳng định hệ thống đã production-ready.** Một replica set có thể ở trạng thái đủ chạy transaction nhưng thiếu TLS, có key quảng bá sai DNS, tài khoản có quyền quá rộng, backup chưa thử restore hoặc connection pool không đáp ứng concurrency.

### 12.1. URI và discovery có thể gây lỗi “trông như transaction lỗi”

Một số tình huống phổ biến:

- Replica set dùng hostname `mongo-1` trong Docker network nhưng Java chạy ngoài Docker chỉ biết `localhost`.
- Java client kết nối một endpoint trả về danh sách các member mà client không resolve được.
- TLS certificate hostname không khớp host mà driver discovery nhận.
- Replica-set name trong URI không khớp topology thực tế.
- Cluster đang bầu lại primary hoặc primary chưa sẵn sàng.
- URI/config cố định read preference khác primary cho luồng transaction.
- Driver version, MongoDB Server version hoặc FCV không tương thích với tính năng mong muốn.

Cần phân biệt **server selection timeout**, **authentication failure**, **unsupported transaction** và **business write conflict**. Cùng biểu hiện “đơn hàng không tạo được” ở API, nhưng cách sửa hoàn toàn khác.

### 12.2. Kiểm tra sức khỏe replica set

Trong `mongosh` ở môi trường được cấp quyền:

```javascript
rs.status();
db.adminCommand({ hello: 1 });
```

Những dữ liệu cần quan sát là member nào là primary, secondary có bắt kịp không, cluster đang election hay không, và driver có khám phá đúng các host không. Không chia sẻ output thô có thông tin nhạy cảm vào hệ thống log công khai.

Trên sharded cluster, kiểm tra router, shard health và topology qua công cụ vận hành phù hợp; không chạy các lệnh quản trị replica set trên router rồi giả định kết quả giống một `mongod` member.

## 13. Xử lý lỗi theo triệu chứng

| Triệu chứng | Khả năng cần kiểm tra | Cách xử lý |
|---|---|---|
| Báo transaction number/transaction unsupported | Đang dùng standalone, retryable writes hoặc transaction bị gửi đến endpoint không hỗ trợ | Kiểm tra `hello`, URI, replica set/sharded topology và version; không cố retry vô hạn |
| Không tìm thấy primary | Election, DNS/network/TLS, topology không healthy | Kiểm tra routing và server selection; chờ/retry transient có giới hạn |
| `MongoCommandException` liên quan permission | Role thiếu quyền trên collection/database | Cấp quyền tối thiểu phù hợp, không ghi đè lỗi thành 409 |
| `WriteConflict`/transient error | Nhiều transaction tranh chấp hoặc trạng thái snapshot | Retry theo error label và budget, đo contention |
| Transaction vượt thời gian/giới hạn | Code giữ transaction quá lâu hoặc đổi quá nhiều dữ liệu | Giảm scope, tối ưu query/index, chuyển workflow phù hợp |
| Duplicate key ở `orders`/`outbox` | Operation ID đã dùng hoặc dữ liệu không hợp lệ | Tra receipt/resource theo cùng scope và fingerprint; không tự sinh ID mới |
| Commit timeout | Outcome chưa chắc chắn | Dùng protocol commit retry/operation ID; tránh lệnh tạo mới |
| Outbox vẫn được ghi khi Order bị abort | Có thao tác không truyền session hoặc sai transaction manager | Rà soát mọi lệnh trong transaction và test rollback |
| `@Transactional` không rollback | Tự gọi method qua `this`, sai manager, swallow exception hoặc rollback rule | Kiểm tra Spring proxy/transaction boundary và exception |
| Chạy local được, production chậm | Distributed/sharded transaction, index, network latency hoặc hot document | Kiểm tra shard targeting, plan, metrics, giới hạn phạm vi giao dịch |

### 13.1. Phân loại lỗi trước khi quyết định phản hồi HTTP

Đối với API đặt hàng:

```text
OUT_OF_STOCK       -> 409 hoặc domain code tương đương.
DUPLICATE_REQUEST  -> replay response đã lưu của cùng operation.
INVALID_INPUT      -> 400; sửa request.
PERMISSION_DENIED   -> 403; không retry tự động.
TRANSIENT_DB_ERROR  -> retry nội bộ có giới hạn hoặc 503 khi hết budget.
UNKNOWN_COMMIT     -> kiểm tra operationId, có thể trả pending/status lookup.
```

Không lộ stack trace, MongoDB connection URI chứa credential, document nhạy cảm hoặc thông tin topology nội bộ trong lỗi HTTP. Vẫn phải giữ correlation ID, operation ID và error category trong observability để xử lý sự cố.

## 14. Giao dịch MongoDB và kiến trúc nhiều kho NoSQL

Dịch vụ trong module này có thể dùng MongoDB, Redis, Cassandra và Neo4j cho các read/write model khác nhau. Transaction MongoDB chỉ bảo vệ dữ liệu **nằm trong cùng MongoDB deployment theo phạm vi hỗ trợ**, không mở rộng tới các kho khác.

Ví dụ luồng đúng về ranh giới:

```mermaid
flowchart LR
    A[HTTP tạo đơn] --> B[Java + MongoDB transaction]
    B --> C[(MongoDB: order, inventory, outbox)]
    C --> D[Outbox relay]
    D --> E[Broker]
    E --> F[Redis: update/invalidate cache]
    E --> G[Cassandra: event read model]
    E --> H[Neo4j: graph projection]
```

Những yêu cầu bổ sung:

1. **Outbox nằm trong transaction MongoDB** cùng mutation nghiệp vụ, bảo đảm event không xuất hiện khi transaction abort.
2. **Publisher có thể phát lại sự kiện.** Nó thường chạy sau commit và không có cách đơn giản để commit broker với MongoDB như một transaction local; consumer phải chống trùng.
3. **Redis/Cassandra/Neo4j có cơ chế ghi riêng.** Mỗi consumer cần event ID, revision hoặc idempotency theo khả năng của kho.
4. **Dữ liệu dẫn xuất có thể trễ.** UI có thể thấy Order đã tồn tại nhưng cache/graph chưa cập nhật; API phải có hợp đồng về độ mới.
5. **Cần reconciliation.** Nếu consumer bỏ lỡ event, có đường dựng lại projection từ nguồn có thẩm quyền.

### 14.1. Anti-pattern: transaction đang mở rồi gọi dịch vụ ngoài

```text
BEGIN MONGODB TRANSACTION
  UPDATE inventory
  INSERT order
  HTTP call payment provider     <-- Có thể mất vài giây hoặc timeout
  PUBLISH to message broker      <-- Không rollback theo MongoDB
COMMIT MONGODB TRANSACTION
```

Nếu payment provider đã trừ tiền nhưng transaction MongoDB abort, tiền không tự hoàn về. Nếu driver retry callback, request thanh toán có thể chạy lại. Hơn nữa, giữ transaction trong lúc đợi HTTP tăng nguy cơ timeout, write conflict và tài nguyên bị giữ.

Giải pháp phù hợp hơn là ghi **command/state/outbox** trong transaction MongoDB rồi điều phối thanh toán/sự kiện ở workflow sau commit, với payment attempt ID ổn định, idempotent consumer và cơ chế bù trừ nếu cần.

### 14.2. Tại sao transaction không thay idempotency?

Giả sử lần HTTP đầu transaction đã commit Order O1 và trả response bị mất. Client gửi lại request, code sinh O2 rồi mở **transaction mới**. Hai transaction đều có thể thành công nếu không có unique business key/operation ID và kiểm tra ràng buộc.

Vì vậy, cần thêm:

- Idempotency key do caller giữ nguyên khi retry.
- Fingerprint của yêu cầu, scope theo tenant/operation.
- Receipt hoặc unique ID của resource/event được ghi trong transaction.
- Logic replay cùng kết quả khi thấy cùng key và cùng fingerprint.
- Chính sách xử lý commit không rõ để không tạo operation mới.

**Transaction = atomicity của một lần commit. Idempotency = một ý định nghiệp vụ không được thực thi thêm lần nữa khi request/message bị lặp.**

## 15. Kiểm thử transaction trên topology phù hợp

Các bài test không nên chạy tất cả trên standalone rồi kết luận transaction không quan trọng. Nên có môi trường integration test **replica set** và, nếu hệ thống production có shard, thêm các tình huống đánh giá trong **sharded cluster** tương thích.

### 15.1. Ma trận kiểm thử kỹ thuật

| Ca kiểm thử | Môi trường | Kỳ vọng |
|---|---|---|
| Bắt đầu transaction rồi ghi nhiều collection | Standalone | Thao tác transaction không được hỗ trợ; phân loại lỗi cấu hình |
| Ghi Order + Outbox và commit | Replica set | Hai document cùng xuất hiện sau commit |
| Ném lỗi sau insert Order nhưng trước Outbox | Replica set | Không còn Order của transaction bị abort |
| Quên truyền session cho Outbox | Replica set | Test phát hiện Outbox có thể tồn tại dù transaction bị abort |
| Hai transaction cùng trừ một đơn vị tồn kho cuối | Replica set | Không cùng được chấp nhận hai Order; bất biến tồn kho không âm |
| Unique operation ID được gửi hai lần | Replica set | Chỉ một business operation; request lặp được phân loại/replay |
| Primary step-down trong transaction | Replica set nhiều member | Driver/application xử lý transient failure, retry an toàn |
| Network cut sau khi gửi commit | Replica set/cluster test | Không tự sinh operation mới; kiểm tra unknown commit |
| Transaction chạm nhiều shard | Sharded cluster | Quan sát chi phí và hành vi commit/retry theo topology |
| Transaction kéo dài vượt giới hạn | Môi trường test | Bị abort/timeout theo cấu hình; không giữ dữ liệu commit một phần |
| Concurrent operations dùng chung session | Code review/test tiêu cực | Không dùng mô hình chia sẻ session không được hỗ trợ |
| @Transactional sai manager hoặc self-invocation | Spring Data integration test | Phát hiện transaction không được áp dụng đúng |

### 15.2. Test logic mất response sau commit

Một test có thể mô phỏng:

```text
Lần 1:
  requestId=R42, orderId=O42
  MongoDB commit Order + Outbox + Receipt thành công
  HTTP response bị chặn, client nhận timeout

Lần 2:
  client gửi lại requestId=R42, cùng fingerprint
  service đọc Receipt/Order đã được commit
  trả đúng O42, không trừ tồn kho thêm

Assertions:
  count(Order theo R42) = 1
  count(Outbox theo R42) = 1
  available bị giảm đúng 1
```

**Không chỉ kiểm tra HTTP 200/201**: việc có hai Order khác nhau nhưng cả hai lần request đều trả “success” là lỗi nghiêm trọng. Phải kiểm tra bản ghi và các bất biến trong database.

### 15.3. Nên quan sát metrics gì?

- Tỷ lệ transaction commit, abort, retry và transaction duration.
- Phân bố p50/p95/p99 của thao tác đặt hàng có transaction.
- Write conflicts, duplicate keys, server-selection timeout, primary election.
- Số lần gặp `TransientTransactionError` và `UnknownTransactionCommitResult`.
- Connection pool waiting time, số lệnh MongoDB trong mỗi transaction.
- Số document/collection/shard tham gia, query index effectiveness.
- Outbox backlog, tốc độ publish/replay và độ trễ projection sang Redis/Cassandra/Neo4j.

Không gắn raw request ID hoặc toàn bộ query payload làm metric label vì cardinality cao và nguy cơ lộ dữ liệu. Dùng route/operation name, error code đã allowlist và trace ID theo chính sách lưu log.

## 16. Những nhận định sai cần tránh

| Nhận định | Vì sao sai? | Cách hiểu đúng |
|---|---|---|
| “Có `ClientSession` nghĩa là có transaction” | Session có thể chỉ chứa các thao tác không transactional | Transaction phải được bắt đầu và lệnh phải tham gia session đó |
| “Standalone MongoDB hỗ trợ multi-document transaction vì driver có API” | API Java không thay đổi topology server | Cần replica set hoặc sharded cluster được hỗ trợ |
| “Một node thì chắc chắn không chạy transaction” | Single-node replica set khác standalone | Cấu hình replica set vẫn là điều kiện quan trọng |
| “Transaction chỉ cần truyền session cho lệnh đầu” | Lệnh không truyền session đứng ngoài giao dịch | Mọi lệnh phải dùng đúng session hoặc cùng Spring transaction context |
| “`withTransaction` chạy callback đúng một lần” | Driver có thể retry callback khi transient failure | Callback tránh side effect ngoài DB và giữ ID ổn định |
| “Timeout commit nghĩa là đã rollback” | Server có thể đã commit nhưng client mất response | Xử lý unknown result và đối chiếu operation ID |
| “`MAJORITY` nghĩa là không thể mất dữ liệu trong mọi sự cố” | ACK phụ thuộc fault model và không thay backup | Kết hợp write concern, journaling, replica và DR |
| “Read concern SNAPSHOT đóng băng dữ liệu giữa mọi HTTP request” | Snapshot giới hạn trong phạm vi transaction | Muốn snapshot dài hạn cần thiết kế riêng |
| “`@Transactional` luôn áp dụng cho mọi repository” | Transaction manager, proxy/context và datasource khác nhau | Kiểm tra MongoTransactionManager và boundary |
| “Sharded transaction có chi phí như một lệnh đơn” | Có phối hợp qua shard và giới hạn vận hành | Thu hẹp scope, tối ưu shard targeting |
| “Transaction MongoDB rollback luôn Redis/Neo4j” | Chúng là các hệ lưu trữ khác nhau | Outbox/workflow/idempotency và reconciliation |
| “MongoDB transaction ngăn mọi lost update/write skew” | Logic nghiệp vụ và constraint vẫn cần được thực thi | Bảo vệ bất biến bằng conditional update/unique key |

## 17. Bài tập thực hành

### Bài tập 1 — Nhận diện topology

Bạn có ba môi trường:

```text
Environment A: mongod chạy không có replSetName
Environment B: mongod --replSet rs0, rs.initiate() hoàn tất
Environment C: ứng dụng kết nối một sharded cluster qua mongos
```

1. Môi trường nào có thể chạy multi-document transaction theo khả năng MongoDB được hỗ trợ?
2. Vì sao A và B có thể đều chỉ có một process nhưng kết quả khác nhau?
3. Dùng `hello` để tìm các dấu hiệu `setName` hoặc `isdbgrid`.
4. Nếu Java ở container khác không kết nối được member của B, hãy mô tả vấn đề hostname/discovery và cách xử lý.
5. Nếu C có nhiều shard, cần kiểm tra chi phí và điều kiện thao tác nào trước khi production?

### Bài tập 2 — Một transaction Java

Tạo một service có hai collection:

```text
inventory(_id, tenantId, available)
orders(_id, tenantId, productId, operationId)
```

Yêu cầu:

1. Với cùng `ClientSession`, giảm `available` khi `available >= 1` rồi insert Order.
2. Dùng `TransactionOptions` với `SNAPSHOT`, `MAJORITY` và `primary`.
3. Nếu không đủ hàng, ném một exception để transaction abort.
4. Chứng minh qua integration test rằng Order không xuất hiện khi phép trừ tồn kho bị từ chối.
5. Cố tình bỏ tham số session khỏi lệnh insert, quan sát vì sao rollback có thể để lại trạng thái sai.

### Bài tập 3 — Primary failover và idempotency

Giả sử client gửi `operationId=R42`, transaction commit nhưng response bị mất do election:

1. Vì sao không được sinh `orderId` mới rồi chạy lại như một yêu cầu khác?
2. Khác biệt giữa `TransientTransactionError` và `UnknownTransactionCommitResult`?
3. Thiết kế unique index hoặc receipt để retry HTTP vẫn trả cùng `orderId`.
4. Viết timeline có một commit được chấp nhận nhưng client nhận timeout.
5. Cần đo và giới hạn retry thế nào để tránh request treo vô hạn?

### Bài tập 4 — Spring Data MongoDB

1. Khai báo một `MongoTransactionManager` từ `MongoDatabaseFactory`.
2. Viết method `@Transactional` thay đổi hai collection bằng `MongoTemplate`.
3. Kiểm tra self-invocation và các trường hợp sai transaction manager.
4. Nêu khác biệt giữa imperative và reactive transaction context.
5. Giải thích vì sao `@Transactional` trên service không thể rollback email đã gửi hoặc Redis cache đã cập nhật.

### Bài tập 5 — Thiết kế nhiều kho

Ứng dụng Java lưu order ở MongoDB, Redis cache trạng thái, Cassandra lưu audit event và Neo4j chứa quan hệ người dùng–đơn hàng.

1. Xác định hệ nào là nguồn có thẩm quyền cho Order.
2. Thiết kế transaction MongoDB ghi Order, inventory và Outbox.
3. Nêu idempotency key riêng cho request HTTP và event consumer.
4. Nếu Outbox publisher gửi lại cùng message, consumer Redis/Cassandra/Neo4j phải xử lý thế nào?
5. Nếu MongoDB được restore về một mốc cũ hơn projection, cần reconciliation như thế nào?

### Câu hỏi tự kiểm tra

1. `ClientSession` khác `ClientSession.startTransaction()` ở điểm nào?
2. Vì sao MongoDB standalone không hỗ trợ multi-document transaction dù vẫn có atomic update một document?
3. Khi nào single-node replica set hữu ích, và vì sao nó không tạo high availability?
4. Tại sao cần dùng `mongos` và quan tâm shard key khi thực hiện transaction trong sharded cluster?
5. Nếu một lệnh `insertOne` quên truyền session, nó có được rollback cùng transaction không?
6. Vì sao không nên dùng cùng một `ClientSession` cho nhiều request/luồng concurrent?
7. `ReadConcern.SNAPSHOT`, `WriteConcern.MAJORITY` và `ReadPreference.primary()` phục vụ những mục đích khác nhau nào?
8. Vì sao một transaction có snapshot chưa chắc loại được mọi xung đột nghiệp vụ?
9. Khi nào callback của `withTransaction` có thể được gọi lại, và side effect nào cần tránh đặt trong đó?
10. Timeout sau `commitTransaction` cho biết điều gì, và điều gì vẫn chưa rõ?
11. Spring Data MongoDB cần cấu hình gì để `@Transactional` sử dụng MongoDB transaction?
12. Tại sao Outbox phải được lưu trong MongoDB transaction còn việc publish và consume event cần cơ chế riêng?
13. Những chỉ số nào giúp xác định một transaction quá dài hay gặp contention?
14. Trong bài toán tồn kho, khi nào một lệnh atomic `updateOne` đã đủ mà không cần multi-document transaction?

**Ghi nhớ:** `ClientSession` tạo ngữ cảnh phiên của MongoDB Java Driver; **transaction phải được bắt đầu rõ ràng và mọi lệnh liên quan phải dùng cùng session**. Multi-document transaction yêu cầu topology MongoDB được hỗ trợ: **replica set** hoặc **sharded cluster**, không phải standalone. Trong Java, `withTransaction` giúp quản lý commit/abort và một số retry, nhưng callback có thể chạy lại và commit timeout có thể mang kết quả chưa rõ. Cần chọn read/write concern và primary routing phù hợp, giữ giao dịch ngắn, kiểm thử trên topology thật, bảo vệ bất biến bằng điều kiện ghi/unique key, và kết hợp **idempotency + outbox** khi nghiệp vụ cần đồng bộ sang Redis, Cassandra hay Neo4j.
