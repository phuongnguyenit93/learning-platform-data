# Bật publisher returns, mandatory và xác định thông điệp sai định tuyến trong Spring AMQP

## 1. Mục tiêu bài học

Trong chương **Độ tin cậy trong Spring** của module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**, publisher dùng `RabbitTemplate` gửi message đến exchange; exchange dựa trên binding và routing key để tìm queue nhận. Một lệnh `convertAndSend(...)` chạy xong ở phía ứng dụng **không đồng nghĩa** message đã vào queue. Exchange có thể tồn tại nhưng không tìm được bất kỳ queue phù hợp nào, hoặc exchange mà publisher gửi tới có thể không tồn tại.

Bài học này giải quyết yêu cầu quan trọng của hệ thống bất đồng bộ dùng RabbitMQ và Spring AMQP: **phát hiện message bị sai định tuyến trước khi hệ thống coi thao tác publish là thành công**.

Sau bài này, bạn có thể:

1. Giải thích sự khác biệt giữa **publisher returns**, **publisher confirms**, **consumer acknowledgements**, và **DLX/dead-letter**.
2. Phân biệt exchange **không tồn tại** với exchange **tồn tại nhưng không có binding/queue khớp routing key**.
3. Bật `spring.rabbitmq.publisher-returns`, `spring.rabbitmq.publisher-confirm-type=correlated` và `spring.rabbitmq.template.mandatory` trong Spring Boot.
4. Cấu hình `RabbitTemplate.setReturnsCallback(...)` để ghi nhận đầy đủ `replyCode`, `replyText`, `exchange`, `routingKey` và message trả về.
5. Dùng `CorrelationData` và `getReturned()` cùng publisher confirm để phân loại kết quả của **từng message**, tránh nhầm `ack=true` là đã định tuyến thành công.
6. Viết ví dụ Spring Boot gửi một message đúng route và một message sai route; quan sát tình huống `NO_ROUTE`.
7. Xây chiến lược log, cảnh báo, retry có kiểm soát và lưu outbox để không làm mất hoặc phát lặp sự kiện nghiệp vụ.
8. Kiểm thử sự cố binding, sai routing key, exchange không tồn tại, Alternate Exchange và timeout xác nhận.

### Ví dụ xuyên suốt

Dịch vụ `order-service` phát sự kiện `OrderCreated` tới topic exchange `shop.events`. Một consumer xử lý đơn hàng chỉ đăng ký routing key `orders.created`. Nếu producer lỡ gửi `order.created` (thiếu chữ `s`), lời gọi `RabbitTemplate.convertAndSend(...)` có thể không báo exception tại thời điểm gọi, nhưng message **không đi vào queue dự kiến**.

```text
                    RabbitTemplate
                          |
                 exchange: shop.events
                          |
           +--------------+------------------+
           |                                 |
 routingKey=orders.created            routingKey=order.created
           |                                 |
    binding khớp                          KHÔNG KHỚP
           |                                 |
 queue: shop.orders.created         mandatory=true?
           |                          /           \
      Listener nhận             yes: basic.return   no: có thể bị bỏ
```

Ta sẽ bổ sung cơ chế thu thập **publisher return** để nhận biết và xử lý kịp thời các message không định tuyến được.

> **Phạm vi giao thức:** Tính năng `mandatory`/`basic.return` trong bài thuộc **AMQP 0-9-1**, dùng Spring AMQP `RabbitTemplate`/`CachingConnectionFactory`. Không nhầm với native RabbitMQ Stream Java Client, vốn có API producer và offset/confirm riêng.

## 2. Cần phân biệt bốn loại tín hiệu

| Cơ chế | Tín hiệu/đối tượng | Trả lời câu hỏi | Không bảo đảm |
| --- | --- | --- | --- |
| **Publisher returns** | `basic.return`, Spring `ReturnsCallback` | Exchange có **không định tuyến được tới queue nào** khi `mandatory` bật? | Consumer đã xử lý; tất cả queue mong muốn đều đã nhận |
| **Publisher confirms** | Broker `basic.ack`/`basic.nack`, Spring `ConfirmCallback`/`CorrelationData` | Broker đã chấp nhận hoặc từ chối xử lý lần publish theo ngữ nghĩa confirm? | Message chắc chắn đã được consumer xử lý; routing đúng nếu không xét returns |
| **Consumer acknowledgement** | Consumer `basicAck`/`basicNack` | Delivery đang được một consumer xử lý đã được xác nhận chưa? | Publisher đã nhận confirm; database và ack có giao dịch nguyên tử |
| **Dead-lettering** | Queue gửi message tới DLX sau hết TTL/reject/delivery limit... | Message đã **vào queue** nhưng sau đó không được xử lý theo luồng chính? | Publisher có được return khi message vừa publish sai route |

Các cơ chế xử lý **những giai đoạn khác nhau**:

```mermaid
flowchart LR
    P["Publisher"] -->|"basic.publish"| E["Exchange"]
    E -->|"Có route"| Q["Queue"]
    Q -->|"basic.deliver"| C["Consumer"]
    C -->|"basic.ack"| Q
    E -.->|"Không có queue phù hợp, mandatory=true"| R["basic.return → publisher"]
    E -.->|"publisher confirm (ack/nack)"| P
    Q -.->|"dead-letter sau khi enqueue"| DLX["Dead-letter exchange"]
```

**Điểm dễ nhầm nhất:** Một exchange có thể xử lý hoàn tất một message **không có đích nhận** và broker vẫn gửi **publisher confirm `ack=true`**. Nếu message được publish với `mandatory=true`, broker phát `basic.return` trước confirm. Bởi vậy, **chỉ kiểm tra `ack=true` là chưa đủ** để kết luận message đã đến ít nhất một queue.

### 2.1. Tại sao `convertAndSend` không đủ?

`RabbitTemplate.convertAndSend(...)` gửi command publish qua channel. Thành công của phương thức này thường chỉ cho biết **quá trình gửi ở client không ném lỗi đồng bộ**. Publish trong AMQP 0-9-1 mang tính bất đồng bộ. Khi broker chưa định tuyến được message, phản hồi `basic.return` hoặc channel shutdown có thể tới sau khi phương thức đã trả về.

