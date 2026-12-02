# Các bài toán phù hợp và trường hợp không nên dùng RabbitMQ

RabbitMQ là một **message broker** giúp các thành phần phần mềm trao đổi thông điệp qua trung gian. Thay vì hệ thống A luôn phải gọi trực tiếp và chờ hệ thống B, A có thể gửi thông điệp đến một **exchange**; RabbitMQ định tuyến thông điệp đến một hay nhiều **queue** thông qua **binding**; các **consumer** nhận và xử lý khi có khả năng. Cách tổ chức này đặc biệt hữu ích khi việc gửi yêu cầu và việc hoàn tất công việc không cần xảy ra trong cùng một lượt gọi.

Tuy nhiên, **không phải bài toán nào có nhiều dịch vụ cũng cần RabbitMQ**. Việc thêm broker tạo ra chi phí vận hành, giám sát, xử lý lỗi và thiết kế nhất quán dữ liệu. Bài học này tập trung vào cách nhận diện bài toán phù hợp, phân biệt các trường hợp không nên dùng và đưa ra quyết định dựa trên yêu cầu thực tế.

## 1. Khi nào việc thêm một message broker đem lại giá trị?

Giả sử một ứng dụng bán hàng cần xác nhận đơn, trừ tồn kho, gửi email và cập nhật hệ thống phân tích. Nếu tất cả được gọi đồng bộ trong cùng một HTTP request, thời gian trả lời cho khách hàng phụ thuộc vào dịch vụ chậm nhất và lỗi của một dịch vụ phụ có thể làm hỏng toàn bộ trải nghiệm đặt hàng. RabbitMQ cho phép tách một số công việc thành các bước xử lý bất đồng bộ.

Trước khi lựa chọn công nghệ, hãy trả lời bốn câu hỏi:

1. **Người gọi có cần kết quả ngay không?** Nếu phải trả lời ngay để quyết định giao dịch, cuộc gọi đồng bộ thường rõ ràng hơn. Nếu có thể ghi nhận yêu cầu rồi xử lý sau, hàng đợi có giá trị.
2. **Các bên có cần hoạt động đồng thời không?** Khi bên nhận có thể tạm thời bận, dừng bảo trì hoặc mất kết nối, queue giúp tách thời điểm sản xuất và tiêu thụ thông điệp, trong giới hạn dung lượng và chính sách lưu trữ được cấu hình.
3. **Một yêu cầu cần gửi tới một người xử lý hay nhiều bên độc lập?** Nhiều consumer cạnh tranh trên **cùng một queue** chia nhau công việc; nhiều queue được bind với exchange có thể nhận **những bản sao riêng** của cùng một sự kiện.
4. **Hệ thống cần giao thông điệp hay cần lưu giữ lịch sử sự kiện để đọc lại?** Hàng đợi công việc và thông báo sự kiện là thế mạnh phổ biến của RabbitMQ. Nhu cầu lưu lịch sử dài hạn, tua lại theo offset và xử lý lại dữ liệu nhiều lần cần đánh giá riêng những hệ thống log/stream; RabbitMQ cũng có **Streams** nhưng mô hình sử dụng khác queue truyền thống.

### Tương tác đồng bộ và bất đồng bộ

```mermaid
flowchart LR
    subgraph Sync[Đồng bộ]
        A[Ứng dụng] -->|Gọi và chờ phản hồi| B[Dịch vụ phụ thuộc]
        B -->|Kết quả| A
    end
    subgraph Async[Bất đồng bộ qua RabbitMQ]
        P[Publisher] -->|Publish| X[Exchange]
        X -->|Binding / routing| Q[Queue]
        Q -->|Nhận khi sẵn sàng| C[Consumer]
    end
```

Trong nhánh bất đồng bộ, việc **broker chấp nhận thông điệp** và việc **consumer hoàn thành nghiệp vụ** là hai sự kiện khác nhau. RabbitMQ không tự biến tác vụ thành công chỉ vì publisher gửi thành công.

## 2. Những bài toán RabbitMQ thường phù hợp

### 2.1. Xử lý tác vụ nền không cần trả kết quả ngay

Ví dụ: sau khi người dùng tải tài liệu lên, hệ thống cần tạo bản xem trước, quét nội dung, tạo thumbnail và gửi thông báo. API có thể trả về mã tác vụ và trạng thái `PENDING`, sau đó một hoặc nhiều worker lấy công việc từ queue.

