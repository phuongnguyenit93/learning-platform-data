# Ánh xạ ngoại lệ kỹ thuật thành kết quả ứng dụng có thể hiểu và kiểm thử

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **kết quả nghiệp vụ hợp lệ**, **lỗi do request**, **xung đột dữ liệu**, **sự cố hạ tầng**, **dữ liệu lưu trữ sai định dạng** và **kết quả ghi chưa thể xác định**.
- Chuyển ngoại lệ từ driver của MongoDB, Redis, Cassandra, Neo4j thành các kết quả ở tầng ứng dụng mà không làm lộ loại database, query, thông tin đăng nhập hoặc stack trace.
- Thiết kế **error taxonomy**, các kiểu kết quả (*typed outcomes*), error code ổn định, context cho thao tác và hợp đồng HTTP rõ ràng trong Java.
- Quyết định retry theo **thao tác, thời điểm lỗi và tính idempotent**, không dựa duy nhất vào tên exception.
- Phân biệt timeout của **READ** với timeout sau **WRITE** có thể đã được áp dụng.
- Kiểm thử mapper bằng test có bảng dữ liệu, integration test, tình huống lỗi mạng và kiểm tra không làm sai nghiệp vụ.

## 1. Vì sao không nên đẩy nguyên exception từ driver lên API?

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, một ứng dụng Java sử dụng MongoDB, Redis, Cassandra và Neo4j để thao tác với document, key-value, wide-column hoặc graph. Mỗi driver có hệ phân loại ngoại lệ khác nhau, trong khi người gọi API chỉ muốn biết những điều như:

- Đơn hàng có tồn tại không?
- Yêu cầu tạo đơn có bị trùng mã không?
- Người khác đã cập nhật đơn trước mình chưa?
- Có nên thử lại, và thử lại có gây tác động kép không?
- Nếu nhận timeout khi chuyển tiền, thao tác đã thành công hay chưa?

Xét đoạn code sau:

~~~java
// Phản ví dụ: lộ lỗi hạ tầng và đánh mất ngữ nghĩa ứng dụng.
try {
    repository.createOrder(request);
    return ResponseEntity.ok("OK");
} catch (Exception error) {
    return ResponseEntity.status(500).body(error.toString());
}
~~~

Đoạn này có nhiều vấn đề:

1. `MongoWriteException` do unique index bị trùng có thể cần trả **xung đột nghiệp vụ**, không phải 500 chung chung.
2. `MongoTimeoutException` sau khi gửi lệnh ghi có thể có **kết quả chưa rõ**; nếu ứng dụng trả “thất bại chắc chắn” rồi tự retry, có thể tạo trùng.
3. Redis `GET` trả `null` vì cache miss **không phải** exception và không chứng minh đối tượng nguồn không tồn tại.
4. Cassandra LWT trả `[applied] = false` là **kết quả điều kiện không đạt**, không nhất thiết là lỗi từ driver.
5. Neo4j query `MATCH` trả không có record có thể là **không khớp mẫu đồ thị**, không phải database hỏng.
6. `error.toString()` hoặc thông điệp từ driver có thể chứa hostname, tên collection, index, query, key hoặc chi tiết nội bộ không nên lộ cho client.

Mục tiêu không phải “bắt hết exception”. Mục tiêu là **giữ được ý nghĩa của từng thất bại qua các tầng**, để caller đưa ra hành động đúng và bài kiểm thử có thể khẳng định kết quả đó.

### 1.1. Cùng một tín hiệu kỹ thuật có nhiều cách diễn giải

| Tín hiệu từ backend | Ngữ cảnh | Kết quả ứng dụng hợp lý |
| --- | --- | --- |
| MongoDB query trả 0 document | GET theo ID trên nguồn đủ mới | Không tìm thấy tại thời điểm đọc, nếu được phép công bố |
| MongoDB conditional update khớp 0 document | Đổi status với `expectedVersion=7` | Có thể not found, sai tenant, version conflict hoặc trạng thái không hợp lệ; cần phân biệt |
| MongoDB duplicate key `11000` | Tạo đơn với business key mới | Xung đột tài nguyên, hoặc đối soát idempotency nếu request được gửi lại |
| Redis `GET` trả nil | Đọc cache | Cache miss; thử đọc nguồn nếu cần |
| Redis `SET NX` không đặt key | Claim khóa/tài nguyên | Điều kiện không đạt hoặc đã có người giữ, không phải Redis unavailable |
| Cassandra `[applied]=false` | LWT theo version | Xung đột điều kiện, không được coi là write timeout |
| Neo4j `MATCH` không ra record | Tìm node và quan hệ | Có thể thiếu node **hoặc** thiếu quan hệ; phụ thuộc câu Cypher |
| Driver timeout khi đọc | Query chưa có kết quả | Không biết có dữ liệu hay không, không phải not found |
| Driver timeout khi ghi | Request có thể đã đến server | Trạng thái ghi **chưa rõ**, cần tra operation/version |

### 1.2. Có hai loại “hợp đồng”

**Hợp đồng lưu trữ (storage contract)** diễn đạt kết quả ở database: `matchedCount`, `wasApplied`, duplicate key, network timeout, constraint error, result set rỗng.

**Hợp đồng ứng dụng (application contract)** diễn đạt ý nghĩa đối với use case: `ORDER_NOT_FOUND`, `ORDER_ALREADY_EXISTS`, `STALE_VERSION`, `PAYMENT_STATE_UNKNOWN`, `DEPENDENCY_UNAVAILABLE`.

Một adapter tốt biết **cả hai**. Nó không áp đặt một ánh xạ kiểu “mọi timeout thành 404” hoặc “mọi duplicate thành lỗi hệ thống”; application service còn phải bổ sung context như loại lệnh, version kỳ vọng, quyền tenant và idempotency key.

## 2. Các tầng chịu trách nhiệm xử lý lỗi

~~~mermaid
flowchart TD
    Caller[HTTP / Event / Job] --> Controller[Controller / Consumer]
    Controller --> Service[Application service]
    Service --> Port[Port theo nghiệp vụ]
    Port --> Adapter[MongoDB / Redis / Cassandra / Neo4j adapter]
    Adapter --> Driver[Driver / Database]
    Driver -->|Result / Exception| Adapter
    Adapter -->|Storage outcome / failure| Port
    Port --> Service
    Service -->|Application result| Controller
    Controller -->|HTTP code / event outcome| Caller
~~~

**Adapter** nên:

- Hiểu loại thao tác đang thực hiện: đọc, tạo mới, upsert, update có điều kiện, xóa, transaction commit.
- Giải mã kết quả driver, phân loại ngoại lệ kỹ thuật và giữ `cause` để log nội bộ.
- Tránh dựng HTTP status trong lớp truy cập dữ liệu.
- Không tự retry một write không idempotent khi chưa biết trạng thái đã áp dụng hay chưa.

**Application service** nên:

- Xác định ý nghĩa của `matchedCount=0`, unique conflict hay version conflict trong use case.
- Kiểm tra invariant, quyền truy cập và ranh giới tenant.
- Chọn chính sách retry, fallback, idempotency và đối soát.
- Quyết định lỗi nào có thể chuyển thành kết quả nghiệp vụ dự kiến.

**Controller/consumer** nên:

- Chuyển application outcome thành status/code phù hợp cho kênh giao tiếp.
- Cung cấp thông điệp ổn định, an toàn và `requestId`/`operationId`.
- Không lộ stack trace hoặc thông tin kết nối.

**Observability** theo dõi toàn bộ chuỗi thông qua correlation ID, metric phân loại lỗi, retry budget và trace, không làm thay nhiệm vụ xử lý lỗi nghiệp vụ.

## 3. Xây dựng taxonomy trước khi viết `catch`

### 3.1. Phân loại theo ý nghĩa