Mã sau **chưa xử lý độ tin cậy**:

```java
rabbitTemplate.convertAndSend(
    "shop.events",
    "order.created",         // Sai: binding thực tế là orders.created
    "{\"orderId\":\"O-100\"}"
);

System.out.println("Gửi thành công"); // KẾT LUẬN VỘI VÀNG
```

Thay vào đó, hệ thống nên phân biệt **gửi lệnh**, **broker confirm**, **route thành công** và **consumer xử lý**.

## 3. `mandatory`: yêu cầu trả lại message không định tuyến được

AMQP `basic.publish` có flag `mandatory`. Với Spring AMQP, có thể bật ở `RabbitTemplate` hoặc bằng Boot property. Khi flag được bật, nếu exchange **không tìm được queue đích** theo binding/routing key và cơ chế alternate exchange liên quan, broker phát `basic.return` để client xử lý.

### 3.1. Bảng hành vi

| Exchange và routing | `mandatory` | Kết quả điển hình | Publisher quan sát bằng gì? |
| --- | --- | --- | --- |
| Exchange tồn tại, routing key khớp queue | `false` hoặc `true` | Message vào ít nhất một queue | Confirm + không có return trong điều kiện theo dõi đầy đủ |
| Exchange tồn tại, không route tới queue | `false` | Bị bỏ qua hoặc đi theo Alternate Exchange nếu có | **Không có return** do mandatory; confirm có thể vẫn ack |
| Exchange tồn tại, không route tới queue | `true` | Broker gửi lại message bằng `basic.return` nếu không có route khác | `ReturnsCallback` / `CorrelationData.getReturned()` |
| Exchange **không tồn tại** | `true` hay `false` | Lỗi protocol, broker đóng channel publish | Shutdown/confirm failure/cause; **không phải `NO_ROUTE` return thông thường** |
| Exchange route đến **một** trong nhiều queue dự kiến | `true` | Đã có ít nhất một queue phù hợp nên **không return** | Cần kiểm tra topology/binding để đảm bảo đầy đủ fan-out |
| Queue đã nhận rồi nhưng consumer reject hoặc message hết hạn | `true` | Xảy ra **sau routing** | DLX/DLQ, consumer metrics, không phải publisher return |

**Chốt ngữ nghĩa:** `mandatory` bảo vệ tình huống **không route đến queue nào**. Nó không yêu cầu message phải có consumer đang online, không kiểm tra business rule và không xác nhận tất cả queue *được kỳ vọng* đã nhận.

### 3.2. `NO_ROUTE` là gì?

Broker thường trả:

```text
replyCode = 312
replyText = NO_ROUTE
exchange = shop.events
routingKey = order.created
```

`312 NO_ROUTE` thường nghĩa là exchange tồn tại nhưng không có đích định tuyến phù hợp. `ReturnedMessage` còn chứa **body và properties** của message bị trả lại, hữu ích khi cần lưu vào kho sự kiện lỗi hoặc sửa routing.

**Không** dùng nội dung body làm định danh duy nhất: nên gắn `eventId` hoặc message ID ngay khi publish, vì hai message khác nhau có thể chứa body giống nhau.

### 3.3. Alternate Exchange ảnh hưởng kết quả

RabbitMQ hỗ trợ **Alternate Exchange (AE)** để tiếp nhận các message mà exchange chính không định tuyến được. Khi exchange chính chuyển message qua AE và AE route thành công tới một queue, publisher có thể **không nhận return**, vì message đã có đích cuối.

Vì vậy:

- Nếu cần **thu gom mọi message không match route chính**, có thể cấu hình AE với queue `unrouted`.
- Nếu cần biết message có **đúng queue nghiệp vụ** hay không, `mandatory` một mình không đủ khi AE là đường fallback; cần biết chính xác topology và quan sát fallback queue.
- AE thường được định nghĩa bằng exchange argument `alternate-exchange` hoặc policy; không phải là **dead-letter exchange** (DLX).

## 4. Bật publisher returns trong Spring Boot

### 4.1. Dependency

Trong dự án Spring Boot sử dụng Maven, thêm starter (phiên bản do Spring Boot BOM quản lý):

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

### 4.2. `application.yml`

Ví dụ với Spring Boot 3.x và Spring AMQP tương thích:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: /
    # username/password: lấy từ secret hoặc biến môi trường.
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Ba trường có mục đích riêng:

1. `spring.rabbitmq.publisher-confirm-type: correlated` bật **publisher confirms có correlation** trên `CachingConnectionFactory`. `ConfirmType.CORRELATED` cho phép kết quả gắn với `CorrelationData` của mỗi lần gửi.
2. `spring.rabbitmq.publisher-returns: true` bật hạ tầng **publisher returns** trên `CachingConnectionFactory`.
3. `spring.rabbitmq.template.mandatory: true` yêu cầu `RabbitTemplate` gửi message với mandatory flag.

**Cả ba rất hữu ích khi cần phân biệt “broker nhận publish” và “message không route được”.** Bật mỗi `publisher-returns=true` nhưng không bật `mandatory` thì chưa đủ để broker trả lại message không định tuyến được. Bật `mandatory=true` mà không bật hạ tầng returns và đăng ký callback/nhận kết quả cũng không tạo hệ thống giám sát đáng tin cậy.

> **Lưu ý:** `template.mandatory` áp dụng cho `RabbitTemplate` do Spring Boot auto-configure. Nếu bạn tự khai báo một bean `RabbitTemplate` hoàn toàn mới, hãy thiết lập `setMandatory(true)` trên bean đó hoặc xác nhận nó được Boot configurer cấu hình; Boot property không mặc nhiên chỉnh mọi template do người dùng tự tạo.

### 4.3. Cấu hình trực tiếp bằng Java (khi không dùng Boot property)

