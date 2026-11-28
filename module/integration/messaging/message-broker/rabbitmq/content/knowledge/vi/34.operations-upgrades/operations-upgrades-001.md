# Dùng `rabbitmqctl`, `rabbitmq-diagnostics` và `rabbitmqadmin` đúng mục đích

## 1. Một broker, ba công cụ, ba cách tiếp cận

Khi vận hành RabbitMQ, người quản trị thường gặp ba công cụ:

- `rabbitmqctl`: CLI quản trị **node, cluster và tài nguyên broker** qua cơ chế giao tiếp của RabbitMQ/Erlang.
- `rabbitmq-diagnostics`: CLI kiểm tra **sức khỏe, cấu hình runtime, kết nối nội bộ và dấu hiệu sự cố** của RabbitMQ node.
- `rabbitmqadmin`: CLI quản lý/quan sát **đối tượng qua RabbitMQ Management HTTP API**, có thể chạy từ máy khác nếu mạng, chứng chỉ và quyền truy cập cho phép.

Ba công cụ có mục tiêu giao nhau ở một số chỗ nhưng **không thể thay thế tùy tiện**. Một lệnh `rabbitmq-diagnostics ping` thành công không chứng minh queue cụ thể còn quorum; một lệnh `rabbitmqctl cluster_status` trả đủ nodes không chứng minh Java client có quyền publish; một HTTP response thành công từ `rabbitmqadmin` không chứng minh Erlang distribution giữa cluster members hoạt động hoàn toàn khỏe.

### Bài toán mở đầu

`Order Service` dùng Spring AMQP publish `OrderCreated` vào exchange `orders.events.x`, routing tới quorum queue `orders.created.q`. SRE nhận cảnh báo: publisher confirm chậm, consumer không nhận message, một node vừa được nâng cấp. Ba nhóm câu hỏi xuất hiện:

1. **Node có chạy và tham gia cluster không?** Dùng `rabbitmq-diagnostics` và `rabbitmqctl` để xem runtime/cluster.
2. **Queue, exchange, binding và vhost có đúng không?** Dùng `rabbitmqctl` hoặc `rabbitmqadmin` với quyền và cú pháp tương ứng.
3. **Message có thực sự đi qua và được xử lý không?** Kết hợp CLI/HTTP API với logs Java/Spring, publisher confirms, consumer ACK, retry/DLQ và kết quả database.

Bài nằm trong chương **Vận hành và nâng cấp** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Module hướng đến hệ thống nhắn tin bất đồng bộ, exchange, queue, binding, routing, Java/Spring AMQP, publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

**Mục tiêu sau bài học:**

1. Chọn đúng CLI cho câu hỏi vận hành thay vì đoán theo tên lệnh.
2. Hiểu cơ chế kết nối và quyền hạn: Erlang node/cookie khác Management HTTP user/password/TLS.
3. Thực hiện được nhóm lệnh **chỉ đọc** trước khi thay đổi trạng thái cluster hoặc queue.
4. Phân biệt liveness process, readiness node, queue quorum và end-to-end application health.
5. Nhận biết các thao tác có thể làm mất message, thay đổi metadata hoặc ngắt kết nối client.
6. Viết quy trình kiểm tra trước/sau upgrade, tình huống CLI lỗi và ma trận thử nghiệm trong lab.

## 2. Bảng chọn công cụ trong 30 giây

| Cần trả lời | Ưu tiên dùng | Tại sao |
| --- | --- | --- |
| Broker node có phản hồi Erlang ping? | `rabbitmq-diagnostics ping` | Kiểm tra giao tiếp tới node đích, không cần Management plugin. |
| RabbitMQ application đã chạy? | `rabbitmq-diagnostics check_running` | Khác với process Erlang có tồn tại nhưng app chưa sẵn sàng. |
| Node đang mở listener nào? | `rabbitmq-diagnostics listeners` | Quan sát runtime port/protocol, tránh đoán 5672/5671. |
| Có resource alarm tại node? | `rabbitmq-diagnostics check_local_alarms` hoặc lệnh diagnostics version hỗ trợ | Giúp tìm tình trạng disk/memory pressure. |
| Cluster membership và running nodes? | `rabbitmqctl cluster_status` | Quan sát cluster ở mặt phẳng node. |
| Danh sách vhost/user/permission? | `rabbitmqctl list_vhosts`, `list_users`, `list_permissions` | Quản trị broker và kiểm tra quyền theo vhost. |
| Queue, exchange, binding, policy? | `rabbitmqctl list_queues/list_exchanges/list_bindings/list_policies` | Truy vấn topology qua CLI node. |
| Muốn quản trị HTTP từ máy khác? | `rabbitmqadmin`, Management HTTP API | Dùng HTTPS/API với account/permissions; không cần Erlang cookie trên máy từ xa. |
| Tạo/sửa topology từ pipeline quản trị? | `rabbitmqadmin`/HTTP API hoặc công cụ IaC được tổ chức cho phép | Thao tác có audit, quyền hạn và xác minh sau thay đổi. |
| Mất quorum queue leader hoặc members? | `rabbitmqctl cluster_status` + queue status/`rabbitmq-queues` được version hỗ trợ | **Không** suy majority từ số node TCP reachable. |
| Thay đổi cluster membership có rủi ro? | Runbook version-specific và công cụ được hỗ trợ, không dùng lệnh tùy hứng | Có thể ảnh hưởng dữ liệu, quorum và ứng dụng đang chạy. |
| Xác minh publish/consume thành công? | Test ứng dụng + confirms/returns/ACK/DB | CLI liệt kê queue không thể chứng minh nghiệp vụ đã hoàn tất. |

**Quy tắc lựa chọn:** nếu câu hỏi liên quan **tiến trình node/cluster**, bắt đầu với `rabbitmq-diagnostics` hoặc `rabbitmqctl`. Nếu liên quan **quản trị tài nguyên qua HTTP** từ mạng được cấp quyền, cân nhắc `rabbitmqadmin`. Nếu liên quan **kết quả một event**, cần thêm bằng chứng ở ứng dụng và broker.

## 3. Ba mặt phẳng kết nối khác nhau

```mermaid
flowchart LR
    OP["Máy vận hành / SRE"] --> D["rabbitmq-diagnostics"]
    OP --> C["rabbitmqctl"]
    OP --> A["rabbitmqadmin"]
    D --> ERL["Erlang distribution + cookie"]
    C --> ERL
    ERL --> N["RabbitMQ node"]
    A --> HTTP["Management HTTP(S) API + user/password"]
    HTTP --> MGMT["Management plugin / API listener"]
    MGMT --> N
    JAVA["Java / Spring AMQP app"] --> AMQP["AMQP TCP/TLS + vhost/permissions"]
    AMQP --> N
```

### 3.1. `rabbitmqctl` và `rabbitmq-diagnostics`

Hai CLI này thường liên lạc với **RabbitMQ Erlang node** qua cơ chế distribution, cần:

- Tên node đích đúng, thường dạng `rabbit@hostname`.
- Cơ chế shortname hoặc longname thống nhất và hostname resolution hoạt động.
- **Erlang cookie** đúng theo nguyên tắc bảo mật.
- Network/port cho Erlang distribution nếu điều khiển node từ máy khác.
- Phiên bản CLI tương thích với broker và quyền thực thi phù hợp.

Chúng **không** đăng nhập vào AMQP bằng `spring.rabbitmq.username/password`. Việc có password của Java service **không cấp** khả năng chạy `rabbitmqctl reset`. Ngược lại, có Erlang cookie để chạy CLI **không chứng minh** account AMQP của ứng dụng có quyền vào vhost.

### 3.2. `rabbitmqadmin`

`rabbitmqadmin` sử dụng RabbitMQ **Management HTTP API**, cần:

- Management plugin/API listener đang bật trên broker hoặc endpoint quản trị.
- DNS/TCP/HTTPS route từ máy chạy công cụ tới API.
- Management user/credential phù hợp, quyền vào vhost và quyền tài nguyên cho thao tác cụ thể.
- Chứng chỉ CA/hostname verification nếu dùng HTTPS.

Quản trị qua HTTP có lợi khi chạy từ máy vận hành/automation được cấp quyền mà **không phải sao chép Erlang cookie** ra ngoài host/container chứa RabbitMQ.

### 3.3. Java/Spring AMQP là đường thứ tư

Ứng dụng Java dùng AMQP 0-9-1 trên `5672` hoặc AMQPS trên `5671` **khi listener tương ứng được cấu hình**. Management API thường dùng `15672` (HTTP) hoặc `15671` (HTTPS) nếu được bật; các port là giá trị phổ biến chứ không bảo đảm mọi cài đặt đều dùng.

Không dùng `rabbitmqadmin` thay cho consumer ứng dụng để chứng minh idempotency, database commit hoặc publisher confirm latency; cũng không gửi message qua `rabbitmqctl` như thể đây là một producer Java thông thường.

## 4. Preflight trước khi chạy bất kỳ CLI nào

Trước khi bấm Enter trên một máy có quyền vận hành production:

1. Xác định **environment** (`dev`/`staging`/`production`), cluster, hostname, nodename và vhost.
2. Xác định CLI binary và **phiên bản**; syntax/field names có thể khác giữa releases.
3. Kiểm tra quyền/credential cần dùng; tránh in password hoặc Erlang cookie ra logs.
4. Phân loại lệnh là **read-only**, **change topology**, **change runtime**, hay **destructive/data-loss risk**.
5. Kiểm tra lệnh có chạy trên **một node** hay tác động đến toàn cluster/vhost.
6. Với lệnh thay đổi: có change request, backup/rollback, người duyệt và tiêu chí dừng rõ ràng.

### Tra `help` của đúng binary

```bash
# Trên host/container có RabbitMQ CLI tương ứng.
rabbitmqctl --help
rabbitmq-diagnostics --help

# rabbitmqadmin có nhiều dòng phiên bản (legacy v1 và v2).
rabbitmqadmin --help
```

