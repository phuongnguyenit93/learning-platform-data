# Management UI, HTTP API và công cụ dòng lệnh

> **Chương:** Kiến trúc và giao thức  
> **Phạm vi:** RabbitMQ, Management plugin, HTTP API, `rabbitmqadmin` v2, `rabbitmqctl`, `rabbitmq-diagnostics`, `rabbitmq-plugins`, `rabbitmq-queues`, `rabbitmq-streams` và các kỹ thuật quan sát/điều tra khi ứng dụng dùng Java hoặc Spring AMQP.  
> **Đối tượng:** Developer, QA, SRE và người quản trị cần hiểu các công cụ **đi vào RabbitMQ qua đường nào**, được phép xem/thay đổi những gì, và tại sao công cụ quản trị **không thay thế** giao thức truyền message.

## 1. Ba lối tiếp cận RabbitMQ: data plane, management plane và node CLI

Một cụm RabbitMQ vừa chuyển message cho ứng dụng vừa cho phép con người và automation quan sát hoặc thay đổi cấu hình. Cần tách các đường truy cập này ngay từ đầu.

```mermaid
flowchart TB
    APP["Java / Spring AMQP publisher và consumer"] -->|"AMQP 0-9-1 TCP 5672 / TLS 5671"| B[("RabbitMQ broker")]
    UI["Browser Management UI"] -->|"HTTP(S) 15672 / 15671"| M["rabbitmq_management plugin HTTP API"]
    CURL["curl / automation / rabbitmqadmin v2"] -->|"HTTP(S) 15672 / 15671"| M
    M -->|"Thông tin cluster và thao tác quản trị"| B
    CLI["rabbitmqctl / diagnostics / queues / plugins"] -->|"Erlang distribution + cookie"| N["Erlang node runtime"]
    N --- B
    PROM["Prometheus scraper"] -->|"HTTP 15692 nếu bật plugin"| MET["rabbitmq_prometheus"]
    MET --- B
```

- **Data plane:** AMQP 0-9-1 (thông dụng ở Java/Spring), AMQP 1.0, stream protocol, MQTT/STOMP khi plugin tương ứng được bật. Đây là đường có semantics publish, consumer delivery, publisher confirms và acknowledgements.
- **Management plane:** Management UI là **ứng dụng web** dựa trên HTTP API; các thao tác xem queue, connections, policies hay users được chuyển thành lời gọi HTTP tới management plugin.
- **Node/Erlang CLI plane:** `rabbitmqctl`, `rabbitmq-diagnostics` và một số tiện ích khác liên lạc trực tiếp tới **Erlang node** qua distribution, dùng **Erlang cookie**. Chúng không “đăng nhập HTTP API” bằng RabbitMQ username/password.
- **Telemetry plane:** Prometheus plugin cung cấp endpoint metrics chuyên dụng; thích hợp hơn Management API khi lưu chuỗi thời gian lâu dài.

**Sai lầm phổ biến:** Thấy port `15672` mở rồi cho Java `ConnectionFactory` kết nối vào đó. Port quản trị **không nhận AMQP**; ứng dụng AMQP phải tới `5672`/`5671` hoặc listener AMQP thực đã cấu hình. Ngược lại, HTTP `GET /api/queues` không phải `basic.consume` và không tạo consumer AMQP.

## 2. Chọn đúng công cụ cho nhiệm vụ

| Nhiệm vụ | Công cụ phù hợp | Không nên dùng |
| --- | --- | --- |
| Xem queue Ready/Unacked nhanh | UI, HTTP GET queue cụ thể, `rabbitmqctl list_queues` | `purge_queue` để “xem số” |
| Xem exchange, binding, vhost, policy | UI, HTTP API, `rabbitmqadmin` v2 | Client publish test trên production nếu không có quyền |
| Xem Erlang VM, alarms, listener ports | `rabbitmq-diagnostics` | Đánh giá chỉ từ UI có thể đang lỗi |
| Liệt kê channels/connections, consumer tags | `rabbitmqctl` hoặc UI/API | Chỉ nhìn số consumers tổng |
| Kiểm tra cluster nodes/partitions | `rabbitmqctl cluster_status`, diagnostics, API nodes | Coi một HTTP 200 là cluster khỏe |
| Kiểm tra quorum members/leader | `rabbitmq-queues quorum_status` | Coi số node running là đủ cho từng queue |
| Điều tra streams | `rabbitmq-streams`, stream-specific views | Giả định stream giống classic queue |
| Bật/tắt plugin | `rabbitmq-plugins` với change approval | Chạy HTTP request tùy ý để quản lý Erlang runtime |
| Tự động hóa topology/policy | IaC/Topology Operator, HTTP API, `rabbitmqadmin` v2 | Nhấp UI thủ công để tái tạo production |
| Lưu metrics dài hạn và alerting | `rabbitmq_prometheus` + Prometheus/Grafana | Poll `GET /api/queues` toàn cluster mỗi giây |
| Gửi/nhận message nghiệp vụ | RabbitMQ Java Client / Spring AMQP / stream client | Dùng HTTP `publish`/`get` như đường messaging chính |
| Emergency node recovery/upgrade | Runbook, `rabbitmq-upgrade`, CLI theo version | Random reset/stop/delete từ UI |

Sự khác biệt chính là **giao thức, định danh xác thực và tác động**. `rabbitmqadmin` v2 là **HTTP API client**; `rabbitmqctl` là **Erlang node CLI**. Hai lệnh dù cùng “list queues” không vì vậy có cùng đường đi, quyền hạn hay failure mode.

## 3. Management plugin: cách bật và port giao tiếp

Management UI và HTTP API cùng do plugin `rabbitmq_management` cung cấp. Plugin nằm trong RabbitMQ distribution nhưng phải được bật khi triển khai chưa bật sẵn; official Docker image tag `-management` thường đã bật sẵn.

### 3.1. Bật plugin (chỉ trên node/lab được quản lý)

```bash
# LỆNH CÓ THAY ĐỔI TRẠNG THÁI PLUGIN — chỉ khi được phép.
rabbitmq-plugins enable rabbitmq_management

# READ-ONLY: xác minh plugin đã bật.
rabbitmq-plugins list -e
rabbitmq-diagnostics -s listeners
```

Theo hướng dẫn RabbitMQ, việc bật management plugin có thể thực hiện trực tuyến, **không cần restart node**. Với cấu hình nhiều nodes, cách bật plugin và deployment cần thống nhất, không cấu hình một node rồi mặc định mọi node đều được cấp endpoint management.

### 3.2. Những cổng cần phân biệt

| Cổng mặc định | Vai trò | Điều kiện |
| --- | --- | --- |
| `5672` | AMQP 0-9-1 không TLS | Listener AMQP được bật |
| `5671` | AMQP 0-9-1 TLS | Listener TLS được cấu hình |
| `15672` | Management UI + HTTP API | Management plugin HTTP listener |
| `15671` | Management UI + HTTP API qua HTTPS | Management HTTPS listener được cấu hình |
| `15692` | Prometheus HTTP metrics | Prometheus plugin |
| `15691` | Prometheus HTTPS metrics | Prometheus TLS listener |
| `4369` | Erlang EPMD cho cluster/CLI | Mạng vận hành phù hợp |
| `25672` | Erlang distribution giữa các nodes/CLI | Theo cấu hình distribution port |
| `35672–35682` | Dải port phía CLI client (mặc định) | Có thể thay đổi theo distribution port |

Không phải mọi cổng đều được mở ở mọi hệ thống. Không tự mở `25672` hoặc `4369` ra public Internet chỉ vì CLI không kết nối được. Erlang distribution là đường nhạy cảm, thường chỉ nằm trong trusted management/cluster network.

### 3.3. Ví dụ cấu hình listener HTTP trên loopback

```ini
# rabbitmq.conf — ví dụ môi trường test trên một host.
management.tcp.ip = 127.0.0.1
management.tcp.port = 15672
```

Với production, thường chọn **HTTPS và ingress/proxy/ACL** giới hạn quản trị thay vì mở HTTP ra mọi interface. Ví dụ minh họa cấu hình TLS của management plugin:

```ini
# Giá trị đường dẫn chỉ minh họa; file thực phải tồn tại.
management.ssl.port = 15671
management.ssl.cacertfile = /etc/rabbitmq/tls/ca.pem
management.ssl.certfile = /etc/rabbitmq/tls/server.pem
management.ssl.keyfile = /etc/rabbitmq/tls/server.key

# Nếu chỉ cần HTTPS, không cấu hình HTTP listener public.
# Cách vô hiệu hóa listener HTTP tùy config/version và deployment.
```

Cần chứng chỉ có SAN đúng hostname, file permission phù hợp, TLS policy kiểm chứng và reverse proxy không làm mất `%2F` khi API truy vấn default vhost. Không copy các lệnh này vào production mà bỏ qua cấu hình hiện tại hoặc quá trình cấp phát cert.

### 3.4. Management UI là HTTP client, không phải single source of truth cho HA

Trong cluster, management plugin trên một node có thể thu thập/đại diện số liệu từ nodes khác; một HTTP API endpoint có thể phục vụ **thông tin toàn cluster**, nhưng điều đó không có nghĩa mọi member đều khỏe. Khi một node/partition lỗi, API có thể trả dữ liệu thiếu/trễ hoặc timeout. Luôn kiểm tra cluster membership, quorum từng queue và application message flow.

## 4. Lab cô lập để thử UI, API và CLI

Bài học có thể thực hành bằng Docker trên máy phát triển. Ví dụ `compose.yaml`:

```yaml
services:
  rabbitmq:
    image: rabbitmq:4.4.1-management
    hostname: rabbitmq-mgmt-lab
    container_name: rabbitmq-mgmt-lab
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
      - "127.0.0.1:15692:15692"
    environment:
      RABBITMQ_DEFAULT_USER: labadmin
      RABBITMQ_DEFAULT_PASS: labpass
      RABBITMQ_DEFAULT_VHOST: "/"
    volumes:
      - rabbitmq_mgmt_lab_data:/var/lib/rabbitmq
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
      interval: 10s
      timeout: 5s
      retries: 12

volumes:
  rabbitmq_mgmt_lab_data:
```

Đây là **lab**, không phải cấu hình production: HTTP/AMQP plaintext, tài khoản minh họa, một broker không HA, không cấu hình TLS/cert/backup/limit. Port được bind `127.0.0.1` để tránh truy cập ngoài host. Trên máy Docker remote, loopback là **của Docker host**; dùng VPN/SSH tunnel khi cần xem từ máy khác, không expose trực tiếp.

### 4.1. Khởi động và kiểm tra

```bash
docker compose up -d
docker compose ps
docker exec rabbitmq-mgmt-lab rabbitmq-diagnostics -q ping
docker exec rabbitmq-mgmt-lab rabbitmq-plugins list -e
docker exec rabbitmq-mgmt-lab rabbitmq-diagnostics -s listeners
```

Mở `http://127.0.0.1:15672`, đăng nhập `labadmin/labpass`. Nếu port bị chiếm, đổi host-side port mapping của **lab này**; không dừng RabbitMQ khác đang chạy nếu chưa xác minh chủ sở hữu.

### 4.2. Dừng lab khác với xóa toàn bộ dữ liệu

```bash
docker compose down
```

Lệnh trên giữ named volume theo mặc định. Chỉ với project lab disposable, khi chắc chắn mọi message đều là dữ liệu test, mới cân nhắc:

```bash
# DESTRUCTIVE — KHÔNG dùng với dữ liệu thật.
docker compose down -v
```

`down -v` xóa named volume chứa message store và definitions. Không dùng lệnh này để chữa API 401, plugin lỗi hoặc RabbitMQ không start.

## 5. Khám phá Management UI theo luồng của message

Một cách học UI hiệu quả là đi từ **toàn cụm → vhost → exchange → queue → consumer/connection → node** thay vì chỉ nhìn trang Overview.

### 5.1. Overview

Trang tổng quan thường hiển thị số connections/channels/queues/consumers, tổng Ready/Unacked, publish/deliver/ACK rates và node information. Hãy đọc cùng cửa sổ thời gian, vì:

- `Ready` là số message chưa giao.
- `Unacked` là số delivery đã giao với manual acknowledgement nhưng chưa được broker ghi nhận ACK/NACK/reject.
- `messages = Ready + Unacked` ở scope phù hợp.
- `publish/s` không phải `consumer ACK/s`.
- `consumer count` cao không bảo đảm business success cao; workers có thể đang kẹt database.

### 5.2. Queues and Streams

Mở queue để xem `type` (classic/quorum/stream), `durable`, arguments, consumer count, messages Ready/Unacked và rates. Khi queue có DLX, đọc `x-dead-letter-exchange`, `x-dead-letter-routing-key` hoặc effective policy. Với quorum queue, muốn đánh giá khả năng chịu lỗi cần nhìn **members, leader, quorum health**, không kết luận an toàn chỉ vì Ready nhỏ.

**Cẩn trọng:** Nút **Get messages** trong UI thực hiện thao tác **consume**, không phải đọc không tác động. Tùy ack mode, nó có thể loại message hoặc requeue và thay đổi trạng thái/ordering. Không “xem thử payload” trên production mà không có quyền và runbook.

### 5.3. Exchanges và Bindings

Mở exchange để xem `type` và bindings. Ví dụ producer gửi đến topic exchange `orders.events` với routing key `orders.created` nhưng queue `orders.work` chỉ được bind bằng `payments.*`: message có thể **unroutable**. Nếu publisher dùng `mandatory=true`, nhận `basic.return`; publisher confirm ACK vẫn có thể xuất hiện vì broker đã xử lý publish nhưng không route tới queue.

UI có thể giúp phát hiện binding/routing sai; **không** chứng minh business DB đã commit.

### 5.4. Connections, Channels và Consumers

- **Connection:** TCP socket từ Java/Spring tới broker, client-provided name, vhost, peer address, channels, negotiated heartbeat.
- **Channel:** Logical multiplexing bên trong connection; delivery tags thuộc channel.
- **Consumer:** Subscription trên một queue với consumer tag, prefetch, ACK mode, channel.

Nếu `Unacked` tăng, map queue → consumers/channels → connections → service/Pod/JVM; đừng tăng prefetch hoặc restart tất cả Pods ngay. Đóng connection qua UI là **thao tác có ảnh hưởng**: mọi unacked delivery trên connection đó có thể được requeue/redeliver, gây duplicate business effects nếu idempotency thiếu.

### 5.5. Admin: users, vhosts, policies và limits

Admin views cho phép quản lý resources tùy role, nhưng không phải mọi người đăng nhập UI đều có quyền này. Trước khi sửa policy, xác minh queue nào bị match regex, priority, node/version hỗ trợ và có rollback plan. Không tự `Delete queue`, `Purge` hoặc thay permissions nhằm làm một màn hình trông “sạch”.

## 6. HTTP API: cấu trúc URI và các phương thức

Management plugin công bố REST-like HTTP API ở `/api`. Nó dùng HTTP semantics và quyền của RabbitMQ user, không phải giao thức AMQP.

### 6.1. HTTP method khác nhau về tác động

| Method / endpoint | Ý nghĩa | Tác động |
| --- | --- | --- |
| `GET /api/overview` | Thông tin tổng quan | Đọc |
| `GET /api/nodes` | Danh sách và metrics nodes | Đọc |
| `GET /api/vhosts` | Liệt kê virtual hosts | Đọc |
| `GET /api/queues/{vhost}/{name}` | Metrics/metadata một queue | Đọc |
| `GET /api/exchanges/{vhost}/{name}` | Metadata một exchange | Đọc |
| `GET /api/bindings/{vhost}` | Bindings trong vhost | Đọc |
| `GET /api/connections` | Connections | Đọc, có thể nhiều dữ liệu |
| `GET /api/consumers/{vhost}` | Consumers trong vhost | Đọc |
| `GET /api/definitions` | Export schema definitions | Đọc nhưng có metadata/credential hash nhạy cảm |
| `PUT /api/queues/{vhost}/{name}` | Khai báo queue | **Thay đổi** |
| `PUT /api/exchanges/{vhost}/{name}` | Khai báo exchange | **Thay đổi** |
| `POST /api/queues/{vhost}/{name}/get` | Lấy message khỏi queue | **Consume message** |
| `DELETE /api/queues/{vhost}/{name}/contents` | Purge Ready messages | **Phá dữ liệu Ready** |
| `DELETE /api/queues/{vhost}/{name}` | Xóa queue | **Phá dữ liệu queue** |
| `DELETE /api/connections/{name}` | Đóng connection | **Cắt client connections** |

Một endpoint có chữ “get” ở cuối đường dẫn không có nghĩa là HTTP **GET**. `POST /get` làm thay đổi trạng thái delivery, nên **không phải truy vấn read-only**.

### 6.2. URL encode vhost mặc định

Default RabbitMQ vhost có tên `/`, phải URL-encode thành `%2F` khi làm path parameter:

```text
Vhost tên:     /
URL path:      /api/queues/%2F/lab.orders.work

Vhost tên:     customer-a
URL path:      /api/queues/customer-a/lab.orders.work
```

Queue name chứa dấu `/`, `#`, `%` hoặc ký tự khác trong path cũng phải percent-encode **đúng từng path segment**. Đừng nối input từ user trực tiếp thành URL path chưa escape; khi dùng proxy, đảm bảo proxy không tự decode/rewrite `%2F` gây HTTP 404.

### 6.3. Headers, auth và HTTP status codes

Một lời gọi HTTP API thường có `Accept: application/json` và Basic Auth hoặc auth scheme được triển khai hỗ trợ. Trên lab có thể dùng `curl -u`, nhưng production phải dùng **HTTPS và secrets**.

| HTTP status | Khả năng | Hướng điều tra |
| --- | --- | --- |
| `200` | Đọc thành công | Kiểm tra JSON body, scope/vhost |
| `201`/`204` | Resource đã tạo/xóa/cập nhật tùy endpoint | Không suy mọi endpoint đều cùng status |
| `400` | JSON/input không hợp lệ | Kiểm tra schema, URL encoding |
| `401` | Không xác thực | Credential/auth backend, TLS/proxy |
| `403` | Thiếu quyền | User tags, vhost permissions, resource regex |
| `404` | Sai path/vhost/resource hoặc policy ẩn resource | So URL/vhost, plugin, existence |
| `405` | HTTP method sai | Đối chiếu HTTP API reference |
| `409`/`412` | Conflict/conditional precondition tùy endpoint | Kiểm tra topology/expected state |
| `429`/`503`/`5xx` | Rate/overload/proxy/broker issue theo triển khai | Retry có backoff, health metrics |

Không lập trình `curl --insecure`/`-k` để chữa lỗi TLS trong production; cần sửa CA/trust/hostname. Body từ HTTP API có thể bao gồm user names, vhost, addresses, resource names nên tránh đưa thẳng ra public logs.

## 7. Gọi HTTP API read-only bằng curl

Trong lab Docker ở mục 4, mọi ví dụ dùng `127.0.0.1:15672` và user `labadmin`. Để tránh đưa password vào history, dùng `-u labadmin` và nhập password khi curl yêu cầu; ở ví dụ tự động hóa hãy dùng secret store/credential helper.

