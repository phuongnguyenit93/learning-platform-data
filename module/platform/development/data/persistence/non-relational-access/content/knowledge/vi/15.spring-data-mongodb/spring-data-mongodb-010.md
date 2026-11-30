# Giao dịch MongoDB trong Spring và phạm vi hỗ trợ thực tế

Một dịch vụ Java chuyển đơn hàng từ `CREATED` sang `PAID` và đồng thời ghi một sự kiện vào collection `outbox`. Nếu cập nhật đơn thành công nhưng ghi sự kiện thất bại, hệ thống có thể mất thông báo thanh toán. Đặt hai lệnh trong MongoDB transaction, được Spring quản lý đúng cách, có thể giải quyết **tính nguyên tử của hai thay đổi trong MongoDB**. Tuy nhiên, annotation `@Transactional` không tự tạo giao dịch trên Redis, Cassandra, Neo4j, message broker hoặc cổng thanh toán; nó cũng không bảo đảm tất cả ngoại lệ đều được rollback và không loại bỏ khả năng commit thành công nhưng client nhận timeout.

Bài học thuộc chương **Spring Data MongoDB** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Module khảo sát cách ứng dụng Java truy cập NoSQL dạng document, key–value, wide-column và graph bằng MongoDB, Redis, Cassandra, Neo4j, đồng thời chọn driver, thiết kế đọc/ghi, chỉ mục, tính nhất quán, giao dịch, mở rộng và xử lý lỗi. Nội dung này tập trung vào **giao dịch MongoDB trong Spring và những gì thật sự được hỗ trợ**, để biết khi nào dùng transaction, khi nào chỉ cần một document update nguyên tử và khi nào phải dùng outbox, idempotency hoặc saga.

Sau bài học, người học có thể:

- Phân biệt **atomicity của một document**, **MongoDB multi-document transaction** và **giao dịch trải qua nhiều hệ thống**.
- Cấu hình `MongoTransactionManager` và `ReactiveMongoTransactionManager` với deployment hỗ trợ sessions/transactions.
- Hiểu thời điểm `@Transactional` có hiệu lực: Spring proxy, transaction manager phù hợp, session, lỗi rollback, reactive subscription và transaction propagation.
- Thiết kế service ghi nhiều collection có điều kiện phiên bản, lưu outbox, xử lý commit mơ hồ và chống side effect trùng.
- Đánh giá write concern/read concern/read preference, giới hạn DDL, sharding, thời lượng, dung lượng và tác động throughput.
- Kiểm thử bằng replica set thực, fault injection và quan sát trạng thái nguồn thay vì chỉ dựa vào mock hoặc annotation.

## 1. Phân biệt ba ranh giới nguyên tử

| Ranh giới | Ví dụ | Có thể bảo đảm gì? | Điều không tự bảo đảm |
| --- | --- | --- | --- |
| **Một document MongoDB** | `updateOne` đổi `status` và tăng `version` của một đơn | Một thao tác cập nhật document là nguyên tử theo semantics MongoDB | Không atomically ghi document outbox nằm riêng |
| **Một MongoDB transaction** | Sửa đơn, ghi outbox, ghi thêm audit document | Commit/abort các thay đổi nằm trong transaction của MongoDB deployment hỗ trợ | Không gồm Redis, Cassandra, Neo4j, HTTP/gateway hoặc transaction độc lập khác |
| **Quy trình nghiệp vụ phân tán** | Lưu đơn, thu tiền, cập nhật cache và graph | Cần orchestration, outbox, retry/idempotency, compensation | Annotation Spring không tạo ACID xuyên nhiều sản phẩm |

Một câu hỏi quan trọng trước khi dùng transaction là: **Các dữ liệu có thật sự phải thay đổi cùng nhau trong một ranh giới nguyên tử không?** Nếu hai trường `status` và `version` cùng nằm trong một document `Order`, việc thêm multi-document transaction chỉ để cập nhật hai trường đó thường không cần thiết.

Ví dụ cập nhật một document:

```javascript
db.orders.updateOne(
  {
    _id: "T-1:O-17",
    tenantId: "T-1",
    status: "CREATED",
    version: 4
  },
  {
    $set: { status: "PAID" },
    $inc: { version: 1 }
  }
);
```

Nếu hai client cùng dùng `expectedVersion=4`, điều kiện trên document giúp chỉ một lệnh cập nhật đúng phiên bản cũ thành công. **Transaction không thay thế việc định nghĩa trạng thái hợp lệ, version và khóa idempotency**.

### Transaction giải quyết vấn đề nào?

Trong yêu cầu thanh toán:

```text
Service.pay(orderId, operationId)
      |
      v
MongoDB transaction
  1. Conditional update Order (CREATED -> PAID)
  2. Insert OutboxEvent (ORDER_PAID)
      |
      +-- COMMIT: cả hai thay đổi có hiệu lực
      |
      +-- ABORT: không thay đổi nào được commit

Sau COMMIT:
  Outbox publisher -> broker -> Redis/Cassandra/Neo4j consumers
                         (bất đồng bộ, có thể retry)
```

Transaction bảo vệ quan hệ **Order đã trả tiền phải có dấu sự kiện cần phát** trong cùng nguồn MongoDB. Nó không làm sự kiện được broker nhận ngay tại commit và không đảm bảo consumer của các kho dẫn xuất đã xử lý.

## 2. Điều kiện tiên quyết: server MongoDB, topology và phiên bản

MongoDB hỗ trợ multi-document transactions trên **replica set** và trên **sharded cluster** trong các phiên bản triển khai phù hợp. Một server standalone thường không hỗ trợ transaction multi-document. Không nên kết luận rằng “ứng dụng đã có `@Transactional`, nên chắc chắn có transaction” khi hạ tầng thực tế chỉ có một mongod standalone.

