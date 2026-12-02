# Exchange, binding, queue và consumer trong RabbitMQ

Trong chương **Tổng quan RabbitMQ**, bài này giải thích bốn thành phần cốt lõi của việc truyền thông điệp bất đồng bộ: **exchange** (bộ định tuyến), **binding** (liên kết định tuyến), **queue** (hàng đợi) và **consumer** (bên nhận/xử lý). Đây là nền tảng để xây dựng hệ thống nhắn tin với RabbitMQ qua Java hoặc Spring AMQP, trước khi tìm hiểu sâu hơn về publisher confirm, acknowledgement, retry, dead-letter, quorum queue, kiểm soát tải, bảo mật và vận hành cụm.

## 1. Từ publisher đến consumer: đường đi của một thông điệp

Giả sử dịch vụ Đơn hàng vừa tạo đơn `O-1001` và muốn báo cho dịch vụ Kho cùng dịch vụ Kiểm toán. Dịch vụ Đơn hàng đóng vai trò **publisher**: tạo thông điệp và gửi vào một **exchange**. Exchange xem quy tắc **binding** để chọn các **queue** đích. Mỗi queue giữ thông điệp cho tới khi một **consumer** nhận và xử lý theo cơ chế xác nhận đã cấu hình.

```mermaid
flowchart LR
    P["Publisher: Order Service"] -->|"exchange=app.events; routingKey=orders.created"| E{"Topic exchange: app.events"}
    E -->|"binding key: orders.created"| Q1[("orders.created.q")]
    E -->|"binding key: orders.*"| Q2[("orders.audit.q")]
    Q1 -->|"một consumer nhận"| C1["Consumer Kho A"]
    Q1 -. "hoặc" .-> C2["Consumer Kho B"]
    Q2 --> C3["Consumer Kiểm toán"]
```

Với thông điệp có `routingKey=orders.created`, **cả hai queue** trong hình đều khớp binding, nên mỗi queue nhận một bản sao. Tuy nhiên, hai consumer A và B cùng đọc từ `orders.created.q` là **competing consumers**: thông thường một lần giao thông điệp chỉ tới một trong hai consumer, không phát một bản sao riêng cho từng consumer. Nếu xử lý thất bại và thông điệp được giao lại, consumer nhận lần sau có thể khác.

Luồng xử lý gồm các bước:

1. Publisher gửi **payload** (nội dung), **exchange name**, **routing key** và có thể thêm các **message properties/headers**.
2. Exchange áp dụng loại exchange và các binding hiện có để tìm queue phù hợp. Exchange làm nhiệm vụ định tuyến; nó **không phải kho lưu thông điệp**.
3. Queue giữ thông điệp đang chờ giao (trạng thái *ready*) hoặc theo dõi thông điệp đã giao nhưng chưa được xác nhận (trạng thái *unacknowledged*).
4. Consumer nhận thông điệp từ queue, xử lý nghiệp vụ và xác nhận hoặc từ chối việc giao thông điệp tùy chế độ acknowledgement.

Điểm cần nhớ: **publisher gửi tới exchange; consumer đọc từ queue; binding nối exchange với queue theo quy tắc định tuyến**. Publisher thường không cần biết tên consumer, số lượng consumer hoặc máy đang chạy chúng.

## 2. Exchange: quyết định queue đích

Một exchange có **tên**, **loại**, và các thuộc tính như `durable` (khai báo còn tồn tại sau khi broker khởi động lại) hoặc `auto-delete` (có thể tự xóa khi không còn được sử dụng theo quy tắc của broker). Loại exchange quyết định cách sử dụng routing key và binding.

| Loại exchange | Cách định tuyến | Ví dụ điển hình |
| --- | --- | --- |
| **Direct** | Chọn queue có **binding key bằng chính xác routing key**. | `billing.paid` đưa tới queue đăng ký `billing.paid`. |
| **Topic** | So khớp các từ trong routing key phân tách bằng dấu chấm (`.`) với mẫu binding. | `orders.*` nhận `orders.created`, `orders.cancelled`. |
| **Fanout** | Gửi tới **mọi queue được bind**; bỏ qua routing key khi định tuyến. | Phát sự kiện làm mới cấu hình tới nhiều dịch vụ. |
| **Headers** | So khớp **message headers** theo các điều kiện của binding, thay vì dựa vào routing key. | Định tuyến theo `format=pdf`, `region=vn`. |
| **Default exchange** | Exchange direct có **tên rỗng `""`**; các queue được tự động bind bằng tên queue. | Gửi trực tiếp tới queue `jobs.email.q` bằng routing key cùng tên. |