### 7.1. Đọc Overview, nodes và vhosts

```bash
# READ-ONLY: curl sẽ yêu cầu password của labadmin.
curl --fail --silent --show-error \
  --user labadmin \
  -H 'Accept: application/json' \
  'http://127.0.0.1:15672/api/overview'

curl --fail --silent --show-error \
  --user labadmin \
  'http://127.0.0.1:15672/api/nodes'

curl --fail --silent --show-error \
  --user labadmin \
  'http://127.0.0.1:15672/api/vhosts'
```

Khi dùng Bash, `\` là ký tự nối dòng. Trên PowerShell 5.1, nên viết lệnh trên **một dòng** hoặc dùng `curl.exe` thay vì alias `curl` của PowerShell; trên Windows, cách truyền credential có thể khác theo shell.

### 7.2. Đọc **một queue cụ thể** thay vì lấy toàn bộ queue

```bash
# Kết quả 404 nếu lab.orders.work chưa được tạo.
curl --fail --silent --show-error \
  --user labadmin \
  'http://127.0.0.1:15672/api/queues/%2F/lab.orders.work'
```

Những trường JSON nên xem:

| Field | Giá trị/ý nghĩa | Tránh suy diễn |
| --- | --- | --- |
| `name`, `vhost`, `type` | Queue identity và queue type | Tên giống nhau khác vhost là queue khác |
| `durable`, `arguments` | Topology/optional args | Durable không tự có quorum replicas |
| `policy`, `operator_policy` | Policy có hiệu lực (nếu có) | Không suy chỉ nhìn client x-arguments |
| `messages_ready` | Message đang sẵn sàng giao | Không bao gồm Unacked |
| `messages_unacknowledged` | Delivery đã giao, chưa ACK | Không có nghĩa worker đang chạy CPU |
| `messages` | Tổng Ready + Unacked | Không phải số business events duy nhất |
| `consumers` | Consumer subscriptions | Không chứng minh application healthy |
| `message_stats` | Counters/rates theo hoạt động | Có thể thiếu nếu chưa có activity |
| `node`/leader/online replicas | Placement, tùy queue type/version | Không đủ chỉ nhìn một trường cho quorum |

Nếu không có queue `lab.orders.work`, đừng tự tạo bằng API để “làm curl trả 200” khi đang điều tra incident production; kiểm tra đúng vhost, tên queue, application declarations và ownership.

### 7.3. Lọc và pagination khi phải liệt kê queues

`GET /api/queues` hoặc `GET /api/queues/{vhost}` có thể trả **rất nhiều object** và gây overhead trên cluster lớn. RabbitMQ HTTP API hỗ trợ pagination cho các list endpoints: xem tài liệu version đang chạy về `page`, `page_size` và cờ `pagination`.

```bash
# READ-ONLY; chỉ đọc page đầu tiên ở vhost /.
curl --fail --silent --show-error \
  --user labadmin \
  'http://127.0.0.1:15672/api/queues/%2F?page=1&page_size=50&pagination=true'
```

Khi response có cấu trúc bọc metadata pagination, script phải xử lý `items`, tổng page/count đúng schema. Không hardcode “response luôn là JSON array” nếu bạn bật pagination. API cho detailed queue information cũng có thể nặng; **truy vấn một queue bằng tên** thường chính xác và rẻ hơn.

### 7.4. Đọc connections và consumers

```bash
curl --fail --silent --show-error \
  --user labadmin \
  'http://127.0.0.1:15672/api/connections'

curl --fail --silent --show-error \
  --user labadmin \
  'http://127.0.0.1:15672/api/consumers/%2F'
```

Connection response có thể rất lớn, chứa peer addresses, auth/user, client properties và rates; đây là dữ liệu vận hành **không nên đăng công khai**. Trong production nên dùng monitoring endpoint có quyền hạn phù hợp và lọc trước khi đưa vào ticket.

### 7.5. Đọc schema definitions không bao gồm message payload

```bash
# Chỉ trên lab / được phép xuất dữ liệu cấu hình.
curl --fail --silent --show-error \
  --user labadmin \
  'http://127.0.0.1:15672/api/definitions'
```

Definitions export thường gồm users, vhosts, permissions, exchanges, queues, bindings, policies và runtime parameters. Nó **không** thay thế full backup chứa message store, quorum log hoặc stream data. File definitions có thể chứa password hashes/URI/parameters nhạy cảm; mã hóa và kiểm soát truy cập.

## 8. HTTP API thay đổi topology: cách làm đúng trong môi trường lab

Có thể khai báo exchange/queue qua HTTP `PUT` thay vì AMQP client hoặc CLI. Hãy hiểu tác động trước khi chạy.

### 8.1. Tạo một exchange topic và queue classic

```bash
# LỆNH THAY ĐỔI TOPOLOGY — lab only, không chạy trên shared broker.
curl --fail --silent --show-error \
  --user labadmin \
  -X PUT \
  -H 'Content-Type: application/json' \
  -d '{"type":"topic","durable":true,"auto_delete":false,"internal":false,"arguments":{}}' \
  'http://127.0.0.1:15672/api/exchanges/%2F/lab.orders.events'

curl --fail --silent --show-error \
  --user labadmin \
  -X PUT \
  -H 'Content-Type: application/json' \
  -d '{"durable":true,"auto_delete":false,"arguments":{"x-queue-type":"classic"}}' \
  'http://127.0.0.1:15672/api/queues/%2F/lab.orders.work'
```

Vì `lab.orders.work` dùng `x-queue-type=classic`, không được thay bằng `quorum` trên queue cùng tên đang tồn tại. Queue type và nhiều x-arguments là thuộc tính bất biến; redeclare mâu thuẫn có thể trả lỗi/precondition. Khi muốn chuyển queue type, dùng migration/replay/blue-green topology có kế hoạch.

### 8.2. Ràng buộc queue với exchange

```bash
# LỆNH THAY ĐỔI — lab only.
curl --fail --silent --show-error \
  --user labadmin \
  -X POST \
  -H 'Content-Type: application/json' \
  -d '{"routing_key":"orders.created","arguments":{}}' \
  'http://127.0.0.1:15672/api/bindings/%2F/e/lab.orders.events/q/lab.orders.work'
```

Dấu `/e/` chỉ **exchange** source; `/q/` chỉ **queue** destination. Khi dùng bindings khác, xem endpoint reference cho exchange-to-exchange binding. Lặp thao tác trong IaC cần thiết kế **idempotency** và kiểm tra current definitions; không coi mọi POST là vô hại nếu retry.

### 8.3. Tại sao không dùng Management HTTP API để publish/consume chính?

RabbitMQ có các HTTP endpoints publish và get messages, nhưng tài liệu chính thức **không khuyến khích** dùng chúng làm transport messaging thông thường. Lý do:

- HTTP requests ngắn có overhead cao hơn long-lived AMQP connections.
- Semantics publisher confirms, consumer acknowledgements, prefetch, credit/flow và streaming được thư viện AMQP hỗ trợ phù hợp hơn.
- HTTP `POST /get` là một consume action; polling có thể làm thay đổi queue state/ordering.
- Với Java hoặc Spring AMQP, dùng `RabbitTemplate`, Java Client hoặc stream client; dùng HTTP API để **điều hành, kiểm tra cấu hình và dashboard tạm thời**.

### 8.4. Thao tác destructive phải có điểm dừng

| Tác vụ | Rủi ro | Điều kiện cần |
| --- | --- | --- |
| `DELETE /api/queues/.../contents` | Xóa Ready messages | Bản xác nhận queue lab, backup, change owner |
| `DELETE /api/queues/...` | Xóa cả queue/durable data | Đã kiểm kê producers/consumers và dữ liệu |
| `DELETE /api/connections/...` | Đóng TCP, requeue unacked | Idempotent consumer, redelivery impact |
| `PUT policy` | Có thể ảnh hưởng nhiều queue do regex | Review regex/priority/vhost |
| `PUT definitions`/import | Thay đổi topology, auth và policies | Snapshot export, diff, approve và rollback |
| `POST /api/queues/.../get` | Consume, có thể requeue/drop | Chỉ test queue và ackmode phù hợp |

Đừng cung cấp sẵn một command destructive với hostname production. Ngay cả trên lab, cần phân biệt queue chưa có consumer và queue có message của test khác.

## 9. `rabbitmqadmin` v2: CLI nói HTTP chứ không nói Erlang distribution

`rabbitmqadmin` v2 là công cụ dòng lệnh **độc lập** dùng Management HTTP API. Nó phù hợp với scripting/interactive administration từ laptop, CI runner hoặc bastion có quyền truy cập HTTPS mà không cần Erlang cookie.

RabbitMQ hiện có `rabbitmqadmin` v2 với cú pháp **khác v1**. Không dùng xen kẽ tham số v1 (ví dụ `declare queue name=x`) với v2 (ví dụ `queues declare --name x`) rồi cho rằng tương thích.

### 9.1. Cài/kiểm tra chương trình

`rabbitmqadmin` v2 được phân phối qua trang releases của dự án RabbitMQ; là binary/tool độc lập, không phải `rabbitmqctl` đi cùng Erlang node. Trên host cần cài riêng (hoặc dùng image/tooling đã được tổ chức chuẩn hóa). Dùng help trước khi chạy:

```bash
rabbitmqadmin --help
rabbitmqadmin queues --help
rabbitmqadmin show overview --help
```

Trong ví dụ đọc dưới đây giả sử đã cấu hình **profile connection** tới endpoint HTTP API lab. Có thể dùng tham số `--host`, `--port`, `--username` và `--password` theo help. Production ưu tiên HTTPS, certificate verification và secret injection; đừng đưa password vào command line history.

### 9.2. Lệnh read-only trong rabbitmqadmin v2

```bash
# READ-ONLY; yêu cầu profile/credentials đã cấu hình.
rabbitmqadmin show overview
rabbitmqadmin nodes list
rabbitmqadmin vhosts list
rabbitmqadmin --vhost "/" queues list
rabbitmqadmin --vhost "/" exchanges list
rabbitmqadmin --vhost "/" bindings list
rabbitmqadmin --vhost "/" consumers list
rabbitmqadmin connections list
rabbitmqadmin channels list
```

Một queue cụ thể:

```bash
rabbitmqadmin --vhost "/" queues show \
  --name "lab.orders.work" \
  --columns "name,type,messages,consumers"
