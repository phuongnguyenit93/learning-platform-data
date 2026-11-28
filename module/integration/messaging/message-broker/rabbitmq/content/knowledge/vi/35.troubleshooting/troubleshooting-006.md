# Queue tồn đọng: phân biệt consumer vắng, chậm và bị nghẽn

Một dashboard cho biết `orders.created.q` đang có 75.000 messages, tăng 2.000 messages/phút. Sự cố là **consumer đã tắt**, **consumer có chạy nhưng xử lý quá chậm**, hay **consumer vẫn kết nối nhưng không thể nhận/ACK thêm message**? Nếu nhìn mỗi cột `messages` rồi “tăng consumer lên 50”, rất dễ khiến database quá tải, các message đang Unacked bị giao lại hoặc chính broker thiếu bộ nhớ. Chẩn đoán đúng phải nhìn **Ready + Unacked + consumer count + rates + trạng thái ứng dụng/broker** theo *cùng một khoảng thời gian*.

Bài thuộc chương **Chẩn đoán sự cố** của module RabbitMQ. Ta sẽ phân tích backlog ở cấp exchange, queue, consumer, connection/channel, Java Client và Spring AMQP, sau đó dùng Docker + chương trình Java với message giả để tái hiện ba triệu chứng. Nội dung áp dụng cho hệ thống nhắn tin bất đồng bộ với exchange/binding/routing, publisher confirms, consumer acknowledgements, retry/DLX, quorum queues, giới hạn tải và cluster. Bài này không dùng `purge` để “xử lý backlog”; xóa hàng đợi không phải biện pháp tăng khả năng xử lý.

> **Nguyên tắc:** Queue tồn đọng là **triệu chứng**, không phải nguyên nhân. Trước khi thay prefetch, concurrency hoặc số queue, phải phân biệt *message chưa được giao* (**Ready**) với *message đã giao nhưng chưa ACK* (**Unacked**), sau đó xác định consumer **không tồn tại**, **có nhận và làm chậm**, hay **đang bị chặn bởi in-flight, ứng dụng, network hoặc trạng thái queue/cluster**.

## 1. Mục tiêu học tập

Sau bài này bạn có thể:

1. Giải thích chính xác `messages_ready`, `messages_unacknowledged`, `messages` và vòng đời ACK/NACK/redelivery.
2. Phân biệt tình huống **zero consumers**, **có consumers nhưng throughput thấp**, **consumer bị kẹt hoặc đạt giới hạn prefetch** qua metrics.
3. Dùng Management UI/API, `rabbitmqctl list_queues/list_consumers/list_channels/list_connections` và Prometheus để tìm đúng queue/channel/consumer.
4. Đọc consumer capacity đúng cách: **0% khi không có consumers; 100% có thể chỉ là queue idle**; không coi capacity là tỷ lệ CPU.
5. Tách bottleneck ở **application CPU/DB/API**, prefetch/concurrency, broker queue leader, resource alarms và network.
6. Hiểu vì sao RabbitMQ `connection.blocked` do memory/disk alarms chủ yếu ngăn **publishing**, không phải một “consumer blocked flag”.
7. Nhận diện channel đã đóng do ACK timeout, `unknown delivery tag`, privilege, heartbeat, cancelled consumer hoặc quorum queue mất majority.
8. Tính backlog growth, net drain rate, recovery time, phân biệt ACK/s với **unique business successes/s**.
9. Tạo lab Java/Spring AMQP để kiểm chứng consumer vắng, xử lý chậm và mắc kẹt Unacked.
10. Lập incident runbook an toàn: khoanh vùng, giảm tải, sửa nguyên nhân, xử lý retry/DLQ và xác minh không mất/nhân đôi side effects.

## 2. Bản đồ nguyên nhân: queue → consumer → downstream

```mermaid
flowchart LR
    P["Publisher\npublish + confirm"] --> E["Exchange / binding\nrouting"]
    E --> Q["Queue\nReady / Unacked"]
    Q --> C["Consumer subscription\nactive / prefetch"]
    C --> H["Handler Java/Spring\nCPU / thread / GC"]
    H --> D["DB / HTTP API\npool / lock / quota"]
    D --> A["Business commit\nconsumer ACK"]
    Q -.-> OBS["Queue metrics"]
    C -.-> OBS2["Consumers/channels\nstate, prefetch"]
    H -.-> OBS3["Application spans/logs"]
    D -.-> OBS3
```

| Quan sát | Câu hỏi nó trả lời | Không trả lời được |
|---|---|---|
| Ready | Bao nhiêu messages chưa được giao? | Handler nào xử lý lâu? |
| Unacked | Bao nhiêu deliveries đã giao nhưng chưa ACK? | DB transaction đã commit chưa? |
| Consumers | Bao nhiêu subscriptions broker nhìn thấy? | Các subscriptions có thật đang làm việc không? |
| ACK rate | Bao nhiêu ACK broker nhận mỗi giây? | Bao nhiêu nghiệp vụ **unique** thành công? |
| Consumer capacity | Queue có sẵn consumer để giao ngay bao nhiêu phần thời gian? | Tỷ lệ CPU consumer, trạng thái DB |
| Queue ingress | Message đã vào queue nhanh thế nào? | Publisher attempts/confirm success có bằng ingress không? |
| Redeliveries/DLQ | Có retries/requeue/failures không? | Số attempts business chính xác? |
| RabbitMQ node alarms | Có tài nguyên broker vượt ngưỡng không? | Client Java bị deadlock hay không? |

**Không suy business success từ `ACK/s` nếu consumer ACK quá sớm**, và không suy mất dữ liệu chỉ vì Ready bằng 0: messages có thể đang Unacked, đã dead-letter, hết TTL, bị overflow hoặc đã bị consume/ACK.

## 3. Hiểu hai trạng thái Ready và Unacked

Message trong queue AMQP có thể:

```mermaid
stateDiagram-v2
    [*] --> Ready: Enqueue qua binding
    Ready --> Unacked: Deliver + manual ACK mode
    Unacked --> Completed: basic.ack
    Unacked --> Ready: basic.nack(requeue=true)\nhoặc connection/channel đóng
    Unacked --> Rejected: basic.reject/basic.nack(requeue=false)
    Rejected --> DLQ: DLX nếu cấu hình phù hợp
    Ready --> Expired: TTL / overflow / policy
    Completed --> [*]
    DLQ --> [*]
    Expired --> [*]
```

| Metric | Ngữ nghĩa | Sai lầm thường gặp |
|---|---|---|
| `messages_ready` | Messages **đang chờ giao** cho consumer | “Ready thấp = không có backlog” |
| `messages_unacknowledged` | Messages **đã được giao, chưa được ACK** | “Unacked cao = broker chưa deliver” |
| `messages` | Snapshot tổng Ready + Unacked trong queue theo metrics của RabbitMQ | “messages=0 = chắc chắn business đã hoàn thành” |
| `message_stats.deliver_get` | Tổng delivery/get operations trong cửa sổ | Không tương đương unique business events |
| `message_stats.ack` | ACK events đã nhận trong cửa sổ | Không thể chứng minh side effect đã commit |
| `message_stats.redeliver` | Các lần giao lại | Có thể gồm failover/connection loss hoặc retry storm |

Với AMQP `autoAck=true`, message được broker coi là accepted ngay sau khi giao (không chờ business processing). Khi đó `Unacked` có thể bằng 0 dù ứng dụng **đang xử lý chậm hoặc mất message sau crash**. Trong Spring AMQP, cấu hình `acknowledge-mode: auto` lại có nghĩa **Spring container ACK sau khi listener thành công**; hai chữ “auto” ở hai lớp **không giống nhau**.

### Ví dụ hai snapshots trông đều “nhiều message”

| Queue | Ready | Unacked | Consumers | Gợi ý |
|---|---:|---:|---:|---|
| `payments.q` | 10.000 | 0 | 0 | Không có subscriptions |
| `email.q` | 9.800 | 200 | 4 | Có consumers, có thể prefetch full hoặc làm chậm |
| `image.q` | 0 | 800 | 8 | Đã đẩy vào consumers; không có nghĩa xử lý xong |
| `billing.q` | 8.000 | 0 | 4 | Có consumers nhưng chưa nhận; kiểm tra queue/active/capacity/permissions |
| `dead.q` | 3.000 | 0 | 0 | Có thể **cố ý** không có consumer vì là DLQ phục vụ điều tra |

**Với DLQ/quarantine queue**, `consumers=0` có thể là **thiết kế có chủ đích**, không phải lỗi availability. Cần kiểm tra chức năng của queue trước khi bật một worker “ăn hết DLQ”.

## 4. Ba nhánh chẩn đoán nhanh

```mermaid
flowchart TD
    S["Queue backlog tăng liên tục"] --> C{"Consumers = 0?"}
    C -->|Đúng| ABS["NHÁNH A: consumer vắng\nCheck pod/process, subscription, auth/vhost"]
    C -->|Sai| U{"Unacked tăng hoặc gần C × prefetch?"}
    U -->|Có| B["NHÁNH C: in-flight full / kẹt ACK\nCheck handler, DB, thread, ACK timeout"]
    U -->|Không| R{"ACK/s có tăng và thấp hơn ingress?"}
    R -->|Có| SL["NHÁNH B: consumer chậm\nCheck CPU, I/O, concurrency, broker queue leader"]
    R -->|Không| N["Có consumer nhưng không nhận\nCheck active/SAC, queue health, network, permissions"]
    ABS --> V["Đối chiếu logs, config, metrics"]
    B --> V
    SL --> V
    N --> V
    V --> D["Đổi một biến, quan sát ACK + business success"]
```

Đây là **heuristic điều tra**, không phải bảng định luật cứng: một queue có thể đồng thời có producer surge, consumer slow và node alarm. Cần đọc **time series** trong ít nhất một vài phút, không chỉ một snapshot 2 giây.

### Ma trận triệu chứng

| Tín hiệu | Vắng (A) | Chậm (B) | Bị nghẽn/kẹt (C) |
|---|---|---|---|
| `consumers` | Thường 0 | Thường > 0 | Có thể > 0 hoặc churn |
| `Ready` | Tăng nếu ingress > 0 | Tăng khi ingress > ACK/s | Có thể tăng mạnh khi không còn credit |
| `Unacked` | Thường 0 khi không còn connections cũ | Tăng/dao động | Thường sát `active consumers × prefetch` |
| `ACK/s` | 0 | >0 nhưng thấp | 0, gần 0 hoặc đứt quãng |
| `consumer capacity` | 0% | Thường thấp khi queue cần giao thêm | Thấp khi prefetch/connection gây nghẽn |
| App logs | Không thấy listener start/subscribed | Handler lâu, timeout downstream | Handler treo, deadlock, ACK exception |
| Hướng xử lý | Khởi động/đăng ký đúng consumer | Tối ưu handler/downstream, scale có đo | Giải phóng stall, sửa ACK/prefetch/protocol |

**Ngoại lệ:** Sau khi một connection chứa Unacked bị mất, RabbitMQ có thể mất thời gian phát hiện và requeue; trong thời gian chuyển tiếp `consumers=0` và Unacked có thể **chưa về 0**. Snapshot không thay thế logs/timeline.

## 5. Thu baseline theo cùng một khoảng thời gian

Trước khi sửa cấu hình, ghi:

```text
UTC time           : 2026-11-28T12:00Z (mốc ví dụ)
Cluster / vhost    : orders / /
Queue name/type    : orders.created.q / quorum
Ready / Unacked    : 150000 / 800
Consumers          : 8
Prefetch           : 100 per consumer
Queue ingress rate : 1300/s
Deliver rate       : 600/s
ACK rate           : 520/s
Redeliver rate     : 70/s
DLQ ingress        : 30/s
Oldest message age : 10 min (nếu ứng dụng có đo)
Consumer capacity  : 15% (UI/API snapshot)
Handler p95/p99    : 160/900 ms
DB pool / HTTP 429 : 90% / 5%
Broker alarms      : none
```

Con số là **một ví dụ hoàn toàn giả định**, không phải dữ liệu đang chạy. Khi đo thực tế, phải ghi **metric source/aggregation window**: RabbitMQ queue metrics, Prometheus rate[5m], application spans và node CPU có thể dùng windows khác nhau; nếu trộn sẽ dễ hiểu sai.

