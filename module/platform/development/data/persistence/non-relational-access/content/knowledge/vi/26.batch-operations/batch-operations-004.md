# Thực hiện có thứ tự hoặc không có thứ tự theo khả năng của kho

## 1. Bài toán: cùng 1.000 thao tác, hai cách thực thi có thể cho kết quả khác nhau

Một dịch vụ Java đồng bộ 1.000 đơn hàng từ hệ nguồn vào MongoDB. Trong dữ liệu có một đơn trùng khóa duy nhất, nhưng những đơn khác hoàn toàn hợp lệ. Nếu hệ dùng **bulk có thứ tự**, lỗi ở dòng thứ 17 có thể làm các dòng sau chưa được thử thực thi. Nếu dùng **bulk không có thứ tự**, kho có thể tiếp tục thực hiện những dòng còn lại, song thứ tự hoàn thành không được dùng làm bảo đảm nghiệp vụ.

Ví dụ khác: hệ cần trừ tồn kho **trước** khi đánh dấu đơn `SHIPPED`. Nếu hai thao tác phụ thuộc nhau mà bị đưa vào một batch “unordered”, có thể tạo trạng thái sai. Ngược lại, buộc tất cả thao tác độc lập chạy tuần tự trên một luồng làm giảm throughput không cần thiết.

Điều quan trọng không phải chọn `ordered=true` hay `false` theo thói quen, mà là **xác định kho có hỗ trợ kiểu thực thi ấy không, đơn vị nào phải giữ thứ tự, lỗi có dừng phần còn lại không và những gì đã ghi có được rollback không**.

Bài thuộc chương **Thao tác hàng loạt**, dịch vụ **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Phạm vi module là cách ứng dụng Java làm việc với các mô hình NoSQL document, key–value, wide-column và graph, sử dụng MongoDB, Redis, Cassandra, Neo4j; đồng thời phân tích chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi. Vì vậy bài đi sâu vào ý nghĩa **ordered/unordered**, lấy MongoDB Bulk Write làm ví dụ có cờ tường minh, rồi đối chiếu Redis, Cassandra, Neo4j và các kho bổ sung theo khả năng thật của chúng.

### 1.1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt **thứ tự gửi**, **thứ tự thực thi**, **thứ tự quan sát**, **atomicity**, **isolation** và **parallelism**.
2. Chọn ordered khi thao tác có phụ thuộc hoặc cần *stop-on-error*; chọn unordered khi các thao tác độc lập và chấp nhận *partial success*.
3. Dùng `MongoCollection.bulkWrite` với `BulkWriteOptions.ordered(true/false)` trong Java Sync Driver.
4. Giải thích vì sao Redis pipeline, Redis transaction, Cassandra `BATCH`, Neo4j `UNWIND` và DynamoDB `BatchWriteItem` **không tương đương** cờ ordered của MongoDB.
5. Đọc lỗi từng phần, xác định thao tác đã được áp dụng, retry có giới hạn và chống duplicate.
6. Thiết kế batch/chunk size theo dung lượng, thời gian thực thi, giới hạn driver/server và key distribution.
7. Đo throughput, p95/p99, retry amplification, lỗi, write concern và tình trạng nóng một partition.

## 2. Các từ “theo thứ tự” dễ bị hiểu nhầm

### 2.1. Sáu thuộc tính độc lập

| Thuộc tính | Câu hỏi | Điều **không** được suy ra |
|---|---|---|
| **Submission order** | Java tạo/gửi request A trước B? | A chắc chắn commit trước B |
| **Execution order** | Kho có xử lý theo trình tự A rồi B không? | Các write là một giao dịch nguyên tử |
| **Failure policy** | Gặp lỗi A có dừng thử B không? | Những write trước A được rollback |
| **Atomicity** | Tập thao tác có all-or-nothing không? | Kết quả các lần đọc khác luôn là một snapshot |
| **Isolation** | Transaction khác có nhìn thấy trạng thái trung gian không? | Driver tự xử lý retry, duplicate an toàn |
| **Parallelism** | Có được chạy các thao tác trên nhiều shard/node/connection không? | Throughput chắc chắn tăng hoặc thứ tự được giữ |

**Ordered** thường nói về *trình tự và cách xử lý lỗi trong một batch*, chứ không phải từ đồng nghĩa của ACID transaction. **Unordered** nói rằng caller không dựa vào trật tự các thao tác trong batch, không có nghĩa server nhất thiết thực hiện chúng song song.

### 2.2. Sơ đồ quyết định theo quan hệ phụ thuộc

~~~mermaid
flowchart TD
    A["Danh sách thao tác"]
    B{"Có phụ thuộc về\nthứ tự/kết quả?"}
    C["Tách theo aggregate/key,\nthiết kế ranh giới transaction"]
    D{"Từng thao tác có thể\nđược thử độc lập?"}
    E["Cân nhắc unordered\nnếu kho hỗ trợ"]
    F["Ordered hoặc điều phối\nnhiều giai đoạn rõ ràng"]
    G["Đọc kết quả từng item\n+ retry/idempotency"]
    A --> B
    B -->|"Có"| C --> F --> G
    B -->|"Không"| D
    D -->|"Có"| E --> G
    D -->|"Không"| F
~~~

Đối với thao tác có quan hệ phụ thuộc, một cờ ordered đơn lẻ vẫn có thể **không đủ**. Nếu “ghi đơn và ghi ledger thanh toán” phải nguyên tử, cần transaction/conditional write đúng kho; ordered chỉ làm việc thứ hai đến sau việc thứ nhất, chứ không tự rollback việc thứ nhất khi việc thứ hai lỗi.

### 2.3. Hai nhóm ví dụ

**Độc lập:**

~~~text
insert Customer C-100
insert Customer C-101
insert Customer C-102

Các ID khác nhau, không có yêu cầu một bản phải tồn tại
trước bản khác. Một bản trùng khóa không nhất thiết phải
chặn việc nhập các bản còn lại.
~~~

**Phụ thuộc:**

~~~text
1) Claim inventory của SKU X theo điều kiện available >= 1.
2) Nếu bước 1 thành công, đổi trạng thái đơn O-108 sang RESERVED.
3) Chỉ sau commit hợp lệ mới phát sự kiện OrderReserved.
~~~

Không đưa cả ba vào unordered rồi kỳ vọng business workflow tự đúng. Dù ordered có bảo đảm trình tự, vẫn cần **atomic transaction hoặc saga/compensation/outbox** khi hoạt động trải qua nhiều bản ghi hay nhiều kho.

## 3. Ma trận khả năng theo từng kho

| Kho / API | Có lựa chọn ordered vs unordered tường minh? | Mô hình thực thi chính | Partial failures / rollback |
|---|---|---|---|
| **MongoDB `bulkWrite`** | **Có:** `BulkWriteOptions.ordered(boolean)` | Ordered cố gắng theo thứ tự và dừng ở write error; unordered không ràng buộc thứ tự, có thể tiếp tục | Nhiều write có thể đã áp dụng trước lỗi; **không tự all-or-nothing** |
| **Redis pipeline** | **Không có cờ tương đương** | Commands được gửi theo thứ tự trên cùng connection; không chờ response giữa từng lệnh | Không atomic; lỗi một command không rollback các lệnh khác |
| **Redis `MULTI/EXEC`** | Không có cờ unordered | Commands được xếp và thực thi theo thứ tự trong một transaction block | Không interleave với commands khác trong lúc EXEC; **không rollback** các command đã chạy nếu command kế tiếp lỗi thời gian thực thi |
| **Cassandra CQL `BATCH`** | **Không có** cờ ordered/unordered | Gom mutations có ngữ nghĩa batch của Cassandra, **không bảo đảm thứ tự câu lệnh** | Logged batch giúp eventual completion của mutations; không phải transaction isolation đa partition |
| **Neo4j transaction / `UNWIND`** | Không có cờ MongoDB-style | Nhiều Cypher statements có thể nằm trong một transaction; `UNWIND` không bảo đảm row order | Một transaction có atomic commit; chia thành nhiều transaction có partial success giữa chunks |
| **DynamoDB `BatchWriteItem`** | Không có | Nhiều Put/Delete requests, có thể không xử lý hết trong một lần | Trả `UnprocessedItems`; không atomic cho toàn batch, không conditional update |
| **Elasticsearch/OpenSearch `_bulk`** | Không có cờ ordered/unordered kiểu MongoDB | Nhiều actions được phân phối theo index/shards; ứng dụng phải xét từng outcome | Bulk không all-or-nothing, có lỗi từng item; không dùng làm transaction đa document |

Các API, giới hạn và cách triển khai cụ thể tùy phiên bản. **Chỉ MongoDB ví dụ ở đây có cờ trực tiếp với tên `ordered`**. Không chuyển một cách máy móc `ordered=false` thành “bật concurrency” cho Cassandra/Redis/Neo4j, vì mỗi sản phẩm có cơ chế riêng.

## 4. MongoDB: `ordered=true` và `ordered=false` nghĩa là gì?

### 4.1. Ordered bulk: dừng khi gặp write error

Giả sử có unique index trên `(tenantId, externalId)`:

~~~text
Operations (mảng do Java gửi):
  0: Insert A -> OK
  1: Insert B -> OK
  2: Insert A -> DUPLICATE KEY
  3: Insert C -> chưa thử trong ordered bulk
  4: Insert D -> chưa thử trong ordered bulk
~~~

Với `ordered(true)` (đây là mặc định thông dụng của `bulkWrite`):

- MongoDB thực thi theo thứ tự thao tác trong batch; khi gặp write error, **dừng xử lý những thao tác sau đó** trong lệnh bulk tương ứng.
- Các thay đổi A, B **đã thành công không tự bị rollback**.
- Caller nhận lỗi, phải đọc chỉ số operation lỗi và kết quả thành công để xử lý.
- Nếu trước lỗi có network timeout và không nhận được response đầy đủ, không thể kết luận chính xác bản nào đã được áp dụng chỉ từ exception chung.

Không định nghĩa “ordered là transaction”; chỉ khi chủ động sử dụng transaction được kho hỗ trợ và phạm vi hợp lệ mới có atomicity của transaction.

### 4.2. Unordered bulk: cố gắng xử lý các thao tác độc lập

Với `ordered(false)`, MongoDB được phép **sắp xếp lại và/hoặc chạy các thao tác không theo thứ tự đầu vào** theo điều kiện triển khai; lỗi một thao tác không đương nhiên chặn mọi thao tác khác:

~~~text
Operations:
  0: Insert A
  1: Insert B
  2: Insert A (duplicate)
  3: Insert C
  4: Insert D

Possible result:
  0, 1, 3, 4: succeeded
  2: failed duplicate key
~~~

Đây là **một kết quả có thể xảy ra**, không phải một thứ tự execution được bảo đảm. Không khẳng định mọi hệ thống/shard sẽ chạy song song hoặc sẽ luôn trả bốn kết quả thành công trong mọi loại lỗi. Lỗi network, write concern hoặc failover có thể khiến outcome chưa rõ, và một unordered bulk vẫn có thể bị giới hạn bởi hạ tầng.

### 4.3. Ordered / unordered khác gì transaction?

| Trường hợp | Khi operation thứ ba lỗi | Hai operation đầu? | Operation bốn? |
|---|---|---|---|
| Ordered bulk ngoài transaction | Dừng tại lỗi | Đã áp dụng nếu ack thành công | Thường không được thử |
| Unordered bulk ngoài transaction | Ghi nhận item lỗi | Có thể thành công | Có thể tiếp tục và thành công |
| Các thao tác trong transaction | Transaction phải xử lý lỗi/abort theo semantics transaction | Không thể xem là commit độc lập khi transaction abort | Phụ thuộc luồng xử lý và transaction; phải commit thành công mới tuyên bố all-or-nothing |

Một số lời gọi bulk trong transaction có quy tắc lỗi khác ngoài transaction; **không dùng `ordered(false)` để hy vọng vẫn giữ các ghi thành công sau lỗi rồi commit transaction có conflict**. Nếu ứng dụng cần all-or-nothing, thiết kế transaction rõ ràng và kiểm soát lỗi/commit theo driver/server.

### 4.4. Thứ tự trong cùng document còn quan trọng hơn trong cùng batch

Giả sử:

~~~text
0: Update Order O-108, status = PAID
1: Update Order O-108, status = SHIPPED
~~~

Nếu hai thao tác này nằm trong unordered bulk, đừng dựa vào thứ tự liệt kê để quyết định trạng thái cuối. Ngay cả với ordered bulk, logic “đơn được ship” vẫn phải có **precondition và version**: khi nhiều processes cập nhật cùng order, một batch trong một process không khóa các processes khác.

Thiết kế đúng hơn:

~~~text
Update Order WHERE _id = O-108
                 AND status = PAID
                 AND version = 17
SET status = SHIPPED, version = 18
~~~

Điều kiện trên được kiểm tra **nguyên tử trong thao tác cập nhật document** (theo khả năng MongoDB); nếu không match, đó là conflict/business precondition failure, không tự coi là cần retry vô hạn.

### 4.5. Batches lớn có thể được driver chia thành nhiều lệnh server

MongoDB có giới hạn về số thao tác và kích thước message/document. Driver có thể tự **tách bulk lớn thành các batch được gửi tới server** theo giới hạn được server quảng bá. Do đó không nên tính toán “một lần gọi `bulkWrite` = một transaction hoặc một mạng packet”.

Ứng dụng vẫn nên chủ động chia theo:

- Số operations.
- Tổng bytes/payload và kích thước document.
- Budget thời gian và áp lực memory.
- Logical partition/tenant hoặc workload class.
- Khả năng retry/reconcile một phần.

Tách batch không có nghĩa mất hết semantics `ordered` mà driver cam kết, nhưng làm lộ rõ lý do phải tránh mọi giả định về “tất cả cùng một gói và all-or-nothing”.

## 5. Java MongoDB Sync Driver: tạo ordered và unordered bulk

### 5.1. Dữ liệu, index và một batch minh họa

Giả sử collection `customers` có unique index `(tenantId, externalId)`. Đây là ràng buộc để hai lần nhập cùng một customer external ID không sinh hai documents cùng khóa nghiệp vụ.

~~~javascript
db.customers.createIndex(
  { tenantId: 1, externalId: 1 },
  { unique: true, name: "uk_tenant_external_id" }
);
~~~

Ví dụ Java sử dụng các lớp `com.mongodb.client.*` và `com.mongodb.client.model.*` của MongoDB Java Sync Driver:

~~~java
import com.mongodb.MongoBulkWriteException;
import com.mongodb.bulk.BulkWriteError;
import com.mongodb.bulk.BulkWriteResult;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.BulkWriteOptions;
import com.mongodb.client.model.InsertOneModel;
import com.mongodb.client.model.WriteModel;
import org.bson.Document;

import java.util.List;

