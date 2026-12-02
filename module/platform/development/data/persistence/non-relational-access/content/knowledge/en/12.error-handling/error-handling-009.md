# Xử lý lỗi từng phần trong thao tác nhiều bản ghi

Một API nhập 1.000 đơn hàng trả về lỗi sau khi xử lý được 600 đơn. Nếu ứng dụng Java gửi lại toàn bộ batch mà không có cơ chế nhận diện từng đơn, 600 bản ghi đã ghi có thể bị tạo trùng, cập nhật thêm lần nữa hoặc phát sự kiện hai lần. Nếu coi toàn bộ batch đã thất bại thì mất thông tin; nếu trả “thành công” thì che giấu 400 đơn chưa được xử lý. **Xử lý lỗi từng phần (partial failure)** vì thế là bài toán về ranh giới nguyên tử, xác nhận kết quả, idempotency và khả năng đối soát, không chỉ là `try/catch`.

Bài học thuộc chương **Xử lý lỗi** trong module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Phạm vi là cách ứng dụng Java đọc/ghi dữ liệu NoSQL dạng document, key–value, wide-column và graph với MongoDB, Redis, Cassandra, Neo4j. Người học cần đánh giá **loại thao tác, giao dịch, chỉ mục/khóa truy vấn, mức nhất quán, topology và retry** để quyết định bản ghi nào đã áp dụng, bản ghi nào bị từ chối và bản ghi nào chưa thể xác định.

Sau bài học, người học có thể:

- Nhận ra sự khác nhau giữa **thành công một phần**, **xác nhận một phần**, **hiển thị một phần** và **kết quả chưa xác định**.
- So sánh `bulkWrite` MongoDB, Redis pipeline và `MULTI/EXEC`, Cassandra batch, Neo4j transaction và xử lý theo chunk.
- Thiết kế khóa định danh/idempotency, báo cáo kết quả **từng mục**, kế hoạch retry và đối soát sau timeout.
- Tổ chức API nhập dữ liệu hoặc job nền để phục hồi từ giữa batch mà không phát sinh tác dụng phụ trùng.
- Kiểm thử lỗi với dữ liệu thật, concurrent writers, failover và đường đọc sau ghi.

## 1. “Một batch” không mặc nhiên là “một transaction”

Một batch là **cách gom nhiều thao tác** để gửi, xử lý hoặc theo dõi. Nó không tự xác định tính nguyên tử.

Giả sử client gửi năm phần tử có định danh `E1` đến `E5`:

```text
Request import [E1, E2, E3, E4, E5]
             |
             v
          Database
         /    |     \
 E1 OK    E2 OK     E3 rejected
            E4 ?      E5 not sent
             |
             v
       Client timeout
```

Từ phía client, “batch thất bại” chỉ cho biết chưa có một kết quả hoàn chỉnh. Tình trạng thực tế có thể gồm:

| Trạng thái từng mục | Ý nghĩa | Hành động phù hợp |
| --- | --- | --- |
| `APPLIED` | Database xác nhận thao tác đã được áp dụng theo write semantics được chọn | Ghi kết quả, không thực hiện lại side effect |
| `ALREADY_APPLIED` | Đã có thao tác cùng idempotency key và **nội dung tương đương** | Trả kết quả cũ; không tự tạo thêm |
| `REJECTED` | Đã xác nhận lỗi validation, conflict, quyền hoặc điều kiện nghiệp vụ | Không retry nguyên vẹn; sửa đầu vào hoặc báo người dùng |
| `PENDING` | Chưa gửi hoặc còn trong hàng đợi bền | Xử lý tiếp theo lịch |
| `RETRYABLE_FAILURE` | Lỗi kỹ thuật có thể thử lại **vì đã xác minh lệnh chưa được gửi** hoặc thao tác có idempotency đủ mạnh | Retry có giới hạn; nếu chưa xác định được tác dụng của write, dùng `UNKNOWN` |
| `UNKNOWN` | Lệnh có thể đã đến server/commit nhưng client không nhận đủ bằng chứng | Đối soát theo operation ID/business key trước khi retry |

**Điểm phân biệt quan trọng:** `REJECTED` là kết quả hợp lệ của một điều kiện không đạt; `UNKNOWN` không phải “chưa ghi”. Không nên suy đoán một mục thuộc `APPLIED` chỉ vì mục khác trong batch đã thành công, hoặc thuộc `FAILED` chỉ vì batch ném exception.

### Bốn kiểu “một phần” khác nhau

1. **Partial execution:** chỉ một số lệnh được thực thi; các lệnh còn lại chưa đến server hoặc bị bỏ qua.
2. **Partial acknowledgment:** server có thể đã thực thi nhiều lệnh nhưng client chỉ biết kết quả của một số lệnh.
3. **Partial visibility:** thay đổi ở các record/replica được quan sát ở thời điểm khác nhau; không nhất thiết là partial commit của một transaction.
4. **Partial propagation:** nguồn chuẩn đã ghi xong nhưng cache, index tìm kiếm hoặc read model ở kho khác chưa đồng bộ.

Một hệ có thể cung cấp atomic commit **trong một transaction** nhưng vẫn xuất hiện partial acknowledgment ở client khi lỗi xảy ra tại ranh giới commit. Nếu batch gồm nhiều transaction/chunk hoặc nhiều sản phẩm lưu trữ, thành công một phần là điều phải thiết kế sẵn.

## 2. Xác định ranh giới nguyên tử trước khi chọn API

