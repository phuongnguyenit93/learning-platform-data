# @Version và kiểm soát cập nhật đồng thời

## 1. Vấn đề: hai người cùng sửa một đơn hàng

Giả sử ứng dụng Java có hai người dùng cùng mở đơn `O-1024` trong trạng thái `PENDING`. Nhân viên A xác nhận thanh toán; nhân viên B hủy đơn dựa trên màn hình đã mở trước đó. Nếu cả hai dùng chuỗi `findById → sửa object → save` mà không có cơ chế kiểm soát cập nhật đồng thời, một lần lưu có thể ghi đè thay đổi của người còn lại.

~~~text
T0  MongoDB: { _id:"O-1024", status:"PENDING" }
T1  A đọc PENDING
T2  B đọc PENDING
T3  A lưu PAID
T4  B lưu CANCELLED từ snapshot cũ
T5  MongoDB: CANCELLED; thay đổi của A bị ghi đè
~~~

Đây là **lost update**. MongoDB bảo đảm tính nguyên tử của một thao tác cập nhật trên **một document**, nhưng điều đó **không ngăn** client ghi lại một bản object đã lỗi thời sau khi client khác cập nhật.

Spring Data MongoDB có cơ chế **optimistic locking** với annotation **`@Version`**. Khi một entity đã lưu được cập nhật qua những API hỗ trợ versioning, Spring Data đưa version đã đọc vào điều kiện của lệnh ghi. Nếu document trong database đã có version khác, thao tác không được áp dụng như một bản ghi đè im lặng.

Đây là bài thuộc chương **Spring Data MongoDB** trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Module học cách Java truy cập các kho NoSQL document, key–value, wide-column và graph gồm MongoDB, Redis, Cassandra, Neo4j, đồng thời đánh giá chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi. Bài này đi sâu vào **kiểm soát đồng thời tại MongoDB** bằng repository, template, transaction, phiên bản dữ liệu và ánh xạ HTTP; các kho còn lại xuất hiện trong các trường hợp cache/read model và cập nhật nhiều nơi.

**Sau bài học, bạn có thể** phân tích lost update, tạo entity có `@Version`, hiểu cách `save` phát hiện xung đột, viết conditional update với `MongoTemplate`, phân loại optimistic conflict với không tìm thấy/timeout, thử nghiệm hai writer đồng thời và chọn chiến lược retry/transaction phù hợp.

## 2. Cơ chế compare-and-set (CAS) với version

Giả sử document MongoDB đang có:

~~~javascript
{
  _id: "O-1024",
  status: "PENDING",
  version: NumberLong(7)
}
~~~

Một phép cập nhật có điều kiện theo version:

~~~javascript
db.orders.updateOne(
  { _id: "O-1024", version: NumberLong(7) },
  {
    $set: { status: "PAID" },
    $inc: { version: NumberLong(1) }
  }
)
~~~

Điều kiện **version bằng 7** và thay đổi **status + version** được thực hiện như một thao tác cập nhật nguyên tử trên **cùng document**. Nếu request A thắng, version thành 8; request B dùng expected version 7 sẽ không còn match. Spring Data thực hiện ý tưởng tương tự khi lưu các entity có `@Version` qua API hỗ trợ.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant DB as MongoDB
    participant B as Request B
    A->>DB: Read Order
    DB-->>A: PENDING, v7
    B->>DB: Read Order
    DB-->>B: PENDING, v7
    A->>DB: Update WHERE version=7, set PAID, bump v8
    DB-->>A: APPLIED
    B->>DB: Update WHERE version=7, set CANCELLED
    DB-->>B: NOT_MATCHED
    Note over DB: Giữ trạng thái PAID, v8
~~~

| Thuộc tính | Atomic update đơn thuần | Optimistic locking theo version |
|---|---|---|
| Lệnh sửa một document có nguyên tử? | Có theo semantics MongoDB | Dựa trên tính nguyên tử đó |
| Từ chối snapshot cũ? | Không, nếu chỉ filter theo ID | Có, nếu query giữ expected version |
| Bảo vệ hai document cùng lúc? | Không | Không |
| Bảo vệ luật chuyển trạng thái? | Không tự động | Không tự động |
| Buộc mọi replica/cache đọc bản mới ngay? | Không | Không |
| Chống request được gửi lặp? | Không mặc định | Không mặc định |

Optimistic locking **không phải distributed lock** và không giữ khóa trong suốt thời gian người dùng mở màn hình. Nó phát hiện xung đột **tại thời điểm ghi**.

## 3. Annotation đúng và quy tắc version của Spring Data

Annotation sử dụng là **`org.springframework.data.annotation.Version`** của Spring Data Commons:

~~~java
import org.springframework.data.annotation.Version;
~~~

Nó **khác** `jakarta.persistence.Version` của JPA và không phải annotation của bộ `PojoCodecProvider` trong raw MongoDB Java Driver. Spring Data MongoDB dùng cơ chế mapping của framework để xử lý version cho một số thao tác persistence.

### 3.1. Khi lưu entity đã có trong database

1. Repository/template đọc entity gồm `id` và version hiện tại.
2. Application sửa các thuộc tính hợp lệ.
3. Khi gọi một `save` hỗ trợ optimistic locking, Spring Data đưa version đang có vào điều kiện lệnh cập nhật.
4. Nếu match, dữ liệu và version mới được lưu.
5. Nếu không match vì document đã đổi, Spring Data có thể ném **`OptimisticLockingFailureException`**, thay vì âm thầm ghi đè.

Ví dụ quy trình đọc version 7, lưu thành version 8, sau đó một bản copy version 7 cố lưu sẽ bị từ chối. **Tính đúng còn yêu cầu mọi writer khác cũng duy trì version**; một raw update bỏ qua version có thể phá cơ chế này.

### 3.2. Version khởi tạo: wrapper và primitive

Theo Spring Data MongoDB, với các kiểu version số thông dụng:

| Kiểu Java | Giá trị Java khi chưa đặt | Giá trị khởi tạo khi insert |
|---|---|---|
| `Long` (wrapper) | `null` | `0` |
| `long` (primitive) | `0` | `1` |

Ví dụ `@Version Long version` thường tiện hơn khi cần phân biệt object mới và object đã được lưu. Spring Data có quy tắc xác định entity mới dựa trên version/id; nếu code vô tình đặt version wrapper của entity đã tồn tại về `null`, framework có thể xử lý nó như entity **new**, dẫn đến insert/duplicate-key thay vì conflict mà developer mong đợi.

**Không tự gán lại version** trong controller hoặc business code. Version là metadata của storage, dùng để điều khiển cạnh tranh; nó không phải timestamp và không phải số thứ tự toàn hệ thống.

## 4. Entity Java có `@Id` và `@Version`

~~~java
import java.util.Date;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.mongodb.core.mapping.Document;

@Document(collection = "orders")
public class OrderDocument {
    @Id
    private String id;

    @Version
    private Long version;

    private String customerId;
    private String status;
    private Date updatedAt;

    public OrderDocument() {}

