# Xác minh đọc ghi đi rồi về cho kiểu số, thời gian, null và đối tượng lồng nhau

Một đối tượng Java ghi xuống NoSQL rồi đọc lại mà không phát sinh exception vẫn có thể **sai dữ liệu**: số tiền `1234567890123456.78` thành số gần đúng, thời điểm `2026-05-18T13:24:30.123456789Z` mất phần nano giây, trường `null` biến mất, hoặc địa chỉ lồng nhau được dựng lại thiếu một thuộc tính. Sai lệch này thường không lộ trong kiểm thử chỉ xác nhận “ghi thành công” hoặc “tìm thấy bản ghi”.

Trong chương **Kiểm thử** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, chúng ta xây dựng phép kiểm thử **round-trip (đọc–ghi đi rồi về)** cho ứng dụng Java truy cập các kho NoSQL: **MongoDB** (document), **Redis** (key-value), **Cassandra** (wide-column) và **Neo4j** (graph). Bài học tập trung vào kiểu số, thời gian, giá trị rỗng/thiếu và đối tượng lồng nhau, đồng thời chỉ ra khi nào phải chuẩn hóa dữ liệu trước khi so sánh.

## 1. Round-trip test phải xác nhận điều gì?

Một phép kiểm thử đầy đủ đi qua tất cả các bước chuyển đổi:

~~~text
Đối tượng Java ban đầu
       |
       v
Serializer / codec / Java driver
       |
       v
Giá trị lưu trong MongoDB / Redis / Cassandra / Neo4j
       |
       v
Driver / deserializer / object mapper
       |
       v
Đối tượng Java đọc lại
       |
       v
So với hợp đồng dữ liệu (kiểu, giá trị, mức chính xác, cấu trúc)
~~~

Công thức tư duy:

~~~text
actual = decode(read(write(encode(input))))
assert actual == normalize(input, storage_contract)
~~~

Ở đây `normalize` **không phải là cách sửa lỗi sau khi xảy ra**; nó mô tả những biến đổi đã được thiết kế và chấp nhận trước, chẳng hạn BSON Date hay Cassandra `timestamp` chỉ giữ đến mili giây. Nếu nghiệp vụ đòi hỏi giữ nguyên nano giây, kết quả mất nano giây phải **FAIL**, không được âm thầm thay kỳ vọng để test luôn xanh.

Round-trip test cần phân biệt:

| Khía cạnh | Cần kiểm chứng | Lỗi thường bỏ sót |
| --- | --- | --- |
| **Giá trị** | Các số, ngày giờ, chuỗi, boolean đúng sau khi đọc | `0.1` thành giá trị nhị phân xấp xỉ |
| **Kiểu** | Đọc về `Long`, `BigDecimal`, `Instant`, DTO... đúng hợp đồng | `Long` bị chuyển thành `Double` |
| **Độ chính xác** | Số chữ số thập phân, độ phân giải thời gian giữ được | Nano giây bị cắt còn mili giây |
| **Sự hiện diện** | Phân biệt trường không tồn tại, trường tồn tại với `null`, collection rỗng | `null` bị loại bỏ khi serialize |
| **Cấu trúc** | Object lồng nhau, mảng/list và phần tử giữ đúng thứ tự/kiểu | Nested object bị flatten, mất field |
| **Ngữ nghĩa** | Trạng thái nghiệp vụ không đổi sau một vòng đọc–ghi | Tiền tệ, múi giờ, danh sách và trạng thái cập nhật bị hiểu sai |

Đây là kiểm thử **tích hợp** của codec và kho dữ liệu thực. Mock repository trả lại đúng object đầu vào chỉ kiểm tra flow ứng dụng; nó không kiểm tra BSON/CQL/Bolt/JSON hay hành vi thật của database. Unit test serializer vẫn hữu ích nhưng không thể thay thế round-trip integration test.

## 2. Thiết kế hợp đồng dữ liệu trước khi viết test

Giả sử ứng dụng Java lưu đơn hàng gồm số lượng, tiền, thời điểm đặt hàng và địa chỉ:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

public record OrderSnapshot(
        String orderId,
        long quantity,
        BigDecimal unitPrice,
        Instant createdAt,
        Address address,
        String note,
        List<String> labels) {
}

record Address(
        String city,
        String postalCode,
        GeoPoint location) {
}

record GeoPoint(
        BigDecimal latitude,
        BigDecimal longitude) {
}
~~~

Sử dụng DTO riêng biệt giúp test rõ **kiểu mà ứng dụng cần**, thay vì chỉ so raw `Map<String, Object>`. Khi triển khai repository, cần quyết định cách biểu diễn trên mỗi engine:

| Trường | Kiểu Java | Hợp đồng lưu trữ ví dụ |
| --- | --- | --- |
| `quantity` | `long` | Số nguyên 64 bit; không được chuyển qua floating point |
| `unitPrice` | `BigDecimal` | Decimal chính xác hoặc chuỗi thập phân có quy tắc; không mặc định qua `double` |
| `createdAt` | `Instant` | UTC, độ phân giải được công bố: ms hoặc ns tùy engine/schema |
| `address.postalCode` | `String` | Giữ các số 0 ở đầu, ví dụ `"00123"` |
| `address.location` | Object lồng nhau | Tài liệu lồng, UDT, JSON hoặc quan hệ graph đã quy định |
| `note` | `String` có thể `null` | Phải xác định khi nào lưu `null`, bỏ field hay xóa field |
| `labels` | `List<String>` | Danh sách có thứ tự; phân biệt list rỗng với giá trị thiếu nếu engine hỗ trợ |

Nếu sử dụng `BigDecimal.equals`, `1.0` và `1.00` là **khác** vì khác scale; `compareTo` coi chúng bằng nhau về giá trị số. Hợp đồng phải quyết định liệu scale có ý nghĩa nghiệp vụ (chẳng hạn biểu diễn tiền tệ) hay không. Không chọn phép so sánh thuận tiện chỉ vì một test đang thất bại.

### So sánh theo ba mức

1. **Giá trị đúng tuyệt đối:** `long`, boolean, chuỗi, mã, thứ tự phần tử trong list. Dùng `assertEquals`.
2. **Giá trị sau chuẩn hóa đã định trước:** thời gian bị giới hạn mili giây, số decimal được chuẩn hóa scale. Tính expected từ hợp đồng rồi so.
3. **Tính đúng biểu diễn:** phân biệt missing với explicit null, BSON `int64` với `double`, `Decimal128` với text, UDT với JSON string. Đọc thêm raw representation hoặc API native.

Nên có ít nhất một phép kiểm tra **biểu diễn native** tại kho dữ liệu. Nếu encode và decode có cùng một lỗi, so DTO đầu vào với DTO đầu ra đôi khi vẫn không phát hiện được dữ liệu lưu không đúng schema hoặc không thể đọc bằng ứng dụng khác.

## 3. Ma trận trường hợp biên cho kiểu số

Java có các kiểu `int`, `long`, `float`, `double` và `BigDecimal`; kho NoSQL và JSON không luôn giữ cùng đặc tính. Ví dụ `long` lớn hơn `2^53 - 1` có thể không còn chính xác nếu một bước chuyển đổi thành JavaScript Number hoặc IEEE-754 double.

| Trường hợp | Giá trị thử | Kỳ vọng phải kiểm tra |
| --- | --- | --- |
| Số nguyên nhỏ | `0`, `1`, `-1` | Không đảo dấu, không nhầm `null` với `0` |
| Biên 64 bit | `Long.MIN_VALUE`, `Long.MAX_VALUE` | Đọc về số nguyên 64 bit đúng tuyệt đối |
| Vượt ngưỡng an toàn double | `9007199254740993L` | Không bị làm tròn qua JSON client/JS Number |
| Decimal thường | `new BigDecimal("0.10")` | Giá trị chính xác; quyết định có giữ scale 2 hay không |
| Decimal nhiều chữ số | `new BigDecimal("1234567890123456.789012")` | Không đi qua `double`; kiểm tra giới hạn precision/range |
| Số âm và rất nhỏ | `-0.000001`, `0.00000001` | Không chuyển thành 0 do ép kiểu hoặc định dạng |
| Float nhị phân | `0.1d`, `-0.0d` | Định nghĩa so sánh xấp xỉ hay bit; tránh kỳ vọng “decimal chính xác” |
| Giá trị đặc biệt | `NaN`, `+Infinity`, `-Infinity` | Nếu cho phép, test rõ engine/serializer; JSON chuẩn không có giá trị số này |

**Các lỗi thiết kế điển hình:**

- Gọi `new BigDecimal(0.1)` tạo BigDecimal từ giá trị `double` đã xấp xỉ. Với số tiền, dùng `new BigDecimal("0.1")` hoặc `BigDecimal.valueOf(...)` theo đúng đầu vào và chính sách parse.
- Chuyển `BigDecimal` sang `double` trước khi ghi để “dễ serialize” có thể làm mất chữ số hoặc phạm vi.
- Dùng `Double` cho mã số hoặc số nguyên 64 bit khiến `9007199254740993` có nguy cơ bị làm tròn.
- Với `-0.0`, `0.0` và `-0.0` có cùng giá trị theo `==` nhưng khác bit; chỉ kiểm tra bit khi hợp đồng thực sự yêu cầu giữ dấu âm của 0.
- Ép `Decimal128` hoặc `decimal` sang `double` khi đọc không còn kiểm thử độ chính xác decimal.

Ví dụ assertion theo ý nghĩa:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;

BigDecimal expected = new BigDecimal("1.2300");
BigDecimal actual = new BigDecimal("1.23");

// Chỉ so giá trị số; khác scale vẫn được chấp nhận:
assertEquals(0, expected.compareTo(actual));

// Khi scale cũng là một phần của hợp đồng, hai giá trị này khác nhau:
assertNotEquals(expected, actual); // scale 4 và scale 2.
~~~

