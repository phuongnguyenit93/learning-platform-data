# RabbitMQ là gì và vai trò trong tích hợp hệ thống

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích RabbitMQ là gì, vì sao hệ thống cần *message broker* và sự khác nhau giữa giao tiếp đồng bộ với bất đồng bộ.
- Mô tả đường đi của một thông điệp qua **publisher → exchange → binding → queue → consumer**.
- Nhận biết các bài toán RabbitMQ giải quyết tốt, các giới hạn của nó và những cơ chế tin cậy cần tính đến trước khi dùng trong sản phẩm thực tế.

## 1. Vấn đề tích hợp: một yêu cầu, nhiều hệ thống

Giả sử một ứng dụng thương mại điện tử có dịch vụ **Đơn hàng**, **Thanh toán**, **Thông báo** và **Phân tích**. Sau khi tạo đơn hàng, hệ thống cần thực hiện nhiều công việc: ghi nhận yêu cầu thanh toán, gửi thông báo và cập nhật số liệu phân tích.

Một cách triển khai là dịch vụ Đơn hàng gọi HTTP trực tiếp đến từng dịch vụ khác:

```text
Order Service
  ├─ HTTP → Payment Service
  ├─ HTTP → Notification Service
  └─ HTTP → Analytics Service
```

Cách gọi trực tiếp phù hợp khi cần kết quả ngay, nhưng xuất hiện nhiều phụ thuộc: nếu một dịch vụ phản hồi chậm, yêu cầu tạo đơn có thể chậm theo; nếu dịch vụ nhận tạm thời ngừng hoạt động, phía gọi phải quyết định chờ, thử lại hay bỏ qua; và khi thêm một dịch vụ mới, dịch vụ Đơn hàng thường phải thay đổi mã nguồn để gọi thêm một địa chỉ.

Với những tác vụ **không cần hoàn thành trong cùng một lần trả lời HTTP**, ta có thể gửi thông điệp đến một hệ thống trung gian. Phía tạo đơn công bố sự kiện `order.created`; các dịch vụ quan tâm xử lý sự kiện theo tốc độ và vòng đời riêng.

Đó là bối cảnh RabbitMQ phát huy tác dụng: **tách thời điểm gửi khỏi thời điểm xử lý**, đồng thời cho phép tổ chức việc phân phối thông điệp giữa nhiều hệ thống.

> **Lưu ý:** Bất đồng bộ không có nghĩa là tác vụ đã hoàn thành ngay khi phía gửi thành công. API có thể trả về “đã tiếp nhận” hoặc “đơn hàng đã được tạo”, nhưng trạng thái thanh toán/thông báo cần được theo dõi riêng.

## 2. RabbitMQ là gì?

**RabbitMQ** là một *message broker* (máy chủ trung gian nhận, định tuyến và phân phối thông điệp). Ứng dụng gửi thông điệp vào RabbitMQ; RabbitMQ dựa trên cấu hình định tuyến để đưa thông điệp đến các hàng đợi; ứng dụng nhận đọc thông điệp và xử lý.

RabbitMQ thường được sử dụng với **AMQP 0-9-1**, một giao thức nhắn tin định nghĩa các thao tác như công bố thông điệp, khai báo exchange/queue, tạo binding và xác nhận xử lý. Ứng dụng Java có thể dùng RabbitMQ Java Client; ứng dụng Spring Boot thường dùng **Spring AMQP** để cấu hình topology và gửi/nhận qua `RabbitTemplate`, `@RabbitListener`.

RabbitMQ không phải cơ sở dữ liệu nghiệp vụ và cũng không tự thực hiện logic thanh toán hay gửi email. Nó chịu trách nhiệm **tiếp nhận, định tuyến, lưu hàng đợi khi được cấu hình phù hợp, và chuyển thông điệp đến consumer**. Chính ứng dụng phải quyết định dữ liệu cần gửi, khi nào xem là xử lý thành công và cách ứng phó với lỗi.

