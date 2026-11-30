# Chi phí tuần tự hóa, sao chép bộ nhớ và kích thước bản ghi

## 1. Vì sao truy vấn database nhanh nhưng API Java vẫn chậm?

Một ứng dụng Java đọc 500 hồ sơ sản phẩm từ MongoDB để trả JSON qua REST. Trong dashboard, thời gian thực thi truy vấn server chỉ khoảng 18 ms. Tuy nhiên thời gian toàn API có thể cao hơn đáng kể, đặc biệt khi kết quả có trường mô tả dài, mảng thuộc tính, ảnh nhúng hoặc nhiều document lồng nhau.

Đường đi có thể là:

~~~text
MongoDB BSON bytes
   -> socket/TLS/network buffers
   -> Java MongoDB driver decode BSON
   -> Document/POJO allocations
   -> application mapping DTO
   -> JSON serializer encode UTF-8
   -> HTTP output buffers
   -> socket/TLS/network
~~~

Ở mỗi giai đoạn có thể có **sao chép bytes**, **tạo object mới**, **chuyển kiểu dữ liệu**, **nén/giải nén** hoặc **chờ bộ nhớ/băng thông**. Giảm thời gian database query từ 18 xuống 12 ms có thể không làm API nhanh đáng kể nếu 150 ms còn lại nằm ở decode, mapping, GC, serialization hoặc truyền payload.

Bài học thuộc chương **Hiệu năng** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Phạm vi module là thiết kế ứng dụng Java truy cập các mô hình NoSQL document, key–value, wide-column và graph, từ MongoDB, Redis, Cassandra đến Neo4j, đồng thời cân nhắc index, nhất quán, giao dịch, mở rộng và xử lý lỗi. Mục tiêu bài này là nhận diện, **đo và tối ưu một cách có bằng chứng** ba yếu tố: **chi phí tuần tự hóa**, **sao chép bộ nhớ**, **kích thước bản ghi**. Không giả định một driver hoặc format luôn nhanh nhất trong mọi workload.

### 1.1. Bạn sẽ làm được gì sau bài này?

- Phân biệt **kích thước dữ liệu logic**, **kích thước serialized trên wire**, **heap footprint** và **dung lượng storage/index**.
- Lập sơ đồ đường đi bytes/object từ client tới kho NoSQL và trở lại HTTP API.
- Hiểu ảnh hưởng của BSON, JSON/UTF-8, Redis value codecs, Cassandra CQL codecs và Neo4j graph result mapping.
- Nhận diện allocation, copying, boxing, object graphs, heap/direct memory, GC và chi phí mapping lặp.
- Dùng projection, paging/streaming, batching, giới hạn payload, schema/read-model phù hợp để giảm áp lực.
- Đo latency p50/p95/p99, allocation rate, bytes/request, GC, CPU và network với workload thực.
- Thiết kế benchmark công bằng cho read/write, cold/warm, mixed workload và dữ liệu không đồng đều.
- Giữ tính đúng về schema, số tiền, thời gian, bảo mật và nhất quán khi tối ưu.

**Nguyên tắc:** Tối ưu đúng là giảm công việc không cần thiết mà vẫn giữ business contract. Một payload nhỏ nhưng thiếu trường cần thiết, một buffer “zero-copy” đã bị giải phóng, hoặc một serializer làm mất precision **không phải cải thiện hiệu năng hợp lệ**.

## 2. Ba loại chi phí khác nhau nhưng thường bị gộp chung

### 2.1. Tuần tự hóa (serialization/deserialization)

Serialization biến object/giá trị từ biểu diễn trong bộ nhớ thành biểu diễn trao đổi/lưu trữ:

~~~text
Java Order POJO
  -> BSON codec / JSON serializer / CQL codec
  -> bytes

bytes
  -> decoder
  -> Java Order POJO / Document / Map
~~~

Chi phí có thể gồm duyệt object graph, kiểm tra kiểu, lookup codec, encode string UTF-8, cấp phát buffer, chuẩn hóa số/thời gian, xử lý null/missing và validate schema. Các driver có codec được tối ưu, nhưng vẫn phải trả chi phí biểu diễn dữ liệu. Một custom codec không tự nhanh hơn codec mặc định nếu chưa đo.

### 2.2. Sao chép bộ nhớ (memory copying)

Một payload có thể được copy khi:

- Network stack chuyển bytes vào bộ đệm của client hoặc khi TLS decrypt.
- Driver tập hợp frames/messages từ socket sang buffer đọc BSON/RESP/CQL/Bolt.
- Decoder tạo `byte[]`/`String`/collection mới.
- Application clone `Document`, map sang DTO rồi sang Map khác.
- Serializer tạo `String` JSON lớn trước khi chuyển sang `byte[]` UTF-8.
- Compression/TLS/output framework tạo hoặc tập hợp buffers trước khi gửi.

**Đếm các bản sao phải dựa trên profile của phiên bản driver/JDK/framework thực tế.** Không được mặc định mỗi đoạn trong sơ đồ luôn copy một lần; có đường đi sử dụng view, pooled buffer hoặc streaming. Ngược lại, “API dùng ByteBuffer” cũng không chứng minh đường đi zero-copy end-to-end.

### 2.3. Kích thước bản ghi (record/document/value size)

Kích thước càng lớn có thể làm tăng:

- Bytes qua mạng; độ trễ khi truyền và TLS/compression.
- Chi phí encode/decode, object allocation, memory retention.
- Số documents trên một batch hoặc trang đọc.
- Write amplification khi update nguyên document hoặc index nhiều fields.
- Khả năng tạo hot key, large partition, supernode, index bloat.
- Tail latency, retry payload và blast radius của một request lỗi.

Không chỉ tối ưu “kích thước trung bình”. Những bản ghi p99 rất lớn có thể quyết định p99 response latency và gây lỗi heap khi nhiều requests đồng thời.

## 3. Bốn phép đo kích thước tuyệt đối không được nhầm

| Phép đo | Nó mô tả | Ví dụ cách đo |
|---|---|---|
| **Logical content** | Dữ liệu nghiệp vụ cần biểu diễn | Các trường order, items, giá trị |
| **Serialized bytes** | Kích thước bytes BSON/JSON/RESP/driver protocol | Encode thực bằng codec, đo `byte[].length` |
| **Java heap retained** | Object graph giữ lại trên heap sau deserialize | Heap dump/JFR/Java object layout profiler |
| **Storage/index footprint** | Bytes trên disk/replicas/indexes/compression | DB storage/index metrics theo sản phẩm |

Hai document có cùng 1 KB BSON **không nhất thiết dùng 1 KB heap**. Nếu decode thành Map, HashMap entries, Strings và nested Lists, heap retained size có thể lớn hơn nhiều. Ngược lại, một định dạng nén trên disk có thể nhỏ hơn wire payload đáng kể. Storage index của một field nhiều chiều cũng có thể làm tổng chi phí cao hơn source document.

### 3.1. Ví dụ ước lượng chi phí theo tập kết quả

Giả sử một request trả **400 documents**, mỗi document có BSON trung bình **12 KiB**:

~~~text
Raw BSON across response:
    400 × 12 KiB = 4,800 KiB ≈ 4.69 MiB

Nếu mỗi document sau decode giữ khoảng 30 KiB heap:
    400 × 30 KiB = 12,000 KiB ≈ 11.72 MiB

Nếu mapping tạo DTO và JSON buffers bổ sung:
    peak live/allocated bytes có thể tăng thêm
    (phụ thuộc escape, reuse và lifetime).
~~~

**12 KiB và 30 KiB là số giả định để minh họa cách tính**, không phải tỷ lệ BSON→heap mặc định của MongoDB. Heap footprint thực cần đo bằng profiler với JDK, class layout, driver, collection sizes và chu kỳ sống object của ứng dụng.

### 3.2. Units: KB khác KiB, ký tự khác byte

~~~text
1 KB  = 1,000 bytes
1 KiB = 1,024 bytes
1 MiB = 1,048,576 bytes
~~~

Một ký tự ASCII trong UTF-8 thường dùng 1 byte; một chữ tiếng Việt có dấu **có thể dùng nhiều bytes**, và Java `String.length()` đếm UTF-16 code units, không phải số byte UTF-8 hay số grapheme người dùng nhìn thấy.

Đừng giới hạn payload bằng `text.length() <= 1024` rồi quảng cáo “tối đa 1 KiB JSON”. JSON escaping, quotes, names và nested objects còn làm serialized bytes thay đổi.

### 3.3. Ba khoảng bộ nhớ khi truyền một payload

~~~mermaid
flowchart LR
    SRC["Source bytes / wire"]
    BUF["Driver buffer\nheap hoặc direct"]
    OBJ["Java objects\nheap"]
    DTO["DTO / app state\nheap"]
    OUT["Serialized API bytes\nbuffers"]
    SRC --> BUF --> OBJ --> DTO --> OUT
~~~

Một số bước có thể nối trực tiếp hoặc dùng streaming, nhưng khả năng tận dụng lại không giống nhau ở mỗi driver. Câu hỏi thực tế là: **dữ liệu nào phải tồn tại đồng thời tại thời điểm peak?** Đây mới là cơ sở để ước tính nguy cơ `OutOfMemoryError` và GC pressure.

## 4. Bản ghi lớn và đường đọc làm phóng đại chi phí

### 4.1. Khi chỉ cần ba trường mà đọc cả document

Một order document gồm:

~~~json
{
  "_id": "t01|O-108",
  "tenantId": "t01",
  "status": "PAID",
  "createdAt": "2026-11-29T09:10:00Z",
  "customer": {
    "name": "Khách hàng ví dụ",
    "address": {"street": "Minh họa"}
  },
  "items": [
    {"sku": "A1", "qty": 1, "note": "Ghi chú"}
  ],
  "audit": {
    "history": ["nhiều sự kiện lịch sử"]
  }
}
~~~

Màn hình danh sách chỉ cần `_id`, `status` và `createdAt`. Nếu mỗi `audit.history` rất dài, việc đọc toàn document rồi xóa field `audit` ở Java **không tiết kiệm** network decode/memory cho những bytes đã đi qua.

Thường phải làm **projection phía server**:

~~~javascript
db.orders.find(
  {tenantId: "t01", status: "PAID"},
  {_id: 1, status: 1, createdAt: 1}
).limit(50)
~~~

Với MongoDB, projection có thể giảm bytes chuyển về và object allocations; một **covered query** còn phụ thuộc index phù hợp và query plan thực, không được suy rằng chỉ cần projection là sẽ không fetch documents.

### 4.2. N+1 queries cũng là phóng đại chi phí

~~~text
GET 50 orders
  -> 50 lần GET customer
  -> 50 lần GET shipping status
  -> 50 lần map DTO riêng
~~~

Ngay cả khi mỗi record rất nhỏ, network round trips và repeated codec work có thể chiếm phần lớn latency. Batch lookups theo khóa với giới hạn, read model hợp lý hoặc cache có semantics đúng có thể giảm chi phí hơn một custom serializer.

### 4.3. Read amplification và write amplification

**Read amplification:** để trả 2 KB thông tin hữu ích, backend phải đọc/deserialize 200 KB vì document chứa fields không liên quan hoặc query scan quá nhiều rows.

**Write amplification:** thay một trường status vài bytes nhưng phải cập nhật data structure/index/replicas, encode whole-document payload ở client hoặc sinh nhiều read projections. Write path của từng kho khác nhau: không thể mặc định MongoDB luôn rewrite nguyên document vật lý cho mọi `$set`, hoặc Cassandra chỉ ghi vài bytes trên disk khi có compaction/replication.

Đo từ query plan và storage/driver metrics, không diễn dịch trực tiếp từ số dòng Java code.

## 5. BSON, JSON và biên giới giữa wire protocol với API

### 5.1. BSON và JSON không tương đương về loại dữ liệu

| Kiểu | MongoDB BSON | JSON truyền thống | Nguy cơ khi chuyển |
|---|---|---|---|
| `ObjectId` | Kiểu 12-byte riêng | Chuỗi hoặc Extended JSON | Mất kiểu khi decode tùy ý |
| `Date` | Datetime milliseconds | String ISO-8601 / numeric | Timezone/precision |
| `Decimal128` | Decimal128 | Number hoặc string | JavaScript Number/Double mất precision |
| `Int32/Int64` | Phân biệt số nguyên | JSON number | Client có thể làm tròn 64-bit |
| Binary | BSON binary subtype | Base64 string/array | Tăng payload khi encode text |
| Missing/null | Hai trạng thái khác nhau | Null hoặc field vắng | Logic filter/update thay đổi |
| Arrays/documents | BSON length/type metadata | JSON syntax | Chi phí representation khác |

