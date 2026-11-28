# Chọn Federation, Shovel hoặc ứng dụng chuyển tiếp trong RabbitMQ

Khi một doanh nghiệp có hai hệ thống ở hai trung tâm dữ liệu hoặc hai khu vực địa lý, nhu cầu “đưa message từ RabbitMQ A sang RabbitMQ B” nghe có vẻ đơn giản. Tuy nhiên, câu hỏi **chuyển để làm gì?** quyết định kiến trúc:

- Nếu các nhóm consumer ở nhiều khu vực cần nhận **cùng luồng sự kiện** mà vẫn quản trị RabbitMQ độc lập, có thể chọn **exchange federation**.
- Nếu consumer cần được phục vụ ở nơi có công việc đang chờ và muốn cân bằng nhu cầu tiêu thụ giữa các broker, cân nhắc **queue federation**.
- Nếu cần **di chuyển liên tục hoặc một lần** message từ một queue đã biết đến một queue/exchange khác, không cần diễn giải nghiệp vụ, thường chọn **Shovel**.
- Nếu cần **chuyển đổi schema, che thông tin nhạy cảm, gọi REST API, phân loại nghiệp vụ, ghi database/outbox hoặc áp dụng quy tắc đặc thù**, cần **ứng dụng chuyển tiếp (custom bridge/relay)**.

Chọn sai cơ chế có thể gây các vấn đề khó phát hiện: sự kiện bị **consume khỏi nguồn** khi lẽ ra phải copy, message chuyển qua WAN không được idempotent, queue federated không nhận công việc khi upstream vẫn có consumer, hoặc một bridge tự viết ack nguồn trước khi broker đích thực sự nhận message.

Bài thuộc chương **Kết nối nhiều hệ thống** của module RabbitMQ. Ta sẽ so sánh ba lựa chọn, cấu hình lab hai broker độc lập qua AMQP 0-9-1, phân tích độ tin cậy, bảo mật và chuyển đổi dữ liệu với Java/Spring AMQP. Các lệnh tham chiếu RabbitMQ 4.x, đặc biệt các tài liệu RabbitMQ 4.4; kiểm tra phiên bản broker đang vận hành trước khi áp dụng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **cluster RabbitMQ** với **Federation, Shovel và ứng dụng bridge**.
- Chọn đúng giữa **exchange federation** và **queue federation**, không gọi chung cả hai là “nhân bản queue”.
- Hiểu quan hệ `upstream`/`downstream` và hướng khởi tạo kết nối federation.
- Phân biệt **copy luồng sự kiện** với **move/compete tiêu thụ công việc**.
- Cấu hình federation upstream và policy, dynamic shovel và chế độ ack `on-confirm`.
- Viết khung Java Client bridge chuyển message từ queue A sang exchange/queue B theo quy tắc nghiệp vụ.
- Giải thích vì sao ack/confirm không mang lại exactly-once giữa hai broker.
- Đánh giá WAN partition, ordering, routing, DLQ, TTL, replay, backpressure và security.
- Thiết kế bài thử ngắt mạng, dừng đích, restart relay và kiểm tra duplicate/mất message.
- Lập ma trận quyết định cho migration, multi-region, phân tích sự kiện và tích hợp liên doanh nghiệp.

## 2. Ba loại liên kết hệ thống không phải là một cluster

RabbitMQ **clustering** gộp các node thành một broker logic: users, vhosts, exchanges và metadata được dùng chung; quorum queue/streams có cơ chế nhân bản nội cluster. Các node trong một cluster cần phiên bản tương thích và kết nối mạng ổn định, độ trễ LAN phù hợp.

Ngược lại, **Federation/Shovel** kết nối **những broker/cluster độc lập**, mỗi bên có tài khoản, vhost, queue và chu kỳ nâng cấp riêng, qua kết nối client AMQP có thể chịu mất mạng gián đoạn. **Ứng dụng chuyển tiếp** cũng dùng các kết nối độc lập nhưng tự quản lý luồng chuyển bằng Java, Spring AMQP hoặc ngôn ngữ khác.

```mermaid
flowchart TB
    subgraph A["Hệ thống A — RabbitMQ cluster riêng"]
      AP["Producer A"] --> AX{{"orders.events"}}
      AX --> AQ["orders.bridge"]
    end
    subgraph B["Hệ thống B — RabbitMQ cluster riêng"]
      BX{{"orders.events"}} --> BQ["billing.orders"]
      BQ --> BC["Consumer B"]
    end
    AX -. "Exchange Federation: sao chép luồng" .-> BX
    AQ -. "Shovel / custom bridge: consume rồi republish" .-> BX
```

Các đường nét đứt là **các phương án thay thế**, không có nghĩa nên bật đồng thời cả hai cho cùng một message. Nếu vừa federation exchange vừa shovel queue trùng sự kiện, downstream có thể nhận hai bản ngoài dự kiến.

| Tiêu chí | Cluster | Federation | Shovel | Ứng dụng chuyển tiếp |
| --- | --- | --- | --- | --- |
| Hệ thống ở hai đầu | Một cluster logic | Broker/cluster độc lập | Broker/cluster độc lập | Broker/cluster hoặc HTTP/DB/bus độc lập |
| Kết nối WAN dễ gián đoạn | Không phải giả định lý tưởng | Hỗ trợ liên kết bất đồng bộ | Hỗ trợ reconnect/AMQP acknowledgements | Tùy implementation |
| Logic routing/chuyển dữ liệu | Nội bộ broker | Theo exchange/queue federation | Consume và republish theo định tuyến cấu hình | Tự thiết kế và code |
| Biến đổi JSON/DTO theo nghiệp vụ | Không | Không | Không phải nhiệm vụ chính | **Có** |
| Định nghĩa bằng policy/runtime parameter | Không cho cross-broker | **Có** | Dynamic shovel **có** | Không, qua code/config ứng dụng |
| Trạng thái/lifecycle | Cluster administration | Federation links | Shovel workers | App deployment/observability |
| Exactly-once cross-system | Không phải mục đích | Không tự có | Không tự có | Không tự có nếu thiếu transaction/idempotency |

**Không chọn cluster kéo qua nhiều region chỉ vì muốn chuyển vài loại sự kiện.** Việc tách thành các cluster độc lập với federation, shovel hoặc một bridge rõ ranh giới thường giảm coupling mạng và chu kỳ triển khai.

## 3. Federation: hai mô hình thực chất khác nhau

Federation là plugin `rabbitmq_federation`. Link được tạo từ **downstream** đến một hay nhiều **upstream** đã khai báo; cấu hình upstream URI và policy nằm ở **bên downstream**. “Upstream” là nguồn nhận dữ liệu, không có nghĩa upstream luôn phải mở TCP connection tới downstream.

### 3.1. Exchange federation — **copy một luồng publish**

Hai cluster có exchange cùng vai trò, ví dụ `orders.events`. Cluster B đặt exchange được federate đến cluster A (upstream). Message publish tới exchange A có thể được truyền qua link tới exchange B **nếu phù hợp nhu cầu routing/bindings ở downstream**.

```mermaid
flowchart LR
    P["Order service"] --> XA{{"A: orders.events<br/>topic"}}
    XA --> QA["A: local.audit"]
    XA -. "Federation link<br/>copy theo downstream bindings" .-> XB{{"B: orders.events<br/>topic"}}
    XB --> QB["B: billing.orders"]
    XB --> QC["B: analytics.orders"]
```

Đặc điểm:

- **Nguồn không mất message chỉ vì downstream có bản sao:** message publish ở A vẫn được route tới local queues của A; federation tạo luồng copy phù hợp sang B.
- Federation exchange có cơ chế **lan truyền binding** từ downstream lên upstream và tối ưu việc chuyển thông điệp không cần thiết. Nó **không phải mirror toàn bộ lịch sử exchange** (exchange không lưu message quá khứ).
- Nếu B không có binding/queue liên quan, không nên kỳ vọng mọi message A đều được copy qua WAN.
- Áp dụng tốt cho **pub/sub theo khu vực**, fan-out sự kiện sang nhiều site, warm standby theo một thiết kế có retention/định tuyến phù hợp.
- Nên giữ exchange type tương thích hai đầu; **default exchange `""` không được federate**.
- Với topology phức tạp, `max-hops` giới hạn đường đi qua federation links, nhưng **nhiều đường đến cùng nơi vẫn có thể gây duplicate**.

**Trường hợp phù hợp:** Hai miền vận hành cần phân tích sự kiện `orders.created` độc lập. Consumer ở A và B đều cần thấy sự kiện, không phải chia nhau việc xử lý một queue duy nhất.

### 3.2. Queue federation — **di chuyển công việc theo nhu cầu consumer**

Queue federation liên kết các queue ngang hàng trên nhiều broker. Nó **không copy mỗi message đến mọi queue**. Một queue downstream kéo message từ upstream **khi không còn message local, có consumer cần việc và upstream có công việc có thể chuyển**; ưu tiên phục vụ consumer local ở nơi message đang nằm.

```mermaid
flowchart LR
    PA["Producer ở A"] --> QA[("A: jobs.shared")]
    CA["Consumer A"] <-->|"ưu tiên tiêu thụ local"| QA
    QA -. "Chỉ chuyển khi B cần việc<br/>và upstream có spare messages" .-> QB[("B: jobs.shared")]
    QB --> CB["Consumer B"]
```

Những điểm dễ nhầm:

1. Nếu A vẫn có local consumers đang sử dụng công việc, B không tự kéo toàn bộ message từ A; **không thể dùng queue federation làm một máy copy 1:1 theo lịch**.
2. Queue federation hướng tới **một logical work queue phân tán** hoặc một số quy trình migration/blue-green nhất định; không đồng nghĩa replication/quorum của một queue trong cluster.
3. Queue federation **không lan truyền queue bindings** như exchange federation. Cần quản lý routing/topology hai bên.
4. `basic.get` (polling đồng bộ) trên queue downstream **không chủ động kéo message từ upstream khi local queue rỗng**; dùng `basic.consume`/long-running consumer khi cần federation theo nhu cầu.
5. Khi message qua nhiều bước hoặc nhiều đường, **ordering tổng thể không được bảo đảm**. TTL và các giới hạn queue được áp dụng riêng tại từng queue; TTL có thể được đặt lại khi message chuyển.

