# Prefetch và cửa sổ thông điệp chưa được xác nhận

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích cách RabbitMQ **đẩy delivery** tới consumer và vì sao cần giới hạn số thông điệp **chưa được xác nhận (unacknowledged)**.
- Phân biệt `messages_ready`, `messages_unacknowledged`, tổng message trong queue, `prefetch count` và số consumer đang hoạt động.
- Sử dụng `basic.qos`/`channel.basicQos` để thiết lập **prefetch**, hiểu semantics thường gặp **theo consumer** trong RabbitMQ và các lưu ý về `global`.
- Mô tả cách `basicAck`, `basicNack`, `basicReject`, mất kết nối và consumer acknowledgement làm thay đổi **cửa sổ unacked**.
- Điều chỉnh prefetch cùng số consumer, tốc độ xử lý, DB connection pool và khả năng chịu tải của hệ thống; tránh cả **thiếu throughput** lẫn **quá nhiều message in-flight**.
- Thực hành với **RabbitMQ Java Client** và **Spring AMQP**, kiểm thử backlog/redelivery, giám sát và xây dựng phương án backpressure an toàn.

## 1. Tại sao broker không nên đẩy vô hạn?

Giả sử Order Service gửi 10.000 công việc tạo thumbnail đến exchange RabbitMQ. Exchange định tuyến vào queue `lab.flow.jobs`; Thumbnail Worker phải tải ảnh, biến đổi và ghi kết quả. Mỗi công việc có thể mất 0,5–3 giây, trong khi publisher tạo hàng trăm message mỗi giây.

Nếu broker đẩy một số lượng rất lớn đến **một consumer chậm**, nhiều message có thể nằm trong trạng thái đã giao nhưng chưa xác nhận. Chúng chiếm bộ nhớ ứng dụng, làm tăng rủi ro khi worker chết, và các consumer khác có thể không nhận được phần việc đang nằm in-flight đó.

**Prefetch** điều tiết lượng công việc RabbitMQ có thể giao **chưa được ACK đồng thời** cho một consumer khi dùng manual acknowledgement.

```mermaid
flowchart LR
    P["Publisher<br/>100 jobs/s"] --> E{"Exchange"}
    E --> Q[("Queue<br/>lab.flow.jobs")]
    Q -->|"delivery tối đa theo prefetch"| C["Consumer<br/>xử lý + ACK"]
    C -.->|"basic.ack → trả credit"| Q
    Q --- R["Message chưa giao<br/>vẫn ở trạng thái ready"]
```

**Prefetch không xóa message, không tạo thêm worker và không giới hạn số message publisher được gửi.** Nó giới hạn số delivery chưa xác nhận trong phạm vi được áp dụng; phần còn lại có thể chờ trong queue, chịu ảnh hưởng của TTL, queue limits và các chính sách vận hành khác.

### 1.1. Hình dung cửa sổ (window) của consumer

Giả sử consumer có `prefetch=3` và manual ACK:

```text
Queue ban đầu:  M1 M2 M3 M4 M5 M6
Consumer nhận: M1 M2 M3

Ready trong queue:            M4 M5 M6
Delivered but unacknowledged: M1 M2 M3
Prefetch credit còn lại:      0

Consumer xử lý xong M1 → basic.ack(M1)
Broker có thể giao tiếp M4

Ready:   M5 M6
Unacked: M2 M3 M4
Credit:  0
```

Window không phải một nhóm cố định gồm ba message. **Mỗi ACK giải phóng khả năng nhận thêm delivery**, miễn queue có message sẵn sàng, consumer còn đăng ký và broker có thể tiếp tục giao.

## 2. Các trạng thái cần đọc đúng

| Khái niệm | Ý nghĩa | Điều dễ nhầm |
|---|---|---|
| **Ready** | Message đang trong queue, sẵn sàng cho broker giao đến consumer thích hợp | Không bao gồm những delivery đã giao nhưng chưa ACK |
| **Unacknowledged (unacked)** | Message đã được giao theo manual ACK nhưng broker chưa nhận xác nhận hoàn tất | Không đồng nghĩa message đã xử lý xong |
| **Total messages** | Số message ready + unacked theo phép đếm queue thường dùng | Không phải tổng mọi message từng publish |
| **Prefetch count** | Giới hạn số delivery outstanding theo phạm vi áp dụng | Không đồng nghĩa số consumer hoặc số thread xử lý |
| **Consumers** | Số consumer subscriptions trên queue | Hai consumer cùng queue chia việc, không nhận bản sao riêng |
| **Ack rate** | Tốc độ consumer ACK delivery | Không tự chứng minh database đã commit đúng |
| **Redelivery** | Delivery được broker giao lại theo điều kiện áp dụng | Không phải publisher đã gửi sự kiện mới |

Ví dụ đo nhanh trong lab:

```text
messages_ready            = 97
messages_unacknowledged   = 3
messages (tổng hiện tại)  = 100
consumers                 = 1
prefetch của consumer     = 3
```

Đó là một **ảnh chụp tại thời điểm quan sát**. Sau vài mili giây, worker có thể ACK và broker giao thêm, nên số đo thay đổi. Không suy rằng mọi message `ready` là lỗi, hoặc `ready=0` có nghĩa publisher chưa từng gửi.

### 2.1. Tại sao unacked vẫn cần được tính?

Message unacked là **trách nhiệm chưa hoàn tất**. Nếu consumer chết, những delivery này có thể được requeue/redeliver theo cơ chế queue; nếu consumer cứ giữ mãi mà không ACK, chúng vẫn chiếm phần window và có thể chặn broker gửi thêm cho consumer đó.

Prefetch cao không tự có nghĩa xử lý tốt hơn: nó chỉ cho phép nhiều message **đang giao nhưng chưa được xác nhận** hơn.

## 3. `basic.qos` và `prefetch_count`

Trong AMQP 0-9-1, phương thức `basic.qos` dùng để điều chỉnh chất lượng dịch vụ (QoS) cho việc giao message. RabbitMQ Java Client cung cấp:

```java
channel.basicQos(10);
```

Trong cách dùng thông thường của RabbitMQ, lời gọi trên đặt **prefetch count = 10 cho mỗi consumer** đăng ký theo semantics của broker với `global=false`.

```java
channel.basicQos(10); // Thiết lập trước khi đăng ký consumer.

channel.basicConsume(
        "lab.flow.jobs",
        false,        // manual ACK
        deliverCallback,
        cancelCallback);
```

**Phải dùng manual ACK để prefetch tạo cửa sổ delivery outstanding có ý nghĩa.** Với AMQP `autoAck=true`, broker không chờ ACK từ client cho từng delivery; prefetch theo số message chưa ACK không bảo vệ ứng dụng khỏi nhận quá tải theo cách tương tự.

### 3.1. Các tham số thường gặp

| API | Ý định | Ghi chú |
|---|---|---|
| `channel.basicQos(10)` | Prefetch count 10, `global=false` | Cách phổ biến nhất |
| `channel.basicQos(1)` | Mỗi consumer tối đa một delivery outstanding | Thích hợp khởi đầu cho xử lý nặng/tuần tự |
| `channel.basicQos(0)` | Không giới hạn theo prefetch count đã đặt | **0 không có nghĩa dừng giao** |
| `channel.basicQos(10, false)` | Giới hạn 10 theo semantics per-consumer của RabbitMQ | Tương tự overload một tham số |
| `channel.basicQos(20, true)` | Thiết lập giới hạn theo channel ở RabbitMQ khi dùng `global=true` | Có thể giảm hiệu năng; cần kiểm tra phiên bản và hỗ trợ |

RabbitMQ khác cách diễn giải **chuẩn AMQP 0-9-1** ở điểm quan trọng: với `global=false`, giá trị prefetch thường được broker áp dụng **riêng cho từng consumer** thay vì chia chung một hạn mức trên toàn channel.

**Lưu ý phiên bản:** theo tài liệu RabbitMQ hiện hành, QoS `global=true`/per-channel **đã deprecated và bị vô hiệu hóa mặc định từ RabbitMQ 4.3**; chỉ sử dụng được khi tính năng cũ được cho phép rõ ràng. Cơ chế này có thêm chi phí phối hợp giữa channel và queue. **Thiết kế mới nên chọn `global=false`/per-consumer**, không sao chép cấu hình global QoS vào broker mới mà chưa kiểm chứng. Xem [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch).

### 3.2. Nếu cùng một channel có nhiều consumer?

Giả sử:

```java
channel.basicQos(5); // global=false
channel.basicConsume("lab.flow.jobs", false, callbackA, cancelA);
channel.basicConsume("lab.flow.jobs", false, callbackB, cancelB);
```

