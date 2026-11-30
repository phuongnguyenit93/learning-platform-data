# Đọc hoặc ghi nhiều khóa và quy tắc đối chiếu từng kết quả

## 1. Vì sao thao tác nhiều khóa cần một hợp đồng riêng?

Trong ứng dụng Java dùng MongoDB, Redis, Cassandra hoặc Neo4j, một thao tác đọc nhiều mã sản phẩm có thể trông đơn giản: nhận danh sách ID, trả danh sách sản phẩm. Nhưng kết quả thực tế có thể **không cùng số phần tử**, **không cùng thứ tự**, có **ID lặp**, có bản ghi **không tồn tại**, hoặc một phần các thao tác ghi đã hoàn thành trước khi lỗi xảy ra.

Xét yêu cầu lấy bốn sản phẩm:

```text
Đầu vào (theo vị trí):
[0] P-10
[1] P-99
[2] P-10
[3] P-20

Kho dữ liệu đang có: P-10, P-20; không có P-99.
```

Một `Map<String, Product>` chứa `P-10` và `P-20` có thể hữu ích cho tra cứu nội bộ, nhưng **không trực tiếp biểu diễn kết quả tương ứng với bốn lần yêu cầu**: hai vị trí 0 và 2 cùng hỏi `P-10`, còn vị trí 1 phải được trả một trạng thái “không tồn tại” có chủ đích.

Ở chiều ghi, vấn đề khó hơn: nếu gửi một lô 100 thao tác, xảy ra timeout sau 60 thao tác thì có thể không biết chắc thao tác nào được server áp dụng. Trả “100 thành công” hoặc “100 thất bại” đều có thể làm sai nghiệp vụ.

Bài thuộc chương **Thao tác đọc ghi** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`, tập trung vào thiết kế kết quả theo từng khóa trong ứng dụng Java khi dùng các mô hình lưu trữ NoSQL: document (MongoDB), key–value (Redis), wide-column (Cassandra) và graph (Neo4j).

Sau bài học, người học có thể:

- Phân biệt **multi-get**, **batch/pipeline**, **bulk write**, **truy vấn nhiều khóa** và **giao dịch**.
- Đối chiếu từng kết quả với đầu vào bằng **vị trí**, **khóa nghiệp vụ** hoặc **operation ID** phù hợp.
- Biểu diễn tường minh `FOUND`, `NOT_FOUND`, `APPLIED`, `CONFLICT`, `FAILED` và `UNKNOWN`.
- Xử lý đầu vào lặp, kết quả thiếu, kết quả thừa và truy vấn trả bản ghi sai thứ tự.
- Thiết kế retry/idempotency, batch size, concurrency và kiểm tra sau khi mất kết nối.

## 2. Bốn kiểu thao tác thường bị gộp thành “batch”

| Hình thức | Ý nghĩa | Điều **không** được tự suy ra |
| --- | --- | --- |
| **Multi-get / multi-key read** | Một lời gọi hoặc một truy vấn lấy nhiều giá trị theo khóa | Không chắc giữ thứ tự, không chắc trả đủ phần tử cho khóa thiếu |
| **Pipeline / async fan-out** | Gửi nhiều lệnh riêng với ít lần chờ hoặc có concurrency | Không biến các lệnh thành một giao dịch nguyên tử |
| **Bulk write / batched operations** | Gửi một tập thao tác ghi qua API gom lô | Không mặc nhiên mỗi thao tác đều thành công hoặc có kết quả riêng đầy đủ |
| **Transaction** | Nhóm các thay đổi có ngữ nghĩa commit/rollback do kho cung cấp | Không tự mở rộng qua các kho khác hoặc sang mọi partition/node |

Ví dụ:

- Redis `MGET` trả giá trị tương ứng nhiều khóa trong một lệnh; Redis `MSET` ghi nhiều khóa theo ngữ nghĩa lệnh Redis khi được thực thi hợp lệ tại cùng một server/slot.
- MongoDB `find(Filters.in(...))` là truy vấn lấy các tài liệu có khóa thuộc tập được yêu cầu; `bulkWrite` gom nhiều thao tác ghi.
- Cassandra thường tối ưu truy vấn theo partition key; hàng loạt `SELECT` theo nhiều partition có thể được thực hiện bất đồng bộ có giới hạn, không nên mặc định dùng một `BATCH` để tăng tốc đọc/ghi tùy ý.
- Neo4j dùng `UNWIND` để chuyển danh sách đầu vào thành các hàng cho Cypher; các thao tác ghi có thể nằm trong một transaction Neo4j hoặc được chia thành nhiều transaction.

**Từ khóa “batch” mô tả cách gửi công việc, không đủ để mô tả tính nguyên tử, thứ tự hay khả năng khôi phục.** Cần ghi rõ hợp đồng của thao tác cụ thể.

## 3. Định nghĩa kết quả theo từng lần yêu cầu

### 3.1. Không dùng vị trí trong danh sách kết quả làm suy đoán

Một API mong đợi danh sách:

```text
input  = ["P-10", "P-99", "P-20"]
output = [Product(P-20), Product(P-10)]
```

Nếu ứng dụng “zip” hai danh sách theo chỉ số, nó sẽ gán sai P-20 cho P-10. Sai lầm này phổ biến khi truy vấn `IN` ở kho tài liệu hoặc đồ thị: cơ sở dữ liệu **không bảo đảm trả theo thứ tự danh sách khóa đầu vào** trừ khi hợp đồng/câu truy vấn nói rõ.

Cách an toàn là giữ **requestIndex** và **key** như thông tin đầu vào, rồi ánh xạ kết quả dựa trên định danh đáng tin cậy.

### 3.2. Hợp đồng Java minh họa

```java
public record KeyRequest(int requestIndex, String key) {
    public KeyRequest {
        if (requestIndex < 0) {
            throw new IllegalArgumentException("Negative request index");
        }
        if (key == null || key.isBlank()) {
            throw new IllegalArgumentException("Missing key");
        }
    }
}

public enum ReadStatus {
    FOUND,
    NOT_FOUND,
    FAILED
}

