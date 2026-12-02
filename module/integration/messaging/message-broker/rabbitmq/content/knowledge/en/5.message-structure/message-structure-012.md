# Bảo vệ dữ liệu nhạy cảm trong body, header và nhật ký

Trong hệ thống nhắn tin bất đồng bộ sử dụng RabbitMQ, một message có thể đi từ ứng dụng Java/Spring AMQP qua **exchange**, **binding**, **queue**, đến consumer; nếu xử lý thất bại, nó có thể được retry, dead-letter hoặc lưu lại để kiểm tra. Những đường đi này hữu ích cho độ tin cậy nhưng cũng mở rộng phạm vi tồn tại của dữ liệu. Một payload chứa số điện thoại, token hoặc thông tin thanh toán không chỉ nằm trong bộ nhớ publisher: nó có thể hiện diện trên ổ đĩa broker, trong dead-letter queue, bản sao lưu, công cụ quản trị hoặc log ứng dụng.

Bài học thuộc chương **Cấu trúc thông điệp**, tập trung vào việc bảo vệ thông tin nhạy cảm tại **body, headers/properties và nhật ký**. Mục tiêu là xây dựng một hợp đồng message đủ thông tin cho routing, publisher confirm, consumer acknowledgement, retry và vận hành cluster, đồng thời hạn chế dữ liệu bí mật bị phát tán ngoài phạm vi được phép.

Sau bài này, bạn có thể:

- Nhận diện các bề mặt lộ dữ liệu trong đường đi của message RabbitMQ.
- Thiết kế body, AMQP properties và application headers theo nguyên tắc **tối thiểu hóa dữ liệu**.
- Phân biệt TLS, phân quyền broker, mã hóa payload ở ứng dụng và kiểm soát lưu trữ.
- Viết publisher/consumer Spring AMQP tránh vô tình ghi payload và thông tin nhạy cảm vào log.
- Xử lý dữ liệu trong retry, dead-letter, tracing, backup và các tình huống sự cố một cách có kiểm soát.

## 1. Những nơi dữ liệu nhạy cảm có thể xuất hiện

Message AMQP 0-9-1 không chỉ là body. Khi publisher gửi `basic.publish`, ứng dụng gửi **exchange**, **routing key**, **properties/headers** và dãy byte của **body**. RabbitMQ dùng exchange và binding để định tuyến message vào queue; consumer nhận body cùng các properties tương ứng. Broker thông thường không cần hiểu JSON hay giải mã dữ liệu nghiệp vụ trong body để định tuyến.

```mermaid
flowchart LR
    PUB["Publisher / Java - Spring AMQP"] -->|"Body + properties + headers"| EX["RabbitMQ exchange"]
    EX -->|"Routing key + binding"| Q["Queue"]
    Q --> C["Consumer"]
    Q -->|"Reject / TTL / delivery-limit tùy cấu hình"| DLX["Dead-letter exchange"]
    DLX --> DLQ["Dead-letter queue"]
    PUB -.-> LP["Log và trace của publisher"]
    C -.-> LC["Log và trace của consumer"]
    Q -.-> BK["Dữ liệu lưu trữ / bản sao / backup"]
    Q -.-> MGMT["Công cụ quản trị và quan sát"]
```

Sơ đồ mô tả các bề mặt có thể chứa hoặc tiết lộ dữ liệu. **Không phải mọi log hay metrics mặc định của RabbitMQ đều ghi toàn bộ payload**; rủi ro phụ thuộc cấu hình, plugin, quyền người dùng và cách ứng dụng ghi log. Tuy nhiên, khi ứng dụng tự in body hoặc khi người vận hành dùng công cụ đọc message, dữ liệu có thể đi ra ngoài đường xử lý nghiệp vụ.

| Bề mặt | Ví dụ dữ liệu nhạy cảm | Rủi ro |
| --- | --- | --- |
| **Message body** | Họ tên, email, số điện thoại, địa chỉ, số tài khoản, token | Người đọc queue hoặc bản sao dữ liệu có thể tiếp cận nội dung |
| **Application headers** | `Authorization`, `customerEmail`, `sessionId`, `accessToken` | Headers dễ bị ghi vào trace, debug dump, DLQ hoặc công cụ quản trị |
| **AMQP basic properties** | `messageId`, `correlationId`, `replyTo`, `userId`, `appId`, `type` | Identifier có thể vô tình là thông tin định danh hoặc tiết lộ cấu trúc nội bộ |
| **Exchange, routing key, tên queue/vhost** | `orders.customer-email@example.com` | Metadata định tuyến có thể bị ghi nhận trong log hoặc hệ thống quản trị |
| **Publisher/consumer logs** | `logger.info("message={}", message)` | Log aggregator nhân bản và lưu dữ liệu lâu hơn queue |
| **Tracing/APM** | Span attribute, baggage, error detail chứa payload | Dữ liệu bị gửi tới hệ thống quan sát ngoài phạm vi xử lý |
| **Retry/DLQ/quarantine** | Body gốc và nhiều properties | Dữ liệu tồn tại lâu hơn dự kiến, người vận hành có quyền đọc |
| **Disk, replica, snapshot, backup** | Message được lưu bền vững, dữ liệu sao chép | Tăng số bản sao và thời gian tồn tại, kể cả sau khi message đã ACK |

## 2. Xác định “nhạy cảm” theo dữ liệu và mục đích sử dụng