| Nếu thấy | Kết luận hợp lý đầu tiên |
|---|---|
| Ingress 1.300/s, ACK 520/s kéo dài | Queue backlog **không drain** ở tốc độ hiện tại |
| Unacked 800 = 8 consumers × prefetch 100 | Có thể đã dùng hết delivery credits, cần xem handler |
| Redelivery 70/s | Cần loại bỏ duplicate/retry trước khi tính useful throughput |
| Handler p99 900ms + DB pool 90% | Downstream có khả năng bottleneck |
| Broker alarms none | Không thấy broker memory/disk alarm, **không chứng minh** queue leader/IO không nghẽn |

**Đừng thay đổi mọi tham số cùng lúc.** Nếu tăng consumers, prefetch và DB pool đồng thời rồi ACK/s tăng, bạn không biết thay đổi nào giải quyết nguyên nhân.

## 6. Công thức backlog growth và thời gian drain

Trong khoảng mà queue không bị TTL/drop/DLX/purge và xét các event được xử lý thành công:

\[
\frac{\Delta B}{\Delta t} \approx \lambda_{\text{enqueued}} - \mu_{\text{ACK}}
\]

Trong đó \(B\) là backlog của queue, \(\lambda_{\text{enqueued}}\) là message ingress/s **sau exchange routing**, \(\mu_{\text{ACK}}\) là ACK/s. Với NACK/requeue, DLX/TTL và consumer redelivery, cần thêm những flows trong mô hình; đây chỉ là **xấp xỉ trong workload bình thường**, không phải công thức accounting tuyệt đối.

Một workload có:

```text
Current backlog B0         = 180.000
New incoming to this queue = 500 messages/s
Successful processing rate = 600 messages/s
Net drain                  = 100 messages/s
Time to clear backlog      = 1800 s ≈ 30 min
```

Nếu incoming tăng lên 700/s và consumer vẫn 600/s, backlog **tăng 100/s** và **không có thời gian drain hữu hạn**. Việc “queue có consumer rồi” không phải điều kiện đủ.

### Phân biệt queue backlog và business backlog

Nếu message được redeliver 3 lần hoặc một publish fanout tới 3 queues, số deliveries khác số events nghiệp vụ. Muốn đo recovery SLO, so:

- Queue Ready/Unacked giảm theo thời gian.
- **Unique eventId** được business commit theo thời gian.
- Retry/DLQ/dead-letter counts, timeout/discard counts.
- Publisher confirms/returns/outbox age.

**Purge làm queue depth về 0 nhưng business backlog có thể biến thành mất dữ liệu.** Chỉ dùng purge trong lab với dữ liệu giả hoặc khi có phê duyệt xóa dữ liệu rõ ràng.

## 7. Nhánh A — Không có consumer: `consumers=0`

**Mẫu hình thường gặp:**

```text
Ready = 85000
Unacked = 0
Consumers = 0
Ingress rate = 300/s
Deliver rate = 0/s
ACK rate = 0/s
Consumer capacity = 0%
```

Khi không có consumer subscriptions trong đúng queue/vhost, RabbitMQ không có nơi để gửi push deliveries. Tuy nhiên đây **không nhất thiết** là một lỗi RabbitMQ: ứng dụng có thể không khởi động, không subscribe đúng queue, có lỗi xác thực/vhost/permission, bị restart loop, hoặc queue chỉ dùng để lưu DLQ.

### Checklist theo thứ tự ít rủi ro

1. **Đúng queue/vhost?** `/` và `orders` là hai virtual hosts khác nhau; hai queue cùng tên ở hai vhosts **không phải một queue**.
2. **Đúng mục đích?** Queue work thông thường cần consumer; một retry delay queue/DLQ có thể cố tình không có consumer.
3. **Có instance đang chạy?** Kiểm tra service process, Kubernetes Pods, Deployment desired/ready, Spring health/readiness.
4. **Có subscription thực sự?** Management UI Consumers hoặc `rabbitmqctl list_consumers -p <vhost>`.
5. **Có AMQP connection/channel?** App có thể kết nối thành công nhưng listener bị disabled/config sai.
6. **Có lỗi trên app startup?** Authentication failure, ACCESS_REFUSED, NOT_FOUND queue, PRECONDITION_FAILED declare conflict, TLS handshake, wrong credentials.
7. **Có channel bị đóng/cancel?** Lỗi declare, ack wrong tag, exclusive consumer conflict hoặc broker cancellation có thể khiến listener không còn active.
8. **Mới triển khai/scale xuống 0?** KEDA/HPA, Spring profile, feature flag riêng của ứng dụng, deployment rollout.

### Bảng root cause và bằng chứng

| Root cause | Dấu hiệu điển hình | Hướng khắc phục |
|---|---|---|
| Không có consumer deployment | 0 Pods ready, queue consumers=0 | Khôi phục workload, rollback image/config lỗi |
| Sai vhost | App connection ở `dev`, queue tồn ở `/` | Sửa vhost mapping, user permissions |
| Sai queue name | Listener subscribe `orders.create.q`, queue là `orders.created.q` | Sửa contract/config, không tạo queue trùng tùy tiện |
| Queue chưa provision | `NOT_FOUND - no queue ...`, container retry | Provision topology bằng tài khoản có quyền configure |
| Auth/TLS lỗi | ACCESS_REFUSED/handshake exception, không có connection | Sửa Secret/cert/CA, không tắt TLS verification |
| Declare conflict | `PRECONDITION_FAILED inequivalent arg ...` | So queue type/durable/DLX/arguments, migration có kế hoạch |
| Exclusive consumer | `ACCESS_REFUSED`/exclusive conflict khi đăng ký | Xác định ownership, không mở nhiều consumer sai contract |
| Listener tắt | `autoStartup=false`, registry stopped | Bật đúng listener qua lifecycle có kiểm soát |
| KEDA/HPA scale-to-zero | Pods=0 trong khi queue có message | Sửa autoscaler threshold/minReplica/connection/auth |
| Plugin/queue unavailable | Queue leader không có, quorum mất | Khôi phục queue membership trước scale consumer |

**Không kết luận RabbitMQ “ngốn message nhưng không giao” khi chưa kiểm tra consumer count**. Nếu consumer bằng 0 và publisher vẫn gửi, backlog là hành vi dự đoán được của queue bền vững.

### Spring AMQP: trường hợp có Pod nhưng không có subscriber

Ví dụ:

```java
@RabbitListener(
    id = "orders-work-listener",
    queues = "orders.created.q",
    autoStartup = "false")
public void onOrder(String payload) {
    processBusinessEvent(payload);
}
```

Pod có thể đang `Running/Ready` do HTTP health endpoint vẫn hoạt động, nhưng `@RabbitListener(autoStartup="false")` **không start consumer**. Nếu ứng dụng cố tình quản lý start/stop theo maintenance flag, phải instrument **listener registry state** và health readiness riêng thay vì dựa vào Pod status.

Các property cần kiểm tra trong Spring Boot:

```yaml
spring:
  application:
    name: orders-consumer
  rabbitmq:
    addresses: ${RABBITMQ_ADDRESSES:localhost:5672}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: ${RABBITMQ_VHOST:/}
    listener:
      type: simple
      simple:
        auto-startup: true
        missing-queues-fatal: true
        prefetch: 20
        concurrency: 2
```

Đây là cấu hình ví dụ Spring Boot 3.5, **không phải copy/paste production hoàn chỉnh**. Nếu dùng DMLC, phải đọc `spring.rabbitmq.listener.direct.*`, không áp `simple.*` rồi mong đợi listener dùng cùng thông số. `missing-queues-fatal: true` giúp fail fast khi topology không có; ở môi trường dynamically declared queues có thể muốn chiến lược khác, phải chủ động.

## 8. Consumer count khác application instance count

Một container có thể có nhiều RabbitMQ consumers; một connection có thể nhiều channels; một `@RabbitListener` có thể dùng nhiều consumer threads. Ngược lại, **Pod running** không bảo đảm đã đăng ký consumer nào.

```text
3 application pods
  each pod SimpleRabbitListenerContainer concurrency=4
  -> tối đa khoảng 12 consumer subscriptions cho một listener/queue.

1 application pod, DMLC consumersPerQueue=2, listen 3 queues
  -> khoảng 6 consumer subscriptions.

3 Pods trong trạng thái Running nhưng listener autoStartup=false
  -> 0 consumer subscriptions.
```

Nếu muốn xác định **actual** consumers, đọc trực tiếp từ broker rồi so với topology expected. Với queue Single Active Consumer (**SAC**), `consumers=8` có thể có **chỉ một consumer active**; bảy consumers còn lại đứng chờ failover, không tạo 8-way processing parallelism.

### Consumer cancellation và sự kiện network

AMQP `basic.cancel` dừng delivery **mới** tới subscription, nhưng các deliveries đã được gửi trước đó có thể còn in-flight. Khi connection/channel đóng, RabbitMQ có thể requeue Unacked sau khi phát hiện disconnect. Một listener liên tục bị cancel/re-register có thể tạo biểu đồ consumer count nhảy 0↔N, redelivery tăng và backlog lâu drain. Phải xem **consumer register/cancel/churn time series**, không chỉ số tức thời.

## 9. Nhánh B — Consumer có mặt nhưng xử lý chậm

**Ví dụ:**

```text
Ready = 40000 (tăng khoảng 300/s)
Unacked = 30–80
Consumers = 4
Prefetch = 30
Incoming queue rate = 500/s
ACK rate = 200/s
Handler mean = 20 ms, p99 = 900 ms
CPU app = 30%; DB pool pending = 65%
```

Những consumer này **vẫn làm việc**: ACK/s > 0, messages rời queue đều đặn. Nhưng \(\mu < \lambda\), nên Ready tăng. Nút thắt có thể ở app compute, DB transaction, HTTP dependency, queue leader/disk hoặc worker count. **Thay đổi đúng nhất không phải luôn tăng prefetch**.

### Xác định chậm ở đâu

| Chặng | Dấu hiệu | Đo bằng |
|---|---|---|
| RabbitMQ dispatch | Ready cao, Unacked thấp, consumer capacity thấp | Queue metrics, consumer activity, network |
| Thread scheduling | Handler bắt đầu muộn sau delivery, thread pool full | JVM thread dumps, executor queue gauges |
| Deserialization/validation | CPU/GC tăng, parser exceptions | Application spans, CPU profiler |
| Database | Query p95 cao, pool pending/lock waits | JDBC/Hikari metrics, slow queries |
| Downstream API | HTTP p99 cao, 429/503, circuit breaker open | HTTP timers, status codes |
| Business transaction | DB commit chậm, lock contention | Transaction logs/spans |
| ACK path | Handler done nhưng Unacked không giảm | Channel errors/ACK callbacks/connection |
| Broker resource | Disk IO/CPU/leader high, queue dispatch chậm | Node metrics, alarms, quorum status |

### Kiểm chứng giả thuyết bằng throughput

Giả sử một handler xử lý **tuần tự** với service time trung bình \(S=40\,ms\). Một consumer lý tưởng đạt \(1/S \approx 25\) messages/s. Với 4 consumers, throughput lý tưởng khoảng 100/s; nếu ingress 250/s, backlog vẫn tăng. Để đạt 250/s trong điều kiện lý tưởng cần khoảng **10 consumers hoạt động**, nhưng chỉ tăng khi database/API có đủ headroom và message ordering cho phép.

Thực tế có retries, I/O queues, p95/p99, GC, CPU limits nên cần benchmark và đo **business success/s**. Đừng lấy công thức đơn giản làm mức concurrency production mặc định.

### Khi nào prefetch giúp?

Nếu Ready lớn, Unacked thường **rất thấp**, consumers chờ delivery hoặc bị network RTT/ACK pipeline, thử tăng `prefetch` từng bước nhỏ (1→5→20), giữ concurrency, quan sát **ACK/s, p95/p99, Unacked, heap/GC, consumer capacity**. Nếu ACK/s không cải thiện nhưng Unacked tăng, hoàn tác P.

### Khi nào thêm concurrency giúp?

Khi handler xử lý độc lập, resources còn headroom, active consumer saturation và ACK/s tăng theo thử nghiệm C=2→4→8, có thể scale có giới hạn. Nhưng nếu DB pool đã full hoặc downstream trả 429, thêm consumers tạo nhiều waiting/retries hơn. Với SAC queue, tăng consumers chỉ tăng standby, không tăng active processing.

### Khi nào tăng số queue giúp?

Nếu một queue leader/hot path đã bão hòa, app workers nhàn và tăng concurrency không tăng ACK/s, cân nhắc sharding workload thành nhiều queues (hash stable business key). Mỗi quorum queue replica có giới hạn hot processing path; tăng queues tạo thêm độc lập, nhưng phải bảo vệ ordering, routing, queue replica placement và per-queue fairness. **Không fanout mỗi message tới tất cả shards** chỉ để “chia tải”.

