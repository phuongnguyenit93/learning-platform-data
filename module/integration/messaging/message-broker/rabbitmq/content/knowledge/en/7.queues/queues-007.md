# Optional arguments, x-queue-type và default queue type

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Phân biệt **thuộc tính bắt buộc** của một queue với **optional arguments** (`x-arguments`) trong lệnh khai báo queue bằng AMQP 0-9-1.
- Giải thích `x-queue-type` quyết định cách RabbitMQ tạo **classic queue**, **quorum queue** hoặc **stream**; lựa chọn loại queue theo yêu cầu nghiệp vụ.
- Hiểu **default queue type (DQT)** ở cấp node và virtual host, cùng cách RabbitMQ chọn loại queue khi client **không truyền** `x-queue-type`.
- Biết tham số nào phù hợp để khai báo trong ứng dụng, tham số nào nên cấu hình bằng **policy/operator policy**, và quy tắc ưu tiên cơ bản.
- Xử lý tình huống khai báo lại queue gây `PRECONDITION_FAILED`; viết ví dụ thực hành với **RabbitMQ Java Client** và **Spring AMQP** mà không xóa nhầm message của queue đang hoạt động.

## 1. Vị trí của queue trong hệ thống tích hợp RabbitMQ

Trong một ứng dụng tích hợp bất đồng bộ, publisher gửi message đến **exchange** kèm routing key; exchange xét **binding** để chuyển message tới queue. Consumer đọc từ queue, xử lý nghiệp vụ và xác nhận delivery theo chính sách.

```mermaid
flowchart LR
    P["Order Service<br/>Publisher"] -->|"routing key: order.created"| E{"Exchange<br/>orders.events"}
    E -->|"binding: order.created"| Q[("Queue<br/>billing.orders")]
    Q --> C["Billing Service<br/>Consumer"]
    X["Cấu hình queue:<br/>durable / exclusive / autoDelete<br/>x-queue-type / TTL / length / DLX"] -.-> Q
```

Cùng một exchange và routing key có thể định tuyến vào nhiều queue với các đặc tính khác nhau. Chẳng hạn:

- Queue **classic** có thể phù hợp một công việc đơn giản, không yêu cầu sao chép dữ liệu giữa các node.
- Queue **quorum** phù hợp nhóm tác vụ cần dữ liệu bền vững và khả năng chịu lỗi node qua replication.
- **Stream** phù hợp luồng sự kiện cần giữ lịch sử và đọc lại theo offset; nó có mô hình tiêu thụ/retention khác queue công việc thông thường.

**Cần phân biệt:** loại queue là thuộc tính của tài nguyên lưu trữ, **không phải** loại exchange hoặc giao thức mạng. AMQP 0-9-1, Java Client hay Spring AMQP chỉ cung cấp cách khai báo và sử dụng tài nguyên mà broker hỗ trợ.

## 2. Khai báo queue gồm những thuộc tính nào?

Ở RabbitMQ Java Client, phương thức AMQP 0-9-1 thường gặp:

```java
channel.queueDeclare(
        "lab.queue-types.orders",
        true,   // durable
        false,  // exclusive
        false,  // autoDelete
        null    // arguments: optional x-arguments
);
```

| Tham số | Ý nghĩa | Có phải `x-argument`? |
|---|---|:---:|
| `name` | Tên queue trong virtual host | Không |
| `durable` | Queue được khai báo bền vững qua restart broker theo đặc tính loại queue | Không |
| `exclusive` | Queue gắn với connection sở hữu, thường dành cho queue tạm | Không |
| `autoDelete` | Queue tự xóa theo điều kiện consumer rời đi | Không |
| `arguments` | Map key/value cho các tính năng bổ sung | **Có** |

**Đừng nhầm `durable=true` với bảo đảm mọi message đã được xử lý.** Độ bền của message còn phụ thuộc loại queue, cách publish, publisher confirms, trạng thái sao chép và cơ chế phục hồi; consumer acknowledgement giải quyết một vấn đề khác.

Nếu `arguments=null` hoặc map rỗng, ứng dụng **không chỉ rõ optional arguments**. Điều đó không đồng nghĩa queue không có cấu hình bổ sung nào: broker vẫn có thể áp dụng **DQT** và các **policy** phù hợp.

### 2.1. Optional arguments là gì?

**Optional queue arguments**, thường gọi là `x-arguments`, là bảng key/value cung cấp lúc khai báo queue. Nhiều tên bắt đầu bằng `x-`, ví dụ:

```java
Map<String, Object> arguments = Map.of(
        "x-queue-type", "classic",
        "x-message-ttl", 60_000,
        "x-max-length", 1_000
);

channel.queueDeclare(
        "lab.queue-types.limited", true, false, false, arguments);
```

Ý nghĩa đoạn mã: yêu cầu một classic queue có thời hạn lưu message và giới hạn số message **theo các cơ chế mà loại queue hỗ trợ**. `x-message-ttl` tính bằng **mili giây**; `x-max-length` là giới hạn số message, không phải thời gian và không phải giới hạn kích thước của từng message.

Map này được gửi trong thao tác **queue declaration**, không phải là body hay headers của từng message. Ngược lại, `messageId`, `contentType` và `deliveryMode` thuộc **message properties**, được truyền khi publish.

### 2.2. Bảng các argument cần nhận biết

