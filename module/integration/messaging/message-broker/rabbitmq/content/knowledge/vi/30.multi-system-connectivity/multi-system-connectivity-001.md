# Vì sao không kéo giãn cluster tùy tiện qua đường mạng WAN

## 1. Bài toán: muốn RabbitMQ hoạt động ở nhiều khu vực

Giả sử hệ thống thương mại điện tử có dịch vụ đặt hàng tại một trung tâm dữ liệu ở Hà Nội và dịch vụ xử lý tồn kho tại một khu vực khác. Cả hai đều dùng RabbitMQ để trao đổi sự kiện. Đội vận hành nhận thấy một cluster RabbitMQ ba node hoạt động tốt trong một mạng nội bộ và đề xuất: **“Chỉ cần đưa một node tới trung tâm dữ liệu khác, nối VPN, cho node join cluster là đã có RabbitMQ đa vùng.”**

Đề xuất đó có thể khiến hệ thống **kém sẵn sàng hơn** thay vì chịu lỗi tốt hơn. RabbitMQ cluster không chỉ là danh sách các địa chỉ AMQP: các node cần phối hợp metadata, phân phối trạng thái và, với quorum queues hoặc streams, trao đổi dữ liệu/phiếu đồng thuận. WAN có độ trễ, mất gói, jitter, giới hạn băng thông và nguy cơ đứt tuyến cao hơn mạng nội bộ ổn định. Thêm node qua WAN có thể biến một gián đoạn mạng vốn chỉ ảnh hưởng kết nối giữa hai khu vực thành sự cố ảnh hưởng tới **khả năng phục vụ message** của cả cluster.

Bài học thuộc chương **Kết nối nhiều hệ thống**, module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Module hướng tới xây dựng hệ thống nhắn tin bất đồng bộ với exchange, queue, binding, routing và gửi nhận qua Java/Spring AMQP; kết hợp publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

Sau bài học, bạn có thể:

1. Giải thích sự khác nhau giữa **cluster membership** và **tích hợp giữa các cluster**.
2. Phân tích độ trễ WAN, mất kết nối, network partition, băng thông và majority đối với quorum queues.
3. Nhận diện vì sao **ba node ở hai vùng** không tự đảm bảo khả năng chịu mất một vùng.
4. Chọn giữa một cluster có các node đặt gần nhau, các cluster độc lập nối qua **Shovel**, **Federation** hoặc bridge ở tầng ứng dụng.
5. Thiết kế at-least-once forwarding, idempotency, retry/DLQ, bảo mật và quan sát end-to-end cho dữ liệu liên vùng.
6. Lập ma trận kiểm thử và runbook cho sự cố WAN thay vì chờ một VPN “luôn ổn định”.

## 2. Cluster không giống mạng lưới các broker độc lập

### 2.1. RabbitMQ cluster là một đơn vị phối hợp chặt

Cluster nhiều node cung cấp một không gian metadata chung để ứng dụng có thể khai báo exchange, queue, binding và sử dụng một vhost logic. Tuy nhiên **message data không được tự động sao chép tới mọi node** chỉ vì các node cùng cluster.

- Classic queue thông thường có dữ liệu tại một node; cluster membership không biến nó thành ba bản sao.
- Quorum queue dùng **Raft** và các voting members đã được bố trí cho queue đó, không lấy đa số từ toàn bộ số RabbitMQ nodes theo cách trực tiếp.
- Streams có leader và replica riêng; vị trí replica, network và khả năng giữ log vẫn cần được thiết kế.
- Connection AMQP của Java/Spring vẫn là kết nối tới một broker endpoint; mất endpoint cần client recovery/reconnect và không tự đảm bảo đúng một lần thực thi nghiệp vụ.

Các node trong cluster liên lạc bằng cơ chế Erlang distribution và các giao thức nội bộ, không chỉ qua AMQP port `5672`. Do đó cấu hình “firewall cho Java kết nối được” **không đủ** để xác nhận một cluster kéo qua WAN sẽ khỏe mạnh.

### 2.2. Tích hợp giữa cluster là hai miền lỗi tách biệt

Khi dùng hai cluster riêng, mỗi cluster có vòng đời, node membership và cơ chế quorum **cục bộ**. Một cầu chuyển message dùng Shovel/Federation hoặc dịch vụ tích hợp chạy giữa chúng:

```mermaid
flowchart LR
    subgraph A["Vùng A: RabbitMQ cluster riêng"]
      PA[Order Service] --> XA{{orders.events.x}}
      XA --> QA[(orders.outbound.q)]
    end
    QA --> BR[Shovel / Federation / bridge]
    BR -->|WAN TLS, retry| XB
    subgraph B["Vùng B: RabbitMQ cluster riêng"]
      XB{{inventory.inbound.x}} --> QB[(inventory.inbound.q)]
      QB --> IB[Inventory Service]
    end
```

Đây là mô hình **chuyển message qua ranh giới hệ thống**: khi WAN bị đứt, các queue ở nguồn vẫn có thể giữ backlog theo giới hạn lưu trữ và chính sách, thay vì buộc hai cluster trở thành một nhóm đồng thuận trải xa. Tuy nhiên **cross-cluster delivery là một vấn đề độ tin cậy riêng**: không có atomic transaction tự động giữa hai broker, có thể duplicate, chậm hoặc mất message nếu cấu hình không bền vững.

| Tiêu chí | Một cluster kéo dài qua WAN | Hai cluster độc lập kết nối qua bridge |
| --- | --- | --- |
| Membership | Một tập node/metadata liên kết chặt qua WAN. | Mỗi khu vực có membership riêng. |
| Giao tiếp inter-node | Phụ thuộc WAN cho một phần hoạt động nội bộ; quorum traffic có thể đi qua WAN. | Quorum/data replication có thể giữ cục bộ; WAN dành cho luồng sự kiện giữa cluster. |
| Khi đường WAN đứt | Có thể tạo partition, mất leader/quorum ở một số queue và làm thao tác cluster bị ảnh hưởng. | Mỗi cluster có thể tiếp tục xử lý công việc nội vùng; cầu chuyển dừng/tích backlog. |
| Độ trễ một publish | Có thể phụ thuộc RTT liên vùng khi cần xác nhận từ member khác. | Publish nội vùng thường không phải đợi broker vùng kia; liên vùng eventual. |
| Độ nhất quán | Tính nhất quán theo cơ chế queue/cluster, đổi bằng độ trễ và availability. | Eventual consistency giữa hai hệ thống; phải thiết kế dữ liệu và thứ tự. |
| Vận hành | Một cluster lớn, phụ thuộc nhiều liên kết mạng, rollout phối hợp. | Hai cluster riêng; phải quản lý bridge, retry, deduplication, observability. |
| Dự phòng vùng | Không tự có chỉ bằng vị trí node; majority quyết định. | Có thể phân tách lỗi tốt hơn, nhưng DR cần thiết kế replicate và recovery riêng. |

## 3. WAN tác động cụ thể lên RabbitMQ như thế nào?

### 3.1. Round-trip time (RTT) và đường ghi đồng thuận

Trong quorum queue, leader cần phối hợp với các voting members để commit entry theo quy tắc đa số. Khi đa số members bao gồm node ở xa, **latency của publish/confirm có thể chịu ảnh hưởng của RTT WAN và biến động mạng**.

Ví dụ giả định để hình dung, không phải số liệu benchmark của RabbitMQ:

| Liên kết | RTT minh họa | Đặc điểm |
| --- | --- | --- |
| Các node cùng datacenter/AZ | 0,5–2 ms | Tương đối ổn định, thuận lợi cho replication. |
| Hai khu vực xa nhau qua WAN | 40–100 ms | Jitter, packet loss và độ trễ có thể biến động. |
| Đường liên vùng gặp sự cố | Timeout hoặc nhiều giây | Có thể phải phát hiện lỗi, bầu leader hoặc mất majority. |

Không suy rằng một message luôn mất đúng **một RTT** để commit; đường xử lý có pipelining/batching, disk flush, scheduling và cơ chế cụ thể của RabbitMQ. Điều đúng cần nhớ là **một thành viên đồng thuận nằm xa có thể nằm trên đường tới hạn của việc commit**. Nếu 100 ms RTT đi vào một phần đường xác nhận, việc tăng `publisher confirm timeout` chỉ che được triệu chứng, không loại bỏ phụ thuộc vào WAN.