Thông thường RabbitMQ áp dụng **5 unacked cho mỗi consumer**, không phải 5 unacked tổng cộng cho cả hai subscription. Tổng unacked trên channel đó có thể tới khoảng **10**, nếu broker không có một giới hạn khác đang áp dụng và queue đủ message.

```text
Channel A
  Consumer A: unacked ≤ 5
  Consumer B: unacked ≤ 5

Unacked tổng ở channel có thể lên tới 10.
```

**Delivery tag của ACK vẫn có phạm vi channel**, dù prefetch áp dụng theo consumer. Không nhầm “cửa sổ theo consumer” với “ACK multiple theo consumer”: `basicAck(tag,true)` vẫn có thể xác nhận những delivery outstanding trên **cùng channel**, kể cả do consumer khác đăng ký trên channel đó nhận.

### 3.3. Khi áp dụng hai giới hạn (chỉ ở broker còn hỗ trợ)

Trong cấu hình/version hỗ trợ, nếu vừa có prefetch **per-consumer** vừa có giới hạn **per-channel** (`global=true`), RabbitMQ có thể cần bảo đảm **cả hai**:

```java
channel.basicQos(10, false); // mỗi consumer tối đa 10 outstanding
channel.basicQos(15, true);  // tổng channel tối đa 15 outstanding
```

Hai consumer trên channel đó không thể cùng giữ đủ 10 outstanding nếu channel-wide limit 15 vẫn đang áp dụng. Vì **RabbitMQ 4.3 trở đi mặc định không cho phép tính năng global QoS cũ**, đây chỉ là ví dụ lý giải semantics trên broker còn hỗ trợ/được bật rõ ràng, **không phải cấu hình khuyến nghị để chạy lab mới**.

### 3.4. `basic.get` không dùng prefetch như `basic.consume`

`basic.get` là API **pull một message** theo mỗi lần gọi; `basic.qos` không điều tiết các lời gọi polling này theo cùng cách nó điều tiết delivery được broker **push tới registered consumers**.

```java
GetResponse response = channel.basicGet("lab.flow.jobs", false);
if (response != null) {
    long tag = response.getEnvelope().getDeliveryTag();
    // Xử lý nghiệp vụ...
    channel.basicAck(tag, false);
}
```

Vẫn phải ACK nếu `basic.get(..., false)` trả message. Không dùng vòng polling nhanh `basicGet` thay cho `basic.consume` chỉ để “né” prefetch, vì dễ phát sinh round-trip, outstanding không được giới hạn như kỳ vọng và quá tải broker.

## 4. Cách ACK/NACK mở hoặc giữ window

Khi `autoAck=false`:

```java
long tag = delivery.getEnvelope().getDeliveryTag();
channel.basicAck(tag, false);
```

Broker giải phóng credit cho delivery đã ACK, nên có thể push tiếp. Cũng có các thao tác xác nhận âm:

```java
channel.basicNack(tag, false, true);  // Từ chối và requeue
channel.basicNack(tag, false, false); // Từ chối, không requeue
channel.basicReject(tag, false);     // Từ chối một delivery, không requeue
```

| Thao tác | Kết quả với delivery | Tác động window |
|---|---|---|
| `basicAck(tag,false)` | Delivery hoàn tất | Giải phóng một slot unacked |
| `basicNack(tag,false,true)` | Delivery bị từ chối và yêu cầu requeue | Giải phóng slot hiện tại, nhưng message có thể được giao lại ngay |
| `basicReject(tag,false)` | Delivery không được requeue | Giải phóng slot; có thể dead-letter khi DLX được cấu hình |
| Channel/connection đóng khi còn unacked | Những delivery chưa xác nhận có thể bị requeue/redeliver | Cửa sổ của consumer cũ không còn, consumer khác có thể nhận lại |

**Không requeue liên tục một message lỗi schema chỉ để window luôn còn credit.** Điều đó có thể tạo vòng lặp nóng khiến ready/unacked luân chuyển nhanh, tăng CPU, log và redelivery rate mà không đạt tiến độ nghiệp vụ.

### 4.1. ACK chỉ khi công việc thật sự hoàn tất

Với nghiệp vụ ghi database:

```text
basic.deliver → validate → transaction → COMMIT → basic.ack
```

Nếu ACK **trước** DB commit, worker crash có thể khiến công việc bị mất. Nếu worker commit xong nhưng ACK không tới broker, message có thể bị giao lại: phải có **idempotency** theo `eventId` hoặc khóa nghiệp vụ, không dựa vào delivery tag.

### 4.2. ACK `multiple=true` khi xử lý song song

```java
channel.basicAck(tag, true);
```

Với `multiple=true`, lệnh ACK bao trùm **mọi delivery outstanding có delivery tag ≤ tag trên channel đó**. Nếu worker xử lý tag 12 xong trước tag 10 và 11, `basicAck(12,true)` có thể ACK **sớm cả 10 và 11**.

**Khi xử lý song song, ưu tiên `basicAck(tag,false)` từng delivery**, phối hợp thread/channel đúng cách. Delivery tag **không phải** ID toàn cục; không nhận trên channel A rồi ACK bằng channel B, ngay cả khi hai channel có số tag giống nhau.

## 5. Tính toán cửa sổ unacked theo số consumer và tốc độ xử lý

### 5.1. Giới hạn lý thuyết theo prefetch

Giả sử có `C` consumer subscriptions cùng đọc từ một queue, mỗi consumer có `P` là prefetch count (khác 0) và dùng manual ACK. Với cấu hình per-consumer phổ biến:

\[
U_{\text{max}} \approx C \times P
\]

Trong đó `U` là tổng số delivery **outstanding/unacked**; giới hạn thực tế còn bị ảnh hưởng bởi số message sẵn có, consumer khả dụng, các hạn mức khác và trạng thái broker.

Ví dụ:

| Số consumer `C` | Prefetch mỗi consumer `P` | Trần unacked xấp xỉ | Ý nghĩa |
|---:|---:|---:|---|
| 1 | 1 | 1 | Xử lý tuần tự chặt nếu callback không song song |
| 2 | 5 | 10 | Hai consumer có thể cùng giữ 10 delivery |
| 4 | 10 | 40 | Tối đa khoảng 40 job in-flight ở broker |
| 8 | 50 | 400 | Có thể tạo áp lực RAM, DB và redelivery lớn khi lỗi |

**Không kết luận “400 message đang chạy song song”.** `U=400` chỉ nói broker đã giao tối đa chừng ấy delivery và chưa nhận ACK; một phần có thể đang xếp hàng trong bộ nhớ client hoặc executor của ứng dụng.

### 5.2. Little's Law như một công cụ ước lượng

Nếu worker xử lý ổn định ở tốc độ trung bình `λ` (job/giây) và thời gian từ lúc delivery đến ACK là `W` (giây), lượng delivery đang in-flight trung bình gần đúng:

\[
L \approx \lambda \times W
\]

Ví dụ tốc độ thực tế `λ=40` job/giây và thời gian delivery→ACK trung bình `W=0,2` giây thì:

\[
L \approx 40\times0,2 = 8\ \text{delivery}
\]

Điều đó gợi ý hệ thống cần đủ cửa sổ/concurrency để có khoảng tám job in-flight nếu muốn duy trì tốc độ đó. **Không phải** công thức chọn `prefetch=8` cho mọi service: prefetch còn tùy số consumer, độ biến thiên latency, batch IO, callback threading và cách ACK.

### 5.3. Prefetch không tạo thêm khả năng xử lý

Một listener thực hiện công việc đồng bộ, mỗi job mất 200 ms và chỉ có **một luồng nghiệp vụ**:

```text
Xử lý mỗi job: 200 ms
Một worker xử lý tuần tự: khoảng 5 job/giây

prefetch=1  → khoảng 5 job/giây, nếu không bị nghẽn network
prefetch=10 → vẫn khoảng 5 job/giây, nếu không thêm concurrency
```

Tăng prefetch lên 10 có thể giúp giảm khoảng trống giữa các lần nhận khi network hoặc IO pipeline là nút thắt; **nhưng không biến một CPU-bound worker thành 10 worker song song**. Để tăng tốc công việc thực sự có thể xử lý song song, cần tăng consumer/concurrency trong khả năng DB, CPU và hệ thống phụ thuộc.

### 5.4. Một cách chọn giá trị khởi đầu

Đối với một service mới:

1. Đo **thời gian xử lý trung bình và p95/p99** của một job, nhu cầu throughput và giới hạn hệ thống ngoài.
2. Xác định số worker/consumer có thể thực thi song song một cách an toàn; đừng vượt quá DB pool hoặc rate limit của API.
3. Khởi đầu với prefetch **nhỏ và hữu hạn**, ví dụ `1–10` cho công việc nặng, `10–30` cho IO có thời gian chờ, **chỉ như các giá trị thử nghiệm**.
4. Tăng dần trong môi trường đo được, so sánh throughput, end-to-end latency, unacked, memory và fairness.
5. Dừng tăng nếu throughput đã bão hòa hoặc backlog/độ trễ của consumer khác xấu đi.
6. Ghi rõ cấu hình theo môi trường và benchmark lại sau khi thay đổi queue type, replica, số consumer hoặc thuật toán xử lý.

