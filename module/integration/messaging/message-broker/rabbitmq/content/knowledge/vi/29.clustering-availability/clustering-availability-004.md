# Khởi tạo cụm, thêm node và loại node có kế hoạch

## 1. Bài toán vận hành cụm RabbitMQ

Giả sử `Order Service` publish sự kiện đơn hàng qua RabbitMQ, còn `Inventory Service` tiêu thụ từ queue và cập nhật tồn kho. Khi hệ thống chạy trên một broker duy nhất, việc máy chủ lỗi, nâng cấp hệ điều hành hoặc thay phần cứng có thể khiến luồng message ngừng hoạt động. **RabbitMQ cluster** cho phép nhiều RabbitMQ nodes hợp tác, chia sẻ metadata và cung cấp nền tảng cho các kiểu queue/stream có khả năng nhân bản dữ liệu, từ đó cải thiện tính sẵn sàng nếu được thiết kế đúng.

Tuy nhiên, ba RabbitMQ nodes có tên trong cùng một cluster **không có nghĩa mọi message được sao chép lên cả ba node**. Việc tạo cluster, thêm một node hay xóa một node chỉ quản lý **membership**; muốn bảo vệ dữ liệu còn phải xét loại queue, vị trí replica, leader, đa số phiếu (quorum), persistence, publisher confirms, consumer acknowledgements và cách ứng dụng kết nối.

Bài thuộc chương **Cụm và tính sẵn sàng**, module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Phạm vi học bao gồm xây dựng hệ thống nhắn tin bất đồng bộ qua exchange, queue, binding, routing, Java Client hoặc Spring AMQP; publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

Sau bài học, bạn có thể:

1. Phân biệt **membership**, **quorum queue replica**, **leader**, **client endpoint** và tính bền vững của message.
2. Chuẩn bị DNS, Erlang cookie, storage, network và phiên bản trước khi bootstrap cụm.
3. Khởi tạo một cluster từ các node mới, thêm node có kế hoạch và xác minh membership.
4. Di chuyển/tái bố trí vai trò phục vụ dữ liệu trước khi loại node, tránh mất quorum và ảnh hưởng producer/consumer.
5. Hiểu sự khác nhau giữa **planned removal** và **quên một node đã chết**, cũng như các thao tác CLI nguy hiểm cần tránh.
6. Viết runbook kiểm chứng, rollback và thử nghiệm lỗi trong cluster test, không phá dữ liệu production.

## 2. Cluster giúp ích gì và không giúp gì?

Một RabbitMQ cluster có nhiều node, mỗi node chạy broker process riêng. Các node phối hợp để quản lý một số thông tin chung của cluster như users, vhosts, exchanges, queues và bindings, nhưng **nội dung message và độ sẵn sàng của từng queue** phụ thuộc kiểu queue và vị trí thành viên dữ liệu.

| Khái niệm | Vai trò | Điều dễ hiểu nhầm |
| --- | --- | --- |
| **Cluster node** | RabbitMQ process có `rabbit@hostname` và danh tính Erlang riêng. | Một node mới gia nhập không tự giữ bản sao mọi queue. |
| **Cluster membership** | Các node được xem là thành viên cùng cluster. | Không đồng nghĩa data replication. |
| **Metadata** | Định nghĩa exchange/queue/binding, users/vhosts và thông tin điều phối liên quan. | Chia sẻ metadata không làm message ở classic queue được sao chép. |
| **Classic queue** | Queue AMQP truyền thống, dữ liệu thường thuộc một node. | Đừng xem việc có 3 broker là 3 bản sao classic queue. |
| **Quorum queue** | Queue có nhiều thành viên và nhất quán qua Raft; cần đa số thành viên khả dụng. | Một cluster 3 node vẫn có thể có quorum queue chỉ với cấu hình/placement khác mong đợi. |
| **Stream** | Cấu trúc lưu trữ log, có cơ chế replica/leader riêng. | Thành viên stream không mặc nhiên trùng với quorum queue member. |
| **Client connection** | Một kết nối TCP/TLS tới một node/endpoint. | Cluster không tự chuyển một TCP connection đang sống sang node khác khi node đó chết. |

Ví dụ: có cluster `rabbit@mq-1`, `rabbit@mq-2`, `rabbit@mq-3`, một quorum queue có ba voting members đặt ở ba node. Khi một member chết, **hai member còn lại** vẫn tạo đa số (2/3) để tiếp tục phục vụ, với điều kiện leader election, tài nguyên và kết nối đều khả dụng. Nếu chỉ còn một member, queue không còn đa số; **không thể kỳ vọng queue tiếp tục ghi bình thường**.

Với classic queue đặt trên node đang lỗi, cluster membership của các node còn lại **không tự bảo đảm** queue ấy vẫn phục vụ được. Các phiên bản RabbitMQ hiện đại đã loại bỏ cơ chế classic mirrored queues cũ; dùng quorum queues/streams và kiến trúc phù hợp thay vì dựa trên những ví dụ mirrored queue lỗi thời.

### Sơ đồ cụm và replica

```mermaid
flowchart TB
    P[Spring AMQP / Java publisher] --> LB[Client endpoint / load balancer]
    C[Java / Spring consumer] --> LB
    LB --> N1[Node mq-1]
    LB --> N2[Node mq-2]
    LB --> N3[Node mq-3]
    N1 --- N2
    N2 --- N3
    N3 --- N1
    Q1[(Quorum queue member trên mq-1)] --- Q2[(Member trên mq-2)]
    Q2 --- Q3[(Member trên mq-3)]
    N1 -. hosts .-> Q1
    N2 -. hosts .-> Q2
    N3 -. hosts .-> Q3
```

`LB` là endpoint phía client, **không phải một thành phần RabbitMQ tự cung cấp cho mọi deployment**. Trong Kubernetes, cloud hay mạng nội bộ, tổ chức phải tự thiết kế Service, DNS, load balancer hoặc danh sách endpoint mà client có thể dùng để reconnect tới node khác.

## 3. Hai kiểu mở rộng: thêm node và thêm bản sao dữ liệu

Khi tăng số node từ 3 lên 4:

1. Node thứ tư phải gia nhập thành công và xuất hiện trong membership.
2. Broker phải chạy và giao tiếp được với các node đã có.
3. Quorum queue/stream nào cần dùng node mới phải được **xem xét replica membership, vị trí leader và chính sách cân bằng**.
4. Ứng dụng có thể cần cập nhật DNS/load balancer/client addresses để sử dụng node mới.

Không có bước nào được suy từ bước khác. **Thêm node không nhất thiết thêm replica**, và thêm replica không chứng minh publisher/consumer reconnect đúng qua node mới.

| Thao tác | Tác động chính | Điều phải kiểm tra thêm |
| --- | --- | --- |
| `join_cluster` | Ghi nhận một node gia nhập cluster theo workflow của phiên bản. | Cluster membership, alarms và trạng thái node. |
| Thêm member quorum queue | Tăng/di chuyển replica của **queue cụ thể**. | Replica bắt kịp, đa số phiếu, leader/placement. |
| Cân bằng leader | Phân bố leader workload giữa nodes. | Tải CPU, disk I/O, network và độ ổn định của queue. |
| Thêm endpoint vào load balancer | Cho client đường kết nối tới node mới. | Health check, TLS cert, DNS, auth/vhost và retry logic. |
| `forget_cluster_node` / reset thành viên | Thay đổi membership theo từng kịch bản. | Dữ liệu cần di chuyển và quorum của từng queue. |

