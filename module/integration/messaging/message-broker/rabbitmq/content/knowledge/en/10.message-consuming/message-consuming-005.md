# Phân biệt trạng thái ready và unacknowledged trong queue

> **Chương:** Nhận thông điệp  
> **Bài học:** Phân biệt trạng thái ready và unacknowledged trong queue  
> **Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ, sử dụng exchange, queue, binding, routing và cơ chế gửi/nhận bằng Java hoặc Spring AMQP; thực hành publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích sự khác nhau giữa **Ready** (message đang chờ giao) và **Unacked** (message đã giao nhưng chưa được consumer xác nhận) trong một queue RabbitMQ.
2. Đọc đúng các chỉ số `messages_ready`, `messages_unacknowledged` và `messages`, phân biệt **backlog** với số message đã xử lý trong lịch sử.
3. Dự đoán thay đổi trạng thái khi `basic.get`/`basic.consume`, `basic.ack`, `basic.nack`/`basic.reject`, auto-ack, đóng channel hoặc mất connection.
4. Giải thích prefetch giới hạn số delivery chưa ACK và vì sao tăng `Unacked` có thể cho biết consumer chậm, kẹt hoặc xử lý quá nhiều việc cùng lúc.
5. Phân biệt acknowledgement của consumer với publisher confirm của producer, tránh nhầm “message rời Ready” là “nghiệp vụ thành công”.
6. Thực hành với RabbitMQ Java Client và đối chiếu Management UI, CLI, HTTP API; kết nối kiến thức với Spring AMQP listener.
7. Xây dựng chính sách ACK, retry, dead-letter, idempotency và quan sát phù hợp với yêu cầu độ tin cậy.

**Kết quả cần đạt:** từ một queue trống, gửi ba message; lấy một message với manual ACK và giữ nó chưa xác nhận để thấy **Ready = 2, Unacked = 1, Total = 3**; thử ACK hoặc đóng channel để quan sát hai kết quả khác nhau.

> **Phạm vi bài học:** tập trung vào **trạng thái message khi tiêu thụ**. Mọi thao tác gửi, ACK hoặc thử lỗi chỉ được thực hiện trên queue lab do bạn quản lý. Không purge, delete hoặc requeue message của queue production để tạo số liệu minh họa.

## 2. Ready và Unacked nằm ở đâu trong vòng đời message?

Khi publisher gửi thông điệp tới exchange, RabbitMQ dùng binding để định tuyến vào một hoặc nhiều queue. Với mỗi queue được định tuyến, message có thể chờ được giao hoặc đã được giao tới consumer.

```mermaid
flowchart LR
    P["Publisher"] -->|"basic.publish"| X{"Exchange"}
    X -->|"Route theo binding"| Q[("Queue")]
    Q --> R["Ready\nchưa giao tới consumer"]
    R -->|"basic.consume / basic.get\nmanual ACK"| U["Unacked\nđã giao, chờ ACK/NACK"]
    U -->|"basic.ack"| D["Hoàn tất\nrời queue"]
    U -->|"basic.nack\nrequeue=true"| R
    U -->|"Channel/connection đóng\ntrước ACK"| R
    U -->|"basic.reject/nack\nrequeue=false"| DLX["Loại khỏi queue\nhoặc dead-letter nếu có DLX"]
```

Có ba khái niệm cần tách biệt:

| Khái niệm | UI/metric | Ý nghĩa |
|---|---|---|
| **Ready** | `Ready` / `messages_ready` | Message **đang chờ và có thể được giao** tới consumer theo trạng thái queue. |
| **Unacked** (unacknowledged) | `Unacked` / `messages_unacknowledged` | Message đã **được broker giao** cho consumer dùng manual acknowledgement, nhưng broker **chưa nhận xác nhận cuối cùng**. |
| **Total** | `Total` / `messages` | Tổng message còn hiện diện trong hai nhóm trên ở một thời điểm quan sát. |

Trong tình huống không có biến động đồng thời và các con số là cùng snapshot:

\[
\text{Total} = \text{Ready} + \text{Unacked}
\]

Ví dụ:

```text
Ready   = 7  (đang chờ consumer lấy)
Unacked = 3  (đã giao, chưa ACK)
Total   = 10 (còn trong phạm vi queue)
```

**Không diễn giải sai:** `Total=10` **không** có nghĩa “đã gửi tổng cộng 10 message từ khi hệ thống khởi động”. Đây là **số đang tồn đọng**, giảm khi consumer ACK, message hết TTL, bị từ chối không requeue hoặc bị xóa bởi chính sách/vận hành.

### 2.1 Ready không có nghĩa dữ liệu chỉ nằm trong RAM

Từ `Ready` là **trạng thái delivery**, không phải khẳng định message chỉ ở RAM hay đĩa. Cách broker lưu message phụ thuộc loại queue (classic/quorum), cấu hình durability, persistence, phiên bản RabbitMQ, áp lực bộ nhớ/đĩa và cơ chế lưu trữ.

Message Ready có thể là persistent trên durable queue; message Unacked vẫn được broker theo dõi cho đến khi xử lý acknowledgement hoặc channel/connection thay đổi. Không dùng hai con số này để suy trực tiếp mức độ bền vững qua mất điện.

### 2.2 Unacked không đồng nghĩa consumer đã xử lý xong

Giả sử Billing nhận `payment.completed` rồi bắt đầu ghi dữ liệu hóa đơn:

```text
Message Ready
    ↓ được broker giao
Message Unacked
    ↓ consumer validate JSON
    ↓ gọi DB
    ↓ commit transaction
    ↓ consumer gửi basic.ack
Message rời queue
```

Trong toàn bộ giai đoạn consumer validate, gọi DB và chuẩn bị ACK, message thường vẫn là **Unacked**. Broker không biết nghiệp vụ đã thành công chỉ từ việc message được giao. Ngược lại, nếu ứng dụng ACK trước khi lưu DB, message có thể rời queue **trước khi công việc thực sự hoàn tất**, tạo rủi ro mất tác vụ.

## 3. Bảng chuyển trạng thái theo từng thao tác

Giả sử queue có một message M và không có hoạt động khác. Những chuyển trạng thái cơ bản:

| Sự kiện | Ready | Unacked | Total | Điều cần nhớ |
|---|---:|---:|---:|---|
| Queue vừa tạo, rỗng | 0 | 0 | 0 | Chưa có backlog. |
| Publish M được route vào queue | 1 | 0 | 1 | M đang chờ consumer. |
| Consumer nhận M với `autoAck=false` | 0 | 1 | 1 | M đã giao nhưng còn trong trách nhiệm xác nhận của consumer. |
| Consumer ACK M | 0 | 0 | 0 | M rời queue sau acknowledgement hợp lệ. |
| Thay vì ACK, consumer NACK M với `requeue=true` | 1 | 0 | 1 | M lại có thể được giao; có thể chuyển ngay tới consumer khác. |
| Consumer NACK M với `requeue=false` | 0 | 0 | 0 | M rời queue nguồn; đi DLX **nếu được cấu hình và route được**. |
| Connection có M Unacked bị đóng | Có thể về 1 | Có thể về 0 | 1 | Broker xử lý delivery chưa ACK để giao lại. |
| Consumer nhận M với `autoAck=true` | 0 | 0 | 0 | Broker coi delivery hoàn tất khi giao, không chờ xử lý nghiệp vụ. |

**Bảng minh họa một message trên queue không có luồng cạnh tranh.** Trong hệ thống thật, hàng chục publisher/consumer có thể hoạt động đồng thời; UI cũng cập nhật theo nhịp, nên không kỳ vọng luôn nhìn thấy từng bước như hình tĩnh.

### 3.1 Chuỗi A — manual ACK thành công

```mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ queue
    participant C as Consumer
    participant DB as Database
    P->>B: Publish M
    Note over B: Ready=1, Unacked=0
    B->>C: basic.deliver M
    Note over B: Ready=0, Unacked=1
    C->>DB: Xử lý và commit M
    DB-->>C: Success
    C-->>B: basic.ack(deliveryTag)
    Note over B: Ready=0, Unacked=0
```

