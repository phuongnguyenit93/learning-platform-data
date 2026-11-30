# Quản lý cursor, tài nguyên và lỗi khi kết quả đang được đọc

Một API Java cần đọc 50 đơn hàng mới nhất từ MongoDB. Khi thử nghiệm, danh sách xuất hiện đầy đủ chỉ sau một lần gọi. Nhưng lúc dữ liệu tăng lên hàng triệu document, câu truy vấn có thể phải nhận nhiều **batch** qua mạng. Nếu client ngừng xử lý giữa trang, lỗi kết nối xảy ra trong lệnh **getMore**, hoặc một consumer đọc quá chậm, **cursor** có thể còn giữ tài nguyên trên server và ứng dụng có thể đã xử lý một phần dữ liệu trước khi lỗi.

Vấn đề không dừng ở câu hỏi “truy vấn có đúng filter hay không”. Một hệ thống vận hành ổn định còn phải biết **ai sở hữu cursor**, **khi nào đóng**, **batch được lấy ra như thế nào**, **cách kiểm soát bộ nhớ và thời gian**, **phân biệt kết quả rỗng với lỗi**, và **khôi phục an toàn khi đã đọc được một phần kết quả**.

Bài thuộc chương **MongoDB căn bản** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, trong chương trình học Java truy cập các mô hình NoSQL document, key-value, wide-column và graph. Bài tập trung vào MongoDB Java Driver; các nguyên tắc về vòng đời tài nguyên, giới hạn truy vấn, nhất quán, retry và idempotency cũng có ích khi làm việc với Redis, Cassandra hoặc Neo4j, nhưng API cursor của mỗi hệ không giống nhau.

Sau bài học, bạn có thể:

- Phân biệt **MongoIterable**, **FindIterable**, **MongoCursor**, batch kết quả và cursor phía server.
- Duyệt document bằng **try-with-resources**, đóng cursor kể cả khi lỗi hoặc dừng sớm, và không đóng MongoClient theo mỗi request.
- Giải thích vai trò khác nhau của **limit**, **batchSize**, **projection**, **maxTime** và deadline của ứng dụng.
- Xử lý lỗi khi **khởi tạo cursor**, khi gọi **hasNext/next**, hoặc khi lấy batch tiếp theo bằng **getMore**.
- Thiết kế phân trang và checkpoint để tiếp tục công việc sau lỗi mà không xử lý trùng một cách nguy hiểm.
- Nhận diện những điểm khác biệt của **tailable cursor**, **change stream**, API reactive, session và transaction.

## 1. MongoDB trả kết quả theo từng batch, không nhất thiết trả tất cả một lần

Khi sử dụng MongoDB Java Driver đồng bộ, ứng dụng thường bắt đầu với **MongoCollection.find(...)**, nhận một đối tượng **FindIterable** mô tả cách lấy dữ liệu rồi mới tiêu thụ kết quả qua **iterator()**, **first()** hoặc các thao tác khác.

Với một tập kết quả lớn, giao thức MongoDB thường làm việc theo ý tưởng:

1. Driver gửi lệnh **find** đến server với filter và các tùy chọn.
2. Server trả **firstBatch** và có thể trả một **cursor ID** cho phần dữ liệu còn lại.
3. Java đọc các document trong batch đã có.
4. Khi batch hiện tại hết mà cursor phía server vẫn còn, driver gửi **getMore** để lấy batch tiếp theo.
5. Khi duyệt hết, cursor được đóng hoặc bị hủy, tài nguyên được giải phóng theo cơ chế của server/driver.

~~~mermaid
sequenceDiagram
    participant J as Java Service
    participant D as MongoDB Driver
    participant S as MongoDB Server
    J->>D: collection.find(filter).batchSize(20)
    Note over J,D: Mới tạo cấu hình FindIterable
    J->>D: iterator()
    D->>S: find + options
    S-->>D: firstBatch + cursorId nếu còn dữ liệu
    D-->>J: MongoCursor
    J->>D: hasNext() / next()
    D-->>J: Document trong batch
    J->>D: hasNext() khi batch đã hết
    D->>S: getMore(cursorId)
    S-->>D: nextBatch / lỗi
    D-->>J: Document / exception
    J->>D: close()
    D->>S: killCursors nếu cần và có thể
~~~

Sơ đồ thể hiện luồng điển hình, không khẳng định mỗi lần gọi **hasNext()** đều tạo request mạng. Nếu driver còn document trong batch cục bộ thì nó có thể trả ngay. Ngược lại, **hasNext()** có thể phải đợi lệnh **getMore**, gặp network timeout hoặc nhận lỗi server.

### Những đối tượng cần phân biệt

| Đối tượng | Vai trò | Vòng đời phù hợp |
| --- | --- | --- |
| **MongoClient** | Quản lý kết nối, pool, topology, codec và cấu hình driver | Dùng chung theo vòng đời ứng dụng; đóng khi ứng dụng dừng |
| **MongoDatabase** | Handle truy cập database | Có thể giữ/tái sử dụng; không phải connection mượn riêng từng request |
| **MongoCollection** | Handle truy cập collection | Có thể inject/tái sử dụng; cấu hình theo yêu cầu |
| **FindIterable / MongoIterable** | Mô tả thao tác truy vấn và cách lấy kết quả | Thường sống trong scope xây dựng/tiêu thụ truy vấn |
| **MongoCursor** | Bộ duyệt kết quả, có thể gắn với cursor phía server và các batch | **Đóng sau khi dùng**, nhất là khi dừng trước lúc duyệt hết |
| **ClientSession** | Ngữ cảnh session, có thể chứa transaction | Đóng theo đơn vị công việc; không chia sẻ tùy tiện giữa nhiều thread |

**FindIterable không phải toàn bộ List dữ liệu.** Trong đoạn sau, biến **iterable** chưa chứa sẵn một triệu document:

~~~java
import com.mongodb.client.FindIterable;
import org.bson.Document;

FindIterable<Document> iterable =
    orders.find(new Document("tenantId", "tenant-01"));

// Việc tạo iterable không tương đương đọc hết dữ liệu.
// Cần một thao tác terminal, chẳng hạn iterator() hoặc first().
~~~

Việc lấy cursor thường là lúc truy vấn được thực sự thực thi và nhận batch đầu tiên; những batch sau có thể được fetch khi duyệt. Đừng diễn giải việc tạo FindIterable thành một snapshot đã tải hết trong JVM.

## 2. Mẫu Java chuẩn: mở, sử dụng và đóng cursor trong cùng scope

Giả sử collection **orders** chứa document có **_id** dạng BSON String và các field **tenantId**, **createdAt** (BSON Date), **status**. Muốn lấy tối đa 50 đơn gần nhất của một tenant:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoCursor;
import org.bson.Document;

import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Projections.fields;
import static com.mongodb.client.model.Projections.include;
import static com.mongodb.client.model.Sorts.descending;

public final class OrderReader {
    private final MongoCollection<Document> orders;