## 4. Điều kiện tiên quyết trước khi tạo cluster

Một cluster ổn định phụ thuộc vào hệ điều hành, DNS, network và storage ít nhất ngang với các lệnh CLI. Nên chuẩn bị:

- **RabbitMQ/Erlang/OTP tương thích:** sử dụng cùng phiên bản RabbitMQ hoặc một tổ hợp mixed-version được quy trình upgrade chính thức hỗ trợ. Không đưa một node dùng phiên bản ngẫu nhiên vào cụm production.
- **Hostname và nodename ổn định:** ví dụ `rabbit@mq-1`, `rabbit@mq-2`, `rabbit@mq-3`. Mỗi tên phải đúng với DNS hoặc hostname resolution mà Erlang distribution sử dụng; nhất quán shortname hoặc longname (`--longnames` khi cần) trên tất cả nodes.
- **Erlang cookie thống nhất và được bảo vệ:** những node phải nhận diện/authenticate nhau bằng secret của Erlang distribution. Nó **khác** với mật khẩu AMQP của Java client.
- **Mạng giữa các node:** mặc định phổ biến gồm EPMD TCP `4369` và Erlang distribution TCP `25672` (giá trị có thể thay đổi theo cấu hình/port của node). Cần kiểm tra firewall, DNS, routing và TLS liên-node nếu áp dụng.
- **Client ports riêng:** AMQP thường `5672`, AMQP TLS thường `5671`; Management HTTP thường `15672` nếu bật plugin. Mở cổng AMQP không thay thế các cổng Erlang distribution cho cluster.
- **Persistent storage độc lập:** mỗi node cần data directory/volume riêng, có quyền ghi, đủ dung lượng và phù hợp với pod/VM lifecycle. **Không mount một data directory chung cho hai RabbitMQ processes.**
- **Thời gian hệ thống và tài nguyên:** kiểm tra NTP/time sync, giới hạn CPU/RAM/disk, resource alarms, ulimit, độ trễ mạng, khả năng disk I/O.
- **Kế hoạch số node và vùng lỗi:** ưu tiên ít nhất ba failure domains cho quorum queue khi cần chịu được lỗi một node/vùng; phân bổ replica theo rủi ro thực tế.

### Mẫu biến khởi động cho từng node

Trên ba môi trường mới độc lập, các giá trị ví dụ có thể là:

```text
# Node mq-1
RABBITMQ_NODENAME=rabbit@mq-1

# Node mq-2
RABBITMQ_NODENAME=rabbit@mq-2

# Node mq-3
RABBITMQ_NODENAME=rabbit@mq-3
```

Các node dùng **cùng một Erlang cookie**, nhưng không đưa giá trị cookie vào ví dụ, Git hoặc log. Cookie được provision bằng secret manager/volume có quyền file thích hợp. Mỗi node phải có **dữ liệu độc lập**. Không tự đổi `RABBITMQ_NODENAME` trên broker đã chứa dữ liệu vì nó có thể làm node không nhận ra state cũ.

### Kiểm tra trước khi join

Trên từng node test, xem:

```bash
rabbitmq-diagnostics ping
rabbitmq-diagnostics status
rabbitmqctl cluster_status
```

Các lệnh phải nhắm đúng node theo môi trường chạy; khi CLI ở máy khác có thể phải chỉ định nodename và dùng Erlang cookie phù hợp. Nếu `ping` hoặc `status` lỗi, **không sửa bằng cách xóa data directory hoặc chạy reset mù quáng**. Kiểm tra hostname resolution, Erlang cookie, port, node version và broker logs trước.

## 5. Hai cách hình thành cluster

### 5.1. Manual cluster formation

Với môi trường lab, một cách dễ hiểu là:

1. Khởi động `mq-1` như node mới, kiểm tra `cluster_status` chỉ có nó.
2. Khởi động `mq-2` và `mq-3` với nodename, storage, Erlang cookie và network đã chuẩn bị.
3. Trên node cần gia nhập, chạy lệnh join theo quy trình **của phiên bản RabbitMQ đang sử dụng**.
4. Trên cả ba node, xác minh cluster membership và các node đang running.

Đối với những bản RabbitMQ mới có quy trình join trực tiếp phù hợp, lệnh minh họa thực hiện **trên node mới, chưa chứa dữ liệu nghiệp vụ**:

```bash
# Chạy trên mq-2 khi mq-1 đã có sẵn.
rabbitmqctl join_cluster rabbit@mq-1

# Chạy trên mq-3 khi mq-1 hoặc một node peer đã hoạt động.
rabbitmqctl join_cluster rabbit@mq-1
```

**Lưu ý tương thích phiên bản:** Quy trình gia nhập cụm đã thay đổi giữa các thế hệ RabbitMQ. Một số phiên bản cũ yêu cầu dừng ứng dụng RabbitMQ và reset trạng thái local trước khi `join_cluster`; phiên bản mới có workflow join đơn giản hơn. Không sao chép lệnh join/reset từ tài liệu phiên bản cũ cho một production node hiện tại. Hãy kiểm tra `rabbitmqctl help join_cluster` và hướng dẫn cluster formation đúng phiên bản, đồng thời xác nhận node đích là **node mới/không có dữ liệu cần giữ**.

Ví dụ quy trình **legacy chỉ dành cho lab trên node trống**, khi tài liệu phiên bản bạn dùng nêu rõ:

```bash
# CÁC LỆNH NÀY CÓ THỂ XÓA STATE LOCAL: chỉ dùng trên node test trống.
rabbitmqctl stop_app
rabbitmqctl reset
rabbitmqctl join_cluster rabbit@mq-1
rabbitmqctl start_app
```

`rabbitmqctl reset` là thao tác **destructive** đối với dữ liệu/metadata local của node. Không dùng để “thử chữa lỗi join” trên node đã có queue hoặc message production. Khi node đã tham gia cluster, cũng không được reset trước khi xem xét quorum queue/stream replicas và tác động tới availability.

### 5.2. Automatic cluster formation/peer discovery

Trong Docker/Kubernetes hoặc hạ tầng thay node thường xuyên, RabbitMQ có thể được cấu hình **peer discovery** bằng cơ chế được version/deployment hỗ trợ, ví dụ danh sách node tĩnh hoặc plugin/operator tương ứng. Với danh sách node tĩnh, cấu hình `rabbitmq.conf` có thể có dạng:

```ini
# Mẫu minh họa: chỉ áp dụng cho RabbitMQ version hỗ trợ backend này.
cluster_formation.peer_discovery_backend = classic_config
cluster_formation.classic_config.nodes.1 = rabbit@mq-1
cluster_formation.classic_config.nodes.2 = rabbit@mq-2
cluster_formation.classic_config.nodes.3 = rabbit@mq-3
```

