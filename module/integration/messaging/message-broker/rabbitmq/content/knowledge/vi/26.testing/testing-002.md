# Kiểm thử mã chuyển đổi dữ liệu và tính tương thích của thông điệp RabbitMQ

Trong một hệ thống nhắn tin bất đồng bộ, `order-service` có thể gửi sự kiện `orders.created` cho `billing-service` thông qua RabbitMQ. Cả hai ứng dụng đều chạy đúng, exchange và queue đều tồn tại, nhưng consumer vẫn lỗi nếu producer đổi `amountMinor` thành `amount`, gửi sai `contentType` hoặc thay một trường từ số nguyên sang chuỗi. Một thay đổi DTO tưởng như nhỏ có thể khiến **message đã lưu trong queue và DLQ không còn đọc được** sau khi triển khai phiên bản mới.

Vì vậy, kiểm thử RabbitMQ không chỉ là kiểm tra `basicPublish` hoặc `RabbitTemplate.convertAndSend` không ném lỗi. Cần kiểm tra **bytes được gửi, metadata AMQP, chuyển đổi JSON ↔ Java, hợp đồng dữ liệu và khả năng đọc message của nhiều phiên bản**. Bài này thuộc chương **Kiểm thử** của module RabbitMQ, sử dụng Java, Spring Boot/Spring AMQP và những kỹ thuật có thể áp dụng cho producer/consumer khác ngôn ngữ.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt kiểm thử **converter**, **schema/contract**, **tương thích phiên bản** và **tích hợp với broker**.
- Kiểm tra chính xác JSON body, `contentType`, `contentEncoding`, `messageId` và application headers.
- Viết JUnit 5 test cho `Jackson2JsonMessageConverter` và một message JSON **không có** header Java `__TypeId__`.
- Thiết kế golden fixtures và ma trận **backward/forward compatibility** cho sự kiện `orders.created`.
- Kiểm thử dữ liệu sai: malformed JSON, thiếu trường bắt buộc, sai kiểu, sai version và metadata không hợp lệ.
- Sử dụng Testcontainers để kiểm tra đường đi thực tế qua RabbitMQ, không phụ thuộc broker đang chạy trên máy phát triển.
- Đưa contract test vào CI, tránh rollout phá vỡ consumer cũ và hạn chế khả năng mất hoặc xử lý trùng message.

## 2. Những lớp kiểm thử cần có

`MessageConverter` của Spring AMQP chuyển Java object thành `org.springframework.amqp.core.Message`, gồm **body bytes** và **MessageProperties**. RabbitMQ route các bytes đó theo exchange, routing key và binding; broker **không đọc JSON để xác thực DTO**.

```mermaid
flowchart LR
    P["Producer DTO"] --> PC["JSON MessageConverter"]
    PC --> W["AMQP message<br/>body + properties + headers"]
    W --> X["Exchange / routing key"]
    X --> Q["RabbitMQ queue"]
    Q --> CC["Consumer JSON converter"]
    CC --> V["DTO + contract validation"]
    V --> B["Business handler"]
    U["Unit converter tests"] -.-> PC
    S["Contract/schema tests"] -.-> W
    I["Broker integration tests"] -.-> Q
    C["Compatibility tests"] -.-> CC
```

| Lớp kiểm thử | Cần chứng minh | Có cần RabbitMQ thật? | Ví dụ thất bại |
| --- | --- | :---: | --- |
| **Unit converter** | Object ↔ JSON bytes đúng; metadata được đặt đúng | Không | Serialize số tiền thành string ngoài ý muốn |
| **Contract/schema** | Message tuân thủ quy tắc trường, kiểu, version, giá trị | Không | `orderId` trống, `currency` sai định dạng |
| **Compatibility** | Producer/consumer phiên bản cũ và mới đọc được nhau theo cam kết | Không (có thể chạy thêm integration) | Consumer cũ không biết trường bắt buộc mới |
| **Cross-language** | JSON/AMQP metadata đọc được từ Java, Python, Node.js... | Có thể test codec trực tiếp hoặc qua broker | Phụ thuộc `__TypeId__` của Java |
| **Integration với broker** | Exchange, binding, queue, publisher và receiver phối hợp đúng | **Có** | Routing key sai, message không đến queue |
| **Resilience/end-to-end** | Retry, DLQ, confirm, acknowledgement, redelivery an toàn | **Có** | Message hỏng bị requeue vô hạn |

Không có một test duy nhất chứng minh toàn bộ bảng. Unit test converter có thể xanh trong khi broker không có binding; integration test publish thành công có thể xanh dù consumer mới không còn đọc message cũ.

## 3. Đặt hợp đồng message trước khi viết test

Ví dụ, `orders.created` có format JSON UTF-8 như sau:

```json
{
  "eventId": "d6b2bb70-a908-4f6b-9f9f-7087e00b0111",
  "eventType": "orders.created",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T07:00:00Z",
  "data": {
    "orderId": "ORD-1001",
    "amountMinor": 129900,
    "currency": "VND"
  }
}
```

Hợp đồng công khai phải nêu rõ những yếu tố sau:

| Yếu tố | Quy ước của ví dụ | Điều cần test |
| --- | --- | --- |
| Exchange/routing key | `orders.events` / `orders.created` | Có binding dẫn đến queue cần nhận |
| Body | UTF-8 JSON object | Parse được; không có Java serialization |
| `contentType` | `application/json` | Producer đặt đúng khi publish |
| `eventId` | UUID/string không rỗng | Giữ **nguyên** khi retry cùng sự kiện |
| `eventType` | `orders.created` | Consumer reject tên sự kiện khác |
| `schemaVersion` | `1` | Không âm thầm chấp nhận version không hỗ trợ |
| `occurredAt` | ISO 8601 UTC với timezone | Parse được, không phụ thuộc timezone máy |
| `data.orderId` | String không rỗng | Định danh đơn hàng không biến mất |
| `data.amountMinor` | Số nguyên không âm | Không sử dụng float cho số tiền |
| `data.currency` | ISO 4217, ví dụ `VND` | Đúng dạng và đơn vị đã quy ước |
| `messageId` | Trùng `eventId` hoặc có mapping rõ ràng | Dễ truy vết và idempotency |
| Headers | Không bắt buộc Java `__TypeId__` cho giao tiếp liên ngôn ngữ | Consumer có thể đọc raw JSON bên ngoài Spring |