    public OrderDocument(String id, String customerId, String status) {
        this.id = id;
        this.customerId = customerId;
        this.status = status;
    }

    public String getId() { return id; }
    public Long getVersion() { return version; }
    public String getCustomerId() { return customerId; }
    public String getStatus() { return status; }
    public Date getUpdatedAt() { return updatedAt; }

    public void setStatus(String value) { status = value; }
    public void setCustomerId(String value) { customerId = value; }
    public void setUpdatedAt(Date value) { updatedAt = value; }
}
~~~

Đây là **storage entity** chứ không nhất thiết là domain aggregate. `@Id` ánh xạ field `id` sang BSON `_id`. `@Version` dùng field `version` làm optimistic locking token. Không có public setter cho version để ngăn application tự đặt version tùy ý; Spring Data có cơ chế ánh xạ field private phù hợp.

**Không nhầm bộ mapping:** `MongoRepository<OrderDocument,String>` dùng Spring Data MongoDB, còn `MongoCollection<OrderDocument>` của **MongoDB Java Sync Driver** dùng `CodecRegistry/PojoCodecProvider`. Raw driver không tự hiểu hành vi `@Version` của Spring Data chỉ vì class chứa annotation.

### 4.1. Domain guard vẫn là trách nhiệm application

Entity có setter `setStatus("PAID")` không chứng minh việc đổi trạng thái hợp lệ. Nếu đơn đã `CANCELLED`, một writer đọc version mới rồi đặt `PAID` vẫn có thể vượt qua kiểm tra version. Cần bảo vệ cả:

- **Version guard:** trạng thái không bị thay đổi kể từ khi đọc.
- **Business guard:** chỉ cho phép `PENDING → PAID` theo luật nghiệp vụ.
- **Authorization guard:** caller được phép cập nhật đúng đơn/tenant.

Version không thay thế các điều kiện này.

## 5. Dùng `MongoRepository` để lưu entity versioned

~~~java
import org.springframework.data.mongodb.repository.MongoRepository;

interface OrderRepository
    extends MongoRepository<OrderDocument, String> {
}
~~~

Một service có thể đọc rồi lưu:

~~~java
import java.util.Date;
import org.springframework.stereotype.Service;

@Service
public class OrderService {
    private final OrderRepository orders;

    public OrderService(OrderRepository orders) {
        this.orders = orders;
    }

    public OrderDocument markPaid(String orderId) {
        OrderDocument current = orders.findById(orderId)
            .orElseThrow(() -> new IllegalArgumentException(
                "Order does not exist"
            ));

        if (!"PENDING".equals(current.getStatus())) {
            throw new IllegalStateException(
                "Invalid transition to PAID"
            );
        }

        current.setStatus("PAID");
        current.setUpdatedAt(new Date());
        return orders.save(current);
    }
}
~~~

Nếu writer khác cập nhật version giữa `findById` và `save`, một đường save có hỗ trợ `@Version` sẽ từ chối snapshot cũ thay vì ghi đè. Trạng thái domain trong ví dụ được kiểm tra **trước** khi lưu, và version guard bảo vệ khoảng thời gian từ đọc đến ghi.

Phân biệt các kết quả:

- `findById` trả `Optional.empty()`: không tìm thấy trên đường đọc hiện tại.
- Trạng thái không phải `PENDING`: không đáp ứng business guard.
- `save` báo optimistic conflict: snapshot đã lỗi thời hoặc không còn document khớp.
- Timeout/exception truy cập: **không suy ra** chưa ghi; có thể chưa xác định kết quả.

Sau khi lưu thành công, nên dùng object được `save` trả về cho phản hồi API, không tự đoán version bằng cách sửa tay một snapshot Java.

## 6. Tranh chấp thực tế: một người thắng, một người xung đột

~~~mermaid
sequenceDiagram
    participant A as Worker A
    participant R as Spring repository
    participant B as Worker B
    participant DB as MongoDB
    A->>R: findById(O-1024)
    R->>DB: FIND
    DB-->>A: v7 PENDING
    B->>R: findById(O-1024)
    R->>DB: FIND
    DB-->>B: v7 PENDING
    A->>R: save(PAID, v7)
    R->>DB: UPDATE expected version=7
    DB-->>A: APPLIED v8
    B->>R: save(CANCELLED, v7)
    R->>DB: UPDATE expected version=7
    DB-->>B: No matching version
    R-->>B: OptimisticLockingFailureException
~~~

Đây là **xung đột dự kiến**, không phải bằng chứng MongoDB hỏng. Khi client phải ra quyết định quan trọng như hủy một đơn vừa thanh toán, nên tải trạng thái mới và đánh giá lại nghiệp vụ. Tự động ghi đè lên version mới chỉ để “retry cho thành công” có thể phá quyết định đúng của writer trước.

### 6.1. Optimistic concurrency và pessimistic locking

| Cách tiếp cận | Thời điểm xử lý xung đột | Đánh đổi |
|---|---|---|
| Optimistic locking | Khi ghi, dựa vào version | Ít giữ khóa lâu; có thể tăng conflict/retry khi hot document |
| Pessimistic locking/serialization | Trước hoặc trong thao tác, theo cơ chế khóa | Giảm xung đột khi được phối hợp đúng nhưng tăng chờ/chi phí |
| Server-side atomic operator | Phép thay đổi ngay trên server | Thích hợp phép tăng/thêm phần tử; vẫn cần guard invariant |
| Transaction nhiều document | Khi cần nhóm thay đổi commit cùng nhau | Chi phí cao hơn; isolation không tự giải mọi luật nghiệp vụ |

Không dùng Java `synchronized` như giải pháp chính khi có nhiều instance service: khóa JVM không điều khiển writer ở instance khác.

## 7. Exception optimistic locking và phân loại kết quả

Spring Data thường biểu diễn xung đột bằng:

~~~java
import org.springframework.dao.OptimisticLockingFailureException;
~~~

| Kết quả | Nguyên nhân | Xử lý phù hợp |
|---|---|---|
| **APPLIED** | Lệnh ghi có điều kiện thành công | Trả version/trạng thái mới |
| **NOT_FOUND** | Đường đọc có thẩm quyền không tìm thấy ID | Thường HTTP 404 |
| **VERSION_CONFLICT** | Entity phiên bản cũ cố cập nhật | Thường HTTP 409 hoặc 412 theo contract |
| **INVALID_TRANSITION** | Đơn không còn ở trạng thái cho phép | Từ chối nghiệp vụ, không retry mù |
| **DUPLICATE_KEY** | Insert vi phạm `_id`/unique index | Trả xung đột hoặc idempotent replay khi có bằng chứng |
| **UNKNOWN_OUTCOME** | Timeout sau khi lệnh có thể đã gửi | Đối soát theo command ID/nguồn |
| **STORE_UNAVAILABLE** | Lỗi kết nối, quyền, TLS, driver | Báo lỗi hạ tầng, không giả làm conflict |

**Không làm:**

~~~java
try {
    return orders.save(order);
} catch (RuntimeException ex) {
    return null; // Sai: nuốt cả conflict, network và codec.
}
~~~