**Vì sao phù hợp:** thời gian xử lý của worker không quyết định trực tiếp độ trễ HTTP; có thể mở rộng số worker theo lượng tác vụ, và tác vụ chờ được khi worker tạm bận.

**Điều kiện:** cần trạng thái tác vụ lưu ở kho dữ liệu phù hợp, mã tác vụ để tra cứu, xử lý trùng và cơ chế thông báo/tra cứu kết quả. Không nên trả `SUCCESS` ngay lúc chỉ mới enqueue.

### 2.2. Phân phối công việc cho nhóm worker

Ví dụ: nhiều tiến trình gửi email giao dịch cùng đọc queue `email.send`. Mỗi thông điệp thường được giao cho một consumer trong nhóm; khi một worker đang bận, các worker khác có thể tiếp tục nhận việc theo cách broker phân phối và giới hạn `prefetch`.

**Vì sao phù hợp:** queue hỗ trợ **competing consumers**, gom công việc tại một điểm điều phối và mở rộng ngang xử lý. Dùng `prefetch` và số worker phù hợp giúp hạn chế lượng thông điệp đang được cấp cho consumer nhưng chưa được xác nhận.

**Giới hạn:** không suy ra rằng tăng worker luôn tăng tốc; cơ sở dữ liệu, API bên thứ ba, tốc độ xử lý và tài nguyên broker có thể là nút thắt. Thứ tự hoàn tất giữa nhiều worker không được đảm bảo.

### 2.3. Thông báo một sự kiện cho nhiều hệ thống độc lập

Ví dụ: sau khi đơn hàng đã được tạo, hệ thống phát sự kiện `order.created`. Dịch vụ tồn kho, email và phân tích dữ liệu có thể cần nhận cùng một sự kiện nhưng xử lý theo cách riêng.

**Vì sao phù hợp:** một exchange có thể định tuyến đến nhiều queue bằng `fanout`, `direct` hoặc `topic`. Mỗi nhóm nhận có queue riêng, nên việc email xử lý chậm không buộc hệ thống tồn kho phải dừng theo.

**Điều kiện:** sự kiện phải mô tả **điều đã xảy ra**, không giả định mọi subscriber đã xử lý xong. Hợp đồng dữ liệu cần ổn định, có phiên bản khi thay đổi cấu trúc và không đặt dữ liệu nhạy cảm không cần thiết vào payload.

### 2.4. Định tuyến thông điệp theo loại tác vụ hoặc miền nghiệp vụ

Ví dụ: một `topic exchange` `orders.events` nhận các routing key `order.created`, `order.paid`, `order.cancelled`. Queue `inventory.events` có thể bind với `order.created` và `order.cancelled`; queue `audit.events` có thể bind với `order.*`.

**Vì sao phù hợp:** exchange + binding chuyển quy tắc chọn người nhận ra khỏi mã nguồn publisher. Với `direct exchange`, routing key khớp chính xác binding key; với `topic exchange`, `*` đại diện một từ và `#` đại diện không hoặc nhiều từ, phân cách bằng dấu chấm.

**Giới hạn:** routing là quyết định **đến queue nào**, không phải quy tắc bảo đảm giao dịch nghiệp vụ hoặc thay thế cơ chế phân quyền.

### 2.5. Hấp thụ các đợt tăng tải ngắn hạn

Ví dụ: hệ thống nhận nhiều lượt đăng ký trong vài phút, trong khi dịch vụ gửi email chỉ có thể gửi theo tốc độ nhà cung cấp cho phép. Publisher gửi yêu cầu vào queue và consumer lấy dần theo hạn mức.

**Vì sao phù hợp:** queue làm bộ đệm giữa tốc độ sinh công việc và tốc độ xử lý, giúp giảm tình trạng một đợt tăng tải tức thời đánh sập downstream.

**Điều kiện bắt buộc:** bộ đệm **không tạo thêm năng lực xử lý**. Nếu tốc độ đến trung bình liên tục lớn hơn tốc độ tiêu thụ, độ dài queue và thời gian chờ sẽ tăng mãi cho đến khi chạm giới hạn. Cần giới hạn dung lượng, cảnh báo, cơ chế giảm tải và kế hoạch tăng năng lực xử lý; có thể áp dụng TTL hoặc chính sách từ chối/bớt tải với thông điệp không còn giá trị.