| Argument | Mục đích thường gặp | Phạm vi và lưu ý |
|---|---|---|
| `x-queue-type` | Chọn `classic`, `quorum` hoặc `stream` | Chốt khi tạo queue; **không đổi tại chỗ** |
| `x-message-ttl` | Thời gian message được giữ trước khi hết hạn | Giá trị thường tính bằng **ms**; có thể dùng policy |
| `x-expires` | Thời gian queue không được sử dụng trước khi tự hết hạn | Khác TTL của message; có thể dùng policy |
| `x-max-length` | Giới hạn số message của queue | Cần xem cách xử lý khi đạt giới hạn; có thể dùng policy |
| `x-max-length-bytes` | Giới hạn tổng dung lượng theo chính sách áp dụng | Khác giới hạn từng message; có thể dùng policy |
| `x-overflow` | Ứng xử khi queue đạt giới hạn | Các giá trị/hành vi hỗ trợ phụ thuộc queue type |
| `x-dead-letter-exchange` | Exchange nhận message bị dead-letter | Cần thêm binding/queue nhận và quyền phù hợp |
| `x-dead-letter-routing-key` | Routing key thay thế khi dead-letter | Không tự tạo dead-letter queue |
| `x-delivery-limit` | Giới hạn số lần giao lại của quorum queue | Ý nghĩa/phạm vi tùy phiên bản; xem cấu hình quorum queues |
| `x-max-priority` | Số mức ưu tiên cho **classic priority queue** | Cố định khi khai báo; không dùng để bật priority của quorum queue |
| `x-single-active-consumer` | Chỉ một consumer active của queue tại một thời điểm | Chức năng queue/consumer, không phải chọn loại queue |

**Không phải argument nào cũng hợp lệ với mọi queue type.** Ví dụ quorum queue luôn durable, không hỗ trợ exclusive và có các khác biệt về priority, prefetch, giới hạn và dead-lettering. Stream dùng cơ chế log/offset và các tham số retention riêng. Hãy chọn queue type trước rồi mới xét tính năng cụ thể.

## 3. `x-queue-type`: chọn loại queue ngay khi tạo

Trong AMQP 0-9-1, `x-queue-type` là một optional argument trong **`queue.declare`**. Những giá trị quen thuộc:

```text
x-queue-type = classic
x-queue-type = quorum
x-queue-type = stream
```

| Loại | Đặc điểm nổi bật | Workload phù hợp | Ràng buộc/đánh đổi |
|---|---|---|---|
| **Classic** | Queue thông thường, không tự sao chép dữ liệu giữa các node | Task queue đơn giản, queue tạm khi tính năng cho phép | Không có HA qua replication như quorum |
| **Quorum** | Queue durable và replicated dựa trên cơ chế đồng thuận | Tác vụ cần an toàn dữ liệu/khả năng chịu lỗi node | Cần tài nguyên, thành viên replica và thiết kế consumer phù hợp |
| **Stream** | Append-only log, retention và đọc lại theo offset | Sự kiện throughput lớn, phân tích/replay | Khác vòng đời queue tác vụ; phải quản lý offset/retention |

**Lưu ý:** một quorum queue trên một node đơn lẻ có thể hoạt động để học cú pháp, nhưng không có khả năng chịu lỗi node nhờ nhiều replica khi chỉ có một node. Muốn đánh giá HA phải thử trong cluster thực sự có đủ node/thành viên.

### 3.1. Khai báo classic queue

```java
channel.queueDeclare(
        "lab.queue-types.classic",
        true, false, false,
        Map.of("x-queue-type", "classic"));
```

Đây là yêu cầu **tường minh** về loại classic. Nó không dựa vào DQT. Dùng khi ứng dụng thật sự cần những khả năng/đặc tính dành riêng cho classic queue và muốn hợp đồng topology độc lập với mặc định của broker.

### 3.2. Khai báo quorum queue

```java
channel.queueDeclare(
        "lab.queue-types.quorum",
        true, false, false,
        Map.of("x-queue-type", "quorum"));
```

Ở đây `durable=true`, `exclusive=false` và `autoDelete=false` là cấu hình phù hợp với quorum queue. **Không** dùng `durable=false` hoặc `exclusive=true` với quorum queue; đây không phải loại queue tạm theo connection.

Vì sao chọn quorum: trường hợp thanh toán/hóa đơn, xử lý công việc mà độ bền khi node gặp sự cố quan trọng và chấp nhận chi phí sao chép. Tuy vậy, queue không giải quyết các thao tác nghiệp vụ **exactly-once**; vẫn cần publisher confirms, consumer acknowledgements và idempotency.

### 3.3. Khai báo stream (minh họa)

```java
channel.queueDeclare(
        "lab.queue-types.stream",
        true, false, false,
        Map.of("x-queue-type", "stream"));
```

Khai báo này tạo **stream** nếu phiên bản và cấu hình RabbitMQ hỗ trợ. Dù có thể truy cập stream qua AMQP 0-9-1 với các giới hạn/tùy chọn tương ứng, **native RabbitMQ Stream Protocol** và Stream Client là cách nên đánh giá khi cần các tính năng/performance riêng của stream.

Stream không phải “classic queue bền hơn”: **đọc không hủy bản ghi ngay**, consumer tiến theo offset và dữ liệu tồn tại theo retention. Các API/consumer options cần chọn theo mô hình đó.

### 3.4. Queue type không phải phiên bản giao thức

RabbitMQ có thể hỗ trợ AMQP 0-9-1, AMQP 1.0 hoặc Stream Protocol, tùy phiên bản/cấu hình. Việc đặt `x-queue-type=quorum` **không chuyển kết nối sang AMQP 1.0**, và đặt `x-queue-type=stream` **không làm Java Client tự dùng native Stream Protocol**.

Ba lớp độc lập cần phân biệt:

```text
Ứng dụng / Client / Framework
         │  dùng giao thức hỗ trợ
         ▼
RabbitMQ exchange / routing / queue declaration
         │  x-queue-type hoặc DQT
         ▼
Queue type: classic | quorum | stream
         │  tùy cấu hình loại tài nguyên
         ▼
Lưu trữ / sao chép / retention / tiêu thụ
```

## 4. Default queue type (DQT) là gì?

**Default queue type** là **loại queue được broker lựa chọn khi client không gửi `x-queue-type`** trong khai báo queue mới. Nó giúp thay đổi hành vi mặc định theo phạm vi quản trị mà không bắt buộc mọi ứng dụng truyền loại queue một cách tường minh.

Ví dụ hai lệnh:

```java
// Không truyền x-queue-type: RabbitMQ dùng DQT hiệu lực.
channel.queueDeclare("lab.queue-types.implicit", true, false, false, null);

// Có truyền x-queue-type: loại yêu cầu rõ ràng.
channel.queueDeclare("lab.queue-types.explicit",
        true, false, false,
        Map.of("x-queue-type", "quorum"));
```

Queue `lab.queue-types.implicit` có thể là classic hoặc quorum (hoặc một loại khác mà DQT của broker hỗ trợ) tùy DQT tại thời điểm **nó được tạo mới**. Đừng chỉ nhìn `arguments=null` rồi khẳng định “queue này chắc chắn classic”.

### 4.1. DQT có những tầng cấu hình nào?

**Thứ tự cần hiểu:**

1. **Client chỉ rõ `x-queue-type`:** lựa chọn tường minh cho queue mới.
2. **Client không chỉ rõ, vhost có DQT:** dùng DQT của **virtual host**.
3. **Client không chỉ rõ và vhost không có override:** dùng **node-wide DQT** cấu hình trong `rabbitmq.conf` hoặc giá trị mặc định hiệu lực của phiên bản RabbitMQ.

```mermaid
flowchart TD
    A["Client queue.declare"] --> B{"Có x-queue-type?"}
    B -->|Có| C["Dùng type client yêu cầu"]
    B -->|Không| D{"Vhost cấu hình DQT?"}
    D -->|Có| E["Dùng vhost DQT"]
    D -->|Không| F{"Node-wide DQT?"}
    F -->|Có| G["Dùng node-wide DQT"]
    F -->|Không| H["Dùng mặc định của broker/version"]
    C --> I["Tạo queue mới với type hiệu lực"]
    E --> I
    G --> I
    H --> I
```

**Classic** là mặc định quen thuộc ở nhiều bản cài đặt RabbitMQ, nhưng cấu hình tổ chức có thể chọn quorum hoặc stream. Khi đọc code cũ không truyền `x-queue-type`, bạn **phải kiểm tra broker/vhost thực tế** thay vì suy luận loại queue từ tên gọi hoặc thư viện.

### 4.2. Cấu hình DQT bằng virtual host metadata

Nếu người quản trị muốn các queue mới ở vhost `rabbitmq_dqt_demo` mặc định là quorum, có thể tạo **vhost riêng cho bài thực hành**:

```powershell
docker exec rabbitmq-lab rabbitmqctl add_vhost rabbitmq_dqt_demo --default-queue-type quorum
docker exec rabbitmq-lab rabbitmqctl set_permissions -p rabbitmq_dqt_demo lab_student "^lab[.].*" "^lab[.].*" "^lab[.].*"
docker exec rabbitmq-lab rabbitmqctl list_vhosts name default_queue_type
```

**Chỉ thực hiện trên broker lab bạn quản lý.** Lệnh cần quyền quản trị RabbitMQ; ví dụ giả định có container `rabbitmq-lab` và user `lab_student` đã được tạo từ bài chuẩn bị môi trường. Để giữ các bài học khác không bị ảnh hưởng, **không thay DQT trên vhost `rabbitmq_lab` dùng chung**.

Với vhost đã tồn tại và do bạn kiểm soát, lệnh cập nhật metadata là:

```powershell
docker exec rabbitmq-lab rabbitmqctl update_vhost_metadata rabbitmq_dqt_demo --default-queue-type classic
```

Lệnh này **chỉ thay DQT áp dụng khi tạo queue mới về sau**, không chuyển mọi queue quorum đã có thành classic. Nếu muốn xem rõ hiệu lực, tạo **queue tên mới** trước/sau khi đổi DQT và kiểm tra type của chúng.

### 4.3. DQT cấp node trong `rabbitmq.conf`

Trong cấu hình broker, quản trị viên có thể đặt:

```ini
# Ví dụ trong rabbitmq.conf (không phải lệnh chạy ở terminal)
default_queue_type = quorum
```

Khi **vhost có DQT riêng**, vhost DQT được ưu tiên hơn node-wide DQT. Node-wide config cần được quản trị/triển khai nhất quán với kiến trúc cluster; đừng sửa tệp cấu hình hoặc restart broker đang dùng chung chỉ để thử một bài lab.

### 4.4. DQT chỉ tác động lúc tạo queue, không biến đổi queue cũ

| Thời điểm / thao tác | DQT hiệu lực | Điều gì xảy ra? |
|---|---|---|
| Tạo queue A với `arguments=null`, DQT là classic | classic | Queue A là classic |
| Đổi DQT vhost thành quorum | quorum | **Queue A vẫn là classic** |
| Tạo queue B tên mới, không gửi `x-queue-type` | quorum | Queue B là quorum |
| Tạo queue C tên mới với `x-queue-type=classic` | quorum | Queue C vẫn là classic do khai báo tường minh |
| Khai báo lại queue A với yêu cầu quorum | quorum | **Không chuyển** queue A; có thể gây lỗi khác biệt thuộc tính |

