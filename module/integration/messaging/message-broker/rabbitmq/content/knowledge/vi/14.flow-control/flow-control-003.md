# Prefetch thấp, cao và ảnh hưởng tới độ trễ, thông lượng, bộ nhớ

Một hệ thống gửi email dùng RabbitMQ có hai consumer: **A** xử lý mỗi email mất khoảng 2 giây, **B** thường chỉ mất 100 ms. Khi cấu hình prefetch rất cao, A có thể được giao trước nhiều message rồi giữ chúng ở trạng thái **unacknowledged** dù B đã rảnh. Kết quả là một số email chờ rất lâu trong A, trong khi dashboard có thể báo queue gần hết **ready**. Tăng prefetch không làm CPU của A nhanh hơn; đôi khi còn làm phân phối công việc kém công bằng và tăng bộ nhớ dùng bởi consumer.

Ngược lại, nếu mỗi message xử lý trong vài mili giây nhưng độ trễ mạng lớn, đặt **prefetch=1** có thể khiến consumer phải đợi broker cấp message tiếp theo sau mỗi ACK, làm giảm thông lượng. Bài toán thật không phải chọn prefetch thấp hay cao theo cảm tính, mà là **cân bằng độ trễ, thông lượng, mức tiêu thụ bộ nhớ và khả năng phục hồi**.

Bài thuộc chương **Điều tiết tải** của module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**. Chúng ta tiếp tục xây dựng hệ thống nhắn tin bất đồng bộ với exchange, queue, binding, routing, Java và Spring AMQP; tập trung vào prefetch bên consumer, đồng thời kết nối với **consumer acknowledgement, publisher confirms, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích `basic.qos(prefetch_count)` giới hạn điều gì khi consumer sử dụng manual acknowledgement.
2. Phân biệt **prefetch thấp**, **prefetch cao**, **concurrency**, **queue backlog** và **publisher flow control**.
3. Phân tích ảnh hưởng của prefetch tới **throughput**, **queue waiting time**, **end-to-end latency**, **số delivery unacked**, bộ nhớ và công bằng giữa consumer.
4. Hiểu phạm vi **per-consumer** trong RabbitMQ và tùy chọn **global/channel-wide** khi dùng `basicQos`.
5. Thiết kế bài đo với `prefetch=1, 10, 50`, xử lý nhanh/chậm và nhiều consumer; không bịa số benchmark.
6. Cấu hình thực hành qua **RabbitMQ Java Client** và **Spring AMQP**.
7. Tuning prefetch có căn cứ bằng metrics, retry policy, idempotency và giới hạn tài nguyên.

## 2. Prefetch thực sự giới hạn điều gì?

Trong RabbitMQ với **AMQP 0-9-1**, khi consumer dùng **manual acknowledgement** (`autoAck=false`), prefetch count xác định số **delivery chưa được consumer ACK** mà broker được phép để đang chờ trên phạm vi áp dụng.

~~~mermaid
flowchart LR
    P["Publisher"] --> E{"Exchange"}
    E --> Q[("task.q<br/>Ready messages")]
    Q -->|"prefetch = 3"| C["Consumer A"]
    C --> U["Đang giữ tối đa 3 delivery<br/>chưa ACK"]
    C -.->|"basic.ack"| B["RabbitMQ broker"]
    B -.->|"Giải phóng quota<br/>cấp delivery tiếp theo"| Q
~~~

Ở mức trực giác:

- Broker giao message thứ nhất, thứ hai, thứ ba; tất cả chưa được ACK.
- Khi **đủ 3 delivery outstanding**, broker tạm dừng cấp thêm delivery cho consumer đó theo giới hạn liên quan.
- Khi broker nhận ACK hoặc NACK/reject hợp lệ, số outstanding giảm và có thể giao thêm.
- Các message còn lại ở queue có thể tiếp tục chờ, hoặc được giao cho **consumer khác** còn quota.

Prefetch là cơ chế **giới hạn số delivery in-flight**, không phải số CPU threads, kích thước batch do ứng dụng tự tạo, hay cam kết RabbitMQ sẽ chỉ dùng đúng một lượng RAM cố định.

### Ready và unacknowledged là hai trạng thái khác

| Trạng thái | Ý nghĩa | Prefetch tác động thế nào? |
| --- | --- | --- |
| **Ready** | Message ở queue còn chờ giao | Consumer hết quota có thể khiến ready tăng |
| **Unacknowledged** | Message đã giao nhưng broker chưa nhận ACK/NACK/reject để kết thúc trạng thái đang chờ | Prefetch giới hạn số outstanding theo phạm vi đã cấu hình |
| **Consumer xử lý xong trong DB** | Tác dụng nghiệp vụ hoàn tất | Broker chưa biết điều này tới khi ACK hợp lệ |
| **Acknowledged** | Broker đã xử lý ACK cho delivery | Quota in-flight được giải phóng |

**`messages_ready=0` không chứng minh mọi nghiệp vụ đã xong.** Có thể nhiều message đang được giữ tại consumer và chưa ACK; cần xem `messages_unacknowledged` cùng log thời gian xử lý.

## 3. Vì sao prefetch ảnh hưởng thông lượng?

Khi `prefetch=1`, một consumer chỉ được giữ một delivery chưa ACK tại một thời điểm. Sau khi xử lý, nó gửi ACK, broker nhận ACK rồi mới có thể giao thêm theo quota. Nếu mạng có độ trễ đáng kể, thời gian chờ vòng ACK → delivery tiếp theo có thể làm giảm tốc độ.

~~~mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Consumer (prefetch=1)
    B->>C: Delivery #1
    C->>C: Xử lý #1
    C->>B: basic.ack #1
    Note over B,C: Quota vừa được giải phóng
    B->>C: Delivery #2
    C->>C: Xử lý #2
    C->>B: basic.ack #2
~~~

Khi `prefetch=10`, broker có thể gửi trước nhiều delivery mà không phải chờ ACK của message đầu tiên. Điều này giúp **pipeline** hoạt động và che bớt một phần độ trễ mạng.

~~~mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Consumer (prefetch=3)
    B->>C: Delivery #1
    B->>C: Delivery #2
    B->>C: Delivery #3
    C->>C: Xử lý #1
    C->>B: basic.ack #1
    B->>C: Delivery #4 (có quota)
    C->>C: Xử lý #2
    C->>B: basic.ack #2
~~~

**Nhưng:** nếu callback chỉ có **một luồng xử lý tuần tự**, prefetch cao không tự biến nó thành mười tác vụ song song. Nó chủ yếu làm tăng số message được cấp trước; bottleneck CPU/DB vẫn còn.

## 4. Prefetch thấp: ưu điểm và đánh đổi

Các giá trị như `1` hoặc `2` hữu ích khi message xử lý lâu, tốn bộ nhớ, có side effect quan trọng hoặc cần phân phối công việc khá công bằng giữa các consumer.

### Ưu điểm

