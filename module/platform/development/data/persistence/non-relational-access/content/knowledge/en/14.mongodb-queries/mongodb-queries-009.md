# Bulk write có thứ tự hoặc không có thứ tự và lỗi từng phần

## 1. Tại sao bulk write cần một hợp đồng kết quả riêng?

Trong ứng dụng Java dùng MongoDB, một chức năng thường muốn chèn, cập nhật hoặc xóa hàng chục đến hàng nghìn tài liệu trong một lần gọi driver. Ví dụ dịch vụ đồng bộ danh mục nhận bốn sản phẩm:

```text
Vị trí đầu vào   Thao tác            ID       Điều kiện
0               INSERT             P-101    Chưa có trong MongoDB
1               INSERT             P-102    Đã tồn tại (trùng _id)
2               INSERT             P-103    Chưa có trong MongoDB
3               INSERT             P-104    Chưa có trong MongoDB
```

Nếu lần chèn thứ hai bị lỗi khóa trùng, điều gì xảy ra với các thao tác còn lại? Câu trả lời phụ thuộc `ordered`:

- **`ordered(true)`:** MongoDB thực hiện các thao tác theo thứ tự được yêu cầu và dừng khi gặp lỗi ghi đầu tiên được báo. Trong kịch bản đơn giản này, P-101 có thể được chèn, P-102 bị từ chối, còn P-103/P-104 chưa được thực thi.
- **`ordered(false)`:** MongoDB có thể thực hiện các thao tác theo thứ tự khác và **tiếp tục thử các thao tác khác** khi một thao tác gặp lỗi. Trong kịch bản thông thường, P-101, P-103, P-104 có thể được chèn dù P-102 thất bại. **Không được suy ra thứ tự thực thi hoặc thứ tự thắng** giữa các thao tác xung đột trong cùng lô.

Cả hai chế độ **không tự tạo một giao dịch nguyên tử cho toàn lô**. Nếu vài thao tác đã áp dụng rồi một thao tác lỗi, các thay đổi trước đó không tự rollback.

Bài học thuộc chương **Truy vấn MongoDB** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Trong bối cảnh Java truy cập document, key–value, wide-column và graph (MongoDB, Redis, Cassandra, Neo4j), bài này tập trung vào **MongoDB Java Sync Driver `bulkWrite`**, cách diễn giải kết quả và lỗi từng phần.

Mục tiêu:

1. Tạo một danh sách `WriteModel<T>` gồm insert, update, replace và delete.
2. Hiểu chính xác tác động của `BulkWriteOptions.ordered(true/false)`.
3. Phân biệt lỗi **từng thao tác**, **write concern**, **transport/timeout** và **không match điều kiện**.
4. Đối chiếu lỗi theo **operation index**, không đoán từ số đếm tổng hợp.
5. Thiết kế xử lý một phần thành công, retry, idempotency và transaction khi cần nguyên tử.
6. Chọn chunk size, write concern, giới hạn concurrency và test những tình huống nhiều lỗi.

## 2. Bulk write thực sự gom những gì?

MongoDB Java Sync Driver cung cấp API ở cấp collection:

```java
BulkWriteResult result = collection.bulkWrite(
    List<WriteModel<Document>> requests,
    new BulkWriteOptions().ordered(true)
);
```

`WriteModel<Document>` là **mô tả một thao tác** chứ không phải kết quả. Những nhóm phổ biến:

| Write model | Ý nghĩa | Kết quả cần kiểm tra |
| --- | --- | --- |
| `InsertOneModel<T>` | Thêm một document mới | Có lỗi duplicate/validation hay không; số inserted |
| `UpdateOneModel<T>` | Cập nhật một document khớp filter | Matched, modified; upsert nếu bật |
| `UpdateManyModel<T>` | Cập nhật nhiều document khớp filter | Số matched/modified là tổng của nhiều document |
| `ReplaceOneModel<T>` | Thay nội dung của một document khớp filter | Matched/modified, upsert |
| `DeleteOneModel<T>` | Xóa tối đa một document | Số deleted |
| `DeleteManyModel<T>` | Xóa tất cả document khớp filter | Tổng số deleted |

Ví dụ một lô pha trộn:

```java
List<WriteModel<Document>> operations = List.of(
    new InsertOneModel<>(
        new Document("_id", "P-101")
            .append("name", "Áo navy")
            .append("version", 1L)
    ),
    new UpdateOneModel<>(
        Filters.eq("_id", "P-102"),
        Updates.set("name", "Áo đen")
    ),
    new ReplaceOneModel<>(
        Filters.eq("_id", "P-103"),
        new Document("_id", "P-103")
            .append("name", "Áo trắng")
            .append("version", 2L)
    ),
    new DeleteOneModel<>(
        Filters.eq("_id", "P-104")
    )
);

BulkWriteResult result = products.bulkWrite(
    operations,
    new BulkWriteOptions().ordered(true)
);
```

Đây là ví dụ API, không phải chương trình tự chạy: `products` là `MongoCollection<Document>` đã được khởi tạo và những import đến từ `com.mongodb.client.model.*`, `com.mongodb.bulk.*` và `org.bson.Document`.

**Chú ý:** bulk write không phải cơ chế “đọc nhiều khóa” và không thay thế multi-document transaction. Nó gom **các yêu cầu ghi** để giảm round trip/chi phí điều phối theo khả năng driver và server.

## 3. `ordered(true)`: giữ thứ tự, dừng tại lỗi ghi đầu tiên

`ordered(true)` là lựa chọn mặc định của `BulkWriteOptions` khi không đổi cấu hình.

Xét một lô insert vào collection có unique `_id`:

```text
Input theo thứ tự:
[0] insert P-101
[1] insert P-102  <- P-102 đã tồn tại
[2] insert P-103
[3] insert P-104

Ordered = true:
[0] APPLIED
[1] WRITE_ERROR (duplicate key)
[2] NOT_ATTEMPTED
[3] NOT_ATTEMPTED
```

Khi MongoDB báo lỗi ghi ở vị trí 1, các vị trí sau không được tiếp tục trong **luồng ordered được xử lý bình thường**. Những thao tác đã thành công trước đó **vẫn có thể đã được commit** và không tự bị thu hồi.

### 3.1. Minh họa bằng sơ đồ

```mermaid
flowchart TD
    S["Bắt đầu ordered bulk"] --> A["[0] INSERT P-101"]
    A -->|Thành công| B["[1] INSERT P-102"]
    B -->|Duplicate key| E["Báo lỗi tại index 1"]
    E --> N["[2], [3]: không được thử"]
    N --> R["Không rollback [0]"]
```

Sơ đồ giả định server xử lý đến lỗi write đã biết, có kết quả acknowledgement đủ để phân loại. **Nếu xảy ra mất kết nối hoặc lỗi write concern**, ứng dụng không được dùng sơ đồ này để suy ra mọi vị trí đã/ chưa commit.

### 3.2. Khi nào dùng ordered?

Hữu ích khi:

- Các thao tác có **phụ thuộc thứ tự** mà chúng vẫn nằm trong phạm vi một lô MongoDB.
- Lỗi đầu tiên khiến việc tiếp tục gửi những thao tác sau không còn ý nghĩa.
- Cần một **prefix** được thử lần lượt, dễ phân tích trong tình huống lỗi ghi được server báo rõ.
- Lô có các bước như tạo tài liệu A rồi cập nhật A, và thứ tự đó là một phần ý định.

Nhưng nếu yêu cầu “hoặc tất cả cùng thành công, hoặc tất cả không thay đổi”, **ordered không đủ**. Cần transaction phù hợp hoặc thay đổi mô hình dữ liệu.

### 3.3. Không lạm dụng ordered như một transaction

```text
[0] Giảm stock 10 -> 9        APPLIED
[1] Tạo reservation           DUPLICATE_KEY
[2] Ghi ledger                NOT_ATTEMPTED
```

Kết quả có thể tồn kho đã bị giảm nhưng reservation không được tạo. Nếu tất cả ba bước phải bảo toàn bất biến cùng nhau, cần transaction và thiết kế idempotency, không chỉ `ordered(true)`.

## 4. `ordered(false)`: thử tiếp, không hứa thứ tự thực thi

Khi thiết lập:

```java
BulkWriteOptions options =
    new BulkWriteOptions().ordered(false);

products.bulkWrite(operations, options);
```

MongoDB/driver có thể **sắp xếp hoặc nhóm thao tác nhằm tối ưu thực thi**. Không xây logic dựa trên thứ tự nguyên bản giữa những thao tác không phụ thuộc nhau.