### 3.2. Network jitter, mất gói và throughput

Đường WAN có thể bị congestion, packet loss, retransmission hoặc thay đổi tuyến. Điều này ảnh hưởng đồng thời:

1. Heartbeat và việc xác định node có còn liên lạc được hay không.
2. Chuyển dữ liệu replication giữa các quorum/stream members.
3. AMQP connections của các ứng dụng kết nối từ xa.
4. Độ trễ publisher confirms và tiến độ consumer.
5. Khả năng khôi phục/catch-up sau khi một node offline trở lại.

Khi một replica rớt lại xa hoặc băng thông không đủ, “cluster còn 3 running nodes” chưa chứng minh queue đang giữ replica bắt kịp hoặc có khả năng chịu thêm lỗi. Đo **replication health, quorum, disk I/O, TCP retransmissions và confirm latency**, không chỉ ping thành công.

### 3.3. Network partition: mỗi khu vực đều cho rằng phía kia hỏng

Giả sử hai bên của đường WAN vẫn hoạt động bình thường trong mạng nội bộ, nhưng không thể liên lạc với nhau. Các node có thể nhìn nhận cluster bị phân mảnh. RabbitMQ có các cơ chế và tùy chọn xử lý network partitions theo phiên bản, nhưng **không có một setting nào biến đường WAN kém ổn định thành mạng LAN**.

Quorum queues cần majority: chỉ phía có đủ voting members mới có thể tiếp tục quyết định các thao tác yêu cầu đồng thuận. Phía thiểu số không thể tự xử lý ghi một cách bình thường mà không đánh đổi tính nhất quán. Đây là lựa chọn nhất quán/khả dụng dưới partition, không phải một lỗi có thể “sửa” bằng cách tăng timeouts vô hạn.

### 3.4. Càng nhiều node không có nghĩa càng sẵn sàng

Số node không nói lên phân bố failure domains hoặc replica placement. Một cluster 5 node nhưng có 3 quorum members cùng datacenter vẫn chịu rủi ro mất datacenter đó. Ngược lại, thêm replica qua WAN có thể tăng số miền lỗi nhưng cũng tăng phụ thuộc vào chất lượng liên vùng.

**Mục tiêu thiết kế** là phân bổ membership của **từng queue/stream** theo failure domains và yêu cầu RTO/RPO, chứ không chỉ tăng `rabbitmqctl cluster_status` từ ba lên năm tên node.

## 4. Bài toán majority: ba node trải trên hai khu vực

Ví dụ quorum queue có 3 voting members; để đạt đa số cần **2 phiếu**. Nếu hai members ở vùng A và một ở vùng B:

```mermaid
flowchart TB
    subgraph A["Vùng A: 2 voting members"]
      A1["mq-a1: voter"] --- A2["mq-a2: voter"]
    end
    subgraph B["Vùng B: 1 voting member"]
      B1["mq-b1: voter"]
    end
    A1 <-. "WAN / có thể partition" .-> B1
    A2 <-. "WAN / có thể partition" .-> B1
```

| Sự cố giả định | Còn bao nhiêu phiếu trên phía đang xét? | Hệ quả đối với quorum queue 3 members |
| --- | --- | --- |
| Mất `mq-a1`, còn `mq-a2` + `mq-b1` liên lạc tốt | 2/3 | Còn majority, nhưng phải phối hợp qua WAN. |
| WAN đứt, vùng A còn cả hai members | 2/3 ở A | Phía A có thể tiếp tục phục vụ nếu leader/election ổn; phía B đơn lẻ không có majority. |
| Vùng A mất điện hoàn toàn | 1/3 ở B | Vùng B **không có majority**, dù node B vẫn khỏe và vẫn chứa bản sao dữ liệu. |
| Mất `mq-b1`, vùng A còn hai members | 2/3 ở A | Queue có thể tiếp tục, nhưng đã giảm khả năng chịu thêm lỗi. |

Như vậy **“có replica ở vùng B” không đồng nghĩa “mất cả vùng A thì B vẫn tiếp tục phục vụ”**. Đổi số member, force recovery hoặc cố tình hạ quorum không phải một chiến lược HA bình thường: những hành động đó có thể gây mất dữ liệu hoặc phá các bất biến nhất quán.

Để đặt một voting member ở **ba khu vực tách biệt** (mỗi nơi 1/3), vẫn cần **hai khu vực liên lạc được với nhau** để có majority. Nếu mạng giữa các khu vực thường xuyên đứt, cả latency và availability của queue đều có nguy cơ. Không nên chọn kiến trúc ba vùng chỉ vì nó đẹp trên sơ đồ mà thiếu SLO/benchmark/failure simulation.

### Quorum không tính theo số broker đang chạy

Một quorum queue chỉ có members `mq-a1`, `mq-a2`, `mq-b1` cần 2/3 phiếu, **kể cả cluster có thêm 5 broker nodes khác không chứa member của queue này**. Thêm node mới mà không đưa nó vào membership queue **không giúp queue vượt qua sự cố quorum hiện tại**.

## 5. Vì sao chỉnh timeout không phải giải pháp thiết kế?

Một phản ứng dễ gặp khi cluster WAN không ổn định là tăng heartbeat, network timeout, client connection timeout, publisher confirm timeout hoặc giảm detection sensitivity. Các tham số này có thể cần điều chỉnh theo số liệu đo, nhưng không thay đổi các thực tế:

- Đường WAN có lúc không truyền được gói tin.
- Majority yêu cầu member liên lạc đủ tin cậy.
- Replication traffic và client traffic cạnh tranh băng thông.
- Trong partition, một phía có thể không thể tiếp tục phục vụ quorum queue.
- Nếu failover kéo dài, ứng dụng có thể tích backlog, retry quá nhiều hoặc giữ connection giả định đã khỏe.

Tăng timeout quá cao có thể khiến lỗi được nhận ra **muộn hơn**, gây timeout dây chuyền ở request-reply hoặc web API. Giảm timeout quá thấp có thể kích hoạt reconnect/leader election không cần thiết trước các dao động ngắn. Vì vậy hãy **đặt timeout theo SLO, đo với tải thật và kiểm thử lỗi mạng**, không coi nó là một cách sửa mạng WAN về mặt logic.

## 6. Lựa chọn mặc định: mỗi vùng có cluster riêng, WAN dành cho luồng tích hợp

Với nhiều dịch vụ và khu vực, kiến trúc thường dễ kiểm soát hơn là:

1. Đặt các RabbitMQ nodes của một cluster trong một phạm vi mạng **độ trễ thấp và đủ ổn định** cho cơ chế clustering/quorum.
2. Tạo **cluster riêng** tại khu vực hoặc nhóm hệ thống độc lập nếu thực sự cần autonomy.
3. Chọn rõ **message nào cần chuyển** giữa hai cluster qua Shovel, Federation hoặc một bridge ứng dụng.
4. Để dịch vụ chủ động xử lý **eventual consistency**, duplicate, timeout, backlog và khôi phục sau WAN outage.
5. Thiết kế DR riêng cho database, message state và routing, vì một bridge không làm hai vùng có một transaction chung.

```mermaid
flowchart TB
    subgraph RA["Region A — cluster A"]
      OA[Order Service] --> EA{{orders.events.x}}
      EA --> QA[(orders.export.q)]
      EA --> LA[(orders.local-consumers.q)]
    end
    QA --> WAN[Shovel / application bridge<br/>WAN + TLS + bounded retry]
    WAN --> EB
    subgraph RB["Region B — cluster B"]
      EB{{integration.orders.x}} --> QB[(integration.orders.q)]
      QB --> IB[Inventory Service]
    end
    L[Event ID + version + idempotency key] -. contract .-> QA
    L -. contract .-> QB
```

Trong sơ đồ, mỗi cluster có thể dùng quorum queues và nhiều nodes **cục bộ**. Bridge chỉ chuyển loại event được phép ra ngoài vùng. Việc liên kết dữ liệu này không đòi hỏi cluster B là member của cluster A. WAN đứt có thể làm tích backlog ở `orders.export.q` nhưng không mặc nhiên phá quorum của `orders.local-consumers.q` nếu các thành viên cluster A vẫn khỏe.

