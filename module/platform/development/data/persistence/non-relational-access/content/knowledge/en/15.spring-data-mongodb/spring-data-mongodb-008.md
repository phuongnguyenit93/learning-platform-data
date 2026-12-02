# Auditing và ý nghĩa của thời điểm tạo hoặc sửa

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — ứng dụng Java truy cập các mô hình NoSQL document, key-value, wide-column và graph bằng MongoDB, Redis, Cassandra, Neo4j; thiết kế thao tác đọc/ghi, đánh giá chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi.  
> **Chương:** Spring Data MongoDB. Bài này làm rõ **Spring Data auditing** và ý nghĩa thực sự của các thời điểm `createdAt`/`updatedAt`, người tạo/người sửa, giới hạn của callback, quy tắc đồng thời và khả năng truy vết khi thay đổi dữ liệu.

Một document đơn hàng có `createdAt = 2026-11-29T02:00:00Z` và `updatedAt = 2026-11-29T02:10:00Z`. Từ hai giá trị đó, có thể kết luận **lúc nào mã Java đã ghi bản tạo/sửa theo cơ chế auditing được cấu hình**; nhưng **không thể tự kết luận** lúc khách hàng đã đặt hàng trên thiết bị, lúc thanh toán thật sự hoàn tất, có bao nhiêu lần sửa, ai đã sửa trường nào hoặc thay đổi đã tới mọi replica hay chưa.

Một sai lầm khác: entity có `@LastModifiedDate`, vì vậy developer tin rằng bất kỳ `MongoTemplate.updateFirst` hay MongoDB bulk update nào cũng tự đổi `updatedAt`. Trên thực tế, update trực tiếp bằng `Update` không đi qua vòng đời chuyển đổi đầy đủ của entity như `save`; cần thiết kế audit fields một cách tường minh cho đường ghi ấy.

**Câu hỏi xuyên suốt:** “Timestamp này ghi lại **sự kiện nào**, theo **đồng hồ nào**, được tạo ở **đường ghi nào**, và có còn đúng khi retry, migration, failover hoặc xử lý bất đồng bộ không?”

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Phân biệt **creation time**, **last-modified time**, **business event time**, **ingestion time**, **processing time**, **deletion/expiration time** và hiểu tại sao không nên dùng lẫn lộn.
2. Cấu hình Spring Data MongoDB auditing với `@EnableMongoAuditing`, `@CreatedDate`, `@LastModifiedDate`, `@CreatedBy`, `@LastModifiedBy`, `AuditorAware` và `DateTimeProvider`.
3. Giải thích được khi nào entity callbacks chạy trong repository/`MongoTemplate.save` và khi nào cần tự đặt timestamp cho update/bulk/raw-driver operations.
4. Thiết kế kiểu `Instant`/BSON Date, UTC, precision theo millisecond, múi giờ hiển thị và đồng bộ đồng hồ giữa các Java instances.
5. Dùng `@Version` và cập nhật có điều kiện để bảo vệ cạnh tranh; không nhầm `updatedAt` với version/idempotency key.
6. Quy định auditing với background jobs, request không xác thực, reactive flows, backfill/migration và soft delete.
7. Xây test chứng minh timestamp đúng, không bị sửa ngoài ý muốn và vẫn có dấu vết khi retry hoặc cập nhật trực tiếp.
8. Phân biệt **metadata của trạng thái hiện tại** với **audit trail đầy đủ** cần history/outbox hoặc event riêng.

## 2. Thời gian nào đang được ghi nhận?

Trong một hệ thống NoSQL, có thể tồn tại nhiều mốc thời gian cùng liên quan tới một đơn hàng:

| Field | Câu hỏi trả lời | Ai/thành phần nào nên tạo? | Có đồng nghĩa `createdAt`/`updatedAt`? |
| --- | --- | --- | --- |
| `createdAt` | Document/aggregate này được tạo lần đầu trong kho ứng dụng lúc nào? | Persistence auditing hoặc service nguồn sự thật theo hợp đồng | **Có**, nếu đó là định nghĩa của hệ |
| `updatedAt` | Lần thay đổi cuối cùng được ghi nhận của aggregate theo policy là khi nào? | Đường ghi của source of truth | **Có**, nhưng phải định nghĩa “thay đổi” |
| `orderedAt` | Khách hàng thực hiện hành vi đặt hàng theo mốc nghiệp vụ nào? | Order service/event nguồn, có xác minh | Không |
| `paidAt` | Thanh toán được xác nhận lúc nào? | Payment domain theo event đã xác thực | Không |
| `sourceOccurredAt` | Sự kiện phát sinh ở nguồn ngoài lúc nào? | Hệ nguồn hoặc producer | Không |
| `ingestedAt` | Hệ hiện tại nhận dữ liệu lúc nào? | Ingestion service | Không |
| `processedAt` | Worker xử lý bản ghi lúc nào? | Consumer/worker | Không |
| `deletedAt` | Yêu cầu soft delete có hiệu lực lúc nào? | Lệnh xóa nghiệp vụ | Không |
| `expiresAt` | Dữ liệu được dự kiến hết hạn lúc nào? | Retention/TTL policy | Không |

Một schema tốt có thể chứa cả hai thời điểm sau:

```json
{
  "_id": "ord-104",
  "status": "PAID",
  "orderedAt": "2026-11-29T01:59:52Z",
  "paidAt": "2026-11-29T02:04:18Z",
  "createdAt": "2026-11-29T02:00:00Z",
  "updatedAt": "2026-11-29T02:05:01Z"
}
```

Đây là **JSON minh họa cho API**; trong MongoDB, các timestamp tương ứng nên được lưu dưới **BSON Date**, không phải tự động hiểu mọi chuỗi ISO là Date. `createdAt` diễn đạt thời điểm hệ ghi nhận aggregate, `paidAt` diễn đạt sự kiện thanh toán: không được thay `paidAt` bằng `updatedAt` chỉ vì chúng có thể gần nhau.

### 2.1. Nêu rõ ý nghĩa của “tạo”

“Tạo” có thể là:

- Tạo entity Java bằng constructor.
- Nhận request `POST`.
- Lần đầu lưu document thành công trong MongoDB.
- Lúc bản ghi được đồng bộ từ một hệ cũ.
- Lúc order thật sự phát sinh ở hệ nguồn.

Các mốc này không nhất thiết trùng nhau. **Spring Data `@CreatedDate` chủ yếu gắn với vòng đời persistence được framework nhận diện là tạo mới**, chứ không phải thời điểm constructor được gọi hay lúc khách hàng nhấn nút. Nếu dữ liệu được backfill từ hệ cũ, cần quyết định riêng `originalCreatedAt` và `importedAt`; đừng làm mất nguồn gốc bằng cách gán mọi record cũ `createdAt = now` mà không mô tả quy ước.

### 2.2. Nêu rõ ý nghĩa của “sửa”

Một chính sách có thể coi mọi lần `save` là một lần cập nhật, kể cả khi không thay đổi field nghiệp vụ. Chính sách khác chỉ tính `updatedAt` khi **business state** thực sự thay đổi. Hãy chọn một trong hai và áp dụng thống nhất.

Đặc biệt, những hành động sau chưa chắc được xem như cùng một loại “sửa”:

- Cập nhật `status` từ PENDING thành PAID.
- Đọc dữ liệu và lưu lại đúng snapshot cũ.
- Worker đồng bộ một projection hoặc chỉ tăng số lần đọc.
- Backfill trường kỹ thuật `schemaVersion`.
- Chuyển cấu trúc index hoặc sửa metadata không liên quan document.
- Retry cùng request đã được xử lý trước đó.

