# basic.qos và phạm vi áp dụng theo consumer, channel

## Mục tiêu học tập

Sau khi học xong, bạn có thể:

- Giải thích vì sao `basic.qos` là cơ chế **điều tiết delivery chưa được xác nhận** từ RabbitMQ tới consumer, không phải giới hạn độ dài queue hoặc tốc độ publisher.
- Phân biệt ba đối tượng **connection**, **channel** và **consumer subscription**, đặc biệt khi **nhiều consumer cùng chia sẻ một channel**.
- Hiểu sự khác nhau giữa phạm vi `prefetch_count` trong **đặc tả AMQP 0-9-1** và cách RabbitMQ áp dụng **riêng cho mỗi consumer** với `global=false`.
- Nhận biết ý nghĩa `global=true` trên những broker cũ được phép dùng, cũng như thay đổi **RabbitMQ 4.3: global/per-channel QoS bị deprecated và vô hiệu hóa mặc định**.
- Sử dụng đúng các overload `channel.basicQos(...)` của RabbitMQ Java Client và cấu hình prefetch trong **Spring AMQP Simple/Direct listener containers**.
- Dự đoán số delivery unacked, giải thích ACK/NACK, prefetch bằng 0, default prefetch, sự khác nhau giữa `basic.consume` và `basic.get`, cũng như một số giới hạn thực tế của quorum queue.
- Kiểm tra hoạt động bằng ví dụ Java/Spring, CLI, failure scenarios, bài tập và checklist điều chỉnh tải.

## 1. Tại sao phạm vi của `basic.qos` quan trọng?

Giả sử một dịch vụ xử lý ảnh nhận thông điệp từ RabbitMQ. Hai queue:

```text
lab.qos.resize
lab.qos.watermark
```

Ứng dụng tạo **một connection**, **một channel**, sau đó đăng ký **hai consumer** trên channel đó. Developer gọi:

```java
channel.basicQos(5);
```

Câu hỏi quan trọng: **tối đa năm delivery unacked cho cả hai consumer cộng lại, hay năm delivery cho mỗi consumer?**

Đối với RabbitMQ, với `global=false` mặc định, **mỗi consumer mới thường có cửa sổ năm delivery outstanding độc lập**, vì vậy trên channel có thể có khoảng **mười delivery unacked** nếu cả hai consumer đã nhận đủ việc.

```mermaid
flowchart LR
    Q1[("Queue resize")] -->|"tối đa 5 unacked"| C1["Consumer resize"]
    Q2[("Queue watermark")] -->|"tối đa 5 unacked"| C2["Consumer watermark"]
    subgraph CH["Channel A: basic.qos(5), global=false"]
      C1
      C2
    end
    C1 --> W1["Xử lý resize"]
    C2 --> W2["Xử lý watermark"]
```

Đó là điểm khác biệt quan trọng so với cách diễn giải thường thấy trong **đặc tả AMQP 0-9-1**, nơi một prefetch limit có thể được hiểu là **chia sẻ trên channel**.

**Ghi nhớ ngay từ đầu:** trong RabbitMQ hiện đại, hãy **thiết kế theo per-consumer prefetch**. Không mặc định rằng hai consumer trong cùng một channel chia chung con số `prefetch_count`.

## 2. Phân biệt connection, channel, consumer và delivery

### 2.1. Connection

`Connection` là kết nối AMQP tới broker. Một ứng dụng Java có thể tái sử dụng connection cho nhiều channel; không nên tạo một TCP connection mới cho mỗi message.

### 2.2. Channel

`Channel` là kênh AMQP logic bên trong connection. Nó có vòng đời, trạng thái riêng và không gian **delivery tag** dành cho acknowledgements. Một channel có thể dùng để đăng ký một hoặc nhiều consumer.

### 2.3. Consumer subscription

`basic.consume` đăng ký một consumer trên queue; broker phản hồi thông tin đăng ký/`consumerTag`, rồi có thể đẩy message tới consumer đó. Hai `basicConsume` trên cùng một channel **vẫn là hai subscriptions**, không phải một consumer duy nhất.

### 2.4. Delivery

Mỗi lần message được broker đẩy tới một consumer là một **delivery**. Trong chế độ manual ACK, delivery có thể:

- Đã giao nhưng **chưa ACK** (outstanding/unacked).
- Được ACK khi nghiệp vụ hoàn tất.
- Bị NACK/reject với quyết định requeue hoặc dead-letter phù hợp.
- Được giao lại sau khi consumer/channel mất kết nối khi còn unacked.

```mermaid
flowchart TD
    CN["Connection 1"] --> CHA["Channel A"]
    CN --> CHB["Channel B"]
    CHA --> CA["Consumer A1 trên queue X"]
    CHA --> CB["Consumer A2 trên queue Y"]
    CHB --> CC["Consumer B1 trên queue X"]
    CA --> D1["Delivery tag theo Channel A"]
    CB --> D2["Delivery tag theo Channel A"]
    CC --> D3["Delivery tag theo Channel B"]
```

**Quan hệ đáng chú ý:** hai consumer A1 và A2 dùng **chung delivery-tag space trên Channel A**, nhưng RabbitMQ có thể áp dụng **prefetch per-consumer** cho từng consumer. Consumer B1 trên Channel B có không gian delivery tag khác.

| Khái niệm | Phạm vi | Có thể có nhiều trong một connection? | Liên hệ với prefetch/ACK |
|---|---|:---:|---|
| Connection | TCP/AMQP connection | Không áp dụng | Bao nhiều channel, heartbeat |
| Channel | Kênh logic AMQP | Có | QoS được cấu hình qua `basic.qos`, delivery tag gắn với channel |
| Consumer | Một `basic.consume` registration | Có | Với `global=false`, RabbitMQ cấp prefetch riêng theo consumer |
| Delivery | Một message được giao | Có | Dùng tag đúng channel để ACK/NACK |

## 3. Giao thức `basic.qos` và các tham số

Trong AMQP 0-9-1, một lệnh `basic.qos` có những trường:

```text
basic.qos
  prefetch-size  : long
  prefetch-count : short
  global         : bit
```

Đối với RabbitMQ, **`prefetch-count` là giá trị cần dùng để giới hạn số delivery chưa ACK**. Trường `prefetch-size` thuộc cấu trúc giao thức nhưng không nên dùng như một công cụ kiểm soát số byte tiêu thụ thay cho giới hạn bộ nhớ trong ứng dụng.

### 3.1. Trong RabbitMQ Java Client

```java
channel.basicQos(10);             // Count=10, global=false.
channel.basicQos(10, false);      // Tương đương: count=10, global=false.
channel.basicQos(0, 10, false);   // prefetchSize=0, count=10, global=false.
```

Các overload này đều làm rõ **prefetch count** theo cách dùng phổ biến. `prefetchSize=0` trong ví dụ không có nghĩa kích thước mỗi message phải bằng 0 byte.

| Java API | Count | Global | Diễn giải trong RabbitMQ |
|---|---:|:---:|---|
| `basicQos(1)` | 1 | false | Tối đa một delivery chưa ACK trên mỗi consumer theo cấu hình |
| `basicQos(10)` | 10 | false | Tối đa mười delivery chưa ACK trên mỗi consumer |
| `basicQos(10,false)` | 10 | false | Tương tự overload một tham số |
| `basicQos(0)` | 0 | false | Không giới hạn count bằng cơ chế prefetch này |
| `basicQos(10,true)` | 10 | true | **Global/per-channel QoS cũ**: không dùng mặc định trên RabbitMQ 4.3+ |

**Quan trọng:** `basicQos(0)` không có nghĩa *“broker ngừng giao message”*. Nó là giá trị **không giới hạn prefetch count**; vẫn có thể tồn tại giới hạn từ queue type, broker hoặc tài nguyên hệ thống.

### 3.2. Có cần gọi trước `basic.consume`?

Để kết quả dễ dự đoán, **gọi `basicQos(...)` trước khi đăng ký consumer**:

```java
try (Channel channel = connection.createChannel()) {
    channel.basicQos(8);

    channel.basicConsume(
            "lab.qos.resize",
            false, // manual ACK
            deliverCallback,
            cancelCallback);

    // Giữ channel/connection mở trong lifecycle của service.
}
```

Với RabbitMQ, giới hạn per-consumer thường được **áp dụng tới mỗi consumer mới** đăng ký sau khi thiết lập `basic.qos`. Không nên tự suy rằng gọi `basicQos` lúc runtime sẽ **ngay lập tức thu hồi các delivery đã được broker giao**.

### 3.3. Vì sao manual ACK có liên quan trực tiếp?

`prefetch_count` tính những delivery **chưa được ACK**. Với AMQP `autoAck=true` (no-ack), broker không cần đợi ACK cho từng delivery, nên cơ chế này **không bảo vệ consumer trước việc bị đẩy vô hạn theo cùng cách**.

**Phân biệt trong Spring:** `acknowledge-mode: auto` là **container ACK sau khi listener thành công theo chính sách**; khác với AMQP `autoAck=true`. Trong Spring, `acknowledge-mode: none` mới là no-ack ở tầng AMQP.

### 3.4. `prefetch-size` và giới hạn payload

Đặc tả có trường `prefetch-size`, song các tài liệu hướng dẫn RabbitMQ phổ biến tập trung vào **prefetch count**. Để bảo vệ bộ nhớ khi body lớn:

1. Đặt `prefetch-count` hữu hạn.
2. Hạn chế kích thước message ở **publisher/consumer** theo contract.
3. Giới hạn số công việc xử lý song song và byte lưu trong hàng đợi nội bộ.
4. Khi payload rất lớn, cân nhắc gửi **reference tới object storage** thay vì nhét trực tiếp nhiều MB trong message.

Không dùng `prefetch-size` như một “rate limit chính xác bằng byte” khi chưa kiểm chứng hỗ trợ của broker/client.

## 4. AMQP 0-9-1 so với cách RabbitMQ áp dụng `global=false`