| Tiền đề | Cần xác minh | Nếu thiếu |
| --- | --- | --- |
| Deployment có hỗ trợ transaction | Replica set hoặc sharded cluster phù hợp; topology discoverable | Driver có thể báo lỗi khi bắt đầu/thực thi transaction |
| Server/driver tương thích | Phiên bản MongoDB, MongoDB Java Driver, Spring Data MongoDB, Spring Framework được dùng | API hoặc hành vi giới hạn khác theo phiên bản |
| Session hoạt động | Driver kết nối được tới deployment hỗ trợ logical sessions | Không có ngữ cảnh session để gắn các lệnh cùng transaction |
| Transaction manager được đăng ký | Bean `MongoTransactionManager` hoặc `ReactiveMongoTransactionManager` đúng loại | `@Transactional` có thể dùng nhầm manager hoặc không hoạt động như dự kiến |
| Operations tham gia cùng ngữ cảnh | Cùng MongoDB transaction-bound session/manager, template/repository tương thích | Một lệnh ngoài session có thể commit độc lập |
| Collection/index cần dùng sẵn sàng | Khởi tạo schema/index ngoài transaction, theo giới hạn phiên bản | Tạo collection/index ngầm trong transaction có thể thất bại |
| Write/read settings phù hợp | Write concern, read concern, read preference, timeout và độ sẵn sàng của majority | Không có durability/isolation đúng yêu cầu |
| Transaction đủ nhỏ và ngắn | Dữ liệu, số document, lock, tài nguyên, thời hạn transaction | Latency, abort hoặc timeout tăng |

**Lưu ý về triển khai local:** Nếu muốn test transaction trên một máy, dùng **single-node replica set** được cấu hình thực sự, không phải MongoDB standalone. Nó hữu ích để học transaction API nhưng **không mô phỏng** election, replica lag, majority của ba thành viên hoặc failover.

### Transaction không phải giải pháp mặc định cho batch lớn

Gom 100.000 document vào một transaction có thể làm tăng thời gian giữ tài nguyên, số write conflict, chi phí replication, bộ nhớ, oplog và rủi ro timeout. MongoDB có giới hạn thời gian giao dịch và các ràng buộc theo version/deployment. Đối với import độc lập, chia chunk, lưu checkpoint và xử lý idempotency thường phù hợp hơn một transaction bao toàn bộ batch.

## 3. Spring Data MongoDB: ai mở và quản lý transaction?

Trong Spring Data MongoDB, có hai hướng lập trình chính:

| Đường truy cập | API dữ liệu | Transaction manager | Ngữ cảnh |
| --- | --- | --- | --- |
| **Imperative/blocking** | `MongoTemplate`, `MongoRepository` và một số repository/template đồng bộ | `MongoTransactionManager` | Spring transaction context gắn với luồng thực thi qua transaction synchronization |
| **Reactive** | `ReactiveMongoTemplate`, `ReactiveMongoRepository` | `ReactiveMongoTransactionManager` | Reactor `Context` gắn với subscription thay vì dựa vào ThreadLocal |
| **MongoDB Java Driver trực tiếp** | `MongoClient`, `ClientSession` | Driver tự quản lý nếu gọi ngoài cơ chế Spring | Phải truyền session và quản lý begin/commit/abort đúng cách |

Với imperative, `MongoTransactionManager` dùng `MongoDatabaseFactory` để tạo và bind `ClientSession` theo transaction. Các lệnh `MongoTemplate`/repository sử dụng factory tương ứng có thể tự tham gia cùng transaction. Nếu một đoạn mã tự tạo `MongoClient` thứ hai rồi gọi `collection.insertOne(...)` **không truyền session**, nó không mặc nhiên nằm trong transaction Spring đang mở.

Với reactive, `ReactiveMongoTransactionManager` sử dụng `ReactiveMongoDatabaseFactory` và Reactor transaction context. Không thể lấy một `@Transactional` imperative rồi kỳ vọng nó quản lý tự động mọi `Mono`/`Flux` của reactive driver.

### Dependency tối thiểu về ý tưởng

Dự án Spring Boot thường dùng starter tương ứng:

```groovy
dependencies {
    // Chọn đường imperative hoặc reactive theo kiến trúc thực tế.
    implementation("org.springframework.boot:spring-boot-starter-data-mongodb")

    // Với dịch vụ reactive thay vì imperative:
    // implementation("org.springframework.boot:spring-boot-starter-data-mongodb-reactive")
}
```

Không cần cài cả hai starter chỉ để “transaction mạnh hơn”. Cả hai dựa vào transaction của MongoDB server; sự khác biệt là mô hình I/O, kiểu API và ngữ cảnh giao dịch. Phiên bản starter/Spring Data nên do dependency management của dự án quản lý để tránh lệch driver.

## 4. Cấu hình MongoTransactionManager cho imperative

Ví dụ cấu hình tối thiểu:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.MongoDatabaseFactory;
import org.springframework.data.mongodb.MongoTransactionManager;

@Configuration
public class MongoTransactionsConfig {
    @Bean(name = "mongoTransactionManager")
    public MongoTransactionManager mongoTransactionManager(
            MongoDatabaseFactory databaseFactory) {
        return new MongoTransactionManager(databaseFactory);
    }
}
```

Với bean này, một service được Spring proxy quản lý có thể dùng `@Transactional(transactionManager = "mongoTransactionManager")`. Khi dự án có **nhiều transaction manager** (ví dụ PostgreSQL và MongoDB), chỉ định tên manager rõ ràng tránh chọn nhầm.

Tùy cấu hình Spring Boot/phiên bản và các bean đã khai báo, hệ thống có thể đã được tự động cấu hình một số thành phần. **Không suy đoán** rằng cứ thêm starter là mọi method có `@Transactional` đều có MongoDB transaction: kiểm tra context thực tế có manager nào và annotation đang trỏ vào manager nào.

### Chọn transaction options khi cần

MongoDB Driver hỗ trợ `TransactionOptions` với các lựa chọn như:

```java
import com.mongodb.ReadConcern;
import com.mongodb.ReadPreference;
import com.mongodb.TransactionOptions;
import com.mongodb.WriteConcern;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.MongoDatabaseFactory;
import org.springframework.data.mongodb.MongoTransactionManager;

