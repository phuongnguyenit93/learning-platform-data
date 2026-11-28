# Chờ xác nhận từng thông điệp và đánh đổi thông lượng

**Chương:** Xác nhận xuất bản  
**Phạm vi:** RabbitMQ AMQP 0.9.1, publisher confirms khi gửi từng thông điệp, Java client và Spring AMQP; liên hệ tới exchange, queue, binding, routing, tính bền vững, consumer acknowledgement, retry/dead-letter, quorum queue, kiểm soát tải và vận hành cụm.

Một dịch vụ nhận yêu cầu tạo đơn hàng, lưu đơn thành công rồi gửi sự kiện `OrderCreated` tới RabbitMQ. Nếu code chỉ gọi `basicPublish(...)` và đánh dấu “đã gửi”, ứng dụng chưa biết broker đã thật sự **nhận, định tuyến và xác nhận** message hay chưa. Trên một đường truyền có độ trễ hoặc khi broker cần ghi message bền vững, việc publish và kết quả xác nhận không xuất hiện cùng một thời điểm.

Cách đơn giản nhất để có xác nhận là **gửi một message rồi chờ publisher confirm của message đó trước khi gửi message tiếp theo**. Trong Java client, đó thường là:

```java
channel.confirmSelect();

channel.basicPublish(exchange, routingKey, properties, body);
channel.waitForConfirmsOrDie(5_000);
```

Mẫu này dễ hiểu và dễ xử lý lỗi ở luồng tuần tự. Đánh đổi là **mỗi lần chờ confirm cản trở lần publish tiếp theo**, làm giảm khả năng tận dụng mạng, CPU và hoạt động ghi bền của RabbitMQ. Đó chính là nội dung của bài.

> **Điều cần nhớ ngay:** `waitForConfirmsOrDie` là cách **chờ đồng bộ** trên phía client, nhưng RabbitMQ vẫn **phát publisher confirms bất đồng bộ** ở mức giao thức. Chờ đồng bộ không biến publisher confirm thành consumer ACK, không bảo đảm message được xử lý nghiệp vụ và không thay thế kiểm tra routing.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao `basicPublish` trả về không có nghĩa broker đã xác nhận lần gửi.
2. Bật publisher confirm bằng `confirmSelect()` trên **đúng channel**.
3. Viết code Java gửi **một message, chờ confirm, rồi mới gửi message kế tiếp**.
4. Phân biệt `waitForConfirmsOrDie(timeout)` với `waitForConfirms(timeout)` và xử lý ACK, NACK, timeout, channel close.
5. Diễn giải công thức thông lượng khi mỗi lần publish đều phải chờ một vòng confirm.
6. Tính ví dụ throughput từ confirm latency và so sánh với batch/streaming asynchronous confirms.
7. Thiết kế phép đo có kiểm soát: hai queue độc lập, durable messages/queues, publisher confirms, không consumer.
8. Dùng `RabbitTemplate.invoke(...)` với Spring AMQP hoặc chờ `CorrelationData.getFuture()` từng message.
9. Kết hợp `mandatory=true` và `basic.return` để không đánh đồng confirm ACK với định tuyến thành công.
10. Quyết định khi nào synchronous per-message confirm đủ dùng, khi nào cần batch/async, outbox, backpressure và idempotency.

## 2. Trước khi bật confirms: lệnh gửi không phải kết quả gửi

AMQP 0.9.1 dùng `basic.publish` để chuyển message vào exchange. Publisher lựa chọn exchange và routing key; exchange tìm các queue đích dựa trên bindings.

```mermaid
sequenceDiagram
    participant APP as Order API / Publisher
    participant NET as TCP / AMQP channel
    participant B as RabbitMQ
    participant Q as Durable queue

    APP->>NET: basic.publish(event E1)
    Note over APP: Lời gọi basicPublish có thể trả về
    NET->>B: Gửi frames publish
    B->>Q: Route và chấp nhận message
    B-->>NET: basic.ack publisher confirm
    NET-->>APP: Đánh thức lệnh chờ confirm
    Note over APP: Bây giờ mới có kết quả confirm
```

Các mốc cần phân biệt:

| Mốc | Có nghĩa gì? | Chưa thể suy ra |
|---|---|---|
| `basicPublish(...)` không ném exception ngay | Client đã thực hiện lời gọi gửi | Broker đã lưu message hoặc có queue đích |
| Broker nhận `basic.publish` | Broker thấy yêu cầu publish | Đã hoàn tất ghi bền/replication |
| Publisher confirm **ACK** | Broker xử lý publish theo semantics confirm | Consumer đã xử lý hoặc message đến đúng queue nghiệp vụ |
| `basic.return` khi `mandatory=true` | Không có queue đích sau routing, kể cả AE nếu có | Broker đã NACK publish |
| Consumer `basic.ack` | Consumer xác nhận delivery của chính nó | Publisher có nhận confirm không |
| Business result event/API response | Ứng dụng công bố kết quả nghiệp vụ | Không phải frame AMQP publisher confirm |

Nếu một thông điệp không được định tuyến vào queue nào và publisher không bật `mandatory`, RabbitMQ có thể bỏ message nhưng **vẫn ACK publisher confirm**. Vì vậy, “ACK” trong bài này có ý nghĩa chính xác là **broker xác nhận lần publish theo giao thức**, không phải “đã xử lý toàn bộ quy trình đơn hàng”.

## 3. Publisher confirms được bật theo channel

Trong RabbitMQ Java client:

```java
Connection connection = factory.newConnection();
Channel channel = connection.createChannel();

// Bật chế độ confirm cho tất cả lần publish tiếp theo trên channel.
channel.confirmSelect();
```

`confirmSelect()` tương ứng AMQP extension `confirm.select`. Sau đó RabbitMQ sẽ báo `basic.ack` hoặc `basic.nack` cho các lần publish trên **channel đó**.

**Đặc điểm quan trọng:**

- Publisher confirm được bật **theo channel**, không tự áp dụng cho mọi channel của một connection.
- Một channel được đưa vào confirm mode sẽ theo dõi các publish sequence bắt đầu từ 1; những channel khác có sequence riêng.
- Channel transaction và confirm mode là hai lựa chọn khác nhau, **không dùng đồng thời trên cùng channel**.
- `confirmSelect()` thường được gọi **một lần khi khởi tạo publisher channel**, không gọi lại trước mỗi message.
- Khi channel/connection đóng, những publish chưa confirm có thể có **kết quả chưa rõ**.

### 3.1. Luồng xác nhận dương và âm

```mermaid
flowchart TB
    APP["Publisher"] --> CS["channel.confirmSelect()"]
    CS --> SEND["basicPublish(E1)"]
    SEND --> WAIT["waitForConfirmsOrDie(timeout)"]
    WAIT -->|"Broker ACK"| PASS["Lần gửi được broker xác nhận"]
    WAIT -->|"Broker NACK"| FAIL["Không được xác nhận thành công"]
    WAIT -->|"Timeout / channel lỗi"| UNKNOWN["Kết quả chưa chắc chắn"]
    PASS --> NEXT["Gửi E2"]
    FAIL --> POLICY["Giữ event và áp retry/error policy"]
    UNKNOWN --> POLICY
```

Trên các message đã được route vào durable queues, RabbitMQ xác nhận theo quy tắc của queue type và delivery mode. Với persistent message tới durable queue, confirm ACK liên quan điều kiện lưu bền; với quorum queue, ACK liên quan chấp nhận/replication theo quorum. Tuy vậy, broker/queue có thể có giới hạn cấu hình khác; không suy rằng mọi ACK có cùng độ bền cho mọi message.

### 3.2. Publisher ACK khác với consumer ACK

Tên `basic.ack` xuất hiện ở cả hai phía nhưng khác phạm vi:

```text
Publisher channel:
  publish(seq=1) → broker basic.ack(tag=1)
  = broker xác nhận publish

Consumer channel:
  delivery(tag=37) → consumer basicAck(37, false)
  = consumer xác nhận đã nhận/xử lý delivery theo hợp đồng
```

Hai delivery tags này không có mối liên hệ trực tiếp; đặc biệt **không dùng publisher sequence để ACK consumer delivery**.

## 4. Chờ một thông điệp mỗi lần: thuật toán tuần tự

Giả sử cần publish các sự kiện `E1, E2, E3`:

```java
channel.confirmSelect();

for (OrderEvent event : events) {
    byte[] body = serialize(event);
    channel.basicPublish(
            "orders.events",
            "order.created",
            properties(event),
            body);

    // Chờ xác nhận cho tất cả publish còn outstanding.
    // Trong vòng lặp tuần tự này, chỉ có một publish mới mỗi lần.
    channel.waitForConfirmsOrDie(5_000);
}
```