Theo [RabbitMQ Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch), RabbitMQ chủ động điều chỉnh cách áp dụng phạm vi QoS so với AMQP 0-9-1 nhằm giảm chi phí phối hợp giữa queue và channel, đặc biệt khi nhiều queue nằm trên các node khác nhau.

| Mô hình | `basic.qos` với `global=false` trong tình huống nhiều consumer cùng channel |
|---|---|
| Diễn giải AMQP 0-9-1 nguyên bản | Một prefetch count **chia sẻ trên channel** |
| RabbitMQ | Prefetch count được **áp dụng riêng cho mỗi consumer mới trên channel** |

### 4.1. Một consumer trên một channel

```java
channel.basicQos(4);
channel.basicConsume("lab.qos.resize", false, callback, cancelCallback);
```

Nếu queue có nhiều việc và consumer đang chạy:

```text
Channel A
  Consumer Resize: tối đa khoảng 4 delivery unacked
```

Trường hợp này khá dễ hiểu: một consumer nhận 4 message, ACK một message thì broker có thể gửi thêm để duy trì cửa sổ.

### 4.2. Hai consumer cùng một channel, mỗi bên một queue

```java
channel.basicQos(4); // global=false
channel.basicConsume("lab.qos.resize", false, resizeCallback, cancelCallback);
channel.basicConsume("lab.qos.watermark", false, watermarkCallback, cancelCallback);
```

Trong RabbitMQ:

```text
Channel A, prefetch=4
  Consumer Resize  : unacked tối đa 4
  Consumer Watermark: unacked tối đa 4

Tổng unacked trên Channel A: có thể lên tới khoảng 8.
```

**Cửa sổ per-consumer không đồng nghĩa ACK theo consumer.** Khi cả hai callback dùng chung Channel A, lệnh `channel.basicAck(tag,true)` có thể xác nhận **mọi delivery outstanding có tag ≤ tag trên chính channel**, bất kể chúng tới từ consumer nào.

### 4.3. Hai consumer cùng một queue

```java
channel.basicQos(4);
channel.basicConsume("lab.qos.resize", false, callback1, cancel1);
channel.basicConsume("lab.qos.resize", false, callback2, cancel2);
```

Đây là **hai competing consumers trên cùng queue**. Chúng chia nhau các delivery, không tự nhận hai bản sao của mỗi message. Mỗi consumer có thể giữ tối đa 4 unacked trong cấu hình per-consumer, nên tổng có thể lên tới khoảng 8.

Nếu Billing và Notification đều cần **nhận mọi event**, phải có queue/binding riêng cho từng consumer group, không phải chỉ mở hai `basicConsume` trên cùng queue.

### 4.4. Hai channel độc lập trên cùng connection

```java
try (Channel channelA = connection.createChannel();
     Channel channelB = connection.createChannel()) {
    channelA.basicQos(4);
    channelB.basicQos(2);
    channelA.basicConsume("lab.qos.resize", false, callbackA, cancelA);
    channelB.basicConsume("lab.qos.watermark", false, callbackB, cancelB);
}
```

Trong mô hình này:

- Channel A có một consumer, tối đa khoảng 4 outstanding.
- Channel B có một consumer, tối đa khoảng 2 outstanding.
- Tổng có thể lên tới khoảng 6; **không có prefetch count mặc định chia chung toàn connection**.
- Delivery tags của A và B thuộc **hai không gian độc lập**; một tag `1` ở A và một tag `1` ở B **không chỉ cùng một delivery**.

**ACK đúng channel:** nhận trên A thì ACK trên A. Nếu gửi ACK bằng B, có thể bị `PRECONDITION_FAILED - unknown delivery tag` hoặc tệ hơn ACK nhầm delivery B nếu tag đó hợp lệ trên B.

## 5. `global=true`: per-channel QoS cũ và thay đổi từ RabbitMQ 4.3

Một số đoạn mã cũ có dạng:

```java
channel.basicQos(15, true);
```

Trong các phiên bản RabbitMQ **còn hỗ trợ và đã cho phép cơ chế này**, `global=true` đặt hạn mức **unacked tổng cho channel** thay vì cấp riêng theo từng consumer.

### 5.1. Semantics trên broker cũ/được cấu hình hỗ trợ

Ví dụ tài liệu RabbitMQ:

```java
channel.basicQos(10, false); // Mỗi consumer tối đa 10.
channel.basicQos(15, true);  // Toàn channel tối đa 15.

channel.basicConsume("lab.qos.resize", false, callbackA, cancelA);
channel.basicConsume("lab.qos.watermark", false, callbackB, cancelB);
```

Khi cả hai giới hạn tồn tại, RabbitMQ áp dụng **hai điều kiện độc lập**:

```text
Consumer Resize    : unacked ≤ 10
Consumer Watermark : unacked ≤ 10
Channel A tổng     : unacked ≤ 15

Ví dụ:
  Resize giữ 10 + Watermark giữ 5  → hợp lệ.
  Resize giữ 10 + Watermark giữ 10 → vượt hạn mức channel.
```

Broker chỉ gửi thêm khi các điều kiện liên quan **đều còn credit**. Phạm vi channel rộng hơn đòi hỏi phối hợp giữa channel và nhiều queue, có thể làm chậm throughput.

### 5.2. Không dùng `global=true` làm cấu hình mặc định hiện nay

**Từ RabbitMQ 4.3, global/per-channel QoS là tính năng deprecated và bị vô hiệu hóa theo mặc định.** Ví dụ trên **chỉ có ý nghĩa minh họa legacy** khi broker được phép sử dụng rõ ràng tính năng này.

Với ứng dụng mới:

```java
// NÊN: per-consumer QoS
channel.basicQos(10, false);
```

Tránh:

```java
// KHÔNG đề xuất cho RabbitMQ 4.3+ mặc định.
channel.basicQos(10, true);
```

Nếu nâng cấp từ broker cũ có `global=true`, hãy rà soát Java Client/Spring factory đang cấu hình global QoS, chuyển về **per-consumer prefetch**, rồi đo lại số consumer, peak unacked, throughput và mức sử dụng tài nguyên.