public record ReadItem<T>(
    int requestIndex,
    String key,
    ReadStatus status,
    T value,
    String errorCode
) {
    public ReadItem {
        if (status == ReadStatus.FOUND && value == null) {
            throw new IllegalArgumentException("FOUND needs value");
        }
        if (status != ReadStatus.FOUND && value != null) {
            throw new IllegalArgumentException(
                "Only FOUND may carry value"
            );
        }
    }
}
```

Đây là DTO minh họa cho port/application, không phải lớp của driver. `errorCode` chỉ dùng mã lỗi ổn định đã được phân loại, không mang mật khẩu, URI, stack trace hay payload nhạy cảm. Trong production, nên quy định thêm tính hợp lệ giữa status và `errorCode`.

Ví dụ kết quả cho đầu vào ở phần 1:

| requestIndex | key | status | value |
| ---: | --- | --- | --- |
| 0 | P-10 | `FOUND` | Product(P-10) |
| 1 | P-99 | `NOT_FOUND` | `null` |
| 2 | P-10 | `FOUND` | Product(P-10) |
| 3 | P-20 | `FOUND` | Product(P-20) |

Nếu cùng một khóa được hỏi hai lần, kết quả có thể chia sẻ cùng object bất biến khi đã đọc một lần, nhưng **mỗi lần yêu cầu vẫn có một `ReadItem` riêng**.

### 3.3. Hợp đồng ở chiều ghi

Khi ghi, một request cần có **operation ID** để theo dõi riêng với khóa. Ví dụ hai yêu cầu ghi cùng `P-10` ở hai thời điểm là hai thao tác, dù cùng khóa.

```java
public record WriteRequest(
    int requestIndex,
    String key,
    String operationId,
    long expectedVersion,
    String newName
) {}

public enum WriteStatus {
    APPLIED,       // Có bằng chứng thao tác đã được áp dụng
    NOT_FOUND,     // Không có đối tượng đáp ứng điều kiện tìm
    CONFLICT,      // Điều kiện phiên bản/duy nhất không thỏa
    REJECTED,      // Dữ liệu/điều kiện nghiệp vụ bị từ chối
    FAILED,        // Đã biết thao tác không được áp dụng
    UNKNOWN        // Chưa chứng minh được đã áp dụng hay chưa
}

public record WriteItem(
    int requestIndex,
    String key,
    String operationId,
    WriteStatus status,
    String errorCode
) {}
```

`UNKNOWN` đặc biệt quan trọng sau **network timeout hoặc mất phản hồi**: request đã đến server và commit hay chưa có thể chưa rõ. Không ghi đè trạng thái này thành `FAILED` chỉ để đơn giản hóa giao diện.

**Chú ý:** `FAILED` chỉ nên dùng khi có bằng chứng không áp dụng; một số lỗi là lỗi toàn lô và trạng thái từng dòng phải để `UNKNOWN` cho đến khi xác minh.

## 4. Tiền xử lý đầu vào: trùng khóa, thiếu khóa, kích thước lô

Trước khi gọi driver, hãy quyết định rõ chính sách:

1. **Khóa có được phép lặp?** Với đọc, có thể cho phép rồi truy vấn một lần và tái tạo kết quả cho từng vị trí. Với ghi nhiều thay đổi của cùng khóa, thứ tự có thể làm thay đổi ý nghĩa: cần cấm, hợp nhất theo quy tắc hoặc thực thi tuần tự theo thứ tự được công bố.
2. **Vị trí có ổn định?** Chỉ số `requestIndex` nên được tạo ở ranh giới API trước khi chia chunk hoặc retry, không tạo lại trong từng chunk.
3. **Dữ liệu không hợp lệ được xử lý thế nào?** Nếu một khóa rỗng, quyết định từ chối cả request hay ghi `REJECTED` riêng cho vị trí đó.
4. **Có giới hạn kích thước?** Đặt tối đa số khóa/lô, tổng byte, số lệnh in-flight và thời gian chạy; một request chứa hàng triệu khóa không nên lập tức tạo hàng triệu future.
5. **Có yêu cầu snapshot nhất quán?** Đọc nhiều khóa lúc có ghi đồng thời có thể thấy dữ liệu tại các thời điểm khác nhau. Đọc “cùng lúc” không có nghĩa là snapshot toàn hệ.

Ví dụ tạo danh sách khóa duy nhất nhưng giữ nguyên các request:

```java
List<KeyRequest> requests = List.of(
    new KeyRequest(0, "P-10"),
    new KeyRequest(1, "P-99"),
    new KeyRequest(2, "P-10"),
    new KeyRequest(3, "P-20")
);

List<String> uniqueKeys = requests.stream()
    .map(KeyRequest::key)
    .distinct()
    .toList();

// Truy vấn uniqueKeys; sau đó dựng lại theo requests.
```

Chỉ deduplicate khi nó **không làm đổi ngữ nghĩa**. Một lệnh tăng bộ đếm được gửi hai lần có thể có ý nghĩa khác một lần; không được tự động loại bỏ vì khóa trùng.

## 5. Redis: `MGET` có đối chiếu theo vị trí, `MSET` có ranh giới riêng

### 5.1. Đọc nhiều khóa bằng Lettuce

Với Redis string values, `MGET` trả một kết quả cho mỗi khóa đầu vào, theo đúng thứ tự khóa đã đưa vào lệnh; khóa không tồn tại hoặc không chứa giá trị string phù hợp có kết quả rỗng theo ngữ nghĩa `MGET`.

Ví dụ Java với Lettuce sync commands, đã có kết nối Redis được quản lý ở infrastructure:

```java
import io.lettuce.core.KeyValue;
import io.lettuce.core.api.sync.RedisCommands;

static List<ReadItem<String>> readRedis(
    RedisCommands<String, String> redis,
    List<KeyRequest> requests
) {
    String[] keys = requests.stream()
        .map(KeyRequest::key)
        .toArray(String[]::new);

    List<KeyValue<String, String>> raw = redis.mget(keys);

    if (raw.size() != requests.size()) {
        throw new IllegalStateException("Unexpected MGET result count");
    }

    List<ReadItem<String>> out = new ArrayList<>();
    for (int i = 0; i < raw.size(); i++) {
        KeyRequest req = requests.get(i);
        KeyValue<String, String> entry = raw.get(i);

        if (!req.key().equals(entry.getKey())) {
            throw new IllegalStateException("MGET alignment mismatch");
        }

        if (entry.hasValue()) {
            out.add(new ReadItem<>(
                req.requestIndex(),
                req.key(),
                ReadStatus.FOUND,
                entry.getValue(),
                null
            ));
        } else {
            out.add(new ReadItem<>(
                req.requestIndex(),
                req.key(),
                ReadStatus.NOT_FOUND,
                null,
                null
            ));
        }
    }
    return out;
}
```

Ví dụ này cố ý truyền **cả khóa trùng** để Redis trả lại kết quả cho từng vị trí. Với request lớn, vẫn phải chia lô và giữ ánh xạ chỉ số ban đầu. Cần phân biệt **cache miss thực sự** với key tồn tại nhưng có kiểu dữ liệu khác kiểu string: nếu điều đó có thể xảy ra, ứng dụng cần quy ước namespace/type hoặc kiểm tra bổ sung; không suy luận rằng `nil` luôn chứng minh key chưa từng tồn tại.

**Redis Cluster:** lệnh nhiều khóa có ràng buộc về hash slot. Không nên mặc định một `MGET` lớn có thể truy cập tùy ý các khóa trên mọi node bằng cùng ngữ nghĩa; cách driver cluster hỗ trợ cross-slot có thể khác nhau theo API/phiên bản. Nếu cần thao tác nguyên tử nhiều khóa, các khóa phải nằm ở cùng phạm vi mà Redis hỗ trợ, thường là cùng hash slot; cân nhắc hash tags và ảnh hưởng phân bố tải.

### 5.2. Ghi nhiều khóa: `MSET` không giống pipeline

Lettuce có thể gọi:

```java
Map<String, String> values = Map.of(
    "product:P-10", "{\"name\":\"Áo xanh\"}",
    "product:P-20", "{\"name\":\"Áo đen\"}"
);