Ví dụ `129900` với `currency=VND` là 129.900 VND theo quy ước VND có 0 chữ số thập phân. Với USD, `amountMinor=1299` sẽ là 12,99 USD. **Đơn vị tiền phải là quy tắc của contract**, không suy ra từ kiểu `long` hay tên trường một cách mơ hồ.

Trong thực tế, hợp đồng nên có một **golden fixture** JSON chuẩn, một schema version hóa (ví dụ JSON Schema) và mô tả hành vi khi message có trường không nhận diện hoặc version mới. Không coi tên Java package/class là API liên dịch vụ.

## 4. Mẫu DTO dùng cho các bài kiểm thử

Ví dụ sau sử dụng Java 17+ với `record` và **Spring AMQP 3.x** (`Jackson2JsonMessageConverter` / Jackson 2) để có một bộ test nhất quán. Với **Spring AMQP 4.x**, thay bằng `JacksonJsonMessageConverter` dựa trên Jackson 3 và điều chỉnh import Jackson tương ứng; không dùng lẫn hai thế hệ API trong một project.

**`OrderDataV1.java`**

```java
package com.example.contract;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

@JsonIgnoreProperties(ignoreUnknown = true)
public record OrderDataV1(
        String orderId,
        long amountMinor,
        String currency) {
}
```

**`OrderCreatedV1.java`**

```java
package com.example.contract;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

@JsonIgnoreProperties(ignoreUnknown = true)
public record OrderCreatedV1(
        String eventId,
        String eventType,
        int schemaVersion,
        String occurredAt,
        OrderDataV1 data) {
}
```

`@JsonIgnoreProperties(ignoreUnknown = true)` trong ví dụ là một **quyết định tương thích có chủ đích**: consumer v1 có thể bỏ qua trường JSON tùy chọn được thêm sau này. Không dùng annotation này để bỏ qua thiếu trường bắt buộc hoặc lờ đi version không hỗ trợ.

**`OrderEventValidator.java`**

```java
package com.example.contract;

import java.time.Instant;
import java.util.Currency;

public final class OrderEventValidator {
    private OrderEventValidator() {}

    public static void validate(OrderCreatedV1 event) {
        if (event == null
                || event.eventId() == null || event.eventId().isBlank()
                || !"orders.created".equals(event.eventType())
                || event.schemaVersion() != 1
                || event.occurredAt() == null
                || event.occurredAt().isBlank()
                || event.data() == null
                || event.data().orderId() == null
                || event.data().orderId().isBlank()
                || event.data().amountMinor() < 0
                || event.data().currency() == null) {
            throw new IllegalArgumentException("Invalid orders.created v1");
        }
        // Date-time và mã tiền không được coi là hợp lệ chỉ vì là String.
        Instant.parse(event.occurredAt());
        Currency.getInstance(event.data().currency());
    }
}
```

Đây là validator minh họa, chưa kiểm tra mọi ràng buộc nghiệp vụ (chẳng hạn độ dài, giới hạn số tiền hoặc sự tồn tại của đơn hàng). `Currency.getInstance` có thể nhận một số mã ISO không được hệ thống kinh doanh hỗ trợ; nếu chỉ chấp nhận `VND` và `USD`, cần kiểm tra allowlist riêng.

**Chú ý:** Khi Jackson deserialize số nguyên bị thiếu vào Java primitive `int` hoặc `long`, giá trị có thể trở thành `0` theo cấu hình mapper. Vì vậy, `long amountMinor` không tự chứng minh trường JSON `amountMinor` đã hiện diện. Một kiểm thử **required fields** phải thực hiện trên JSON Schema/JSON tree hoặc dùng DTO nullable/validation nghiêm ngặt phù hợp.

## 5. Unit test: dữ liệu Java chuyển sang JSON bytes và metadata

Đầu tiên kiểm tra converter **không cần broker**. Trong dự án dùng Spring Boot 3.x, thêm `spring-boot-starter-amqp` và `spring-boot-starter-test`; test sử dụng JUnit Jupiter và Jackson 2 do BOM quản lý.

**`OrderConverterTest.java`**

```java
package com.example.contract;

import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;

class OrderConverterTest {
    private final Jackson2JsonMessageConverter converter =
            new Jackson2JsonMessageConverter();
    private final ObjectMapper mapper = new ObjectMapper();

    private OrderCreatedV1 sample() {
        return new OrderCreatedV1(
                UUID.fromString(
                    "d6b2bb70-a908-4f6b-9f9f-7087e00b0111").toString(),
                "orders.created",
                1,
                "2026-11-28T07:00:00Z",
                new OrderDataV1("ORD-1001", 129900L, "VND"));
    }

    @Test
    void writesPortableJsonAndContentType() throws Exception {
        MessageProperties properties = new MessageProperties();
        properties.setMessageId(sample().eventId());

        Message outbound = converter.toMessage(sample(), properties);

        assertEquals(MessageProperties.CONTENT_TYPE_JSON,
                outbound.getMessageProperties().getContentType());
        assertEquals(sample().eventId(),
                outbound.getMessageProperties().getMessageId());

        String body = new String(
                outbound.getBody(), StandardCharsets.UTF_8);
        JsonNode json = mapper.readTree(body);

        assertEquals("orders.created",
                json.path("eventType").asText());
        assertEquals(1,
                json.path("schemaVersion").asInt());
        assertEquals("ORD-1001",
                json.path("data").path("orderId").asText());
        assertTrue(json.path("data").path("amountMinor").isIntegralNumber());
        assertEquals(129900L,
                json.path("data").path("amountMinor").asLong());
        assertEquals("VND",
                json.path("data").path("currency").asText());
    }

    @Test
    void roundTripWithinSameSpringConverter() {
        Message outbound =
                converter.toMessage(sample(), new MessageProperties());
        Object decoded = converter.fromMessage(outbound);

        assertInstanceOf(OrderCreatedV1.class, decoded);
        assertEquals(sample(), decoded);
    }
}
```

Những assertion có chủ đích:

1. So sánh **JSON tree** thay vì raw string, vì thứ tự key/format whitespace không phải ngữ nghĩa của JSON object.
2. Kiểm tra `amountMinor` thực sự là JSON integer; `"129900"` không giống `129900`.
3. Xác nhận `contentType` được converter thiết lập; `messageId` do producer/test quyết định, không nhất thiết do converter tạo.
4. Round-trip là kiểm thử hữu ích nhưng **chưa đủ**: hai phía cùng dùng một converter sai giống nhau vẫn có thể pass. Cần fixture độc lập từ contract.