**Điều kiện bắt buộc:** phải dự tính dung lượng backlog và tốc độ chuyển bù khi WAN hồi phục. Một queue lưu vô hạn mà không có capacity plan cuối cùng vẫn gây disk alarm và ngừng publisher. Thiết kế này cô lập nhiều loại lỗi, **không làm mất mọi rủi ro**.

## 7. Ba phương án tích hợp giữa các RabbitMQ brokers

### 7.1. Shovel: chuyển thông điệp có nguồn và đích rõ ràng

RabbitMQ Shovel phù hợp khi cần **lấy message từ một nguồn và chuyển tới một đích** xác định, có thể khác cluster hoặc vhost. Một Shovel worker đóng vai trò consumer ở phía nguồn và publisher ở phía đích. Phần triển khai chi tiết phụ thuộc phiên bản, plugin và cấu hình runtime parameters.

```mermaid
sequenceDiagram
    participant P as Publisher vùng A
    participant QA as Queue export vùng A
    participant S as Shovel worker
    participant XB as Exchange vùng B
    participant CB as Consumer vùng B

    P->>QA: Event E-101 (persistent)
    QA->>S: Delivery E-101
    S->>XB: Publish E-101 qua WAN/TLS
    XB-->>S: Broker confirm (khi cấu hình)
    S-->>QA: ACK nguồn sau confirm
    XB->>CB: Route E-101 vào queue đích
    CB-->>XB: ACK sau xử lý
```

Sơ đồ thể hiện **chính sách mong muốn** khi bridge dùng acknowledgment mode thích hợp, chẳng hạn Shovel với xác nhận từ đích trước khi ACK nguồn theo tính năng được phiên bản hỗ trợ. Không phải mọi mode đều có cùng độ tin cậy.

Các tình huống cần tính:

- Mất WAN trước khi message được gửi tới đích: Shovel không ACK nguồn nếu áp dụng chính sách confirm phù hợp; message có thể chờ/được giao lại.
- Đích đã nhận message nhưng xác nhận bị mất: bridge có thể retry và tạo **duplicate** tại đích.
- Source queue mất dữ liệu vì không durable/TTL/overflow: bridge không thể khôi phục message đã mất ở nguồn.
- Đích có exchange nhưng không có binding phù hợp: **publisher confirm ACK không chứng minh message đã vào queue đích**; cần mandatory returns/alternate exchange hoặc phép kiểm chứng định tuyến theo khả năng plugin.
- Broker nguồn/đích có alarm hoặc permission lỗi: Shovel có thể ngừng hoặc reconnect liên tục; phải theo dõi trạng thái worker và backlog.

**Shovel không tạo giao dịch nguyên tử xuyên hai brokers.** Cấu hình “ACK nguồn sau xác nhận đích” giúp giảm nguy cơ mất, đổi lại vẫn có duplicate trong cửa sổ mất kết nối.

### 7.2. Federation: liên kết luồng qua upstream/downstream

Federation cung cấp cơ chế liên kết brokers theo khái niệm **upstream** và các chính sách phù hợp; có thể dùng cho exchange federation hoặc queue federation tùy bài toán và hỗ trợ của phiên bản.

- **Exchange federation** thường dùng để đưa message từ một upstream exchange đến downstream exchange dựa trên cơ chế routing/binding của federation, không đơn giản là tạo một “bản sao toàn broker”.
- **Queue federation** có đặc tính khác với nhân bản queue đồng bộ: cần đọc đúng semantics phân phối/consuming của kiểu federation, không coi hai queues là một replicated quorum queue.
- Federation yêu cầu plugin, upstream definitions, policies, credentials, TLS và network connectivity đúng. Plugin enabled chỉ là **điều kiện cần**, không chứng minh liên kết đang chuyển message.
- Khi WAN đứt, theo dõi trạng thái liên kết, retry và backlog; message availability tùy topology nguồn/đích và cơ chế federation cụ thể.

Federation hữu ích khi muốn liên kết các exchange/queue theo policy và thay đổi tập bindings hơn là viết một ứng dụng bridge cho mọi routing key. Tuy nhiên thiết kế phải kiểm chứng **message flow thực tế**, độ trễ và hành vi failover ở phiên bản đang dùng.

### 7.3. Application bridge: consumer + publisher ở tầng dịch vụ

Một service Java/Spring AMQP có thể đọc message từ cluster A, chuyển đổi schema/lọc dữ liệu, rồi publish sang cluster B. Đây là giải pháp linh hoạt khi cần:

- Thay đổi format giữa hai hệ thống hoặc loại bỏ dữ liệu không được phép đi qua vùng.
- Áp dụng validation, business rule, correlation ID và audit riêng.
- Định tuyến tới nhiều đích, dùng retry/backoff, DLQ và một durable outbox.
- Tích hợp RabbitMQ với một hệ thống không dùng AMQP hoặc cần transformation phức tạp.

Nhưng một bridge tự viết **phải chịu trách nhiệm** về transaction boundary, publisher confirms, consumer ACK, backpressure, deduplication, alerting và scale. Nó không đương nhiên đáng tin cậy hơn Shovel/Federation.

### Bảng quyết định

| Nhu cầu | Mẫu nên đánh giá | Rủi ro/trade-off cần chấp nhận |
| --- | --- | --- |
| Chuyển rõ một tập message từ queue A sang exchange B | Shovel | Acknowledgement mode, routing và at-least-once duplicate. |
| Liên kết trao đổi message theo exchange/binding giữa brokers | Federation | Semantics upstream/downstream, link state, routing và compatibility. |
| Biến đổi schema, lọc PII, business enrichment, nhiều đích | Application bridge | Thêm code vận hành, outbox/confirm/idempotency và throughput. |
| Cần RPC trả lời ngay dưới RTT WAN thấp và tải nhỏ | API có deadline hoặc RPC messaging được thiết kế rõ | Phụ thuộc thời gian, timeout và outcome không chắc chắn. |
| Workflow xử lý vài phút xuyên vùng | Command/event + workflow ID + trạng thái bền vững | Eventual consistency, monitoring và retry. |
| Cần nhân bản dữ liệu theo site với RPO/RTO cụ thể | Kiến trúc DR được thiết kế riêng | Không thể chỉ enable plugin rồi khẳng định RPO=0 hoặc zero downtime. |

## 8. Message contract phải được thiết kế cho ranh giới liên vùng

Trong cluster đơn, một publisher/consumer có thể cùng sử dụng Java classes và môi trường triển khai. Qua WAN, hai hệ thống có thể upgrade độc lập, không đồng bộ giờ chạy và khác chính sách dữ liệu. Vì vậy message contract phải **tường minh và tương thích**.

Ví dụ event JSON cho một thông báo đã tạo đơn hàng:

```json
{
  "eventId": "evt-2026-00101",
  "aggregateId": "order-1001",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "sourceRegion": "region-a",
  "occurredAt": "2026-11-28T07:00:00Z",
  "traceId": "trace-6d91",
  "payload": {
    "currency": "VND",
    "totalAmount": "1250000"
  }
}
```

| Trường | Mục đích | Quy tắc |
| --- | --- | --- |
| `eventId` | ID logic ổn định của sự kiện xuyên các lần retry/forwarding. | Không tạo ID mới chỉ vì bridge retry. |
| `aggregateId` | Gom các sự kiện thuộc một đối tượng nghiệp vụ. | Không dùng làm ID chống trùng cho mọi loại event. |
| `eventType` | Quyết định consumer cần làm gì. | Version hóa contract; không suy từ tên queue đơn thuần. |
| `schemaVersion` | Cho phép nhiều service triển khai không cùng lúc. | Consumer xử lý version được hỗ trợ, không âm thầm diễn giải nhầm. |
| `sourceRegion` | Truy vết nguồn phát. | Không mặc định tính bảo mật chỉ từ header không được xác thực. |
| `occurredAt` | Phân tích thời gian và độ trễ cross-region. | Timestamp để quan sát, không thay thế sequence/ordering contract. |
| `traceId` | Liên kết log và distributed trace. | Không ghi secret/PII nhạy cảm vào trace. |

Message AMQP có thể mang `messageId = eventId`, `correlationId` và headers tương ứng để tiện quan sát. **RabbitMQ không tự deduplicate theo `messageId`**: ứng dụng phải dùng processed-event store hoặc một idempotency mechanism phù hợp.

