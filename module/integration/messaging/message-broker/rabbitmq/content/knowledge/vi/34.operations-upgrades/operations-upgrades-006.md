# Drain kết nối, dừng node và bảo trì có kế hoạch

> **Chương:** Vận hành và nâng cấp  
> **Phạm vi:** RabbitMQ AMQP 0-9-1, classic/quorum queues, streams, Spring AMQP/Java, cụm nhiều node và triển khai Kubernetes. Bài tập trung vào bảo trì **một node mỗi lần**; thay đổi phiên bản RabbitMQ phải tuân theo ma trận upgrade riêng.  
> **Nguyên tắc:** Mọi câu lệnh có thể ngắt kết nối hoặc dừng node trong bài chỉ là **mẫu runbook cho môi trường thử nghiệm/được phê duyệt**. Không chạy trực tiếp lên broker production/shared khi chưa có change ticket, backup và điều kiện an toàn được xác nhận.

## 1. Bối cảnh: có thể bảo trì node mà ứng dụng vẫn hoạt động không?

Một hệ thống gồm ba RabbitMQ nodes `rabbit@rmq-a`, `rabbit@rmq-b` và `rabbit@rmq-c`. Producer phát `orders.created` qua topic exchange, message được route vào một quorum queue có ba replicas. Consumer Java/Spring AMQP nhận message, ghi DB rồi ACK. Nhóm vận hành cần thay chứng chỉ TLS và khởi động lại `rmq-b`.

Nếu dùng `systemctl stop rabbitmq-server` ngay lập tức trên `rmq-b`:

- Các TCP/AMQP connections đang nối vào node đó bị cắt.
- Publish chưa nhận confirm có trạng thái không chắc chắn: có thể đã được broker chấp nhận hoặc chưa.
- Consumer deliveries chưa ACK có thể được requeue và giao lại sau khi connection/channel mất.
- Nếu `rmq-b` là quorum leader, một leader election có thể làm tăng p99 và tạo khoảng gián đoạn ngắn.
- Nếu quorum queue đang chỉ còn hai replicas online vì `rmq-c` đã hỏng, dừng `rmq-b` có thể làm mất đa số và khiến queue không phục vụ.
- Nếu ứng dụng chỉ biết hostname `rmq-b`, nó sẽ không tự sang node còn lại dù cluster vẫn khỏe.

Mục tiêu **bảo trì có kế hoạch** không phải “không có một TCP connection nào bị ngắt”, mà là:

1. Biết rõ tác động nào được phép và trong khoảng bao lâu.
2. Đảm bảo queue/stream có đủ quorum và cluster có capacity khi một node tạm không phục vụ.
3. Dừng cấp **kết nối mới** vào node sắp bảo trì.
4. Chuyển bớt trách nhiệm leader có thể chuyển an toàn.
5. Để ứng dụng tự nối lại tới node khác, khôi phục consumer và phát hiện publish mơ hồ.
6. Chỉ dừng node khi các điều kiện an toàn được xác nhận.
7. Đưa node trở lại, kiểm tra cluster, replica, traffic, backlog và SLO.
8. Có **điểm dừng (abort gate)** và phương án rollback rõ ràng.

**Kết quả học tập:** Bạn có thể soạn và thực thi trên lab một runbook drain–shutdown–restart–verify, phân biệt `suspend_listeners` với `rabbitmq-upgrade drain`, hiểu `check_if_node_is_quorum_critical`, bảo vệ publisher confirms và consumer ACK, và xử lý kịch bản Kubernetes Operator.

## 2. Drain không có nghĩa “lấy hết message khỏi queue”

Từ *drain* dễ gây hiểu nhầm. Trong RabbitMQ cần phân biệt ít nhất bốn hoạt động:

| Khái niệm | Điều thực hiện | Điều **không** tự bảo đảm |
| --- | --- | --- |
| **Drain node/maintenance mode** | Không nhận client connections mới, đóng các connections đang có, cố chuyển leadership khỏi node, đánh dấu maintenance | Không đợi tất cả consumer xử lý hết; không làm queue depth về 0; không sao lưu message |
| **Suspend listeners** | Tạm ngừng nhận client connections mới trên node | Không ngắt connections đang mở; không chuyển leader; không giảm `messages_unacked` |
| **Drain backlog** | Consumer tiếp tục đọc/ACK để giảm message đang chờ | Không đồng nghĩa một node được đưa khỏi service; có thể không cần khi queue replicated |
| **Graceful shutdown ứng dụng** | Ngừng nhận task mới, hoàn thành hoặc xử lý an toàn in-flight business work | Không thay thế việc broker kiểm tra quorum, disk hay replica readiness |

**Điểm mấu chốt:** `rabbitmq-upgrade drain` **chủ động đóng tất cả client connections hiện có** trên node mục tiêu theo RabbitMQ maintenance mode. Nó không đợi từng ứng dụng trả ACK xong như một HTTP server chờ hết request đang chạy. Vì thế publisher/consumer vẫn phải có logic chịu được đứt kết nối, redelivery và retry.

### 2.1. Chỉ một câu hỏi đúng cho mỗi lớp

```mermaid
flowchart TD
    Change["Bảo trì node B"] --> CL["Cluster: đủ quorum N-1?"]
    Change --> RT["Routing/LB: kết nối mới tránh B?"]
    Change --> CA["Clients: reconnect/confirm/ACK an toàn?"]
    Change --> CP["Capacity: A + C chịu được peak?"]
    Change --> OB["Observability: có metric + rollback?"]
    CL --> Gate{"Tất cả gate đạt?"}
    RT --> Gate
    CA --> Gate
    CP --> Gate
    OB --> Gate
    Gate -->|"Không"| Abort["Dừng, xử lý blocker trước"]
    Gate -->|"Có"| Drain["Drain node B"]
    Drain --> Stop["Shutdown/restart node B"]
    Stop --> Verify["Verify health + message flow"]
```

Không thay gate về quorum bằng việc “CPU tổng chỉ 20%”, và không thay gate kết nối bằng việc “Load balancer health đang xanh”: mỗi câu trả lời đo khía cạnh khác nhau.

## 3. Các điều kiện bắt buộc trước khi đưa node ra khỏi service

### 3.1. Biết rõ đối tượng bảo trì

Ghi lại trong change ticket:

- Tên node Erlang chính xác (`rabbit@rmq-b` hay tên dài có FQDN); không suy từ DNS alias.
- RabbitMQ/Erlang versions, cách cài (`systemd`, container, Cluster Operator), PVC/data directory và cơ chế restart.
- Thời lượng bảo trì dự kiến; thông thường maintenance mode chỉ dành cho cửa sổ ngắn, không để node “drained” kéo dài vô thời hạn.
- Queue types và các stream replicas nằm trên node; chủ sở hữu và mức quan trọng.
- Vhost, ứng dụng publisher/consumer, host list/LB, connections đang bám vào node.
- SLO: thời gian gián đoạn chấp nhận được, RPO/RTO, backlog drain, p99 latency, throughput degraded.
- Bản backup/restore đã kiểm chứng phù hợp với phương thức nâng cấp/bảo trì; người phê duyệt và điều kiện rollback.

**Backup topology definitions không phải backup message data.** Khi thay disk, volume, OS image hoặc RabbitMQ version, phải chuẩn bị phương án backup dữ liệu theo loại queue và quy trình chính thức. Không coi quorum replication là bản backup chống xóa nhầm.

### 3.2. Health và quorum

Trước khi bảo trì `rmq-b`, trên node mục tiêu hoặc từ công cụ CLI có quyền:

```bash
# Các câu lệnh dưới đây chỉ đọc trạng thái; ví dụ tên node là LAB.
rabbitmqctl -n rabbit@rmq-b cluster_status
rabbitmq-diagnostics -n rabbit@rmq-b status
rabbitmq-diagnostics -n rabbit@rmq-b check_running
rabbitmq-diagnostics -n rabbit@rmq-b check_local_alarms
rabbitmq-diagnostics -n rabbit@rmq-b check_if_node_is_quorum_critical

# Nếu có quorum queues đang thêm replica:
rabbitmq-diagnostics -n rabbit@rmq-b \
  check_if_new_quorum_queue_replicas_have_finished_initial_sync
```

**Cảnh báo quan trọng:** `check_if_node_is_quorum_critical` trả **mã lỗi khác 0** khi ngừng node mục tiêu sẽ làm một số quorum queues, streams hoặc internal components mất quorum. Khi đó **KHÔNG** dừng node, dù lệnh drain có chạy được. Đợi replicas hồi phục/sync hoặc đổi kế hoạch trong maintenance window.

**Ví dụ majority:** một nhóm quorum queue có 3 thành viên cần ít nhất 2 online. Nếu cả `rmq-a`, `rmq-b`, `rmq-c` còn khỏe, tạm dừng một node có thể còn đa số. Nếu `rmq-c` đã offline, ngắt thêm `rmq-b` sẽ còn một member; quorum bị mất. Nhưng **đếm node cluster chưa đủ**: replica membership của mỗi queue có thể không trải đều ba node.

### 3.3. Tình trạng replica và cluster ngoài phép check

Kiểm tra cả:

- Không có network partition, alarms memory/disk và spike disk latency bất thường.
- Không còn initial quorum replica synchronization đang diễn ra (lệnh ở trên).
- Queue/stream leaders và members có trạng thái hợp lệ, không có queue unavailable.
- Hệ thống A/C khi B tạm dừng có đủ CPU, network, disk và connection capacity; khi B ra khỏi rotation, connections sẽ dồn lên A/C.
- Publisher confirms và consumer ACK hoạt động; DLQ, retry/poison-message không bị hot loop.
- Các ứng dụng có nhiều AMQP endpoints hoặc LB chọn được **node còn sống**.
- Không có một bảo trì khác đồng thời làm giảm quorum hoặc hạ tầng liên node.

