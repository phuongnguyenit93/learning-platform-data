# Lập kế hoạch sao lưu, khôi phục và kiểm chứng RPO, RTO trong RabbitMQ

Giả sử hệ thống **orders** dùng RabbitMQ để gửi sự kiện `order.created` từ Java/Spring Boot đến dịch vụ thanh toán và kho hàng. Lúc 10:00, một sai sót vận hành xóa nhầm queue; bản sao lưu gần nhất được tạo lúc 09:30, còn consumer đã xử lý hàng nghìn message sau thời điểm sao lưu. Có thể import lại queue từ `definitions.json` trong vài phút, nhưng **những message đã biến mất không tự quay lại**. Nếu khôi phục toàn bộ disk của RabbitMQ từ 09:30, một số message đã được xử lý xong ở hệ thống khác lại có thể xuất hiện, gây **xử lý trùng**.

Vấn đề này cần hai câu trả lời **độc lập**: “Chúng ta cho phép mất bao nhiêu dữ liệu?” (**RPO**) và “Mất bao lâu để dịch vụ phục hồi?” (**RTO**). Không thể suy ra cả hai từ việc volume được đánh dấu persistent, cluster có ba node, hay file backup có tồn tại. Cần xác định **phạm vi dữ liệu**, **kỹ thuật bảo vệ**, **runbook khôi phục**, **thời điểm ghi nhận**, **đối soát bằng event ID** và **bằng chứng diễn tập thực tế**.

Bài thuộc chương **Vận hành và nâng cấp** của module RabbitMQ. Nội dung dùng các ví dụ RabbitMQ 4.x, quorum/classic queues, streams, AMQP 0-9-1 với Java Client hoặc Spring AMQP, Docker/Kubernetes và hệ thống quan sát. Các lệnh backup/restore có nguy cơ gây mất dữ liệu chỉ là **mẫu dành cho môi trường diễn tập cô lập**, không phải khuyến nghị thực thi trực tiếp trên production. Luôn xác nhận tài liệu của chính phiên bản RabbitMQ đang vận hành.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích RPO, RTO, MTD/MTPD và phân biệt **mục tiêu** với **giá trị đã đo**.
2. Phân loại backup RabbitMQ thành **definitions/topology**, **node message stores**, **application event/outbox** và **hạ tầng/secrets**.
3. Phân biệt khả năng chịu lỗi của **quorum queue** với backup có thể đưa dữ liệu về một thời điểm trước đó.
4. Nhận diện sự khác biệt giữa **classic queue**, **quorum queue**, **stream**, TTL/DLX và dữ liệu đã ACK bởi consumer.
5. Lựa chọn giữa export definitions, backup lạnh node/cluster, snapshot nhất quán, retained event journal và standby cluster.
6. Viết chính sách backup có tần suất, retention, mã hóa, phân quyền, kiểm tra tính toàn vẹn, lưu ở failure domain khác.
7. Thiết kế runbook restore giữ đúng **Erlang nodename**, volume và version/metadata tương thích.
8. Xác định một sự cố là **restart**, **node failure**, **cluster failure**, **xóa topology nhầm** hay **region loss**, tránh áp dụng sai biện pháp.
9. Ghi nhận mốc thời gian sự cố, phát hiện, quyết định, recovery và **business readiness** để tính RTO.
10. Đo RPO bằng **logical event IDs và mốc publisher confirm/business commit**, không chỉ so queue depth.
11. Lập bài tập diễn tập chống mất message, chống duplicate và phục hồi consumer/producer với Java hoặc Spring AMQP.
12. Thiết kế checklist go/no-go, người chịu trách nhiệm, stop conditions và báo cáo sau diễn tập.

## 2. Khái niệm RPO, RTO và những mốc thời gian

### 2.1. Recovery Point Objective (RPO)

**RPO** là mức dữ liệu có thể mất tối đa được **chấp nhận theo yêu cầu nghiệp vụ** khi cần khôi phục. Thường diễn đạt bằng thời gian, ví dụ “RPO ≤ 5 phút”, nhưng trên hệ thống message còn phải nói rõ **những event nào nằm trong phạm vi bảo vệ**.

```text
Sự cố tại 10:00:00
Recovery point được chứng minh: 09:57:00
Độ cũ của điểm khôi phục: 3 phút

RPO yêu cầu: 5 phút  -> trường hợp này đạt về độ cũ điểm dữ liệu
RPO yêu cầu: 1 phút  -> trường hợp này không đạt
```

**Nhưng chưa đủ:** Nếu có message được publisher-confirmed lúc 09:56:00 mà vì một tuyến sai nó không nằm trong backup, việc tính “3 phút” không chứng minh đạt hợp đồng dữ liệu. Nên thiết lập **RPO theo event consistency**: message nào được coi là **đã được hệ thống chấp nhận**, message nào có thể tái tạo từ outbox/journal, message nào đã hoàn tất nghiệp vụ.

### 2.2. Recovery Time Objective (RTO)

**RTO** là thời gian tối đa hệ thống được phép **không cung cấp chức năng theo SLO** sau sự cố. RTO bắt đầu từ mốc được hợp đồng chọn (thường **thời điểm dịch vụ bị gián đoạn**, không phải lúc đội on-call biết đến), kết thúc khi **tiêu chí phục hồi nghiệp vụ thực sự đạt**.

```text
10:00:00  Ứng dụng không còn publish/consume thành công
10:02:00  Monitoring phát hiện
10:06:00  On-call bắt đầu xử lý
10:12:00  Khôi phục broker/PVC
10:17:00  RabbitMQ process Running, cluster_status OK
10:23:00  Producer confirm + consumer business commit ổn định

Measured RTO theo mốc outage→business healthy = 23 phút
Detection delay = 2 phút
Human response = 4 phút sau detection
```

**Không dừng đồng hồ RTO ở trạng thái Pod `Running` hoặc port 5672 mở** nếu queue chưa có quorum, producer chưa nhận confirms hoặc consumer chưa commit database. Nếu SLO yêu cầu xử lý backlog trong RTO thì điểm kết thúc phải thêm điều kiện **backlog đã được xử lý**; nếu không, ghi **service restoration** và **catch-up completion** thành hai mốc riêng.

### 2.3. Các đại lượng không được đánh đồng

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **RPO objective** | Mức mất dữ liệu tối đa có thể chấp nhận | ≤ 5 phút |
| **Measured recovery point** | Mốc dữ liệu được đối soát là còn/khôi phục được | Đến event ở 09:58:30 |
| **Actual data loss** | Những logical events đã chấp nhận nhưng không có đường phục hồi | 12 IDs chưa tìm thấy |
| **RTO objective** | Thời gian gián đoạn tối đa được chấp nhận | ≤ 20 phút |
| **Measured RTO** | Từ outage đến business ready theo test | 18 phút |
| **MTD/MTPD** | Mức gián đoạn tối đa nghiệp vụ có thể chịu | 2 giờ trước khi thiệt hại không chấp nhận |
| **Detection time** | Từ outage đến alert/phát hiện | 30 giây |
| **Response time** | Từ phát hiện tới bắt đầu xử lý | 4 phút |
| **Catch-up time** | Từ business service trở lại tới backlog được xử lý hết | Thêm 15 phút |

Các con số đều **minh họa**. Hợp đồng RTO/RPO phải ghi rõ múi giờ UTC, cách gắn timestamp, event source of truth, phạm vi queues/vhosts và tình huống được loại trừ.

### 2.4. Timeline kiểm chứng độc lập

```mermaid
timeline
    title Một buổi diễn tập DR giả định
    09:50 : Snapshot/backup đã xác minh
    09:57 : Event cuối còn trong bản sao dữ liệu được phục hồi
    10:00 : Bắt đầu sự cố
    10:02 : Alert được kích hoạt
    10:06 : On-call nhận nhiệm vụ
    10:12 : Restore dữ liệu hoàn tất
    10:17 : Broker báo Running
    10:23 : Publish-confirm và business-consume OK
    10:38 : Backlog phục hồi xong
```

Giữa `10:17` và `10:23` hệ thống **chưa đạt điều kiện RTO** nếu điều kiện yêu cầu giao dịch mới phải hoạt động. Nếu tất cả dữ liệu có thể replay đầy đủ từ outbox, **mức mất logical event có thể là 0** dù snapshot broker cũ hơn ba phút; nhưng phải **chứng minh replay không thiếu ID**, không tự tuyên bố RPO=0.

## 3. Xác định đối tượng cần bảo vệ: dữ liệu của broker không phải toàn bộ dữ liệu nghiệp vụ

Một RabbitMQ node có một data directory gồm **definitions** và **message stores**. Trong cluster, mỗi node có metadata definitions; message bytes của classic/quorum/streams lưu ở member/leader tương ứng tùy queue type. Producer/consumer lại có thể duy trì những dữ liệu quyết định tính đúng đắn ở **database hoặc event log bên ngoài RabbitMQ**.

```mermaid
flowchart LR
    DB[("Orders database<br/>outbox table")] --> PUB["Publisher<br/>messageId=E1"]
    PUB -->|confirm| EX{{"orders.events"}}
    EX --> QQ[("RabbitMQ quorum queue<br/>replicated members")]
    QQ --> CON["Consumer<br/>manual ack"]
    CON --> BDB[("Billing DB<br/>inbox + business state")]
    DEF["Definitions backup<br/>vhosts, users, queue names"] -. "khôi phục topology" .-> EX
    SNAP["Stopped-node/cluster backup<br/>node data directory"] -. "khôi phục point-in-time" .-> QQ
    DB -. "replay event E1" .-> PUB
```

### 3.1. Bốn nhóm dữ liệu

| Nhóm | Nội dung | Có trong export definitions JSON? | Có thể khôi phục thế nào? |
| --- | --- | :---: | --- |
| **Topology/definitions** | Users, vhosts, permissions, exchanges, queues, bindings, policies, runtime parameters | **Có** | Import JSON, IaC |
| **Message stores** | Message chưa consume và dữ liệu queue/stream ở node | **Không** | Offline node/cluster data backup hoặc replay từ nguồn ngoài |
| **Ứng dụng** | Transactional outbox, business orders, inbox dedupe, consumer checkpoints | **Không** | Database backup/PITR và application DR riêng |
| **Môi trường** | Erlang cookie, TLS certs, secrets, PVC mapping, DNS, image/version/config | Không đầy đủ | GitOps/IaC + secret backups + inventories |

Không nhất thiết mọi thứ phải sao lưu **bằng cùng một công cụ**. Ví dụ definitions export phù hợp với topology; outbox/PITR phù hợp replay những logical events; data directory backup phù hợp trường hợp cần giữ message backlog trong node. Tuy nhiên, những bản backup **phải có mốc logic phối hợp** nếu muốn khôi phục nhất quán toàn bộ workflow.

### 3.2. Dữ liệu “đã mất khỏi queue” không nhất thiết là mất nghiệp vụ

Khi consumer đã `basicAck`, message có thể được gỡ khỏi queue. Một snapshot broker trước thời điểm ACK có thể **làm message quay lại**, còn snapshot sau ACK có thể **không còn message**. Cả hai trường hợp phải được đánh giá cùng **business commit** ở database consumer.

| Tình huống | Khả năng sau restore | Điều cần bảo vệ |
| --- | --- | --- |
| Publisher confirmed, chưa consumer ACK | Message nên còn trong queue/replay path theo RPO | Không mất committed event |
| Consumer đã cập nhật DB, RabbitMQ chưa ghi nhận ACK | Redelivery/duplicate có thể xảy ra | Inbox/unique eventId |
| Consumer ACK trước khi DB commit | Có thể mất message mà business effect chưa có | Sửa transaction/ack ordering |
| Broker restore từ mốc cũ | Message đã xử lý có thể xuất hiện lại | Idempotent consumer + đối soát |
| Broker có queue nhưng lost producer-side unconfirmed attempt | Trạng thái publish chưa rõ | Outbox/attempt audit + retry |

**Quy tắc:** RPO thực tế của **một business flow** không thể được tính chính xác chỉ từ queue count hoặc tuổi snapshot RabbitMQ. Cần một **nguồn xác thực logical event IDs**, audit publish/confirm/replay và record business commit.

## 4. Phân tầng sự cố trước khi chọn backup hoặc khôi phục

Không phải sự cố nào cũng cần **restore disk backup**. Nhiều lỗi có phương án phục hồi nhanh hơn, ít gây mất/trùng dữ liệu hơn.