### Thứ tự sự kiện không phải bất biến toàn WAN

Ngay cả khi một queue cho delivery theo thứ tự trong các điều kiện xác định, parallel consumers, retry, redelivery, nhiều Shovel workers, nhiều routes hoặc failover có thể thay đổi thứ tự **mà ứng dụng nhìn thấy**. Nếu `OrderCreated` và `OrderCancelled` cùng đi qua nhiều đường, consumer có thể thấy `OrderCancelled` trước.

Giải pháp ở tầng nghiệp vụ:

1. Dùng `aggregateId` và `aggregateVersion`/sequence được ghi một cách nhất quán tại nguồn.
2. Consumer kiểm tra version/state transition trước khi áp dụng side effect.
3. Với missing predecessor, có chính sách đợi có hạn, retry có budget hoặc reconciliation từ authoritative store.
4. Không sử dụng timestamp đơn thuần để quyết định tính hợp lệ nếu đồng hồ hoặc thời gian gửi có sai lệch.

## 9. Chống mất và trùng khi chuyển giữa hai cluster

### 9.1. Delivery semantics thực tế

| Bảo đảm kỳ vọng | Có tự động khi nối hai cluster? | Cách tiếp cận |
| --- | --- | --- |
| At-most-once: không lặp nhưng có thể mất | Phụ thuộc ack mode, durable topology và failure window. | Chỉ dùng khi mất dữ liệu chấp nhận được. |
| At-least-once: không âm thầm mất trong giả định về storage/confirm | Không chỉ từ việc bật plugin. | Durable source, confirm đích, ACK nguồn đúng thời điểm, retry/monitoring. |
| Exactly-once business side effects | **Không.** | Idempotent consumer + DB transaction/unique constraint/state machine. |
| Giữ nguyên thứ tự tuyệt đối nhiều vùng/nhiều queue | **Không.** | Sequence/partitioning và logic phục hồi thứ tự. |
| Đồng bộ tất cả trạng thái cluster qua WAN | **Không phải chức năng Shovel/Federation.** | Thiết kế replication của từng miền dữ liệu hoặc DR riêng. |

Sơ đồ cửa sổ lỗi của một bridge:

```mermaid
sequenceDiagram
    participant SA as Queue A
    participant BR as Bridge
    participant DB as Exchange B
    SA->>BR: Delivery E-101
    BR->>DB: Publish E-101
    DB-->>BR: Confirm ACK
    Note over BR: Crash trước khi ACK nguồn
    BR-xSA: ACK chưa tới
    SA->>BR: Redelivery E-101 sau restart
    BR->>DB: Publish lại E-101
    Note over DB: Consumer B phải chống trùng
```

Ngay cả với confirm ACK, nếu bridge crash sau khi đích nhận nhưng trước khi nguồn nhận ACK, event có thể gửi lại. Đó là **at-least-once delivery**, không phải lỗi “RabbitMQ nhân đôi vô cớ”.

### 9.2. Consumer idempotency

Ví dụ logic xử lý tại vùng B:

```text
BEGIN DATABASE TRANSACTION
  INSERT processed_event(consumer_name, event_id)
    VALUES ('inventory-sync', 'evt-2026-00101')
    ON CONFLICT DO NOTHING

  Nếu insert thực sự tạo bản ghi mới:
      Kiểm tra state/version của đơn hàng
      Thực thi tác động nghiệp vụ và lưu kết quả
  Nếu event đã được xử lý:
      Không lặp lại tác động
COMMIT
ACK message từ queue vùng B
```

Đây là thuật toán khái niệm (cú pháp `ON CONFLICT DO NOTHING` mang phong cách PostgreSQL), không phải đoạn code chạy độc lập. **Unique constraint** trên `(consumer_name, event_id)` và ranh giới transaction nghiệp vụ là những điểm quan trọng. Nếu ứng dụng ACK trước DB commit, có thể mất side effect; nếu DB commit thành công nhưng ACK thất bại, broker redeliver và idempotency ngăn tác động trùng.

### 9.3. Outbox khi sự kiện xuất phát từ một transaction nghiệp vụ

Nếu `Order Service` cần commit database rồi gửi `OrderCreated`, có cửa sổ lỗi giữa commit và publish. **Transactional outbox** ghi trạng thái đơn hàng và bản ghi sự kiện trong cùng transaction DB; một relay riêng phát outbox ra RabbitMQ cluster A và chờ broker confirm trước khi đánh dấu gửi.

Sau đó Shovel/Federation/bridge chuyển event sang cluster B theo chính sách. Bên B vẫn xử lý idempotent. Outbox giải quyết một phần bài toán **DB → broker A**, không tự tạo transaction nguyên tử từ **DB A → broker A → WAN → broker B → DB B**.

## 10. Khi WAN đứt: buffer, backlog và tốc độ bắt kịp

Tách cluster giúp hai miền hệ thống **không phải dùng chung quorum xuyên WAN**, nhưng khi đường liên vùng đứt, các event đã được tạo ở vùng A chưa đến được vùng B. Phải có thỏa thuận về:

- **Mức độ trễ chấp nhận:** `Inventory Service` được phép nhận sự kiện đặt hàng muộn bao lâu?
- **Dữ liệu cần giữ:** event bắt buộc không được mất, hay chỉ là analytics có thể bỏ một phần?
- **Backlog capacity:** queue export còn đủ dung lượng trong suốt thời gian WAN outage không?
- **Reconciliation:** nếu đích chưa cập nhật trạng thái, người dùng và nghiệp vụ cần hiển thị gì?
- **Replay/redrive:** sau khi mạng phục hồi, gửi bù thế nào mà không trùng side effect?
- **RTO/RPO:** khôi phục dịch vụ và mất mát dữ liệu tối đa được cam kết ra sao? Đừng tự công bố RPO=0 chỉ vì đang dùng Shovel.

### Ví dụ định lượng có giả định rõ

Giả sử (số liệu chỉ để thực hành, không phải hiệu năng mặc định của RabbitMQ):

- Vùng A tạo `500 event/giây`.
- WAN mất liên lạc `4 giờ`.
- Message trung bình `2 KB` trước khi tính metadata, index và replication.
- Khi WAN hồi phục, bridge chuyển tối đa `800 event/giây` trong điều kiện đích xử lý đủ nhanh.

Backlog mới phát sinh trong lúc WAN đứt:

```text
Backlog = 500 event/s × 4 h × 3.600 s/h
        = 7.200.000 event

Dung lượng payload thô = 7.200.000 × 2 KB
                       = khoảng 14,4 GB (theo KB thập phân)

Net drain rate sau phục hồi = 800 - 500 = 300 event/s
Thời gian xả backlog ≈ 7.200.000 / 300
                     = 24.000 giây ≈ 6 giờ 40 phút
```

Mức **14,4 GB chỉ là payload thô**. Storage thực tế cần thêm message metadata, queue/segment overhead, replication factor của quorum/stream, filesystem và dung lượng dự phòng để tránh disk alarm. Nếu số lượng event tiếp tục tăng hoặc throughput bridge không vượt **tốc độ sinh message hiện tại**, backlog sẽ không tự giảm.

Để capacity plan có ý nghĩa, phải đo ở cả hai đầu: tốc độ publish, tốc độ forward, kích thước message thực, độ tuổi event cũ nhất, số lượng pending, disk alarm, thời gian retry và khả năng consumer đích xử lý bù.

### Backpressure thay vì bộ nhớ vô hạn

Một bridge không nên nhận vô hạn message vào RAM khi WAN chậm. Cơ chế vận hành cần:

1. Prefetch/in-flight hạn chế và có thể điều chỉnh theo khả năng bridge/đích.
2. Nguồn lưu trữ durable hoặc outbox cho message cần đảm bảo; message TTL/queue length limit phải khớp chính sách mất dữ liệu.
3. Backoff có jitter khi reconnect, tránh tất cả bridge workers retry ngay cùng lúc.
4. Cảnh báo sớm trước khi backlog dùng hết disk, RAM hoặc đạt ngưỡng business deadline.
5. Chính sách “tạm dừng nhận nghiệp vụ”, “ghi nhận pending”, hoặc chuyển sang degraded mode nếu RPO/RTO không còn đạt, thay vì cứ ACK upstream không kiểm soát.