Trước khi mã hóa hoặc cấu hình TLS, cần biết message **thực sự phải mang dữ liệu gì**. Có thể chia thông tin thành những nhóm để đặt quy tắc:

| Nhóm dữ liệu | Ví dụ | Quy tắc đề xuất |
| --- | --- | --- |
| Bí mật truy cập | Mật khẩu, API key, refresh token, private key, session cookie | **Không đưa vào message** nếu tránh được; trao quyền bằng cơ chế chuyên dụng và vòng đời ngắn |
| Thông tin cá nhân | Email, địa chỉ, số điện thoại, định danh người dùng | Chỉ gửi thuộc tính thật sự cần; cân nhắc dùng ID tham chiếu hoặc mã hóa ở ứng dụng |
| Thông tin tài chính/sức khỏe | Thông tin thẻ, giao dịch, hồ sơ chuyên biệt | Giới hạn truy cập, lưu trữ và thời gian tồn tại theo yêu cầu của hệ thống/quy định áp dụng |
| Định danh kỹ thuật | `eventId`, `orderId`, `correlationId` | Dùng ID không tiết lộ nội dung; tránh ghép tên/email/điện thoại vào ID |
| Thông tin vận hành | `schemaVersion`, event type, kết quả xử lý, thời gian | Có thể ghi log theo danh sách cho phép, nhưng vẫn phải xem nguy cơ tái định danh |

Độ nhạy cảm phụ thuộc ngữ cảnh: một `orderId` có vẻ vô hại nhưng nếu tra được đơn hàng của một người chỉ từ ID đó, nó vẫn là dữ liệu cần kiểm soát. Việc **băm email** hoặc thay tên bằng ID không tự động làm dữ liệu trở thành vô danh; các giá trị có thể bị đoán, đối chiếu hoặc liên kết với hệ thống khác.

### Quy tắc chọn dữ liệu cho một event

Giả sử Order Service cần báo cho Billing Service rằng đơn hàng đã được tạo. Hai cách thiết kế:

**Payload dư thừa (nên tránh khi Billing không cần):**

```json
{
  "eventId": "evt-1001",
  "orderId": "O-1001",
  "customerEmail": "customer@example.invalid",
  "customerPhone": "+00-000-000-000",
  "shippingAddress": "Example Address",
  "paymentAccessToken": "DO-NOT-SEND-TOKENS"
}
```

**Payload tối thiểu, có hợp đồng rõ ràng:**

```json
{
  "eventId": "7d59d511-8b76-4ac6-b2da-050c70252e40",
  "eventType": "orders.created",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T03:00:00Z",
  "data": {
    "orderId": "O-1001"
  }
}
```

Ví dụ thứ hai dùng **ID thay cho thông tin cá nhân**. Khi Billing thật sự cần thông tin bổ sung, nó có thể truy vấn dịch vụ sở hữu dữ liệu bằng danh tính và quyền riêng, hoặc nhận một payload được giới hạn và bảo vệ theo hợp đồng. Dùng ID tham chiếu tạo thêm phụ thuộc availability của dịch vụ nguồn; cần thiết kế timeout, retry có giới hạn và quyền đọc tương ứng. Không nên chọn cách tham chiếu nếu yêu cầu nghiệp vụ đòi hỏi snapshot bất biến mà chưa có phương án phù hợp.

## 3. Body: bảo vệ nội dung trước, trong và sau khi gửi

### 3.1. Tối thiểu hóa và chuẩn hóa contract

Với mọi event, hợp đồng nên quy định **ai phát, ai nhận, mục đích, các trường được phép, thời hạn giữ, phiên bản schema, cách retry và quyền xem dữ liệu**. JSON, Avro hay Protobuf đều có thể chứa bí mật nếu schema cho phép quá nhiều trường. `contentType=application/json` và `contentEncoding=UTF-8` chỉ mô tả cách diễn giải byte; chúng **không bảo vệ tính bí mật**.

Không gửi nguyên đối tượng domain hoặc HTTP request chứa toàn bộ thông tin người dùng bằng cách serialize tự động mà chưa rà soát field. Một trường mới được thêm vào DTO/ORM entity có thể vô tình xuất hiện trong event và log. Hãy dùng **event DTO riêng**, khai báo rõ các trường xuất hiện trong thông điệp, và kiểm thử serializer không tạo thêm dữ liệu nhạy cảm.

### 3.2. TLS bảo vệ đường truyền; không đủ để che body khỏi broker

Khi cấu hình **AMQPS/TLS**, traffic giữa publisher và RabbitMQ, cũng như giữa RabbitMQ và consumer, được bảo vệ trên các kết nối tương ứng. Client phải kiểm tra **certificate chain và hostname** của server; TLS không có xác minh phù hợp có thể vẫn dẫn đến kết nối sai đích. Nếu có load balancer kết thúc TLS hoặc liên kết giữa các node, phải xác định rõ các chặng còn lại được bảo vệ như thế nào.

TLS **không tự mã hóa body ở cấp ứng dụng từ đầu đến cuối**. Broker xử lý message tại điểm kết thúc phiên mạng; message có thể được lưu ở queue, DLQ, disk hoặc bản sao. Người có quyền đọc message qua giao diện/API có thể xem payload ở dạng ứng dụng đã gửi. Chính sách mã hóa lưu trữ của host hoặc storage giúp giảm rủi ro đánh cắp thiết bị/bản sao vật lý, nhưng không ngăn người dùng hoặc tiến trình đã được cấp quyền truy cập broker đọc message.