**Nếu một gate không đạt, dừng quy trình.** Không dùng `rabbitmqctl reset`, `forget_cluster_node` hay xóa data directory để “cho qua” quorum check.

## 4. Các lệnh liên quan: cùng nghe giống nhau nhưng tác động khác

| Lệnh | Tác động chính | Dùng khi |
| --- | --- | --- |
| `rabbitmqctl suspend_listeners` | Ngừng tiếp nhận **kết nối mới**; connections hiện tại còn nguyên | Muốn chuyển traffic dần ở lớp client/LB trước bảo trì |
| `rabbitmqctl resume_listeners` | Tiếp nhận client connections mới trở lại | Hủy bước suspend hoặc mở lại node |
| `rabbitmq-upgrade drain` | Đưa node vào maintenance; chặn listener, đóng connections, cố chuyển quorum leaders, đánh dấu maintenance | Bước chuẩn bị node trước shutdown |
| `rabbitmq-upgrade revive` | Thoát maintenance khi **chưa restart** và hủy kế hoạch | Rollback việc drain nếu dừng bảo trì |
| `rabbitmq-diagnostics check_if_node_is_quorum_critical` | Health check dự đoán quorum có mất nếu node tắt không | Gate bắt buộc trước dừng |
| `rabbitmq-upgrade await_online_quorum_plus_one` | **Chờ** các quorum/stream đủ thành viên online để mục tiêu có thể dừng an toàn | Tự động hóa preStop, không bỏ qua khi chờ lâu |
| `rabbitmqctl stop_app` | Dừng **ứng dụng RabbitMQ**, Erlang VM vẫn chạy | Tác vụ quản trị yêu cầu stop app, không đồng nghĩa host shutdown |
| `rabbitmqctl start_app` | Khởi động ứng dụng RabbitMQ trong Erlang VM đang chạy | Phục hồi sau `stop_app` |
| `rabbitmqctl shutdown` | Dừng **node và Erlang runtime** | Shutdown chủ động trên host/container theo quy trình |
| `systemctl stop rabbitmq-server` | Dừng dịch vụ theo systemd; tiến trình RabbitMQ tắt | Khi service do systemd quản lý |
| `rabbitmq-queues rebalance all` | Cân đối **queue/stream leaders** sau thay đổi topology | Sau maintenance/upgrade khi cần và đã đánh giá tác động |

Các lệnh quản trị có thể tùy theo RabbitMQ phiên bản. Dùng `rabbitmqctl help <command>`, `rabbitmq-upgrade help` hoặc man pages của **phiên bản đang chạy** khi chuẩn bị change ticket.

### 4.1. Vì sao `suspend_listeners` chưa phải drain?

```bash
# LAB: ngừng nhận client connections mới tại node B.
rabbitmqctl -n rabbit@rmq-b suspend_listeners

# Nếu hủy bước suspend trước drain:
rabbitmqctl -n rabbit@rmq-b resume_listeners
```

RabbitMQ không ngắt các TCP connections **đã tồn tại** khi chỉ suspend listeners. Producer vẫn có thể gửi tới B trên connection cũ. Đây là bước hữu ích nếu muốn kết hợp LB endpoint rotation và cho client tự reconnect theo lifecycle của ứng dụng; nhưng **không** chứng minh node rảnh client traffic hoặc đã chuyển leader.

### 4.2. Tại sao không dùng `stop_app` thay cho `drain`?

`stop_app` dừng RabbitMQ application trên node, có thể cắt traffic và khiến leadership thay đổi **mà chưa qua bước chuyển trách nhiệm của maintenance mode**. Nó không phải công cụ “drain” cho planned rolling maintenance. `reset` còn mang semantics phá hủy dữ liệu/metadata cục bộ; không dùng trừ khi đang thực hiện một playbook phục hồi được phê duyệt riêng.

### 4.3. Drain không tương đương xóa member

Maintenance mode **không xóa node khỏi cluster**, không tự xóa queue replicas, không “migrate” mọi classic queue sang node khác và không rebalance toàn bộ queue members. Nó giúp một node tạm ngừng phục vụ clients và chuyển những trách nhiệm mà RabbitMQ có thể chuyển an toàn.

`rabbitmqctl forget_cluster_node` là thao tác **quản lý thành viên cluster**, không phải lệnh bảo trì ngắn hạn. Không dùng để “làm gọn cluster” sau khi chỉ dừng một node bảo trì.

## 5. Bảo đảm tính sẵn sàng phụ thuộc queue type

| Loại | Khi node B bị dừng | Điều kiện cần |
| --- | --- | --- |
| **Classic queue (RabbitMQ 4.x)** | Classic queue gắn với một node, **không** tự có replica HA; nếu node sở hữu không sẵn sàng thì queue đó có thể unavailable | Phân loại queue và cân nhắc migrate sang quorum/stream theo use case; không hứa zero downtime |
| **Quorum queue** | Có thể chuyển leader, tiếp tục phục vụ nếu còn đa số member online | Kiểm tra mọi quorum queue có quorum N-1, followers sync và đủ disk/network |
| **Stream** | Có leader/replicas và offset/retention semantics riêng; tạm mất node có thể gây election/reconnect/lag | Kiểm tra stream status/replica quorum và client stream recovery |
| **Single-node broker** | Dừng node = dịch vụ ngừng; `drain` không tạo HA từ không | Thông báo downtime, dừng producers/consumers có kế hoạch, backup |
| **Một queue 3 replicas nhưng mất sẵn một follower** | Có thể mất quorum nếu dừng thêm member quan trọng | Chặn bằng quorum-critical check, không chỉ đếm node |

Với classic queue trên một node, RabbitMQ 4.x **không có classic mirrored queues** kiểu cũ. Không hứa “cụm ba node sẽ giữ mọi classic queue sẵn sàng khi một node dừng”. Bảo trì ít tác động đòi topology/queue type phù hợp từ trước.

### 5.1. Quorum check là điều kiện cần, không phải điều kiện đủ

`check_if_node_is_quorum_critical` trả success nghĩa việc mất node không làm các thành phần được kiểm tra mất majority **tại thời điểm check**. Nó không bảo đảm:

- Đủ CPU/disk/network trên nodes còn lại.
- Consumer/publisher kết nối lại thành công.
- Không có leader election ngắn gây timeout.
- Không có message duplicate/retry ở tầng ứng dụng.
- Không có node khác chết giữa lúc check và shutdown.
- Mọi classic queue sẵn sàng.

Bởi vậy phải kết hợp health check với business-level smoke tests và monitoring khi thao tác.

## 6. Mẫu runbook thủ công cho cụm 3 node

Giả định: ba node **lab**, quorum queue ba replicas, AMQP clients biết ít nhất hai endpoint hoặc dùng LB đủ thông minh, change đã được duyệt. Chọn target B.

**Pha 0 — Chuẩn bị và xác nhận GO:**

1. Lưu baseline metrics của ít nhất 15–30 phút trước change: publish confirmed/s, consumer ACK/s, Ready/Unacked, redelivery/s, p95/p99, quorum leaders, alarms và client connections.
2. Xác nhận backup/runbook recovery, phiên bản và disk/memory headroom.
3. Xác nhận A/C đủ công suất trong chế độ N-1 và không có planned maintenance đồng thời.
4. Trên B, chạy quorum-critical và initial-sync checks, kiểm tra exit code.
5. Xác nhận ứng dụng đã có reconnect/retry/idempotency; thông báo window và người trực rollback.

```bash
# READ ONLY — chạy với danh tính CLI có quyền, từ môi trường được phép.
rabbitmqctl -n rabbit@rmq-b cluster_status
rabbitmq-diagnostics -n rabbit@rmq-b check_if_node_is_quorum_critical
rabbitmq-diagnostics -n rabbit@rmq-b \
  check_if_new_quorum_queue_replicas_have_finished_initial_sync

# Nếu các checks FAIL: DỪNG, KHÔNG drain/shutdown.
```

**Pha 1 — Đưa node B vào maintenance:**

```bash
# Có tác động kết nối: LAB ONLY, sau phê duyệt change.
rabbitmq-upgrade -n rabbit@rmq-b drain

# Kiểm tra B đã maintenance, cluster vẫn có quorum:
rabbitmqctl -n rabbit@rmq-b status
rabbitmqctl -n rabbit@rmq-a cluster_status
rabbitmq-diagnostics -n rabbit@rmq-a check_running
```

Sau drain, kỳ vọng:

- B ngừng nhận client connections mới và các connections cũ trên B bị đóng.
- Các ứng dụng nối lại A/C; nếu không, **không** vội shutdown mà phải đánh giá rollback.
- Quorum leaders trên B được chuyển đi khi an toàn và khả thi.
- B vẫn có thể đang chạy Erlang/RabbitMQ nhưng ở trạng thái maintenance.
- Queue Ready/Unacked, publisher confirms và consumer success có thể dao động ngắn; cần theo dõi budget SLO.

**Pha 2 — Quyết định GO/ABORT sau drain:**

Không shutdown nếu một trong các điều kiện xảy ra:

- Quorum queue/stream mất majority hoặc xuất hiện partition.
- Publisher không reconnect được, pending confirms và timeouts tăng vượt budget.
- Consumer không phục hồi/không ACK được, business success giảm nghiêm trọng.
- Nodes A/C xuất hiện memory/disk alarms, CPU/IOPS saturation.
- Các classic queues quan trọng không có khả năng phục hồi theo thiết kế.

Nếu hủy maintenance trước khi dừng node B:

```bash
# Chỉ dùng khi B còn đang chạy ở maintenance mode.
rabbitmq-upgrade -n rabbit@rmq-b revive
rabbitmqctl -n rabbit@rmq-b status
```

**Revive không khôi phục các TCP connections đã bị đóng.** Ứng dụng vẫn phải reconnect. Nếu có kết nối đang fail hoặc message in-flight, cần đối soát business event IDs; không tự coi rollback tương đương trạng thái trước drain.

**Pha 3 — Shutdown/restart node B:**

Trên hệ thống chạy RabbitMQ dưới systemd:

```bash
# Trên CHÍNH host B, sau GO gate và với quyền hệ thống phù hợp.
sudo systemctl stop rabbitmq-server
# Thực hiện thao tác bảo trì đã duyệt: cert, OS patches, config...
sudo systemctl start rabbitmq-server
```

Nếu dùng CLI thay service manager, `rabbitmqctl shutdown` có thể dừng node/runtime từ chính host/container tương ứng. **Không vừa dừng bằng systemd vừa thử reset node**, và không chạy `rabbitmqctl stop_app` rồi quên khởi động lại runtime.

**Pha 4 — Node B trở lại và verify:**

```bash
# Câu lệnh chỉ đọc, chạy từ node/CLI được phép:
rabbitmqctl -n rabbit@rmq-b status
rabbitmqctl -n rabbit@rmq-a cluster_status
rabbitmq-diagnostics -n rabbit@rmq-b check_running
rabbitmq-diagnostics -n rabbit@rmq-b check_local_alarms
rabbitmq-diagnostics -n rabbit@rmq-b \
  check_if_new_quorum_queue_replicas_have_finished_initial_sync
```

Chờ B join cluster, replicas bắt kịp log và business metrics trở về baseline. **Node restart tự thoát maintenance mode**; không cần chạy `revive` sau khi restart thành công. Chỉ đưa B vào lại LB/endpoints khi health/smoke tests đạt.

**Pha 5 — Kết thúc change:**

- Kiểm tra tất cả quorum/stream replicas theo danh sách queue thực tế, không chỉ `cluster_status`.
- Gửi message test với publisher confirms và consumer ACK tới các đường routing quan trọng.
- Đối chiếu ready/unacked, duplicates, DLQ, publish/ACK rates, processing p99 và business success.
- Nếu leaders phân bố lệch, đánh giá `rabbitmq-queues rebalance all` trong cửa sổ phù hợp; lệnh **không** thay đổi membership và có thể gây chuyển leader/tăng latency tạm thời.
- Chốt report: trước/sau, thời gian kết nối lại, SLA impact, incident liên quan, thay đổi config và công việc follow-up.

**Lặp trên A/C chỉ sau khi B phục hồi hoàn toàn**, không “song song ba node để nhanh hơn”.

## 7. Drain listener, load balancer và thay đổi phân phối client connections

Một cụm RabbitMQ thường có hai lựa chọn kết nối:

1. **Danh sách host ở client:** `rmq-a:5672,rmq-b:5672,rmq-c:5672`, client chọn/đổi node khi mở connection.
2. **TCP Load Balancer:** Client nối một DNS/VIP, proxy chọn node backend còn sẵn sàng.

Hai cách đều cần kiểm thử tình huống **server chủ động đóng connection**, vì client library thường không di chuyển một TCP connection đang mở sang broker khác mà phải **thiết lập connection mới**.

### 7.1. Tại sao cần “drain endpoint” ở cả LB và broker?

Giả sử LB vẫn chọn B trong lúc Operator vừa đưa B vào maintenance, client có thể tạo vòng:

```text
Client -> LB -> B (listener suspended)
      -> TCP connect fails
      -> retry -> LB -> B
      -> connect fails ...
```

Do đó ở môi trường có LB:

1. Xác minh LB health checks/target draining đúng với listener và AMQP protocol, không chỉ HTTP management UI.
2. Đánh dấu B **không nhận kết nối mới** trong LB theo quy trình vận hành LB. Nếu có active TCP connections, xác định semantics draining/timeout của proxy.
3. Xác minh client vẫn mở được connection tới A/C và dùng vhost/credentials hợp lệ.
4. Tiến hành `rabbitmq-upgrade drain` tại B, sau khi đã qua quorum/capacity gate.
5. Kiểm tra không còn client connection hoạt động trên B và không có retry storm.

**Không lẫn hai trạng thái:** LB removed khỏi rotation không có nghĩa connections đã có trên B bị ngắt; `rabbitmqctl suspend_listeners` cũng không ngắt connections cũ. Chỉ `rabbitmq-upgrade drain` sẽ chủ động đóng client connections theo maintenance semantics.

### 7.2. TCP LB phải hiểu cách khôi phục

- Health check có thể coi backend “alive” dù RabbitMQ application chưa sẵn sàng xử lý AMQP queue.
- LB cần tránh tiếp tục phân phối tới listener đã suspend.
- TCP idle timeout phải phù hợp AMQP heartbeats và độ dài công việc.
- Khi B quay lại, không ép tất cả clients chuyển về B cùng lúc: nếu không có kết nối mới, distribution có thể vẫn lệch.
- Không dùng DNS TTL làm bảo đảm chuyển ngay các TCP connections đang mở; DNS chỉ có tác dụng cho lần resolve/kết nối mới.

### 7.3. Đo connections thực tế

```bash
# READ ONLY, chỉ minh họa trên cluster test.
rabbitmqctl -n rabbit@rmq-a list_connections \
  name peer_host peer_port state user vhost

rabbitmqctl -n rabbit@rmq-b list_connections \
  name peer_host peer_port state user vhost

rabbitmqctl -n rabbit@rmq-c list_connections \
  name peer_host peer_port state user vhost
```

Theo dõi **rate mở/đóng connections**, số reconnect attempts của ứng dụng, timeouts, publisher pending confirms và consumer count; không chỉ số connections hiện tại. Khi dùng management HTTP API `/api/connections`, bảo vệ endpoint bằng network ACL/TLS vì tên user, vhost, peer addresses có thể là dữ liệu nhạy cảm.

## 8. In-flight messages và trạng thái mơ hồ khi connection đóng

Maintenance mode là một **sự cố kết nối có chủ ý** ở góc nhìn AMQP client. Những tác động thường gặp:

| Đối tượng | Khi mất connection | Ứng dụng phải làm |
| --- | --- | --- |
| Publish chưa có publisher confirm | Không rõ broker đã lưu/route hay chưa | Retry với **cùng business event ID**, bounded outbox; chấp nhận duplicate ở AMQP |
| Publish đã được confirm ACK | Broker đã nhận trách nhiệm theo queue type/persistence | Không publish lại chỉ vì connection sau đó đóng; đối soát business kết quả |
| Publish `mandatory` bị return | Không route được tới queue | Xử lý returned, sửa binding/key; không coi confirm ACK là routed |
| Consumer delivery chưa ACK | Broker requeue khi channel/connection mất | Consumer khác có thể nhận lại; xử lý idempotent |
| Consumer đã commit DB nhưng ACK chưa tới broker | Message có thể redeliver | Inbox/unique constraint để tránh tác dụng phụ hai lần |
| Consumer ACK đã được broker xử lý | Delivery được xác nhận | Theo dõi business metrics và database commit |
| Auto-delete/exclusive queue | Có thể bị xóa sau khi connection/consumer biến mất | Không dùng queue tạm cho dữ liệu cần survive restart |
| Channel delivery tag | Tag gắn với channel cũ không còn hợp lệ | Không ACK tag cũ trên channel mới |
| Quorum leader bị chuyển | Có thể tạm pause deliveries/confirms | Reconnect, retry hợp lý, đo p99 và idempotency |

**Thứ tự đúng** ở consumer: commit business transaction/idempotent record → ACK. Nếu ứng dụng ACK trước commit, sau crash broker có thể đã xóa delivery nhưng nghiệp vụ chưa ghi DB. Nếu commit trước ACK, có thể xử lý **trùng lượt giao**, nên thiết kế event ID/inbox.

### 8.1. Timeline cho publisher confirm mơ hồ

```mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ node B
    participant Q as Quorum queue
    P->>B: basic.publish(eventId=evt-42)
    B->>Q: Route and replicate
    Q-->>B: Quorum accepted
    Note over B,P: Drain B đóng TCP connection
    B--xP: Confirm ACK có thể không tới client
    Note over P: Trạng thái publish chưa được xác nhận phía app
    P->>B: Reconnect via node A/C
    P->>Q: Retry eventId=evt-42
    Note over Q: Có thể có hai message cùng eventId
```

Sơ đồ minh họa *một failure mode*, không khẳng định mọi lần drain đều gây mất confirm. Một publish có thể đã an toàn trong quorum nhưng client vẫn không nhận ACK do connection đóng đúng thời điểm.

**Giải pháp:** Transactional outbox giữ event ID ổn định, publisher callback ghi nhận confirm, resend các event không chắc chắn với backoff và bounded outstanding, consumer dedup bằng `eventId` trong transaction.

### 8.2. Timeline consumer ACK sau DB commit

```mermaid
sequenceDiagram
    participant C as Consumer 1
    participant DB as Business DB
    participant B as RabbitMQ
    participant C2 as Consumer 2
    B->>C: deliver(evt-42, tag=12)
    C->>DB: Process and COMMIT(evt-42)
    DB-->>C: Commit success
    Note over C,B: Drain node/connection loss
    C--xB: basic.ack(tag=12) lost
    B->>C2: redeliver(evt-42)
    C2->>DB: INSERT inbox(eventId=evt-42)
    DB-->>C2: already exists: skip side effect
    C2->>B: ACK new tag on new channel
```