```

Nếu muốn output dễ parse, `rabbitmqadmin --non-interactive show overview`. V2 không cung cấp JSON/CSV arbitrary cho mọi lệnh như nhiều người kỳ vọng từ các tools khác; khi cần JSON ổn định, **gọi trực tiếp HTTP API** và validate schema.

### 9.3. Lệnh mutate qua v2 (chỉ là ví dụ, đừng chạy production)

```bash
# THAY ĐỔI TOPOLOGY — lab only.
rabbitmqadmin --vhost "/" exchanges declare \
  --name "lab.orders.events" \
  --type "topic" \
  --durable true

rabbitmqadmin --vhost "/" queues declare \
  --name "lab.orders.work" \
  --type "classic" \
  --durable true
```

Cú pháp v2 có **global options trước command**: `rabbitmqadmin --vhost "/" queues list`, không đặt `--vhost` sau subcommand rồi giả định parser luôn nhận.

### 9.4. Điểm khác biệt giữa `rabbitmqadmin` và `rabbitmqctl`

| Khía cạnh | `rabbitmqadmin` v2 | `rabbitmqctl` |
| --- | --- | --- |
| Protocol | HTTP API | Erlang distribution |
| Auth | RabbitMQ user/HTTP auth | Erlang cookie |
| Network | 15672/15671 hoặc custom proxy | Distribution ports/EPMD |
| Phù hợp từ laptop remote | Có, khi HTTPS+ACL | Thường không mở Erlang ports ra Internet |
| Resource CRUD | Có, nhiều endpoints | Có một phần, đặc biệt runtime/vhost/user/policy |
| Erlang runtime/node-specific operations | Không thay thế core CLI | Mạnh hơn về node state/lifecycle |
| Tác động khi management plugin down | Có thể không dùng được | Có thể vẫn dùng nếu Erlang node nhận CLI |
| Bảo mật | User tags/permissions | Cookie là quyền cao, giữ trong trusted zone |

**Không** cho rằng v2 là drop-in replacement v1; luôn kiểm tra docs của phiên bản công cụ được cài.

## 10. Các nhóm công cụ dòng lệnh đi kèm RabbitMQ

RabbitMQ cung cấp nhiều executable có công việc khác nhau; nên ghi chính xác lệnh trong runbook:

| Tool | Trọng tâm | Ví dụ read-only |
| --- | --- | --- |
| `rabbitmqctl` | Queue, user/vhost, connection/channel, policy, cluster, application state | `list_queues`, `list_connections`, `cluster_status` |
| `rabbitmq-diagnostics` | Node VM, port, alarms, network, health | `ping`, `status`, `listeners`, `check_running` |
| `rabbitmq-plugins` | Plugin state và activation | `list -e` |
| `rabbitmq-queues` | Queue-specific operations, quorum status, rebalancing | `quorum_status` |
| `rabbitmq-streams` | Stream-specific operations | `stream_status` |
| `rabbitmq-upgrade` | Maintenance/upgrade hỗ trợ | `help`, kiểm tra status theo version |
| `rabbitmqadmin` v2 | HTTP-based quản trị từ xa | `show overview`, `queues list` |

Trên Windows, công cụ cài theo RabbitMQ có hậu tố `.bat`: `rabbitmqctl.bat`, `rabbitmq-diagnostics.bat`...; trên Linux/macOS thường gọi trực tiếp tên command. Lệnh `help` trên từng công cụ là **nguồn sự thật đối với version local**, vì plugin có thể bổ sung subcommands.

### 10.1. Tool plugin discovery

Một RabbitMQ plugin có thể cung cấp CLI subcommands. Chỉ khi plugin được bật và được khai báo trong enabled plugins file, subcommands mới được tool phát hiện. Do đó **thiếu lệnh CLI** có thể do plugin chưa bật hoặc khác phiên bản, chứ không nhất thiết RabbitMQ hỏng.

```bash
rabbitmqctl help
rabbitmq-diagnostics help
rabbitmq-queues help
rabbitmq-streams help
rabbitmq-plugins help

# Xem help một lệnh trước khi sử dụng:
rabbitmq-diagnostics help status
rabbitmqctl help list_queues
```

## 11. `rabbitmqctl`: quan sát queue, consumer, channel, connection và cluster

`rabbitmqctl` thường được chạy ngay trên broker host, trong RabbitMQ Pod hoặc một bastion có Erlang distribution access và cookie phù hợp. Ví dụ sau chạy qua container **lab**:

### 11.1. Cluster và broker state

```bash
docker exec rabbitmq-mgmt-lab rabbitmqctl cluster_status
docker exec rabbitmq-mgmt-lab rabbitmqctl status
docker exec rabbitmq-mgmt-lab rabbitmqctl list_feature_flags
```

`cluster_status` thể hiện membership/running nodes, partitions và thông tin khác. Một cluster ba nodes có hai nodes đang up vẫn chưa bảo đảm **mọi** quorum queue có majority: phải kiểm tra membership của từng queue.

### 11.2. Queues và totals

```bash
docker exec rabbitmq-mgmt-lab rabbitmqctl list_queues -p / \
  name type durable messages messages_ready \
  messages_unacknowledged consumers
```

Thao tác đọc nên chỉ rõ `-p` để tránh nhầm queue tên giống nhau ở các vhosts khác nhau. Khi chạy trên cluster, lệnh có thể cần thu thập dữ liệu từ nodes khác và tốn tài nguyên với số lượng lớn queues; không poll dày đặc hơn mức cần thiết.

### 11.3. Connections, channels và consumers

```bash
docker exec rabbitmq-mgmt-lab rabbitmqctl list_connections \
  name user vhost state peer_host peer_port channels

docker exec rabbitmq-mgmt-lab rabbitmqctl list_channels \
  name user vhost connection consumer_count \
  messages_unacknowledged prefetch_count