@Configuration
public class ExplicitMongoTransactionsConfig {
    @Bean(name = "mongoTransactionManager")
    MongoTransactionManager mongoTransactionManager(
            MongoDatabaseFactory factory) {
        TransactionOptions options = TransactionOptions.builder()
            .readConcern(ReadConcern.SNAPSHOT)
            .writeConcern(WriteConcern.MAJORITY)
            .readPreference(ReadPreference.primary())
            .build();

        return new MongoTransactionManager(factory, options);
    }
}
```

Đây là **cấu hình thay thế** ví dụ ở trên, không phải yêu cầu khai báo hai bean trùng tên trong một ứng dụng. Các giá trị là minh họa cho workload cần snapshot và commit majority; phải xác nhận chính sách journaling, write concern mặc định và yêu cầu failover thực tế.

- `ReadConcern.SNAPSHOT` phục vụ nhất quán snapshot trong transaction theo semantics MongoDB.
- `WriteConcern.MAJORITY` xác định mức acknowledgment của **commit transaction**; không có nghĩa mọi secondary đều đọc thấy ngay.
- `ReadPreference.primary()` phù hợp đường giao dịch có ghi; transaction có giới hạn read preference/routing, tránh ép secondary để “phân tải” lệnh ghi.
- Timeout của client, server selection, `maxTimeMS` và transaction lifetime là các khái niệm khác nhau, không thay thế lẫn nhau.

**Không kết luận toàn bộ ứng dụng linearizable** chỉ vì sử dụng snapshot + majority. Snapshot isolation giúp nhìn một tập dữ liệu nhất quán trong phạm vi transaction, nhưng không biến mọi invariant qua nhiều document thành serializable isolation.

## 5. @Transactional: ví dụ ghi đơn hàng và outbox trong một commit

Giả sử collection `orders` chứa:

```json
{
  "_id": "T-1:O-17",
  "tenantId": "T-1",
  "status": "CREATED",
  "version": 4,
  "totalMinor": 300000,
  "currency": "VND"
}
```

Cần ghi hai thay đổi cùng nhau: sửa trạng thái/version và thêm `OrderPaid` vào collection `outbox`.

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
public class PayOrderService {
    private final MongoTemplate mongoTemplate;

    public PayOrderService(MongoTemplate mongoTemplate) {
        this.mongoTemplate = mongoTemplate;
    }

    @Transactional(transactionManager = "mongoTransactionManager")
    public void markPaid(
            String tenantId,
            String orderId,
            long expectedVersion,
            String operationId) {

        Query condition = new Query(
            Criteria.where("_id").is(orderId)
                .and("tenantId").is(tenantId)
                .and("status").is("CREATED")
                .and("version").is(expectedVersion)
        );

        Update change = new Update()
            .set("status", "PAID")
            .inc("version", 1);

        UpdateResult result = mongoTemplate.updateFirst(
            condition, change, "orders");

        if (result.getMatchedCount() != 1) {
            throw new BusinessPreconditionFailed(
                "Order state or version no longer matches");
        }

        Document event = new Document()
            .append("_id", tenantId + ":" + operationId)
            .append("tenantId", tenantId)
            .append("orderId", orderId)
            .append("type", "ORDER_PAID")
            .append("version", expectedVersion + 1);

        mongoTemplate.insert(event, "outbox");
    }

    public static final class BusinessPreconditionFailed
            extends RuntimeException {
        public BusinessPreconditionFailed(String message) {
            super(message);
        }
    }
}
```

Trong ví dụ, `orderId` **đã là giá trị `_id` lưu ở document** (ví dụ `T-1:O-17`). Nếu API chỉ nhận `O-17` rồi lưu `_id` dưới dạng khóa ghép, phải chuẩn hóa khóa trước khi gọi repository. Việc kiểm tra tenant phải bắt nguồn từ ngữ cảnh được xác thực, không tin giá trị do client tùy ý gửi.

### Transaction bảo vệ điều gì?

- Nếu update match đúng document và insert outbox thành công, Spring yêu cầu commit các thay đổi trong cùng MongoDB transaction.
- Nếu `matchedCount=0` và ném `BusinessPreconditionFailed` kế thừa `RuntimeException`, mặc định Spring đánh dấu rollback; outbox không được thêm như một kết quả commit riêng.
- Nếu insert outbox bị lỗi, ví dụ duplicate `_id`, transaction không được commit trạng thái đơn một cách độc lập khi exception được truyền ra và quản lý rollback đúng.
- Nếu commit trả outcome chưa rõ vì timeout, **không thể** dựa vào client exception để khẳng định hai thay đổi chưa commit.

**Đây là ví dụ về ranh giới nguyên tử, chưa phải quy trình thanh toán hoàn chỉnh.** Phải có quyền tenant, idempotency bằng `operationId`, chống double charge ở payment provider, phân loại lỗi kỹ thuật, đối soát transaction commit và chính sách retry.

### Phân biệt điều kiện không đạt với lỗi hạ tầng

`matchedCount=0` là kết quả **hợp lệ của conditional update**, có thể do trạng thái không phù hợp, version thay đổi hoặc không tìm thấy đơn trong tenant. Không được bắt mọi `DataAccessException` rồi đổi thành business conflict. Khi kết nối bị mất trong lúc commit, kết quả có thể chưa biết; response phải có đường tra cứu operation ID hoặc quy trình xác minh trạng thái nguồn.

Với request lặp lại cùng `operationId`, transaction đã commit lần đầu có thể khiến lần sau không match `status=CREATED`. **Không tự trả conflict** trước khi kiểm tra đã có outbox/operation record đúng nội dung hay chưa. Một hệ thống production cần kiểm tra record idempotency, payload hash/tenant và kết quả thao tác cũ; marker phải được duy trì trong transaction với nguồn chuẩn.

## 6. Vì sao annotation có thể không hoạt động như dự kiến?

`@Transactional` trong mô hình proxy thông thường của Spring là một **cơ chế interception** trên method được gọi qua Spring proxy. Một số tình huống thường khiến kỳ vọng giao dịch không đúng:

| Tình huống | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Object được tạo bằng `new`, không phải Spring bean | Không được proxy/transaction interceptor quản lý | Gọi service do Spring tạo và inject |
| Method gọi nội bộ từ chính class (`self-invocation`) | Cuộc gọi bỏ qua proxy trong proxy mode | Đưa operation vào bean khác hoặc dùng cấu trúc gọi qua proxy phù hợp |
| Method không thể được proxy như mong muốn | Phụ thuộc kiểu proxy, visibility, `final` hoặc metadata annotation | Dùng public service method phù hợp và integration test |
| Chọn nhầm transaction manager | Mongo command có thể nằm ngoài transaction hoặc dùng manager khác | Khai báo tên manager/qualifier và quan sát transaction thực tế |
| Gọi driver raw không truyền session | Lệnh MongoDB không tham gia session của Spring | Dùng `MongoTemplate`/repository tương ứng hoặc truyền session có chủ đích |
| Bắt rồi nuốt ngoại lệ | Interceptor thấy method kết thúc bình thường nên có thể commit | Propagate lỗi hoặc đánh dấu rollback phù hợp |
| Dùng checked exception mặc định | Spring thường không rollback mặc định khi checked exception thoát ra | Dùng `rollbackFor` hoặc quy tắc rollback được cấu hình |
| Mở thread/subscription mới không mang context | Lệnh ở execution context khác có thể ngoài transaction | Không tách luồng hoặc tạo subscription độc lập; áp dụng context đúng |

### Ví dụ self-invocation

```java
@Service
public class WrongBoundary {
    public void importOrder() {
        saveBoth(); // Gọi trên 'this': không đi qua Spring proxy.
    }

    @Transactional(transactionManager = "mongoTransactionManager")
    public void saveBoth() {
        // Hai MongoTemplate writes ở đây có thể không nằm trong transaction
        // nếu importOrder() chỉ gọi nội bộ như ví dụ.
    }
}
```

Cách tốt hơn là có một bean `OrderImportTransactionService` riêng, expose một public method được gọi qua proxy, và đưa những thao tác phải nguyên tử vào **cùng một transactional method**.

### Rollback rule với checked exception

```java
@Transactional(
    transactionManager = "mongoTransactionManager",
    rollbackFor = ExternalValidationException.class
)
public void importWithValidation() throws ExternalValidationException {
    // Khi checked exception này thoát khỏi method,
    // yêu cầu rollback theo annotation.
}
```

`ExternalValidationException` là checked exception do ứng dụng định nghĩa. Nếu muốn rollback khi điều kiện nghiệp vụ không đạt, có thể biểu diễn bằng một `RuntimeException` rõ nghĩa như ví dụ `BusinessPreconditionFailed`. Nhưng không dùng exception một cách vô tội vạ: một kết quả “không thay đổi gì” cần thiết kế riêng theo ngữ nghĩa nghiệp vụ.

Nếu một callback bắt exception rồi log và trả kết quả bình thường, transaction manager có thể **commit** những thao tác trước lỗi. Với quy trình cần all-or-nothing, phải quyết định rollback/abort trong luồng transaction, không chỉ ghi log.

## 7. ReactiveMongoTransactionManager: giao dịch theo Reactor Context

Trong ứng dụng reactive, sử dụng `ReactiveMongoTemplate` cùng `ReactiveMongoTransactionManager`. Transaction gắn với **Reactor subscriber context**, không phải ThreadLocal của luồng gọi method.

Cấu hình:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.ReactiveMongoDatabaseFactory;
import org.springframework.data.mongodb.ReactiveMongoTransactionManager;

@Configuration
public class ReactiveMongoTransactionsConfig {
    @Bean(name = "reactiveMongoTransactionManager")
    ReactiveMongoTransactionManager reactiveMongoTransactionManager(
            ReactiveMongoDatabaseFactory factory) {
        return new ReactiveMongoTransactionManager(factory);
    }
}
```

Một service reactive tương ứng:

```java
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;
import org.springframework.data.mongodb.core.ReactiveMongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import reactor.core.publisher.Mono;

@Service
public class ReactivePayOrderService {
    private final ReactiveMongoTemplate mongoTemplate;

    public ReactivePayOrderService(ReactiveMongoTemplate mongoTemplate) {
        this.mongoTemplate = mongoTemplate;
    }

    @Transactional(transactionManager = "reactiveMongoTransactionManager")
    public Mono<Void> markPaid(
            String tenantId,
            String orderId,
            long expectedVersion,
            String operationId) {

        Query filter = new Query(
            Criteria.where("_id").is(orderId)
                .and("tenantId").is(tenantId)
                .and("status").is("CREATED")
                .and("version").is(expectedVersion));

        Update change = new Update().set("status", "PAID")
            .inc("version", 1);

        return mongoTemplate.updateFirst(filter, change, "orders")
            .flatMap((UpdateResult result) -> {
                if (result.getMatchedCount() != 1) {
                    return Mono.error(new IllegalStateException(
                        "Order precondition not met"));
                }

                Document event = new Document()
                    .append("_id", tenantId + ":" + operationId)
                    .append("orderId", orderId)
                    .append("tenantId", tenantId)
                    .append("type", "ORDER_PAID")
                    .append("version", expectedVersion + 1);

                return mongoTemplate.insert(event, "outbox").then();
            });
    }
}
```

**Yêu cầu:** transaction manager reactive, template và factory phải cùng hướng reactive, cùng database/cluster được định cấu hình. Pipeline cần được **subscribe đúng một cách hợp lệ** (ví dụ framework WebFlux subscribe response publisher); reactive transaction không chạy chỉ vì method vừa trả một `Mono` chưa được subscribe.

### Không tự tạo subscription bên trong transaction

**Sai:**

```java
@Transactional(transactionManager = "reactiveMongoTransactionManager")
public Mono<Void> wrong() {
    mongoTemplate.insert(new Document("kind", "A"), "outbox")
        .subscribe(); // Một subscription độc lập, không được ghép vào chain.
    return Mono.empty();
}
```

Lệnh `subscribe()` tạo execution context riêng và có thể chạy ngoài transaction được trông đợi; method chính trả rỗng, làm transaction kết thúc trước khi write ngoài context hoàn thành. Phải **compose** tất cả thao tác trong một `Mono`/`Flux` trả về; không dùng `block()` hoặc trộn driver blocking vào reactive chain như cách mặc định.

Có thể dùng `TransactionalOperator` khi muốn ranh giới transaction tường minh ở cấp reactive chain, thay vì annotation:

```java
import org.springframework.transaction.reactive.TransactionalOperator;