Một optimistic failure có thể xuất hiện vì document đã bị **xóa** hoặc **thay version**. Nếu API phải phân biệt 404/409, có thể đọc lại nguồn theo read policy phù hợp. Nhưng giữa cập nhật thất bại và lần đọc lại, dữ liệu vẫn có thể đổi: không tự coi lần đọc lại là snapshot nguyên tử của lỗi vừa xảy ra.

## 8. Retry conflict: chỉ retry sau khi đọc lại và đánh giá lại

Có hai lớp tình huống:

**Quyết định do con người/nghiệp vụ:** hủy đơn, thanh toán, thay quyền. Khi conflict, tải dữ liệu mới và xác nhận transition còn hợp lệ. Không âm thầm ép ý định cũ vào version mới.

**Phép biến đổi có thể tính lại:** cập nhật metadata không ảnh hưởng quyền hoặc tính số liệu thống kê có hợp đồng rõ. Có thể dùng **bounded retry**, đọc lại mỗi lần, kiểm tra invariants và tránh side effect ngoài database.

~~~text
attempt 1:
  current = repository.findById(orderId)
  validate business rules on current
  update current
  try save(current)
  catch OptimisticLockingFailureException:
    if remaining budget: retry from findById
    else: return CONFLICT
~~~

Gọi `save` lặp liên tục trên **cùng snapshot và cùng expected version** không phải retry hợp lệ; nó chỉ gây thêm tải vì version cũ không khớp.

### 8.1. Ví dụ retry một thay đổi không có side effect ngoài

~~~java
import org.springframework.dao.OptimisticLockingFailureException;

final class OrderMetadataService {
    private final OrderRepository orders;

    OrderMetadataService(OrderRepository orders) {
        this.orders = orders;
    }

    OrderDocument updateCustomerLabel(
        String orderId, String newCustomerId
    ) {
        for (int attempt = 1; attempt <= 3; attempt++) {
            OrderDocument fresh = orders.findById(orderId)
                .orElseThrow(() ->
                    new IllegalArgumentException("Order not found")
                );

            // Chỉ là ví dụ mapping; domain thật phải kiểm tra quyền.
            fresh.setCustomerId(newCustomerId);
            try {
                return orders.save(fresh);
            } catch (OptimisticLockingFailureException conflict) {
                if (attempt == 3) {
                    throw conflict;
                }
                // Retry từ findById, không dùng entity cũ.
            }
        }
        throw new IllegalStateException("Unreachable");
    }
}
~~~

Với dữ liệu có tính quyết định, cần ràng buộc thêm quyền và luật đổi dữ liệu mỗi lần thử. Khi conflict rate cao, có thể thêm backoff/jitter, giới hạn concurrency hoặc thay mô hình cập nhật. **Không gửi email, thanh toán hoặc publish message trong phần có thể retry** nếu chưa có idempotency.

## 9. `MongoTemplate`: update trực tiếp cần guard tường minh

`MongoTemplate` cho phép cập nhật một số field mà không cần đọc/replace toàn bộ entity. Nhưng **một câu lệnh update theo ID không tự là CAS** chỉ vì entity class có `@Version`.

| API | Tác dụng | Rủi ro cần hiểu |
|---|---|---|
| `save(entity)` | Lưu entity cùng version semantics | Snapshot cũ phát sinh optimistic conflict |
| `updateFirst(query, update, type)` | Update một document match query | Phải có expectedVersion trong query nếu cần CAS |
| `updateMulti(query, update, type)` | Update nhiều document match query | Không có transaction toàn tập chỉ nhờ annotation |
| `findAndModify(query, update, options, type)` | Update một document và trả bản trước/sau | Guard, upsert và version phải đúng |
| Bulk operations | Gộp nhiều thao tác để tăng throughput | Kiểm tra version/bulk semantics riêng, không suy từ save |
| Raw MongoDB Driver | Truy cập BSON/collection trực tiếp | Không tự hiểu Spring Data `@Version` |

Tài liệu Spring Data MongoDB ghi nhận rằng với một số thao tác `Update`, thuộc tính `@Version` **có thể tự được tăng** khi nó **không nằm trong Update**. Điều này giữ metadata cho những update tương ứng, nhưng **không tự thêm expectedVersion vào mọi query tùy ý**. Hãy kiểm tra semantics cụ thể của API và dùng guard rõ khi bảo vệ invariant.

### 9.1. CAS bằng `updateFirst`

~~~java
import com.mongodb.client.result.UpdateResult;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;

final class OrderCasAdapter {
    private final MongoTemplate mongo;

    OrderCasAdapter(MongoTemplate mongo) {
        this.mongo = mongo;
    }

    boolean pay(String id, long expectedVersion) {
        Query query = Query.query(
            Criteria.where("id").is(id)
                .and("version").is(expectedVersion)
                .and("status").is("PENDING")
        );
        Update change = new Update()
            .set("status", "PAID")
            .inc("version", 1L);

        UpdateResult result =
            mongo.updateFirst(query, change, OrderDocument.class);
        return result.getMatchedCount() == 1L;
    }
}
~~~

Với Spring Data entity mapping, property `id` được map sang BSON `_id`. Việc kiểm tra `id`, `version` và `status` nằm **trong cùng filter của update**. `.inc("version",1L)` tăng version tường minh, không phụ thuộc hành vi auto-bump của `Update` khi version bị bỏ qua.

`false` chỉ có nghĩa là không có document nào thỏa **cả ba** điều kiện ở thời điểm cập nhật. Nó không phân biệt ID thiếu, version không khớp hay trạng thái khác.

### 9.2. Phản ví dụ check-then-update

~~~java
OrderDocument current = mongo.findById(
    id, OrderDocument.class
);
if (current != null && "PENDING".equals(current.getStatus())) {
    mongo.updateFirst(
        Query.query(Criteria.where("id").is(id)),
        new Update().set("status", "PAID"),
        OrderDocument.class
    );
}
~~~

Giữa lần đọc và update, request khác có thể đã hủy đơn. Lệnh thứ hai chỉ lọc ID nên vẫn có thể đặt `PAID`; nếu framework tự tăng version, nó **không sửa được lỗi thiếu điều kiện trạng thái và expectedVersion**. Đưa các precondition cần bảo vệ vào cùng query cập nhật.

## 10. `findAndModify`: trả trạng thái mới từ thao tác có điều kiện

Nếu API cần nhận version mới **ngay từ lệnh cập nhật**, `findAndModify` giúp tránh một lần đọc tách rời:

~~~java
import org.springframework.data.mongodb.core.FindAndModifyOptions;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;

final class OrderFindAndModifyAdapter {
    private final MongoTemplate mongo;

    OrderFindAndModifyAdapter(MongoTemplate mongo) {
        this.mongo = mongo;
    }

    OrderDocument pay(String id, long expectedVersion) {
        Query query = Query.query(
            Criteria.where("id").is(id)
                .and("version").is(expectedVersion)
                .and("status").is("PENDING")
        );
        Update change = new Update()
            .set("status", "PAID")
            .inc("version", 1L);

        return mongo.findAndModify(
            query,
            change,
            FindAndModifyOptions.options().returnNew(true),
            OrderDocument.class
        );
    }
}
~~~