String reply = redis.mset(values); // Redis trả OK khi lệnh thành công.
```

Trong trường hợp Redis thực thi `MSET` hợp lệ trên một phạm vi server/slot, việc thiết lập các khóa là một **lệnh nguyên tử theo ngữ nghĩa của Redis**. Nhưng điều đó không phải transaction xuyên MongoDB, Cassandra hay Neo4j. `MSET` cũng không giải quyết yêu cầu “mỗi khóa thành công hay thất bại riêng”: kết quả lệnh không chứa danh sách trạng thái theo từng khóa.

Ngược lại, gửi `SET` từng khóa bằng pipeline có thể giảm chi phí round trip, nhưng các lệnh vẫn có khả năng được thực thi riêng và bị lỗi/timeout vào những thời điểm khác nhau. Cần giữ mỗi future/response tương ứng đúng `requestIndex` và **không đánh đồng gửi lệnh thành công với server xác nhận ghi thành công**.

Nếu cần TTL riêng cho từng khóa, `MSET` không thay thế trực tiếp chuỗi `SET ... EX` theo từng khóa. Kiểm tra ngữ nghĩa TTL của từng lựa chọn trước khi dùng cho cache.

### 5.3. Trạng thái sau timeout

Một `MGET` timeout thường có thể retry khi nghiệp vụ chấp nhận biến động dữ liệu giữa hai lần đọc. Với `MSET` hay chuỗi `SET`, client bị mất phản hồi có thể **không biết chắc server đã ghi hay chưa**. Ghi cùng giá trị bằng lệnh idempotent có thể được thử lại theo chính sách phù hợp, nhưng thao tác như `INCR` không thể lặp mù nếu một lần tăng thêm là quan trọng.

## 6. MongoDB: `$in` không giữ vị trí, `bulkWrite` không trả từng thành công

### 6.1. Đọc theo nhiều `_id` và dựng lại kết quả

MongoDB có thể tìm tất cả sản phẩm có `_id` thuộc một danh sách:

```java
List<Document> found = products.find(
    Filters.in("_id", uniqueKeys)
).into(new ArrayList<>());
```

Kết quả truy vấn có thể chỉ chứa các tài liệu tồn tại; **không có cam kết trả cùng thứ tự `uniqueKeys`**. Cách đúng là lập một bảng tra theo `_id`, rồi dựng lại đúng các vị trí yêu cầu:

```java
static List<ReadItem<Document>> readMongo(
    MongoCollection<Document> products,
    List<KeyRequest> requests
) {
    List<String> keys = requests.stream()
        .map(KeyRequest::key)
        .distinct()
        .toList();

    Map<String, Document> byId = new HashMap<>();
    for (Document doc : products.find(Filters.in("_id", keys))) {
        String id = doc.getString("_id");

        if (byId.putIfAbsent(id, doc) != null) {
            throw new IllegalStateException(
                "Duplicate _id in query result"
            );
        }
    }

    List<ReadItem<Document>> results = new ArrayList<>();
    for (KeyRequest req : requests) {
        Document value = byId.get(req.key());
        results.add(new ReadItem<>(
            req.requestIndex(),
            req.key(),
            value == null ? ReadStatus.NOT_FOUND : ReadStatus.FOUND,
            value,
            null
        ));
    }
    return results;
}
```

Giả định `_id` là chuỗi theo schema của module và có chỉ mục duy nhất mặc định. Nếu mapper bị lỗi khi giải mã một tài liệu, đó là **lỗi dữ liệu/adapter**, không nên chuyển thành `NOT_FOUND`. Nếu cả truy vấn thất bại, tùy contract có thể trả lỗi toàn lô hoặc `FAILED` cho từng request; không giả định MongoDB trả một nửa danh sách thành công rồi hoàn tất bình thường.

Nếu output chỉ cần một số trường, dùng projection để giảm dữ liệu truyền, nhưng bảo đảm vẫn có trường ID dùng đối chiếu. Với số lượng key lớn, chia batch có giới hạn thay vì tạo biểu thức `$in` không kiểm soát.

### 6.2. Ghi nhiều tài liệu bằng `bulkWrite`

MongoDB Java Driver cho phép gửi nhiều thao tác trong một batch:

```java
List<WriteRequest> requests = ...; // Đã validate.
List<WriteModel<Document>> operations = new ArrayList<>();

for (WriteRequest req : requests) {
    Document replacement = new Document("_id", req.key())
        .append("name", req.newName())
        .append("version", req.expectedVersion() + 1);

    operations.add(new ReplaceOneModel<>(
        Filters.and(
            Filters.eq("_id", req.key()),
            Filters.eq("version", req.expectedVersion())
        ),
        replacement,
        new ReplaceOptions().upsert(false)
    ));
}