| Loại sự cố | Ví dụ | Phản ứng ưu tiên | Có cần restore backup? |
| --- | --- | --- | --- |
| **Client failure** | Java publisher/consumer restart | Reconnect, retry/idempotency | Thường không |
| **Broker process restart** | Container/Pod bị kill, PV còn | Khởi động lại với cùng node name/PVC | Thường không |
| **Một node quorum mất** | Cluster 3 member còn 2 | Failover/quorum recovery, đưa member cũ trở lại | Thường không |
| **Quorum mất đa số** | 2/3 members không truy cập được | Khôi phục network/nodes còn data; không reset bừa | Có thể, nếu không lấy lại majority |
| **Xóa nhầm queue/vhost** | Admin script sai | Stop writers, khôi phục topology và replay/message backup | Có thể |
| **Xóa PV/disk vĩnh viễn** | Cloud volume bị delete | Restore backup hoặc rebuild member từ peers còn quorum | Có thể |
| **Mất cả vùng/cluster** | Region outage | DR standby/restore/replay, chuyển traffic có fencing | **Có** nếu không có standby hoàn chỉnh |
| **Message dữ liệu sai hoặc độc hại** | Producer publish schema sai | Quarantine/fix/replay; không restore toàn broker mù quáng | Thường không |

**Không chạy** `rabbitmqctl reset`, `force_reset`, `forget_cluster_node` hoặc xóa PVC khi chưa phân loại: những thao tác này có thể xóa trạng thái node còn cứu được hoặc làm mất quorum. RTO tốt là chọn **biện pháp ít phá hủy nhất đủ phục hồi business SLO**, không phải áp dụng “restore mọi thứ” khi thấy một alert.

## 5. BIA: biến yêu cầu nghiệp vụ thành RPO/RTO đo được

Trước khi chọn công cụ backup, lập **Business Impact Analysis (BIA)** theo từng luồng, không chỉ theo một cluster.

| Luồng ví dụ | Mục tiêu dữ liệu | RPO minh họa | RTO minh họa | Tình huống cần kiểm thử |
| --- | --- | --- | --- | --- |
| `payment.authorized` | Không mất committed event; duplicate bị khử | 0 logical events sau đối soát | 10 phút | Region loss và replay outbox |
| `orders.created` | Mọi order đã commit được publish lại được | ≤ 1 phút mất khả năng phát tức thời; không mất event sau replay | 30 phút | Restore cluster + catch-up |
| `email.notification` | Có thể bỏ qua một số thông báo không quan trọng | ≤ 30 phút | 4 giờ | Restore topology, bỏ qua expired |
| `audit.events` | Retention và bằng chứng kiểm toán | Theo chính sách compliance | 1 giờ truy vấn lại | Stream retention/backup và kiểm integrity |
| `user.profile.sync` | Có thể regenerate từ DB chính | Thấp nếu full rebuild khả thi | 1 giờ | Snapshot + full resync |

Đây là **giá trị minh họa, không phải yêu cầu bắt buộc của RabbitMQ**. Việc chấp nhận RPO=0 phải gắn với thiết kế được kiểm chứng: source transaction/outbox, durable journal ở failure domain độc lập và reconciliation. Quorum queue ba members **không tự đảm bảo RPO=0 trước thảm họa mất tất cả ba PV**.

### 5.1. Mẫu hợp đồng DR cho một luồng

```yaml
flow: orders.created
source_of_truth: orders_database_outbox
acceptance_boundary: committed_outbox_event
event_id: globally_unique_stable_id
transport:
  broker: rabbitmq
  exchange: orders.events
  queue: orders.billing
  queue_type: quorum
  replicas: 3
objectives:
  logical_event_loss: 0
  rpo_time: PT1M
  rto_time: PT20M
  catch_up_time: PT30M
recovery:
  topology: versioned_definitions
  replay: outbox_based
  deduplication: billing_inbox
verification:
  compare: accepted_event_ids_vs_business_committed_ids
  timezone: UTC
```

Đây là **mẫu tài liệu runbook**, không phải RabbitMQ config key chuẩn. Cần thống nhất nghĩa `logical_event_loss: 0`: **event đã commit vào nguồn còn có thể replay**, không có nghĩa mọi attempt vào socket RabbitMQ luôn được confirm ngay cả khi mất mạng.

### 5.2. RTO gắn với phụ thuộc ngoài RabbitMQ

Nếu broker restore xong trong 8 phút nhưng ứng dụng mất thêm 15 phút để cấu hình TLS/credentials hoặc database consumer bị khóa, measured RTO của business flow **không thể là 8 phút**.

```text
RTO_business =
  detection_and_decision
  + infrastructure_recovery
  + broker_recovery
  + application_reconnect
  + verification_until_business_ready
```

Khi các bước chạy song song, **không cộng tổng duration một cách máy móc**; dùng timestamp thực tế và critical path. Định nghĩa mốc outage/recovery phải được đo trên đồng hồ đồng bộ, log UTC và có test từ góc nhìn client.

## 6. Chọn chiến lược bảo vệ: backup, replication, replay, standby

Không có chiến lược đơn lẻ giải quyết mọi failure mode với chi phí thấp nhất.

| Phương án | Lợi ích | Giới hạn cần công bố | Phù hợp |
| --- | --- | --- | --- |
| **Export definitions định kỳ** | Khôi phục topology nhanh, nhỏ, dễ versioning | **Không có messages** | Cấu hình, restore vào broker mới |
| **Quorum queue/stream replication** | Chịu lỗi thiểu số members; thường không cần restore cho một node outage | Không phải point-in-time backup; mất toàn cluster/data vẫn nguy hiểm | Node/AZ high availability |
| **Cold node/cluster data backup** | Có thể giữ message store tại điểm nhất quán | Cần dừng node/cluster; restore cùng nodename, downtime | Disaster restore theo maintenance |
| **Storage snapshot được phối hợp** | Nhanh hơn copy file lớn nếu hỗ trợ | Không tự nhất quán khi live; đặc biệt nhiều members tại những mốc khác nhau | Hạ tầng có quiescence/consistency protocol |
| **Transactional outbox + durable DB PITR** | Replay event nghiệp vụ theo source of truth | Phải triển khai app, CDC/replay, idempotency và retention | Luồng nghiệp vụ critical |
| **RabbitMQ Streams retention / external event log** | Replay trong retention window | Retention có giới hạn, không bảo vệ mọi deletion/region loss | Rebuild projections/audit có giới hạn |
| **Async Federation/Shovel sang cluster khác** | Tách cluster theo region, hỗ trợ WAN và cutover | Có replication lag; routing/dedup/retention cần thiết kế; **không tự là backup nhất quán** | DR có standby và khả năng chấp nhận lag |
| **Managed/commercial warm standby** | Có sản phẩm hỗ trợ chuyển cluster theo cơ chế chuyên biệt | Phụ thuộc edition, license và version | Môi trường có SLO/RTO nghiêm ngặt |

**Quorum replication ≠ backup; backup ≠ application replay; replication async ≠ RPO=0 mặc định.** Muốn RPO thấp và RTO thấp đồng thời thường phải kết hợp **đa bản sao**, **source-of-truth có thể replay**, **DR cluster** và **diễn tập định kỳ**.

## 7. Sao lưu và khôi phục definitions: bước dễ tự động hóa nhất

RabbitMQ **definitions** chứa metadata/topology: users, vhosts, permissions, exchanges, queues, bindings, policies, parameters, v.v. RabbitMQ lưu definitions trong internal DB được sao chép giữa cluster nodes; vì vậy có thể **export definitions từ một node đang hoạt động** để thu topology toàn cluster. **Export definitions không chứa các message đang nằm trong queues/streams**.

### 7.1. Export definitions trên RabbitMQ đang chạy

```bash
# Trên một node RabbitMQ được phép thao tác trong lab:
mkdir -p /var/backups/rabbitmq

# File JSON chứa cả metadata nhạy cảm; bảo vệ thư mục và bản sao.
rabbitmqctl export_definitions \
  /var/backups/rabbitmq/definitions-2026-11-28T0700Z.json

# Công cụ rabbitmqadmin v2 cũng hỗ trợ export qua HTTP API:
rabbitmqadmin definitions export \
  --file /var/backups/rabbitmq/definitions-lab.json
```

`rabbitmqctl export_definitions` **không cần Management plugin**, còn `rabbitmqadmin`/HTTP API cần endpoint quản trị. Lệnh `mkdir` ở đây chỉ là **mẫu cho người vận hành thử trong lab**, không phải thao tác Worker thực hiện trên repository.

Với vhost `/` hoặc nhiều vhosts, phải kiểm phạm vi export: export riêng một vhost **không** mang toàn bộ users/permissions của những vhosts khác. Nếu runbook yêu cầu **khôi phục cluster**, thường cần export cấp cluster và inventory các external dependencies.

### 7.2. Definitions là dữ liệu nhạy cảm

File JSON có thể chứa:

- User names và **password hashes**; không nên coi hash là vô hại.
- Policies cho message TTL, dead-lettering, quorum placement, limits.
- Runtime parameters chứa **Federation/Shovel upstream URIs**, có thể có credentials.
- Queue names, routing keys và topology hé lộ cấu trúc nghiệp vụ.

Phải áp dụng **least-privilege access**, mã hóa at rest/in transit, audit, checksum/signature, retention và xóa an toàn theo quy định. `rabbitmqadmin` v2 hỗ trợ một số transformations để loại users/permissions hoặc obfuscate, nhưng **bản scrubbed phục vụ chia sẻ không nên bị nhầm với bản backup đầy đủ cần restore**.

### 7.3. Import definitions vào broker đích được chuẩn bị

```bash
# Trên broker RESTORE LAB đã khởi động, với file đã sao chép vào node:
rabbitmqctl import_definitions \
  /var/backups/rabbitmq/definitions-2026-11-28T0700Z.json

# Tương đương khi Management API đã được cấu hình:
rabbitmqadmin definitions import \
  /var/backups/rabbitmq/definitions-2026-11-28T0700Z.json
```

**Không chạy import mù quáng trên production cluster**: có thể xung đột queue type/arguments, policies, users, plugins, thiếu secrets hoặc đích đã có topology khác. Kiểm version compatibility, kiểm import trong môi trường staging, so sánh **effective topology** sau import.

Import definitions chỉ tái tạo **schema/topology**. Nếu có queue `orders.billing` trống sau import mà snapshot cũ có 100.000 message, đó là kết quả đúng vì file JSON **không mang message payloads**. Muốn phục hồi message phải có backup node data hoặc source replay.

### 7.4. Đồng bộ definitions vào Infrastructure as Code

Một cách giảm RTO là giữ **declarative topology** được kiểm duyệt trong GitOps/IaC, đồng thời export definitions như **safety net/audit record**:

```mermaid
flowchart LR
  G["GitOps: topology source"] --> V["Review + CI validation"]
  V --> C["RabbitMQ deployment / import"]
  C --> LIVE["Live definitions"]
  LIVE --> EXP["Periodic export JSON<br/>encrypt + version"]
  EXP --> AUD["Diff drift / audit"]
  AUD --> V
```

Khi drift phát hiện binding/policy bị sửa bằng UI, cần có quy trình quyết định có revert hay update source of truth, không tự import bản cũ đè mọi thay đổi đang phục vụ. Với DR, **test cả user permissions, TLS/credentials và exchanges/queues/policies**, không chỉ kiểm số lượng queue.

## 8. Sao lưu **message stores**: không sao chép dữ liệu live tùy tiện

Theo tài liệu chính thức RabbitMQ về Backup and Restore, **muốn sao lưu messages tại một node bằng cách copy data directory, node phải dừng**. Với cluster dùng replicated queues, RabbitMQ **khuyến nghị dừng toàn cluster trong khoảng được kiểm soát** để sao lưu nhất quán; chỉ lần lượt dừng từng node rồi chụp riêng có thể tạo duplicates/inconsistency khi khôi phục.

Các đường dẫn dữ liệu theo queue type (RabbitMQ hiện đại) thường nằm dưới **node data directory**:

```text
<node-data-directory>/
  msg_stores/    classic queue stores
  quorum/        quorum queue data and Raft logs
  stream/        RabbitMQ stream segment data
```

Đây là **sơ đồ khái niệm**, không phải hướng dẫn tự tách/copy một thư mục tùy ý để restore. Node data directory còn metadata/definitions, và thứ tự trạng thái của metadata/queues rất quan trọng. Không sửa, rename hoặc merge trực tiếp các thư mục Mnesia, Raft hay stream segments.

### 8.1. Kiểm node data directory đúng cách

```bash
# Chạy khi broker còn hoạt động, trước khi lập maintenance:
rabbitmq-diagnostics status
rabbitmqctl cluster_status
rabbitmq-diagnostics alarms

# Lấy tên node và "Node data directory" trong output status.
# Không tự đoán path nếu đã override RABBITMQ_MNESIA_DIR.
```

Trên Linux package installation, data root thường liên quan `/var/lib/rabbitmq/mnesia`. Với Docker official image, persistent mount thường là `/var/lib/rabbitmq`; với Kubernetes, mỗi Pod có PVC riêng. **Node name như `rabbit@rmq1` ảnh hưởng tới data directory**. Ghi lại **đúng tên Erlang node**, path hiệu lực, volume/PVC, version, queue types và cluster membership trước khi snapshot.