Trong bài test round-trip thực tế, nếu scale là một phần của hợp đồng thì dùng `assertEquals(expected, actualFromStorage)` và để phép thử thất bại khi storage làm mất scale. Ví dụ trên minh họa hai chính sách **loại trừ nhau**; chọn đúng chính sách và viết kỳ vọng tương ứng.

## 4. Thời gian: instant, offset, timezone và độ phân giải

Thời gian là nguồn lỗi round-trip phổ biến vì nhiều kiểu Java khác nhau:

| Kiểu Java | Ý nghĩa | Khuyến nghị kiểm thử |
| --- | --- | --- |
| `Instant` | Một thời điểm tuyệt đối trên trục UTC | Ưu tiên cho timestamp sự kiện; kiểm tra precision và cùng instant |
| `OffsetDateTime` | Ngày giờ + offset cố định tại thời điểm đó | Nếu phải giữ nguyên offset, lưu offset bổ sung khi DB chỉ lưu instant |
| `ZonedDateTime` | Ngày giờ gắn IANA `ZoneId`, phụ thuộc quy tắc DST | Nếu business cần zone gốc, kiểm tra zone ID riêng, không chỉ instant |
| `LocalDate` | Ngày theo lịch, không có giờ/múi giờ | Không tự chuyển sang UTC midnight trừ khi hợp đồng quy định |
| `LocalTime` | Giờ trong ngày, không gắn ngày hoặc timezone | Kiểm tra độ phân giải dưới giây theo kiểu lưu trữ |
| `LocalDateTime` | Ngày giờ địa phương, không xác định instant | Không suy ra UTC nếu chưa chọn zone/offset rõ ràng |

Ví dụ một timestamp có phần nano:

~~~java
import java.time.Instant;
import java.time.temporal.ChronoUnit;

Instant original = Instant.parse("2026-05-18T13:24:30.123456789Z");
Instant millisecondStorage = original.truncatedTo(ChronoUnit.MILLIS);

// Dữ liệu lưu theo độ phân giải mili giây:
// expected = 2026-05-18T13:24:30.123Z
assertEquals(
        Instant.parse("2026-05-18T13:24:30.123Z"),
        millisecondStorage);
~~~

### Độ phân giải theo engine/schema

| Lưu trữ | Điều cần biết khi round-trip |
| --- | --- |
| **MongoDB BSON Date** | Là số mili giây từ epoch UTC; dùng BSON Date cho `Instant` sẽ mất độ chính xác dưới ms. Nếu cần ns, thêm trường phần dư hoặc encoding khác có hợp đồng rõ ràng |
| **Redis** | Giá trị thường là bytes/string; độ chính xác phụ thuộc codec. ISO-8601 string và Jackson Java Time có thể giữ ns nếu đã cấu hình; epoch milliseconds sẽ không |
| **Cassandra CQL `timestamp`** | Lưu timestamp với đơn vị mili giây. CQL `date` dành cho ngày, `time` cho giờ trong ngày có độ phân giải nano giây; kiểm tra theo schema |
| **Neo4j temporal property** | Có các kiểu `date`, `time`, `datetime`, `localdatetime` và hỗ trợ phần nano giây tùy giá trị/kiểu đã lưu. Kiểm tra mapping của Java driver và zone/offset |

Khi kiểm thử cần có các ca: gần nửa đêm UTC, ngày nhuận 29/02, trước/sau mốc DST ở vùng có DST, epoch trước 1970, timestamp có `.123456789`, `.999999999` và không có phần giây lẻ. Đối với `Instant`, kiểm tra **cùng thời điểm tuyệt đối**; đối với `ZonedDateTime`, nếu cần giữ `ZoneId` gốc, so cả `getZone()`.

Ví dụ `2026-05-18T20:24:30+07:00` và `2026-05-18T13:24:30Z` cùng là một instant, nhưng **không cùng offset**. Một BSON Date hoặc CQL timestamp chỉ giữ được instant ở mức mili giây; test mất offset phải FAIL nếu hợp đồng nghiệp vụ bắt buộc giữ `+07:00`.

Tránh dùng `ZoneId.systemDefault()` trong serializer, repository hay test nếu hợp đồng không quy định timezone hệ thống. Để lộ timezone mặc định có thể khiến test xanh trên máy phát triển nhưng lỗi khi container chạy UTC.

## 5. Null, trường không tồn tại và collection rỗng

Đây là ba trạng thái khác nhau:

~~~text
1) Trường vắng mặt:          {}
2) Trường tồn tại = null:    {"note": null}
3) Trường có nội dung rỗng:  {"note": ""}

Với collection:
4) Vắng mặt:                {}
5) Null:                    {"labels": null}
6) Rỗng:                    {"labels": []}
~~~

Sự khác biệt quan trọng khi cập nhật từng phần (PATCH), khi đọc dữ liệu phiên bản cũ, áp dụng default value hoặc phân tích ý định của client:

- **Missing:** người gửi không cung cấp thuộc tính; có thể mang nghĩa “giữ nguyên giá trị cũ”.
- **Explicit null:** có thể mang nghĩa “xóa giá trị” hoặc một trạng thái được lưu, tùy schema.
- **Empty string/list/object:** có mặt, hợp lệ và rỗng, khác với missing/null nếu nghiệp vụ yêu cầu.