Với ví dụ P-101 đến P-104:

```text
Input:
[0] INSERT P-101  (hợp lệ)
[1] INSERT P-102  (trùng _id)
[2] INSERT P-103  (hợp lệ)
[3] INSERT P-104  (hợp lệ)

Với ordered(false):
[0] APPLIED
[1] WRITE_ERROR
[2] APPLIED
[3] APPLIED
```

Bảng trạng thái minh họa **kết quả có thể đạt được** khi không có lỗi khác; không phải thứ tự thời gian MongoDB bắt buộc thực thi.

### 4.1. Khi nào unordered hợp lý?

- Các thao tác **độc lập**, không dựa vào kết quả hoặc thứ tự của nhau.
- Mong muốn tiếp tục xử lý phần lớn dữ liệu dù một vài bản ghi sai.
- Chấp nhận báo cáo **partial success** và có cơ chế xử lý lại từng thao tác lỗi.
- Dùng trong đồng bộ snapshot, nạp dữ liệu, tạo tài liệu với ID xác định, backfill có kiểm soát.

Không nên dùng unordered nếu:

- Hai thao tác của cùng một tài liệu cần chạy theo thứ tự.
- Một thao tác tạo dữ liệu mà thao tác sau phải đọc/cập nhật dựa trên kết quả vừa tạo.
- Nghiệp vụ cần một chuỗi trạng thái đúng thứ tự trên cùng khóa.
- Muốn thay thế transaction để bảo đảm tính nguyên tử.

### 4.2. Trùng khóa trong cùng unordered batch

Ví dụ:

```text
[0] INSERT {_id:"P-9", name:"A"}
[1] INSERT {_id:"P-9", name:"B"}
```

Với unique `_id`, chỉ một insert có thể được áp dụng. Trong unordered mode, **không hứa trước document “A” hay “B” thắng** chỉ dựa trên vị trí đầu vào. Nếu business muốn A thắng trước B, hãy từ chối trùng ID hoặc chạy một workflow ordered/transaction phù hợp.

### 4.3. Unordered không có nghĩa bỏ qua lỗi

`ordered(false)` không phải lựa chọn “bỏ qua exception và luôn trả thành công”. Driver vẫn có thể báo `MongoBulkWriteException` chứa danh sách write errors và kết quả tổng hợp từ những thao tác khác đã được thử.

Ứng dụng phải xử lý lỗi, đối soát số lượng và quyết định có chấp nhận partial success hay không.

## 5. So sánh ordered và unordered theo ngữ nghĩa

| Khía cạnh | `ordered(true)` | `ordered(false)` |
| --- | --- | --- |
| Giá trị mặc định | Có | Không |
| Thứ tự xử lý | Thực hiện theo thứ tự chỉ định | Có thể sắp xếp/nhóm lại, không dựa vào thứ tự |
| Khi có write error | Dừng các thao tác còn lại theo luồng ordered | Tiếp tục thử thao tác khác trong phạm vi được hỗ trợ |
| Thao tác đã commit trước lỗi | Không tự rollback | Không tự rollback |
| Dữ liệu phụ thuộc thứ tự | Có thể phù hợp hơn, nhưng không nguyên tử | Không phù hợp khi phụ thuộc thứ tự |
| Lô gồm thao tác độc lập | Có thể dùng nhưng dừng sớm | Thường phù hợp hơn nếu cần tận dụng partial success |
| Kết quả từng thao tác | Không tự có đầy đủ | Không tự có đầy đủ |
| Transaction toàn lô | **Không** | **Không** |
| Sau network timeout | Có thể không rõ đã commit tới đâu | Có thể không rõ đã commit những gì |

“Thứ tự” trong bulk là **ràng buộc thực thi giữa các model**, không phải thứ tự trả các document trong một truy vấn `find`.

## 6. Java Sync Driver: thiết lập bulk write có chủ đích

Giả sử hệ nhận danh sách sản phẩm và muốn thêm tất cả sản phẩm mới, giữ `_id` dạng String theo schema collection.

```java
import com.mongodb.MongoBulkWriteException;
import com.mongodb.bulk.BulkWriteError;
import com.mongodb.bulk.BulkWriteResult;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.BulkWriteOptions;
import com.mongodb.client.model.InsertOneModel;
import com.mongodb.client.model.WriteModel;
import org.bson.Document;

static List<WriteModel<Document>> buildInsertOperations(
    List<ProductInput> inputs
) {
    List<WriteModel<Document>> operations =
        new ArrayList<>(inputs.size());

    for (ProductInput input : inputs) {
        Document document = new Document("_id", input.id())
            .append("name", input.name())
            .append("version", 1L);

        operations.add(new InsertOneModel<>(document));
    }
    return operations;
}

record ProductInput(String id, String name) {}
```

Ứng dụng kiểm tra đầu vào (ID, duplicate, độ dài string, quyền theo tenant) **trước** khi tạo operations. Một thao tác `InsertOneModel` thất bại do duplicate key không giống đầu vào bị null gây lỗi serialization; từng loại lỗi có cơ chế phân loại riêng.

Gọi `bulkWrite`:

```java
static BulkWriteResult executeBulk(
    MongoCollection<Document> collection,
    List<WriteModel<Document>> operations,
    boolean ordered
) {
    return collection.bulkWrite(
        operations,
        new BulkWriteOptions().ordered(ordered)
    );
}
```

Nếu bất kỳ write error nào được driver báo, lời gọi có thể **ném exception** thay vì trả `BulkWriteResult` qua dòng `return`. Code gọi phải xử lý ngoại lệ, không được coi “không có return” là “không thao tác nào đã chạy”.

### 6.1. Kiểm tra write concern trước khi dùng số đếm

`BulkWriteResult` chứa số đếm đáng tin theo **mức acknowledgement được cấu hình**, khi `wasAcknowledged() == true`.

```java
BulkWriteResult result = executeBulk(
    products, operations, false
);

if (!result.wasAcknowledged()) {
    throw new IllegalStateException(
        "Bulk result is not acknowledged"
    );
}

int inserted = result.getInsertedCount();
int matched = result.getMatchedCount();
int modified = result.getModifiedCount();
int deleted = result.getDeletedCount();

System.out.printf(
    "inserted=%d matched=%d modified=%d deleted=%d%n",
    inserted, matched, modified, deleted
);
```

Với **unacknowledged write concern** như `w:0`, không được dùng các getter số đếm như có phản hồi đầy đủ của server; một số API sẽ từ chối truy cập số đếm. Nếu workflow cần đối chiếu từng item và retry có bằng chứng, **unacknowledged writes thường không phù hợp**.

## 7. `BulkWriteResult` là kết quả tổng hợp, không phải danh sách từng dòng

Một result thành công có thể chứa:

- `getInsertedCount()`: số document được chèn.
- `getMatchedCount()`: số document match với các update/replace đã tính.
- `getModifiedCount()`: số document thực sự được thay đổi theo ngữ nghĩa của server/driver khi khả dụng.
- `getDeletedCount()`: số document bị xóa.
- `getUpserts()`: danh sách những thao tác thực hiện upsert, gồm index operation và ID được tạo/khớp theo kết quả.
- `wasAcknowledged()`: kết quả có được server xác nhận hay không.

**Không có một `getOutcomes()` tự động gồm tất cả item [0..N-1] với trạng thái APPLIED/CONFLICT/NOT_FOUND.**

### 7.1. `matchedCount` khác `modifiedCount`

Giả sử tài liệu đã có:

```javascript
{ _id: "P-101", name: "Áo navy", version: NumberLong("7") }
```

Thực hiện:

```java
new UpdateOneModel<Document>(
    Filters.eq("_id", "P-101"),
    Updates.set("name", "Áo navy")
);
```

Điều kiện có thể match một document nhưng dữ liệu vẫn như cũ. Khi đó `matchedCount` có thể tăng còn `modifiedCount` không tăng.

Không suy ra `modifiedCount == 0` nghĩa là thao tác lỗi. Cũng không suy ra `matchedCount < operations.size()` có bấy nhiêu **write error**, bởi `UpdateOneModel` không match không nhất thiết là exception.

### 7.2. Cập nhật không match là kết quả nghiệp vụ, không phải write error

```java
new UpdateOneModel<Document>(
    Filters.and(
        Filters.eq("_id", "P-101"),
        Filters.eq("version", 7L)
    ),
    Updates.combine(
        Updates.set("name", "Áo đen"),
        Updates.inc("version", 1L)
    )
);
```

