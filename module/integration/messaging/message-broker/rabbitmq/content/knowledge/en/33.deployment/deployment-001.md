# Chuẩn bị RabbitMQ cho môi trường thật khác môi trường thực hành

> **Chương:** Triển khai  
> **Phạm vi:** Xây dựng RabbitMQ dùng cho hệ thống nhắn tin bất đồng bộ bằng Java/Spring AMQP trong môi trường production. Bài học so sánh môi trường thực hành với môi trường thật, đi từ yêu cầu nghiệp vụ, kiến trúc, bảo mật, tính bền vững, cụm sẵn sàng cao, giới hạn tải, quan sát hệ thống cho tới triển khai, nâng cấp, sao lưu và diễn tập khôi phục.

## 1. Tình huống: Docker Compose chạy tốt, nhưng production không giống bài lab

Ở máy cá nhân, nhóm phát triển khởi động RabbitMQ bằng một container, dùng `guest/guest`, không TLS, không volume được kiểm soát, tạo queue qua ứng dụng và chỉ kiểm tra rằng một message đã được nhận. Sau đó hệ thống xử lý đơn hàng được triển khai phục vụ người dùng thật.

Trong tuần đầu, các sự cố xuất hiện:

- Container được tạo lại làm mất dữ liệu vì không có storage bền vững hoặc volume bị thay sai.
- Producer gọi `convertAndSend` nhưng không dùng publisher confirms, nên không biết một message đã được broker chấp nhận hay chưa.
- Một consumer ghi database thành công rồi mất ACK; message bị giao lại và tạo tác động nghiệp vụ trùng.
- Dịch vụ thanh toán ngừng phản hồi, backlog tăng; disk space giảm dần rồi RabbitMQ phát alarm.
- Một node bất ngờ mất kết nối, nhưng load balancer vẫn thấy AMQP port mở.
- Không có tài liệu khôi phục, không biết queue nào có quorum, có được khởi động lại node tiếp theo hay không.
- Mật khẩu và tài khoản quản trị xuất hiện trong file cấu hình được commit lên Git.
- Nhóm bảo trì tiến hành nâng cấp mà chưa thử rollback, version compatibility và quorum availability.

**Điểm khác biệt cơ bản:** lab kiểm tra *chức năng hoạt động khi mọi thứ bình thường*; production phải xử lý *lỗi, thay đổi tải, mất kết nối, thay đổi con người/hạ tầng và khôi phục dữ liệu*.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Thiết lập checklist production readiness cho một RabbitMQ deployment.
2. Phân biệt cụm RabbitMQ nhiều node với quorum queue replication và sao lưu/disaster recovery.
3. Lựa chọn VM/bare metal/Kubernetes Operator theo yêu cầu, không nhầm Docker Compose với HA.
4. Lập dự toán CPU, RAM, disk, network, file descriptors theo throughput, backlog và retention.
5. Thiết kế AMQPS/TLS, Erlang cookie, mạng nội bộ, vhost và permissions theo nguyên tắc tối thiểu.
6. Quản lý `rabbitmq.conf`, topology, policies, version và secrets bằng quy trình có review.
7. Chuẩn bị producer/consumer Java/Spring AMQP với confirms, returns, ACK, retry/DLQ, outbox và idempotency.
8. Định nghĩa monitoring, alerts, runbook, backup/restore, upgrades và các phép thử chịu lỗi trước go-live.
9. Đánh giá cụ thể đâu là điều kiện bắt buộc, đâu là lựa chọn cần benchmark theo workload.
10. Viết bản kế hoạch triển khai có tiêu chí nghiệm thu và trách nhiệm vận hành rõ ràng.

## 2. Lab và production khác nhau ở những ranh giới nào?

| Khía cạnh | Lab/đào tạo | Production cần đánh giá |
| --- | --- | --- |
| Mục tiêu | Học exchange, queue, binding, ACK, routing | Thỏa SLO, data safety và mục tiêu khôi phục |
| Dữ liệu | Message test có thể xóa | Event thật, thường có quy định giữ/đối soát |
| Broker | Một node/container | Một hoặc nhiều nodes theo failure model; HA queue được thiết kế riêng |
| Storage | Volume tạm, máy cá nhân | Disk/PVC bền vững, latency ổn định, đủ capacity |
| Credentials | Mật khẩu minh họa | Secret manager, rotation, least privilege và audit |
| Network | `localhost:5672` | Private networks, firewall, DNS, TLS, failover endpoints |
| Topology | App tự khai báo tùy ý | Contract queue/exchange/binding versioned và có chủ sở hữu |
| Reliability | “Gửi được một message” | Confirms, returns, ACK, retry/DLQ, idempotency, outbox |
| Load | Một vài messages | Peak, burst, backlog, quotas và downstream capacity |
| Monitoring | Management UI để quan sát thủ công | Prometheus, logs, tracing, alerting, business SLO |
| Upgrades | Xóa/chạy lại container | Rolling plan, matrix version, quorum safety và rollback |
| Backup | Có thể không cần | Backup definitions, DR strategy và restore drill |
| Quy trình | Một người chạy lệnh | IaC, change review, audit, runbook, on-call, ownership |
| Kiểm thử | Happy path | Chaos/failover, reconnect, network partitions, load, data reconciliation |

Không phải mọi hệ thống đều cần ba nodes; chẳng hạn một queue thông báo nội bộ ít quan trọng có thể chấp nhận downtime. Nhưng **mức sẵn sàng thấp hơn phải được quyết định bằng SLO/failure model**, không phải mặc định chỉ vì triển khai một node đơn giản.

## 3. Bắt đầu từ yêu cầu nghiệp vụ: SLI, SLO, RPO, RTO

Trước khi chọn Docker hay Kubernetes, ghi rõ:

- **Tốc độ gửi:** trung bình, peak và burst duration; tính bằng messages/s **và bytes/s**.
- **Độ trễ cho phép:** một event phải đi từ publish tới commit nghiệp vụ trong bao lâu?
- **Tính bền vững:** mất một node có được mất message đã confirm không?
- **Khả năng trùng:** ứng dụng có xử lý idempotent khi broker redeliver không?
- **RPO (Recovery Point Objective):** mất tối đa bao nhiêu dữ liệu khi xảy ra thảm họa?
- **RTO (Recovery Time Objective):** dịch vụ được phép gián đoạn bao lâu?
- **Retention:** message ở queue/retry/DLQ cần được giữ trong bao lâu, chịu burst/outage thế nào?
- **Thứ tự xử lý:** cần ordering per entity hay có thể parallelize?
- **Bảo mật và compliance:** TLS, quyền truy cập, audit, dữ liệu nhạy cảm và vị trí lưu trữ.
- **Phạm vi hỏng hóc:** một container, một VM, một availability zone, cả region hay IdP/DB.

Ví dụ bản mục tiêu ban đầu **để thảo luận, chưa phải SLA chuẩn**:

```text
Service: orders-events
Peak: 800 logical events/s for 15 minutes
Average body: 4 KiB; p99 body size: 32 KiB
Processing SLO: 99.9% under 120 seconds
Data contract: confirmed events must survive one broker-node loss
Duplicates: allowed at transport, forbidden as duplicated business effect
RPO for site disaster: requires separately approved DR architecture
RTO for node failure: to be tested on staging under representative load
Expected interruption: downstream DB may be unavailable 30 minutes
```

**Không tự suy ra RPO=0 chỉ vì dùng quorum queue.** Quorum queue có cơ chế majority replication trong phạm vi thành viên của queue, còn region disaster, operator mistake, message TTL, publisher gaps và external database vẫn có thể gây mất hoặc khác biệt dữ liệu.

### Mỗi SLO phải có cách đo

| SLO | Bằng chứng cần có |
| --- | --- |
| Producer publish accepted | Correlated publisher confirms và mandatory returns |
| Consumer xử lý đúng hạn | Business event ledger và histogram end-to-end latency |
| Broker chịu lỗi một node | Quorum queue membership và fault test |
| Khôi phục sau restart | Node rejoin, online replicas, connection recovery, backlog drain |
| Không double-charge | Idempotency key, unique constraints và audit dữ liệu |
| Không mất event khi deployment | Đối soát logical event IDs giữa producer outbox và consumer state |

Không đặt mục tiêu “99,99% RabbitMQ uptime” rồi cho rằng mọi đơn hàng đều được xử lý trong SLA. **Sức khỏe broker và kết quả nghiệp vụ là hai tầng khác nhau.**

## 4. Chọn mô hình triển khai thay vì copy Compose lên production

| Mô hình | Có lợi khi | Hạn chế cần giải quyết |
| --- | --- | --- |
| **Docker một container** | Lab, local development, demo | Một failure domain, secrets/volume thường sơ sài |
| **Một VM/bare metal node** | Dịch vụ chấp nhận downtime có kế hoạch | Không tự chịu được mất node |
| **Cluster nhiều VM** | Cần chủ động storage/network/OS và HA | Tự chịu clustering, patching, quorum/DR, monitoring |
| **Kubernetes + RabbitMQ Cluster Operator** | Tổ chức đã vận hành K8s thành thạo | Storage class, AZ placement, operator/version và PDB phải đúng |
| **Dịch vụ RabbitMQ managed** | Muốn giảm gánh nặng vận hành broker | Kiểm tra SLA, queue types, quotas, backups, upgrade control |
| **Hai cluster độc lập + Shovel/Federation** | Kết nối nhiều site/region hoặc migration | Không tương đương một cluster quorum xuyên WAN; có duplicate window |

Docker **không tự xấu**; một RabbitMQ chạy trong container vẫn có thể là production nếu được orchestration, storage, monitoring và security đúng cách. Nhưng **một file `docker-compose.yml` chạy được không chứng minh đủ production readiness**.

### Lựa chọn điển hình