TransactionalOperator operator =
    TransactionalOperator.create(reactiveMongoTransactionManager);

// Giả định 'businessFlow' là Mono được xây từ các reactive Mongo operations:
Mono<Void> inTransaction = operator.transactional(businessFlow);
```

Đoạn snippet cuối minh họa ý tưởng và đặt trong ngữ cảnh có manager và `businessFlow` tương ứng; không phải một class Java hoàn chỉnh đứng riêng. Khi operator được áp dụng, ngữ cảnh transaction phải bao quanh toàn bộ chuỗi thực thi cần nguyên tử.

### Parallel reactive operations và cùng session

MongoDB Driver không hỗ trợ dùng cùng một transaction/session để chạy các operations song song tùy ý theo cách bảo đảm giao dịch đúng. Tránh đưa nhiều write cùng transaction vào `flatMap` concurrent với concurrency lớn, `parallel()` hoặc tách scheduler khi chưa hiểu session serialization và Reactor Context. Nếu muốn nhập dữ liệu song song, thường chia thành **các transaction độc lập** có idempotency thay vì chạy nhiều luồng trong một transaction.

## 8. TransactionTemplate và ranh giới tường minh trong imperative

Ngoài `@Transactional`, Spring có thể sử dụng `TransactionTemplate` với `MongoTransactionManager`. Điều này hữu ích khi cần một block transaction rõ ràng trong một service mà không muốn dựa vào proxy self-invocation.

```java
import org.springframework.data.mongodb.MongoTransactionManager;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.bson.Document;

@Service
public class AuditWriter {
    private final TransactionTemplate transactions;
    private final MongoTemplate mongo;

    public AuditWriter(
            MongoTransactionManager manager,
            MongoTemplate mongo) {
        this.transactions = new TransactionTemplate(manager);
        this.mongo = mongo;
    }

    public void writeAuditAndMarker(String eventId) {
        transactions.execute(status -> {
            mongo.insert(
                new Document("_id", eventId).append("type", "AUDIT"),
                "audit");
            mongo.insert(
                new Document("_id", eventId).append("status", "QUEUED"),
                "dispatch_queue");
            return null;
        });
    }
}
```

`TransactionTemplate` thực hiện commit/rollback theo contract của transaction manager và propagation được đặt. Nó **không** thêm khả năng transaction mới vào MongoDB server, và không atomically ghi dữ liệu ngoài MongoDB. Nếu callback gọi một API ngoài database, việc MongoDB rollback không đảo ngược side effect đã xảy ra.

Tách ranh giới transaction ngắn khỏi các bước tốn thời gian như HTTP call, tính toán lớn hoặc đợi lock không cần thiết. Với một job nhiều nghìn record, thiết kế checkpoint và transaction theo chunk thay vì giữ session mở suốt toàn job.

## 9. Write concern, read concern, read preference và isolation

Giao dịch MongoDB cần phân biệt **mức xác nhận commit** và **snapshot dữ liệu được đọc**:

| Chính sách | Vai trò | Hiểu nhầm thường gặp |
| --- | --- | --- |
| `WriteConcern.MAJORITY` ở commit | Yêu cầu acknowledgment nhân bản của commit theo MongoDB | “Mọi secondary và mọi cache đã cập nhật” |
| `ReadConcern.SNAPSHOT` trong transaction | Các lệnh đọc được thực thi trên snapshot nhất quán theo semantics transaction | “Tất cả thao tác trong ứng dụng là serializable” |
| `ReadPreference.primary()` | Route các operation giao dịch đến primary phù hợp | “Đọc secondary trong transaction sẽ luôn nhanh hơn” |
| Timeouts/transaction lifetime | Giới hạn chờ và thời lượng, ảnh hưởng khả năng hoàn thành | “Timeout đồng nghĩa transaction chắc chắn rollback” |

### Snapshot isolation có thể vẫn vi phạm invariant nếu thiết kế sai

Giả sử còn hai bác sĩ trực: A và B. Quy tắc là **ít nhất một bác sĩ phải trực**. Hai transaction đồng thời đọc cùng snapshot: cả hai thấy người kia vẫn trực. Transaction T1 cập nhật document A thành `offDuty=true`, T2 cập nhật document B thành `offDuty=true`. Vì chúng sửa **hai document khác nhau**, một hệ chỉ có snapshot isolation không tự bảo vệ invariant “ít nhất một người trực”; đó là dạng **write skew** cần thiết kế tránh bằng khóa/bản ghi điều phối/điều kiện được serial hóa phù hợp.

Ví dụ này minh họa giới hạn mô hình cách ly; không khẳng định mọi lịch thực thi MongoDB đều phải dẫn đến write skew. Bài học là **không chỉ thêm `@Transactional` rồi bỏ qua invariant liên document**.

### Chống lost update

Dù transaction có snapshot, việc bảo vệ state transition thường vẫn cần điều kiện:

```text
WHERE _id = orderId
  AND tenantId = authorizedTenant
  AND status = CREATED
  AND version = expectedVersion

