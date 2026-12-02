# Publisher, broker và consumer trong RabbitMQ: trách nhiệm của từng bên

## Mục tiêu bài học

Trong hệ thống nhắn tin bất đồng bộ, một ứng dụng không nhất thiết gọi trực tiếp ứng dụng còn lại. **Publisher** gửi thông điệp tới **RabbitMQ broker**; broker định tuyến và giữ thông điệp trong **queue**; **consumer** nhận và xử lý thông điệp khi có khả năng. Sau bài này, bạn có thể:

- Giải thích trách nhiệm và ranh giới của publisher, broker, consumer.
- Lần theo đường đi của thông điệp qua **exchange → binding → queue → consumer**.
- Phân biệt **publisher confirm** với **consumer acknowledgement** (ack).
- Xác định bên nào cần xử lý lỗi khi gửi, không định tuyến được, hoặc xử lý nghiệp vụ thất bại.
- Đọc một ví dụ Java/Spring AMQP có publisher, cấu hình broker và consumer.

Ví dụ xuyên suốt: **Order Service** phát sự kiện `order.created` khi đơn hàng được tạo. **Billing Service** nhận sự kiện để tạo yêu cầu thanh toán. RabbitMQ giúp hai dịch vụ không cần chạy cùng lúc và không cần biết địa chỉ mạng trực tiếp của nhau.

## 1. Ba vai trò và ranh giới trách nhiệm

| Thành phần | Là gì? | Trách nhiệm chính | Không nên giả định |
| --- | --- | --- | --- |
| **Publisher (producer)** | Ứng dụng phát thông điệp; ví dụ Order Service | Tạo payload và metadata đúng hợp đồng, chọn exchange và routing key, gửi thông điệp, theo dõi kết quả publish và xử lý trường hợp chưa chắc broker nhận | Gọi `publish()` thành công đồng nghĩa consumer đã xử lý đơn hàng |
| **Broker (RabbitMQ)** | Máy chủ/cụm RabbitMQ, quản lý exchange, binding, queue và các kết nối | Nhận publish, định tuyến theo cấu hình, lưu/đệm thông điệp trong queue, phân phối cho consumer, quản lý trạng thái giao nhận và các chính sách vận hành | Broker hiểu hoặc thực thi nghiệp vụ tạo hóa đơn của Billing Service |
| **Consumer** | Ứng dụng đăng ký nhận thông điệp từ queue; ví dụ Billing Service | Nhận, kiểm tra và giải mã payload, thực hiện nghiệp vụ, xử lý trùng lặp/lỗi, xác nhận ack/nack phù hợp và kiểm soát tốc độ xử lý | Chỉ cần nhận được dữ liệu là được phép ack, dù tác vụ nghiệp vụ chưa hoàn thành |

**Vai trò gắn với luồng thông điệp, không cố định theo ứng dụng.** Billing Service là consumer của `order.created`, nhưng có thể đồng thời là publisher của sự kiện `invoice.created`. Một queue cũng có thể phục vụ nhiều consumer.

### Các bộ phận ở *bên trong* broker

- **Exchange:** điểm publisher gửi thông điệp tới trong mô hình AMQP 0-9-1. Exchange quyết định thông điệp được chuyển tới queue nào dựa trên loại exchange và binding.
- **Binding:** liên kết exchange với queue (hoặc exchange khác), có thể kèm binding key/điều kiện định tuyến.
- **Queue:** nơi giữ các thông điệp đang chờ được phân phối; consumer đọc từ queue, không đọc trực tiếp từ exchange.
- **Routing key:** chuỗi publisher gắn khi publish; cách sử dụng phụ thuộc loại exchange. Với **direct exchange**, routing key phải khớp binding key để tuyến tới queue tương ứng. Với **fanout exchange**, routing key thường bị bỏ qua; với **topic exchange**, các mẫu như `orders.*` và `orders.#` dùng để khớp.