### 8.2. Quy trình backup lạnh nguyên cluster ở mức khái niệm

```mermaid
flowchart TD
  A["Phê duyệt maintenance window<br/>mục tiêu RPO/RTO"] --> B["Fencing: chặn writes mới<br/>và stop publishers/consumers"]
  B --> C["Ghi nhận last accepted eventId<br/>+ outbox watermark"]
  C --> D["Đợi in-flight confirms/acks kết thúc<br/>hoặc ghi UNKNOWN để reconcile"]
  D --> E["Gracefully stop all RabbitMQ nodes<br/>theo runbook"]
  E --> F["Copy/snapshot node data dirs<br/>của MỌI node ở trạng thái stopped"]
  F --> G["Checksum + encrypt + lưu offsite<br/>kèm metadata/version/nodename"]
  G --> H["Start cluster trở lại<br/>health + quorum check"]
  H --> I["Test publisher confirms<br/>consumer and business audit"]
```

**Điểm dừng bắt buộc:** Nếu không thể xác nhận **đã chặn writers**, node đã dừng sạch hoặc backups của tất cả nodes tương ứng cùng maintenance boundary, **không tuyên bố snapshot đạt consistency point-in-time**. Nếu đây là cluster production yêu cầu không downtime, cold backup trực tiếp có thể **không đạt RTO/availability SLO**; cần chọn một chiến lược khác (journal/replay, standby DR, replicated architecture) thay vì chụp live data directory.

### 8.3. Kiểm kê snapshot metadata

Một backup **không chỉ là thư mục lớn chứa files**. Gắn với mỗi set:

| Trường cần lưu | Ví dụ |
| --- | --- |
| `backup_id` | `rmq-dr-20261128-0700z` |
| UTC started/completed | `2026-11-28T07:00:00Z`, `07:05:30Z` |
| Backup boundary | Producer fenced, all nodes cleanly stopped |
| Cluster/node names | `rabbit@rmq1`, `rabbit@rmq2`, `rabbit@rmq3` |
| RabbitMQ/OTP version | Theo output thật tại thời điểm backup |
| Data paths | Absolute path/mount/PV name, mỗi node một volume |
| Queue inventory | Classic/quorum/streams, members/leaders, vhosts |
| Definitions export ID | File/version riêng tương ứng |
| Checksum/manifests | SHA-256 hoặc digest theo quy trình |
| Encryption/key reference | KMS key ID, không lưu raw key cùng backup |
| Retention/legal hold | Hạn giữ, immutable/offsite copy |
| Last accepted event watermark | Event IDs/producer confirm/outbox boundary |
| Restore test reference | ID lần diễn tập cuối, kết quả và người phê duyệt |

Độ cũ backup đo từ **thời điểm có dữ liệu chứng minh được**, không phải chỉ từ **mtime** của file nén. Nếu bước copy một node kéo dài 30 phút sau khi dừng cluster, backup point có thể gần thời điểm cluster dừng, không phải thời gian kết thúc upload. Tất cả timestamp và watermarks phải được ghi rõ.

### 8.4. Không làm các việc sau

- **Không** copy `/var/lib/rabbitmq` trực tiếp khi broker đang ghi và coi đó là bản backup hoàn chỉnh/nhất quán.
- **Không** copy một member quorum giữa lúc cluster tiếp tục ghi rồi tự hợp nhất file Raft với hai member khác.
- **Không** tự rename `rabbit@old-host` thành `rabbit@new-host` trong directory tree để restore.
- **Không** xóa PVC/volume cũ cho tới khi restore drill đạt và có backup bảo toàn.
- **Không** coi cloud storage snapshot **crash-consistent trên từng PV** là **application-consistent snapshot của cả RabbitMQ cluster** nếu chưa có quy trình quiesce/fencing.
- **Không** import definitions vào cluster có message stores khác một thời điểm mà không đánh giá những queue/vhost nào có thể không khớp.

Tài liệu chính thức: <https://www.rabbitmq.com/docs/backup>.

## 9. Tên node, cluster membership và tính tương thích khi restore

Từ RabbitMQ 3.8+, disk data restore chỉ được hỗ trợ khi phục hồi vào node có **chính xác cùng Erlang node name**; **node renaming không được hỗ trợ nếu có quorum queues hoặc streams**. Node name không chỉ là nhãn hiển thị mà gắn với metadata/replica.

```text
Backup set:
  rabbit@rmq1 -> node-data-dir-1 -> volume A
  rabbit@rmq2 -> node-data-dir-2 -> volume B
  rabbit@rmq3 -> node-data-dir-3 -> volume C

Restore đúng:
  rabbit@rmq1 -> restored A
  rabbit@rmq2 -> restored B
  rabbit@rmq3 -> restored C

Không được tự làm:
  rabbit@rmq1 data -> boot thành rabbit@random-pod-123
  rabbit@rmq2 data -> gắn vào rabbit@rmq3
  A+B+C -> chép chung vào một data directory
```

### 9.1. Các điều kiện phải kiểm tra trước boot restore

| Điều kiện | Nếu thiếu |
| --- | --- |
| Nodenames/DNS giống backup gốc | Node có thể boot database mới hoặc lỗi rejoin |
| Volume/PVC riêng đúng node | Metadata và queue member logs không khớp |
| Compatible RabbitMQ và Erlang/OTP version | On-disk format/feature flags có thể không đọc được |
| Erlang cookie và node CLI permissions đúng | Peer authentication/CLI thất bại |
| Node paths, owner/mode/SELinux phù hợp | Data directory không mở được |
| Definitions và message stores nhất quán | Queue data có thể không load nếu resource/vhost không tồn tại |
| Có toàn bộ backup set cần thiết | Quorum queue/stream có thể thiếu đa số |
| Không nối nhầm vào production cluster khác | Nguy cơ split-brain/metadata conflict |
| Network/Erlang distribution port/DNS | Nodes không nhìn thấy peers |

**Đừng “thử downgrade image”** để boot bản backup sau khi restore: khả năng đọc disk phụ thuộc phiên bản và feature flags, phải đi theo **supported upgrade/restore path**, không tự kỳ vọng dữ liệu mới chạy được trên RabbitMQ cũ.

### 9.2. Nếu chỉ restore một node?

Một **node đơn** với classic queue và full offline backup có thể dễ phục hồi hơn. Nhưng một **node thuộc cluster** còn bao hàm metadata membership và message replicas. Nếu các peers vẫn hoạt động khỏe, thường có phương án **rejoin/replicate/re-add member** thay vì đưa một snapshot rất cũ vào cluster đang chạy.

Nếu cả cluster đã mất, backup phải thể hiện **một trạng thái nhất quán đủ tái dựng cluster**. Đừng gắn data directory của một node cũ vào cluster khác rồi dùng `join_cluster` để “lấy lại message”: thao tác join/reset có thể xóa node state. Với tình huống không còn quorum, cần recovery runbook chính thức và backup có thể khôi phục được; mọi thao tác destructive phải được phê duyệt.

### 9.3. Persistent volume không phải backup độc lập

Docker named volume và Kubernetes PVC giữ bytes khi container/Pod recreation, nhưng **không tạo một bản sao độc lập ở nơi khác**. Nếu tài khoản cloud admin xóa PV, volume bị hỏng hoặc cùng AZ bị mất, dữ liệu trên PV có thể không còn. Backup cần nằm ở failure domain độc lập và được bảo vệ chống xóa/ghi đè.

## 10. Backup retention, bảo mật và kiểm chứng artifact

Một backup được gọi là “tồn tại” chưa chứng minh **có thể restore**. Đề xuất chính sách:

| Trục | Lựa chọn cần quyết định |
| --- | --- |
| Frequency | Export definitions theo thay đổi hoặc lịch định kỳ; data backup theo maintenance window |
| Retention | Daily/weekly/monthly, legal hold, retention tối thiểu theo business |
| Offsite | Copy ở region/account/storage failure domain khác |
| Immutability | Object lock/WORM hoặc write-protected snapshots khi phù hợp |
| Encryption | At-rest, in-transit; KMS keys và key recovery |
| Integrity | Checksums/manifests, kiểm file sizes, kiểm đầy đủ nodes/artifacts |
| Access | Chỉ DR operators/service accounts được phép đọc/restore/xóa |
| Rotation | Erlang cookie/TLS/AMQP secret được bảo vệ và khôi phục được |
| Testing | Lịch restore drill có đo RPO/RTO bằng IDs |
| Monitoring | Last successful backup, artifact age, upload failure, restore-test age |
| Recovery manual | Runbook trong hệ thống độc lập với RabbitMQ bị hỏng |

### 10.1. Quy tắc 3-2-1 là điểm khởi đầu, không phải cam kết RPO

Có thể áp dụng **3 bản dữ liệu trên 2 loại phương tiện với 1 bản offsite** (hoặc biến thể 3-2-1-1-0, tùy tổ chức). Nhưng **ba bản sao của cùng một backup đã cũ một ngày** vẫn có điểm khôi phục cũ một ngày; số bản sao không tự làm RPO giảm.

### 10.2. Verify checksum và khả năng đọc

```bash
# Ví dụ trên Linux backup host; chỉ file lab đã tồn tại.
sha256sum definitions-2026-11-28T0700Z.json

# Kiểm JSON đúng cú pháp nếu có jq:
jq empty definitions-2026-11-28T0700Z.json
```

Checksum chứng minh artifact không đổi so với manifest mà bạn đã tin cậy, **không chứng minh DB/queue dữ liệu bên trong nhất quán**. Đó là lý do ngoài integrity check phải có **restore drill và end-to-end business verification**.

### 10.3. Dự trù storage

```text
Backup storage ≈
  retained full backups
  + incremental/snapshot delta blocks
  + definitions exports
  + logs/manifests
  + offsite replicas
  + temporary restore workspace
```

Khi RabbitMQ quorum queue ba members ghi cùng message lên nhiều PVs, backup toàn cluster gồm nhiều member data dirs; **không** lấy `message count × average payload` để kết luận disk usage chính xác, vì còn logs, metadata, indexes, compaction, DLQ, stream segments và hệ số nhân bản. Đo bytes thực tế và tốc độ backup/copy tại peak backlog.

## 11. Warm standby/cross-region DR và rủi ro async replication

Một standby cluster có thể giảm thời gian tạo broker mới, nhưng RabbitMQ Federation, Shovel và ứng dụng bridge là cơ chế **gửi/chuyển message giữa các broker**, không thay thế việc đồng bộ nhất quán mọi loại dữ liệu, topology, secret và application state.

```mermaid
flowchart LR
  subgraph REG1["Region A"]
    SRC["Orders DB + outbox"] --> PA["Publisher A"]
    PA --> QA[("RabbitMQ A<br/>queues/streams")]
  end
  subgraph REG2["Region B"]
    QB[("Standby RabbitMQ B<br/>topology managed separately")]
    APP["Consumers B<br/>idempotent inbox"]
    QB --> APP
  end
  QA -. "Federation/Shovel/bridge<br/>asynchronous, lag possible" .-> QB
  SRC -. "journal/outbox replay<br/>after failover" .-> QB
```

### 11.1. Phân biệt các cơ chế

- **Exchange Federation:** copy luồng message publish theo downstream bindings, bất đồng bộ qua WAN. **Không tự copy mọi message lịch sử** trước khi link/binding tồn tại.
- **Queue Federation:** di chuyển message theo **nhu cầu consumer** ở downstream; không phải công cụ mirror 1:1 toàn queue một cách cưỡng bức.
- **Shovel:** consume source queue và republish sang đích, thường theo `ack-mode=on-confirm`. Đây là **move** qua queue, không phải “copy toàn bộ để backup” nếu cùng queue có local consumers.
- **Custom bridge/outbox:** có thể chuyển schema, journal, audit và replay bằng logical event IDs, nhưng đội ứng dụng phải tự quản lý idempotency và retries.
- **Commercial warm standby replication:** tính năng/cam kết phụ thuộc phiên bản và license, không được giả định có trong RabbitMQ OSS.

### 11.2. Đo replication lag và RPO thực ở standby

```text
producer-confirmed E100 @ 10:00:00
producer-confirmed E101 @ 10:00:01
producer-confirmed E102 @ 10:00:02

DR B verified/replayed through E100
region A lost @ 10:00:03

Replication lag (đo theo IDs tại thời điểm outage):
  E101, E102 còn chưa được B xác nhận
```

Không lấy **queue length B** làm chỉ số lag nếu consumer B có thể đã đọc và ACK. Cần xác nhận **event IDs** trong standby durable log/queue/inbox hoặc audit. Nếu source outbox còn ở một DB tại cùng region đã mất thì cũng có thể không dùng được; cần **bảo vệ source of truth ngoài blast radius** hoặc chấp nhận RPO.