Không tự suy luận broker cũ vẫn chạy code tương tự sau nâng cấp. Đối chiếu phiên bản và [RabbitMQ Deprecated Features](https://www.rabbitmq.com/docs/deprecated-features) để quyết định kế hoạch migration.

### 5.3. Vì sao không có công thức đơn giản chuyển 15 global thành 15 per-consumer?

Nếu channel cũ có hai consumer và global prefetch 15, tổng delivery outstanding **bị giới hạn gần 15**. Chuyển thành `basicQos(15,false)` cho từng consumer có thể cho phép **tổng gần 30**:

| Thiết kế | Giới hạn mỗi consumer | Giới hạn tổng channel | Trần unacked tổng có thể xảy ra |
|---|---:|---:|---:|
| Legacy `basicQos(15,true)` | Không thiết lập riêng | 15 | 15 |
| New `basicQos(15,false)` + 2 consumer | 15 | Không có hạn mức global riêng | 30 |
| New `basicQos(7,false)` + 2 consumer | 7 | Không có hạn mức global riêng | 14 |

Đặt prefetch 7 chỉ là một phép **ước lượng giới hạn tổng** và có thể giảm throughput của consumer nhanh trong khi consumer khác nhàn rỗi. Hãy lựa chọn per-consumer count **theo năng lực xử lý thực tế**, không chỉ chia đều hạn mức cũ rồi coi là tương đương.

## 6. Khi nào giá trị QoS được áp dụng, và khi nào không?

### 6.1. Thiết lập trước hoặc sau khi consumer đăng ký

Với `global=false`, tài liệu RabbitMQ mô tả prefetch được **áp dụng riêng cho mỗi consumer mới** trên channel. Cách dễ đọc, dễ vận hành nhất:

```java
Channel channel = connection.createChannel();
channel.basicQos(8);
String consumerTag = channel.basicConsume(
        "lab.qos.resize", false, onDelivery, onCancel);
```

Khi ứng dụng đổi giá trị trong lúc consumer đang có unacked deliveries:

- Những delivery đã được broker giao **không tự biến mất** chỉ vì prefetch vừa giảm.
- ACK/NACK và giao delivery là bất đồng bộ nên có thể có **race**: số unacked đang quan sát tạm cao hơn giá trị mới.
- Không nên dựa vào cách thay đổi một lời gọi `basicQos` để lập tức cập nhật tất cả consumer đang chạy nếu không biết semantics của client/container cụ thể.
- Với thay đổi cấu hình lớn, dùng **đợt rollout có kiểm soát**, hủy/re-create subscription hoặc restart listener container khi phù hợp, rồi đo consumer count và unacked.

**Ví dụ:** consumer đang giữ 15 delivery unacked; bạn hạ mức đích xuống 5. Việc thay đổi cấu hình không đồng nghĩa broker thu hồi ngay 10 message đang in-flight. Ứng dụng phải xử lý/ACK các delivery đã được nhận, hoặc để vòng đời connection/channel xử lý requeue khi đóng theo chính sách.

### 6.2. Prefetch mặc định của RabbitMQ

RabbitMQ có thể áp dụng **default consumer prefetch** nếu client không tự quy định. Đây là **cấu hình của broker**, không phải một giá trị cố định cho mọi hệ thống.

Ví dụ `advanced.config` từ tài liệu RabbitMQ:

```erlang
[
  {rabbit, [
    {default_consumer_prefetch, {false, 250}}
  ]}
].
```

Ở ví dụ này:

- `false` là lựa chọn phạm vi per-consumer.
- `250` là ví dụ **giới hạn mặc định** khi consumer không đưa prefetch riêng.
- Không thể từ ví dụ đó kết luận **mọi broker RabbitMQ đều mặc định 250**.
- Không sửa cấu hình broker trong bài thực hành; đây là thông tin giải thích hành vi khi client không thiết lập QoS.

**Thứ tự kiểm tra khi thấy số liệu khác dự kiến:** xác định Java Client/Spring container đã gọi `basicQos` chưa, cấu hình broker có default prefetch không, có quorum queue cap không, và số consumer thực tế là bao nhiêu.

### 6.3. Default trong Spring AMQP là một nguồn khác

Theo tài liệu Spring AMQP, **listener container hiện đại có default prefetch count 250 từ Spring AMQP 2.0**, trừ khi được thay đổi bằng property/factory. Đây là **mặc định của framework**, khác với **ví dụ cấu hình mặc định của broker** ở trên.

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        prefetch: 16
```

Cấu hình `prefetch: 16` giúp ứng dụng **đưa ra quyết định rõ ràng** thay vì phụ thuộc default. Trong thực tế, kiểm tra loại listener container và factory được `@RabbitListener` dùng: `SimpleMessageListenerContainer` và `DirectMessageListenerContainer` không có cùng toàn bộ thuộc tính concurrency.

### 6.4. `basic.get` không bị chi phối bởi prefetch như `basic.consume`

`basic.get` là API polling/pull một message cho mỗi lời gọi. RabbitMQ xác nhận rằng **QoS prefetch không có tác dụng với những message lấy bằng `basic.get`**, ngay cả khi dùng manual acknowledgement.

```java
channel.basicQos(2);

GetResponse first = channel.basicGet("lab.qos.resize", false);
GetResponse second = channel.basicGet("lab.qos.resize", false);

// Không được mặc định basic.qos đã bảo vệ một vòng basic.get
// polling liên tục khỏi tích lũy rất nhiều unacked.
```

Đó là một lý do nên dùng **`basic.consume`** cho luồng xử lý dài hạn thay vì polling nhanh và dựa vào prefetch để tiết chế số outstanding.

### 6.5. AMQP 0-9-1 khác RabbitMQ Stream Protocol

Bài tập này nói về `basic.qos` của **AMQP 0-9-1**. RabbitMQ Streams và Super Streams với **RabbitMQ Stream Protocol** có khái niệm offset, credit/consumer flow, retention và cách replay riêng.

Không dùng `channel.basicQos(10)` như một cấu hình chung cho mọi client stream, và không suy từ `basic.get` sang stream offsets. Nếu hệ thống dùng AMQP 1.0 hoặc Stream Protocol, hãy đọc tài liệu của **giao thức/client đó**.

## 7. Quan hệ giữa prefetch, ACK và delivery tag

Mỗi consumer có thể có giới hạn **số delivery chưa ACK**, nhưng lệnh ACK của AMQP được gửi **trên channel nhận delivery**.

### 7.1. ACK đúng tag, đúng channel

```java
DeliverCallback onDelivery = (consumerTag, delivery) -> {
    long deliveryTag = delivery.getEnvelope().getDeliveryTag();

    // Xác nhận xử lý chỉ sau khi công việc thực sự hoàn tất.
    processAndCommit(delivery);
    channel.basicAck(deliveryTag, false);
};
```

`processAndCommit` là hàm nghiệp vụ minh họa. Khi triển khai, phải xử lý exception đúng loại, rollback transaction khi lỗi và có kế hoạch retry/DLQ. Không bỏ qua lỗi rồi ACK tất cả delivery.

### 7.2. Vì sao `multiple=true` có thể phá ranh giới giữa các consumer?

Giả sử hai consumer cùng Channel A:

```text
Channel A
  Resize consumer  : nhận tag=21, đang xử lý 3 giây
  Watermark consumer: nhận tag=22, đã xử lý 100 ms

Watermark gọi: basicAck(22, true)
```

Nếu tag 21 vẫn outstanding trên Channel A, broker sẽ ACK **cả tag 21 và 22**, dù Resize chưa commit. `multiple=true` chỉ biết **channel và delivery tag**, không biết consumer nào hay transaction nào đã hoàn tất.

**Cách an toàn thông thường:**

```java
channel.basicAck(deliveryTag, false);
```

ACK một delivery khi nó đã hoàn tất. Nếu muốn ACK tích lũy để tối ưu, cần một coordinator theo **prefix liên tục các delivery đã hoàn tất** trên channel. Không gửi ACK multiple từ nhiều worker hoàn tất khác thứ tự.

### 7.3. Prefetch không cho biết message ID

| Giá trị | Phạm vi | Dùng cho |
|---|---|---|
| Prefetch count | Consumer theo `global=false` của RabbitMQ | Số outstanding được phép |
| Consumer tag | Consumer subscription | `basic.cancel`, tracing consumer |
| Delivery tag | Channel | `basicAck`, `basicNack` |
| Event ID/message ID | Hợp đồng ứng dụng | Deduplication, correlation |
| Publish confirm sequence number | Publisher channel | Tương quan publisher confirms |

Không lưu `deliveryTag` vào database để chống trùng: khi message bị redeliver qua channel mới, tag có thể khác; các channel độc lập có thể cùng tag số 1. Sử dụng **`eventId` hoặc khóa nghiệp vụ ổn định**.

### 7.4. Window dịch chuyển thế nào?

Một consumer đặt prefetch=3:

```text
T0: RabbitMQ giao tags 5, 6, 7
    outstanding {5,6,7} → credit còn lại = 0

T1: 6 hoàn tất, basicAck(6,false)
    outstanding {5,7} → credit có thể tăng lên 1

T2: RabbitMQ giao tag 8
    outstanding {5,7,8} → credit = 0

T3: 5 bị reject không requeue
    outstanding {7,8} → slot được giải phóng

T4: RabbitMQ giao tag 9 nếu queue còn ready
    outstanding {7,8,9}
```

**Không có nghĩa** tags 5, 6, 7 là ID message vĩnh viễn; đó chỉ là delivery tag trên channel ở thời điểm minh họa.

### 7.5. Prefetch và consumer ACK timeout

RabbitMQ có cơ chế **delivery acknowledgement timeout** trong các phiên bản/cấu hình hỗ trợ. Nếu delivery nằm unacked vượt thời gian quy định, broker có thể đóng channel; những delivery unacked có thể được giao lại.

Prefetch cao tăng lượng message có thể bị ảnh hưởng khi một consumer kẹt lâu; song **prefetch nhỏ không thay thế timeout, retry và idempotency**.

## 8. Từ per-consumer window đến tổng in-flight của hệ thống

Nếu có `C` consumer subscriptions đang hoạt động, cùng prefetch count `P > 0` theo per-consumer semantics, giới hạn lý thuyết về delivery outstanding của nhóm là:

\[
U_{\mathrm{max}} \lesssim C \times P
\]

Với số consumer khác prefetch, cộng từng giới hạn:

\[
U_{\mathrm{max}} \lesssim \sum_{i=1}^{C} P_i
\]

Các công thức giả định **đều là manual ACK**, broker không có thêm cap, consumer đủ việc, và không tính những race khi thay QoS động.

| Thiết kế | Consumer đang hoạt động | Prefetch | Outstanding tối đa xấp xỉ |
|---|---:|---:|---:|
| Một consumer Resize | 1 | 4 | 4 |
| Hai consumer cùng Channel A | 2 | 4 mỗi consumer | 8 |
| Ba consumer trên hai channel | 3 | 10 mỗi consumer | 30 |
| Bốn Spring listener consumers | 4 | 16 mỗi consumer | 64 |
| Hai consumer, mỗi bên khác mức | 2 | 5 và 20 | 25 |

**Không nhầm tổng unacked với số thread nghiệp vụ đang chạy.** Nếu một consumer chỉ xử lý callback tuần tự nhưng được giao 20 message, 19 message có thể đang chờ trong buffer/client/container thay vì thực thi thật sự.

### 8.1. Prefetch=0 không có nghĩa memory vô hạn thực sự

Trong AMQP 0-9-1, `prefetch_count=0` có nghĩa **không giới hạn số lượng bằng cấu hình này**. Tuy nhiên, RabbitMQ có thể có giới hạn theo queue type hoặc tài nguyên.

Ví dụ, tài liệu RabbitMQ nêu **quorum queues giới hạn consumer prefetch tối đa 2.000** để tránh tăng trưởng Raft log quá mức. Vì vậy:

```java
channel.basicQos(0); // 0 = không có hạn mức count do ứng dụng đặt.
```

không chứng minh **quorum queue sẽ đưa 100.000 delivery unacked cho một consumer**; một cap của queue có thể vẫn áp dụng.

**Không lấy 2.000 làm “giá trị nên dùng”**: đây là cap bảo vệ, không phải target hiệu năng. Đối với tải thông thường, đặt prefetch hữu hạn nhỏ hơn nhiều và đo latency/throughput.

### 8.2. Ước lượng theo năng lực xử lý

Giả sử bốn worker xử lý tổng cộng 80 job/giây, thời gian delivery→ACK trung bình 0,25 giây. Theo Little's Law, lượng delivery in-flight trung bình cần thiết vào khoảng:

\[
L \approx \lambda W = 80 \times 0,25 = 20
\]

Con số 20 không có nghĩa phải đặt prefetch=20 cho **mỗi** consumer. Với bốn consumer, đó là khoảng năm delivery in-flight **trên mỗi consumer nếu phân tải đều**, nhưng vẫn phải đo độ biến thiên latency, buffer và khả năng song song của từng worker.

### 8.3. Tăng prefetch không tự tăng concurrency

Nếu một callback Java xử lý **tuần tự** và mất 200 ms/job:

```text
1 worker xử lý tuần tự: khoảng 5 job/giây
prefetch=1 : có thể đủ nếu network nhỏ
prefetch=10: có thể giảm khoảng trống giao tiếp,
             nhưng vẫn chỉ một worker làm thật.
```

Thông lượng còn phụ thuộc DB pool, API rate limit, CPU, mạng và kích thước payload. **Một consumer với prefetch=100 không tương đương 100 consumer độc lập.**

### 8.4. Công bằng khi nhiều consumer cạnh tranh

Consumer chậm với prefetch=100 có thể giữ nhiều delivery đang unacked. Consumer nhanh khác **không tự lấy được** những delivery vẫn in-flight ở consumer chậm.

Giảm prefetch giúp hạn chế “ôm việc” khi job không đồng đều; tăng prefetch vừa đủ có thể cải thiện throughput với I/O/network latency cao. Không có một giá trị tốt nhất cho mọi workload.

### 8.5. Sự khác biệt với global prefetch ở broker cũ

Nếu broker cũ áp dụng global limit `G=15` cùng per-consumer `P=10` cho hai consumer, tổng outstanding tối đa bị ràng buộc bởi:

\[
U_{\mathrm{max}}\le \min(2P,G)=\min(20,15)=15
\]

**Chỉ áp dụng khi broker còn hỗ trợ global QoS và tính năng cũ đã được cho phép**. Trên RabbitMQ 4.3+ mặc định, không viết công thức hệ thống dựa vào một global limit không hoạt động.

## 9. Lab Java Client — hai consumer trên **một channel**

Đây là thực hành cốt lõi: không chỉ đặt `basicQos(2)` mà còn kiểm tra nó **áp dụng cho hai consumer như thế nào**.

### 9.1. Điều kiện môi trường

- Java 17+ và RabbitMQ Java Client dependency `com.rabbitmq:amqp-client`.
- RabbitMQ AMQP 0-9-1 ở `localhost:5672`, vhost `rabbitmq_lab`.
- User `lab_student` được cấp quyền cần thiết cho resource prefix `lab.qos.`.
- Mật khẩu lấy từ biến môi trường `RABBITMQ_PASSWORD`; không hardcode.
- Named exchange `lab.qos.commands` kiểu direct, hai queue durable:
  - `lab.qos.resize` nhận key `image.resize`.
  - `lab.qos.watermark` nhận key `image.watermark`.

**Không chạy trên queue production**, không xóa/purge queue có dữ liệu quan trọng. Nếu chương trình đã chạy trước đó, dữ liệu tồn dư có thể khiến số đo khác ví dụ.

### 9.2. Publisher tạo 12 message cho mỗi queue

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;

public class QosLabPublisher {
    private static final String EXCHANGE = "lab.qos.commands";

    public static void main(String[] args) throws Exception {
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("rabbitmq_lab");
        factory.setUsername("lab_student");
        factory.setPassword(password);
        factory.setRequestedHeartbeat(20);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                    EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(
                    "lab.qos.resize", true, false, false, null);
            channel.queueDeclare(
                    "lab.qos.watermark", true, false, false, null);
            channel.queueBind(
                    "lab.qos.resize", EXCHANGE, "image.resize");
            channel.queueBind(
                    "lab.qos.watermark", EXCHANGE, "image.watermark");

            AtomicInteger returned = new AtomicInteger();
            channel.addReturnListener(
                    (code, text, exchange, key, props, body) -> {
                        returned.incrementAndGet();
                        System.err.println(
                                "Returned " + key + " reason=" + text);
                    });
            channel.confirmSelect();

            for (int i = 1; i <= 12; i++) {
                send(channel, "image.resize", "resize-" + i);
                send(channel, "image.watermark", "watermark-" + i);
            }
            channel.waitForConfirmsOrDie(10_000);

            if (returned.get() > 0) {
                throw new IllegalStateException(
                        "Unroutable messages: " + returned.get());
            }
            System.out.println("Broker confirmed 24 lab publishes");
        }
    }

    private static void send(
            Channel channel, String routingKey, String eventId)
            throws Exception {
        String json = """
                {"eventId":"%s","schemaVersion":1}
                """.formatted(eventId);
        AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .contentType("application/json")
                        .contentEncoding("utf-8")
                        .deliveryMode(2)
                        .build();

        channel.basicPublish(
                EXCHANGE, routingKey, true, props,
                json.getBytes(StandardCharsets.UTF_8));
    }
}
```

Publisher xác nhận với broker bằng **publisher confirms**, khác với consumer ACK trong phần tiếp. Một confirm ACK **không** có nghĩa consumer đã xử lý xong; vì publisher dùng `mandatory=true` nên ví dụ cũng có callback đếm returned messages.

### 9.3. Consumer đăng ký **hai lần** trên một channel

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class TwoConsumersOneChannelLab {
    public static void main(String[] args) throws Exception {
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("rabbitmq_lab");
        factory.setUsername("lab_student");
        factory.setPassword(password);
        factory.setRequestedHeartbeat(20);

        CountDownLatch done = new CountDownLatch(24);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // Per-consumer QoS, global=false theo mặc định.
            channel.basicQos(2);

            DeliverCallback resizeCallback =
                    (consumerTag, delivery) -> {
                        processAndAck(
                                "RESIZE", channel, delivery, done);
                    };

            DeliverCallback watermarkCallback =
                    (consumerTag, delivery) -> {
                        processAndAck(
                                "WATERMARK", channel, delivery, done);
                    };

            String resizeTag = channel.basicConsume(
                    "lab.qos.resize", false,
                    resizeCallback,
                    tag -> System.err.println(
                            "Resize consumer cancelled: " + tag));

            String watermarkTag = channel.basicConsume(
                    "lab.qos.watermark", false,
                    watermarkCallback,
                    tag -> System.err.println(
                            "Watermark consumer cancelled: " + tag));

            System.out.println(
                    "One channel, two consumers, prefetch=2 each");
            System.out.println(
                    "Consumer tags: " + resizeTag + ", " + watermarkTag);

            // Lab: mỗi callback mô phỏng 1,5 giây xử lý.
            // Chương trình không phải một worker chạy vĩnh viễn.
            boolean finished = done.await(90, TimeUnit.SECONDS);
            System.out.println("Finished all 24 tasks: " + finished);

            if (channel.isOpen()) {
                channel.basicCancel(resizeTag);
                channel.basicCancel(watermarkTag);
            }
        }
    }

    private static void processAndAck(
            String name,
            Channel channel,
            com.rabbitmq.client.Delivery delivery,
            CountDownLatch done) throws java.io.IOException {

        long tag = delivery.getEnvelope().getDeliveryTag();
        System.out.printf(
                "START %-10s tag=%d redeliver=%s%n",
                name, tag, delivery.getEnvelope().isRedeliver());

        try {
            Thread.sleep(1_500);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            // Không ACK công việc chưa hoàn tất.
            // Để tầng lifecycle xử lý khi channel đóng.
            return;
        }

        // Cả hai callback dùng cùng channel, nhưng mỗi callback chỉ
        // ACK đúng delivery hiện tại. Không dùng multiple=true.
        channel.basicAck(tag, false);
        done.countDown();
        System.out.printf("ACK   %-10s tag=%d%n", name, tag);
    }
}
```

**Những điểm cần đọc:**

1. `channel.basicQos(2)` được gọi **một lần**, trước cả hai `basicConsume`.
2. Hai consumer tags là hai subscriptions, nhưng chúng **dùng chung Channel**.
3. Mỗi consumer có thể được broker giao **tối đa hai delivery outstanding**, nên tổng unacked trên channel có thể đạt **khoảng bốn**, chứ không phải hai.
4. Delivery tags của hai consumer **cùng thuộc một dãy tag của channel**. Ví dụ Resize có tag=1, Watermark có tag=2, Resize có tag=3…; thứ tự thực tế tùy broker.
5. Cả hai callback dùng `channel.basicAck(tag,false)`; `multiple=true` sẽ nguy hiểm nếu một callback hoàn tất trước callback khác.
6. Code cố ý xử lý bằng `Thread.sleep` để dễ quan sát; **nó không thực hiện resize/watermark thật** và không có idempotent business transaction.

**Điểm cần tránh suy luận sai:** Java Client có cơ chế dispatch callback và hai callback trên cùng channel có thể được thực thi tuần tự. Broker vẫn có thể giao/push nhiều delivery tới client ở trạng thái **unacked**; điều đó **không có nghĩa các task Java thật sự được xử lý song song**. Khi muốn song song, dùng nhiều consumer/channel hoặc một chiến lược worker pool phối hợp ACK đúng cách.

### 9.4. Quan sát bằng RabbitMQ CLI

Trong lúc callback đang ngủ, dùng một terminal khác (nếu broker chạy ở container `rabbitmq-lab`):

```powershell
docker exec rabbitmq-lab rabbitmqctl list_consumers -p rabbitmq_lab
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name consumers messages_ready messages_unacknowledged
docker exec rabbitmq-lab rabbitmqctl list_channels connection number consumer_count messages_unacknowledged prefetch_count
```

Với hai queue sạch, mỗi queue có 12 message:

```text
                     READY ban đầu   UNACKED tối đa gần đúng