> **Điểm dễ nhầm:** Publisher không phải lúc nào cũng “gửi thẳng vào queue”. Trong AMQP 0-9-1, publisher gửi tới **exchange**. Trường hợp trông như gửi thẳng tới queue thường là đang sử dụng **default exchange** (exchange tên rỗng `""`), tự động định tuyến theo tên queue.

## 2. Đường đi của một thông điệp

```mermaid
flowchart LR
    P["Order Service<br/>Publisher"] -->|"publish: orders.created"| X["Exchange<br/>orders.events (direct)"]
    X -->|"binding key: orders.created"| Q["Queue<br/>billing.orders.q"]
    Q -->|"deliver"| C["Billing Service<br/>Consumer"]
    C -. "ack / nack" .-> Q
    X -. "không có tuyến phù hợp" .-> U["Unroutable<br/>return hoặc loại bỏ theo cấu hình"]
```

Ví dụ sử dụng direct exchange `orders.events`, queue `billing.orders.q`, binding key `orders.created`. Trình tự thông thường:

1. **Publisher** tạo sự kiện có dữ liệu đơn hàng và gửi nó tới exchange `orders.events` với routing key `orders.created`.
2. **Broker** nhận publish rồi kiểm tra các binding của exchange.
3. **Exchange** định tuyến bản sao thông điệp tới các queue phù hợp. Một publish có thể tới **không, một hoặc nhiều queue**; “có exchange” không bảo đảm luôn có queue nhận.
4. **Queue** giữ thông điệp nếu chưa thể giao ngay; với consumer đang hoạt động và có hạn mức nhận, broker có thể chuyển giao ngay.
5. **Broker** phân phối thông điệp từ `billing.orders.q` cho một consumer đã đăng ký với queue đó.
6. **Consumer** xử lý nghiệp vụ (ví dụ ghi nhận yêu cầu thanh toán vào cơ sở dữ liệu).
7. Nếu sử dụng **manual acknowledgement**, consumer gửi `basic.ack` *sau khi* xử lý thành công; nếu thất bại, consumer có thể `basic.nack`/`basic.reject` với quyết định đưa lại vào queue hoặc không.

Không có cuộc gọi HTTP trực tiếp từ Order Service sang Billing Service trong luồng này. **Bất đồng bộ** nghĩa là thời điểm publisher gửi và thời điểm consumer hoàn tất công việc có thể cách nhau đáng kể. RabbitMQ giúp tách biệt thời điểm hoạt động của hai ứng dụng, nhưng không tự bảo đảm hệ thống không bao giờ mất dữ liệu hoặc xử lý trùng.

## 3. Publisher phải chịu trách nhiệm về điều gì?

Publisher là **chủ sở hữu việc phát hành thông điệp**.

**Chuẩn bị thông điệp đúng hợp đồng**

- Chọn loại thông điệp/sự kiện và phiên bản schema; ví dụ `OrderCreatedV1`.
- Truyền dữ liệu đủ cho consumer xử lý, không đưa thông tin nhạy cảm không cần thiết vào payload.
- Gắn `eventId` duy nhất, `orderId`, thời điểm tạo và `correlationId` (khi cần lần theo một giao dịch qua nhiều dịch vụ).
- Chọn exchange, routing key và các thuộc tính cần thiết (ví dụ `contentType`, chế độ persistent khi muốn lưu bền).

**Phát hành và theo dõi kết quả**

- Quản lý kết nối tới broker, quyền publish và xử lý lỗi kết nối.
- Dùng **publisher confirms** để biết broker đã tiếp nhận trách nhiệm đối với publish theo ngữ nghĩa của queue. Ghi thành công vào socket **không** đủ để suy ra broker đã nhận và lưu an toàn.
- Khi cần phát hiện thông điệp **không có queue phù hợp**, sử dụng `mandatory` cùng cơ chế nhận `basic.return` (và xử lý callback tương ứng) trong AMQP 0-9-1. Publisher confirm **không thay thế** phát hiện unroutable: broker vẫn có thể confirm một publish không định tuyến được.
- Thiết kế retry có kiểm soát và `eventId` ổn định: nếu mất kết nối trước khi nhận confirm, publisher có thể không biết broker đã nhận hay chưa. Publish lại có thể tạo thông điệp trùng.