### 11.3. Cutover/failback cần fencing

Để tránh **split-brain nghiệp vụ** (hai regions đều nhận writes tạo cùng order/charge), runbook cần:

1. Xác định **single writer/owner** của luồng, hoặc protocol multi-writer có conflict resolution.
2. Fencing old-region writers trước khi bật new-region producers/consumers với side effects.
3. Quản lý DNS/LB/service discovery và secret/ACL/TLS ở DR.
4. Reconcile last accepted event IDs, standby replicated IDs, outbox IDs.
5. Replay các events thiếu với **same event ID**, dùng inbox dedupe.
6. Theo dõi backlog catch-up, DLQ, consumer error, publish confirms.
7. Chỉ failback khi đã đối soát hai miền và có quyết định điều hướng traffic an toàn.

**Không tự bật Shovel B→A khi Shovel A→B còn chạy:** có thể tạo loop, move message ngược hoặc side effects trùng. Không đổi source region bằng cách sửa DNS một cách đơn lẻ nếu producer ở A vẫn đang ghi.

## 12. Lập lịch RPO từ tần suất backup và thời gian thực thi

### 12.1. Backup cadence và worst-case window

Giả sử cứ **15 phút** tạo một điểm backup nhất quán, một backup kéo dài **5 phút** và thất bại một lần nhưng alert không được xử lý tới lần chạy kế tiếp:

```text
Lịch: 09:00  09:15  09:30  09:45  10:00
Backup 09:30 thành công, data boundary 09:30
Backup 09:45 thất bại
Sự cố 09:59

Điểm khôi phục cuối chứng minh được = 09:30
Observed potential data age = 29 phút
```

Nếu RPO objective là 15 phút thì **không đạt**, dù job được cấu hình “chạy mỗi 15 phút”. Thời điểm backup hoàn thành không mặc nhiên là time boundary của dữ liệu. Trường hợp không có writers quiesced, backup “thành công” cũng chưa chắc nhất quán.

### 12.2. Frequency không thể một mình đảm bảo data loss bằng 0

Với một queue:

- Consumer có thể ACK message đã xử lý **sau** snapshot, khiến snapshot chứa message cũ và restore sinh duplicate.
- Producer có thể publish/confirm **sau** snapshot, message không nằm trong snapshot cũ.
- Một backup lạnh cluster phải tạm dừng writes; thời gian maintenance ảnh hưởng availability.
- Asynchronous replication có thể tụt lag khi WAN đứt.
- Event sources ngoài RabbitMQ có thể đã commit và dùng để replay, làm giảm **business data loss** so với “broker snapshot age”.

Vì vậy, phân biệt rõ **backup-point RPO**, **standby replication lag RPO** và **application logical-event RPO**. Không cộng/trừ ngẫu nhiên các giá trị này để tạo “RPO chung” nếu không có contract rõ.

### 12.3. Cảnh báo backup tuổi quá hạn

Ví dụ một chính sách giả định:

| Giám sát | Trigger minh họa | Action |
| --- | --- | --- |
| `backup_last_success_age_seconds` | > 20 phút với policy 15 phút | Cảnh báo job/backup storage |
| `backup_artifact_integrity_failures_total` | > 0 | Ngừng dùng artifact hỏng |
| `backup_nodes_covered` | < expected nodes | Backup set chưa đủ |
| `backup_offsite_copy_lag_seconds` | > 10 phút | Điều tra mạng/replication |
| `restore_drill_last_success_age_days` | > 30 ngày | Lên lịch/đẩy mức cảnh báo |
| `outbox_oldest_unsent_age_seconds` | > mục tiêu nghiệp vụ | Event replay risk tăng |

Đây là **tên metric gợi ý do hệ thống backup/app tự instrument**, không phải metrics RabbitMQ mặc định. Ngưỡng chỉ là ví dụ; đặt theo RPO/RTO có biên độ an toàn, thời gian phát hiện, khả năng thất bại liên tiếp và retention.

## 13. Runbook A — khôi phục topology từ definitions JSON

**Khi dùng:** Broker mới chưa có topology hoặc cấu hình bị xóa nhầm, trong khi **message payloads sẽ được phục hồi bằng đường khác hoặc chấp nhận mất theo RPO**. Đây là phương án có thể rất nhanh, nhưng chỉ phục hồi definitions.

### 13.1. Trước khi import

1. Tuyên bố incident, chỉ định **Incident Commander** và owner quyết định go/no-go.
2. Xác định scope: một queue, một vhost hay cả broker; còn message stores/cluster peers khỏe không?
3. Chặn mọi **automation tự khai báo queue sai type** và những writers có thể thay đổi topology.
4. Chọn definitions artifact theo timestamp, kiểm checksum, encryption/key access, RabbitMQ compatibility.
5. Rà soát users, permissions, password hashes, TLS/secret rotation và plugin-dependent resources.
6. Restore vào **broker staging hoặc DR cô lập**; không import trực tiếp vào production đang có data khi chưa phân tích drift.

### 13.2. Thực hiện trên DR lab

```bash
# Kiểm broker đã khởi động:
rabbitmq-diagnostics status

# File đã được operator copy một cách an toàn vào DR node:
rabbitmqctl import_definitions \
  /srv/dr/definitions-tested.json

# Đối chiếu resources sau import:
rabbitmqctl list_vhosts
rabbitmqctl list_exchanges -p dr_lab name type durable
rabbitmqctl list_queues -p dr_lab name type durable arguments
rabbitmqctl list_bindings -p dr_lab
rabbitmqctl list_policies -p dr_lab
```

Ví dụ `dr_lab` là vhost thử nghiệm, và definitions artifact cần **có hoặc được điều chỉnh có kiểm soát cho vhost này**. Không đổi tên vhost trong JSON bằng tìm/thay bừa; có thể làm sai bindings, permissions và runtime parameters.

### 13.3. Kiểm nghiệm kết quả

- Service accounts đăng nhập bằng **credentials được cấp cho môi trường DR**, không tái dùng secret production tràn lan.
- Producer publish `mandatory=true` tới exchange, kiểm **publisher confirm ACK và không có basic.return**.
- Consumer đọc từ queue đúng type/binding và ACK sau khi xử lý.
- Policies TTL/DLX, queue length, user permission và quorum placement đúng.
- **Không tuyên bố message cũ đã hồi phục** nếu chưa có disk restore/replay theo từng ID.

**Stop condition:** Nếu import gây queue type mismatch hoặc tạo binding sai, dừng trước khi cho client traffic thật; không đổi queue type in-place bằng cách sửa JSON. Viết migration hoặc tạo namespace/queue riêng theo runbook.

## 14. Runbook B — restore cold backup toàn cluster

**Phạm vi:** Backup được tạo **khi mọi RabbitMQ node liên quan đã dừng và không còn writes**, chứa node data directories của từng node tại cùng data boundary, kèm metadata inventories. Đây là phương án **rủi ro vận hành cao**, chỉ thực hiện theo runbook đã rehearsal bởi đội vận hành.

### 14.1. Thứ tự phục hồi đề xuất

```mermaid
flowchart TD
    START["Incident declared, writers fenced"] --> SET["Select compatible backup set<br/>checksum + matching node names"]
    SET --> ISOLATE["Isolate DR environment<br/>không nối nhầm old production"]
    ISOLATE --> PREP["Provision nodes/PVs<br/>same RabbitMQ/OTP versions"]
    PREP --> DATA["Restore per-node data dirs<br/>to corresponding nodenames"]
    DATA --> PERM["Check owner, permissions,<br/>cookie, DNS, config"]
    PERM --> BOOT["Boot RabbitMQ nodes<br/>according to supported cluster runbook"]
    BOOT --> HEALTH{"All required quorum queues healthy?"}
    HEALTH -->|"Không"| STOP["STOP / investigate<br/>do not reset or wipe PVCs"]
    HEALTH -->|"Có"| TOPO["Check vhosts, users,<br/>bindings, policies, messages"]
    TOPO --> APP["Start client canary<br/>publisher confirms + consumer commits"]
    APP --> RECON["Reconcile accepted IDs / replay<br/>and deduplicate"]
    RECON --> ROUTE["Gradual client traffic cutover"]
    ROUTE --> DONE["Record actual RPO/RTO<br/>and backlog completion"]
```

**Cảnh báo kỹ thuật:** Không có một lệnh `rabbitmqctl restore_all` chuẩn có thể phục hồi toàn bộ cluster/quorum queue từ tập snapshot tùy ý. Phục hồi là quy trình hạ tầng: restore **đúng bytes** vào **đúng node identities**, bảo đảm metadata/queue membership, version và cluster connectivity trước khi nhận writes.

### 14.2. Hành vi tuyệt đối tránh

- Không gắn volume `rabbit@rmq1` vào node boot tên `rabbit@rmq-new`.
- Không copy message store `quorum/` từ một node sang nhiều nodes để “nhân bản thủ công”.
- Không restore một node từ 09:00, node khác từ 10:00 mà không có phân tích consistency.
- Không chạy `join_cluster`/`reset` vào node cũ có dữ liệu trước khi hiểu hậu quả với data directory.
- Không nối DR cluster chứa backup cũ vào **live production cluster** rồi mong metadata tự merge.
- Không thử `force_boot`, `force_reset`, `force_delete` hay quên cluster member như một bước mặc định.
- Không xóa old snapshots/PVs cho đến khi verify restore, audit event IDs, đạt RPO/RTO và có quyết định giữ/tiêu hủy.

### 14.3. Quorum queue membership sau restore

Một quorum queue ba member có thể hoạt động với **đa số 2/3** còn khỏe. Tuy nhiên:

- Restore không thay thế việc kiểm **leader election, queue availability và committed log**.
- Nếu mất đa số và bản sao còn lại cũ hơn, không tự “ép leader” để chấp nhận write; có thể vi phạm safety.
- Replication giữa các members sau boot có thể cần catch-up, dùng CPU/network/disk.
- Một node trong cluster có thể boot nhưng một queue vẫn thiếu quorum; `cluster_status` chưa đủ.

Kiểm:

```bash
# Các lệnh chỉ quan sát trên DR test node:
rabbitmqctl cluster_status
rabbitmq-diagnostics alarms

# Quorum queue có tên thật trong vhost dr_lab:
rabbitmq-queues quorum_status --vhost dr_lab orders.billing
```

Không dùng các trạng thái “container healthy” để thay kiểm queue majority. Nếu cluster chứa classic queues, cần xác định node nào giữ bản message vì classic queues **không tự có replication trên mọi node** trong RabbitMQ 4.x.

### 14.4. Restore data và definitions nhất quán

Nếu restore **toàn bộ node data directory**, nó thường đã chứa definitions và messages cùng trạng thái backup; không nhất thiết phải import JSON trước. Nếu **chỉ** restore message store, RabbitMQ cần definitions/vhosts/queues đã tồn tại ở đích trước khi boot; dữ liệu của vhosts/queues chưa biết **có thể không được load hoặc bị loại bỏ**.

Không tự pha trộn **definitions export mới nhất** với **message snapshot cũ** để “cập nhật cho tiện” nếu chưa đối chiếu queue IDs, bindings và membership. Tài liệu backup của RabbitMQ chỉ rõ message stores phụ thuộc vào definitions tương ứng. <https://www.rabbitmq.com/docs/backup>

## 15. Runbook C — phục hồi luồng nghiệp vụ bằng outbox và replay

Trong nhiều hệ thống microservices, cách đạt RPO thấp cho **business events** là lưu **sự kiện gốc cùng transaction với thay đổi nghiệp vụ**:

```text
Orders DB transaction:
  INSERT INTO orders(order_id, state) VALUES ('O-101', 'CREATED');
  INSERT INTO outbox(event_id, aggregate_id, payload, state)
  VALUES ('E-101', 'O-101', '{...}', 'PENDING');
  COMMIT;

Outbox relay:
  read E-101 -> RabbitMQ publish persistent
  await publisher confirm and verify routing
  mark E-101 as published (in DB)

Consumer Billing:
  begin DB transaction
  INSERT INTO inbox(consumer_name, event_id) ... unique constraint
  apply billing side effect if first time
  COMMIT DB
  basicAck RabbitMQ delivery
```

Đây là **sơ đồ thuật toán**, không phải SQL transaction trải qua RabbitMQ và database. Không có atomic transaction chung tự động giữa source RabbitMQ ACK và database commit. Message có thể bị gửi lại nếu relay crash sau confirm nhưng trước `mark published`, hoặc consumer crash sau commit trước ACK. **Inbox unique key** là biện pháp chống side effects trùng.

### 15.1. Replay theo watermark, không chỉ ngày giờ