### Giao tiếp đồng bộ và bất đồng bộ

| Khía cạnh | Gọi đồng bộ trực tiếp, ví dụ HTTP | Gửi thông điệp qua RabbitMQ |
|---|---|---|
| Luồng xử lý | Phía gọi thường đợi phản hồi từ phía nhận | Publisher gửi thông điệp; consumer xử lý sau |
| Phụ thuộc thời gian | Hai bên thường phải sẵn sàng cùng lúc | Consumer có thể xử lý khi có năng lực, nếu thông điệp được giữ trong queue |
| Kết quả tức thời | Dễ nhận kết quả nghiệp vụ ngay trong lời gọi | Cần cơ chế khác để nhận/truy vấn kết quả cuối cùng |
| Khi tải tăng | Phía nhận có thể bị dồn nhiều lời gọi | Queue giúp đệm công việc trong giới hạn tài nguyên và cấu hình |
| Xử lý lỗi | Timeout, retry ở phía gọi | Xác nhận, phát lại, retry, dead-letter ở luồng thông điệp |
| Điểm đánh đổi | Phụ thuộc và độ trễ giữa dịch vụ | Vận hành broker, quan sát luồng xử lý, xử lý trùng lặp và nhất quán cuối cùng |

Không có lựa chọn nào luôn tốt hơn. Một truy vấn “giá vận chuyển hiện tại là bao nhiêu?” có thể thích hợp với HTTP đồng bộ. Một yêu cầu “gửi email xác nhận sau khi đặt hàng” thường thích hợp với công việc bất đồng bộ.

## 3. Những thành phần chính trong RabbitMQ

| Thành phần | Vai trò | Điều cần nhớ |
|---|---|---|
| **Publisher / Producer** | Ứng dụng phát thông điệp đến một exchange, kèm routing key và các thuộc tính | Gửi thành công ở phía ứng dụng không tự động đồng nghĩa consumer đã xử lý |
| **Exchange** | Nhận thông điệp từ publisher và quyết định định tuyến đến queue nào | Exchange không phải nơi lưu trữ công việc dài hạn |
| **Queue** | Giữ thông điệp chờ được consumer nhận, tùy cấu hình và trạng thái broker | Queue là ranh giới giữa tốc độ gửi và tốc độ xử lý |
| **Binding** | Quy tắc nối exchange với queue, có thể kèm binding key/điều kiện | Thay đổi binding sẽ thay đổi nơi nhận thông điệp |
| **Routing key** | Chuỗi publisher gửi cùng thông điệp để exchange xét định tuyến | Ý nghĩa phụ thuộc loại exchange |
| **Consumer** | Ứng dụng đọc thông điệp và chạy logic nghiệp vụ | Nhiều consumer trên **cùng một queue** thường chia nhau thông điệp |
| **Connection / Channel** | Kết nối TCP và kênh AMQP để ứng dụng giao tiếp với RabbitMQ | Một connection thường có thể mang nhiều channel |
| **Virtual host (vhost)** | Không gian logic để cô lập exchange, queue, quyền truy cập | Cùng tên queue ở hai vhost là hai tài nguyên khác nhau |

### Bốn kiểu exchange phổ biến

- **Direct:** định tuyến khi routing key khớp binding key, phù hợp các nhánh định tuyến theo tên chính xác như `payment.requested`.
- **Topic:** định tuyến theo mẫu từ khóa, với `*` khớp một phân đoạn và `#` khớp không hoặc nhiều phân đoạn, ví dụ `order.*` và `order.#`.
- **Fanout:** phát đến mọi queue được binding với exchange, không xét routing key.
- **Headers:** định tuyến bằng cách đối chiếu các header của thông điệp với điều kiện binding.

Ngoài ra có **default exchange** (exchange mặc định, tên rỗng), cho phép gửi trực tiếp đến queue theo tên queue làm routing key. Đây là cơ chế tiện lợi, nhưng không thay thế việc thiết kế topology phù hợp cho bài toán tích hợp nhiều hệ thống.