Ngữ nghĩa theo kho dữ liệu:

| Engine | Điểm phải xác minh |
| --- | --- |
| **MongoDB** | Document có thể chứa trường với giá trị BSON `null` hoặc không chứa trường. Dùng `containsKey` (với Document) để phân biệt. Truy vấn `{field: null}` thông thường có thể khớp cả null và missing; muốn phân biệt cần điều kiện `$exists` phù hợp |
| **Redis** | `GET` trả nil/null cho **key không tồn tại**; nếu lưu JSON `{"note":null}` trong value thì null là nội dung JSON. Key không tồn tại khác value JSON `null` và khác chuỗi rỗng. TTL có thể làm key biến mất giữa write/read |
| **Cassandra** | Cột không có giá trị khi đọc sẽ được nhìn là null. Trong UPDATE, bind **UNSET** có nghĩa không thực hiện thay đổi cột, còn đặt `NULL` tạo thao tác xóa/tombstone. Không thể luôn phân biệt “chưa từng có cột” với “đã ghi null” chỉ từ hàng đọc về |
| **Neo4j** | Node/relationship property không giữ `null` như một giá trị property bình thường; đặt property thành `null` là xóa property. Phải dùng `IS NULL`/điều kiện tồn tại theo ngữ nghĩa query, và quy ước riêng nếu muốn bảo toàn trạng thái “explicit null” |

Tuyệt đối không thiết kế một test “cả bốn engine phải trả lại trường `null` tồn tại” nếu cấu trúc lưu trữ không hỗ trợ. Thay vào đó hãy xác định hợp đồng **có thể biểu diễn** và cách ánh xạ. Nếu nghiệp vụ phải giữ missing và null riêng trong Neo4j/Cassandra, có thể sử dụng cờ hiện diện, node liên quan, kiểu trạng thái rõ ràng hoặc một envelope JSON với schema phiên bản.

### Thử cập nhật từng phần

Thiết kế ít nhất ba lần cập nhật lên cùng bản ghi: (a) không gửi `note` và yêu cầu giữ nguyên; (b) gửi `note: null` để xóa hoặc đánh dấu null theo hợp đồng; (c) gửi `note: ""` để đặt chuỗi rỗng. Xác minh **trạng thái cuối cùng sau mỗi lần đọc lại**, không chỉ HTTP 200.

Với Cassandra, đặc biệt kiểm tra việc dùng UNSET đúng ở prepared statement; nếu repository dùng `setToNull` cho mọi trường thiếu, một PATCH có thể xóa nhầm dữ liệu. Với MongoDB, phân biệt update `$unset` với `$set: {note: null}`.

## 6. Object lồng nhau, mảng, map và graph

Với ví dụ `OrderSnapshot`, địa chỉ có một `GeoPoint` và `labels` có nhiều phần tử. Không phải engine nào cũng lưu trực tiếp một object lồng nhau theo cùng cách:

| Engine | Cách biểu diễn hợp lý | Rủi ro cần kiểm tra |
| --- | --- | --- |
| **MongoDB** | Embedded document chứa document con, array, Decimal128 | Mapper không tạo đúng class con; key bị đổi tên; array mất thứ tự; kiểu số đổi |
| **Redis** | JSON/text/binary payload bằng Jackson, JSON library hoặc codec có phiên bản | Mất type, bỏ null theo cấu hình, time module thiếu, schema đổi nhưng client cũ không đọc được |
| **Cassandra** | UDT/frozen UDT, list, set, map hoặc bảng quan hệ dữ liệu do ứng dụng quản lý | Thay đổi schema UDT, null trong UDT, thứ tự list, collection update, giới hạn kích cỡ partition |
| **Neo4j** | Node và relationship cho object có cấu trúc; property scalar hoặc array phù hợp; JSON string nếu đã quy định | Không thể lưu tùy ý map lồng nhau làm node property; đọc thiếu relationship, nhầm hướng cạnh, nhân bản row khi traversal |

Ví dụ dữ liệu kiểm thử:

~~~json
{
  "orderId": "ORD-004",
  "quantity": 9007199254740993,
  "unitPrice": "19.9900",
  "createdAt": "2026-05-18T13:24:30.123456789Z",
  "address": {
    "city": "Huế",
    "postalCode": "00123",
    "location": { "latitude": "16.4637", "longitude": "107.5909" }
  },
  "note": null,
  "labels": ["new", "priority"]
}
~~~

Trong ví dụ trên, `unitPrice`, kinh/vĩ độ được biểu diễn dạng **chuỗi decimal** nhằm tránh mất độ chính xác khi một JSON client giải mã thành `double`. Số lượng 9007199254740993 là số nguyên lớn hơn ngưỡng an toàn của JavaScript Number; nếu JSON đi qua JavaScript, nên định nghĩa schema dùng **chuỗi decimal hoặc integer codec an toàn** thay vì mặc định number. Đây là **fixture mô tả hợp đồng**, không phải khẳng định mọi engine sẽ lưu nguyên bản JSON này.

