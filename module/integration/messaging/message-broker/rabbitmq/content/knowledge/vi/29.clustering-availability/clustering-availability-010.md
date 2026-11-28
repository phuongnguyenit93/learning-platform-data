# Khởi động lại cụm và thứ tự phục hồi cần kiểm tra trong RabbitMQ

## 1. Mục tiêu bài học

Bài học thuộc chương **Cụm và tính sẵn sàng** của module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**. Khi xây dựng hệ thống nhắn tin bất đồng bộ với exchange, queue, binding, routing, Java Client hoặc Spring AMQP, người vận hành còn phải biết **khởi động lại cluster mà không làm mất khả năng phục vụ hoặc phá vỡ trạng thái dữ liệu**. Publisher confirms, consumer acknowledgements, retry, dead-letter queue, quorum queue và giới hạn tải sẽ cùng tham gia vào quá trình phục hồi.

Hãy xét cluster RabbitMQ gồm ba node:

- `rabbit@node-a`, `rabbit@node-b`, `rabbit@node-c`;
- Vhost `/shop`, topic exchange `shop.events` và các bindings;
- Classic queue `emails.fast` có dữ liệu trên một node;
- Quorum queue `orders.critical` với ba members;
- Stream `audit.events` với ba replicas;
- Ứng dụng Spring Boot có publisher đang chờ confirm, consumer đang xử lý những delivery chưa ack và transactional outbox ở database.

Nếu bảo trì một node, thao tác cần thiết khác hẳn việc **toàn bộ cluster mất điện**. Một node có thể mở cổng TCP nhưng cluster chưa khôi phục quorum metadata; một queue có thể tồn tại trong metadata nhưng leader vẫn chưa online; HTTP health check có thể báo xanh trong khi publisher đang timeout.

### 1.1. Kết quả học tập

Hoàn thành bài, bạn sẽ:

1. Phân biệt **rolling restart**, **full-cluster shutdown/restart**, **unexpected outage**, **node replacement** và **version upgrade**.
2. Hiểu tại sao RabbitMQ 4.3+ dùng **Khepri/Raft**, cần **đa số node cluster** để hoàn tất khởi động metadata; không dùng hướng dẫn Mnesia cũ một cách máy móc.
3. Tính quorum riêng cho metadata và cho từng quorum queue/stream; tránh bảo trì khiến workload mất majority.
4. Thực hiện preflight và postflight bằng `rabbitmq-diagnostics`, `rabbitmqctl`, `rabbitmq-queues`, `rabbitmq-streams` và metrics.
5. Xây runbook cho rolling restart một node, restart đồng thời toàn cụm có kiểm soát và khôi phục sau outage.
6. Nhận diện deadlock Kubernetes `OrderedReady` + readiness probe đòi cluster majority; áp dụng `podManagementPolicy: Parallel` đúng ngữ cảnh.
7. Kiểm chứng publisher/consumer recovery, redelivery, outbox replay, idempotency và DLQ sau restart.
8. Phân biệt trường hợp có thể tự khôi phục với trường hợp thiếu members/disk/cluster identity cần quy trình disaster recovery riêng.
9. Tổ chức test lab đo khả năng khôi phục thực tế, thay vì chỉ xác nhận broker process chạy.

> **Phạm vi phiên bản:** Các runbook chính nhắm RabbitMQ **4.3+ với Khepri**. RabbitMQ 4.2 trở về trước có thể sử dụng Mnesia hoặc đang chuyển sang Khepri; bản nâng cấp/cũ có yêu cầu riêng. Khi áp dụng vào production, đối chiếu chính xác release, Erlang/OTP, nền tảng triển khai và hướng dẫn chính thức.

## 2. Trước khi khởi động lại: ta đang phục hồi cái gì?

### 2.1. Bốn lớp trạng thái khác nhau

```mermaid
flowchart TD
    A["RabbitMQ process chạy"] --> B["Node có thể liên lạc peer / Erlang distribution"]
    B --> C["Khepri metadata có majority và leader"]
    C --> D["Quorum queues/streams có majority và leader của riêng chúng"]
    D --> E["Client kết nối lại, publisher confirms hoạt động"]
    E --> F["Consumer xử lý, ack; DB/outbox đối soát"]
    F --> G["End-to-end nghiệp vụ sẵn sàng"]
```

Thứ tự trên là **chuỗi điều kiện kiểm tra**, không có nghĩa mọi thành phần luôn khởi động tuần tự đúng từng ô. Lỗi ở một lớp có thể khiến các lớp sau không phục vụ được:

| Lớp | Chứng minh bằng gì? | Điều chưa chứng minh |
| --- | --- | --- |
| Process/Erlang VM | Service/process đang chạy; `rabbitmq-diagnostics ping` | RabbitMQ app đã boot xong |
| RabbitMQ application | `check_running`, listeners, logs | Cluster metadata majority hay mọi queue đều có leader |
| Cluster membership | `cluster_status`, nodes expected/running | Mọi queue có đủ replicas |
| Metadata Khepri | Cluster majority, metadata operations/health | Từng quorum queue/stream có majority |
| Queue/stream | `quorum_status`, `stream_status`, leader, members, online replicas | Client có thể reconnect và auth thành công |
| Messaging | Publish có confirm, route đúng, consumer ack | Side effect DB đã exactly-once |
| Business end-to-end | Event IDs, DB commit, outbox và downstream result | Không có duplicate delivery trong tương lai |

**Không lấy một dấu hiệu đơn lẻ như “pod Ready” hoặc “port 5672 mở” làm bằng chứng toàn bộ hệ thống đã khôi phục.**

### 2.2. Metadata khác message data

- **Metadata:** vhosts, users/permissions nội bộ, queue/exchange definitions, bindings, policies... Được các node chia sẻ. RabbitMQ 4.3+ chỉ dùng **Khepri**, dựa trên Raft.
- **Classic queue:** trong RabbitMQ 4.x chỉ có **một bản message data** ở node chứa queue. Node khác biết metadata nhưng không có payload để tự takeover nếu mất node/disk.
- **Quorum queue:** mỗi queue có leader và follower members theo **một Raft group riêng**; queue hoạt động khi còn majority members.
- **Stream:** có leader, replicas và retention/offset riêng; stream coordinator cũng liên quan đến consensus.
- **Client state:** TCP connections, channels, publisher confirm đang chờ, delivery tags là trạng thái phiên giao tiếp; không được sao chép sang node mới như message log.

Do đó **cluster metadata khỏe không đủ để kết luận mọi queue phục vụ được**; và khởi động lại node cũng không tự khôi phục kết nối Java/Spring đang dùng node đã chết.

### 2.3. Hai đa số phải tính độc lập

Công thức chung cho group gồm `N` members:

\[
\operatorname{majority}(N)=\left\lfloor\frac{N}{2}\right\rfloor+1
\]

| Số members | Cần có ít nhất | Số member failures chịu được khi còn majority |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |

Ví dụ **cluster năm nodes** A/B/C/D/E, nhưng quorum queue `payments.work` chỉ có members A/B/C:

```text
Metadata Khepri: A B C D E  -> majority = 3/5.
Quorum queue:    A B C      -> majority = 2/3.

A và B cùng offline:
  Metadata: C D E = 3/5 -> có thể tiếp tục metadata operations.
  Queue:    C     = 1/3 -> payments.work không thể cam kết queue operations.

A, B còn online; C,D,E offline:
  Queue:    A B   = 2/3 -> có queue majority theo membership.
  Metadata: A B   = 2/5 -> không có Khepri majority.
  => Không thể tuyên bố toàn ứng dụng healthy.
```

Một node không `quorum-critical` theo Khepri **vẫn có thể là node duy nhất đang giữ classic queue**. Vì vậy cần cả quorum health **và** kiểm kê classic queue leaders trước khi bảo trì.

## 3. Phân biệt bốn tình huống và chọn runbook

| Tình huống | Mục tiêu | Cách làm an toàn ưu tiên |
| --- | --- | --- |
| **Rolling restart** một node một lần | Duy trì tính sẵn sàng khi bảo trì, đổi cấu hình nhỏ | Preflight majority → drain node → stop → start → kiểm tra catch-up → chuyển node tiếp |
| **Full cluster restart có kế hoạch** | Tắt toàn bộ (đổi hạ tầng, phòng máy...) rồi bật lại | Quiesce ứng dụng → bảo toàn node identity/data directories → tắt có kiểm soát → bật đủ **metadata majority** song song/không chờ Ready từng node → xác minh queues |
| **Unexpected full outage** | Phục hồi cluster sau power/network failure | Giữ nguyên disks và identities; start các node cũ đủ majority; điều tra lỗi trước thao tác destructive |
| **Node mất disk/permanently lost** | Thay node, tái tạo replica group | Quorum/metadata recovery theo tài liệu, có thể phải remove member/add replacement; **không coi đây là normal restart** |
| **Version upgrade** | Chuyển RabbitMQ/Erlang version | Xác nhận upgrade path và stable feature flags, chọn rolling/blue-green theo docs; không biến bài restart thành hướng dẫn upgrade bất chấp tương thích |

**Nguyên tắc:** Đừng làm `reset`, `force_reset`, `forget_cluster_node` hoặc tạo một cluster mới chỉ để sửa triệu chứng “node chưa Ready”. Các lệnh đó có thể ảnh hưởng membership, metadata và message availability.

