# RabbitMQ, Kafka và ActiveMQ: ranh giới lựa chọn công nghệ

Trong một hệ thống tích hợp, cả RabbitMQ, Apache Kafka và Apache ActiveMQ đều có thể giúp các thành phần trao đổi thông điệp mà không phải gọi trực tiếp nhau tại cùng một thời điểm. Tuy nhiên, **chúng giải quyết những bài toán ưu tiên khác nhau**. Chọn sai thường không lộ ra ở màn hình gửi/nhận thông điệp đầu tiên, mà xuất hiện khi cần phát lại dữ liệu, xử lý hàng triệu sự kiện, kiểm soát công việc lỗi hoặc tích hợp một ứng dụng Java đang dùng JMS.

Bài này đặt RabbitMQ vào đúng bối cảnh của một hệ thống nhắn tin bất đồng bộ: exchange, queue, binding, routing, publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành. Sau đó đối chiếu với Kafka và ActiveMQ để xác định ranh giới lựa chọn theo **ngữ nghĩa nghiệp vụ, cách tiêu thụ dữ liệu và yêu cầu vận hành**.

Sau khi học, bạn có thể:

- Phân biệt mô hình **hàng đợi công việc**, **nhật ký sự kiện có thể đọc lại** và **nhắn tin theo JMS**.
- Giải thích khác nhau giữa acknowledgement của RabbitMQ/JMS và offset của Kafka.
- Nhận diện những tình huống cần routing linh hoạt, retry/dead-letter, replay, nhiều nhóm consumer độc lập hoặc tích hợp ứng dụng Java hiện hữu.
- Đề xuất một phương án có điều kiện, kèm kiểm chứng về độ bền, thứ tự, tải và chi phí vận hành.

## 1. Ba sản phẩm nhìn từ cách ứng dụng sử dụng thông điệp

### 1.1. RabbitMQ: phân phối thông điệp đến hàng đợi phù hợp

Với mô hình RabbitMQ truyền thống, publisher gửi thông điệp đến **exchange**. Exchange dùng **binding** và **routing key** để định tuyến thông điệp vào một hoặc nhiều **queue**. Consumer lấy thông điệp từ queue và gửi **ack** sau khi xử lý thành công. Một thông điệp đã được ack sẽ không còn là công việc đang chờ trong queue đó.

~~~mermaid
flowchart LR
    P[Publisher] -->|routing key| E[Exchange]
    E -->|binding A| QA[Queue thanh toán]
    E -->|binding B| QB[Queue thông báo]
    QA --> C1[Consumer thanh toán]
    QB --> C2[Consumer thông báo]
    C1 -->|ack sau xử lý| QA
    C2 -->|ack sau xử lý| QB
~~~

Một exchange có thể phát một sự kiện ra nhiều queue, mỗi queue sở hữu vòng đời xử lý và acknowledgement riêng. Trong **cùng một queue**, các consumer thường chia nhau công việc: không mặc định mỗi consumer đều nhận một bản sao.

Các loại exchange thường gặp:

| Exchange | Nguyên tắc định tuyến | Ví dụ |
|---|---|---|
| Direct | Routing key khớp chính xác với binding key | Đưa lệnh thanh toán vào queue xử lý thanh toán |
| Topic | So khớp mẫu routing key, thường dùng dấu * và # | Định tuyến các sự kiện theo miền nghiệp vụ |
| Fanout | Gửi đến tất cả queue đã bind, không phụ thuộc routing key | Phát thông báo cấu hình đến nhiều dịch vụ |
| Headers | Định tuyến theo header của thông điệp | Trường hợp tích hợp có quy tắc dựa trên metadata |

RabbitMQ đặc biệt phù hợp khi ứng dụng cần **đẩy công việc đến đúng nơi, kiểm soát số lượng công việc đang xử lý**, xác nhận từng lần giao, xử lý lỗi và điều tiết tốc độ consumer. Queue có thể là classic hoặc quorum; **quorum queue** bổ sung cơ chế sao chép và đồng thuận để tăng khả năng chịu lỗi, đổi lại tốn tài nguyên hơn. RabbitMQ còn có **Streams**, cho phép giữ dữ liệu và đọc lại: vì vậy mô tả “RabbitMQ không bao giờ replay được” là sai. Khi so sánh với Kafka trong bài này, “RabbitMQ queue” chủ yếu chỉ mô hình classic/quorum queue phổ biến.