Nếu trong hệ thống có custom `ObjectMapper`, phải dùng **đúng mapper production** trong test. Tạo mapper mặc định riêng trong test có thể bỏ qua naming strategy, custom serializer, module datetime hoặc các tùy chọn deserialization thực tế.

## 6. Kiểm tra raw JSON từ producer không dùng Spring

Một service Python/Node.js thường gửi JSON cùng `contentType=application/json`, nhưng **không gửi header Java `__TypeId__`**. Consumer có method `@RabbitListener(OrderCreatedV1 event)` có thể suy ra kiểu từ chữ ký listener, miễn là converter được cấu hình phù hợp.

Để kiểm thử cơ chế tương đương ở lớp converter, thiết lập **inferred argument type** trên `MessageProperties` của message test:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;

class ExternalProducerContractTest {
    private final Jackson2JsonMessageConverter converter =
            new Jackson2JsonMessageConverter();

    @Test
    void consumesPortableJsonWithoutJavaTypeHeader() {
        String rawJson = """
            {
              "eventId": "evt-101",
              "eventType": "orders.created",
              "schemaVersion": 1,
              "occurredAt": "2026-11-28T07:00:00Z",
              "data": {
                "orderId": "ORD-1001",
                "amountMinor": 129900,
                "currency": "VND"
              }
            }
            """;

        MessageProperties properties = new MessageProperties();
        properties.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        properties.setContentEncoding(StandardCharsets.UTF_8.name());
        properties.setInferredArgumentType(OrderCreatedV1.class);
        // Cố ý KHÔNG thêm __TypeId__.

        Message message = new Message(
                rawJson.getBytes(StandardCharsets.UTF_8), properties);
        OrderCreatedV1 event =
                (OrderCreatedV1) converter.fromMessage(message);

        assertEquals("ORD-1001", event.data().orderId());
        assertEquals(1, event.schemaVersion());
        OrderEventValidator.validate(event);
    }
}
```

`setInferredArgumentType(...)` mô phỏng thông tin kiểu mà listener method cụ thể có thể cung cấp cho converter, **không phải thuộc tính cần producer ngoài Spring gửi**. Trong các listener class-level với nhiều `@RabbitHandler` hoặc kiểu abstract/interface, cơ chế suy luận khác; có thể phải thiết lập type mapping/alias ổn định và contract test riêng.

Đừng để converter tùy tiện khởi tạo class chỉ vì message có header `__TypeId__` chứa tên class do publisher không đáng tin tự điền. Khi thật sự dùng type headers, giới hạn trusted packages hoặc mapping alias, đồng thời kiểm tra authorization ở vhost/producer. JSON hợp lệ vẫn có thể mang dữ liệu gây hại nếu business handler tin hoàn toàn vào payload.

## 7. Golden fixtures và kiểm thử tương thích phiên bản

Lưu các mẫu JSON **độc lập với mã converter** (ví dụ trong `src/test/resources/contracts/orders-created/` của dự án thực tế). Các fixture nên dùng ID, thời gian và giá trị **cố định** để test tái lập; không sinh ngẫu nhiên nội dung kỳ vọng trong mỗi lần chạy.

Giả sử có ba mẫu:

| Fixture | Ý nghĩa | Dùng để kiểm tra |
| --- | --- | --- |
| `orders-created-v1.json` | Hợp đồng gốc gồm các trường bắt buộc | Consumer mới đọc message cũ |
| `orders-created-v1-optional.json` | Cùng contract v1, thêm `data.couponCode` **tùy chọn** | Consumer cũ vẫn đọc được message mới |
| `orders-created-v2-breaking.json` | Một schema **mới**, ví dụ đổi cấu trúc `amountMinor` | Đảm bảo không âm thầm đọc sai như v1 |

Ví dụ JSON v1 với field tùy chọn mới nhưng **không phá contract**:

```json
{
  "eventId": "evt-102",
  "eventType": "orders.created",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T07:00:00Z",
  "data": {
    "orderId": "ORD-1002",
    "amountMinor": 250000,
    "currency": "VND",
    "couponCode": "WELCOME10"
  }
}
```

Để consumer phiên bản mới đọc được cả v1 cũ và v1 có field tùy chọn, tạo DTO mở rộng:

**`OrderDataExtended.java`**

```java
package com.example.contract;

public record OrderDataExtended(
        String orderId,
        long amountMinor,
        String currency,
        String couponCode) {
}
```

**`OrderCreatedExtended.java`**

```java
package com.example.contract;

public record OrderCreatedExtended(
        String eventId,
        String eventType,
        int schemaVersion,
        String occurredAt,
        OrderDataExtended data) {
}
```

Ở đây `schemaVersion=1` vẫn có thể giữ nguyên nếu team cam kết **thêm trường tùy chọn** là thay đổi tương thích trong một dòng schema; khi thay đổi phá vỡ, phải công bố version mới và test handler version riêng. Cách đánh số v1/v1.1/v2 là quyết định của contract, không tự suy ra từ tên Java class.

### Backward và forward compatibility

| Hướng kiểm thử | Định nghĩa | Kỳ vọng với `couponCode` tùy chọn |
| --- | --- | --- |
| **Backward**: consumer **mới** + message **cũ** | Consumer mới đọc được dữ liệu đã được producer phiên bản trước gửi | `couponCode == null`, các trường cũ còn đúng |
| **Forward**: consumer **cũ** + message **mới** | Consumer chưa nâng cấp vẫn đọc được dữ liệu producer mới gửi | Consumer bỏ qua `couponCode` có chủ đích |

**Thận trọng:** Forward compatibility không tự có chỉ nhờ JSON. Nếu consumer cũ cấu hình Jackson `FAIL_ON_UNKNOWN_PROPERTIES=true` và không có annotation bỏ qua field, việc thêm `couponCode` cũng có thể làm consumer cũ lỗi. Vì thế hai chiều phải được test với **cấu hình mapper của đúng phiên bản đang chạy**, không kiểm tra bằng mapper mới rồi suy diễn cho dịch vụ cũ.

### 7.1. Unit test tự động cho hai hướng tương thích

Đặt hai JSON ở phần trên vào:

```text
src/test/resources/contracts/orders-created-v1.json
src/test/resources/contracts/orders-created-v1-optional.json
```

Trong `orders-created-v1.json` dùng message mẫu ở phần 3; trong `orders-created-v1-optional.json` dùng message có `couponCode` ở phần 7.

```java
package com.example.contract;