lab.qos.resize              12              2
lab.qos.watermark           12              2

Tổng unacked sau khi broker đẩy đủ cửa sổ: có thể tới 4.
```

**Đây là dự đoán**, không phải kết quả đo thực tế trên broker của bạn. Callback ACK liên tục nên snapshot có thể hiển thị unacked 1–4 hoặc 0 khi đã xử lý xong. Nếu ứng dụng khác cũng đọc queue, kết quả càng khác.

### 9.5. Thí nghiệm thay prefetch

Đổi **một dòng** trước khi đăng ký:

```java
channel.basicQos(1); // Mỗi consumer có tối đa 1 unacked.
```

Rồi so với:

```java
channel.basicQos(4); // Mỗi consumer có tối đa 4 unacked.
```

Đừng kết luận throughput tăng bốn lần khi đổi từ 1 lên 4, vì callback `Thread.sleep` vẫn có thể được dispatch tuần tự trên cùng channel. Hãy so sánh **số unacked, ready backlog, tổng thời gian xử lý và latency**, không chỉ số message nhận trong một giây.

### 9.6. Thí nghiệm hai channel

Để thấy ranh giới ACK/channel:

```java
try (Channel resizeCh = connection.createChannel();
     Channel watermarkCh = connection.createChannel()) {

    resizeCh.basicQos(2);
    watermarkCh.basicQos(2);

    resizeCh.basicConsume(
            "lab.qos.resize", false,
            (consumerTag, delivery) -> {
                long tag = delivery.getEnvelope().getDeliveryTag();
                // Xử lý job...
                resizeCh.basicAck(tag, false);
            },
            consumerTag -> {});

    watermarkCh.basicConsume(
            "lab.qos.watermark", false,
            (consumerTag, delivery) -> {
                long tag = delivery.getEnvelope().getDeliveryTag();
                // Xử lý job...
                watermarkCh.basicAck(tag, false);
            },
            consumerTag -> {});

    // Cần duy trì connection/channel trong lifecycle của consumer.
}
```

Đây là **đoạn trích** dùng biến `connection` từ chương trình lab, không phải class main độc lập. Trong hai channel, tag=1 có thể tồn tại ở cả hai nơi, nhưng **không được ACK tag từ Resize bằng watermarkCh**.

## 10. Đối chiếu Java Client và Spring AMQP

Spring AMQP che bớt việc đăng ký channel/consumer: `@RabbitListener` dùng listener container để tạo consumer và quản lý connection/channel. Vì thế người dùng Spring cần hiểu **hai tầng**:

1. **Container concurrency** quyết định số consumer subscriptions.
2. **Prefetch count** quyết định số unacked tối đa cho mỗi consumer theo `global=false` của RabbitMQ.

### 10.1. Ví dụ Spring Boot `application.yml`

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: rabbitmq_lab
    username: lab_student
    password: ${RABBITMQ_PASSWORD}
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 8
        concurrency: 2
        max-concurrency: 4
```

