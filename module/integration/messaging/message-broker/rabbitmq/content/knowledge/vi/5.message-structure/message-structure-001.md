# Body dạng byte và trách nhiệm mã hóa, giải mã của ứng dụng

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao **message body trong RabbitMQ là dữ liệu dạng byte** và broker không tự hiểu một mảng byte là JSON, văn bản, ảnh hay đối tượng Java.
- Phân biệt **body**, **message properties**, **headers**, **exchange**, **routing key** và **binding**.
- Thực hiện quy trình **serialize → encode → publish → consume → decode → deserialize** nhất quán giữa publisher và consumer.
- Chọn charset rõ ràng, thường là UTF-8; sử dụng `contentType`, `contentEncoding`, `schemaVersion` và `messageId` để mô tả hợp đồng thông điệp.
- Viết ví dụ Java Client và Spring AMQP gửi, nhận JSON dưới dạng `byte[]`; nhận biết lỗi giải mã, schema và an toàn dữ liệu.

## 1. RabbitMQ vận chuyển byte, còn ứng dụng quyết định ý nghĩa

Giả sử Order Service muốn thông báo một đơn hàng đã được tạo. Trong mã Java, sự kiện có thể là đối tượng:

```java
record OrderCreated(
        String eventId,
        String orderId,
        int schemaVersion,
        long totalVnd
) {}
```

RabbitMQ không nhận trực tiếp “ý nghĩa” của một đối tượng Java. Ứng dụng cần biến đối tượng thành một **dãy byte**, chẳng hạn JSON mã hóa UTF-8:

```json
{
  "eventId": "evt-101",
  "orderId": "ord-1001",
  "schemaVersion": 1,
  "totalVnd": 125000
}
```

Publisher gửi dãy byte cùng các thuộc tính thông điệp. RabbitMQ dựa vào **topology và metadata định tuyến** để đưa thông điệp đến queue; consumer nhận `byte[]` và tự giải mã theo **hợp đồng dữ liệu đã thỏa thuận**.

```mermaid
flowchart LR
    A["OrderCreated (Java object)"] --> B["Serialize thành JSON"]
    B --> C["Encode JSON thành byte[] UTF-8"]
    C --> D["AMQP publish + properties + routing key"]
    D --> E{"Exchange / bindings"}
    E --> F[("Queue")]
    F --> G["Consumer nhận byte[]"]
    G --> H["Decode + parse JSON"]
    H --> I["OrderCreated / DTO"]
    I --> J["Xử lý nghiệp vụ"]
```

**Nguyên tắc quan trọng:** RabbitMQ không tự parse JSON để hiểu `orderId`, không tự biến `byte[]` thành DTO của ứng dụng và không tự bảo đảm hai dịch vụ đang dùng cùng phiên bản schema. Phần đó thuộc về **publisher và consumer**, hoặc thư viện chuyển đổi dữ liệu mà ứng dụng cấu hình.

### 1.1. Một thông điệp có những phần nào?

Đối với AMQP 0-9-1, có thể tư duy thông điệp trong ứng dụng thành:

| Phần | Ví dụ | Vai trò |
|---|---|---|
| **Body** | Mảng byte mã hóa chuỗi JSON | Nội dung thực tế cần truyền |
| **Properties** | `contentType=application/json`, `contentEncoding=utf-8`, `messageId=evt-101` | Metadata mô tả payload và cách xử lý |
| **Headers** | `schemaVersion=1`, `tenantId=lab` | Metadata bổ sung theo hợp đồng ứng dụng |
| **Exchange** | `orders.events` | Đích publish trên broker; exchange xét quy tắc định tuyến |
| **Routing key** | `order.created` | Chuỗi định tuyến khi publisher publish |
| **Binding** | Exchange `orders.events` → queue `billing.orders` với key `order.created` | Quy tắc nối exchange với queue |

Exchange và routing key là tham số của thao tác publish, **không phải trường được nhúng tự động vào JSON body**. Một số thuộc tính có thể được consumer nhìn thấy qua envelope và properties khi nhận thông điệp.

Một **direct/topic exchange** thường xét routing key và binding; **headers exchange** xét các header phù hợp cấu hình. Những kiểu exchange này **không phải bộ lọc nội dung JSON body**. Nếu hệ thống muốn định tuyến theo loại sự kiện, hãy thể hiện loại sự kiện qua routing key/header và quy ước topology phù hợp, thay vì mong broker tự đọc `body.eventType`.

## 2. `byte[]` là gì? Cùng byte có thể mang nhiều ý nghĩa

`byte[]` là dãy byte, không mang thông tin tự chứng minh rằng nó là UTF-8, UTF-16, JSON, ảnh PNG, Protobuf hay dữ liệu đã nén.

Ví dụ chuỗi `Xin chào` khi mã hóa UTF-8 có những byte ở dạng hex:

```text
Chuỗi Unicode : Xin chào
UTF-8 (hex)  : 58 69 6E 20 63 68 C3 A0 6F
Giải mã UTF-8: Xin chào
```

Hai byte `C3 A0` cùng nhau biểu diễn ký tự `à` trong UTF-8. Nếu phía nhận giải mã bằng charset không phù hợp, nội dung có thể xuất hiện dạng lỗi dấu tiếng Việt (*mojibake*).

Trong Java:

```java
import java.nio.charset.StandardCharsets;

String text = "Xin chào";
byte[] body = text.getBytes(StandardCharsets.UTF_8);  // Encode
String decoded = new String(body, StandardCharsets.UTF_8); // Decode

System.out.println(decoded); // Xin chào
```

**Luôn chọn charset rõ ràng khi gửi và nhận văn bản.** Tránh viết `text.getBytes()` hoặc `new String(body)` rồi phụ thuộc vào charset mặc định của runtime/máy chủ. Đó là nguyên nhân phổ biến khiến dữ liệu tiếng Việt bị lỗi khi chạy trên các môi trường khác nhau.

### 2.1. Byte của JSON vẫn chỉ là byte

Body có thể là chuỗi JSON:

```json
{"eventType":"order.created","orderId":"ord-1001"}
```

Nhưng RabbitMQ không có lý do gì để hiểu `eventType` hoặc `orderId` trong đoạn byte đó. Nếu publisher gửi một hình ảnh, một file PDF hoặc bản ghi Protobuf thì RabbitMQ vẫn xử lý nó ở mức thông điệp; ứng dụng nhận phải biết định dạng và cách đọc.

| Payload muốn gửi | Bước tạo body | Cách consumer diễn giải |
|---|---|---|
| Văn bản thuần | Chuỗi → byte UTF-8 | Byte → chuỗi UTF-8 |
| JSON | Object → JSON → byte UTF-8 | Byte → parse JSON → DTO |
| Protobuf | Message → protobuf binary | Protobuf parser với đúng schema |
| Avro binary | Record → binary theo schema/codec | Avro decoder với schema phù hợp |
| Ảnh hoặc tệp nhị phân | Đọc byte của tệp | Dựa vào media type và bộ xử lý đúng định dạng |
| Dữ liệu nén | Serialize → compress | Decompress → deserialize đúng thứ tự |

Không có một kiểu mã hóa/giải mã nào phù hợp mọi payload. Nếu tích hợp nhiều ngôn ngữ, JSON UTF-8 thường dễ quan sát và tương thích; với workload cần tối ưu kích thước/hiệu năng, có thể cân nhắc Protobuf/Avro, đổi lại phải quản lý schema và bộ codec nghiêm ngặt hơn.

### 2.2. Tại sao không gửi trực tiếp đối tượng Java?

Một đối tượng Java trong bộ nhớ có tham chiếu, kiểu runtime và cấu trúc riêng của JVM. RabbitMQ không thể giữ nguyên đối tượng trong RAM rồi chuyển sang JVM khác. Một thư viện có thể **serialize** đối tượng giúp bạn, nhưng thực chất vẫn tạo ra byte.

Tránh dựa vào **Java native serialization** (`ObjectOutputStream`/`ObjectInputStream`) như định dạng trao đổi giữa dịch vụ, đặc biệt với dữ liệu nhận từ nguồn không đáng tin cậy: nó phụ thuộc cấu trúc class, khó tương thích đa ngôn ngữ và có rủi ro bảo mật khi deserialize. Ưu tiên định dạng có hợp đồng rõ ràng, được kiểm tra schema và chỉ tạo ra những kiểu dữ liệu ứng dụng chủ động cho phép.

## 3. Properties và headers giúp consumer biết cách đọc body

AMQP 0-9-1 cung cấp metadata như `content_type`, `content_encoding`, `message_id`, `type`, `correlation_id`, `timestamp` và `headers`. Trong RabbitMQ Java Client, những tên này thường được truy cập qua `AMQP.BasicProperties` bằng các method như `getContentType()` và `getMessageId()`.

| Property / header | Giá trị gợi ý | Ý nghĩa ở tầng ứng dụng |
|---|---|---|
| `contentType` | `application/json` | Body được kỳ vọng là JSON |
| `contentEncoding` | `utf-8` | Quy ước charset khi body là văn bản |
| `messageId` | `evt-101` | Định danh để truy vết/kiểm soát xử lý trùng |
| `type` | `order.created` | Loại thông điệp hoặc sự kiện |
| `correlationId` | `req-907` | Liên kết message với một yêu cầu/luồng xử lý |
| `timestamp` | Thời điểm công bố | Metadata thời gian, cần quy định nguồn đồng hồ |
| `headers.schemaVersion` | `1` | Phiên bản schema người gửi sử dụng |
| `deliveryMode` | `2` | Yêu cầu chế độ persistent ở AMQP 0-9-1 |

**Không nhầm metadata với cơ chế tự động:** chỉ đặt `contentType=application/json` không khiến RabbitMQ kiểm chứng rằng body là JSON hợp lệ. `contentEncoding=utf-8` không khiến Java Client tự giải mã dữ liệu khi gọi `getBody()`. Các giá trị này là **chỉ dẫn/hợp đồng** để consumer hoặc framework chọn codec và kiểm tra thông điệp.

Một số hệ thống dùng `contentEncoding` để mô tả **nén** (chẳng hạn gzip) thay vì charset. Vì vậy phải thống nhất quy ước trong hợp đồng tích hợp: ví dụ `contentType=application/json; charset=utf-8` cho nội dung JSON, kèm header riêng `compression=gzip` khi body được nén. Publisher và consumer phải đồng ý chính xác cách mô tả định dạng; không nên suy luận mọi trường hợp đều theo một mặc định ngầm.

