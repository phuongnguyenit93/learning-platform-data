# Consumer bị hủy hoặc phục hồi liên tục sau khi mất mạng

## Mục tiêu bài học

Sau bài này, bạn có thể:

1. Phân biệt **consumer bị broker hủy** (`basic.cancel`), **connection bị cắt**, **channel bị đóng**, **consumer ứng dụng chủ động dừng** và **consumer được đăng ký lại sau recovery**.
2. Chẩn đoán một chu kỳ `connected → consuming → cancelled → reconnecting → consuming` bằng log Java/Spring AMQP, tín hiệu từ broker, queue metadata và network measurements.
3. Xác định các nguyên nhân phổ biến: heartbeat false positive, load balancer idle timeout, DNS/TLS/ACL, queue bị delete/auto-delete/exclusive, sai consumer tag, topology recovery trùng, quorum leader/majority thay đổi, ACK timeout hoặc lỗi channel-level.
4. Dùng **Java Client automatic connection recovery + topology recovery** đúng cách và tránh tự `basicConsume` lần hai khi thư viện đang tự khôi phục.
5. Cấu hình **Spring AMQP listener container** có backoff, giám sát consumer lifecycle, phân biệt queue thiếu với network down, xử lý lỗi mà không tạo reconnect storm.
6. Giữ an toàn dữ liệu khi có unacked deliveries, publisher confirms và redelivery; bảo vệ side effects bằng idempotency và ACK sau DB commit.
7. Viết runbook xử lý theo thứ tự, bài thử có giới hạn, tiêu chí phục hồi theo thời gian và checklist triển khai production.

Đây là bài thuộc chương **Chẩn đoán sự cố** trong module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, hướng tới hệ thống nhắn tin bất đồng bộ qua exchange/queue/binding/routing, Java hoặc Spring AMQP, publisher confirms, consumer acknowledgements, retry/DLX, quorum queue, giới hạn tải, bảo mật và cluster. Chủ đề trực tiếp là **consumer bị hủy hoặc phục hồi liên tục sau khi mất mạng**.

> **Nguyên tắc:** `consumer count` trở lại số cũ **không đủ kết luận đã phục hồi**. Cần xác nhận consumer đang gắn vào **đúng vhost/queue**, nhận message thật, hoàn tất transaction và ACK đúng, không tạo consumer trùng, không làm rơi message đã được broker confirm, và không tái diễn cùng vòng lặp sau vài phút.

## 1. Một vòng lặp phục hồi trông như thế nào?

Giả sử ứng dụng Inventory dùng một consumer AMQP 0-9-1 để nhận `OrderCreated`:

~~~mermaid
sequenceDiagram
    participant C as Java/Spring Consumer
    participant N as LB / Network
    participant B as RabbitMQ
    participant Q as Quorum work queue
    C->>N: TCP + TLS + AMQP connection
    N->>B: Forward connection
    C->>B: basic.consume(queue=orders.work.q)
    B-->>C: basic.consume-ok(tag)
    Q->>C: basic.deliver(eventId=evt-91)
    Note over N: Packet loss / idle timeout
    N--xC: Connection interrupted
    Note over B: Detect missing heartbeat / TCP close
    B->>Q: Return unacked delivery for redelivery
    C->>B: Reconnect / restore channels
    C->>B: Recover topology / basic.consume
    B-->>C: consume-ok (new registration)
    Q->>C: redelivery evt-91
~~~

Khi việc mất kết nối xảy ra lặp lại (ví dụ một proxy đóng idle TCP mỗi 30 giây, trong khi heartbeat timeout là 60 giây), có thể xuất hiện:

- Số connections/channels/consumers dao động tăng–giảm liên tục.
- Nhiều consumer tags mới được cấp, hoặc xuất hiện lỗi tag trùng.
- Redelivery rate tăng do nhiều unacked deliveries bị requeue sau connection close.
- Consumer log luân phiên `shutdown`, `recovery started`, `recovered`, rồi `cancelled`.
- DB có thể đã commit nhưng AMQP ACK chưa đến broker; cùng eventId lại được giao.
- Producer bị blocked/timeout vì dùng chung connection với consumer hoặc cluster disk/memory alarm.

**Không tự kết luận nguyên nhân là mạng** chỉ vì vừa mất kết nối. Trong một chuỗi lỗi, thao tác recovery trùng, queue không còn tồn tại hoặc ACK sai delivery tag cũng có thể **đóng connection/channel lần nữa** sau khi mạng đã trở lại.

### 1.1. Sơ đồ trạng thái cần phân biệt

~~~mermaid
stateDiagram-v2
    [*] --> CONNECTING
    CONNECTING --> CONSUMING: connection + channel + consume-ok
    CONNECTING --> BACKOFF: TCP/TLS/Auth fail
    BACKOFF --> CONNECTING: bounded retry
    CONSUMING --> CANCELED: server basic.cancel
    CONSUMING --> RECOVERING: TCP/heartbeat connection lost
    CONSUMING --> CHANNEL_ERROR: 404/403/406/unknown tag
    CONSUMING --> STOPPED: client basic.cancel / shutdown
    CANCELED --> RECONCILE: inspect queue/consumer ownership
    RECONCILE --> CONSUMING: controlled registration
    RECOVERING --> CONSUMING: library restores consumers
    RECOVERING --> BACKOFF: broker unavailable
    CHANNEL_ERROR --> INVESTIGATE: fix root cause
    STOPPED --> [*]
    INVESTIGATE --> CONNECTING: after safe remediation
~~~

**Mỗi mũi tên đòi hành động khác nhau.** Nếu connection đã khôi phục tự động và consumer được topology recovery đăng ký lại, ứng dụng **không tự đăng ký lại với cùng consumer tag**. Nếu channel bị đóng do `PRECONDITION_FAILED`, connection recovery thường **không** được kích hoạt; phải sửa lỗi declaration/ACK trước.

## 2. Ba loại sự kiện thường bị gọi chung là “consumer bị hủy”

| Sự kiện | Tín hiệu AMQP/Java | Điều xảy ra với connection/channel | Điều xảy ra với unacked deliveries |
| --- | --- | --- | --- |
| **Client chủ động hủy** | `channel.basicCancel(tag)`, broker trả `basic.cancel-ok`; callback `handleCancelOk` | Thường vẫn mở | **Không tự requeue** các delivery đã in-flight chỉ do cancel |
| **Broker chủ động hủy** | `basic.cancel` bất đồng bộ nếu client hỗ trợ `consumer_cancel_notify`; callback `handleCancel` | Có thể vẫn mở | Cancel đơn thuần không nhất thiết requeue in-flight; phụ thuộc lý do/queue state |
| **Connection mất mạng/đóng** | Shutdown signal, socket/heartbeat timeout, recovery listener | Các channels trên connection cũ không còn hợp lệ | Broker thường requeue các delivery unacked khi phát hiện connection đã mất |
| **Channel protocol error** | `ShutdownSignalException` với reply code 403/404/406… | Chỉ channel bị đóng, connection có thể vẫn mở | Unacked trên channel bị trả lại để redelivery |
| **Spring container stop/restart** | Lifecycle/container events | Framework có thể cancel/close channels | Tùy graceful shutdown và thời điểm ACK |

### 2.1. `basic.cancel` không tương đương `basic.nack`

`basic.cancel` hủy **đăng ký consumer**: ngăn broker gửi delivery **mới** cho consumer đó. Những delivery đã in-flight vẫn là trách nhiệm của consumer/channel; cancel không lập tức biến chúng thành ready. Nếu cần trả lại unacked, consumer phải settle bằng ACK/NACK phù hợp hoặc đóng channel/connection theo runbook. Không dùng `basic.cancel` như một lệnh “đưa tất cả message vào queue”.

### 2.2. Consumer Cancel Notification

AMQP 0-9-1 có mở rộng `consumer_cancel_notify`: client quảng bá capability này để broker có thể gửi `basic.cancel` bất đồng bộ khi consumer bị hủy không theo yêu cầu, ví dụ queue bị xóa hoặc không còn available. **RabbitMQ Java Client hiện đại có hỗ trợ theo mặc định**, callback `handleCancel(consumerTag)` dành cho trường hợp broker hủy không mong muốn.

~~~text
Client basic.cancel  → Broker basic.cancel-ok → handleCancelOk
Broker basic.cancel  → Java Consumer.handleCancel
Network failure      → Connection/Channel shutdown → recovery callbacks
~~~

Đừng báo mọi `handleCancel` là “network failure”. Một queue bị xóa bởi automation/TTL hoặc replication leader change cũng có thể gây cancellation. Ngược lại, với một connection chết hoàn toàn, callback cancellation **không nhất thiết được gửi** trước khi socket đóng.

### 2.3. Trường hợp RabbitMQ 4.3: consumer acknowledgement timeout

Theo tài liệu RabbitMQ **4.3**, cơ chế consumer delivery timeout được áp dụng cho **quorum queues**; nếu consumer giữ unacked delivery quá timeout, broker có thể:

- Gửi `basic.cancel` đối với AMQP 0-9-1 client có `consumer_cancel_notify`.
- Hoặc đóng channel với `PRECONDITION_FAILED` khi không có capability này.
- Trả các timed-out deliveries về queue để có thể được giao lại.

**Default timeout thông thường là 30 phút**, không phải timeout kết nối hay TCP heartbeat. Các phiên bản RabbitMQ trước có semantics khác; kiểm tra đúng docs/release đang chạy. Một handler DB bị treo 40 phút có thể tạo **consumer cancellation lặp** dù mạng và TLS đều ổn định.

### 2.4. Consumer tag là định danh đăng ký, không phải event ID

Một consumer tag (ví dụ `inventory-consumer-pod-7#1`) định danh **consumer registration**, không phải một business transaction. Có thể dùng broker-generated tags để tránh xung đột khi reconnect. Nếu cần tự đặt tag để debug, phải bảo đảm unique theo consumer/channel/connection và recovery cycle.

Đừng dùng consumer tag làm idempotency key cho `OrderCreated`. Message phải có `messageId/eventId` ổn định xuyên redelivery và business DB phải có durable deduplication key.

## 3. Ma trận triệu chứng → nguyên nhân có khả năng nhất

| Triệu chứng quan sát | Nguyên nhân cần kiểm tra | Tín hiệu phân biệt |
| --- | --- | --- |
| Reconnect định kỳ mỗi 2–3 giây | Heartbeat quá thấp, network jitter, proxy/NAT timeout | Connection close reason, negotiated heartbeat, idle timeout |
| Kết nối khôi phục rồi ngay lập tức đóng cả connection | Ứng dụng **manual basicConsume** trùng với topology recovery | Consumer tag collision, protocol error, same tag |
| Kết nối còn nhưng consumer biến mất | Broker-initiated cancellation; queue deleted/unavailable | `handleCancel`, queue metadata, broker logs |
| Consumer chỉ hoạt động ngay sau pod start, rồi bị hủy | Queue `auto-delete`/`exclusive` hoặc queue TTL, chính process làm mất queue | Queue properties, owner connection, deletion time |
| 404 `NOT_FOUND` khi passive declare hoặc consume | Queue bị xóa/nhầm vhost/chưa provision | Vhost, exact queue name, IaC timeline |
| 403 `ACCESS_REFUSED` | Sai user/vhost/read/configure permissions | Broker authentication/authorization logs |
| 405 `RESOURCE_LOCKED` | Consumer đọc exclusive queue do connection khác sở hữu | `exclusive` queue flag, connection ownership |
| 406 `PRECONDITION_FAILED` | Queue argument mismatch, duplicate ACK tag, ACK timeout… | Channel close reason và lệnh gây lỗi |
| `ShutdownSignalException` sau TLS change | CA/hostname/SNI hoặc cert hết hạn, firewall/proxy | TLS handshake và Java truststore log |
| Consumer liên tục chuyển giữa nodes sau failover | Quorum leader/member instability, cluster partition | `quorum_status`, elections, cluster alarms |
| Không có exception Java nhưng listener count = 0 | Spring listener container stopped; `missingQueuesFatal`, lifecycle state | Container status, application events, health |
| `AutoRecoverConnectionNotCurrentlyOpenException` trong Spring | Bị trộn recovery của Java Client và Spring | Underlying client autoRecoveryEnabled, `CachingConnectionFactory` |
| Message được giao nhiều lần sau reconnect | Unacked trước kết nối lỗi hoặc ACK lost | `redeliver`, eventId, durable completion row |
| Consumer tạo/đóng connection liên tục dưới load | Connection/channel churn, publisher flow block, resource exhaustion | FD/memory/channel_max, disk alarms |

**Phương pháp:** ghi lại **một vòng đầy đủ**: connection established → consume-ok → lệnh/sự kiện đầu tiên lỗi → callback → recovery. Đừng chỉ grep “reconnecting” rồi đổi heartbeat mà không xác định ai đóng connection, code 403/404/406 hay `basic.cancel`.

## 4. Preflight: thu thập bằng chứng trước khi sửa

### 4.1. CLI chỉ đọc trên RabbitMQ node/cluster

~~~bash
# Chạy với quyền xem trạng thái, trên node đã định danh.
rabbitmq-diagnostics -q ping
rabbitmq-diagnostics -q status
rabbitmq-diagnostics cluster_status
rabbitmq-diagnostics -q check_local_alarms

# Thay /orders bằng vhost thực của service.
rabbitmqctl list_queues -p /orders \
  name type durable auto_delete exclusive \
  messages_ready messages_unacknowledged consumers
rabbitmqctl list_consumers -p /orders
rabbitmqctl list_connections name user vhost peer_host state channels
rabbitmqctl list_channels connection name consumer_count messages_unacknowledged
~~~