### 1.2. Kafka: lưu dòng sự kiện và để consumer tự quản lý vị trí đọc

Kafka lưu record trong các **topic** gồm nhiều **partition**. Mỗi record có offset trong partition; các record được giữ theo chính sách lưu trữ (theo thời gian, dung lượng hoặc compaction), **không bị xóa chỉ vì một consumer đã đọc xong**. Mỗi consumer group theo dõi vị trí xử lý của riêng mình.

~~~mermaid
flowchart LR
    P[Producer] --> T[Topic order-events]
    T --> P0[Partition 0 - offset]
    T --> P1[Partition 1 - offset]
    P0 --> G1[Nhóm xử lý thống kê]
    P1 --> G1
    P0 --> G2[Nhóm xây dựng tìm kiếm]
    P1 --> G2
    P0 --> G3[Nhóm kiểm toán]
    P1 --> G3
~~~

Ví dụ, một nhóm cập nhật chỉ mục tìm kiếm và một nhóm lập báo cáo có thể đọc cùng record, ở tốc độ và offset khác nhau. Khi logic tính toán thay đổi, nhóm xử lý có thể đọc lại record **nếu record vẫn còn trong khoảng retention**. Kafka thường phù hợp với **event streaming, CDC, phân tích dữ liệu, đồng bộ nhiều hệ thống và pipeline cần đọc lại lịch sử**.

Việc phát lại, quản lý partition, consumer group và độ trễ khi tồn đọng dữ liệu phải được thiết kế chủ động. Kafka không tự biến mọi lệnh nghiệp vụ thành hàng đợi có retry/dead-letter đúng nhu cầu; ứng dụng thường phải phối hợp retry topic, dead-letter topic, cơ chế commit offset và xử lý idempotent.

### 1.3. ActiveMQ: nhắn tin doanh nghiệp, đặc biệt trong hệ sinh thái JMS

Tên **ActiveMQ** dễ gây nhầm lẫn vì có hai dòng broker:

- **ActiveMQ Classic**: broker lâu đời, thường gặp ở ứng dụng Java/JMS đang vận hành.
- **ActiveMQ Artemis**: broker có kiến trúc khác, thường được xem xét cho hệ thống mới cần nhắn tin doanh nghiệp, nhiều giao thức và JMS.

**JMS (Java Message Service; chuẩn API hiện được phát triển dưới tên Jakarta Messaging)** là *API/chuẩn lập trình phía Java*, không đồng nghĩa một giao thức truyền trên mạng và cũng không phải tên riêng của ActiveMQ. Với JMS, ứng dụng làm việc với các khái niệm **Queue** (mô hình point-to-point) và **Topic** (mô hình publish/subscribe), connection factory, session, producer và consumer. Tùy broker, phiên bản và cấu hình, JMS còn hỗ trợ acknowledgement, durable subscription, transaction và message selector.

~~~mermaid
flowchart LR
    APP[Ứng dụng Java dùng JMS API] --> B[ActiveMQ Classic hoặc Artemis]
    B --> Q[JMS Queue - chia việc]
    B --> T[JMS Topic - phát tới subscriber]
    Q --> W[Worker]
    T --> S1[Subscriber A]
    T --> S2[Subscriber B]
~~~

ActiveMQ có giá trị khi phải **tương thích hợp đồng tích hợp JMS hiện có**, message selector, transaction/session hoặc hạ tầng tích hợp doanh nghiệp. Artemis cũng có các giao thức và API ngoài JMS; vì vậy không nên coi ActiveMQ chỉ là “JMS và không có gì khác”.

## 2. So sánh theo những tiêu chí ảnh hưởng trực tiếp đến thiết kế