Kiểm tra:

1. Đọc lại đúng hai phần tử `labels`, giữ đúng thứ tự `new`, `priority`.
2. `address` là object có kiểu đích đúng, không phải chuỗi `"[object Object]"` hoặc map mất metadata.
3. `postalCode = "00123"` vẫn là chuỗi, không thành số `123`.
4. `location` giữ số decimal theo quy tắc đã chọn.
5. Nếu thêm một field mới trong nested object, client cũ phải ứng xử theo chính sách compatibility đã định (bỏ qua, giữ lại hoặc từ chối có thông báo).

**Kiểm thử độ sâu và dữ liệu xấu:** thử nested object rỗng, field con null, list rỗng, list có giá trị trùng, Unicode trong chuỗi, và payload vượt giới hạn kích thước được quy định. Với graph, kiểm tra số node và relationship thực tế, unique ID, direction, loại cạnh và tránh đọc nhầm một bản ghi thành nhiều DTO khi query trả nhiều đường đi.

## 7. Ví dụ tích hợp thực tế: JUnit 5 + MongoDB Testcontainers

Ví dụ sau kiểm chứng vòng ghi/đọc của **kiểu số, thời gian, null, document lồng nhau và array**. Cần JUnit Jupiter, MongoDB Java sync driver, Testcontainers MongoDB + JUnit Jupiter và Docker/engine container hoạt động. Ví dụ dùng API `org.testcontainers.containers.MongoDBContainer` của Testcontainers **1.x**; bản major khác có thể đổi package/API, khi đó cập nhật import theo phiên bản dự án.

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import org.bson.types.Decimal128;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.MongoDBContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Date;
import java.util.List;
import java.util.UUID;

import static com.mongodb.client.model.Filters.eq;
import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class MongoRoundTripTest {
    @Container
    static final MongoDBContainer mongo = new MongoDBContainer("mongo:7.0");

    @Test
    void writesAndReadsNumbersDatesNullAndNestedDocuments() {
        String id = UUID.randomUUID().toString();
        Instant originalInstant =
                Instant.parse("2026-05-18T13:24:30.123456789Z");
        BigDecimal amount = new BigDecimal("1234567890123456.789012");
        BigDecimal longitude = new BigDecimal("107.5909");

        Document address = new Document("city", "Huế")
                .append("postalCode", "00123")
                .append("location", new Document(
                        "longitude", new Decimal128(longitude)));
        Document input = new Document("_id", id)
                .append("quantity", 9007199254740993L)
                .append("amount", new Decimal128(amount))
                // BSON Date lưu ở mức mili giây.
                .append("createdAt", Date.from(originalInstant))
                .append("address", address)
                .append("note", null)
                .append("labels", List.of("new", "priority"))
                .append("emptyLabels", List.of())
                .append("emptyObject", new Document());

        try (MongoClient client =
                     MongoClients.create(mongo.getReplicaSetUrl())) {
            MongoCollection<Document> collection =
                    client.getDatabase("roundtrip_test")
                          .getCollection("orders");
            collection.insertOne(input);

            Document actual = collection.find(eq("_id", id)).first();
            assertNotNull(actual);

            // Lớn hơn 2^53, vẫn chính xác vì ghi BSON int64.
            assertEquals(9007199254740993L,
                         actual.getLong("quantity"));
            assertEquals(0,
                    amount.compareTo(actual.get("amount",
                                Decimal128.class).bigDecimalValue()));

            // Kỳ vọng chuẩn hóa phù hợp với BSON Date (epoch ms).
            assertEquals(
                    Instant.ofEpochMilli(originalInstant.toEpochMilli()),
                    actual.getDate("createdAt").toInstant());

            Document actualAddress = actual.get("address", Document.class);
            assertNotNull(actualAddress);
            assertEquals("Huế", actualAddress.getString("city"));
            assertEquals("00123", actualAddress.getString("postalCode"));
            Document actualLocation =
                    actualAddress.get("location", Document.class);
            assertEquals(0, longitude.compareTo(
                    actualLocation.get("longitude",
                            Decimal128.class).bigDecimalValue()));

            // Explicit BSON null khác field bị bỏ qua.
            assertTrue(actual.containsKey("note"));
            assertNull(actual.get("note"));
            assertFalse(actual.containsKey("neverWritten"));

            assertEquals(List.of("new", "priority"),
                         actual.getList("labels", String.class));
            assertEquals(List.of(),
                         actual.getList("emptyLabels", Object.class));
            assertTrue(actual.get("emptyObject",
                                  Document.class).isEmpty());
        }
    }
}
~~~

Ở đây `Document` được dùng có chủ đích để kiểm tra kiểu BSON thực tế. Trong dự án, nên thêm bài test **POJO/record mapping** qua codec đang sử dụng, xác minh đối tượng `OrderSnapshot` được dựng lại đúng; chỉ test raw `Document` chưa đủ chứng minh lớp mapper của ứng dụng không làm sai dữ liệu.

### Những trường hợp cần mở rộng từ ví dụ