| Hệ/kiểu thao tác | Điều có thể gom | Ranh giới cần nhớ | Dạng lỗi từng phần đáng kiểm tra |
| --- | --- | --- | --- |
| MongoDB `bulkWrite(ordered=true)` | Nhiều insert/update/delete | Dừng khi gặp lỗi ghi theo thứ tự, nhưng các mục trước có thể đã commit; **không phải transaction mặc định** | Các mục trước đã ghi, mục lỗi và mục sau chưa chạy |
| MongoDB `bulkWrite(ordered=false)` | Nhiều write, có thể thực hiện không theo thứ tự | Có thể tiếp tục xử lý các mục khác khi một mục lỗi; topology/sharding ảnh hưởng lịch thực thi | Vừa có mục thành công vừa có duplicate key/validation error |
| MongoDB multi-document transaction | Nhiều write trong transaction được hỗ trợ | Atomic commit trong phạm vi transaction, song commit có thể trả outcome không rõ khi timeout | Không biết transaction đã commit sau mất phản hồi |
| Redis pipeline | Nhiều command gửi liên tục, giảm round-trip | **Không nguyên tử theo batch**; command từ client khác có thể xen vào | Một số lệnh đã chạy, một số lỗi/mất reply |
| Redis `MULTI/EXEC` | Một chuỗi command trong Redis transaction | Khi thực thi không bị lệnh client khác xen vào; **không rollback** các command thành công nếu một command lỗi lúc thực thi | Kết quả `EXEC` có cả success và error; mất phản hồi sau `EXEC` |
| Redis Lua script | Nhiều lệnh trong một script/slot hợp lệ | Chạy nguyên tử đối với tương tác bên ngoài, **không rollback** các ghi đã xảy ra nếu script lỗi giữa chừng | Script báo lỗi nhưng các lệnh trước lỗi đã có hiệu lực |
| Cassandra logged batch | Nhiều mutation trong batch | Batch log hỗ trợ tính nguyên tử cuối cùng của các mutation; **không mang isolation ACID tổng quát**, đặc biệt đa partition | Client thấy một phần dữ liệu trong lúc áp dụng; timeout/outcome mơ hồ |
| Cassandra unlogged batch | Nhiều mutation | Không có bảo đảm all-or-nothing giữa nhiều partition | Có mutation thành công và mutation khác không |
| Neo4j một transaction | Nhiều thay đổi node/relationship trong một database | Commit/rollback nguyên tử trong phạm vi transaction; callback có thể retry | Commit outcome mơ hồ khi mất phản hồi |
| Neo4j nhiều transaction/chunk | Một job được chia thành nhiều commit | Chunk trước đã commit dù chunk sau thất bại | Job có kết quả một phần theo chunk |

Bảng mô tả khả năng thường gặp; **phiên bản server/driver, topology và cấu hình** quyết định bảo đảm cuối cùng. Không suy ra transaction xuyên MongoDB, Redis, Cassandra và Neo4j chỉ vì mỗi kho có cơ chế transaction riêng.

### Ba câu hỏi trước khi triển khai

- **Có thật sự cần tất cả mục thành công hoặc không mục nào thành công?** Nếu có, ưu tiên ranh giới transaction phù hợp; không chọn pipeline chỉ vì nhanh.
- **Có thể chấp nhận một số mục hoàn thành trước?** Nếu có, batch job với checkpoint và kết quả từng mục thường dễ mở rộng hơn transaction cực lớn.
- **Nếu response bị mất, có xác định được thao tác nào đã commit?** Nếu không, thêm business key, operation ID, trạng thái xử lý hoặc readback có kiểm soát trước khi tăng batch size.

## 3. Thiết kế định danh, version và kết quả từng mục

Mỗi mục nên có **định danh bất biến** độc lập với thứ tự trong request. Một import có thể nhận:

```json
{
  "batchId": "import-2026-11-29-01",
  "tenantId": "T-7",
  "items": [
    {"itemId": "E-101", "payloadHash": "sha256:a1...", "amountMinor": 25000},
    {"itemId": "E-102", "payloadHash": "sha256:b2...", "amountMinor": 31000}
  ]
}
```

Trong ví dụ, chuỗi hash chỉ để minh họa, không phải giá trị SHA-256 hợp lệ. `tenantId` phải được ràng buộc với thông tin xác thực ở server, không tin giá trị khách gửi nếu chưa kiểm tra quyền.

**Ba khóa có mục đích khác nhau:**

| Khóa | Mục đích | Ví dụ |
| --- | --- | --- |
| `batchId` | Theo dõi toàn bộ request, tổng hợp tiến độ và cho phép truy vấn lại | `import-2026-11-29-01` |
| `itemId` / business key | Xác định record duy nhất trong nguồn | `(tenantId, externalEventId)` |
| `operationId` / idempotency key | Nhận diện **một ý định thao tác** được gửi lại | `(tenantId, batchId, itemId, operationType)` |

Đừng mặc định cùng `itemId` luôn có cùng payload. Nếu retry với cùng key nhưng dữ liệu khác, cần báo **idempotency-key conflict** thay vì lặng lẽ bỏ qua hoặc ghi đè. Có thể lưu `payloadHash` chuẩn hóa theo schema/canonical representation, sau đó kiểm tra hash và version trước khi trả `ALREADY_APPLIED`.

### Kết quả Java tường minh

```java
import java.util.List;
import java.util.Objects;

public enum ItemState {
    APPLIED,
    ALREADY_APPLIED,
    REJECTED,
    PENDING,
    RETRYABLE_FAILURE,
    UNKNOWN
}

public record ItemResult(
        String itemId,
        ItemState state,
        String reasonCode,
        Long version
) {
    public ItemResult {
        Objects.requireNonNull(itemId);
        Objects.requireNonNull(state);
        // reasonCode phải là mã an toàn, không phải exception message có secret.
    }
}

public record BatchReport(
        String batchId,
        List<ItemResult> items,
        boolean finalResult
) {
    public BatchReport {
        Objects.requireNonNull(batchId);
        items = List.copyOf(items);
    }
}
```

`finalResult=false` có thể dùng khi còn `PENDING` hoặc `UNKNOWN`; không gọi toàn bộ batch là “đã hoàn tất” chỉ vì request HTTP kết thúc. Danh sách kết quả cần được ràng buộc với mỗi `itemId` (và tenant), không chỉ các chỉ số `successCount=600`, `failureCount=400`.

Một báo cáo tối thiểu nên có **số mục yêu cầu, đã xác nhận áp dụng, bị từ chối, chưa gửi, không rõ kết quả và thời điểm quan sát**. Tổng các nhóm phải phù hợp với tập mục, và các trường hợp chưa rõ không được trộn với từ chối nghiệp vụ.

## 4. MongoDB: bulkWrite, lỗi theo chỉ số và write concern

MongoDB Java Driver hỗ trợ `bulkWrite` với các `WriteModel` như `InsertOneModel`, `UpdateOneModel` và `DeleteOneModel`. Mặc định ordered, nhưng có thể chỉ định `ordered(false)` khi các mục không cần phụ thuộc thứ tự.