### 3.2 Chuỗi B — consumer chết trước ACK

```mermaid
sequenceDiagram
    participant B as RabbitMQ queue
    participant A as Consumer A
    participant C as Consumer B
    B->>A: Deliver M (manual ack)
    Note over B: Ready=0, Unacked=1
    Note over A: Process crash / connection lost
    B->>B: Requeue delivery chưa ACK
    Note over B: Ready có thể tăng lại
    B->>C: Redeliver M
    Note over B: Ready=0, Unacked=1
    C-->>B: basic.ack sau xử lý
    Note over B: M rời queue
```

Một message có thể **xuất hiện lại ở Ready** sau khi từng ở Unacked. Đây là hành vi phục hồi bình thường, không tự chứng minh publisher đã gửi hai lần.

### 3.3 Ready giảm nhanh không chứng minh message bị mất

Nếu publisher gửi 100 message, consumer hoạt động với tốc độ cao và ACK ngay sau xử lý, Ready có thể dao động gần 0. Nếu quan sát chỉ vài giây một lần, bạn có thể **không thấy** 100 message trong queue dù mọi message đã đến và được xử lý.

Để kiểm tra luồng thực tế, cần xem thêm **publish rate, deliver/get rate, acknowledgement rate, logs/transaction records và DLQ**, thay vì dựa trên một snapshot Ready duy nhất.

## 4. Manual acknowledgement: ai chịu trách nhiệm xóa Unacked?

Với manual ACK (`autoAck=false`), RabbitMQ giao mỗi delivery kèm **delivery tag**. Sau khi consumer xử lý nghiệp vụ thành công, nó gọi:

```java
long tag = delivery.getEnvelope().getDeliveryTag();
channel.basicAck(tag, false);
```

- `deliveryTag` là số định danh delivery **trong phạm vi channel nhận**; không phải ID nghiệp vụ của message.
- `multiple=false` chỉ ACK một delivery có tag chỉ định.
- `multiple=true` có thể ACK nhiều delivery chưa được ACK đến tag đó; dùng sai dễ ACK cả những message chưa xử lý.
- ACK phải gửi **trên đúng channel nhận delivery**. ACK sai channel, gửi lại tag đã ACK hoặc dùng tag không hợp lệ có thể dẫn đến lỗi giao thức `PRECONDITION_FAILED` và broker đóng channel.
- ACK được gửi **sau** khi tác dụng phụ nghiệp vụ đã hoàn tất theo quy tắc an toàn của hệ thống.

### 4.1 `basic.reject` và `basic.nack`

```java
// Đưa delivery về queue để giao lại:
channel.basicNack(tag, false, true);

// Không requeue delivery; queue có DLX thì có thể dead-letter:
channel.basicNack(tag, false, false);

// Reject một message không requeue:
channel.basicReject(tag, false);
```

Tham số thứ hai của `basicNack(tag, multiple, requeue)` điều khiển phạm vi nhiều delivery; tham số thứ ba mới là **có requeue hay không**. `basicReject(tag, requeue)` xử lý một delivery và không có tham số multiple.

**Cảnh báo poison message:** nếu mọi lỗi đều NACK `requeue=true` và consumer tiếp tục lấy ngay, một message sai schema có thể quay vòng liên tục. Phân loại lỗi vĩnh viễn/tạm thời, dùng retry có backoff và DLQ phù hợp thay vì requeue vô hạn.

### 4.2 ACK không thay đổi những queue khác

Một fanout/topic exchange có thể phát **một bản sao vào mỗi queue phù hợp**. Consumer Billing ACK delivery ở `billing.q` **không** làm message tương ứng trong `audit.q` biến mất. Ready/Unacked/Total là chỉ số của **từng queue**, không phải một “trạng thái chung của message trên toàn broker”.

### 4.3 Consumer ACK khác publisher confirm

| Cơ chế | Hướng giao tiếp | Điều xác nhận | Điều không xác nhận |
|---|---|---|---|
| **Publisher confirm** | Broker → publisher | Broker đã xử lý/chấp nhận trách nhiệm lần publish theo semantics tương ứng. | Consumer đã nhận và commit nghiệp vụ. |
| **Consumer acknowledgement** | Consumer → broker | Consumer báo delivery đã được xử lý xong ở phía mình. | Publisher không còn cần retry, hoặc subscriber khác đã xong. |
| **`basic.return`** | Broker → publisher | Message không định tuyến tới queue khi `mandatory=true`, tùy alternate exchange. | Không nói consumer đã xử lý lỗi. |

Nếu publisher nhận confirm ACK, queue có thể vẫn **Ready** vì chưa có consumer. Nếu consumer đã lấy nhưng chưa ACK, queue có thể có **Unacked**. Phải nhìn đúng từng tầng của luồng.

## 5. Auto-ack: vì sao message có thể bỏ qua Unacked?

Trong Java Client:

```java
channel.basicConsume(
        "lab.ready-unacked.q",
        true, // autoAck=true
        deliverCallback,
        cancelCallback
);
```

Khi bật `autoAck=true`, broker coi delivery đã được xác nhận khi gửi tới client; consumer không cần gọi `basicAck`. Message có thể rời queue rất nhanh và **không hiện ổn định trong Unacked**.

Ưu điểm: ít mã xử lý ACK, throughput có thể cao trong một số tình huống dữ liệu không quan trọng. Rủi ro: nếu tiến trình nhận message rồi crash trước khi ghi DB, message đã rời queue và **không tự giao lại** vì chưa hoàn thành nghiệp vụ.

| Chế độ | Thời điểm broker coi delivery hoàn tất | Phù hợp |
|---|---|---|
| **Manual ACK** | Khi broker nhận ACK của consumer sau xử lý | Payment/order/work queue cần tránh mất tác vụ, chấp nhận redelivery và xử lý trùng. |
| **Auto ACK** | Khi broker giao delivery, không đợi nghiệp vụ hoàn tất | Một số luồng best-effort, chấp nhận mất khi client lỗi và hiểu giới hạn độ tin cậy. |

**Không bật autoAck chỉ để chỉ số Unacked bằng 0.** Dashboard đẹp hơn không có nghĩa hệ thống an toàn hơn.

## 6. `basic.consume`, `basic.get` và prefetch

### 6.1 Push consumer — `basic.consume`

Đây là cách dùng phổ biến cho ứng dụng xử lý liên tục: RabbitMQ đẩy message đến consumer đã đăng ký khi có message và consumer có khả năng nhận.

```java
channel.basicConsume(
        "lab.ready-unacked.q",
        false, // manual ack
        (consumerTag, delivery) -> {
            long tag = delivery.getEnvelope().getDeliveryTag();

            // Validate, xử lý nghiệp vụ, ghi transaction...
            process(delivery.getBody());

            channel.basicAck(tag, false);
        },
        consumerTag -> System.out.println("Cancelled: " + consumerTag)
);
```

`process` đại diện cho nghiệp vụ của ứng dụng, chưa định nghĩa trong snippet. Trong code thật cần xử lý exception, retry, idempotency và shutdown có kiểm soát. **Không ACK khi nghiệp vụ ném lỗi** rồi coi message hoàn tất.

### 6.2 Polling một lần — `basic.get`

```java
GetResponse response = channel.basicGet(
        "lab.ready-unacked.q",
        false // manual ack
);
if (response != null) {
    long tag = response.getEnvelope().getDeliveryTag();
    // Chưa ACK thì message chuyển sang Unacked.
    channel.basicAck(tag, false);
}
```

`basic.get` giúp **lấy đúng một message** theo yêu cầu, rất hữu ích cho lab để giữ message ở Unacked. Nhưng không nên tạo vòng `basic.get` polling liên tục cho hệ thống throughput cao. Thường nên dùng `basic.consume`.