1. Chặn writes của region cũ hoặc đánh dấu ownership rõ ràng để không có hai active writers.
2. Khôi phục source outbox DB bằng backup/PITR phù hợp với RPO mục tiêu.
3. Lấy tập `event_id` đã commit từ **source of truth** trong cửa sổ sự cố, có thứ tự causal/aggregate nếu cần.
4. So với tập ID đã được consumer B commit (inbox) hoặc durable journal ở DR.
5. Gửi lại các IDs còn thiếu qua producer **giữ nguyên eventId** và schema version phù hợp.
6. Ghi lại số replayed, confirmed, returned, nacked, unknown và downstream processed.
7. Kiểm consumer DB unique constraints, DLQ/quarantine và nguồn dữ liệu phụ thuộc không tạo side effects lặp.

**Không dùng mỗi `messageId` do RabbitMQ cấp?** RabbitMQ không tự cấp một logical ID toàn cục cho mọi publish. Ứng dụng cần đặt `eventId` **ổn định**, thường trong payload và/hoặc `BasicProperties.messageId`, khác với AMQP delivery tag hoặc confirm sequence (được cấp theo channel).

### 15.2. Nhận dạng duplicates và gaps

Giả sử source outbox có IDs `E101..E110`, consumer inbox đã commit `E101..E105, E108`:

```text
Source committed:
  E101 E102 E103 E104 E105 E106 E107 E108 E109 E110

Consumer committed in DR:
  E101 E102 E103 E104 E105 E108

Missing business IDs to replay:
  E106 E107 E109 E110
```

Nếu producer resend `E108` trong lúc retry, consumer inbox nhận diện duplicate và **không áp dụng side effect lần 2**. Đối với message có thứ tự theo một `aggregateId`, kiểm `aggregateVersion` hoặc partition strategy; **không replay đảo thứ tự** các cập nhật phụ thuộc.

### 15.3. RPO của outbox phụ thuộc nguồn lưu trữ

Outbox chỉ hỗ trợ RPO gần 0 khi database chứa outbox **đã được sao chép/sao lưu ngoài failure domain** với mức bảo đảm tương ứng. Nếu orders DB và RabbitMQ cùng ở một AZ duy nhất, mất AZ có thể làm mất cả **event source** và broker, khi đó không có gì để replay. Đừng tuyên bố “có outbox nên luôn RPO=0” mà không diễn tập mất DB và kiểm point-in-time recovery.

## 16. Đo RPO bằng event IDs: phương pháp thực nghiệm

Chọn **một logical event acceptance boundary** duy nhất. Ví dụ: **source DB đã commit outbox event** là điểm chấp nhận, không phải một lần gọi `convertAndSend` được tạo ra trong process. Nếu workflow không có outbox thì có thể dùng **publisher confirm ACK, không return và đúng routing contract** làm mốc được broker chấp nhận, nhưng cần nêu rõ phạm vi.

### 16.1. Công thức đo thực tế

```text
AcceptedSet = {eventId đã đi qua acceptance boundary trước outage}
RecoveredSet = {eventId có trong restored/replayable store hoặc business inbox}
LostSet = AcceptedSet - RecoveredSet - AllowedExpiredOrDiscardedSet

Measured logical loss count = size(LostSet)

Recovery point time =
  timestamp của điểm bảo đảm liên tục trước outage
  sao cho mọi accepted event trong phạm vi tới điểm đó
  có đường phục hồi đã kiểm chứng

Measured time-window loss =
  incident_start_time - recovery_point_time
```

**Tập ID có gap** làm phép đo khác với “last ID/last timestamp”: nếu E105 và E110 còn nhưng E107 mất, lấy last ID E110 rồi tuyên bố RPO=0 là sai. Cần phát hiện **missing IDs** và xử lý event theo TTL/policy đã được nghiệp vụ phê duyệt.

### 16.2. Hai cách chứng minh một event còn recoverable

| Trạng thái evidence | Có thể tính là recoverable? | Ghi chú |
| --- | --- | --- |
| Message vẫn ở queue DR, ID đọc được | Có, trong điều kiện queue khỏe | Có thể bị TTL/consumer ACK sau đó |
| Message đã được consumer DB commit, ID có trong inbox | **Có** | Business side effect đã xảy ra |
| Source outbox durable và có thể replay ID | **Có** nếu source DB sống qua disaster và replay được | RTO gồm thời gian replay |
| Chỉ thấy producer log “sent” | **Không đủ** | Chưa chứng minh broker accepted |
| Chỉ có queue counter tăng | **Không đủ** | Không xác minh logical IDs |
| Chỉ có definitions JSON | **Không** cho message payload | Restore topology |
| Publisher confirm ACK nhưng mandatory return | **Không** theo contract yêu cầu queue đích nhận | Broker xử lý publish nhưng message unroutable |

### 16.3. RTO đo từ cùng incident timeline

```text
Incident start      = 2026-11-28T10:00:00Z
Business recovered  = 2026-11-28T10:18:42Z

Measured RTO        = 18 phút 42 giây

Last provably recoverable point = 09:58:50Z
Measured time-window RPO         = 1 phút 10 giây

Target RTO <= 20 phút -> PASS
Target RPO <= 1 phút  -> FAIL
```

Đây là **số giả định minh họa**. Bài diễn tập thực phải có **log timestamps và event manifest** làm bằng chứng, không tự điền expected values vào cột measured. Với time-window RPO, phải đồng bộ clock UTC và ghi nhận các sự kiện chưa xác định; nếu chưa xác minh đủ ID, ghi **INCONCLUSIVE**, không mặc định PASS.

## 17. Java Client DR probe: tạo dữ liệu có ID và kiểm tra sau restore

Một bài tập RPO/RTO hữu ích cần dữ liệu **có thể kiểm đếm, không chứa PII**, publisher confirms và dấu vết độc lập với RabbitMQ bị hỏng. Dùng một queue **lab riêng** `dr.probe.queue` và các event IDs theo format `dr-run-01-000001`. Đoạn Java dưới đây triển khai hai lệnh:

- `publish 10 dr-run-01`: khai báo durable queue, gửi 10 persistent messages, chờ publisher confirm từng message.
- `verify 10 dr-run-01`: đọc queue lab bằng manual ack, xác minh **đúng tập IDs**; in kết quả thiếu hoặc trùng.

**Phạm vi code:** Java 17+, dependency `com.rabbitmq:amqp-client`. Ví dụ **single-node classic queue** để kiểm thử restore offline trên volume riêng. Muốn test quorum ba node, **khai báo quorum queue đúng type và ba members trước**, không đổi loại queue hiện có bằng cùng tên. Trong test thật, giữ manifest accepted IDs ở **máy giám sát/DB độc lập**; không chỉ lưu stdout trên broker sắp bị hỏng.

```java
package example.rabbitmq.dr;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.HashSet;
import java.util.Set;
import java.util.concurrent.atomic.AtomicBoolean;

public final class DrProbe {
    private static final String QUEUE = "dr.probe.queue";

    private static String requireUri() {
        String uri = System.getenv("DR_LAB_AMQP_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Set DR_LAB_AMQP_URI");
        }
        return uri;
    }

    private static String id(String runId, int ordinal) {
        return "%s-%06d".formatted(runId, ordinal);
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 3) {
            throw new IllegalArgumentException(
                    "Usage: publish|verify COUNT RUN_ID");
        }
        String operation = args[0];
        int count = Integer.parseInt(args[1]);
        String runId = args[2];
        if (count < 1 || count > 10000 || runId.isBlank()) {
            throw new IllegalArgumentException("Invalid lab parameters");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(requireUri());
        try (Connection connection =
                     factory.newConnection("dr-probe-" + operation);
             Channel channel = connection.createChannel()) {
            // Lab single-node classic durable queue; không tự đổi type
            // của queue đã tồn tại ở production/quorum cluster.
            channel.queueDeclare(QUEUE, true, false, false, null);

            if ("publish".equals(operation)) {
                publish(channel, count, runId);
            } else if ("verify".equals(operation)) {
                verify(channel, count, runId);
            } else {
                throw new IllegalArgumentException("Unknown operation");
            }
        }
    }

    private static void publish(Channel ch, int count, String runId)
            throws Exception {
        ch.confirmSelect();
        AtomicBoolean returned = new AtomicBoolean();
        ch.addReturnListener((replyCode, replyText, exchange,
                routingKey, properties, body) -> returned.set(true));

        for (int i = 1; i <= count; i++) {
            String eventId = id(runId, i);
            byte[] payload =
                    ("{\"eventId\":\"" + eventId + "\"}")
                    .getBytes(StandardCharsets.UTF_8);
            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .messageId(eventId)
                            .contentType("application/json")
                            .deliveryMode(2)
                            .build();

            returned.set(false); // một publish outstanding mỗi lần
            ch.basicPublish("", QUEUE, true, props, payload);
            ch.waitForConfirmsOrDie(5_000);
            if (returned.get()) {
                throw new IllegalStateException(
                        "Unroutable event: " + eventId);
            }
            // Ngoài broker, lưu bản ghi accept này vào durable manifest.
            System.out.printf(
                    "ACCEPTED eventId=%s confirmedAt=%s%n",
                    eventId, Instant.now().toString());
        }
    }

    private static void verify(Channel ch, int count, String runId)
            throws Exception {
        Set<String> expected = new HashSet<>();
        for (int i = 1; i <= count; i++) {
            expected.add(id(runId, i));
        }

        Set<String> observed = new HashSet<>();
        int duplicateCount = 0;
        while (true) {
            GetResponse delivery = ch.basicGet(QUEUE, false);
            if (delivery == null) {
                break;
            }
            long tag = delivery.getEnvelope().getDeliveryTag();
            String eventId = delivery.getProps().getMessageId();
            if (!expected.contains(eventId)) {
                // Bảo toàn message lạ; không xóa dữ liệu không thuộc lab.
                ch.basicNack(tag, false, true);
                throw new IllegalStateException(
                        "Unexpected event: " + eventId);
            }
            if (!observed.add(eventId)) {
                duplicateCount++;
            }
            ch.basicAck(tag, false); // LAB: đã kiểm ID, cho phép drain.
        }

        expected.removeAll(observed);
        System.out.println("RECOVERED_UNIQUE=" + observed.size());
        System.out.println("DUPLICATES=" + duplicateCount);
        System.out.println("MISSING_IDS=" + expected);

        if (!expected.isEmpty() || duplicateCount != 0) {
            throw new IllegalStateException("DR probe mismatch");
        }
    }
}
```

### 17.1. Hai lưu ý kỹ thuật về đoạn code

1. Code **ACK messages trong queue test khi verify**, nên đó là kiểm tra **có tính tiêu thụ**, không phải cách audit một production queue. Không chạy `verify` trên queue đang chứa dữ liệu thật. Với production, dùng **separate consumer/audit sink** hoặc copy/replay sang queue khôi phục cô lập.
2. Code kiểm tất cả IDs ở **một batch tuần tự**, không giải quyết timeout, publisher recovery, multi-producer ordering, connection churn hay logic business outbox. Đây là **probe giáo dục**, không phải ứng dụng backup service. Với RabbitMQ quorum queue, publisher confirm semantics phụ thuộc đa số và test phải kiểm membership.

### 17.2. Trình tự diễn tập với code

```bash
# Trên máy Java client nối tới RabbitMQ LAB:
export DR_LAB_AMQP_URI='amqp://lab_user:LAB_ONLY_SECRET@127.0.0.1:5672/dr_lab'

# Compile bằng project Java có dependency amqp-client tương ứng:
java example.rabbitmq.dr.DrProbe publish 10 dr-run-01

# Ghi accepted eventIds/timestamps vào kho audit NGOÀI broker.
# Sau backup/recreate/restore theo runbook lab:
java example.rabbitmq.dr.DrProbe verify 10 dr-run-01
```

Hai dòng `java example.rabbitmq.dr.DrProbe ...` minh họa cách **invoke class đã được biên dịch với classpath đúng**, không phải lệnh chạy source `.java` khi chưa có dependencies. Trong thực tế có thể chạy qua Maven/Gradle task hoặc JAR được build trước, nhưng Worker **không tạo build files hoặc chạy project** trong bước viết kiến thức này.

### 17.3. Biến thể đo RPO khác 0

Để kiểm phương án **restore một snapshot cũ**:

1. Gửi batch `dr-run-01` và xác nhận đầy đủ IDs.
2. Dừng broker để tạo cold backup, khởi động lại.
3. Gửi batch `dr-run-02` và xác nhận đầy đủ IDs.
4. Diễn tập **mất toàn bộ cluster test** và restore **chỉ** cold backup ở bước 2 trong DR lab độc lập (không xóa bản gốc).
5. Verify `dr-run-01` còn; `dr-run-02` **không có trong snapshot** nên nếu không có outbox/journal được bảo vệ, chúng là **những logical events không phục hồi được bằng backup đó**.
6. Nếu có outbox và replay `dr-run-02`, kiểm IDs đầy đủ sau replay, rồi đo elapsed RTO **bao gồm thời gian replay**.