**Không dùng delivery tag cũ trên channel mới.** RabbitMQ delivery tags là *channel-scoped*. ACK tag của channel đã chết trên một channel mới có thể gây lỗi `PRECONDITION_FAILED - unknown delivery tag`.

## 9. Ứng dụng Spring AMQP: cấu hình để chịu bảo trì

Với **Spring Boot 3.5 + Spring AMQP/RabbitMQ AMQP 0-9-1**, ứng dụng nên sử dụng `CachingConnectionFactory` của Spring, danh sách nhiều broker endpoints, listener containers có recovery và publisher confirms.

### 9.1. Ví dụ `application.yml`

```yaml
spring:
  rabbitmq:
    addresses: "rmq-a.internal.example:5672,rmq-b.internal.example:5672,rmq-c.internal.example:5672"
    virtual-host: orders
    username: orders-app
    password: PLACEHOLDER_USE_SECRET_MANAGER
    requested-heartbeat: 20s
    connection-timeout: 5s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
      retry:
        enabled: false
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 20
        concurrency: 2
        max-concurrency: 4
        default-requeue-rejected: false
```

**Giải thích:**

- `addresses`: danh sách nodes cho **lần tạo connection mới**; không có nghĩa ứng dụng mở connection tới mọi node hoặc tự di chuyển connection cũ không gián đoạn.
- `requested-heartbeat`: cơ chế phát hiện peer chết; timeout 20 giây là **giá trị minh họa cần đo** theo network/GC, không phải tất cả môi trường phải dùng 20s.
- `publisher-confirm-type: correlated`: producer có thể theo dõi kết quả publish bất đồng bộ qua `CorrelationData`.
- `mandatory: true` và `publisher-returns: true`: giúp phát hiện publish không route được, dù đã có confirm ACK.
- `template.retry.enabled: false` trong ví dụ nhằm tránh **retry tự động không gắn với idempotent outbox**. Khi bật retry production phải kiểm soát duplicate và bounded attempts.
- `acknowledge-mode: auto` là **container tự gửi consumer ACK khi listener trả về thành công**, không phải `autoAck=true` ở giao thức.
- `prefetch=20`, `concurrency=2` chỉ là baseline lab; điều chỉnh sau khi đo DB/API capacity.
- `default-requeue-rejected: false` có thể làm exception khiến message bị reject không requeue và **drop nếu không có DLX**. Chỉ dùng với DLX/retry/DLQ được cấu hình đúng hoặc khi business chấp nhận drop.
- `PLACEHOLDER_USE_SECRET_MANAGER` không phải mật khẩu thật; production phải inject qua Secret/Vault với TLS.

**Không bật song song hai cơ chế recovery:** Spring AMQP tự quản lý connection/channel/listener recovery và thường vô hiệu hóa auto-recovery của RabbitMQ Java client bên dưới để tránh xung đột. Đừng tự gọi `com.rabbitmq.client.ConnectionFactory#setAutomaticRecoveryEnabled(true)` lên factory được Spring quản lý mà chưa hiểu hệ quả.

### 9.2. Spring có thể chọn node khác sau reconnect

Khi dùng `addresses` và `CachingConnectionFactory`, Spring tạo connection mới tới một node trong danh sách. Mặc định các bản Spring AMQP mới có khả năng chọn address ngẫu nhiên (cần xác minh theo version/cấu hình `AddressShuffleMode`). Điều kiện then chốt:

1. DNS/TCP từ Pod tới **ít nhất một node còn sống** hoạt động.
2. Credential có quyền trên cùng vhost ở cluster.
3. Listener container có thể mở lại channel, đăng ký consumer và khôi phục prefetch.
4. RabbitMQ queue/leader còn available; cluster quorum không bị mất.
5. Producer logic xử lý confirmed/unconfirmed publishes đúng.
6. Consumer business transaction idempotent khi nhận lại message.

**Không dựa vào TCP keepalive mặc định của OS** để phát hiện lỗi nhanh trong mọi trường hợp. RabbitMQ heartbeats hỗ trợ phát hiện connection chết, nhưng giá trị quá thấp có thể gây false positive trong ngắn hạn khi network congested hoặc GC pause.

## 10. Ví dụ Spring AMQP publisher confirms và outbox khi drain

Bài toán: producer gọi RabbitTemplate để gửi `orders.created`. Khi maintenance mode cắt connection giữa lúc publish và confirm, transaction nghiệp vụ không được quên event.

### 10.1. Một publisher demo có CorrelationData

```java
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrdersPublisher {
    private final RabbitTemplate template;
    private final OutboxService outbox;

    public OrdersPublisher(RabbitTemplate template, OutboxService outbox) {
        this.template = template;
        this.outbox = outbox;
    }

    public void attemptPublish(OutboxEvent event) {
        // Event ID được tạo/commit trước đó, không đổi qua mỗi lần retry.
        CorrelationData data = new CorrelationData(event.id());
        try {
            data.getFuture().whenComplete((confirm, error) -> {
                if (error != null || confirm == null || !confirm.isAck()) {
                    outbox.markRetryable(event.id(), "confirm-not-ack");
                    return;
                }
                if (data.getReturned() != null) {
                    outbox.markRetryable(event.id(), "unroutable");
                    return;
                }
                outbox.markConfirmed(event.id());
            });

            template.convertAndSend(
                "orders.events",
                "orders.created",
                event.payload(),
                message -> {
                    message.getMessageProperties()
                           .setMessageId(event.id());
                    return message;
                },
                data);
        } catch (RuntimeException publishFailure) {
            outbox.markRetryable(event.id(), "send-exception");
        }
    }
}
```

`OutboxEvent` và `OutboxService` là **interfaces/records do ứng dụng tự cài đặt**, không phải API dựng sẵn của Spring. `markConfirmed` phải commit transaction idempotent; `markRetryable` cần tránh ghi đè trạng thái confirmed bởi callback đến muộn. Một worker riêng đọc outbox pending và retry với backoff, giới hạn số outstanding, thời gian timeout và khóa chống worker song song.

**Không coi đây là “production-ready outbox”**: ví dụ chưa triển khai transaction DB, distributed lock/lease, timeout cho futures, dead-letter của outbox, policy khi publisher returns, app shutdown hay nguồn events. Nó chỉ minh họa cách giữ **event ID ổn định** khi node bị drain.

### 10.2. Bảng trạng thái outbox đề xuất

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| `PENDING` | Event đã commit trong outbox, chưa chắc đã publish | Gửi khi có broker |
| `IN_FLIGHT` | Đã thử publish, đang chờ confirm | Bounded timeout; không giữ vĩnh viễn |
| `CONFIRMED` | Confirm ACK đã tới, không có return | Không tự resend |
| `RETRYABLE` | NACK, return, exception hoặc quá hạn không rõ kết quả | Retry có backoff **cùng eventId** |
| `FAILED_REVIEW` | Retry vượt chính sách | Điều tra/manual workflow, không xóa event im lặng |

Nếu confirm timeout, **trạng thái có thể mơ hồ**: gửi lại có thể tạo duplicate message. At-least-once delivery cộng với consumer idempotency giúp giữ đúng business effect.

### 10.3. Publisher returns không giống NACK

Với `mandatory=true`, nếu exchange không route message tới queue nào, broker có thể gửi `basic.return` rồi vẫn ACK publisher confirm. Vì vậy callback phải kiểm tra cả confirm và returned state; không đánh dấu successful routed khi chỉ thấy confirm ACK.

## 11. Spring listener và idempotency trong lúc node được bảo trì

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersConsumer {
    private final OrderProcessingService service;

    public OrdersConsumer(OrderProcessingService service) {
        this.service = service;
    }

    @RabbitListener(queues = "orders.work")
    public void consume(String payload) {
        // 1. Parse eventId, validate schema.
        // 2. Trong cùng DB transaction:
        //    - INSERT vào inbox với unique(eventId)
        //    - Nếu đã tồn tại, skip business side effects
        //    - Nếu mới, apply nghiệp vụ và COMMIT.
        service.processAndCommitIdempotently(payload);

        // 3. Spring AcknowledgeMode.AUTO sẽ ACK khi listener trả thành công.
        //    Nên chỉ return sau khi business commit đã hoàn tất.
    }
}
```

`OrderProcessingService` là service nghiệp vụ ứng dụng tự định nghĩa. Khi node B bị drain sau khi DB commit nhưng trước khi broker nhận ACK, consumer khác có thể nhận lại event. Inbox unique constraint giúp skip tác dụng phụ trùng, rồi ACK delivery mới.

**Nếu listener exception:**

- `AcknowledgeMode.AUTO` sẽ gửi negative acknowledgement/reject theo cấu hình container, retry interceptor và exception type.
- Không cấu hình `requeue=true` vô hạn cho poison message. Thiết kế backoff, retry hữu hạn và DLX/DLQ phù hợp.
- Với quorum queues, giới hạn delivery attempts và `basic.nack` vs `basic.reject` có semantics thay đổi ở RabbitMQ 4.3; kiểm tra release thực khi dựa vào delivery limit.
- Không “giải quyết sự cố” bằng bật no-ack để tăng throughput: nếu consumer crash, broker không còn tracking delivery chưa hoàn tất.

### 11.1. Khôi phục khác bảo toàn chính xác một lượt giao

Trong thời gian bảo trì, listener container có thể log lỗi connection, được khởi động consumer mới và xử lý **cùng event ID** nhiều lần. Điều này **không tự chứng minh message bị nhân bản sai** nếu không có idempotency.

Trách nhiệm:

- **Broker:** phục vụ persisted messages, requeue unacked khi connection mất, chuyển quorum leader khi có đa số.
- **Client:** reconnect, mở lại channel, consume/retry, xử lý pending confirms.
- **Ứng dụng:** transaction/idempotent business effects, retries có giới hạn và quan sát lỗi.
- **Vận hành:** kiểm tra workload trên nodes còn lại, quorum health và bảo trì từng node.

## 12. Client RabbitMQ Java thuần: khác Spring-managed recovery

Nếu ứng dụng dùng **RabbitMQ Java client trực tiếp** (không qua Spring AMQP), Java client hỗ trợ automatic connection/topology recovery khi được cấu hình phù hợp.

```java
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.List;
import com.rabbitmq.client.Address;