`returnNew(true)` yêu cầu trả document **sau cập nhật** khi lệnh match. Nếu không match, kết quả có thể là `null` (khi không bật upsert). Không suy `null` chắc chắn là NOT_FOUND; version hoặc trạng thái cũng có thể đã khác.

**Không bật `upsert(true)` cho lệnh chỉ được phép đổi trạng thái đơn đã tồn tại.** Khi không match, upsert có thể dẫn đến ý định tạo document, không đúng semantics thanh toán.

### 10.1. `matchedCount` khác `modifiedCount`

| Trường | Diễn giải |
|---|---|
| `matchedCount=1` | Một document thỏa filter |
| `matchedCount=0` | Không document nào thỏa tất cả precondition |
| `modifiedCount=0` | Có thể match nhưng `$set` lại cùng giá trị, không nhất thiết NOT_FOUND |
| Exception từ driver/template | Phải phân loại lỗi quyền, timeout, codec, write concern hoặc transaction |

Với CAS tăng version, version sẽ đổi khi lệnh được áp dụng. Dù vậy, application nên dựa vào **hợp đồng kết quả lệnh** chứ không mặc định mọi phép ghi có cùng kiểu thống kê.

## 11. Xóa entity có version: không phải mọi API delete giống nhau

Một tình huống:

~~~text
T1  A đọc Order v7 để xóa
T2  B cập nhật và lưu thành Order v8
T3  A yêu cầu xóa dựa trên snapshot v7
~~~

Theo tài liệu Spring Data MongoDB, các thao tác xóa **versioned entity** qua những API hỗ trợ có thể kiểm tra version và ném optimistic exception khi document đã đổi hoặc bị xóa. **Xóa theo ID/query** có semantics khác.

| API | Điều cần lưu ý |
|---|---|
| `repository.delete(entity)` | Đường delete entity versioned kiểm tra outcome/version theo Spring Data |
| `repository.deleteById(id)` | Bỏ qua optimistic locking của entity, xóa theo ID |
| `MongoTemplate.remove(entity)` | Theo version của entity trong API hỗ trợ |
| `MongoTemplate.remove(query, type)` | Chỉ dựa vào predicate bạn đưa vào |
| Raw `collection.deleteOne(filter)` | Không biết annotation Spring; phải tự viết version guard |

Một delete có expectedVersion tường minh:

~~~java
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;

static boolean deleteIfVersionMatches(
    MongoTemplate mongo, String id, long expectedVersion
) {
    Query query = Query.query(
        Criteria.where("id").is(id)
            .and("version").is(expectedVersion)
    );
    return mongo.remove(query, OrderDocument.class)
        .getDeletedCount() == 1L;
}
~~~

Đây là **phương thức mẫu đặt trong một lớp**. `deletedCount=0` không nói chắc ID thiếu hay version không khớp. Với dữ liệu cần audit, **soft-delete có version/state guard** có thể tốt hơn xóa vật lý.

## 12. Những đường ghi có thể phá optimistic locking

`@Version` chỉ hiệu quả khi **mọi đường ghi có thẩm quyền** tuân thủ cùng quy tắc version:

| Đường ghi | Nguy cơ |
|---|---|
| `MongoRepository.save` | Version bị đặt `null` hoặc business guard không đầy đủ |
| `MongoTemplate.updateFirst` | Bỏ expectedVersion trong filter, vô tình ghi đè quyết định mới |
| `MongoTemplate.updateMulti` | Update nhiều document nhưng không có CAS của toàn tập |
| Bulk operations | Không thể tự suy các semantics của `save` được giữ nguyên |
| Raw Java Driver | Không biết `@Version` của Spring |
| Script migration trong mongosh | Sửa trạng thái không tăng version |
| Job đồng bộ/CDC | Upsert dữ liệu cũ vào nguồn mà không kiểm tra version |
| Dịch vụ khác ghi trực tiếp collection | Bỏ qua ownership, version và authorization |

Ví dụ một raw update nguy hiểm:

~~~javascript
db.orders.updateOne(
  { _id: "O-1024" },
  { $set: { status: "CANCELLED" } }
)
~~~

Nó không có expectedVersion và **không tăng version**. Nếu sau đó một entity Spring Data vẫn giữ version cũ và save, cơ chế CAS có thể không biết đã có người thay status.

**Nguyên tắc:** nếu trường nằm trong cùng invariant, hãy dùng một trong ba cách: entity save versioned, atomic update có `id + expectedVersion + business guard` và tăng version, hoặc chiến lược giao dịch/serialization tương đương đã được kiểm chứng.

## 13. `@Version` và transaction nhiều document

Một thao tác thanh toán có thể cần cập nhật hai collection:

- `orders`: trạng thái đơn, version và dữ liệu liên quan.
- `outbox`: bản ghi sự kiện `OrderPaid` để tiến trình relay phát ra broker **sau commit**.

Nếu hai phần phải commit cùng nhau, hãy dùng **MongoDB transaction** với topology/transaction manager được hỗ trợ. Version guard vẫn cần để từ chối writer cạnh tranh trên cùng đơn; transaction bảo vệ phạm vi **commit nhiều document**.

~~~mermaid
flowchart LR
    A["Java PayOrder"] --> T["MongoDB local transaction"]
    T --> O[("Order status + version")]
    T --> E[("Outbox OrderPaid")]
    E --> R["Relay sau commit"]
    R --> B["Broker"]
    B --> D[("Redis summary")]
    B --> C[("Cassandra timeline")]
    B --> G[("Neo4j graph projection")]
~~~

### 13.1. Ví dụ TransactionTemplate với CAS và outbox

~~~java
import com.mongodb.client.result.UpdateResult;
import java.util.Objects;
import org.bson.Document;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;
import org.springframework.transaction.support.TransactionTemplate;

record PayReceipt(String orderId, long version, String commandId) {}

final class MongoPayOrderHandler {
    private final MongoTemplate mongo;
    private final TransactionTemplate transactions;

    MongoPayOrderHandler(
        MongoTemplate mongo, TransactionTemplate transactions
    ) {
        this.mongo = mongo;
        this.transactions = transactions;
    }

    PayReceipt pay(
        String orderId, long expectedVersion, String commandId
    ) {
        return Objects.requireNonNull(transactions.execute(tx -> {
            Query guard = Query.query(
                Criteria.where("id").is(orderId)
                    .and("version").is(expectedVersion)
                    .and("status").is("PENDING")
            );

            Update change = new Update()
                .set("status", "PAID")
                .inc("version", 1L);

            UpdateResult updated = mongo.updateFirst(
                guard, change, OrderDocument.class
            );
            if (updated.getMatchedCount() != 1L) {
                throw new IllegalStateException(
                    "Order not found or precondition failed"
                );
            }

            long nextVersion = expectedVersion + 1;
            Document event = new Document("_id", commandId)
                .append("type", "OrderPaid")
                .append("aggregateId", orderId)
                .append("aggregateVersion", nextVersion)
                .append("payload", new Document("orderId", orderId)
                    .append("status", "PAID"));

            mongo.insert(event, "outbox");
            return new PayReceipt(
                orderId, nextVersion, commandId
            );
        }));
    }
}
~~~