public final class CustomerBulkExample {
    private static Document customer(
            String tenantId, String externalId
    ) {
        return new Document("tenantId", tenantId)
                .append("externalId", externalId)
                .append("name", "Customer " + externalId);
    }

    public static void insertSample(
            MongoCollection<Document> collection,
            boolean ordered
    ) {
        List<WriteModel<Document>> operations = List.of(
                new InsertOneModel<>(customer("t1", "A")),
                new InsertOneModel<>(customer("t1", "B")),
                new InsertOneModel<>(customer("t1", "A")),
                new InsertOneModel<>(customer("t1", "C")),
                new InsertOneModel<>(customer("t1", "D")));

        try {
            BulkWriteResult result = collection.bulkWrite(
                    operations,
                    new BulkWriteOptions().ordered(ordered));

            System.out.println(
                    "Inserted count: " + result.getInsertedCount());
        } catch (MongoBulkWriteException exception) {
            for (BulkWriteError error
                    : exception.getWriteErrors()) {
                System.err.printf(
                        "Operation index=%d code=%d%n",
                        error.getIndex(), error.getCode());
            }

            BulkWriteResult partial =
                    exception.getWriteResult();
            System.out.println(
                    "Acknowledged inserted count: " +
                    partial.getInsertedCount());
            // Một số lỗi/đường thất bại còn có write concern
            // error hoặc unknown outcome; không chỉ nhìn count.
        }
    }
}
~~~

**Kết quả mong đợi trên collection test sạch:**

- Với `ordered(true)`, các insert A và B có thể được ghi; insert A lần hai gặp duplicate key; C và D không được thử sau lỗi theo ordered bulk.
- Với `ordered(false)`, driver/server có thể thử C và D dù insert A thứ hai lỗi; không dựa vào thứ tự thứ tự hoàn thành.
- Nếu collection đã có A/B trước khi chạy, kết quả sẽ khác. Ví dụ này chỉ dùng cho một **test fixture cô lập**, không chạy lặp trên production rồi kỳ vọng cùng inserted count.

**Lưu ý về write concern:** Kết quả acknowledged write từ API còn phụ thuộc `WriteConcern` của client/collection/session. Nếu sử dụng unacknowledged writes, không thể lấy chi tiết thành công/lỗi như ví dụ. Trên production cần chọn write concern/durability phù hợp yêu cầu nghiệp vụ, thay vì giảm độ bền chỉ để làm benchmark đẹp.

### 5.2. Chỉ số lỗi tham chiếu danh sách operations của lệnh gọi

`BulkWriteError.getIndex()` giúp biết **operation index trong batch mà driver báo**. Nếu ứng dụng đã tự chia 10.000 rows thành chunks 500:

~~~text
Logical input positions: 1000..1499
Local chunk indexes:       0..499

Error local index 17
   -> original position 1017
   (nếu chính sách mapping giữ nguyên thứ tự input)
~~~

Không đưa `error.getIndex()` trực tiếp thành “row number toàn import” nếu trước đó đã sort, deduplicate, filter hoặc chunk. Tạo bảng mapping từ mỗi `WriteModel` sang **stable operation ID** và nguồn tương ứng.

### 5.3. Xử lý kết quả không phải chỉ đếm số lỗi

Một structured result hữu ích:

~~~text
BatchId: customers-import-2026-11-29-03
Attempt: 1
Mode: unordered

Succeeded:
  confirmed operation IDs (khi có thể xác định)

Failed permanent:
  duplicate unique key / invalid schema

Retryable:
  known transient throttling/availability failures

Unknown:
  timeout or lost acknowledgment where outcome
  cannot be determined from response alone
~~~

**Không thể luôn suy ra chính xác mọi operation succeeded chỉ từ counts.** Trong lỗi toàn mạng hoặc ack bị mất, cần truy vấn trạng thái cuối theo business ID, version hoặc idempotency marker. Với những thao tác như `$inc`, truy vấn giá trị cuối đôi khi vẫn không cho biết một retry nào đã đóng góp vào đó; cần ledger/event ID.

### 5.4. `ordered(false)` không phù hợp khi cùng key bị cập nhật nhiều lần

Sai về semantics:

~~~java
var operations = List.<WriteModel<Document>>of(
        new UpdateOneModel<>(
                new Document("_id", "order-108"),
                new Document("$set",
                        new Document("status", "PAID"))),
        new UpdateOneModel<>(
                new Document("_id", "order-108"),
                new Document("$set",
                        new Document("status", "SHIPPED"))));

collection.bulkWrite(
        operations,
        new BulkWriteOptions().ordered(false));
~~~

Ngay cả khi các operations có thứ tự trong Java `List`, unordered bulk **không cam kết** tình trạng cuối là `SHIPPED`. Nếu hai updates thực sự là một luồng chuyển trạng thái, chọn một conditional transition, transaction hoặc tổ chức thành các giai đoạn mà thứ tự có ý nghĩa và được đảm bảo.

### 5.5. Một mẫu conditional update theo version

~~~java
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.UpdateOneModel;
import com.mongodb.client.model.Updates;
import com.mongodb.client.model.WriteModel;

WriteModel<Document> transition = new UpdateOneModel<>(
        Filters.and(
                Filters.eq("_id", "order-108"),
                Filters.eq("tenantId", "t1"),
                Filters.eq("status", "PAID"),
                Filters.eq("version", 17)),
        Updates.combine(
                Updates.set("status", "SHIPPED"),
                Updates.set("version", 18)));
~~~

Nếu có nhiều workers, **một update document** với filter version/status là điểm kiểm soát cạnh tranh thích hợp. Nhưng nếu batch có thêm một thao tác phụ thuộc vào kết quả update này, đừng cho thao tác thứ hai chạy vô điều kiện: một `UpdateOneModel` không match không nhất thiết là *write error*, và ordered bulk vẫn có thể chuyển sang operation kế tiếp. Cần đọc matched count hoặc đưa cả điều kiện vào transaction/workflow.

## 6. Ordered bulk không tự xử lý phụ thuộc nghiệp vụ

### 6.1. “Thứ tự” không có nghĩa “điều kiện thành công”

Xét:

~~~text
Operation 0: Update inventory, WHERE stock >= 1
Operation 1: Mark order RESERVED
~~~

Operation 0 **không match** vì stock đã bằng 0. MongoDB có thể xem đây là một lệnh update chạy thành công nhưng `matchedCount=0`, **không phải lỗi**. Với ordered bulk, operation 1 vẫn có thể tiếp tục.

Vì vậy:

- Nếu business step B chỉ được thực hiện **khi A thực sự thay đổi đúng item**, hãy kiểm tra kết quả A hoặc dùng transaction với điều kiện đã đánh giá.
- Nếu A, B nằm trên hai documents cần atomic consistency, xem xét transaction đúng phạm vi và chính sách retry/commit.
- Nếu A và B thuộc hai kho khác nhau (ví dụ MongoDB và Redis), cờ ordered của MongoDB không thể điều phối transaction xuyên kho.

### 6.2. Chia batch theo các bước có dependency rõ

Một phương án orchestrate:

~~~mermaid
flowchart TD
    I["Các đơn cần nhập"]
    V["Validate và chuẩn hóa keys"]
    A["Giai đoạn 1:\nInsert/update metadata độc lập"]
    C{"Đã xác minh\nkết quả từng ID?"}
    R["Repair/retry có giới hạn"]
    B["Giai đoạn 2:\nChuyển state có điều kiện"]
    O["Outbox event / checkpoint"]
    I --> V --> A --> C
    C -->|"Chưa"| R --> C
    C -->|"Rồi"| B --> O
~~~

Giai đoạn 1 có thể dùng unordered khi các items độc lập. Giai đoạn 2 phải thực hiện trên những IDs được xác nhận hợp lệ, với conditional transitions. Sơ đồ này minh họa ranh giới **theo kết quả**, không nói rằng hai giai đoạn là một transaction ACID xuyên mọi documents.

### 6.3. Không lẫn “dừng ở lỗi đầu tiên” với “fail-fast validation”

Nếu batch có một trường email thiếu định dạng, việc chờ MongoDB gửi/ghi rồi nhận write error là quá muộn đối với dữ liệu đầu vào không hợp lệ. Nên:

1. Validate cấu trúc/schema và giới hạn payload trong Java trước khi gửi.
2. Dùng server-side validation và unique constraints làm lớp bảo vệ cuối.
3. Chọn ordered/unordered dựa trên dependency/failure policy **sau khi dữ liệu đã đủ điều kiện**.

Prevalidation không loại được race như duplicate key do concurrent writer; vì vậy vẫn phải xử lý write errors thực tế.

## 7. Khi nào chọn ordered, unordered cho MongoDB?

| Tiêu chí | Nghiêng về ordered | Nghiêng về unordered |
|---|---|---|
| Thao tác có phụ thuộc giữa các bước | Có, nhưng nên kiểm tra transaction/precondition | Không |
| Cần dừng ở lỗi write đầu tiên | Có | Không |
| Các records độc lập, muốn xử lý tối đa dù có record lỗi | Không phải ưu tiên | Có |
| Một error phải abort toàn batch theo nghiệp vụ | Ordered **chưa đủ**, cần transaction | Không |
| Cùng một document xuất hiện nhiều update liên tiếp | Có thể cần thứ tự **và** OCC | Không nên dựa vào thứ tự |
| Import dữ liệu hỗn hợp, cần báo cáo lỗi từng row | Có thể chọn nếu yêu cầu fail-fast | Thường phù hợp nếu đủ khả năng reconcile |
| Hệ sharded và có nhiều keys độc lập | Ordered có thể hạn chế concurrency | Unordered có thể cho phép song song tốt hơn, **phải đo** |
| Retry sau timeout | Cả hai cần idempotency và unknown-outcome handling | Cả hai cần idempotency và unknown-outcome handling |

**Quy tắc thực hành:** Đừng chọn unordered chỉ vì nghe “nhanh hơn”. Hãy chứng minh các thao tác độc lập, chuẩn bị xử lý partial failure, đo throughput thực và đảm bảo các business invariants không phụ thuộc thứ tự.

## 8. Redis pipeline: gom round-trips, không phải cờ unordered

### 8.1. Pipeline là gì?

Trong Redis, **pipelining** cho phép client gửi nhiều commands mà **không cần đợi response của từng command trước khi gửi command kế tiếp**. Mục tiêu chính là giảm round-trips và cải thiện throughput khi mạng có latency.

~~~mermaid
sequenceDiagram
    participant J as Java client
    participant R as Redis
    Note over J,R: Không pipeline (minh họa tuần tự)
    J->>R: SET k1 v1
    R-->>J: OK
    J->>R: SET k2 v2
    R-->>J: OK
    Note over J,R: Pipeline (gửi nhiều trước khi chờ)
    J->>R: SET k1 v1
    J->>R: SET k2 v2
    J->>R: SET k3 v3
    R-->>J: OK for k1
    R-->>J: OK for k2
    R-->>J: OK for k3
~~~

Redis xử lý commands từ **cùng kết nối** theo thứ tự nhận trên kết nối đó; tuy nhiên **các commands từ clients khác có thể chen giữa** khi không nằm trong transaction/script bảo đảm atomicity phù hợp. Pipeline không có nghĩa “thực thi mọi lệnh đồng thời”; bản chất là giảm thời gian chờ mạng và gửi nhiều requests liên tục.

### 8.2. Ví dụ Java dùng Lettuce async commands

Lettuce hỗ trợ cách gửi lệnh bất đồng bộ qua `StatefulRedisConnection`. Đoạn minh họa gửi ba `SET` cho những cache keys độc lập trước khi đợi futures:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisFuture;
import io.lettuce.core.api.StatefulRedisConnection;

import java.util.List;
import java.util.concurrent.TimeUnit;

public final class RedisPipelineExample {
    private final RedisClient redisClient;

    public RedisPipelineExample(RedisClient redisClient) {
        this.redisClient = redisClient;
    }

    public void cacheIndependentValues() throws Exception {
        try (StatefulRedisConnection<String, String> connection =
                     redisClient.connect()) {
            // Kết nối dành riêng cho batch: không chia sẻ với
            // các request khác trong khi tạm tắt auto flush.
            connection.setAutoFlushCommands(false);
            try {
                var commands = connection.async();
                List<RedisFuture<String>> futures = List.of(
                        commands.set("cache:t1:a", "A"),
                        commands.set("cache:t1:b", "B"),
                        commands.set("cache:t1:c", "C"));

                connection.flushCommands();

                for (RedisFuture<String> future : futures) {
                    String outcome =
                            future.get(5, TimeUnit.SECONDS);
                    if (!"OK".equals(outcome)) {
                        throw new IllegalStateException(
                                "Unexpected SET result");
                    }
                }
            } finally {
                connection.setAutoFlushCommands(true);
            }
        }
    }
}
~~~

**Giới hạn:** `RedisClient` do ứng dụng sở hữu và đóng khi shutdown, không tạo per batch. Kết nối trong ví dụ mở riêng để bảo đảm thay đổi `autoFlushCommands` không ảnh hưởng luồng khác. Trong hệ tải cao nên dùng connection/pool strategy phù hợp, giới hạn futures, queue bytes và latency; không mở một connection mới cho mỗi command hoặc giữ unbounded pending commands.

Nếu một `future.get` timeout, không được suy rằng `SET` không chạy trên Redis. Command có thể đã thực thi nhưng phản hồi mất/chậm. Retry `SET key sameValue` có thể chấp nhận cho cache độc lập, nhưng retry `INCR`/`LPUSH` không có idempotency có thể làm tăng/đẩy hai lần.

### 8.3. Lỗi một lệnh không rollback các lệnh khác

~~~text
Pipeline:
  SET cache:t1:a "A"        -> OK
  INCR counter:not-number   -> WRONGTYPE/error
  SET cache:t1:c "C"        -> OK
~~~

Lỗi `INCR` không mặc định rollback các `SET`; caller phải đọc kết quả **từng command/future**. Không tính pipeline là một transaction, và không kết luận mọi command thành công vì toàn bộ bytes đã được ghi vào socket.

### 8.4. Redis Cluster và nhiều keys

Trong Redis Cluster:

- Các commands có thể cần gửi tới **khác nodes/slots** theo key; client phải route đúng và quản lý lỗi MOVED/ASK theo thư viện.
- Một transaction hoặc Lua script liên quan nhiều keys thường phải thỏa **cùng hash slot**; không suy rằng chỉ cần pipeline là có thể atomic multi-key cross-slot.
- Dùng hash tags như `order:{t1:o108}:state` và `order:{t1:o108}:ledger` nếu một nhóm keys cần cùng slot, nhưng cần cân bằng tải: quá nhiều keys dồn vào một tag có thể gây hot slot.

Một pipeline gửi 1.000 commands trên nhiều slots không tương đương “một batch có thứ tự toàn cluster”. Chọn cơ chế có thể đo và nhận lỗi từng key theo khả năng client/Redis deployment.