## 10. Nhánh C — Consumer bị nghẽn: Unacked sát prefetch

Một consumer manual-ACK có thể đã đăng ký, TCP vẫn sống, nhưng **không được broker giao thêm** vì đã nhận hết prefetch credits:

```text
Consumer A:
  prefetch = 10
  Unacked on its channel ≈ 10
  Handler A đang chờ DB lock 120 giây

Broker:
  Ready = 100000
  Consumers = 1
  Unacked = 10
  ACK rate = 0
  -> Không giao thêm khi chưa có ACK/credit.
```

**Đây thường là backpressure đúng cơ chế**: RabbitMQ tránh đưa vô hạn messages vào một consumer chưa xử lý xong. Tăng prefetch từ 10 lên 500 không sửa deadlock DB: nó có thể chuyển thêm 490 messages từ Ready sang Unacked, tốn client/broker memory, nhưng **business throughput vẫn gần 0**.

### Các nguyên nhân khiến consumer “đứng im”

- Thread bị deadlock, synchronized lock không bao giờ nhả.
- JDBC/Hikari pool hết connections, truy vấn bị khóa, transaction chạy quá lâu.
- HTTP call không có timeout, dependency treo hoặc retry loop ngay trong handler.
- Java thread pool/executor bị starvation, listener không được scheduling.
- JVM bị GC pause dài, process OOM/CPU throttling, runtime thread dump có nhiều WAITING/BLOCKED.
- ACK bị gửi trên sai channel, delivery tag không hợp lệ → channel bị RabbitMQ đóng.
- Long-running handler có ACK timeout (phụ thuộc RabbitMQ version/queue type) → consumer bị cancel/channel close, messages requeue.
- TCP connection còn trên broker một thời gian sau khi client mất mạng, heartbeat chưa phát hiện.
- Prefetch quá nhỏ khi network RTT cao, consumer chờ tín dụng mới, dù handler không thực sự “treo”.
- SAC/consumer priority khiến subscription này không active hoặc không được chọn dù count>0.

### Bộ bằng chứng mạnh nhất

1. **Broker:** Ready/Unacked/time series, `list_channels messages_unacknowledged prefetch_count consumer_count`.
2. **App:** active handler count, per-handler duration, JVM thread dumps, DB pool pending, external API timeout, GC and CPU.
3. **Logs:** channel shutdown, `PRECONDITION_FAILED - unknown delivery tag` hoặc consumer acknowledgement timeout.
4. **Timeline:** Unacked giữ nguyên trong nhiều scrape windows và ACK/s gần 0.

**Unacked sát C × P** là tín hiệu **có thể** prefetch full, không phải một chứng minh tuyệt đối: các consumers có thể không dùng cùng P, các channels có nhiều subscriptions, queue đã idle, hoặc prefetch đang được thay đổi. Lấy **prefetch thực tế từ mỗi consumer** trước khi kết luận.

## 11. Cẩn thận với hai nghĩa khác nhau của “blocked”

Trong RabbitMQ thường có **hai hiện tượng khác nhau**:

| Thuật ngữ | Cơ chế | Ảnh hưởng |
|---|---|---|
| **Consumer không được giao thêm** | Prefetch đã full, queue/connection/network/handler bị kẹt | Ready có thể tăng, Unacked giữ cao |
| **AMQP connection `blocked`/`blocking`** | Memory/disk resource alarm hoặc flow control **đối với publishing connections** | Publisher bị throttled/dừng publish; consumer-only connections được tiếp tục |

**RabbitMQ memory/disk alarms không chủ đích chặn consumer-only connections**. Theo tài liệu RabbitMQ, alarms áp cluster-wide và làm broker **ngừng đọc thêm từ các connections đang publish**, để consumers còn cơ hội drain. Vì AMQP cho phép publisher/consumer chia sẻ connection, thực tế các flows có thể tác động lẫn nhau; về thiết kế nên **tách publisher và consumer connections** nếu phù hợp.

```mermaid
flowchart LR
    AL["Broker disk/memory alarm"] --> BLOCK["Block publishing connections"]
    BLOCK --> PUB["Publisher send delayed\nconfirm timeout/blocked"]
    Q["Existing queued messages"] --> CON["Consumer-only connection\nstill drains queue"]
    CON --> ACK["ACK releases resources"]
    ACK -.-> AL
```

Khi incident report ghi “consumer blocked”, đừng vội xem `list_connections state=blocked` rồi kết luận consumer handler bị broker chặn. Cần hỏi **“blocked phía nào, bởi điều kiện gì?”**: application thread, prefetch, listener active flag, broker queue leader, hay publisher connection blocked.

### Connection states và alarms

```bash
rabbitmq-diagnostics alarms
rabbitmqctl list_connections name state channels send_pend
rabbitmqctl list_channels name consumer_count messages_unacknowledged prefetch_count
```

Nếu một node phát resource alarm, publishers trên các nodes khác của cùng cluster cũng có thể bị blocked. Khi đó queue ingress giảm; hiện tượng **queue tồn đọng sẵn** vẫn phải chẩn đoán ở consumers, còn **publish latency** giải thích bằng alarms/backpressure.

## 12. Consumer capacity: dùng như gợi ý, không dùng làm kết luận

RabbitMQ định nghĩa **consumer capacity** (trước kia gọi là *consumer utilisation*) là **tỷ lệ thời gian queue có thể ngay lập tức giao messages cho consumers**.

| Consumer capacity | Có thể ám chỉ | Không được tự suy |
|---|---|---|
| **0%** | **Không có consumers** trên queue | “CPU consumer 0%” |
| **100%** | Có consumer và queue có khả năng giao ngay; **hoặc queue không có message flow** | “Consumer đủ tải cho mọi peak” |
| **20–80%** | Có lúc queue không thể giao ngay do prefetch/processing/network | “Cứ tăng concurrency là được” |
| **Giảm mạnh khi burst** | Consumers không kịp nhận delivery trong burst | “Broker chắc chắn lỗi” |

Metric này hữu ích khi xét **thêm consumers hoặc tăng prefetch**, nhưng nó không thay application metrics. Một queue idle có capacity 100%, dù không hề có bằng chứng xử lý 10.000 messages/s.

### Đọc capacity đúng bối cảnh

1. Đo queue ingress/ACK rate trong cùng thời điểm.
2. Kiểm tra actual consumers và active status (đặc biệt SAC).
3. Đo Ready/Unacked theo thời gian.
4. Kiểm tra prefetch và app handler duration.
5. Nếu capacity thấp nhưng app/DB dư headroom → thử C/P từng bước.
6. Nếu capacity thấp do handler timeout/DB pool 100% → sửa downstream trước.

**Consumer capacity không có nghĩa “độ trễ nhỏ”**; một queue có Ready=0 nhưng Unacked=1.000 và handler kéo dài 2 phút vẫn có thể không đạt business SLO.

## 13. Consumer chậm vì downstream: bằng chứng ở Java/Spring

Một consumer AMQP thường chỉ là bước đầu của một business transaction:

```mermaid
sequenceDiagram
    participant R as RabbitMQ
    participant C as Spring listener
    participant DB as Database
    participant API as HTTP provider
    R->>C: delivery, Unacked +1
    C->>DB: begin / SELECT FOR UPDATE
    DB-->>C: waiting on lock
    Note over C,DB: Handler chưa hoàn tất
    C->>API: request (nếu có)
    API-->>C: timeout/429/503
    C->>DB: commit nếu xử lý thành công
    C->>R: ACK sau commit
```

Các metrics nên thu trong application:

| Metric/log | Phân biệt được điều gì? |
|---|---|
| `rabbit.handler.active` | Có bao nhiêu handlers đang chạy |
| `rabbit.handler.duration` p95/p99 | Handler quá chậm hay chỉ hiếm spike? |
| Hikari `connections.active/pending` | Thiếu DB pool hay query slow |
| HTTP `client.requests` p95/status | Downstream rate limit/outage |
| Java thread dumps | BLOCKED/WAITING/dạng deadlock |
| GC pause, heap, CPU throttling | JVM stall tài nguyên |
| `business.events.success_total` | Unique successful transactions, không phải delivery counts |
| `business.events.duplicate_total` | Redelivery idempotency suppression |
| `rabbit.listener.retries_total` / DLQ | Retry storm/poison messages |

**Không ghi raw message body/headers có tokens/PII vào logs** chỉ để chẩn đoán backlog. Nên giữ eventId/schemaVersion đã được kiểm soát, routing key, queue, consumer instance và trace ID (không sử dụng message ID làm Prometheus label).

## 14. Bộ lệnh rabbitmqctl/rabbitmq-diagnostics để khoanh vùng

Trước tiên xác định **cluster, node và vhost**. Dùng CLI trên RabbitMQ node hoặc môi trường operator/VM có quyền hợp lệ. Các lệnh dưới đây **chỉ đọc**, không xóa queue hay ACK message.

### 14.1. Queue snapshot

```bash
# Đọc trạng thái các queues trong vhost /.
rabbitmqctl list_queues -p / \
  name type state messages_ready messages_unacknowledged consumers

# Có thể xem queue chỉ định trong danh sách; tên queue chứa dấu .
# không ảnh hưởng tới AMQP vhost.
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged consumers
```

**Cách đọc:**

- `consumers=0` → nhánh A trước.
- `Ready>0, Unacked>0, ACK/s thấp` → nhánh B hoặc C, cần xem actual per-consumer prefetch.
- `state=down` hoặc queue unavailable → không thể kết luận app chậm; kiểm tra queue leader/quorum/cluster state.
- Snapshot hai thời điểm cách nhau 30–60 giây giúp thấy Ready đang tăng/giảm nhưng **chưa thay được counters rate**.

### 14.2. Consumer subscriptions

```bash
rabbitmqctl list_consumers -p /
```

Lệnh liệt kê từng consumer subscription với queue, channel process identifier, consumer tag, ACK mode, prefetch và arguments. Với queue SAC, xem thêm **active flag** trong Management UI/HTTP API vì **consumer count có thể > 1 nhưng chỉ một subscription đang active**. Không giả định `list_consumers` ở mọi RabbitMQ version hỗ trợ mọi column theo cùng thứ tự.

### 14.3. Channel in-flight, prefetch và ACK protocol errors

```bash
rabbitmqctl list_channels \
  name vhost consumer_count messages_unacknowledged prefetch_count
```

**Tình huống:** Một channel có `consumer_count=1`, `messages_unacknowledged=25`, `prefetch_count=25` trong nhiều phút và app không ACK → prefetch exhausted hoặc stalled handler. Nhưng nếu một channel có nhiều consumers, các số này có phạm vi channel, cần đối chiếu `list_consumers` để biết per-consumer prefetch.

### 14.4. Connections và broker alarms

```bash
rabbitmqctl list_connections name state channels send_pend
rabbitmq-diagnostics alarms
rabbitmq-diagnostics status
rabbitmqctl cluster_status
```

Nếu có memory/disk alarms hoặc `state=blocked`, kiểm tra **publisher connections và broker resources** song song với consumer health. Hãy tìm connection/container identity để không nhầm consumer và publisher của cùng một app. Quota OS file descriptors, process limit và connection churn cũng có thể khiến consumer không mở được connection mới.

### 14.5. Quorum queue/cluster

```bash
# Chỉ dùng khi orders.created.q là quorum queue đã tồn tại.
rabbitmq-queues quorum_status -p / orders.created.q

# Trước khi restart một RabbitMQ node:
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

Một queue thiếu majority/leader không có điều kiện phục vụ theo bình thường; **tăng consumers không sửa được**. Khi cluster có ba nodes và quorum queue ba members, nếu mất hai members, cần khôi phục majority hoặc dùng DR runbook có kiểm soát. Không force-reset/forget_cluster_node tùy tiện.

### 14.6. Giới hạn của CLI snapshot

Các lệnh CLI tạo góc nhìn tức thời. Chúng **không** cho p99 handler duration, DB lock waits hay business successes. Để phân biệt slow vs stuck, phải so **time series cùng app logs/traces**. Đừng chạy CLI danh sách hàng trăm nghìn queues liên tục như một cách monitoring; dùng Prometheus/Management API có lọc.

## 15. RabbitMQ Management UI và HTTP API

Khi bật `rabbitmq_management`, vào **Queues and Streams → chọn vhost/queue** và đọc:

1. Queue type/state/leader/members (nếu UI/version hiển thị).
2. **Ready, Unacked, Total** và message bytes.
3. **Consumers** và consumer capacity.
4. **Publish, deliver/get, ACK, redelivery rates** (phân biệt queue ingress và publisher attempts).
5. Consumer details: consumer tag, channel, active flag, prefetch, ACK mode, connection identity.
6. Queue arguments/policy: TTL, DLX, max-length, SAC, quorum delivery limit.

### Query JSON theo vhost và queue

```bash
# Chỉ trên broker management endpoint được cho phép.
# Vhost "/" phải URL-encode thành "%2F".
# Dùng env thay vì đặt password thật vào shell history.
curl --fail --silent \
  --user "${RABBITMQ_USERNAME}:${RABBITMQ_PASSWORD}" \
  "http://127.0.0.1:15673/api/queues/%2F/diag.orders.q"

