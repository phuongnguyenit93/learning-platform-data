# Kiểm kê connection, channel, consumer và tài nguyên không còn dùng trong RabbitMQ

## Mục tiêu bài học

RabbitMQ có thể vận hành ổn định trong nhiều tháng nhưng vẫn tích lũy **connections, channels, consumers, queues, exchanges, bindings, policies hoặc runtime parameters** không còn phù hợp với hệ thống hiện tại. Những tài nguyên bị bỏ quên làm tăng chi phí bộ nhớ, file descriptor, metadata, đo lường và lưu trữ. Ngược lại, xóa nhầm một queue tưởng không dùng có thể làm mất backlog nghiệp vụ, dead-letter messages hoặc phá vỡ một batch job chỉ chạy mỗi tuần.

Bài thuộc chương **Vận hành và nâng cấp** của module RabbitMQ. Bối cảnh là hệ thống nhắn tin bất đồng bộ có exchange, queue, binding, routing, publisher Java/Spring AMQP, publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queues, bảo mật và cluster.

Sau bài này, bạn có thể:

1. Lập **inventory theo node, virtual host, ứng dụng và owner** cho connections, channels, consumers, queues và các tài nguyên liên quan.
2. Dùng **RabbitMQ CLI, Management UI/HTTP API và Prometheus** để đo số lượng, trạng thái, hoạt động và churn; không nhầm snapshot với lịch sử.
3. Xác định dấu hiệu **connection/channel leak**, consumer bị mất, backlog bị bỏ quên và tài nguyên có vẻ không còn dùng.
4. Phân biệt tài nguyên **thực sự dư thừa** với queue dự phòng, DLQ/retry, reply queue, durable subscription, federation/shovel, stream hoặc tác vụ định kỳ.
5. Thực hiện quy trình **owner review → đánh dấu ứng viên → quan sát → thay đổi có kiểm soát → xác minh → đóng ticket**, không xóa tự động dựa trên một metric.
6. Giảm inventory drift trong Java/Spring AMQP bằng connection name, connection/channel reuse, topology ownership và lifecycle cleanup.

> **Phiên bản:** Lệnh và API minh họa theo tài liệu RabbitMQ 4.x (tham chiếu 4.4). Trường của CLI/API, metrics và plugin có thể khác theo phiên bản, loại queue hoặc protocol. Ví dụ đều giả định có quyền vận hành thích hợp; **không có lệnh xóa nào cần thực thi trong lúc học**. STEP này tập trung vào kiểm kê và bảo trì an toàn, không thay thế quy trình change management của production.

## 1. Vì sao phải kiểm kê định kỳ?

```text
                      Ứng dụng / client fleet
              +---------------------------------+
              | orders-api   billing-worker     |
              | cron job     web gateway        |
              | RPC client   MQTT/STOMP device  |
              +---------------------------------+
                     | TCP/TLS connections
                     v
                 RabbitMQ cluster
          +---------------+----------------+
          | Node A        | Node B         | Node C
          | connections   | connections    | connections
          | channels      | channels       | channels
          +---------------+----------------+
                    | RabbitMQ vhosts
               +----+------------------+
               | orders-prod           |
               | Exchange -> Bindings  |
               | Queue -> Consumers    |
               | Retry / DLQ / RPC     |
               +-----------------------+
                    |
              Inventory / đối soát
                    |
             owner + evidence + risk
                    |
            KEEP / INVESTIGATE / RETIRE
```

Một cuộc kiểm kê tốt trả lời bốn câu hỏi khác nhau:

| Câu hỏi | Dữ liệu cần có | Nếu bỏ qua |
| --- | --- | --- |
| **Đang tồn tại tài nguyên gì?** | Node, vhost, connection, channel, consumer, topology, runtime parameters | Dễ bỏ sót queue/connection ở node hoặc vhost khác |
| **Ai sở hữu và ai dùng?** | Service, pod/host, account, connection name, deployment, data owner | Dễ xóa nhầm queue nghiệp vụ không có consumer tại thời điểm chụp |
| **Tài nguyên hoạt động ra sao?** | Rates theo cửa sổ, queue depth/bytes, redelivery, history churn, last deployment | Dễ nhầm kết nối idle hợp lệ với leak và queue scheduled với orphan |
| **Có thể nghỉ hưu an toàn không?** | Chính sách lưu dữ liệu, queue type, bindings, publishers, DLQ/replay, approvals | Xóa nhầm message hoặc phá vỡ routing và SLO |

**Không có consumer** không đồng nghĩa **queue không được sử dụng**. Queue durable có thể cố ý giữ message khi consumer offline, phục vụ replay, điều tra lỗi, hoặc được batch processor đọc theo lịch. Tương tự, một connection `running` ít traffic có thể là connection pool dự phòng; một channel không có consumer có thể đang publish.

### 1.1. Phạm vi quản lý phải gồm cả tài nguyên không trực tiếp nhìn thấy từ ứng dụng

- Connections và channels của AMQP 0-9-1.
- Consumer registrations (`basic.consume`) và prefetch, manual/auto ack.
- Queues: classic, quorum, streams; ready, unacked, bytes và trạng thái replica.
- Exchanges và bindings, bao gồm DLX, alternate exchanges, exchange-to-exchange bindings.
- Temporary/exclusive/auto-delete queues, RPC reply và queue do plugin tạo.
- Vhost, users, permissions, policies, operator policies và runtime parameters.
- Federation upstream/link, shovel và stream protocol clients nếu plugin có sử dụng.
- Tác vụ ngoài RabbitMQ: publisher outbox, consumer deployments, cron, service discovery, IaC, alerting.

Nội dung inventory phải là **ảnh chụp có thời gian, cluster, node/vhost và version**; không ghi "đã kiểm kê" mà không biết lúc nào và trên hệ thống nào.

## 2. Chọn đơn vị kiểm kê đúng: node, vhost, cluster và giao thức

| Đối tượng | Phạm vi hợp lý | Điểm dễ nhầm |
| --- | --- | --- |
| **TCP connection** | Một connection kết thúc ở **một RabbitMQ node**, thuộc một vhost/user/protocol | Chỉ kiểm tra node A sẽ không thấy connections nối B/C |
| **Channel** | Thuộc **một AMQP connection**; nhiều channels trên một connection | Không lấy tổng message để suy số channels; channel count theo concurrency |
| **Consumer registration** | Subscription trên queue qua một channel/vhost | Không có consumer tại thời điểm snapshot chưa chứng minh không dùng lâu dài |
| **Queue/exchange/binding** | Metadata của **một vhost** trong cluster | Không có queue cùng tên ở vhost khác, dù tên chuỗi trùng nhau |
| **Quorum replica / stream replica** | Replica set riêng, đặt trên nhiều node | Một queue có thể có leader ở A, replicas ở B/C; không gọi follower là queue rác |
| **Policy, users, permissions** | Vhost/cluster theo loại cấu hình | Một policy regex có thể còn ảnh hưởng resource dù trông không ai gọi trực tiếp |
| **Management HTTP API** | Tổng hợp từ các node trong cluster nếu plugin/connection hoạt động | Khác `rabbitmqctl list_connections` chỉ nhìn connection của node đích |
| **Stream, MQTT, STOMP** | Plugin/protocol riêng, kết hợp Management/API phù hợp | AMQP CLI có thể không liệt kê toàn bộ non-AMQP connections |

**Đặc biệt:** `rabbitmqctl list_connections` chủ yếu liệt kê TCP AMQP connections **ở node đang được hỏi**; Management `GET /api/connections` có thể bao gồm non-AMQP connections nhưng một số trường AMQP không áp dụng. Stream protocol có Management endpoints riêng khi plugin tương ứng được bật.

### 2.1. Thứ tự kiểm kê nhiều node

Trong cluster ba node `rabbit@rmq-a`, `rabbit@rmq-b`, `rabbit@rmq-c`:

1. Kiểm tra cluster status và nodes running.
2. Lấy snapshots connection/channel **từng node**, không dùng một node làm đại diện.
3. Lấy consumers/queues theo từng vhost với đúng API/CLI.
4. Ghép owner từ client-provided connection name, user, peer host, pod metadata và deployment.
5. Dùng Prometheus từ **cả ba node** để phân tích lịch sử/những node vừa restart.
6. Kiểm tra plugin-specific connections nếu có MQTT/STOMP/Stream/Federation/Shovel.

Không bắt đầu cleanup nếu cluster có network partition, node offline hoặc các API responses bị thiếu: inventory có thể **không đầy đủ**.

## 3. Kiểm kê connections: ai nối đến node nào?

### 3.1. Những trường nên thu thập

| Trường | Vì sao quan trọng |
| --- | --- |
| `name` | Tên kết nối broker báo cáo, thường là cặp địa chỉ/port TCP; dùng để tra cứu connection cụ thể |
| `user`, `vhost` | Xác thực và phạm vi quyền, ghép với owner |
| `peer_host`, `peer_port` | IP/host của ứng dụng hoặc proxy; không đủ để kết luận owner khi có NAT |
| `host`, `port` | Địa chỉ/listener phía RabbitMQ node |
| `state` | `running`, `flow`, `blocking`, `blocked`, `closing`, ... |
| `channels` | Số AMQP channels trên connection |
| `connected_at` | Thời điểm kết nối; giúp phân biệt long-lived với vừa mới reconnect |
| `ssl`, `ssl_protocol` | Kiểm tra mức sử dụng TLS của client khi trường này áp dụng |
| `client_properties` | Metadata phía client, có thể chứa `connection_name` do ứng dụng đặt để ghép với service; cần lọc secret |
| Receive/send counters | Hoạt động tổng lượng; phải lấy chênh lệch qua thời gian để thành rate |

**Connection đang `running` không chứng minh business events vẫn được xử lý.** Một producer có thể đang idle theo lịch; một consumer có thể có connection sống nhưng queue không có consumer đăng ký.

### 3.2. CLI read-only trên từng node

```bash
# Kiểm tra cluster trước khi đọc snapshots
rabbitmqctl -n rabbit@rmq-a cluster_status

# Snapshot các AMQP TCP connections trên node A
rabbitmqctl -n rabbit@rmq-a list_connections \
  name user vhost peer_host peer_port state channels connected_at ssl

# Node B và C cũng phải được kiểm tra
rabbitmqctl -n rabbit@rmq-b list_connections \
  name user vhost peer_host state channels

rabbitmqctl -n rabbit@rmq-c list_connections \
  name user vhost peer_host state channels

# Mẫu kiểm tra các connections có nhiều channels
rabbitmqctl -n rabbit@rmq-a list_connections name channels
```

Các lệnh trên là **read-only**; chúng cần Erlang cookie/CLI auth phù hợp và quyền kết nối đến đúng node. Không chạy lệnh thiếu `-n` rồi tưởng toàn cluster đã được kiểm kê: nó thường chỉ truy vấn local/default target.

Ví dụ kết quả giản lược:

```text
name                                  user            vhost         state   channels
10.0.3.12:54321 -> 10.0.1.5:5672   orders_app      orders-prod   running 8
10.0.3.13:54322 -> 10.0.1.5:5672   billing_app     orders-prod   running 4
10.0.3.14:54323 -> 10.0.1.5:5672   old_rpc         orders-prod   running 120
```

Các giá trị `name` trong ví dụ là **địa chỉ kết nối TCP**, không phải tên tùy chỉnh `orders-api/instance-3`. Tên do ứng dụng đặt thường nằm trong metadata như `client_properties.connection_name` và xuất hiện ở Management UI/server logs. Kết hợp trường này với user/peer host và pod/container metadata để xác định owner; không phỏng đoán một IP NAT là một service duy nhất. Nếu cần xem `client_properties` bằng CLI, kiểm tra nội dung nhạy cảm trước khi lưu hoặc chia sẻ output.

### 3.3. Connection name có ích nhưng không phải danh tính bảo mật

RabbitMQ Java Client có thể đặt client-provided connection name:

```java
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

ConnectionFactory factory = new ConnectionFactory();
factory.setHost("rmq.internal");
factory.setVirtualHost("orders-prod");
factory.setUsername("orders_app");
factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

Connection connection = factory.newConnection(
    "orders-api/publisher/instance-3");
```

Đây là fragment minh họa vòng đời connection, không phải chương trình hoàn chỉnh; production cần try/finally/shutdown, TLS và multi-node failover. Tên connection chỉ để observability; **không dùng làm cơ chế xác thực hoặc phân quyền** và không đưa token, tên khách hàng hay mật khẩu vào tên.

Với Spring AMQP, sử dụng cơ chế đặt connection name của `CachingConnectionFactory`/`ConnectionNameStrategy` tùy version, đồng thời thêm service name/instance/role vào monitoring metadata.

## 4. Kiểm kê channels: phát hiện churn và channels bị giữ lâu

### 4.1. Channel thuộc về connection

Một AMQP connection có thể mở nhiều logical channels; mỗi channel có state về publisher confirms, consumers, unacknowledged deliveries, prefetch và transactions. Tạo/đóng channel vẫn có overhead dù rẻ hơn TCP connection.

Các trường quan sát có giá trị:

- `connection` và `number`: channel thuộc connection nào, ID trong connection.
- `user`, `vhost`: phạm vi và quyền.
- `consumer_count`: có bao nhiêu consumers sử dụng channel.
- `messages_unacknowledged`: deliveries chưa được broker ghi nhận ack.
- `messages_unconfirmed`: publisher confirms đang pending.
- `prefetch_count`: giới hạn in-flight được thiết lập.
- `confirm` hoặc `transactional`: mode của channel.

### 4.2. CLI kiểm kê channels theo node

```bash
rabbitmqctl -n rabbit@rmq-a list_channels \
  connection number user vhost consumer_count \
  messages_unacknowledged messages_unconfirmed prefetch_count confirm

rabbitmqctl -n rabbit@rmq-b list_channels \
  connection number consumer_count messages_unacknowledged

rabbitmqctl -n rabbit@rmq-c list_channels \
  connection number consumer_count messages_unacknowledged
```

Ví dụ:

```text
connection (Erlang PID)     number consumer_count messages_unacknowledged
<0.803.0>                   1      0              0
<0.803.0>                   2      0              0
<0.812.0>                   1      2              25
<0.840.0>                   1      0              0
...
```

Trường `connection` của `rabbitmqctl list_channels` là **Erlang connection process ID**, không phải client-provided connection name; cần ghép với thông tin connection để xác định app. **Không xóa channel chỉ vì `consumer_count = 0`**: channel có thể là publisher dùng publisher confirms. Nếu channels tăng liên tục trên một connection trong khi số worker/requests không tăng, đây mới là dấu hiệu đáng nghi.

### 4.3. Ba kiểu đồ thị cần phân biệt

| Dạng đồ thị | Diễn giải có thể | Cách kiểm chứng |
| --- | --- | --- |
| `opened/s` cao và `closed/s` cao, active thấp | **Channel churn**: channel tạo/đóng liên tục | Kiểm tra `createChannel()` trong hot path, cache Spring không đủ |
| `opened/s > closed/s` kéo dài, active tăng | Có thể **leak**, hoặc rollout/concurrency được tăng có chủ đích | Đối chiếu số pods/workers, connection owner, build version |
| Active channels cao nhưng ổn định | Có thể hoàn toàn bình thường: nhiều consumers hoặc publishers song song | So sánh concurrency, ack/s, FD/RAM, channel max |

RabbitMQ documentation xem churn trên khoảng **100 connection/channel opens hoặc closes/giây kéo dài** là tín hiệu nên điều tra cho nhiều hệ thống, **không phải giới hạn hoặc SLO cố định**. Nên so sánh tốc độ churn với message/s và profile ứng dụng.