## 4. RabbitMQ 4.3+ Khepri: vì sao thứ tự khởi động khác Mnesia?

### 4.1. Khepri cần cluster majority để hoàn tất boot

Trong RabbitMQ 4.3 trở lên, Khepri là metadata store duy nhất được hỗ trợ. Nó dùng Raft để đồng thuận metadata. Khi **toàn bộ cluster đã ngừng**, mỗi node có thể khởi chạy tiến trình nhưng chưa hoàn thành boot nếu chưa kết nối được đủ peers để tạo **majority và bầu Khepri leader**.

Ví dụ cluster ba nodes:

```text
T0  A/B/C đều stopped.
T1  Bắt đầu khởi động A. A thấy 1/3 -> đợi majority.
T2  Bắt đầu khởi động B. A+B có 2/3 -> có thể bầu Khepri leader.
T3  A/B hoàn tất startup khi consensus và các điều kiện khác đạt.
T4  Khởi động C, C bắt kịp metadata và queue/stream replicas.
```

Cluster **năm nodes** cần ít nhất **3/5** nodes để Khepri hoàn tất startup. Hai node đầu có thể chờ node thứ ba; nếu node thứ ba không xuất hiện trong thời gian chờ, việc khởi động có thể **timeout**. Đây là hành vi quan trọng cho automation/orchestration.

### 4.2. “Last down, first up” không phải quy tắc bắt buộc của Khepri

Hướng dẫn Mnesia cũ từng nhấn mạnh khởi động trước node **tắt cuối cùng**, hoặc dùng `force_boot` trong vài tình huống dữ liệu/schema. **Không** áp dụng máy móc quy tắc đó cho RabbitMQ 4.3+:

- **Yêu cầu trung tâm hiện nay:** khởi động đủ **đa số các cluster members hiện có**, với identity và dữ liệu của node cũ nguyên vẹn.
- Những node đầu **không nhất thiết hoàn tất boot riêng lẻ** trước khi các node còn lại được start.
- **`force_boot` không được hỗ trợ với Khepri**. Không dùng `force_boot` như cách cứu một minority cluster.
- RabbitMQ 4.3+ đã bỏ Mnesia cùng các cấu hình `cluster_partition_handling=autoheal/pause_minority/pause_if_all_down` của thời Mnesia.
- Không chạy `mnesia_table_loading_retry_limit` hoặc các mẹo ép node làm “last down” để khắc phục startup quorum của Khepri.

| Hướng dẫn gặp trên Internet | Đúng trong ngữ cảnh nào? | Với RabbitMQ 4.3+ |
| --- | --- | --- |
| “Last node to stop must start first” | Một số tình huống Mnesia, upgrade/schema migration đời cũ | **Không phải ràng buộc bắt buộc của Khepri** |
| “Nếu node không khởi động, hãy force_boot” | Một số runbook legacy | **Không hỗ trợ**, cần recovery theo Khepri |
| “Dừng node A rồi đợi A Ready mới bật B” | Có thể hợp lý cho rolling restart bình thường khi cluster vẫn majority | **Sai cho full-cluster restart** nếu A cần B/C để đạt metadata majority |
| “Cluster còn hai node trong ba thì luôn hoạt động tốt” | Chỉ đúng nếu cần majority và queue members còn đủ, không có classic leader bị mất | Kiểm tra cả Khepri và từng queue/stream group |
| “Reset node rồi join lại sẽ phục hồi dữ liệu” | Chỉ khi node intentionally blank/replaced và data safety đã giải quyết | Reset có thể mất non-replicated data; không dùng cho normal restart |

**Chú ý:** RabbitMQ **4.2 hoặc cũ hơn** có thể chạy Mnesia; hãy xem tài liệu đúng release và backend thực tế. Bài này không thay thế runbook legacy.

### 4.3. Phân biệt một node restart và toàn cluster restart

**Một node restart khi các peers còn sống:**

```text
Cluster A/B/C đang chạy bình thường.
Dừng A -> B+C còn 2/3 metadata majority.
Start A -> A reconnect peers, sync/catch up.
=> Có thể kiểm tra A Running/Ready sau khi peers vốn đã khỏe.
```

**Toàn cluster restart:**

```text
A/B/C đều stopped.
Start A -> 1/3, A có thể chờ và chưa Ready.
Nếu automation bắt buộc A Ready trước khi start B:
    B không bao giờ được start.
    A không đủ quorum để Ready.
=> Deadlock do thứ tự điều phối, không phải queue đã hỏng.
```

Đây là lý do “startup order” phải được thiết kế cho **trường hợp toàn bộ cluster chưa có majority**, không chỉ cho “một node quay lại cluster đang sống”.

## 5. Preflight: kiểm tra trước khi tắt bất kỳ node nào

### 5.1. Xác nhận hạ tầng và danh tính

Trước khi stop:

- Ghi rõ RabbitMQ **version**, Erlang/OTP version và khả năng tương thích nếu có upgrade.
- Kiểm kê node names chính xác: `rabbit@node-a`, `rabbit@node-b`, `rabbit@node-c`; các hostnames phải ổn định/phân giải được.
- Xác nhận **Erlang cookie** giống nhau giữa các members và CLI; secret không được log.
- Kiểm tra các cổng liên node như EPMD `4369`, Erlang distribution thường `25672` và các cổng replication/stream theo cấu hình.
- Ghi lại data directory của từng node, persistent volume mapping, quyền file, free disk.
- Kiểm tra TLS certificates, feature flags và plugins đồng nhất theo requirements.
- Xác nhận recent backups/definitions đã được lưu an toàn, nhưng nhớ **definitions không chứa messages**.
- Dự phòng rollback và giới hạn downtime được chấp nhận.

**Không đổi node name/hostname hoặc trỏ vào thư mục dữ liệu rỗng khi restart**, vì RabbitMQ có thể nhận đó là node mới khác identity và không join lại cluster như mong muốn.

### 5.2. Lệnh kiểm tra chỉ đọc

Chạy trên một node RabbitMQ hoặc máy quản trị có CLI, Erlang cookie và node name phù hợp:

```bash
# Kiểm tra node/process cơ bản
rabbitmq-diagnostics status

# Kiểm tra tình trạng cluster và các running nodes
rabbitmq-diagnostics cluster_status
rabbitmqctl cluster_status

# Kiểm tra broker application thực sự đã chạy
rabbitmq-diagnostics check_running

# Kiểm tra ứng viên bảo trì có gây mất quorum không
rabbitmq-diagnostics check_if_node_is_quorum_critical

# Thống kê các queues để biết ready/unacked
rabbitmqctl list_queues -p /shop \
  name type durable messages_ready messages_unacknowledged
```

`rabbitmq-diagnostics check_if_node_is_quorum_critical` kiểm tra các thành phần/quorum queues/streams bị mất online quorum **nếu dừng node mục tiêu**. Nếu trả non-zero, **không tiếp tục rolling stop** cho tới khi giải quyết. Nó không thay thế việc xem **classic queue leader** hoặc tình trạng disk/clients.

Tùy môi trường, thêm `-n rabbit@node-a` để chỉ rõ node đích và `--longnames` khi dùng FQDNs. Trong Kubernetes, thường chạy CLI bên trong đúng pod/node qua Operator/cơ chế được hỗ trợ, không tự suy node name từ địa chỉ Service.

### 5.3. Kiểm tra quorum/stream membership cụ thể

```bash
# Xem leader, members, online status của một quorum queue:
rabbitmq-queues quorum_status --vhost /shop orders.critical

# Xem trạng thái một stream:
rabbitmq-streams stream_status -p /shop audit.events

# Kiểm tra một node có sẵn sàng để dừng không:
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

Ví dụ cluster ba nodes, quorum queue `orders.critical` chỉ có members A/B (2 members). Dù cả cluster còn 3/3, dừng A khiến queue chỉ còn B `1/2` → **thiếu majority**. Một queue group size chẵn không tăng failure tolerance; cần biết **membership thực tế**.

### 5.4. Baseline dữ liệu trước khi dừng

| Thứ cần lưu | Vì sao cần? |
| --- | --- |
| Số queues theo type, tên và vhost | Phát hiện missing/misdeclared queue sau boot |
| Quorum/stream leader và membership | Biết queue nào mất majority nếu stop một node |
| Ready/Unacked, DLQ depth | Đối soát backlog sau restart |
| Publisher confirms/nacks/returns | Phân biệt broker chấp nhận/không định tuyến |
| Outbox pending/oldest age | Dự đoán các sự kiện UNKNOWN cần retry |
| Consumer last committed event ID hoặc offset | Kiểm chứng recovery/idempotency |
| Connections/channels theo app instance | Dự đoán số reconnect sau stop |
| Disk/memory alarm, flow control, CPU | Tránh restart khi node còn thiếu tài nguyên |
| Node versions, plugin states, cluster identity | Tránh mismatch khi rejoin |
| Client errors/timeout baseline | So sánh trước và sau bảo trì |

Đừng ép queue về `messages_ready=0` cho mọi thao tác bảo trì: một số hệ thống có backlog dài theo thiết kế. Quan trọng là **đo, biết owner, và đối soát sau khôi phục**. Với tác vụ quan trọng có thể pause ingress hoặc drain theo một deadline được công bố.

## 6. Runbook A: rolling restart một node

### 6.1. Trình tự có kiểm soát

```mermaid
flowchart TD
    S["Baseline cluster/queues và kiểm tra quorum"] --> D{"Target node quorum-critical?"}
    D -- Có --> STOP["Dừng kế hoạch: phục hồi replica hoặc điều chỉnh bảo trì"]
    D -- Không --> C["Hạn chế traffic; drain clients/leader khi cần"]
    C --> P["Ngừng một RabbitMQ node"]
    P --> R["Khởi động lại CÙNG node identity và data directory"]
    R --> H["Check running + cluster_status + metadata majority"]
    H --> Q["Check queue/stream leaders, members và catch-up"]
    Q --> E["Test publish confirm + consume ack + outbox"]
    E --> N{"Mọi health gates đều pass?"}
    N -- Không --> T["Khắc phục, giữ nguyên các node khác"]
    N -- Có --> NX["Mới chuyển sang node tiếp theo"]
