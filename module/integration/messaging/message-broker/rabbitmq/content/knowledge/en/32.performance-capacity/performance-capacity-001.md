# Xác định thông lượng, độ trễ và mức an toàn cần đạt

> **Chương:** Hiệu năng và dung lượng  
> **Phạm vi:** RabbitMQ AMQP 0-9-1, Spring AMQP/Java, classic queue, quorum queue, xác định SLO, lập ngân sách tài nguyên và kiểm thử tải trên broker/cluster riêng. Các con số trong bài là **giả định minh họa**, không phải cam kết hiệu năng của RabbitMQ.

## 1. Bài toán: nhanh đến đâu mới được gọi là đủ?

Một nền tảng thương mại điện tử dùng RabbitMQ cho `order.created`, `payment.captured` và `notification.requested`. Trong giờ bình thường producer gửi 1.000 message/giây, giờ cao điểm gửi 6.000 message/giây. Một số event được route vào hai queue. Consumer gọi database, API bên ngoài và ACK sau khi xử lý.

Đội phát triển chạy một bài benchmark với payload 12 byte, queue đơn, không publisher confirm, không consumer ACK và đạt throughput rất cao. Từ đó kết luận hệ thống production đã đủ sức xử lý đỉnh tải. Kết luận này thiếu cơ sở: tải thật có payload lớn hơn, nhiều queue, persistent messages, quorum replication, network TLS, database và retry. Benchmark nhanh hơn không nhất thiết cho biết **mức an toàn khi có node lỗi hoặc consumer bị chậm**.

Câu hỏi phải trả lời trước khi chọn số node, kích thước máy, prefetch hay worker count:

1. Tải **đến** bao nhiêu message/s, bao nhiêu byte/s và tăng đột biến trong bao lâu?
2. Một message được route vào **bao nhiêu queue**? Có fanout, retry hay DLQ?
3. Broker, publisher và consumer phải đáp ứng độ trễ **p95/p99** nào, ở đoạn nào của hành trình?
4. Có được mất message không? Có chấp nhận duplicate/redelivery không? Có yêu cầu giữ thứ tự không?
5. Hệ thống cần chạy thế nào khi một node hoặc một availability zone gặp sự cố?
6. Giới hạn backlog, thời gian drain, RAM, dung lượng đĩa và publisher backpressure cần bao nhiêu?
7. Đo bằng phương pháp nào để biết **công suất bền vững** thay vì con số burst cực đại?

**Mục tiêu học tập:** Biết chuyển yêu cầu nghiệp vụ thành SLI/SLO có thể đo, mô hình capacity có giả định minh bạch, ngưỡng tài nguyên an toàn, benchmark tái lập và điều kiện go/no-go trước production.

## 2. Ba trục yêu cầu: thông lượng, độ trễ và độ an toàn

| Trục | Cần định nghĩa | Điều thường bị hiểu sai |
| --- | --- | --- |
| **Thông lượng (throughput)** | Publish/giây, message vào queue/giây, ACK/giây, byte/giây, business success/giây | Publish nhanh đồng nghĩa xử lý nghiệp vụ nhanh |
| **Độ trễ (latency)** | Thời gian publish → confirm, chờ queue, xử lý listener, end-to-end; p50/p95/p99 | Latency trung bình thấp có nghĩa mọi khách hàng đều nhanh |
| **Mức an toàn (safety/reliability)** | Mất mát chấp nhận được, trùng lặp, khả năng recover, RPO/RTO, headroom | Cluster ba node và queue durable tự tạo exactly-once |

Ví dụ một **bản thỏa thuận SLO giả định**:

| Chỉ tiêu | Mục tiêu minh họa | Điều kiện đo |
| --- | --- | --- |
| Lưu lượng vào giờ đỉnh | 6.000 event/s trong 15 phút | Payload và routing tương ứng traffic thật |
| Công suất ở trạng thái khỏe | Đạt ít nhất 6.000 event/s **với headroom** | Không có backlog tăng kéo dài, không alarm |
| Công suất sau lỗi một node | Vẫn đáp ứng peak quan trọng hoặc có shedding được phê duyệt | Quorum còn đa số; cluster đã hội tụ |
| Publisher confirm p99 | Không quá 300 ms | Persistent publish, queue type/tải thật, đo tại producer |
| Queue waiting p99 | Không quá 2 giây | Tính từ enqueue đến consumer start |
| End-to-end p99 | Không quá 5 giây | Từ event tạo đến DB business commit |
| Message loss | Không chấp nhận mất **event đã được xác nhận theo hợp đồng** | Publisher confirms, outbox, durable queue |
| Duplicate handling | At-least-once, xử lý nghiệp vụ idempotent | Stable event ID, inbox/unique constraint |
| RTO sau lỗi một node | Ví dụ phục hồi luồng trong 60 giây | Thử có kiểm soát, tính cả reconnect và leader election |
| Backlog recovery | Ví dụ drain trong 10 phút sau outage | Lưu lượng mới vẫn tiếp tục tới |

Mọi số liệu ở bảng chỉ để **minh họa cách viết yêu cầu**, phải được chủ hệ thống chốt theo tải và rủi ro thực tế. Đừng coi `p99=300ms` là thông số kỹ thuật bảo đảm bởi RabbitMQ ở mọi workload.

## 3. Phân biệt các loại thông lượng trước khi đo

Trong RabbitMQ, một publish vào exchange và một ACK của consumer không thể thay thế lẫn nhau:

```mermaid
flowchart LR
    P["Publisher: 1 publish"] --> X{{"Topic/Fanout exchange"}}
    X --> Q1[("Orders queue")]
    X --> Q2[("Analytics queue")]
    Q1 --> C1["Consumer orders"]
    Q2 --> C2["Consumer analytics"]
    C1 -->|"consumer ACK"| Q1
    C2 -->|"consumer ACK"| Q2
    X -. "publisher confirm" .-> P
```

| Đơn vị | Ví dụ | Cách dùng |
| --- | --- | --- |
| Event/s | Sự kiện nghiệp vụ duy nhất có `eventId` | Đánh giá nhu cầu và tác dụng phụ |
| Publish/s | Lượt publisher gửi `basic.publish` | Đánh giá producer và exchange |
| Enqueue/s | Lượt message được route vào queue | Đánh giá sức tải mỗi queue |
| Delivery/s | Lượt message được giao (có thể gồm redelivery) | Đánh giá broker/consumer |
| ACK/s | Delivery được consumer xác nhận | Đánh giá tiến triển xử lý ở broker |
| Business success/s | Đơn hàng đã commit hoặc API đã hoàn thành | Đánh giá công suất **thật** của hệ thống |
| Bytes/s | Tổng payload, protocol overhead, replication | Đánh giá network, disk và chi phí |

**Ví dụ fanout:** 1.000 publish/s đi vào một exchange có ba queue cùng nhận thì broker có thể tạo 3.000 enqueue/s. Nếu message bị redeliver, delivery/s có thể cao hơn enqueue/s. Không được lấy tổng delivery/s làm số event nghiệp vụ thành công.

**Sự khác biệt khác:** Publisher confirm ACK xác nhận broker xử lý publish theo semantics queue type; nó **không** xác nhận một consumer đã ghi DB. Consumer ACK không chứng minh publisher không thể retry tạo một message trùng ID.

### 3.1. Công suất bền vững khác công suất cực đại

- **Burst throughput:** tốc độ đạt trong thời gian ngắn trước khi queue/memory/disk/backlog tích tụ.
- **Sustained throughput:** tốc độ có thể duy trì trong khoảng dài hơn, ổn định p95/p99, backlog, disk và resource alarms.
- **Degraded throughput:** tốc độ khi một node/zone/backend lỗi nhưng business vẫn phải chạy.
- **Recoverable throughput:** tốc độ **vượt lưu lượng mới đến** đủ để drain backlog sau sự cố.