### 3.1. Khi nào nên đưa dữ liệu vào body, khi nào vào header?

**Body** nên chứa dữ liệu nghiệp vụ mà consumer cần xử lý, ví dụ `orderId`, `totalVnd`, trạng thái đơn hàng và dữ liệu phục vụ nghiệp vụ. **Properties/headers** nên chứa những dữ liệu hỗ trợ vận chuyển, giải mã hoặc định tuyến như định dạng, version, correlation ID, tracing và tenant.

Một số giá trị có thể xuất hiện ở cả body và metadata, ví dụ `eventId`. Nếu làm vậy cần có quy tắc đối chiếu rõ ràng để tránh tình trạng header nói một ID còn body nói ID khác. Broker không tự kiểm tra chúng đồng nhất.

Không đặt bí mật, access token hoặc thông tin nhạy cảm vào headers chỉ vì “headers là metadata”: headers cũng đi qua broker, client và hệ thống giám sát; chúng cần được bảo vệ, giới hạn quyền truy cập và tránh đưa vào log tùy tiện.

## 4. Quy trình mã hóa/giải mã nhất quán

Một hợp đồng điển hình cho sự kiện `order.created`:

```text
Exchange     : orders.events
Routing key  : order.created
Content-Type : application/json
Charset      : UTF-8
Event type   : order.created
Schema       : 1
Body         : JSON object
Required     : eventId, orderId, schemaVersion, totalVnd
```

Publisher thực hiện:

1. Tạo DTO/event có dữ liệu hợp lệ.
2. Serialize DTO theo **đúng schema** thành JSON.
3. Encode JSON thành byte UTF-8.
4. Đính kèm metadata (`contentType`, version, `messageId`) và publish vào exchange với routing key.
5. Khi cần bảo đảm ở mức publisher, chờ **publisher confirm**, xử lý publish thất bại hoặc thông điệp không định tuyến được.

Consumer thực hiện:

1. Nhận body `byte[]` và metadata.
2. Kiểm tra `contentType`, charset, version và giới hạn kích thước trước khi parse.
3. Decode/deserialize theo codec đã thỏa thuận.
4. Kiểm tra schema và ràng buộc nghiệp vụ; không tin mọi trường do publisher gửi.
5. Xử lý nghiệp vụ có khả năng chống trùng theo `eventId`/`messageId`.
6. **Ack sau khi xử lý thành công** theo chính sách consumer; nếu lỗi, phân loại retry, reject hoặc dead-letter.

### Cần xử lý thông điệp lỗi ở bước nào?

| Tình huống | Loại lỗi thường gặp | Hướng xử lý |
|---|---|---|
| `contentType` không được hỗ trợ | Sai hợp đồng/định dạng | Reject, ghi nhận để điều tra; không retry vô hạn |
| Byte không phải JSON hợp lệ | Lỗi deserialize | Reject và chuyển DLQ nếu có cấu hình |
| JSON hợp lệ nhưng thiếu `orderId` | Lỗi schema/validation | Reject hoặc xử lý theo chính sách tương thích |
| Schema version mới consumer chưa hiểu | Không tương thích phiên bản | Đưa vào nhánh xử lý phù hợp; cảnh báo triển khai |
| Database tạm thời mất kết nối | Lỗi hạ tầng tạm thời | Retry có giới hạn, có khoảng nghỉ |
| Consumer đã commit DB nhưng chưa ack | Có thể redelivery | Deduplicate/idempotent xử lý theo event ID |

**Lưu ý:** `basicReject(requeue=false)` không tự tạo dead-letter queue. Message chỉ được đưa sang dead-letter exchange nếu queue có chính sách DLX phù hợp; nếu không, nó có thể bị loại bỏ. Đối với dữ liệu nghiệp vụ quan trọng, phải thiết kế đường xử lý lỗi trước khi chọn reject.

## 5. Ví dụ hoàn chỉnh với RabbitMQ Java Client và JSON

Ví dụ dành cho Java 17+ sử dụng:

- RabbitMQ Java Client (artifact `com.rabbitmq:amqp-client`).
- Jackson Databind (artifact `com.fasterxml.jackson.core:jackson-databind`) để chuyển DTO ↔ JSON.
- RabbitMQ đang chạy tại `localhost:5672` và user `lab_student` có quyền trên virtual host `rabbitmq_lab`, như bài lab tài khoản.

Chương trình sử dụng exchange `lab.events`, queue `lab.order-created` và routing key `lab.order-created`. Mọi tên đều nằm trong phạm vi `lab.` khi user được cấp regex `^lab[.].*`. Để trình bày rõ, producer và consumer cùng nằm trong một chương trình demo, nhưng có thể tách thành hai dịch vụ ở hệ thống thực.

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import java.util.Map;

public class MessageBodyLab {
    record OrderCreated(
            String eventId,
            String orderId,
            int schemaVersion,
            long totalVnd
    ) {}