Nếu version đang là 8, filter không khớp. MongoDB có thể coi đây là update hợp lệ với **0 document matched**, không sinh `BulkWriteError`.

Kết quả tổng của lô 100 update không cho biết request nào có version conflict. Nếu cần **kết quả chính xác theo từng item**, ứng dụng phải thiết kế bổ sung: lệnh có phản hồi riêng, kiểm chứng lại với operation ID/version hoặc đổi cách thực thi. Không được dùng `bulkWrite` như CAS có phản hồi chi tiết sẵn.

### 7.3. `upsert` và chỉ số operation

Ví dụ:

```java
WriteModel<Document> op = new UpdateOneModel<>(
    Filters.eq("_id", "P-900"),
    Updates.set("name", "Áo mới"),
    new UpdateOptions().upsert(true)
);
```

Khi không có tài liệu và server tạo mới, `getUpserts()` có thể cung cấp chỉ số thao tác cùng `_id` đã upsert:

```java
for (BulkWriteUpsert upsert : result.getUpserts()) {
    int operationIndex = upsert.getIndex();
    BsonValue insertedId = upsert.getId();
    System.out.println(operationIndex + " -> " + insertedId);
}
```

Những chỉ số này hữu ích để map kết quả trở lại request. Chúng **chỉ liệt kê upserts**, không tự liệt kê mọi update thành công.

## 8. Bắt `MongoBulkWriteException` và đọc lỗi theo chỉ số

Trong Java Sync Driver, ngoại lệ dành cho bulk write có thể chứa:

- `getWriteErrors()`: danh sách các lỗi ghi tại từng **operation index**.
- `getWriteConcernError()`: lỗi liên quan xác nhận ghi ở cấp write concern nếu có.
- `getWriteResult()`: thông tin tổng hợp về các thao tác mà driver có thể báo trong trường hợp lỗi.

Ví dụ:

```java
try {
    BulkWriteResult result = products.bulkWrite(
        operations,
        new BulkWriteOptions().ordered(false)
    );
    logBulkSummary(result);
} catch (MongoBulkWriteException ex) {
    for (BulkWriteError error : ex.getWriteErrors()) {
        System.out.printf(
            "index=%d code=%d%n",
            error.getIndex(),
            error.getCode()
        );
    }

    if (ex.getWriteConcernError() != null) {
        System.out.println(
            "Write concern was not satisfied"
        );
    }

    BulkWriteResult partial = ex.getWriteResult();
    if (partial != null && partial.wasAcknowledged()) {
        logBulkSummary(partial);
    }
}
```

`logBulkSummary` là hàm tiện ích do ứng dụng định nghĩa; ví dụ không hoàn chỉnh về logging/exception mapping.

**Không log toàn bộ thông báo lỗi database ra client**; thông báo duplicate key có thể chứa thông tin chỉ mục hoặc dữ liệu nhạy cảm. Đối với API công khai, map error code thành mã nghiệp vụ an toàn.

### 8.1. Lỗi 11000: duplicate key

Một trường hợp thường gặp là mã lỗi MongoDB **11000** cho duplicate key:

```text
BulkWriteError {
  index = 1,
  code = 11000,
  ...
}
```

Nếu đây là một insert với `_id` đã tồn tại hoặc một unique index khác bị vi phạm, server từ chối thao tác đó. Nhưng **duplicate key chưa chắc là một lỗi có thể bỏ qua**:

- Nếu record cũ giống nội dung mới theo **cùng operation ID**, có thể là một lần xử lý lặp hợp lệ sau retry, cần đối soát.
- Nếu record cũ thuộc một ý định khác, có thể là conflict thật.
- Nếu duplicate do **unique email** hoặc unique key nghiệp vụ, đó có thể là vi phạm domain.
- Nếu một lô unordered chứa hai insert cùng ID nhưng payload khác nhau, không được tùy tiện báo cả hai thành công.

Cần xác định **unique constraint nào** gây lỗi và đối chiếu business intent trước khi phân loại.

### 8.2. Chỉ số lỗi gắn với operation, không phải ID

Nếu list có:

```text
[0] Update P-101
[1] Insert P-102
[2] Delete P-101
[3] Insert P-103
```

`error.index=2` nói về **Delete P-101 ở vị trí 2**, không phải “sản phẩm có ID 2”. Hai thao tác cùng ID có vị trí khác nhau. Giữ metadata theo từng operation ngay từ lúc tạo list.

## 9. Giữ mapping giữa đầu vào, operation và lỗi

Một hợp đồng đơn giản:

```java
public record BulkItemRequest(
    int requestIndex,
    String operationId,
    String productId,
    String name
) {}

public enum ItemOutcome {
    APPLIED,
    WRITE_ERROR,
    NOT_ATTEMPTED,
    NO_MATCH,
    CONFLICT,
    UNKNOWN
}

public record BulkItemResult(
    int requestIndex,
    String operationId,
    String productId,
    ItemOutcome outcome,
    String safeErrorCode
) {}
```

Trong adapter, giữ một list `requests` và một list `operations` cùng index, **hoặc** lưu ánh xạ rõ:

```java
List<BulkItemRequest> requests = ...;
List<WriteModel<Document>> operations = new ArrayList<>();
List<Integer> operationToRequestIndex = new ArrayList<>();

for (BulkItemRequest req : requests) {
    // Giả định đã validate và mỗi thao tác là insert.
    operations.add(
        new InsertOneModel<>(
            new Document("_id", req.productId())
                .append("name", req.name())
                .append("operationId", req.operationId())
        )
    );
    operationToRequestIndex.add(req.requestIndex());
}
```

Khi driver báo lỗi ở `error.getIndex() == i`, tìm:

```java
int originalIndex = operationToRequestIndex.get(i);
BulkItemRequest sourceRequest = requests.stream()
    .filter(r -> r.requestIndex() == originalIndex)
    .findFirst()
    .orElseThrow();
```

Trong production nên dùng `Map<Integer, BulkItemRequest>` để tra nhanh và kiểm tra `requestIndex` không trùng; ví dụ này cho thấy **chỉ số driver phải được map về chỉ số của request gốc**.

### 9.1. Nếu bỏ qua input sai trước khi tạo operations

Ví dụ input:

```text
Input:
[0] P-101 hợp lệ
[1] ID rỗng -> REJECTED trước gửi
[2] P-103 hợp lệ

Operation list đã gửi:
[0] P-101 (inputIndex 0)
[1] P-103 (inputIndex 2)
```

Nếu MongoDB báo `error.index=1` thì lỗi thuộc **inputIndex=2**, không phải inputIndex=1. Đừng dùng phép cộng đơn giản hoặc dựa vào thứ tự đầu vào sau khi đã filter/deduplicate.

### 9.2. Nếu driver chia lô lớn thành nhiều batch vật lý

MongoDB driver có thể tự chia một `bulkWrite` logic thành nhiều nhóm lệnh theo giới hạn batch/message/server. Giới hạn cụ thể phụ thuộc server/driver và kích thước dữ liệu.

Ứng dụng vẫn nên duy trì mapping cho **danh sách `WriteModel` logic được gửi**, không tự giả định “batch thứ hai bắt đầu ở index 1000”. Nếu **chính application** chia thành chunk rồi gọi `bulkWrite` nhiều lần, `error.getIndex()` liên hệ với **list operations của lần gọi chunk đó**; phải map từ chunk index về original request index.

```text
API originalIndex -> appChunkIndex -> operationIndexInChunk
```

Giữ đủ ba cấp định danh khi cần tracing và retry chính xác.

## 10. Phân biệt lỗi ghi theo item, lỗi write concern và lỗi transport

Đây là trọng tâm khi xử lý **partial failure**.

| Loại tình huống | Bằng chứng nhận được | Điều không được tự kết luận |
| --- | --- | --- |
| **Write error cụ thể** (ví dụ duplicate key) | Mã lỗi + index thao tác bị từ chối | Cả lô rollback |
| **Ordered dừng tại write error** | Lỗi ở một vị trí, các lệnh sau không được thử trong diễn tiến ordered thông thường | Các lệnh trước bị rollback |
| **Unordered có write errors** | Các item bị từ chối; những item khác có thể đã được thực thi | Mọi item không nằm trong error list đều có kết quả business giống nhau |
| **Write concern error** | Mức xác nhận ghi yêu cầu chưa được thỏa theo phản hồi | Tất cả thao tác chưa ghi |
| **Network timeout / connection lost** | Client không nhận được kết quả chắc chắn | Toàn bộ thao tác thất bại |
| **Validation trước khi gửi** | Đã biết operation chưa được gửi | Đây là write error của server |
| **Update không match** | Không có document đạt filter | MongoDB bắt buộc ném write error |