## 4. Đường đi của một thông điệp

Ví dụ, dịch vụ Đơn hàng công bố sự kiện `order.created` lên **topic exchange** `orders.events`. Hai queue độc lập nhận sự kiện để làm hai nhiệm vụ khác nhau:

```mermaid
flowchart LR
    P[Order Service<br/>Publisher] -->|routing key: order.created| E{{Topic exchange<br/>orders.events}}
    E -->|binding: order.created| Q1[(billing.order-created)]
    E -->|binding: order.*| Q2[(notification.order-events)]
    Q1 --> C1[Billing Consumer]
    Q2 --> C2[Notification Consumer]
```

Luồng diễn ra theo thứ tự:

1. **Publisher** tạo thông điệp có nội dung, ví dụ `orderId`, và gọi thao tác publish đến `orders.events` với routing key `order.created`.
2. **Exchange** so khớp routing key với các binding. Vì cả `order.created` và `order.*` đều khớp, RabbitMQ định tuyến thông điệp vào **hai queue**.
3. **Queue** giữ thông điệp cho đến khi thông điệp được chuyển cho consumer và hoàn tất theo cơ chế xác nhận đã cấu hình.
4. **Billing Consumer** xử lý nghiệp vụ của mình; **Notification Consumer** gửi thông báo theo luồng riêng.
5. Khi ứng dụng dùng **manual acknowledgement**, consumer phát `ack` sau khi xử lý thành công. Nếu không xác nhận và connection/channel bị đóng, thông điệp chưa ack thường có thể được phân phối lại, tùy trạng thái queue và cấu hình.

Hai điểm dễ nhầm:

**Một queue, nhiều consumer:** Các consumer cạnh tranh nhận thông điệp từ cùng queue để chia tải. Một thông điệp thông thường chỉ được giao cho **một consumer tại một thời điểm**; nếu xử lý lỗi, nó có thể được phân phối lại. Cơ chế này phù hợp với *work queue*.

**Nhiều queue, nhiều nhóm nghiệp vụ:** Nếu cả Billing và Notification đều phải nhận sự kiện `order.created`, mỗi nhóm cần **queue riêng** với binding phù hợp. Đặt hai nhóm consumer đọc chung một queue sẽ khiến thông điệp được chia cho hai nhóm thay vì mỗi nhóm đều nhận.

**Thông điệp không được định tuyến:** Nếu exchange không tìm thấy queue phù hợp, thông điệp có thể bị loại bỏ theo hành vi publish mặc định. Publisher cần thiết kế cách phát hiện tình huống này, chẳng hạn publish với cờ `mandatory` và xử lý thông báo trả về (`basic.return`), hoặc cấu hình alternate exchange khi phù hợp. *Publisher confirm* tự nó không chứng minh thông điệp đã được đưa vào queue mong muốn.

## 5. RabbitMQ giúp giải quyết những bài toán tích hợp nào?

### 5.1. Tách phụ thuộc giữa các dịch vụ

Publisher không cần biết địa chỉ mạng hay số lượng instance của từng consumer. Nó chỉ biết exchange, routing key và định dạng thông điệp mà hai bên đã thống nhất. Dịch vụ mới có thể tạo queue/binding để nhận sự kiện có sẵn mà không bắt publisher gọi trực tiếp đến dịch vụ mới.

Sự tách rời này là **tách ở tầng giao tiếp**; các bên vẫn phụ thuộc vào *hợp đồng thông điệp* như tên sự kiện, schema, phiên bản, ID và ý nghĩa nghiệp vụ. Đổi cấu trúc dữ liệu tùy tiện vẫn có thể làm hỏng consumer.

### 5.2. Xử lý công việc nền và chia tải