- Thêm `Long.MIN_VALUE`, `Long.MAX_VALUE`, `BigDecimal("0.00000001")`, số âm và lượng tiền vượt phạm vi Decimal128 để test **chính sách từ chối/chuyển đổi có chủ đích**.
- Dùng `$set: {note: null}` và `$unset: {note: ""}` rồi đọc lại, xác nhận explicit null và missing cho document.
- Kiểm tra read-after-write đúng theo read preference/read concern/write concern đã chọn. Đọc từ secondary và yêu cầu độ mới cần kịch bản consistency riêng.
- Thêm DTO mapping, thay đổi schema (thêm field, đổi tên field), unknown fields, optional nested property và collection rỗng.
- Dọn dữ liệu bằng ID riêng hoặc collection riêng giữa các bài test; tránh để fixture cũ ảnh hưởng kết quả.

## 8. Cách áp dụng cùng hợp đồng cho Redis, Cassandra và Neo4j

### 8.1. Redis: kiểm tra bytes/JSON và TTL

Redis không tự biết một value là `OrderSnapshot`. Nếu ứng dụng chọn JSON, **codec JSON là thành phần cần kiểm thử**. Với Jackson và Java Time, nên cấu hình rõ ràng:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

ObjectMapper mapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
        .build();

// Trong bài test integration có Redis client thật:
String raw = mapper.writeValueAsString(orderSnapshot);
redisConnection.sync().set(testKey, raw);

String stored = redisConnection.sync().get(testKey);
assertNotNull(stored);
OrderSnapshot restored =
        mapper.readValue(stored, OrderSnapshot.class);

assertEquals(orderSnapshot.orderId(), restored.orderId());
assertEquals(0, orderSnapshot.unitPrice()
        .compareTo(restored.unitPrice()));
assertEquals(orderSnapshot.createdAt(), restored.createdAt());
assertEquals(orderSnapshot.address(), restored.address());

redisConnection.sync().del(testKey);
~~~

`redisConnection`, `testKey`, `orderSnapshot` là fixture do setup test cung cấp; đoạn code minh họa phần cốt lõi, không phải một test class chạy độc lập. Testcontainers Redis có thể dùng `GenericContainer` và Lettuce/Jedis. Với DTO record, Java và phiên bản Jackson phải hỗ trợ record/Java Time như đã cấu hình.

Các assertion cần bổ sung cho Redis:

- Xác nhận JSON có `"note":null` nếu hợp đồng yêu cầu explicit null; cấu hình `JsonInclude.NON_NULL` sẽ làm mất field.
- Xác nhận key tồn tại trước khi đọc; `GET` key không tồn tại không đồng nghĩa với nội dung JSON null.
- Kiểm tra TTL hoặc chính sách expire riêng; tránh kiểm thử round-trip cơ bản với key có TTL ngắn khiến test không ổn định.
- Với `BigDecimal`, đọc kiểu `BigDecimal` trong DTO; đọc JSON vào `Map<String, Object>` có thể dùng `Double` nếu không cấu hình số thập phân.
- Nếu hệ thống dùng Redis Hash thay vì JSON value, mỗi field là một chuỗi/byte array theo codec; định nghĩa cách ghi missing/null rõ ràng và test riêng.

### 8.2. Cassandra: kiểm tra CQL type và UDT

Ví dụ schema minh họa:

~~~sql
CREATE TYPE sample_address (
    city text,
    postal_code text
);

CREATE TABLE roundtrip_orders (
    id uuid PRIMARY KEY,
    quantity bigint,
    unit_price decimal,
    created_at timestamp,
    local_day date,
    local_clock time,
    note text,
    address frozen<sample_address>,
    labels list<text>
);
~~~

Với DataStax/Apache Cassandra Java Driver 4.x, ánh xạ thường dùng:

| CQL | Kiểu Java khi bind/đọc | Điều test |
| --- | --- | --- |
| `bigint` | `long`/`Long` | Chính xác cả biên 64 bit |
| `decimal` | `BigDecimal` | Chính xác số và scale theo hợp đồng |
| `timestamp` | `Instant` | Mức mili giây, không mặc định giữ ns |
| `date` | `LocalDate` | Ngày lịch không bị đổi vì timezone |
| `time` | `LocalTime` | Giờ trong ngày, phần nano nếu đã lưu |
| UDT | `UdtValue` hoặc mapper của ứng dụng | Đúng field con, nullable field và schema |
| `list<text>` | `List<String>` | Thứ tự và kiểu phần tử |

Khi dùng prepared statement, hãy kiểm thử **bind đúng kiểu** và đọc từ row bằng getter tương ứng (ví dụ `setBigDecimal`/`getBigDecimal`, `setInstant`/`getInstant`, `setUdtValue`/`getUdtValue`). Không ép tất cả thành chuỗi rồi so object. Với UDT `frozen`, updates thường thay thế giá trị UDT như một đơn vị; cần test semantics của thao tác cập nhật.