**Queue type là thuộc tính cố định khi tạo**. DQT là quy tắc chọn loại cho **lần tạo mới**, không phải công cụ di chuyển hoặc chuyển đổi queue đang chứa message.

## 5. Cấu hình nào nên nằm trong ứng dụng, cấu hình nào thuộc policy?

Một queue có nhiều optional arguments, nhưng chúng **không có cùng vòng đời**.

- **Declaration-time / immutable:** loại queue `x-queue-type`; giới hạn mức ưu tiên của **classic queue** `x-max-priority`; một số tùy chọn đặc biệt khác. Cần quyết định đúng khi tạo, không thể đổi bằng policy động sau đó.
- **Có thể được broker điều chỉnh qua policy:** ví dụ message TTL, giới hạn queue length, dead-letter exchange theo tính năng/loại queue hỗ trợ. Policy được quản trị theo **vhost và tên tài nguyên**, có thể thay đổi mà không yêu cầu sửa code mọi publisher/consumer.

| Nhu cầu | Gợi ý | Lý do |
|---|---|---|
| Cần quorum queue cho nghiệp vụ quan trọng | Khai báo rõ `x-queue-type=quorum` hoặc quản lý DQT phù hợp | Type cố định lúc queue được tạo |
| Muốn giới hạn TTL cho cả nhóm queue | **User policy**/operator policy | Có thể quản trị một lần cho nhiều queue |
| Muốn thay DLX theo vận hành | **Policy** nếu được hỗ trợ | Tránh hardcode vào ứng dụng phải redeploy |
| Cần classic priority queue với số mức xác định | `x-max-priority` khi tạo | Không phải setting động qua policy |
| Muốn đặt ngưỡng tài nguyên tối đa không cho ứng dụng tự vượt | **Operator policy** | Đặt giới hạn phía quản trị |

### 5.1. Ưu tiên giữa client argument, user policy và operator policy

Với những tham số **có thể cấu hình bằng policy**, cần phân biệt:

1. **Client-provided x-argument** thường ưu tiên hơn giá trị trùng key từ **user policy**.
2. **Operator policy** đặt giới hạn quản trị cao hơn, có thể khống chế giá trị ứng dụng/user policy.
3. Với các giới hạn số học như TTL hoặc max queue length, khi bị operator policy giới hạn, **giá trị nhỏ hơn** giữa yêu cầu ứng dụng và ngưỡng quản trị thường được áp dụng.
4. **Không áp dụng máy móc** các quy tắc tổng quát này cho mọi queue type/argument: RabbitMQ có ngoại lệ, nhất là một số tham số stream và quorum queue; hãy xem tài liệu theo phiên bản đang chạy.

Ví dụ khái niệm:

| Nguồn cấu hình | Message TTL |
|---|---:|
| Client khai báo `x-message-ttl=120000` | 120 giây |
| User policy đề xuất `message-ttl=60000` | 60 giây |
| Operator policy giới hạn `message-ttl=30000` | 30 giây |

Với những điều kiện áp dụng phù hợp, client có thể thắng user policy, nhưng **không vượt được giới hạn 30 giây** của operator policy. Các policy dùng key thường là `message-ttl`, `max-length`, `dead-letter-exchange` (không có tiền tố `x-`); client dùng các key tương ứng bắt đầu bằng `x-` trong `arguments`.

### 5.2. Không dùng policy để đổi `x-queue-type`

Ví dụ sai về mặt thiết kế: tạo classic queue hôm nay, ngày mai cấu hình user policy kiểu “queue-type=quorum” và kỳ vọng nó biến thành quorum queue. **RabbitMQ không hỗ trợ đổi queue type bằng policy.**

Để nâng từ classic sang quorum, phải tạo queue **mới** với type cần dùng, thiết kế đường định tuyến/cắt chuyển, giải quyết backlog và consumer, rồi loại bỏ queue cũ sau khi đã xác minh an toàn. Cấu hình DQT hay cơ chế kiểm tra khai báo lại mềm dẻo **không thực hiện phép chuyển dữ liệu này**.

## 6. Thực hành khai báo queue bằng RabbitMQ Java Client

Ví dụ dưới sử dụng Java 17+ và dependency `com.rabbitmq:amqp-client`. Môi trường giả định:

- RabbitMQ đang hoạt động ở `localhost:5672`.
- Virtual host `rabbitmq_lab` và user `lab_student` đã có, được cấp quyền cấu hình queue có tên bắt đầu bằng `lab.`.
- Biến môi trường `RABBITMQ_PASSWORD` chứa mật khẩu của user lab; **không ghi mật khẩu trực tiếp vào mã nguồn**.
- Nếu muốn thử DQT độc lập, có thể thay biến `RABBITMQ_VHOST` thành `rabbitmq_dqt_demo` đã được người quản trị tạo/cấp quyền theo phần 4.

### 6.1. Demo khai báo mặc định và tường minh

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.util.HashMap;
import java.util.Map;

public class QueueArgumentsLab {
    public static void main(String[] args) throws Exception {
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Chua dat RABBITMQ_PASSWORD");
        }

        String vhost = System.getenv().getOrDefault(
                "RABBITMQ_VHOST", "rabbitmq_lab");

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost(vhost);
        factory.setUsername("lab_student");
        factory.setPassword(password);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // Queue A: không gửi x-queue-type, broker chọn DQT.
            channel.queueDeclare(
                    "lab.queue-types.implicit", true, false, false, null);

            // Queue B: type được chọn rõ ràng, không phụ thuộc DQT.
            channel.queueDeclare(
                    "lab.queue-types.classic", true, false, false,
                    Map.of("x-queue-type", "classic"));