| Cơ chế | Bảo vệ chính | Không tự bảo vệ |
| --- | --- | --- |
| TLS với xác minh certificate | Byte khi đi qua đường truyền được mã hóa | Nội dung sau khi endpoint giải mã, log của client, queue lưu trữ |
| Vhost/permissions/identity của RabbitMQ | Ai được cấu hình/truy cập tài nguyên theo quyền | Bí mật trong log, client bị xâm nhập, người có đủ quyền đọc message |
| Mã hóa volume/disk và backup | Dữ liệu khi thiết bị/bản sao lưu bị truy cập ở mức lưu trữ | Người có quyền truy cập logic và khóa đang hoạt động |
| Mã hóa payload ở ứng dụng | Giảm khả năng đọc body bởi trung gian không có khóa giải mã | Metadata/routing key/header không mã hóa, endpoint sau giải mã, log plaintext |
| Tối thiểu hóa dữ liệu | Giảm lượng thông tin có thể lộ ở mọi chặng | Dữ liệu còn được gửi nếu quyền hoặc bảo vệ bị cấu hình sai |

### 3.3. Khi nào cần mã hóa payload ở ứng dụng?

Nếu dữ liệu phải bí mật **ngay cả với các thành phần trung gian lưu hoặc chuyển message**, publisher có thể mã hóa body trước khi publish và consumer được phép mới giải mã. Cách này thường được gọi là *application-level payload encryption*; nó khác TLS ở chỗ broker không cần khóa giải mã plaintext.

Một thiết kế envelope encryption minh họa:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant K as Dịch vụ quản lý khóa
    participant R as RabbitMQ
    participant C as Consumer
    P->>K: Yêu cầu khóa / vật liệu mã hóa theo quyền
    K-->>P: Thông tin cần để mã hóa
    P->>P: Serialize và mã hóa body bằng AEAD
    P->>R: Publish ciphertext + metadata không bí mật
    R-->>C: Delivery ciphertext
    C->>K: Yêu cầu giải mã theo quyền
    K-->>C: Thông tin giải mã được phép
    C->>C: Xác thực tag, giải mã, validate schema
    C-->>R: ACK sau khi xử lý thành công