Đặc biệt, **prefetch không áp dụng cho `basic.get` theo cách áp cho push consumers**; đừng dựa vào `basicQos(1)` để suy ra polling basic.get chỉ có một delivery chưa ACK. Trong bài lab, chính mã ứng dụng chỉ gọi một lần `basicGet` nên có một delivery in-flight.

### 6.3 Prefetch và số lượng Unacked

Khi dùng `basic.consume` với manual ack, có thể đặt QoS:

```java
channel.basicQos(1);
```

Với RabbitMQ, `basicQos(1)` ở phạm vi mặc định thường thiết lập **giới hạn một delivery chưa ACK cho mỗi consumer được áp dụng**, theo ngữ nghĩa prefetch của RabbitMQ. Khi consumer chưa ACK delivery đó, broker sẽ không tiếp tục đẩy thêm delivery cho consumer này cho tới khi có chỗ trống.

```text
Queue Ready=9, Unacked=1
Consumer A: prefetch=1, đang xử lý M1
Broker: đợi A ACK rồi mới giao thêm cho A
```

| Prefetch | Điều có thể quan sát | Trade-off |
|---|---|---|
| `1` | Mỗi consumer nhận tối đa một delivery Unacked tại thời điểm thường | Dễ giữ thứ tự xử lý cục bộ, ít message in-flight nhưng throughput có thể thấp nếu xử lý lâu. |
| `10` | Một consumer có thể giữ đến khoảng 10 delivery chưa ACK | Tận dụng xử lý song song/batching, nhưng giữ nhiều message đang Unacked. |
| `0` | Thông thường nghĩa không áp giới hạn prefetch | Có nguy cơ nhiều delivery chưa ACK/áp lực memory nếu consumer xử lý chậm. |

**Chú ý RabbitMQ:** semantics prefetch có thể khác phần mô tả AMQP 0-9-1 chung; RabbitMQ áp dụng prefetch count độc lập cho mỗi consumer trong cấu hình `global=false` thường dùng. Nếu cần giới hạn phối hợp trên channel, đọc hướng dẫn QoS của đúng phiên bản client/broker.

Không kỳ vọng `Unacked` **luôn bằng** `prefetchCount × số consumer`: đó chỉ là một **giới hạn lý thuyết trong điều kiện tương ứng**, còn số thực tế phụ thuộc lượng message, consumer speed, độ trễ ACK và QoS scope.

## 7. Các tình huống nhiều consumer và thay đổi trạng thái

### 7.1 Hai consumer trên cùng một queue

```mermaid
flowchart TB
    Q[("jobs.q\nReady=8, Unacked=2")] -->|"Delivery 1"| A["Worker A\nUnacked=1"]
    Q -->|"Delivery 2"| B["Worker B\nUnacked=1"]
```

Nếu A và B cùng nhận từ `jobs.q` với prefetch=1, có thể có 2 delivery Unacked, mỗi consumer giữ một. **Không có bản sao riêng của mọi message cho từng worker**. Sau khi A ACK, broker có thể giao message Ready tiếp theo cho A.

### 7.2 Consumer xử lý chậm

Ví dụ queue có 1.000 message, 5 consumer, mỗi consumer prefetch=10:

- `Ready` có thể còn khoảng 950, `Unacked` khoảng 50 khi các consumer đã được giao đủ.
- Nếu consumer mất nhiều thời gian, Unacked có thể duy trì gần 50.
- Khi xử lý xong và ACK, message biến mất khỏi Unacked; broker có thể giao message mới, đưa Unacked tăng lên lại.
- `Ready` tăng liên tục nếu publish rate vượt tổng throughput xử lý, dù mọi consumer đều đang chạy.

Đây là ví dụ định tính; số thực tế phụ thuộc thời điểm lấy mẫu, tốc độ xử lý, policy và khả năng broker.

### 7.3 Consumer mất kết nối trước ACK

Khi channel/connection chứa các delivery chưa ACK bị đóng, RabbitMQ có thể **requeue** các delivery đó, đưa message trở lại vị trí phù hợp để consumer khác nhận. Khi có consumer đang chờ, message có thể được giao lại **gần như ngay lập tức**, khiến UI không kịp hiển thị Ready tăng.

Cờ `delivery.getEnvelope().isRedeliver()` trong Java Client có thể giúp quan sát delivery đã từng được phát, nhưng **không** thay thế lưu vết nghiệp vụ/idempotency. Message có thể bị publish trùng từ phía publisher mà không có cờ redelivered.

### 7.4 Timeout acknowledgement

RabbitMQ có cơ chế **consumer delivery acknowledgement timeout** trong những cấu hình/phiên bản tương ứng. Nếu consumer giữ delivery quá lâu mà không ACK, broker có thể đóng channel với một protocol exception và đưa các delivery chưa ACK trở lại để giao lại.

Vì thế, `Unacked` cao kéo dài có thể dẫn đến hậu quả vận hành, không chỉ là “worker đang bận”. Hãy đo thời gian xử lý thực tế, cấu hình prefetch và timeout phù hợp; không tăng timeout vô hạn để che lỗi.

### 7.5 Những thay đổi không nằm trong chuyển Ready → Unacked → ACK

- **Message TTL:** message đang Ready có thể hết hạn và bị loại/dead-letter; message đang Unacked không được coi là message Ready mới chỉ vì TTL đã trôi qua.
- **Queue max-length/overflow:** có thể làm message Ready bị loại hoặc publisher bị từ chối tùy policy.
- **Purge:** loại bỏ message **Ready**, không trực tiếp lấy lại message đã Unacked.
- **Queue delete:** xóa tài nguyên queue và dữ liệu/consumer liên quan; không phải thao tác ACK.
- **Quorum queue delivery limit:** một message lặp redelivery quá giới hạn có thể bị loại hoặc dead-letter theo cấu hình queue/broker.

Không quy mọi lần giảm `Total` cho consumer ACK; cần xem TTL, DLX, queue policies, administrative changes và logs.

## 8. Lab Java: nhìn thấy Ready → Unacked → ACK hoặc requeue

Bài lab sử dụng **RabbitMQ Java Client**, Java 17+ và Maven. Để nhìn thấy trạng thái Unacked ổn định, chương trình sẽ **lấy một message bằng `basicGet(..., false)` rồi chờ bạn nhấn Enter** trước khi ACK/NACK. Nhờ vậy có thể quan sát queue ngay cả khi chưa có một consumer subscription dài hạn.

### 8.1 Chuẩn bị môi trường

Giả định:

- RabbitMQ đang chạy và có AMQP listener tại `127.0.0.1:5672`; Management Plugin tại `http://127.0.0.1:15672`.
- Bạn có vhost lab, ví dụ `/`, và tài khoản với quyền cấu hình/đọc/ghi phù hợp.
- Chỉ thao tác trên queue **`lab.ready-unacked.005.q`** dành cho bài này.
- Không có tiến trình khác đang đọc queue; không có TTL/overflow policy làm message tự biến mất trong thời gian thực hành.
- Dùng **message nghiệp vụ giả lập**, không có thông tin cá nhân hoặc dữ liệu thanh toán thật.

**Đừng chọn queue production để làm thí nghiệm.** Nếu queue lab đã có message của bài học khác, không purge/xóa để tạo số liệu đẹp; đổi tên queue thử nghiệm trong code hoặc hoàn tất xử lý dữ liệu lab cũ một cách có chủ đích.

### 8.2 Cấu trúc dự án

```text
rabbitmq-ready-unacked-lab/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── demo/
                └── QueueStateLab.java
```

**`pom.xml`**:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">

    <modelVersion>4.0.0</modelVersion>
    <groupId>demo</groupId>
    <artifactId>rabbitmq-ready-unacked-lab</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>com.rabbitmq</groupId>
            <artifactId>amqp-client</artifactId>
            <version>5.25.0</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.1</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Đây là cấu hình minh họa với RabbitMQ Java Client 5.x. Dự án thực tế nên dùng phiên bản dependency được quản lý và kiểm tra tính tương thích với broker.