    public OrderReader(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    public record OrderView(
        String id, Instant createdAt, String status
    ) {}

    public List<OrderView> recent(String tenantId) {
        List<OrderView> result = new ArrayList<>(50);

        try (MongoCursor<Document> cursor = orders
                .find(eq("tenantId", tenantId))
                .projection(fields(include("_id", "createdAt", "status")))
                .sort(descending("createdAt", "_id"))
                .limit(50)
                .batchSize(20)
                .maxTime(2, TimeUnit.SECONDS)
                .iterator()) {

            while (cursor.hasNext()) {
                Document doc = cursor.next();
                result.add(new OrderView(
                    doc.getString("_id"),
                    doc.getDate("createdAt").toInstant(),
                    doc.getString("status")
                ));
            }
        }

        return result;
    }
}
~~~

**Các bảo đảm và giả định của mẫu:**

- **try-with-resources** gọi **close()** kể cả khi **hasNext()**, **next()**, chuyển đổi document hoặc logic bên trong ném exception.
- **limit(50)** giới hạn tổng số document của query; **batchSize(20)** đề nghị kích thước mỗi batch, không thay thế limit.
- **projection** chỉ lấy những field cần cho response, giảm dữ liệu qua mạng và lượng bộ nhớ dùng ở Java.
- **sort(descending("createdAt", "_id"))** tạo thứ tự xác định khi nhiều đơn trùng thời gian; giả sử **_id** có thể so sánh theo cùng kiểu BSON và được cấp phát ổn định.
- **maxTime(...)** gửi giới hạn thời gian thực thi theo hỗ trợ của server/driver; nó không thay thế deadline tổng của HTTP request và các timeout mạng.
- Mã ví dụ giả định document có **createdAt** là BSON Date hợp lệ, **status** không null và **_id** là String. Nếu dữ liệu có schema không đồng nhất, adapter phải kiểm tra kiểu/null và xử lý lỗi mapping rõ ràng.
- Trả về tối đa 50 object trong bộ nhớ phù hợp với API trang nhỏ; không dùng mẫu **đọc hết vào List** cho báo cáo hàng triệu bản ghi.

Mã này không tạo MongoClient hoặc mở connection thủ công mỗi lần gọi **recent**. Adapter nhận handle **MongoCollection** được quản lý ở cấp ứng dụng; chỉ cursor có vòng đời ngắn theo truy vấn.

## 3. Tại sao phải đóng cursor ngay cả khi server có cơ chế timeout?

Cursor phía server có thể duy trì trạng thái duyệt hoặc tài nguyên phục vụ việc lấy batch tiếp theo. Driver cũng có đối tượng cục bộ nắm giữ trạng thái, session ngầm hoặc tham chiếu liên quan. Nếu code dừng ở phần tử thứ 3 trong khi query còn hàng triệu phần tử, **cursor vẫn có thể còn mở**.

Ví dụ đọc tới khi tìm thấy phần tử cần thiết:

~~~java
import com.mongodb.client.MongoCursor;
import org.bson.Document;

Document selected = null;
try (MongoCursor<Document> cursor = orders
        .find(new Document("tenantId", "tenant-01"))
        .batchSize(100)
        .iterator()) {

    while (cursor.hasNext()) {
        Document doc = cursor.next();
        if ("PRIORITY".equals(doc.getString("type"))) {
            selected = doc;
            break; // Đọc chưa hết, nhưng cursor vẫn được đóng.
        }
    }
}
~~~

Nếu ứng dụng chỉ cần document đầu tiên theo điều kiện, thường **đưa điều kiện vào filter và gọi first()** sẽ hợp lý hơn đọc toàn bộ rồi tìm trong Java. Tuy vậy, ví dụ trên giúp thấy việc **break** không bỏ qua close nhờ try-with-resources.

### Những sai lầm về vòng đời

| Cách dùng | Vấn đề | Cách làm phù hợp |
| --- | --- | --- |
| Tạo cursor rồi trả raw cursor ra khỏi method mà không quy định ownership | Caller có thể quên đóng; session hoặc tài nguyên kết thúc trước lúc đọc | Tiêu thụ trong scope rõ ràng hoặc trả một abstraction có contract đóng/cancel |
| Gọi cursor trong vòng lặp rồi thoát sớm không có finally/try-with-resources | Có thể để cursor server tồn tại tới lúc bị dọn | Bọc **MongoCursor** trong try-with-resources |
| Tạo **MongoClient** cho từng trang rồi đóng ngay sau tạo iterable | Tốn kết nối và có thể đóng client trước khi tiêu thụ | Dùng client dài hạn, cursor ngắn hạn |
| Dùng **noCursorTimeout(true)** để sửa leak | Che triệu chứng, có thể giữ cursor lâu hơn | Đóng cursor, phân trang và giữ đơn vị công việc ngắn |
| Dùng một cursor từ nhiều thread | Truy cập trạng thái duyệt không có contract thread-safe | Một consumer điều khiển cursor; song song hóa theo phân vùng/query độc lập |
| Duyệt document tới hết bằng **into(new ArrayList<>())** mà không limit | Có thể nạp dữ liệu rất lớn vào heap | Limit, projection, streaming/batch có giới hạn |

Một server cursor bình thường có cơ chế hết hạn khi nhàn rỗi (thường được mô tả theo mốc phút, phụ thuộc server và cấu hình). **Không được dựa vào timeout đó như chiến lược quản lý tài nguyên.** Hơn nữa, **noCursorTimeout** không loại bỏ mọi giới hạn: session phía server, idle session, failover hoặc ngắt kết nối vẫn có thể khiến cursor không còn hợp lệ.

**close() là dọn tài nguyên theo nỗ lực tốt nhất.** Khi còn cursor phía server, driver có thể gửi **killCursors** hoặc thực hiện dọn trạng thái theo cơ chế của nó; nếu mạng đã đứt, server không nhất thiết nhận lệnh dọn ngay. Điều này càng khiến việc đọc theo batch ngắn, đóng sớm và kiểm soát thời gian trở nên quan trọng.

## 4. LIMIT, batchSize, projection và timeout kiểm soát những điều khác nhau

Một sai lầm hay gặp là chỉ gọi **batchSize(20)** rồi tin rằng MongoDB sẽ trả tối đa 20 document. Không đúng: sau batch đầu, Java có thể gọi **getMore** liên tiếp và cuối cùng đọc toàn bộ kết quả.

| Tùy chọn hoặc kỹ thuật | Điều được kiểm soát | Điều không được bảo đảm |
| --- | --- | --- |
| **limit(n)** | Số document tối đa được trả trong một query thông thường | Công việc lọc/sort phía server luôn nhỏ |
| **batchSize(n)** | Số document mục tiêu mỗi batch lấy từ server | Tổng kết quả chỉ có n phần tử; batch thực tế luôn đúng n |
| **projection** | Những field được gửi về Java | Query không cần đọc index/document hoặc không tốn CPU |
| **sort** | Thứ tự kết quả theo field | Thứ tự rẻ nếu thiếu index; tính ổn định nếu sort field không duy nhất |
| **maxTime(...)** | Thời gian thực thi theo cơ chế server áp dụng cho thao tác | Deadline của toàn HTTP request, connection acquisition và toàn bộ xử lý Java |
| **Client timeout/socket timeout** | Thời gian chờ ở phạm vi driver/client tương ứng | Server chắc chắn đã hủy truy vấn khi Java timeout |
| **API deadline** | Thời gian tối đa của toàn đơn vị nghiệp vụ | Tự động ngắt mọi blocking call nếu adapter không hợp tác |

Một batch thực tế có thể ít hơn số bản ghi yêu cầu vì giới hạn kích thước thông điệp/batch hoặc lý do thực thi. Vì vậy **batchSize(100)** không có nghĩa server chắc chắn trả 100 document trong mỗi lần **getMore**.

### 4.1. LIMIT nhỏ vẫn có thể chậm

Ví dụ:

~~~javascript
db.orders.find({tenantId: "tenant-01"})
  .sort({createdAt: -1, _id: -1})
  .limit(50)
~~~

Nếu không có chỉ mục hỗ trợ filter và sort, server có thể phải xem xét rất nhiều dữ liệu trước khi trả 50 document. Một chỉ mục ghép có thể cần cân nhắc:

~~~javascript
db.orders.createIndex({
  tenantId: 1,
  createdAt: -1,
  _id: -1
});
~~~

Đây là **ví dụ định hướng**, không phải chỉ mục tối ưu cho mọi schema. Cần dùng **explain()**, kiểm tra số key/document được xem xét, sort stage, mức độ phân tán dữ liệu và latency dưới tải thực. Tạo index cũng tiêu tốn dung lượng và chi phí cập nhật khi ghi.

### 4.2. Tại sao không chọn batch quá lớn?

Batch lớn có thể giảm số round-trip nhưng tăng chi phí bộ nhớ, lượng dữ liệu truyền trong một lần và thời gian chờ cho batch đầu. Batch nhỏ giảm áp lực bộ nhớ và hỗ trợ consumer chậm, nhưng tăng số lần **getMore** và overhead mạng. Không có một kích thước tối ưu cho mọi dữ liệu.

Ví dụ, một document chỉ vài trăm byte và một document chứa mảng lớn vài MB tạo áp lực rất khác nhau. Bên cạnh **số document**, cần quan sát **bytes per batch**, heap, p95/p99 latency, network, throughput và số cursor đang mở. Với tài liệu lớn, projection có thể cải thiện hơn nhiều so với chỉ chỉnh batchSize.

## 5. Lỗi có thể đến giữa chừng: đã đọc một phần không có nghĩa query đã thành công

Thử hình dung một query dự kiến trả 1.000 document:

~~~text
find -> firstBatch 100 document              : thành công
Java xử lý document #1 đến #100              : thành công
getMore -> nextBatch 100 document             : thành công
Java xử lý document #101 đến #173             : thành công
getMore tiếp hoặc xử lý batch tiếp theo       : lỗi mạng / server / mapping
Kết quả nghiệp vụ                             : mới xử lý được một phần
~~~

Lỗi có thể xuất hiện ở các thời điểm:

- Lúc lấy **iterator()**, khi driver thực thi find và nhận batch đầu.
- Khi **hasNext()** cần gửi **getMore** và chờ server.
- Khi **next()** cần tiêu thụ dữ liệu hoặc giải mã BSON.
- Khi adapter chuyển từ **Document** sang record/domain object.
- Khi xử lý document bằng API khác hoặc ghi kết quả ra một nơi khác.
- Khi đóng cursor hoặc khi transaction/session kết thúc.

**Không được coi lỗi khi getMore là “query trả về ít document hơn dự kiến” rồi trả HTTP 200 mà không ghi rõ tính không đầy đủ.** Nếu API cam kết một trang hoàn chỉnh, lỗi trước khi xây dựng xong trang thường phải được phân loại là thất bại của trang.

~~~mermaid
flowchart TD
    A["Mở cursor"] --> B{"Đọc batch đầu thành công?"}
    B -- "Không" --> F["Phân loại lỗi, đóng tài nguyên, xử lý retry an toàn"]
    B -- "Có" --> C["Duyệt tài liệu trong batch"]
    C --> D{"Còn dữ liệu?"}
    D -- "Có, cần getMore" --> E{"getMore thành công?"}
    E -- "Có" --> C
    E -- "Không" --> G["Đã có kết quả một phần"]
    G --> H["Đóng cursor; quyết định retry/tiếp tục bằng checkpoint"]
    D -- "Hết" --> I["Đóng cursor; hoàn tất kết quả"]
~~~

### 5.1. Tách lỗi database và lỗi xử lý document

Không phải exception xuất hiện trong vòng lặp cursor đều do MongoDB. Nếu **doc.getDate("createdAt")** trả null và code gọi **toInstant()**, Java có thể ném **NullPointerException**; retry cùng query không sửa dữ liệu bẩn.

Nên phân biệt:

| Loại lỗi | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| **MongoDB network/socket** | Socket đứt giữa getMore | Xác định thao tác đọc có thể retry, trạng thái đã xử lý và deadline |
| **Server selection/availability** | Không chọn được node đáp ứng yêu cầu | Kiểm tra topology và retry có backoff giới hạn khi phù hợp |
| **Query timeout từ server** | Lệnh vượt giới hạn maxTime | Giảm chi phí query, chỉ mục và phạm vi; không retry liên tục query vốn chậm |
| **Cursor không còn hợp lệ** | Cursor bị kill/timeout, node thay vai trò | Không sử dụng lại cursor cũ; đánh giá tái truy vấn theo checkpoint |
| **Query/syntax/authorization** | Filter/aggregate không hợp lệ, thiếu quyền | Sửa cấu hình/query; retry thường vô ích |
| **Mapping/validation của Java** | Field sai kiểu, dữ liệu thiếu | Xử lý schema/migration hoặc đưa vào danh sách lỗi dữ liệu |
| **Lỗi ở downstream** | Gọi API ghi dữ liệu xuất thất bại | Phân biệt side effect đã xảy ra hay chưa; dùng idempotency/đối soát |

Điều này quan trọng khi thêm **Spring Retry**, **Resilience4j** hoặc retry tự viết: **không dùng predicate “mọi RuntimeException đều retry”**. Sai dữ liệu hoặc lập trình sẽ chỉ bị thực thi lại nhiều lần và làm tăng tải.

### 5.2. Bắt lỗi trong phạm vi sở hữu cursor

~~~java
import com.mongodb.MongoException;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoCursor;
import org.bson.Document;
import static com.mongodb.client.model.Filters.eq;

public final class SafeOrderScanner {
    private final MongoCollection<Document> orders;