### 4.4. Tránh tạo lỗi mới trong lúc điều tra

Không tự **đóng channel đang giữ `messages_unacknowledged`** để giải phóng tài nguyên. Khi channel/connection chết, message chưa ack có thể được requeue và giao lại, gây redelivery/duplicate business actions. Với publisher channel, confirm chưa rõ kết quả có thể khiến outbox retry tạo bản sao.

Đầu tiên sửa application lifecycle, scale/redeploy có kiểm soát, sau đó quan sát churn giảm; thao tác close connection bằng Management API là **hành động gây gián đoạn**, cần owner approval.

## 5. Kiểm kê consumers: sự hiện diện, prefetch và sự ổn định

### 5.1. Consumer không giống connection

`basic.consume` đăng ký một consumer trên một queue; một connection có thể có nhiều channels và một channel có thể chứa nhiều consumers. Queue `consumers = 0` nhưng có connection đến broker từ ứng dụng **không** chứng minh listener đang hoạt động.

Thông tin cần kiểm kê:

| Trường | Ý nghĩa |
| --- | --- |
| Queue/vhost | Consumer đang đọc queue nào |
| Consumer tag | Định danh subscription trong phạm vi channel |
| Channel/connection | Gắn consumer với app/instance thực |
| Ack required | `auto_ack` hay manual acknowledgements |
| Prefetch | Số message có thể in-flight; `0` có thể biểu diễn không giới hạn |
| Consumer count | Có bao nhiêu subscriptions đang online |
| Ack/deliver/redelivery rates | Hoạt động thật, có xử lý hay retry loop |
| Unacked và oldest event age | Backlog công việc/latency từ góc nhìn nghiệp vụ |

### 5.2. CLI và API

```bash
# Với AMQP 0-9-1 consumers của vhost orders-prod
rabbitmqctl -p orders-prod list_consumers

# Queue totals để ghép consumer count với backlog
rabbitmqctl -p orders-prod list_queues \
  name type state consumers messages_ready messages_unacknowledged

# Theo dõi channels có nhiều consumers hoặc đang giữ unacked
rabbitmqctl -n rabbit@rmq-a list_channels \
  connection consumer_count messages_unacknowledged
```

RabbitMQ Management API hỗ trợ:

```http
GET /api/consumers
GET /api/consumers/orders-prod
GET /api/queues/orders-prod/orders.created.q
GET /api/channels
```

Với stream protocol, không suy mọi stream consumer hiện trong AMQP `list_consumers`; kiểm tra plugin/API riêng như `/api/stream/consumers/{vhost}` khi `rabbitmq_stream_management` được bật.

### 5.3. Các tình huống không có consumer mà **không được xóa queue**

- Consumer là **batch/cron** chạy 01:00 mỗi đêm hoặc chỉ ngày cuối tháng.
- Queue là **DLQ**, chờ điều tra thủ công rồi replay, không có consumer thường trực.
- Queue dùng **quorum/stream** để lưu dữ liệu cần phục hồi; consumer đang tạm dừng theo runbook.
- Ứng dụng đang rolling deploy, consumer kết nối lại sau failover.
- Một queue là nguồn cho **Federation/Shovel** hoặc integration bridge, dùng cách consume khác client AMQP trực tiếp.
- Queue tạm/session dùng trong RPC hoặc plugin, có lifecycle riêng.
- Một queue mới được tạo trước khi launch ứng dụng và sẽ có consumer vào ngày triển khai.

Vì vậy, `consumers = 0` là **ứng viên điều tra**, không phải mệnh lệnh `delete_queue`.

## 6. Kiểm kê queue, exchange, binding và những tài nguyên liên quan

### 6.1. Snapshot queues phải có cả dữ liệu và trạng thái

Các trường tối thiểu:

```bash
rabbitmqctl -p orders-prod list_queues \
  name type state durable auto_delete exclusive \
  consumers messages_ready messages_unacknowledged message_bytes policy

# Chỉ durable queues đang offline (leader không available)
rabbitmqctl -p orders-prod list_queues --offline name type state

# Xem exchanges và bindings tại đúng vhost
rabbitmqctl -p orders-prod list_exchanges \
  name type durable auto_delete internal policy

rabbitmqctl -p orders-prod list_bindings
```

Nếu phiên bản hoặc queue type không hỗ trợ một trường nào đó, kiểm tra help/docs và thay bằng API thay vì gán mặc định giá trị 0. Trong trường hợp queue offline, nhiều metric có thể **không khả dụng**; không đưa các queue đó vào danh sách rác chỉ vì trạng thái hiện tại thiếu số liệu.

Ví dụ:

| Queue | Type | Consumers | Ready | Unacked | Đánh giá sơ bộ |
| --- | --- | ---: | ---: | ---: | --- |
| `orders.created.q` | quorum | 8 | 1.200 | 40 | Đang hoạt động |
| `orders.created.dlq` | quorum | 0 | 95 | 0 | Có backlog cần điều tra, **không xóa** |
| `billing-month-end.q` | quorum | 0 | 0 | 0 | Có thể là batch hàng tháng, kiểm tra lịch |
| `reply.aa9f...` | classic | 0 | 0 | 0 | Có thể là reply queue orphan; kiểm tra owner/expiry |
| `retired-service.events.q` | classic | 0 | 0 | 0 | Ứng viên retirement sau khi xác nhận deployment đã ngừng |

**Queue bytes không chỉ là payload:** `message_bytes` thường phản ánh message bodies, không toàn bộ WAL/segment, headers, replica disk overhead. Khi quyết định capacity saving, đối chiếu disk metrics và queue type thực tế.

### 6.2. Exchange không có binding chưa chắc là vô dụng

Một exchange có thể vẫn:

- Được producer publish nhưng message bị unroutable (một lỗi routing đang cần sửa).
- Được dùng qua alternate exchange, exchange-to-exchange bindings hoặc topology đang thay đổi.
- Là nơi ứng dụng mới sẽ bind queue khi release.
- Thuộc plugin/internal topology hoặc exchange mặc định (`""`, `amq.*`).

**Không xóa exchange hệ thống hay exchange không có consumer** theo một regex rộng. Exchange không trực tiếp có consumer; phải kiểm kê **bindings và publish activity** rồi ghép với owner.

### 6.3. DLX, retry queue và poison messages cần đánh dấu đặc biệt

Một queue có `consumers = 0` và `messages > 0` thường là dấu hiệu cần **khôi phục consumer hoặc xử lý DLQ**, không phải queue nên xóa. Xóa queue làm mất message chưa được xử lý. Purge xóa ready messages và cũng có thể phá hoại khả năng replay.

Cần hỏi:

1. Queue này được khai báo bởi service nào?
2. DLX/routing key của queue gốc có chuyển message sang đây không?
3. Tồn tại retention/TTL/chính sách xử lý poison message nào?
4. Thời điểm message cuối cùng vào queue và giá trị nghiệp vụ ra sao?
5. Có yêu cầu audit, reconciliation hoặc manual recovery không?

Quorum queue có thể có leader/replica trên nhiều node. **Không dùng trạng thái follower không có consumer** làm lý do xóa replica hay shrink quorum; thao tác membership thuộc runbook cluster riêng.

### 6.4. Vhost và quyền truy cập cũng cần inventory

```bash
rabbitmqctl list_vhosts
rabbitmqctl list_users

rabbitmqctl -p orders-prod list_permissions
rabbitmqctl -p orders-prod list_policies
rabbitmqctl -p orders-prod list_parameters
```

Tài khoản không có connection hôm nay có thể là **service account dự phòng** hoặc chỉ dùng trong job định kỳ. Runtime parameters có thể chứa **upstream URIs với credentials**, nên chỉ lưu bản redacted trong báo cáo. Không đưa toàn bộ `list_parameters`/definitions export vào chat, ticket công khai hoặc repository.

## 7. Management UI/HTTP API: kiểm kê có lọc và phân trang