### 2.6. Tích hợp các hệ thống có vòng đời triển khai khác nhau

Ví dụ: dịch vụ Java/Spring AMQP phát thông điệp nghiệp vụ, một dịch vụ viết bằng ngôn ngữ khác xử lý độc lập. Hệ thống A và B không cần duy trì kết nối HTTP liên tục đến nhau để hoàn tất một bước xử lý bất đồng bộ.

**Vì sao phù hợp:** AMQP và các client tương ứng tạo điểm trung gian rõ ràng, phù hợp tích hợp nhiều hệ thống với lịch bảo trì và tốc độ phát triển khác nhau.

**Điều kiện:** thống nhất schema thông điệp, chính sách phiên bản, xác thực kết nối, quyền truy cập exchange/queue và cách theo dõi thông điệp xuyên các dịch vụ.

### 2.7. Xử lý lỗi tạm thời có kiểm soát

Ví dụ: consumer gọi API nhà vận chuyển và gặp lỗi `503`. Thông điệp có thể được đưa qua luồng **retry có độ trễ và giới hạn số lần**; lỗi kéo dài hoặc dữ liệu sai chuyển sang **dead-letter queue (DLQ)** để điều tra.

**Vì sao phù hợp:** RabbitMQ có các cơ chế như acknowledgement, negative acknowledgement, TTL và dead-letter exchange (DLX) để xây dựng chính sách xử lý lỗi.

**Giới hạn:** retry vô hạn hoặc requeue tức thì có thể tạo vòng lặp nóng, tăng tải và che khuất thông điệp lỗi. DLQ là nơi cách ly để xử lý, **không tự sửa lỗi** và không bảo đảm mọi thông điệp lỗi luôn vào DLQ trong mọi cấu hình/sự cố.

## 3. Những trường hợp không nên chọn RabbitMQ làm giải pháp chính

### 3.1. Yêu cầu phải biết kết quả nghiệp vụ ngay

Ví dụ: màn hình thanh toán cần biết giao dịch được ngân hàng chấp nhận hay từ chối trước khi hiển thị kết quả. Đẩy yêu cầu vào queue không đáp ứng được yêu cầu phản hồi tức thời; có thể phải thêm correlation ID, reply queue, timeout và xử lý kết quả đến muộn. Nếu nghiệp vụ thực sự cần câu trả lời ngay, **HTTP/gRPC hoặc API đồng bộ** thường đơn giản hơn.

RabbitMQ có thể hỗ trợ request–reply/RPC, nhưng làm như vậy vẫn phải xử lý timeout, trùng lặp và việc phía xử lý có thể hoàn tất sau khi phía gọi đã bỏ cuộc. Không nên chọn RPC qua message broker chỉ để thay thế một lời gọi API thông thường.

### 3.2. Cần giao dịch nguyên tử giữa các thay đổi dữ liệu

Ví dụ: chuyển tiền cần bảo đảm ghi nợ và ghi có theo quy tắc nhất quán mạnh của hệ thống sổ cái. Đặt hai lệnh vào hai queue không biến chúng thành một giao dịch nguyên tử. RabbitMQ không thay thế **transaction của cơ sở dữ liệu**, ràng buộc nhất quán hoặc quy trình điều phối nghiệp vụ.

Nếu cần kết nối thay đổi dữ liệu với việc phát sự kiện, hãy xem **transactional outbox**: ghi dữ liệu nghiệp vụ và bản ghi outbox trong **cùng một transaction của cùng cơ sở dữ liệu**, rồi một thành phần riêng publish; consumer thực hiện idempotency. Quy trình dài giữa nhiều dịch vụ có thể dùng saga nhưng vẫn phải thiết kế bước bù và trạng thái trung gian.

### 3.3. Cần xử lý chính xác một lần từ đầu đến cuối mà không có trùng lặp

Thông điệp có thể được giao lại khi consumer xử lý xong nhưng mất kết nối trước khi acknowledgement đến broker. Publisher cũng có thể gửi lại khi không biết lần gửi trước đã được broker nhận hay chưa. **Publisher confirms và consumer acknowledgements không tạo ra exactly-once cho toàn bộ nghiệp vụ.**