Giả sử dữ liệu sự kiện có `_id` ổn định theo tenant và event, giúp phát hiện insert trùng:

```java
import java.util.List;
import java.util.ArrayList;

import com.mongodb.MongoBulkWriteException;
import com.mongodb.MongoException;
import com.mongodb.MongoSocketException;
import com.mongodb.MongoTimeoutException;
import com.mongodb.bulk.BulkWriteError;
import com.mongodb.bulk.BulkWriteResult;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.BulkWriteOptions;
import com.mongodb.client.model.InsertOneModel;
import com.mongodb.client.model.WriteModel;
import org.bson.Document;

public final class MongoImportBatch {
    public record Input(String eventId, String tenantId, String payloadHash) {}

    public record Attempt(
        boolean fullyAcknowledged,
        long reportedInsertCount,
        List<Integer> reportedErrorIndexes,
        boolean reconciliationRequired
    ) {}

    public Attempt tryInsert(
            MongoCollection<Document> events, List<Input> inputs) {
        List<WriteModel<Document>> writes = new ArrayList<>();
        for (Input item : inputs) {
            writes.add(new InsertOneModel<>(new Document()
                .append("_id", item.tenantId() + ":" + item.eventId())
                .append("tenantId", item.tenantId())
                .append("eventId", item.eventId())
                .append("payloadHash", item.payloadHash())));
        }

        try {
            BulkWriteResult result = events.bulkWrite(
                writes, new BulkWriteOptions().ordered(false));
            return new Attempt(
                true, result.getInsertedCount(), List.of(), false);
        } catch (MongoBulkWriteException ex) {
            List<Integer> indexes = ex.getWriteErrors()
                .stream().map(BulkWriteError::getIndex).toList();
            BulkWriteResult partial = ex.getWriteResult();
            long reported = partial == null
                ? -1 : partial.getInsertedCount();

            // Các index lỗi là bằng chứng lỗi cụ thể, không phải danh sách
            // đầy đủ mọi mục đã hoặc chưa commit khi có write concern error.
            return new Attempt(false, reported, indexes, true);
        } catch (MongoSocketException | MongoTimeoutException ex) {
            // Mất kết nối/timeout trong write có thể không biết mục nào đã ghi.
            return new Attempt(false, -1, List.of(), true);
        } catch (MongoException ex) {
            // Auth, quyền, cấu hình, schema hoặc lỗi khác cần phân loại riêng;
            // không mặc nhiên đánh dấu mọi MongoException là unknown commit.
            throw ex;
        }
    }
}
```

Đây là **ví dụ phân loại một lần thử**, chưa phải quy trình nhập liệu đầy đủ. Các trường `reportedInsertCount` và `reportedErrorIndexes` phản ánh thông tin response mà driver cung cấp; chúng **không đủ** để xác nhận mọi mục còn lại đã commit an toàn trong mọi trường hợp, nhất là khi có write concern error hoặc mất kết nối.

#### Ordered và unordered khác nhau

- Với `ordered(true)`, lỗi của một write có thể dừng thực thi các write phía sau. **Những write phía trước đã thành công không tự rollback.**
- Với `ordered(false)`, database có thể tiếp tục xử lý các write khác sau một lỗi, và thứ tự thực thi không phải hợp đồng. Có thể nhận nhiều write errors tương ứng các index request.
- `BulkWriteException.getWriteErrors()` cho biết những lỗi ghi mà server/driver báo được; **không tự cung cấp bản đồ đầy đủ của mọi trạng thái đã commit**.
- Nếu tất cả cần atomic, đánh giá multi-document transaction của MongoDB theo cluster/phiên bản và kích thước workload. Không nhầm một bulk write với transaction.

Ví dụ một insert bị duplicate key: nếu `_id` trùng với event cùng payload hash đã ghi trước đó, đây **có thể** là lần gửi lặp thành công. Nhưng nếu hash khác, đó là **xung đột dữ liệu**. Không bắt mọi mã duplicate key rồi đếm là thành công nếu chưa kiểm chứng nội dung, tenant và định danh.

#### Khôi phục sau bulkWrite lỗi

1. Ghi nhận `batchId` và danh sách `itemId` đã được server chấp nhận ở đầu quy trình.
2. Với lỗi trả về rõ ràng, phân loại theo index/constraint và xác định đầu vào tương ứng.
3. Với mục **không có thông tin dứt khoát**, đọc lại theo `_id` hoặc tra cứu operation marker ở nguồn **với read concern/write concern phù hợp**.
4. So sánh nội dung/hash/version trước khi quyết định `ALREADY_APPLIED` hay `RETRYABLE_FAILURE`.
5. Retry riêng những mục còn đủ điều kiện, có giới hạn; không tự gửi lại toàn bộ như insert mới.

Đường đọc ngay sau ghi có thể quan sát dữ liệu cũ nếu routing/replica chưa bắt kịp. Chọn đường đọc, mức nhất quán, deadline và trạng thái `UNKNOWN` rõ ràng. Ngay cả khi đọc lại không thấy record, điều đó không tuyệt đối chứng minh một write vẫn đang bay sẽ không commit sau đó; cần thiết kế khóa idempotency và thời điểm reconcile phù hợp.

## 5. Redis: pipeline không phải transaction; MULTI/EXEC cũng không rollback runtime error

Redis thường dùng pipeline để giảm round-trip khi thao tác nhiều key, ví dụ ghi 1.000 cache entry. **Pipeline là cơ chế gửi nhiều command**, không phải bảo đảm all-or-nothing.

```text
Client pipeline:
  SET cache:T-7:E-101 value1
  SET cache:T-7:E-102 value2
  SET cache:T-7:E-103 value3
  SET cache:T-7:E-104 value4

Network reset sau khi server xử lý một số command:
  Client không được suy ra rằng cả 4 đã thất bại.
```

Khi ứng dụng dùng Lettuce async/pipeline, phải thu thập kết quả **từng future/command**; một command báo lỗi không tự phủ định các command khác. Nếu kết nối mất trước khi nhận phản hồi, các future chưa hoàn thành không tự chứng minh command chưa được áp dụng. Đọc lại key theo namespace/version/idempotency trước khi gửi lại.

### MULTI/EXEC: nguyên tử về xen kẽ, không rollback kết quả lỗi