Nếu ứng dụng tạo và quản lý `CachingConnectionFactory` / `RabbitTemplate` bằng tay, cấu hình cốt lõi tương đương:

```java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory.ConfirmType;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

CachingConnectionFactory factory =
    new CachingConnectionFactory("localhost", 5672);

factory.setPublisherConfirmType(ConfirmType.CORRELATED);
factory.setPublisherReturns(true);

RabbitTemplate template = new RabbitTemplate(factory);
template.setMandatory(true);
template.setReturnsCallback(returned -> {
    System.err.printf("RETURN reply=%d/%s exchange=%s key=%s%n",
        returned.getReplyCode(),
        returned.getReplyText(),
        returned.getExchange(),
        returned.getRoutingKey());
});

// factory.destroy() khi ứng dụng thực sự dừng.
```

Đoạn này minh họa ba API; trong Spring Boot nên ưu tiên **auto-configuration hoặc một bean ConnectionFactory được quản lý nhất quán** để tránh mở thêm connection factory ngoài ý muốn. Callback `setReturnsCallback` chỉ nhận **một callback trên mỗi `RabbitTemplate`**; nếu nhiều thành phần cùng gọi setter, callback sau có thể thay callback trước. Hãy đặt xử lý returns ở một nơi rồi phân phối sự kiện qua service/metrics.

## 5. Tạo topology để tái hiện sai định tuyến

Dựng một topic exchange và một queue có **chính xác một binding**:

```java
package example.reliability;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RoutingTopology {

    public static final String EXCHANGE = "shop.events";
    public static final String QUEUE = "shop.orders.created";
    public static final String ROUTING_KEY = "orders.created";

    @Bean
    public TopicExchange shopEventsExchange() {
        return new TopicExchange(EXCHANGE, true, false);
    }

    @Bean
    public Queue orderCreatedQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    public Binding orderCreatedBinding(
            TopicExchange shopEventsExchange,
            Queue orderCreatedQueue) {
        return BindingBuilder.bind(orderCreatedQueue)
            .to(shopEventsExchange)
            .with(ROUTING_KEY);
    }
}
```

RabbitMQ nhận:

```text
exchange: shop.events  (topic)
         |
         | binding: orders.created
         v
queue: shop.orders.created
```

Kiểm tra trong RabbitMQ Management UI: exchange tồn tại, có binding với routing key `orders.created`. **Đừng tạo thêm binding wildcard `orders.#` hoặc `#`** khi thực hiện bài test sai route, vì chúng có thể vô tình khiến routing key sai vẫn được định tuyến.

### 5.1. Topic routing khác direct routing như thế nào?

- Với **topic exchange**, `orders.created` khớp chính xác binding `orders.created`; một binding `orders.*` cũng khớp, còn `orders.#` khớp nhiều mức.
- Với **direct exchange**, binding và routing key phải trùng chuỗi theo định tuyến direct.
- Với **fanout exchange**, routing key bị bỏ qua; khi có binding tới queue, message có thể route thành công dù routing key gõ sai.
- Với **default exchange** (tên chuỗi rỗng `""`), routing key thường là tên queue. Nếu queue đích không tồn tại và mandatory bật, message có thể được return.

Do đó, muốn test `NO_ROUTE` phải **chọn exchange và binding biết chắc không khớp**, không chỉ cố tình đổi một chuỗi bất kỳ.

## 6. Bắt sự kiện `ReturnedMessage` với `ReturnsCallback`

Với template được cấu hình theo `application.yml`, đăng ký callback khi khởi tạo ứng dụng:

```java
package example.reliability;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class PublisherReturnLogging {

    public PublisherReturnLogging(RabbitTemplate rabbitTemplate) {
        rabbitTemplate.setReturnsCallback(returned -> {
            var message = returned.getMessage();
            var properties = message.getMessageProperties();

            System.err.printf(
                "PUBLISH_RETURN code=%d text=%s exchange=%s " +
                "routingKey=%s messageId=%s%n",
                returned.getReplyCode(),
                returned.getReplyText(),
                returned.getExchange(),
                returned.getRoutingKey(),
                properties.getMessageId()
            );

            // Production: tăng metric/cảnh báo, lưu thông tin đủ để sửa route.
            // Không log toàn bộ body nếu có dữ liệu nhạy cảm.
        });
    }
}
```

Khi exchange không tìm thấy queue phù hợp, callback có thể nhận:

```text
PUBLISH_RETURN code=312 text=NO_ROUTE exchange=shop.events
routingKey=order.created messageId=evt-7e3...
```

**Các field của `ReturnedMessage`:**

| Field | Dùng để làm gì? | Lỗi thường gặp |
| --- | --- | --- |
| `getReplyCode()` | Phân nhóm lỗi protocol return, thường là `312` | Mặc định coi mọi code là lỗi DB |
| `getReplyText()` | Mô tả ngắn, ví dụ `NO_ROUTE` | Dùng nguyên văn làm khóa logic lâu dài |
| `getExchange()` | Xác định exchange đã nhận publish | Không phân biệt exchange gốc và fallback AE trong log topology |
| `getRoutingKey()` | So với binding mong đợi | Log thiếu routing key khiến khó điều tra |
| `getMessage()` | Lấy payload/properties của message được trả lại | Log body nguyên vẹn có thể lộ dữ liệu |
| `getMessage().getMessageProperties().getMessageId()` | Đối chiếu sự kiện nghiệp vụ theo message ID nếu đã đặt | Mong broker tự sinh ID cho mọi message |

Callback return chạy **bất đồng bộ**, vì thế không nên ép callback phải xử lý database nặng hoặc gọi API bên ngoài kéo dài. Nó nên ghi log/metric hoặc bàn giao nhanh sang một pipeline lưu sự cố bền vững. Nếu callback lỗi hoặc bị chặn quá lâu, quá trình chuyển kết quả có thể bị chậm.

### 6.1. Cách tránh xung đột callback

Một `RabbitTemplate` chỉ có **một** `ReturnsCallback` và một `ConfirmCallback`. Nếu ứng dụng có nhiều publisher module:

- Tạo **một bộ xử lý callback chung**, phân loại theo `messageId`/`eventType` hoặc metadata.
- Hoặc tạo template riêng cho các luồng độc lập, với connection factory và cấu hình returns/confirm tương thích.
- Tránh một module đăng ký callback trong constructor và module khác ghi đè callback trong `@PostConstruct` mà không biết.
- Nếu dùng `RabbitTemplate` cho **request/reply**, Spring có thể dùng returns để phát hiện request không route được; cần kiểm tra ràng buộc callback riêng của mẫu request/reply, tránh chiếm callback mà framework cần.

## 7. Kết hợp publisher confirms để biết trạng thái cuối của từng message

Nếu chỉ dùng `ReturnsCallback`, callback cho biết một message **không có route**, nhưng không đại diện cho tất cả message gửi thành công. Để kết hợp cả hai hướng, bật `publisher-confirm-type=correlated` và truyền một `CorrelationData` **có ID duy nhất** theo từng lần publish.

### 7.1. Bảng quyết định

Khi **returns + mandatory + correlated confirms** đều đang hoạt động:

| Publisher confirm | Returned message | Kết luận phù hợp | Hành động |
| --- | --- | --- | --- |
| `ack=true` | `null` | Broker xác nhận publish, không quan sát return; với điều kiện hạ tầng returns hoạt động, có ít nhất một route phù hợp | Đánh dấu `ROUTED_CONFIRMED`; không tuyên bố consumer đã xử lý |
| `ack=true` | Khác `null` | Broker xác nhận đã xử lý lệnh publish, **nhưng message không định tuyến được** | Đánh dấu `UNROUTABLE`, sửa topology/routing và retry an toàn |
| `ack=false` | Có hoặc không | Publish không được broker/framework xác nhận thành công | Đánh dấu `NACK_OR_FAILURE`, kiểm tra cause và xử lý lại |
| Future timeout/chưa có kết quả | Chưa xác định | **Không biết chắc** broker đã nhận hay chưa | Giữ `PENDING/UNKNOWN`, đối soát/retry có deduplication |
| `convertAndSend` ném exception đồng bộ | Chưa áp dụng | Không gửi được theo đường hiện tại | Ghi lỗi/giữ outbox, không mặc định đánh dấu delivered |

**Tách hai trường hợp `ack=true` là nguyên lý quan trọng nhất của bài.** Một exchange có thể xử lý publish hợp lệ nhưng message không tìm thấy queue. Lúc đó broker phát `basic.return` trước khi gửi publisher `basic.ack`.

### 7.2. Luồng tuần tự

```mermaid
sequenceDiagram
    participant P as Spring Publisher
    participant E as RabbitMQ exchange
    P->>E: basic.publish mandatory=true, routingKey sai
    Note over E: Exchange tồn tại nhưng không có binding khớp
    E-->>P: basic.return (312 NO_ROUTE, body, properties)
    E-->>P: publisher confirm basic.ack
    Note over P: confirm ack=true, returned != null
    P->>P: Đánh dấu UNROUTABLE, cảnh báo hoặc retry có kiểm soát
```

Trong Spring AMQP, `CorrelationData` có future hoàn tất khi confirm tới. Nếu bật returns và có `CorrelationData` với ID duy nhất, `CorrelationData.getReturned()` được gán trước khi future confirm hoàn tất. Callback returns cũng thường được gọi trước callback confirm; tài liệu Spring AMQP lưu ý cơ chế điều phối thứ tự callback có giới hạn thời gian để tránh callback return chặn vô hạn.

**Thiết kế nên kiểm tra `getReturned()` ngay sau khi confirm future hoàn tất**, thay vì dựa vào thứ tự các dòng log của hai callback chạy trên executor.

### 7.3. Mã publisher phân loại kết quả

Mã dưới dùng `RabbitTemplate` được Spring Boot tạo từ `application.yml` của mục 4. `PublisherReturnLogging` ở mục 6 chỉ dùng cho log/metric. Quyết định nghiệp vụ diễn ra **một lần** ở future của từng `CorrelationData`:

```java
package example.reliability;

import java.util.UUID;

import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {

    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public String sendOrderCreated(String orderId, boolean wrongRoute) {
        String eventId = UUID.randomUUID().toString();
        String routingKey = wrongRoute
            ? "order.created"  // cố tình sai, KHÔNG khớp binding
            : "orders.created";

        CorrelationData correlationData = new CorrelationData(eventId);
        String payload = "{\"eventId\":\"" + eventId +
            "\",\"orderId\":\"" + orderId + "\"}";

        // Đăng ký future TRƯỚC khi publish để tránh race lúc confirm rất nhanh.
        correlationData.getFuture().whenComplete((confirm, error) -> {
            if (error != null) {
                System.err.printf(
                    "PUBLISH_UNKNOWN eventId=%s error=%s%n",
                    eventId, error);
                // Giữ outbox ở trạng thái chưa chắc chắn; không xóa.
                return;
            }

            var returned = correlationData.getReturned();

            if (!confirm.isAck()) {
                System.err.printf(
                    "PUBLISH_NACK eventId=%s cause=%s%n",
                    eventId, confirm.getReason());
                return;
            }

            if (returned != null) {
                System.err.printf(
                    "PUBLISH_UNROUTABLE eventId=%s code=%d " +
                    "reason=%s exchange=%s key=%s%n",
                    eventId,
                    returned.getReplyCode(),
                    returned.getReplyText(),
                    returned.getExchange(),
                    returned.getRoutingKey());
                // Không đánh dấu message đã đi đến queue nghiệp vụ.
                return;
            }

            System.out.printf(
                "PUBLISH_ROUTED_CONFIRMED eventId=%s%n", eventId);
            // Đã có broker confirm và không có return trong cấu hình hiện hành.
            // Chưa có bằng chứng consumer đã xử lý nghiệp vụ.
        });

        try {
            rabbitTemplate.convertAndSend(
                "shop.events",
                routingKey,
                payload,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    message.getMessageProperties().setContentType("application/json");
                    return message;
                },
                correlationData
            );
        } catch (RuntimeException publishError) {
            System.err.printf(
                "PUBLISH_SEND_ERROR eventId=%s error=%s%n",
                eventId, publishError);
            // Nếu có outbox: giữ bản ghi để đối soát/retry.
            // Đừng tự kết luận RabbitMQ chắc chắn chưa có message.
        }

        return eventId; // trả ID để truy vết; chưa khẳng định publish đã thành công
    }
}
```