SET status = PAID
INC version by 1
```

MongoDB phát hiện một số write conflict giữa các transaction và có thể abort; nhưng application vẫn cần hiểu **version conflict và retry**. Không nên retry nguyên command có điều kiện mà không xác minh lần đầu đã commit hay chưa, nhất là khi có side effect ngoài database.

### Multi-document transaction không tạo foreign-key constraint

Nếu `orders.customerRef` trỏ tới `customers._id`, transaction có thể giúp nhóm một số thay đổi vào một commit, nhưng MongoDB không tự tạo constraint foreign key chỉ vì bật transaction. Application phải định nghĩa quy tắc xác thực tham chiếu, vòng đời xóa, quyền tenant và cách xử lý orphan.

## 10. Lỗi trong transaction: rollback, retry và ambiguous commit

Một transaction có thể kết thúc ở các trạng thái:

| Kết quả quan sát | Điều đã biết | Việc application nên làm |
| --- | --- | --- |
| Commit thành công, xác nhận đầy đủ | MongoDB đã xác nhận transaction theo write concern chọn | Trả kết quả khi các điều kiện nghiệp vụ bắt buộc khác đã đạt |
| Business precondition không đạt | Query điều kiện trả không match, application chủ động abort/rollback | Trả conflict/not found theo ngữ cảnh, không coi database outage |
| Transaction gặp write conflict/transient error | Transaction có thể cần chạy lại theo quy tắc driver/Spring và idempotency | Retry có giới hạn toàn bộ **đơn vị công việc** khi an toàn |
| Commit trả unknown result | Có thể đã commit nhưng response bị mất/không rõ | Tra cứu `operationId`/marker; không tự tuyên bố rollback |
| Auth/config/schema error | Không phải xung đột nghiệp vụ hoặc sự cố thoáng qua có thể retry mù | Sửa cấu hình, quyền, dữ liệu hoặc triển khai |
| Timeout do giữ transaction quá lâu | Chưa biết chính xác giai đoạn và kết quả | Phân tích log/session/operation ID; giảm phạm vi và tải |

MongoDB sử dụng một số **error label** như `TransientTransactionError` và `UnknownTransactionCommitResult` để mô tả nhóm tình huống. Tên label được driver/Spring exception bọc qua nhiều lớp; cần kiểm tra loại lỗi thật và hành vi theo phiên bản. **Retry toàn bộ transaction** và **retry riêng thao tác commit** là hai chiến lược khác nhau: không đánh đồng.

Đặc biệt, không giả định `MongoTransactionManager` hoặc một annotation sẽ tự xử lý **mọi** commit retry và uncertainty. Nếu muốn thay đổi chiến lược commit retry, phải dựa trên API transaction manager/driver và chính sách ứng dụng được kiểm chứng; tránh triển khai vòng `while(true)` gọi lại toàn bộ service khi thấy timeout.

### Mất response rồi retry: ví dụ nguy hiểm

```text
T0  Service nhận pay(operationId=P-91)
T1  Transaction sửa Order và thêm outbox P-91
T2  MongoDB COMMIT thành công
T3  Response commit không đến Java; client nhận timeout
T4  Client gửi lại pay(operationId=P-91)
T5  Điều kiện status=CREATED không match vì đơn đã PAID
```

Nếu tại T5 chỉ trả `409 Conflict` thì client tưởng lần đầu đã thất bại, dù transaction đã commit. Ứng dụng cần tra cứu **outbox/idempotency record P-91** với quyền tenant và payload tương đương, sau đó trả lại kết quả cũ hoặc trạng thái xác minh phù hợp.

**Lưu ý thứ tự:** tra cứu idempotency record trước hoặc trong protocol phù hợp và bảo vệ race/unique constraint. Việc tìm thấy một đơn ở `PAID` **không đủ** chứng minh chính `operationId=P-91` đã thực hiện thanh toán; có thể một thao tác khác chuyển trạng thái. Cần marker gắn đúng ý định và payload.

### Không gọi hệ thống ngoài bên trong transaction callback

**Sai:** mở MongoDB transaction, cập nhật order, gọi payment gateway, gửi email, rồi commit. Nếu transaction abort hoặc callback được retry, tiền/email có thể đã thực hiện mà dữ liệu nguồn rollback.

**Hướng thiết kế:**

1. Ghi command/trạng thái nguồn với idempotency key.
2. Commit dữ liệu nguồn và outbox event trong MongoDB transaction.
3. Publisher/worker bên ngoài giao dịch xử lý event **at least once**.
4. Consumer/payment provider sử dụng operation key của chính hệ thống đó và lưu kết quả chống trùng.
5. Nếu bước ngoài thất bại, retry/compensate theo state machine; không nói đó là rollback của MongoDB.

Đối với thanh toán thực tế, còn phải xác định ở bước nào hệ thống được phép trả “đã thanh toán”; việc chỉ ghi trạng thái `PAID` trước khi gateway xác nhận có thể sai về nghiệp vụ. Ví dụ `OrderPaid` ở trên giả định business event đã được xác minh trước hoặc thuộc protocol đầy đủ được mô tả riêng.

## 11. Transaction propagation và phạm vi dịch vụ

Spring hỗ trợ `@Transactional` propagation như `REQUIRED` và `REQUIRES_NEW`. Tuy nhiên, semantics thực tế phụ thuộc transaction manager và lời gọi được intercept:

- `REQUIRED`: khi đã ở trong transaction phù hợp, method thường tham gia; nếu chưa có thì mở transaction mới.
- `REQUIRES_NEW`: tạo một transaction scope riêng theo manager, đòi hỏi tài nguyên/session khác; không tự biến nó thành subtransaction có rollback gắn kết với outer.
- Khi một service MongoDB gọi sang service khác cũng dùng MongoDB, cần biết có **cùng manager/factory và proxy context** hay không.
- Khi gọi API HTTP sang microservice khác, transaction context Spring **không tự truyền** qua network.
- Khi gọi repository dùng database/cụm khác hoặc raw client riêng, phải kiểm tra thực tế lệnh có thuộc cùng transaction hay không.
- Không mặc định nested/savepoint semantics của relational JDBC cũng có trên MongoDB; kiểm tra hỗ trợ propagation theo đúng manager/phiên bản.

### Transaction xuyên MongoDB, Redis, Cassandra, Neo4j?

Một MongoDB transaction có thể ghi dữ liệu tại MongoDB cluster theo khả năng deployment; nó không bao phủ:

```text
MongoDB transaction
  - orders
  - outbox
  - audit
  COMMIT
        |
        +--> Redis cache invalidation (không cùng transaction)
        +--> Cassandra events projection (không cùng transaction)
        +--> Neo4j graph projection (không cùng transaction)
        +--> Message broker publish (không cùng transaction)