- **Đội nhỏ, workload không quan trọng:** cân nhắc managed service hoặc một node ổn định nếu RTO/RPO cho phép.
- **Đơn hàng, thanh toán, workflow quan trọng:** cân nhắc cluster ba nodes phân bố các failure domains, quorum queues với replica placement và app-level reliability.
- **Kubernetes:** ưu tiên **RabbitMQ Cluster Operator** chính thức thay vì tự dựng StatefulSet và quản lý cookie/peer discovery bằng script chưa thử nghiệm.
- **Liên vùng:** ưu tiên thiết kế hai clusters/DR replication với data contract; một cluster trải rộng WAN có latency/partition risks rất khác LAN/AZ placement.

## 5. HA thực sự nằm ở queue, không chỉ ở số node

```mermaid
flowchart TB
    subgraph CL["RabbitMQ cluster: 3 nodes / 3 failure domains"]
      A["Node A / AZ-A"]
      B["Node B / AZ-B"]
      C["Node C / AZ-C"]
      A <-->|Distribution| B
      B <-->|Distribution| C
      A <-->|Distribution| C
    end
    Q["orders.created.q / quorum queue"]
    Q --> RA["Replica on A"]
    Q --> RB["Replica on B"]
    Q --> RC["Replica on C"]
    P["Spring Boot publisher"] --> LB["Private AMQPS endpoint"]
    LB --> A
    LB --> B
    LB --> C
    CAPP["Spring Boot consumer"] --> LB
```

RabbitMQ cluster chia sẻ metadata/topology, nhưng **không tự tạo ba bản sao cho mọi classic queue**. Quorum queue có members theo cấu hình/placement; cần **xác minh queue cụ thể**.

Với quorum queue ba replica:

```text
required_majority = floor(3 / 2) + 1 = 2

3/3 replicas online -> full redundancy
2/3 replicas online -> majority remains, reduced redundancy
1/3 replicas online -> no majority for normal commits
```

Đối với hệ thống thật:

1. Mỗi RabbitMQ node cần **node name/DNS ổn định** và cookie tương thích.
2. Mỗi node cần **data directory riêng**, tuyệt đối không cùng mount path ghi chung.
3. Placement anti-affinity/topology spread cần đặt members trên các failure domains khác nhau.
4. Quorum queue members thực tế phải được phân tán; đừng chỉ dựa vào việc ba pods ở ba AZ.
5. Phải biết node nào **quorum-critical** trước bảo trì.
6. Cần **publisher confirms và consumer ACK** để có bảo đảm end-to-end phù hợp.
7. Cần phục hồi network/replicas khi mất majority thay vì reset/xóa dữ liệu.
8. Quorum replication **khác** site-level disaster recovery và backup.

### Có cần năm node không?

Một quorum queue năm replicas cần majority ba và có thể chịu hai replica failures, đổi lại chi phí replication, disk/network và vận hành tăng. Không tăng replica count vô hạn theo số application instances; kích thước tập majority phải dựa vào failure model và capacity.

## 6. Chọn queue type, durability và semantics trước khi tạo topology

| Workload | Cân nhắc queue/data structure | Điều cần xác minh |
| --- | --- | --- |
| Công việc quan trọng cần chịu lỗi node | **Quorum queue** | Replicas, majority, confirm, delivery limits, DLQ |
| Work queue đơn giản, không yêu cầu replication cùng kiểu | Durable **classic queue** | Node loss có thể ảnh hưởng queue/data |
| Event log, replay, nhiều subscribers | **RabbitMQ Streams** | Retention/offset/partitioning khác queues |
| RPC tạm thời | Reply queues/Direct Reply-to theo contract | Timeout, correlation ID, transient response |
| Telemetry không trọng yếu | Có thể chọn semantics nhẹ hơn | Data-loss budget phải được phê duyệt |

**Đừng áp dụng “durable queue” như đồng nghĩa “replicated queue”.** Durable mô tả tính chất tồn tại qua restart theo cơ chế queue/storage tương ứng; replication/quorum là quyết định khác.

Trong RabbitMQ 4.x, classic mirrored queues cũ không còn là phương án HA nên dùng. Không copy một policy `ha-mode` từ tài liệu RabbitMQ 3.x và coi là queue replication hiện đại.

### Một mẫu queue declaration Spring

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersQueueConfig {

    @Bean
    Queue ordersCreatedQueue() {
        return QueueBuilder
                .durable("orders.created.q")
                .quorum()
                .build();
    }
}
```

Đây là cấu hình để hiểu **queue type**; trong production có thể để provisioner/Topology Operator sở hữu việc declare. Nếu ứng dụng chỉ có quyền `read/write` mà không có `configure`, không để app tự declare topology rồi thất bại khi startup.

**Không đổi queue type của queue đã có bằng cách sửa `x-queue-type` trong code**: RabbitMQ kiểm tra các arguments bất biến và có thể đóng channel với `PRECONDITION_FAILED`. Cần migration/recreate theo quy trình dữ liệu an toàn.

## 7. Storage: một node một data directory, không được tùy tiện xóa PVC

RabbitMQ 4.x dựa vào lưu trữ bền vững cho quorum queues, streams và cluster metadata. Về nguyên tắc:

- Data directory của mỗi RabbitMQ node phải **độc lập**.
- PVC/disk cần tồn tại qua process/pod restart.
- Tránh `emptyDir` hay storage tạm cho quorum queues/streams.
- Không sử dụng một shared filesystem mount cho **nhiều node cùng ghi một data directory**.
- Ưu tiên SSD/NVMe hoặc storage có độ trễ I/O ổn định, nhất là cho replicated logs.
- Theo dõi IOPS, write latency, throughput, disk free, filesystem errors và rebuild time.
- Capacity phải đủ cho backlog, retry/DLQ, compaction/reclamation, logs và quá trình khôi phục replica.

RabbitMQ lưu messages/data theo queue type khác nhau; disk space **không nhất thiết thu hồi ngay** sau mỗi consumer ACK hoặc message expiration. Không tính capacity như một bãi chứa không có metadata/replication overhead.

### PVC bị mất khác pod bị restart

```text
Pod A restart, PVC A preserved:
  RabbitMQ A có thể khởi động với cùng identity và dữ liệu cũ.

Pod A restart, data dir/PVC A lost:
  Replica có thể phải rebuild toàn bộ từ leader.
  Cluster identity và queue membership cần xử lý đúng.
  Tăng nguy cơ network/disk overload và dữ liệu unavailable.
```

**Không tự động xóa PVC để “chữa” lỗi RabbitMQ không khởi động.** Trước tiên kiểm tra storage, node name, cookie, Erlang/RabbitMQ version và recovery runbook.

## 8. Sizing tài nguyên: CPU, RAM, disk, network, file descriptors

RabbitMQ Production Deployment Guidelines phiên bản hiện hành nêu **mốc khởi đầu khuyến nghị** cho production khoảng **4 CPU cores và 4 GiB RAM mỗi node**, không colocate với workloads disk/network-heavy. Đây **không phải sizing đủ** cho mọi tải; hệ thống hàng trăm nghìn messages/s, hàng chục nghìn queues hoặc Streams có thể cần nhiều tài nguyên hơn.

| Tài nguyên | Dự toán ban đầu | Triệu chứng thiếu |
| --- | --- | --- |
| CPU | Message/routing rate, queue leaders, TLS, scheduler utilization | Confirm latency, delivery throughput giảm |
| RAM | Queue metadata, connection/channel buffers, unacked, Erlang memory | Memory alarm, paging, GC/latency |
| Disk | Backlog bytes, replicas, retention/DLQ, rebuild, headroom | Disk alarm, write failures, queue unavailable |
| Network | Publish bytes + inter-node replication + consume egress | Connection flaps, confirm lag, partitions |
| File descriptors | Connections, sockets và queue handles | Cannot open files/sockets, connection rejected |
| Node count | Quorum/availability-zone failure model | Mất majority khi một node khác hỏng |
| DB/API capacity | Consumer business commits/s và retry behavior | Unacked tăng, backlog age vượt SLO |

RabbitMQ khuyến nghị **ít nhất khoảng 50.000 file descriptors** cho service user trong production và cần theo dõi thực tế. Đây không phải một ngưỡng cố định cho tất cả deployments; kết nối, queues và OS limits quyết định giá trị phù hợp.

### Công thức dự toán sơ bộ theo bytes

```text
λ = 800 messages/s at peak
avg_body = 4 KiB
avg_queue_destinations = 2

payload ingress ≈ 800 × 4096 = 3,276,800 B/s ≈ 3.125 MiB/s
logical queue-ingress payload ≈ 3.125 × 2 = 6.25 MiB/s

30 minutes without consumers:
  events waiting ≈ 800 × 1800 = 1,440,000
  logical payload backlog ≈ 1,440,000 × 4096 × 2
                          ≈ 10.99 GiB