# Nếu có jq:
curl --fail --silent \
  --user "${RABBITMQ_USERNAME}:${RABBITMQ_PASSWORD}" \
  "http://127.0.0.1:15673/api/queues/%2F/diag.orders.q" |
  jq '{
    name, vhost, type, state,
    messages, messages_ready, messages_unacknowledged,
    consumers, consumer_capacity,
    incoming: .message_stats.publish_details.rate,
    delivered: .message_stats.deliver_get_details.rate,
    ack: .message_stats.ack_details.rate,
    redeliver: .message_stats.redeliver_details.rate
  }'
```

**API JSON có thể không chứa mọi optional metric field** tùy queue type, không có recent traffic, version hoặc sample window. Missing/null **không được tự đọc là 0**. Nếu cần consumer state chi tiết, truy vấn Management API consumers/channels với vhost/permissions đúng và kiểm tra response thực tế.

### Cẩn thận với Management UI “Get messages”

UI có thao tác **Get messages** dùng `basic.get` với cơ chế ACK/requeue được chọn. Đây **không phải luôn là thao tác xem không tác dụng**: có thể thay đổi delivery count/order hoặc settle message. Trên production, ưu tiên metadata/logs/tracing context đã mask; nếu cần lấy payload phải có quyền và phương án bảo vệ PII, không nhấn Get/Purge trên queue đang phục vụ nghiệp vụ chỉ để “xem thử”.

## 16. Prometheus: nhìn xu hướng thay vì một snapshot

RabbitMQ Prometheus plugin xuất aggregated metrics tại `/metrics` và per-object metrics khi yêu cầu tại `/metrics/detailed`. Để xem queue cụ thể, cần request đúng families:

```bash
# Aggregated node-level metrics:
curl --fail 'http://127.0.0.1:15693/metrics'

# Per-queue gauges (Ready, Unacked, Total):
curl --fail \
  'http://127.0.0.1:15693/metrics/detailed?family=queue_coarse_metrics'

# Actual consumer count:
curl --fail \
  'http://127.0.0.1:15693/metrics/detailed?family=queue_consumer_count'

# ACK/delivery/redelivery counters per queue:
curl --fail \
  'http://127.0.0.1:15693/metrics/detailed?family=queue_delivery_metrics'
```

**Endpoint `/metrics/detailed` trả rỗng nếu không cung cấp đúng family/filter**, không có nghĩa RabbitMQ không có queue hoặc không có messages. Lọc theo vhost khi cần bằng query parameter `vhost=...` để giảm cardinality; trên clusters nhiều queues nên thiết kế scrape có mục tiêu và cân nhắc chi phí metrics.

### PromQL truy vấn thực tế

Các metric names dưới đây là các tên do RabbitMQ Prometheus plugin công bố. Điều chỉnh `job`, `vhost`, `queue` đúng label thực tế; kiểm tra duplicate/stale targets theo node:

```promql
# Ready và Unacked của từng queue.
rabbitmq_detailed_queue_messages_ready{job="rabbitmq-queues"}
rabbitmq_detailed_queue_messages_unacked{job="rabbitmq-queues"}

# Số consumer đã đăng ký.
rabbitmq_detailed_queue_consumers{job="rabbitmq-queues"}

# ACK rate 5 phút: phản ánh tốc độ settlement ở queue.
rate(
  rabbitmq_detailed_queue_messages_acked_total{
    job="rabbitmq-queues"
  }[5m]
)

# Redelivery rate: tìm retry/reconnect storm.
rate(
  rabbitmq_detailed_queue_messages_redelivered_total{
    job="rabbitmq-queues"
  }[5m]
)

# Delivery rate (manual-ACK).
rate(
  rabbitmq_detailed_queue_messages_delivered_ack_total{
    job="rabbitmq-queues"
  }[5m]
)
```

**Không dùng `rate(messages_ready[5m])` làm ACK/s**: Ready là gauge, còn `messages_acked_total` là counter. Không dùng dynamic `messageId` hoặc `eventId` làm Prometheus label vì tăng cardinality vô hạn. Khi tính cluster-wide queue metrics, kiểm tra mỗi queue/leader export ở node nào và dedup trước khi cộng; không sum trùng cùng queue xuất hiện từ nhiều scrape targets.

### Ma trận dashboard khuyến nghị

| Panel | Công thức/kênh | Phát hiện |
|---|---|---|
| Ready/Unacked theo queue | Gauge hai series | Chờ broker vs chờ handler/ACK |
| Consumers theo queue | Gauge, sự kiện registration | Consumer vắng/churn |
| ACK vs delivery vs ingress | Counters rates | Drain capacity vs inflow/retry |
| Redelivery/DLQ | Counters rates | Poison loop hoặc reconnect |
| Consumer capacity | Management UI/API/metrics hỗ trợ | Có sẵn consumer để giao ngay? |
| Handler p95/p99 | Spring Actuator/Micrometer | CPU/DB/API bottleneck |
| DB pool + HTTP status | Hikari/HTTP metrics | Tải downstream |
| Broker alarms/queue leader | Node/queue monitoring | Resource và cluster health |
| Oldest business event age | App message timestamp/eventId, controlled | SLO lag thực (không suy từ Ready đơn lẻ) |

### Cảnh báo không nên chỉ dựa queue depth

Một alert `Ready > 10.000 trong 5 phút` có thể bỏ lỡ **Unacked=100.000 và ACK=0**. Cần cảnh báo kết hợp:

- Có backlog nhưng `consumers=0` vượt quá grace period cho queue loại work.
- Ready tăng liên tục, **ACK success rate thấp hơn ingress** kéo dài.
- Unacked đứng gần giới hạn và ACK rate gần 0.
- Oldest message age/SLO vượt ngưỡng.
- Redelivery/DLQ rate đột biến.
- Queue không có majority/leader hoặc node alarms.

Các ngưỡng phải được chọn theo workload và có **dedup/hysteresis** để tránh alert storm khi deploy/restart trong vài chục giây.

## 17. Prefetch và concurrent consumers: điều chỉnh có số đo

Prefetch là số deliveries chưa ACK mà RabbitMQ cho phép mỗi consumer giữ. Với RabbitMQ AMQP 0-9-1:

```java
// RabbitMQ Java Client, chạy trước basicConsume trên channel.
channel.basicQos(20); // Mỗi consumer (theo semantics RabbitMQ).
channel.basicConsume("orders.created.q", false, deliveryCallback, cancelCallback);
```

Khác một số broker AMQP khác, RabbitMQ áp `prefetch_count` **theo từng consumer** khi dùng per-consumer QoS. Từ RabbitMQ **4.3**, global/per-channel prefetch cũ **deprecated và disabled mặc định**; không dùng `basicQos(n, true)` làm thiết kế mới. `prefetch=0` là unlimited, dễ làm client giữ quá nhiều Unacked; quorum queues có thêm giới hạn nội bộ (prefetch cap) bảo vệ Raft log.

### So sánh thay đổi theo nguyên nhân

| Kết quả đo | Thử điều chỉnh | Điều không nên làm |
|---|---|---|
| Ready lớn, Unacked gần 0, handlers idle, consumer capacity thấp | Tăng P=1→5→20, kiểm tra network/dispatch | Nâng thẳng P=1000 |
| Unacked ≈ C×P, handler p99 cao, DB pool 100% | Giảm contention, timeout, rate limit downstream | Tăng P/C để tăng Unacked |
| ACK/s tăng gần tuyến tính khi C tăng, DB còn headroom | Scale C=2→4→8 có đo | Quên giới hạn total in-flight |
| ACK/s không tăng khi C tăng, một queue leader core bão hòa | Cân nhắc queue sharding/multiple leaders | Fanout một event tới mọi shard |
| SAC queue, active=1, consumers=8 | Nhiều shards + SAC mỗi shard nếu ordering cho phép | Nghĩ 8 consumers đang xử lý song song |
| Retry/requeue loop | Sửa exception/limit retries/DLX/backoff | Tăng C gây retry storm |

Với `C` consumers và prefetch `P`, in-flight budget lý thuyết xấp xỉ `C × P` cho cùng listener; trong cluster nhiều pods phải nhân thêm pods. Đây là **giới hạn deliveries**, không phải số concurrent business functions. Payload 1 MiB × 100 consumers × P=100 tạo tiềm năng ~10 GiB raw data in-flight (trước overhead): có thể gây OOM/broker pressure.

### Chọn giữa Simple và Direct containers trong Spring AMQP

| Cơ chế | SMLC | DMLC |
|---|---|---|
| Cấu hình concurrency | `concurrency` và `max-concurrency` | `consumers-per-queue` |
| Execution | Listener executor threads, internal hand-off queue | RabbitMQ Java Client dispatch threads |
| Nhiều queues | Listener có thể subscribe nhiều queues | Consumers mỗi queue theo cấu hình |
| Vấn đề dễ gặp | Listener executor starved, dynamic scaling chậm | Dispatch executor không đủ threads |
| Tuning | Lock min=max khi benchmark, tăng từng bước | Tính tổng `queues × consumersPerQueue × pods` |

Một cấu hình Spring:

```yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        prefetch: 20
        concurrency: 3
        max-concurrency: 6
        default-requeue-rejected: false