Management plugin `rabbitmq_management` cho phép truy cập cluster-level data từ một node Management khỏe và tổng hợp số liệu từ các node khác. API HTTP thích hợp để điều tra/tạo snapshots thưa, còn Prometheus phù hợp lịch sử dài hạn.

### 7.1. Các endpoints quan trọng

| Endpoint | Phạm vi |
| --- | --- |
| `GET /api/connections` | Connections toàn cluster, có pagination |
| `GET /api/vhosts/{vhost}/connections` | Connections trong một vhost |
| `GET /api/channels` | Channels toàn cluster, có pagination |
| `GET /api/vhosts/{vhost}/channels` | Channels theo vhost |
| `GET /api/consumers/{vhost}` | Consumers của vhost |
| `GET /api/queues` | Danh sách queues, bản rút gọn |
| `GET /api/queues/{vhost}` | Queue details trong một vhost |
| `GET /api/queues/{vhost}/{queue}` | Một queue cụ thể |
| `GET /api/exchanges/{vhost}` | Exchanges trong vhost |
| `GET /api/bindings` | Bindings, cần phân trang/lọc hợp lý |
| `GET /api/definitions/{vhost}` | Export topology definitions của vhost, **không có messages** |
| `GET /api/parameters` | Runtime params; có thể chứa secret |
| `GET /api/federation-links` | Link Federation nếu dùng plugin |
| `GET /api/stream/connections/{vhost}` | Stream clients nếu plugin management hỗ trợ |

**URL phải percent-encode vhost và resource name.** Vhost mặc định `/` phải được mã hóa là `%2F`. Không truyền chuỗi chưa escape vào path HTTP API.

### 7.2. Ví dụ đọc API bằng credential đã được bảo vệ

Ví dụ dùng Bash trên máy quản trị, với tài khoản **monitoring/management có quyền tối thiểu** và một file `.netrc` đã có quyền đọc hạn chế. Không ghi username/password thật trong tài liệu:

```bash
# Ví dụ: API đã có HTTPS và được phép truy cập.
API="https://rmq-mgmt.internal:15671"
NETRC="/secure/path/rabbitmq-monitor.netrc"

# Lấy trang đầu 100 connections, không tải tất cả trong một request.
curl --fail --silent --show-error \
  --netrc-file "$NETRC" \
  "$API/api/connections?page=1&page_size=100&pagination=true"

# Vhost orders-prod: dùng API endpoint theo vhost
curl --fail --silent --show-error \
  --netrc-file "$NETRC" \
  "$API/api/vhosts/orders-prod/channels?page=1&page_size=100&pagination=true"

# Queue list bản rút gọn: giảm tải Management API trên cluster lớn
curl --fail --silent --show-error \
  --netrc-file "$NETRC" \
  "$API/api/queues?page=1&page_size=100&pagination=true&disable_stats=true&enable_queue_totals=true"
```

RabbitMQ HTTP API có pagination với `page`, `page_size` (mặc định 100, tối đa 500) và các bộ lọc. **Đọc hết các trang theo metadata phân trang** nếu mục tiêu là inventory toàn cluster; **đừng chỉ lưu page 1 rồi kết luận không còn queue khác**.

Nếu có kết quả dạng object với trường `items`, có thể dùng `jq`:

```bash
curl --fail --silent --show-error \
  --netrc-file "$NETRC" \
  "$API/api/connections?page=1&page_size=100&pagination=true" |
  jq -r '.items[] | [.name, .user, .vhost, .node, .state,
      (.client_properties.connection_name // "")] | @tsv'
```

**Chú ý:** pagination response shape và các trường cần được kiểm tra theo API version/đối tượng; ví dụ `jq` dùng cấu trúc phân trang có `items`. `client_properties.connection_name` là tùy chọn, khác trường `name` định danh TCP connection trong API. Không dùng `.items[]?` để "im lặng bỏ qua" nếu response không đúng schema. Khi thiếu trường hoặc lỗi HTTP, đánh dấu snapshot **incomplete**.

### 7.3. Vì sao không nên gọi API danh sách dày đặc?

Trên cluster có hàng chục nghìn connections/queues/channels, việc liên tục gọi `GET /api/connections`, `/api/channels`, `/api/queues/detailed` hoặc `/api/definitions` không phân trang tạo JSON lớn, làm tăng tải CPU/băng thông lên chính broker đang được giám sát.

Thực hành:

- Inventory chụp 1–2 lần theo runbook thay vì polling toàn bộ mỗi vài giây.
- Dùng endpoint **một resource** khi đã biết name/vhost.
- Sử dụng pagination `page_size=100` và giới hạn số lượng/trường trả về nếu API hỗ trợ.
- Giám sát lịch sử bằng `rabbitmq_prometheus` thay vì liên tục export Management objects.
- Phân biệt endpoint bị timeout vì broker quá tải với kết quả “không có đối tượng”.

### 7.4. Definitions export để đối soát, không phải backup message

`GET /api/definitions` hoặc `/api/definitions/{vhost}` cho biết exchanges, queues, bindings, users/permissions và policies/parameters tùy phạm vi. Nó **không export message contents**.

Không sử dụng definitions export như giải pháp khôi phục backlog sau khi xóa nhầm queue. Runtime parameters và user information trong export có thể **nhạy cảm**, phải đặt storage encryption, access controls và retention của artefact inventory.

## 8. Prometheus: lịch sử và churn, không phải chỉ snapshot

### 8.1. Scrape từng node và chọn metric families

RabbitMQ có plugin `rabbitmq_prometheus` với cổng mặc định `15692`. Scrape **từng node**, không chỉ một load balancer, vì connection/channel churn và RAM/FD là chỉ số **node-local**.

```bash
rabbitmq-plugins enable rabbitmq_prometheus
rabbitmq-diagnostics listeners

# Snapshot đầu ra metric trên node có quyền truy cập
curl --fail --silent http://rmq-a.internal:15692/metrics | head
```

Endpoint `/metrics/detailed` hỗ trợ chọn metric families, tránh response của mọi queue/connection. Ví dụ:

```text
/metrics/detailed?family=connection_churn_metrics
/metrics/detailed?family=queue_coarse_metrics&family=queue_consumer_count
/metrics/detailed?family=queue_coarse_metrics&family=queue_consumer_count&vhost=orders-prod
```

Metric từ `/metrics/detailed` dùng tiền tố **`rabbitmq_detailed_`**; đừng dùng query của `/metrics` rồi chờ cùng tên xuất hiện.

### 8.2. Metrics chính thức cho churn

RabbitMQ 4.4 tài liệu hóa nhóm `connection_churn_metrics`:

| Metric | Ý nghĩa |
| --- | --- |
| `rabbitmq_detailed_connections_opened_total` | Counter connections mở |
| `rabbitmq_detailed_connections_closed_total` | Counter connections đóng |
| `rabbitmq_detailed_channels_opened_total` | Counter channels mở |
| `rabbitmq_detailed_channels_closed_total` | Counter channels đóng |
| `rabbitmq_detailed_queues_declared_total` | Counter queue declarations |
| `rabbitmq_detailed_queues_created_total` | Counter queue creations |
| `rabbitmq_detailed_queues_deleted_total` | Counter queue deletions |

**Cực kỳ quan trọng:** `queues_declared_total` và `queues_created_total` khác nhau. Một ứng dụng gọi `queueDeclare` cùng tên ở mỗi request có thể làm **declaration rate** cao nhưng không tăng số lượng queue; một ứng dụng tạo queue theo request ID làm **created rate** cao.

PromQL minh họa (khi scrape đúng `connection_churn_metrics`):

```promql
# Connections mở mỗi giây, từng node
rate(rabbitmq_detailed_connections_opened_total[5m])

# Channels đóng mỗi giây, từng node
rate(rabbitmq_detailed_channels_closed_total[5m])

# Queue mới được tạo mỗi giây
rate(rabbitmq_detailed_queues_created_total[5m])

# Queue declarations nhưng có thể không tạo mới
rate(rabbitmq_detailed_queues_declared_total[5m])
```