Ví dụ:

```text
MULTI
SET import:{T-7}:state PROCESSING
INCR import:{T-7}:processed
EXEC
```

Các command được xếp hàng và chạy khi `EXEC`, không bị command của client khác xen vào trong quá trình thực thi. Tuy nhiên, nếu **một command bị lỗi lúc thực thi** (ví dụ dùng `INCR` trên một string không thể diễn giải thành số), các command còn lại có thể đã chạy thành công. Redis không tự rollback những thay đổi đã thực hiện ở các command thành công.

Phải phân biệt lỗi khi **queue command** (một số lỗi khiến `EXEC` không thực hiện transaction) với lỗi **runtime của command khi EXEC đang chạy**; xử lý theo kết quả từng command và quy tắc Redis. Mất response sau `EXEC` vẫn có thể khiến client không biết transaction có được chạy hay không.

### Lua script: atomic đối với client khác, nhưng không có undo log

Một Redis Lua script có thể kiểm tra nhiều điều kiện trước khi ghi để giảm nguy cơ lỗi giữa chừng:

```lua
-- KEYS[1], KEYS[2]: hai Redis hash trong cùng hash slot nếu chạy Cluster
-- ARGV[1], ARGV[2]: payload đã được validate từ application
for i = 1, 2 do
    local t = redis.call("TYPE", KEYS[i]).ok
    if t ~= "none" and t ~= "hash" then
        return -1  -- lỗi cấu trúc; chưa ghi
    end
end

redis.call("HSET", KEYS[1], "payload", ARGV[1])
redis.call("HSET", KEYS[2], "payload", ARGV[2])
return 1
```

Phép kiểm tra trước giúp tránh lỗi kiểu dữ liệu trong hai lệnh tiếp theo khi chỉ script thao tác các key đó. Nhưng nếu script vẫn xảy ra lỗi lúc thực thi **sau một lệnh ghi**, Redis **không rollback** những thay đổi trước lỗi. Redis Cluster còn giới hạn multi-key command/script vào hash slot hợp lệ; không dùng Lua như một transaction phân tán xuyên shard.

**Cẩn trọng với `INCR`, `LPUSH` hoặc publish event**: retry sau timeout có thể gây tác dụng phụ lặp. Với ghi idempotent `SET key value`, retry có thể an toàn hơn nếu giá trị cố định và không có trigger ngoài, nhưng vẫn phải xét TTL, version, race và đường phục hồi replication.

### Nếu Redis chỉ là cache

Nếu nguồn chuẩn ở MongoDB, việc ghi 1.000 key cache và 27 key thất bại có thể được xử lý bằng **invalidate các key liên quan và để cache miss đọc nguồn**, thay vì khiến toàn bộ giao dịch nguồn thất bại. Cần tránh trường hợp một writer trễ tạo lại entry cũ sau khi invalidation; version hoặc tombstone có thể cần thiết cho đường cập nhật bất đồng bộ.

## 6. Cassandra: logged batch, unlogged batch và kết quả không rõ sau timeout

Cassandra dùng batch để gom nhiều mutation, nhưng không phải công cụ thay thế transaction quan hệ nhiều hàng với isolation tổng quát.

| Kiểu | Mục đích | Bảo đảm cần hiểu |
| --- | --- | --- |
| **Logged batch** | Hỗ trợ bảo đảm các mutation trong batch cuối cùng được áp dụng theo semantics Cassandra dù coordinator lỗi | Batch log giúp recovery; không tạo isolation đọc giữa nhiều partition, có thể thấy trạng thái trung gian |
| **Unlogged batch** | Gom mutation, đặc biệt khi có lý do thao tác trên cùng partition | Không có bảo đảm atomic all-or-nothing xuyên các partition |
| **Counter batch** | Gom các mutation counter được hỗ trợ | Counter/retry có semantics riêng, không idempotent mặc định |
| **LWT/conditional mutation** | So sánh điều kiện và cập nhật theo cơ chế đồng thuận | Không đồng nghĩa mọi logged/unlogged batch đều có CAS cho từng row |

Một logged batch có thể phù hợp khi cần liên kết một số mutation nhỏ; **không dùng hàng nghìn partition khác nhau trong một batch lớn chỉ để tăng throughput**. Nhiều ghi bất đồng bộ theo từng partition với giới hạn đồng thời có thể phù hợp hơn cho ingest độc lập.