Đặc biệt, `disk_free_limit`/memory alarms có thể chặn hoặc điều tiết publishers. Đó là cơ chế bảo vệ broker, **không phải thay thế capacity plan**.

## 11. Bảo mật khi chuyển message qua nhiều miền mạng

Trong một cluster nội vùng, các node đã nằm trong một miền quản trị tin cậy. Khi nối hai hệ thống qua WAN/VPN/cloud, cần xác định **ranh giới tin cậy** rõ ràng.

| Rủi ro | Ví dụ | Biện pháp |
| --- | --- | --- |
| Lộ payload trên đường WAN | Chuyển thông tin đơn hàng qua kết nối không TLS. | Dùng TLS giữa bridge/brokers; xác minh CA và hostname. |
| Cầu chuyển có quyền quá rộng | Một credential được cấp quyền admin trên hai cluster. | Tạo user/vhost riêng: chỉ read nguồn, write đích theo resource cần thiết. |
| Lộ secret trong URI | Đưa `amqp://user:password@host` vào shell history hoặc Git. | Dùng secret manager, config injection được bảo vệ và redaction logs. |
| Chuyển dữ liệu trái phạm vi | Bridge xuất toàn bộ message kể cả PII không cần thiết. | Lọc event type, loại trường dữ liệu, chính sách residency/retention. |
| Routing vòng lặp | Cluster A forward sang B, B forward lại A cùng event. | Thiết kế routing một chiều hoặc loop prevention/hop limit rõ ràng. |
| Mở nhầm Erlang distribution qua internet | Kéo cluster qua WAN và expose port nội bộ. | Không expose EPMD/distribution công khai; nếu clustering thật sự cần, thiết kế mạng nội bộ an toàn. |
| Lạm dụng endpoint đích | Bridge bị compromise có thể publish vào queue khác. | ACL resource, audit và rate limiting; không cấp `configure = .*` cho mọi bridge. |

### Tách xác thực cluster và xác thực bridge

Hai kiểu kết nối cần credential **khác nhau**:

- Khi các RabbitMQ **nodes join cluster**, chúng dùng Erlang distribution và Erlang cookie (cùng cơ chế/secret mà cluster yêu cầu); đây không phải account của `RabbitTemplate`.
- Khi **Shovel/application bridge** kết nối tới broker A/B như client, chúng dùng AMQP credentials/TLS/permissions theo vhost được cấp.

**Không chia sẻ Erlang cookie qua hai cluster độc lập chỉ để chuyển message.** Không cần mở Erlang inter-node ports xuyên WAN để thực hiện forwarding với Shovel/Federation ở tầng được hỗ trợ.

### Vhost và permission ví dụ

Một sơ đồ least privilege:

| Tài khoản | Broker/vhost | Quyền cần có |
| --- | --- | --- |
| `svc_order_publisher` | Cluster A, `orders` | `write` trên `orders.events.x` theo topology contract. |
| `svc_region_bridge_source` | Cluster A, `orders` | `read` từ `orders.export.q`. |
| `svc_region_bridge_dest` | Cluster B, `integration` | `write` vào `integration.orders.x`. |
| `svc_inventory_consumer` | Cluster B, `integration` | `read` từ `integration.orders.q`. |
| `platform_topology_owner` | Mỗi cluster/vhost được giao | `configure` các exchange/queue/binding do IaC quản lý. |

Quyền khai báo topology nên tách khỏi quyền runtime nếu deployment dùng RabbitAdmin hoặc client tự declare. Nếu bridge không có `configure`, hãy **provision exchange/queue/binding trước**; không giải quyết lỗi permission bằng cách cấp administrator cho mọi client.

## 12. Phạm vi triển khai: availability zones, regions và WAN

Không phải mọi kết nối giữa hai datacenter đều có cùng độ trễ. Trước khi bác bỏ hoặc chấp nhận mô hình cluster nhiều điểm đặt, cần đo và xác định:

| Khoảng cách logic | Đặc điểm thường gặp | Cách tiếp cận |
| --- | --- | --- |
| Cùng host | Độ trễ thấp nhưng cùng failure domain. | Không đủ HA nếu tất cả nodes cùng phụ thuộc một máy. |
| Nhiều hosts cùng mạng nội bộ/datacenter | RTT thấp, network quản lý được. | Thường phù hợp cho cluster khi có storage/failure domain riêng. |
| Nhiều availability zones cùng một region | Failure domains tốt hơn nhưng có network hop/latency. | Có thể phù hợp **nếu đo đạc và hỗ trợ hạ tầng** đáp ứng SLO quorum/replication. |
| Hai regions/khu vực địa lý qua WAN | Độ trễ/partition/băng thông biến động đáng kể. | Thường ưu tiên cluster riêng + event forwarding/DR architecture. |
| Multi-cloud hoặc on-prem ↔ cloud | Khác network, IAM, TLS, routing, vận hành. | Ranh giới tích hợp tường minh, kiểm thử failure và security. |

Không kết luận máy chủ đặt ở **hai AZ** luôn là “WAN xấu”, cũng không suy rằng “cùng một region” tự đảm bảo RTT phù hợp. Kiểm tra latency distribution (p50/p95/p99), loss, burst traffic, thời gian khôi phục đường truyền và sự cố DNS/route. Cluster placement phải đi theo **đặc tính mạng thực tế** và tài liệu phiên bản RabbitMQ/queue type được triển khai.

### Không biến một vùng dự phòng thành “vùng thứ ba chỉ để lấy phiếu”

Một số thiết kế thêm node nhỏ ở khu vực thứ ba như một “witness” không giữ dữ liệu, kỳ vọng node đó giải quyết split brain. Quorum queue voting member không nên được xem là một witness trọng lượng nhẹ tùy ý thay thế cơ chế lưu/đồng bộ dữ liệu mà RabbitMQ thật sự hỗ trợ. Hãy xác minh topology membership, dữ liệu và semantics **của phiên bản cụ thể**; đừng dựng một node giả định chỉ bỏ phiếu mà không chịu trách nhiệm tương ứng.

## 13. Giám sát đúng biên giới giữa các cluster

Không có một dashboard `cluster_status` duy nhất mô tả toàn bộ dòng sự kiện từ A tới B khi đã dùng nhiều cluster riêng. Quan sát cần theo **ba lớp**:

1. **Nguồn A:** producer publishes, confirms, messages ready/unacked, disk/memory alarms, outbox backlog, consumer state của bridge.
2. **Đường WAN/bridge:** kết nối, worker/link status, retry count, latency giữa vùng, throughput forward, thời gian message chờ, auth/TLS errors và hop/loop detection nếu có.
3. **Đích B:** exchange/queue routing, messages ready/unacked, dead letters, consumer processing, idempotency collisions và độ trễ tới kết quả nghiệp vụ.

| Chỉ số | Cách diễn giải | Cảnh báo khi |
| --- | --- | --- |
| `bridge_connected` hoặc trạng thái link | Bridge có kết nối tới cả nguồn và đích không? | WAN/TLS/auth mất kết nối ngoài cửa sổ cho phép. |
| Source backlog depth và **oldest event age** | Số message và sự kiện cũ nhất chưa forward. | Tuổi event vượt SLA, không chỉ queue depth tăng. |
| Bridge publish confirm latency | Broker B có chấp nhận publish trong hạn không? | p95/p99 xấu, timeout kéo dài. |
| Consumer B lag | Đích xử lý kịp event đã forward chưa? | Bridge xả nhanh nhưng downstream bị backlog. |
| Retry/redelivery/duplicate rate | Độ bất định và số lần gửi lặp. | Tăng sau failover, gây chi phí/idempotency pressure. |
| DLQ count và growth rate | Message không xử lý được tại nguồn/đích. | Xuất hiện poison message hoặc hợp đồng dữ liệu lỗi. |
| Disk/memory alarms | Broker có đạt ngưỡng tài nguyên không? | Quá tải khiến publish/consume bị hạn chế. |
| End-to-end latency | Từ `occurredAt` đến trạng thái `PROCESSED`. | Vượt business SLO kể cả khi bridge “connected”. |

**Bridge running không phải business healthy.** Có thể link đã reconnect nhưng đang mất 7 giờ để xả backlog; ứng dụng vùng B vẫn dùng dữ liệu cũ. Phải định nghĩa chỉ báo **freshness** theo nhu cầu nghiệp vụ.