Nếu thao tác nghiệp vụ không chấp nhận trùng lặp, cần khóa/idempotency key, unique constraint, transaction ở nơi ghi kết quả hoặc cơ chế chống xử lý lặp tương đương. Không nên dựa vào RabbitMQ như một lời hứa rằng mỗi nghiệp vụ chỉ chạy một lần.

### 3.4. Cần lịch sử sự kiện dài hạn, tua lại hoặc phân tích luồng lớn

Ví dụ: hệ thống phân tích phải đọc lại dữ liệu nhiều tháng, chạy lại pipeline từ một thời điểm, có nhiều nhóm xử lý độc lập theo offset và duy trì kho sự kiện lâu dài. Queue truyền thống thường hướng đến việc **giao và hoàn tất công việc**; khi thông điệp đã được tiêu thụ và xác nhận, ứng dụng không nên kỳ vọng queue còn là kho lịch sử để replay.

Hãy đánh giá nền tảng event streaming/log như Kafka, hoặc **RabbitMQ Streams** nếu muốn ở trong hệ sinh thái RabbitMQ và mô hình streams đáp ứng được yêu cầu. Việc chọn cần dựa vào retention, replay, phân vùng, thông lượng và khả năng vận hành thực tế; không đồng nhất RabbitMQ Streams với classic/quorum queues.

### 3.5. Cần thứ tự toàn cục hoặc thứ tự hoàn thành tuyệt đối

Ví dụ: mọi sự kiện thay đổi số dư của tất cả tài khoản phải hoàn tất theo một thứ tự toàn cục. Nhiều queue, nhiều consumer, retry và redelivery khiến không thể mặc định có thứ tự hoàn thành như mong muốn. RabbitMQ duy trì những quy tắc thứ tự nhất định trong phạm vi queue, nhưng **không có bảo đảm thứ tự xử lý toàn cục xuyên queue và consumer**.

Nếu cần thứ tự theo một thực thể, có thể phân hoạch theo khóa nghiệp vụ, giới hạn consumer hoặc dùng **single active consumer** cho phạm vi phù hợp; vẫn phải kiểm soát redelivery và logic tuần tự. Nếu cần thứ tự mạnh trên quy mô lớn, thiết kế dữ liệu và công nghệ lưu trữ/stream phải được xem xét từ đầu.

### 3.6. Payload rất lớn hoặc cần truyền tệp

Ví dụ: gửi tệp video vài gigabyte qua message broker. RabbitMQ thường hiệu quả hơn khi mang **thông điệp nghiệp vụ nhỏ, có cấu trúc**. Payload lớn tiêu tốn RAM, đĩa, mạng, thời gian truyền và có thể làm tăng ảnh hưởng của các đợt tăng tải.

Giải pháp phổ biến là đặt nội dung lớn tại object storage, đưa **mã đối tượng/URI đã được cấp quyền phù hợp** cùng metadata vào thông điệp; consumer lấy tệp từ kho lưu trữ. Không nên đưa bí mật truy cập dài hạn vào message.

### 3.7. Chỉ có một thao tác đơn giản, ít tải và không cần tách rời

Ví dụ: một ứng dụng đơn khối gọi hàm nội bộ để tính tổng đơn hàng trong vài mili giây. Thêm RabbitMQ tạo thêm thành phần phải triển khai, sao lưu cấu hình, theo dõi, bảo mật và xử lý khi broker ngừng hoạt động nhưng không giải quyết vấn đề đáng kể nào.

Ưu tiên giải pháp đơn giản: gọi hàm, transaction cơ sở dữ liệu, API đồng bộ hoặc job scheduler phù hợp. Chỉ thêm broker khi có yêu cầu rõ ràng về bất đồng bộ, định tuyến, tách phụ thuộc hoặc chịu tải.

### 3.8. Công việc phải chạy đúng lịch hoặc có phụ thuộc thời gian phức tạp

Ví dụ: tác vụ đóng sổ phải chạy vào 02:00 theo múi giờ và lịch nghỉ lễ; quy trình cần lập lịch, hủy, sửa giờ chạy và theo dõi lịch sử thực thi. RabbitMQ có thể nhận một thông điệp *khi thời điểm thực thi đến*, nhưng bản thân queue thông thường không phải hệ thống điều phối lịch đầy đủ. TTL/DLX cũng không thay thế toàn bộ yêu cầu lịch phức tạp và có thể có độ trễ phụ thuộc cấu hình, tình trạng queue.