BulkWriteResult summary = products.bulkWrite(
    operations,
    new BulkWriteOptions().ordered(false)
);
```

Đây là **minh họa cách ghép lệnh**; chưa phải adapter đầy đủ để phân loại từng `WriteItem`. Với `upsert(false)`, một `replaceOne` không match (vì không có ID hoặc version sai) có thể là **một thao tác không sửa gì mà không phát sinh lỗi**. Vì vậy `summary.getModifiedCount()` không cho biết chính xác yêu cầu nào bị `NOT_FOUND` hay `CONFLICT`. Cần thiết kế trước điều kiện ghi, đối soát trạng thái hoặc dùng kết quả riêng của từng lệnh khi nghiệp vụ cần phân loại.

Với `ordered(false)`, các thao tác có thể được server/driver thực hiện không theo thứ tự đầu vào; lỗi một thao tác không tự ngăn những thao tác khác được thử. **Nếu cùng khóa xuất hiện nhiều lần trong lô, không thể dựa vào thứ tự đầu vào để suy luận kết quả cuối.** Hãy từ chối trùng khóa hoặc quy định một workflow tuần tự phù hợp.

Với `ordered(true)`, driver cố gắng thực hiện theo thứ tự và dừng ở lỗi được báo; tuy vậy một lần timeout hoặc gián đoạn mạng vẫn có thể khiến trạng thái sau cùng chưa rõ. Bulk write không tự tạo transaction nhiều tài liệu. Nếu cần transaction MongoDB cho nhiều tài liệu, dùng session/transaction phù hợp và chấp nhận chi phí; không suy ra rằng MongoDB transaction bao gồm Redis hay Neo4j.

### 6.3. Lỗi theo chỉ số thao tác

Một số lỗi bulk write chứa **chỉ số thao tác** so với danh sách các `WriteModel` đã gửi, chẳng hạn trong `MongoBulkWriteException.getWriteErrors()`. Chỉ số này rất hữu ích nếu adapter duy trì:

```text
originalRequestIndex -> chunkIndex -> bulkOperationIndex
```

Nhưng danh sách lỗi **không đương nhiên là bảng trạng thái của mọi thao tác**. Thao tác không xuất hiện trong error list có thể đã thành công, bị bỏ qua theo chế độ ordered, không match, hoặc có kết quả chưa rõ khi mất kết nối. Luôn phân biệt:

- Lỗi đã được server báo tại một chỉ số cụ thể.
- Điều kiện cập nhật không match nhưng không được coi là write error.
- Kết quả tổng hợp các thao tác đã được acknowledgment.
- Trạng thái **UNKNOWN** sau lỗi transport hoặc write concern không đủ xác nhận.

Một cách chắc chắn cho ghi cần xác minh riêng là sử dụng **operation ID/idempotency key**, điều kiện phiên bản và bản ghi kết quả bền vững để nhận lại trạng thái sau retry.

## 7. Cassandra: fan-out có giới hạn thay vì giả định “batch là nhanh”

### 7.1. Đọc từ nhiều partition key

Giả sử bảng:

```sql
CREATE TABLE product_snapshot_by_id (
    product_id text PRIMARY KEY,
    name text,
    version bigint
);
```

Truy vấn chuẩn cho một khóa phân vùng:

```sql
SELECT product_id, name, version
FROM product_snapshot_by_id
WHERE product_id = ?;
```

Nếu đầu vào có nhiều `product_id`, một phương án là phát các truy vấn theo khóa **bất đồng bộ nhưng có giới hạn concurrency**. Cassandra tối ưu theo partition key; không nên mặc định một truy vấn `IN` trên rất nhiều partition hoặc `BATCH` sẽ tốt hơn.

### 7.2. Ví dụ Java Driver 4.x trả kết quả theo từng input

```java
record CassandraRow(String id, String name, long version) {}

static CompletionStage<List<ReadItem<CassandraRow>>> readCassandra(
    CqlSession session,
    PreparedStatement statement,
    List<KeyRequest> requests
) {
    List<CompletableFuture<ReadItem<CassandraRow>>> futures =
        new ArrayList<>();

    for (KeyRequest req : requests) {
        BoundStatement bound = statement.bind(req.key());

        CompletableFuture<ReadItem<CassandraRow>> future =
            session.executeAsync(bound)
                .handle((result, error) -> {
                    if (error != null) {
                        return new ReadItem<CassandraRow>(
                            req.requestIndex(),
                            req.key(),
                            ReadStatus.FAILED,
                            null,
                            "CASSANDRA_READ_FAILED"
                        );
                    }

                    Iterator<Row> rows =
                        result.currentPage().iterator();

                    if (!rows.hasNext()) {
                        return new ReadItem<CassandraRow>(
                            req.requestIndex(),
                            req.key(),
                            ReadStatus.NOT_FOUND,
                            null,
                            null
                        );
                    }

                    Row row = rows.next();
                    CassandraRow value = new CassandraRow(
                        row.getString("product_id"),
                        row.getString("name"),
                        row.getLong("version")
                    );

                    return new ReadItem<>(
                        req.requestIndex(),
                        req.key(),
                        ReadStatus.FOUND,
                        value,
                        null
                    );
                }).toCompletableFuture();

        futures.add(future);
    }

    return CompletableFuture.allOf(
        futures.toArray(new CompletableFuture[0])
    ).thenApply(ignored ->
        futures.stream()
            .map(CompletableFuture::join)
            .toList()
    );
}
```

Ở ví dụ, `statement` là prepared statement của `SELECT` đã được tạo một lần, `CqlSession` được dùng chung. **Mã chỉ phù hợp với lô nhỏ đã được giới hạn bên ngoài**; phát ngay 100.000 future có thể làm nghẽn ứng dụng và cluster. Trong production, dùng semaphore/asynchronous limiter, chia chunk, queue có backpressure và deadline phù hợp; lựa chọn concurrency bằng benchmark.

Hàm trả danh sách đúng thứ tự `requests` vì duyệt danh sách `futures` ban đầu, **không phụ thuộc** thứ tự các request hoàn tất. Khi không có kết quả, `NOT_FOUND`; khi một request lỗi, giữ `FAILED` tại chính vị trí đó. Đối với bảng có một dòng theo primary key, `currentPage()` đủ để xác định một hàng tồn tại; với truy vấn nhiều hàng, adapter phải xử lý paging và contract trả nhiều kết quả.

### 7.3. Vì sao không dùng CQL `BATCH` làm batch tổng quát?

Cassandra `BATCH` là cơ chế nhóm các mutation, không phải công cụ cải thiện throughput cho mọi tập khóa độc lập. Batch trải rộng nhiều partition có thể tốn phối hợp và tăng tải. Logged batch có các đảm bảo riêng về áp dụng mutation nhưng **không giống giao dịch SQL cô lập tuyệt đối**; người đọc có thể quan sát các thay đổi ở thời điểm khác nhau theo mô hình consistency và kiến trúc hệ thống.

Nếu cần ghi nhiều sự kiện độc lập, thường xem xét prepared statements với concurrency được giới hạn và ID ổn định cho từng sự kiện; nếu phải nhóm nhiều mutation liên quan chặt chẽ, cần đọc rõ tính chất batch, partition, timeout và tính idempotent của thao tác.

Với mỗi ghi theo ID, kết quả acknowledgment phụ thuộc **consistency level** cấu hình (`ONE`, `LOCAL_QUORUM`, v.v.), không tự đồng nghĩa “mọi replica đều đã có dữ liệu”. Sau timeout, ghi có thể vẫn đã áp dụng ở một số replica; không tự biến timeout thành `FAILED`.

## 8. Neo4j: `UNWIND` tạo hàng từ input, `OPTIONAL MATCH` giữ khóa thiếu

### 8.1. Truy vấn nhiều ID vẫn phải bảo đảm đối chiếu

Nếu dùng:

```cypher
MATCH (p:Product)
WHERE p.id IN $ids
RETURN p.id AS id, p.name AS name
```

truy vấn chỉ trả các node tìm thấy, có thể không giữ thứ tự và không lặp theo số lần xuất hiện của ID trong `$ids`. Nếu cần một kết quả cho **mỗi vị trí đầu vào**, có thể truyền object mang `idx` và dùng `UNWIND`:

```cypher
UNWIND $requests AS req
OPTIONAL MATCH (p:Product {id: req.id})
RETURN req.idx AS idx,
       req.id AS requestedId,
       p.id AS foundId,
       p.name AS name