Ví dụ Java Driver 4.x ghi hai event cùng partition:

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BatchStatement;
import com.datastax.oss.driver.api.core.cql.DefaultBatchType;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class CassandraEventBatch {
    private final CqlSession session;
    private final PreparedStatement insert;

    public CassandraEventBatch(CqlSession session) {
        this.session = session;
        this.insert = session.prepare(
            "INSERT INTO events_by_order " +
            "(tenant_id, order_id, event_id, event_type) VALUES (?, ?, ?, ?)"
        );
    }

    public void writeTwoEvents(
            String tenant, String orderId, UUID firstId, UUID secondId) {
        BatchStatement batch = BatchStatement.builder(DefaultBatchType.LOGGED)
            .addStatement(insert.bind(tenant, orderId, firstId, "CREATED"))
            .addStatement(insert.bind(tenant, orderId, secondId, "VALIDATED"))
            .build();
        session.execute(batch);
    }
}
```

Giả định schema `events_by_order` có primary key giúp hai event ID là hai row riêng và cùng partition `(tenant_id, order_id)`; các giá trị được bind phải tương thích kiểu cột. Mã dùng logged batch **để minh họa**, không chứng minh đây là tối ưu cho mọi workload. Khi mọi mutation cùng partition, các lợi ích/chi phí của logged so với unlogged hoặc các lệnh riêng phải được đánh giá theo phiên bản Cassandra và yêu cầu dữ liệu.

#### Tính nguyên tử của logged batch không đồng nghĩa đọc snapshot

Logged batch cung cấp cơ chế để **không bỏ sót một phần mutation về lâu dài** trong những điều kiện được hệ thống hỗ trợ; nhưng ở thời điểm một coordinator đang áp dụng batch, các replica/reader có thể quan sát trạng thái chưa đồng đều. Không suy luận rằng `SELECT` ở một partition khác luôn đồng thời thấy cả hai mutation.

Nếu `session.execute(batch)` ném timeout, client **không thể chỉ từ exception xác định** coordinator đã ghi batch log hoặc các replica đã áp dụng những mutation nào. Cần truy vấn lại theo event ID và chính sách nhất quán, đồng thời hiểu khả năng batch log đang được replay.

#### Thiết kế replay an toàn

- Mỗi event có `eventId` ổn định và bảng theo khóa truy vấn cho phép tra cứu từng event.
- Với upsert cùng key/giá trị bất biến, replay có thể an toàn hơn lệnh tăng counter; nhưng lưu ý timestamp/TTL và trường hợp payload khác nhau.
- Không dùng `UPDATE counter = counter + 1` trong một retry batch mà chưa bảo vệ trùng.
- LWT `IF NOT EXISTS` có chi phí và semantics riêng; không biến mọi insert thành LWT nếu không có invariant cần bảo vệ.
- Nếu bảng tổng hợp cần chính xác, tính lại từ nguồn đã deduplicate hoặc dùng cơ chế chống trùng đã kiểm chứng; không suy ra số đếm từ “batch ghi thành công”.

## 7. Neo4j: một transaction nguyên tử, nhiều chunk thì thành công từng phần

Neo4j hỗ trợ giao dịch đối với nhiều node và relationship trong một database. Nếu **toàn bộ danh sách được xử lý trong một transaction** và transaction rollback vì lỗi, các thay đổi của transaction đó không được commit. Tuy nhiên:

- Commit có thể thành công mà client mất response; outcome cần được xác minh.
- Một transaction lớn có thể giữ nhiều lock, tốn bộ nhớ và gặp timeout.
- Khi job được chia thành nhiều transaction nhỏ, **chunk trước đã commit** dù chunk sau thất bại.
- Transaction Neo4j không bao trùm Redis, MongoDB, Cassandra hay tác dụng phụ email/payment bên ngoài.

Ví dụ Java Driver ghi mỗi chunk bằng một transaction, với `eventId` dùng làm business key:

```java
import java.util.List;
import java.util.Map;

import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import static org.neo4j.driver.Values.parameters;

public final class Neo4jImportChunks {
    private final Driver driver;
    private final String database;

