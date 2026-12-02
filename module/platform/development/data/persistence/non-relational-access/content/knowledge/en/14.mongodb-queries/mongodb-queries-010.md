# Giới hạn kích thước tài liệu, tập kết quả và chi phí truyền dữ liệu

## 1. Vấn đề: truy vấn đúng vẫn có thể làm ứng dụng quá tải

Giả sử dịch vụ Java nhận yêu cầu “liệt kê tất cả đơn hàng của khách C-19”. Mỗi document MongoDB có thông tin đơn, danh sách mặt hàng, lịch sử thay đổi và phần dữ liệu đính kèm. Một truy vấn `find({ customerId: "C-19" })` có thể trả hàng chục nghìn document. Dù filter đúng và MongoDB tìm được dữ liệu, API vẫn có thể:

- Tải quá nhiều byte qua mạng từ MongoDB sang Java rồi từ Java sang client.
- Duyệt hoặc chuyển toàn bộ kết quả thành một `List`, tăng heap, garbage collection và nguy cơ `OutOfMemoryError`.
- Đọc document có mảng lớn dù giao diện chỉ cần mã đơn và trạng thái.
- Trả response hàng chục MB, làm chậm mobile client hoặc nghẽn reverse proxy.
- Chạy sort, aggregation hoặc `$lookup` rất tốn CPU, RAM, I/O dù chỉ trả vài dòng.
- Tạo cursor sống lâu và giữ tài nguyên trên server khi client bỏ ngang.

Trong chương **Truy vấn MongoDB** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java tiếp cận NoSQL dạng document, key-value, wide-column và graph qua MongoDB, Redis, Cassandra và Neo4j, đồng thời đánh giá driver, đọc/ghi, index, nhất quán, giao dịch, mở rộng và lỗi. Bài này tập trung cụ thể vào **ba giới hạn độc lập** của truy vấn MongoDB:

1. **Kích thước một BSON document:** mô hình dữ liệu có chứa vừa một bản ghi không?
2. **Kích thước tập kết quả:** một lần truy vấn/API trả bao nhiêu document và bao nhiêu byte?
3. **Chi phí xử lý và truyền tải:** server phải quét bao nhiêu dữ liệu, gửi bao nhiêu batch, client cần bao nhiêu bộ nhớ và thời gian?

> **Quy tắc cốt lõi:** `limit` chỉ giới hạn số document trả về; `projection` giới hạn dữ liệu trong mỗi document; `batchSize` điều khiển cách cursor nhận dữ liệu theo đợt; **index và query plan** mới quyết định nhiều phần chi phí tìm kiếm. Không công cụ nào trong số đó thay thế tất cả các công cụ còn lại.

Sau bài, bạn sẽ biết cách chọn cấu trúc document, xây truy vấn có giới hạn, viết reader Java an toàn, thiết kế pagination và đọc `explain` để kiểm chứng hiệu năng.

## 2. Ba cấp giới hạn cần đo riêng

| Cấp | Câu hỏi | Công cụ chủ yếu | Điều công cụ **không** bảo đảm |
|---|---|---|---|
| **Một document** | Một đơn hàng có quá nhiều items/events/blob không? | Thiết kế embedding/reference, tách collection, GridFS | `find().limit(1)` không giúp lưu được document vượt giới hạn |
| **Một trang kết quả** | Trả 20 hay 1.000 đơn? Mỗi đơn có bao nhiêu field? | `limit`, `projection`, cursor/keyset pagination, byte budget ở API | `limit(20)` chưa chặn việc quét hàng triệu dòng hoặc document rất lớn |
| **Toàn truy vấn** | Có scan, sort, aggregation và mạng quá nặng không? | Index, `explain`, filter theo tenant/thời gian, `maxTime`, batch size, giới hạn concurrency | `batchSize(20)` không làm truy vấn chỉ tốn chi phí của 20 document |

Ví dụ đơn giản:

~~~text
Query A: 50 document × khoảng 3 KiB = khoảng 150 KiB nội dung BSON.
Query B: 50 document × khoảng 300 KiB = khoảng 15 MiB nội dung BSON.

Cả hai đều có limit(50), nhưng khối lượng dữ liệu cần xử lý rất khác.
~~~

Các phép tính này chỉ là **ước lượng dữ liệu BSON**, chưa bao gồm response JSON, metadata, compression, TLS, protocol framing hay bộ nhớ Java. Kích thước trên đường truyền có thể nhỏ hơn hoặc lớn hơn tổng BSON thô theo codec và định dạng phản hồi.

## 3. Giới hạn 16 MiB của BSON document

### 3.1. Vì sao MongoDB có giới hạn một document?

Với MongoDB document thông thường, **kích thước tối đa là 16 MiB BSON**. Giới hạn này áp dụng cho một document được lưu; không phải tổng dung lượng collection hoặc kết quả nhiều document. MongoDB còn có các giới hạn khác về độ sâu nesting, tên field và kích thước các cấu trúc/query ở những ngữ cảnh cụ thể.

Một lỗi thiết kế phổ biến:

~~~javascript
// Dễ tăng vô hạn nếu mỗi sự kiện được $push vào cùng document.
{
  _id: "ORDER-108",
  status: "PAID",
  auditEvents: [
    /* thêm sự kiện mỗi khi hệ thống thay đổi, không có giới hạn */
  ]
}
~~~

Lúc đầu document nhỏ, nhưng về lâu dài:

- Mỗi lần append làm document lớn hơn và tăng chi phí đọc/ghi.
- Nhiều writer có thể tranh chấp cùng một document (**hot document**).
- Đọc trạng thái đơn vẫn có nguy cơ tải tất cả lịch sử dù không cần.
- Khi vượt giới hạn BSON, thao tác ghi thất bại; `limit(1)` không giải quyết vấn đề vì **một document đã quá lớn**.

**Giải pháp mô hình hóa:** giữ `orders` với trường current state và một tập items có giới hạn hợp lý; lưu `order_events` hoặc `order_revisions` thành nhiều document độc lập, có index theo `(tenantId, orderId, sequence)` hoặc thời gian.

### 3.2. Embed có giới hạn và reference khi dữ liệu tăng

| Dữ liệu | Có thể embed? | Quyết định cần cân nhắc |
|---|---|---|
| Địa chỉ giao hàng tại thời điểm mua | Có | Kích thước nhỏ, đọc cùng đơn, snapshot nghiệp vụ |
| Vài mặt hàng trong đơn | Có | Cần giới hạn số lượng items theo hợp đồng |
| Mọi lần xem của sản phẩm qua nhiều năm | Không phù hợp | Tách event, lưu theo time bucket/retention |
| Hàng trăm nghìn bình luận | Không phù hợp | Collection riêng theo post ID, pagination |
| Ảnh, video, file lớn | Không lưu trực tiếp thành một document BSON quá lớn | Object storage hoặc GridFS theo nhu cầu |
| Lịch sử trạng thái không giới hạn | Thường nên tách | Event/revision store, index và phân trang |