Các cột lệnh `list_queues`/`list_channels` có thể thay đổi theo RabbitMQ version; nếu một cột không được hỗ trợ, dùng `rabbitmqctl help <command>` và HTTP API tương ứng **trên cùng phiên bản**, không suy “queue không tồn tại” vì lệnh báo sai option.

Quan sát **cùng timestamp** trên broker và client: số consumers, connection IDs, consumer tags, ready/unacked, queue type và alarms. Nếu queue quorum:

~~~bash
rabbitmq-queues quorum_status -p /orders orders.work.q
~~~

Xem majority, leader/follower và member placement. Một cluster ba nodes không bảo đảm quorum queue có ba members; queue có thể còn majority nhưng mất redundancy hoặc không available vì chỉ còn một trong ba members.

### 4.2. Khi Spring chạy trong Kubernetes

~~~bash
# Chỉ đọc namespace/deployment được phép.
kubectl get pods -n messaging -l app=inventory -o wide
kubectl describe pod -n messaging <pod-name>
kubectl logs -n messaging <pod-name> --since=30m
kubectl get endpoints -n messaging rabbitmq
~~~

Đọc pod restarts/OOMKill, node placement, container readiness/liveness và sự kiện rolling deploy. **Kubernetes Service Endpoints không chứng minh AMQP/TLS/credentials đúng**: consumer phải kết nối từ đúng namespace/network context và sử dụng đúng secret/vhost, sau đó ACK test event.

### 4.3. Nhật ký tối thiểu của một lần mất kết nối

~~~json
{
  "utc": "2026-11-28T08:00:00Z",
  "service": "inventory",
  "connectionName": "inventory-consumer",
  "consumerTag": "inventory-c2",
  "queue": "orders.work.q",
  "vhost": "/orders",
  "event": "consumer_cancelled",
  "reasonClass": "broker_cancel",
  "brokerNode": "rabbit@rmq-b",
  "channelShutdownCode": null,
  "lastBusinessCompletedEventId": "evt-729",
  "redelivered": null
}
~~~

Đây là **mẫu log** chứ không phải cấu trúc RabbitMQ tự xuất đủ các trường. Các timestamps và IDs phải đến từ client/tracing/ledger thật. Không log AMQP URI chứa mật khẩu, toàn body có PII hoặc từng `eventId` làm Prometheus label (cardinality cao).

## 5. Network/heartbeat: mất kết nối thật hay phát hiện nhầm?

### 5.1. Heartbeat timeout không phải heartbeat interval

RabbitMQ AMQP 0-9-1 đàm phán **heartbeat timeout** giữa broker/client, mặc định broker đề xuất **60 giây** nếu không cấu hình khác. Heartbeat frames được gửi xấp xỉ mỗi **nửa timeout**; các frames AMQP bình thường cũng được tính là hoạt động. Khi không thấy đủ hoạt động/frames trong timeout, một phía có thể coi peer đã mất.

~~~mermaid
sequenceDiagram
    participant C as Consumer client
    participant LB as TCP proxy/LB
    participant B as RabbitMQ
    Note over C,B: Negotiated heartbeat timeout = 20 s
    C->>LB: AMQP heartbeat/data ~10 s
    LB->>B: Forward
    B->>LB: AMQP heartbeat/data ~10 s
    LB->>C: Forward
    Note over LB: Packet loss / overloaded node blocks traffic
    Note over C,B: Missed expected activity
    C--xB: Connection considered dead
    C->>B: Recovery attempt after delay
~~~

| Thông số | Định nghĩa | Cạm bẫy |
| --- | --- | --- |
| Broker `heartbeat` | Timeout server đề xuất, đơn vị giây | Không bắt buộc là giá trị cuối cùng nếu client đề xuất khác |
| Java `setRequestedHeartbeat(20)` | Timeout client đề xuất, không phải frame mỗi 20 giây | Client và server **đàm phán**; không luôn dùng client value |
| Heartbeat interval | Thường khoảng timeout/2 | Không cấu hình độc lập bằng `setRequestedHeartbeat` |
| Java `setConnectionTimeout(5000)` | Thời hạn thiết lập TCP connection, mili giây | **Không phải** heartbeat hoặc recovery interval |
| Java `setNetworkRecoveryInterval(10000)` | Delay giữa những lần auto reconnect, mili giây | Không tự sửa firewall/TLS/ACL |
| Proxy idle timeout | Thời gian TCP connection không có traffic bị proxy đóng | Phải lớn hơn khoảng traffic heartbeat thực và có dự phòng |
| TCP keepalive | Chức năng của OS/network stack | Default OS thường quá dài, không thay heartbeat nếu chưa tune |

**RabbitMQ khuyến nghị timeout heartbeat khoảng 5–20 giây cho đa số hệ thống**, và thời gian dưới 5 giây dễ gây false positive khi mạng jitter/GC/flow control. Tuy nhiên đừng thay `heartbeat=20` theo công thức máy móc: đo RTT, packet loss, TLS/proxy idle timeout, broker overload và rủi ro của ứng dụng. Có môi trường chọn 30–60 giây để tránh false positives; việc lựa chọn là **trade-off detection latency ↔ false positives**.

### 5.2. Đàm phán heartbeat có quy tắc riêng khi một bên bằng 0

RabbitMQ Java/.NET/Erlang clients thông thường đàm phán:

~~~text
Client request != 0 && Server proposal != 0:
    effective timeout = min(client, server)

Nếu một phía đề xuất 0:
    effective timeout = max(client, server)

Chỉ khi CẢ HAI phía đều 0 mới thực sự tắt heartbeat.
~~~

Vì vậy đặt `setRequestedHeartbeat(0)` **không chắc tắt heartbeat** nếu server còn đề xuất 60 giây. Không khuyến nghị tắt trên production; nếu thực sự tắt cần TCP keepalive được kiểm chứng theo môi trường.

### 5.3. Dấu hiệu false positive do timeout quá thấp

- Mỗi lần node có GC pause/CPU throttling cao thì log mất heartbeat.
- Connection recover sau vài giây mà không có thay đổi DNS/credential.
- Packet captures/network metrics cho thấy TCP không mất route dài, nhưng broker/client đã đóng socket do timeout.
- Heartbeat timeout 1–3 giây trên một môi trường WAN nhiều jitter.
- Một số clients bị lỗi trong khi nodes khỏe, đặc biệt qua cùng ingress/load balancer.

**Không chỉnh heartbeat trước khi đối chiếu log hai phía:** log broker có “missed heartbeats from client” hay client có “missed heartbeats from server”, hay proxy gửi TCP RST vì idle? Mỗi nguồn chỉ ra một ranh giới khác nhau.

### 5.4. Load balancer, NAT, firewall, Kubernetes

~~~text
Inventory pod
  → Kubernetes Service / egress NAT
  → L4 TCP Load Balancer
  → RabbitMQ node:5671 (AMQPS)
~~~

Trong cấu hình này cần xác nhận:

1. LB là **TCP/TLS passthrough** hoặc terminate/re-encrypt TLS theo thiết kế, không phải HTTP proxy cho AMQP 0-9-1.
2. TCP idle timeout, connection draining và rollout behavior của LB không ngắn hơn khoảng heartbeat/traffic thực tế.
3. DNS resolution, kết nối cũ và TTL thay đổi sau failover; **DNS cập nhật không ép connection đã mở chuyển node**.
4. Kubernetes NetworkPolicy, security groups và firewall cho phép **cả reconnect** chứ không chỉ connections cũ.
5. Kết nối AMQPS xác thực CA, hostname/SNI, certificate expiry; IP hay DNS mới phải khớp hostname verification.
6. Broker node đích có AMQP listener running và không trong trạng thái drained/out-of-service.
7. Connection retry có delay và **jitter ở cấp nhiều pods**, không để 500 consumers đồng thời reconnect mỗi 50 ms.

Không bật `sslSocketFactory` bỏ qua certificate validation hoặc `--insecure` để “fix” reconnect storm. Nếu CA/cert rotation sai, sửa trust chain/hostname; retry vô hạn bằng kết nối insecure biến sự cố availability thành sự cố bảo mật.

### 5.5. Node heartbeat, Erlang `net_ticktime` và client heartbeat khác nhau

| Cơ chế | Đối tượng | Không dùng thay thế cho |
| --- | --- | --- |
| AMQP heartbeat | Consumer connection ↔ RabbitMQ node | Raft membership/cluster inter-node health |
| Erlang distribution `net_ticktime` | Node ↔ node trong cluster | Client TCP idle/heartbeat |
| Quorum Raft consensus | Leader/follower của một quorum queue | TLS/ACL của ứng dụng |
| Kubernetes liveness/readiness | Pod trong cluster | Gửi–nhận business transaction thực |

Một cluster partition có thể khiến quorum queue mất majority/leader và consumer bị cancel dù client TCP vẫn mở. Trái lại, một ingress LB lỗi có thể làm consumer disconnect trong khi Raft members hoàn toàn khỏe. **Đừng sửa `net_ticktime` để giải quyết một LB idle timeout của Java Client.**

## 6. Queue lifecycle: tại sao queue biến mất sau reconnect?

### 6.1. Durable, exclusive, auto-delete và `x-expires`

| Thuộc tính | Đời sống của queue | Ảnh hưởng khi consumer reconnect |
| --- | --- | --- |
| `durable=true` | Queue definition tồn tại qua broker restart theo semantics queue type | Không tự đồng nghĩa replicated/highly available |
| `exclusive=true` | Queue thuộc sở hữu **connection khai báo**; connection đóng thì queue bị xóa | Reconnect là connection mới, queue cũ có thể mất |
| `auto-delete=true` | Queue bị xóa sau khi **consumer cuối** từng đăng ký không còn | Consumer cancel/network close có thể làm queue biến mất |
| `x-expires` / queue TTL | Queue không được dùng một thời gian có thể bị xóa | Sau thời gian offline, queue không còn để recover |
| `x-queue-type=quorum` | Replicated Raft work queue, durable, không dùng exclusive/auto-delete | Cần majority và members healthy |
| Server-named queue | Broker phát tên mới khi declare rỗng | Không hardcode tên cũ sau connection mới |

**Lưu ý:** `auto-delete` là hành vi xóa queue khi consumer cuối biến mất, **không** tương đương message TTL `x-message-ttl`. `x-expires` xóa **queue** khi không sử dụng đủ lâu; message TTL chủ yếu xử lý **messages**, không trực tiếp hủy consumer vì queue hết hạn sử dụng.

### 6.2. Anti-pattern: exclusive queue với tên cố định

~~~java
// ANTI-PATTERN cho ứng dụng có nhiều pods và reconnect:
channel.queueDeclare(
    "order.reply.shared", false, true, true, null);
~~~

Pod A tạo exclusive queue, pod B không thể dùng nó trên connection khác (thường `RESOURCE_LOCKED`). Khi A mất connection, broker xóa queue; một pod khác có thể khai báo cùng tên đúng thời điểm owner cũ chưa được cleanup, dẫn tới **404/405/406 và recovery storm**.

**Thiết kế đúng tùy nhu cầu:**

- **Work queue** cho nghiệp vụ nhiều consumers: durable, non-exclusive, non-auto-delete; quorum nếu cần replicated HA.
- **Reply queue tạm** dành riêng một connection: exclusive, auto-delete, **server-named**, không chia sẻ tên cố định giữa pods.
- **Direct Reply-to** hoặc cơ chế RPC phù hợp: cân nhắc khi không muốn tạo queues tạm; có trade-offs độ bền/reply loss cần chấp nhận.

### 6.3. Server-named queue và topology recovery

~~~java
// Dành riêng cho reply/test tạm: broker trả tên sinh tự động.
String replyQueue = channel.queueDeclare(
    "", false, true, true, null).getQueue();

// Dùng tên ĐÃ ĐƯỢC TRẢ VỀ trên connection hiện tại.
channel.basicConsume(replyQueue, true, replyConsumer);
~~~

Java Client tự khôi phục topology có logic riêng để xử lý server-named queues/renaming khi reconnect, nhưng chỉ với **entities được client theo dõi trong topology cache** và các giới hạn tài liệu đã nêu. Không lưu `replyQueue` vào config database rồi tái sử dụng trên mọi connection; queue cũ có thể đã bị xóa và tên mới khác.

Nếu application cần **request/reply bền vững qua consumer pod restart**, exclusive/auto-delete reply queue chưa chắc phù hợp. Thiết kế durable response store, correlationId, timeout/unknown outcome và reconnect semantics rõ thay vì chỉ cố giữ queue ephemeral qua mọi failure.

### 6.4. Broker cancel vì queue bị delete có thể xảy ra dù mạng ổn

Ví dụ một operator/IaC xóa `orders.work.q` trong khi consumer đang chạy:

~~~mermaid
sequenceDiagram
    participant O as Provisioner/Operator
    participant B as RabbitMQ
    participant C as Java consumer
    O->>B: queue.delete(orders.work.q)
    B-->>C: basic.cancel (consumer_cancel_notify)
    Note over C: Connection may remain OPEN
    C->>B: queue.declare-passive?
    B-->>C: 404 NOT_FOUND, channel closes
~~~

**Sai lầm thường gặp:** callback `handleCancel` cứ gọi `basicConsume` cùng queue tên cũ → 404 liên tục, channel bị đóng; một scheduler khác gọi lại → vòng lặp. Cách xử lý đúng là:

1. Đánh dấu listener **DEGRADED**/không ready theo policy.
2. Kiểm tra queue/vhost/policy và provisioning owner, ghi audit ai xóa.
3. Với queue business, **không tự tạo lại** kiểu classic/quorum/arguments ngẫu nhiên.
4. Provision queue **qua IaC/RabbitAdmin/provisioner có quyền** và verify binding/type/membership.
5. Chỉ khi topology ổn, đăng ký consumer đúng **một lần** và test event ID.