Với những lệnh có help theo subcommand, xem trực tiếp, ví dụ:

```bash
rabbitmqctl help list_queues
rabbitmqctl help cluster_status
rabbitmq-diagnostics help listeners
```

Các cú pháp trợ giúp và field names cần được kiểm chứng theo bản RabbitMQ đang chạy. Nếu `rabbitmqadmin` v2 đã cài, **đừng sao chép nguyên lệnh v1** rồi kỳ vọng cùng options/command hierarchy. Nếu `rabbitmqadmin` không có sẵn, việc Management plugin bật **không tự cài CLI binary trên máy người vận hành**.

### Nhớ đặt đúng node và vhost

`rabbitmqctl`/`rabbitmq-diagnostics` hỗ trợ cách nhắm tới node theo tùy chọn CLI tùy phiên bản, thường là `-n rabbit@mq-1` hoặc `--node rabbit@mq-1`:

```bash
# Ví dụ kiểm tra node cụ thể, cần nodename/DNS/cookie hợp lệ.
rabbitmq-diagnostics -n rabbit@mq-1 ping
rabbitmqctl -n rabbit@mq-1 cluster_status
```

Với queue/exchange, luôn nêu vhost rõ khi cần, ví dụ `-p orders`. Vhost mặc định `/` không phải vhost `orders`; một queue trùng tên tại hai vhosts vẫn là **hai tài nguyên khác nhau**.

## 5. `rabbitmq-diagnostics`: kiểm tra tình trạng thực tế của node

`rabbitmq-diagnostics` phù hợp cho **diagnostic checks**, trạng thái RabbitMQ application, listeners và các dấu hiệu liên quan tới môi trường runtime. Đây thường là công cụ đầu tiên khi hỏi “broker đang chạy không?”.

### 5.1. Lộ trình kiểm tra từ nông tới sâu

```bash
# 1. Erlang node đích có phản hồi?
rabbitmq-diagnostics -q ping

# 2. RabbitMQ application đang chạy trên node?
rabbitmq-diagnostics -q check_running

# 3. Node hiện có listeners nào?
rabbitmq-diagnostics listeners

# 4. Thông tin chi tiết runtime, resource, plugins và phiên bản.
rabbitmq-diagnostics status

# 5. Kiểm tra resource alarms cục bộ.
rabbitmq-diagnostics -q check_local_alarms
```

Các lệnh `-q` được dùng khi muốn output ngắn hơn và tập trung vào exit status; mức độ im lặng/format cụ thể phụ thuộc version. Không giả định mọi subcommand diagnostics chỉ đọc: có thể có các lệnh phục vụ điều khiển hoặc xử lý kỹ thuật; kiểm tra help trước khi chạy lệnh lạ.

### 5.2. `ping` không bằng readiness của queue

Một RabbitMQ node có thể trả lời `ping` trong khi:

- RabbitMQ application đang dừng, vừa khởi động hoặc chưa sẵn sàng nhận AMQP connections.
- AMQP listener không được bật hoặc firewall chặn client.
- Disk/memory alarm đang tác động tới publish.
- Một quorum queue thiếu majority do replica/offline/partition.
- User/permission/vhost của ứng dụng sai.

Do vậy, `ping` là một **liveness signal cục bộ**, không phải một “end-to-end application health check”. Khi broker vừa upgrade hoặc khởi động lại, nên kiểm tra tiếp `check_running`, `listeners`, cluster/queue health và một luồng publish/consume được phép.

### 5.3. `listeners` trả lời câu hỏi gì?

Ví dụ điều cần tìm trong kết quả:

| Listener quan sát được | Ý nghĩa | Không chứng minh |
| --- | --- | --- |
| AMQP TCP `5672` | Có listener AMQP plaintext theo cấu hình node. | Client ngoài node được firewall cho phép. |
| AMQP TLS `5671` | Có listener TLS cho AMQP. | Cert SAN/CA/hostname verification hợp lệ từ Java. |
| Management HTTP `15672` | HTTP API/UI listener hoạt động nếu plugin đúng. | AMQP publish có thể route tới queue. |
| Management HTTPS `15671` | API/UI qua HTTPS nếu đã cấu hình. | Quorum queues đều khỏe. |
| Prometheus `15692` | Metrics HTTP listener nếu plugin bật. | Metrics scrape từ network của Prometheus thành công. |

Giá trị port chỉ là **mặc định thường gặp**; output thực tế mới là bằng chứng. Một service dùng port `5671` sẽ thất bại nếu broker chỉ có listener `5672`. Ngược lại, có listener TLS không đủ để khẳng định Java client tin CA và dùng hostname khớp SAN.

### 5.4. Lệnh `status` nên được dùng đúng lúc

`rabbitmq-diagnostics status` cung cấp nhiều thông tin runtime như phiên bản, listeners, alarms, memory và môi trường Erlang/RabbitMQ tùy phiên bản. Nó hữu ích khi tạo **ảnh chụp trạng thái** trước/sau bảo trì.

Tuy nhiên:

- Output có thể dài và thay đổi format sau nâng cấp; đừng parse bằng regex dựa vào vị trí dòng cố định.
- Không đăng toàn bộ output nội bộ ra kênh công khai. Có thể có hostname, paths và thông tin môi trường cần bảo vệ.
- Nếu không liên lạc được node qua Erlang distribution, lỗi `status` không tự chứng minh AMQP TCP cũng chết: cần kiểm tra các mặt phẳng mạng tách biệt.
- Một node trả `status` tốt vẫn có thể có một queue đang lỗi; tiếp tục bằng `rabbitmqctl` hoặc HTTP API.

### 5.5. Chọn health check đúng cấp độ

| Cấp độ | Câu hỏi | Tín hiệu/kiểm tra |
| --- | --- | --- |
| Process liveness | Erlang process có hiện diện và phản hồi? | `rabbitmq-diagnostics ping`. |
| Application running | RabbitMQ application đã chạy? | `rabbitmq-diagnostics check_running`. |
| Node resource health | Node có alarms/áp lực tài nguyên? | `check_local_alarms`, `status`, Prometheus. |
| Listener readiness | Có socket AMQP cần thiết? | `listeners` và TCP/TLS test từ runtime client. |
| Cluster health | Members nào running, network partition? | `rabbitmqctl cluster_status` trên các nodes liên quan. |
| Queue data availability | Queue cần dùng có leader/majority? | Queue-specific status/tooling theo version. |
| Application result | Message có route, confirm, consume, ACK và commit? | Integration test có `eventId` riêng, application metrics/logs/DB. |

Đối với Kubernetes readiness/liveness probes, tránh đưa phép thử tác động nghiệp vụ hoặc quét tất cả queues vào probe chạy mỗi vài giây. Một probe quá nặng có thể tự tạo tải khi broker đang phục hồi. Health checks phải phù hợp mục đích; sử dụng metrics/alerts riêng cho quorum/business availability.

## 6. `rabbitmqctl`: quan sát và quản trị node/cluster

`rabbitmqctl` có cả lệnh **đọc trạng thái** lẫn lệnh **thay đổi/rủi ro cao**. Nhóm lệnh dưới đây chủ yếu là truy vấn đọc; mọi lệnh cần chạy tại đúng node, vhost và RabbitMQ version đã xác định.

### 6.1. Quan sát node và membership

```bash
# Node local hoặc node đích đã được cấu hình.
rabbitmqctl status
rabbitmqctl cluster_status
```

`cluster_status` giúp phân biệt **các nodes là members** với **các nodes đang running** theo output phiên bản. Một node offline vẫn có thể còn trong metadata membership; vì vậy **“đủ ba tên node” không đồng nghĩa ba nodes online**.

Với quorum queue N=3, majority là 2. Nhưng phép đếm là **voting members của queue đó**, không phải tổng broker nodes: cluster có năm nodes nhưng queue chỉ có ba voting members vẫn cần 2/3; một node mới join **không tự trở thành replica của mọi queue**.

### 6.2. Quan sát vhost, users và permissions

```bash
# Danh sách vhosts và users (không trả plaintext password).
rabbitmqctl list_vhosts
rabbitmqctl list_users

# Permissions trong vhost orders.
rabbitmqctl list_permissions -p orders
```

Trong RabbitMQ, quyền `configure`/`write`/`read` thường được khai báo bằng patterns áp dụng theo tài nguyên trong vhost. Một user có quyền **login vào vhost** chưa chắc được phép declare queue hoặc publish tới một exchange. Không sửa bằng cách cấp `.*` hoặc administrator cho mọi service khi chưa tìm đúng nguyên nhân.

**Tránh truy vấn lệnh sửa quyền trong lúc điều tra mà không có change approval.** `list_permissions` chỉ đọc; `set_permissions` là thay đổi bảo mật và có thể mở quyền quá rộng.

### 6.3. Quan sát queues và backlog

```bash
# Các trường phổ biến; kiểm tra rabbitmqctl help list_queues trên version hiện hành.
rabbitmqctl list_queues -p orders \
  name messages_ready messages_unacknowledged consumers

# Có thể bổ sung type/durable trong những phiên bản hỗ trợ.
rabbitmqctl list_queues -p orders name type durable
```

Giải thích:

- `messages_ready`: message đang chờ có thể được giao.
- `messages_unacknowledged`: deliveries đã gửi nhưng consumer chưa ACK.
- `consumers`: số consumers đăng ký với queue ở thời điểm truy vấn.
- `type`: ví dụ classic hoặc quorum tùy queue được khai báo.

Không suy `messages_ready=0` nghĩa “mọi event đã xử lý thành công”: có thể còn `unacknowledged`, đã dead-letter sang queue khác, bị chuyển thành event mới hoặc đã mất do policy/TTL. Hãy đối chiếu consumer logs/DB và DLQ theo `messageId`/`correlationId`.

**Hiệu năng lệnh quan sát:** nếu broker có hàng chục nghìn queues/connections, truy vấn liệt kê toàn bộ có thể tốn tài nguyên và tạo output rất lớn. Chỉ gọi khi cần, dùng filter/field lựa chọn được version hỗ trợ, và ưu tiên Prometheus/Management API cho các dashboard thường xuyên.