Ví dụ giả định `TransactionTemplate` sử dụng đúng **`MongoTransactionManager`** cho cùng `MongoTemplate`, MongoDB hỗ trợ transaction và commandId được cấp từ đầu rồi **giữ nguyên khi retry**. `_id` duy nhất của outbox trong ví dụ giúp chặn hai event có cùng ID, nhưng nếu gửi lại command đã xử lý, application phải tra cứu **receipt/command state** để phân biệt replay với conflict do writer khác.

**Không coi đoạn code là hệ thanh toán hoàn chỉnh:** nó chưa phân loại 404 và 409, chưa xây idempotency lookup và chưa thể hiện authorization/tenant scope. Nó minh họa **hai lệnh cùng transaction nguồn**; không đưa Redis, Cassandra, Neo4j hoặc payment provider vào MongoDB transaction.

### 13.2. Transaction không tự ngăn mọi anomaly

Optimistic locking phát hiện cạnh tranh trên **một aggregate có version**. Một transaction snapshot nhiều document cũng cần thiết kế các invariant liên quan nhiều bản ghi. Ví dụ hai giao dịch đều kiểm tra “luôn còn một nhân viên trực” rồi mỗi giao dịch tắt một người khác nhau: phải xem cơ chế isolation, khóa hoặc cập nhật điều kiện để ngăn **write skew**, không mặc định bật `@Transactional` là đủ.

Nếu workflow có bước thuộc các dịch vụ sở hữu dữ liệu độc lập, cần saga/compensation và outbox/idempotent messages thay vì giữ transaction MongoDB mở trong lúc chờ nhiều network calls.

## 14. Write concern: phải nhận được kết quả ghi để phát hiện conflict

Theo tài liệu Spring Data MongoDB, **optimistic locking yêu cầu write acknowledgement**. Khi dùng `WriteConcern.UNACKNOWLEDGED`, client không nhận đủ thông tin kết quả từ server, khiến `OptimisticLockingFailureException` có thể **không được phát hiện đáng tin cậy**.

| Chính sách | Trả lời câu hỏi gì? | Không tự bảo đảm |
|---|---|---|
| Acknowledged write | Server đã phản hồi về thao tác ghi ở mức được cấu hình chưa? | Không mặc định đã nhân bản tới mọi node |
| Majority write concern | Việc ghi được xác nhận theo quorum phù hợp chưa? | Không mặc định mọi cache/read model theo kịp |
| Read concern | Lệnh đọc có yêu cầu mức quan sát nào? | Không phải điều kiện CAS của lệnh ghi |
| Read preference | Có thể đọc primary hay secondary nào? | Không tự thay đổi write concern |
| Transaction commit | Các lệnh trong transaction nguồn cùng commit theo policy nào? | Không có transaction xuyên Redis/Cassandra/Neo4j |

**Không đồng nhất optimistic lock với linearizability của mọi API.** Nếu GET đọc từ secondary đang trễ, nó có thể nhìn thấy version cũ dù writer đã commit trên primary theo policy của hệ. Khi muốn read-your-writes, cần chính sách read/session phù hợp, không chỉ thêm annotation.

Mọi môi trường triển khai phải xác nhận **topology, write concern, timeout, retry policy và phần đọc**. Không để một profile production dùng unacknowledged writes rồi vẫn hứa ứng dụng sẽ bắt xung đột chính xác.

## 15. Timeout sau commit và trạng thái chưa biết kết quả

Một tình huống khó hơn optimistic conflict thông thường:

~~~mermaid
sequenceDiagram
    participant API as Java Application
    participant DB as MongoDB
    API->>DB: Save Order expectedVersion=7
    DB->>DB: Commit status=PAID, version=8
    DB--xAPI: ACK lost / timeout
    Note over API: Outcome không rõ
    API->>DB: Retry cùng snapshot v7
    DB-->>API: No matching version
    Note over API: Conflict có thể do chính lần đầu đã thành công
~~~

**Timeout không có nghĩa thao tác chưa xảy ra.** Nếu phía client không nhận được kết quả và tự retry `save` với version 7, lần thử lại có thể bị từ chối vì **chính lần thử trước đã thành công**. Không được kết luận có writer khác thắng chỉ từ conflict ở lần retry.

Đối với command có tác dụng nghiệp vụ quan trọng, cần:

1. Một **`commandId`/idempotency key** ổn định cho toàn bộ yêu cầu, không đổi qua retry.
2. Lưu command receipt/trạng thái cùng transaction nguồn nếu thiết kế cho phép.
3. Sau timeout, tra cứu command và dữ liệu có thẩm quyền; nếu đã xử lý đúng command, trả lại receipt.
4. Nếu command chưa rõ, trả trạng thái **UNKNOWN_OUTCOME/PENDING_RECONCILIATION** theo hợp đồng và có cơ chế đối soát.
5. Không tạo một thanh toán mới, tăng counter hay gửi email lần nữa khi chưa xác định được lần trước.

| Tình huống | Có tự retry ngay không? |
|---|---|
| Version conflict đã xác nhận | Thường **không**; phải đọc lại và đánh giá lại |
| Command đã xử lý cùng key/payload | Không tạo side effect mới; trả kết quả đã lưu |
| Timeout có thể đã commit | Không retry mù; tra cứu/đối soát |
| Lỗi tạm thời trên thao tác idempotent | Có thể retry giới hạn với backoff, deadline |
| Trạng thái không hợp lệ hoặc không có quyền | Không retry, báo lỗi domain/bảo mật |

Optimistic locking là **concurrency control**, không phải bảo đảm “exactly once” cho toàn bộ command.

## 16. HTTP `ETag` và `If-Match`: mang version lên hợp đồng API

Người dùng thường sửa dữ liệu trong nhiều HTTP request. Có thể đưa version vào **ETag** của response:

~~~http
GET /orders/O-1024

200 OK
ETag: "order-v7"
Content-Type: application/json

{"id":"O-1024","status":"PENDING","version":7}
~~~

Sau đó client gửi cập nhật có điều kiện:

~~~http
PATCH /orders/O-1024
If-Match: "order-v7"
Content-Type: application/json

{"status":"PAID"}
~~~

Server diễn giải `If-Match` thành expectedVersion=7, kiểm tra authorization và business transition, rồi truyền version vào **CAS ở MongoDB** (hoặc lưu entity đúng version qua repository). Khi version đã là 8, **`412 Precondition Failed`** phù hợp vì HTTP precondition không thỏa.

| Tình huống | HTTP gợi ý |
|---|---|
| Ghi thành công, trả resource mới | 200 + ETag mới |
| Ghi thành công, không body | 204, ETag mới khi phù hợp |
| Resource không tồn tại ở nguồn | 404 |
| `If-Match` không còn khớp | 412 Precondition Failed |
| API yêu cầu precondition nhưng client không cung cấp | 428 Precondition Required |
| Conflict nghiệp vụ không phải HTTP precondition | 409 Conflict hoặc mã domain thích hợp |
| Database unavailable / outcome chưa chắc | 503 hoặc trạng thái bất đồng bộ đã công bố |