Không có một giá trị “prefetch tốt nhất cho RabbitMQ” áp dụng cho mọi loại message.

## 6. Fairness: một consumer chậm có thể giữ quá nhiều việc

Khi nhiều consumer cạnh tranh nhận delivery từ cùng queue, RabbitMQ xét **consumer còn khả năng nhận** theo prefetch và trạng thái. Hệ thống không cam kết chia đều tuyệt đối 50/50 hoặc giữ thứ tự hoàn tất như thứ tự publish.

```mermaid
flowchart LR
    Q[("Queue<br/>200 jobs")] -->|"prefetch=50"| A["Worker A<br/>đang chậm"]
    Q -->|"prefetch=50"| B["Worker B<br/>đang nhanh"]
    A -.->|"ACK chậm"| Q
    B -.->|"ACK nhanh"| Q
```

Nếu A giữ 50 delivery unacked và phải chờ một API lỗi nhiều giây, B **không thể tự lấy những delivery đang in-flight ở A**. Chúng chỉ có thể được giao lại trong những tình huống như A NACK/requeue hoặc channel/connection của A đóng (theo cơ chế queue).

### 6.1. Prefetch thấp giúp giảm “ôm việc”

Với `prefetch=1`, mỗi consumer chỉ giữ một delivery outstanding. Worker nhanh ACK xong lại có khả năng nhận job mới, còn worker chậm không giữ sẵn 50 job chờ trong heap. Đây có thể là thiết kế tốt khi **công việc chậm/không đồng đều**, dù chưa chắc cho throughput tối đa.

### 6.2. Prefetch cao cải thiện pipeline nhưng tăng rủi ro

Prefetch lớn có thể hữu ích nếu:

- Xử lý nhiều tác vụ IO đồng thời được kiểm soát.
- Latency mạng giữa client và broker lớn.
- Worker có khả năng xử lý song song thực sự, có giới hạn executor/DB pool.

Nhưng khi worker chết, nhiều delivery outstanding có thể quay lại queue/redeliver, gây một đợt **xử lý trùng**. Idempotency là yêu cầu ngay cả khi prefetch thấp; prefetch cao làm tăng lượng công việc cần phục hồi.

### 6.3. Competing consumers khác pub/sub

Hai instance Billing cùng consume `lab.flow.jobs` là **cạnh tranh xử lý cùng queue**. Chúng không nhận mỗi bên một bản sao message.

Nếu Billing và Analytics đều phải nhận đầy đủ sự kiện, cần **queue riêng cho từng consumer group** cùng binding vào exchange; prefetch của Billing không giới hạn trực tiếp số outstanding trong queue Analytics.

### 6.4. Single Active Consumer

Một queue được cấu hình **single active consumer** có thể chỉ cho phép một consumer active nhận message tại một thời điểm; các consumer khác chờ. Prefetch vẫn giới hạn số unacked của consumer active theo khả năng hỗ trợ.

Điều này hữu ích với một số workflow cần hạn chế song song, nhưng **không bảo đảm xử lý nghiệp vụ exactly-once**; khi active consumer chết, delivery unacked vẫn có thể redeliver và cần idempotency.

## 7. Những sự cố thường thấy khi window đầy

### 7.1. Consumer vẫn kết nối nhưng không nhận thêm

```text
Queue:
  ready = 400
  unacked = 10
Consumer count = 1
Consumer prefetch = 10
Callback đang chờ DB / quên basicAck
```

Broker có thể đã hết credit cho consumer đó. Thay vì chỉ tăng prefetch lên 100, hãy kiểm tra **tại sao 10 delivery chưa hoàn tất**, có lỗi transaction hoặc callback bị block hay không.

### 7.2. Consumer crash khi giữ delivery unacked

Khi channel/connection đóng bất thường, những delivery chưa ACK có thể được requeue/redeliver. Ví dụ:

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant A as Consumer A
    participant B as Consumer B
    Q-->>A: Delivery M1, M2 (prefetch=2)
    A->>A: Xử lý M1, M2 chưa ACK
    Note over A: Connection mất
    Q-->>B: Redelivery M1/M2 theo khả năng nhận
    B->>B: Kiểm tra eventId để chống trùng
    B->>Q: ACK sau commit
```

Đối với công việc có tác dụng phụ, ACK có thể bị mất **sau khi DB commit**. Vì thế consumer B không được tạo invoice/charge trùng chỉ vì thấy redelivery.

### 7.3. ACK timeout trên broker

RabbitMQ có cơ chế **consumer delivery acknowledgement timeout** trong các phiên bản/cấu hình hỗ trợ. Nếu một delivery nằm unacked quá lâu so với giới hạn, broker có thể **đóng channel với lỗi `PRECONDITION_FAILED`**; những delivery outstanding có thể được đưa lại queue.

Đừng sửa bằng cách đặt timeout vô hạn ngay khi có một job xử lý lâu. Cần kiểm tra transaction/HTTP timeouts, worker bị kẹt, thời gian SLA của tác vụ, thiết kế chia nhỏ job, prefetch và khả năng idempotent. Tên cấu hình, giá trị mặc định và phạm vi điều chỉnh **phụ thuộc phiên bản RabbitMQ/queue type**.

### 7.4. ACK sai channel hoặc double ACK

Delivery tag chỉ có ý nghĩa trên **channel nhận**. Nếu ACK bằng channel khác, broker có thể thấy `unknown delivery tag` hoặc tệ hơn là ACK nhầm delivery của channel khác có cùng số tag.

`basicAck(tag,true)` (cumulative ack) có thể ACK những message chưa thực sự hoàn tất khi callback chạy song song. Đây là **lỗi correctness**, không phải một cách tăng throughput có thể dùng tùy tiện.

### 7.5. Message lỗi vĩnh viễn và requeue nóng

Một JSON luôn lỗi parse nếu được `basicNack(tag,false,true)` liên tục có thể khiến slot unacked được giải phóng rồi lập tức bị chiếm lại bởi **chính message đó**, tạo retry loop.

Giải pháp là **phân loại transient/permanent errors**, retry có backoff/giới hạn và dead-letter/parking queue được cấu hình. Không dùng prefetch như một công cụ thay thế thiết kế retry.

## 8. Prefetch không thay thế flow control của publisher

RabbitMQ có nhiều lớp điều tiết khác nhau:

| Cơ chế | Hướng tác động | Chức năng |
|---|---|---|
| **Consumer prefetch** | Broker → consumer | Giới hạn delivery chưa ACK |
| **Manual ACK** | Consumer → broker | Báo khi delivery có thể hoàn tất, giải phóng credit |
| **Publisher confirms** | Broker → publisher | Xác nhận broker xử lý publish theo semantics |
| **Producer-side in-flight cap** | Ứng dụng publisher | Giới hạn số publish chưa có confirm, giảm memory/retry storm |
| **Broker connection blocking / resource alarms** | Broker → publisher connections | Gây backpressure khi memory/disk ở trạng thái báo động |
| **Queue length/TTL/overflow policies** | Bên trong queue | Quản lý tuổi thọ và dung lượng; một số cách có thể **loại message** |
| **Consumer concurrency / worker pool** | Trong ứng dụng | Giới hạn lượng công việc đang xử lý thật sự |

### 8.1. Mối quan hệ end-to-end

```mermaid
flowchart LR
    P["Producer<br/>bounded in-flight"] -->|"publish + confirms"| Q[("RabbitMQ queue<br/>ready backlog")]
    Q -->|"prefetch window"| C["Consumer<br/>bounded concurrency"]
    C -->|"DB/API requests"| S["Downstream<br/>bounded capacity"]
    S -.->|"commit xong"| C
    C -.->|"ACK giải phóng credit"| Q