```

Hợp đồng mã hóa cần chỉ rõ:

1. **Thuật toán được thẩm định:** ví dụ AES-GCM qua thư viện mật mã tin cậy; dùng nonce duy nhất cho mỗi lần mã hóa với cùng khóa, thường nonce ngẫu nhiên 96 bit theo hướng dẫn triển khai. Tuyệt đối không tái sử dụng nonce với cùng khóa.
2. **Quản lý khóa:** dùng KMS/HSM hoặc hệ thống quản lý khóa thích hợp; khóa giải mã chỉ được cung cấp cho danh tính consumer có quyền. Không đưa khóa bí mật, access token hoặc private key vào header/body/log.
3. **Key identifier và version:** có thể gửi `keyId`, `algorithm`, `envelopeVersion` dạng **metadata không chứa bí mật** để consumer chọn đúng khóa và cách giải mã.
4. **Xác thực tính toàn vẹn:** dùng AEAD (ví dụ AES-GCM) để phát hiện sửa ciphertext/tag; nếu định tuyến, `eventType` hoặc schema version cần ràng buộc với nội dung, hãy tính đến **additional authenticated data (AAD)** theo contract mà cả hai phía cùng xác minh.
5. **Chính sách lỗi:** nếu sai khóa hoặc kiểm tra tag thất bại, không nên retry nóng liên tục; phân biệt sự cố KMS tạm thời với ciphertext hỏng hoặc message không được phép giải mã.
6. **Xoay khóa và backlog:** message trong queue hoặc DLQ có thể tồn tại khi khóa cũ đã hết thời hạn phát mới. Cần chính sách giải mã message cũ, thu hồi khóa, replay và xóa dữ liệu phù hợp.

Ví dụ hợp đồng message đã mã hóa, chỉ minh họa cấu trúc:

```text
exchange             = orders.events
routingKey           = orders.created
contentType          = application/octet-stream
header x-envelope-v  = 1
header x-algorithm   = AES-GCM
header x-key-id      = opaque-key-reference
body                 = nonce || ciphertext || authentication-tag
```

Định dạng `nonce || ciphertext || tag` chỉ là **một convention do ứng dụng định nghĩa**; thư viện có thể trả ciphertext kèm tag ở định dạng khác. Cần thống nhất cấu trúc byte và kích thước từng phần trong contract. Không thay giá trị `contentType` bằng `application/json` khi body thực tế là ciphertext trừ khi contract định nghĩa một **JSON envelope** chứa ciphertext được mã hóa phù hợp. Nếu nén trước khi mã hóa, phải giới hạn kích thước sau giải nén và cân nhắc nguy cơ lộ thông tin qua kích thước; không tự chế thuật toán mã hóa hoặc dùng mã hóa không xác thực.

**Điểm đánh đổi:** mã hóa payload làm hạn chế debug và can thiệp vào message tại broker; một số plugin/phương thức định tuyến phụ thuộc nội dung có thể không hoạt động như trước. Vì vậy, cần giữ **thông tin định tuyến tối thiểu, không nhạy cảm** ở ngoài body mã hóa và kiểm soát chặt ai được xem metadata đó.

## 4. Header và basic properties: không phải nơi cất bí mật

AMQP 0-9-1 có **basic properties** chuẩn như `contentType`, `contentEncoding`, `deliveryMode`, `priority`, `correlationId`, `replyTo`, `expiration`, `messageId`, `timestamp`, `type`, `userId`, `appId` và bảng **application headers** do publisher gắn thêm. Chúng thường hữu ích cho deserialization, tracing, routing hoặc tương quan yêu cầu/phản hồi.

Tuy nhiên, headers/properties cũng là một phần của message mà client, broker plugin hoặc công cụ quản trị có thể nhìn thấy tùy quyền. Chúng **không phải kho lưu bí mật**.

| Trường | Ví dụ nên dùng | Tránh dùng |
| --- | --- | --- |
| `messageId` | ID event ngẫu nhiên, ổn định khi retry | Số điện thoại, email, token, chuỗi ghép tên người |
| `correlationId` | ID truy vết ngẫu nhiên, không tiết lộ nghiệp vụ | JWT, session cookie, request header `Authorization` |
| `type` hoặc `eventType` | `orders.created`, tên sự kiện tổng quát | Thông tin khách hàng hoặc nội dung giao dịch chi tiết |
| `contentType`, `contentEncoding` | `application/json`, `UTF-8`, hoặc contract nhị phân | Giả vờ payload không nén khi body thực tế đã nén/mã hóa |
| `schema-version` | Số phiên bản hợp đồng, ví dụ `1` | Toàn bộ schema chứa dữ liệu khách hàng |
| `replyTo` | Queue phản hồi trong namespace phù hợp | Địa chỉ email hay URL chứa credential |
| `x-key-id` (ứng dụng tự định nghĩa) | Tham chiếu khóa không bí mật trong hợp đồng mã hóa | Khóa mã hóa thực tế hoặc bí mật truy cập KMS |

**Không sao chép nguyên HTTP headers sang AMQP headers.** Một request HTTP có thể mang `Authorization`, cookie, forwarded headers hoặc dấu vết người dùng. Đưa tất cả các header đó vào message không làm hệ thống an toàn hơn; nó khiến thông tin truy cập tồn tại lâu và tiếp cận được bởi nhiều consumer. Nếu cần truyền thông tin người dùng đã xác thực, hãy định nghĩa claim tối thiểu theo nghiệp vụ và kiểm chứng lại quyền ở consumer thay vì tin một chuỗi `role=admin` do message gửi tới.

### Routing key, tên queue và metadata cũng phải được thiết kế

Ví dụ tránh dùng routing key `orders.customer@example.invalid.created` hoặc tên queue chứa họ tên khách hàng. Routing key có thể xuất hiện trong log, trace, bảng binding, kết quả `basic.return`, hoặc thông tin dead-letter. Nên sử dụng các giá trị tổng quát như `orders.created` để route theo loại event, rồi đặt thông tin thực sự cần trong body theo chính sách bảo vệ tương ứng.

Nếu cần *tenant isolation*, đừng cho rằng một header `tenantId` tự động đảm bảo cách ly: consumer và broker phải kiểm soát quyền vhost/queue hoặc lớp authorization thích hợp. Một hệ thống dùng chung broker vẫn có thể yêu cầu vhost riêng, user riêng, encryption key riêng hoặc phân vùng hạ tầng tùy mức độ cô lập cần thiết.

## 5. Ví dụ Spring AMQP: publisher chỉ gửi dữ liệu được phép

Giả sử Order Service cần phát event `orders.created` cho Billing Service. Publisher tạo **event DTO tối thiểu**, không gửi thông tin thanh toán hay thông tin đăng nhập. Code dùng `RabbitTemplate.send(...)` để kiểm soát chính xác body và properties, phù hợp với hợp đồng JSON UTF-8.

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.util.Map;

@Service
public class SafeOrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;
    private final ObjectMapper mapper;

    public SafeOrderEventPublisher(RabbitTemplate rabbitTemplate,
                                   ObjectMapper mapper) {
        this.rabbitTemplate = rabbitTemplate;
        this.mapper = mapper;
    }

    public void publishOrderCreated(String eventId, String orderId)
            throws JsonProcessingException {
        // Chỉ serialize các trường được hợp đồng event cho phép.
        Map<String, Object> data = Map.of(
                "eventId", eventId,
                "eventType", "orders.created",
                "schemaVersion", 1,
                "data", Map.of("orderId", orderId));

        byte[] body = mapper.writeValueAsBytes(data);
        Message message = MessageBuilder.withBody(body)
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

Trong thực tế, `eventId` nên là ID không mang thông tin cá nhân, được **giữ ổn định qua retry/outbox**. Việc dùng JSON mapper ở đây biến dữ liệu thành byte; RabbitMQ không tự loại bỏ field bí mật nếu chúng đã bị serialize. Tùy contract, `orderId` cũng có thể được coi là dữ liệu cần bảo vệ; ví dụ chỉ dùng mã tham chiếu, không chứng minh việc gửi mọi order ID đều an toàn.

`MessageDeliveryMode.PERSISTENT` và durable queue hỗ trợ lưu message theo cơ chế tương ứng nhưng cũng làm tăng trách nhiệm bảo vệ dữ liệu lưu trữ. `send()` hoàn thành không đồng nghĩa message đã được consumer xử lý. Nếu yêu cầu độ tin cậy cao, cần cấu hình **publisher confirms**, xử lý **unroutable returns**, kiểm soát retry và quan sát trạng thái sự kiện.

### Một cấu hình Spring Boot minh họa kết nối có TLS

```yaml
# Giá trị chứng thư, secret và hostname phải đến từ cấu hình môi trường an toàn.
spring:
  rabbitmq:
    host: rabbitmq.internal
    port: 5671
    ssl:
      enabled: true
    publisher-confirm-type: correlated
    publisher-returns: true