MongoDB lưu các documents bằng BSON; HTTP response của Java thường là JSON UTF-8. Việc gọi `document.toJson()` rồi đưa vào một JSON serializer lần nữa dễ tạo **hai lần encode, escape và cấp phát chuỗi**, thậm chí trả Extended JSON không đúng hợp đồng API.

### 5.2. Extended JSON không phải “BSON bytes trên mạng”

MongoDB Extended JSON thể hiện một số BSON types bằng đối tượng marker như `$date`, `$oid` hoặc `$numberDecimal`. Đây là cách biểu diễn **text**, có thể dài hơn và khác schema API mong đợi. Không đo `document.toJson().length()` rồi kết luận đó là số bytes BSON do driver gửi.

Khi đo:

1. Bên Java: đo kích thước **BSON encoded bằng đúng codec** khi cần dữ liệu BSON.
2. Bên HTTP: đo **JSON bytes thực** sau serializer, trước/sau compression tùy mục tiêu.
3. Bên DB/server: đo dữ liệu truy vấn và storage/index riêng, không dùng một số thay thế tất cả.

### 5.3. Bản ghi chứa rất nhiều field names

BSON lưu tên field trong mỗi document; với mảng lớn các embedded documents lặp lại nhiều field names, wire size có thể tăng. JSON cũng lặp field names. Một schema với hàng nghìn cặp key/value động có thể tốn đáng kể cho tên keys và object allocations.

Tối ưu không có nghĩa đổi field names thành `a`, `b` khắp hệ thống bằng mọi giá: khả năng đọc, schema compatibility, debugging và migration cũng có chi phí. Nếu cần schema compact cho stream lớn, so codecs/binary formats theo workload và khả năng versioning; không tối ưu vi mô trước khi đo.

## 6. Java: đo số byte UTF-8 thay vì đo độ dài String

### 6.1. Ví dụ đơn giản và có tính xác định

~~~java
import java.nio.charset.StandardCharsets;

public final class Utf8LengthExample {
    public static void main(String[] args) {
        String text = "Tiếng Việt có dấu";
        int utf16Units = text.length();
        int utf8Bytes = text.getBytes(
                StandardCharsets.UTF_8).length;

        System.out.printf(
                "UTF-16 units=%d, UTF-8 bytes=%d%n",
                utf16Units,
                utf8Bytes);
    }
}
~~~

`getBytes` **cấp phát một `byte[]` mới**, vì vậy không nên gọi nó chỉ để kiểm tra size của mỗi field trên đường request nóng nếu đã có buffer serialized sẵn. Đo thực tế ở **ranh giới serializer/output** sẽ có giá trị hơn việc mỗi request encode payload lần hai để lấy metric.

### 6.2. Kích thước JSON phụ thuộc escaping

~~~java
String raw = "Dòng 1\nDòng 2";

// Không phải JSON hợp lệ nếu chỉ ghép quotes quanh raw.
// Serializer phải escape newline thành \\n, dấu quotes, ...
~~~

Chuỗi có dấu xuống dòng/quotes/backslash có thể tạo JSON dài hơn raw UTF-8. Với dữ liệu khách hàng, serializer còn có chính sách null, field naming, date format, escaping và các module kiểu dữ liệu. Đừng ước tính HTTP payload bằng cách cộng `String.length()` của các trường.

### 6.3. Đo JSON bytes bằng Jackson có kiểm soát

Ví dụ Jackson 2.x với Java 17:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.json.JsonMapper;

public final class JsonPayloadSizer {
    // ObjectMapper được cấu hình xong trước khi chia sẻ.
    private final ObjectMapper mapper = JsonMapper.builder().build();

    public int measureBytes(Object response) throws Exception {
        byte[] encoded = mapper.writeValueAsBytes(response);
        return encoded.length;
    }
}
~~~

`writeValueAsBytes` tạo buffer bytes mới. Ví dụ phù hợp cho **benchmark hoặc sampling**, không nên encode toàn response hai lần ở production chỉ để đo byte count. Trong web framework, có thể đo output stream/buffer bytes sau serializer ở mức instrumentation, phân biệt **uncompressed application bytes** và **compressed wire bytes**.

Nếu DTO có Java `Instant` hoặc `Optional`, cấu hình Jackson modules/serializer tương ứng theo project. Không giả định một `ObjectMapper` mặc định hỗ trợ mọi Java Time type theo mong muốn.

## 7. Java: đo BSON bằng driver codec thay vì `toJson()`

### 7.1. Encode BSON với MongoDB Java Driver

~~~java
import org.bson.Document;
import org.bson.BsonBinaryWriter;
import org.bson.codecs.DocumentCodec;
import org.bson.codecs.EncoderContext;
import org.bson.io.BasicOutputBuffer;

public final class BsonPayloadSizer {
    public static int encodeSize(Document document) {
        BasicOutputBuffer output = new BasicOutputBuffer();
        try (BsonBinaryWriter writer =
                     new BsonBinaryWriter(output)) {
            new DocumentCodec().encode(
                    writer,
                    document,
                    EncoderContext.builder().build());
            return output.getPosition();
        }
    }
}
~~~

Đoạn này **mã hóa BSON để ước lượng kích thước document**. Trong production, collection có thể sử dụng `CodecRegistry` với custom codecs/POJO, nên phải đo **đúng codec được cấu hình** nếu muốn kết quả phản ánh wire record. Kích thước message thực còn có command envelope, protocol headers, batching, compression và TLS overhead.

Không dùng cách đo này trên mọi response để logging: việc encode lần hai chỉ để đo có thể **gây đúng vấn đề allocation/CPU đang muốn tối ưu**. Hãy sampling trong benchmark hoặc đo tại lớp transport nếu công cụ/driver hỗ trợ.

### 7.2. MongoDB giới hạn BSON document

Giới hạn kích thước document BSON của MongoDB thường là **16 MiB**. Đó là giới hạn của một document, **không phải ngưỡng được khuyến khích để tạo documents gần 16 MiB**. Một document vài MiB có thể đủ gây latency/GC/throughput xấu khi nhiều requests cùng đọc.

Đừng nhầm:

- `maxBsonObjectSize`: giới hạn document.
- `maxMessageSizeBytes` và giới hạn batch/commands: giới hạn truyền.
- Collection index bounds, grid/file storage: quy tắc khác.

Driver thường tự split large batches theo giới hạn server; nhưng một **document quá lớn không thể được sửa bằng việc giảm batch size**. Cần thay data model hoặc lưu blob ngoài document.

### 7.3. Hai rủi ro khi serialize document nhiều lần

~~~text
Mongo BSON -> Document -> Jackson converts to JSON
Mongo BSON -> Document -> toJson String -> Jackson String JSON
~~~

Đường thứ hai có thể biến một JSON string thành JSON string literal được escape lần nữa, tạo data contract sai. Nó cũng tạo String trung gian có thể giữ một bản sao payload lớn trong heap. Nên dùng DTO và **một serializer đúng** cho API, hoặc viết streaming serializer khi có nhu cầu/benchmark rõ.

## 8. MongoDB: server-side projection và mapping có kiểu

### 8.1. Đưa projection vào `find`

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Projections;
import com.mongodb.client.model.Sorts;
import org.bson.Document;

import java.util.ArrayList;
import java.util.List;

public final class MongoOrderSummaryReader {
    private final MongoCollection<Document> collection;

    public MongoOrderSummaryReader(
            MongoCollection<Document> collection
    ) {
        this.collection = collection;
    }

    public List<Document> readPage(
            String trustedTenantId,
            int limit
    ) {
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException(
                    "limit must be 1..100");
        }
        return collection
                .find(Filters.eq("tenantId", trustedTenantId))
                .projection(Projections.fields(
                        Projections.include(
                                "_id", "status", "createdAt")))
                .sort(Sorts.ascending("_id"))
                .limit(limit)
                .into(new ArrayList<>());
    }
}
~~~

Đây là read page đầu tiên. Production cần cursor/keyset pagination ổn định, tenant authorization từ authenticated context, timeouts và index phù hợp. `_id` mặc định có trong MongoDB projection nếu không loại rõ; ở đây chủ động include.

So với việc tải full document rồi `document.remove("audit")`, server projection có thể giảm **bytes trên mạng + decode allocations + heap lifetime**.

### 8.2. Typed POJO/record có phải luôn nhanh hơn Document?

Không có quy tắc “POJO luôn nhanh hơn Map” cho mọi driver:

- `Document` thường biểu diễn field map động, lồng nhiều `List`/`Document`.
- Typed DTO/record giúp chỉ mang dữ liệu cần thiết, tránh mapping lặp và lỗi ép kiểu.
- POJO codec có metadata/reflection/cache/constructor costs; record/immutable mapping có các yêu cầu riêng.
- Nếu API chỉ cần binary pass-through, decode thành nhiều Java objects có thể không cần thiết.
- Nếu nghiệp vụ cần validate/transform fields, việc bỏ decode có thể không đúng.

Hãy profile **toàn đường xử lý**, không chỉ encode benchmark của một object. Một POJO giảm heap retained size nhưng tạo thêm DTO bản sao có thể làm peak allocation tăng khi application vừa giữ Document vừa giữ DTO.

### 8.3. Tắt field không cần không có nghĩa có covered query

Giả sử query filter trên `tenantId` và sort `createdAt`, projection `status`. MongoDB có thể phải fetch document nếu index không chứa đủ trường, dù response nhỏ. Cần `explain("executionStats")` để xem index scan/docs examined, sort và fetch. Projection tối ưu **payload**, index tối ưu **lookup**, hai quyết định liên quan nhưng khác.

### 8.4. Mảng embedded lớn và tách read model

Một Order chứa 100.000 audit events trong `history[]` sẽ bị lặp lại chi phí khi phần lớn request chỉ cần status/total. Thay vì nhúng lịch sử tăng vô hạn vào document, cân nhắc:

~~~text
orders:
    _id, tenantId, status, totalMinor, createdAt

order_audit:
    orderId, eventId, occurredAt, eventType
    partition/index phù hợp query theo order/time
~~~

Đánh đổi là thêm truy vấn và consistency giữa các collections; cần cân nhắc transaction/outbox khi hai records có invariant chung. Không tách mọi mảng nhỏ chỉ vì sợ document lớn; lợi ích phụ thuộc access pattern và growth.

## 9. Kích thước một response ảnh hưởng memory trước khi HTTP ghi ra

### 9.1. `into(List)` khác đọc cursor từng phần

Ví dụ:

~~~java
List<Document> all = collection.find(filter)
        .into(new ArrayList<>());
~~~

Nếu không có `limit` và query trả hàng triệu documents, Java có thể giữ **toàn bộ decoded objects** trong heap. Với một job export/report lớn, lựa chọn này dễ gây GC pressure/OOM.

Đường đọc incremental:

~~~java
import com.mongodb.client.MongoCursor;
import org.bson.Document;

try (MongoCursor<Document> cursor =
             collection.find(filter)
                     .batchSize(250)
                     .iterator()) {
    while (cursor.hasNext()) {
        Document document = cursor.next();
        processOne(document);
    }
}
~~~

`batchSize` điều chỉnh số documents mỗi server batch/cursor network round trip tùy server/driver; nó **không tự giới hạn tổng số documents** trong query. `processOne` phải xử lý xong/ghi ra downstream có backpressure, không tích lũy lại mọi document vào một `List` khác.

### 9.2. Cursor streaming không bảo đảm zero allocations

Mỗi document vẫn có thể được decode thành `Document`/POJO, strings và nested objects. Tuy nhiên streaming có thể giảm **số objects đang sống đồng thời**, khiến GC dễ xử lý hơn và giảm peak heap. Nó đổi giữa throughput, network round trips, thời gian giữ cursor và khả năng retry/resume.

Với HTTP streaming, cần tính việc client disconnect/cancel, timeout, partial response, sorting stable và việc đọc source kéo dài. Một API cần snapshot nhất quán không thể tự chuyển sang streaming không ràng buộc và gọi đó là cùng semantics.

### 9.3. Keyset pagination và kích thước page

Nếu API chỉ trả 50 orders, query nên đặt `limit(50)` tại source và dùng một cursor/keyset theo index. Dùng `skip(500000)` có thể khiến DB phải duyệt nhiều rows trước khi trả kết quả; không liên quan trực tiếp serialization nhưng làm tổng latency cao.