### 8.3 Mã `QueueStateLab.java`

```java
package demo;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.Set;
import java.util.UUID;

public class QueueStateLab {

    // Queue lab cố định, tránh vô tình thao tác lên queue production.
    private static final String QUEUE = "lab.ready-unacked.005.q";

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
        return value == null || value.isBlank() ? fallback : value;
    }

    private static ConnectionFactory factory() {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        factory.setPort(
                Integer.parseInt(env("RABBITMQ_PORT", "5672")));
        factory.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        factory.setUsername(env("RABBITMQ_USER", "guest"));
        factory.setPassword(env("RABBITMQ_PASS", "guest"));
        return factory;
    }

    private static void setup(Channel channel) throws Exception {
        // Queue durable, non-exclusive và không auto-delete.
        channel.queueDeclare(QUEUE, true, false, false, null);
        System.out.println("Lab queue ready: " + QUEUE);
    }

    private static void send(Channel channel, int count)
            throws Exception {
        if (count < 1 || count > 20) {
            throw new IllegalArgumentException(
                    "Send between 1 and 20 lab messages");
        }

        setup(channel);
        channel.confirmSelect();

        for (int i = 1; i <= count; i++) {
            String eventId = UUID.randomUUID().toString();
            String body = """
                    {"eventId":"%s",
                     "eventType":"lab.job.created",
                     "sequence":%d}
                    """.formatted(eventId, i);

            AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                            .contentType("application/json")
                            .contentEncoding("UTF-8")
                            .deliveryMode(2)
                            .messageId(eventId)
                            .build();

            channel.basicPublish(
                    "", // default direct exchange
                    QUEUE, // routing key = tên queue với default exchange
                    properties,
                    body.getBytes(StandardCharsets.UTF_8)
            );
        }

        channel.waitForConfirmsOrDie(5_000);
        System.out.println("Published " + count + " lab messages");
    }

    private static void inspect(Channel channel) throws Exception {
        // Passive declare đọc thông tin hiện có, không tạo queue.
        AMQP.Queue.DeclareOk info =
                channel.queueDeclarePassive(QUEUE);

        System.out.println("Queue = " + info.getQueue());
        System.out.println(
                "Ready = " + info.getMessageCount());
        System.out.println(
                "Registered consumers = " + info.getConsumerCount());
        System.out.println(
                "To view Unacked and Total: use Management UI/CLI/API");
    }

    private static void hold(Channel channel, String mode)
            throws Exception {

        // AutoAck=false: delivery sẽ chuyển sang Unacked.
        GetResponse response = channel.basicGet(QUEUE, false);

        if (response == null) {
            System.out.println("Queue has no Ready messages");
            return;
        }

        long tag = response.getEnvelope().getDeliveryTag();
        String body = new String(
                response.getBody(), StandardCharsets.UTF_8);

        System.out.println("Received: " + body);
        System.out.println("DeliveryTag = " + tag);
        System.out.println(
                "Redelivered = "
                        + response.getEnvelope().isRedeliver());
        System.out.println(
                "Message is now UNACKED until disposition/close");
        System.out.println(
                "Observe Ready/Unacked/Total, then press Enter...");
        System.in.read();

        switch (mode) {
            case "hold-ack" -> {
                channel.basicAck(tag, false);
                System.out.println("ACK sent");
            }
            case "hold-requeue" -> {
                channel.basicNack(tag, false, true);
                System.out.println("NACK requeue=true sent");
            }
            case "hold-close" ->
                    System.out.println(
                            "No ACK. Channel will close on return");
            default -> throw new IllegalArgumentException(mode);
        }
        // Trong hold-close: try-with-resources của main đóng channel.
        // Broker requeue delivery còn Unacked.
    }

    private static void autoGet(Channel channel) throws Exception {
        // Chỉ để minh họa chế độ best-effort. Broker không đợi ACK.
        GetResponse response = channel.basicGet(QUEUE, true);
        if (response == null) {
            System.out.println("No Ready message");
            return;
        }

        System.out.println("Auto-acked at delivery:");
        System.out.println(new String(
                response.getBody(), StandardCharsets.UTF_8));
        System.out.println(
                "No basicAck call; no stable Unacked state");
    }

    private static void usage() {
        System.out.println(
                "Usage: QueueStateLab setup|send [1..20]|inspect"
                + "|hold-ack|hold-requeue|hold-close|auto-get");
    }

    public static void main(String[] args) throws Exception {
        Set<String> modes = Set.of(
                "setup", "send", "inspect", "hold-ack",
                "hold-requeue", "hold-close", "auto-get");

        if (args.length < 1 || args.length > 2
                || !modes.contains(args[0])
                || (args.length == 2 && !args[0].equals("send"))) {
            usage();
            return;
        }

        try (Connection connection = factory().newConnection();
             Channel channel = connection.createChannel()) {

            switch (args[0]) {
                case "setup" -> setup(channel);
                case "send" -> {
                    int count = args.length == 2
                            ? Integer.parseInt(args[1]) : 3;
                    send(channel, count);
                }
                case "inspect" -> inspect(channel);
                case "hold-ack", "hold-requeue", "hold-close" ->
                        hold(channel, args[0]);
                case "auto-get" -> autoGet(channel);
                default -> throw new IllegalStateException(args[0]);
            }
        }
    }
}
```

### 8.4 Vai trò của từng mode

| Mode | Việc làm | Tác động trạng thái dự kiến |
|---|---|---|
| `setup` | Declare queue lab durable, không publish | Queue tồn tại, không tự dọn message cũ. |
| `send 3` | Publish ba message persistent, đợi confirm | Nếu chưa có consumer: Ready tăng 3, Unacked không đổi. |
| `inspect` | Passive declare queue | Đọc được **Ready** và consumer count; không cung cấp Unacked. |
| `hold-ack` | `basicGet(autoAck=false)`, chờ Enter rồi ACK | Khi chờ: Ready giảm 1, Unacked tăng 1; sau ACK: Total giảm 1. |
| `hold-requeue` | Nhận manual rồi NACK `requeue=true` | Khi chờ: Unacked tăng 1; sau NACK: message lại sẵn để giao. |
| `hold-close` | Nhận manual rồi đóng channel mà không ACK | Broker requeue delivery chưa ACK khi channel/connection kết thúc. |
| `auto-get` | `basicGet(autoAck=true)` | Message rời Ready/Total mà không chờ nghiệp vụ ACK. |

**Lưu ý:** `setup`/`send` không xóa queue cũ. Nếu queue cùng tên tồn tại với thuộc tính khác, một declaration có thể gặp `406 PRECONDITION_FAILED` và làm channel đóng. Không tự purge/delete queue đang được người khác dùng; chọn tên lab khác và làm lại.

### 8.5 Cấu hình tài khoản

Mặc định code nối `127.0.0.1:5672`, vhost `/`, `guest/guest`; RabbitMQ thường chỉ cho `guest` kết nối từ loopback. Với broker riêng, đặt biến môi trường thay vì ghi thông tin thật vào mã nguồn.

**Bash:**

```bash
export RABBITMQ_HOST=127.0.0.1
export RABBITMQ_PORT=5672
export RABBITMQ_VHOST=/
export RABBITMQ_USER=lab-admin
read -r -s -p "RabbitMQ password: " RABBITMQ_PASS
echo
export RABBITMQ_PASS
```

**PowerShell:**

```powershell
$env:RABBITMQ_HOST = "127.0.0.1"
$env:RABBITMQ_PORT = "5672"
$env:RABBITMQ_VHOST = "/"
$env:RABBITMQ_USER = "lab-admin"
$env:RABBITMQ_PASS = Read-Host "RabbitMQ password"
```

Trong triển khai thật, dùng tài khoản theo service/vhost, secret manager và TLS khi phù hợp; không đặt password trong command history hoặc repository.