### 6.4. Quan sát exchanges, bindings và policies

```bash
rabbitmqctl list_exchanges -p orders name type durable
rabbitmqctl list_bindings -p orders
rabbitmqctl list_policies -p orders
```

Khi publisher có confirm ACK nhưng consumer không thấy message, so sánh **exchange name, routing key, binding và queue/vhost**:

```text
Publisher:
  vhost=orders
  exchange=orders.events.x
  routingKey=orders.created

Broker:
  exchange orders.events.x (direct)
  binding orders.created -> queue orders.created.q

Consumer:
  vhost=orders
  queue=orders.created.q
```

Nếu thiếu binding, RabbitMQ có thể nhận publish và trả confirm ACK nhưng message không tới queue mong muốn. Để phát hiện unroutable, publisher cần `mandatory=true`/returned message hoặc cơ chế alternate exchange phù hợp.

### 6.5. Quan sát connections/channels khi có sự cố

Các phiên bản RabbitMQ hỗ trợ truy vấn connections/channels và field names khác nhau:

```bash
# Bản ví dụ: tham khảo rabbitmqctl help list_connections/list_channels.
rabbitmqctl list_connections name user vhost state
rabbitmqctl list_channels
```

Thông tin nên kiểm tra:

- Có bao nhiêu client connections tới từng node và từ ứng dụng nào?
- Có reconnect storm sau rolling upgrade hoặc thay DNS/LB không?
- Channel count/consumer count có thay đổi bất thường?
- Có nhiều connections tới node chuẩn bị drain không?
- Client đã kết nối đúng vhost và user chưa?

Output có thể chứa địa chỉ mạng, user identifiers hoặc thông tin nhạy cảm. Chỉ thu thập/vận chuyển trong hệ thống quan sát được phân quyền.

## 7. `rabbitmqadmin`: quản trị qua Management HTTP API

`rabbitmqadmin` là công cụ hữu ích khi SRE/automation cần **truy vấn hoặc quản trị topology từ xa qua HTTP(S)**. Nó không phải đường Erlang distribution và không sử dụng Erlang cookie.

### 7.1. Điều kiện tiên quyết

1. RabbitMQ Management plugin/API đã bật và listener HTTP(S) hoạt động ở broker/LB.
2. Endpoint Management (ví dụ `https://mq-admin.internal.example:15671`) có DNS/TCP/TLS reachable **từ nơi chạy CLI**.
3. Management user được tạo với quyền phù hợp, vhost đúng và tài nguyên cho phép.
4. CLI được cài trong máy vận hành/container automation; không giả định nó có sẵn trên laptop chỉ vì RabbitMQ server cài plugin.
5. Version CLI được xác định. **Rabbitmqadmin v1 (legacy) và v2 có interface khác nhau**.

### 7.2. Quan trọng: cú pháp v1 và v2 không giống nhau

Ví dụ lệnh thường thấy của **legacy rabbitmqadmin v1**:

```bash
# Cú pháp thuộc dòng rabbitmqadmin v1; chỉ chạy với phiên bản xác nhận hỗ trợ.
rabbitmqadmin list vhosts
rabbitmqadmin list exchanges
rabbitmqadmin list queues
rabbitmqadmin list bindings
```

Một số dòng **rabbitmqadmin v2** tổ chức subcommands theo tài nguyên, chẳng hạn `rabbitmqadmin queues list` thay vì `rabbitmqadmin list queues`. Vì CLI options, cách cấp credentials/config file và output format thay đổi theo phiên bản, **bắt buộc xem `rabbitmqadmin --help` và trợ giúp của phiên bản được cài** trước khi sao chép lệnh vào script.

Không đưa username/password thật vào command-line flags hoặc URL: chúng có thể hiện trong shell history, process list và automation logs. Hãy dùng **cơ chế config/secret injection được chính CLI version hỗ trợ** và bảo vệ file credentials theo chính sách tổ chức. Khi cần dùng Management HTTP API qua HTTPS, phải giữ kiểm tra chứng chỉ; không dùng `--insecure`/bỏ xác minh TLS như cách sửa lỗi SAN/CA trong production.

### 7.3. Khi nào nên dùng Management API?

| Trường hợp | Lợi ích | Điều kiện/rủi ro |
| --- | --- | --- |
| Query queues/exchanges/bindings từ máy quản trị được phép | Không cần Erlang cookie và distribution ports. | API endpoint và user/vhost permissions phải đúng. |
| Tự động hóa tạo topology bằng IaC | Có thể audit changes và áp desired state. | Sai vhost/policy có thể ảnh hưởng hàng loạt queues. |
| Liệt kê thông tin cho portal/dashboard | HTTP response có thể xử lý bằng công cụ. | Phân trang/khối lượng dữ liệu có thể lớn; không spam API. |
| Quan sát một node qua Management API | Có thể dùng interface quen thuộc cho remote operator. | Plugin/endpoint hỏng không đồng nghĩa RabbitMQ AMQP hỏng. |
| Thiết lập policy/permissions | Quản lý tập trung theo change process. | Có thể thay đổi queue behavior, routing, TTL/DLX; không dùng để “thử” tùy tiện. |

### 7.4. Khi không có `rabbitmqadmin`: dùng API với quyền đọc

Nếu được cấp quyền truy cập API và dùng HTTPS, có thể kiểm tra một tập queues trong **vhost `orders`** với API:

```bash
# Chạy từ terminal tương tác an toàn; curl hỏi password vì --user chỉ có username.
# CA file phải là CA được tổ chức tin cậy, không dùng -k/--insecure.
curl --fail --silent --show-error \
  --cacert /path/to/ca.pem \
  --user "$RABBITMQ_USERNAME" \
  "https://mq-admin.internal.example:15671/api/queues/orders"
```

Nếu vhost là `/`, trong URL Management API phải URL-encode thành `%2F` ở path segment tương ứng. Vhost có ký tự đặc biệt khác cũng cần encode đúng. Câu lệnh ở trên chỉ minh họa **đọc tài nguyên từ endpoint đã được tổ chức cho phép**; API response có thể lớn và chứa thông tin topology nội bộ, không đưa thẳng lên kênh công khai.

**Chú ý Windows PowerShell:** shell khác nhau có cú pháp biến môi trường khác nhau; ví dụ Bash `"$RABBITMQ_USERNAME"` không thể dán nguyên vào PowerShell rồi kỳ vọng cùng hiệu quả. Trong PowerShell, có thể dùng `$env:RABBITMQ_USERNAME`, nhưng vẫn cần nhập secret an toàn theo quy trình và tránh lưu vào command history.

### 7.5. Phân biệt Management account với AMQP account

Một account có permission `read` trên queue chưa chắc có Management tags/quyền API phù hợp. Ngược lại, đăng nhập được Management UI không đảm bảo ứng dụng có `write` vào exchange trong vhost cụ thể. Khi gặp HTTP `401/403` hoặc AMQP `ACCESS_REFUSED`, hãy kiểm tra **đúng mặt phẳng auth**, không chỉ reset password cho mọi thành phần.

## 8. Phân loại lệnh trước khi chạy: read-only khác destructive

Không phải cứ có chữ “admin” trong tên công cụ là lệnh đó nguy hiểm, nhưng một số subcommand có thể **ngắt ứng dụng, thay đổi định nghĩa tài nguyên, mất dữ liệu** hoặc làm cluster mất quorum. Người vận hành phải đọc chính xác command, target node/vhost và phạm vi.

| Nhóm | Ví dụ | Ảnh hưởng | Quy trình |
| --- | --- | --- | --- |
| **Quan sát** | `rabbitmq-diagnostics ping/status/listeners`; `rabbitmqctl cluster_status/list_queues` | Chủ yếu đọc, có thể gây tải nếu query lớn. | Có thể dùng theo quyền quan sát; lưu kết quả tối thiểu. |
| **Sửa quyền** | `rabbitmqctl set_permissions`, tạo/xóa user | Thay access của clients. | Change approval, least privilege, thử ở lab, audit. |
| **Sửa topology** | Tạo/xóa queue/exchange/binding qua HTTP API/`rabbitmqadmin` | Thay routing, loại bỏ tài nguyên có message. | IaC/change request, backup/validation, rollback theo từng loại tài nguyên. |
| **Thay policy** | `rabbitmqctl set_policy` hoặc API policy update | Có thể đổi TTL, DLX, max-length, queue behavior. | Đánh giá existing queues, xung đột `x-arguments`, khả năng tác động tới retention. |
| **Drain/maintenance** | Lệnh maintenance được version hỗ trợ | Có thể dịch chuyển traffic, leader, connections. | Runbook được phê duyệt, kiểm tra queue/replicas và client reconnect. |
| **Stop application/node** | `rabbitmqctl stop_app`, stop/shutdown theo công cụ được hỗ trợ | Gián đoạn broker trên node, có thể trigger failover. | Kiểm tra quorum/leader và vận hành từng node. |
| **Reset/forget member** | `rabbitmqctl reset`, `force_reset`, `forget_cluster_node` | **Rủi ro cao** với metadata/dữ liệu/quorum/cluster membership. | Chỉ theo playbook khôi phục và được phê duyệt; không phải troubleshooting mặc định. |
| **Delete/purge** | Xóa queue, purge queue qua API/CLI | Có thể mất message chưa được xử lý. | Không dùng để “cho dashboard sạch”; xác nhận scope/retention và phương án hồi phục. |

### 8.1. Vì sao `reset` không phải lệnh sửa lỗi kết nối?

`rabbitmqctl reset` trên node được quản trị có thể xóa trạng thái RabbitMQ local, khiến node rời cluster hoặc mất tài nguyên/dữ liệu tùy tình huống; `force_reset` càng cần quy trình cụ thể. Nếu Java báo `UnknownHostException` hoặc `ACCESS_REFUSED`, chạy `reset` không giải quyết DNS hoặc AMQP user permissions, còn có thể tạo sự cố lớn.