```

**Không dừng node thứ hai chỉ vì node thứ nhất vừa có process Running.** Phải đợi các replica trở lại trạng thái phù hợp; nếu dừng tiếp khi queue chỉ còn `2/3` online, nó có thể mất quorum `1/3`.

### 6.2. Maintenance/drain với RabbitMQ CLI

RabbitMQ có maintenance mode để giảm tác động tới clients và queue leaders:

```bash
# CHỈ sau preflight, trên node bảo trì và theo change window:
rabbitmq-upgrade await_online_quorum_plus_one

# Cho node vào maintenance mode: ngừng nhận client mới,
# chuyển client connections và cố gắng chuyển quorum leaders phù hợp.
rabbitmq-upgrade drain

# Sau drain, dừng RabbitMQ node qua service manager (một ví dụ Linux):
sudo systemctl stop rabbitmq-server

# Khởi động lại node cũ (không xóa data directory):
sudo systemctl start rabbitmq-server

# Sau restart, xem trạng thái:
rabbitmq-diagnostics cluster_status
rabbitmq-diagnostics check_running
```

Các lệnh `rabbitmq-upgrade drain`/`await_online_quorum_plus_one` có ngữ nghĩa theo RabbitMQ release; chỉ dùng khi được hỗ trợ và có monitoring. `drain` **không tạo bản sao classic queue trên node khác**, không làm message sao chép tới mọi node và không thay thế graceful shutdown của client.

Nếu **đã drain nhưng hủy kế hoạch restart**, có thể dùng:

```bash
rabbitmq-upgrade revive
```

Sau một lần restart thành công, node thường tự thoát maintenance mode, **không cần gọi revive chỉ để hoàn tất restart**.

### 6.3. Trình tự Java/Spring AMQP phía ứng dụng

Một kịch bản bảo trì phối hợp thường gồm:

1. Cho ingress/readiness ứng dụng giảm tải hoặc tạm dừng các publishers tạo event mới nếu không thể chịu timeout.
2. Dừng/giảm concurrency của listeners trên node cần bảo trì nếu workload yêu cầu, hoặc để Spring reconnect.
3. Với những publish đang chờ confirm, giữ **outbox pending** nếu connection mất trước khi confirm.
4. Message consumer chưa ack có thể **redeliver** qua node/consumer khác; DB side effect phải idempotent.
5. Sau RabbitMQ node restart, ứng dụng phải reconnect và đăng ký lại consumers.
6. Theo dõi confirm latency, return/nack, redelivery, queue lag và error budgets.

**Phân biệt rõ:** “Spring listener recovered” không chứng minh classic queue data đã được replication. Client recovery và queue data replication là hai điều kiện khác nhau.

### 6.4. Postflight tối thiểu trước khi dừng node tiếp

| Gate | Điều kiện cần |
| --- | --- |
| Node process | Đúng node name/version, application running, không crash loop |
| Cluster | Expected members online, đồng nhất view cluster |
| Metadata Khepri | Có majority và cập nhật metadata mới khi cần |
| Quorum queue/stream | Có leaders, online majority; replicas được catch-up theo policy |
| Classic queue | Leaders/data-owning nodes sẵn sàng; backlog dự kiến truy cập được |
| Application | Connections phục hồi, publisher confirms hoạt động |
| Consumer | Có deliveries/acks, không tăng lỗi requeue nóng hoặc poison messages |
| Nghiệp vụ | Outbox age hạ, event IDs không mất, DB không double-apply |
| Monitoring | Alarms/logs/disk/memory ở ngưỡng cho phép |

Nếu bất kỳ gate quan trọng nào fail, **không rolling sang node tiếp theo**.

## 7. Runbook B: restart toàn bộ cluster có kế hoạch

### 7.1. Tại sao full restart có rủi ro hơn?

Khi tất cả nodes cùng ngừng:

- Mọi AMQP connections đều bị cắt.
- Classic queues không có node live để phục vụ, dù disk tồn tại.
- Quorum queues/streams không có majority cho tới khi đủ members trở lại.
- Metadata Khepri không có majority cho tới khi đủ cluster nodes chạy.
- Các publisher chưa nhận confirms có trạng thái **UNKNOWN** và phải dựa vào outbox/idempotency để đối soát.
- Client startup/health checks dễ bị deadlock nếu chỉ cho bật một node tới lúc nó Ready.

### 7.2. Quy trình trước khi tắt

1. Thông báo maintenance window, RTO/RPO, người chịu trách nhiệm và phương án rollback.
2. Ngừng **nguồn tạo việc mới**, đợi HTTP/scheduler/outbox claim theo contract hoặc ghi bền vững backlog cần làm.
3. Drain consumers có thời hạn; chấp nhận unacked deliveries sẽ có thể redeliver sau restart.
4. Chờ publisher confirms với deadline; event chưa xác định giữ trạng thái `UNKNOWN/PENDING` trong outbox.
5. Đọc baseline cluster, metadata, queue/stream membership, ready/unacked, disk/capacity.
6. Bảo vệ backups phù hợp: definitions cho topology; backup data/node state theo runbook khác.
7. Đảm bảo mọi node vẫn dùng **cùng node name và đúng data directory** sau restart.
8. Xác nhận orchestrator có thể khởi động **đủ majority nodes** mà không đợi một node hoàn tất readiness trước khi bật node kế.
9. Tắt các nodes có kiểm soát theo công cụ triển khai; không `reset`/`forget_cluster_node`.

### 7.3. Quy trình khởi động lại Khepri 4.3+

```mermaid
sequenceDiagram
    participant O as Orchestrator
    participant A as Node A
    participant B as Node B
    participant C as Node C
    participant CL as Clients
    O->>A: Start process A (existing disk)
    Note over A: 1/3 metadata; có thể chờ majority
    O->>B: Start process B (không đợi A Ready)
    Note over A,B: 2/3; Khepri có thể bầu leader
    B-->>O: A/B hoàn tất broker startup
    O->>C: Start process C (existing disk)
    Note over A,B,C: Metadata/queue replicas sync & catch up
    O->>O: Verify quorum queues, streams, classic queues
    O->>CL: Cho client reconnect/khôi phục producer/consumer
    CL-->>O: Confirm/ack và business checks pass
```

**Thứ tự “A rồi B rồi C” trong sơ đồ chỉ để minh họa**, không phải ràng buộc node A phải boot xong trước B. Điểm quan trọng: **đưa đủ số nodes vào quá trình startup để đạt Khepri majority trước deadline**, bảo toàn disk/identity của chúng và **đợi queue/stream state phục hồi** rồi mới xác nhận toàn hệ thống.

### 7.4. Các trường hợp ba và năm node

| Cluster | Majority Khepri | Điều phối startup sau full stop | Lưu ý |
| --- | ---: | --- | --- |
| 1 node | 1 | Start node gốc | Không có cluster HA |
| 2 nodes | 2 | Phải khởi động cả hai để có majority | Không chịu được một node loss |
| 3 nodes | 2 | Start ít nhất hai node, đừng chờ một node Ready mới start node còn lại | Còn phụ thuộc queue members |
| 5 nodes | 3 | Start ít nhất ba node, hai node đầu có thể ở trạng thái chờ | Queue 3 members có thể nằm ở ba nodes khác |
| 7 nodes | 4 | Start ít nhất bốn nodes | Cần quản lý quorum và timeouts đủ lớn |

Một cluster năm node có thể có metadata majority với A/B/C online, nhưng một quorum queue có members C/D/E lúc này chỉ còn C `1/3` và **chưa phục vụ được**. Cần khởi động thêm **đúng members của queue đó**, không chỉ đủ tổng số nodes.

## 8. Kubernetes: tránh deadlock giữa StatefulSet và readiness

### 8.1. Kịch bản deadlock thường gặp

Trong một cluster có ba RabbitMQ pods, StatefulSet dùng `podManagementPolicy: OrderedReady`. Giả sử các pod đều ngừng sau sự cố; Kubernetes triển khai lại pod đầu tiên và đợi nó đạt `Ready` rồi mới tạo pod tiếp theo.

Nhưng RabbitMQ 4.3+ cần **2/3 nodes** để Khepri đạt metadata majority và hoàn tất startup. Readiness probe gọi `rabbitmq-diagnostics check_running`; lệnh này thất bại khi node còn đợi majority.

```mermaid
flowchart TD
    A["StatefulSet OrderedReady"] --> B["Start pod rabbitmq-0"]
    B --> C["rabbitmq-0 chờ 2/3 Khepri quorum"]
    C --> D["Readiness check_running thất bại"]
    D --> E["Kubernetes không start rabbitmq-1"]
    E --> C