**Sai:** server so ETag với bản ghi mới đọc, thấy đúng rồi gửi update **chỉ theo ID**. Writer khác có thể cập nhật giữa hai bước. **Đúng:** chính expected version từ precondition phải nằm trong điều kiện lệnh ghi.

Version/ETag không thay thế xác thực quyền. Một client biết `"order-v8"` không có nghĩa được sửa đơn đó. Với hệ đa tenant, query/authorization phải giữ phạm vi tenant và quyền sở hữu.

### 16.1. Error payload có mã dùng được bằng máy

~~~json
{
  "type": "https://api.example.internal/problems/order-version",
  "title": "Stale order version",
  "status": 412,
  "code": "ORDER_VERSION_CONFLICT",
  "detail": "Đơn hàng đã thay đổi; cần tải lại trước khi sửa.",
  "retryable": false
}
~~~

Không trả raw MongoDB exception, connection URI, dữ liệu nhạy cảm hoặc stack trace cho client. `retryable=false` nghĩa là **không gửi lại yêu cầu y hệt**; nó không cấm người dùng tải dữ liệu mới và đưa ra quyết định mới.

## 17. Reactive Spring Data MongoDB

`ReactiveMongoRepository` và `ReactiveMongoTemplate` trả publisher thay vì blocking result. Trong các API hỗ trợ optimistic locking, ý nghĩa version vẫn giống: một writer lưu bản cũ phải nhận **tín hiệu lỗi**, không âm thầm ghi đè.

~~~java
import org.springframework.data.mongodb.repository.ReactiveMongoRepository;

interface ReactiveOrderRepository
    extends ReactiveMongoRepository<OrderDocument, String> {
}
~~~

~~~java
import reactor.core.publisher.Mono;

final class ReactiveOrderService {
    private final ReactiveOrderRepository orders;

    ReactiveOrderService(ReactiveOrderRepository orders) {
        this.orders = orders;
    }

    Mono<OrderDocument> markPaid(String id) {
        return orders.findById(id)
            .switchIfEmpty(Mono.error(
                new IllegalArgumentException("Order missing")
            ))
            .flatMap(order -> {
                if (!"PENDING".equals(order.getStatus())) {
                    return Mono.error(new IllegalStateException(
                        "Invalid transition"
                    ));
                }
                order.setStatus("PAID");
                return orders.save(order);
            });
    }
}
~~~

Hai reactive request vẫn có thể đọc cùng version và cạnh tranh lưu. Optimistic failure được truyền qua **`onError`**, không biến thành `Mono.empty()` theo mặc định của save.

Không nên:

- `onErrorResume(ex -> Mono.empty())` cho mọi lỗi, khiến timeout/conflict bị hiểu sai là NOT_FOUND.
- Dùng `retryWhen` một cách mù quáng trên pipeline có side effect; retry phải đánh giá lại **snapshot mới và command identity**.
- `.block()` trên WebFlux event loop hoặc trộn blocking `MongoTemplate` vào reactive transaction context rồi giả định cùng transaction.
- Chia sẻ mutable entity object giữa nhiều subscriber/thread không có chiến lược ownership.

Reactive transaction nhiều document cần **reactive MongoDB transaction manager** và context phù hợp; không tự thừa hưởng transaction imperative chỉ vì dùng cùng MongoDB.

## 18. Kiểm thử optimistic locking trên MongoDB thực

Mock repository chỉ chứng minh logic Java, **không xác nhận framework đã gửi version predicate đúng**. Cần integration test trên MongoDB tương thích, với write concern acknowledged và schema/mapping thực.

### 18.1. Test hai snapshot đọc từ cùng version

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.dao.OptimisticLockingFailureException;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class OrderOptimisticLockingIT {
    private OrderRepository orders; // Inject trong test fixture.

    @Test
    void staleSnapshotCannotOverwriteNewValue() {
        OrderDocument created = orders.save(
            new OrderDocument("O-test-1", "C-1", "PENDING")
        );

        OrderDocument a = orders.findById(created.getId())
            .orElseThrow();
        OrderDocument b = orders.findById(created.getId())
            .orElseThrow();

        a.setStatus("PAID");
        OrderDocument saved = orders.save(a);

        b.setStatus("CANCELLED");
        assertThrows(
            OptimisticLockingFailureException.class,
            () -> orders.save(b)
        );

        OrderDocument actual = orders.findById(created.getId())
            .orElseThrow();
        assertEquals("PAID", actual.getStatus());
        assertEquals(saved.getVersion(), actual.getVersion());
    }
}
~~~

Đây là **test skeleton chưa cấu hình/inject repository và chưa chạy**. Phải dùng fixture MongoDB được phép, ID test cô lập, dọn dữ liệu và xác nhận version/framework đang sử dụng. Không chạy Gradle/test ở bước tạo nội dung này.

Hai lần đọc tạo **hai object riêng** cùng version. Một lần save thành công và lần sau từ snapshot cũ bị từ chối; điều này kiểm chứng CAS cơ bản. Để kiểm thử **concurrency thật**, cần hai writer đồng thời với barrier và kết nối/session riêng khi phù hợp.

### 18.2. Ma trận kiểm thử cần có

| Kịch bản | Kỳ vọng |
|---|---|
| Insert entity có `Long version=null` | Version khởi tạo đúng theo Spring Data đang dùng |
| Save entity existing | Version tăng sau lưu thành công |
| Hai snapshot cùng version | Chỉ một save được áp dụng; snapshot còn lại conflict |
| `updateFirst` có expectedVersion | `matchedCount=0` khi condition không còn đúng |
| `updateFirst` chỉ theo ID | Chứng minh nguy cơ ghi đè/đường ghi không bảo vệ precondition |
| `findAndModify(returnNew=true)` | Trả document mới cùng version đã tăng |
| Delete entity versioned | Kiểm tra optimistic failure khi stale |
| `deleteById` hoặc remove(Query) | Kiểm chứng rằng caller không tự có expectedVersion |
| Raw driver sửa status nhưng không tăng version | Tái hiện nguy cơ phá invariant |
| Writer khác đã xóa document | Phân biệt optimistic conflict với NOT_FOUND khi cần |
| Timeout sau khi DB có thể commit | Không retry mù; đối soát command ID |
| Read từ secondary trễ | Stale read khác với CAS conflict |
| Document đời cũ thiếu/sai version | Migration/validation hoặc lỗi được phân loại |
| Nhiều application instances | Không dựa vào khóa JVM local |

~~~mermaid
flowchart TD
    B["Hai writer cùng đọc v7"] --> A["Writer A lưu PAID"]
    B --> C["Writer B lưu CANCELLED"]
    A --> D["MongoDB CAS"]
    C --> D
    D --> E["Một APPLIED, một CONFLICT"]
    E --> F["Đọc nguồn: version mới + trạng thái writer thắng"]
~~~

## 19. Schema evolution: dữ liệu cũ chưa có version

