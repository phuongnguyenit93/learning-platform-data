# `contentType`, `contentEncoding` và thống nhất định dạng dữ liệu

Trong hệ thống nhắn tin bất đồng bộ với RabbitMQ, publisher có thể gửi một chuỗi JSON, một chuỗi văn bản thuần, một bản tin Protobuf hoặc một tệp nhị phân. Ở mức AMQP 0-9-1, **phần thân của message vẫn chỉ là dãy byte**. RabbitMQ nhận, định tuyến qua exchange, binding và queue, rồi chuyển những byte đó cho consumer; broker không tự biết ứng dụng muốn diễn giải chúng thành đối tượng Java nào.

Vì vậy, một message có thể được định tuyến chính xác mà consumer vẫn xử lý sai: publisher ghi JSON bằng UTF-8, consumer đọc theo encoding khác; producer gửi dữ liệu nén nhưng consumer đọc thẳng thành chuỗi; hoặc hai dịch vụ hiểu cùng một trường JSON theo hai kiểu dữ liệu khác nhau. Hai thuộc tính **`contentType`** và **`contentEncoding`** giúp mô tả cách hiểu payload, nhưng chỉ có tác dụng khi hai phía **cùng tuân thủ hợp đồng dữ liệu**.

Bài học thuộc chương **Cấu trúc thông điệp** của module RabbitMQ. Sau bài này, bạn sẽ biết cách khai báo và kiểm tra metadata của message, thiết kế hợp đồng payload nhất quán cho Java/Spring AMQP, phân biệt mã hóa ký tự với nén dữ liệu, và xử lý các sự cố về chuyển đổi dữ liệu mà không gây vòng lặp retry vô hạn.

## 1. Message AMQP gồm những lớp thông tin nào?

Một message AMQP 0-9-1 có thể được hình dung thành ba phần logic:

```mermaid
flowchart LR
    A["Publisher: đối tượng nghiệp vụ"] --> B["Serialize thành byte[]"]
    B --> C["Message: properties + headers + body bytes"]
    C --> D["Exchange + routing key"]
    D --> E["Binding đến queue"]
    E --> F["Consumer: kiểm tra metadata, decode, validate"]
    F --> G["Xử lý nghiệp vụ và acknowledgement"]
```

| Thành phần | Ví dụ | Mục đích |
| --- | --- | --- |
| **Body** | Dãy byte UTF-8 của `{"orderId":"O-1001"}` | Chứa dữ liệu nghiệp vụ đã được serialize |
| **Basic properties** | `contentType`, `contentEncoding`, `messageId`, `correlationId`, `deliveryMode`, `type` | Mô tả message và một số ngữ nghĩa giao thức |
| **Application headers** | `schema-version: 1`, `producer: order-service` | Metadata do ứng dụng quy ước, có thể phục vụ kiểm tra schema hoặc xử lý nghiệp vụ |
| **Thông tin định tuyến của lần publish** | Exchange `orders.events`, routing key `orders.created` | Cho broker lựa chọn queue thông qua bindings |

**Điểm phân biệt:** exchange và routing key thuộc lệnh publish; không phải các trường JSON trong body. Các basic properties và application headers cũng không phải một thứ: `contentType` là basic property chuẩn, còn `schema-version` là header do ứng dụng tự định nghĩa. Header exchange có thể dùng application headers để route theo binding, nhưng broker không tự đọc trường `orderId` trong body rồi quyết định queue.

Ở tầng giao thức, body có thể được truyền qua một hoặc nhiều content-body frame. Số frame không thay đổi cách người lập trình nhận payload: RabbitMQ Java Client và Spring AMQP thường cung cấp **`byte[]`** hoặc đối tượng đã được message converter chuyển đổi từ byte. Không nên coi ranh giới frame là ranh giới message nghiệp vụ.

## 2. `contentType`: payload thuộc định dạng gì?

`contentType` là **basic property** biểu diễn MIME media type của body. Nó nói với consumer rằng dãy byte nên được diễn giải theo định dạng nào, chẳng hạn JSON, plain text hoặc binary. Cần chọn một giá trị rõ ràng và sử dụng nhất quán ở cả hai phía.