            // Queue C: quorum durable, không exclusive, không auto-delete.
            channel.queueDeclare(
                    "lab.queue-types.quorum", true, false, false,
                    Map.of("x-queue-type", "quorum"));

            // Queue D: thêm các giới hạn trực tiếp trong x-arguments.
            Map<String, Object> limits = new HashMap<>();
            limits.put("x-queue-type", "classic");
            limits.put("x-message-ttl", 60_000);
            limits.put("x-max-length", 1_000);
            channel.queueDeclare(
                    "lab.queue-types.limited", true, false, false, limits);

            System.out.println("Da khai bao queue trong vhost: " + vhost);
            System.out.println("Kiem tra type/arguments bang rabbitmqctl");
        }
    }
}
```

**Giải thích:**

1. `lab.queue-types.implicit` không có argument type: loại queue **phụ thuộc DQT khi queue được tạo mới**. Nếu queue cùng tên đã tồn tại, broker thực hiện kiểm tra tương đương khai báo thay vì tạo lại.
2. `lab.queue-types.classic` và `lab.queue-types.quorum` gửi `x-queue-type` tường minh nên không dùng DQT để chọn type khi tạo mới.
3. `lab.queue-types.limited` minh họa kiểu dữ liệu của `x-message-ttl` và `x-max-length`. Ứng dụng thực tế có thể chọn policy để quản trị những giới hạn này linh hoạt hơn.
4. Code **không xóa queue** để bảo đảm không vô tình mất message của bài khác. Nếu chạy lại trong cùng vhost, các khai báo phải tương thích với trạng thái đang có.

**Nếu thử với broker một node:** tạo quorum queue giúp hiểu khai báo và kiểm tra loại, nhưng không chứng minh chịu lỗi node qua Raft với nhiều replica. Nếu ứng dụng kết nối vào container khác, `localhost` phải được đổi thành địa chỉ RabbitMQ mà container đó truy cập được.

### 6.2. Quan sát queue type và arguments

Nếu RabbitMQ chạy trong container `rabbitmq-lab`:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name type durable arguments policy
```

Nếu đang thử DQT trong vhost riêng:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_vhosts name default_queue_type
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_dqt_demo name type durable arguments policy
```

**Cột quan trọng:**

- `type` là **loại queue thực tế**: `classic`, `quorum` hoặc `stream`.
- `arguments` cho thấy các argument của queue theo cách broker xuất ra; không nên xem `arguments` là nguồn duy nhất để đoán DQT nếu giá trị type đã có cột riêng.
- `policy` cho biết user policy đang áp dụng, nếu có. Một operator policy cũng có thể áp đặt ràng buộc và cần được kiểm tra riêng.

Trong RabbitMQ Management UI, mục **Queues and Streams** (tên có thể thay đổi theo phiên bản) cũng cho phép quan sát loại tài nguyên, properties, arguments và policies. Khi có nhiều ứng dụng khai báo cùng queue, đối chiếu cấu hình của **mọi bên** thay vì chỉ xem một client.

### 6.3. Thử thay DQT mà không làm hỏng queue cũ

Thực hiện **chỉ trên vhost lab độc lập** `rabbitmq_dqt_demo`, có quyền quản trị và quyền truy cập thích hợp:

1. Đảm bảo vhost đang có DQT `quorum`.
2. Chạy chương trình Java với `RABBITMQ_VHOST=rabbitmq_dqt_demo`; queue `lab.queue-types.implicit` được tạo với type `quorum` nếu trước đó chưa tồn tại.
3. Kiểm tra bằng `rabbitmqctl list_queues -p rabbitmq_dqt_demo name type arguments`.
4. Đổi DQT vhost thành `classic`, **không xóa** bất kỳ queue nào.
5. Khai báo một **queue tên mới**, ví dụ `lab.queue-types.implicit-after-change`, với `arguments=null`.
6. Quan sát: queue mới là classic; queue `lab.queue-types.implicit` trước đó vẫn quorum.

Để tạo queue tên mới trong bước 5, thay duy nhất tên trong lệnh khai báo, hoặc dùng ví dụ Java ngắn:

```java
channel.queueDeclare(
        "lab.queue-types.implicit-after-change",
        true, false, false, null);
```

**Đừng xóa rồi khai báo lại queue có message chỉ để thử thay DQT**: xóa queue làm mất dữ liệu chưa tiêu thụ của queue đó. Mục tiêu của bài là kiểm chứng **thay đổi mặc định cho tài nguyên mới**, không phải di chuyển queue đang hoạt động.

## 7. Spring AMQP: QueueBuilder và ảnh hưởng của DQT

Với Spring Boot và `spring-boot-starter-amqp`, ứng dụng có thể dùng `QueueBuilder` để định nghĩa queue. Spring AMQP vẫn gửi khai báo queue xuống RabbitMQ; **RabbitMQ quyết định type cuối cùng** theo argument/DQT.

### 7.1. Hai khai báo khác nhau

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class QueueTypeConfig {
    // Không có x-queue-type: RabbitMQ sử dụng DQT nếu tạo mới.
    @Bean
    Queue implicitTypeQueue() {
        return QueueBuilder.durable(
                "lab.queue-types.implicit").build();
    }

    // Có x-queue-type=quorum, tường minh trong topology.
    @Bean
    Queue explicitQuorumQueue() {
        return QueueBuilder.durable(
                "lab.queue-types.quorum").quorum().build();
    }

    // Có x-queue-type=classic, tường minh trong topology.
    @Bean
    Queue explicitClassicQueue() {
        return QueueBuilder.durable(
                "lab.queue-types.classic")
                .withArgument("x-queue-type", "classic")
                .build();
    }
}
```