```

**Đây là logical body budget**, chưa gồm properties/headers, replication logs, queue storage metadata, retry/DLQ, disk reserve, TLS và recovery transfers. Nếu destination queues có ba quorum replicas thì tổng storage/network pressure còn tăng đáng kể, nhưng không dùng phép nhân cố định như estimate vật lý chính xác.

### Sizing theo failure scenario

Nếu hệ thống phải duy trì throughput khi mất một node/AZ, cần benchmark khi **còn ít resources hơn**, không chỉ đo bình thường. Đặt budget cho:

- Peak incoming trong một cửa sổ đủ dài.
- Một node thiếu và queue leadership/replica transfers.
- Consumer DB outage gây backlog.
- Retry storm/poison messages cần giới hạn.
- Recovery: backlog drain và replica catch-up cùng lúc.
- TLS encryption/rotation, logging/monitoring overhead.

## 9. Memory và disk alarms: default của lab có thể không đủ

RabbitMQ dùng **resource-driven alarms** để bảo vệ broker. Khi memory hoặc disk free chạm ngưỡng, RabbitMQ có thể block/throttle publishers.

Mặc định **`vm_memory_high_watermark.relative=0.6`** là mức tham chiếu cần cân nhắc theo tài liệu. Đừng tăng lên `0.95` để “tránh alarm” khi không tính OS page cache và container memory limits. RabbitMQ khuyến nghị khoảng điều chỉnh thường gặp 0.4–0.7, tùy theo đo đạc và hạ tầng.

Mặc định **`disk_free_limit` khoảng 50 MB** phù hợp tutorial/local; production nên dùng ngưỡng cao hơn nhiều. RabbitMQ gợi ý ngưỡng disk free ít nhất cùng cỡ memory watermark, ví dụ memory watermark 4 GB → khoảng `disk_free_limit.absolute=4GB` như một mốc cân nhắc.

```ini
# rabbitmq.conf — đoạn ví dụ minh họa một baseline production.
# Không copy nguyên giá trị nếu chưa đo capacity và bộ nhớ thực.
vm_memory_high_watermark.relative = 0.6
disk_free_limit.absolute = 4GB
```

**Đặt ngưỡng còn disk free không làm tăng tổng disk capacity.** Phải theo dõi tốc độ đầy, tuổi backlog, dung lượng DLQ và rủi ro mất I/O. Khi disk alarm xuất hiện, không xóa/purge queues chứa dữ liệu chưa được đối soát chỉ để dashboard xanh.

### File descriptors trên Linux

Một hệ thống dùng systemd có thể cấu hình giới hạn service trong drop-in đã được duyệt, ví dụ:

```ini
# /etc/systemd/system/rabbitmq-server.service.d/limits.conf
[Service]
LimitNOFILE=65536
```

Đây là **đoạn cấu hình minh họa**; cần triển khai bằng IaC với quyền hệ thống và xác minh effective limit sau service restart. Không chỉnh trực tiếp unit file thuộc package nếu có thể dùng drop-in; không giả định Kubernetes container sẽ nhận giá trị `LimitNOFILE` từ systemd của host theo cùng cách.

## 10. Network: AMQP, cluster distribution, quản trị và metrics riêng biệt

| Port thường gặp | Vai trò | Chính sách production |
| --- | --- | --- |
| **5671/TCP** | AMQP over TLS | Cho phép các ứng dụng được ủy quyền |
| **5672/TCP** | AMQP plaintext | Tắt nếu không cần; nếu dùng phải giới hạn mạng tin cậy |
| **4369/TCP** | EPMD cho Erlang distribution | Chỉ nodes/CLI hosts được phép |
| **25672/TCP** | Erlang distribution port mặc định trong cấu hình thường gặp | Chỉ inter-node/admin network; có thể đổi |
| **15671/TCP** | Management HTTPS khi được bật | Mạng quản trị và authentication |
| **15672/TCP** | Management HTTP thường gặp | Không mở công khai |
| **15692/TCP** | Prometheus metrics plugin mặc định | Scraper/observability network |
| **5552/TCP** | RabbitMQ Stream protocol khi bật | Chỉ mở nếu sử dụng Streams |

Cổng distribution không cố định trong mọi cấu hình, và CLI có thể dùng cổng distribution client riêng. Firewall/NetworkPolicy phải được thiết kế dựa trên **config đang chạy**, không dựa vào bảng như luật phổ quát.

### Node names và DNS ổn định

RabbitMQ node name có dạng `rabbit@rmq1.internal` hoặc FQDN với long name mode. Khi cluster đã có dữ liệu, thay hostname/node name có thể ảnh hưởng metadata/membership/restore.

Kiểm tra trước triển khai:

1. DNS thuận/ngược phù hợp với node names đã chọn.
2. Tất cả peers có thể phân giải node names và kết nối EPMD/distribution.
3. Load balancer chỉ phục vụ client connections, **không thay Erlang distribution clustering**.
4. Không để network policies chặn inter-node TCP sau rolling update.
5. Lấy chứng chỉ TLS có SAN khớp DNS mà client sử dụng.
6. Giới hạn Mgmt/metrics/distribution ports tránh exposure không cần thiết.

### Load balancer không kiểm tra toàn bộ message flow

TCP connect tới 5671/5672 chỉ chứng minh listener reachable, **không chứng minh quorum queue có majority** hoặc consumer business xử lý được. Liveness/readiness phải được tách khỏi monitoring cluster-level và synthetic end-to-end tests.

## 11. TLS/AMQPS trước khi kết nối ứng dụng thật

Một cấu hình production nên xác định:

- CA/trust chain và certificate SAN đúng hostname.
- Thời gian hết hạn, rotation và kế hoạch rollback chứng chỉ.
- Có dùng **server-only TLS** hay bắt buộc **mutual TLS** (mTLS)?
- Hệ thống client có kiểm chứng hostname hay không?
- AMQP, Management API và inter-node distribution dùng những cơ chế TLS riêng nào?
- Ai sở hữu private keys và có quyền đọc các file tương ứng?
- Cổng plaintext có còn được phép trong private network không?

Ví dụ RabbitMQ TLS **server authentication**:

```ini
# /etc/rabbitmq/rabbitmq.conf — ví dụ minh họa, paths do secret agent cấp.
listeners.tcp = none
listeners.ssl.default = 5671

ssl_options.cacertfile = /etc/rabbitmq/tls/ca.pem
ssl_options.certfile   = /etc/rabbitmq/tls/server.pem
ssl_options.keyfile    = /etc/rabbitmq/tls/server-key.pem
ssl_options.verify     = verify_peer
ssl_options.fail_if_no_peer_cert = false
```

Ở đây `fail_if_no_peer_cert=false` có nghĩa **không bắt buộc client cung cấp certificate**; việc xác thực user AMQP vẫn thực hiện qua cơ chế đã cấu hình. Nếu chính sách bắt buộc mTLS, thiết kế thêm client certificate authentication, `fail_if_no_peer_cert=true` và verify peer identity thích hợp, không chỉ thay một flag rồi coi đã hoàn chỉnh.

**AMQPS không tự bật TLS giữa các RabbitMQ nodes.** Nếu cần mã hóa Erlang distribution, thực hiện cấu hình `inet_tls` riêng cho inter-node và CLI theo hướng dẫn phiên bản Erlang/RabbitMQ.

## 12. User, virtual host và permissions: không dùng `guest`

RabbitMQ mặc định có `guest/guest` dành cho môi trường khởi đầu; user này bị giới hạn local loopback theo mặc định. **Không mở truy cập từ xa cho `guest`**, cũng không dùng tài khoản quản trị cho mọi producer/consumer.

### Vhost và vai trò

| Identity | Vhost | Quyền tối thiểu điển hình |
| --- | --- | --- |
| `orders-publisher` | `orders` | Write trên exchange được chỉ định, không cần quản trị |
| `orders-consumer` | `orders` | Read trên queue, chỉ configure khi thuộc trách nhiệm declare |
| `topology-provisioner` | `orders` | Configure được cấp đúng scope, theo pipeline |
| `monitoring-reader` | Theo nhu cầu | Quyền xem metrics/Management API tương ứng |
| `platform-admin` | Management/CLI scope | Quyền quản trị tách biệt, MFA/secret rotation |

Vhost cung cấp **soft/logical isolation**, không phải tách CPU/RAM/disk hoặc security boundary tuyệt đối. Hai nhóm không tin cậy lẫn nhau có thể cần **clusters riêng**.

### Ví dụ pattern permissions

```bash
# Ví dụ minh họa sau khi users/vhost được provision an toàn.
# Regex theo thứ tự: configure, write, read.
rabbitmqctl set_permissions -p orders orders-publisher \
  '^$' '^orders[.]events$' '^$'

rabbitmqctl set_permissions -p orders orders-consumer \
  '^$' '^$' '^orders[.]created[.]q$'
```

Nếu consumer cần publisher retry exchange hoặc topology declaration, quyền phải bổ sung **có chủ đích**, không cấp `.*` cho tất cả. Với Spring Boot auto-declarations, user chỉ read/write có thể gặp `ACCESS_REFUSED` khi tự declare queues/bindings; hoặc chuyển topology ownership sang provisioner, hoặc cấp configure scope phù hợp.

**Không viết mật khẩu ngay trong lệnh `rabbitmqctl add_user <user> <password>` trong shell history/log.** Dùng secret manager và công cụ cấp danh tính an toàn; cẩn thận cả JSON definitions export vì có thể chứa password hashes.

## 13. Erlang cookie là secret của cluster, không phải password AMQP

Mỗi RabbitMQ node và nhiều CLI tools dùng **Erlang cookie** để authentication qua Erlang distribution.

```mermaid
flowchart LR
    APP[Spring Boot client] -->|AMQPS user/cert/OAuth| RMQ1[rabbit@rmq1]
    RMQ1 <-->|Erlang cookie + distribution| RMQ2[rabbit@rmq2]
    RMQ2 <-->|Erlang cookie + distribution| RMQ3[rabbit@rmq3]
    CLI[Admin rabbitmqctl] -->|Erlang distribution + cookie| RMQ1
```

Các nguyên tắc bắt buộc:

1. Một cluster dùng cùng cookie, các cluster độc lập dùng cookie khác nhau.
2. Provision trước startup, từ secret manager/operator.
3. File thuộc service user và quyền đọc tối thiểu, thường `0600` trên Linux.
4. CLI identity cần đúng cookie và node name; không paste raw cookie vào ticket.
5. Rotation phải theo runbook phối hợp, không thay một node tùy ý rồi để cluster chia đôi.
6. Cookie không thay TLS và không cấp permissions theo vhost/queue.
7. Không mở EPMD/distribution ports ra Internet.

**Không đưa Erlang cookie vào Spring Boot application.yml**. Java/Spring AMQP clients cần AMQP credentials, không tham gia Erlang distribution.

## 14. Quản lý secret và cấu hình như một sản phẩm có vòng đời

Production phải có **nguồn sự thật** cho:

- Image/package RabbitMQ version và Erlang compatibility matrix.
- `rabbitmq.conf`/environment flags, plugin enablement.
- DNS/node names, cluster formation/peer discovery, distribution port.
- Topology definitions: users, vhosts, queues, exchanges, bindings, policies.
- TLS certificates/private keys và CA trust bundles.
- Erlang cookie, service passwords/OAuth client credentials.
- Runtime limits, resource requests/limits và storage sizes.
- Monitoring/alerts, dashboards, runbooks và ownership.

### Tách code/config/secret

```text
Source repository (versioned):
  rabbitmq.conf template
  sanitized topology definitions
  provisioning code / Kubernetes CRD
  dashboard / alert rules / runbook references