| Nhóm | Ví dụ | Cách xử lý thông thường |
| --- | --- | --- |
| **VALIDATION** | Payload sai kiểu, field bắt buộc thiếu | Từ chối request, không gửi DB |
| **NOT_FOUND** | Đọc ID không tồn tại tại nguồn thích hợp | Kết quả vắng mặt có kiểm soát |
| **ALREADY_EXISTS** | Khóa nghiệp vụ vi phạm unique constraint | Trả conflict hoặc đối soát operation cũ |
| **VERSION_CONFLICT** | CAS/conditional update không đạt | Đọc lại, xem xét merge hoặc trả 409/412 |
| **BUSINESS_REJECTED** | Không thể chuyển `SHIPPED -> NEW` | Từ chối theo state machine |
| **FORBIDDEN** | Actor không có quyền sửa tài nguyên | 403 hoặc 404 che thông tin theo hợp đồng |
| **RATE_LIMITED/OVERLOADED** | Quá tải, quota, bị giới hạn request | Backoff, shedding, thông báo phù hợp |
| **TEMPORARILY_UNAVAILABLE** | Không kết nối, thiếu node/quorum, failover | Retry có điều kiện hoặc fallback an toàn |
| **READ_TIMEOUT** | Chưa có kết quả read trước deadline | Không suy ra entity thiếu |
| **WRITE_OUTCOME_UNKNOWN** | Ghi đã có thể tới DB nhưng ACK bị mất | Đối soát theo operation ID; không khẳng định thất bại |
| **BAD_STORED_DATA** | BSON/CQL/JSON property sai schema | Báo lỗi dữ liệu nội bộ, không giả thành 404 |
| **CONFIGURATION/PROGRAMMING_ERROR** | Query sai, codec sai, cấu hình driver lỗi | Không retry mù quáng; sửa code/config |

Một lỗi có thể mang **nhiều chiều thông tin**, không chỉ một mã:

1. **Kind:** lỗi thuộc nhóm nào?
2. **Operation:** READ, INSERT, CONDITIONAL_UPDATE, DELETE hay COMMIT?
3. **Knowledge:** biết chắc không áp dụng, đã áp dụng, hay chưa rõ?
4. **Retryability:** có thể retry, chỉ sau đối soát, hay không?
5. **Scope:** lỗi ở một key/document, transaction, partition hay toàn backend?

Ví dụ, `TIMEOUT` chỉ cho biết hết hạn chờ. Nếu timeout ở lần **đọc**, không có thay đổi đang cần xác nhận. Nếu timeout ở lần **ghi** sau khi request đã đi, outcome có thể chưa rõ. Hai trường hợp **không thể** chia sẻ một chính sách retry đơn giản.

### 3.2. “Có thể retry” khác “an toàn khi retry”

Một backend được khôi phục sau timeout là **điều kiện kỹ thuật** để lệnh có thể thử lại. Nhưng **an toàn nghiệp vụ khi retry** phụ thuộc:

- Lệnh có idempotent không?
- Có `operationId`/idempotency key không?
- Client đã biết lần trước không áp dụng chưa?
- Có điều kiện version, expected state hoặc unique key bảo vệ không?
- Driver đã tự retry một phần lệnh chưa?
- Side effect ngoài database (email, thanh toán, message) có xảy ra chưa?

Chẳng hạn retry một MongoDB `$inc` hoặc Redis `INCRBY` có thể cộng hai lần; retry cùng lệnh tạo mới bằng ID do server sinh ở mỗi lần có thể tạo hai thực thể. Đặt `retryable=true` từ exception alone là chưa đủ.

### 3.3. Mất kết nối khi ghi: luôn xét mức độ chắc chắn

~~~mermaid
sequenceDiagram
    participant Java as Java service
    participant DB as Database
    Java->>DB: WRITE operationId=op-117
    DB->>DB: Có thể đã áp dụng/commit
    DB--xJava: Response thất lạc
    Note over Java: Timeout không chứng minh WRITE thất bại
    Java->>DB: Query theo operationId hoặc version
    DB-->>Java: Bằng chứng trạng thái hiện tại
~~~

Khi driver biết request **chưa hề được gửi**, có thể phân loại “chưa thực hiện”. Nhưng khi không có bằng chứng này, ứng dụng phải bảo thủ và **không tuyên bố chắc chắn thất bại** chỉ vì exception của client.

## 4. Java 17: kiểu kết quả có tên, không ném raw exception

### 4.1. Kết quả của command

Với thao tác ghi quan trọng, có thể biểu diễn ba kết quả:

~~~java
enum ErrorCode {
    INVALID_INPUT,
    NOT_FOUND,
    ALREADY_EXISTS,
    VERSION_CONFLICT,
    BUSINESS_REJECTED,
    FORBIDDEN,
    DEPENDENCY_UNAVAILABLE,
    DATA_INVALID,
    INTERNAL_ERROR
}

record AppProblem(
        ErrorCode code,
        String safeMessage,
        boolean retrySuggested,
        String operationId) {}

sealed interface WriteOutcome
        permits Applied, Rejected, OutcomeUnknown {}

record Applied(long newVersion) implements WriteOutcome {}
record Rejected(AppProblem problem) implements WriteOutcome {}
record OutcomeUnknown(
        String operationId,
        String safeMessage) implements WriteOutcome {}
~~~

**`Applied`** chỉ được tạo khi thao tác đã đạt điều kiện thành công mà adapter/use case cam kết. **`Rejected`** là trường hợp được xác định chắc: validation lỗi, conditional write không khớp hoặc trùng key theo contract. **`OutcomeUnknown`** nghĩa là lệnh có thể đã tác động đến database nhưng hiện chưa có đủ bằng chứng để trả thành công/thất bại.

Không nên biểu diễn `OutcomeUnknown` bằng `Rejected(INTERNAL_ERROR)` rồi để một lớp khác tự retry, vì sẽ **đánh mất thông tin quan trọng nhất**.

### 4.2. Phân biệt kết quả đọc rỗng và lỗi đọc

~~~java
sealed interface Lookup<T>
        permits Found, Missing, LookupFailed {}

record Found<T>(T value) implements Lookup<T> {}
record Missing<T>() implements Lookup<T> {}
record LookupFailed<T>(AppProblem problem) implements Lookup<T> {}

record OrderView(
        String id,
        String status,
        long version) {}
~~~

`Missing` chỉ có ý nghĩa theo hợp đồng của đường đọc. Nếu đang đọc **Redis cache**, `Missing` thường là **cache miss**, không nên biến ngay thành `NOT_FOUND` của tài nguyên. Nếu đọc từ MongoDB source với chính sách độ mới phù hợp, application service có thể quyết định trả 404 khi không có document.

Với API đơn giản, `Optional<OrderView>` cho một lookup thành công nhưng vắng kết quả và **exception riêng cho lỗi hạ tầng** cũng hợp lệ. Điều quan trọng là **đừng dùng cùng `Optional.empty()` cho timeout và không có bản ghi**.

### 4.3. Chuyển loại lỗi từ adapter thành kết quả ứng dụng

Một kiểu nội bộ của tầng lưu trữ:

~~~java
enum StorageFailureKind {
    DUPLICATE_KEY,
    CONDITION_FAILED,
    INVALID_OPERATION,
    UNAVAILABLE,
    TIMEOUT,
    DECODE_FAILURE,
    UNEXPECTED
}

record StorageFailure(
        StorageFailureKind kind,
        String backend,
        boolean writeMayHaveExecuted,
        Throwable cause) {}

final class FailureTranslator {
    private FailureTranslator() {}