Một ứng dụng tạo yêu cầu xử lý ảnh, lập báo cáo hoặc gửi email có thể đưa công việc vào queue. Nhiều worker cùng tiêu thụ queue để tăng năng lực xử lý. Khi tải tăng đột biến, queue đệm công việc trong một khoảng thời gian, giúp phía gửi không phải đồng bộ chờ công việc hoàn tất.

Tuy nhiên, **queue không phải bộ đệm vô hạn**. Khi tốc độ gửi liên tục cao hơn tốc độ xử lý, hàng đợi sẽ phình to, tăng độ trễ và tiêu thụ RAM/đĩa. Cần theo dõi backlog, giới hạn số thông điệp chưa ack (*prefetch*), mức đồng thời, giới hạn queue và cơ chế điều tiết tải.

### 5.3. Phân phối sự kiện cho nhiều hệ thống

Cùng sự kiện `order.created` có thể phục vụ kế toán, thông báo và phân tích. Mỗi hệ thống có queue độc lập nên có thể phát triển, triển khai hoặc tạm ngừng tiêu thụ mà không nhất thiết dừng các hệ thống còn lại. Sự kiện mang ý nghĩa “đã xảy ra việc gì”, khác với lệnh có mục đích yêu cầu một đơn vị cụ thể thực hiện công việc.

Ví dụ:

- **Event:** `order.created` — đơn hàng đã được tạo.
- **Command:** `invoice.issue` — yêu cầu dịch vụ lập hóa đơn.

Việc chọn tên và định nghĩa event/command phải rõ ràng để tránh người nhận hiểu nhầm liệu họ cần thực hiện một hành động hay chỉ cập nhật trạng thái từ sự kiện.

### 5.4. Cô lập lỗi tạm thời

Nếu consumer ngừng hoạt động, thông điệp **có thể** tiếp tục nằm trong queue để xử lý khi consumer hoạt động lại. Muốn có khả năng này sau những sự cố cụ thể, cần cấu hình queue, cách lưu thông điệp và cơ chế xác nhận phù hợp; không thể suy luận độ bền chỉ từ việc đã dùng RabbitMQ.

Đối với thông điệp lỗi liên tục, cần chiến lược retry có giới hạn, thời gian chờ hợp lý và **dead-letter exchange/queue (DLX/DLQ)** để lưu thông điệp cần điều tra. Gửi lại tức thời vô hạn có thể gây vòng lặp lỗi, lãng phí tài nguyên và chặn thông điệp khác.

## 6. Ví dụ nhỏ với Spring AMQP

Ví dụ sau minh họa cách tạo topology và gửi/nhận sự kiện đơn hàng trong Spring Boot khi đã thêm thư viện **Spring AMQP** (`spring-boot-starter-amqp`) và cấu hình kết nối RabbitMQ. Để ngắn gọn, payload chỉ là một `orderId` dạng chuỗi.

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.stereotype.Component;

@Configuration
class OrderMessagingConfig {
    static final String EXCHANGE = "orders.events";
    static final String QUEUE = "billing.order-created";

    @Bean
    TopicExchange ordersExchange() {
        return new TopicExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue billingQueue() {
        return new Queue(QUEUE, true);
    }

    @Bean
    Binding billingBinding(Queue billingQueue, TopicExchange ordersExchange) {
        return BindingBuilder.bind(billingQueue)
                .to(ordersExchange).with("order.created");
    }
}

@Component
class OrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    void publishOrderCreated(String orderId) {
        rabbitTemplate.convertAndSend(
                OrderMessagingConfig.EXCHANGE, "order.created", orderId);
    }
}