`OrderEvent`, `serialize` và `properties` là các hàm/kiểu ứng dụng minh họa. Ví dụ đầy đủ dùng Java client thật ở Mục 9.

**Thứ tự:**

1. Tạo connection/channel và bật confirm mode.
2. Lấy nội dung sự kiện có `eventId` rõ ràng.
3. Gọi `basicPublish` một lần.
4. Chờ `waitForConfirmsOrDie` tới khi broker xác nhận hoặc xảy ra lỗi/timeout.
5. Nếu thành công và routing policy hợp lệ, mới chuyển sang publish sự kiện kế tiếp.
6. Nếu thất bại hoặc kết quả chưa rõ, áp chính sách phục hồi thay vì tự động coi message chưa được gửi.

### 4.1. Vì sao gọi là chờ đồng bộ trên giao thức bất đồng bộ?

Broker không thực hiện một HTTP request/response riêng cho `basic.publish`. Publisher gửi message qua AMQP, rồi broker trả confirm **bất đồng bộ**. Java client nhận frame xác nhận và dùng nó để giải phóng thread đang chờ.

```mermaid
sequenceDiagram
    participant P as Publisher thread
    participant B as RabbitMQ broker

    P->>B: publish E1
    Note over P: BLOCK: waitForConfirmsOrDie()
    B-->>P: confirm ACK E1
    Note over P: UNBLOCK
    P->>B: publish E2
    Note over P: BLOCK
    B-->>P: confirm ACK E2
    Note over P: UNBLOCK
    P->>B: publish E3
    Note over P: BLOCK
    B-->>P: confirm ACK E3
```

Điểm nghẽn: **không có E2 đang truyền trong lúc publisher thread đợi E1**, nên đường truyền và broker không được tận dụng pipeline publish của cùng worker này.

## 5. Ý nghĩa chính xác của waitForConfirmsOrDie

API Java client được dùng phổ biến:

```java
channel.waitForConfirmsOrDie(5_000);
```

Ý nghĩa:

- Chờ broker **xác nhận tất cả lần publish chưa được confirm trên channel** ở thời điểm cần chờ.
- Nếu các message được xác nhận thành công trong thời hạn, phương thức trả về bình thường.
- Nếu có **NACK** cho một hoặc nhiều publish đang chờ, phương thức ném exception.
- Nếu chờ quá timeout, phương thức ném exception.
- Nếu channel/connection bị đóng hoặc gặp lỗi, ứng dụng cũng phải xử lý failure tương ứng.

**Rất quan trọng:** phương thức không nhận `eventId` hoặc `messageId`. Nó chờ những publish outstanding **trên channel**. Trong thiết kế tuần tự, ngay trước lệnh chờ chỉ có **một publish chưa confirm**, nên kết quả thuận tiện để gán cho message vừa gửi.

### 5.1. waitForConfirms khác waitForConfirmsOrDie ra sao?

Hai cách thường thấy:

```java
// Phương án 1: ném exception khi NACK hoặc timeout
channel.waitForConfirmsOrDie(5_000);

// Phương án 2: trả boolean để ứng dụng xử lý NACK;
// timeout vẫn cần được xử lý bằng exception.
boolean allAcked = channel.waitForConfirms(5_000);
if (!allAcked) {
    throw new IllegalStateException("Có publish nhận NACK");
}
```

Cả hai đều cần phản ứng với **timeout, shutdown, interrupted thread** theo API/phiên bản Java client đang dùng. Chúng không thể trả lời chính xác message nào trong **một batch lớn** bị NACK nếu ứng dụng chỉ chờ toàn bộ batch mà không theo dõi sequence/callback.

### 5.2. Chờ đồng bộ có nhất thiết chỉ chờ một message không?

Không. `waitForConfirmsOrDie` cũng có thể chờ **cả lô** đã publish trên cùng channel; khi gọi sau mỗi message thì nó tạo chiến lược “**từng message một**”.

```text
Sequential:
  publish E1 → wait
  publish E2 → wait
  publish E3 → wait

Batch:
  publish E1, E2, E3 → wait một lần

Async:
  publish E1, E2, E3 → tiếp tục gửi;
  nhận ACK/NACK qua callbacks/futures sau
```

Cơ chế confirm là một, **cách tổ chức điểm chờ** mới quyết định mức độ pipeline/throughput.

## 6. Đánh đổi thông lượng: phải chờ một vòng confirm cho mỗi message

Khi publisher đợi từng message, số message chưa confirm của worker thường chỉ **một**. Thời gian của mỗi vòng gửi/chờ gồm:

- Tạo/serialize body và properties.
- Đưa frame vào client/channel và truyền tới broker.
- Broker route vào queue đích.
- Broker hoàn tất điều kiện xác nhận (ví dụ ghi persistent message/quorum).
- Frame ACK/NACK quay về client.
- Thread publisher được đánh thức.

Gọi `L` là **thời gian trung bình từ lúc publish tới khi confirm đến** (đơn vị giây), và `S` là chi phí chuẩn bị/gọi gửi ngoài thời gian chờ nếu chưa gộp trong L.

Một ước lượng gần đúng của publisher tuần tự:

\[
T_{\text{mỗi message}} \approx S + L
\]

\[
\text{Throughput tuần tự} \approx \frac{1}{S+L}
\]

Nếu L đo đã bao gồm cả phần gửi/serialization thì có thể dùng gần đúng `1/L`. Đây là **ước lượng cho một luồng gửi tuần tự**, không phải trần throughput của toàn cluster RabbitMQ.

### 6.1. Bảng tác động của confirm latency

Giả định một worker có đúng **một publish outstanding**, chi phí khác không đáng kể và latency ổn định:

| Confirm latency trung bình | Throughput tối đa gần đúng của worker |
|---:|---:|
| 1 ms | 1.000 msg/s |
| 2 ms | 500 msg/s |
| 5 ms | 200 msg/s |
| 10 ms | 100 msg/s |
| 20 ms | 50 msg/s |
| 50 ms | 20 msg/s |
| 100 ms | 10 msg/s |
| 200 ms | 5 msg/s |

Các con số này được tính theo `1 / thời gian giây`. Đó **không phải benchmark** và không thay thế số liệu đo trên phần cứng cụ thể.

Ví dụ nếu mỗi confirm trung bình mất 20 ms, gửi tuần tự 500 message sẽ mất ít nhất khoảng:

```text
500 × 20 ms = 10.000 ms = 10 giây
Throughput xấp xỉ 50 message/giây
```

Một bộ xử lý có thể tạo message nhanh hơn nhiều, nhưng vẫn phải **đợi broker trả lời** trước khi gửi tiếp.

### 6.2. Vì sao chỉ nhìn RTT mạng là chưa đủ?

Confirm latency không chỉ là ping TCP hoặc độ trễ địa lý:

- Message persistent tới durable classic queue có thể chờ hoạt động ghi bền và batch disk sync.
- Quorum queue có hoạt động replication và yêu cầu chấp nhận của quorum.
- Một publish tới nhiều queue có thể phải đợi **tất cả queue đích liên quan** đáp ứng điều kiện confirm.
- Broker bị disk/memory alarm, network flow control hoặc queue quá tải có thể làm tăng thời gian.
- Serialization, TLS, logging, GC và scheduler của Java cũng thêm chi phí.
- Producer ở xa node RabbitMQ có latency truyền nhận lớn hơn producer ở cùng mạng.

RabbitMQ có thể **gom nhiều message vào một lần ghi bền** để tăng hiệu suất. Một publisher gửi tuần tự làm giảm số message đang chờ, do đó tận dụng cơ chế batching này kém hơn publisher gửi pipeline.

### 6.3. Không nhầm throughput với latency của một message

Một thông điệp gửi tuần tự có thể đạt latency tương đối thấp trong điều kiện không tranh tải, nhưng **tổng thời gian gửi N message** vẫn lớn vì phải cộng nhiều khoảng chờ.

Điều cần tối ưu tùy bài toán:

- Muốn **đơn giản, dễ theo dõi một event quan trọng thỉnh thoảng mới phát** → tuần tự có thể đủ.
- Muốn **hàng chục nghìn event/s** → batch hoặc streaming confirms thường phù hợp hơn.
- Muốn **phản hồi HTTP thấp và bền vững** → lưu outbox và publish qua worker riêng, không chặn request cho mọi confirm.

## 7. Công thức so sánh tuần tự, batch và async

Ký hiệu:

- `N`: số message cần publish.
- `L`: confirm latency điển hình của một đợt trên channel.
- `B`: số message trong một batch.
- `W`: cửa sổ số publish outstanding tối đa của giải pháp async.

Trong mô hình đơn giản, bỏ qua bottleneck network/CPU/queue và assume latency mỗi đợt gần L:

\[
t_{\text{sequential}} \approx N L
\]

\[
t_{\text{batch}} \approx
\left\lceil\frac{N}{B}\right\rceil L
+ \text{chi phí gửi dữ liệu}
\]

\[
\text{Throughput}_{\text{async, window-bound}}
\lesssim \frac{W}{L}
\]

Các công thức là **định hướng capacity**, không mô tả chính xác thời điểm fsync/quorum, thứ tự confirm hay throughput thực nghiệm. Khi batching, các message trong một lô vẫn cần được broker xử lý; không có nghĩa broker xác nhận 100 message với đúng thời gian bằng một message trong mọi hệ thống.

### 7.1. Ví dụ lý thuyết: 1.000 messages, L=10 ms

| Chiến lược | Số publish chờ cùng lúc | Thời gian gần đúng theo mô hình |
|---|---:|---|
| Tuần tự từng message | 1 | 1.000 × 10 ms = **10 s** |
| Batch size 20 | Tối đa 20 | 50 đợt × 10 ms = **0,5 s + chi phí gửi** |
| Batch size 100 | Tối đa 100 | 10 đợt × 10 ms = **0,1 s + chi phí gửi** |
| Async window 100 | Tối đa 100 | Pipeline; còn phụ thuộc throughput broker và backpressure |

Không dùng bảng này để hứa batch “luôn nhanh gấp 100 lần”. Trên một broker đã bão hòa disk hoặc khi xử lý payload lớn, batch/async cũng bị giới hạn tài nguyên.

### 7.2. Ba chiến lược dưới dạng sơ đồ

```mermaid
flowchart TB
    S["Sequential: publish E1"] --> S1["Wait ACK E1"]
    S1 --> S2["Publish E2"]
    S2 --> S3["Wait ACK E2"]

    B["Batch: publish E1..E100"] --> B1["Wait ACK cả batch"]
    B1 --> B2["Publish batch tiếp theo"]

    A["Async: publish E1..En"] --> A1["Pending map + window"]
    A1 --> A2["ACK/NACK callback theo sequence"]
    A2 --> A3["Giải phóng slot và tiếp tục publish"]
```

### 7.3. Quy tắc chọn chiến lược

| Tiêu chí | Tuần tự từng message | Theo lô | Async streaming |
|---|---|---|---|
| Độ dễ hiểu | **Cao** | Cao-vừa | Thấp hơn |
| Tương quan một ACK với message trong code | Rất dễ nếu 1 outstanding | Khó khi cả lô thất bại | Rõ nếu theo sequence/correlation |
| Publisher thread bị chặn | Sau mỗi publish | Sau mỗi batch | Không chặn cho từng confirm |
| Khả năng pipeline | Rất thấp | Có trong từng batch | Tốt nếu window phù hợp |
| Bộ nhớ outstanding | Nhỏ | Theo batch | Theo max outstanding |
| Xử lý timeout | Một message không chắc kết quả | Cả batch có kết quả mơ hồ | Các message pending cần phân loại |
| Phù hợp | Lưu lượng thấp, lệnh quản trị, bài lab | Batch ETL vừa | Dòng sự kiện sản xuất, throughput cao |

## 8. Trường hợp dùng chờ từng message vẫn hợp lý

Không phải hệ thống nào cũng cần tối đa thông lượng.

Một số trường hợp phù hợp:

- Công cụ quản trị publish một vài event khi nhân viên nhấn nút.
- Script migration phát vài chục message và muốn log kết quả từng message.
- Job định kỳ có tốc độ rất thấp, nhưng muốn thất bại rõ ràng tại bước gửi.
- Bài thực hành nhằm minh họa publisher confirms và đo latency broker.
- Bộ phát cấu hình hoặc command hiếm gặp, trong đó đơn giản hóa xử lý lỗi quan trọng hơn tốc độ.

Tuy nhiên, **một message hiếm gặp không nhất thiết có nghĩa nó không quan trọng**. Nếu message phát sau khi transaction business đã commit, hãy vẫn xem xét outbox và chiến lược phục hồi khi confirm không tới.

### 8.1. Dấu hiệu không nên dùng per-message wait trong request thread

- API phải đáp ứng dưới 100 ms nhưng confirm latency p99 thường lớn.
- Đơn hàng/sự kiện tạo ra hàng nghìn message mỗi giây.
- Publisher nằm ở khu vực mạng khác với broker, RTT lớn.
- Broker ghi persistent message hoặc quorum với confirm latency biến động.
- Có nhiều publisher cùng đợi, khiến thread pool HTTP cạn.
- Có yêu cầu backpressure nhưng chưa có nơi lưu sự kiện không gửi được.
- Muốn đạt throughput cao mà không nhân số channel/threads một cách không kiểm soát.

Trong các trường hợp đó, worker outbox kết hợp batch/streaming confirms thường giúp tách SLA nghiệp vụ khỏi độ trễ broker.

## 9. Bài lab Java: so sánh chờ từng message với chờ theo batch

Mục tiêu lab là **đo hai cách dùng cùng cơ chế publisher confirms**, không phải kiểm tra “RabbitMQ nhanh nhất có thể”.

Thí nghiệm:

1. Tạo **hai queue khác nhau** trong một môi trường RabbitMQ lab, tên có suffix riêng cho lần chạy.
2. Cả hai queue đều durable, messages persistent và không có consumer.
3. Với queue `sequential`, publish từng message và gọi `waitForConfirmsOrDie` ngay sau đó.
4. Với queue `batch`, publish nhiều message rồi mới chờ xác nhận một lần mỗi lô.
5. Dùng `System.nanoTime` đo thời gian của vòng publish + chờ xác nhận, tính message/giây.
6. Kiểm tra số message Ready ở mỗi queue và không có `basic.return` ngoài ý muốn.
7. Lặp lại để xem biến động; không lấy một lần chạy làm kết luận tuyệt đối.

### 9.1. Môi trường lab

Yêu cầu JDK 17+ và RabbitMQ AMQP 0.9.1 đang chạy. Nếu chưa có broker riêng, có thể dùng container RabbitMQ với Management UI:

```bash
docker run -d --name rabbitmq-confirm-sequential-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_DEFAULT_USER=labuser \
  -e RABBITMQ_DEFAULT_PASS=labpass \
  rabbitmq:4.4.1-management
```

**Chỉ chạy nếu cổng còn trống và đây là môi trường lab cô lập.** Nếu đã có broker, tái sử dụng hoặc đổi host port; không xóa broker/volume đang có message của bài khác. Username/password minh họa chỉ được dùng trên máy lab, không đưa vào production.