Secret manager (protected):
  Erlang cookie
  application passwords / client keys
  server private keys / cert rotation material
  sensitive Management credentials

Runtime (deployed):
  pinned RabbitMQ + Erlang compatible versions
  secrets injected via controlled workflow
  volume/PVC, node identity, network policies
```

Không commit `guest/guest`, raw OAuth token, passwords, cookie hoặc TLS private key vào Git. Không copy các secret từ staging sang production cho tiện.

### Không dùng mutable image tag như nguồn xác định phiên bản

Ví dụ `rabbitmq:management` hoặc `rabbitmq:latest` có thể thay đổi nội dung qua thời gian. Trong production, dùng **đúng version/digest đã thử**, đồng thời kiểm tra Erlang compatibility và chính sách hỗ trợ (EOL/security patches) trước upgrade. **Đừng tự gắn một tag phiên bản chưa xác thực**.

## 15. Cấu hình baseline: một ví dụ nhỏ nhưng có chủ đích

Ví dụ một tệp `rabbitmq.conf` **minh họa** cho node trong cluster production:

```ini
# RabbitMQ version/config keys phải kiểm tra theo release được pin.
# TLS listener
listeners.tcp = none
listeners.ssl.default = 5671
ssl_options.cacertfile = /etc/rabbitmq/tls/ca.pem
ssl_options.certfile = /etc/rabbitmq/tls/server.pem
ssl_options.keyfile = /etc/rabbitmq/tls/server-key.pem
ssl_options.verify = verify_peer
ssl_options.fail_if_no_peer_cert = false

# Guardrails: ví dụ, phải sizing theo host/container thực.
vm_memory_high_watermark.relative = 0.6
disk_free_limit.absolute = 4GB

# Không cấu hình user/password/cookie trực tiếp ở đây.
# Topology và user permissions do deployment/provisioner quản lý.
```

Nội dung này **chưa phải cluster deployment hoàn chỉnh**. Còn thiếu node identity, peer discovery, TLS/secret lifecycle, management/metrics plugins, load balancer, storage mounts, vhosts/users, policies và nhiều cài đặt tùy release.

### Những default cần đánh giá trước production

| Default/giả định từ lab | Cần quyết định khi go-live |
| --- | --- |
| `guest/guest` | Xóa/vô hiệu user mặc định, tạo service accounts |
| `localhost:5672` | Endpoint internal/DNS, TLS và firewall |
| Tự sinh cookie | Secret chung được provision an toàn |
| Auto-created queue | Topology contract và queue type chính xác |
| Default disk alarm khoảng 50 MB | Ngưỡng production phù hợp capacity |
| Một node | Có chấp nhận mất node không; nếu không, cluster + quorum |
| No monitoring | Prometheus, logs, alerts và SLO |
| Không giới hạn backlog | TTL/overflow/DLX theo hợp đồng |
| One-time manual install | IaC, repeatable deployment và change review |
| Không có backup | Definitions backup, DR tests, data recovery plan |

Đừng thay **toàn bộ defaults** chỉ vì “để giống production”: những giới hạn như memory watermark mặc định thường hợp lý. Mục tiêu là **hiểu default và đo trade-off**.

## 16. Topology as code: exchange, queue, binding và policy

Topology là một **hợp đồng giao tiếp** giữa producer và consumer, nên được quản lý bằng versioned definitions/provisioning thay vì tạo thủ công trên Management UI mỗi lần triển khai.

```mermaid
flowchart LR
    CI[Reviewed config / definitions] --> PROV[Topology provisioner]
    PROV --> X{orders.events direct exchange}
    X -->|routing=orders.created| Q[(orders.created.q / quorum)]
    Q --> CON[Order consumer]
    Q -->|reject / dead-letter policy| DLX{orders.dlx}
    DLX --> DLQ[(orders.created.dlq)]
```

Một pipeline provisioning cần:

1. Tạo vhost `orders`.
2. Tạo service identities và permissions phù hợp.
3. Khai báo exchange đúng type/durable.
4. Khai báo queue đúng durability/queue type và arguments bất biến.
5. Khai báo bindings/routing keys chính xác.
6. Áp policies cho TTL, dead-lettering, giới hạn tài nguyên theo thiết kế.
7. Kiểm tra permission, queue type và idempotent apply.
8. Cấm drift thủ công hoặc ghi audit ngoại lệ.

### Dùng definitions import để tái lập môi trường

RabbitMQ hỗ trợ export/import definitions chứa **metadata** như users, vhosts, exchanges, queues, bindings, policies. Ví dụ:

```bash
# Ví dụ để chạy trong môi trường được cấp quyền, KHÔNG thực thi trong bài.
rabbitmqctl export_definitions /secure/backup/rabbitmq-definitions.json

# Import chỉ sau khi review cluster/version và credentials.
rabbitmqctl import_definitions /secure/backup/rabbitmq-definitions.json
```

**Cảnh báo:** file definitions có thể chứa **password hashes** và thông tin nhạy cảm; không đăng công khai. **Export definitions không sao lưu messages**. Quá trình import không phải cơ chế ghi đè tùy ý mọi queue đã tồn tại khác type, nên cần kiểm thử idempotence/compatibility.

## 17. Chính sách TTL, DLX, queue length và retry phải có chủ sở hữu

Trong lab, một queue không có consumer vẫn tồn tại mãi nên người học có thời gian mở UI xem message. Trong production, không thể để backlog vô hạn hoặc retry lỗi schema mãi mãi.

Các câu hỏi cần định nghĩa trước:

- Message có TTL theo yêu cầu nào? TTL kết thúc phải dẫn tới hành động gì?
- Max-length/max-length-bytes, overflow policy và tác động với publisher confirms?
- Queue lỗi cần DLX/DLQ nào, retention bao lâu, có owner xử lý không?
- Retry có bao nhiêu attempts, backoff ra sao, phân biệt permanent/transient failure?
- Quorum queue delivery limit và poison-message behavior có phù hợp version?
- DLQ có được monitoring và báo cáo reconciliation không?
- Dead-lettering ở quorum queue có cần bảo đảm at-least-once theo policy cụ thể?
- Người vận hành có được replay DLQ không, quy trình chống duplicate thế nào?

Một chính sách DLX qua CLI **minh họa**:

```bash
# Chỉ áp dụng lên queues đúng prefix trong vhost orders.
rabbitmqctl set_policy -p orders orders-dead-letter \
  '^orders[.]created[.]q$' \
  '{"dead-letter-exchange":"orders.dlx"}' \
  --apply-to queues
```

Policy này chỉ **gán DLX**, chưa tạo exchange/queue/bindings ở DLQ, chưa đặt TTL/retry budget hay xử lý loop. Những tài nguyên khác phải được provision và test đầy đủ. Với message critical, cần hiểu **bảo đảm dead-letter transfer** theo queue type/policy/version; không mặc định mọi cấu hình DLX đều không thể mất.

## 18. Producer Java/Spring AMQP: publish thành công cần bằng chứng

Trong bài lab, nhiều ví dụ dừng ở:

```java
rabbitTemplate.convertAndSend(
        "orders.events",
        "orders.created",
        event);
```

Ở production, method trả về **không tự chứng minh** message đã được broker chấp nhận bền vững hoặc đã route vào queue mong muốn.

Cần:

- Queue đích có topology/durability/replication đúng contract.
- Message persistence khi queue type/semantics yêu cầu.
- **Publisher confirms** (correlated) để biết ACK/NACK.
- **Mandatory returns** nếu cần phát hiện unroutable publishes.
- Timeout + trạng thái **IN_DOUBT**, không tuyên bố message chắc chắn đã mất.
- Producer retry có bounded backoff/connection recovery.
- **Transactional outbox** khi cần bảo đảm không có khoảng trống giữa database COMMIT và publish.
- Business event ID giữ ổn định qua retry, consumer idempotent.

```mermaid
sequenceDiagram
    participant DB as Business Database
    participant O as Transactional Outbox
    participant P as Publisher Dispatcher
    participant R as RabbitMQ Quorum Queue
    participant C as Consumer
    DB->>O: Commit order + outbox event in one DB transaction
    O->>P: Pending eventId=evt-42
    P->>R: basic.publish persistent evt-42
    R-->>P: Publisher confirm ACK
    P->>O: Mark event sent
    R->>C: Deliver evt-42
    C->>DB: Idempotent business COMMIT
    C-->>R: Consumer ACK
```

Nếu dispatcher nhận confirm nhưng chết trước khi đánh dấu outbox đã gửi, cùng event có thể được publish lần nữa. **Outbox bảo vệ chống mất khi publish gap, không tạo exactly-once delivery**; consumer vẫn phải idempotent.

### Mẫu phân loại kết quả publish

```java
package com.example.orders.messaging;