Giải thích:

1. Mỗi lần publish tạo `eventId` và `CorrelationData(eventId)`. ID này **duy nhất cho lần phát** và còn được đưa vào `MessageProperties.messageId` để log/đối chiếu return.
2. Future xử lý confirm của **đúng lần publish**; không dùng một biến toàn cục lưu “return cuối cùng”, vì nhiều event có thể gửi đồng thời.
3. Khi confirm `ack=true`, kiểm tra **`getReturned()` trước khi tuyên bố routed**.
4. `getReason()` cung cấp nguyên nhân ở một số trường hợp nack/framework failure, có thể `null`.
5. `convertAndSend` được bọc try/catch để bắt lỗi gửi **đồng bộ**; lỗi channel/broker có thể phát sinh bất đồng bộ và không nhất thiết ném ngay ở đây.
6. Hàm trả `eventId` để truy vết, **không trả boolean “đã giao thành công”** ngay sau `convertAndSend`.

**Lưu ý về tính nhất quán:** Trong ví dụ, nhánh catch có thể ghi log lỗi trong khi future chưa hoàn tất hoặc sau đó cũng hoàn tất theo lỗi framework. Nếu xây hệ thống outbox thật, cần một state machine cập nhật **idempotent** theo `eventId`, không dựa vào số dòng log; trạng thái cuối chỉ được chuyển khi có bằng chứng hợp lệ.

### 7.4. Mẫu đợi confirm có timeout cho kiểm thử

Trong bài lab, có thể dùng future để đợi kết quả của **một message**:

```java
CorrelationData data = new CorrelationData(UUID.randomUUID().toString());

rabbitTemplate.convertAndSend(
    "shop.events",
    "orders.created",
    "{\"orderId\":\"O-100\"}",
    data
);

CorrelationData.Confirm confirm =
    data.getFuture().get(10, java.util.concurrent.TimeUnit.SECONDS);

if (!confirm.isAck()) {
    throw new IllegalStateException("Broker did not confirm publish");
}
if (data.getReturned() != null) {
    throw new IllegalStateException(
        "Unroutable: " + data.getReturned().getReplyText());
}
```

Mẫu trên phục vụ test, batch ngắn hoặc công cụ quản trị; **không nên gọi `future.get(...)` đồng bộ trên mọi HTTP request/message** trong hệ thống tải lớn vì làm giảm throughput và tăng thời gian chờ. Với production, dùng callback bất đồng bộ, outbox, giám sát timeout và retry có giới hạn.

**Điểm tinh tế:** `TimeoutException` ở phía client **không chứng minh broker chưa nhận message**. Đánh dấu `UNKNOWN`; retry có thể tạo bản sao nếu broker đã lưu nhưng confirm thất lạc.

## 8. Chẩn đoán sai định tuyến theo từng tình huống

### 8.1. Sai routing key nhưng exchange tồn tại

Topology chỉ bind `orders.created`, producer gửi `order.created`. Kết quả kỳ vọng khi bật mandatory/returns:

```text
RETURN code=312 text=NO_ROUTE exchange=shop.events key=order.created
CONFIRM ack=true
RESULT=UNROUTABLE
```

Có return là dấu hiệu broker **không route tới queue nào**. Ack confirm ở đây cho biết publish đã được xử lý bởi broker, **không bù trừ việc không có queue nhận**.

### 8.2. Exchange không tồn tại

Publisher gửi:

```java
rabbitTemplate.convertAndSend(
    "shop.events.missing",
    "orders.created",
    "data"
);
```

Kết quả thường là **channel-level protocol exception**, vì exchange `shop.events.missing` không tồn tại. Broker đóng channel, và Spring AMQP có thể phát confirm failure/cause hoặc log shutdown. **Không trông chờ callback `NO_ROUTE`**; `mandatory` không biến “exchange không tồn tại” thành “không có queue phù hợp”.

Khi điều tra, kiểm tra:

- Exchange có tồn tại đúng vhost, đúng tên, đúng case và đúng quyền publish?
- `RabbitAdmin` đã khai báo topology trước khi producer gửi chưa?
- Có vấn đề mạng/authentication hoặc thay đổi khai báo gây channel close?
- Có log `channel shutdown`, `NOT_FOUND - no exchange` hoặc `PRECONDITION_FAILED`?

### 8.3. Queue tồn tại nhưng thiếu binding

`shop.orders.created` tồn tại không có nghĩa `shop.events` route tới queue đó. Nếu exchange thiếu binding `orders.created`, message có thể return dù queue đang hoạt động và listener vẫn có thể đang chờ.

Kiểm tra trong RabbitMQ Management:

1. Vhost thực tế của ứng dụng.
2. Exchange `shop.events` và **Bindings**.
3. Tên queue đích, loại exchange, routing key, pattern wildcard.
4. Thời điểm tạo binding so với thời điểm publish.
5. Tác động của policy/Alternate Exchange.

### 8.4. Consumer offline nhưng queue còn tồn tại

Nếu exchange route được message tới queue, **publisher return không xảy ra chỉ vì consumer offline**. Message có thể nằm ở trạng thái `Ready` cho tới khi consumer nhận. Đây là hành vi đúng của queue.

Publisher returns kiểm tra **định tuyến đến queue**, không kiểm tra “có consumer đang xử lý ngay lúc publish”. Nếu nghiệp vụ yêu cầu xác nhận xử lý cuối, dùng **business acknowledgement/event tiếp theo** hoặc cơ chế request/reply với timeout, không gán ý nghĩa đó cho `mandatory`.