Tương tự, `forget_cluster_node` là thao tác riêng cho trường hợp loại node khỏi membership khi điều kiện phù hợp, **không làm message chỉ tồn tại trên node hỏng xuất hiện lại** và không tự chữa quorum queue mất majority. Không thực hiện trên production chỉ vì một node đang tạm mất network.

### 8.2. `purge_queue` và `delete_queue` khác nhau

- **Purge queue** loại bỏ các messages đang ready trong queue theo semantics API/queue type, nhưng **không** đồng nghĩa hủy được mọi delivery đã giao và chưa ACK ở consumers. Tính dữ liệu đã mất cần dựa trên trạng thái thực tế.
- **Delete queue** xóa resource queue, gắn với việc mất messages trong queue và ảnh hưởng tới consumers/producers/routing. Queue có thể được tự khai báo lại bởi RabbitAdmin/clients, nhưng message cũ không được “phục hồi tự động” nhờ tên trùng.

Một backlog lớn có thể do consumer DB chậm, poison messages hoặc mạng WAN lỗi. Giải pháp là tăng năng lực xử lý, retry/DLQ và capacity, **không** purge dữ liệu nghiệp vụ để chỉ số `messages_ready` giảm.

### 8.3. “Lệnh thay đổi an toàn” vẫn cần pre/post checks

Ví dụ cập nhật policy TTL qua CLI có vẻ ít nguy hiểm hơn xóa queue, nhưng có thể khiến messages hết hạn sớm rồi chuyển DLX/biến mất theo cấu hình. Để thay:

1. Chụp policy/topology hiện tại bằng lệnh đọc.
2. Đánh giá queue types, `x-arguments` và thứ tự ưu tiên policy/operator policy.
3. Test trên môi trường tương ứng với production.
4. Triển khai có phiên bản/approval/rollback.
5. Theo dõi queue depth, DLQ, publish confirm outcomes và consumer processing.

Đừng áp một regex policy rộng như `.*` lên mọi queue trong vhost nếu mục tiêu chỉ là một nhóm nhỏ.

## 9. Tình huống A: Java kết nối bị lỗi, broker vẫn healthy

Khi ứng dụng Spring Boot báo `UnknownHostException`, `Connection refused`, `SSLHandshakeException` hoặc `ACCESS_REFUSED`, **không** giả định lỗi ở cluster metadata.

```mermaid
flowchart TD
    A["Spring AMQP không kết nối"] --> B{"Client runtime resolve DNS?"}
    B -->|Không| C["Sửa DNS/FQDN/network namespace"]
    B -->|Có| D{"TCP tới AMQP listener hoạt động?"}
    D -->|Không| E["Kiểm tra listeners, firewall, LB, NetworkPolicy"]
    D -->|Có| F{"TLS handshake / hostname verification đúng?"}
    F -->|Không| G["Kiểm tra AMQPS port, SAN, CA và SNI"]
    F -->|Có| H{"AMQP login/vhost được phép?"}
    H -->|Không| I["Kiểm tra user, password, vhost, permissions"]
    H -->|Có| J["Kiểm tra exchange/queue/binding và queue health"]
```

### Phân vai các công cụ

- `rabbitmq-diagnostics listeners`: broker đang lắng nghe AMQP/AMQPS trên port nào?
- `rabbitmqctl list_vhosts`, `list_permissions -p orders`: vhost/permissions có đúng?
- `rabbitmqadmin` hoặc Management API: đối chiếu topology bằng tài khoản có quyền phù hợp.
- **Từ chính runtime Java:** DNS resolve, TCP, TLS hostname và AMQP handshake; không thể xác minh hết bằng CLI trên broker.

Ví dụ test từ máy client có OpenSSL (chỉ khi mạng/CA được phép):

```bash
# Kiểm tra TLS tới listener AMQPS, không thử Management API ở port này.
openssl s_client \
  -connect mq.internal.example:5671 \
  -servername mq.internal.example \
  -verify_hostname mq.internal.example \
  -CAfile /path/to/approved-ca.pem
```

Kết nối TLS thành công chưa chứng minh user/vhost/queue có quyền. Một account có thể login nhưng vẫn bị từ chối publish do `write` permission ở exchange. Không sửa lỗi AMQP bằng cách expose Erlang distribution port `25672` ra internet.

## 10. Tình huống B: publish được confirm nhưng consumer không nhận

Giả sử Spring AMQP báo một lần `CorrelationData` nhận ACK; consumer `@RabbitListener` không có log xử lý `evt-101`.

### Bước 1 — Phân biệt confirm với routing

```text
Producer:
  messageId=evt-101
  exchange=orders.events.x
  routingKey=orders.created
  vhost=orders
  confirm=ACK
  returned=?

Consumer:
  queue=orders.created.q
  vhost=orders
  ACK/business outcome chưa rõ
```

Confirm ACK chỉ xác nhận publish được broker xử lý theo contract; nếu không có queue/binding phù hợp, message có thể **không được route**, và khi `mandatory=true` phải xem returned message. Vì vậy:

1. Kiểm tra `rabbitmqctl list_exchanges -p orders` hoặc Management API tương đương.
2. Kiểm tra `rabbitmqctl list_bindings -p orders` và routing key; chú ý exchange type (`direct/topic/fanout/headers`).
3. Xem queue thực tế: `messages_ready` và `messages_unacknowledged`.
4. Xem consumer registration, concurrency/prefetch, error/retry/DLQ và permission.
5. Đối chiếu `messageId`, `correlationId` và trạng thái DB/outbox; không kết luận “đã xử lý” từ queue depth.

### Bước 2 — Dùng lệnh đọc để đối chiếu topology

```bash
rabbitmqctl list_exchanges -p orders name type durable
rabbitmqctl list_bindings -p orders
rabbitmqctl list_queues -p orders \
  name messages_ready messages_unacknowledged consumers
```

Nếu exchange hoặc queue được tạo trong vhost `/` nhưng app kết nối vào `orders`, tên trùng nhau **không có nghĩa cùng resource**. Đừng tạo thêm resource bằng `rabbitmqadmin` như một “fix nhanh” khi chưa xác định quyền sở hữu topology.

### Bước 3 — Điều tra consumer acknowledgement

Nếu `messages_unacknowledged` cao:

- Consumer có đang xử lý DB/API chậm, giữ message in-flight?
- Có prefetched deliveries nhiều nhưng thread pool không đủ xử lý?
- Listener có transaction/error handler khiến ACK bị trì hoãn?
- Có connection/channel mới sau failover, delivery đang được redeliver?

Nếu `messages_ready` cao nhưng `consumers=0`, điều tra listener lifecycle, Java DNS/AMQP auth/vhost, queue name và `@RabbitListener` registration trước khi thay topology.

## 11. Tình huống C: broker chạy nhưng quorum queue không khả dụng

Node A, B, C thuộc cùng cluster. Một queue quan trọng có ba voting members, cần majority `2/3`. Khi hai members offline hoặc bị partition, publisher có thể kết nối TCP tới node A nhưng queue **không thể đáp ứng ghi với quorum**.

```mermaid
flowchart LR
    P["Publisher Java"] --> A["RabbitMQ node A: running"]
    A --> Q["orders.created.q: quorum N=3"]
    Q --> B["member B: offline"]
    Q --> C["member C: offline"]
    Q --> R["Không có 2/3 majority"]
```

Để điều tra:

```bash
# 1. Quan sát membership/running nodes.
rabbitmqctl cluster_status

# 2. Xem queue type/identity trong vhost.
rabbitmqctl list_queues -p orders name type

# 3. Xem các công cụ quản trị quorum queue đúng version.
rabbitmq-queues help
rabbitmq-queues help quorum_status
```

Nếu phiên bản có hỗ trợ subcommand quorum status phù hợp:

```bash
# Cú pháp minh họa, xác minh help trên bản broker đang chạy.
rabbitmq-queues quorum_status -p orders orders.created.q
```

**Không suy queue quorum chỉ từ `rabbitmqctl cluster_status`.** Số voting members của **từng queue** có thể khác tổng RabbitMQ nodes. Một quorum queue có N=3 cần 2, N=5 cần 3. Thêm node thứ tư vào cluster không tự bảo đảm có một bản sao của queue nằm trên node ấy.

Khi mất quorum, không dùng `rabbitmqctl force_reset`/`forget_cluster_node` tùy tiện để “cho queue ghi tiếp”. Cần đánh giá nguyên nhân network/storage và playbook khôi phục dữ liệu của **đúng queue type/version**, bảo vệ minority state và các bản sao còn lại.

## 12. Tình huống D: HTTP Management API lỗi nhưng AMQP vẫn chạy

Một ứng dụng Java vẫn publish/consume bình thường, trong khi `rabbitmqadmin` báo connection timeout, HTTP `401/403` hoặc `503`:

| Lỗi | Phân lớp | Nên kiểm tra |
| --- | --- | --- |
| `rabbitmqadmin: command not found` | Công cụ chưa cài trên máy client. | Binary/path/version; không phải broker AMQP health. |
| DNS timeout tới `mq-admin` | Resolver/network của máy vận hành. | DNS từ runtime admin, VPN, firewall. |
| TLS SAN/CA mismatch | HTTP(S) transport security. | Cert Management listener/LB, CA/hostname verification. |
| HTTP `401` | Authentication không thành công. | Credential và authentication backend; không log password. |
| HTTP `403` | Authorization/permissions hạn chế. | User management tag/vhost/resource permissions. |
| HTTP `404` | Endpoint/API path hoặc object không tồn tại. | API path, URL encoding vhost, version/resource. |
| HTTP `5xx` | API/backend/proxy/plugin có vấn đề. | Management plugin/listener, reverse proxy, broker runtime. |
| Erlang CLI vẫn chạy, HTTP API lỗi | Mặt phẳng Management có vấn đề riêng. | Dùng diagnostics/ctl kiểm tra node, điều tra Management. |