import java.util.UUID;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ConfirmedOrderPublisher {

    private final RabbitTemplate template;

    public ConfirmedOrderPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public enum Result {
        CONFIRMED_ROUTED, NACKED, RETURNED, IN_DOUBT
    }

    public Result send(String eventId, byte[] payload)
            throws InterruptedException {
        CorrelationData attempt =
                new CorrelationData(eventId + ":" + UUID.randomUUID());

        try {
            template.convertAndSend(
                    "orders.events",
                    "orders.created",
                    payload,
                    message -> {
                        message.getMessageProperties().setMessageId(eventId);
                        return message;
                    },
                    attempt);

            CorrelationData.Confirm confirmation =
                    attempt.getFuture().get(5, TimeUnit.SECONDS);

            if (!confirmation.isAck()) {
                return Result.NACKED;
            }
            if (attempt.getReturned() != null) {
                return Result.RETURNED;
            }
            return Result.CONFIRMED_ROUTED;
        } catch (TimeoutException
                 | java.util.concurrent.ExecutionException
                 | org.springframework.amqp.AmqpException failure) {
            return Result.IN_DOUBT;
        }
    }
}
```

Đoạn code minh họa thứ tự confirm/return, **không phải production-ready outbox**. Với tải cao, nên dùng async confirms và bounded in-flight thay vì chờ đồng bộ từng message. `IN_DOUBT` phải được lưu/đối soát trong ledger; interruption cũng cần được caller xử lý theo lifecycle và không coi là publish failure chắc chắn. `messageId` là ID nghiệp vụ ổn định, không phải ID mỗi attempt.

## 19. Consumer Java/Spring AMQP: ACK sau khi xử lý, không trước

Broker có thể redeliver delivery khi consumer mất kết nối trước ACK hoặc khi consumer NACK/requeue. Một message đã được producer confirm **không đồng nghĩa consumer thực thi nghiệp vụ một lần duy nhất**.

```java
package com.example.orders.messaging;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderEventListener {

    private final OrderService service;

    public OrderEventListener(OrderService service) {
        this.service = service;
    }

    @RabbitListener(queues = "orders.created.q")
    public void handle(OrderCreatedEvent event) {
        // service.processOnce(event) commits transaction and uses
        // unique eventId to avoid duplicated business side effects.
        service.processOnce(event);
        // Spring AcknowledgeMode.AUTO:
        // container ACKs after synchronous method success.
    }
}
```

`OrderService` và `OrderCreatedEvent` là các thành phần nghiệp vụ cần triển khai, ví dụ không compile độc lập. `processOnce` nên xử lý idempotency key và dữ liệu nghiệp vụ trong một transaction. Với side effect sang payment API, cần idempotency key phía đích hoặc outbox/saga.

### Hai định nghĩa AUTO khác nhau

| Cơ chế | Khi nào broker coi delivery đã ACK? |
| --- | --- |
| AMQP `autoAck=true` / Spring `AcknowledgeMode.NONE` | Broker tự ACK khi giao, không chờ business processing |
| Spring `AcknowledgeMode.AUTO` | Container ACK sau khi listener đồng bộ hoàn tất thành công |
| Spring `AcknowledgeMode.MANUAL` | Code gửi `basicAck`/`basicNack` rõ ràng |

**Không đưa việc thực thi vào executor rồi return** nếu container AUTO sẽ ACK trước khi tác vụ bất đồng bộ commit. Phải dùng async-aware listener/acknowledgement design hoặc chờ completion phù hợp.

### Retry và DLQ

- Transient DB/HTTP error: retry có giới hạn và backoff, tránh tight requeue loop.
- Permanent validation error: reject/dead-letter có giám sát.
- Poison message: delivery limit hoặc bounded retry với DLQ; không nuốt exception rồi ACK.
- Consumer crash sau DB COMMIT trước ACK: redelivery, cần unique event ID.
- DLQ replay: phải idempotent và có owner/runbook.

## 20. Spring Boot connection baseline cho môi trường thật

```yaml
spring:
  rabbitmq:
    addresses: rmq1.internal:5671,rmq2.internal:5671,rmq3.internal:5671
    virtual-host: orders
    username: orders_service
    password: ${RABBITMQ_ORDERS_PASSWORD}
    ssl:
      enabled: true
      verify-hostname: true
    requested-heartbeat: 60s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      type: simple
      simple:
        concurrency: 3
        max-concurrency: 9
        prefetch: 20
        acknowledge-mode: auto
        default-requeue-rejected: false
```

Đây là cấu hình minh họa **Spring Boot 3.x/4.x style**, cần xác nhận keys và semantics của **phiên bản ứng dụng thực tế**. Password lấy từ secret store/injected environment; nếu CA riêng, Java truststore phải tin cậy certificate chain và hostname phải khớp. Không bật `trust-all` hoặc tắt hostname verification trong production.

### Những giới hạn của cấu hình trên

- Ba addresses giúp client có nhiều broker endpoints; **không tự bảo đảm quorum queue có majority**.
- `publisher-confirm-type=correlated` tạo cơ chế confirm, ứng dụng **vẫn phải xử lý callbacks/futures**.
- `publisher-returns=true` và `mandatory=true` cần application handling; một confirm ACK không chứng minh consumer đã commit.
- `concurrency/max-concurrency` áp dụng cho Simple listener container, cần đo thực tế số consumers; không tự tăng DB capacity.
- `prefetch=20` là điểm bắt đầu để benchmark, không phải giá trị chuẩn mọi payload.
- `default-requeue-rejected=false` cần DLX/DLQ đã được cấu hình; nếu không, failed deliveries có thể bị loại.
- Khi có policy SSL/TLS/mTLS đặc thù, cần cấu hình additional certificates/credentials tương ứng.

## 21. Limits và quotas bảo vệ broker khỏi ứng dụng lỗi

Trong production, một ứng dụng có thể tạo connection/channel/queue liên tục do bug hoặc retry storm. RabbitMQ hỗ trợ configurable limits ở nhiều tầng:

- Max connections/channels theo connection/user/vhost hoặc các giới hạn phù hợp version.
- Max queues trong một vhost để ngăn queue leak.
- Message size limit và queue length/bytes limit.
- Consumer prefetch và application in-flight limit.
- Disk free/memory alarms.
- TLS handshake/authentication rate và quản lý connection churn.
- Limits cho streams/consumers nếu dùng giao thức khác.

**Đừng đặt quota ngẫu nhiên và xem nó như cơ chế tăng throughput.** Quota là guardrail; khi hit threshold, cần metrics/alert cho biết ứng dụng đã chạm giới hạn trước khi trở thành outage.

Một hệ thống đa tenant cần:

1. Vhost per domain với quyền rõ.
2. Limits theo tenant nếu được hỗ trợ.
3. Đánh giá việc chia cluster nếu tenants không tin cậy hoặc có tải phá nhau.
4. Theo dõi top users/queues/connections.
5. Chính sách lifecycle cho temporary queues.
6. Ngăn credential của app đọc dữ liệu của team khác.

## 22. Quan sát hệ thống: broker xanh chưa chắc đơn hàng thành công

Production cần quan sát **ba tầng**:

1. **Infrastructure:** CPU, RAM, disk free, disk IOPS/latency, network, container OOM, fd limits.
2. **RabbitMQ:** cluster membership/partition, queue leader/online quorum replicas, alarms, ready/unacked, producer confirms, consumer deliveries/ACK, DLQ, connections/channels, flow control.
3. **Application/business:** confirmed event IDs, processing latency p95/p99, unique commits, retry attempts, idempotency hits, downstream errors và oldest pending event age.

```mermaid
flowchart LR
    R1[Node A metrics] --> PROM[(Prometheus)]
    R2[Node B metrics] --> PROM
    R3[Node C metrics] --> PROM
    APP[Spring Boot / Micrometer] --> PROM
    PROBE[Synthetic publish-to-commit test] --> PROM
    PROM --> DASH[Grafana dashboards]
    PROM --> ALERT[Alertmanager / on-call]
```

RabbitMQ `rabbitmq_prometheus` plugin thường cung cấp endpoint metrics trên cổng `15692`. Scrape các nodes liên quan, chọn aggregated vs detailed/per-object metrics theo quy mô; không poll Management API theo mọi queue mỗi giây trên cluster lớn.

### Alert mẫu có ý nghĩa vận hành

| Alert | Điều kiện gợi ý | Hành động |
| --- | --- | --- |
| Node metrics target down | `up=0` kéo dài | Phân biệt exporter/network/node |
| Quorum queue critical mất majority | Queue specific, không phải chỉ TCP | Bảo vệ remaining replicas, phục hồi node/network |
| Disk free near watermark | Free space và trend tiến tới alarm | Giảm backlog/điều chỉnh capacity có kiểm soát |
| Memory alarm kéo dài | Broker flow control | Điều tra producers/consumers/resources |
| No consumer với backlog | `consumers=0` + `ready>0` + `for` | Kiểm tra Spring listener deployment |
| Pending age vượt SLO | Business ledger oldest event age | Điều tra throughput, downstream, DLQ |
| Confirm timeouts/returns | Tỷ lệ/outcome vượt ngưỡng | Kiểm tra routing, quorum, outbox |
| DLQ growth | Failed event IDs/age tăng | Phân loại lỗi, replay có dedup |
| Replica redundancy giảm | 2/3 thay vì 3/3 online | Hoãn maintenance tiếp theo |

**Cảnh báo là lời mời điều tra có điều kiện**, không phải trigger để restart node ngay. Khi 2/3 replicas còn majority, restart thêm một member có thể làm queue mất quorum.

## 23. Health probes: cần nhẹ, nhưng monitoring phải sâu

Kubernetes probes và production monitoring trả lời hai câu hỏi khác nhau:

- **Readiness/liveness/startup:** orchestrator có nên đưa traffic vào pod hoặc restart process không?
- **Monitoring/SLO:** cluster/queue/workflow có phục vụ đúng và an toàn dữ liệu không?

RabbitMQ Cluster Operator có lifecycle/probe defaults thay đổi theo phiên bản operator và RabbitMQ. Ví dụ các bản operator gần đây có **startup probe** dựa trên HTTP endpoint `/api/health/checks/reached-target-cluster-size` khi RabbitMQ đủ phiên bản hỗ trợ. **Không áp đặt một mẫu probe từ hướng dẫn cũ lên mọi version.**

Các nguyên tắc bền vững:

1. Ưu tiên dùng operator-supported defaults đã được kiểm thử.
2. Không biến `node-is-quorum-critical` thành liveness: một node quan trọng không nên bị restart.
3. Không yêu cầu mọi quorum queue khỏe trong readiness làm pod đầu tiên không thể start peers khác.
4. TCP readiness có thể đủ để điều phối đơn giản, nhưng **không đủ để kết luận workflow healthy**.
5. Cluster/quorum health và synthetic E2E nên đo **riêng** trong monitoring.
6. Phân biệt exporter failure với AMQP data plane failure.
7. Kiểm thử probes trong failover/rolling upgrades trước production.

## 24. Kubernetes production: dùng Operator và kiểm soát storage/placement

Một `RabbitmqCluster` custom resource **minh họa**:

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: RabbitmqCluster
metadata:
  name: orders-rmq
spec:
  replicas: 3
  resources:
    requests:
      cpu: "4"
      memory: "4Gi"
    limits:
      cpu: "6"
      memory: "8Gi"
  persistence:
    storage: "100Gi"
```