Kịch bản null cần phân biệt **UNSET** (không sửa một cột trong UPDATE) và **NULL** (xóa giá trị cột). Khi SELECT, Cassandra không đảm bảo khôi phục được khác biệt giữa “field chưa từng được cung cấp” và “đã set null” chỉ từ row, vì vậy nếu đây là yêu cầu nghiệp vụ, phải thiết kế biểu diễn bổ sung.

Đặt consistency level có chủ đích. Read-after-write từ một replica khác dưới consistency yếu có thể tạm thấy giá trị cũ; điều đó là chủ đề consistency test, không đồng nghĩa codec đổi sai kiểu. Tách phép thử **serialization round-trip** khỏi phép thử **replica visibility** và kiểm tra semantics đã cam kết.

### 8.3. Neo4j: property và nested object bằng graph

Neo4j lưu property cho node/relationship theo các kiểu giá trị mà graph property hỗ trợ; **không** lưu một nested `Map<String,Object>` tùy ý trực tiếp như property của node. Một lựa chọn là biểu diễn address thành node liên kết:

~~~cypher
// total_text là chuỗi thập phân để giữ BigDecimal chính xác.
CREATE (o:RoundTripOrder {
  id: $id,
  quantity: $quantity,
  total_text: $totalText,
  created_at: datetime($isoTimestamp)
})
CREATE (o)-[:SHIPS_TO]->(a:RoundTripAddress {
  city: $city,
  postal_code: $postalCode
});

MATCH (o:RoundTripOrder {id: $id})-[:SHIPS_TO]->(a:RoundTripAddress)
RETURN o.id AS id,
       o.quantity AS quantity,
       o.total_text AS totalText,
       o.created_at AS createdAt,
       a.city AS city,
       a.postal_code AS postalCode;
~~~

Ở Java, bind parameter bằng Neo4j Java Driver, đọc `Value` theo getter tương ứng rồi dựng lại DTO. Nếu số decimal được lưu dạng `total_text`, cần parse `new BigDecimal(totalText)` và kiểm tra cả cách chuẩn hóa scale. `created_at` sử dụng temporal type của Neo4j; so instant và zone/offset theo hợp đồng, tránh tự coi string date là timestamp UTC.

**Null:** đặt property bằng `null` làm property biến mất, vì vậy test phải kỳ vọng `null`/missing theo semantics graph hoặc mã hóa trạng thái bổ sung. **Nested:** với address node, kiểm tra đúng một quan hệ `SHIPS_TO`, đúng ID/thuộc tính và không nhân đôi node khi retry. Nếu object được lưu dưới dạng JSON string vì lý do thiết kế, test JSON codec và khả năng tiến hóa schema tương tự Redis.

## 9. Kết cấu bộ test theo tầng và trường hợp biên

Không cần chạy tất cả tổ hợp trong mỗi lần commit, nhưng phải có chiến lược chọn ca đại diện và ca hồi quy. Một ma trận kiểm thử khả thi:

| Nhóm | Ca bình thường | Ca biên hoặc thất bại cần kiểm |
| --- | --- | --- |
| **Long/decimal** | Số dương, số âm, `19.9900` | `Long.MIN/MAX`, `2^53+1`, decimal vượt giới hạn, scale khác |
| **Thời gian** | Instant UTC, LocalDate | Sub-ms/ns, ngày nhuận, trước epoch, DST, zone/offset khác |
| **Null/optional** | Trường có giá trị | Missing, explicit null nếu hỗ trợ, chuỗi/list/object rỗng |
| **Nested object** | Một object và list ngắn | Lồng nhiều mức, field con null, Unicode, danh sách rỗng, unknown field |
| **Schema evolution** | Đọc cùng version | Đọc dữ liệu version cũ, thêm field, đổi tên field, bỏ field |
| **Read/write path** | Ghi xong đọc theo cấu hình phù hợp | Retry, timeout, ghi lặp, đọc replica khi lag, eventual consistency |
| **Boundary protocol** | Typed driver trực tiếp | JSON gateway, mapper, REST client JS, binary codec thay version |

### Bố trí các lớp kiểm thử

~~~text
Unit codec test
    encode/decode DTO bằng serializer
           |
           v
Integration round-trip test
    ghi/đọc DB thật qua driver
           |
           v
Repository contract test
    nghiệp vụ + mapping + null/update semantics
           |
           v
End-to-end API test
    Java API -> storage -> API response
           |
           v
Consistency / fault test
    failover, replica lag, retry, partial failure
~~~

**Unit codec test:** rất nhanh, chạy trên mọi commit; giúp phát hiện cấu hình Jackson, serializer, converter sai. **Integration test:** chạy với database thật (thường qua Testcontainers); kiểm tra codec và khả năng round-trip của driver. **Repository contract test:** xác minh semantics ứng dụng (giữ field khi PATCH, đọc đúng nested DTO, cách xử lý missing). **End-to-end:** phát hiện REST/JSON thay đổi kiểu ngoài ý muốn. **Consistency/fault:** làm rõ các hành vi do topology và mức nhất quán, tránh trộn với lỗi serialization.

