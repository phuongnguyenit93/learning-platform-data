# Giới hạn tải khi consumer xử lý tác vụ nhanh, chậm không đồng đều trong RabbitMQ

## 1. Bài toán và mục tiêu học tập

Giả sử **Billing Service** đang đọc sự kiện từ queue `billing.jobs.q`. Có hai kiểu công việc:

- **Tác vụ nhanh:** kiểm tra dữ liệu và cập nhật một trường, mất khoảng 20–40 ms.
- **Tác vụ chậm:** gọi hệ thống hóa đơn bên ngoài, có thể mất 300 ms, 2 giây hoặc lâu hơn khi downstream quá tải.

Chúng ta đăng ký hai consumer trên cùng queue. Một consumer thường hoàn thành nhanh, consumer còn lại thường hoàn thành chậm. Nếu RabbitMQ cấp cho consumer chậm quá nhiều message trước khi nó xử lý xong, các message đó nằm trong trạng thái **Unacked**, không còn là Ready để consumer nhanh lấy. Đội phát triển có thể thấy một tình huống khó hiểu: *consumer nhanh đang nhàn rỗi, trong khi các tác vụ còn lại bị giữ ở consumer chậm*.

Vấn đề không chỉ là “tăng số consumer”. Ta cần phối hợp **prefetch, acknowledgements, concurrency, giới hạn thread/DB/API, phân loại công việc và quan sát hệ thống** để đạt throughput tốt mà không giữ quá nhiều message trong client.

Bài thuộc chương **Điều tiết tải**, module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`: xây dựng hệ thống nhắn tin bất đồng bộ với exchange, queue, binding, routing, Java hoặc Spring AMQP; thực hành publisher confirms, consumer acknowledgement, retry, dead-letter, quorum queue, bảo mật và vận hành cụm.

### Sau bài học, bạn sẽ làm được

1. Giải thích cách RabbitMQ phân phối delivery khi các **competing consumers** có tốc độ khác nhau.
2. Phân biệt **số consumer**, **prefetch**, **delivery đang Unacked**, **số business task chạy thực tế** và **consumer capacity**.
3. Chọn prefetch thấp hay cao có cân nhắc latency, throughput, fairness, kích thước payload và độ lệch thời gian xử lý.
4. Hiểu vì sao `prefetch=1` thường giúp tránh consumer chậm “giữ chỗ” nhiều message, nhưng không luôn cho throughput cao nhất.
5. Viết Java client sử dụng các channel riêng và manual ack để so sánh prefetch 1 và prefetch 20.
6. Giới hạn xử lý song song bằng **bounded worker pool/semaphore**, tránh hàng đợi vô hạn trong JVM.
7. Cấu hình Spring AMQP `SimpleMessageListenerContainer` (SMLC) hoặc `DirectMessageListenerContainer` (DMLC) cho tác vụ không đồng đều.
8. Thiết kế tách queue theo loại tác vụ, chống head-of-line blocking, bảo vệ downstream và xử lý retry/DLQ.
9. Xây dựng phép đo dựa trên `messages_ready`, `messages_unacknowledged`, consumer capacity, p95/p99 latency, executor queue depth và tốc độ ACK.
10. Kiểm thử việc tăng/giảm consumer, failover, timeout, xử lý trùng và graceful shutdown.

> **Phạm vi:** Các lệnh `basic.consume`, `basic.qos`, `basic.ack` và `basic.nack` nói tới **RabbitMQ AMQP 0-9-1**. Semantics của RabbitMQ Streams, AMQP 1.0 hay các broker khác có thể khác.

## 2. Các khái niệm phải tách riêng

| Khái niệm | Ý nghĩa | Không nên nhầm với |
| --- | --- | --- |
| **Queue Ready** | Message đang ở queue và sẵn sàng được deliver | Tổng số message chưa hoàn tất nghiệp vụ |
| **Unacked** | Message đã được deliver nhưng chưa có ACK hợp lệ | Message đang chạy CPU thật sự |
| **Consumer subscription** | Một đăng ký `basic.consume`, có consumer tag | Một JVM/pod hay một business thread |
| **Prefetch** | Cửa sổ tối đa delivery chưa ACK mà RabbitMQ cấp cho consumer | Số thread nghiệp vụ hoặc retry count |
| **Client dispatch thread** | Thread thư viện gọi callback nhận delivery | Thread riêng mặc định cho mỗi consumer |
| **Business worker** | Tác vụ xử lý database, HTTP, CPU... | Callback nhận message nhất thiết phải chạy trực tiếp |
| **ACK** | Consumer thông báo broker đã xử lý delivery thành công | Publisher confirm ACK |
| **Consumer capacity** | Gợi ý mức queue có thể giao ngay cho consumer | Chỉ số CPU hoặc throughput nghiệp vụ |
| **Backpressure** | Cơ chế giới hạn nhận/đẩy dữ liệu khi bên sau không theo kịp | Chỉ tăng queue length vô hạn |

Một service có thể sử dụng **một connection và hai channel**, hai consumer, prefetch 20 cho từng consumer, nhưng chỉ có **hai business threads** xử lý inline. Trong trường hợp đủ backlog, broker có thể giao tới khoảng **40 message chưa ACK** cho hai consumer; không có nghĩa 40 tác vụ đang chạy.

### Ready và Unacked giải thích hiện tượng queue “trống”

Ví dụ:

```text
RabbitMQ queue billing.jobs.q

Ready             = 0
Unacked           = 40
Consumer nhanh    = 20 delivery đã được giao, có thể xử lý nhanh
Consumer chậm     = 20 delivery đã được giao, xử lý tuần tự rất lâu

Management UI nhìn thấy Ready=0.
Nhưng công việc CHƯA HOÀN THÀNH vẫn tồn tại ở trạng thái Unacked.
```

Nếu consumer nhanh hoàn tất 20 delivery và trở nên rảnh, nó không thể tùy tiện “cướp lại” 20 delivery đã được giao cho consumer chậm. Các delivery đó phải được ACK, NACK/requeue hoặc được broker thu hồi theo quy tắc khi channel/connection mất hoặc các điều kiện khác xảy ra.

## 3. Hai consumer, hai tốc độ: RabbitMQ phân phối thế nào?

### 3.1. Tình huống minh họa

Có một queue chứa **40 message Ready**, một consumer nhanh A và một consumer chậm B. Cả hai đều dùng **manual acknowledgement** và xử lý **đồng bộ trong callback**.

| Worker | Thời gian xử lý minh họa | Công suất tối đa lý tưởng với một tác vụ tại một thời điểm |
| --- | ---: | ---: |
| A — Fast | 20 ms/message | Khoảng 50 message/giây |
| B — Slow | 350 ms/message | Khoảng 2,86 message/giây |

Con số công suất là tính toán đơn giản khi không có overhead mạng/broker, không phải kết quả benchmark thật.

### 3.2. Prefetch = 20: công việc có thể bị giữ lệch

Nếu hai consumer nhận trước mỗi bên khoảng 20 message:

```mermaid
flowchart LR
    Q["billing.jobs.q<br/>40 Ready ban đầu"] -->|"cấp 20"| A["Consumer A: nhanh<br/>20 Unacked lúc đầu"]
    Q -->|"cấp 20"| B["Consumer B: chậm<br/>20 Unacked lúc đầu"]
    A -->|"ACK nhanh"| DONE1["Hoàn tất phần đã nhận"]
    B -->|"ACK từng message chậm"| DONE2["Còn nhiều delivery giữ ở B"]
```

A có thể hoàn thành 20 message khá nhanh, nhưng **20 message được cấp cho B vẫn là của B cho đến khi ACK/NACK hoặc thu hồi hợp lệ**. Khi queue không còn Ready, A không có message mới để lấy, dù năng lực xử lý của nó vẫn còn.

Đây là hiện tượng **prefetch quá lớn làm consumer chậm giữ một phần backlog**, đôi khi bị gọi không chính thức là *prefetch hoarding*. Nó khác với việc RabbitMQ cố tình ưu tiên B; broker thường chỉ nhìn thấy **credit/prefetch và delivery status**, không dự đoán được một nghiệp vụ sẽ mất bao nhiêu mili giây.

### 3.3. Prefetch = 1: cấp tiếp khi ACK

```mermaid
sequenceDiagram
    participant Q as RabbitMQ Queue
    participant A as Consumer A (20 ms)
    participant B as Consumer B (350 ms)
    Q-->>A: Delivery A1 (prefetch=1)
    Q-->>B: Delivery B1 (prefetch=1)
    A->>Q: ACK A1
    Q-->>A: Delivery A2
    A->>Q: ACK A2
    Q-->>A: Delivery A3
    A->>Q: ACK A3
    Q-->>A: Delivery A4
    B->>Q: ACK B1
    Q-->>B: Delivery B2