**Trường hợp phù hợp:** Nhóm worker ở hai địa điểm cùng xử lý công việc có thể chia sẻ được; khi ở B có demand và tại A không có consumer local, B nhận một phần công việc. Nếu nghiệp vụ cần **mọi site cùng nhận mọi event**, đây không phải lựa chọn đúng.

### 3.3. So sánh hai dạng Federation

| Hành vi | Exchange federation | Queue federation |
| --- | --- | --- |
| Đơn vị liên kết | Exchange → exchange | Queue → queue |
| Mục tiêu | Copy luồng sự kiện publish được route | Di chuyển message theo demand của consumer |
| Local consumers ở A | Không ngăn B nhận bản copy theo bindings | Được ưu tiên tiêu thụ message ở A |
| Downstream bindings | Có thể được lan truyền/tối ưu | Không lan truyền queue bindings |
| Phù hợp | Regional pub/sub, analytics fan-out | Workload sharing, một số migration |
| Có thể gây reorder/duplicate | Có, theo nhiều đường/retry | Có, theo đường chuyển/retry |
| Bảo đảm mọi thông điệp lịch sử | **Không** | **Không** |

## 4. Shovel: **đẩy chủ động** từ một nguồn đến một đích

Plugin `rabbitmq_shovel` chạy một “message pump”: kết nối vào source và destination, consume từ queue (hoặc topology nguồn được cấu hình), republish tại đích rồi xác nhận xử lý nguồn theo ack mode. Shovel phù hợp khi ta biết rõ **nguồn, đích và hướng chuyển**, không cần hiểu nội dung JSON.

```mermaid
flowchart LR
    P["Producer A"] --> QA[("A: migration.pending")]
    QA --> S["RabbitMQ Shovel<br/>consume + republish"]
    S --> QB[("B: migration.pending")]
    QB --> C["Consumer B"]
```

Khác exchange federation: trong cấu hình nguồn là queue, Shovel **tiêu thụ message khỏi queue nguồn** khi chuyển thành công theo ack mode. Nếu một consumer khác cũng đọc chính queue A, hai bên là **competing consumers**; bạn không còn bản nguồn dành riêng cho cả hai. Muốn vừa local consume vừa gửi bản độc lập sang B, hãy dùng **hai source queues** với bindings riêng hoặc một exchange federation phù hợp.

### 4.1. Khi nào Shovel nổi bật?

- Chuyển message từ broker cũ sang broker mới theo một hướng, gồm migration/blue-green với cutover rõ ràng.
- Di chuyển backlog queue giữa vhost hoặc cluster, ví dụ `orders.retry-old` → `orders.retry-new`.
- Kết nối các broker với các phiên bản/chu kỳ nâng cấp độc lập, có thể ở WAN.
- Cầu nối AMQP 0-9-1 ↔ AMQP 1.0 ở những cặp protocol/endpoint được hỗ trợ.
- Chuyển theo routing key hoặc đích được cấu hình, không cần chạy một Java microservice chỉ để republish.

Từ RabbitMQ 4.2 có **local shovels** dùng API nội bộ cho chuyển trong cùng cluster, không phải client AMQP kết nối tới broker khác. Các lựa chọn này phụ thuộc phiên bản và khác với cách dùng Shovel qua hai broker độc lập.

### 4.2. Dynamic Shovel và Static Shovel

| Đặc điểm | Dynamic Shovel | Static Shovel |
| --- | --- | --- |
| Cách khai báo | Runtime parameter, CLI/API/UI | `advanced.config` trên node |
| Khởi động/dừng/chỉnh | Không phải restart node khi đổi định nghĩa | Chỉnh config có thể cần restart |
| Export/import definitions | Hỗ trợ qua broker definitions | Quản trị qua file cấu hình |
| Phù hợp | Phần lớn use case hiện đại, automation/migration | Trường hợp config Erlang tĩnh đặc thù |
| Khuyến nghị | **Ưu tiên mặc định** | Chọn khi có lý do vận hành rõ |

Một dynamic shovel được gắn với vhost về mặt **quản lý runtime parameter**, nhưng `src-uri` và `dest-uri` có thể trỏ sang **hai vhost/cluster khác nhau**. Nó không bị ràng buộc phải chuyển trong cùng vhost.

### 4.3. Ba chế độ acknowledge của Shovel

| `ack-mode` | Thời điểm ack source | Hệ quả khi dest/network lỗi |
| --- | --- | --- |
| `on-confirm` (mặc định) | Sau khi destination **xác nhận publish** | Hướng tới at-least-once; có thể duplicate khi confirm/ack bị mất |
| `on-publish` | Sau khi gửi publish đến destination, **chưa chờ confirm** | Có thể mất message nếu publish không được broker đích chấp nhận |
| `no-ack` | Source dùng automatic ack | Nhanh hơn nhưng có nguy cơ mất message khi relay/destination lỗi |

**Với dữ liệu nghiệp vụ, ưu tiên `on-confirm`.** Nhưng publisher confirm xác nhận phía broker đích đã xử lý publish, **không chứng minh consumer B đã hoàn tất**, và còn phải xét **unroutable** nếu publish tới exchange không có binding phù hợp. Với nguồn/đích trực tiếp là các queue đã khai báo, rủi ro route sai dễ kiểm soát hơn.

### 4.4. Shovel không phải ETL engine

Shovel hỗ trợ đổi đích exchange/routing key và một số message properties; nó **không chạy code Java để parse JSON, gọi API giá, đổi schema phức tạp hoặc quản lý bảng nghiệp vụ**. Nếu yêu cầu là `CustomerV1 → CustomerV3` với validation/quarantine, chọn ứng dụng chuyển tiếp hoặc pipeline biến đổi chuyên dụng.

## 5. Ứng dụng chuyển tiếp: khi nào nên tự viết một bridge?

**Custom bridge** là một ứng dụng đọc message từ A, xử lý theo quy tắc của tổ chức và publish sang B. Có thể dùng Java Client, Spring AMQP (`@RabbitListener` + `RabbitTemplate`), Node.js, Python hoặc tích hợp ngoài RabbitMQ.

```mermaid
flowchart LR
    A[("A: old.customer.events")] --> BR["Bridge service<br/>validate → transform → enrich<br/>filter → redact"]
    BR --> B{{"B: customers.v2"}}
    B --> QB[("B: crm.customer.sync")]
    BR -. "invalid / unsupported" .-> DLQ[("A: bridge.quarantine")]
```

### Những khả năng chỉ code ứng dụng mới thực hiện tốt

- **Đổi schema có version:** ví dụ `customer.name` cũ → `customer.firstName/lastName` mới, phân biệt những trường không suy ra được.
- **Enrichment** từ database hoặc REST API, masking/redaction dữ liệu nhạy cảm.
- **Phân loại động:** routing dựa trên payload, config hoặc quyền/tenant.
- **Chuyển giao thức không được plugin hỗ trợ:** RabbitMQ → Kafka, HTTP API, S3, gRPC, database, webhook.
- **Quy trình lỗi đặc thù:** validate, DLQ/quarantine theo lý do, retry có giới hạn, manual replay.
- **Transactional outbox/inbox:** bảo đảm thay đổi database và ý định gửi đi commit cùng nhau, xử lý duplicate bằng khóa nghiệp vụ.
- **Audit và truy vết:** correlation ID, log nghiệp vụ, kiểm soát số lượng và báo cáo đối soát.

### Chi phí của bridge

Một bridge tự viết phải tự giải quyết connection recovery, publisher confirms, mandatory returns, source acknowledgement, retry/backoff, dead-lettering, idempotency, scaling, concurrency, resource usage, bảo mật và metrics. **Nếu chỉ muốn chuyển nguyên message giữa hai queue**, Shovel thường ít code và ít rủi ro vận hành hơn.

**Bridge không tự mang lại exactly-once** dù dùng Spring Boot và transaction database. Source RabbitMQ ack và destination RabbitMQ publish là hai tài nguyên độc lập. Khi đích đã nhận message nhưng ACK nguồn bị mất, nguồn có thể giao lại; downstream phải idempotent bằng `eventId` ổn định.

## 6. Bảng quyết định: chọn đúng theo mục tiêu

| Nhu cầu | Lựa chọn ưu tiên | Vì sao | Điều cần kiểm thử |
| --- | --- | --- | --- |
| Hai khu vực cần **cùng dòng sự kiện** | **Exchange Federation** | Copy luồng phù hợp theo downstream bindings | Fan-out, reconnect, duplicate, TTL |
| Chia công việc của một logical queue theo **consumer demand** | **Queue Federation** | Chuyển khi nơi khác cần việc, ưu tiên consumer local | Khi local consumer còn chạy, `basic.consume`, reorder |
| Di chuyển backlog queue A → queue B **không biến đổi** | **Shovel `on-confirm`** | Consume rồi republish, đơn giản vận hành | Ack/confirm, replay khi đứt mạng |
| Chuyển vhost hoặc cluster có đích cố định | **Shovel** | Cấu hình source/dest rõ ràng | Quyền, queue type, data safety |
| Bridge AMQP 0-9-1 → AMQP 1.0 được hỗ trợ | **Shovel** | Hỗ trợ hai protocol | Headers/properties/type mapping |
| Chuyển RabbitMQ → HTTP/Kafka/DB | **Ứng dụng chuyển tiếp** | Shovel/Federation không phải connector đa giao thức tùy ý | Error semantics, backpressure, dead-letter |
| Đổi JSON schema, enrich, redact, authorization | **Ứng dụng chuyển tiếp** | Cần business logic | Contract tests, quarantine, idempotency |
| Tạo warm standby dữ liệu qua WAN | **Exchange Federation + kế hoạch DR rõ** | Nhân luồng theo routing, bất đồng bộ | Retention, consistency, RPO/RTO, replay |
| Cần *đồng bộ hai chiều* dữ liệu có conflict resolution | **Thiết kế ứng dụng riêng** (có thể dùng federation làm vận chuyển) | Transport không giải quyết conflict nghiệp vụ | Conflict, ordering, loop, idempotency |
| Một nhóm RabbitMQ node cần replication nội LAN | **Quorum queue/cluster** | Đây là vấn đề HA nội cụm, không phải bridge | Quorum, failover, publisher confirm |

**Quy tắc nhanh:** Nếu chỉ cần *phân phối event giữa các broker* → Federation; *vận chuyển message theo đường đã định* → Shovel; *hiểu và biến đổi ý nghĩa message* → ứng dụng. Sau đó dùng điều kiện reliability, routing và topology để quyết định cụ thể, thay vì chọn theo cảm tính hoặc vì plugin “ít code”.