Việc auto discovery **không đồng nghĩa broker sẽ tự động cân bằng replica của các queue đã tồn tại**. Các service discovery plugins hoặc RabbitMQ Cluster Operator có quy tắc bootstrap, readiness, storage và membership lifecycle riêng; nếu đang dùng operator, **ưu tiên cấu hình declarative mà operator hỗ trợ** thay vì kết hợp lệnh join thủ công tùy ý.

Trong cùng một bài lab, nên chọn **manual join hoặc auto discovery** làm nguồn điều phối chính. Nếu phối hợp cả hai mà không có kế hoạch rõ ràng, dễ tạo race lúc boot hoặc cluster membership không mong đợi.

## 6. Xác minh cluster sau bootstrap

Đừng coi thông báo `join_cluster succeeded` là bằng chứng toàn bộ cụm đã sẵn sàng. Sau khi tạo cluster, cần xác minh membership, các node đang chạy, consistency của CLI và tình trạng ứng dụng.

```bash
# Trên ít nhất một node của cluster.
rabbitmqctl cluster_status

# Xem node có trả lời không và các alarm/metadata cơ bản.
rabbitmq-diagnostics ping
rabbitmq-diagnostics status

# Kiểm tra AMQP/TLS/Management listeners ở từng node.
rabbitmq-diagnostics listeners
```

Một đầu ra `cluster_status` thường phân biệt **nodes thuộc cluster** với **running nodes** (tên/format cụ thể tùy RabbitMQ version). Nếu `rabbit@mq-3` xuất hiện trong membership nhưng không running, node có thể đang offline hoặc gặp sự cố; không được xem toàn cụm là healthy chỉ vì tên của nó còn trong metadata.

### Nhiều lớp health check

| Lớp | Câu hỏi | Cách kiểm chứng |
| --- | --- | --- |
| Process | Broker process có chạy không? | `rabbitmq-diagnostics ping`/service status. |
| Cluster | Node nào là member? Node nào running? | `rabbitmqctl cluster_status` trên nhiều node. |
| Network | Node peer liên lạc ổn định? | DNS, port Erlang distribution, logs/partition alarms. |
| Metadata | Exchange, vhost, queue definitions có đúng? | Management API/CLI trên vhost đích. |
| Data availability | Quorum queue có đủ voting members và leader? | Queue type, membership/leader/quorum status. |
| Client | Publisher và consumer kết nối đúng endpoint? | Connection/channel logs, AMQP handshake, auth/vhost. |
| Business | Event đi qua routing, được xử lý và ACK đúng? | Publish với event ID mới, confirm, quan sát consumer/DB. |

### Kiểm tra quorum queue thay vì chỉ xem số node

Trên broker version phù hợp, `rabbitmq-queues` cung cấp các lệnh quản trị/quan sát quorum queues. Trước khi thực thi một lệnh thay đổi membership, xem các lệnh mà phiên bản hỗ trợ:

```bash
rabbitmq-queues help
rabbitmq-queues help quorum_status

# Ví dụ quan sát; tùy bản RabbitMQ có thể yêu cầu option vhost khác.
rabbitmq-queues quorum_status -p orders orders.created.q
```

Nếu cú pháp CLI khác ở bản đang chạy, sử dụng output `help` tương ứng hoặc Management API để đọc queue `orders.created.q` tại vhost `orders`. Phải xác định **leader, followers/voting members, membership còn online và replication health** trước khi dự kiến bảo trì. Không dùng một lệnh thay đổi replica chỉ vì nó có tên `add_member` hoặc `delete_member` mà chưa hiểu hậu quả.

Một quorum queue có ba members thường cần đa số `⌊3/2⌋ + 1 = 2` để tiếp tục ra quyết định. Nếu vẫn giữ ba voting members nhưng chỉ có một node online, queue mất quorum. Nếu chuẩn bị bỏ hẳn một node, cần có kế hoạch duy trì số member hợp lý sau thay đổi, không chỉ đếm cluster nodes.

## 7. Thêm node vào một cluster đang chạy

Giả sử cluster production có `mq-1` và `mq-2`, muốn thêm `mq-3` để tăng năng lực và tạo cơ sở cho quorum queues có ba members. Quy trình nên được coi là một **change request với điều kiện trước/sau**, không phải chỉ một dòng CLI.

### Bước 1 — Đánh giá cluster trước thay đổi

Ghi lại:

- Các node hiện có, version, enabled feature flags và plugin quan trọng.
- Tình trạng `cluster_status`, network partitions, alarms, memory/disk, CPU và ổ đĩa.
- Kiểu từng queue quan trọng; với quorum queue, member/leader/quorum và độ trễ replication.
- Các kết nối publisher/consumer, queue backlogs, DLQ, publisher confirm latency.
- Chính sách sao lưu/khôi phục, upgrade/rollback và owner chịu trách nhiệm.

**Không dùng mở rộng node như cách chữa lỗi disk alarm hoặc network partition đang diễn ra** khi chưa hiểu root cause. Khi cluster đang mất quorum hay có sự cố dữ liệu, ưu tiên playbook khắc phục và quyết định dựa trên trạng thái thực tế.

### Bước 2 — Chuẩn bị node mới, không có dữ liệu cần giữ

Provision `mq-3` với cùng naming convention, RabbitMQ/Erlang version được hỗ trợ, Erlang cookie giống cluster, data volume **riêng**, đủ RAM/disk và firewall nội bộ. Kiểm tra DNS hai chiều, TLS inter-node nếu có và đồng bộ thời gian.

Node mới **không phải một broker độc lập có dữ liệu thật cần nhập chung**. Gia nhập cluster không phải phép “merge message của hai broker” và các thao tác reset/join có thể phá state local. Nếu cần nhập dữ liệu từ một broker đã có queues/messages, phải xây dựng **migration/republishing workflow riêng**, không dùng `join_cluster` như công cụ import message.

### Bước 3 — Thực hiện join theo version

Trên `mq-3`, dùng workflow cluster formation đúng RabbitMQ version/deployment. Với bản hỗ trợ join trực tiếp:

```bash
# Chỉ trên mq-3 mới, dữ liệu local không cần giữ.
rabbitmqctl join_cluster rabbit@mq-1
```

Nếu môi trường dùng RabbitMQ Cluster Operator, thực hiện scale từ desired state của operator thay vì vừa scale pod vừa chạy manual join ngoài quy trình. Nếu báo sai cookie, node name, feature flag hoặc version, **dừng** và sửa nguyên nhân; không reset các node thành viên đang giữ dữ liệu.

### Bước 4 — Xác minh node thành viên và runtime

Kiểm tra từ node mới và ít nhất một node cũ:

```bash
rabbitmqctl cluster_status
rabbitmq-diagnostics ping
rabbitmq-diagnostics listeners
```

Node `rabbit@mq-3` phải xuất hiện đúng membership/running status. Cần thử Management API hoặc một kết nối AMQP với user/vhost test, kiểm tra auth, TLS, plugin runtime và port. Không nhầm “node đã gia nhập” với “node đã được load balancer đưa vào danh sách healthy”.

### Bước 5 — Phân bố replicas/leader theo nhu cầu