Nếu `updatedAt` phục vụ “thời điểm business state cuối cùng thay đổi”, các lệnh no-op và retry phải được xử lý theo chính sách; annotation không tự suy ra ý định nghiệp vụ.

## 3. Auditing của Spring Data MongoDB thực sự cung cấp gì?

Spring Data MongoDB có cơ chế **auditing metadata** cho entity được quản lý thông qua mapping layer. Các annotation thường dùng:

| Annotation/cơ chế | Tác dụng | Điều kiện cần nhớ |
| --- | --- | --- |
| `@CreatedDate` | Điền timestamp khi entity được nhận diện là mới và có auditing | Không tự xác định thời điểm sự kiện kinh doanh trong quá khứ |
| `@LastModifiedDate` | Điền timestamp khi entity được ghi theo đường auditing | Với cấu hình thường dùng, cũng có thể được điền ở lần tạo đầu |
| `@CreatedBy` | Điền identity người/hệ tạo bản ghi | Cần `AuditorAware<T>` hoặc cơ chế xác định actor phù hợp |
| `@LastModifiedBy` | Điền identity tác nhân sửa gần nhất | Actor phải đi theo đúng request/job context |
| `@EnableMongoAuditing` | Kích hoạt cơ chế auditing khi cấu hình Spring Data MongoDB | Không phải cờ khiến mọi MongoDB command đều được audit |
| `AuditorAware<T>` | Cung cấp actor hiện tại cho synchronous auditing | Không tự có actor đúng trong thread background |
| `DateTimeProvider` | Cung cấp thời điểm auditing, có thể test/kiểm soát clock | Nếu không cấu hình riêng, framework dùng provider mặc định |
| `@Version` | Optimistic locking theo version | **Không** thay thế audit trail; ngăn stale write theo đúng đường ghi |

**Auditing entity metadata không phải lịch sử bất biến.** Một document chỉ giữ `createdBy` và `updatedBy` mới nhất; nó không cho biết các lần sửa trước hoặc giá trị cũ. Nếu yêu cầu điều tra “ai thay đổi số tiền từ 100 thành 900?”, cần audit event/history có cấu trúc và độ bền riêng.

### 3.1. Vòng đời điển hình

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant S as Java service
    participant R as Spring Data Repository
    participant A as Auditing callback
    participant M as MongoDB
    C->>S: Tạo đơn với business ID
    S->>R: save(entity mới)
    R->>A: Before-convert lifecycle
    A->>A: CreatedDate, LastModifiedDate, actor
    R->>M: Insert theo mapping và version
    M-->>R: Acknowledgement
    R-->>S: Entity đã lưu
    S-->>C: Phản hồi theo hợp đồng
```

Đây là một **luồng khái niệm cho entity save/insert đi qua mapping và auditing đã bật**; thứ tự nội bộ/các callback chính xác có thể khác theo phiên bản Spring Data. Timestamp thường được gán **trong JVM trước khi lệnh ghi hoàn tất**, nên `createdAt`/`updatedAt` không phải timestamp commit do MongoDB cấp, cũng không tự chứng minh ghi đã được ACK hoặc tồn tại sau failover. Không suy rằng `MongoTemplate.updateFirst`/raw driver nhất định gọi cùng chuỗi callback.

## 4. Cấu hình ứng dụng: kích hoạt auditing có chủ đích

Với ứng dụng Spring Boot, dependency căn bản cho MongoDB là `spring-boot-starter-data-mongodb`. Cần cấu hình URI, TLS, database, credential và pool theo môi trường; không hardcode secrets trong repository. Phiên bản của Spring Boot và Spring Data MongoDB phải tương thích nhau.

Cấu hình auditing synchronous với người dùng Spring Security:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Optional;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.auditing.DateTimeProvider;
import org.springframework.data.domain.AuditorAware;
import org.springframework.data.mongodb.config.EnableMongoAuditing;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

@Configuration(proxyBeanMethods = false)
@EnableMongoAuditing(
    auditorAwareRef = "currentAuditor",
    dateTimeProviderRef = "auditDateTimeProvider"
)
public class MongoAuditConfig {

    @Bean
    Clock auditClock() {
        return Clock.systemUTC();
    }

    @Bean
    DateTimeProvider auditDateTimeProvider(Clock auditClock) {
        return () -> Optional.of(Instant.now(auditClock));
    }

    @Bean
    AuditorAware<String> currentAuditor() {
        return () -> Optional.ofNullable(
                SecurityContextHolder.getContext().getAuthentication()
            )
            .filter(Authentication::isAuthenticated)
            .filter(auth -> !(auth instanceof AnonymousAuthenticationToken))
            .map(Authentication::getName);
    }
}
```

Ý nghĩa:

1. `@EnableMongoAuditing` kích hoạt hỗ trợ auditing trong cấu hình Spring Data MongoDB.
2. `AuditorAware<String>` trả về actor nếu request có authentication hợp lệ; anonymous không tự được ghi như người dùng thật.
3. `DateTimeProvider` lấy thời gian từ `Clock` để test có thể thay bằng clock cố định/điều khiển được.
4. `auditorAwareRef` và `dateTimeProviderRef` nêu rõ bean nào được dùng, tránh nhầm khi ứng dụng có nhiều provider.
5. Configuration trên dùng **synchronous `AuditorAware`**, phù hợp repository/`MongoTemplate` đồng bộ; stack reactive có cách cung cấp actor/context riêng.

Đoạn cấu hình không bao gồm cấu hình HTTP authorization. **Tên actor không phải bằng chứng pháp lý được xác thực chỉ vì lấy từ một string**: cần nguồn xác thực đáng tin cậy và kiểm tra quyền trước khi viết dữ liệu.

### 4.1. Nếu không cần thông tin người sửa?

Có thể chỉ khai báo `@CreatedDate`/`@LastModifiedDate` và kích hoạt auditing theo cấu hình thích hợp. Actor fields sẽ không tự có người dùng nếu không có provider. Đừng điền mặc định `"admin"` để che giấu việc thiếu context: như vậy audit metadata trở thành bằng chứng sai.

### 4.2. Nếu đang chạy job nền hoặc consumer?

Thread xử lý message không nhất thiết có `SecurityContext` từ HTTP request. Nên xác định **actor có ý nghĩa rõ** như `system:expiry-job`, `service:billing-consumer` hay người được ủy quyền, và chủ động truyền/truy xuất nó trong execution context. Ghi thêm `operationId`/`jobId` và nguồn dữ liệu nếu cần truy vết.

Đừng tự propagate một security context cũ sang worker bất đồng bộ rồi ghi nhầm người dùng là tác nhân của batch job. Với dữ liệu đa tenant, audit actor cần được lấy cùng ngữ cảnh tenant đáng tin cậy và không tiết lộ thông tin chéo tenant.

## 5. Đánh dấu entity với @CreatedDate, @LastModifiedDate và @Version

Một entity đơn hàng có timestamp, actor và version:

```java
import java.time.Instant;
import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.annotation.Version;
import org.springframework.data.mongodb.core.mapping.Document;

@Document(collection = "orders")
public class OrderDocument {

    @Id
    private String id;

    private String tenantId;
    private String status;

    @CreatedDate
    private Instant createdAt;

    @LastModifiedDate
    private Instant updatedAt;

    @CreatedBy
    private String createdBy;

    @LastModifiedBy
    private String updatedBy;

    @Version
    private Long version;

    protected OrderDocument() {
        // Cho mapping framework.
    }

    public OrderDocument(String id, String tenantId, String status) {
        this.id = id;
        this.tenantId = tenantId;
        this.status = status;
    }

    public String getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getStatus() { return status; }
    public Instant getCreatedAt() { return createdAt; }
    public Instant getUpdatedAt() { return updatedAt; }
    public Long getVersion() { return version; }

    public void setStatus(String status) {
        this.status = status;
    }
}
```

`@Id` chỉ ra ID được map tới `_id` trong MongoDB. `@Version` là một version riêng, **không phải** timestamp. Dùng `Long` (nullable) giúp Spring Data xác định entity mới theo quy tắc is-new phù hợp khi version chưa khởi tạo; cần hiểu cơ chế này khi import document có `_id` cố định.

### 5.1. Repository và thao tác tạo/sửa

```java
import java.util.Optional;
import org.springframework.data.mongodb.repository.MongoRepository;

public interface OrderRepository
        extends MongoRepository<OrderDocument, String> {

    Optional<OrderDocument> findByIdAndTenantId(
        String id,
        String tenantId
    );
}
```

Code service minh họa:

```java
OrderDocument created = repository.save(
    new OrderDocument("ord-104", "tenant-a", "PENDING")
);

// Auditing được bật và đi qua entity lifecycle.
// created.getCreatedAt() có timestamp tạo theo provider.
// created.getUpdatedAt() cũng có thể được điền ở lần tạo đầu
// theo chính sách modifyOnCreate mặc định của auditing.

OrderDocument current = repository
    .findByIdAndTenantId("ord-104", "tenant-a")
    .orElseThrow();

current.setStatus("PAID");
OrderDocument saved = repository.save(current);

// saved.getCreatedAt() vẫn biểu diễn thời điểm tạo.
// saved.getUpdatedAt() biểu diễn lần save theo policy.
// saved.getVersion() phản ánh optimistic locking.
```

Các biến `repository` và kết nối Spring được inject từ ứng dụng. Code phải chạy trong một luồng có actor context phù hợp để `createdBy`/`updatedBy` có giá trị.

**Không so sánh bằng giả định `updatedAt > createdAt`:** Hai thao tác sát nhau có thể rơi vào cùng một mili giây sau khi lưu BSON Date, hoặc clock bị điều chỉnh. Muốn xác định thứ tự commit/xung đột, dùng `version` hoặc cơ chế transaction/sequence tương ứng, không dựa duy nhất trên timestamp.

### 5.2. @LastModifiedDate khi entity vừa mới được tạo

Cấu hình auditing mặc định thường **điền cả last-modified metadata ở lần tạo đầu**, tùy tùy chọn `modifyOnCreate` của phiên bản/cấu hình. Một API không nên mặc định `updatedAt = null` cho document chưa từng sửa nếu không định nghĩa rõ và cấu hình kiểm chứng điều đó.

Hai hợp đồng đều có thể hợp lý:

- **Hợp đồng A:** `createdAt` và `updatedAt` đều có ngay sau create, thể hiện lần ghi gần nhất của entity.
- **Hợp đồng B:** `updatedAt` chỉ có sau thay đổi kể từ lần tạo đầu, cần chính sách/customization tương ứng.

Chọn một hợp đồng, viết test và đảm bảo toàn bộ writer tuân thủ.

## 6. Khi nào auditing tự động chạy và khi nào không?

Đây là phần dễ gây dữ liệu không nhất quán nhất.

| Đường ghi | Entity auditing tự động? | Điều cần thiết kế |
| --- | --- | --- |
| `MongoRepository.save(entity)` | **Có**, khi auditing được bật và entity được hỗ trợ | Is-new, actor provider, timestamp, version |
| `MongoRepository.insert(entity)` | **Có** qua lifecycle mapping thích hợp | Chỉ insert, không upsert; ID/unique constraints |
| `MongoTemplate.save(entity)` | **Có** cho entity callback của template | Save có thể replace dữ liệu, optimistic locking |
| `MongoTemplate.insert(entity)` | **Có** qua entity lifecycle thích hợp | Audit creation |
| `MongoTemplate.updateFirst(query, update, type)` | **Không dựa vào entity auditing callbacks để tự cập nhật audit fields** | Tự thêm `updatedAt`/`updatedBy`, bảo vệ version |
| `MongoTemplate.updateMulti(...)` | Không tự suy ngày sửa cho từng record như entity save | Audit explicit và giới hạn phạm vi |
| `MongoTemplate.findAndModify(query, update, ...)` | Không coi là save entity có auditing tự động | Kiểm tra update definition và kết quả |
| Bulk operations | Không mặc nhiên gọi callback entity cho mỗi mutation | Audit explicit, matched count và recovery |
| MongoDB Java Sync Driver trực tiếp | **Không** đi qua Spring Data auditing | Ứng dụng/DB operation tự ghi metadata |
| `mongosh` script/migration | **Không** đi qua Spring callback của JVM | Chọn migration timestamp, preserve history |
| Thao tác ghi của dịch vụ khác | Chỉ nếu dịch vụ đó tự tuân thủ hợp đồng | Schema/audit contract liên dịch vụ |

Cách nói đúng: **annotation thể hiện metadata của entity cho những đường thao tác mà framework quản lý**, không phải trigger ở server MongoDB. Nếu một admin script chạy `db.orders.updateMany(...)`, Spring Data không được thông báo để tự điền `updatedAt`.

### 6.1. Vấn đề “một API, hai đường ghi”

Ví dụ:

```text
A: repository.save(order)        -> audited updatedAt
B: template.updateFirst(...)     -> updatedAt có thể giữ giá trị cũ
C: mongosh updateMany(...)       -> updatedAt không đổi nếu script không đặt
```

Khi dashboard lọc “document được sửa trong 24 giờ”, dữ liệu do B/C sửa có thể **bị bỏ sót**. Muốn `updatedAt` phản ánh mọi ghi, phải thiết lập quy tắc cho **mọi writer**, không chỉ thêm annotation vào class.

## 7. Cập nhật từng phần: tự ghi audit fields có điều kiện

Giả sử API yêu cầu chuyển đơn từ PENDING sang PAID. Muốn tránh replace cả document, dùng `MongoTemplate.updateFirst` với các field thay đổi rõ ràng.

```java
import java.time.Clock;
import java.time.Instant;

import com.mongodb.client.result.UpdateResult;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;

// Các biến template, clock, tenantId, orderId, actor,
// expectedVersion được truyền/inject từ service.
Instant now = Instant.now(clock);

Query query = Query.query(
    Criteria.where("_id").is(orderId)
        .and("tenantId").is(tenantId)
        .and("status").is("PENDING")
        .and("version").is(expectedVersion)
);

Update update = new Update()
    .set("status", "PAID")
    .set("paidAt", now)
    .set("updatedAt", now)
    .set("updatedBy", actor)
    .inc("version", 1);

UpdateResult outcome = mongoTemplate.updateFirst(
    query, update, OrderDocument.class
);

if (outcome.getMatchedCount() != 1) {
    // Không có order, status khác PENDING hoặc version đã đổi.
    throw new IllegalStateException("Not found or conflict");
}
```

Những điểm bắt buộc:

1. `tenantId` được lấy từ ngữ cảnh truy cập tin cậy, không lấy tùy ý từ request body.
2. Điều kiện `status = PENDING` và `version = expectedVersion` được kiểm tra **ngay trong một update nguyên tử trên document**.
3. Chỉ cập nhật `status`, `paidAt`, `updatedAt`, `updatedBy` và `version`; không ghi đè các field khác.
4. `createdAt`/`createdBy` **không được đổi**. Nếu có nhiều writer, cùng một quy tắc là bắt buộc.
5. Với version được khai báo trực tiếp trong `Update` như trên, tránh phụ thuộc vào cách framework tự tăng version khi `@Version` tồn tại. **Không tăng version hai lần.**
6. Nếu cần lấy document mới ngay sau ghi, cân nhắc `findAndModify` với `ReturnDocument.AFTER` hoặc một cách lấy kết quả có điều kiện; vẫn phải tự đặt audit fields.
7. Nếu thao tác cần đúng một request mỗi `operationId`, còn phải có idempotency ledger/unique key; `updatedAt` không ngăn retry tăng state lần nữa.

### 7.1. Dùng thời gian ứng dụng hay thời gian server?

Với `Instant.now(clock)`, timestamp đến từ **đồng hồ instance Java**. Có thể chọn MongoDB operator `$currentDate` để ghi thời điểm theo **đồng hồ của MongoDB server** ở đường update:

```java
Update update = new Update()
    .set("status", "PAID")
    .currentDate("updatedAt")
    .inc("version", 1);
```

Ở ví dụ thứ hai, cần thiết kế riêng `updatedBy` và `paidAt` theo yêu cầu nghiệp vụ. **Không coi thời gian server tự động là mốc thứ tự toàn cục tuyệt đối** giữa nhiều node, shard hoặc vùng. Dùng đồng hồ nào phải là chính sách nhất quán; nếu một số writer dùng Java clock, số khác dùng DB server clock, ý nghĩa của `updatedAt` có thể lệch trong cùng collection.

### 7.2. Khi cần “chỉ sửa nếu thực sự thay đổi”

Một `save` có thể vẫn cập nhật `updatedAt` dù nội dung nghiệp vụ không đổi. Với cập nhật trực tiếp, có thể thêm điều kiện trạng thái để ngăn no-op:

```java
Query query = Query.query(
    Criteria.where("_id").is(orderId)
        .and("tenantId").is(tenantId)
        .and("status").ne("PAID")
);

Update update = new Update()
    .set("status", "PAID")
    .set("updatedAt", Instant.now(clock));
```

Đây là **minh họa điều kiện no-op**, không phải cách chuyển trạng thái đủ an toàn nếu chỉ một số trạng thái được phép đi tới PAID. Với nghiệp vụ thanh toán, điều kiện `status=PENDING`, version, operationId và trạng thái thanh toán được xác nhận thường quan trọng hơn.

## 8. @Version bảo vệ lost update; updatedAt không nên dùng làm CAS duy nhất

Hai client có thể cùng đọc entity version 7:

```text
T0: name=Lan, status=PENDING, version=7, updatedAt=T0
A đọc phiên bản 7
B đọc phiên bản 7
B đổi status=PAID, save -> version=8
A vẫn giữ snapshot cũ, sửa name=Mai, save
```

Nếu repository dùng `@Version` qua đường save được hỗ trợ, thao tác A stale sẽ không âm thầm ghi đè bản mới; ứng dụng nhận lỗi optimistic locking theo semantics của framework và phải xử lý conflict. Tránh vô tình tạo một replacement document từ DTO thiếu field rồi `save` làm mất giá trị khác.

**Tại sao không dùng `updatedAt` như version?**

- BSON Date lưu thời gian theo **mili giây**, trong khi Java `Instant` có độ chính xác tới nano giây; hai update có thể cùng timestamp lưu.
- Clock giữa Java instances có thể lệch hoặc bị điều chỉnh.
- Backfill/migration có thể giữ nguyên `updatedAt` dù có thay đổi cấu trúc dữ liệu.
- Có writer update trực tiếp không sửa timestamp nếu chưa áp hợp đồng.
- Timestamp là **metadata về thời gian**, không phải bộ đếm atomic concurrency do database kiểm soát.

Nên có `@Version` hoặc điều kiện nghiệp vụ/compare-and-set riêng. Nếu tài liệu đòi “ai sửa gần nhất?”, `updatedBy`/audit event hỗ trợ câu hỏi đó; version chỉ giúp phát hiện thay đổi cạnh tranh.

### 8.1. Không dùng timestamp làm idempotency key

Gửi lại request sau khi timeout có thể tạo `updatedAt` mới dù business effect đã chạy ở request đầu. Nếu thao tác là tăng điểm, tăng số dư hoặc thêm phần tử mảng, retry không an toàn khi chỉ so `updatedAt`.

Dùng `operationId` ổn định và ràng buộc duy nhất/ledger phù hợp với transaction boundary. Nếu callback transaction có thể retry, **không gọi payment/email bên ngoài callback**. Auditing và idempotency là hai cơ chế giải quyết hai vấn đề khác nhau.

## 9. Mốc thời gian UTC, timezone và độ chính xác BSON Date

### 9.1. Ưu tiên Instant cho một thời điểm tuyệt đối

`Instant` trong Java biểu diễn một mốc trên trục thời gian UTC. MongoDB BSON Date biểu diễn số mili giây kể từ epoch. Vì vậy:

```java
import java.time.Instant;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;

Instant persistedInstant = Instant.parse("2026-11-29T02:00:00Z");

String localText = DateTimeFormatter
    .ofPattern("dd/MM/yyyy HH:mm:ss")
    .withZone(ZoneId.of("Asia/Ho_Chi_Minh"))
    .format(persistedInstant);

// Chỉ chuyển sang múi giờ khi hiển thị.
// Persist giá trị thời điểm, không persist chuỗi đã format theo locale.
```

`LocalDateTime` không mang thông tin timezone/offset. Nếu lưu `2026-11-29 09:00` mà không nói timezone, hệ ở quốc gia khác không biết nó có phải cùng một thời điểm với `2026-11-29T02:00:00Z`. Khi API nhận chuỗi thời gian, yêu cầu offset/UTC rõ ràng và validate định dạng.

### 9.2. MongoDB BSON Date có precision mili giây

Ví dụ:

```java
Instant original = Instant.parse("2026-11-29T02:00:00.123456789Z");
Instant atMillis = original.truncatedTo(
    java.time.temporal.ChronoUnit.MILLIS
);

// Original có 123456789 nanosecond; BSON Date chỉ mang millisecond.
System.out.println(atMillis); // 2026-11-29T02:00:00.123Z
```

Trong hệ thực tế, cách map Java time sang BSON phụ thuộc mapping/converter/configuration driver; nhưng **kiểu BSON Date chỉ chứa mili giây**. Đừng viết unit test yêu cầu round-trip giữ nguyên nanosecond. Nếu phải đo thời gian độ phân giải cao trong phân tích sự kiện, cân nhắc thêm sequence hoặc representation riêng; không biến `updatedAt` thành đồng hồ sắp xếp tuyệt đối.

### 9.3. Đồng bộ đồng hồ nhiều instance

Một ứng dụng có instance A nhanh 500 ms và instance B chậm 700 ms:

```text
A tạo document lúc 10:00:00.500 theo clock A
B cập nhật sau 100 ms thực nhưng ghi 09:59:59.300 theo clock B
=> updatedAt < createdAt dù thao tác sửa xảy ra sau.
```