Nên dùng scheduler/workflow engine cho việc lập lịch và điều phối; sau đó dùng RabbitMQ nếu cần phân phối các công việc được kích hoạt.

## 4. Bảng lựa chọn nhanh theo tình huống

| Tình huống | RabbitMQ có phù hợp? | Lý do hoặc hướng thay thế |
| --- | --- | --- |
| Gửi email sau khi tạo đơn hàng | **Có** | Tác vụ nền, có thể retry, không cần người dùng đợi email được gửi |
| Chia tác vụ tạo thumbnail cho nhiều worker | **Có** | Work queue, cạnh tranh nhận việc, có thể mở rộng worker |
| Thông báo `order.paid` cho tồn kho, email và phân tích | **Có** | Exchange định tuyến đến những queue độc lập |
| Hấp thụ lưu lượng đột biến trong vài phút | **Có điều kiện** | Cần kiểm soát backlog, giới hạn queue và năng lực xử lý dài hạn |
| Gọi API kiểm tra quyền truy cập trước khi trả HTTP `200` | **Thường không** | Phụ thuộc vào kết quả tức thời; API/hàm đồng bộ rõ ràng hơn |
| Ghi nợ và ghi có phải nguyên tử | **Không, nếu dùng riêng RabbitMQ** | Transaction và ràng buộc nhất quán thuộc hệ lưu trữ/sổ cái |
| Lưu log sự kiện để đọc lại nhiều tháng | **Queue truyền thống: không phù hợp** | Xem event log/streaming hoặc RabbitMQ Streams theo yêu cầu retention/replay |
| Xử lý video nhiều GB bằng cách gửi nguyên tệp | **Không nên** | Object storage + thông điệp chứa tham chiếu |
| Chạy báo cáo lúc 02:00 mỗi ngày với lịch phức tạp | **Không nên dùng broker làm scheduler** | Scheduler kích hoạt công việc; RabbitMQ có thể là lớp phân phối |
| Tương tác cần độ trễ rất thấp và phản hồi từng bước | **Cân nhắc kỹ** | Thêm hop qua broker và chờ kết quả có thể không đáp ứng SLA |
| Xử lý lệnh có thể giao lại nhưng nghiệp vụ cần chống trùng | **Có, nếu thiết kế idempotency** | Định danh thông điệp và chống xử lý lặp ở dữ liệu nghiệp vụ |
| Đẩy trạng thái trực tiếp lên trình duyệt | **Có thể hỗ trợ phía backend** | WebSocket/SSE thường phù hợp cho chặng đến browser; broker chỉ là một thành phần kiến trúc |

## 5. Ví dụ: thiết kế luồng đơn hàng với Spring AMQP

Giả sử API cần **xác nhận đã tiếp nhận đơn hàng** nhanh, còn gửi email và cập nhật báo cáo có thể thực hiện sau. Một thiết kế phù hợp là:

```mermaid
flowchart LR
    Client[Khách hàng] --> API[Order API]
    API --> DB[(Orders + Outbox)]
    DB --> Relay[Outbox publisher]
    Relay --> EX[Topic exchange: orders.events]
    EX -->|order.created| Q1[Queue: email.notify]
    EX -->|order.created| Q2[Queue: analytics.orders]
    Q1 --> E[Email consumer]
    Q2 --> A[Analytics consumer]
    E -. lỗi sau retry giới hạn .-> DLQ[Dead-letter queue]
```

**Giải thích luồng:**

1. API kiểm tra dữ liệu đầu vào, ghi đơn hàng với trạng thái nghiệp vụ phù hợp và thêm sự kiện `OrderCreated` vào outbox trong **một transaction**; chỉ lúc transaction thành công mới trả phản hồi đã tiếp nhận.
2. Outbox publisher đọc bản ghi chưa phát, gửi đến `orders.events` với routing key `order.created`, theo dõi **publisher confirm** và xử lý trường hợp unroutable (ví dụ dùng mandatory publishing/returns khi cần). Việc gửi lại vẫn có thể tạo bản sao.
3. Exchange định tuyến đến hai queue qua các binding tương ứng; mỗi queue có consumer riêng. Nếu email chậm, analytics vẫn có thể xử lý các bản sao trong queue của mình.
4. Consumer chỉ **ack** sau khi xử lý thành công theo chính sách đã chọn. Khi xử lý thất bại, áp dụng retry giới hạn rồi cách ly thông điệp không xử lý được, kèm thông tin chẩn đoán.