Document model nên bắt đầu từ **access pattern**. Nhúng những field nhỏ, có vòng đời gần nhau và thường đọc cùng nhau. Tách dữ liệu phát triển độc lập, cần phân trang riêng, hoặc có tốc độ cập nhật quá cao.

### 3.3. GridFS cho file vượt kích thước document

MongoDB có cơ chế **GridFS** để chia file lớn thành các chunk và lưu metadata/chunks trong những collection liên quan. Java Driver cung cấp `GridFSBucket`. Ví dụ minh họa:

~~~java
import com.mongodb.client.MongoDatabase;
import com.mongodb.client.gridfs.GridFSBucket;
import com.mongodb.client.gridfs.GridFSBuckets;
import org.bson.types.ObjectId;

import java.io.InputStream;

public final class AttachmentStorage {
    private final GridFSBucket bucket;

    public AttachmentStorage(MongoDatabase database) {
        this.bucket = GridFSBuckets.create(database, "attachments");
    }

    public ObjectId upload(String filename, InputStream source) {
        // Caller validate tên file, content type, quyền và dung lượng.
        // Không cần đọc toàn bộ file vào một byte[] Java.
        return bucket.uploadFromStream(filename, source);
    }
}
~~~

GridFS giúp tránh giới hạn **một document**, nhưng không tự động tạo quy trình upload/download an toàn: vẫn phải kiểm tra kích thước file, loại nội dung, malware nếu cần, phân quyền tenant, retention và cách xử lý upload bị ngắt giữa chừng. Với môi trường phù hợp, object storage ngoài MongoDB cũng là lựa chọn cần đánh giá.

## 4. Tập kết quả lớn: document ít hay nhiều đều có thể tốn mạng

### 4.1. `find` không tự có giới hạn số kết quả của API

~~~javascript
// Có thể khớp rất nhiều đơn:
db.orders.find({ tenantId: "TENANT-A" });

// Trả tối đa 50 document:
db.orders.find({ tenantId: "TENANT-A" }).limit(50);
~~~

`limit(50)` giới hạn số document trong cursor của truy vấn theo semantics của lệnh, nhưng **không giới hạn số byte chính xác**: 50 document nhỏ khác xa 50 document lớn. Nó cũng không ngăn MongoDB phải quét nhiều record để tìm 50 document đủ điều kiện khi index không phù hợp.

Trong MongoDB, `limit(0)` thường có nghĩa **không giới hạn**; vì vậy API phải **từ chối** `pageSize <= 0` và áp một mức trần. Đừng chuyển thẳng giá trị `limit` do người dùng nhập vào driver.

### 4.2. Projection giúp không mang cả document lên mạng

Giả sử document đơn hàng có mảng `items` lớn và metadata nội bộ, nhưng màn hình chỉ cần mã đơn, trạng thái, tổng tiền, thời điểm tạo:

~~~javascript
db.orders.find(
  { tenantId: "TENANT-A", status: "PAID" },
  {
    _id: 1,
    orderNumber: 1,
    status: 1,
    totalMinor: 1,
    createdAt: 1
  }
).sort({ createdAt: -1, _id: -1 }).limit(50);
~~~

Projection **loại các field không cần gửi** và giảm dữ liệu giải mã ở Java. MongoDB mặc định có thể trả `_id` khi projection chỉ include các field khác, trừ khi chủ động loại `_id`. Trong ví dụ, giữ `_id` để làm khóa phá hòa của phân trang.

Projection không luôn giảm lượng dữ liệu **MongoDB phải đọc từ storage**. Nếu server vẫn phải fetch document đầy đủ rồi bỏ field, I/O có thể còn đáng kể. Với **covered query** được một index đáp ứng cả filter và các trường projection cần thiết, MongoDB có thể tránh fetch document trong một số kế hoạch. Dùng `explain` để xác minh thay vì suy đoán.

### 4.3. Mảng lớn: projection trường chưa đủ

Nếu cần hiển thị đúng ba mặt hàng đầu của một đơn, chỉ include `items` vẫn mang cả mảng:

~~~javascript
// Trả cả items[]:
db.orders.find({ _id: ObjectId("6749d7a1234567890abcde01") },
               { items: 1 });

// Chỉ lấy 3 phần tử đầu từ items[]:
db.orders.find({ _id: ObjectId("6749d7a1234567890abcde01") },
               { orderNumber: 1, items: { $slice: 3 } });
~~~

`$slice` trong projection giới hạn số phần tử mảng được trả, nhưng không giải quyết document quá lớn **đã được lưu** hoặc việc cập nhật mảng nóng. Với mảng cần tìm kiếm/phân trang độc lập, tách thành collection con thường là lựa chọn bền vững hơn.

Nếu cần **một phần tử mảng khớp điều kiện** thay vì ba phần tử đầu, xét projection `$elemMatch` hoặc aggregation `$filter` tùy semantics và kích thước. Không tự coi filter trên `items.sku` là lệnh tự động rút gọn `items[]` trong dữ liệu trả về.

## 5. `limit`, `batchSize`, `projection` và `maxTime` khác nhau thế nào?

### 5.1. Bốn núm điều khiển khác trách nhiệm

| API/khái niệm | Chức năng | Không có nghĩa |
|---|---|---|
| `limit(n)` | Giới hạn **tổng số document** cursor trả, theo cú pháp/semantics áp dụng | Không giới hạn byte, chi phí scan hoặc số batch |
| `batchSize(n)` | Gợi ý/điều khiển số document MongoDB trả **mỗi batch** của cursor, trong giới hạn protocol | Không giới hạn **tổng số document** và không rút ngắn query lớn |
| `projection(fields)` | Chọn field/mảng trả về | Không tự loại mọi I/O trên server, không chống query scan |
| `maxTime(...)` / `maxTimeMS` | Đặt giới hạn thời gian xử lý phía MongoDB cho operation được hỗ trợ | Không bảo đảm deadline end-to-end HTTP hoặc tự giới hạn dung lượng dữ liệu |
| `sort(...)` | Đặt thứ tự kết quả | Có thể cần index hoặc sort tốn RAM/disk |
| `skip(n)` | Bỏ qua `n` document theo thứ tự kết quả | Offset lớn không giúp query tiết kiệm CPU hay ổn định khi có concurrent writes |

Ví dụ:

~~~javascript
db.orders.find(
  { tenantId: "TENANT-A", status: "PAID" },
  { _id: 1, orderNumber: 1, status: 1, createdAt: 1 }
)
.sort({ createdAt: -1, _id: -1 })
.limit(50)
.batchSize(20)
.maxTimeMS(2000);
~~~