**Không gọi đây là mất message thật** nếu chỉ là kịch bản giả lập rollback snapshot: mục đích là chứng minh sự khác nhau giữa **backup-point RPO** và **logical-event RPO** khi có replay.

## 18. Kiểm chứng RTO end-to-end bằng canary và các mốc

### 18.1. Đặt mốc đồng hồ một cách nhất quán

Tối thiểu lưu:

| Mốc | Định nghĩa | Source of evidence |
| --- | --- | --- |
| `T0` | Bắt đầu mất chức năng được bảo vệ | Synthetic client/SLI, incident logs |
| `T_detect` | Alert thực sự firing | Alertmanager/on-call system |
| `T_ack` | Incident được con người nhận trách nhiệm | Paging log |
| `T_restore_begin` | Bắt đầu khôi phục | Runbook audit |
| `T_broker_up` | Broker process/node/cluster boot thành công | Diagnostics, kube events |
| `T_quorum_ready` | Queues trong scope có majority/leader | `quorum_status`, queue metrics |
| `T_publish_ok` | Canary publisher confirm + routing thành công | Publisher logs, event ID |
| `T_consume_ok` | Canary consumer xử lý và commit business DB thành công | Inbox/business audit |
| `T_business_ready` | SLI traffic thật đạt mức tối thiểu trong cửa sổ quy định | SLO dashboard |
| `T_backlog_caught_up` | Backlog/drain lag trở về mục tiêu | Queue depth + event age |

```text
RTO_service = T_business_ready - T0
RTO_catch_up = T_backlog_caught_up - T0

Detection_delay = T_detect - T0
Human_response_delay = T_ack - T_detect
Validation_delay = T_business_ready - T_broker_up
```

### 18.2. Probe phải kiểm “đúng luồng” chứ không chỉ ping

Một canary publish tới queue `healthcheck` đơn giản có thể hoạt động dù queue `orders.billing` đang không có quorum. Với luồng critical, xây canary **gần routing/business path thực** nhưng không gây tác động thật:

- Exchange, routing key, queue type và vhost phù hợp.
- Publisher `mandatory=true`, correlated publisher confirm/returns.
- Consumer dùng manual ACK và ghi một **test receipt** trong database DR.
- Payload có `isTest=true` hoặc route tới test tenant/sandbox được bảo vệ.
- Nếu queue phải có quorum 3-member, verify từng queue membership; check chung không đủ.
- Không để canary charge tiền thật, gửi email thật hoặc thay đổi inventory production.

**Chỉ đánh dấu business-ready** khi probe xác nhận **publish, route, consume, commit** và metrics traffic thật qua cửa sổ đo đã thống nhất. Nếu broker lên nhưng consumer không bắt được quyền TLS hoặc DB hỏng, RTO vẫn đang chạy.

### 18.3. Tách thời gian phục hồi và thời gian xử lý tồn đọng

Ví dụ outage 20 phút tạo 120.000 events backlog. Khi broker khôi phục:

```text
New arrival rate λ = 1000 events/s
Consumer service rate μ = 1400 events/s
Net drain rate      = 400 events/s

Estimated drain time = 120000 / 400 = 300 s = 5 phút
```

Đây là **ước lượng lý tưởng** nếu không có retry, DLQ, fan-out, backlog khác, consumer contention hoặc rate thay đổi. Nếu nghiệp vụ yêu cầu **không có event tồn quá 10 phút**, đo **oldest event age** và xử lý lại backlog thành một SLO riêng. Việc RabbitMQ khôi phục kết nối không làm backlog biến mất tức thì.

### 18.4. Định nghĩa PASS/FAIL/INCONCLUSIVE

| Kết quả | Khi nào dùng |
| --- | --- |
| **PASS** | Đủ artifacts/evidence; logical loss và RTO đều trong mục tiêu; không có safety violation |
| **FAIL** | Có event accepted bị thiếu ngoài allowance, RTO vượt objective hoặc mất đúng đắn nghiệp vụ |
| **INCONCLUSIVE** | Mất logs/clock sync, không biết acceptance boundary, probe không đi qua flow thật, thiếu data membership |
| **ABORTED_SAFETY** | Phát hiện thao tác có nguy cơ phá dữ liệu/vượt fault budget; dừng diễn tập |

Không đổi `INCONCLUSIVE` thành `PASS` chỉ vì broker báo “Running”. Đây là một kết quả có giá trị: nó cho biết **hệ thống telemetry chưa đủ để chứng minh DR objective**.

## 19. Bài toán đặc biệt theo queue type và message lifecycle

### 19.1. Classic queues

- Classic queue có thể durable, message persistent và publisher confirm, nhưng trong RabbitMQ 4.x không có **classic mirrored queue** cũ.
- Khi classic queue chỉ có bản lưu trên một node, mất vĩnh viễn volume/node đó có thể mất backlog dù cluster còn hai nodes.
- Restore từ snapshot cũ có thể làm message đã ACK xuất hiện lại, cần idempotency downstream.

### 19.2. Quorum queues

- Quorum queue dùng Raft replication; publisher confirm cho biết message được majority members chấp nhận, **trong điều kiện đa số không mất vĩnh viễn** thì data safety cao hơn classic single-member.
- Quorum queue vẫn có thể unavailable khi mất đa số, và **replication không thay thế point-in-time backup**.
- Sau restore/failover, xác nhận từng queue có leader/majority, không chỉ kiểm ba Pods đang Running.
- Nếu có dead-letter worker hoặc delivery limit, cần đối soát message chuyển tới DLQ, expired/rejected và outcome theo nghiệp vụ.

### 19.3. RabbitMQ Streams

- Stream là **append-only log** với retention theo `max-age`/`max-length-bytes`; message cũ bị loại theo retention, nên **không dùng stream retention như backup vô hạn**.
- Offset tracking/consumer progress và replay phải được kiểm soát theo consumer group/application state. Một backup cũ có thể làm offset và log không đồng bộ với DB downstream.
- Stream replication bảo vệ khỏi một số member failures nhưng không bảo vệ trước xóa toàn cluster hoặc sai cấu hình retention.
- Native stream protocols và AMQP 0-9-1 có semantic khác nhau; chọn đúng client khi thử replay.

### 19.4. TTL, DLX, retry và message “được phép hết hạn”

Nếu một business event đã được nghiệp vụ định nghĩa **hết hạn sau 24 giờ**, không nên coi việc nó bị TTL loại bỏ sau 48 giờ là mất dữ liệu trái hợp đồng. Tuy nhiên, điều đó **phải được khai báo trước trong RPO contract** và có evidence timestamp.

```text
AcceptedSet
    - RecoveredSet
    - ExplicitlyAllowedExpiredSet
    = UnexpectedMissingSet
```

Không đưa mọi message trong DLQ vào `LostSet` nếu nó vẫn tồn tại và có quy trình quarantine/replay. Ngược lại, một message đã dead-lettered nhưng **DLQ overflow/TTL xóa** có thể trở thành unrecoverable. Phải inventory nguồn, queue chính, retry queues, DLQs, streams và business inbox trước khi kết luận.

## 20. Observability cho chính quy trình backup, restore và DR

Một dashboard RabbitMQ tốt thường có queue depth, confirms, consumer acknowledgements, memory/disk alarms. Nhưng để quản trị RPO/RTO còn cần metrics của **backup scheduler**, **offsite storage**, **application outbox**, **standby replication** và **restore drills**.

### 20.1. Nhóm metrics và nguồn lấy dữ liệu

| Metric logic | Nguồn thu thập | Mục đích |
| --- | --- | --- |
| `dr_backup_success_timestamp_seconds` | Backup controller, sau verify artifact | Biết lần thành công gần nhất |
| `dr_backup_duration_seconds` | Backup job | Dự báo thời gian trong maintenance window |
| `dr_backup_verified_nodes` | Backup manifest validation | Đã sao lưu đủ node data dirs chưa |
| `dr_backup_integrity_errors_total` | Checksum/decryption validation | Phát hiện artifact hỏng |
| `dr_offsite_replication_lag_seconds` | Object replication/storage system | Phát hiện bản copy offsite trễ |
| `dr_restore_last_success_timestamp_seconds` | DR drill runner/manual audit | Biết bao lâu chưa diễn tập |
| `dr_restore_duration_seconds` | Incident record | RTO các phần |
| `dr_replay_pending_events` | Outbox controller | Có bao nhiêu logical events cần gửi lại |
| `dr_oldest_unreplayed_event_age_seconds` | Outbox/events journal | Ước lượng độ trễ replay |
| `dr_missing_event_ids` | Reconciliation job | Gap giữa accepted và recoverable |
| `dr_standby_last_verified_event_age_seconds` | Standby audit receiver | Lag logical IDs |
| `dr_canary_business_commit_success_total` | Consumer DB/SLI | Bằng chứng business restored |

Đây là **đề xuất meter names**, không phải RabbitMQ built-in series. Nếu phát metrics qua Micrometer/Prometheus, dùng labels có cardinality thấp như `environment`, `cluster`, `flow`, `outcome`. **Không gắn eventId** hoặc checksum thay đổi liên tục thành Prometheus labels.

### 20.2. Dashboard DR tối thiểu

1. **Last successful backup age + verification age**, phân biệt definitions và message-store backup.
2. **Backup coverage:** số nodes, queue types, vhosts và offsite copies đã đối chiếu.
3. **Cluster/quorum health:** running members, partitions, queue leaders, replica placement.
4. **Replication lag và outbox backlog:** tuổi event chưa tới standby, missing IDs.
5. **RTO drill timeline:** detect, response, infrastructure, broker, business ready, backlog caught up.
6. **RPO drill report:** accepted/recovered/duplicate/missing IDs theo logical flow.
7. **Storage security/integrity:** backup encryption, checksum, immutable retention, KMS availability.
8. **Alert ownership:** ai được page khi RPO protection mất hiệu lực.

Chỉ số kiểu “backup job last run = succeeded” chưa đủ: nếu tất cả artifact lưu **trên cùng disk với RabbitMQ**, mất disk có thể mất cả production và backup. Cần có **offsite availability kiểm chứng được**.

### 20.3. Giám sát từ RabbitMQ/cluster

```bash
# RabbitMQ DR lab; lệnh quan sát, không thay đổi cluster:
rabbitmq-diagnostics status
rabbitmq-diagnostics alarms
rabbitmqctl cluster_status
rabbitmqctl list_queues -p dr_lab \
  name type messages_ready messages_unacknowledged consumers

# Queue quorum trong phạm vi drill:
rabbitmq-queues quorum_status --vhost dr_lab orders.billing
```

Với Docker/Kubernetes, thu thập thêm **volume/PVC status, disk capacity, node/PV AZ, Pod restart count, storage latency và backup storage errors**. Đừng để một broker “xanh” che việc backup đã hỏng một tháng.

### 20.4. Ngưỡng cảnh báo phải xuất phát từ RPO/RTO

Giả sử yêu cầu backup-point RPO ≤ 15 phút và backup được tạo mỗi 5 phút. Có thể alert khi **last verified point** cũ hơn 10 phút để còn thời gian xử lý trước khi vượt 15 phút; đây chỉ là ví dụ vì phải tính cả job duration, upload lag, detection/response và failure budget.

**Cảnh báo phức hợp hợp lý:** `backup_age > threshold` **hoặc** `offsite_copy_missing` **hoặc** `integrity verification failed`. Khi backup không còn đáng tin, chế độ vận hành đã **mất biện pháp bảo vệ RPO**, kể cả khi publisher RabbitMQ vẫn chạy khỏe.

## 21. Kế hoạch diễn tập RPO/RTO: bảy kịch bản

**Điều kiện thực hành:** Chỉ dùng RabbitMQ lab/DR staging có quyền quản trị, không dùng payment/notification thật. Trước mọi diễn tập có yếu tố phá dữ liệu, xác nhận isolated network, backup đúng, recovery point, người phê duyệt và cách dừng test. Không thực hiện `reset`/delete PVC khi không có mục đích và bảo vệ dữ liệu.

### Lab A — export/import definitions nhưng **không có messages**

1. Tạo vhost `dr_lab`, exchange `lab.events`, queue `lab.notifications`, binding `events.#`.
2. Publish một batch message persistent, có publisher confirms; ghi accepted IDs ở nơi ngoài broker.
3. Export definitions bằng `rabbitmqctl export_definitions`, kiểm checksum và nội dung resource inventory.
4. Tạo **broker DR lab mới hoàn toàn**, import JSON definitions vào đó.
5. Kiểm vhost/exchange/queue/binding đã tồn tại, nhưng **queue không có messages cũ**.
6. Ghi kết quả: topology recovery PASS, message RPO **không thể chứng minh** từ definitions.