Maven dependency Java client:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.36.0</version>
</dependency>
```

Đây là một phiên bản có thật của dòng 5.x trên Maven Central và là mốc tái hiện trong bài; khi triển khai thật hãy kiểm tra release đang được hỗ trợ và quản lý dependencies của dự án.

### 9.2. Chương trình đầy đủ

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;

public final class PerMessageConfirmBenchmark {
    private static final int MESSAGE_COUNT = 200;
    private static final int BATCH_SIZE = 50;
    private static final long CONFIRM_TIMEOUT_MS = 10_000;

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("labuser");
        factory.setPassword("labpass");

        String runId = UUID.randomUUID()
                .toString().substring(0, 8);
        String sequentialQueue = "lab.confirm.seq." + runId;
        String batchQueue = "lab.confirm.batch." + runId;

        try (Connection connection =
                     factory.newConnection("per-message-confirm-lab");
             Channel admin = connection.createChannel();
             Channel sequential = connection.createChannel();
             Channel batched = connection.createChannel()) {

            // Topology giống nhau về độ bền, tách queue để đếm.
            admin.queueDeclare(
                    sequentialQueue, true, false, false, null);
            admin.queueDeclare(
                    batchQueue, true, false, false, null);

            // Default exchange tự route theo tên queue.
            // mandatory=true để phát hiện NO_ROUTE nếu có lỗi.
            AtomicInteger sequentialReturns = new AtomicInteger();
            AtomicInteger batchReturns = new AtomicInteger();

            sequential.addReturnListener(returned -> {
                sequentialReturns.incrementAndGet();
                System.err.println(
                        "RETURN sequential: "
                        + returned.getRoutingKey());
            });
            batched.addReturnListener(returned -> {
                batchReturns.incrementAndGet();
                System.err.println(
                        "RETURN batch: "
                        + returned.getRoutingKey());
            });

            // Confirm mode đặt riêng cho từng publisher channel.
            sequential.confirmSelect();
            batched.confirmSelect();

            long sequentialNanos =
                    runSequential(sequential, sequentialQueue);
            long batchNanos =
                    runBatched(batched, batchQueue);

            // Chỉ thực hiện đo queue depth SAU vùng timed.
            int seqReady = admin
                    .queueDeclarePassive(sequentialQueue)
                    .getMessageCount();
            int batchReady = admin
                    .queueDeclarePassive(batchQueue)
                    .getMessageCount();

            if (sequentialReturns.get() != 0 ||
                    batchReturns.get() != 0) {
                throw new IllegalStateException(
                        "Có message bị RETURN: kiểm tra routing");
            }
            if (seqReady != MESSAGE_COUNT ||
                    batchReady != MESSAGE_COUNT) {
                throw new IllegalStateException(
                        "Queue Ready khác số publish kỳ vọng");
            }

            printResult("Sequential", MESSAGE_COUNT,
                    sequentialNanos);
            printResult("Batch", MESSAGE_COUNT, batchNanos);

            System.out.println(
                    "PASS: cả hai queue đều có "
                    + MESSAGE_COUNT + " Ready messages");
            System.out.println(
                    "Queue lab: " + sequentialQueue
                    + " và " + batchQueue);
        }
    }

    private static long runSequential(
            Channel channel, String queue) throws Exception {
        long start = System.nanoTime();

        for (int i = 1; i <= MESSAGE_COUNT; i++) {
            send(channel, queue, i);

            // Chờ NGAY SAU TỪNG MESSAGE.
            // Channel lúc này chỉ có tối đa một publish
            // mới chưa được xác nhận.
            channel.waitForConfirmsOrDie(CONFIRM_TIMEOUT_MS);
        }

        return System.nanoTime() - start;
    }

    private static long runBatched(
            Channel channel, String queue) throws Exception {
        long start = System.nanoTime();
        int inBatch = 0;

        for (int i = 1; i <= MESSAGE_COUNT; i++) {
            send(channel, queue, i);
            inBatch++;

            if (inBatch == BATCH_SIZE) {
                // Chờ toàn bộ publish còn outstanding
                // của batch trên cùng channel.
                channel.waitForConfirmsOrDie(
                        CONFIRM_TIMEOUT_MS);
                inBatch = 0;
            }
        }

        if (inBatch > 0) {
            // Không bỏ sót batch cuối nếu không chia hết.
            channel.waitForConfirmsOrDie(
                    CONFIRM_TIMEOUT_MS);
        }

        return System.nanoTime() - start;
    }

    private static void send(
            Channel channel, String queue, int number)
            throws Exception {
        String eventId = UUID.randomUUID().toString();
        String body = "event-" + number;

        AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .contentType("text/plain")
                        .contentEncoding("UTF-8")
                        .deliveryMode(2)
                        .build();

        channel.basicPublish(
                "",                          // default exchange
                queue,                       // routing key = queue name
                true,                        // mandatory
                properties,
                body.getBytes(StandardCharsets.UTF_8));
    }

    private static void printResult(
            String label, int count, long elapsedNanos) {
        double seconds = elapsedNanos / 1_000_000_000.0;
        double perSecond = count / seconds;

        System.out.printf(
                "%s: %d messages, %.3f s, %.1f msg/s%n",
                label, count, seconds, perSecond);
    }
}
```

### 9.3. Vì sao ví dụ được tổ chức như vậy?

- **Hai publisher channels** trên một connection: mỗi channel có confirm mode và outstanding riêng. Không lấy ACK của batch channel để xác nhận sequential channel.
- **Queue khác nhau:** tránh dữ liệu test batch xen vào queue sequential khi kiểm chứng số Ready.
- **Cùng cấu hình durable/persistent:** tránh so sánh unfair khi một bên dùng transient messages còn bên kia persistent.
- **Không consumer:** Ready không bị thay đổi bởi ACK consumer trong lúc đo.
- **Một return callback mỗi channel:** nếu topology sai hoặc queue bị xóa trong lab, `mandatory=true` cho tín hiệu no-route; broker vẫn có thể confirm ACK, vì vậy phải kiểm tra return riêng.
- **Bắt đầu đo sau setup:** không cộng chi phí declare queue, mở channel hoặc kết nối TCP vào throughput publish.
- **Dùng `System.nanoTime()`:** phù hợp đo elapsed time trong cùng process, không phụ thuộc đồng hồ hệ thống thay đổi.
- **Chỉ assert Ready sau khi đã nhận confirm:** giúp tách phần “broker đã confirm” khỏi việc “queue đã có message chờ”.
- **Không cố ép batch phải nhanh hơn:** phần cứng, tải và môi trường là các biến đo thực nghiệm.

**Giới hạn có chủ ý của lab:** một code path dùng hai channel khác nhau để giảm ảnh hưởng history trên channel, nhưng phép đo vẫn diễn ra tuần tự **theo thứ tự chạy trước–sau** nên kết quả có thể chịu warm-up/cache/load drift. Để so sánh kỹ hơn, đảo thứ tự phép thử trên các run khác nhau, lặp nhiều lần, tính median/p95 và giữ cùng payload/queue type.

### 9.4. Kết quả ví dụ (không phải kết quả chạy thật)

```text
Sequential: 200 messages, 3.600 s, 55.6 msg/s
Batch: 200 messages, 0.180 s, 1111.1 msg/s
PASS: cả hai queue đều có 200 Ready messages
Queue lab: lab.confirm.seq.1a2b3c4d và lab.confirm.batch.1a2b3c4d
```

Các số trên **chỉ minh họa hình dạng kết quả**, không phải benchmark đã chạy và không phải lời hứa tốc độ. Trên broker khác, chênh lệch có thể nhỏ hơn hoặc lớn hơn. Với xác nhận ổn định 1 ms/message hoặc RTT rất thấp, tuần tự có thể vẫn đáp ứng SLO của một tác vụ ít message.

### 9.5. Những giới hạn khi đọc số liệu

Không dùng một con số `msg/s` làm kết luận về năng lực toàn cluster khi:

- Không ghi phiên bản RabbitMQ, loại queue, kích thước body, phần cứng và network.
- Broker đang xử lý workload khác.
- Dùng persistent với một chiến lược và transient với chiến lược còn lại.
- Đo thời gian tạo connection/queue ở một bài thử mà không đo ở bài kia.
- Có TTL/overflow, consumer hoặc chính sách queue khác nhau.
- Chỉ đo một run mà không có warm-up và phân tích biến thiên.
- Có trả message `basic.return` hoặc publish tới exchange sai tên nhưng vẫn chia số lần gọi cho thời gian.

Kết quả mục tiêu của bài là **thấy rõ chi phí chờ mỗi message**, không phải tìm con số tuyệt đối “RabbitMQ tối đa N msg/s”.

## 10. Phân loại thành công, thất bại và kết quả chưa rõ

Một chương trình sử dụng per-message confirms phải có cách xử lý **ít nhất ba nhóm kết quả**:

| Kết quả | Tín hiệu | Điều ứng dụng biết | Hành động phù hợp |
|---|---|---|---|
| **CONFIRMED** | `waitForConfirmsOrDie` trả về bình thường, routing policy hợp lệ | Broker xác nhận publish | Có thể đánh dấu đã publish trong outbox theo hợp đồng |
| **NEGATIVE CONFIRM** | Broker NACK → exception | Broker không xác nhận thành công | Giữ event, retry có backoff hoặc điều tra |
| **UNKNOWN** | Timeout, mất kết nối, channel đóng trước confirm | Không chắc broker đã nhận/lưu hay chưa | Giữ nguồn bền, phục hồi, retry với idempotency |
| **UNROUTABLE** | `basic.return` khi `mandatory=true` | Không có queue đích cuối cùng | Điều tra routing, không coi ACK là đến business queue |
| **TOPOLOGY/ACCESS ERROR** | Channel exception, ví dụ exchange không tồn tại | Sai resource/permission, channel bị đóng | Sửa topology/quyền; không retry nóng mãi |

### 10.1. Vì sao timeout không chứng minh message bị mất?

```mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ
    participant Q as Queue
    P->>B: publish(eventId=E-100)
    B->>Q: Lưu E-100
    B--xP: Confirm ACK mất do mạng
    Note over P: waitForConfirmsOrDie timeout
    Note over P: E-100 có thể đã ở queue
    P->>B: Retry E-100 (same eventId)
    B->>Q: Có thể có copy E-100 thứ hai
```