Với `limit(50)` và `batchSize(20)`, server/driver có thể phải trao đổi nhiều đợt để lấy đủ 50 document. Số đợt và số byte thực tế còn phụ thuộc kích thước document, giới hạn batch ở server, khả năng có thêm dữ liệu và hành vi cursor.

**Không hiểu `batchSize(20)` là “tối đa 20 kết quả trên toàn API”.** Nếu code Java duyệt hết cursor, nó vẫn có thể lấy đủ 50 trong ví dụ hoặc nhiều hơn khi không đặt limit.

### 5.2. Batch cursor bị giới hạn bởi số byte

MongoDB trả kết quả cursor theo **batch** qua phản hồi lệnh và `getMore`. Ngay cả khi `batchSize` yêu cầu nhiều document, một batch vẫn chịu giới hạn kích thước phản hồi của server/protocol; server không gửi vô hạn byte trong một reply.

Do đó:

- `batchSize(200)` không bảo đảm 200 document luôn tới trong một network round-trip nếu document lớn.
- Batch quá nhỏ có thể tăng số lần `getMore` và latency do round-trip.
- Batch quá lớn có thể làm tăng lượng dữ liệu đã đệm tại client và thời gian xử lý một batch.
- Tùy workload, batch size tốt phải được đo theo **document size distribution, độ trễ mạng, mức sử dụng heap và thời gian xử lý từng item**.

Đối với API trả 20–100 tóm tắt nhỏ, chọn batch size vừa phải thường dễ quản lý. Với pipeline nội bộ xử lý hàng triệu document, cần streaming/cursor và kiểm soát backpressure thay vì tích tất cả vào RAM.

### 5.3. Cursor có vòng đời và tài nguyên

~~~mermaid
sequenceDiagram
    participant API as Java API
    participant M as MongoDB
    API->>M: find(filter, projection, sort, limit)
    M-->>API: cursorId + firstBatch
    API->>API: Xử lý các document đầu
    API->>M: getMore(cursorId) nếu còn cần
    M-->>API: nextBatch
    API->>M: close/kill cursor khi dừng sớm
    Note over API,M: Batch không đồng nghĩa toàn bộ tập kết quả
~~~

Java `MongoCursor` nên được đóng bằng `try-with-resources` khi có khả năng dừng trước khi đọc hết. Nếu client HTTP hủy yêu cầu hoặc vượt deadline, lớp service cần dừng công việc, đóng cursor và không tiếp tục gom kết quả vô ích.

Không bật `noCursorTimeout` chỉ để che lỗi xử lý chậm; cursor sống lâu có thể giữ tài nguyên và phức tạp hóa vận hành. Với batch/job dài, cần checkpoint/pagination và kế hoạch reconnect/retry.

## 6. Java Sync Driver: truy vấn một trang nhỏ, an toàn về bộ nhớ

Ví dụ giả định collection `commerce.orders` có:

~~~javascript
{
  _id: ObjectId("6749d7a1234567890abcde01"),
  tenantId: "TENANT-A",
  customerId: "C-19",
  orderNumber: "ORD-108",
  status: "PAID",
  totalMinor: NumberLong("255000"),
  createdAt: ISODate("2026-11-29T03:00:00Z"),
  items: [ /* dữ liệu chi tiết không cần cho trang danh sách */ ]
}
~~~

Ta muốn đọc tối đa 50 đơn trong một khoảng thời gian cho tenant đã xác thực. Bản dưới đây là ví dụ **Java 17 + MongoDB Java Sync Driver**; `MongoCollection<Document>` được tiêm vào repository từ một `MongoClient` dùng chung.

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoCursor;
import org.bson.Document;
import org.bson.conversions.Bson;

import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import java.util.concurrent.TimeUnit;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Filters.gte;
import static com.mongodb.client.model.Filters.lt;
import static com.mongodb.client.model.Projections.fields;
import static com.mongodb.client.model.Projections.include;
import static com.mongodb.client.model.Sorts.descending;

public final class OrderPageReader {
    private final MongoCollection<Document> orders;