docker exec rabbitmq-mgmt-lab rabbitmqctl list_consumers -p /
```

Đây là chuỗi truy vết khi `Unacked` cao:

1. `list_queues` xác định queue nào giữ delivery.
2. `list_consumers` tìm subscriber/consumer tag.
3. `list_channels` xác định channel đang giữ Unacked và prefetch.
4. `list_connections` nối channel với user, host, client.
5. App logs/Java thread dumps/JDBC pool metrics xác định listener thực sự đang kẹt ở đâu.

Đừng coi `consumers=10` là có 10 workers làm việc hiệu quả; họ có thể chờ DB/network và chưa ACK.

### 11.4. Phân biệt lệnh đọc với lệnh thay đổi state

| Lệnh | Loại | Cảnh báo |
| --- | --- | --- |
| `rabbitmqctl list_queues` | Đọc | Có thể nặng nếu hàng trăm nghìn queues |
| `rabbitmqctl cluster_status` | Đọc | Không thay thế queue-specific quorum health |
| `rabbitmqctl list_connections` | Đọc | Dữ liệu có IP/user nhạy cảm |
| `rabbitmqctl add_user` | Thay đổi | Cần phân quyền chặt và audit |
| `rabbitmqctl set_permissions` | Thay đổi | Có thể cấp quá rộng `.*` |
| `rabbitmqctl set_policy` | Thay đổi | Regex match nhiều queues, rollback cần plan |
| `rabbitmqctl close_connection` | Gián đoạn | Unacked requeue, duplicate side effects |
| `rabbitmqctl purge_queue` | Phá dữ liệu Ready | Không dùng chữa Unacked |
| `rabbitmqctl reset` | Rủi ro xóa state cục bộ | Không phải cách khởi động lại thông thường |
| `rabbitmqctl stop_app` / `shutdown` | Dừng phục vụ | Cần quorum/capacity/maintenance gates |

**Nguyên tắc:** Một command là “read-only” nếu nó không thay broker state; tuy nhiên những lệnh đọc nhiều object cũng có thể gây overhead. Sử dụng least-privilege, rate-limited diagnostics khi cluster đang stress.

## 12. `rabbitmq-diagnostics`: readiness, listeners và alarms

Khác `rabbitmqctl` thiên về resource/administration, `rabbitmq-diagnostics` tập trung vào tình trạng Erlang runtime và RabbitMQ node.

### 12.1. Những lệnh đáng thuộc lòng

```bash
# READ-ONLY trong container lab.
docker exec rabbitmq-mgmt-lab rabbitmq-diagnostics -q ping
docker exec rabbitmq-mgmt-lab rabbitmq-diagnostics -s status
docker exec rabbitmq-mgmt-lab rabbitmq-diagnostics -s listeners
docker exec rabbitmq-mgmt-lab rabbitmq-diagnostics -q check_running
docker exec rabbitmq-mgmt-lab rabbitmq-diagnostics -q check_local_alarms
```

Cần hiểu tầng kiểm tra:

| Check | Chứng minh | **Không** chứng minh |
| --- | --- | --- |
| `ping` | Erlang node có thể trả lời CLI | Mọi queue/consumer đang xử lý được |
| `status` | Node runtime/broker details | End-to-end business success |
| `listeners` | Node đang bind những cổng nào | Firewall/proxy từ client có truy cập được không |
| `check_running` | RabbitMQ application đang chạy | Producer confirm đạt SLO |
| `check_local_alarms` | Node hiện không có local alarms | Cả cluster/queue replicas đều healthy |
| `check_port_connectivity` (khi version hỗ trợ) | Reachability tới các ports liên quan | Không thay thế connection auth và business tests |

Nếu `ping` PASS nhưng `check_running` FAIL, Erlang runtime có thể vẫn tồn tại trong khi RabbitMQ application chưa sẵn sàng. Nếu `check_running` PASS nhưng `check_local_alarms` báo disk/memory alarm, publishers vẫn có thể bị block. Và ngay cả khi tất cả PASS, worker Java có thể không ACK vì chờ DB.

### 12.2. Kiểm tra cổng thực tế trước khi kết luận service down

```bash
rabbitmq-diagnostics -s listeners
```

Nếu chỉ có `5672` mà không có `15672`, có thể management plugin chưa bật hoặc HTTP listener bị giới hạn/đổi port. Không tìm lỗi AMQP trên port `15672`. Nếu management UI timeout nhưng Java AMQP vẫn publish/consume được, **management plane** có thể lỗi độc lập với **data plane**.

### 12.3. Trong Docker/Kubernetes phải chạy đúng node

- `docker exec rabbitmq-mgmt-lab ...` chạy CLI **bên trong** Erlang node container, thường đã có cookie và CLI version phù hợp.
- Trên Kubernetes, dùng `kubectl exec` vào **đúng Pod RabbitMQ** hoặc công cụ Operator hỗ trợ, tránh chạy CLI ở một app Pod không có cookie.
- Nếu muốn gọi `-n rabbit@...` từ host/bastion, phải xác minh nodename, DNS, EPMD, Erlang distribution ports và cookie access.
- Không copy cookie vào repo hay chia sẻ qua chat/ticket; cookie trao quyền tương đương cluster-level trust.

## 13. `rabbitmq-queues`, `rabbitmq-streams`, `rabbitmq-plugins`, `rabbitmq-upgrade`

Không phải mọi câu hỏi đều giải được bằng `list_queues`. Khi queue là quorum/stream hoặc đang bảo trì, cần tool chuyên biệt.

### 13.1. Quorum queue status

```bash
# Read-only. Chỉ hoạt động khi lab.orders.work thực sự là quorum queue.
rabbitmq-queues -n rabbit@rmq-a quorum_status -p orders orders.work
```

Xem members online, leader và tình trạng quorum. **Quorum queue ba replicas cần majority 2/3**, nhưng lệnh này còn phụ thuộc chính xác queue/vhost. Nếu target là classic queue, không dùng `quorum_status` rồi kết luận “queue lỗi” vì lệnh không phù hợp type.

**Không tự chạy** `rabbitmq-queues grow`, `shrink`, `rebalance`, `delete_member` hoặc các thao tác membership khi chưa có maintenance plan và kiểm tra quorum. Việc đổi members/leader có thể ảnh hưởng availability và dữ liệu.

### 13.2. Streams

```bash
# Read-only; tên stream/vhost chỉ là ví dụ.
rabbitmq-streams -n rabbit@rmq-a stream_status -p orders orders.events.stream
```

Streams có retention, offset, segments và producer/consumer model khác AMQP classic/quorum queues. Không dùng chỉ số `messages_ready`/`Unacked` để suy toàn bộ tình trạng stream replication/replay. Cần stream-specific status và lag.

### 13.3. Plugins

```bash
rabbitmq-plugins list
rabbitmq-plugins list -e

# MUTATING — CHỈ chạy nếu được phép, ví dụ bật management ở lab:
# rabbitmq-plugins enable rabbitmq_management
```

Plugin có thể ảnh hưởng listener ports, HTTP endpoints và command discovery. Trước khi nâng cấp broker, kiểm tra compatibility cả bundled và community plugins. Không tắt `rabbitmq_management` ngay trong một incident mà đội SRE đang phụ thuộc UI để điều tra, trừ khi có kế hoạch riêng.

### 13.4. Upgrade/maintenance tools

`rabbitmq-upgrade` cung cấp các lệnh phục vụ maintenance như `drain` và `revive` theo phiên bản, còn việc dừng/restart service thường do systemd/Kubernetes quản lý. Không coi `drain` là lệnh “làm queue rỗng”; nó chủ yếu đưa node vào trạng thái maintenance, đóng/chặn client connections và chuyển vai trò leader nếu thích hợp. Khi muốn thao tác live cluster, đọc upgrade/rolling-upgrade docs và **quorum safety gates**, không chỉ xem CLI help.

## 14. Phân quyền: Management tags không phải AMQP resource permissions

RabbitMQ có **hai tầng** quyền quan trọng: *management user tags* quyết định khả năng truy cập quản trị/UI, còn *resource permissions* `configure`/`write`/`read` quyết định hành động đối với queue/exchange **trong một vhost**.

| Management tag | Quyền điển hình | Không được suy ra |
| --- | --- | --- |
| Không có tag | Không truy cập Management UI/API | Vẫn có thể AMQP nếu có resource perms |
| `management` | Xem resources trong vhosts được phép, connections/channels của mình | Không xem toàn cluster |
| `policymaker` | Như management, thêm quản lý policies/parameters | Không có quyền sửa users mặc định |
| `monitoring` | Xem node-level, connections/channels của user khác, global statistics | Không tự có quyền publish/consume/configure mọi resource |
| `administrator` | Quản lý vhosts, users, permissions, connections | Không tự vượt qua mọi AMQP resource permission |

Một user mang tag `administrator` **không mặc nhiên** được phép consume mọi queue. Một Java/Spring user có `read` trên queue vẫn có thể consume AMQP dù **không** truy cập UI. Không cấp administrator cho tất cả ứng dụng chỉ để chúng khai báo topology tự động.

### 14.1. Configure, write, read là ba regex

- `configure`: tạo/xóa cấu trúc queue/exchange.
- `write`: publish vào exchange và một số binding operations.
- `read`: consume/get queue và một số binding operations.
- Các regex được áp cho **tên resource trong vhost tương ứng**.
- `'^$'` là regex không khớp resource names thông thường, thường dùng để chặn thao tác.

Ví dụ tạo tài khoản quan sát trong **lab**, có tác động cấu hình:

```bash
# MUTATING: chỉ thực hiện trên broker lab thuộc quyền quản lý.
docker exec rabbitmq-mgmt-lab rabbitmqctl add_user \
  lab-monitor 'REPLACE_WITH_LAB_SECRET'
docker exec rabbitmq-mgmt-lab rabbitmqctl set_user_tags \
  lab-monitor monitoring
docker exec rabbitmq-mgmt-lab rabbitmqctl set_permissions \
  -p / lab-monitor '^$' '^$' '^$'
```

Khi triển khai thật cần tạo user bằng secret manager/automation, kiểm tra API read-only đúng phạm vi và xác nhận account không thể publish/purge/modify. Management tag chỉ cấp **khả năng quan sát**, không thay thế resource regex. Không chia sẻ mật khẩu thực qua shell history/chat/ticket.

### 14.2. Vì sao `guest` có thể không login từ remote?

User `guest` mặc định bị giới hạn loopback. Nếu một SRE dùng `guest/guest` từ laptop tới broker remote và thất bại, đây có thể là **cơ chế bảo vệ**. Không tắt loopback restriction hoặc mở port management ra Internet; tạo user riêng, dùng HTTPS/VPN và permissions tối thiểu.

### 14.3. Erlang cookie là cơ chế xác thực riêng

CLI lõi dùng `.erlang.cookie` để xác thực với Erlang node, hoàn toàn khác HTTP Basic/OAuth user. Nếu CLI lỗi authentication nhưng UI vẫn login được, kiểm tra cookie, `RABBITMQ_NODENAME`, DNS, EPMD và distribution ports — **không** đổi mật khẩu RabbitMQ HTTP vì nó không sửa lỗi cookie.

Cookie là bí mật cluster-level: không commit Git, log, ticket hoặc copy sang mọi Pod chỉ để chạy diagnostics. Dùng `docker exec`/`kubectl exec` có kiểm soát hoặc bastion trong trusted zone.

## 15. Management plane phải bảo vệ bằng mạng, TLS và audit

Management UI/API có thể thay permissions, policies hoặc đóng connections. Vì vậy cổng quản trị và Erlang distribution phải nằm trong mạng kiểm soát.

| Nguồn | Đích | Cổng thường gặp | Nguyên tắc |
| --- | --- | --- | --- |
| Java/Spring application | AMQP listener | 5671 TLS | User/vhost theo app |
| SRE VPN/bastion | Management UI/API | 15671 HTTPS | Allowlist, audit, MFA ở ingress/IdP |
| Automation runner | HTTP API | 15671 HTTPS | Least-privilege service account |
| Prometheus scraper | Metrics endpoint | 15692 hoặc TLS listener | Internal telemetry network |
| RabbitMQ cluster peers | EPMD/distribution | 4369/25672 và config riêng | Cluster-only network |
| CLI operator/agent | Erlang distribution | Theo config CLI/node | Trusted admin network |
| Internet công cộng | Management/CLI | – | **Không phơi ra** |

**HTTPS không chỉ là đổi URL.** Cần chứng chỉ SAN đúng hostname, CA chain, verification, secret rotation và reverse-proxy rules không decode mất `%2F` trong vhost. Không dùng `curl -k`/`--insecure` như giải pháp production; sửa trust/hostname.

Khi quản lý API:

1. Xác thực bằng user roles phù hợp, không dùng admin cho dashboard.
2. Chỉ mở ports cho VPN/bastion và monitoring clients.
3. Không đặt Basic credentials trong query string hoặc public logs.
4. Giới hạn list/polling, body size và concurrent management requests.
5. Audit user/permission/policy/queue changes, connection closures.
6. Cảnh báo khi management credentials bị brute force hoặc login anomaly.
7. Coi `GET /api/definitions` là dữ liệu nhạy cảm dù không chứa message payload: có thể có password hashes/URI/parameters.

## 16. Management stats và Prometheus: hai mục đích khác nhau

Management plugin thu thập số liệu định kỳ và giữ trong **bộ nhớ tạm**, phù hợp điều tra tương tác; không tối ưu để lưu time series dài hạn. RabbitMQ khuyến nghị Prometheus/Grafana cho production metrics, alerting và retention lâu hơn.

### 16.1. Vì sao UI có thể trễ và lệch?

- Statistics có chu kỳ sample, không được cập nhật sau từng basic.ack microsecond.
- Counters/rates có thể chưa xuất nếu queue chưa có traffic.
- Sau restart stats database, lịch sử biểu đồ có thể mất trong khi **durable messages không bị xóa**.
- Application `publish attempt` khác broker accepted/routed publish.
- `ACK/s` của consumer khác publisher confirm ACK/s.
- Các nodes/partitions có thể gây scope aggregation thiếu/trùng nếu dashboard xử lý sai.

`collect_statistics_interval` là một cấu hình sample interval tính milliseconds. Với cluster lớn, tăng interval có thể giảm overhead nhưng làm UI cập nhật chậm:

```ini
# rabbitmq.conf — giá trị minh họa, không tự đổi trên production.
collect_statistics_interval = 30000
```

### 16.2. Prometheus metrics

Bật plugin trên **lab**:

```bash
docker exec rabbitmq-mgmt-lab \
  rabbitmq-plugins enable rabbitmq_prometheus