```

Với prefetch 1, **mỗi consumer có tối đa một delivery chưa ACK** theo cửa sổ điều tiết thông thường. A ACK nhanh thì có thể nhận thêm sớm; B xử lý chậm nên không được broker cấp tiếp khi nó vẫn giữ một delivery.

Hệ quả: A thường có cơ hội xử lý **nhiều message hơn** B, thay vì bị đứng nhìn một lô message bị giữ tại B.

### 3.4. Không hứa fairness tuyệt đối

RabbitMQ thường phân phối delivery giữa các consumer đủ điều kiện theo hình thức round-robin, có xét **prefetch credit, consumer priorities, trạng thái subscription, loại queue, mức tải và cạnh tranh**. Tuy nhiên:

- `prefetch=1` không bảo đảm mỗi consumer nhận số lượng bằng nhau; điều đó cũng không phải mục tiêu khi năng lực khác nhau.
- Nó không bảo đảm tỷ lệ delivery chính xác 95:5 giữa A và B.
- Nó không bảo đảm business completion order giống thứ tự trong queue.
- Nó không làm nhanh một message vốn phải gọi một API ngoài trong 30 giây.
- Nếu A và B chạy trong cùng process và chia sẻ resource đang nghẽn, thêm consumer có thể không tăng throughput.

**Ý nghĩa đúng:** Prefetch thấp **giảm số message có thể bị giữ ở một consumer chậm**, cho phép broker phản ứng linh hoạt hơn với chênh lệch tốc độ sau mỗi ACK.

## 4. Cơ chế `basic.qos` / prefetch của RabbitMQ

### 4.1. Manual ack tạo một sliding window

Với Java client:

```java
Channel channel = connection.createChannel();

channel.basicQos(1); // prefetchCount = 1
channel.basicConsume(
        "billing.jobs.q",
        false, // autoAck=false
        deliverCallback,
        cancelCallback);
```

RabbitMQ cấp delivery cho consumer cho đến khi số delivery **chưa ACK** đạt prefetch. Khi cửa sổ đầy, broker ngừng cấp thêm cho consumer đó cho tới khi ACK/NACK làm giảm số inflight.

Ví dụ:

```text
Prefetch = 3

Bắt đầu:  Unacked = 0  → có thể cấp 3
Deliver1: Unacked = 1
Deliver2: Unacked = 2
Deliver3: Unacked = 3  → tạm ngừng cấp thêm

ACK tag 1: Unacked = 2  → có thể cấp thêm 1
Deliver4:  Unacked = 3
```

Đây là cách điều tiết **lượng delivery đang giữ**, không tự điều tiết CPU, database connections, số task đã đưa vào thread pool hay tổng traffic của publisher.

### 4.2. RabbitMQ thường áp prefetch theo **từng consumer**

AMQP 0-9-1 mô tả QoS ở cấp channel/connection, nhưng RabbitMQ có phần mở rộng thực tế: với `basicQos(n)` thông thường (tương đương `global=false`), **mỗi consumer mới trên channel có cửa sổ n riêng**.

Ví dụ:

```java
channel.basicQos(5); // giới hạn theo mỗi consumer

channel.basicConsume("queue.one", false, callback1, cancel1);
channel.basicConsume("queue.two", false, callback2, cancel2);
```

Hai subscription trên có thể giữ tổng khoảng **10 delivery Unacked**, không phải 5 cho toàn channel.

Cờ `global=true` để đặt shared channel limit gây chi phí phối hợp và **đã deprecated, bị tắt mặc định từ RabbitMQ 4.3**. Không xây dựng chiến lược tổng giới hạn concurrency của cả JVM dựa vào tính năng này; dùng **semaphore, pool hoặc giới hạn ở tầng ứng dụng**.

### 4.3. Ý nghĩa các giá trị

| Prefetch | Hệ quả thường gặp | Lưu ý |
| ---: | --- | --- |
| `1` | Mỗi consumer chỉ giữ khoảng một delivery chưa ACK | Có lợi với task chậm/không đồng đều; có thể giới hạn throughput khi RTT lớn |
| `2–8` | Có chút pipeline, nhưng không giữ nhiều message | Mốc thử nghiệm tốt cho tác vụ nặng và payload lớn |
| `10–50` | Pipeline nhiều hơn | Cần đo RAM, fairness, xử lý lâu và downstream |
| `100–300` | Có thể tối ưu thông lượng với tác vụ ngắn, đồng đều | Không mặc định đúng cho mọi workload |
| `0` | **Không giới hạn** theo QoS của AMQP | Nguy cơ quá nhiều Unacked; một số queue có giới hạn riêng |

**Các dải ở bảng là mức thử nghiệm để hình dung, không phải cấu hình bắt buộc.** Ví dụ quorum queue có giới hạn prefetch nội bộ tối đa **2.000** theo tài liệu RabbitMQ hiện hành, dù ứng dụng yêu cầu nhiều hơn. Đặt prefetch cực cao không làm throughput tăng tuyến tính và có thể đẩy rủi ro về phía client.

### 4.4. `basic.get` không được bảo vệ bằng prefetch

Đừng dùng:

```java
channel.basicQos(1);
GetResponse first = channel.basicGet(queue, false);
GetResponse second = channel.basicGet(queue, false);
```

rồi giả định lời gọi thứ hai chắc chắn bị chặn vì first chưa ACK. RabbitMQ **không áp dụng QoS prefetch cho `basic.get`**, ngay cả khi `autoAck=false`.

Nếu cần worker liên tục và có prefetch, dùng **long-lived `basic.consume`** hoặc Spring `@RabbitListener`; nếu cố dùng pull API, ứng dụng phải tự giới hạn số delivery giữ Unacked.

### 4.5. Thay đổi prefetch khi đang có inflight

`basicQos` có thể được điều chỉnh trong một số triển khai khi ứng dụng đang hoạt động, nhưng **credit và delivery đã bay qua mạng** tạo ra race tự nhiên. Sau khi hạ prefetch, trong chốc lát consumer vẫn có thể giữ nhiều Unacked hơn giá trị mới.

Do vậy **giảm prefetch không đồng nghĩa hủy/tự động requeue các delivery đã được giao**. Nếu cần thay đổi cấu trúc lớn, rolling restart/drain có kiểm soát thường dễ kiểm chứng hơn.

## 5. Prefetch lớn hay nhỏ: so sánh trên nhiều trục

| Yêu cầu | Prefetch thấp | Prefetch cao |
| --- | --- | --- |
| Tác vụ xử lý cực nhanh, RTT cao | Có thể thiếu message để làm liên tục | Có thể tăng throughput |
| Tác vụ chậm, thời gian xử lý lệch lớn | **Giảm delivery bị giữ ở consumer chậm** | Dễ hoarding, queue Ready giảm nhưng vẫn nghẽn |
| Message rất lớn | Giới hạn bộ nhớ body trong client | Heap/memory pressure cao |
| Muốn cân bằng giữa fast/slow instances | Thường tốt hơn | Dễ lệch lô cấp trước |
| Cần xử lý theo thứ tự chặt | Có lợi nếu đồng thời giới hạn consumer/business task | Có thể tăng disorder khi có worker song song |
| Network latency cao, công việc nhỏ | Có thể làm giảm throughput | Có thể che RTT nhờ pipeline |
| Một consumer phụ thuộc DB chậm | Ít pending trên consumer đó | Nhiều Unacked không thể chuyển ngay cho worker khác |
| Broker/cluster chịu tải cao | Ít buffering client, nhưng có thể nhiều lượt ACK/dispatch | Nhiều Unacked, memory và recovery burst |
| Muốn nhanh có message tiếp sau ACK | Cần ACK để mở credit | Có thể đã prefetch message tiếp theo |

**Không có cấu hình “prefetch=1 cho mọi production”.** Đây là lựa chọn thường hữu ích khi task xử lý không đồng đều, nhưng có thể giảm throughput của consumer xử lý rất nhanh và mạng có độ trễ. Hãy benchmark với workload thật.

### Ví dụ định lượng về hoarding

```text
Queue có 100 message.
2 consumers A nhanh, B chậm.
Prefetch = 50.

Có thể có:
  A đã được giao 50 → xử lý xong sau khoảng 1 giây
  B đã được giao 50 → xử lý xong sau nhiều giây

Ready = 0 dù A có thể đang nhàn.
Không thể tự chuyển 49 message Unacked của B sang A.

Nếu prefetch = 1:
  B giữ tối đa khoảng 1 message.
  A ACK nhanh và tiếp tục nhận phần backlog còn Ready.
```

Tình huống trên giả định lịch cấp message đủ để hai consumer nhận các lô lớn. Số message thực tế có thể khác do thứ tự đăng ký, callback scheduling và trạng thái broker; **điểm cần quan sát là Unacked per consumer**, không phải chia đúng 50/50.

## 6. Phân biệt điều tiết delivery với điều tiết business concurrency

Một cấu hình có thể có:

```text
RabbitMQ:
  consumers = 4
  prefetch per consumer = 20
  tổng Unacked tiềm năng ≈ 80

Ứng dụng:
  business worker pool = 6 threads
  DB connection pool = 4 connections
  external API concurrency = 3
```

Thực tế số tác vụ nghiệp vụ đồng thời có thể bị giới hạn ở **3** vì external API, dù broker đã cấp 80 message và business pool có 6 threads.

### 6.1. Chuỗi hàng chờ

```mermaid
flowchart LR
    Q["RabbitMQ queue<br/>Ready"] --> P["Consumer deliveries<br/>Unacked / Prefetch"]
    P --> CQ["Client / executor queue<br/>Pending tasks"]
    CQ --> W["Business worker slots"]
    W --> DB["DB pool / HTTP API<br/>downstream capacity"]