Với `auto-delete` queue chỉ dành cho reply, policy có thể cho phép client recovery tự declare/re-subscribe; nhưng phải hiểu **outstanding replies trên queue cũ có thể không còn**. Đừng tuyên bố data safety cho RPC reply chỉ vì callback đã được gọi lại.

## 7. Java Client tự khôi phục những gì, và không khôi phục những gì?

RabbitMQ Java Client 4.0+ bật **automatic connection recovery** và **topology recovery** theo mặc định; ví dụ Java Client 5.x vẫn có các cơ chế này. Một recovery connection do lỗi I/O/socket/heartbeat thường gồm:

1. Thiết lập TCP/TLS/AMQP connection mới.
2. Khôi phục listeners ở cấp connection.
3. Mở lại channels, khôi phục channel listeners.
4. Khôi phục `basic.qos`/prefetch, publisher confirm/transaction settings đã được theo dõi.
5. Nếu topology recovery bật, khai báo lại exchanges/queues/bindings đã cache và **đăng ký lại consumers**.

~~~mermaid
flowchart LR
    A["Connection lost"] --> B["Network recovery delay"]
    B --> C{"Reconnect OK?"}
    C -->|No| B
    C -->|Yes| D["Restore channels + QoS"]
    D --> E["Topology recovery"]
    E --> F["Recover consumers"]
    F --> G["Observe consume-ok / event IDs"]
~~~

### 7.1. Sự cố nào không tự được recovery?

| Tình huống | Java Client recovery tự xử lý? | Lưu ý |
| --- | --- | --- |
| Unexpected socket close/heartbeat missed **sau khi đã connect** | **Có**, khi auto recovery bật | Delay mặc định khoảng 5 s |
| **Initial connection** thất bại tại `newConnection` | **Không** | App/bootstrap cần retry/backoff có kiểm soát |
| Channel bị đóng do `404 NOT_FOUND`/`406 PRECONDITION_FAILED` | **Không tự khôi phục channel do lỗi protocol này** | Điều tra topology/API error |
| Application gọi `connection.close()` hoặc `channel.close()` | Không tự phục hồi do deliberate close | Không đóng nhầm resource đang được cache cho recovery |
| Broker chủ động `basic.cancel` nhưng connection vẫn mở | Không đồng nghĩa connection recovery đã bắt đầu | Điều tra queue/lifecycle và chủ động reconcile theo owner |
| Publish khi connection down/recovering | **Không được Java Client buffer/replay tự động** | Publisher confirms + durable outbox/retry cùng eventId |

**Cảnh báo trọng yếu:** auto connection recovery **không** làm AMQP 0-9-1 publish trở thành durable outbox. `basicPublish` có thể fail hoặc outcome unknown giữa sự cố; producer phải lưu event trước khi publish, xử lý confirms/returns và idempotent retry.

### 7.2. Double recovery có thể tạo vô hạn

~~~text
Connection lost
  Java Client reconnect + restores basic.consume(tag="inventory-1")
  Application recovery listener ALSO calls basicConsume(tag="inventory-1")
  Broker sees conflicting tag on recovering connection
  Connection-level protocol error
  Java Client reconnects
  Application again calls basicConsume(...)
  ... repeats
~~~

Tài liệu Java Client cảnh báo trực tiếp: khi **topology recovery đang bật, không tự khôi phục consumer lần thứ hai**. Manual recovery chỉ nên dùng khi đã **tắt topology recovery** hoặc có lý do xác định rằng recovery tự động đã thất bại, và phải có cơ chế đăng ký độc quyền/chặn trùng.

### 7.3. Chọn đúng một chủ sở hữu phục hồi

| Kiến trúc | Ai sở hữu reconnect/consumer recovery? | Không làm |
| --- | --- | --- |
| Java Client AMQP 0-9-1 thuần | **Java Client** auto connection/topology recovery | Không thêm timer `basicConsume` trùng |
| Java Client, custom lifecycle có kiểm soát | **Ứng dụng** (tắt topology recovery nếu tự re-subscribe) | Không mở hai cơ chế chạy song song |
| Spring AMQP | **Spring ConnectionFactory/listener container/RabbitAdmin** | Không ép underlying Java auto recovery riêng |
| Kubernetes Deployment/Operator | Kubernetes quản pod/process | Không coi pod restart là giải pháp cho queue 404 hoặc ACL 403 |

Các loại ownership này có thể cùng tồn tại ở các tầng khác nhau (Kubernetes quản pod, Spring quản AMQP), nhưng **không để hai tác nhân cùng sở hữu một consumer registration trên một connection**.

## 8. Java Client: consumer tự khôi phục, log đúng callback

Ví dụ dưới đây dành cho **Java 17, RabbitMQ Java Client 5.x, AMQP 0-9-1**. Trong lab, provisioning step đã tạo:

~~~text
Vhost         /orders-lab
Queue         orders.work.q (durable, non-exclusive, non-auto-delete)
Exchange      orders.work.x (direct)
Routing key   orders.work
Consumer role read trên orders.work.q
Publisher role write trên orders.work.x
Message ID    ổn định qua retry/recovery
~~~

Chương trình **không tự khai báo queue/đổi queue type** với quyền consumer. Nó đăng ký **đúng một consumer**, cho Java Client auto recover; khi broker chủ động cancel sẽ ghi log và yêu cầu operator/health supervisor reconcile thay vì gọi `basicConsume` tức thì.

### 8.1. Maven dependency

~~~xml
<dependencies>
  <dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.28.0</version>
  </dependency>
  <dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <version>42.7.7</version>
  </dependency>
</dependencies>
~~~

Version ở đây là **minh họa build**; trong dự án thật chọn version được BOM/đội bảo mật cho phép. Không suy đây là bản mới nhất. Nếu dùng Spring Boot, để Boot BOM quản lý các dependencies có sẵn thay vì copy `amqp-client` version khác vào Spring classpath.

### 8.2. Schema PostgreSQL cho business completion/idempotency

~~~sql
-- Migration đã provision trước; không CREATE TABLE từ consumer runtime.
CREATE TABLE consumer_inbox (
    event_id VARCHAR(128) PRIMARY KEY,
    sha256 VARCHAR(64) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE orders_applied (
    event_id VARCHAR(128) PRIMARY KEY
        REFERENCES consumer_inbox(event_id),
    outcome VARCHAR(32) NOT NULL,
    committed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

Đây là **business effect synthetic** an toàn để kiểm thử, không thay logic tồn kho/thanh toán production. Hai INSERT phải nằm **trong cùng transaction**; khi duplicate eventId được nhận, không ghi effect lần hai. Nếu có side effect ngoài DB (email/payment), cần provider idempotency key hoặc outbox transaction pattern.

### 8.3. `RecoveringOrdersConsumer.java`

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DefaultConsumer;
import com.rabbitmq.client.Envelope;
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Recoverable;
import com.rabbitmq.client.RecoveryListener;
import com.rabbitmq.client.ShutdownSignalException;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.time.Instant;
import java.util.HexFormat;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicBoolean;

public final class RecoveringOrdersConsumer {
    private static final String QUEUE = "orders.work.q";

    static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                "Missing environment variable " + name);
        }
        return value;
    }

    static String sha256(byte[] bytes) throws Exception {
        return HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(bytes));
    }

    static void applyOnceInDatabase(
            String eventId, byte[] body) throws Exception {
        // Synthetic DB effect, không chạy thanh toán hoặc tồn kho thật.
        String hash = sha256(body);

        try (var db = DriverManager.getConnection(
                required("JDBC_URL"),
                required("JDBC_USER"),
                required("JDBC_PASSWORD"))) {
            db.setAutoCommit(false);
            try {
                int inserted;
                try (PreparedStatement statement =
                         db.prepareStatement("""
                             INSERT INTO consumer_inbox(event_id, sha256)
                             VALUES (?, ?)
                             ON CONFLICT (event_id) DO NOTHING
                             """)) {
                    statement.setString(1, eventId);
                    statement.setString(2, hash);
                    inserted = statement.executeUpdate();
                }

                if (inserted == 1) {
                    try (PreparedStatement statement =
                             db.prepareStatement("""
                                 INSERT INTO orders_applied(event_id, outcome)
                                 VALUES (?, 'APPLIED')
                                 """)) {
                        statement.setString(1, eventId);
                        statement.executeUpdate();
                    }
                } else {
                    // Đồng nhất eventId nhưng body khác là lỗi hợp đồng.
                    String priorHash;
                    try (PreparedStatement statement =
                             db.prepareStatement("""
                                 SELECT sha256 FROM consumer_inbox
                                 WHERE event_id = ?
                                 """)) {
                        statement.setString(1, eventId);
                        try (var rows = statement.executeQuery()) {
                            if (!rows.next()) {
                                throw new IllegalStateException(
                                    "Missing dedup row");
                            }
                            priorHash = rows.getString(1);
                        }
                    }
                    if (!hash.equals(priorHash)) {
                        throw new IllegalArgumentException(
                            "Same eventId with different body");
                    }
                }
                db.commit(); // ACK được gửi SAU return.
            } catch (Exception ex) {
                db.rollback();
                throw ex;
            }
        }
    }

    static String reason(ShutdownSignalException cause) {
        return cause == null ? "unknown"
            : cause.getMessage();
    }

    public static void main(String[] args) throws Exception {
        String uri = required("RMQ_CONSUMER_AMQP_URI");
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);
        factory.setConnectionTimeout(5_000);
        factory.setRequestedHeartbeat(20);
        factory.setNetworkRecoveryInterval(10_000);

        // MỘT cơ chế: Java Client tự recover connection + consumers.
        factory.setAutomaticRecoveryEnabled(true);
        factory.setTopologyRecoveryEnabled(true);
        if (uri.startsWith("amqps://")) {
            factory.enableHostnameVerification();
            // JVM truststore/CA phải được cấu hình an toàn.
        }

        AtomicBoolean consumerRegistered =
            new AtomicBoolean(false);
        CountDownLatch stop = new CountDownLatch(1);
        Runtime.getRuntime().addShutdownHook(
            new Thread(stop::countDown));

        // Initial newConnection failure KHÔNG được auto recovery;
        // bootstrap/orchestrator cần retry có backoff.
        try (Connection connection =
                 factory.newConnection("inventory-consumer-lab");
             Channel channel = connection.createChannel()) {

            connection.addShutdownListener(cause ->
                System.err.printf("%s connection-shutdown %s%n",
                    Instant.now(), reason(cause)));

            channel.addShutdownListener(cause -> {
                consumerRegistered.set(false);
                System.err.printf("%s channel-shutdown %s%n",
                    Instant.now(), reason(cause));
            });

            if (connection instanceof Recoverable recoverable) {
                recoverable.addRecoveryListener(new RecoveryListener() {
                    @Override
                    public void handleRecoveryStarted(
                            Recoverable source) {
                        consumerRegistered.set(false);
                        System.err.println(
                            "RECOVERY_STARTED");
                    }

                    @Override
                    public void handleRecovery(
                            Recoverable source) {
                        // Topology recovery sẽ tự restore basic.consume.
                        // TUYỆT ĐỐI không gọi channel.basicConsume ở đây.
                        System.err.println(
                            "CONNECTION_RECOVERED");
                    }
                });
            }

            channel.basicQos(20);

            DefaultConsumer consumer = new DefaultConsumer(channel) {
                @Override
                public void handleConsumeOk(String tag) {
                    consumerRegistered.set(true);
                    System.out.println(
                        "CONSUME_OK tag=" + tag);
                }

                @Override
                public void handleCancel(String tag)
                        throws IOException {
                    consumerRegistered.set(false);
                    System.err.println(
                        "BROKER_CANCEL tag=" + tag
                        + " -> investigate queue/timeout/leader");
                    // Không tự basicConsume lại:
                    // cần xác định queue có tồn tại/healthy không.
                }

                @Override
                public void handleCancelOk(String tag) {
                    consumerRegistered.set(false);
                    System.out.println(
                        "CLIENT_CANCEL_OK tag=" + tag);
                }

                @Override
                public void handleShutdownSignal(
                        String tag,
                        ShutdownSignalException cause) {
                    consumerRegistered.set(false);
                    System.err.println(
                        "CONSUMER_SHUTDOWN tag=" + tag
                        + " reason=" + reason(cause));
                }

                @Override
                public void handleDelivery(
                        String tag,
                        Envelope envelope,
                        AMQP.BasicProperties props,
                        byte[] body) throws IOException {
                    long deliveryTag = envelope.getDeliveryTag();
                    String eventId = props.getMessageId();

                    if (eventId == null || eventId.isBlank()) {
                        // CHỈ khi DLX/parking đã được verify.
                        getChannel().basicReject(deliveryTag, false);
                        return;
                    }
                    try {
                        applyOnceInDatabase(eventId, body);
                    } catch (SQLException sqlEx) {
                        // Không hot requeue. Quarantine/DLX path cần
                        // được provision, verify trên đúng queue.
                        System.err.println(
                            "DB_ERROR eventId=" + eventId);
                        getChannel().basicReject(deliveryTag, false);
                        return;
                    } catch (Exception ex) {
                        // Không ACK sai khi outcome chưa xác định.
                        System.err.println(
                            "PROCESSING_ERROR eventId=" + eventId
                            + " class=" + ex.getClass().getSimpleName());
                        getChannel().basicReject(deliveryTag, false);
                        return;
                    }
                    // Tách ACK RA NGOÀI catch processing:
                    // nếu ACK mất do network, đừng reject lại delivery
                    // vừa được DB commit; lần sau dedup theo eventId.
                    getChannel().basicAck(deliveryTag, false);
                    System.out.println(
                        "BUSINESS_COMMITTED eventId=" + eventId
                        + " redeliver=" + envelope.isRedeliver());
                }
            };

            // CHỈ đăng ký lần đầu; không re-subscribe trong callbacks.
            channel.basicConsume(QUEUE, false, consumer);

            while (stop.getCount() != 0) {
                // Demo health observation: 1 lần/5 s.
                if (!consumerRegistered.get()) {
                    System.err.println(
                        "CONSUMER_NOT_READY - inspect broker/client");
                }
                stop.await(5, java.util.concurrent.TimeUnit.SECONDS);
            }
        }
    }
}
~~~