    public static void main(String[] args) throws Exception {
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Chua dat RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("rabbitmq_lab");
        factory.setUsername("lab_student");
        factory.setPassword(password);

        ObjectMapper mapper = new ObjectMapper();
        OrderCreated event = new OrderCreated("evt-101", "ord-1001", 1, 125000);
        byte[] payload = mapper.writeValueAsBytes(event);

        AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                .contentType("application/json")
                .contentEncoding("utf-8")
                .type("order.created")
                .messageId(event.eventId())
                .headers(Map.of("schemaVersion", event.schemaVersion()))
                .deliveryMode(2)
                .build();

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare("lab.events", "direct", true);
            channel.queueDeclare("lab.order-created", true, false, false, null);
            channel.queueBind(
                    "lab.order-created", "lab.events", "lab.order-created");

            channel.confirmSelect();
            channel.basicPublish(
                    "lab.events", "lab.order-created", props, payload);
            channel.waitForConfirmsOrDie(5_000);
            System.out.println("Da publish " + payload.length + " bytes");

            GetResponse response = channel.basicGet("lab.order-created", false);
            if (response == null) {
                System.out.println("Queue hien khong co message de doc");
                return;
            }

            long deliveryTag = response.getEnvelope().getDeliveryTag();
            try {
                AMQP.BasicProperties metadata = response.getProps();
                if (!"application/json".equals(metadata.getContentType())
                        || !"utf-8".equalsIgnoreCase(
                                metadata.getContentEncoding())) {
                    throw new IllegalArgumentException(
                            "Content type/encoding khong hop le");
                }

                // Jackson đọc JSON trực tiếp từ byte[].
                OrderCreated received =
                        mapper.readValue(response.getBody(), OrderCreated.class);
                if (received.schemaVersion() != 1
                        || received.orderId() == null
                        || received.orderId().isBlank()) {
                    throw new IllegalArgumentException("Schema khong hop le");
                }

                // DEMO: trong thực tế lưu/xử lý có kiểm soát trùng eventId.
                System.out.println("Da nhan don: " + received.orderId());
                channel.basicAck(deliveryTag, false);
            } catch (JsonProcessingException | IllegalArgumentException ex) {
                System.err.println("Payload loi: " + ex.getMessage());
                // Chỉ dead-letter nếu queue đã cấu hình DLX.
                channel.basicReject(deliveryTag, false);
            }
        }
    }
}
```

**Cách đọc đoạn mã:**

- `mapper.writeValueAsBytes(event)` chuyển đối tượng Java thành **byte JSON**, theo cơ chế serialization của Jackson.
- `props.contentType("application/json")` và `contentEncoding("utf-8")` cho consumer biết **hợp đồng payload**; RabbitMQ không tự kiểm tra nội dung.
- `type("order.created")`, `messageId` và `headers` cung cấp metadata cho truy vết, version và xử lý nghiệp vụ.
- `basicPublish(..., props, payload)` truyền đúng body là `byte[]`; exchange và routing key nằm trong lời gọi publish.
- `mapper.readValue(response.getBody(), OrderCreated.class)` giải mã JSON thành DTO khi đã biết schema mong đợi.
- `basicAck` thực hiện sau khi xử lý minh họa thành công; `basicReject(..., false)` dành cho payload sai định dạng không nên requeue tức thì vô hạn.

Đoạn demo có giả định **một publisher/consumer chạy cô lập** và queue không có message cũ ngoài hợp đồng. Khi queue chứa nhiều message, `basicGet` có thể trả về một message đã tồn tại trước đó, không nhất thiết là message vừa publish. Ở hệ thống thực, dùng consumer độc lập, xác định correlation/message ID và thiết kế idempotency thay vì dựa vào thứ tự “vừa gửi thì sẽ đọc đúng message đó”.

Về **publisher confirm**: `waitForConfirmsOrDie` chỉ biết broker đã xác nhận publish ở ranh giới tương ứng; nó **không chứng minh consumer đã xử lý thành công**. Nó cũng không tự chứng minh message đã đi tới queue dự định khi không có binding; trong triển khai thật cần xử lý trường hợp *unroutable* bằng `mandatory`/`basic.return` hoặc alternate exchange nếu phù hợp.

Về **quyền truy cập**: nếu user chỉ có `read` trên queue mà không có `configure`, ví dụ sẽ thất bại khi tự khai báo queue. Khi đó topology phải được một thành phần có quyền phù hợp tạo trước. Không tăng quyền quản trị chỉ để “sửa” chương trình không cần khai báo tài nguyên.

## 6. Chuỗi UTF-8, byte hỏng và phép giải mã nghiêm ngặt

Java thường chuyển `byte[]` sang `String` bằng:

```java
String text = new String(body, StandardCharsets.UTF_8);
```

Hình thức này tiện nhưng với chuỗi byte UTF-8 không hợp lệ, bộ giải mã có thể thay byte hỏng bằng ký tự thay thế. Nếu dữ liệu cần được kiểm chứng nghiêm ngặt, dùng `CharsetDecoder` với chính sách `REPORT`:

```java
import java.nio.ByteBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.StandardCharsets;

