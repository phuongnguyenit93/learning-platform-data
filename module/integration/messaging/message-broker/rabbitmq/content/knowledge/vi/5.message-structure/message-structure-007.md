# Thiết kế dữ liệu JSON và tránh phụ thuộc trực tiếp vào lớp Java

> **Chương:** Cấu trúc thông điệp  
> **Bài học:** Thiết kế dữ liệu JSON và tránh phụ thuộc trực tiếp vào lớp Java  
> **Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — xây dựng hệ thống nhắn tin bất đồng bộ bằng RabbitMQ; tìm hiểu exchange, queue, binding, routing, gửi/nhận bằng Java hoặc Spring AMQP, publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải và vận hành.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao **JSON là định dạng trao đổi dữ liệu**, còn lớp Java chỉ là một trong nhiều cách biểu diễn dữ liệu ở phía ứng dụng.
2. Định nghĩa **message contract** ổn định, gồm tên sự kiện, phiên bản schema, định danh sự kiện, thời điểm xảy ra và dữ liệu nghiệp vụ.
3. Thiết kế JSON có kiểu dữ liệu rõ ràng, không rò rỉ tên lớp, package, kiểu Java nội bộ hoặc bí mật vào thông điệp.
4. Phân biệt thông tin nằm trong **payload JSON** với **AMQP message properties/headers**.
5. Sử dụng Java và Jackson để chuyển JSON thành một DTO dành riêng cho tích hợp, validate và xử lý lỗi một cách có kiểm soát.
6. Đánh giá thay đổi schema theo backward/forward compatibility; lập kế hoạch nâng cấp producer và consumer độc lập.
7. Nhận biết những nguy cơ khi dùng Java native serialization, polymorphic deserialization hoặc class name làm định danh message.

## 1. Vì sao JSON là một hợp đồng, không phải ảnh chụp đối tượng Java?

Giả sử dịch vụ Thanh toán đang có một thực thể Java:

```java
package com.company.payment.internal;

public class PaymentEntity {
    private Long databaseId;
    private OrderEntity order;
    private java.math.BigDecimal amount;
    private PaymentStatus status;
    private java.time.Instant createdAt;
    private String paymentGatewaySecret;
    // getter, setter, quan hệ ORM, metadata...
}
```

Cách làm tiện nhưng nguy hiểm là lấy trực tiếp `PaymentEntity`, gọi `objectMapper.writeValueAsBytes(entity)` rồi gửi qua RabbitMQ. JSON tạo ra phụ thuộc vào tên field, quan hệ object, cấu hình Jackson và nội bộ của dịch vụ Thanh toán. Ngày mai, khi lập trình viên đổi tên `createdAt`, thay `PaymentStatus` hoặc thêm trường ORM, các consumer độc lập có thể bị ảnh hưởng dù nghiệp vụ “đã thanh toán thành công” không thay đổi.

Một thông điệp trao đổi nên mô tả **sự kiện nghiệp vụ đã xảy ra** và các dữ liệu mà consumer thực sự cần, thay vì toàn bộ trạng thái hay cấu trúc lớp ở publisher.

Ví dụ contract:

```json
{
  "eventId": "c63702cf-1d26-4b63-a8de-12142ca89e32",
  "eventType": "payment.completed",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T03:45:12Z",
  "paymentId": "pay-2048",
  "orderId": "ord-1024",
  "amountMinor": 4990,
  "currency": "USD"
}
```

Consumer viết bằng Java, Python, JavaScript, Go hoặc ngôn ngữ khác đều hiểu được cùng các trường này mà không cần cài đặt `PaymentEntity` hay các JAR nội bộ của publisher.

### 1.1 Bốn tầng cần tách bạch

| Tầng | Ví dụ | Ai sở hữu? |
|---|---|---|
| **Domain model nội bộ** | `PaymentEntity`, `PaymentStatus`, service, ORM relation | Dịch vụ Thanh toán; có thể refactor theo nhu cầu nội bộ. |
| **Message contract công khai** | JSON `payment.completed` phiên bản 1, tài liệu về từng field | Producer và các consumer cùng thống nhất. |
| **Transport metadata** | AMQP `contentType`, `messageId`, routing key, headers | Hợp đồng tích hợp/transport; không nên chứa tên lớp Java nội bộ. |
| **Consumer model** | `PaymentCompletedV1` DTO, kiểu dữ liệu riêng trong dịch vụ Billing | Dịch vụ nhận; ánh xạ contract vào nghiệp vụ của chính mình. |

```mermaid
flowchart LR
    D["Payment domain model\nJava entity"] --> M["Mapping chủ đích"]
    M --> J["JSON contract\npayment.completed v1"]
    J --> P["RabbitMQ exchange / queue"]
    P --> C["Consumer DTO\nJava hoặc ngôn ngữ khác"]
    C --> B["Billing business logic"]
```

**Thông điệp quan trọng:** *schema của message là giao diện tích hợp giữa các dịch vụ*. Việc serialize một Java bean sang JSON có thể là bước kỹ thuật hợp lệ, nhưng **bean được serialize phải là DTO/hợp đồng tích hợp được thiết kế chủ đích**, không phải entity nội bộ có thể thay đổi tùy ý.

## 2. Thiết kế một JSON event tự mô tả

Ví dụ trong hệ thống xử lý đơn hàng: khi giao dịch được thanh toán, dịch vụ Thanh toán phát `payment.completed`. Dịch vụ Hóa đơn hoặc Giao hàng có thể đăng ký queue riêng để tiêu thụ.

### 2.1 Trường dữ liệu đề xuất

| Field | Kiểu JSON | Bắt buộc? | Ý nghĩa và ràng buộc |
|---|---|---|---|
| `eventId` | string | Có | UUID để nhận diện **một sự kiện**, giữ ổn định nếu retry publish. |
| `eventType` | string | Có | Tên nghiệp vụ ổn định, ví dụ `payment.completed`; không dùng `com.company.PaymentCompletedEvent`. |
| `schemaVersion` | integer | Có | Phiên bản hợp đồng mà consumer dùng để chọn parser/validation. |
| `occurredAt` | string | Có | Thời điểm sự kiện xảy ra ở producer, ISO 8601/RFC 3339 có múi giờ, ưu tiên UTC. |
| `paymentId` | string | Có | ID nghiệp vụ của giao dịch; không phụ thuộc kiểu khóa chính nội bộ. |
| `orderId` | string | Có | ID nghiệp vụ của đơn hàng; không ép consumer phải biết `OrderEntity`. |
| `amountMinor` | integer | Có | Số lượng đơn vị tiền nhỏ nhất theo quy ước tiền tệ; ví dụ 4.990 xu USD = 49,90 USD. |
| `currency` | string | Có | Mã tiền tệ ba ký tự theo ISO 4217, ví dụ `USD`. |