### 8.4. Những điều ví dụ đã làm và chưa làm

**Đã có:**

- Đúng **một** `basicConsume` ở lần khởi tạo; Java Client tự restore sau network recovery.
- Log phân biệt `handleConsumeOk`, broker `handleCancel`, client `handleCancelOk`, consumer shutdown và connection recovery.
- Heartbeat đề xuất 20 s, reconnect interval 10 s và connection timeout 5 s, tất cả là **giá trị lab cần đo lại**.
- Manual ACK **sau DB commit**; durable inbox/unique eventId ngăn tạo thêm synthetic business effect nếu redelivery.
- Broker cancel làm health degraded, **không** được đáp ứng bằng blind re-registration.

**Còn phải hoàn thiện cho production:**

- Trình quản lý readiness (không chỉ println) và alert nếu consumer bị cancel mà connection vẫn open; callback `handleCancel` sẽ không tự khắc phục nếu queue đã mất.
- DLX/parking phải được verify qua IaC và **quy trình replay**. Đoạn code dùng reject không requeue cho lỗi DB để **giữ consumer khỏi vòng nóng**, nhưng nếu không có DLX sẽ làm mất message — **không chạy trước khi provision DLX**.
- Lỗi không chắc commit/rollback nên được đưa vào recovery **đã đối soát**; cần retry transient có delay, không chuyển mọi SQL error vào một DLQ mà không có owner.
- Với Spring AMQP, **không dùng** cách cấu hình Java Client trực tiếp này song song với Spring listener container; Spring sở hữu connection/recovery riêng.
- Một consumer có thể bị hủy do external queue deletion sau khi connection vẫn đang open; ứng dụng cần cơ chế **controlled topology reconciliation** tách khỏi connection recovery, không gọi lại ngay trong callback.
- Không coi dòng log `BUSINESS_COMMITTED` đủ chứng minh DB state lâu dài; trong sự cố thật, query ledger theo eventId và đối soát producer-confirmed IDs.

### 8.5. Phát hiện callback sequence thay vì đếm mỗi exception

~~~text
Trường hợp A: mất mạng thực, auto recovery tốt
  connection-shutdown
  RECOVERY_STARTED
  CONNECTION_RECOVERED
  CONSUME_OK (topology recovery)
  deliveries resume

Trường hợp B: queue bị xóa, connection còn
  BROKER_CANCEL
  CONSUMER_NOT_READY
  (không có RECOVERY_STARTED)
  → provision topology và đăng ký lại có điều phối

Trường hợp C: duplicate recovery implementation
  RECOVERY_STARTED
  CONNECTION_RECOVERED / CONSUME_OK
  application tự basicConsume cùng tag
  connection/channel protocol error
  RECOVERY_STARTED ...
~~~

Thứ tự callbacks và timestamps có thể khác nhau tùy thread/lỗi, nhất là channel callbacks khi network mất hoàn toàn. Vì vậy chuỗi trên là **mẫu phân loại**, không phải invariant tuyệt đối về thứ tự log. Quyết định dựa vào **reply code**, consumer registration state và việc broker đã nhận consume request hay chưa.

## 9. Chặn recovery storm: delay, jitter và rate budget

### 9.1. Auto-recovery interval vs initial connection retry

Java Client `setNetworkRecoveryInterval(10_000)` áp dụng **sau khi connection đã được thiết lập rồi bị mất**, không tự giải quyết `newConnection` đầu tiên thất bại. Khi deploy 200 pods cùng lúc:

~~~text
Wrong:
  while(true) {
    try { newConnection(); } catch(...) {}
  }
  → TCP SYN / TLS handshake storm khi broker đang outage

Better:
  bounded bootstrap retries với exponential backoff + jitter
  → alert nếu deadline vượt
  → process liveness/readiness thể hiện unavailable
~~~

Mô hình backoff cho bootstrap/reconciliation:

\[
d_n = \min(d_{\max}, d_0 2^{n-1}) \times U(0.8,\;1.2)
\]

Trong đó `U(a,b)` là jitter nhân ngẫu nhiên. Ví dụ `d0=2s`, `dmax=30s`, tổng deadline `120s` cho startup; nếu vượt, báo lỗi có nguyên nhân và để orchestrator thực hiện restart policy đã cấu hình. **Không** đặt 0 ms giữa các attempts.

### 9.2. Không để health probe tạo restart loop

Đừng viết một Kubernetes `livenessProbe` “consumer count phải luôn >0 ngay lúc này” rồi restart pod mỗi vài giây khi RabbitMQ đang failover:

1. Một connection có thể cần thời gian heartbeat detection + reconnect + topology recovery.
2. Liveness fail liên tục gây pod restart → thêm connections mới và tăng redelivery.
3. Khi nhiều pods cùng restart, retry storm làm broker đang khôi phục chịu tải cao hơn.

Thiết kế:

- **Liveness**: app process không deadlock và event loop còn sống.
- **Readiness**: đã connect + consumer registered + queue được phục vụ theo đường đã kiểm chứng, có grace period/hysteresis.
- **Startup probe**: đủ thời gian khởi động/truy cập broker sau rolling deployment.
- **SLO alert**: thiếu consumers/ACK rate nhiều phút mới tự động escalate, không dùng một scrape lẻ.

Tăng grace period hợp lý **không** được dùng để che việc consumer đã bị broker cancel vĩnh viễn. Nếu `BROKER_CANCEL` không được reconcile trong deadline, readiness phải chuyển đỏ và báo on-call.

### 9.3. Shared publisher/consumer connection có thể làm deadlock

RabbitMQ có resource alarms/flow control khi disk/memory thấp. Nếu producer và consumer dùng **cùng TCP connection**, flow control ảnh hưởng cả thao tác consumer ACK, khiến queue không giảm và broker không thể giải phóng resource.

Với lưu lượng quan trọng, cân nhắc **connection riêng cho producer và consumer** để tránh publisher flow block gián tiếp ngăn consumer ACK. Trong Spring AMQP, dùng `CachingConnectionFactory` với publisher connection/factory riêng theo hướng dẫn, và theo dõi `ConnectionBlockedEvent`/`ConnectionUnblockedEvent`.

Đừng chẩn đoán nhầm resource alarm thành lỗi networking rồi giảm heartbeat. Đo disk free, memory alarms, `connection.blocked` và confirm latency cùng khoảng thời gian.

## 10. Spring AMQP: một chủ sở hữu connection và listener recovery

Spring AMQP dùng `CachingConnectionFactory`, `SimpleMessageListenerContainer` hoặc `DirectMessageListenerContainer` để quản lý connections/channels/consumers. **Spring đã có logic tự phục hồi** khi broker mất kết nối; Spring cũng có `RabbitAdmin` để khai báo lại infrastructure beans phù hợp.

**Quan trọng:** Mặc dù underlying RabbitMQ Java Client mặc định bật auto recovery, **Spring AMQP chủ động tắt tính năng đó** cho client connection factory do Spring tạo; không tự bật lại và trộn hai recovery mechanisms. Tài liệu Spring nêu rõ double recovery có thể tạo `AutoRecoverConnectionNotCurrentlyOpenException` và khiến việc tái kết nối kém ổn định.

### 10.1. Cấu hình Boot tối thiểu

~~~yaml
spring:
  rabbitmq:
    # Host/port/vhost/user/password/TLS do environment + secret cung cấp.
    requested-heartbeat: 20s
    connection-timeout: 5s
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 4
        prefetch: 50
        missing-queues-fatal: true
~~~

Các giá trị là **điểm khởi đầu của lab**, không phải tuning áp dụng cho mọi network. Nếu dự án sử dụng custom `SimpleRabbitListenerContainerFactory` hoặc `DirectRabbitListenerContainerFactory`, cần đọc **effective factory/container configuration**, vì file `application.yml` chưa chắc điều khiển listener custom.

Spring `acknowledge-mode: auto` nghĩa là **container ACK sau khi listener return thành công**, không phải AMQP `autoAck=true`. Khi đã commit DB nhưng connection mất trước ACK, message có thể redeliver; vẫn cần durable idempotency.

### 10.2. `missingQueuesFatal=true` hay `false`?

| Giá trị | Khi queue cấu hình không còn tồn tại | Khi nên dùng |
| --- | --- | --- |
| `true` (thường là mặc định SMLC) | Startup/recovery có thể xem missing queues là lỗi fatal, dừng container | Business durable work queue phải được provision trước, lỗi topology cần báo đỏ |
| `false` | Container có thể retry passive declare sau backoff, tiếp tục tìm queue | Broker/topology được provision bất đồng bộ hoặc temporary/auto-delete queue có cơ chế tạo lại |

**Cạm bẫy:** đặt `missingQueuesFatal=false` trên một queue business bị xóa vĩnh viễn **không sửa queue**. Ứng dụng có thể sống mãi và log “recovering consumers” không ngừng. Phải có readiness/alert và owner của topology; khi queue được IaC/provisioner tạo lại đúng type/bindings, container mới có thể đăng ký thành công.

Trong Spring, những thuộc tính khác tác động đến chẩn đoán gồm:

| Container property | Vai trò |
| --- | --- |
| `declarationRetries` | Số lần thử lại passive queue declaration |
| `failedDeclarationRetryInterval` | Khoảng chờ giữa các lần khai báo bị lỗi |
| `retryDeclarationInterval` | Khi chỉ **một phần** queues thiếu, chu kỳ thử lại khai báo những queues đó |
| `recoveryInterval` | Khoảng cố định thử restart consumer nếu lỗi non-fatal |
| `recoveryBackOff` | `BackOff` thay thế `recoveryInterval`; hai cấu hình loại trừ nhau |
| `mismatchedQueuesFatal` | Kiểm tra mismatch queue arguments/type theo cấu hình container |
| `possibleAuthenticationFailureFatal` | Xử lý nghiêm hay retry một số lỗi authentication khi startup |
| `autoDeclare`/`rabbitAdmin` | Framework có thể tái khai báo infrastructure khi được phép |

Đừng đặt `possibleAuthenticationFailureFatal=false` chỉ để “cứ thử cho đến khi đăng nhập được” nếu credentials đã hết hạn hoặc sai quyền; sẽ tạo auth storm và che security regression.

### 10.3. SMLC factory có backoff và ownership rõ ràng

~~~java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.util.backoff.FixedBackOff;

@Configuration(proxyBeanMethods = false)
public class ResilientOrdersListenerConfiguration {
    @Bean("ordersListenerFactory")
    public SimpleRabbitListenerContainerFactory ordersListenerFactory(
            ConnectionFactory connectionFactory) {
        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        factory.setPrefetchCount(50);

        // Chỉ dùng cho queue được provision trước và cần tồn tại.
        factory.setContainerCustomizer(container -> {
            container.setMissingQueuesFatal(true);
            container.setMismatchedQueuesFatal(true);
            container.setDeclarationRetries(3);
            container.setFailedDeclarationRetryInterval(5_000);

            // Non-fatal reconnection: 5s, retry có giới hạn trong lab.
            // Production có thể chọn unlimited với alert/circuit breaker.
            container.setRecoveryBackOff(
                new FixedBackOff(5_000L, 24L));
        });
        return factory;
    }
}
~~~

**Ý nghĩa:** đối với một lỗi non-fatal, container thử restart consumers theo `FixedBackOff(5000,24)`; nếu vượt budget, cần supervisor và alert thay vì tạo infinite loop âm thầm. **Bản chất lỗi fatal** (ví dụ missing queue khi `missingQueuesFatal=true`) có thể dừng container sớm hơn, không được backoff chữa.

Các class và method được minh họa theo Spring AMQP có `setContainerCustomizer`, `setRecoveryBackOff` và `setMismatchedQueuesFatal`; trong dự án sử dụng version khác, kiểm tra API/thuộc tính phù hợp trước khi dùng, không chọn tên flag gần giống và giả định semantics giống nhau.

Nếu chọn `DirectRabbitListenerContainerFactory`, cơ chế recovery/monitoring khác SMLC (ví dụ `monitorInterval`); đừng đem đúng các thuộc tính riêng SMLC gắn vào DMLC rồi cho rằng chạy như nhau.

### 10.4. Listener thực tế: commit rồi container ACK

~~~java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public final class InventoryOrdersListener {
    private final InventoryWorkService service;

    public InventoryOrdersListener(InventoryWorkService service) {
        this.service = service;
    }

    @RabbitListener(
        queues = "orders.work.q",
        containerFactory = "ordersListenerFactory",
        id = "inventoryOrdersListener")
    public void onEvent(Message message) {
        String eventId =
            message.getMessageProperties().getMessageId();
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException(
                "Cannot process event without eventId");
        }

        // Transaction qua Spring bean khác, commit trước khi return.
        service.applyOnce(eventId, message.getBody());
        // Spring AUTO ACK được gửi sau listener success.
    }
}
~~~

~~~java
public interface InventoryWorkService {
    /**
     * @Transactional ở implementation, trong MỘT transaction:
     * 1. Claim unique eventId bằng constraint durable;
     * 2. Nếu chưa có: apply business effect;
     * 3. Commit trước khi method return;
     * 4. Nếu đã có: không apply effect lần hai.
     */
    void applyOnce(String eventId, byte[] payload);
}
~~~