### Direct exchange: so khớp chính xác

Với exchange `billing.direct`, hai queue được bind tương ứng bằng `billing.paid` và `billing.failed`. Một thông điệp mang routing key `billing.paid` chỉ tới các queue có binding key **bằng đúng** `billing.paid`. Không có tính năng tự tách theo dấu chấm; đây chỉ là một chuỗi cần trùng khớp.

Nhiều queue có thể cùng bind với một direct exchange bằng **cùng binding key**. Khi đó, một thông điệp khớp key sẽ được định tuyến tới **tất cả queue ấy**, chứ direct exchange không mặc nhiên chọn ngẫu nhiên một queue.

### Topic exchange: so khớp theo mẫu

Trong topic exchange, routing key thường gồm các từ được ngăn bằng dấu chấm, chẳng hạn `orders.created`, `orders.eu.created` hoặc `payments.refunded`.

- `*` trong **binding key** khớp **đúng một từ**.
- `#` trong **binding key** khớp **không, một hoặc nhiều từ**.
- Một từ bình thường trong binding key phải trùng từ tương ứng trong routing key.

| Binding key | `orders.created` | `orders.eu.created` | `orders` | `payments.created` |
| --- | :---: | :---: | :---: | :---: |
| `orders.created` | Có | Không | Không | Không |
| `orders.*` | Có | Không | Không | Không |
| `orders.#` | Có | Có | Có | Không |
| `#.created` | Có | Có | Không | Có |

Ví dụ, queue `orders.audit.q` bind bằng `orders.#` có thể nhận mọi thông điệp thuộc nhóm `orders`. Queue `orders.created.q` bind bằng `orders.created` chỉ nhận sự kiện tạo đơn. Chính **binding** quyết định đối tượng nhận thông điệp; tên queue có thể đặt theo quy ước bất kỳ.

### Fanout và headers exchange

Với fanout exchange `system.broadcast`, nếu ba queue đã bind thì một lần publish sẽ tạo tối đa một bản giao cho **mỗi queue phù hợp**, bất kể routing key gửi kèm là gì. Fanout hữu ích khi muốn nhiều nhóm consumer cùng xử lý một sự kiện theo các mục đích độc lập.

Với headers exchange, binding chứa các cặp điều kiện header và tùy chọn `x-match=all` (phải khớp mọi điều kiện) hoặc `x-match=any` (chỉ cần khớp một điều kiện). Cơ chế này hữu ích khi cần định tuyến theo thuộc tính thông điệp thay vì tên sự kiện, nhưng phức tạp hơn direct/topic và không nên chọn nếu routing key đã diễn tả đầy đủ nghiệp vụ.

**Default exchange** là một trường hợp đặc biệt cần phân biệt: khi dùng `exchange=""` và `routingKey="jobs.email.q"`, RabbitMQ định tuyến tới queue có tên `jobs.email.q` nếu queue đó tồn tại. Nó tiện cho gửi thẳng tới một queue, nhưng khi mở rộng sang nhiều dịch vụ, exchange được đặt tên và binding rõ ràng thường giúp tách publisher khỏi cấu trúc queue tốt hơn.

## 3. Binding: quy tắc nối exchange với queue

Một **binding** là quan hệ được khai báo giữa exchange và queue, có thể đi kèm **binding key** hoặc **arguments**. Tạo queue chưa đủ để nó nhận thông điệp publish tới một exchange tùy chỉnh; cần khai báo binding phù hợp. Ngược lại, một queue có thể nhận từ nhiều exchange, và một exchange có thể định tuyến tới nhiều queue.

Ví dụ với topic exchange `app.events`:

| Queue | Binding key | Thông điệp nhận được |
| --- | --- | --- |
| `orders.created.q` | `orders.created` | Chỉ sự kiện tạo đơn. |
| `orders.audit.q` | `orders.#` | Mọi sự kiện có tiền tố chủ đề `orders`. |
| `all.created.q` | `#.created` | Sự kiện kết thúc bằng `.created` hoặc chỉ có từ `created`. |