```

Nếu consumer callback nhận message rồi gửi ngay vào **executor có queue vô hạn**, backlog có thể bị chuyển từ **broker queue** vào **JVM memory**. RabbitMQ có thể hiện Ready gần 0 nhưng Unacked rất cao; service chậm vẫn không được cứu.

**Ba giới hạn riêng cần phối hợp:**

1. **Consumer count:** có bao nhiêu subscription nhận delivery.
2. **Prefetch:** mỗi subscription giữ tối đa bao nhiêu delivery chưa ACK.
3. **Business concurrency:** cho phép bao nhiêu xử lý nghiệp vụ hoạt động (thêm giới hạn riêng cho DB/HTTP).

### 6.2. Mẫu bounded workload

Nếu chọn delegate callback sang worker pool:

```text
prefetch per consumer = 4
business executor slots toàn JVM = 8
bounded pending task capacity = 0..8
DB connections dành cho consumer = 6
HTTP downstream max concurrency = 4
```

Cần chắc rằng **tổng message đang được giao + đang xếp hàng** không vượt giới hạn thiết kế, đặc biệt nếu một JVM có nhiều consumer. Một `newFixedThreadPool(8)` đơn độc không đủ vì executor cố định của Java có thể chứa hàng đợi nội bộ **không giới hạn**.

Đặt **semaphore trước khi submit**, hoặc dùng `ThreadPoolExecutor` với bounded queue, rejection policy an toàn, prefetch vừa đủ và xử lý ACK đúng channel.

### 6.3. Khi thread xử lý khác thread callback

RabbitMQ Java client cho phép ACK một delivery đơn lẻ từ thread khác trong hoàn cảnh sử dụng phù hợp, nhưng:

- ACK/NACK trên **đúng channel đã nhận** và **đúng delivery tag**.
- Với các worker hoàn tất không theo thứ tự, **không dùng `multiple=true`** vì có thể ACK cả message chưa xử lý.
- Tránh chia sẻ một channel để **publish đồng thời** từ nhiều threads.
- Quản lý channel lifetime khi task chạy lâu, cancellation, shutdown và reconnect.
- Khi channel mất trước ACK, delivery có thể redeliver: business logic phải **idempotent**.

Nếu chưa cần async processing, xử lý **inline rồi ACK** ngay trong callback thường đơn giản và ít lỗi hơn.

## 7. Tính mức song song cần thiết khi task nhanh/chậm trộn lẫn

### 7.1. Little's Law là một ước tính khởi đầu

Nếu một service xử lý trung bình `λ` message/giây, mỗi task chiếm worker trung bình `W` giây, số task xử lý đồng thời cần có xấp xỉ:

\[
L \approx \lambda \times W
\]

Ví dụ:

```text
Cần xử lý 25 message/giây.
70% message nhanh, mỗi message mất 30 ms.
30% message chậm, mỗi message mất 600 ms.

W trung bình
  = 0,70 × 0,030 + 0,30 × 0,600
  = 0,201 giây/message

L ≈ 25 × 0,201 ≈ 5,025
```

Cần **ít nhất khoảng 6 task slots** để có cơ hội đạt mục tiêu trong điều kiện lý tưởng, trước khi tính headroom, p95/p99 và giới hạn downstream.

### 7.2. Tác vụ ít nhưng chậm có thể chiếm phần lớn worker time

```text
Workload 25/s:
  nhanh: 17,5/s × 0,03s = 0,525 slot trung bình
  chậm: 7,5/s × 0,60s = 4,500 slot trung bình
  tổng                    = 5,025 slots

Chỉ 30% message chậm nhưng tiêu thụ
khoảng 4,5 / 5,025 ≈ 89,6% worker-time.
```

**Kết luận:** Không thể chọn prefetch và số consumer chỉ dựa trên số message mỗi loại; phải đo **phân phối thời gian xử lý** và chi phí downstream.

### 7.3. Công thức xấp xỉ cho consumer inline

Khi mỗi consumer chỉ xử lý **một task đồng thời**, công suất lý tưởng của consumer `i` xấp xỉ:

\[
\mu_i \lesssim \frac{1}{W_i}
\]

Tổng throughput thực tế không vượt:

\[
\lambda_{\text{processed}}
\lesssim \min\left(\lambda_{\text{incoming}}, \sum_i \mu_i, \mu_{\text{downstream}}\right)
\]

Trong đó `µdownstream` là giới hạn hiệu dụng của database/API/CPU/queue. Công thức bỏ qua overhead, head-of-line blocking, mạng, phân bố task, replication và lỗi nên **chỉ là điểm khởi đầu để benchmark**.

### 7.4. Đừng chia mọi loại message vào một nhóm xử lý nếu SLA khác biệt

Nếu có hai nhóm:

- **Fast SLA:** hoàn thành trong 100 ms.
- **Slow SLA:** batch bên thứ ba có thể mất 5 giây.

Việc trộn cả hai trong cùng queue và cùng consumer pool khiến fast jobs bị chậm không chỉ vì tổng throughput, mà vì **một callback đã nhận slow job trước không thể xử lý fast job tiếp** nếu nó xử lý tuần tự.

Giải pháp kiến trúc thường tốt hơn là **phân tuyến theo loại công việc** trước khi vào queue, với pool/limits riêng.

## 8. Phân tuyến tác vụ nhanh và chậm bằng exchange/queue

### 8.1. Khi nào dùng một queue chung?

Một queue với competing consumers là hợp lý nếu:

- Task tương đối đồng đều.
- Tất cả message có SLA, retry và resource profile tương tự.
- Consumer có thể xử lý các loại event mà không cần giới hạn riêng.
- Số lượng message không quá lớn và việc lệch thời gian có thể giải quyết bằng prefetch thấp.
- Không cần thứ tự xử lý khác biệt theo từng loại.

### 8.2. Khi nào nên tách queue?

Nên cân nhắc tách khi:

- Slow jobs khiến fast jobs bị **head-of-line delay**.
- Fast và slow cần retry/DLQ, concurrency hoặc timeout khác nhau.
- Một nhóm gọi API giới hạn tốc độ, nhóm khác làm việc nội bộ rất nhanh.
- Cần scale độc lập số worker hoặc giảm tải một nhóm mà không dừng cả queue.
- Payload chậm rất lớn và cần prefetch thấp/retention dài.

Ví dụ topology:

```mermaid
flowchart LR
    P["Order / Billing Publisher"] --> X["billing.jobs<br/>topic exchange"]
    X -->|"jobs.fast.*"| F["billing.jobs.fast.q<br/>prefetch 8, concurrency 6"]
    X -->|"jobs.slow.*"| S["billing.jobs.slow.q<br/>prefetch 1, concurrency 2"]
    F --> FW["Fast worker pool<br/>DB local"]
    S --> SW["Slow worker pool<br/>External API limiter"]
    F --> FD["Fast DLQ<br/>khi lỗi"]
    S --> SD["Slow DLQ / retry tiers"]
```

Publisher chọn routing key:

```text
billing.jobs (topic exchange)

jobs.fast.validate    → billing.jobs.fast.q
jobs.fast.update      → billing.jobs.fast.q
jobs.slow.invoice-api → billing.jobs.slow.q
jobs.slow.reconcile   → billing.jobs.slow.q
```

**Lưu ý:** Những binding là **hợp đồng của hệ thống**, không nên để producer tự đổi dựa trên “đoán” công việc nào chậm ở mỗi lần chạy. Có thể tách theo event type, tenant, workload class hoặc phiên bản contract. Các queue khác nhau cũng cần owner, permission, DLX và chính sách retention cụ thể.

### 8.3. Tách queue không biến thành phân phối đúng tuyệt đối

Ngay trong queue fast vẫn có message đột ngột chậm do DB lock, GC hoặc downstream lỗi. **Prefetch, manual ACK và bounded concurrency vẫn cần thiết.** Tách queue chỉ tạo **vùng cô lập tải**; không miễn trừ hạ tầng khỏi giới hạn CPU/network/disk và quorum replication.

### 8.4. Consumer priorities không thay thế phân loại workload

RabbitMQ có **consumer priorities**: consumer ưu tiên cao thường được cấp message trước khi còn năng lực nhận, consumer ưu tiên thấp có thể chỉ nhận khi nhóm ưu tiên cao bị chặn (chẳng hạn hết prefetch credit). Điều này giúp ưu tiên một nhóm worker nhưng:

- Không tự biết message nào xử lý nhanh/chậm.
- Không tạo fairness có trọng số theo thời gian xử lý.
- Có thể khiến consumer ưu tiên thấp ít có cơ hội nhận.
- Không thay bộ giới hạn API concurrency hoặc tách queue theo SLA.

Nếu yêu cầu thứ tự chặt qua **Single Active Consumer (SAC)**, chỉ một subscription active nhận delivery tại một thời điểm; đây là cơ chế khác với competing consumers song song. Không bật SAC rồi mong nhiều fast/slow consumers xử lý đồng thời.

## 9. Java lab: so sánh consumer nhanh/chậm với prefetch 1 và 20

Lab sau chạy trên RabbitMQ cục bộ, dùng một connection và các channel riêng. Nó tạo hai queue tạm **server-named, exclusive, non-durable**, lần lượt gửi 40 message vào mỗi queue rồi đăng ký:

- Consumer **fast:** xử lý mô phỏng khoảng 20 ms/message.
- Consumer **slow:** xử lý mô phỏng khoảng 350 ms/message.
- Hai consumer dùng **manual ACK**.
- Scenario A đặt **prefetch=1**.
- Scenario B đặt **prefetch=20**.

**Kỳ vọng định tính:** Với prefetch 1, fast thường xử lý phần lớn backlog khi slow đang bận. Với prefetch 20, nếu broker cấp cho slow một lô lớn từ đầu, fast có thể rảnh sớm trong khi slow tiếp tục xử lý lô đã được giao.

### 9.1. Chuẩn bị

- RabbitMQ hoạt động ở `localhost:5672` và user có quyền khai báo queue trong vhost lab.
- Java 17+.
- Maven dependency `com.rabbitmq:amqp-client` phiên bản tương thích.

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.25.0</version>
</dependency>
```