curl --fail --silent --show-error \
  'http://127.0.0.1:15692/metrics'
```

Detailed endpoint có thể chọn metric families:

```bash
curl --fail --silent --show-error \
  'http://127.0.0.1:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_delivery_metrics&vhost=%2F'
```

Ví dụ PromQL cần kiểm tra tên series/labels với plugin version thực:

```promql
rabbitmq_detailed_queue_messages_ready{
  vhost="/", queue="lab.orders.work"
}
```

```promql
rabbitmq_detailed_queue_messages_unacked{
  vhost="/", queue="lab.orders.work"
}
```

```promql
rate(
  rabbitmq_detailed_queue_messages_acked_total{
    vhost="/", queue="lab.orders.work"
  }[5m]
)
```

`messages_ready`/`unacked` là **gauge**, `messages_acked_total` là **counter**. Không dùng `rate(messages_ready[5m])` làm ACK/s. Trong cluster nhiều nodes, kiểm tra metric node-local/cluster-wide trước khi `sum`, tránh double count.

### 16.3. Dashboard nhiều lớp

| Panel | Trả lời |
| --- | --- |
| Nodes, memory/disk alarms | Erlang/node khỏe và còn headroom không? |
| Quorum members, stream status | Từng queue/stream còn majority và leader không? |
| Ready, Unacked và message age | Backlog và in-flight thế nào? |
| Publisher confirmed/s, NACK, returns | Producer đang giao message vào broker an toàn không? |
| Consumer ACK/s, redelivery/s, DLQ | Worker có tiến triển hay retry hot loop? |
| Java/Spring processing p99 | Business dependency có treo không? |
| Business DB commits, inbox/outbox pending | End-to-end business effects có đúng không? |
| Connection/channel churn | Client có reconnect storm không? |

**Không coi HTTP API 200 là bằng chứng broker application, quorum và business service đều khỏe.**

## 17. Health check theo phạm vi trong cụm/Kubernetes

```mermaid
flowchart TD
    UI["UI/API trả HTTP 200"] --> G{"Cả cluster khỏe?"}
    G -->|"Chưa chắc"| CLI["rabbitmqctl cluster_status / diagnostics"]
    CLI --> Q["Quorum/stream status từng queue"]
    Q --> CLIENT["Java/Spring AMQP publish confirm + consume ACK"]
    CLIENT --> DB["Business DB commit/SLO"]
    DB --> PASS{"Tất cả gate PASS?"}
    PASS -->|"Có"| OK["Kết luận healthy theo phạm vi kiểm thử"]
    PASS -->|"Không"| INC["Incident / điều tra"]
```

- `rabbitmq-diagnostics ping` kiểm tra Erlang node trả lời, không đảm bảo RabbitMQ app chạy.
- `check_running` kiểm tra RabbitMQ application, không đảm bảo các queue còn quorum.
- `check_local_alarms` kiểm tra local alarm, không bảo đảm cả cluster không alarm.
- `cluster_status` xem members/partitions, không chứng minh quorum của **mỗi** queue.
- `rabbitmq-queues quorum_status` xem trạng thái queue cụ thể, không chứng minh business DB đã commit.
- AMQP publish/consumer smoke test xác minh client path, nhưng còn cần business idempotency/SLO.

Trên RabbitMQ Kubernetes Cluster Operator, dùng CR/Operator lifecycle để thay cấu hình. `kubectl get pods` trả `Running` không có nghĩa queue majority. Tránh sửa trực tiếp StatefulSet do Operator quản lý; thay change qua CR/IaC và theo dõi events, preStop/termination grace.

## 18. Liên hệ Java/Spring AMQP: monitoring không thay thế data plane

Ứng dụng Java/Spring phải kết nối **AMQP port**, không dùng Management API để publish/consume thông thường.

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public final class RabbitConnectionCheck {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        // URI dành cho Docker lab local, không dùng trên mạng công cộng.
        factory.setUri("amqp://labadmin:labpass@127.0.0.1:5672/%2F");
        factory.setConnectionTimeout(5000);
        factory.setRequestedHeartbeat(30);

        try (Connection c = factory.newConnection("lab-java-client");
             Channel ch = c.createChannel()) {
            System.out.println("AMQP channel open=" + ch.isOpen());
        }
    }
}
```

Với Spring Boot:

```yaml
spring:
  rabbitmq:
    addresses: "broker-a.internal.example:5671,broker-b.internal.example:5671"
    virtual-host: orders
    username: orders-app
    password: PLACEHOLDER_USE_SECRET_STORE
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
        prefetch: 20
        concurrency: 2
```

`AcknowledgeMode.AUTO` của Spring là container ACK sau khi listener thành công, khác AMQP `autoAck=true`. Nếu publisher receives confirm nhưng `Unacked` tăng, hãy tìm consumer channels và Java/DB processing; không tăng management plugin stats interval để “chữa” business bottleneck.

Khi tracing, gắn `messageId`/`correlationId` ở ứng dụng, log theo event ID, nhưng **không đưa event ID thành Prometheus label**. Không dùng HTTP `POST /get` để tìm payload bằng event ID vì nó là thao tác consume, không phải tìm kiếm không tác động.

## 19. Ba kịch bản điều tra thực tế

### Ca A — Java vẫn publish được nhưng Management UI báo lỗi

**Giả định:** Java Client kết nối `5672`, publisher confirms thành công. Trình duyệt `http://127.0.0.1:15672` trả connection refused.

**Không kết luận:** “RabbitMQ broker down”. Nếu broker đã confirm AMQP và consumer vẫn ACK, data plane ít nhất còn hoạt động.

**Từng bước chẩn đoán:**

1. `rabbitmq-diagnostics -s listeners`: Có port `15672` hay không?
2. `rabbitmq-plugins list -e`: `rabbitmq_management` đã bật trên **node đang truy vấn** chưa?
3. `curl -v` tới đúng interface/port: Lỗi TCP connection hay HTTP 401/403?
4. Kiểm tra `management.tcp.ip`: Có bind loopback trong khi truy cập từ remote không?
5. Kiểm tra container port mapping, Kubernetes Service/Ingress, firewall, reverse proxy.
6. Nếu HTTPS đang bật, kiểm tra hostname/certificate, port `15671`.
7. Nếu HTTP trả 200 nhưng UI hiển thị trống, kiểm tra browser dev tools/HTTP API errors và user tags.

**Kết luận mẫu:** RabbitMQ AMQP hoạt động nhưng management plugin/listener/access path bị lỗi độc lập. Cần sửa management plane theo change approval, không restart cả cluster chỉ vì UI lỗi.

### Ca B — UI đăng nhập thành công nhưng không nhìn thấy queue

**Giả định:** User `orders-viewer` đăng nhập được UI nhưng không thấy `orders.work`. Java consumer vẫn nhận được message.

**Giả thuyết có thể:**

- Trình duyệt đang xem vhost `/`, còn queue thực nằm trong `orders`.
- User có management tag nhưng **không có permissions** truy cập vhost/resource như mong đợi.
- Queue nằm trên một cluster khác (staging vs production).
- Queue bị auto-delete hoặc producer/consumer đã khai báo với tên khác.
- UI stats/cache đang stale hoặc request tới node/partition không đồng nhất.

**Điều tra read-only:**

```bash
rabbitmqctl list_vhosts
rabbitmqctl list_permissions -p orders
rabbitmqctl list_queues -p orders \
  name type durable messages_ready messages_unacknowledged consumers
```

Đối chiếu `GET /api/queues/orders/orders.work` bằng account có quyền phù hợp, không mở rộng permissions thành `.*` cho tất cả user chỉ để UI nhìn thấy mọi thứ.

**Kết luận mẫu:** Một queue identity là `(vhost, queueName)`; UI role và AMQP resource permissions khác nhau, nên không dùng một màn hình vắng mặt làm bằng chứng queue đã bị xóa.