```

Nếu publisher gửi 1.000 job/giây còn consumer chỉ ACK 100 job/giây, prefetch=10 **không làm publisher tự chậm lại đúng 100 job/giây**. Queue có thể tích lũy backlog ~900 job/giây (bỏ qua các biến số khác). Phải có admission control/rate limiting, capacity planning và cơ chế backpressure ở nguồn.

### 8.2. Khi broker bị memory/disk alarm

Các resource alarms và flow control của RabbitMQ có thể ảnh hưởng publisher, không đồng nghĩa với “prefetch consumer đã đầy”. Khi publisher bị blocked, ứng dụng phải xử lý việc gửi chậm/timeout có kiểm soát; **không tăng prefetch** để cố sửa một disk alarm.

### 8.3. Queue limits không phải lời giải vô hại

`max-length`, TTL và overflow policy có thể giới hạn backlog nhưng tùy lựa chọn có thể làm message bị drop/dead-letter/reject publish. Với hóa đơn/thanh toán cần bảo đảm dữ liệu, không chỉ đặt queue max length rồi coi tất cả job vẫn sẽ được xử lý.

Khi cần bảo toàn công việc, phối hợp publisher confirms + xử lý returns, queue durable/persistent hoặc quorum phù hợp, consumer manual ACK, retry/DLQ và idempotency.

## 9. Lab Java Client — tạo nhiều message cho một queue

Ví dụ sử dụng **Java 17+** và dependency `com.rabbitmq:amqp-client`; mặc định kết nối:

- RabbitMQ AMQP 0-9-1 tại `localhost:5672`.
- Vhost `rabbitmq_lab`, user `lab_student` có quyền tương ứng trên các tài nguyên bắt đầu bằng `lab.`.
- Biến môi trường `RABBITMQ_PASSWORD` giữ mật khẩu.
- Named direct exchange `lab.flow.commands`, queue durable `lab.flow.jobs`, binding key `thumbnail.create`.

Chỉ chạy trên **vhost lab cô lập**. Không xóa, purge hoặc đổi các queue production chỉ để tạo kết quả thống kê dễ nhìn.

### 9.1. Publisher tạo tám công việc thử

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;

public class FlowControlLabPublisher {
    private static final String EXCHANGE = "lab.flow.commands";
    private static final String QUEUE = "lab.flow.jobs";
    private static final String KEY = "thumbnail.create";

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
            channel.queueDeclare(QUEUE, true, false, false, null);
            channel.queueBind(QUEUE, EXCHANGE, KEY);

            AtomicInteger returns = new AtomicInteger();
            channel.addReturnListener(
                    (replyCode, replyText, exchange, routingKey,
                     properties, body) -> {
                        returns.incrementAndGet();
                        System.err.printf(
                                "Unroutable exchange=%s key=%s reason=%s%n",
                                exchange, routingKey, replyText);
                    });

            channel.confirmSelect();

            for (int i = 1; i <= 8; i++) {
                String eventId = "flow-%03d".formatted(i);
                String json = (
                        "{\"eventId\":\"%s\","
                        + "\"taskId\":\"thumbnail-%03d\","
                        + "\"schemaVersion\":1}"
                ).formatted(eventId, i);

                AMQP.BasicProperties properties =
                        new AMQP.BasicProperties.Builder()
                                .messageId(eventId)
                                .contentType("application/json")
                                .contentEncoding("utf-8")
                                .deliveryMode(2)
                                .build();

                channel.basicPublish(
                        EXCHANGE, KEY, true, properties,
                        json.getBytes(StandardCharsets.UTF_8));
            }

            channel.waitForConfirmsOrDie(10_000);
            System.out.printf(
                    "Broker confirmed batch; returned=%d%n",
                    returns.get());
        }
    }
}
```

**Chú ý hai cơ chế riêng:** publisher confirms phản ánh broker đã xử lý publish theo điều kiện tương ứng, còn `mandatory`/return giúp phát hiện message không route được. Nếu mất confirm do connection lỗi, những event có thể đã được broker nhận; production cần outbox/retry và consumer idempotent.

Publisher không thiết lập `basicQos` để giới hạn tốc độ gửi: **consumer prefetch không áp dụng cho publisher**. Khi throughput cao, publisher cần bounded outstanding confirms, rate limiting và theo dõi flow control riêng.

### 9.2. Trước khi chạy consumer

Chạy publisher một lần, khi chưa có consumer, có thể quan sát queue có **8 message ready**. Nếu queue đã tồn tại với dữ liệu cũ hoặc một consumer khác đang chạy, kết quả thực tế khác; bài lab không tự purge.

Ví dụ quan sát:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name messages_ready messages_unacknowledged consumers
```

Với một queue `lab.flow.jobs` sạch và chưa có consumer:

```text
name               messages_ready   messages_unacknowledged   consumers
lab.flow.jobs      8                0                         0
```

Đây là giá trị **minh họa mong đợi**, không phải output đã được xác nhận từ môi trường hiện tại.

## 10. Java Client — consumer `prefetch=2` và manual ACK

Consumer sau nhận message với `basic.consume`, mô phỏng xử lý mất khoảng 1,5 giây và **ACK từng delivery trên channel đã nhận**.

### 10.1. Chương trình consumer

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class FlowControlLabConsumer {
    private static final String QUEUE = "lab.flow.jobs";

    public static void main(String[] args) throws Exception {
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_PASSWORD");
        }

        int prefetch = Integer.parseInt(
                System.getenv().getOrDefault("RABBITMQ_PREFETCH", "2"));
        if (prefetch < 1 || prefetch > 100) {
            throw new IllegalArgumentException(
                    "Prefetch lab must be in range 1..100");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("rabbitmq_lab");
        factory.setUsername("lab_student");
        factory.setPassword(password);
        factory.setRequestedHeartbeat(20);

        CountDownLatch completed = new CountDownLatch(8);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // Queue đã được Publisher hoặc hạ tầng lab tạo trước.
            // Consumer chỉ cần quyền read nếu không declare topology.
            channel.basicQos(prefetch);

            DeliverCallback onDelivery = (consumerTag, delivery) -> {
                long tag = delivery.getEnvelope().getDeliveryTag();
                String message = new String(
                        delivery.getBody(), StandardCharsets.UTF_8);

                System.out.printf(
                        "RECEIVED tag=%d redelivered=%s payload=%s%n",
                        tag, delivery.getEnvelope().isRedeliver(), message);

                try {
                    // Chỉ minh họa thời gian công việc, không ghi DB.
                    Thread.sleep(1_500);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    // Không ACK công việc chưa hoàn tất.
                    // Khi connection đóng, broker có thể redeliver.
                    return;
                }

                // ACK sau khi hoàn tất phần mô phỏng công việc.
                // Không dùng multiple=true khi chưa chắc các job trước xong.
                channel.basicAck(tag, false);
                completed.countDown();
                System.out.printf("ACK tag=%d%n", tag);
            };

            String consumerTag = channel.basicConsume(
                    QUEUE, false, onDelivery,
                    tag -> System.err.println(
                            "Broker cancelled consumer: " + tag));

            System.out.println(
                    "Subscribed prefetch=" + prefetch
                    + " consumerTag=" + consumerTag);

            // Demo nhận 8 job hoặc kết thúc theo timeout.
            boolean allDone = completed.await(40, TimeUnit.SECONDS);
            System.out.println("Completed lab jobs: " + allDone);

            if (channel.isOpen()) {
                channel.basicCancel(consumerTag);
            }
        }
    }
}
```

**Đọc đúng ví dụ:**

1. `channel.basicQos(prefetch)` được gọi **trước** `basicConsume` để gán hạn mức cho consumer mới.
2. `basicConsume(...,false,...)` bật manual ACK; delivery đến trong callback, không phải vòng lặp `basicGet`.
3. Với `prefetch=2`, broker có thể giao hai message đầu cho consumer trước khi callback xử lý/ACK.
4. Callback mô phỏng xử lý tuần tự, nên `prefetch=10` **không tự làm mã này xử lý 10 job song song**.
5. Khi ACK một delivery, RabbitMQ có thể giao message tiếp theo để duy trì cửa sổ.
6. `CountDownLatch(8)` dùng **chỉ cho lab có đúng tám job và không consumer khác**. Worker production cần lifecycle dài hạn, shutdown an toàn và không kết thúc vì một timeout 40 giây.

**Giới hạn:** code chỉ in payload và ngủ, không kiểm tra JSON schema hay commit database; ACK ở đây biểu thị **hoàn tất mô phỏng**, không phải hoàn tất một công việc thumbnail thật. Trước production phải bổ sung validation, transaction, idempotency, retry/DLQ và error monitoring.

### 10.2. Dự đoán khi queue sạch và prefetch=2

Ngay sau khi broker gửi những delivery đầu:

```text
Ready trong queue      ≈ 6
Unacked trên queue     ≈ 2
Consumer subscriptions = 1
```

Sau callback ACK một job, broker có thể giao tiếp job tiếp theo:

```text
Ready                   ≈ 5
Unacked                 ≈ 2
ACK completed           = 1
```

Các giá trị là **mẫu trạng thái có thể quan sát**, không phải số bất biến; việc callback dispatch, ACK, network và Management UI cập nhật có độ trễ. Khi tám job đều được ACK và không có message cũ, queue có thể về `ready=0`, `unacked=0`.

### 10.3. Tại sao prefetch=10 không giúp chương trình trên nhanh gấp năm lần?

Trong ví dụ, callback chủ yếu thực hiện:

```java
Thread.sleep(1_500);
channel.basicAck(tag, false);
```