| Tiêu chí | RabbitMQ với queue truyền thống | Apache Kafka | ActiveMQ Classic / Artemis |
|---|---|---|---|
| Trừu tượng chính | Exchange → binding → queue → consumer | Topic → partition → record/offset → consumer group | Destination, queue/topic, session/consumer; hỗ trợ JMS tùy sản phẩm |
| Định tuyến | Mạnh và linh hoạt qua exchange, routing key, header | Producer chọn topic/partition; lọc và phân luồng thường do ứng dụng/stream processor đảm nhiệm | Queue/topic, selector và quy tắc định tuyến của broker |
| Sau khi xử lý thành công | Ack hoàn thành việc giao ở queue tương ứng | Record vẫn ở log đến khi hết retention hoặc bị compaction | Acknowledgement/transaction hoàn tất delivery theo mô hình destination |
| Đọc lại lịch sử | Không phải mặc định của classic/quorum queue sau khi đã ack; Streams là ngoại lệ đáng chú ý | Cốt lõi của mô hình, trong phạm vi record còn được lưu | Thông thường là mô hình messaging; replay lịch sử dài hạn tùy tính năng/cấu hình, không phải giả định mặc định |
| Nhiều nhóm nhận cùng dữ liệu | Bind nhiều queue vào exchange, mỗi queue xử lý độc lập | Nhiều consumer group đọc cùng topic độc lập | Topic và durable subscription tùy trường hợp |
| Thứ tự | Có thể giữ thứ tự theo queue trong điều kiện phù hợp; nhiều consumer và redelivery có thể làm thay đổi thứ tự xử lý | Bảo đảm thứ tự record trong **một partition**, không có thứ tự toàn topic nếu nhiều partition | Phụ thuộc destination, cách phân phối, consumer và tính năng message grouping |
| Retry, dead-letter | Cơ chế nack/reject, requeue, DLX/DLQ, TTL hoặc các cơ chế trì hoãn phù hợp | Thường thiết kế bằng retry topic/DLT và logic consumer; không tương đương nack của queue | Có chính sách redelivery và dead-letter của broker, tùy sản phẩm/cấu hình |
| Mở rộng xử lý | Scale consumer, queue và workload; một queue nóng vẫn có giới hạn | Scale theo partition và consumer group; mỗi partition giới hạn mức song song trong một group | Scale destination/consumer và cấu hình broker; cần đo theo tải thật |
| Java/Spring | RabbitMQ Java Client, Spring AMQP | Kafka Clients, Spring for Apache Kafka | Jakarta JMS, Spring JMS, driver/provider phù hợp |
| Bài toán thường gặp | Job queue, command, routing, workflow bất đồng bộ | Event streaming, CDC, pipeline dữ liệu, replay nhiều nhóm | Tích hợp doanh nghiệp, ứng dụng Java/JMS hiện hữu, queue/topic truyền thống |

**Không có kết luận “công nghệ X luôn nhanh hơn Y”.** Kết quả phụ thuộc kích thước thông điệp, disk, xác nhận ghi, số bản sao, số partition/queue, số consumer, kiểu retry, tải đỉnh và mục tiêu độ trễ. Benchmark của dự án phải mô phỏng các điều kiện này.

### 2.1. Ba chữ “topic” không có nghĩa giống nhau

- **RabbitMQ topic exchange** là *bộ định tuyến*. Nó chọn queue đích theo mẫu routing key; bản thân exchange không phải log lưu trữ sự kiện.
- **Kafka topic** là *luồng record được lưu* và chia partition. Việc consumer đã đọc không tự xóa record.
- **JMS Topic** là *điểm đến publish/subscribe* theo API JMS. Khả năng giữ thông điệp cho subscriber offline phụ thuộc kiểu subscription và broker.

Đây là một trong những nguồn gây sai kiến trúc phổ biến nhất khi chuyển mã từ RabbitMQ/JMS sang Kafka.

### 2.2. Acknowledgement và offset đều quan trọng nhưng trả lời hai câu hỏi khác nhau

Với RabbitMQ, một consumer ack nghĩa là broker có thể xem lần giao thông điệp đó đã hoàn thành trên queue. Nếu consumer chết trước ack, thông điệp chưa được ack có thể được giao lại. Nếu ứng dụng đã ghi DB rồi chết trước ack, lần giao lại có thể tạo **xử lý lặp**.

Với Kafka, consumer có thể xử lý record rồi commit offset để nhóm biết vị trí tiếp tục đọc. Record vẫn được giữ theo retention; commit sai thời điểm có thể gây **mất xử lý logic** hoặc **xử lý lặp**. Ví dụ, commit trước khi ghi DB thành công có thể khiến hệ thống bỏ qua công việc chưa hoàn tất.

Với JMS, acknowledge và transaction phụ thuộc chế độ session/consumer và provider; giao dịch JMS không mặc nhiên bao phủ việc ghi một cơ sở dữ liệu hay gọi API ngoài.