    public Neo4jImportChunks(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    public void importChunk(List<Map<String, Object>> rows) {
        try (Session session =
                 driver.session(SessionConfig.forDatabase(database))) {
            session.executeWrite(tx -> {
                tx.run(
                    "UNWIND $rows AS row " +
                    "MERGE (e:ImportEvent {tenantId:row.tenantId, eventId:row.eventId}) " +
                    "ON CREATE SET e.payloadHash=row.payloadHash " +
                    "RETURN count(e) AS touched",
                    parameters("rows", rows)
                ).consume();
                return null;
            });
        }
    }
}
```

Với mỗi chunk, đây là một transaction duy nhất; muốn chạy toàn bộ job thì caller lặp các chunk và lưu checkpoint. **Cần có uniqueness constraint** theo `(tenantId, eventId)` để đảm bảo khóa không trùng khi có writer cạnh tranh. `MERGE` tìm thấy node cũ không tự chứng minh payload giống; phải kiểm tra `payloadHash` và báo conflict nếu cùng key nhưng nội dung khác. `count(e) AS touched` ở đây không phải số node vừa được tạo mới.

Trong Neo4j, một số thao tác import dùng `CALL { ... } IN TRANSACTIONS OF ... ROWS` để commit theo nhiều transaction. Khi một inner transaction thất bại, những transaction đã commit trước đó có thể vẫn còn; semantics của chế độ xử lý lỗi phải dựa vào phiên bản Cypher/Neo4j và lựa chọn cụ thể. Không coi truy vấn chia transaction là all-or-nothing.

### Retry callback và side effect

`session.executeWrite(...)` có thể thực thi lại transaction function đối với một số lỗi tạm thời. Không gửi email, publish Kafka hoặc gọi cổng thanh toán **bên trong callback** rồi kỳ vọng chỉ được gọi một lần. Việc phát sự kiện ra ngoài nên thông qua một cơ chế có thể replay/idempotency riêng.

Với lỗi constraint/Cypher trong chunk, phân biệt:

- **Nghiệp vụ**: event đã tồn tại nhưng payload khác, quan hệ không hợp lệ, không có quyền trên đối tượng.
- **Kỹ thuật**: query syntax sai, database unavailable, deadlock/transient contention, timeout.
- **Unknown commit**: mất kết quả tại pha commit; cần tra cứu khóa mục và trạng thái job.

## 8. Thiết kế một batch job có thể tiếp tục sau khi lỗi

Một batch job đáng tin nên quản lý **trạng thái bền theo từng mục**, thay vì dựa vào trạng thái bộ nhớ của một process.

```mermaid
flowchart TD
    A[Nhận batchId và item IDs] --> B[Validate, authorize, chuẩn hóa payload]
    B --> C[Lưu job và mục PENDING vào kho bền]
    C --> D[Chọn chunk giới hạn kích thước]
    D --> E[Thực thi theo engine và hợp đồng consistency]
    E --> F{Có kết quả chắc chắn?}
    F -->|Applied| G[Ghi nhận APPLIED hoặc ALREADY_APPLIED]
    F -->|Rejected| H[Ghi REJECTED với reason code]
    F -->|Không rõ| I[Ghi UNKNOWN và đối soát]
    I --> J{Đã xác minh trạng thái nguồn?}
    J -->|Có| G
    J -->|Chưa| K[Retry có giới hạn hoặc đưa vào điều tra]
    G --> L{Còn item?}
    H --> L
    K --> L
    L -->|Có| D
    L -->|Không| M[Công bố báo cáo cuối và checkpoint]
```

### Trạng thái job và bất biến

Có thể dùng `RECEIVED → VALIDATED → RUNNING → PARTIAL → COMPLETED` hoặc `NEEDS_ATTENTION`. Nếu có `UNKNOWN` chưa được giải quyết, không báo `COMPLETED` chỉ vì vòng lặp đã chạy hết. `COMPLETED_WITH_REJECTIONS` có thể là trạng thái kết thúc hợp lệ khi một số item bị từ chối nghiệp vụ có lý do rõ ràng.

Các bất biến nên giữ:

1. Mỗi `(tenantId, batchId, itemId)` chỉ có một bản ghi trạng thái job trong nguồn theo dõi.
2. Retry cùng operation ID không được tạo side effect độc lập mới.
3. Trạng thái `APPLIED` chỉ được ghi khi có bằng chứng đúng theo mức nhất quán đã cam kết.
4. `UNKNOWN` chỉ chuyển thành `APPLIED`/`REJECTED` khi có bằng chứng; không tự chuyển sang failed sau một timeout.
5. Một mục đã kết thúc không bị worker khác xử lý lại như mục mới do lease/checkpoint hết hạn.
6. Một mục bị từ chối nghiệp vụ không bị retry liên tục như lỗi mạng.

### Tổ chức checkpoint

Một worker có thể claim N item `PENDING` bằng lease có thời hạn, xử lý rồi cập nhật trạng thái. Nếu worker chết giữa đường, lease hết hạn để worker khác xử lý lại; **vì có at-least-once execution, idempotency bắt buộc**. Lease riêng lẻ không đảm bảo exactly-once.

Nếu trạng thái job và dữ liệu đích cùng trong **một transaction/aggregate** phù hợp, cập nhật cùng nhau có thể làm đơn giản việc đối soát. Nếu ở hai kho khác nhau, phải thiết kế event/outbox, checkpoint và reconciliation; không gọi một bản ghi `APPLIED` là bằng chứng đầy đủ khi database đích chưa xác nhận.

## 9. Retry, backoff, idempotency và giới hạn phục hồi

### “Thử lại phần bị lỗi” chỉ đúng nếu đã biết phần nào lỗi

Một công thức đơn giản nhưng dễ sai:

```text
for every item in request:
    try write(item)
    catch:
        retry(item)
```

Nếu `write(item)` đã được áp dụng rồi mất response, lệnh `retry(item)` có thể tạo trùng. Thay vào đó:

```text
for item in remainingOrUnknown:
    if item.status == UNKNOWN:
        outcome = reconcile(item.id, operationId, payloadHash)
        if outcome is confirmed:
            persistResult(outcome)
            continue
    if retryAllowed(item) and withinDeadlineAndBudget:
        writeUsingStableIdempotencyKey(item)
    else:
        keepPendingOrNeedsAttention(item)
```

Đây là pseudocode diễn giải trách nhiệm; `reconcile` cần đọc theo đúng dữ liệu nguồn, tenant, phiên bản và chính sách nhất quán. Việc đọc không thấy record trong khi một write cũ vẫn đang xử lý **không luôn đủ** để kết luận có thể tạo bản ghi khác mà không trùng; khóa duy nhất/operation marker phải bảo vệ ở server.

### Chính sách retry theo nhóm lỗi

| Tình huống | Retry toàn batch? | Xử lý tốt hơn |
| --- | --- | --- |
| Dữ liệu đầu vào sai schema | Không | Từ chối từng mục, báo field cần sửa |
| Duplicate key cùng payload, đã có bằng chứng | Không cần | Trả `ALREADY_APPLIED` |
| Duplicate key khác payload | Không | `REJECTED/CONFLICT`, yêu cầu xử lý dữ liệu |
| Conditional write không match | Không retry mù | Đọc lại condition/version và tính lại quyết định |
| Driver timeout sau write | Không | `UNKNOWN`, tra cứu operation ID, retry idempotent |
| Throttle/overload có bằng chứng chưa gửi | Có giới hạn | Backoff + jitter, giảm concurrency |
| Auth/TLS/config sai | Không retry liên tục | Sửa cấu hình, secret hoặc quyền |
| Replica/leader failover | Có thể sau khôi phục | Kiểm tra outcome cũ, timeout và consistency |
| Read model/cache chưa cập nhật | Retry/rebuild riêng | Giữ kết quả nguồn, không ghi lại tác dụng phụ |

**Deadline và tải:** batch size, số chunk đồng thời, timeout, số lần thử và backoff phải nằm trong một ngân sách tài nguyên. Khi database đang quá tải, retry tức thì hàng nghìn item có thể tạo **retry storm**. Dùng giới hạn in-flight operations, circuit breaker, jitter và cơ chế đẩy mục chưa xử lý vào hàng đợi bền.

### Ghi mang tính idempotent và ghi không idempotent

- `INSERT` với ID ổn định + uniqueness constraint + kiểm tra payload có thể gần với semantics “apply once” ở cấp mục.
- `SET key constantValue` có thể idempotent theo trạng thái, nếu không làm mất các cập nhật mới hơn; cần version/compare-and-set nếu có concurrency.
- `INCR`, `LPUSH`, counter update, tạo UUID mới mỗi retry hoặc gọi payment gateway **không idempotent mặc định**.
- `UPDATE ... WHERE version = expectedVersion` bảo vệ cạnh tranh, nhưng sau timeout lần retry có thể trả “version mismatch” dù lần đầu đã áp dụng. Phải nhận diện **cùng operation ID**.
- Retry một transaction function chỉ an toàn nếu callback không tạo side effect ngoài transaction hoặc side effect đó được bảo vệ riêng.

## 10. API: đừng trả một boolean cho 1.000 kết quả

Một HTTP endpoint import có thể thiết kế **xử lý bất đồng bộ**:

```text
POST /imports
  -> 202 Accepted
     Location: /imports/import-2026-11-29-01
     { "batchId": "...", "state": "RUNNING" }

GET /imports/{batchId}
  -> 200 OK
     {
       "state": "PARTIAL",
       "requested": 1000,
       "applied": 600,
       "alreadyApplied": 20,
       "rejected": 10,
       "pending": 350,
       "unknown": 20
     }

GET /imports/{batchId}/items?state=REJECTED
  -> chi tiết item ID và reason code, có phân trang
```

`202 Accepted` chỉ phù hợp **sau khi job đã được nhận và có khả năng theo dõi/khôi phục** (ví dụ trạng thái được lưu bền). Không trả `202` nếu chỉ có một thread trong bộ nhớ rồi process có thể mất toàn bộ batch.

Với một batch xử lý đồng bộ, có thể trả `200` kèm kết quả từng mục và trạng thái tổng thể theo hợp đồng API. `207 Multi-Status` có thể được cân nhắc nếu hệ thống thật sự chọn semantics phù hợp, nhưng không bắt buộc cho REST chung. **Không** gửi `204 No Content` cho batch có lỗi từng phần mà client cần biết.

### Mẫu response cho từng mục

```json
{
  "batchId": "import-2026-11-29-01",
  "final": false,
  "items": [
    {"itemId": "E-101", "state": "APPLIED", "version": 1},
    {"itemId": "E-102", "state": "REJECTED", "reasonCode": "INVALID_CURRENCY"},
    {"itemId": "E-103", "state": "UNKNOWN", "reasonCode": "WRITE_TIMEOUT"}
  ]
}
```

Không đưa raw exception, query, URI, password hoặc payload chứa thông tin nhạy cảm vào response. Với dữ liệu đa tenant, endpoint truy vấn trạng thái batch phải kiểm tra quyền trên chính `batchId` và từng phần tử nếu cần.

### Chọn mức nguyên tử phù hợp API

| Hợp đồng API | Hướng thực hiện |
| --- | --- |
| “Tất cả hoặc không mục nào được áp dụng” | Một transaction thực sự bao được mọi write và rollback theo engine; giới hạn kích thước |
| “Mỗi mục độc lập, có thể thành công một phần” | Xử lý per-item/chunk, report tường minh, idempotent retry |
| “Nhận job và xử lý dần” | Durable job state, 202 + status endpoint + checkpoint |
| “Nguồn đã commit, các kho phụ cập nhật sau” | Outbox/CDC, consumer idempotent, công bố replication lag |
| “Bắt buộc chính xác cho tài chính/tồn kho” | Ranh giới transaction/invariant mạnh hơn; kết quả mơ hồ phải reconcile |

## 11. Xóa, giao dịch nhiều kho và tác dụng phụ không thể rollback

Một luồng thực tế có thể là:

```text
Import order batch
     |
     v
MongoDB source: ghi order và outbox
     |
     +----------> Redis: cache
     +----------> Cassandra: history/feed
     +----------> Neo4j: relationship projection
     |
     v
Payment / notification (nếu có)
```

Sau khi MongoDB xác nhận một số order đã ghi, Redis có thể lỗi ở 12 key, Cassandra ghi lịch sử được 8/12 event, Neo4j bỏ dở một chunk. **Không được rollback bằng cách xóa các order đã commit mà không đánh giá nghiệp vụ.** Các thao tác liên kho cần được thiết kế với event ID, phiên bản nguồn, retry độc lập và reconciliation.

### Outbox và trạng thái nguồn

Một cách thường dùng:

1. Trong giao dịch nguồn có bảo đảm phù hợp, ghi bản ghi nghiệp vụ và outbox event cùng một ranh giới commit.
2. Publisher phát outbox **at least once**; mất acknowledgment có thể khiến cùng event được phát lại.
3. Redis/Cassandra/Neo4j consumer áp dụng event theo khóa/phiên bản; lưu dấu đã xử lý hoặc xử lý idempotent.
4. Nếu một consumer thất bại, không phát lại thanh toán/command nguồn; chỉ retry phần projection tương ứng.
5. Theo dõi hàng đợi lỗi, dead-letter, replay và kiểm tra đối soát theo mốc đã xử lý.

### Compensation khác rollback

Nếu một batch đã tạo booking và gửi email trước khi phát hiện mục cuối không hợp lệ, “rollback” bằng cách xóa booking không xóa được email đã gửi. Phải thiết kế **compensating action** có quy tắc riêng (hủy booking, hoàn tiền, gửi thông báo điều chỉnh) và trạng thái `COMPENSATING/COMPENSATED/NEEDS_MANUAL_REVIEW` nếu bài toán yêu cầu.

Đặc biệt, soft delete/TTL/purge có retention và bản sao lưu riêng; một tác vụ xóa hàng loạt thất bại một phần không chỉ cần đếm số document còn tồn tại, mà còn phải kiểm tra read model, cache, tombstone và hiệu lực của các bản sao theo chính sách.

## 12. Kiểm thử lỗi từng phần và kiểm chứng trạng thái sau phục hồi

Một bộ test đáng tin cần cố tình tạo **lỗi tại đúng vị trí** chứ không chỉ assert exception:

| Kịch bản | Fault injection hoặc dữ liệu | Oracle cần kiểm tra |
| --- | --- | --- |
| MongoDB ordered bulk có duplicate key ở mục 3 | Năm insert với ID mục 3 trùng | Những mục trước có thể đã ghi; mục sau không được mặc định đã xử lý |
| MongoDB unordered bulk có nhiều lỗi | Duplicate key và document sai validation | Ghi nhận index lỗi, đối soát từng ID, không kết luận theo count tổng |
| Mất response của bulk write | Proxy chặn phản hồi sau request | `UNKNOWN`, retry không tạo record/event trùng |
| Redis pipeline mất connection giữa chừng | Chặn network sau một số command | Không coi toàn bộ pipeline là transaction |
| Redis `MULTI/EXEC` có runtime error | Một lệnh đúng và một lệnh sai type | Lệnh đúng vẫn có thể có hiệu lực; phân tích từng reply |
| Redis Lua lỗi sau khi đã ghi | Script cố ý `HSET` rồi gây lỗi trên key khác | Script không rollback lệnh đã chạy trước lỗi |
| Cassandra logged batch bị timeout | Chặn coordinator/response trong môi trường test | Không mặc định all applied hoặc none; đối soát theo từng key |
| Cassandra unlogged đa partition | Gây lỗi giữa các mutation | Chứng minh không có atomicity mặc định xuyên partition |
| Cassandra counter được retry | Drop response rồi gọi lại | Phát hiện counter drift; bảo vệ bằng source/dedup |
| Neo4j một transaction lỗi constraint | Một mục vi phạm uniqueness | Không commit phần khác của cùng transaction khi rollback |
| Neo4j nhiều chunk | Chunk 1 commit, chunk 2 lỗi | Chunk 1 vẫn tồn tại; resume không tạo trùng |
| Hai worker claim cùng item | Cố tình làm lease timeout/chạy song song | Uniqueness/operation ID giữ invariant |
| Consumer đọc event đảo thứ tự | Đưa version 7 đến sau version 8 | Không ghi lùi read model/cache |
| Sai tenant trong batch | Cùng item ID ở hai tenant | Không đọc/ghi nhầm và không lộ kết quả tenant khác |

### Phân biệt ba kết quả kiểm thử

- **PASS:** bằng chứng đủ để xác nhận trạng thái từng mục đáp ứng invariant và hợp đồng consistency.
- **FAIL:** chứng minh được vi phạm, chẳng hạn cùng `operationId` tạo hai khoản thu hoặc một mục `REJECTED` bị ghi vào nguồn.
- **INCONCLUSIVE:** không thể xác nhận kết quả vì mất response và thiếu operation ID/log/đường đọc đáng tin. Không biến `INCONCLUSIVE` thành `PASS` chỉ vì không thấy exception mới.

Dùng test database hoặc cluster được cấp quyền, có seed data ổn định và cách dọn dữ liệu đúng namespace. Failover, partition và chặn response cần topology phù hợp; Testcontainers đơn node giúp thử driver/mapping nhưng không chứng minh hành vi bầu leader hoặc replication nhiều node.

### Metrics và runbook

Theo dõi `batch_items_requested_total`, `batch_items_applied_total`, `batch_items_rejected_total{reason}`, `batch_items_unknown_total`, số retry, tuổi mục `PENDING/UNKNOWN`, reconciliation lag, dead-letter queue size, throughput, P95/P99, pool wait và số giao dịch thất bại. Không đưa `itemId`, `batchId` hay dữ liệu cá nhân làm metric label có cardinality lớn; dùng log/trace có quyền truy cập phù hợp.

Runbook tối thiểu:

1. Dừng tăng concurrency/retry khi lỗi hạ tầng lan rộng.
2. Xác định engine, loại batch, ordered/unordered, transaction boundary và config consistency đã dùng.
3. Thu thập request/item IDs, lỗi theo mục, thời điểm gửi/ACK, phiên bản nguồn, log/trace.
4. Đối soát các mục `UNKNOWN` trên đường đọc nguồn đáng tin; không giả định toàn bộ thất bại.
5. Tách mục business rejection khỏi technical failure và lập kế hoạch retry theo ngân sách.
6. Kiểm tra read model/cache/side effect, sửa sai bằng replay/compensation có kiểm soát.
7. Chốt báo cáo cuối, ghi bằng chứng, theo dõi drift để phát hiện lỗi tái diễn.

## 13. Bài tập tình huống: nhập 20.000 giao dịch trong Java

Một hệ thống Java cần nhập `20.000` giao dịch từ đối tác. MongoDB là nguồn chuẩn, Redis giữ cache thống kê theo ngày, Cassandra lưu event history và Neo4j giữ quan hệ giữa khách hàng/sản phẩm. Mỗi giao dịch có `tenantId`, `transactionId`, `amountMinor`, `currency`, `payloadHash`; đối tác có thể gửi lại toàn bộ file nếu không nhận phản hồi.

Trong lần chạy đầu:

- MongoDB `bulkWrite(ordered=false)` gửi 20 chunk, mỗi chunk 1.000 mục. Một chunk nhận lỗi duplicate key ở một số index; chunk khác timeout.
- Consumer Redis đã tăng counter của một số giao dịch nhưng mất response; một worker cân nhắc retry `INCR`.
- Cassandra ghi history bằng logged batch cho các event nhỏ; một batch timeout sau khi gửi.
- Neo4j đã commit ba chunk, chunk tiếp theo thất bại vì một constraint.
- API import chưa có endpoint xem kết quả từng mục.

**Nhiệm vụ:**

1. Thiết kế `batchId`, `transactionId`, `operationId` và quy tắc trùng cùng payload/cùng key nhưng khác payload.
2. Trình bày vì sao không thể biến `MongoBulkWriteException` hoặc timeout thành kết luận “20.000 mục đều thất bại”; viết quy trình đối soát theo từng khóa.
3. Giải thích vì sao Redis pipeline, `MULTI/EXEC` và Lua script có những tính chất khác nhau; chỉ ra rủi ro khi retry `INCR`.
4. Nêu tác dụng của Cassandra logged batch và giới hạn isolation, đồng thời đề xuất xử lý một event có kết quả `UNKNOWN`.
5. Chọn chiến lược transaction/chunk cho Neo4j, ràng buộc uniqueness và cách xử lý chunk đã commit khi chunk sau lỗi.
6. Phác thảo API `POST /imports` và `GET /imports/{batchId}`, quy ước `202`, kết quả per-item, `UNKNOWN` và trạng thái job.
7. Viết ít nhất sáu ca test, bao gồm response drop, duplicate payload khác hash, two workers, failover, consumer replay và lỗi sau chunk đã commit.

**Gợi ý đối chiếu:** trước khi xử lý, lưu job trạng thái bền và khóa từng giao dịch theo tenant. MongoDB lỗi index nào thì ghi nhận index đó, nhưng các mục không đủ bằng chứng phải được tra cứu lại bằng business key/hash trên nguồn theo read consistency phù hợp. Redis counter không được tăng lại chỉ vì timeout; thay bằng tính toán từ nguồn hoặc xử lý event có khóa idempotency/tập đã xử lý và đối soát. Cassandra logged batch có batch log nhưng không bảo đảm snapshot/isolation toàn hệ; xử lý event theo `eventId` và trạng thái nguồn. Neo4j transaction từng chunk có thể rollback chunk lỗi, không rollback các chunk đã commit; resume theo `transactionId`/constraint và kiểm tra payload. API báo cáo `APPLIED`, `ALREADY_APPLIED`, `REJECTED`, `PENDING`, `UNKNOWN`, tách lỗi kỹ thuật khỏi nghiệp vụ và không phát sự kiện thanh toán ngoài hệ thống trong callback có thể retry.

**Điểm cần nhớ:** lỗi từng phần không phải ngoại lệ hiếm mà là tình huống cần dự kiến khi thao tác nhiều bản ghi. Trước khi retry, phải biết **ranh giới transaction, bằng chứng áp dụng của từng item và khả năng ghi lặp**. Một batch có thể kết thúc ở HTTP nhưng chưa có kết quả cuối cùng; kết hợp idempotency, checkpoint, reconciliation và kết quả từng mục mới làm cho các thao tác NoSQL của Java an toàn và có thể vận hành.