Counters có thể reset sau node restart, cần dùng `rate`/`increase` phù hợp và liên kết với uptime/deployment. Đừng lấy chênh lệch trực tiếp qua restart rồi gọi đó là lượng tài nguyên bị đóng đột ngột.

### 8.3. Metric cho consumers và backlog

Tài liệu `/metrics/detailed` có nhóm `queue_consumer_count`:

```text
rabbitmq_detailed_queue_consumers
```

và `queue_coarse_metrics` chứa số message ready/unacked/total. Tên metric và labels phải kiểm tra trên endpoint đang chạy; tham khảo:

```promql
rabbitmq_detailed_queue_consumers{
  vhost="orders-prod",
  queue="orders.created.q"
}
```

**Cảnh báo:** một consumer bị biến mất trong vài phút có thể do deploy hoặc failover; nên kết hợp expected consumer count của deployment, queue backlog growth, ack rate và thời điểm maintenance. Không auto-delete một queue dựa trên Prometheus `queue_consumers == 0`.

### 8.4. Tạo dashboard kiểm kê theo nhóm

```text
RabbitMQ Resource Inventory Dashboard
├── Per-node connections active, opened/s, closed/s
├── Per-node channels active, opened/s, closed/s
├── Per-vhost queue counts và queue type distribution
├── Per-queue consumer count, ready/unacked, ack rate, age
├── Queue declared/s, created/s, deleted/s
├── Quorum leader/member health và stream state
├── Node memory/disk/FD/CPU, resource alarms
├── Federation/Shovel link status (nếu dùng)
└── Application owner map: service, deployment, queue names
```

Đây là dashboard phục vụ **ra quyết định**, không phải script tự xóa. Một queue không xuất hiện trong metrics do scrape bị thiếu hoặc exporter không bật family phù hợp **không** phải bằng chứng queue không còn tồn tại.

## 9. Phân loại ứng viên "không còn dùng" thay vì dọn theo số 0

### 9.1. Các dấu hiệu chỉ đủ để đưa vào danh sách xem xét

| Dấu hiệu | Giả thuyết | Phải kiểm chứng thêm |
| --- | --- | --- |
| Connection còn mở, gần như không send/receive | Idle pool hoặc ứng dụng treo | Thời gian, heartbeat, logs, scheduled jobs |
| Connection/channel opened/s và closed/s cùng cao | Churn do request-per-connection/channel | Code client, deploy/pool/cache, connection names |
| Channel count tăng không ngừng | Leak hoặc concurrency tăng | Number of pods, workload, cache settings |
| Queue `consumers = 0` trong nhiều giờ | App không chạy hoặc queue ít dùng | Cron, DLQ, retention, producer route |
| Queue `messages_ready = 0` và no consumers | Queue có thể rảnh | Publish history, future release, owner, dependencies |
| Exchange không có current binding | Có thể unused | Alternate exchange, pending integration, publish history |
| Queue tên `reply.<UUID>` tồn tại lâu | RPC queue không được cleanup | Exclusive/auto-delete, connection owner, x-expires |
| Có orphan policy/upstream parameter | Config drift | Regex match, federation links, shovel, operator-managed |
| User không có connections | Account dư thừa | Scheduled jobs, standby, external integrations |
| Queue/stream offline | **Sự cố cần khôi phục**, không phải unused | Cluster/quorum, node failure, persistence |

**Tư duy đúng:** `candidate != approved_to_delete`. Ít nhất hai giai đoạn quan sát, bao gồm chu kỳ batch/seasonality, và owner xác nhận trước retirement.

### 9.2. Nhãn phân loại gợi ý

```text
KEEP
  Có owner, traffic thực hoặc vai trò dữ liệu được xác minh.

INVESTIGATE
  Thiếu owner / không có traffic đủ dài / có dấu hiệu orphan.

DRAIN_AND_RETIRE
  Owner xác nhận ngừng dùng, không còn consumer/publisher,
  không còn message cần xử lý, đã có rollback plan.

BLOCKED
  Queue có backlog/DLQ, replica không khỏe, có policy liên quan
  hoặc còn producer/consumer mà chưa được xác minh.
```

Một queue `quorum` không có consumer nhưng giữ message để reconciliation phải đặt `KEEP` hoặc `BLOCKED` chứ không phải retired chỉ vì chưa có người đang consume.

## 10. Liên kết inventory với owner, deployment và thay đổi kiến trúc

RabbitMQ không tự biết sơ đồ trách nhiệm nghiệp vụ. Để kiểm kê có thể bảo trì, ứng dụng cần cung cấp **metadata để ghép**:

- `serviceName`, `environment`, `teamOwner` trong catalog/IaC của tổ chức.
- Connection name: `orders-api/publisher/pod-3`; không chứa secret/PII.
- RabbitMQ vhost/user riêng cho ứng dụng/nhóm tin cậy khi hợp lý.
- Queue/exchange/binding definitions trong Spring `@Bean`, Helm/Operator hoặc provisioning IaC.
- Runbooks: retention policy, DLX, replay strategy, traffic schedule, owner approval.
- Deployment history, feature flags và khách hàng/integration còn sử dụng.
- Kiểm tra **publishers**: có service nào vẫn phát vào exchange dù không còn consumer không?

### 10.1. Mẫu inventory có thể lưu thành bảng

| Cột | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Snapshot timestamp | `2026-11-28T07:00:00Z` | Thời điểm đo |
| Cluster / env | `rmq-orders-prod` | Tránh nhầm staging/production |
| Vhost | `orders-prod` | Namespace |
| Resource kind | `queue` | Queue/connection/channel/consumer/exchange/... |
| Name | `orders.created.dlq` | Tên thực |
| Owner / service | `payments-platform` | Người duyệt quyết định |
| Queue type / attributes | `quorum, durable` | Rủi ro lưu trữ/quorum |
| Current state | `consumers=0, messages=95` | Snapshot |
| Historical activity | `DLQ +20/24h` | Bằng chứng |
| Dependencies | `orders.created.q -> DLX` | Không xóa nhầm |
| Decision | `BLOCKED` | Kết luận |
| Review date / ticket | `review-2026-12-05` | Theo dõi thay đổi |

Để giảm công sức, có thể tự động **thu thập danh sách và gợi ý ứng viên**, nhưng **không auto-execute DELETE**. Cần timestamp, nguồn dữ liệu, độ đầy đủ và chênh lệch qua các lần kiểm kê.

### 10.2. Cách phát hiện ownership drift sau nâng cấp

Sau khi đổi service name, vhost hoặc queue naming convention, hãy đối chiếu topology đang chạy với infrastructure definitions mong đợi:

```text
EXPECTED (IaC/source)
  orders.events -> orders.created.q
  orders.created.q --DLX--> orders.failed.x -> orders.created.dlq

OBSERVED (RabbitMQ)
  orders.events -> orders.created.q
  orders.events -> legacy.orders.q   ?
  orders.created.q --DLX--> orders.failed.x -> orders.created.dlq

=> legacy.orders.q là ứng viên điều tra; không xóa nếu còn producer/consumer
   hoặc lưu message cần xử lý.
```

Metadata **không có trong IaC** có thể là dynamic queue hợp lệ, plugin-owned hoặc emergency resource. Đối soát cần allowlist/lifecycle category thay vì coi mọi resource ngoài Git là sai.

## 11. Quy trình dọn tài nguyên an toàn trong production

### 11.1. Giai đoạn 0 — Đặt quyền và phạm vi

- Chọn đúng cluster, vhost, resource name và owner; tránh lệnh `-p /` hoặc endpoint encoded sai.
- Chỉ dùng tài khoản **monitoring read-only** khi thu thập; cần quyền riêng và approval cho mutation.
- Kiểm tra cluster không mất quorum, không network partition và không có resource alarm khiến metrics sai lệch.
- Giới hạn cleanup trong maintenance/change window; chuẩn bị rollback/recreation topology và kế hoạch data recovery.
- Export definitions (sau khi kiểm soát secrets) để tham khảo topology, **không** coi đó là backup message.