Một collection chạy trước khi thêm annotation có thể chứa:

~~~javascript
{ _id:"O-201", status:"PAID" }
{ _id:"O-202", status:"PENDING", version:null }
{ _id:"O-203", status:"PENDING", version:NumberLong(4) }
~~~

Các trạng thái **trường vắng mặt, explicit null và số version** không đồng nghĩa. Vì Spring Data có quy tắc xác định entity mới dựa trên version/id, việc thêm `@Version` lên class Java **không phải migration an toàn tự động** cho mọi document đời cũ.

### 19.1. Quy trình migration có kiểm soát

1. Kiểm kê document thiếu `version`, null, sai kiểu, giá trị âm và các writer hiện có.
2. Quy định version khởi tạo và cách chuyển đổi tương thích với entity/framework.
3. Ngăn writer cũ bỏ qua version, hoặc tạo giai đoạn tương thích có kế hoạch.
4. Backfill theo batch/checkpoint, idempotent, có guard chống ghi đè dữ liệu mới.
5. Đo tỷ lệ bản ghi còn lại và lỗi decode; kiểm thử ứng dụng dùng schema cũ/mới.
6. Chỉ loại bỏ nhánh tương thích khi mọi writer/reader đã hỗ trợ version.

~~~javascript
// Ý tưởng migration cho trường bị thiếu hoàn toàn;
// chưa xử lý explicit null/sai kiểu hay writers đang chạy.
db.orders.updateMany(
  { version: { $exists: false } },
  { $set: { version: NumberLong(0) } }
)
~~~

**Không chạy trực tiếp đoạn migration này trên production khi chưa đánh giá**. Nó chỉ minh họa thao tác với document thiếu trường; nếu writer đang đồng thời thay document và bỏ qua version, toàn hệ vẫn có race. Hơn nữa, `updateMany` không tự có transaction atomic trên toàn collection.

Version thường là **logical revision per aggregate**, không phải timestamp toàn cục. Tránh dùng `System.currentTimeMillis()` làm token CAS nếu chưa có giao thức đồng hồ và thứ tự cập nhật rõ ràng.

## 20. Hiệu năng, chỉ mục và hot document

### 20.1. Có cần compound index `{_id, version}` không?

Khi query theo `_id` unique rồi kiểm tra version, MongoDB thường có thể tìm document bằng index `_id` rồi so version. Vì vậy **không tự tạo thêm compound index `{_id:1,version:1}` cho mọi collection**; chỉ tạo khi workload và explain chứng minh cần.

Thêm index gây chi phí ở mỗi write, tốn bộ nhớ, disk, thời gian migration và có thể ảnh hưởng p99. Nếu cập nhật theo business key khác ID, cần index/uniqueness phù hợp với đúng query shape, tenant scope và precondition.

### 20.2. Nếu mọi writer cùng tranh một document

Một hot document bị 1.000 request mỗi giây cùng đọc và save có thể tạo rất nhiều conflict:

- Nhiều `OptimisticLockingFailureException` và retry vô ích.
- Tăng CPU/GC vì deserialize object rồi serialize lại.
- Tăng tail latency, connection pool wait, số request retry.
- Giảm throughput thực do nhiều phép ghi không được áp dụng.

Với phép tăng số độc lập, cân nhắc server-side `$inc` thay cho read-modify-save. Nếu nhiều trường nóng khác nhau, có thể tách aggregate, phân đoạn counter, dùng workflow queue serialize theo key hoặc thay mô hình dữ liệu. **Mọi giải pháp phải xem lại invariants và idempotency**: một lệnh tăng atomic vẫn có thể tăng hai lần nếu client retry sau timeout.

### 20.3. Quan sát xung đột bằng metric

| Metric | Cách sử dụng |
|---|---|
| `optimistic_conflict_total` | Phân biệt operation, entityType và nhóm nguyên nhân |
| `conditional_not_applied_total` | Theo dõi template CAS bị từ chối |
| `unknown_write_outcome_total` | Lỗi timeout chưa xác định kết quả |
| `repository_latency_p95/p99` | Tail latency của đường đọc/ghi |
| `retry_attempts_total` | Phát hiện retry storm |
| `mongo_pool_wait` | Chờ connection, không nhầm với query executor |
| `projection_lag_p95/p99` | Phát hiện Redis/Cassandra/Neo4j chưa theo kịp nguồn |

Không dùng `orderId`/`userId` làm label metric vì cardinality lớn và rủi ro riêng tư. Sử dụng trace/log có kiểm soát để truy ngược một command khi cần.

## 21. Khi MongoDB đồng bộ sang Redis, Cassandra và Neo4j

~~~mermaid
flowchart TD
    O["MongoDB Order: @Version / CAS"] --> TX["Commit + Outbox"]
    TX --> B["Broker / Relay"]
    B --> R[("Redis latest-state cache")]
    B --> C[("Cassandra event timeline")]
    B --> N[("Neo4j relationship graph")]
~~~

`@Version` chỉ kiểm soát các cập nhật tương ứng trong **MongoDB source**. Nó không tạo optimistic lock xuyên bốn kho. Khi event `OrderPaid(version=8)` được phát:

- **Redis latest state** nên chỉ cập nhật nếu event mang version mới hơn cho **cùng order**, bằng CAS/script nguyên tử hoặc cơ chế tương đương.
- **Cassandra timeline** có thể giữ nhiều event theo `eventId` và phiên bản; không được xóa event v7 chỉ vì event v8 đã tới nếu mục tiêu là lịch sử.
- **Neo4j projection** cần idempotency, constraint danh tính và transaction cho graph effect tương ứng.
- Các projection có thể **eventual consistency**; API cần read-your-writes có thể đòi `minVersion` hoặc fallback tới nguồn.

Tránh dùng Redis cache trễ để quyết định có thể thanh toán/hủy đơn hay không. Bất biến phải được kiểm tra ở **nguồn có thẩm quyền**.

## 22. Tách domain port khỏi entity Spring Data

Một interface tầng application có thể diễn đạt kết quả, không để controller phụ thuộc trực tiếp vào `OptimisticLockingFailureException`:

~~~java
record OrderSnapshot(
    String id, String status, long version
) {}

sealed interface ChangeOrderResult {
    record Applied(OrderSnapshot order)
        implements ChangeOrderResult {}
    record Conflict() implements ChangeOrderResult {}
    record Missing() implements ChangeOrderResult {}
    record InvalidTransition(String status)
        implements ChangeOrderResult {}
}

interface OrderCommandPort {
    ChangeOrderResult changeStatus(
        String orderId,
        long expectedVersion,
        String nextStatus
    );
}
~~~

Adapter Spring Data đảm nhiệm:

- Mapping entity và query theo `@Id`/`@Version`.
- Giữ `tenantId`/authorization trong ranh giới được phép.
- Chọn `repository.save` hoặc template CAS và kiểm tra outcome.
- Chỉ phân loại missing khi có bằng chứng; không suy từ `matchedCount=0`.
- Không trộn technical exception với business conflict.
- Trả version sau ghi, gắn command identity/outbox khi use case cần.