NTP/chrony và giám sát clock skew giúp giảm lệch, nhưng đồng bộ đồng hồ không tự tạo thứ tự commit toàn cục. Nếu cần sắp xếp các mutation theo quan hệ nhân quả, dùng `version`, sequence/event log hoặc token được thiết kế phù hợp. Với truy vấn danh sách sort theo `updatedAt`, thêm `_id` làm tie-breaker và xác định semantics trong bối cảnh cập nhật đồng thời.

## 10. Giữ tính bất biến của createdAt và createdBy

Về mặt nghiệp vụ, `createdAt` và `createdBy` thường **chỉ được gán một lần** lúc tạo aggregate và không được người dùng sửa qua PATCH. Nhưng annotation Spring Data **không tự cấm** các writer khác thay chúng.

Ví dụ sai:

```java
// Không chấp nhận "createdAt" từ JSON patch của client.
Update patch = new Update()
    .set("createdAt", clientSuppliedValue);
```

Hướng an toàn:

- DTO request không có `createdAt`, `createdBy`, `updatedAt`, `updatedBy` như field do client quyết định.
- Cho phép API GET trả metadata phù hợp phân quyền, nhưng bỏ hoặc reject metadata được client gửi vào update.
- Chỉ đặt created fields khi insert. Với upsert, có thể dùng `$setOnInsert` cho created fields và `$set` cho last-modified fields; xác định rõ schema/unique key.
- Nếu import dữ liệu lịch sử, dùng một luồng migration có quyền riêng, trường nguồn gốc dữ liệu và đối soát.
- Định nghĩa chính sách khi tài khoản người tạo bị xóa: actor ID có thể được ẩn danh hóa theo yêu cầu, không tùy tiện làm giả danh tính.

### 10.1. Upsert cần phân biệt thời điểm tạo và sửa

Ví dụ dùng `MongoTemplate.upsert` khi nghiệp vụ thật sự cho phép “có thì cập nhật, chưa có thì tạo”:

```java
Instant now = Instant.now(clock);

Query key = Query.query(
    Criteria.where("tenantId").is(tenantId)
        .and("externalId").is(externalId)
);

Update change = new Update()
    .set("status", newStatus)
    .set("updatedAt", now)
    .set("updatedBy", actor)
    .setOnInsert("createdAt", now)
    .setOnInsert("createdBy", actor);

var result = mongoTemplate.upsert(
    key, change, OrderDocument.class
);
```

Cần unique compound index phù hợp trên `tenantId + externalId` để hai request đồng thời không tạo hai đơn hàng logic. `setOnInsert` chỉ được áp dụng khi tạo mới; đừng giả định việc gọi `upsert` tự mang theo entity callback như `repository.save`. Nếu có `@Version` hoặc schema mặc định riêng, phải thiết kế cách khởi tạo/increment version cho đường upsert đúng với provider/framework.

**Cảnh báo:** `upsert(true)` là một quyết định nghiệp vụ; API “sửa đơn đã tồn tại” không nên bật upsert chỉ để tránh `matchedCount=0` khi version mismatch hoặc sai tenant.

## 11. Auditing với partial update, bulk update và migration

### 11.1. Bulk update không phải hàng nghìn lần repository.save

Khi cần đánh dấu 100.000 đơn quá hạn, có thể dùng `updateMulti` hoặc bulk operation để giảm số round-trip; nhưng không kỳ vọng framework tự chạy entity auditing từng bản ghi.

```java
Instant now = Instant.now(clock);

Query expired = Query.query(
    Criteria.where("status").is("PENDING")
        .and("expiresAt").lt(now)
);

Update patch = new Update()
    .set("status", "EXPIRED")
    .set("updatedAt", now)
    .set("updatedBy", "system:expiry-job");

var result = mongoTemplate.updateMulti(
    expired, patch, OrderDocument.class
);

long matched = result.getMatchedCount();
long modified = result.getModifiedCount();
```

`updateMulti` không tự tạo transaction toàn bộ tập document; từng document có phạm vi atomicity riêng. Nếu job chết giữa chừng, có thể chỉ một phần đã được cập nhật. Khi chạy lại, predicate `status=PENDING` giúp giảm ghi lặp; vẫn phải xét trạng thái cạnh tranh với một payment job vừa thay trạng thái. Nếu tài liệu yêu cầu timestamp riêng cho mỗi record, lấy một `now` cho cả batch là chủ đích **batch processing time**, không phải thời điểm từng record được sửa chính xác tới mili giây.

### 11.2. Migration không nên xóa lịch sử thời gian gốc

Giả sử chuyển field `buyerName` sang `displayName`. Nếu chỉ là sửa cấu trúc kỹ thuật, có hai lựa chọn policy:

- **Giữ `updatedAt`:** Chỉ đại diện cho thay đổi nghiệp vụ; migration phải ghi `migratedAt`/`schemaVersion` riêng.
- **Cập nhật `updatedAt`:** Mọi thay đổi lưu trữ đều được xem là sửa; khi đó danh sách “vừa được chỉnh sửa” có thể bỗng hiển thị hàng triệu bản ghi dù người dùng không tác động.

Không có một câu trả lời đúng cho mọi sản phẩm. Cần **định nghĩa trong hợp đồng**, ghi migration ID, version, thời điểm chạy, danh sách field, kế hoạch backfill, và kiểm chứng rằng `createdAt`/`createdBy` không bị ghi đè.

Với dữ liệu import từ hệ cũ:

```json
{
  "_id": "legacy-4242",
  "originalCreatedAt": "2024-04-01T10:00:00Z",
  "importedAt": "2026-11-29T02:00:00Z",
  "sourceSystem": "legacy-crm"
}
```

Nếu xác định `createdAt` của MongoDB là **thời điểm import**, giá trị đó không phải thời điểm khách hàng được tạo từ 2024. Nếu business muốn `createdAt` biểu thị creation time gốc, phải import từ nguồn có bằng chứng hoặc đánh dấu unknown thay vì bịa timestamp.

### 11.3. Đường ghi của dịch vụ ngoài Spring

Một số hệ dùng MongoDB Java Sync Driver trực tiếp, script `mongosh`, ETL hoặc consumer không chạy trong Spring Data. Chúng sẽ không áp dụng `@CreatedDate`/`@LastModifiedDate` trên class trong ứng dụng khác. Cần **hợp đồng schema và writer audit** chung ở ranh giới dữ liệu, chứ không chỉ đặt annotation ở service chính.

## 12. Reactive MongoDB auditing và propagation của actor

Khi dùng Spring Data MongoDB Reactive, phải chọn cơ chế auditing **reactive** phù hợp, ví dụ `@EnableReactiveMongoAuditing` cùng `ReactiveAuditorAware<T>` và reactive context. Không mặc định `SecurityContextHolder` kiểu ThreadLocal hoạt động đúng qua mọi operator reactive.

Luồng khái niệm:

```text
Reactive HTTP request
    -> Reactor Context / authenticated principal
    -> ReactiveAuditorAware
    -> ReactiveMongoRepository.save(entity)
    -> auditing callback
    -> MongoDB reactive driver
```

Nếu context bị mất khi chuyển thread hoặc khi job chạy ngoài request, `createdBy`/`updatedBy` có thể thiếu hoặc sai. Cần thử cả đường có người dùng, anonymous, background job và queue consumer. Không lấy actor bằng cách gọi blocking security API bên trong reactive chain rồi hy vọng mọi scheduler cho cùng ThreadLocal.

**Không trộn synchronous và reactive auditing như các annotation thần kỳ:** Cả hai cùng biểu diễn metadata, nhưng cơ chế truyền ngữ cảnh và callbacks được cấu hình theo loại repository/template thực tế.