## 7. Chuẩn bị lab: hai RabbitMQ broker **độc lập**

Để quan sát sự khác nhau, ta dùng hai RabbitMQ broker/cluster riêng. Không gọi `join_cluster` giữa chúng.

| Thuộc tính | Source A | Destination B |
| --- | --- | --- |
| AMQP URI (lab ví dụ) | `amqp://source-broker:5672/integration_lab` | `amqp://dest-broker:5672/integration_lab` |
| Vhost | `integration_lab` | `integration_lab` |
| Topic exchange của event | `lab.orders.events` | `lab.orders.events` |
| Local queue cho exchange federation | `lab.orders.audit` | `lab.orders.remote` |
| Queue cho Shovel | `lab.transfer.source` | `lab.transfer.destination` |
| User connector | Chỉ quyền tối thiểu cần consume/declare | Chỉ quyền tối thiểu cần publish/declare |

**Tên vhost bằng nhau không làm hai broker thành một:** mỗi vhost ở broker A/B là namespace độc lập. Nếu lab chạy hai broker cùng máy, map AMQP ports khác nhau (ví dụ 5672 và 5673), Management UI cũng khác port. Tên `source-broker`/`dest-broker` là hostname **giả định** trong cùng mạng container/lab; thay theo DNS thực tế.

### 7.1. Tạo vhost và user lab

Thực hiện trên **mỗi broker lab** với account quản trị tương ứng:

```bash
# Trên broker A hoặc B (không phải lệnh chạy một lần cho cả hai):
rabbitmqctl add_vhost integration_lab

# Tạo những user connector riêng (nếu user chưa tồn tại).
# Không dùng mật khẩu production và không lưu secret vào Git.
rabbitmqctl add_user lab_link_user 'CHANGE_THIS_LAB_ONLY'

# Cấp rộng chỉ để tập trung vào routing trong vhost lab;
# production phải dùng regex quyền tối thiểu.
rabbitmqctl set_permissions -p integration_lab \
  lab_link_user '.*' '.*' '.*'
```

**Khi triển khai thật:** Federation/Shovel mở AMQP connection như một client bình thường. Nguồn cần quyền đọc queue/thao tác topology mà plugin sử dụng, đích cần quyền publish/configure phù hợp. Dùng TLS (`amqps://`), client authentication, vhost/regex permissions đúng và credentials tách biệt. Nếu URI trong runtime parameter có password, nó có thể xuất hiện qua định nghĩa được export, UI hoặc logs; quản lý quyền xem definitions và chọn cách cấp secret an toàn.

### 7.2. Khai báo topology trước khi bật connector

Với exchange federation, khai báo:

```text
A:
  topic exchange  lab.orders.events
  queue           lab.orders.audit
  binding         lab.orders.events --orders.#--> lab.orders.audit

B:
  topic exchange  lab.orders.events
  queue           lab.orders.remote
  binding         lab.orders.events --orders.created--> lab.orders.remote
```

Với Shovel, khai báo hai queue **riêng**:

```text
A: lab.transfer.source        (source queue)
B: lab.transfer.destination   (destination queue)
```

Để tạo topology qua Java Client, ví dụ trên mỗi broker:

```java
// Chạy trên broker A, channel đã kết nối đến integration_lab:
channel.exchangeDeclare("lab.orders.events", "topic", true);
channel.queueDeclare("lab.orders.audit", true, false, false, null);
channel.queueBind("lab.orders.audit",
        "lab.orders.events", "orders.#");
channel.queueDeclare("lab.transfer.source", true, false, false, null);

// Chạy trên broker B, channel riêng kết nối đến integration_lab:
channel.exchangeDeclare("lab.orders.events", "topic", true);
channel.queueDeclare("lab.orders.remote", true, false, false, null);
channel.queueBind("lab.orders.remote",
        "lab.orders.events", "orders.created");
channel.queueDeclare("lab.transfer.destination",
        true, false, false, null);
```

Đoạn Java là **hai kịch bản chạy trên hai connection khác nhau**, không phải các lệnh khai báo cùng lúc trên một channel. Queue durable không bảo đảm tự động persistent message: publish phải cấu hình persistence và confirms theo yêu cầu.

## 8. Cấu hình **exchange federation** trên broker B

Exchange federation dùng plugin và policy **tại downstream B**. Upstream A không cần được cấu hình “đẩy sang B”, nhưng phải cho phép link của B truy cập qua AMQP.

### 8.1. Bật plugin ở B

```bash
# Trên RabbitMQ B; khi B là cluster thì bật plugin trên các node B.
rabbitmq-plugins enable rabbitmq_federation

# Tùy chọn: thêm tab federation trong Management UI.
rabbitmq-plugins enable rabbitmq_federation_management
```

### 8.2. Khai báo upstream A

```bash
# Chạy trên B. URI lab có password mẫu, chỉ thay trên môi trường thử nghiệm.
# -p là vhost chứa upstream definition và downstream exchange ở B.
rabbitmqctl set_parameter -p integration_lab \
  federation-upstream lab-source-a \
  '{"uri":"amqp://lab_link_user:CHANGE_THIS_LAB_ONLY@source-broker:5672/integration_lab","ack-mode":"on-confirm","max-hops":1}'
```

Các thuộc tính:

- `uri`: endpoint upstream A, gồm vhost nguồn. Trong production thường là `amqps://` hoặc danh sách endpoint cho nhiều node của **cùng upstream cluster**.
- `ack-mode=on-confirm`: liên kết giữ cơ chế xác nhận an toàn; không phải bật exactly-once giữa hai broker.
- `max-hops=1`: giới hạn số federation links cho exchange message; giúp hạn chế cấu trúc vòng/đa hop ngoài dự kiến.

Định nghĩa upstream **chưa làm exchange B tự federate**; cần một policy áp lên exchange.

### 8.3. Áp policy đúng tên exchange

```bash
# Trên broker B:
rabbitmqctl set_policy -p integration_lab lab-federate-orders \
  '^lab\.orders\.events$' \
  '{"federation-upstream":"lab-source-a"}' \
  --priority 10 \
  --apply-to exchanges
```

Đối với một upstream đã đặt tên, `federation-upstream` là key hợp lệ. Nếu muốn kết nối đến **nhiều upstream khác nhau**, dùng `federation-upstream-set` với một set được khai báo hoặc `all`. Không đặt cả `federation-upstream` lẫn `federation-upstream-set` trong cùng policy.

### 8.4. Kiểm tra link và thử phát sự kiện

```bash
# Trên broker B:
rabbitmqctl list_parameters -p integration_lab
rabbitmqctl list_policies -p integration_lab
rabbitmqctl federation_status
```

Tại broker A, publish ba sự kiện tới `lab.orders.events`:

```text
routing key = orders.created
routing key = orders.paid
routing key = payments.created
```

Kết quả dự kiến nếu link đã chạy, queue/bindings đúng và không có consumer lấy message ngay:

| Routing key | A: `lab.orders.audit` bind `orders.#` | B: `lab.orders.remote` bind `orders.created` |
| --- | :---: | :---: |
| `orders.created` | Có | Có |
| `orders.paid` | Có | Không |
| `payments.created` | Không | Không |

**Lý do:** B chỉ cần luồng `orders.created` theo binding đã khai báo, không có nghĩa federation copy mọi message. `orders.paid` vẫn được tiêu thụ tại A nếu consumer A cần; B không có queue binding tương ứng nên không nhận.

Khi link A↔B bị gián đoạn, message mới có thể bị giữ tại các **upstream link queues** do federation quản lý tùy TTL, expires, queue type, link topology và thời điểm binding đã lan truyền. **Không thể hứa lưu vô hạn** nếu link đứt nhiều ngày; phải kiểm thử backlog/retention và theo dõi link queue. Exchange federation cũng **không tự hồi sinh message đã publish từ trước khi link/queue/binding được tạo**.

### 8.5. Xóa cấu hình sau bài lab

```bash
# Trên broker B, chỉ gỡ những cấu hình vừa tạo cho vhost lab.
rabbitmqctl clear_policy -p integration_lab lab-federate-orders
rabbitmqctl clear_parameter -p integration_lab \
  federation-upstream lab-source-a
```

Gỡ policy/parameter **không tự xóa mọi queue nghiệp vụ hoặc xóa message đã chuyển**. Khi dừng liên kết đang phục vụ production, cần có kế hoạch cutover/backup/replay và quyết định xử lý tồn đọng tại link queue.

## 9. Khi nào cần **queue federation** thay cho exchange federation?

Nếu A và B đều có queue `lab.jobs.shared`, những worker ở mỗi site ưu tiên công việc tại local broker và chỉ muốn **mượn công việc từ nơi khác khi thiếu việc**, queue federation là ứng viên.

### 9.1. Cấu hình cơ bản ở B

```bash
# Trên B, đã bật rabbitmq_federation.
rabbitmqctl set_parameter -p integration_lab \
  federation-upstream lab-work-a \
  '{"uri":"amqp://lab_link_user:CHANGE_THIS_LAB_ONLY@source-broker:5672/integration_lab"}'

# Chỉ match queue lab.jobs.shared và chỉ áp cho QUEUES.
rabbitmqctl set_policy -p integration_lab lab-federate-jobs \
  '^lab\.jobs\.shared$' \
  '{"federation-upstream":"lab-work-a"}' \
  --priority 10 \
  --apply-to queues
```

Cần tạo queue cùng tên trên cả A/B và dùng `basic.consume` ở B. Khi A còn consumer local, federation có thể **không chuyển công việc** sang B dù A đang có message; đó là **hành vi thiết kế**, không phải lúc nào cũng là lỗi link.

Không nên cho cùng một queue **vừa áp exchange federation vừa queue federation không được kiểm soát**: message có thể được copy theo exchange rồi lại được chuyển theo queue, tạo nhiều bản khó giải thích. Chỉ định một cơ chế theo một luồng dữ liệu và viết tests cho đường đi.

### 9.2. Bài test chứng minh queue federation là “on demand”