**Nguyên tắc chung:** coi khả năng giao ít nhất một lần (*at-least-once*) là tình huống thực tế cần chuẩn bị; dùng **idempotency key**, ràng buộc duy nhất trong DB hoặc mô hình inbox/outbox để tránh tạo hiệu ứng nghiệp vụ hai lần.

## 3. Chọn theo yêu cầu nghiệp vụ, không chọn theo tên sản phẩm

### Ranh giới A — Đang chuyển giao công việc hay đang giữ lịch sử sự kiện?

Hãy xét hai thông điệp:

1. **ProcessPayment(orderId)**: “Hãy thực hiện hành động này đúng quy trình”. Hệ thống cần giới hạn số thanh toán đồng thời, xử lý retry có kiểm soát và đưa lỗi nghiệp vụ vào nơi điều tra. Một RabbitMQ queue cùng cơ chế ack, prefetch, DLQ thường khớp mô hình này.
2. **OrderCreated(orderId, timestamp, ...)**: “Một sự kiện đã xảy ra”. Các nhóm báo cáo, tìm kiếm và phát hiện gian lận cần tiêu thụ độc lập; có nhóm muốn chạy lại tính toán trên dữ liệu cũ. Kafka thường khớp mô hình này nếu có chính sách retention đáp ứng khoảng thời gian cần đọc lại.

Tên sự kiện không tự quyết định broker: **OrderCreated** cũng có thể được RabbitMQ fanout tới nhiều queue khi không cần đọc lại lịch sử; **ProcessPayment** cũng có thể được mô hình hóa trên Kafka nếu đội ngũ chủ động xây tầng điều phối và đảm bảo xử lý. Phải xác định *ngữ nghĩa cần bảo toàn* trước.

### Ranh giới B — Có cần routing phức tạp ở broker không?

Nếu một thông điệp thanh toán phải đi tới queue theo loại giao dịch, vùng địa lý hoặc phiên bản quy trình, RabbitMQ cung cấp exchange/binding rõ ràng. Producer có thể không cần biết danh sách queue đích.

Nếu mục tiêu là ghi một luồng sự kiện chuẩn để nhiều ứng dụng tự xây phép biến đổi riêng, Kafka giúp decouple lịch sử record khỏi tốc độ xử lý của từng consumer group.

Nếu ứng dụng Java đã ký hợp đồng với một JMS destination, message selector hay transaction session, việc thay ActiveMQ bằng hệ khác có thể kéo theo sửa client và semantics ở nhiều hệ thống; chi phí di trú phải nằm trong quyết định.

### Ranh giới C — Lỗi xử lý và áp lực tải xảy ra thế nào?

Với RabbitMQ, consumer có thể giới hạn số thông điệp chưa ack thông qua **prefetch**, tăng/giảm số consumer, tách queue theo mức độ ưu tiên và đưa thông điệp lỗi sang **dead-letter exchange (DLX)**. Cần phân biệt lỗi tạm thời với lỗi không thể phục hồi:

- **Lỗi tạm thời:** retry có backoff và giới hạn số lần; tránh liên tục nack với requeue=true khiến vòng lặp tiêu thụ CPU và gây nghẽn.
- **Lỗi vĩnh viễn:** đưa vào DLQ có đủ metadata để điều tra, cho phép phát lại có kiểm soát sau khi sửa nguyên nhân.
- **Consumer chậm:** theo dõi queue depth, số unacked, tốc độ publish/deliver/ack và thời gian chờ; cân nhắc giới hạn tốc độ publisher.

Với Kafka, áp lực được thể hiện rõ qua **consumer lag**, tốc độ tăng log và khả năng đuổi kịp trong retention. Nếu consumer ngừng lâu hơn thời gian record còn được giữ, **replay không cứu được dữ liệu đã hết hạn**. Retry chặn một partition cũng có thể giữ lại các record phía sau; retry topic là một lựa chọn nhưng có thể thay đổi thứ tự xử lý.

Với ActiveMQ, theo dõi backlog, redelivery, consumer/session và chính sách địa chỉ/queue của broker tương ứng; cấu hình mặc định của Classic không được giả định giống Artemis.

### Ranh giới D — Cần thứ tự xử lý và bao nhiêu consumer song song?