## 14. Khi cần DR: nêu rõ RTO, RPO và authoritative region

Một cluster riêng ở vùng B nhận bản sao event không mặc nhiên là **active-active RabbitMQ** hoặc DR có zero data loss.

Trước khi lựa chọn kiến trúc, trả lời:

- **RTO:** vùng B cần hoạt động thay A sau bao lâu?
- **RPO:** chấp nhận mất tối đa bao nhiêu dữ liệu đã ghi nhận ở A mà chưa forward?
- **Authoritative state:** database/nguồn nào quyết định đơn hàng hợp lệ nếu A và B cùng nhận thao tác?
- **Failover/failback:** client, DNS, database, command routing và bridge thay đổi hướng như thế nào?
- **Conflict resolution:** nếu hai vùng cùng ghi một aggregate khi mất kết nối, quy tắc hòa giải là gì?
- **Message retention:** queue export, outbox, stream và DLQ giữ được dữ liệu bao lâu, đủ cho outage giả định không?
- **Validation:** lấy bằng chứng từ thử nghiệm mất vùng thật trong staging, không chỉ từ sơ đồ.

Một thiết kế **active-passive** có thể đơn giản hơn: A nhận write chính, B chuẩn bị năng lực và đồng bộ event/trạng thái theo khả năng. Với **active-active**, cần kiểm soát ghi đồng thời ở tầng business/database; RabbitMQ Shovel/Federation không tự giải quyết xung đột giữa hai nguồn ghi.

## 15. Minh họa cấu hình cho bridge Spring AMQP

Để làm rõ rằng hai cluster là **hai endpoint độc lập**, ứng dụng chuyển tiếp Java cần hai connection factories (hoặc cấu hình tương đương) và hai bộ credentials/vhost. Không cố kết nối Java đến cluster B bằng danh sách node của cluster A như thể tất cả nằm trong một cluster.

### 15.1. Application properties tách namespace

Trong Spring Boot, `spring.rabbitmq.*` thường phục vụ **một RabbitMQ ConnectionFactory mặc định**. Nếu ứng dụng cần hai cluster, ta có thể tự định nghĩa `app.rabbit.source.*` và `app.rabbit.destination.*` cho hai ConnectionFactory:

```yaml
# Ví dụ application.yml cho một application bridge riêng.
# Những khóa app.rabbit.* là custom properties của ứng dụng,
# không tự được Spring Boot chuyển thành hai ConnectionFactory.
app:
  rabbit:
    source:
      host: ${REGION_A_RABBITMQ_HOST}
      port: ${REGION_A_RABBITMQ_PORT:5672}
      vhost: orders
      username: ${REGION_A_RABBITMQ_USERNAME}
      password: ${REGION_A_RABBITMQ_PASSWORD}
    destination:
      host: ${REGION_B_RABBITMQ_HOST}
      port: ${REGION_B_RABBITMQ_PORT:5672}
      vhost: integration
      username: ${REGION_B_RABBITMQ_USERNAME}
      password: ${REGION_B_RABBITMQ_PASSWORD}
```

**Không ghi secrets thật vào file**. Dùng secret manager và TLS đúng chính sách; `5672` chỉ là port AMQP TCP ví dụ cho lab, không phải khuyến nghị truyền credentials không mã hóa qua WAN. Khi dùng AMQPS cần cổng/cấu hình TLS và chứng chỉ phù hợp cho **cả hai phía**.

### 15.2. Khung hai ConnectionFactory trong Java

Trong một ứng dụng Spring Boot 3.x/Spring AMQP 3.x có dependency `spring-boot-starter-amqp`, phần cấu hình có thể có dạng:

```java
package example.bridge;

import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MultiRegionRabbitConfiguration {

    @Bean("sourceConnectionFactory")
    CachingConnectionFactory sourceConnectionFactory(
            @Value("${app.rabbit.source.host}") String host,
            @Value("${app.rabbit.source.port}") int port,
            @Value("${app.rabbit.source.vhost}") String vhost,
            @Value("${app.rabbit.source.username}") String username,
            @Value("${app.rabbit.source.password}") String password) {
        return createFactory(host, port, vhost, username, password);
    }

    @Bean("destinationConnectionFactory")
    CachingConnectionFactory destinationConnectionFactory(
            @Value("${app.rabbit.destination.host}") String host,
            @Value("${app.rabbit.destination.port}") int port,
            @Value("${app.rabbit.destination.vhost}") String vhost,
            @Value("${app.rabbit.destination.username}") String username,
            @Value("${app.rabbit.destination.password}") String password) {
        CachingConnectionFactory result =
                createFactory(host, port, vhost, username, password);
        result.setPublisherConfirmType(
                CachingConnectionFactory.ConfirmType.CORRELATED);
        result.setPublisherReturns(true);
        return result;
    }

    @Bean("destinationRabbitTemplate")
    RabbitTemplate destinationRabbitTemplate(
            @Qualifier("destinationConnectionFactory")
            CachingConnectionFactory destination) {
        RabbitTemplate template = new RabbitTemplate(destination);
        template.setMandatory(true);
        return template;
    }

    private static CachingConnectionFactory createFactory(
            String host, int port, String vhost,
            String username, String password) {
        CachingConnectionFactory factory =
                new CachingConnectionFactory(host, port);
        factory.setVirtualHost(vhost);
        factory.setUsername(username);
        factory.setPassword(password);
        return factory;
    }
}
```

Đây là **khung phân tách connection**, không phải toàn bộ application bridge sẵn sàng production:

- Nó **chưa cấu hình TLS** và chỉ phù hợp để minh họa wiring trong môi trường lab. Môi trường WAN phải bổ sung cấu hình SSL/trust/hostname verification cho từng factory hoặc dùng AMQPS URI với TLS policy phù hợp.
- Cần cấu hình **listener container riêng dùng `sourceConnectionFactory`**; nếu để Spring tự lựa chọn bean trong cấu hình đa factory không rõ ràng, listener có thể nối nhầm cluster.
- Cần bảo đảm `RabbitTemplate` đích dùng đúng factory, publisher confirms/returns, routing key, backoff và các quyền publish. Khung này đã tạo template đích nhưng **chưa có handler**.
- Nếu kết hợp auto-configuration có nhiều `ConnectionFactory` beans, phải xác định rõ `@Primary`, bean names hoặc cấu hình container factory để không tạo sự mơ hồ trong dependency injection.
- Chỉ gắn một `ConnectionFactory` tới broker B **không** làm các RabbitMQ nodes của A và B cùng cluster.

### 15.3. Thuật toán chuyển tiếp bảo đảm kết quả

Một worker forwarding đúng phải tôn trọng thứ tự **đọc nguồn → gửi đích → nhận confirm/routing → ACK nguồn** trong chính sách phù hợp:

```text
Nhận delivery D từ queue orders.export.q trên cluster A
  eventId = D.messageId / logical event ID trong payload
  Kiểm tra schema, permission và routing contract

  Gửi event với eventId không đổi tới exchange integration.orders.x trên cluster B
  Đợi publisher confirm có timeout hữu hạn
  Xử lý unroutable message khi mandatory/returns áp dụng

  Nếu broker B confirm/routing thành công theo contract:
      ACK delivery D trên cluster A
  Nếu outcome chưa rõ hoặc lỗi mạng:
      KHÔNG ghi nhận D là chuyển thành công
      Áp dụng retry backoff, durable checkpoint hoặc dừng consumer theo runbook
      Tránh requeue nóng vô hạn; không ACK mù quáng khi đích chưa xác nhận

Consumer trên cluster B:
  Kiểm tra eventId đã xử lý trong durable state
  Chỉ áp dụng business side effect một lần trong transaction
  ACK delivery sau khi xử lý/commit thành công
```

Đây là **pseudocode**, không phải một Java method chạy độc lập. Trong bản triển khai thật, cần xử lý NACK/returned messages, cancellation/timeout, lifecycle channel và chặn xử lý trùng. Nếu broker B đã chấp nhận message nhưng confirm bị mất, bridge phải coi outcome là **không xác định** chứ không được khẳng định “đích chắc chắn không có message”. Khi retry cùng `eventId`, consumer B sẽ loại duplicate.

Điểm kiểm tra quan trọng là **publisher confirm không tự chứng minh message đã được route vào queue đích**. Với mandatory returns, alternate exchange hoặc kiểm tra downstream, phải định nghĩa chính xác điều kiện được phép ACK message nguồn.