Nếu cùng một queue có **hai binding** đều khớp cùng một thông điệp từ cùng một exchange, RabbitMQ **không tạo hai bản sao vào chính queue đó chỉ vì có hai binding**. Ngược lại, hai queue khác nhau cùng khớp sẽ nhận hai bản sao độc lập. Đây là khác biệt quan trọng giữa **nhân bản theo queue** và **chia việc giữa các consumer của một queue**.

Nên đặt routing key theo ý nghĩa nghiệp vụ ổn định, ví dụ `orders.created`, hơn là theo tên server hoặc tên class. Nhờ vậy, có thể thêm queue cho dịch vụ mới bằng cách khai báo binding mà không sửa publisher.

## 4. Queue: nơi giữ và phân phối thông điệp

Queue là bộ đệm giữa tốc độ phát sinh sự kiện và tốc độ xử lý. Publisher có thể gửi thông điệp trong lúc consumer bận hoặc tạm dừng; thông điệp sẽ chờ trong queue **nếu việc định tuyến thành công và queue còn khả năng tiếp nhận**.

Các thuộc tính thường gặp:

| Thuộc tính/cơ chế | Ý nghĩa |
| --- | --- |
| `durable` | Định nghĩa queue được giữ qua lần khởi động lại broker. **Không tự nó bảo đảm từng thông điệp tồn tại lâu dài.** |
| `exclusive` | Queue chỉ được sử dụng bởi connection sở hữu nó; thường dùng cho hàng đợi tạm. |
| `autoDelete` | Queue được tự xóa sau khi consumer cuối cùng ngắt kết nối, theo điều kiện của RabbitMQ. |
| Message persistence | Thông điệp có delivery mode phù hợp để được lưu bền vững; thường đi cùng queue durable và cần publisher confirm để xác định broker đã nhận. |
| TTL / giới hạn độ dài | Giới hạn tuổi thọ hoặc số lượng/dung lượng thông điệp nhằm tránh tích tụ không kiểm soát. |
| Dead-letter exchange (DLX) | Chuyển thông điệp không thể xử lý, bị từ chối không requeue hoặc hết hạn/đụng một số giới hạn sang luồng xử lý riêng khi được cấu hình. |
| Classic / quorum queue | Các kiểu queue với đặc tính lưu trữ và mức chịu lỗi khác nhau; quorum queue dùng cơ chế sao chép theo nhóm để hỗ trợ độ sẵn sàng cao. |

Hai chỉ số cần quan sát là **messages ready** (đang chờ được giao) và **messages unacknowledged** (đã giao, đang chờ ack). Ready tăng liên tục có thể báo consumer không theo kịp publisher. Unacknowledged cao có thể do xử lý lâu, consumer bị kẹt hoặc cấu hình prefetch chưa phù hợp.

Queue không đồng nghĩa với consumer: queue có thể vẫn tồn tại khi không có consumer nào; một queue cũng có thể phục vụ nhiều consumer cùng lúc. Việc queue được khai báo durable và thông điệp có cờ persistent cũng không thay thế yêu cầu bảo vệ toàn bộ chuỗi phát–nhận bằng confirm, acknowledgement và xử lý idempotent.

## 5. Consumer: nhận, xử lý và xác nhận

Consumer đăng ký nhận thông điệp từ **queue**, chẳng hạn qua `basic.consume` trong AMQP client hoặc `@RabbitListener` của Spring AMQP. Broker đẩy delivery tới consumer khi phù hợp với trạng thái hàng đợi, quyền truy cập và giới hạn tải.

### Một queue với nhiều consumer

Hai instance của dịch vụ Kho cùng nghe `orders.created.q` giúp **chia tải**. Khi một thông điệp được giao tới consumer A, RabbitMQ không đồng thời phát chính delivery ấy tới B như một bản sao độc lập. Việc chọn A hay B phụ thuộc vào trạng thái consumer, prefetch, thời gian xử lý và các điều kiện khác; không nên giả định luôn phân phối luân phiên 50/50.