### 8.5. Một trong hai queue dự kiến bị mất binding

Một topic event dự kiến đi tới queue `billing` và `audit`. Nếu chỉ queue `billing` còn binding, message vẫn route tới **một queue** nên **không return**. Producer không thể dựa vào returns để kiểm tra số lượng queue mong muốn.

Cần giám sát topology và danh sách binding (qua IaC/RabbitAdmin/management API), hoặc thiết kế các bước đối soát ở tầng consumer nghiệp vụ.

### 8.6. Message hết TTL, queue đầy hoặc dead-letter

Message đã vào queue sau đó hết `x-message-ttl`, bị `reject/nack` với `requeue=false`, hoặc vượt giới hạn queue là các **vấn đề sau routing**. Chúng không tạo basic.return vì lỗi “không có queue nào” ở exchange. Tùy queue và `overflow`, publisher confirm có thể mang trạng thái riêng; cần phân tích các tín hiệu đó cùng DLX, DLQ và queue metrics.

**Không** dùng `mandatory` để thay thế retry/DLX, xác nhận xử lý hoặc giới hạn tải.

## 9. Alternate Exchange và những lựa chọn thay thế returns

### 9.1. Cấu hình một Alternate Exchange

```java
import java.util.Map;
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.FanoutExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;

// Ví dụ cấu hình riêng trong @Configuration khi quản lý exchange mới.
@Bean
public TopicExchange ordersWithAlternate() {
    return new TopicExchange(
        "shop.events.v2",
        true,
        false,
        Map.of("alternate-exchange", "shop.unrouted.ae")
    );
}

@Bean
public FanoutExchange unroutedAlternate() {
    return new FanoutExchange("shop.unrouted.ae", true, false);
}

@Bean
public Queue unroutedQueue() {
    return QueueBuilder.durable("shop.unrouted").build();
}

@Bean
public Binding unroutedBinding(
        Queue unroutedQueue, FanoutExchange unroutedAlternate) {
    return BindingBuilder.bind(unroutedQueue).to(unroutedAlternate);
}
```

Với topology này, một message không khớp binding của `shop.events.v2` có thể được chuyển tới `shop.unrouted.ae` rồi `shop.unrouted`. Nếu fallback queue nhận được, publisher không nhất thiết có return; vì thế **phải quan sát và xử lý queue `shop.unrouted`** như một kênh lỗi riêng.

Chọn **returns** khi publisher muốn phản hồi rõ message không route được. Chọn **Alternate Exchange** khi muốn broker tập trung xử lý các message sai route trong một queue dự phòng. Có thể kết hợp hai cơ chế nhưng cần hiểu precedence/đích cuối để không đếm nhầm.

### 9.2. Không đánh đồng AE và DLX

| Thuộc tính | Alternate Exchange | Dead-letter Exchange |
| --- | --- | --- |
| Xảy ra khi | Exchange gốc không định tuyến được message | Message đã vào queue rồi bị reject/expire/overflow/delivery limit... |
| Cấu hình tại | Exchange (hoặc policy) | Queue (hoặc policy) |
| Mục đích | Route fallback cho message không khớp binding | Xử lý message không tiếp tục được trong queue chính |
| Tương tác với mandatory | Message có thể route qua AE nên không bị return | Không thay đổi kết quả mandatory tại thời điểm publish ban đầu |

AE không bảo đảm business outcome; DLX không sửa lỗi sai routing của exchange gốc.

## 10. Thiết kế trạng thái publish, outbox và retry có kiểm soát

### 10.1. State machine gợi ý

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> SENDING: Worker đọc outbox
    SENDING --> ROUTED_CONFIRMED: confirm ack && returned null
    SENDING --> UNROUTABLE: confirm ack && returned != null
    SENDING --> FAILED: confirm nack hoặc lỗi xác định
    SENDING --> UNKNOWN: timeout / connection lost
    UNROUTABLE --> PENDING: Sửa route + retry có kiểm soát
    FAILED --> PENDING: Retry sau backoff
    UNKNOWN --> PENDING: Đối soát / retry idempotent
    ROUTED_CONFIRMED --> [*]