public final class RabbitClientBootstrap {
    public static Connection connect() throws Exception {
        ConnectionFactory cf = new ConnectionFactory();
        cf.setUsername("orders-app");
        cf.setPassword(System.getenv("RABBITMQ_PASSWORD"));
        cf.setVirtualHost("orders");
        cf.setRequestedHeartbeat(20);
        cf.setConnectionTimeout(5000);

        // Chỉ dành cho Java client thuần, không phối trộn Spring recovery.
        cf.setAutomaticRecoveryEnabled(true);
        cf.setTopologyRecoveryEnabled(true);

        return cf.newConnection(List.of(
            new Address("rmq-a.internal.example", 5672),
            new Address("rmq-b.internal.example", 5672),
            new Address("rmq-c.internal.example", 5672)
        ));
    }
}
```

Ví dụ này kết nối AMQP thường để minh họa host list; **production cần TLS** và không để mật khẩu lộ trong environment/log. `List.of(...)` yêu cầu Java 9+, ở module Java/Spring Boot hiện đại dùng Java 17+ là phù hợp.

**Cẩn trọng:** Automatic recovery chủ yếu khôi phục kết nối/channel/topology/consumer. Nó **không replay tất cả publishes chưa confirm một cách tự động an toàn**, không tái tạo business transactions và không cho phép ACK delivery tags của channel cũ. Ứng dụng vẫn cần tracking confirms, outbox, dedup và xử lý shutdown.

### 12.1. Đừng để hai hệ thống tự quản lý một ConnectionFactory

| Ứng dụng | Ai quản lý recovery? |
| --- | --- |
| Spring AMQP `CachingConnectionFactory`, `RabbitTemplate`, `@RabbitListener` | **Spring AMQP** connection and listener infrastructure |
| Java client `com.rabbitmq.client.ConnectionFactory` trực tiếp | Java client automatic recovery nếu bật và dùng API phù hợp |
| Một bean ConnectionFactory bị can thiệp vừa Java recovery vừa Spring recovery | Dễ xảy ra conflicting lifecycle, channel re-declaration và consumer duplicate; tránh |

Khi lựa chọn client architecture, theo dõi **connection recovery time** và post-recovery message flow trong test; không đánh giá chỉ bằng việc TCP reconnect thành công.

## 13. Bảo trì trên Kubernetes với RabbitMQ Cluster Operator

Khi RabbitMQ chạy qua **RabbitMQ Cluster Kubernetes Operator**, nhiều hành vi dừng và rolling update đã được đóng gói trong StatefulSet, lifecycle hooks, PVC, readiness checks và controller. Không nên sao chép nguyên xi runbook `systemctl` vào Pod rồi dừng container bằng các lệnh tùy ý.

### 13.1. Kubernetes không chỉ “dừng process”

```mermaid
flowchart TD
    PR["Review RabbitmqCluster change"] --> OP["Cluster Operator reconcile StatefulSet"]
    OP --> K8s["Kubernetes rolling update một Pod"]
    K8s --> PRE["preStop: chờ online quorum + one"]
    PRE --> TERM["Pod shutdown trong grace period"]
    TERM --> NEW["Pod trở lại với PVC và identity"]
    NEW --> SYNC["Raft/stream replicas bắt kịp"]
    SYNC --> GATE{"Quorum/health + traffic đạt?"}
    GATE -->|"Có"| NEXT["Tiếp tục Pod sau"]
    GATE -->|"Không"| PAUSE["Dừng rollout, điều tra/rollback"]
```

Theo tài liệu RabbitMQ Cluster Operator, lifecycle `preStop` sử dụng `rabbitmq-upgrade await_online_quorum_plus_one` nhằm đợi khi đủ quorum để có thể ngừng node mục tiêu. **Điều đó không đồng nghĩa Kubernetes preStop đã tự gọi `rabbitmq-upgrade drain` theo mọi phiên bản.** Cần xác minh hook thật trong StatefulSet/release đang vận hành trước khi dựa vào maintenance mode.

Trong ví dụ rolling upgrade, Kubernetes StatefulSet xử lý Pod lần lượt. Nhưng **một Pod mỗi lần** chỉ an toàn khi mọi quorum queue/stream còn majority và cluster đủ degraded capacity. StatefulSet ready replica count cũng chưa thể thay thế business SLO.

### 13.2. Termination grace period là budget cho an toàn

RabbitMQ Cluster Operator có `spec.terminationGracePeriodSeconds`. Tài liệu Operator mô tả mặc định dài (`604800` giây ở các release được tài liệu hóa) để lifecycle hook có đủ thời gian đợi quorum an toàn; đây không phải gợi ý để luôn dành một tuần downtime, mà tránh force kill khi quorum chưa hồi phục.

Ví dụ **đoạn manifest minh họa**, không áp dụng đè lên `RabbitmqCluster` production:

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: RabbitmqCluster
metadata:
  name: rabbit-lab
  namespace: messaging-lab
spec:
  replicas: 3
  terminationGracePeriodSeconds: 604800
  # Production còn có image, persistence, resources, affinity, TLS...
```

**Không tùy tiện đặt 30–60 giây** chỉ để rolling update “nhanh”. Nếu preStop đang chờ quorum phục hồi, hết grace period có thể khiến Pod bị kill không an toàn. Ngược lại, Pod nằm `Terminating` lâu có thể là tín hiệu **có blocker thật**, không phải bug cần xóa finalizer/force-delete.

### 13.3. Lệnh kiểm tra khi có Cluster Operator

```bash
# Read-only: theo namespace thực của RabbitmqCluster.
kubectl -n messaging-lab get rabbitmqcluster rabbit-lab -o yaml
kubectl -n messaging-lab get pods -o wide
kubectl -n messaging-lab get statefulsets
kubectl -n messaging-lab get poddisruptionbudgets
kubectl -n messaging-lab describe pod rabbit-lab-server-1
```

`rabbit-lab-server-1` chỉ là **tên Pod ví dụ**; tên thật phụ thuộc release. Dùng `kubectl get pods` lấy tên trước. Quan sát conditions, events, container lifecycle và labels/PDB; không tin Pod `Running` khi RabbitMQ application/quorum chưa sẵn sàng.

**PDB/eviction:** Kiểm tra PodDisruptionBudget và cách workload được evict trong planned node maintenance. PDB có thể chặn voluntary eviction nếu số Pod khả dụng không đủ, nhưng **không ngăn được mọi kiểu force delete, kernel crash hay hỏng host**. Không `kubectl drain --disable-eviction` hoặc `kubectl delete pod --force --grace-period=0` để đi đường tắt qua quorum safety.

### 13.4. Bảo trì node Kubernetes/host bên dưới

Nếu cần sửa **Kubernetes worker node** (không phải RabbitMQ process):

1. Liệt kê tất cả RabbitMQ Pods trên K8s worker node và các ứng dụng khác cùng cư trú.
2. Kiểm tra node affinity/anti-affinity, zone placement, PVC detach/attach, storage topology và PDB.
3. Kiểm tra các queue members trên cùng worker; dừng một Kubernetes worker có thể ảnh hưởng **nhiều RabbitMQ Pods** nếu placement không phù hợp.
4. Phối hợp với Cluster Operator, thực hiện eviction có kiểm soát, không force kill.
5. Chờ RabbitMQ Pod tái lập trên node hợp lệ với PVC và identity giữ nguyên, quorum followers bắt kịp.
6. Chỉ tiếp tục worker node tiếp theo khi cluster health và business SLO đã đạt.

**Không xóa PVC/data directory** trong một lần restart/rolling update. Với RabbitMQ, node identity, Erlang cookie, persisted metadata và quorum logs liên quan trực tiếp tới khả năng rejoin; thay storage cần kế hoạch riêng, không coi Pod restart là queue migration.

### 13.5. Cách xử lý nếu Pod kẹt ở Terminating

| Dấu hiệu | Hướng điều tra |
| --- | --- |
| preStop đang chờ lâu | `await_online_quorum_plus_one` bị block do chưa đủ quorum; tìm replica/node mất |
| Readiness fail sau restart | RabbitMQ app/plugin/TLS/network/config/secret hoặc disk/metadata sync |
| Pod Pending | PVC/affinity/scheduler/zone capacity |
| Container CrashLoopBackOff | RabbitMQ config/erlang cookie/volume/quorum logs, xem logs |
| PDB disallow eviction | Không đủ Pod available, phải phục hồi/điều chỉnh kế hoạch |
| Cluster nodes đầy đủ nhưng queue unavailable | Kiểm tra queue-specific quorum/leader, không chỉ `kubectl get pod` |
| Service endpoint vẫn tới Pod đang dừng | Readiness/EndpointSlice/LB caching và reconnect path |

Không dùng `force delete` làm bước đầu tiên. Nếu operator phải can thiệp khẩn cấp ngoài quy trình, cần runbook break-glass riêng và đánh giá tác động dữ liệu.

## 14. Shutdown rồi restart khác với loại node khỏi cluster

Một node bảo trì có thể cần:

1. **Restart ngắn:** thay cert hoặc cấu hình, dừng và chạy lại **cùng node**, cùng data directory, cùng identity.
2. **Upgrade:** thay RabbitMQ/Erlang/OCI image theo **supported upgrade path**, kiểm tra feature flags, backup và release notes.
3. **Thay host/volume:** di chuyển node với cùng hoặc identity mới, ảnh hưởng cluster membership và data; kế hoạch storage riêng.
4. **Decommission vĩnh viễn:** loại node khỏi cluster, chuyển queue replica memberships/stream members, resize cluster và xóa tài nguyên theo runbook riêng.

**`rabbitmq-upgrade drain` dành cho node bảo trì tạm thời**, không phải thủ tục xóa node vĩnh viễn. Đừng gọi `forget_cluster_node` trong một maintenance window ngắn nếu node sẽ quay lại.

### 14.1. Không nhầm shutdown với stop_app

| Trạng thái | Erlang runtime | RabbitMQ application | Có thể phục vụ AMQP? |
| --- | --- | --- | --- |
| Node bình thường | Chạy | Chạy | Có, nếu listener/health ổn |
| Sau `suspend_listeners` | Chạy | Chạy | Connections cũ vẫn phục vụ; không nhận mới |
| Sau `drain` | Chạy | Chạy trong maintenance | Không phục vụ client traffic bình thường |
| Sau `stop_app` | Chạy | Dừng | Không |
| Sau `rabbitmqctl shutdown` | Dừng | Dừng | Không |
| Sau systemd `stop` | Dừng | Dừng | Không |

**Điểm an toàn:** Không chạy `rabbitmqctl reset` chỉ để khởi động lại app. `reset` là thao tác đặc biệt có thể xóa state/metadata cục bộ và không thuộc quy trình bảo trì có kế hoạch.

### 14.2. Tránh rollback RabbitMQ binary không được hỗ trợ

RabbitMQ không hỗ trợ **downgrade trực tiếp** data directory theo cách nâng cấp bình thường. Nếu thay phiên bản mà gặp lỗi, không đơn giản chạy binary cũ trên node đã nâng cấp. Phương án rollback có thể cần restore/snapshot theo kế hoạch tương thích hoặc chuyển sang blue-green cluster; phải tham khảo release notes/upgrade strategy đúng phiên bản.

Đối với chỉ **restart cùng version**, rollback có thể là khôi phục cert/config tương thích và restart lại, nhưng vẫn cần verify quorum và message data. Đối với **upgrade**, kế hoạch rollback phức tạp hơn và phải được chuẩn bị trước.

## 15. Monitoring trong suốt maintenance window

Đặt dashboard có thể lọc theo `node`, `vhost`, `queue` và `application`. Phải đo cùng timestamp/cửa sổ trước–trong–sau.

| Chỉ số | Vì sao quan trọng | Điều kiện cảnh báo ví dụ |
| --- | --- | --- |
| Cluster running nodes / partitions | Nhận biết thiếu node/split brain | Node ngoài kế hoạch down hoặc partition |
| Maintenance status node B | Xác minh `drain`/`revive`/restart | Node vẫn maintenance sau window |
| Quorum/stream leaders + online members | Kiểm tra availability của từng queue/stream | Mất majority hoặc replicas không sync |
| Connections theo node | Xác minh clients rời B và kết nối lại A/C | B không giảm, hoặc reconnect storm |
| Publish confirmed/s | Producer tiếp tục đưa event vào broker | Rate thấp hơn baseline/SLO |
| Pending confirms, NACK/return, timeout | Phát hiện publish mơ hồ hoặc routing sai | Pending kéo dài, NACK/returns tăng |
| Consumer count và ACK/s | Consumer registration và tiến triển | Consumers biến mất hoặc ACK/s tụt |
| Ready, Unacked và oldest message age | Backlog/processing congestion | Queue depth/age vượt budget |
| Redelivery/s và dedup/s | Tác động đóng connections/in-flight ACK | Spike kéo dài hoặc app side-effect lỗi |
| End-to-end p95/p99 và business success/s | SLO thực của người dùng | p99 vượt ngưỡng hoặc transactions giảm |
| CPU/memory/disk alarms trên A/C | N-1 capacity headroom | Node khác bị blocked/alarms |
| Quorum sync lag và disk writes | Replica catch-up sau B trở lại | Sync không tiến triển |

**Không alert theo một ngưỡng chung cho mọi queue.** Queue batch có thể có traffic thấp nhiều giờ; queue payment critical có SLO khác analytics. Trong maintenance window, có thể điều chỉnh lịch thông báo nhưng không tắt các cảnh báo về mất quorum, disk full hoặc business loss.

### 15.1. Management UI/API và CLI

```bash
# Quorum/cluster quick read-only checks.
rabbitmqctl -n rabbit@rmq-a cluster_status
rabbitmq-diagnostics -n rabbit@rmq-a check_local_alarms
rabbitmq-diagnostics -n rabbit@rmq-b status

# Xem queue chính và dead-letter queue trong vhost test.
rabbitmqctl -n rabbit@rmq-a list_queues -p orders \
  name type messages_ready messages_unacknowledged consumers

# Nếu có quorum queue cụ thể:
rabbitmq-queues -n rabbit@rmq-a quorum_status -p orders orders.work
```

`rabbitmq-queues quorum_status` nhận queue name và có thể nhận `-p` tùy phiên bản; xác minh help của tool đang chạy. Nếu cần stream, dùng `rabbitmq-streams stream_status` với vhost/name thích hợp.

**HTTP API:** `GET /api/overview`, `GET /api/nodes`, `GET /api/queues/{vhost}/{name}`. Không để URL/credentials Management API trong public monitoring dashboard. Cần phân biệt count và rate: `messages_ready` là gauge, `message_stats.ack_details.rate` là rate ước tính theo khoảng Management statistics.

### 15.2. Prometheus: counter và gauge không đổi semantics khi maintenance

Ví dụ với `rabbitmq_prometheus` detailed endpoint đã bật `queue_delivery_metrics` và `queue_coarse_metrics`:

```promql
sum by (vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_acked_total[5m])
)
```

```promql
sum by (vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_redelivered_total[5m])
)
```

```promql
sum by (vhost, queue) (
  rabbitmq_detailed_queue_messages_ready
)
```

Không `rate(messages_ready[5m])`: `ready` là gauge. Cần kiểm tra labels/scope của metric giữa các nodes; một metric cluster-wide xuất lặp không được `sum` vô điều kiện. Với node B shutdown, `up=0` là điều **có thể dự kiến** trong cửa sổ theo kế hoạch; quan trọng hơn là còn quorum, producer/consumer service hoạt động và không có unexpectedly down node khác.

### 15.3. Không che giấu timeout và duplicate khi tổng hợp SLO

Với maintenance, application metrics cần ghi:

- Số event nghiệp vụ phát sinh, số event đã confirm, số event thành công ở DB.
- Số publish retry vì status không chắc chắn, số event dedup thành công.
- Latency p95/p99 **bao gồm logic xử lý timeout**; nếu chỉ đo completed events, p99 có thể nhìn đẹp giả.
- Thời gian từ B vào maintenance tới khi last consumer reconnect, và tới khi backlog trở về mức trước change.
- Tác động lên downstream DB (tăng connections, query queueing) khi consumer reconnect dồn về A/C.

**Dấu hiệu kết thúc tốt:** metrics business phục hồi và giữ ổn định lâu hơn một vài điểm scrape, không chỉ Pod/Node `Running`.

## 16. Kịch bản lỗi thường gặp và hướng xử lý

| Triệu chứng | Giả thuyết | Hành động hợp lý |
| --- | --- | --- |
| `check_if_node_is_quorum_critical` thất bại | Một quorum/stream không đủ dư thành viên | **Không dừng**, phục hồi follower/node, kiểm tra sync |
| `await_online_quorum_plus_one` chờ lâu | Cluster chưa đủ sức tạm mất node | Không force-kill, điều tra replica/partition |
| `rabbitmq-upgrade drain` xong, clients không reconnect | App chỉ có một hostname hoặc LB vẫn route B | Sửa addresses/LB, thử reconnect, cân nhắc `revive` |
| `drain` xong, ACK business giảm | Consumer recovery lỗi, DB/API quá tải | Kiểm tra listener/DB và prefetch |
| Quorum queue unavailable sau restart | Replica/leader chưa bắt kịp, cluster lỗi/partition | `quorum_status`, logs, disk, membership |
| Publisher confirm timeout tăng | Node transfer, disk/IOPS/network của A/C quá tải hoặc LB fail | Throttle publisher, backpressure/outbox, kiểm tra resource |
| Redelivery spike kéo dài | Unacked bị requeue hoặc poison retry loop | Inbox/dedup, bounded retry, DLQ, exceptions |
| Classic queue không có trên A/C | Queue nằm trên B, không có replica HA | Điều chỉnh SLO, chờ B, kế hoạch migrate queue type |
| B ở trạng thái maintenance sau hủy | Chưa `revive` và chưa restart | Nếu B còn chạy, `rabbitmq-upgrade revive` rồi verify |
| Node B không join cluster sau restart | Erlang cookie/node name/DNS/TLS/data dir, version | Xem logs, compatibility, secrets/PVC; **không reset bừa** |
| CPU/disk A/C chạm alarm khi B drained | N-1 capacity không đủ | Abort, `revive` hoặc giảm tải có kiểm soát |
| `PRECONDITION_FAILED unknown delivery tag` | Code ACK tag của channel cũ sau reconnect | ACK tag của delivery mới trên channel mới, không reuse |
| Kubernetes Pod Terminating kéo dài | preStop chờ quorum safety | Đợi/khôi phục quorum, không force delete |
| LB báo B ready dù listener đã suspend | Health check không phản ánh AMQP ready | Sửa health/target group behavior |
| Sau maintenance có lệch leader placement | Leader elections và reconnect phân phối lại | Xem balance trước, cân nhắc `rabbitmq-queues rebalance all` |