## 13. Timestamps không phải lịch sử thay đổi bất biến

Một document sau ba lần sửa:

```json
{
  "_id": "ord-104",
  "status": "CANCELLED",
  "createdAt": "2026-11-29T02:00:00Z",
  "updatedAt": "2026-11-29T02:16:00Z",
  "createdBy": "user-42",
  "updatedBy": "service:order-cancel"
}
```

Không thể suy ra:

- Trước đó status là `PAID` hay `PENDING`.
- Ai đã sửa `shipping.city` và lúc nào.
- Một callback đã chạy lại và ghi `updatedAt` mới bao nhiêu lần.
- Có event thanh toán hoặc thông báo nào đã được phát thành công.
- Có ai chỉnh trực tiếp document ngoài Spring Data hay không.

### 13.1. Khi cần audit trail thực sự

Hệ thống có thể cần một collection `order_audit_events` riêng:

```json
{
  "_id": "audit-event-998",
  "operationId": "req-104",
  "aggregateId": "ord-104",
  "tenantId": "tenant-a",
  "eventType": "ORDER_STATUS_CHANGED",
  "fromStatus": "PAID",
  "toStatus": "CANCELLED",
  "actorId": "service:order-cancel",
  "occurredAt": "2026-11-29T02:15:58Z",
  "recordedAt": "2026-11-29T02:16:00Z",
  "aggregateVersion": 9
}
```

Thiết kế history cần trả lời: ai có quyền đọc, giữ bao lâu, có dữ liệu cá nhân không, có cho sửa/xóa không, có chống trùng bằng `operationId` không, và sự kiện được ghi **cùng transaction với aggregate** hay chỉ gửi sau đó? Nếu lưu entity + audit event trong **cùng MongoDB transaction** khi cần atomicity nhiều document, phải xét topology và chi phí; nếu phát event bên ngoài, dùng outbox và consumer idempotent.

MongoDB Change Streams cũng có thể theo dõi thay đổi trong những topology/điều kiện hỗ trợ, nhưng **không tự thay thế** một audit trail có retention bất biến theo chính sách: cần quan tâm event resume token, pre/post images, retention oplog, lag consumer và việc backfill khi nguồn sự kiện không còn. Chỉ có `@LastModifiedDate` vẫn không đủ.

### 13.2. Auditing không đồng nghĩa độ bền, tính xác thực và bất biến

- Database có thể lưu `updatedAt` dù write concern chưa đạt mức bền/replication theo yêu cầu.
- Actor string có thể do ứng dụng tự gán hoặc giả mạo nếu authorization yếu.
- Admin có quyền write MongoDB có thể chỉnh cả `createdAt`/`updatedAt` nếu không có kiểm soát.
- Backup/replica có thể sao chép cả một timestamp sai.
- Nếu mục tiêu pháp lý cần log chống chỉnh sửa, phải thiết kế access control, tách quyền, append-only/immutable storage và quy trình đối soát độc lập phù hợp.

## 14. Soft delete, TTL và vòng đời dữ liệu

Một đơn hàng có thể có `createdAt`, `updatedAt`, `deletedAt` và `expiresAt` đồng thời:

| Field | Vai trò | Nên bị ảnh hưởng khi |
| --- | --- | --- |
| `createdAt` | Tạo aggregate lần đầu | Chỉ khi insert hợp lệ |
| `updatedAt` | Lần thay đổi theo policy | Business update hoặc thao tác ghi đã được định nghĩa |
| `deletedAt` | Soft delete được yêu cầu/xác nhận | Chuyển sang trạng thái xóa mềm |
| `expiresAt` | Thời điểm dự kiến dọn dẹp | Quy tắc retention độc lập |
| `purgedAt` ở audit log/operation ledger | Đã hoàn tất hard delete tại những nơi được quản lý | Quy trình purge xác nhận đủ phạm vi |

Ví dụ soft delete bằng update trực tiếp:

```java
Instant now = Instant.now(clock);
Query q = Query.query(
    Criteria.where("_id").is(orderId)
        .and("tenantId").is(tenantId)
        .and("deletedAt").is(null)
        .and("version").is(expectedVersion)
);

Update u = new Update()
    .set("deletedAt", now)
    .set("updatedAt", now)
    .set("updatedBy", actor)
    .inc("version", 1);

var result = mongoTemplate.updateFirst(q, u, OrderDocument.class);
```

Ở MongoDB, predicate `{deletedAt: null}` có thể khớp cả **field thiếu** và **field explicit null**; ví dụ chỉ hợp lệ nếu cả hai nghĩa là “chưa bị soft delete” theo schema. Nếu cần phân biệt, dùng `$exists`/`$type` phù hợp.

**TTL index** có thể tự dọn document theo ngày, nhưng TTL monitor chạy bất đồng bộ; không lấy mốc xóa vật lý làm `deletedAt` nghiệp vụ và không mặc định document sẽ biến mất đúng mili giây `expiresAt`. Khi purge, metadata auditing trong document cũng bị xóa; audit log/backup có retention riêng phải đáp ứng chính sách pháp lý và bảo mật.

## 15. Idempotency, retry và dấu thời gian sau timeout

Nếu API cập nhật trạng thái đơn rồi mất response:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Java API
    participant M as MongoDB
    C->>A: POST confirm, operationId=R42
    A->>M: Conditional update + audit fields
    M->>M: Commit theo write concern
    M--xA: ACK bị mất
    A-->>C: Timeout hoặc trạng thái chưa rõ
    C->>A: Retry với cùng operationId=R42
    A->>M: Tra trạng thái/ledger theo R42
    M-->>A: Kết quả đã commit nếu đối soát được
    A-->>C: Trả kết quả gốc, không thay timestamp vô cớ
```

**Không thể suy từ `updatedAt` đã đổi thành `now` rằng request nào gây ra sự thay đổi.** Hai thao tác khác nhau có thể xảy ra trong cùng mili giây; một retry có thể lại đổi `updatedAt` hoặc ghi thêm audit event.

Thiết kế tốt:

1. Ứng dụng nhận `operationId` từ client hoặc tạo một ID ổn định trước attempt đầu tiên.
2. Store nguồn sự thật giữ operation ledger/unique constraint phù hợp, cùng fingerprint của payload.
3. Thay đổi business state và operation result được commit nguyên tử trong phạm vi MongoDB nếu nghiệp vụ đòi hỏi.
4. Retry cùng `operationId` kiểm tra kết quả đã commit; không thực thi business side effect lần hai.
5. Khi timeout và không xác minh được, trả `UNKNOWN/PENDING` và endpoint đối soát, không bịa “chưa ghi”.
6. `createdAt` và `updatedAt` mô tả thời gian theo policy, **không** thay thế operation identity.

Nếu có nhiều kho MongoDB + Redis + Cassandra + Neo4j, timestamp của từng projection có thể khác nhau do replication/consumer lag. Không có một `updatedAt` chung tạo giao dịch nguyên tử xuyên bốn hệ; cần source of truth, outbox/saga và cơ chế idempotent để đồng bộ.

## 16. Kiểm thử auditing: không chỉ xem annotation có tồn tại

Test nên chạy với Spring Data auditing thật sự được bật, dùng MongoDB test instance/embedded strategy phù hợp môi trường được phép. Chỉ unit test getter của `@CreatedDate` không chứng minh callback hoạt động.

### 16.1. Kịch bản integration test tạo rồi sửa

```java
// Pseudocode integration test, repository và audit test config đã inject.
Instant t1 = Instant.parse("2026-11-29T02:00:00Z");
testClock.setInstant(t1);