Sau khi join, xác định quorum queue/stream cần đưa replica lên `mq-3`. Các phiên bản RabbitMQ có công cụ và chiến lược khác nhau để thêm/bớt hoặc cân bằng members. Trước khi làm, tra `rabbitmq-queues help`, tài liệu version hiện tại và quy tắc **không làm mất majority trong lúc thay đổi**.

Đối với quorum queue đã tồn tại, **không tự mặc định nó sẽ tạo replica trên mq-3**. Cần kiểm tra danh sách voting members thực tế. Với việc thêm replica, chỉ kết luận bước hoàn tất khi replica có trạng thái phù hợp, bắt kịp dữ liệu và leader/quorum healthy. Tránh tiến hành nhiều thay đổi membership đồng thời trên cùng queue.

### Bước 6 — Đưa node mới vào đường kết nối client

Nếu kiến trúc dùng load balancer, cập nhật backend/health checks và quan sát lưu lượng. Nếu Java Client/Spring Boot dùng danh sách node addresses, cập nhật config và rolling restart các process cần thiết. **Thêm node mới không tự làm TCP connection hiện có chuyển sang node ấy**. Kiểm tra reconnect khi một endpoint test không còn khả dụng, kết hợp publisher confirms/idempotency khi failover.

### Bước 7 — Quan sát sau thay đổi

Theo dõi trong cửa sổ vận hành phù hợp: queue backlog, `messages_unacknowledged`, CPU/disk/network, quorum queue health, leader distribution, cluster partitions, kết nối theo node và ứng dụng. Chỉ đóng change khi node mới đã tạo giá trị cần thiết (ví dụ replica/endpoint capacity), không dừng ở mục “join succeeded”.

## 8. Loại node có kế hoạch: bắt đầu từ dữ liệu và client

Giả sử muốn **thay `mq-3` bằng `mq-4`** hoặc giảm quy mô sau bảo trì. Việc loại node nên đi theo thứ tự:

1. Thêm năng lực thay thế nếu cần.
2. Bảo đảm queue/stream data không còn phụ thuộc vào node mục tiêu theo mục tiêu availability.
3. Chuyển traffic và drain node.
4. Kiểm tra kết nối/replica/quorum lại.
5. Chỉ sau đó mới xóa membership hoặc dừng hạ tầng.

```mermaid
flowchart TD
    A[Kiểm tra cluster + quorum health] --> B{Loại node có giữ replica/leader quan trọng?}
    B -->|Có| C[Thêm hoặc chuyển replica sang node thay thế]
    C --> D[Đợi catch-up + xác nhận majority]
    B -->|Không| D
    D --> E[Chuyển leader/connection theo khả năng được hỗ trợ]
    E --> F[Drain, dừng nhận kết nối mới]
    F --> G{Replica, client và dữ liệu đã an toàn?}
    G -->|Không| H[Dừng change, điều tra/rollback]
    G -->|Có| I[Loại membership theo workflow đúng version]
    I --> J[Verify cluster + business flow + cleanup]
```

### 8.1. Không giảm cluster 3 node xuống 2 node một cách vô thức

Nếu mục tiêu là **chịu được một lỗi node** với quorum queues, ba member trên ba failure domains thường là cấu trúc nhỏ nhất hữu ích. Sau khi giảm xuống hai member mà vẫn yêu cầu majority, chỉ cần một member mất là queue mất đa số (2/2). Ngay cả khi cluster còn hai nodes, bạn phải đánh giá lại **tính chịu lỗi của mỗi queue**.

Trường hợp giảm số node không nên được quyết định chỉ theo CPU đang rảnh. Đánh giá mục tiêu RTO/RPO, tính sẵn sàng mong muốn, replica factor, storage cost, failure domains và khả năng chịu một đợt bảo trì cộng thêm một sự cố.

### 8.2. Hành động nào cần hoàn thành trước khi loại?

| Đối tượng trên node cần loại | Rủi ro nếu dừng đột ngột | Hành động chuẩn bị |
| --- | --- | --- |
| Quorum queue voting member | Có thể giảm số member còn online xuống dưới majority hoặc mất độ chịu lỗi. | Di chuyển/thêm member theo quy trình version được hỗ trợ, đợi replication healthy rồi mới remove. |
| Quorum queue leader | Leader election/failover tạo gián đoạn tạm thời hoặc quá tải node khác. | Chuyển/cân bằng leader theo công cụ được hỗ trợ; giám sát confirm/latency. |
| Classic queue dữ liệu local | Queue có thể không truy cập được hoặc mất dữ liệu khi node biến mất. | Migration queue/message có kiểm soát; **đừng nghĩ cluster tự sao chép classic queue**. |
| Stream replica/leader | Ảnh hưởng durability/availability của stream. | Dùng tooling/placement dành riêng cho stream để giữ replica và leader khỏe mạnh. |
| AMQP connections | Client mất connection, consumer unacked redelivery, confirm outcome không rõ. | Chuyển LB/backend, drain, shutdown có kế hoạch, client reconnect và idempotency. |
| Management/metrics/plugin endpoint | Dashboard và monitoring có thể mất một node target. | Update scrape targets, cluster dashboards, routing và kiểm tra access. |

Nếu broker đang chứa queue với policy hoặc dữ liệu cũ, chỉ xem `cluster_status` là **không đủ** để chứng minh node có thể loại ngay. Cần inventory theo queue type, leader, replica membership và thực tế sử dụng.

## 9. Maintenance/drain khác việc xóa cluster membership

**Drain** thường là bước chuẩn bị ngừng node tạm thời; **remove membership** thay đổi danh sách cluster members. Hai hành động có mục tiêu khác nhau:

| Hành động | Mục tiêu | Sau đó |
| --- | --- | --- |
| Đưa node vào maintenance/drain mode nếu version hỗ trợ | Giảm nhận workload mới và/hoặc chuyển leader/connection theo khả năng phiên bản. | Node **vẫn** là thành viên cluster; có thể quay lại sau bảo trì. |
| Ngừng RabbitMQ application/process trên node | Dừng phục vụ tại node để bảo trì/kiểm tra. | Cluster có thể coi node offline nhưng membership vẫn tồn tại. |
| Remove/reset/forget membership | Đưa node ra khỏi cluster theo quy trình tương ứng. | Cần kiểm tra toàn bộ quorum/data/metadata và cleanup. |

Một số phiên bản cung cấp CLI hỗ trợ bảo trì như:

```bash
# Chỉ xem trợ giúp, chưa tác động trạng thái.
rabbitmq-upgrade help drain
rabbitmq-upgrade help revive
```

Nếu phiên bản/packaging hỗ trợ lệnh drain, hãy dùng theo tài liệu của **chính bản đó** và kiểm chứng leader/client movement thực tế. **Drain không tự chứng minh** mọi quorum queue member, stream replica hay classic queue data đã được di chuyển. Một node đã drain vẫn chưa được phép xóa nếu nó là thành viên dữ liệu cần thiết.

### Đóng kết nối client có chủ đích

Trước khi bảo trì:

1. Đưa node ra khỏi load balancer hoặc DNS/backend list để **ngừng nhận kết nối mới**.
2. Cho publisher hoàn thành các publish cần xác nhận và giảm lượng message chưa xử lý nếu kiến trúc cho phép.
3. Đợi/đánh giá các consumer có delivery `unacked`; nếu ngắt connection vẫn phải chấp nhận khả năng redelivery.
4. Quan sát client reconnect tới các node còn lại, kiểm tra TLS/permission và số lượng channel/connection.
5. Giữ mọi message có logical `eventId`/idempotency key để tránh xử lý trùng khi reconnect.

Việc chờ queue `ready=0` **không chứng minh** không còn công việc in-flight, vì `unacked` có thể còn nhiều. Đừng tuyên bố “drained” chỉ vì một số dashboard không còn hiển thị message ready.

## 10. Loại node đang hoạt động và loại node đã mất liên lạc

Đây là **hai trường hợp khác nhau**; không dùng lệnh dành cho “node chết” để thay quy trình decommission một node còn healthy.

### 10.1. Planned removal của node còn sống

Sau khi đã **đưa replica/leader và client traffic ra khỏi node**, kiểm tra tình trạng cluster và có phê duyệt decommission, thực hiện quy trình tách node theo bản RabbitMQ đang sử dụng.

Trong nhiều workflow RabbitMQ dựa trên CLI, thao tác `reset` trên **node đang được loại** sẽ xóa local runtime/metadata state và tách nó khỏi cluster. Trình tự minh họa dưới đây **chỉ dành cho một node lab có dữ liệu đã được di chuyển hoặc không cần giữ**:

```bash
# CHỈ chạy trên node mq-3 sẽ loại khỏi cluster.
# Đã xác nhận queue/stream replicas, clients và backup trước khi làm.
rabbitmqctl stop_app
rabbitmqctl reset

# Xem cluster_status từ node mq-1/mq-2 sau thao tác.
# Khi decommission vĩnh viễn, tắt service/VM theo playbook hạ tầng.
```

**Cảnh báo quan trọng:** `rabbitmqctl reset` mang tính **phá hủy state của node đích**. Không áp dụng nó như bước mặc định trước khi đã đánh giá **từng quorum queue, classic queue, stream và cluster metadata**. Các bước cụ thể có thể khác theo RabbitMQ version và có thể do Cluster Operator điều phối. Nếu đang dùng operator/StatefulSet, phải đi qua cơ chế scale-down/decommission mà operator hỗ trợ; không tự chạy `reset` rồi hy vọng desired state không tái tạo node.

Sau khi tách, kiểm tra:

```bash
# Thực hiện trên node vẫn là thành viên healthy, chẳng hạn mq-1.
rabbitmqctl cluster_status
rabbitmq-diagnostics status
```

Node mục tiêu không còn trong danh sách membership, số running members đúng kỳ vọng, không có partition/resource alarm mới và mọi queue quan trọng vẫn đáp ứng chính sách availability.

### 10.2. Node đã offline: `forget_cluster_node` là nhánh khôi phục riêng

Nếu `mq-3` đã tắt hẳn, không còn khởi động trở lại, các node sống có thể vẫn thấy nó trong membership. RabbitMQ cung cấp `rabbitmqctl forget_cluster_node` để **quên một cluster member đã offline**, theo quy trình phù hợp với phiên bản và metadata store hiện tại.

```bash
# Chỉ minh họa CÚ PHÁP cho node test đã offline vĩnh viễn.
# Chạy từ surviving node đúng cluster, KHÔNG chạy khi chưa đánh giá data/quorum.
rabbitmqctl forget_cluster_node rabbit@mq-3
```

Lệnh này **không hồi sinh dữ liệu chỉ tồn tại trên node đã chết**. Nó cũng không biến một quorum queue mất đa số thành queue khỏe mạnh bằng phép màu. Một cụm đang mất quorum có thể cần playbook khôi phục riêng; dùng `forget_cluster_node` tùy tiện có thể làm tình trạng xấu hơn hoặc gây mất dữ liệu.

Nếu node offline **có thể quay lại**, cần quyết định khôi phục nó hay decommission một cách minh bạch. Đừng vừa chạy forget ở cluster còn sống, vừa khởi động lại node cũ với metadata/volume chưa được xử lý; có nguy cơ node khởi động với quan điểm cluster khác nhau. Thực hiện theo playbook phiên bản đang chạy.

### 10.3. So sánh hai nhánh

| Câu hỏi | Node còn sống, loại có kế hoạch | Node đã mất và không thể phục hồi |
| --- | --- | --- |
| Có thể di chuyển replica trước khi dừng? | Nên làm, xác minh catch-up và majority. | Phụ thuộc số thành viên surviving và tính sẵn sàng của queue. |
| Có thể drain traffic? | Có, bằng LB/CLI maintenance thích hợp. | Không; kết nối tới node chết đã mất. |
| Lệnh membership điển hình | Tách/reset **trên chính node được loại**, nếu version/playbook yêu cầu. | `forget_cluster_node` từ node sống, sau đánh giá dữ liệu. |
| Nguy cơ lớn | Mất dữ liệu local, mất quorum, reconnect storm. | Thiếu majority, dữ liệu không có replica, stale metadata. |
| Mục tiêu sau thao tác | Cụm vẫn khỏe, node mới/remaining phục vụ workload. | Khôi phục khả năng vận hành theo playbook, không hứa hẹn giữ được dữ liệu chưa replicated. |

## 11. Ví dụ thay node từ bộ ba `mq-1, mq-2, mq-3` sang `mq-1, mq-2, mq-4`

Giả sử có quorum queue `orders.created.q` với ba members:

| Trạng thái | Members mong đợi cho queue | Điều cần xác nhận |
| --- | --- | --- |
| Ban đầu | `mq-1`, `mq-2`, `mq-3` | Ba members online, leader khỏe, publish confirm và consume ổn định. |
| Thêm node | Cluster có thêm `mq-4`; queue **vẫn có thể chỉ có ba members cũ**. | `mq-4` joined/running, nhưng chưa được tính là bảo vệ queue cho đến khi có replica thực tế. |
| Chuẩn bị di chuyển | Bố trí `mq-4` nhận dữ liệu/replica theo công cụ version hỗ trợ. | Replica mới bắt kịp và cấu hình voting members duy trì majority. |
| Rút `mq-3` khỏi queue membership | Queue có members còn lại gồm `mq-1`, `mq-2`, `mq-4`. | Ba member khỏe, leader hợp lệ, không mất majority trong quá trình thay. |
| Chuyển client và drain | Traffic không mở connection mới tới `mq-3`; phiên cũ giảm an toàn. | Logs, `unacked`, confirms, retry/DLQ trong giới hạn. |
| Loại `mq-3` khỏi cluster | Cluster chỉ còn `mq-1`, `mq-2`, `mq-4`. | Membership chính xác; dữ liệu/flow của tất cả queues quan trọng vẫn đúng. |

**Thứ tự thay member của quorum queue phụ thuộc phiên bản và trạng thái queue.** Khi add member và remove member, cần xác định công cụ hiện hành (chẳng hạn các subcommand quản trị quorum queue trong `rabbitmq-queues`), kiểm tra replica synchronization và không thay đổi nhiều membership cùng lúc khi thiếu quorum.