## 16. Các kịch bản lỗi WAN phải kiểm thử

Trên môi trường staging/lab có hai RabbitMQ clusters **riêng biệt**, mô phỏng mất kết nối và khôi phục có kiểm soát. Không chặn network, xóa queue hoặc ép network partition trên production broker dùng chung.

| Ca thử | Kích hoạt | Kết quả mong đợi |
| --- | --- | --- |
| **T1 — Bình thường** | Publish một event có `eventId` riêng tại cluster A. | Event vào đúng queue B, consumer B xử lý một lần về mặt side effect. |
| **T2 — WAN ngắt trước forward** | Chặn đường giữa bridge và cluster B trong test. | Nguồn vẫn có durable backlog theo policy, không tự mất message vì bridge ACK sớm. |
| **T3 — WAN phục hồi** | Mở lại đường sau một khoảng backlog được tích. | Bridge reconnect/backoff, backlog giảm, end-to-end freshness dần đạt SLA. |
| **T4 — Confirm bị mất** | Giả lập đích nhận publish nhưng reply confirm không tới bridge. | Có thể duplicate khi retry; consumer B idempotent theo `eventId`. |
| **T5 — Đích thiếu binding** | Publish vào exchange B với routing không còn binding trong test. | Unroutable được phát hiện theo contract; không ACK nguồn như thành công. |
| **T6 — Đích mất quyền** | Rotate secret sai hoặc revoke quyền write của bridge B trong test. | Auth/authorization error rõ ràng, có alert, không silent message loss. |
| **T7 — Đích quá tải** | Giảm tốc độ consumer B hoặc kích disk alarm có kiểm soát. | Backpressure, bounded retry, không tiêu hết RAM/CPU của bridge. |
| **T8 — Trùng message** | Publish hai bản cùng logical `eventId`. | Unique constraint/idempotency ngăn side effect lặp. |
| **T9 — Sai thứ tự** | Tạo hai events cùng aggregate đến đích khác thứ tự. | Consumer kiểm tra `aggregateVersion`/state, không áp dụng chuyển trạng thái sai. |
| **T10 — Source cluster mất một node** | Trong cluster A test có quorum queue lành mạnh, ngắt một node. | Nguồn vẫn phục vụ nếu còn majority và client reconnect; bridge tiếp tục đúng điều kiện. |
| **T11 — Cluster B ngừng hẳn** | Dừng cluster B trong test. | Cluster A nội vùng vẫn phục vụ, backlog/alerts báo chậm liên vùng. |
| **T12 — Failover region** | Chạy playbook chuyển tuyến API/bridge và khôi phục dữ liệu. | Đo RTO/RPO thực tế, so authoritative state và mất/trùng events. |

### Không kiểm thử bằng `sleep` cố định

Nếu test muốn biết event `evt-101` đã đến đích, hãy **chờ kết quả nghiệp vụ trên cluster B** bằng Awaitility, callback hoặc state query có timeout. Nếu muốn chứng minh mất WAN không làm nguồn mất dữ liệu, đo backlog/message ID và khả năng xử lý sau phục hồi; không chỉ `Thread.sleep(3000)` rồi nhìn queue depth một lần.

Lưu ý: ngay cả khi số `messages_ready` giảm về 0 tại nguồn, có thể vẫn còn `unacked` trong bridge hoặc message đã bị dead-letter. Đối chiếu **trạng thái message, publisher confirm và consumer result**, không suy ra kết quả end-to-end từ một metric duy nhất.

## 17. Các lỗi thiết kế và chẩn đoán thường gặp

| Triệu chứng | Giả thuyết cần xác minh | Hướng xử lý |
| --- | --- | --- |
| Cụm kéo qua WAN thường xuyên mất leader | RTT/loss làm quorum communications không ổn định. | Đo p95/p99 latency, replication health, thiết kế tách cluster theo miền lỗi. |
| Một vùng còn broker nhưng quorum queue không phục vụ | Phía đó chỉ có thiểu số voting members. | Kiểm tra members/majority của **queue cụ thể**, không chỉ cluster nodes. |
| Cluster có nhiều nodes nhưng message mất khi một node chết | Classic queue dữ liệu local hoặc replication placement không phù hợp. | Kiểm tra queue type, durable storage, replica membership và migration. |
| Shovel connected nhưng event không đến consumer B | Exchange/routing/binding, permission hoặc converter/schema. | Kiểm tra returns, topology, queue B, consumer logs và event ID. |
| Bridge báo thành công nhưng DB B còn dữ liệu cũ | Chỉ kiểm tra broker confirm, chưa kiểm tra consumer processing. | Đo end-to-end lag, consumer ACK/DB commit và DLQ. |
| Duplicate tăng khi WAN chập chờn | Confirm/ACK source chưa chắc chắn, retry hoặc bridge restart. | Giữ event ID ổn định và xử lý idempotent ở B. |
| Backlog tăng sau khi WAN phục hồi | Net drain rate thấp hơn hoặc bằng tốc độ sinh event. | Tăng năng lực đích/bridge hợp lý, dự báo dung lượng và SLA. |
| Prometheus/Management healthy nhưng client timeout | Health check đo HTTP, không đo queue quorum hoặc AMQP flow. | Thêm kiểm thử publish/consume theo queue và metrics đúng lớp. |
| Có loop message giữa hai vùng | Hai link cùng forward event qua lại. | Giới hạn hop, thiết kế routing một chiều hoặc loop prevention rõ ràng. |
| Đặt timeout rất dài vẫn không tiến triển | Partition kéo dài hoặc thiếu majority không giải quyết bằng chờ. | Xử lý kiến trúc/quorum/route, dừng retry nóng và kích hoạt degraded mode. |
| Không biết phải failover sang vùng nào | Thiếu authoritative region, RTO/RPO và conflict policy. | Định nghĩa DR runbook ở tầng dữ liệu và ứng dụng. |
| Dịch vụ Java kết nối region B nhưng RabbitMQ báo không có queue | Mỗi cluster có topology riêng, chưa provision đích. | Quản lý definitions/IaC riêng mỗi cluster, không coi federation là metadata sync toàn bộ. |

## 18. Runbook xử lý sự cố liên vùng

1. **Nhận diện ranh giới:** vấn đề ở một cluster nội vùng, đường WAN, bridge, hay consumer B? Lấy trạng thái từng hệ thống độc lập.
2. **Kiểm tra sức khỏe cục bộ:** cluster A/B, quorum queue leaders/members, disk/memory alarms, publishers/consumers và local business flow.
3. **Đánh giá WAN:** latency, packet loss, DNS, TLS, firewall/network policy và lịch sự cố; không vội sửa membership cluster.
4. **Tạm ngăn retry storm:** dùng backoff/jitter và giới hạn concurrency/in-flight của Shovel/Federation/bridge; không requeue nóng vô hạn.
5. **Bảo vệ dữ liệu nguồn:** giám sát tuổi event cũ nhất, dung lượng backlog, outbox và khả năng lưu trữ; cân nhắc degraded mode hoặc tạm nhận ít yêu cầu hơn.
6. **Chỉ phục hồi khi an toàn:** sau khi WAN/đích ổn định, kiểm tra credentials, topology, routing và confirm trước khi xả backlog với tốc độ phù hợp.
7. **Chống trùng và đối soát:** dùng event IDs, sequence, idempotency và authoritative store để xử lý event thiếu/đến trễ.
8. **Xác nhận end-to-end:** kiểm tra kết quả nghiệp vụ ở vùng B, không đóng incident chỉ vì network ping thành công.
9. **Đánh giá lại SLO và root cause:** điều chỉnh queue capacity, retry budgets, topology hoặc chiến lược DR dựa trên số liệu đo được.

## 19. Checklist quyết định có nên kéo cluster qua WAN

### Kiến trúc và failure domains