## 9. Redis `MULTI/EXEC`, `WATCH` và Lua: ba ý nghĩa khác pipeline

### 9.1. Một transaction block

~~~redis
MULTI
SET order:{t1:o108}:status PAID
INCR order:{t1:o108}:version
EXEC
~~~

Redis xếp các commands trong `MULTI` rồi thực thi khi `EXEC`, không để commands của clients khác interleave **trong lúc chạy transaction block đó** trên server theo semantics Redis. Tuy nhiên Redis transaction không cung cấp cơ chế rollback toàn bộ các thay đổi **đã thực hiện** nếu một command mắc lỗi khi thực thi; cần phân biệt lỗi lúc queue và lỗi lúc EXEC.

Vì vậy `MULTI/EXEC` có bảo đảm atomic execution khác pipeline, nhưng không đồng nghĩa ACID transaction quan hệ có rollback trên mọi lỗi.

### 9.2. `WATCH` dùng optimistic locking

~~~redis
WATCH order:{t1:o108}:version
GET order:{t1:o108}:version
MULTI
SET order:{t1:o108}:status PAID
INCR order:{t1:o108}:version
EXEC
~~~

Đây là **minh họa trình tự**, chưa bao gồm Java logic kiểm tra version đã đọc. `WATCH` giúp phát hiện key bị client khác thay đổi trước EXEC; khi transaction không thực hiện vì watched key đổi, ứng dụng phải đọc lại và xác minh business precondition trước khi retry. Nếu nghiệp vụ cần kiểm tra nhiều trường/keys nguyên tử, có thể dùng Lua script/Redis Functions đúng phạm vi slot và giới hạn thời gian thực thi.

### 9.3. Lua script có thể nguyên tử, nhưng không sửa mọi bài toán

Một script Redis được thực thi nguyên tử đối với những commands khác trong phạm vi engine, phù hợp check-and-set đơn giản. Nhưng script dài chặn server và có giới hạn Redis Cluster về slot. Nó cũng không thể commit atomically cùng MongoDB/Cassandra/Neo4j.

Đừng thay một transaction nghiệp vụ bằng việc “pipeline rồi chạy một Lua script khác để xác nhận” nếu giữa hai bước có window race. Thiết kế phải xác định **điểm linearization/claim thật** và cách phát lại an toàn.

## 10. Cassandra CQL `BATCH` không cam kết thứ tự operations

### 10.1. Ba kiểu batch có mục đích khác nhau

| Kiểu | Mục đích chính | Lưu ý |
|---|---|---|
| **`LOGGED BATCH`** | Batch log giúp các mutations được áp dụng cuối cùng, kể cả sau một số lỗi coordinator | Có overhead; không cung cấp isolation transaction đa partition |
| **`UNLOGGED BATCH`** | Gom mutations mà không có batch log đa-partition | Hợp lý cho nhiều mutations trên **cùng partition**; nếu trải nhiều partitions không được đảm bảo như logged batch khi có sự cố |
| **`COUNTER BATCH`** | Thao tác counter theo quy tắc Cassandra | Không trộn counter với non-counter writes; không giải quyết idempotency của counter replay |

**Không dùng Cassandra batch như một mẹo tăng hiệu năng** cho hàng trăm partitions không liên quan. Cassandra có kiến trúc phân tán theo partition; gom các writes khác partition vào một `BATCH` có thể làm tăng coordinator work, batch log và timeout, trong khi các asynchronous writes riêng có concurrency được kiểm soát có thể tốt hơn.

### 10.2. CQL minh họa cùng partition

~~~sql
CREATE TABLE device_events (
    tenant_id text,
    device_id text,
    day_bucket text,
    observed_at timestamp,
    event_id text,
    value double,
    PRIMARY KEY (
        (tenant_id, device_id, day_bucket),
        observed_at
    )
) WITH CLUSTERING ORDER BY (observed_at DESC);
~~~

Giả sử hai insert cùng partition:

~~~sql
BEGIN UNLOGGED BATCH
  INSERT INTO device_events
    (tenant_id, device_id, day_bucket,
     observed_at, event_id, value)
  VALUES ('t1', 'd7', '2026-11-29',
          '2026-11-29T09:10:00Z', 'e1', 20.1);

  INSERT INTO device_events
    (tenant_id, device_id, day_bucket,
     observed_at, event_id, value)
  VALUES ('t1', 'd7', '2026-11-29',
          '2026-11-29T09:10:01Z', 'e2', 20.2);
APPLY BATCH;
~~~

Các dòng trên minh họa cú pháp, không mang nghĩa “insert e1 rồi mới insert e2” ở một thứ tự quan sát nghiệp vụ. Trong Cassandra, thứ tự hiển thị lúc đọc đến từ **clustering key `observed_at`**, không phải thứ tự hai statements trong batch. Để phân biệt hai events cùng timestamp, schema thực nên cân nhắc thêm `event_id` vào clustering key hoặc một định danh/timeuuid ổn định phù hợp yêu cầu; không âm thầm ghi đè một row vì trùng toàn primary key.

### 10.3. Không có ordered(false) tương đương MongoDB

~~~text
BEGIN BATCH
   update row A
   update row B
APPLY BATCH
~~~

Không được suy luận rằng A commit trước B, cũng không suy rằng B chỉ chạy nếu A đã thỏa điều kiện. Với concurrent writes tới cùng cell, timestamp/tombstone reconciliation của Cassandra ảnh hưởng winner, không phải thứ tự câu lệnh trong batch. Logged batch có thể giúp những mutations đã chấp nhận được hoàn tất cuối cùng, nhưng **một reader ở partition A có thể quan sát thay đổi trước reader ở partition B**.

Đối với workflow đòi “chỉ làm B nếu A thành công”, cân nhắc **LWT/conditional statement** ở ranh giới partition phù hợp hoặc tách business state machine; không dùng Cassandra batch để giả làm transaction chuỗi nhiều bước.

### 10.4. Java Cassandra Driver 4.x

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BatchStatement;
import com.datastax.oss.driver.api.core.cql.DefaultBatchType;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

import java.time.Instant;

public final class CassandraSinglePartitionBatch {
    private final CqlSession session;
    private final PreparedStatement insert;

    public CassandraSinglePartitionBatch(CqlSession session) {
        this.session = session;
        this.insert = session.prepare(
                "INSERT INTO device_events " +
                "(tenant_id, device_id, day_bucket, " +
                "observed_at, event_id, value) " +
                "VALUES (?, ?, ?, ?, ?, ?)");
    }

    public void insertTwoEvents() {
        BatchStatement batch = BatchStatement.builder(
                DefaultBatchType.UNLOGGED)
                .addStatement(insert.bind(
                        "t1", "d7", "2026-11-29",
                        Instant.parse("2026-11-29T09:10:00Z"),
                        "e1", 20.1d))
                .addStatement(insert.bind(
                        "t1", "d7", "2026-11-29",
                        Instant.parse("2026-11-29T09:10:01Z"),
                        "e2", 20.2d))
                .build();

        ResultSet result = session.execute(batch);
        // Không giải mã result như một danh sách row-status
        // theo thứ tự như MongoBulkWriteException.
    }
}
~~~

`CqlSession` thường được tạo một lần và chia sẻ theo lifecycle ứng dụng. Prepared statement tái sử dụng, batch có kích thước bounded. Test này dùng single partition; không khuyến khích đưa hàng nghìn partitions vào cùng `LOGGED BATCH` chỉ vì “đúng một lời gọi Java”.

### 10.5. Cassandra failure semantics khác partial errors của MongoDB

Với logged batch, coordinator có thể dùng batch log để hoàn thành writes, kể cả caller nhận timeout; việc một request thất bại ở client **không chứng minh** không mutation nào đã được ghi. Với unlogged cross-partition writes, partial application có thể còn rõ hơn.

Do đó cơ chế recovery gồm:

- Stable event/row IDs.
- Idempotent write model hoặc dedup tùy nghiệp vụ.
- Read-back ở consistency level phù hợp khi cần quyết định.
- Không replay counter increments mù quáng.
- Theo dõi batch size, warnings, coordinator load và timeouts.

**Kết luận về Cassandra:** Quyết định không phải ordered hay unordered; nó là **batch cùng partition vs cross-partition, logged vs unlogged vs counter**, và **workflow nào thật sự cần điều kiện/giao dịch**.

## 11. Neo4j: `UNWIND` cho dữ liệu hàng loạt và ranh giới transaction

### 11.1. `UNWIND` không bảo đảm thứ tự row

Một truy vấn nạp nhiều order nodes:

~~~cypher
UNWIND $rows AS row
MERGE (o:Order {
  tenantId: row.tenantId,
  id: row.id
})
SET o.status = row.status
RETURN count(o) AS processed;
~~~

`UNWIND` mở rộng danh sách tham số thành các rows. Theo semantics Cypher, **thứ tự rows do UNWIND trả ra không được bảo đảm**; đừng dựa vào vị trí thứ 1/2/3 của Java list để quyết định state nào được ghi cuối cùng khi có nhiều rows trùng ID.

Trước khi nạp:

- Chuẩn hóa dữ liệu và **deduplicate theo business key** nếu chỉ cần snapshot mới nhất.
- Dùng một **source revision** để tránh trạng thái cũ ghi sau trạng thái mới khi nhiều writers cùng chạy.
- Định nghĩa uniqueness constraint; `MERGE` không tự thay thế thiết kế constraint dưới concurrency.
- Nếu phải xử lý nhiều bước có phụ thuộc, tách các statements/transactions theo nghiệp vụ; không biến thứ tự trong `UNWIND` thành một protocol.

### 11.2. Java Neo4j Driver: managed write transaction

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

import java.util.List;
import java.util.Map;

public final class Neo4jOrderBatch {
    private final Driver driver;
    private final String database;

    public Neo4jOrderBatch(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    public long upsertOrderSummaries(
            List<Map<String, Object>> rows
    ) {
        if (rows.size() > 500) {
            throw new IllegalArgumentException(
                    "Batch must contain <= 500 rows");
        }

        String cypher = """
            UNWIND $rows AS row
            MERGE (o:Order {
              tenantId: row.tenantId,
              id: row.id
            })
            SET o.status = row.status
            RETURN count(o) AS processed
            """;

        SessionConfig config = SessionConfig.builder()
                .withDatabase(database)
                .build();

        try (Session session = driver.session(config)) {
            return session.executeWrite(tx ->
                    tx.run(cypher, Map.of("rows", rows))
                            .single()
                            .get("processed")
                            .asLong());
        }
    }
}
~~~

Giả định `rows` đã được validate và không có hai revisions của cùng order; method trên minh họa batching, **không đủ an toàn** cho event stream đến sai thứ tự vì `SET` không kiểm tra revision. Khi dùng cho projection từ MongoDB/Cassandra, phải thêm arbitration/versioning phù hợp, test concurrent writes và tránh lộ dữ liệu chéo tenant.

### 11.3. Transaction giúp atomic commit, không bảo đảm Java callback chạy đúng một lần

`session.executeWrite(...)` là một **managed transaction**; driver có thể retry callback khi gặp một số lỗi tạm thời. Nếu callback làm:

~~~text
UNWIND ... MERGE nodes ...
Gửi email cho từng node ngay trong callback
~~~

thì khi retry, email có thể gửi lặp; Neo4j rollback transaction không rollback email/HTTP calls. Giữ callback thuần về transaction và dữ liệu cục bộ, đưa side effects bên ngoài sang outbox/worker idempotent.

### 11.4. Chia một truy vấn thành nhiều transactions

Neo4j/Cypher có kỹ thuật subqueries `CALL { ... } IN TRANSACTIONS` để xử lý một tập lớn theo chunks tùy phiên bản. Điều đó thay đổi ranh giới:

~~~text
Chunk 1: commit
Chunk 2: commit
Chunk 3: error
Chunk 4: có thể không được chạy tùy error policy
~~~

Những chunks đã commit **không tự rollback** khi chunk sau thất bại. Ngoài ra cách gọi `IN TRANSACTIONS` có yêu cầu về **implicit transaction/auto-commit context** theo Neo4j và phiên bản; không bọc nó tùy tiện trong `executeWrite` đã mở managed transaction rồi hy vọng driver xử lý.

**Kết luận về Neo4j:** Lựa chọn quan trọng là **một transaction có atomicity hay nhiều transaction chunks có partial success**, không phải một cờ ordered/unordered. Khi muốn thứ tự trình bày dữ liệu ở câu truy vấn, dùng `ORDER BY` đúng chỗ; thứ tự đó cũng không thay một business state machine có điều kiện.

## 12. DynamoDB: `BatchWriteItem` không có lựa chọn ordered

### 12.1. Hợp đồng API

`BatchWriteItem` có thể gom **PutRequest và DeleteRequest** trên một hoặc nhiều tables, với giới hạn phổ biến **tối đa 25 write requests** và **tổng request payload tối đa 16 MB**; mỗi item DynamoDB phải đáp ứng giới hạn kích thước item (thông dụng tối đa 400 KB).

**Không hỗ trợ:**

- Thực thi có thứ tự theo danh sách các requests.
- `UpdateItem` trong batch.
- Conditional expressions cho từng Put/Delete trong `BatchWriteItem`.
- Atomicity của **toàn batch**.
- Hai operations tác động vào **cùng item** trong cùng `BatchWriteItem` request.

Nếu một số write không được xử lý do capacity hoặc giới hạn nội bộ, API có thể trả chúng trong `UnprocessedItems` để ứng dụng **retry có backoff**. Các writes khác có thể đã thành công.

### 12.2. Java AWS SDK v2: xử lý `UnprocessedItems`

Ví dụ import các `PutRequest` cho những items có **base primary key khác nhau**, sử dụng AWS SDK for Java 2.x:

~~~java
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.*;

import java.util.List;
import java.util.Map;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

public final class DynamoDbBatchWriter {
    private final DynamoDbClient client;

    public DynamoDbBatchWriter(DynamoDbClient client) {
        this.client = client;
    }

    private static AttributeValue s(String v) {
        return AttributeValue.builder().s(v).build();
    }