| `contentType` minh họa | Ý nghĩa dự kiến | Hành động của consumer |
| --- | --- | --- |
| `application/json` | Tài liệu JSON | Giải mã byte theo encoding đã thống nhất, parse JSON và validate schema |
| `text/plain` | Văn bản | Giải mã ký tự theo charset đã thống nhất |
| `application/octet-stream` | Dữ liệu nhị phân chưa được mô tả chi tiết | Đọc byte trực tiếp theo contract của ứng dụng |
| `application/x-protobuf` | Ví dụ convention cho payload Protocol Buffers | Dùng schema/message type đã thống nhất để giải mã |
| `application/vnd.example.order-created+json` | Ví dụ media type riêng mô tả event JSON | Consumer cần hiểu định dạng riêng và cấu hình converter phù hợp |

Các MIME type tùy biến là **quy ước giữa các hệ thống**, không phải giá trị được RabbitMQ tự sinh hay tự kiểm chứng. Với Spring AMQP, một converter có thể chỉ hỗ trợ một số media type; nếu dùng kiểu tùy biến, phải xác minh converter của **đúng phiên bản thư viện** nhận biết và xử lý kiểu đó. Một chuỗi giống MIME hợp lệ nhưng không được consumer hỗ trợ vẫn sẽ dẫn đến lỗi giải mã.

Ví dụ, publisher gửi:

```text
exchange        = orders.events
routingKey      = orders.created
contentType     = application/json
contentEncoding = UTF-8
body            = {"orderId":"O-1001","totalMinor":259900}
```

Consumer có thể kiểm tra `contentType == application/json` trước khi parse body. Tuy nhiên, **RabbitMQ không tự chuyển chuỗi JSON thành object Java**, không xác nhận rằng body là JSON hợp lệ và cũng không biến message thành binary Protobuf khi chỉ đổi `contentType`.

### `contentType` không quyết định độ bền hoặc routing

Một message có `contentType=application/json` không vì thế mà được lưu bền vững, có publisher confirm hoặc đi vào queue tên `json`. Routing thông thường phụ thuộc exchange type, routing key và binding; khả năng lưu bền vững phụ thuộc cấu hình queue, message properties phù hợp và cơ chế xác nhận. Các thuộc tính về nội dung giải quyết **vấn đề diễn giải dữ liệu**.

## 3. `contentEncoding`: byte đã được biểu diễn như thế nào?

`contentEncoding` cũng là **basic property**. Trong AMQP 0-9-1, nó là chuỗi mô tả cách biểu diễn/mã hóa nội dung theo convention giữa các bên. Thực tế có **hai cách dùng dễ gây nhầm**:

1. **Mã hóa ký tự:** Với message văn bản, Spring AMQP và nhiều ứng dụng Java thường dùng `contentEncoding=UTF-8` để nói rằng chuỗi được chuyển thành byte theo UTF-8.
2. **Mã hóa nội dung/nén:** Một hệ thống khác có thể dùng `contentEncoding=gzip` để thông báo body là dữ liệu đã nén GZIP, cần giải nén trước khi parse.

Trường metadata này không thực hiện nén, giải nén hay chuyển đổi charset. **Chính publisher phải tạo byte đúng và consumer phải diễn giải đúng.** Đồng thời, vì chỉ có một giá trị `contentEncoding`, hợp đồng phải nói rõ giá trị đó biểu diễn **charset hay thuật toán nén**, và nếu có nén thì charset của nội dung sau khi giải nén được xác định ở đâu. Tránh để hai nhóm phát triển dùng cùng property theo hai nghĩa khác nhau mà không trao đổi.

### Ví dụ A — JSON UTF-8 không nén

```text
contentType     = application/json
contentEncoding = UTF-8
body            = byte[] của {"message":"Đã tạo đơn hàng"} theo UTF-8
```

Trong hợp đồng này, `UTF-8` chỉ mã hóa ký tự. Sau khi nhận body, consumer dùng UTF-8 để đọc JSON. UTF-8 phù hợp cho JSON trao đổi giữa các hệ thống; khi có tiếng Việt, không được dựa vào charset mặc định của hệ điều hành/JVM.

### Ví dụ B — JSON UTF-8 được nén GZIP

```text
contentType     = application/json
contentEncoding = gzip
body            = gzip(byte[] JSON theo UTF-8)
```