**Câu hỏi:** Nếu RTO chỉ yêu cầu broker nhận message mới thì import definitions có thể đủ không? Nếu RPO yêu cầu khôi phục mọi event chưa xử lý thì cần thêm gì?

### Lab B — cold backup một node và restore cùng nodename

1. Tạo single-node RabbitMQ container với named volume, nodename cố định, vhost `dr_lab`.
2. Chạy `DrProbe publish 10 dr-run-01`, lưu manifest bên ngoài broker.
3. Dừng writes/consumers, gracefully stop RabbitMQ node.
4. Dùng **cơ chế snapshot/copy khi node đã dừng** để tạo một bản backup độc lập của data directory. Lưu mount source, nodename, checksum và version.
5. Khởi động node cũ lại nếu cần; còn **restore drill thực hiện ở clone lab riêng**, không overwrite original volume.
6. Tạo container DR với **cùng nodename**, data dir/volume đã restore, version tương thích.
7. Chạy `DrProbe verify 10 dr-run-01`, so manifest và tính thời gian từ start đến business-ready.

**Điều kiện đạt:** Không chỉ thấy container Running mà đã đọc được **10 unique eventIds** sau restore; không có unexpected missing/duplicate.

### Lab C — snapshot cũ và replay outbox

1. Dùng batch `dr-run-01` và tạo cold backup.
2. Cho broker chạy lại, publish batch `dr-run-02`, lưu accepted IDs vào **outbox test database** bên ngoài broker.
3. Restore backup cũ sang DR lab: chỉ thấy `dr-run-01`.
4. Chạy replay tool nguồn ngoài cho `dr-run-02` tới broker DR, giữ nguyên logical IDs.
5. Consumer có inbox unique constraint, kiểm mỗi ID được business commit **đúng một lần** dù có duplicate publishes.
6. Đo cả **snapshot-point RPO** (cũ hơn thời điểm lỗi) và **logical-event loss** sau replay (có thể 0), đồng thời ghi thêm RTO replay.

**Điều kiện đạt:** Không giả định snapshot cũ tự mang batch hai; giải thích được cách outbox thay đổi kết quả RPO nghiệp vụ.

### Lab D — ngắt một node quorum, **không** restore backup

1. Tạo cluster RabbitMQ ba nodes trên ba volumes riêng; xác minh quorum queue `lab.orders.qq` có 3 members.
2. Gửi persistent messages có confirms, lưu accepted IDs.
3. Dừng một follower trong lab; xác minh queue còn 2/3 và publisher/consumer có thể khôi phục khi reconnect.
4. Đưa node trở lại, đợi catch-up và kiểm all members healthy.
5. Lặp lại có kiểm soát với leader failover, đo publisher confirm p99, UNKNOWN/timeout và RTO service.
6. **Không chạy restore snapshot** nếu còn quorum và cluster có thể tự phục hồi.

**Điều kiện đạt:** Phân biệt HA recovery không cần backup và full DR khi mất đa số.

### Lab E — mất khu vực và chuyển sang standby (giả lập)

1. Khởi động hai RabbitMQ clusters **độc lập** A/B, mỗi cluster có user/definitions riêng.
2. Thiết lập exchange federation hoặc bridge/outbox replay được cấu hình đúng; không vừa bật nhiều tuyến duplicate ngoài kế hoạch.
3. Gửi event IDs từ A, đo thời gian nhận ở B và replication lag.
4. Mô phỏng A không truy cập được trong lab, **fence producer A**.
5. Chuyển publisher/consumer test traffic sang B, replay IDs còn thiếu từ nguồn an toàn khi có.
6. Đo event gap, business RTO, lag và backlog drain.
7. Thực hiện **failback có kiểm soát** sau đối soát, không mở hai active writers đồng thời.

**Điều kiện đạt:** Có bằng chứng standby thực sự mang message/routing cần thiết; không khẳng định RPO=0 chỉ vì federation link từng “running”.

### Lab F — restore definitions sai/khác version và xử lý INCONCLUSIVE

1. Chuẩn bị một definitions JSON trong staging và một broker DR có topology khác.
2. Chạy validation/diff trước khi import, phát hiện queue type mismatch hoặc policy thiếu plugin.
3. **Dừng import có rủi ro** theo stop condition; không tự reset queue để cho test PASS.
4. Tạo broker DR **mới** có version/plugins phù hợp, import definitions đã kiểm.
5. Ghi quyết định GO/NO-GO, thời gian sửa sai và ảnh hưởng tới RTO.

**Điều kiện đạt:** Biết đặt kết quả **ABORTED_SAFETY** hoặc **INCONCLUSIVE** khi evidence/compatibility không đủ, không sửa dữ liệu sống để làm đẹp KPI.

### Lab G — thử ứng cứu theo tabletop và incident clock

1. Một nhóm đóng vai monitoring, một nhóm on-call, một nhóm backup/storage, một nhóm application owner.
2. Giả lập outage lúc `T0=10:00:00Z`; giữ nguyên mốc dù alert bị trễ.
3. Phát kịch bản: “file definitions còn, backup message stores thiếu một node, source outbox replayable”.
4. Nhóm phải lựa chọn **replay/outbox hoặc restore** theo risk, có approval và stop conditions.
5. Ghi `T_detect`, `T_ack`, `T_broker_up`, `T_business_ready` và `T_backlog_caught_up`.
6. Tính measured RPO/RTO bằng evidence; nếu manifest thiếu ID, kết luận **INCONCLUSIVE**.
7. Chốt postmortem action items có owner và deadline.

**Điều kiện đạt:** Báo cáo DR đủ căn cứ, không dùng thời điểm Pod Running làm mốc cuối RTO nếu business flow còn lỗi.

## 22. Ma trận nghiệm thu sau khôi phục

Một restore “PASS” phải chứng minh **đúng phạm vi đã cam kết**. Dùng bảng sau trong buổi diễn tập:

| Nhóm | Điều kiện nghiệm thu | Nguồn evidence |
| --- | --- | --- |
| Artifact | Backup đúng ID, checksum, phiên bản, đủ nodes | Backup manifest/storage logs |
| Secrets | Cookie/AMQP credentials/TLS/certs khớp môi trường DR | Secret store audit |
| Node identity | Nodenames giữ đúng, không khởi tạo DB trắng ngoài ý muốn | `rabbitmq-diagnostics status` |
| Cluster membership | Nodes cần thiết online, không partition không dự kiến | `cluster_status` |
| Queue availability | Mọi critical queues có quorum/leader | `quorum_status` |
| Topology | Vhosts, exchanges, bindings, queue types, policies đúng | Definitions diff |
| Publisher | Confirm ACK và không return theo routing contract | Java/Spring metrics |
| Consumer | Manual ACK sau business DB commit | Consumer/inbox audit |
| Logical data | Missing IDs trong allowance, duplicates đã dedup | Reconciliation manifest |
| RPO | Measured <= objective theo accepted boundary | ID/time report |
| RTO | Business-ready time - outage time <= objective | Incident timeline |
| Backlog | Drain time và oldest message age trong SLO | Queue/app metrics |
| Security | DR endpoint isolation, least privilege, audit đầy đủ | Network/RBAC review |
| Failback | Có fencing/traffic ownership, không tạo loop | Cutover checklist |

**Go/no-go:** Nếu critical queue không có quorum, user permissions sai hoặc canary returns tăng, chưa được đưa production traffic vào DR dù import definitions báo success. Với luồng thanh toán, **unknown outcome** và **duplicate effect** phải được giải quyết bằng đối soát nghiệp vụ, không được che bằng queue clearing.

### 22.1. Mẫu báo cáo DR rehearsal

```text
Exercise ID: DR-2026-11-28-LAB
Scope: orders.created / orders.billing quorum queue
Scenario: full primary RabbitMQ loss + outbox replay

RPO objective: <= 5 minutes, zero unrecoverable accepted events
RTO objective: <= 30 minutes to business-ready
Catch-up SLO: <= 45 minutes

Outage start (UTC): ...
Detect/ack/restore start: ...
Cluster healthy: ...
Critical queue quorum ready: ...
Publish + business consume healthy: ...
Backlog caught up: ...

Accepted IDs count: ...
Restored durable IDs count: ...
Replayable IDs count: ...
Recovered unique IDs count: ...
Unexpected missing IDs: ...
Duplicate physical deliveries: ...
Duplicate business side effects: ...

Backup/definitions IDs: ...
RabbitMQ/OTP versions: ...
Node names and PVC/volume mapping: ...
Checksum and KMS key reference: ...

Measured RPO: ...
Measured RTO: ...
Measured catch-up time: ...
Result: PASS | FAIL | INCONCLUSIVE | ABORTED_SAFETY
Evidence links: ...
Incident Commander and approvers: ...
Lessons learned and owner actions: ...
```

Không báo cáo mục tiêu như dữ liệu quan sát. Mọi dấu `...` phải được điền từ logs/metrics/runbook audit; nếu không thu thập được dữ liệu quan trọng, ghi **UNKNOWN/INCONCLUSIVE** thay vì suy đoán.

## 23. Người chịu trách nhiệm, quy trình phản ứng và stop conditions

Một phương án DR không có chủ sở hữu sẽ làm RTO tăng ngay trong phút đầu: người vận hành không biết ai được phép fence producers, ai có backup key, ai có quyền đổi DNS và ai xác nhận business event đã xử lý.

### 23.1. Bảng trách nhiệm tối thiểu

| Vai trò | Quyết định/tác vụ | Bằng chứng |
| --- | --- | --- |
| **Incident Commander** | Xác định scope, ưu tiên, phê duyệt cutover/abort | Incident log, timestamps |
| **RabbitMQ operator** | Node/cluster health, quorum, configuration/restore | CLI output, versions, queue inventory |
| **Storage/backup owner** | Chọn backup set, checksum, KMS, mount/PVC restore | Backup manifest và integrity report |
| **App producer owner** | Fencing writes, outbox watermark, replay safe | Accepted event IDs, confirm/return |
| **App consumer owner** | Idempotent processing, inbox/reconciliation | Business commit IDs |
| **Security/identity** | Secrets/TLS/permissions, DR network isolation | RBAC/secret audit |
| **SRE/observability** | RPO/RTO clock, SLI, alerting, evidence capture | Monitoring snapshots |
| **Business owner** | Chấp nhận SLO/data loss allowance và go-live | Approval, post-incident review |

Ở tổ chức nhỏ một người có thể giữ nhiều vai trò, nhưng **trách nhiệm phê duyệt thay đổi có rủi ro mất dữ liệu phải được công bố rõ**. Không để người chạy script restore tự sửa định nghĩa RPO sau khi thấy kết quả không đạt.

### 23.2. Stop conditions

**Dừng diễn tập/cutover** ngay khi có một trong các điều kiện:

1. Không xác định được **volume/PVC và Erlang nodenames** của backup.
2. Backup set thiếu node/artifact cần thiết, checksum sai hoặc khóa giải mã không truy cập được.
3. Nghi ngờ DR cluster đang kết nối nhầm **production cluster**.
4. Snapshot đang được restore có phiên bản/disk format không tương thích.
5. Có bằng chứng message stores của hai thời điểm bị trộn hoặc operators định sửa Raft/Mnesia files trực tiếp.
6. Critical quorum queue thiếu majority mà runbook yêu cầu force recover không được phê duyệt.
7. Producers ở primary và standby **đồng thời active** ngoài thiết kế.
8. Canary publish returns/NACK tăng hoặc consumer tạo business duplicate.
9. Việc diễn tập có nguy cơ ảnh hưởng sản xuất hoặc vượt ngân sách tài nguyên.
10. Không có nguồn event ID audit để kết luận data loss nhưng đội định tuyên bố PASS.

**Dừng an toàn** không phải thất bại vô nghĩa: nó giúp ngăn một lỗi restore biến thành sự cố mất dữ liệu nghiêm trọng hơn. Báo cáo `ABORTED_SAFETY` cùng evidence và action khắc phục.

### 23.3. RTO giảm từ thao tác nào?

| Nút thắt | Cách giảm có kiểm chứng |
| --- | --- |
| Nhận biết sự cố chậm | Synthetic canary + alert theo flow, không chỉ node up |
| Không biết ai có quyền xử lý | On-call roster, cấp access trước, break-glass audit |
| Backup restore chậm | Pre-provision DR capacity, pretest snapshot copy/IO |
| Khôi phục node name sai | Inventory versioned hostname/nodename/PV mapping |
| Queue thiếu quorum lâu | Correct placement, member health, dry-run leader failure |
| Secrets/TLS quên trên DR | Runbook credential/cert recovery và test rotation |
| Application reconnect lâu | Multi-host endpoints, connection recovery, outbox |
| Backlog drain quá lâu | Đo consumer capacity, prewarm dependencies |
| Dữ liệu trùng/thiếu sau restore | Inbox/outbox/idempotency và ID reconciliation automation |
| DNS failover trễ | Quy trình traffic routing, low-risk rehearsals, fencing |