Chỉ có một callback đang thực sự xử lý nghiệp vụ tuần tự trên một consumer. Prefetch lớn hơn có thể làm nhiều delivery chờ trước ở client, nhưng **tổng thời gian xử lý gần như không giảm**. Nếu muốn nhiều job song song, phải điều chỉnh **số consumer** hoặc kiến trúc worker pool cùng concurrency/ACK control.

### 10.4. Dừng consumer trước ACK

Trong môi trường lab riêng, thay thời gian chờ/logic sao cho client đóng channel **khi còn delivery unacked**; khi consumer khác được đăng ký, message có thể redeliver. Lúc đó:

- `redeliver=true` có thể xuất hiện; không dùng nó làm bộ đếm retry duy nhất.
- Delivery tag **không nhất thiết giống lần giao trước**.
- Consumer phải xử lý idempotent vì tác dụng phụ có thể đã xảy ra trước lúc ACK bị mất.

Không cố ý kill broker, xóa queue production hoặc tạo retry loop nóng để thử nghiệm.

### 10.5. Kiểm tra consumer và channel

```powershell
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name consumers messages_ready messages_unacknowledged
docker exec rabbitmq-lab rabbitmqctl list_consumers -p rabbitmq_lab
docker exec rabbitmq-lab rabbitmqctl list_channels connection number consumer_count messages_unacknowledged prefetch_count
```

Phải đọc các con số cùng **số consumer**, giá trị prefetch thực tế, thời gian xử lý và thời điểm đo. Không sử dụng queue depth để đánh giá tính chính xác nghiệp vụ khi consumer có thể ACK nhanh.

## 11. Spring AMQP — cấu hình prefetch và concurrency

Spring Boot với `spring-boot-starter-amqp` dùng listener container để quản lý consumer. Cấu hình phổ biến cho **SimpleMessageListenerContainer**:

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

**Hiểu đúng các tham số:**

- `acknowledge-mode: manual`: ứng dụng/handler quyết định thời điểm `basicAck` hoặc `basicNack`.
- `prefetch: 8`: mỗi consumer thường được RabbitMQ giao tối đa 8 delivery outstanding.
- `concurrency: 2` và `max-concurrency: 4`: container có thể có 2–4 consumer để xử lý queue theo cơ chế điều chỉnh concurrency.
- Khi có hai consumer active, cửa sổ unacked tối đa xấp xỉ `2×8=16`; khi lên bốn consumer, tối đa xấp xỉ `4×8=32`, **không phải 32 thread database đang thực thi**.

**Quan trọng:** `acknowledge-mode: auto` trong Spring là **container ACK sau khi listener thành công theo policy**, không phải AMQP `autoAck=true`. `acknowledge-mode: none` tương ứng AMQP no-ack; prefetch không còn tạo hàng rào unacked manual tương tự.

### 11.1. Phân biệt hai loại Spring listener container

| Loại container | Cách cấu hình concurrency | Điều cần lưu ý |
|---|---|---|
| `SimpleMessageListenerContainer` | `concurrentConsumers`, `maxConcurrentConsumers`; Boot `listener.simple.*` | Concurrency có thể co giãn trong giới hạn |
| `DirectMessageListenerContainer` | `consumersPerQueue`; Boot `listener.direct.*` | Không áp dụng máy móc thuộc tính của simple container |

Factory `@RabbitListener(containerFactory="...")` có thể **ghi đè cách lựa chọn container/cấu hình thực tế**. Khi thay đổi prefetch, hãy xác minh container factory đang sử dụng thay vì chỉ sửa YAML rồi cho rằng tất cả listener đều đổi.

### 11.2. Tạo topology Spring riêng để không xung đột lab Java

Ví dụ này dùng **queue Spring khác**: `lab.flow.spring.jobs`. Không khai báo lại queue `lab.flow.jobs` của Java lab với optional arguments khác, vì RabbitMQ có thể trả `PRECONDITION_FAILED` do queue đã tồn tại nhưng khai báo không tương đương.

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class SpringFlowTopology {
    @Bean
    Declarables declarations() {
        DirectExchange commands =
                new DirectExchange("lab.flow.spring.commands", true, false);
        DirectExchange dlx =
                new DirectExchange("lab.flow.spring.dlx", true, false);

        Queue jobs = QueueBuilder.durable("lab.flow.spring.jobs")
                .deadLetterExchange("lab.flow.spring.dlx")
                .deadLetterRoutingKey("failed")
                .build();
        Queue failed = QueueBuilder.durable("lab.flow.spring.failed").build();

        return new Declarables(
                commands, dlx, jobs, failed,
                BindingBuilder.bind(jobs)
                        .to(commands).with("thumbnail.create"),
                BindingBuilder.bind(failed)
                        .to(dlx).with("failed")
        );
    }
}
```

Ở môi trường thực, quản lý DLX qua **RabbitMQ policy** thường dễ thay đổi hơn hardcode x-arguments của queue; không sửa optional arguments của queue đã tồn tại mà không có kế hoạch migration. Việc reject/nack với `requeue=false` chỉ có nhánh parking khi DLX, queue nhận, binding và quyền đã được thiết lập phù hợp.

### 11.3. Container factory tường minh cho một consumer group

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class FlowConsumerFactory {
    @Bean
    SimpleRabbitListenerContainerFactory flowManualFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(8);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        return factory;
    }
}
```

Khi `@RabbitListener` dùng `flowManualFactory`, những giá trị trên là nguồn cấu hình trực tiếp của factory đó. Nếu muốn đổi từ 8 lên 16, sửa chính factory hoặc thống nhất cách dùng auto-configuration; **không trộn hai nơi cấu hình đối nghịch**.

### 11.4. Cơ sở dữ liệu cho xử lý idempotent

Để một message được giao lại không tạo ra hai kết quả:

```sql
CREATE TABLE processed_events (
    consumer_group VARCHAR(80) NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_group, event_id)
);

CREATE TABLE generated_thumbnails (
    thumbnail_id BIGSERIAL PRIMARY KEY,
    task_id VARCHAR(120) NOT NULL UNIQUE
);
```

Mô hình Java record và service:

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record ThumbnailJob(String eventId, String taskId) {}

@Service
class ThumbnailJobService {
    private final JdbcTemplate jdbc;

    ThumbnailJobService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void process(ThumbnailJob job) {
        int firstTime = jdbc.update(
                """
                INSERT INTO processed_events (consumer_group, event_id)
                VALUES (?, ?)
                ON CONFLICT (consumer_group, event_id) DO NOTHING
                """,
                "thumbnail", job.eventId());

        if (firstTime == 0) {
            return; // Redelivery/publisher duplicate đã xử lý.
        }
        jdbc.update(
                "INSERT INTO generated_thumbnails (task_id) VALUES (?)",
                job.taskId());
        // Nếu lỗi, @Transactional rollback cả processed_event.
    }
}
```

Mẫu chỉ đại diện cho **tác dụng phụ nằm trong database**, chưa thực sự chuyển ảnh. Nếu thumbnail được tải lên object storage hoặc gửi tới API ngoài, cần **idempotency key/outbox/đối soát** để quản lý tác dụng phụ ngoài transaction.

### 11.5. Listener MANUAL: ACK sau commit, lỗi đi nhánh có kiểm soát

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.dao.DataAccessException;
import org.springframework.stereotype.Component;

class InvalidFlowJob extends RuntimeException {
    InvalidFlowJob(String message) { super(message); }
    InvalidFlowJob(String message, Throwable cause) {
        super(message, cause);
    }
}

@Component
class ThumbnailFlowListener {
    private final ObjectMapper mapper;
    private final ThumbnailJobService service;

    ThumbnailFlowListener(ObjectMapper mapper, ThumbnailJobService service) {
        this.mapper = mapper;
        this.service = service;
    }

    @RabbitListener(
            queues = "lab.flow.spring.jobs",
            containerFactory = "flowManualFactory")
    public void consume(Message message, Channel channel) throws Exception {
        long tag = message.getMessageProperties().getDeliveryTag();
        ThumbnailJob job;

        try {
            job = validate(message);
        } catch (InvalidFlowJob invalid) {
            // Không requeue nóng lỗi cố định.
            // Topology demo đã có DLX → parking queue.
            channel.basicReject(tag, false);
            return;
        }

        try {
            // Transaction ở bean khác; chỉ return sau commit/rollback.
            service.process(job);
        } catch (DataAccessException dbError) {
            // Demo: park lỗi DB để điều tra/replay, tránh requeue nóng.
            // Production: phân loại transient/permanent và retry có delay.
            channel.basicReject(tag, false);
            return;
        }

        // Khi commit đã thành công hoặc duplicate được nhận diện:
        channel.basicAck(tag, false);
    }

    private ThumbnailJob validate(Message message) {
        var properties = message.getMessageProperties();
        if (!"application/json".equals(properties.getContentType())) {
            throw new InvalidFlowJob("Unsupported contentType");
        }
        byte[] body = message.getBody();
        if (body.length == 0 || body.length > 64 * 1024) {
            throw new InvalidFlowJob("Invalid body size");
        }

        JsonNode json;
        try {
            json = mapper.readTree(body);
        } catch (JsonProcessingException ex) {
            throw new InvalidFlowJob("Malformed JSON", ex);
        }

        if (json == null || !json.isObject()
                || !json.path("eventId").isTextual()
                || json.path("eventId").asText().isBlank()
                || !json.path("taskId").isTextual()
                || json.path("taskId").asText().isBlank()
                || !json.path("schemaVersion").isIntegralNumber()
                || !json.path("schemaVersion").canConvertToInt()
                || json.path("schemaVersion").intValue() != 1) {
            throw new InvalidFlowJob("Invalid job schema");
        }
        return new ThumbnailJob(
                json.path("eventId").asText(),
                json.path("taskId").asText());
    }
}
```