    public void putTwoOrders() throws InterruptedException {
        WriteRequest first = WriteRequest.builder()
                .putRequest(PutRequest.builder()
                        .item(Map.of(
                                "PK", s("TENANT#t1#ORDER#O-101"),
                                "status", s("NEW")))
                        .build())
                .build();

        WriteRequest second = WriteRequest.builder()
                .putRequest(PutRequest.builder()
                        .item(Map.of(
                                "PK", s("TENANT#t1#ORDER#O-102"),
                                "status", s("NEW")))
                        .build())
                .build();

        Map<String, List<WriteRequest>> pending =
                Map.of("Orders", List.of(first, second));

        for (int attempt = 0;
                attempt < 8 && !pending.isEmpty();
                attempt++) {
            BatchWriteItemResponse response =
                    client.batchWriteItem(
                            BatchWriteItemRequest.builder()
                                    .requestItems(pending)
                                    .build());

            pending = response.unprocessedItems();
            if (!pending.isEmpty()) {
                long capMs = Math.min(
                        2000L, 100L << attempt);
                long delayMs =
                        ThreadLocalRandom.current()
                                .nextLong(capMs + 1L);
                TimeUnit.MILLISECONDS.sleep(delayMs);
            }
        }
        if (!pending.isEmpty()) {
            throw new IllegalStateException(
                    "Some DynamoDB writes remain unprocessed");
        }
    }
}
~~~

**Quan trọng:**

- Đây chỉ là mẫu retry **những items được trả về là unprocessed** sau response thành công; không tự động xử lý unknown outcome khi toàn bộ HTTP request timeout.
- 8 attempts, delay và 2 items chỉ là ví dụ; production cần deadline tổng, metrics, cancellation và giới hạn request sizes.
- DynamoDB SDK có retry policy riêng đối với request-level errors; cần tính cả retries của SDK và retries `UnprocessedItems` để không tạo bão retries.
- Code giả định bảng `Orders` có **partition key tên `PK`** và các giá trị phù hợp schema, không giả định bảng có sort key bắt buộc. Nếu bảng thực dùng `PK+SK`, phải gửi cả hai.
- `PutRequest` với cùng key có thể **thay thế item hiện hành**. Nếu hệ nhận event revision cũ sau mới, retry PutItem này không bảo vệ trạng thái mới; cần `UpdateItem` có condition hoặc transaction phù hợp.

### 12.3. `BatchGetItem` cũng không trả kết quả theo thứ tự yêu cầu

`BatchGetItem` có thể yêu cầu tối đa 100 items và tổng kích thước response theo giới hạn dịch vụ (thông dụng 16 MB), có thể trả `UnprocessedKeys`. Các items trả về **không có bảo đảm giữ nguyên thứ tự mảng keys đầu vào**; một key không tồn tại có thể không được trả.

Nếu caller yêu cầu:

~~~text
Request IDs: [O-108, O-109, O-110]
Returned items: [O-110, O-108]
~~~

thì ứng dụng phải ghép theo primary key, không dùng `items.get(0)` tương ứng `requestIds.get(0)`. Đồng thời retry `UnprocessedKeys` có backoff và xử lý quyền/độ mới theo từng table.

### 12.4. `TransactWriteItems` cho atomicity, không phải ordered batch

Khi một workflow cần **all-or-nothing** qua một tập items trong giới hạn DynamoDB, có thể xem xét `TransactWriteItems` với conditional actions. Nó có hạn mức riêng (thường tối đa **100 actions**, **4 MB tổng dữ liệu**, không được có nhiều actions cùng một item). Một transaction có atomicity của những actions theo semantics DynamoDB, **không có nghĩa business có thể yêu cầu đọc kết quả action trước ngay trong cùng transaction để quyết định action tiếp**.

So sánh:

| Nhu cầu | API thường cân nhắc |
|---|---|
| Nạp nhiều items độc lập, chấp nhận partial success | `BatchWriteItem` |
| Ghi theo version, update có điều kiện | `UpdateItem` với `ConditionExpression` |
| Nhiều items phải commit nguyên tử trong hạn mức | `TransactWriteItems` |
| Đọc nhiều items theo keys | `BatchGetItem` và map theo key |

Không dùng `BatchWriteItem` để thực thi tính duy nhất email hoặc các state transitions cần CAS; nó không hỗ trợ conditional check từng row.

## 13. Elasticsearch/OpenSearch Bulk: mỗi action có kết quả riêng

### 13.1. Một request chứa nhiều actions

Bulk API của search stores có thể dùng NDJSON, mỗi action metadata trên một dòng và payload trên dòng tiếp theo khi thao tác yêu cầu:

~~~http
POST /_bulk
Content-Type: application/x-ndjson

{"index":{"_index":"orders-v1","_id":"t1|O-101"}}
{"tenantId":"t1","orderId":"O-101","status":"PAID","sourceRevision":11}
{"index":{"_index":"orders-v1","_id":"t1|O-102"}}
{"tenantId":"t1","orderId":"O-102","status":"SHIPPED","sourceRevision":19}
~~~

Payload NDJSON thực cần có **newline cuối** và không bao mỗi object trong một JSON array. Tránh tạo một bulk request cực lớn; đo số actions và bytes, đặc biệt khi documents có fields lớn/embeddings.

### 13.2. HTTP 200 vẫn có thể chứa lỗi từng item

Ví dụ kết quả **minh họa**, không phải response nguyên vẹn mọi metadata:

~~~json
{
  "errors": true,
  "items": [
    {
      "index": {
        "_id": "t1|O-101",
        "status": 201
      }
    },
    {
      "index": {
        "_id": "t1|O-102",
        "status": 429,
        "error": { "type": "rejected_execution_exception" }
      }
    }
  ]
}
~~~

HTTP status của toàn bulk request không đủ để đánh dấu batch hoàn tất; phải đọc `errors` và **từng `items[]`**. Một item 429 có thể retry với backoff; một item sai mapping cần sửa/quarantine; item 409 theo version source cần phân loại stale/duplicate/concurrent thay vì replay vô hạn.

### 13.3. Không sử dụng thứ tự actions để đồng bộ một document có nhiều revisions

~~~text
Bulk A: Order O-108, sourceRevision 41
Bulk B: Order O-108, sourceRevision 42

Bulk B đến trước Bulk A trên mạng.
Nếu không có version guard, rev 41 có thể ghi đè rev 42.
~~~

Thứ tự xếp actions trong một HTTP body không tạo một giao dịch có thứ tự nghiệp vụ **xuyên các requests, shards và concurrent workers**. Khi search index là projection, dùng source revision/external version hoặc OCC guard phù hợp. Nếu trong cùng batch có nhiều versions của một document, nên coalesce về snapshot mới nhất trước khi gửi, khi event semantics cho phép.

### 13.4. Refresh và index visibility khác write success

Một bulk operation có thể được engine xác nhận trước khi `_search` nhìn thấy dữ liệu mới vì gần thời gian thực (NRT). `refresh=wait_for` có thể giúp một số use case cần chờ visibility theo semantics engine, nhưng làm tăng latency và không giải quyết consumer lag/transaction xuyên kho. Không gọi refresh trên từng item trong bulk khi không có yêu cầu/benchmark rõ.

### 13.5. Tóm tắt đối chiếu

| Search Bulk | MongoDB unordered bulk |
|---|---|
Phân phối actions theo index/shard, item results | Cho phép reorder/continue theo ordered=false |
Không atomic toàn bulk | Không atomic toàn bulk ngoài transaction |
HTTP 200 có thể chứa per-item errors | Có thể ném bulk exception với error indexes |
Index visibility còn phụ thuộc refresh | Đọc theo MongoDB read concern và consistency contract |
Version/source checkpoint cần thiết khi replay | Idempotency/version cũng cần thiết nếu retry |

Chọn adapter và cách đọc response đúng sản phẩm/version. **Không** xây một abstraction “generic unordered bulk” rồi giả định mọi kho có cùng semantics, error codes hoặc khả năng rollback.

## 14. Mô hình kết quả batch: thành công, thất bại, chưa rõ

### 14.1. Không dùng chỉ một cờ `success` cho toàn batch

Một batch chứa 1.000 operations có thể có:

~~~text
850 operations ACK_SUCCESS
 30 operations FAILED_PERMANENT (validation/unique)
 70 operations RETRYABLE (throttle)
 50 operations UNKNOWN (timeout/lost ACK)
~~~

Đây là một phân loại ví dụ; số liệu không được suy ra từ một exception tổng quát nếu driver không cung cấp chi tiết. Định nghĩa kết quả ứng dụng nên theo **stable operation ID**:

| Trạng thái | Ý nghĩa | Quy tắc tiếp |
|---|---|---|
| `CONFIRMED_APPLIED` | Server đã xác nhận mutation theo durability/consistency contract | Đánh dấu hoàn tất; không tự phát lại |
| `CONFIRMED_NOOP` | Điều kiện không match/duplicate an toàn theo hợp đồng | Phân loại business outcome hoặc replay |
| `PERMANENT_FAILURE` | Schema/permission/invalid operation không thể sửa bằng retry y hệt | Quarantine, sửa input/schema, thông báo |
| `TRANSIENT_FAILURE` | Có lỗi retryable được xác định; outcome tùy API | Retry có hạn mức sau khi xét idempotency |
| `UNKNOWN_OUTCOME` | Request có thể đã được áp dụng nhưng ACK mất | Reconcile/đọc theo business key trước khi retry không-idempotent |
| `NOT_ATTEMPTED` | Ordered bulk đã dừng trước thao tác này | Có thể thử sau khi xử lý lỗi trước, nếu dependency cho phép |

Đặc biệt, `NOT_ATTEMPTED` và `UNKNOWN_OUTCOME` khác hẳn nhau. Đơn A chưa được gửi có thể retry lần đầu; đơn B có thể đã được ghi và cần tránh tạo tác động thứ hai.

### 14.2. Lỗi per-operation khác lỗi toàn request

~~~mermaid
flowchart TD
    S["Gửi batch"]
    Q{"Có response\nđầy đủ từ server?"}
    R["Phân tích từng item\nsuccess/error/unprocessed"]
    X["Unknown request outcome\nreconcile theo operation ID"]
    T{"Có thao tác\ncần retry?"}
    B["Bounded retry + backoff"]
    P["Quarantine permanent failures"]
    DONE["Checkpoint các operations\nđã được xác minh"]
    S --> Q
    Q -->|"Có"| R --> T
    Q -->|"Không"| X --> T
    T -->|"Có"| B --> R
    T -->|"Không"| P --> DONE
~~~

Sơ đồ là protocol tổng quát, **không** bắt mọi kho hỗ trợ cùng cách lấy per-item result. Với Cassandra logged batch hoặc network timeout, có thể chỉ xác nhận được outcome sau khi đọc/truy vết dữ liệu hoặc checkpoint; với MongoDB BulkWriteException có thể có error indexes; với DynamoDB có `UnprocessedItems`; với search Bulk có `items[]`.

### 14.3. Error map phải giữ liên kết với dữ liệu nguồn

Một cấu trúc import hữu ích:

~~~java
public record BatchOperationRef(
        String batchId,
        String operationId,
        int originalRow,
        String tenantId,
        String entityId
) {}

public enum OperationDisposition {
    CONFIRMED_APPLIED,
    CONFIRMED_NOOP,
    PERMANENT_FAILURE,
    TRANSIENT_FAILURE,
    UNKNOWN_OUTCOME,
    NOT_ATTEMPTED
}

public record OperationOutcome(
        BatchOperationRef ref,
        OperationDisposition disposition,
        String reasonCode
) {}
~~~

Trong Java, nếu các `public` types ở mức top-level, tách ra các file Java riêng hoặc đặt nested trong class; đoạn này là **mô hình hợp đồng**. `reasonCode` nên là mã đã chuẩn hóa, **không** phải nguyên raw exception chứa PII/secrets. Không dùng `originalRow` một mình làm idempotency key nếu import có thể chạy lại từ đầu với thứ tự hàng thay đổi.

### 14.4. Bao nhiêu operations thực sự đã được áp dụng?

Với unordered MongoDB bulk có duplicate key:

- Error index chỉ ra operation thất bại đã được ghi nhận.
- Inserted/modified/upserted counts cung cấp tổng hợp.
- Có thể có operations hợp lệ không thay đổi dữ liệu (update filter không match) mà không phải exception.
- Có write concern errors hoặc timeout không có mapping từng item chính xác.

Vì thế không khẳng định **“batch có 100 operations và 2 errors nên chắc chắn 98 operations đã tạo dữ liệu”**. Phải phân biệt matched/modified/upserted, idempotent no-op và unknown outcomes.

## 15. Idempotency và retry: đúng một lần là trách nhiệm thiết kế

### 15.1. Năm kiểu thao tác có hành vi replay khác nhau

| Thao tác | Retry cùng payload | Nguy cơ |
|---|---|---|
| `SET key = stableValue` | Thường idempotent nếu không có writer mới chen vào | Stale write có thể ghi lùi |
| `INSERT unique business ID` | Retry có thể gặp duplicate; có thể coi là replay **sau khi xác minh** | Payload trùng ID nhưng khác nội dung |
| `UPSERT full snapshot revision N` | An toàn khi có guard từ source revision | Unconditional upsert có thể ghi đè revision N+1 |
| `INCR counter` hoặc `$inc` | Không idempotent | Một event replay có thể tăng hai lần |
| `APPEND/LPUSH event` | Không idempotent nếu không dedup | Danh sách/event bị chèn trùng |

“Idempotent” không chỉ là chạy hai lần mà không ném exception. Cần xét **tính đúng của trạng thái khi có concurrent writers và một retry muộn**. Một unconditional `SET status=PAID` dù lặp cùng giá trị vẫn có thể ghi lùi `SHIPPED` thành `PAID`.

### 15.2. Phân biệt event ID và aggregate revision

~~~json
{
  "eventId": "evt-a13",
  "tenantId": "t1",
  "aggregateId": "O-108",
  "sourceRevision": 51,
  "operation": "UPSERT",
  "status": "SHIPPED"
}
~~~

- **`eventId`** để nhận diện cùng một event được giao nhiều lần.
- **`aggregateId`** để đặt khóa document/partition.
- **`sourceRevision`** để phân xử phiên bản cũ/mới của **cùng aggregate**.
- **Operation type** để biết upsert/delete/delta, vì mỗi loại có retry semantics khác.

Đối với full-state snapshots, consumer có thể skip revision cũ sau khi xem revision đã áp dụng. Đối với delta như `IncrementViewCount`, việc bỏ qua các revisions trung gian có thể gây mất dữ liệu; cần xử lý đủ event sequence và dedup event IDs.

### 15.3. Một kịch bản unknown outcome

~~~mermaid
sequenceDiagram
    participant J as Java importer
    participant DB as NoSQL store
    J->>DB: Apply batch rows 1..100
    DB-->>DB: Commit một số rows
    Note over DB,J: Response bị mất do mạng
    J->>J: Outcome chưa rõ
    J->>DB: Reconcile theo stable IDs + versions
    DB-->>J: Current state
    J->>DB: Chỉ retry những thao tác an toàn/còn thiếu
~~~

Không bật retry vô hạn với lỗi timeout, nhất là khi trong batch có increment, set membership hoặc external side effects. Nếu có **request ID/ledger** lưu trong cùng atomic scope với mutation, có thể phân biệt một attempt trước đã được áp dụng.

### 15.4. Khi nào duplicate key là thành công?

Ví dụ import event `evt-a13` vào collection có unique index trên `eventId`:

- Nếu key đã có và payload fingerprint **giống** event hiện tại → duplicate có thể là replay, đánh dấu idempotent success.
- Nếu key đã có nhưng payload **khác** → integrity conflict, cần quarantine và điều tra producer.
- Nếu key trùng vì dữ liệu người dùng khác chủ thể → conflict/vi phạm uniqueness, **không** tự coi là thành công.

Không bắt mọi MongoDB error code 11000 rồi đánh dấu `SUCCESS`. Unique constraint nào đang bị vi phạm và bản ghi hiện có có cùng nghĩa nghiệp vụ hay không mới quyết định.

### 15.5. Retry budget và exponential backoff có jitter

Một policy tham khảo:

~~~text
maxAttempts = 5
deadline = end-to-end request/job budget
backoff = min(cap, base * 2^attempt)
jitter = random(0, backoff)

Retry only:
    known retryable outcomes
    + idempotent/guarded operations

Stop:
    permanent validation errors
    integrity conflicts
    expired deadline
    interrupted/cancelled work
~~~

Các con số chỉ minh họa. Một SDK có retry policy riêng nên tổng số attempts ở application và driver có thể nhân lên ngoài dự kiến. Nên giám sát tổng attempts/thao tác và áp dụng deadline xuyên suốt.

## 16. Phân nhóm theo aggregate: giữ thứ tự cục bộ, tận dụng song song toàn cục

### 16.1. Không cần tuần tự hóa cả thế giới

Giả sử các mutations:

~~~text
Order O-108: rev 41 -> 42 -> 43  (phụ thuộc)
Order O-109: rev 11 -> 12       (phụ thuộc)
Order O-110: rev 3              (độc lập)
~~~

Có thể xử lý **tuần tự từng order**, đồng thời xử lý nhiều orders trên các workers khác nhau. Đó là **per-key ordering + cross-key concurrency**, thường hiệu quả hơn một hàng đợi toàn cục.

~~~mermaid
flowchart TD
    IN["Incoming mutations"]
    P["Validate + group by entity key"]
    A["Worker slot A\nO-108 rev41→42→43"]
    B["Worker slot B\nO-109 rev11→12"]
    C["Worker slot C\nO-110 rev3"]
    STORE["Data store\nversion checks"]
    IN --> P
    P --> A --> STORE
    P --> B --> STORE
    P --> C --> STORE
~~~

Điều kiện:

- **Định danh aggregate** phải có tenant/domain để không gộp nhầm các orders ở hai tenants.
- Trong **mỗi group**, sắp theo source revision nếu phù hợp event semantics.
- Không giả định việc chia nhóm ở một batch đủ ngăn race giữa **nhiều process hoặc batches**; kho vẫn cần version/condition guard.
- Không gom vô hạn event vào memory khi một aggregate bị quá nóng.

### 16.2. Java 17: planner cho batch đầu vào đã giới hạn

Code minh họa sử dụng một sink có trách nhiệm áp dụng mutation theo version. Nó cố ý **không gọi một API DB cụ thể** vì MongoDB, Cassandra và Redis khác transaction/ordering semantics.

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class PerAggregateBatchPlanner {
    public record EntityKey(String tenantId, String entityId) {}

    public record Mutation(
            String tenantId,
            String entityId,
            long revision,
            String status
    ) {}

    @FunctionalInterface
    public interface VersionedSink {
        void apply(Mutation mutation) throws Exception;
    }

    public static void execute(
            List<Mutation> input,
            VersionedSink sink
    ) throws Exception {
        // Chỉ minh họa input đã bounded và được validate.
        if (input.size() > 2_000) {
            throw new IllegalArgumentException(
                    "Too many mutations for one planner batch");
        }

        Map<EntityKey, List<Mutation>> groups =
                new HashMap<>();
        for (Mutation mutation : input) {
            EntityKey key = new EntityKey(
                    mutation.tenantId(), mutation.entityId());
            groups.computeIfAbsent(
                    key, k -> new ArrayList<>())
                    .add(mutation);
        }

        ExecutorService pool =
                Executors.newFixedThreadPool(8);
        try {
            List<Callable<Void>> jobs =
                    new ArrayList<>();
            for (List<Mutation> items : groups.values()) {
                items.sort(Comparator.comparingLong(
                        Mutation::revision));
                jobs.add(() -> {
                    for (Mutation mutation : items) {
                        sink.apply(mutation);
                    }
                    return null;
                });
            }

            List<Future<Void>> results = pool.invokeAll(jobs);
            for (Future<Void> result : results) {
                result.get(); // Propagate failures.
            }
        } finally {
            pool.shutdown();
        }
    }
}
~~~

**Phạm vi và hạn chế:**

1. `VersionedSink` phải thực hiện **source revision guard / idempotency** trong kho. Planner chỉ sắp xếp **trong một lời gọi**, không bảo vệ khi tiến trình khác ghi cùng aggregate.
2. `invokeAll` tạo jobs cho số groups có thể lớn; code đặt giới hạn 2.000 mutations để minh họa. Production dùng bounded queue, backpressure và worker lifecycle ở application scope, không tạo pool mới cho mỗi HTTP request.
3. `result.get()` có thể ném `ExecutionException` nhưng các jobs khác có thể **đã ghi thành công**; không được báo cả batch rollback.
4. Sắp theo revision phù hợp **snapshot/state events**; với các delta events, gaps hoặc business transitions có thứ tự khác nhau, phải kiểm tra đầy đủ sequence và preconditions.
5. Nếu duplicate revision có payload khác, cần integrity check; sắp xếp không giải quyết data conflict.
6. Nếu thread bị interrupt/cancel, application cần chiến lược đóng/cancel jobs và reconcile kết quả đã chạy; ví dụ chỉ trình bày ý tưởng planner.

### 16.3. Có nên gom mọi updates của cùng key thành một operation?

Với full snapshots:

~~~text
O-108 rev41 = PENDING
O-108 rev42 = PAID
O-108 rev43 = SHIPPED
~~~

Nếu chỉ cần **current search projection**, có thể coalesce thành rev43 trước khi ghi (với điều kiện snapshot 43 chứa toàn bộ thông tin cần). Nhưng nếu mỗi event mang **side effect cần ghi vào ledger**, bỏ rev41/rev42 sẽ sai. **Coalescing là quyết định theo semantics event**, không phải tối ưu batch áp dụng cho mọi loại dữ liệu.

## 17. Batch/chunk sizing và backpressure

### 17.1. Một batch quá nhỏ hay quá lớn đều gây vấn đề

| Kích cỡ | Ưu điểm | Rủi ro |
|---|---|---|
| Rất nhỏ (1–5) | Dễ retry, ít memory, latency từng operation thấp | Nhiều round trips, overhead cao |
| Vừa (vài chục–vài trăm) | Cân bằng throughput và lỗi từng phần | Cần tune theo item size, driver và SLO |
| Rất lớn (hàng nghìn/hàng chục nghìn) | Giảm overhead trong vài workload | Memory, server batch limits, hot shards, long latency, retry amplification |

Không có một `batchSize=500` đúng cho MongoDB, Cassandra, Redis, DynamoDB và Elasticsearch. DynamoDB `BatchWriteItem` đã có giới hạn 25 requests, trong khi MongoDB driver có cách tự split, Neo4j query có memory/transaction impact khác và Cassandra khuyến cáo tránh cross-partition batches lớn.

### 17.2. Byte size quan trọng hơn chỉ đếm rows

~~~text
Batch A: 100 documents × 0,5 KB ≈ 50 KB
Batch B: 100 documents × 250 KB ≈ 25 MB
~~~

Cùng 100 operations nhưng khác nhau hàng trăm lần về bytes, network, serialization, memory và timeouts. Một bulk request giới hạn **bytes và operations**; nếu một item riêng lẻ vượt giới hạn của kho, giảm chunk size không làm item đó hợp lệ.

### 17.3. Adaptive chunk size phải có giới hạn

Một chiến lược:

~~~text
start target = 100 operations / bounded bytes
if stable successes and low latency:
    increase cautiously up to configured max
if 429/throttling, p99 spike, memory pressure:
    decrease and back off
never exceed:
    documented API limits
    max request bytes
    per-key concurrency budget
    end-to-end deadline
~~~

Tăng chunk size chỉ khi đã phân biệt **throttling do capacity** với **schema error**. Một record sai mapping không thể được sửa bằng cách giảm kích thước batch rồi retry vô hạn.

### 17.4. Backpressure nên nằm ở producer và consumer

~~~mermaid
flowchart LR
    P["Producer\noutbox/file/Kafka"]
    Q["Bounded queue\nmax N items + max bytes"]
    W["Workers\nfixed concurrency"]
    D["Database\ncapacity/throttling"]
    C["Checkpoint/ack\nper operation"]
    P --> Q --> W --> D --> C
    D -.->|"429/timeout feedback"| W
    W -.->|"slow down"| Q
~~~

Nếu producer sinh 50.000 events/s nhưng kho chỉ xử lý 20.000/s, **không** dùng queue vô hạn để “chờ kho nhanh trở lại”. Phải giới hạn backlog/memory, điều chỉnh throughput, bền vững hóa message hoặc đặt policy shed/degrade có chủ đích.

### 17.5. Fairness giữa tenants và key groups

Một tenant rất lớn có thể chiếm hết workers; một key nóng có thể tạo contention/lock. Có thể áp:

- Concurrency budget theo tenant/operation class.
- Per-key in-flight limit cho các nguồn có ordering.
- Cơ chế worker queue công bằng (weighted fair scheduling).
- Batching theo shard/partition khi access pattern phù hợp.
- Metrics về queue age và starvation theo bucket, không dùng tenant ID nhạy cảm làm tag cardinality vô hạn.

Không ép mọi writes của một tenant vào một partition để giữ thứ tự khi lượng dữ liệu không giới hạn; thay vào đó xác định **aggregate nhỏ nhất thực sự cần ordering**.

## 18. Ranh giới giao dịch khi batch trải qua nhiều kho

### 18.1. Một lệnh MongoDB không điều phối Redis hay Neo4j

Giả sử import order làm:

~~~text
1. MongoDB: ghi Order O-108
2. Redis: invalidate cached order
3. Neo4j: MERGE node và relationship Order -> Customer
4. Search index: cập nhật document để tìm kiếm
~~~

Không có cờ `ordered=true` của MongoDB bảo đảm cả bốn bước là một distributed transaction. Một kịch bản:

~~~text
MongoDB: COMMITTED
Redis: cache invalidated
Neo4j: unavailable
Search: not updated
~~~

Với mô hình projection/eventual consistency, đây có thể là một trạng thái **tạm thời** hợp lệ nếu có workflow ghi nhận, replay và kiểm tra độ trễ; không được báo “toàn bộ đã thành công” chỉ vì MongoDB bulk trả acknowledgement.

### 18.2. Outbox và các consumers độc lập

~~~mermaid
flowchart LR
    API["Java Domain API"]
    DB[("MongoDB\nOrder + Outbox")]
    BUS["Durable event log\nOrderRevision"]
    RD["Redis cache consumer"]
    GR["Neo4j graph consumer"]
    SR["Search index consumer"]
    API -->|"Atomic source write + outbox"| DB
    DB --> BUS
    BUS --> RD
    BUS --> GR
    BUS --> SR
~~~

Mỗi consumer:

1. Nhận event có stable `eventId`, `aggregateId` và `sourceRevision`.
2. Áp dụng thay đổi theo khả năng của kho (batch, conditional update, transaction).
3. Xác minh kết quả hoặc ghi lỗi/quarantine.
4. Chỉ checkpoint event khi đã hoàn tất theo policy.
5. Chấp nhận replay do crash giữa write và checkpoint.

Điều phối có thể gom nhiều events thành một batch để giảm round trips, nhưng không được **xóa mất ranh giới xác nhận từng event**.

### 18.3. Một transactional outbox không tự có global ordering

Đơn O-108 rev 41 và O-109 rev 7 có thể ở hai log partitions khác nhau; không cần định nghĩa thứ tự toàn cầu giữa chúng. Ngược lại, với O-108 rev 41 rồi 42, nếu workflow cần replay đúng sequence thì:

- Nguồn phải phát hành revision có trật tự/kiểm soát cạnh tranh.
- Partition/queue routing phải hỗ trợ ordering theo aggregate khi cần.
- Consumer phải giữ version guard vì retries/parallel workers vẫn có thể làm completion đảo thứ tự.
- Delta events phải giải quyết gaps; full-state snapshots có thể coalesce khi hợp đồng cho phép.

Đừng dùng một kho duy nhất để “thực hiện theo thứ tự toàn cục” cho mọi entities rồi gây nút thắt mà nghiệp vụ không yêu cầu.

### 18.4. Saga/compensation có thay được atomicity không?

Với nghiệp vụ nhiều dịch vụ không hỗ trợ atomic transaction chung, saga có thể:

~~~text
Reserve inventory (idempotent command)
  -> Create payment intent
  -> Mark order RESERVED

If payment fails:
  -> Release inventory (compensation)
~~~

Compensation không phải phép hoàn tác thời gian: người dùng có thể đã thấy trạng thái trung gian, message có thể bị replay, thao tác release cũng có thể lỗi. Cần IDs, trạng thái, retry, timeouts và reconciliation cho từng bước. Batch ordered chỉ là một phương tiện chuyển nhiều writes, không thay được business saga.

## 19. Write concern, consistency và transaction: quyết định độc lập

### 19.1. Khi nào có thể coi operation là đã được ghi?

Mỗi kho có API/consistency contract riêng:

| Kho | Cần hiểu khi nhận phản hồi |
|---|---|
| MongoDB | `WriteConcern`: mức acknowledgement và durability/replication; tùy read concern khi đọc xác nhận |
| Redis | Command reply và persistence/replication policy; không đồng nghĩa đã bền vững trên mọi replica |
| Cassandra | Chọn consistency level cho write/read; coordinator timeout có thể xảy ra sau khi một số replicas đã nhận |
| Neo4j | Transaction commit và bookmarks khi cần đọc theo causal dependency |
| DynamoDB | Write response, conditional success, eventual GSI propagation; strong read có phạm vi hỗ trợ |
| Search store | Bulk item result, refresh visibility và replication/durability policy của engine |

Chỉ số `CONFIRMED_APPLIED` phải được định nghĩa theo **mức đảm bảo thực sự đã yêu cầu**. Một Redis `SET` reply `OK` không tự tương đương với MongoDB majority acknowledged write, hay Neo4j managed transaction commit.

### 19.2. Readback cũng cần nhất quán đủ mạnh

Khi một batch timeout, đội có thể quyết định đọc lại để biết rows nào tồn tại. Nhưng:

- MongoDB đọc qua secondary với read preference/concern không phù hợp có thể thấy dữ liệu trễ.
- Cassandra read CL thấp có thể không quan sát một vài replicas đã nhận write, hoặc thấy dữ liệu theo reconciliation semantics.
- DynamoDB đọc GSI ngay có thể thiếu item dù base table đã ghi thành công.
- Search query có thể chưa refresh, trong khi realtime get có semantics khác.

Do đó **reconciliation read phải dùng nguồn và consistency mode phù hợp**, không lấy một query rỗng ở projection eventually consistent làm bằng chứng lệnh đã rollback.

### 19.3. Atomicity scope phải được viết rõ

~~~text
Atomic item:
    một document hoặc một item được cập nhật có điều kiện.

Atomic transaction:
    một nhóm thao tác trong một transaction được kho hỗ trợ.

Batch request:
    nhiều thao tác vận chuyển/thực hiện bằng một lời gọi API,
    có thể partial success.

Cross-store workflow:
    nhiều bước eventual, outbox/saga/reconciliation.
~~~

Đặt một nhãn `batchId` chung không nâng batch request thành transaction. Nếu audit yêu cầu tất cả thay đổi xuất hiện như một quyết định duy nhất, phải xác định cơ chế commit/visibility phù hợp với mọi bên quan sát.

### 19.4. Bài toán trạng thái không match

Một conditional update:

~~~text
WHERE id=O-108 AND version=42
SET version=43, status=SHIPPED
~~~

Nếu phiên bản hiện tại đã là 43, lệnh có thể **không match**. Đây thường là một business outcome:

- Có thể là retry của cùng transition → kiểm tra payload/request ID.
- Có thể là một writer khác đã chuyển sang trạng thái hợp lệ khác → conflict.
- Có thể input dùng stale version → yêu cầu reload/đối soát.

Không tự retry bằng cách đọc version mới rồi nâng lên một đơn vị nếu điều kiện nghiệp vụ gốc đã hết đúng. Ordered/unordered không thay thế logic version transition.

## 20. Phân loại lỗi và chính sách xử lý không đồng nhất

### 20.1. Lỗi nào nên thử lại?

| Loại lỗi | Ví dụ | Hành động |
|---|---|---|
| Input không hợp lệ | Schema/type/required field thiếu | Quarantine, sửa producer; không retry y hệt |
| Unique/key conflict | Mongo duplicate key, DynamoDB condition failed | Kiểm tra duplicate thật hay replay, không retry mù |
| Data-version conflict | Search 409, CAS stale version | Re-read canonical/latest, phân xử theo revision |
| Throttling/overload | Redis resource pressure, Dynamo `UnprocessedItems`, search 429 | Backoff/jitter, giảm concurrency/batch size |
| Network timeout | Mất ACK sau khi server có thể đã ghi | UNKNOWN, reconcile trước khi replay không idempotent |
| Authentication/authorization | IAM/ACL/role sai | Fail/quarantine, sửa quyền; không retry vô hạn |
| Query/transaction too large | Vượt giới hạn bytes/ops/chunk | Chia nhỏ nếu semantics cho phép |
| Infrastructure failover | Leader/coordinator/primary chuyển | Retry đúng SDK policy và điều kiện idempotency |
| Cancellation | Client/job bị dừng | Stop, propagate interrupt, checkpoint những gì xác minh được |

### 20.2. Không dùng exception class làm business state hoàn chỉnh

Một bulk exception có thể chứa:

~~~text
write error ở row 17
write concern error
partial success count
network stack trace
~~~

Chỉ bắt `RuntimeException` rồi trả `FAILED_ALL` có thể dẫn tới mất những records đã ghi hoặc replay trùng. Ngược lại, chỉ đọc error row 17 rồi coi mọi rows khác đã ghi cũng sai khi có unknown outcomes.

Mỗi adapter phải chuyển response của **chính kho** về mô hình outcome được định nghĩa cẩn thận, có trường `UNKNOWN` khi thiếu chứng cứ.

### 20.3. Bulk retry không đồng nhất với HTTP retry

Với DynamoDB:

~~~text
HTTP request succeeds:
  UnprocessedItems = [A, B]
  -> retry ONLY A, B.
~~~

Với search Bulk:

~~~text
HTTP 200; body.items:
  A: 201 -> done
  B: 429 -> retry
  C: 400 mapping -> quarantine
~~~

Với MongoDB ordered bulk:

~~~text
Write error at op 2:
  op 0..1 may have been acknowledged;
  op 3..N not attempted in ordered command.
  -> resolve op 2, decide if/when to resume tail.
~~~

Với Cassandra batch timeout:

~~~text
No per-statement row-success list guaranteed.
  -> reconcile theo keys/revisions và consistency policy,
     không dựa vào một count kiểu Mongo.
~~~

Đừng áp dụng một generic loop “retry toàn danh sách đến khi không exception” cho mọi driver.

### 20.4. Đường lỗi phải có khả năng tiếp tục công việc sau restart

Với import dài hàng triệu records, trạng thái không thể chỉ nằm trong Java memory. Một bản checkpoint có thể ghi:

~~~json
{
  "jobId": "import-2026-11-29-03",
  "partition": 8,
  "inputCursor": "offset-201500",
  "lastDurableCheckpoint": "offset-201000",
  "schemaVersion": 3,
  "deadLetterCount": 12
}
~~~

**Chú ý:** `lastDurableCheckpoint` chỉ được nâng tới một vị trí mà mọi thao tác cần thiết trước đó đã hoàn thành/quarantine đúng policy. Nếu batch có các operations xử lý ngoài thứ tự, phải theo dõi **tập acked IDs hoặc contiguous ack frontier**, không commit cursor dựa trên operation hoàn tất có offset cao nhất.

Ví dụ offsets 100, 101, 102, 103: 100/101/103 đã hoàn tất nhưng 102 đang retry. Checkpoint an toàn theo contiguous prefix vẫn là 101 (hoặc cùng ý nghĩa “vị trí kế tiếp 102”), **không phải 103**. Nếu commit 103, crash có thể mất operation 102.

## 21. Benchmark: unordered có thực sự nhanh hơn ordered?

### 21.1. Định nghĩa câu hỏi đo trước

Giả sử nhóm kỹ thuật đang cân nhắc:

~~~text
MongoDB BulkWriteOptions.ordered(true)
    vs
MongoDB BulkWriteOptions.ordered(false)

Dataset:
    5 triệu documents, kích thước khác nhau
    4 tenants, một tenant chiếm 60% traffic
    2% duplicate key trong import

Workload:
    insert-only, update-only, mixed insert/update
    500/2.000/5.000 ops mỗi chunk (chỉ thử nếu phù hợp giới hạn)
    8/32/64 concurrent tasks

Metrics:
    ops/s confirmed
    p95/p99 batch latency
    retries, errors, throttle, CPU, RAM, I/O
    durability/read-after-write correctness
~~~

Đây là **kịch bản thử nghiệm đề xuất**, không phải kết quả hiệu năng hay khuyến nghị dùng chunk 5.000 cho mọi hệ. Bắt đầu bằng tải an toàn trong staging, điều chỉnh theo giới hạn request/bytes của server, network và tài nguyên.

### 21.2. Những biến phải giữ tương đương

Khi so:

1. Cùng số lượng documents, sizes, key distribution, unique indexes và validation.
2. Cùng write concern/read concern, cùng driver version, topology và connection pool.
3. Cùng retry budget và cách tính successful operations.
4. Cùng tỷ lệ errors/duplicates (hoặc thử riêng case không lỗi).
5. Cùng cơ chế query/transaction nếu workflow thật sử dụng.
6. Cùng loại client host/zone/network, đo thời gian end-to-end ở Java.
7. Cùng cách xử lý partial outcomes và data reconciliation, không “bỏ qua lỗi” cho một ứng viên.

Nếu đổi từ ordered sang unordered rồi đồng thời giảm write concern, tăng số connections và bỏ kiểm tra lỗi, benchmark **không chứng minh** việc unordered là nguồn cải thiện.

### 21.3. Bảng kết quả minh họa giả định

| Chế độ | Ops/s confirmed | p95 batch | Duplicate errors | Unknown outcomes |
|---|---:|---:|---:|---:|
| Ordered, batch 250 | 8.000 | 180 ms | 2% operations | 0,1% attempts |
| Unordered, batch 250 | 11.500 | 155 ms | 2% operations | 0,1% attempts |
| Unordered, batch 2.000 | 10.900 | 710 ms | 2% operations | 0,5% attempts |

**Tất cả số liệu trong bảng là giả định để luyện diễn giải**, không có nghĩa MongoDB luôn nhanh hơn 43,75% khi dùng unordered. Ở batch 2.000, throughput có thể giảm vì memory/latency/retries dù giảm round trips. Đánh giá bằng công việc **được xác nhận hoàn thành đúng** trên mỗi giây, không chỉ số requests gửi đi.

### 21.4. Cẩn trọng với coordinated omission

Một công cụ benchmark có 20 threads, mỗi thread chỉ gửi request mới khi request cũ xong sẽ tự giảm tốc độ phát request khi DB chậm, có thể làm p99 trông đẹp hơn tải production thực. Nên đo theo arrival rate/queue wait phù hợp, phân biệt:

~~~text
request accepted at API
time waiting in queue
time waiting for connection
time in database
time mapping error/result
time until offset/checkpoint committed
~~~

Nếu phần lớn thời gian nằm ở queue/serialization, thay đổi `ordered` có thể không giải quyết nút thắt.

### 21.5. Ước lượng retry amplification

Giả sử 1.000 operations được thử, 10% phải gửi lại, trong đó 20 attempts có unknown outcome:

~~~text
Total operation attempts >= 1.000 + 100

Useful throughput =
  số operation IDs được confirmed thành công / thời gian

Attempt throughput =
  số attempts (gồm retries) / thời gian
~~~

Hai chỉ số khác nhau; chỉ số attempts/s cao có thể che việc hệ đang “quay vòng retry” mà không tiến triển. Một worker không giới hạn attempts có thể gây overload dây chuyền dù mỗi request riêng lẻ ngắn.

## 22. Kiểm thử khả năng thực thi và kết quả từng phần

### 22.1. Ma trận kiểm thử theo kho

| Kho / trường hợp | Cách tạo | Điều cần xác minh |
|---|---|---|
| Mongo ordered duplicate | Insert A, B, duplicate A, C | Dừng tại write error; C chưa thử; A/B không rollback |
| Mongo unordered duplicate | Cùng input ở test fixture sạch | C được thử khi phù hợp, duplicate được báo theo index |
| Mongo partial update no match | Filter version sai | Không phải write error; matched count khác yêu cầu nghiệp vụ |
| Mongo unknown outcome | Mất ACK sau khi một số ops đã ghi | Reconcile theo IDs/versions, không replay không an toàn |
| Mongo sharded independent keys | Inputs phân bố nhiều shards | So throughput/partial error, không khẳng định order ngoài contract |
| Redis pipeline one command error | `SET`, `INCR` sai type, `SET` | Error một future không rollback các futures khác |
| Redis MULTI runtime error | Một command bị WRONGTYPE khi EXEC | Commands trước đã áp dụng, không có rollback truyền thống |
| Redis WATCH conflict | Hai clients sửa cùng watched key | Transaction của một client không được apply; retry có guard |
| Redis Cluster cross-slot | Multi-key operation khác slots | Phân loại lỗi/routing; không coi pipeline là multi-key tx |
| Cassandra same-partition unlogged | Hai rows khác clustering keys | Ghi đúng rows, không dùng statement order làm thứ tự lịch sử |
| Cassandra logged multi-partition | Coordinator fail/timeout | Reconcile eventual completion, không hứa multi-partition isolation |
| Cassandra counter replay | Retry cùng increment sau ACK mất | Phát hiện nguy cơ double count, không tự retry mù |
| Neo4j `UNWIND` duplicate key | Hai rows cùng order ID | Không dựa vào vị trí row để xác định trạng thái cuối |
| Neo4j managed transaction retry | Inject retryable error | Callback không gửi side effects ngoài Neo4j |
| Neo4j chunked transactions | Fail chunk thứ ba | Hai chunks đầu có thể đã commit; restart/replay đúng |
| Dynamo BatchWrite throttled | Một số items Unprocessed | Chỉ retry UnprocessedItems, backoff/jitter |
| Dynamo BatchGet ordering | Xin IDs A,B,C, trả C,A | Ghép theo primary keys, không theo vị trí response |
| Dynamo unconditional Put stale | Upsert rev 41 sau rev 42 | Không dùng BatchWrite cho workflow cần guard phiên bản |
| Search Bulk mixed response | Một success, một 429, một 400 | Xử lý item statuses dù HTTP response 200 |
| Search Bulk version conflict | Rev mới đến trước rev cũ | Không ghi lùi source revision |
| All stores timeout | Disconnect sau server commit | UNKNOWN xử lý đúng, không báo failed-all |

### 22.2. Kiểm tra các invariants thay vì chỉ status codes

Một test có ý nghĩa:

~~~text
Invariant #1:
  no two order docs share a tenant+business ID.

Invariant #2:
  sourceRevision của projection không đi lùi.

Invariant #3:
  một eventId không đóng góp counter hai lần.

Invariant #4:
  unauthorized tenant không đọc/ghi batch của tenant khác.

Invariant #5:
  một operation được checkpoint chỉ sau khi
  outcome đã được xác nhận hoặc xử lý vĩnh viễn.
~~~

Đo outcome ở **trạng thái cuối/quan sát được** sau khi workload ngừng, không chỉ assert rằng Java method không ném exception.

### 22.3. Test sau crash cần dữ liệu tồn tại qua restart

~~~text
Given:
  Batch rows 1..100 với operation IDs cố định

When:
  Server nhận writes; Java worker bị kill
  trước khi checkpoint offset
  Worker restart và replay cùng batch

Then:
  Không mất các rows chưa apply
  Không nhân đôi side effects
  Checkpoint chỉ tiến qua contiguous confirmed prefix
  Bad records được quarantine, không vô hạn retries
~~~

Một test chỉ gọi cùng method hai lần trong cùng Java process chưa thể chứng minh recovery an toàn sau mất ACK/crash.

## 23. Unit test cho phân loại replay theo revision

### 23.1. Hàm thuần dùng chung cho cả ordered và unordered consumers

~~~java
public final class MutationRevisionPolicy {
    public enum Decision {
        APPLY_NEWER,
        DUPLICATE_IDENTICAL,
        SKIP_STALE,
        INTEGRITY_CONFLICT
    }