1. Trên A tạo queue `lab.jobs.shared` và publish một batch message.
2. Trên A bật một consumer local; trên B tạo queue tương ứng, policy federation và một consumer. Quan sát cách A được ưu tiên và thời điểm B bắt đầu nhận việc.
3. Tắt **consumer A** (không xóa queue), giữ consumer B đang chờ. Quan sát B bắt đầu lấy những công việc có thể chuyển khi cần.
4. Ghi nhận `messageId` từng message, không coi một event có thể xử lý lại là “một message mới” nếu broker redeliver.
5. Dùng `basic.get` ở B khi local queue rỗng và **không có consumer đăng ký**: không kỳ vọng nó tự liên hệ upstream để kéo message.

**Mục đích:** Chứng minh queue federation khác Shovel **chủ động rút message khỏi source** và khác exchange federation **copy event theo routing**.

### 9.3. Gỡ policy queue federation sau lab

```bash
rabbitmqctl clear_policy -p integration_lab lab-federate-jobs
rabbitmqctl clear_parameter -p integration_lab \
  federation-upstream lab-work-a
```

Nếu hệ thống có cả một exchange federation policy khác, việc gỡ riêng `lab-federate-jobs` không ảnh hưởng policy còn lại. Trước khi dừng thật, xem message đang ở A hay B và kiểm tra consumer đang xử lý; queue federation đã **di chuyển** các message nên chỉ gỡ link không “chuyển lại” tự động những message đã sang B.

## 10. Dynamic Shovel: chuyển một queue từ broker A sang broker B

Đây là ví dụ hữu ích nhất khi nhu cầu là **“lấy message từ queue cũ và đưa sang queue mới, không đổi nội dung”**. Hai queue đã được tạo sẵn ở phần 7:

```text
A/integration_lab : lab.transfer.source       (queue đã tồn tại)
B/integration_lab : lab.transfer.destination  (queue đã tồn tại)
```

Chỉ bật Shovel plugin ở **cluster host Shovel**, ở đây chọn broker B:

```bash
# Trên RabbitMQ B:
rabbitmq-plugins enable rabbitmq_shovel

# Tùy chọn: tab quản trị Shovel status trên Management UI.
rabbitmq-plugins enable rabbitmq_shovel_management
```

### 10.1. Tạo dynamic shovel bằng runtime parameter

```bash
# Trên RabbitMQ B, vhost chứa định nghĩa Shovel.
# Các URI/password chỉ là ví dụ LAB, thay bằng cấu hình an toàn.
rabbitmqctl set_parameter -p integration_lab shovel lab-a-to-b \
  '{
    "src-protocol": "amqp091",
    "src-uri": "amqp://lab_link_user:CHANGE_THIS_LAB_ONLY@source-broker:5672/integration_lab",
    "src-queue": "lab.transfer.source",
    "src-predeclared": true,
    "dest-protocol": "amqp091",
    "dest-uri": "amqp://lab_link_user:CHANGE_THIS_LAB_ONLY@dest-broker:5672/integration_lab",
    "dest-queue": "lab.transfer.destination",
    "dest-predeclared": true,
    "ack-mode": "on-confirm",
    "src-prefetch-count": 100,
    "reconnect-delay": 5
  }'
```

Các trường quan trọng:

| Trường | Ý nghĩa | Tại sao cần |
| --- | --- | --- |
| `src-protocol`/`dest-protocol` | Loại protocol của endpoint, ở đây `amqp091` | Tránh nhầm AMQP 0-9-1 với AMQP 1.0 |
| `src-uri` | Broker/vhost nguồn A | Endpoint và credentials nguồn |
| `src-queue` | Queue mà Shovel consume | Nguồn work queue, không phải upstream exchange |
| `src-predeclared=true` | Chờ queue nguồn đã khai báo | Không tự tạo classic queue sai loại |
| `dest-uri` | Broker/vhost đích B | Endpoint và credentials đích |
| `dest-queue` | Queue đích | Publish thẳng vào queue theo tên |
| `dest-predeclared=true` | Chờ queue đích sẵn có | Giữ topology/quorum queue của ứng dụng |
| `ack-mode=on-confirm` | Chỉ ack source sau destination publisher confirm | Chọn at-least-once thay vì mất message dễ dàng |
| `src-prefetch-count=100` | Giới hạn delivery in-flight chưa ack từ source | Giảm giữ quá nhiều message khi WAN chậm |
| `reconnect-delay=5` | Delay retry sau mất kết nối | Tránh reconnect storm |

**Vì sao dùng `src-predeclared`/`dest-predeclared`?** Một số Shovel config nếu queue chưa tồn tại và không có queue arguments có thể **tự khai báo classic durable queue**. Nếu kiến trúc yêu cầu quorum queue, điều đó tạo topology sai. Với predeclared, đòi hỏi queue đúng loại/arguments đã tồn tại trước khi Shovel hoạt động.

Với dữ liệu nhạy cảm, thay `amqp://` bằng `amqps://`, cấu hình TLS CA/client certificate theo RabbitMQ/Erlang client URI và cấp quyền tối thiểu. Không chép lệnh chứa mật khẩu thật vào lịch sử shell hoặc tài liệu chia sẻ.

### 10.2. Giám sát và vận hành Shovel

```bash
# Trên broker B:
rabbitmqctl shovel_status --formatter=pretty_table

# Xem định nghĩa dynamic runtime parameters của vhost:
rabbitmqctl list_parameters -p integration_lab

# Thử restart Shovel sau khi đã xác minh không mất nguồn/destination:
rabbitmqctl restart_shovel lab-a-to-b

# Dừng/xóa định nghĩa Shovel SAU KHI cutover, không xóa queue nguồn:
rabbitmqctl clear_parameter -p integration_lab shovel lab-a-to-b
```

Management HTTP API (nếu plugin quản trị tương ứng bật):

```text
GET    /api/shovels
GET    /api/shovels/integration_lab
PUT    /api/parameters/shovel/integration_lab/lab-a-to-b
DELETE /api/parameters/shovel/integration_lab/lab-a-to-b
```

Tên vhost đặc biệt như `/` phải URL-encode thành `%2F`. API endpoint tạo dynamic shovel nhận JSON có khóa `value` chứa toàn bộ nội dung cấu hình; không gửi body raw mà thiếu wrapper.

### 10.3. Kết quả khi chuyển message

1. Publish hai message vào **queue nguồn** `lab.transfer.source` tại A (ví dụ qua default exchange với routing key là tên queue). Mỗi message có `messageId` riêng và đặt persistent nếu cần.
2. Khi Shovel chạy, nó consume message từ queue A, publish sang queue B và nhận publisher confirms của B.
3. Sau khi ack source được broker A nhận, số message sẵn sàng ở queue A giảm.
4. Queue B nhận message mới; nếu chưa có consumer thì số message ready tăng.
5. Khi B tạm ngừng, Shovel có thể mất kết nối, retry và **không ack source trước khi nhận confirm hợp lệ**. Các message chưa được ack có thể được A giao lại sau reconnect.

**Cần kiểm chứng bằng event IDs:** Trong một sự cố giữa destination confirm và source ack, cùng logical event có thể tồn tại ở B rồi lại được chuyển từ A lần nữa. Shovel `on-confirm` ưu tiên tránh mất message, **không tránh duplicate tuyệt đối**.

### 10.4. Thay queue đích bằng exchange/routing key

Shovel cũng có thể publish vào exchange B:

```json
{
  "src-protocol": "amqp091",
  "src-uri": "amqp://SOURCE_LAB_URI",
  "src-queue": "lab.transfer.source",
  "src-predeclared": true,
  "dest-protocol": "amqp091",
  "dest-uri": "amqp://DEST_LAB_URI",
  "dest-exchange": "lab.orders.events",
  "dest-exchange-key": "orders.created",
  "ack-mode": "on-confirm"
}
```

Đây là **mẫu JSON minh họa**, không phải URI chạy được: thay `SOURCE_LAB_URI`/`DEST_LAB_URI` bằng URI hợp lệ. Đích `lab.orders.events` phải **được khai báo trước** và có binding vào queue nhận. Không đặt `dest-queue` và `dest-exchange` cùng lúc.

**Rủi ro quan trọng:** Publisher confirm có thể ack một publish đến exchange **không route được** đến queue nào. Khi cần đảm bảo dữ liệu có nơi chứa ở đích, nên ưu tiên target queue đã predeclare hoặc xác minh routing topology/mandatory-return handling theo khả năng plugin/version. Không coi `on-confirm` một mình là bằng chứng consumer B nhận được message.

### 10.5. Khi cần chuyển *một lượng* message rồi dừng

Dynamic Shovel hỗ trợ tham số `src-delete-after` cho một số workload chuyển **N messages** rồi tự gỡ định nghĩa, cùng `src-delete-after-duration` để dừng sau thời lượng được cấu hình (tùy loại Shovel). Việc bật giới hạn này tạo **công việc migration có điểm dừng**, không phải cam kết những message phát sinh sau đó đều được chuyển.

Trước khi dùng ở production:

- Chụp số lượng backlog và tốc độ producer mới; tránh “chuyển xong N” nhưng nguồn tiếp tục nhận thêm dữ liệu.
- Với `src-delete-after=queue-length`, Shovel dùng độ dài queue nguồn khi bắt đầu để quyết định lượng cần chuyển; đây không phải lệnh đóng băng producer. `src-delete-after-duration` được tính từ lúc kết nối nguồn và có thể bắt đầu lại sau reconnect, không phải một deadline tuyệt đối độc lập mọi sự cố.
- Xác nhận destination đã có đủ message theo ID/đối soát, không chỉ dựa một counter.
- Quyết định khi nào ngừng publish ở A, chuyển consumer sang B, và khi nào xóa Shovel.
- Lưu lại thời điểm cutover, những message chưa confirm và kế hoạch rollback.

## 11. Viết ứng dụng chuyển tiếp bằng Java Client

Khi bridge cần **xác thực contract rồi biến đổi schema** mới publish sang B, viết code riêng hợp lý. Ví dụ:

```text
A queue: lab.bridge.source
Body v1: {"eventId":"evt-201","orderId":"O-201","amountMinor":5000}

Bridge:
  1. Verify JSON/event ID/amount.
  2. Map to v2 object, thêm sourceSystem, schemaVersion.
  3. Publish persistent message tới B.
  4. Đợi destination confirm (và kiểm tra unroutable).
  5. Ack A sau khi mọi điều kiện thành công.

B queue: lab.bridge.destination
Body v2: {"eventId":"evt-201","schemaVersion":2,
          "sourceSystem":"legacy-A","orderId":"O-201",
          "amountMinor":5000}
```

### 11.1. Luồng lỗi cần xử lý