Một page 10.000 documents lớn có thể quá tải network/heap dù database index hiệu quả. Chọn page size dựa trên **byte budget, record-size distribution và SLA**, không chỉ số rows.

## 10. Redis: key/value serialization và áp lực bản sao

### 10.1. Redis nhỏ và nhanh không miễn phí encode/decode

Một Java service dùng Redis để cache Order:

~~~text
Order POJO
  -> JSON serializer
  -> String UTF-8 bytes
  -> Redis SET

Redis GET bytes
  -> decode UTF-8 String
  -> JSON parser
  -> Order POJO
~~~

Nếu Redis hit latency là 1 ms nhưng mỗi GET trả JSON 500 KB, chi phí JSON parsing + heap allocation có thể lớn hơn thời gian server xử lý. Đo response size và parse time. Redis giữ giá trị trên memory, nhưng key/value large còn ảnh hưởng network, persistence/replication, eviction và memory fragmentation.

### 10.2. Dùng một codec xuyên các đường ghi/đọc

Khi viết một Java Redis adapter, cần xác định:

- Key encoding: UTF-8 và namespace/tenant-safe stable key.
- Value format: JSON, MessagePack, CBOR, protobuf hay raw bytes theo use case.
- Schema version, compatibility khi rolling deploy.
- TTL, maximum value size và cache invalidation.
- Mã hóa/giảm field nhạy cảm trước khi cache.
- Serialization errors và chính sách xóa/quarantine keys không decode được.

Không tự chọn “binary luôn nhanh hơn JSON”; varint length, dictionary, reflection/mapping và compression có thể làm kết quả khác ở dữ liệu nhỏ.

### 10.3. Ví dụ Redis serializer cho String và byte[]

Ví dụ với Lettuce dùng `RedisCodec<String, byte[]>` để ứng dụng đưa bytes đã encode sẵn:

~~~java
import io.lettuce.core.codec.RedisCodec;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;

public final class Utf8KeyBinaryValueCodec
        implements RedisCodec<String, byte[]> {

    @Override
    public String decodeKey(ByteBuffer bytes) {
        return StandardCharsets.UTF_8.decode(bytes).toString();
    }

    @Override
    public byte[] decodeValue(ByteBuffer bytes) {
        byte[] value = new byte[bytes.remaining()];
        bytes.get(value);
        return value;
    }

    @Override
    public ByteBuffer encodeKey(String key) {
        return StandardCharsets.UTF_8.encode(key);
    }

    @Override
    public ByteBuffer encodeValue(byte[] value) {
        return ByteBuffer.wrap(value);
    }
}
~~~

Ở đây `decodeValue` **cấp phát và copy một `byte[]`**, còn `ByteBuffer.wrap` tạo một view object quanh bytes nhưng **không tự copy mảng** tại bước đó. Driver/network có thể copy sau. Với production, đánh giá buffer lifetime, thread-safety, byte-array ownership và version library; không đưa một mutable array vào pipeline bất đồng bộ rồi sửa nó trước khi driver gửi xong.

### 10.4. Pipeline giảm round-trip, không giảm tổng payload

Nếu gửi 100 `SET` chứa 500 KiB mỗi value, pipelining có thể giảm chờ mạng nhưng vẫn truyền khoảng **50 MiB payload thô**, cộng overhead. Nén/giảm value fields có thể tác động đáng kể hơn việc tăng pipeline size.

Redis pipeline có thể tích lũy commands/responses trong buffers, cần giới hạn pending bytes, không chỉ số operations. Pipeline không atomic; mỗi operation có thể thành công/thất bại riêng và retries cần idempotency.

### 10.5. Cache object lớn làm cache hit đắt

Nếu UI chỉ cần `status` mà cache value chứa cả lịch sử 5 MB, mỗi hit vẫn decode toàn value (trừ khi có thiết kế field access phù hợp). Có thể cache read-optimized summary tách biệt, giữ TTL/invalidations và phân quyền đúng. Không nhân mọi document sang Redis vô hạn vì “RAM nhanh” — memory capacity, eviction, replication và high-cardinality keys có giá.

## 11. Cassandra: CQL rows, codec và phân trang

### 11.1. CQL row representation khác MongoDB document

Với Cassandra, Java Driver nhận các rows có typed CQL columns. Driver dùng codecs để chuyển `text/varchar, int, bigint, timestamp, uuid, decimal, list/map/set, blob`... sang Java values. Chi phí không chỉ do kích thước value:

- Mỗi CQL value được decode theo kiểu và protocol.
- Collection columns lớn (`list<text>`, `map<...>`) có thể tạo nhiều Java objects.
- Nullable fields và columns có dynamic lengths ảnh hưởng decode path.
- Rows trải nhiều partitions có read amplification/network latency khác so với query đúng partition.
- Java mapping sang `Map<String,Object>` rồi sang DTO có thể nhân allocations.

Chọn đúng partition/key/query thường hiệu quả hơn việc tự thay codecs trên một truy vấn sai mô hình.

### 11.2. Chỉ SELECT các columns cần thiết

Một bảng phù hợp đường đọc:

~~~sql
CREATE TABLE orders_by_tenant (
    tenant_id text,
    order_id text,
    status text,
    created_at timestamp,
    details_json text,
    PRIMARY KEY ((tenant_id), order_id)
);
~~~

Đây chỉ là schema ví dụ; partition `tenant_id` có thể bị **quá lớn/hot** khi tenant có hàng triệu orders. Với dữ liệu thực, cần partitioning/bucketing theo access pattern để tránh unbounded partitions.

Nếu API chỉ cần status, tránh:

~~~sql
SELECT * FROM orders_by_tenant WHERE tenant_id = ?;
~~~

Thay vào đó chọn các columns cần:

~~~sql
SELECT order_id, status, created_at
FROM orders_by_tenant
WHERE tenant_id = ?;
~~~

Thêm paging/limit và phạm vi partition có kiểm soát. Cassandra không hỗ trợ lọc/sort tùy ý như SQL OLTP thông thường; thiết kế bảng theo query path là điều kiện tiên quyết.

### 11.3. Java Driver 4.x: cỡ trang không phải tổng giới hạn

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.ResultSet;

import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

public final class CassandraOrderSummaries {
    public record Summary(
            String orderId,
            String status,
            Instant createdAt
    ) {}

    private final CqlSession session;
    private final PreparedStatement select;

    public CassandraOrderSummaries(CqlSession session) {
        this.session = session;
        this.select = session.prepare(
                "SELECT order_id, status, created_at " +
                "FROM orders_by_tenant WHERE tenant_id = ?");
    }

    public List<Summary> readAtMost(
            String trustedTenantId,
            int maxRows
    ) {
        if (maxRows < 1 || maxRows > 500) {
            throw new IllegalArgumentException(
                    "maxRows must be 1..500");
        }

        BoundStatement statement = select
                .bind(trustedTenantId)
                .setPageSize(100);
        ResultSet rows = session.execute(statement);

        List<Summary> output = new ArrayList<>();
        for (Row row : rows) {
            output.add(new Summary(
                    row.getString("order_id"),
                    row.getString("status"),
                    row.getInstant("created_at")));
            if (output.size() >= maxRows) {
                break;
            }
        }
        return List.copyOf(output);
    }
}
~~~

**Cảnh báo:** `setPageSize(100)` điều khiển fetch/page size (lý tưởng là number of rows/page), **không giới hạn tổng kết quả**. Java loop dừng ở `maxRows` sau khi nhận rows, nhưng server có thể đã trả một page lớn; nên thiết kế API pagination với paging state đúng contract. Driver có thể tự tải page tiếp theo khi iteration vượt page hiện tại; behavior theo driver/settings.

Đừng expose raw paging state cho người dùng không tin cậy mà không bảo vệ scope/tenant, expiry và query parameters. Với query order/filter khác nhau, state cũ không nhất thiết hợp lệ.

### 11.4. Large partitions, collections và tombstones

Một partition chứa hàng triệu rows gây rủi ro cho storage read/compaction, đặc biệt nếu query liên tục quét cùng partition. Một collection column chứa hàng chục nghìn values có thể decode thành nhiều Java objects ngay khi chỉ cần vài phần tử. Với Cassandra:

- Dùng partition key/time buckets phù hợp truy vấn.
- Tránh collection values tăng vô hạn.
- Dùng row-per-event với clustering key khi cần đọc từng khoảng.
- Quản lý TTL/tombstones và đo `tombstones scanned`/read latency.
- Đừng tăng fetch size để che query plan sai: sẽ tăng bytes/heap pressure.

Không cố đưa Cassandra thành một document store với blob JSON khổng lồ ở mỗi row nếu ứng dụng chủ yếu query theo một số fields. Nếu cố tình lưu JSON blob, hãy đo chi phí parse ở Java và xem có cần read model theo fields không.

## 12. Neo4j: số rows, properties và số path có thể phình to rất nhanh

### 12.1. Trả cả path khác trả vài property

Ví dụ Cypher:

~~~cypher
MATCH (customer:Customer {
  tenantId: $tenantId,
  id: $customerId
})-[:PLACED]->(order:Order)
RETURN order.id AS id, order.status AS status
LIMIT $limit;
~~~

Nó trả scalar fields nhỏ. Nếu thay bằng:

~~~cypher
MATCH p = (customer:Customer)-[*1..4]->(related)
WHERE customer.tenantId = $tenantId
RETURN p
LIMIT $limit;
~~~

thì có thể trả nhiều nodes, relationships, paths và properties. Lượng dữ liệu trả từ Neo4j Bolt driver và số Java objects được materialize có thể tăng nhiều. **LIMIT trên kết quả cuối không luôn giới hạn được lượng path expansions trung gian**, do đó cần kiểm soát fan-out, direction, labels, depth và query plan.

### 12.2. Java Neo4j Driver: map scalar thay vì giữ toàn result graph

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.Record;
import org.neo4j.driver.Result;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;

public final class Neo4jOrdersReader {
    public record Summary(String id, String status) {}

    private final Driver driver;
    private final String database;

    public Neo4jOrdersReader(
            Driver driver,
            String database
    ) {
        this.driver = driver;
        this.database = database;
    }

    public List<Summary> readRecent(
            String trustedTenantId,
            String customerId,
            int limit
    ) {
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit");
        }
        String query = """
            MATCH (c:Customer {
              tenantId: $tenantId,
              id: $customerId
            })-[:PLACED]->(o:Order)
            WHERE o.tenantId = $tenantId
            RETURN o.id AS id, o.status AS status
            ORDER BY id
            LIMIT $limit
            """;

        SessionConfig config = SessionConfig.builder()
                .withDatabase(database)
                .build();

        try (Session session = driver.session(config)) {
            return session.executeRead(tx -> {
                Result result = tx.run(query, Map.of(
                        "tenantId", trustedTenantId,
                        "customerId", customerId,
                        "limit", limit));
                List<Summary> output = new ArrayList<>();
                while (result.hasNext()) {
                    Record row = result.next();
                    output.add(new Summary(
                            row.get("id").asString(),
                            row.get("status").asString()));
                }
                return List.copyOf(output);
            });
        }
    }
}
~~~

Truy vấn chỉ trả hai fields; Java tạo DTO nhỏ, không giữ cả graph/path. Nhưng đây là ví dụ thiết kế; sản phẩm thật cần index/constraint phù hợp, authorization ở source (kể cả quan hệ), cursor paging ổn định và timeout. Driver `Driver` quản lý dùng chung, `Session` đóng sau operation; đừng chia sẻ `Session` giữa threads như một object an toàn mặc định.

### 12.3. `UNWIND` batch params cũng phải đo payload

Gửi 20.000 maps Java chứa dozens fields trong một parameter `$rows` có thể làm ứng dụng và Bolt client giữ một object graph lớn, serialize payload lớn và giữ transaction lâu. Chia chunks phù hợp, chỉ truyền properties cần thay, xác minh data types và dùng managed transaction đúng semantics. Nếu chia thành nhiều transactions, các chunks đã commit không tự rollback khi chunk sau lỗi; cần idempotency/recovery.

### 12.4. Graph projection có thể thay đổi độ lớn do fan-out

Một node có degree 10 so với node degree 500.000 sẽ làm query expansion khác hẳn. Đo degree distribution (p50/p95/p99), relationship types, max depth và query plan. Không chỉ xem average node size. Một “supernode” cũng có thể gây response cực lớn khi client trả toàn bộ relationships; **hạn chế query theo ý nghĩa**, không chỉ tăng heap.