    public OrderPageReader(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    public List<Document> readFirstPage(
            String authenticatedTenantId,
            Instant fromInclusive,
            Instant toExclusive,
            int pageSize
    ) {
        if (authenticatedTenantId == null
                || authenticatedTenantId.isBlank()) {
            throw new IllegalArgumentException("invalid tenant context");
        }
        if (fromInclusive == null || toExclusive == null
                || !fromInclusive.isBefore(toExclusive)
                || Duration.between(fromInclusive, toExclusive)
                        .compareTo(Duration.ofDays(90)) > 0) {
            throw new IllegalArgumentException("invalid time range");
        }
        if (pageSize < 1 || pageSize > 50) {
            throw new IllegalArgumentException("pageSize must be 1..50");
        }

        Bson filter = and(
                eq("tenantId", authenticatedTenantId),
                gte("createdAt", Date.from(fromInclusive)),
                lt("createdAt", Date.from(toExclusive))
        );
        Bson selection = fields(include(
                "orderNumber", "status", "totalMinor", "createdAt"
        )); // _id được trả mặc định để làm cursor.

        List<Document> page = new ArrayList<>(pageSize);
        try (MongoCursor<Document> cursor = orders.find(filter)
                .projection(selection)
                .sort(descending("createdAt", "_id"))
                .limit(pageSize)
                .batchSize(Math.min(25, pageSize))
                .maxTime(2, TimeUnit.SECONDS)
                .iterator()) {
            while (cursor.hasNext()) {
                page.add(cursor.next());
            }
        }
        return page;
    }
}
~~~

**Phân tích code:**

- `authenticatedTenantId` phải đến từ authentication/authorization context; kiểm tra không rỗng **không chứng minh caller có quyền** nếu giá trị thực tế vẫn do client chọn.
- Giới hạn `pageSize` ngăn lạm dụng số document, nhưng các field được projection cũng phải có ràng buộc kích thước khi ghi; nếu `orderNumber` là chuỗi hàng MB thì vẫn gây tải lớn.
- Giới hạn khoảng ngày 90 ngày là ví dụ chính sách API, không phải một ràng buộc bắt buộc của MongoDB. Endpoint khác có thể chọn khoảng khác.
- `.projection(...)` chỉ trả field cần dùng cho trang; `_id` được giữ lại theo mặc định để có thể xây pagination cursor.
- `.limit(pageSize)` và `.batchSize(...)` phục vụ **hai cấp giới hạn khác nhau**.
- `.maxTime(...)` hạn chế thời gian hoạt động server theo khả năng của driver/server; cần timeout mạng, connection pool và tổng request deadline riêng.
- `try-with-resources` đóng cursor khi xử lý xong hoặc có exception. `MongoClient` không được tạo/đóng riêng mỗi request trong production.

Ví dụ này **cố ý trả một trang nhỏ** dưới dạng `List<Document>`; nó không phải giải pháp để đọc một triệu đơn vào RAM. Nếu mỗi document được trả có kích thước lớn bất thường, giới hạn page 50 vẫn chưa đủ: cần giới hạn **byte budget** của response hoặc thiết kế DTO nhỏ hơn.

## 7. Phân trang để không chuyển toàn bộ tập dữ liệu

### 7.1. Offset pagination: dễ làm, tốn chi phí khi offset lớn

~~~javascript
db.orders.find({ tenantId: "TENANT-A" })
  .sort({ createdAt: -1, _id: -1 })
  .skip(10000)
  .limit(50);
~~~

`skip(10000)` thường phải đi qua nhiều vị trí trong kết quả đã sắp xếp trước khi trả 50 document. Khi có ghi mới/xóa giữa hai lần request, các vị trí offset có thể dịch, khiến dữ liệu giữa các trang bị trùng hoặc bỏ sót. Offset phù hợp với tập nhỏ hoặc pagination đơn giản, nhưng không phải lựa chọn tốt cho lịch sử lớn.

### 7.2. Keyset pagination: tiếp tục từ khóa cuối của trang trước

Giả sử sort giảm dần theo `createdAt` và `_id`; trang đầu kết thúc tại:

~~~text
lastCreatedAt = 2026-11-20T10:00:00Z
lastId        = ObjectId("6749d7a1234567890abcde01")
~~~

Lần đọc kế tiếp tìm các bản ghi **đứng sau** theo cùng thứ tự:

~~~javascript
db.orders.find({
  tenantId: "TENANT-A",
  $or: [
    { createdAt: { $lt: ISODate("2026-11-20T10:00:00Z") } },
    {
      createdAt: ISODate("2026-11-20T10:00:00Z"),
      _id: { $lt: ObjectId("6749d7a1234567890abcde01") }
    }
  ]
}).sort({ createdAt: -1, _id: -1 }).limit(50);
~~~

Java helper:

~~~java
import java.util.Date;
import org.bson.conversions.Bson;
import org.bson.types.ObjectId;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Filters.lt;
import static com.mongodb.client.model.Filters.or;

public static Bson afterCursor(
        String authenticatedTenantId,
        Date lastCreatedAt,
        ObjectId lastId
) {
    return and(
            eq("tenantId", authenticatedTenantId),
            or(
                lt("createdAt", lastCreatedAt),
                and(eq("createdAt", lastCreatedAt), lt("_id", lastId))
            )
    );
}
~~~

Đây là **helper minh họa đặt trong một class Java** có các imports tương ứng. Trong repository thực tế, phải giữ **toàn bộ điều kiện gốc** (tenant, khoảng ngày, status...) ở các trang tiếp theo, rồi thêm điều kiện cursor. Nếu bỏ filter khác, trang sau có thể chứa dữ liệu ngoài phạm vi ban đầu.

Nên thêm khóa phụ duy nhất như `_id` vào sort để xử lý trường hợp nhiều document có cùng `createdAt`. Cursor đưa cho client cần được **kiểm tra tính toàn vẹn và ràng buộc với tenant/filter/sort**, không tin raw cursor do client tự chỉnh. Có thể mã hóa token có chữ ký với thời hạn và schema version; không đưa secret/key vào token.

### 7.3. Biết có trang tiếp theo mà không đếm toàn bộ

Một kỹ thuật phổ biến:

~~~text
Client muốn 50 document.
Server gọi find(...).limit(51).
Nếu lấy được 51 -> trả 50 và nextCursor từ document thứ 50.
Nếu <= 50 -> không có trang tiếp theo trong lần quan sát đó.
~~~

Đây là **lookahead một document**, không phải đếm tổng. Đặt giới hạn page size trước khi tính `pageSize + 1` để tránh input quá lớn/tràn số.

Keyset pagination cải thiện hiệu năng và tính ổn định so với offset trong nhiều tình huống, nhưng **không tự cung cấp snapshot của toàn bộ kết quả**. Nếu document bị cập nhật `createdAt` hoặc xóa giữa các trang, hệ vẫn phải định nghĩa quy tắc hiển thị. Đối với export cần ảnh chụp nhất quán, phải thiết kế cơ chế snapshot/transaction/checkpoint thích hợp thay vì mặc định nhiều page độc lập là một snapshot.

## 8. Index giúp giảm công việc server trước khi truyền dữ liệu

### 8.1. Một index phù hợp cho danh sách mới nhất

Truy vấn:

~~~javascript
db.orders.find(
  { tenantId: "TENANT-A", status: "PAID" },
  { _id: 1, orderNumber: 1, status: 1, createdAt: 1 }
).sort({ createdAt: -1, _id: -1 }).limit(50);
~~~

Index có thể cân nhắc:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, status: 1, createdAt: -1, _id: -1 },
  { name: "orders_tenant_status_recent" }
);
~~~

Điều kiện equality `tenantId, status` xuất hiện đầu index; sau đó index hỗ trợ thứ tự thời gian và khóa phá hòa. Tuy nhiên khi **không lọc `status`**, index này có thể không tốt cho sort thời gian bằng một index khác `(tenantId, createdAt, _id)`. Chọn index theo các truy vấn thực tế, không tạo mọi tổ hợp.

### 8.2. `limit(50)` có thể vẫn scan hàng triệu bản ghi

Giả sử `status="PAID"` rất hiếm hoặc filter thực tế dùng regex không được index hỗ trợ. MongoDB có thể duyệt rất nhiều document để tìm đủ 50 kết quả. Chi phí gồm:

- I/O đọc index hoặc document.
- CPU kiểm tra filter và sắp xếp.
- Bộ nhớ/đĩa dùng cho sort hoặc aggregation khi cần.
- Thời gian chờ connection/server.
- Network chuyển batch về client.

Vì vậy, ngoài page size, phải **đo `docsExamined`, `keysExamined` và latency**.

### 8.3. Dùng `explain("executionStats")`

~~~javascript
db.orders.find({
  tenantId: "TENANT-A",
  status: "PAID"
}).sort({ createdAt: -1, _id: -1 })
  .limit(50)
  .explain("executionStats");
~~~

Các trường cần đọc tùy kế hoạch và phiên bản MongoDB:

| Chỉ số/điểm quan sát | Ý nghĩa |
|---|---|
| `nReturned` | Số document được trả trong lần thực thi dùng để phân tích |
| `totalDocsExamined` | Số lần server phải kiểm tra/fetch document theo cách kế hoạch báo cáo |
| `totalKeysExamined` | Số lần server duyệt khóa index |
| `COLLSCAN` | Có bước quét collection |
| `IXSCAN` | Có bước duyệt index; chưa chứng minh toàn query đã tối ưu |
| `FETCH` | Kế hoạch có thể phải lấy document sau duyệt index |
| `SORT` hoặc dấu hiệu sort blocking | Cần xem sort có index hỗ trợ không, chi phí RAM/disk |
| `executionTimeMillis` | Số đo thực thi phía server trong phép explain, không phải toàn thời gian HTTP |