ORDER BY idx
```

Nhờ `OPTIONAL MATCH`, vị trí không tìm thấy trả `null` cho `foundId`. Vì vậy ứng dụng có thể tạo `NOT_FOUND` đúng tại vị trí đó.

**Điều kiện cần:** có ràng buộc duy nhất phù hợp trên `Product.id` để một ID không khớp nhiều node. Nếu không, `OPTIONAL MATCH` có thể làm tăng số hàng và phá giả định “mỗi request có một kết quả”.

```cypher
CREATE CONSTRAINT product_id_unique IF NOT EXISTS
FOR (p:Product)
REQUIRE p.id IS UNIQUE
```

### 8.2. Ví dụ Java với Neo4j Driver

```java
record GraphReadRow(
    int requestIndex,
    String requestedId,
    String foundName
) {}

static List<GraphReadRow> readNeo4j(
    Driver driver,
    List<KeyRequest> requests
) {
    List<Map<String, Object>> args = requests.stream()
        .map(req -> Map.<String, Object>of(
            "idx", req.requestIndex(),
            "id", req.key()
        ))
        .toList();

    String cypher = """
        UNWIND $requests AS req
        OPTIONAL MATCH (p:Product {id: req.id})
        RETURN req.idx AS idx, req.id AS requestedId,
               p.name AS name
        ORDER BY idx
        """;

    try (Session session = driver.session()) {
        return session.executeRead(tx ->
            tx.run(cypher, Map.of("requests", args))
              .list(record -> new GraphReadRow(
                  record.get("idx").asInt(),
                  record.get("requestedId").asString(),
                  record.get("name").isNull()
                      ? null
                      : record.get("name").asString()
              ))
        );
    }
}
```

Đoạn mã trả tên `null` nếu thuộc tính thiếu **hoặc** node không tồn tại, nên nếu tên có thể hợp lệ là null, ứng dụng phải đọc thêm `p.id` để phân biệt `NOT_FOUND` với “node tồn tại nhưng thiếu tên”. Trong production, trả `foundId` và phân loại theo `foundId == null`, đồng thời kiểm tra cardinality/ID yêu cầu. Ví dụ này giữ trọng tâm ở cách gắn `idx`; nó không thay thế phần kiểm chứng dữ liệu sau truy vấn.

### 8.3. Ghi nhiều khóa trong Cypher

```cypher
UNWIND $requests AS req
MERGE (p:Product {id: req.id})
SET p.name = req.name,
    p.version = req.version