**Ghi chú:** Việc producer tạo retry với cùng event ID có thể làm RabbitMQ nhận hai message thật; đây là lý do consumer idempotent. Không xóa DLQ hoặc purge backlog để “làm báo cáo đẹp” khi chưa đối soát event.

## 17. Abort gates và rollback theo từng giai đoạn

Rollback phải được định nghĩa **trước** khi thay đổi, không phải sau khi sự cố xảy ra.

| Giai đoạn | Khi xuất hiện lỗi | Rollback / xử lý |
| --- | --- | --- |
| Chưa suspend/drain | Quorum critical, memory/disk alarms, capacity thấp | Hoãn change; không đụng node |
| Đã `suspend_listeners` | LB/app đang retry lỗi nhưng connections cũ còn | `resume_listeners` nếu chưa chuyển maintenance |
| Đã `drain`, chưa shutdown | Clients không reconnect, p99/ACK vượt SLO | `rabbitmq-upgrade revive` trên B và sửa LB/app |
| Đang shutdown/restart | Node không khởi động được | Không dừng node khác; điều tra bản config/TLS/disk, phục hồi theo runbook |
| Sau restart, B chưa catch up | Replicas lag/thiếu quorum | Giữ B trong giám sát, không tiếp tục rolling |
| Sau upgrade version | Mixed version compatibility hoặc feature flags lỗi | Dừng rollout; không tự downgrade data dir, dùng plan upgrade/restore/blue-green |
| Đã phục hồi, business vẫn lỗi | Routing/permission/app recovery chưa đúng | Đối soát event/DB/DLQ, giữ rollback window mở |

**Revive không đóng vai trò “undo toàn bộ”**: TCP connections cũ đã mất, consumer deliveries có thể đã redeliver, publisher retries có thể đã tạo duplicates. Không công bố `RPO=0`/“không ảnh hưởng” chỉ vì connection count trở về bình thường.

### 17.1. Rủi ro khi thực hiện hai bảo trì cùng lúc

Giả sử A/B/C là quorum 3 replicas:

- B đã drained; A và C còn phục vụ.
- Một đội khác shutdown A để vá OS trước khi B trở lại.
- Chỉ C còn online, mất majority → queue không phục vụ.

**Chính sách vận hành cần có khóa bảo trì theo cluster/failure domain**, không chỉ theo hostname. Người trực change phải nhìn thấy status của các bảo trì đang diễn ra và điều kiện quorum của từng queue.

## 18. Bảy bài thực hành trên cluster lab

**Điều kiện bắt buộc:** Chỉ dùng RabbitMQ test mà bạn sở hữu, không thực hiện drain/node shutdown/chaos trên production hoặc shared cluster. Trước lab cần tạo topology đơn giản bằng quorum queue ba replicas, publisher có confirms, consumer ACK sau commit và event IDs nhất quán. Thu metrics trước/sau mỗi bài.

### Bài A — Suspend listeners chưa phải drain

1. Chuẩn bị ba RabbitMQ nodes lab, một AMQP client đang giữ connection tới B.
2. Ghi connections theo node và publish confirmed/s.
3. Chạy `rabbitmqctl -n rabbit@rmq-b suspend_listeners` sau khi được cấp phép.
4. Kiểm tra **connection cũ vẫn gửi/nhận** trên B nhưng connection mới tới B thất bại.
5. Chạy `rabbitmqctl -n rabbit@rmq-b resume_listeners` và xác minh kết nối mới được chấp nhận.
6. Giải thích vì sao chỉ suspend chưa đủ bảo đảm B không còn client traffic.

**Đạt:** Phân biệt được “chặn kết nối mới” với “đóng kết nối đang có”.

### Bài B — Quorum-critical check chặn maintenance không an toàn

1. Trên cluster lab A/B/C với một quorum queue có ba members, kiểm tra quorum và leader.
2. Cố tình làm một follower **lab** offline theo playbook thí nghiệm cô lập, ghi nhận chỉ còn hai members online.
3. Trên một trong hai nodes còn sống, chạy `check_if_node_is_quorum_critical`.
4. Xác minh check trả non-zero và **không tiếp tục drain/shutdown** node đang xét.
5. Khởi động lại follower, chờ replica sync, chạy lại check.
6. Giải thích vì sao “cluster_status thấy hai nodes chạy” chưa đủ đảm bảo có thể mất thêm một node.

**Đạt:** Hiểu đa số theo **membership từng quorum queue/stream**; không override preStop chỉ vì chờ lâu.

### Bài C — Drain node B và kiểm tra reconnect

1. Xác minh app cấu hình host list A/B/C hoặc LB đủ khỏe.
2. Ghi connections, publishers, consumers và queue Ready/Unacked.
3. Chạy quorum checks trước, rồi `rabbitmq-upgrade -n rabbit@rmq-b drain`.
4. Quan sát B ngừng nhận connections, clients reconnect tới A/C và leader chuyển khỏi B khi khả thi.
5. Gửi event có publisher confirm và consumer ACK từ app test.
6. Nếu phát hiện lỗi, thử `rabbitmq-upgrade -n rabbit@rmq-b revive` khi B chưa bị restart.
7. Kiểm tra `revive` không “nối lại” TCP connection cũ; client phải tự reconnect.

**Đạt:** Chỉ chấp nhận thành công nếu AMQP message flow vẫn hoạt động và SLO nằm trong budget.

### Bài D — Publisher confirm mơ hồ khi mất connection

1. Trong lab, tạo `eventId` cố định và một outbox record `PENDING`.
2. Cho publisher gửi persistent message với correlated confirms.
3. Drain node đang kết nối đúng lúc có in-flight publishes, dùng cơ chế test có kiểm soát.
4. Với event chưa nhận confirm, thử publish lại **cùng event ID** và ghi số lần retry.
5. Consumer lưu inbox unique key; nếu có duplicate delivery/message thì chỉ áp một tác dụng phụ.
6. Đối soát số events tạo, confirms nhận, DB commits và dedup counts.

**Đạt:** Nêu rõ vì sao publisher confirm timeout có thể không phân biệt “chưa publish” với “đã publish nhưng mất ACK”.

### Bài E — Consumer commit rồi mất ACK

1. Tạo listener lab nhận message và ghi DB với `eventId` unique.
2. Cho listener commit thành công rồi mô phỏng mất connection trước khi ACK (có thể điều khiển bằng manual ACK trong **bài test riêng**).
3. Quan sát message redeliver sau reconnect.
4. Consumer nhận lại phát hiện inbox duplicate, không làm side effect lần hai và ACK delivery **tag mới**.
5. Kiểm tra `business success count` duy nhất dù broker delivery count tăng.

**Đạt:** Phân biệt at-least-once delivery với exactly-once business effect thông qua idempotent processing.

### Bài F — Planned shutdown/restart trên systemd

1. Chuẩn bị change ticket lab: backup, health, metric baseline, A/C headroom.
2. Chạy quorum-critical và initial replica sync checks.
3. Drain B, verify clients reconnect và cluster có quorum.
4. Trên host B, chạy `sudo systemctl stop rabbitmq-server`, thực hiện thay đổi cấu hình giả lập vô hại, rồi `sudo systemctl start rabbitmq-server`.
5. Kiểm tra `rabbitmqctl status`, `cluster_status`, alarms và replica catch-up.
6. Chạy smoke test publisher confirms + consumer ACK, quan sát redelivery và DLQ.
7. Chỉ sau khi B hồi phục mới tiếp tục một node khác.

**Đạt:** Có báo cáo before/after kèm thời gian gián đoạn, p99 và số event không chắc chắn.

### Bài G — Kubernetes preStop và PDB

1. Trên RabbitMQ Cluster Operator **lab**, đọc `RabbitmqCluster.spec.terminationGracePeriodSeconds` và StatefulSet lifecycle `preStop` thực.
2. Quan sát Pod placement, PDB và queue quorum health trước thử nghiệm.
3. Thực hiện một rolling restart **qua cơ chế được Cluster Operator hỗ trợ**; không chỉnh StatefulSet thuộc quyền quản lý Operator tùy tiện.
4. Theo dõi `await_online_quorum_plus_one`, termination, Pod readiness, PVC identity và queue replica sync.
5. Cố tình đặt một Pod down trong lab rồi kiểm tra trạng thái blocking (không force-delete khi thiếu quorum).
6. Xác minh business traffic và alarms sau khi Pod mới quay lại.

**Đạt:** Giải thích được vì sao “Pod Running” chưa đủ chứng minh RabbitMQ/queue ready, và vì sao grace period cần đủ cho kiểm tra quorum.

## 19. Ba ca phân tích và quyết định go/no-go

### Ca 1 — Nút B sẵn sàng bảo trì nhưng app chỉ biết B

**Dữ liệu:** A/B/C khỏe, quorum checks PASS. 90% producer connections đang ở B. Ứng dụng có `spring.rabbitmq.host: rmq-b` duy nhất, không có LB.

**Hỏi:** Có được drain B không?

**Đáp án:** Chưa. Nếu drain B, các connections sẽ đóng và app không có endpoint thay thế để reconnect. Cần rollout config `addresses` hoặc LB trước, test failover thật, có monitoring confirm/timeouts và outbox, rồi mới lên lịch B.

**Bài học:** Quorum availability và client reachability là **hai điều kiện độc lập**.

### Ca 2 — Một quorum follower đã offline