Nếu **mỗi dịch vụ đều cần nhận mọi sự kiện**, hãy tạo **queue riêng cho từng dịch vụ**, rồi bind từng queue vào exchange. Nếu **nhiều instance chỉ cần chia nhau xử lý một tác vụ**, hãy để các instance cùng tiêu thụ **một queue**.

### Acknowledgement và redelivery

Khi bật **manual acknowledgement** ở mức AMQP, consumer phải phản hồi mỗi delivery; `deliveryTag` chỉ có ý nghĩa trong **channel** đã nhận delivery đó.

| Hành động | Khi dùng | Kết quả chính |
| --- | --- | --- |
| `basicAck(tag, false)` | Xử lý thành công. | Broker đánh dấu delivery hoàn tất, loại khỏi queue theo luồng xử lý thông thường. |
| `basicNack(tag, false, true)` | Muốn broker xếp lại để thử xử lý. | Có thể được giao lại; nếu lặp vô hạn sẽ tạo vòng lặp lỗi. |
| `basicNack(tag, false, false)` | Không muốn requeue delivery lỗi. | Chuyển sang DLX nếu cấu hình phù hợp; nếu không, thông điệp có thể bị loại bỏ. |
| `basicReject(tag, requeue)` | Từ chối một delivery. | Tương tự lựa chọn requeue/không requeue nhưng chỉ áp dụng cho một delivery. |

Trong Spring AMQP, chế độ listener **`AUTO`** nghĩa là *container tự gửi ack khi phương thức xử lý thành công*; khác với chế độ **`NONE`/broker auto-ack**, nơi broker xem delivery là đã xác nhận ngay khi gửi và không chờ xử lý nghiệp vụ. `MANUAL` yêu cầu ứng dụng tự ack/nack. Cần xem cả chính sách xử lý exception và requeue trong container khi quyết định hành vi lỗi.

Nếu consumer chết **sau khi thực hiện tác vụ nhưng trước khi ack**, broker có thể giao lại thông điệp. Vì vậy, thiết kế thông thường là **at-least-once**; consumer phải xử lý **idempotent** (ví dụ lưu `eventId` đã xử lý hoặc dùng ràng buộc duy nhất trong cơ sở dữ liệu) để tránh tác dụng phụ trùng lặp. Không nên coi nhận được ack từ consumer là bằng chứng rằng publisher đã có confirm, hoặc ngược lại: hai cơ chế bảo vệ **hai chặng khác nhau**.

**Prefetch** giới hạn số delivery chưa ack mà broker có thể cấp cho consumer. Chẳng hạn `prefetch=10` giúp hạn chế số thông điệp đang nằm chờ xử lý tại mỗi consumer, hỗ trợ cân bằng tải và tránh chiếm quá nhiều bộ nhớ. Đặt quá cao có thể khiến một consumer giữ nhiều thông điệp đang chờ; đặt quá thấp có thể giảm thông lượng nếu xử lý nhanh hoặc có độ trễ mạng.

## 6. Ví dụ Spring Boot + Spring AMQP: publish và consume

Ví dụ này gửi `orders.created` tới một **topic exchange** có tên `app.events`, định tuyến vào queue bền vững `orders.created.q` nhờ binding key `orders.created`, rồi một listener in nội dung. Mục đích là thấy rõ trách nhiệm của từng thành phần; xử lý nghiệp vụ thực tế cần thêm kiểm tra, lưu trạng thái và chính sách lỗi.

### 6.1. Chạy RabbitMQ cục bộ

Cần Docker và một dự án Spring Boot có dependency **Spring AMQP** (`spring-boot-starter-amqp`). Để thử nhanh với RabbitMQ có Management UI:

```bash
docker run -d --name rabbitmq-lab -p 127.0.0.1:5672:5672 -p 127.0.0.1:15672:15672 -e RABBITMQ_DEFAULT_USER=demo -e RABBITMQ_DEFAULT_PASS=demo-pass rabbitmq:4-management
```

Đây là tài khoản phục vụ **môi trường phát triển cục bộ**. Không sử dụng mật khẩu minh họa này trong môi trường thực tế. Giao diện Management UI tại `http://localhost:15672` có thể giúp quan sát exchange, binding, queue và số lượng thông điệp.