    static WriteOutcome forWrite(
            StorageFailure failure,
            String operationId) {

        if (failure.writeMayHaveExecuted()
                && (failure.kind() == StorageFailureKind.TIMEOUT
                    || failure.kind() == StorageFailureKind.UNAVAILABLE)) {
            return new OutcomeUnknown(
                    operationId,
                    "Chưa xác định được kết quả ghi; cần đối soát");
        }

        return switch (failure.kind()) {
            case DUPLICATE_KEY -> new Rejected(new AppProblem(
                    ErrorCode.ALREADY_EXISTS,
                    "Tài nguyên hoặc mã nghiệp vụ đã tồn tại",
                    false, operationId));
            case CONDITION_FAILED -> new Rejected(new AppProblem(
                    ErrorCode.VERSION_CONFLICT,
                    "Dữ liệu đã thay đổi; cần tải phiên bản mới",
                    false, operationId));
            case INVALID_OPERATION -> new Rejected(new AppProblem(
                    ErrorCode.INVALID_INPUT,
                    "Yêu cầu không hợp lệ",
                    false, operationId));
            case UNAVAILABLE, TIMEOUT -> new Rejected(new AppProblem(
                    ErrorCode.DEPENDENCY_UNAVAILABLE,
                    "Dịch vụ lưu trữ tạm thời không sẵn sàng",
                    true, operationId));
            case DECODE_FAILURE -> new Rejected(new AppProblem(
                    ErrorCode.DATA_INVALID,
                    "Không thể xử lý dữ liệu hiện có",
                    false, operationId));
            case UNEXPECTED -> new Rejected(new AppProblem(
                    ErrorCode.INTERNAL_ERROR,
                    "Không thể hoàn tất yêu cầu",
                    false, operationId));
        };
    }
}
~~~

Đây là **mẫu taxonomy**, chưa phải cơ chế bắt exception của tất cả driver. Trường `writeMayHaveExecuted` chỉ nên được gán sau khi xét **phase thao tác và bằng chứng từ driver**, không mặc định `false` chỉ vì không có ACK. Với thao tác đã xác nhận **không hề được gửi**, một `UNAVAILABLE` có thể là failure xác định; với thao tác đã gửi và đứt kết nối, phải bảo toàn nhánh `OutcomeUnknown`.

Chú ý trường hợp `DUPLICATE_KEY`: nếu request được retry với **cùng idempotency key**, duplicate có thể chính là bằng chứng **lần ghi trước đã thành công**. Cần tra bản ghi theo operation/payload fingerprint trước khi báo xung đột. Quy tắc này thuộc use case, không được suy từ error code 11000 đơn lẻ.

### 4.4. Không trộn exception domain và result tùy tiện

Một hệ thống có thể chọn:

- **Expected outcome** (không tìm thấy, version conflict, điều kiện không đạt) dùng kiểu kết quả.
- **Unexpected infrastructure failure** dùng exception đã chuẩn hóa và xử lý ở boundary.
- **Unknown outcome của write** dùng kiểu riêng bắt buộc workflow đối soát.

Hoặc có thể dùng `Result<T, Error>` nhất quán qua nhiều tầng. Nhưng không nên vừa trả `null`, vừa ném exception cho cùng một trường hợp, vừa trả `false` không mô tả nguyên nhân. Phải thiết kế một **contract ổn định, kiểm thử được**.

## 5. MongoDB: từ kết quả driver và write exception đến outcome

### 5.1. Đừng nhầm không khớp filter với lỗi hạ tầng

~~~javascript
db.orders.updateOne(
  {
    _id: "o-117",
    tenantId: "shop-a",
    status: "NEW",
    version: NumberLong(7)
  },
  {
    $set: { status: "PAID" },
    $inc: { version: NumberLong(1) }
  }
);
~~~

Nếu `matchedCount = 0`, không có exception nào cần thiết. Có thể:

1. `_id` không tồn tại.
2. `tenantId` không đúng.
3. Status đã khác `NEW`.
4. Version đã thay đổi.

Adapter chỉ biết **điều kiện tổng thể không khớp**. Application service có thể thực hiện một phép đọc khác, **theo scope và quyền phù hợp**, để quyết định `NOT_FOUND` hay `VERSION_CONFLICT`. Khi cần che thông tin của tenant khác, trả 404 ra bên ngoài dù nguyên nhân nội bộ là không được phép cũng có thể là chính sách đúng.

Đừng gọi `modifiedCount == 0` là “not found”: một update gán lại cùng giá trị có thể khớp document nhưng không thay đổi nó.

### 5.2. Duplicate key là một error code cụ thể

Trong MongoDB, duplicate key thường mang mã `11000`. Ví dụ có unique index:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, orderNoCanonical: 1 },
  { unique: true, name: "uniq_tenant_order_no" }
);
~~~

Khi hai request tạo cùng `orderNoCanonical` trong một tenant, một request có thể thành công, request kia nhận duplicate key. Nhưng:

- Không parse **chuỗi thông báo lỗi** để lấy `E11000` nếu driver có mã số có cấu trúc.
- Không mặc định mọi duplicate key là trùng business key `orderNo`: có thể trùng `_id` hoặc unique index khác.
- Không trả tên index/collection và giá trị khóa nhạy cảm ra API.
- Với retry có `operationId`, hãy kiểm tra có phải cùng operation đã được áp dụng hay không.

### 5.3. Java MongoDB Sync Driver: một adapter minh họa

~~~java
import com.mongodb.MongoException;
import com.mongodb.MongoSocketException;
import com.mongodb.MongoTimeoutException;
import com.mongodb.MongoWriteConcernException;
import com.mongodb.MongoWriteException;
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

final class MongoOrderCommands {
    private final MongoCollection<Document> orders;

    MongoOrderCommands(MongoCollection<Document> collection) {
        this.orders = collection.withWriteConcern(WriteConcern.MAJORITY);
    }

    WriteOutcome create(
            Document document,
            String operationId) {
        try {
            orders.insertOne(document);
            return new Applied(document.getLong("version"));
        } catch (MongoWriteException ex) {
            if (ex.getError().getCode() == 11000) {
                return new Rejected(new AppProblem(
                        ErrorCode.ALREADY_EXISTS,
                        "Đơn hàng hoặc khóa đã tồn tại",
                        false, operationId));
            }
            throw new StorageAdapterException(
                    "MongoDB rejected write", ex);
        } catch (MongoException ex) {
            if (ex instanceof MongoWriteConcernException
                    || ex instanceof MongoSocketException
                    || ex instanceof MongoTimeoutException) {
                return new OutcomeUnknown(
                        operationId, "Cần kiểm tra trạng thái tạo đơn");
            }
            throw new StorageAdapterException(
                    "MongoDB command failed", ex);
        }
    }

    WriteOutcome changeStatus(
            String tenant, String id,
            long expectedVersion,
            String nextStatus,
            String operationId) {
        try {
            UpdateResult result = orders.updateOne(
                    Filters.and(
                            Filters.eq("_id", id),
                            Filters.eq("tenantId", tenant),
                            Filters.eq("version", expectedVersion)),
                    Updates.combine(
                            Updates.set("status", nextStatus),
                            Updates.inc("version", 1L)));
            if (result.getMatchedCount() == 0) {
                return new Rejected(new AppProblem(
                        ErrorCode.VERSION_CONFLICT,
                        "Điều kiện cập nhật không khớp",
                        false, operationId));
            }
            return new Applied(expectedVersion + 1);
        } catch (MongoException ex) {
            if (ex instanceof MongoWriteConcernException
                    || ex instanceof MongoSocketException
                    || ex instanceof MongoTimeoutException) {
                return new OutcomeUnknown(
                        operationId, "Chưa xác nhận kết quả cập nhật");
            }
            throw new StorageAdapterException(
                    "MongoDB update failed", ex);
        }
    }
}