**Dữ liệu:** B/C online, A offline vì lỗi storage; một quorum queue ba replicas có members A/B/C. Người vận hành dự định vá B.

**Hỏi:** Vì `cluster_status` cho thấy hai nodes online và queue vẫn hoạt động, có thể drain B không?

**Đáp án:** Không. Dừng thêm B sẽ còn C, mất majority. Chạy `check_if_node_is_quorum_critical` trên B sẽ là blocker. Phải phục hồi A/replica hoặc chọn kế hoạch khác có đánh giá majority đầy đủ.

**Bài học:** “Hai nodes online” đủ phục vụ queue hiện tại không đồng nghĩa còn khả năng **tạm mất thêm một node**.

### Ca 3 — Drain thành công nhưng business p99 tăng gấp nhiều lần

**Dữ liệu:** B vào maintenance, client connections chuyển sang A/C. Quorum vẫn đủ, publisher confirm ACK có, nhưng DB success/s giảm, consumer unacked tăng và processing p99 từ 100 ms lên 3 giây.

**Hỏi:** Có thể shutdown B vì RabbitMQ metrics vẫn “healthy”?

**Đáp án:** Nên **ABORT** theo SLO, không shutdown B nếu chưa có phê duyệt giảm dịch vụ. Kiểm tra consumer reconnect, số thread, DB connections, prefetch, disk/CPU A/C, network. Nếu B chưa restart, có thể `revive`, cân bằng lại load và sửa capacity bottleneck.

**Bài học:** Broker quorum healthy **không** chứng minh application SLO healthy.

## 20. Checklist thực tế trước–trong–sau maintenance

### 20.1. Trước khi dừng node

- [ ] Có change ticket, owner, maintenance window, liên hệ rollback và user impact budget.
- [ ] Đã xác minh target node identity, RabbitMQ/Erlang version, cách deploy và data directory/PVC.
- [ ] Có backup/recovery plan; không coi quorum replication là backup chống lỗi thao tác.
- [ ] Không có maintenance khác trùng cluster/failure domain.
- [ ] `cluster_status`/node alarms/partition OK, không có node/queue bất thường.
- [ ] `check_if_node_is_quorum_critical` trả PASS cho target node.
- [ ] Không còn initial quorum replica sync, không có stream replica quorum blocker.
- [ ] A/C đủ CPU, disk, network và connection capacity khi B tạm không phục vụ.
- [ ] Producer và consumer có nhiều hosts/LB, heartbeat/reconnect hoạt động.
- [ ] Publisher sử dụng confirms/returns/outbox khi cần; consumer ACK sau commit và idempotent.
- [ ] DLQ/retry policy và các classic queues có kế hoạch bảo trì phù hợp.
- [ ] Dashboard before/after và smoke test scripts được chuẩn bị.

### 20.2. Sau drain và trước shutdown

- [ ] Node B báo maintenance và không còn nhận client traffic mới.
- [ ] Connections cũ trên B đã đóng hoặc có trạng thái hợp lệ theo lệnh thực tế.
- [ ] Ứng dụng reconnect tới A/C, không có retry storm.
- [ ] Quorum/stream queues vẫn online, leaders được chuyển khi khả thi.
- [ ] Publisher confirms/returns, business success/s và consumer ACK/s trong budget.
- [ ] Ready/Unacked, DLQ, redelivery spike và processing p99 có kiểm soát.
- [ ] Nodes A/C không có memory/disk alarms hoặc resource bottleneck nghiêm trọng.
- [ ] Có GO quyết định rõ ràng; nếu FAIL thì `revive` trước khi shutdown.

### 20.3. Sau restart, trước khi đóng change

- [ ] B khởi động, join cluster và maintenance mode tự reset.
- [ ] Quorum/stream replicas bắt kịp, không network partition/alarms.
- [ ] Clients có thể reconnect vào B qua LB/host list.
- [ ] Không có mất event đã được xác nhận ngoài hợp đồng; event IDs được đối soát.
- [ ] Consumer ACK và publisher confirm hoạt động, business success/s phục hồi.
- [ ] Backlog quay về baseline hoặc giảm theo kế hoạch drain, DLQ không tăng không kiểm soát.
- [ ] p95/p99 latency nằm trong SLO trong nhiều cửa sổ đo.
- [ ] Leader placement được kiểm tra, rebalance nếu cần và có change riêng.
- [ ] Report lưu lệnh thực hiện, thời điểm, exit codes, dashboard snapshots, incidents và follow-up.

## 21. Câu hỏi tự kiểm tra

1. `rabbitmq-upgrade drain` thực hiện những hành động gì trên node?
2. `rabbitmqctl suspend_listeners` khác `drain` ở điểm nào?
3. Sau `suspend_listeners`, TCP connections hiện có còn gửi message không?
4. Drain node có tự động đợi mọi consumer ACK xong và queue Ready=0 không?
5. Drain có chuyển mọi classic queue sang node khác không? Vì sao?
6. `rabbitmq-diagnostics check_if_node_is_quorum_critical` cần chạy lúc nào?
7. Với quorum queue 3 members, đang chỉ có 2 online, có an toàn khi dừng thêm một member không?
8. Cluster có ba nodes nhưng quorum members của queue chỉ trên hai nodes có thể xảy ra không? Cần kiểm tra gì?
9. `rabbitmq-upgrade await_online_quorum_plus_one` dùng để làm gì?
10. Vì sao không được force-kill Pod khi preStop đang đợi quorum?
11. Sau `rabbitmq-upgrade drain`, client connections đã có bị xử lý ra sao?
12. Vì sao client chỉ cấu hình một hostname có thể vẫn lỗi dù cluster còn quorum?
13. LB health check cần lưu ý gì khi node suspend listeners hoặc maintenance?
14. `rabbitmq-upgrade revive` dùng khi nào? Sau node restart có cần chạy không?
15. Revive có khôi phục các TCP connections cũ và in-flight publisher confirms không?
16. `rabbitmqctl stop_app` và `rabbitmqctl shutdown` khác gì?
17. Vì sao `rabbitmqctl reset` không thuộc quy trình bảo trì thường xuyên?
18. Khi nào `rabbitmq-queues rebalance all` phù hợp và lệnh này thay đổi điều gì?
19. Publisher mất connection trước confirm ACK thì biết chắc message chưa publish được không?
20. Tại sao publisher retry cần cùng event ID và consumer idempotency?
21. Publisher confirm ACK có bảo đảm consumer đã commit DB không?
22. Consumer commit DB rồi mất ACK khi drain dẫn đến tình huống nào?
23. Vì sao delivery tags của channel cũ không được ACK trên channel mới?
24. Spring `AcknowledgeMode.AUTO` khác AMQP no-ack ra sao?
25. Tại sao Spring AMQP và RabbitMQ Java client automatic recovery không nên bật chồng?
26. Một RabbitMQ classic queue trên node B có tự HA khi B bị dừng không?
27. Quorum queue chỉ cần đa số replicas online có đủ chứng minh business SLO không?
28. RabbitMQ streams khác queue thông thường thế nào khi đánh giá failover/lag?
29. Memory/disk alarms trên A/C quan trọng gì khi B đã drained?
30. Trong Kubernetes, ai thường sở hữu StatefulSet và preStop của RabbitMQ?
31. RabbitMQ Cluster Operator preStop dùng quorum safety check gì?
32. Vì sao `terminationGracePeriodSeconds` quá ngắn có thể nguy hiểm?
33. PDB có ngăn được tất cả lệnh force-delete và host crash không?
34. Tại sao cần giữ PVC và node identity khi rolling restart Pod?
35. `kubectl get pods` trả Running có bảo đảm các queue có majority không?
36. Những metric nào phản ánh producer/consumer reconnect và message recovery?
37. Vì sao dashboard chỉ nhìn Ready=0 có thể bỏ lỡ Unacked cao?
38. Lý do nào có thể khiến p99 tăng dù quorum vẫn healthy?
39. Rollback ở bước đã suspend listeners khác bước đã drain thế nào?
40. Vì sao một node đã revived vẫn có thể gây duplicate deliveries?
41. Nếu node B không join lại cluster, có nên dừng A tiếp để giữ lịch không?
42. Lệnh nào kiểm tra initial quorum replica synchronization?
43. Khi nào cần tách bảo trì node ngắn hạn khỏi decommission cluster member?
44. Khi upgrade RabbitMQ, có thể chạy binary cũ trực tiếp trên data directory đã nâng cấp không?
45. Điều kiện nào phải đạt trước khi đóng change ticket?

## 22. Tài liệu tham khảo

- [RabbitMQ — Upgrading RabbitMQ / Maintenance Mode](https://www.rabbitmq.com/docs/upgrade)
- [RabbitMQ — Rolling (in-place) Upgrade](https://www.rabbitmq.com/docs/rolling-upgrade)
- [RabbitMQ — rabbitmq-upgrade CLI Manual](https://www.rabbitmq.com/docs/man/rabbitmq-upgrade.8)
- [RabbitMQ — rabbitmqctl CLI Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8)
- [RabbitMQ — rabbitmq-diagnostics CLI Manual](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8)
- [RabbitMQ — Networking / Suspending Client Listeners](https://www.rabbitmq.com/docs/networking)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Clustering and Network Partitions](https://www.rabbitmq.com/docs/partitions)
- [RabbitMQ — RabbitMQ Cluster Kubernetes Operator](https://www.rabbitmq.com/kubernetes/operator/using-operator)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Heartbeats and TCP Keepalives](https://www.rabbitmq.com/docs/heartbeats)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues)
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams)
- [Spring Boot — AMQP Messaging](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html)
- [Spring AMQP — Listener Container Recovery](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html)
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
- [Kubernetes — Disruptions and PodDisruptionBudgets](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/)