Phiên bản trên là ví dụ phù hợp API; dùng bản được dự án duyệt và kiểm tra security advisories.

### 9.2. Chương trình Java đầy đủ

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class UnevenConsumersPrefetchLab {
    private static final int MESSAGES = 40;

    private static String subscribe(
            Channel channel,
            String queue,
            int prefetch,
            long processingMillis,
            String label,
            AtomicInteger completed,
            CountDownLatch acked) throws Exception {

        // Mỗi consumer ở một channel riêng.
        channel.basicQos(prefetch);

        DeliverCallback callback = (consumerTag, delivery) -> {
            long tag = delivery.getEnvelope().getDeliveryTag();

            try {
                // Mô phỏng một business task có tốc độ cố định.
                Thread.sleep(processingMillis);

                // Trong thực tế, ACK sau validate + DB commit.
                channel.basicAck(tag, false);
                completed.incrementAndGet();
                acked.countDown();

            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                // Ví dụ lab: đưa lại queue nếu chưa ACK.
                // Production cần retry có giới hạn và backoff.
                channel.basicNack(tag, false, true);
            }
        };

        return channel.basicConsume(
                queue, false, callback,
                consumerTag ->
                        System.out.println(label + " cancelled"));
    }

    private static void runScenario(
            Connection connection, int prefetch) throws Exception {

        try (Channel publisher = connection.createChannel();
             Channel fast = connection.createChannel();
             Channel slow = connection.createChannel()) {

            // Queue tạm; connection này sở hữu.
            String queue = publisher.queueDeclare(
                    "", false, true, false, null).getQueue();

            // Đưa dữ liệu vào TRƯỚC khi đăng ký consumers,
            // giảm nhiễu từ thời điểm publish.
            publisher.confirmSelect();

            for (int i = 0; i < MESSAGES; i++) {
                byte[] body = ("job-" + i)
                        .getBytes(StandardCharsets.UTF_8);

                // Default exchange route theo tên queue.
                publisher.basicPublish(
                        "", queue, true, null, body);
            }

            publisher.waitForConfirmsOrDie(10_000);

            AtomicInteger fastDone = new AtomicInteger();
            AtomicInteger slowDone = new AtomicInteger();
            CountDownLatch acked = new CountDownLatch(MESSAGES);

            long start = System.nanoTime();

            // Đăng ký fast rồi slow, mỗi bên channel riêng.
            String fastTag = subscribe(
                    fast, queue, prefetch, 20,
                    "fast", fastDone, acked);

            String slowTag = subscribe(
                    slow, queue, prefetch, 350,
                    "slow", slowDone, acked);

            boolean completed = acked.await(60, TimeUnit.SECONDS);

            long elapsedMs =
                    TimeUnit.NANOSECONDS.toMillis(
                            System.nanoTime() - start);

            System.out.println(
                    "prefetch=" + prefetch
                    + " fast=" + fastDone.get()
                    + " slow=" + slowDone.get()
                    + " completed=" + completed
                    + " elapsedMs=" + elapsedMs);

            if (!completed) {
                // Không xóa queue đang có message quan trọng.
                // Đây là queue tạm của lab; đóng channel/connection
                // sẽ kích hoạt redelivery/cleanup theo lifecycle.
                throw new IllegalStateException(
                        "Lab scenario timed out");
            }

            fast.basicCancel(fastTag);
            slow.basicCancel(slowTag);
        }
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        // guest/guest loopback nếu broker cho phép.
        // Production: vhost, TLS, credentials từ cấu hình an toàn.

        try (Connection connection =
                     factory.newConnection("uneven-prefetch-lab")) {
            runScenario(connection, 1);
            runScenario(connection, 20);
        }
    }
}
```

### 9.3. Cách đọc kết quả

Không kỳ vọng mọi máy đều in đúng cùng một phân bố. Một dạng kết quả **minh họa** có thể là:

```text
prefetch=1  fast=37 slow=3  completed=true elapsedMs=...
prefetch=20 fast=20 slow=20 completed=true elapsedMs=...
```

Đây là **ví dụ kết quả có thể xảy ra**, không phải số đo đã chạy và không phải cam kết RabbitMQ sẽ phân phối đúng 37/3 hoặc 20/20. Tùy thời điểm consumer đăng ký và tốc độ xử lý, kết quả thực có thể khác.

**Điều cần quan sát:**

1. Tổng `fast + slow` bằng 40 khi mọi message đã được ACK.
2. Prefetch 1 có xu hướng cho fast nhiều cơ hội lấy thêm việc sau mỗi ACK.
3. Prefetch 20 có thể khiến slow giữ nhiều message sớm, làm tổng thời gian kết thúc chậm hơn.
4. Nếu consumer nhanh hết việc nhưng `messages_unacknowledged` còn cao ở consumer chậm, đó là dấu hiệu hoarding.
5. Cần chạy lại nhiều lần để rút ra phân phối và latency thực tế.

**Tại sao lab không dùng durable/quorum queue?** Vì bài tập này đo cơ chế phân phối và prefetch, không đo replication. Queue tạm non-durable giúp tránh đụng message thật. Hãy benchmark lại trên **queue type production** nếu mục tiêu là chọn cấu hình vận hành.

### 9.4. Không biến Sleep thành bài benchmark duy nhất

`Thread.sleep` mô phỏng thời gian chờ nhưng không mô phỏng đúng:

- Pool connections của database.
- API rate limits, 429, timeout và circuit breaker.
- CPU-bound cost và garbage collection.
- Network RTT tới broker.
- Quorum replication hoặc disk alarms.
- Sự khác biệt message size, schema, redelivery.

Sau khi hiểu hiện tượng bằng lab, hãy **đo trên workload thử nghiệm đại diện** chứ không copy kết quả mô phỏng làm SLA.

## 10. Java production pattern: giới hạn business task khác prefetch

Giả sử ứng dụng phải xử lý việc chậm qua HTTP API và muốn giữ **tối đa bốn task** đang chạy. Một consumer có thể nhận nhiều delivery nhưng callback không được submit vô hạn vào executor.

### 10.1. Mẫu bounded executor bằng semaphore

```java
import com.rabbitmq.client.Channel;

import java.io.IOException;
import java.util.Objects;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;

public final class BoundedConsumerPattern {
    @FunctionalInterface
    public interface JobProcessor {
        // Triển khai thật phải validate, idempotent và commit DB.
        void processIdempotently(byte[] body) throws Exception;
    }

    private final JobProcessor processor;

    private final ExecutorService businessPool =
            Executors.newFixedThreadPool(4);

    private final Semaphore slots = new Semaphore(4);

    public BoundedConsumerPattern(JobProcessor processor) {
        // Bắt buộc cấp nghiệp vụ thật khi tạo consumer.
        this.processor = Objects.requireNonNull(processor);
    }

    public void register(Channel channel) throws IOException {
        channel.basicQos(4);

        channel.basicConsume(
                "billing.jobs.q",
                false,
                (consumerTag, delivery) -> {
                    long tag = delivery.getEnvelope().getDeliveryTag();

                    try {
                        // Chặn callback khi hết business credit.
                        slots.acquire();
                    } catch (InterruptedException interrupted) {
                        Thread.currentThread().interrupt();
                        channel.basicNack(tag, false, true);
                        return;
                    }

                    try {
                        businessPool.submit(() -> {
                            boolean success = false;

                            try {
                                // Chỉ trở về sau DB commit thật.
                                processor.processIdempotently(
                                        delivery.getBody());
                                success = true;
                            } catch (Exception failure) {
                                logFailure(failure);
                            } finally {
                                try {
                                    if (success) {
                                        channel.basicAck(tag, false);
                                    } else {
                                        // Chỉ dùng nếu đã có DLX/DLQ
                                        // hoặc chủ đích loại message.
                                        channel.basicNack(
                                                tag, false, false);
                                    }
                                } catch (IOException ackFailure) {
                                    logFailure(ackFailure);
                                } finally {
                                    slots.release();
                                }
                            }
                        });
                    } catch (RejectedExecutionException stopping) {
                        slots.release();
                        channel.basicNack(tag, false, true);
                    }
                },
                consumerTag ->
                        System.out.println("Consumer cancelled: "
                                + consumerTag));
    }