```

**Đây là deadlock do phối hợp scheduler/readiness, không phải bằng chứng message hoặc Khepri data đã mất.** Tăng thời gian chờ readiness mà vẫn giữ quy tắc “chỉ start pod tiếp khi pod trước Ready” không giải quyết gốc rễ.

### 8.2. Cấu hình khuyến nghị

Tài liệu RabbitMQ khuyến nghị `podManagementPolicy: Parallel` cho StatefulSet RabbitMQ. Điều đó cho phép các pods cùng được tạo mà không phải đợi pod thứ nhất đạt readiness:

```yaml
# Đoạn minh họa các fields trong một StatefulSet do người vận hành quản lý.
# Đừng áp dụng riêng snippet này như manifest hoàn chỉnh.
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: rabbitmq
spec:
  serviceName: rabbitmq-headless
  replicas: 3
  podManagementPolicy: Parallel
  # selector, volumeClaimTemplates và template được định nghĩa
  # theo manifest / Operator hiện có của tổ chức.
```

Với Kubernetes:

- **Dùng RabbitMQ Cluster Operator** nếu có thể: Operator quản lý nhiều chi tiết StatefulSet, PVC, discovery và probes. Không tùy tiện sửa đối tượng do Operator quản lý rồi làm lệch trạng thái mong muốn.
- Dùng **persistent volumes** gắn cố định với đúng pod identity/node name. Mất PVC có thể là mất message data trên node đó.
- Giữ `StatefulSet` stable identity và `Headless Service/DNS` phù hợp peer discovery.
- Với `Parallel`, readiness có thể kiểm tra **TCP AMQP port** (`5672` hoặc `5671` tùy TLS), vì AMQP listener thường được mở gần cuối boot.
- **Không** dùng liveness probe quá nhạy khiến pod bị kill liên tục chỉ vì Khepri còn đợi majority.
- Health check `rabbitmq-diagnostics ping` chỉ xác nhận Erlang node reachable, **không** phải broker đã sẵn sàng phục vụ messaging.
- `rabbitmq-diagnostics check_running` yêu cầu RabbitMQ application hoạt động; không phải readiness gate cho pod đầu tiên nếu startup của cluster bị `OrderedReady` chặn.

### 8.3. Probe semantics: chọn đúng mục đích

| Health check | Cho biết gì? | Có nên hiểu là toàn cluster đã sẵn sàng? |
| --- | --- | --- |
| `rabbitmq-diagnostics ping` | Erlang runtime của node có thể phản hồi lệnh | **Không** |
| `rabbitmq-diagnostics check_running` | RabbitMQ application đã chạy ở node | **Không**; không đại diện từng queue |
| TCP port `5672/5671` | Listener có thể nhận kết nối TCP | **Không**; không đại diện business route |
| `rabbitmq-diagnostics cluster_status` | Membership/running nodes theo view của node | **Chưa đủ** |
| `rabbitmq-queues quorum_status` | Tình trạng queue members/leader | Đúng hơn cho **queue cụ thể**, chưa thay test application |
| Synthetic publish+consume test | Xác minh đường đi message nghiệp vụ | Mạnh hơn, nhưng cần không gây side effect thực |

**Readiness của pod khác readiness của ứng dụng nghiệp vụ.** Không nhồi mọi phép thử DB/queue/cluster vào một liveness probe rồi tạo restart storm; nên dùng monitoring/alert và service-level readiness riêng.

### 8.4. Nếu cluster pods đều crash loop?

Theo thứ tự:

1. Đọc `kubectl describe pod` và log startup của **tất cả** pods.
2. Kiểm tra `podManagementPolicy` và readiness dependencies, có đang `OrderedReady` không.
3. Đối chiếu số pods **đã được tạo** với số nodes **cần cho Khepri majority**.
4. Kiểm tra PVC còn gắn đúng node, permissions và disk capacity; **không xóa PVC** để pod “chạy lại”.
5. Kiểm tra DNS, Erlang cookie và cổng inter-node.
6. Nếu không có chứng cứ mất dữ liệu, cho đủ pods **start process** theo cơ chế hỗ trợ, không đợi pod đầu Ready rồi mới khởi động node tiếp.
7. Khi majority xuất hiện, kiểm tra RabbitMQ app, membership và từng queue/stream.

Lệnh `kubectl delete pvc`, thay hostname, xóa data directory hoặc `rabbitmqctl reset` **không phải cách sửa deadlock readiness**.

## 9. Full outage không có kế hoạch: thứ tự điều tra và phục hồi

### 9.1. Đầu tiên phân loại nguồn hỏng

Có ít nhất bốn loại:

| Triệu chứng | Khả năng | Điều cần làm trước |
| --- | --- | --- |
| Tất cả RabbitMQ processes tắt, disks còn nguyên | Power/host outage; có thể khởi động lại nodes cũ | Giữ node identity/data, start đủ Khepri majority |
| Một số nodes chạy nhưng không nhìn thấy nhau | DNS, network partition, firewall, Erlang cookie/TLS inter-node | Kiểm tra connectivity và nhất quán membership |
| Node mới boot như broker trống | PVC/data directory sai, hostname/node name đổi, reset đã xảy ra | Dừng thao tác destructive; bảo tồn data và đối chiếu path |
| Không đủ members có thể phục hồi | Mất disk vĩnh viễn, cluster membership không nhất quán | Đánh giá metadata/queue quorum, kế hoạch disaster recovery chính thức |

### 9.2. Runbook từng bước

**Bước 1 — Bảo tồn chứng cứ:** Ghi lại thời điểm outage, node versions, hostnames, PVC/data directories, logs, metrics và nguồn gây lỗi. Không reset/force rejoin để tiết kiệm vài phút nếu chưa hiểu vấn đề.

**Bước 2 — Khôi phục nền tảng:** Storage mounts, disk free, memory, DNS, clock synchronization, network links giữa nodes, certificates và Erlang cookie; xác minh node names.

**Bước 3 — Start các node cũ:** Khi không có hỏng dữ liệu nghiêm trọng, khởi động **những nodes từng thuộc cluster** với **data directory gốc**, đủ số node để đạt Khepri majority. Không đợi node thứ nhất fully Ready trước khi cho các peers cần thiết khởi động.

**Bước 4 — Quan sát boot:** Đọc startup logs để phân biệt `waiting for quorum` với `node identity mismatch`, `Erlang cookie mismatch`, `disk full` hoặc lỗi feature flag/plugin.

**Bước 5 — Xác minh metadata majority:** Khi đủ nodes, `cluster_status` và các metadata operations hợp lệ mới có thể thành công. Không tạo thử queue trên production chỉ để ép bầu leader; dùng health/management APIs read-only phù hợp.

**Bước 6 — Xác minh data replicas:** Mỗi quorum queue/stream cần majority members **của chính nó**; các classic queue cần node chứa dữ liệu và queue process sẵn sàng.

**Bước 7 — Khôi phục client traffic có kiểm soát:** Publisher/consumer reconnect, outbox dispatcher resume, áp dụng rate limit nếu backlog lớn; tránh retry storm.

**Bước 8 — Đối soát:** Danh sách event IDs, confirms/returns, DB commits, unacked/redelivery, DLQ và các job đang chờ; không chỉ nhìn số lượng messages giảm.

**Bước 9 — Xác nhận phục hồi:** RTO, error budget, queue age và business completion đạt tiêu chí; ghi lại nguyên nhân và bổ sung regression/chaos test.

### 9.3. Tại sao phải giữ node identity và data directory?

RabbitMQ node name thường lấy từ hostname và được dùng trong cluster identity cùng cách đặt data directory. Thay hostname hoặc cấu hình `RABBITMQ_NODENAME`/`RABBITMQ_MNESIA_DIR` có thể khiến node khởi động với một **database rỗng**.

```text
Trước outage:
  rabbit@node-a -> /var/lib/rabbitmq/mnesia/rabbit@node-a (có data)
Sau outage, hostname đổi:
  rabbit@node-new -> /var/lib/rabbitmq/mnesia/rabbit@node-new (rỗng)