final class StorageAdapterException extends RuntimeException {
    StorageAdapterException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

Ví dụ giả định `_id` lưu string, `version` là Java `Long` trong `Document`, và validator đã bảo đảm tính hợp lệ của `status`. Code **bảo thủ** coi socket/timeout/write concern error của thao tác ghi là outcome cần đối soát; một lỗi chọn server trước khi gửi có thể xác định là chưa thực thi nếu có bằng chứng, nhưng không được đoán điều đó chỉ từ tên exception.

`changeStatus` ở trên trả `VERSION_CONFLICT` cho filter không khớp **theo hợp đồng đơn giản hóa**. Nếu API cần phân biệt not found, stale version và sai tenant, phải có bước giải nghĩa ở application service với quyền đọc phù hợp. Ngoài ra, trường hợp duplicate key do một **retry cùng operation** cần được đối soát trước khi trả 409.

### 5.4. Transaction error labels là tín hiệu riêng

Khi dùng MongoDB transaction, driver/server có thể cung cấp nhãn lỗi như:

- `TransientTransactionError`: một loại lỗi transient trong quá trình transaction có thể được thử lại theo hướng dẫn của driver.
- `UnknownTransactionCommitResult`: không chắc kết quả của việc **commit**, cần áp dụng logic retry commit/đối soát phù hợp thay vì khởi chạy lại mọi side effect mù quáng.

Driver có các helper/nhãn lỗi có cấu trúc; không nên phân loại bằng cách tìm cụm từ tiếng Anh trong `getMessage()`. Các API tiện ích như `withTransaction` có thể xử lý một số retry, nên application phải hiểu **driver đã làm gì** trước khi thêm vòng retry thứ hai.

Không gọi cổng thanh toán hay gửi email **bên trong callback transaction có thể chạy lại**, trừ khi side effect đó được thiết kế idempotent thực sự. Đối với tích hợp ngoài MongoDB, cân nhắc outbox.

### 5.5. BSON mapping error không phải “không tìm thấy”

Nếu document đã có `totalAmount` lưu sai kiểu hoặc trường quan trọng thiếu do schema migration lỗi, phép đọc có thể tìm thấy document nhưng mapper thất bại. Đó là **BAD_STORED_DATA**, không phải `NOT_FOUND`.

Phải phân biệt:

~~~text
find() trả 0 documents             -> lookup missing theo contract đọc
find() trả document, mapper lỗi     -> dữ liệu lưu sai/schema không hợp lệ
find() timeout                      -> chưa có kết quả đọc
find() trả document version cũ      -> có kết quả nhưng có thể stale
~~~

Đo số lỗi mapping theo `schemaVersion` và tên field an toàn, không ghi toàn bộ document có dữ liệu cá nhân vào log.

## 6. Redis: cache miss, điều kiện không đạt và lỗi lệnh

### 6.1. `nil` không phải exception

Redis core:

~~~redis
GET order:shop-a:o-117
~~~

Trả `nil` thường nghĩa key không có **ở nơi Redis đang đọc**. Nếu Redis là cache, đó chỉ là **cache miss**. Key có thể chưa warm, hết TTL, bị eviction, bị xóa hoặc nằm trên replica chưa đồng bộ. Không chuyển ngay thành `ORDER_NOT_FOUND` nếu chưa đọc nguồn.

~~~java
import io.lettuce.core.api.sync.RedisCommands;
import java.util.Optional;

final class RedisOrderCache {
    private final RedisCommands<String, String> redis;

    RedisOrderCache(RedisCommands<String, String> redis) {
        this.redis = redis;
    }

    Optional<String> cachedJson(String key) {
        String json = redis.get(key);
        return Optional.ofNullable(json);
    }
}
~~~

Lettuce synchronous `GET` có thể trả `null` khi key không tồn tại. Adapter cache phải phân biệt **không có key** với `RedisCommandTimeoutException`, `RedisConnectionException` hay payload JSON bị lỗi. Chúng phải đi theo ba nhánh khác nhau: **miss**, **hạ tầng lỗi**, **dữ liệu cache sai**.

### 6.2. Kết quả lệnh có điều kiện

~~~redis
SET claim:shop-a:slot-7 op-117 NX EX 60
~~~

Khi `NX` không đặt được key do key đã tồn tại, đây là **điều kiện không đạt**, không phải exception “Redis hỏng”. Với Redis hash:

~~~redis
HSET order:shop-a:o-117 status PAID
HGET order:shop-a:o-117 status
~~~

`HGET` không tìm thấy field trả nil, nhưng không có nghĩa hash/key toàn bộ chắc chắn không tồn tại: cần hiểu đúng yêu cầu đọc.

Khi dùng `WATCH` + `MULTI`/`EXEC`, transaction bị hủy vì watched key đổi là **xung đột concurrency có dự kiến**, khác với mất kết nối. Một script Lua CAS có thể chủ động trả:

~~~text
-1 = key không tồn tại
 0 = version conflict
 >0 = version mới
~~~

Đây là **quy ước script của ứng dụng**, không phải error code chuẩn của Redis. Mapper phải giữ đúng ý nghĩa được script định nghĩa.

### 6.3. Redis driver exception

Ví dụ những nhóm ngoại lệ Lettuce có thể gặp:

| Tín hiệu kỹ thuật | Kết luận an toàn | Không nên làm |
| --- | --- | --- |
| `RedisCommandTimeoutException` khi GET | Không biết giá trị cache hiện tại | Biến thành cache miss một cách âm thầm mà không có chính sách fallback |
| `RedisCommandTimeoutException` khi INCR | Kết quả tăng có thể chưa rõ | Gửi lại INCR ngay mà không dedup |
| `RedisConnectionException` | Kết nối Redis gặp vấn đề | Trả 404 vì key “không tìm thấy” |
| `RedisCommandExecutionException` | Server từ chối lệnh, ví dụ WRONGTYPE hoặc lỗi quyền/cấu hình | Retry mọi lỗi command với cùng payload |
| `GET` thành công trả nil | Key vắng ở nơi đọc | Báo Redis unavailable |
| CAS script trả conflict | Điều kiện app không đạt | Đổi thành HTTP 500 |

Lệnh Redis được gửi trong connection pool, pipeline, transaction hay cluster có đặc điểm lỗi khác nhau. `MOVED`, `ASK`, failover hoặc `READONLY` cần được driver/topology xử lý đúng; không tự regex thông báo lỗi để retry vô hạn.

### 6.4. Fallback cache phải có giới hạn

Nếu Redis lỗi nhưng MongoDB là nguồn dữ liệu:

~~~text
Redis GET timeout
  -> ghi metric cache failure
  -> chỉ fallback MongoDB nếu chính sách cho phép
  -> giới hạn concurrent fallbacks để tránh thundering herd
  -> không coi cache timeout là source not found
~~~

Không phải mọi hệ thống đều có thể bỏ qua Redis: khi Redis là nơi giữ khóa hoặc trạng thái phiên duy nhất, lỗi Redis có thể làm use case không tiếp tục an toàn được. Cách xử lý dựa trên **vai trò của Redis**, không chỉ tên công nghệ.

## 7. Cassandra: LWT `[applied]`, timeout, unavailable và invalid query

### 7.1. Ordinary read không ra hàng khác với lỗi quorum

Với bảng CQL:

~~~sql
CREATE TABLE orders_by_id (
    tenant_id text,
    order_id uuid,
    status text,
    version bigint,
    PRIMARY KEY ((tenant_id, order_id))
);
~~~

Một `SELECT` theo đầy đủ partition key có thể không trả row. Đó là kết quả lookup của lần đọc ở **consistency level được chọn**. Nếu replica còn trễ, việc đọc ở mức yếu cũng không nhất thiết chứng minh nguồn toàn cluster không có bản ghi.

Ngược lại:

- `UnavailableException`: không đáp ứng điều kiện node/replica cho thao tác theo semantics Cassandra.
- `ReadTimeoutException`: không nhận được đủ phản hồi đọc trong thời hạn.
- `WriteTimeoutException`: chưa đạt đủ phản hồi ghi; trạng thái có thể đã thay đổi trên một phần replica.
- `InvalidQueryException`: query không hợp lệ; đây thường là lỗi code/schema, không phải một lý do retry lặp mãi.

Các ngoại lệ cụ thể và cây nguyên nhân cần đối chiếu phiên bản Cassandra/Java Driver đang sử dụng. **Đừng suy từ exception của Cassandra rằng tất cả replica đều chưa ghi gì.**

### 7.2. LWT trả kết quả điều kiện thay vì ném exception

~~~sql
UPDATE orders_by_id
SET status = 'PAID', version = 8
WHERE tenant_id = 'shop-a'
  AND order_id = 550e8400-e29b-41d4-a716-446655440000
IF version = 7;
~~~

Với LWT, `[applied] = true` cho biết điều kiện đã thành công theo semantics của thao tác; `[applied] = false` cho biết điều kiện không đạt. Trong Java Driver 4:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import java.util.UUID;

final class CassandraOrderCommands {
    private final CqlSession session;
    private final PreparedStatement update;