### 8.6 Bước 1 — tạo queue và gửi ba message

Từ thư mục chứa `pom.xml`:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.QueueStateLab -Dexec.args=setup
mvn -q compile exec:java -Dexec.mainClass=demo.QueueStateLab -Dexec.args="send 3"
mvn -q compile exec:java -Dexec.mainClass=demo.QueueStateLab -Dexec.args=inspect
```

PowerShell:

```powershell
mvn -q compile exec:java "-Dexec.mainClass=demo.QueueStateLab" "-Dexec.args=setup"
mvn -q compile exec:java "-Dexec.mainClass=demo.QueueStateLab" "-Dexec.args=send 3"
mvn -q compile exec:java "-Dexec.mainClass=demo.QueueStateLab" "-Dexec.args=inspect"
```

Nếu queue ban đầu rỗng và không có consumer, kết quả:

```text
Ready   = 3
Unacked = 0
Total   = 3
```

`inspect` chỉ in Ready, không in Unacked hoặc Total; hai số sau xem trong Management UI, CLI hoặc HTTP API.

### 8.7 Bước 2 — giữ một message ở Unacked

Ở terminal A:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.QueueStateLab -Dexec.args=hold-ack
```

**Đừng nhấn Enter ngay.** Terminal in body và delivery tag của message đã lấy. Ở terminal B hoặc Management UI, xem queue. Giả sử chưa có consumer khác:

```text
Ready   = 2
Unacked = 1
Total   = 3
```

Giải thích: message đã được giao nhưng broker vẫn giữ trách nhiệm cho delivery này vì chưa nhận ACK. `Total` không giảm khi chuyển một message từ Ready sang Unacked.

Quay lại terminal A và nhấn Enter. Chương trình gọi `basicAck(tag, false)`:

```text
Ready   = 2
Unacked = 0
Total   = 2
```

Nếu user interface chưa cập nhật, refresh sau khi chương trình in `ACK sent` và channel/connection đóng. Không suy từ một snapshot chậm rằng ACK thất bại.

### 8.8 Bước 3 — tái hiện requeue và redelivery

Giữ lại hai message Ready từ bước trước, chạy mode `hold-close`:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.QueueStateLab -Dexec.args=hold-close
```

Trong lúc chương trình chờ Enter:

```text
Ready   = 1
Unacked = 1
Total   = 2
```

Nhấn Enter. Chương trình **không ACK**, đóng channel/connection. Khi broker phát hiện channel kết thúc, delivery Unacked được requeue; khi không có consumer khác, kỳ vọng:

```text
Ready   = 2
Unacked = 0
Total   = 2
```

Để quan sát một message bị requeue, tiếp tục chạy `hold-ack` hoặc `hold-requeue`; trong điều kiện lab phù hợp, delivery có thể in `Redelivered = true`. Không đảm bảo đó sẽ là message tiếp theo theo thứ tự tuyệt đối trong mọi queue type, vì còn cơ chế ordering/requeue/priority và tác động thời điểm.

### 8.9 Bước 4 — so sánh NACK và auto-ack

Chạy `hold-requeue` trên queue test còn Ready:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.QueueStateLab -Dexec.args=hold-requeue
```

Trong lúc chờ, một message Unacked. Sau Enter, mã gọi `basicNack(tag, false, true)`; message trở lại trạng thái có thể giao, và `Total` không giảm.

Chạy `auto-get` trên một message Ready:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.QueueStateLab -Dexec.args=auto-get
```

Message này sẽ rời queue khi được giao theo auto-ack; **không có bước chờ ACK từ nghiệp vụ**. Đối chiếu sự khác biệt với `hold-ack`: manual ACK cho phép giữ trách nhiệm cho message trong quá trình xử lý.

### 8.10 Kết quả cần ghi

| Bước | Ready | Unacked | Total | Nhận xét |
|---|---:|---:|---:|---|
| Queue lab mới, chưa publish | 0 | 0 | 0 | Trống. |
| Sau `send 3` | 3 | 0 | 3 | Ba message đang chờ. |
| `hold-ack` đang chờ Enter | 2 | 1 | 3 | Một delivery chưa ACK. |
| Sau `hold-ack` | 2 | 0 | 2 | ACK xóa một message. |
| `hold-close` đang chờ Enter | 1 | 1 | 2 | Một delivery chưa ACK. |
| Sau `hold-close`, broker requeue | 2 | 0 | 2 | Message trở lại Ready. |
| `hold-requeue` khi đang chờ | 1 | 1 | 2 | Unacked tăng. |
| Sau NACK requeue | 2 | 0 | 2 | Không loại message. |
| Sau một `auto-get` | 1 | 0 | 1 | Không chờ ACK nghiệp vụ. |

Đây là **bảng nghiệm thu cho một lần chạy được kiểm soát**. Nếu chạy lệnh `send` nhiều lần, message sẽ cộng dồn. Nếu queue đã có dữ liệu, có TTL, publisher khác hoặc consumer khác, số liệu sẽ khác; **không xóa dữ liệu ngoài phạm vi lab chỉ để khớp bảng**.

## 9. Kiểm tra Ready/Unacked bằng Management UI, CLI và HTTP API

### 9.1 Management UI

Mở RabbitMQ Management UI, thông thường tại `http://127.0.0.1:15672`. Chọn đúng vhost, vào **Queues and Streams** rồi mở `lab.ready-unacked.005.q`.

Ba giá trị quan trọng:

| Trường | Ý nghĩa |
|---|---|
| **Ready** | Số message còn chờ broker giao tới consumer. |
| **Unacked** | Số message đã giao nhưng chưa được broker xác nhận hoàn tất. |
| **Total** | Số message hiện còn ở queue (Ready + Unacked theo snapshot). |

Khi chương trình `hold-ack` đang chờ Enter, kỳ vọng giao diện hiển thị `Ready=2, Unacked=1`. Sau ACK, `Unacked` giảm, `Total` giảm. Với `hold-close`, Unacked có thể chuyển về Ready khi connection kết thúc.

**Lưu ý về độ trễ thống kê:** các màn hình Management lấy dữ liệu theo chu kỳ và trạng thái thay đổi trong lúc hiển thị. Nếu số liệu không khớp ngay, kiểm tra lại sau khi broker xử lý ACK/connection close; đối chiếu CLI/API và log chương trình.

Các chỉ số bổ sung cần quan sát:

- `Consumers`: số subscription dùng `basic.consume`/listener container. **`basic.get` không tạo consumer subscription dài hạn**, nên trong lab `Consumers=0` là bình thường dù có `Unacked=1`.
- `Publish rate`: tốc độ message được publish, không phải backlog Ready hiện tại.
- `Deliver / Get rate`: tốc độ broker giao message hoặc client lấy message.
- `Ack rate`: tốc độ broker nhận acknowledgement của consumer.
- `Redeliver rate`: tín hiệu message được giao lại; có thể chỉ ra consumer crash, lỗi ACK hoặc vòng requeue.
- `Memory / Disk / Node alarms`: giúp phân biệt xử lý chậm do ứng dụng với vấn đề tài nguyên của broker.

### 9.2 CLI trên RabbitMQ node

Trên máy/node cài RabbitMQ:

```bash
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers durable
```

Nếu đang dùng Docker container tên `rabbitmq-lab`:

```bash
docker exec rabbitmq-lab rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers durable
```

Ví dụ khi `hold-ack` giữ một delivery:

```text
name                     messages_ready messages_unacknowledged messages consumers durable
lab.ready-unacked.005.q  2              1                       3        0         true
```

`consumers=0` **không mâu thuẫn** với `Unacked=1` khi delivery được lấy bằng `basic.get`, vì đó không phải consumer subscription.

Không lấy các số liệu thuộc **vhost khác** để kết luận queue trong lab. Cùng tên queue ở vhost `/` và `/training` là hai tài nguyên độc lập.

### 9.3 Management HTTP API