**Không mở port HTTP management công khai** để giải quyết một lỗi mạng tạm thời. Management API là bề mặt quản trị nhạy cảm; dùng mạng nội bộ/VPN, HTTPS, identity và permissions.

## 13. Dùng CLI trước, trong và sau rolling upgrade

Với một RabbitMQ cluster đang phục vụ publisher confirms, quorum queues, Spring AMQP consumers và retry/DLQ, nâng cấp node phải được coi là **một thay đổi stateful**. Mục tiêu của CLI là giúp người vận hành **thu thập bằng chứng và xác minh điều kiện chuyển bước**, không đơn thuần chạy một chuỗi lệnh cho đủ.

### 13.1. Trước nâng cấp: chụp baseline

Những điều cần lưu:

- RabbitMQ/Erlang versions, plugin/feature-flag compatibility và upgrade path được phiên bản đích hỗ trợ.
- Cluster membership, running nodes, partitions/resource alarms và hostnames/nodenames.
- Quorum queue/stream leaders và replicas, queue data availability/majority.
- Exchange/queue/binding/policy/vhost definitions, user/permission topology.
- AMQP connections/channels/consumers và tải hiện tại; queue ready/unacked/DLQ.
- Publisher confirm ACK/NACK/unknown rate, consumer throughput, end-to-end latency và business SLA.
- Backup/restore plan gồm **definitions và message data** đúng công nghệ/lưu trữ, thời gian thực hiện thử nghiệm khôi phục.

Các lệnh đọc phổ biến để tạo baseline:

```bash
rabbitmq-diagnostics status
rabbitmq-diagnostics listeners
rabbitmq-diagnostics -q check_local_alarms

rabbitmqctl cluster_status
rabbitmqctl list_vhosts
rabbitmqctl list_policies -p orders
rabbitmqctl list_queues -p orders \
  name type messages_ready messages_unacknowledged consumers

# Lệnh/khả năng quan sát feature flags phụ thuộc phiên bản.
rabbitmqctl help list_feature_flags
```

Nếu bản broker hiện hành hỗ trợ `rabbitmqctl list_feature_flags`, dùng nó theo help để kiểm tra trạng thái feature flags. **Không bật tất cả feature flags hoặc thay đổi tương thích cluster** chỉ vì đang xem baseline: một số thay đổi có thể không thể tắt và ảnh hưởng khả năng downgrade.

#### Definitions backup không phải message backup

Một file exported definitions có thể chứa vhosts, users (thường dữ liệu xác thực dưới dạng an toàn theo API), exchanges, queues, bindings, policies và parameters tùy phương pháp/phiên bản. Nó **không tương đương bản sao toàn bộ messages đang nằm trong queue**.

Để có RPO/RTO phù hợp, cần thiết kế backup/restore dựa trên storage/queue type, trạng thái cluster, replication và ứng dụng outbox/replay. Không công bố “đã backup RabbitMQ” chỉ vì `rabbitmqadmin export` trả về một JSON file chứa topology.

### 13.2. Kiểm tra compatibility và kế hoạch từng node

Trước rolling upgrade:

1. Đọc upgrade path được hỗ trợ cho **cặp phiên bản nguồn → đích**, Erlang runtime, plugins, feature flags, queue types và các giới hạn mixed-version.
2. Có rollback strategy thực tế: không phải mọi feature flag/data format mới đều hỗ trợ downgrade.
3. Xác minh cluster healthy **trước** khi bắt đầu, không upgrade khi quorum queue đang thiếu majority hoặc disk alarm chưa xử lý.
4. Đánh giá số voting members của từng queue quan trọng: tắt một node sẽ để lại đủ majority không?
5. Chọn canary node hoặc một staging cluster giống production để thử toàn bộ thay đổi.
6. Bảo đảm clients (Java/Spring) có reconnect/backoff/confirm unknown handling và idempotency.

**Không tự xây một “rolling upgrade bất kỳ” khi RabbitMQ version/queue type yêu cầu quy trình riêng**. Nếu chạy RabbitMQ Cluster Operator, đi theo cơ chế upgrade/reconcile được operator và bản RabbitMQ hỗ trợ thay vì chỉnh node bằng CLI ngoài desired state.

### 13.3. Trước khi bảo trì một node: drain khác remove membership

RabbitMQ có một số công cụ hỗ trợ maintenance/drain theo version, có thể bao gồm `rabbitmq-upgrade`:

```bash
# Chỉ kiểm tra trợ giúp; KHÔNG thay đổi node state.
rabbitmq-upgrade --help
rabbitmq-upgrade help drain
rabbitmq-upgrade help revive
```

Lệnh drain thực tế, khả năng chuyển leader/connection và điều kiện sử dụng **phụ thuộc phiên bản**. Drain không đồng nghĩa mọi quorum voting members/stream replicas/classic queue data đã được di chuyển; việc **loại node khỏi cluster membership** là một quy trình khác. Chỉ áp dụng sau khi đọc đúng documentation/runbook và có preflight queue placement.

Về client:

- Đưa node khỏi LB để không nhận **new connections** trong giai đoạn bảo trì.
- Các AMQP TCP connections hiện có có thể tồn tại lâu; chỉ bỏ backend LB không tự đóng chúng.
- Khi connection bị cắt, consumer unacked deliveries có thể redeliver.
- Publisher confirm outcome có thể không rõ nếu kết nối mất trước khi ACK/NACK đến client.
- Event ID ổn định/idempotent consumer là biện pháp xử lý duplicate, không thể “cam kết exactly-once” bằng CLI drain.

### 13.4. Sau một node được nâng cấp: đừng chỉ dừng ở `ping`

Lần lượt xác minh:

```bash
rabbitmq-diagnostics -q ping
rabbitmq-diagnostics -q check_running
rabbitmq-diagnostics listeners
rabbitmq-diagnostics -q check_local_alarms
rabbitmqctl cluster_status
rabbitmqctl list_queues -p orders \
  name type messages_ready messages_unacknowledged consumers
```

Tiếp tục quan sát queue-specific leader/members và client reconnection. **Không** để node kế tiếp bị dừng chỉ vì node mới trả ping nếu các quorum replicas chưa khỏe/bắt kịp hoặc producer confirm latency đang ngoài ngưỡng.

Một số queues có thể vẫn healthy mặc dù một node đang offline, nhưng cluster đã **mất khả năng chịu thêm một lỗi**. Trước bước upgrade tiếp theo, cần khôi phục mức dự phòng theo kế hoạch.

### 13.5. Sau toàn bộ rolling upgrade

So sánh với baseline:

| Lớp | Trước nâng cấp | Sau nâng cấp cần chứng minh |
| --- | --- | --- |
| Node/cluster | Danh sách members, versions, alarms. | Mọi node dự kiến running và compatible, không có partitions/alarms mới. |
| Queue availability | Quorum/leader/replica placement. | Voting members/leader healthy, availability theo SLO. |
| Topology | Exchanges, bindings, queues, policies. | Definitions đúng theo IaC; không tạo resource nhầm vhost. |
| Client | Connections/channels, retry/confirm. | Spring AMQP reconnect/consume ổn, no runaway reconnect storm. |
| Data | Backlog/outbox/retention/consumer progress. | Không có mất dữ liệu bất ngờ hoặc DLQ spike; replay/reconciliation đầy đủ. |
| Performance | Confirm latency p50/p95/p99 và consumer rate. | SLO vẫn đạt; không chỉ “CPU thấp hơn”. |
| Security | Listeners/TLS/users/permissions. | Không mở port hoặc tăng privilege ngoài kế hoạch. |
| Monitoring | Metrics/traces/log queries. | Alarms/dashboards vẫn hoạt động sau plugin/API thay đổi. |

Không công bố rollback là “dễ” nếu việc upgrade thay đổi queue metadata, storage hoặc feature flags mà downgrade không được hỗ trợ. Trường hợp đó cần **kế hoạch forward recovery** hoặc khôi phục được chứng minh trên staging.

## 14. Tự động hóa kiểm tra chỉ đọc với exit code

Automation nên xuất trạng thái rõ ràng, dừng khi preflight fails, tránh ghi credential vào logs. Ví dụ Bash dùng các lệnh đã xác minh trên version của môi trường:

```bash
#!/usr/bin/env bash
set -euo pipefail

echo "[preflight] node ping"
rabbitmq-diagnostics -q ping

echo "[preflight] application running"
rabbitmq-diagnostics -q check_running

echo "[preflight] local resource alarms"
rabbitmq-diagnostics -q check_local_alarms

echo "[preflight] cluster membership snapshot"
rabbitmqctl cluster_status

echo "[preflight] queue backlog snapshot for vhost orders"
rabbitmqctl list_queues -p orders \
  name messages_ready messages_unacknowledged consumers

echo "[preflight] completed"
```

Đây là **script quan sát** chạy trên host/container có CLI đúng cookie/nodename. Nó chưa xác minh quorum members của mọi queues, chưa đo publisher confirm/consumer DB và chưa đánh giá chất lượng của tất cả các nodes. Nếu `-q` check thất bại, `set -e` khiến script dừng và trả nonzero; khi dùng trong CI/CD, cần capture status/alert đúng, **không bỏ lỗi bằng `|| true`**.

### 14.1. Không tạo một health endpoint quá nặng

Một cron chạy `list_queues` trên hàng trăm nghìn queues mỗi 1 giây có thể tạo tải thừa. Một startup probe liên tục kết nối Erlang distribution cũng có overhead riêng. Phân chia:

- **Liveness/readiness probe:** check nhẹ, ổn định, đúng mục tiêu.
- **Monitoring:** Prometheus hoặc Management metrics theo tần suất phù hợp.
- **Incident snapshot:** truy vấn chi tiết theo vhost/queue khi cần điều tra.
- **Change gate:** kiểm tra queue/cluster/application reliability trước bước rolling upgrade.

Nên đưa timeout và giới hạn mức song song vào automation gọi CLI, để tránh tạo hàng loạt process treo khi node không phản hồi.