- **Ít delivery unacked** trên mỗi consumer, giảm lượng message bị giữ khi một instance chậm.
- **Phân phối lại công việc tốt hơn** khi có consumer nhanh và chậm cùng đọc một queue.
- **Giảm áp lực bộ nhớ** từ payload và trạng thái công việc đã nhận trước.
- Khi consumer chết, số delivery cần requeue/redeliver từ nó thường nhỏ hơn.
- Dễ diễn giải ack/nack và thứ tự xử lý hơn, đặc biệt `prefetch=1` với consumer đồng bộ.

### Đánh đổi

- Với message rất nhanh và mạng chậm, có thể **không tận dụng hết thông lượng** vì chờ vòng ACK → cấp message.
- Queue có thể có ready backlog dù CPU consumer còn khả năng làm việc.
- Số consumer ít và prefetch quá thấp có thể tạo bottleneck không cần thiết.

**Không nên mặc định prefetch=1 cho mọi dịch vụ.** Nó hợp lý cho workload rất nặng hoặc cần fairness, nhưng có thể kém hiệu quả cho hàng nghìn tác vụ nhỏ, nhanh.

## 5. Prefetch cao: ưu điểm và rủi ro

Các giá trị như `50`, `100` hoặc hơn có thể hữu ích khi consumer xử lý nhanh, hạ tầng mạng có latency và có đủ năng lực xử lý/bộ nhớ.

### Ưu điểm

- Cho phép broker **đẩy trước** nhiều delivery, giảm khoảng trống giữa các message.
- Hỗ trợ pipeline và worker pool khi ứng dụng thật sự có **xử lý đồng thời**.
- Có thể tăng throughput nếu giới hạn trước đó nằm ở số in-flight quá nhỏ.

### Rủi ro

- Consumer chậm có thể **giữ nhiều message**; consumer khác khó lấy lại chúng khi channel vẫn mở.
- **Queue waiting time có thể bị giấu:** ready giảm nhưng message chờ trong hàng đợi nội bộ của consumer.
- Tăng **unacknowledged**, bộ nhớ cho payload/trạng thái, áp lực GC hoặc thread pool queue.
- Nếu instance crash, nhiều delivery chưa ACK phải được giải quyết/requeue; tạo đợt redelivery lớn.
- Có thể làm **p95/p99 end-to-end latency** tệ hơn dù throughput tăng.
- Với message lớn, `prefetch × số consumer × kích thước message` có thể là một khoản RAM đáng kể trước overhead.

Không có một giá trị “cao” cố định cho mọi hệ thống. `prefetch=20` với message 1 KiB và xử lý 5 ms khác hoàn toàn `prefetch=20` với message 5 MiB và xử lý 30 giây.

## 6. Bảng so sánh: thấp, vừa và cao

| Khía cạnh | Prefetch thấp | Prefetch vừa | Prefetch cao |
| --- | --- | --- | --- |
| Pipeline qua mạng | Ít | Cân bằng | Tốt hơn khi còn bottleneck network |
| Throughput trong tác vụ nhanh | Có thể bị giới hạn | Thường cải thiện | Có thể tăng tới điểm bão hòa |
| Throughput khi DB/CPU đã bão hòa | Không nhất thiết thấp hơn nhiều | Bị giới hạn bởi DB/CPU | **Không tự vượt** năng lực xử lý |
| Queue ready | Có thể cao | Phụ thuộc tải | Có thể giảm dù việc chưa xong |
| Unacknowledged | Thấp | Trung bình | Có thể cao |
| RAM của consumer | Thường ít payload giữ trước | Trung bình | Có nguy cơ cao |
| Fairness giữa consumer nhanh/chậm | Thường tốt hơn | Cần đo | Dễ làm consumer chậm giữ nhiều việc |
| Recovery sau crash | Ít delivery phải khôi phục hơn | Trung bình | Có thể có nhiều redelivery |
| Tail latency | Tốt trong một số workload nặng | Cần đo | Có thể tăng do buffering/hoarding |

**Đây là khuynh hướng**, không phải số liệu benchmark có thể áp dụng cho mọi broker. Kết quả phụ thuộc consumer code, queue type, kích thước payload, số kênh, độ trễ mạng, lưu trữ và tốc độ publisher.

## 7. Prefetch, độ trễ và thông lượng không tăng/giảm cùng một chiều

Một metric “latency” chung rất dễ gây hiểu nhầm. Hãy phân biệt ít nhất ba khoảng thời gian:

~~~text
T0  Publisher phát message
T1  Broker đưa message vào queue
T2  Broker giao message cho consumer
T3  Consumer bắt đầu xử lý thật
T4  Transaction nghiệp vụ hoàn tất
T5  Broker xử lý ACK

Queue waiting latency: T2 - T1
Consumer internal waiting: T3 - T2
Processing latency: T4 - T3
Ack/settlement delay: T5 - T4
End-to-end: T4 - T0 (đến khi nghiệp vụ xong)
~~~

Tùy mục tiêu, có thể đo **T5 − T0** nếu cần đến lúc broker đã xử lý ACK; từ phía ứng dụng không có receipt độc lập cho từng consumer ACK nên phải diễn giải giới hạn phép đo. **Consumer ACK không chứng minh transaction DB đã commit** nếu code gửi ACK quá sớm.

### Vì sao prefetch cao có thể làm p99 latency xấu đi?

Ví dụ minh họa: A và B cùng lấy từ `email.q`. A xử lý 1 message/giây, B xử lý 10 message/giây. Prefetch cao có thể khiến **A nhận trước một lô lớn**, trong khi B hoàn tất nhanh phần được giao rồi chờ.

~~~mermaid
flowchart LR
    Q[("email.q")] -->|"Prefetch lớn: nhận sớm"| A["Consumer A<br/>10 message giữ trước<br/>xử lý chậm"]
    Q -->|"Prefetch lớn: nhận sớm"| B["Consumer B<br/>xử lý nhanh"]
    A --> WA["Nhiều message chờ<br/>bên trong A"]
    B --> WB["Có thể rảnh trong lúc<br/>A còn backlog"]
~~~

Kết quả: **queue ready có thể thấp**, nhưng một số message chờ lâu tại A. Giảm prefetch có thể giúp broker phân bổ tiếp việc cho B thường xuyên hơn. Không bảo đảm fairness tuyệt đối: còn phụ thuộc thời gian consumer sẵn sàng, lịch cấp phát của broker và network.

### Throughput không thể tăng mãi

Khi bottleneck là DB write hoặc CPU xử lý, tăng prefetch từ 10 lên 100 có thể chỉ làm **100 message nằm chờ** thay vì 10, không làm transaction nhanh hơn. Cần xem **processing time, CPU, DB connection pool và tốc độ ACK**, không chỉ số message được delivered.

## 8. Mô hình định lượng bằng Little's Law

Trong một hệ thống gần trạng thái ổn định, có thể dùng **Little's Law** để suy luận quy mô in-flight:

\[
L = \lambda W
\]

Trong đó:

- `L`: số công việc trung bình **ở trong đoạn xử lý đang xét**.
- `\lambda`: tốc độ hoàn thành trung bình, đơn vị **message/giây**.
- `W`: thời gian trung bình trong đoạn đó, đơn vị **giây**.