**Lỗi phổ biến sau reconnect:** listener return ngay sau khi `executor.submit(...)` tạo async task. Spring AUTO ACK **trước khi task DB commit**, và nếu pod crash, message có thể mất khỏi queue dù nghiệp vụ chưa làm. Nếu bắt buộc async processing, thiết kế manual ACK với lifecycle/channel ownership, timeout, outbox/inbox và idempotency, không chỉ thay `@Async`.

### 10.5. Quan sát Spring consumer lifecycle events

Spring publish events như:

- `ListenerContainerConsumerFailedEvent`: reason, throwable, fatal; phân biệt failed startup và non-fatal recovery.
- `AsyncConsumerStartedEvent`, `AsyncConsumerRestartedEvent`, `AsyncConsumerStoppedEvent`: container consumer start/restart/stop (một số event chỉ SMLC).
- `ConsumeOkEvent`: broker chấp nhận consumer registration, có queue name và consumer tag.
- `MissingQueueEvent`: listener không tìm thấy queue đang cấu hình.
- `ConnectionBlockedEvent`/`ConnectionUnblockedEvent`: broker có flow control/resource alarm.

Ví dụ telemetry cho event failure:

~~~java
import org.springframework.amqp.rabbit.listener.ListenerContainerConsumerFailedEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public final class RabbitConsumerLifecycleEvents {
    @EventListener
    public void consumerFailed(
            ListenerContainerConsumerFailedEvent event) {
        System.err.printf(
            "consumer_failed fatal=%s reason=%s error=%s%n",
            event.isFatal(),
            event.getReason(),
            event.getThrowable() == null ? "none"
                : event.getThrowable()
                    .getClass().getSimpleName());
        // Production: counter có labels ít cardinality;
        // alert và readiness state theo chính sách.
    }
}
~~~

**Không tạo listener event để gọi `container.start()` vô hạn trong chính callback**. Container đã có recovery path. Trường hợp fatal yêu cầu sửa cấu hình/queue/ACL; restart ngay trong vòng lặp callback có thể gây CPU/log storm, đồng thời làm khó phân loại nguyên nhân đầu tiên.

### 10.6. Spring + queue được broker đặt tên (temporary)

Đối với queue server-named/`AnonymousQueue`, Spring `RabbitAdmin` có thể tạo lại queue với **actualName mới** sau connection reset; listener container cần được cấu hình với **Queue object** (ví dụ `container.setQueues(queue)`), không chỉ một chuỗi tên cũ từ lần declare trước. Với broker-named queue:

~~~java
@Bean
public org.springframework.amqp.core.Queue tempReplyQueue() {
    return new org.springframework.amqp.core.Queue(
        "", false, true, true);
}
~~~

Và trong custom container, dùng `setQueues(tempReplyQueue)` cùng `missingQueuesFatal(false)` nếu đây là temporary queue đúng mô hình. **Không gắn cấu hình này cho durable business queue**, vì queue tự xóa khi last consumer mất không bảo vệ backlog.

## 11. Quorum leader failover, Single Active Consumer và consumer cancel

### 11.1. Quorum availability khác TCP availability

Một consumer TCP connection có thể tiếp tục kết nối với RabbitMQ node A nhưng queue leader quorum được chuyển sang node B, hoặc queue mất majority do hai members offline. Khi đó:

1. Broker có thể tạm dừng delivery, phục hồi hoặc cancel consumer tùy lý do/capability.
2. Java/Spring có thể reconnect hoặc re-register consumer.
3. Messages đang unacked trên connection/channel lỗi có thể redeliver.
4. Publisher confirms/latency có thể chậm trong khoảng election/catch-up.
5. Khi còn majority, service có thể phục hồi; khi **mất majority**, không thể giả định queue vẫn hoạt động.

~~~bash
# Chỉ đọc trên staging/production có quyền phù hợp:
rabbitmq-diagnostics cluster_status
rabbitmq-queues quorum_status -p /orders orders.work.q
rabbitmqctl list_queues -p /orders \
  name type messages_ready messages_unacknowledged consumers
~~~

**Không điều trị quorum failure bằng cách tăng Java reconnect speed**: nếu không còn majority, reconnect liên tục chỉ tốn tài nguyên. Khôi phục members/network/disk health trước và kiểm tra queue đã có leader/majority đúng.

### 11.2. Single Active Consumer (SAC) và exclusive consumer

| Chế độ | Ý nghĩa | Dấu hiệu khi failover |
| --- | --- | --- |
| Normal competing consumers | Nhiều consumers cùng nhận trên queue | Một consumer mất, others có thể tiếp tục |
| `x-single-active-consumer=true` | Broker chọn **một active**, consumers khác standby | Active chuyển khi consumer cũ mất; standby không bị coi là lỗi |
| Exclusive consumer | Một consumer giữ quyền đọc độc quyền theo mô hình phù hợp | Consumer khác có thể bị từ chối khi owner còn |
| Exclusive queue | Queue thuộc về một connection, có thể xóa khi connection mất | Không phù hợp durable work queue nhiều pods |

Khi dùng SAC, **số consumers > 1 không đồng nghĩa số active consumers > 1**. Recovery của SAC có thể trông như “consumer A bị hủy, B hoạt động”, nhưng đây là failover đúng thiết kế. Quan sát queue delivery/ACK continuity và active consumer state thay vì restart tất cả pods.

Khi dùng exclusive consumer, đừng tăng `concurrency=8` rồi thắc mắc những consumer phụ không đăng ký được. Với Spring SMLC exclusive mode thường yêu cầu concurrency=1.

### 11.3. Không tự buộc cancel khi leader thay đổi nếu không có yêu cầu

Consumer cancel notifications cho replicated queue có thể được yêu cầu theo một số cơ chế/hành vi failover của client/queue type. Không thêm các tham số legacy `x-cancel-on-ha-failover` một cách máy móc vào queue quorum 4.x. Kiểm tra support theo version/queue type và viết test leader failover rõ ràng trong staging nếu ứng dụng phụ thuộc việc nhận cancel.

### 11.4. Phân biệt recovery thật với restart loop do deployment

Một ứng dụng tự close connection mỗi khi deploy readiness fail có thể tạo nhiều lần “network recovery” trong logs, dù mạng không có packet loss. Quan sát:

- Pod/container restart và Java process uptime.
- Connection name/clientProvidedName thay đổi theo pod UID.
- Broker logs: remote peer closing vs missed heartbeat.
- `@RabbitListener` lifecycle events, Spring Context shutdown/restart.
- Kubernetes `livenessProbe` timeout/failureThreshold và rolling update surge.

Giữ **connection name ổn định theo service instance** để nối logs giữa broker/app, nhưng không dùng tên đó như định danh business message.

## 12. Observability: phân biệt connection churn với consumer recovery đúng

### 12.1. Đo ở bốn lớp

~~~mermaid
flowchart LR
    APP["Java/Spring app<br/>cancel/recovery events,<br/>DB commit + retry"] --> OBS["Dashboard & alert"]
    NET["LB / DNS / TLS<br/>TCP resets, packet loss,<br/>idle timeout"] --> OBS
    BR["RabbitMQ cluster<br/>consumers, channels,<br/>connections, alarms"] --> OBS
    Q["Queue / business<br/>ready, unacked,<br/>redeliver, ACK, eventId"] --> OBS
~~~

| Nhóm | Đo cụ thể | Mục tiêu |
| --- | --- | --- |
| AMQP connection | Connect/disconnect/recovery start/recovery complete counters, connection age | Phát hiện connection flap |
| Consumer lifecycle | `consume-ok`, broker `cancel`, container failed/restart, active registrations | Phát hiện consumer chỉ sống được vài giây |
| Queue state | Consumers per queue, ready/unacked, deliver/ACK/redeliver rates | Xác minh công việc còn được xử lý |
| Network | TCP resets, failed DNS, LB idle timeout, RTT/loss, TLS handshake failures | Chỉ rõ tầng làm connection chết |
| Cluster | Quorum leader/members/majority, node restarts, alarms, disk/memory pressure | Phân biệt queue failover với network |
| App business | Durable completed event IDs, duplicate count, processing P95/P99 | Phát hiện green giả khi vẫn không commit |
| Security | ACCESS_REFUSED, authentication failures, certificate expiry | Không lặp reconnect vô ích với credentials sai |

### 12.2. RabbitMQ Prometheus plugin

~~~bash
# Tùy chính sách vận hành; cần quyền phù hợp.
rabbitmq-plugins enable rabbitmq_prometheus
~~~

RabbitMQ hỗ trợ `/metrics` aggregated và `/metrics/detailed` có lọc families. Trên cluster nhiều queues, **không mặc định scrape per-object rộng** để lấy một vài metrics cần thiết. Những tên metrics có thể khác theo RabbitMQ version/exporter family; xác minh endpoint đang dùng.

Ví dụ queue backlog:

~~~promql
rabbitmq_detailed_queue_messages_ready{
  vhost="/orders", queue="orders.work.q"
}
+
rabbitmq_detailed_queue_messages_unacked{
  vhost="/orders", queue="orders.work.q"
}
~~~

ACK rate:

~~~promql
sum(
  rate(rabbitmq_detailed_queue_messages_acked_total{
    vhost="/orders", queue="orders.work.q"
  }[5m])
)
~~~

Redelivery rate:

~~~promql
sum(
  rate(rabbitmq_detailed_queue_messages_redelivered_total{
    vhost="/orders", queue="orders.work.q"
  }[5m])
)
~~~

Metrics **consumer count** có thể ở queue coarse family hoặc node/aggregate family tùy scrape config. Nếu dùng nhiều RabbitMQ nodes, đừng cộng **cùng một queue gauge** hai lần qua các exporter targets. Thêm cluster identity trong scrape labels để không trộn `/orders/orders.work.q` của staging với production.

### 12.3. Application-level counters

Nên có metrics với **low-cardinality labels**:

~~~text
amqp_connection_recovery_started_total{service="inventory"}
amqp_connection_recovered_total{service="inventory"}
amqp_consumer_cancelled_total{queue="orders.work.q",reason="broker"}
amqp_consumer_failed_total{queue="orders.work.q",fatal="true"}
amqp_consumer_registration_count{queue="orders.work.q"}
orders_business_committed_total{event_type="order.created"}
orders_business_duplicate_total{event_type="order.created"}
~~~

Các tên trên là **metrics ứng dụng do bạn tự định nghĩa**, không phải các metrics RabbitMQ broker xuất sẵn. Không gắn `consumerTag`/`eventId`/`connectionId` vào Prometheus labels vì cardinality tăng không giới hạn. Đưa IDs vào structured logs, traces và event outcome ledger.

### 12.4. Nhận diện “flapping” theo cửa sổ

Ví dụ điều kiện alert **tùy SLO**:

~~~text
ALERT consumer_flapping:
  Consumer cancellation/restart >= 6 lần trong 5 phút
  AND average active consumer count < desired target
  AND business completion rate suy giảm so với ingress

ALERT no_progress:
  Queue ready+unacked > 0
  AND ACK rate < 1/s trong 5 phút

ALERT recovery_stalled:
  Last consumer cancellation > 2 phút
  AND không có consume-ok / durable completion mới
~~~

**Không alert chỉ dựa trên “một lần consumer restart”**; failover ngắn có thể bình thường nếu ứng dụng vẫn phục vụ SLO. Ngược lại, dù kết nối không restart nhưng consumer đã bị `basic.cancel` vĩnh viễn, cần cảnh báo từ **consumer registration và business progress** chứ không chỉ TCP connection.

### 12.5. Cần đo recovery time theo ba mốc

| Mốc | Công thức thời gian | Mô tả |
| --- | --- | --- |
| `T_detect` | Từ thời điểm link thực tế lỗi đến client/broker phát hiện | Heartbeat/TCP detection |
| `T_reconnect` | Phát hiện lỗi → AMQP connection mở lại | Recovery delay + TCP/TLS/auth |
| `T_resubscribe` | Connection hoạt động → `consume-ok`, consumer có quyền nhận | Channel/topology/binding recovery |
| `T_first_commit` | Lỗi xảy ra → business DB commit đầu tiên sau phục hồi | Kết quả có giá trị nhất cho user |

Nếu `T_reconnect` ngắn nhưng `T_resubscribe` rất dài, hãy điều tra topology/queue/ACL và double registration, không chỉ network. Nếu cả hai ngắn nhưng `T_first_commit` dài, điều tra DB, prefetch, retry/DLX hoặc idempotency.

### 12.6. Phân biệt số lượng consumers và số lượng consumer **đang hoạt động**

Một queue có 8 đăng ký consumers chưa chắc có 8 workers hữu hiệu:

- Với `x-single-active-consumer=true`, chỉ **một** active, phần còn lại standby.
- Consumer đã đăng ký nhưng thread xử lý/DB pool bị nghẽn → ACK rate thấp.
- Consumer gặp repeated errors/requeue → delivery rate cao nhưng success thấp.
- Monitoring scrape bị trễ vài giây có thể bỏ qua những lần hủy/đăng ký ngắn.

Vì thế phải có **business completion counter/oldest outstanding age** và logs theo eventId, không báo “đã phục hồi” chỉ dựa trên gauge consumer count.

## 13. Runbook xử lý incident: khoanh vùng → phục hồi → đối soát

~~~mermaid
flowchart TD
    START["Consumer cancelled/recovering repeatedly"] --> S1["R0: Snapshot logs, broker/node/queue state"]
    S1 --> Q{"Connection down hay broker basic.cancel?"}
    Q -->|Connection down| NET{"TCP/TLS/heartbeat/LB/alarms?"}
    Q -->|Broker cancel| TOP{"Queue deleted/auto-delete<br/>timeout/quorum failover?"}
    Q -->|Channel error| ERR["Read 403/404/405/406 reason"]
    NET --> FIXNET["Fix network/TLS/LB/backoff"]
    TOP --> FIXTOP["Reconcile topology/timeout/majority"]
    ERR --> FIXAPP["Fix ACL/queue contract/ACK"]
    FIXNET --> OWNER{"One recovery owner?"}
    FIXTOP --> OWNER
    FIXAPP --> OWNER
    OWNER -->|"No"| DEDUP["Disable duplicate manual subscription"]
    OWNER -->|"Yes"| REC["Controlled restart/recovery"]
    DEDUP --> REC
    REC --> SMOKE["Consume ID + DB commit + ACK"]
    SMOKE --> AUDIT["Redelivery/outbox IDs reconcile<br/>SLO and resource headroom"]