Đây **không phải một production manifest hoàn chỉnh**. Nó không cấu hình đầy đủ storage class, scheduling, topology spread, TLS, secrets, NetworkPolicy, monitoring, pod disruption budget, retention, backup hay organization policies. Cấu trúc CRD phải đối chiếu **phiên bản Operator thực sự cài**.

### Checklist Kubernetes

- Stateful pod identity ổn định, DNS/peer discovery hoạt động.
- Mỗi replica có PVC riêng và StorageClass cung cấp latency/durability phù hợp.
- Spread across AZs, node pools và anti-affinity theo failure model.
- PodDisruptionBudget và upgrade strategy giữ quorum.
- Resource requests/limits đủ headroom; quan sát OOMKilled và scheduler eviction.
- RBAC/Secrets/NetworkPolicy giới hạn quyền và connectivity.
- Operator quản lý cookies/certs/config theo cách đã thử; tránh hand-edit resources do operator sở hữu.
- Service endpoints cho applications rõ, readiness/probes không gây startup deadlock.
- Scrape metrics của **mọi pod** và có alerts cho missing targets.
- Backup/DR không dựa vào việc Kubernetes tự reschedule pod.
- PVC reclaim/retention policy được review; không delete CR/PVC không có recovery plan.

### Một sự cố thường thấy

Sau khi một pod bị reschedule, PVC bị tạo lại rỗng và node trở thành một thành viên mới thay vì phục hồi dữ liệu cũ. Nếu quorum đang 2/3, operator có thể cố đồng bộ lại nhiều logs; nếu đồng thời node khác restart, có thể mất majority. Vì vậy phải kiểm tra storage/identity/placement **trước** khi thử chaos restart.

## 25. VM hoặc bare metal: hệ điều hành là một phần của hệ thống

Đội vận hành VM cần xử lý các phần mà Kubernetes/managed service có thể che bớt:

| Tầng | Việc cần làm |
| --- | --- |
| OS/kernel | Patch management, time sync, user service không chạy root |
| Systemd | Restart policy có kiểm soát, `LimitNOFILE`, log rotation |
| Storage | Filesystem/mount bền vững và riêng biệt, fsync, SMART/IOPS |
| Networking | DNS, static addresses hoặc node names ổn định, firewall |
| Erlang/OTP | Version tương thích với RabbitMQ, distribution cookie |
| RabbitMQ | `rabbitmq.conf`, enabled plugins, cluster formation |
| Monitoring | Exporter, logs, metrics, health, alerts |
| Deployment | IaC/Ansible/Terraform tương ứng, canary/staged rollout |
| Security | OS access, certificates/secret rotation, backup ACL |
| DR | Recovery runbook, replacement host, node identity restore |

Không colocate RabbitMQ với database/storage-intensive services nếu có thể tránh; chúng cạnh tranh disk latency và RAM cache. Cần dự toán riêng cho peak, failover và node rebuild.

## 26. Thứ tự triển khai có thể lặp lại

```mermaid
flowchart TD
    REQ[Requirements: SLO/RPO/RTO/load] --> DESIGN[Architecture/queue types/failure domains]
    DESIGN --> INFRA[CPU/RAM/disk/network/DNS/TLS/secrets]
    INFRA --> BROKER[Pin versions + deploy RabbitMQ nodes]
    BROKER --> CLUSTER[Form cluster; verify members and quorum]
    CLUSTER --> TOPO[Apply reviewed definitions/policies]
    TOPO --> APP[Deploy Spring publishers/consumers]
    APP --> OBS[Metrics, alerts, logs, synthetic checks]
    OBS --> TEST[Load + fault + reconciliation tests]
    TEST --> GATE{Go-live gate passed?}
    GATE -->|No| FIX[Fix gap, retest] --> TEST
    GATE -->|Yes| PROD[Progressive traffic cutover]
```

Một runbook triển khai cần nêu **ai thực hiện**, **quyền truy cập nào**, **bằng chứng sau từng bước**, **thao tác rollback phù hợp** và **điểm dừng khi sai**.

### Giai đoạn 1 — Review thiết kế

- Phê duyệt SLO và data-loss/duplicate model.
- Chọn 1/3/5 nodes, quorum replica counts và queue types.
- Tính capacity theo peak, backlog, retention và site-loss.
- Chuẩn bị sơ đồ mạng, DNS, TLS/secret provisioning.
- Review topology/permissions, version compatibility, DR contract.
- Xác định on-call và log/metrics retention.

### Giai đoạn 2 — Provision hạ tầng và secrets

- Allocate node disks/PVC riêng, anti-affinity/AZ spread.
- Cấp CA/certs, app users và Erlang cookie từ secret manager.
- Pin RabbitMQ/Erlang/operator versions.
- Cấu hình ports/firewall, cluster formation, resource limits.
- Kiểm tra OS/container effective file descriptor limits.
- Không mở Management/distribution ports ra Internet.

### Giai đoạn 3 — Khởi động và xác minh cluster

```bash
# Read-only diagnostics trên node/identity được cấp quyền.
rabbitmq-diagnostics -q ping
rabbitmq-diagnostics -q status
rabbitmq-diagnostics -q listeners
rabbitmq-diagnostics -q alarms
rabbitmqctl cluster_status
```

Các lệnh CLI dùng cookie/Erlang distribution; nếu CLI fail, không tự suy ra client AMQP thất bại. Với quorum queues, cần kiểm tra membership/leader **sau khi topology được tạo**.

### Giai đoạn 4 — Apply topology và ứng dụng

- Import definitions/provision queues/exchanges/bindings/policies.
- Validate queue type/durability và binding routing.
- Validate user permissions/AMQPS từ client test.
- Deploy producer có confirms/returns/outbox.
- Deploy consumer có ACK-after-commit, retry/DLQ/idempotency.
- Thử message round trip và đối soát business IDs.

### Giai đoạn 5 — Đo, diễn tập và cutover

- Đo benchmark đủ peak, burst, backlog drain.
- Thử mất một node, reconnect, quorum leader election.
- Thử DB outage, consumer kill, retry/DLQ, publisher timeout.
- Xác minh metrics/alerts, on-call và runbook.
- Thực hiện traffic cutover từng bước, có rollback và reconciliation.

## 27. Nâng cấp RabbitMQ không giống rebuild image lab

Trong lab, có thể `docker pull` rồi chạy lại. Trong production, RabbitMQ/Erlang upgrades ảnh hưởng:

- Compatibility matrix của RabbitMQ/Erlang/client/plugins/operator.
- Khả năng mixed-version cluster khi rolling upgrades theo **quy tắc hỗ trợ cụ thể**.
- Queue/metadata migration và feature flags.
- Quorum queue leader changes, reconnect và confirm timeouts.
- Cluster partition handling, startup sequence.
- Downgrade/rollback limitations với dữ liệu đã migrate.
- TLS/plugins/config changes và settings không còn hỗ trợ.
- Thay đổi mặc định (ví dụ queue durability/limits/probe behavior giữa releases).

### Quy trình nâng cấp tối thiểu

1. Chọn phiên bản mục tiêu **có support và tương thích**.
2. Đọc chính thức release notes/breaking changes, thử với cấu hình production trên staging.
3. Backup definitions và chuẩn bị DR/rollback decision tree.
4. Kiểm tra tất cả quorum queues có đủ redundancy và node được tắt không quorum-critical.
5. Giảm tải nếu cần, theo dõi publisher confirms/ACK và app reconnections.
6. Upgrade từng node theo trình tự hỗ trợ, chờ cluster/quorum ổn định giữa các bước.
7. Kiểm tra feature flags/version support theo tài liệu của release.
8. Kiểm tra queue leader/replicas, resource alarms, endpoints, metrics và business SLO.
9. Nếu fail, dùng **recovery plan hợp lệ** cho version; không giả định có thể downgrade dữ liệu tùy ý.
10. Lưu change log và kết quả post-upgrade.

**Không chạy nâng cấp nhiều nodes cùng lúc** khi queue đang chỉ còn 2/3 members online, vì có thể làm mất majority.

## 28. Backup và DR: definitions không phải message store

RabbitMQ có **hai nhóm dữ liệu** quan trọng:

| Loại | Gồm | Cách bảo vệ |
| --- | --- | --- |
| **Definitions** | Users, vhosts, exchanges, queues, bindings, policies, runtime parameters | Export JSON, sanitize/bảo vệ secrets, versioned provisioning |
| **Message store** | Messages trong classic/quorum/stream storage | Queue replication trong cluster, storage/DR strategy và restore drill |

RabbitMQ docs cảnh báo **không sao chép message store của node đang chạy một cách tùy tiện**; backup có thể thiếu nhất quán. Để backup disk state phải tuân thủ quy trình quiesce/stop được hỗ trợ và yêu cầu node identity; với quorum queues/streams, restore raw data còn có ràng buộc tên node và cluster membership.

