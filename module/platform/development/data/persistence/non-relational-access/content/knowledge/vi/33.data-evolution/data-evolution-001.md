# Phiên bản đối tượng lưu trữ và khả năng đọc dữ liệu cũ

Trong hệ thống NoSQL, triển khai phiên bản ứng dụng Java mới không có nghĩa mọi dữ liệu đã lưu được chuyển đổi ngay sang cấu trúc mới. MongoDB có thể giữ document được tạo từ nhiều năm trước; một value JSON trong Redis vẫn dùng định dạng cũ; một hàng Cassandra có cột mới chưa từng được ghi; một node Neo4j thiếu property hoặc relationship vừa được bổ sung. Nếu chương trình chỉ biết đọc cấu trúc mới, lỗi thường xuất hiện **sau khi triển khai thành công**, đúng lúc gặp một bản ghi cũ.

Bài học thuộc chương **Tiến hóa dữ liệu** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Trong phạm vi truy cập NoSQL từ Java với MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph), ta học cách gắn phiên bản cho đối tượng lưu trữ, thiết kế khả năng đọc dữ liệu đã tồn tại, chuyển đổi dữ liệu có kiểm soát và kiểm chứng tính tương thích khi các phiên bản ứng dụng hoạt động đồng thời.

## 1. Vì sao cần phiên bản cho đối tượng lưu trữ?

Hãy xét hệ thống đơn hàng Java ban đầu lưu document như sau:

~~~json
{
  "orderId": "ORD-41",
  "customerName": "Hà",
  "totalCents": 129900,
  "createdAtMillis": 1700000000123,
  "status": "PAID"
}
~~~

Sau khi bổ sung thông tin khách hàng có cấu trúc và đối tượng tiền tệ, ứng dụng muốn dùng định dạng mới:

~~~json
{
  "schemaVersion": 2,
  "orderId": "ORD-41",
  "customer": {
    "displayName": "Hà"
  },
  "total": {
    "minorUnits": 129900,
    "currency": "USD"
  },
  "createdAt": "2023-11-14T22:13:20.123Z",
  "status": "PAID"
}
~~~