~~~

### R0 — Chốt triệu chứng, không vội restart cluster

1. Ghi `incidentId`, thời gian UTC, RabbitMQ version/node/vhost/queue type, service commit/deployment version.
2. Lưu connection/channel/consumer status và broker close reason trước khi sửa.
3. Ghi `consumerTag`, callback `handleCancel` hay `handleCancelOk`, `ShutdownSignalException` reply code và stack trace.
4. So sánh Kubernetes pod restarts/OOMKill, network LB logs, TLS certificate rotation, DNS changes.
5. Chốt số event IDs **broker-confirmed nhưng chưa có durable business completion**, kể cả retry/DLQ.
6. Kiểm tra disk/memory alarms và quorum majority; không thay thế chẩn đoán bằng reset/restart node.

### R1 — Giảm thiệt hại, tránh reconnect storm

1. Nếu nhiều pods lập tức retry mà queue không tồn tại/ACL sai, **tạm ngừng hoặc giảm** những consumers lỗi theo quyền/on-call runbook.
2. Nếu broker disk/memory pressure, giảm ingress/scale producer theo policy, giữ durable outbox và confirms; đừng drop publish requests.
3. Nếu TLS/secret sai, không brute-force login; cập nhật secret/CA/hostname đúng và giảm tần suất retry.
4. Với queue bị delete, đừng “auto create as classic” khi resource cần quorum; giao cho topology owner provision.
5. Nếu quorum mất majority, khôi phục healthy members/cluster network trước, không tăng consumer count cho tới lúc queue phục vụ.
6. Không `purge`/delete queue, không tắt publisher confirms, không bật consumer protocol autoAck để làm đồ thị trông đẹp.

### R2 — Phân nhánh RCA theo lỗi đầu tiên

| Lỗi/đặc điểm | Hành động bắt buộc |
| --- | --- |
| `missed heartbeats` hai phía | Xem negotiated heartbeat, RTT, packet loss, GC, LB idle timeout |
| TCP RST ngay tại LB | Sửa load balancer/connection draining/idle timeout |
| TLS handshake failure sau cert rotation | Sửa truststore/CA/SNI/hostname, không disable verification |
| `basic.cancel` do queue deleted | Re-provision qua IaC, xác minh vhost/type/queue/bindings |
| `RESOURCE_LOCKED` | Tách owners/exclusive reply queues, không chia fixed name |
| `ACCESS_REFUSED` | Sửa ACL/vhost/user, không cấp administrator bừa bãi |
| `PRECONDITION_FAILED` declaration | Compare queue arguments/type, không xóa queue có dữ liệu |
| `PRECONDITION_FAILED` ACK timeout/tag | Sửa processing duration, ACK lifecycle và timeout |
| Java duplicate consumer tag error | Xóa manual re-subscribe khi auto topology recovery bật |
| Spring `AutoRecoverConnectionNotCurrentlyOpenException` | Kiểm tra underlying Java auto recovery bị bật trái ý |
| Quorum leader/majority unavailable | Kiểm tra `quorum_status`, members/placement/alarms |

### R3 — Sửa có kiểm soát, một thay đổi mỗi lượt

- Chọn **một** recovery owner, ngăn hai scheduler đăng ký consumer trên cùng connection.
- Sửa network/TLS/proxy hoặc topology/ACL theo root cause.
- Chọn heartbeat, backoff và Kubernetes readiness hợp với khả năng phục hồi thực, không đặt cực thấp.
- Với Spring, kiểm tra `missingQueuesFatal`, `recoveryBackOff` và `RabbitAdmin` owner; sửa queue definitions trong provisioning pipeline.
- Đảm bảo consumer xử lý duplicate eventId, commit bền vững trước ACK.
- Bảo đảm DLX/parking cho lỗi permanent; đừng hot-requeue poison messages.

### R4 — Khôi phục từng bước và kiểm tra tiến triển

1. Bắt đầu **một** consumer instance/canary trên queue lab hoặc synthetic path đã được phép.
2. Thấy `connection established` → `consume-ok`, không có cancel mới trong một observation window.
3. Publish một message ID qua exchange/binding thật; dùng confirms và mandatory returns.
4. Kiểm tra consumer nhận đúng payload và **durable DB completion**.
5. Xác minh manual ACK/container AUTO ack đúng, event không còn pending nếu đã commit.
6. Tăng consumer concurrency theo mức đã load-test, theo dõi ready/unacked, P95/P99, DB latency.
7. Giữ alert nếu recovery vẫn lặp; dừng rollout nếu broker alarms, quorum health hoặc integrity fail.

### R5 — Xả backlog và đối soát

Khi có `B0` business events chưa hoàn tất, ingress mới `λ` và tốc độ hoàn tất unique `μ_success`:

\[
T_{\mathrm{drain}} \approx
\frac{B_0}{\mu_{\mathrm{success}}-\lambda}
\quad\text{khi}\quad \mu_{\mathrm{success}}>\lambda
\]

Ví dụ:

~~~text
Outstanding business IDs         120.000
New ingress rate                  400/s
Post-recovery successful commits  1.000/s
Net catch-up                       600/s
Ideal drain time                   200s (3 phút 20 giây)
~~~

Phép tính giả định throughput ổn định, **chưa tính retries, DLX, poison messages, DB lock và publisher outages**. Nếu `μ_success≤λ`, backlog không thể về 0 trong điều kiện đó.

Đối soát sau cutoff:

~~~text
Confirmed events = COMPLETED ∪ PENDING ∪ PARKED/TERMINAL

Mọi eventId confirmed phải có outcome được phép.
Mọi eventId đã COMMITTED phải có đúng một business side effect.
Mọi eventId UNKNOWN (confirm/ACK lost) cần owner + deadline.
~~~

Không dùng `messages_ready=0` làm bằng chứng hoàn tất nếu còn unacked, retry/DLQ, hoặc message bị TTL/overflow. **Publish ACK là broker acceptance**, không chứng minh destination DB commit.

### R6 — Giữ bằng chứng và ngăn tái diễn

- Tạo postmortem timeline với nguyên nhân đầu tiên, tác động, SLO, recovered vs cancelled.
- Bổ sung alerts consumer cancel/restart + no-progress/DB completion và queue majority/disk alarms.
- Cập nhật checklist cert/secret rotation, LB idle timeout, Kubernetes readiness/liveness.
- Định kỳ thử network cut/quorum failover **trong lab**, không tự kill production node.
- Tài liệu hóa queue owner/type/exclusive/auto-delete, recovery owner và deadline xử lý pending IDs.
- Kiểm tra mỗi lần deploy không bật lại underlying Java Client auto recovery khi Spring đang sở hữu connection.

## 14. Data safety khi network fail đúng ranh giới ACK/confirm

### 14.1. Mất connection trong khi consumer đang xử lý

~~~mermaid
sequenceDiagram
    participant P as Orders producer/outbox
    participant B as RabbitMQ quorum queue
    participant C as Inventory consumer
    participant DB as Inventory DB
    P->>B: Publish eventId=evt-202
    B-->>P: Publisher confirm ACK
    B->>C: basic.deliver evt-202 (unacked)
    C->>DB: BEGIN, update, COMMIT
    DB-->>C: COMMITTED
    Note over C,B: Connection breaks before basic.ack reaches broker
    B->>B: Requeue unacked delivery
    B->>C: Redeliver evt-202 after reconnect
    C->>DB: Check unique eventId
    DB-->>C: Already committed
    C-->>B: basic.ack
~~~

Đây **không phải bug của RabbitMQ**: broker không có một atomic transaction chung với business database, nên khi ACK thất lạc phải giả định **at-least-once delivery**. Consumer cần:

1. `eventId` không đổi qua retry/redelivery.
2. Unique constraint/durable inbox ledger, không dùng in-memory `HashSet`.
3. Business side effect và idempotency record **cùng DB transaction** (hoặc distributed idempotency contract cho side effects ngoài DB).
4. ACK chỉ sau durable commit; khi duplicate eventId đã xử lý, ACK mà **không chạy effect lại**.
5. Phân biệt `PROCESSING_FAILED` với `ACK_OUTCOME_UNKNOWN` khi connection chết sau commit; không gửi một thao tác reject mới trên channel đã chết.

### 14.2. Delivery tags thay đổi khi reconnect

AMQP `deliveryTag` thuộc **channel**. Khi recovery mở channel mới, tags được reset ở broker. RabbitMQ Java Client có cơ chế dịch lại delivery tags và tránh gửi ACK với tag stale sau automatic recovery, nhưng ứng dụng **không được dựa vào tag cũ để settle business event**.

**Không** lưu deliveryTag vào DB rồi `basicAck` sau khi app reconnect. Nếu cần xử lý async, lưu `eventId`/business intent, giữ lifecycle channel rõ và ACK trên **đúng channel của delivery** còn hợp lệ. Old unacked deliveries sẽ được broker redeliver cho consumer đang sống.

### 14.3. Publisher automatic recovery không đồng nghĩa replay publish

Trong tình huống producer dùng cùng service:

~~~text
Orders outbox commit: evt-202
basic.publish evt-202
Connection breaks before confirm ACK arrives
Publish outcome = UNKNOWN

Java Client reconnects
  BUT không tự buffer/replay evt-202.

Orders outbox relay:
  Giữ evt-202 pending/unknown
  Retry có bounded backoff + publisher confirms + mandatory returns
  Giữ nguyên eventId

Inventory consumer:
  Dedup evt-202 nếu xuất hiện hai lần.
~~~

Một **unroutable publish** có thể được broker confirm ACK dù không tới queue; `mandatory=true` + return callback là đường kiểm tra riêng. Nếu producer đang bị connection blocked do disk/memory alarm, có thể thấy confirm timeout; đừng coi đó là một consumer bug đơn thuần.

### 14.4. Consumer cancel không đồng nghĩa mọi unacked đã requeue

Khi app chủ động `channel.basicCancel(tag)`, broker ngừng delivery mới nhưng **in-flight deliveries vẫn cần xử lý/ACK**, không requeue tự động chỉ vì cancel. Ngược lại khi **channel/connection bị đóng** bởi lỗi mạng/protocol, broker có thể requeue unacked.

Trong graceful shutdown:

~~~text
Stop accepting NEW deliveries (basic.cancel)
  → wait bounded time for in-flight processing
  → commit DB and ACK on still-open channel
  → close channel/connection

If deadline exceeded:
  close channel
  → unacked deliveries can be redelivered later
  → idempotency prevents duplicate business effect
~~~

Không đóng connection ngay sau `basicCancel` rồi tuyên bố những message đã được ACK. Không thay bằng `autoAck=true` để tránh redelivery; đó là đánh đổi data safety.

### 14.5. Retry, DLX và poison message sau recovery

Một message lỗi cố định có thể làm consumer **exception rồi requeue nóng**, và mỗi lần mất connection sẽ lặp lại. Chữa network recovery trước nhưng không sửa poison handling thì hệ thống vẫn không có tiến triển.

| Loại lỗi | Policy đúng | Không nên làm |
| --- | --- | --- |
| Sai schema/permanent | Reject không requeue **khi parking/DLX được verify** | Retry tức thì không giới hạn |
| Database/API transient | Delayed bounded retry hoặc circuit breaker | Gửi 1.000 retries/s vào DB đã down |
| DB commit rồi ACK lost | Dedup theo durable eventId, ACK lần sau | Tạo business side effect thêm lần nữa |
| Queue missing/unavailable | Re-provision/restore members rồi recover subscription | Auto-declare sai type và xóa data |
| Producer confirm unknown | Durable outbox + retry cùng eventId | Tạo UUID mới và bỏ outbox pending |

Với RabbitMQ 4.3+ và quorum queue, `basic.nack(requeue=true)` không làm tăng `x-delivery-count` theo failed-delivery semantics; đừng cho rằng `delivery-limit` tự dừng mọi requeue loop. Trong các bản/queue types khác, semantics có thể khác. Một số trường hợp consumer bị timeout và broker hủy consumer là **lifecycle issue**, không nên chữa bằng cách giảm delivery limit để dữ liệu đi DLQ nhanh hơn.

## 15. Ma trận kiểm thử hủy consumer và recovery