static String strictUtf8(byte[] bytes) throws CharacterCodingException {
    return StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(bytes))
            .toString();
}
```

Nếu publisher gửi JSON, nên dùng JSON parser có thể nhận `byte[]` trực tiếp, như Jackson trong ví dụ chính. Nếu hệ thống dùng payload văn bản thuần, giải mã UTF-8 nghiêm ngặt giúp phát hiện thông điệp lỗi thay vì vô tình thay ký tự.

**Ba dữ liệu thường bị nhầm lẫn:**

1. `byte[]` thực: payload mà broker vận chuyển.
2. **Chuỗi hex**: cách hiển thị byte để debug, ví dụ `C3 A0`.
3. **Chuỗi Base64**: biểu diễn byte dưới dạng ký tự ASCII, thường cần khi vận chuyển nhị phân qua API chỉ nhận text. Nếu gửi byte trực tiếp qua RabbitMQ thì **không cần tự Base64**; Base64 còn làm tăng kích thước payload.

### 6.1. Khi nén body

Với payload lớn hoặc lặp lại nhiều, ứng dụng có thể nén **trước khi publish**:

```text
Producer: DTO → JSON UTF-8 bytes → GZIP bytes → publish
Consumer: receive GZIP bytes → GZIP decompress → JSON bytes → DTO
```

Consumer cần biết message có nén hay không bằng metadata mà hai bên đã thống nhất, ví dụ header `compression=gzip`. **RabbitMQ không tự động gzip/ungzip message theo ý nghĩa nghiệp vụ**, và `contentType=application/json` không có nghĩa body nhận về có thể parse JSON ngay nếu nó đang nén.

Không nén vô điều kiện: payload nhỏ có thể mất nhiều CPU hơn lợi ích kích thước. Trước khi giải nén, hãy kiểm soát **giới hạn kích thước sau giải nén** để tránh dữ liệu nén bất thường làm cạn bộ nhớ (*decompression bomb*).

## 7. Cùng quy tắc với Spring AMQP: converter có thể giúp nhưng không thay hợp đồng

Spring AMQP cung cấp các API như `RabbitTemplate` và `@RabbitListener`. Các API này có thể làm việc với đối tượng Java nhờ **MessageConverter**, nhưng cuối cùng broker vẫn nhận và chuyển một **body dạng byte** kèm properties.

Có hai cách tiếp cận:

| Cách dùng | Publisher | Consumer | Khi nên dùng |
|---|---|---|---|
| **Chủ động xử lý byte** | Ứng dụng serialize, tạo `Message(byte[], properties)` rồi gọi `RabbitTemplate.send` | Listener nhận `Message`/`byte[]` và tự parse | Muốn nhìn rõ giao thức, kiểm soát schema và mã hóa |
| **Dùng converter** | `RabbitTemplate.convertAndSend` chuyển đối tượng thành message | Spring chuyển message thành kiểu tham số của listener | Khi hai phía thống nhất converter, content type và DTO |

**Điểm dễ nhầm:** `convertAndSend` không có nghĩa Spring luôn chuyển mọi đối tượng thành JSON. Converter mặc định và converter đã cấu hình có thể hành xử khác nhau; ví dụ `SimpleMessageConverter` xử lý một số kiểu như chuỗi hoặc `byte[]`, nhưng không phải bộ serialize JSON tổng quát cho mọi DTO. Muốn trao đổi JSON bằng object, phải cấu hình **JSON MessageConverter** phù hợp với phiên bản Spring AMQP sử dụng và thống nhất schema giữa các bên.

### 7.1. Minh họa gửi/nhận byte chủ động trong Spring

Ví dụ dưới giả định ứng dụng Spring Boot đã có `spring-boot-starter-amqp`, Jackson Databind, bean `RabbitTemplate` được cấu hình để kết nối broker và queue `lab.order-created`/exchange `lab.events` đã tồn tại với binding `lab.order-created`. Hai class có thể đặt trong cùng package ứng dụng:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

record OrderCreated(String eventId, String orderId,
                    int schemaVersion, long totalVnd) {}

@Component
class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;
    private final ObjectMapper mapper;

    OrderEventPublisher(RabbitTemplate rabbitTemplate, ObjectMapper mapper) {
        this.rabbitTemplate = rabbitTemplate;
        this.mapper = mapper;
    }

    void publish(OrderCreated event) throws Exception {
        byte[] body = mapper.writeValueAsBytes(event);
        MessageProperties props = new MessageProperties();
        props.setContentType("application/json");
        props.setContentEncoding("utf-8");
        props.setType("order.created");
        props.setMessageId(event.eventId());
        props.setHeader("schemaVersion", event.schemaVersion());

        Message message = new Message(body, props);
        rabbitTemplate.send("lab.events", "lab.order-created", message);
    }
}

@Component
class OrderEventConsumer {
    private final ObjectMapper mapper;

    OrderEventConsumer(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    @RabbitListener(queues = "lab.order-created")
    public void handle(Message message) throws Exception {
        MessageProperties props = message.getMessageProperties();
        if (!"application/json".equals(props.getContentType())
                || !"utf-8".equalsIgnoreCase(props.getContentEncoding())) {
            throw new IllegalArgumentException("Dinh dang payload khong dung");
        }

        OrderCreated event =
                mapper.readValue(message.getBody(), OrderCreated.class);
        if (event.schemaVersion() != 1 || event.orderId() == null) {
            throw new IllegalArgumentException("Schema chua duoc ho tro");
        }

        // Xu ly co kiem soat trung eventId trong he thong thuc.
        System.out.println("Order received: " + event.orderId());
    }
}
```

Ví dụ này cho thấy:

1. `Message` chứa **body `byte[]`** và **MessageProperties**.
2. `RabbitTemplate.send` gửi chính message đã được ứng dụng mã hóa; không tự thay `body` bằng DTO.
3. Listener nhận `Message` nên nhìn thấy byte và metadata, sau đó parse bằng Jackson.
4. Việc listener **return bình thường hoặc ném exception** được Spring xử lý theo cấu hình acknowledgement/error handling của listener container. Ví dụ chưa cấu hình retry và DLQ, nên **không nên dùng nguyên xi làm chính sách xử lý poison message ở production**.

Nếu muốn đưa luôn các object vào `convertAndSend` và nhận DTO trực tiếp trong `@RabbitListener`, hãy cấu hình JSON converter một cách tường minh ở cả producer/consumer và kiểm tra thông tin type mapping, schema version, trusted packages, cách xử lý null cùng tương thích giữa các phiên bản framework. Đừng để dữ liệu không đáng tin cậy có thể yêu cầu framework khởi tạo tùy ý class nội bộ của ứng dụng.

### 7.2. Ví dụ `application.yml` cho môi trường lab

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: rabbitmq_lab
    username: lab_student
    password: ${RABBITMQ_PASSWORD}
```

Nếu ứng dụng chạy trong Docker container khác, `localhost` là chính container đó; phải cấu hình đúng hostname RabbitMQ trên mạng mà ứng dụng truy cập được. Khi cấu hình converter và charset, cần kiểm tra những thay đổi hành vi theo phiên bản Spring AMQP thay vì suy luận chỉ từ annotation `@RabbitListener`.

## 8. Thiết kế hợp đồng dữ liệu và thay đổi schema an toàn

Hai dịch vụ có thể dùng cùng queue/exchange nhưng được triển khai độc lập. Vì thế, việc giải mã đúng byte **chưa đủ** nếu hai phía không thống nhất về ý nghĩa và phiên bản của dữ liệu.

Ví dụ schema phiên bản 1:

```json
{
  "eventId": "evt-101",
  "orderId": "ord-1001",
  "schemaVersion": 1,
  "totalVnd": 125000
}
```

Một bản nâng cấp có thể thêm `currency`:

```json
{
  "eventId": "evt-101",
  "orderId": "ord-1001",
  "schemaVersion": 2,
  "totalVnd": 125000,
  "currency": "VND"
}
```

Nếu consumer phiên bản cũ không chấp nhận field lạ, nó có thể lỗi khi nhận version 2; nếu consumer bỏ qua field lạ, nó vẫn cần biết ý nghĩa của `totalVnd` có thay đổi không. Cùng là JSON hợp lệ nhưng **hợp đồng nghiệp vụ có thể đã không tương thích**.

### 8.1. Các quy tắc nên thống nhất giữa publisher và consumer

- **Tên sự kiện và ý nghĩa:** `order.created` diễn đạt chuyện đã xảy ra, phân biệt với lệnh `invoice.issue` yêu cầu thực hiện việc gì đó.
- **Bắt buộc và tùy chọn:** các trường nào luôn phải có, trường nào có thể thiếu hoặc `null`.
- **Schema version:** số/chuỗi version nằm ở body, header hoặc cả hai; trường hợp chưa hỗ trợ phải xử lý có kiểm soát.
- **Định dạng thời gian:** ưu tiên chuỗi thời gian có timezone/UTC rõ ràng, ví dụ ISO 8601; tránh phụ thuộc timezone JVM.
- **Định dạng số:** tiền tệ nên quy định đơn vị và kiểu số; ví dụ `totalVnd` là số nguyên VND, tránh tự ý chuyển sang số thực rồi phát sinh sai số.
- **Định danh:** `eventId` cần ổn định và duy nhất theo quy ước để consumer chống xử lý trùng; `orderId` là danh tính nghiệp vụ khác với event ID.
- **Thay đổi tương thích:** thêm trường tùy chọn thường dễ hơn đổi kiểu trường hoặc xóa trường bắt buộc; kiểm thử publisher mới với consumer cũ khi triển khai lệch phiên bản.
- **Giới hạn payload:** quy định kích thước body, độ sâu JSON, số phần tử collection và những trường có thể chứa dữ liệu lớn.

**Gợi ý triển khai:** duy trì schema/hợp đồng ở repository được các nhóm dùng chung hoặc hệ thống quản lý schema; chạy contract test cho nhiều phiên bản consumer nếu dịch vụ được triển khai độc lập. Đây là việc của hệ thống tích hợp, không phải chức năng RabbitMQ tự động thực hiện.

### 8.2. Định danh và cơ chế gửi lại

RabbitMQ có thể phân phối lại một thông điệp nếu consumer chưa ack hoặc connection bị đứt. Publisher cũng có thể gửi lại vì chưa nhận được publisher confirm, dù broker đã nhận message.

Khi consumer thấy cùng `eventId` lần thứ hai, giải mã đúng JSON không ngăn được hành động nghiệp vụ bị làm lại. Ví dụ, việc trừ tiền hai lần hoặc phát hành hóa đơn trùng là lỗi **idempotency**, không phải lỗi charset.

Vì vậy, thiết kế consumer nên lưu trạng thái đã xử lý theo `eventId` hoặc khóa nghiệp vụ đáng tin cậy. Nếu có thể, ghi bản ghi chống trùng và thay đổi nghiệp vụ trong cùng transaction database để giảm rủi ro “đã xử lý nhưng chưa kịp ack”.

## 9. Những lưu ý về kích thước, an toàn và dữ liệu nhạy cảm

### 9.1. Đừng đặt payload lớn vô hạn vào queue

RabbitMQ có giới hạn kích thước message và mức tiêu thụ bộ nhớ/đĩa tùy phiên bản, cấu hình và loại queue. Body quá lớn làm tăng chi phí truyền mạng, lưu trữ, sao chép quorum queue và thời gian xử lý; nhiều message lớn có thể tạo backlog nghiêm trọng.

Đối với tệp lớn, có thể **lưu tệp trong object storage** rồi gửi thông điệp chứa ID, đường dẫn được kiểm soát và metadata đủ để consumer truy xuất. Không gửi URL chứa thông tin xác thực dài hạn hoặc bỏ qua kiểm soát quyền trên object storage.

Một cách thiết kế:

```text
Producer
  ├─ Upload file → Object storage → objectId
  └─ Publish JSON { "objectId": "...", "eventId": "...", "schemaVersion": 1 }