Vì có tình huống trên, **không tạo eventId mới cho mỗi lần retry cùng một logical event**; consumer cần idempotency để nhận diện lại.

### 10.2. Trình tự khi gặp exception trong vòng lặp tuần tự

Ví dụ ở mức nghiệp vụ:

```java
for (OutboxEvent event : unsentEvents) {
    try {
        channel.basicPublish(
                event.exchange(),
                event.routingKey(),
                event.properties(),
                event.body());

        channel.waitForConfirmsOrDie(5_000);
        outbox.markPublished(event.id());

    } catch (Exception confirmOrSendFailure) {
        // Đơn giản hóa: trạng thái chưa xác nhận,
        // KHÔNG mặc định message chưa tới RabbitMQ.
        outbox.markUnknown(event.id());
        throw confirmOrSendFailure;
    }
}
```

`OutboxEvent`/`outbox` là API ứng dụng minh họa. **Trong production** cần phân biệt chắc chắn NACK, timeout, returned message và channel/connection error; ví dụ chỉ nêu nguyên tắc không xóa nguồn dữ liệu khi chưa confirm.

Một số lưu ý:

- `waitForConfirmsOrDie` xác nhận **tất cả** outstanding trên channel, nên ví dụ này chỉ an toàn để tương quan từng event nếu **không có thread khác publish chung channel**.
- Nếu có return callback báo no-route, không đánh dấu published theo nghĩa “đến queue nghiệp vụ” chỉ vì confirm ACK.
- Nếu outbox transaction cập nhật `PUBLISHED` thất bại sau khi confirm ACK, relay có thể publish lại; consumer vẫn phải idempotent.
- Channel chết giữa quá trình gửi/chờ cần được tạo lại; không tái sử dụng channel đã đóng.

## 11. mandatory returns và alternate exchange

Có hai câu hỏi khác nhau:

1. Broker có **xác nhận xử lý lần publish** không? → publisher confirm.
2. Message có **đến được queue đích sau routing** không? → `mandatory=true` và return callback, cộng hiểu biết topology.

### 11.1. ACK confirm vẫn có thể là NO_ROUTE

Giả sử exchange `orders.events` có thật, nhưng không binding nào khớp routing key `order.unknown`:

```java
channel.addReturnListener(returned -> {
    System.err.println(
            "RETURN: " + returned.getReplyText()
            + ", key=" + returned.getRoutingKey());
});

channel.confirmSelect();

channel.basicPublish(
        "orders.events",
        "order.unknown",
        true,   // mandatory
        properties,
        body);

channel.waitForConfirmsOrDie(5_000);
```

Nếu message không được route cuối cùng:

- Broker có thể gửi `basic.return` với lý do `NO_ROUTE`.
- Broker **vẫn có thể gửi publisher confirm ACK**.
- Theo AMQP ordering, `basic.return` được gửi **trước** confirm tương ứng.
- Do đó code phải xử lý **hai tín hiệu riêng**, không xem return là một publisher NACK.

### 11.2. Nếu có alternate exchange?

Khi exchange chính không route được message nhưng alternate exchange đưa message vào parking queue, RabbitMQ coi nó là **đã route** cho cờ `mandatory`: publisher không nhận basic.return, dù message không nằm ở queue nghiệp vụ mong đợi.

Khi cần biết đúng business destination, ứng dụng cần theo dõi topology và kết quả theo hợp đồng nghiệp vụ; **không có returned message ≠ consumer nghiệp vụ đã xử lý**.

### 11.3. Publish tới exchange không tồn tại

Nếu publisher dùng tên exchange không tồn tại, broker đóng channel bằng lỗi giao thức (ví dụ `404 NOT_FOUND`), không phải một lần `NO_ROUTE` bình thường để xử lý qua AE.

Không gửi các message tiếp theo trên channel đã bị đóng; phải sửa topology, mở channel mới và xử lý trạng thái chưa rõ nếu có publish outstanding.

## 12. Spring AMQP: chờ từng publish trong RabbitTemplate

Spring AMQP hỗ trợ publisher confirms qua `RabbitTemplate`. Có hai hướng phù hợp để giải thích sự khác biệt:

1. **SIMPLE + `RabbitTemplate.invoke(...)`:** giữ một channel scoped và gọi `waitForConfirmsOrDie` sau từng message.
2. **CORRELATED + `CorrelationData.getFuture()`:** gửi với correlation, rồi **đợi future của mỗi message** trước khi gửi tiếp.

Không dùng cả hai kiểu cấu hình chồng lấn trên một template rồi mặc định chúng có semantics giống nhau.

### 12.1. SIMPLE confirms với scoped operations

Cấu hình Spring Boot minh họa:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    # Cấp mật khẩu bằng SPRING_RABBITMQ_PASSWORD
    publisher-confirm-type: simple
```

Spring `RabbitTemplate.invoke(...)` giữ các thao tác trong scope trên **một dedicated channel**. Nhờ đó, `waitForConfirmsOrDie` có thể được gọi trên channel đúng với lần gửi.

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.util.List;

@Service
public class SynchronousConfirmPublisher {
    private final RabbitTemplate template;

    public SynchronousConfirmPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public boolean publishOneByOne(List<String> bodies) {
        return template.invoke(operations -> {
            for (String body : bodies) {
                // Ví dụ queue orders.work đã tồn tại.
                operations.convertAndSend("", "orders.work", body);

                // Block sau MỖI lần convertAndSend.
                operations.waitForConfirmsOrDie(10_000);
            }
            return true;
        });
    }
}
```

Điều quan trọng:

- `publisher-confirm-type: simple` phù hợp khi chỉ cần chờ confirm, không cần per-message correlation callback.
- `invoke` bảo đảm các thao tác trên dedicated channel trong **cùng scope/thread**. Gọi `waitForConfirmsOrDie` tùy tiện ngoài `invoke` không được hỗ trợ như kỳ vọng vì `RabbitTemplate` dùng channel cache.
- Nếu cần xử lý no-route, phải bật returns và `mandatory`, đăng ký callback hoặc sử dụng correlated confirms để gắn returned message đúng event.
- Với queue publish cụ thể, `convertAndSend("", "orders.work", ...)` dùng default exchange; nếu queue không tồn tại, cần phát hiện no-route.
- Dùng phương pháp này sau **mỗi message** có cùng throughput trade-off như Java client trực tiếp.

### 12.2. CORRELATED confirms và đợi từng future

Một cách khác là bật correlation để xác định message theo `eventId`:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Mẫu code:

```java
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.util.UUID;
import java.util.concurrent.TimeUnit;

@Service
public class CorrelatedWaitPublisher {
    private final RabbitTemplate template;

    public CorrelatedWaitPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publish(String payload) throws Exception {
        String eventId = UUID.randomUUID().toString();
        CorrelationData data = new CorrelationData(eventId);

        template.convertAndSend(
                "", "orders.work", payload,
                message -> {
                    message.getMessageProperties()
                            .setMessageId(eventId);
                    return message;
                },
                data);

        // Đợi kết quả của message này trước khi quay về caller.
        CorrelationData.Confirm confirm =
                data.getFuture().get(10, TimeUnit.SECONDS);

        if (!confirm.isAck()) {
            throw new IllegalStateException(
                    "Publisher NACK: " + confirm.getReason());
        }
        if (data.getReturn() != null) {
            throw new IllegalStateException(
                    "Unroutable: "
                    + data.getReturn().getReplyText());
        }

        // Confirm thành công theo nghĩa broker và routing policy.
        // KHÔNG có nghĩa business consumer đã ACK.
    }
}
```

**Cảnh báo đối với sự kiện nghiệp vụ:** `UUID.randomUUID()` trong ví dụ tạo eventId cho **một event mới**. Nếu publish lại **cùng logical event** sau timeout, phải tái sử dụng eventId từ outbox, không tạo ID mới.

Spring đảm bảo returned message được đưa vào `CorrelationData` trước khi correlated future hoàn tất với ACK trong điều kiện return callbacks hoạt động theo reference, giúp kiểm tra `getReturn()` sau ACK. Với alternate exchange, message có thể vào parking queue mà không return; vẫn cần quan sát topology.

### 12.3. Future có nghĩa async nhưng code vẫn tuần tự được

`getFuture()` là API nhận confirm bất đồng bộ. Nhưng nếu caller chạy:

```java
for (String payload : payloads) {
    publisher.publish(payload); // bên trong gọi future.get(...)
}
```

thì publisher **vẫn chờ từng message** vì `future.get` block trước khi loop sang phần tử tiếp theo. Cấu trúc API bất đồng bộ **không tự làm ứng dụng đạt throughput async**; muốn streaming thực sự phải publish nhiều message trước khi chờ, giữ bounded outstanding và xử lý callbacks.