```

**Spring `acknowledge-mode: auto` ACK sau listener success**, nên Unacked phản ánh những deliveries container còn chịu trách nhiệm (trừ các trường hợp handler async/batch có semantics riêng). `default-requeue-rejected=false` phải đi cùng DLX/strategy cho message thất bại; đừng copy vào production rồi làm rơi poison messages.

## 18. ACK/NACK và những lỗi channel khiến consumer biến mất

AMQP delivery tags **chỉ có ý nghĩa trên channel nhận**. Một consumer Java bị lỗi ACK:

```text
PRECONDITION_FAILED - unknown delivery tag 42
```

Thường do:

- ACK hai lần cùng delivery tag.
- ACK trên **channel khác** với channel đã deliver.
- Dùng `multiple=true` khi nhiều handler threads hoàn thành **không theo thứ tự**, nên ACK phủ cả các deliveries chưa xong.
- Channel đã bị reset/recover nhưng app giữ deliveryTag cũ rồi ACK vào channel mới.

Khi channel đóng, các deliveries chưa ACK có thể được **requeued**; consumer subscriptions trên channel cũng mất, gây consumer churn và redelivery tăng. **Không chữa bằng cách autoAck=true** vì như vậy chỉ đổi sang rủi ro mất message khi app crash.

### Consumer acknowledgement timeout: phụ thuộc phiên bản

RabbitMQ dùng timeout để ngăn consumer giữ Unacked mãi mãi. Trong **RabbitMQ 4.3+**, tài liệu hiện hành ghi **delivery acknowledgement timeouts chỉ áp dụng cho quorum queues**; các release cũ trước 4.3 có hành vi khác. Timeout mặc định thường là **30 phút** và có thể cấu hình; với AMQP 0-9-1 trong 4.3+, khi quá hạn consumer có thể được cancel (nếu client hỗ trợ thông báo) hoặc channel bị đóng với `PRECONDITION_FAILED`, message quay lại queue để redelivery.

**Đừng nâng timeout lên vài giờ** chỉ để che DB deadlock. Với công việc hợp lệ chạy lâu, cần thiết kế work chunks/idempotent checkpoint/lease/heartbeat ở ứng dụng, điều chỉnh timeout đúng queue type và dự trù impact khi node/channel restart. Kiểm tra docs đúng RabbitMQ version đã triển khai.

### Negative ACK/requeue loop

```java
try {
    handle(delivery.getBody());
    channel.basicAck(delivery.getEnvelope().getDeliveryTag(), false);
} catch (Exception failure) {
    // Requeue=false: cần DLX/DLQ phù hợp nếu muốn giữ lỗi.
    channel.basicNack(delivery.getEnvelope().getDeliveryTag(), false, false);
}
```

Nếu dùng `basicNack(tag, false, true)` liên tục cho một exception không thể sửa (schema invalid), queue có thể **redeliver storm**; delivery/s lớn nhưng successful ACK/s thấp. Thiết kế retry có **backoff, max attempts, DLX, policy, idempotency** thay vì requeue ngay vô hạn.

## 19. Quorum queue, Single Active Consumer và leader availability

### Quorum queue có nhiều replicas nhưng không tăng parallelism tùy ý

Quorum queue có **leader và followers**; một queue/leader hot path có giới hạn song song. Thêm 100 consumers có thể không tăng throughput nếu bottleneck ở leader disk/CPU hoặc Raft replication/network. Với ba-member quorum, mất hai members có thể làm queue **không có majority**, và consumer count còn bao nhiêu cũng không sửa được.

```bash
rabbitmq-queues quorum_status -p / orders.created.q
rabbitmq-diagnostics alarms
rabbitmqctl cluster_status
```

### Single Active Consumer

Nếu queue có `x-single-active-consumer=true`:

- Chỉ một consumer **active** được nhận deliveries tại một thời điểm.
- Các consumers khác giữ subscription để failover, **không xử lý song song**.
- Nếu active consumer làm chậm/treo, queue Ready tăng, dù `consumers=10`.
- Tăng consumers từ 10 lên 100 chỉ làm thêm standby, không tạo throughput gấp 10.

Phải xác định **active flag** của consumer, tìm node/process đang giữ active subscription, và kiểm tra handler duration/prefetch. Nếu cần vừa ordering per-key vừa parallelism, cân nhắc **shard queues theo stable key**, mỗi shard một SAC, kết hợp idempotency.

### Quorum delivery limit, DLX và retained messages

Quorum queues có **delivery limit** nhằm hạn chế poison messages bị delivery lại vô hạn. Khi quá limit, messages có thể bị dead-letter hoặc drop tùy cấu hình DLX/overflow; với at-least-once dead-lettering có thể giữ messages ở source queue trong khi chờ chuyển sang target queue. Vì vậy:

- Kiểm tra **queue type, policies, DLX binding và DLQ depth**, không chỉ Ready/Unacked.
- Không coi messages biến mất khỏi source queue là đã processed thành công.
- Một retry queue không có consumers có thể là deliberate TTL delay mechanism.
- Nếu backlog do DLX target unavailable hoặc thiếu quorum, chỉ scale work consumers không giải quyết được.

### Disk/memory/flow

Resource alarms có thể block publishers ở **toàn cluster**, còn queue leader IO latency hoặc network partition làm queue chậm/không available. Check broker scheduler, disk, quorum leader/members, RabbitMQ queues metrics. Không dùng `purge` để hết disk alarm khi chưa hiểu RPO/retention và approval; có thể cần giảm producers, tăng disk capacity hoặc restore majority.

## 20. Lab Docker: tái hiện ba kiểu queue tồn đọng

Lab dùng một RabbitMQ **node cục bộ**, queue **non-durable** và dữ liệu giả. Mục tiêu không phải benchmark throughput của quorum queue production, mà là **đọc dấu hiệu** ở RabbitMQ trong ba kịch bản:

- **Vắng:** publish 100 messages khi chưa có consumer.
- **Chậm:** consumer xử lý 1 message/250ms, ACK sau xử lý → Ready giảm dần.
- **Bị nghẽn do thiếu ACK:** consumer nhận 5 deliveries rồi cố tình không ACK → Unacked=5, Ready còn lại không được giao tiếp.

**Quan trọng:** Queue ví dụ non-durable và docker chạy với `--rm`, không gắn volume. Mọi dữ liệu **chỉ dùng trong lab** và có thể mất khi dừng container.

### 20.1. Chạy broker local

```bash
docker run --rm -d \
  --name rabbitmq-backlog-lab \
  -p 127.0.0.1:5673:5672 \
  -p 127.0.0.1:15673:15672 \
  -p 127.0.0.1:15693:15692 \
  -e RABBITMQ_DEFAULT_USER=backlog_lab \
  -e RABBITMQ_DEFAULT_PASS=local_lab_only \
  rabbitmq:4-management

docker exec rabbitmq-backlog-lab \
  rabbitmq-plugins enable rabbitmq_prometheus

docker exec rabbitmq-backlog-lab rabbitmq-diagnostics status
```

Endpoints: AMQP `127.0.0.1:5673`, Management UI `http://127.0.0.1:15673`, Prometheus `http://127.0.0.1:15693/metrics`. Các ports host chỉ bind **loopback**; user/password là **demo, không an toàn cho production**.

### 20.2. Java project và dependency

Dùng Java 17+ với Spring Boot parent/BOM và:

```xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Dependency transitively cung cấp `com.rabbitmq:amqp-client`. Hoặc thêm trực tiếp `com.rabbitmq:amqp-client` vào dự án Maven/Gradle riêng với version được chọn theo release notes/BOM đã kiểm thử. Class sau chỉ dùng RabbitMQ Java Client, không tạo Spring context:

```java
package example.rabbitbacklog;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;

public final class BacklogLab {
    private static final String EXCHANGE = "diag.events";
    private static final String QUEUE = "diag.orders.q";
    private static final String ROUTING = "orders.created";
    private static final int PREFETCH = 5;

    private static ConnectionFactory factory() {
        ConnectionFactory f = new ConnectionFactory();
        f.setHost("127.0.0.1");
        f.setPort(5673);
        f.setVirtualHost("/");
        f.setUsername(System.getenv("RABBITMQ_USERNAME"));
        f.setPassword(System.getenv("RABBITMQ_PASSWORD"));
        return f;
    }

    private static void topology(Channel ch) throws Exception {
        // Topology chỉ cho lab: exchange/queue non-durable.
        ch.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, false);
        ch.queueDeclare(QUEUE, false, false, false, null);
        ch.queueBind(QUEUE, EXCHANGE, ROUTING);
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Use: publish | fast | slow | stalled");
        }
        String mode = args[0];
        if (!mode.equals("publish") && !mode.equals("fast")
                && !mode.equals("slow") && !mode.equals("stalled")) {
            throw new IllegalArgumentException("Unknown lab mode");
        }

        try (Connection connection = factory().newConnection("backlog-lab");
             Channel ch = connection.createChannel()) {
            topology(ch);
            if (mode.equals("publish")) {
                // Chỉ phát synthetic messages; không có PII.
                ch.confirmSelect();
                for (int i = 0; i < 100; i++) {
                    byte[] body = (
                            "eventId=FAKE-" + i + ";orderId=ORDER-DEMO")
                            .getBytes(StandardCharsets.UTF_8);
                    var props = new AMQP.BasicProperties.Builder()
                            .contentType("text/plain")
                            .messageId("FAKE-" + i)
                            .build();
                    ch.basicPublish(
                            EXCHANGE, ROUTING, false, props, body);
                }
                ch.waitForConfirmsOrDie(10_000);
                System.out.println("Published 100 synthetic messages.");
                return;
            }

            ch.basicQos(PREFETCH);
            ch.basicConsume(
                    QUEUE, false, // manual ACK, not AMQP autoAck.
                    (consumerTag, delivery) -> {
                        long tag = delivery.getEnvelope().getDeliveryTag();
                        String id = delivery.getProperties().getMessageId();
                        System.out.printf(
                                "DELIVER mode=%s tag=%d messageId=%s%n",
                                mode, tag, id);

                        if (mode.equals("stalled")) {
                            // CỐ Ý QUÊN ACK trong lab:
                            // 5 deliveries in-flight => broker dừng giao.
                            return;
                        }

                        if (mode.equals("slow")) {
                            try {
                                Thread.sleep(250); // Giả lập I/O chậm.
                            } catch (InterruptedException ex) {
                                Thread.currentThread().interrupt();
                                // Không ACK để delivery được requeue
                                // khi channel/connection được đóng.
                                return;
                            }
                        }

                        // Handler đã hoàn tất thì ACK trên CÙNG channel.
                        ch.basicAck(tag, false);
                    },
                    consumerTag -> System.out.println(
                            "CANCELLED: " + consumerTag));

            System.out.println(
                    "Consumer running, press ENTER to stop.");
            System.in.read(); // Chạy với console tương tác.
        }
    }
}
```

**Giải thích code:**

- `publish` tạo 100 messages giả; `basicPublish` với `mandatory=false` vì topology đã khai báo chắc chắn. Chương trình dùng publisher confirms để biết broker xác nhận publish, nhưng **không kiểm chứng business commit**; production nên có `mandatory=true` + returns.
- `fast` ACK ngay, không có artificial wait.
- `slow` giả lập chờ I/O 250ms rồi ACK; với một callback tuần tự, tốc độ tối đa xấp xỉ **4 messages/s** (chưa kể overhead).
- `stalled` cố tình **không ACK** năm message đầu; broker sẽ hết credit (prefetch=5). Đây là mô phỏng **ACK bị bỏ quên**, không phải mô phỏng DB deadlock thực; dấu hiệu RabbitMQ tương tự về Ready/Unacked/ACK.
- `System.in.read()` giữ consumer chạy cho đến khi người học nhấn Enter; cần console tương tác. Nếu khởi chạy trong CI/headless thì phải thay cơ chế điều phối bằng test harness riêng.
- Khi connection/channel đóng, Unacked trong chế độ `stalled` được RabbitMQ requeue (đôi khi cần một khoảng ngắn). Consumer application phải hỗ trợ redelivery/idempotency.

**Giới hạn lab:** Không có retry/DLX/transaction DB/HA. Không dùng pattern “cố tình quên ACK” trên queue dữ liệu thật. Nếu cần xử lý lỗi production, dùng bounded retries, DLQ và application monitoring.

### 20.3. Chuẩn bị terminal chạy class

Trên Linux/macOS shell:

```bash
export RABBITMQ_USERNAME=backlog_lab
export RABBITMQ_PASSWORD=local_lab_only
```

Chạy `BacklogLab.main("publish")` hoặc `BacklogLab.main("slow")` từ IDE với argument tương ứng. Khi chạy từ Maven exec plugin/Gradle hoặc jar, đảm bảo classpath đã có RabbitMQ Java Client dependency; command cụ thể phụ thuộc build tool/dự án, không cần build ở bước viết bài.

### 20.4. Kịch bản A: consumer vắng

1. Không chạy bất kỳ consumer nào.
2. Chạy `BacklogLab publish` một lần.
3. Đọc queue:

   ```bash
   docker exec rabbitmq-backlog-lab rabbitmqctl list_queues -p / \
     name messages_ready messages_unacknowledged consumers
   ```

4. Mong đợi:

   ```text
   diag.orders.q     Ready ~100   Unacked 0   Consumers 0
   ```

5. Management UI hiển thị consumer capacity khoảng **0%** cho queue không có consumer.

**Kết luận:** Queue lưu message đúng semantics, không có listener nhận. Sửa bằng chạy một consumer **đúng vhost/queue** hoặc xác minh queue đây có phải DLQ/delay queue được thiết kế không có consumer không.

### 20.5. Kịch bản B: consumer chậm

1. Queue đang có khoảng 100 Ready messages, chạy `BacklogLab slow` với console tương tác.
2. Mỗi message mất khoảng 250ms, nên **ACK/s xấp xỉ 4** nếu không có overhead đáng kể.
3. Sau 5 giây, có thể thấy Ready giảm khoảng 20 messages và Unacked dao động trong phạm vi prefetch 5.
4. Xem Management rate chart: **ACK/s > 0**, Ready giảm chậm; nếu producers vẫn publish 10/s, Ready **vẫn tăng ~6/s**.
5. Nhấn Enter dừng consumer.

Kết quả phụ thuộc scheduling/host load và thời gian lấy snapshot; không đòi exact Ready count từng giây.

### 20.6. Kịch bản C: consumer nghẽn do không ACK

1. Để lab queue có backlog (nếu đã drain hết, chạy lại `publish` với fake data).
2. Chạy `BacklogLab stalled`, quan sát consumer đăng ký và nhận một số deliveries.
3. Lấy snapshot:

   ```bash
   docker exec rabbitmq-backlog-lab rabbitmqctl list_queues -p / \
     name messages_ready messages_unacknowledged consumers

   docker exec rabbitmq-backlog-lab rabbitmqctl list_channels \
     name consumer_count messages_unacknowledged prefetch_count
   ```

4. Mong đợi: **Consumers=1, Unacked≈5, ACK rate≈0, Ready vẫn >0**. Vì prefetch=5, broker **không deliver thêm** đến khi được ACK.
5. Nhấn Enter để chương trình đóng connection; quan sát Unacked trở về Ready sau disconnect/requeue.
6. Chạy `BacklogLab fast`, đợi ACK hết 100 messages giả.

**Điểm học:** Khi Unacked đã đủ prefetch mà ACK=0, **tăng prefetch không khôi phục tính đúng của handler**. Cần sửa chỗ code không ACK/exception/DB deadlock trước. Khi ngắt consumer, các messages được redeliver, nên app thật cần idempotency.

### 20.7. Dọn lab

```bash
# CHỈ dừng container disposable do bài tạo.
docker stop rabbitmq-backlog-lab
```

Container có `--rm` và không gắn volume; dữ liệu lab bị xóa. **Không dùng `purge_queue` hoặc xóa PVC/volume production** để tái hiện kết quả của bài học.

## 21. Spring AMQP: instrument một listener chậm an toàn

Với Spring Boot 3.5 / Spring AMQP 3.x, chọn **một acknowledgement strategy nhất quán**:

- **AUTO theo Spring:** Container ACK sau khi listener xử lý thành công; exception chuyển tới error handler/retry/requeue policy. Không gọi `basicAck` thủ công nếu đang ở chế độ này.
- **MANUAL theo Spring:** Listener chịu trách nhiệm ACK/NACK trên **đúng channel đã deliver**. Dùng khi cần kiểm soát transaction boundary/recovery đặc biệt.
- **NONE theo Spring:** AMQP auto acknowledgement (không đợi handler), chỉ dùng khi semantics at-most-once được chấp nhận.

### 21.1. Cấu hình listener có giới hạn

```yaml
spring:
  application:
    name: orders-consumer
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: ${RABBITMQ_VHOST:/}
    listener:
      type: simple
      simple:
        acknowledge-mode: manual
        prefetch: 10
        concurrency: 2
        max-concurrency: 2
        default-requeue-rejected: false

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
```

**Điều kiện:** Nếu khai báo `acknowledge-mode: manual` thì listener **bắt buộc có đường ACK hoặc NACK rõ ràng**, không chỉ return bình thường. Nếu failure bị reject với `requeue=false`, queue cần DLX/DLQ hoặc cơ chế lưu lỗi tương đương; nếu không, message có thể bị drop. Mẫu này giả định topology được provision trước (queue/exchange/permissions) và đã bật appropriate Micrometer/Actuator registry.

### 21.2. Tách business transaction khỏi AMQP settlement

Một listener dùng Micrometer Timer và logger an toàn:

```java
package example.rabbitbacklog;