### Backup definitions

```bash
# Ghi file vào vị trí backup riêng có quyền bảo vệ.
rabbitmqctl export_definitions /secure/backup/orders-definitions.json
```

**File này có thể chứa password hashes**, phải quản lý như dữ liệu nhạy cảm. Nó có thể giúp dựng lại topology, **không khôi phục các message chưa xử lý** nếu chỉ có JSON definitions.

### DR phải định nghĩa độc lập với HA

- **HA nội cụm:** còn majority khi một node hỏng trong phạm vi failure domains.
- **Backup/restore:** tạo và phục hồi bản dữ liệu được bảo vệ theo quy trình.
- **DR giữa region/site:** một cluster khác hoặc chiến lược replication/migration phù hợp.
- **Application data safety:** transactional outbox, event ledger, idempotency, replays.

Một cluster ba nodes cùng một vùng có thể sống sót qua một VM failure nhưng **không chắc** sống sót khi toàn vùng gặp sự cố. Nếu RPO/RTO yêu cầu bảo vệ site-level outage, cần kiến trúc DR riêng và diễn tập đã đo được.

## 29. Load test và fault injection: proof trước go-live

| Kiểm thử | Cách thực hiện trong **lab/staging** | Điều cần chứng minh |
| --- | --- | --- |
| Peak publish | Tạo traffic đúng size/distribution | Confirm latency/throughput trong SLO |
| Backlog burst | Pause consumer trong thời gian giới hạn | Disk headroom, alarms, drain time |
| Large message | Gửi p99 payload, verify guards | Không làm broker OOM, đúng message limit |
| Consumer crash trước ACK | Kill listener sau delivery | Redelivery và idempotent business effect |
| Consumer crash sau DB commit trước ACK | Hook/barrier test | Không double-charge |
| Publisher confirm timeout | Break network khi publish | Outbox + `IN_DOUBT`/retry same event ID |
| Unroutable publish | Test binding sai với mandatory | Returned được nhận và alert |
| Quorum leader failure | Stop one node | Leader failover và majority availability |
| Mất hai replicas | Stop trên test cluster | Bảo vệ dữ liệu, không commit khi thiếu majority |
| Disk alarm | Giới hạn resources lab có kiểm soát | Alert/flow control, không mất dữ liệu do purge |
| Memory pressure | Tạo tải theo budget | Alarm và backpressure đúng |
| Network partition | Isolate one node trong lab | Recover/quorum semantics, không reset mù |
| Credential rotation | Rotate app secret/cert | Reconnect, zero/controlled downtime |
| Operator reschedule | Move pod, giữ PVC | Identity và data preserved |
| Upgrade/rollback | Test supported path | Cluster/quorum/client recovered |
| DR restore | Dựng cluster phục hồi | RTO/RPO thực và event reconciliation |

**Không chạy chaos test lên production hoặc cluster dùng chung** chỉ vì tài liệu yêu cầu. Mọi thử nghiệm phá hoại phải được cấp phép, có fault scope và recovery plan.

### Tiêu chí test quan trọng

Không chỉ đếm số messages queue còn. Phải có **producer event IDs**, kết quả confirm, consumer committed IDs, duplicate IDs, retry/DLQ và business latency. Khi confirm timeout, message có thể đã được broker ghi; kết quả đúng ban đầu là **unknown/in-doubt**, không phải mất chắc chắn.

## 30. Monitoring khác health endpoint

```mermaid
flowchart TB
    L[AMQP TCP port open] --> N[Node runtime reachable]
    N --> CL[Cluster membership]
    CL --> QQ[Queue quorum / replicas healthy]
    QQ --> P[Publisher confirm + routing]
    P --> C[Consumer ACK after business commit]
    C --> SLO[End-to-end SLO met]
```

Sơ đồ cho thấy những **tầng bằng chứng cần quan sát**, không phải một điều kiện logic tuyệt đối. TCP port có thể mở trong khi queue thiếu quorum; Management API có thể lỗi nhưng AMQP vẫn hoạt động; business database có thể lỗi dù broker hoàn toàn khỏe.

### Health check tối thiểu

```bash
rabbitmq-diagnostics -q ping
rabbitmq-diagnostics -q check_running
rabbitmq-diagnostics -q check_local_alarms
rabbitmqctl cluster_status

# Với một quorum queue quan trọng đã được provision:
rabbitmq-queues quorum_status -p orders orders.created.q
```

Các checks sâu như `check_if_node_is_quorum_critical` phục vụ đánh giá maintenance safety, **không phải liveness probe để restart node**.

Cần thêm **synthetic end-to-end test** với queue riêng: publish unique event, nhận confirm, consume, commit test state, ACK và đo latency. Đừng cho probe side effects đi vào queue nghiệp vụ chứa đơn hàng thật.

## 31. Runbook: broker còn chạy nhưng publish bị chậm

Tình huống: Java publisher nhận nhiều confirm timeouts, RabbitMQ Management UI vẫn mở.

### Bước 1 — Tách tầng lỗi

- TCP/TLS/AMQP login có pass không?
- Quorum queue đích có leader và majority online không?
- Node có memory/disk alarm hoặc flow control không?
- Destination exchange/binding có đúng không, mandatory returns?
- Publisher confirm futures/callbacks có bị backlog vì application thread pool không?
- Có deploy, cert/network policy change mới không?

### Bước 2 — Xem các bằng chứng

```bash
rabbitmq-diagnostics -q alarms
rabbitmqctl cluster_status
rabbitmq-queues quorum_status -p orders orders.created.q
```

So metrics publish/confirm p99, disk I/O, network, node memory. Nếu mất quorum, **không restart tiếp node còn giữ majority**. Nếu disk pressure, không purge queue chứa event chưa đối soát.

### Bước 3 — Khôi phục

Khôi phục network/queue members, tăng disk capacity hoặc điều chỉnh tải theo diagnosis. Producer giữ các attempt `IN_DOUBT` trong outbox, retry cùng event ID, consumer idempotent. Chỉ kết luận đã xử lý khi business ledger và SLO phục hồi.

## 32. Runbook: consumer không theo kịp và DLQ tăng

Tình huống: `orders.created.q` ready tăng, consumers=12 nhưng ACK rate không tăng.

### Kiểm tra

1. `messages_ready`, `messages_unacknowledged` và consumer capacity.
2. Prefetch/concurrency thực tế (không chỉ YAML) và trạng thái active consumers.
3. Business processing p95/p99, DB pool wait, HTTP downstream errors.
4. Redelivery/requeue/DLQ rates; schema errors.
5. Node/quorum leader, disk/memory alarm.
6. Dữ liệu ở retry queue, DLQ, business ledger.

### Hành động

- Nếu app không subscribe: sửa deployment/permission/topology.
- Nếu DB nghẽn: tối ưu DB, giới hạn concurrency, backpressure thay vì nhân vô hạn workers.
- Nếu lỗi permanent: bounded retry + DLQ, sửa schema trước replay.
- Nếu còn headroom: tăng consumers/prefetch từng nấc và đo lại.
- Đối soát unique business event IDs, không chỉ số queue ready giảm.

### Điều tuyệt đối tránh

- Đổi sang `autoAck=true` để queue depth giảm nhanh.
- Nuốt exception trong listener rồi return thành công.
- Purge DLQ để làm dashboard xanh.
- Requeue vô hạn poison messages.
- Restart đồng thời các broker nodes đang giữ quorum.

## 33. Checklist go-live: không được bỏ qua

Một ví dụ checklist có thể đánh dấu khi team có **bằng chứng cụ thể**:

### A. Kiến trúc và dữ liệu

- [ ] SLO/RPO/RTO, failure model và owner được phê duyệt.
- [ ] Queue types, replicas/placement và event schema/TTL/retry/DLQ được ghi lại.
- [ ] Mọi queue critical có leader/majority và data safety được thử khi mất một node.
- [ ] Có chiến lược tránh duplicate business effects.
- [ ] Có ước lượng storage/backlog/retention/peak và failover headroom.

### B. Hạ tầng và bảo mật

- [ ] RabbitMQ/Erlang/operator/client versions được pin và kiểm tra compatibility.
- [ ] Mỗi node có data directory/PVC riêng, durable, đã test restart/re-schedule.
- [ ] CPU/RAM/disk/network/file descriptors được sizing và giám sát.
- [ ] Erlang cookie được provision an toàn và giống nhau trong cluster.
- [ ] AMQPS/TLS certificate/CA/hostname verification hoạt động.
- [ ] Không dùng `guest`, service identities được least privilege.
- [ ] Management/metrics/distribution ports bị giới hạn network.
- [ ] Secret rotation và certificate expiry alerts đã được chuẩn bị.

### C. Reliability và ứng dụng

- [ ] Producer dùng publisher confirms, mandatory returns và xử lý `IN_DOUBT`.
- [ ] Outbox hoặc cơ chế tương đương xử lý transaction/publish gap.
- [ ] Consumer ACK đúng thời điểm sau business commit.
- [ ] Idempotency key/unique constraint đã test khi redelivery.
- [ ] Retry bounded, DLQ có route đúng và có runbook xử lý.
- [ ] Topology as code; production app không tự tạo resources ngoài scope.
- [ ] Consumer concurrency/prefetch được benchmark với downstream capacity.

### D. Vận hành

- [ ] Prometheus scrape mọi nodes, Grafana dashboards có queue/cluster/app layers.
- [ ] Alerts có owner, threshold/`for` và runbook.
- [ ] Có backup definitions được bảo vệ và DR/restore drill.
- [ ] Đã chạy load test/chaos test trong staging tương đương.
- [ ] Có rolling upgrade/rollback plan dựa trên compatibility hỗ trợ.
- [ ] Có on-call/escalation và phương án incident communication.
- [ ] Có traffic cutover/canary/rollback cùng event reconciliation.
- [ ] Team đã kiểm tra application business SLO sau failover.