### 12.4. Acknowledge mode của consumer không liên quan publisher confirms

Các thuộc tính:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
```

liên quan **consumer listener container**, không thay thế `publisher-confirm-type`. Spring consumer AUTO thường ACK sau khi handler hoàn tất thành công; publisher ACK thuộc đường ngược lại từ broker đến publisher.

## 13. Hệ quả ở thread pool, HTTP API và outbox

### 13.1. Publisher blocking trong HTTP request

Giả sử API nhận 100 requests/s, mỗi request phải phát ba event, mỗi confirm trung bình 20 ms. Nếu code publish từng event trong HTTP thread, chỉ riêng thời gian chờ trên mỗi request đã xấp xỉ:

```text
3 events × 20 ms/event = 60 ms waiting/request
```

Đây chưa bao gồm DB, serialization, network của API, logic nghiệp vụ và p99 tail latency. Khi broker bị chậm, nhiều request threads có thể cùng block, khiến latency/API timeout tăng và kéo theo retry từ client.

Nếu có thread pool 50 luồng, tối đa số request blocking ở từng thời điểm còn chịu ảnh hưởng arrival rate và chi phí khác. **Đừng suy rằng chỉ thêm nhiều HTTP threads sẽ giải quyết vấn đề**, vì broker và database vẫn có giới hạn.

### 13.2. Transactional outbox tách hợp đồng HTTP khỏi publisher confirm

```mermaid
flowchart LR
    API["HTTP Order API"] --> DB[("DB transaction:<br/>order + outbox event")]
    DB --> RESP["Trả kết quả theo hợp đồng API"]
    DB --> RELAY["Outbox relay"]
    RELAY -->|"basicPublish"| B{"RabbitMQ"}
    B -->|"Publisher confirm"| STATE["Update outbox status"]
    B --> Q[("orders.work")]
    Q --> C["Idempotent consumer"]
```

Quy trình:

1. Ghi order và outbox event trong **cùng giao dịch DB**.
2. Sau commit, API trả kết quả theo hợp đồng (ví dụ `202 Accepted` nếu xử lý bất đồng bộ).
3. Relay đọc outbox, publish với eventId ổn định.
4. Relay đợi confirm; bản ghi được đánh dấu `PUBLISHED` khi đáp ứng cả confirm và chính sách routing.
5. Khi timeout/NACK, relay giữ event và thử lại theo backoff.
6. Consumer chống xử lý trùng theo eventId vì retry có thể tạo nhiều bản message.

**Outbox không đòi publisher dùng async streaming ngay.** Một hệ thống nhỏ có thể bắt đầu bằng relay gửi tuần tự từng message, rồi tối ưu batch/async khi throughput đòi hỏi.

### 13.3. Idempotency và mơ hồ khi mất confirm

Nếu broker nhận một message rồi ACK bị mất, relay sẽ nghĩ chưa được xác nhận. Để tránh mất event, relay thử lại. RabbitMQ không mặc định khử trùng theo `messageId`, nên cùng eventId có thể có hai bản ở queue.

Một consumer có thể dùng unique key:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

Khi nhận event, consumer ghi dấu và tác động nghiệp vụ trong transaction. Nếu đã thấy key, bỏ qua side effect và ACK. Đây là một kỹ thuật mang lại **hiệu ứng idempotent**, không phải bảo đảm giao thức “exactly-once”.

## 14. Khi nào chuyển từ sequential sang batch?

Dấu hiệu:

- `publisher_confirm_latency_seconds` cao khiến thread thường xuyên chờ.
- Publisher throughput thấp dù queue/broker còn năng lực.
- Outbox backlog tăng vì relay không theo kịp arrival rate.
- Tăng số publisher threads tạo nhiều connection/channel hơn nhưng hiệu quả không tốt.
- SLA cần gửi hàng nghìn message/giây và payload tương đối đồng nhất.

### 14.1. Mẫu batch confirm

```java
channel.confirmSelect();

final int batchSize = 100;
int unconfirmedInBatch = 0;

for (Event event : events) {
    channel.basicPublish(
            event.exchange(),
            event.routingKey(),
            event.properties(),
            event.body());

    unconfirmedInBatch++;

    if (unconfirmedInBatch == batchSize) {
        channel.waitForConfirmsOrDie(10_000);
        unconfirmedInBatch = 0;
    }
}

if (unconfirmedInBatch > 0) {
    channel.waitForConfirmsOrDie(10_000);
}
```

**Ưu điểm:** pipeline nhiều message trước một điểm chờ; thường cải thiện throughput đáng kể, nhất là với broker qua mạng xa hoặc các ghi bền cần batching.

**Nhược điểm:** khi wait ném exception cho batch, ứng dụng chỉ biết **có vấn đề trong nhóm outstanding**, không biết chính xác những message nào đã vào queue. Nên:

- Giữ thông tin batch/IDs trong outbox.
- Không đánh dấu cả batch `PUBLISHED` khi có NACK/timeout.
- Retry những event chưa có bằng chứng theo chính sách.
- Chống trùng consumer nếu một phần batch đã thực sự được broker nhận.
- Tách trường hợp returned message qua `mandatory` nếu routing sai.

### 14.2. Batch size nên chọn thế nào?

Chọn thử các mức `1, 10, 50, 100, 500` trong lab rồi đo. Không có batch size tối ưu chung:

- Batch quá nhỏ → chờ nhiều, throughput thấp.
- Batch quá lớn → nhiều event cùng có kết quả không chắc chắn nếu timeout.
- Payload lớn → memory/network có thể trở thành bottleneck.
- Broker/quorum chậm → batch quá lớn có thể làm burst in-flight.
- Hệ thống cần latency thấp cho từng event → batch lớn có thể làm event đầu batch chờ thêm.

Có thể áp dụng **batch theo count hoặc timeout**, ví dụ đạt 100 message hoặc đã chờ 50 ms kể từ event đầu, thay vì để event ít tải bị giữ mãi.

## 15. Khi nào chuyển từ sequential sang asynchronous confirms?

Nếu cần throughput lớn và muốn phân loại chính xác từng publish, dùng **streaming publisher confirms**:

1. Bật `confirmSelect()`.
2. Trước mỗi `basicPublish`, lấy `getNextPublishSeqNo()`.
3. Đăng ký `sequence → eventId` vào map **trước khi publish**.
4. Tiếp tục gửi trong **outstanding window** có giới hạn.
5. Xử lý confirm callback ACK/NACK, có xét `multiple`.
6. Xử lý timeout, channel recovery và mandatory returns.
7. Giữ nguồn bền/outbox và retry với idempotency.

```mermaid
flowchart LR
    SEND["Publisher worker"] -->|"Send E1,E2,E3..."| B{"RabbitMQ"}
    SEND --> MAP["Pending map<br/>seq → eventId"]
    B -->|"ACK/NACK callbacks"| MAP
    MAP --> DONE["Update outbox / metrics"]
    MAP --> SLOT["Release outstanding slots"]
    SLOT --> SEND