**Ý nghĩa khi dùng SimpleMessageListenerContainer:**

- Mỗi consumer có cửa sổ unacked khoảng 8.
- Hai consumer đang chạy có thể giữ tối đa khoảng 16 delivery outstanding.
- Bốn consumer đang chạy có thể giữ tối đa khoảng 32 outstanding.
- `max-concurrency: 4` không chứng minh luôn có bốn consumer; container có thể tăng/giảm theo điều kiện.
- Cấu hình container mặc định dùng `global=false`; nếu tự tạo factory, hãy đặt `factory.setGlobalQos(false)` như bên dưới. Tránh bật `global=true` trên RabbitMQ 4.3+ mặc định.

### 10.2. Container factory tường minh

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class PerConsumerQosConfig {
    @Bean
    SimpleRabbitListenerContainerFactory perConsumerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(8);
        factory.setGlobalQos(false);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        return factory;
    }
}
```

Nếu dùng `@RabbitListener(containerFactory="perConsumerFactory")`, **factory này quyết định cấu hình của listener**, không được cho rằng chỉnh `application.yml` của container mặc định sẽ tự override mọi bean factory riêng.

### 10.3. Simple và Direct listener container

| Spring AMQP container | Concurrency thường cấu hình bằng | Prefetch và ACK |
|---|---|---|
| `SimpleMessageListenerContainer` | `concurrentConsumers`/`maxConcurrentConsumers`; Boot `listener.simple.*` | `setPrefetchCount`, acknowledge mode |
| `DirectMessageListenerContainer` | `consumersPerQueue`; Boot `listener.direct.*` | Prefetch tương tự về mục tiêu nhưng concurrency semantics khác |

**Không sao chép thuộc tính `max-concurrency` của simple sang direct container và kỳ vọng kết quả tương đương.** Cần biết container factory đang chạy và số subscriptions thực tế trong Management UI.

### 10.4. Một lưu ý về batch và prefetch trong Spring

Spring AMQP có các tùy chọn `batchSize` và `messagesPerAck` trong một số listener containers. Theo tài liệu Spring, `prefetchCount` có thể được tăng để không nhỏ hơn `batchSize` hoặc `messagesPerAck`.

Vì vậy, nếu đặt:

```text
prefetch = 5
batchSize = 20
```

thì **đừng kết luận chắc consumer chỉ có tối đa 5 outstanding** nếu container có cơ chế điều chỉnh prefetch để đáp ứng batch size. Khi dùng batching, phải xem **giá trị prefetch hiệu lực của listener container**, không chỉ một thuộc tính cấu hình riêng lẻ.

### 10.5. Spring `AUTO`/`MANUAL`/`NONE`

| Mode của Spring | Ai ACK? | Prefetch có ý nghĩa giống manual outstanding? |
|---|---|---|
| `AUTO` | Spring container ACK sau method thành công theo policy | Thường có |
| `MANUAL` | Listener/ứng dụng tự gọi ACK/NACK | Có; phải xử lý mọi nhánh đúng |
| `NONE` | AMQP no-ack, không đợi listener xử lý | Không theo cùng cách |

**Spring AUTO không đồng nghĩa AMQP autoAck=true**. Nếu listener có `MANUAL` và tự ACK, phải dùng `Channel` và delivery tag do lần nhận đó cung cấp.

### 10.6. Hai `@RabbitListener` dùng cùng một factory

Khi viết:

```java
@RabbitListener(
    queues = "lab.qos.spring.resize",
    containerFactory = "perConsumerFactory")
public void resize(Message message, Channel channel) throws Exception {
    // ...
}

@RabbitListener(
    queues = "lab.qos.spring.watermark",
    containerFactory = "perConsumerFactory")
public void watermark(Message message, Channel channel) throws Exception {
    // ...
}
```

thì **mỗi listener endpoint** nhận cấu hình concurrency từ factory. Ví dụ `concurrentConsumers=2` có thể tạo **hai consumer cho queue Resize và hai consumer cho queue Watermark** (tổng bốn subscriptions). Nếu mỗi consumer prefetch=8, nhóm hai queue có thể giữ tới khoảng **32 unacked**, không phải 16.

**Công thức phải dùng số consumer thực tế trên toàn bộ endpoints**. Không mặc định rằng `setConcurrentConsumers(2)` là chỉ hai consumer cho cả ứng dụng, vì bean factory có thể được nhiều listener dùng.

## 11. Spring AMQP — ví dụ xử lý idempotent và ACK đúng phạm vi

Ví dụ này mô phỏng một ứng dụng Spring Boot có dependency:

- `spring-boot-starter-amqp` cho RabbitMQ, `spring-jdbc` cho database.
- PostgreSQL JDBC driver và datasource/transaction manager phù hợp.
- Jackson để giải mã event JSON.

Để tránh khai báo khác với queue từ Java lab ở phần 9, ví dụ Spring dùng **tên queue riêng**: `lab.qos.spring.resize` và `lab.qos.spring.watermark`.

### 11.1. Topology của Spring lab

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class SpringQosTopology {
    @Bean
    Declarables qosDeclarations() {
        DirectExchange main = new DirectExchange(
                "lab.qos.spring.commands", true, false);
        DirectExchange dlx = new DirectExchange(
                "lab.qos.spring.dlx", true, false);

        Queue resize = QueueBuilder.durable("lab.qos.spring.resize")
                .deadLetterExchange("lab.qos.spring.dlx")
                .deadLetterRoutingKey("invalid")
                .build();
        Queue watermark = QueueBuilder.durable(
                "lab.qos.spring.watermark")
                .deadLetterExchange("lab.qos.spring.dlx")
                .deadLetterRoutingKey("invalid")
                .build();
        Queue parking = QueueBuilder.durable(
                "lab.qos.spring.parking").build();

        return new Declarables(
                main, dlx, resize, watermark, parking,
                BindingBuilder.bind(resize)
                        .to(main).with("image.resize"),
                BindingBuilder.bind(watermark)
                        .to(main).with("image.watermark"),
                BindingBuilder.bind(parking)
                        .to(dlx).with("invalid")
        );
    }
}
```

Nếu message bị `basicReject(tag,false)`, các queue trong ví dụ có thể định tuyến sang parking queue qua DLX. **Trong production**, DLX policy thường linh hoạt hơn hardcode optional arguments, nhưng phải bảo đảm route, permission và độ bền. Nếu resource cùng tên đã tồn tại với arguments khác, RabbitMQ có thể trả `PRECONDITION_FAILED`.

### 11.2. Database cho idempotency

```sql
CREATE TABLE processed_image_jobs (
    consumer_group VARCHAR(80) NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    task_id VARCHAR(120) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_group, event_id),
    UNIQUE (consumer_group, task_id)
);
```

Bảng này là **tác dụng phụ nghiệp vụ mô phỏng**, chưa thực sự biến đổi ảnh. Khi công việc có file/object storage hoặc API ngoài, những hệ thống đó không tự nằm trong PostgreSQL transaction; cần idempotency key hoặc transactional outbox phù hợp.

### 11.3. Service xử lý trong transaction

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record ImageJob(String eventId, String taskId, int schemaVersion) {}

@Service
class ImageJobService {
    private final JdbcTemplate jdbc;