import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import com.fasterxml.jackson.databind.ObjectMapper;

class OrderCompatibilityTest {
    private final ObjectMapper mapper = new ObjectMapper();

    private String fixture(String name) throws Exception {
        try (var stream = getClass().getResourceAsStream(
                "/contracts/" + name)) {
            assertNotNull(stream, "Missing contract fixture: " + name);
            return new String(
                    stream.readAllBytes(), StandardCharsets.UTF_8);
        }
    }

    @Test
    void newConsumerCanReadOldProducerMessage() throws Exception {
        String oldJson = fixture("orders-created-v1.json");

        OrderCreatedExtended decoded =
                mapper.readValue(oldJson, OrderCreatedExtended.class);

        assertEquals("ORD-1001", decoded.data().orderId());
        assertEquals(129900L, decoded.data().amountMinor());
        assertNull(decoded.data().couponCode());
    }

    @Test
    void oldConsumerCanReadCompatibleNewMessage() throws Exception {
        String newJson = fixture("orders-created-v1-optional.json");

        OrderCreatedV1 decoded =
                mapper.readValue(newJson, OrderCreatedV1.class);

        assertEquals("ORD-1002", decoded.data().orderId());
        assertEquals(250000L, decoded.data().amountMinor());
        OrderEventValidator.validate(decoded);
    }
}
```

Khi một producer phát ra **schemaVersion=2** có thay đổi phá vỡ, đừng chỉ kiểm tra Jackson vẫn parse được rồi kết luận tương thích. Consumer v1 trong ví dụ gọi `OrderEventValidator.validate(...)` sẽ **từ chối version khác 1**. Consumer có khả năng đọc nhiều version cần chọn decoder và handler phù hợp theo hợp đồng, không lặng lẽ ánh xạ field v2 sang semantics của v1.

### 7.2. Ma trận kiểm thử phát hành

| Producer | Consumer | Loại dữ liệu | Kỳ vọng |
| --- | --- | --- | --- |
| v1 | v1 | Hợp đồng v1 | Đọc và xử lý đúng |
| v1 | Bản mở rộng | Hợp đồng v1 không có `couponCode` | Đọc được; `couponCode=null` |
| Bản mở rộng | v1 | Thêm `couponCode` tùy chọn | Đọc được nếu old consumer cho phép unknown field |
| v2 breaking | v1 | Rename `amountMinor` → `amount` | **Không được** âm thầm xử lý sai |
| v2 breaking | v2 | Schema version mới hợp lệ | Đọc và validate theo v2 |
| Producer Python | Consumer Java | UTF-8 JSON, không `__TypeId__` | Đọc được bằng contract/target type cụ thể |
| Producer Java | Consumer ngoài Spring | JSON + metadata chuẩn | Đọc được, không cần biết Java FQCN |

Test phải chạy **trước khi** producer mới phát sự kiện mà consumer cũ chưa thể đọc. Với hệ thống nhiều replica, hãy tính cả giai đoạn **rolling deployment**, khi producer/consumer cũ và mới chạy cùng lúc, và các message cũ còn nằm trong queue hoặc DLQ.

## 8. Kiểm tra contract bằng JSON Schema

Jackson có thể tự ép kiểu hoặc gán giá trị mặc định trong một số cấu hình, vì vậy chỉ deserialize thành công **chưa phải** kiểm tra đầy đủ schema. Có thể dùng JSON Schema (ví dụ draft 2020-12) làm tài liệu máy đọc được và chạy validator độc lập trước hoặc cùng lúc với unit test.

Ví dụ một phần schema cho `orders.created` v1:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": [
    "eventId", "eventType", "schemaVersion", "occurredAt", "data"
  ],
  "properties": {
    "eventId": {
      "type": "string",
      "minLength": 1
    },
    "eventType": {
      "const": "orders.created"
    },
    "schemaVersion": {
      "const": 1
    },
    "occurredAt": {
      "type": "string",
      "format": "date-time"
    },
    "data": {
      "type": "object",
      "required": ["orderId", "amountMinor", "currency"],
      "properties": {
        "orderId": {
          "type": "string",
          "minLength": 1
        },
        "amountMinor": {
          "type": "integer",
          "minimum": 0
        },
        "currency": {
          "type": "string",
          "pattern": "^[A-Z]{3}$"
        },
        "couponCode": {
          "type": ["string", "null"]
        }
      },
      "additionalProperties": true
    }
  },
  "additionalProperties": true
}
```

Hai chỗ `additionalProperties: true` là quyết định **cho phép mở rộng tương thích**. Nếu hợp đồng chọn strict unknown-field policy, có thể đặt `false` nhưng phải đánh giá tác động forward compatibility khi thêm field. `format: date-time` đòi validator hỗ trợ/bật kiểm tra format theo cấu hình; không phải mọi JSON Schema implementation đều assert format mặc định.

Tự động hóa schema test cần một thư viện JSON Schema validator tương thích draft đã chọn. **RabbitMQ và `Jackson2JsonMessageConverter` không tự thực thi JSON Schema này**. Thực tế nên:

1. Đọc fixture JSON và validate theo version tương ứng.
2. Lấy JSON **do producer hiện tại thực sự serialize** và validate theo schema công khai.
3. Kiểm tra missing required property dù DTO primitive nhận giá trị mặc định.
4. Kiểm tra không phát sinh field nhạy cảm ngoài hợp đồng, chẳng hạn `internalPassword`.
5. Chạy contract test với cả các bộ JSON của producer/consumer cũ được hỗ trợ.

Ví dụ một message có `"amountMinor": "129900"` có thể được Jackson mặc định ép từ string sang số tùy cấu hình, nhưng JSON Schema `type: integer` sẽ **không chấp nhận**. Điều này rất quan trọng để bảo đảm consumer ngoài Java không phải đoán ý nghĩa dữ liệu.

## 9. Negative tests: converter phải thất bại đúng chỗ

Không chỉ kiểm thử input tốt. Một bộ test đáng tin cậy cần có input cố ý hỏng và xác định ứng dụng nên làm gì với mỗi trường hợp.