Hợp đồng B phải nói rõ **giải nén GZIP rồi đọc UTF-8**, ví dụ thông qua version của message contract hoặc metadata được thống nhất. Một consumer chỉ biết `contentType=application/json` mà gọi JSON parser trực tiếp lên body sẽ thất bại, bởi body chứa byte nén. Đừng đặt `contentEncoding=UTF-8` trong khi body thực tế là GZIP chỉ để giữ một convention cũ.

> **Lưu ý về tương thích:** Giá trị `contentEncoding` được AMQP chuyển đi như một chuỗi; thư viện/converter cụ thể có thể diễn giải nó khác nhau. Cách dùng `UTF-8` của Spring AMQP không đồng nghĩa mọi client hoặc giao thức khác sẽ hiểu thuộc tính này là charset. Nếu cần tương tác đa ngôn ngữ hoặc nhiều protocol, hãy ghi rõ quy tắc encoding và compression trong hợp đồng liên dịch vụ, kiểm thử với chính các client đang dùng.

### Bảng quyết định giải mã

| Metadata thực nhận | Body thực tế | Consumer nên làm gì? |
| --- | --- | --- |
| JSON + UTF-8 | JSON UTF-8 | Decode UTF-8, parse và validate JSON |
| JSON + gzip (theo contract) | GZIP của JSON UTF-8 | Giới hạn kích thước, giải nén, parse JSON UTF-8 |
| JSON + UTF-8 | Dữ liệu GZIP | Từ chối vì metadata sai hoặc báo lỗi contract; không đoán mò |
| `text/plain` + UTF-8 | Văn bản UTF-8 | Chuyển thành chuỗi với UTF-8 và xử lý như text |
| `application/octet-stream` | Bản tin binary | Dùng binary decoder do hợp đồng quy định |
| Content type/encoding không được hỗ trợ | Bất kỳ | Xử lý như message không tương thích, có chính sách reject/DLQ rõ ràng |

## 4. Định dạng dữ liệu là hợp đồng, không chỉ là metadata

Hai dịch vụ có thể cùng gửi `application/json` và `UTF-8` nhưng vẫn **không tương thích schema**. Ví dụ, publisher gửi `totalMinor` là số nguyên biểu thị đơn vị tiền nhỏ nhất, còn consumer lại hiểu là số tiền theo đơn vị chính. Sự cố này không biểu hiện dưới dạng lỗi charset, nhưng có thể gây sai lệch nghiệp vụ nghiêm trọng.

Một hợp đồng tối thiểu cho event `orders.created` nên thống nhất:

- **Tên sự kiện và trách nhiệm:** ai sở hữu `orders.created`, khi nào phát, ý nghĩa của một bản tin.
- **Body format:** JSON UTF-8 không nén; quy tắc đặt tên field và kiểu dữ liệu cụ thể.
- **Schema version:** một phiên bản ở header hoặc body, có quy tắc tăng phiên bản và tương thích ngược.
- **Định danh:** `eventId` bất biến khi retry để consumer phát hiện trùng lặp; `orderId` là định danh nghiệp vụ.
- **Thời gian:** định dạng RFC 3339/ISO 8601 có múi giờ, ưu tiên UTC và xác định rõ độ chính xác.
- **Giá trị số:** tiền bằng minor units (`totalMinor`), `currency` theo mã tiền tệ đã quy ước; tránh số thực nhị phân cho tiền.
- **Trường thiếu/null/không biết:** field nào bắt buộc, default ra sao, consumer có chấp nhận field mới không.
- **Quyền truy cập và dữ liệu nhạy cảm:** không nhúng mật khẩu, token hoặc thông tin cá nhân không cần thiết vào message.
- **Giới hạn kích thước:** giới hạn byte của message, JSON nesting và payload sau giải nén.

Ví dụ JSON event:

```json
{
  "eventId": "e8b4f985-3f13-43a1-a73f-14cd938ecad8",
  "eventType": "orders.created",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T03:10:00Z",
  "data": {
    "orderId": "O-1001",
    "totalMinor": 259900,
    "currency": "VND"
  }
}
```

Trong ví dụ này, schema version được lưu **trong body**. Nếu hệ thống còn đặt `schema-version` ở application header, cả hai phải nhất quán; lý tưởng là chỉ có **một nguồn sự thật** cho phiên bản hoặc có quy tắc kiểm tra sự khớp. `eventType` mô tả ý nghĩa nghiệp vụ, còn AMQP `type` hoặc routing key là metadata giao thức/định tuyến; nếu dùng cả ba, phải quy ước quan hệ giữa chúng.