Không thực hiện một chuỗi lệnh “xóa `mq-3` trước rồi add `mq-4` sau” chỉ vì node thứ tư đã xuất hiện trong cluster. Khi node cũ là thành viên đang giữ dữ liệu mà node mới chưa có replica bắt kịp, làm như vậy có thể giảm availability hoặc gây mất dữ liệu.

### Phân biệt 3 nodes và 3 voting members

Quorum queue dùng majority của **voting members của chính queue đó**, không phải majority của tổng số RabbitMQ nodes. Một cluster bốn nodes có quorum queue ba members vẫn cần 2/3 phiếu cho queue ấy; cluster có năm nodes nhưng queue chỉ nằm trên một nhóm ba members cũng tương tự.

Nếu queue đã bị thay đổi membership từ 3 thành 2 members, majority của 2 là 2, không còn khả năng chịu một lần lỗi member. Do đó mục tiêu thay thế node thường là **giữ replica factor lẻ như 3 hoặc 5** khi tài nguyên/failure domains cho phép, không chỉ bảo đảm queue trả lời ngay sau thao tác.

## 12. Ứng dụng Java/Spring AMQP cần làm gì khi đổi node?

### 12.1. Spring Boot: nhiều địa chỉ broker

Một triển khai Spring Boot có thể cấu hình danh sách AMQP endpoints:

```yaml
# application.yml của Spring Boot, không phải rabbitmq.conf.
spring:
  rabbitmq:
    addresses: "mq-1:5672,mq-2:5672,mq-4:5672"
    virtual-host: orders
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    connection-timeout: 5s
    requested-heartbeat: 30s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

`addresses` cho client các endpoint lựa chọn **khi mở hoặc khôi phục connection**, không có nghĩa một connection đang sống đồng thời gắn vào cả ba nodes. Khi loại `mq-3`, phải bảo đảm mọi instance đã nhận endpoint list mới hoặc LB không gửi client tới node cũ.

Biến `RABBITMQ_USERNAME`/`RABBITMQ_PASSWORD` là **secret của ứng dụng**, không phải Erlang cookie. Nếu broker yêu cầu TLS, cấu hình `amqps`/TLS và chứng chỉ phù hợp cho client; không tiếp tục kết nối plaintext `5672` khi chính sách chỉ cho TLS.

### 12.2. Java Client thuần: nhiều addresses và recovery

Ví dụ khung Java Client 5.x:

```java
import com.rabbitmq.client.Address;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.List;

ConnectionFactory factory = new ConnectionFactory();
factory.setUsername(System.getenv("RABBITMQ_USERNAME"));
factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));
factory.setVirtualHost("orders");
factory.setAutomaticRecoveryEnabled(true);

List<Address> endpoints = List.of(
        new Address("mq-1", 5672),
        new Address("mq-2", 5672),
        new Address("mq-4", 5672)
);

Connection connection = factory.newConnection(endpoints);
// Trong ứng dụng thực, sử dụng channel đúng cách và đóng tài nguyên
// theo vòng đời service; cấu hình TLS/credentials/timeout nếu cần.
```

Mã này chỉ minh họa **address list + automatic connection recovery**, không phải publisher/consumer hoàn chỉnh. Để chạy production cần quản lý channel an toàn đa luồng, SSL context, confirms, consumer ack, lifecycle và các failure conditions. Automatic recovery **không phát lại mọi publish chưa nhận confirm**, không tự bù trừ tác động nghiệp vụ trùng và không bảo đảm zero downtime.

### 12.3. Failover không đồng nghĩa exactly-once

| Tình huống failover | Hệ quả | Phòng vệ |
| --- | --- | --- |
| Publisher đã gửi nhưng mất kết nối trước confirm | Không biết broker đã chấp nhận message hay chưa. | Logical event ID ổn định, outbox/confirm và consumer idempotency. |
| Consumer xử lý xong nhưng chưa ACK thì node/connection mất | Delivery có thể được giao lại khi queue còn khả dụng. | Transaction + deduplication/processed-event ID. |
| Quorum queue leader đổi | Publish/consume có thể tạm dừng trong thời gian election. | Client retry/backoff hữu hạn, monitoring, không đổ tải đột ngột. |
| LB chuyển sang node chưa có vhost/permission/plugin phù hợp | Client lỗi authentication/authorization hoặc thiếu protocol. | Kiểm tra cấu hình runtime trên mọi endpoint và health checks đúng loại. |
| Queue không đủ voting members | Client reconnect được tới broker nhưng thao tác queue không khả dụng. | Khôi phục quorum, không nhầm AMQP connection health với queue availability. |

RabbitMQ còn phân biệt exchange/queue topology với **độ bền dữ liệu**: queue durable và delivery persistent chưa đủ để tạo exactly-once; publisher confirms và idempotency là thành phần cần thiết trong thiết kế độ tin cậy.

## 13. Bảo mật và vận hành mạng nội bộ của cluster

Khi tăng số node, bề mặt tấn công cũng tăng. Các nguyên tắc cần duy trì:

- **Erlang cookie** phải được quản lý như secret hạ tầng; node/CLI cần cookie phù hợp nhưng không đưa giá trị vào Git, CI logs hoặc ví dụ shell.
- Giới hạn **EPMD/distribution ports** trong network của cluster; không mở Erlang distribution ra internet. Với triển khai có TLS inter-node, cấu hình và xác minh certificate theo kiến trúc.
- Dùng **TLS cho AMQP clients** tại những vùng mạng cần bảo vệ; kiểm tra hostname verification khi LB/DNS đổi endpoints.
- Mỗi ứng dụng có AMQP account và vhost permissions **least privilege**, không sử dụng `guest`/administrator làm tài khoản dùng chung.
- Đảm bảo data volumes riêng cho từng node, backup/restore policy và khả năng recover sau khi mất disk.
- Không nâng cấp RabbitMQ/Erlang/feature flags một cách bất đồng bộ ngoài upgrade window được hỗ trợ; kiểm tra plugin compatibility.
- Không dùng “ép tạo cluster mới” hoặc xóa local metadata để vượt qua **network partition** mà chưa phân tích consistency và dữ liệu.

Cluster kéo qua nhiều khu vực có độ trễ mạng cao có thể làm giảm hiệu năng hoặc availability của quorum queues vì cần phối hợp đa số. Thông thường nên đặt các members trong failure domains có latency đủ thấp, và dùng cơ chế liên vùng phù hợp (ví dụ Shovel/Federation/event replication theo kiến trúc) thay vì mặc định kéo một RabbitMQ cluster qua WAN.

## 14. Ma trận kiểm thử trên cluster test cô lập

Một runbook tốt có **điều kiện trước**, **thao tác**, **bằng chứng sau** và **tiêu chí dừng/rollback**. Chỉ thực hiện các phép thử tắt node, thay membership, network partition hoặc di chuyển dữ liệu trong một cụm **dành riêng cho test**, không trên production hay broker dùng chung.

| Ca | Chuẩn bị/thao tác | Điều kiện mong đợi |
| --- | --- | --- |
| **T1 — Bootstrap** | Khởi động `mq-1` rồi join `mq-2` và `mq-3`. | `cluster_status` liệt kê đúng 3 running nodes, không có alarms/partition bất thường. |
| **T2 — Shared topology** | Provision exchange, queue và binding trên vhost test. | Các node quan sát metadata nhất quán theo cơ chế broker, AMQP client route đúng. |
| **T3 — Quorum queue** | Tạo một quorum queue có 3 members trên 3 nodes. | Kiểm tra leader và voting members; publish/consume có xác nhận. |
| **T4 — Mất một member** | Trong cluster test, tắt một node giữ member của quorum queue. | Với 2/3 members còn online và cluster khỏe, queue có thể phục vụ sau failover; client reconnect. |
| **T5 — Mất đa số** | Chỉ trong test cô lập, mô phỏng thêm một member không khả dụng. | Xác nhận hệ thống **không** giả định queue còn ghi được; quan sát timeout/failure có giới hạn. |
| **T6 — Add node** | Khởi động `mq-4` rồi join cluster. | `mq-4` xuất hiện running; chưa mặc định có replica trong mọi queue. |
| **T7 — Replica relocation** | Qua tooling được version hỗ trợ, thêm/di chuyển replica khỏi `mq-3`. | Replica trên `mq-4` bắt kịp, majority và leader khỏe, mọi queue quan trọng sẵn sàng. |
| **T8 — Planned decommission** | Chuyển LB/clients, drain `mq-3` rồi loại membership sau kiểm chứng. | `cluster_status` còn `mq-1`, `mq-2`, `mq-4`; business flow tiếp tục. |
| **T9 — Client reconnect** | Tắt endpoint client test có kết nối đang mở. | Ứng dụng thử endpoint khác, không mất khả năng xử lý vĩnh viễn; redelivery được idempotent. |
| **T10 — Confirm outcome unknown** | Ngắt connection publisher lúc còn confirm in-flight trong test. | Kết quả không được coi là “chưa publish”; retry theo logical event ID/outbox. |
| **T11 — Classic queue** | Tạo classic queue trên node test rồi đánh giá khi node đó không khả dụng. | Nhận diện rõ hạn chế không được replication chỉ nhờ cluster membership. |
| **T12 — Rollback** | Khi node mới chưa healthy, dừng thay membership và khôi phục LB/listener theo runbook. | Không sử dụng `reset`/`forget_cluster_node` như hành động rollback mặc định. |

### Không dùng `Thread.sleep` để chứng minh failover

Trong Java integration test, có thể dùng Awaitility hoặc một cơ chế chờ có timeout để quan sát **điều kiện cuối** (ví dụ quorum queue tiếp tục xác nhận publish sau khi một node test đã dừng, hoặc consumer đã ghi processed event vào DB). Không kết luận “failover hoàn thành” chỉ sau một số giây cố định.

Ví dụ minh họa một assertion nghiệp vụ sau khi hạ tầng test đã chủ động thay đổi trạng thái:

```java
String eventId = java.util.UUID.randomUUID().toString();
publisher.publish(eventId);