    public static Decision evaluate(
            long appliedRevision,
            String appliedFingerprint,
            long incomingRevision,
            String incomingFingerprint
    ) {
        if (appliedRevision < 0 || incomingRevision <= 0) {
            throw new IllegalArgumentException(
                    "Invalid source revision");
        }
        if (incomingRevision > appliedRevision) {
            return Decision.APPLY_NEWER;
        }
        if (incomingRevision < appliedRevision) {
            return Decision.SKIP_STALE;
        }
        return java.util.Objects.equals(
                appliedFingerprint, incomingFingerprint)
                ? Decision.DUPLICATE_IDENTICAL
                : Decision.INTEGRITY_CONFLICT;
    }
}
~~~

### 23.2. JUnit 5 kiểm tra ba tình huống

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

public class MutationRevisionPolicyTest {
    @Test
    void newerSnapshotMayApply() {
        assertEquals(
                MutationRevisionPolicy.Decision.APPLY_NEWER,
                MutationRevisionPolicy.evaluate(
                        41, "old", 42, "new"));
    }

    @Test
    void oldSnapshotMustNotOverwriteNewer() {
        assertEquals(
                MutationRevisionPolicy.Decision.SKIP_STALE,
                MutationRevisionPolicy.evaluate(
                        42, "new", 41, "old"));
    }