```

Đây chỉ là **khung cấu hình minh họa**. Cần xác minh truststore/CA, certificate hostname verification, chính sách TLS, credentials, vhost, các tùy chọn của phiên bản Spring Boot và môi trường mạng thực tế. Không đặt mật khẩu hoặc private key dưới dạng văn bản rõ trong repository hay thông số log. Khi dùng `publisher-returns`, ứng dụng còn phải cấu hình `mandatory` và callback/trình xử lý return phù hợp nếu muốn phát hiện message không được route.

## 6. Ví dụ consumer: xác thực payload và ghi log có kiểm soát

Ở consumer, nhiệm vụ bảo mật không dừng tại việc đọc message. Payload là **đầu vào không đáng tin hoàn toàn**: có thể sai schema, quá lớn, chứa dữ liệu không cần thiết hoặc bị lỗi mã hóa. Đặt giới hạn dữ liệu, kiểm tra định dạng và chỉ ghi log trường được cho phép.

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class SafeOrderEventConsumer {
    private static final Logger log =
            LoggerFactory.getLogger(SafeOrderEventConsumer.class);
    private static final int MAX_BODY_BYTES = 64 * 1024;
    private final ObjectMapper mapper;

    public SafeOrderEventConsumer(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    @RabbitListener(queues = "billing.orders")
    public void handle(Message message) {
        String messageId = message.getMessageProperties().getMessageId();
        // messageId phải là ID không nhạy cảm theo contract của hệ thống.
        if (message.getBody().length > MAX_BODY_BYTES) {
            log.warn("Reject order event: reason=body_too_large size={}",
                    message.getBody().length);
            throw new AmqpRejectAndDontRequeueException("Payload exceeds limit");
        }
        if (!"application/json".equalsIgnoreCase(
                message.getMessageProperties().getContentType())) {
            log.warn("Reject order event: reason=unsupported_content_type");
            throw new AmqpRejectAndDontRequeueException("Unsupported format");
        }

        JsonNode event;
        try {
            event = mapper.readTree(message.getBody());
        } catch (JsonProcessingException ex) {
            // Không ghi body, parser source snippet hoặc exception chi tiết.
            log.warn("Reject order event: reason=invalid_json");
            throw new AmqpRejectAndDontRequeueException("Invalid JSON");
        }
        if (event == null || !event.hasNonNull("eventId")
                || !event.hasNonNull("data")) {
            log.warn("Reject order event: reason=invalid_schema");
            throw new AmqpRejectAndDontRequeueException("Invalid schema");
        }

        // Thực tế: validate version, độ dài/kiểu từng field, idempotency,
        // rồi thực hiện nghiệp vụ và commit trước khi ACK.
        log.info("Order event accepted: messageId={}", messageId);
    }
}
```

Ví dụ dùng **`AcknowledgeMode.AUTO`** mặc định thường gặp của listener container Spring AMQP: container ACK sau khi method hoàn thành bình thường; khi ném ngoại lệ, cách reject/requeue phụ thuộc container và error handler. `AmqpRejectAndDontRequeueException` nhằm đánh dấu lỗi không nên requeue khi được container xử lý tương ứng; message chỉ được dead-letter nếu queue/DLX được cấu hình phù hợp. Với **manual ACK**, cần xử lý `basicAck`/`basicNack` trên đúng channel và chỉ ACK sau khi công việc cần thiết được commit.

Đây là mã minh họa, chưa đủ cho production: cần validate schema toàn diện, giới hạn số field, độ sâu JSON và kích thước dữ liệu sau giải nén, xác thực vai trò của producer, bảo vệ dữ liệu được xử lý tiếp và tránh ghi log định danh không được phép. Nếu `messageId` bị producer đặt thành email hoặc access token trái contract, dòng log cuối vẫn có thể rò rỉ; do đó cần **xác minh/sinh identifier theo quy tắc** trước khi dùng cho quan sát, hoặc dùng trace ID mới của ứng dụng thay thế.

## 7. Ghi log và tracing: quan sát được mà không sao chép payload

### 7.1. Cơ chế rò rỉ phổ biến

Đoạn code sau **không phù hợp** nếu message có dữ liệu nhạy cảm:

```java
log.info("Received message: {}", message);
log.debug("Raw body: {}", new String(message.getBody()));
log.error("Failed to handle event, headers={}",
        message.getMessageProperties().getHeaders());
```

`Message.toString()`, dump headers, converter exception, HTTP client error, stack trace hoặc debug logging có thể vô tình ghi raw payload, auth header hay token; **khả năng và mức độ tùy thư viện/phiên bản**. Việc đổi từ `INFO` sang `DEBUG` không giải quyết rủi ro nếu debug được bật trong sự cố production và dữ liệu sau đó chuyển tới hệ thống thu thập log.

Một sự kiện log nên tập trung vào **trạng thái xử lý**, không chứa nội dung message:

```json
{
  "service": "billing-service",
  "event": "amqp_consume_failed",
  "queue": "billing.orders",
  "reasonCode": "INVALID_SCHEMA",
  "schemaVersion": 1,
  "payloadSizeBytes": 732,
  "retryCount": 2,
  "traceId": "opaque-random-trace-id"
}
```