    CassandraOrderCommands(CqlSession session) {
        this.session = session;
        update = session.prepare("""
            UPDATE orders_by_id
            SET status = ?, version = ?
            WHERE tenant_id = ? AND order_id = ?
            IF version = ?
            """);
    }

    WriteOutcome changeStatus(
            String tenant, UUID id,
            long expectedVersion,
            String newStatus,
            String operationId) {
        BoundStatement stmt = update.bind(
                newStatus, expectedVersion + 1,
                tenant, id, expectedVersion)
                .setConsistencyLevel(
                        DefaultConsistencyLevel.LOCAL_QUORUM)
                .setSerialConsistencyLevel(
                        DefaultConsistencyLevel.LOCAL_SERIAL);

        try {
            ResultSet result = session.execute(stmt);
            if (!result.wasApplied()) {
                return new Rejected(new AppProblem(
                        ErrorCode.VERSION_CONFLICT,
                        "Phiên bản đã thay đổi",
                        false, operationId));
            }
            return new Applied(expectedVersion + 1);
        } catch (com.datastax.oss.driver.api.core.servererrors
                .WriteTimeoutException ex) {
            return new OutcomeUnknown(
                    operationId, "Cần đối soát LWT sau timeout");
        } catch (com.datastax.oss.driver.api.core
                .DriverTimeoutException ex) {
            return new OutcomeUnknown(
                    operationId, "Cần đối soát kết quả đã gửi");
        }
    }
}
~~~

Đoạn này giả định datacenter có RF/cấu hình phù hợp với `LOCAL_QUORUM`/`LOCAL_SERIAL`. Trong triển khai đầy đủ, cần phân loại `AllNodesFailedException`, `UnavailableException`, lỗi schema, lỗi kết nối và trường hợp timeout trước khi gửi; không nên chỉ có hai `catch` trên.

Một số thao tác LWT trả row chứa thêm trạng thái hiện tại khi không áp dụng; các trường đó giúp diễn giải conflict, nhưng phải đọc đúng kiểu và cân nhắc dữ liệu có được phép đưa ra ngoài hay không. **`wasApplied() == false` không mặc định nghĩa là tài nguyên không tồn tại**.

### 7.3. Khác biệt giữa consistency và conditional update

Đặt ordinary `UPDATE` ở `QUORUM` giúp điều khiển số replica xác nhận; nó **không tự tạo CAS**. Để bảo vệ version/invariant, cần câu CQL `IF` hoặc cơ chế nghiệp vụ tương ứng.

Nếu write timeout xảy ra sau khi một phần replica đã xử lý, ứng dụng phải xác định **kết quả chưa rõ**; nếu sau đó nhận một LWT conflict, cũng chưa đủ chứng minh lệnh trước đã thất bại, vì **có thể chính lần trước đã áp dụng**. Nên dùng operation ID và logic đối soát phù hợp.

### 7.4. Driver tự retry và client tự retry có thể tương tác

Cassandra Java Driver có chính sách retry cho một số tình huống. Trước khi thêm wrapper `retry(3)` quanh mọi lời gọi, phải kiểm tra:

- Driver có retry lệnh đó chưa?
- Query có idempotent được khai báo đúng không?
- Lệnh có dùng counter/conditional update hoặc side effect không?
- Deadline tổng là bao nhiêu, có backoff và jitter không?
- Có tránh retry storm khi cả cluster chậm không?

Một retry policy không thể tự biết ý nghĩa của operation thanh toán hay nghiệp vụ. **Tính idempotent của CQL statement** và **idempotency của use case** không hoàn toàn giống nhau, nhất là khi còn phát event hoặc gọi dịch vụ ngoài.

## 8. Neo4j: lỗi transaction, constraint và kết quả MATCH rỗng

### 8.1. Không có record không có nghĩa driver hỏng

~~~cypher
MATCH (o:Order {tenantId: $tenantId, uid: $orderId})
MATCH (o)-[:HAS_SHIPMENT]->(s:Shipment)
RETURN o.uid AS orderId, s.uid AS shipmentId;
~~~

Khi kết quả rỗng, có thể không có node `Order`, hoặc node có nhưng thiếu quan hệ `HAS_SHIPMENT`. Nếu use case cần phân biệt, hãy dùng query phù hợp hoặc `OPTIONAL MATCH` sau khi xác định node gốc.

### 8.2. Constraint violation khác transient error

Neo4j có nhóm exception kỹ thuật theo lỗi client, database và trạng thái tạm thời. Một unique constraint có thể từ chối tạo hai node cùng business key; đó có thể được chuyển thành `ALREADY_EXISTS`. Nhưng một Cypher query sai cú pháp, thiếu parameter hoặc sai privilege **không phải** một xung đột nghiệp vụ hợp lệ để tự động trả 409.

Phân loại nên sử dụng **error code có cấu trúc** và class exception từ Neo4j Driver:

- Một số constraint violation xác định là business conflict khi khớp invariant mà adapter quản lý.
- `ServiceUnavailableException` hoặc `SessionExpiredException` nói rằng kết nối/session có vấn đề; nếu đang commit, outcome có thể chưa rõ.
- `TransientException` có thể thích hợp cho retry theo chính sách của managed transaction.
- `ClientException` do query sai là lỗi code/config, không nên tự gộp thành `INVALID_INPUT` của người dùng.

Error code cụ thể có thể thay đổi theo phiên bản Neo4j; mapping cần test theo phiên bản triển khai và không dựa duy nhất vào text của `getMessage()`.

### 8.3. Java Driver: transaction callback phải an toàn khi chạy lại

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.Values;

final class Neo4jOrderLookup {
    private final Driver driver;

    Neo4jOrderLookup(Driver driver) {
        this.driver = driver;
    }