Nếu ta xét delivery từ lúc broker cấp đến lúc broker xử lý ACK, **L gần với số delivery unacknowledged trung bình** trên phạm vi đo, trong điều kiện ổn định và thống kê nhất quán.

### Ví dụ giả định

Một consumer xử lý trung bình 20 message/giây. Thời gian trung bình từ lúc nhận delivery đến khi ack được xử lý là 0,25 giây:

\[
L \approx 20 \times 0.25 = 5\;\text{delivery}
\]

Ở workload này, `prefetch=1` có thể làm nghẽn pipeline; `prefetch=10` có thể đủ để không giới hạn cửa sổ in-flight, **nếu cơ chế xử lý thực sự hỗ trợ tốc độ đó**. Đây chỉ là **phép tính minh họa**, không phải giá trị prefetch đề xuất mặc định.

### Một chặn trên trực giác

Với `C` consumer, `P` prefetch trên mỗi consumer, lượng delivery outstanding thường bị chặn bởi khoảng `C × P` theo phạm vi đang xét. Khi thời gian giữ một delivery trung bình là `W` và quota là bottleneck, tốc độ `\lambda` khó vượt mức:

\[
\lambda \lesssim \frac{C \times P}{W}
\]

Đây là **giới hạn gần đúng về cửa sổ in-flight**, không phải công thức dự báo throughput chính xác: thời gian mạng, CPU, DB, batch ACK, queue contention và mức tải thay đổi đều ảnh hưởng. Nếu mỗi consumer xử lý tuần tự 1 message/lượt, tăng `P` quá khả năng pipeline sẽ **không** tự tăng số worker thực sự.

## 9. Sizing bộ nhớ: không chỉ là kích thước queue

Giả sử bạn có **8 consumer**, mỗi consumer `prefetch=50`, payload trung bình **128 KiB**.

Số delivery có thể cùng outstanding theo một mô hình per-consumer thông thường:

\[
8 \times 50 = 400\;\text{delivery}
\]

Tổng kích thước **chỉ riêng body tương ứng**:

\[
400 \times 128\;\text{KiB} = 50\;\text{MiB}
\]

**50 MiB là phép tính kích thước payload giả định**, không phải đo RAM thực tế. RAM cần thiết có thể cao hơn do objects, decoding JSON, allocations, buffering, thread queue, client library và GC; cũng không có nghĩa broker và client luôn giữ chính xác một bản body 50 MiB ở mỗi nơi.

### Cần đo ở đâu?

| Vị trí | Dạng áp lực | Triệu chứng |
| --- | --- | --- |
| **Consumer heap** | Payload đã được giao, JSON objects, task queue, buffers | GC pause, OOM, latency tăng |
| **Consumer worker pool** | Task chờ thực thi, DB pool giới hạn | Các delivery ở trạng thái unacked kéo dài |
| **RabbitMQ broker** | Metadata/queues/in-flight tracking, memory alarms | Publishing chậm, flow control, resource alarms |
| **Queue/storage** | Ready backlog, persistent/quorum queue storage | Disk usage tăng, messages age tăng |
| **Network** | Truyền payload lớn và redelivery khi crash | Bandwidth cao, latency tăng |

Nếu payload là **1 MiB** thay vì **128 KiB**, 400 body tương đương khoảng **400 MiB dữ liệu body**, chưa có overhead. Vì vậy **prefetch phải đánh giá cùng kích thước message và concurrency**.

## 10. RabbitMQ áp dụng prefetch per-consumer hay per-channel?

Đây là điểm dễ nhầm giữa **AMQP 0-9-1 specification** và hành vi **RabbitMQ**:

- Trong RabbitMQ, lời gọi `basicQos(prefetchCount)` thông thường (tương ứng `global=false`) được áp dụng như **giới hạn riêng cho mỗi consumer mới trên channel**.
- Dùng `basicQos(prefetchCount, true)` có thể áp dụng một **giới hạn chung theo channel** cho các consumer trên channel đó, với chi phí điều phối.
- Nếu đặt cả giới hạn per-consumer và channel/global, RabbitMQ có thể áp dụng **cả hai**, consumer phải thỏa hai điều kiện mới nhận thêm message.

~~~java
// RabbitMQ: thông thường giới hạn 10 unacked cho mỗi consumer
// đăng ký sau lời gọi này trên channel.
channel.basicQos(10);

// Biến thể: giới hạn tổng 20 unacked chia sẻ
// bởi các consumer trên channel, global=true.
// channel.basicQos(20, true);
~~~

### Ví dụ hai consumer dùng cùng channel

| Cấu hình | Hai consumer A/B trên cùng channel | Diễn giải |
| --- | --- | --- |
| `basicQos(10)` | A có thể giữ tới 10, B có thể giữ tới 10 | **Per consumer**, không phải tổng 10 |
| `basicQos(10, true)` | A và B chia sẻ quota 10 trên channel | **Per channel** theo ngữ nghĩa RabbitMQ |
| Một prefetch trên mỗi channel riêng | Channel A và B có quota độc lập | Thường dễ reasoning khi scale consumer |

Đừng thay đổi `global` chỉ để giảm số outstanding mà không đo chi phí phối hợp. Những consumer dùng queue trên các node khác nhau có thể cần thêm hoạt động điều phối khi giới hạn chung được áp dụng.

### Hai trường hợp đặc biệt

**`prefetch=0`** theo semantics RabbitMQ là **không giới hạn** số delivery chưa ACK theo prefetch count đó, không phải “không nhận message”. Đây không phải lựa chọn an toàn mặc định cho consumer xử lý lâu hoặc payload lớn.

**`autoAck=true`** khiến broker không chờ consumer ACK cho delivery, do đó **prefetch không còn là công cụ backpressure in-flight theo manual ACK** như trong bài. Đừng dùng `autoAck=true` rồi trông chờ `prefetch=5` bảo vệ memory của một callback chậm.

Giới hạn mặc định và giới hạn hiệu lực còn có thể chịu tác động bởi **broker config, listener container hoặc queue type/phiên bản**. Hãy cấu hình rõ và đo trạng thái thực tế, thay vì suy đoán từ một giá trị mặc định.

## 11. Prefetch khác concurrency, batch và publisher flow control

Những thông số này giải quyết **những bottleneck khác nhau**:

| Thông số | Giới hạn cái gì? | Không có nghĩa |
| --- | --- | --- |
| **Prefetch** | Số delivery chưa ACK mà broker có thể cấp cho consumer/channel | Số CPU thread hay tác vụ đã xử lý |
| **Consumer concurrency** | Số consumer/callback execution path chạy đồng thời | Mỗi consumer luôn có throughput tối ưu |
| **Worker pool size** | Số tác vụ nghiệp vụ thực thi đồng thời trong ứng dụng | Broker tự biết tác vụ nào xong |
| **Batch ACK** | Gộp tín hiệu ACK của nhiều delivery theo chính sách | Tất cả delivery tự động hoàn tất nghiệp vụ |
| **Queue max-length / TTL / overflow** | Lượng message được giữ và cách loại khi vượt giới hạn | Thay thế consumer prefetch |
| **Publisher confirms** | Broker báo kết quả lần publish | Quản lý quota consumer |
| **Broker flow control / alarms** | Bảo vệ broker khi tài nguyên/luồng publisher bị áp lực | Một giá trị prefetch cụ thể cho từng consumer |