**Không gộp các loại ID:** `eventId` dùng cho idempotency của lần xử lý sự kiện, `paymentId`/`orderId` giúp xác định thực thể nghiệp vụ. Một `paymentId` có thể liên quan đến nhiều sự kiện như `payment.authorized` và `payment.completed`.

**Không dựa vào thứ tự key:** JSON object không cung cấp hợp đồng rằng key sẽ xuất hiện theo một thứ tự cụ thể. Consumer nên đọc theo tên field.

**Không đưa bí mật vào payload:** không gửi password, API key, token thanh toán, số thẻ đầy đủ hoặc thông tin cá nhân không cần thiết. Queue, DLQ, log, backup và công cụ quản trị đều có thể lưu/hiển thị payload.

### 2.2 Sự kiện (event) hay lệnh (command)?

- **Event** mô tả một sự thật đã xảy ra: `payment.completed`. Producer không yêu cầu một consumer cụ thể phải làm gì; nhiều dịch vụ có thể cùng nhận qua các queue khác nhau.
- **Command** diễn đạt một yêu cầu: `payment.capture.requested`. Thường có một loại thành phần chịu trách nhiệm thực hiện, dù có thể nhiều worker cùng cạnh tranh xử lý trong một queue.

Tên message phải phản ánh ý nghĩa nghiệp vụ. `SendPaymentDto` hay `PaymentJavaMessage` không phải tên event tốt vì mang dấu vết lớp hoặc thao tác kỹ thuật.

### 2.3 JSON là dữ liệu, không chứa kiểu Java

Một số ví dụ nên tránh:

```json
{
  "@class": "com.company.payment.internal.PaymentEntity",
  "paymentStatus": "com.company.payment.internal.PaymentStatus.COMPLETED",
  "hibernateLazyInitializer": {},
  "order": {
    "@class": "com.company.order.OrderEntity",
    "id": 1024
  }
}
```

Vấn đề không chỉ là JSON trông dài. Việc đưa tên lớp vào message buộc các service cùng chia sẻ package/class và phiên bản thư viện; việc mở cơ chế deserialize polymorphic từ class name không tin cậy còn làm tăng rủi ro bảo mật.

**Cách thiết kế đúng:** `eventType` là **định danh nghiệp vụ được quản lý bằng contract**, `schemaVersion` là phiên bản cấu trúc; mỗi consumer tự quyết định map sang lớp riêng của mình.

## 3. Quy tắc biểu diễn dữ liệu nhất quán

### 3.1 String, number và boolean

JSON chỉ có các kiểu cơ bản: `string`, `number`, `boolean`, `null`, `object`, `array`. Không có kiểu `long`, `BigDecimal`, `UUID`, `LocalDateTime` hay `enum Java`.

| Dữ liệu nghiệp vụ | Biểu diễn khuyến nghị | Vì sao? |
|---|---|---|
| Business ID | String, ví dụ `"ord-1024"` | Không mất số 0 đầu, không phụ thuộc ID là Java `Long` hay UUID. |
| UUID | String dạng chuẩn | Dễ kiểm tra và dùng ở nhiều ngôn ngữ. |
| Số lượng đếm nhỏ | JSON integer | Dễ tính toán khi nằm trong vùng chính xác chung. |
| Số tiền | Integer ở đơn vị nhỏ nhất **hoặc** string thập phân theo hợp đồng | Tránh sai số khi dùng floating point cho tiền. |
| Thời gian tuyệt đối | String ISO 8601 có múi giờ, ví dụ `2026-11-28T03:45:12Z` | Tránh `LocalDateTime` không có múi giờ, dễ xử lý đa nền tảng. |
| Trạng thái ổn định | String code, ví dụ `"completed"` | Cho phép quản trị giá trị độc lập với tên enum Java. |
| Có/không | JSON boolean `true`/`false` | Không gửi `"true"` như string khi schema quy định boolean. |

**Lưu ý precision:** JavaScript sử dụng `Number` và có giới hạn số nguyên chính xác là `2^53−1`. Nếu ID hoặc số tiền ở đơn vị nhỏ nhất có thể vượt giới hạn này, hãy dùng string decimal theo contract, hoặc cơ chế decimal/integer lớn được cả hai phía hỗ trợ. Không coi Java `long` tự động an toàn trong mọi JSON consumer.

**Lưu ý currency:** mỗi mã tiền tệ có quy định số chữ số thập phân khác nhau. Nếu dùng `amountMinor`, phải định nghĩa rõ là đơn vị nhỏ nhất theo mã `currency` và thống nhất cách quy đổi; không giả định mọi đồng tiền đều có hai chữ số sau dấu thập phân.

### 3.2 Null, field vắng mặt và mặc định

Ba payload sau có thể mang nghĩa khác nhau:

```json
{"paymentId": "pay-2048"}
```

```json
{"paymentId": "pay-2048", "failureReason": null}
```

```json
{"paymentId": "pay-2048", "failureReason": ""}
```

Quy tắc phải được viết rõ trong contract:

- **Field vắng mặt:** có thể là tùy chọn hoặc chưa được producer phiên bản cũ hỗ trợ.
- **`null`:** nghĩa “không có giá trị” nếu schema cho phép; không đương nhiên tương đương vắng mặt.
- **String rỗng:** là một chuỗi có giá trị rỗng, có thể không hợp lệ với các ID bắt buộc.

Tránh để Java tự chuyển `null` thành primitive `0`/`false` rồi coi đó là dữ liệu hợp lệ. Khi cần kiểm tra field bắt buộc, dùng wrapper như `Long`/`Boolean` trong DTO, kiểm tra `null` và constraints sau deserialize hoặc sử dụng JSON Schema validator.

### 3.3 Dữ liệu mảng và object lồng nhau

Object lồng nhau có ý nghĩa khi nó tạo thành một khái niệm nghiệp vụ thực sự. Ví dụ:

```json
{
  "eventType": "payment.completed",
  "schemaVersion": 1,
  "paymentId": "pay-2048",
  "amount": {
    "minorUnits": 4990,
    "currency": "USD"
  }
}
```

Nếu chọn cấu trúc lồng nhau, phải giữ nhất quán trên các phiên bản và tài liệu hóa field bên trong. Đừng gửi một object graph ORM có vòng tham chiếu, lazy proxy hoặc các trường tình cờ được Jackson nhìn thấy.

### 3.4 Encoding và kích thước payload