## 13. Heap, off-heap và direct buffers trong Java

### 13.1. Ba vùng thường được nhìn thấy

| Vùng | Ai quản lý chính | Cần theo dõi |
|---|---|---|
| Java heap | GC và object allocation | Live/retained heap, allocation rate, GC pauses |
| Direct/native memory | JVM/native libs/network framework | Direct buffer pools, native memory pressure, cleanup |
| OS page cache/kernel socket buffers | OS và network/storage stack | I/O, page cache, network throughput/queue |

Một ứng dụng có `-Xmx2g` không có nghĩa container chỉ dùng tối đa 2 GB. JVM còn có metaspace, thread stacks, code cache, direct buffers, JNI/native allocations và các bộ phận runtime khác. Trong container, đặt memory limit cần tính **tổng RSS/native pressure**, không chỉ heap.

### 13.2. `ByteBuffer.wrap` không phải file/network zero-copy

~~~java
import java.nio.ByteBuffer;

byte[] bytes = new byte[1024];
ByteBuffer view = ByteBuffer.wrap(bytes);

// view chia sẻ nội dung array bytes.
ByteBuffer readOnly = view.asReadOnlyBuffer();
~~~

`wrap` và `asReadOnlyBuffer` tạo object view/buffer metadata, **không copy toàn byte array tại bước tạo view**, nhưng dữ liệu vẫn thuộc `byte[]` trên heap. Khi driver encode, TLS encrypt hoặc socket write, có thể phát sinh copies; cần profile đúng pipeline.

### 13.3. `slice()` chia sẻ storage, có nguy cơ lifetime

~~~java
ByteBuffer original = ByteBuffer.allocate(1024);
original.position(100);
original.limit(200);
ByteBuffer slice = original.slice();

slice.put(0, (byte) 42);
// Byte ở vị trí 100 của original cũng đổi.
~~~

Buffer view không có quyền sở hữu độc lập. Nếu ứng dụng trả lại buffer vào pool rồi vẫn giữ `slice`, downstream có thể đọc dữ liệu bị ghi đè. Đây là **memory correctness bug**, không chỉ performance issue.

### 13.4. Direct buffer: lợi ích và rủi ro

~~~java
ByteBuffer direct = ByteBuffer.allocateDirect(64 * 1024);
~~~

Direct buffers có thể giúp một số I/O paths giảm copying qua heap, nhưng cấp phát/thu hồi có chi phí và vẫn cần quản lý. Không tạo một direct buffer mới cho mỗi record nhỏ rồi cho rằng nhanh hơn. Trong framework dùng pooled, reference-counted buffers (ví dụ Netty `ByteBuf`), phải tuân thủ **retain/release và ownership** đúng API. Sử dụng sau release hoặc double release có thể gây lỗi khó tìm.

**Không có một lời gọi “zeroCopy()” bảo đảm end-to-end zero-copy** từ document MongoDB đến TLS-encrypted HTTP response: decoding, business mapping và encryption có thể yêu cầu transformations/copies.

## 14. Object graphs, boxing và GC allocation pressure

### 14.1. Vì sao Map-heavy DTO có thể dùng nhiều heap?

Một document có 50 fields khi decode thành:

~~~text
Document/HashMap object
  -> internal bucket array
  -> map entries
  -> String keys/values
  -> boxed Integers/Longs
  -> nested Lists/Maps
~~~

Mỗi object có header, alignment và references tùy JVM, compressed oops, array layout và collection implementation. Không đo bằng cách cộng kích thước JSON text; dữ liệu đã được parse thành object graph có chi phí quản lý riêng.

Ví dụ 100.000 small items với mỗi item có 10 fields có thể tạo hàng triệu objects nếu representation dùng nested maps. Một DTO có trường primitive/specified types có thể giảm allocation, nhưng điều đó phải được đo và không đánh đổi schema flexibility cần thiết.

### 14.2. Boxing/unboxing trong vòng lặp

~~~java
long sum = 0;
for (long value : primitiveValues) {
    sum += value;
}
~~~

Nếu values là `List<Long>`, có các boxed objects/references hoặc overhead từ source representation; nếu chuyển từ List sang primitive array có thể cải thiện footprint cho workload số lớn. Nhưng các query results từ driver có thể có null, schema evolution và loại dữ liệu khác; tránh “tối ưu” làm mất null semantics hoặc precision.

### 14.3. Giữ objects lâu làm GC khó hơn

Hai implementation:

~~~text
A. Decode page 200 docs, transform, send, release references.
B. Decode 200,000 docs into one List, then start transform.
~~~

B có live set lớn, có thể thúc đẩy promotion/old-gen pressure và pause tăng. A thường giảm peak memory nếu downstream thực sự xử lý từng page và không gom lại trong một buffer khác. Với data streaming, vẫn cần giới hạn in-flight pages, không chỉ đặt batchSize.

### 14.4. GC metrics cần nhìn cùng với allocation rate

Theo dõi:

- Allocation bytes/s hoặc bytes/request theo query class.
- Young/old GC frequency, pause durations và heap occupancy sau GC.
- p95/p99 response latency tương quan với GC, CPU/memory throttling.
- Concurrent connections/requests, page size và pending futures.
- Direct/native buffers nếu framework sử dụng.

Không kết luận “GC là vấn đề” chỉ vì thấy một log `GC pause 20ms`: phải so với end-to-end latency và tail events. Ngược lại, average throughput ổn có thể che p99 bị spikes vì allocation bursts.

### 14.5. Không giữ raw data trong log hoặc trace

Một profiler/trace wrapper vô tình log JSON response 5 MB mỗi request có thể tạo thêm serialization/copy và I/O, đồng thời lộ thông tin khách hàng. Logging chỉ record-size histogram hoặc sampled redacted metadata, không giữ raw payload/credentials. Một tác vụ “debug performance” không được làm production chậm hơn nhiều và vi phạm bảo mật.

## 15. Compression: giảm bytes nhưng thêm CPU và buffers

### 15.1. Bốn điều kiện để compression có lợi

Compression hiệu quả khi:

1. Payload có tính lặp/entropy phù hợp.
2. Network bandwidth hoặc transfer latency là nút thắt đáng kể.
3. CPU encode/decode còn budget.
4. Chi phí buffer/copy và latency thêm không vượt lợi ích.

Ví dụ JSON logs lặp field names có thể nén tốt; ảnh JPEG/PNG và một số vector/binary payload đã nén có thể giảm rất ít, thêm CPU.

### 15.2. Compression ở các lớp khác nhau

~~~text
Source DB storage compression
    != DB wire-protocol compression
    != Redis value compressed by application
    != HTTP Content-Encoding gzip/br
    != TLS record overhead
~~~

Một document nén trên disk vẫn có thể được driver decode thành objects với footprint lớn. Nén HTTP giúp giảm bytes xuống client nhưng Java có thể vẫn phải tạo một large JSON representation trước khi nén, tùy framework.

### 15.3. Benchmark phải có hai phía

| Metric | Không nén | Có nén |
|---|---|---|
| Uncompressed payload bytes | Giữ nguyên | Giữ nguyên |
| Compressed network bytes | Cao hơn nếu compress tốt | Có thể thấp hơn |
| Encode/decode CPU | Thấp hơn ở bước compression | Cao hơn |
| Buffer/heap peak | Tùy pipeline | Có thể tăng |
| p95/p99 latency | Phụ thuộc network/CPU | Có thể tốt hơn hoặc xấu hơn |
| Cost | Network và CPU | Cân bằng lại |

Không bật nén toàn bộ traffic chỉ từ một microbenchmark string. Thử trên query mix, record-size distribution và concurrency thật; tránh nén các dữ liệu chứa secrets cùng attacker-controlled input trong ngữ cảnh rủi ro side-channel nếu có.

## 16. Kích thước bản ghi và băng thông: chi phí có thể tính được

### 16.1. Ước lượng throughput bytes thô

Giả sử read API đạt 1.000 requests/s, mỗi response trước nén trung bình 32 KiB:

~~~text
Application response bytes per second:
  1,000 × 32 KiB = 32,000 KiB/s
                    ≈ 31.25 MiB/s
                    ≈ 262 Mb/s (theoretical bits)
~~~

Đây chỉ là **application payload**, không tính TLS/HTTP headers, retries, DB read payload, replicas hay connection overhead. Với traffic hai chiều và source/target ở nhiều zones, network egress có thể lớn hơn nhiều.

### 16.2. p99 size quan trọng hơn average

Nếu 99% documents là 2 KiB, 1% documents là 2 MiB, trung bình chưa nói đủ về peak: một request lấy 50 documents lớn có thể giữ khoảng 100 MiB raw bytes **trước** khi decode/mapping/JSON. Một đội nên đo histogram bytes per record và bytes per response, không chỉ average `BSONObjectSize` hoặc row count.

### 16.3. Ước lượng số requests đồng thời

Nếu service có 200 in-flight requests, mỗi request tạm giữ 2 MiB encoded bytes + 5 MiB object/DTO data:

~~~text
Estimated concurrent live payload:
  200 × (2 + 5) MiB = 1,400 MiB
~~~

Đây là mô hình thô; objects/buffers có lifetime khác nhau và không nhất thiết peak cùng lúc. Dùng nó để tìm **giới hạn nguy hiểm** và thiết kế max bytes/in-flight requests; đo thực bằng heap allocation sampling và JFR.

### 16.4. Retry amplification và duplicate payload

Một 5 MiB request timeout rồi retry 3 lần có thể truyền 15 MiB application bytes cho cùng logical operation, cộng backend I/O. Nếu có network congestion, retries vô điều kiện làm overload nặng hơn. Giới hạn batch bytes, retry budget và idempotency để tránh vừa tăng bandwidth vừa nhân đôi writes.

## 17. Chọn kích thước bản ghi theo truy vấn, không theo sự tiện lợi khi lưu

### 17.1. Embedded hay referenced?

Ví dụ một đơn hàng:

~~~text
Order:
    orderId
    status
    summary
    lineItems[...]
    auditTrail[...]
    invoices[...]
    comments[...]
~~~

Thiết kế embedded phù hợp khi một nhóm fields thường được đọc/sửa cùng nhau, bounded và consistency có lợi khi cùng một document. Thiết kế referenced/child collection phù hợp khi dữ liệu phát triển lâu dài, có vòng đời/retention khác nhau và query thường chỉ cần tập con.

| Câu hỏi | Embedded có thể thuận lợi | Referenced/read model riêng có thể thuận lợi |
|---|---|---|
| Mỗi lần đọc đều cần toàn bộ? | Có | Ít hơn |
| Một mảng tăng vô hạn? | Rủi ro document bloat | Chia rows/events |
| Cần transaction trong cùng document? | Có thể đơn giản hơn | Cần cân nhắc consistency |
| Trường lớn thay đổi rất thường xuyên? | Có thể gây nhiều work | Tách hot/cold fields |
| Đọc danh sách chỉ cần summary? | Projection hỗ trợ | Summary collection/read model |
| Thông tin có TTL/retention riêng? | Phức tạp hơn | Tách vòng đời |

Không phải cứ record lớn là tách: thêm query, joins ở Java và distributed consistency cũng tạo chi phí. Phải benchmark **các access pattern thật** và tính write amplification.

### 17.2. Hot/cold field split

Ví dụ:

~~~text
order_summary:
    _id, tenantId, status, totalMinor, updatedAt

order_details:
    _id, tenantId, items, deliveryAddress

order_audit:
    orderId, eventId, occurredAt, actor, action
~~~

UI danh sách đọc `order_summary`; UI detail đọc thêm `order_details`; trang history đọc `order_audit` theo trang. Giá của mô hình là nhiều indexes, cập nhật projection và logic source revision/caching. Nếu status và total phải luôn nhất quán, cần nêu rõ nguồn có thẩm quyền và cách projection cập nhật sau commit.

### 17.3. Tránh blob nhị phân lớn trong mỗi row nếu không cần truy vấn

Ảnh, PDF, tài liệu scan hoặc payload bất biến nhiều MB thường thích hợp với object/blob storage và metadata theo business key trong DB, nếu access pattern/chi phí/khả năng sẵn sàng phù hợp. Nếu cần atomic business transaction giữa metadata và blob, phải có workflow upload-state/compensation, không giả định DB và object storage commit cùng lúc.

Thêm blob ngoài DB còn có nghĩa vụ bảo mật: signed URLs, virus scanning nếu nhận upload, encryption, retention, data deletion và quyền theo tenant.