### 10.1. Write error xác định và commit chưa rõ khác nhau

Một duplicate key error được server trả tại `index=1` cho phép kết luận thao tác index 1 không được áp dụng dưới dạng insert mới theo lệnh đó.

Ngược lại, nếu sau khi gửi lô client bị mất kết nối, lô có thể:

- Chưa được server nhận.
- Được nhận và áp dụng một phần.
- Được áp dụng đủ nhưng response bị mất.
- Có nhiều nhóm lệnh vật lý được xử lý khác nhau.

Trong tình huống này **không thể mặc định một index không có error là APPLIED** nếu không có kết quả acknowledged thích hợp.

### 10.2. Không dùng `MongoBulkWriteException` làm cơ chế duy nhất

Một số failure có thể đi vào các exception hoặc nhãn lỗi khác của MongoDB driver thay vì một `MongoBulkWriteException` có đầy đủ `getWriteErrors()`. Cần có đường xử lý `MongoException`/transport, phân loại trước-gửi hoặc sau-gửi theo bằng chứng thực tế và giữ trạng thái `UNKNOWN` cho những thao tác chưa thể xác minh.

```java
try {
    return products.bulkWrite(operations, options);
} catch (MongoBulkWriteException ex) {
    // Có thể có per-item errors + partial summary.
    throw ex;
} catch (MongoException ex) {
    // Không tự coi toàn lô chưa được áp dụng.
    throw ex;
}
```

Đoạn này chỉ minh họa **hai hướng phân loại**, không phải handler sản xuất. Adapter sản xuất cần trả báo cáo hoặc exception nghiệp vụ có đủ operation ID, trạng thái và cách đối soát.

## 11. Diễn giải các trạng thái theo input trong lô insert-only

Có thể thiết kế một adapter nhận **chỉ insert**, không upsert và không duplicate input ID. Khi có ACK đầy đủ và không có write concern/transport error:

- Kết quả thành công `BulkWriteResult` cho insert-only với `insertedCount == số operations`: có bằng chứng tất cả đã áp dụng theo mức write concern.
- Nếu **ordered** và có một write error tại index `k`: các item trước `k` đã được thử theo thứ tự, `k` bị lỗi, item sau chưa được thử trong luồng xử lý bình thường.
- Nếu **unordered** và driver đã xử lý hoàn tất, write errors có index rõ và không có write concern uncertainty: các insert không bị lỗi có thể được xem là thành công theo mức ACK đã xác định, nhưng cần kiểm tra kết quả tổng hợp đúng với số thao tác dự kiến.
- Nếu có write concern/transport uncertainty: cần `UNKNOWN` cho các item chưa có bằng chứng, dù có thể có một số lỗi write quyết định đã được biết.

### 11.1. Bảng minh họa

| Input index | Product ID | Ordered khi lỗi ở index 1 | Unordered không lỗi hạ tầng |
| ---: | --- | --- | --- |
| 0 | P-101 | APPLIED | APPLIED |
| 1 | P-102 | WRITE_ERROR (duplicate) | WRITE_ERROR (duplicate) |
| 2 | P-103 | NOT_ATTEMPTED | APPLIED |
| 3 | P-104 | NOT_ATTEMPTED | APPLIED |

Đây là ví dụ **insert-only**, có acknowledgment, không có network/write concern error và không có thay đổi từ writer khác gây xung đột ngoài giả định. Không áp dụng quy tắc suy ra thành công này cho lô trộn update/delete có kết quả **zero matched**.

### 11.2. Kiểm tra số đếm trước khi phân loại

Với unordered insert-only:

```text
operations.size() = 4
writeErrors.size() = 1  (index 1)
partialResult.insertedCount = 3
writeConcernError = none
```

Bằng chứng khớp ba lần insert thành công và một duplicate. Nếu `insertedCount` thấp hơn số dự kiến mà không có giải thích hợp lệ, **không tự gán phần thiếu là APPLIED**; báo lỗi đối chiếu hoặc giữ trạng thái chưa xác định theo contract.

### 11.3. Tại sao không khẳng định “mọi item trước index lỗi đều đã được lưu bền tuyệt đối”?

Mức durability tùy **write concern, journal và replication**. Một ACK từ server theo `w:1` có ý nghĩa khác `w:"majority"`; sau failover, rủi ro mất/rollback có thể khác. Vì vậy dùng từ **APPLIED theo mức ACK đã cam kết**, không suy ra mọi backup/replica đều lưu vĩnh viễn.

## 12. Một bộ phân loại lỗi chỉ dành cho insert-only minh họa

Đoạn sau tập trung vào việc **không bỏ sót chỉ số lỗi**. Nó không phải implementation đầy đủ để khôi phục network timeout.

```java
static Map<Integer, Integer> writeErrorCodes(
    MongoBulkWriteException ex,
    int operationCount
) {
    Map<Integer, Integer> result = new HashMap<>();

    for (BulkWriteError error : ex.getWriteErrors()) {
        int index = error.getIndex();

        if (index < 0 || index >= operationCount) {
            throw new IllegalStateException(
                "Bulk write error index out of range"
            );
        }

        Integer previous = result.put(index, error.getCode());
        if (previous != null) {
            throw new IllegalStateException(
                "Duplicate error index: " + index
            );
        }
    }
    return result;
}
```

Tiếp theo là bước suy luận được phép **chỉ khi đã kiểm tra** ordered mode, result acknowledged, không có write concern error và các điều kiện khác của insert-only:

```java
static ItemOutcome classifyInsertOnly(
    boolean ordered,
    int index,
    Map<Integer, Integer> errors,
    boolean acknowledgedWithoutConcernError
) {
    if (!acknowledgedWithoutConcernError) {
        return ItemOutcome.UNKNOWN;
    }

    if (errors.containsKey(index)) {
        return ItemOutcome.WRITE_ERROR;
    }

    if (ordered && !errors.isEmpty()) {
        int firstFailedIndex = errors.keySet().stream()
            .mapToInt(Integer::intValue)
            .min()
            .orElseThrow();

        if (index > firstFailedIndex) {
            return ItemOutcome.NOT_ATTEMPTED;
        }
    }

    // Chỉ hợp lệ nếu đã đối chiếu result count/ACK với
    // tất cả insert-only operations được server xử lý.
    return ItemOutcome.APPLIED;
}
```

**Quan trọng:** `acknowledgedWithoutConcernError` trong ví dụ **chưa đủ là bằng chứng độc lập**. Caller phải thêm bước xác minh toàn bộ result counts và trạng thái hoàn tất theo contract; nếu có gap, phân loại `UNKNOWN` hoặc báo lỗi đối soát. Không copy hàm như một thuật toán generic cho mọi mixed bulk.

## 13. Lô có update/replace/delete: số đếm tổng không xác định từng outcome

Giả sử ba update:

```text
[0] UPDATE P-1 WHERE version=2
[1] UPDATE P-2 WHERE version=7
[2] UPDATE P-3 WHERE version=4
```

`BulkWriteResult.getMatchedCount() == 2` nói rằng tổng có hai document match, **không nói được P-1, P-2 hay P-3 là item nào không match**.

Tương tự:

- `modifiedCount=1` không nói được chỉ số nào tạo thay đổi.
- `deletedCount=2` trong hai hoặc ba `DeleteOneModel` không cho biết item nào không tìm thấy.
- `UpdateManyModel` có thể match hàng trăm document trong một operation.
- `upserts` có danh sách index nhưng **không bao trùm các thao tác update match thông thường**.

### 13.1. Không map theo thứ tự giả định

Một lỗi:

```java
int matched = result.getMatchedCount();

for (int i = 0; i < matched; i++) {
    markApplied(requests.get(i));
}
```

Mã này sai vì matched là **số lượng**, không phải danh sách chỉ số thành công. Nó có thể báo một request không match là APPLIED và ngược lại.

### 13.2. Nếu cần kết quả từng request, chọn phương án nào?