    private void logFailure(Exception failure) {
        System.err.println(failure.getMessage());
    }
}
```

**Ví dụ này là khung giải thích thuật toán điều tiết, chưa phải production-ready code.** Ứng dụng phải cung cấp một `JobProcessor` thực thi nghiệp vụ với transaction/idempotency thực tế; không thay bằng thao tác in log rồi ACK. Khi vận hành cần thêm graceful shutdown, worker cancellation, timeout, policy retry/DLQ, circuit breaker và metric.

### 10.2. Những chi tiết quyết định tính đúng

- `basicQos(4)` giới hạn **broker-side Unacked per consumer**.
- `Semaphore(4)` giới hạn số **task đã được nhận vào executor**; callback chờ khi hết permit.
- Không dùng một `newFixedThreadPool(4)` không kèm gate vì executor có queue chờ không giới hạn.
- `basicAck(tag, false)` ACK một delivery trên **channel đã nhận**.
- **Không dùng `multiple=true`** nếu nhiều tasks kết thúc không theo thứ tự.
- Nếu channel mất trước ACK, message có thể redeliver. Consumer phải idempotent.
- Callback bị chặn có thể ảnh hưởng dispatch trong cùng channel; nếu nhiều consumers, nên dùng channel riêng hoặc framework container phù hợp.
- Khi application shutdown, **cancel consumer trước, đợi tasks hoàn thành, rồi đóng channel/connection**. `basicCancel` không tự ACK/requeue những message đã được giao.

### 10.3. Một anti-pattern

```java
// KHÔNG dùng làm giải pháp backpressure.
ExecutorService pool = Executors.newFixedThreadPool(8);

channel.basicConsume(
        "billing.jobs.q", false,
        (tag, delivery) -> pool.submit(
                () -> expensiveWork(delivery.getBody())),
        tag -> {});
```

Đoạn trên **thiếu ACK**, và `newFixedThreadPool` có queue vô hạn. Nếu prefetch lớn hoặc có nhiều consumer, body/message state có thể bị giữ lâu trong JVM; khi crash, hàng loạt delivery Unacked có thể redeliver. Chỉ “8 threads” không đủ bảo vệ hệ thống.

## 11. Spring AMQP: cấu hình khi thời gian xử lý lệch nhau

### 11.1. SimpleMessageListenerContainer (SMLC)

SMLC dùng consumer threads riêng và hàng đợi nội bộ giữa client dispatcher với listener. Cấu hình Spring Boot ví dụ:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    listener:
      type: simple
      simple:
        concurrency: 2
        max-concurrency: 4
        prefetch: 1
        acknowledge-mode: auto
        default-requeue-rejected: false
```

Ý nghĩa:

- `concurrency: 2`: bắt đầu hai consumer cho listener.
- `max-concurrency: 4`: có thể tăng đến bốn theo thuật toán của SMLC khi tải phù hợp.
- `prefetch: 1`: mỗi consumer giữ tối đa khoảng một delivery chưa ACK, giúp giảm giữ lô message trên consumer chậm.
- `acknowledge-mode: auto` ở **Spring container**: container thường ACK khi listener hoàn tất thành công, **không giống AMQP autoAck=true**.
- `default-requeue-rejected: false`: khi listener thất bại, container thường reject không requeue; muốn giữ message lỗi phải có DLX/queue đích hợp lệ.

**Đây chỉ là cấu hình khởi đầu cho workload không đồng đều, không phải default tối ưu.** Có thể tăng prefetch từ 1 lên 2, 4, 8 và đo throughput/latency; đồng thời phải quan sát DB/API.

### 11.2. Listener xử lý đồng bộ trước khi trả về

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingJobListener {

    private final BillingJobService service;

    public BillingJobListener(BillingJobService service) {
        this.service = service;
    }

    @RabbitListener(queues = "billing.jobs.q")
    public void onMessage(String rawJson) {
        // Service phải validate và COMMIT transaction trước return.
        // Nếu lỗi phải throw exception cho container.
        service.processIdempotently(rawJson);
    }
}
```

`BillingJobService` là business service do ứng dụng triển khai, có transaction và dedupe theo event ID. Không tự `runAsync` rồi return ngay trong Spring `AUTO` nếu container không được cấu hình để chờ kết quả async: message có thể bị ACK trước khi business task hoàn thành.

### 11.3. DirectMessageListenerContainer (DMLC)

DMLC invoke listener trên **RabbitMQ Java client dispatch thread**, không dùng cùng dedicated consumer thread model như SMLC. Concurrency được cấu hình theo **consumers per queue**:

```yaml
spring:
  rabbitmq:
    listener:
      type: direct
      direct:
        consumers-per-queue: 2
        prefetch: 1
        acknowledge-mode: auto
```

Nếu DMLC nghe **ba queue** với `consumers-per-queue=2`, có thể tạo **sáu consumer subscriptions**. Điều này không phải bảo đảm có sáu OS threads chuyên dụng.

SMLC hỗ trợ `concurrency="2-4"` như min–max cho các consumers, nhưng DMLC dùng `consumersPerQueue` là số nguyên; **không copy cú pháp 2-4 sang DMLC**.

### 11.4. Auto-scale consumer khác auto-scale business resources

Nếu SMLC tự tăng consumer từ 2 lên 4, số tác vụ có thể gọi DB đồng thời **tăng**. Trong hệ thống chỉ có ba DB connections dành cho Billing, việc tăng consumer có thể làm **thời gian chờ DB tăng**, không tăng throughput.

Để vận hành:

1. Chọn concurrency theo downstream capacity.
2. Giới hạn số replica ở toàn deployment.
3. Theo dõi active tasks và DB pool wait time.
4. Không để autoscaling chỉ phụ thuộc queue depth mà bỏ qua API rate limit.
5. Nếu có external API giới hạn 10 calls/s, dùng rate limiter hoặc bulkhead **toàn bộ các instance** khi cần.

### 11.5. Prefetch mặc định của framework có thể cao

Spring AMQP đã dùng default prefetch **250** trong nhiều phiên bản từ 2.0, tối ưu một số workload có throughput cao. Với message lớn hoặc consumer xử lý chậm không đồng đều, mặc định đó có thể quá cao.

**Không phụ thuộc vào default**: cấu hình `prefetch` tường minh, kiểm tra effective value qua listener container và broker management, đặc biệt nếu `batchSize` hoặc `messagesPerAck` có thể làm prefetch được nâng lên để đáp ứng cơ chế ack theo batch.

## 12. Khi nào tăng consumer, khi nào tăng prefetch?

Một cách nhìn rất hữu ích là phân biệt **consumer thiếu việc** với **consumer làm việc chậm**.

| Quan sát | Giả thuyết | Thay đổi nên thử |
| --- | --- | --- |
| Ready lớn, consumer capacity thấp, CPU/DB còn dư | Chưa đủ consumers/credit để lấy việc | Tăng consumer hoặc prefetch có đo đạc |
| Ready lớn, CPU đã sát 100% | CPU-bound bottleneck | Tối ưu code, scale CPU/instances, không chỉ prefetch |
| Ready lớn, DB wait cao | Database pool/locking bottleneck | Giảm concurrency, tối ưu DB, bulkhead |
| Ready thấp, Unacked cao, một worker chậm | Prefetch giữ message, xử lý lâu | Hạ prefetch, xem phân bố per consumer |
| Ready thấp, Unacked thấp, delivery rate nhỏ | Publisher ít message hoặc route sai | Kiểm tra publish/routing, không tăng consumers |
| ACK rate ổn nhưng business p99 xấu | Head-of-line hoặc downstream tail latency | Tách queue theo workload, giới hạn slow tasks |
| Redelivery/requeue rate tăng | Task lỗi/callback timeout/shutdown | Retry/DLX, idempotency, điều tra nguyên nhân |
| Fast workers idle, slow workers có nhiều Unacked | Prefetch hoarding | Hạ prefetch, tăng workload isolation |
| Quorum queue leader CPU bão hòa | Giới hạn xử lý queue/replication | Cân nhắc partition queues, hạ tầng và data model |

### 12.1. Consumer capacity không phải throughput

RabbitMQ Management UI có metric **consumer capacity** (tên cũ: *consumer utilisation*) cho queue. Nó đo **tỷ lệ thời gian queue có thể deliver ngay tới consumers**.

Theo tài liệu RabbitMQ:

- Nếu thấp hơn 100%, có thể cần thêm consumer, giảm thời gian xử lý hoặc tăng prefetch.
- Nếu bằng 100% khi queue không có traffic nhưng consumer đang online, điều đó không có nghĩa hệ thống đã đạt throughput cực đại.
- Nếu không có consumer, giá trị là 0%.
- Nó là **gợi ý**, không phải SLA, không đo trực tiếp CPU, không tự kết luận database nhanh hay chậm.

Đừng dùng một mình metric này để autoscale: kết hợp `messages_ready`, `messages_unacknowledged`, ACK rate, p95/p99 business latency và downstream saturation.

### 12.2. Prefetch thấp có thể giảm throughput nếu RTT chiếm ưu thế

Với task rất ngắn, ACK sau mỗi delivery có thể tạo chỗ trống nhưng message tiếp theo phải đi qua mạng. Prefetch 1 khiến worker chờ giao tiếp nhiều hơn. Khi RTT cao và xử lý chỉ 1–2 ms, prefetch 10/50/100 có thể cải thiện pipeline.

**Mục tiêu tối ưu không phải fairness bằng mọi giá.** Mục tiêu là **throughput và p99 latency của nghiệp vụ** trong giới hạn CPU, DB, API, memory, recovery và dữ liệu quan trọng.

## 13. Tác vụ chậm có thể cần timeout riêng

### 13.1. Phân biệt timeout nghiệp vụ và timeout ACK

Nếu một HTTP call mất hơn 15 phút, cần phân biệt:

- **HTTP timeout:** thời gian gọi downstream được chờ tối đa.
- **Business processing timeout:** thời gian cho phép của cả tác vụ.
- **RabbitMQ consumer acknowledgement timeout:** thời gian delivery có thể giữ Unacked theo queue type/version/configuration.
- **Publisher confirm timeout:** hoàn toàn khác, áp dụng phía gửi.

Trong RabbitMQ 4.3+, tài liệu hiện hành giới hạn **delivery acknowledgement timeout cho quorum queues** (trong các phiên bản cũ cơ chế có phạm vi khác). Khi timeout, với AMQP 0-9-1 consumer có thể bị **cancel** nếu hỗ trợ thông báo, hoặc channel bị đóng với lỗi `PRECONDITION_FAILED`; message chưa ACK được đưa lại queue để giao lại.

**Không phải cứ prefetch=1 là được xử lý vô thời hạn.** Một message rất chậm có thể vượt timeout, bị redeliver và tạo duplicate khi nghiệp vụ cũ vẫn đang thực hiện ở một nơi khác.

### 13.2. Không tăng timeout vô hạn chỉ để giữ một job nhiều giờ

Với job 1–3 giờ, cân nhắc:

- Chia job thành các bước nhỏ có checkpoint.
- Giữ trạng thái tiến độ trong database/workflow engine.
- Consumer xác nhận một command khởi tạo công việc sau khi đã lưu trạng thái an toàn, còn job dài được thực thi ngoài delivery lifecycle phù hợp.
- Xử lý idempotency theo job/event ID.
- Thiết kế cơ chế lease/heartbeat ở tầng nghiệp vụ thay vì sử dụng ACK timeout làm lock nghiệp vụ.

Nếu bắt buộc xử lý dài ngay trong delivery, cần chỉnh timeout phù hợp theo RabbitMQ version và kiểm thử failover/recovery. Nhưng **timeout lớn không giải quyết hệ thống bị nghẽn**.

### 13.3. Quorum queue delivery limit

Quorum queue có thể giới hạn số lần giao lại. Nếu consumer liên tục `basicNack(requeue=true)`, khi chạm `delivery-limit` message có thể được dead-letter hoặc discard tùy cấu hình.

Không nên đặt `requeue=true` cho mọi lỗi và mong RabbitMQ tự có exponential backoff. Hệ thống phải có retry policy, DLX/DLQ và cảnh báo rõ ràng.

## 14. Lỗi tạm thời: xử lý thế nào để không gây requeue storm?

Nếu API Invoice ngừng hoạt động 2 phút, mọi consumer nhận message đều có thể thất bại. Hành vi:

```text
deliver → HTTP timeout → nack(requeue=true)
        → deliver → HTTP timeout → nack(requeue=true)
        → ...
