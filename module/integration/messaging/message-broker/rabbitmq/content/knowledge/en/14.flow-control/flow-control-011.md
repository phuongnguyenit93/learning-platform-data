# Hấp thụ tải đột biến mà vẫn kiểm soát thời gian chờ

Một hệ thống thương mại điện tử thường xử lý khoảng 300 sự kiện đơn hàng mỗi giây. Trong 90 giây khuyến mại, publisher tăng lên **600 message/giây**, nhưng tất cả consumer cộng lại chỉ xử lý được **400 message/giây**. RabbitMQ vẫn có thể **nhận và lưu message để xử lý sau**, giúp dịch vụ không phải xử lý toàn bộ lưu lượng ngay tại thời điểm cao điểm. Tuy nhiên, nếu queue cứ tăng, một số sự kiện sẽ được xử lý **quá muộn so với thời hạn nghiệp vụ**. Đối với thông báo tồn kho, email giao dịch hoặc thanh toán, “cuối cùng cũng xử lý” chưa chắc đã đạt yêu cầu.

Thách thức vì vậy có hai vế: **hấp thụ một đợt tải đột biến có kiểm soát** và **giữ thời gian chờ trong giới hạn có thể chấp nhận**. RabbitMQ là message broker giúp tách producer khỏi consumer; nó không tự biến năng lực 400 message/giây thành 600 message/giây và cũng không thể hứa một queue vô hạn mà vẫn đảm bảo độ trễ thấp.

Bài học thuộc chương **Điều tiết tải** của module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**. Trong bối cảnh xây dựng hệ thống nhắn tin bất đồng bộ qua exchange, queue, binding và routing bằng Java/Spring AMQP, bài tập trung vào **burst buffering, queueing delay, backpressure, consumer scaling và deadline-aware processing**, đồng thời phối hợp với publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, giới hạn tài nguyên, bảo mật và vận hành cluster RabbitMQ. Ví dụ theo giao thức **AMQP 0-9-1**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích RabbitMQ **hấp thụ burst bằng hàng đợi** nhưng không tự tăng năng lực xử lý thực.
2. Tính **tốc độ tăng backlog**, **thời gian xả backlog**, và **ước lượng thời gian chờ** từ tốc độ vào/ra.
3. Biết khi nào **autoscale**, **giới hạn tốc độ publisher**, **tách luồng** hoặc **từ chối công việc quá hạn**.
4. Phân biệt **queue ready**, **delivery unacknowledged**, **processing time** và **end-to-end latency**.
5. Chọn prefetch, concurrency và worker pool theo năng lực downstream thay vì đẩy message vô hạn vào RAM.
6. Hiểu giới hạn của **TTL, max-length, overflow policy, DLX/DLQ** và vì sao chúng không tự đảm bảo SLO.
7. Triển khai publisher/consumer Java Client và Spring AMQP có **publisher confirms, ACK đúng thời điểm, deadline kiểm tra tại consumer**.
8. Thiết kế lab đo p95/p99 waiting time, backlog, recovery và retry storm bằng số liệu thực.

## 2. Sơ đồ hệ thống: buffer không phải năng lực xử lý

~~~mermaid
flowchart LR
    U["API / Order Service"] --> OUT[("Outbox<br/>sự kiện lưu bền")]
    OUT --> G["Publisher rate limit<br/>và confirm window"]
    G --> E{"orders.events<br/>Exchange"}
    E --> Q[("orders.jobs.q<br/>Ready buffer")]
    Q --> C["Consumers<br/>bounded concurrency"]
    C --> DB[("Business DB")]
    C -.->|"ACK sau commit"| B["RabbitMQ broker"]
    E -.->|"publisher confirm"| G
    Q --> D{"DLX khi expired/rejected<br/>theo policy"}
    D --> DLQ[("orders.failed.q")]
~~~

Trong sơ đồ, mũi tên nét đứt biểu diễn tín hiệu **client ↔ broker** ở mức logic; ACK của consumer không gửi trực tiếp vào một object queue. Outbox, publisher, RabbitMQ và database là **các miền lỗi riêng**.

Queue đóng vai trò **buffer**: producer có thể phát theo nhịp nhanh hơn consumer trong **một khoảng thời gian hữu hạn**. Nhưng nếu tốc độ vào cao hơn tốc độ ra quá lâu, số message chờ tăng. Vì vậy, chiến lược hấp thụ burst phải có:

- **Dung lượng đệm cho phép**: số lượng/byte, storage và retention.
- **Thời gian chờ mục tiêu**: message được xử lý trong bao lâu kể từ khi tạo/nhận.
- **Năng lực tiêu thụ**: tốc độ xử lý bền vững của consumer **và hệ thống downstream**.
- **Cơ chế hãm tải**: khi vượt ngưỡng, giảm/điều phối publisher, ưu tiên công việc hoặc từ chối có giải thích.
- **Chiến lược khi quá hạn**: xử lý muộn còn giá trị không, hay phải hủy/cách ly/báo lại nguồn phát.

**Đừng coi RabbitMQ là kho dữ liệu vô hạn**. Queue phải có giới hạn tài nguyên và chính sách đối với message không còn giá trị hoặc đã vượt thời hạn lưu trữ.

## 3. Ba tốc độ quyết định backlog

Ký hiệu:

- `λ_in(t)`: tốc độ message **được broker tiếp nhận vào queue** tại thời điểm `t`, đơn vị message/giây.
- `μ(t)`: tốc độ message **được consumer xử lý xong và ACK** tại thời điểm `t`, đơn vị message/giây.
- `B(t)`: lượng công việc chưa xử lý theo phạm vi đo, thường nhìn bằng `ready + unacknowledged` khi chưa tính trạng thái bên ngoài queue.

Trong mô hình đơn giản **không có message bị loại, không thay đổi route và không retry thêm**:

\[
\frac{dB}{dt} \approx \lambda_{\mathrm{in}}(t)-\mu(t)
\]

Khi `λ_in > μ`, backlog tăng; khi `λ_in < μ` và backlog dương, backlog giảm. Khi backlog bằng 0, tốc độ xử lý thực không thể vượt số message sẵn có.

### Một cảnh báo đo lường

RabbitMQ có **publisher confirms, routing tới nhiều queue, retry/requeue, DLX và TTL**. Vì vậy công thức trên chỉ đúng khi định nghĩa rõ **một luồng vào/ra**. Ví dụ một message được định tuyến vào hai queue được tính thành **hai công việc queue**. Redelivery không nên tự được tính là event nghiệp vụ mới; còn application republish có thể thêm message mới vào backlog.

## 4. Tính thử một burst 90 giây

Xét các giả định chỉ dành cho minh họa:

| Đại lượng | Trước burst | Trong burst (90 giây) | Sau burst |
| --- | ---: | ---: | ---: |
| Tốc độ đến `λ_in` | 300 msg/s | **600 msg/s** | 300 msg/s |
| Tổng năng lực xử lý `μ` | **400 msg/s** | **400 msg/s** | **400 msg/s** |
| Lượng backlog lúc bắt đầu | 0 | 0 | Tính ở cuối burst |

**Trong 90 giây**, tốc độ tích backlog là:

\[
600 - 400 = 200\;\text{message/giây}
\]

Giả sử tốc độ ổn định và không có cơ chế drop/retry thêm:

\[
B_{\mathrm{peak}}=200 \times 90=18\,000\;\text{message}
\]

**Sau burst**, publisher trở về 300 msg/s, consumer vẫn xử lý 400 msg/s. Năng lực xả backlog ròng chỉ còn:

\[
400-300=100\;\text{message/giây}
\]

Do đó thời gian để đưa **backlog tổng** về gần 0 là:

\[
T_{\mathrm{drain}} \approx \frac{18\,000}{100}=180\;\text{giây}
\]

Đây là **3 phút kể từ khi burst kết thúc**, dài hơn thời gian bùng tải 90 giây. Message được tạo cuối burst có thể vẫn chờ trong lúc lưu lượng bình thường tiếp tục đến.

**Không được hiểu 180 giây là thời gian chờ của mọi message.** Đó là thời gian xả hết phần backlog khi tốc độ vào vẫn 300 msg/s. Với queue FIFO và khả năng xử lý ổn định 400 msg/s, một message vừa đến cuối burst khi có 18.000 message trước mặt có thể có **ước lượng chờ hàng đợi** khoảng `18.000 / 400 = 45 giây`, chưa tính thời gian xử lý, ACK hoặc retry. Thời gian thực tế phụ thuộc scheduler, prefetch, message size, consumer concurrency và công bằng giữa các consumer.

### Mô hình tăng rồi giảm backlog