Đây là ví dụ có **manual ACK** và nhánh parking với DLX; chưa phải retry scheduler. Khi DB lỗi, dữ liệu được đưa sang `lab.flow.spring.failed` **nếu DLX thực sự route thành công**. Người vận hành/worker replay phải xử lý có kiểm soát; dead-lettering không tự bảo đảm cuối cùng mọi job đã hoàn tất.

**Giới hạn về acknowledgement:** nếu thao tác `basicAck` chính nó bị lỗi sau khi DB commit, **không được catch rồi reject lại cùng delivery**. Broker có thể redeliver do chưa nhận ACK; bảng processed-events sẽ giúp lần xử lý sau không tạo bản ghi trùng.

### 11.6. Đo cửa sổ khi Spring tăng số consumer

Với `prefetch=8`:

```text
2 consumer đang active → tối đa khoảng 16 unacked
3 consumer đang active → tối đa khoảng 24 unacked
4 consumer đang active → tối đa khoảng 32 unacked
```

Đây là trần delivery outstanding **của nhóm consumer trên queue đó**, không bảo đảm đủ 32 CPU thread xử lý. Spring container, database pool và tài nguyên thực tế mới quyết định throughput.

## 12. Giám sát prefetch, unacked và độ trễ xử lý

Một biểu đồ unacked duy nhất không đủ để biết hệ thống khỏe. Cần đặt các metric theo cùng thời gian và cùng **consumer group/queue**.

### 12.1. Nhóm chỉ số RabbitMQ

| Chỉ số | Cách đọc | Khi bất thường |
|---|---|---|
| `messages_ready` | Message còn chờ giao | Nếu tăng liên tục, tốc độ nhận/ACK đang thấp hơn tốc độ enqueue |
| `messages_unacknowledged` | Delivery đang chờ ACK | Nếu đạt trần `C×P` và đứng lâu, kiểm tra worker/DB bị kẹt |
| `messages` tổng | Ready + unacked trên queue | Giúp nhìn backlog hiện có, không thay lượng message từng publish |
| Consumer count | Số subscription đang đọc queue | Nếu giảm về 0, cần kiểm tra deploy, permissions, connection |
| Delivery rate | Broker đang giao bao nhiêu message/giây | Nếu thấp dù ready cao, kiểm tra prefetch/consumer |
| Ack rate | Consumer xác nhận bao nhiêu delivery/giây | Nếu thấp hơn publish rate liên tục, backlog có thể tăng |
| Redelivery rate | Message được giao lại | Nếu tăng, kiểm tra crash, nack loop, ACK timeout |
| Publish/confirm rate | Đầu vào broker và kết quả xác nhận | So sánh với tốc độ tiêu thụ thực tế |
| Queue type/replica health | Classic/quorum cùng trạng thái cluster | Nếu node/quorum lỗi, throughput và latency có thể biến động |

### 12.2. Nhóm chỉ số ứng dụng

- **Thời gian delivery→ACK** p50/p95/p99, không chỉ thời gian parse JSON.
- Thời gian chờ **DB connection**, transaction latency, lock contention, HTTP/API latency.
- Số tác vụ **đang chạy thật sự**, số tác vụ chờ trong executor nội bộ, queue depth của thread pool.
- Tỷ lệ validation failures, duplicates, retries, DLQ và xử lý thành công theo `eventId`.
- CPU, heap, GC pause, network throughput, số channel và connection churn.
- Thời gian từ **publish → hoàn tất nghiệp vụ**, là latency mà người dùng/hệ thống downstream quan tâm.

Nếu `unacked=100` nhưng chỉ có hai thread nghiệp vụ đang chạy và 98 task nằm chờ executor nội bộ, tăng prefetch lên 1.000 sẽ làm tình hình xấu đi.

### 12.3. Lệnh kiểm tra tại broker lab

Giả sử container RabbitMQ lab tên `rabbitmq-lab` và vhost `rabbitmq_lab`:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name type consumers messages_ready messages_unacknowledged
docker exec rabbitmq-lab rabbitmqctl list_consumers -p rabbitmq_lab
docker exec rabbitmq-lab rabbitmqctl list_channels connection number consumer_count messages_unacknowledged prefetch_count
```

Những lệnh này cần quyền truy cập quản trị trên lab, không nhất thiết là quyền của tài khoản consumer. Có thể dùng RabbitMQ Management UI/API hoặc Prometheus plugin để quan sát theo thời gian. Không cấp quyền quản trị toàn broker cho service chỉ vì cần giám sát.

**Lưu ý:** output `list_channels` thường là thống kê cấp channel; nếu có nhiều consumer trên cùng channel, không thể suy luận chính xác từng prefetch consumer chỉ từ một số aggregate. `list_consumers` hoặc số liệu Management API tương ứng có thể giúp quan sát subscription/QoS, tùy phiên bản.

### 12.4. Log có cấu trúc

```json
{
  "service": "thumbnail-worker",
  "queue": "lab.flow.jobs",
  "eventId": "flow-001",
  "consumer": "thumbnail-worker-01",
  "deliveryTag": 12,
  "prefetch": 8,
  "processingMs": 1450,
  "ackOutcome": "ACK"
}
```

`deliveryTag` chỉ có phạm vi **channel**, không dùng làm ID sự kiện xuyên service/reconnect. Với payload có dữ liệu nhạy cảm, không log body vô điều kiện; ưu tiên event ID, correlation ID, loại lỗi và latency.

## 13. Quy trình điều chỉnh prefetch dựa trên số liệu

Thực hiện trong môi trường gần production về tải và dữ liệu:

### Bước 1 — Xác lập baseline

Ghi lại:

```text
Consumer count             = 2
Prefetch mỗi consumer      = 1
Average processing latency = 180 ms
Ack rate                   = 9 job/s
Queue ready backlog        = 1.200 jobs
DB pool                    = 8 connections
```

Các số này **chỉ là dữ liệu giả định** cho bài tập. Nếu tồn tại bottleneck CPU/DB, tăng prefetch sẽ không tự cải thiện ack rate.

### Bước 2 — Tăng một yếu tố mỗi lần

Ví dụ giữ consumer count=2 và đổi prefetch theo các mức `1 → 5 → 10 → 20`. Với mỗi mức, đo trong cùng một tải:

- Ack rate và thời gian publish→xử lý xong.
- p95/p99 delivery→ACK và DB transaction.
- Unacked peak, ready backlog, CPU/RAM và GC.
- Redelivery sau khi tắt một worker thử nghiệm trong lab.

Sau đó giữ prefetch phù hợp, thử tăng consumer count nếu DB/CPU còn năng lực. Tránh tăng đồng thời cả prefetch, consumer count, DB pool và batch size: rất khó xác định thay đổi nào gây cải thiện hoặc hồi quy.

### Bước 3 — Đặt giới hạn an toàn

Ví dụ:

```text
DB pool                  = 12 connections
Các tác vụ đồng thời khác = 4 connections
Số transaction nền tối đa = 8 connections