| Dữ liệu test | Lỗi cần phát hiện | Kỳ vọng |
| --- | --- | --- |
| `{"eventId":` | Malformed JSON | Conversion fail, không gọi business listener |
| JSON hợp lệ nhưng `contentType=text/plain` | Metadata sai, converter có thể trả raw bytes | Không âm thầm coi như DTO đúng |
| Thiếu `data.orderId` | Required-field violation | Reject/contract error |
| `"amountMinor":"129900"` | Wrong JSON type | Schema validator báo lỗi dù Jackson có thể coerce |
| `"amountMinor":-1` | Giá trị nghiệp vụ không hợp lệ | Validation fail |
| `schemaVersion=99` | Version không hỗ trợ | Không xử lý như v1 |
| `eventType=orders.cancelled` | Sai loại sự kiện | Reject hoặc route sang handler khác |
| `data.currency=null` | Trường bắt buộc `null` | Reject/validation error |
| UTF-8 chứa tiếng Việt | Lỗi charset/Unicode tiềm ẩn | Round-trip không mất ký tự |
| Header `__TypeId__` trỏ Java class lạ | Type spoofing | Không khởi tạo class không được phép |
| Message rất lớn | Giới hạn payload/bộ nhớ | Từ chối/giới hạn có kiểm soát |

### JUnit: malformed JSON phải bị báo lỗi

```java
package com.example.contract;

import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConversionException;

class InvalidMessageTest {
    private final Jackson2JsonMessageConverter converter =
            new Jackson2JsonMessageConverter();

    private Message incoming(String json, String contentType) {
        MessageProperties props = new MessageProperties();
        props.setContentType(contentType);
        props.setContentEncoding("UTF-8");
        props.setInferredArgumentType(OrderCreatedV1.class);
        return new Message(
                json.getBytes(StandardCharsets.UTF_8), props);
    }

    @Test
    void malformedJsonIsNotDeliveredAsDto() {
        Message message = incoming(
                "{\"eventId\": ", MessageProperties.CONTENT_TYPE_JSON);

        assertThrows(MessageConversionException.class,
                () -> converter.fromMessage(message));
    }

    @Test
    void unsupportedContentTypeDoesNotSilentlyYieldExpectedDto() {
        String validBody = """
            {
              "eventId":"evt-1", "eventType":"orders.created",
              "schemaVersion":1,
              "occurredAt":"2026-11-28T07:00:00Z",
              "data":{"orderId":"ORD-1","amountMinor":1200,
                      "currency":"VND"}
            }
            """;
        Object decoded = converter.fromMessage(
                incoming(validBody, "text/plain"));

        assertFalse(decoded instanceof OrderCreatedV1,
                "Unexpected DTO with unsupported content type");
    }
}
```

Đoạn test nêu hành vi thường gặp của `Jackson2JsonMessageConverter` ở Spring AMQP 3.x khi content type **không** được nhận diện là JSON: trả payload thô thay vì parse như DTO. Tùy cấu hình và phiên bản, ứng dụng có thể áp dụng converter khác hoặc tùy chọn `assumeSupportedContentType`. Vì vậy test phải được chạy với **converter thực tế** đang dùng và kỳ vọng được định nghĩa rõ từ contract.

**Phân biệt hai dạng lỗi:** JSON không parse được thường ném `MessageConversionException`; trường hợp JSON body được đọc thành object nhưng argument của `@RabbitListener` không ánh xạ được có thể lỗi ở **Spring Messaging method argument conversion**. Cả hai đều có thể xảy ra **trước khi listener method được gọi**.

### Validation test cho dữ liệu sai nghiệp vụ

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class OrderContractValidationTest {
    @Test
    void unknownVersionIsRejectedEvenWhenDtoCanBeCreated() {
        OrderCreatedV1 event = new OrderCreatedV1(
                "evt-200", "orders.created", 99,
                "2026-11-28T07:00:00Z",
                new OrderDataV1("ORD-200", 1000, "VND"));

        assertThrows(IllegalArgumentException.class,
                () -> OrderEventValidator.validate(event));
    }

    @Test
    void negativeAmountIsRejected() {
        OrderCreatedV1 event = new OrderCreatedV1(
                "evt-201", "orders.created", 1,
                "2026-11-28T07:00:00Z",
                new OrderDataV1("ORD-201", -1, "VND"));

        assertThrows(IllegalArgumentException.class,
                () -> OrderEventValidator.validate(event));
    }
}
```

Test này không thay thế JSON Schema required-field test. Đặc biệt, **một giá trị bằng 0 có thể hợp lệ**, nhưng JSON thiếu `amountMinor` cũng có thể bị map về 0 nếu dùng `long`; cần kiểm tra sự **hiện diện** của trường tại tầng JSON hoặc thay DTO/mapper sang kiểu nullable và bật strict validation.

## 10. Integration test với RabbitMQ thật bằng Testcontainers

Unit test không phát hiện được exchange sai loại, binding thiếu hoặc message không đến queue. Một bài integration test dùng **RabbitMQ container độc lập** cho phép kiểm tra định tuyến và metadata trên **AMQP thật**, không phụ thuộc localhost có broker hay không.

Điều kiện môi trường:

- JUnit 5, `spring-amqp`, Jackson converter đúng version.
- Testcontainers với module RabbitMQ và JUnit Jupiter, Docker/Podman phù hợp.
- Một Docker image RabbitMQ được pin/kiểm soát theo version trong CI (ví dụ nhánh 4.x).
- Mỗi test có queue riêng để tránh dữ liệu tồn lưu từ lần chạy khác.

Ví dụ sau dùng **Spring AMQP 3.x**, `org.testcontainers.containers.RabbitMQContainer` và `CachingConnectionFactory`. Nó không yêu cầu khởi động toàn bộ Spring Boot application context:

```java
package com.example.contract;

import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
class OrderRabbitIntegrationTest {
    @Container
    static final RabbitMQContainer broker = new RabbitMQContainer(
            DockerImageName.parse("rabbitmq:4-management"));