Với `nReturned=50` nhưng `totalDocsExamined=500000`, trang kết quả nhỏ **không có nghĩa truy vấn rẻ**. Ngược lại, nếu query projection có thể được index cover, có trường hợp `totalDocsExamined` thấp hoặc bằng 0. Không khẳng định mọi `IXSCAN` đều rẻ; số keys examined cũng cần được đo.

### 8.4. Index không tự giảm kích thước response

Index có thể giúp MongoDB tìm dữ liệu nhanh nhưng khi `find` trả **toàn bộ document**, lượng byte trên mạng vẫn phụ thuộc dữ liệu trả. Muốn giảm payload, phải dùng projection và DTO nhỏ; muốn bớt số record, dùng filter, limit và pagination.

Một truy vấn đúng nghĩa **covered** yêu cầu trường dùng để lọc và trường được trả đều có thể đáp ứng từ index (và các điều kiện khác theo kế hoạch). Vì mặc định MongoDB có thể include `_id`, nếu index không chứa `_id` mà projection cần nó, kế hoạch có thể phải fetch document. Kiểm chứng bằng explain, không chỉ nhìn tên index.

## 9. Aggregation: tránh tăng kích thước trung gian và fan-out

### 9.1. Pipeline có thể tạo nhiều dữ liệu hơn document nguồn

~~~javascript
db.orders.aggregate([
  { $match: { tenantId: "TENANT-A" } },
  { $unwind: "$items" },
  { $lookup: {
      from: "products",
      localField: "items.sku",
      foreignField: "sku",
      as: "productInfo"
  } },
  { $sort: { createdAt: -1 } }
]);
~~~

Nếu một đơn có 100 items, `$unwind` tạo 100 dòng trung gian từ một document. Nếu `$lookup` trả nhiều product matches hoặc mảng lớn, số dòng/byte trung gian tiếp tục tăng. `$sort` sau khi fan-out có thể yêu cầu nhiều bộ nhớ hơn đáng kể so với sort trên đơn hàng gốc.

Không thể giải quyết mọi chi phí bằng `$limit: 50` ở **cuối pipeline**. Đặt `$match` sớm để giảm tập xử lý là nguyên tắc tốt, nhưng phải cẩn thận: chuyển `$limit` lên trước `$unwind` có thể **đổi nghĩa kết quả** (giới hạn đơn trước hay giới hạn items sau khi mở mảng). Chỉ tối ưu bằng cách giữ đúng semantics nghiệp vụ.

### 9.2. Một pipeline tổng hợp có phạm vi

~~~javascript
db.orders.aggregate([
  {
    $match: {
      tenantId: "TENANT-A",
      createdAt: {
        $gte: ISODate("2026-11-01T00:00:00Z"),
        $lt: ISODate("2026-12-01T00:00:00Z")
      }
    }
  },
  { $project: { status: 1, totalMinor: 1, _id: 0 } },
  {
    $group: {
      _id: "$status",
      orderCount: { $sum: 1 },
      totalMinor: { $sum: "$totalMinor" }
    }
  },
  { $sort: { orderCount: -1 } }
]);
~~~

Pipeline này chỉ tổng hợp trong **một tenant và khoảng ngày rõ ràng**. Stage `$project` bỏ field không phục vụ thống kê; server có thể tối ưu pipeline tùy phiên bản và query plan. Không mặc định rằng `$project` đầu pipeline luôn khiến storage đọc ít byte hơn nếu vẫn phải fetch toàn bộ document.

Một số stage aggregation có giới hạn bộ nhớ và có thể cần disk spilling khi cấu hình/phiên bản hỗ trợ. `allowDiskUse` có thể cho phép một số stage dùng disk tạm trong các tình huống thích hợp, nhưng **không phải giải pháp tự động cho pipeline vô hạn hoặc query chậm**. Vẫn phải giới hạn range, filter, fan-out và đo lượng memory/disk/sort.

### 9.3. Đếm tổng kết quả không miễn phí

~~~javascript
db.orders.countDocuments({ tenantId: "TENANT-A", status: "PAID" });
~~~

`countDocuments(filter)` có thể cần duyệt index/dữ liệu để cho số lượng phù hợp với filter và điều kiện nhất quán được áp dụng. Gọi count riêng cho **mỗi page** có thể tăng đáng kể tải.

`estimatedDocumentCount()` cho ước lượng theo metadata **toàn collection**, không phải số chính xác đáp ứng `status="PAID"` trong một tenant. Nếu UI không thật sự cần “tổng cộng 1.287.543 đơn”, có thể dùng `hasNext` từ `pageSize+1` thay vì count toàn bộ.

## 10. Byte budget end-to-end: MongoDB → Java → HTTP client

### 10.1. Bốn nơi có thể tiêu tốn bộ nhớ/băng thông

~~~mermaid
flowchart LR
    M["MongoDB query\nscan / fetch / sort"]
    W["MongoDB wire batches\nBSON + compression/TLS"]
    J["Java driver & mapping\nbuffers / Documents / DTOs"]
    H["HTTP response\nJSON + compression/TLS"]
    U["Web/mobile client\nparse/render"]
    M --> W --> J --> H --> U
~~~

Một document BSON 200 KiB có thể trở thành JSON có kích thước khác sau serialize; nếu mapper chuyển BSON Date/Decimal128/Binary thành chuỗi hoặc object JSON có metadata, kích thước có thể tăng. HTTP compression giúp giảm **byte truyền trên mạng** tùy dữ liệu, nhưng Java vẫn có thể cần giữ bản object và buffer khi tạo response.

Vì vậy nên đặt giới hạn:

- **Trước khi ghi:** giới hạn độ dài string, số items và tổng kích thước document; không chờ tới khi chạm 16 MiB.
- **Khi truy vấn:** giới hạn phạm vi tenant/thời gian, số document, projection, batch và thời gian.
- **Ở API:** có hạn mức bytes/response, số request đồng thời và cơ chế phân trang/streaming; không tự gom toàn bộ lịch sử vào một JSON array.
- **Ở client:** tải dần theo trang, tránh render hàng chục nghìn card/row trong một lần.

### 10.2. Số lượng trang và byte budget là hai yêu cầu khác nhau

Một API có thể công bố:

~~~text
pageSize: 1..50
maxQueryWindowDays: 90
maxResponseBytes: ví dụ 2 MiB theo chính sách sản phẩm
projection: chỉ trả orderNumber, status, totalMinor, createdAt
~~~