### 11.2. Giai đoạn 1 — Thu thập bằng chứng theo chu kỳ

Ví dụ quy định nội bộ:

1. Chụp số queue/consumers/messages/rates tại T0.
2. Theo dõi ít nhất một chu kỳ nghiệp vụ (bao gồm cron/batch, weekend/month-end nếu có).
3. Xác nhận không còn publisher mới, consumer, retry/DLX routes, Federation/Shovel dependencies.
4. Kiểm tra số liệu ở **tất cả nodes**, không có node/API bị missing trong khoảng quan sát.
5. Gửi danh sách ứng viên cho owner và người chịu trách nhiệm dữ liệu.

Khoảng thời gian quan sát **không có một giá trị chuẩn chung**: queue batch cuối tháng có thể cần theo dõi hơn 30 ngày, trong khi reply queue tạm có lifecycle tính phút. Lựa chọn dựa trên business lifecycle.

### 11.3. Giai đoạn 2 — Tách traffic trước khi xóa topology

Một phương án an toàn với queue business cũ:

1. Gỡ routing/binding hoặc chuyển publisher sang queue mới theo migration plan, **tránh tạo thêm message mới** vào queue cũ.
2. Cho consumer xử lý hết backlog, hoặc chuyển/replay theo runbook đã được duyệt.
3. Đối soát event IDs và trạng thái nghiệp vụ.
4. Đợi `messages_ready = 0` **và** `messages_unacknowledged = 0` trong cửa sổ quan sát hợp lý.
5. Xác nhận queue không còn consumers, publisher routes, retry/DLX sources và owner chấp thuận.
6. Chỉ sau đó mới thực hiện thao tác retire; **không purge như cách dọn gọn**.

Thứ tự migration thay đổi theo topology; nếu queue được dùng để retry/DLQ, phải xử lý policy và dữ liệu trước khi gỡ binding. Đừng để một producer tiếp tục publish message vào exchange nhưng không còn queue match; cần theo dõi `mandatory/basic.return`, alternate exchange và publisher confirms.

### 11.4. Giai đoạn 3 — Conditional deletion và giới hạn của nó

RabbitMQ Management HTTP API hỗ trợ xóa queue có điều kiện:

```http
DELETE /api/queues/{vhost}/{name}?if-empty=true&if-unused=true
```

`if-empty` kiểm tra queue trống; `if-unused` kiểm tra không có consumer. Đây là **hàng rào kỹ thuật bổ sung**, không thay thế owner approval, dữ liệu lịch sử hay kiểm tra publisher routing.

**Cảnh báo quan trọng:**

- `messages = 0` ở một thời điểm không chứng minh sau đó không có message mới. Có **race** giữa lúc kiểm tra và thao tác xóa.
- Producer vẫn có thể khai báo lại queue nếu application auto declaration đang bật; việc xóa không giải quyết configuration drift.
- Xóa queue tác động đến bindings và topology, có thể gây unroutable messages ngay cả khi queue trống.
- Delete trên quorum queue/stream có thể xóa dữ liệu/replica state trên nhiều node; không xem là thao tác "free RAM" nhẹ nhàng.
- API trả lỗi hoặc resource đã biến mất phải được xử lý minh bạch trong change log, không bỏ qua bằng retries hàng loạt.

Trong tài liệu này **không cung cấp lệnh curl DELETE có thể copy chạy ngay** để giảm nguy cơ vô tình xóa. Quy trình thực hiện phải dùng công cụ change được duyệt, xác minh resource ID/vhost/owner và yêu cầu review của người vận hành.

### 11.5. Giai đoạn 4 — Verify và rollback

Sau thao tác:

- Kiểm tra queue/binding/exchange dự kiến đã thay đổi, không đụng resource khác.
- Quan sát publisher returns, confirms nack/timeout, consumer reconnect, DLQ/retry, business lag.
- Xác nhận vhost/users/policies không bị xóa nhầm.
- Nếu phát hiện producer còn dùng queue, rollback **routing/topology** có thể thực hiện, nhưng **message đã bị xóa không tự quay trở lại** chỉ bằng import definitions.
- Lưu biên bản thay đổi: ticket, approval, snapshot, hành động, kết quả, owner và bài học.

**Không gộp purge/delete queue, xóa user, xóa vhost và xóa policy trong một thao tác rộng**. Retire từng phần để cô lập tác động và có thể dừng sớm.

## 12. Queue tự hết hạn, auto-delete và exclusive: không dùng sai mục đích

### 12.1. Queue TTL khác message TTL

| Cơ chế | Điều gì hết hạn? | Phù hợp | Rủi ro |
| --- | --- | --- | --- |
| **Message TTL** `message-ttl` | Message nằm quá thời gian được phép trong queue | Event quá hạn, retry queue | Message hết hạn có thể mất hoặc DLX, không chứng minh business đã xử lý |
| **Queue TTL** `expires`/`x-expires` | **Queue** không được sử dụng trong khoảng thời gian chỉ định | Reply/temp queues không cần tồn tại lâu | Xóa toàn bộ queue và message nếu cấu hình sai |
| **`auto_delete=true`** | Queue sau khi đã có consumer, rồi consumer cuối cùng bị hủy/ngừng | Subscription tạm | Không phù hợp lưu backlog qua consumer offline |
| **`exclusive=true`** | Queue thuộc một connection, bị xóa khi connection đóng | Reply/session queue riêng | Không phù hợp cho nhiều consumer/services |
| **Durable business queue** | Không tự hết hạn nếu không cấu hình | Đơn hàng, DLQ, workflow | Cần lifecycle có owner, không dựa vào consumer count |

RabbitMQ queue TTL xét "unused" dựa trên không có consumers, không được redeclare gần đây và không có `basic.get` trong khoảng thời gian quy định. Nó **không** có nghĩa "queue không có message". Theo tài liệu, queue TTL thường phù hợp **transient classic queues**, và **streams không hỗ trợ queue expiration**.

### 12.2. Chỉ áp dụng `expires` cho nhóm tạm đã kiểm soát

Ví dụ **chỉ để thử trên staging**, policy queue TTL cho namespace reply queues có owner rõ ràng:

```bash
# TÁC ĐỘNG: policy này có thể làm các queue khớp regex tự bị xóa.
# Chỉ chạy trong STAGING với xác nhận của owner.
rabbitmqctl -p lab-vhost set_policy \
  expire-temp-replies '^reply\.temp\.' \
  '{"expires":1800000}' \
  --priority 10 --apply-to queues
```

`1800000` là **30 phút tính bằng millisecond**. Queue đang không được sử dụng đủ lâu có thể bị xóa; không bảo đảm RabbitMQ xóa đúng ngay mili-giây hết hạn. **Không đặt policy regex `.*`** trên vhost production vì có thể xóa cả durable queues/DLQs. Nếu resource đã có TTL/DLX policy khác, cần kiểm tra chính sách có hiệu lực và priority; RabbitMQ thường không hợp nhất nhiều user policies một cách tùy ý.

### 12.3. RPC: giảm queue churn ngay từ thiết kế

Một ứng dụng RPC tạo một exclusive reply queue mỗi HTTP request có thể tạo nhiều queue tạm thời, đặc biệt khi request timeout và cleanup lỗi. Cân nhắc:

- **Direct Reply-To (`amq.rabbitmq.reply-to`)** nếu chấp nhận reply **at-most-once** và requester cần retry/idempotency.
- Một reply queue tái sử dụng cho mỗi requester instance nếu business cần buffer.
- Queue tạm có server-generated name và expiry/lifecycle rõ.
- Giới hạn số RPC requests đồng thời, pending correlation IDs và client timeouts.