**Tính nhất quán với dữ liệu nghiệp vụ:** Khi nghiệp vụ vừa ghi database vừa phát sự kiện, hai thao tác riêng biệt có thể thành công/thất bại lệch nhau. Mô hình **transactional outbox** (ghi bản ghi sự kiện cùng transaction nghiệp vụ, sau đó tiến trình khác publish) là một cách giảm rủi ro đó. Publisher vẫn cần theo dõi confirm và xử lý gửi lại.

## 4. Broker phải chịu trách nhiệm về điều gì?

RabbitMQ là **chủ sở hữu hạ tầng truyền và phân phối thông điệp**. Broker quản lý exchange, binding, queue, consumer registration và trạng thái giao nhận. Broker:

- Kiểm tra quyền truy cập trong virtual host, chấp nhận hoặc từ chối kết nối và thao tác.
- Định tuyến theo loại exchange và binding; một thông điệp có thể được sao chép vào nhiều queue khác nhau nếu có nhiều tuyến phù hợp.
- Giữ thông điệp theo **loại queue**, chính sách độ bền, trạng thái bộ nhớ/đĩa và cơ chế nhân bản được cấu hình.
- Điều phối giao nhận giữa các consumer đang theo dõi cùng queue. Trong trường hợp **competing consumers**, mỗi lần giao thông điệp cụ thể sẽ tới một consumer tại một thời điểm; khi thất bại có thể được giao lại.
- Giới hạn lượng thông điệp chưa được ack thông qua **prefetch**, thực hiện redelivery khi phù hợp và áp dụng dead-lettering khi đã cấu hình.
- Cung cấp log/metrics để vận hành: số thông điệp ready/unacked, tốc độ publish/deliver/ack, số consumer, tài nguyên, lỗi kết nối.

**Broker không quyết định giao dịch kinh doanh đã thành công hay chưa.** Nó chỉ biết tín hiệu giao nhận từ giao thức. Broker cũng không bảo đảm mọi thông điệp đều bền qua lỗi máy chủ chỉ nhờ tên queue: độ bền còn phụ thuộc loại queue, khai báo durable, độ bền thông điệp, publisher confirms và cấu hình cụm.

**Queue không phải một bản sao của consumer.** Consumer có thể ngắt kết nối trong khi queue vẫn tồn tại; khi quay lại, nó tiếp tục nhận những thông điệp còn tồn theo chính sách của queue. Ngược lại, nếu một thông điệp đã bị ack/xóa, broker không có trách nhiệm chạy lại logic nghiệp vụ.

## 5. Consumer phải chịu trách nhiệm về điều gì?

Consumer là **chủ sở hữu việc xử lý nghiệp vụ sau khi nhận**:

1. Đăng ký nhận từ đúng queue và có quyền `read`.
2. Kiểm tra định dạng, phiên bản dữ liệu và tính hợp lệ của thông điệp.
3. Xử lý nghiệp vụ: gọi API, ghi database, tính toán; đặt transaction ở nơi phù hợp.
4. Làm cho xử lý **idempotent** khi có thể, chẳng hạn dùng `eventId` và ràng buộc unique để một sự kiện gửi lặp không tạo hai hóa đơn.
5. Chỉ **ack** sau khi các hiệu ứng nghiệp vụ cần thiết đã hoàn tất hoặc được ghi nhận an toàn.
6. Phân loại lỗi tạm thời và lỗi không thể khắc phục; dùng retry có giới hạn, dead-letter queue (DLQ) và cảnh báo thay vì requeue vô hạn.
7. Giới hạn số tác vụ đồng thời/prefetch phù hợp tài nguyên, theo dõi thời gian xử lý và dừng ứng dụng có kiểm soát.