Trong mọi tầng, dùng fixture có **ID duy nhất**, dữ liệu tách biệt theo test, không phụ thuộc thứ tự chạy, khóa timezone/locale cần thiết và dọn tài nguyên (connection, cursor, container). Testcontainers có thể cần Docker và phải khai báo image/phiên bản phù hợp dự án. Không test dựa vào `Thread.sleep` để “chờ eventual consistency” mà không có timeout và điều kiện chờ xác định.

## 10. Thực hành: một bộ round-trip không bỏ sót lỗi âm thầm

**Bối cảnh:** dịch vụ Java quản lý đơn hàng sử dụng MongoDB lưu chứng từ, Redis cache đơn hàng và một thành phần truy xuất graph Neo4j. Cassandra được dùng cho log sự kiện hoặc bản ghi theo partition. Mục tiêu là bảo đảm cùng một hợp đồng dữ liệu được thể hiện đúng trong từng kho theo giới hạn đã công bố.

**Yêu cầu thực hiện:**

1. Viết bảng ánh xạ giữa mỗi field DTO và kiểu lưu trữ của **từng engine thực sự sử dụng**. Công bố precision số, thời gian, null semantics và cách lưu nested data trước khi test.
2. Tạo bộ fixture có `Long.MAX_VALUE`, `9007199254740993L`, `BigDecimal("19.9900")`, `Instant` có nano giây, `null`, missing, list rỗng, object lồng nhau có Unicode và postal code bắt đầu bằng số 0.
3. Viết ít nhất một integration test với database thật: **write → read → assert** typed DTO **và** raw representation. Nếu dùng MongoDB BSON Date, xác minh expected `truncatedTo(MILLIS)`; nếu nghiệp vụ yêu cầu ns, để test FAIL và thay đổi schema.
4. Viết một test UPDATE/PATCH để phân biệt missing và explicit null theo khả năng engine. Đảm bảo các thao tác partial update không vô tình xóa field khác.
5. Test đọc dữ liệu ghi bởi phiên bản schema cũ, có trường mới hoặc không còn trường cũ; nêu rõ fallback/default được chấp nhận hay yêu cầu lỗi tường minh.
6. Xác minh thử nghiệm có thể chạy lặp lại bằng dữ liệu cô lập, trạng thái database được dọn, không phụ thuộc timezone mặc định và không phải chờ ngẫu nhiên.

**Ví dụ bảng kết quả đánh giá:**

| Ca | Expected | Actual | Kết luận |
| --- | --- | --- | --- |
| BSON int64 `2^53+1` | Giữ nguyên `9007199254740993` | Đúng `long` | PASS |
| Decimal qua codec dùng `double` | `1234567890123456.789012` | Mất chữ số cuối | FAIL: sửa codec |
| BSON Date `.123456789Z` | `.123Z` theo hợp đồng ms | `.123Z` | PASS nếu đã chấp nhận ms |
| Trường `note: null` trong MongoDB | Field tồn tại, giá trị null | Field bị bỏ | FAIL nếu hợp đồng phân biệt missing |
| Neo4j nested address bằng quan hệ | Một `SHIPS_TO` đúng địa chỉ | Hai quan hệ sau retry | FAIL: xử lý idempotency |

Các giá trị trong bảng dùng để minh họa cách phân loại; khi thực hành phải lấy `Actual` từ test chạy với database thật. Một test được coi là **PASS** khi tất cả trường hợp đã chọn thỏa hợp đồng chính xác, có assert cho cả các biến đổi được chấp nhận và các lỗi cần phát hiện.

### Câu hỏi tự kiểm tra

1. Vì sao một unit test trả lại chính object vừa ghi từ mock repository không chứng minh dữ liệu được lưu đúng trong NoSQL?
2. Khi nào `BigDecimal.compareTo` là phép so phù hợp, và khi nào phải dùng `equals` để kiểm tra cả scale?
3. Điều gì xảy ra với `Instant` có nano giây nếu dùng BSON Date hoặc Cassandra `timestamp`?
4. MongoDB phân biệt missing và explicit BSON null bằng cách nào? Vì sao Cassandra và Neo4j cần hợp đồng khác?
5. Vì sao JSON number qua JavaScript có thể làm sai một `long` lớn nhưng MongoDB BSON int64 vẫn giữ chính xác?
6. Với Neo4j, muốn đọc lại một object địa chỉ lồng nhau, bạn cần kiểm thử điều gì ở node/relationship?
7. Làm sao phân biệt lỗi serializer với việc đọc replica chưa thấy bản ghi mới do consistency?
8. Vì sao test phải kiểm tra cả raw representation thay vì chỉ so DTO trước và sau?

Một round-trip test có ý nghĩa phải trả lời đầy đủ: **ghi gì, lưu dưới kiểu nào, đọc ra kiểu gì, cho phép biến đổi chính xác đến đâu và điều gì được coi là mất dữ liệu**. Khi định nghĩa hợp đồng trước và kiểm thử trên storage thật, đội phát triển Java có thể phát hiện sớm các sai lệch ở số, thời gian, null và object lồng nhau trước khi chúng xuất hiện ở nghiệp vụ hoặc trong quá trình nâng cấp driver và schema.