Không chuyển sang Direct Reply-To nếu yêu cầu nghiệp vụ đòi giữ reply bền qua mất connection. Quy trình inventory phải hiểu **ngữ nghĩa**, không đơn thuần giảm số queue.

## 13. Java/Spring AMQP: phòng ngừa orphan resources và leak

### 13.1. Connection/channel được reuse, topology khai báo ở startup

Các anti-pattern cần tìm trong ứng dụng:

```java
// ANTI-PATTERN: nếu chạy trong mỗi message/HTTP request:
Connection c = factory.newConnection();
Channel ch = c.createChannel();
ch.queueDeclare("orders.created.q", true, false, false, null);
ch.basicPublish("orders.events", "orders.created", null, payload);
// Dù có close ở cuối, per-message overhead rất lớn.
```

**Tối ưu thiết kế:**

- `ConnectionFactory` thuộc application lifecycle, kết nối dài hạn hoặc cache phù hợp.
- Channel theo worker hoặc qua Spring `CachingConnectionFactory`; **không chia sẻ một Java `Channel` cho nhiều threads publish đồng thời**.
- Queue/exchange/binding được khai báo lúc startup/provisioning, không tạo cho mỗi event.
- RabbitTemplate là bean được inject, không khởi tạo mỗi HTTP request.
- Publisher confirms và manual consumer acknowledgements vẫn bắt buộc theo yêu cầu reliability.
- Nếu ứng dụng reconnect, kiểm tra topology recovery không tạo consumer trùng hoặc queue động ngoài dự kiến.

### 13.2. Mẫu topology Spring AMQP có owner

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrdersAmqpTopology {
    @Bean
    TopicExchange ordersEventsExchange() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    Queue ordersCreatedQueue() {
        return QueueBuilder.durable("orders.created.q")
            .quorum()
            .build();
    }

    @Bean
    Binding ordersCreatedBinding(
            Queue ordersCreatedQueue, TopicExchange ordersEventsExchange) {
        return BindingBuilder.bind(ordersCreatedQueue)
            .to(ordersEventsExchange)
            .with("orders.created");
    }
}
```

Khi retire, phải **sửa/xóa topology bean và config của service owner** trước hoặc cùng lúc thay đổi broker; nếu không, Spring RabbitAdmin có thể **redeclare** queue khi application restart/reconnect. Không xóa queue trên broker rồi bỏ nguyên code khai báo.

Với queue type `quorum`, application phải quan tâm replica/quorum membership; không chuyển queue qua `classic` bằng cách redeclare cùng tên trong release mới.

### 13.3. Định danh service và theo dõi leak sau triển khai

Gắn tên connection theo `service/role/instance`, chọn vhost/user có owner rõ. Theo dõi:

```text
Kỳ vọng:
  5 pods × 2 connections/pod ≈ 10 connections ổn định
  5 pods × 8 concurrent channels/pod ≈ 40 channels hoạt động

Quan sát:
  connections tăng từ 10 -> 300 sau mỗi deploy
  channels tăng nhưng throughput không đổi
  channel opened/s >> channel closed/s trong nhiều giờ

=> Có thể là leak hoặc recovery loop; kiểm tra app lifecycle,
   không xóa nhầm resources để che dấu hiệu.
```

Spring `CachingConnectionFactory` có `channelCacheSize`: khi không đặt `channelCheckoutTimeout > 0`, đây chủ yếu là số **idle cached channels**, không phải hard cap tổng channel. Nếu timeout lớn hơn 0, nó có thể là giới hạn checkout. Đối chiếu phiên bản Spring AMQP đang dùng để không tinh chỉnh sai dẫn đến timeout.

## 14. Runbook: điều tra một queue nghi orphan

**Tình huống:** staging/production có queue `legacy.orders.q`, không có consumer, không có message hiện tại, có vẻ xuất hiện từ phiên bản ứng dụng cũ.

### Bước 1 — Snapshot toàn cảnh

```bash
rabbitmqctl -p orders-prod list_queues \
  name type state durable consumers messages_ready messages_unacknowledged

rabbitmqctl -p orders-prod list_bindings
rabbitmqctl -p orders-prod list_policies
rabbitmqctl -p orders-prod list_parameters