RabbitMQ có thể giao thông điệp theo thứ tự trong một queue, nhưng **thứ tự hoàn thành** thay đổi khi nhiều consumer làm song song, có redelivery hoặc thay đổi ưu tiên. Nếu từng tài khoản phải xử lý tuần tự, có thể phân tuyến theo khóa vào các queue/nhóm xử lý phù hợp hoặc kiểm soát cạnh tranh tại tầng nghiệp vụ.

Kafka giữ thứ tự **trong từng partition**. Gửi cùng khóa tài khoản đến cùng partition giúp duy trì thứ tự record cho khóa đó, nhưng không tạo thứ tự toàn cục qua nhiều partition. Trong một consumer group, số tác vụ xử lý partition song song bị ràng buộc bởi số partition được phân công; tăng consumer vượt số partition không tự tăng song song.

ActiveMQ có thể dùng cơ chế phân nhóm thông điệp và kiểm soát consumer để hỗ trợ yêu cầu theo khóa; cần kiểm chứng semantics cụ thể của broker và cấu hình.

## 4. Bốn tình huống kiến trúc

### Tình huống 1 — Xử lý thanh toán bất đồng bộ cho ứng dụng thương mại điện tử

**Yêu cầu:** nhận lệnh nhanh, giới hạn số cuộc gọi sang cổng thanh toán, retry sự cố mạng, không thu tiền hai lần, truy vết lệnh lỗi.

**Ưu tiên xem xét: RabbitMQ.**

~~~mermaid
flowchart LR
    API[Order API] -->|payment.requested| X[Direct exchange]
    X --> Q[Queue payment.commands]
    Q --> W[Payment workers]
    W -->|cập nhật idempotent| DB[(Payment DB)]
    Q -->|quá giới hạn retry / từ chối| DLX[Dead-letter exchange]
    DLX --> DQ[DLQ để điều tra]
~~~

Thiết kế tối thiểu cần xem xét:

- Publisher dùng **publisher confirm** để biết broker đã nhận/xử lý publish ở mức broker. Nếu publish không chắc thành công, không được tự suy rằng “chưa có message”: việc gửi lại có thể tạo bản sao.
- Queue bền vững, thông điệp persistent và cơ chế sao chép phù hợp; **quorum queue** có ích khi yêu cầu chịu lỗi cao nhưng cần đo tài nguyên và throughput thực tế.
- Worker chỉ **ack sau khi** lưu kết quả nghiệp vụ thành công; dùng mã yêu cầu giao dịch duy nhất để xử lý trùng.
- Cấu hình DLX/DLQ, giới hạn retry, thời gian backoff, prefetch và giám sát queue depth. **Nack(requeue=false)** chỉ vào DLQ khi queue đã có dead-letter policy/arguments phù hợp; thiếu cấu hình này có thể khiến message bị loại bỏ.
- Cân nhắc **transactional outbox** nếu phải bảo đảm việc ghi đơn hàng vào DB và phát thông điệp không bị lệch nhau khi tiến trình chết giữa hai thao tác.

RabbitMQ không tự cung cấp giao dịch nguyên tử xuyên qua DB, RabbitMQ và cổng thanh toán. Tính đúng đắn nằm ở thiết kế trạng thái thanh toán, idempotency và đối soát.

### Tình huống 2 — Thu thập sự kiện đơn hàng cho báo cáo, tìm kiếm và kiểm toán

**Yêu cầu:** sự kiện đến liên tục; ba nhóm độc lập đọc ở tốc độ khác nhau; nhóm báo cáo có thể chạy lại khi thay công thức; dữ liệu cần lưu đủ lâu.

**Ưu tiên xem xét: Kafka.** Tạo topic sự kiện, chọn partition key ổn định (chẳng hạn orderId), định nghĩa retention dựa trên thời gian cần tái xử lý và dùng consumer group khác nhau cho mỗi hệ thống. Có thể bổ sung schema registry hoặc chiến lược tương thích schema để consumer cũ không bị phá vỡ khi producer thay đổi cấu trúc.

Kiểm chứng thêm: record có thật sự cần lưu lại lâu dài không; consumer có cần thứ tự theo khóa không; điều gì xảy ra khi một group bị tụt hậu gần ngưỡng retention; khi dùng log compaction thì **không thể giả định còn đủ mọi sự kiện lịch sử**.