### Ca C — Queue Unacked tăng, CLI trả lời nhưng ứng dụng không tiến triển

**Giả định:** `Ready=0`, `Unacked=500`, `consumers=10`, `ACK/s≈0`. `rabbitmq-diagnostics ping` và `check_running` PASS.

**Điều tra:**

1. `rabbitmqctl list_queues -p orders ...` để xác định queue.
2. `list_consumers` → `list_channels` để tìm channels giữ Unacked.
3. `list_connections` để tìm service/Pod/JVM owner.
4. App logs và thread dumps: listener có kẹt JDBC, HTTP hay Future không complete?
5. Hikari pool/DB lock wait, downstream API p99, executor queue và GC.
6. Xem errors như `PRECONDITION_FAILED - unknown delivery tag` nếu code ACK sai channel/tag.
7. Kiểm tra consumer ACK mode `AUTO`/`MANUAL`/`NONE`; `AUTO` của Spring chờ method trả thành công.
8. Đánh giá idempotency trước khi đóng connections/Pods: unacked có thể redeliver.

**Kết luận mẫu:** Node health và UI/API hoạt động không chứng minh application business processing khỏe. Sửa ứng dụng/dependency, chỉ can thiệp broker với bằng chứng rõ.

## 20. Bảng lỗi thường gặp và hướng xử lý

| Triệu chứng | Lớp nghi vấn | Kiểm tra ưu tiên |
| --- | --- | --- |
| Java `Connection refused` đến port 15672 | Sai protocol port | AMQP dùng 5672/5671 |
| Browser 15672 connection refused | Management plugin/listener/firewall | `plugins list -e`, `diagnostics listeners` |
| HTTP `401` | Sai auth, guest loopback restriction | User credentials/backend, nguồn IP |
| HTTP `403` | Thiếu tag hoặc vhost/resource permissions | `list_users`, `list_permissions` |
| HTTP `404` khi vhost là `/` | Sai URL-encoding hoặc resource vắng | Dùng `%2F` cho default vhost |
| HTTP `405` | Sai method | Xem REST API endpoint reference |
| `rabbitmqadmin` v2 không hiểu lệnh v1 | CLI version mismatch | `rabbitmqadmin --help`, cú pháp v2 |
| `rabbitmqctl` auth failed nhưng UI login OK | Erlang cookie khác HTTP password | Cookie, node name, DNS, distribution |
| `rabbitmqctl` timeout | Port EPMD/distribution hoặc node offline | `ping`, listener/firewall, nodename |
| `list_queues` rất chậm | Nhiều queues/nodes/partition | Chỉ rõ vhost, hạn chế polling, per-queue API |
| UI reports Ready=0 nhưng processing chưa xong | Unacked bị bỏ qua | Xem Ready+Unacked và ACK/s |
| `Unacked` tăng bền vững | Consumer backlog, ACK path, DB/API | Channels/connections, Java thread/DB metrics |
| Publisher confirm ACK nhưng message không queue | Unroutable publish, mandatory return | Binding/routing key, returns |
| `rabbitmq_prometheus` endpoint không trả | Plugin/listener/port chưa đúng | Plugin enabled, 15692, ACL |
| Prometheus metric vắng mặt | Sai family/label/scope, no activity | Raw `/metrics/detailed`, plugin version |
| Queue UI cho biết consumers=0 | Consumer chưa subscribe/permission, client reconnect | Java/Spring logs, connections |
| Queue `type` khác mong đợi | Default queue type/declare args | Effective metadata, queue immutability |
| HTTP API `/get` làm Ready thay đổi | Đây là **consume action**, không read-only | Dừng test ở shared broker; đối soát data |
| Quorum queue unavailable khi một member down | Thiếu majority của queue | `quorum_status`, member health |
| Stats rates bị reset nhưng messages vẫn còn | Management stats database volatile | Phân biệt metrics history và durable store |
| Sau thay policy nhiều queues bị ảnh hưởng | Regex/policy priority quá rộng | Diff policy, audit, rollback |
| CLI help không có plugin subcommand | Plugin chưa bật/version khác | `rabbitmq-plugins list -e`, help |
| Port 15672 lộ Internet | Cấu hình firewall/ingress rủi ro | Restrict, TLS, VPN, audit/rotate secrets |

### 20.1. Một runbook “đọc trước, sửa sau”

```mermaid
flowchart TD
    INC["Sự cố được báo"] --> SCOPE["Chốt cluster/vhost/queue/node/app và thời điểm"]
    SCOPE --> PROTO{"Lỗi AMQP hay management/API/CLI?"}
    PROTO -->|"AMQP"| AP["Kiểm tra 5671/5672, confirms, consumer ACK"]
    PROTO -->|"HTTP UI/API"| HP["listeners, plugin, TLS, tags, API endpoint"]
    PROTO -->|"Erlang CLI"| CP["node name, cookie, EPMD/distribution"]
    AP --> Q["Ready/Unacked, queue type, quorum, resources"]
    HP --> Q
    CP --> Q
    Q --> BIZ["Business metrics, error budgets, DB commit"]
    BIZ --> G{"Đã biết root cause và rollback?"}
    G -->|"Chưa"| OBS["Tiếp tục read-only diagnostics"]
    OBS --> SCOPE
    G -->|"Rồi"| FIX["Thay đổi có approval và blast radius rõ"]
    FIX --> VERIFY["Verify data+SLO; RCA"]
```

Đừng tự đóng connection, xóa queue hoặc bật toàn quyền `administrator` ở bước điều tra đầu. Các hành động có tác động cần owner, scope, bảo đảm dữ liệu, audit và rollback.

## 21. Tám bài thực hành và checklist nghiệm thu

> **Điều kiện:** Chỉ dùng RabbitMQ Docker lab ở mục 4. Không gọi các lệnh destructive trên broker dùng chung. Phân biệt tác vụ **đọc trạng thái** với **tạo resource lab**; có screenshot/log và expected vs actual để kiểm chứng.

### Bài A — Xác định data plane và management plane

1. Khởi động container lab.
2. Chạy `rabbitmq-diagnostics -s listeners` và ghi ports `5672`, `15672`.
3. Mở UI, kiểm tra HTTP response.
4. Dùng Java Client nếu có để thử AMQP vào `5672`; không gửi AMQP vào `15672`.
5. Vẽ lại sơ đồ network traffic từ `Java/Spring → AMQP` và `Browser → HTTP API`.
6. Ghi vì sao management port không phải broker listener.

**Đạt:** Chỉ đúng mỗi protocol/port và không nhầm HTTP basic auth với Erlang cookie.

### Bài B — So ba công cụ cùng đọc một queue

1. Tạo exchange/queue lab bằng HTTP API từ mục 8 hoặc `rabbitmqadmin` v2.
2. Xem queue trong UI.
3. `GET /api/queues/%2F/lab.orders.work` để đọc metadata.
4. `rabbitmqctl list_queues -p / ...` để đối chiếu type/Ready/consumers.
5. Ghi thời điểm và chú thích sampling lag nếu rates khác.
6. Giải thích điểm giống/khác về connection/auth.

**Đạt:** Cùng một queue identity được truy vết qua UI/API/CLI; không tiêu thụ message khi chỉ muốn xem.

### Bài C — Đọc route, exchange và binding

1. Xem tab Exchanges, chọn `lab.orders.events`.
2. Xem bindings tới `lab.orders.work`.
3. Gọi HTTP GET exchange và bindings.
4. Đọc queue `durable`, `type`, `arguments`.
5. Đưa ra ví dụ routing key khớp và không khớp.
6. Giải thích `mandatory return` khác publisher confirms.

**Đạt:** Hiểu route exchange→queue và không suy mọi publish ACK đều đã route.

### Bài D — Monitoring account ít quyền

1. Trên lab, tạo user `lab-monitor` với tag `monitoring` và regex `'^$'` cho configure/write/read.
2. Test login UI/API, đọc Overview.
3. Thử một request modify **chỉ trên resource lab** để xác minh bị từ chối.
4. Đối chiếu sự khác nhau giữa tags với resource permissions.
5. Xóa tài khoản test khi đã ghi bằng chứng, nếu có quyền và không còn dùng.

**Đạt:** Tài khoản có khả năng quan sát phù hợp mà không phải `administrator` và không có AMQP publish/consume quyền rộng.

### Bài E — Chẩn đoán hai lỗi có vẻ giống nhau

1. Tắt/tách **chỉ** Management HTTP listener trong lab theo cấu hình được kiểm thử, nhưng giữ AMQP.
2. Xác minh Java AMQP vẫn hoạt động nếu broker còn khỏe.
3. Dùng `rabbitmq-diagnostics listeners` để phát hiện HTTP listener thiếu.
4. Khôi phục management plugin/listener theo lab runbook.
5. Mô phỏng HTTP 401 bằng credentials sai và so với TCP connection refused.
6. Giải thích khác nhau giữa auth, listener và broker data plane.

**Đạt:** Không nhầm lỗi Management UI thành broker AMQP outage.

### Bài F — So HTTP API với `rabbitmqadmin` v2

1. Cài/kiểm tra `rabbitmqadmin` v2 từ nguồn RabbitMQ chính thức.
2. Chạy `rabbitmqadmin show overview` và `queues list`.
3. Dùng HTTP GET `/api/overview` và `/api/queues/%2F`.
4. So kết quả, chứng minh rabbitmqadmin v2 đi qua HTTP API.
5. Dùng `--non-interactive` để xem output dễ parse.
6. Tìm một cú pháp v1 không dùng được nguyên dạng ở v2, ghi tài liệu migration.

**Đạt:** Giải thích đúng vì sao `rabbitmqadmin` không thay thế `rabbitmqctl`.