Mức **2 MiB** trong ví dụ là quyết định của sản phẩm, **không phải** giới hạn MongoDB. Nếu dữ liệu có một field cực lớn, áp byte budget bằng cách thiết kế DTO và validation đầu vào; khi streaming, có thể ngừng/trả lỗi theo protocol phù hợp nếu vượt budget. Tránh hứa “response luôn dưới 2 MiB” chỉ dựa vào `limit(50)`.

Nếu server đã bắt đầu gửi một JSON array rồi mới phát hiện vượt budget, không phải lúc nào còn có thể đổi HTTP status một cách rõ ràng. Vì vậy lựa chọn tốt hơn cho endpoint đồng bộ là **đảm bảo schema/field length đủ nhỏ, hoặc kiểm tra trước khi ghi và xuất trang**; với export lớn, dùng job và file download riêng.

### 10.3. Export hàng triệu document: không biến thành một `List`

Sai về tài nguyên:

~~~java
// Minh họa anti-pattern: có thể giữ toàn bộ tập dữ liệu trong heap.
List<Document> all = orders.find(filter)
        .into(new java.util.ArrayList<>());
~~~

Đúng theo hướng **streaming/batch có kiểm soát**:

~~~java
import com.mongodb.client.MongoCursor;
import org.bson.Document;

try (MongoCursor<Document> cursor = orders.find(filter)
        .projection(projection)
        .batchSize(100)
        .iterator()) {
    while (cursor.hasNext()) {
        Document row = cursor.next();
        // Ghi tuần tự vào sink có backpressure, checkpoint và giới hạn.
        // Không tích toàn bộ kết quả vào RAM.
        writeToBoundedExportSink(row);
    }
}
~~~

Đây là **mã minh họa đặt trong một phương thức có các biến/filter/projection và hàm sink tương ứng**. Production cần thêm cancel, deadline, resume/checkpoint, xử lý lỗi sink, quyền truy cập và xác định export có cần một snapshot nhất quán hay chấp nhận dữ liệu thay đổi trong lúc chạy.

Cursor không đồng nghĩa backpressure tự động đối với HTTP writer. Nếu sink ghi chậm, loop phải phối hợp tốc độ đọc, kích thước buffer và giới hạn concurrency; không đọc trước hàng triệu document vào queue không giới hạn.

## 11. Cách đo kích thước document và dữ liệu trả

### 11.1. Đo mẫu bằng `$bsonSize`

MongoDB cung cấp biểu thức `$bsonSize` để xác định kích thước BSON của một document trong ngữ cảnh aggregation. Ví dụ giới hạn mẫu đã chọn:

~~~javascript
db.orders.aggregate([
  {
    $match: {
      tenantId: "TENANT-A",
      createdAt: { $gte: ISODate("2026-11-01T00:00:00Z") }
    }
  },
  { $limit: 1000 },
  { $project: { sizeBytes: { $bsonSize: "$$ROOT" } } },
  {
    $group: {
      _id: null,
      sampledDocuments: { $sum: 1 },
      averageBytes: { $avg: "$sizeBytes" },
      maximumBytes: { $max: "$sizeBytes" }
    }
  }
]);
~~~

Ví dụ cho biết kích thước của **mẫu tối đa 1.000 document** trong điều kiện đã chọn; nó không chứng minh phân bố toàn collection và có thể tạo chi phí đọc đáng kể. `$limit` khi không `sort`/sampling có định nghĩa cụ thể không phản ánh một mẫu ngẫu nhiên thống kê. Với quyết định capacity, nên lấy mẫu đại diện theo tenant, thời gian, loại đơn và kiểm tra tail distribution.

Trong `mongosh`, các thống kê collection như `db.orders.stats()` có thể cung cấp một số thông tin dung lượng/`avgObjSize` tùy phiên bản và topology. Chúng hữu ích cho capacity planning, **không thay phép đo kích thước projected response** của endpoint cụ thể.

### 11.2. Đo cả số byte thực trên mạng và heap

Một số phép đo khác nhau:

| Chỉ số | Đo ở đâu? | Dùng để trả lời |
|---|---|---|
| `$bsonSize` / kích thước document | MongoDB | Document trung bình/tail có tăng quá mức không? |
| `nReturned`, `docsExamined`, `keysExamined` | `explain`/MongoDB | Truy vấn có phải làm quá nhiều việc để trả vài dòng không? |
| Cursor `getMore`/batch count | Driver monitoring/telemetry | Mỗi API cần bao nhiêu round-trip MongoDB? |
| Network bytes read/write | Driver/network/server metrics | Byte truyền thực tế qua kết nối có lớn không? |
| Heap allocation, GC pause, peak memory | JVM profiling/metrics | Mapper hoặc response serialization có giữ quá nhiều object không? |
| HTTP response size (compressed/uncompressed) | API/proxy/client telemetry | Người dùng phải tải bao nhiêu byte và trong bao lâu? |
| p50/p95/p99 latency | Tracing từ client đến DB | Tail latency có vượt SLA khi dataset lớn không? |

**Đừng dùng `nReturned` làm proxy duy nhất cho network size.** Hai query cùng 50 document có thể khác nhau vài chục lần về byte. Ngược lại, byte mạng nhỏ chưa chứng minh server không scan quá nhiều document.

## 12. Quản lý retry, timeout và khả năng đọc nhất quán

Khi truy vấn lớn chậm, tăng timeout vô hạn dễ làm connection pool cạn và nhiều request xếp hàng. Thay vào đó:

1. Chặn input không hợp lệ/vượt scope từ API.
2. Áp giới hạn khoảng ngày, số trang và số field cần đọc.
3. Kiểm tra index/query plan, phân biệt CPU server, I/O và network latency.
4. Đặt **deadline chung** ở request và các deadline phù hợp cho driver/server; khi caller hủy phải dừng cursor.
5. Retry lỗi đọc tạm thời với backoff có giới hạn nếu hợp đồng cho phép; không retry mù quáng khi backend quá tải.
6. Nếu cần export lớn, chuyển sang job bất đồng bộ có checkpoint và kết quả tải về có quyền, thay vì giữ một HTTP request quá lâu.

Một yếu tố riêng của phân trang là **tính nhất quán khi dữ liệu thay đổi**. Page 1 và page 2 được đọc ở hai thời điểm có thể quan sát tập dữ liệu khác nhau. Keyset giúp giảm sai lệch do offset, nhưng không ngăn một đơn bị đổi trạng thái hoặc xóa giữa hai page. Nếu nghiệp vụ yêu cầu một snapshot cố định, phải dùng cơ chế nhất quán/snapshot được hỗ trợ trong phạm vi phù hợp và cân nhắc chi phí của việc giữ snapshot lâu.