Thêm cấu hình kết nối vào `application.yml`:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: demo
    password: demo-pass
    listener:
      simple:
        prefetch: 10
```

### 6.2. Khai báo topology và gửi một thông điệp

Ví dụ Java dưới đây khai báo **một exchange**, **một queue**, **một binding**, một publisher chạy lúc ứng dụng khởi động và một consumer. Có thể đặt vào `RabbitDemoApplication.java` trong package minh họa sau khi thêm Spring Boot và Spring AMQP vào dự án.

```java
package demo.rabbitmq;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.stereotype.Component;

@SpringBootApplication
@EnableRabbit
public class RabbitDemoApplication {
    public static void main(String[] args) {
        SpringApplication.run(RabbitDemoApplication.class, args);
    }

    @Bean
    TopicExchange appEvents() {
        return new TopicExchange("app.events", true, false);
    }

    @Bean
    Queue orderCreatedQueue() {
        return new Queue("orders.created.q", true);
    }

    @Bean
    Binding orderCreatedBinding(TopicExchange appEvents, Queue orderCreatedQueue) {
        return BindingBuilder.bind(orderCreatedQueue)
                .to(appEvents)
                .with("orders.created");
    }

    @Bean
    ApplicationRunner sendDemoEvent(RabbitTemplate rabbitTemplate) {
        return args -> rabbitTemplate.convertAndSend(
                "app.events", "orders.created", "orderId=O-1001");
    }
}

@Component
class OrderCreatedConsumer {
    @RabbitListener(queues = "orders.created.q")
    public void handle(String payload) {
        System.out.println("Received order event: " + payload);
        // Thực tế: xác thực nội dung, xử lý idempotent và ghi dữ liệu.
    }
}
```

Khi chạy ứng dụng với broker đang hoạt động, Spring AMQP khai báo các bean topology trên broker rồi `ApplicationRunner` gửi một thông điệp. Listener nhận chuỗi `orderId=O-1001` từ queue và in ra màn hình. Spring listener dùng cơ chế `AUTO` acknowledgement theo mặc định: khi hàm `handle` trả về thành công, container thực hiện xác nhận. Khi thay mã in log bằng thao tác cơ sở dữ liệu hoặc gọi API, phải thiết kế rõ cách xử lý lỗi và khả năng nhận trùng.

Trong Management UI, vào **Exchanges** để tìm `app.events`, mở **Bindings** để thấy liên kết tới `orders.created.q`, rồi kiểm tra **Queues and Streams** để quan sát trạng thái queue. Thông điệp có thể được tiêu thụ rất nhanh, nên số *ready* có thể bằng 0 ngay sau khi ứng dụng chạy.

### 6.3. Khi cần chủ động ack/nack

Đối với nghiệp vụ cần kiểm soát thời điểm xác nhận, có thể dùng listener manual ack sau đây **thay cho** listener ở mục 6.2 (không để hai listener cùng đọc queue trong cùng ví dụ):

```java
@RabbitListener(queues = "orders.created.q", ackMode = "MANUAL")
public void handleManually(
        String payload,
        com.rabbitmq.client.Channel channel,
        @org.springframework.messaging.handler.annotation.Header(
                org.springframework.amqp.support.AmqpHeaders.DELIVERY_TAG) long tag)
        throws java.io.IOException {
    try {
        processIdempotently(payload); // Hàm nghiệp vụ do ứng dụng triển khai
    } catch (RuntimeException ex) {
        // Chỉ chọn requeue=false khi đã có chính sách DLX/lưu lỗi phù hợp.
        channel.basicNack(tag, false, false);
        return;
    }
    channel.basicAck(tag, false);
}
```

Đoạn này minh họa **vị trí đặt ack sau khi xử lý thành công**; `processIdempotently` là hàm cần tự triển khai. Khi cấu hình `requeue=false`, phải có cơ chế dead-letter hoặc lưu lỗi phù hợp, nếu không delivery bị từ chối có thể mất khỏi hệ thống. Không dùng `requeue=true` vô hạn cho lỗi không thể phục hồi; nên có giới hạn số lần thử, chiến lược trì hoãn và nơi kiểm tra thông điệp lỗi.

## 7. Phân tích ba tình huống định tuyến

**Tình huống A — Một sự kiện, nhiều dịch vụ nhận:** Publisher gửi `orders.created` vào topic exchange `app.events`. Queue của Kho bind `orders.created`; queue của Kiểm toán bind `orders.#`. Hai queue đều nhận sự kiện. Mỗi dịch vụ có thể chạy và retry độc lập, không buộc publisher gửi hai lần.