**Một dấu ✓ chỉ có ý nghĩa khi gắn với evidence**: dashboard link, test run ID, command output không lộ secret, change request và người phê duyệt.

## 34. Mẫu bảng nghiệm thu triển khai

| Điều kiện | Bằng chứng cần đính kèm | Trách nhiệm | PASS khi |
| --- | --- | --- | --- |
| TLS end-to-end | Test kết nối hostname + CA + cert expiry | Security/Platform | Client không bypass verify |
| Storage bền vững | Pod restart + PVC state | Platform | Dữ liệu/identity bảo toàn |
| Quorum HA | Kill follower/leader test | Platform | Đạt SLO trong fault model |
| Publisher reliability | Confirm/return/in-doubt test | App team | Không đánh dấu success sớm |
| Consumer idempotency | Kill sau DB COMMIT trước ACK | App team | Một business effect |
| Topology | Export/inspect queue type/bindings/policies | App + Platform | Đúng contract |
| Limits | Load/burst/backlog test | SRE | Không OOM, có alarm/headroom |
| Monitoring | Mất node, no-consumers, DLQ scenarios | SRE/On-call | Alert đúng, runbook sử dụng được |
| DR | Restore drill và thời gian thực tế | Platform/DBA | RTO/RPO đạt |
| Cutover | Event ledger reconciliation | Product/App team | Không có logical IDs chưa giải thích |

Không chấp nhận mục “DR PASS” khi chỉ chứng minh export definitions JSON. Chưa kiểm tra messages/business state thì chưa kiểm tra data recovery.

## 35. Bài thực hành: chuyển một lab RabbitMQ thành production-like staging

**Bối cảnh:** nhóm có RabbitMQ một container và Spring Boot publisher/consumer dùng queue `orders.created.q`. Mục tiêu không phải tạo “production thật” trên laptop, mà viết được kiến trúc, cấu hình, test plan và evidence cho staging có failure model.

### Phần A — Khảo sát lab

1. Ghi container image, RabbitMQ/Erlang version và node name.
2. Ghi queue/exchange/bindings hiện có; xác định queue type và durable flags.
3. Ghi đường đi message và ACK semantics.
4. Xác định application credentials, port, TLS hiện có.
5. Kiểm tra volume/data directory hiện tại.
6. Mô tả những điều mất đi khi container bị xóa và tạo mới.

### Phần B — Thiết kế production target

1. Đặt SLO xử lý 99,9% events dưới một deadline cụ thể.
2. Chọn ba nodes trải trên ba failure domains, quorum queues ba replicas nếu business yêu cầu.
3. Ước tính peak, payload bytes, backlog trong 30 phút consumer outage.
4. Thiết kế storage, cookie, TLS, NetworkPolicy/firewall và account permissions.
5. Viết topology/policy contract và DLQ retention.
6. Lựa chọn VM hoặc Operator; ghi version và owner.

### Phần C — Reliability code

1. Spring publisher dùng correlated confirms và mandatory returns.
2. Producer lưu event ID/outbox trước publish.
3. Spring consumer ACK sau transaction commit và có idempotency.
4. Retry bounded và DLQ; test bad schema, DB outage.
5. Đo business latency và outcome metrics.
6. Không dùng default `guest` hoặc hardcoded credentials.

### Phần D — Fault injection trên staging

1. Dừng một node, kiểm tra cluster/quorum online.
2. Dừng consumer, gửi burst nhỏ, đo backlog và disk headroom.
3. Kill consumer sau business COMMIT trước ACK, xác minh dedup.
4. Ngắt kết nối producer quanh confirm, xử lý `IN_DOUBT`.
5. Gây unroutable publish trên test exchange, đo mandatory return.
6. Thử restart/reschedule node giữ volume.
7. Thử app secret rotation/certificate replacement theo runbook.
8. Chạy restore drill riêng với definitions và data strategy.

### Phần E — Tổng kết

- Chụp kết quả cluster/quorum health, Publisher confirms/returns và queue state.
- Lưu histogram business latency và drain time.
- Chứng minh không double business effect trong các duplicate cases.
- Ghi root cause nếu test thất bại và action để sửa.
- Tạo go-live gate có owner/runbook và các outstanding risks.
- Chỉ đưa traffic thật khi các failure scenarios trong SLO đã PASS.

### Tiêu chí đạt

Bài được coi hoàn tất khi nhóm chứng minh **môi trường production-like có hành vi vận hành khác lab**: secret/tài nguyên/bảo vệ dữ liệu rõ ràng, failover/quorum được kiểm chứng, producer/consumer tin cậy, monitoring và recovery được thử chứ không chỉ screenshot Management UI.

## 36. Câu hỏi tự kiểm tra

1. Vì sao một Docker container chạy được không đồng nghĩa production-ready?
2. Mục tiêu RPO khác RTO như thế nào?
3. Ba broker nodes có bảo đảm mọi queue replicated ba lần không?
4. Durable classic queue khác quorum queue về khả năng chịu lỗi node ra sao?
5. Quorum queue ba replicas cần majority bao nhiêu?
6. Khi quorum queue còn 2/3 members online, tại sao phải cẩn thận trước rolling restart?
7. Vì sao mỗi RabbitMQ node cần data directory riêng?
8. Tại sao `emptyDir` có thể làm quorum recovery tốn kém/nguy hiểm?
9. Những tài nguyên nào cần sizing ngoài CPU và RAM?
10. RabbitMQ default disk free threshold của lab có phù hợp production không?
11. Vì sao memory high watermark quá cao có thể làm hiệu năng giảm?
12. File descriptor limit liên hệ gì với connections/channels/queues?
13. Những port nào chỉ nên mở cho RabbitMQ peers?
14. AMQPS TLS có tự mã hóa inter-node Erlang distribution không?
15. Erlang cookie có liên quan user/password Spring Boot không?
16. Vì sao không mở remote login cho `guest`?
17. Vhost có cách ly vật lý CPU/disk giữa tenants không?
18. Khi app thiếu `configure` nhưng Spring auto-declare queue, điều gì có thể xảy ra?
19. `queue durable=true` có tự tạo nhiều replicas không?
20. Vì sao không thể đổi `x-queue-type` của queue đã tồn tại bằng code?
21. Export definitions có chứa message payload không?
22. Sao lưu raw message store của node đang chạy có an toàn không?
23. Transactional outbox xử lý gap nào và vì sao vẫn cần idempotency?
24. Publisher confirm timeout có nghĩa chắc chắn message chưa vào broker không?
25. Mandatory returns giúp phát hiện điều gì mà confirm ACK không tự phát hiện?
26. Spring `AcknowledgeMode.AUTO` khác AMQP `autoAck=true` thế nào?
27. Vì sao queue ready=0 không đảm bảo business events đã được commit?
28. Khi DLQ tăng, vì sao không nên purge để alert biến mất?
29. Vì sao chỉ nhìn AMQP TCP port không đủ để đánh giá quorum?
30. Operator probes có nên đòi mọi queues healthy để pod Ready không?
31. Những bước nào trong rolling upgrades cần bảo vệ quorum?
32. Tại sao DR site-level khác HA một cluster?
33. Load test cần có những chỉ số ngoài messages/s?
34. Khi mất một node, vì sao cần đối soát producer events và consumer commits?
35. Những artifact nào là bằng chứng go-live có trách nhiệm?

## 37. Ghi nhớ

**Production RabbitMQ không phải lab có thêm ba containers.** Môi trường thật cần bắt đầu từ **SLO/RPO/RTO và failure model**, rồi thiết kế đúng queue types, quorum replica placement, storage bền vững, resources, networking, TLS, secrets, permissions và governance cho topology. **Cluster membership, quorum queue replication, backup/restore và DR là bốn khái niệm khác nhau.**

Để bảo vệ messages, **producer** cần confirms/returns và outbox cho publish gap; **consumer** cần ACK sau business commit, retry/DLQ có giới hạn và idempotency. Cả hai vẫn phải xử lý reconnect, timeout và duplicate. Đừng lấy một `convertAndSend` trả về, một AMQP TCP port mở hoặc một `cluster_status` có ba nodes làm bằng chứng giao dịch nghiệp vụ đã hoàn tất.

Để go-live an toàn, phải có **metrics + alerts + runbooks + load/fault tests + restore drills**. Các cấu hình mặc định chỉ là điểm xuất phát; sizing và policy cần đo trên workload/phiên bản thực. Khi incident xảy ra, **bảo vệ dữ liệu/quorum trước**, không purge queue, xóa PVC, reset node hay restart đồng thời chỉ để dashboard chuyển xanh. Kết thúc bằng **đối soát logical event IDs và business SLO**, không chỉ bằng việc broker hoạt động lại.

## Tài liệu tham khảo chính thức

- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist)
- [RabbitMQ — Clustering](https://www.rabbitmq.com/docs/clustering)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues)
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams)
- [RabbitMQ — Authentication and Authorization](https://www.rabbitmq.com/docs/access-control)
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl)
- [RabbitMQ — Networking](https://www.rabbitmq.com/docs/networking)
- [RabbitMQ — Configuration](https://www.rabbitmq.com/docs/configure)
- [RabbitMQ — Configurable Limits](https://www.rabbitmq.com/docs/limits)
- [RabbitMQ — Schema Definition Export and Import](https://www.rabbitmq.com/docs/definitions)
- [RabbitMQ — Backup and Restore](https://www.rabbitmq.com/docs/backup)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — RabbitMQ Cluster Kubernetes Operator](https://www.rabbitmq.com/kubernetes/operator/using-operator)
- [RabbitMQ — Upgrading](https://www.rabbitmq.com/docs/upgrade)
- [Spring Boot — AMQP (RabbitMQ)](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/)
- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