    @Test
    void duplicateRequiresSamePayloadFingerprint() {
        assertEquals(
                MutationRevisionPolicy.Decision.DUPLICATE_IDENTICAL,
                MutationRevisionPolicy.evaluate(
                        42, "same", 42, "same"));
        assertEquals(
                MutationRevisionPolicy.Decision.INTEGRITY_CONFLICT,
                MutationRevisionPolicy.evaluate(
                        42, "same", 42, "different"));
    }
}
~~~

**Hạn chế:** Đây chỉ là unit test của *quy tắc quyết định*. Nó không đảm bảo atomicity khi hai Java workers đồng thời đọc `appliedRevision=41` rồi đều muốn ghi. Adapter phải đưa guard vào đúng operation/server transaction được kho hỗ trợ, hoặc bảo đảm một writer duy nhất với recovery contract phù hợp. Với delta events, snapshot revision policy chưa đủ.

### 23.3. Integration test phải thử việc đổi thứ tự thực tế

Không nên chỉ mock một method `bulkWrite(ordered(false))` rồi assert đúng option. Test integration phải:

1. Dùng dữ liệu có ràng buộc unique/conditional write thật.
2. Chạy độc lập ordered và unordered trên fixtures sạch.
3. Nạp lỗi ở vị trí đầu/giữa/cuối.
4. Chạy nhiều batches và workers đồng thời trên cùng aggregate.
5. Xác minh response/errors và trạng thái cuối theo business ID.
6. Tạo network failure sau khi server đã áp dụng một phần nếu môi trường thử có khả năng.
7. Kiểm tra cache/search projections khi event replay sau crash.

**Không dùng tốc độ test trên một máy dev làm bằng chứng throughput production**. Topology, write concern, CL, shard distribution, disk và network ảnh hưởng mạnh đến kết quả.

## 24. Runbook sự cố: import báo lỗi giữa chừng

### 24.1. Triệu chứng

~~~text
Job: import-customers-2026-11-29-03
Input: 10.000 rows
Batch mode: unordered MongoDB bulk
App log:
    "failed at row 341"
    "network timeout at chunk 4"
    "retry scheduled"

Operator hỏi:
    Đã import bao nhiêu khách hàng?
    Có khách nào bị trùng?
    Có thể chạy lại job không?
~~~

Nếu chỉ nhìn `failed at row 341`, không thể trả lời ba câu hỏi. Một chunk có thể đã áp dụng nhiều operations rồi mới mất ACK. Chạy lại toàn job bằng insert không có idempotency có thể tạo duplicate errors hoặc bản ghi trùng tùy unique constraints.

### 24.2. Các bước điều tra

1. **Dừng tăng tải**: tạm dừng producer hoặc giảm concurrency nếu đang có retry storm.
2. **Ghi lại định danh**: job ID, chunk ID, operation IDs, index mapping, write concern và thời gian xảy ra lỗi.
3. **Phân loại server result**: nếu có `MongoBulkWriteException`, đọc write errors, error indexes, partial counts và write concern errors; phân biệt với timeout hoàn toàn.
4. **Kiểm tra checkpoint**: offset cao nhất **liên tiếp** đã xác minh, không dùng maximum processed offset.
5. **Đọc dữ liệu nguồn/đích theo stable business IDs**, với consistency đủ mạnh để reconcile.
6. **Phân loại**: đã áp dụng, duplicate identical, conflict, chưa áp dụng, unknown, permanent schema failures.
7. **Tái xử lý có chọn lọc**: retry các operations an toàn, giữ nguyên request/event IDs và version.
8. **Quarantine bad records**: thông báo row/source key, không ghi raw PII vào logs.
9. **Đối soát cuối**: so số records unique, revisions, totals và lỗi còn tồn tại với input contract.
10. **Khôi phục bình thường**: mở lại producer ở mức concurrency có kiểm soát và theo dõi error/lag.

### 24.3. Những hành động nguy hiểm

Tránh:

~~~text
DELETE toàn collection rồi import lại vì một chunk lỗi.
Retry toàn bộ batch có INCR/counter không-idempotent.
Thay ordered=true bằng unordered=false rồi coi lỗi hết.
Thêm sleep 10 giây và gọi tất cả batch là thành công.
Bỏ qua 409/duplicate key mà không xem payload hiện có.
Checkpoint offset cao hơn dù có event thấp hơn chưa apply.
Tăng 10 lần số workers khi DB đang throttling.
~~~

Một runbook đúng phải **bảo toàn trạng thái đã thành công** và ngăn các thao tác khác viết chồng một cách mất kiểm soát.

### 24.4. Sau sự cố: đánh giá root cause bằng số liệu

| Câu hỏi | Nguồn bằng chứng |
|---|---|
| Lỗi đầu tiên ở client hay server? | Driver/server logs, correlation ID, error code |
| Bị giới hạn CPU/IO/pool hay hot key? | Metrics latency, queue age, server resource |
| Có data skew theo tenant/key không? | Key distribution theo bucket được phép |
| Có retry amplification không? | Attempts/operation IDs, retry reason |
| Có write concern/consistency yếu hơn yêu cầu? | Client config và readback consistency |
| Thao tác nào không idempotent? | Operation types, event IDs, state transitions |
| Có mất events vì commit checkpoint sai? | Offset frontier, DLQ, source outbox |
| Chọn ordered/unordered có phù hợp? | Dependency graph, benchmark và lỗi thực |

Không dùng `p95` hoặc log lỗi riêng lẻ để khẳng định đã tìm ra nguyên nhân: cần kết hợp các bằng chứng trên.

## 25. Sáu tình huống chọn kiểu thực thi

### 25.1. Case A — Nạp 500.000 khách hàng độc lập

**Yêu cầu:** mỗi customer có `(tenantId,externalId)` duy nhất. Một số rows có thể trùng do file nguồn. Import được phép hoàn tất phần hợp lệ và xuất báo cáo rows lỗi.

**Phương án:** MongoDB unordered bulk theo chunks giới hạn, unique index, stable IDs, ánh xạ error index → original row; retry only unknown/retryable operations có reconcile.

**Vì sao:** Không cần người thứ 1 tồn tại trước người thứ 2; duplicate key một row không nên chặn tất cả rows hợp lệ.

**Không được quên:** Unordered không sửa input validation, không tạo transaction; phải kiểm tra write concern và mọi permanent errors.

### 25.2. Case B — Chuyển đơn qua các trạng thái

**Yêu cầu:** `NEW → PAID → SHIPPED` với xác nhận thanh toán và hàng tồn kho.

**Phương án:** State transitions bằng điều kiện status/version ở nơi có thẩm quyền; chỉ thực hiện bước tiếp sau khi điều kiện trước được xác nhận. Nếu nhiều documents phải atomic, dùng transaction theo khả năng kho hoặc saga/outbox.

**Vì sao:** Ordered bulk của MongoDB chỉ xác định thứ tự thao tác đã gửi, không tự bảo đảm update thứ nhất matched hoặc transaction nhiều dịch vụ. Unordered còn không bảo đảm thứ tự state writes.

### 25.3. Case C — Ghi 20.000 điểm telemetry mỗi giây

**Yêu cầu:** lưu time-series theo device/time, các điểm độc lập, cần chống duplicates và duy trì time ordering khi đọc.

**Phương án:** Trong Cassandra, partition/bucket theo device/time; sử dụng writes có concurrency giới hạn, có thể unlogged batch cho **cùng partition** khi hợp lý, không logged batch lớn trải nhiều partitions chỉ để “tăng tốc”.

**Vì sao:** Thứ tự đọc được xác định bằng clustering key, không phải thứ tự gửi statements; at-least-once ingestion cần stable event IDs/duplicate policy.

### 25.4. Case D — Cập nhật Redis cache cho 1.000 IDs

**Yêu cầu:** cache keys độc lập, chấp nhận từng key được cập nhật khác thời điểm.

**Phương án:** Redis pipeline/bounded asynchronous commands với kết quả từng future và TTL/invalidations phù hợp.

**Vì sao:** Giảm round-trips; không cần transaction/ordered flag. Nếu một key bị lỗi, các key khác không nên tự rollback.

**Chú ý:** Nếu 1.000 keys thực sự là một invariant cần atomic update, pipeline **không** đáp ứng; Redis transaction/script chỉ phù hợp trong giới hạn một server/slot và semantics được hỗ trợ.

### 25.5. Case E — Nạp 10.000 quan hệ Neo4j

**Yêu cầu:** tạo edges độc lập giữa nodes đã có, có uniqueness/tenant policy.

**Phương án:** Batch `UNWIND` ở kích thước phù hợp, `MERGE` và constraints; dùng managed transaction theo chunk khi cần atomicity từng chunk, hoặc chunked transactions khi chấp nhận partial commits.

**Vì sao:** Neo4j không có MongoDB ordered flag; `UNWIND` không hứa row order. Nếu tạo quan hệ phụ thuộc một node chưa được tạo, chia rõ pha tạo nodes và pha tạo edges, kiểm tra kết quả pha trước.

### 25.6. Case F — Đồng bộ search index từ MongoDB outbox

**Yêu cầu:** mỗi document tìm kiếm phản ánh revision mới nhất, event có thể đến lặp/sai thứ tự.

**Phương án:** Search Bulk cho nhiều documents, xử lý item results; source revision guard và checkpoint theo event. Coalesce full snapshots theo document nếu nghiệp vụ cho phép.

**Vì sao:** Bulk không tạo thứ tự toàn cục giữa concurrent requests; một bulk cũ hoàn tất sau bulk mới có thể ghi lùi nếu không có arbitration. HTTP 200 của Bulk không chứng minh tất cả actions đã thành công.

## 26. Những anti-pattern cần tránh

| Anti-pattern | Hậu quả | Thay thế |
|---|---|---|
| Đồng nhất ordered với transaction | Partial writes bị coi đã rollback | Tách order semantics và transaction scope |
| Dùng unordered cho hai updates cùng document có dependency | Trạng thái cuối không xác định | Conditional update/version hoặc phases |
| Dùng ordered nhưng không kiểm tra matched count | Bước sau chạy khi bước trước không match | Xác minh business preconditions, không chỉ write errors |
| Dùng batch để né unique constraint | Duplicate dưới concurrency | Business key + unique/conditional guard |
| Retry toàn batch khi một row sai schema | Hot loop, tốn tài nguyên | Per-item errors, quarantine và selective retry |
| Retry `$inc`/`INCR` sau timeout không có dedup | Counter tăng hai lần | Event ID ledger/conditional workflow |
| Dùng Cassandra logged batch cho hàng trăm partitions | Coordinator/batch log overload | Writes độc lập bounded hoặc thiết kế lại partition |
| Coi CQL `BATCH` là thứ tự statements | Last-wins behavior sai | Clustering keys và source revision |
| Coi Redis pipeline là atomic | Partial state giữa commands | `MULTI/EXEC`/script hoặc workflow phù hợp |
| Coi Redis `MULTI/EXEC` có rollback khi command runtime lỗi | Trạng thái không như kỳ vọng | Validate types/invariants, error handling |
| Coi `UNWIND` giữ nguyên input order | Không dự đoán được row side effects | Version guard/transaction và query order đúng |
| Gửi `CALL ... IN TRANSACTIONS` trong managed transaction | Sai API transaction context | Chọn implicit/chunking đúng theo Neo4j version |
| Dynamo BatchWriteItem dùng cho conditional updates | Không có per-item conditions | `UpdateItem` hoặc `TransactWriteItems` |
| Dynamo BatchGetItem map theo vị trí trả về | Gán nhầm dữ liệu cho ID | Match theo primary keys |
| Bulk HTTP 200 coi mọi item thành công | Mất một phần dữ liệu | Đọc `items[]`/`UnprocessedItems` |
| Không giữ operation IDs sau chunking | Không biết row nào lỗi | Stable operation ID và mapping local→global |
| Thấy timeout liền coi failed-all | Replay trùng/mất dữ liệu | UNKNOWN + reconciliation |
| Checkpoint max finished offset | Mất holes chưa xử lý | Contiguous ack frontier |
| “Tăng batch size để tăng tốc vô hạn” | Memory, tail latency, retries tăng | Giới hạn theo bytes, ops, SLO, benchmark |
| Đưa raw PII vào error logs/metrics | Lộ dữ liệu | Structured error codes, redaction và audit |

## 27. Bài tập thực hành và đáp án định hướng

### Bài tập 1 — Lỗi ở thao tác thứ ba

MongoDB batch có năm inserts A, B, duplicate A, C, D. Unique index ngăn A trùng. Với `ordered(true)`, hai thao tác sau duplicate có được thực hiện không? Các inserts trước lỗi có bị rollback không?

**Đáp án:** Ordered bulk dừng ở write error, C và D không được thử trong lệnh đang xử lý; A và B đã acknowledged trước lỗi **không tự rollback**. Đây không phải transaction.

### Bài tập 2 — Đổi sang unordered có được “đúng hơn”?

Cùng input trên, ứng dụng muốn nhập tối đa các rows hợp lệ và báo cáo duplicate. Có thể dùng `ordered(false)` không?

**Đáp án:** Có nếu các inserts độc lập, unique constraint đúng và xử lý partial results. Phải đọc errors theo operation index, không dựa vào thứ tự hoàn thành; retry có idempotency.

### Bài tập 3 — Ordered nhưng operation đầu không match

Operations:

~~~text
0: Update Order WHERE status=PAID AND version=4
   SET status=SHIPPED, version=5
1: Insert ShippingNotification record
~~~

Hiện tại order có `version=6`, vì vậy update không match. Ordered có tự dừng trước insert notification không?

**Đáp án:** Không nhất thiết; update với `matchedCount=0` có thể là thao tác hợp lệ, không phải write error. Phải kiểm tra precondition/result hoặc dùng transaction/workflow có điều kiện, không rely vào ordered flag.

### Bài tập 4 — Hai updates trên cùng key

Java list gồm `SET status=PAID` rồi `SET status=SHIPPED` trong unordered MongoDB bulk. Kết quả cuối được bảo đảm là SHIPPED?

**Đáp án:** Không. Unordered không bảo đảm thứ tự thao tác; cả với ordered cũng cần chống writers khác ghi chen. Chọn một state transition CAS/version hoặc phối hợp nhiều phases đúng.

### Bài tập 5 — Redis pipeline và atomicity

Pipeline có `SET a=1`, `INCR b` (b là string không numeric) và `SET c=3`. Lỗi `INCR` có rollback hai SET không?

**Đáp án:** Không. Pipeline không có atomic transaction/rollback; đọc future/reply từng command. Nếu có invariant multi-key, xem xét transaction/script và giới hạn Redis Cluster.

### Bài tập 6 — Redis MULTI/EXEC có rollback mọi lỗi không?

Một command trong `EXEC` bị WRONGTYPE nhưng command trước đã chạy. Redis có tự undo command trước không?

**Đáp án:** Không có rollback transaction truyền thống cho lỗi runtime từng command. Redis ngăn interleaving commands ngoài transaction trong khi EXEC, nhưng điều đó khác với rollback-on-error.

### Bài tập 7 — Cassandra BATCH giữ thứ tự input?

Hai inserts cùng partition có observedAt khác nhau gửi qua một CQL `UNLOGGED BATCH`. Reader thấy chúng theo thứ tự câu lệnh trong batch hay theo clustering key?

**Đáp án:** Theo mô hình partition/clustering key và query ordering. Không được suy ra thứ tự thực hiện từng statement từ vị trí trong CQL BATCH.

### Bài tập 8 — Logged batch xuyên partitions

Một đội gom 400 writes trên 400 partitions vào Cassandra `LOGGED BATCH` chỉ vì muốn tăng throughput. Có phù hợp không?

**Đáp án:** Thường không. Batch log/coordinator overhead có thể làm chậm và gây timeout; nhiều writes độc lập với bounded concurrency thường phù hợp hơn. Logged batch là cơ chế bảo đảm eventual application của mutations, không phải bulk throughput trick hoặc multi-partition isolation.

### Bài tập 9 — Neo4j UNWIND có thứ tự không?

Danh sách rows chứa order O-108 revision 10, 11. Query `UNWIND` rồi `SET o.status=row.status`. Có bảo đảm revision 11 thắng?

**Đáp án:** Không; row order của UNWIND không được bảo đảm. Coalesce snapshots trước khi batch hoặc áp source revision guard/conditional workflow, giữ uniqueness constraint.

### Bài tập 10 — DynamoDB UnprocessedItems

`BatchWriteItem` gửi 25 operations; response có 18 đã xử lý và 7 trong `UnprocessedItems`. Retry cả 25?

**Đáp án:** Chỉ retry những requests trong `UnprocessedItems` theo backoff/jitter. Nếu toàn request timeout không có response, outcome chưa rõ và cần xem tính idempotent/version của operations trước khi phát lại.

### Bài tập 11 — BatchGetItem có trả theo vị trí không?

Input keys là A, B, C nhưng response trả C, A. Ứng dụng gắn response item 0 cho request A có đúng?

**Đáp án:** Sai. DynamoDB không bảo đảm thứ tự response; map theo full primary key và xử lý B có thể không tồn tại hoặc chưa được xử lý (kiểm tra UnprocessedKeys).

### Bài tập 12 — Elasticsearch Bulk trả HTTP 200

Bulk response `errors=true`, một action 429 và một action 400 mapping error. Có được checkpoint toàn bộ batch không?

**Đáp án:** Không. Retry action 429 có backoff và version guard; action mapping error cần quarantine/fix; chỉ đánh dấu event tương ứng đã hoàn tất theo policy, không làm mất dữ liệu chưa apply.

### Bài tập 13 — Checkpoint có lỗ hổng

Events offset 100, 101, 102, 103 được xử lý unordered. Offset 102 đang retry, các offset còn lại thành công. Có thể commit 103 không?

**Đáp án:** Không nếu checkpoint là một contiguous prefix. Được phép tiến qua 101, giữ 102 pending. Có thể lưu detailed ack bitmap/ledger và chỉ nâng frontier khi lỗ hổng được xử lý.

### Bài tập 14 — Một source revision mới và backfill cũ

Consumer đã ghi Order rev 51 vào search. Job backfill ghi rev 49 tới cùng document sau đó. Có nên bật ordered mode ở importer?

**Đáp án:** Không đủ; đó có thể là hai requests/processes khác nhau. Cần version arbitration theo sourceRevision/external version/OCC trên search store hoặc protocol reconcile đúng.

### Bài tập 15 — Counter bị tăng gấp đôi

Một Redis `INCR purchases:t1:o108` đã chạy, nhưng Java mất response và retry. Counter tăng hai. Cách xử lý?

**Đáp án:** Không retry không-idempotent `INCR` khi không có dedup/ledger. Có thể lưu event ID cùng counter update theo atomic Redis script/transaction phù hợp cùng slot, hoặc tính lại counter từ authoritative events nếu thiết kế cho phép.

### Bài tập 16 — Pool nhỏ, batch quá lớn

Mỗi worker gửi một batch 10.000 documents, giữ connection 5 giây; 50 workers cùng chạy và p99 API tăng. Có nên tăng pool 20 lên 1.000?

**Đáp án:** Không mặc định. Đo bytes, server capacity, hot key, queue wait và mutation latency; giảm batch/concurrency, kiểm tra bottleneck trước. Tăng pool không bảo đảm throughput và có thể làm overload server.

### Bài tập 17 — Cần all-or-nothing 12 records

Ứng dụng muốn tạo 12 records hoặc không tạo cái nào. Kho có API batch write unordered nhưng không có transaction. Có được cam kết all-or-nothing?

**Đáp án:** Không. Cần transaction được kho hỗ trợ với ranh giới/hạn mức phù hợp, hoặc thay business workflow bằng saga/compensation có state và reconciliation; không dùng tên batch để chứng minh atomicity.

### Bài tập 18 — Sự kiện delta và coalescing

Ba events cùng counter: `+1`, `+1`, `-1`. Có thể giữ event cuối `-1` khi gom batch cho một key không?

**Đáp án:** Không, vì đây là **delta operations**, bỏ các events trước làm mất ý nghĩa. Chỉ coalesce dễ dàng khi các events là **full snapshots** và có sourceRevision phù hợp; delta cần fold toàn bộ (dedup đúng) hoặc chuyển sang snapshot canonical state.

### Bài tập 19 — Chọn order scope

Một stream có 10.000 customers, mỗi customer có các events tăng revision. Nên giữ thứ tự toàn stream hay theo customer?

**Đáp án:** Nếu các customers độc lập, giữ **per-customer ordering** và cho phép concurrency giữa customers. Tuy nhiên vẫn cần source revision guards để chống race giữa nhiều workers/batches.

### Bài tập 20 — Unknown outcome sau network timeout

Client ném timeout ngay sau khi gửi batch có 200 inserts. Có thể kết luận cả 200 failed rồi gửi lại ngay với IDs mới?

**Đáp án:** Không. Server có thể đã áp dụng một phần hoặc toàn bộ. IDs mới sẽ tạo trùng; phải giữ stable operation/business IDs, đọc lại theo consistency phù hợp rồi retry phần còn thiếu/được phép.

## 28. Checklist production trước khi chọn ordered/unordered

1. **Đề bài:** Đã mô tả các operations và hỏi rõ có dependency/order/fail-fast không?
2. **Kho:** API có cờ ordered thực sự hay chỉ có pipeline/transaction/batch khác semantics?
3. **Đơn vị thứ tự:** Cần toàn job, từng tenant, từng aggregate hay từng document?
4. **Independent keys:** Các operations khác nhau có thật sự độc lập, không tranh cùng unique index/lock?
5. **Atomicity:** Có yêu cầu all-or-nothing không? Nếu có, transaction scope nào hỗ trợ?
6. **Condition:** Một update không match có được xem là failure nghiệp vụ không? Có đọc matched/modified results?
7. **Retry semantics:** Put/upsert/increment/append/delete có idempotent theo design không?
8. **Stable IDs:** Mỗi operation/event có ID, source revision và fingerprint phù hợp?
9. **Version guard:** Backfill, retry và concurrent writers có thể làm dữ liệu lùi không?
10. **Partial outcomes:** Adapter có phân loại success/permanent/retryable/unknown/not-attempted?
11. **Error mapping:** Có giữ ánh xạ error index ↔ original input operation sau chunk/sort/filter?
12. **Batch limits:** Có kiểm soát cả operations, bytes, item size, deadline và topology limits?
13. **Connection lifecycle:** Driver/pool dùng chung, session/cursor/transaction ngắn hạn đúng theo SDK?
14. **Backpressure:** Queue/concurrency/batch size hữu hạn; không retry storm khi server throttle?
15. **Checkpoint:** Chỉ commit contiguous acknowledged frontier hoặc ledger đầy đủ, không bỏ holes?
16. **Transactions:** Có phân biệt ordered batch với transaction, Cassandra logged batch với isolation?
17. **Redis:** Pipeline có kết quả từng command, MULTI/EXEC/script được dùng đúng phạm vi slot?
18. **MongoDB:** `ordered=true/false` được chọn có lý do, đã test duplicate errors và stop policy?
19. **Cassandra:** Không dùng logged batch cross-partition cho throughput; counter replay được xử lý?
20. **Neo4j:** Không dựa UNWIND order, có uniqueness/transaction/version semantics?
21. **DynamoDB:** BatchWrite UnprocessedItems được retry; không yêu cầu Update/Condition trong batch?
22. **Search:** Bulk đọc per-item errors, source revision và refresh semantics đúng?
23. **Consistency:** Readback dùng source và consistency mode phù hợp, không coi GSI/search lag là rollback?
24. **Security:** Tenant/ACL filter ở mỗi mutation, error logs không có secrets/PII?
25. **Observability:** Có useful ops/s, batch latency, retries, error type, queue lag và unknown outcomes?
26. **Fault testing:** Đã test lỗi giữa batch, lost ACK, crash/replay, hot key, failover và timeout?
27. **Recovery:** Có runbook, DLQ/quarantine, stable checkpoints, reconciliation và restart an toàn?
28. **Benchmark:** Đã chứng minh throughput/p95/p99 tại dữ liệu thực và write concern đúng, không chỉ giảm round trips?

## 29. Tài liệu chính thức để đối chiếu khi triển khai

Các giới hạn và kiểu API thay đổi theo phiên bản driver, dịch vụ và topology. Khi triển khai, đối chiếu tài liệu của **chính phiên bản đang chạy**:

- [MongoDB Java Sync Driver — Bulk Operations](https://www.mongodb.com/docs/drivers/java/sync/current/crud/bulk/) — `bulkWrite`, `WriteModel`, `ordered` và báo lỗi.
- [MongoDB Manual — Bulk Write Operations](https://www.mongodb.com/docs/manual/core/bulk-write-operations/) — thứ tự thực thi, xử lý lỗi và đặc tính server.
- [Redis Pipelining](https://redis.io/docs/latest/develop/using-commands/pipelining/) — gửi nhiều commands không chờ round-trip.
- [Redis Transactions](https://redis.io/docs/latest/develop/using-commands/transactions/) — `MULTI/EXEC`, `WATCH` và error handling.
- [Apache Cassandra Documentation](https://cassandra.apache.org/doc/latest/) — CQL `BATCH`, logged/unlogged/counter, consistency và hạn mức.
- [Neo4j Cypher UNWIND](https://neo4j.com/docs/cypher-manual/current/clauses/unwind/) — thứ tự row không được bảo đảm.
- [Neo4j Java Driver Transactions](https://neo4j.com/docs/java-manual/current/transactions/) — managed/explicit/implicit transaction scopes và retries.
- [AWS DynamoDB BatchWriteItem API](https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_BatchWriteItem.html) — Put/Delete limits, `UnprocessedItems` và atomicity.
- [AWS DynamoDB BatchGetItem API](https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_BatchGetItem.html) — keys, limits và thứ tự kết quả.
- [AWS DynamoDB TransactWriteItems API](https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_TransactWriteItems.html) — ranh giới transaction và điều kiện.
- [Elasticsearch Bulk API](https://www.elastic.co/guide/en/elasticsearch/reference/current/docs-bulk.html) — action responses, errors, refresh và indexing.
- [OpenSearch Bulk API](https://docs.opensearch.org/latest/api-reference/document-apis/bulk/) — phiên bản OpenSearch tương ứng.

Các đường dẫn là nguồn tham khảo; tính đúng của code và quota phải được kiểm tra bằng dependency và môi trường chạy thực tế. Không coi tài liệu của MongoDB 8.x, Elasticsearch 8.x hoặc một driver hiện hành là hợp đồng tự động đúng cho mọi phiên bản cũ.

## 30. Kết luận: bảo đảm cần được mô tả trước khi tối ưu bulk throughput

**MongoDB Bulk Write** cung cấp lựa chọn ordered/unordered trực tiếp: ordered dừng ở write error và giữ trật tự operations, unordered có thể tiếp tục khi một operation lỗi và không bảo đảm thứ tự thực thi; **cả hai đều không tự là transaction toàn batch**. Với **Redis**, pipeline giảm network round-trips nhưng không atomic, `MULTI/EXEC` có ngữ nghĩa giao dịch riêng. Với **Cassandra**, `BATCH` phục vụ gom mutations/độ bền eventual của logged batches, không phải ràng buộc thứ tự statements hoặc cách tăng tốc cross-partition writes. Với **Neo4j**, `UNWIND` không hứa row ordering và transaction boundary quyết định atomicity. Với **DynamoDB** và **search Bulk**, partial outcomes phải được xử lý theo `UnprocessedItems` hoặc per-item results thay vì suy từ status của cả request.

Trình tự ra quyết định hợp lý:

~~~text
1. Phân loại operations: độc lập hay phụ thuộc?
2. Viết rõ atomicity/ordering/consistency mà nghiệp vụ cần.
3. Chọn API thực sự cung cấp bảo đảm đó trong kho đang dùng.
4. Nếu độc lập, thử unordered/bounded parallelism khi có hỗ trợ.
5. Nếu phụ thuộc, giữ order theo aggregate hoặc dùng transaction/CAS.
6. Thiết kế stable IDs, idempotency và source-version guard.
7. Chấp nhận partial failures và UNKNOWN, có retry/reconciliation.
8. Chỉ checkpoint những gì đã được xác nhận đúng.
9. Đo useful throughput, p95/p99, cost và failure recovery.
~~~

**Mục tiêu cuối cùng không phải đưa thật nhiều writes vào một request**, mà là làm cho hệ Java **ghi đúng, không mất cập nhật, không nhân đôi tác động, khôi phục được khi có lỗi**, đồng thời tận dụng concurrency ở nơi các thao tác thực sự độc lập.