Trường log nào được phép còn phụ thuộc mức độ nhạy cảm của hệ thống. `queue`, `traceId`, `schemaVersion` và kích thước message có thể tiết lộ hoạt động vận hành hoặc tạo khả năng liên kết người dùng, vì vậy chúng vẫn cần chính sách truy cập, retention và sampling.

### 7.2. Allowlist dữ liệu quan sát

Nên định nghĩa danh sách trường log **được phép ghi** theo từng loại event: tên sự kiện tổng quát, mã lỗi ổn định, thời gian xử lý, số retry, độ dài payload, ID truy vết không bí mật đã được kiểm tra. Tránh lưu `body`, toàn bộ `headers`, `Authorization`, cookie, secret, địa chỉ, email và dữ liệu thanh toán.

**Redaction/masking là lớp phòng vệ bổ sung**, không thay thế allowlist. Quy tắc regex khó phát hiện token định dạng mới, nested JSON hoặc chuỗi encoded; một giá trị đã bị hash vẫn có thể bị dò hoặc liên kết. Hãy kiểm tra cả **exception logging, MDC/log context, APM span attributes, OpenTelemetry baggage, HTTP instrumentation và tracing sampling** vì dữ liệu nhạy cảm có thể đi vào các đường này mà code nghiệp vụ không trực tiếp gọi logger.

### 7.3. Correlation ID và trace không đồng nghĩa dữ liệu công khai

`correlationId` và `traceId` phục vụ liên kết hành trình event. Nên dùng định danh ngẫu nhiên, không nhúng email/số điện thoại, đồng thời xác định phạm vi ai được tìm kiếm log theo ID. Không dùng request token, JWT, session cookie như một correlation ID. Nếu trace context được truyền qua AMQP headers, hãy **chỉ chuyển các trường tracing cho phép** theo định dạng thư viện hỗ trợ; không tự động đưa toàn bộ baggage hoặc HTTP request headers vào AMQP.

## 8. Dead-letter, retry và replay là các đường lưu dữ liệu mới

Khi consumer gặp lỗi, ứng dụng có thể `basic.nack`/`basic.reject`, dùng retry queue hoặc dead-letter exchange (DLX). Message dead-letter thường giữ body và nhiều thuộc tính liên quan, trong khi broker có thể bổ sung/thay đổi metadata dead-letter (chẳng hạn thông tin lịch sử được biểu diễn bằng `x-death` đối với các luồng AMQP 0-9-1). Vì vậy **đưa message vào DLQ không đồng nghĩa dữ liệu đã được ẩn hoặc làm sạch**.

| Giai đoạn | Nguy cơ | Kiểm soát phù hợp |
| --- | --- | --- |
| Queue chính | Payload tồn tại trong backlog, có thể được lưu bền vững | Giảm dữ liệu, phân quyền, bảo vệ host/storage, giới hạn TTL/quota phù hợp |
| Retry queue | Giữ nguyên dữ liệu trong thời gian trì hoãn, có thể tích lũy | TTL có chủ đích, giới hạn số lần retry, kiểm soát người được đọc |
| DLQ/quarantine | Người trực sự cố cần đọc message, dễ dump payload ra log/ticket | Dùng UI/CLI chỉ với quyền cần thiết, quy trình redaction, thời hạn lưu và replay rõ ràng |
| Replay | Message cũ có thể sai schema/khóa mã hóa đã xoay | Validate trước khi replay, kiểm tra quyền/phiên bản codec, idempotency |
| Backup/replica | Bản sao dữ liệu tồn tại ngoài queue đang chạy | Phân quyền backup, mã hóa lưu trữ, retention và xóa theo vòng đời |

**TTL hoặc việc ACK message không phải cam kết xóa ngay mọi bản sao vật lý**. Queue có thể chứa dữ liệu đã lưu, ổ đĩa có cơ chế cấp phát lại, replica và backup có vòng đời riêng. Muốn đáp ứng yêu cầu xóa dữ liệu, cần xét toàn bộ hệ thống bao gồm các bản sao, lịch lưu backup và log/tracing; chỉ xóa message khỏi queue đang xem là chưa đủ.

Đối với **quorum queue**, replica giúp tăng khả năng chịu lỗi node, nhưng cũng làm dữ liệu được phân phối đến nhiều thành viên theo cấu hình. Cơ chế consensus và publisher confirm phục vụ độ tin cậy, không tự cung cấp ẩn danh hoặc mã hóa body. Với classic queue, vấn đề kiểm soát quyền và lưu trữ vẫn hiện hữu dù chỉ một node giữ dữ liệu queue.

### Lỗi cố định và lỗi tạm thời cần được xử lý khác nhau

JSON sai schema, ciphertext bị sửa hoặc trường bảo mật bị cấm thường là lỗi **không thể chữa bằng requeue nóng**. Nên reject theo chính sách, ghi log mã lỗi an toàn và đưa vào DLQ/quarantine được kiểm soát hoặc loại bỏ theo chính sách. Database hoặc KMS tạm ngừng hoạt động có thể cần retry **có backoff và giới hạn**. Với KMS, phải phân biệt lỗi không truy cập được tạm thời với khóa bị thu hồi/không có quyền giải mã.