Không đánh đổi **RPO/safety** lấy RTO một cách mù quáng. Ví dụ bỏ qua checksum hoặc force reset quorum để broker lên nhanh có thể tạo kết quả tệ hơn dù đồng hồ service-up ngắn đi.

## 24. Những hiểu lầm thường gặp

### 24.1. “Ba node quorum nghĩa là không cần backup”

Quorum queue có thể chịu mất minority members, nhưng không bảo vệ khỏi xóa queue, xóa toàn cluster/PVs, sai policies, ransomware hoặc dữ liệu bị xóa logic. Cần **source replay hoặc backup độc lập** cho failure mode đã cam kết.

### 24.2. “Export definitions mỗi 5 phút là RPO 5 phút”

Definitions chỉ chứa topology, không có message payloads. Với luồng cần khôi phục message cũ, RPO về dữ liệu **không được bảo đảm** bởi file definitions, bất kể tần suất.

### 24.3. “Có snapshot volume là restore được RabbitMQ cluster”

Snapshot mỗi PV khi cluster vẫn ghi có thể không nhất quán giữa nodes, definitions và message stores. RabbitMQ khuyến nghị dừng node trước khi copy messages và dừng cả cluster khi backup replicated queues. Phải diễn tập restore với **đúng nodenames và đồng bộ data boundary**.

### 24.4. “Chỉ cần khôi phục latest queue depth”

Queue count chỉ là số thời điểm, không chứa danh tính logical event. Một queue có thể trống vì consumer đã xử lý thành công, hoặc vì dữ liệu mất. Dùng **accepted IDs/outbox/inbox audit**.

### 24.5. “Broker Running = RTO đạt”

Publisher có thể vẫn bị block vì disk alarm, quorum queue chưa có majority, TLS credentials sai hoặc consumer DB không kết nối được. RTO kết thúc theo **business readiness** đã định nghĩa.

### 24.6. “Backup cũ không gây duplicate”

Khôi phục snapshot trước lúc consumer ACK có thể phát lại messages đã tạo business side effects sau snapshot. Consumer phải idempotent; một restore có thể **đồng thời tạo thiếu event mới và trả lại event cũ**.

### 24.7. “Federation đang running = standby RPO 0”

Federation bất đồng bộ, chỉ copy những events phù hợp routing/downstream bindings. Standby có thể lag khi mạng gián đoạn và không có lịch sử event trước link. Cần đo **IDs lag** và replay path.

### 24.8. “Publisher confirm ACK = consumer đã xử lý”

Broker confirm giúp publisher biết publish được broker chấp nhận, **không có nghĩa consumer đã commit database**. Consumer ACK, inbox/DB commit và business state là các lớp đo riêng.

### 24.9. “Đổi hostname rồi mount lại volume là được”

RabbitMQ node data được định danh bởi Erlang nodename; đặc biệt khi có quorum queues/streams, node renaming trong disk restore **không được hỗ trợ**. Giữ tên gốc và volume đúng node.

### 24.10. “Restore thất bại thì thử reset vài lần”

`reset`/`force_reset`/`forget_cluster_node` có hậu quả với local data và quorum membership. Trước khi thực hiện, phải phân loại node lỗi, backup, surviving quorum và recovery plan. Nhiều thao tác reset mù quáng có thể khiến phương án phục hồi tốt ban đầu không còn.

## 25. Checklist triển khai một chính sách DR khả dụng

| Hạng mục | Điều kiện đạt |
| --- | --- |
| BIA | Mỗi critical flow có RPO/RTO/catch-up SLO riêng |
| Scope | Vhosts, exchanges, queue types, DLQ, streams, DB/outbox và secrets được inventory |
| Acceptance boundary | Định nghĩa event được chấp nhận tại DB commit hay broker confirm |
| Logical IDs | Có eventId ổn định, timestamps UTC và nguồn audit ở failure domain phù hợp |
| Topology protection | Definitions export có version, checksum, secret protection |
| Message protection | Cold backup nhất quán hoặc replay/standby path chứng minh được |
| Node identity | Nodenames, mounts/PVCs, RabbitMQ/OTP versions được lưu ngoài cluster |
| HA | Quorum members/placement và failed-node budget đã kiểm tra |
| Backup frequency | Đủ biên độ với RPO, có cảnh báo job failures và backup age |
| Offsite/immutability | Artifact ở failure domain độc lập, encryption và retention rõ |
| Security | Cookie/TLS/AMQP/KMS keys có kế hoạch recovery và quyền tối thiểu |
| Restore procedure | Runbook, owners, approvals, go/no-go và stop conditions |
| Client behavior | Publisher confirms, mandatory returns, consumer ACK, idempotency |
| Business replay | Outbox/CDC/stream journal còn sống qua thảm họa |
| RPO verification | So accepted/recovered/missing IDs, phát hiện gaps/duplicates |
| RTO verification | Đo outage-to-business-ready trên đồng hồ chuẩn, không dừng tại broker up |
| Monitoring | Last verified backup, replication lag, age of pending events, restore drills |
| Rehearsal | Tối thiểu lab definitions restore, node backup restore, quorum failover, region DR |
| Evidence | Manifest, checksum, logs/metrics, business receipts, signed drill report |
| Continuous improvement | Postmortem, action owner, deadline, diễn tập lại sau thay đổi version/topology |

**Một chính sách DR tốt phải cho phép đội vận hành trả lời ba câu hỏi bằng dữ liệu:** (1) *Sự kiện nào đã được chấp nhận trước sự cố?* (2) *Sự kiện nào còn có thể khôi phục hoặc đã được business xử lý?* (3) *Mất bao lâu từ gián đoạn tới khi nghiệp vụ chạy lại?*

## 26. Câu hỏi tự kiểm tra

1. RPO và RTO khác nhau thế nào? Vì sao “backup mỗi 15 phút” không tự chứng minh RPO ≤ 15 phút?
2. Một hệ thống có RPO 5 phút, bản backup mới nhất có recovery boundary 09:30 và sự cố 09:59: measured backup-point RPO là bao nhiêu?
3. Tại sao RTO thường bắt đầu ở thời điểm mất dịch vụ, không phải lúc on-call nhận cảnh báo?
4. Sự khác nhau giữa `T_broker_up`, `T_business_ready` và `T_backlog_caught_up` là gì?
5. Export definitions JSON chứa những đối tượng nào và **không** chứa thứ gì?
6. Vì sao password hashes và federation/shovel runtime parameters trong definitions cần được bảo vệ?
7. Lệnh CLI nào export/import definitions mà không cần Management plugin?
8. Vì sao một definitions import PASS không chứng minh message RPO PASS?
9. RabbitMQ khuyến nghị trạng thái node nào khi copy message store làm backup?
10. Với replicated queues, vì sao nên dừng cả cluster để lấy cold backup nhất quán?
11. Vì sao snapshot từng PV ở các thời điểm khác nhau khi cluster đang ghi có thể tạo inconsistency?
12. Khi restore disk data, tại sao cần cùng chính xác Erlang nodename?
13. Khi có quorum queues hoặc streams, việc rename node trước restore có được hỗ trợ không?
14. Data directory của RabbitMQ có những loại thư mục message store nào?
15. Persistent volume/PVC có tương đương backup ngoài cluster không? Vì sao?
16. Một quorum queue ba members có thể mất tối đa bao nhiêu member mà còn đa số?
17. Replication quorum có bảo vệ khỏi admin xóa nhầm queue hoặc mất toàn bộ region không?
18. Khi message đã consumer-ACK sau snapshot rồi được restore từ snapshot cũ, rủi ro gì xảy ra?
19. Vì sao một consumer cần inbox/unique event ID để không xử lý nghiệp vụ trùng?
20. Publisher confirms có chứng minh consumer đã commit database không?
21. `basic.return` có thể xảy ra cùng publisher confirm ACK không, và ảnh hưởng gì tới acceptance boundary?
22. Một outbox chỉ hỗ trợ RPO gần 0 khi đáp ứng những điều kiện về bảo vệ DB và replay nào?
23. Exchange Federation và Shovel khác nhau thế nào đối với DR copy/move semantics?
24. Tại sao standby cluster có link bất đồng bộ không mặc nhiên RPO=0?
25. Fencing primary writers quan trọng thế nào trước khi chuyển traffic sang DR region?
26. Một message đã publish nhưng chưa có confirm lúc mất mạng nên được phân loại là gì?
27. Nếu restored queue có IDs E100, E105 và E110 nhưng E107 bị thiếu, có thể dựa vào ID lớn nhất E110 để kết luận không mất dữ liệu không?
28. Vì sao cần kiểm TTL, DLQ và stream retention khi tính LostSet?
29. Kể ít nhất năm trường trong backup manifest để restore đúng node và version.
30. Checksum đúng có đủ chứng minh một RabbitMQ snapshot nhất quán không?
31. Vì sao RTO đo tới Pod Running có thể thấp hơn RTO nghiệp vụ thật?
32. Khi producer/consumer ở DR hoạt động nhưng backlog còn nhiều, nên báo cáo những mốc nào?
33. Nếu mỗi phút có 1.000 events mới và backlog ban đầu 60.000, consumer xử lý 1.500 events/phút, drain time lý thuyết là bao lâu?
34. Tại sao một queue trong cluster có thể không có quorum dù `cluster_status` thấy ba nodes?
35. Những trường hợp nào bắt buộc dừng restore/cutover để tránh làm mất dữ liệu?
36. Khi backup job status là success nhưng bản offsite chưa upload xong, có được coi là bảo vệ RPO ngoài region không?
37. Vì sao không nên phục hồi một snapshot node cũ vào cluster mới bằng `join_cluster` mà không có phân tích?
38. Cần diễn tập những dạng lỗi nào để chứng minh DR đáp ứng cả node failure lẫn mất cả region?
39. Bản báo cáo nào sẽ là **INCONCLUSIVE** dù broker lên thành công?
40. Những tín hiệu nào phải được lưu để phân biệt PASS với FAIL về RPO và RTO?

## Tài liệu tham khảo

- [RabbitMQ — Backup and Restore](https://www.rabbitmq.com/docs/backup): definitions vs message stores, backup node đã dừng, whole-cluster backup và yêu cầu exact node name khi restore.
- [RabbitMQ — Schema Definition Export and Import](https://www.rabbitmq.com/docs/definitions): `rabbitmqctl export_definitions`/`import_definitions`, Management API, bảo mật definitions và boot-time imports.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): confirm ACK/NACK, mandatory returns, consumer ACK và giới hạn kết quả UNKNOWN.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): member majority, data safety guarantees, publisher confirms và queue failure behavior.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): retention, segment log, offsets và replay semantics.
- [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering): node identity, membership, join/forget semantics và node recovery.
- [RabbitMQ — Clustering and Network Partitions](https://www.rabbitmq.com/docs/partitions): majority, leader failover, availability và pending confirms.
- [RabbitMQ — Federated Exchanges](https://www.rabbitmq.com/docs/federated-exchanges): asynchronous cross-region event copy và routing limitations.
- [RabbitMQ — Federation Plugin](https://www.rabbitmq.com/docs/federation): upstream/downstream, links, failover và cấu hình.
- [RabbitMQ — Shovel](https://www.rabbitmq.com/docs/shovel): republish/move semantics, reconnect và `on-confirm`.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): publisher/consumer failure cases, retries và operational resiliency.
- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist): disk/memory headroom, topology, monitoring và production operational assumptions.
- [RabbitMQ — Upgrading RabbitMQ](https://www.rabbitmq.com/docs/upgrade): backup trước upgrade, supported version path và quorum-critical prechecks.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): operational health và queues/node metrics.
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): metrics endpoints và visualization.
- [Spring AMQP — Connections](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): connection recovery, correlated publisher confirms/returns và listener recovery.
- [Spring AMQP — Template](https://docs.spring.io/spring-amqp/reference/amqp/template.html): RabbitTemplate publisher confirm và CorrelationData.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PVC/PV lifecycle, StorageClass và reclaim policy.
- [Docker — Volumes](https://docs.docker.com/engine/storage/volumes/): lifecycle và tính bền vững của data volumes.

**Ghi nhớ:** **RPO** phải được kiểm chứng bằng những **logical events đã được chấp nhận nhưng còn/không còn khôi phục được**; **RTO** phải được đo tới khi **luồng nghiệp vụ thực sự hoạt động**, không chỉ broker boot xong. RabbitMQ definitions JSON **không chứa messages**; message-store backup cần sự nhất quán và exact node names; quorum replication bảo vệ một số lỗi node nhưng **không thay thế backup/replay**. Muốn kế hoạch DR đáng tin cậy, phải kết hợp **bảo vệ dữ liệu**, **điều phối khôi phục**, **replay có idempotency**, **diễn tập lỗi thật** và **báo cáo có bằng chứng**.