**Tình huống B — Tăng số worker xử lý đơn:** Dịch vụ Kho chạy ba instance cùng nghe `orders.created.q`. Mỗi delivery được giao cho một instance có thể nhận; số instance tăng không làm tăng số bản sao thông điệp trong queue. Nếu xử lý cần giữ thứ tự chặt chẽ, cần cân nhắc song song hóa, thứ tự delivery, requeue và thiết kế nghiệp vụ vì nhiều consumer không mặc nhiên bảo đảm thứ tự hoàn tất.

**Tình huống C — Gửi thành công nhưng không ai nhận:** Publisher publish vào exchange tồn tại với routing key `orders.deleted`, trong khi chỉ có binding `orders.created`. Nếu không có queue khớp, thông điệp có thể **không được định tuyến** và bị loại bỏ theo cấu hình. Publisher confirm chỉ cho biết broker đã xử lý publish ở phạm vi xác nhận của nó; **không chứng minh consumer đã xử lý thành công**. Muốn phát hiện thông điệp không định tuyến, có thể dùng cờ `mandatory` cùng return callback hoặc cấu hình alternate exchange; đồng thời kiểm tra lại binding và routing key.

| Triệu chứng | Kiểm tra đầu tiên | Hướng xử lý |
| --- | --- | --- |
| Exchange có publish nhưng queue không nhận | Tên exchange, loại exchange, routing key và binding key | Khai báo đúng binding; kiểm tra quy tắc `*`/`#` hoặc case-sensitive. |
| Queue có nhiều *ready* | Số consumer, thời gian xử lý, prefetch, tốc độ publish | Tối ưu công việc hoặc tăng consumer phù hợp; theo dõi tải. |
| *Unacknowledged* tăng lâu | Consumer bị kẹt, ack bị thiếu, tác vụ chạy lâu | Kiểm tra xử lý, timeout và cơ chế acknowledgement. |
| Cùng nghiệp vụ chạy hai lần | Redelivery sau lỗi/mất kết nối hoặc publish trùng | Dùng `eventId`, idempotency và cơ chế chống trùng tại tác vụ có tác dụng phụ. |
| Thông điệp lỗi liên tục trở lại | Nack/requeue không giới hạn | Giới hạn retry và chuyển thông điệp lỗi sang luồng dead-letter phù hợp. |

## 8. Nguyên tắc thiết kế cần ghi nhớ

1. **Exchange định tuyến, binding xác định quy tắc, queue đệm thông điệp, consumer thực thi nghiệp vụ.** Mỗi thành phần có một trách nhiệm riêng.
2. **Một queue cho một nhóm worker chia tải; nhiều queue cho nhiều nhóm xử lý độc lập.** Chọn mô hình theo yêu cầu nhận thông điệp của từng dịch vụ.
3. **Thiết kế routing key theo sự kiện nghiệp vụ**, rồi thay đổi binding để mở rộng người nhận mà không buộc sửa publisher.
4. **Bảo đảm độ tin cậy theo từng chặng:** queue durable/message persistence, publisher confirm, consumer ack, retry/DLX và xử lý idempotent giải quyết các vấn đề khác nhau; không cơ chế đơn lẻ nào tự tạo bảo đảm *exactly-once* cho tác dụng phụ nghiệp vụ.
5. **Quan sát và giới hạn tải:** theo dõi ready, unacknowledged, tốc độ vào/ra, prefetch, lỗi và dead-letter; chọn loại queue và chiến lược vận hành phù hợp khi hệ thống tăng quy mô.

Khi đã hiểu đường đi của thông điệp từ exchange qua binding đến queue và consumer, việc học publisher confirm, acknowledgement, retry, dead-letter, quorum queue và vận hành cụm sẽ có một mô hình nền tảng rõ ràng để phân tích độ tin cậy của hệ thống RabbitMQ.