Consumer concurrency được chọn sao cho
tổng transaction đồng thời không vượt ngân sách DB.
```

Trong trường hợp listener xử lý một transaction mỗi callback, tăng từ 4 lên 20 consumer có thể làm nghẽn DB pool nếu chỉ có tám connection dành cho nhóm này. Prefetch cũng phải tính đến **message đang chờ trong heap/executor**, không chỉ số DB transaction đang chạy.

### Bước 4 — Thử tình huống lỗi

Không chỉ benchmark khi mọi thứ khỏe:

1. Thử DB chậm hoặc giới hạn connection pool.
2. Quan sát unacked đạt trần và ready tăng.
3. Thử một consumer bị hủy/kết nối ngắt trong **lab riêng**.
4. Kiểm tra redelivery/idempotency và thời gian phục hồi.
5. Đánh giá bộ nhớ khi payload lớn và prefetch cao.
6. Điều chỉnh retry/backoff và alert thresholds.

### Bước 5 — Triển khai từng phần và quan sát

Khi đổi prefetch trên môi trường vận hành, xác minh **consumer mới có cấu hình mới**. Nếu thay `basicQos` trên channel đã có consumer, semantics hiệu lực với consumer hiện tại có thể phụ thuộc broker/client/framework; với Spring, thay đổi cấu hình thường được kiểm soát qua lifecycle/restart container. Không giả định mọi delivery outstanding lập tức biến mất khi hạ prefetch.

Sau rollout, theo dõi confirm rate của publisher, ack rate của consumer, backlog, memory, retry và trải nghiệm nghiệp vụ.

## 14. Các trường hợp hiểu sai phổ biến

| Phát biểu | Đúng/Sai | Giải thích |
|---|---|---|
| “`prefetch=10` nghĩa là queue chỉ chứa 10 message.” | **Sai** | Ready backlog có thể lớn hơn nhiều |
| “`basicQos(0)` nghĩa là ngừng đẩy.” | **Sai** | Giá trị 0 là không giới hạn prefetch count |
| “Hai consumer `prefetch=5` chia chung 5 message trên channel.” | **Thường sai** | RabbitMQ per-consumer mặc định cho phép mỗi consumer tới 5 |
| “`global=true` nên là lựa chọn mặc định của hệ mới.” | **Sai** | Deprecated và vô hiệu hóa mặc định từ RabbitMQ 4.3 |
| “Prefetch=50 luôn nhanh gấp 50 lần prefetch=1.” | **Sai** | Tốc độ phụ thuộc worker/concurrency/DB/network |
| “Prefetch cao làm broker không mất message.” | **Sai** | Độ tin cậy cần ACK, persistence, idempotency, retry |
| “Manual ACK xong là slot unacked có thể được giải phóng.” | **Đúng** | Broker có thể giao thêm khi credit còn |
| “`basicNack(...,true)` luôn đợi vài giây rồi giao lại.” | **Sai** | Requeue có thể được giao lại ngay |
| “Unacked cao chứng minh mọi job đã commit DB.” | **Sai** | Chúng mới chỉ được giao, chưa được ACK |
| “`basicAck(tag,true)` chỉ ACK consumer hiện tại.” | **Sai** | ACK multiple theo phạm vi channel |
| “Spring AUTO giống AMQP no-ack.” | **Sai** | Spring container thường ACK sau listener thành công |
| “Tăng prefetch có thể sửa RabbitMQ disk alarm.” | **Sai** | Resource alarm thuộc lớp backpressure khác |
| “Thêm consumer vào cùng queue làm mọi consumer nhận cùng event.” | **Sai** | Các consumer cạnh tranh, không fanout |
| “Prefetch thấp có thể cải thiện fairness khi job chậm không đồng đều.” | **Đúng** | Giảm số job bị một consumer chậm giữ in-flight |
| “Prefetch là một phần thiết kế backpressure end-to-end.” | **Đúng** | Nhưng chỉ điều tiết cửa sổ broker→consumer |

## 15. Ma trận kiểm thử

| ID | Kịch bản | Kết quả kỳ vọng |
|---|---|---|
| T1 | Một consumer, prefetch=1, manual ACK, queue có 10 message | Khoảng một delivery unacked tối đa; ACK xong có thể nhận tiếp |
| T2 | Một consumer, prefetch=3, giữ không ACK | Broker có thể giao ba delivery rồi tạm ngừng khi đầy credit |
| T3 | Prefetch=3, ACK một delivery | Unacked giảm; broker có thể giao thêm một message |
| T4 | Prefetch=3, NACK một delivery với requeue=true | Slot hiện tại giải phóng, message có thể redeliver sớm |
| T5 | Prefetch=3, reject requeue=false có DLX đúng | Message được chuyển dead-letter theo cấu hình, không requeue nóng |
| T6 | Không có DLX, reject requeue=false | Message có thể bị loại; cần ghi nhận rủi ro dữ liệu |
| T7 | Hai consumer cùng channel, prefetch=5, global=false | Mỗi consumer có giới hạn 5; tổng có thể tới khoảng 10 |
| T8 | RabbitMQ 4.3 mặc định, ứng dụng yêu cầu global=true | Cấu hình global QoS cũ không được hỗ trợ mặc định; dùng per-consumer |
| T9 | Prefetch=0 và manual ACK | Không có giới hạn count từ prefetch; cần kiểm soát memory |
| T10 | AMQP autoAck=true | Không có cửa sổ outstanding manual ACK giống no-ack=false |
| T11 | Một consumer tuần tự, tăng prefetch 1→50 | Throughput không nhất thiết tăng tương ứng |
| T12 | Hai consumer cùng queue, một xử lý chậm | Consumer chậm có thể giữ message đến hạn mức, consumer nhanh tiếp tục nhận khi có credit |
| T13 | DB commit, mất kết nối trước ACK | Message có thể redeliver, idempotency ngăn xử lý trùng |
| T14 | Consumer không ACK lâu hơn timeout cấu hình | Broker có thể đóng channel, requeue/redeliver outstanding |
| T15 | ACK sai channel hoặc double ACK | Có thể `PRECONDITION_FAILED`, kiểm tra delivery tag scope |
| T16 | Spring manual factory: prefetch=8, concurrency 2→4 | Trần outstanding tăng khoảng 16→32 nếu đủ consumer/message |
| T17 | Spring `AUTO` listener thành công | Container ACK theo policy, không phải AMQP no-ack |
| T18 | Publisher tạo backlog nhanh hơn ack rate | Ready có thể tăng dù consumer prefetch không đổi |
| T19 | Broker disk/memory alarm | Cần xử lý publisher backpressure; prefetch không tự khắc phục alarm |
| T20 | Message qua stream protocol thay vì AMQP work queue | Phải dùng cơ chế credit/offset/retention tương ứng, không suy từ `basic.qos` của AMQP 0-9-1 |

**Ghi chú:** đừng kiểm thử T13–T15 trên queue chứa đơn hàng, thanh toán hoặc message không thể tái tạo. Dùng queue riêng trong vhost lab và event ID giả lập.

## 16. Bài tập thực hành có hướng dẫn

### Bài 1 — Xác định cửa sổ outstanding

RabbitMQ có một queue chứa 100 message. Có ba consumer khác nhau, mỗi consumer manual ACK và prefetch=4.

**Câu hỏi:** nếu cả ba consumer đều sẵn sàng, tối đa khoảng bao nhiêu message có thể unacked? Khi chưa có ACK, khoảng bao nhiêu message vẫn ready?

**Đáp án:** khoảng `3×4=12` delivery unacked và `100−12=88` message ready, nếu không có consumer/flow control khác, không có message được thêm/xóa và tất cả các slot đã được sử dụng. Những con số thay đổi khi ACK/NACK diễn ra.

### Bài 2 — Window dịch chuyển thế nào?

Một consumer có prefetch=3, đang giữ delivery tag `11,12,13` unacked. Queue vẫn có 50 message ready.

**Yêu cầu:** mô tả trạng thái khi consumer gọi:

```java
channel.basicAck(12, false);
```

**Đáp án:** tag 12 không còn outstanding; consumer còn tag 11 và 13. Broker có thể đẩy một message mới với tag tiếp theo, ví dụ 14, để unacked trở lại 3. `messages_ready` có thể giảm một sau lần giao mới, không phải do ACK đơn thuần.

### Bài 3 — Vì sao consumer xử lý chậm làm queue tăng?

Publisher tạo 250 job/giây. Tám consumer có thể hoàn tất tổng 180 job/giây khi hệ thống ổn định. Chưa có cơ chế rate limiting phía publisher.

**Yêu cầu:** giải thích tại sao đổi prefetch từ 10 lên 100 không nhất thiết loại bỏ backlog.

**Đáp án:** bottleneck là tốc độ nghiệp vụ ở mức 180 job/giây trong khi nguồn tạo 250. Ready có thể tăng khoảng 70 job/giây (bỏ qua các biến số khác). Prefetch cao hơn chỉ tăng in-flight nếu không làm tăng tốc thực thi; cần tăng năng lực xử lý hoặc điều tiết nguồn, cân nhắc tài nguyên DB/CPU và giới hạn backlog.

### Bài 4 — Chọn prefetch cho tác vụ dài/ngắn

Hai loại job:

- A: tạo thumbnail CPU-bound, 4 lõi CPU, mỗi job tốn đáng kể CPU.
- B: gọi API bên ngoài có 100–300 ms chờ I/O, được phép 20 request đồng thời.

**Câu hỏi:** tại sao không nhất thiết chọn cùng prefetch=100?

**Gợi ý:** với A, số worker hữu dụng có thể bị giới hạn gần năng lực CPU, prefetch cao có thể chỉ tích job trong heap. Với B, có thể dùng concurrency phù hợp rate limit API và prefetch vừa đủ che thời gian chờ. Cả hai cần đo p95 latency và memory.

### Bài 5 — Tìm lỗi từ metrics

Trong 10 phút:

```text
consumer_count = 1
prefetch       = 10
ready          = 900 và tăng
unacked        = 10 ổn định
ack_rate       = 0
CPU            = thấp
DB latency     = rất cao
```

**Đáp án:** consumer hết credit và không tiến do callback/transaction DB chậm hoặc bị kẹt. Điều tra DB pool/locks/timeouts, không chỉ tăng prefetch. Nếu delivery tồn tại lâu, có thể chạm consumer acknowledgement timeout và bị redeliver.

### Bài 6 — Bảo vệ ACK khi song song

Một channel giao tag 101, 102, 103. Worker 103 hoàn tất đầu tiên, worker 101 vẫn đang ghi dữ liệu.

**Câu hỏi:** có nên gọi `basicAck(103,true)` để trả nhanh 3 credit không?

**Đáp án:** Không. Lệnh ACK tích lũy có thể hoàn tất tag 101 và 102 trước khi nghiệp vụ commit. Nên ACK tag 103 với `multiple=false` rồi ACK từng delivery tương ứng khi hoàn tất, hoặc có coordinator được kiểm chứng.

### Bài 7 — Cấu hình Spring và dự đoán tổng unacked

`FlowConsumerFactory` có `prefetch=8` và `maxConcurrentConsumers=4`. Tại thời điểm đo có **ba consumer thực tế**.

**Câu hỏi:** dùng con số 4 hay 3 để ước lượng unacked hiện thời?

**Đáp án:** Dùng **3 đang hoạt động**, nên trần xấp xỉ `3×8=24` (nếu không bị hạn mức khác). MaxConcurrentConsumers=4 là khả năng mở rộng, không chứng minh lúc nào cũng đang có bốn subscription.

### Bài 8 — Retry nóng khi database lỗi

Một message bị lỗi không parse được, consumer gọi `basicNack(tag,false,true)` liên tục. Ready và unacked thay đổi rất nhanh nhưng ack rate gần bằng 0.

**Yêu cầu:** thiết kế lại vòng xử lý.

**Gợi ý:** validation lỗi cố định nên có parking/DLQ và alert; lỗi tạm thời dùng retry có backoff, giới hạn số lần và đảm bảo publisher confirms nếu republish. Prefetch không phải cơ chế sửa schema.

### Bài 9 — Kiểm thử hai loại channel QoS

Bạn thấy mã cũ:

```java
channel.basicQos(10, false);
channel.basicQos(20, true);
```

**Yêu cầu:** xác định rủi ro khi triển khai trên RabbitMQ 4.3+ mặc định.

**Đáp án:** `global=true` là tính năng global QoS đã deprecated và vô hiệu hóa mặc định từ RabbitMQ 4.3. Phải kiểm tra broker thực tế và chuyển thiết kế sang **per-consumer prefetch**; không giả định đoạn mã hoạt động trên mọi phiên bản. Xem tài liệu RabbitMQ Consumer Prefetch.

## 17. Câu hỏi ôn tập nhanh

**Câu 1.** Prefetch giới hạn số message đang nằm trong queue?

**Đáp án:** Không. Nó giới hạn số delivery **chưa ACK** được broker giao theo phạm vi QoS; queue có thể có nhiều message ready.

**Câu 2.** Với manual ACK, điều gì xảy ra khi đạt prefetch count?

**Đáp án:** RabbitMQ tạm ngừng push thêm cho consumer bị đầy credit cho đến khi có ACK/NACK hoặc trạng thái delivery thay đổi phù hợp.

**Câu 3.** `basicQos(0)` có nghĩa là prefetch 0, không nhận message?

**Đáp án:** Không. Giá trị 0 nghĩa không giới hạn theo prefetch count.

**Câu 4.** RabbitMQ thường áp dụng `basicQos(10)` theo consumer hay theo channel?

**Đáp án:** Với `global=false` mặc định, RabbitMQ thường áp dụng **riêng cho mỗi consumer**. Đây là khác biệt so với cách diễn giải channel của đặc tả AMQP 0-9-1.

**Câu 5.** Vì sao `basicAck(tag,false)` có thể giúp broker giao message tiếp theo?

**Đáp án:** Nó hoàn tất một delivery outstanding và giải phóng credit trong cửa sổ prefetch.

**Câu 6.** Tăng prefetch từ 1 lên 50 có làm một worker xử lý tuần tự thành 50 worker?

**Đáp án:** Không. Prefetch chỉ thay số delivery có thể giữ unacked; concurrency thực tế do kiến trúc worker/DB/CPU quyết định.

**Câu 7.** Nếu consumer tự ngắt kết nối khi giữ unacked, message có thể được giao lại không?

**Đáp án:** Có. Những delivery chưa ACK có thể requeue/redeliver, cần idempotency.

**Câu 8.** `messages_unacknowledged=20` có đồng nghĩa đã hoàn tất 20 công việc không?

**Đáp án:** Không. Chúng mới được giao, chưa được broker nhận ACK.

**Câu 9.** Spring `AcknowledgeMode.AUTO` có phải AMQP `autoAck=true`?

**Đáp án:** Không. Spring AUTO thường ACK sau listener thành công; AMQP no-ack không chờ kết quả listener.

**Câu 10.** Prefetch có tự làm publisher chậm khi queue tích backlog không?

**Đáp án:** Không. Cần producer rate limiting, bounded outstanding confirms và phản ứng với broker flow control/alarm.

**Câu 11.** `basicNack(tag,false,true)` có tự tạo retry delay không?

**Đáp án:** Không. Message có thể requeue/redeliver gần như ngay lập tức.

**Câu 12.** Có nên dùng `global=true` làm lựa chọn mặc định trên RabbitMQ 4.3+?

**Đáp án:** Không. Global/per-channel QoS đã deprecated và bị vô hiệu hóa mặc định từ 4.3; ưu tiên per-consumer QoS.

**Câu 13.** Nếu mỗi consumer có prefetch=5 và có 4 consumer active, trần unacked thường gần bao nhiêu?

**Đáp án:** Khoảng 20 delivery, nếu không có hạn mức khác và đủ message.

**Câu 14.** Vì sao prefetch lớn có thể làm sự cố recovery khó hơn?

**Đáp án:** Worker có thể giữ nhiều delivery unacked; khi chết, chúng có thể redeliver cùng lúc, tăng lượng công việc phải retry/dedupe.

## 18. Tài liệu tham khảo

Đối chiếu tính năng theo phiên bản RabbitMQ, Java Client và Spring AMQP thực tế:

- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): per-consumer QoS, `basic.qos`, `global`, default prefetch và giới hạn RabbitMQ 4.3.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): cửa sổ unacked, ACK/NACK, delivery tags và publisher confirms.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer registrations, acknowledgement timeout, prefetch và competing consumers.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue lifecycle, backlog, durability và số message.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, delivery limit và điều kiện vận hành.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): resource alarms và cơ chế chặn publisher.
- [RabbitMQ — Flow Control](https://www.rabbitmq.com/docs/flow-control): điều tiết publish và tốc độ xử lý trong broker.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `basicConsume`, `basicQos`, callbacks, recovery và channel safety.
- [Spring AMQP Reference — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html): simple/direct container và concurrency.
- [Spring AMQP Reference — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): prefetch, acknowledgement modes và runtime settings.

## 19. Tổng kết

**Prefetch là giới hạn cửa sổ delivery chưa được xác nhận**, không phải giới hạn độ dài queue hay số thread thực thi nghiệp vụ. Trong RabbitMQ, `basicQos(P)` với `global=false` thường đặt **P unacked cho mỗi consumer**; khi ACK/NACK giải phóng slot, broker có thể giao tiếp message. `basicQos(0)` là không giới hạn, còn `global=true` không nên dùng cho hệ mới và đã vô hiệu hóa mặc định từ RabbitMQ 4.3.

Để xây dựng hệ thống RabbitMQ ổn định với Java hoặc Spring AMQP, hãy chọn prefetch **cùng** số consumer, DB/API pool, thời gian xử lý, publisher rate limit và chính sách retry. Theo dõi `ready`, `unacked`, ack rate, redelivery, DLQ, memory/disk alarms và độ trễ nghiệp vụ; dùng **manual ACK sau commit**, idempotency và shutdown an toàn. Mục tiêu không phải “nhồi nhiều message in-flight nhất”, mà là giữ **throughput có ích, độ trễ kiểm soát được và khả năng phục hồi khi consumer hoặc broker gặp sự cố**.