### 17.4. Tách nhưng không nhân bản field nhạy cảm

Một read model nhẹ thường chỉ cần fields được phép dùng, không phải toàn bộ source record. Sao chép toàn bộ địa chỉ, token, notes nhạy cảm sang Redis/search để tránh thêm một query có thể vi phạm data minimization. Đặt allowlist, authorization và retention trước khi quyết định cấu trúc DTO/index.

## 18. Kích thước bản ghi theo từng kho NoSQL

### 18.1. MongoDB document

Rủi ro tăng theo size: BSON document limit, large array/embedding, đọc/ghi index fields và độ phình khi schema thay đổi. Cần:

- Giới hạn `items[]`/`audit[]` theo nhu cầu; dữ liệu lịch sử tách theo page/time.
- Server projection và index keys phù hợp.
- Kiểm tra `$bsonSize` trên sample/aggregate có bảo vệ nguồn tài nguyên.
- Đo number of keys, embedded depth, large field percentiles.
- Tính retry payload khi update/upsert, đặc biệt khi application gửi replacement document.

### 18.2. Redis value và key

Một key rất lớn có thể làm blocking/lifecycle issues khi serialization, replication hoặc eviction, tùy operation/Redis version. Key name cũng chiếm memory; namespace quá dài nhân với hàng triệu keys làm tăng footprint. Chọn short stable keys nhưng vẫn rõ tenant/domain, tránh collisions và nguy cơ cross-tenant.

Không gộp một object hash khổng lồ cho mọi tenant chỉ để tiết kiệm key count: hot key và inability to expire parts separately có thể nghiêm trọng hơn.

### 18.3. Cassandra row/partition

Một CQL row không nhất thiết có tất cả fields populated, nhưng **partition** có thể chứa rất nhiều rows/tombstones. Một partition quá lớn gây latency, repairs và compaction pressure, kể cả khi từng row rất nhỏ. Đo partition sizes, row sizes, tombstone scans và latency theo partition key.

Điều cần tối ưu có thể là **khóa phân vùng và time bucketing**, không phải binary codec.

### 18.4. Neo4j node/relationship/path

Một node chứa nhiều properties hoặc quan hệ cardinality lớn có thể tạo response nặng nếu `RETURN n`/`RETURN p`. Với graph, fan-out và số paths là “payload size multiplier” đặc trưng; giới hạn độ sâu, relationship type, projections và bounds theo nghiệp vụ.

Không gắn một JSON blob cực lớn vào property rồi tiếp tục query mọi node chỉ để lấy hai scalar fields.

### 18.5. Bảng hướng chọn công cụ đo

| Kho | Một đơn vị nên đo | Phần thường gây amplification |
|---|---|---|
| MongoDB | BSON bytes/document, docs examined/returned | Embedded arrays, fetched fields |
| Redis | Key/value bytes, commands/pipeline bytes | Huge values, keys, replication, JSON decode |
| Cassandra | Bytes/row và partition, page/fetch bytes | Large partitions, collections, tombstones |
| Neo4j | Nodes/relationships/path results, Bolt bytes | Path fan-out, `RETURN p`, large row sets |
| Search store | Index doc bytes, source fields, shard results | Nested docs, highlighting, large aggregations |

Các metrics cụ thể phụ thuộc phiên bản/đường quan sát; không tự đặt tên counter rồi cho rằng database cung cấp sẵn.

## 19. Batch size: giảm round trip nhưng có thể tăng peak heap

### 19.1. Batch là tối ưu nhiều chiều

Giả sử nạp 10.000 records:

~~~text
Batch size 1:
    10,000 requests, overhead nhiều, memory thấp mỗi request.

Batch size 100:
    ~100 requests, balance overhead/memory.

Batch size 10,000:
    Một logical batch lớn, có thể bị split bởi driver,
    peak buffers, retries và latency cao hơn.
~~~

Không có kích thước chuẩn cho mọi kho. MongoDB driver có server limits và split mechanics, Cassandra batch có semantics/overhead riêng, Redis pipeline khác transaction, Neo4j `UNWIND` trong một transaction có memory/lock time riêng. Chọn size theo **operations + total bytes + latency + error granularity**.

### 19.2. Giới hạn theo bytes thay vì chỉ số rows

Ví dụ một chunk builder ở tầng ứng dụng:

~~~java
import java.util.ArrayList;
import java.util.List;

public final class ByteBudgetChunker<T> {
    public record Item<T>(T value, int estimatedBytes) {}

    public static <T> List<List<T>> chunk(
            List<Item<T>> input,
            int maxItems,
            long maxEstimatedBytes
    ) {
        if (maxItems < 1 || maxEstimatedBytes < 1) {
            throw new IllegalArgumentException(
                    "invalid chunk limits");
        }
        List<List<T>> chunks = new ArrayList<>();
        List<T> current = new ArrayList<>();
        long used = 0;

        for (Item<T> item : input) {
            int size = item.estimatedBytes();
            if (size < 0 || size > maxEstimatedBytes) {
                throw new IllegalArgumentException(
                        "invalid/oversize record");
            }
            if (!current.isEmpty()
                    && (current.size() >= maxItems
                    || used + size > maxEstimatedBytes)) {
                chunks.add(List.copyOf(current));
                current.clear();
                used = 0;
            }
            current.add(item.value());
            used += size;
        }
        if (!current.isEmpty()) {
            chunks.add(List.copyOf(current));
        }
        return List.copyOf(chunks);
    }
}
~~~

**Đây là planner theo kích thước ước lượng**, không thay driver/server limits. `estimatedBytes` phải đến từ codec/schema có margin cho wire framing/index metadata; nếu estimate quá thấp, adapter phải vẫn xử lý oversized request. Code nhận toàn bộ `input` và giữ output chunks trong memory—production streaming importer lớn nên dùng **incremental bounded chunk writer**, không tạo danh sách chunks khổng lồ.

### 19.3. Kiểm soát in-flight bytes

Nếu mỗi batch trung bình 4 MiB và có 100 requests đang chạy:

~~~text
Raw outstanding payloads ≈ 400 MiB
~~~

Đó chưa tính driver copies, decoded objects, network buffers, retries và downstream response. Hệ cần các giới hạn:

- Max concurrent batches và max bytes in flight.
- Per-key/tenant fair queues để ngăn hot key.
- Backpressure khi DB trả overload/throttle.
- Bounded retry attempts, deadline tổng và cancellation.
- Chỉ checkpoint những operations đã có outcome rõ, không coi send success là commit.

### 19.4. Retry cả chunk làm network amplification

Nếu một chunk 1.000 docs chỉ có 1 lỗi schema, retry cả 1.000 không cải thiện; có thể nhân công việc, duplicate errors và GC pressure. MongoDB unordered bulk, DynamoDB `UnprocessedItems`, Elasticsearch Bulk per-item errors có cách phân loại khác nhau; dùng adapter theo đúng sản phẩm để retry phần cần thiết, nhất là với non-idempotent writes.

## 20. Index và replication làm mỗi byte dữ liệu có giá cao hơn

### 20.1. Index không miễn phí

Thêm index có thể làm query nhanh hơn, nhưng mỗi write còn cập nhật index structures và phát sinh storage/cache pressure. Một field string dài dùng làm index key thường tốn nhiều bytes và comparison work hơn một mã định danh có kiểu chuẩn phù hợp, nhưng “hash mọi field” gây collision handling và làm mất range/ranking semantics.

Tối ưu phải cân bằng:

~~~text
read saved latency
  vs index storage
  vs write/update amplification
  vs compaction/maintenance
  vs operational complexity
~~~

### 20.2. Replica và CDC projection nhân network/storage

Nếu một object 100 KiB được ghi vào source, có thể tiếp tục được:

~~~text
source replicas
  + source write log
  + CDC event / broker
  + search index
  + analytics fact
  + Redis cache
  + backups/snapshots
~~~

Không tính tất cả những nơi trên giống một bản copy byte-for-byte: các kho có compression/indexing/delta semantics riêng. Nhưng về TCO, mỗi projection bổ sung có serialization, network, storage, retry và deletion obligations. Giảm số fields sao chép có thể cải thiện nhiều hệ cùng lúc.

### 20.3. Một thay đổi nhỏ có thể kích hoạt công việc lớn

Ví dụ sửa `status` của Order có thể khiến:

1. MongoDB source update và index maintenance.
2. Outbox/CDC serialize event.
3. Kafka write, broker replication và consumer decode.
4. Search projector reindex document.
5. Cache invalidation hoặc replacement.
6. API service nhận giá trị và JSON encode response.

Tổng payload amplification phụ thuộc cách events được thiết kế. Một **full snapshot event** giúp version-aware rebuilding nhưng có thể truyền nhiều bytes hơn một **delta event**; delta tiết kiệm network nhưng khó đảm bảo replay completeness/ordering. Chọn theo correctness trước, rồi đo cost.

### 20.4. TTL/compaction cũng là chi phí nền

Cassandra tombstones/compaction, Redis eviction/persistence, MongoDB indexes/replication và Neo4j index maintenance có thể tạo latency spikes ngay cả lúc request payload không lớn. Không kết luận “serialization là bottleneck” khi thực tế query chậm bởi storage compaction hoặc thiếu index.

## 21. Phép đo end-to-end: tách nơi tiêu tốn thời gian

### 21.1. Cây thời gian một API đọc

~~~mermaid
flowchart TD
    HTTP["HTTP GET order summaries"]
    AUTH["Authentication + authorization"]
    POOL["Acquire DB connection/session"]
    DB["Server query execution"]
    NET["Receive BSON/CQL/Bolt/RESP bytes"]
    DECODE["Driver decode"]
    MAP["Map application DTO"]
    JSON["HTTP JSON serialization"]
    SEND["HTTP bytes/TLS/network"]
    HTTP --> AUTH --> POOL --> DB --> NET --> DECODE --> MAP --> JSON --> SEND
~~~

Không phải mọi driver cho phép tách chính xác `DB execution` và `network decode` bằng một timer ứng dụng. Dùng telemetry của server/driver cùng application spans và profiling để ước lượng, và ghi rõ những phần là **observed** hay **inferred**.

### 21.2. Tối thiểu phải có các metric

| Metric | Ý nghĩa | Cảnh báo thường gặp |
|---|---|---|
| HTTP p50/p95/p99 | Latency người dùng cảm nhận | Tail latency bị che bởi average |
| DB server execution | Query/index work | DB nhanh nhưng API chậm |
| Pool acquire wait | Chờ connection | Tăng pool có thể không giải quyết server overload |
| Bytes/request (request & response) | Kích thước thật trên wire/app | Large tail items |
| Allocated bytes/request | Áp lực GC | Mapping lặp/temporary arrays |
| CPU profile | Cộng dồn thời gian encode/decode/CRC/TLS | Suy luận sai từ 1 stack |
| GC pause/allocation | Tác động heap | Large short-lived bursts |
| Direct/native memory | Off-heap pressure | RSS tăng dù heap ổn |
| Retry/throttle | Work amplification | Thất bại giả định request nhỏ |
| DB fetched/returned rows | Read amplification | Đọc 10.000 trả 20 |
| Serializer error rate | Schema/codec bugs | Performance tối ưu nhưng dữ liệu mất |

Không ghi raw query/PII/keys vào metric labels; phân loại theo operation class và bucket kích thước. Có thể ghi histogram bytes/request, không gắn unique ID cho từng document.

### 21.3. Java: đo một khối công việc đồng bộ

~~~java
import java.util.Objects;
import java.util.function.Supplier;

public final class TimedOperation {
    public interface Metrics {
        void observe(String operation,
                     boolean success,
                     long elapsedNanos);
    }

    private final Metrics metrics;

    public TimedOperation(Metrics metrics) {
        this.metrics = Objects.requireNonNull(metrics);
    }

    public <T> T run(
            String operation,
            Supplier<T> work
    ) {
        long start = System.nanoTime();
        boolean success = false;
        try {
            T result = work.get();
            success = true;
            return result;
        } finally {
            metrics.observe(
                    operation,
                    success,
                    System.nanoTime() - start);
        }
    }
}
~~~

Ví dụ này đo một **supplier đồng bộ**. Nếu `work` chỉ tạo `CompletableFuture` hoặc `Publisher` rồi trả ngay, timer sẽ không bao gồm xử lý bất đồng bộ; phải đo ở completion/cancellation của pipeline. `operation` cần allowlist để tránh metric cardinality không kiểm soát; tốt hơn dùng Micrometer/OpenTelemetry metrics/tracing đã cấu hình đúng.