| ID | Kịch bản | Thao tác trên lab/staging | PASS và evidence cần có |
| --- | --- | --- | --- |
| C01 | Baseline consumer | Đăng ký một long-lived consumer | Một `consume-ok`, nhận/commit/ACK event |
| C02 | Client `basic.cancel` | Hủy consumer chủ động | `handleCancelOk`, connection còn, in-flight không tự biến mất |
| C03 | Broker cancel do queue delete | Xóa queue **lab** đang consume | `handleCancel`, no new deliveries, health DEGRADED |
| C04 | Queue recreated đúng contract | Provisioner tạo lại queue lab và binding | Reconcile có **một** consumer registration, test publish/consume |
| C05 | Exclusive queue connection lost | Cắt owner TCP connection | Queue cũ bị xóa; không tái dùng fixed name mù |
| C06 | Auto-delete last consumer | Cancel consumer cuối trên queue test | Queue được xóa theo semantics, listener không loop vô hạn |
| C07 | Server-named reply queue | Mất owner connection rồi recover | Queue được tạo lại/tên mới theo cache, không dùng tên stale |
| C08 | AMQP heartbeat thấp bất thường | Set heartbeat 1–2 s **lab** và tạo jitter | Phát hiện false positive; không dùng production |
| C09 | Network disconnect sau connect | Cắt TCP lab với netem/Toxiproxy | Java Client reconnect + recover consumer **một lần** |
| C10 | Initial connection fail | Start app khi RabbitMQ lab down | App bootstrap timeout/backoff, không giả định Java auto retry |
| C11 | LB idle timeout | Cấu hình idle timeout lab thấp hơn heartbeat traffic | Chứng minh RST/close tại LB, sửa timeout/heartbeat |
| C12 | TLS cert rotation sai | Dùng CA/hostname không hợp lệ trong staging | Handshake fail rõ, không bypass verification |
| C13 | Read ACL bị thu hồi | Thu hồi read trên queue lab | `ACCESS_REFUSED`, không reconnect storm vô hạn |
| C14 | Queue name/vhost sai | Consumer subscribe tên thiếu | `NOT_FOUND`, chặn false green, sửa topology |
| C15 | Queue argument mismatch | Declare lại queue test với type khác | `PRECONDITION_FAILED`, không xóa dữ liệu thật |
| C16 | Duplicate manual recovery | Bật Java topology recovery và manual `basicConsume` cùng tag | Lab thấy lỗi/loop; fix chỉ một recovery owner |
| C17 | Deliberate channel close | `channel.close()` từ app | Không coi là network auto-recovery |
| C18 | Protocol channel error | ACK sai tag/double ACK trong lab | Channel close, không tự hồi phục do connection recovery |
| C19 | Spring container down/recovery | Stop/start RabbitMQ staging node | Spring container tự phục hồi, không bật Java autoRecovery |
| C20 | Spring `missingQueuesFatal=true` | Thiếu durable business queue | Container fail rõ, không treo infinite |
| C21 | Spring `missingQueuesFatal=false` | Queue temporary được tạo sau | Container retry theo backoff và consume khi queue sẵn sàng |
| C22 | Spring `mismatchedQueuesFatal` | Sai x-queue-type/arguments | Fail sớm, không silently auto-declare classic |
| C23 | Spring consumer events | Mất TCP vài giây | `ListenerContainerConsumerFailedEvent` + `ConsumeOkEvent` sau recovery |
| C24 | Quorum leader failover | Dừng một member trên cluster staging 3 nodes | Majority còn, consumer resume/reattach, business IDs không mất |
| C25 | Quorum lost majority | Dừng hai trong ba members staging | Gate fail rõ; không báo consumer healthy |
| C26 | SAC standby consumer | 2 consumer registrations, SAC bật | Chỉ một active, backup takeover đúng |
| C27 | Unacked during disconnect | Consumer nhận chưa ACK rồi cắt connection | Redelivery hợp lệ, sau recover ACK |
| C28 | DB commit before ACK lost | Cắt network giữa commit/ACK | Duplicate delivery nhưng **một** business effect |
| C29 | Publisher confirm unknown | Cắt producer socket trước confirm | Outbox retry cùng eventId, idempotent consumer |
| C30 | Consumer ACK timeout | Handler xử lý quá timeout **lab** | Phát hiện broker cancel/channel error theo queue version |
| C31 | Prefetch + mass pod restart | N consumers × prefetch=200, restart lab | Bulk redelivery được đối soát, không data loss |
| C32 | Disk/memory alarm | Cấu hình threshold cô lập lab | Publisher block, không nhầm consumer network |
| C33 | Recovery under business load | 10 phút soak sau 1 lỗi mạng | Stable consumers, ACK P95/SLO, không reconnect storm |
| C34 | Cleanup and audit | Dừng lab, giữ incident artifacts | Không purge business data, confirmed IDs có outcome |

Các ca C03/C08/C09/C12/C13/C15/C16/C18/C24–C25/C30/C32 **chỉ chạy trên lab/staging được cô lập** và có giới hạn thời gian/resource. Không rút network, xóa queue hoặc thay ACL production để “tái hiện cho chắc”.

### 15.1. Tiêu chí tổng hợp để nghiệm thu

Một fix được coi là đạt khi **đồng thời**:

1. Không còn consumer cancelled/recovered bất thường trong observation window đã định.
2. Số consumer registrations đúng theo concurrency/SAC contract, không duplicate.
3. Broker/queue có đúng vhost, type, healthy majority và ACL cần thiết.
4. Client nối lại sau network fault trong RTO, không tạo reconnect storm hoặc auth storm.
5. In-flight unacked trước lỗi có thể được commit/ACK hoặc redeliver và dedup đúng.
6. Message IDs đã producer-confirmed có durable completion/pending/terminal outcomes.
7. Error DLQ/parking không tăng đột biến do schema mismatch và không bị purge.
8. Không có disk/memory alarms, connection blocked hay DB saturation bất thường.
9. Readiness/alerts phản ánh state thật, **không** chuyển xanh chỉ vì socket đã connect.
10. Quorum/SAC/failover và đỉnh traffic đã được thử trong staging tương ứng với SLO.

## 16. Các bài thực hành có kết quả quan sát được

### Lab A — So sánh `basic.cancel` với mất TCP connection

**Mục tiêu:** nhận ra cancel không giống connection close và tránh nhầm callback.

1. Dựng một RabbitMQ instance **lab** và queue `orders.work.q` durable/non-exclusive/non-auto-delete.
2. Start `RecoveringOrdersConsumer` với Java Client auto recovery và consumer tag do broker tạo.
3. Publish 5 messages có eventId, publisher confirm và mandatory routing check.
4. Ghi `handleConsumeOk`, consumer tag, connection name và business completion DB.
5. Trên một **consumer lab phụ** có thể gọi `channel.basicCancel(tag)`; xác nhận callback `handleCancelOk` và **connection vẫn mở**.
6. Kiểm tra những in-flight deliveries còn unacked sau cancel; không tự giả định chúng đã requeued.
7. Thực hiện **network disconnect chỉ với connection lab phụ**, ghi `handleShutdownSignal`/`RecoveryListener` và so sánh với bước 5.
8. Khi reconnect, bảo đảm có `consume-ok` nhưng không có **hai registrations** của cùng một consumer.

**Đạt:** có timeline thể hiện rõ `CLIENT_CANCEL_OK`, `BROKER_CANCEL` nếu có, `CONNECTION_SHUTDOWN` và `RECOVERY_STARTED` là các sự kiện khác nhau.

### Lab B — Lỗi double recovery ở Java Client

**Mục tiêu:** hiểu một sự cố do chính code re-register, không phải RabbitMQ chưa khôi phục.

1. Trong **lab riêng**, bật `automaticRecoveryEnabled=true` và `topologyRecoveryEnabled=true`.
2. Đăng ký consumer một lần với generated tag hoặc tag được quản lý.
3. Mất TCP connection một lần bằng network fault injection được cho phép.
4. Quan sát Java Client tự nối lại và tự phục hồi `basicConsume`.
5. Thêm một manual recovery callback cố tình đăng ký lại consumer với **cùng tag** trên recovering connection để minh họa lỗi. **Giới hạn số lần thử bằng timeout**, không chạy infinite loop.
6. Ghi broker channel/connection errors và số lần recovery.
7. Bỏ manual `basicConsume` trùng, chạy lại cùng fault injection.
8. Yêu cầu kết quả: một registration và consumer xử lý event IDs đúng.

**Đạt:** nêu được rằng lỗi duplicate consumer tag xảy ra **sau network recovery** nhưng nguyên nhân nằm ở application, không phải LB/heartbeat.

### Lab C — Queue temporary bị xóa sau network disconnect

**Mục tiêu:** chọn đúng queue lifecycle.

1. Tạo queue **server-named**, `exclusive=true`, `auto-delete=true` dành cho reply workload.
2. Đăng ký consumer trên queue được trả tên thực bởi broker.
3. Cắt owner connection trong lab; quan sát queue bị xóa khi broker nhận biết mất connection.
4. Cho client auto topology recovery hoặc Spring `RabbitAdmin` tái tạo queue, ghi **actual queue name mới**.
5. Cố tình dùng queue name cũ từ config/stale state; xác nhận nhận `NOT_FOUND`.
6. Sửa để dùng queue object/actualName theo lifecycle được support.
7. Thử một durable work queue khác và xác nhận nó **không** bị xóa cùng connection.

**Đạt:** giải thích được tại sao temporary reply queue có thể mất outstanding replies, và tại sao queue business không nên `exclusive/auto-delete`.

### Lab D — Spring AMQP container recovery

1. Dùng Spring Boot/Spring AMQP với `@RabbitListener`, container `ordersListenerFactory`.
2. Đặt queue business đã được IaC provision trước và `missingQueuesFatal=true`.
3. Chạy listener, ghi `ConsumeOkEvent` và business completion.
4. Stop RabbitMQ lab ngắn rồi start lại; ghi `ListenerContainerConsumerFailedEvent`, `AsyncConsumerRestartedEvent` và thời gian phục hồi.
5. Thử `missingQueuesFatal=false` **chỉ trên temporary queue có owner** được tạo sau thời điểm consumer startup.
6. Thử queue business missing thật với `missingQueuesFatal=false` để thấy retry không tự tạo queue.
7. Kiểm tra underlying Java Client recovery **không bị bật thêm** bên ngoài Spring.
8. Test listener processing có commit/ACK và idempotency sau redelivery.

**Đạt:** không có hai recovery mechanisms, false green hoặc queue type bị tự tạo sai trong lúc recovery.

### Lab E — Heartbeat và load balancer

1. Dùng một network proxy lab có thể điều chỉnh **idle timeout** và packet loss, không phải production LB.
2. Chạy AMQP heartbeat đề xuất 20 giây, đo effective timeout đã đàm phán.
3. Chọn proxy idle timeout lớn hơn khoảng heartbeat traffic có dự phòng; xác nhận connection idle nhiều phút vẫn sống.
4. Giảm proxy idle timeout **trong lab** đến mức gây drop; ghi TCP close reason và time-to-detect.
5. Test heartbeat 1–2 giây với một ít jitter và quan sát false positives; **không áp giá trị này production**.
6. Khôi phục timeout phù hợp, chạy soak 20–30 phút; consumer registration không flapping.
7. Kiểm tra DNS/TLS hostname validation khi chuyển sang broker node khác; không bypass CA.

**Đạt:** chứng minh được root cause do proxy/heartbeat dựa vào logs/packet evidence, không chỉ đo một reconnect thành công.

### Lab F — Quorum leader failover và ACK thất lạc

1. Dựng **cluster staging ba nodes đã join thật**, không phải ba RabbitMQ containers độc lập.
2. Provision quorum queue ba members, kiểm tra `quorum_status` và majority.
3. Gửi 1.000 synthetic events có stable eventId và publisher confirms.
4. Consumer nhận events, áp dụng transaction DB idempotent, ACK sau commit.
5. Dừng một node/leader **chỉ staging** trong khi có một số unacked; đo `T_detect`, `T_reconnect`, `T_resubscribe`, `T_first_commit`.
6. Khôi phục node, kiểm tra follower catch-up, node resource alarms và business completion IDs.
7. Lặp với lỗi giả sau DB commit trước ACK, chứng minh một eventId có thể redeliver nhưng chỉ có một business effect.
8. Nếu thử lost majority, chạy trên cluster staging hoàn toàn cô lập, không ép quorum queue tiếp tục write khi thiếu majority.

**Đạt:** queue có thể phục hồi theo HA design và event IDs không bị mất/không tạo side effects trùng.

### Lab G — Connection bị block vì disk/memory alarm

1. Cấu hình alarm thresholds trên **broker lab isolated** có disk budget và giới hạn tổng messages.
2. Dùng publisher+consumer **cùng connection** để quan sát tác động flow control khi broker chạm alarm.
3. Ghi `ConnectionBlockedEvent`, confirmation latency, ACK rate và backlog.
4. Chạy lại với **separate publisher connection**/consumer connection.
5. So sánh khả năng consumer drain khi publisher bị blocked.
6. Khôi phục disk headroom theo runbook, không hạ alarm sát 0 hoặc xóa data directory.

**Đạt:** phân biệt được blocked connection do resource pressure với TCP connection lost do network.

## 17. Các anti-pattern tạo vòng lặp vô hạn