Đối với JSON tích hợp, nên dùng **UTF-8**, với AMQP `contentType=application/json` và `contentEncoding=UTF-8` khi publish. Consumer đọc bytes bằng UTF-8/Jackson; không trông chờ charset mặc định của máy chủ.

Tránh đặt file lớn, ảnh hoặc blob nhị phân vào JSON dưới dạng Base64 nếu có thể truyền URL/object key có quyền truy cập và vòng đời rõ ràng. Payload lớn tăng lưu lượng, memory pressure, chi phí replication của quorum queue và ảnh hưởng tốc độ xử lý.

## 4. Payload JSON khác gì AMQP properties và routing key?

RabbitMQ lưu message body dưới dạng bytes. Trên AMQP 0-9-1, publisher gửi kèm **properties** của message và **routing key** thuộc lời gọi `basic.publish`.

```mermaid
flowchart TD
    P["Payment service"] -->|"basic.publish(exchange='payments.events', routingKey='payment.completed')"| E{"Topic exchange"}
    E -->|"binding key='payment.completed'"| Q[("billing.payments.q")]
    Q --> C["Billing consumer"]
    M["AMQP properties:\ncontentType=application/json\ncontentEncoding=UTF-8\nmessageId=eventId\ndeliveryMode=2"] -.-> P
    J["JSON body:\neventType, schemaVersion,\neventId, occurredAt,\npaymentId, orderId, amountMinor, currency"] -.-> P
```

| Nơi chứa | Dữ liệu ví dụ | Chức năng |
|---|---|---|
| **Routing key** của publish | `payment.completed` | Dùng trong định tuyến exchange–binding; RabbitMQ không cần mở JSON để route theo key này. |
| **AMQP `contentType`** | `application/json` | Gợi ý media type cho consumer; **không tự validate schema**. |
| **AMQP `contentEncoding`** | `UTF-8` | Mô tả encoding của body. |
| **AMQP `messageId`** | Bằng `eventId` trong payload | Giúp trace và khử trùng theo định danh thống nhất. |
| **AMQP `correlationId`** | ID của một tác vụ/luồng xử lý | Liên kết sự kiện với yêu cầu hoặc workflow, nếu có. |
| **AMQP `deliveryMode`** | `2` (persistent) | Yêu cầu cơ chế lưu trữ persistent theo ngữ nghĩa AMQP/queue. |
| **Custom headers** | `traceparent` hoặc mã schema quản lý ổn định | Metadata theo hợp đồng, không đưa Java FQCN/serialized class vào. |
| **JSON body** | Trường nghiệp vụ của `payment.completed` | Dữ liệu mà mọi consumer phải hiểu theo schema. |

**Quyết định quan trọng:** lặp `eventId` ở JSON và `messageId` có thể hữu ích khi trace, nhưng cần quy ước **hai giá trị phải khớp**; khi retry cùng sự kiện giữ nguyên ID. `routing key` và `eventType` cũng nên thống nhất về ý nghĩa, nhưng không nên phụ thuộc vào việc broker tự kiểm tra chúng bằng nhau.

**Publisher confirm không validate payload:** broker có thể ACK publish dù JSON sai schema, vì broker chỉ nhận body dạng bytes và thực hiện định tuyến/lưu trữ. Việc validate trước khi publish và sau khi consume là trách nhiệm của ứng dụng/contract layer.

## 5. Định nghĩa contract bằng JSON Schema

Thay vì chỉ đưa một mẫu JSON rồi mong các đội suy ra mọi ràng buộc, hãy viết một **schema công khai**. Ví dụ JSON Schema draft 2020-12 cho `payment.completed` v1:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://schemas.example.org/events/payment.completed.v1.schema.json",
  "title": "PaymentCompletedV1",
  "description": "Payment completed event contract",
  "type": "object",
  "required": [
    "eventId",
    "eventType",
    "schemaVersion",
    "occurredAt",
    "paymentId",
    "orderId",
    "amountMinor",
    "currency"
  ],
  "properties": {
    "eventId": {
      "type": "string",
      "format": "uuid"
    },
    "eventType": {
      "type": "string",
      "const": "payment.completed"
    },
    "schemaVersion": {
      "type": "integer",
      "const": 1
    },
    "occurredAt": {
      "type": "string",
      "format": "date-time"
    },
    "paymentId": {
      "type": "string",
      "minLength": 1
    },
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
    }
  },
  "additionalProperties": true
}
```

`additionalProperties: true` là một **chính sách tương thích có chủ đích**: consumer v1 có thể bỏ qua các field tùy chọn mới mà không thất bại vì sự xuất hiện của field lạ. Không có nghĩa bất kỳ dữ liệu nào cũng đúng; các field bắt buộc vẫn phải được validate, và mọi field mới cần được tài liệu hóa.

**Hai lưu ý khi dùng JSON Schema:**

1. `format: uuid` và `format: date-time` có thể chỉ được một số validator xem là annotation; hãy bật format assertion hoặc tự validate giá trị nếu muốn từ chối dữ liệu sai định dạng.
2. Schema xác nhận cấu trúc và ràng buộc cú pháp; **logic nghiệp vụ** như “số tiền phải khớp giao dịch” hoặc “paymentId đã được xử lý” vẫn phải được kiểm tra ở tầng ứng dụng.

Đường dẫn `schemas.example.org` trong `$id` là **địa chỉ minh họa**, không phải endpoint thực cần truy cập. Trong dự án thật, dùng vị trí schema mà nhóm quản lý và version hóa.

## 6. Dùng DTO dành riêng cho message, không gửi domain entity

Một cách triển khai dễ hiểu bằng Java 17 và Jackson là tạo DTO/record chỉ chứa đúng trường trong contract. Trong ví dụ dưới đây, DTO **không nhập** entity của JPA/Hibernate và **không chứa** thông tin package Java trong JSON.

### 6.1 DTO và bộ chuyển đổi

```java
package demo.contract;

public record PaymentCompletedV1(
        String eventId,
        String eventType,
        Integer schemaVersion,
        String occurredAt,
        String paymentId,
        String orderId,
        Long amountMinor,
        String currency
) {}
```

Đây là record dành cho **contract v1**, không bắt buộc mọi consumer chia sẻ cùng một JAR. Một consumer viết bằng Python có thể đọc JSON và kiểm tra schema mà không biết gì về `PaymentCompletedV1`. Nếu nhiều service Java cùng dùng một thư viện contract, hãy version hóa thư viện đó độc lập với domain model và tránh buộc tất cả triển khai đồng bộ.

```java
package demo.contract;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.time.Instant;
import java.util.UUID;

public final class PaymentEventCodec {
    private static final ObjectMapper JSON = new ObjectMapper()
            // Chính sách cho phép thêm field tùy chọn trong cùng contract v1.
            .configure(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES, false);