### 14.2. Đối chiếu CLI với metrics và logs

`rabbitmqctl list_queues` cho biết backlog tại một thời điểm; để biết **tốc độ tăng/giảm**, cần chuỗi thời gian metrics. `rabbitmq-diagnostics check_local_alarms` có thể báo trạng thái node hiện tại, trong khi Prometheus giúp xác định cảnh báo bắt đầu từ lúc nào. `rabbitmqadmin` qua HTTP API có thể giúp backend quản trị hiển thị snapshot, nhưng không nên gọi API quá dày để thay thế một hệ metrics.

Với event-driven workflow, ưu tiên các log fields `messageId`/`correlationId`/`traceId`, publisher confirms và consumer business status để nối dữ liệu CLI với một sự kiện thực; queue depth một mình không có tính định danh message.

## 15. Bảo mật và phân quyền công cụ vận hành

### 15.1. Bảo vệ Erlang cookie và distribution ports

`rabbitmqctl` và `rabbitmq-diagnostics` có thể có quyền tác động rộng khi kết nối được tới broker node bằng Erlang cookie. Vì vậy:

- Không đưa Erlang cookie vào Git, CI logs, chat, URL hoặc file backup không mã hóa.
- Hạn chế ai có thể đọc cookie file hoặc thực thi lệnh trong container RabbitMQ.
- Chỉ cho phép Erlang distribution/EPMD giữa các peers và máy quản trị thực sự cần.
- Không mở port Erlang distribution trên public load balancer chỉ để công cụ CLI chạy từ laptop.
- Ghi audit cho thao tác runtime nguy hiểm và không dùng chung quyền quản trị với service account Java publisher.

### 15.2. Bảo vệ Management HTTP API

- Chỉ expose qua private network/VPN/approved bastion hoặc endpoint được kiểm soát.
- Ưu tiên HTTPS với CA và hostname verification; không dùng insecure skip verification.
- Cấp Management user/tags và vhost resource permissions theo **least privilege**.
- Không nhúng password trong command-line process arguments, HTTP URLs hoặc script được commit.
- Phân tách tài khoản quan sát chỉ đọc và tài khoản deploy topology có quyền write/configure.
- Hạn chế quyền export definitions/quan sát users, vì output có thể chứa cấu hình nội bộ.

### 15.3. Tạo quy trình điều hành có hai bước phê duyệt

Với lệnh sửa cluster membership, xóa/purge queue, rotate secrets hoặc áp policy có tác động dữ liệu:

1. Một người chuẩn bị **read-only evidence**: target cluster/node/vhost, bản snapshot, lý do và phạm vi.
2. Người có trách nhiệm duyệt **exact command/API request** và rollback/forward recovery.
3. Thực hiện vào maintenance window, log request ID/change ID và operator.
4. Reread kết quả từ CLI và test Java/Spring AMQP theo event ID test.
5. Đóng change chỉ khi queue availability, security, confirm/error rates và business SLO đạt.

CLI là công cụ mạnh, nhưng chất lượng vận hành phụ thuộc **scope, kiểm chứng và quy trình** nhiều hơn tốc độ gõ lệnh.

## 16. Ma trận kiểm thử CLI trên RabbitMQ lab cô lập

Không dùng cluster production/dùng chung để cố tình stop node, thay password, reset cookie, xóa queue, làm đầy disk hoặc mất majority. Mỗi ca bên dưới cần dùng broker/vhost/queue test riêng, có quyền truy cập đã được phê duyệt và đủ log/bằng chứng.

| Ca | Mục tiêu kiểm tra | Lệnh/đường thực hiện | Kết quả mong đợi |
| --- | --- | --- | --- |
| **T1 — Node reachable** | CLI có kết nối Erlang tới broker. | `rabbitmq-diagnostics ping`. | Exit code thành công trên node test đang chạy; không khẳng định queue healthy. |
| **T2 — Application chạy** | Phân biệt Erlang process và RabbitMQ app. | `rabbitmq-diagnostics check_running`. | Trạng thái app được phản ánh đúng; nếu app đã dừng hợp lệ trong lab, check không pass. |
| **T3 — Listener thực tế** | Xác định cổng AMQP và Management đang bật. | `rabbitmq-diagnostics listeners`. | Port/protocol khớp cấu hình broker; không nhầm Management 15672 với AMQP 5672. |
| **T4 — Local alarm** | Kiểm tra báo động tài nguyên. | `rabbitmq-diagnostics check_local_alarms`, metrics. | Snapshot alarm có ý nghĩa; không dùng destructive stress test trên production. |
| **T5 — Cluster membership** | Running vs configured nodes. | `rabbitmqctl cluster_status`. | Phân biệt member offline với running; CLI từ node được phép truy cập. |
| **T6 — Vhost isolation** | Trùng tên queue ở hai vhosts. | `rabbitmqctl list_queues -p ...`. | Chỉ trả tài nguyên của đúng vhost. |
| **T7 — Read permissions** | Xác định user có read/write/configure ở đâu. | `rabbitmqctl list_permissions -p ...`. | Quyền được diễn giải theo regex resources, không suy từ việc user tồn tại. |
| **T8 — Exchange và binding** | Xác minh topology của `OrderCreated`. | `list_exchanges`/`list_bindings` hoặc Management API. | Routing key/exchange/queue/vhost khớp hợp đồng message. |
| **T9 — Backlog ready/unacked** | Phân biệt message chưa giao và đã giao chưa ACK. | `rabbitmqctl list_queues ...`. | Ready/unacked được ghi riêng; không kết luận ready=0 nghĩa DB đã commit. |
| **T10 — Management plugin tắt** | Kiểm tra mặt phẳng HTTP độc lập. | `rabbitmqadmin` hoặc HTTPS API. | HTTP có thể thất bại trong khi Erlang CLI/AMQP vẫn hoạt động; không tự mở public Management. |
| **T11 — Management HTTP user thiếu quyền** | Phân biệt 401/403 với cluster health. | API bằng account test ít quyền. | Lỗi auth/permission đúng; không nâng lên administrator để thử. |
| **T12 — Legacy vs v2 rabbitmqadmin** | Xác định cú pháp theo version. | `rabbitmqadmin --help` và help subcommand. | Script chọn cú pháp hợp lệ, không dùng lẫn cấu trúc lệnh. |
| **T13 — Erlang cookie sai trong lab** | Phân biệt lỗi CLI distribution với AMQP authentication. | Chỉ test trên môi trường được phép và có cách phục hồi. | `rabbitmqctl` không liên lạc được; AMQP user/password không phải giải pháp sửa cookie. |
| **T14 — DNS/nodename sai** | Phân biệt shortname/longname mismatch. | `rabbitmq-diagnostics -n ... ping`. | Chẩn đoán đúng nodename/resolution thay vì reset node. |
| **T15 — Missing binding** | Confirm ACK nhưng message không tới queue. | App test publish mandatory + `list_bindings`. | Returned được ghi nhận; không coi confirm ACK là consumer processed. |
| **T16 — Consumer unacked** | Tìm consumer đang giữ delivery. | Queue fields + app logs. | Nhận diện unacked/ack lifecycle; không purge queue. |
| **T17 — Quorum queue thiếu member** | Phân biệt node liveness với queue majority. | Cluster test, queue-specific status. | Node còn ping nhưng queue mất majority không thể phục vụ bình thường. |
| **T18 — Rolling upgrade canary** | Dùng CLI xác minh từng bước nâng cấp. | Pre/post read-only snapshots và app synthetic event. | Chỉ chuyển node kế tiếp khi replication, confirms, consumer/DB ổn. |
| **T19 — Management HTTP TLS mismatch** | Kiểm tra hostname/CA. | HTTPS client/`rabbitmqadmin` với CA test. | Lỗi TLS được phân loại, không disable verification. |
| **T20 — Large topology** | Ước lượng chi phí truy vấn liệt kê queues/connections. | Dùng dataset lớn vừa đủ trong lab và đo thời gian/CPU. | Chọn tần suất quan sát phù hợp, không poll CLI nặng mỗi giây. |
| **T21 — Operator reconciliation** | Hiểu desired state trong Kubernetes. | Trên cluster lab dùng RabbitMQ Operator được hỗ trợ. | Không áp thay đổi thủ công rồi giả định operator sẽ giữ chúng. |
| **T22 — End-to-end xác nhận** | Xem CLI snapshot có dự đoán đúng business result không. | Java/Spring publish test event → consumer → DB. | Bằng chứng gồm confirm/routing, ACK/commit và trạng thái nghiệp vụ, không chỉ status/queue depth. |

### Cách đánh giá kết quả

Với mỗi ca ghi:

```text
Case ID / thời gian chạy:
Environment / RabbitMQ version / Erlang version:
CLI binary / version / command được dùng:
Target nodename / vhost / endpoint:
Tính chất command: READ_ONLY / MUTATING / DESTRUCTIVE:
Expected exit/result:
Actual exit/result:
Broker cluster/queue snapshot:
AMQP client test / publisher confirm / consumer result:
Khác biệt so với dự kiến:
Rollback/cleanup (chỉ lab):
```

Không ghi Erlang cookie, password, API token hoặc raw message nhạy cảm trong báo cáo. Với lệnh thay đổi/chặn mạng, ghi **dữ liệu test** và xác minh cleanup đã trả lab về trạng thái phù hợp.

## 17. Bài lab: một sự kiện, ba góc quan sát

### 17.1. Bước A — Tạo phạm vi an toàn

Chuẩn bị một RabbitMQ broker test và một ứng dụng Java/Spring AMQP test độc lập. Ví dụ các tài nguyên dự kiến:

| Thuộc tính | Giá trị lab |
| --- | --- |
| Virtual host | `orders` |
| Exchange | `orders.events.x` (`direct`) |
| Routing key | `orders.created` |
| Queue | `orders.created.q` (durable; có thể dùng quorum theo môi trường test) |
| Message ID | `evt-lab-001` |
| Workflow/correlation ID | `flow-lab-77` |
| Publisher | `Order Service` |
| Consumer | `Inventory Service` |