Không đưa message độc hại vào ticket/chat qua thao tác “copy payload để điều tra”; hãy ưu tiên ID truy vết, hash kiểm chứng có đánh giá rủi ro, metadata được lọc và môi trường kiểm tra có phân quyền.

## 9. Quyền broker, bảo mật cluster và công cụ quản trị

RabbitMQ hỗ trợ **authentication**, phân quyền theo **vhost/tài nguyên** và kết nối TLS. Các quyền AMQP tiêu biểu được phân thành quyền **configure, write, read** áp dụng theo mẫu tên resource phù hợp. Thiết kế tài khoản publisher chỉ có quyền cần để publish, tài khoản consumer chỉ có quyền cần để consume, và tài khoản quản trị/giám sát riêng. Đừng sử dụng cùng tài khoản quản trị cho tất cả service.

Một vhost tạo namespace và ranh giới quyền logic, nhưng **không thay thế cơ chế cô lập hệ điều hành, mạng hoặc mã hóa dữ liệu**. Nếu nhiều nhóm/tenant dùng chung cluster, phải xét cả quyền Management UI/API, người vận hành, plugin bổ sung và quyền đọc backup. Khi có publisher/consumer bên ngoài mạng nội bộ, dùng TLS xác minh đầu cuối phù hợp, giới hạn cổng bằng network policy/firewall và cơ chế quản lý secret.

### Các kiểm tra CLI an toàn

Các lệnh dưới đây giúp quan sát topology, consumer và trạng thái node mà **không yêu cầu in body của message**:

```bash
# Số message và consumer của các queue trong vhost mặc định.
rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers

# Các kết nối và tình trạng broker.
rabbitmqctl list_connections name state channels
rabbitmq-diagnostics status

# Kiểm tra cluster khi queue/consumer mất khả năng phục vụ.
rabbitmqctl cluster_status
```

Việc chạy lệnh cần quyền hệ thống phù hợp; tên cột hoặc tùy chọn CLI có thể thay đổi theo phiên bản. RabbitMQ Management UI và HTTP API, nếu bật, có thể cung cấp khả năng xem/đọc message cho người dùng có quyền tương ứng. Tránh thao tác *get messages* trực tiếp trên queue production nếu chưa hiểu các tùy chọn ACK/requeue, vì việc đọc có thể tác động tới trạng thái delivery. Khi cần điều tra message, nên dùng môi trường hoặc quy trình được kiểm soát để giảm ảnh hưởng nghiệp vụ và bảo vệ nội dung.

**Lưu ý về monitoring:** số message ready/unacknowledged, throughput, trạng thái connection và resource alarms là dữ liệu giám sát quan trọng nhưng không đòi hỏi ghi payload. Nếu plugin hoặc công cụ tracing có khả năng xuất nội dung message, cần tắt tính năng đó theo mặc định và xem xét quyền/scope riêng.

## 10. Tổ chức bảo vệ dữ liệu từ producer đến consumer

| Điểm kiểm soát | Publisher | RabbitMQ / vận hành | Consumer |
| --- | --- | --- | --- |
| Body | Chỉ serialize trường cần thiết, mã hóa nếu contract yêu cầu | Phân quyền, bảo vệ storage và backup | Validate schema, giới hạn kích thước, giải mã đúng quyền |
| Headers/properties | Allowlist metadata, không gắn token/PII | Giới hạn quyền xem và quản trị | Không tin headers không được xác thực; không log toàn bộ |
| Kết nối | TLS xác minh chứng thư, identity riêng | TLS listener, ACL, tách vhost và quyền | TLS + identity chỉ có quyền cần thiết |
| Log/tracing | Chỉ log trạng thái, ID đã kiểm tra | Retention/ACL/logging policy phù hợp | Mã lỗi an toàn, không dump body hoặc exception có nội dung nhạy cảm |
| Retry/DLQ | Giữ ID ổn định khi retry, không tăng dữ liệu | Giới hạn tồn đọng, phân quyền DLQ, quy trình replay | Phân loại lỗi, idempotency, ACK đúng thời điểm |
| Vòng đời dữ liệu | Công bố thời hạn giữ và quyền xử lý | TTL, backup retention, chính sách xóa và kiểm kê bản sao | Không lưu thêm payload không cần thiết |

### Checklist trước khi phát hành một loại event mới

1. **Contract:** mọi field của body và header đều có chủ sở hữu, mục đích và mức độ nhạy cảm được ghi rõ.
2. **Tối thiểu hóa:** không có password, API key, JWT hoặc dữ liệu cá nhân dư thừa; routing key/queue name không chứa thông tin định danh.
3. **Mã hóa:** xác định TLS cho từng chặng; nếu cần payload encryption, có key management, versioning và xử lý lỗi giải mã.
4. **Phân quyền:** account publisher/consumer và vhost chỉ có quyền cần; Management/monitoring tách quyền vận hành.
5. **Serialization:** kiểm tra `contentType`, `contentEncoding`, schema version, byte size và giới hạn sau giải nén.
6. **Observability:** kiểm tra log, trace, MDC, error handler, retry logs không in body/headers nhạy cảm.
7. **DLQ/replay:** có quyết định rõ message nào được dead-letter, ai xem được, khi nào xóa và cách replay an toàn.
8. **Thử nghiệm lỗi:** producer publish sai format, consumer ném ngoại lệ, mất connection trước ACK, publisher retry thiếu confirm, KMS tạm lỗi, node failover và backlog tăng.
9. **Dữ liệu tồn đọng:** xác định retention của queue, DLQ, log, trace, snapshot và backup; khả năng đáp ứng yêu cầu xóa.