Một đồ thị publish 20.000/s trong 30 giây không bảo đảm hệ thống xử lý 20.000/s trong một giờ.

## 4. Độ trễ phải được phân rã theo chặng

Đối với message `evt-123`:

```mermaid
sequenceDiagram
    participant B as Business service
    participant P as Publisher
    participant R as RabbitMQ
    participant C as Consumer
    participant D as Database
    B->>P: Tạo sự kiện
    P->>R: basic.publish
    R-->>P: Publisher confirm
    Note over P,R: Publish-to-confirm latency
    R->>C: basic.deliver
    Note over R,C: Queue waiting latency
    C->>D: Xử lý và commit
    D-->>C: Commit OK
    C-->>R: basic.ack
    Note over B,D: End-to-end từ event tạo đến commit nghiệp vụ
```

Các mốc cần đo khác nhau:

| Chỉ số latency | Bắt đầu | Kết thúc | Ý nghĩa |
| --- | --- | --- | --- |
| Publish API latency | Trước gọi `convertAndSend` | Lời gọi trả về | Thời gian ghi/gửi phía ứng dụng, **không phải** confirm |
| Publisher confirm latency | Lúc publish | Callback confirm ACK/NACK | Thời gian tới khi broker phát xác nhận |
| Queue waiting latency | Khi message vào queue | Lúc consumer bắt đầu xử lý | Độ trễ backlog, queue scheduling |
| Consumer processing latency | Listener bắt đầu | Commit nghiệp vụ | DB/API/CPU và logic xử lý |
| Consumer ACK latency | Listener nhận | Broker xác nhận/đếm ACK | Bao gồm xử lý và thời gian truyền ACK |
| End-to-end latency | Business event được tạo | Side effect được commit hoặc kết quả nghiệp vụ hoàn tất | SLI gần nhất với trải nghiệm hệ thống |

**Không cộng các p99 riêng lẻ để tuyên bố “p99 end-to-end” chính xác.** Percentile của tổng không bằng tổng percentile của các chặng nói chung; phải đo **phân phối end-to-end thực**.

### 4.1. Đo p50, p95, p99 và tail latency

Giả sử 10.000 event có thời gian hoàn tất:

- p50 = 120 ms: một nửa nhanh hơn hoặc bằng khoảng đó.
- p95 = 700 ms: khoảng 95% không chậm hơn mức đó.
- p99 = 2.500 ms: khoảng 1% message chậm hơn mức đó.

Nếu nghiệp vụ yêu cầu p99 dưới 1 giây thì hệ thống **không đạt**, dù average chỉ 180 ms.

Phải thu sample và xây histogram/timer đúng để tính percentile theo cửa sổ, phân biệt **measurement bias** và clock skew. Sử dụng monotonic clock (`System.nanoTime()`) cho độ trễ trong **cùng process**. Với timestamp qua hai máy, cần đồng bộ NTP và trace propagation, cộng sai số đồng hồ vào diễn giải.

### 4.2. Percentile không mô tả tất cả

Bổ sung throughput, timeout rate, message age, max latency, error/duplicate rate và backlog. Nếu test đánh rơi những request timeout khỏi histogram, p99 chỉ của **những request thành công** có thể trông rất đẹp trong khi người dùng gặp lỗi.

Một hệ thống có 1.000 message/s và 0,5% timeout cần report cả **latency p99 của success** lẫn **timeout/loss** theo cùng cửa sổ.

## 5. Định nghĩa “mức an toàn” trước khi tối ưu

Từ “an toàn” trong capacity planning phải bao gồm nhiều lớp:

| Bảo đảm | Cần hỏi | Cơ chế/đo lường |
| --- | --- | --- |
| Delivery | Có được bỏ mất message đã nhận từ upstream? | Outbox, confirms, queue persistence, logs |
| Processing | Cho phép xử lý trùng sau redelivery? | Idempotent consumer, inbox, unique constraint |
| Ordering | Cần thứ tự toàn queue hay theo `orderId`? | Kiểm soát partition/consumer concurrency, reorder policy |
| Availability | Khi mất một node, queue cần tiếp tục xử lý? | Quorum replica count/leader, failure test |
| RPO | Mất dữ liệu tối đa chấp nhận được khi sự cố | Xác định theo **business event** và confirm status |
| RTO | Thời gian để xử lý bình thường trở lại | Reconnect, election, backlog drain |
| Capacity headroom | Tải tăng bao nhiêu trước khi quá tải? | Giới hạn utilization đo được |
| Resource safety | Có ngăn disk đầy, RAM cạn và file descriptors hết? | Watermarks, guardrails, quotas, alarms |

**At-least-once** thường phù hợp khi nghiệp vụ cần giữ event: chấp nhận redelivery/duplicate rồi xử lý idempotent. **Exactly-once end-to-end** không tự xuất hiện chỉ vì bật durable queue + quorum + confirms; cần thiết kế transaction boundary và dedup trong dữ liệu nghiệp vụ.

Không giảm an toàn dữ liệu chỉ để đạt con số benchmark: bật no-ack, tắt confirms và dùng non-persistent messages có thể tăng throughput nhưng phá hợp đồng đã thống nhất.

## 6. Lấy profile tải từ ứng dụng thực tế

Trước khi tính dung lượng, phải có **workload profile**. Một bản ghi yêu cầu:

| Thuộc tính | Ví dụ giả định | Vì sao quan trọng |
| --- | --- | --- |
| Business event types | `order.created`, `payment.captured` | Mỗi loại có SLO/retention khác nhau |
| Baseline arrival | 1.000 events/s | Quy mô hoạt động thường xuyên |
| Peak arrival | 6.000 events/s trong 15 phút | Kịch bản giờ cao điểm |
| Burst shape | 12.000 events/s trong 20 giây | Buffer, network và tail latency |
| Payload p50/p95/p99 | 1 KiB / 2 KiB / 8 KiB | Byte throughput, disk/network, serialization |
| Fanout | Trung bình 2 queue/event, tối đa 4 | Tổng enqueue/delivery; số copy |
| Queue type | Classic, quorum, stream | Disk/replication/consumer semantics |
| Publisher confirm | Bật, `correlated`, có giới hạn outstanding | Latency và độ bền |
| Consumer ACK | Manual/Spring AUTO, không no-ack | Throughput và redelivery |
| Processing time | p50 50 ms, p99 300 ms | Worker concurrency, backlog |
| Retention/retry | TTL, DLQ, retry policy | Dung lượng đĩa, hot loops |
| Failure domain | 3 node, chịu mất 1 node | Degraded capacity |
| Traffic topology | N producer, M consumer, vhost/queue | Connection/channel/file descriptor budget |

Các số này **không phải dữ liệu đã đo của một hệ thống cụ thể**. Lấy từ business forecast, logs, metrics, traces và phép thử với payload thật đã ẩn dữ liệu nhạy cảm.

Cần quan sát **phân phối** chứ không chỉ trung bình: một message 8 KiB trong 1% tail có thể ảnh hưởng disk/network và processing hơn một message 1 KiB. Nếu workload có fanout, xác định tỷ lệ theo **loại sự kiện** và **đích queue**, không chỉ trung bình vô điều kiện.

## 7. Mô hình capacity: tính event, delivery và byte riêng

Một bộ công thức sơ bộ:

```text
R_event     = business events per second
F           = số queue nhận một event, tính trung bình theo routing thực
R_enqueue   ≈ R_event × F

B_payload   = byte payload/event trung bình (chưa gồm overhead)
B_ingress   ≈ R_event × B_payload
B_enqueue   ≈ R_enqueue × B_payload

R_delivery  = R_enqueue + redelivery extra + backlog drain
              - số message còn chờ (trong cửa sổ)

R_success   = số business transactions đã commit / second
```

**Đừng lấy các công thức trên làm bộ đếm thực tế của RabbitMQ.** Replication trong quorum queue, protocol frame, headers, TLS, quorum log, disk WAL/index, paging, retry và dead-letter đều tạo overhead ngoài payload. `R_delivery` còn phụ thuộc queue lag và no-ack semantics.