| Nhu cầu | Phương án đáng cân nhắc | Đánh đổi |
| --- | --- | --- |
| Bulk insert độc lập với `_id` xác định | `bulkWrite` + error indices + aggregate count | Xử lý duplicate/timeout, đối soát |
| Bulk update không cần biết item nào no-op | `bulkWrite` và summary tổng | Không có phản hồi per-item đầy đủ |
| CAS version cho từng sản phẩm, cần conflict từng item | Các `updateOne`/`findOneAndUpdate` riêng với concurrency giới hạn, hoặc thiết kế kết quả theo operation ID | Nhiều round trip, cần throttle |
| Cập nhật một aggregate có bất biến nhiều field | Một atomic update một document | Giới hạn phạm vi một document |
| Cập nhật nhiều document tất-cả-hoặc-không | MongoDB transaction | Chi phí transaction, yêu cầu topology phù hợp |
| Theo dõi chính xác từng intent trên lô lớn | Operation record/outbox, version/idempotency và đối soát | Tăng mô hình dữ liệu, vận hành |

Bulk không nhất thiết là lựa chọn tối ưu khi nghiệp vụ đòi **mỗi update có một kết quả compare-and-set riêng**.

### 13.3. Không dùng readback thiếu bằng chứng để khẳng định request của mình đã commit

Nếu sau timeout đọc lại thấy `name="Áo navy"`, điều đó chưa chứng minh **request nào** đã đổi tên. Một writer khác có thể ghi cùng giá trị. Nếu cần chứng minh, hãy lưu `operationId`/version hoặc operation record trong ranh giới nguyên tử phù hợp.

## 14. Write concern: “đã gửi” khác “đã được xác nhận”

Một collection MongoDB có thể được cấu hình write concern:

```java
MongoCollection<Document> majorityProducts =
    products.withWriteConcern(
        WriteConcern.MAJORITY
    );

BulkWriteResult result = majorityProducts.bulkWrite(
    operations,
    new BulkWriteOptions().ordered(false)
);
```

`WriteConcern.MAJORITY` thể hiện mong muốn mức acknowledgment majority theo điều kiện của MongoDB. Nó có thể tăng độ bền/khả năng chịu failover theo ngữ nghĩa triển khai, nhưng không khiến lô bulk tự nguyên tử.

Các mức/tùy chọn cần kiểm tra:

- `w:1`: primary hoặc thành viên thích hợp xác nhận theo semantics của write concern.
- `w:"majority"`: đòi mức acknowledgment theo phần lớn thành viên đủ điều kiện.
- Tùy chọn journal `j` và write concern timeout `wtimeout`, theo triển khai.
- `w:0`: không đợi acknowledgment phù hợp để biết kết quả từng thao tác.

### 14.1. Lỗi write concern không đồng nghĩa tất cả ghi thất bại

Một `writeConcernError` thường nói **mức xác nhận mong muốn không được thỏa** trong điều kiện thực thi, không chứng minh server đã rollback hoặc chưa cập nhật document.

Nếu client cần xử lý chính xác từng item, có thể giữ `UNKNOWN` cho những thao tác không có bằng chứng quyết định, rồi đối soát qua operation ID hoặc trạng thái nguồn.

### 14.2. Retry sau write concern timeout cần cẩn trọng

```text
Client gửi bulk insert
Primary có thể đã áp dụng 10 documents
Write concern majority chưa được đáp ứng đúng hạn
Client nhận write concern error
```

Nếu application gửi lại toàn bộ lô với **ID mới**, có thể tạo bản ghi trùng về nghiệp vụ. Nếu gửi lại cùng `_id`, có thể nhận duplicate key vì một số insert đầu đã thành công — phải kiểm tra xem bản ghi là kết quả của cùng ý định hay xung đột với người khác.

Không coi duplicate key sau retry như một bằng chứng phổ quát rằng request ban đầu đã hoàn tất toàn bộ.

## 15. Network timeout và `UNKNOWN`: trạng thái khó nhất

Một lần `bulkWrite` có thể bị mất kết nối sau khi server đã áp dụng một phần hoặc toàn bộ operations.

```mermaid
sequenceDiagram
    participant App as Java service
    participant Driver as MongoDB Driver
    participant Server as MongoDB
    App->>Driver: bulkWrite([op0, op1, op2])
    Driver->>Server: Gửi batch
    Server->>Server: Có thể áp dụng op0 và op1
    Server--xDriver: Phản hồi bị mất / mạng lỗi
    Driver-->>App: MongoException hoặc timeout
    Note over App,Server: Không suy ra op0/op1/op2 đã commit ra sao
```

Với lỗi transport chưa có kết quả chi tiết, cần phân biệt:

1. **Không gửi được và có bằng chứng chắc chắn server chưa nhận:** có thể retry theo chính sách phù hợp.
2. **Đã gửi hoặc không biết đã gửi:** kết quả có thể là `UNKNOWN`.
3. **Có response write error cho index cụ thể:** có bằng chứng thao tác đó bị từ chối.
4. **Có ACK rõ ràng:** có thể báo `APPLIED` theo mức acknowledgement của cấu hình.
5. **Có write concern error:** một phần server đã xử lý nhưng mức ACK chưa đạt; không suy đoán toàn lô chưa ghi.

### 15.1. Không bọc `bulkWrite` bằng retry mọi `MongoException`

Anti-pattern:

```java
for (int attempt = 0; attempt < 3; attempt++) {
    try {
        products.bulkWrite(buildNewRandomIds(), options);
        break;
    } catch (MongoException ignored) {
        // NGUY HIỂM: gửi lại toàn lô với ID khác
    }
}
```

Mã trên có thể nhân đôi dữ liệu vì:

- ID khác giữa attempts.
- Ghi có thể đã commit trước timeout.
- Không phân biệt lỗi validation, duplicate, không có primary hoặc write concern.
- Driver có thể đã có **retryable writes** nội bộ cho thao tác đủ điều kiện; application retry chồng làm tăng số lần gửi.

Nếu thao tác phải retry ở application, cần operation ID cố định, phân loại lỗi, per-item reconciliation và deadline tổng.

## 16. Retryable writes của driver khác retry nguyên workflow

MongoDB Driver có cơ chế retryable writes cho **các lệnh/điều kiện đủ hỗ trợ**, tùy deployment, session, topology và loại write. Không phải mọi bulk đều retry được toàn bộ một cách an toàn; ví dụ các thao tác `UpdateManyModel` hoặc `DeleteManyModel` có điều kiện riêng so với single-document writes.

Cần xác định:

- Driver version và MongoDB server deployment.
- `retryWrites` đang bật hay tắt.
- Loại `WriteModel` trong lô có đủ điều kiện hay không.
- Write concern có acknowledged không.
- Đơn vị retry là một lệnh nội bộ hay cả ý định nghiệp vụ.
- Có driver transaction callback hoặc Spring Retry bên ngoài đang thử lại nữa không.

### 16.1. Ngữ nghĩa của insert với ID ổn định

Nếu mỗi `InsertOneModel` dùng một `_id` xác định cho **một ý định** và retry cùng ID, unique index có thể ngăn insert trùng. Nhưng:

- Duplicate key trả về sau retry không chứng minh payload của document đã tồn tại là của mình.
- Một request mới nhưng vô tình dùng cùng ID có thể là conflict thật.
- Ghi các document khác nhau trong lô vẫn có thể hoàn tất một phần.
- Nếu insert cần tạo event/charge bên ngoài, unique `_id` chưa đủ bảo đảm đúng một lần cho các side effects đó.

Với ingest đáng tin cậy, dùng **request/operation ID** để phân biệt một intent với các intent khác và lưu kết quả theo cách có thể đối soát.

### 16.2. Idempotency cho update và delete

- `$set` cùng giá trị trên cùng document **có thể** idempotent về trạng thái đơn lẻ, nhưng một retry muộn có thể ghi đè cập nhật của request khác.
- `$inc` không idempotent nếu gửi lại như một intent mới.
- `DeleteOneModel` trên cùng `_id` có thể xóa 0 document khi retry, nhưng nếu document đã được tạo lại với ID cũ giữa hai attempts, retry muộn có thể xóa bản mới.
- CAS có filter `version` tránh double-apply theo version, nhưng timeout sau lần thành công rồi retry cho kết quả **no match**, không tự chứng minh ai đã commit lần đầu.

Vì vậy **idempotency phụ thuộc ý định và tính đồng thời**, không chỉ phụ thuộc tên operator.

## 17. Transaction khi muốn nguyên tử nhiều tài liệu

MongoDB hỗ trợ multi-document transactions trên topology/phiên bản phù hợp. Khi nghiệp vụ yêu cầu toàn bộ một tập thay đổi phải commit cùng nhau, có thể dùng `ClientSession` và transaction thay vì chỉ `ordered(true)`.