- [ ] Đã xác định RTT p50/p95/p99, jitter, packet loss và băng thông thực tế giữa các node dự kiến.
- [ ] Đã mô phỏng **partition kéo dài**, không chỉ chạy `ping` trong mạng ổn định.
- [ ] Đã lập bản đồ voting members theo **từng quorum queue** và replica placement của streams.
- [ ] Đã chứng minh đa số member vẫn khả dụng trong những kịch bản mất node/vùng mà SLA yêu cầu.
- [ ] Đã phân biệt availability của cluster metadata, AMQP listener và availability của **queue cụ thể**.
- [ ] Đã xem xét cluster trong mạng độ trễ thấp và **cluster riêng + forwarding** trước khi chấp nhận stretch topology.
- [ ] Đã xác định mục tiêu RTO/RPO và quyền quyết định dữ liệu giữa các vùng.

### Forwarding, ứng dụng và message contract

- [ ] Mỗi message có logical event ID ổn định xuyên retry, schema/version và trạng thái nghiệp vụ rõ.
- [ ] Nếu dùng Shovel/Federation, hiểu đúng semantics, plugin, policies, routing và cơ chế ACK/confirm theo version.
- [ ] Nếu dùng bridge Java/Spring, có hai connection factories, credentials và vhosts phân biệt.
- [ ] Không ACK nguồn trước khi hoàn tất điều kiện bàn giao đích đã thỏa thuận.
- [ ] Có idempotency ở phía đích và chính sách xử lý out-of-order/duplicate.
- [ ] Có outbox hoặc cơ chế bền vững khác cho ranh giới transaction → publish nếu business không chấp nhận mất event.
- [ ] Có retry hữu hạn, backoff/jitter, terminal DLQ/quarantine và redrive có kiểm soát.

### Vận hành, bảo mật và capacity

- [ ] Đã tính backlog dự kiến theo thời gian WAN outage và tốc độ publish; có đủ dung lượng vật lý kể cả replication overhead.
- [ ] Đã xác minh tốc độ xả backlog **vượt** tốc độ sinh event sau phục hồi.
- [ ] Metrics theo dõi source queue, bridge/link, destination queue và **freshness của dữ liệu nghiệp vụ**.
- [ ] Chỉ mở cổng, user/vhost/permissions, TLS, certificates và secret thực sự cần thiết giữa hai vùng.
- [ ] Không chia sẻ Erlang cookie giữa hai cluster độc lập chỉ để chuyển event.
- [ ] Có runbook failover/failback, loop prevention, deployment độc lập và kế hoạch rollback khi upgrade plugin/version.
- [ ] Đã test WAN loss, destination outage, confirm ambiguity, duplicate delivery và data reconciliation trong staging.

**Quy tắc thực hành:** nếu chưa thể trả lời “một đường WAN đứt hai giờ thì queue nào còn phục vụ, message nào bị tồn lại, bao lâu xả backlog và người dùng thấy trạng thái gì?”, chưa đủ cơ sở để triển khai cluster trải WAN hoặc quảng bá kiến trúc đa vùng là highly available.

## 20. Bài tập thực hành

### Bài A — Phân tích topology hai vùng

Vẽ cluster có ba quorum queue members phân bố `2 ở vùng A + 1 ở vùng B`. Xác định majority trong các tình huống: mất một node A; mất một node B; đứt WAN; mất hoàn toàn vùng A. Trình bày rõ **cluster nodes** và **queue members** không phải một phép đếm giống nhau.

### Bài B — Dựng hai cluster RabbitMQ độc lập

Trong môi trường lab (có thể dùng hai Docker Compose projects hoặc hai vùng test):

1. Tạo hai RabbitMQ clusters/brokers độc lập với **data volume, vhost và credential riêng**; không join chúng thành một cluster.
2. Provision exchange `orders.events.x` và queue `orders.export.q` ở A; exchange `integration.orders.x` và queue `integration.orders.q` ở B.
3. Khai báo binding rõ ràng để event từ Order Service được lưu vào queue export và đi tới consumer B.
4. Dùng Shovel/plugin hoặc bridge ứng dụng được phiên bản hỗ trợ để forward message qua một kết nối được kiểm soát.
5. Publish event `evt-test-001`; xác nhận producer A gửi thành công, event thực sự đến queue B và consumer B commit business result.

Không dùng cùng một AMQP password cho hai miền nếu không cần. Nếu test qua đường không tin cậy, bật TLS và certificate validation theo cấu hình tương ứng.

### Bài C — Mô phỏng outage rồi khôi phục

1. Trong lab, chặn kết nối **bridge tới B**, giữ các nodes của mỗi cluster hoạt động bình thường.
2. Publish các events có `eventId` duy nhất ở A, đo queue depth, oldest event age và disk consumption.
3. Đảm bảo bridge không ACK nguồn như thể đã forward thành công.
4. Mở lại đường mạng, quan sát reconnect có backoff và thời gian giảm backlog.
5. Gây một trường hợp confirm ACK không rõ kết quả (fault injection) rồi chứng minh consumer B không tạo side effect trùng.
6. Ghi lại RTO/RPO **thực tế đo được trong thử nghiệm**, không suy từ việc hai clusters đã tồn tại.

### Bài D — Tính toán capacity và business freshness

Với tốc độ `500 event/s` và outage `4 giờ` ở mục 10, thay đổi throughput bridge sau phục hồi thành `600 event/s` và `1.000 event/s`. Tính thời gian xả backlog khi có luồng event mới liên tục, sau đó giải thích trường hợp throughput không vượt tốc độ sinh event. Đề xuất giới hạn lưu trữ, cảnh báo tuổi event và chiến lược degraded mode.

## 21. Câu hỏi tự kiểm tra

1. Vì sao một RabbitMQ cluster có ba nodes ở hai khu vực không tự bảo đảm vùng còn lại tiếp tục phục vụ khi mất cả một vùng?
2. Phân biệt cluster membership với quorum queue voting members. Majority được tính theo số nào?
3. WAN RTT và jitter ảnh hưởng gì tới quorum queue leader, commit và publisher confirms?
4. Tăng heartbeat hoặc confirm timeout có giải quyết được network partition kéo dài và thiếu majority không?
5. Classic queue có được tự động nhân bản dữ liệu trên mọi cluster node không?
6. Vì sao một mô hình hai cluster + Shovel/Federation có thể cô lập lỗi WAN tốt hơn một cluster kéo dài?
7. Shovel và Federation khác nhau về mục đích và semantics; tại sao không chọn plugin chỉ theo tên?
8. Nếu broker B xác nhận đã nhận publish nhưng bridge chết trước ACK nguồn, điều gì có thể xảy ra?
9. Vì sao message `messageId` không làm RabbitMQ tự động chống trùng tại consumer?
10. Trong bridge, vì sao publisher confirm ACK chưa đủ chứng minh message đã route được vào queue B?
11. Nếu WAN mất bốn giờ, nguồn tiếp tục tạo event, cần dự toán những gì ngoài kích thước payload thô?
12. Tại sao oldest event age quan trọng hơn chỉ nhìn queue depth khi đánh giá trạng thái tích hợp?
13. Một ứng dụng Spring Boot cần bao nhiêu bộ kết nối nếu phải tương tác với hai cluster độc lập?
14. Vì sao một VPN mã hóa không tự bảo đảm cluster đa vùng đạt SLO về latency/quorum?
15. Khi cluster A và B cùng có thể tạo/cập nhật đơn hàng lúc WAN đứt, thành phần nào phải giải quyết conflict?
16. Tại sao hai clusters có địa chỉ Management API đều trả HTTP 200 vẫn chưa chứng minh business events được đồng bộ đúng?
17. Nếu một cluster nội vùng có ba quorum members trên ba AZ với RTT thấp và được hỗ trợ, trường hợp đó khác gì với ba vùng địa lý nối WAN chập chờn?
18. Những điều kiện nào phải đạt trước khi tuyên bố kiến trúc liên vùng có RPO/RTO đáp ứng yêu cầu?

**Tiêu chí hoàn thành:** người học giải thích được **vì sao không kéo giãn RabbitMQ cluster tùy tiện qua WAN** dựa trên latency, partition, replication và quorum; chứng minh được các rủi ro majority trong topology hai vùng; thiết kế được giải pháp các cluster riêng với Shovel/Federation/bridge phù hợp; xử lý message có thể trễ hoặc trùng; và lập được capacity plan, security controls, monitoring, test matrix cùng runbook phục hồi liên vùng. Tính sẵn sàng phải được kiểm chứng bằng **khả năng phục vụ queue và kết quả nghiệp vụ**, không chỉ bằng số RabbitMQ nodes đang chạy hay trạng thái kết nối mạng.