## 5. Publisher Java Client: serialize trước, gán properties sau

Ví dụ gửi JSON UTF-8 qua RabbitMQ Java Client; giả sử exchange `orders.events` và queue/binding đích đã được cấu hình đúng. Trong ứng dụng thật, nên dùng thư viện JSON như Jackson để serialize object; ở đây dùng một JSON mẫu để làm rõ các byte được gửi.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.UUID;

public class JsonPublisher {
    public static void main(String[] args) throws Exception {
        String json = "{\"eventId\":\"evt-1001\","
                + "\"schemaVersion\":1,\"data\":{\"orderId\":\"O-1001\"}}";
        byte[] body = json.getBytes(StandardCharsets.UTF_8);

        AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                .contentType("application/json")
                .contentEncoding("UTF-8")
                .deliveryMode(2) // persistent message; còn phụ thuộc queue/persistence.
                .messageId(UUID.randomUUID().toString())
                .type("orders.created")
                .headers(Map.of("schema-version", 1))
                .build();

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost"); // Cấu hình credentials/TLS theo môi trường.

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.confirmSelect();
            channel.basicPublish("orders.events", "orders.created", true, props, body);
            channel.waitForConfirmsOrDie(5000);
        }
    }
}
```

**Cần nhớ khi áp dụng ví dụ:**

1. `contentType("application/json")` và `contentEncoding("UTF-8")` **không tạo ra JSON hay UTF-8**; việc chuyển đổi thực tế xảy ra tại `getBytes(StandardCharsets.UTF_8)` hoặc JSON serializer.
2. `deliveryMode(2)` yêu cầu xử lý message bền vững theo ngữ nghĩa của broker/queue, nhưng không thay thế **durable queue**, replication phù hợp và publisher confirms.
3. Ví dụ dùng `mandatory=true`, nên ứng dụng thực tế cần **đăng ký và xử lý `basic.return`** để biết message không được route. Publisher confirm đơn lẻ không chứng minh có queue đích nhận message.
4. `messageId` cần là ID ổn định của cùng event trong các lần retry có thể xảy ra. Code trên chỉ tạo một ID cho một lần chạy; trong hệ thống thực, hãy lấy event ID từ dữ liệu nghiệp vụ hoặc outbox để **giữ nguyên qua retry**.
5. Nếu chưa có exchange `orders.events`, broker có thể đóng channel với `404 NOT_FOUND`; lỗi định tuyến hoặc lỗi quyền khác hoàn toàn với lỗi payload encoding.

## 6. Consumer Java: không đoán định dạng từ `byte[]`

Java cung cấp nhiều cách chuyển đổi `byte[]` thành `String`. **Tránh `new String(bytes)`** vì nó phụ thuộc charset mặc định của môi trường. Với JSON theo hợp đồng UTF-8, hãy kiểm tra properties trước và giải mã bằng UTF-8 một cách rõ ràng.

```java
import com.rabbitmq.client.AMQP;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