import com.rabbitmq.client.Channel;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.io.IOException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersManualAckListener {
    private static final Logger log =
            LoggerFactory.getLogger(OrdersManualAckListener.class);

    private final MeterRegistry meters;
    private final OrdersBusinessService businessService;

    public OrdersManualAckListener(
            MeterRegistry meters, OrdersBusinessService businessService) {
        this.meters = meters;
        this.businessService = businessService;
    }

    @RabbitListener(
            id = "orders-created-worker",
            queues = "orders.created.q")
    public void consume(Message message, Channel channel)
            throws IOException {
        var props = message.getMessageProperties();
        long tag = props.getDeliveryTag();
        String eventId = props.getMessageId();
        Timer.Sample sample = Timer.start(meters);
        String result = "success";
        try {
            // businessService.processOnce chạy transaction,
            // commit DB + dedup theo eventId trước khi return.
            businessService.processOnce(eventId, message.getBody());
        } catch (Exception error) {
            result = "failed";
            log.error(
                    "Failed processing eventId={} queue=orders.created.q",
                    eventId, error);
            // Chỉ NACK khi business processing lỗi;
            // DLX phải được cấu hình để giữ failed messages.
            channel.basicNack(tag, false, false);
            return;
        } finally {
            sample.stop(Timer.builder(
                    "orders.listener.business.duration")
                    .tag("result", result)
                    .register(meters));
        }

        // Chỉ ACK khi business transaction đã commit.
        // Nếu ACK thất bại do connection loss, message sẽ có
        // thể redeliver, processOnce phải idempotent.
        channel.basicAck(tag, false);
    }
}
```

Trong ví dụ trên, `OrdersBusinessService` là một service nghiệp vụ **phải tự triển khai** (ví dụ `@Transactional` JDBC/JPA, insert inbox record có UNIQUE(eventId), side effect, commit). Không dùng `eventId=null` làm khóa dedup: chuẩn hóa message contract và **reject/quarantine** message thiếu ID.

**Đặc biệt:** Callback bắt `Exception` từ business handler, nhưng không bọc chung `basicAck` trong catch rồi tiếp tục `basicNack` cùng tag nếu ACK đã gửi một phần. Lỗi ACK là **unknown settlement outcome**, cần reconnect/reconciliation thay vì ACK/NACK lại không điều kiện.

### 21.3. Các metrics giúp phân biệt slow và blocked

```text
orders.listener.business.duration_seconds{result="success"}
orders.listener.business.duration_seconds{result="failed"}
HikariCP pending/active connections
JVM blocked/waiting threads
HTTP client p95/p99 + 429/503
RabbitMQ queue Ready/Unacked, ACK/s, redelivery/s
Spring listener container active/consumer count
Business event unique-success rate/inbox dedup count
```

Metric Micrometer `orders.listener.business.duration` sẽ được hệ thống xuất theo tên và suffix phù hợp backend; cú pháp series minh họa, phải kiểm tra actual `/actuator/prometheus` trước khi viết alert rule. Không đưa `eventId` vào metric tag; dùng logs/traces đã kiểm soát để tương quan ID.

### 21.4. Khi một handler “bị treo” vì HTTP call

Hãy kiểm tra timeout có **ba tầng**:

1. **Connection timeout:** mở TCP/TLS tới dependency không vô hạn.
2. **Read/response timeout:** dependency không gửi response thì dừng có kiểm soát.
3. **Overall request/transaction deadline:** một call nối nhiều retries phải có tổng deadline.

Khi exception xảy ra, phân loại **transient** (timeout/503) và **permanent** (invalid schema/auth policy) rồi retry có delay/jitter, giới hạn attempts hoặc DLQ. Không dùng `while(true) retry immediately` trong listener: nó giữ Unacked và làm DB/API bị đánh liên tục.

## 22. Sự cố sau deploy, scale và autoscaling

### Pod Ready không chứng minh consumer đã subscribe

Một HTTP readiness endpoint chỉ nói service trả 200; RabbitMQ listener có thể:

- Chưa start (Spring profile/feature toggle/autoStartup=false).
- Bị cancel/không tồn tại queue/vhost.
- Đang retry connect do TLS/auth/network.
- Đã subscribe nhưng executor treo.
- Đang giữ đầy prefetch mà không ACK.

Để health-check đầy đủ, ứng dụng nên expose **listener registration/active state và last-success timestamp**, đồng thời tránh liveness probe quá nhạy làm **restart storm** khi broker failover ngắn. Tách **app-process liveness** và **readiness để xử lý business messages**.

### KEDA/HPA: scale theo Ready có thể hiểu sai

Một autoscaler chỉ thấy `messages_ready=0` có thể scale down dù queue `messages_unacknowledged=1000` đang nằm trong workers. Khi pods bị kill trước ACK, messages redeliver và backlog xuất hiện lại. Scale theo **Ready, Unacked, oldest age, ACK success rate và downstream headroom** với cooldown và max replicas.

| Điều kiện | Hành động phù hợp |
|---|---|
| Queue work có Ready cao, consumers=0 do replica=0 | Khôi phục scaler/replicas/credentials |
| App crash-loop liên tục | Fix config/memory/probe, không scale vô hạn |
| Unacked cao, handler blocked DB | Điều tra DB, không scale thêm consumers |
| Active handler còn capacity, ACK/s tăng theo C | Canary scale C/pods có budget |
| SAC queue chỉ active=1 | Không coi thêm standby là tăng throughput |

### Triển khai phiên bản mới bị poison message

Một parser mới không đọc được schema cũ khiến listener liên tục NACK/requeue; dashboard có thể cho thấy delivery rate rất cao, nhưng **business success=0**. Giải pháp là rollback parser/enable backward-compatible schema, phân loại DLQ/quarantine và replay sau sửa. Tăng consumers trong lúc retry storm chỉ làm lỗi nhanh hơn.

## 23. Timeline khi consumer kết nối bị mất

AMQP clients có heartbeat và broker cần một khoảng thời gian để phát hiện TCP đã chết. Một process bị kill/host mất mạng **không phải lúc nào** consumer count và Unacked đều thay đổi ngay trong cùng snapshot.

```mermaid
sequenceDiagram
    participant C as Consumer Java
    participant R as RabbitMQ
    participant M as Metrics/Monitor
    R->>C: Deliver tags 1..20
    M->>R: Snapshot: consumers=1, Unacked=20
    Note over C: Network partition / process crash
    M->>R: Có thể vẫn thấy in-flight tạm thời
    R--xC: Detect disconnect / heartbeat timeout
    R->>R: Requeue unacknowledged deliveries
    M->>R: Consumers giảm, Ready tăng lại
    Note over R,M: Recovery khác nhau theo queue type/version