### 7.1. Ví dụ tải peak

Giả sử:

- `R_event = 6.000 events/s`.
- Mỗi event route tới trung bình 2 queue.
- Trung bình mỗi payload 2 KiB (2.048 byte).
- Producer dùng confirms, consumer cần ACK.

Ta có:

```text
R_enqueue   = 6.000 × 2 = 12.000 enqueue/s
B_ingress   = 6.000 × 2 KiB = 12.000 KiB/s ≈ 11,72 MiB/s
B_enqueue   = 12.000 × 2 KiB = 24.000 KiB/s ≈ 23,44 MiB/s
```

Đây là **lưu lượng payload logic**. Đừng dùng 23,44 MiB/s làm “disk write/s chính xác” hoặc “traffic mạng cluster chính xác” vì tùy queue type, replication, compression và overhead.

Nếu cả hai queue đều cần consumer riêng, ứng dụng cần xử lý tới **12.000 delivery/s** ở trạng thái không backlog/redelivery. Nếu một queue chỉ cần 1.000/s thì cộng hai queue thành “12.000/s đủ” có thể che việc queue quan trọng đang chậm.

### 7.2. Tính cả công suất consumer

Nếu một worker xử lý trung bình 50 ms và **không có concurrency nội bộ**:

```text
Theoretical service rate per worker ≈ 1 / 0,05 s = 20 messages/s

Để xử lý 6.000 msg/s:
  tối thiểu lý thuyết ≈ 6.000 / 20 = 300 worker slot đồng thời
```

**Đây là ví dụ minh họa định luật tốc độ–thời gian, không phải đề xuất chạy 300 threads.** Nhiều workload I/O async cho phép khác mô hình một worker/thread; thread pool, DB connection pool, external API quota và CPU quyết định throughput thật. Test thực tế phải đo **business success/s** và processing latency trong cấu hình production tương đương.

## 8. Little's Law, backlog và khả năng bắt kịp tải

**Little's Law** tại trạng thái ổn định:

\[
L = \lambda W
\]

Trong đó:

- `L`: số công việc trung bình trong hệ thống đang xét.
- `λ`: tốc độ hoàn tất ổn định (work/s) của **cùng luồng đó**.
- `W`: thời gian trung bình một công việc ở trong hệ thống.

Nếu queue+consumer xử lý ổn định 2.000 message/s và thời gian từ enqueue tới ACK trung bình 0,25 giây, hệ thống có thể có xấp xỉ **500 message trung bình in-flight/in-system** theo định nghĩa đường đo.

**Điều kiện quan trọng:** Little's Law áp dụng cho trung bình ở trạng thái đủ ổn định và định nghĩa hệ thống nhất quán. Không lấy p99 latency nhân với peak arrival rate rồi gọi đó là Little's Law.

### 8.1. Khi tốc độ đến lớn hơn tốc độ xử lý

Giả sử một queue nhận `λ=6.000 msg/s` nhưng consumer chỉ ACK `μ=4.000 msg/s` trong 10 phút, không TTL/drop và phần tăng tích lũy chủ yếu là message chưa hoàn tất.

```text
Backlog growth ≈ max(0, λ - μ) × duration
               = (6.000 - 4.000) × 600
               = 1.200.000 messages

Body-only at 2 KiB/message ≈ 2,29 GiB
```

Với quorum queue có ba replica, chỉ riêng body *trên ba bản lưu* đã tương ứng xấp xỉ **6,87 GiB dữ liệu logic được nhân bản** nếu toàn bộ message giữ lại và mỗi replica lưu cùng payload. Đây **không phải dự báo disk usage**, vì RabbitMQ có metadata, segment, log/compaction, và thu hồi đĩa không tức thì.

### 8.2. Thời gian drain backlog

Giả sử sau outage, consumer xử lý được `μ=8.000 msg/s`, trong khi producer **vẫn gửi 6.000 msg/s**:

```text
Net drain rate     = μ - λ = 2.000 msg/s
Time to clear      = backlog / net drain rate
                   = 1.200.000 / 2.000
                   = 600 giây = 10 phút
```

Nếu `μ ≤ λ`, backlog không thể drain khi lưu lượng mới giữ nguyên; phải tăng xử lý, giảm nhận, hoặc chấp nhận thời gian drain lâu hơn. Kiểm tra SLA backlog recovery **khi producer vẫn hoạt động**, không chỉ khi dừng producer trong bài benchmark.

## 9. Headroom: không thiết kế để luôn sát giới hạn

**Headroom** là công suất dư để hấp thụ burst, tăng trưởng, retry và sự cố. Một công thức lập kế hoạch dùng **công suất bền vững đã được benchmark**:

```text
Peak required business rate = R_peak
Mức sử dụng công suất đo được muốn giữ = U_target (ví dụ 70%)

Minimum demonstrated sustainable rate >= R_peak / U_target

R_peak = 6.000 event/s; U_target = 0,70
=> Cần chứng minh sustainable capacity >= 8.572 event/s
```

**70% chỉ là mục tiêu dự phòng giả định của đội vận hành**, không phải khuyến nghị cứng của RabbitMQ hay giới hạn CPU/RAM. Một queue đơn có thể bão hòa leader/disk path trước khi CPU cluster đạt 70%.

### 9.1. Công suất khi mất một node

Với cluster ba node, không được mặc định mất một node = mất đúng 1/3 throughput. Phân phối queue leaders, quorum replicas, disk, network và client reconnect tạo ra tác động phi tuyến.

Đo riêng:

1. **Healthy:** ba node hoạt động, đạt throughput và p99 SLO.
2. **N-1:** dừng một node trong cluster **test**, chờ leader election và client reconnect. Đo throughput trong lúc chuyển đổi, sau hội tụ và thời gian phục hồi.
3. **N-1 zone:** khi kiến trúc yêu cầu chịu mất availability zone, kiểm thử mất zone; nó khác mất một node.

Nếu yêu cầu tiếp tục xử lý peak 6.000 event/s sau N-1, công suất **đã đo ở trạng thái N-1** phải đủ 6.000 event/s và headroom được phê duyệt. Quorum còn đa số **không đồng nghĩa performance SLO còn đạt**.

| Kịch bản | Traffic kiểm thử | Điều kiện đạt |
| --- | --- | --- |
| Baseline | 1.000 event/s liên tục | Không backlog tăng, latency ổn định |
| Peak | 6.000 event/s trong 15 phút | p99 và resource trong SLO, consumer không tụt lại |
| Burst | 12.000 event/s trong 20 giây | Không mất event đã xác nhận, backlog drain đúng hạn |
| Node failure | Peak quan trọng trong N-1 | Queue đủ quorum, client hồi phục, success rate đạt |
| Consumer chậm | Peak + giả lập DB latency | Backpressure và disk/RAM vẫn trong guardrails |
| Recovery | Producer tiếp tục peak, worker khôi phục | Backlog về ngưỡng trong RTO/drain SLO |

## 10. Ngân sách CPU, RAM, disk, network và connection

Throughput không thể được quy về một con số msg/s chung chung:

| Nguồn lực | Nguồn tiêu thụ | Chỉ số cần quan sát |
| --- | --- | --- |
| CPU | Routing, TLS, quorum consensus, nhiều connection | CPU, Erlang scheduler/run queue |
| RAM | Queue metadata, buffers, connection/channel state | `mem_used`, `mem_limit`, memory alarm |
| Disk | Persistent message, quorum logs, retry/DLQ, index, fsync | Disk free, IOPS, write latency, disk alarm |
| Network | Publisher ingress, consumer egress, fanout, replication | Bytes/s trên NIC và intra-cluster links |
| File descriptors | Socket, files, queue internals | `fd_used` và `fd_total` |
| Erlang processes | Connection, channel, queue processes | `proc_used` và `proc_total` |
| Publisher | Pending confirm, outbox, connection pool | Confirm p99, outstanding count, retry rate |
| Consumer | DB/API quota, thread pool, heap, prefetch | Processing p99, business success/s, Unacked |