    @Test
    void routesJsonWithExpectedMetadata() throws Exception {
        CachingConnectionFactory factory =
                new CachingConnectionFactory(broker.getHost());
        factory.setPort(broker.getAmqpPort());
        factory.setUsername(broker.getAdminUsername());
        factory.setPassword(broker.getAdminPassword());

        try {
            String exchangeName = "it.orders.events";
            String queueName = "it.orders." + UUID.randomUUID();
            String routingKey = "orders.created";

            TopicExchange exchange =
                    new TopicExchange(exchangeName, true, false);
            Queue queue = new Queue(queueName, false, false, true);
            Binding binding = BindingBuilder.bind(queue)
                    .to(exchange).with(routingKey);

            RabbitAdmin admin = new RabbitAdmin(factory);
            admin.declareExchange(exchange);
            admin.declareQueue(queue);
            admin.declareBinding(binding);

            RabbitTemplate template = new RabbitTemplate(factory);
            template.setMessageConverter(
                    new Jackson2JsonMessageConverter());

            OrderCreatedV1 event = new OrderCreatedV1(
                    "evt-integration-1", "orders.created", 1,
                    "2026-11-28T07:00:00Z",
                    new OrderDataV1("ORD-300", 4000, "VND"));

            template.convertAndSend(
                    exchangeName, routingKey, event, message -> {
                        message.getMessageProperties()
                                .setMessageId(event.eventId());
                        return message;
                    });

            Message received = template.receive(queueName, 5_000L);
            assertNotNull(received, "Expected a routed message");
            assertEquals("application/json",
                    received.getMessageProperties().getContentType());
            assertEquals(event.eventId(),
                    received.getMessageProperties().getMessageId());

            String rawJson = new String(
                    received.getBody(), StandardCharsets.UTF_8);
            assertEquals("ORD-300",
                    new ObjectMapper().readTree(rawJson)
                            .path("data").path("orderId").asText());
        } finally {
            factory.destroy();
        }
    }
}
```

**Giới hạn của ví dụ:** `receive(...)` lấy message trực tiếp bằng `basic.get` thay vì chạy `@RabbitListener`. Nó kiểm tra **publish → exchange → binding → queue → receive** và metadata; nó **không chứng minh** listener container được cấu hình đúng, lỗi conversion xảy ra trước invocation hay manual ack xử lý chính xác. Cần thêm các bài test listener với container thật nếu các đặc tính đó là yêu cầu.

Với Testcontainers, không dùng `Thread.sleep(3000)` để đoán thời điểm message đã đến. `RabbitTemplate.receive(queueName, timeout)` hoặc cơ chế chờ có deadline giúp test rõ điều kiện dừng. Nếu cần kiểm tra một `@RabbitListener` bất đồng bộ, dùng `CountDownLatch` hoặc Awaitility với **timeout hữu hạn**, không dùng sleep cố định.

Trong CI nên **pin image bằng version/digest cụ thể** thay vì dùng tag chuyển động `rabbitmq:4-management` như ví dụ minh họa, để kết quả tái lập và nâng cấp broker có kiểm soát.

## 11. Kiểm thử message lỗi, DLQ và semantics giao nhận

Đối với một `@RabbitListener(OrderCreatedV1 event)`, message JSON hỏng có thể gây lỗi converter **trước khi method chạy**. `ConditionalRejectingErrorHandler` mặc định của Spring AMQP thường xem `MessageConversionException` là lỗi fatal và reject với `requeue=false`. Nếu queue có DLX hợp lệ, broker có thể chuyển message sang DLQ.

Hãy tạo những kịch bản integration test riêng:

| Trường hợp | Dữ liệu/điều kiện | Assertion phải có |
| --- | --- | --- |
| Message hợp lệ | JSON/metadata đúng | Listener chạy; kết quả nghiệp vụ đúng; ack đúng thời điểm |
| JSON hỏng | Body không parse được, `application/json` | Business method **không** được gọi; message vào DLQ nếu đã cấu hình |
| Sai version | `schemaVersion=99` | Consumer không ghi nghiệp vụ; được cách ly theo chính sách |
| Database tạm lỗi | Handler ném exception tạm thời | Retry có giới hạn; không mất/không nhân đôi kết quả |
| Consumer crash trước ack | Đã nhận nhưng chưa ack | Broker có thể redeliver; idempotency ngăn ghi trùng |
| Publisher confirm bị mất | Broker có thể đã nhận message | Producer retry có thể tạo duplicate; `eventId` không đổi |
| Message không route | Exchange tồn tại, binding không khớp | `mandatory=true` gây return; không chỉ kiểm tra publisher confirm |
| DLQ thiếu binding | Reject không requeue | Test phát hiện đường dead-letter bị lỗi thay vì ngộ nhận đã lưu |

Một số lưu ý quan trọng:

- **DLQ không được tạo tự động bởi MessageConverter.** Bạn phải khai báo/policy dead-letter exchange, queue và binding đúng.
- **Reject không requeue** không bảo đảm message đã tới DLQ nếu topology/broker không hỗ trợ route cần thiết.
- **Publisher confirm** không chứng minh consumer đã xử lý thành công hoặc message đã đến đúng queue nghiệp vụ.
- **Consumer ack** sau xử lý không tạo exactly-once nếu broker đã có khả năng giao lại message khi connection lỗi.
- Kiểm thử idempotency phải đặt **cùng một `eventId`** trong hai lần delivery và xác nhận chỉ có một bản ghi nghiệp vụ.

Nếu có quorum queue, có thể test thêm broker delivery limit, nhưng đừng nhầm `x-delivery-count` với số lần retry nội bộ của Spring interceptor. Với thử nghiệm xử lý message độc hại, dùng vhost/queue test riêng; không đưa malformed payload vào hệ thống production.

## 12. Kiểm thử hai phía khi có nhiều ngôn ngữ hoặc nhiều team

Để một service Python có thể giao tiếp với consumer Java:

1. Producer **không** cần biết tên class `com.example.contract.OrderCreatedV1`.
2. Hai bên cùng biết JSON Schema, `eventType`, `schemaVersion`, encoding và quy ước metadata.
3. Java consumer có DTO concrete hoặc mapper alias ổn định, không tin cậy header type tùy ý.
4. Mỗi bên kiểm thử **golden JSON do bên còn lại công bố**, ngoài test encode/decode của chính mình.

Một cách tổ chức contract suite là lưu:

```text
contracts/
  orders.created/
    v1/
      schema.json
      valid/
        order-created-basic.json
        order-created-with-coupon.json
      invalid/
        missing-order-id.json
        amount-as-string.json
        unsupported-version.json
    v2/
      schema.json
      valid/
        order-created-v2-basic.json