### Bài G — Đọc alarms, health và Prometheus

1. `rabbitmq-diagnostics ping`, `check_running`, `check_local_alarms`.
2. Xác minh plugin Prometheus đã bật trên lab.
3. Đọc `/metrics` và `/metrics/detailed`.
4. Tạo bảng queue Ready/Unacked và ACK counter/gauge (nếu có traffic lab).
5. Nêu lý do Management UI rates trễ và Prometheus phù hợp lưu dài hạn.
6. Ghi giới hạn: không test mất quorum hay broker disk full trên shared system.

**Đạt:** Không dùng một probe làm kết luận toàn hệ thống khỏe, phân biệt gauge/counter.

### Bài H — Hoàn thiện runbook sự cố và kiểm kê thao tác có hại

1. Nhận một case giả định: UI 403, CLI auth failed, app ACK/s thấp.
2. Với từng case, chỉ ra tầng auth/network/protocol phù hợp.
3. Viết ba lệnh **read-only** đầu tiên cho từng case.
4. Liệt kê thao tác phải xin change approval: purge, delete queue, close connection, reset, policy mutate.
5. Xây checklist verify sau sửa: UI/API/CLI + AMQP confirms/ACK + business SLO.
6. Nêu cách bảo vệ password/cookie/tokens trong logs và tickets.

**Đạt:** Có runbook xác định blast radius và không “chữa” lỗi bằng thao tác có nguy cơ mất dữ liệu.

### 21.1. Checklist trước khi tác động RabbitMQ production

- [ ] Đã xác định chính xác môi trường/cluster, vhost, queue, node và chủ sở hữu.
- [ ] Biết công cụ đang dùng HTTP API, AMQP hay Erlang distribution.
- [ ] Đã dùng lệnh read-only để kiểm tra hiện trạng và backup cần thiết.
- [ ] User tags và resource permissions đáp ứng least privilege.
- [ ] Management/CLI ports giới hạn ở mạng tin cậy, TLS được verify.
- [ ] Đã xác minh queue type/quorum membership/stream status khi liên quan.
- [ ] Không poll danh sách objects quá dày gây overhead.
- [ ] Không dùng UI Get messages/API POST /get như read-only query.
- [ ] Không purge/delete queues hoặc close connections nếu chưa có business impact plan.
- [ ] Có change approval, audit logs, rollback và owner.
- [ ] Xác định điều kiện dừng/change rollback và SLO sau thay đổi.
- [ ] Có data reconciliation bằng message/event IDs nếu phát sinh redelivery.

### 21.2. Tiêu chí nghiệm thu kiến thức

| Mã | Bằng chứng | Trạng thái mẫu |
| --- | --- | --- |
| TC-01 | Phân biệt HTTP 15672 và AMQP 5672 | PENDING |
| TC-02 | Management plugin đang enabled/listener đúng | PENDING |
| TC-03 | UI, HTTP API và CLI cùng nhận diện một queue | PENDING |
| TC-04 | Dùng đúng URL `%2F` cho default vhost | PENDING |
| TC-05 | Biết GET queue khác POST /get | PENDING |
| TC-06 | `rabbitmqadmin` v2 so với `rabbitmqctl` | PENDING |
| TC-07 | Hiểu management tag vs resource permission | PENDING |
| TC-08 | Xem health/alarms và queue-type specific status | PENDING |
| TC-09 | Phân biệt metrics gauge/counter | PENDING |
| TC-10 | Không dùng destructive action trong triage | PENDING |
| TC-11 | Có runbook theo phạm vi auth/network/protocol | PENDING |
| TC-12 | Cleanup chỉ Docker lab, giữ volume nếu cần | PENDING |

**PENDING không phải PASS.** Đây là bài kiến thức/thực hành hướng dẫn; người học phải chạy trên môi trường lab, ghi log thực và xác minh, không tự đánh dấu các lệnh đã được kiểm thử chỉ vì có ví dụ.

## 22. Câu hỏi tự kiểm tra và tài liệu tham khảo

### 22.1. Câu hỏi

1. Management UI dùng giao thức gì để giao tiếp với RabbitMQ?
2. Tại sao Management UI được coi là ứng dụng client của HTTP API?
3. Vì sao Java `ConnectionFactory` không thể kết nối port 15672 để gửi AMQP?
4. Port AMQP không TLS/TLS thường là bao nhiêu?
5. HTTP API và UI có port mặc định nào?
6. Prometheus RabbitMQ plugin dùng endpoint/port nào?
7. Erlang distribution/EPMD phục vụ những trao đổi nào?
8. `rabbitmqctl` dùng username/password HTTP hay Erlang cookie?
9. `rabbitmqadmin` v2 dùng giao thức và cách auth nào?
10. Vì sao rabbitmqadmin v2 không thay thế hoàn toàn rabbitmqctl?
11. Một Management user có tag `management` khác `monitoring` ở đâu?
12. Tag `administrator` có tự cấp mọi AMQP resource perms không?
13. `configure`, `write` và `read` được gán theo scope nào?
14. Vì sao user guest không nên được remote-login từ Internet?
15. `%2F` có ý nghĩa gì trong API URL?
16. Vì sao queue tên `orders.work` ở vhost `orders` khác vhost `/`?
17. `GET /api/queues/{vhost}/{name}` trả về thông tin gì?
18. HTTP `POST /api/queues/.../get` có đọc message theo nghĩa read-only không?
19. `DELETE /api/queues/.../contents` ảnh hưởng Ready/Unacked thế nào?
20. Vì sao không dùng HTTP API publish/get làm data plane chính?
21. Khi nào cần pagination ở HTTP API?
22. `GET /api/definitions` có phải full backup messages không?
23. Khi UI 15672 lỗi nhưng Java publish thành công, tầng nào nên điều tra trước?
24. HTTP 401 và 403 khác nhau thế nào?
25. RabbitMQ CLI lỗi authentication dù Management UI login được có thể do gì?
26. `rabbitmq-diagnostics ping` chứng minh gì?
27. `check_running` khác `check_local_alarms` thế nào?
28. `rabbitmqctl list_queues` khác `list_channels` thế nào?
29. Từ Unacked cao, truy vết queue→consumer→channel→connection ra sao?
30. Vì sao consumer count nhiều không chứng minh business throughput cao?
31. Cluster có hai node running trên ba node, có đủ chứng minh mọi quorum queue online không?
32. Công cụ nào kiểm tra quorum status?
33. Tại sao streams cần kiểm tra trạng thái riêng?
34. Vì sao plugin chưa enable có thể khiến CLI thiếu subcommand?
35. Vì sao management statistics không thích hợp lưu metrics nhiều tháng?
36. `collect_statistics_interval` đổi có trade-off nào?
37. Phân biệt Prometheus gauge và counter trong Ready/ACK.
38. Vì sao không dùng `rate(messages_ready[5m])` để tính ACK/s?
39. Khi publisher confirm ACK, có chứng minh consumer DB commit không?
40. Vì sao `mandatory basic.return` quan trọng khi kiểm tra routing?
41. Khi nào việc đóng connection có thể gây duplicate deliveries?
42. Vì sao `purge_queue` không chữa lỗi ACK treo?
43. Một tài khoản monitoring nên có management tags và resource permissions nào?
44. Nếu HTTP API nằm sau reverse proxy, cần chú ý điều gì với `%2F` và TLS?
45. Điều kiện nào phải đạt trước khi thực hiện lệnh thay đổi topology trên production?

### 22.2. Tài liệu RabbitMQ và Spring chính thức

- [RabbitMQ — Management Plugin](https://www.rabbitmq.com/docs/management)
- [RabbitMQ — HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference)
- [RabbitMQ — rabbitmqadmin v2, HTTP API CLI](https://www.rabbitmq.com/docs/management-cli)
- [RabbitMQ — CLI Tools](https://www.rabbitmq.com/docs/cli)
- [RabbitMQ — rabbitmqctl Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8)
- [RabbitMQ — rabbitmq-diagnostics Manual](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8)
- [RabbitMQ — rabbitmq-plugins Manual](https://www.rabbitmq.com/docs/man/rabbitmq-plugins.8)
- [RabbitMQ — rabbitmq-queues Manual](https://www.rabbitmq.com/docs/man/rabbitmq-queues.8)
- [RabbitMQ — rabbitmq-streams Manual](https://www.rabbitmq.com/docs/man/rabbitmq-streams.8)
- [RabbitMQ — Networking](https://www.rabbitmq.com/docs/networking)
- [RabbitMQ — Access Control, User Tags and Resource Permissions](https://www.rabbitmq.com/docs/access-control)
- [RabbitMQ — Configuration](https://www.rabbitmq.com/docs/configure)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams)
- [RabbitMQ — Upgrading and Maintenance](https://www.rabbitmq.com/docs/upgrade)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Docker Image](https://hub.docker.com/_/rabbitmq)
- [Spring Boot — AMQP Messaging](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Spring AMQP — Connections](https://docs.spring.io/spring-amqp/reference/amqp/connections.html)
- [Kubernetes — StatefulSet](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/)

**Kết luận:** Management UI, HTTP API và các CLI tools giúp quan sát, cấu hình và vận hành RabbitMQ, nhưng chúng có **đường kết nối, quyền hạn và giới hạn khác nhau**. Dùng AMQP/Java/Spring để chuyển message; dùng HTTP UI/API và `rabbitmqadmin` để quản trị có kiểm soát; dùng core CLI với Erlang cookie khi cần chẩn đoán node; dùng Prometheus cho metrics dài hạn. Luôn nhìn từ queue đến ứng dụng và nghiệp vụ trước khi kết luận message đã được xử lý thành công.