org.awaitility.Awaitility.await()
        .atMost(java.time.Duration.ofSeconds(30))
        .pollInterval(java.time.Duration.ofMillis(200))
        .untilAsserted(() ->
                org.assertj.core.api.Assertions.assertThat(
                        processedEventRepository.existsByEventId(eventId)
                ).isTrue());
```

`publisher` và `processedEventRepository` là các thành phần giả định của ứng dụng thực hành, không phải API do RabbitMQ cung cấp. Assertion này đo **kết quả nghiệp vụ đã được ghi nhận**; nếu muốn kiểm tra publisher confirms hoặc queue leader election phải có phép kiểm tra **riêng** tương ứng.

## 15. Chẩn đoán: cụm có nhiều node nhưng vẫn gặp lỗi

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| `join_cluster` lỗi tên node | DNS/hostname resolution, dùng shortname và longname không nhất quán. | `RABBITMQ_NODENAME`, peer hostname, DNS từ tất cả nodes, CLI help. |
| `join_cluster` báo authentication/communication error | Erlang cookie khác, distribution port `25672`/EPMD `4369` bị chặn. | Kiểm tra cookie an toàn, firewall, node logs và Erlang distribution. |
| Node mới xuất hiện trong membership nhưng không running | Process chưa chạy hoặc đã crash, startup config/plugin lỗi. | `cluster_status`, `rabbitmq-diagnostics ping` và startup logs của node đó. |
| Node joined nhưng dữ liệu không “phân đều” | Join chỉ đổi membership; existing queue replicas chưa được di chuyển. | Xem queue type, leaders và voting members. |
| Quorum queue không phục vụ dù broker vẫn mở port | Queue mất majority hoặc leader election/replication lỗi. | Quorum status, members online, network partition, disk alarms. |
| Sau bỏ một node, queue ngừng hoạt động | Loại member cần thiết hoặc không di chuyển replica trước. | Kiểm tra queue placement, replica status và thứ tự decommission. |
| Client vẫn cố connect node đã loại | LB/DNS/address list/connection cache chưa cập nhật. | Endpoint list của từng app instance, connection logs và DNS TTL. |
| `PRECONDITION_FAILED` sau chuyển node | Khai báo queue type/arguments khác với topology hiện tại. | So sánh durable/type/DLX, migration queue có kiểm soát. |
| Có duplicate event sau failover | Consumer ACK chưa đến broker hoặc publisher resend sau confirm timeout. | Message ID, idempotency store, confirm/ACK logs và transaction boundary. |
| Một node mới làm cluster chậm hơn | Phân bố leader không hợp lý, disk chậm hoặc network latency cao. | Per-node CPU/disk/network, queue leaders, replication lag và alarms. |
| CLI không thấy node khác nhưng HTTP UI vẫn mở | Management listener còn chạy nhưng Erlang cluster connectivity lỗi. | `cluster_status`, distribution ports, partitions và cookie. |
| Sau restart node “mất dữ liệu” | Nodename hoặc data directory/volume đổi, state chưa được mount đúng. | Kiểm tra identity/storage paths; không tự xóa volume hoặc bootstrap lại. |
| `forget_cluster_node` thất bại hoặc gây rủi ro | Target chưa offline đúng cách, quorum/metadata bị ảnh hưởng, version workflow khác. | Dừng thao tác, thu thập trạng thái và dùng playbook phiên bản hiện hành. |
| Đường vào quorum queue lỗi trong bảo trì | LB healthy chỉ đo TCP tới broker, không đo queue readiness. | End-to-end publish/consume, quorum status, publisher confirms. |

### Thứ tự điều tra hiệu quả

1. **Xác định đúng cluster, node và phiên bản**; tránh chạy CLI vào một môi trường khác.
2. **Kiểm tra membership và running nodes** bằng `rabbitmqctl cluster_status`.
3. Kiểm tra **network giữa các nodes**: DNS, nodename, Erlang cookie, EPMD/distribution ports.
4. Kiểm tra **queue type và leader/members** của queue bị ảnh hưởng, không chỉ số lượng nodes đang chạy.
5. Kiểm tra broker alarms, disk/CPU/memory, replication và những lỗi startup/connection gần nhất.
6. Kiểm tra client endpoints, TLS, auth/vhost, confirm/ack/retry và business result.
7. Xác định thời điểm cần tạm dừng thao tác/rollback. **Không** thử `reset` hoặc `forget_cluster_node` liên tiếp chỉ để xem lỗi có biến mất không.

## 16. Checklist trước khi thêm hoặc loại node production

### Trước khi thay đổi

- [ ] Có approval, owner, maintenance window, tài liệu version tương ứng và rollback plan.
- [ ] Đã ghi nhận `cluster_status`, queue inventory, leader/replicas, alarms, connections và baseline publish/consume.
- [ ] Xác minh hostnames, short/long node names, Erlang cookie, RabbitMQ/Erlang version và feature flags tương thích.
- [ ] Ports/naming/TLS/firewall giữa các node được kiểm tra ở **đúng network**.
- [ ] Storage của mỗi node tách biệt, đủ dung lượng, có backup/restore policy.
- [ ] Quorum/stream replicas và classic queue data được xem xét **theo từng queue quan trọng**.

### Trong khi thêm node

- [ ] Node mới không mang data state cần giữ từ một cluster khác.
- [ ] Join theo đúng quy trình của RabbitMQ version hoặc operator; không reset production node khác.
- [ ] Node mới running và hiện diện trong membership từ nhiều điểm quan sát.
- [ ] Các replica/leader cần di chuyển đã được sắp xếp và kiểm chứng khỏe mạnh.
- [ ] Client/LB/DNS được cập nhật phù hợp, có kiểm thử reconnect và business flow.

### Trước và sau khi loại node

- [ ] Node mục tiêu không còn giữ queue/stream member cần thiết hoặc dữ liệu local chưa có phương án an toàn.
- [ ] Majority của các quorum queues quan trọng được bảo toàn trong từng bước.
- [ ] Kết nối client mới đã chuyển hướng và các phiên đang mở có phương án drain/terminate.
- [ ] Message `unacked` và publisher confirm đang chờ được xử lý với idempotency/retry phù hợp.
- [ ] Phân biệt planned removal với offline recovery; không chạy `forget_cluster_node` thay cho đánh giá dữ liệu.
- [ ] Membership sau thay đổi đúng mục tiêu; không còn partition/alarms bất thường.
- [ ] Đã thử event có ID mới và nhận kết quả nghiệp vụ; DLQ, backlog, confirms và consumer ACK trong ngưỡng.
- [ ] Monitoring, dashboards, metrics targets, backups, secrets, DNS/LB và hạ tầng node cũ được cập nhật.

## 17. Câu hỏi tự kiểm tra

1. Một cluster có ba RabbitMQ nodes có bảo đảm mọi classic queue có ba bản sao không? Vì sao?
2. Phân biệt cluster membership với quorum queue voting members và leader.
3. Vì sao thêm `mq-4` thành công chưa chứng minh nó đang giữ replica của `orders.created.q`?
4. Những yêu cầu về nodename, DNS, Erlang cookie, firewall và storage nào phải đạt trước khi join cluster?
5. `RABBITMQ_ERLANG_COOKIE` có liên quan gì đến `spring.rabbitmq.password`?
6. Khi một quorum queue có ba voting members, tối thiểu bao nhiêu member cần khả dụng để đạt majority? Khi giảm xuống hai voting members, điều kiện nào thay đổi?
7. Tại sao không dùng `rabbitmqctl reset` cho node production chưa kiểm kê dữ liệu?
8. `rabbitmqctl forget_cluster_node` thường liên quan tình huống nào, và vì sao không dùng nó để “chữa” mọi lỗi network partition?
9. Drain một node có đồng nghĩa đã loại khỏi cluster chưa? Vì sao drain không đủ nếu node còn chứa replica cần thiết?
10. Trước khi xóa `mq-3` trong cluster `mq-1, mq-2, mq-3`, cần làm gì để `mq-4` thực sự thay được vai trò dữ liệu của nó?
11. Vì sao client AMQP reconnect tới node khác vẫn có thể không publish được khi quorum queue thiếu majority?
12. Trong Spring Boot, `spring.rabbitmq.addresses` giúp gì khi một node ngừng hoạt động? Nó có tự chuyển một connection đang sống sang node khác không?
13. Khi publisher mất connection trước confirm, có thể kết luận broker chưa nhận message không? Thiết kế bảo vệ nào phù hợp?
14. Khi consumer mất connection trước ACK, tại sao handler nên idempotent?
15. Vì sao đặt ba cluster nodes trải qua WAN có độ trễ cao có thể bất lợi cho quorum queues?
16. Nếu `cluster_status` báo tất cả nodes running nhưng workflow vẫn lỗi, cần kiểm tra những lớp nào nữa?

## 18. Bài tập thực hành

**Bài tập A — Tạo cluster test:** tạo ba node `mq-1`, `mq-2`, `mq-3` có data volume riêng, cookie được cấp an toàn và DNS hoạt động. Dùng manual join hoặc automatic peer discovery được version hỗ trợ. Lưu output `cluster_status` trên mỗi node và chứng minh running membership khớp.

**Bài tập B — Quorum queue và failover:** trong vhost test, provision một quorum queue có ba members, gửi message persistent có `eventId` riêng và xác minh publisher confirm/consumer result. Dừng **một node test**; đợi kết quả theo điều kiện với timeout; ghi nhận sự kiện leader election và redelivery có thể xảy ra. Khôi phục node rồi kiểm tra healthy state. Không cố tình làm mất đa số trên hệ thống có dữ liệu thật.

**Bài tập C — Thay node có kế hoạch:** thêm `mq-4`, kiểm tra membership; dùng tooling của phiên bản để chuyển quorum queue replica khỏi `mq-3`, chờ catch-up; cập nhật client addresses hoặc LB; drain node, loại membership theo runbook và xác minh cụm còn `mq-1, mq-2, mq-4`. Ghi lại bằng chứng rằng **data placement được xử lý trước membership removal**.

**Bài tập D — Bảng quyết định khôi phục:** phân tích hai tình huống: (1) `mq-3` vẫn khỏe và cần decommission; (2) `mq-3` đã mất dữ liệu/không thể khởi động. Viết hai runbooks riêng, nêu khi nào cần `reset`, khi nào có thể xem xét `forget_cluster_node`, ngưỡng dừng vì mất quorum và kế hoạch bảo vệ dữ liệu.

Trong tất cả bài thực hành, không đưa Erlang cookie, AMQP password hoặc private key vào báo cáo; chỉ lưu node names, version, health signals và message IDs giả lập.

**Tiêu chí hoàn thành:** người học khởi tạo được cluster RabbitMQ trong lab, thêm node và xác minh membership, hiểu rằng **node mới không tự nhận mọi replica**, thiết kế được quy trình chuyển queue/stream data và client traffic trước khi loại node, không đánh mất majority của quorum queues và phân biệt planned removal với offline-node recovery. Bài học đồng thời yêu cầu kiểm chứng bằng RabbitMQ diagnostics, publisher confirms, consumer acknowledgement và kết quả nghiệp vụ Java/Spring AMQP thay vì chỉ dựa vào trạng thái “node running”.