Trong AMQP 0-9-1, broker thường **push** delivery tới consumer lâu dài thông qua `basic.consume`. Cách gọi `basic.get` liên tục để hỏi queue thường kém hiệu quả, nhất là lúc queue rỗng.

### Một queue có nhiều consumer thì sao?

Với nhiều consumer cạnh tranh trên **cùng một queue**, mỗi bản tin được giao cho một consumer trong mỗi lần giao; các consumer chia sẻ tải. Điều này **khác** với việc muốn hai dịch vụ đều nhận mọi sự kiện: khi đó thông thường tạo **hai queue**, mỗi queue có binding phù hợp với cùng exchange. Hệ thống có retry và consumer song song không nên mặc nhiên dựa vào thứ tự xử lý giống thứ tự publish.

## 6. Hai loại xác nhận rất khác nhau

| Tín hiệu | Ai gửi cho ai? | Nó nói lên điều gì? | Điều **không** được bảo đảm |
| --- | --- | --- | --- |
| **Publisher confirm** | Broker → publisher | Broker đã nhận trách nhiệm cho publish theo ngữ nghĩa AMQP/đích được định tuyến; có thể `ack` hoặc `nack` | Consumer đã nhận, chạy xong hoặc commit tác vụ |
| **Consumer acknowledgement** (`basic.ack`) | Consumer → broker | Consumer báo đã xử lý delivery và broker được phép xóa bản tin khỏi queue khi thích hợp | Publisher được thông báo rằng nghiệp vụ đã thành công |
| **Negative acknowledgement** (`basic.nack`/`basic.reject`) | Consumer → broker | Consumer từ chối delivery; có thể yêu cầu `requeue=true` hoặc `false` | Lỗi sẽ tự sửa hoặc nhất thiết sẽ được gửi tới DLQ |
| **Return của publish** (`basic.return`) | Broker → publisher, nếu publish `mandatory` không định tuyến được | Không có queue phù hợp với publish này | Kết quả xử lý của consumer |

Publisher confirm và consumer acknowledgement là **hai luồng độc lập**. Ví dụ: broker có thể confirm khi thông điệp đã được chấp nhận vào queue, trong khi consumer đang tắt và chưa xử lý gì. Khi consumer xử lý xong rồi gửi ack, ack đó cũng không phải một phản hồi nghiệp vụ gửi trực tiếp tới publisher. Nếu Order Service cần biết hóa đơn đã được tạo, Billing Service nên phát **một sự kiện kết quả** hoặc triển khai mẫu request/reply riêng.

**Bẫy về ack:** Trong Spring AMQP, `acknowledge-mode: auto` nghĩa là **Spring listener container** quyết định gửi ack sau khi hàm listener hoàn tất thành công; nó không tương đương với AMQP `autoAck=true` (broker xem như đã ack ngay khi giao). Để tự quyết định thời điểm, dùng `acknowledge-mode: manual`.

## 7. Ví dụ Java với Spring AMQP

Ví dụ sau dùng Spring Boot có dependency `spring-boot-starter-amqp`. Để minh họa rõ luồng, payload chỉ là `orderId` dạng `String`. Trong ứng dụng thật, nên dùng sự kiện có schema/version và mã định danh riêng. Ví dụ giả định RabbitMQ đã chạy và cấu hình kết nối phù hợp.

### Bước 1: Khai báo đường định tuyến trên broker

```java
import org.springframework.amqp.core.*;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RabbitTopology {
    @Bean
    public Declarables orderMessaging() {
        DirectExchange events = new DirectExchange("orders.events", true, false);
        DirectExchange deadLetters = new DirectExchange("orders.dlx", true, false);

        Queue queue = QueueBuilder.durable("billing.orders.q")
                .deadLetterExchange("orders.dlx")
                .deadLetterRoutingKey("billing.failed")
                .build();
        Queue deadQueue = QueueBuilder.durable("billing.orders.dlq").build();

        return new Declarables(
                events, deadLetters, queue, deadQueue,
                BindingBuilder.bind(queue).to(events).with("orders.created"),
                BindingBuilder.bind(deadQueue).to(deadLetters).with("billing.failed")
        );
    }
}
```