    public SafeOrderScanner(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    public int scanTenant(String tenantId) {
        int processed = 0;
        try (MongoCursor<Document> cursor = orders
                .find(eq("tenantId", tenantId))
                .batchSize(100)
                .limit(500)
                .iterator()) {

            while (cursor.hasNext()) {
                Document doc = cursor.next();
                validateOrder(doc); // Có thể ném lỗi dữ liệu.
                processed++;
            }
        } catch (MongoException dbFailure) {
            // Trả exception có ngữ cảnh truy vấn an toàn để caller
            // biết lần đọc này chưa hoàn tất.
            throw new OrderReadException(
                "Không đọc xong các đơn hàng", dbFailure);
        }
        return processed;
    }

    private void validateOrder(Document doc) {
        if (doc.getString("_id") == null) {
            throw new IllegalArgumentException(
                "Document thiếu _id kiểu String");
        }
    }

    public static final class OrderReadException
            extends RuntimeException {
        public OrderReadException(String message, Throwable cause) {
            super(message, cause);
        }
    }
}
~~~

Ví dụ dùng exception riêng **OrderReadException** để báo lỗi database; lỗi dữ liệu từ **validateOrder** không bị gộp tùy tiện vào nhánh retry network. Khi lỗi xảy ra, try-with-resources vẫn đóng cursor.

Đối với job có side effect, biến **processed** trong bộ nhớ không đủ để phục hồi sau crash. Nếu cần tiếp tục, phải thiết kế checkpoint lưu bền vững và semantics xử lý trùng.

## 6. Không retry toàn cursor một cách mù quáng khi đã xử lý một phần

Giả sử batch đầu đã cập nhật 100 bản ghi trên một hệ khác. Sau đó **getMore** lỗi. Nếu code mở lại cùng query từ đầu và làm lại toàn bộ, 100 bản ghi đầu có thể bị xử lý lần thứ hai.

Điều này đặc biệt nguy hiểm nếu callback:

- Gửi email/SMS.
- Tăng bộ đếm Redis.
- Gọi cổng thanh toán.
- Ghi event với ID mới ở mỗi lần chạy.
- Cập nhật Cassandra counter hoặc tạo relationship không có định danh ổn định.

Đối với tác vụ chỉ **xây dựng một List chưa trả cho ai**, có thể bỏ List lỗi và thử lại cả query với số lần giới hạn, miễn là yêu cầu cho phép đọc dữ liệu có thể đã thay đổi và còn deadline. Đối với job **đã phát sinh side effect**, cần một chiến lược tiếp tục khác.

### 6.1. Tiếp tục bằng khóa đã xử lý và thứ tự ổn định

Một phương án là sắp theo cặp **(createdAt, _id)** tăng dần, lưu **checkpoint của document cuối cùng đã xử lý thành công**, rồi tái truy vấn sau khóa đó.

~~~javascript
db.orders.find({
  tenantId: "tenant-01",
  $or: [
    {createdAt: {$gt: ISODate("2026-11-28T10:00:00Z")}},
    {
      createdAt: ISODate("2026-11-28T10:00:00Z"),
      _id: {$gt: "order-42"}
    }
  ]
})
.sort({createdAt: 1, _id: 1})
.limit(100);
~~~

Giả sử **_id** là BSON String và **createdAt** là BSON Date. Java xây dựng filter tương đương:

~~~java
import java.util.Date;
import org.bson.conversions.Bson;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Filters.gt;
import static com.mongodb.client.model.Filters.or;
import static com.mongodb.client.model.Sorts.ascending;

// Cặp khóa lấy từ checkpoint được kiểm tra kiểu và phạm vi.
Date lastCreatedAt =
    Date.from(java.time.Instant.parse("2026-11-28T10:00:00Z"));
String lastId = "order-42";

Bson after = or(
    gt("createdAt", lastCreatedAt),
    and(
        eq("createdAt", lastCreatedAt),
        gt("_id", lastId)
    )
);

Bson filter = and(eq("tenantId", "tenant-01"), after);

try (MongoCursor<Document> cursor = orders
        .find(filter)
        .sort(ascending("createdAt", "_id"))
        .limit(100)
        .batchSize(25)
        .iterator()) {

    while (cursor.hasNext()) {
        Document doc = cursor.next();
        processIdempotently(doc);
        // Chỉ checkpoint sau khi xử lý document thành công.
        persistCheckpoint(
            doc.getDate("createdAt"), doc.getString("_id"));
    }
}
~~~

**processIdempotently** và **persistCheckpoint** là hai thành phần nghiệp vụ phải được cài đặt riêng. Nếu xử lý thành công nhưng service crash trước khi ghi checkpoint, document có thể được xử lý lại; do đó phải dùng **idempotency theo _id/operationId**, upsert phù hợp hoặc một cơ chế transaction/outbox khi cần. Nếu ghi checkpoint trước khi xử lý mà sau đó xử lý lỗi, dữ liệu có thể bị **bỏ sót**. Không có cách sắp xếp đơn giản nào tự đem lại exactly-once xuyên nhiều hệ.

### 6.2. Điều kiện để keyset continuation đúng

- Sort phải **ổn định và có tie-breaker duy nhất**, ví dụ **(createdAt, _id)**.
- Mọi lần tiếp tục dùng cùng tenant/filter/collation và đúng kiểu BSON của khóa.
- Query cần index phù hợp với filter và sort, ví dụ xét **{tenantId:1, createdAt:1, _id:1}**.
- Nếu sort field có thể bị sửa, document có thể di chuyển qua vị trí checkpoint, gây thiếu/trùng; nên dùng field bất biến hoặc chiến lược snapshot.
- Nếu dữ liệu được thêm/xóa trong lúc quét, keyset không tự bảo đảm một snapshot bất biến. Cần xác định phạm vi thời gian, watermark hoặc consistency theo yêu cầu.
- Checkpoint phải gắn với phiên bản query/schema; không tái dùng bừa cho filter khác.

**Không thể khôi phục một cursor find thông thường bằng cách tự lưu cursor ID của server rồi gọi getMore sau khi cursor chết.** Cursor ID không phải token resume bền vững cho application. Khi cursor không còn, phải **tái truy vấn** theo khóa nghiệp vụ hoặc thiết kế một workflow khác.

## 7. Phân trang API để không giữ cursor qua nhiều request

Một HTTP API hiển thị 50 document mỗi trang không nên mở cursor phía server và chờ người dùng bấm “Trang tiếp” sau nhiều phút. Cách phù hợp hơn thường là:

1. API nhận **pageSize** có trần và một **nextCursor** từ request trước.
2. Xác minh token, tenant, filter và sort.
3. Mở một query mới với điều kiện **sau vị trí cuối** (keyset).
4. Lấy tối đa **pageSize + 1** document để biết còn trang sau.
5. Đóng MongoCursor **trước khi trả HTTP response**.
6. Tạo nextCursor mới từ phần tử cuối thực sự trả và ký/xác thực token nếu truyền qua client.

~~~mermaid
flowchart LR
    P1["HTTP page 1"] --> Q1["find + limit 51"]
    Q1 --> C1["Đóng MongoCursor"]
    C1 --> T["Trả 50 item + nextCursor"]
    T --> P2["HTTP page 2"]
    P2 --> Q2["find sau khóa cuối + limit 51"]
    Q2 --> C2["Đóng MongoCursor"]
    C2 --> R["Trả trang tiếp theo"]
~~~

Không nhầm **nextCursor** của API với **cursor ID** do MongoDB server cấp. Token API cần do ứng dụng sở hữu, gắn với tenant/filter/sort, có khả năng chống sửa đổi và hạn dùng; cursor ID của server không phải hợp đồng phân trang lâu dài cho client.

**Phân trang bằng skip/limit** dễ hiểu nhưng skip rất sâu có thể tốn chi phí và kết quả dễ bị trôi khi dữ liệu thay đổi. Keyset thường phù hợp với danh sách truy cập tuần tự sâu, nhưng đòi thứ tự ổn định và index đúng access pattern.

## 8. Timeout, deadline và noCursorTimeout

Cần phân biệt ít nhất ba lớp thời gian:

| Phạm vi | Mục tiêu | Lưu ý |
| --- | --- | --- |
| **Server-side operation time limit** | Hạn chế thời gian thực thi một thao tác theo API như maxTime | Không thay thế toàn bộ thời gian request qua nhiều batch |
| **Driver timeout/network/server selection** | Không chờ mãi lúc chọn server, dùng socket hoặc nhận phản hồi | Cấu hình/đơn vị chính xác phụ thuộc phiên bản Java Driver |
| **Application deadline** | Giới hạn từ lúc HTTP/job bắt đầu đến khi hoàn tất | Bao gồm backoff, getMore, mapping, gọi downstream và serialize |

Ví dụ trong query:

~~~java
try (MongoCursor<Document> cursor = orders
        .find(eq("tenantId", "tenant-01"))
        .batchSize(50)
        .limit(500)
        .maxTime(2, java.util.concurrent.TimeUnit.SECONDS)
        .iterator()) {

    while (cursor.hasNext()) {
        handle(cursor.next());
    }
}
~~~

**maxTime(2 giây)** không có nghĩa **toàn bộ Java method luôn hoàn thành trong hai giây**. Còn chờ lấy connection, nhận nhiều batch, xử lý 500 document và các network operation. Các phiên bản MongoDB/driver có semantics cụ thể cho time limit của find/getMore; hãy kiểm tra tài liệu của phiên bản dùng và đặt **deadline tổng ở cấp use case**.

Nếu deadline HTTP là bốn giây nhưng cứ mỗi batch lại chờ hai giây, request có thể vượt ngân sách. Cần giới hạn số batch, thời gian xử lý và cách hủy/cancel thao tác theo driver được dùng.

### noCursorTimeout có giải quyết việc đọc lâu không?

MongoDB có tùy chọn **noCursorTimeout(true)** cho một số query:

~~~java
var iterable = orders.find(eq("tenantId", "tenant-01"))
    .noCursorTimeout(true);
~~~

**Không nên bật mặc định.** Tùy chọn này điều chỉnh hành vi timeout do cursor không hoạt động theo phạm vi server hỗ trợ, nhưng:

- Không làm query nhanh hơn, không tạo index và không ngăn hết bộ nhớ Java.
- Không biến server cursor thành một đối tượng tồn tại vĩnh viễn; session idle, failover, shutdown hay lỗi mạng vẫn có thể kết thúc nó.
- Có thể để tài nguyên server tồn tại lâu nếu ứng dụng quên close.
- Không thay thế checkpoint hoặc thiết kế job theo batch ngắn khi cần xử lý dữ liệu trong nhiều giờ.

Ưu tiên **đọc thành từng đơn vị có giới hạn, lưu tiến độ và đóng cursor**. Chỉ dùng noCursorTimeout khi đã hiểu rõ nhu cầu, cấu hình session và cách giám sát/dọn cursor bị bỏ quên.

## 9. Cursor trong session và transaction: không chuyển tài nguyên qua ranh giới sai

MongoDB Java Driver có **ClientSession** cho các ngữ cảnh session/transaction. Một cursor lấy bằng **collection.find(session, filter)** phụ thuộc ngữ cảnh session đó; không được đóng session rồi tiếp tục dùng cursor.

Ví dụ đọc trong transaction:

~~~java
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCursor;
import org.bson.Document;

try (ClientSession session = mongoClient.startSession()) {
    session.startTransaction();
    try {
        try (MongoCursor<Document> cursor = orders
                .find(session, new Document("tenantId", "tenant-01"))
                .limit(50)
                .iterator()) {
            while (cursor.hasNext()) {
                inspect(cursor.next());
            }
        }
        session.commitTransaction();
    } catch (RuntimeException failure) {
        session.abortTransaction();
        throw failure;
    }
}
~~~

Ví dụ cho thấy **cursor được đóng trước khi transaction commit và session kết thúc**. Nó giả định một topology hỗ trợ transaction, có cấu hình read/write concern phù hợp, và các hàm **inspect** không tạo tác dụng phụ bên ngoài database. Trong ứng dụng thật, xử lý lỗi commit có outcome chưa rõ, write conflict và retry theo helper/quy tắc của MongoDB Driver thay vì một catch-all đơn giản.

**Không mở transaction chỉ để duyệt một danh sách lớn rồi xử lý từng phần chậm.** Transaction dài có thể giữ snapshot/tài nguyên lâu, tăng write conflict và vượt giới hạn thời gian. Đối với job quét nhiều document, thường nên dùng batch ngắn và checkpoint; chỉ cần transaction khi có bất biến thực sự phải được bảo vệ cùng commit.

Session thông thường cũng không nên được dùng đồng thời từ nhiều thread theo cách không được driver hỗ trợ. **MongoClient** mới là thành phần nên tái sử dụng xuyên các request.

## 10. Tailable cursor: không có dữ liệu mới chưa chắc đã đến cuối luồng

**Tailable cursor** dùng trên capped collection theo các ràng buộc hỗ trợ. Nó có thể chờ dữ liệu mới được thêm vào và giữ trạng thái theo dõi khi đã đọc hết dữ liệu hiện tại. Vì vậy không được dùng mọi giả định của một truy vấn find thông thường cho một nguồn dữ liệu kiểu stream.

| Cursor thông thường | Tailable/await cursor |
| --- | --- |
| Đọc tập kết quả của query cho tới khi hết | Có thể đợi document mới sau khi đã đọc tới cuối hiện tại |
| Không còn document thì thường kết thúc | Tạm thời không có document mới chưa chắc đã kết thúc vĩnh viễn |
| Dùng cho danh sách, báo cáo, phân trang | Dùng cho trường hợp theo dõi luồng trên capped collection |
| Có thể áp limit/page API | Cần vòng đời dài hơn, logic dừng, heartbeat/cancel và xử lý cursor chết |

Các API như **tryNext()** có thể trả **null** khi chưa có document ở thời điểm đó, đặc biệt hữu ích trong trường hợp tailable. **Null không nhất thiết là tín hiệu kết thúc luồng**. Ngược lại, một cursor có thể chết do collection thay đổi, node failover hoặc mất kết nối; khi đó cần quy tắc tái truy vấn phù hợp, không spin CPU bằng vòng lặp vô hạn.

Với tailable cursor, cần:

- Chọn đúng **capped collection**, cursor type và các tùy chọn await theo driver.
- Có cờ dừng/cancellation và cơ chế dọn cursor khi worker shutdown.
- Tránh polling bận khi chưa có dữ liệu; đặt thời gian chờ hợp lý.
- Xác định **có thể mất hay lặp dữ liệu** khi reconnect không; nếu cần đồng bộ thay đổi tổng quát, cân nhắc **change streams**.

Không sử dụng tailable cursor như cách phân trang HTTP thông thường hoặc như lời hứa xử lý sự kiện đúng một lần.

## 11. Change streams: có resume token, nhưng không thay thế idempotency

MongoDB **change streams** cho phép ứng dụng theo dõi thay đổi ở collection/database/deployment phù hợp. Khác với find cursor thông thường, sự kiện change stream có **resume token** để tiếp tục luồng theo khả năng và giới hạn của engine.

Ví dụ MongoDB Java Driver đồng bộ:

~~~java
import com.mongodb.client.MongoChangeStreamCursor;
import com.mongodb.client.model.changestream.ChangeStreamDocument;
import org.bson.BsonDocument;
import org.bson.Document;

try (MongoChangeStreamCursor<ChangeStreamDocument<Document>> cursor =
        orders.watch().cursor()) {

    while (!Thread.currentThread().isInterrupted()
            && cursor.hasNext()) {
        ChangeStreamDocument<Document> event = cursor.next();
        handleEventIdempotently(event);

        BsonDocument resumeToken = event.getResumeToken();
        persistResumeToken(resumeToken);
    }
}
~~~

**handleEventIdempotently** và **persistResumeToken** là mã ứng dụng phải triển khai. Khi event được xử lý thành công nhưng service crash trước khi lưu token, cùng event có thể được nhận lại sau khi resume. Khi lưu token trước khi xử lý, có nguy cơ mất event. Vì vậy cần thiết kế consumer **idempotent**, hoặc commit kết quả xử lý và checkpoint theo một cơ chế nhất quán nếu chúng nằm chung nguồn dữ liệu.

Đối với change stream:

- Driver có thể tự resume trong một số lỗi được coi là resumable theo phiên bản/config; không bọc thêm retry vô hạn mà không kiểm tra semantics.
- Resume token không có hiệu lực vô hạn: khả năng resume phụ thuộc history/oplog, thay đổi topology và điều kiện của deployment.
- Khi token không còn dùng được, ứng dụng có thể cần **resync/backfill** thay vì cứ retry cùng token.
- Cần theo dõi thời gian xử lý event, backlog, reconnect, duplicate và tình trạng cursor.
- Không nhầm **resume token của change stream** với **cursor ID** từ find hoặc token keyset của HTTP API.

Change streams phù hợp cho projection, đồng bộ cache hoặc sự kiện thay đổi. Nếu mục tiêu chỉ là lấy danh sách 50 đơn hàng, sử dụng **find + limit + close** đơn giản và phù hợp hơn.

## 12. Reactive/async: cancel subscription cũng là quản lý vòng đời cursor

Ứng dụng sử dụng MongoDB Reactive Streams Driver nhận một **Publisher** thay vì MongoCursor đồng bộ. Dữ liệu được cung cấp theo cơ chế request/backpressure và subscription; resource cleanup gắn với **completion**, **error** và **cancellation**.

Ví dụ minh họa với **MongoDB Reactive Streams Driver** và **Project Reactor**:

~~~java
import java.time.Duration;
import reactor.core.publisher.Flux;
import org.bson.Document;

import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Sorts.descending;

// reactiveOrders thuộc com.mongodb.reactivestreams.client.MongoCollection.
Flux<Document> flow = Flux.from(
        reactiveOrders.find(eq("tenantId", "tenant-01"))
            .sort(descending("createdAt", "_id"))
            .limit(50)
            .batchSize(20)
    )
    .take(50)
    .timeout(Duration.ofSeconds(3))
    .doFinally(signal ->
        recordCompletionSignal(signal.name())
    );
~~~

**Lưu ý:** Reactor **Flux.timeout(Duration)** chủ yếu giới hạn thời gian **chờ tín hiệu tiếp theo**, không phải một deadline tổng cho toàn bộ stream. Nếu mỗi document/batch đến đều đặn nhưng stream chạy lâu, pipeline vẫn có thể vượt ngân sách HTTP. Cần áp giới hạn end-to-end ở tầng request/workflow, kết hợp timeout của driver và cơ chế cancel phù hợp.

- **limit(50)** là giới hạn của truy vấn MongoDB; **take(50)** thêm rào chắn ở pipeline nhưng không thay thế server-side limit.
- Reactor **cancel** một subscription khi dùng take hoặc timeout; driver cần được để quản lý cursor theo semantics reactive-streams của nó. Đừng tự tạo subscription rời rồi bỏ tham chiếu.
- **doFinally** cho biết completion/error/cancel để ghi metrics; nó không phải nơi gửi **killCursors** bằng tay khi driver đã sở hữu lifecycle.
- Nếu code chuyển publisher thành **collectList()** không có limit, dữ liệu lớn có thể tràn bộ nhớ dù cơ chế truyền tải có backpressure.
- Không block event-loop bằng **Thread.sleep()** hoặc dùng driver đồng bộ trong reactive callback; cần quản lý scheduler và mức song song.

**Bất đồng bộ không đồng nghĩa không cần giới hạn.** Cần giữ số lượng kết quả, số tác vụ đang xử lý, bytes in-flight và lifetime của subscription trong giới hạn. Khi HTTP client ngắt kết nối, cancellation phải được chuyển tới pipeline và downstream theo framework đang dùng.

## 13. Lỗi giữa chừng và hợp đồng HTTP/streaming response

Với API **đọc đủ một trang rồi trả JSON**, luồng thường là:

1. Mở cursor.
2. Đọc tối đa pageSize + 1 trong bộ nhớ hữu hạn.
3. Nếu có lỗi ở bất kỳ batch nào, đánh dấu request là thất bại thay vì trả trang không đủ mà tuyên bố thành công.
4. Đóng cursor.
5. Chỉ sau khi dữ liệu trang hợp lệ mới serialize và trả HTTP response.

Với **streaming HTTP**, server có thể đã gửi một phần byte hoặc một số event cho client trước khi getMore lỗi. Khi headers đã gửi, không phải lúc nào cũng đổi được status thành HTTP 500. Hợp đồng cần dự kiến:

- Đóng connection hoặc phát một thông điệp lỗi cuối theo protocol nếu protocol cho phép.
- Đưa **operationId**, **sequence** hoặc **checkpoint** vào các phần tử để client biết xử lý đến đâu.
- Cho phép client yêu cầu tiếp tục theo token ổn định hoặc khởi động lại an toàn.
- Đừng để client diễn giải stream đóng đột ngột là “đã hoàn tất bình thường”.
- Không retry toàn stream và gửi lại từ đầu mà không có cơ chế phân biệt event trùng.

Khi dữ liệu dùng để **xuất CSV/ZIP/báo cáo lớn**, nên cân nhắc tạo một background export job có checkpoint và lưu artifact hoàn chỉnh rồi cung cấp link tải, thay vì giữ HTTP request và server cursor trong nhiều phút.

## 14. Tính nhất quán khi đọc qua nhiều batch

Việc duyệt một cursor không tự tạo snapshot bất biến xuyên mọi loại thay đổi cạnh tranh. Trong lúc Java đang đọc nhiều batch, một writer khác có thể thêm, xóa hoặc cập nhật document. Những gì được quan sát phụ thuộc read concern, query plan, transaction/snapshot và topology.

**Ví dụ rủi ro:**

- Trang 1 sắp theo **createdAt**, một document được cập nhật createdAt trước trang 2 và di chuyển vị trí.
- Query đọc từ secondary với độ trễ replication, lần đọc sau có thể thấy trạng thái khác.
- Một job dùng sort không có tie-breaker và bị mất/trùng document tại ranh giới batch hoặc khi chạy lại.
- Người dùng mong “báo cáo tại đúng 10:00” nhưng code quét nhiều phút bằng các truy vấn độc lập không có snapshot/watermark.

Phương án tùy yêu cầu:

| Nhu cầu | Hướng tiếp cận |
| --- | --- |
| Danh sách UI có thể thay đổi theo thời gian | Sort ổn định, keyset cursor, mô tả rõ eventual change |
| Quét dữ liệu định kỳ với side effect | Trường khóa bất biến + checkpoint + idempotency |
| Báo cáo chính xác tại một mốc | Thiết kế snapshot/read concern/transaction phù hợp với MongoDB và chi phí tài nguyên |
| Đồng bộ thay đổi liên tục | Change stream với resume token và backfill |
| Phục vụ ngay dữ liệu mới ghi | Chọn read preference/read concern và consistency theo yêu cầu; không giả định secondary luôn kịp |

Không giữ transaction dài tùy tiện chỉ để đạt “không đổi trong suốt vài giờ quét”. Với dữ liệu lớn, cần chiến lược watermark, backfill và kiểm tra tính nhất quán phù hợp với SLA.

## 15. Quan sát cursor và tối ưu ở production

Không chỉ đếm request thành công. Một API có thể trả HTTP 200 trong khi số cursor mở, số getMore và bộ nhớ đang tăng nhanh.

| Tín hiệu | Ý nghĩa cần theo dõi |
| --- | --- |
| **open cursors / timed-out cursors** | Có cursor không được đóng hoặc consumer quá chậm không? |
| **find/getMore latency** | Batch đầu chậm hay các batch sau mới chậm? |
| **documents returned / batch** | Batch size có hợp lý với kích thước document không? |
| **bytes read/network transfer** | Projection, payload hoặc batch quá lớn? |
| **connection pool wait/in-use** | Có tranh chấp connection khi nhiều cursor được tiêu thụ? |
| **getMore errors/timeouts** | Query bị ngắt giữa chừng theo đường đi nào? |
| **query examined keys/docs** | LIMIT nhỏ nhưng filter/sort/index không phù hợp? |
| **consumer processing rate** | Java/downstream có đang xử lý chậm hơn tốc độ nhận không? |
| **partial results / resumed jobs** | Có bao nhiêu job cần tiếp tục và có duplicate không? |
| **heap, GC, in-flight requests** | Có code vật hóa nhiều document hoặc giữ subscription/cursor quá lâu không? |

MongoDB cung cấp công cụ quan sát phía server như **serverStatus**, current operations, profiler và explain theo quyền/cấu hình. Driver có cơ chế command monitoring và connection-pool monitoring để ghi nhận thời gian find/getMore, nhưng phải **che dữ liệu nhạy cảm** trong filter và tránh log toàn bộ document/credential.

**Không mặc định một cursor luôn giữ độc quyền một connection suốt đời.** Cơ chế lấy/trả connection tùy driver, session, transaction và loại cursor. Nhưng số lượng cursor cùng tải và pattern gọi getMore vẫn ảnh hưởng pool, memory, network và độ trễ. Đo tải thực tế thay vì suy đoán một-một giữa cursor và socket.

### Checklist cho code review

- Cursor được mở và đóng trong cùng scope hoặc có ownership/cancellation rõ ràng?
- Có **server-side limit** và **projection** cho endpoint trả trang?
- Batch size được chọn qua benchmark với kích thước document thực tế?
- Query có index phù hợp filter và sort, đã kiểm tra explain?
- **hasNext/next/getMore** được xem là những điểm có thể lỗi?
- Lỗi giữa chừng có được báo là **partial failure** thay vì kết quả thành công?
- Nếu có side effect, retry có checkpoint và idempotency không?
- HTTP request hoặc job có deadline tổng và giới hạn concurrency?
- Có bỏ lạm dụng **noCursorTimeout**, **into(List)** không giới hạn và transaction dài?
- Reactive subscription có cancel và không block event-loop?
- Có đo getMore, pool wait, open cursors, dữ liệu trùng/bỏ sót sau resume?

## 16. Kiểm thử vòng đời và lỗi giữa lúc đọc

Unit test bằng mock có thể xác minh rằng code **close()** được gọi trên cursor khi lỗi. Nhưng nó không kiểm chứng getMore thật, session lifetime, mạng hoặc giới hạn từ server. Cần integration test trên MongoDB phù hợp và thử các trường hợp:

| Trường hợp | Mục tiêu |
| --- | --- |
| Query không trả document | **hasNext() = false**, trả danh sách rỗng hợp lệ và đóng cursor |
| Query trả ít hơn một batch | Không gọi getMore vô ích và không leak |
| Query trả nhiều batch | Tiêu thụ đầy đủ trong limit, đóng cursor sau duyệt |
| Dừng sau vài document | Cursor vẫn được đóng trong finally |
| Lỗi mapping ở document thứ N | Exception không bị nuốt, cursor vẫn đóng |
| Network bị ngắt trước batch đầu | Phân loại lỗi mở cursor, không coi là query rỗng |
| Network bị ngắt giữa getMore | Nhận ra kết quả một phần, không tự trả HTTP 200 |
| Cursor hết hạn/bị kill | Không dùng lại cursor ID cũ như resume token |
| Hủy request/interrupt consumer | Tài nguyên được dọn; không còn vòng lặp nền vô hạn |
| Client shutdown khi đang đọc | Có chính sách drain/cancel, không dùng client đã đóng |
| Load cao và document lớn | Giới hạn heap/pool/getMore latency phù hợp |
| Job resume sau crash | Không bỏ sót, xử lý trùng theo chính sách idempotency |
| Change stream reconnect | Token được lưu đúng thời điểm, có kế hoạch backfill khi không thể resume |

**Mô phỏng lỗi đúng thời điểm:** chỉ làm cho MongoDB “không kết nối được” trước lệnh find chưa chứng minh code xử lý **mất kết nối khi đã đọc 173/1.000 document**. Trong môi trường kiểm thử riêng, có thể dùng fault injection/network proxy hoặc tạo thay đổi topology giữa các batch; không thực hiện thao tác phá hoại trên production.

### 16.1. Kiểm thử bằng nhiều batch nhỏ

Để xác minh code có xử lý **getMore**, tạo một tập dữ liệu đủ lớn và đặt **batchSize** nhỏ, ví dụ 2, sau đó đọc 20 document. Mỗi lần chuyển batch là một cơ hội kiểm tra thời gian chờ và đóng tài nguyên.

~~~java
import com.mongodb.client.MongoCursor;
import org.bson.Document;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Sorts.ascending;

// orders là MongoCollection<Document> đã khởi tạo.
int count = 0;
try (MongoCursor<Document> cursor = orders
        .find(eq("tenantId", "tenant-test"))
        .sort(ascending("_id"))
        .limit(20)
        .batchSize(2)
        .iterator()) {

    while (cursor.hasNext()) {
        cursor.next();
        count++;
    }
}

if (count != 20) {
    throw new AssertionError(
        "Dữ liệu test phải có ít nhất 20 document phù hợp");
}
~~~

Mã trên giả định tập test có ít nhất 20 document và **_id** phù hợp với sort. Nó chứng minh đường đọc nhiều batch trong môi trường có dữ liệu, nhưng **chưa tự chứng minh** việc getMore thật đã xảy ra hay cursor server được giải phóng tức thời. Để chứng minh chi tiết đó, dùng **command monitoring** và số liệu server/driver, cùng kiểm thử network/fault injection.

### 16.2. Test ở ranh giới batch và checkpoint

Tạo 100 document sắp theo cặp (createdAt, _id); batchSize = 10. Worker xử lý thành công 27 document rồi phát sinh lỗi. Sau khi restart:

1. Đọc checkpoint cuối đã lưu bền vững.
2. Tái truy vấn theo keyset sau checkpoint.
3. Bảo đảm các document đã xử lý không tạo **side effect lần hai** nhờ idempotency.
4. Bảo đảm các document chưa xử lý cuối cùng đều được xử lý nếu vẫn nằm trong phạm vi query.
5. Lặp lại khi timestamp trùng nhau, document bị xóa và dữ liệu được thêm vào giữa hai lần chạy.

Nếu logic cố đảm bảo “mỗi document đúng một lần” xuyên MongoDB và hệ khác, cần quy trình transaction/dedup phù hợp; **cursor không tạo bảo đảm exactly-once**.

## 17. Bài tập tình huống

**Câu 1 — Ownership.** Service tạo MongoCursor rồi trả nó ra ngoài khi method vừa kết thúc, trong khi caller không có cơ chế close. Điều gì có thể xảy ra và cách thiết kế an toàn hơn?

**Câu 2 — Batch.** Query dùng **batchSize(10)** mà không dùng **limit**. Java duyệt tới hết và nhận 150.000 document. Có mâu thuẫn với batchSize(10) không?

**Câu 3 — getMore.** Java đã xử lý thành công 70 document rồi **hasNext()** ném lỗi socket. Có được trả HTTP 200 với 70 document và ghi rằng truy vấn đã hoàn tất không?

**Câu 4 — Retry.** Sau getMore lỗi, job mở lại cùng query từ đầu. Mỗi document trước đó đã làm Redis **INCR**. Rủi ro là gì?

**Câu 5 — Cursor ID.** Lập trình viên lưu cursor ID trả bởi MongoDB ra Redis để “tiếp tục lần sau” khi server cursor bị kill. Có phải cách resume bền vững không?

**Câu 6 — noCursorTimeout.** Job đọc nhiều giờ thường quên close. Nhóm đề xuất bật noCursorTimeout(true) cho mọi query để ổn định. Vì sao giải pháp này có thể làm tài nguyên bị giữ lâu hơn?

**Câu 7 — Mapping.** getMore trả batch thành công nhưng một document thiếu trường **createdAt** khiến code NPE. Có nên retry query ba lần để chữa lỗi không?

**Câu 8 — Read consistency.** Trong khi một cursor đọc đơn hàng nhiều batch, một worker cập nhật trường dùng để sort. Phân trang keyset dựa trên trường đó còn chắc chắn không trùng/thiếu không?

**Câu 9 — Change stream.** Consumer xử lý một event thành công nhưng crash trước khi ghi resume token. Lần khởi động sau có thể nhận lại event không? Cần bảo đảm gì?

**Câu 10 — Reactive.** Một Flux đọc MongoDB dùng **collectList()** không có limit và không giới hạn thời gian/bytes. Vì sao backpressure không đủ để bảo đảm an toàn bộ nhớ?

**Câu 11 — Timeout.** API đặt **maxTime(2 giây)** nhưng xử lý 100 batch, mỗi batch lại gọi downstream 1 giây. Có thể kết luận HTTP response hoàn thành dưới hai giây không?

**Câu 12 — Production.** Số cursor phía server tăng trong khi CPU database và pool wait tăng, nhưng HTTP response chỉ trả 20 document. Những điểm nào cần kiểm tra?

### Gợi ý trả lời

1. Cursor có thể không được đóng, tài nguyên server/client sống lâu và lỗi muộn ở ngoài scope. Tiêu thụ trong try-with-resources hoặc trả abstraction có ownership/cancel rõ.
2. Không mâu thuẫn. BatchSize chỉ giới hạn mục tiêu mỗi lần lấy; tổng kết quả phải được kiểm soát bằng **limit** hoặc chính sách ở application.
3. Không. Đây là kết quả một phần của query bị lỗi; nếu hợp đồng API là một trang hoàn chỉnh thì phải báo failure. Với streaming API cần protocol báo kết thúc bất thường/checkpoint.
4. Document cũ có thể khiến **INCR** tăng lần nữa. Cần checkpoint theo khóa ổn định và dedup/idempotency thay vì retry từ đầu không kiểm soát.
5. Không. Cursor ID của server không phải resume token bền vững. Dùng keyset/checkpoint; change stream có resume token theo semantics khác.
6. Nó có thể khiến cursor không được dọn theo cơ chế idle timeout thông thường; session hoặc node vẫn có thể kết thúc. Phải sửa leak, đóng cursor và chia job thành batch ngắn.
7. Không. Đây là lỗi dữ liệu/mapping, không phải lỗi mạng transient. Cần kiểm tra schema, migration hoặc xử lý document lỗi.
8. Không chắc. Document có thể di chuyển qua checkpoint; cần sort key bất biến, watermark/snapshot hoặc quy tắc xử lý trùng/thiếu.
9. Có thể nhận lại. Consumer cần idempotent/dedup và chỉ tiến checkpoint sau khi xử lý thành công.
10. collectList vật hóa toàn bộ dữ liệu trong heap, không có tổng giới hạn; backpressure điều tiết tốc độ, không tạo giới hạn bộ nhớ tổng.
11. Không. maxTime không phải deadline tổng của HTTP và công việc Java/downstream qua nhiều batch; cần timeout/giới hạn ở mọi tầng.
12. Xem ownership/close, ngừng sớm, batchSize/limit/projection, cursor timeout, query plan, getMore latency, transaction/session kéo dài, reactive subscription bị bỏ và các chỉ số pool.

## Ghi nhớ

**Cursor là tài nguyên có vòng đời, không phải một List đã có sẵn.** Với MongoDB Java Driver, hãy đọc kết quả trong **try-with-resources**, dùng **limit**, **batchSize** và **projection** đúng mục đích, đóng cursor khi duyệt xong, dừng sớm hoặc lỗi. Lỗi có thể xảy ra khi lấy **getMore** sau khi nhiều document đã được xử lý; khi ấy phải coi kết quả là **một phần**, không tự retry toàn job có side effect. Muốn tiếp tục an toàn, dùng thứ tự ổn định, keyset/checkpoint và idempotency; với change streams, hiểu resume token và giới hạn lịch sử. Cuối cùng, quản lý MongoClient, session, timeout, cancellation và metrics đúng scope để ứng dụng Java có thể đọc dữ liệu lớn mà không làm rò tài nguyên hoặc tạo kết quả nghiệp vụ sai.