Hai document trên mô tả cùng một đơn hàng nhưng khác **hợp đồng lưu trữ**. Nếu đọc bản cũ trực tiếp vào DTO chỉ có các trường của phiên bản 2, chương trình có thể nhận \`customer == null\`, \`total == null\` hoặc thời gian sai mà không có ngoại lệ rõ ràng.

Một hệ thống thường đồng thời tồn tại nhiều phiên bản:

| Phiên bản | Mô tả | Tại sao còn tồn tại? |
| --- | --- | --- |
| Dữ liệu V1 | \`customerName\`, \`totalCents\`, \`createdAtMillis\`; chưa có \`schemaVersion\` | Những bản ghi cũ chưa được chuyển đổi |
| Dữ liệu V2 | \`customer\`, \`total\`, \`createdAt\`, \`schemaVersion: 2\` | Bản ghi mới hoặc bản đã chuyển đổi |
| Ứng dụng cũ | Chỉ biết đọc/ghi cấu trúc V1 | Còn instance cũ khi triển khai cuốn chiếu |
| Ứng dụng mới | Biết đọc V1/V2; định hướng ghi V2 | Phiên bản sau khi nâng cấp |
| Consumer hoặc job nền | Có thể còn dùng một cấu trúc khác | CDC, báo cáo, search index, cache, xử lý sự kiện cập nhật riêng |

Do đó, việc thay class Java hoặc sửa JSON schema **không đồng nghĩa** với đã di chuyển mọi dữ liệu. Phải thiết kế rõ hành vi của cả reader, writer, các thành phần đọc dữ liệu bên ngoài và công cụ backfill.

## 2. Phân biệt các loại phiên bản và hướng tương thích

**Schema version** chỉ cách diễn giải một đối tượng lưu trữ; **revision/ETag** thường đánh dấu lần thay đổi dữ liệu để chống ghi đè; **application version** chỉ bản build đang chạy; **event version** mô tả hợp đồng message. Những giá trị này có thể liên quan nhưng không thay thế nhau.

Ví dụ:

~~~json
{
  "schemaVersion": 2,
  "revision": 19,
  "orderId": "ORD-41",
  "status": "PAID"
}
~~~

Ở đây \`schemaVersion: 2\` có thể giữ nguyên qua hàng trăm lần cập nhật trạng thái, còn \`revision\` tăng khi bản ghi thay đổi. Không dùng \`revision\` để quyết định codec nào đọc document.

### Hai hướng tương thích quan trọng

- **Đọc ngược (backward read compatibility):** chương trình **mới** có thể đọc dữ liệu do chương trình **cũ** đã ghi. Đây là mục tiêu chính khi nâng cấp.
- **Đọc xuôi (forward read compatibility):** chương trình **cũ** có thể đọc dữ liệu do chương trình **mới** ghi. Điều này chỉ đạt nếu định dạng mới tương thích với reader cũ, hoặc writer mới tiếp tục ghi định dạng cũ trong thời gian chuyển tiếp.

Ma trận ví dụ với V1 reader chỉ biết V1 và V2 reader biết V1/V2:

| Reader | Dữ liệu V1 | Dữ liệu V2 |
| --- | --- | --- |
| Ứng dụng cũ, chỉ đọc V1 | Đọc được | **Không bảo đảm đọc được** |
| Ứng dụng mới, đọc V1 và V2 | Đọc được qua bước chuẩn hóa | Đọc trực tiếp |

Một thay đổi có thể **không tương thích** dù chỉ thêm trường, chẳng hạn:

- Trường mới bắt buộc nhưng dữ liệu cũ không có giá trị mặc định đúng nghiệp vụ.
- Đổi tên \`customerName\` thành \`customer.displayName\` làm reader cũ không còn thấy tên.
- Đổi \`int\` thành \`long\` rồi phát sinh giá trị vượt miền biểu diễn của consumer cũ.
- Thay \`null\` bằng “trường không tồn tại” khiến PATCH hoặc bộ lọc dữ liệu hiểu sai.
- Đổi enum \`PAID\` thành \`SETTLED\` mà consumer cũ từ chối giá trị chưa biết.
- Thay cách lưu thời gian từ epoch milliseconds sang ISO string, hay thay timezone/độ chính xác.

**Nguyên tắc:** tương thích được đánh giá trên **dữ liệu và hành vi thực tế của từng consumer**, không thể suy ra đơn giản từ việc schema mới có thêm hay ít trường.

## 3. Thiết kế hợp đồng phiên bản ngay từ đầu

### 3.1. Gắn phiên bản có nghĩa rõ ràng

Một cách dễ vận hành với document/value có cấu trúc là thêm trường \`schemaVersion\` kiểu số nguyên dương. Với bảng quan hệ dữ liệu hoặc graph, phiên bản có thể là cột/property riêng.

Các quy tắc nên áp dụng:

1. Một \`schemaVersion\` xác định **đúng một cách giải nghĩa dữ liệu**. Chỉ tăng phiên bản khi hợp đồng lưu trữ có thay đổi cần xử lý hoặc kiểm chứng.
2. Chỉ coi document **thiếu trường phiên bản** là V1 nếu hệ thống từng thật sự lưu legacy không phiên bản và dấu hiệu cấu trúc cũ được xác thực.
3. Không âm thầm coi \`schemaVersion: null\`, chuỗi \`"2"\`, số âm hoặc số quá lớn là phiên bản hợp lệ.
4. Không tự suy ra một phiên bản tương lai mà reader chưa biết. Nên báo lỗi có phân loại, giữ nguyên raw data và có đường xử lý/quarantine phù hợp.
5. Giữ metadata phiên bản ổn định khi ghi mới. Một writer chỉ nên phát ra định dạng mà nó đã kiểm chứng.
6. Ghi riêng version của **logical record** và số lần chỉnh sửa (\`revision\`) khi cần optimistic concurrency control.

Nếu một kho cũ không có \`schemaVersion\`, có thể dùng **legacy detector** có quy tắc chặt (ví dụ bắt buộc có \`customerName\`, \`totalCents\`, \`createdAtMillis\` với kiểu đúng). Đừng viết “thiếu version ⇒ cứ mặc định thành V1” khi trong dữ liệu cũng có document lỗi hoặc trường bị xóa.

### 3.2. Định nghĩa biến đổi V1 → V2

| Trường V1 | Trường V2 | Quy tắc chuyển đổi |
| --- | --- | --- |
| \`orderId\` | \`orderId\` | Giữ nguyên, vẫn là định danh |
| \`customerName\` | \`customer.displayName\` | Đưa vào object; từ chối giá trị thiếu/không phải string nếu không có quy tắc nghiệp vụ |
| \`totalCents\` | \`total.minorUnits\` | Giữ số nguyên 64 bit, không chuyển qua \`double\` |
| Đồng USD trong V1 theo hợp đồng cũ | \`total.currency = "USD"\` | Chỉ thêm USD vì mọi bản ghi V1 được **bảo đảm** theo USD |
| \`createdAtMillis\` | \`createdAt\` | Chuyển epoch milliseconds thành UTC ISO-8601, giữ chính xác đến mili giây |
| \`status\` | \`status\` | Giữ enum cũ nếu semantics chưa đổi |
| Không có phiên bản, cấu trúc hợp lệ | \`schemaVersion = 2\` | Đánh dấu sau khi chuyển đủ trường và kiểm tra dữ liệu |

Không tự gắn currency theo địa chỉ người dùng, không tự điền số tiền 0 nếu bản cũ thiếu \`totalCents\`, và không dùng thời gian hiện tại để thay một timestamp cũ không đọc được. **Mặc định sai về nghiệp vụ là một hình thức hỏng dữ liệu.**

### 3.3. Chuẩn hóa dữ liệu để đọc và chọn thời điểm ghi

Có hai kỹ thuật khác nhau:

- **Read adaptation / upcast:** chỉ chuyển cấu trúc cũ thành object mới **trong bộ nhớ lúc đọc**, không cần sửa ngay bản lưu. Phù hợp khi muốn hỗ trợ nhiều phiên bản đồng thời.
- **Persistent migration/backfill:** ghi cấu trúc mới trở lại kho dữ liệu. Phù hợp để loại bỏ dần logic đọc legacy, thêm index hoặc constraint mới, giảm chi phí chuyển đổi mỗi lần đọc.

Khi reader chuẩn hóa V1 trong bộ nhớ, nó vẫn phải kiểm tra dữ liệu gốc. Nếu triển khai **read repair** (đọc đến đâu ghi nâng cấp đến đó), phải xét concurrency, TTL, index, retry và idempotency; không tự động ghi lại vào database mỗi khi đọc nếu chưa có cơ chế an toàn.

## 4. Ví dụ Java: reader mới đọc được document cũ

Ví dụ sau dùng Jackson 2.x có hỗ trợ Java records và module Java Time. Code thể hiện một codec chuyển V1 → V2 **trong bộ nhớ**, rồi dựng một object Java được định kiểu rõ. Với schema của ví dụ, đơn vị số tiền trong mọi bản V1 là USD cents đã được bảo đảm bởi hợp đồng trước đó.

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

import java.time.Instant;
import java.util.List;

public final class VersionedOrderCodec {
    public record Customer(String displayName) {}
    public record Total(long minorUnits, String currency) {}
    public record OrderV2(
            int schemaVersion,
            String orderId,
            Customer customer,
            Total total,
            Instant createdAt,
            String status) {}

    private final ObjectMapper mapper = JsonMapper.builder()
            .addModule(new JavaTimeModule())
            .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
            .build();

    public OrderV2 decode(String json) throws JsonProcessingException {
        JsonNode parsed = mapper.readTree(json);
        if (!(parsed instanceof ObjectNode object)) {
            throw new IllegalArgumentException("Order must be a JSON object");
        }

        ObjectNode normalized = object.deepCopy();
        int version = identifyVersion(normalized);

        if (version == 1) {
            migrateV1ToV2(normalized);
        }
        // identifyVersion từ chối mọi version khác 1 và 2.
        OrderV2 order = mapper.treeToValue(normalized, OrderV2.class);
        return validate(order);
    }

    public String encode(OrderV2 order) throws JsonProcessingException {
        validate(order);
        return mapper.writeValueAsString(order);
    }

    private int identifyVersion(ObjectNode doc) {
        JsonNode raw = doc.get("schemaVersion");

        if (raw == null) {
            // Đối tượng legacy chỉ nhận diện khi đủ các trường bắt buộc.
            if (isText(doc, "customerName")
                    && isLong(doc, "totalCents")
                    && isLong(doc, "createdAtMillis")) {
                return 1;
            }
            throw new IllegalArgumentException(
                    "Unrecognized legacy order: missing schemaVersion");
        }
        if (!raw.isInt()) {
            throw new IllegalArgumentException("Invalid schemaVersion type");
        }
        int version = raw.intValue();
        if (version != 1 && version != 2) {
            throw new IllegalArgumentException(
                    "Unsupported schemaVersion: " + version);
        }
        return version;
    }

    private void migrateV1ToV2(ObjectNode doc) {
        String name = requireText(doc, "customerName");
        long amount = requireLong(doc, "totalCents");
        long epochMillis = requireLong(doc, "createdAtMillis");

        ObjectNode customer = mapper.createObjectNode()
                .put("displayName", name);
        ObjectNode total = mapper.createObjectNode()
                .put("minorUnits", amount)
                .put("currency", "USD"); // Theo hợp đồng V1.

        doc.set("customer", customer);
        doc.set("total", total);
        doc.put("createdAt", Instant.ofEpochMilli(epochMillis).toString());
        doc.put("schemaVersion", 2);
        doc.remove(List.of("customerName", "totalCents", "createdAtMillis"));
    }

    private static boolean isText(ObjectNode doc, String field) {
        JsonNode value = doc.get(field);
        return value != null && value.isTextual();
    }

    private static boolean isLong(ObjectNode doc, String field) {
        JsonNode value = doc.get(field);
        return value != null
                && value.isIntegralNumber()
                && value.canConvertToLong();
    }

    private static String requireText(ObjectNode doc, String field) {
        if (!isText(doc, field)) {
            throw new IllegalArgumentException("Invalid field: " + field);
        }
        return doc.get(field).textValue();
    }

    private static long requireLong(ObjectNode doc, String field) {
        if (!isLong(doc, field)) {
            throw new IllegalArgumentException("Invalid field: " + field);
        }
        return doc.get(field).longValue();
    }

    private static OrderV2 validate(OrderV2 order) {
        if (order == null || order.schemaVersion() != 2
                || order.orderId() == null || order.orderId().isBlank()
                || order.customer() == null
                || order.customer().displayName() == null
                || order.total() == null
                || order.total().minorUnits() < 0
                || !"USD".equals(order.total().currency())
                || order.createdAt() == null
                || order.status() == null
                || !List.of("NEW", "PAID", "CANCELLED")
                        .contains(order.status())) {
            throw new IllegalArgumentException("Invalid V2 order");
        }
        return order;
    }
}
~~~

Những điểm đáng chú ý:

- **Không sửa database khi đọc.** Dữ liệu V1 được chuyển thành V2 trong bộ nhớ nên triển khai reader mới chưa gây tải backfill hay biến đổi nội dung lưu trữ.
- **Không để bản thiếu dữ liệu bắt buộc “trôi qua”.** Legacy detector và \`validate()\` từ chối giá trị thiếu hoặc không hợp lệ.
- **Giữ chính xác kiểu số.** \`totalCents\` đọc bằng \`long\`, không đi qua \`double\`. Thời gian epoch milliseconds chuyển sang \`Instant\` theo UTC.
- **Không âm thầm đoán phiên bản tương lai.** Nếu gặp \`schemaVersion: 3\`, ứng dụng báo lỗi có kiểm soát để cập nhật reader hoặc tách bản ghi ra khu vực kiểm tra.
- **Không tự nhận rằng mọi unknown field đều an toàn.** Trong ví dụ, mapper có thể từ chối field lạ khi dựng record; hợp đồng production phải quyết định có cho phép bỏ qua hoặc giữ lại các trường từ hệ khác hay không.
- **Hợp đồng gốc phải được biết rõ.** Giá trị tiền tệ \`USD\` trong ví dụ chỉ hợp lệ vì hệ thống xác nhận mọi dữ liệu V1 dùng USD; nếu bản ghi V1 có nhiều loại tiền mà không lưu loại tiền, bài toán là **thiếu thông tin**, không phải chỉ thiếu code migration.

Trong hệ thống thực, thường nên tách phần nhận diện phiên bản, upcaster từng bước (\`v1ToV2\`, \`v2ToV3\`) và validation theo từng version. Với số phiên bản lớn, chuyển tuần tự \`V1 → V2 → V3\` thường dễ kiểm soát hơn một hàm nhiều nhánh chuyển tất cả phiên bản cũ trực tiếp sang V3.

## 5. Kiểm thử khả năng đọc dữ liệu cũ

Kiểm thử cần dựa trên **fixture dữ liệu thật ở dạng lưu trữ**, đã được ẩn danh khi cần, và kiểm tra cả kết quả đọc lẫn trường hợp bị từ chối. Đừng chỉ dùng object do phiên bản mới tự tạo vì như vậy không chứng minh được khả năng đọc dữ liệu do phiên bản cũ ghi.

Ví dụ JUnit 5 dùng chính JSON V1:

~~~java
import org.junit.jupiter.api.Test;
import java.time.Instant;

import static org.junit.jupiter.api.Assertions.*;

class VersionedOrderCodecTest {
    private final VersionedOrderCodec codec = new VersionedOrderCodec();

    @Test
    void newReaderCanReadVersion1WithoutVersionField() throws Exception {
        String oldRecord = """
            {
              "orderId": "ORD-41",
              "customerName": "Hà",
              "totalCents": 129900,
              "createdAtMillis": 1700000000123,
              "status": "PAID"
            }
            """;

        VersionedOrderCodec.OrderV2 order = codec.decode(oldRecord);

        assertEquals(2, order.schemaVersion());
        assertEquals("ORD-41", order.orderId());
        assertEquals("Hà", order.customer().displayName());
        assertEquals(129900L, order.total().minorUnits());
        assertEquals("USD", order.total().currency());
        assertEquals(
                Instant.parse("2023-11-14T22:13:20.123Z"),
                order.createdAt());
        assertEquals("PAID", order.status());
    }

    @Test
    void unknownFutureVersionIsRejected() {
        String unexpected = """
            {"schemaVersion":3,"orderId":"ORD-41"}
            """;
        assertThrows(IllegalArgumentException.class,
                () -> codec.decode(unexpected));
    }

    @Test
    void malformedLegacyRecordIsNotSilentlyDefaulted() {
        String invalid = """
            {"orderId":"ORD-41","customerName":"Hà","status":"PAID"}
            """;
        assertThrows(IllegalArgumentException.class,
                () -> codec.decode(invalid));
    }

    @Test
    void newRecordsAreWrittenAsVersion2() throws Exception {
        var current = new VersionedOrderCodec.OrderV2(
                2, "ORD-41",
                new VersionedOrderCodec.Customer("Hà"),
                new VersionedOrderCodec.Total(129900L, "USD"),
                Instant.parse("2023-11-14T22:13:20.123Z"),
                "PAID");

        String stored = codec.encode(current);
        assertEquals(current, codec.decode(stored));
        assertTrue(stored.contains("\"schemaVersion\":2"));
    }
}
~~~

Ví dụ này kiểm thử **codec JSON**, chưa kiểm tra truy cập database. Ở bước integration, đưa fixture V1 nguyên bản vào MongoDB, Redis, Cassandra hoặc Neo4j theo hợp đồng lưu trữ tương ứng, rồi đọc qua repository Java thật. Test phải xác nhận các yếu tố mapping/cấu trúc mà database có thể thay đổi: kiểu \`long\`, timestamp, trường null/missing, nested object, TTL và index/query behavior.

### Ma trận kiểm thử tối thiểu

| Nhóm ca | Dữ liệu đầu vào | Kỳ vọng |
| --- | --- | --- |
| Legacy không có \`schemaVersion\` | Đúng cấu trúc V1 | Đọc thành DTO V2, không ghi ngược ngoài ý muốn |
| V1 có \`schemaVersion: 1\` | Kiểu hợp lệ | Upcast theo đúng quy tắc |
| V2 hiện hành | Đủ trường V2 | Đọc không làm biến đổi giá trị |
| V1 thiếu trường tiền | Thiếu \`totalCents\` | Từ chối hoặc đưa vào hàng xử lý dữ liệu lỗi; không thay bằng 0 |
| Trường \`null\` so với missing | \`customerName: null\` và thiếu \`customerName\` | Phân biệt theo hợp đồng; không tự thay chuỗi rỗng |
| Kiểu số bị đổi | \`totalCents: 1299.5\` hoặc string | Từ chối nếu hợp đồng yêu cầu integer 64 bit |
| Time và timezone | Epoch milliseconds, giá trị trước 1970 | \`Instant\` đúng thời điểm, không dựa timezone máy |
| Enum lạ | \`status: "REFUNDED"\` | Có chính sách hỗ trợ hoặc lỗi rõ; không mặc định thành \`NEW\` |
| Phiên bản tương lai | \`schemaVersion: 3\` | Không giải nghĩa sai thành V2 |
| Dữ liệu nested | \`customer\` đúng/sai kiểu | Đọc đúng hoặc validation fail |
| Ghi và đọc lại | V2 writer → V2 reader | Bảo toàn giá trị, kiểu, đơn vị, precision |
| Cuốn chiếu nâng cấp | Old writer + new reader, new writer + old reader | Hai trường hợp được kiểm thử theo kế hoạch rollout |

Đặc biệt cần kiểm thử **writer cũ khi tiếp tục cập nhật dữ liệu đã được writer mới ghi**. Nếu writer cũ deserialize một document V2, bỏ các trường lạ rồi ghi thay thế toàn bộ, dữ liệu mới có thể bị mất ngay cả khi ứng dụng cũ không ném lỗi. Bài test nên mô phỏng chính xác operation update/replace mà repository sử dụng.

## 6. Triển khai cuốn chiếu: mở rộng trước, thu gọn sau

Thay schema trong một lần deploy rất dễ gây lỗi khi các instance chưa nâng cấp đồng thời. Chiến lược **expand–migrate–contract** thường an toàn hơn:

~~~text
Giai đoạn A  V1 storage; Reader V1, Writer V1
      |
      v
Giai đoạn B  Reader mới đọc V1 + V2;
             writer vẫn phát V1 khi còn consumer cũ
      |
      v
Giai đoạn C  Đảm bảo không còn reader chỉ đọc V1;
             đổi writer sang V2 sau khi kiểm chứng
      |
      v
Giai đoạn D  Backfill V1 -> V2 có kiểm soát,
             mọi reader vẫn hỗ trợ V1 và V2
      |
      v
Giai đoạn E  Kiểm tra hết dữ liệu/consumer V1,
             thu gọn logic legacy theo chính sách
~~~

Các giai đoạn có thể cần điều chỉnh khi nguồn dữ liệu lớn, đồng bộ đa vùng, hoặc consumer đọc theo lịch. Điểm quan trọng là **khả năng đọc định dạng mới của tất cả thành phần liên quan phải sẵn sàng trước khi writer bắt đầu ghi định dạng mới**.

### Backfill có thể chạy lại an toàn

Một chương trình backfill tốt có các đặc tính:

1. **Idempotent:** chạy lại không làm nhân đôi bản ghi hoặc biến đổi sai dữ liệu đã nâng cấp.
2. **Có điều kiện cạnh tranh:** kiểm tra schemaVersion hoặc revision trước khi ghi; không ghi đè dữ liệu vừa được một request khác sửa.
3. **Theo từng lô:** giới hạn số bản ghi/giây, có checkpoint và tiếp tục sau lỗi; tôn trọng tải production.
4. **Ghi nhận thất bại:** có danh sách record lỗi, nguyên nhân, retry có giới hạn và cách xử lý thủ công.
5. **Không phụ thuộc vào thứ tự mơ hồ:** có cursor/trang theo khóa ổn định; tránh bỏ sót dữ liệu khi tài liệu được thêm/xóa giữa lúc quét.
6. **Có đo lường:** số bản ghi V1/V2, số chuyển đổi thành công, xung đột ghi, lỗi validation, p95/CPU/IO của DB.
7. **Bảo toàn tính đúng:** kiểm tra số lượng, tổng giá trị, quan hệ tham chiếu và đọc mẫu trước/sau.

Đặc biệt, nếu backfill đọc \`revision=7\` rồi một API cập nhật đơn hàng sang \`revision=8\`, việc ghi lại snapshot cũ dù đã đổi schemaVersion có thể làm mất cập nhật mới. Nên dùng optimistic concurrency control hoặc thao tác cập nhật nguyên tử có điều kiện; khi gặp xung đột, đọc lại và quyết định retry đúng chính sách.

### Rollback khi writer đã bắt đầu ghi V2

Rollback code khác với rollback dữ liệu. Nếu V1 code không đọc được V2 và dữ liệu V2 đã xuất hiện, chỉ đưa ứng dụng về bản V1 có thể làm sự cố nặng hơn. Phải có một trong các phương án đã được kiểm thử:

- Giữ bản ứng dụng **cũ gần nhất nhưng có reader V2** làm mốc rollback.
- Tạm ngừng writer V2, giữ app có khả năng đọc cả hai phiên bản, sửa lỗi rồi triển khai lại.
- Dùng downcast V2 → V1 **chỉ khi không mất thông tin** và đã định nghĩa rõ cách xử lý trường mới; không tự động ép phiên bản chỉ để rollback.
- Có backup/restore phù hợp nếu thay đổi có nguy cơ làm hỏng dữ liệu; không dùng backup thay cho kế hoạch rollback logic tùy tiện.

Trong mọi giai đoạn, phân biệt lỗi codec, lỗi thiếu dữ liệu, lỗi consistency/replica lag và lỗi viết đè do cạnh tranh. Những nguyên nhân này cần cách sửa khác nhau.

## 7. Quy tắc thực tế theo từng hệ NoSQL

### 7.1. MongoDB: document có thể chứa nhiều schema version

MongoDB cho phép document cùng collection có cấu trúc khác nhau. Đây là lợi thế khi nâng cấp cuốn chiếu, nhưng cũng có nghĩa **schema mới không làm dữ liệu cũ tự thay đổi**.

Khuyến nghị:

- Dùng trường \`schemaVersion\` trong document hoặc quy ước tương đương; xác định rõ với các document chưa có version.
- Trong Java, sử dụng codec/mapper hoặc lớp adapter để đọc \`Document\`/BSON cũ thành domain object hiện tại; kiểm tra \`Decimal128\`, \`Date\`, \`int64\`, \`null\` và missing.
- Khi chuyển trường \`customerName\` thành \`customer.displayName\`, bảo đảm index/query cũng được chuyển đổi có kiểm soát. Nếu query mới chỉ lọc trên \`customer.displayName\`, document V1 có thể bị bỏ sót dù reader vẫn đọc được khi truy vấn theo \`_id\`.
- Khi backfill, dùng cập nhật có điều kiện trên \`_id\` và revision/schemaVersion, batch theo tải; tránh \`replaceOne\` bằng object không bảo toàn các trường chưa biết.
- Chỉ siết schema validation khi dữ liệu cũ và mọi writer liên quan đã đáp ứng, hoặc dùng quy tắc cho phép giai đoạn chuyển tiếp một cách có chủ đích.

Ví dụ filter tìm các document V1 chưa có phiên bản:

~~~javascript
// Chạy trên tập dữ liệu test hoặc với quyền đọc phù hợp.
db.orders.find({
  schemaVersion: { $exists: false },
  customerName: { $type: "string" }
}).limit(20);
~~~

Trước khi backfill trong production, cần kiểm tra thêm các field bắt buộc và kiểu của chúng. Việc chọn document chỉ bởi \`$exists: false\` không đủ để phân biệt legacy hợp lệ với dữ liệu bị hỏng.

Ví dụ cập nhật có điều kiện, chỉ áp dụng nếu đã đọc và xác nhận bản ghi V1, **không đồng thời cập nhật các trường này ngoài cơ chế kiểm soát revision**:

~~~java
// collection: MongoCollection<Document>; oldId và dữ liệu đã chuẩn hóa.
// revision=7 là giá trị lấy từ bản ghi khi đọc.
var filter = Filters.and(
        Filters.eq("_id", oldId),
        Filters.exists("schemaVersion", false),
        Filters.eq("revision", 7));

var update = Updates.combine(
        Updates.set("schemaVersion", 2),
        Updates.set("customer", new Document("displayName", customerName)),
        Updates.set("total", new Document("minorUnits", cents)
                .append("currency", "USD")),
        Updates.set("createdAt",
                Instant.ofEpochMilli(createdAtMillis).toString()),
        Updates.unset("customerName"),
        Updates.unset("totalCents"),
        Updates.unset("createdAtMillis"),
        Updates.inc("revision", 1));

var result = collection.updateOne(filter, update);
if (result.getMatchedCount() != 1) {
    // Document đã đổi/không còn phù hợp: đọc lại, xác minh hoặc retry.
}
~~~

Đây là đoạn code minh họa phần cập nhật; các biến, imports, vòng đời repository và logic xử lý xung đột phải được triển khai trong bài integration thực tế. Bộ dữ liệu **có revision** như ví dụ mới dùng được filter trên; nếu dữ liệu legacy chưa có revision, cần cơ chế CAS/transaction phù hợp khác thay vì tự giả định revision=7. Bộ ví dụ chọn \`createdAt\` là ISO string; khi dự án chọn BSON Date, adapter và migration phải lưu theo đúng hợp đồng đó.

### 7.2. Redis: value versioning, TTL và thao tác ghi nguyên tử

Với Redis key-value, ứng dụng thường serialize toàn bộ value thành JSON hoặc binary format. Khi cấu trúc value đổi, redis key vẫn có thể tồn tại với payload V1. Các vấn đề quan trọng:

- **Mọi reader của cache** phải xử lý payload cũ hoặc chủ động invalidate và nạp lại từ nguồn dữ liệu gốc nếu dữ liệu cache tái tạo được.
- Khi không còn khả năng đọc V1, nếu Redis chứa **dữ liệu nghiệp vụ duy nhất** thì xóa key để “sửa lỗi” có thể làm mất dữ liệu; cần quy trình migration/backup đúng nghĩa.
- Nếu ghi lại value đã nâng cấp, phải bảo toàn TTL theo hợp đồng. Một lệnh \`SET\` mặc định có thể thay đổi/xóa thời gian hết hạn cũ tùy cách dùng.
- Không thực hiện đơn giản \`GET → sửa payload → SET\` trong môi trường nhiều writer nếu có khả năng ghi đè cập nhật mới; cân nhắc WATCH/MULTI hoặc Lua/CAS theo mô hình truy cập thực tế.
- Nếu có Redis Hash, phải versioning theo hash fields hoặc key prefix hợp đồng, không giả định mọi giá trị là JSON object.

Các chiến lược được cân nhắc: giữ key cũ và reader đa phiên bản, dùng prefix mới \`order:v2:<id>\` có thời gian chuyển đổi rõ ràng, hoặc invalidate cache nếu đã có nguồn sự thật. Khi dùng key prefix mới, phải quyết định hành vi dual-read, dual-write và dọn dữ liệu cũ; không coi hai namespace là đồng nhất tự động.

### 7.3. Cassandra: schema CQL và tiến hóa của nội dung hàng

Cassandra có CQL schema cho column, UDT và collection nên việc bổ sung field khác với document JSON:

- Có thể thêm cột bằng thay đổi schema có kiểm soát, nhưng **dữ liệu cũ không tự có giá trị cho cột mới**; driver đọc giá trị null nếu chưa được ghi.
- Với UDT hoặc codec riêng, bổ sung field cần kiểm thử cả codec cũ/mới, giá trị thiếu và khả năng đọc trong giai đoạn schema propagation.
- Phân biệt **cột null** với **UNSET trong UPDATE**: UNSET có nghĩa không sửa cột, trong khi đặt null có thể tạo tombstone/xóa giá trị; không coi hai hành vi là tương đương.
- Backfill theo partition phải giới hạn tốc độ, lưu checkpoint, tránh tạo nhiều tombstone hoặc gây compaction pressure. Hạn chế dùng full table scan không kiểm soát trên cụm đang phục vụ.
- Khi ghi lại cột có TTL, kiểm tra TTL và độ mới thực tế; một phép rewrite có thể vô tình thay đổi thời gian sống.

Ví dụ thêm cột phiên bản cho một bảng đã tồn tại:

~~~sql
ALTER TABLE orders ADD schema_version int;
~~~

Sau khi thêm cột, những hàng cũ đọc được \`schema_version = null\` cho đến khi backfill hoặc writer cập nhật. Reader Java chỉ nên diễn giải null là phiên bản legacy nếu schema trước đây **thực sự chưa có cột** và có quy tắc xác minh dữ liệu cũ. Một số hệ cần optimistic concurrency qua lightweight transaction (\`IF ...\`), nhưng LWT có chi phí và không phải mặc định cho mọi backfill; thiết kế theo mức cạnh tranh và SLO.

### 7.4. Neo4j: property version và tiến hóa graph

Neo4j thường lưu dữ liệu trong node, relationship và property. Nâng version có thể là thêm property trên node, hoặc thay **mô hình graph**: thay chuỗi địa chỉ bằng node \`:Address\` liên kết \`[:HAS_ADDRESS]\`.

- Gắn \`schemaVersion\` trên node gốc khi hợp đồng của node thay đổi; nếu cần, dùng version riêng cho kiểu relationship/graph projection.
- Dữ liệu cũ thiếu property có thể được xử lý bằng \`coalesce\` **chỉ khi default đúng nghiệp vụ**. Không biến mọi missing thành giá trị giả tạo.
- Khi mở rộng graph, trong thời gian chuyển tiếp có thể cùng tồn tại property legacy và relationship mới. Reader cần hiểu cả hai và ưu tiên nguồn đã xác định.
- Backfill dùng transaction từng lô, kiểm tra unique constraint và tính idempotent để không tạo trùng node/relationship qua retry.
- Khi thu gọn dữ liệu cũ, chỉ xóa property/relationship legacy sau khi mọi consumer và truy vấn liên quan đã chuyển đổi.

Ví dụ kiểm tra node chưa có version:

~~~cypher
MATCH (o:Order)
WHERE o.schemaVersion IS NULL
RETURN o.orderId AS orderId, o.customerName AS customerName
LIMIT 20;
~~~

\`IS NULL\` trong Neo4j cũng đúng với property không tồn tại, không tự cho biết node chưa có version là legacy hợp lệ hay bị thiếu dữ liệu do lỗi. Khi chuyển thành quan hệ, cần xác nhận không tạo trùng \`:Customer\` hoặc \`:Address\` và rằng truy vấn Java không bị nhân bản kết quả do nhiều đường đi trong graph.

## 8. Bảo đảm dữ liệu đúng khi chuyển đổi ở quy mô lớn

Một kế hoạch migration cần đủ thông tin để kiểm chứng **không mất dữ liệu, không biến đổi sai ngữ nghĩa, không làm quá tải hệ thống**.

### 8.1. Trước khi chuyển đổi

- Thống kê số lượng V1/V2 và các dạng bất thường theo nguồn dữ liệu, collection/table/nhóm key.
- Kiểm tra mẫu bản ghi thực tế: kiểu số, timezone, trường null/missing, list/nested object, enum chưa biết.
- Xác định business invariants: số tiền không âm, order ID duy nhất, thời gian có ý nghĩa, quan hệ giữa đơn hàng và khách hàng.
- Định nghĩa mapping một chiều và trường hợp **không thể suy ra dữ liệu mới**. Các trường hợp đó cần phương án làm giàu dữ liệu hoặc xử lý thủ công, không đoán mặc định.
- Kiểm tra backup/recovery point có thể khôi phục, rollback và các consumer gián tiếp trước khi chạy chuyển đổi.
- Ước lượng thời gian quét, CPU, memory, I/O, ảnh hưởng index và lượng retry; chạy trên dữ liệu thử nghiệm có quy mô đại diện.

### 8.2. Trong khi chuyển đổi

~~~text
Quét bản ghi theo lô với checkpoint
           |
           v
Nhận diện schemaVersion + kiểm tra dữ liệu gốc
           |
           +-- Không hợp lệ --> Log có kiểm soát + quarantine
           |
           v
Upcast V1 -> V2 trong bộ nhớ
           |
           v
Validation hợp đồng V2
           |
           v
Ghi cập nhật có điều kiện (schemaVersion/revision)
           |
           +-- Xung đột --> Đọc lại, đánh giá rồi retry có giới hạn
           |
           v
Đo thành công, checkpoint, kiểm tra mẫu dữ liệu
~~~

Để đo tiến độ, nên có các chỉ số: bản ghi legacy còn lại, tốc độ chuyển đổi/s, tỷ lệ lỗi validation, xung đột ghi/s, số retry, latency của các operation sản xuất và CPU/I/O/compaction/replication lag của database. Nếu tỷ lệ lỗi hoặc p99 tăng quá ngưỡng cho phép, giảm tốc hoặc dừng backfill theo runbook.

### 8.3. Sau khi chuyển đổi

Kiểm chứng không nên chỉ dựa vào “job đã chạy xong”:

| Phép đối soát | Kết quả mong đợi |
| --- | --- |
| Số bản ghi | Không thiếu hoặc nhân bản ngoài những thay đổi hợp lệ đang diễn ra |
| Phân bố schemaVersion | Bản ghi V1 còn lại bằng 0 hoặc có danh sách ngoại lệ được phê duyệt |
| Tổng số tiền/đơn hàng | Bất biến theo tập dữ liệu/phiên bản snapshot dùng để so sánh |
| Ngày giờ | Bảo toàn UTC instant và precision đã cam kết |
| Nested data | Đủ trường, quan hệ và độ lớn collection đúng yêu cầu |
| Query/index | Các bộ lọc/truy vấn Java nhìn thấy cả bản ghi cũ đã nâng cấp |
| Consumer gián tiếp | CDC, cache, search index, analytics, graph projection được đồng bộ/đối soát |
| Retry/timeout | Không tăng lỗi xử lý record hoặc gây ảnh hưởng lâu dài tới SLO |

Với dữ liệu đang liên tục thay đổi, các phép đếm/đối chiếu phải gắn cùng mốc logic hoặc watermark, nếu không sự khác nhau có thể chỉ do giao dịch mới phát sinh. Một phép chuyển đổi dữ liệu có thể **đúng về schema** nhưng **sai về nghiệp vụ** nếu đơn vị tiền, timezone, trạng thái enum hoặc quan hệ thay đổi ngữ nghĩa.

## 9. Khả năng đọc dữ liệu cũ trong ứng dụng Java nhiều kho

Một dịch vụ thực tế có thể lưu đơn hàng gốc trong MongoDB, cache ở Redis, log sự kiện trong Cassandra và graph khách hàng–đơn hàng trong Neo4j. Tiến hóa cấu trúc không diễn ra đồng thời ở bốn kho.

~~~text
MongoDB (source of truth)    : Order V1 + V2
             |
             +----> Redis cache           : payload V1 hoặc V2, TTL riêng
             |
             +----> Cassandra event log   : event format V1/V2, immutable
             |
             +----> Neo4j projection      : node/relationship model V1/V2
~~~

Phân biệt rõ:

- **Đối tượng gốc:** data model và schemaVersion ở nguồn sự thật.
- **Cache:** có thể được dựng lại nếu nguồn gốc đầy đủ; cần invalidate hoặc reader đa phiên bản trong thời gian chuyển tiếp.
- **Event log:** sự kiện đã ghi thường được giữ bất biến; consumer cần upcast event cũ hoặc xử lý theo eventVersion riêng. Không viết lại toàn bộ sự kiện đã phát tán nếu không có thiết kế chuyển đổi và đối soát.
- **Projection/graph:** có thể được tái tạo từ nguồn/sự kiện khi có độ phủ và thứ tự đầy đủ; cần watermark và idempotency để tránh tạo quan hệ trùng.

Ví dụ, MongoDB đã lên Order V2 nhưng Redis còn chứa JSON V1. Nếu Java đọc cache qua \`OrderV2\` trực tiếp thì lỗi có thể chỉ xảy ra ở cache hit, còn cache miss từ MongoDB lại chạy bình thường. Tương tự, một consumer Cassandra đọc sự kiện V1 có thể lỗi sau khi restart dù ứng dụng chính đã được nâng cấp lâu trước đó. Do vậy, hãy thu thập **danh sách mọi đường đọc và mọi consumer**, không chỉ repository chính.

### Quan sát vận hành và xử lý dữ liệu không tương thích

Đội vận hành cần theo dõi các tín hiệu sau:

- Số lần reader gặp mỗi schemaVersion theo engine và operation.
- Số lần legacy upcast thành công và thất bại, phân loại nguyên nhân có giá trị hữu hạn.
- Số record future/unknown version và số record đưa vào quarantine.
- Tỷ lệ backfill và số legacy records còn lại theo batch/checkpoint.
- Lỗi deserialize theo phiên bản driver/ứng dụng sau deploy.
- Tỷ lệ cache V1/V2 còn tồn tại, TTL và số lần fallback sang nguồn dữ liệu gốc.

Metric nên dùng nhãn ít cardinality như \`engine\`, \`operation\`, \`schema_version\`, \`result\` (từ tập giá trị hữu hạn); không gắn order ID, raw JSON, tên khách hàng hoặc key nhạy cảm vào metric. Trace/log mẫu có thể mang correlation ID đã kiểm soát để điều tra.

Khi gặp phiên bản không hỗ trợ, ưu tiên một **lỗi tường minh, không làm thay đổi dữ liệu** và lưu đủ thông tin điều tra. “Thử đọc đại theo phiên bản mới nhất” có thể biến dữ liệu sai thành object hợp lệ giả.

## 10. Bài thực hành: nâng Order V1 lên V2 không làm hỏng dữ liệu cũ

**Bối cảnh:** Java API quản lý đơn hàng đã chạy lâu với MongoDB; Redis cache một phần đơn hàng. Yêu cầu mới thêm object khách hàng và đơn vị tiền tệ, ứng dụng có các instance được triển khai cuốn chiếu. Trong MongoDB còn nhiều document V1 chưa có \`schemaVersion\`; một số Redis key còn payload V1.

### Yêu cầu thực hiện

1. **Lập hợp đồng V1/V2:** mô tả mọi field, kiểu, null/missing, tiền tệ, timezone, enum và điều kiện version hợp lệ. Ghi rõ trường nào không thể suy ra từ V1.
2. **Viết reader V1/V2:** triển khai upcaster kiểm tra nghiêm ngặt như ví dụ Jackson; bảo đảm \`decode(V1)\` thành DTO V2 đúng giá trị và \`decode(V2)\` không làm mất thông tin.
3. **Tạo dữ liệu kiểm thử:** thêm document V1/V2 vào MongoDB thật qua Testcontainers hoặc môi trường kiểm thử; thêm JSON V1/V2 tương ứng vào Redis. Dùng một fixture có Unicode, tổng tiền lớn hơn phạm vi an toàn của double và timestamp trước epoch.
4. **Thử cuốn chiếu:** trước khi bật writer V2, triển khai reader mới và xác nhận API vẫn đọc mọi bản V1. Sau khi mọi consumer đã tương thích, bật writer V2 và xác nhận không còn code cũ đọc nhầm.
5. **Backfill có điều kiện:** chuyển từng lô, gắn checkpoint, sử dụng revision/CAS để tránh ghi đè cập nhật đồng thời; có cơ chế retry xung đột và báo record lỗi.
6. **Đối soát:** so count, tổng tiền theo cùng watermark, các trường nested, thời gian, status và số record V1 còn lại; xác minh cache không phát dữ liệu lỗi sau khi writer đổi.
7. **Thử rollback:** mô phỏng lỗi ở writer mới và thực hiện phương án quay lại **phiên bản còn khả năng đọc V2**; kiểm tra dữ liệu đã ghi V2 vẫn đọc được.
8. **Thu dọn legacy:** chỉ loại bỏ mã V1 và field cũ sau khi thống kê không còn nguồn ghi V1, không còn reader cũ, không còn dữ liệu V1 cần xử lý và các consumer/khối dữ liệu lưu giữ đã được kiểm chứng.

### Mẫu biên bản kết quả

| Hạng mục | Kết quả đạt | Trường hợp phải xử lý |
| --- | --- | --- |
| Đọc V1 chưa có version | Reader mới trả DTO V2 đúng | Record thiếu trường bắt buộc bị từ chối |
| Đọc V2 | Giữ nguyên tiền, thời gian, nested object | V3 tương lai bị từ chối có kiểm soát |
| Ghi V2 | \`schemaVersion: 2\`, schema đúng | Writer cũ không được ghi đè V2 |
| Migration | Không mất dữ liệu, không trùng, idempotent | Revision conflict được xử lý |
| Tải production | Latency/error trong SLO | Backfill được giới hạn khi DB quá tải |
| Redis cache | Key V1 được đọc hoặc được tái tạo có chủ đích | TTL/race được kiểm soát |
| Đối soát | Count, tổng tiền, status, quan hệ khớp | Record bất thường được thống kê riêng |
| Rollback | Phiên bản fallback đọc được V1/V2 | Không chạy bản chỉ đọc V1 khi đã phát V2 |

Các tiêu chí trên là yêu cầu bài thực hành; số lượng và ngưỡng cụ thể phải được chọn theo dữ liệu và SLO của môi trường đang kiểm thử.

### Câu hỏi tự kiểm tra

1. Khác nhau thế nào giữa \`schemaVersion\`, \`revision\`, phiên bản ứng dụng và phiên bản event?
2. Vì sao reader mới đọc được V1 chưa có nghĩa old reader đọc được V2?
3. Vì sao “thêm trường mới” đôi khi vẫn phá tương thích với consumer cũ?
4. Làm sao xác định một document thiếu version là V1 hợp lệ thay vì document bị hỏng?
5. Vì sao migration không được mặc định tiền tệ theo vị trí người dùng nếu dữ liệu cũ không lưu currency?
6. Khi triển khai cuốn chiếu, vì sao nên nâng reader trước khi writer phát cấu trúc mới?
7. Một backfill không dùng revision/CAS có thể làm mất cập nhật đồng thời như thế nào?
8. Khi Redis cache còn V1 nhưng MongoDB đã có V2, bạn thiết kế fallback và TTL ra sao?
9. Vì sao \`schema_version = null\` của Cassandra và \`schemaVersion IS NULL\` của Neo4j chưa đủ chứng minh một bản ghi legacy hợp lệ?
10. Khi nào mới có thể bỏ logic đọc dữ liệu V1 mà không gây lỗi về sau?

Một kế hoạch tiến hóa dữ liệu tốt luôn bắt đầu bằng **hợp đồng và ma trận tương thích**, tiếp đến là **reader chấp nhận dữ liệu cũ**, **writer chuyển đổi đúng thời điểm**, **backfill có kiểm soát** và **đối soát theo bằng chứng**. Với MongoDB, Redis, Cassandra và Neo4j, các cơ chế lưu trữ khác nhau nhưng mục tiêu chung là dữ liệu đã ghi từ phiên bản trước tiếp tục được giải nghĩa chính xác, kể cả khi hệ thống Java đang nâng cấp hoặc phải rollback.