    ImageJobService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void process(String consumerGroup, ImageJob job) {
        jdbc.update(
                """
                INSERT INTO processed_image_jobs
                    (consumer_group, event_id, task_id)
                VALUES (?, ?, ?)
                ON CONFLICT (consumer_group, event_id) DO NOTHING
                """,
                consumerGroup, job.eventId(), job.taskId());

        // Trong production: lưu kết quả nghiệp vụ và dấu processed
        // cùng transaction DB. Nếu có lỗi khi ghi công việc,
        // transaction phải rollback cả dấu processed.
    }
}
```

**Lưu ý:** trong PostgreSQL, `ON CONFLICT (consumer_group,event_id) DO NOTHING` chỉ bỏ qua event đã tồn tại, còn `UNIQUE(consumer_group,task_id)` sẽ báo lỗi nếu event khác yêu cầu xử lý lại một task ID trùng. Đây là chủ ý để phát hiện conflict nghiệp vụ, không âm thầm coi hai yêu cầu mâu thuẫn là hợp lệ.

### 11.4. Hai listener, mỗi listener có window per-consumer

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.dao.DataAccessException;
import org.springframework.stereotype.Component;

@Component
class ImageQosListeners {
    private final ObjectMapper mapper;
    private final ImageJobService service;

    ImageQosListeners(ObjectMapper mapper, ImageJobService service) {
        this.mapper = mapper;
        this.service = service;
    }

    @RabbitListener(
            queues = "lab.qos.spring.resize",
            containerFactory = "perConsumerFactory")
    public void resize(Message message, Channel channel) throws Exception {
        receive("resize", message, channel);
    }

    @RabbitListener(
            queues = "lab.qos.spring.watermark",
            containerFactory = "perConsumerFactory")
    public void watermark(Message message, Channel channel) throws Exception {
        receive("watermark", message, channel);
    }

    private void receive(String group, Message message, Channel channel)
            throws Exception {
        long tag = message.getMessageProperties().getDeliveryTag();
        ImageJob job;

        try {
            job = parseAndValidate(message);
        } catch (JsonProcessingException | IllegalArgumentException ex) {
            // Lỗi payload cố định, không requeue nóng.
            // Spring lab có parking queue qua DLX.
            channel.basicReject(tag, false);
            return;
        }

        try {
            service.process(group, job);
        } catch (DataAccessException ex) {
            // Lab: parking để điều tra, tránh vòng requeue ngay.
            // Production cần phân loại transient/permanent DB failures,
            // delayed retry và giới hạn số lần thử.
            channel.basicReject(tag, false);
            return;
        }

        // Service đã hoàn tất transaction hoặc phát hiện duplicate.
        // Chỉ ACK delivery này, trên channel nhận, không ACK multiple.
        channel.basicAck(tag, false);
    }

    private ImageJob parseAndValidate(Message message)
            throws JsonProcessingException {
        var props = message.getMessageProperties();
        if (!"application/json".equals(props.getContentType())) {
            throw new IllegalArgumentException("Unsupported contentType");
        }
        byte[] body = message.getBody();
        if (body.length == 0 || body.length > 64 * 1024) {
            throw new IllegalArgumentException("Invalid body size");
        }

        JsonNode json = mapper.readTree(body);
        if (json == null || !json.isObject()
                || !json.path("eventId").isTextual()
                || json.path("eventId").asText().isBlank()
                || !json.path("taskId").isTextual()
                || json.path("taskId").asText().isBlank()
                || !json.path("schemaVersion").isIntegralNumber()
                || !json.path("schemaVersion").canConvertToInt()
                || json.path("schemaVersion").intValue() != 1) {
            throw new IllegalArgumentException("Invalid job schema");
        }

        return new ImageJob(
                json.path("eventId").asText(),
                json.path("taskId").asText(),
                json.path("schemaVersion").intValue());
    }
}
```

**Diễn giải đoạn mã:**

1. Hai `@RabbitListener` tạo các consumer groups độc lập theo queue; cùng factory không làm chúng tự chia **một** window.
2. Mỗi listener method nhận `Channel` của delivery đó và `deliveryTag` phù hợp.
3. Validation lỗi hoặc DB lỗi ở demo sẽ reject không requeue và cố gắng chuyển parking/DLQ đã khai báo. Trong production cần **retry có giới hạn/backoff**, phân loại lỗi transient và xác minh DLX route.
4. `ImageJobService.process` thực thi trong bean `@Service` riêng với `@Transactional`; nếu transaction lỗi, method không được ACK sớm.
5. Khi transaction thành công, listener `basicAck(tag,false)`; nếu ACK mất sau commit, message có thể redeliver nên bảng unique key chống trùng.
6. **Không catch mọi exception bao trùm cả `basicAck` rồi gọi `basicReject`**, vì ACK có thể đã được broker nhận hoặc channel đã đóng.

### 11.5. Để kiểm chứng Spring có bao nhiêu consumer thực tế

Nếu có hai endpoint mỗi cái `concurrentConsumers=2`:

```text
Queue lab.qos.spring.resize
    consumers ≈ 2
    unacked cap ≈ 2 × 8 = 16

Queue lab.qos.spring.watermark
    consumers ≈ 2
    unacked cap ≈ 2 × 8 = 16

Tổng hai queue: ≈ 32 outstanding khi đủ việc.
```

Nếu container tự tăng tới bốn consumer cho mỗi endpoint:

```text
Queue Resize    : 4 × 8 = 32
Queue Watermark : 4 × 8 = 32
Tổng tối đa gần đúng: 64 outstanding
```

Các giá trị đó **không chắc là thực tế ở một snapshot**: khi ACK liên tục, số outstanding thấp hơn trần. Đồng thời, không lấy một giá trị `messages_unacknowledged` tổng channel để suy ra prefetch riêng của từng listener endpoint.

## 12. Debug bằng số liệu thay vì đoán phạm vi QoS

Khi consumer chậm hoặc broker ngừng đẩy message, cần xác định hiện tượng xuất phát từ **prefetch**, **business processing** hay **một lớp flow control khác**.

### 12.1. Nhóm metric cần quan sát

| Metric | Phạm vi | Có ích khi nào? |
|---|---|---|
| `messages_ready` | Queue | Message đang chờ được giao |
| `messages_unacknowledged` | Queue | Message đã giao nhưng chưa ACK |
| `consumers` | Queue | Số consumer subscriptions trên queue |
| Consumer prefetch count | Consumer subscription | Xác nhận giới hạn thực tế, không chỉ giá trị kỳ vọng |
| Channel `messages_unacknowledged` | Channel | Tình trạng tổng của các delivery trên một channel |
| Deliver/ack rates | Queue/consumer tùy instrumentation | Đo throughput thực tế, xác định callback không tiến |
| Redelivery rate | Queue | Nhận diện retry loop, worker crash hoặc mất ACK |
| DB pool wait/latency | Ứng dụng | Kiểm tra vì sao worker không xử lý/ACK |
| CPU/heap/GC | Ứng dụng | Tìm sự cố do unacked/buffer quá lớn |
| Broker memory/disk alarms | Broker/node | Xác định publish blocked hoặc resource pressure |

### 12.2. Lệnh RabbitMQ CLI cho vhost lab

Nếu RabbitMQ nằm trong container `rabbitmq-lab`:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name consumers messages_ready messages_unacknowledged
docker exec rabbitmq-lab rabbitmqctl list_consumers -p rabbitmq_lab
docker exec rabbitmq-lab rabbitmqctl list_channels connection number consumer_count messages_unacknowledged prefetch_count
```

`list_consumers`/Management API có thể hiển thị cấu hình ACK/prefetch từng subscription tùy phiên bản RabbitMQ. `list_channels` thường chỉ là metric tổng theo channel; **không lấy prefetch_count cấp channel để khẳng định mọi consumer có cùng mức hoặc có chung window** nếu đang dùng per-consumer QoS.

Khi kiểm tra ứng dụng, phải xác nhận:

1. Cùng virtual host đúng hay không?
2. Queue nào có backlog ready, queue nào đã có unacked?
3. Có bao nhiêu consumer thực sự đang đăng ký trên mỗi queue?
4. Các consumer đó thuộc những channel/container nào?
5. Mỗi consumer đang có prefetch bao nhiêu, có default từ broker/framework không?
6. Callback có đang chờ DB/HTTP hoặc quên ACK không?
7. Có ACK timeout, channel shutdown, consumer cancellation hoặc lỗi protocol không?

### 12.3. Một lỗi điển hình: tưởng hai consumer chia chung năm message

Giả sử:

```text
Một channel, hai consumer, mỗi consumer basic.qos(5)
Queue Resize    ready=95, unacked=5
Queue Watermark ready=95, unacked=5
Channel A       unacked=10
```

Đây có thể là kết quả **hoàn toàn đúng** cho RabbitMQ `global=false`. Không cần sửa broker để “ép tổng về 5”. Nếu yêu cầu thực sự là **toàn ứng dụng chỉ xử lý tối đa 5 transaction DB đồng thời**, hãy dùng:

- Pool/worker concurrency hữu hạn ở ứng dụng;
- Một semaphore/admission control chung nếu nhiều consumer share resource;
- DB connection pool và rate limits phù hợp;
- Per-consumer prefetch điều chỉnh vừa đủ.

**Đừng sử dụng global QoS deprecated chỉ để thay thế việc thiết kế concurrency ứng dụng.**

### 12.4. Một lỗi khác: queue ready cao nhưng unacked bằng prefetch

```text
Queue Resize:
  ready       = 800
  unacked     = 8
  consumers   = 1
  prefetch    = 8
  ack rate    = 0