Payload minh họa nên có định danh sự kiện riêng với định danh đơn hàng:

```json
{
  "eventId": "evt-9d42",
  "eventType": "order.created",
  "schemaVersion": 1,
  "orderId": "ord-7821",
  "occurredAt": "2026-11-28T03:00:00Z"
}
```

Trong Java/Spring AMQP, phần publish và consume ở mức ứng dụng có thể trông như sau (giả định đã khai báo exchange, queue, binding, cấu hình JSON converter và chính sách acknowledgement phù hợp):

```java
public record OrderCreated(
        String eventId,
        String orderId,
        java.time.Instant occurredAt) {}

// Được gọi bởi tiến trình chuyển bản ghi outbox thành message.
@org.springframework.stereotype.Component
public class OrderEventPublisher {
    private final org.springframework.amqp.rabbit.core.RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(org.springframework.amqp.rabbit.core.RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(OrderCreated event) {
        rabbitTemplate.convertAndSend("orders.events", "order.created", event);
    }
}

@org.springframework.stereotype.Component
public class EmailNotificationConsumer {
    private final EmailService emailService;

    public EmailNotificationConsumer(EmailService emailService) {
        this.emailService = emailService;
    }

    @org.springframework.amqp.rabbit.annotation.RabbitListener(queues = "email.notify")
    public void handle(OrderCreated event) {
        // reserveOnce/đánh dấu eventId phải có bảo vệ trùng lặp bền vững.
        emailService.sendOrderConfirmationOnce(event.eventId(), event.orderId());
    }
}
```

Đây là **đoạn minh họa vai trò**, chưa phải ứng dụng độc lập có thể chạy ngay. `EmailService` là thành phần nghiệp vụ tự cài đặt; trong hệ thống thực, cách gửi email qua nhà cung cấp ngoài cần thêm chiến lược tránh trùng thông báo và xử lý tình huống kết quả không rõ. Cần cấu hình publisher confirms/returns, topology, retry và DLQ ngoài đoạn mã trên. Với chế độ **auto acknowledgement** thường dùng của listener container, listener trả về bình thường thì container ack; khi ném lỗi, hành vi reject/requeue chịu ảnh hưởng cấu hình container và cơ chế retry. Không để lỗi vĩnh viễn bị requeue tức thì vô hạn.

### Vì sao không publish trực tiếp ngay sau khi lưu DB?

Nếu thực hiện `saveOrder()` rồi `convertAndSend()` liên tiếp, ứng dụng có thể dừng **sau khi DB commit nhưng trước lúc publish**, khiến đơn hàng có thật mà sự kiện bị mất. Đảo ngược thứ tự cũng không tạo giao dịch nguyên tử giữa DB và broker. **Transactional outbox** giảm khoảng trống đó bằng cách ghi dữ liệu và ý định phát sự kiện trong cùng transaction cơ sở dữ liệu. Relay có thể phát lặp, vì vậy consumer vẫn phải idempotent.

## 6. Những điểm phải thiết kế trước khi quyết định dùng RabbitMQ

### 6.1. Định nghĩa mức bảo đảm giao thông điệp

Đừng chỉ hỏi “message có mất không?” mà hãy hỏi **mất ở đoạn nào, và xử lý ra sao**:

| Cơ chế | Giải quyết được | Không tự bảo đảm |
| --- | --- | --- |
| Durable queue + persistent message | Tăng khả năng tồn tại qua việc broker khởi động lại, tùy loại queue và chính sách lưu trữ | Không thay thế xác nhận, replication và quản trị đĩa |
| Publisher confirm | Broker đã xác nhận publish ở mức giao thức/chế độ queue tương ứng | Consumer đã thực hiện nghiệp vụ hoặc DB đã ghi thành công |
| Mandatory publish + returned-message handling | Phát hiện một số trường hợp message không định tuyến được vào queue | Người nhận thực sự xử lý thành công |
| Consumer acknowledgement | Broker biết khi nào có thể coi delivery đã xử lý theo hợp đồng với consumer | Đảm bảo nghiệp vụ chạy duy nhất một lần |
| Quorum queue | Lựa chọn queue hướng đến độ bền và khả năng chịu lỗi qua replication theo cấu hình | Không loại bỏ mọi sự cố; có chi phí tài nguyên và yêu cầu quorum khả dụng |
| DLX/DLQ | Tách thông điệp lỗi khỏi luồng chính để theo dõi và xử lý | Tự sửa payload, tránh toàn bộ mất mát hoặc tự động thành công |