@Component
class BillingConsumer {
    @RabbitListener(queues = OrderMessagingConfig.QUEUE)
    public void handleOrderCreated(String orderId) {
        // Thực hiện nghiệp vụ với orderId; cần chống xử lý trùng.
        System.out.println("Đã nhận đơn hàng: " + orderId);
    }
}
```

Trong ví dụ, `TopicExchange`, `Queue` và `Binding` xác định **đường đi** của thông điệp; `RabbitTemplate` công bố thông điệp; `@RabbitListener` đăng ký một consumer. Queue và exchange được khai báo `durable`, nhưng chỉ vậy **chưa đủ** để khẳng định không mất dữ liệu. Ví dụ cũng chưa bao gồm publisher confirm, xử lý thông điệp không định tuyến, cấu hình consumer acknowledgement, retry, DLQ hay giao dịch nghiệp vụ.

Khi làm sản phẩm thực tế, payload nên có `eventId`, `orderId`, `eventType`, `schemaVersion`, `occurredAt` và dữ liệu cần thiết cho consumer. Nếu sự kiện phải được phát đúng theo thay đổi trong cơ sở dữ liệu của Order Service, nên cân nhắc **transactional outbox** để giảm rủi ro cơ sở dữ liệu đã commit nhưng sự kiện chưa được gửi.

## 7. Hiểu đúng về độ tin cậy

RabbitMQ cung cấp nhiều cơ chế, nhưng **không có một tùy chọn đơn lẻ nào bảo đảm toàn bộ luồng nghiệp vụ “chính xác một lần”**. Hãy tách bốn câu hỏi:

| Câu hỏi | Cơ chế liên quan | Giới hạn cần hiểu |
|---|---|---|
| Publisher biết broker đã nhận/xử lý publish chưa? | **Publisher confirms** | Confirm không đồng nghĩa consumer đã xử lý xong, cũng không tự xác minh đúng queue nghiệp vụ |
| Thông điệp có đến đúng queue không? | Exchange, binding, routing key; `mandatory`/return hoặc alternate exchange | Sai routing vẫn có thể khiến thông điệp không đến nơi mong muốn |
| Consumer đã xử lý thành công chưa? | **Consumer acknowledgements**; ack sau khi xử lý thành công | Consumer có thể chết sau khi thực hiện tác vụ nhưng trước ack, dẫn đến phát lại |
| Thông điệp chịu được sự cố broker thế nào? | Durable topology, persistent message, chính sách lưu trữ; **quorum queue** khi cần | Độ bền tùy cấu hình và loại sự cố; vẫn phải thử nghiệm kịch bản khôi phục |

### Vì sao phải xử lý trùng lặp?

Giả sử consumer ghi nhận giao dịch thành công rồi mất kết nối ngay trước khi gửi `ack`. RabbitMQ chưa nhận được xác nhận, nên thông điệp có thể được gửi lại. Nếu consumer cứ cộng tiền hoặc phát hành hóa đơn mỗi lần nhận, kết quả nghiệp vụ sẽ sai.

Vì vậy, khi thiết kế luồng kiểu **at-least-once**, consumer nên có tính *idempotent*: xử lý lại cùng `eventId` hoặc `orderId` không tạo thêm tác dụng phụ không mong muốn. Một cách phổ biến là lưu ID sự kiện đã xử lý kèm thay đổi nghiệp vụ trong cùng giao dịch cơ sở dữ liệu, có ràng buộc duy nhất để chống xử lý đúp.

### Khi consumer xử lý thất bại

Consumer phải quyết định lỗi là **tạm thời** (ví dụ API ngoài timeout) hay **khó khắc phục bằng retry** (ví dụ payload sai schema). Có thể retry sau một khoảng chờ và giới hạn số lần; sau ngưỡng đó, chuyển đến DLQ để điều tra hoặc khôi phục có kiểm soát. Tránh requeue ngay và lặp mãi khi lỗi không thể tự hết.

Ở mức vận hành, cần theo dõi số thông điệp đang chờ, số thông điệp đã gửi nhưng chưa ack, tốc độ publish/deliver/ack, số lần retry, lượng dead-letter và thời gian xử lý. Các chỉ số này phản ánh tình trạng hệ thống tốt hơn việc chỉ kiểm tra broker “đang chạy”.

## 8. Khi nào nên và không nên chọn RabbitMQ?

**RabbitMQ phù hợp** khi cần phân phối tác vụ nền, điều phối công việc bằng queue, định tuyến theo routing key, fanout sự kiện đến nhiều dịch vụ, hoặc tách hệ thống gửi khỏi thời điểm hệ thống nhận sẵn sàng. RabbitMQ cũng phù hợp khi ứng dụng Java/Spring cần thư viện nhắn tin và các cơ chế xác nhận, retry, dead-letter được quản lý rõ ràng.

**Cân nhắc giải pháp khác hoặc kết hợp** nếu:

- Cần câu trả lời tức thời trong cùng một lời gọi: HTTP/gRPC đồng bộ thường dễ diễn đạt hơn.
- Cần lưu và phát lại lịch sử sự kiện lâu dài, cho phép nhiều nhóm tiêu thụ đọc lại theo vị trí độc lập: nên đánh giá một nền tảng *event streaming*/event log, chẳng hạn Kafka, theo đúng yêu cầu lưu giữ và replay. RabbitMQ cũng có **Streams**, nhưng mô hình tiêu thụ và vận hành khác với queue truyền thống.
- Cần tìm kiếm, truy vấn hoặc cập nhật trạng thái nghiệp vụ theo điều kiện: dùng cơ sở dữ liệu phù hợp; RabbitMQ không thay thế lớp lưu trữ này.
- Tác vụ phải hoàn thành ngay để xác nhận giao dịch cho người dùng: cần thiết kế rõ bước nào đồng bộ, bước nào bất đồng bộ, và cách báo trạng thái hoàn tất.

Một hệ thống thực tế có thể kết hợp HTTP cho truy vấn/những lệnh cần đáp ứng ngay, RabbitMQ cho công việc nền và sự kiện tích hợp, cơ sở dữ liệu cho trạng thái nghiệp vụ.

## 9. Checklist thiết kế ban đầu

Trước khi tạo exchange và queue, hãy trả lời:

1. **Thông điệp là event hay command?** Ai được phép phát, ai có trách nhiệm xử lý?
2. **Mỗi nhóm nghiệp vụ có cần nhận một bản sao?** Nếu có, tạo queue và binding riêng cho từng nhóm.
3. **Schema nào được cam kết?** Đặt tên rõ, có ID ổn định, phiên bản và chính sách tương thích ngược.
4. **Nếu publish, route hoặc consume thất bại thì sao?** Xác định publisher confirm, kiểm tra unroutable, acknowledgement, retry và DLQ.
5. **Nếu consumer nhận trùng thì sao?** Chỉ ra khóa chống trùng và nơi lưu trạng thái đã xử lý.
6. **Nếu tải tăng đột biến thì sao?** Quy định prefetch, concurrency, khả năng mở rộng consumer, giới hạn queue và cảnh báo backlog.
7. **Nếu broker gặp sự cố thì sao?** Chọn cấu hình durability/queue phù hợp, chính sách phục hồi, kiểm thử lỗi và sao lưu cần thiết.
8. **Ai được gửi hoặc đọc?** Thiết lập vhost, tài khoản/quyền truy cập và TLS khi phù hợp môi trường triển khai.

## 10. Tổng kết

RabbitMQ là một **message broker** giúp các thành phần hệ thống trao đổi thông điệp bất đồng bộ bằng mô hình **publisher → exchange → binding → queue → consumer**. Giá trị chính của nó nằm ở việc tách phụ thuộc thời gian, phân phối công việc và định tuyến thông điệp tới đúng nhóm xử lý.

Để dùng RabbitMQ đáng tin cậy, thiết kế phải bao gồm cả **hợp đồng dữ liệu**, **xác nhận publish/consume**, **chống xử lý trùng**, **retry/dead-letter**, **giới hạn tải** và **vận hành**. Các phần tiếp theo về exchange, queue, binding, Java/Spring AMQP, publisher confirm, consumer acknowledgement và quorum queue sẽ đi sâu vào từng cơ chế này.