| Anti-pattern | Vì sao nguy hiểm | Thay thế |
| --- | --- | --- |
| `handleRecovery` gọi `basicConsume` trùng khi auto topology recovery bật | Duplicate tag/consumer, connection-level protocol error → reconnect tiếp | Để Java Client restore hoặc tắt topology recovery và tự quản duy nhất |
| `handleCancel` luôn gọi `basicConsume` ngay | Nếu queue bị xóa, `404` lặp; nếu chưa có owner, đua race | Mark degraded, reconcile topology, backoff và đăng ký có kiểm soát |
| Consumer dùng fixed-name exclusive queue giữa nhiều pods | `RESOURCE_LOCKED` khi owner còn sống, race khi cleanup | Server-named exclusive queue cho reply, durable shared queue cho work |
| Bật cả Spring recovery và Java Client autoRecovery | Recovery mechanisms cạnh tranh | Spring quản connection/listener/RabbitAdmin |
| Heartbeat 1 giây trên mạng nhiều jitter | False positives, nhiều TCP reconnect | Chọn timeout theo RTT/loss, thường 5–20 s |
| Tắt TLS hostname verification khi cert sai | Che lỗi cấu hình và tạo security risk | Sửa CA/SNI/hostname |
| Liveness probe restart pod ngay khi queue unavailable | Restart storm, redelivery burst, làm broker quá tải | Graceful readiness + startup grace + container recovery |
| `missingQueuesFatal=false` trên queue business bị xóa vĩnh viễn | Infinite retry, app “running” nhưng không nhận messages | Provision đúng queue và alert nếu không thể recover |
| Redeclare queue classic trên quorum queue đã có | `PRECONDITION_FAILED` | Đúng queue contract/IaC, không đổi type in-place |
| Cấp admin để xử lý `ACCESS_REFUSED` | Che lỗi permission, tăng blast radius | Least-privilege đúng read/write/configure |
| ACK trước khi DB commit hoặc listener trả về quá sớm | Mất business event khi crash | ACK sau commit, async manual ACK có lifecycle |
| Lưu delivery tag qua reconnect | Tag thuộc channel cũ, dễ unknown tag | Dedup theo eventId, settle delivery hiện tại |
| Tăng concurrency/prefetch vô hạn để khôi phục | DB/heap overload, bulk requeue khi restart | Scale theo measured ACK throughput/capacity |
| Retry missing queue mỗi 50 ms từ mọi pod | Auth/connection/CPU storm | Bounded backoff + jitter + alert |
| Ngộ nhận `consumer_count>0` là xử lý đúng | SAC standby, handler kẹt DB, message poison | Business commit/ACK rate + oldest outstanding |
| Tắt publisher confirms khi broker quá tải | Che unknown publish outcome/loss | Outbox, confirms, mandatory returns |
| Gọi `purge` để giảm redelivery/backlog | Xóa dữ liệu chưa xử lý | Bounded retry/DLQ và audit |

### 17.1. Sửa một dòng “lỗi phổ biến” trong Java

Sai:

~~~java
((Recoverable) connection).addRecoveryListener(
    new RecoveryListener() {
        public void handleRecoveryStarted(Recoverable r) {}

        public void handleRecovery(Recoverable r) {
            // SAI khi topology recovery tự restore consumer:
            // channel.basicConsume(queue, false, consumer);
        }
    });
~~~

Đúng:

~~~java
((Recoverable) connection).addRecoveryListener(
    new RecoveryListener() {
        public void handleRecoveryStarted(Recoverable r) {
            markNotReady();
        }

        public void handleRecovery(Recoverable r) {
            // Không tự basicConsume, chờ topology recovery.
            recordConnectionRecovered();
        }
    });
~~~

`markNotReady` và `recordConnectionRecovered` là **hàm ứng dụng minh họa**, không phải RabbitMQ Client API. Production readiness cần dựa thêm vào `consume-ok` và phép thử thực, không lập tức xanh trong `handleRecovery` khi subscription còn chưa được broker chấp nhận.

### 17.2. Sửa lỗi ở consumer Spring

Sai:

~~~java
@RabbitListener(queues = "orders.work.q")
public void handler(Message event) {
    executor.submit(() -> businessDb.commit(event));
    // Trả về ngay → Spring AUTO ACK, task DB có thể chưa xong!
}
~~~

Đúng ở mức nguyên tắc:

~~~java
@RabbitListener(queues = "orders.work.q")
public void handler(Message event) {
    transactionalService.applyOnce(event); // COMMIT trước return
}
~~~

Các biến `executor`, `businessDb` và `transactionalService` minh họa vai trò trong ứng dụng; trong hệ thống thật dùng dependency injection, bean transaction proxy và idempotent service. Nếu DB commit lỗi, listener **phải truyền lỗi** để container error/retry/DLX policy xử lý, không nuốt exception rồi ACK giả.

## 18. Checklist production để ngăn consumer flapping

### 18.1. Network và RabbitMQ cluster

- [ ] RabbitMQ version, Java Client/Spring AMQP versions được ghi nhận và tương thích.
- [ ] AMQP/AMQPS listener hoạt động tại endpoint ứng dụng sử dụng thực tế, không chỉ localhost broker.
- [ ] Effective heartbeat timeout đã được ghi nhận; không thấp bất thường và không tắt thiếu lý do.
- [ ] LB/NAT/firewall idle timeouts và connection draining tương thích AMQP heartbeat.
- [ ] TCP keepalive được tune khi cần và **không** bị nhầm với AMQP heartbeat.
- [ ] TLS trust chain, hostname/SNI, client cert rotation và secret mount đã kiểm chứng.
- [ ] DNS/failover strategy bao phủ nhiều nodes và old long-lived connections có lifecycle rõ.
- [ ] Quorum members/majority, node disk free, memory alarms và leader placement khỏe.
- [ ] Không có excessive connection/channel churn và file-handle exhaustion.

### 18.2. Queue và consumer lifecycle

- [ ] Queue business durable, non-exclusive, non-auto-delete, đúng type/bindings.
- [ ] Nếu là queue temporary, đã dùng `AnonymousQueue`/server-named và không giữ tên stale qua reconnect.
- [ ] Mỗi consumer registration có owner rõ: Java topology recovery **hoặc** custom lifecycle, không cả hai.
- [ ] Với Spring, `CachingConnectionFactory`/listener container sở hữu recovery; không ép Java Client auto recovery.
- [ ] `handleCancel`/`handleCancelOk`, channel shutdown và connection recovery được log/phân loại riêng.
- [ ] Queue missing, mismatch, auth failures và lost majority làm readiness/alert sai khác đúng policy.
- [ ] `missingQueuesFatal`, `mismatchedQueuesFatal`, `recoveryBackOff`, `RabbitAdmin` được xem xét theo queue ownership.
- [ ] Consumer tag không trùng do manual recovery, không dùng tag như event id.
- [ ] Consumer timeout, prefetch và graceful shutdown phù hợp processing P99.
- [ ] Single Active Consumer/exclusive consumer có concurrency contract đúng.

### 18.3. Data safety và nghiệp vụ

- [ ] Producer dùng publisher confirms, mandatory returns và durable outbox nếu sự kiện quan trọng.
- [ ] Consumer ACK sau durable business commit, không dùng protocol autoAck để che redelivery.
- [ ] Đã thiết kế idempotency theo stable eventId trên durable storage.
- [ ] Không lưu/reuse deliveryTag xuyên channel/connection recovery.
- [ ] Retry/DLX/parking cho lỗi permanent/transient được provision/giám sát; không hot requeue vô hạn.
- [ ] Mỗi confirmed eventId có terminal hoặc pending outcome với owner/deadline.
- [ ] Có canary gửi–nhận từ network của ứng dụng, cùng URI/vhost/ACL/routing thật.
- [ ] Có dashboard redelivery/ACK/consumer registrations/connection recoveries và business commit SLO.
- [ ] Có stop condition/backoff/jitter khi broker hoặc downstream không hồi phục được.
- [ ] Fault injection chỉ thực hiện trong staging/lab cô lập với giới hạn thời gian/message/disk.

## 19. Câu hỏi tự đánh giá

1. Sự khác biệt giữa `handleCancel` và `handleCancelOk` trong RabbitMQ Java Client là gì?
2. Khi application gọi `basicCancel(tag)`, các delivery đã unacked có tự trở thành ready không?
3. Một connection mất heartbeat có phải lúc nào cũng nhận `basic.cancel` trước khi đóng không?
4. Vì sao `consumer_cancel_notify` quan trọng khi queue bị xóa nhưng connection vẫn mở?
5. Vì sao consumer count trở lại 4 không chắc hệ thống đã phục hồi?
6. `setRequestedHeartbeat(20)` nghĩa là gửi heartbeat đúng mỗi 20 giây không? Giải thích.
7. Nếu broker đề xuất timeout 60 giây và Java Client đề xuất 20 giây thì timeout đàm phán là bao nhiêu?
8. Nếu một phía đề xuất heartbeat 0 và phía khác là 60, heartbeat có tắt không?
9. Vì sao heartbeat quá thấp dễ tạo false positive dưới GC pause/packet loss?
10. LB idle timeout liên quan thế nào tới heartbeat frames?
11. Mất TCP vì ingress LB khác lỗi `net_ticktime` giữa các RabbitMQ cluster nodes như thế nào?
12. Vì sao queue `exclusive=true` có thể biến mất khi consumer reconnect?
13. Queue `auto-delete=true` có giống message TTL không?
14. Khi server-named queue được tạo lại, có nên tiếp tục dùng tên cũ lưu trong config không?
15. Java Client automatic recovery tự kích hoạt khi `newConnection` đầu tiên thất bại không?
16. Vì sao channel bị đóng bởi `PRECONDITION_FAILED` không được chữa bằng auto connection recovery?
17. Vòng lỗi nào xuất hiện nếu `RecoveryListener.handleRecovery` lại gọi `basicConsume` trùng khi topology recovery đã bật?
18. Vì sao ứng dụng Spring nên để framework sở hữu recovery thay vì ép underlying Java Client auto-recover?
19. `missingQueuesFatal=false` giải quyết vấn đề queue business bị xóa vĩnh viễn không?
20. Sự khác nhau giữa `recoveryBackOff` và `recoveryInterval` của Spring container là gì?
21. `ListenerContainerConsumerFailedEvent`/`ConsumeOkEvent` giúp tìm ranh giới nào?
22. Nếu quorum queue mất hai trong ba members, Java reconnect nhanh hơn có giúp queue có majority không?
23. Single Active Consumer có thể có hai registered consumers nhưng chỉ một active không?
24. Khi consumer DB đã commit nhưng ACK chưa tới broker, tại sao event có thể redeliver?
25. Vì sao không lưu deliveryTag để ACK sau lần reconnect?
26. Publisher tự động phát lại mọi `basicPublish` trong giai đoạn connection down sau recovery không?
27. Có thể dùng `messages_ready=0` và `consumer_count>0` làm chứng cứ business completion không?
28. Những metric nào đủ phân biệt network flap, queue deleted, recover trùng và downstream DB nghẽn?
29. Tại sao liveness probe restart pod mỗi vài giây có thể làm recovery kém hơn?
30. Trong runbook, khi nào được tuyên bố GO và khi nào phải NO-GO?

## 20. Tài liệu tham khảo chính thức

Những hành vi liên quan consumer timeout, recovery, queue type và Spring listener container có thể thay đổi giữa releases; kiểm tra phiên bản cụ thể đang dùng:

- [RabbitMQ — Consumer Cancel Notification](https://www.rabbitmq.com/docs/consumer-cancel): `consumer_cancel_notify`, broker `basic.cancel` bất đồng bộ, `handleCancel`, client `basic.cancel-ok` và replicated queues.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): hủy consumer, in-flight deliveries, consumer capacity, Single Active Consumer và acknowledgement timeout.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `DefaultConsumer` callbacks, automatic connection/topology recovery, consumer tags, recovery listener, channel errors và publisher limitations.
- [RabbitMQ — Detecting Dead TCP Connections with Heartbeats and TCP Keepalives](https://www.rabbitmq.com/docs/heartbeats): heartbeat negotiation, timeout vs frame interval, 5–20 s guidance, false positives, load balancers.
- [RabbitMQ — Connections](https://www.rabbitmq.com/docs/connections): connection lifecycle, negotiation, recovery và client capabilities.
- [RabbitMQ — Networking](https://www.rabbitmq.com/docs/networking): TLS/TCP, LB idle timeouts, TCP keepalive và Erlang `net_ticktime`.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): durable/exclusive/auto-delete/server-named queues, declaration equivalence và queue TTL.
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels): channel close errors, delivery tags, `PRECONDITION_FAILED` và lifecycle.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): leader/replica, majority, consumer timeout theo version, failover, ordering.
- [RabbitMQ — Single Active Consumer](https://www.rabbitmq.com/docs/consumers#single-active-consumer): standby và failover khi active consumer biến mất.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK after commit, redelivery và các ranh giới producer/consumer độc lập.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): reconnect, network partitions, duplicate deliveries và unknown confirm outcomes.
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl): CA/hostname verification, peer identity, certificate rotation.
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control): vhost/queue permissions, `ACCESS_REFUSED` và nguyên tắc least privilege.
- [RabbitMQ — Monitoring with Prometheus](https://www.rabbitmq.com/docs/prometheus): `/metrics/detailed`, queue consumers/ready/unacked/ACK/redelivery và scrape overhead.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): flow control/resource alarms, blocked publishers và connection behavior.
- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist): long-lived connections, heartbeats, shared producer/consumer connection risks.
- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory`, publisher connection isolation, Spring recovery vs Java Client auto recovery.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `missingQueuesFatal`, `recoveryBackOff`, declaration retries, `mismatchedQueuesFatal` và SMLC/DMLC differences.
- [Spring AMQP — Asynchronous Consumers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): auto-delete queues, RabbitAdmin redeclaration và listener container lifecycle.
- [Spring AMQP — Consumer Events](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/consumer-events.html): `ListenerContainerConsumerFailedEvent`, `AsyncConsumerRestartedEvent`, `ConsumeOkEvent`, `MissingQueueEvent`.
- [Spring AMQP — Containers and Broker-Named Queues](https://docs.spring.io/spring-amqp/reference/amqp/containers-and-broker-named-queues.html): actualName, `setQueues` và recovery với queue tạm.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `RabbitAdmin`, conditional declarations, queue/exchange/binding provisioning.

> **Ghi nhớ:** Khi consumer liên tục `cancel/recover` sau mất mạng, phải xác định **ai đã đóng consumer/connection/channel và vì sao**. `basic.cancel` là hủy đăng ký, khác TCP/heartbeat disconnect và channel protocol error. Với Java Client, **chỉ một cơ chế auto topology recovery**, không gọi lại `basicConsume` trùng; với Spring AMQP, **để listener container/RabbitAdmin sở hữu recovery**. Queue lifecycle, quorum majority, heartbeat/TLS/LB, ACK timeout và durable idempotency đều phải được kiểm tra. Thành công thực sự là **consumer đăng ký ổn định + business DB commit + đúng ACK + mọi eventId được đối soát**, không chỉ socket đã reconnect.