Các tên chỉ mang tính minh họa; không giả định resources đã tồn tại. Provision topology bằng cách được tổ chức cho phép (ví dụ IaC, test fixture hoặc Management API) và đảm bảo vhost/user/permissions đúng. **Không tạo/xóa resource trên production** chỉ để chạy bài học.

### 17.2. Bước B — Kiểm tra node và vhost trước khi publish

```bash
rabbitmq-diagnostics -q ping
rabbitmq-diagnostics -q check_running
rabbitmq-diagnostics listeners
rabbitmqctl cluster_status
rabbitmqctl list_vhosts
rabbitmqctl list_queues -p orders \
  name messages_ready messages_unacknowledged consumers
```

Ghi snapshot. Nếu broker chỉ chạy single-node lab, không yêu cầu `cluster_status` phải có ba names. Nếu dùng quorum queue ba members, phải thực sự có ba voting members và healthy majority trong lab — **không** suy từ việc có ba Docker containers với tên giống nhau.

### 17.3. Bước C — Xác minh routing bằng `rabbitmqctl` hoặc `rabbitmqadmin`

```bash
rabbitmqctl list_exchanges -p orders name type durable
rabbitmqctl list_bindings -p orders
```

Nếu dùng `rabbitmqadmin`, chọn cú pháp **đúng binary version** và endpoint Management API. Không để HTTP quản trị mở public chỉ để tiện làm lab.

Trước khi gửi event, người học phải chỉ ra:

1. Exchange có tồn tại trong `orders` hay không?
2. Binding đưa `orders.created` tới queue nào?
3. Queue đang có bao nhiêu consumers?
4. Queue có phải quorum không? Nếu có, majority/replica placement ra sao?
5. Có consumer khác trong cùng queue có thể nhận message test không?

### 17.4. Bước D — Java/Spring AMQP publish và consume

Mẫu cấu hình Spring Boot 3.x sử dụng một endpoint broker lab:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: orders
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Mẫu code gửi để minh họa logical ID của một sự kiện:

```java
import java.util.UUID;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;

String eventId = "evt-lab-001";
String workflowId = "flow-lab-77";
CorrelationData attempt = new CorrelationData(UUID.randomUUID().toString());

rabbitTemplate.convertAndSend(
        "orders.events.x",
        "orders.created",
        "{\"eventType\":\"OrderCreated\",\"orderId\":\"order-lab-001\"}",
        message -> {
            var properties = message.getMessageProperties();
            properties.setMessageId(eventId);
            properties.setCorrelationId(workflowId);
            properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
            properties.setContentType("application/json");
            return message;
        },
        attempt);

attempt.getFuture().whenComplete((confirm, error) -> {
    // Đây là callback, không nên làm DB/HTTP I/O nặng tại đây.
    if (error != null) {
        System.err.println("publish outcome unknown: " + eventId);
    } else if (confirm != null && confirm.isAck()) {
        System.out.println("broker confirm ACK: " + eventId);
    } else {
        System.out.println("broker confirm NACK or unknown: " + eventId);
    }
});
```

Đây là **mảnh code minh họa** dùng `RabbitTemplate` đã được cấu hình, không phải toàn bộ ứng dụng chạy độc lập. Bài lab cần kiểm tra `attempt.getReturned()`/mandatory return riêng để không coi ACK là “đã route tới queue”, và có **timeout policy cho pending confirms**. Một consumer thật phải ACK theo điểm commit nghiệp vụ, có idempotency nếu test retry sau outcome unknown.

### 17.5. Bước E — Tương quan ba nguồn dữ liệu

Ngay sau khi gửi:

1. **Ứng dụng:** lưu `eventId`, `correlationId`, confirm/return outcome.
2. **CLI:** xem queue `messages_ready`, `messages_unacknowledged` và consumers. Nếu xử lý quá nhanh, queue depth có thể bằng 0 trước khi bạn kịp đọc; không kết luận event chưa tới.
3. **Consumer/DB:** ghi nhận event đã xử lý, transaction commit hoặc processed-event ledger.

Ví dụ một timeline hợp lệ:

```text
T0  app: rabbit.publish.attempt eventId=evt-lab-001
T1  broker: publisher confirm ACK
T2  app: rabbit.consume.received eventId=evt-lab-001
T3  DB: business operation committed
T4  consumer: handler completed / ACK requested
```

T1 chưa chứng minh T3. T4 là mốc ứng dụng/container gửi ACK theo semantics tương ứng, không tự tạo một xác nhận từ broker rằng mọi side effect đã exactly-once. Nếu T2 không xảy ra, kiểm tra bindings, vhost, consumer registration, DLQ/retry và queue quorum.

### 17.6. Bước F — Lỗi có chủ đích, chỉ trong lab

Chọn một trong các tình huống:

- Gửi tới routing key không có binding để thấy `mandatory return`/confirm semantics.
- Tạm dừng consumer test để `messages_ready` tăng, rồi khôi phục và quan sát giảm.
- Gửi một message invalid schema test và quan sát retry/DLQ có giới hạn.
- Ngắt publisher connection khi đang đợi confirm, đánh dấu outcome unknown rồi retry cùng logical event ID.

**Không** tạo lỗi bằng cách xóa queue đang phục vụ người dùng, reset node, làm đầy disk hoặc mở network partition ở cluster production. Sau lab, chỉ xóa các resources **do chính lab tạo** theo thủ tục cleanup được phép.

## 18. Bảng chẩn đoán: lệnh nào khi thấy lỗi nào?

| Triệu chứng | Không kết luận vội | Kiểm tra ưu tiên | Hướng tiếp theo |
| --- | --- | --- | --- |
| `rabbitmqctl` báo `nodedown` | Broker process chắc chắn đã chết. | Nodename, DNS, Erlang cookie, EPMD/distribution network, `rabbitmq-diagnostics ping`. | Đọc node logs/OS service state, phân biệt CLI connectivity với AMQP. |
| `rabbitmq-diagnostics ping` thành công nhưng AMQP connect refused | Node ready cho Java. | `listeners`, firewall, LB, protocol/port. | Test TCP/TLS và AMQP từ chính runtime client. |
| `check_running` fails sau startup | Cluster cần reset. | Service startup logs, compatibility/plugin/resource alarms. | Sửa nguyên nhân được xác minh, không dùng `force_reset` tùy tiện. |
| `cluster_status` liệt kê node offline | Node còn running chỉ vì có tên trong membership. | Running vs configured nodes, partitions, host/network. | Đánh giá quorum queue members và recovery plan. |
| `list_queues` không thấy queue dự kiến | Queue chắc chắn đã mất. | Đúng vhost? Queue đã khai báo? Node/API target đúng cluster? | Đối chiếu topology owner/IaC và logs declare. |
| `list_queues` trả ready=0, unacked rất cao | Event đã xử lý xong. | Consumer prefetch, DB latency, ACK lifecycle. | Kiểm tra listener threads, retries, unacked aging. |
| Queue quorum thiếu majority | Chỉ cần thêm một broker node rồi queue sẽ healthy. | Voting members và leader của **queue cụ thể**. | Khôi phục quorum đúng playbook, kiểm tra replication. |
| HTTP Management trả `401` | Erlang cookie sai. | Account/API auth; URL và TLS, user secret. | Không chỉnh Erlang cookie để sửa HTTP Basic auth. |
| HTTP Management trả `403` | RabbitMQ node down. | User tags/vhost/resource permissions. | Dùng least-privilege change được duyệt. |
| HTTP Management trả `404` cho vhost `/` | API không hỗ trợ queue. | URL path, `%2F` encoding, resource tồn tại. | Kiểm tra endpoint và tên vhost/queue. |
| `rabbitmqadmin` báo unknown command | Management plugin bị hỏng. | `rabbitmqadmin --help`, CLI v1/v2 version. | Chọn cú pháp đúng binary đã cài. |
| API chạy nhưng `rabbitmqctl` không kết nối | RabbitMQ không còn phục vụ AMQP. | Cookie/nodename/distribution ports, node status. | Kiểm tra riêng AMQP listener và Management plugin. |
| `list_bindings` đúng nhưng consumer vẫn không nhận | Chắc chắn RabbitMQ mất message. | Queue readiness/quorum, consumer connection, DLQ, routing, ACK logs. | Theo dõi event ID end-to-end. |
| Publisher confirm ACK, returned message có mặt | Message đã vào queue. | Mandatory return reason, exchange/binding. | Sửa routing/topology; không đánh dấu delivered. |
| Disk alarm và publisher chậm | Tăng timeout là đủ. | `check_local_alarms`, disk free, queue backlog/retention. | Backpressure, giải quyết lưu trữ an toàn. |
| Plugin/CLI khác sau upgrade | Broker mất dữ liệu. | Binary versions, supported flags/subcommands, installed plugins. | Đọc help/version changelog, xác minh data/queue state. |
| Một node mất sau rename hostname | Cần reset toàn cluster. | RabbitMQ nodename/data volume/hostname mapping và peer discovery. | Làm theo replace-node/migration runbook. |
| Quorum status healthy nhưng nghiệp vụ chậm | Broker chắc chắn là bottleneck. | Publisher confirms, consumer/DB p99, ready/unacked. | Phân biệt queueing vs application processing. |
| Nhiều `rabbitmqctl list_connections` rất chậm | Cần chạy thường xuyên hơn. | Số connections, CLI overhead, management metrics. | Giảm tần suất/fields, dùng metrics cho time series. |
| Message biến mất khỏi main queue | Do ai đó purge. | DLX, TTL, consumer ACK, routing, queue policy, operator changes. | Điều tra event lineage và audit trước khi kết luận. |

## 19. Checklist thao tác an toàn cho SRE

### 19.1. Chuẩn bị công cụ