Node có thể trông như broker mới, không có message stores cũ.
```

Tên thư mục minh họa có thể khác theo image/package/OS. **Không dựa vào tên path này để tìm rồi xóa dữ liệu.** Xem `rabbitmq-diagnostics environment` hoặc cấu hình runtime và volume mappings của chính hệ thống, đối chiếu với backup/runbook.

Nếu một peer đã bị `reset` thành cluster identity mới, node còn dữ liệu cũ có thể bị từ chối rejoin vì **hai bên không thống nhất membership**. Đó là trường hợp cần đánh giá dữ liệu và quy trình recovery, **không tự reset luôn node có dữ liệu quan trọng**.

### 9.4. Không có Khepri quorum không đồng nghĩa “hãy force boot”

Trong RabbitMQ 4.3+, `force_boot` không hỗ trợ vì Khepri cần majority. Lệnh `forget_cluster_node` hoặc thay thế node mất vĩnh viễn cũng cần điều kiện cluster membership/quorum thích hợp.

Khi chỉ còn minority nodes:

- Không cố giả lập majority bằng node tên mới/dữ liệu rỗng.
- Không xóa member entries chỉ để có cảm giác số node ít hơn.
- Không ép một follower chưa có log đầy đủ thành leader nhận writes.
- Nếu members còn lại có thể phục hồi, ưu tiên khôi phục **các members gốc** và dữ liệu của chúng.
- Nếu đa số mất vĩnh viễn, dùng **hướng dẫn Khepri failure recovery**, backup/restore và hỗ trợ vận hành đúng phiên bản; có thể phải chấp nhận mất dữ liệu hoặc xây cluster mới sau khi đã xác nhận phương án DR.

**Không thể suy ra phương án khôi phục an toàn từ số node đang Running đơn thuần.**

## 10. Thứ tự kiểm tra sau khi cluster “đã lên”

### 10.1. Quy tắc 7 cửa kiểm soát

```text
G1. Node identity + data dir + RabbitMQ/Erlang versions
   ↓
G2. Node process/app, listeners, inter-node connectivity
   ↓
G3. Expected cluster membership và Khepri metadata majority
   ↓
G4. Quorum queues/streams có leader, majority, catch-up; classic leaders sẵn sàng
   ↓
G5. Exchanges, bindings, vhosts, users/permissions, policies đúng
   ↓
G6. Publisher confirms/returns, consumer ack/recovery, DLQ, backlog
   ↓
G7. DB/outbox và nghiệp vụ end-to-end đạt SLO
```

Các bước G3–G5 cần lặp lại sau khi nodes còn lại rejoin. Node có thể đã mở cổng nhưng follower queues vẫn đang catch-up. Đừng tuyên bố “đã khôi phục hoàn toàn” ngay khi node mới xuất hiện trong `Running Nodes`.

### 10.2. Bảng chi tiết sau restart

| Gate | Lệnh / dữ liệu quan sát | Kỳ vọng |
| --- | --- | --- |
| Node app | `rabbitmq-diagnostics check_running` | RabbitMQ application running trên các nodes cần thiết |
| Inter-node | `rabbitmq-diagnostics cluster_status`, DNS/network diagnostics | Các node cũ nhìn thấy đúng peers |
| Khepri | Cluster majority, metadata operation health/logs | Không còn timeout do thiếu majority |
| Quorum queue | `rabbitmq-queues quorum_status --vhost /shop orders.critical` | Leader tồn tại, online majority, replicas catch-up |
| Stream | `rabbitmq-streams stream_status -p /shop audit.events` | Stream leader/replicas theo kế hoạch |
| Classic queue | `rabbitmqctl list_queues` và leader/node availability | Node chứa classic message data đã phục hồi |
| Routing | Topology/binding/policy kiểm tra hoặc synthetic publish có `mandatory` | Message đến queue đúng, không nhầm `NO_ROUTE` |
| Publisher | Confirm ack/nack/return rate, pending outbox | Sự kiện đã gửi được xác nhận hoặc giữ UNKNOWN để retry |
| Consumer | Active consumers, ack/redelivery/reject rates | Xử lý đúng, không requeue nóng |
| Business | DB transaction, processed-event unique ID, job state | Không mất ID quan trọng, không double-apply side effect |
| Capacity | Disk alarms, memory alarms, queue age, flow control | Không nghẽn khi backlog được xử lý lại |

### 10.3. Quorum queue “có tên” nhưng chưa có leader

Một message queue có thể hiện ra trong `list_queues` do **metadata** đã được phục hồi, trong khi queue chưa đủ members online hoặc leader election chưa xong.

Ví dụ trên cluster A/B/C/D/E:

```text
Khepri metadata: A B C D E, có 3/5 -> READY.
Queue orders.critical: members B D E.
Hiện tại chỉ A B C đang online.

Queue còn B = 1/3 -> chưa có queue majority,
dù A B C đủ Khepri majority.
```

Giải pháp thường là khôi phục **D hoặc E** để đạt `2/3`; không phải xóa queue và declare lại. Nếu D/E mất vĩnh viễn, chuyển sang quy trình thay members/DR có đánh giá an toàn dữ liệu.

### 10.4. Classic queue khác quorum/stream

Với classic queue trên node C:

- Nếu C restart và disk còn, queue có thể trở lại hoạt động khi C phục hồi.
- Nếu C không bao giờ trở lại và disk mất, các nodes khác không có bản copy để phục hồi backlog.
- Metadata đã nhìn thấy tên classic queue không chứng minh có message data.
- Một **DLQ classic** cũng có rủi ro tương tự; DLQ quan trọng nên được chọn loại queue/HA tương ứng.

**Durable queue + persistent message không đồng nghĩa replicated queue.**

## 11. Java Client và Spring AMQP sau restart

### 11.1. Broker HA chưa đủ nếu client chỉ biết một node

```text
Spring Boot -> rabbit@node-a (node A hỏng)
                     |
                     +-- quorum queue vẫn có majority ở B/C.

Ứng dụng chỉ cấu hình host node-a, không có endpoint thay thế:
    -> Không thể tự tìm đường tới B/C.
```

Phải có chiến lược **nhiều endpoints** hoặc load balancer/cluster-aware discovery phù hợp, và client **reconnect** sau khi socket cũ bị cắt.

Ví dụ cấu hình Spring Boot:

```yaml
spring:
  rabbitmq:
    addresses: rabbit-a.internal:5671,rabbit-b.internal:5671,rabbit-c.internal:5671
    virtual-host: /shop
    ssl:
      enabled: true
    # username/password cấp bằng Secret Manager / environment bảo mật.

    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true

    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
```

Địa chỉ ví dụ phải được thay bằng endpoints thực tế; TLS certificates phải có SAN/hostname phù hợp. Spring AMQP có cơ chế kết nối lại và restart listener container, nhưng việc client phục hồi **không bảo đảm tất cả publish đã gửi trước disconnect thành công**.

### 11.2. Publisher confirm bị mất là trạng thái UNKNOWN

```mermaid
sequenceDiagram
    participant API as Publisher + Outbox
    participant A as Node A
    participant Q as Quorum Queue B/C
    API->>A: Publish eventId=E-100
    A->>Q: Route + replicate
    Q-->>A: Commit majority
    Note over A: Node A lỗi trước khi confirm đến client
    A--xAPI: Connection lost
    Note over API: Không có confirm; outcome UNKNOWN
    API->>Q: Retry E-100 sau recovery
    Note over Q: Có thể nhận bản sao nếu lần đầu đã commit
```

Lời giải là **transactional outbox + idempotent consumer**, không phải “retry chắc chắn không trùng”:

- Mỗi event có `eventId` bền vững.
- Ghi event trong DB outbox trước khi publish khi nghiệp vụ yêu cầu.
- Broker confirm đã về và không có return thì mark trạng thái theo contract.
- Confirm chưa rõ → giữ `PENDING/UNKNOWN` để retry có kiểm soát.
- Consumer dùng unique constraint/processed-event table để tránh side effect trùng.

### 11.3. Consumer ack có thể bị thất lạc

```text
Consumer nhận E-100 -> DB commit OK
           |
     basicAck(tag)
           |
   Connection mất trước khi broker nhận ack
           |
 RabbitMQ có thể requeue E-100
           |
 Consumer khác nhận lại -> idempotency skip -> ack tag mới
```

Lưu ý:

- Delivery tag thuộc **channel**, không phải message ID; không dùng lại tag cũ sau reconnect.
- `AcknowledgeMode.AUTO` của Spring thường ack sau listener hoàn tất; không giống broker autoAck.
- `MANUAL` phải ack/nack **đúng channel và đúng delivery**.
- Redelivery sau restart là **hành vi hợp lệ của at-least-once delivery**, không phải broker “nhân đôi dữ liệu sai”.
- Với stream readers, dùng offset/checkpoint/replay riêng, không gắn RabbitMQ Java Client `basicAck` lên stream offset.

### 11.4. Khi nên tạm khóa publishers/consumers?

Trong full-cluster maintenance:

- Dừng nhận HTTP request mới khi contract cho phép, hoặc commit vào DB/outbox để xử lý sau.
- Không để scheduler gửi publish vô hạn rồi retry nóng khi broker hoàn toàn unavailable.
- Có thể pause/resume outbox dispatcher theo service-level gates.
- Sau phục hồi, tăng concurrency/rate từ từ để tránh DB/queue bị dồn tải đột ngột.
- Nếu business yêu cầu strict ordering, kiểm tra mỗi queue/stream partition và idempotent state transition; không tin rằng reconnect giữ mọi thứ tự request trước outage.

**Application readiness** phải phụ thuộc vào dịch vụ mà nó thực sự cần; những service chỉ tạo outbox có thể tiếp tục nhận một phần traffic khi RabbitMQ downtime nếu DB/outbox còn bền vững và sản phẩm cho phép.

## 12. Các lệnh có thể và không thể dùng trong restart

### 12.1. Lệnh kiểm tra an toàn hơn

```bash
# Read-only / diagnostics trong cluster đã khởi chạy:
rabbitmq-diagnostics status
rabbitmq-diagnostics check_running
rabbitmq-diagnostics cluster_status
rabbitmq-diagnostics check_if_node_is_quorum_critical
rabbitmqctl list_queues -p /shop \
  name type durable messages_ready messages_unacknowledged