```

Các chuyển trạng thái trên là mô hình nghiệp vụ minh họa. Trong thực tế **một callback return có thể tới trước confirm ack** nên không xóa outbox ngay khi nhận return. Đừng để hai callback cạnh tranh rồi ghi đè trạng thái cuối; một transition idempotent theo `eventId` giúp việc vận hành rõ ràng.

### 10.2. Một bảng outbox đơn giản

| Trường | Mục đích |
| --- | --- |
| `event_id` (unique) | Nhận diện sự kiện, chống tạo lịch gửi trùng |
| `exchange`, `routing_key` | Biết chính xác đích được dùng khi publish |
| `payload`, `headers` | Đủ dữ liệu để phát lại khi cần |
| `state` | `PENDING`, `SENDING`, `ROUTED_CONFIRMED`, `UNROUTABLE`, `UNKNOWN` |
| `attempts`, `next_retry_at` | Chặn retry vô hạn và điều tiết backoff |
| `last_reply_code`, `last_reply_text` | Lưu nguyên nhân không route |
| `last_confirm_cause`, `updated_at` | Chẩn đoán sự cố publisher |

Trong một transaction DB, ứng dụng ghi bản ghi nghiệp vụ cùng outbox. Worker publish sau commit; khi broker confirm và không có return, chuyển outbox sang `ROUTED_CONFIRMED`. Nếu timeout hoặc mất mạng, **không chắc message chưa đến broker**, nên retry có thể dẫn tới duplicate. Consumer phải idempotent theo `eventId`.

### 10.3. Retry đúng lỗi

- **UNROUTABLE do sai routing key:** kiểm tra code/config/binding; lặp cùng message vào cùng exchange+key sai chỉ làm tăng lỗi. Có thể tạm dừng retry cho đến khi topology được sửa.
- **Publisher nack / connection failure:** retry có exponential backoff, jitter, số lần tối đa và quan sát lỗi.
- **Confirm timeout:** đánh dấu UNKNOWN, đối soát trước khi đánh giá fail; nếu retry cần xử lý trùng ở downstream.
- **Exchange không tồn tại:** kiểm tra thứ tự khai báo topology, vhost và permission; sửa nguyên nhân trước khi retry.
- **Alternate queue nhận message sai route:** quy trình phân loại, sửa và phát lại từ `unrouted` phải có ID và audit trail để không lặp vô hạn.

Không phát lại ngay trong `ReturnsCallback` một cách đệ quy vô hạn. Callback nên ngắn, có kiểm soát và chuyển trách nhiệm retry sang worker độc lập.

### 10.4. Khi nào nên báo lỗi đồng bộ cho HTTP caller?

Nếu API trả `202 Accepted` ngay sau ghi outbox, ý nghĩa hợp lý là **yêu cầu đã được hệ thống nhận và lưu bền vững để gửi bất đồng bộ**; nó không hứa đã vào RabbitMQ hay có consumer xử lý.

Nếu API cần chứng minh broker đã nhận và định tuyến được trước khi trả thành công, có thể đợi confirm future (với timeout hữu hạn). Tuy nhiên, ngay cả khi confirm+no return, vẫn chưa chứng minh consumer đã xử lý. Hãy công bố rõ hợp đồng API để tránh dùng một trạng thái “success” cho nhiều bước khác nhau.

## 11. Quan sát, cảnh báo và bảo mật dữ liệu trả về

### 11.1. Metric nên có

| Metric/log | Nhãn gợi ý | Mục đích |
| --- | --- | --- |
| `publisher_returns_total` | exchange, replyCode, bounded routing category | Tỷ lệ không route được |
| `publisher_confirms_total` | exchange, ack/nack | Năng lực xác nhận của broker |
| `publisher_confirm_latency_seconds` | exchange, outcome | Phát hiện nghẽn disk/network/replica |
| `publisher_unroutable_total` | exchange, eventType | Cảnh báo binding/routing lỗi |
| `publisher_unknown_total` | exchange, cause | Sự cố timeout/mất mạng |
| `outbox_pending_count` / `outbox_oldest_age` | service, eventType | Phát hiện backlog |
| `unrouted_queue_ready` | queue | Nếu dùng Alternate Exchange, theo dõi fallback queue |

**Không gắn `eventId`, `routingKey` tự do, UUID hoặc body vào nhãn metric có cardinality không giới hạn.** Dùng chúng cho structured logs có sampling/redaction; nhãn metric chỉ nên dùng nhóm định tuyến có tập giá trị nhỏ.

### 11.2. Log chẩn đoán

```text
2026-11-28T14:02:00+07:00 INFO  PUBLISH_ATTEMPT eventId=evt-92
    exchange=shop.events key=order.created mandatory=true
2026-11-28T14:02:00+07:00 WARN  PUBLISH_RETURN eventId=evt-92
    replyCode=312 replyText=NO_ROUTE exchange=shop.events key=order.created