- [ ] Xác định đúng cluster, environment, namespace/host, RabbitMQ và Erlang versions.
- [ ] Nắm rõ ba mặt phẳng: Erlang distribution, Management HTTP API và AMQP client.
- [ ] Biết CLI binary version, tham khảo `--help`/subcommand help thay vì suy syntax.
- [ ] Erlang cookie được quản lý như secret; không đưa vào lệnh/log/CI artifact.
- [ ] Management HTTPS certificate/CA và user permissions được kiểm tra an toàn.
- [ ] Không mở Management hoặc distribution ports public để hỗ trợ debug tạm thời.
- [ ] Chỉ dùng tài khoản có quyền cần thiết; tài khoản read-only không được đột ngột tăng quyền.

### 19.2. Khi chẩn đoán

- [ ] Bắt đầu từ lệnh chỉ đọc `ping`/`check_running`/`listeners`/`status`.
- [ ] Đối chiếu `cluster_status` với running nodes; không chỉ đếm configured nodes.
- [ ] Với quorum queue, kiểm tra actual voting members và leader riêng.
- [ ] Luôn chỉ rõ vhost khi xem queues, exchanges, bindings và permissions.
- [ ] Biết `messages_ready` khác `messages_unacknowledged` và business completion.
- [ ] Không coi publisher confirm ACK là consumer/DB success.
- [ ] Kiểm tra lỗi TLS/DNS/TCP từ chính runtime Java client khi vấn đề là kết nối client.
- [ ] Khi HTTP API hỏng, kiểm tra Management/plugin/API chứ không suy toàn broker hỏng.
- [ ] Mọi log/metric được xem kèm timestamp, application deployment và `eventId`/`correlationId`.

### 19.3. Khi thay đổi/nâng cấp

- [ ] Có backup/recovery plan cho **definitions và dữ liệu message** theo queue type, đã thử restore.
- [ ] Đánh giá feature flags, version compatibility và lộ trình upgrade/downgrade.
- [ ] Kiểm tra quorum/leader/replica/alarms trước khi tắt từng node.
- [ ] Có canary/rolling plan với điều kiện dừng và không vượt quá lỗi member được quorum cho phép.
- [ ] Biết drain không đồng nghĩa loại node khỏi cluster hoặc chuyển mọi replica.
- [ ] Không chạy `reset`/`force_reset`/`forget_cluster_node` khi chưa có playbook phù hợp.
- [ ] Không purge/delete queue hoặc thay policy rộng chỉ để xóa symptom.
- [ ] Kiểm tra publisher unknown confirms, consumer redelivery và idempotency khi failover.
- [ ] Sau mỗi bước, xác minh node/cluster/queue/application state, không chỉ `ping`.
- [ ] Đảm bảo operator/IaC desired state tương thích với mọi thay đổi runtime.

### 19.4. Khi kết thúc incident/change

- [ ] Lưu bằng chứng read-only trong nơi được cấp quyền và redacted.
- [ ] Ghi rõ lệnh nào đã chạy, node/vhost nào là target, thời điểm và exit code.
- [ ] Xác minh queue topology, listener/TLS, permissions, quorum members và capacity vẫn như mong đợi.
- [ ] Xác minh event test với publisher confirm, routing và consumer/business result.
- [ ] Theo dõi backlog/DLQ/retry và p95/p99 trong một cửa sổ phù hợp.
- [ ] Ghi những điểm không chắc chắn (confirm unknown, dữ liệu cần reconciliation) thay vì tuyên bố thành công tuyệt đối.
- [ ] Cập nhật runbook/monitoring/automation khi upgrade thay đổi CLI syntax hoặc output format.

## 20. Câu hỏi tự kiểm tra

1. Ba công cụ `rabbitmqctl`, `rabbitmq-diagnostics` và `rabbitmqadmin` khác nhau về mục tiêu chính thế nào?
2. Công cụ nào thường dùng Erlang cookie? Công cụ nào dùng Management HTTP user/password?
3. Vì sao `rabbitmqadmin` có thể chạy từ máy ngoài broker mà không mang Erlang cookie, nếu được cấp quyền?
4. Một `rabbitmq-diagnostics ping` thành công có chứng minh AMQP queue còn quorum và ứng dụng đã publish thành công không?
5. `check_running` bổ sung thông tin gì so với `ping`?
6. Tại sao `listeners` không chứng minh client Java từ một VLAN khác có thể kết nối?
7. Cần xem lệnh nào để biết cluster có những nodes nào đang running?
8. Vì sao node offline vẫn có thể xuất hiện trong membership?
9. `list_queues` với `messages_ready`/`messages_unacknowledged` giúp chẩn đoán điều gì?
10. Khi `messages_ready=0`, tại sao không thể kết luận consumer đã commit nghiệp vụ?
11. Nếu publisher confirm ACK nhưng consumer không nhận, nên kiểm tra exchange, binding và routing key bằng lệnh nào?
12. `rabbitmqctl list_permissions -p orders` trả lời điều gì, và vì sao không nên cấp admin cho mọi consumer?
13. Quorum queue có ba voting members nhưng chỉ một online có thể phục vụ ghi như bình thường không?
14. Vì sao `rabbitmqctl cluster_status` không đủ để tính majority cho **mỗi queue**?
15. Khi nào cần xem thêm `rabbitmq-queues quorum_status` hoặc Management API queue-specific?
16. `rabbitmqadmin` v1 và v2 có thể có khác biệt gì khiến shell script cũ bị lỗi?
17. RabbitMQ Management plugin bật có nghĩa CLI `rabbitmqadmin` tự tồn tại trên mọi client machine không?
18. HTTP `401/403` khác lỗi Erlang distribution `nodedown` thế nào?
19. Nếu Management API báo 404 với vhost `/`, một nguyên nhân về path encoding là gì?
20. Vì sao không dùng `rabbitmqctl reset` khi Spring AMQP bị `UnknownHostException`?
21. Purge queue khác delete queue ra sao và vì sao cả hai đều nguy hiểm với message chưa xử lý?
22. Thay policy TTL có thể ảnh hưởng dữ liệu ra sao dù không xóa queue?
23. Vì sao definitions export không phải backup đầy đủ message data?
24. Trước rolling upgrade, cần kiểm tra feature flags, replica placement và client reconnect như thế nào?
25. Drain node khỏi LB có tự động đưa node đó ra khỏi cluster membership không?
26. Tại sao phải xác minh quorum/replication healthy **trước khi nâng cấp node tiếp theo**?
27. Khi CLI output format thay đổi, vì sao không nên parse bằng regex cứng theo cột/line cũ?
28. Khi broker trả confirm ACK nhưng `mandatory` returned message, operator phải diễn giải outcome thế nào?
29. Vì sao health probe chạy `list_queues` toàn cluster liên tục có thể phản tác dụng?
30. Những bằng chứng nào giúp xác nhận một incident RabbitMQ đã được khắc phục **ở tầng nghiệp vụ**?

## 21. Tình huống tổng hợp: chọn công cụ trước khi chọn giải pháp

Đội vận hành nhận cùng lúc ba cảnh báo:

- **Alert A:** Spring AMQP báo `UnknownHostException: mq.internal.example`.
- **Alert B:** Broker trên `mq-2` báo disk alarm và publisher confirms chậm.
- **Alert C:** Quorum queue `payments.confirmed.q` có ba voting members nhưng chỉ một member online.

Bạn **không** nên giải quyết tất cả bằng một lệnh reset hoặc restart RabbitMQ. Hãy lập kế hoạch:

| Alert | Công cụ/nguồn dữ liệu đầu tiên | Hướng điều tra |
| --- | --- | --- |
| A — client DNS | DNS/TCP test từ chính runtime client, rồi `rabbitmq-diagnostics listeners` nếu cần. | DNS resolver, FQDN, Kubernetes Service/LB, firewall, không sửa Erlang cookie. |
| B — resource alarm | `rabbitmq-diagnostics check_local_alarms/status`, Prometheus, backlog bằng `rabbitmqctl`. | Disk capacity, queue retention, consumer throughput và backpressure; không purge dữ liệu tùy tiện. |
| C — quorum | `rabbitmqctl cluster_status` + quorum queue-specific status. | Voting member placement, offline nodes, network partition, dữ liệu và recovery playbook. |

Khi A/B/C có nguyên nhân khác nhau, có thể dùng ba người phụ trách song song theo quy trình incident, nhưng mỗi thao tác thay đổi phải được điều phối để không làm cluster mất quorum thêm hoặc ngăn producer gửi các events cần recovery.

### Một mẫu câu trả lời SRE có bằng chứng

> “Node `mq-2` vẫn phản hồi diagnostics nhưng có local disk alarm. Cluster membership có ba nodes, song queue `payments.confirmed.q` chỉ có một trong ba voting members online nên queue không đủ majority. Management API trả HTTP thành công không thay đổi kết luận đó. Chúng tôi đã tạm giới hạn publish rate, giữ nguyên dữ liệu/outbox, đang xử lý node/network theo playbook và chỉ cho phép traffic phục hồi sau khi xác minh quorum, confirms, consumers và nghiệp vụ.”

Đây là câu trả lời **minh họa**, không phải nhận định về một môi trường đang chạy. Nội dung nêu rõ lớp nào đã có bằng chứng và lớp nào còn cần xác minh.

**Tiêu chí hoàn thành:** người học chọn đúng `rabbitmq-diagnostics` cho node health/listeners/alarms, `rabbitmqctl` cho cluster/vhost/topology/permissions và `rabbitmqadmin` cho quản trị HTTP API; biết sự khác biệt giữa Erlang cookie và HTTP/AMQP credentials; chạy lệnh đọc có đúng node/vhost; tránh `reset`, purge, delete hoặc thay policy không kiểm soát; và dùng dữ liệu CLI để xây runbook nâng cấp với kiểm tra quorum, replication, retries, publisher confirms và consumer business result. **Hoàn thành không chỉ là một CLI trả exit code 0**, mà là chứng minh cluster/queue và luồng Java/Spring AMQP vận hành đúng theo reliability SLO.