Spring AMQP khai báo exchange, queue và binding qua RabbitMQ. Bài này cấu hình dead-letter bằng queue arguments để thấy rõ luồng; trong môi trường vận hành, RabbitMQ khuyến nghị dùng **policy** cho nhiều thiết lập DLX để có thể thay đổi mà không cần khai báo lại queue.

### Bước 2: Publisher phát sự kiện

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void orderCreated(String orderId) {
        // exchange, routing key, payload
        rabbitTemplate.convertAndSend("orders.events", "orders.created", orderId);
    }
}
```

`convertAndSend()` yêu cầu RabbitTemplate **gửi** thông điệp; bản thân lời gọi không chứng minh Billing Service đã xử lý thành công. Để phát hiện publish thất bại trong hệ thống thật, cấu hình **correlated publisher confirms**, xử lý `ConfirmCallback`, bật `mandatory` và xử lý `ReturnsCallback` nếu cần bắt trường hợp unroutable; thêm chiến lược gửi lại an toàn.

### Bước 3: Consumer xử lý và xác nhận

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 10
```

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.AmqpHeaders;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
public class BillingConsumer {
    @RabbitListener(queues = "billing.orders.q")
    public void onOrderCreated(
            String orderId,
            Channel channel,
            @Header(AmqpHeaders.DELIVERY_TAG) long deliveryTag) throws IOException {
        try {
            // Minh họa: thay bằng giao dịch tạo yêu cầu thanh toán có tính idempotent.
            if (orderId == null || orderId.isBlank()) {
                throw new IllegalArgumentException("Missing orderId");
            }
            System.out.println("Create billing request for " + orderId);

            // Chỉ xác nhận sau khi nghiệp vụ thật đã hoàn tất an toàn.
            channel.basicAck(deliveryTag, false);
        } catch (Exception processingError) {
            // Không đưa lại queue; broker đưa tới DLQ đã khai báo ở trên.
            channel.basicNack(deliveryTag, false, false);
        }
    }
}
```

Điểm cần hiểu trong ví dụ:

- **Publisher:** chọn đích logic và gửi nội dung `orderId`.
- **Broker:** dùng binding `orders.created` để đưa bản tin vào `billing.orders.q`; nếu consumer từ chối với `requeue=false`, broker chuyển qua `orders.dlx` rồi đến `billing.orders.dlq` theo cấu hình ở trên.
- **Consumer:** quyết định nghiệp vụ thành công hay thất bại, rồi mới `basicAck` hoặc `basicNack`. `prefetch: 10` giới hạn số delivery chưa ack mà broker có thể cấp cho mỗi consumer theo cấu hình listener.

Ví dụ cố ý **không** triển khai retry tự động. Hệ thống thật cần phân loại lỗi: lỗi tạm thời có thể retry có giới hạn và backoff; dữ liệu không hợp lệ nên đưa tới DLQ để điều tra. Một consumer chỉ làm `System.out.println` không đại diện cho việc commit dữ liệu thật. Tránh ack trước khi ghi dữ liệu bền vững.

## 8. Khi sự cố xảy ra, ai xử lý?

| Tình huống | Biểu hiện | Trách nhiệm / hướng xử lý |
| --- | --- | --- |
| Publisher mất kết nối lúc publish | Không biết broker đã nhận chưa | **Publisher** dùng confirms, theo dõi trạng thái chưa chắc chắn và gửi lại có kiểm soát; **consumer** phải chịu được sự kiện trùng |
| Publish tới exchange nhưng không queue nào khớp | Thông điệp unroutable | **Broker** xử lý theo cấu hình; **publisher** dùng `mandatory`/return hoặc alternate exchange nếu yêu cầu không được làm rơi |
| Consumer chưa chạy | Queue có message ready tăng | **Broker** giữ message theo chính sách queue; **đội vận hành/consumer** khôi phục xử lý, theo dõi backlog và dung lượng |
| Consumer lỗi trước khi ack | Message có thể được giao lại sau khi channel/connection đóng | **Consumer** phải xử lý idempotent; **broker** redeliver theo cơ chế của queue và acknowledgement |
| Consumer xử lý lỗi vĩnh viễn | Thử lại liên tục không có ích | **Consumer** phân loại lỗi, dùng nack hoặc chiến lược retry; **broker** dead-letter khi đã được cấu hình; **vận hành** theo dõi DLQ |
| Consumer xử lý chậm hơn tốc độ gửi | Queue dồn, độ trễ tăng | **Consumer** tối ưu xử lý và giới hạn prefetch/concurrency; **publisher** kiểm soát tốc độ; **broker** hỗ trợ back-pressure, cảnh báo tài nguyên |
| Broker/node gặp sự cố | Có thể mất kết nối hoặc gián đoạn giao nhận | **Vận hành** cấu hình độ bền, giám sát và phục hồi cụm; **publisher/consumer** kết nối lại và bảo đảm xử lý trường hợp giao lại |

### Không có “exactly once” tự động cho nghiệp vụ

Khi mạng chập chờn, publisher có thể publish lại sau khi thiếu confirm; consumer có thể đã commit database nhưng crash trước khi ack. Trong hai trường hợp, sự kiện có thể được xử lý lại. Một thiết kế thực tiễn là **at-least-once delivery + consumer idempotent**, kèm cơ chế lưu `eventId` đã xử lý hoặc unique constraint trong cùng transaction nghiệp vụ.

Đặt `durable=true` cho queue và `persistent` cho thông điệp giúp tăng độ bền nhưng **không thay thế** publisher confirms, consumer acknowledgements và thiết kế xử lý lỗi. Với quorum queue, việc nhân bản và xác nhận phụ thuộc quorum; chi tiết này thuộc phần chuyên sâu về độ tin cậy và vận hành RabbitMQ.

## 9. Tự kiểm tra kiến thức

**Tình huống A:** Order Service nhận publisher confirm thành công, nhưng Billing Service đang tắt. Đã tạo hóa đơn chưa?  
**Đáp án:** Chưa thể khẳng định. Confirm chỉ phản ánh trách nhiệm của broker đối với publish, không phản ánh kết quả nghiệp vụ của consumer.

**Tình huống B:** Hai bản sao Billing Service cùng consume từ `billing.orders.q`. Có phải mỗi bản sao đều nhận một bản của mọi đơn hàng?  
**Đáp án:** Không. Chúng là competing consumers trên cùng queue. Muốn hai dịch vụ độc lập đều nhận mọi sự kiện, tạo queue riêng cho từng nhóm subscriber với binding phù hợp.

**Tình huống C:** Billing Service ghi hóa đơn vào database thành công, rồi mất kết nối trước khi ack. Khi kết nối lại điều gì có thể xảy ra?  
**Đáp án:** Thông điệp có thể được giao lại. Cần kiểm tra `eventId` hoặc khóa nghiệp vụ để tránh tạo hóa đơn trùng.

**Tình huống D:** Publisher gửi `orders.cancelled` tới direct exchange nhưng chỉ có binding `orders.created`. Consumer có nhận không?  
**Đáp án:** Không qua binding đó. Publish không định tuyến được phải được phát hiện và xử lý nếu dữ liệu quan trọng.

## Ghi nhớ

**Publisher chịu trách nhiệm tạo và phát hành thông điệp; broker chịu trách nhiệm định tuyến, lưu giữ và phân phối; consumer chịu trách nhiệm xử lý nghiệp vụ và xác nhận kết quả xử lý.** Các trách nhiệm này phối hợp nhưng không thay thế nhau. Luồng `publisher → exchange → queue → consumer` là nền tảng để hiểu các bài sau về publisher confirms, acknowledgements, retry, dead-letter, quorum queues, giới hạn tải, bảo mật và vận hành cụm.

### Tài liệu tham khảo

- [RabbitMQ — AMQP 0-9-1 Model Explained](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