Không giữ transaction lâu hàng phút chỉ để xuất một file lớn nếu hệ thống không hỗ trợ SLA, isolation và tài nguyên tương ứng; cân nhắc high-watermark, event log hoặc backup/export snapshot theo thiết kế dữ liệu.

## 13. An toàn: giới hạn truy vấn là một phần của bảo mật

Một API cho phép người dùng tự chọn `limit=1000000`, sort field bất kỳ hoặc bỏ filter tenant có thể trở thành điểm gây quá tải dù caller đã đăng nhập. Các rủi ro thường gặp:

- Truy vấn collection-wide vì filter rỗng hoặc thiếu tenant.
- `$in` chứa hàng chục nghìn ID hoặc regex tốn CPU.
- `skip` cực lớn, sort theo field không có index, aggregation `$lookup` fan-out.
- Response chứa metadata nội bộ/field nhạy cảm do projection không chặt.
- Tải file BLOB qua document thường, thiếu giới hạn file size và quyền.
- Cursor sống lâu do client ngắt kết nối nhưng server vẫn xử lý.

Chính sách API nên cố định:

~~~text
allowedFilters: tenant (bắt buộc), status, customerId, time window
allowedSorts: recent, oldest
pageSize: 1..50
maxWindowDays: 90
projection: danh sách field cho phép theo role
timeout: tổng deadline phù hợp SLA
concurrency: giới hạn request/tenant hoặc workload class
largeExport: job riêng, có kiểm soát quyền và thời gian lưu
~~~

Không nhận raw MongoDB query document/pipeline từ client để chạy trực tiếp, trừ khi đã có một hệ ngôn ngữ truy vấn được sandbox/allowlist và kiểm soát độ phức tạp chặt chẽ. Truyền tham số bằng `Filters`/`Bson` và kiểm tra kiểu là bước quan trọng; **authorization** vẫn cần kiểm soát tenant và đối tượng dữ liệu độc lập.

## 14. Những bẫy đánh giá sai hiệu năng

| Nhận định sai | Vì sao sai? | Cách đánh giá đúng |
|---|---|---|
| “Một document dưới 16 MiB nên response chắc nhỏ” | 50 document gần 16 MiB có thể rất lớn | Đo byte mỗi document và tổng response; projection |
| “`limit(50)` nghĩa là đọc đúng 50 document” | Server có thể scan nhiều record để tìm 50 match | Xem `totalDocsExamined`/`keysExamined` |
| “`batchSize(10)` nghĩa là trả tối đa 10 document” | Batch không phải tổng limit | Dùng cả `limit` và batch size theo workload |
| “Projection giảm mọi I/O” | Có thể server vẫn fetch document lớn | Kiểm tra covered query bằng explain |
| “Có index là query sẽ nhanh” | Index sai thứ tự/không khớp filter/sort vẫn tốn kém | Đo query plan và latency thực |
| “`skip` lớn không vấn đề vì chỉ trả 20 dòng” | Offset có thể phải đi qua nhiều kết quả | Keyset pagination cho danh sách lớn |
| “Tăng batchSize luôn giảm latency” | Có thể tăng buffer/memory; batch còn bị chặn bởi bytes | Benchmark round-trip và heap |
| “`maxTimeMS` bảo đảm HTTP response trong 2s” | Còn mạng, app, queue, serialization và streaming | Có deadline end-to-end riêng |
| “`allowDiskUse` xử lý được mọi aggregation” | Không giảm fan-out hoặc bytes phải xử lý | Thiết kế lại pipeline, match, index, giới hạn |
| “Cache Redis là giải pháp duy nhất” | Cache miss/stale và invalidation vẫn có tải gốc | Tối ưu nguồn, version/read barrier, TTL phù hợp |
| “Đếm chính xác mỗi trang là miễn phí” | Count có thể quét dữ liệu | `pageSize+1` khi chỉ cần hasNext |
| “Cursor tránh mọi vấn đề bộ nhớ” | Code vẫn có thể gom/queue vô hạn | Bounded sink, backpressure, đóng cursor |

## 15. Kiểm thử theo kích thước và khi tải tăng

### 15.1. Ma trận kiểm thử

| Tình huống | Cách thử | Điều cần xác minh |
|---|---|---|
| Document gần giới hạn | Tạo document thử lớn có kiểm soát | Ghi/thất bại rõ, không đưa mảng vô hạn vào model |
| Nhiều document nhỏ | 50 dòng với projection nhỏ | API giới hạn số dòng, response bytes phù hợp |
| Ít document lớn | 50 dòng có field lớn nhưng không cần | Projection thật sự giảm payload gửi về |
| `limit=0` hoặc âm | Client gửi tham số bất hợp lệ | Reject trước khi gọi driver, không biến thành unlimited |
| `batchSize` nhỏ | Duyệt nhiều dòng với batch 10 | Số getMore/latency tăng thế nào? |
| Filter không có index | Dữ liệu lớn, filter hiếm | `docsExamined` cao được phát hiện và tối ưu |
| Truy vấn có sort | Sort theo `createdAt, _id` | Dùng index phù hợp, không sort vô hạn |
| Trang sâu | Offset 100.000 so với keyset | Đo latency và kết quả trùng/bỏ sót |
| Dữ liệu thay đổi giữa trang | Insert/xóa/cập nhật trong lúc paginate | Hợp đồng consistency được thực hiện |
| Array lớn | Một document có `items[]` nhiều phần tử | `$slice`/thiết kế tách collection giảm payload |
| Aggregation fan-out | `$unwind + $lookup` trên mảng lớn | Intermediate rows/memory được giám sát |
| Client bỏ ngang | Hủy HTTP khi cursor còn kết quả | Cursor đóng, công việc dừng theo deadline |
| Tenant isolation | Tenant B yêu cầu ID/query của A | Không lộ dữ liệu qua filter/projection |
| Export nhiều dữ liệu | Stream qua sink chậm | Heap và queue có giới hạn, có checkpoint |
| Cạnh tranh tải | Nhiều request đồng thời ở giờ cao điểm | Pool, p95/p99, GC và rate limit không vượt SLA |

### 15.2. Đo cụ thể, không kết luận từ test toy

Tạo dữ liệu thử có phân bố gần thực tế: đơn 1–5 items, một số đơn 100–300 items, một vài document lớn khác thường. Đo:

- Kích thước BSON thực tế và JSON response compressed/uncompressed.
- `nReturned`, `docsExamined`, `keysExamined` và query plan với index thật.
- Số `getMore` và p95/p99 của đọc một page.
- Heap allocation, số lượng object Java/`Document`, GC pause.
- Khi input tăng từ 10 lên 50 hoặc 100 phần tử, latency tăng theo dữ liệu hay bị đội bởi scan/sort?