Nếu chỉ có hai dịch vụ cần nhận thông báo rồi hoàn tất ngay, RabbitMQ với hai queue bind vào exchange cũng có thể đơn giản hơn về mặt vận hành.

### Tình huống 3 — Tích hợp ERP Java đã dùng JMS nhiều năm

**Yêu cầu:** nhiều module dùng JMS Queue/Topic, selector, transaction session và thư viện tích hợp chung; triển khai thay đổi phải ít ảnh hưởng client.

**Ưu tiên khảo sát: ActiveMQ hiện có và ActiveMQ Artemis.** Xác định rõ hệ thống đang dùng **Classic hay Artemis**, phiên bản Jakarta/Javax JMS, giao thức kết nối, transaction, durable subscription, redelivery và HA trước khi đề xuất di trú. Một API JMS tương tự không bảo đảm mọi hành vi và cấu hình broker tương đương nhau.

RabbitMQ hoặc Kafka vẫn có thể tham gia kiến trúc tích hợp qua adapter, nhưng quyết định thay broker phải tính cả công việc đổi client, semantics vận hành và chi phí thử nghiệm hồi quy.

### Tình huống 4 — Microservice vừa cần thực thi tác vụ vừa cần phân tích lịch sử

**Yêu cầu:** tác vụ gửi email phải retry riêng từng job; sự kiện hành vi người dùng cần phân tích và chạy lại theo ngày.

**Có thể dùng hai cơ chế có mục đích khác nhau:** RabbitMQ cho hàng đợi gửi email; Kafka cho luồng hành vi cần retention. Không bắt buộc đưa mọi loại message lên cùng một broker.

Đổi lại, vận hành hai hệ thống làm tăng chi phí hạ tầng, giám sát, IAM, on-call và đào tạo. Chỉ chọn phương án kết hợp nếu lợi ích chức năng đủ bù chi phí; nhiều hệ thống nhỏ chỉ cần một broker và thiết kế phù hợp.

## 5. Minh họa cách tiếp cận từ Java và Spring

Những ví dụ dưới đây chỉ làm rõ **API và mô hình tương tác**. Phần kết nối, xác thực, serialization, retry, idempotency và xử lý lỗi cần cấu hình theo môi trường triển khai.

### 5.1. RabbitMQ qua Spring AMQP

~~~java
@Configuration
class PaymentMessagingConfig {
    @Bean
    DirectExchange paymentExchange() {
        return new DirectExchange("payments.exchange", true, false);
    }

    @Bean
    Queue paymentQueue() {
        return QueueBuilder.durable("payments.commands").quorum().build();
    }

    @Bean
    Binding paymentBinding(Queue paymentQueue, DirectExchange paymentExchange) {
        return BindingBuilder.bind(paymentQueue)
                .to(paymentExchange)
                .with("payment.requested");
    }
}

// Trong service gửi lệnh: payload cần có mã yêu cầu duy nhất.
rabbitTemplate.convertAndSend(
    "payments.exchange", "payment.requested", jsonPayload);
~~~

Ví dụ khai báo exchange → queue → binding và chuyển thông điệp theo routing key. Để xử lý đáng tin cậy, cần bổ sung publisher confirm callback, kiểm tra thông điệp không được định tuyến (publisher returns/mandatory khi phù hợp), acknowledge sau xử lý thành công và chính sách dead-letter/retry. **Lời gọi convertAndSend trả về không đồng nghĩa tác vụ đã được consumer xử lý.**

### 5.2. Kafka qua Spring for Apache Kafka

~~~java
@KafkaListener(topics = "order-events", groupId = "reporting")
public void onOrderEvent(String eventJson) {
    reportService.applyIdempotently(eventJson);
}
~~~

Consumer thuộc nhóm **reporting** có thể xử lý độc lập với nhóm **search-index** cùng đọc topic. Cách commit offset (tự động, do container quản lý hoặc thủ công) phải phù hợp với thời điểm xử lý thành công; đoạn code không tự chứng minh được bảo đảm exactly-once với database ngoài.

### 5.3. ActiveMQ qua Spring JMS

~~~java
@JmsListener(destination = "legacy.invoice.queue")
public void onInvoice(String messageBody) {
    invoiceService.applyIdempotently(messageBody);
}
~~~