```mermaid
flowchart TD
    A[("Source queue A")] --> D["Bridge consume<br/>manual ack"]
    D --> V{"JSON/schema valid?"}
    V -->|"Không"| Q["Quarantine/DLQ<br/>audit nguyên nhân"]
    V -->|"Có"| T["Transform / redact"]
    T --> B["Publish destination B<br/>persistent + mandatory"]
    B --> CF{"Destination confirm<br/>và route hợp lệ?"}
    CF -->|"Có"| ACK["ACK source sau thành công"]
    CF -->|"Không chắc / timeout"| R["NACK/requeue source<br/>retry hữu hạn/backoff"]
    ACK --> I["Downstream idempotent<br/>theo eventId"]
```

**Không ack nguồn trước khi biết trạng thái đích.** Nếu client đã ack A mà publish sang B thất bại, message có thể bị mất khỏi đường xử lý. Nếu publish B thành công rồi bridge crash trước ack A, A có thể redeliver và B có duplicate; consumer B phải tự chống trùng.

### 11.2. Ví dụ Java một-message lab có kiểm tra JSON

Đây là **mẫu thử có giới hạn**: xử lý một message bằng `basicGet` để quan sát riêng thời điểm ack; **không dùng polling `basicGet` làm cơ chế bridge production**. App thật nên dùng `basicConsume` với prefetch, concurrency và lifecycle có kiểm soát.

Dependency ví dụ: `com.rabbitmq:amqp-client`, Jackson 2 `com.fasterxml.jackson.core:jackson-databind`, Java 17+. Hai queue `lab.bridge.source` và `lab.bridge.destination` **đã tồn tại**, không dùng dữ liệu/credential production.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicBoolean;

public final class OneMessageBridgeLab {
    private static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing env " + name);
        }
        return value;
    }

    private static ConnectionFactory factory(String uri) throws Exception {
        ConnectionFactory f = new ConnectionFactory();
        f.setUri(uri);
        return f;
    }

    private static byte[] toVersion2(
            byte[] payload, String expectedEventId) throws Exception {
        ObjectMapper mapper = new ObjectMapper();
        JsonNode old = mapper.readTree(payload);
        if (old == null || !old.isObject()
                || !old.path("eventId").isTextual()
                || !expectedEventId.equals(old.path("eventId").asText())
                || !old.path("orderId").isTextual()
                || old.path("orderId").asText().isBlank()
                || !old.path("amountMinor").isIntegralNumber()
                || old.path("amountMinor").asLong() < 0) {
            throw new IllegalArgumentException("Invalid v1 contract");
        }

        ObjectNode next = mapper.createObjectNode();
        next.put("eventId", expectedEventId);
        next.put("schemaVersion", 2);
        next.put("sourceSystem", "legacy-A");
        next.put("orderId", old.path("orderId").asText());
        next.put("amountMinor", old.path("amountMinor").asLong());
        return mapper.writeValueAsBytes(next);
    }

    public static void main(String[] args) throws Exception {
        var srcFactory = factory(required("BRIDGE_SOURCE_AMQP_URI"));
        var dstFactory = factory(required("BRIDGE_DEST_AMQP_URI"));

        try (Connection srcConn = srcFactory.newConnection();
             Connection dstConn = dstFactory.newConnection();
             Channel src = srcConn.createChannel();
             Channel dst = dstConn.createChannel()) {

            dst.confirmSelect();
            AtomicBoolean returned = new AtomicBoolean(false);

            // Lab: đúng MỘT message in-flight trên destination channel.
            dst.addReturnListener((code, reason, exchange, key, props, bytes) ->
                    returned.set(true));

            GetResponse delivery = src.basicGet("lab.bridge.source", false);
            if (delivery == null) {
                System.out.println("Source queue is empty");
                return;
            }

            long deliveryTag = delivery.getEnvelope().getDeliveryTag();
            String eventId = delivery.getProps().getMessageId();
            byte[] output;

            try {
                if (eventId == null || eventId.isBlank()) {
                    throw new IllegalArgumentException("Missing messageId");
                }
                output = toVersion2(delivery.getBody(), eventId);
            } catch (Exception invalidPayload) {
                // Lỗi contract vĩnh viễn: cần DLX/DLQ hoặc quarantine.
                src.basicReject(deliveryTag, false);
                System.err.println("Rejected invalid v1 message: " +
                        invalidPayload.getClass().getSimpleName());
                return;
            }

            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .messageId(eventId)
                            .contentType("application/json")
                            .contentEncoding("UTF-8")
                            .deliveryMode(2)
                            .build();

            try {
                dst.basicPublish(
                        "", "lab.bridge.destination",
                        true, // mandatory: yêu cầu return nếu không route.
                        props, output);

                dst.waitForConfirmsOrDie(5_000);
                if (returned.get()) {
                    throw new IllegalStateException("Destination unroutable");
                }
            } catch (Exception publishFailure) {
                // Không biết chắc B đã nhận? Không ACK A.
                // Đây là minh họa, production dùng retry hữu hạn/backoff.
                src.basicNack(deliveryTag, false, true);
                throw publishFailure;
            }

            // Ack NẰM NGOÀI catch publish: nếu ACK bị lỗi mạng,
            // để RabbitMQ redeliver và consumer B dedupe eventId.
            src.basicAck(deliveryTag, false);
            System.out.println("Forwarded and acknowledged " + eventId);
        }
    }
}
```

**Giới hạn bắt buộc hiểu khi nâng cấp thành bridge production:**

1. Demo dùng `basicGet` một lần, không có concurrency; cần thay bằng `basicConsume`, `basicQos` và kiểm soát consumer lifecycle.
2. `ReturnListener` và publisher confirms được nhận qua callback bất đồng bộ; với **nhiều message đồng thời**, phải tương quan returns và confirms theo từng publish, xử lý cả race/timeout. Không dùng một `AtomicBoolean` toàn cục để quyết định kết quả của batch; đây chỉ là ví dụ một message, destination queue đã predeclare.
3. Một message lỗi contract được `basicReject(requeue=false)` chỉ vào DLQ nếu source queue có **dead-letter exchange và routing** được cấu hình. Nếu không, nó có thể bị discard. Trong production cần xác nhận đường quarantine bền vững trước khi reject.
4. `basicNack(requeue=true)` cho lỗi publish tạm thời có thể tạo vòng lặp nóng nếu destination luôn lỗi. Dùng retry có delay, backoff và ngân sách tối đa, rồi cảnh báo/quarantine.
5. Nếu database của bridge tham gia xử lý, dùng outbox/inbox khi cần atomicity giữa DB state và ý định publish; đừng nhét nhiều bước không atomic vào một `try` rồi coi là transaction.
6. Ví dụ chỉ chuyển một tập field và chuẩn hóa content type. Với message thực tế phải định nghĩa rõ TTL, correlation ID, trace headers và quyền giữ/chuyển thông tin nhạy cảm.

### 11.3. Nếu dùng Spring AMQP

Có thể triển khai hai `CachingConnectionFactory` độc lập cho broker A và B, một `SimpleRabbitListenerContainerFactory` lắng nghe A và một `RabbitTemplate` publish B. Với `@RabbitListener` chế độ container ack sau method thành công, đảm bảo method **chỉ return sau khi đích thực sự đạt điều kiện xác nhận**; nếu nhận exception, container quyết định retry/reject theo cấu hình.

Không chỉ gọi `rabbitTemplate.convertAndSend(...)` rồi return để suy rằng B đã lưu message: publish là thao tác bất đồng bộ, confirm có thể đến sau. Dùng correlated publisher confirms, returns, timeout và callback/future phù hợp với phiên bản Spring AMQP, cộng với idempotent consumer B. Khi nhiều listener cùng chuyển, mỗi callback phải ghép đúng event ID và không chia sẻ raw `Channel` không thread-safe.

## 12. Độ tin cậy giữa hai broker: không có giao dịch atomic mặc định

Giả sử Shovel hoặc custom bridge nhận một message có `eventId=E1` từ A, rồi publish sang B. Có hai xác nhận độc lập:

1. **Publisher confirm của B**: broker B đã xử lý publish theo semantics của đích.
2. **Consumer acknowledgement tại A**: broker A biết relay đã hoàn tất công việc và có thể bỏ delivery khỏi trạng thái chờ xử lý.

Không có thao tác AMQP 0-9-1 tiêu chuẩn nào biến việc **“publish ở B + ack ở A”** thành một transaction phân tán atomic trên hai broker độc lập.

```mermaid
sequenceDiagram
    participant A as RabbitMQ A
    participant R as Shovel / Bridge
    participant B as RabbitMQ B
    A->>R: Delivery E1 (unacked)
    R->>B: Publish E1
    B-->>R: Publisher confirm ACK
    Note over R: Crash ngay sau confirm
    A-->>R: Connection mất, requeue E1
    R->>A: Reconnect và nhận E1 lần nữa
    R->>B: Publish E1 lần 2
    Note over B: Có thể có 2 bản cùng eventId