Vhost `/` cần mã hóa thành `%2F`:

```bash
curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.ready-unacked.005.q"
```

Trong JSON phản hồi, xem:

```json
{
  "name": "lab.ready-unacked.005.q",
  "vhost": "/",
  "messages_ready": 2,
  "messages_unacknowledged": 1,
  "messages": 3,
  "consumers": 0
}
```

Đây là **đoạn minh họa các trường đáng quan tâm**, không phải toàn bộ response của RabbitMQ. Kết quả của bạn phụ thuộc trạng thái thực tế. Lỗi HTTP `401/403` có thể do credential/permission, không phải chứng minh queue không tồn tại.

### 9.4 Vì sao `queueDeclarePassive` không cho biết Unacked?

Trong RabbitMQ Java Client:

```java
AMQP.Queue.DeclareOk info =
        channel.queueDeclarePassive("lab.ready-unacked.005.q");

System.out.println(info.getMessageCount());
System.out.println(info.getConsumerCount());
```

`getMessageCount()` của `queue.declare-ok` phản ánh số message **Ready**, không phải toàn bộ Ready + Unacked. `getConsumerCount()` là số consumer subscription. Để đọc Unacked/Total, dùng Management UI, HTTP API hoặc `rabbitmqctl list_queues`.

**Nếu queue không tồn tại**, passive declare có thể gây `404 NOT_FOUND` và đóng channel kiểm tra. Không gọi passive declare trên một channel publisher có nhiều message outstanding mà không chuẩn bị xử lý lỗi channel.

## 10. Spring AMQP: cùng trạng thái nhưng framework quản lý ACK

Trong Spring Boot, `@RabbitListener` thường tạo push consumer qua listener container. Broker vẫn sử dụng chính các trạng thái Ready và Unacked. Spring chỉ quản lý lifecycle, concurrency, conversion và acknowledgement tùy cấu hình.

### 10.1 Mode AUTO: framework ACK khi listener hoàn tất

Ví dụ:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Service;

@Service
public class OrderListenerAuto {

    @RabbitListener(queues = "lab.ready-unacked.005.q")
    public void onMessage(String body) {
        // Việc này cần thật sự hoàn thành hoặc commit trước khi return.
        System.out.println("Received: " + body);
    }
}
```

Với **`AcknowledgeMode.AUTO`** (một chế độ phổ biến), container thường ACK delivery sau khi callback hoàn tất thành công. Nếu listener ném exception, cách reject/requeue/retry phụ thuộc container, retry advice và error handler.

**AUTO của Spring AMQP không giống `autoAck=true` của RabbitMQ Java Client.** Spring `AUTO` là **container tự quản lý acknowledgement sau khi listener chạy**, còn Java Client `autoAck=true` nói broker không đợi ứng dụng ACK. Để hiểu dữ liệu có an toàn hay không, phải phân biệt rõ hai cách đặt tên rất giống nhau này.

| Cấu hình | Ai thực hiện ACK? | Broker có thấy Unacked khi xử lý? |
|---|---|---|
| RabbitMQ Java Client `basicConsume(autoAck=true)` | Broker coi delivery đã được xác nhận khi giao | Không có Unacked ổn định cho delivery đó. |
| Spring listener `AcknowledgeMode.AUTO` | Spring container ACK khi listener thành công | **Có thể có Unacked** trong thời gian listener đang xử lý. |
| Spring listener `AcknowledgeMode.MANUAL` | Ứng dụng gửi `basicAck`/`basicNack` | Có Unacked cho tới khi ứng dụng giải quyết delivery. |
| Spring listener `AcknowledgeMode.NONE` | Thực chất dùng no-ack ở mức broker | Không giữ delivery chờ manual ACK. |

Đây là một trong những **ngộ nhận quan trọng nhất** khi xem dashboard RabbitMQ cùng Spring AMQP.

### 10.2 Cấu hình MANUAL ACK và prefetch=1

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ManualAckListenerConfig {

    @Bean("manualAckContainerFactory")
    public SimpleRabbitListenerContainerFactory manualFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(1);
        factory.setConcurrentConsumers(1);
        factory.setMaxConcurrentConsumers(1);
        return factory;
    }
}
```

Listener sử dụng đúng factory:

```java
import com.rabbitmq.client.Channel;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Service;

@Service
public class ManualAckLabListener {

    @RabbitListener(
            queues = "lab.ready-unacked.005.q",
            containerFactory = "manualAckContainerFactory")
    public void onMessage(Message message, Channel channel)
            throws Exception {

        long tag = message.getMessageProperties().getDeliveryTag();
        String body = new String(
                message.getBody(), StandardCharsets.UTF_8);

        // Demo: thay in log bằng validation + transaction nghiệp vụ.
        // Phải hoàn tất nghiệp vụ trước khi ACK.
        System.out.println("Processing: " + body);
        channel.basicAck(tag, false);
    }
}
```

**Giới hạn demo:** snippet in log rồi ACK để minh họa. Production cần validate contract, xử lý idempotent, commit nghiệp vụ và phân loại exception. Ở **MANUAL**, nếu code ném lỗi **trước khi ACK/NACK**, container không mặc nhiên biết phải ACK thay ứng dụng; message có thể tiếp tục Unacked cho đến khi xử lý error/lifecycle thay đổi. Phải cấu hình nhánh lỗi, retry/backoff, dead-letter và giám sát rõ ràng.

### 10.3 Vì sao Unacked tăng khi tăng concurrency/prefetch?

Giả sử container có 4 consumers, mỗi consumer prefetch 20. Broker có thể giao nhiều delivery để giữ worker bận, khiến `Unacked` tăng đáng kể dù không hề xảy ra lỗi.

Không có một “giá trị Unacked tối ưu” chung cho mọi hệ thống. Cần cân bằng:

- Độ trễ xử lý và DB/API downstream.
- Tổng số consumer và prefetch thực tế.
- Số message cần giữ in-flight để đạt throughput.
- Thời gian ACK và consumer acknowledgement timeout.
- Yêu cầu ordering/competing consumers.
- Memory/CPU trên consumer và sức chịu tải của broker.

Tăng concurrency mà downstream không đủ năng lực có thể chỉ làm tăng Unacked, timeout và redelivery, không tăng throughput hữu ích.

## 11. Độ tin cậy: từ Unacked đến idempotency và dead-letter

### 11.1 Không có bảo đảm exactly-once cho tác dụng phụ chỉ nhờ ACK

Tình huống kinh điển:

1. Consumer nhận M, broker đặt M ở Unacked.
2. Consumer ghi database và commit thành công.
3. Consumer gửi `basicAck` nhưng network mất, broker chưa nhận được.
4. Channel/connection đóng, RabbitMQ có thể requeue M.
5. Consumer khác nhận lại M và **nguy cơ xử lý nghiệp vụ hai lần**.

Giải pháp là **idempotency ở consumer**:

```text
Receive eventId = "evt-123"
  → begin database transaction
  → insert eventId vào processed_events (unique key)
  → nếu đã tồn tại: bỏ qua tác dụng phụ, commit
  → nếu mới: cập nhật nghiệp vụ, commit
  → sau commit thành công: basicAck(deliveryTag, false)
```

Trong ví dụ, `eventId` là ID của sự kiện nghiệp vụ, nên được giữ nguyên khi retry/replay cùng sự kiện; `deliveryTag` chỉ là định danh delivery trong một channel và **không thể thay eventId** làm khóa chống xử lý trùng lâu dài. Một event có thể được xử lý bởi nhiều queue/service, do đó deduplication thường đặt theo phạm vi **consumer group/handler** tương ứng.

### 11.2 Publisher có thể tạo duplicate mà không qua redelivery

Một publisher gửi message, broker đã nhận nhưng publisher mất kết nối trước khi nhận confirm. Publisher retry cùng sự kiện, queue có thể nhận **hai bản**. Message duplicate này không nhất thiết có cờ `redelivered=true`.