rabbitmq-diagnostics alarms
rabbitmqctl cluster_status
```

**Tạm thời kết luận:** đây là **ứng viên** vì hiện không có consumers/messages; **chưa có bằng chứng không còn publisher hoặc batch user**.

### Bước 2 — Tìm mọi đường message liên quan

- Có binding nào từ `orders.events` hoặc alternate exchange tới `legacy.orders.q` không?
- Queue có phải DLQ/backup/retry target của hệ thống cũ không?
- Có stream/federation/shovel bridge kéo từ queue đó không?
- Source code/config/IaC nào còn khai báo queue này khi startup?
- Có user service nào còn quyền và các scheduled jobs chưa được kiểm kê?

### Bước 3 — Quan sát qua đủ chu kỳ

Theo dõi trong thời gian phù hợp (ví dụ một chu kỳ batch), bao gồm queue publish/deliver/ack history, application logs và deployments. Đánh dấu inventory với timestamp và owner. Nếu không có metric vì exporter thiếu, báo **evidence incomplete**, không suy ra zero traffic.

### Bước 4 — Chốt owner và kế hoạch xử lý

Nếu owner xác nhận retire:

1. Ngừng publisher/route vào queue cũ và cập nhật app topology definitions.
2. Kiểm tra lại queue empty/unacked zero và không có business state phải replay.
3. Dọn binding/resource qua change được duyệt, có kiểm soát điều kiện delete.
4. Theo dõi sau thay đổi và đối soát publisher returns/unroutable messages.
5. Giữ ticket/rollback topology và bản export definitions được bảo vệ.

Nếu owner không xác định hoặc queue có dữ liệu cần giữ: **không xóa**; đánh dấu `INVESTIGATE` hoặc `BLOCKED`, escalation.

### Bước 5 — Đánh giá kết quả

| Trước cleanup | Sau cleanup kỳ vọng |
| --- | --- |
| Queue vẫn tồn tại, consumer=0 | Resource không còn nếu owner đã duyệt |
| App có code tạo queue cũ | App config đã bỏ declaration/binding tương ứng |
| Binding route còn chỉ tới queue cũ | Routing đã chuyển theo kế hoạch; không mất sự kiện |
| Inventory chưa có owner | Owner/chủ dữ liệu được ghi nhận |
| Không có rollback plan | Có cách recreate topology và kế hoạch phục hồi dữ liệu từ nguồn độc lập nếu cần |

Thành công không được đo chỉ bằng `queue_count giảm` mà còn bằng **message flow và nghiệp vụ không bị ảnh hưởng**.

## 15. Bảng đối chiếu nhanh các tình huống vận hành

| Hiện tượng | Đừng kết luận vội | Hành động hợp lý |
| --- | --- | --- |
| Nhiều TCP connections đến node A | Connection leak | So với số app replicas, MQTT clients, pools và churn |
| Không có consumers lúc 02:00 | Queue không dùng | Kiểm tra cron/batch, DLQ, standby và event schedule |
| Queue có 0 messages | Có thể xóa | Kiểm tra publishers, bindings, DLX, owner và lịch sử |
| Queue `state = down` | Queue rác | Phục hồi node/replica/leader trước |
| Channel `consumer_count = 0` | Channel rác | Có thể là publisher confirm channel |
| `queues_declared_total` tăng nhanh | Nhiều queue mới | Kiểm tra `queues_created_total`; có thể chỉ redeclare |
| CPU/FD cao khi connection count ít | Chắc broker bị lỗi | Churn cao có thể tiêu tốn TCP/TLS/OS resources |
| Một vhost ít traffic | Xóa vhost | Kiểm tra user/permissions, scheduled integrations và queue data |
| Exchange không có binding | Không dùng | Kiểm tra route history, alternate exchange và release đang chuẩn bị |
| Definitions export thành công | Đã backup data | Export chỉ topology; **không chứa messages** |
| Auto-delete queue vẫn tồn tại | Plugin bị lỗi | Kiểm tra đã từng có consumer và lifecycle thật; cân nhắc queue TTL phù hợp |
| Sau cleanup queue quay lại | RabbitMQ tự lỗi | Spring RabbitAdmin/Java topology recovery/IaC vẫn redeclare |
| API trả danh sách trống | Cluster hết tài nguyên | Kiểm tra vhost URL encoding, pagination, permission và node availability |

## 16. Thực hành staging và câu hỏi kiểm tra

### 16.1. Bài thực hành có thể lặp lại

Tạo một môi trường staging riêng với:

- Một exchange `lab.events` và hai queues `lab.active.q`, `lab.batch.q`.
- Consumer Spring AMQP chạy liên tục ở queue active; batch consumer chỉ chạy khi chủ động bật.
- Một publisher dùng `RabbitTemplate` và publisher confirms.
- Một reply/temp queue được tạo bởi RPC lab với lifecycle phù hợp.
- Prometheus plugin `connection_churn_metrics`, `queue_coarse_metrics` và `queue_consumer_count` được scrape từng node.

**Bước thực hiện:**

1. Thu thập baseline bằng `list_connections`, `list_channels`, `list_consumers` và `list_queues`.
2. Tạo một publisher Java dùng connection/channel reuse; đo opened/s và closed/s ở trạng thái ổn định.
3. Trong lab nhỏ, cố ý chạy code tạo connection/channel per message để thấy churn tăng, rồi dừng workload và kiểm tra tài nguyên quay về baseline.
4. Tắt batch consumer; quan sát `lab.batch.q` có `consumers=0` nhưng **không** gọi nó là orphan.
5. Chạy batch consumer, kiểm tra message được xử lý và ack, chứng minh snapshot ban đầu không đủ để xóa queue.
6. Tạo queue tạm có `x-expires` hợp lý rồi kiểm tra nó bị cleanup sau khi thực sự không dùng, không đụng queue durable.
7. Điền inventory với owner/decision/evidence, thực hiện review cleanup trên **staging**, verify message flow sau thay đổi.

**Tiêu chí đạt:** snapshot đầy đủ theo vhost/node, Prometheus churn được giải thích, không có queue business bị xóa nhầm, thay đổi có owner và dấu vết kiểm chứng.

### 16.2. Câu hỏi tự kiểm tra

**Câu 1.** `rabbitmqctl list_connections` chạy trên node A có đủ để biết mọi connection của cluster ba node không?

> **Không.** Đây là danh sách của node được hỏi. Kiểm tra A/B/C hoặc dùng Management API cluster-level, phân biệt non-AMQP/stream protocol theo plugin.

**Câu 2.** Queue `orders.created.dlq` có 95 messages, `consumers=0`. Có nên xóa để giảm queue count?

> **Không.** Đây có thể là DLQ chứa dữ liệu cần điều tra/replay; cần owner, retention và kế hoạch xử lý message.

**Câu 3.** Connection count trung bình chỉ 10 nhưng `connections_opened/s=1.000` và `connections_closed/s=1.000`. Điều gì đáng nghi?

> **High connection churn**, có thể có code tạo connection ngắn hạn trên hot path; đừng chỉ nhìn active count thấp để kết luận khỏe.

**Câu 4.** `channels_opened/s` tăng, `consumer_count=0` trên phần lớn channels. Có thể đóng hết không?

> **Không.** Đó có thể là publisher channels. Kiểm tra confirm mode, pending/unconfirmed messages, owner và churn/leak trước.

**Câu 5.** Metric `rabbitmq_detailed_queues_declared_total` tăng nhưng `...queues_created_total` không tăng đáng kể. Vì sao?

> Có thể ứng dụng redeclare queue đã tồn tại liên tục. Declaration hợp lệ không tự tạo thêm queue, nhưng vẫn tốn thao tác metadata/protocol.

**Câu 6.** Queue trống và không có consumer. `DELETE ...?if-empty=true&if-unused=true` đã đủ đảm bảo không ảnh hưởng gì chưa?

> **Chưa.** Producer có thể publish tới queue sau snapshot; binding/producer vẫn phụ thuộc. Phải xác nhận owner, routing, lịch sử và migration trước khi xóa.

**Câu 7.** Queue TTL `expires` có giống message TTL `message-ttl` không?

> **Không.** `expires` có thể xóa chính queue khi không được sử dụng đủ lâu; message TTL chỉ làm message hết hạn theo thời gian giữ trong queue.

**Câu 8.** Sau khi xóa queue cũ, Spring service restart và queue xuất hiện lại. Nguyên nhân khả dĩ?

> Topology bean, `RabbitAdmin`, Java topology recovery hoặc IaC còn khai báo queue. Phải retire ở **source of truth** trước khi xóa trên broker.

**Câu 9.** Có thể dùng `GET /api/definitions` để backup message đã nằm trong queue trước khi xóa không?

> **Không.** Definitions export là topology/config, không chứa message bodies/backlog.

**Câu 10.** Queue `state=down` và `messages=0` vì leader node offline. Có được gắn nhãn unused không?

> **Không.** Số liệu có thể không khả dụng vì queue offline. Cần phục hồi node/quorum và kiểm tra inventory lại.

**Câu 11.** Tại sao `rabbitmq_detailed_queue_consumers=0` không đủ để xóa queue?

> Consumer có thể chạy theo lịch; queue có thể là DLQ/retry, standby hoặc stream topology có lifecycle riêng. Cần lịch sử hoạt động và owner xác nhận.

**Câu 12.** Vì sao không nên scrape `/api/queues/detailed` mỗi vài giây trên một cluster rất lớn?

> Response chứa nhiều thông tin per-object, tốn CPU/băng thông. Dùng Prometheus cho time series, API có pagination/filter để chụp inventory thưa.

## Tài liệu tham khảo

- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): chiến lược quan sát broker/node, Management API và phương pháp xác định anti-pattern.
- [RabbitMQ — Connections](https://www.rabbitmq.com/docs/connections): connection lifetime, connection churn, client names, memory/FD implications.
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels): channel ownership, churn, leaks, state và CLI inspection.
- [RabbitMQ — rabbitmqctl](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `list_connections`, `list_channels`, `list_consumers`, `list_queues`, `list_exchanges`, `list_bindings` và queue filters.
- [RabbitMQ — HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference): paginated inventory endpoints, conditional deletion và definitions export.
- [RabbitMQ — Management Plugin](https://www.rabbitmq.com/docs/management): cluster-level Management UI/API, quyền và monitoring overhead.
- [RabbitMQ — Monitoring with Prometheus/Grafana](https://www.rabbitmq.com/docs/prometheus): metric families `connection_churn_metrics`, `queue_consumer_count` và `/metrics/detailed`.
- [RabbitMQ — TTL and Expiration](https://www.rabbitmq.com/docs/ttl): queue expiration vs message expiration, `x-expires` và chính sách cleanup.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): durable/exclusive/auto-delete, property equivalence, server-named queues và quorum.
- [RabbitMQ — Direct Reply-To](https://www.rabbitmq.com/docs/direct-reply-to): RPC reply queues và giới hạn của pseudo-queue.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): priority, queue TTL, operator policies và cấu hình có hiệu lực.
- [Spring AMQP — Connections](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory`, quản lý channel và Spring RabbitAdmin.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): an toàn dữ liệu khi channel/connection bị đóng hoặc message redelivery.

**Ghi nhớ:** **kiểm kê** là bước tạo bằng chứng, không phải lệnh xóa. Connection/channel cần được xem theo **node và churn**; consumers/queues cần được xem theo **vhost, lịch nghiệp vụ và dữ liệu tồn đọng**; exchanges/bindings/policies cần được đối chiếu với **owner và topology nguồn**. Chỉ retire tài nguyên khi mọi phụ thuộc đã được xác minh, message được xử lý hoặc lưu theo kế hoạch, có approval và đã kiểm chứng rollback.