Với nghiệp vụ cần độ tin cậy cao, nên xác định **SLO cho thời gian xử lý**, ngưỡng tồn đọng, cách xử lý khi broker mất kết nối và cách phục hồi sau sự cố. Không xem `ack`, `confirm`, `durable` là một cơ chế duy nhất.

### 6.2. Chấp nhận delivery lặp và thiết kế idempotency

Mỗi thông điệp nên có `messageId`/`eventId` ổn định. Consumer có thể lưu `eventId` đã xử lý với ràng buộc unique trong cùng transaction cập nhật nghiệp vụ; nhận lại cùng sự kiện thì không lặp hiệu ứng. Với lời gọi đến bên ngoài như gửi email/thanh toán, chỉ lưu `eventId` trong DB chưa đủ giải quyết mọi cửa sổ lỗi: cần idempotency key ở bên cung cấp (nếu hỗ trợ), workflow trạng thái hoặc quy trình đối soát.

### 6.3. Đặt giới hạn cho tải và thời gian chờ

Theo dõi ít nhất **tốc độ publish**, **tốc độ ack**, số message **ready**, số message **unacked**, thời gian chờ/tuổi thông điệp, số consumer, tỷ lệ retry và lượng DLQ. Một queue có nhiều message ready chưa chắc lỗi nếu đây là đợt tăng tải ngắn, nhưng backlog tăng liên tục và tuổi thông điệp vượt SLO là tín hiệu phải hành động.

Cách kiểm soát gồm điều chỉnh prefetch, giới hạn concurrency, giới hạn queue length/byte, TTL với loại thông điệp cho phép hết hạn, rate limiting ở producer hoặc worker và cơ chế backpressure. Nếu thông điệp bắt buộc phải được xử lý, **không dùng TTL hay chính sách drop một cách tùy tiện** chỉ để làm biểu đồ queue đẹp hơn.

### 6.4. Quyết định xử lý lỗi theo nguyên nhân

- **Lỗi tạm thời** (timeout, HTTP `503`): retry có backoff và giới hạn số lần; tránh mọi consumer cùng retry ngay lập tức.
- **Lỗi không thể khắc phục bằng retry** (schema sai, giá trị không hợp lệ): gửi vào luồng cách ly/DLQ và cảnh báo, sau đó sửa dữ liệu hay mã xử lý theo quy trình.
- **Lỗi phụ thuộc kéo dài**: giảm tốc, dừng consumer có kiểm soát hoặc áp dụng circuit breaker ở nơi phù hợp; quan sát backlog thay vì lặp vô hạn.
- **Không chắc hiệu ứng phụ đã thực hiện hay chưa**: đối soát dựa trên idempotency key/trạng thái nghiệp vụ trước khi chạy lại.

### 6.5. Kiểm soát bảo mật và vận hành

Đặt kết nối qua TLS khi phù hợp môi trường, dùng tài khoản/vhost và quyền tối thiểu cho exchange, queue, configure/write/read; bảo vệ thông tin xác thực; không để Management UI công khai không kiểm soát. Thông điệp không nên chứa mật khẩu, token hoặc dữ liệu cá nhân vượt mức cần thiết. Cần có chính sách rotation, quan sát cluster, dung lượng đĩa/RAM, cảnh báo flow control, backup định nghĩa/topology và quy trình khôi phục.

Với workload quan trọng, cân nhắc **quorum queue** thay cho lựa chọn đơn giản hơn khi cần độ bền và chịu lỗi, đồng thời đánh giá giới hạn tài nguyên và hành vi khi mất quorum. HA không đồng nghĩa không gián đoạn; phép thử lỗi thực tế là một phần của quyết định kiến trúc.

## 7. Khung quyết định trước khi đưa RabbitMQ vào hệ thống

Sử dụng sáu bước sau trong cuộc họp thiết kế:

1. **Xác định kết quả người dùng cần ngay.** Việc nào phải đồng bộ? Việc nào được phép hoàn thành sau với trạng thái `PENDING`?
2. **Ghi rõ hợp đồng thông điệp.** Ai là publisher, exchange nào, binding nào, queue/nhóm consumer nào, schema và routing key ra sao?
3. **Đặt yêu cầu chất lượng đo được.** Lưu lượng trung bình/cao điểm, kích thước thông điệp, thời gian chờ tối đa, mức chấp nhận xử lý lặp và dữ liệu có được phép mất không?
4. **Liệt kê các cửa sổ lỗi.** DB commit nhưng chưa publish; publish thành công nhưng chưa nhận confirm; consumer hoàn thành nhưng chưa ack; downstream lỗi; queue/cluster không khả dụng.
5. **Chọn cơ chế vận hành tương ứng.** Outbox nếu cần gắn sự kiện với dữ liệu; confirms/returns để theo dõi publish; ack, retry giới hạn, idempotency, DLQ, monitoring và giới hạn tải.
6. **So sánh với giải pháp đơn giản nhất đáp ứng cùng yêu cầu.** API đồng bộ, job scheduler, database transaction, object storage hoặc event streaming có thể hợp hơn tùy bài toán.

Một câu hỏi kiểm tra hữu ích: **Nếu broker ngừng hoạt động 15 phút, hệ thống phải làm gì?** Nếu sản phẩm có thể báo “đã tiếp nhận, đang xử lý” và xử lý bù có kiểm soát, hàng đợi có khả năng phù hợp. Nếu mọi thao tác phải trả kết quả ngay, dữ liệu phải biến đổi nguyên tử hoặc không thể chấp nhận trì hoãn, cần điều chỉnh kiến trúc trước khi thêm broker.

## 8. Bài tập áp dụng

**Tình huống A — Xuất báo cáo:** người dùng yêu cầu xuất báo cáo PDF mất 40 giây, có thể xem trạng thái và tải xuống khi hoàn tất. Hãy đề xuất queue, worker, trạng thái job, cách báo kết quả và retry. **Gợi ý:** RabbitMQ phù hợp để phân phối công việc; lưu file kết quả ở object storage và trạng thái ở DB.

**Tình huống B — Kiểm tra tồn kho:** nút “Thanh toán” phải từ chối ngay nếu không đủ hàng. Có nên dùng một queue để quyết định thành công/thất bại của HTTP request không? **Gợi ý:** cần một cơ chế quyết định đồng bộ/nhất quán đủ mạnh; có thể dùng sự kiện để thông báo các bước phụ sau khi quyết định đã được ghi nhận.

**Tình huống C — Sự kiện bán hàng:** ba đội khác nhau muốn tiêu thụ `order.paid`; một đội cần đọc lại toàn bộ lịch sử trong 12 tháng. Hãy phân biệt nhu cầu **phân phối sự kiện** với **lưu và replay sự kiện**; so sánh queue truyền thống, RabbitMQ Streams và một nền tảng event log trước khi chọn.

**Tình huống D — Consumer nhận trùng:** consumer đã trừ điểm thưởng trong DB nhưng mất kết nối trước khi ack. Sau khi nhận lại thông điệp, làm thế nào để không trừ lần hai? **Gợi ý:** lưu định danh sự kiện đã xử lý với ràng buộc unique trong cùng transaction thay đổi điểm thưởng; chỉ ack khi commit thành công.

## 9. Tổng kết kiến thức

RabbitMQ là lựa chọn tốt khi cần **đưa công việc ra nền**, **phân phối tác vụ**, **định tuyến sự kiện cho nhiều bên**, **tách thời điểm hoạt động của các dịch vụ** hoặc **hấp thụ tải ngắn hạn có kiểm soát**. Kiến trúc đó chỉ đáng tin cậy khi được bổ sung publisher confirm, acknowledgement, idempotency, retry giới hạn, dead-letter, giới hạn tải, bảo mật và quan sát vận hành phù hợp.

Không nên dùng queue truyền thống làm hệ thống giao dịch nguyên tử, kho sự kiện lịch sử, nơi chứa payload khổng lồ hoặc cách né tránh yêu cầu phản hồi đồng bộ. **Tiêu chí quyết định là hợp đồng nghiệp vụ và hành vi khi có lỗi**, không phải số lượng microservice hay mong muốn sử dụng thêm công nghệ.