**Flow control không đồng nghĩa prefetch.** RabbitMQ có cơ chế bảo vệ publisher (ví dụ connection blocking khi có resource alarms) và cơ chế backpressure tới consumer qua manual ACK/prefetch. Không thể thay một cái bằng cái kia.

### Concurrency tăng chưa chắc giảm latency

Tăng số consumer lên 32 khi DB chỉ có connection pool 8 có thể làm các consumer chờ DB, giữ thêm delivery unacked. Cần **đồng bộ ba giới hạn: prefetch, consumer concurrency và năng lực downstream**.

## 12. Khi nào prefetch cao làm phân phối công việc kém công bằng?

Giả sử **4 consumer** đọc từ cùng `invoice.q`, mỗi consumer có tốc độ khác nhau. Broker có thể cấp trước một lô delivery tới consumer khi consumer còn quota. Một consumer chậm nhưng đã nhận nhiều message **không tự trả lại chúng** chỉ vì instance khác đang rảnh, miễn channel của nó còn mở và chưa NACK/requeue.

~~~mermaid
flowchart TB
    Q[("invoice.q")]
    Q -->|"Prefetch 100"| A["Consumer A: chậm<br/>giữ nhiều unacked"]
    Q -->|"Prefetch 100"| B["Consumer B: nhanh<br/>có thể đã xử lý xong lô riêng"]
    Q -->|"Prefetch 100"| C["Consumer C: bình thường"]
    A --> W["Một số việc chờ lâu tại A<br/>trong khi B có thể rảnh"]
~~~

Thay `prefetch=100` bằng `prefetch=5` có thể giảm số message bị giữ bởi A, giúp B có cơ hội được giao thêm. **Đây là xu hướng khả dĩ cần kiểm chứng bằng lab**, không phải một cam kết về thuật toán scheduling công bằng tuyệt đối.

### Điều kiện gây hoarding nghiêm trọng

- Message xử lý **không đồng đều**: một số vài mili giây, một số vài phút.
- Nhiều consumer khác cấu hình CPU/DB hoặc ảnh hưởng GC.
- Prefetch lớn so với số worker thật.
- Task queue nội bộ **không bounded**.
- Consumer chưa ACK vì đợi dịch vụ downstream, nhưng vẫn giữ nhiều delivery khác.

Trong các trường hợp này, prefetch thấp hơn và **tách queue theo loại workload/SLA** có thể tốt hơn chỉ tăng số consumer.

## 13. Java Client: thiết lập prefetch và manual ACK đúng cách