Code dùng abstraction JMS và provider được cấu hình qua connection factory. Cần xác nhận API javax.jms hay jakarta.jms, chế độ acknowledgement/transaction và driver tương ứng với ActiveMQ Classic hoặc Artemis. Mục đích quan trọng của lựa chọn này là **hợp đồng tích hợp và semantics JMS** của các ứng dụng hiện có.

## 6. Độ bền và lỗi: không có broker nào thay thế thiết kế ứng dụng

| Rủi ro | RabbitMQ | Kafka | ActiveMQ |
|---|---|---|---|
 Publisher không biết broker có nhận hay chưa | Publisher confirm; xử lý trường hợp kết quả không xác định; chống gửi trùng | Producer acknowledgements, idempotent producer và cấu hình replication phù hợp | Persistent delivery và xác nhận/giao dịch theo provider |
 Consumer chết sau khi ghi DB nhưng trước khi xác nhận | Có thể redeliver; consumer phải idempotent | Có thể đọc lại trước khi commit offset; consumer phải idempotent | Có thể redeliver theo ack/session; consumer phải idempotent |
 Một bản ghi lỗi làm ngưng tiến độ | Retry giới hạn, DLX/DLQ, quan sát poison message | Retry/DLT và chiến lược để không chặn vô hạn partition | Redelivery policy, DLQ theo broker |
 Broker/node gặp sự cố | Durable + persistent + quorum/HA, kiểm thử failover | Replication, cấu hình producer acks và độ bền log, kiểm thử failover | Journal/store, replication/HA phù hợp Classic hoặc Artemis |
 Consumer xử lý chậm | Queue depth, unacked, prefetch, flow control | Consumer lag, retention, partition, tốc độ fetch/commit | Backlog, flow control và consumer/session metrics |

Điểm dễ nhầm:

- **Publisher confirm** của RabbitMQ xác nhận kết quả publish ở phía broker theo cơ chế cấu hình, không xác nhận consumer đã hoàn thành công việc và không thay thế consumer ack.
- **Durable queue** không tự làm mọi message bền vững; cần xem delivery mode, confirm và cơ chế replication/khôi phục khi có sự cố.
- **Kafka replication và producer idempotence** giúp tránh một số dạng mất/trùng ở tầng ghi log, nhưng “exactly-once” trong một pipeline Kafka không tự bao trùm việc gửi email, gọi ngân hàng hay cập nhật cơ sở dữ liệu ngoài Kafka.
- **JMS transaction** có phạm vi cụ thể của session/provider; muốn có tính nguyên tử giữa nhiều hệ thống phải thiết kế rõ cơ chế giao dịch hoặc bù trừ.

## 7. Vận hành, bảo mật và phép thử trước khi quyết định

Ngoài kiến trúc ứng dụng, đội ngũ cần sở hữu chi phí vận hành của broker:

| Góc nhìn | RabbitMQ | Kafka | ActiveMQ |
|---|---|---|---|
 Chỉ số cần quan sát | Queue depth, unacked, publish/ack rate, memory/disk alarms, quorum health, DLQ | Consumer lag, throughput, disk/retention, partition/replica health, under-replicated partitions | Queue depth, redelivery, DLQ, journal/store, consumer, HA state |
 Giới hạn tải | Prefetch, consumer concurrency, queue topology, publisher flow control | Số partition, batch, fetch, retention, sức chứa đĩa | Consumer/session, broker flow control, destination và store |
 Bảo mật cơ bản | TLS, tài khoản, vhost, quyền configure/write/read, quản lý credential | TLS, SASL/mTLS tùy hệ thống, ACL trên topic/group và quản lý credential | TLS, xác thực/ủy quyền theo broker, quyền trên address/destination |
 Khả năng phục hồi | Thử ngắt consumer/node, redelivery, quorum và lỗi DLQ | Thử broker failover, replica loss, consumer lag và tình huống quá retention | Thử failover, transaction/ack, journal và redelivery theo broker |

Một phép thử đủ hữu ích nên bắt đầu từ **mẫu tải nghiệp vụ thực**, không phải chỉ số throughput công bố. Ít nhất cần xác định:

1. Kích thước message phổ biến và cực đại, tốc độ trung bình/đỉnh, tỷ lệ fan-out và số consumer group/queue.
2. Mục tiêu p95/p99 từ lúc phát đến lúc hoàn tất xử lý, backlog chịu được và thời gian phải tiêu thụ hết backlog sau sự cố.
3. Mức độ mất dữ liệu cho phép (RPO), thời gian phục hồi (RTO), thứ tự cần giữ và khoảng lịch sử cần replay.
4. Tác động khi consumer dừng, broker mất node, mạng chập chờn, message lỗi liên tục hoặc DB đích tạm thời không hoạt động.
5. Cách quản lý quyền, nâng cấp phiên bản, backup/restore, cảnh báo và chi phí trực ca.

Ví dụ: cần xử lý 10.000 lệnh/phút nhưng mỗi lệnh gọi dịch vụ ngoài mất 500 ms. Nút thắt có thể là **giới hạn song song của dịch vụ ngoài**, không phải tốc độ broker. Tăng throughput broker mà không điều tiết consumer có thể làm hệ thống đích quá tải.

## 8. Quy trình ra quyết định có điều kiện

~~~mermaid
flowchart TD
    S[Bắt đầu từ yêu cầu nghiệp vụ] --> J{Bị ràng buộc bởi JMS và hệ thống hiện hữu?}
    J -->|Có| A[Khảo sát ActiveMQ Classic / Artemis và chi phí di trú]
    J -->|Không hoặc chưa quyết định| R{Cần giữ lịch sử và replay cho nhiều nhóm?}
    R -->|Có| K[Ưu tiên đánh giá Kafka]
    R -->|Không| Q{Cần phân phối job, routing, ack và retry theo queue?}
    Q -->|Có| RM[Ưu tiên đánh giá RabbitMQ]
    Q -->|Không rõ| P[Thử nghiệm các phương án theo SLA và tải thực]
    A --> V[Kiểm chứng bằng lỗi giả lập, tải và chi phí vận hành]
    K --> V
    RM --> V
    P --> V
~~~

**Bảng quyết định nhanh:**

| Nếu ưu tiên số một là... | Hướng đánh giá trước | Câu hỏi kiểm chứng |
|---|---|---|
 Điều phối task/command, routing linh hoạt, ack, retry và DLQ | RabbitMQ | Có thật sự cần replay hàng tháng sau khi đã xử lý không? |
 Giữ dòng sự kiện, nhiều consumer group, đọc lại lịch sử, xử lý luồng dữ liệu lớn | Kafka | Retention, partition key và chi phí lưu trữ có đáp ứng không? |
 Tương thích ứng dụng Java/JMS và hệ thống enterprise hiện có | ActiveMQ Classic / Artemis | Đang dùng dòng nào, phiên bản API nào, tính năng provider nào? |
 Vừa có workflow cần retry, vừa có dữ liệu phân tích cần replay | Đánh giá mô hình kết hợp hoặc dùng một nền tảng có đủ tính năng | Lợi ích có vượt chi phí vận hành và độ phức tạp tích hợp không? |

Đừng chọn Kafka chỉ vì “nhiều dữ liệu”, chọn RabbitMQ chỉ vì “dễ cài”, hoặc chọn ActiveMQ chỉ vì “ứng dụng viết bằng Java”. Hãy viết rõ **đời sống của thông điệp sau khi tiêu thụ**, **ai phải nhận và có cần đọc lại**, **điều gì xảy ra khi lỗi hoặc tải tăng**, sau đó thử nghiệm trên điều kiện gần hệ thống thật.

## 9. Kết luận kiến trúc

**RabbitMQ** là lựa chọn tự nhiên cho nhiều luồng công việc bất đồng bộ cần exchange/binding, queue, acknowledgement, retry, dead-letter và kiểm soát tải. **Kafka** nổi bật khi sự kiện là dữ liệu cần giữ lại, xử lý theo partition và đọc ở nhiều vị trí độc lập. **ActiveMQ Classic/Artemis** cần được xem xét nghiêm túc khi tích hợp JMS và các hợp đồng nhắn tin doanh nghiệp quyết định chi phí thay đổi.

Ranh giới này có ngoại lệ: RabbitMQ Streams mở ra retention/replay; Artemis có nhiều cơ chế hơn JMS cơ bản; Kafka cũng có thể phục vụ command processing khi được thiết kế thêm tầng điều phối. **Tiêu chí cuối cùng vẫn là tính đúng đắn nghiệp vụ, độ tin cậy khi lỗi và chi phí vận hành đã được kiểm chứng**.