    private PaymentEventCodec() {}

    public static byte[] encode(PaymentCompletedV1 event)
            throws JsonProcessingException {
        validate(event);
        return JSON.writeValueAsBytes(event); // JSON UTF-8
    }

    public static PaymentCompletedV1 decode(byte[] bytes)
            throws JsonProcessingException {
        PaymentCompletedV1 event =
                JSON.readValue(bytes, PaymentCompletedV1.class);
        validate(event);
        return event;
    }

    public static void validate(PaymentCompletedV1 e) {
        if (e == null) {
            throw new IllegalArgumentException("Missing event");
        }
        if (!"payment.completed".equals(e.eventType())) {
            throw new IllegalArgumentException("Unexpected eventType");
        }
        if (!Integer.valueOf(1).equals(e.schemaVersion())) {
            throw new IllegalArgumentException("Unsupported schemaVersion");
        }
        try {
            UUID.fromString(e.eventId());
            Instant.parse(e.occurredAt());
        } catch (RuntimeException invalid) {
            throw new IllegalArgumentException(
                    "Invalid eventId or occurredAt", invalid);
        }
        if (e.paymentId() == null || e.paymentId().isBlank()
                || e.orderId() == null || e.orderId().isBlank()) {
            throw new IllegalArgumentException("Missing business ID");
        }
        if (e.amountMinor() == null || e.amountMinor() < 0) {
            throw new IllegalArgumentException("Invalid amountMinor");
        }
        if (e.currency() == null
                || !e.currency().matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("Invalid currency");
        }
    }
}
```

**Vì sao dùng `Integer` và `Long`, không phải `int`/`long`?** Khi JSON thiếu trường số, nếu dùng primitive, consumer có nguy cơ nhận mặc định `0` rồi không nhận ra dữ liệu đã thiếu. Wrapper giữ trạng thái `null` để validation bắt lỗi. Đây là một lý do DTO phục vụ message contract khác với model tiện dụng nội bộ.

**Giới hạn ví dụ:** hàm `validate` minh họa kiểm tra các ràng buộc quan trọng; để áp dụng toàn bộ JSON Schema cần dùng validator phù hợp, đặc biệt để từ chối việc Jackson tự ép kiểu (ví dụ chuỗi chứa số thành số) hoặc số quá giới hạn.

### 6.2 Mapper tách biệt domain và contract

Giả sử domain nội bộ có nhiều field hơn message:

```java
// Domain entity có thể đổi cấu trúc mà không làm đổi JSON contract.
PaymentCompletedV1 toEvent(Payment payment, String eventId) {
    return new PaymentCompletedV1(
            eventId,
            "payment.completed",
            1,
            payment.completedAt().toString(),
            payment.publicPaymentId(),
            payment.publicOrderId(),
            payment.amountInMinorUnits(),
            payment.currencyCode()
    );
}
```

Phương thức ánh xạ này là **ranh giới tích hợp**. Khi domain được refactor, chỉ sửa mapper; JSON schema và hợp đồng với consumer vẫn giữ ổn định nếu ý nghĩa nghiệp vụ không thay đổi.

Không đưa thẳng `Payment`, entity JPA, object có lazy relations hoặc một exception object vào message.

## 7. Ví dụ publisher Java gửi JSON qua RabbitMQ

Giả sử topology đã được chuẩn bị:

- Topic exchange `payments.events`.
- Queue `billing.payments.q`.
- Binding key `payment.completed` từ exchange tới queue.
- Producer và consumer dùng chung vhost, có quyền phù hợp.

Publisher ở đây sử dụng **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`) và Jackson `jackson-databind`. Các lớp `PaymentCompletedV1` và `PaymentEventCodec` đã trình bày ở mục trước.

```java
package demo;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import demo.contract.PaymentCompletedV1;
import demo.contract.PaymentEventCodec;

import java.time.Instant;
import java.util.UUID;

public class PaymentPublisher {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("127.0.0.1");
        factory.setUsername("guest");
        factory.setPassword("guest");

        PaymentCompletedV1 event = new PaymentCompletedV1(
                UUID.randomUUID().toString(),
                "payment.completed",
                1,
                Instant.now().toString(),
                "pay-2048",
                "ord-1024",
                4990L,
                "USD"
        );
        byte[] body = PaymentEventCodec.encode(event);

        AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                        .contentType("application/json")
                        .contentEncoding("UTF-8")
                        .deliveryMode(2) // persistent
                        .messageId(event.eventId())
                        .type(event.eventType()) // tên nghiệp vụ ổn định
                        .build();

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                    "payments.events", BuiltinExchangeType.TOPIC, true);
            channel.queueDeclare(
                    "billing.payments.q", true, false, false, null);
            channel.queueBind(
                    "billing.payments.q", "payments.events",
                    "payment.completed");

            channel.confirmSelect();

            // mandatory=true yêu cầu broker return nếu không định tuyến được.
            channel.addReturnListener(returned ->
                    System.err.println("Unroutable message: "
                            + returned.getRoutingKey()));

            channel.basicPublish(
                    "payments.events",
                    "payment.completed",
                    true,
                    properties,
                    body
            );
            channel.waitForConfirmsOrDie(5000);
            System.out.println("Publish confirmed: " + event.eventId());
        }
    }
}
```

**Vì sao dùng `PaymentEventCodec.encode` thay vì serialize một entity?** Producer kiểm tra contract trước khi xuất bản. Khi thêm field nội bộ `gatewayTransactionDebug` vào domain entity, nội dung JSON gửi sang Billing không tự đổi.

**Vì sao cần phân biệt return và confirm?** `waitForConfirmsOrDie` cho biết broker đã xử lý lần publish tới mức gửi publisher confirm; nếu `mandatory=true` và message không tới queue nào, RabbitMQ có thể gửi `basic.return` rồi vẫn ACK confirm. Ví dụ in return để quan sát; **production phải gắn kết kết quả return/confirm theo lần publish**, lưu trạng thái và xử lý retry/alert phù hợp. Một log “Publish confirmed” chưa chứng minh consumer đã nhận hoặc xử lý thành công.

**Mật khẩu `guest/guest` chỉ là ví dụ trên broker loopback dành cho lab**; user `guest` thường bị giới hạn kết nối local. Trong triển khai thật, lấy host/vhost/user/secret/TLS từ cấu hình môi trường và cấp quyền tối thiểu.

## 8. Ví dụ consumer Java đọc JSON và xác thực hợp đồng

Consumer không cần biết package Java của publisher. Nó chỉ cần biết event contract và tự ánh xạ sang DTO dành cho mình.