Nếu sau này chuyển một phần dữ liệu sang Cassandra LWT hoặc Neo4j transaction, domain vẫn diễn đạt **ý định cập nhật có điều kiện**, nhưng adapter phải triển khai theo semantics riêng. Không giả định mức transaction, consistency và hiệu năng của các kho giống nhau.

## 23. Bài tập thực hành

**Bối cảnh:** một Spring Boot service có MongoDB là nguồn đơn hàng, Redis là cache, Cassandra giữ timeline và Neo4j biểu diễn quan hệ mua hàng. Đơn `O-42` ở trạng thái `PENDING, version=7`. Hai nhân viên có thể thao tác gần như cùng lúc, và một số response của database có thể bị mất khi failover.

**Nhiệm vụ:**

1. Viết `OrderDocument` có `@Id` và `@Version Long version`; tạo entity mới và giải thích version khởi tạo.
2. Viết `MongoRepository` và use case chuyển `PENDING→PAID`. Hai reader cùng version 7 thì điều gì xảy ra khi save trái ý nhau?
3. Viết `MongoTemplate.updateFirst` với `id, status, version` trong filter, rồi tăng version cùng lúc với thay đổi trạng thái.
4. Viết `findAndModify` trả bản mới. Vì sao một kết quả null không nhất thiết là NOT_FOUND?
5. Hai nhân viên cùng đọc version 7; A lưu trước. Tính version cuối và mô tả exception mà B phải xử lý.
6. Nếu `repository.deleteById` được dùng sau khi người khác cập nhật, API có giữ precondition của caller không? Đề xuất delete có expectedVersion.
7. Nếu raw driver cập nhật trạng thái mà không tăng version, hãy chứng minh vì sao `@Version` không thể bảo vệ đầy đủ.
8. Thiết kế GET với `ETag: "order-v7"` và PATCH có `If-Match`; chọn status khi version thay đổi.
9. Giả sử MongoDB đã commit version 8 nhưng mất ACK; retry cùng version 7 báo conflict. Làm sao phân biệt lần đầu đã áp dụng với writer khác?
10. Vẽ transaction ghi order + outbox, và giải thích vì sao Redis/Cassandra/Neo4j có thể vẫn thấy version 7.
11. Đề xuất migration cho document thiếu `version` và phương pháp kiểm thử không gây lost update.
12. Lập ma trận kiểm thử/metric cho hot document có 100 request đồng thời.

### Hướng giải

- `@Version` bảo vệ snapshot cũ trên những đường persistence hỗ trợ optimistic locking, nhưng không tự kiểm tra business transition.
- Một save thành công từ v7 cập nhật thành v8; save snapshot v7 còn lại phải bị từ chối. Không tự retry mãi snapshot đó.
- Template CAS dùng điều kiện `id + version + status` cùng `$set + $inc`; `matchedCount=0` không phân biệt chắc ID thiếu và điều kiện không khớp.
- Với HTTP `If-Match` không đạt, **412** thường phù hợp. ETag chỉ có ý nghĩa khi expected version được kiểm tra nguyên tử tại MongoDB.
- Một timeout sau commit tạo **unknown outcome**, không chứng minh lệnh chưa ghi. Cần command ID/receipt và đối soát.
- Outbox nằm cùng MongoDB transaction với order; projection qua broker là bất đồng bộ và có thể nhận event trùng.
- Test phải kiểm tra hai writer, raw update, delete, read replica lag, legacy document và failover, không chỉ happy path.

## 24. Checklist trước production

1. Sử dụng **`org.springframework.data.annotation.Version`** đúng thay vì nhầm annotation của JPA/BSON?
2. `@Id` và kiểu `_id`/`version` có thống nhất trên mọi document không?
3. Đã kiểm thử version ban đầu của wrapper/primitive trên **phiên bản Spring Data đang dùng**?
4. Mọi writer (repository, template, raw driver, migration, bulk) cùng tuân thủ version guard/tăng version?
5. Use case có business guard, tenant scope và quyền truy cập, không chỉ kiểm tra version?
6. Write concern **acknowledged**, durability và read concern/preference được chọn phù hợp?
7. Khi dùng `MongoTemplate`, expectedVersion nằm **trong query update**, không chỉ ở lần đọc trước?
8. `findAndModify` trả bản mới khi cần, tránh bật upsert sai ngữ nghĩa?
9. Delete bằng ID/query có vô tình bỏ qua precondition của client?
10. Optimistic conflict được phân biệt với missing, invalid transition, duplicate key và timeout?
11. Retry có giới hạn, reload snapshot mới, đánh giá lại business rules, giữ command ID?
12. Timeout sau ghi có cơ chế **unknown outcome/reconciliation**, tránh side effect trùng?
13. Transaction/outbox chỉ hứa commit trong phạm vi nguồn phù hợp, không hứa transaction xuyên nhiều kho?
14. Legacy document thiếu/null version có migration có kiểm soát?
15. Integration test hai snapshot, concurrent writers, failover và writer bỏ qua version đã được thiết kế?
16. HTTP `If-Match`/ETag và các phản hồi 404/409/412/428 có hợp đồng rõ?
17. Theo dõi conflict rate, retry, p95/p99, hot key và projection lag?
18. Có cách rollback khi migration hoặc thay đổi cơ chế write làm tăng lỗi?

## 25. Ghi nhớ

**`@Version` của Spring Data MongoDB là cơ chế optimistic locking** giúp một writer dùng snapshot cũ không âm thầm ghi đè một document mới hơn, miễn thao tác persistence hỗ trợ version và mọi đường ghi có thẩm quyền tuân thủ quy tắc. Nó dựa trên **điều kiện expectedVersion** khi ghi; không phải distributed lock, không phải transaction nhiều document và không bảo đảm mọi replica/cache cập nhật tức thì.

Trong Java, sử dụng `repository.save` khi thao tác với entity đầy đủ; với cập nhật một vài field, có thể dùng `MongoTemplate.updateFirst` hoặc `findAndModify` kèm **ID + expectedVersion + business guard**. Phân biệt **conflict, missing, invalid transition và unknown outcome**; retry chỉ sau khi tải lại dữ liệu và đánh giá lại luật nghiệp vụ.

Khi MongoDB phối hợp với Redis, Cassandra, Neo4j hoặc dịch vụ ngoài, hãy đặt **bất biến ở nguồn có thẩm quyền**, dùng outbox/idempotent projection và thiết kế read consistency rõ ràng. Mục tiêu không chỉ là tránh lost update trong happy path, mà là **giải thích được kết quả và phục hồi được khi concurrency, retry, timeout hoặc failover xảy ra**.

### Tài liệu tham khảo để đối chiếu phiên bản triển khai

- [Spring Data MongoDB – Saving, Updating, and Removing Documents (Optimistic Locking)](https://docs.spring.io/spring-data/mongodb/reference/mongodb/template-crud-operations.html). Khi nâng cấp Spring Data, kiểm tra lại semantics của `save`, `update`, `delete`, `@Version` và write concern trong tài liệu chính thức của phiên bản đang dùng.