```

có thể gây **requeue storm**, tạo nhiều network/CPU và tiếp tục áp lực lên API đã yếu.

### 14.1. Phân loại lỗi

| Loại lỗi | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| **Permanent** | JSON sai schema, dữ liệu không thể xử lý | NACK `requeue=false` tới DLX/DLQ nếu cấu hình |
| **Transient ngắn** | Một request timeout hiếm gặp | Retry có giới hạn/backoff, có thể requeue nếu quản lý tốt |
| **Transient kéo dài** | Database/API mất kết nối nhiều phút | Tạm giảm/cancel consumer, circuit breaker, retry có delay |
| **Resource saturation** | DB pool cạn, 429 rate limit | Giảm concurrency, limiter, điều chỉnh rate, không requeue nóng |
| **Unknown business outcome** | Đã gửi payment request nhưng mất response | Đối soát/idempotency key, không phát lặp side effect bừa bãi |
| **Broker/channel failure** | Connection rớt trước ACK | Recovery, redelivery, business idempotency |

### 14.2. Retry queue cần topology hợp lệ

Một mô hình:

```mermaid
flowchart LR
    Q["billing.jobs.q"] -->|"nack requeue=false"| DLX["Retry/DLX exchange"]
    DLX --> RET["billing.retry.30s.q<br/>TTL + DLX quay lại"]
    RET --> MAIN["billing.jobs.q"]
    MAIN -->|"quá giới hạn số lần thử"| DEAD["billing.jobs.dlq"]
```

Đây chỉ là **luồng logic**: phải triển khai exchange/binding, dead-letter-routing-key, TTL, retry count và DLQ đúng thực tế. Một `basicNack(requeue=false)` chỉ đưa message sang DLX **nếu queue có cấu hình**, và chỉ vào queue đích khi DLX thực sự route được. Nếu không, message có thể bị discard.

### 14.3. Consumer không khỏe nên giảm nhận thêm

Nếu downstream hỏng hoàn toàn, một consumer có thể **cancel subscription có kiểm soát**, giảm số worker hoặc mở circuit breaker để không tiếp tục nhận vô hạn. RabbitMQ docs khuyến nghị consumer không thể xử lý vì dependency unavailable nên thể hiện trạng thái đó rõ ràng.

**Quan trọng:** `basicCancel` ngừng các delivery **mới** nhưng **không tự ACK, NACK hoặc requeue** những delivery đã được giao trước đó. Cần xử lý/drain message Unacked, hoặc đóng channel nếu chấp nhận broker requeue khi kết nối kết thúc; đồng thời bảo vệ idempotency.

## 15. Thứ tự xử lý và fairness không phải một mục tiêu

Một queue có hai consumer có thể deliver message theo thứ tự, nhưng **thứ tự hoàn tất** phụ thuộc thời gian xử lý.

Ví dụ:

```text
Queue có:
  order-1001 event version 1
  order-1001 event version 2

Consumer B (chậm): nhận v1, xử lý 2 giây.
Consumer A (nhanh): nhận v2, xử lý 20 ms.

Version 2 có thể commit trước version 1.
```

Nếu nghiệp vụ yêu cầu thứ tự per `orderId`, có thể:

1. Dùng **một consumer xử lý tuần tự** với `prefetch=1`, chấp nhận throughput thấp hơn.
2. Dùng **Single Active Consumer** để bảo đảm chỉ một consumer nhận delivery tại một thời điểm, nhưng vẫn phải tránh async parallel processing nếu cần thứ tự hoàn tất.
3. Partition queues theo khóa nghiệp vụ (ví dụ stable hash của `orderId`) và serialize trong mỗi partition.
4. Dùng version/sequence và cập nhật DB có điều kiện để phát hiện event cũ.
5. Kết hợp idempotency và retry khi requeue làm thay đổi thứ tự.

**Một consumer + prefetch=1** cũng chưa tự bảo đảm toàn bộ luồng distributed business exactly-once; publish từ nhiều producers, redelivery và những transaction ngoài broker vẫn có thể thay đổi kết quả quan sát.

## 16. Queue type, replication và giới hạn tài nguyên

### 16.1. Quorum queue có tính chất độ bền nhưng không sửa backlog

Quorum queue replicate message theo majority. Khi consumer chậm:

- Queue vẫn cần giữ backlog Ready và Unacked.
- Broker cần xử lý thêm storage/replication log.
- Publisher confirms và consumer acknowledgements vẫn cần thiết.
- Mất leader hoặc majority có thể làm latency/availability thay đổi.
- Prefetch thấp giúp giảm message bị giữ ở consumer chậm, nhưng không tự tăng công suất DB.

RabbitMQ hiện hành có **prefetch cap cho quorum queue**, để tránh tình trạng giữ lượng delivery không giới hạn ảnh hưởng Raft log. Không mặc định áp cơ chế cap đó cho tất cả queue types.

### 16.2. Một queue không scale vô hạn bằng cách thêm consumer

Nếu queue leader/broker core là nút cổ chai, thêm 100 consumer có thể chỉ tăng số connections/channels và overhead. RabbitMQ docs lưu ý một queue đơn lẻ bị giới hạn bởi năng lực xử lý của một core/leader trong nhiều trường hợp; tăng song song mạnh có thể cần **nhiều queues/partitions**, hoặc RabbitMQ Streams cho workload phù hợp.

**Không phân mảnh mù quáng:** thêm queues làm tăng routing/ownership, retry, monitoring và yêu cầu thứ tự; phải chọn partition key và quản lý scaling.

### 16.3. Backlog chính là bộ đệm có chi phí

Để giảm mất message và tránh broker hết disk/memory:

- Tạo quota/TTL/max-length **có chủ đích** theo SLA, không dùng để âm thầm drop event quan trọng.
- Giám sát disk/memory alarms và publisher flow control.
- Giữ publisher outbox để có thể chậm phát khi downstream không theo kịp.
- Hạn chế tổng consumer count và in-flight.
- Đảm bảo DLQ/retry queue cũng có capacity, retention và owner.
- Không tăng prefetch chỉ để làm `messages_ready` đẹp hơn trên dashboard; điều đó chỉ chuyển backlog sang Unacked.

## 17. Quan sát: không dùng một chỉ số để kết luận

### 17.1. Dashboard tối thiểu

| Chỉ số | Ý nghĩa | Điều cần chú ý |
| --- | --- | --- |
| `messages_ready` | Message chưa được deliver | Tăng khi consumer không theo kịp |
| `messages_unacknowledged` | Message đã giao nhưng chưa ACK | Cao với Ready thấp → có thể prefetch hoarding hoặc task chậm |
| Consumer count | Số subscription | Không bằng số business threads |
| **Consumer capacity** | Phần thời gian queue có thể deliver ngay | Gợi ý nên tăng consumer/prefetch hoặc rút ngắn xử lý |
| Deliver rate | Tốc độ broker cấp delivery | Không chứng minh business commit |
| ACK rate | Tốc độ consumer xác nhận | Có thể khác tốc độ producer |
| Redelivery/requeue rate | Tỷ lệ message được giao lại | Cao khi lỗi, timeout, requeue loop |
| DLX/DLQ rate | Message lỗi rời queue chính | Cần owner và phân loại |
| Active worker count | Số business task đang thực thi | Phải instrument tại ứng dụng |
| Executor pending depth | Task đang chờ trong JVM | Cao là backpressure nội bộ thiếu |
| DB pool wait/p95 | Thời gian đợi database | Bottleneck downstream |
| HTTP timeout/rate limit | Tình trạng dịch vụ phụ thuộc | Cần limiter/breaker |
| End-to-end p95/p99 | Thời gian từ publish tới business complete | Mục tiêu SLA thực tế |
| Payload bytes / heap/GC | Chi phí memory | Prefetch cao + message lớn dễ tăng RAM |
| Channel errors/consumer cancels | Có bị timeout/unknown delivery tag? | Có thể tạo redelivery bất ngờ |

### 17.2. Lệnh RabbitMQ CLI cơ bản

Trên node/container quản trị với quyền phù hợp:

```bash
rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged consumers