Vì vậy cần phân biệt:

| Nguồn duplicate | Tín hiệu broker | Cách bảo vệ |
|---|---|---|
| Consumer chưa ACK rồi mất kết nối | Có thể thấy `redelivered=true` khi giao lại. | Idempotency theo `eventId`, ACK sau transaction. |
| Publisher retry khi confirm chưa chắc chắn | Có thể tạo hai publish độc lập, không bắt buộc có cờ redelivery. | Outbox, publish ID ổn định, consumer idempotent. |
| Retry application bằng cách publish message mới | Có thể là message mới ở queue dù cùng nghiệp vụ. | Quy ước event ID, retry metadata và dedupe logic. |

**Không dùng riêng cờ redelivered để quyết định có bỏ qua message.** Luôn dựa trên trạng thái nghiệp vụ/processed event có lưu trữ bền vững khi độ tin cậy là yêu cầu.

### 11.3 Lỗi tạm thời và lỗi vĩnh viễn

| Loại lỗi | Ví dụ | Chính sách thường dùng |
|---|---|---|
| **Tạm thời** | DB timeout, API downstream `503`, rate limit | Retry giới hạn số lần, có backoff/delay, tránh requeue nóng. |
| **Vĩnh viễn** | JSON sai schema, loại event không hỗ trợ, ID không hợp lệ | Reject/NACK `requeue=false`; chuyển DLQ/quarantine nếu đã cấu hình. |
| **Trùng sự kiện đã xử lý** | Event ID đã có trong bảng processed | Hoàn tất idempotent và ACK, không tạo tác dụng phụ mới. |
| **Consumer/process bị dừng** | Connection/channel đóng trước ACK | Broker xử lý delivery còn Unacked để giao lại; consumer mới phải chịu được duplicate. |

**DLX không tự tồn tại.** `basicReject(tag, false)` hoặc `basicNack(tag, false, false)` chỉ đưa message vào DLQ **nếu queue nguồn đã có dead-letter exchange và tuyến hợp lệ**, đồng thời chuyển tiếp thực tế thành công. Nếu chưa có DLX, message có thể bị loại khỏi queue nguồn mà không còn ở queue nào khác.

### 11.4 Quorum queue có khác về Ready/Unacked không?

Classic queue và quorum queue đều thể hiện **Ready/Unacked/Total** cho consumer ở mức luồng xử lý. Quorum queue bổ sung replication/consensus và có cơ chế delivery-limit để kiểm soát message bị giao lại quá nhiều trong các phiên bản/cấu hình tương ứng.

Quorum không làm consumer ACK trở thành một transaction atomic với database, cũng không thay thế idempotency. Khi nhiều delivery Unacked bị requeue rồi chạm delivery limit, có thể có message bị loại hoặc dead-letter theo policy. Hãy kiểm tra queue type và chính sách thực tế của broker khi điều tra các lần Total giảm ngoài dự đoán.

## 12. Chẩn đoán hệ thống qua cặp chỉ số Ready/Unacked

| Ready | Unacked | Triệu chứng | Nguyên nhân có thể và bước kiểm tra |
|---|---|---|---|
| Cao và tăng | Gần 0 | Backlog chưa được nhận | Không có consumer, consumer không nhận được, chưa đăng ký `basic.consume`, queue bị ngắt hoặc tốc độ nhận quá thấp. Kiểm tra `consumers`, connection/channels, binding và deliver rate. |
| Cao và tăng | Cao hoặc chạm mức in-flight | Hàng đợi đang dồn việc, consumer đã bận | Publish rate cao hơn ACK rate, prefetch/concurrency bão hòa, DB/API chậm. Đo thời gian xử lý và throughput downstream. |
| Gần 0 | Cao kéo dài | Phần lớn message đã giao nhưng chưa ACK | Handler bị kẹt, ACK bị bỏ sót, prefetch quá cao, transaction treo, xử lý lâu hoặc consumer timeout. Xem channel, logs và Unacked age. |
| Thấp | Thấp | Queue có vẻ nhàn | Có thể không có traffic **hoặc** tiêu thụ rất nhanh. So sánh publish/deliver/ack rates trước kết luận. |
| Dao động mạnh | Dao động | Message liên tục nhận/giao lại | NACK requeue nóng, consumer crash/restart, ACK timeout hoặc tải bursty. Kiểm tra redelivery rate và lỗi. |
| Ready giảm nhưng Total không giảm | Unacked tăng tương ứng | Message chỉ chuyển trạng thái | Broker giao cho consumer dùng manual ACK, chưa xử lý xong. |
| Ready không đổi, Unacked giảm | Total giảm | Consumer ACK hoặc loại message đang in-flight | Kiểm tra ACK/NACK, DLQ và log ứng dụng. |
| Ready giảm, Unacked bằng 0 | Total giảm | Delivery auto-ack hoặc TTL/limit/purge | Kiểm tra acknowledgement mode, event rate và chính sách queue trước khi suy ra thành công. |

### 12.1 Quy trình kiểm tra khi Unacked tăng bất thường

1. **Xác nhận số liệu:** đúng vhost, đúng queue, cùng thời điểm; kiểm tra queue type và active consumers.
2. **Xem số consumer và prefetch:** Unacked có đang phù hợp với số delivery in-flight được phép hay không?
3. **Kiểm tra thời gian xử lý:** thread dump, DB pool, downstream latency, CPU/memory, exception trong handler.
4. **Kiểm tra vị trí ACK:** ứng dụng chỉ ACK sau commit? Có đường return sớm không ACK/NACK? Có double-ACK/sai channel không?
5. **Kiểm tra các kết nối bị đóng:** lỗi channel `406`, heartbeat timeout, consumer ack timeout, deploy/restart khiến redelivery.
6. **Kiểm tra retry/DLX/TTL:** message có bị requeue liên tục, poison loop hay dead-letter? Có queue retry/DLQ tăng?
7. **Khắc phục nguyên nhân rồi đo lại:** điều chỉnh concurrency/prefetch/throughput có kiểm soát, không bật autoAck để giấu Unacked.

### 12.2 Những quyết định vận hành không nên làm vội

- **Không purge queue** chỉ vì Unacked cao: purge chủ yếu xóa **Ready**, không trực tiếp giải quyết Unacked.
- **Không xóa queue** để loại các delivery đang kẹt nếu message còn quan trọng.
- **Không đóng connection production** chỉ để giảm Unacked trên dashboard; việc này có thể requeue hàng loạt và tạo spike xử lý trùng.
- **Không tăng prefetch vô hạn** khi consumer đang chậm: có thể dồn thêm message vào Unacked, tăng memory và thời gian khôi phục.
- **Không bật autoAck** để đổi chỉ số nếu nghiệp vụ cần bảo đảm xử lý thành công.
- **Không requeue vô hạn** message lỗi không thể phục hồi; thiết kế DLQ và quy trình replay có kiểm soát.

## 13. Lỗi thường gặp trong Java/Spring khi xử lý ACK