~~~mermaid
flowchart LR
    A["Trước burst<br/>B≈0"] -->|"600 in / 400 out<br/>90s"| P["Cuối burst<br/>B≈18.000"]
    P -->|"300 in / 400 out<br/>180s"| Z["Hết backlog<br/>B≈0"]
~~~

Trong thực tế, biểu đồ backlog thường **không có đường thẳng hoàn hảo**. Chỉ dùng các phép tính này để sizing ban đầu và **kiểm chứng bằng metrics** khi triển khai.

## 5. Từ SLO thời gian chờ đến ngưỡng backlog

Giả sử sản phẩm yêu cầu **p95 thời gian từ sự kiện được nhận đến lúc nghiệp vụ hoàn tất ≤ 20 giây**. Không nên lấy con số 20 giây rồi cấu hình một TTL và coi bài toán đã xong.

Nếu mục tiêu **riêng thời gian chờ trong queue** là tối đa 20 giây, với tốc độ xử lý thực 400 msg/s và giả định FIFO đơn giản:

\[
B_{\mathrm{ready,budget}} \approx 400 \times 20 = 8\,000\;\text{message}
\]

Đây là một **ngưỡng ước lượng**, không phải bảo đảm p95. Trong trường hợp burst ở mục 4, `B=8.000` bị chạm sau:

\[
\frac{8\,000}{600-400}=40\;\text{giây}
\]

Tức là **trước khi đợt burst 90 giây kết thúc**, việc chỉ “buffer thêm” đã có nguy cơ vượt ngân sách đợi queue của một số message.

### Phân bổ ngân sách latency đúng cách

Thời gian cần đo có thể phân rã:

~~~text
T0: Sự kiện nghiệp vụ được tạo
T1: Publisher được broker xác nhận
T2: Message vào queue đích
T3: Consumer nhận delivery
T4: Consumer bắt đầu xử lý thật
T5: Database / tác dụng nghiệp vụ commit

Publish delay         = T2 - T0
Queue waiting         = T3 - T2
Consumer local wait   = T4 - T3
Processing            = T5 - T4
End-to-end completion = T5 - T0
~~~

Nếu SLO là **p95 end-to-end 20 giây**, bạn **không có trọn 20 giây để chờ trong queue**. Phải trừ thời gian publish, xử lý, các bước downstream và một phần dự phòng cho jitter/tail latency. Với nhiều bước liên tiếp, không thể chỉ cộng các p95 độc lập rồi cho rằng đó là p95 của tổng; cần đo phân phối end-to-end thực tế.

### Một quy tắc cảnh báo thực dụng

- Cảnh báo sớm khi **ước lượng backlog / tốc độ xử lý thực** tiến gần ngưỡng chờ, chẳng hạn 50–70% ngân sách đợi.
- Theo dõi **tuổi message cũ nhất đang chờ** khi có cơ chế đo đáng tin; chỉ số này hữu ích hơn queue length khi tốc độ xử lý thay đổi.
- Phân biệt **warning** với **admission limit**: warning để scale/phát hiện sớm; giới hạn nhận có thể cần quyết định nghiệp vụ về tính chấp nhận mất/hoãn việc.

## 6. Độ trễ p95/p99 mới là điều người dùng cảm nhận

Queue có thể drain rất nhanh trung bình nhưng vẫn có **một nhóm message chờ lâu** khi:

- Consumer nhận trước nhiều message và xử lý tuần tự (prefetch cao).
- Một số message xử lý lâu hơn rất nhiều message còn lại.
- Retry/backoff hoặc external API làm thời gian hoàn tất phân tán.
- Consumer khác nhau có tốc độ xử lý không đồng đều.
- Một queue phục vụ nhiều loại công việc có SLA khác nhau.

**Throughput cao chưa đủ.** Một hệ thống có 99% sự kiện xử lý trong 1 giây nhưng 1% chờ 5 phút vẫn có thể vi phạm SLO của các sự kiện khẩn cấp.

### Các phép đo cần tránh đánh tráo

| Chỉ số | Nói về điều gì? | Hạn chế |
| --- | --- | --- |
| `messages_ready` | Số message đang sẵn để giao | Không bao gồm các delivery đang unacked |
| `messages_unacknowledged` | Số message đã giao, còn chờ ACK | Có thể đang xử lý hoặc chỉ chờ trong consumer |
| ACK rate | Tốc độ delivery được xác nhận | Không luôn bằng transaction thành công nếu consumer ACK sai |
| Queue age / oldest waiting age | Công việc đã chờ bao lâu | Cần đo/ước lượng đáng tin; không phải lúc nào Management UI cung cấp sẵn đúng metric mong muốn |
| Processing p95/p99 | Thời gian thực thi nghiệp vụ | Không gồm thời gian nằm ở queue |
| Event end-to-end p95/p99 | Từ lúc tạo đến lúc hoàn tất | Cần correlation/eventId và timestamp đáng tin |
| Queue drain time | Hết backlog sau peak mất bao lâu | Không đồng nghĩa latency từng message |

## 7. Little’s Law: tính mức in-flight khi hệ thống ổn định

Với một hệ thống ở trạng thái gần ổn định, **Little’s Law**:

\[
L=\lambda W
\]

Ở đây `L` là số công việc trung bình trong **đoạn đang xét**, `λ` là tốc độ hoàn thành trung bình, còn `W` là thời gian trung bình trong đoạn đó.

Ví dụ giả định nếu throughput được xử lý là 400 msg/s và trung bình mỗi delivery nằm trong trạng thái chưa ACK 0,2 giây thì:

\[
L \approx 400 \times 0.2 = 80\;\text{unacked delivery}
\]

Nhưng khi burst làm backlog **tăng không ngừng**, các giả định trạng thái ổn định có thể không thỏa. **Không dùng Little’s Law như một bằng chứng bảo đảm p99** hoặc để nói mọi message sẽ chờ đúng 0,2 giây.

### Xấp xỉ để tính thời gian xả

Với backlog `B` và tốc độ xử lý `μ` lớn hơn tốc độ vào mới `λ`:

\[
T_{\mathrm{drain}} \approx \frac{B}{\mu-\lambda}
\]

Điều kiện: tốc độ ổn định, `μ>λ`, backlog không bị phát sinh thêm do retry, không có drop/TTL và không thiếu CPU/DB. Nếu `μ ≤ λ` thì không có một thời gian drain hữu hạn dưới các giả định này.

## 8. Tăng consumer: phải tăng năng lực thật, không chỉ số instance

Khi burst vượt sức xử lý, phương án đầu tiên thường là tăng consumer:

~~~mermaid
flowchart TB
    Q[("orders.jobs.q<br/>Backlog")]
    Q --> C1["Consumer 1"]
    Q --> C2["Consumer 2"]
    Q --> C3["Consumer 3"]
    Q --> C4["Consumer 4"]
    C1 --> DB[("DB / downstream<br/>giới hạn công suất")]
    C2 --> DB
    C3 --> DB
    C4 --> DB
~~~

**Tăng số consumer chỉ có ích nếu bottleneck nằm ở consumer và downstream còn dung lượng.**

| Nút thắt | Tăng consumer có giúp? | Hướng xử lý |
| --- | --- | --- |
| CPU ứng dụng đã 100%, DB còn khỏe | Có thể, nếu thêm tài nguyên CPU/node | Scale consumer và đo |
| Database chỉ chịu được 450 transactions/s | Khó vượt trần DB | Tối ưu query/DB, rate-limit, phân tách write |
| API downstream có quota 200 requests/s | Tăng consumer có thể gây 429/timeouts | Respect quota, dùng token bucket / bounded concurrency |
| RabbitMQ network/storage bị pressure | Tăng consumer không sửa publisher/queue bottleneck | Kiểm tra resource alarms, queue placement, I/O |
| Message bị giữ unacked do code không ACK | Tăng consumer chỉ che bớt lỗi | Sửa ack/error handling và giám sát |

### Ví dụ capacity planning

Muốn xử lý bền **600 msg/s** và mỗi consumer thật sự có thể xử lý **75 msg/s**, công thức sơ bộ cho số consumer là:

\[
C_{\mathrm{min}}=\left\lceil\frac{600}{75}\right\rceil=8
\]

Nhưng tám consumer chỉ đạt năng lực trên nếu **DB, network, broker và giới hạn downstream** cùng chịu được 600 msg/s. Thực tế cần dự phòng vận hành, phân bố tài nguyên, đo tail latency và chi phí recovery.

## 9. Autoscaling theo backlog và deadline, không chỉ CPU

Autoscaler chỉ nhìn CPU có thể **phản ứng muộn** nếu consumer chủ yếu chờ database/API chứ không dùng CPU. Cần quan sát:

- **Backlog**: `messages_ready + messages_unacknowledged`, nhưng diễn giải cẩn thận phần unacked.
- **Backlog growth rate**: `arrival - completion`.
- **Ước lượng queue wait**: `ready / effective ACK throughput`, với giả định rõ và thận trọng.
- **Oldest ready message age / deadline remaining** nếu ứng dụng đo được.
- **Sức chứa DB/API**: concurrency cap, connection pool, p95 latency, error rate.
- **Thời gian khởi động consumer**: scale-out cần thời gian, nên dùng warning/predictive thresholds.

### Một chính sách minh họa

~~~text
Mỗi 15 giây:
  nếu estimated_wait > 8s trong 3 cửa sổ liên tiếp
     và downstream còn headroom:
         tăng 1-2 consumer, tối đa C_max

  nếu estimated_wait < 2s trong nhiều phút
     và queue/consumer ổn định:
         giảm từng bước sau cooldown

  nếu downstream bão hòa:
         KHÔNG scale consumer vô hạn
         kích hoạt admission/rate limit upstream
~~~

Đây là **pseudocode chính sách**, không phải thuật toán mặc định của RabbitMQ hay Spring AMQP. Cần giới hạn scale-out, hysteresis/cooldown và đánh giá tác động khi failover.

## 10. Prefetch và concurrency: tránh “giấu hàng chờ” trong consumer

Khi có nhiều consumer, prefetch cao có thể khiến consumer **nhận trước** nhiều message. Message đã được giao nhưng chưa xử lý xong nằm ở **unacknowledged**, không còn trong ready queue. Một consumer chậm có thể giữ một lô lớn, trong khi consumer nhanh đang rảnh.

~~~mermaid
flowchart LR
    Q[("Ready queue")] -->|"prefetch=50"| A["Consumer A chậm<br/>giữ 50 unacked"]
    Q -->|"prefetch=50"| F["Consumer B nhanh<br/>giữ batch riêng"]
    A --> WA["Thời gian chờ nội bộ A<br/>có thể rất lớn"]
    F --> WF["B hoàn thành nhanh<br/>nhưng không lấy lại batch của A"]
~~~

| Thiết lập | Lợi thế | Rủi ro khi burst |
| --- | --- | --- |
| **Prefetch=1–5** | Ít delivery chờ tại consumer; fairness thường tốt hơn | Throughput tác vụ rất nhanh có thể bị ảnh hưởng bởi round-trip |
| **Prefetch vừa (ví dụ 10–20)** | Pipeline hợp lý cho nhiều workload | Phải đo unacked và heap |
| **Prefetch cao (ví dụ 100+)** | Giảm chờ cấp message khi xử lý nhanh/batch | Hoarding, heap, GC, tăng thời gian phục hồi khi crash |
| **Prefetch=0** | Không giới hạn bằng prefetch | **Nguy hiểm** khi message lớn hoặc downstream chậm |

**Prefetch không phải số worker threads.** Với callback xử lý **tuần tự**, `prefetch=100` không tự làm 100 transaction chạy song song. Nếu consumer còn có worker pool, cần **bounded task queue**, ACK đúng channel sau khi hoàn tất, không dùng `basicAck(tag,true)` bừa bãi khi các task hoàn tất khác thứ tự.

### Giới hạn memory in-flight

Ví dụ **6 consumer × prefetch 20 × payload 256 KiB ≈ 30 MiB dữ liệu body** có thể đang được delivery/giữ outstanding theo mô hình per-consumer đơn giản. Heap thực tế **không bằng đúng 30 MiB**: còn object, JSON decode, buffers, GC, overhead của client và các batch khác.

Với payload 2 MiB, cùng cửa sổ outstanding tương đương **240 MiB chỉ riêng nội dung body**. Burst có kích thước message lớn vì vậy cần quota theo **byte** chứ không chỉ theo **message count**.

## 11. Khi không thể xử lý kịp: admission control và rate limiting

Không phải lúc nào cũng có thể autoscale đủ nhanh. Nếu SLO sắp vỡ, hệ thống cần quyết định **nhận, trì hoãn hay từ chối** công việc ngay ở đầu vào:

~~~mermaid
flowchart TD
    R["Yêu cầu gửi công việc"] --> A{"Còn budget latency<br/>và dung lượng?"}
    A -->|"Có"| Q["Nhận, lưu bền, publish"]
    A -->|"Tạm quá tải nhưng còn giá trị"| P["Ghi vào lịch trì hoãn / outbox<br/>thông báo trạng thái PENDING"]
    A -->|"Hết budget hoặc quá hạn"| E["Từ chối/cách ly theo hợp đồng<br/>thông báo rõ cho caller"]
~~~

Tùy nhu cầu nghiệp vụ:

- **Rate limit/token bucket:** giới hạn tốc độ công việc được admit vào pipeline theo quota khách hàng hoặc năng lực xử lý thực.
- **Concurrency cap:** không chạy quá nhiều transaction/downstream calls cùng lúc.
- **Shed low-priority work:** trì hoãn job không khẩn cấp hoặc đưa sang queue riêng; **không âm thầm mất công việc quan trọng**.
- **Defer to durable outbox:** nhận yêu cầu có trạng thái PENDING và xử lý sau nếu hợp đồng cho phép thời gian chờ dài hơn.
- **Reject clearly:** trả kết quả quá tải và hướng dẫn retry có backoff nếu API contract chấp nhận (ví dụ HTTP 429/503 phù hợp ngữ nghĩa), tránh trả “thành công” khi công việc chưa được lưu.

**Backpressure phải được truyền ngược tới upstream**. Chỉ để RabbitMQ phình to mà không thay đổi tốc độ nhận làm SLO trễ ngày càng xa.

## 12. Buffer có giới hạn: queue max-length, max-length-bytes, overflow

RabbitMQ hỗ trợ giới hạn **số message chờ** và **số byte** theo cấu hình queue/policy phù hợp:

| Cơ chế | Dùng cho | Điều không nên giả định |
| --- | --- | --- |
| `max-length` | Giới hạn số message **ready** trên queue theo semantics RabbitMQ | Tổng ready + unacked luôn nhỏ hơn giá trị này |
| `max-length-bytes` | Giới hạn byte của message **ready** theo semantics tương ứng | Là trần tổng RAM của broker |
| `overflow=drop-head` | Khi vượt giới hạn, loại message cũ phía đầu queue; có thể đi DLX nếu có | Thích hợp cho mọi đơn hàng quan trọng |
| `overflow=reject-publish` | Từ chối publish vượt giới hạn; publisher confirm có thể bị NACK | Mọi caller nhận cùng một ngoại lệ đồng bộ từ `basicPublish` |
| `overflow=reject-publish-dlx` | Từ chối publish và có thể dead-letter theo cấu hình | Một DLQ luôn lưu thành công mọi trường hợp |
| Message/queue TTL | Hạn chế thời gian message có thể tồn tại khi chờ trong queue | Đảm bảo mỗi event được xử lý trước deadline nghiệp vụ |

Đặt các giới hạn **qua operator policies** khi có thể để điều chỉnh an toàn, thay vì hardcode x-arguments không thể thay đổi mà không redeclare/migrate queue. Tên policy key, đặc điểm queue type và cách tính length/bytes phải kiểm tra theo **phiên bản RabbitMQ**. Các message đã giao và còn unacked thường **không** tính vào max-length của ready, do đó cần giám sát cả hai.

### Khi overflow từ chối publish

Nếu yêu cầu nghiệp vụ là **không âm thầm đánh rơi công việc**, một chiến lược là sử dụng overflow **reject-publish** cùng publisher confirms và một outbox bền:

~~~text
Queue vượt giới hạn
    -> Broker có thể NACK publish attempt
    -> Publisher không xóa outbox record
    -> Retry có backoff/điều tiết tốc độ
    -> Consumer xử lý backlog, queue có dung lượng lại
~~~

Đây là luồng thiết kế, **không phải cam kết mọi trường hợp overflow đều sinh ra một callback NACK riêng ngay tức thì**. Khi publish route vào nhiều queue, cần xét kết quả tổng hợp và phân tích semantics của RabbitMQ. Nếu publisher không nhận confirm, trạng thái vẫn có thể là **UNKNOWN**.

### Khi drop-head là lựa chọn chấp nhận được

Ví dụ một **stream snapshot giá tạm thời** có thể không cần xử lý mọi snapshot cũ. Có thể loại message cũ để ưu tiên trạng thái mới. Nhưng nếu message là **lệnh thanh toán**, âm thầm drop-head sẽ gây mất nghiệp vụ. Cần hợp đồng “discardable vs must-deliver” trước khi chọn overflow.

## 13. TTL và deadline nghiệp vụ là hai lớp khác nhau