### 21.4. JFR và async profiling

Trong môi trường Java 17+, Java Flight Recorder (JFR) giúp khảo sát allocation sampling, object allocation, GC events, socket/file I/O và CPU trên JVM phù hợp. Async-profiler hoặc profiler khác có thể cung cấp CPU/allocation flame graphs. Dùng môi trường và quyền phù hợp, lưu trace an toàn vì stack/attributes có thể mang thông tin hệ thống nhạy cảm.

Khi thấy Jackson string serializer ở top CPU stack, cần kiểm tra nó là hotspot thực trong workload nào; nếu còn bottleneck mạng/cơ sở dữ liệu, tối ưu Jackson có thể không thay p95 nhiều. Đo trước–sau cùng workload.

### 21.5. JMH không thay load test

JMH thích hợp đo microbenchmark encode/decode trong JVM có warm-up, forks, tránh dead-code elimination; nó **không đo** database query, network, pool contention hoặc end-to-end API SLO. Cần cả JMH cho codec và integration/load tests cho tổng hệ.

## 22. JMH: đo tuần tự hóa một cách có kiểm soát

### 22.1. Vì sao một vòng `System.nanoTime()` có thể sai?

Đo kiểu:

~~~java
long start = System.nanoTime();
for (int i = 0; i < 1_000_000; i++) {
    serializer.encode(sameObject);
}
System.out.println(System.nanoTime() - start);
~~~

có thể bị ảnh hưởng bởi JIT warm-up, constant folding, dead code elimination, GC, allocation state và nhiệt độ CPU. Nếu serializer output không được dùng, JVM có thể tối ưu một phần benchmark. Nếu chỉ dùng một small object lặp đi lặp lại, cache/branch predictor không giống payload distribution production.

### 22.2. JMH fixture minh họa

Đoạn mã cần dependency `org.openjdk.jmh` và Jackson; không phải class chạy trực tiếp bằng `main`:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

import java.util.concurrent.TimeUnit;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 4)
@Measurement(iterations = 6)
@Fork(2)
public class JsonCodecBenchmark {
    public record Item(String sku, int qty) {}
    public record Order(String id, Item[] items) {}

    private final ObjectMapper mapper = new ObjectMapper();
    private Order order;
    private byte[] encoded;

    @Setup(Level.Trial)
    public void setup() throws Exception {
        order = new Order(
                "O-108",
                new Item[] {
                        new Item("SKU-1", 2),
                        new Item("SKU-2", 5)
                });
        encoded = mapper.writeValueAsBytes(order);
    }

    @Benchmark
    public byte[] encode() throws Exception {
        return mapper.writeValueAsBytes(order);
    }

    @Benchmark
    public Order decode() throws Exception {
        return mapper.readValue(encoded, Order.class);
    }
}
~~~

Các method trả output để harness sử dụng và tránh bỏ kết quả; JMH xử lý warm-up/fork. Dù vậy fixture này chỉ đo **một shape nhỏ**: để đánh giá production cần parameterized record sizes, nested arrays, Unicode, null/missing, cold caches và output allocation. Đo Jackson codec và BSON codec với **cùng kiểu dữ liệu về mặt nghĩa**, cùng mức schema validation.

### 22.3. Những gì JMH không đo

| Có thể đo bằng JMH | Cần load/integration test |
|---|---|
Encode/decode một object | Socket/TLS/connection pool latency |
Allocations của serializer trong JVM | DB execution/index/query plan |
So JSON/BSON codecs theo payload cố định | End-to-end p95/p99 trên nhiều tenants |
Ảnh hưởng object shape, field count | Server compaction, replica writes, NRT refresh |
Small vs large payload CPU | Backpressure, retry, timeouts, failover |

Không dùng một benchmark nhỏ để tuyên bố “Codec A nhanh gấp 3 trên mọi request”. Báo JVM/version/GC, sample sizes, hardware, payload corpus, throughput, allocation rate, lỗi và giới hạn ngoại suy.

## 23. Thiết kế benchmark production-like cho NoSQL payload

### 23.1. Dữ liệu mô phỏng phải có phân phối đúng

Đừng dùng 100.000 documents giống hệt nhau nếu production có skew:

- Record size p50/p95/p99, nested object depth, number of fields.
- UTF-8 tiếng Việt, emoji, quotes, escapes, binary attachments.
- Một số documents có arrays lớn, các fields missing/null, legacy schemas.
- Tenant/key hot spots, index selectivity, query mix.
- Update/insert/delete rate, TTL/tombstones và background compaction.
- Cold vs warm cache, connection pool state, replication.

Khi dùng dữ liệu thật, phải bảo vệ PII. Synthetic data cần giữ phân phối phù hợp nhưng không sao raw secrets.

### 23.2. Ma trận phương án

| Phương án | Điều cần giữ tương đương |
|---|---|
| Full document MongoDB read | Cùng query/filter/index/write load |
| MongoDB projected summary | Cùng business output (không thiếu field cần thiết) |
| Document→DTO→JSON | Cùng HTTP response schema |
| Typed POJO codec | Cùng null/types và codec registry |
| Redis JSON cached value | Cùng freshness/TTL và cache hit rate |
| Redis compact binary cached value | Cùng schema/version/error behavior |
| Cassandra selected columns | Cùng partition/range, returned business fields |
| Neo4j scalar projection | Cùng graph traversal semantics/ACL |

Nếu projected summary thiếu trường sản phẩm thực sự cần, nó **không được tính là phương án tương đương**. Nếu cache cải thiện p95 nhưng trả stale data quá SLO, đó không phải chiến thắng hiệu năng hợp lệ.

### 23.3. Tải đo phải gồm reads và writes

~~~text
Phase 1: warm-up
Phase 2: steady reads
Phase 3: mixed reads + writes + deletes
Phase 4: burst, latency/failure injection
Phase 5: cold cache / larger records
Phase 6: recovery while backlogs exist
~~~

Open-loop/arrival-rate testing hữu ích khi requests đến độc lập thời gian xử lý, tránh coordinated omission. Với các công cụ closed-loop, phải biết khi server chậm, số requests phát có thể giảm—p99 trông đẹp nhưng không phản ánh queueing thực.

### 23.4. Báo cả cải thiện lẫn chi phí

Một bảng kết quả **giả định**:

| Phương án | p95 API | p99 API | Allocated bytes/request | Response bytes |
|---|---:|---:|---:|---:|
| Full Mongo document | 240 ms | 720 ms | 2.1 MiB | 420 KiB |
| Mongo projection + DTO | 105 ms | 280 ms | 270 KiB | 48 KiB |
| Mongo projection + extra JSON String stage | 132 ms | 400 ms | 490 KiB | 51 KiB |

**Tất cả con số là minh họa, không phải kết quả đo MongoDB hay Java.** Phương án projection tốt hơn về bytes và allocations trong ví dụ, nhưng cần kiểm tra workload, query plan và output correctness. Nếu thay đổi đẩy thêm một query khác ở mỗi request, tổng cải thiện có thể biến mất.

### 23.5. Đo thay đổi cùng confidence/variation

Một lần chạy có CPU thấp bất thường không đủ. Thử nhiều runs/forks, kiểm soát background noise và công bố median/percentiles, variation, cỡ mẫu, tốc độ lỗi; so sánh ý nghĩa với SLO. Đừng công bố “giảm 0,8 ms” nếu biến thiên giữa runs là vài ms.

## 24. Kiểm thử correctness trước khi ghi nhận lợi ích hiệu năng

### 24.1. Các giá trị dễ bị biến dạng khi encode/decode

| Trường hợp | Rủi ro | Điều cần khẳng định |
|---|---|---|
| `long` lớn hơn giới hạn số nguyên an toàn JS | JSON client làm tròn | API schema định nghĩa string/number chính xác |
| MongoDB `Decimal128` | Convert sang `double` mất số lẻ | Giá trị tiền không bị thay đổi |
| `Instant`, BSON Date, CQL timestamp | Mất timezone/precision | Round-trip đúng độ chính xác hợp đồng |
| UUID/`ObjectId` | ID codec không ổn định | Không collision, round-trip đúng |
| Unicode tiếng Việt | Wrong charset, escaped size | Text đúng chuẩn UTF-8 |
| Null vs missing | Serializer mặc định bỏ fields | Ý nghĩa nghiệp vụ không bị đổi |
| Binary data | Base64 overhead, subtype mất | Codec giữ đúng byte/subtype |
| Mảng rỗng vs null | Lỗi mapping collection | DTO đúng invariant |
| Nested/recursive object | Stack depth/cycles lớn | Serializer giới hạn hoặc xử lý theo policy |
| Schema cũ/mới | Unknown fields/enum values | Backward/forward compatibility đã định nghĩa |

Một serializer mới có thể nhanh hơn nhưng làm `12.30` thành `12.3` nếu contract yêu cầu scale, hoặc biến missing thành null làm sai truy vấn. Không chấp nhận cải thiện hiệu năng khi không còn dữ liệu tương đương.

### 24.2. Unit test round-trip

Ví dụ Java 17/JUnit 5 kiểm tra UTF-8 không đổi:

~~~java
import org.junit.jupiter.api.Test;
import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.assertEquals;

public class Utf8RoundTripTest {
    @Test
    void keepsVietnameseAndEmoji() {
        String original = "Đơn hàng - Trà sữa ☕";
        byte[] bytes = original.getBytes(
                StandardCharsets.UTF_8);
        String decoded = new String(
                bytes, StandardCharsets.UTF_8);

        assertEquals(original, decoded);
    }
}
~~~

Test này không đo tốc độ, mà bảo vệ correctness. Trong dự án thật, thêm round-trip cho Document/POJO/BSON/JSON/Redis codec, dữ liệu tiền tệ và versions của schema.

### 24.3. Kiểm tra size budget bằng dữ liệu thật/fixture

~~~java
import java.nio.charset.StandardCharsets;

public final class MaxPayloadPolicy {
    public static void rejectOversize(
            byte[] serialized,
            int maxBytes
    ) {
        if (serialized == null || maxBytes < 1) {
            throw new IllegalArgumentException("payload/budget");
        }
        if (serialized.length > maxBytes) {
            throw new IllegalArgumentException(
                    "payload too large");
        }
    }
}
~~~

Đo **`serialized.length` sau đúng codec** đáng tin cậy hơn đo ký tự. Nhưng code chỉ hữu ích sau khi serializer đã cấp phát bytes; để chặn sớm một input cực lớn, cần thêm ingress size limit, streaming parser with limits, độ sâu nesting/field count cap và server request limits.

### 24.4. Fuzz/edge-case tests

Thử ít nhất:

1. String rỗng, cực dài, Unicode combining marks, emojis.
2. 10.000 fields ngắn vs 10 fields dài.
3. Nested depth lớn, mảng rất dài, map keys khác type nếu framework cho phép.
4. Negative/overflow values, NaN/Infinity nếu kiểu liên quan; JSON không có representation portable cho mọi giá trị đó.
5. Date trước/sau epoch, timezone boundary và milliseconds/nanoseconds.
6. Binary blob 0 bytes, 1 byte, vài MiB.
7. Missing optional fields khi đọc dữ liệu schema cũ.
8. Decoder gặp bytes lỗi/truncated frame hoặc invalid UTF-8 (theo policy: reject, replace hoặc quarantine).

Kiểm tra **thời gian và memory** khi parse input không tin cậy, tránh tổn thương từ payload có nesting cực sâu hoặc số fields cực lớn.

## 25. Ma trận tích hợp để chứng minh giảm bytes và allocations