public final class PayloadDecoder {
    public static String jsonUtf8(AMQP.BasicProperties props, byte[] body)
            throws CharacterCodingException {
        if (!"application/json".equalsIgnoreCase(props.getContentType())) {
            throw new IllegalArgumentException("Unsupported contentType");
        }
        if (!"UTF-8".equalsIgnoreCase(props.getContentEncoding())) {
            throw new IllegalArgumentException("Unsupported contentEncoding");
        }
        return StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(body))
                .toString();
    }
}
```

Decoder này dùng `CodingErrorAction.REPORT` để **báo lỗi khi byte UTF-8 không hợp lệ**. Một số cách chuyển đổi chuỗi mặc định có thể thay byte lỗi bằng ký tự thay thế (`�`), che khuất sự cố từ publisher. Sau bước decode, consumer vẫn phải parse JSON bằng thư viện, validate schema, kiểm tra ID trùng và thực hiện nghiệp vụ.

Đây là decoder của **hợp đồng JSON UTF-8 không nén**. Nếu payload có GZIP thì cần giải nén có giới hạn trước rồi mới decode. Nếu `contentEncoding` không có, có thể chọn quy tắc mặc định chỉ khi hợp đồng đã **quy định rõ**; không nên lặng lẽ thử nhiều charset cho tới khi có vẻ đọc được.

## 7. Spring AMQP: khi nào converter diễn giải dữ liệu?

Spring AMQP thường dùng `RabbitTemplate`, listener container và **`MessageConverter`**. Một converter phù hợp có thể serialize/deserialize payload và thiết lập hoặc đọc các message properties. Các converter khác nhau xử lý byte array, `String`, Java object, JSON type metadata và charset theo cách khác nhau; hành vi chính xác còn phụ thuộc phiên bản Spring AMQP và cấu hình converter.

Điều quan trọng là phân biệt:

- **`convertAndSend(...)`:** chuyển Java object thành message bằng converter đã cấu hình rồi publish. Kết quả body/properties phụ thuộc converter.
- **`send(...)`:** gửi một `org.springframework.amqp.core.Message` đã có body và properties; phù hợp khi muốn kiểm soát chính xác `contentType`, `contentEncoding` và byte.
- **`@RabbitListener` nhận `Message`:** code nhận body và properties để tự kiểm tra hợp đồng.
- **`@RabbitListener` nhận một DTO:** framework thường cần converter phù hợp để biến body thành DTO; đừng giả định cứ `contentType=application/json` là tự sinh object đúng kiểu.

### Publisher Spring AMQP với định dạng rõ ràng

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventSender {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventSender(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void sendJson(String validatedJson, String eventId) {
        Message message = MessageBuilder
                .withBody(validatedJson.getBytes(StandardCharsets.UTF_8))
                .setContentType("application/json")
                .setContentEncoding("UTF-8")
                .setDeliveryMode(MessageDeliveryMode.PERSISTENT)
                .setMessageId(eventId)
                .setHeader("schema-version", 1)
                .build();

        rabbitTemplate.send("orders.events", "orders.created", message);
    }
}
```

Đoạn code xây dựng message với body, type, encoding và schema version đồng nhất. Bên gọi chịu trách nhiệm cung cấp JSON đã được serialize/validate và `eventId` ổn định. `send()` thành công về mặt lời gọi **không đồng nghĩa consumer đã xử lý xong**; với yêu cầu độ tin cậy, cần cấu hình publisher confirms, mandatory returns và outbox/retry phù hợp.