rabbitmqctl list_consumers -p /

rabbitmqctl list_channels \
  connection number consumer_count messages_unacknowledged

rabbitmqctl list_connections name user vhost state channels
```

Tùy phiên bản, một số field CLI thay đổi; dùng `rabbitmqctl help` để đối chiếu môi trường thực tế. Trên Management UI, xem **Queues and Streams**, consumers, Ready/Unacked, delivery/ack rates và consumer capacity.

### 17.3. Đo số message đã giao cho từng consumer

Broker có thể hiển thị consumer tag/prefetch/Unacked tùy phiên bản/plugin, nhưng để phân tích một consumer chậm, **log hoặc metrics ở ứng dụng** có thể dễ hơn:

```text
consumerTag=billing-fast-1
processedCount=905
activeTasks=1
inflightMessages=1
processingP95Ms=42

consumerTag=billing-slow-1
processedCount=93
activeTasks=1
inflightMessages=16
processingP95Ms=4200
```

Đây là dữ liệu **giả định minh họa**, không phải metric RabbitMQ tự trả nguyên dạng. Đối chiếu giá trị inflight, ACK rate và thời gian xử lý để kiểm tra giả thuyết hoarding.

## 18. Quy trình tuning có kiểm soát

### Bước 1 — Xác định hiện tượng

Ghi lại:

- Tổng Ready/Unacked.
- Số consumer và prefetch hiện có.
- Thời gian xử lý p50/p95/p99 theo từng message type.
- Throughput incoming/outgoing.
- DB/API pool capacity và saturation.
- Loại queue (classic/quorum), kích thước message, số replicas.

Không thay nhiều thông số cùng lúc khi chưa biết bottleneck.

### Bước 2 — Phân loại workload

Nếu 10% message mất 10 giây trong khi 90% message mất 10 ms, kiểm tra **tính phù hợp của một queue chung**. Cân nhắc route slow jobs sang queue có concurrency riêng trước khi cố tune một prefetch chung.

### Bước 3 — Hạ prefetch để giải phóng cơ hội cho worker nhanh

Trên môi trường test:

```text
Baseline: 4 consumers, prefetch=50
Test A:   4 consumers, prefetch=1
Test B:   4 consumers, prefetch=4
Test C:   4 consumers, prefetch=10
```

Giữ cố định publisher rate, payload, DB capacity và số replicas. Đo:

- p95/p99 completion latency (đặc biệt fast messages).
- ACK throughput.
- Ready/Unacked và phân phối Unacked per consumer.
- CPU/heap, client executor depth, DB/HTTP saturation.
- Redelivery/retry rate.

Nếu prefetch 1 giảm p99 nhưng throughput thiếu, thử tăng ít một và dừng khi đạt SLA.

### Bước 4 — Tune số consumer và business worker slots

Nếu downstream còn dư năng lực, tăng consumer count từ 2 lên 4, 6... trong giới hạn. Nếu DB/API đã bão hòa, **tăng consumer làm tăng queueing/timeout**; cần tối ưu nghiệp vụ hoặc scale downstream trước.

Nếu dùng async executor, giới hạn task inflight thực sự. Đừng so consumer count với CPU core mà bỏ qua I/O wait và connection pool.

### Bước 5 — Kiểm thử failure

Trên cluster lab:

1. Tắt một consumer đang giữ Unacked.
2. Xác minh message chưa ACK được redeliver.
3. Gây lỗi API để xem có requeue storm không.
4. Tăng độ trễ API để xem ACK timeout có kích hoạt không.
5. Kiểm tra DLX/DLQ route, retry budget và consumer idempotency.
6. Với quorum queue, kiểm tra leader/quorum under failure theo runbook.

### Bước 6 — Chỉ rollout khi có ngưỡng và rollback plan

Ghi cấu hình prefetch/concurrency, metrics baseline, điều kiện rollback (p99 tăng, DB pool wait, DLQ spike, broker alarms), và triển khai rolling để không làm mất toàn bộ khả năng tiêu thụ.

## 19. Những sai lầm phổ biến

| Sai lầm | Vì sao sai? | Cách khắc phục |
| --- | --- | --- |
| “Có hai consumer thì mỗi bên luôn xử lý 50% message” | Tốc độ, prefetch và credit không đồng đều | Theo dõi ACK/inflight; chọn prefetch phù hợp |
| “Prefetch 100 làm consumer xử lý nhanh hơn 100 lần” | Prefetch chỉ pipeline delivery, không tăng CPU/DB | Đo throughput, p99 và memory |
| “Ready=0 nghĩa là hệ thống đã xử lý xong” | Message có thể đang Unacked | Xem cả Ready + Unacked + business state |
| “Consumer chậm sẽ tự trả message cho consumer nhanh” | Delivery đã giao không tự chuyển chỉ vì worker chậm | Hạ prefetch, xử lý timeout, tách workload |
| “Prefetch=1 luôn tốt nhất” | Với tác vụ rất nhanh/RTT cao có thể giảm throughput | Benchmark nhiều giá trị nhỏ đến vừa |
| “Prefetch=0 là không nhận message” | Trong AMQP, 0 là không giới hạn | Đặt giới hạn dương |
| “Cứ dùng 1 channel cho 20 consumers là 20 threads” | Client dispatch model và channel ordering khác nhau | Channel/dispatcher sizing rõ |
| “Có fixed thread pool là đủ backpressure” | `newFixedThreadPool` thường có queue vô hạn | Semaphore hoặc bounded executor |
| “AUTO trong Spring là broker autoAck” | Spring AUTO thường ACK sau listener hoàn tất | Phân biệt AUTO/NONE/MANUAL |
| “Tăng SMLC maxConcurrency không ảnh hưởng DB” | Thêm invocation nghiệp vụ có thể bão hòa DB | Tune theo downstream |
| “DMLC concurrency='2-4' như SMLC” | DMLC dùng consumersPerQueue là số nguyên | Cấu hình container đúng loại |
| “Consumer capacity 100% = throughput tối ưu” | Queue không traffic cũng có thể đạt 100% | Dùng nhiều metrics |
| “ACK tag với multiple=true luôn an toàn” | Async worker out-of-order gây ack sớm | Dùng multiple=false, đúng channel |
| “requeue=true tự chờ 30 giây” | Requeue có thể giao lại ngay | Delay retry topology/scheduler |
| “DLX luôn giữ message” | Phải có DLX, binding, queue đích và capacity | Test route, giám sát DLQ |
| “Quorum queue không cần manual ACK” | Replication không xác nhận nghiệp vụ | ACK sau commit, idempotent processing |
| “SAC vẫn cho 10 consumers nhận song song” | Chỉ một consumer active nhận delivery | Chọn SAC cho thứ tự/failover |
| “Tăng số consumer vô hạn để scale queue” | Queue leader/core và downstream đều có giới hạn | Partition/streams nếu phù hợp |

## 20. Bài tập tự kiểm tra và đáp án

**Câu 1.** Queue có 100 message. Consumer A xử lý 20 ms/message, B xử lý 500 ms/message. Cả hai đặt `prefetch=50`. Vì sao A có thể rảnh khi vẫn còn rất nhiều message chưa xử lý?

**Đáp án:** Broker có thể đã cấp phần lớn backlog cho B ở trạng thái Unacked. A không lấy được các message mà B chưa ACK/NACK hoặc bị thu hồi.

**Câu 2.** Giữ nguyên workload nhưng hạ prefetch về 1. Điều gì có thể cải thiện?

**Đáp án:** B chỉ giữ một delivery, A ACK nhanh sẽ có cơ hội nhận thêm liên tục. Phân phối theo năng lực thực tế có thể tốt hơn, dù không bảo đảm tỷ lệ chính xác.

**Câu 3.** `prefetch=1` có phải bảo đảm throughput cao nhất không?

**Đáp án:** Không. Khi xử lý rất nhanh hoặc RTT cao, prefetch lớn hơn có thể che độ trễ và tăng throughput.

**Câu 4.** Một JVM có 4 consumer, mỗi consumer prefetch 20. Có chắc 80 business threads đang làm việc không?

**Đáp án:** Không. 80 là mức Unacked có thể được cấp; business concurrency phụ thuộc callback model, executor, CPU và downstream.

**Câu 5.** Spring SMLC `concurrency=2`, `maxConcurrency=4`, `prefetch=1`. Có bao nhiêu consumer lúc khởi đầu và có thể tăng tới bao nhiêu?

**Đáp án:** Bắt đầu 2, có thể tăng tối đa 4 tùy điều kiện autoscaling SMLC. Không phải lúc nào cũng tăng ngay tới 4.

**Câu 6.** Spring DMLC nghe 3 queue với `consumersPerQueue=2`. Số subscription tiềm năng là bao nhiêu?

**Đáp án:** 6 subscriptions. Không suy ra có sáu dedicated listener threads theo mô hình SMLC.

**Câu 7.** Đã gọi `basicQos(1)` nhưng worker dùng `basicGet(queue,false)` liên tiếp. Lời gọi get thứ hai có bị chặn bởi prefetch không?

**Đáp án:** Không. RabbitMQ không áp dụng prefetch cho `basic.get`.

**Câu 8.** Có 100% consumer capacity nhưng không có message nào được publish cả giờ. Đây có phải bằng chứng consumer chịu được 100.000 message/giây không?

**Đáp án:** Không. Queue có online consumers nhưng không traffic cũng có thể báo 100%. Cần benchmark throughput/latency.

**Câu 9.** In-flight cao, Unacked cao, executor queue rất dài. Tăng prefetch sẽ giải quyết không?

**Đáp án:** Thường không. Nó có thể làm hoarding/heap pressure tệ hơn. Cần giới hạn executor, giảm prefetch và tăng năng lực downstream khi phù hợp.

**Câu 10.** Worker A xử lý event version 2 trước worker B hoàn thành version 1. Có thể coi ordering của queue bị lỗi không?

**Đáp án:** Không. Nhiều consumer có thể hoàn tất khác thứ tự delivery. Nếu cần thứ tự nghiệp vụ, serialize/partition theo key hoặc dùng version check.

**Câu 11.** Một HTTP API trả lỗi liên tục, consumer luôn `basicNack(requeue=true)`. Tác động?

**Đáp án:** Có thể requeue/redelivery loop, tăng tải broker và API. Cần circuit breaker, delay retry, giới hạn lần thử và DLQ.

**Câu 12.** Broker bị disk alarm khi quorum queue đang có backlog. Có nên tăng prefetch lên 2.000 để “giải phóng” queue không?

**Đáp án:** Không mặc định. Prefetch chỉ chuyển Ready thành Unacked, không chứng minh xử lý nhanh hơn; cần xử lý bottleneck, giảm nguồn phát và đo capacity.

**Câu 13.** Với workload 25 message/giây, 70% mất 30 ms và 30% mất 600 ms, thời gian xử lý trung bình và số slots lý tưởng?

**Đáp án:** Trung bình `W=0,201s`; `L≈25×0,201=5,025` slots, bắt đầu tính khoảng 6 slots trước headroom và downstream constraints.

**Câu 14.** Vì sao 30% message chậm trong câu 13 có thể tiêu thụ phần lớn worker time?

**Đáp án:** Nhóm chậm cần khoảng 4,5 slot trung bình, so với 0,525 của nhóm nhanh, tức khoảng 89,6% tổng worker time.

**Câu 15.** Khi một consumer đã `basicCancel`, những delivery trước đó chưa ACK có tự lập tức được requeue không?

**Đáp án:** Không. Cancel ngăn delivery mới, nhưng không tự ACK/requeue inflight. Ứng dụng phải drain/NACK hoặc đóng channel có kiểm soát.

**Câu 16.** Quorum queue có tác vụ kéo dài vượt acknowledgement timeout. Điều gì có thể xảy ra?

**Đáp án:** Theo RabbitMQ version/configuration, consumer có thể bị cancel hoặc channel đóng, message chưa ACK được giao lại. Cần timeout hợp lý, idempotency và tránh giữ delivery suốt workflow rất dài.

**Câu 17.** Muốn bảo vệ fast SLA khỏi tác vụ slow gọi API 30 giây, chỉ hạ prefetch xuống 1 đã đủ tuyệt đối chưa?

**Đáp án:** Chưa. Nếu một worker đang xử lý slow job, nó vẫn không thể làm fast job trong cùng callback; tách queue/worker pool hoặc partition theo loại công việc có thể tốt hơn.

**Câu 18.** Consumer bị mất connection sau khi DB commit nhưng trước ACK. Vì sao cần dedupe?

**Đáp án:** Broker có thể redeliver. Unique event ID trong cùng transaction DB giúp tránh side effects trùng.

**Câu 19.** Có nên thêm nhiều consumer priorities để cân bằng tải nhanh/chậm thay cho routing không?

**Đáp án:** Không nên xem priorities là giải pháp chính. Nó ưu tiên consumer, không tự phân loại message và có thể làm nhóm ưu tiên thấp thiếu việc. Dùng separate queue/limits nếu SLA khác nhau.

**Câu 20.** Bạn hạ prefetch từ 50 xuống 1 nhưng Unacked đo ngay vẫn là 30. Có nhất thiết là bug không?

**Đáp án:** Không. Những delivery đang inflight và race giữa QoS/delivery có thể khiến số Unacked tạm thời vẫn vượt ngưỡng mới. Quan sát sau khi drain hoặc rollout có kiểm soát.

## 21. Checklist trước production

- **Đã đo thời gian xử lý p50/p95/p99 theo event type**, không chỉ trung bình?
- **Đã phân biệt Ready, Unacked, active workers và client executor pending**?
- **Đã hiểu consumer vs channel vs thread vs prefetch**, đặc biệt khi có nhiều replica?
- **Đã chọn manual ACK** hoặc Spring AUTO đúng ngữ nghĩa, chỉ ACK sau commit?
- **Có event ID ổn định và idempotency** để chống redelivery/duplicate?
- **Đã thử prefetch thấp** cho slow/uneven workloads và đo throughput/latency?
- **Đã kiểm tra prefetch mặc định Spring**, không phụ thuộc mù quáng vào 250?
- **Đã hiểu `prefetch=0` là unlimited**, không phải chặn delivery?
- **Có bounded executor/semaphore** nếu callback delegate business jobs?
- **Có giới hạn đồng thời cho DB và HTTP APIs**, kể cả toàn deployment nếu cần?
- **Có phân tuyến/tách queue** nếu fast/slow yêu cầu SLA hoặc policy khác nhau?
- **Có retry delay, DLX/DLQ, retry budget**, không requeue nóng vô hạn?
- **Có theo dõi consumer capacity kèm Ready/Unacked**, không dùng một metric làm quyết định?
- **Đã kiểm thử consumer cancellation, reconnect, ACK timeout và quorum failover**?
- **Đã đánh giá ordering/SAC** nếu có business keys cần tuần tự?
- **Đã có SLO, benchmark và rollback plan** cho điều chỉnh prefetch/concurrency?
- **Đã kiểm soát quyền vhost/queue và secrets/TLS**, không tăng quyền chỉ để scale consumers?
- **Đã xác minh queue type, broker disk/memory alarms và capacity** trên cụm đang chạy?

## 22. Tổng kết

**Khi consumer xử lý tác vụ nhanh, chậm không đồng đều, lựa chọn prefetch và số consumer quyết định lượng công việc bị giữ trong mỗi consumer trước khi ACK.** Prefetch quá lớn có thể khiến một consumer chậm nắm giữ nhiều message và làm consumer nhanh nhàn rỗi. Prefetch thấp — đặc biệt **1** — giúp broker cấp thêm cho những consumer ACK nhanh, nhưng không tự bảo đảm throughput tối ưu nếu RTT cao hoặc công việc rất ngắn.

Năm nguyên tắc thực hành:

1. **Dùng `basic.consume` với manual ACK**, đặt prefetch hữu hạn phù hợp, không dựa vào `basic.get` hoặc broker autoAck để điều tiết tải.
2. **Prefetch giới hạn Unacked, không phải business threads.** Bổ sung bounded executor, DB/API bulkheads và rate limiter.
3. **Quan sát Ready + Unacked + consumer capacity + business p99**, không kết luận dựa vào queue length hoặc số consumer.
4. **Tách queue/pool khi fast và slow SLA khác biệt lớn**, để tránh head-of-line blocking.
5. **ACK sau commit, idempotent, retry có delay/giới hạn, DLQ và graceful shutdown**, vì khi tải không đồng đều dễ phát sinh timeout, requeue và xử lý trùng.

Trong một hệ thống RabbitMQ đáng tin cậy, flow control phải phối hợp với exchange/queue/binding routing, publisher confirms, consumer acknowledgements, quorum queue, retry/dead-letter, bảo mật và vận hành cụm. **Mục tiêu không phải làm queue Ready luôn về 0, mà là hoàn thành đúng nghiệp vụ với throughput/latency chấp nhận được mà không làm kiệt tài nguyên.**

### Tài liệu tham khảo chính thức

- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Consumers, Consumer Capacity and Acknowledgement Timeout](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Queues and Prefetch / Consumer Overload](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Java Client API Guide: Thread Safety and Consumer Dispatch](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms)
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html)
- [Spring AMQP — Choosing a Listener Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/choose-container.html)
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