```java
package demo;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import demo.contract.PaymentCompletedV1;
import demo.contract.PaymentEventCodec;

public class PaymentConsumer {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("127.0.0.1");
        factory.setUsername("guest");
        factory.setPassword("guest");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.basicQos(10);

            channel.basicConsume(
                    "billing.payments.q",
                    false, // manual ACK
                    (tag, delivery) -> {
                        long deliveryTag =
                                delivery.getEnvelope().getDeliveryTag();

                        PaymentCompletedV1 event;
                        try {
                            String contentType =
                                    delivery.getProperties().getContentType();
                            if (!"application/json".equalsIgnoreCase(contentType)) {
                                throw new IllegalArgumentException(
                                        "Expected application/json");
                            }
                            event = PaymentEventCodec.decode(delivery.getBody());

                        } catch (JsonProcessingException
                                 | IllegalArgumentException invalid) {
                            System.err.println(
                                    "Invalid message contract: "
                                            + invalid.getMessage());
                            // Hỏng schema là lỗi vĩnh viễn:
                            // false = không requeue ngay, chuyển DLX nếu có.
                            channel.basicReject(deliveryTag, false);
                            return;
                        }

                        // Demo: thay bằng transaction/idempotency thật.
                        // ACK chỉ sau khi nghiệp vụ xử lý thành công.
                        System.out.println(
                                "Billing payment " + event.paymentId()
                                        + " from order " + event.orderId());
                        channel.basicAck(deliveryTag, false);

                    },
                    tag -> System.out.println("Consumer canceled: " + tag));

            System.out.println("Waiting for JSON events; press Enter to stop.");
            System.in.read();
        }
    }
}
```

**Vì sao consumer kiểm tra lại dù publisher đã validate?** Queue có thể nhận dữ liệu từ nhiều publisher/phiên bản, message có thể tồn từ trước khi deploy validator mới, hoặc metadata có thể sai. Consumer chính là ranh giới tin cậy của chính nó.

**Chú ý khi áp dụng:** nếu xử lý nghiệp vụ ném exception sau khi decode, callback minh họa này **chưa** hiện thực một chính sách retry toàn diện. Trong hệ thống thật, bắt và phân loại lỗi xử lý, chỉ ACK khi thành công, đưa lỗi không phục hồi được vào DLQ và lỗi tạm thời qua retry có backoff. Nếu process/channel đóng trước ACK, RabbitMQ có thể giao lại; consumer phải idempotent theo `eventId`.

**DLQ phụ thuộc cấu hình broker:** `basicReject(deliveryTag, false)` chỉ chuyển message sang dead-letter exchange **nếu queue được cấu hình DLX phù hợp**; nếu không, message có thể bị loại bỏ. Không mặc định hệ thống đã giữ bản sao lỗi.

## 9. Dùng Spring AMQP mà vẫn giữ ranh giới contract

Spring AMQP giúp giảm mã kết nối/consumer, nhưng vẫn cần kiểm soát hợp đồng payload. Hai cách tiếp cận phổ biến:

### 9.1 Gửi JSON bytes đã validate

```java
byte[] payload = PaymentEventCodec.encode(event);

MessageProperties props = new MessageProperties();
props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
props.setContentEncoding("UTF-8");
props.setMessageId(event.eventId());

rabbitTemplate.send(
        "payments.events",
        "payment.completed",
        new Message(payload, props));
```

Đây là ví dụ phần thân của một Spring service đã có bean `RabbitTemplate` và import `org.springframework.amqp.core.Message`, `MessageProperties`. Khi gửi bytes, producer chủ động kiểm soát JSON, không yêu cầu consumer biết lớp DTO của producer.

### 9.2 Nhận message dưới dạng bytes và parse theo contract

```java
@RabbitListener(queues = "billing.payments.q")
public void onPayment(Message message) throws Exception {
    PaymentCompletedV1 event =
            PaymentEventCodec.decode(message.getBody());

    // Gọi nghiệp vụ idempotent; listener container ACK
    // theo acknowledge mode / error handler được cấu hình.
    billingService.applyPayment(event);
}
```

Ví dụ này giả định có `billingService` và listener container Spring AMQP được cấu hình. Trong mode `AUTO`, container thường ACK khi listener hoàn tất thành công; hành vi requeue/reject khi lỗi tùy container và error handler. Muốn đẩy message sai schema sang DLQ, cần cấu hình retry/reject phù hợp; **không chỉ bắt exception rồi return**, vì như vậy framework có thể ACK message lỗi.

### 9.3 Tránh header kiểu lớp Java xuyên dịch vụ

Một số message converter cho Java/Spring có thể dùng type headers như `__TypeId__` để map JSON vào class. Việc sử dụng metadata kiểu lớp trong ứng dụng riêng có thể tiện, nhưng với tích hợp giữa nhiều service **không nên bắt consumer phải biết tên package/class Java của producer**.

Phương án:

- Tự parse theo `eventType`/`schemaVersion` thành DTO của consumer; hoặc
- Cấu hình type mapping dùng **alias nghiệp vụ ổn định** (ví dụ `payment.completed.v1`), ánh xạ alias vào class cục bộ tại consumer; hoặc
- Tách các message type vào queue/handler được định nghĩa bằng contract, không bật deserialization đa hình từ tên lớp không đáng tin cậy.

Đừng cấu hình trusted packages quá rộng hay bật Jackson default typing cho dữ liệu đến từ broker không được tin cậy. Validate event contract trước khi ánh xạ thành các object nghiệp vụ có quyền thực hiện tác vụ quan trọng.

## 10. Thay đổi schema theo thời gian

Hai dịch vụ độc lập không thể luôn deploy cùng lúc. Vì vậy một message contract phải có **quy tắc tương thích** và kế hoạch nâng cấp.

### 10.1 Hai hướng tương thích

- **Backward compatibility (consumer mới đọc dữ liệu cũ):** sau deploy, consumer v2 vẫn xử lý được những message v1 còn nằm trong queue/DLQ hoặc đang retry.
- **Forward compatibility (consumer cũ đọc dữ liệu mới):** producer mới tạo message có thêm field, nhưng consumer cũ vẫn hiểu các field nó cần và không lỗi vì trường mới (nếu được phép bỏ qua).

Trong một hệ thống RabbitMQ, hai hướng này đặc biệt quan trọng vì queue có thể chứa message từ nhiều thời điểm, các consumer có thể deploy theo đợt và DLQ có thể được phát lại sau nhiều ngày.

### 10.2 Ma trận thay đổi