Trong các phiên bản Spring AMQP hiện đại, `QueueBuilder#quorum()` là cách thuận tiện để yêu cầu quorum queue. Nếu phiên bản thư viện của bạn không có API này, có thể truyền optional argument bằng `withArgument("x-queue-type", "quorum")` khi builder hỗ trợ.

**Rủi ro quan trọng:** khi Spring `RabbitAdmin` tự khai báo topology lúc ứng dụng kết nối/khởi động, các bean `Queue` có thể khiến broker kiểm tra lại các queue cùng tên. Nếu một service dùng `quorum()` còn service khác dùng `withArgument("x-queue-type", "classic")` cho cùng tên queue, có thể nhận `PRECONDITION_FAILED`. Hãy thống nhất định nghĩa queue giữa tất cả thành phần khai báo.

### 7.2. Ví dụ ứng dụng dùng DQT theo môi trường

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: rabbitmq_lab
    username: lab_student
    password: ${RABBITMQ_PASSWORD}
```

Nếu đổi `virtual-host` sang `rabbitmq_dqt_demo` và bean không truyền `x-queue-type`, type của queue **mới** sẽ được chọn từ DQT của vhost đó. **Không có thuộc tính `spring.rabbitmq.default-queue-type` chung nào tự thay thế quy tắc DQT của broker** trong ví dụ này; cấu hình `virtual-host` chỉ cho ứng dụng biết nó đang truy cập không gian tài nguyên nào.

Trong production, tốt nhất xác định ai sở hữu **topology declaration**: ứng dụng, hạ tầng hay một công cụ triển khai riêng. Nhiều service khai báo cùng queue với các arguments khác nhau dễ dẫn đến lỗi lúc khởi động và gián đoạn consumer.

### 7.3. Optional arguments từ Spring

```java
@Bean
Queue limitedClassicQueue() {
    return QueueBuilder.durable("lab.queue-types.limited")
            .withArgument("x-queue-type", "classic")
            .withArgument("x-message-ttl", 60_000)
            .withArgument("x-max-length", 1_000)
            .build();
}
```

Đây là cách thể hiện tương đương với Java Client. Tuy nhiên, với những thiết lập như TTL, giới hạn queue hoặc DLX cần thay thường xuyên, **policy** có thể phù hợp hơn. Nếu đã hardcode `x-message-ttl` ở client, một user policy có giá trị khác có thể **không** có tác dụng như người vận hành kỳ vọng do quy tắc ưu tiên.

## 8. Khai báo lại queue và lỗi `PRECONDITION_FAILED`

RabbitMQ không tự thay loại queue hoặc toàn bộ thuộc tính chỉ vì một ứng dụng khai báo lại cùng tên.

### 8.1. Một tình huống lỗi điển hình

Giả sử queue `lab.queue-types.quorum` đã được tạo với:

```text
name         = lab.queue-types.quorum
durable      = true
exclusive    = false
autoDelete   = false
x-queue-type = quorum
```

Một ứng dụng cũ khởi động với khai báo **cùng tên** nhưng yêu cầu:

```java
// Ví dụ phản chứng: KHÔNG chạy lên queue đang có dữ liệu.
channel.queueDeclare(
        "lab.queue-types.quorum", true, false, false,
        Map.of("x-queue-type", "classic"));