### 10.1. Memory alarm và publisher backpressure

RabbitMQ có `vm_memory_high_watermark` để bảo vệ node. Theo Production Deployment Guidelines, giá trị mặc định thường là `vm_memory_high_watermark.relative = 0.6` dựa trên RAM khả dụng mà RabbitMQ xác định. Khi chạm watermark, broker có thể **chặn publisher connections** để tránh vượt tài nguyên.

**Không chỉnh watermark lên sát 100% chỉ để tăng benchmark.** OS page cache, filesystem, network buffers và các tiến trình khác cũng dùng RAM. Khi broker chặn publish, producer phải có backpressure/retry và outbox giới hạn kích thước. Quan sát `connection.blocked`, confirm latency và tốc độ backlog; không chỉ quan sát RAM usage.

### 10.2. Disk free limit, backlog và log replication

RabbitMQ có `disk_free_limit`. Mức mặc định rất nhỏ phù hợp local development hơn production; khi disk free thấp, broker có thể chặn publishing, và nếu disk thực sự đầy có nguy cơ lỗi nghiêm trọng.

```text
Disk cần dự trù ≳
  persistent message bodies
+ replication/log/metadata/index overhead
+ queue retry + DLQ + retained messages
+ backlog trong sự cố xấu nhưng khả dĩ
+ free-space safety margin trước disk alarm
```

Ví dụ `body bytes × 3` cho quorum group ba thành viên chỉ là xấp xỉ **lượng payload logical có thể được nhân bản**, không phải dự báo disk usage chính xác. Journal, segment, fsync, compaction và dữ liệu đã ACK nhưng chưa thu hồi đĩa có thể làm footprint lớn hơn. Cần **đo disk footprint thực tế** khi chạy benchmark đủ lâu.

Đừng thử làm đầy disk trên cluster đang phục vụ ứng dụng khác. Dùng môi trường cô lập/quota và rollback có kiểm soát.

### 10.3. Capacity của network, file descriptor và client

Một event được fanout tới nhiều queue và quorum-replicate giữa các node có thể làm network bandwidth thực tế lớn hơn nhiều lần payload ingress. Kiểm tra cả node nhận AMQP và leader/replica đang nhận intra-cluster traffic.

Connection/channel count lớn có thể làm `fd_used`, process count và memory tăng, dù message rate nhỏ. Ngược lại, tăng connections không luôn tăng throughput; đôi khi làm nóng TCP/TLS handshake, thread scheduling hoặc broker metadata. Benchmark với số producer/consumer gần thực tế.

## 11. Chọn queue type theo hợp đồng an toàn

| Tiêu chí | Classic queue | Quorum queue | Stream |
| --- | --- | --- | --- |
| Mục tiêu | Queue công việc thông thường | Queue có replication/consensus để tăng safety | Event log có retention và replay |
| HA queue data | Không có replication cổ điển kiểu quorum trong RabbitMQ 4.x | Leader và replica, cần đa số | Có cơ chế replication/consumer offset riêng |
| Confirms | Cần cho message quan trọng | Quan trọng để xác nhận quorum đã nhận | Dùng confirm/ack phù hợp stream protocol |
| Consumer | ACK cho at-least-once | ACK, có delivery limit/poison handling | Offset tracking khác queue AMQP thông thường |
| Chi phí | Phụ thuộc persistence, topology | Disk I/O, replication, consensus, payload size | Phụ thuộc retention và subscriber |
| Phù hợp | Worker queue theo mức rủi ro | Đơn hàng, thanh toán, lệnh yêu cầu survive node failure | Replay, audit, fanout lớn, backlog dài |

Quorum queue xác nhận publish khi được **chấp nhận bởi đa số thành viên** theo semantics của quorum queue. Nó thường đòi disk nhanh và chịu tác động bởi payload size, số replica và topology. Điều đó không tự tạo exactly-once end-to-end.

**Đừng tìm “queue nhanh nhất” từ một benchmark không cùng điều kiện:** Phải cố định message size, queue count, replication, confirms, consumer ACK, network và resource SLO trước khi so sánh.

### 11.1. RPO, RTO, duplicate và ordering

- **RPO:** mức mất event **đã được xác nhận theo hợp đồng** chấp nhận được.
- **RTO:** thời gian từ lỗi đến khi hệ thống xử lý theo SLO trở lại.
- **Duplicate:** producer có thể mất confirm sau khi broker đã chấp nhận message rồi retry; consumer cũng có thể bị redeliver sau connection failure. Dùng `eventId` ổn định và inbox/idempotency.
- **Ordering:** tăng concurrency/prefetch/retry có thể làm kết quả xử lý không còn theo thứ tự sự kiện; nếu cần thứ tự theo `orderId`, thiết kế partition/serialization và đo riêng throughput.
- **Outbox:** nếu DB commit và publish là hai thao tác độc lập, cần transactional outbox hoặc mô hình tương đương để không mất event giữa hai hệ thống.

**Không tuyên bố exactly-once bằng cách bật publisher confirm + durable queue + consumer ACK.** Chúng giải quyết những failure mode khác nhau và vẫn có vùng không chắc chắn khi connection lỗi.

## 12. Điều chỉnh an toàn làm thay đổi throughput thế nào?

| Cơ chế | Tác động tới hiệu năng | Nguy cơ khi dùng sai |
| --- | --- | --- |
| Publisher confirms | Thêm xác nhận, có thể tăng latency | Chờ từng confirm đồng bộ làm throughput rất thấp |
| Confirm window | Nhiều publish outstanding để tận dụng đường truyền | Quá lớn làm memory/pending và recovery khó kiểm soát |
| Consumer ACK | Đảm bảo requeue khi consumer chưa xác nhận | ACK trước commit gây mất business effect |
| Prefetch | Giữ consumer có message sẵn | Quá lớn tăng Unacked/fairness issues |
| Retry + backoff | Giảm transient failures có kiểm soát | Retry không giới hạn tạo redelivery hot loop |
| DLQ | Cách ly poison message | DLQ cũng cần giới hạn/monitoring; message có thể nằm lâu |
| TTL | Giới hạn tuổi dữ liệu hợp đồng cho phép | Message expire, không phù hợp khi cấm mất dữ liệu |
| Queue max-length/overflow | Ngăn backlog vượt ngân sách | `drop-head` có thể xóa message, `reject-publish` làm publisher xử lý lỗi |
| Backpressure/outbox | Giữ upstream không gây quá tải broker | Outbox cũng cần quota, drain rate, error handling |

**Không hạ mức an toàn để có benchmark đẹp.** Với yêu cầu bảo toàn event, test có confirms, persistent messages, ACK và retry/idempotency đúng hợp đồng. Nếu overflow chọn drop để bảo vệ broker, phải được nghiệp vụ chấp thuận.

### 12.1. Prefetch và concurrency

20 consumers với `prefetch=100` có thể giữ khoảng **2.000 delivery unacked** trong trường hợp đủ traffic, nhưng đó không phải 2.000 thread xử lý đồng thời. Tăng prefetch có thể cải thiện throughput do giảm idle, nhưng cũng làm Unacked tăng, gây phân phối không đều và tăng số message cần redeliver sau lỗi.

Tăng concurrency chỉ giúp khi bottleneck là số worker. Nếu database pool hoặc external API đang cạn, thêm worker có thể làm p99 tệ hơn. Thay một tham số một lần hoặc dùng thí nghiệm có kiểm soát, đo capacity và latency đồng thời.

## 13. Cấu hình Spring Boot cho load test sát production

Ví dụ Spring Boot 3.5 + Spring AMQP, trên **cluster lab riêng có TLS**:

```yaml
spring:
  rabbitmq:
    addresses: "rabbit-a.internal.example:5671,rabbit-b.internal.example:5671,rabbit-c.internal.example:5671"
    virtual-host: perf.lab
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    ssl:
      enabled: true
    requested-heartbeat: 30s
    connection-timeout: 5s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 50
        concurrency: 4
        max-concurrency: 8
        default-requeue-rejected: false
```

Đây là **baseline kiểm thử giả định**, không phải “cấu hình tối ưu” cho mọi RabbitMQ. TLS listener/certificate phải hoạt động thật; prefetch/concurrency phải đo cùng bottleneck của DB/API. `default-requeue-rejected=false` có thể dẫn tới **drop** nếu queue không cấu hình DLX; chỉ dùng khi có dead-letter/retry policy phù hợp hoặc chấp nhận loại message.

**Đừng dùng số lần gọi `convertAndSend` làm bằng chứng publish đã an toàn.** Khi bật confirms, đo callback ACK/NACK, publisher returns, outstanding confirms, timeout và confirm p99.

### 13.1. Ví dụ đo confirm latency bất đồng bộ

```java
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ConfirmedOrderPublisher {
    private final RabbitTemplate rabbitTemplate;
    private final MeterRegistry metrics;

    public ConfirmedOrderPublisher(
            RabbitTemplate rabbitTemplate, MeterRegistry metrics) {
        this.rabbitTemplate = rabbitTemplate;
        this.metrics = metrics;
    }

    public String publish(byte[] payload) {
        String eventId = UUID.randomUUID().toString();
        CorrelationData data = new CorrelationData(eventId);
        long started = System.nanoTime();

        data.getFuture().whenComplete((confirm, error) -> {
            metrics.timer("app.rabbitmq.confirm.latency")
                    .record(System.nanoTime() - started,
                            TimeUnit.NANOSECONDS);

            if (error != null || confirm == null || !confirm.isAck()) {
                metrics.counter("app.rabbitmq.confirm",
                        "result", "failure").increment();
                // Production: đánh dấu pending trong outbox, retry có giới hạn.
                return;
            }

            if (data.getReturned() != null) {
                metrics.counter("app.rabbitmq.confirm",
                        "result", "returned").increment();
                // Confirm ACK nhưng không route được đến queue.
                return;
            }

            metrics.counter("app.rabbitmq.confirm",
                    "result", "ack").increment();
        });

        rabbitTemplate.convertAndSend(
                "perf.events", "order.created", payload,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    return message;
                },
                data);
        return eventId;
    }
}
```

**Giới hạn ví dụ:** Code đo confirm và phân biệt ACK/return; nó chưa cài đặt outbox, timeout cho future, giới hạn outstanding publish hoặc xử lý exception của `convertAndSend` khi connection thất bại. Khi áp dụng production phải bổ sung các phần đó. `CorrelationData#getReturned()` cần mandatory publisher returns được bật. **Không dùng `eventId` làm metric label** vì cardinality cực cao.

### 13.2. Đo business success ở consumer riêng với broker ACK

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderWorker {
    private final OrderService service;
    private final MeterRegistry metrics;

    public OrderWorker(OrderService service, MeterRegistry metrics) {
        this.service = service;
        this.metrics = metrics;
    }

    @RabbitListener(queues = "perf.orders")
    public void onOrder(String payload) {
        Timer.Sample sample = Timer.start(metrics);
        try {
            service.processAndCommitIdempotently(payload);
            metrics.counter("app.rabbitmq.order.completed",
                    "result", "success").increment();
        } catch (RuntimeException e) {
            metrics.counter("app.rabbitmq.order.completed",
                    "result", "failure").increment();
            throw e;
        } finally {
            sample.stop(metrics.timer(
                    "app.rabbitmq.order.processing.duration"));
        }
    }
}
```

`OrderService` là service **ứng dụng tự định nghĩa**, không phải class của RabbitMQ. Contract `processAndCommitIdempotently` phải bảo đảm side effect đã commit trước khi trả về; Spring listener `AUTO` sau đó mới ACK delivery. Metric success ở đây **không thay thế** việc kiểm soát transaction/idempotency. Cần đo thêm thời gian event chờ queue và end-to-end từ timestamp/correlation đã chuẩn hóa.

## 14. Thu thập SLI ở ba lớp: broker, ứng dụng và hạ tầng

**Không dùng một counter ở RabbitMQ để tuyên bố end-to-end SLO đã đạt.** Trong một khoảng đo đồng bộ, thu tối thiểu:

| Lớp | Chỉ số | Câu hỏi |
| --- | --- | --- |
| Broker / exchange | Publish in, publish out, unroutable | Message được broker nhận và route thế nào? |
| Broker / queue | Ready, Unacked, delivery, ACK, redelivery | Có backlog, consumer chậm, retry loop không? |
| Publisher | Confirm ACK/NACK/timeout, returns, confirm p99, pending confirms | Message đã được broker xác nhận hay đang mơ hồ? |
| Consumer | Business success/s, processing p95/p99, DB latency | Có commit nghiệp vụ kịp không? |
| Node / cluster | CPU, RAM alarm, disk free, IOPS, NIC, queue leaders | Có bão hòa tài nguyên hoặc mất quorum không? |
| End-to-end | Event created → business commit, error/timeout/duplicate | Người dùng/luồng nghiệp vụ có đạt SLO không? |

**RabbitMQ Management API:** `GET /api/overview` và `GET /api/queues/{vhost}/{qname}` hiển thị `message_stats.*`, `messages_ready`, `messages_unacknowledged`. `message_stats.publish` là bộ đếm, còn `message_stats.publish_details.rate` là rate theo cửa sổ thống kê, không phải số đếm.

**Prometheus Plugin:** `/metrics` tổng hợp nhẹ; `/metrics/detailed` có thể chọn metric family và scope để giảm cardinality.

```bash
# Endpoint chỉ trên RabbitMQ lab, không public metrics port 15692.
curl --fail --silent --show-error \
  "http://127.0.0.1:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_delivery_metrics&family=exchange_metrics&vhost=%2F"
```

Các tên metric detailed thường gặp:

| Metric | Loại | Vai trò |
| --- | --- | --- |
| `rabbitmq_detailed_exchange_messages_published_total` | Counter | Publish vào exchange |
| `rabbitmq_detailed_queue_messages_acked_total` | Counter | Consumer ACK theo queue |
| `rabbitmq_detailed_queue_messages_redelivered_total` | Counter | Redelivered deliveries |
| `rabbitmq_detailed_queue_messages_ready` | Gauge | Message chờ giao |
| `rabbitmq_detailed_queue_messages_unacked` | Gauge | Message đang chờ ACK |

Ví dụ PromQL:

```promql
sum by (vhost, exchange) (
  rate(rabbitmq_detailed_exchange_messages_published_total[5m])
)
```

```promql
sum by (vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_acked_total[5m])
)
```

```promql
sum by (vhost, queue) (
  rabbitmq_detailed_queue_messages_ready
)
```

**Không dùng `rate(messages_ready[5m])`**: Ready là gauge, `rate()` dành cho counter. Scrape từng node khi cần node-local metric, nhưng kiểm tra label/metric cluster-wide để tránh sum lặp. Tên metric phải được xác minh trên phiên bản plugin đang chạy.

### 14.1. Latency histogram và “coordinated omission”

Nếu hệ thống quá tải, request timeout không có latency success. Nếu chỉ lấy sample **của request đã hoàn thành**, histogram p99 có thể trông đẹp khi rất nhiều request thất bại. Bổ sung:

- Tổng số event phát sinh, event accepted, confirmed, committed, expired, dead-lettered, duplicate đã dedup.
- Timeout/failure rate, dropped/rejected publishes, publisher backpressure.
- Latency histogram theo cả event-level completion và số lượng event **chưa có kết quả**.
- Clock synchronization khi đo qua nhiều node; dùng monotonic clock cho latency trong một process.

Tạo histogram buckets phù hợp SLO. Nếu yêu cầu p99 ≤ 300 ms mà bucket chỉ có 1s, 10s, 60s, kết quả khó dùng cho xác nhận SLO.

## 15. RabbitMQ PerfTest: benchmark có publisher confirms và consumer ACK

**RabbitMQ PerfTest** hỗ trợ message size, persistent delivery mode, publisher confirms, consumer ACK, prefetch, fixed/variable rates và latency metrics. Nó hữu ích cho baseline broker, nhưng không mô phỏng transaction DB hay API bên ngoài trừ khi được kết hợp với application test.

Chỉ chạy trên **cluster/vhost test sở hữu**, có `perf-test.jar` tải từ nguồn chính thức và pin phiên bản. Giả sử biến môi trường `PERFTEST_URI` đã được cấu hình qua secret manager hoặc chỉ trỏ broker local; đừng in credentials vào terminal/CI log.

### 15.1. Steady test với độ bền đúng hợp đồng

```bash
java -jar perf-test.jar \
  --uri "$PERFTEST_URI" \
  --id "perf-safe-baseline" \
  -x 1 -y 1 \
  -u "perf.lab.orders.001" \
  -s 2048 \
  -f persistent \
  -q 200 \
  -c 200 \
  --rate 1000 \
  -z 180