OrderDocument created = repository.save(
    new OrderDocument("ord-test-1", "tenant-a", "PENDING")
);

assertNotNull(created.getCreatedAt());
assertEquals(t1, created.getCreatedAt());
Long versionAfterInsert = created.getVersion();

Instant t2 = Instant.parse("2026-11-29T02:01:00Z");
testClock.setInstant(t2);

created.setStatus("PAID");
OrderDocument updated = repository.save(created);

assertEquals(t1, updated.getCreatedAt());
assertEquals(t2, updated.getUpdatedAt());
assertTrue(updated.getVersion() > versionAfterInsert);
```

`testClock` là **controllable clock test fixture** được nối vào bean `DateTimeProvider`; đây là pseudocode tập trung vào assertion, không phải test chạy độc lập nếu chưa có repository/test config. Dùng timestamp nguyên mili giây để so sánh với BSON Date. Nếu cần so `@CreatedBy`/`@LastModifiedBy`, inject auditor test lần lượt là `user:A` và `user:B`, xác minh createdBy không đổi, updatedBy đổi theo actor B.

### 16.2. Ma trận kiểm thử tối thiểu

| Test | Dàn dựng | Kỳ vọng |
| --- | --- | --- |
| Create mới qua repository | Auditing bật, clock T1, actor A | `createdAt=T1`, `createdBy=A`, version hợp lệ |
| Lần tạo đầu | Kiểm tra `updatedAt` theo cấu hình `modifyOnCreate` | Kết quả đúng hợp đồng, không mặc định null |
| Save lần hai | Clock T2, actor B, cập nhật status | `createdAt` giữ T1; `updatedAt=T2`; updatedBy=B |
| Partial update qua template | `updateFirst` chỉ sửa status, không đặt audit | Test chứng minh framework **không tự bảo đảm** audit update |
| Partial update đúng | Thêm `updatedAt` và `updatedBy` tường minh | Timestamp và actor mới chính xác; created fields nguyên |
| Raw driver/bulk | Script update không có audit policy | Phát hiện record bị bỏ sót khi lọc theo updatedAt |
| Time precision | `Instant` có nanosecond | Round-trip BSON Date theo millisecond |
| Nhiều instance lệch clock | Clock A nhanh, B chậm | Không lấy timestamp làm optimistic version |
| No-op hoặc retry | Gửi lệnh giống nhau hai lần | `updatedAt` thay đổi/không thay theo **policy đã khai báo** |
| Stale version | Hai caller cùng đọc version 7 | Stale save bị chặn theo optimistic locking |
| Đường upsert mới và cũ | Cùng key có unique index | `createdAt` chỉ đặt lúc insert, `updatedAt` theo policy |
| Anonymous/background job | Không có HTTP security context | Actor rõ nguồn gốc hoặc được xử lý như thiếu actor có chủ đích |
| Reactive context | Save trong Reactor chain | Auditor từ reactive context, không nhầm ThreadLocal |
| Backfill lịch sử | Import record nguồn cũ có creation time | Không ghi đè thời gian nguồn hoặc gán sai nghĩa |
| Soft delete và TTL | Update `deletedAt`/`expiresAt` | Phân biệt thời điểm nghiệp vụ và dọn dẹp vật lý |
| Timeout sau commit | Chặn ACK, retry cùng operationId | Không tạo event hay tăng version vô cớ khi đã áp dụng |
| Multi-tenant | Người A tìm/sửa bản ghi của tenant B | Không thể truy cập/sửa metadata của tenant khác |

Cần đọc document từ MongoDB sau thao tác để xác minh **giá trị được persist**, không chỉ object Java có field đã được callback đặt. Với nhiều replica, read concern/read preference có thể ảnh hưởng thời điểm nhìn thấy; test hợp đồng đọc sau ghi phải chọn chính sách tương thích.

## 17. Quan sát, bảo mật và retention của metadata auditing

Các field actor và timestamp giúp quan sát luồng ghi, nhưng cũng tạo dữ liệu cần quản lý:

- `createdBy`/`updatedBy` có thể là định danh cá nhân; áp policy phân quyền, masking và retention.
- Không cho client sửa created/updated metadata; chỉ từ nguồn đã xác thực và actor context.
- Với background job, gắn actor hệ thống rõ ràng, `operationId`, version và log kết quả.
- Theo dõi đường ghi không tự đặt `updatedAt` bằng kiểm thử hoặc code review; có thể thêm instrumentation ở repository/service.
- Nếu dùng `updatedAt` làm filter đồng bộ tăng dần, cần xử lý nhiều document trùng timestamp, clock skew, update lùi thời gian, paging/CDC và checkpoint; không dùng “`updatedAt > lastSeen`” một mình rồi khẳng định không bỏ sót.
- Dùng `createdAt`/`updatedAt` cho retention chỉ khi policy phù hợp; TTL xóa dữ liệu theo thời gian có thể làm mất thông tin audit trong document.
- Index trên `updatedAt` có thể tăng tốc “recently changed” nhưng cũng làm tăng chi phí ghi vì field thay đổi thường xuyên. Đánh giá `explain`, selectivity và p95/p99.
- Auditing không thay thế backup; backup có thể chứa giá trị sai sau khi lỗi đã được replicate. Cần restore được kiểm chứng khi dữ liệu lịch sử quan trọng.

### 17.1. Ví dụ query đồng bộ theo cập nhật gần đây

Nếu dùng timestamp để quét batch:

```javascript
db.orders.find({
  tenantId: "tenant-a",
  updatedAt: { $gte: ISODate("2026-11-29T00:00:00Z") }
})
.sort({ updatedAt: 1, _id: 1 })
.limit(200);
```

Index ứng viên:

```javascript
db.orders.createIndex(
  { tenantId: 1, updatedAt: 1, _id: 1 },
  { name: "ix_orders_tenant_updated" }
);
```

Query này đọc theo metadata audit, **không phải bảo đảm CDC không mất event**: khi updatedAt có thể bị lùi, commit muộn mang timestamp cũ, hay quét nhiều page trong lúc có ghi đồng thời, có thể bỏ sót hoặc đọc lặp. Nếu cần feed chính xác, cân nhắc Change Streams/resume token hoặc outbox. Nếu chỉ cần polling gần đúng, dùng overlap window, dedupe ID/version và test dữ liệu đến muộn.

## 18. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân cần kiểm tra | Cách sửa/kiểm chứng |
| --- | --- | --- |
| `createdAt`/`updatedAt` luôn null | Chưa bật auditing; entity không đi qua mapping callbacks; cấu hình bean sai | Kiểm tra `@EnableMongoAuditing` và integration test repository |
| `createdBy` null nhưng dates có | `AuditorAware` không có authentication/job context | Dùng provider đúng, kiểm tra quyền; không gán fake user |
| `updatedAt` không đổi sau `updateFirst` | Update definition không tự chạy entity auditing | Đặt `updatedAt` và `updatedBy` tường minh |
| Update bằng mongosh không ghi timestamp | Script nằm ngoài Spring Data | Chuẩn hóa audit contract cho migration/admin |
| `updatedAt < createdAt` | Clock skew, migration hoặc logic source time khác nhau | Đồng bộ clock, xác định provenance; dùng version cho ordering |
| Java timestamp lệch vài nano sau readback | BSON Date chỉ chính xác tới millisecond | Test chuẩn hóa tới mili giây |
| `updatedAt` bị đổi dù status không đổi | `save`/callback chạy trên no-op hoặc retry | Quy định policy no-op, tránh ghi lại không cần thiết |
| `createdAt` của import toàn bằng hôm nay | Import gán thời điểm ingestion như origin | Tách `originalCreatedAt` và `importedAt` |
| Hai save làm mất dữ liệu | Detached entity/DTO thiếu field, thiếu optimistic locking | Cập nhật từng field, `@Version` và CAS |
| Actor là người dùng sai | Dùng ThreadLocal cũ, background job thiếu context | Truyền actor/job identity đúng và test async |
| Query theo `updatedAt` bỏ sót document | Writer không cập nhật, clock skew, pagination sai | Kiểm tra đường ghi, overlap/dedupe hoặc CDC |
| History không biết giá trị cũ | Chỉ có last-modified metadata | Dùng audit event/history/outbox |
| TTL xóa audit metadata | Document bị hard delete/expire | Thiết kế retention và audit log độc lập |
| Trong MongoDB có string và Date cho cùng field | Schema migration không đồng nhất | Chuẩn hóa BSON type, validation, backfill |
| Retry POST tạo nhiều lịch sử sửa | Thiếu operationId hoặc callback có side effect ngoài store | Idempotency ledger, outbox và result replay |

## 19. Bài tập thực hành

**Bối cảnh:** Hệ thống Java dùng Spring Data MongoDB lưu đơn hàng. Một số yêu cầu đi qua `MongoRepository.save`, một số đổi trạng thái bằng `MongoTemplate.updateFirst`, job hết hạn dùng bulk update, còn một dịch vụ cũ ghi trực tiếp MongoDB Java Driver. Ngoài ra, Redis cache, Cassandra event log và Neo4j graph được cập nhật bất đồng bộ.

### Bài tập A — Định nghĩa timestamp

Đặt ý nghĩa cho các field:

```text
createdAt
updatedAt
orderedAt
paidAt
importedAt
deletedAt
expiresAt
createdBy
updatedBy
aggregateVersion
operationId
```

Với mỗi field, nêu ai được phép ghi, khi nào gán lần đầu, có được đổi không, kiểu Java/BSON và field nào chỉ mang metadata còn field nào là **business event**. Nêu ít nhất hai tình huống `paidAt` khác `updatedAt`.

### Bài tập B — Cấu hình và mapping

1. Tạo `@EnableMongoAuditing`, `AuditorAware<String>` và `DateTimeProvider` dùng `Clock`.
2. Tạo `OrderDocument` với `@Id`, `@CreatedDate`, `@LastModifiedDate`, `@CreatedBy`, `@LastModifiedBy`, `@Version`.
3. Viết repository tạo mới, sửa trạng thái và test với clock T1/T2.
4. Thử anonymous request và background job để kiểm tra actor không sai.
5. Cho hai client cùng update một entity version 7, xác minh stale save không ghi đè.

### Bài tập C — Tìm khoảng trống auditing

Viết hai đường ghi:

```text
A: repository.save(entity)
B: mongoTemplate.updateFirst(query, update, OrderDocument.class)
```

So sánh `createdAt`, `updatedAt`, `updatedBy` sau mỗi đường. Sau đó sửa B để gán audit metadata và version trong cùng thao tác nguyên tử, với filter `tenantId`/ID/status/version. Test rằng `createdAt` và `createdBy` vẫn giữ nguyên.

### Bài tập D — Migration, time precision và history

1. Import 10.000 đơn lịch sử với `originalCreatedAt` khác `importedAt`.
2. Giải thích vì sao không được suy thời điểm tạo từ `ObjectId` hay timestamp import khi có nguồn sự thật khác.
3. Test round-trip `Instant` có nanosecond và BSON Date mili giây.
4. Xây collection audit event cho thay đổi trạng thái, giữ actor, operationId, version trước/sau và time source.
5. Mô phỏng timeout sau commit, retry cùng operationId; tránh ghi thêm audit event cho cùng business effect.

### Bài tập E — Truy vấn theo updatedAt

Thiết kế query lấy 200 đơn được sửa gần đây theo tenant, sort `updatedAt ASC, _id ASC`, index phù hợp và cursor paging. Thảo luận những trường hợp polling dựa duy nhất vào updatedAt có thể bỏ sót dữ liệu; nếu cần không mất event, đề xuất outbox hoặc Change Streams và nêu điều kiện triển khai.

**Tiêu chí chấm:** Người học phải phân biệt timestamp persistence với business event, chứng minh được auditing hoạt động **đúng trên những đường ghi thực tế**, không mất metadata tạo gốc, và xử lý đồng thời/retry mà không dựa mù vào thời gian.

## 20. Checklist trước khi đưa auditing vào production

- [ ] Mỗi timestamp có **ý nghĩa sự kiện**, nguồn thời gian và policy ghi rõ ràng.
- [ ] Phân biệt `createdAt`, `updatedAt`, `orderedAt`, `paidAt`, `ingestedAt`, `deletedAt`, `expiresAt`.
- [ ] Spring Data Mongo auditing được bật và integration test xác minh persistence callbacks.
- [ ] `AuditorAware`/`ReactiveAuditorAware` phù hợp loại application, actor context không bị mất ở background/reactive flows.
- [ ] `createdAt`/`createdBy` là metadata tạo gốc; không lấy từ PATCH body và không tự ghi đè khi sửa.
- [ ] Chọn policy `@LastModifiedDate` trên create và no-op save; có test.
- [ ] Mọi đường ghi ngoài `save` (updateFirst, updateMulti, bulk, raw driver, migration) tự tuân thủ quy tắc auditing.
- [ ] `Instant`/BSON Date và quy tắc UTC, precision millisecond, timezone hiển thị được thống nhất.
- [ ] Đồng hồ nhiều instance được giám sát; không dùng timestamp làm version hoặc thứ tự commit tuyệt đối.
- [ ] Có `@Version`/CAS và idempotency cho thao tác có nguy cơ race/retry.
- [ ] Upsert phân biệt `$setOnInsert` cho created fields và update fields khi cần.
- [ ] Migration lịch sử lưu provenance, không biến thời điểm import thành thời điểm tạo nguồn khi sai nghĩa.
- [ ] Soft delete, TTL, hard delete, backup và retention có mốc thời gian riêng.
- [ ] Nếu cần lịch sử thay đổi, có audit event/outbox và cơ chế lưu bền + đối soát; không chỉ dựa `updatedBy`.
- [ ] Actor data/PII, log, audit history và API được phân quyền theo tenant.
- [ ] Có test no-op, clock skew, replica lag, bulk, anonymous actor, concurrent save và timeout sau commit.
- [ ] Index/query `updatedAt` được kiểm tra với dữ liệu thật; polling có chính sách tránh bỏ sót hoặc dùng CDC.
- [ ] Tác động ghi metadata tới chi phí index, storage, SLO và operational monitoring được đánh giá.

**Tiêu chí hoàn thành:** Khi nhìn vào `createdAt`, `updatedAt`, `createdBy` và `updatedBy` của một MongoDB document, người thiết kế phải giải thích được **chúng được ghi ở đường thao tác nào**, **đồng hồ và actor từ đâu**, **là sự kiện kỹ thuật hay sự kiện nghiệp vụ**, **có bị bỏ sót khi update trực tiếp hay không**, và **tại sao chúng không thay thế version, idempotency hoặc audit history**. Khi những điều này được định nghĩa và kiểm chứng, Spring Data MongoDB auditing mới trở thành metadata đáng tin cậy thay vì những field timestamp chỉ có vẻ chính xác.