Ví dụ Java Sync Driver:

```java
try (ClientSession session = mongoClient.startSession()) {
    session.withTransaction(() -> {
        products.bulkWrite(
            session,
            operations,
            new BulkWriteOptions().ordered(true)
        );

        audit.insertOne(
            session,
            new Document("_id", auditId)
                .append("event", "BULK_IMPORTED")
        );

        return null;
    });
}
```

Đây là ví dụ các operation MongoDB cùng transaction. Điều kiện cần:

- Collection và deployment hỗ trợ transaction theo cấu hình.
- `auditId` hoặc event ID có semantics tránh duplicate khi retry callback.
- **Không gửi email, gọi thanh toán hoặc cập nhật Redis/Neo4j** như side effect trong callback.
- Hiểu rằng `withTransaction` có thể retry callback hoặc commit khi gặp các nhãn lỗi/điều kiện phù hợp theo driver.
- Khi transaction abort đúng ngữ nghĩa, những thay đổi của transaction không commit; **khác** bulk không transaction.

### 17.1. `ordered(false)` trong transaction có thay thế rollback không?

Không. Trong transaction, tính atomic đến từ **transaction**, không phải từ `ordered(false)`. Nếu bulk có write error, cần xử lý transaction theo đúng quy tắc driver, thường abort/thất bại transaction thay vì đơn giản “bỏ qua lỗi rồi commit phần còn lại”.

Không thiết kế xử lý partial success trong cùng transaction như khi chạy lô không transaction trừ khi đã hiểu rõ hành vi được hỗ trợ và các lựa chọn nghiệp vụ.

### 17.2. Transaction đắt hơn và có giới hạn

Transaction nhiều tài liệu có chi phí giữ tài nguyên/lock, thời gian, memory và giới hạn vận hành. Với ingest hàng triệu tài liệu **độc lập**, việc yêu cầu một transaction khổng lồ có thể là lựa chọn sai. Chia batch, dùng operation ID và checkpoint/recovery thường phù hợp hơn nếu chỉ cần eventual completion.

## 18. Đối chiếu và khôi phục kết quả từng phần

Một hệ thống ingest lớn nên phân biệt:

- **Batch ID**: danh tính toàn bộ tập công việc.
- **Operation ID**: danh tính một intent ghi.
- **Input index**: vị trí đầu vào để trả kết quả cho caller.
- **Mongo operation index**: vị trí `WriteModel` trong mỗi lời gọi `bulkWrite`.
- **Item status**: đã áp dụng, bị từ chối, chưa thử, chưa match hoặc chưa rõ.

Một lược đồ minh họa:

```json
{
  "batchId": "batch-2026-117",
  "items": [
    {
      "requestIndex": 0,
      "operationId": "op-701",
      "productId": "P-101",
      "status": "APPLIED"
    },
    {
      "requestIndex": 1,
      "operationId": "op-702",
      "productId": "P-102",
      "status": "WRITE_ERROR",
      "errorCode": "DUPLICATE_KEY"
    },
    {
      "requestIndex": 2,
      "operationId": "op-703",
      "productId": "P-103",
      "status": "NOT_ATTEMPTED"
    },
    {
      "requestIndex": 3,
      "operationId": "op-704",
      "productId": "P-104",
      "status": "NOT_ATTEMPTED"
    }
  ]
}
```

Đây là một response **ordered** trong kịch bản có lỗi ở index 1 và có bằng chứng thực thi thích hợp. Với unordered, hai vị trí cuối có thể là `APPLIED`; với timeout không rõ, chúng có thể là `UNKNOWN`.

### 18.1. Đề xuất sơ đồ trạng thái

```mermaid
flowchart TD
    P["PENDING"] --> S["SUBMITTED"]
    S --> A["APPLIED (confirmed)"]
    S --> E["WRITE_ERROR (deterministic)"]
    S --> U["UNKNOWN (ack/transport uncertainty)"]
    P --> N["NOT_ATTEMPTED (ordered stop)"]
    U --> Q["Reconciliation by operationId/version"]
    Q --> A
    Q --> E
    Q --> U
    E --> D["Domain decision / corrected retry"]
    N --> D
```

Lưu `PENDING` và `SUBMITTED` trong job ledger hoặc queue có bền vững khi cần phục hồi sau crash. Không đánh dấu hoàn tất chỉ vì futures phía Java đã được tạo.

### 18.2. Một cách xây idempotent import

Giả sử nhập sản phẩm mới theo `sourceRecordId` ổn định:

1. Validate input và gắn `operationId = importJobId + ":" + sourceRecordId`.
2. Dùng `_id` hoặc unique business key xác định, không tạo random ID mỗi retry.
3. Trước lần retry, kiểm tra bản ghi nguồn có ghi `operationId`/hash payload tương ứng hay không.
4. Với insert đã tồn tại vì **cùng intent và cùng payload**, trả kết quả đã xác nhận theo contract.
5. Với ID trùng nhưng payload khác, trả conflict.
6. Retry chỉ item chưa hoàn tất an toàn, có backoff và giới hạn số lần.
7. Có checkpoint và đối soát cuối job; không gửi lại cả batch đã có một phần commit.

Nếu cần cập nhật cùng document nhiều lần, chọn workflow/version CAS thay vì coi bulk insert là giải pháp tổng quát.

## 19. Chunking và giới hạn batch: cùng một API nhưng nhiều lệnh vật lý

Một bulk logic lớn có thể vượt giới hạn:

- Số lượng thao tác trong batch do server/driver cho phép.
- Kích thước BSON document.
- Kích thước message/command.
- Tài nguyên bộ nhớ client và server.
- Thời gian chạy và timeout của môi trường.
- Tải trên một shard/cluster node.

MongoDB driver có thể tự chia nhóm lệnh phù hợp với giới hạn. Ở tầng ứng dụng cũng có thể chủ động chia chunk để kiểm soát memory, retries, checkpoint và progress.

### 19.1. Chunking với mapping nguyên bản

```text
Original requests:  [0 .. 999]
App chunk A:        original [0 .. 199]
App chunk B:        original [200 .. 399]
...
Mongo error index:  17 trong chunk B
Original index:     mapping của B[17], thông thường 217
```

**Không suy ra 217 bằng phép nhân cố định** nếu chunk đã lọc request sai, deduplicate hoặc reorder. Giữ `List<OriginalRequest> chunkRequests` tương ứng `List<WriteModel> chunkOperations` rồi truy ngược bằng index thật.

### 19.2. Tính số chunk

Nếu có 4.200 operations và chủ động chia mỗi chunk tối đa 200:

\[
\left\lceil \frac{4200}{200} \right\rceil = 21\ \text{chunk}
\]

Nếu chạy 21 chunk đồng thời, từng chunk có rủi ro lỗi/timeout riêng; **ordered(true) trong mỗi chunk không bảo đảm thứ tự giữa các chunk** khi thực thi song song.

Khi thao tác cần thứ tự toàn job, phải serialize các chunk hoặc thay mô hình xử lý. Đừng suy từ `ordered(true)` cục bộ ra thứ tự tổng thể xuyên nhiều `bulkWrite` chạy đồng thời.

### 19.3. Bộ nhớ ứng dụng

Đừng tạo trước vài triệu `Document` và `WriteModel` rồi đưa vào một list khổng lồ. Một pipeline đọc input theo trang, validate, chia chunk và ghi có kiểm soát sẽ tránh quá nhiều object Java, GC pressure và quá tải connection pool.

## 20. Sharding: thứ tự, phân bố và hot shard

Khi collection được sharded, một bulk có thể tác động tới nhiều shard. Tối ưu unordered có thể đem lại lợi ích throughput trong những workload độc lập, nhưng không có một quy tắc “unordered luôn nhanh hơn ordered” cho mọi topology.

Cần cân nhắc:

- Filter của update/delete có đủ thông tin định tuyến hiệu quả theo shard key hay không.
- Chèn có tạo hot shard do khóa tăng dần hoặc phân bố sai không.
- Mỗi operation có thể yêu cầu index/unique constraint phù hợp.
- Transaction xuyên shard tăng chi phí và có giới hạn.
- Retry, chunking và kết quả lỗi phải được đối chiếu ngay cả khi mong muốn một batch logic.

Với sharded collection, **quy tắc uniqueness và việc nhắm đến một shard** có các điều kiện riêng theo thiết kế shard key/MongoDB version. Không giả định một unique index tùy ý được phép trên mọi sharded deployment.