```

Không nên kỳ vọng một `@Transactional` trên Spring service tự tạo **two-phase commit/XA** qua bốn NoSQL driver. Nếu cần phối hợp nhiều nguồn, chọn rõ một nguồn có thẩm quyền, outbox/CDC, idempotent consumers, versioned events, độ trễ chấp nhận và cơ chế đối soát.

## 12. Những giới hạn thực tế cần đưa vào thiết kế

| Hạng mục | Giới hạn/đánh đổi | Hướng xử lý |
| --- | --- | --- |
| **Tạo collection/index** | Một số thao tác DDL hoặc tạo collection ngầm trong transaction bị giới hạn theo phiên bản và deployment | Tạo collection, index, validator trước trong migration/startup tách biệt |
| **Thời gian transaction** | Giao dịch lâu giữ tài nguyên, tăng nguy cơ abort/timeout; có transaction lifetime limit | Thu hẹp phạm vi, tránh đợi API ngoài, chunk theo nhu cầu |
| **Số lượng dữ liệu** | Batch khổng lồ làm tăng contention, memory và replication overhead | Dùng bulk write/chunking với idempotency khi không cần atomic toàn batch |
| **Concurrency** | Hai transaction có thể xung đột; snapshot không tự bảo vệ invariant mọi document | CAS, unique constraint, document phối hợp hoặc thay ranh giới aggregate |
| **Sharded cluster** | Distributed transaction trong cluster được hỗ trợ theo phiên bản, có thêm chi phí và một số hạn chế thao tác | Benchmark topology thật, tránh fan-out không cần thiết |
| **Index/Query plan** | Transaction không khiến query chậm thành nhanh | Index tốt, giới hạn thao tác, đo explain và timeout |
| **Replica lag/failover** | Commit majority và đường đọc sau commit có các ngữ nghĩa khác nhau | Chọn read/write concern, session và read path phù hợp |
| **Session/thread/reactive context** | Lệnh ngoài transaction-bound session không được bảo vệ | Dùng đúng template, manager và execution context |
| **Rollback on exceptions** | Checked exception/swallowed exception/proxy invocation có thể khiến commit không như dự kiến | Tường minh rollback policy, test các đường lỗi |
| **Cross-store side effects** | Broker, Redis, Cassandra, Neo4j không rollback cùng MongoDB | Outbox, dedup, compensation, reconciliation |
| **Unknown commit** | Timeout ở commit không chứng minh transaction đã abort | Operation ID, query outcome, retry commit có quy tắc |
| **Bảo mật tenant** | Transaction không thay thế auth và filter tenant | Xác thực tenant, unique key scoped theo tenant, test isolation |

### Transaction trên sharded cluster

MongoDB hỗ trợ distributed transactions xuyên shard trong các phiên bản triển khai phù hợp, nhưng có chi phí phối hợp và các quy tắc riêng về namespace, DDL, routing và thời lượng. Nếu dữ liệu của một aggregate có thể thiết kế vào một document hoặc các collection cùng shard key/hướng truy cập hợp lý, đôi khi ta giảm được nhu cầu transaction phân tán đắt đỏ. **Không chuyển từ standalone sang sharded cluster rồi mặc định mọi thao tác cũ có cùng latency hoặc giới hạn.**

### Khả năng retry và index duy nhất

Một operation ID trong outbox thường dùng `_id=tenantId:operationId` để tận dụng uniqueness của `_id`. Nếu có hai request cạnh tranh cùng ID nhưng payload khác nhau, một request có thể gặp duplicate key. Phải phân biệt **“đã xử lý cùng yêu cầu”** với **“trùng khóa nhưng dữ liệu khác”**, thay vì mặc định duplicate key là thành công.

Truy vấn theo `tenantId`, `_id`, `status` và `version` nên được thiết kế index phù hợp. Transaction làm tăng yêu cầu consistency nhưng **không thay thế** việc có chỉ mục đúng. Ví dụ filter theo `_id` sử dụng index mặc định trên `_id` trong trường hợp bình thường; không tạo thừa index chỉ để thấy tên “transaction”.

## 13. Kiểm chứng với integration test và fault injection

Đơn vị test chỉ gọi mock `MongoTemplate` không chứng minh transaction thật sự rollback hai collection. Cần integration test với **replica set thật**, có `MongoTransactionManager`/`ReactiveMongoTransactionManager` đang active và đọc lại nguồn để xác minh.

### Test 1: rollback khi outbox thất bại

1. Seed `orders` với `status=CREATED`, `version=4`.
2. Chuẩn bị xung đột `_id` outbox làm insert thứ hai thất bại vì unique constraint.
3. Gọi `PayOrderService.markPaid(...)` qua **Spring proxy**, không gọi trực tiếp trên instance tự tạo.
4. Xác nhận method báo lỗi và transaction được rollback.
5. Đọc lại `orders`: `status` vẫn `CREATED`, `version=4`; không có outbox event mới sai lệch.

Một integration test tương đương với Spring Test có thể cần đặc biệt chú ý: nếu test method đã bọc `@Transactional`, nó có thể làm kết quả quan sát phụ thuộc transaction của test và rollback cuối test. Nên kiểm tra trạng thái **sau khi transactional service thực sự kết thúc** bằng một đường đọc riêng phù hợp.

### Test 2: thành công nguyên tử

- Dùng operation ID chưa tồn tại và version đúng.
- Gọi service, commit thành công.
- Đọc lại cả `orders` và `outbox` theo read concern phù hợp.
- Kiểm tra version, event type, tenant và operation ID. Đừng chỉ assert rằng method không ném exception.

### Test 3: two writers cùng phiên bản

- Hai client/request độc lập cùng gửi `expectedVersion=4`.
- Mỗi request chạy qua Spring service/transaction manager thật.
- Không quá một state transition được công nhận theo invariant; kiểm tra write conflict/rollback của writer còn lại.
- Với retry, xác minh idempotency và không phát hai event thanh toán.

### Test 4: self-invocation và rollback rules

- Gọi method được annotation qua proxy và qua self-invocation (trong một case chủ đích).
- Gây `RuntimeException` sau update, so trạng thái rollback.
- Thử checked exception không cấu hình `rollbackFor` rồi thử khi đã cấu hình; không giả định cả hai giống nhau.
- Xác nhận component dùng đúng tên transaction manager khi có nhiều manager.

### Test 5: reactive execution và subscription

- Tạo reactive service, không subscribe `Mono`: xác nhận không có thao tác I/O.
- Subscribe chain hợp lệ và gây exception ở bước insert outbox: kiểm tra rollback update.
- Tạo biến thể sai có `subscribe()` bên trong rồi quan sát tác hại trong môi trường test (không dùng production).
- Giám sát Reactor Context và tránh thao tác song song tùy ý trong cùng transaction.

### Test 6: commit timeout và primary failover

- Dùng replica set nhiều node trong môi trường kiểm thử được cấp quyền.
- Làm gián đoạn đường response hoặc cô lập primary trong giai đoạn commit.
- Ghi `operationId`, timestamp, driver error labels, trace và thông tin election.
- Khi client nhận timeout, **không tự assert transaction đã rollback**; đọc lại nguồn/outbox và xác định kết quả hoặc ghi nhận `INCONCLUSIVE` nếu thiếu bằng chứng.
- Gửi lại cùng operation ID và chứng minh không có side effect nghiệp vụ trùng.

### Ma trận tổng hợp

| Kịch bản | Điều phải được chứng minh | Sai lầm thường gặp |
| --- | --- | --- |
| MongoDB standalone | Transaction multi-document không được hỗ trợ theo deployment | Mock pass được xem là proof |
| Replica set | Có transaction thực với session và manager đúng | Chỉ kiểm tra annotation tồn tại |
| Outbox insert lỗi | Order update rollback cùng transaction | Bắt exception rồi commit một phần |
| Read concern/commit | Đọc sau commit theo policy đã chọn | Giả định mọi secondary thấy ngay |
| Checked exception | Rollback policy được định nghĩa và kiểm thử | Coi mọi checked exception tự rollback |
| Self-invocation | Interception qua proxy là bắt buộc trong proxy mode | Gọi `this.method()` rồi kỳ vọng transaction |
| Reactive chain | Các lệnh thuộc cùng subscription/context | Gọi `subscribe()` riêng |
| Concurrent updates | Không hai thao tác cùng version gây vi phạm invariant | Coi snapshot tự đủ cho mọi logic |
| Commit response loss | Có đường đối soát operation ID | Kết luận timeout = chưa commit |
| Outbox consumer fail | MongoDB nguồn giữ commit đúng; consumer retry riêng | Xóa order để “rollback” Redis |
| Sharded deployment | Chạy đúng workload/topology/version | Suy từ kết quả single-node |

**Không chạy fault injection trên cluster production dùng chung.** Test cần có khả năng quan sát request đã tới server hay chưa, đường readback và kết quả commit. Với các tình huống không đủ bằng chứng, báo cáo `INCONCLUSIVE` thay vì gán sai PASS/FAIL.

## 14. Bài tập: xây API đặt hàng với Spring Data MongoDB

Một hệ thống Java có:

- `orders` lưu document `Order` với `tenantId`, `status`, `version`, `totalMinor`, `currency`.
- `outbox` lưu `OrderPaid` cần được gửi tới worker sau commit.
- Redis cache trạng thái đơn, Cassandra lưu lịch sử và Neo4j chứa quan hệ khách–đơn. Những kho này **không nằm trong MongoDB transaction**.
- API `POST /orders/{id}/pay` nhận `operationId` và `expectedVersion`.
- Deployment thực tế dùng MongoDB replica set ba thành viên; staging có thể cần Testcontainers replica set.

**Yêu cầu triển khai:**

1. Khai báo `MongoTransactionManager` và `@Transactional` cho service chứa conditional update order + insert outbox.
2. Giải thích vì sao một update `status + version` trên một document không nhất thiết cần transaction; nêu thời điểm cần transaction vì có outbox.
3. Thử tự gọi method `@Transactional` từ cùng class rồi giải thích vì sao có thể không có transaction nếu dùng proxy mode.
4. Viết biến thể `ReactiveMongoTemplate` và `ReactiveMongoTransactionManager`, bảo đảm mọi operation cùng một reactive chain.
5. Đưa ra chính sách rollback cho business conflict, checked exception và lỗi schema/duplicate key; không nuốt exception.
6. Thiết kế idempotency record theo `tenantId + operationId` và cách đối soát khi commit trả timeout.
7. Đề xuất test gồm success, rollback khi outbox lỗi, hai writer cùng version, commit unknown, replica failover và consumer Redis nhận event lặp.
8. Đánh giá khi nào cần snapshot/majority và tại sao không đồng nghĩa giao dịch đã lan đến Cassandra/Neo4j.

**Gợi ý đối chiếu:**

- Tạo manager rõ ràng theo `MongoDatabaseFactory` và một public service method được Spring proxy gọi. Dùng `MongoTemplate`/repository đi qua cùng factory để các lệnh tham gia session-bound transaction.
- Cập nhật có điều kiện `_id + tenantId + status=CREATED + version=expectedVersion` rồi ghi outbox cùng transaction. Khi không match, trả business conflict với rollback; khi lỗi hạ tầng, giữ thông tin unknown outcome nếu không xác minh được.
- Với cùng `operationId`, đọc record đã commit và so payload/tenant trước khi quyết định replay; không gọi gateway hai lần. Transaction chỉ đảm bảo nguồn MongoDB, publisher/consumer xử lý `at-least-once` và dùng dedup/version.
- Reactive flow phải được subscribe và compose trong cùng `Mono`/`Flux`, không `subscribe()` thêm bên trong method. Không dùng blocking transaction manager để quản lý ReactiveMongoTemplate.
- Kiểm tra rollback bằng cách đọc lại database sau giao dịch; trường hợp commit timeout không suy đoán rollback. Replica set thật cần thiết để kiểm chứng các bảo đảm ngoài CRUD đơn lẻ.

**Điểm cần nhớ:** Trong Spring Data MongoDB, `@Transactional` có hiệu lực khi **MongoDB deployment hỗ trợ transaction, Spring chọn đúng transaction manager, các thao tác chia sẻ session/context và luồng lỗi được quản lý đúng**. Nó bảo vệ một ranh giới MongoDB, không thay thế CAS, quyền tenant, idempotency, xử lý commit mơ hồ hoặc phối hợp xuyên Redis, Cassandra, Neo4j. Chỉ dùng transaction khi invariant cần và chứng minh bằng kiểm thử trên topology thực.