```

Consumer có thể đã dùng hết credit vì DB đang treo hoặc callback quên ACK. Tăng prefetch lên 100 chỉ làm **nhiều message hơn nằm in-flight**, không giải quyết nguyên nhân. Kiểm tra DB latency, thread dumps, thời điểm transaction bắt đầu, timeout và đường ACK/NACK.

### 12.5. Resource alarms không phải prefetch

Memory/disk alarms và các cơ chế **publisher flow control** nằm ở phía broker/publisher. Nếu publisher bị blocked vì broker gần hết disk, `basicQos(100)` trong consumer không tự xóa alarm.

Mức backlog chịu ảnh hưởng của:

```text
Tốc độ vào queue - tốc độ tiêu thụ hiệu quả = tốc độ tăng backlog
```

Ví dụ publisher enqueue 500 msg/s, consumer chỉ xử lý/ACK 300 msg/s thì backlog có thể tăng khoảng 200 msg/s nếu không có giới hạn khác. QoS điều tiết số delivery outstanding; muốn ổn định end-to-end cần **giảm tốc publisher, tăng năng lực xử lý hoặc có chính sách admission/capacity**.

## 13. Checklist điều chỉnh QoS an toàn

### 13.1. Khi thiết kế

- Xác định **ACK mode**: manual/AUTO hay no-ack?
- Liệt kê mọi consumer subscription theo queue và channel, không chỉ số process.
- Chọn `global=false` và giá trị per-consumer prefetch hữu hạn phù hợp.
- Ước lượng `C×P` rồi đối chiếu bộ nhớ/buffer/DB pool, **không coi đó là concurrency thực thi**.
- Kiểm tra queue type (classic/quorum), giới hạn của broker và yêu cầu xử lý tuần tự.
- Nếu xử lý nhiều tác vụ theo khóa nghiệp vụ, xác định thứ tự/idempotency trước khi scale consumer.
- Thiết kế retry có giới hạn/backoff, DLX/parking và manual replay.

### 13.2. Khi triển khai

- Đặt `basicQos` trước `basicConsume` hoặc kiểm soát factory Spring tương ứng.
- Đo **consumer count thực tế** và prefetch đã áp dụng cho mỗi consumer.
- Không chia sẻ `Channel` tùy tiện giữa nhiều thread đang ACK; không dùng `multiple=true` khi các delivery hoàn tất khác thứ tự.
- Khi mất channel/connection, xử lý redelivery bằng event ID; không ACK lại delivery tag cũ trên channel mới.
- Không gọi `basicReject(...,false)` trong đường xử lý message quan trọng nếu chưa có DLX/parking phù hợp.
- Có giới hạn message size, memory và executor queue để tránh heap pressure khi prefetch cao.
- Không làm hỏng luồng production bằng thí nghiệm ACK sai channel hoặc kill broker.

### 13.3. Khi nâng cấp RabbitMQ/Spring

1. Kiểm tra Java Client có `basicQos(...,true)` ở đâu không.
2. Kiểm tra Spring factory có `setGlobalQos(true)` hoặc container `globalQos=true` không.
3. Trên RabbitMQ 4.3+, **lập kế hoạch bỏ global QoS** thay vì bật lại một tính năng deprecated.
4. Xác định có broker-side default consumer prefetch hoặc Spring default 250 không.
5. Kiểm tra Spring batching có làm prefetch hiệu lực thay đổi không.
6. Kiểm tra consumer count theo từng endpoint/queue; nếu nhiều listener dùng chung factory, số consumer cộng dồn.
7. Thử mất kết nối, redelivery và shutdown với prefetch mới trong lab cô lập.
8. So sánh throughput, p95 latency, backlog, unacked, CPU/RAM và DB pool sau rollout.

### 13.4. Log hữu ích

```json
{
  "service": "image-worker",
  "queue": "lab.qos.spring.resize",
  "consumerGroup": "resize",
  "eventId": "resize-12",
  "prefetch": 8,
  "consumerTag": "amq.ctag-example",
  "deliveryTag": 38,
  "processedMs": 211,
  "outcome": "ACK"
}
```

Không dùng `deliveryTag` làm khóa toàn cục: các channel khác nhau có thể cùng delivery tag. Khi cần tracing xuyên broker, lưu `eventId`/`messageId`/correlation ID từ hợp đồng ứng dụng và không log toàn bộ body chứa dữ liệu nhạy cảm.

## 14. Bảng lỗi thường gặp

| Triệu chứng hoặc suy luận sai | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Hai consumer, prefetch=5 nhưng unacked channel=10 | RabbitMQ cấp 5 **mỗi consumer** | Không coi là bug; xác nhận scope |
| Code `basicQos(10,true)` không chạy trên RabbitMQ mới | Global QoS deprecated, disabled mặc định từ 4.3 | Chuyển per-consumer, kiểm thử lại |
| Tăng prefetch nhưng throughput không đổi | Worker/DB/API là nút thắt | Đo concurrency thực, CPU/DB pool |
| Ready tăng, unacked đứng ở mức prefetch | Consumer đầy window do xử lý chậm/quên ACK | Sửa transaction, ACK, timeout |
| Unacked rất lớn khi không gọi `basicQos` | Broker/framework default hoặc unlimited, nhiều consumer | Thiết lập per-consumer limit rõ ràng |
| `basicQos(0)` nhưng consumer vẫn không nhận vô hạn | Queue cap/credit khác, resource limits | Kiểm tra queue type, broker, memory |
| Thử `basic.get` vẫn lấy tiếp dù “đầy QoS” | Prefetch không giới hạn pull API theo cách này | Dùng push consumer hoặc tự giới hạn polling |
| Spring cấu hình prefetch=8 nhưng thấy 250 | Đang dùng factory khác, YAML không áp dụng, hoặc default | Xác minh active container/factory |
| Spring prefetch hiệu lực tăng so với YAML | `batchSize`/`messagesPerAck` hoặc factory override | Kiểm tra container attributes |
| Ack error `unknown delivery tag` | ACK sai channel, double ACK, tag không outstanding | Giữ đúng channel và scope của tag |
| Duplicate sau worker restart | Delivery chưa ACK được redeliver | Dedupe theo event ID và transaction |
| Quorum queue không nhận đến 100.000 outstanding | Quorum prefetch cap 2.000 và các giới hạn khác | Không coi 0 là unbounded thực tế |
| Message bị reject nhưng không thấy DLQ | DLX/binding/quyền hoặc retention sai | Kiểm tra topology/policies |
| Consumer chậm giữ hàng trăm job | Prefetch lớn, IO downstream chậm | Hạ prefetch, cân bằng concurrency |
| Publisher bị blocked nhưng tăng prefetch không giúp | Disk/memory alarm hoặc flow control | Xử lý tài nguyên/nguồn publish |

**Nguyên tắc chẩn đoán:** xác định **phạm vi thực tế** trước khi đổi số. Nếu nhầm số consumer, channel hoặc container, việc tuning có thể vô tình nhân đôi tổng unacked và gây quá tải.

## 15. Ma trận kiểm thử `basic.qos`

| ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| T1 | Một channel, một consumer, `basicQos(3)`, manual ACK | Tối đa khoảng 3 unacked cho consumer đó |
| T2 | Một channel, hai consumer trên hai queue, `basicQos(3)` | Mỗi consumer có thể giữ tới 3; tổng gần 6 |
| T3 | Một channel, hai consumer **cùng queue**, `basicQos(3)` | Hai consumer cạnh tranh delivery; tổng unacked có thể gần 6 |
| T4 | Hai channel độc lập, mỗi channel một consumer prefetch=3 | Tổng gần 6; ACK trên đúng channel, tag không phải global |
| T5 | Hai consumer cùng channel, một callback `basicAck(tag,true)` khi callback khác chưa commit | Có nguy cơ ACK sớm delivery khác; không dùng như shortcut |
| T6 | Per-consumer P=10, global G=15 **trên broker legacy có hỗ trợ** | Tổng hai consumer bị giới hạn bởi G=15 và từng P=10 |
| T7 | RabbitMQ 4.3+ mặc định, cấu hình `global=true` | Không dựa vào cơ chế deprecated; chuyển sang per-consumer QoS |
| T8 | `basicQos(0)` | Không đặt count limit, **không phải dừng nhận** |
| T9 | Quorum queue, `basicQos(0)` | Vẫn có cap từ queue type (tài liệu nêu tối đa 2.000) |
| T10 | `basicGet` polling trong manual mode sau `basicQos(2)` | QoS prefetch không điều tiết pull API theo cùng cách push consumers |
| T11 | Consumer có P=2, giữ hai delivery chưa ACK | Broker chưa push thêm đến consumer khi hết credit |
| T12 | Consumer ACK một delivery | Credit được giải phóng, broker có thể push message tiếp theo |
| T13 | Consumer NACK requeue=true vì JSON lỗi cố định | Có nguy cơ redelivery nóng; cần phân loại lỗi và DLQ |
| T14 | Consumer chết khi còn unacked | Delivery có thể requeue/redeliver, cần idempotency |
| T15 | Consumer ACK nhầm tag của channel khác | Có thể lỗi `unknown delivery tag` hoặc ACK nhầm message hợp lệ |
| T16 | Hạ prefetch khi đã có 12 delivery unacked | Không giả định 12 delivery cũ tự thu hồi ngay; có thể race |
| T17 | Spring Simple factory có concurrency=2, prefetch=8, một listener | Trần outstanding gần 16 nếu hai consumer active |
| T18 | Cùng factory được hai listener độc lập sử dụng | Mỗi endpoint có concurrency riêng; tổng có thể gần 32 |
| T19 | Spring `AUTO` listener thành công | Container ACK theo policy, không phải AMQP no-ack |
| T20 | Spring `NONE`/AMQP autoAck=true | Prefetch không tạo cửa sổ outstanding manual ACK tương tự |
| T21 | Spring batch size lớn hơn prefetch cấu hình | Prefetch hiệu lực có thể tăng theo container; đo/kiểm tra |
| T22 | Publisher nhập nhanh hơn consumer ACK | Ready backlog tăng; prefetch không tự limit publisher |
| T23 | Broker memory/disk alarm | Xử lý flow control/nguồn publish, không chỉ đổi prefetch |
| T24 | Thêm queue mới sau khi publisher đã phát event | Queue mới không tự replay lịch sử; QoS không quyết định retention |

**Chỉ thực hành các tình huống sai ACK, crash/restart hoặc cấu hình legacy trên vhost và broker lab cô lập.** Đừng vô tình ACK sớm thông điệp tài chính, xóa queue có dữ liệu thật hoặc gây mất quorum trong cluster sản xuất.

## 16. Bài tập thực hành có đáp án

### Bài 1 — Một channel, hai consumer

Cho code:

```java
channel.basicQos(5);
channel.basicConsume("queueA", false, callbackA, cancelA);
channel.basicConsume("queueB", false, callbackB, cancelB);
```

**Câu hỏi:** RabbitMQ có thể gửi tổng cộng 10 delivery outstanding trên channel đó không?

**Đáp án:** Có. Với `global=false`, giới hạn 5 được áp dụng riêng cho mỗi consumer, nên tổng gần 10 nếu đủ message và không có cap khác.

### Bài 2 — Chia hai channel

Thay code bằng:

```java
channelA.basicQos(3);
channelB.basicQos(7);
channelA.basicConsume("queueA", false, callbackA, cancelA);
channelB.basicConsume("queueB", false, callbackB, cancelB);
```

**Câu hỏi:** tổng unacked lý thuyết và phạm vi delivery tag?

**Đáp án:** Khoảng 10 outstanding qua hai consumer. Delivery tags có **phạm vi từng channel**, nên tag=1 ở A và B không cùng một delivery.

### Bài 3 — Tính với Spring listener factories

Một `SimpleRabbitListenerContainerFactory` có `setPrefetchCount(12)` và `setConcurrentConsumers(3)`. Có **hai** `@RabbitListener`, mỗi listener đọc một queue và dùng factory này.

**Câu hỏi:** bao nhiêu consumer subscriptions và trần unacked gần đúng nếu hai endpoint đều active đủ ba consumer?

**Đáp án:** Sáu subscriptions, mỗi consumer có prefetch 12; tổng gần **72 unacked**, không phải 36.

### Bài 4 — Vì sao `global=true` là lựa chọn không phù hợp?

Ứng dụng cũ gọi:

```java
channel.basicQos(20, true);
```

**Câu hỏi:** có nên đưa nguyên đoạn này lên RabbitMQ 4.3+ không?

**Đáp án:** Không. Global/per-channel QoS là tính năng deprecated, bị vô hiệu hóa mặc định từ 4.3. Phải chuyển sang per-consumer limit và đo lại concurrency/tổng outstanding.

### Bài 5 — Biến đổi global sang per-consumer

Hệ thống cũ có hai consumer dùng chung channel global prefetch=12. Muốn giữ **trần tổng gần 12**, một lựa chọn khởi đầu về số học là bao nhiêu?

**Đáp án:** Mỗi consumer `P=6` thì tổng gần 12, nhưng **không hoàn toàn tương đương** global=12. Nếu consumer A nhàn rỗi và B bận, B vẫn chỉ giữ tối đa sáu outstanding thay vì dùng hết hạn mức tổng 12. Cần benchmark dựa trên workload.

### Bài 6 — Cửa sổ dịch chuyển

Consumer P=3 đang giữ các tags `10,11,12`. Sau `basicAck(11,false)`, broker giao tag 13.

**Câu hỏi:** tập outstanding sau hai thao tác?

**Đáp án:** `{10,12,13}`, vẫn ba delivery. ACK tag 11 không đồng nghĩa tags 10 và 12 đã hoàn tất.

### Bài 7 — ACK sai trong cùng channel

Resize nhận tag 21, Watermark nhận tag 22 trên **cùng** channel. Watermark xử lý xong trước và gọi `basicAck(22,true)`.

**Câu hỏi:** rủi ro gì?

**Đáp án:** ACK tích lũy có thể bao phủ cả Resize tag 21 chưa xong. Phải ACK Watermark bằng `basicAck(22,false)` hoặc có cơ chế phối hợp theo thứ tự hoàn tất.

### Bài 8 — Đặt prefetch=0

Một consumer dùng quorum queue với `channel.basicQos(0)`.

**Câu hỏi:** có thể kết luận nó sẽ giữ vô hạn message unacked không?

**Đáp án:** Không. `0` bỏ giới hạn count ở phía QoS, nhưng quorum queue có cap 2.000 theo tài liệu RabbitMQ và còn các giới hạn tài nguyên khác. Dù vậy, `0` không phải một lựa chọn an toàn mặc định.

### Bài 9 — QoS với polling

Developer gọi `channel.basicQos(2)` rồi chạy 100 lần `basicGet(queue,false)` mà không ACK.

**Câu hỏi:** có thể trông cậy prefetch=2 sẽ dừng việc polling ở message thứ ba không?

**Đáp án:** Không. QoS prefetch không áp dụng theo cách đó cho `basic.get`; ứng dụng phải tự giới hạn polling/outstanding và xử lý ACK hoặc chuyển sang `basic.consume`.

### Bài 10 — Mục tiêu “tối đa 8 API calls”

Một ứng dụng có 4 consumer, mỗi consumer prefetch=20; tất cả đều cần gọi API downstream nhưng API chỉ cho phép **8 request đồng thời**.

**Câu hỏi:** có nên dùng global QoS để ép 8 request không?

**Gợi ý:** Không nên dựa vào global QoS deprecated. Cần một **semaphore/worker concurrency cap** ở ứng dụng hoặc kiến trúc chia tải phù hợp, chọn prefetch vừa đủ và đo request concurrency thực tế. Prefetch giới hạn delivery outstanding, không phải trực tiếp giới hạn số HTTP calls.

### Bài 11 — Kiểm tra giá trị mặc định

Một Spring listener không cấu hình `prefetch` và Management UI hiển thị 250. Developer kết luận “RabbitMQ mặc định luôn là 250”.

**Đáp án:** Kết luận sai. Spring AMQP hiện đại có default prefetch 250; RabbitMQ broker còn có default consumer prefetch tùy cấu hình. Cần xác định **tầng nào thực sự đặt QoS** trước khi kết luận.

### Bài 12 — Chọn chỉ số để tuning

Tại `prefetch=100`, throughput không tăng so với `prefetch=10`, nhưng memory của worker tăng và thời gian chờ trong executor lớn hơn.

**Đáp án:** Hạ prefetch về mức vừa đủ; kiểm tra bottleneck ở concurrency/DB/API. Số lượng unacked cao hơn không phải tiến độ xử lý.

## 17. Câu hỏi ôn tập nhanh

**Câu 1.** `basic.qos` dùng để giới hạn điều gì?

**Đáp án:** Cửa sổ delivery **đã giao nhưng chưa được xác nhận** trong AMQP 0-9-1, chủ yếu bằng `prefetch_count`.

**Câu 2.** `basicQos(10)` trong RabbitMQ có đồng nghĩa một channel chỉ được giữ tổng 10 unacked không?

**Đáp án:** Không khi có nhiều consumer và `global=false`; mỗi consumer thường được hạn mức riêng 10.

**Câu 3.** Có thể đăng ký nhiều consumer trên một channel không?

**Đáp án:** Có. Mỗi `basicConsume` tạo subscription riêng, nhưng cùng channel có một không gian delivery tag.

**Câu 4.** Prefetch per-consumer có làm ACK multiple trở thành per-consumer không?

**Đáp án:** Không. `basicAck(tag,true)` vẫn xác nhận những delivery outstanding có tag không vượt quá mốc **trên channel**.

**Câu 5.** `basicQos(0)` có nghĩa ngừng nhận message không?

**Đáp án:** Không, nó có nghĩa không giới hạn count bằng prefetch QoS.

**Câu 6.** Giá trị prefetch mặc định có phải lúc nào cũng là 250 không?

**Đáp án:** Không. Cần phân biệt cấu hình RabbitMQ broker với default và cấu hình của Spring AMQP/client.

**Câu 7.** RabbitMQ 4.3 thay đổi gì về `global=true`?

**Đáp án:** Per-channel/global QoS deprecated và bị vô hiệu hóa mặc định; khuyến nghị per-consumer.

**Câu 8.** Khi có hai per-consumer limit và một global limit legacy, chúng hoạt động ra sao?

**Đáp án:** Trên broker còn hỗ trợ, các hạn mức được áp dụng độc lập; phải còn credit ở cả hai để broker giao thêm.

**Câu 9.** Có thể ACK delivery tag của channel A trên channel B không?

**Đáp án:** Không. Có thể bị lỗi protocol hoặc ACK nhầm delivery của B.

**Câu 10.** Prefetch có giới hạn số lần `basic.get` polling như `basic.consume` không?

**Đáp án:** Không. Prefetch không điều tiết pull API theo cùng cách.

**Câu 11.** Có phải tăng prefetch luôn tăng throughput?

**Đáp án:** Không. Phụ thuộc khả năng xử lý thực tế, DB/API pool, CPU, network, batch và consumer concurrency.

**Câu 12.** Khi worker chết với nhiều unacked, chuyện gì có thể xảy ra?

**Đáp án:** Delivery chưa ACK có thể requeue/redeliver; cần idempotency và kế hoạch phục hồi.

**Câu 13.** Spring `AUTO` có phải AMQP `autoAck=true` không?

**Đáp án:** Không. Spring AUTO thường ACK sau khi listener thành công; AMQP no-ack không chờ kết quả callback.

**Câu 14.** Prefetch có giúp publisher tự chậm lại khi queue backlog tăng không?

**Đáp án:** Không. Cần rate limiting/backpressure ở publisher và theo dõi broker alarms.

## 18. Tài liệu tham khảo

Các cơ chế trong bài phụ thuộc **giao thức AMQP 0-9-1**, RabbitMQ version, Java Client và Spring AMQP container:

- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): khác biệt AMQP vs RabbitMQ, `global`, nhiều consumer trên một channel, default consumer prefetch.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): cửa sổ unacked, semantics ACK/NACK, `basic.get`, quorum prefetch cap và throughput.
- [RabbitMQ — Deprecated Features](https://www.rabbitmq.com/docs/deprecated-features): xem tình trạng tính năng QoS global trong RabbitMQ 4.3+.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): subscriptions, redelivery, consumer acknowledgement timeout và lifecycle.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `basicQos`, `basicConsume`, channel/connection và callbacks.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): backpressure tài nguyên ở broker.
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `prefetchCount`, `globalQos`, `batchSize` và default prefetch 250.
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html): Simple và Direct listener containers.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): `@RabbitListener` và container auto-configuration.

## 19. Tổng kết

**`basic.qos` điều chỉnh số delivery chưa được xác nhận, nhưng “cấu hình trên channel” không đồng nghĩa “giới hạn chia chung cho channel”.** Trong RabbitMQ, `global=false` thông thường áp dụng `prefetch_count` **riêng cho mỗi consumer mới**, kể cả khi hai consumer được đăng ký trên **cùng một channel**. Ngược lại, **delivery tag và ACK multiple vẫn có phạm vi channel**.

`global=true` từng được dùng để đặt giới hạn unacked tổng trên channel, nhưng cơ chế này **deprecated và bị vô hiệu hóa mặc định từ RabbitMQ 4.3**; hệ thống mới nên chọn per-consumer QoS, đồng thời giới hạn concurrency thực sự ở ứng dụng. `basicQos(0)` không có nghĩa dừng giao và không bảo đảm unlimited thực tế; `basic.get` cũng không chịu prefetch như `basic.consume`.

Khi triển khai RabbitMQ với Java hoặc Spring AMQP, hãy đặt QoS trước khi đăng ký consumer, kiểm tra **consumer count thực tế trên từng queue**, chọn mức prefetch theo CPU/DB/API và payload, ACK đúng delivery trên đúng channel, và giám sát ready/unacked/ack rate/redelivery. Muốn điều tiết tải end-to-end, cần kết hợp **prefetch, xử lý idempotent, retry có giới hạn, dead-letter, publisher confirms, rate limiting và resource alarms**, thay vì mong một tham số QoS giải quyết mọi nút thắt.