```

| Flag | Nghĩa |
| --- | --- |
| `-x 1` / `-y 1` | Một publisher và một consumer |
| `-u` | Queue test |
| `-s 2048` | Body 2.048 byte |
| `-f persistent` | Persistent delivery mode |
| `-q 200` | Consumer QoS/prefetch 200 |
| `-c 200` | Bật publisher confirms, cho phép tối đa 200 outstanding publishes |
| `--rate 1000` | **Mỗi publisher** phát tối đa 1.000 message/s |
| `-z 180` | Dừng sau 180 giây |
| `--id` | Tên run để nhận diện report |

**Mức `--rate` là per-producer**: `-x 2 --rate 3000` có target xấp xỉ 6.000 publish/s tổng, nếu client và broker đủ sức. `--consumer-rate` tương tự được áp **trên mỗi consumer**.

Với quorum queue, tạo topology đúng queue type trước, rồi cấu hình PerfTest dùng queue đó theo phiên bản/flag tương thích. Không khai báo lại queue cùng tên với type/arguments khác; điều này có thể gây `PRECONDITION_FAILED`. Xác minh actual queue type trên broker trước khi đo.

### 15.2. Burst profile và queue backlog

```bash
# Variable-rate với một publisher để mỗi mức bằng tổng.
java -jar perf-test.jar \
  --uri "$PERFTEST_URI" \
  --id "perf-burst" \
  -x 1 -y 1 \
  -u "perf.lab.orders.burst" \
  -s 2048 -f persistent -q 200 -c 200 \
  --variable-rate 1000:180 \
  --variable-rate 6000:900 \
  --variable-rate 12000:20
```

Mỗi `RATE:DURATION` biểu diễn tốc độ msg/s trong số giây tương ứng, rồi tiếp tục chu kỳ. Dùng `-z` nếu muốn giới hạn tổng run. Ghi **actual publish/confirm/ACK rate**, không lấy target làm throughput đã chứng minh.

```bash
# Consumer chậm hơn producer, mô phỏng backlog trên queue test.
java -jar perf-test.jar \
  --uri "$PERFTEST_URI" \
  --id "perf-backlog" \
  -x 1 -y 1 \
  -u "perf.lab.orders.backlog" \
  -s 2048 -f persistent -q 100 -c 200 \
  --rate 4000 \
  --consumer-rate 2500 \
  -z 180