| Lỗi triển khai | Dấu hiệu | Khắc phục |
|---|---|---|
| Gọi `basicAck` bằng delivery tag của channel khác | `PRECONDITION_FAILED`, channel bị đóng | ACK trên chính channel nhận delivery, dùng tag của lần nhận đó. |
| ACK lại tag đã ACK | Channel exception, redelivery các message chưa ACK sau khi channel đóng | Ghi nhận trạng thái xử lý, tránh double-ACK. |
| Dùng `multiple=true` không có chủ đích | Một số message chưa xử lý bị ACK theo lô | Với callback đơn giản dùng `multiple=false`. |
| Quên ACK ở nhánh success | Unacked kéo dài và có thể chạm consumer timeout | Đảm bảo tất cả nhánh xử lý thành công có ACK. |
| ACK trước khi commit DB | Total giảm dù nghiệp vụ có thể thất bại | Commit trước, ACK sau và xử lý duplicate. |
| NACK `requeue=true` cho lỗi JSON vĩnh viễn | Unacked/Ready dao động, redelivery tăng | Phân loại lỗi, dead-letter/quarantine có cấu hình. |
| Nhầm Spring `AUTO` với Java Client `autoAck=true` | Hiểu sai trạng thái Unacked trong listener | Xem `AcknowledgeMode` và giải thích chính xác semantics. |
| Quá nhiều consumer/prefetch | Unacked rất lớn, memory tăng, xử lý lệch tải | Tối ưu concurrency, prefetch và downstream capacity. |
| Dùng `basic.get` trong vòng polling liên tục | Tốn request, throughput kém và khó quan sát | Dùng `basic.consume`/`@RabbitListener` cho workload liên tục. |
| Coi `redelivered=true` là trùng nghiệp vụ chắc chắn | Có thể bỏ qua công việc chưa commit | Dedupe theo event ID/transaction, không dựa riêng vào flag. |
| Coi `redelivered=false` là message chưa từng xử lý | Publisher có thể tạo duplicate publish | Vẫn áp dụng idempotency. |

## 14. Bài tập áp dụng và tiêu chí nghiệm thu

### Bài tập A — Manual ACK

1. Tạo queue lab mới và bảo đảm không có consumer đang hoạt động.
2. Publish ba message có `eventId` khác nhau.
3. Chạy `hold-ack`, chưa nhấn Enter; ghi Ready, Unacked và Total.
4. Nhấn Enter, quan sát Unacked/Total giảm.
5. Giải thích tại sao Ready giảm **trước** khi nghiệp vụ được đánh dấu hoàn tất.

**PASS:** trước ACK có `Ready=2, Unacked=1, Total=3` và sau ACK có `Ready=2, Unacked=0, Total=2` trong môi trường không có tác động khác.

### Bài tập B — Consumer chết khi Unacked

1. Gửi message mới nếu cần.
2. Chạy `hold-close` và quan sát một Unacked.
3. Nhấn Enter để đóng channel mà không ACK.
4. Quan sát message quay lại Ready khi broker xử lý shutdown.
5. Gửi lại cùng `eventId` vào quy trình xử lý nghiệp vụ thử nghiệm và giải thích cách deduplication ngăn tác dụng phụ trùng.

**PASS:** nhận biết redelivery là khả năng bình thường, không coi nó là message publish mới.

### Bài tập C — Auto-ack và rủi ro mất công việc

1. Chạy `auto-get` với message giả lập.
2. Quan sát Ready giảm và không có trạng thái Unacked ổn định.
3. Giả sử ứng dụng crash sau khi nhận payload nhưng trước khi ghi DB: xác định broker có còn biết để giao lại không.

**PASS:** giải thích được vì sao autoAck không phù hợp với công việc nghiệp vụ không được phép mất.

### Bài tập D — Prefetch và nhiều consumer

1. Tạo một push consumer có `basicQos(1)` và manual ACK.
2. Publish nhiều message, giữ callback chưa ACK một delivery.
3. Quan sát Unacked của consumer thường không vượt một delivery khi không có cơ chế scope khác.
4. Nâng prefetch lên 5 trong môi trường test, giữ xử lý chậm và đối chiếu số Unacked.
5. Đánh giá tác động throughput, memory, ordering và thời gian phục hồi khi connection mất.

**PASS:** phân biệt rõ **giới hạn in-flight** với **số message đang Ready**; không suy rằng prefetch làm tăng số message đã publish.

### Mẫu biên bản thực hành

```text
Ngày chạy:
Broker/version:
Vhost:
Queue: lab.ready-unacked.005.q
Queue type:
Consumer mode: basic.get / basic.consume / Spring listener
Acknowledgement mode:
Prefetch:
Số lần publish:
Trước khi nhận: Ready=..., Unacked=..., Total=...
Khi đang xử lý: Ready=..., Unacked=..., Total=...
Sau ACK/NACK/close: Ready=..., Unacked=..., Total=...
Có redelivery?: ...
Publisher confirm:
Consumer deliveryTag:
Lỗi/retry/DLQ (nếu có):
Bằng chứng UI/CLI/HTTP API:
Kết luận PASS/FAIL:
```

## 15. Câu hỏi tự kiểm tra

1. Message ở trạng thái Ready đã được giao cho consumer chưa?
2. Unacked có nghĩa consumer đã commit nghiệp vụ hay chưa?
3. Với Ready=4 và Unacked=3, Total bằng bao nhiêu trong cùng snapshot?
4. Một message chuyển từ Ready sang Unacked thì Total thay đổi thế nào?
5. Khi consumer `basicAck` thành công, trạng thái nào giảm?
6. `basicNack(tag, false, true)` có làm message rời queue vĩnh viễn không?
7. Consumer mất connection trước ACK thì điều gì có thể xảy ra?
8. `autoAck=true` trong Java Client có tạo Unacked ổn định không?
9. Spring `AcknowledgeMode.AUTO` có giống Java Client `autoAck=true` không?
10. Vì sao `basicQos(1)` quan trọng hơn trong push consumer so với một lần `basic.get`?
11. Có thể lấy Unacked từ `queueDeclarePassive().getMessageCount()` không?
12. `consumers=0` và `Unacked=1` có thể cùng xảy ra không?
13. RabbitMQ publisher confirm ACK có nghĩa consumer đã ACK chưa?
14. Tại sao cờ redelivered không phải khóa chống xử lý trùng đáng tin cậy?
15. Nếu Ready thấp và Unacked cao kéo dài, những bước điều tra nào nên ưu tiên?
16. Vì sao purge không giải quyết trực tiếp một delivery Unacked đang kẹt?
17. Cấu hình prefetch quá cao có thể gây hệ quả gì khi consumer crash?
18. Một message có thể bị loại khỏi queue vì TTL/overflow mà không có consumer ACK không?

**Đáp án gợi ý:** (1) Chưa. (2) Chưa thể kết luận; broker chưa nhận acknowledgement. (3) 7. (4) Thường không đổi. (5) Unacked và Total. (6) Không; message được requeue, có thể giao lại ngay. (7) Broker requeue/redeliver delivery chưa ACK. (8) Không. (9) Không, Spring AUTO thường ACK sau listener thành công. (10) Prefetch kiểm soát delivery push in-flight, không thay thế kiểm soát số lần poll. (11) Không, đó là số Ready. (12) Có, khi dùng `basic.get` manual ACK. (13) Không. (14) Duplicate publish từ producer không bắt buộc có cờ redelivered; cần eventId bền vững. (15) Xem prefetch, ACK handling, transaction/downstream, channel timeouts và logs. (16) Purge loại message Ready, không trực tiếp thu hồi delivery đã giao. (17) Nhiều Unacked phải requeue, tăng redelivery và làm chậm khôi phục. (18) Có.

## 16. Tài liệu tham khảo

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — manual ACK, auto ACK, nack, redelivery và publisher confirms.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch) — `basic.qos` và giới hạn delivery chưa ACK.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues) — trạng thái/lifecycle của queue và consumers.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers) — subscription, consumer lifecycle và acknowledgement timeout.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) — `basic.get`, `basic.consume` và acknowledgement trong Java.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring) — Ready/Unacked/Total, queue rates và resource alarms.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx) — trường hợp message bị từ chối/hết hạn và chuyển DLQ.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) — replication, delivery limit và poison message.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — listener containers, `AcknowledgeMode`, prefetch và error handling.

> **Ghi nhớ:** **Ready** là số message **chờ được giao**, **Unacked** là số message **đã giao nhưng chưa được consumer xác nhận**, còn **Total** là tổng tồn đọng theo thời điểm quan sát. Chuyển Ready → Unacked **không** có nghĩa nghiệp vụ đã thành công; ACK mới kết thúc delivery. Khi lỗi xảy ra trước ACK, message có thể được giao lại, do đó consumer cần idempotency, retry/DLQ phù hợp và giám sát cả ba chỉ số.