```

Streaming giải phóng publisher thread khỏi `waitForConfirmsOrDie` mỗi message nhưng tăng yêu cầu correctness:

- Callback `multiple=true` phải giải quyết mọi outstanding seq ≤ tag.
- `multiple=false` chỉ giải quyết đúng một seq.
- Map có phạm vi **channel**, không dùng seq toàn hệ thống.
- Callback cần ngắn; không chặn I/O hoặc thực hiện publish/RPC phức tạp trên thread callback.
- Khi mất channel, số sequence của channel mới không được gộp với generation cũ.
- Giới hạn outstanding theo **count và bytes** để tránh bộ nhớ tăng vô hạn.

### 15.1. Mô hình window và throughput

Nếu producer giữ tối đa `W` messages chưa được confirm, latency trung bình L:

\[
\text{Throughput do window giới hạn}
\lesssim \frac{W}{L}
\]

Ví dụ L=20 ms, W=1 → khoảng 50 msg/s; W=100 → về mặt lý thuyết window có thể cho phép 5.000 msg/s **nếu broker, network, disk và application đủ sức**.

Tăng W quá mức có thể làm memory/pending tăng, khiến quá nhiều event có outcome mơ hồ khi network lỗi. Chọn window dựa trên `p95/p99` confirm latency, message size, throughput, memory và SLO.

### 15.2. Đừng tăng số channel vô hạn để “vượt qua chờ”

Một cách đối phó với sequential wait là chạy nhiều publisher threads/channels song song. Điều này **có thể tăng tổng throughput** so với một thread, nhưng có chi phí:

- Thêm channel/connection và callback/worker threads.
- Broker cần phục vụ thêm workload và fair scheduling.
- Khó giữ thứ tự publish ở toàn bộ nguồn.
- Nếu đồng thời quá nhiều mà broker quá tải, confirm latency tăng, lợi ích biến mất.
- Từng channel vẫn phải đảm bảo **không publish đồng thời từ nhiều thread** thiếu phối hợp.

Đối với nhu cầu throughput cao, **batch và async streaming với bounded window** thường là hướng có hiệu quả hơn việc nhân vô hạn các worker đang block.

## 16. Đo hiệu năng có phương pháp

### 16.1. Metric của publisher

| Metric | Mục đích |
|---|---|
| `publisher_publish_attempts_total` | Số lần gọi publish, khác logical event |
| `publisher_confirms_acked_total` | Số publish được broker ACK |
| `publisher_confirms_nacked_total` | Số publish bị NACK |
| `publisher_returns_total` | Số message không có queue đích khi mandatory |
| `publisher_confirm_latency_seconds` | Histogram p50/p95/p99 chờ confirm |
| `publisher_confirm_wait_timeout_total` | Số lần chờ quá deadline |
| `publisher_messages_per_second` | Throughput thực tế, cần ghi chiến lược |
| `publisher_outstanding_count` | 1 khi tuần tự, có thể lớn với batch/async |
| `outbox_pending_count` | Event chưa xác nhận publish trong nguồn bền |
| `publisher_channel_recovery_total` | Tần suất đóng/tạo lại channel |
| `broker_blocked_connection_total` | Tín hiệu broker flow control/alarms liên quan |

Không gắn từng `eventId` hoặc `messageId` làm label cho metric vì cardinality cao; dùng chúng trong log/trace có phân quyền và retention thích hợp.

### 16.2. Metric của RabbitMQ

Cần theo dõi đồng thời:

- Queue Ready và Unacked, message publish/deliver/ack rate.
- Publisher confirm rate và latency nếu metric export hỗ trợ.
- Disk free, memory alarms, connection blocking/flow.
- Loại queue (classic/quorum), durable, số replica/quorum health.
- Số connection/channel, network traffic và broker CPU.
- DLQ/parking queue backlog khi có returned message hoặc message bị consumer reject.
- Topology binding, vhost và quyền resource.

Nếu queue Ready tăng nhưng publisher confirm ACK vẫn đều, vấn đề có thể ở **consumer xử lý chậm**, không nhất thiết ở đường publish. Nếu confirms chậm và disk alarm xuất hiện, cần điều tra broker trước khi tăng số producer.

### 16.3. Checklist benchmark công bằng

Một phép thử nên giữ cố định:

1. RabbitMQ/server version.
2. Kiểu queue, durability và replication factor.
3. Cấu hình message delivery mode.
4. Kích thước payload và properties.
5. Số producer channels/threads.
6. Kết nối local/remote, TLS và network latency.
7. Tải broker trước/during test và consumer có chạy hay không.
8. Số message, warm-up, thứ tự test và số lần lặp.
9. Timeout policy, mandatory returns và số NACK.
10. Cách tính throughput: **confirmed messages/s**, không chỉ **calls to basicPublish/s**.

Khi có NACK/timeout/return, phải báo riêng số lỗi và thời gian; không lấy toàn bộ lần gửi chia thời gian rồi gọi đó là “successful throughput”.

### 16.4. Chú ý log và chi phí đo

In log mỗi message có thể làm benchmark sai vì console I/O và đồng bộ output chiếm nhiều thời gian. Với lab, chỉ log tóm tắt, hoặc lấy samples giới hạn. Nếu cần per-message tracing, đo thêm overhead của trace.

**Không benchmark bằng cách ép tắt broker production hay làm đầy disk thật**. Các thử nghiệm lỗi phải chạy trên lab có quota riêng.

## 17. Những lỗi thường gặp khi chờ từng message

| Hiện tượng | Nguyên nhân có thể | Cách giải quyết |
|---|---|---|
| `waitForConfirmsOrDie` báo channel chưa ở confirm mode | Quên `confirmSelect()` trên channel đang dùng | Bật confirms trước khi publish trên **channel đó** |
| Publisher chỉ vài chục msg/s dù CPU rảnh | Mỗi message chờ latency mạng/ghi bền | Đo confirm latency, dùng batch/async nếu cần |
| Publisher ACK nhưng queue nghiệp vụ không có message | No-route (mandatory=false), AE parking, consumer đã ACK, TTL/overflow | Bật returns/mandatory, kiểm tra queue và topology |
| Publisher bị timeout nhưng queue lại có message | ACK tới muộn/bị mất | Đánh dấu UNKNOWN, retry với idempotency |
| `basicPublish` không ném lỗi nhưng exchange sai tên | Lỗi protocol được broker gửi bất đồng bộ và channel đóng | Kiểm tra channel shutdown, sửa exchange và xử lý outstanding |
| Batch wait ném exception, không biết message nào thất bại | Chờ chung cho nhiều message | Dùng per-message confirm hoặc async sequence map, outbox |
| Spring `waitForConfirmsOrDie` dùng ngoài `invoke` | RabbitTemplate channel được cache, không cùng scope | Đặt trong `template.invoke(...)` |
| Spring không nhận confirm future | Chưa bật `publisher-confirm-type: correlated` hoặc cấu hình factory sai | Kiểm tra connection factory và correlation |
| Code đánh dấu sent khi vừa gọi `basicPublish` | Nhầm send call với broker ACK | Đánh dấu sau confirm và kiểm tra routing policy |
| Đặt timeout rất thấp rồi retry liên tục | Timeout gây nhiều UNKNOWN, tăng duplication | Chọn deadline dựa trên p99, backoff, outbox |
| Thêm quá nhiều publisher threads làm broker chậm hơn | Concurrency quá cao, disk/quorum bottleneck | Dùng bounded concurrency/window, đo broker |
| Publisher confirm ACK được hiểu là consumer xử lý xong | Nhầm phạm vi confirmation | Dùng business result/consumer ACK theo từng hợp đồng |
| Confirm bình thường nhưng backlog downstream tăng | Consumer không theo kịp | Giám sát Ready, ACK rate, prefetch, DB/API latency |
| Per-message wait bị chặn khi shutdown | Không có thời hạn hoặc shutdown procedure | Timeout, ngừng nhận việc, giữ outbox pending |

### 17.1. Thời gian timeout nên chọn bao nhiêu?

Không có con số chung cho mọi môi trường. Timeout `5.000 ms` trong code là **tham số lab**. Chọn dựa trên:

- Confirm latency p95/p99 trong tải cao.
- Độ trễ mạng/khu vực.
- Queue type, durability và quorum health.
- Disk pressure, broker alarms, khả năng failover.
- SLA của outbox relay và số event tồn đọng được phép.

Một timeout quá thấp biến confirms hợp lệ nhưng chậm thành trạng thái UNKNOWN thường xuyên. Timeout quá cao khiến publisher block lâu và mất khả năng phục hồi nhanh.

### 17.2. Phân biệt lỗi điều kiện nghiệp vụ

Một publisher đã được confirm vẫn có thể làm consumer gặp lỗi schema hoặc business rule. Điều này phải xử lý qua consumer error handling, retry/DLX/DLQ, idempotency và event/result hợp đồng — **không xử lý bằng cách cho publisher resend vì consumer bị lỗi**.

### 17.3. Không sử dụng transaction channel cùng confirm mode

RabbitMQ AMQP 0.9.1 có transaction channel với `tx.select`/`tx.commit`, nhưng chúng có chi phí đáng kể. Channel đã ở transaction mode không thể đồng thời ở confirm mode. Với yêu cầu “broker đã nhận/lưu publish”, publisher confirms thường là lựa chọn phù hợp hơn; với nghiệp vụ DB + publish, transactional outbox xử lý atomicity giữa DB và message broker ở tầng kiến trúc.

## 18. Bài tập và kiểm tra kiến thức

### Bài tập A — Dự đoán độ trễ

Một publisher gửi 800 message, mỗi confirm mất trung bình 15 ms, bỏ qua chi phí chuẩn bị.

1. Ước lượng throughput tuần tự của một worker.
2. Ước lượng tổng thời gian gửi 800 message.
3. Nếu batch size 20 và mỗi lần đợi confirm batch mất 20 ms, thời gian theo mô hình gần đúng là bao nhiêu?
4. Nếu có năm publisher channels tuần tự, tại sao không được cam kết throughput sẽ tăng đúng năm lần?

**Đáp án kiểm tra:** khoảng `66,7 msg/s`; khoảng `12 giây`; batch có 40 lượt chờ × 20 ms = `0,8 giây` **cộng chi phí gửi và xử lý**. Năm channel có thể bị giới hạn bởi broker, disk, network và downstream.

### Bài tập B — Phân biệt ACK và RETURN

Publisher gửi `order.unknown` tới exchange `orders.events`, bật `mandatory=true`. Broker không tìm được queue đích và không có AE hợp lệ.

1. Publisher có thể nhận `basic.return` không?
2. Publisher có thể vẫn nhận confirm ACK không?
3. Nếu `waitForConfirmsOrDie` trả về bình thường, có nên đánh dấu event đã đến đúng queue nghiệp vụ không?
4. Nếu gắn AE fanout đến parking queue, basic.return sẽ thay đổi thế nào?

**Gợi ý:** có thể RETURN rồi ACK; nếu AE route thành công thì không RETURN nhưng message ở parking queue, không phải queue nghiệp vụ mong muốn.

### Bài tập C — Giải thích timeout

Một lần gửi `E-101` bị timeout nhưng consumer sau đó thấy `E-101` trong queue.

1. Đây có phải broker “gửi trùng” vì routing không?
2. Vì sao publisher không biết kết quả lúc timeout?
3. Nếu relay retry cùng eventId, consumer cần cơ chế nào?
4. Outbox record nên ở trạng thái nào cho tới khi quyết định retry?

### Bài tập D — Sửa code sai

Đoạn sau có vấn đề gì?

```java
for (Event e : events) {
    channel.basicPublish(
            e.exchange(), e.routingKey(), e.properties(), e.body());
    outbox.markPublished(e.id());   // lỗi về thời điểm
}
channel.confirmSelect();            // bật quá muộn
channel.waitForConfirmsOrDie(5000);
```

**Đáp án:** bật confirms **trước publish**, không đánh dấu outbox published khi mới gọi `basicPublish`. Với chiến lược từng message, chờ sau **mỗi** publish rồi mới xử lý kết quả. Nếu chuyển sang batch, phải tương quan kết quả của batch và giữ nguồn dữ liệu khi timeout/NACK.

### Bài tập E — Benchmark

1. Chạy Java lab với `MESSAGE_COUNT=200`, `BATCH_SIZE=50`.
2. Thử tăng payload từ `event-N` lên 4 KiB và 64 KiB.
3. Thực hiện ba lần cho mỗi kịch bản; đổi thứ tự sequential/batch giữa các lần nếu bạn tách code.
4. Ghi elapsed time, throughput, confirm latency và CPU/disk broker.
5. Rút kết luận về hiệu quả pipeline **trên môi trường đã đo**, không khái quát thành một hằng số.

### Bài tập F — Lựa chọn giải pháp

Chọn giữa sequential, batch và streaming async cho ba trường hợp:

| Tình huống | Hướng gợi ý |
|---|---|
| Script quản trị phát 10 event/tháng | Sequential confirm đơn giản |
| Outbox relay vài nghìn event/phút | Batch hoặc async tùy confirm latency và yêu cầu tương quan |
| Pipeline hàng chục nghìn event/s với SLA gắt | Streaming confirms + bounded window + idempotency |

Giải thích thêm điều bạn sẽ làm khi broker NACK, timeout hoặc message bị RETURN.

### Bài tập G — Phân biệt bảo đảm

Đặt ba câu hỏi cho một ACK confirm:

1. Nó có bảo đảm publisher không phải retry khi process chết sau ACK nhưng trước ghi trạng thái outbox không?
2. Nó có bảo đảm message đến một **queue cụ thể** khi có AE hay không?
3. Nó có bảo đảm consumer đã commit business transaction hay không?

Cả ba câu trả lời đều **không tự động là có**. Mỗi yêu cầu cần thêm thiết kế ngoài publisher confirms.

## 19. Checklist triển khai per-message confirms

- [ ] Publisher channel được bật `confirmSelect` trước lần publish đầu tiên.
- [ ] Mỗi lần gửi có `eventId`/`messageId` hợp lệ, ổn định khi retry.
- [ ] Code chờ `waitForConfirmsOrDie(timeout)` hoặc equivalent future **sau từng publish** khi lựa chọn sequential.
- [ ] Không có thread khác publish chung channel làm hỏng giả định một outstanding.
- [ ] NACK, timeout, channel close và connection fail được xử lý riêng.
- [ ] Timeout được coi là **UNKNOWN**, không khẳng định message đã mất.
- [ ] Có outbox/source bền nếu message quan trọng sau business commit.
- [ ] Consumer có idempotency để chịu được retry sau mất confirm.
- [ ] Khi cần kiểm tra routing, đã bật `mandatory=true` và return callback phù hợp.
- [ ] Có phân biệt publisher ACK, basic.return và consumer ACK.
- [ ] Đã đo confirm latency p50/p95/p99 và throughput thực tế.
- [ ] Có giới hạn tốc độ và tránh tăng vô hạn số channel/threads.
- [ ] Khi throughput không đủ, có kế hoạch chuyển batch/async với pending window.
- [ ] Java client `waitForConfirmsOrDie` không bị gọi trên channel chưa ở confirm mode.
- [ ] Spring `waitForConfirmsOrDie` dùng trong scope `RabbitTemplate.invoke` hoặc futures có correlation chính xác.
- [ ] Queue/binding, durability, queue type và publish properties được kiểm tra.
- [ ] Không áp dụng môi trường benchmark/đứt kết nối cố ý lên broker production.
- [ ] Metric/log không chứa PII hoặc high-cardinality eventId labels.
- [ ] Khi shutdown, đã bảo toàn trạng thái outbox còn UNKNOWN/PENDING.
- [ ] Có quy trình điều tra DLQ, replay, consumer lag và resource alarms.

## 20. Tổng kết và tài liệu tham khảo

**Năm kết luận quan trọng:**

1. **Chờ confirm sau mỗi message là phương pháp dễ hiểu nhất** để biết lần publish vừa gửi đã được broker xác nhận hay chưa. `waitForConfirmsOrDie` là lời chờ đồng bộ trên các phản hồi AMQP bất đồng bộ.
2. **Thông lượng bị giới hạn bởi chu kỳ gửi–chờ:** với một publish outstanding và confirm latency L, throughput của một worker xấp xỉ `1/L`, trước các overhead khác.
3. **Chờ từng message không tăng độ đúng đắn nghiệp vụ thành exactly-once.** Timeout có thể mơ hồ; ACK không phải consumer ACK và không chứng minh đã vào đúng business queue nếu message bị no-route/AE.
4. **Batch và streaming confirms giảm thời gian chờ lặp**, nhưng yêu cầu quản lý pending events và recovery phức tạp hơn. Không có chiến lược tối ưu cho mọi workload.
5. **Outbox, idempotency, mandatory returns và quan sát broker** bổ sung những bảo đảm còn thiếu giữa DB, publisher, queue và consumer.

Các tài liệu chính thức và tài liệu công cụ để tra cứu:

1. [RabbitMQ Tutorial #7 — Reliable Publishing with Publisher Confirms (Java)](https://www.rabbitmq.com/tutorials/tutorial-seven-java): ba cách xử lý confirms, `waitForConfirmsOrDie` từng message, theo batch và async.
2. [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): điều kiện ACK, NACK, message bền, ordering, returns và publisher data safety.
3. [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): publishing strategies, streaming confirms, mandatory returns, flow control và lỗi exchange.
4. [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): reconnect, publish retry và nguy cơ duplicate.
5. [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): quorum replication và những đánh đổi về hiệu năng/độ bền.
6. [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): queue overflow và tác động publisher NACK khi queue đầy.
7. [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): channel, confirm mode, callback, thread safety và recovery.
8. [RabbitMQ Java Client trên Maven Central](https://central.sonatype.com/artifact/com.rabbitmq/amqp-client/5.36.0): dependency minh họa dùng trong bài lab.
9. [Spring AMQP — AmqpTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): scoped `RabbitTemplate.invoke`, SIMPLE/CORRELATED confirms, returns và `CorrelationData.getFuture()`.
10. [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): connection/channel cache và publisher channel lifecycle.

Hiểu đúng **độ tin cậy nhận được khi chờ publisher confirm từng thông điệp** và **thông lượng phải đánh đổi** giúp bạn chọn giải pháp phù hợp với tải thực tế: giữ cách tuần tự cho các luồng đơn giản, chuyển sang batch/streaming khi cần mở rộng, và luôn bảo toàn sự kiện quan trọng khi chưa thể xác định broker đã xác nhận hay chưa.