```

RabbitMQ thường từ chối vì thuộc tính không tương đương và đóng **channel** với mã `406 PRECONDITION_FAILED`. Tên queue vẫn là tên cũ, và khai báo lại không thực hiện chuyển từ quorum sang classic.

Lỗi tương tự có thể xuất hiện khi một bên khai báo `durable=true`, bên còn lại `durable=false`, hoặc các thuộc tính/argument cố định khác mâu thuẫn. Đối với `x-queue-type`, RabbitMQ có **một số cơ chế tương đương khai báo lại được nới lỏng** dành cho quá trình chuyển đổi cụ thể, phụ thuộc phiên bản/cấu hình; không nên dựa vào ngoại lệ để thiết kế việc chuyển type.

### 8.2. Phân biệt với user policy

Đừng suy luận mọi thay đổi policy có thể gây `PRECONDITION_FAILED`. Một user policy về TTL/max-length được thiết kế để áp dụng động theo những khả năng của queue; trong khi **queue type** và một số argument cố định khác là phần của quyết định tại lúc tạo.

Vì vậy:

- **Đổi policy TTL** có thể thay hành vi TTL của queue phù hợp mà không cần thay loại queue.
- **Đổi DQT** chỉ ảnh hưởng loại queue được chọn khi tạo **queue mới**.
- **Đổi `x-queue-type` trong code** rồi redeclare cùng tên **không thực hiện migration** và có thể gây channel exception.

### 8.3. Hướng xử lý khi gặp lỗi

1. Ghi nhận **tên queue, vhost, tên client/service, lỗi AMQP cụ thể và thời điểm**.
2. Dùng Management UI hoặc `rabbitmqctl list_queues ... name type durable arguments` xem trạng thái queue đang tồn tại.
3. So sánh tất cả thuộc tính/arguments mà **mỗi ứng dụng đang khai báo**.
4. Kiểm tra DQT của vhost, node và các policy có hiệu lực.
5. Nếu chỉ một bên khai báo sai, sửa cấu hình đó cho khớp thiết kế đã thống nhất.
6. Nếu cần thay loại queue, **thiết kế queue mới và migration**, không xóa queue cũ một cách vội vàng.

Sau `PRECONDITION_FAILED`, channel thường không còn dùng được. Trong code lab có thể tạo **channel mới** để tiếp tục sau khi sửa lỗi, nhưng không nên dùng catch rồi lặp lại khai báo sai vô hạn.

### 8.4. Relaxed checks chỉ là công cụ hỗ trợ chuyển tiếp

Một số phiên bản RabbitMQ có cấu hình `quorum_queue.property_equivalence.relaxed_checks_on_redeclaration` để nới kiểm tra loại queue trong một kịch bản chuyển đổi từ client cũ vẫn yêu cầu classic sang quorum đã tồn tại. Cơ chế đó **không chuyển đổi dữ liệu classic thành quorum**, không làm mọi kiểu khác biệt đều được chấp nhận và không thay thế quá trình thống nhất topology.

Chỉ quản trị viên đã hiểu phạm vi, phiên bản và rủi ro nên bật cấu hình này trong **giai đoạn chuyển tiếp có kế hoạch**. Bài lab không yêu cầu thay đổi cấu hình đó.

## 9. Tình huống sử dụng và thiết kế queue type

### Tình huống A — Tác vụ xử lý ảnh không cần replica trên nhiều node

Ứng dụng gửi việc tạo thumbnail; queue có nhiều worker cạnh tranh và hệ thống chấp nhận khôi phục lại một số job khi node gặp sự cố theo hợp đồng đã xác định.

**Gợi ý:** classic queue có thể phù hợp nếu không có yêu cầu replication/HA ở mức queue. Vẫn cần xác nhận consumer đúng thời điểm, cơ chế retry và idempotency đối với các tác vụ có tác dụng phụ.

### Tình huống B — Lập hóa đơn cần độ bền và chịu lỗi node

Publisher tạo lệnh xử lý hóa đơn, consumer có thể mất kết nối hoặc một node broker bị hỏng. Yêu cầu là bảo vệ dữ liệu bằng replication ở cấp queue trong cluster phù hợp.

**Gợi ý:** quorum queue; khai báo `x-queue-type=quorum` hoặc đặt DQT có chủ đích, chạy trên cluster đủ node/thành viên, dùng publisher confirms, consumer acknowledgements, giới hạn redelivery và idempotency để tránh lập hóa đơn hai lần.

### Tình huống C — Nhiều nhóm phân tích cần đọc lại lịch sử sự kiện

Analytics và audit cần tiêu thụ độc lập các record trong một khoảng thời gian có thể replay.

**Gợi ý:** RabbitMQ stream với retention và offset; dùng client/giao thức phù hợp. Không dùng classic/quorum queue thông thường rồi kỳ vọng consumer mới đọc lại mọi message đã ack.

### Tình huống D — Đổi mặc định queue của một nhóm ứng dụng

Nhiều ứng dụng legacy vẫn gọi `queueDeclare(..., null)`. Nhóm vận hành muốn các queue **mới** trên một vhost dành riêng được tạo là quorum, mà không sửa ngay tất cả client.

**Gợi ý:** cấu hình **vhost DQT=quorum**, kiểm tra các ứng dụng có tương thích với quorum, và quan sát type các queue mới. **Không** giả định các queue classic đang có sẽ được chuyển loại; cần kế hoạch migration riêng nếu muốn thay queue cũ.

## 10. Checklist vận hành và bảo mật

Trước khi chọn DQT và optional arguments cho một ứng dụng Java/Spring AMQP, hãy xác nhận:

1. **Ai tạo queue?** Một service duy nhất, hạ tầng hay nhiều service cùng redeclare?
2. **Queue có cần tồn tại lâu dài không?** Xem `durable`, `exclusive`, `autoDelete` và các ràng buộc của type.
3. **Loại queue có phù hợp workload không?** Classic cho tình huống đơn giản; quorum cho replication; stream cho retention/replay.
4. **Ứng dụng có gửi `x-queue-type` không?** Nếu không, xác minh DQT của vhost/node và queue `type` thực tế.
5. **Các optional arguments có phải khai báo một lần không?** Loại queue và ưu tiên classic cần được chọn khi tạo.
6. **Có policy/operator policy nào đang áp dụng không?** Kiểm tra thứ tự ưu tiên, ngoại lệ và giới hạn tài nguyên.
7. **TTL, DLX và overflow có đúng nhu cầu nghiệp vụ không?** Hết hạn/giới hạn có thể dẫn tới dead-letter hoặc loại bỏ message tùy cấu hình.
8. **Độ tin cậy đã có đủ các lớp?** Publisher confirms, consumer acknowledgements, retry/dead-letter và idempotency phải được thiết kế riêng.
9. **Có giới hạn tải không?** Prefetch, concurrency, max-length, disk/memory alarms, backpressure và giám sát queue depth.
10. **Có đủ quyền và bảo mật không?** Vhost, `configure/write/read`, TLS, secret management và giới hạn quyền thao tác quản trị DQT/policy.
11. **Có quy trình thay đổi không?** Không chuyển queue type bằng cách sửa `x-queue-type` trên tài nguyên đã tồn tại; cần tạo queue mới, kế hoạch routing, xử lý backlog và rollback.

Một queue có thể được tạo thành công nhưng vẫn không phù hợp nghiệp vụ. Ví dụ, thay DQT sang quorum mà không đo throughput/latency hoặc chưa kiểm tra các tùy chọn mà client hiện dùng có thể gây lỗi runtime, chi phí tài nguyên hoặc sai giả định về consumer behavior.

## 11. Bài tập tự kiểm tra

### Bài 1 — Dự đoán DQT

Broker có node-wide DQT=classic; vhost `rabbitmq_dqt_demo` có DQT=quorum. Client trên vhost đó khai báo:

```java
channel.queueDeclare("lab.queue-types.a", true, false, false, null);
channel.queueDeclare("lab.queue-types.b", true, false, false,
        Map.of("x-queue-type", "classic"));