Ví dụ dành cho **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`), Java 11+, RabbitMQ tại `localhost:5672`. Vhost `qos-lab` và user lab đã được tạo; user có quyền declare topology, publish và consume.

Chương trình producer dưới đây khai báo direct exchange, durable queue, gửi sự kiện persistent có timestamp và chờ **publisher confirms theo batch**. Đoạn này không dùng prefetch: prefetch thuộc **consumer**.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.Map;

public class PrefetchProducerDemo {
    static final String EXCHANGE = "qos.events";
    static final String QUEUE = "qos.tasks.q";

    public static void main(String[] args) throws Exception {
        int count = args.length > 0 ? Integer.parseInt(args[0]) : 200;
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("qos-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(QUEUE, true, false, false, null);
            channel.queueBind(QUEUE, EXCHANGE, "task.created");

            channel.confirmSelect();
            for (int i = 1; i <= count; i++) {
                String id = "task-" + i;
                long sentAt = System.currentTimeMillis();
                var props = new AMQP.BasicProperties.Builder()
                    .messageId(id)
                    .contentType("text/plain")
                    .deliveryMode(2)
                    .headers(Map.of("publishedAtEpochMs", sentAt))
                    .build();

                channel.basicPublish(
                    EXCHANGE, "task.created", true, props,
                    id.getBytes(StandardCharsets.UTF_8));
            }
            channel.waitForConfirmsOrDie(10_000);
            System.out.println("Broker confirmed batch size=" + count);
        }
    }
}
~~~

**Chú ý:** `messageId="task-1"` được dùng lại nếu chạy nhiều vòng lab. Để so sánh độ trễ đúng, hãy dùng queue **trống từ đầu** hoặc thêm run ID không trùng; đừng lẫn message cũ. Publisher confirm không phải consumer acknowledgement. Trong lab queue được bind sẵn; nếu triển khai production cần xử lý `mandatory`/returns độc lập với confirm.

## 14. Java Client: một consumer chạy với prefetch tùy chọn

Ví dụ dùng cùng queue, **manual ACK** sau thời gian xử lý giả lập. Lệnh chạy nhận hai đối số: **prefetch** và **processingDelayMs**; chạy nhiều process để có nhiều consumer độc lập.

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import java.nio.charset.StandardCharsets;

public class PrefetchConsumerDemo {
    public static void main(String[] args) throws Exception {
        if (args.length < 2) {
            throw new IllegalArgumentException(
                "Usage: PrefetchConsumerDemo <prefetch> <delayMs>");
        }
        int prefetch = Integer.parseInt(args[0]);
        long processingDelayMs = Long.parseLong(args[1]);
        if (prefetch < 0 || processingDelayMs < 0) {
            throw new IllegalArgumentException("Values must be >= 0");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("qos-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.basicQos(prefetch); // Thực thi trước basicConsume.

            DeliverCallback callback = (consumerTag, delivery) -> {
                long started = System.currentTimeMillis();
                long tag = delivery.getEnvelope().getDeliveryTag();
                String id = delivery.getProperties().getMessageId();
                String text = new String(
                    delivery.getBody(), StandardCharsets.UTF_8);
                var headers = delivery.getProperties().getHeaders();
                Object sentAt = headers == null
                    ? null : headers.get("publishedAtEpochMs");
                try {
                    // Giả lập xử lý tuần tự trong callback.
                    Thread.sleep(processingDelayMs);
                    // Production: phải hoàn thành transaction nghiệp vụ.
                    channel.basicAck(tag, false);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    // Lab: đóng connection để broker xử lý unacked.
                    return;
                }
                long finished = System.currentTimeMillis();
                long age = sentAt instanceof Number
                    ? finished - ((Number) sentAt).longValue() : -1;
                System.out.printf(
                    "id=%s tag=%d prefetch=%d processingMs=%d"
                    + " eventAgeMs=%d body=%s%n",
                    id, tag, prefetch, finished - started, age, text);
            };

            channel.basicConsume(
                "qos.tasks.q", false, callback,
                tag -> System.err.println("Cancelled: " + tag));

            System.out.println("Listening; Enter to close...");
            System.in.read();
        }
    }
}
~~~

### Diễn giải đúng

- `channel.basicQos(prefetch)` chạy **trước khi đăng ký consumer** để giới hạn per-consumer dự kiến.
- `basicConsume(..., false, ...)` dùng manual acknowledgement.
- Code xử lý **đồng bộ trên callback**; tăng prefetch không tự tạo thêm worker threads.
- `eventAgeMs` là tuổi message từ timestamp publisher tới lúc consumer hoàn thành; nó bao gồm thời gian trước khi được consume. Đây là phép đo lab, **không phải queue latency thuần**; đồng hồ publisher/consumer khác máy cần đồng bộ.
- Sau `basicAck`, ứng dụng biết mình đã **gửi yêu cầu ACK**; không có consumer-ACK receipt riêng ở cấp AMQP 0-9-1.
- Nếu mất kết nối sau DB commit nhưng trước ACK được broker xử lý, message có thể **redeliver**; phải dùng `eventId` ổn định và idempotency.
- `prefetch=0` là **unbounded**; chỉ thử trên queue lab có lượng message được giới hạn.

Đây là ví dụ đo tác động QoS, **chưa có DB transaction, retry/DLX, schema validation hoặc graceful shutdown** cho production. Khi `Thread.sleep` bị interrupt, ví dụ không ACK; broker có thể giao lại khi channel/connection kết thúc. Trong dịch vụ thật cần quy trình dừng để không để channel còn mở với các delivery mắc kẹt.

## 15. Lab A: so sánh prefetch 1, 10 và 50

**Điều kiện:** vhost `qos-lab`, queue thử nghiệm không có message cũ và không có consumer ngoài ý muốn. Các vòng phải dùng **cùng số message, cùng consumer count, cùng simulated delay, cùng máy/mạng và loại queue** để so sánh.

### Thiết lập từng vòng

1. Bảo đảm queue trống bằng cách để consumer xử lý hết message từ vòng trước hoặc tạo **queue lab mới**; không xóa/purge queue có dữ liệu người khác.
2. Chạy consumer với một giá trị `prefetch` cụ thể và `delayMs=100`.
3. Gửi **200 message** bằng `PrefetchProducerDemo`.
4. Quan sát thời gian drain queue, ACK rate, ready/unacked, client CPU/RAM và `eventAgeMs`.
5. Lặp lại với `prefetch=1`, `10`, `50`, nhiều lượt để giảm nhiễu. Đo p50/p95/p99 nếu có tập mẫu đủ lớn.

Ví dụ lệnh chạy sau khi đã biên dịch, có classpath gồm RabbitMQ Java Client:

~~~text
# Terminal consumer; chạy một trường hợp mỗi lượt
java PrefetchConsumerDemo 1 100
java PrefetchConsumerDemo 10 100
java PrefetchConsumerDemo 50 100

# Terminal publisher, mỗi lượt phát 200 message mới
java PrefetchProducerDemo 200
~~~

**Không chạy đồng thời cả ba lệnh consumer** nếu mục tiêu của vòng này là so sánh **một consumer** với prefetch khác nhau. Đừng chỉ nhìn thời gian producer `waitForConfirmsOrDie`: đó là **publisher confirms**, không phải thời gian consumer xử lý xong 200 message.

### Mẫu bảng ghi số liệu, không điền số giả

| Prefetch | Số consumer | Throughput thực (msg/s) | p95 event age (ms) | Đỉnh unacked | Heap/GC | Ghi chú |
| ---: | ---: | --- | --- | --- | --- | --- |
| 1 | 1 | *Đo trên lab* | *Đo trên lab* | *Đo* | *Đo* | Baseline |
| 10 | 1 | *Đo trên lab* | *Đo trên lab* | *Đo* | *Đo* | Có pipeline |
| 50 | 1 | *Đo trên lab* | *Đo trên lab* | *Đo* | *Đo* | Có thể buffering nhiều hơn |

Vì callback ở ví dụ **xử lý tuần tự 100 ms/message**, năng lực xử lý nghiệp vụ chỉ khoảng **10 message/giây** nếu bỏ qua overhead; prefetch cao không biến callback thành 50 worker. Đây là dự đoán lý thuyết đơn giản, **không phải kết quả đo**.

## 16. Lab B: nhiều consumer nhanh/chậm và vấn đề fairness

Sử dụng cùng queue nhưng chạy **hai consumer độc lập**. Cho A xử lý chậm, B xử lý nhanh:

~~~text
Consumer A: PrefetchConsumerDemo 50 800
Consumer B: PrefetchConsumerDemo 50 50
Publisher:  PrefetchProducerDemo 200
~~~

Lặp lại với cả hai consumer dùng `prefetch=1` hoặc `5`.

### Điều cần quan sát

| Quan sát | Prefetch cao có thể gây | Prefetch thấp có thể giúp |
| --- | --- | --- |
| Số message A được giao ban đầu | A giữ nhiều message chưa xử lý | A giữ ít hơn |
| Số message B xử lý | B có thể không lấy được message A đã giữ | B có thêm cơ hội nhận việc khi còn ready |
| p95/p99 event age | Cao nếu nhiều message đợi trong A | Có thể thấp hơn |
| `messages_unacknowledged` | Có thể cao | Thường nhỏ hơn |
| Queue drain time | Có thể bị kéo dài do A giữ message | Có thể cải thiện |

Kết quả không cần chính xác theo từng message: RabbitMQ có lịch giao nhận, network và thời điểm consumer đăng ký. Hãy **ghi dữ liệu quan sát được** thay vì coi một thứ tự giao message là invariant.

### Một tình huống cần thử thêm

Giữ B chạy, **đóng connection của A khi A đang có nhiều unacked**. Broker có thể requeue các delivery chưa ACK của A và cấp lại cho B. Lặp với prefetch thấp để so sánh lượng redelivery và thời gian recovery. Không thử bằng cách dừng broker production hoặc kill các process đang xử lý nghiệp vụ thật.

## 17. Lab C: prefetch cao với payload lớn

Để thấy giới hạn RAM, chạy một lab riêng với payload lớn hơn (ví dụ **128 KiB** mỗi message), số lượng được giới hạn và theo dõi heap.

1. Đổi producer lab để phát body cỡ đã định, không nhúng dữ liệu nhạy cảm.
2. Chọn `prefetch=5`, sau đó `20`, `50` cùng số consumer.
3. Đo **heap/RSS, GC pause, ready/unacked, event age**, ghi rõ JVM heap limit và machine specs.
4. Thử tăng concurrency vừa phải, không vượt DB connection pool.
5. Dừng nếu memory alarm/OOM hoặc broker/client ảnh hưởng hệ thống khác.

**Không tự suy ra RAM từ `unacknowledged × payload` như một phép đo trực tiếp.** Công thức đó chỉ là ước lượng dữ liệu in-flight để lên kế hoạch. Actual memory còn phụ thuộc object representation, buffering, streaming, GC, queue type và RabbitMQ implementation.

## 18. Lab D: prefetch và consumer manual ACK quên xác nhận

Trong một **consumer lab riêng**, giả lập lỗi code khiến một số delivery **không được ACK/NACK**:

~~~java
// Anti-pattern: chỉ minh họa, KHÔNG sử dụng trong production.
channel.basicConsume("qos.tasks.q", false,
    (consumerTag, delivery) -> {
        System.out.println("Received but not acknowledged: "
            + delivery.getEnvelope().getDeliveryTag());
        // Thiếu ACK/NACK: quota prefetch sẽ đầy.
    },
    consumerTag -> { });
~~~

Với `prefetch=5`, consumer có thể nhận khoảng 5 delivery rồi không được giao tiếp cho đến khi outstanding được giải quyết hoặc channel đóng (bỏ qua các biến thể QoS/policy khác). Khi đóng channel, broker có thể requeue những delivery chưa ACK.

**Không dùng `basicAck(tag,true)` để “xả tất cả cho nhanh” nếu các message chưa xử lý.** Ack gộp có thể khiến mất nghiệp vụ; nếu message lỗi cần phân loại thì dùng NACK/retry/DLX theo chính sách, không ACK giả.

## 19. Spring AMQP: cấu hình prefetch với listener concurrency

Với **Spring Boot** và `spring-boot-starter-amqp`, `SimpleRabbitListenerContainerFactory` thường được cấu hình thông qua:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: qos-lab
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 4
        max-concurrency: 8
        prefetch: 10
~~~

Ý nghĩa:

- `concurrency: 4`: số consumer đồng thời ban đầu theo chính sách của **simple listener container**.
- `max-concurrency: 8`: giới hạn có thể tăng tới khi container scale theo điều kiện cấu hình.
- `prefetch: 10`: giới hạn delivery in-flight **theo consumer** trong cấu hình phổ biến.
- `acknowledge-mode: auto`: **Spring container quản lý ACK dựa trên kết quả listener**; **khác** AMQP `autoAck=true` của Java Client.

Với `C=4` consumer và `P=10`, hệ thống có thể có **xấp xỉ tới 40 delivery chưa ACK** theo ranh giới per-consumer trong ví dụ (khi container có đúng 4 consumer hoạt động). Nếu container tăng tới 8, con số có thể lên đến khoảng **80**, chưa tính các consumer khác đang đọc queue, và cần xem thực tế batch/container settings.

### Listener xử lý đồng bộ: để framework ACK

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class TaskListener {
    private final TaskService taskService;

    public TaskListener(TaskService taskService) {
        this.taskService = taskService;
    }

    @RabbitListener(queues = "qos.tasks.q")
    public void onMessage(Message message) {
        String payload = new String(
            message.getBody(), StandardCharsets.UTF_8);

        // processIdempotently(...) cần trả về sau DB commit.
        // Nếu exception chưa xử lý, container dùng chính sách lỗi.
        taskService.processIdempotently(payload);
        // Không tự gọi basicAck; AUTO của Spring quản lý.
    }
}
~~~

`TaskService` là **service nghiệp vụ giả định** phải được triển khai với transaction/idempotency; ví dụ chỉ minh họa vị trí xử lý. Đừng nuốt exception rồi return “thành công” nếu DB chưa commit. Với Spring, **batchSize, acknowledge timeout và listener container type** có thể tác động độ trễ ACK/unacked; luôn đối chiếu phiên bản và cấu hình đang dùng.

### MANUAL acknowledgement khi cần tự điều khiển

Nếu chuyển `acknowledge-mode: manual`, phải tự gọi ACK/NACK đúng delivery tag và channel:

~~~java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

@RabbitListener(queues = "qos.tasks.q")
public void consumeManual(Message message, Channel channel)
        throws IOException {
    long tag = message.getMessageProperties().getDeliveryTag();
    String payload = new String(
        message.getBody(), StandardCharsets.UTF_8);
    taskService.processIdempotently(payload);
    channel.basicAck(tag, false); // Chỉ sau khi service commit.
}
~~~

Đây là **snippet của method trong một bean listener đã có `taskService`**, không phải class Java hoàn chỉnh. Không chạy listener AUTO và MANUAL cùng queue trong lab tuning nếu muốn so sánh một chế độ cố định; chúng trở thành **competing consumers**. Nếu taskService ném exception, ví dụ không ACK, nhưng production cần error handling/retry/close-channel phù hợp. Không tự dùng `multiple=true` khi các tác vụ hoàn tất ngoài thứ tự.

### Spring `DIRECT` listener container

Spring AMQP còn có direct listener container với cấu hình khác simple container (ví dụ mức consumer trên từng queue). Khi đổi loại container, **không sao chép nguyên các giả định về `concurrency`/scale**; xác minh số consumer thực tế qua Management UI và tài liệu phiên bản.

## 20. Tuning thực tế: tìm điểm đủ, không tìm số lớn nhất

Quy trình khuyến nghị:

1. **Định nghĩa SLO:** throughput mục tiêu, p95/p99 end-to-end latency, memory limit, thời gian drain backlog, độ chấp nhận duplicate.
2. **Xác định workload:** payload p50/p99 size, processing p50/p95/p99, DB pool và concurrency thực.
3. **Đo baseline:** prefetch hiện tại, số consumer, ACK rate, ready/unacked, CPU/heap/GC và queue age.
4. **Thử tăng từng bước:** `1 → 5 → 10 → 20 → 50` là một dãy *ví dụ*, không phải chuẩn bắt buộc.
5. **Giữ nguyên các biến khác** giữa các lần đo; dùng nhiều lượt và load profile giống nhau.
6. **Chọn giá trị thấp nhất đạt throughput SLO** mà tail latency, unacked, RAM và recovery vẫn tốt.
7. **Đặt guardrails:** memory limit, concurrency cap, max in-flight, retry budget, DLQ và alarms.
8. **Kiểm thử lỗi:** worker crash, connection loss, DB chậm, broker failover và redelivery.
9. **Theo dõi sau deploy:** cân chỉnh khi traffic/message size thay đổi.

Không tăng prefetch khi nguyên nhân là **consumer ACK bị kẹt** hoặc **DB timeout**. Làm vậy chỉ đẩy thêm việc vào vùng unacked và có thể kéo dài sự cố.

### Hướng chọn giá trị ban đầu

| Workload | Giá trị ban đầu để thử (không phải quy chuẩn) | Điều cần theo dõi |
| --- | --- | --- |
| Xử lý rất nặng, không đồng đều | `1–5` | Fairness, tail latency, processing timeout |
| Service đồng bộ, DB I/O vừa phải | `5–20` | DB pool, ready/unacked, p95 ACK |
| Job nhỏ, nhanh, mạng có latency | `10–50` | Throughput, CPU, body buffering |
| Consumer xử lý song song đã có worker pool bounded | Theo số worker và thời gian xử lý | Task queue, memory, completion order, ack lane |
| Payload rất lớn | Bắt đầu thấp và đo RAM | Heap/RSS, GC, disk/network |

**Đây là các khoảng thí nghiệm**, không phải giá trị RabbitMQ tự khuyến nghị cho mọi phiên bản. Mỗi hàng cần được xác minh với load thật.

## 21. Ack/Nack, retry và DLQ tác động thế nào tới prefetch?

Prefetch giới hạn delivery **đang chờ ACK**, nên chính sách ack/nack ảnh hưởng trực tiếp tới quota:

| Hành vi | Tác động |
| --- | --- |
| `basicAck(tag,false)` sau xử lý | Giải phóng một delivery outstanding |
| `basicNack(tag,false,true)` | Kết thúc trạng thái unacked của delivery hiện tại và yêu cầu requeue; có thể redeliver rất nhanh |
| `basicNack(tag,false,false)` | Không requeue; có thể đi DLX/DLQ nếu cấu hình phù hợp |
| Không ack/nack | Giữ quota cho tới khi channel/connection đóng hoặc timeout/chính sách can thiệp |
| `basicAck(tag,true)` | ACK tất cả outstanding có tag ≤ tag trên channel; **nguy hiểm khi xử lý song song** |
| Consumer crash | Broker có thể đưa các unacked trở lại queue để giao lại |

**Hot requeue loop:** Nếu DB luôn lỗi và consumer lập tức `nack(requeue=true)`, một message có thể quay lại nhiều lần, làm tăng CPU, network, redelivery rate và ngăn message khỏe mạnh được xử lý. Đừng xem prefetch cao là cách chữa; cần **backoff, giới hạn retry, DLX/DLQ** và phân loại lỗi.

### Prefetch và idempotency

Khi consumer xử lý xong DB nhưng mất kết nối trước khi broker nhận ACK, message có thể được giao lại. Với `prefetch=100`, một lần crash có thể để lại **nhiều** delivery chưa ACK phải giải quyết; với `prefetch=1`, phạm vi thường nhỏ hơn. **Cả hai vẫn cần idempotency** theo `eventId`, không dùng `deliveryTag` làm khóa nghiệp vụ.

## 22. Quorum queue và prefetch: vẫn phải kiểm soát in-flight

**Quorum queue** cải thiện khả năng chịu lỗi node qua replication/consensus, nhưng không loại bỏ chi phí vận hành khi cấp nhiều delivery chưa ACK:

- Outstanding deliveries vẫn chiếm tài nguyên theo semantics queue và consumer.
- Nếu consumer crash, các delivery chưa ACK vẫn có thể redeliver.
- Delivery limit/poison-message handling có thể tác động retry và DLX, tùy phiên bản/config.
- Một số phiên bản/cấu hình RabbitMQ áp dụng giới hạn hiệu lực đối với consumer prefetch của quorum queue để bảo vệ tài nguyên/log; cần **kiểm tra phiên bản hiện hành** khi dùng prefetch rất cao.
- Quorum queue **không** làm consumer xử lý nhanh hơn, **không** sửa DB bottleneck và **không** bảo đảm exactly-once.

Đo throughput riêng cho classic/quorum queue khi thay queue type. Không so sánh hai lần benchmark với cấu hình durability/replication khác nhau rồi quy mọi chênh lệch cho prefetch.

## 23. Metrics và cảnh báo cần theo dõi

| Chỉ số | Dùng để phát hiện | Hành động phù hợp |
| --- | --- | --- |
| `messages_ready` | Backlog chờ giao | Kiểm tra throughput/consumer count |
| `messages_unacknowledged` | Message đã giao nhưng đang giữ | Kiểm tra prefetch, processing time, DB, thiếu ACK |
| Publish rate vs deliver/ack rate | Producer nhanh hơn consumer | Điều tiết publisher, scale consumer hợp lý |
| Processing latency p50/p95/p99 | Nghiệp vụ chậm/biến thiên | Profile CPU/DB/downstream |
| Event age hoặc queue age p95/p99 | SLO thời gian từ publish tới hoàn tất | Đối chiếu ready và internal buffering |
| Consumer count/active status | Instance tắt hoặc bị cancel | Health check, kết nối, ACL |
| Redelivery rate | Crash, requeue loop hoặc ACK mất | Retry budget, idempotency, timeout |
| Heap/RSS, GC pauses | Prefetch/payload/worker pool quá lớn | Giảm quota, bounded queues, profile |
| Memory/disk alarms, flow control | Broker quá tải | Giảm publish tốc độ, kiểm tra storage |
| DLQ ingress/age | Poison message hoặc retry exhausted | Điều tra lỗi và replay có kiểm soát |
| Quorum health/leader | Node/replica lỗi ảnh hưởng khả dụng | Kiểm tra majority, failover |

### Một log mẫu

~~~json
{
  "service": "email-consumer",
  "queue": "qos.tasks.q",
  "consumerId": "consumer-A",
  "prefetch": 10,
  "eventId": "task-101",
  "deliveryTag": 31,
  "redelivered": false,
  "processingMs": 130,
  "eventAgeMs": 470,
  "outcome": "COMMITTED",
  "ackAction": "ACK_REQUESTED"
}
~~~

Đây là **log minh họa do ứng dụng tạo**, không phải RabbitMQ tự sinh. `ACK_REQUESTED` là ứng dụng đã gọi ACK; nếu mạng đứt, broker có thể chưa nhận. Không đưa `eventId`/`deliveryTag` làm nhãn metric Prometheus theo từng message vì cardinality rất cao; giữ IDs trong log/traces.

### CLI kiểm tra queue trong lab

~~~bash
rabbitmqctl list_queues -p qos-lab name messages_ready messages_unacknowledged consumers
rabbitmqctl list_consumers -p qos-lab
~~~

Management UI còn giúp quan sát queue, channel, consumer prefetch và tốc độ deliver/ack theo thời gian. Nếu `messages_ready=0` nhưng SLA vẫn chậm, hãy nhìn **unacked, consumer processing latency và JVM heap** trước khi kết luận hệ thống đã xử lý hết.

## 24. Bảo mật và vận hành an toàn khi load test

- **Chỉ dùng vhost/queue lab** và các message không chứa dữ liệu thật; không chạy benchmark phá tải trên broker production.
- Phân quyền **read** cho consumer, **write** cho publisher và tách quyền **configure** khi có quy trình triển khai topology.
- Dùng TLS khi cần mã hóa đường truyền; credentials từ secret manager hoặc biến môi trường được bảo vệ.
- Không log toàn payload có PII/token; dùng eventId/traceId có kiểm soát để đo.
- Có **giới hạn số message phát, kích thước payload, thời gian test, heap limit** và điều kiện dừng.
- Không purge/xóa queue production để lấy baseline sạch; tạo queue lab mới.
- Nếu đổi queue type, replication, prefetch, concurrency hay schema, làm từng thay đổi có khả năng rollback và đo lại.
- Khi consumer chết trong quá trình test, đợi broker requeue/restore rồi đối chiếu duplicate; không khẳng định message mất chỉ vì `ready=0` tại một thời điểm.

## 25. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| “Prefetch càng cao throughput càng tốt.” | DB/CPU đã nghẽn, thêm buffering/unacked | Đo điểm bão hòa và chọn đủ dùng |
| “Prefetch=1 luôn chậm.” | Với job dài, network không đáng kể, có thể rất phù hợp | Đo workload thực |
| “Prefetch=50 nghĩa là 50 thread.” | Callback có thể vẫn xử lý tuần tự | Phân biệt prefetch và concurrency |
| “Queue ready=0 nghĩa là không còn việc.” | Nhiều delivery có thể đang unacked | Xem ready **và** unacknowledged |
| “Prefetch được chia sẻ cho mọi consumer cùng channel.” | RabbitMQ thường áp dụng per-consumer khi `global=false` | Hiểu phạm vi QoS |
| “`basicQos(0)` nghĩa là dừng giao message.” | RabbitMQ hiểu là **không giới hạn** | Chọn số dương phù hợp |
| “Auto ACK vẫn bị prefetch kiểm soát như manual.” | Không còn cơ chế đợi ACK để làm giới hạn inflight | Dùng manual ACK nếu cần backpressure |
| “Prefetch cao chữa được DB chậm.” | Chỉ giữ thêm message trong RAM | Tuning DB/pool, giảm concurrency |
| “Spring AUTO giống Java Client autoAck=true.” | Spring AUTO thường ACK sau listener; AMQP autoAck không chờ ACK | Chọn mode đúng |
| “ACK trước commit để trống quota sớm.” | Crash sau ACK làm mất nghiệp vụ | Commit/idempotent trước ACK |
| “Dùng `basicAck(tag,true)` trong worker pool cho nhanh.” | ACK gộp nhầm các task chưa xong | ACK từng delivery, điều phối theo channel |
| “NACK requeue tự động backoff.” | Có thể hot loop | Retry giới hạn và DLX/DLQ |
| “Quorum queue làm prefetch không còn quan trọng.” | Vẫn có unacked/backpressure và tài nguyên hữu hạn | Đo riêng quorum queue |
| “Chỉ cần tăng CPU consumer.” | Nút thắt có thể là DB/network/disk | Dùng metrics để xác định bottleneck |

## 26. Checklist triển khai production

- [ ] Xác nhận consumer sử dụng **manual ack** hoặc Spring listener mode có semantics ACK phù hợp.
- [ ] Biết prefetch áp dụng **per consumer** hay **per channel**, không dựa vào giả định sai về `global`.
- [ ] Có phép đo throughput, p95/p99 latency, queue ready/unacked và heap/RSS.
- [ ] Đã thử các giá trị prefetch thấp/vừa/cao trên **cùng workload**.
- [ ] Số consumer và worker pool bounded, phù hợp DB/downstream capacity.
- [ ] Không tăng prefetch khi `messages_unacknowledged` đã kẹt hoặc database lỗi.
- [ ] Có eventId/idempotency cho redelivery sau consumer crash.
- [ ] Không ACK trước commit hoặc ACK gộp sai khi xử lý song song.
- [ ] Có retry budget, backoff, DLX/DLQ và cảnh báo requeue hot loop.
- [ ] Có giới hạn publish in-flight/publisher confirms và hiểu resource flow control của broker.
- [ ] Payload size p95/p99 nằm trong budget RAM theo số consumer × prefetch.
- [ ] Benchmark classic/quorum trên cùng điều kiện; kiểm tra các giới hạn phiên bản.
- [ ] Có guardrails memory/disk, heap, queue max-length/TTL và phương án rollback.
- [ ] Có test consumer shutdown, lost ACK, node failover, tăng tải và khôi phục backlog.
- [ ] Có ACL theo vhost, TLS/secret management, không log payload nhạy cảm.

## 27. Câu hỏi và bài tập tự đánh giá

1. Prefetch count giới hạn điều gì trong manual acknowledgement? Nó có giới hạn số worker threads không?
2. Với `prefetch=1`, vì sao latency mạng có thể ảnh hưởng throughput của một consumer xử lý nhanh?
3. Với một consumer xử lý tuần tự 200 ms/message, tăng prefetch từ 1 lên 100 có biến nó thành 100 worker không?
4. Hai consumer trên cùng channel, gọi `basicQos(10)`. Trong RabbitMQ, mỗi consumer có thể nhận bao nhiêu delivery chưa ACK theo cách dùng thông thường?
5. `basicQos(10,true)` có gì khác `basicQos(10)` về phạm vi áp dụng?
6. `prefetch=0` có nghĩa là gì? Vì sao nó nguy hiểm với payload lớn?
7. Nếu `messages_ready=0` nhưng `messages_unacknowledged=400`, có thể kết luận đã xử lý xong không?
8. Dùng Little's Law, nếu `\lambda=40` message/giây và `W=0.5` giây thì số delivery outstanding trung bình gần bao nhiêu trong đoạn xử lý tương ứng?
9. Vì sao prefetch cao có thể làm consumer chậm giữ nhiều message khiến tail latency tăng?
10. Phân biệt prefetch, concurrency, worker pool size và publisher flow control.
11. Trong Spring AMQP, `AUTO` acknowledgement khác AMQP `autoAck=true` thế nào?
12. Khi consumer crash sau DB commit nhưng trước ACK, prefetch thấp có loại bỏ nguy cơ duplicate không?
13. Vì sao không được dùng `basicAck(tag,true)` chỉ vì một worker xử lý xong tag lớn?
14. Thiết kế một lab so sánh `prefetch=1,10,50`, với số message, delay, consumer count giống nhau. Bạn cần lưu số đo gì?
15. Hãy đề xuất guardrails khi thử `prefetch=50` với payload 1 MiB, 8 consumer và JVM heap giới hạn.

## 28. Tài liệu tham khảo

- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): per-consumer, `global`, cấu hình mặc định và behavior RabbitMQ.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): manual ACK, unacknowledged, delivery tags, publisher confirms.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer lifecycle, QoS, acknowledgement timeout và concurrency.
- [RabbitMQ — Flow Control](https://www.rabbitmq.com/docs/flow-control): flow control nội bộ và áp lực publisher, khác prefetch consumer.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): resource alarms và blocking publishers.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): queue replication, resource use và giới hạn.
- [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack): `basicNack`, `requeue`, `multiple`.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): DLX/DLQ và poison messages.
- [RabbitMQ Java Client API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/): `Channel.basicQos`, `basicConsume`, `basicAck`.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/): listener container, `prefetchCount`, `concurrency`, ACK modes.

### Ghi nhớ

**Prefetch là giới hạn số delivery chưa được ACK mà broker được phép cấp cho consumer/channel theo phạm vi QoS.** Prefetch **thấp** thường giảm số message bị giữ tại consumer, dễ công bằng hơn và tiết kiệm memory, nhưng có thể giảm throughput khi network/pipeline là nút thắt. Prefetch **cao** có thể tăng throughput cho tác vụ nhanh, song dễ làm tăng unacked, buffering, bộ nhớ và tail latency khi consumer chậm; nó **không tự tăng concurrency hay tốc độ DB**. Trong RabbitMQ, `basicQos(n)` thông thường áp dụng **per consumer**, còn `global=true` dùng giới hạn theo channel; `prefetch=0` nghĩa là không giới hạn. Hãy **đo trên workload thật**, chọn giá trị thấp nhất đáp ứng SLO throughput và p95/p99 latency, cân bằng với số consumer, payload, heap, prefetch, retry/DLQ và khả năng chịu lỗi.