RETURN req.idx AS idx, p.id AS id
```

Một lệnh như trên chạy trong transaction Neo4j có ngữ nghĩa commit/rollback của transaction đó; nếu một lỗi làm transaction rollback, **các hàng `RETURN` được tính trước đó không phải bằng chứng đã commit**. Chỉ báo `APPLIED` sau khi transaction thành công và ngữ nghĩa từng item đã được kiểm chứng.

Nếu nhiều item có cùng ID, `MERGE`/`SET` có thể cập nhật cùng node nhiều lần; đừng coi thứ tự các hàng do `UNWIND` tạo là một cam kết nghiệp vụ nếu chưa thiết kế kiểm soát. Với xung đột version, dùng điều kiện cập nhật hoặc logic có transaction và xác minh; chỉ `MERGE` theo ID không ngăn ghi đè phiên bản mới bằng phiên bản cũ.

Lô quá lớn làm tăng thời gian giữ transaction, memory và lock. Có thể chia thành transaction nhỏ có `operationId`, nhưng khi chia chunk thì tính nguyên tử chỉ nằm trong từng transaction.

## 9. Quy tắc tổng hợp kết quả: một input, một outcome

Sau khi kết thúc đọc/ghi, adapter cần xây một báo cáo đầy đủ. Hãy coi những trường hợp sau là các invariant quan trọng:

1. **Đầy đủ vị trí:** mỗi `requestIndex` đầu vào có đúng một kết quả tương ứng, trừ khi API công bố lỗi toàn request.
2. **Không phát sinh vị trí lạ:** kết quả không có chỉ số ngoài tập input.
3. **Khớp khóa:** `result.key` bằng `request.key` tại chỉ số đó.
4. **Phân biệt thiếu với thất bại:** bản ghi không tồn tại không đồng nghĩa truy vấn lỗi.
5. **Không tự giả định thành công khi mất phản hồi:** write timeout có thể cần `UNKNOWN`.
6. **Không làm mất khóa trùng:** đọc nhiều lần cùng khóa vẫn có outcome cho từng lần.
7. **Không che xung đột:** ghi với `expectedVersion` sai phải là `CONFLICT`, không phải `APPLIED` vì request đã được gửi.

### 9.1. Kiểm tra kết quả khi adapter trả về

```java
static <T> void validateReadResults(
    List<KeyRequest> input,
    List<ReadItem<T>> output
) {
    if (input.size() != output.size()) {
        throw new IllegalStateException("Result count mismatch");
    }

    Map<Integer, KeyRequest> expected = new HashMap<>();
    for (KeyRequest req : input) {
        if (expected.putIfAbsent(
            req.requestIndex(), req
        ) != null) {
            throw new IllegalArgumentException(
                "Duplicate requestIndex"
            );
        }
    }

    Set<Integer> seen = new HashSet<>();
    for (ReadItem<T> item : output) {
        KeyRequest req = expected.get(item.requestIndex());
        if (req == null ||
            !req.key().equals(item.key()) ||
            !seen.add(item.requestIndex())) {
            throw new IllegalStateException(
                "Unexpected, mismatched or repeated result"
            );
        }
    }

    if (seen.size() != expected.size()) {
        throw new IllegalStateException("Missing result positions");
    }
}
```

Hàm không đòi hỏi output phải cùng thứ tự input; nó kiểm chứng **định danh đối chiếu**. Để API trả lại đúng thứ tự yêu cầu, có thể sắp xếp kết quả theo `requestIndex` **nếu** chỉ số này phản ánh đúng thứ tự đã nhận và không lẫn request khác.

### 9.2. Ghép chunk mà không đánh mất chỉ số gốc

Một batch 2.500 khóa có thể chia thành 25 chunk, mỗi chunk 100 khóa. Không gán lại `requestIndex` thành 0..99 cho mọi chunk rồi nối kết quả, vì chỉ số trùng nhau giữa các chunk. Nên giữ original index trong DTO.

```text
Global requestIndex:      0 ... 99 | 100 ... 199 | ... 2400 ... 2499
Chunk index (internal):   0       | 1           | ... 24
Driver operation index:   0 ... 99 | 0 ... 99    | ... 0 ... 99
```

Khi driver báo lỗi tại vị trí `driverOperationIndex=17` trong chunk 4, vị trí gốc tương ứng cần lấy từ **mapping đã giữ** (`chunkRequests.get(17).requestIndex()`), không tự suy ra bằng phép nhân nếu chunk đã bỏ qua input sai hoặc deduplicate.

## 10. Đọc nhiều khóa có nhất quán tại một thời điểm không?

Không nhất thiết. Ví dụ:

```text
T0: Product A giá 100; Product B giá 200
T1: ứng dụng đọc Product A
T2: hệ thống cập nhật cả hai sản phẩm bằng các thao tác độc lập
T3: ứng dụng đọc Product B
```

Kết quả có thể là A từ trước T2 và B từ sau T2. Việc trả cùng trong một response Java **không bảo đảm snapshot**. Ngay cả một truy vấn nhiều khóa đơn lẻ, ngữ nghĩa nhất quán còn tùy engine và cấu hình đọc; không được mặc định nó có cùng bảo đảm với transaction snapshot.

Nếu nghiệp vụ yêu cầu một tập dữ liệu nhất quán:

- Xác định rõ **đơn vị nhất quán** (một tài liệu, transaction trong một kho, hoặc một snapshot được version hóa).
- Với MongoDB, xem xét session/transaction và read concern phù hợp khi cần tính nhất quán nhiều tài liệu; đánh đổi latency và giới hạn transaction.
- Với Redis, phân biệt tính nguyên tử của một command và việc đọc các key ở nhiều bước; không tự suy ra snapshot xuyên Redis/MongoDB.
- Với Cassandra, nhất quán cấu hình cho từng read/write là một phần thiết kế; đọc nhiều partition không tự hình thành transaction snapshot.
- Với Neo4j, có thể dùng transaction trong cùng database khi cần, nhưng không tạo snapshot xuyên các kho khác.

Với các chức năng chấp nhận dữ liệu hơi trễ như cache/gợi ý, có thể dùng kết quả nhiều nguồn nếu đã công bố độ trễ cho phép. Đối với chốt giá hoặc trừ số dư, nên xác nhận với nguồn có thẩm quyền và ranh giới cập nhật nguyên tử phù hợp.

## 11. Ghi nhiều khóa: phân biệt trạng thái có bằng chứng

### 11.1. Năm tình huống không được nhầm

| Tình huống | Có thể báo gì? | Vì sao |
| --- | --- | --- |
| Server xác nhận ghi và điều kiện khớp | `APPLIED` | Có bằng chứng thao tác đã thành công theo mức acknowledgment |
| Điều kiện phiên bản không khớp | `CONFLICT` | Lệnh được xử lý nhưng không áp dụng thay đổi |
| Schema/validation không hợp lệ trước khi gửi | `REJECTED` | Đã biết không gửi ghi |
| Server báo lỗi quyết định không áp dụng | `FAILED` | Có bằng chứng thao tác bị từ chối/chưa áp dụng |
| Client timeout hoặc mất kết nối sau gửi | `UNKNOWN` | Không có đủ thông tin về commit |

`APPLIED` không có nghĩa dữ liệu đã được mọi replica của cluster lưu hoặc được mọi cache/projection đồng bộ. Mức độ acknowledgment phụ thuộc driver, topology, write concern hoặc consistency level đã chọn.

### 11.2. Vì sao retry có thể tạo thêm tác dụng phụ?

Giả sử thao tác `INCR counter` thành công nhưng response mất. Client retry `INCR` thì giá trị tăng hai lần. Tương tự, một request `INSERT` dùng ID mới mỗi lần retry có thể tạo hai bản ghi.

Để retry an toàn, cân nhắc:

- Dùng **operation ID** ổn định để server/adapter nhận diện cùng một ý định nghiệp vụ.
- Dùng khóa dữ liệu xác định, optimistic locking và điều kiện chỉ ghi khi version đúng.
- Với event, dùng `eventId` bất biến và consumer idempotent.
- Truy vấn trạng thái hoặc bản ghi kết quả bền vững trước khi quyết định thao tác cần retry.
- Retry có giới hạn, backoff và deadline tổng; tránh driver, adapter, application, gateway cùng nhân số lần gửi ngoài dự kiến.

Không có một cơ chế idempotency chung cho mọi loại ghi. **Ghi đè giá trị**, **tăng bộ đếm** và **tạo đơn hàng** cần chính sách khác nhau.

### 11.3. Đối soát sau lỗi không rõ kết quả

Nếu một thao tác ghi có `operationId=req-123` trả `UNKNOWN`, quy trình phù hợp có thể là:

```mermaid
flowchart TD
    Start["Write result UNKNOWN"] --> Check["Đọc trạng thái/operation record"]
    Check --> Exists{"Operation đã áp dụng?"}
    Exists -->|Yes| Applied["Trả APPLIED / kết quả đã lưu"]
    Exists -->|No, có bằng chứng| Retry{"Có thể retry an toàn?"}
    Exists -->|Chưa đủ bằng chứng| Pending["Giữ UNKNOWN; đối soát/retry có kiểm soát"]
    Retry -->|Yes| Send["Retry cùng operationId"]
    Retry -->|No| Escalate["Báo cần xử lý nghiệp vụ"]
    Send --> Check
```

Đọc lại một trường dữ liệu không phải lúc nào cũng chứng minh thao tác của mình đã thực hiện, đặc biệt khi có ghi đồng thời. Ví dụ tên sản phẩm là “X” có thể do **một request khác** tạo ra. Khi cần chứng minh cụ thể, phải lưu `operationId`/version và kết quả có thể tra cứu trong ranh giới transaction phù hợp.

## 12. Thiết kế API Java cho thao tác nhiều khóa

Một port nên diễn đạt hợp đồng thay vì trả `List<T>` không có metadata:

```java
public interface ProductBatchReader {
    List<ReadItem<Product>> findByIds(List<KeyRequest> keys);
}

public interface ProductBatchWriter {
    BatchWriteReport write(List<WriteRequest> requests);
}