## 11. Các tình huống thực hành

**Tình huống A — Token nằm trong header:** Publisher lấy HTTP request header `Authorization` rồi gắn nguyên vào AMQP message để Billing Service sử dụng lại. Khi message bị dead-letter, token xuất hiện ở công cụ debug. Giải pháp là loại bỏ token khỏi message, xác định lại quyền của Billing Service, dùng danh tính service hoặc cơ chế ủy quyền thích hợp và chỉ chuyển claim nghiệp vụ tối thiểu khi thực sự cần.

**Tình huống B — Body ít dữ liệu nhưng log quá nhiều:** Event chứa order ID và một địa chỉ nhận hàng. Consumer xử lý đúng rồi gọi `log.info("{}", message)`, khiến toàn bộ body bị chuyển tới log aggregator có thời hạn giữ một năm. TLS của RabbitMQ không bảo vệ bản sao trong log. Cần sửa logger thành allowlist, rà soát quyền truy cập log, retention và các bản sao đã phát sinh.

**Tình huống C — DLQ được xem bởi quá nhiều người:** Một queue nhận message chứa dữ liệu nhạy cảm bị lỗi định dạng, broker chuyển sang DLQ để debug. Dữ liệu được giữ lâu hơn queue chính, trong khi nhiều tài khoản vận hành có quyền đọc DLQ. Cần kiểm soát quyền DLQ và quy trình điều tra, chuẩn hóa mẫu payload synthetic cho bug report, giới hạn retention và quy trình xóa/replay.

**Tình huống D — Chỉ bật TLS:** Nhóm triển khai có TLS từ Java client tới broker nên kết luận không ai ngoài consumer có thể đọc payload. Kết luận này sai nếu nhân sự hoặc dịch vụ khác có quyền đọc queue, bản sao lưu hoặc Management API. Cần xét phân quyền logic, quản lý storage/backup và mã hóa payload ở ứng dụng nếu yêu cầu không cho broker/trung gian đọc plaintext.

**Tình huống E — Rotate khóa khi queue còn backlog:** Một batch message đã được mã hóa bằng khóa phiên bản cũ, nhưng khóa đó bị hủy ngay khi producer chuyển sang khóa mới. Consumer không thể giải mã message tồn đọng và replay từ DLQ cũng thất bại. Thiết kế khóa phải tính đến thời hạn tồn tại message và quy trình thu hồi/đổi khóa; khi khóa bị lộ, cần kế hoạch ứng phó riêng, không mặc định giữ khóa không giới hạn.

**Tình huống F — Consumer đã commit rồi mất ACK:** Broker giao lại message. Consumer phải dùng `eventId` ổn định để ngăn thao tác nghiệp vụ lặp lại; lưu dấu xử lý chỉ gồm dữ liệu cần thiết và bảo vệ bảng lưu dấu theo retention. Không log lại body đầy đủ trong mỗi lần redelivery chỉ để điều tra trùng lặp.

## 12. Câu hỏi tự kiểm tra

1. Body, application headers, AMQP basic properties và routing key có khác nhau không? Trường nào có thể vô tình chứa thông tin nhạy cảm?
2. Tại sao bật TLS không chứng minh body luôn bí mật với người có quyền truy cập RabbitMQ hoặc hệ thống backup?
3. Nếu chỉ cần báo `orders.created`, bạn sẽ chọn những field nào để thay việc gửi toàn bộ thông tin khách hàng?
4. Vì sao không nên đưa JWT hoặc HTTP `Authorization` header vào AMQP message, kể cả khi queue được khai báo durable và broker chạy trong mạng nội bộ?
5. Khi mã hóa payload bằng AES-GCM ở ứng dụng, những thông tin nào cần có để consumer giải mã, và những thông tin nào tuyệt đối không được đính kèm?
6. Message lỗi chuyển sang DLQ đã an toàn với dữ liệu nhạy cảm chưa? Những quyền, log và retention nào cần kiểm tra?
7. Có thể ghi log `correlationId` không? Điều kiện nào khiến ID này cũng trở thành dữ liệu cần bảo vệ?
8. Vì sao publisher confirm, consumer acknowledgement, quorum queue và idempotency phục vụ độ tin cậy nhưng không tự giải quyết bảo mật nội dung?
9. Khi consumer đọc JSON sai schema, vì sao việc requeue vô hạn vừa làm tăng tải vừa kéo dài thời gian tồn tại của dữ liệu nhạy cảm?

## 13. Ghi nhớ

**Bảo vệ message phải bắt đầu từ quyết định không gửi dữ liệu không cần thiết.** Body cần schema tối thiểu, kiểm tra đầu vào và mã hóa ở ứng dụng khi mức bảo mật yêu cầu; headers/properties và routing key chỉ chứa metadata không bí mật đã được thỏa thuận; log/tracing tập trung vào trạng thái và mã lỗi đã kiểm soát. TLS, phân quyền vhost/queue, quản lý khóa, retry, dead-letter, publisher confirm, consumer ACK, quản lý backup và vận hành cluster hỗ trợ những mục tiêu khác nhau. Chỉ khi nhìn toàn bộ vòng đời message, từ publish tới xử lý, redelivery và xóa bản sao, hệ thống RabbitMQ mới có thể vừa đáng tin cậy vừa hạn chế rò rỉ dữ liệu nhạy cảm.