### 20.1. Chọn ordered vì dependency, không phải vì “an toàn hơn mọi mặt”

Ordered dễ suy luận thứ tự các model trong một bulk, nhưng vẫn có partial success khi lỗi. Nếu cần atomicity, hãy chọn transaction. Nếu item độc lập và cần throughput, unordered thường là hướng hợp lý để benchmark.

### 20.2. Nên benchmark gì?

| Metric | Ý nghĩa |
| --- | --- |
| `bulk.items.total` | Số operations logic đầu vào |
| `bulk.items.applied` | Số có bằng chứng thành công theo contract |
| `bulk.items.write_error` | Số lỗi ghi xác định |
| `bulk.items.unknown` | Kết quả chưa đối soát |
| `bulk.duration.p95/p99` | Latency ở cấp lời gọi |
| `bulk.throughput.ops_per_second` | Số operation hoàn tất có thể đo |
| `bulk.retry.count` | Retry đang giúp hay khuếch đại tải |
| `bulk.chunk.count` | Số chunk và size thực tế |
| Pool wait / server CPU / disk IOPS | Nơi đang nghẽn |
| Duplicate key rate | Nguồn input hoặc concurrency có vấn đề |

Không ghi operation ID làm **metric label** có cardinality không giới hạn; sử dụng trace/log bảo vệ phù hợp khi cần đối soát một intent cụ thể.

## 21. Thiết kế API: trả partial success có ích thay vì “500”

Một HTTP API nhận bulk import cần quy định khi nào đã hoàn tất và cách nhận kết quả:

- `COMPLETED`: mọi item có kết quả xác minh.
- `PARTIAL`: có cả item áp dụng và item lỗi theo bằng chứng.
- `PENDING_RECONCILIATION`: còn `UNKNOWN`, cần xử lý bất đồng bộ.
- `REJECTED`: validation thất bại trước khi gửi, tùy chính sách toàn request.

Có thể dùng response chứa `batchId` và `items` như mục 18. Không nhất thiết dùng một status HTTP riêng cho mỗi item; HTTP chỉ bao bọc kết quả toàn request. Mã HTTP `200` hoặc `202` có thể phù hợp tùy việc thực thi đồng bộ/bất đồng bộ; `500` không nên là cách duy nhất thông báo partial success đã được lưu.

### 21.1. Một số nguyên tắc hợp đồng

1. Mỗi input phải có đúng một outcome nếu API hứa per-input reporting.
2. Có `operationId` để retry/đối soát, không chỉ `productId`.
3. Bảo toàn `requestIndex` khi chia chunk.
4. Không báo thành công cho unknown outcomes.
5. Phân biệt `WRITE_ERROR` và `NO_MATCH/CONFLICT`.
6. Không cho phép một lần retry gửi lại toàn bộ batch nếu các item khác đã commit mà thiếu idempotency.
7. Cung cấp endpoint tra `batchId`/progress nếu xử lý bất đồng bộ kéo dài.

### 21.2. Việc bảo mật khi trả kết quả từng item

Không trả nguyên message của `MongoBulkWriteException` ra response, nhất là những field/index có thể chứa email, tên hoặc định danh thuộc tenant khác. Trả một `safeErrorCode` ổn định, ví dụ `DUPLICATE_KEY` hoặc `VALIDATION_FAILED`, và chỉ chia sẻ thông tin chi tiết khi đã qua kiểm tra quyền.

## 22. Hai loại lỗi dễ bị đánh đồng: duplicate và CAS conflict

Giả sử hai yêu cầu cùng tạo một sản phẩm `P-101`; một insert thành công, một insert nhận duplicate key. Đây là **uniqueness conflict**.

Ngược lại, nếu hai yêu cầu cập nhật cùng một document bằng `expectedVersion=7`:

```java
UpdateOneModel<Document> cas = new UpdateOneModel<>(
    Filters.and(
        Filters.eq("_id", "P-101"),
        Filters.eq("version", 7L)
    ),
    Updates.combine(
        Updates.set("name", "Áo navy"),
        Updates.inc("version", 1L)
    )
);
```

Một request có thể match và tăng version; request còn lại **matchCount=0**, thường **không tạo duplicate key error** hay `BulkWriteError`.

Hai trường hợp cần chiến lược báo lỗi khác nhau:

| Vấn đề | Phản hồi kho | Cần ứng dụng làm gì? |
| --- | --- | --- |
| Insert vi phạm `_id`/unique index | Write error (thường code 11000) | Xác định xung đột hay retry cùng intent |
| CAS không match version | Matched count không tăng (trong summary) | Nếu cần per-item, dùng operation-level result hoặc đối soát |
| Update một giá trị như cũ | Có thể matched nhưng không modified | Không coi là lỗi |
| Upsert tạo mới | Có upsert index/ID trong result | Map đúng operation index |
| Timeout sau gửi | Trạng thái có thể chưa rõ | Operation ID, idempotency, readback có bằng chứng |

Với nhiều CAS độc lập cần phản hồi cho từng cái, dùng **nhiều lệnh có kết quả riêng với concurrency giới hạn** có thể tốt hơn dùng bulk một lần rồi tìm cách đoán từ summary.

## 23. Bài tập thực hành

### Bài tập A: ordered insert có duplicate

Collection ban đầu có document `_id=P-2`. Input gồm:

```text
[0] INSERT P-1
[1] INSERT P-2
[2] INSERT P-3
[3] INSERT P-4
```

**Câu hỏi:** với `ordered(true)` và nhận write error index 1, không có write concern/transport error, mô tả kết quả. Nếu gọi lại toàn bộ bằng ID khác để “sửa lỗi”, có thể gặp gì?

**Gợi ý:** P-1 đã được chèn theo mức ACK, P-2 bị duplicate, P-3 và P-4 không được thử. Gửi lại với ID khác có thể tạo trùng thực thể nghiệp vụ; cần xử lý đúng từng item.

### Bài tập B: unordered có hai duplicate

Collection đã có P-2, P-4:

```text
[0] INSERT P-1
[1] INSERT P-2
[2] INSERT P-3
[3] INSERT P-4
```

Lô `ordered(false)` trả lỗi ở index 1 và 3, result `insertedCount=2`.

**Câu hỏi:** nếu không có lỗi khác và ACK đủ, phân loại bốn item ra sao?

**Gợi ý:** P-1 và P-3 APPLIED; P-2 và P-4 WRITE_ERROR. Không được kết luận P-1 thực thi trước P-3.

### Bài tập C: mixed bulk

Input:

```text
[0] UPDATE P-1 WHERE version=1
[1] UPDATE P-2 WHERE version=2
[2] UPDATE P-3 WHERE version=3
```

Result có `matchedCount=2` và `modifiedCount=2`, không có write errors.

**Câu hỏi:** xác định chính xác P-1/P-2/P-3 nào conflict được không? Vì sao?

**Gợi ý:** không. Tổng matched=2 không chứa danh sách index từng update. Nếu API hứa per-item CAS outcome, đổi cơ chế thực thi hoặc thêm operation record/đối soát có bằng chứng.

### Bài tập D: chunk mapping

Original input indices 0..6, nhưng index 2 bị validation reject. Adapter tạo các operation tương ứng input [0,1,3,4,5,6], chia chunk đầu [0,1,3], chunk sau [4,5,6]. Chunk đầu trả error index 2.

**Câu hỏi:** lỗi thuộc original input index nào?

**Gợi ý:** original index **3**, không phải 2. Chỉ số lỗi gắn với operation list đã gửi cho lời gọi chunk đó.

### Bài tập E: write concern timeout

Ứng dụng gửi 50 insert với `WriteConcern.MAJORITY`, driver báo write concern error. Application chưa có thông tin từng item chắc chắn.

**Câu hỏi:** có được trả toàn bộ `FAILED` rồi tự retry bằng ID mới không?

**Gợi ý:** không; primary có thể đã áp dụng một số hoặc tất cả. Giữ trạng thái chưa xác định cho item thiếu bằng chứng, dùng ID/operation ID ổn định, tra nguồn và retry có kiểm soát.

### Bài tập F: transaction nhiều tài liệu

Một nghiệp vụ cần trừ stock ở tài liệu sản phẩm, tạo reservation và ghi outbox event. Nó dùng `ordered(true)`, nhưng insert reservation bị duplicate.

**Câu hỏi:** rủi ro gì còn lại? Có thể dùng `ClientSession.withTransaction` thế nào?