| Thay đổi | Đánh giá | Cách triển khai đề xuất |
|---|---|---|
| Thêm field **tùy chọn** có ý nghĩa rõ và default hợp lý | Thường tương thích nếu consumer cũ bỏ qua field lạ. | Tài liệu hóa, contract test, không bắt buộc consumer đọc ngay. |
| Thêm field **bắt buộc** vào cùng version | Dễ phá consumer mới đọc message cũ. | Giữ optional trong giai đoạn chuyển tiếp hoặc tạo version mới. |
| Đổi tên/xóa field đang bắt buộc | Phá contract cũ. | Tạo version mới; hỗ trợ song song hoặc migration có kế hoạch. |
| Đổi kiểu từ string sang number hoặc ngược lại | Có thể phá parser hoặc gây mất precision. | Tạo version mới, đừng dựa vào ép kiểu ngầm. |
| Đổi đơn vị `amountMinor` từ xu sang đơn vị chính | **Breaking change về nghĩa** dù kiểu vẫn integer. | Đổi schema/version và trường có tên rõ ràng. |
| Thêm giá trị mới vào danh sách trạng thái | Có thể phá consumer có enum đóng. | Quy định fallback cho unknown values hoặc tăng version nếu consumer không chịu được. |
| Đổi timezone/format thời gian | Có thể phá parser và logic thời gian. | Giữ ISO 8601 có timezone; nâng version khi cần đổi. |
| Thay tên package/class Java nội bộ | Không được ảnh hưởng JSON contract. | Chỉ thay mapper/DTO nội bộ; không đổi `eventType` hoặc schema. |
| Đổi định tuyến exchange/routing key | Có thể làm message không tới queue cũ. | Cập nhật binding, thử rollout song song và theo dõi unroutable. |

### 10.3 Ví dụ thêm một trường tùy chọn

Phiên bản producer sau có thể thêm `paymentMethod`:

```json
{
  "eventId": "c63702cf-1d26-4b63-a8de-12142ca89e32",
  "eventType": "payment.completed",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T03:45:12Z",
  "paymentId": "pay-2048",
  "orderId": "ord-1024",
  "amountMinor": 4990,
  "currency": "USD",
  "paymentMethod": "card"
}
```

Nếu contract quy định field mới tùy chọn và consumer cũ bỏ qua unknown fields, producer mới và consumer cũ vẫn có thể hoạt động cùng nhau. Đây là **tiến hóa tương thích trong v1**. Nhóm phát triển vẫn nên lưu changelog hoặc schema revision, vì chỉ nhìn `schemaVersion=1` không nói lên toàn bộ lịch sử thay đổi tương thích.

Nếu cần chuyển `amountMinor` thành một cấu trúc phức tạp không tương thích, có thể tạo **v2** với định nghĩa mới:

```json
{
  "eventType": "payment.completed",
  "schemaVersion": 2,
  "amount": {
    "decimal": "49.90",
    "currency": "USD"
  }
}
```

Đoạn trên chỉ minh họa **các field thay đổi**, không phải một event hoàn chỉnh. Khi dùng trong thực tế, v2 vẫn cần `eventId`, `occurredAt`, `paymentId`, `orderId` và các trường theo schema v2 đầy đủ. Consumer cần có handler v1/v2 hoặc adapter chuyển hai phiên bản về mô hình xử lý nội bộ.

### 10.4 Chiến lược nâng cấp không gián đoạn

1. **Xuất bản contract mới và fixture mẫu** trước khi publisher phát dữ liệu mới.
2. **Nâng consumer trước** để có thể hiểu cả schema cũ và mới; kiểm tra các message đang nằm trong queue/DLQ.
3. **Nâng producer** sau khi consumer đã sẵn sàng, theo dõi schema version thực tế và lỗi parse.
4. Duy trì cửa sổ tương thích cho message đã tồn đọng, retry hoặc phát lại từ DLQ.
5. Chỉ bỏ hỗ trợ version cũ khi có bằng chứng không còn message cũ cần được xử lý và các bên đã hoàn tất migration.

Trong hệ thống nhiều team, quản lý contract bằng repository hoặc schema registry có review, changelog và kiểm tra CI là cách giảm thay đổi ngoài ý muốn. **Không sửa contract đã phát hành âm thầm** chỉ vì lớp Java của một team đổi cấu trúc.

## 11. Xử lý JSON lỗi, version không hỗ trợ và redelivery

Không nên coi mọi exception khi deserialize/validate đều là lỗi mạng tạm thời. Retry ngay một message sai schema nhiều lần sẽ không tự sửa JSON.

```mermaid
flowchart TD
    A["Consumer nhận bytes"] --> B{"Content type / UTF-8 / JSON hợp lệ?"}
    B -->|"Không"| Q["Reject requeue=false\nDLQ/quarantine có cấu hình"]
    B -->|"Có"| C{"eventType và schemaVersion được hỗ trợ?"}
    C -->|"Không"| Q
    C -->|"Có"| D{"Fields + ràng buộc nghiệp vụ hợp lệ?"}
    D -->|"Không"| Q
    D -->|"Có"| E{"Xử lý idempotent thành công?"}
    E -->|"Có"| F["basic.ack"]
    E -->|"Lỗi tạm thời"| R["Retry có backoff,\ngiới hạn số lần"]
    E -->|"Lỗi nghiệp vụ vĩnh viễn"| Q
```

### 11.1 Phân loại lỗi

| Lỗi | Ví dụ | Cách xử lý thông thường |
|---|---|---|
| **JSON không parse được** | Thiếu dấu ngoặc, JSON không hợp lệ | Log mã lỗi/ID nếu đọc được, chuyển DLQ hoặc quarantine; không loop requeue. |
| **Schema không hợp lệ** | Thiếu `paymentId`, `amountMinor=-1` | Reject với `requeue=false` nếu có DLX; thông báo producer sửa contract. |
| **Version không hỗ trợ** | `schemaVersion=9` nhưng consumer chỉ biết v1/v2 | Quarantine/DLQ và cảnh báo deployment incompatibility. |
| **Lỗi nghiệp vụ vĩnh viễn** | ID không hợp lệ theo quy tắc domain | Theo chính sách nghiệp vụ: quarantine, lưu lý do và đối soát. |
| **Lỗi hạ tầng tạm thời** | Database timeout hoặc API downstream `503` | Retry có giới hạn/backoff, tránh dội lại queue liên tục. |
| **Đã xử lý sự kiện** | `eventId` từng được commit | Trả thành công idempotent và ACK, không nhân đôi tác dụng phụ. |

**Cảnh báo về DLX:** dead-letter chỉ xảy ra khi queue đã cấu hình dead-letter exchange phù hợp. Nếu không cấu hình, `basicReject(..., false)` có thể loại bỏ message. DLQ nên có retention, kiểm soát truy cập, quan sát lượng message và quy trình phát lại an toàn.