| Tình huống | Cách kiểm tra | Expected result |
|---|---|---|
| Mongo server projection | Full vs selected fields cùng filter | Giảm returned bytes/allocations mà vẫn đúng DTO |
| Mongo cursor streaming | 1M records, xử lý từng page | Peak heap bounded, không tích lũy list |
| Mongo large document | Document gần size limit | Reject/tách data model, không OOM bất ngờ |
| Mongo BSON vs Extended JSON | Encode cùng fields/types | Không nhầm byte count với length của text |
| Redis large value | 5 MB cached object, GET burst | Pool/network/JSON parse được đo và giới hạn |
| Redis async mutable bytes | Sửa array trước send completion | Có ownership policy, không gửi bytes bị đổi |
| Redis compressed value | Có/không nén cùng workload | Đo CPU, wire bytes, latency, correctness |
| Cassandra wide partition | Một partition có skew | Phát hiện read/tombstone/compaction bottleneck |
| Cassandra fetch size | 100 vs 1.000 rows/page | Đo peak heap, server/network round-trips |
| Neo4j RETURN scalar vs path | Cùng business query | Không bỏ mất dữ liệu cần, giảm payload |
| Neo4j supernode | Traversal qua node degree lớn | Giới hạn fan-out/timeout, không overload |
| Java DTO vs Document mapping | Payload histogram thật | Đo allocations và GC, không thay semantics |
| Buffer slice lifetime | Pooled buffer trả lại sớm | Không use-after-release/ghi đè dữ liệu |
| HTTP gzip | Small vs large responses | Có lợi khi network-bound, không xấu khi CPU-bound |
| Batch bytes limit | Mixed small/huge items | Không vượt server wire/request limits |
| Retry under failure | Lost ACK hoặc throttling | Không nhân đôi tác động/bytes vô hạn |
| Concurrent burst | 200 requests cùng trả nhiều MiB | Max heap/RSS và p99 trong budget |
| Cancelled streaming | Client đóng connection | Cursors/transactions/buffers đóng đúng |
| Multi-tenant ACL | Filter và projection thật | Không lộ fields ngoài quyền |

Các ngưỡng dùng trong test phải lấy từ SLO/production capacity, không được coi những số trong ví dụ là mặc định của mọi hệ.

### 25.1. Không tối ưu serialization trong khi query scan sai

Khi p95 tăng, dùng logic:

~~~mermaid
flowchart TD
    P["API p95/p99 vượt SLO"]
    M["Đo query, bytes, allocations, GC, network"]
    Q{"DB query có scan/sort\nhoặc trả nhiều rows?"}
    IDX["Tối ưu access pattern/index/filter"]
    BY{"Returned bytes/payload\nhoặc heap lớn?"}
    PROJ["Projection/page size/read model"]
    CPU{"Serialization CPU\nchiếm phần lớn?"}
    CODEC["Benchmark codec/DTO/buffer changes"]
    OTHER["Pool/network/GC/compaction/retries"]
    VERIFY["Regression tests + benchmark lại"]
    P --> M --> Q
    Q -->|"Có"| IDX --> VERIFY
    Q -->|"Không"| BY
    BY -->|"Có"| PROJ --> VERIFY
    BY -->|"Không"| CPU
    CPU -->|"Có"| CODEC --> VERIFY
    CPU -->|"Không"| OTHER --> VERIFY
~~~

Sơ đồ đơn giản hóa thực tế có **nhiều bottlenecks đồng thời**. Sau một cải thiện, bottleneck khác có thể nổi lên; phải đo lại end-to-end.

### 25.2. Performance regression gate

Ví dụ CI/staging gate:

~~~text
SLO:
  p95 API <= 250 ms at 400 QPS
  p99 API <= 800 ms
  error rate < 0.1%

Resource:
  max 2 MiB uncompressed response per page
  no unexpected heap growth after repeated runs
  no unbounded outstanding buffer/queue

Correctness:
  same DTO semantic output
  numeric/date/tenant permissions preserved
  no lost/duplicated writes
~~~

**Tất cả ngưỡng là giả định minh họa.** CI microbenchmark có noise nên cần phân biệt biến động bình thường và regression có ý nghĩa, dùng performance test environment ổn định/nhật ký kết quả nhiều lần.

## 26. Năm tình huống thực tế và cách ra quyết định

### 26.1. Case A — API danh sách order chậm dù Mongo query nhanh

**Dữ liệu:** mỗi Order chứa nhiều `items` và `audit`. API list cần 4 fields, nhưng driver đang fetch full documents.

**Phát hiện:** server query p95 nhỏ; response bytes lớn, Java allocation rate cao, serializer nhiều CPU.

**Thay đổi ưu tiên:** server projection, `limit/page`, typed summary DTO và một lần serialize JSON. Đo lại p95 API, bytes/request, GC. Chỉ tiếp tục custom BSON codec nếu profiling còn chứng minh nhu cầu.

**Vì sao:** Giảm số dữ liệu không cần thiết **trước khi đến Java** thường có lợi hơn làm Map→DTO nhanh thêm vài phần trăm.

### 26.2. Case B — Redis cache hit nhưng ứng dụng vẫn quá tải

**Dữ liệu:** cache giữ full product JSON 700 KiB; UI cần tên và giá 100 bytes.

**Phát hiện:** GET latency thấp, nhưng JSON parse/UTF-8 decode và HTTP serialization cao. Redis memory và network cũng lớn.

**Thay đổi ưu tiên:** cache summary view hoặc tối ưu stored fields/format. Dùng TTL + invalidation đúng semantics; không làm cached price stale quá hợp đồng.

**Vì sao:** Tối ưu network payload và decode có thể tốt hơn tăng Redis pool; nhưng tạo thêm cache schema mang nghĩa vụ versioning/deletion.

### 26.3. Case C — Cassandra query đọc nhiều partitions, tăng fetch size không giải quyết

**Dữ liệu:** telemetry từ 100.000 devices; API muốn lấy 30 ngày theo device, partition key không đủ chọn lọc.

**Phát hiện:** DB scanned rows và partition hot/tombstones cao, query p99 xấu; Java heap không phải nút chính.

**Thay đổi ưu tiên:** thiết kế partition/time bucket và read path theo access pattern, chọn columns, giới hạn time window/response buckets; đo lại server execution và bytes.

**Vì sao:** Đổi serializer JSON không thể sửa một CQL query phải quét quá nhiều dữ liệu.

### 26.4. Case D — Neo4j trả cả graph path cho UI một danh sách tên

**Dữ liệu:** UI chỉ cần 20 IDs và statuses, query trả `RETURN p` với path 4 hops có properties lớn.

**Phát hiện:** Bolt response bytes, Java object graphs và GC tăng theo degree/fan-out.

**Thay đổi ưu tiên:** giới hạn relationship types/depth/fan-out, trả scalar projections, phân trang theo query semantics và index phù hợp.

**Vì sao:** Response nhỏ và đúng mục đích giảm network/allocations, đồng thời có thể giảm traversal work; không cần đổi graph driver khi query shape sai.

### 26.5. Case E — Tối ưu sai: nén mọi payload

**Dữ liệu:** phần lớn values 100–300 bytes, tỷ lệ cache/CPU-bound cao.

**Phát hiện:** gzip giảm rất ít bytes nhưng p95 tăng do encode/decode; thêm temporary buffers.

**Quyết định:** tắt nén với small payload classes hoặc áp threshold có benchmark; nén ở nơi network-bound và data compressible. Không đánh đổi correctness hoặc privacy/security.

## 27. Anti-pattern: tối ưu byte nhưng làm hệ thống tệ hơn

| Anti-pattern | Vì sao sai | Phương án tốt hơn |
|---|---|---|
| Đo `String.length()` như số byte UTF-8 | UTF-16 units khác bytes | Đo encoded bytes/transport |
| Dùng `Document.toJson()` để đo BSON size | Extended JSON không bằng BSON wire | Đúng BSON codec/metrics |
| Encode JSON hai lần để lấy metric | Tăng CPU/allocations chính mình | Sampling hoặc transport instrumentation |
| Fetch full Mongo doc rồi xóa field ở Java | Bytes đã đi qua mạng và decode | Server-side projection |
| Đọc toàn collection vào `List` | Peak live heap/OOM | Bounded cursor/page processing |
| Coi `batchSize` là tổng limit | Cursor vẫn có thể đọc mọi rows | Limit/page contract riêng |
| Tăng Cassandra fetch size vô hạn | Large partitions/tombstones không biến mất | Key modeling/time buckets |
| Neo4j `RETURN p` khi chỉ cần ID | Path results phình to | Scalar projection/bounded traversal |
| Redis cache value quá lớn | Mỗi hit decode/copy lớn | Cache summary/typed fields |
| Tự tuyên bố zero-copy từ `ByteBuffer.wrap` | Driver/TLS vẫn có thể copy | Profile thực, ownership đúng |
| Giữ `slice` sau khi pool release | Dữ liệu bị ghi đè/use-after-release | Manage buffer lifetime |
| Allocate direct buffer mỗi record | Allocation/native pressure | Pooled/bounded theo SDK |
| Ép mọi số tiền sang double | Precision lỗi | Decimal/currency contract |
| Đổi JSON codec nhưng bỏ null/missing | Business logic thay đổi | Schema/round-trip tests |
| Rút ngắn tenant keys không có codec | Collision/cross-tenant | Stable namespacing/codec |
| Nén tất cả dù payload nhỏ | CPU thêm, p95 xấu | Threshold/benchmark |
| Benchmark chỉ một tiny object | Không đại diện size/skew | Corpus p50/p95/p99 và workloads |
| Dùng JMH thay production load test | Không đo network/driver/pool | Micro + integration/perf tests |
| Chỉ đo mean latency | Che p99/GC spikes | Histogram và error rate |
| Giảm write concern để làm đẹp benchmark | Đổi durability contract | Giữ consistency tương đương |
| Tăng pool khi server đang overload | Nhiều in-flight bytes hơn | Backpressure và capacity |
| Retry full chunk khi một row lỗi | Retry amplification/duplicates | Per-item result và idempotency |
| Log raw responses để debug | Copies, I/O và lộ PII | Size histogram/redacted samples |
| Tách mọi field thành nhiều collections | N+1 queries/consistency overhead | Tách theo access pattern đã đo |
| Tối ưu mà không đo lại end-to-end | Có thể không cải thiện SLO | Before/after cùng workload |

## 28. Bài tập thực hành và đáp án định hướng

### Bài tập 1 — Kích thước String

Một chương trình kiểm tra `text.length() <= 1000` rồi ghi “payload dưới 1 KB”. Vì sao sai?

**Đáp án:** Java `String.length()` đếm UTF-16 code units, không phải UTF-8 bytes hay JSON-encoded bytes. UTF-8 với chữ có dấu/emoji và JSON escaping có thể lớn hơn nhiều. Đo đúng encoded bytes hoặc instrumentation serializer, đồng thời chặn input ở ingress.

### Bài tập 2 — Đo BSON bằng JSON

Đội phát triển dùng `document.toJson().getBytes(UTF_8).length` làm “số byte BSON”. Có đúng không?

**Đáp án:** Không. `toJson()` là biểu diễn text/Extended JSON và có thể dài/khác loại BSON. Dùng codec encode BSON hoặc metrics thực của transport. Cần phân biệt BSON document bytes với message framing/compression.

### Bài tập 3 — BSON nhỏ hơn heap bao nhiêu?

Một document chiếm 20 KiB BSON. Có thể kết luận nó dùng đúng 20 KiB Java heap sau decode không?

**Đáp án:** Không. Java Document/Map, array, String, boxed values và object headers có footprint khác. Đo retained size/allocations bằng profiler trên JDK/driver/schema cụ thể; không gán một hệ số cố định.

### Bài tập 4 — Query nhanh nhưng REST chậm

MongoDB execution 12 ms, API p95 270 ms. CPU profile cho thấy JSON serializer và GC chiếm phần lớn, response thường 1 MiB. Nên làm gì đầu tiên?

**Đáp án:** Xác định fields thật sự cần; server-side projection/page size, tránh mapping/JSON encode lặp; đo allocated bytes và HTTP response size trước–sau. Chưa nên đổi index chỉ vì API chậm.

### Bài tập 5 — Full document vs projection

Một document chứa `audit.history` 2 MiB, danh sách chỉ cần status và id. Java tải cả document rồi gọi `remove("audit")` trước serialize. Có giảm network/driver parse không?

**Đáp án:** Không, data đã được đọc và decode. Projection tại DB giảm chi phí trước Java; dùng query/index thích hợp và regression test đảm bảo DTO vẫn đúng.

### Bài tập 6 — Cursor streaming

Ứng dụng thay `into(new ArrayList<>())` bằng cursor nhưng vẫn thêm mọi Document vào một List lớn trước khi xuất file. Có giảm peak heap đáng kể không?

**Đáp án:** Không nhất thiết, vì vẫn giữ toàn objects trong List. Phải xử lý/ghi ra downstream theo chunks bounded và release references, có backpressure và close cursor.

### Bài tập 7 — `batchSize` của Cassandra

Java Driver CQL `setPageSize(100)` có bảo đảm query chỉ trả tối đa 100 rows không?

**Đáp án:** Không. Đây là fetch/page size, không phải tổng giới hạn. Query/result iteration có thể lấy nhiều pages; dùng bounded API/query design và paging state phù hợp.