```

Nếu ứng dụng restart nhanh, một consumer mới có thể subscribe lại trong khi các messages cũ vừa được requeue. Có thể xuất hiện **redelivery=true**, kể cả message đã tạo side effect DB trước khi crash. Vì vậy **inbox UNIQUE(eventId)** và ACK sau commit là thiết kế bắt buộc với giao dịch quan trọng.

### Logs cần tương quan

- RabbitMQ: connection closed, missed heartbeats, channel exception, consumer cancelled, delivery ACK timeout.
- Kubernetes: Pod restart/OOMKilled/eviction, rollout, node drain, DNS/network policy changes.
- Spring: `SimpleMessageListenerContainer` consumer restart, authentication failure, missing queue, listener exception.
- Java: `ShutdownListener`, `Recoverable` connection recovery events (nếu dùng recovery), thread dumps và GC.
- Business: eventId/traceId, side-effect status, inbox/outbox table.

**Giới hạn quan sát:** `consumer count=0` cùng Ready=100.000 chưa phân biệt được “chưa bao giờ có consumer” với “consumer vừa crash”; cần historical series và deployment/events timeline.

## 24. Troubleshooting queue leader/network/connection

Không phải backlog nào cũng do application handler.

| Dấu hiệu | Giả thuyết | Cách xác minh |
|---|---|---|
| Quorum queue không có leader hoặc minority | Queue chưa available | `quorum_status`/cluster_status, Raft members |
| Node disk latency cao, queue leader hot | Broker dispatch/replication nghẽn | Disk p99, node scheduler, quorum stats |
| Tăng consumers nhưng không tăng ACK/s, app idle | Single queue hot path hoặc transport bottleneck | Leader CPU/process, network/channels, shard test |
| Có connections nhưng không có subscriptions | Queue/vhost/TLS/permission/listener registration | `list_connections/list_consumers`, logs |
| TCP send_pend lớn | Socket output không drain nhanh | `list_connections send_pend`, network, client read |
| Alarms active, publishes timeout | Resource alarm block publishers | `rabbitmq-diagnostics alarms`, blocked notifications |
| Auth/permission errors | Consumer bị từ chối read queue | RabbitMQ logs/permissions |
| High channel churn | Channel error/redeclare/ACK protocol bug | `list_channels` time series, application shutdown logs |
| Consumer priority/SAC | Một số subscriptions không nhận | Consumer active flags/priority |
| Broker mất disk | Disk alarm, unavailable queues | Disk free, PV/CSI events, node logs |

### Quorum queue khác classic queue

Một **classic queue** không replicated có thể trở nên unavailable nếu node chứa queue data down. Một **quorum queue** có thể tiếp tục khi remaining members còn majority nhưng bị pause ngắn do leader election; nếu mất majority thì không. Trong cả hai trường hợp, **thêm consumer pods** không giải quyết data unavailability.

RabbitMQ Streams có cơ chế **consumer offsets/retention** và metric lag khác, không nên áp bảng Ready/Unacked của AMQP work queue mà không kiểm tra stream protocol/consumer type. Với RabbitMQ Super Streams, cần phân tích lag từng partition/shard.

### Cẩn thận khi dùng consumer ACK timeout làm “chữa cháy”

Timeout có thể giải phóng deliveries của consumer bị kẹt và đưa chúng cho worker khác, nhưng nếu handler cũ **vẫn đang chạy side effect** thì message có thể được xử lý đồng thời ở hai nơi sau timeout/reconnect. Phải có **transactional idempotency/fencing** ở downstream; timeout không phải exactly-once lock.

## 25. Incident runbook: chẩn đoán trước, thay đổi sau

Khi một queue nghiệp vụ tăng backlog nhanh, người trực cần một **checklist quyết định cụ thể** thay vì thử hàng loạt cấu hình:

### Giai đoạn 0–5 phút: khoanh vùng và bảo toàn bằng chứng

1. Ghi **UTC time, cluster, node, vhost, queue name/type, version**, business impact và queue ownership.
2. Kiểm tra **exchange/bindings**, để chắc chắn đo đúng queue và message flow; queue Ready cao có thể đến từ **một publisher mới gửi sai loại workload** chứ không phải consumer đổi.
3. Lưu baseline **Ready, Unacked, Total, Consumers, Consumer Capacity, ingress/deliver/ACK/redelivery/DLQ rates**, mỗi loại có timestamp/window.
4. Xem node alarms/cluster majority, K8s Pods/Service, ứng dụng/error rate, DB/HTTP downstream.
5. **Không purge, xóa PVC, hạ quorum member count, bật autoAck=true hay tăng consumer vô giới hạn**.

### Giai đoạn 5–15 phút: chọn đúng một nhánh

| Nhánh | Bằng chứng cần có | Hành động ít rủi ro |
|---|---|---|
| **A — consumer vắng** | Consumers=0, app pod/restart/connection/listener lỗi | Fix process/config/vhost/permission, cho listener đăng ký lại |
| **B — consumer chậm** | ACK/s>0 nhưng < ingress, handlers chạy, p95/p99 cao | Tìm bottleneck app/DB/API, canary tune C/P nếu có headroom |
| **C — consumer nghẽn** | Unacked≈C×P, ACK≈0, handler stuck, timeout hoặc ACK errors | Fix deadlock/timeout/ACK handling, hạn chế retry |
| **Broker/queue unavailable** | Quorum thiếu majority, queue down, disk issue | Khôi phục broker/queue member/storage an toàn |
| **Retry storm/poison messages** | Redeliveries≈deliveries, DLQ/retry cao, successes thấp | Cô lập poison events, bounded retry/DLX |

### Giai đoạn 15–30 phút: khôi phục có kiểm soát

1. Xác định **capacity của DB/API/broker**, quyết định giảm input hay tăng throughput. Nếu producer có thể pause/slowdown an toàn, dùng **producer rate limit/backpressure** để giảm backlog growth.
2. Nếu tăng consumers/prefetch, thay **một tham số**, dùng canary vài pods/queues và theo dõi ACK/s, p99, Unacked, memory, DB quota.
3. Nếu listener bị kẹt, xử lý nguyên nhân, dùng **graceful restart** khi còn quorum/app readiness; chuẩn bị cho redelivery của các Unacked.
4. Kiểm tra **dead-letter behavior, delivery-limit và retry topology** trước khi đưa một nhóm failed events trở lại. Không tự động “replay all DLQ” lên queue đang nghẽn.
5. Quan sát **Ready+Unacked giảm** và **unique business success tăng**, không chỉ “consumers>0”.
6. Ghi mọi thay đổi và thời điểm vào incident timeline; rollback nếu business success không tăng/latency xấu hoặc có duplicate side effects.

### Giai đoạn xác nhận khôi phục

| Điều kiện | Bằng chứng |
|---|---|
| Consumer registration đúng | Consumer count/active, channel OK, no repeated cancellation |
| Không còn stall | ACK/s ổn định, handler p95/p99 và DB pool cải thiện |
| Broker healthy | Không alarms, queue/cluster majority đúng |
| Backlog đang drain | Ready/Unacked xu hướng giảm, net drain > 0 |
| Không mất dữ liệu nghiệp vụ | Outbox/inbox/audit, eventId reconciliation |
| Không tạo retry storm | Redelivery/DLQ không đột biến |
| SLO bình thường | Age of oldest business event dưới ngưỡng |

**Không đóng incident chỉ vì queue depth giảm trong một phút**: nó có thể giảm vì TTL/overflow/DLX hoặc message chuyển từ Ready sang Unacked. Phải đối chiếu business records.

## 26. Chọn biện pháp xử lý theo căn nguyên, không theo vẻ ngoài

| Căn nguyên | Biện pháp đúng | Nguy cơ cần kiểm soát |
|---|---|---|
| Consumer deployment down | Khôi phục Pods/VM/process, listener registration | Reconnect storms, cache warm-up |
| Sai vhost/queue/ACL | Sửa config/secret/permissions least privilege | Không tạo nhầm queue mới |
| Mất connection do heartbeat/TLS | Sửa network/certificate, recovery | Unknown publisher confirms, redeliveries |
| Prefetch quá thấp và app còn headroom | Tăng P từ nhỏ đến vừa, đo | Client memory, unfair scheduling |
| Concurrency quá thấp | Thêm C/pods có budget | DB/API quota, connection/channels |
| DB lock contention/pool full | Tối ưu query/transactions, giảm arrivals/retries | Thay prefetch không sửa SQL |
| Downstream 429/503 | Retry với backoff+jitter, circuit breaker, cap rate | Thundering herd, stale messages |
| Handler không ACK | Sửa code/transaction boundary, idempotency | Redelivery sau restart |
| Consumer timeout | Sửa long-running handler/checkpoint/timeout phù hợp | Reprocessing song song |
| Single Active Consumer | Shard theo stable business key nếu cần parallelism | Ordering, key remapping |
| One hot quorum leader | Phân tải queues, cân leaders, kiểm tra disk | Raft replica overhead |
| Quorum loss | Khôi phục majority/DR, **không force-reset** | Data safety |
| Broker memory/disk alarm | Tăng capacity/giảm producers, làm queue drain | Không purge xóa business data |
| Poison message loop | Giới hạn retry, DLX/DLQ, fix schema | Replay kiểm soát |
| Unbounded queue from burst | Admission control/producer quotas, capacity plan | TTL/overflow có thể drop messages |

### Vì sao không khởi động “người tiêu thụ nhiều hơn” ngay?

Một queue tồn đọng 1 triệu đơn hàng, DB chỉ xử lý an toàn 1.000 writes/s, nhưng producers đang tạo 1.500/s. Khi chạy thêm 100 consumers, DB pool 100% và retries tăng; business success vẫn 1.000/s, queue growth còn có thể nhanh hơn. Cần **giảm arrival hoặc tăng capacity thật của DB**, không chỉ đổi số worker.

## 27. Sizing capacity và kế hoạch drain

Giả sử queue có:

```text
Current backlog (unique business events) = 500.000
New enqueues from producers              = 1.200 events/s
Current unique successful processing      = 900 events/s
Desired recovery time                     = 30 min = 1.800 s
```

Hiện tại backlog tăng gần 300/s. Để drain 500.000 events trong 30 phút **trong khi ingress vẫn 1.200/s**:

\[
\mu_{\text{needed}} \ge 1200 + \frac{500000}{1800}
\approx 1478\text{ events/s}
\]

Nếu database có sustained capacity tối đa 1.300 writes/s, thì dù tăng concurrency RabbitMQ thế nào, cũng **không đạt** 30 phút nếu không giảm input hoặc mở rộng/đổi downstream.

### Ước lượng active workers

Với mỗi handler xử lý tuần tự trung bình \(S=35ms\), worker lý tưởng xử lý khoảng \(1/0.035 \approx 28.6\) events/s. Số active handlers tối thiểu lý tưởng:

\[
C_{\text{ideal}} \approx \lceil1478 \times 0.035\rceil=52
\]

**Đây chỉ là lower-bound heuristic** theo service time trung bình khi không có CPU/DB/network contention. Cần đo tail latency và headroom; thêm 52 workers không có tác dụng nếu DB vẫn chỉ 1.300 writes/s.

### Tốc độ xử lý cần phân biệt

| Rate | Khi nào được dùng để tính drain? |
|---|---|
| Queue ACK/s | Gần với drain nếu ACK sau **business success**, ít duplicate, không delete/drop |
| Queue deliver/s | **Không**: có thể gồm redeliveries và unprocessed |
| Publisher attempts/s | **Không**: có thể unroutable/retried |
| Queue enqueued/s | Dùng làm inflow thực tế của queue |
| Business unique-success/s | Tốt nhất cho kế hoạch phục hồi nghiệp vụ |
| DLQ/rejected/s | Phải báo riêng vì không phải success |

### Không dùng Little's Law trên queue đang tăng vô hạn

Little’s Law \(L=\lambda W\) có ý nghĩa cho hệ thống ở **trạng thái ổn định** và nhất quán phạm vi đo. Nếu arrival lớn hơn useful completion rate lâu dài, backlog không có steady state; lấy một W cố định để suy “nên đặt prefetch bằng bao nhiêu” là sai. Trước tiên cần làm \(\mu>\lambda\), sau đó mới chọn C/P dựa trên SLO/cost.

### Producer side backpressure

Với publisher Java/Spring AMQP, giảm gửi bằng **rate limit** hoặc tạm dừng phát từ outbox theo chính sách có thể giúp queue dần drain, trong khi **outbox giữ message bền vững** để phát lại sau. Đừng bỏ publisher confirms hoặc chuyển message sang at-most-once để giảm ingress. Nếu RabbitMQ memory/disk alarm xảy ra, cần xem `connection.blocked` notifications và xử lý producer timeouts/UNKNOWN outcomes theo outbox.

## 28. Case studies: sáu bức tranh, sáu cách xử lý khác nhau

### A. Thay Docker image làm listener không start

Sau deploy, `Ready=120.000`, `Unacked=0`, `consumers=0`. Kubernetes Pods 4/4 Running, nhưng Spring logs báo `NOT_FOUND - no queue 'orders.created.q' in vhost 'prod'`. Queue thật ở vhost `/orders`.

**Chẩn đoán:** consumer vắng do **sai vhost/topology config**, không phải xử lý chậm. **Khắc phục:** sửa vhost/secret, kiểm tra permissions, listener registration; không cần prefetch tuning. Chạy synthetic smoke test và xem consumer count > 0, ACK/s bắt đầu tăng.

### B. Email API 429 tạo backlog

`Ready=50.000`, `Unacked=200`, `consumers=20`, `ACK/s=150`, ingress 400/s. App logs cho thấy email provider trả 429, retry trong handler không có backoff và thread pool full.

**Chẩn đoán:** consumers có mặt nhưng bị downstream throttling; Unacked cao có thể do retry chờ. **Khắc phục:** rate limit theo provider quota, backoff+jitter, circuit breaker, DLQ khi cần; giảm concurrency nếu đang vượt quota. Đo **successful emails/s** và oldest age.

### C. Một handler deadlock giữ hết prefetch

`Ready=10.000`, `Unacked=5`, `consumers=1`, `prefetch=5`, `ACK/s≈0`. Thread dump cho thấy lock cycle.

**Chẩn đoán:** consumer bị nghẽn trong app. **Khắc phục:** sửa deadlock, rollout có kiểm soát, chuẩn bị redelivery sau channel close. **Không** nâng prefetch từ 5 lên 500 rồi tuyên bố đã xử lý.

### D. Single Active Consumer nhìn như đủ workers

Queue có `consumers=12` nhưng active flag chỉ **một consumer**. Workload đòi ordering theo `customerId`, handler tuần tự mất 100ms, ingress 100/s.

**Chẩn đoán:** SAC giới hạn khoảng 10/s trên một queue nếu handler tuần tự, các standby không tạo parallelism. **Khắc phục:** nếu domain cho phép, shard theo customerId, một SAC/shard; kiểm tra ordering/cutover/dedup. Tăng consumersPerQueue đơn thuần không giúp.

### E. Consumer count chập chờn do ACK timeout

Ready/Unacked dao động bất thường, `redelivery/s` tăng; logs có `PRECONDITION_FAILED` do ACK timeout hoặc unknown delivery tag. App đã tăng number of pods nhưng backlog tăng.

**Chẩn đoán:** lỗi protocol/long-running handler dẫn đến channel đóng rồi requeue. **Khắc phục:** sửa ACK tags/channel handling, đặt timeout phù hợp queue type/version, tách long-running work và idempotency; không chỉ scale.

### F. Quorum leader/replicas không khỏe

Cluster ba nodes, quorum queue ba members nhưng hai nodes unavailable. `consumers=20` trên app, vẫn Ready lớn, ACK/s thấp hoặc queue lỗi unavailable. RabbitMQ alarms/cluster logs cho thấy queue mất majority.

**Chẩn đoán:** queue/cluster availability, không phải số consumer. **Khắc phục:** giữ node còn sống, khôi phục quorum members bằng runbook/DR; không force-reset hoặc xóa PVC để có “3 Pods Ready”. Sau phục hồi mới kiểm tra client reconnect, publisher confirm UNKNOWN và business event reconciliation.

## 29. Những anti-pattern khiến backlog trở thành sự cố dữ liệu

| Cách xử lý sai | Vì sao nguy hiểm | Thay thế |
|---|---|---|
| Chỉ xem `messages` mà không tách Ready/Unacked | Không phân biệt chưa giao và chưa ACK | Dùng hai gauges, consumer count và ACK rate |
| “Có 10 Pods = có 10 consumers” | Listener có thể không register, SAC chỉ active=1 | Đọc `list_consumers` và active |
| Queue Ready cao → tăng prefetch 1.000 | Chuyển backlog sang Unacked, tăng memory/blast radius | Điều tra handler/ACK trước |
| Unacked cao → bật AMQP autoAck=true | Có thể mất message khi app crash | ACK sau commit, giới hạn prefetch |
| Dùng `Spring acknowledge-mode=auto` như AMQP autoAck | Nhầm settlement semantics | Kiểm tra mode ở đúng tầng |
| Dùng consumer capacity như CPU% | Đây là thời gian queue có thể giao ngay, không phải CPU | So với Ready/ACK/app metrics |
| Capacity 100% → khẳng định chịu peak | Queue có thể idle nên báo 100% | Load test representative burst |
| `connection.blocked` → “broker đang chặn consumers” | Alarms nhắm publishing connections | Phân biệt producer/consumer TCP connections |
| Tăng C khi DB pool 100% | Hàng chờ và timeout downstream tăng | Tối ưu DB/rate limit, budgets |
| Coi delivery/s là success/s | Retry/redelivery có thể rất cao | Unique business success/s + ACK |
| NACK requeue ngay vô hạn | Poison message tạo retry storm | Backoff, max attempts, DLX/DLQ |
| ACK trên channel khác | PRECONDITION_FAILED, channel đóng | ACK đúng channel/tag |
| `multiple=true` với multithreaded completions out-of-order | ACK cả deliveries chưa xử lý | ACK riêng tag hoặc quản lý ordered settlement |
| Increase consumer_timeout vô hạn | Che deadlock/long-running handler | Chunk jobs, checkpoint, timeout phù hợp |
| Restart mọi Pods để “refresh connection” | Requeue storm/mất quorum/duplicate work | Graceful rollout một nhóm, check quorum |
| Purge để dashboard xanh | Xóa messages nghiệp vụ | Recovery plan, outbox/DLQ/replay |
| Bỏ DLQ chỉ vì queue gốc đã rỗng | Failed messages chuyển đi, business chưa thành công | Theo dõi retry/DLQ cùng queue gốc |
| Bật consumer xử lý DLQ mà không kiểm tra | Reprocess poison hàng loạt | Manual/bounded replay sau sửa nguyên nhân |
| Scale consumers cho quorum queue thiếu majority | Queue không thể phục vụ | Khôi phục Raft majority |
| Quên vhost khi tìm consumer | Đo nhầm queue cùng tên | Ghi rõ cluster/vhost/name |
| Tin Pod Running = listener hoạt động | AutoStartup/connection/permissions có thể lỗi | Read actual subscription & readiness |
| Không đo p95/p99 của handler | Throughput trung bình che tail latency | Instrument Timer, DB/API latency |
| Dump raw payload/token vào logs | Lộ PII và secrets | Metadata allowlist và fake fixtures |
| Sử dụng eventId làm Prometheus label | High cardinality, TSDB quá tải | EventId trong trace/logs có kiểm soát |
| So snapshot trước/sau ở khác traffic | Sai nguyên nhân thay đổi queue depth | So same-window ingress/ACK trends |
| Chỉ tối ưu ACK/s rồi bỏ idempotency | ACK cao nhưng double-charge | DB inbox/unique eventId và reconciliation |

## 30. Câu hỏi tự kiểm tra

1. `messages_ready` và `messages_unacknowledged` khác nhau thế nào?
2. Queue có Ready=100.000, Unacked=0, consumers=0 gợi ý nhánh nào?
3. Vì sao `consumers=0` đôi khi là thiết kế hợp lý cho một DLQ/delay queue?
4. Khi `consumers=10` nhưng chỉ một consumer active, cần kiểm tra queue feature gì?
5. Consumer capacity 0% có nghĩa chính xác gì?
6. Consumer capacity 100% có bảo đảm consumer đủ nhanh khi traffic peak không?
7. Khi ACK/s=100 và queue enqueued/s=400 liên tục, backlog tăng khoảng bao nhiêu mỗi giây nếu không có other flows?
8. Khi Ready=0, Unacked=2.000, có thể kết luận đã xử lý hết business messages không?
9. AMQP `autoAck=true` khác Spring AMQP `acknowledge-mode=auto` ra sao?
10. Khi Unacked gần `C×P` và ACK/s gần 0, yếu tố nào cần kiểm tra đầu tiên?
11. Vì sao tăng prefetch 10→1.000 không giải quyết DB deadlock?
12. Vì sao publisher connection báo `blocked` không có nghĩa RabbitMQ chủ đích chặn consumer-only connection?
13. RabbitMQ memory/disk alarms chủ yếu chặn hướng dữ liệu nào?
14. Lệnh CLI nào liệt kê consumer subscriptions trong vhost?
15. Lệnh CLI nào xem các channels có Unacked/prefetch?
16. Lệnh CLI nào kiểm tra queue leader và quorum members?
17. Vì sao queue leader mất majority không được sửa bằng thêm consumer Pods?
18. Metric Prometheus nào là gauge của Ready? Metric nào là counter ACK?
19. Vì sao không dùng `rate(messages_ready[5m])` làm ACK/s?
20. Vì sao `/metrics/detailed` có thể không trả metric nếu không truyền family?
21. Khi consumer callback ACK sai delivery tag, RabbitMQ có thể phản ứng như thế nào?
22. Sau khi client mất network, Unacked có về Ready **ngay lập tức** không?
23. Vì sao cần idempotent inbox sau redelivery?
24. RabbitMQ 4.3+ áp consumer acknowledgement timeout cho loại queue nào theo docs hiện hành?
25. Nếu business handler hợp lệ mất hơn 30 phút, có nên chỉ tăng timeout mãi mãi không?
26. Vì sao delivery rate rất cao cùng redelivery rate rất cao có thể là biểu hiện xấu?
27. Khi DB pool cạn, nên tăng concurrency RabbitMQ hay điều tra downstream trước?
28. Khi SAC queue có 8 standby consumers, có tăng throughput 8 lần không?
29. Một producer publish fanout tới ba queues, queue ingress so với publisher attempts có thể ra sao?
30. Khi queue depth giảm vì TTL/DLX, có nghĩa business success tăng không?
31. Khi muốn drain backlog 500.000 trong 30 phút và ingress 1.200/s, cần useful throughput tối thiểu gần bao nhiêu/s?
32. Nếu downstream DB chỉ đạt 1.300 writes/s, có thể đạt mục tiêu ở câu 31 chỉ bằng prefetch không?
33. Vì sao không xóa PVC/PV khi một quorum queue bị nghẽn?
34. Những dấu hiệu nào phân biệt **consumer vắng** với **consumer vừa crash đang chờ heartbeat detection**?
35. Vì sao phải theo dõi DLQ, outbox và unique business eventId khi xử lý queue tồn đọng?
36. Một alert chỉ nhìn Ready>10.000 có thể bỏ sót sự cố nào?
37. Tại sao `messageId` không nên làm Prometheus label?
38. Khi consumer ACK/s tăng nhưng processed unique events/s không tăng, bạn nên nghi gì?
39. Khi cần xem payload production, tại sao không dùng Management UI `Get messages` vô điều kiện?
40. Như thế nào là một incident backlog đã khôi phục **đúng và an toàn**?

**Gợi ý đáp án ngắn:** (1) chưa giao vs đã giao chưa ACK; (2) A, không có subscriber; (3) queue lưu lỗi/delay có chủ đích; (4) SAC và active flag; (5) không có consumers; (6) không, queue idle cũng 100%; (7) tăng khoảng 300/s; (8) không; (9) ACK ngay khi giao vs ACK sau listener success; (10) handler/DB, prefetch, ACK code/channel; (11) chỉ tăng in-flight, không nhả lock; (12) broker alarms chủ yếu chặn publishing; (13) publishers; (14) `rabbitmqctl list_consumers -p /`; (15) `rabbitmqctl list_channels ...`; (16) `rabbitmq-queues quorum_status`; (17) cần Raft majority/leader; (18) `rabbitmq_detailed_queue_messages_ready` và `rabbitmq_detailed_queue_messages_acked_total`; (19) gauge≠ACK counter; (20) endpoint theo family filters; (21) PRECONDITION_FAILED và channel close; (22) có thể trễ do heartbeat; (23) cùng event được giao lại sau side effect; (24) quorum queues; (25) không, cần long-job design/checkpoint; (26) retry/poison loop; (27) downstream; (28) không; (29) có thể ba queue enqueues cho một publish; (30) không; (31) khoảng 1.478/s; (32) không; (33) nguy cơ mất data/majority; (34) log crash/heartbeat + historical consumer count; (35) đếm failed/pending và business outcomes; (36) Unacked cao, ACK=0; (37) cardinality; (38) duplicate ACK/incorrect settlement, retry/replay hoặc metric mismatch; (39) có thể tác động message/PII; (40) queue drain có xác nhận business success, retry/DLQ/duplicate được kiểm soát và SLO đạt.

## 31. Ghi nhớ

- **Backlog không có một nguyên nhân duy nhất.** Trước hết chia queue depth thành **Ready vs Unacked**, xem **actual consumers, ACK rate, consumer capacity** rồi mới chạm cấu hình.
- **Consumer vắng:** `consumers=0` và Ready tăng → kiểm tra workload, subscription, vhost, queue name, permissions, TLS, startup errors và mục đích queue (DLQ có thể cố ý không có consumer).
- **Consumer chậm:** ACK/s vẫn tăng nhưng **thấp hơn ingress** → xác định CPU/DB/API bottleneck, prefetch, concurrency, queue leader/IO; chỉ scale khi resources có headroom.
- **Consumer bị nghẽn:** Unacked gần prefetch × active consumers và ACK/s gần 0 → xem thread dump, DB locks, ACK errors, timeouts, SAC/priority/network. **Không sửa deadlock bằng prefetch lớn**.
- **Consumer capacity không phải CPU%**: 0% nếu không có consumer, 100% có thể chỉ queue idle.
- **RabbitMQ connection blocked do memory/disk alarm** chủ yếu áp lên publishers. Không đánh đồng với việc consumer không còn credit/ACK.
- **ACK phải đúng channel/delivery tag và sau business commit**; redelivery là bình thường khi connection mất, nên cần stable eventId và idempotency.
- **Quorum queue mất majority hoặc broker node unavailable** không được khôi phục bằng tăng consumers; phải sửa queue/cluster availability an toàn.
- Với Prometheus, dùng per-queue gauges và ACK/redelivery counters đúng metric families; **không suy từ một snapshot hoặc missing metrics**.
- **Không purge queue để “giải quyết sự cố”**. Chỉ đóng incident khi backlog xu hướng giảm, unique business successes tăng, DLQ/retries/duplicates được kiểm soát và SLO đã phục hồi.

## Tài liệu tham khảo

- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer capacity, subscriptions, SAC, priority và timeout.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): ready/unacked message states, queue monitoring và throughput constraints.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): node, connection, channel, queue metrics và HTTP API fields.
- [RabbitMQ — Prometheus/Grafana](https://www.rabbitmq.com/docs/prometheus): `/metrics/detailed`, per-queue metric families, ACK/redelivery counters.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): per-consumer QoS, global prefetch change từ 4.3.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): Unacked, ACK/NACK, channel close, redelivery, publisher semantics.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): publisher blocked states, cluster-wide resource alarms.
- [RabbitMQ — Queues Length Limit](https://www.rabbitmq.com/docs/maxlength): max length, overflow và quan hệ Ready/Unacked.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): DLX, failed messages và retry paths.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): leader/member majority, delivery limit, consumer timeout.
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels): channel churn, prefetch, channel errors.
- [RabbitMQ — rabbitmqctl](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `list_queues`, `list_consumers`, `list_channels`, `list_connections`.
- [RabbitMQ — rabbitmq-diagnostics](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8): status, alarms và quorum critical checks.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): consumers, ACK callbacks, connection recovery.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): data safety, reconnect/redelivery, idempotent processing.
- [Spring AMQP — Message Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener container lifecycle, ACK, missing queues, concurrency.
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html): SMLC vs DMLC và consumer counts.
- [Spring AMQP — Retry and Recovery](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): error handling, retry/DLQ, reconnect.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer/Actuator instrumentation.