```

Đây là **minh họa cấu trúc hợp đồng**, không phải một yêu cầu phải tạo tất cả file khi mới bắt đầu. Ở dự án nhiều service, package contract có thể nằm trong repository chung, artifact được version hóa hoặc schema registry; tránh để mỗi service tự sửa một bản JSON Schema riêng mà không có kiểm tra chéo.

### So sánh byte-level và semantic-level

| Mục đích | Cách so sánh | Lý do |
| --- | --- | --- |
| Kiểm tra ký tự và charset | Decode raw bytes bằng UTF-8; assert nội dung unicode | Phát hiện mojibake, sai encoding |
| Kiểm tra JSON object | Parse thành JSON tree, so field và kiểu | Thứ tự key/whitespace không quan trọng |
| Kiểm tra `BigDecimal`/số tiền | Assert JSON number/scale và quy ước đơn vị | Tránh drift do float hoặc đổi sang string |
| Kiểm tra `occurredAt` | Parse ISO 8601 và so instant | Tránh phụ thuộc timezone JVM |
| Kiểm tra chữ ký/hashing body | So bytes **canonicalized** hoặc bytes thực tế theo thỏa thuận | Khi chữ ký phụ thuộc bytes, key order/whitespace lại quan trọng |
| Kiểm tra application headers | So key, type, value | Headers exchange có thể match khác nếu sai kiểu |

Nếu giao thức sử dụng ký số hoặc hash trên body, không được tự chuẩn hóa lại JSON theo ý riêng ở consumer: hai cách serialize hợp lệ về mặt JSON có thể khác bytes. Phải thống nhất quy trình canonicalization hoặc dùng nguyên bytes được ký.

### Những thay đổi rất dễ làm hỏng tích hợp

- Đổi tên field `orderId` thành `order_id` sau khi bật naming strategy mới.
- Thay `long` bằng `double`/`float` rồi làm tròn số tiền.
- Đổi từ thời gian UTC `2026-11-28T07:00:00Z` sang local time không timezone.
- Đổi từ `contentType=application/json` sang `text/plain`.
- Bỏ các header do một consumer khác đang dùng để route qua headers exchange.
- Thêm một Java `__TypeId__` mới rồi tưởng consumer cũ không cần cập nhật.
- Dùng `null` thay cho trường vắng mặt trong khi hợp đồng phân biệt hai trạng thái.
- Deploy producer mới trước khi consumer cũ đã hỗ trợ schema mới, trong lúc queue/DLQ vẫn còn message phiên bản trước.

## 13. Đưa kiểm thử contract vào CI/CD

Một pipeline kiểm tra message có thể chia theo độ nhanh và mức phụ thuộc môi trường:

| Thứ tự | Bước CI | Điều kiện pass |
| --- | --- | --- |
| 1 | Unit test JSON converter | Body, metadata, byte encoding đúng |
| 2 | JSON Schema validation | Các fixture valid pass; invalid bị từ chối |
| 3 | Compatibility matrix | Old producer/new consumer và new producer/old consumer đúng cam kết |
| 4 | Cross-language fixture tests | Java/Python/Node.js đọc cùng JSON chuẩn |
| 5 | Testcontainers integration | Broker route tới queue, contentType/properties đúng |
| 6 | Negative integration | Malformed message không gọi business handler; DLQ có message |
| 7 | Reliability/rollout test | Retry/redelivery không nhân đôi nghiệp vụ, xử lý message cũ sau nâng cấp |

Đừng chỉ chạy integration test trong môi trường staging sau khi đã merge: **compatibility unit/contract tests nên chặn thay đổi phá hợp đồng ngay ở pull request**. Những test khởi động broker thật nên chạy trong CI có hỗ trợ container, với version RabbitMQ được quản lý.

### Thử nghiệm rolling upgrade

Đối với hệ thống cần hoạt động liên tục:

1. Giữ consumer phiên bản cũ chạy và đẩy vào queue những fixture từ producer mới.
2. Chạy consumer phiên bản mới với fixture producer cũ, bao gồm message tồn kho/DLQ.
3. Kiểm tra khi một phần replica đã nâng cấp còn phần khác chưa nâng cấp.
4. Kiểm tra rollback: producer mới đã gửi message; consumer được rollback về bản cũ có xử lý đúng không?
5. Giữ chính sách replay cho message lỗi và bảng tương thích trong thời gian hỗ trợ version.

Nếu producer mới thêm một field **bắt buộc** mà consumer cũ không hiểu, triển khai **consumer đọc được cả hai định dạng trước** rồi mới phát message mới là một chiến lược giảm rủi ro. Với thay đổi phá vỡ lớn, cân nhắc routing key/event type hoặc queue riêng cho `v2` thay vì thay đổi âm thầm body của `v1`.

## 14. Bài thực hành: xây dựng một bộ kiểm thử có thể tin cậy

**Chuẩn bị:** Java 17+, JUnit 5, Spring AMQP 3.x hoặc 4.x theo BOM dự án, Jackson converter tương ứng và RabbitMQ Testcontainers nếu chạy tích hợp. Các ví dụ Java trong bài dùng **Spring AMQP 3.x/Jackson 2**. Không dùng broker, queue hoặc DLQ production để gửi input lỗi.

### Thực hành A — Kiểm thử converter hoàn toàn offline

1. Tạo các `record` `OrderDataV1`, `OrderCreatedV1` và validator như phần 4.
2. Tạo `OrderConverterTest`, kiểm tra `contentType`, `messageId`, JSON tree và round-trip.
3. Thay `amountMinor` từ `long` sang `String` trong DTO phiên bản thử nghiệm; quan sát test JSON number có phát hiện thay đổi không.
4. Thử chuỗi Unicode như `"Đơn hàng số 01"` trong một field được bổ sung vào contract thử nghiệm; xác nhận UTF-8 round-trip.
5. Gửi raw JSON không có `__TypeId__` theo phần 6; xác nhận converter vẫn deserialize được khi target type đã biết.

### Thực hành B — Ma trận tương thích

1. Tạo hai fixture v1 và v1 có `couponCode` tùy chọn.
2. Chạy hai hướng `OrderCompatibilityTest`; ghi lại kết quả.
3. Tạm bỏ `@JsonIgnoreProperties(ignoreUnknown=true)` ở DTO v1 và bật strict unknown-field handling. Quan sát vì sao old consumer có thể fail khi gặp field mới.
4. Tạo v2 **phá hợp đồng** (đổi `amountMinor` thành `amount`). Xác nhận validator/schema từ chối việc cố đọc v2 như v1.
5. Thiết kế một kế hoạch triển khai không khiến consumer cũ nhận nhầm message v2.

### Thực hành C — Negative cases

1. Dùng `InvalidMessageTest` với JSON sai syntax.
2. Thử `contentType=text/plain` và kiểm tra khác biệt giữa lỗi converter và lỗi method argument.
3. Test thiếu `data.orderId`, `amountMinor` là string, `schemaVersion=99`, `occurredAt` sai format.
4. Kiểm tra **sự hiện diện** của required field bằng schema/tree; không dựa duy nhất vào primitive Java nhận giá trị mặc định.
5. Đưa vào một header `__TypeId__` không hợp lệ trên vhost test và xác minh consumer không tin tùy ý vào class name của publisher.

### Thực hành D — RabbitMQ integration và xử lý lỗi

1. Chạy `OrderRabbitIntegrationTest` với Testcontainers; xác nhận raw message từ queue đúng schema/metadata.
2. Viết một `@RabbitListener` cùng converter, có `CountDownLatch` để kiểm chứng invocation.
3. Khai báo DLX/DLQ trên queue test. Gửi malformed JSON, xác nhận method nghiệp vụ **không** được gọi và message đến DLQ.
4. Gửi cùng `eventId` hai lần và xác nhận một unique constraint/idempotency guard ngăn tạo hai bản ghi.
5. Tắt consumer hoặc broker khi chưa ack, sau đó cho chạy lại và kiểm tra behavior của redelivery.
6. Nếu ứng dụng dùng quorum queue và retries, kiểm tra broker delivery limit **riêng** với retry interceptor của Spring.

**Tiêu chí hoàn thành:** Một thay đổi phá hợp đồng phải làm ít nhất một test thất bại với thông báo rõ ràng; test thành công phải chứng minh đúng bytes/metadata/semantics và integration phải dùng vhost hoặc queue test cô lập.

## 15. Checklist kiểm thử trước khi phát hành

| Câu hỏi kiểm tra | Đạt khi |
| --- | --- |
| Producer thực sự gửi JSON bytes đúng hợp đồng? | JSON tree/Schema test pass |
| `contentType` và UTF-8 có nhất quán? | Assertion trên `MessageProperties` và raw bytes pass |
| DTO Jackson có phụ thuộc type header Java không? | Fixture ngoài Spring không có `__TypeId__` vẫn được consumer hỗ trợ đọc |
| Message v1 cũ còn đọc được sau khi nâng consumer? | Backward compatibility tests pass |
| Message mới tương thích có làm consumer cũ hỏng không? | Forward compatibility tests pass theo cam kết |
| Version phá vỡ có bị xử lý nhầm thành version cũ không? | Validator/handler từ chối hoặc chọn decoder đúng |
| Trường bắt buộc thiếu có bị phát hiện không? | Schema validation fail đúng |
| JSON lỗi có gây requeue vô hạn không? | Pre-listener failure được xử lý và DLQ có xác minh |
| Exchange/queue/binding đúng? | Testcontainers route tới queue đích |
| Publisher confirm có bị hiểu nhầm là consumer ack không? | Test tách publish/routing/consume thành các assertion riêng |
| Redelivery có tạo tác động nghiệp vụ trùng không? | Idempotency test pass |
| Test có chạy ổn định trong CI? | Fixtures cố định, timeout hữu hạn, broker/container version được quản lý |

## 16. Câu hỏi tự kiểm tra

1. Vì sao round-trip `toMessage` → `fromMessage` pass vẫn chưa chứng minh giao tiếp giữa Java và Python tương thích?
2. Nêu sự khác nhau giữa unit test converter và integration test với RabbitMQ thật.
3. `contentType`, `messageId`, `__TypeId__`, exchange và routing key nằm ở những phần nào của message/publish?
4. Vì sao so sánh JSON tree đáng tin cậy hơn so sánh raw JSON string trong phần lớn contract tests?
5. `"amountMinor":129900` có cùng kiểu dữ liệu JSON với `"amountMinor":"129900"` không?
6. Thêm `couponCode` tùy chọn có luôn tương thích với mọi consumer cũ không? Điều gì quyết định?
7. Backward compatibility và forward compatibility khác nhau ở phiên bản producer/consumer nào?
8. Vì sao dùng `long amountMinor` có thể che việc thiếu trường JSON `amountMinor`?
9. Một producer ngoài Spring có cần gửi `__TypeId__=com.example.OrderCreatedV1` không?
10. Khi JSON sai syntax, tại sao `try/catch` bên trong `@RabbitListener` không bắt được lỗi?
11. Reject không requeue có bảo đảm message tồn tại trong DLQ không?
12. Sau khi consumer ack bị mất do connection đứt, điều gì ngăn ghi nghiệp vụ trùng?
13. Nếu Testcontainers test xanh nhưng consumer production không đọc được message cũ, bạn cần bổ sung loại test nào?
14. Khi triển khai schema v2 phá hợp đồng, vì sao phải kiểm tra cả queue hiện tại, DLQ và rollback?

## Tài liệu tham khảo

- [Spring AMQP — Message Converters](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html): converter, `contentType`, Jackson/type mapping và xử lý charset.
- [Spring AMQP — Message Conversion for Annotated Methods](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/conversion.html): inferred argument type và hai giai đoạn chuyển đổi của `@RabbitListener`.
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): lỗi chuyển đổi trước listener, fatal exception và reject/requeue.
- [Spring Boot — Testing With Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): cách tổ chức integration test với container.
- [Testcontainers — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/): `RabbitMQContainer` để test trên broker cô lập.
- [JSON Schema — Draft 2020-12](https://json-schema.org/draft/2020-12): schema/validation và version hóa hợp đồng dữ liệu.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): routing, publisher confirms và returned messages.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): semantics giao nhận và giới hạn của acknowledgements.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): cách ly message bị từ chối, DLX policy và routing đến DLQ.

**Ghi nhớ:** Kiểm thử mã chuyển đổi phải chứng minh **đúng bytes và metadata**, còn kiểm thử tương thích phải chứng minh **các phiên bản producer/consumer hiểu cùng một hợp đồng dữ liệu**. Dùng fixture và schema độc lập, unit test cả input hợp lệ và hỏng, integration test với RabbitMQ thật, kiểm tra DLQ/idempotency và chạy compatibility matrix trong CI **trước khi triển khai thay đổi**.