### Bài tập 8 — Thay ByteBuffer và gọi zero-copy

Codec thay `byte[]` bằng `ByteBuffer.wrap(byteArray)` rồi tuyên bố zero-copy từ application đến Redis qua TLS. Hợp lý không?

**Đáp án:** Không. `wrap` chia sẻ mảng bytes ở một bước; driver/network/TLS còn có thể copy. Phải profile end-to-end và bảo vệ ownership của mutable byte array.

### Bài tập 9 — Buffer được trả về pool quá sớm

Một async Redis write giữ `ByteBuffer.slice()`, producer trả buffer gốc vào pool và ghi payload khác. Điều gì có thể xảy ra?

**Đáp án:** Slice cùng storage có thể nhìn dữ liệu bị ghi đè, dẫn đến corruption. Cần giữ buffer sống tới khi async send hoàn tất hoặc copy an toàn; tuân thủ API ownership/release.

### Bài tập 10 — Redis pipeline với huge values

Pipeline 500 SET values, mỗi value 256 KiB, giảm round trips. Có làm tổng bytes truyền đi ít hơn tương ứng không?

**Đáp án:** Không. Vẫn có khoảng 125 MiB payload thô cộng overhead; pipeline chủ yếu giảm RTT. Nên đo bytes in flight, memory và concurrency; cân nhắc giảm fields/size, compression khi có lợi.

### Bài tập 11 — Graph query trả path

Neo4j query `RETURN p` qua 5 hops gây memory spikes. UI chỉ cần 50 node IDs. Chọn thay đổi nào trước?

**Đáp án:** Giới hạn traversal hợp nghiệp vụ, trả scalar properties/IDs, giảm path materialization và test fan-out/supernodes. Đo Bolt response bytes, query plan và Java heap sau đó.

### Bài tập 12 — Cassandra partition nóng

Một partition chứa 50 triệu rows; chuyển codec sang binary giảm 10% decode CPU nhưng p99 vẫn 2 giây. Tại sao?

**Đáp án:** Bottleneck có thể nằm ở partition size, tombstones, compaction và scanned rows; codec không sửa access model sai. Thiết kế time bucket/query path và đo lại.

### Bài tập 13 — Nén dữ liệu

Gzip giảm JSON 200 KiB xuống 40 KiB nhưng tăng CPU encode 5 ms. Nên bật không?

**Đáp án:** Cần đo p95/p99 dưới concurrency/network thực và CPU budget. Với network-bound có thể lợi, CPU-bound có thể xấu. Không kết luận từ tỷ lệ nén một payload.

### Bài tập 14 — Tiền tệ và serialization

Một serializer nhanh chuyển MongoDB Decimal128 thành Java Double rồi JSON number. Có an toàn không?

**Đáp án:** Không mặc định. Double có thể mất precision; dùng Decimal128/BigDecimal và representation JSON được API contract quy định. Kiểm tra round-trip và boundaries, không đánh đổi số tiền để nhanh hơn.

### Bài tập 15 — Heap và RSS

Java heap `-Xmx=2 GiB`, container memory limit 2.2 GiB. Tại sao vẫn có thể bị OOM-killed?

**Đáp án:** Ngoài heap còn native/direct buffers, metaspace, stacks, code cache, JVM overhead và OS resources. Đo RSS/native memory và đặt budget phù hợp, không chỉ dựa `-Xmx`.

### Bài tập 16 — Batch sizing

Hai batches đều 100 records: batch A 50 KiB, batch B 25 MiB. Có thể đặt limit chỉ bằng record count không?

**Đáp án:** Không. Cần cả byte size, item limits, network buffers, server request caps và retry semantics. Một item quá lớn phải thay schema/chia payload; giảm số rows không giải quyết.

### Bài tập 17 — Benchmark có fairness không?

Đội thử codec A trên Java 21 với server 16 cores và codec B trên Java 17, máy 4 cores, dữ liệu khác nhau. Kết luận A nhanh hơn B có đáng tin?

**Đáp án:** Không. Cần cùng JDK/hardware/config/data/load và thống kê nhiều runs, hoặc kiểm soát/sửa đổi thử nghiệm sao cho cô lập được biến muốn đo.

### Bài tập 18 — JMH kết quả tốt, production không cải thiện

JMH cho thấy encoder mới nhanh gấp đôi, nhưng HTTP p95 giảm 1%. Giải thích?

**Đáp án:** Serialization có thể chỉ chiếm phần nhỏ end-to-end; network/DB/pool/GC/locking khác thống trị. Thử payload, allocation rate và query mix thật, không đánh đồng microbenchmark với SLO.

### Bài tập 19 — Retry và idempotency

Batch trả timeout sau khi một số writes có thể đã commit; ứng dụng retry toàn bộ với random IDs. Vấn đề hiệu năng và tính đúng?

**Đáp án:** Network/retry amplification tăng, có nguy cơ duplicate/mất dữ liệu. Cần stable IDs, version/conditional writes, partial/unknown reconciliation và bounded retry. Một tối ưu batch không được làm mất idempotency.

### Bài tập 20 — Chọn kho khác hay sửa payload?

API MongoDB trả 500 KB per request trong khi người dùng chỉ cần 15 KB; truy vấn có index phù hợp. Redis cache hit chưa cải thiện p95 đáng kể. Nên ưu tiên gì?

**Đáp án:** Kiểm tra server projection, read model/summary, mapping/serialization path và response budget. Thêm một kho khác có thể chỉ nhân dữ liệu và chi phí codec nếu không sửa query shape.

## 29. Checklist thiết kế và đánh giá trước khi tối ưu

### 29.1. Access pattern và payload

1. **Fields:** Response thực sự cần những fields nào? Có server projection/selected columns/scalar returns không?
2. **Keys:** Query/filter có index/partition key đúng không? Hay server phải scan quá nhiều rows?
3. **Size distribution:** Đã đo p50/p95/p99 record size và response bytes, không chỉ average?
4. **Units:** Đã phân biệt KB/KiB, Java String code units, UTF-8 bytes và BSON bytes?
5. **Schema:** Có nested arrays/maps quá lớn hoặc columns phát triển vô hạn?
6. **Pagination:** API có limit và cursor/keyset/paging state hợp lệ; không tích lũy toàn result?
7. **Blob:** Trường binary lớn có cần nằm trong DB record hay nên tách với ownership rõ?
8. **Consistency:** Tách summary/detail có thay freshness/transaction semantics không?

### 29.2. Java heap, buffers và codecs

9. **Serialization:** Encode/decode có đang bị lặp qua nhiều intermediate formats/objects?
10. **Codec:** Codec registry và các versions có giữ ObjectId/Decimal128/Instant/null đúng không?
11. **Mapping:** Có tạo `Document→Map→DTO→Map→String→byte[]` không cần thiết không?
12. **Allocation:** Có đo allocated bytes/request và live heap, GC pauses không?
13. **Ownership:** ByteBuffer slices, pooled/Netty buffers có lifetime và release đúng không?
14. **Off-heap:** Đã tính direct/native memory và RSS ngoài `-Xmx`?
15. **Streaming:** Java có thực sự xử lý incremental với backpressure, hay chỉ đổi API rồi giữ mọi object?
16. **Threading:** Client dùng chung đúng lifecycle; session/cursor/transaction không bị chia sẻ sai?
17. **Error path:** Cancellation, timeout, retry có đóng streams/connections và không giữ buffers vô hạn?

### 29.3. Tính đúng và vận hành

18. **Authorization:** Projection/read model vẫn kiểm tra tenant/field ACL, không đưa PII vào cache/index tùy tiện?
19. **Precision:** Numeric/date/string representations có qua round-trip tests?
20. **Write semantics:** Retry/idempotency và consistency không bị giảm để đạt throughput?
21. **Cache:** TTL, invalidation, stale reads và schema version được định nghĩa?
22. **Compression:** Có đo CPU, wire bytes và p99 trước khi bật đại trà?
23. **Index/write amplification:** Giảm payload read có khiến writes, projections hoặc TCO tăng quá mức?
24. **Capacity:** Có byte budgets trên request/response/batch và in-flight concurrency?
25. **Bottleneck:** Đã chứng minh bottleneck là serialization/copy/size chứ không phải DB scan/compaction?

### 29.4. Benchmark và giao hàng

26. **Dataset:** Corpus đủ Unicode, nested structures, large tail values và hot tenants?
27. **Benchmark:** Có JMH cho codec và load test cho end-to-end, dùng cùng hardware/JVM/settings?
28. **SLO:** p95/p99, error rate, bytes/request, GC/native memory và throughput đều nằm trong budget?
29. **Regression:** Có tests ngăn mất fields, null semantics, numeric precision hoặc buffer corruption?
30. **Revisit:** Có dashboard và trigger khi record sizes/growth/QPS vượt mức thiết kế?

## 30. Tài liệu kỹ thuật tham khảo và kết luận

### 30.1. Các tài liệu nên đối chiếu khi triển khai

Các khả năng/giới hạn của driver và API thay đổi theo phiên bản. Khi thiết kế thật, tra đúng bản tài liệu và test với dependency đang dùng:

- [MongoDB BSON Specification](https://bsonspec.org/) — cấu trúc BSON types, length và binary representation.
- [MongoDB Manual — BSON Types](https://www.mongodb.com/docs/manual/reference/bson-types/) — types và semantics.
- [MongoDB Manual — BSON Document Size](https://www.mongodb.com/docs/manual/reference/limits/) — limits và yêu cầu server.
- [MongoDB Java Sync Driver](https://www.mongodb.com/docs/drivers/java/sync/current/) — codecs, projections, cursor/batch size và client.
- [Redis Documentation](https://redis.io/docs/latest/) — Strings, memory, pipelining, persistence và data types.
- [Apache Cassandra Documentation](https://cassandra.apache.org/doc/latest/) — partitions, CQL types, reads, tombstones.
- [Apache Cassandra Java Driver Reference](https://docs.datastax.com/en/developer/java-driver/4.17/) — CQL codecs, paging và sessions (lưu ý version/vendor).
- [Neo4j Java Driver Manual](https://neo4j.com/docs/java-manual/current/) — records/values, transactions và driver lifetime.
- [Neo4j Cypher Query Tuning](https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/) — query plans/record projections.
- [OpenJDK JMH](https://openjdk.org/projects/code-tools/jmh/) — JVM microbenchmark harness.
- [Java Flight Recorder](https://docs.oracle.com/en/java/javase/17/jfapi/) — JFR API/runtime observability trên JDK 17.
- [Jackson Documentation](https://github.com/FasterXML/jackson-docs) — JSON serializer, modules và data binding.

Tài liệu giúp xác định codec/API/limits, không phải bằng chứng giải pháp đạt p95 hay memory budget. Hiệu quả phụ thuộc JVM/driver versions, query schema, workload, cluster topology và cách triển khai.

### 30.2. Kết luận

Chi phí của một truy vấn NoSQL không dừng ở thời gian engine tìm thấy records. **Serialization** dùng CPU để biến dữ liệu thành bytes/objects, **memory copying** có thể làm tăng allocation và peak memory khi đi qua driver, DTO, JSON và network, còn **record size** ảnh hưởng số bytes cần đọc/ghi, số objects sinh ra, GC, khả năng batch và chi phí storage/replication.

Một lộ trình tối ưu có kiểm chứng:

~~~text
1. Định nghĩa SLO và business output phải giữ đúng.
2. Đo query plan, bytes/record và bytes/response p50/p95/p99.
3. Đo allocation rate, CPU hotspots, GC và network.
4. Giảm dữ liệu ngay tại nguồn:
   projection, selected columns, scalar graph returns.
5. Giới hạn số records/bytes và peak in-flight memory:
   pages, streams, bounded batches, backpressure.
6. Chỉ khi profile chứng minh mới tối ưu codecs/buffers/compression.
7. Giữ types/precision, security, consistency và idempotency.
8. Benchmark lại end-to-end, kiểm tra regression và tài nguyên.
~~~

**Thứ tự ưu tiên thường có lý:** tránh đọc dữ liệu không cần thiết **trước**, giảm số objects/bản sao không cần thiết **sau**, rồi mới đầu tư vào codec/zero-copy optimizations phức tạp. Nhưng quyết định cuối phải do **số đo của ứng dụng Java và kho NoSQL cụ thể** dẫn dắt, chứ không phải khẩu hiệu “binary luôn nhanh”, “cache luôn rẻ” hoặc “ít dòng code nghĩa là ít allocations”.