Không benchmark bằng collection có 100 document rồi tuyên bố query sẽ nhanh trên 100 triệu document. Không chỉ thử document trung bình mà bỏ qua **p99 document size**. Luôn chạy trên môi trường thử nghiệm với dữ liệu không nhạy cảm hoặc đã ẩn danh.

## 16. Bài tập thực hành và lời giải định hướng

### Bài tập 1 — `limit` có đủ không?

Một endpoint trả 40 đơn, mỗi đơn chứa khoảng 400 KiB metadata/mảng không phục vụ UI. Vì sao `limit(40)` không đủ?

**Gợi ý:** Tổng BSON có thể quanh 16 MiB, chưa tính chuyển sang JSON, trong khi UI chỉ cần vài field. Dùng projection/DTO nhỏ, giới hạn fields và item array; đo response byte budget. Nếu nguồn có document tăng vô hạn, tách collection.

### Bài tập 2 — Phân biệt `limit` với `batchSize`

Java dùng `find(filter).batchSize(25)` rồi duyệt toàn cursor, không gọi `limit`. Có thể nhận 100.000 document không?

**Gợi ý:** Có nếu filter khớp nhiều và code duyệt hết. `batchSize` chủ yếu kiểm soát dữ liệu theo đợt, không giới hạn tổng số kết quả. Thêm page size/limit ở API hoặc streaming có checkpoint cho job.

### Bài tập 3 — MongoDB scan quá nhiều

`explain` ghi `nReturned=50` nhưng `totalDocsExamined=600000`. Chỉnh `batchSize` có khắc phục scan không?

**Gợi ý:** Không trực tiếp. Cần xem filter/sort, chỉ mục, cardinality và kế hoạch thực thi; index phù hợp có thể giảm docs examined. `batchSize` chủ yếu tác động round-trip/buffer, không làm filter có index.

### Bài tập 4 — Một document tăng mãi

Mỗi sản phẩm ghi mọi lần xem vào `products.views[]`. Sau một năm, document gần 16 MiB và update chậm. Hướng sửa?

**Gợi ý:** Tách view events thành collection theo product/time hoặc một kho time-series/analytics phù hợp. Thiết kế index, retention, phân trang; chỉ lưu counters/summary có kích thước giới hạn trong document sản phẩm.

### Bài tập 5 — Trang kế tiếp bị trùng

Client đọc trang 1 bằng `skip(0).limit(50)`, trong lúc đó có 10 đơn mới, rồi client đọc trang 2 bằng `skip(50).limit(50)`. Vì sao có thể trùng?

**Gợi ý:** Các vị trí offset đã dịch do insert. Dùng keyset cursor theo sort ổn định `(createdAt DESC, _id DESC)`, giữ nguyên filter và ràng buộc cursor; nếu cần ảnh chụp bất biến, cần thêm chiến lược snapshot.

### Bài tập 6 — Tại sao aggregation vẫn chậm?

Pipeline `$match` theo tenant, sau đó `$unwind` mỗi đơn 100 items, `$lookup` product info và cuối cùng `$limit:20`. Vì sao limit cuối không cứu được?

**Gợi ý:** Những stage trước đã mở rộng và xử lý lượng dữ liệu lớn. Tối ưu filter/index, xem xét đưa limit lên sớm **chỉ khi không đổi semantics**, giảm dữ liệu ở lookup, thay đổi mô hình truy vấn hoặc dùng precomputed projection.

### Bài tập 7 — Export không giới hạn heap

Một job làm `orders.find(...).into(new ArrayList<>())` với hàng triệu document và bị OOM. Sửa thế nào?

**Gợi ý:** Duyệt `MongoCursor` và xuất từng phần ra sink có backpressure, đóng cursor, quản lý checkpoint và deadline. Để có kết quả export nhất quán trong lúc dữ liệu đổi cần thêm thiết kế snapshot/high-watermark.

### Bài tập 8 — `maxTimeMS` và SLA

`find().maxTime(2, SECONDS)` nhưng HTTP p99 vẫn 5 giây. Đó có nhất thiết là bug của MongoDB không?

**Gợi ý:** Không. Còn connection pool wait, network, multiple getMore, Java mapping/JSON serialization, queue và client processing. Đo trace end-to-end và đặt deadline ở từng lớp phù hợp.

## 17. Checklist đưa vào production

Trước khi mở endpoint MongoDB cho người dùng thật:

1. **Document:** Có field hoặc mảng nào tăng vô hạn? Đã giới hạn kích thước trước khi ghi và có giải pháp cho file lớn hơn 16 MiB?
2. **Scope:** Có ràng buộc tenant/quyền và khoảng thời gian để không quét toàn collection?
3. **Page:** `pageSize` nằm trong khoảng hợp lệ, không có `limit=0`/âm, có pagination thay vì trả tất cả?
4. **Payload:** Projection chỉ gồm field cần dùng, có giới hạn chiều dài string/mảng và byte budget ở API?
5. **Batch/cursor:** `batchSize` được chọn theo workload, cursor được đóng, client hủy thì dừng đọc?
6. **Sort/index:** Filter + sort phù hợp với index, đã kiểm tra `explain` và phân bố dữ liệu thật?
7. **Trang sâu:** Có dùng keyset thay cho `skip` lớn; cursor có thứ tự ổn định, toàn vẹn và tenant scope?
8. **Aggregation:** Có `$unwind`/`$lookup`/`$group` gây fan-out hoặc sort không giới hạn?
9. **Thời gian:** Có tổng deadline, timeout và chính sách retry/cancel, không giữ transaction hoặc cursor quá lâu?
10. **Quan sát:** Có p95/p99, docsExamined, keysExamined, bytes, getMore, heap/GC và cảnh báo khi tăng tải?
11. **An toàn:** Input filter/sort/projection qua allowlist, không để caller tự chọn field nhạy cảm hoặc truy vấn gây cạn tài nguyên?
12. **Kiểm thử:** Có case document lớn, dữ liệu lệch phân bố, tenant isolation, concurrent writes giữa các trang và fault injection?

**Kết luận:** Giới hạn 16 MiB trả lời câu hỏi **một document có lưu được không**; `limit` và pagination trả lời **một lần đọc trả bao nhiêu bản ghi**; projection và thiết kế DTO trả lời **mỗi bản ghi gửi bao nhiêu dữ liệu**; batch size, index, explain và deadline giúp kiểm soát **tổng chi phí thực thi và truyền tải**. Khi ứng dụng Java dùng MongoDB trong kiến trúc có Redis cache, Cassandra projection và Neo4j graph, nguyên tắc này còn quan trọng hơn: **giới hạn tại nguồn, truyền vừa đủ, đọc theo trang và đo đến tận client**, không đẩy dữ liệu khổng lồ sang nơi khác chỉ để tiếp tục lọc.