**Gợi ý:** bulk ordered không rollback stock đã giảm. Đưa các thay đổi thuộc MongoDB vào cùng transaction phù hợp, bảo đảm điều kiện tồn kho/idempotency và không phát external side effects bên trong callback retryable.

### Bài tập G: chọn ordered hay unordered

Một job đồng bộ 100.000 hồ sơ độc lập, mỗi hồ sơ có `sourceId` ổn định, các hồ sơ không phụ thuộc nhau. Một số hồ sơ có dữ liệu sai hoặc trùng key.

**Yêu cầu:** chọn chế độ, chunk policy, response contract và phương án đối soát.

**Gợi ý:** `ordered(false)` thường phù hợp để tiếp tục các item hợp lệ; chia chunk có giới hạn, lưu mapping/operation ID và danh sách lỗi từng item, không lặp toàn batch khi một phần đã áp dụng. Kiểm tra write concern, throughput, memory và test kịch bản timeout sau gửi.

## 24. Ma trận kiểm thử integration với MongoDB thật

Một implementation tốt cần các test ngoài unit test.

| Kịch bản | Kỳ vọng |
| --- | --- |
| Ordered insert, unique violation ở index 1 | Index 0 áp dụng; index 1 lỗi; các index sau không được thử |
| Unordered insert, một hoặc nhiều duplicate | Những insert độc lập khác vẫn được thử |
| Unordered có hai insert trùng cùng ID nhưng khác payload | Không phụ thuộc “input đầu luôn thắng” |
| Mixed bulk update có zero matches | Không báo write error cho no-match theo API thường |
| Matched nhưng không modified | Không coi là failure |
| `upsert(true)` | Mapping `getUpserts()` về đúng original index |
| Duplicate unique index ngoài `_id` | Không đồng nhất với retry cùng operation ID |
| Input bị filter trước khi gửi | Error index ánh xạ đúng original index |
| Application chia chunk | Không lặp/mất input index |
| Bulk vượt batch limit vật lý | Không sai mapping khi driver chia nhóm |
| Timeout sau một phần commit | Không báo tất cả thất bại; đối soát |
| Write concern timeout | Phân loại `UNKNOWN` đúng |
| Validation document sai | Báo mã lỗi thích hợp, không retry mù |
| Transaction gặp bulk error | Kiểm tra rollback/abort theo contract |
| Retry callback transaction | Không gửi email/event ngoài transaction hai lần |
| Nhiều writer cùng CAS version | Không gán `APPLIED` chỉ từ matchedCount tổng |
| `w:0` | Không dùng số đếm như acknowledged result |

### 24.1. Unit test mapping lỗi theo index

Có thể tách hàm xử lý mapping thành pure function để kiểm tra mà không cần MongoDB:

```java
@Test
void mapsChunkOperationIndexToOriginalIndex() {
    List<Integer> originalIndices =
        List.of(0, 1, 3);

    int driverErrorIndex = 2;
    int original = originalIndices.get(driverErrorIndex);

    assertEquals(3, original);
}
```

Đây là test nhỏ nhưng tránh một bug nghiêm trọng: trả duplicate error cho sai người/ID khi adapter đã bỏ qua một input.

### 24.2. Test kịch bản hai chế độ

```java
@Test
void unorderedContinuesAfterDuplicate() {
    MongoCollection<Document> c = testCollection();
    c.insertOne(new Document("_id", "P-2"));

    List<WriteModel<Document>> ops = List.of(
        new InsertOneModel<>(new Document("_id", "P-1")),
        new InsertOneModel<>(new Document("_id", "P-2")),
        new InsertOneModel<>(new Document("_id", "P-3"))
    );

    MongoBulkWriteException ex = assertThrows(
        MongoBulkWriteException.class,
        () -> c.bulkWrite(
            ops, new BulkWriteOptions().ordered(false)
        )
    );

    assertEquals(1, ex.getWriteErrors().size());
    assertEquals(1, ex.getWriteErrors().get(0).getIndex());

    assertNotNull(c.find(Filters.eq("_id", "P-1")).first());
    assertNotNull(c.find(Filters.eq("_id", "P-3")).first());
}
```

`testCollection()` là helper do test setup cung cấp, cần tách collection cho từng lần chạy. Ví dụ giả định không có lỗi môi trường và có unique `_id` như MongoDB mặc định.

### 24.3. Test failover và partial response

Chỉ mock exception sau lời gọi không đủ để chứng minh trạng thái sau khi **server đã áp dụng rồi response mất**. Trong môi trường integration phù hợp, dùng failpoint/network fault injection để tạo:

1. Lỗi trước khi gửi lệnh.
2. Lỗi sau khi server áp dụng một số operations.
3. Lỗi ở pha write concern acknowledgement.
4. Failover/stepdown giữa các nhóm lệnh.
5. Retry tự động ở driver và retry bổ sung ở application nếu có.

Ghi trace operation ID và kiểm tra số document thực tế, không chỉ test rằng Java bắt được exception.

## 25. Checklist review code bulk write

Trước khi merge, hãy trả lời:

1. **Bulk này gồm những loại model nào?** Insert, update, replace, delete, updateMany?
2. **Item có độc lập không?** Nếu không, có cần ordered hoặc transaction?
3. **Chế độ `ordered` có được nêu rõ?** Nếu bỏ trống, đã biết default?
4. **Các thao tác cùng ID có thể xuất hiện nhiều lần không?** Nếu có, thứ tự có ý nghĩa gì?
5. **Có yêu cầu atomicity toàn lô không?** Nếu có, bulk không transaction là chưa đủ.
6. **Write concern nào đang dùng?** Có acknowledgment đủ để đối soát?
7. **Ứng dụng có bắt `MongoBulkWriteException` không?** Có kiểm tra `getWriteErrors()`, `getWriteConcernError()` và summary?
8. **Error index được map về input gốc ra sao?** Có filter/chunk/reorder?
9. **Không match có bị coi nhầm write error không?** `matchedCount` chỉ là tổng.
10. **`modifiedCount` có bị dùng để suy luận item nào thành công không?**
11. **Upsert index được map đúng không?** Có xử lý upsert ID?
12. **Transport/timeout có trạng thái `UNKNOWN` không?**
13. **Retry có idempotency key/operation ID ổn định không?** Có giới hạn deadline/backoff?
14. **Driver retry, Spring Retry hoặc gateway có lồng nhau không?**
15. **Lô có được chia theo kích thước/byte và kiểm soát concurrency không?**
16. **Unique index, validation và quyền theo tenant đã kiểm tra trước gửi chưa?**
17. **Có log mã lỗi an toàn và metrics per-item không?**
18. **Có integration test ordered/unordered, duplicate, write concern và failover không?**
19. **Có phân biệt “nguồn đã commit” với “Redis/Cassandra/Neo4j đã đồng bộ” không?**
20. **Có cơ chế checkpoint/đối soát cho lô không thể hoàn tất ngay không?**

## 26. Ghi nhớ

- **`ordered(true)`** thực hiện thao tác theo thứ tự và dừng tại write error đầu tiên trong luồng xử lý bình thường; thay đổi trước lỗi **không tự rollback**.
- **`ordered(false)`** tiếp tục cố gắng các thao tác khác và có thể đổi thứ tự thực thi; chỉ dùng khi các thao tác không phụ thuộc thứ tự.
- **Bulk không mặc nhiên là transaction.** Muốn all-or-nothing cho nhiều document, dùng transaction MongoDB phù hợp và cân nhắc chi phí.
- **`BulkWriteResult` là kết quả tổng hợp.** Inserted/matched/modified/deleted counts không tự chỉ ra mọi item thành công hay conflict.
- **`MongoBulkWriteException` mang write errors theo operation index**, có thể có write concern error và kết quả tổng hợp; phải giữ mapping về original request index.
- **Update/replace không match không nhất thiết là write error.** Không suy luận `NO_MATCH` từng item từ matchedCount tổng.
- **Write concern timeout hoặc network timeout không chứng minh thao tác chưa commit.** Dùng `UNKNOWN`, operation ID, idempotency và reconciliation.
- **Không retry mù toàn lô** sau khi một phần đã áp dụng, nhất là khi ID được tạo lại hoặc operation không idempotent.
- **Chia chunk có giới hạn**, kiểm soát concurrency, hiểu driver batching và giữ mapping từ mỗi error về đúng input.
- **Chọn ordered/unordered theo phụ thuộc nghiệp vụ, không chỉ theo tốc độ.** Benchmark và kiểm thử tình huống duplicate, partial failure, failover trên topology triển khai.