    boolean exists(String tenantId, String orderId) {
        try (Session session = driver.session()) {
            return session.executeRead(tx -> tx.run("""
                MATCH (o:Order {tenantId: $tenantId, uid: $orderId})
                RETURN count(o) > 0 AS present
                """, Values.parameters(
                    "tenantId", tenantId,
                    "orderId", orderId))
                .single().get("present").asBoolean());
        }
    }
}
~~~

Ví dụ dùng managed transaction đọc. Một lỗi driver có thể phát sinh lúc mở session, chạy query, consume result hoặc commit, tùy loại thao tác. Không được:

~~~java
// Phản ví dụ: biến mọi exception Neo4j thành "node không tồn tại".
try {
    return lookup.exists(tenantId, id);
} catch (Exception ignored) {
    return false;
}
~~~

`executeWrite` trong managed transaction có thể retry callback đối với một số transient failure. Do đó callback phải tránh **side effect bên ngoài transaction** không idempotent. Nếu update graph thành công nhưng phản hồi commit thất lạc, caller cần đối soát operation/version trước khi gửi lại một tác động không an toàn.

### 8.4. Business conflict cần bảo vệ tại nơi ghi

Nếu hai người cùng gán một đơn cho nhân viên khác, một câu query chỉ `MATCH` rồi `SET` không bảo đảm invariant sau khi một request khác thay dữ liệu. Cần transaction, version/lock hoặc constraint ở đúng phạm vi. Khi condition không đạt, trả `VERSION_CONFLICT`; nếu transaction lỗi vì mất kết nối, không được chuyển thành conflict chỉ vì chưa thấy dữ liệu mới.

## 9. Ánh xạ lỗi thành HTTP mà không làm lộ dữ liệu

Một bảng mapping ở boundary API:

| Application outcome | HTTP thường gặp | Ghi chú |
| --- | --- | --- |
| Create thành công | `201 Created` | Có thể kèm Location/version |
| Get nguồn hợp lệ nhưng không có | `404 Not Found` | Có thể cố ý che tài nguyên không được phép |
| Đối tượng đã bị xóa và API công bố điều đó | `410 Gone` | Không bắt buộc cho mọi soft delete |
| Payload sai cú pháp/kiểu | `400 Bad Request` | Trả field violations an toàn |
| Dữ liệu hợp lệ về cú pháp nhưng sai quy tắc miền | `422 Unprocessable Content` hoặc `409` | Phải định nghĩa nhất quán |
| Trùng business key | `409 Conflict` | Idempotent replay có thể trả kết quả cũ |
| CAS conflict không dựa trên HTTP precondition | `409 Conflict` | Kèm mã `VERSION_CONFLICT` |
| `If-Match` không khớp | `412 Precondition Failed` | Dùng với ETag/version phù hợp |
| API yêu cầu precondition nhưng request thiếu | `428 Precondition Required` | Nếu hợp đồng buộc phải dùng |
| Rate limit của API | `429 Too Many Requests` | Retry-After nếu có thời điểm hợp lý |
| Hạ tầng tạm thời không sẵn sàng | `503 Service Unavailable` | Có thể kèm Retry-After phù hợp |
| Gateway/upstream timeout | `504 Gateway Timeout` khi đúng vai trò | Không khẳng định write chưa áp dụng |
| Dữ liệu lưu sai/schema lỗi | `500` hoặc `503` theo kiến trúc | Log nội bộ, không trả nội dung database |
| Write outcome unknown | Không có một mã HTTP chung bắt buộc | Ưu tiên operation ID + endpoint đối soát; `202` chỉ khi thực sự nhận xử lý bất đồng bộ có theo dõi |

Không gộp mọi exception thành 500, nhưng cũng **không biến lỗi server thành 400** chỉ vì Neo4j `ClientException` có chữ “Client” trong tên class.

### 9.1. Ví dụ phản hồi lỗi ổn định

~~~json
{
  "type": "about:blank",
  "title": "Conflict",
  "status": 409,
  "code": "VERSION_CONFLICT",
  "detail": "Dữ liệu đã thay đổi. Vui lòng tải lại.",
  "requestId": "req-14ea"
}
~~~

Đây là dạng response tương thích cách tổ chức **Problem Details** với extension `code` và `requestId`. API phải định nghĩa rõ schema và content type mà nó dùng. **Không** đưa `sqlState`, raw stack trace, MongoDB shard host, Redis key chứa bí mật hay thông báo “unique index on customer_ssn” ra client.

Một response cho kết quả chưa rõ:

~~~json
{
  "code": "WRITE_OUTCOME_UNKNOWN",
  "message": "Chưa thể xác nhận kết quả. Hãy kiểm tra trạng thái thao tác.",
  "operationId": "pay-shop-a-o-117",
  "requestId": "req-14ea"
}
~~~

Nếu hệ có endpoint `/operations/{operationId}`, client có thể tra trạng thái thay vì tự gửi lại nghiệp vụ với ID mới. Nếu chưa có cơ chế theo dõi bất đồng bộ, **không nên** trả `202 Accepted` như thể hệ có workflow xử lý chắc chắn.

### 9.2. Không lộ thông tin qua not found và forbidden

Trong hệ đa tenant:

~~~text
ORDER_NOT_FOUND tại tenant A
ORDER_EXISTS_BUT_OWNED_BY_TENANT_B
~~~

có thể đều được trả 404 cho caller không có quyền để tránh tiết lộ tài nguyên của tenant B. Tuy nhiên, log nội bộ vẫn cần ghi **phân loại an toàn** và correlation ID, không để client lợi dụng sự khác nhau giữa lỗi để dò ID tài nguyên.

Một database lookup không có filter `tenantId` có thể làm lộ tồn tại và dữ liệu dù error mapper hoàn hảo. **Authorization và tenant scoping** phải được thực hiện trước/trong truy vấn, không giao toàn bộ trách nhiệm cho bộ ánh xạ exception.

## 10. Retry, circuit breaker và kết quả ghi chưa rõ

### 10.1. Ma trận quyết định theo loại thao tác

| Operation | Khi gặp timeout | Quyết định an toàn |
| --- | --- | --- |
| `GET` theo ID | Chưa đọc được dữ liệu | Retry giới hạn nếu chính sách cho phép; không trả not found |
| `SET` cache theo key và giá trị xác định | Có thể đã đặt giá trị | Có thể retry nếu cùng giá trị, version/TTL policy và side effect an toàn |
| MongoDB `insertOne` với ID ổn định | Có thể đã tạo bản ghi | Tra theo ID/operation và payload trước khi retry |
| MongoDB `$inc` | Có thể đã tăng một lần | Không retry mù quáng; cần dedup/sổ operation |
| Redis `INCRBY` | Có thể đã tăng | Đối soát operation; không gửi lại vì timeout đơn lẻ |
| Cassandra LWT | Có thể đã applied hoặc chưa | Kiểm tra version/operation; không coi timeout là `[applied]=false` |
| Neo4j write transaction | Có thể đã commit | Dùng managed transaction đúng cách và outcome tracking |
| Phát event/charge payment | Side effect ngoài DB có thể đã xảy ra | Idempotency key phía đích và outbox/workflow |

### 10.2. Driver retry và application retry là hai tầng

MongoDB Java Driver có retryable reads/writes và transaction retry trong các cấu hình hỗ trợ. Cassandra Java Driver có retry policy; Neo4j managed transactions có thể retry transient errors. Redis client có cơ chế reconnect/cluster routing tùy thư viện.

Điều này nghĩa là **một lần gọi method Java có thể tương ứng hơn một attempt kỹ thuật**. Application cần biết:

- Điều kiện nào driver tự retry?
- Retry đó có áp dụng cho đúng thao tác và topology không?
- Có bảo vệ idempotency theo nghiệp vụ chưa?
- Có tổng timeout/deadline áp dụng cho mọi attempt không?

Một vòng `while (true) retry();` quanh mỗi driver call có thể biến một sự cố ngắn thành **retry storm**. Dùng retry budget, exponential backoff, jitter, rate limiting và circuit breaker theo yêu cầu hệ.

### 10.3. Circuit breaker không có nghĩa dữ liệu không tồn tại

Khi dependency không sẵn sàng, circuit breaker có thể từ chối gọi database. Đây là **DEPENDENCY_UNAVAILABLE**, không phải not found. Nếu backend chỉ là cache, có thể fallback nguồn; nếu backend là nguồn có thẩm quyền của thanh toán, có thể phải từ chối xử lý theo cách an toàn.

Không mở đường fallback sang replica stale cho thao tác **kiểm tra quyền, cấp phát tồn kho hoặc xác minh thanh toán** khi đường đọc chính không sẵn sàng, trừ khi fallback có bảo đảm đủ mạnh theo hợp đồng nghiệp vụ.

### 10.4. Ghi chắc đã thất bại khác ghi chưa biết

Hãy giữ hai trường hợp:

~~~text
DEFINITELY_REJECTED:
  Kiểm tra điều kiện atomic không đạt, validation lỗi,
  hoặc server trả lỗi rõ ràng trước khi áp thao tác.

OUTCOME_UNKNOWN:
  Lệnh có thể đã đến/được áp dụng, nhưng client không nhận
  được bằng chứng hoàn tất theo mức ACK yêu cầu.
~~~

Nếu timeout ở thời điểm `COMMIT`, cần đặc biệt thận trọng: một request trả lỗi có thể đã làm thay đổi dữ liệu. Đối soát dựa trên **operation ID ổn định và bằng chứng nguồn**, không chỉ so sánh một field có vẻ đã đạt giá trị mong muốn.

## 11. Quan sát, cảnh báo và bảo mật thông tin lỗi

### 11.1. Log hai lớp: công khai và nội bộ

**Response** chỉ nên có code ổn định, message an toàn và request/operation ID.

**Log nội bộ** có thể có:

~~~text
operation=order.changeStatus
backend=mongodb
failureKind=TIMEOUT
outcomeKnowledge=UNKNOWN
attempt=2
requestId=req-14ea
operationId=op-117
expectedVersion=7
durationMs=2040
~~~

Không đưa password, token, connection string có credential, raw key nhạy cảm, query chứa dữ liệu cá nhân hay document toàn bộ vào log. Khi cần phân tích query, dùng query shape/tên operation/collection ở mức phù hợp với chính sách bảo mật.

### 11.2. Chỉ số cần theo dõi

| Chỉ số | Câu hỏi giúp trả lời |
| --- | --- |
| `storage_operations_total{backend,operation,outcome}` | Có bao nhiêu đọc/ghi thành công, conflict, unavailable? |
| `storage_operation_duration` p50/p95/p99 | Độ trễ tăng ở backend hay adapter nào? |
| `version_conflicts_total` | Xung đột nghiệp vụ nhiều bất thường không? |
| `write_outcome_unknown_total` | Có bao nhiêu thao tác phải đối soát? |
| `write_reconciliations_total{result}` | Đối soát thành công, đang chờ hay cần can thiệp? |
| `retry_attempts_total` | Có retry storm hoặc retry hai tầng không? |
| `cache_fallback_total` | Redis lỗi làm nguồn chịu tải tăng bao nhiêu? |
| `bad_stored_data_total{schemaVersion}` | Migration/codec nào đang gây lỗi? |
| `dependency_circuit_state` | Backend nào đang bị cách ly? |

Không dùng raw `orderId`, `tenantId`, `operationId` hay exception message làm label metric có cardinality cao. Có thể dùng correlation ID trong trace/log với cơ chế giới hạn truy cập và lưu giữ phù hợp.

### 11.3. Error budget và SLO

Chỉ nhìn tổng `500` chưa đủ: một hệ có thể che timeout thành `404`, khiến dashboard trông ít lỗi nhưng nghiệp vụ sai. Cần đặt mục tiêu rõ:

~~~text
99% read theo khóa trả kết quả hợp lệ hoặc missing có cơ sở
trong ngân sách latency đã công bố.

100% write timeout có khả năng đã áp dụng được gắn trạng thái
UNKNOWN hoặc có bằng chứng đối soát trước retry.

Tỷ lệ mapping lỗi thành not found sai phải bằng 0 trong test.
~~~

Đây là ví dụ về **hợp đồng chất lượng**, không phải chỉ số mặc định. Trong hệ thực tế cần định nghĩa workload, thời gian đo và phạm vi áp dụng.

## 12. Kiểm thử mapping theo hợp đồng

### 12.1. Test thuần cho mapper

Lớp `FailureTranslator` ở mục 4 không cần kết nối database để kiểm tra cách biến nhóm lỗi đã được chuẩn hóa thành outcome:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class FailureTranslatorTest {
    @Test
    void duplicateKeyBecomesAlreadyExists() {
        StorageFailure failure = new StorageFailure(
                StorageFailureKind.DUPLICATE_KEY,
                "mongodb", false, new IllegalStateException());

        WriteOutcome result =
                FailureTranslator.forWrite(failure, "op-101");

        Rejected rejected = assertInstanceOf(Rejected.class, result);
        assertEquals(ErrorCode.ALREADY_EXISTS,
                rejected.problem().code());
        assertFalse(rejected.problem().retrySuggested());
    }

    @Test
    void sentWriteTimeoutRemainsUnknown() {
        StorageFailure failure = new StorageFailure(
                StorageFailureKind.TIMEOUT,
                "cassandra", true, new RuntimeException());

        WriteOutcome result =
                FailureTranslator.forWrite(failure, "op-102");

        OutcomeUnknown unknown =
                assertInstanceOf(OutcomeUnknown.class, result);
        assertEquals("op-102", unknown.operationId());
    }

    @Test
    void timeoutKnownBeforeSendIsNotUnknown() {
        StorageFailure failure = new StorageFailure(
                StorageFailureKind.UNAVAILABLE,
                "redis", false, new RuntimeException());

        WriteOutcome result =
                FailureTranslator.forWrite(failure, "op-103");

        Rejected rejected = assertInstanceOf(Rejected.class, result);
        assertEquals(ErrorCode.DEPENDENCY_UNAVAILABLE,
                rejected.problem().code());
    }
}
~~~

Các test kiểm tra **hợp đồng mapper**, không chứng minh rằng `MongoWriteConcernException` hay `WriteTimeoutException` được driver phát sinh đúng như kỳ vọng. Phần đó cần integration test hoặc fault injection tại adapter.

### 12.2. Test bảng dữ liệu (table-driven test)

Một ma trận ít nhất phải có:

| Input tầng adapter | Operation | Kết quả ứng dụng bắt buộc |
| --- | --- | --- |
| Mongo duplicate key 11000 | CREATE | `ALREADY_EXISTS` hoặc idempotency replay result |
| Mongo matchedCount=0 | CONDITIONAL_UPDATE | Condition failed, sau đó domain phân loại |
| Mongo write concern timeout | WRITE | `OutcomeUnknown` nếu chưa có bằng chứng chắc chắn không áp dụng |
| Redis GET nil | CACHE_READ | `CacheMiss`, không tự tạo 404 |
| Redis command timeout | CACHE_READ | Cache unavailable/fallback có kiểm soát |
| Redis INCR timeout | NON_IDEMPOTENT_WRITE | Unknown outcome, không cộng lại mù quáng |
| Redis WATCH conflict | CONDITIONAL_UPDATE | Version conflict, không phải unavailable |
| Cassandra LWT `[applied]=false` | CONDITIONAL_UPDATE | `VERSION_CONFLICT` |
| Cassandra WriteTimeout | WRITE | Unknown outcome nếu có thể đã áp dụng |
| Cassandra InvalidQuery | READ/WRITE | Lỗi code/schema, không retry vô hạn |
| Neo4j MATCH không ra record | READ | Kết quả không khớp query, không phải driver error |
| Neo4j uniqueness violation | CREATE | Business conflict nếu đúng ràng buộc quản lý |
| Neo4j session/commit timeout | WRITE | Bảo toàn trạng thái chưa rõ |
| Mapper phát hiện field sai kiểu | READ | `DATA_INVALID`, không phải not found |
| Thiếu quyền tenant | READ/WRITE | Không lộ tài nguyên tenant khác |

Không nên chỉ test giá trị `errorCode`. Hãy assert thêm: **có được retry tự động không, có ghi đủ operation ID không, có an toàn cho client không, có vô tình thay đổi dữ liệu không**.

### 12.3. Integration test với database/driver thật

Cần thực hiện riêng các kịch bản phù hợp:

**MongoDB:** tạo unique index rồi thử insert trùng; conditional update với version stale; simulate failover/timeout trong môi trường test; kiểm tra read preference và read concern.

**Redis:** `GET` key vắng mặt, key hết TTL, lỗi WRONGTYPE, WATCH bị thay key giữa chừng, timeout khi `INCR` đã có khả năng chạy; kiểm tra chính sách fallback và TTL.

**Cassandra:** LWT success/failure, RF và read/write CL phù hợp, lỗi unavailable/timeout, prepared statement invalid; phân biệt `[applied]` với exception.

**Neo4j:** uniqueness constraint, `MATCH` rỗng, thiếu quan hệ, managed transaction retry, lỗi session và bookmark/độ mới đọc khi cluster hỗ trợ.

**Lưu ý:** mock không chứng minh được ngữ nghĩa ACK, rollback, replica lag, race condition, timeouts hay kết quả commit chưa rõ. Fault injection phải được kiểm soát, sử dụng môi trường thử nghiệm được cấp quyền, và xác minh **dữ liệu cuối** chứ không chỉ số lần exception.

### 12.4. Test an toàn thông tin

Tạo giả lập exception có nội dung chứa:

~~~text
mongodb://user:secret@internal-host:27017
key=customer:private:ssn
token=secret-token
~~~

Gọi error mapper và HTTP serializer. Assert response **không chứa** `secret`, hostname nội bộ, stack trace hoặc query có dữ liệu nhạy cảm; chỉ có error code, message an toàn và request ID. Log nội bộ cũng phải có quy tắc redact và retention.

### 12.5. Test tính ổn định khi retry

Một kịch bản:

~~~text
1. Client gửi CREATE operationId=op-117
2. DB áp dụng CREATE, response bị mất
3. Client nhận TIMEOUT -> OutcomeUnknown
4. Client gọi GET /operations/op-117
5. Service xác nhận operation đã thành công
6. Client không tạo thêm order mới
~~~

Test ngược:

~~~text
1. Ghi chưa tới DB và có bằng chứng xác nhận điều đó
2. Service dùng cùng operationId và ID thực thể
3. Thử lại theo chính sách và xác nhận kết quả
4. Không sinh side effect lặp ngoài DB
~~~

Một integration test quan trọng là **hai request dùng cùng idempotency key nhưng khác payload** phải bị từ chối hoặc giải quyết theo hợp đồng, không bị coi như hai lệnh độc lập hợp lệ.

## 13. Tình huống thiết kế: đặt hàng và cập nhật nhiều kho

Một ứng dụng Java có:

- **MongoDB** lưu đơn hàng có `tenantId`, `orderNo`, `version`, trạng thái thanh toán.
- **Redis** cache đơn hàng và giữ một số trạng thái tạm.
- **Cassandra** lưu các sự kiện theo dõi xử lý.
- **Neo4j** lưu quan hệ đơn hàng – lô hàng – tuyến vận chuyển.

Yêu cầu:

1. Người dùng gửi `POST /orders` với mã `SO-117`, `operationId=op-117`.
2. MongoDB tạo đơn thành công nhưng client timeout.
3. Client gửi lại `POST` với cùng `operationId` và payload.
4. Redis cache chưa có key.
5. Cassandra LWT để cập nhật projection trả `[applied]=false`.
6. Neo4j query quan hệ lô hàng không có record.

### 13.1. Câu hỏi

1. Có nên gọi lại `insertOne` ngay với ID mới không? Vì sao?
2. Khi MongoDB trả duplicate key 11000 ở lần thử tiếp theo, nên luôn trả 409 hay có trường hợp trả lại kết quả lần trước?
3. Redis cache miss khác `ORDER_NOT_FOUND` như thế nào?
4. `[applied]=false` ở Cassandra là lỗi mạng, không có row hay một kết quả CAS không đạt?
5. Neo4j `MATCH` không có record đủ chứng minh không có Order không?
6. Nếu xử lý timeout bằng cách retry cả chuỗi MongoDB → Cassandra → Neo4j, những tác động nào có thể lặp lại?
7. API nên trả những error code và thông tin gì để không làm lộ dữ liệu tenant khác?
8. Hãy viết test phân biệt `READ_TIMEOUT`, `WRITE_OUTCOME_UNKNOWN` và `VERSION_CONFLICT`.

### 13.2. Hướng giải

**Câu 1:** không. Giữ ổn định `operationId` và ID/khóa nghiệp vụ; tra kết quả lần ghi đầu ở nguồn có thẩm quyền. Timeout không chứng minh đơn chưa được tạo.

**Câu 2:** duplicate key có thể là do retry **cùng operation đã thành công**. Nếu payload fingerprint và ownership khớp, trả lại kết quả đã lưu; nếu trùng business key bởi operation khác, trả conflict.

**Câu 3:** Redis chỉ là cache. `GET nil` nói key vắng tại cache; nguồn MongoDB vẫn có thể chứa đơn. Fallback có giới hạn và không dùng cache miss để bỏ qua quyền truy cập.

**Câu 4:** là kết quả điều kiện của LWT **không được áp dụng**, không phải write timeout. Service cần xem version và contract để xử lý conflict; không tự kết luận entity vắng mặt.

**Câu 5:** không. Query pattern có thể thiếu quan hệ dù node Order tồn tại. Cần query node gốc riêng hoặc dùng `OPTIONAL MATCH`, cùng xem xét stale read nếu có cluster.

**Câu 6:** tạo trùng đơn, cộng trạng thái hai lần, phát event lặp, thêm quan hệ hoặc gửi thông báo trùng nếu không có idempotency. Cần outbox/event ID/version và consumer xử lý lại an toàn.

**Câu 7:** response có code ổn định (`ALREADY_EXISTS`, `VERSION_CONFLICT`, `DEPENDENCY_UNAVAILABLE`, `WRITE_OUTCOME_UNKNOWN`), message an toàn và request/operation ID; không đưa hostname, query, key/ID tenant khác hay stack trace.

**Câu 8:** test read timeout phải cho kết quả lỗi đọc chứ không phải missing; write timeout sau khi gửi phải là unknown; LWT false/conditional mismatch là conflict xác định. Khẳng định retry policy khác nhau giữa ba trường hợp.

## 14. Checklist trước khi đưa error mapper vào production

1. **Liệt kê từng đường đọc/ghi** và điều kiện thành công có thể kiểm chứng.
2. **Xây taxonomy ổn định**: validation, missing, conflict, unavailable, timeout, unknown, data invalid.
3. **Định nghĩa rõ `outcome unknown`** cho lệnh ghi có thể đã được áp dụng.
4. **Không parse thông điệp lỗi** khi driver cung cấp error code/label có cấu trúc.
5. **Không lộ exception kỹ thuật** ra controller, event hoặc SDK public.
6. **Không biến mọi query rỗng thành not found** nếu đó là cache/secondary/projection.
7. **Không biến mọi exception thành Optional.empty() hoặc HTTP 404**.
8. **Đưa quyền/tenant vào filter/khóa** và giữ chính sách chống dò tài nguyên.
9. **Tách idempotency khỏi retryability**; hiểu driver đã tự retry gì.
10. **Dùng version/CAS/condition** để phân biệt conflict với lost update.
11. **Kiểm tra payload mapper** và phân loại dữ liệu sai schema riêng.
12. **Đưa deadline, backoff, retry budget và circuit breaker** vào vận hành.
13. **Có operation ID và đường đối soát** cho các lệnh quan trọng.
14. **Thiết kế thông điệp client an toàn**, có error code ổn định và request ID.
15. **Ghi metric theo nhóm lỗi**, không dùng ID nhạy cảm làm metric label.
16. **Kiểm thử mapper bằng unit test** và behavior backend bằng integration/failure test.
17. **Kiểm thử tình huống đã commit nhưng mất ACK** trước khi tự động retry write.
18. **Kiểm tra end-to-end** rằng lỗi ngoài MongoDB/Redis/Cassandra/Neo4j không làm sai trạng thái nghiệp vụ nguồn.

## Kết luận

**Ánh xạ ngoại lệ kỹ thuật** không đơn giản là đổi `MongoWriteException`, `RedisCommandTimeoutException`, Cassandra LWT failure hay Neo4j `ClientException` thành một HTTP status. Một error mapper tốt **giữ được ý nghĩa của thao tác**, phân biệt kết quả dự kiến với lỗi hạ tầng, và không che **kết quả ghi chưa rõ** bằng một thông báo thất bại chắc chắn. Trong ứng dụng Java truy cập MongoDB, Redis, Cassandra và Neo4j, hãy tách adapter, use case và API boundary; dùng outcome có kiểu, error code ổn định, idempotency, version/condition và các phép kiểm thử bao phủ timeout, conflict, mapping error cùng replica/cache lag. Khi mọi kết quả đều có nghĩa và có bằng chứng kiểm thử, hệ thống vừa dễ vận hành hơn vừa tránh những lỗi dữ liệu nghiêm trọng do xử lý ngoại lệ sai.