```

Trong ví dụ có một publisher và một consumer, mục tiêu là 4.000 publish/s so với 2.500 consume/s; backlog tăng nếu tải thực đạt các mức đó. Quan sát `Ready`, `Unacked`, disk footprint, confirm p99 và lúc nào broker bắt đầu backpressure. Đây chỉ là mô phỏng tốc độ, **không thay thế** ứng dụng xử lý DB thực.

### 15.3. Giới hạn của một benchmark tổng hợp

- PerfTest thường đo một queue đơn giản; production có thể có hàng trăm queue/exchange và fanout.
- Chạy no-ack/không confirms có thể tăng throughput nhưng không đại diện safety SLO.
- Nếu nhiều consumers, cần kiểm tra **topology PerfTest đã tạo**: không mặc định đó là một group competing consumer giống Spring.
- Load generator có thể bão hòa CPU/network/GC trước broker.
- Một bài 30 giây có thể chưa chạm disk fsync/compaction, retention, queues dài hoặc memory alarm.
- Test localhost có thể bỏ qua TLS, load balancer, WAN, disk/thông số production.

Do đó PerfTest chỉ là **một lớp benchmark**; business success/s và end-to-end p99 cần application-level load test bổ sung.

## 16. Kế hoạch benchmark tái lập

1. **Khai báo workload:** events/s, peak/burst, payload histogram, fanout, queue types, TTL, retry/DLQ, exchange, routing key.
2. **Cố định safety:** persistent, publisher confirm, consumer ACK, outbox, idempotency, replica count.
3. **Cố định môi trường:** RabbitMQ/Erlang version, CPU/RAM, storage, NIC, placement, TLS, limits và plugin.
4. **Cô lập:** Broker/vhost riêng, queue có run ID; không purge queue môi trường khác.
5. **Warm-up:** Connections, channels, JIT/GC, file cache, initial topology; lấy mẫu sau warm-up.
6. **Baseline/peak:** Chạy đủ lâu để thấy disk và queue trends, không chỉ screenshot burst.
7. **Ramp-up:** Tăng tải từng bậc tới ngưỡng p99 vi phạm hoặc backlog bắt đầu tăng; ghi điểm saturation.
8. **Burst/drain:** Gửi burst, giữ producer tiếp tục chạy, đo thời gian drain và disk growth.
9. **N-1:** Dừng một node **trong cluster test**, đo leader election, reconnect và business p99.
10. **Consumer impairment:** DB/API chậm, retry hoặc consumer restart; đo redelivery và headroom.
11. **Soak:** Chạy dài để thấy memory leak, disk segment/retention, file descriptors.
12. **Lặp lại:** Nhiều run, thống kê độ biến thiên, giữ artifact metrics/logs/trace.
13. **Go/no-go theo SLO:** Bao gồm throughput, p95/p99, timeout/loss, quorum health và resource budgets.

**Mọi benchmark cần ghi số thực đạt và trạng thái safety**, không lấy max published/s rồi kết luận production ready.

## 17. Chẩn đoán bottleneck bằng chỉ số

| Triệu chứng | Nút nghẽn khả dĩ | Kiểm tra thêm |
| --- | --- | --- |
| Producer rate thấp, CPU producer cao | Serialization/JVM/GC/load generator | CPU profile, channel count |
| Confirm p99 cao, broker disk latency cao | Persistent write/quorum replication | Disk IOPS, leaders/replicas |
| CPU một node quá cao | Hot queue, leader concentration | Queue leader placement, routing |
| Ready tăng, ACK thấp | Consumer/DB chậm | Processing p99, DB pool, prefetch |
| Unacked tăng, Ready thấp | Consumer ôm nhiều delivery | Worker threads, transaction time |
| Broker memory alarm | RAM watermark, queue/connection growth | `mem_used`/`mem_limit`, blocked connections |
| Disk alarm | Backlog, retention, DLQ, capacity thiếu | Disk free, reclaim lag |
| Redelivery cao, business success thấp | NACK requeue/hot loop/connection churn | Listener exception, retry config |
| Publish tăng mà queue không nhận | Binding sai/unroutable | Returns, publish out |
| N-1 còn TCP connection nhưng queue timeout | Quorum thiếu đa số hoặc election | Replica/leader health |
| Broker p99 tốt nhưng end-to-end chậm | Queue waiting/DB/API/client | Trace event journey |

Một dấu hiệu thường có nhiều nguyên nhân; thay đổi tuning (prefetch, concurrency, shard count, number of nodes) **có kiểm soát**, đo lại đầy đủ để tránh tăng throughput nhưng phá tail latency hoặc độ an toàn.

## 18. Ví dụ tính toán end-to-end cho hệ thống đơn hàng

Tổng hợp các giả định trong bài thành một tình huống có thể đưa đi review kiến trúc:

| Biến | Giá trị giả định | Nguồn phải xác minh |
| --- | --- | --- |
| Baseline arrival | 1.000 business events/s | Metric lịch sử |
| Peak arrival | 6.000 business events/s trong 15 phút | Forecast + lịch sử |
| Burst | 12.000 business events/s trong 20 giây | Dữ liệu peak/burst |
| Fanout trung bình | 2 queue/event | Exchange/binding thực |
| Payload trung bình | 2 KiB/event | Payload histogram |
| Queue type | Quorum queue, 3 replica (ví dụ) | RabbitMQ definitions |
| Consumer ACK | Sau business commit, idempotent | Code và integration tests |
| Publisher safety | Persistent, correlated confirms, outbox | Code và traces |
| Headroom mục tiêu | 30% của công suất đo được | Quyết định SRE |
| Degraded mode | Chịu lỗi một node, vẫn giữ critical workload | Architecture/SLO |
| Queue waiting p99 | ≤ 2 giây (ví dụ) | End-to-end trace |
| End-to-end p99 | ≤ 5 giây (ví dụ) | Business completion timing |

**Tính tốc độ:** 6.000 event/s × 2 queue/event = 12.000 enqueue/s. Body payload ingress xấp xỉ 11,72 MiB/s, tổng body logic enqueue xấp xỉ 23,44 MiB/s.

**Tính dự phòng:** Nếu muốn chỉ dùng tối đa 70% công suất bền vững đã chứng minh, cần benchmark đạt ít nhất 8.572 event/s ở trạng thái healthy **và đo riêng công suất N-1** theo critical SLO.

**Tính backlog:** Nếu trong 600 giây xử lý chỉ 4.000 event/s trong khi vẫn đến 6.000 event/s, phần thiếu là 1,2 triệu event. Đó là ví dụ ở **đơn vị event tại một luồng**, cần nhân đúng fanout/queue-specific rate để ước lượng backlog của từng queue.

**Tính drain:** Sau sự cố, nếu xử lý 8.000 event/s trong khi lưu lượng mới vẫn 6.000 event/s, net drain = 2.000 event/s; với 1,2 triệu backlog thì mất khoảng 600 giây. Nhưng phải kiểm tra **latency và độ an toàn trong giai đoạn drain**, vì công suất xử lý cao có thể khiến DB hoặc broker tài nguyên quá tải.

**Điều còn thiếu:** Số node/cấu hình CPU–RAM–disk, replica placement, traffic thực của từng queue, tỷ lệ retries/DLQ, p99 processing, disk IOPS và latency khi có failure. Chỉ sau benchmark và ứng dụng test có dữ liệu đó mới kết luận đủ/thiếu capacity; không suy ra “cần máy 16 core/64 GiB” từ các phép toán body bytes.

## 19. Tám bài thực hành có tiêu chí đo rõ ràng

Mọi bài chạy trên **broker hoặc cluster thử nghiệm** do bạn sở hữu; không dùng bất kỳ queue production/shared nào, không bật chaos trên cluster người khác đang sử dụng.

### Bài A — lập bảng SLA/SLO từ nghiệp vụ

1. Chọn một loại event, ví dụ `order.created`.
2. Viết baseline, peak, burst, payload histogram, fanout, ACK/confirm policy.
3. Chọn end-to-end p95/p99, timeout budget, RPO/RTO và phương án duplicate.
4. Xác định failure scenario cần chịu (một node, một zone, DB timeout).
5. Liệt kê **nguồn đo** và chủ sở hữu của từng số liệu.

**Đạt:** Mỗi con số có đơn vị, phạm vi, khoảng đo và cách kiểm chứng; không có thông số “dự kiến đạt” bị gắn nhãn “đã đạt”.

### Bài B — benchmark persistent + confirms

1. Chuẩn bị queue trên broker/vhost lab.
2. Chạy PerfTest với `-f persistent`, `-c`, manual consumer acknowledgement và payload 2 KiB.
3. Đo publish confirmed/s, ACK/s, confirm p95/p99, ready/unacked.
4. Lặp ở ít nhất ba mức rate, đủ warm-up và steady period.
5. So sánh với phép thử không confirm **chỉ để quan sát trade-off**, không dùng kết quả không confirm làm capacity SLO nếu hệ thống yêu cầu safety.

**Đạt:** Có đồ thị throughput–latency–resource cùng một workload.

### Bài C — fanout và bandwidth

1. Tạo một exchange với hai queue riêng trong lab.
2. Publish 1.000 event/s, đo enqueue từng queue và network bytes.
3. Đổi payload từ 1 KiB lên 8 KiB mà giữ số event/s tương đương.
4. So CPU, memory, disk và NIC trước/sau.
5. Giải thích vì sao cùng publish/s nhưng byte/s và disk cost khác.

**Đạt:** Phân biệt event/s, enqueue/s và bytes/s.

### Bài D — backlog và thời gian drain

1. Tạo queue test với consumer rate thấp hơn producer rate trong thời gian giới hạn.
2. Đo `Ready`, `Unacked` và `disk_free`.
3. Ước tính backlog growth bằng `(λ-μ) × time`.
4. Tăng consumer processing capacity trên lab, vẫn cho producer chạy.
5. So thời gian drain đo được với `backlog/(μ-λ)`; giải thích sai khác do retry, overhead và concurrency.

**Đạt:** Có báo cáo cả tốc độ tăng backlog và tốc độ drain, không chỉ số message cuối cùng.

### Bài E — prefetch và concurrency

1. Giữ payload, queue và publisher load không đổi.
2. Thử `prefetch` lần lượt 10, 50, 200; ghi ACK/s, Unacked và p99.
3. Thử concurrency tăng có kiểm soát khi DB/API có đủ capacity.
4. Đánh giá fairness giữa consumer và redelivery sau consumer restart.
5. Chọn giá trị thỏa throughput SLO **và** tail latency/Unacked budget.

**Đạt:** Không chọn prefetch cao nhất chỉ vì một lần max throughput lớn.

### Bài F — quorum queue khi mất một node

1. Tạo cluster lab ba node và quorum queue đủ replica; xác nhận placement.
2. Bật persistent message, publisher confirms và consumer ACK.
3. Đo baseline/peak, chọn sẵn phác đồ khôi phục.
4. Dừng **một** node test, quan sát leader election, connection recovery, p99 và queue availability.
5. Khi cluster hồi phục, kiểm tra backlog, event IDs và số business success.

**Đạt:** Đo trạng thái degraded thay vì chỉ chứng minh connection vẫn mở.

### Bài G — hot retry loop và safety

1. Trong lab, tạo consumer cố ý NACK requeue đối với poison message.
2. Đo redelivery/s, ACK/s, processing CPU và backlog.
3. Chặn thí nghiệm ngay sau khi đủ bằng chứng.
4. Thay bằng retry có giới hạn/backoff/DLQ.
5. So throughput của message tốt trước/sau thay đổi.

**Đạt:** Biết nhận diện khi delivery rate cao **không** tương đương business throughput cao.

### Bài H — hoàn thiện báo cáo go/no-go

1. Tập hợp workload profile, topology và raw metrics.
2. Báo publish confirmed rate, ACK/business success rate, p95/p99, error/loss/duplicate và Ready/Unacked.
3. Kèm CPU, memory/disk alarms, disk growth, NIC, fd usage.
4. Tách kết quả healthy, peak, burst, N-1 và soak.
5. Ghi rõ PASS/FAIL/PENDING từng SLO, nguyên nhân và action owner.

**Đạt:** Một người khác có thể chạy lại phép đo và kiểm chứng cùng kết luận.

## 20. Bảng tiêu chí go/no-go trước production

| Hạng mục | Đạt khi | Không đạt khi |
| --- | --- | --- |
| Throughput bền vững | Business success/s đạt peak với headroom đã chọn | Chỉ có published/s cao nhưng ACK/business chậm |
| Tail latency | Publisher confirm p99 và end-to-end p99 dưới SLO | Chỉ báo average tốt hoặc loại timeout khỏi histogram |
| Backlog | Không tăng bền vững ở peak, burst drain đúng hạn | Ready/Unacked tăng liên tục |
| Safety | Confirm/ACK/outbox và idempotency được kiểm thử | Phải tắt confirm/no-ack để đạt throughput |
| HA | N-1 test đạt yêu cầu availability/capacity | Chỉ đo khi cả cluster khỏe |
| RAM/disk | Không resource alarm, vẫn còn safety margin | Chạm alarm hoặc disk gần cạn |
| Network | Không có bottleneck đáng kể trên client/replication links | NIC bão hòa hoặc TLS proxy trở thành SPOF |
| Reliability | Retry/DLQ bounded, duplicate được xử lý đúng | Poison-message loop hoặc mất event |
| Observability | Có metric broker + app + OS, event IDs để đối chiếu | Chỉ screenshot Management UI |
| Tính tái lập | Version, config, workload, report và run ID được lưu | Thông số benchmark thay đổi giữa các lần so |

**Không dùng PASS giả định.** Khi chưa chạy phép thử, ghi `PENDING MEASUREMENT`; khi không đạt, ghi rõ bottleneck và thiết kế đo lại.

## 21. Những sai lầm thường gặp

| Anti-pattern | Rủi ro | Cách làm đúng |
| --- | --- | --- |
| Dùng kết quả 12-byte/no-ack/no-confirm cho production | Thổi phồng capacity của workload an toàn | Benchmark đúng payload, persistence, confirms, ACK |
| Chọn “message/s cao nhất” mà không xem p99 | Tail latency/timeout không đạt SLO | Report throughput–latency curve |
| So publish rate với ACK toàn bộ queue fanout | Sai đơn vị và phạm vi | Tách event, enqueue, delivery, ACK từng queue |
| Kết luận queue có Ready=0 là đã xử lý xong | Unacked có thể lớn | Đo Ready + Unacked + business success |
| Dùng memory watermark làm RAM budget duy nhất | OS/page cache có thể cạn trước | Monitor OS và broker, giữ headroom |
| Đo disk bằng payload size × count và dừng | Bỏ qua replication, WAL, compaction, DLQ | So với disk usage sau soak |
| Coi ba node nghĩa là 3× throughput | Hot leader/replication/disk bottleneck | Đo N-1 và phân bố leaders |
| Tăng prefetch vô hạn | Unacked, fairness, redelivery tăng | Tune với end-to-end p99 và DB capacity |
| Dùng retry vô hạn | Hot loop làm delivery rate cao, ACK thấp | Bounded retry, DLX/DLQ, backoff |
| Chỉ đo khi producer đã dừng để drain backlog | Underestimate recovery duration | Giữ traffic mới trong lúc drain |
| Dùng queue length drop-head khi cấm mất message | Mất dữ liệu có chủ đích | Backpressure, bounded outbox, reject policy phù hợp |
| Không giới hạn outstanding confirms | App memory/latency nổ khi broker blocked | Semaphore/window và timeout có kiểm soát |
| Chỉ benchmark broker | Không thấy DB/API/serialization bottleneck | App-level load và business commit metrics |
| Không giữ điều kiện benchmark | Không thể so sánh hay tái lập | Lưu version, flags, topology, raw report |
| Load test trực tiếp môi trường chung | Ảnh hưởng queue người khác | Cluster/vhost lab có owner và cleanup |

## 22. Câu hỏi tự kiểm tra

1. Vì sao publish/s chưa đủ đại diện throughput nghiệp vụ?
2. Một event fanout vào ba queue cần tính enqueue/s ra sao?
3. Delivery/s cao hơn publish/s có thể do những nguyên nhân nào?
4. Producer gọi `convertAndSend` thành công đã được broker confirm chưa?
5. Độ trễ publish API và publisher confirm khác nhau ở đâu?
6. Vì sao tổng p99 từng chặng không phải p99 end-to-end?
7. p50 thấp nhưng p99 cao có thể ảnh hưởng business ra sao?
8. Little's Law áp dụng trong điều kiện nào? Vì sao không nhân p99 với peak arrival?
9. Nếu queue nhận 6.000/s và chỉ xử lý 4.000/s trong 10 phút, backlog tăng bao nhiêu?
10. Nếu consumer đạt 8.000/s và producer tiếp tục 6.000/s, drain 1,2 triệu backlog trong bao lâu?
11. “Headroom 30%” ở bài được định nghĩa như thế nào? Tại sao không phải luật RabbitMQ?
12. Vì sao không thể ước lượng throughput N-1 bằng cách trừ đúng 1/3?
13. Quorum queue cần bao nhiêu thành viên hoạt động trong nhóm ba replica?
14. Vì sao durable queue và persistent message chưa đủ thay thế publisher confirms?
15. Vì sao ACK consumer phải sau business commit và vẫn cần idempotency?
16. Vì sao tăng prefetch có thể tăng Unacked nhưng không tăng throughput?
17. Memory alarm và disk alarm ảnh hưởng publisher thế nào?
18. Tại sao disk free mặc định của RabbitMQ không phải safety margin cho production?
19. Cách tính payload bytes/s khác disk/network traffic thực như thế nào?
20. Tại sao cần phân biệt byte throughput và message throughput?
21. Trong PerfTest, `--rate` áp dụng cho mỗi publisher hay toàn run?
22. Hai flags `-c` và `-q` của PerfTest đo/điều chỉnh những gì?
23. Vì sao benchmark không confirm/no-ack thường không hợp SLO an toàn?
24. Tại sao cần warm-up, steady-state, burst và soak riêng?
25. Khi nào phải chạy application-level load test thay vì chỉ PerfTest?
26. Số liệu nào cho biết broker bottleneck ở disk, còn consumer bottleneck ở DB?
27. Publisher confirm ACK có bảo đảm message đã được consumer xử lý thành công không?
28. Khi NACK/requeue loop xảy ra, delivery/s, redelivery/s và ACK/s có thể biến đổi ra sao?
29. Một timeout bị bỏ khỏi histogram sẽ làm p99 được báo cáo sai lệch thế nào?
30. Tại sao không đưa eventId vào Prometheus label?
31. Cần kiểm chứng những gì trước khi tuyên bố cluster đáp ứng SLO sau lỗi một node?
32. Nếu disk backlog tăng nhưng queue Ready giảm, nên kiểm tra những nguyên nhân gì?
33. Với event có yêu cầu RPO thấp và cần replay lâu dài, cần cân nhắc queue type/retention gì?
34. Một kết quả capacity nên được ghi `PASS` hay `PENDING MEASUREMENT` khi chưa chạy thực tế?
35. Khi nào thay đổi bottleneck nên tối ưu DB/concurrency thay vì tăng số broker node?

## Tài liệu tham khảo

- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist)
- [RabbitMQ — RabbitMQ PerfTest](https://perftest.rabbitmq.com/)
- [RabbitMQ — Performance Tuning](https://www.rabbitmq.com/docs/performance)
- [RabbitMQ — Monitoring and Metrics](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues)
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Configurable Limits](https://www.rabbitmq.com/docs/limits)
- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html)
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/publisher-confirms-returns.html)
- [Spring AMQP — RabbitTemplate Sending Messages](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html)
- [Spring Boot — AMQP Messaging with RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Prometheus — rate, increase and histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/)