### 11.2 Quy tắc idempotency

RabbitMQ cung cấp xác nhận giữa broker và client, nhưng không bảo đảm nghiệp vụ chỉ xử lý đúng một lần. Consumer có thể commit DB xong nhưng chết trước ACK; message có thể được giao lại.

Ví dụ quy trình:

```text
Receive eventId=E123
  -> bắt đầu transaction
  -> thử ghi E123 vào bảng processed_events có unique constraint
  -> nếu E123 đã tồn tại: bỏ qua tác dụng phụ, transaction thành công
  -> nếu là lần đầu: cập nhật nghiệp vụ, commit
  -> sau commit: basic.ack
```

Dùng `eventId` làm khóa chống trùng theo phạm vi thích hợp; việc gửi lại cùng một sự kiện phải giữ nguyên `eventId`. Không tạo event ID mới trên mỗi lần retry của cùng sự kiện, nếu không consumer không nhận biết trùng.

### 11.3 Tính nhất quán khi publish từ transaction DB

Nếu producer cập nhật DB rồi gửi JSON qua RabbitMQ, có thể xảy ra lỗi giữa hai thao tác khiến DB đã commit nhưng event không được publish. **Transactional outbox** là một kỹ thuật phù hợp: lưu sự kiện JSON hoặc dữ liệu để dựng event trong outbox cùng transaction DB, rồi worker publish có confirm và đánh dấu đã gửi. Việc publish có thể lặp, vì vậy vẫn cần idempotency ở consumer.

JSON contract độc lập với Java giúp outbox tồn tại được qua refactor nội bộ, đồng thời hỗ trợ audit và replay lâu dài.

## 12. Quy trình kiểm tra contract trước khi triển khai

Một bài thực hành có thể dùng **fixture JSON cố định** và các test ở cả hai phía, không phụ thuộc RabbitMQ đang chạy.

### 12.1 Bộ fixture đề xuất

| Fixture | Nội dung | Kết quả kỳ vọng |
|---|---|---|
| `valid-v1.json` | Đầy đủ các field trong ví dụ đầu bài | Pass JSON Schema và business validation. |
| `valid-v1-extra-field.json` | V1 kèm `paymentMethod` tùy chọn | Consumer v1 tương thích vẫn đọc được. |
| `missing-event-id.json` | Thiếu `eventId` | Reject contract trước xử lý nghiệp vụ. |
| `wrong-amount-type.json` | `"amountMinor": "4990"` thay vì JSON number | Schema validation phải reject; tránh Jackson coercion không kiểm soát. |
| `invalid-time.json` | `occurredAt` không có timezone hoặc sai format | Reject sau kiểm tra format. |
| `unsupported-version.json` | `schemaVersion=9` | Quarantine/unsupported version, không requeue vô hạn. |
| `unknown-event-type.json` | `eventType="payment.fake"` | Reject theo danh sách sự kiện được phép. |
| `duplicate-event-id.json` | Cùng `eventId` đã xử lý trước đó | Không nhân đôi tác dụng phụ; consumer ACK sau kiểm tra idempotency. |

### 12.2 Contract test giữa producer và consumer

Kiểm tra tối thiểu:

1. **Producer:** giá trị được xuất ra đúng JSON schema; không có `@class`, `__TypeId__` chứa class nội bộ hoặc field nhạy cảm; `eventId` trùng `messageId` theo quy ước.
2. **Consumer:** parse được fixture hợp lệ của các version còn hỗ trợ; xử lý unknown optional field và missing required field theo chính sách công khai.
3. **Tương thích:** producer mới tạo payload mà consumer cũ còn hỗ trợ có thể đọc; consumer mới xử lý được message cũ còn nằm trong backlog/DLQ.
4. **Định tuyến:** routing key/exchange/binding hướng message tới queue phù hợp; không dùng nội dung JSON để thay thế cấu hình exchange.
5. **Reliability:** kiểm tra idempotency, xác nhận sau commit, publish confirm/return, và nhánh lỗi DLQ/retry đã được cấu hình.

Ví dụ kiểm tra đơn giản trong Java:

```java
PaymentCompletedV1 original = new PaymentCompletedV1(
        "c63702cf-1d26-4b63-a8de-12142ca89e32",
        "payment.completed",
        1,
        "2026-11-28T03:45:12Z",
        "pay-2048",
        "ord-1024",
        4990L,
        "USD"
);

byte[] json = PaymentEventCodec.encode(original);
PaymentCompletedV1 restored = PaymentEventCodec.decode(json);

// Trong JUnit:
assertEquals(original, restored);
assertFalse(new String(json, StandardCharsets.UTF_8)
        .contains("com.company.payment.internal"));
```

Cần bổ sung JSON Schema validation độc lập, đặc biệt với `strict types`, missing fields và negative fixtures. Test round-trip trong cùng một DTO chưa đủ bảo đảm hợp đồng dùng được với consumer ngôn ngữ khác.

## 13. Những sai lầm thiết kế thường gặp

| Cách làm | Rủi ro | Thay bằng |
|---|---|---|
| Serialize trực tiếp entity JPA/Hibernate | Rò rỉ field, lazy loading, vòng tham chiếu, thay đổi schema ngoài ý muốn | Mapping sang integration DTO với field có chủ đích. |
| Gửi Java `Serializable`/`ObjectOutputStream` làm body | Binary phụ thuộc Java, phiên bản class và cơ chế deserialize; rủi ro an toàn | JSON/format ngôn ngữ trung lập có schema. |
| Đặt `@class` hoặc FQCN trong JSON/header | Phụ thuộc package Java, có thể tạo bề mặt tấn công deserialization | `eventType`/schema alias được kiểm soát, map vào class cục bộ. |
| Dùng Java enum trực tiếp mà không quản lý giá trị contract | Refactor tên enum làm thay đổi payload | Stable string codes và quy tắc unknown value. |
| Dùng `double` cho số tiền | Sai số floating point | Integer minor units hoặc decimal string. |
| Dùng timestamp không có múi giờ | Sai lệch giờ khi tích hợp qua region/timezone | ISO 8601 có offset/UTC. |
| Bỏ qua version của payload | Consumer không biết chọn parser khi schema thay đổi | `schemaVersion` và chiến lược evolution. |
| Đổi ý nghĩa field mà giữ tên và version | Consumer xử lý sai dù JSON vẫn parse thành công | Breaking change có version/schema mới. |
| Bỏ qua validation sau deserialize | Dữ liệu sai đi thẳng vào nghiệp vụ | Validate cấu trúc, kiểu, ràng buộc và ID. |
| Requeue vô hạn message sai schema | Poison message gây nghẽn queue và lãng phí tài nguyên | DLQ/quarantine, điều tra và replay có kiểm soát. |
| ACK trước khi commit nghiệp vụ | Có thể mất công việc nếu consumer chết | ACK sau xử lý thành công; idempotency cho redelivery. |
| Coi publisher confirm là consumer ACK | Sai đánh giá độ tin cậy end-to-end | Tách xác nhận publish, routing return và consumer acknowledgement. |
| Chia sẻ một JAR chứa toàn bộ domain model cho mọi service | Coupling deploy, upgrade đồng bộ | Chia sẻ schema/fixtures hoặc thư viện contract nhỏ được version hóa. |
| Gửi toàn bộ object chứa PII hoặc secret | Rò rỉ qua queue, DLQ, logs, Management UI | Data minimization, phân quyền, TLS và chính sách retention. |