```

### 12.1. Ma trận failure windows

| Sự cố xảy ra | Đã có E1 ở B? | A đã ack? | Hành vi đúng |
| --- | --- | --- | --- |
| Trước khi bridge lấy message | Chưa do bridge này | Chưa | Có thể lấy lại từ A |
| Sau khi lấy A, trước publish B | Chưa | Chưa | Requeue A, retry |
| Publish B chưa nhận confirm | **Không rõ**: B có thể đã nhận | Chưa | Giữ/requeue A; B phải dedupe nếu gửi lại |
| B confirm xong, relay chết trước ack A | **Có thể đã có bản tại B** | Chưa | Redelivery từ A; cùng `eventId`, downstream idempotent |
| A nhận ack thành công | B đã được xác nhận theo contract | Có | A không cần gửi lại delivery đó |
| Dùng `on-publish`, B hỏng trước persist/confirm | Có thể **chưa** | Có thể đã ack | **Nguy cơ mất message** |
| Destination confirm nhưng exchange không route | Có thể **không queue nào giữ** | Tùy bridge/Shovel | Cần mandatory returns/topology assertions |

**Hãy chọn điều cần bảo vệ:** Với business events quan trọng, chấp nhận duplicate nhưng có thể nhận diện và khử trùng thường tốt hơn “không duplicate nhưng mất message khi lỗi mạng”. `on-confirm` giúp giảm nguy cơ mất nhưng **không bảo đảm exactly-once**.

### 12.2. Cách đảm bảo message có danh tính ổn định

Một contract đơn giản nên có:

```json
{
  "eventId": "E1",
  "eventType": "orders.created",
  "schemaVersion": 2,
  "occurredAt": "2026-11-28T07:00:00Z",
  "sourceSystem": "orders-A",
  "data": {
    "orderId": "ORD-101"
  }
}
```

Khi relay cùng **một logical event**, giữ nguyên `eventId` dù publish lại, restart hoặc chuyển đổi schema. Có thể đặt AMQP `messageId=eventId` nhưng **không dựa duy nhất vào delivery tag** (tag thay đổi theo channel) hoặc cờ `redelivered` (producer duplicate là hai message publish mới, có thể không có cờ).

Downstream dùng inbox table/unique constraint theo `consumer_name` + `eventId`, và commit inbox **cùng transaction** với side effect. Khi event ID bị tái sử dụng với nội dung nghiệp vụ khác, kiểm tra fingerprint và cảnh báo collision, không im lặng bỏ qua.

### 12.3. Các tham số reliability cần nhìn cùng nhau

| Cơ chế | Ở đâu? | Bảo vệ gì? | Không bảo vệ gì? |
| --- | --- | --- | --- |
| Publisher confirms | B / publisher relay | Biết broker B đã xử lý publish | Consumer B đã hoàn tất |
| Mandatory returns | B / publisher relay | Phát hiện message không route vào queue | Queue tồn tại/consumer khỏe vĩnh viễn |
| Manual acknowledgements | A / relay consumer | Không bỏ source trước khi xử lý | Không tạo atomic transaction A↔B |
| Queue durable/quorum | A/B | Tăng bền vững/sẵn sàng của queue theo thiết kế | Không tự sửa sai route/contract |
| Persistent messages | Publisher | Giúp lưu giữ message qua broker restart theo queue semantics | Không tạo exactly-once |
| Retry/backoff | Federation/Shovel/bridge | Hồi phục lỗi mạng tạm thời | Không giải quyết lỗi dữ liệu vĩnh viễn |
| DLQ/quarantine | A hoặc B | Cách ly message không xử lý được | Không tự tạo nếu chưa cấu hình |
| Inbox/unique key | Consumer B/DB | Ngăn tác động nghiệp vụ trùng | Không ngăn hai physical messages tồn tại |
| Outbox | Producer/bridge có DB | Atomic business update + ý định publish trong **một DB** | Không đảm bảo publish B chỉ một lần |

### 12.4. Backpressure và điểm nghẽn khi WAN đứt

Khi B tạm dừng:

- **Shovel** với `on-confirm` có thể giữ một số message in-flight tại A; những message chưa ack sẽ quay lại trạng thái sẵn sàng khi connection bị đóng.
- **Exchange federation** có thể tích lũy message tại những queue nội bộ phía upstream của liên kết. Retention, TTL, loại queue và giới hạn backlog quyết định có giữ đủ khi WAN đứt lâu không.
- **Queue federation** không kéo công việc nếu không có nhu cầu và điều kiện phù hợp; backlog có thể vẫn ở A.
- **Bridge** cần giảm tốc đọc khi B chậm, giới hạn concurrency/prefetch, có retry có delay và báo động backlog.

Không đặt prefetch quá cao chỉ để tăng throughput: hàng nghìn message in-flight làm tăng RAM, thời gian recovery và số message có thể cần redeliver sau crash. Đo batch confirm latency, RTT, kích thước message, network bandwidth và tài nguyên hai broker trước khi nâng concurrency.

## 13. Routing, ordering, TTL và loop — các rủi ro dễ bị bỏ quên

### 13.1. Fan-out sang nhiều site khác với chia một work queue

Nếu một event cần được cả site A và site B xử lý, phải tạo **bản logic độc lập cho mỗi nhóm consumer**. Exchange federation thường phù hợp: event được route tại A và copy sang exchange B theo bindings.

Nếu source queue A chỉ có **một bản message** và Shovel cùng một consumer A cạnh tranh đọc nó, **chỉ một bên nhận một delivery**. Shovel không tạo bản riêng cho A một cách tự động.

### 13.2. Ordering không phải cam kết toàn hệ thống

Ngay cả khi một RabbitMQ queue có thứ tự publish nhất định, trên WAN:

- Federation có thể có nhiều links, route và queue buffering khác nhau.
- Queue federation có thể chuyển message qua những tuyến khác nhau theo nhu cầu.
- Shovel/bridge có retry, nhiều consumers, prefetch và nhiều queue partition.
- Message E2 có thể tới B trước E1 nếu E1 lỗi/retry hoặc B xử lý đồng thời.

Nếu nghiệp vụ đòi thứ tự trong **một aggregate** (ví dụ trạng thái đơn hàng), dùng `aggregateId` + `aggregateVersion` và kiểm soát thứ tự theo entity/partition. Không kỳ vọng một đường Federation/Shovel tự cam kết global FIFO hoặc exactly-once.

### 13.3. TTL và DLX không tự đồng bộ

Queue/message TTL, DLX, overflow, quorum queue delivery limit và retry topology được khai báo trên **queue của từng broker**, không tự copy nguyên xi chỉ vì có Federation/Shovel.

- Queue federation có thể làm **timer TTL reset** khi message chuyển đến queue khác, theo semantics được tài liệu mô tả.
- Exchange federation có internal upstream queues với retention/expires và queue type riêng; phải theo dõi chúng.
- Shovel có thể giữ/sửa một số message properties, nhưng đích áp dụng TTL/DLX/limits **của chính queue B**.
- Custom bridge có thể đổi timestamp hoặc content, nhưng phải quyết định chính sách expiration ở đích: giữ age gốc, reset, hay reject khi quá deadline.

**Ví dụ:** Message có deadline xử lý trong 5 phút. Nếu nằm tại A 4 phút rồi chuyển sang B, reset TTL từ đầu có thể cho nó thêm 5 phút, làm xử lý quá hạn nghiệp vụ. Gắn `expiresAt`/deadline trong contract và consumer kiểm tra theo thời gian chuẩn, thay vì chỉ trông chờ broker queue TTL.

### 13.4. Tránh vòng lặp khi link hai chiều

Nếu A federate B và B federate A, hoặc Shovel A→B đồng thời có Shovel B→A, cùng message có thể đi vòng liên tục nếu không có điều kiện kết thúc/giám sát. Exchange federation có `max-hops` và cơ chế tránh một số vòng, **không bảo đảm không duplicate khi có nhiều đường khác nhau**. Shovel đơn giản không tự hiểu semantics của event “đã đi qua đây”.

Thiết kế an toàn:

1. Mỗi luồng có **owner và direction** rõ ràng.
2. Nếu hai chiều, phân biệt exchange/queue/route theo **nguồn origin** và destination business.
3. Duy trì `eventId`, `origin`, `schemaVersion` và có thể thêm `hopCount` đối với custom bridge, kèm tối đa hops.
4. Không tin tùy ý header nguồn bên ngoài như bằng chứng authorization.
5. Giám sát message rate, duplicate rate và queue growth để phát hiện loop.

## 14. Bảo mật khi nối các broker độc lập

Federation/Shovel mở AMQP connections tương tự ứng dụng, không thừa hưởng mọi quyền từ cluster peer. Mỗi site có thể có **vhost, user, TLS CA và policy riêng**.

### 14.1. Ma trận quyền tối thiểu

| Actor | Nguồn A | Đích B |
| --- | --- | --- |
| Federation exchange link | Quyền để consume internal link queue, declare/bind theo yêu cầu plugin | Quyền định nghĩa policy/upstream trên B do admin; link vận hành nội bộ |
| Shovel A→B | Quyền **read** queue nguồn, có thể cần `configure` nếu tự declare | Quyền **write** exchange/queue đích, có thể cần `configure` nếu tự declare |
| Custom bridge A→B | Quyền **read** source queue | Quyền **write** destination exchange, không cần admin nếu topology predeclared |
| Admin/automation | Thay đổi parameters, policies, plugins | Tương tự nhưng qua account quản trị riêng |

Đừng dùng cùng account `administrator` cho mọi link. Nếu muốn read-only ở A và publish-only ở B, đặt **hai credentials riêng** trên hai broker; regex `read`/`write`/`configure` phải giới hạn đúng tài nguyên, kể cả những queue do Federation tạo nội bộ.

### 14.2. TLS và secrets

- Sử dụng `amqps://` và peer verification/hostname validation phù hợp các phiên bản RabbitMQ/Erlang và TLS clients.
- Không tắt kiểm CA chỉ để “cho Shovel kết nối được”.
- Quản lý CA trust, cert rotation và quyền file private key; nếu dùng mTLS phải xét xác thực client certificate.
- Với URI có username/password, giữ cấu hình như secret, hạn chế quyền đọc runtime parameters, exported definitions, backup và logs.
- Tách mạng nội bộ; chỉ mở port AMQP/TLS cần thiết. Management API không cần public Internet.
- Cân nhắc tenant isolation khi liên kết hai công ty/vùng pháp lý khác nhau; không truyền dữ liệu vượt chính sách chỉ vì routing hoạt động.

### 14.3. Tin cậy metadata từ upstream

Các header như `userId`, `tenantId`, `origin` không tự biến thành bằng chứng nguồn đáng tin khi chuyển qua broker khác. Federation có tham số `trust-user-id`; **chỉ bật khi thực sự tin upstream và toàn bộ upstream mà nó tin**, vì nó ảnh hưởng cách xử lý validated user-id. Custom bridge nên kiểm tra nguồn/authorization rồi tự gắn trace metadata đã được xác nhận, không kế thừa mọi header bên ngoài.

Không log toàn bộ payload chứa PII/secret khi message lỗi. Logs nên dùng `eventId`, `sourceCluster`, `destinationCluster`, exception class và tương quan, trong giới hạn audit/data retention.

## 15. Quan sát liên kết và chẩn đoán sự cố

Một link “running” chỉ cho thấy một thành phần kết nối đang hoạt động; nó không chứng minh **mọi sự kiện hợp lệ đã được xử lý ở đích**. Cần quan sát đồng thời link status, queue depths, throughput, confirm latency và dữ liệu đối soát.

### 15.1. Công cụ quan sát theo cách triển khai