RabbitMQ hỗ trợ **message TTL** (qua queue policy hoặc per-message expiration) để message quá thời gian lưu tại queue có thể hết hạn và bị loại/dead-letter theo cấu hình.

**TTL không phải phép cam kết xử lý trong 20 giây.** Một message có thể được giao cho consumer trước khi hết TTL rồi chờ ở bộ đệm nội bộ hoặc xử lý lâu; lúc ấy queue-level TTL không tự hủy side effect đang thực thi.

~~~mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Consumer
    participant API as Business DB/API
    B->>C: Deliver job lúc t=18s (TTL 20s)
    Note over C: Message đã rời ready queue
    C->>C: Đợi worker 5s
    C->>API: Gọi nghiệp vụ lúc t=23s
    Note over API: Đã quá deadline 20s nếu không kiểm tra
~~~

### Thời hạn được kiểm tra tại consumer

Nếu nghiệp vụ thực sự chỉ có giá trị tới một mốc, publisher gửi metadata như:

~~~json
{
  "eventId": "evt-1001",
  "orderId": "ORD-1001",
  "createdAtEpochMs": 1795842000000,
  "deadlineAtEpochMs": 1795842020000
}
~~~

Consumer phải **kiểm tra deadline trước side effect**, có thể kiểm tra lại trước bước irreversible nếu xử lý lâu; khi quá hạn phải có chính sách:

- **Discard + audit/ACK** nếu sự kiện không còn giá trị và hệ thống được phép bỏ.
- **Reject không requeue → DLQ/cách ly** nếu muốn điều tra, với DLX/binding được kiểm chứng.
- **Từ chối ở API đầu vào** hoặc chuyển sang workflow bù/trạng thái TIMEOUT khi cần thông báo người dùng.

Mốc deadline nên sinh từ **nguồn đáng tin**, có timezone/đồng hồ được quản lý và **không dùng header tùy ý của client không tin cậy để bỏ qua giao dịch quan trọng**. RabbitMQ TTL có thể được xử lý khi message tới đầu queue hoặc khi phù hợp với cơ chế queue; đừng mặc định expiration khiến message biến mất đúng từng mili giây.

## 14. DLX/DLQ và retry trong thời gian burst

Khi downstream lỗi, việc retry tức thì có thể làm chính burst **tự khuếch đại**:

~~~mermaid
flowchart LR
    Q[("orders.jobs.q")] --> C["Consumer"]
    C -->|"Lỗi tạm thời"| R["Retry scheduler<br/>backoff + jitter"]
    R -->|"Đến hạn"| Q
    C -->|"Lỗi vĩnh viễn / hết lượt"| D{"Dead-letter exchange"}
    D --> DLQ[("orders.failed.q")]
~~~

Nếu consumer liên tục `basicNack(tag,false,true)` khi database không hoạt động, message có thể lập tức được giao lại, làm tăng **redelivery rate, CPU, network và thời gian chờ của message khỏe mạnh**. Quá trình hồi phục sau đợt burst càng chậm.

Thiết kế retry cần:

1. **Phân loại lỗi tạm/vĩnh viễn**; routing/key/schema sai không được retry nóng như mất kết nối ngắn hạn.
2. **Budget attempts và thời hạn nghiệp vụ**; không retry sự kiện đã không còn giá trị.
3. **Backoff + jitter**, không hẹn toàn bộ message retry cùng một giây.
4. **Retry queue/workflow bền** và metadata attempt phù hợp; application republish có thể tạo bản sao mới.
5. **DLX/DLQ** đã test route, durability và retention; có cảnh báo & quy trình replay.
6. **Idempotency** cho consumer vì retry và redelivery vẫn có thể tạo duplicate.

**DLQ không phải hệ thống lưu mọi publish attempt UNKNOWN**: publisher giữ nguồn sự kiện trong outbox để retry với cùng eventId. DLX/DLQ thường xử lý message **đã vào queue** và gặp điều kiện dead-letter.

## 15. So sánh ba chiến lược dưới cùng một burst

Quay lại ví dụ 600 msg/s trong 90 giây, sau đó về 300 msg/s:

| Chiến lược | Năng lực tiêu thụ trong burst | Tốc độ tích backlog | Backlog cuối 90s | Ước lượng queue wait cho message cuối burst |
| --- | ---: | ---: | ---: | ---: |
| **Chỉ buffering** | 400 msg/s | 200 msg/s | 18.000 | `18.000/400 ≈ 45s` |
| **Scale consumer, downstream còn headroom** | 500 msg/s | 100 msg/s | 9.000 | `9.000/500 ≈ 18s` |
| **Năng lực đủ hấp thụ peak** | 600 msg/s | ≈0 msg/s | ≈0 (bỏ qua dao động) | Không tích backlog dài hạn |

Các số là **mô hình lý tưởng**, không phải benchmark. Giả định năng lực scale **có hiệu lực ngay từ đầu burst**, tốc độ ổn định, FIFO, không có retry hay lỗi. Trên hệ thống thực, scale-out mất thời gian, processing time phân phối không đều, RabbitMQ và DB có độ trễ, vì vậy cần thêm dự phòng.

### Nếu chỉ scale lên 500 msg/s

Backlog cuối burst khoảng `9.000`. Sau burst, lưu lượng còn 300 msg/s, nên tốc độ xả ròng là `500 − 300 = 200 msg/s`; thời gian drain:

\[
T_{\mathrm{drain}}\approx 9\,000/200=45\;\text{giây}
\]

Mức này có thể **đủ cho ngân sách queue wait 20 giây trong giả định giản lược**, nhưng chưa tính publisher/consumer internal buffering và thời gian xử lý. Phải đo p95/p99 end-to-end.

### Khi downstream chỉ chịu được 450 msg/s

Nếu DB chỉ chịu tối đa 450 transactions/s, tạo 20 consumer không chắc làm throughput vượt 450. Đối với burst 600 msg/s kéo dài 90 giây, backlog vẫn có thể tăng với tốc độ **ít nhất khoảng 150 msg/s** nếu không điều tiết đầu vào. Muốn giữ deadline phải **throttle/admit có chọn lọc**, tối ưu DB hoặc chấp nhận một hợp đồng trì hoãn xử lý khác.

## 16. Java Client: publisher demo có tốc độ mục tiêu và confirms