```

**Câu hỏi:** với giả định cả hai queue chưa tồn tại, type thực tế là gì?

**Đáp án:** A là **quorum** vì vhost DQT ưu tiên hơn node-wide; B là **classic** vì client yêu cầu tường minh.

### Bài 2 — Thay DQT có chuyển loại queue cũ không?

Queue A đã được tạo là classic. Sau đó quản trị viên đổi vhost DQT=quorum nhưng không xóa queue A. Một ứng dụng khai báo queue mới B không gửi `x-queue-type`.

**Đáp án:** A vẫn classic; B là quorum nếu type mới được broker hỗ trợ và khai báo hợp lệ. DQT chỉ áp dụng lúc tạo queue mới.

### Bài 3 — Vì sao đổi sang quorum gây lỗi khi khởi động?

Ứng dụng Billing V1 đã tạo queue `billing.jobs` với `x-queue-type=classic`. Billing V2 bắt đầu khai báo cùng queue với `x-queue-type=quorum`.

**Đáp án:** Hai khai báo không tương đương; có thể gây `406 PRECONDITION_FAILED` và đóng channel. Cần kế hoạch queue mới/migration, không kỳ vọng code tự đổi type.

### Bài 4 — Chọn policy hay khai báo client

Nhóm vận hành muốn thay `message TTL` của hàng chục queue khi điều chỉnh tải, nhưng các ứng dụng đã hardcode `x-message-ttl`. Có nên tiếp tục thay TTL trong từng service?

**Gợi ý:** cân nhắc chuyển quyền quản lý TTL sang **policy** với phương án xử lý x-arguments đang được client khai báo; nếu client vẫn hardcode cùng key, user policy có thể không ghi đè như mong muốn. Operator policy có thể áp đặt giới hạn theo cơ chế phù hợp.

### Bài 5 — Chọn queue type theo nghiệp vụ

Ghép nhu cầu với loại tài nguyên:

- Cần worker chia nhau job, không đòi replicate qua nhiều node.
- Cần job durable, replicated để chịu lỗi node.
- Cần consumer đọc lại event log theo offset trong phạm vi retention.

**Đáp án gợi ý:** lần lượt classic, quorum, stream. Trong thực tế cần kiểm tra thêm throughput, số node, tải và thời gian lưu giữ.

## 12. Câu hỏi ôn tập nhanh

**Câu 1.** `arguments=null` trong `queueDeclare` luôn có nghĩa classic queue?

**Đáp án:** Không. Nếu queue chưa tồn tại, RabbitMQ dùng DQT hiệu lực của vhost/node/broker khi client không chỉ rõ type.

**Câu 2.** `x-queue-type=quorum` có làm exchange thành quorum hoặc đổi giao thức AMQP không?

**Đáp án:** Không. Đây là argument của queue; exchange type và wire protocol độc lập.

**Câu 3.** Đổi `default_queue_type` có chuyển các queue đã có sang loại mới không?

**Đáp án:** Không. Queue type là thuộc tính được quyết định lúc tạo.

**Câu 4.** Có thể cấu hình `x-queue-type` bằng một user policy động để đổi queue cũ không?

**Đáp án:** Không. Queue type không phải setting thay được bằng policy.

**Câu 5.** Cả client và user policy đặt message TTL khác nhau; ai thường ưu tiên?

**Đáp án:** Với tham số áp dụng được theo quy tắc thông thường, client-provided x-argument ưu tiên hơn user policy; operator policy có thể đặt giới hạn cao hơn. Kiểm tra ngoại lệ theo queue type/phiên bản.

**Câu 6.** Khi queue đã là quorum, khai báo lại tường minh là classic có tự chuyển queue không?

**Đáp án:** Không. Thường bị từ chối khi các thuộc tính không tương đương, trừ trường hợp cấu hình nới kiểm tra cụ thể; trong mọi trường hợp không có migration dữ liệu chỉ bằng redeclare.

**Câu 7.** Quorum queue có làm ứng dụng khỏi cần publisher confirms và idempotency không?

**Đáp án:** Không. Replication bảo vệ một phần dữ liệu trên broker; trạng thái publish chưa rõ kết quả và redelivery vẫn có thể gây xử lý lặp.

## 13. Tài liệu tham khảo

Để kiểm tra các khác biệt theo phiên bản đang sử dụng, tham khảo tài liệu chính thức:

- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): optional arguments, khai báo lại và tính tương đương.
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts): DQT theo vhost, node-wide DQT và metadata.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): user policies, operator policies và thứ tự ưu tiên.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): đặc tính, giới hạn và khai báo quorum.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): khai báo stream và mô hình offset/retention.

## 14. Tổng kết

**Optional arguments** là các tham số bổ sung trong `queue.declare`. `x-queue-type` chọn loại tài nguyên lưu trữ **classic**, **quorum** hoặc **stream** khi queue được tạo. Nếu client không truyền argument đó, RabbitMQ dùng **default queue type** hiệu lực của virtual host/node/broker. **DQT chỉ áp dụng cho queue mới**, không đổi loại queue đã tồn tại.

Hãy đặt cấu hình cố định như queue type đúng ở **thời điểm khai báo**; ưu tiên **policy/operator policy** khi cần quản lý động những tùy chọn được hỗ trợ như TTL, dead-letter và giới hạn queue. Khi mở rộng hệ thống RabbitMQ với Java hoặc Spring AMQP, cần thống nhất topology giữa các service, tránh `PRECONDITION_FAILED`, thiết kế migration khi đổi loại queue và kết hợp publisher confirms, consumer acknowledgements, retry/dead-letter, idempotency, giới hạn tải, bảo mật và giám sát cụm.