## 14. Bài tập áp dụng

Một hệ thống có ba dịch vụ **Payment**, **Billing** và **Shipping**. Payment là Java/Spring Boot; Billing viết bằng Java, còn Shipping có thể viết bằng Go. Payment hiện đang gửi trực tiếp `PaymentEntity` sau khi Hibernate lưu giao dịch.

**Yêu cầu thực hành:**

1. Đề xuất JSON `payment.completed` có tối thiểu `eventId`, `eventType`, `schemaVersion`, `occurredAt`, `paymentId`, `orderId`, giá trị tiền và mã tiền tệ.
2. Chỉ rõ trường nào là **contract** và trường nào nằm trong **AMQP metadata**. Nêu lý do không gửi `PaymentEntity.class.getName()`.
3. Viết record/DTO Java nhận payload, mapper từ domain entity và validation với field bắt buộc.
4. Tạo hai queue riêng cho Billing và Shipping, bind tới topic exchange bằng routing key thích hợp. Giải thích vì sao hai dịch vụ không nên cạnh tranh trên cùng một queue nếu cả hai cần mỗi event.
5. Thử thêm `paymentMethod` tùy chọn. Kiểm tra consumer cũ đọc được message mới hay không.
6. Giả sử thêm trường bắt buộc `settlementId` và đổi đơn vị tiền từ minor sang decimal string. Trình bày kế hoạch v2, migration, replay DLQ và rollback.
7. Mô phỏng một event được giao lại sau khi DB đã commit nhưng ACK chưa tới broker. Thiết kế bảng deduplication/unique key dùng `eventId`.

### Gợi ý đánh giá

Một lời giải tốt phải cho phép **thay đổi package, class name và ORM mapping bên trong Payment mà JSON contract không đổi**. Consumer đọc được event từ JSON và schema độc lập, kiểm soát version, từ chối dữ liệu sai vĩnh viễn và tránh xử lý trùng khi redelivery.

## 15. Tự kiểm tra kiến thức

1. Vì sao serialize Java entity trực tiếp có thể gây breaking change cho consumer dù nghiệp vụ không đổi?
2. JSON có kiểu dữ liệu `Long`, `BigDecimal` hoặc `Instant` không?
3. Vì sao `eventType` nên là tên nghiệp vụ ổn định thay vì fully qualified Java class name?
4. `eventId` khác `paymentId` như thế nào và mỗi ID dùng trong trường hợp nào?
5. `contentType=application/json` có nghĩa broker đã validate JSON Schema không?
6. Vì sao cần kiểm tra cả unknown fields lẫn missing required fields?
7. Đổi `amountMinor` thành cùng một số nhưng đơn vị tiền chính là breaking change về kiểu hay về ý nghĩa?
8. Producer và consumer nên nâng cấp theo thứ tự nào khi triển khai schema v2?
9. Điều gì xảy ra nếu consumer được cấu hình requeue mọi message sai schema?
10. Dùng `Jackson2JsonMessageConverter` có đồng nghĩa phải chia sẻ tên lớp Java giữa các service không?
11. Vì sao publisher confirm ACK và consumer ACK là hai chuyện độc lập?
12. Nếu transaction DB thành công nhưng consumer chưa ACK, vì sao vẫn cần `eventId` và idempotency?
13. Tại sao nên kiểm tra an toàn số nguyên khi có consumer JavaScript?
14. Vì sao message contract cần được quản lý như API công khai giữa các service?

**Đáp án gợi ý:** (1) Field/entity có thể đổi ngoài ý muốn. (2) Không, chỉ có kiểu JSON cơ bản. (3) Tránh coupling ngôn ngữ/package. (4) Event ID nhận diện sự kiện/idempotency, payment ID nhận diện giao dịch. (5) Không. (6) Hỗ trợ tiến hóa nhưng vẫn phát hiện payload thiếu dữ liệu. (7) Breaking change ngữ nghĩa. (8) Consumer hỗ trợ cũ/mới trước, rồi producer phát mới. (9) Poison message lặp vô hạn. (10) Không; có thể dùng alias ổn định hoặc parse bytes thành DTO cục bộ. (11) Broker nhận publish khác với consumer xử lý xong. (12) Vì redelivery có thể xảy ra sau commit. (13) Giới hạn chính xác của JSON number trên JavaScript. (14) Vì nhiều dịch vụ/phiên bản cùng phụ thuộc vào schema.

## 16. Tài liệu tham khảo

- [RabbitMQ — AMQP 0-9-1 Model Explained](https://www.rabbitmq.com/tutorials/amqp-concepts) — message body, exchange, queue, routing và binding.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) — publish/consume bytes, BasicProperties và channels.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — ACK/NACK, publisher confirm và reliability.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx) — hướng xử lý message lỗi/không thể xử lý.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — RabbitTemplate, Message, converters, listener và acknowledge modes.
- [Jackson Documentation](https://github.com/FasterXML/jackson-docs) — ObjectMapper, record DTO và data binding.
- [JSON Schema](https://json-schema.org/specification) — mô tả kiểu dữ liệu, required, format và schema validation.
- [RFC 8259 — JSON](https://www.rfc-editor.org/rfc/rfc8259) — định dạng JSON độc lập ngôn ngữ.

> **Kết nối kiến thức:** RabbitMQ chuyển phát **bytes** và định tuyến qua exchange/queue/binding, còn JSON contract mô tả **ý nghĩa nghiệp vụ** của những bytes đó. Thiết kế schema ổn định, DTO tích hợp riêng, versioning và validation giúp producer/consumer Java hoặc Spring AMQP thay đổi độc lập mà vẫn giữ được khả năng gửi nhận, retry, dead-letter và xử lý đáng tin cậy.