Mục tiêu của demo là **tạo đầu vào có thể điều chỉnh**, gắn thời điểm tạo và deadline lên message, không phải xây một load generator chính xác ở mức microsecond. Dùng **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`) với Java 11+, broker `localhost:5672`, vhost `burst-lab` đã tồn tại; tài khoản lab có quyền tạo topology và publish.

Publisher khai báo **durable direct exchange** và **durable queue**. Nó gửi các message persistent, bật confirms, publish theo từng batch để giảm overhead và có giới hạn số lượng message trong lab.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;

public final class BurstPublisherDemo {
    private static final String EXCHANGE = "burst.events";
    private static final String QUEUE = "burst.tasks.q";

    public static void main(String[] args) throws Exception {
        int count = args.length > 0 ? Integer.parseInt(args[0]) : 1000;
        int targetRate = args.length > 1 ? Integer.parseInt(args[1]) : 200;
        if (count < 1 || count > 100_000 || targetRate < 1) {
            throw new IllegalArgumentException(
                "Usage: BurstPublisherDemo <1..100000> <ratePerSecond>");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("burst-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(QUEUE, true, false, false, null);
            channel.queueBind(QUEUE, EXCHANGE, "task.created");

            AtomicInteger returned = new AtomicInteger();
            channel.addReturnListener(message -> {
                returned.incrementAndGet();
                System.err.println(
                    "UNROUTABLE messageId="
                    + message.getProperties().getMessageId());
            });

            channel.confirmSelect();
            long startNanos = System.nanoTime();
            String runId = UUID.randomUUID().toString();

            for (int i = 1; i <= count; i++) {
                String eventId = runId + "-task-" + i;
                long now = System.currentTimeMillis();
                long deadline = now + 20_000L; // Lab: 20 giây.
                byte[] body = eventId.getBytes(StandardCharsets.UTF_8);

                var properties = new AMQP.BasicProperties.Builder()
                    .messageId(eventId)
                    .contentType("text/plain")
                    .deliveryMode(2)
                    .headers(Map.of(
                        "createdAtEpochMs", now,
                        "deadlineAtEpochMs", deadline,
                        "eventId", eventId))
                    .build();

                channel.basicPublish(
                    EXCHANGE, "task.created", true, properties, body);

                // Chờ confirms mỗi 100 message; không phải mỗi message.
                if (i % 100 == 0) {
                    channel.waitForConfirmsOrDie(10_000L);
                }

                // Giãn khoảng cách theo elapsed time của cả run.
                long desiredNanos = (long) i * 1_000_000_000L
                    / targetRate;
                long remaining = desiredNanos
                    - (System.nanoTime() - startNanos);
                if (remaining > 0) {
                    long millis = remaining / 1_000_000L;
                    int nanos = (int) (remaining % 1_000_000L);
                    Thread.sleep(millis, nanos);
                }
            }
            // Chờ nốt batch cuối khi count không chia hết 100.
            if (count % 100 != 0) {
                channel.waitForConfirmsOrDie(10_000L);
            }

            if (returned.get() != 0) {
                throw new IllegalStateException(
                    "Unroutable messages: " + returned.get());
            }
            System.out.printf(
                "Sent and confirmed %d attempts; target=%d msg/s%n",
                count, targetRate);
        }
    }
}
~~~

### Giải thích giới hạn của demo

1. **`channel.confirmSelect()`** bật confirms trước khi publish; `waitForConfirmsOrDie` chỉ kiểm tra broker xác nhận publish, **không** chứng minh consumer đã hoàn tất.
2. **`mandatory=true`** yêu cầu publisher return khi không route tới queue cuối trong các điều kiện phù hợp; return được theo dõi riêng với confirm.
3. Tốc độ `targetRate` là **mục tiêu**, không đảm bảo rate chính xác. `waitForConfirmsOrDie`, OS scheduler, network và storage có thể làm tốc độ thực thấp hơn.
4. Thuật toán `desiredNanos` dùng elapsed time để không cộng dồn quá nhiều sai số do mỗi `Thread.sleep`, nhưng không phải token bucket production hay một benchmark có chuẩn đo.
5. `deadlineAtEpochMs` là **hợp đồng ứng dụng**, RabbitMQ không tự đọc header này để trì hoãn/loại message. Consumer phải kiểm tra.
6. Nếu publisher timeout/connection lost, kết quả attempt có thể **UNKNOWN**; demo sẽ ném exception. Hệ thống thật phải giữ outbox record, retry cùng `eventId` với attempt mới và consumer idempotent.
7. Demo không tạo DLX/DLQ và không áp dụng queue limit; những chính sách đó được thử riêng trên vhost lab trước khi áp dụng chính thức.

## 17. Java Client: consumer manual ACK và kiểm tra deadline

Consumer sau dùng cùng queue, `prefetch` và `processingDelayMs` từ đối số. Nó đọc timestamp/deadline trong **headers**, kiểm tra trước khi xử lý và phân loại message quá hạn.

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import java.nio.charset.StandardCharsets;
import java.util.Map;

public final class BurstConsumerDemo {
    public static void main(String[] args) throws Exception {
        int prefetch = args.length > 0 ? Integer.parseInt(args[0]) : 5;
        int delayMs = args.length > 1 ? Integer.parseInt(args[1]) : 100;
        if (prefetch < 1 || delayMs < 0) {
            throw new IllegalArgumentException(
                "Usage: BurstConsumerDemo <prefetch>=1+ <delayMs>=0+");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("burst-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.basicQos(prefetch);

            DeliverCallback onDelivery = (consumerTag, message) -> {
                long tag = message.getEnvelope().getDeliveryTag();
                Map<String, Object> headers =
                    message.getProperties().getHeaders();
                Object rawDeadline = headers == null
                    ? null : headers.get("deadlineAtEpochMs");
                Object rawCreatedAt = headers == null
                    ? null : headers.get("createdAtEpochMs");

                if (!(rawDeadline instanceof Number)
                    || !(rawCreatedAt instanceof Number)) {
                    System.err.println(
                        "INVALID_METADATA tag=" + tag);
                    // Có thể dead-letter nếu queue cấu hình DLX.
                    channel.basicReject(tag, false);
                    return;
                }

                long deadline = ((Number) rawDeadline).longValue();
                long createdAt = ((Number) rawCreatedAt).longValue();
                long started = System.currentTimeMillis();

                if (started >= deadline) {
                    System.err.printf(
                        "EXPIRED_BEFORE_PROCESSING tag=%d ageMs=%d%n",
                        tag, started - createdAt);
                    // Trong lab: không requeue. Production cần audit/DLQ
                    // hoặc trạng thái EXPIRED theo hợp đồng nghiệp vụ.
                    channel.basicReject(tag, false);
                    return;
                }

                String eventId = message.getProperties().getMessageId();
                String body = new String(
                    message.getBody(), StandardCharsets.UTF_8);

                try {
                    // Chỉ là giả lập; production phải commit nghiệp vụ
                    // idempotent và quyết định khi vượt deadline giữa chừng.
                    Thread.sleep(delayMs);
                    if (body.isBlank()) {
                        throw new IllegalArgumentException("Empty payload");
                    }
                } catch (IllegalArgumentException permanentError) {
                    channel.basicNack(tag, false, false);
                    return;
                } catch (InterruptedException stopping) {
                    Thread.currentThread().interrupt();
                    // Lab: đưa qua đường xử lý lỗi nếu có DLX.
                    channel.basicNack(tag, false, false);
                    return;
                }

                long committedAt = System.currentTimeMillis();
                if (committedAt > deadline) {
                    System.err.println(
                        "COMPLETED_LATE eventId=" + eventId);
                }
                // ACK sau khi logic giả lập hoàn tất.
                channel.basicAck(tag, false);
                System.out.printf(
                    "eventId=%s prefetch=%d ageMs=%d redelivered=%s%n",
                    eventId, prefetch, committedAt - createdAt,
                    message.getEnvelope().isRedeliver());
            };

            channel.basicConsume(
                "burst.tasks.q", false, onDelivery,
                tag -> System.err.println("Cancelled: " + tag));

            System.out.println("Running; Enter to stop");
            System.in.read();
        }
    }
}
~~~

### Những điểm cần đọc đúng

- `basicConsume(..., false, ...)` bật **manual acknowledgement**; `basicAck(tag,false)` dùng **đúng channel nhận** delivery.
- `prefetch` điều chỉnh số delivery được cấp trước, **không tạo worker threads**. Ví dụ này xử lý tuần tự trong callback của một consumer.
- Khi quá hạn **trước khi xử lý**, ví dụ chọn `basicReject(tag,false)`. Nếu queue **không có DLX**, message có thể bị loại. Chỉ dùng khi nghiệp vụ **cho phép loại/cách ly**; với sự kiện phải giao bằng mọi giá, cần chính sách khác.
- Nếu quá hạn **trong lúc đang xử lý**, ví dụ chỉ ghi `COMPLETED_LATE` sau khi mô phỏng xong; production phải kiểm tra deadline ở **điểm an toàn trước side effect không thể đảo ngược**, có thể hủy/compensate hoặc cho xử lý muộn theo contract.
- `Thread.sleep` chỉ tạo delay lab, **không phải transaction DB thật**. Production phải có idempotency theo eventId, retry có giới hạn và graceful shutdown.
- Nếu `basicAck` không đến broker vì lỗi network, message có thể redeliver sau khi channel đóng. `redelivered` không phải số retry.

## 18. Spring AMQP: cấu hình concurrency và prefetch có giới hạn

Trong Spring Boot với `spring-boot-starter-amqp`, cấu hình listener container kiểu **simple**:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: burst-lab
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 4
        max-concurrency: 8
        prefetch: 10
~~~

| Cấu hình | Ý nghĩa |
| --- | --- |
| `simple.concurrency: 4` | Bắt đầu với bốn consumer song song do container quản lý |
| `simple.max-concurrency: 8` | Giới hạn autoscale nội bộ của simple container khi thỏa điều kiện |
| `simple.prefetch: 10` | Giới hạn thông thường **mỗi consumer** có tối đa 10 delivery chưa ACK |
| `simple.acknowledge-mode: auto` | Container **ACK sau listener thành công** theo semantics Spring, khác AMQP `autoAck=true` |
| `publisher-confirm-type: correlated` | Cho `RabbitTemplate` ghép confirm theo `CorrelationData` |
| `publisher-returns` và `mandatory` | Phát hiện publish không có queue đích cuối |

Với **4 consumer × prefetch 10**, có thể có khoảng **40 delivery unacked** trong phạm vi này. Nếu container tăng lên 8 consumer thì khoảng **80**, chưa tính consumer/service khác. Con số thực còn phụ thuộc batch, broker policies và phiên bản Spring AMQP; phải xem Management UI/metrics chứ không chỉ đọc YAML.

### Listener deadline-aware và xử lý đồng bộ

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class DeadlineAwareTaskListener {
    private final TaskBusinessService service;

    public DeadlineAwareTaskListener(TaskBusinessService service) {
        this.service = service;
    }

    @RabbitListener(queues = "burst.tasks.q")
    public void receive(Message message) {
        var props = message.getMessageProperties();
        Object raw = props.getHeaders().get("deadlineAtEpochMs");
        if (!(raw instanceof Number)) {
            throw new AmqpRejectAndDontRequeueException(
                "Invalid deadline header");
        }

        long deadline = ((Number) raw).longValue();
        if (System.currentTimeMillis() >= deadline) {
            // Chỉ dùng nếu nghiệp vụ cho phép không xử lý quá hạn.
            // Hệ thống thật phải ghi nhận EXPIRED/audit/DLQ phù hợp.
            throw new AmqpRejectAndDontRequeueException(
                "Task expired before processing");
        }

        String eventId = props.getMessageId();
        String payload = new String(
            message.getBody(), StandardCharsets.UTF_8);
        service.processIdempotently(eventId, payload, deadline);
        // Spring AUTO ACK khi listener thành công.
        // Service phải commit trước khi trả về.
    }
}
~~~

`TaskBusinessService` là service nghiệp vụ **cần triển khai riêng**, ví dụ có `@Transactional` và bảng `processed_message(consumer_name,event_id)` để xử lý trùng. Trong production, service phải **kiểm tra lại deadline tại điểm side effect** nếu có bước tốn thời gian; không được coi kiểm tra ở đầu listener là phép bảo đảm cứng rằng toàn bộ transaction sẽ xong trước deadline.

**Spring `AUTO` khác AMQP `autoAck=true`**: Spring container quản lý ACK theo kết quả listener; nếu code nuốt exception rồi return bình thường, framework có thể ACK nghiệp vụ chưa thành công. Với `MANUAL`, phải tự gọi `basicAck(tag,false)` sau commit trên đúng channel. Chọn một mode rõ ràng, không double-ack.

### Spring publisher: gắn tương quan confirm và deadline

~~~java
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public final class TaskPublisher {
    private final RabbitTemplate template;

    public TaskPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publishOnce(String eventId, String payload)
            throws Exception {
        long created = System.currentTimeMillis();
        long deadline = created + 20_000L;
        CorrelationData attempt =
            new CorrelationData(UUID.randomUUID().toString());

        template.convertAndSend(
            "burst.events", "task.created", payload,
            message -> {
                var p = message.getMessageProperties();
                p.setMessageId(eventId);
                p.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                p.setHeader("createdAtEpochMs", created);
                p.setHeader("deadlineAtEpochMs", deadline);
                return message;
            },
            attempt
        );

        var confirm = attempt.getFuture().get(5, TimeUnit.SECONDS);
        if (!confirm.isAck()) {
            throw new IllegalStateException("Broker NACK");
        }
        if (attempt.getReturned() != null) {
            throw new IllegalStateException("Message unroutable");
        }
        // Broker confirm không chứng minh consumer đã commit.
    }
}
~~~

`TaskPublisher` minh họa một **publish attempt** với Spring AMQP hỗ trợ `CorrelationData.getFuture()` và `getReturned()`. **Không retry mù quáng ngay khi `Future.get` timeout**: kết quả có thể là UNKNOWN, broker đã nhận message nhưng confirm bị mất. Một outbox relay production lưu trạng thái bền, giới hạn in-flight, dùng backoff và giữ eventId khi retry.

## 19. Thử policy giới hạn queue trong vhost lab

Trên **môi trường riêng** đã được phép quản trị, có thể đặt policy giới hạn queue test bằng RabbitMQ CLI. Ví dụ:

~~~bash
rabbitmqctl set_policy -p burst-lab burst-bounds '^burst\.tasks\.q$' '{"max-length":8000,"overflow":"reject-publish"}' --apply-to queues
~~~

Tác dụng mục tiêu: queue test `burst.tasks.q` có giới hạn ready khoảng 8.000 message và cơ chế **reject-publish** khi vượt ngưỡng. **Xác minh cú pháp, quyền, phiên bản, loại queue và policy hiệu lực** trên môi trường đang dùng; các policy có mức ưu tiên khác hoặc operator policy có thể ảnh hưởng giá trị thực.

**Đây là ví dụ thao tác lab, không phải lệnh đã chạy.** Tuyệt đối không áp dụng trực tiếp cho production hoặc dùng chung pattern trùng queue thật. Nếu broker từ chối publish theo overflow, publisher phải xử lý confirm/NACK/UNKNOWN và **không được xóa outbox event chưa xác nhận**.

### Vì sao không đặt max-length bằng đúng SLA?

- `max-length=8000` là **giới hạn số ready messages**, không phải “20 giây” trong chính broker.
- Khi throughput thực đổi từ 400 xuống 200 msg/s, 8.000 message có thể cần lâu hơn 20 giây.
- Message **unacknowledged** không biến mất khỏi tổng việc chỉ vì không còn tính trong ready.
- Nếu một event bị dead-letter hoặc rejected, cần chính sách nguồn phát và kết quả nghiệp vụ; không được silently drop lệnh quan trọng.

## 20. Lab A: tạo burst có kiểm soát và ghi số liệu

**Không cần thử đúng 600 msg/s trên môi trường nhỏ.** Bắt đầu với quy mô phù hợp hạ tầng lab. Chỉ chạy trong vhost `burst-lab` và queue riêng, không có consumer ngoài ý muốn.

### Chuẩn bị

1. Tạo vhost/user lab và các environment variables `RABBITMQ_USER`, `RABBITMQ_PASSWORD` ở môi trường được cấp phép.
2. Biên dịch hai ví dụ Java ở mục 16 và 17 với RabbitMQ Java Client trong classpath.
3. Chạy publisher **một lượt ngắn** để tạo topology (có thể phát 1 message), hoặc tạo topology trước bằng công cụ admin; đảm bảo queue ban đầu trống trước mỗi phép đo.
4. Khởi chạy consumer trước, đặt `prefetch=5` và `delayMs=100`.
5. Gửi một đợt message lớn hơn sức xử lý của consumer, nhưng **giới hạn số lượng và thời gian**.

~~~text
# Terminal 1 - consumer lab, 100 ms / task (xấp xỉ 10 msg/s/instance)
java BurstConsumerDemo 5 100

# Terminal 2 - publisher lab, 1000 message, target 100 msg/s
java BurstPublisherDemo 1000 100
~~~

**Không coi `targetRate=100` là tốc độ thực đã đo**; publisher có thể bị giới hạn bởi confirms, OS scheduler hoặc broker. Một consumer với delay 100 ms thường có năng lực nghiệp vụ tối đa gần 10 msg/s theo mô hình tuần tự, chưa tính overhead. Vì vậy hàng đợi có thể tăng trong burst, rồi giảm khi publisher ngừng.

### Ghi số liệu mỗi 5–10 giây

| Thời điểm | Publish accepted/s | Consumer ACK/s | Ready | Unacked | Oldest ready age | p95 end-to-end |
| --- | --- | --- | --- | --- | --- | --- |
| Trước burst | *Đo* | *Đo* | *Đo* | *Đo* | *Đo* | *Đo* |
| Đầu burst | *Đo* | *Đo* | *Đo* | *Đo* | *Đo* | *Đo* |
| Cuối burst | *Đo* | *Đo* | *Đo* | *Đo* | *Đo* | *Đo* |
| Sau burst | *Đo* | *Đo* | *Đo* | *Đo* | *Đo* | *Đo* |
| Hết backlog | *Đo* | *Đo* | *Đo* | *Đo* | *Đo* | *Đo* |

`Oldest ready age` có thể phải được đo **ở ứng dụng** hoặc công cụ chuyên biệt; không mặc định RabbitMQ Management UI có sẵn một metric chính xác cho mọi loại queue.

### Kiểm tra queue bằng CLI

~~~bash
rabbitmqctl list_queues -p burst-lab name messages_ready messages_unacknowledged consumers
~~~

Nếu `ready=0` nhưng `unacked>0`, **chưa** được kết luận công việc đã hoàn tất.

## 21. Lab B: tăng concurrency và kiểm tra giới hạn downstream

Chạy lại bài đo với **hai, bốn, tám consumer** dùng cùng queue, giữ nguyên tốc độ đầu vào và thời gian xử lý giả lập.

| Số consumer | Delay giả lập | Năng lực lý thuyết tối đa, bỏ qua overhead |
| ---: | ---: | ---: |
| 1 | 100 ms/message | 10 msg/s |
| 2 | 100 ms/message/consumer | 20 msg/s |
| 4 | 100 ms/message/consumer | 40 msg/s |
| 8 | 100 ms/message/consumer | 80 msg/s |

**Không tự khẳng định kết quả thực tế đúng bảng**. Đo tốc độ ACK, p95 event age, CPU/RAM, độ công bằng và drain time. Với database thật, tăng concurrency có thể chạm giới hạn connection pool, khóa row hoặc API quota; ở đó throughput có thể ngừng tăng, latency lại tăng.

### So sánh cùng số consumer, khác prefetch

Giữ bốn consumer và thử `prefetch=1, 5, 20, 50` với cùng workload:

- `prefetch=1` thường giới hạn số delivery bị giữ trước, có thể tăng fairness.
- `prefetch=50` có thể làm các consumer nhận nhiều message trước; callback trong demo vẫn xử lý tuần tự.
- Đo số unacked và p95/p99 hoàn tất; **không chọn prefetch cao chỉ vì ready queue giảm nhanh hơn**.

Nếu publisher hoặc consumer có kết nối tới cùng broker qua mạng với độ trễ đáng kể, prefetch cao hơn có thể giúp pipeline; nếu CPU/DB đã bão hòa, prefetch cao chủ yếu tăng số message outstanding.

## 22. Lab C: deadline 20 giây và công việc hết hạn

Với publisher `deadlineAtEpochMs=createdAt+20.000`:

1. Gửi đủ message để backlog tồn tại trên 20 giây (trong **lab**).
2. Quan sát log `EXPIRED_BEFORE_PROCESSING`, `COMPLETED_LATE` và `ACK`.
3. Kiểm tra DLX/DLQ: nếu **không có DLX**, các message bị `basicReject(tag,false)` có thể bị bỏ; không được coi “message đã vào DLQ” nếu chưa xác minh.
4. Thử chính sách riêng cho công việc **có thể bỏ khi trễ** và công việc **bắt buộc xử lý dù muộn**; hai loại phải có queue/routing/SLO riêng nếu cần.
5. Kiểm tra đồng hồ publisher/consumer và xác thực nguồn phát deadline header; tránh tin vào timestamp giả do client không có quyền quyết định.

### Câu hỏi cần trả lời

**SLO 20 giây nghĩa là gì?** Nếu công việc hoàn tất ở giây 23, nên:

- Ghi nhận xử lý muộn và trả trạng thái phù hợp?
- Từ chối trước khi bắt đầu tác dụng nghiệp vụ?
- Hủy một thao tác đã bắt đầu hay thực hiện compensation?
- Chuyển sang queue khác để điều tra?

Các lựa chọn có tác động kinh doanh khác nhau. **Không để một TTL cấp broker quyết định thay hợp đồng nghiệp vụ**.

## 23. Lab D: chính sách overflow và publisher confirms

Chỉ dùng queue thử nghiệm có thể xóa hoặc tạo mới sau lab:

1. Cấu hình queue có `max-length` nhỏ qua policy lab; chọn `overflow=reject-publish`.
2. Dừng consumer lab để message tiếp tục **ready**.
3. Publish nhiều message hơn giới hạn, bật publisher confirms.
4. Quan sát những attempt được ACK/NACK/timeout. **Không** dùng chỉ số `basicPublish` thành công làm bằng chứng.
5. Đối chiếu queue ready và các outbox records chưa confirm.
6. Khởi động consumer, để backlog giảm, sau đó cho publisher relay retry có backoff.

**Kỳ vọng cần kiểm chứng:** khi broker thực sự từ chối publish do overflow, publisher có thể nhận **publisher confirm NACK** theo semantics RabbitMQ. Nếu kết nối đứt trước confirm, trạng thái vẫn có thể **UNKNOWN**. Việc cấu hình một queue giới hạn length không làm tổng unacked tự bị trần đúng bằng giá trị max-length.

### Một phép thử khác: DLX và TTL

Thiết lập queue lab có **message TTL + DLX phù hợp** và cho một message chờ quá TTL. Kiểm tra message expired được dead-letter tới đích nào và cách replay. TTL dùng để **hạn chế thời gian giữ ở queue**, không thay consumer deadline check khi message đã được giao trước hạn.

## 24. Lab E: crash consumer và bài toán phục hồi

Khi một consumer đang giữ nhiều message unacked:

1. Theo dõi `messages_unacknowledged` và các `eventId` đang xử lý.
2. **Dừng đúng process consumer lab** mà bạn sở hữu, không dừng broker/cluster production.
3. Đợi broker nhận biết channel/connection đã đóng và requeue/redeliver những delivery chưa ACK.
4. Chạy consumer mới; kiểm tra số duplicate callback và số side effects thực.
5. Lặp với prefetch thấp/cao để so sánh quy mô recovery.

Điều cần thấy là **số lần delivery có thể lớn hơn số sự kiện duy nhất**, và prefetch cao có thể làm nhiều delivery đang dở dang cùng lúc. Không gọi đó là mất dữ liệu nếu ready đang 0 ở thời điểm đã giao hết; cần đối chiếu unacked và trạng thái commit.

Với **quorum queue**, có thể kiểm thử failover một node lab khi còn đa số; publisher và consumer vẫn phải có cơ chế reconnect, confirms, manual ACK và idempotency. Quorum không loại bỏ duplicate do retry sau mất confirm.

## 25. Đọc dashboard để biết cần làm gì

| Hiện tượng | Khả năng | Hành động ưu tiên |
| --- | --- | --- |
| Ready tăng, ACK/s ổn định, publisher/s cao hơn | Burst vượt sức xử lý | Tính drain time, scale nếu còn downstream headroom |
| Ready giảm nhanh nhưng unacked tăng, p99 xấu | Prefetch/worker queue đang giữ việc | Giảm prefetch/bounded queue, đo consumer wait |
| Ready tăng, consumer CPU thấp, DB latency tăng | DB/API là bottleneck | Giảm concurrency, tối ưu DB, rate limit upstream |
| Publisher confirm latency tăng, broker memory/disk alarm | Broker chịu áp lực tài nguyên | Backpressure publisher, xử lý storage/queue retention |
| NACK/returns tăng khi queue đạt max-length | Admission limit đang tác dụng | Kiểm tra outbox retry/backoff, thông báo caller |
| Redelivery và DLQ tăng sau burst | Retry storm, lỗi dữ liệu/downstream | Phân loại lỗi, giảm retry nóng, điều tra DLQ |
| p95 event age tăng dù ready thấp | Consumer buffering hoặc xử lý chậm | Đo local wait và processing delay |
| Deadline exceeded tăng | Công việc không còn kịp SLO | Điều chỉnh admission, capacity, tách luồng |
| Queue không có leader/quorum | Broker/cluster gặp sự cố | Kích hoạt runbook quorum, pause upstream và bảo vệ outbox |

### Một log có cấu trúc

~~~json
{
  "service": "order-worker",
  "queue": "burst.tasks.q",
  "eventId": "evt-order-1001",
  "createdAtEpochMs": 1795842000000,
  "deadlineAtEpochMs": 1795842020000,
  "consumerReceivedEpochMs": 1795842008000,
  "processingFinishedEpochMs": 1795842012000,
  "prefetch": 10,
  "redelivered": false,
  "outcome": "COMMITTED",
  "ackAction": "ACK_REQUESTED"
}
~~~

Đây là **JSON log ứng dụng minh họa**, không phải RabbitMQ tự phát. `ACK_REQUESTED` nghĩa là ứng dụng đã yêu cầu ACK; nó không chứng minh broker chắc chắn đã nhận khi mạng lỗi. Đừng dùng `eventId`, `deliveryTag`, `messageId` làm nhãn metric Prometheus cho mỗi message vì cardinality cao. Metrics nên tổng hợp theo service, queue, loại kết quả và môi trường.

## 26. Runbook khi burst khiến SLO sắp vỡ

**Giai đoạn phát hiện**

1. Đọc `publish ingress/s`, `ACK/s` và `backlog ready/unacked`.
2. Tính `net growth/s` và ước lượng `drain time` theo throughput hiện tại.
3. Kiểm tra `p95/p99 end-to-end age` và tuổi message cũ nhất khi đo được; không chỉ xem queue length.
4. Kiểm tra cluster/quorum health, disk/memory alarms, CPU/GC, DB latency và API quota.

**Giai đoạn giảm tải**

1. Nếu downstream còn headroom, tăng consumer có giới hạn; theo dõi kết quả chứ không mở vô hạn.
2. Nếu downstream đã bão hòa, **không** tăng consumer liên tục: giới hạn publisher/admission, giảm tác vụ ít ưu tiên, dùng outbox lưu bền khi cho phép trì hoãn.
3. Hạn chế hot retry và giảm tải DLQ/poison-message loops.
4. Kiểm tra threshold max-length/overflow trước khi nó gây reject hoặc drop không mong muốn.
5. Với công việc quá hạn, áp dụng quyết định nghiệp vụ (expired/audit/reject/compensate), không silently ACK thất bại.

**Giai đoạn phục hồi**

1. Để outbox relay retry theo backoff; **giữ eventId** qua các attempts.
2. Giám sát duplicate suppression ở consumer và xác minh transaction idempotent.
3. Kiểm tra backlog drain, p95/p99 latency và deadline violation trở lại bình thường.
4. Đối chiếu message bị return, rejected, expired, dead-lettered, outstanding UNKNOWN và retry exhausted.
5. Ghi postmortem gồm trigger, peak rates, capacity bottleneck, hiệu lực của scale/admission, và cải tiến dự báo.

## 27. Những sai lầm thường gặp

| Kết luận sai | Vì sao nguy hiểm? | Cách nghĩ đúng |
| --- | --- | --- |
| “RabbitMQ nhận được bao nhiêu cũng không sao.” | Queue, RAM và storage hữu hạn; latency tăng | Đặt budget và admission policy |
| “Thêm queue là tốc độ xử lý tự tăng.” | Worker/DB không tăng công suất | Scale bottleneck đúng chỗ |
| “Ready=0 nghĩa là mọi việc xong.” | Delivery có thể đang unacked | Xem ready + unacked + transaction state |
| “Thời gian drain là latency của từng message.” | Drain liên quan luồng vào ròng, waiting liên quan vị trí và service rate | Tính hai đại lượng riêng |
| “Max-length=8000 bảo đảm chờ ≤20 giây.” | Throughput thay đổi, unacked không cùng budget | Dùng như guardrail, đo age/deadline |
| “TTL=20s bảo đảm business complete ≤20s.” | TTL không kiểm soát job đã giao và đang xử lý | Kiểm tra deadline trước side effect |
| “Prefetch=100 tạo 100 worker.” | Prefetch là delivery quota, không phải threads | Bounded concurrency và đo |
| “Scale consumer vô hạn giúp qua mọi burst.” | DB/API có thể là bottleneck | Scale theo downstream headroom |
| “NACK do overflow nghĩa là event mất vĩnh viễn.” | Outbox còn có thể retry an toàn | Theo dõi confirm/UNKNOWN và retry |
| “Confirm ACK nghĩa consumer đã commit.” | Confirm chỉ là kết quả phía broker | Consumer transaction + ACK |
| “Requeue=true tự tạo backoff.” | Có thể hot retry loop | Delay/budget/DLX |
| “Quorum queue không còn bottleneck.” | Quorum có I/O, network, majority limits | Benchmark và runbook |
| “Publisher retry không thể trùng nếu có messageId.” | RabbitMQ không tự deduplicate theo messageId thường | EventId + idempotent consumer |
| “Log mọi message body là cách giám sát tốt.” | Có thể lộ PII/token và tăng storage | Structured metadata/trace, redact |

## 28. Checklist triển khai production

- [ ] Có **throughput SLO** và **p95/p99 end-to-end latency SLO** rõ ràng.
- [ ] Đã ước lượng peak `λ_in`, năng lực `μ`, backlog tối đa và thời gian drain.
- [ ] SLO latency được chia thành publish, queue wait, consumer wait và processing.
- [ ] Có cơ chế đo **tuổi event/deadline** đáng tin, không chỉ nhìn ready queue.
- [ ] Queue có giới hạn số message/byte, retention/TTL/overflow theo hợp đồng nghiệp vụ.
- [ ] Chính sách reject/drop được thiết kế có chủ đích; công việc bắt buộc xử lý không bị mất âm thầm.
- [ ] Có rate limit/admission control khi capacity không còn; caller nhận phản hồi rõ.
- [ ] Autoscale có maximum, cooldown và kiểm tra downstream headroom.
- [ ] Prefetch, consumer count và worker pool đồng bộ với DB/API capacity, RAM và GC.
- [ ] Có publisher confirms, xử lý return/NACK/UNKNOWN, outbox bền và backoff/jitter.
- [ ] Consumer ACK sau transaction, idempotency theo eventId, không multi-ack sai.
- [ ] Có deadline-aware processing ở consumer nếu nghiệp vụ mất giá trị khi quá hạn.
- [ ] Có retry giới hạn, DLX/DLQ được test và quy trình replay có audit.
- [ ] Có dashboard publish/s, ACK/s, ready/unacked, p95/p99 age, deadline violations, DB latency và RAM/GC.
- [ ] Đã thử burst, consumer crash, broker/node failover và outbox recovery trên lab/staging.
- [ ] Chọn classic/quorum và replication phù hợp, quản lý disk/memory alarms và failure domains.
- [ ] Có vhost/ACL ít quyền, TLS khi cần, secrets an toàn, log không lộ thông tin nhạy cảm.

## 29. Câu hỏi tự đánh giá

1. Vì sao queue chỉ **hấp thụ** burst chứ không tự làm năng lực xử lý tăng?
2. Tốc độ vào 600 msg/s, tốc độ ACK thành công 400 msg/s trong 90 giây, backlog tăng xấp xỉ bao nhiêu?
3. Sau burst, tốc độ đến là 300 msg/s, tốc độ ra 400 msg/s. Xả 18.000 backlog mất bao lâu, trong mô hình lý tưởng?
4. Vì sao thời gian drain backlog **không bằng** thời gian chờ của từng message?
5. Nếu queue wait budget là 20 giây và throughput thực 400 msg/s, ngưỡng ready backlog ước lượng là bao nhiêu? Điều kiện nào làm ước lượng sai?
6. Khi hệ thống chưa ổn định trong burst, vì sao không được dùng Little’s Law như một phép bảo đảm p99?
7. Nếu DB chỉ chịu được 450 transactions/s, việc tăng số consumer lên 30 có làm hệ thống xử lý 600 msg/s chắc chắn không?
8. Prefetch cao có thể khiến ready giảm nhưng p95/p99 end-to-end latency tăng như thế nào?
9. `max-length` và `max-length-bytes` có giới hạn tổng ready + unacked không?
10. Khi chọn `overflow=reject-publish`, publisher cần xử lý những kết quả nào và outbox có vai trò gì?
11. Vì sao message TTL không thay consumer kiểm tra deadline?
12. Khi message hết deadline trước xử lý, vì sao phải có quyết định nghiệp vụ rõ về discard, reject, audit hoặc compensation?
13. `basicNack(tag,false,true)` không có backoff có thể gây hậu quả gì vào lúc broker đang quá tải?
14. Tại sao autoscaler chỉ nhìn CPU consumer có thể phản ứng sai khi DB là bottleneck?
15. Hãy thiết kế một bài lab so sánh 1, 4 và 8 consumer cùng prefetch; bạn phải giữ các biến nào cố định và đo các chỉ số gì?
16. Một publisher mất confirm trong lúc burst: vì sao không được xóa outbox event hoặc tạo eventId mới để retry?
17. Quorum queue có loại bỏ duplicate do publisher retry sau timeout không?
18. Lập một runbook khi queue age và deadline violations tăng nhưng `messages_ready` gần 0.

## 30. Tài liệu tham khảo

- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): in-flight quota theo consumer/channel.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue lifecycle và quản lý message.
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): max-length, max-length-bytes, overflow policies.
- [RabbitMQ — Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl): TTL/expiration và hành vi expiry.
- [RabbitMQ — Flow Control](https://www.rabbitmq.com/docs/flow-control): internal flow control và tài nguyên publisher.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): publisher blocking khi resource alarms.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): hai chiều xác nhận và delivery lifecycle.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): overflow/reject/expiration và dead-letter.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, resource management và delivery limits.
- [RabbitMQ Java Client API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/): `basicPublish`, `basicQos`, `basicAck` và confirms.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/): `RabbitTemplate`, correlated confirms, `@RabbitListener`, prefetch và acknowledgement mode.

### Ghi nhớ

**Hấp thụ burst là dùng queue để chuyển tải đột biến thành backlog có giới hạn, không phải tăng năng lực xử lý vô hạn.** Muốn vừa chịu được peak vừa kiểm soát thời gian chờ, phải tính **`λ_in − μ`, backlog, drain time**, đo **p95/p99 end-to-end latency** và giữ **budget deadline**. Khi consumer/DB còn headroom, scale có giới hạn; khi downstream bão hòa, phải **giảm tốc độ admit, phân loại ưu tiên hoặc phản hồi quá tải**. Prefetch và concurrency phải vừa sức RAM/DB, còn **max-length/overflow/TTL chỉ là guardrails**, không thay kiểm tra deadline tại consumer. Để không mất hoặc nhân đôi tác dụng nghiệp vụ khi retry/failover, phối hợp **publisher confirms + outbox + consumer ACK sau commit + idempotency**, retry có backoff, DLX/DLQ, quorum/backup, metrics và runbook phục hồi.