rabbitmq-queues quorum_status --vhost /shop orders.critical
rabbitmq-streams stream_status -p /shop audit.events
```

### 12.2. Lệnh thay đổi trạng thái phải có kế hoạch

| Lệnh | Ý nghĩa | Khi nào dùng? |
| --- | --- | --- |
| `rabbitmq-upgrade drain` | Đưa node vào maintenance; hạn chế client connections, cố gắng chuyển leaders | Rolling maintenance có kiểm soát |
| `rabbitmq-upgrade revive` | Đưa node ra khỏi maintenance mode nếu đổi kế hoạch trước restart | Khi hủy drain |
| `rabbitmqctl stop` | Dừng node/broker process theo CLI | Khi được phép stop node |
| `rabbitmqctl stop_app` | Dừng RabbitMQ application nhưng Erlang VM còn | Tác vụ vận hành đặc biệt, không mặc định thay full OS restart |
| `rabbitmqctl start_app` | Bật lại RabbitMQ application sau stop_app | Khi workflow `stop_app` là có chủ đích |
| `rabbitmqctl join_cluster` | Tham gia/đổi cluster membership | **Không cần** cho restart bình thường của node đã thuộc cluster |
| `rabbitmqctl reset` / `force_reset` | Reset local node metadata/state | **Không** dùng để “restart nhanh” |
| `rabbitmqctl forget_cluster_node` | Loại node khỏi cluster membership | Chỉ cho decommission/recovery đã đánh giá, không phải normal restart |
| `rabbitmqctl force_boot` | Legacy force startup | **Không hỗ trợ Khepri** |
| Xóa PVC/data directory | Mất node state/data | Không dùng để sửa lỗi startup hoặc readiness |
| `rabbitmq-queues add_member` | Thêm queue replica member | Chỉ khi thay membership theo runbook, không phải automatic restart |

### 12.3. “Đang chờ quorum” thường không phải lý do reset

Một node chạy `rabbitmq-diagnostics ping` được nhưng `check_running` vẫn fail sau full stop có thể đơn giản là đang chờ Khepri majority. Hãy xác minh **bao nhiêu nodes đã start và có thể liên lạc**, không tự làm `reset`.

Ngược lại, nếu đã đủ majority nhưng boot vẫn fail, tiếp tục xem logs về:

- Disk permission/full hoặc dữ liệu bị hỏng;
- Erlang cookie hoặc inter-node TLS;
- Hostname/node name mismatch;
- Plugin/feature flag hoặc version không tương thích;
- Node bị reset hoặc có cluster identity khác;
- Network partition/firewall/EPMD;
- Per-queue leader/membership không đủ.

## 13. Thực hành: thiết lập phòng lab có thể tái lập

### 13.1. Môi trường

- Ba RabbitMQ nodes **riêng cho thí nghiệm** (VMs, containers hoặc Operator test namespace).
- Cùng RabbitMQ/Erlang versions, Erlang cookie và network nội bộ.
- Mỗi node có data directory riêng; nếu thử restart cần **persistent disk/volume**.
- Quorum queue `lab.orders.q` với ba members, classic queue `lab.emails.q`, stream `lab.audit.s` nếu stream plugin được bật.
- Exchange `lab.events`, các bindings đã được provision.
- Một publisher Java/Spring với confirms, một consumer với manual/Spring AUTO ack và DB idempotency.
- Một tập test events `E-001..E-050`, mỗi event ID duy nhất.
- Không sử dụng queue, credentials hoặc DLQ production.

### 13.2. Chuẩn bị baseline

1. Xác nhận cluster có đúng ba running nodes.
2. Đọc `quorum_status`: queue có ba members, majority `2/3`.
3. Xác định node leader của classic queue và stream.
4. Publish 50 events, lưu event IDs đã nhận confirms và return state.
5. Bắt consumer xử lý một phần, ghi business side effects ở DB/inbox.
6. Đo `Ready/Unacked`, DLQ và outbox pending, lưu timestamp.
7. Chụp log/metrics mẫu để đối chiếu, không export secrets.

### 13.3. Lab A — Rolling restart một follower

1. Chọn node không phải classic queue leader nếu muốn tránh downtime của classic queue.
2. Kiểm tra `check_if_node_is_quorum_critical` trả thành công.
3. Dùng `rabbitmq-upgrade drain` theo maintenance workflow nếu phù hợp.
4. Stop **một node**; xác minh 2/3 members quorum còn và publish/consume có thể tiếp tục.
5. Start lại đúng node/data directory cũ.
6. Đợi queue follower sync và node cluster healthy.
7. Đối soát event IDs/DB, không dừng node tiếp theo khi chưa catch-up.

**Kết quả mong đợi:** Workload quorum queue có thể chịu một member ngừng với gián đoạn ngắn tùy leader/client; classic queue nếu leader nằm trên node bị stop có downtime.

### 13.4. Lab B — Restart node leader quorum queue

1. Đọc `quorum_status` để biết leader hiện tại.
2. Xác minh có đủ majority nếu leader stop.
3. Chủ động dừng leader node trong môi trường lab.
4. Quan sát leader election ở members còn lại, confirm latency và client reconnect.
5. Consume/ack một số events sau election.
6. Start lại leader cũ; follower catch up theo log.
7. Đối soát event IDs đã confirm và trạng thái DB.

**Không** assert rằng leader mới luôn là node cụ thể: election theo Raft, có thể khác giữa các lần test.

### 13.5. Lab C — Full restart với đủ majority

1. Pause ingress/publishers; đảm bảo outbox còn lưu bền vững.
2. Đo baseline, stop tất cả nodes test có kiểm soát mà không reset data.
3. Khởi chạy một node, quan sát nó có thể đang đợi metadata quorum.
4. **Khởi chạy node thứ hai mà không đợi node đầu đạt Ready**.
5. Đợi Khepri đạt 2/3 và RabbitMQ nodes hoàn tất startup.
6. Khởi chạy node thứ ba, xác minh catch-up.
7. Kiểm tra metadata, classic queue/node, quorum/stream majority, publisher/consumer.
8. Resume traffic có kiểm soát và đối soát 50 event IDs.

**Tiêu chí đạt:** không áp dụng cứng “last stop first start”, không dùng `force_boot` hoặc reset.

### 13.6. Lab D — Mô phỏng Kubernetes `OrderedReady` deadlock

Chỉ chạy trên namespace test có thể xóa/recreate:

1. Tạo mô hình StatefulSet dùng `OrderedReady` và readiness cần `check_running`.
2. Giả lập full-cluster restart; quan sát pod đầu đợi quorum và pod sau không được tạo.
3. Ghi nhận logs chứng minh node thiếu peers, không phải mất queue data.
4. Sửa phương án thành `podManagementPolicy: Parallel` theo quy trình thay StatefulSet hợp lệ.
5. Cho đủ pods start, đợi Khepri majority và queue replicas recovery.
6. Dùng TCP readiness cho node service nếu phù hợp; để monitoring khác kiểm tra per-queue health.

**Không** thực hiện thí nghiệm này trên production; cần triển khai Operator/Helm/chart phù hợp thay vì tự sửa StatefulSet quản lý bởi Operator.

### 13.7. Lab E — Mất Khepri majority và không được force boot

1. Trong cluster ba nodes test, dừng hai nodes.
2. Quan sát cluster chỉ còn 1/3 không thể cập nhật metadata an toàn; một số operations timeout.
3. Thử lại bằng cách **khởi động các peers gốc** với data directories cũ.
4. Đợi đạt 2/3 và kiểm tra metadata/queue majority hồi phục.
5. Không chạy `force_boot`, `reset` hoặc quên nodes để giả vờ đạt đa số.

**Tiêu chí đạt:** biết khi nào chờ/khôi phục member gốc, khi nào escalation sang DR.

### 13.8. Lab F — Crash sau DB commit trước ack

1. Producer publish event ID `E-900`, confirm nhận.
2. Consumer nhận, transaction DB commit thành công rồi bị kill/đóng channel **trước ack**.
3. Khởi động lại consumer qua node khác.
4. Message có thể được redeliver; consumer bỏ qua side effect do unique event ID.
5. Ack delivery mới trên đúng channel và đối soát DB chỉ áp dụng một lần.

**Tiêu chí đạt:** khôi phục broker không chứng minh exactly-once; ứng dụng cần idempotency.

### 13.9. Lab G — Broker publish outcome UNKNOWN

1. Publish event `E-901` qua node sắp dừng, cố tình ngắt connection sau khi gửi nhưng trước khi client nhận confirm.
2. Producer đánh dấu `UNKNOWN`, **không tự khẳng định message đã thất bại**.
3. Khôi phục cluster, cho outbox dispatcher retry có kiểm soát.
4. Consumer dedupe `E-901` dù broker có thể đã nhận lần đầu.
5. Kiểm tra end-to-end final result một lần.

## 14. Ma trận kiểm thử và tiêu chí chấp nhận

| Test | Fault injection / action | Điều phải quan sát |
| --- | --- | --- |
| T01 | Restart một follower khi cluster 3/3 | Còn metadata majority 2/3; queue majority tương ứng |
| T02 | Restart quorum leader | Có election; client recover; event đã confirm được đối soát |
| T03 | Dừng node chứa classic queue | Classic queue có thể unavailable; peers không tự có bản sao dữ liệu |
| T04 | Dừng node thứ hai khi follower đầu chưa trở lại | Preflight/quorum-critical gate chặn trước |
| T05 | Full stop rồi chỉ start một node của cluster ba | Có thể chờ Khepri majority; không tự đạt Ready |
| T06 | Start node thứ hai của cluster ba | Khepri có thể hoàn tất boot với 2/3 |
| T07 | Cluster năm node chỉ start hai | Hai nodes có thể chờ node thứ ba/timeout |
| T08 | Cluster năm node metadata 3/5 nhưng queue chỉ 1/3 | Metadata hoạt động nhưng queue chưa có majority |
| T09 | Kubernetes OrderedReady + check_running | Thấy deadlock, xác định do deployment gates |
| T10 | Kubernetes Parallel | Có thể tạo đủ pods và đạt majority |
| T11 | Node name thay đổi hoặc PVC mount sai | Nhận diện blank node, không xóa dữ liệu cũ |
| T12 | Erlang cookie/network port sai | Cluster peer connectivity fail, không nhầm lỗi message |
| T13 | Publisher connection mất trước confirm | Outcome UNKNOWN, outbox giữ event |
| T14 | Consumer DB commit rồi mất ack | Redelivery có thể xảy ra, DB idempotent |
| T15 | Quorum queue follower rejoin | Member catch-up và health gate pass trước bảo trì tiếp |
| T16 | Stream leader hỏng còn majority | Stream recovery, offsets/replay theo contract |
| T17 | Node hết disk ngay sau restart | Alarm/blocked publishers, không tuyên bố healthy |
| T18 | Definitions import vào cluster mới | Topology có thể tái tạo, **không** khôi phục message backlog |
| T19 | Missing DLX/binding sau restart/provision | Mandatory returns hoặc DLQ test phát hiện |
| T20 | Sau restart chạy 100 publishers cùng retry | Backpressure/rate limits ngăn retry storm |
| T21 | Quorum metadata phục hồi nhưng classic leader vắng | Cluster có thể hoạt động một phần, classic queue chưa có dữ liệu live |
| T22 | Outbox backlog drain sau recovery | Không mất event IDs, retry không double-apply business state |

**Không chỉ assert process exit code 0 hoặc pod Ready.** Chấp nhận test khi **queue state, publisher confirms/returns, consumer ack và DB/outbox** cùng đáp ứng yêu cầu nghiệp vụ.

## 15. Metric, alert và quan sát sau restart

### 15.1. Những tín hiệu quan trọng

| Metric / log | Kỳ vọng khi phục hồi | Cảnh báo khi |
| --- | --- | --- |
| Running/expected nodes | Từng node cũ rejoin đúng cluster | Missing/unknown member hoặc cluster view mâu thuẫn |
| Khepri leader/quorum health | Metadata majority ổn định | Metadata changes timeout, cluster minority |
| Quorum queue online members | Có leader và majority | Thành viên online dưới majority |
| Stream leader/replicas | Có leader, replicas đủ, lag giảm | Stream unavailable hoặc catch-up dừng |
| Classic queue leader node | Node chứa message data hoạt động | Leader mất hoặc queue unavailable |
| Publisher confirm latency | Trở về SLO | Timeout/nack/unknown tăng |
| Publisher returns | Gần mức baseline | `NO_ROUTE` tăng sau topology change |
| Consumer redeliveries | Có thể tăng ngắn rồi giảm | Requeue loop kéo dài |
| `messages_ready` và `messages_unacknowledged` | Backlog giảm theo capacity | Ready tăng mãi hoặc Unacked không giải phóng |
| Outbox pending age | Giảm sau resume | Event cũ bị kẹt quá SLA |
| Disk/memory alarms | Không có alarm chặn publish | Disk low, memory alarm, flow control |
| Application connection recovery | Kết nối ổn định trở lại | Reconnect storms hoặc auth/TLS errors |
| Business duplicate skipped count | Có thể tăng do redelivery hợp lệ | Side effects trùng hoặc mất dữ liệu |

### 15.2. Structured log gợi ý

```text
2026-11-28T17:00:00+07:00 INFO restart.begin type=rolling target=node-a
2026-11-28T17:00:01+07:00 INFO quorum.precheck target=node-a result=PASS
2026-11-28T17:00:02+07:00 INFO maintenance.drain target=node-a
2026-11-28T17:00:08+07:00 INFO node.stopped target=node-a
2026-11-28T17:00:30+07:00 INFO node.started target=node-a
2026-11-28T17:00:35+07:00 INFO cluster.members expected=3 running=3
2026-11-28T17:00:38+07:00 INFO queue.replicas queue=orders.critical online=3 majority=2
2026-11-28T17:00:42+07:00 INFO test.publish eventId=E-900 result=ROUTED_CONFIRMED
2026-11-28T17:00:43+07:00 INFO test.consume eventId=E-900 committed=true ackSent=true
2026-11-28T17:00:45+07:00 INFO restart.postflight result=PASS
```

Đây là log **minh họa**, không phải format gốc RabbitMQ. `ackSent=true` chỉ chứng minh app đã gửi consumer ack, không có response confirm riêng cho consumer ack; phải dựa vào idempotency và redelivery handling.

## 16. Xử lý sự cố thường gặp sau restart

| Triệu chứng | Nguyên nhân có thể | Cách xử lý đúng |
| --- | --- | --- |
| Một node chạy `ping` nhưng `check_running` fail | Đang đợi Khepri majority | Start đủ peers, đọc logs, không reset |
| Cluster ba node chỉ có một pod, các pod khác không xuất hiện | `OrderedReady` + readiness gate | Đổi chiến lược triển khai sang Parallel/Operator |
| Cluster năm node có hai pods không boot xong | Cần 3/5 Khepri majority | Start node thứ ba, kiểm tra peer connectivity |
| Node “khởi động mới hoàn toàn” sau reboot | Hostname/node name hoặc data path/PVC thay đổi | Bảo tồn disk, đối chiếu identity/mount, không tự xóa |
| Cluster_status thấy mọi nodes nhưng một quorum queue không hoạt động | Queue membership không có online majority/leader | `quorum_status`, phục hồi đúng replica members |
| Classic queue chưa có consumers dù cluster vẫn healthy | Node chứa classic leader/data unavailable | Phục hồi đúng node/data, đánh giá RTO/RPO |
| Queue mới bị `PRECONDITION_FAILED` khi Spring start | App redeclare khác queue type/args | Đồng bộ IaC/Spring topology, không xóa queue có message |
| Publish timeout sau restart | Quorum queue chưa có majority, broker blocked, network/TLS | Kiểm tra queue status, alarms, client logs |
| Publish confirm ack nhưng event không vào queue | Exchange không route, publisher return | Bật mandatory+returns, kiểm tra bindings |
| Backlog tăng vọt | Consumer reconnect chậm, DB bị quá tải | Resume dần, rate limit và capacity |
| Một message xuất hiện 2 lần | Ack thất lạc hoặc retry publish UNKNOWN | Idempotency theo event ID |
| Connection `ACCESS_REFUSED` sau restore | User/vhost/permissions mismatch, token hết hạn | Kiểm tra authz/IdP, không cấp admin tùy tiện |
| Khepri majority khôi phục nhưng metadata query còn timeout | Slow IO/replication, network hoặc store issue | Khepri/cluster logs, disk/network, escalation |
| Node A trước đây chứa leader nhưng rejoin với identity khác | Node data path/cookie/cluster identity sai | Đối chiếu identity và runbook recovery |
| Liveness cứ kill pod khi đang chờ majority | Probe quá nhạy/không phù hợp | Sửa liveness/startup probes, tránh restart storm |
| DLQ message biến mất khi source phục hồi | DLQ classic không replica, TTL/retention hoặc routing sai | Điều tra topology/data DR, tránh kết luận từ source queue |
| Người vận hành định dùng `force_boot` | Áp dụng nhầm Mnesia guide | Khepri không hỗ trợ; dùng majority/recovery docs |
| Dừng node thứ hai quá sớm sau node thứ nhất | Replica chưa rejoin/catch-up | Chờ postflight gates trước bước tiếp |
| Cluster restart nhưng client chỉ trỏ node cũ | Connection endpoint single point of failure | Cấu hình nhiều addresses/LB, reconnect |
| Metadata import thành công nhưng queue chứa 0 message | Definitions không lưu message data | Backup/data restore/outbox recovery riêng |

## 17. Câu hỏi tự kiểm tra

1. **Điều kiện cốt lõi khi start lại toàn bộ cluster RabbitMQ 4.3+?** — Đủ **majority của Khepri cluster nodes** để bầu metadata leader và hoàn tất startup.
2. **Cluster ba nodes chỉ bật node A, tại sao `check_running` có thể fail?** — A còn `1/3`, chưa đủ Khepri majority.
3. **Có bắt buộc node tắt cuối bật đầu trên Khepri 4.3+?** — Không, đó không phải quy tắc bắt buộc như một số hướng dẫn Mnesia cũ.
4. **Có nên dùng `force_boot` nếu thiếu Khepri quorum?** — Không, lệnh này không hỗ trợ Khepri.
5. **Tại sao `OrderedReady` có thể deadlock full cluster restart?** — Pod đầu chờ quorum để Ready, Kubernetes không tạo pod tiếp theo.
6. **Thay `OrderedReady` bằng gì trong StatefulSet RabbitMQ?** — Thông thường `podManagementPolicy: Parallel` theo docs/Operator.
7. **`rabbitmq-diagnostics ping` có đủ chứng minh cluster healthy không?** — Không, chỉ kiểm tra Erlang runtime reachable.
8. **Trước rolling stop, lệnh nào giúp biết node quorum-critical?** — `rabbitmq-diagnostics check_if_node_is_quorum_critical`.
9. **Trước khi stop node thứ hai, cần chờ gì?** — Node trước rejoin, quorum queues/streams có majority/replica catch-up và postflight pass.
10. **Khepri majority có nghĩa mọi queue đủ majority không?** — Không; mỗi quorum queue/stream có membership riêng.
11. **Classic durable queue có tự có dữ liệu trên peer node khi leader mất?** — Không trong RabbitMQ 4.x.
12. **Việc đổi hostname có thể tạo triệu chứng gì?** — Node data dir/identity đổi, start như broker trống hoặc không rejoin được.
13. **Đổi password hoặc TLS cert khi restart cần kiểm tra gì?** — Client/server authentication, inter-node connectivity, secrets và certificate validity.
14. **Vì sao không xóa PVC để chữa pod NotReady?** — Có thể mất dữ liệu node, không sửa được Khepri majority.
15. **Publisher mất confirm trong thời gian node chết, trạng thái publish là gì?** — UNKNOWN, không chứng minh thành công hay thất bại chắc chắn.
16. **Consumer đã commit DB rồi ack thất lạc thì sao?** — Message có thể redeliver, cần idempotency.
17. **Đợi Spring RabbitListener reconnect đủ để báo phục hồi chưa?** — Chưa, cần publish/consume/DB checks và queue health.
18. **Node process chạy nhưng disk alarm còn, có thể xem đã healthy?** — Không; broker có thể đang chặn publishers/flow control.
19. **Definitions export có khôi phục quorum logs/stream segments không?** — Không.
20. **Nếu cluster năm nodes có metadata 3/5 nhưng queue chỉ online 1/3?** — Metadata có thể hoạt động, queue thiếu quorum.
21. **Vì sao không gọi `join_cluster` cho mỗi node restart?** — Node đã là member; normal restart phải giữ membership/data identity gốc.
22. **`rabbitmq-upgrade drain` có bảo vệ toàn bộ message data khi node mất disk không?** — Không, nó phục vụ maintenance/chuyển leaders/clients trong giới hạn.
23. **Làm sao biết full restart thực sự xong?** — Node identity, cluster majority, queues/streams, routing, confirms/acks và business state đều pass.
24. **Hai nodes có thể chịu lỗi một node trong Raft majority group không?** — Không; majority của hai là hai.
25. **Khi nào phải chuyển sang disaster recovery?** — Khi thiếu members/data/cluster identity không thể khôi phục an toàn theo normal restart.

## 18. Checklist vận hành trước và sau restart

### 18.1. Trước khi restart

- [ ] Xác định đúng kiểu sự cố: rolling, full shutdown, crash, upgrade hay replacement.
- [ ] Kiểm tra RabbitMQ version/metadata backend (4.3+ Khepri).
- [ ] Nắm danh sách cluster nodes, node names, DNS, cookie, plugin/feature flag.
- [ ] Kiểm tra data dirs/PVC, disk health, backups và failure domains.
- [ ] Xác nhận Khepri metadata majority và từng quorum/stream membership.
- [ ] Kiểm tra `check_if_node_is_quorum_critical` trước rolling stop.
- [ ] Kiểm kê classic queue leaders và SLA của từng queue.
- [ ] Ghi baseline Ready/Unacked, confirms, DLQ, outbox, consumer positions.
- [ ] Có phương án pause ingress, graceful client stop và idempotent restart.
- [ ] Kubernetes hỗ trợ start đủ pods, không bị OrderedReady deadlock.
- [ ] Không chạy destructive reset/force/forget chỉ để thử.
- [ ] Có người chịu trách nhiệm rollback, time budget và RTO/RPO mục tiêu.

### 18.2. Sau khi restart

- [ ] Đúng nodes cũ với đúng data directories, versions và cluster identity.
- [ ] RabbitMQ app running, listeners và inter-node connectivity thông suốt.
- [ ] Cluster metadata Khepri có majority, log không còn timeout bất thường.
- [ ] Các quorum queues/streams có leaders, online majority và catch-up phù hợp.
- [ ] Classic queue leaders trở lại, backlog truy cập được nếu disk còn.
- [ ] Exchange/bindings/vhosts/users/policies/permissions đúng dự kiến.
- [ ] Publisher confirms/returns hợp lệ cho các synthetic events.
- [ ] Consumers có thể nhận, commit, ack; lỗi redelivery nằm trong kiểm soát.
- [ ] Outbox PENDING/UNKNOWN được tiếp tục, không mất event IDs.
- [ ] Database không có double business effects; job states được đối soát.
- [ ] Không có disk/memory alarms hoặc retry/requeue storm.
- [ ] Monitoring/alerts khôi phục, báo cáo thời gian RTO và tác động.
- [ ] Với rolling: **chỉ sau những bước này mới dừng node tiếp theo**.

## 19. Tóm tắt

Khi khởi động lại cụm RabbitMQ, cần phân biệt **thứ tự start của các processes** với **thứ tự khôi phục những chức năng thực sự**:

1. **Nền tảng và identity:** DNS, Erlang cookie, network, persistent storage, node names.
2. **Metadata majority:** RabbitMQ 4.3+ dùng Khepri; một cluster đang restart cần đủ đa số nodes để bầu leader và hoàn tất boot. Không lấy hướng dẫn `last-down-first-up`/`force_boot` của Mnesia cũ làm cách chữa mặc định.
3. **Data majority:** Mỗi quorum queue/stream có replica group riêng; classic queue cần node chứa bản dữ liệu duy nhất.
4. **Client recovery:** Java/Spring connections phải reconnect, publishers xử lý confirm UNKNOWN, consumers chấp nhận redelivery.
5. **Business readiness:** Confirm/return, ack, DB/outbox/idempotency, DLQ/backlog và SLO đều phải được kiểm chứng.

**Rolling restart:** kiểm tra quorum-critical → drain/stop/start **một node** → đợi rejoin và replicas catch-up → xác minh end-to-end → mới tiếp tục node khác.

**Full-cluster restart:** stop ingress có kiểm soát, giữ disks và identities, **start đủ majority nodes mà không chờ từng node Ready trước khi start node tiếp**, rồi kiểm tra metadata, từng queue/stream và nghiệp vụ. Trên Kubernetes, tránh deadlock bằng `podManagementPolicy: Parallel` hoặc hướng triển khai tương đương do RabbitMQ Operator hỗ trợ.

Khả năng khôi phục không được quyết định bằng một lệnh “start succeeded”, mà bằng **sự toàn vẹn event IDs và khả năng xử lý công việc thật sau phục hồi**.

## Tài liệu tham khảo

- [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering): node restarts, cluster startup, Kubernetes readiness deadlock, node identity và recovery.
- [RabbitMQ — Clustering and Khepri](https://www.rabbitmq.com/docs/metadata-store/clustering): majority requirements, startup của 5-node cluster, membership changes.
- [RabbitMQ — Metadata Store](https://www.rabbitmq.com/docs/metadata-store): Khepri metadata và sự khác biệt với message data.
- [RabbitMQ — Everyday Operations with Khepri](https://www.rabbitmq.com/docs/metadata-store/everyday-operations): metadata operations khi mất cluster majority.
- [RabbitMQ — How Khepri Approaches Failure Recovery](https://www.rabbitmq.com/docs/metadata-store/failure-recovery): Raft, minority, leader election và schema catch-up.
- [RabbitMQ — Clustering and Network Partitions](https://www.rabbitmq.com/docs/partitions): Mnesia removal và Raft partition semantics từ 4.3.
- [RabbitMQ — Upgrading RabbitMQ](https://www.rabbitmq.com/docs/upgrade): quorum-critical checks, `rabbitmq-upgrade drain`, rolling recovery và version constraints.
- [RabbitMQ — Deploying to Kubernetes](https://www.rabbitmq.com/docs/install-kubernetes-diy): StatefulSet `podManagementPolicy: Parallel`, persistent storage và probes.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): operational health checks, readiness/liveness và alerting.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): majority membership, leader failover và replicated queue state.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): stream leaders, replicas, retention và offset recovery.
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues): classic queue data location và durability limitations.
- [RabbitMQ — Backup and Restore](https://www.rabbitmq.com/docs/backup): cluster/node backups, schema vs message data, disaster recovery.
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): listener container recovery, acknowledgement, RabbitTemplate publisher confirms và returns.
- [Spring Boot — RabbitMQ Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): addresses, TLS, connection/recovery configuration.