public record BatchWriteReport(
    List<WriteItem> items,
    int applied,
    int rejected,
    int conflict,
    int unknown
) {}
```

Các bộ đếm tổng hợp **phải được tính từ danh sách kết quả cuối**, không lấy một con số `modifiedCount` rồi gán nhầm thành số item thành công.

Cần thống nhất từ đầu:

- Input vượt giới hạn là lỗi toàn request hay được chia chunk ở adapter?
- Khi một chunk hỏng, có trả kết quả những chunk khác không?
- Có chấp nhận trả `FAILED` theo item hay ném exception cho toàn batch?
- Có tự retry tại adapter không; nếu có điều kiện nào cho phép?
- Output bảo đảm một item trên mỗi input hay một item trên mỗi **khóa duy nhất**?
- Kết quả được trả theo input order hay chỉ bảo đảm có `requestIndex`?

Không nên để application service phải tự hiểu `BulkWriteError`, `KeyValue`, `Row` hoặc `Record` của từng driver. Adapter chuyển chúng thành hợp đồng chung có ngữ nghĩa đúng.

### 12.1. Thiết kế response HTTP minh họa

```json
{
  "batchId": "b-2026-001",
  "items": [
    {
      "requestIndex": 0,
      "key": "P-10",
      "status": "APPLIED"
    },
    {
      "requestIndex": 1,
      "key": "P-99",
      "status": "NOT_FOUND"
    },
    {
      "requestIndex": 2,
      "key": "P-20",
      "status": "UNKNOWN",
      "errorCode": "WRITE_ACK_TIMEOUT"
    }
  ]
}
```

Đây là JSON **minh họa**, với `NOT_FOUND` có thể xuất hiện cho thao tác cập nhật đối tượng phải tồn tại. Một hệ thống thực tế có thể dùng HTTP `200` khi đã xử lý đủ lô, `202` nếu đang tiếp tục bất đồng bộ hoặc mã khác theo contract; HTTP status của toàn batch không thay thế trạng thái từng item. Không chứa thông báo driver hay secret trong `errorCode`.

## 13. Hiệu năng: kích thước lô, concurrency và áp lực lên database

### 13.1. Chia batch không chỉ theo số phần tử

Một lô 100 document lớn có thể nặng hơn một lô 2.000 ID ngắn. Các giới hạn cần đo:

| Giới hạn | Điều cần cân nhắc |
| --- | --- |
| Số khóa/lô | Chi phí parse, dữ liệu truyền, memory, giới hạn API |
| Tổng byte request/response | Kích thước document/JSON, buffer, serialization |
| Số request in-flight | Thread/connection/pool, event loop, queue tại server |
| Thời gian query/transaction | Pool wait, lock, retry và độ trễ p99 |
| Độ chọn lọc/index | MongoDB `$in`, Neo4j `Product.id`, Cassandra partition |
| Phân bố key | Hot keys/partitions và fan-out across cluster nodes |

Chọn batch size bằng tải đại diện, có thể bắt đầu bằng những chunk nhỏ và tăng dần khi metrics chứng minh hiệu quả. Không có “batch 1.000 luôn tốt” áp dụng mọi hệ.

### 13.2. Công thức ước lượng dễ kiểm chứng

Giả sử cần đọc **4.000 khóa**, chia chunk **100 khóa**:

```text
Số chunk = ceil(4.000 / 100) = 40
```

Nếu phát 40 chunk đồng thời, số request đang chờ cũng có thể tiến đến 40 và làm nghẽn pool/node. Nếu giới hạn **4 chunk đồng thời**, có tối đa bốn chunk đang thực hiện ở tầng đó; thời gian tổng có thể dài hơn nhưng hệ ổn định hơn.

Đây chỉ là ước lượng số công việc, không phải phép tính trực tiếp về latency vì mỗi driver thực thi/route khác nhau. Nên đo P95/P99, tải CPU/I/O, queue, retries, pool wait và throughput theo batch size/concurrency.

### 13.3. Bounded fan-out và backpressure

Mẫu dùng cho Cassandra, Redis pipeline hoặc nhiều truy vấn graph:

1. Giữ `requestIndex` và `operationId` trong từng item.
2. Chia input theo số phần tử **và** tổng byte.
3. Phát không quá `N` tác vụ cùng lúc, có giới hạn thời gian.
4. Thu kết quả từng tác vụ vào slot theo index; lưu lỗi per-item/chunk.
5. Retry chỉ những thao tác an toàn; đừng gửi lại cả lô nếu một phần đã áp dụng mà không có idempotency.
6. Trả báo cáo có đủ các slot; các thao tác chưa xác minh sau timeout là `UNKNOWN`.

Khi ứng dụng shutdown giữa lô, cần biết công việc nào đã acknowledgment và nơi lưu trạng thái còn lại nếu nhiệm vụ phải được tiếp tục sau restart.

## 14. Xử lý truy vấn theo các mô hình lưu trữ khác nhau

Tóm lược đường truy cập:

| Yêu cầu nhiều khóa | Redis | MongoDB | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| Đọc nhiều ID | `MGET` trong phạm vi hỗ trợ; kết quả theo vị trí | `$in`, dựng map theo `_id` | Các point reads theo partition key; bounded async | `UNWIND` + `OPTIONAL MATCH` + `idx` |
| Khóa thiếu | Vị trí trả nil | Không có document trong result set | Point read không có row | `OPTIONAL MATCH` trả null |
| Khóa lặp | `MGET` trả theo từng vị trí | `$in` không nhân bản output theo input | Cần fan-out hoặc tái tạo mỗi input | `UNWIND` giữ từng input nếu đúng cardinality |
| Ghi nhiều khóa | `MSET` hoặc pipeline tùy TTL/slot/atomicity | `bulkWrite`, ordered/unordered, transaction nếu cần | Prepared async writes; batch khi có lý do cụ thể | `UNWIND`/transaction theo chunk |
| Đối chiếu ghi | Kết quả lệnh hoặc từng future; không mặc định per-key ACK | Error index + kết quả tổng + readback/operation ID | Per-future ACK, consistency và ID | Per-input `idx`, transaction commit, version |
| Ranh giới nguyên tử | Một command/slot theo ngữ nghĩa Redis | Một document hoặc transaction MongoDB | Theo khả năng thao tác/batch Cassandra, không có snapshot chung | Một transaction Neo4j trong database |
| Rủi ro hiệu năng | Cross-slot, key lớn, queue | `$in` quá lớn, thiếu index | Fan-out quá nhiều, hot partition | Truy vấn cardinality lớn, transaction kéo dài |

Bảng giúp chọn cơ chế, **không** thay thế việc kiểm tra API cụ thể theo phiên bản driver và cấu hình cluster.

## 15. Bảo mật, logging và dữ liệu nhạy cảm

Bulk API có thể dễ bị lạm dụng hoặc làm quá tải tài nguyên vì mỗi request đại diện cho nhiều thao tác. Cần:

- **Giới hạn số khóa và kích thước payload**, tốc độ và quyền truy cập của từng người gọi.
- **Kiểm tra phân quyền theo từng item**, đặc biệt khi một request chứa khóa thuộc nhiều tenant. Một batch hợp lệ ở cấp API chưa chắc mọi ID đều được quyền đọc.
- **Gắn tenant vào khóa/điều kiện truy vấn** khi data model yêu cầu, không chỉ lọc sau khi đọc nếu có nguy cơ lộ dữ liệu.
- **Tránh log danh sách tất cả ID nhạy cảm**; có thể log `batchId`, số item theo trạng thái, thời gian, error code đã phân loại và một ID trace.
- **Không trả chi tiết driver vào HTTP**; lỗi nội bộ và URI/secret thuộc monitoring được bảo vệ.
- **Giới hạn thao tác ghi thừa**, dùng operation ID và audit khi cần truy vết thay đổi.

Nếu một bulk request chứa 10.000 item, logging nguyên payload ở mỗi tầng có thể tạo dữ liệu nhạy cảm trùng lặp và làm chi phí giám sát tăng cao. Log **tóm tắt có cấu trúc**, chỉ giữ chi tiết cần thiết theo chính sách.

## 16. Bài tập thực hành

### Bài tập A: đọc từ MongoDB bị đảo thứ tự

Đầu vào:

```text
[P-3, P-9, P-3, P-1]
```

Truy vấn `$in` trả:

```text
[Document(P-1), Document(P-3)]
```

Hãy tạo kết quả bốn vị trí và giải thích tại sao không được ghép theo `output[i]`.

**Đáp án gợi ý:**

```text
[0] P-3 -> FOUND(P-3)
[1] P-9 -> NOT_FOUND
[2] P-3 -> FOUND(P-3)
[3] P-1 -> FOUND(P-1)
```

Dùng map `_id -> document` để đối chiếu, rồi duyệt lại input.

### Bài tập B: batch ghi bị timeout

Ba yêu cầu ghi:

```text
[0] P-1, op-101, expectedVersion=3
[1] P-2, op-102, expectedVersion=8
[2] P-3, op-103, expectedVersion=1
```

Driver báo lỗi mạng sau khi gửi lô nhưng chưa có xác nhận đầy đủ. Bạn có thể báo cả ba là `FAILED` hay `APPLIED` không? Hãy thiết kế quy trình đối soát.

**Đáp án gợi ý:** chưa thể khẳng định trạng thái từng item; dùng `UNKNOWN` ở vị trí chưa có bằng chứng. Tra `operationId` hoặc version/trạng thái nguồn qua một cơ chế đáng tin cậy, chỉ retry các thao tác có idempotency/điều kiện an toàn. Một số kết quả có thể được xác định `APPLIED` hoặc `CONFLICT` sau đối soát; những item còn mơ hồ giữ `UNKNOWN` để xử lý tiếp.

### Bài tập C: Cassandra với 5.000 khóa

Cho bảng theo `product_id`, ứng dụng cần đọc 5.000 sản phẩm cùng lúc. Tại sao tạo ngay 5.000 future có thể gây vấn đề? Trình bày thuật toán có giới hạn concurrency, cách giữ `requestIndex` và cách gộp kết quả.

**Gợi ý:** chia các chunk, tối đa N request đang thực hiện, không prepare lại câu CQL trong mỗi item, map kết quả theo index và phân biệt `NOT_FOUND`/`FAILED`. Đo tail latency trước khi tăng N.

### Bài tập D: Neo4j có ID trùng

Câu Cypher `UNWIND` + `OPTIONAL MATCH` trả hai hàng cho cùng một `requestIndex`. Nguyên nhân có thể là gì? Tại sao một constraint duy nhất trên `Product.id` giúp contract dễ kiểm soát?

**Gợi ý:** có nhiều node cùng ID, hoặc query mở rộng sang quan hệ một-nhiều làm nhân số hàng. Truy vấn phải chọn đúng mô hình cardinality (constraint, aggregate hoặc thu danh sách theo một input) trước khi ánh xạ thành một `ReadItem`.

### Bài tập E: viết contract kiểm thử

Viết unit/contract tests cho các trường hợp:

- Đọc input rỗng: không phát lệnh vô ích, trả danh sách rỗng.
- Đọc khóa trùng: đủ outcome cho mọi vị trí.
- MongoDB trả bản ghi đảo thứ tự: vẫn ghép đúng.
- Một khóa không tồn tại: `NOT_FOUND`, không phải `FAILED`.
- Redis GET/MGET timeout: báo lỗi hoặc fallback theo chính sách; không coi là cache miss không điều kiện.
- Bulk write có version conflict: không được báo `APPLIED`.
- Mất ACK ghi: `UNKNOWN` và cơ chế đối soát.
- Gộp nhiều chunk: không lặp/mất `requestIndex`.
- Neo4j query trả nhiều hàng cùng index: phát hiện lỗi cardinality.

Những test này xác minh **hợp đồng người gọi quan sát được**, thay vì chỉ đối chiếu với chính implementation.

## 17. Ghi nhớ

- **Một input phải có một outcome** nếu API hứa kết quả theo từng lần yêu cầu; giữ `requestIndex` và `key` để đối chiếu.
- **Đọc theo nhiều khóa không đồng nghĩa có kết quả đúng thứ tự:** MongoDB `$in` và Neo4j `MATCH ... IN` không tự bảo toàn input order. Redis `MGET` có kết quả theo vị trí trong phạm vi lệnh hợp lệ.
- **Khóa trùng và khóa thiếu là hai chiều khác nhau:** deduplicate khi đọc có thể giúp giảm tải nhưng phải dựng lại kết quả theo từng vị trí.
- **Bulk/pipeline không tự tạo giao dịch:** chỉ gọi là atomic khi engine/transaction cụ thể bảo đảm, đúng phạm vi dữ liệu.
- **Ghi có trạng thái chưa biết:** timeout sau khi gửi có thể khiến commit không rõ; dùng `UNKNOWN`, operation ID, idempotency và đối soát.
- **Không suy ra từng item thành công từ số đếm tổng:** MongoDB bulk summary, Cassandra consistency acknowledgment hay RETURN Cypher trước commit không đủ cho mọi phân loại nghiệp vụ.
- **Giới hạn batch size và concurrency**, kiểm tra quyền từng item, chuẩn hóa lỗi và đo latency, queue, retries để vận hành ổn định.