### Consumer Spring AMQP kiểm tra contract

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.core.JsonProcessingException;
import java.io.IOException;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderEventListener {
    private final ObjectMapper mapper;

    public OrderEventListener(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    @RabbitListener(queues = "billing.orders")
    public void onMessage(Message message) throws IOException {
        MessageProperties props = message.getMessageProperties();
        if (!"application/json".equalsIgnoreCase(props.getContentType())
                || !"UTF-8".equalsIgnoreCase(props.getContentEncoding())) {
            throw new AmqpRejectAndDontRequeueException("Unsupported message format");
        }

        JsonNode event;
        try {
            event = mapper.readTree(message.getBody());
        } catch (JsonProcessingException ex) {
            throw new AmqpRejectAndDontRequeueException("Invalid JSON", ex);
        }
        if (event == null || !event.hasNonNull("eventId")
                || !event.hasNonNull("data")) {
            throw new AmqpRejectAndDontRequeueException("Invalid event schema");
        }

        // Tiếp theo: xác thực schemaVersion, giới hạn dữ liệu,
        // kiểm tra eventId trùng và commit nghiệp vụ một cách idempotent.
    }
}
```

Ví dụ sử dụng listener container theo acknowledgement mặc định thường gặp là **`AcknowledgeMode.AUTO`**: container ack khi listener hoàn thành thành công và có thể reject/nack khi listener ném lỗi theo cấu hình. `AmqpRejectAndDontRequeueException` biểu thị lỗi cần reject mà không requeue trong cơ chế xử lý lỗi phù hợp; message chỉ vào **dead-letter queue** nếu topology đã có dead-letter exchange/binding tương ứng. Nếu không có, nó có thể bị loại bỏ.

Đây là mẫu mô tả ranh giới kiểm tra định dạng, **chưa phải consumer production hoàn chỉnh**: code thực tế phải validate schema sâu hơn (kiểu dữ liệu, trường bắt buộc), kiểm soát giới hạn payload và xử lý lỗi nghiệp vụ tạm thời tách khỏi lỗi định dạng. Ví dụ cũng chưa cho thấy xử lý charset khi parse JSON bằng Jackson; Jackson đọc byte JSON theo cơ chế của nó, còn hợp đồng hai phía vẫn là JSON UTF-8. Nếu bắt buộc từ chối byte UTF-8 sai một cách nghiêm ngặt, có thể dùng decoder ở phần trước trước khi parse.

## 8. Thay đổi schema mà không làm hỏng consumer cũ

`contentType=application/json` không mô tả đầy đủ **cấu trúc và phiên bản** của bản tin. Đặc biệt trong kiến trúc nhiều service, publisher và consumer có thể deploy vào các thời điểm khác nhau. Thiết kế schema evolution giúp hai bên cùng hoạt động trong giai đoạn chuyển đổi.

| Thay đổi dữ liệu | Mức rủi ro | Cách triển khai an toàn hơn |
| --- | --- | --- |
| Thêm field **tùy chọn** với default rõ ràng | Thường thấp hơn | Consumer cũ bỏ qua field chưa biết; consumer mới xử lý khi thiếu field |
| Đổi tên/xóa field đang bắt buộc | Cao | Thêm field mới, giữ field cũ trong giai đoạn chuyển đổi, chỉ loại bỏ sau migration |
| Đổi kiểu `totalMinor` từ số nguyên sang chuỗi | Cao | Tạo schema version mới và kiểm thử đầy đủ cả producer/consumer |
| Đổi ý nghĩa của field nhưng giữ nguyên tên/kiểu | Rất cao | Tạo field/event mới với contract rõ nghĩa, tránh thay đổi ngầm |
| Đổi từ JSON sang Protobuf | Cao | Thống nhất content type, schema, codec và thời điểm deploy tương thích |
| Bật GZIP cho cùng event | Cao nếu consumer cũ chưa biết nén | Chỉ bật khi tất cả consumer đích hiểu `contentEncoding` và giải nén an toàn |

Một chiến lược triển khai thường là **consumer hỗ trợ cả phiên bản cũ và mới trước**, sau đó publisher mới phát định dạng mới, rồi bỏ hỗ trợ cũ khi đã hết message tồn đọng và hoàn tất rollout. Điều này đặc biệt cần thiết khi queue có **backlog**, retry trễ, dead-letter replay hoặc nhiều nhóm consumer với chu kỳ phát hành khác nhau.

Schema có thể được mô tả bằng JSON Schema, Protobuf, Avro hoặc tài liệu contract riêng. Nếu dùng Schema Registry, cần thống nhất cách nhúng schema ID/version và chiến lược khi registry không khả dụng. RabbitMQ **không cung cấp kiểm tra schema JSON tự động chỉ nhờ `contentType`**; việc kiểm tra thường thuộc producer, consumer hoặc công cụ tích hợp chuyên biệt.

## 9. Sai định dạng có nên retry không?

Không phải mọi lỗi consumer đều là lỗi tạm thời. Thông thường, **JSON sai cú pháp, sai charset, schema không tương thích hoặc codec không được hỗ trợ** sẽ thất bại mỗi lần đọc lại cùng byte. Requeue ngay vô hạn chỉ khiến queue nóng, tăng CPU, chiếm prefetch và làm ảnh hưởng các message hợp lệ.

Nên phân loại rõ:

| Lỗi | Thường là | Hướng xử lý |
| --- | --- | --- |
| Body không phải JSON dù khai báo JSON | Lỗi contract cố định | Reject không requeue, DLQ hoặc kho cách ly kèm lý do |
| UTF-8 bị hỏng hoặc encoding không hỗ trợ | Lỗi contract cố định | Không tự “đoán” charset; ghi nhận metadata và cảnh báo publisher |
| Schema version chưa hỗ trợ | Không tương thích triển khai | Đưa về queue cách ly/đợi nâng consumer theo chính sách; tránh vòng lặp nóng |
| GZIP body bị hỏng | Lỗi payload cố định | Reject/cách ly, hạn chế dữ liệu log và phân tích nguồn gửi |
| Database tạm ngừng hoạt động | Lỗi hạ tầng tạm thời | Retry có backoff, giới hạn số lần và theo dõi |
| API downstream timeout | Có thể tạm thời hoặc không rõ kết quả | Retry có kiểm soát và idempotency; tránh thực hiện nghiệp vụ trùng |

Trong RabbitMQ, việc **dead-letter** thường được cấu hình bằng queue policy/arguments và dead-letter exchange cùng binding. Cần kiểm tra đường đi đến queue lỗi, số lần retry và khả năng quan sát message bị loại. Với **quorum queue**, cơ chế giới hạn lần giao có thể hỗ trợ tránh poison message lặp vô hạn theo cấu hình/phiên bản; không thay thế việc phân biệt lỗi schema với lỗi nghiệp vụ.

### Publisher confirm và consumer acknowledgement không kiểm tra schema

Publisher confirm xác nhận trạng thái publish ở broker theo ngữ nghĩa giao thức, **không nói rằng JSON hợp lệ** hay consumer hiểu version. Consumer acknowledgement cho broker biết delivery đã được xử lý theo cơ chế ACK, **không tự chứng minh nội dung được xử lý đúng nghiệp vụ**. Nếu consumer ack trước khi parse, validate và commit, dữ liệu sai có thể bị xem như đã xử lý xong. Với message chưa ack khi connection lỗi, RabbitMQ có thể giao lại; thiết kế consumer vẫn cần **idempotency**.

## 10. Kiểm tra encoding và định dạng khi vận hành

Một quy trình chẩn đoán thực dụng khi “consumer không đọc được message”:

1. **Xác định message đích:** exchange, routing key, queue, vhost và thời điểm publisher gửi. Đừng nhầm lỗi routing `404/return` với lỗi deserialize.
2. **Đọc properties và headers:** `contentType`, `contentEncoding`, `type`, `messageId`, `schema-version`; so sánh với contract đã công bố.
3. **Quan sát body an toàn:** ghi log **kích thước byte, hash, eventId và một phần nội dung đã che dữ liệu nhạy cảm**; tránh in toàn bộ body chưa tin cậy hoặc chứa thông tin cá nhân.
4. **Giải mã theo đúng thuật toán:** nếu nén thì kiểm tra và giới hạn kích thước sau giải nén; nếu text thì kiểm tra charset; sau đó parse format.
5. **Validate schema:** kiểm tra version, trường bắt buộc, kiểu, giới hạn chuỗi/số và ý nghĩa nghiệp vụ.
6. **Phân loại lỗi:** format cố định → reject/DLQ; phụ thuộc tạm thời → retry có giới hạn. Theo dõi số message `ready`, `unacknowledged`, redelivery, dead-letter và lỗi listener.
7. **Xác minh nhà phát hành:** thử lại trên staging với bản payload/metadata tương đương; test cả message cũ trong backlog hoặc DLQ trước rollout.

Các lệnh CLI có thể hỗ trợ kiểm tra tình trạng queue, dù **không thể suy ra encoding đúng chỉ từ queue depth**:

```bash
# Broker / node có hoạt động không?
rabbitmq-diagnostics status

# Backlog, delivery chưa ack, consumer trong vhost mặc định.
rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers

# Kiểm tra topology (không xác thực schema nội dung).
rabbitmqctl list_exchanges -p / name type
rabbitmqctl list_bindings -p / source_name destination_name routing_key
```

RabbitMQ Management UI/HTTP API (nếu được bật) có thể hỗ trợ kiểm tra properties và payload của một số message để chẩn đoán, nhưng thao tác lấy message từ queue có thể ảnh hưởng trạng thái/ack/requeue nếu dùng sai tùy chọn. Thực hành trên queue thử nghiệm hoặc dùng quy trình kiểm tra an toàn, bảo vệ payload và không coi giao diện Management là schema validator.

## 11. Những lỗi thường gặp khi các service không thống nhất contract

| Biểu hiện | Nguyên nhân có thể | Cách sửa đúng lớp |
| --- | --- | --- |
| Tiếng Việt thành ký tự lạ | Producer/consumer dùng charset khác nhau hoặc decode theo charset mặc định | Chốt UTF-8, kiểm tra byte, dùng charset rõ ràng ở mọi client |
| `JsonParseException` ngay byte đầu | Body thực ra là binary/GZIP hoặc JSON không hợp lệ | Kiểm tra `contentType`, `contentEncoding`, dump byte an toàn, dùng đúng decoder |
| Parse JSON được nhưng `ClassCastException` | Field khác kiểu hoặc DTO/converter không phù hợp | Thống nhất schema, kiểm tra version và mapping |
| Chỉ consumer cũ lỗi sau khi release publisher | Publisher thay đổi schema không tương thích | Consumer-first rollout, hỗ trợ hai phiên bản, migration event/queue |
| Message vào DLQ liên tục | Reject do lỗi format hoặc validate | Xem lý do DLQ, test body/metadata, sửa producer/consumer rồi replay có kiểm soát |
| JSON lớn làm consumer hết bộ nhớ | Payload quá lớn hoặc nén có tỉ lệ giãn nở cao | Giới hạn kích thước trước/sau giải nén, tách payload lớn sang storage, gửi tham chiếu |
| Message duplicate sau retry | Consumer đã commit nhưng ACK mất hoặc publisher retry khi thiếu confirm | Sử dụng `eventId` ổn định, consumer idempotent, outbox/inbox |
| Đổi `contentType` nhưng dữ liệu vẫn cũ | Chỉ sửa property, không serialize lại body | Sửa serializer/codec thực tế và cập nhật contract |

## 12. Bài tập tư duy và câu hỏi tự kiểm tra

**Tình huống A — Định tuyến đúng, deserialize lỗi:** Order Service publish vào exchange `orders.events`, queue `billing.orders` nhận message. Management cho thấy `contentType=application/json`, nhưng body bắt đầu bằng byte của gzip. Bạn sẽ kiểm tra/sửa gì ở publisher và consumer? Có nên requeue vô hạn không?

**Tình huống B — JSON đúng nhưng tiền sai:** Hai service cùng parse JSON UTF-8, nhưng `total=259900` được hiểu lần lượt là đồng và đơn vị nhỏ nhất khác. Thuộc tính `contentType` có phát hiện được sai lệch này không? Hợp đồng dữ liệu cần thêm gì?

**Tình huống C — Rolling deployment:** Publisher bắt đầu gửi `schemaVersion=2` với field bắt buộc mới, còn consumer phiên bản cũ chưa được nâng cấp. Thiết kế rollout và xử lý backlog như thế nào để tránh mất hoặc xử lý sai message?

**Tình huống D — Consumer dùng converter mặc định:** Publisher Java tạo `byte[]` Protobuf nhưng vẫn gán `contentType=application/json`. Spring `@RabbitListener` nhận DTO và báo lỗi. Phải sửa body, metadata hay converter? Tại sao chỉ đổi property thành JSON không giải quyết được?

**Câu hỏi nhanh:**

1. `contentType` và `contentEncoding` nằm ở basic properties hay trong body? Broker có tự validate JSON từ hai trường này không?
2. Sự khác nhau giữa mã hóa ký tự UTF-8 và nén GZIP là gì? Nếu cùng cần dùng cả hai, bạn sẽ viết contract như thế nào?
3. Vì sao dùng `new String(bytes)` có thể gây lỗi khi publisher và consumer chạy trên môi trường khác nhau?
4. Khi nào dùng `RabbitTemplate.send(...)` thay vì `convertAndSend(...)` để kiểm soát metadata?
5. Tại sao không nên retry ngay mãi với JSON sai schema? Cần chuẩn bị DLQ và khả năng replay như thế nào?
6. Publisher confirm thành công có bảo đảm `@RabbitListener` parse được JSON và commit database không?

## 13. Ghi nhớ và nguyên tắc triển khai

**`contentType` nói body thuộc dạng dữ liệu nào; `contentEncoding` mô tả cách biểu diễn/giải mã body theo quy ước; body là những byte thực tế được publisher tạo ra.** RabbitMQ chuyển thông điệp giữa exchange, queue và consumer mà không thay bạn chuyển đổi hay kiểm chứng ý nghĩa nghiệp vụ của payload. Để các dịch vụ Java/Spring AMQP tương tác bền vững, hãy chốt một contract có format, charset, compression, schema version, định danh và quy tắc lỗi rõ ràng; kiểm tra ngay tại consumer; xử lý sai định dạng bằng DLQ/cách ly phù hợp và dùng publisher confirm, acknowledgement, retry có giới hạn cùng idempotency cho các tình huống giao nhận bất đồng bộ.