2026-11-28T14:02:00+07:00 INFO  PUBLISH_CONFIRM eventId=evt-92 ack=true
2026-11-28T14:02:00+07:00 ERROR PUBLISH_OUTCOME eventId=evt-92 state=UNROUTABLE
```

Ví dụ log chỉ là mô phỏng. Khi có nhiều publish đồng thời, log hai callback có thể xen kẽ; phân loại theo **`eventId`/`CorrelationData`** mới chính xác. Không log payload chứa PII, thông tin thanh toán, mật khẩu hoặc access token.

### 11.3. Quy trình vận hành khi return tăng đột biến

1. Khoanh vùng exchange, event type, routing key category và thời điểm bắt đầu lỗi.
2. Kiểm tra RabbitMQ Management: vhost, exchange, bindings, queue tồn tại, quyền và trạng thái RabbitAdmin.
3. Xem deployment gần nhất có thay đổi routing key, queue name, version hoặc topology không.
4. Kiểm tra có Alternate Exchange/queue fallback hay không và liệu route đã đổi chính sách.
5. Giữ outbox, tạm dừng retry nóng, sửa binding/producer config rồi chạy phát lại theo lô có kiểm soát.
6. Đối soát sự kiện được route/consume và kiểm tra duplicate tại consumer.
7. Thêm integration test cho key/route vừa gây lỗi để ngăn tái diễn.

## 12. Bài thực hành xác nhận kết quả

### 12.1. Môi trường

- RabbitMQ có AMQP 0-9-1 tại `localhost:5672` và Management UI (nếu dùng để quan sát).
- Spring Boot + `spring-boot-starter-amqp` tương thích.
- `application.yml` ở mục 4.2 đã bật **correlated confirms, returns và mandatory**.
- Topology `shop.events`, `shop.orders.created`, binding `orders.created` đúng như mục 5.
- Không có AE hoặc binding wildcard vô tình xử lý routing key sai trong bài lab.

### 12.2. Ba ca kiểm thử cơ bản

| Ca | Thao tác | Return? | Confirm? | Kết luận |
| --- | --- | --- | --- | --- |
| T1 — Đúng route | Gửi `orders.created` vào `shop.events` | Không | Thường `ack=true` | `ROUTED_CONFIRMED`, message ở queue (chưa khẳng định xử lý) |
| T2 — Sai route | Gửi `order.created` vào `shop.events` | `312 NO_ROUTE` | Có thể vẫn `ack=true` | `UNROUTABLE`, không coi là publish hoàn thành nghiệp vụ |
| T3 — Exchange không tồn tại | Gửi vào `shop.events.missing` | Không có NO_ROUTE return theo cơ chế thông thường | Failure/channel close; kiểm tra cause | `PUBLISH_FAILURE`, sửa exchange/vhost/config |

Đừng giả định publisher confirm luôn đến tức thì. Nếu chưa nhận confirm trong khoảng test, xem network/broker và ghi `UNKNOWN` thay vì tự đoán kết quả.

### 12.3. Ca kiểm thử bổ sung

| Ca | Thay đổi | Quan sát mong đợi |
| --- | --- | --- |
| T4 — Tắt mandatory | `template.mandatory=false`, giữ returns enabled | Sai route không tạo `basic.return`; confirm vẫn có thể ack |
| T5 — Tắt publisher returns | `publisher-returns=false` | Không có hạ tầng callbacks returns; không thể kết luận routed chỉ từ confirm |
| T6 — AE fallback | Khai báo AE và queue `unrouted` | Message sai binding chính có thể đến fallback queue, không return |
| T7 — Consumer offline | Stop listener, queue/binding vẫn tồn tại | Không return; message đợi ở queue |
| T8 — Chỉ còn một binding trong hai queue mong đợi | Gỡ một binding | Không return nếu vẫn route được queue còn lại |
| T9 — Mất mạng trước confirm | Ngắt connection ngay sau publish | Timeout/nack/framework failure; outbox giữ trạng thái UNKNOWN |
| T10 — Tốc độ lớn | Phát hàng nghìn message với ID riêng | Callback không làm nghẽn, kết quả gắn đúng `CorrelationData` |
| T11 — Queue đã nhận rồi dead-letter | Reject ở consumer/TTL | Không có publisher return bổ sung; kiểm tra DLQ/metrics riêng |
| T12 — Nhiều template | Có template A/B, mỗi cái callback riêng | Không ghi đè callback vô ý; kết quả của từng template đúng |

### 12.4. Tiêu chí đạt

Người học hoàn thành bài khi:

- Chỉ đúng ba cấu hình Spring Boot cần cho **returns + mandatory + correlated confirms**.
- Chủ động tạo được `NO_ROUTE` và đọc được exchange, routing key, reply code/text, message ID.
- Giải thích được tình huống **`ack=true` cùng lúc với returned message**.
- Không coi **exchange không tồn tại** là cùng lỗi với **không có binding khớp**.
- Biết kết hợp `CorrelationData.getReturned()` với confirm future theo từng publish.
- Biết giới hạn của mandatory: chỉ cần một queue phù hợp, không xác nhận consumer success.
- Có phương án outbox, retry có giới hạn, idempotency và monitor trong bài toán production.

## 13. Câu hỏi tự kiểm tra

1. **Exchange tồn tại nhưng không có binding khớp; mandatory=false. Điều gì xảy ra?** — Message có thể bị bỏ hoặc route qua AE; không có return vì mandatory.
2. **Bật `publisher-returns=true` nhưng không bật mandatory có đủ để nhận `NO_ROUTE` không?** — Không.
3. **Publisher confirm `ack=true` có bảo đảm message đã vào queue?** — Không; có thể `basic.return` do không route được.
4. **Kết hợp confirm và return phân loại thế nào?** — `ack=true` và `getReturned()!=null` nghĩa là message không route được; `ack=true` và return null (trong cấu hình đảm bảo) nghĩa là broker đã xác nhận publish có route.
5. **Exchange không tồn tại sẽ trả `NO_ROUTE` qua `ReturnsCallback`?** — Thông thường không. Broker đóng channel vì lỗi exchange.
6. **Mandatory có kiểm tra consumer đã online chưa?** — Không, chỉ xét đường định tuyến tới queue.
7. **Dự kiến gửi đến hai queue nhưng chỉ có một binding, có nhận return không?** — Không nếu vẫn route được đến một queue.
8. **Có AE fallback thành công thì sao?** — Message có thể đi vào queue fallback và không return.
9. **Làm sao gắn return/confirm với từng sự kiện trong hệ thống nhiều publisher?** — Dùng `CorrelationData` với ID duy nhất, message ID và xử lý tập trung.
10. **Timeout future confirm có nghĩa broker không lưu message?** — Không; đó là trạng thái chưa chắc chắn, cần đối soát và idempotency.
11. **Callback return có nên đọc lại DB và publish đệ quy ngay không?** — Không nên; xử lý nhẹ và chuyển sang worker retry có backoff.
12. **DLX và publisher returns khác nhau ở đâu?** — DLX xử lý message sau khi đã vào queue; returns phản ánh exchange không route được lúc publish.

## 14. Ghi nhớ

- `publisher-returns=true` bật hạ tầng; `template.mandatory=true` yêu cầu broker trả message **không route được**; `publisher-confirm-type=correlated` cung cấp kết quả confirm theo từng lần publish.
- **`ReturnsCallback`** nhận `ReturnedMessage` với `replyCode`, `replyText`, `exchange`, `routingKey`, body/properties.
- **`ack=true` vẫn có thể đi cùng `NO_ROUTE` return**. Kiểm tra `CorrelationData.getReturned()` trước khi coi một publish đã được broker xác nhận **và định tuyến được**.
- Exchange **không tồn tại** thường gây **channel exception**, không phải `NO_ROUTE` return.
- `mandatory` yêu cầu ít nhất một queue phù hợp; nó không chứng minh mọi queue mong đợi đều có binding, có consumer online hay consumer đã xử lý xong.
- Bảo vệ dữ liệu bằng **outbox, timeout, retry có kiểm soát, consumer idempotency** và kiểm tra topology khi có return.
- Tách logs/metrics publish, routing, consumer ack và DLQ để điều tra đúng tầng phát sinh sự cố.

## Tài liệu tham khảo

- [Spring AMQP — AmqpTemplate / Correlated Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): mandatory, ReturnsCallback, CorrelationData, thứ tự return/confirm.
- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): CachingConnectionFactory, ConfirmType.CORRELATED, publisherReturns.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `spring.rabbitmq.publisher-returns`, `publisher-confirm-type` và `template.mandatory`.
- [Spring AMQP Samples — Publisher Confirms and Returns](https://github.com/spring-projects/spring-amqp-samples/tree/main/spring-rabbit-confirms-returns): ví dụ cấu hình và callback.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): mandatory, unroutable messages, Alternate Exchange và lỗi exchange không tồn tại.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): thứ tự `basic.return` và publisher `basic.ack`, broker confirms.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): định tuyến, xác nhận và handling khi mất kết nối.