| Phương án | Công cụ quan sát | Điều cần kiểm tra |
| --- | --- | --- |
| Exchange federation | `rabbitmqctl federation_status` trên node/Management `Admin > Federation Status`, `GET /api/federation-links` | Link đang chạy, đúng upstream/exchange, trạng thái lỗi/reconnect |
| Queue federation | Như trên, cộng queue depth/consumer counts hai bên | Consumer local, demand ở downstream, tốc độ chuyển |
| Dynamic Shovel | `rabbitmqctl shovel_status`, `GET /api/shovels` | Shovel có running, source/dest URI chính xác, retries |
| Custom bridge | App metrics, traces, structured logs, deployment health | Event in/out, transform errors, confirms, returns, ack, DLQ |
| Cả ba | RabbitMQ Management/Prometheus, consumer/business audit | Backlog, end-to-end delay, duplicate rate, loss investigation |

**Chú ý phạm vi CLI:** `rabbitmqctl federation_status` có thể hiển thị trạng thái link trên **node được gọi**, không nhất thiết gom toàn cluster; Management plugin tập hợp thông tin hữu ích ở cấp cluster. Khi một link chạy trên node khác, một lệnh CLI ở node hiện tại có thể không liệt kê nó dù link đang khỏe. Theo hướng dẫn RabbitMQ, exchange federation links có khả năng chuyển sang node khác khi node downstream đang chạy link gặp sự cố.

### 15.2. Những chỉ số nên đo

| Metric/đại lượng | Cách dùng | Cảnh báo gợi ý |
| --- | --- | --- |
| Link status và thời gian down | Federation/Shovel state | Link mất kết nối vượt ngân sách RTO |
| Source `messages_ready` | Queue nguồn hoặc internal federation queue khi quan sát được | Backlog tăng khi đích offline |
| Source `messages_unacknowledged` | Message đã giao nhưng chưa ack | In-flight tăng liên tục |
| Destination `messages_ready` | Backlog tại đích | Consumer đích quá chậm |
| Publisher confirm latency | Shovel/bridge và broker | WAN hoặc quorum dest chậm |
| `bridge_events_in_total` | App bridge tự khai báo | So sánh với số đầu ra |
| `bridge_events_out_confirmed_total` | App bridge tự khai báo | Đầu ra được đích xác nhận |
| `bridge_unroutable_total` | Returns từ publisher | Exchange/bindings sai |
| `bridge_invalid_payload_total` | Validation/quarantine | Schema chưa tương thích |
| `bridge_duplicate_seen_total` | Consumer inbox | Redelivery/retry/loop tăng |
| Tuổi event cũ nhất chưa chuyển | Inventory/queue payload timestamps | Link lag vượt SLO |

Những metric tên `bridge_*` là **gợi ý do ứng dụng tự instrument**, không phải tên mặc định RabbitMQ. Muốn tính **end-to-end delivery lag**, nên gắn thời gian phát sinh event và ghi thời điểm được consumer B commit; nếu chỉ dùng queue count có thể bỏ sót lỗi message bị chuyển nhưng xử lý không thành công.

### 15.3. Triệu chứng thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Hướng kiểm tra |
| --- | --- | --- |
| Federation link không xuất hiện | Chưa bật plugin ở downstream, upstream chưa tạo, policy không match | `list_parameters`, `list_policies`, node logs, regex |
| Federation link chạy nhưng B không nhận event | B không có binding cần thiết, message gửi trước khi link thiết lập | Exchange type, bindings B, publish time, topology |
| Queue federation B không nhận dù A có backlog | A đang có local consumer, B thiếu demand, dùng `basic.get` | Consumer status ở A/B, đặc tính queue federation |
| Shovel đứng ở trạng thái waiting/reconnecting | URI/credentials/TLS/permissions sai, queue predeclared chưa có | Logs Shovel, URI, queue type, ACL |
| Shovel chạy nhưng đích sai | `dest-queue` hoặc `dest-exchange-key` cấu hình nhầm | Parameters, queue/exchange và routing |
| Message nguồn giảm nhưng đích không thấy | Đích có consumer ăn ngay, routing sai hoặc dùng ack mode rủi ro | Consume rate B, returns/confirm, Shovel ack mode |
| Đích thấy cùng `eventId` nhiều lần | Mất confirm/ack, restart, loop hoặc hai link trùng | Duplicate audit, link topology và idempotency |
| Destination queue count tăng mãi | Consumer B lỗi/chậm, retry/dead-letter kẹt | Consumer health, DLQ, processing latency |
| Message từ A tới B bị sai schema | Bridge mapping lỗi, metadata/coding khác ngôn ngữ | Contract fixtures, JSON Schema, contentType |
| Link chỉ lỗi khi TLS bật | CA, cert/key, hostname, Erlang TLS options | TLS logs cả hai đầu; không tắt peer verification |
| Policy federation bị “mất” sau khi thêm policy khác | Nhiều user policies match một resource, priority không đúng | Effective policy; chỉ một policy thắng, không tự merge |

**Thứ tự debug:** kiểm tra client/producer publish → source exchange và queue → trạng thái connector → WAN/TLS/ACL → destination exchange/binding và queue → consumer B và database. Đừng chỉ nhìn link status rồi kết luận message đã được ứng dụng xử lý.

## 16. Migration/cutover: ví dụ di chuyển broker cũ sang broker mới

Giả sử hệ thống A đang xử lý hàng trăm nghìn message/ngày và cần chuyển sang cluster B. Dùng Shovel cho **backlog move** hoặc queue federation cho một số kịch bản blue-green, nhưng cần kế hoạch để không mất những message phát sinh trong lúc cutover.

### 16.1. Các giai đoạn

| Giai đoạn | Việc thực hiện | Exit criteria |
| --- | --- | --- |
| **Khảo sát** | Inventory exchanges, queues, bindings, policies, message type, DLQ, schema | Biết rõ luồng và số tồn |
| **Chuẩn bị B** | Tạo vhost, accounts, TLS, queue/exchange đúng type, permissions, monitoring | B có topology hoạt động và đủ capacity |
| **Dry-run** | Copy fixture hoặc chuyển queue lab, kiểm tra IDs/properties | Không mất dữ liệu; duplicate được xử lý |
| **Bật chuyển** | Tạo Shovel `on-confirm` hoặc Federation phù hợp, theo dõi lag | Link ổn định, throughput đủ |
| **Chốt nguồn mới** | Dừng producer ghi vào A **hoặc** có cơ chế dual-publish/outbox được kiểm soát | Không có dòng sự kiện mới ngoài kế hoạch |
| **Drain và đối soát** | So IDs/event counts, unacked, DLQ, in-flight, consumer B | Các message cần thiết được xác nhận/tiêu thụ |
| **Chuyển consumers/producers** | Cutover traffic sang B theo canary/rolling | SLO, latency, ack và business output đạt |
| **Quan sát sau cutover** | Giữ nguồn A ở chế độ an toàn để rollback, không xóa vội | Không có missing IDs/loop |
| **Dọn dẹp** | Gỡ Shovel/Federation runtime params/policies và tài nguyên không cần | Có audit/backup và kế hoạch rollback rõ |

### 16.2. Không chọn Shovel như “copy backup” mà không cân nhắc

Vì Shovel consume queue nguồn, nó **di chuyển**, không bảo tồn backlog nguồn cho consumer A và B đồng thời. Nếu yêu cầu là **mirror một luồng event mới** để chạy song song B trước cutover, cân nhắc exchange federation hoặc tạo source queue riêng dành cho Shovel.

Nếu chạy consumers trên cả A và B trong giai đoạn migration, quyết định message nào cần một kết quả nghiệp vụ và message nào là canary shadow chỉ để đọc. Không để hai hệ thống cùng thực hiện charge/payment thật trên cùng event chỉ vì muốn đánh giá throughput.

### 16.3. Đối soát dữ liệu thay vì chỉ so queue count

Queue A giảm còn 0 không bảo đảm destination xử lý đủ: có thể message bị dead-letter, expired, reject, route sai, hoặc consumer B đã lấy. Dùng:

- Danh sách `eventId` được producer chấp nhận, chuyển qua bridge và consumer B commit.
- Unique key/idempotency trên kết quả nghiệp vụ.
- Số lỗi conversion, quarantine/DLQ, expired và duplicate.
- Tồn kho unacked/in-flight và backlog của internal queues khi có.
- Một khoảng quan sát sau cutover đủ dài cho retry và message đến muộn.

**Đối soát bằng logical event IDs** đáng tin cậy hơn so sánh hai queue lengths tại hai thời điểm khác nhau.

### 16.4. Kế hoạch rollback

Nếu B không đạt SLO sau cutover:

1. Chặn producer chuyển sang trạng thái gây split-brain.
2. Xác định message nào đã được B commit, message nào chỉ được nhận nhưng chưa xử lý, message nào còn ở A.
3. Quyết định đường replay/copy ngược có **dedupe** và được phê duyệt; không bật Shovel B→A mù quáng khi A→B vẫn chạy.
4. Duy trì event IDs, contract versions và audit.
5. Không xóa queue/definitions tại A trước khi xác nhận khôi phục hoàn tất.

Với sự kiện bất biến dễ replay, rollback có thể đơn giản hơn với lệnh ghi nghiệp vụ/tài chính; mọi quyết định phải dựa trên contract và nguy cơ tác động lặp.

## 17. Kịch bản thực hành trên hai broker cô lập

**Chuẩn bị:** Hai RabbitMQ broker lab riêng, Management UI nếu có, quyền bật plugin, Java 17+, RabbitMQ Java Client/Jackson hoặc Spring Boot tùy chọn. Không dùng production credentials, không ngắt đường mạng cluster production.

### Lab A — chứng minh exchange federation **copy event**

1. Tạo `lab.orders.events` topic exchange ở A và B, queues/bindings như phần 7.
2. Bật plugin Federation tại B, khai báo `lab-source-a` và exchange policy `lab-federate-orders`.
3. Xác minh `rabbitmqctl federation_status` hoặc Management Federation Status báo link chạy.
4. Publish ở A các routing keys `orders.created`, `orders.paid` và `payments.created` với `messageId` khác nhau.
5. Xem queue A và B, ghi nhận chỉ `orders.created` xuất hiện tại B theo binding.
6. Đưa kết nối A↔B vào trạng thái gián đoạn **trong lab**, publish thêm messages, nối lại và đối soát các message còn trong phạm vi retention.
7. Kiểm tra không có bản sự kiện cũ tự nhiên xuất hiện nếu event đã được publish **trước khi** binding/link được thiết lập.