RabbitMQ → Queue → Consumer
                    ├─ Kiểm tra hợp đồng và quyền truy xuất object
                    ├─ Tải file theo giới hạn kích thước
                    └─ Xử lý dữ liệu
```

### 9.2. Đừng tin body hoặc metadata chỉ vì chúng đến từ broker

RabbitMQ xác thực/phân quyền ở tầng broker; **dữ liệu do publisher đưa vào vẫn cần được kiểm tra**. Consumer phải:

1. Kiểm tra kích thước body trước khi deserialize, giới hạn độ sâu cấu trúc và lượng bộ nhớ có thể sử dụng.
2. Kiểm tra `contentType`, version, schema và các ràng buộc nghiệp vụ.
3. Tránh deserialize đối tượng không rõ nguồn bằng Java native serialization hoặc polymorphic deserialization không có allowlist rõ ràng.
4. Đưa dữ liệu lỗi vào luồng xử lý có quan sát; tránh retry tức thời vô hạn.
5. Giới hạn log: không in toàn bộ body nếu chứa email, địa chỉ, token hoặc dữ liệu khách hàng; nên log `messageId`, `eventId`, loại sự kiện và mã lỗi an toàn.
6. Dùng TLS, quyền theo vhost/tài nguyên, tài khoản riêng và cơ chế quản lý secret tương ứng môi trường.

Nếu consumer dùng metadata như `type` hoặc header `className` để quyết định kiểu Java cần khởi tạo, chỉ cho phép những kiểu đã được định nghĩa và kiểm soát. Header là **dữ liệu từ publisher**, không phải một danh sách class đáng tin cậy do JVM tạo sẵn.

## 10. Chẩn đoán lỗi body và encoding

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra hoặc sửa |
|---|---|---|
| Chữ tiếng Việt biến thành ký tự lạ | Publisher và consumer dùng charset khác nhau | Xác định byte UTF-8 thực tế, decode thống nhất `UTF-8` |
| JSON parser báo syntax error | Body không phải JSON, byte bị hỏng hoặc payload đang nén | Kiểm tra `contentType`, nội dung byte an toàn và codec |
| Consumer nhận `byte[]` dù mong DTO | Chưa cấu hình converter hoặc handler chọn kiểu byte | Cấu hình JSON converter tương thích hoặc parse chủ động |
| `ClassCastException` / lỗi chuyển kiểu | Converter/type mapping không khớp DTO | Kiểm tra schema, type mapping và phiên bản client |
| Field Java bằng `null` hoặc 0 dù JSON đã parse | Field thiếu, sai tên, sai type hoặc schema version | Áp dụng validation/compatibility checks |
| Handler hoạt động ở máy A nhưng lỗi ở máy B | Phụ thuộc charset mặc định hoặc dependency khác phiên bản | Chỉ định charset, khóa dependency và kiểm thử trên nhiều môi trường |
| Message bị gửi lại sau lỗi JSON | Consumer requeue ngay mỗi lần parse thất bại | Phân biệt lỗi vĩnh viễn; reject/DLQ với chính sách có giới hạn |
| Không thấy message ở queue | Binding/routing key sai, message unroutable | Kiểm tra exchange/binding, mandatory return/alternate exchange |
| Publish được nhưng không thể parse sau khi bật gzip | Consumer bỏ qua giải nén hoặc dùng sai thứ tự codec | Thống nhất metadata nén và decompress trước parse |
| Message có vẻ “mất” sau ack | Ack xảy ra trước khi xử lý nghiệp vụ xong hoặc consumer bỏ qua lỗi | Thiết kế thời điểm ack, transaction và quan sát xử lý |

### Quan sát byte mà không lộ dữ liệu

Trong môi trường lab, có thể in độ dài và một đoạn ngắn dạng hex để xem payload:

```java
byte[] body = "Xin chào".getBytes(java.nio.charset.StandardCharsets.UTF_8);
System.out.println("Body length: " + body.length);
int previewLength = Math.min(body.length, 16);
for (int i = 0; i < previewLength; i++) {
    System.out.printf("%02X ", body[i] & 0xFF);
}
System.out.println();
```

**Không log cả payload ở môi trường sản xuất** nếu chưa kiểm soát dữ liệu nhạy cảm; một phần hex vẫn có thể chứa dữ liệu và cần tuân theo chính sách log. Với lỗi parser, có thể ghi nhận `eventId`/`messageId`, version, content type, độ dài byte và loại lỗi thay cho toàn bộ body.

## 11. Bài thực hành tự kiểm tra

### Bài 1 — So sánh byte trước và sau khi chuyển đổi

Tạo chuỗi `"Đơn hàng đã tạo"`, mã hóa bằng `StandardCharsets.UTF_8`, in độ dài byte và giải mã lại. Thử tạo phiên bản giả lập consumer dùng charset khác để quan sát lỗi dấu; giải thích tại sao số ký tự và số byte có thể không giống nhau.

**Kết quả kỳ vọng:** giải mã đúng UTF-8 cho ra nguyên văn chuỗi; độ dài `byte[]` có thể lớn hơn số ký tự vì có ký tự Unicode dùng nhiều byte.

### Bài 2 — Truyền JSON giữa Java và một ngôn ngữ khác

Publisher Java dùng Jackson để phát một message `order.created`, consumer của một ngôn ngữ khác đọc byte, parse JSON và kiểm tra `schemaVersion=1`. Thử thêm trường `currency` dạng tùy chọn; ghi lại consumer cũ có xử lý được không và vì sao.

**Kết quả kỳ vọng:** hai bên trao đổi thành công khi cùng dùng JSON UTF-8 và schema tương thích. Thêm trường mới không mặc nhiên an toàn nếu phía nhận dùng bộ parser/validation từ chối field lạ.

### Bài 3 — Thông điệp lỗi định dạng

Vào queue lab thử gửi ba thông điệp lần lượt có: body JSON hợp lệ; body văn bản không phải JSON nhưng `contentType=application/json`; body JSON hợp lệ nhưng `schemaVersion=99`.

**Kết quả kỳ vọng:** consumer xử lý được bản tin hợp lệ; hai bản tin còn lại bị nhận diện là lỗi định dạng/schema. Khi thử nghiệm cần cấu hình hoặc quyết định rõ chính sách reject, DLQ và lưu trữ dữ liệu lỗi — không requeue ngay vô hạn.

### Bài 4 — Sự cố publish/consumer và xử lý trùng

Giả sử publisher gửi JSON có `eventId=evt-101` rồi mất kết nối trước khi nhận confirm, nên gửi lại. Consumer nhận hai message có cùng ID.

**Câu hỏi:** body của hai message có thể đều đúng JSON không? Điều gì ngăn dịch vụ nghiệp vụ xử lý hai lần?

**Gợi ý:** có thể đều đúng JSON và cùng hợp đồng; cần cơ chế deduplication/idempotency theo `eventId`, kết hợp trạng thái xử lý trong database.

## 12. Câu hỏi ôn tập nhanh

**Câu 1.** RabbitMQ có tự chuyển `byte[]` thành DTO `OrderCreated` không?

**Đáp án:** Không. Consumer hoặc converter của framework phải dùng codec/schema thích hợp.

**Câu 2.** Chỉ đặt `contentType=application/json` đã bảo đảm body là JSON hợp lệ chưa?

**Đáp án:** Chưa. Property là metadata; phía nhận phải parse và validate.

**Câu 3.** Routing key `order.created` có nhất thiết nằm trong body JSON không?

**Đáp án:** Không. Nó là tham số của thao tác publish. Ứng dụng có thể lặp lại tên sự kiện trong body theo hợp đồng, nhưng RabbitMQ không tự thêm vào.

**Câu 4.** Vì sao `new String(body)` là lựa chọn rủi ro khi truyền tiếng Việt?

**Đáp án:** Vì có thể phụ thuộc charset mặc định của runtime; nên chỉ rõ `StandardCharsets.UTF_8` hoặc dùng decoder phù hợp.

**Câu 5.** Nếu consumer gọi `basicAck` ngay khi nhận byte nhưng chưa ghi dữ liệu, điều gì có thể xảy ra?

**Đáp án:** Nếu consumer gặp lỗi sau ack, broker có thể xem delivery đã hoàn tất trong khi nghiệp vụ chưa thành công. Chỉ ack theo thời điểm và chính sách xử lý đã xác định.

**Câu 6.** Một message JSON có thể được xử lý hai lần dù nội dung hoàn toàn hợp lệ không?

**Đáp án:** Có. Phát lại khi chưa ack hoặc publisher gửi lại sau khi mất confirm có thể dẫn đến trùng; cần idempotency.

## 13. Tổng kết

Trong RabbitMQ, **body là một dãy byte**. Publisher quyết định cách **serialize và encode** dữ liệu; consumer chịu trách nhiệm **decode, deserialize và validate** theo hợp đồng chung. `contentType`, `contentEncoding`, `messageId`, `headers` và routing key cung cấp bối cảnh cho quá trình trao đổi nhưng không khiến RabbitMQ tự hiểu hoặc bảo đảm tính hợp lệ của nội dung.

Khi xây dựng hệ thống nhắn tin bất đồng bộ bằng RabbitMQ với Java hoặc Spring AMQP, hãy thống nhất **codec, UTF-8, schema version, giới hạn kích thước, cách xử lý dữ liệu lỗi và idempotency**. Những quy ước đó kết hợp với **publisher confirms, consumer acknowledgements, retry/dead-letter, phân quyền và quan sát hệ thống** để tạo ra luồng tích hợp có thể vận hành đáng tin cậy.