**Điều cần giải thích:** A không nhường message của local queue cho B; federation exchange tạo luồng copy theo downstream routing requirements.

### Lab B — chứng minh queue federation là **consumer-driven**

1. Tạo `lab.jobs.shared` ở cả A và B.
2. Bật queue federation policy, chạy consumer A và consumer B.
3. Publish backlog ở A, quan sát local consumer A được ưu tiên; không dự đoán B tự hút hết backlog.
4. Dừng consumer A, để consumer B chờ việc; quan sát B có thể lấy message từ A khi cần.
5. Dùng `basic.get` riêng khi B local queue rỗng và không chạy consumer B để minh họa giới hạn polling.
6. Ghi lại logical IDs và kết quả xử lý, kiểm tra duplicate/reorder khi restart.

**Điều cần giải thích:** Queue federation không phải lệnh “copy đầy đủ queue A sang queue B”.

### Lab C — chứng minh Shovel chuyển liên tục theo `on-confirm`

1. Tạo `lab.transfer.source` tại A và `lab.transfer.destination` tại B.
2. Khai báo dynamic shovel `lab-a-to-b` với `on-confirm`, predeclared topology và prefetch hữu hạn.
3. Publish 20 message có `eventId`/`messageId` riêng vào nguồn.
4. Quan sát Shovel status, source giảm số message, destination tăng số message khi chưa có consumer.
5. Tạm dừng broker B hoặc ngắt WAN trong mạng lab; kiểm tra Shovel reconnect và A vẫn có message chưa ack.
6. Khôi phục B, quan sát có thể nhận duplicate trong failure window; dedupe theo ID.
7. Thử đổi ack mode **chỉ với message giả không quan trọng** để so sánh `on-confirm` và `on-publish`, không cố ý gây mất dữ liệu thật.
8. Gỡ Shovel definition sau lab, giữ queue và log để đối soát.

### Lab D — bridge Java thay đổi schema

1. Tạo `lab.bridge.source` ở A và `lab.bridge.destination` ở B, có DLQ/quarantine ở A.
2. Publish message v1 hợp lệ `evt-201`, chạy `OneMessageBridgeLab`, xác nhận JSON v2 có `schemaVersion=2` và `eventId` không đổi.
3. Publish message sai contract (thiếu `orderId` hoặc `amountMinor` là chuỗi); kiểm tra bị reject và tới DLQ **nếu** đã cấu hình.
4. Cho destination B offline; kiểm tra source không bị ack sớm.
5. Mô phỏng B đã confirm nhưng bridge crash trước ack A; chạy lại với cùng eventId và xác nhận downstream idempotency.
6. So sánh số message vật lý tại B với số logical event đã commit: chúng có thể khác nhau do retry.

### Lab E — chọn kiến trúc theo yêu cầu giả lập

Với mỗi yêu cầu, viết ra quyết định, routing topology và một test chống lỗi:

| Yêu cầu | Gợi ý phương án | Test quan trọng |
| --- | --- | --- |
| Mỗi region cần bản sự kiện đơn hàng của riêng mình | Exchange Federation | Binding filter và link restart |
| Công việc batch phân phối nơi có consumer rảnh | Queue Federation | Upstream có/không có local consumer |
| Chuyển backlog queue cũ sang queue mới | Dynamic Shovel | Destination confirm rồi source ack |
| Đổi payload Java cũ sang JSON contract mới | Custom bridge | Schema compatibility + quarantine |
| Đẩy event RabbitMQ sang webhook thanh toán | Custom bridge | Timeout, HTTP idempotency key, outbox |

**Tiêu chí hoàn thành:** Có bằng chứng RabbitMQ A/B độc lập, mỗi cơ chế tạo ra đúng **hành vi copy/move/transform**, test được mất kết nối và phân biệt publisher confirm với ack xử lý nghiệp vụ.

## 18. Checklist quyết định trước khi triển khai production

| Câu hỏi | Nếu chưa có câu trả lời, cần làm gì? |
| --- | --- |
| Message phải được **copy** hay **move**? | Xác định ownership và consumer groups trước khi chọn |
| Nhu cầu là theo **routing bindings** hay consumer demand? | Phân biệt exchange/queue federation |
| Có yêu cầu đổi schema, gọi API hoặc cập nhật DB? | Dùng app bridge, contract test và outbox nếu cần |
| Có phải chuyển một backlog hữu hạn rồi dừng? | Cân nhắc dynamic Shovel `src-delete-after`, cutover rõ |
| Dữ liệu được phép duplicate không? | Thiết kế idempotency; không kỳ vọng exactly-once |
| Mất network 30 phút thì dữ liệu nằm ở đâu? | Kiểm tra source/internal queues, retention, capacity |
| Message có TTL/deadline không? | Kiểm thử việc timer reset và business expiration |
| Có thể có hai đường A↔B không? | Kiểm tra loops, duplicate routes và max-hops |
| Có nhiều sites/regions, ai sở hữu policy? | Tổ chức upstreams, permissions, audit và change management |
| Credentials/TLS ở đâu? | Secret management, CA rotation và least privilege |
| Consumer B phải xử lý theo thứ tự? | Aggregate version, partition strategy và test reorder |
| Khi nào coi cutover hoàn tất? | Logical event ID reconciliation và SLO |
| Nếu bridge/Shovel dừng, ai nhận cảnh báo? | Dashboards, link status, RTO và on-call |
| Cần rollback không mất dữ liệu? | Giữ source/backup, runbook replay và dedupe |

## 19. Câu hỏi tự kiểm tra

1. Vì sao không nên kéo một RabbitMQ cluster qua WAN chỉ để chuyển vài sự kiện?
2. “Upstream” và “downstream” trong Federation nghĩa là gì? Bên nào khai báo policy?
3. Exchange federation khác queue federation ở **copy** hay **move**?
4. Vì sao một downstream exchange không có binding có thể không nhận event từ upstream?
5. Queue federation có phải giải pháp mirror toàn bộ message của queue A sang B không?
6. Khi upstream còn local consumers, queue federation xử lý nhu cầu downstream thế nào?
7. `basic.get` trên queue federated có tự kéo message từ remote broker khi local rỗng không?
8. Dynamic Shovel khác Static Shovel ở cách cấu hình/restart như thế nào?
9. Vì sao `ack-mode=on-confirm` thường an toàn hơn `on-publish` và `no-ack`?
10. Nếu Shovel đã nhận confirm tại B nhưng chưa ack A thì crash, chuyện gì có thể xảy ra?
11. Vì sao một Shovel consume cùng queue với consumer A có thể làm consumer A nhận ít message hơn?
12. Với bridge đổi schema, tại sao Shovel không thay được ứng dụng?
13. Vì sao publisher confirm từ B không có nghĩa consumer B đã commit database?
14. Khi publish đến exchange không có binding, confirm có thể thành công không? Làm sao phát hiện?
15. Cần giữ định danh nào để dedupe cùng một event khi retry?
16. `max-hops` giải quyết những trường hợp loop nào và còn rủi ro duplicate gì?
17. TTL của queue ở B có tự giống TTL của queue A không?
18. Vì sao đối soát bằng `eventId` quan trọng hơn so hai queue count khi migration?
19. Nếu chạy song song exchange federation và Shovel cho cùng luồng, rủi ro gì?
20. Trước khi ngắt nguồn A trong cutover, những điều kiện dữ liệu/capacity nào phải kiểm tra?
21. Nếu ứng dụng bridge viết dữ liệu vào database rồi publish RabbitMQ, tại sao cần cân nhắc outbox?
22. Trong trường hợp nào nên dùng queue federation để chia công việc, nhưng không nên dùng để fan-out mọi sự kiện?

## Tài liệu tham khảo

- [RabbitMQ — Distributed RabbitMQ](https://www.rabbitmq.com/docs/distributed): đối chiếu clustering, Federation và Shovel, giả định mạng và mô hình phân phối.
- [RabbitMQ — Federation Plugin](https://www.rabbitmq.com/docs/federation): upstream parameters, policies, federation links, vận hành theo cluster và TLS.
- [RabbitMQ — Federated Exchanges](https://www.rabbitmq.com/docs/federated-exchanges): sao chép luồng sự kiện, bindings, giới hạn, vòng lặp và `max-hops`.
- [RabbitMQ — Federated Queues](https://www.rabbitmq.com/docs/federated-queues): di chuyển công việc theo demand, local consumer priority, giới hạn `basic.get` và ordering.
- [RabbitMQ — Federation Reference](https://www.rabbitmq.com/docs/federation-reference): `federation-upstream`, `federation-upstream-set`, `ack-mode`, `prefetch-count`, `max-hops` và TLS.
- [RabbitMQ — Shovel Plugin](https://www.rabbitmq.com/docs/shovel): khái niệm message pump, trường hợp sử dụng, AMQP 0-9-1/1.0, cluster failover.
- [RabbitMQ — Configuring Dynamic Shovels](https://www.rabbitmq.com/docs/shovel-dynamic): `set_parameter shovel`, `src-predeclared`, `dest-predeclared`, `ack-mode`, `src-delete-after` và status.
- [RabbitMQ — Configuring Static Shovels](https://www.rabbitmq.com/docs/shovel-static): static shovel trong `advanced.config` và khác biệt so với dynamic.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): khác nhau giữa broker publisher confirm và consumer ack.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): mandatory returns, reconnect và những kết quả publish không chắc chắn.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): priority, apply-to và một effective user policy trên mỗi resource.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): failure recovery, liên kết giữa cluster, retry và giám sát.
- [RabbitMQ Java Client — Channel API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/Channel.html): `basicConsume`, `basicGet`, `basicPublish`, `confirmSelect` và `basicAck`.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html): gửi message, publisher confirms/returns và các lựa chọn Spring.

**Ghi nhớ:** **Federation** liên kết các broker để chia sẻ luồng sự kiện hoặc công việc theo cơ chế cụ thể (**exchange** khác **queue**); **Shovel** là bộ bơm message theo hướng đã định, ít code, có ack/confirm; **ứng dụng bridge** phù hợp khi cần hiểu/biến đổi nghiệp vụ. Bất kể chọn phương án nào, **at-least-once, duplicate, TTL, routing, bảo mật và kế hoạch cutover/rollback** phải được thiết kế và kiểm thử rõ ràng thay vì giả định chuyển thông điệp qua WAN là một thao tác atomic.
