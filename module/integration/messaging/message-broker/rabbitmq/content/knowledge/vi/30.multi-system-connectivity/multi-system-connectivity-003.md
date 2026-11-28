# Exchange federation và queue federation phục vụ nhu cầu nào

## Mục tiêu học tập

Trong module RabbitMQ, ta đã biết producer publish message vào **exchange**, exchange định tuyến qua **binding/routing key** đến queue, và consumer xử lý rồi ACK/NACK. Kiến trúc đó thường đủ trong một cụm (cluster) có mạng nội bộ ổn định. Nhưng khi một doanh nghiệp có nhiều trung tâm dữ liệu, region, môi trường quản trị độc lập hoặc cần di chuyển workload giữa hai cụm RabbitMQ, việc gộp tất cả broker vào **một cluster xuyên WAN** có thể gây độ trễ và nguy cơ network partition không mong muốn.

**RabbitMQ Federation plugin** kết nối các broker/cụm **độc lập** qua AMQP 0-9-1 và chuyển message bất đồng bộ. Federation có hai hình thức với mục tiêu khác nhau:

- **Exchange federation:** chuyển tiếp/copy luồng message từ exchange nguồn đến exchange ở một hoặc nhiều khu vực đích, thường theo nhu cầu binding phía đích; thích hợp phân phối sự kiện (*publish/subscribe*).
- **Queue federation:** di chuyển message giữa các queue cùng logic khi có consumer đang cần công việc ở khu vực khác; thích hợp chia tải/di chuyển backlog của một **work queue** mà không nhân bản một job để xử lý nhiều lần theo chủ đích.

Sau bài học thuộc chương **Kết nối nhiều hệ thống**, bạn có thể:

1. Mô tả chính xác `upstream`, `downstream`, federation link, upstream parameter và federation policy.
2. Chọn **exchange federation** hay **queue federation** dựa trên yêu cầu business: mỗi khu vực cần **bản sao event**, hay nhiều khu vực cùng **chia việc**.
3. Phân biệt federation với RabbitMQ **clustering**, **quorum queues**, **Shovel**, và replication/replay của RabbitMQ Streams.
4. Cấu hình hai loại federation bằng `rabbitmq-plugins`, `rabbitmqctl set_parameter` và `set_policy` trên broker lab.
5. Dùng Java Client/Spring Boot publish và consume đúng exchange/queue, không nhầm configuration broker với configuration ứng dụng.
6. Giải thích reconnect, xác nhận liên broker, duplicate, ordering, TTL, binding propagation, giới hạn tải và rủi ro kết hợp hai loại federation.
7. Xây dựng lab hai cụm, ma trận kiểm thử sự cố và quy trình kiểm tra/rollback federation link.

> **Phạm vi:** AMQP 0-9-1 với RabbitMQ Federation plugin. Các ví dụ dùng cú pháp RabbitMQ 4.x (đối chiếu tài liệu hiện hành); tính năng phụ thuộc phiên bản, plugin và loại queue. Federation **không tự tạo một distributed transaction hay exactly-once delivery**. Spring Boot 3.x/4.0–4.1 dùng `spring-boot-starter-amqp`; từ Spring Boot 4.2 dùng `spring-boot-starter-rabbitmq` cho Spring AMQP 0-9-1.

## 1. Hai yêu cầu nghiệp vụ rất khác nhau

### Trường hợp A — Phân phối cùng một loại sự kiện đến nhiều hệ thống

Order Service tại khu vực **A** phát `order.created.v1`. Billing tại A và Analytics tại B **đều** cần phản ứng với event này, mỗi dịch vụ có queue và trạng thái xử lý riêng.

```mermaid
flowchart LR
    P["Order Service A"] -->|"order.created.v1"| EA{{"orders.events<br/>exchange A"}}
    EA --> QA[("billing.events.q<br/>khu vực A")]
    QA --> CA["Billing A"]
    EA -. "Exchange Federation<br/>copy event phù hợp" .-> EB{{"orders.events<br/>exchange B"}}
    EB --> QB[("analytics.events.q<br/>khu vực B")]
    QB --> CB["Analytics B"]
```

Ở đây **một sự kiện logic** được phép tới **hai queue độc lập**. Mỗi consumer xử lý theo chức năng riêng, và một sự kiện có thể tạo hai delivery hợp lệ ở hai khu vực. Cần **exchange federation**.

### Trường hợp B — Hai khu vực cùng xử lý một danh sách công việc

Workload ảnh/video hoặc xuất báo cáo được đưa vào queue tại khu vực **A**. Khi A không có consumer rảnh nhưng khu vực **B** có worker, ta muốn chuyển **công việc còn chờ** sang B, **không** cố tình chạy cùng job ở A và B.

```mermaid
flowchart LR
    PA["Producer A"] --> Q1[("image.jobs.q<br/>khu vực A")]
    Q1 -->|"Queue Federation<br/>chỉ khi có nhu cầu/việc dư"| Q2[("image.jobs.q<br/>khu vực B")]
    Q2 --> WB["Worker B"]
    Q1 --> WA["Worker A<br/>được ưu tiên khi có mặt"]
```

Queue federation hướng đến một **logical queue** trải trên các broker, trong đó message có thể **chuyển vị trí để đến với consumer**. Tính địa phương (*locality*) là ưu tiên. Cần **queue federation**, không phải exchange federation chỉ để nhân bản job.

### Câu hỏi chọn nhanh

| Bạn muốn gì? | Hướng phù hợp |
| --- | --- |
| Hai site đều cần bản sao `OrderCreated` để xử lý mục đích khác nhau | **Exchange federation** |
| Mỗi job chỉ nên có **một consumer nghiệp vụ** xử lý, có thể ở site khác | **Queue federation** + idempotency |
| Chuyển backlog theo một tuyến định sẵn bất kể có consumer tại đích hay không | **Shovel** hoặc migration tool |
| Một queue có replicated state và leader election trong **cùng cluster** | **Quorum queue**, không phải federation |
| Lưu event log dài ngày, cần offset/replay | **RabbitMQ Streams** hoặc event log chuyên dụng |
| Truyền event giữa cụm độc lập qua WAN, chấp nhận trễ và reconnect | **Federation** |

## 2. Federation không biến hai broker thành một cluster

```text
            Cụm A                        Cụm B
    +-------------------+        +-------------------+
    | node A1, A2, A3   |        | node B1, B2, B3   |
    | vhost A           |        | vhost B           |
    | metadata riêng    |        | metadata riêng    |
    | queues riêng      |        | queues riêng      |
    +-------------------+        +-------------------+
              |                           ^
              +------ AMQP 0-9-1 ----------+
                     federation link
```

Hai cụm có thể ở hai vùng địa lý khác nhau, dùng account/vhost/permissions riêng, số node khác nhau và thậm chí phiên bản RabbitMQ khác nhau nếu các phiên bản tương thích qua AMQP. Federation plugin chịu trách nhiệm **kết nối** và **chuyển message**, không thực hiện các chức năng sau:

- Không gộp thành **một Raft quorum** xuyên hai cụm.
- Không đồng bộ toàn bộ **users, vhosts, ACL, policies, exchanges, queues, binding** như một shared metadata store.
- Không biến queue B thành một follower Raft của queue A.
- Không bảo đảm toàn bộ lịch sử message đã tồn tại từ trước khi bật federation sẽ được replay.
- Không tạo giao dịch nguyên tử giữa database, producer, upstream và downstream.
- Không tự xử lý mọi schema evolution hoặc business idempotency.

**Tại sao phù hợp WAN?** Federation dùng kết nối AMQP **bất đồng bộ**, tự thử kết nối lại khi link đứt và giảm sự phụ thuộc đồng bộ giữa hai cụm. Đổi lại, độ trễ sao chép/di chuyển, backlog ở hai phía và khả năng duplicate phải được quản lý. Nếu site A bị gián đoạn, site B có thể tiếp tục công việc **đã có dữ liệu tại B**, nhưng không được suy rằng mọi message mới ở A chắc chắn đã tới B.

## 3. Upstream, downstream và federation link

Trong một **federation link**:

- **Upstream:** broker hoặc cluster **nguồn** có exchange/queue mà link sẽ nhận message.
- **Downstream:** broker hoặc cluster **đích** chạy federation link tới upstream.
- **Upstream parameter:** cấu hình runtime lưu trên **downstream**, gồm URI kết nối upstream và tùy chọn link.
- **Federation policy:** áp dụng upstream đó cho những exchange hoặc queue khớp regex **trên downstream**.
- **Upstream set:** nhóm nhiều upstream. RabbitMQ có set ngầm định tên `all` chứa các upstream trong vhost.

```mermaid
flowchart LR
    A["Broker A<br/>upstream"] -->|"AMQP federation link"| B["Broker B<br/>downstream"]
    C["set_parameter federation-upstream<br/>trên B"] -.-> B
    D["set_policy ...<br/>trên B"] -.-> B
    E["Ứng dụng publish/consume tại B"] --> B
```

**Điểm dễ sai:** muốn B nhận message từ A thì **khai báo federation upstream và policy trên B**, không phải đặt policy tùy ý trên A rồi mong A tự đẩy. Link ở B chủ động mở kết nối AMQP đến A. Trong ví dụ cơ bản, upstream exchange/queue trên A **không cần** tự là federated resource.

### Ba thành phần cấu hình

| Thành phần | Nằm ở đâu? | Ví dụ | Chức năng |
| --- | --- | --- | --- |
| `federation-upstream` | Downstream B, theo vhost | `source-A` | URI/credential, reconnect, ACK mode |
| `federation-upstream-set` | Downstream B, theo vhost | `region-sources` | Gom các upstream trong một tập |
| Regular policy | Downstream B, theo vhost | `orders-exchange-link` | Gắn upstream với exchange/queue cụ thể |

Một resource thường chỉ có **một regular policy hiệu lực** khi nhiều policy match: policy priority cao nhất thắng. Do đó khi cần giữ TTL/DLX/queue limits và federation trong **cùng queue policy**, phải quản lý việc **gộp các definition keys** phù hợp, không kỳ vọng hai regular policy tự cộng dồn.

### Luồng cấu hình tối thiểu

```text
1. Enable federation plugin trên downstream cluster.
2. Provision exchange/queue/binding ở từng broker theo contract.
3. Trên downstream: set_parameter federation-upstream <name> <URI>.
4. Trên downstream: set_policy <pattern> <federation-upstream>.
5. Quan sát rabbitmqctl federation_status.
6. Publish/consume qua application rồi kiểm tra dữ liệu thật.
```

## 4. Exchange federation: sao chép luồng sự kiện theo routing

Một **federated exchange** trên B đăng ký với exchange trên A, nhận những message phù hợp rồi đưa chúng vào **exchange B** như thể chúng được publish cục bộ. Mỗi queue trên B áp dụng binding của chính nó.

### Cơ chế hoạt động

1. Ở B có exchange `fed.orders.events` và queue `analytics.orders.q` bind key `order.created.v1`.
2. B có policy federation cho exchange đó, tham chiếu upstream A.
3. Federation link tạo một **internal upstream queue ở A**, với bindings được suy ra/tổng hợp từ phía B.
4. Khi producer publish `order.created.v1` vào exchange A, bản sao phù hợp có thể đi vào internal queue.
5. Link consume từ internal queue A, publish lại tới exchange B và downstream queue nhận.
6. Với ACK mode thích hợp, link ACK message tại A sau khi nhận publisher confirm ở B.

```mermaid
sequenceDiagram
    autonumber
    participant P as Publisher A
    participant EA as Exchange A
    participant UQ as Internal upstream queue A
    participant F as Federation link B
    participant EB as Exchange B
    participant QB as Analytics queue B
    P->>EA: order.created.v1
    Note over EB,QB: Binding tại B: order.created.v1
    EB-->>F: Nhu cầu binding được đồng bộ bất đồng bộ
    F-->>UQ: Tạo/bổ sung binding upstream
    EA->>UQ: Match và lưu message cho link
    UQ->>F: Deliver
    F->>EB: Republish order.created.v1
    EB->>QB: Route theo binding tại B
    EB-->>F: Downstream confirm theo cấu hình
    F-->>UQ: ACK upstream theo ack-mode
```

### Exchange federation phục vụ nhu cầu nào?

**Một-to-nhiều khu vực:** event từ Order Service ở A cần tới Analytics B, Audit C, Customer Notification D. Mỗi destination có queue, retention, retry và consumer của mình. Một sự kiện có thể được xử lý **độc lập tại nhiều site** theo mục tiêu nghiệp vụ.

**Selective routing:** exchange federation truyền những message có liên quan đến binding downstream (được đồng bộ bất đồng bộ). Nó không nhất thiết copy mọi event của upstream khi B không có consumer/queue quan tâm.

**Warm standby:** có thể duy trì luồng một số sự kiện quan trọng tại site dự phòng. Tuy nhiên cần thiết kế **schema/data state synchronization** và retention phù hợp; federation **không tự nhân bản database** hoặc tạo RPO bằng 0.

### Các giới hạn cần biết

- **Không phải queue mirroring:** queue upstream và queue downstream vẫn độc lập. Event được **copy** tới downstream exchange; message ở queue A (nếu đã route vào đó) vẫn thuộc workflow A.
- **Binding propagation là eventual:** khi bạn vừa thêm binding ở B và publish ngay ở A, chưa có bảo đảm binding đã tới internal queue ở A. Cần chờ link/policy/binding ổn định trước khi kết luận một event sẽ được chuyển.
- **Không replay lịch sử mặc định:** một message đã được publish trước khi internal upstream queue/binding được tạo không tự hiện ra ở B.
- **Exchange types:** nên dùng cùng loại exchange ở upstream/downstream; khác loại có thể cho kết quả định tuyến khó dự đoán.
- **Default exchange** (tên rỗng) và exchange được khai báo `internal=true` không phải đối tượng exchange federation hợp lệ.
- **Multi-hop/loop:** `max-hops` mặc định là `1`; tăng giá trị hoặc thêm nhiều đường có thể tạo các bản copy trùng ở downstream, dù federation có cơ chế hạn chế loop.
- **Internal upstream queue:** mặc định cấu hình queue type là `classic`, có thể dùng `queue-type=quorum` nếu phiên bản hỗ trợ. Xóa/tái tạo resource của link hoặc thay type thiếu kế hoạch có nguy cơ bỏ backlog.

## 5. Queue federation: di chuyển công việc theo consumer

**Federated queues** là những queue ở các broker/cụm độc lập được liên kết thành **một logical work queue**. Khác với exchange federation, mục đích không phải copy toàn bộ luồng event đến từng site; mục đích là **đưa một công việc còn chờ đến site có sức tiêu thụ**.

### Cơ chế hoạt động

Giả sử A có queue `fed.image.jobs.q` chứa E1/E2/E3. B có queue cùng tên và một worker đang consume. A không có consumer đang hoạt động.

```mermaid
sequenceDiagram
    autonumber
    participant PA as Producer A
    participant QA as Queue A
    participant F as Federation link B
    participant QB as Queue B
    participant WB as Worker B
    PA->>QA: Publish job E1,E2,E3
    WB->>QB: basic.consume (chờ việc)
    QB-->>F: Local consumer cần message
    F->>QA: Consumer ưu tiên thấp, xin spare messages
    QA->>F: Delivery của một job còn chờ
    F->>QB: Republish job vào queue B
    QB->>WB: Deliver
    WB-->>QB: ACK sau xử lý
    F-->>QA: ACK upstream theo ack-mode
```

Federated queue chỉ kéo message khi **phía downstream có consumer cần message**, queue local đã hết message, và upstream có **spare messages** chưa được consumer địa phương lấy. Federation sử dụng **consumer priorities** để ưu tiên xử lý ngay ở site gốc. Trong cách diễn giải phổ thông, nếu upstream có consumer địa phương đang xử lý công việc, việc chuyển đi có thể không diễn ra hoặc giảm mạnh.

### Queue federation phục vụ nhu cầu nào?

**Load sharing giữa site:** một hệ thống tạo job ở nhiều region, mỗi region có worker; khi region A thiếu worker, job dư có thể chuyển sang B.

**Blue–green migration:** tạo queue tương ứng trên cluster xanh, dùng federation để chuyển công việc còn chờ theo nhu cầu worker mới, rồi thay đổi luồng traffic từng giai đoạn. Đây không phải công cụ copy database hoặc bảo đảm RPO=0 khi hạ cluster cũ.

**Dịch vụ có tính địa phương:** ưu tiên worker xử lý gần nơi job xuất hiện để giảm WAN traffic; chỉ dùng liên vùng khi cần.

### Giới hạn quan trọng

1. Queue federation **không propagate bindings** từ B sang A. Producer tại A vẫn phải có exchange/binding dẫn vào queue A; queue B phải có topology hợp lệ cho publish local.
2. `basic.get` polling ở B **không kích hoạt lấy message từ upstream** nếu queue B rỗng. Cần consumer đăng ký bằng `basic.consume` hoặc `@RabbitListener`.
3. Message có thể bị **reorder** khi đi qua các tuyến khác nhau; không hứa global FIFO giữa các site.
4. Queue arguments áp dụng **riêng trên từng queue**. `x-max-length`, DLX và TTL ở B không tự sửa cấu hình A.
5. Khi message chuyển từ queue A sang queue B, **TTL per-queue/per-message có thể được tính lại/reset** theo cơ chế federation. Không dùng TTL gốc làm đồng hồ nghiệp vụ tuyệt đối xuyên site.
6. Queue federation **không xử lý loop như exchange federation**; trong cấu hình nhiều chiều phức tạp, một message có thể di chuyển qua các queue nhiều lần.
7. Thiết kế nhiều hop A↔B↔C **không tự kéo** message từ A đến C chỉ vì C có consumer; B cũng phải có điều kiện nhu cầu để lấy message từ A.
8. Nếu consumer ở A và B cùng có năng lực, federation **không phải bộ scheduler phân phối công bằng 50/50**. Ưu tiên local và tình trạng upstream spare messages chi phối.

**Cần nói rõ:** queue federation không sao chép một job cố định đến mọi site như exchange federation. Nhưng **message vật lý vẫn có thể xuất hiện trùng do retry/mất confirm**, vì vậy worker phải idempotent theo `jobId`.

## 6. Bảng so sánh exchange federation và queue federation

| Tiêu chí | Exchange federation | Queue federation |
| --- | --- | --- |
| Đơn vị liên kết | Exchange A → exchange B | Queue A → queue B |
| Ý nghĩa nghiệp vụ | **Copy luồng sự kiện** để nhiều hệ thống nhận | **Move công việc** đến nơi có consumer rảnh |
| Mô hình xử lý | Pub/sub, các destination xử lý độc lập | Work queue / competing workers theo nhu cầu |
| Khi nào message được chuyển? | Theo routing/bindings downstream và link hoạt động | Khi downstream có consumer cần việc và upstream có spare messages |
| Nhu cầu bindings | Có **propagate bindings** bất đồng bộ về upstream | **Không propagate bindings** |
| Bản sao dữ liệu giữa các site | Có thể có message ở queue của nhiều site | Không chủ đích nhân bản để hai worker chạy cùng job |
| Upstream/downstream | Hướng luồng source → destination rõ | Có thể định nghĩa link hai chiều; logical peers |
| Reordering | Có thể do nhiều link/route/retry | Đặc biệt có thể khi job đi các tuyến khác nhau |
| Mất mạng | Link reconnect và có backlog theo cấu hình | Consumer B chờ hoặc dùng job local, không lấy thêm từ A |
| Multi-hop/loop | Có `max-hops`; vẫn có thể duplicate theo nhiều đường | Không có giới hạn hop tương đương để chống vòng đi lại |
| Use case điển hình | Events A cần Analytics/Audit ở B/C | Jobs dư ở A cần workers B |
| Có thay thế quorum replication? | **Không** | **Không** |

### Quy tắc nhớ nhanh

> **Exchange federation:** “Nhiều nơi cần nhận **một sự kiện**.”
>
> **Queue federation:** “Một công việc cần tìm **một nơi xử lý**.”

Hai quy tắc trên là hướng thiết kế nghiệp vụ, **không phải cam kết exactly-once** của giao thức.

## 7. So sánh thêm với clustering, quorum queue và Shovel

| Công nghệ | Tầng liên kết | Mô hình dữ liệu | Khi nào dùng? |
| --- | --- | --- | --- |
| RabbitMQ **clustering** | Nhiều node thành **một cluster** | Metadata chung, inter-node communication, queue leaders | Site có mạng đáng tin, RTT thấp |
| **Quorum queue** | Replicas trong một cluster | Raft majority, dữ liệu queue được replicate | Cần data safety của queue khi node hỏng |
| **Exchange federation** | Hai broker/cụm độc lập | Copy luồng exchange theo bindings | Phân phối sự kiện liên vùng |
| **Queue federation** | Hai broker/cụm độc lập | Di chuyển job giữa queue khi có consumer cần | Chia tải workers liên vùng |
| **Shovel** | Hai endpoints AMQP, cấu hình tường minh | Consume từ queue nguồn rồi publish sang exchange đích | Chuyển message có kiểm soát, backfill/migration, pipeline đơn hướng |
| **RabbitMQ Streams** | Log append/offset và retention | Replay theo offset, cơ chế stream riêng | Event log có lịch sử và replay dài hạn |

**Federation ≠ replication Raft.** Nếu cluster B cần chịu lỗi node trong chính B, hãy cấu hình quorum queue/replica placement cho queue B; federation chỉ xử lý truyền giữa A và B.

**Queue federation ≠ Shovel:** shovel di chuyển message theo pipeline đã cấu hình **không phụ thuộc nhu cầu consumer downstream**. Queue federation cân nhắc consumer locality và spare capacity, nên phù hợp hơn khi bạn muốn phân phối workload giữa nhiều site chứ không muốn drain toàn bộ queue A sang B bất kể nhu cầu.

## 8. Chuẩn bị hai broker lab và bật plugin

Lab này có **hai RabbitMQ broker độc lập**, gọi là:

```text
RabbitMQ A: rabbit-a  (upstream)
RabbitMQ B: rabbit-b  (downstream)
AMQP:      port 5672 nội bộ Docker network
Vhost:     / (chỉ lab)

Exchange lab: fed.orders.events
Queue tại B: analytics.orders.q
Queue federation lab (cả A/B): fed.image.jobs.q
```

Nếu chạy container Docker cùng network, tên `rabbit-a`/`rabbit-b` có thể phân giải qua Docker DNS. Nếu dùng Testcontainers, container ports trên host được map **động**: Java test phải dùng `getHost()`/`getAmqpPort()`, còn federation URI nội bộ có thể dùng DNS alias của Docker network. **Không hardcode host-mapped port vào kết nối container→container** nếu bạn đang sử dụng Docker network.

### Bật plugin ở downstream

Trên RabbitMQ **B** (hoặc từng node của cluster B):

```bash
rabbitmq-plugins enable rabbitmq_federation
rabbitmq-plugins enable rabbitmq_federation_management
```

`rabbitmq_federation_management` chỉ cần nếu muốn dùng trang quản trị federation trong Management UI. Trong một cluster có nhiều node, plugin federation phải được bật phù hợp trên tất cả node. **Upstream A không cần federation policy** nếu A chỉ cung cấp exchange/queue nguồn cho link của B.

### Chuẩn bị tài khoản và tài nguyên

- Tạo user federation **riêng cho link**, quyền AMQP tối thiểu trên exchange/queue mà link dùng.
- Tạo exchange, queue và bindings theo contract trên từng broker; không dùng tài khoản quản trị làm runtime credential.
- Trong production dùng **AMQPS/TLS**, xác minh certificate/hostname, giới hạn network source và quay vòng secret.
- Vhost/queue/exchange của A và B có thể khác nhau, nhưng phải cấu hình **mapping chính xác**; không mong federation tự đồng bộ mọi resource.
- Nếu đưa URI có mật khẩu vào runtime parameter, account quản trị có quyền xem parameter có thể thấy URI chứa secret. Không dán secret thật vào ví dụ, shell history, screenshot hoặc CI logs.

**Ví dụ command sau sử dụng giá trị thay thế cho môi trường lab.** Trước khi chạy, thay `LAB_ONLY_PASSWORD` bằng credential lab do secret store cấp; không copy nguyên chuỗi vào production.

## 9. Cấu hình exchange federation từng bước

### 9.1. Topology nguồn và đích

Trên **A**, provision exchange `fed.orders.events` kiểu `topic` (durable). Nếu Billing ở A cần event, bind thêm queue riêng của Billing tại A.

Trên **B**, tạo **exchange cùng tên** `fed.orders.events` kiểu `topic` và queue `analytics.orders.q`, binding key `order.created.v1`.

```text
  A: fed.orders.events(topic)
           |
           | upstream -> internal federation queue
           v
  B: fed.orders.events(topic) -> analytics.orders.q
                              binding: order.created.v1
```

### 9.2. Tạo upstream parameter trên **B**

```bash
# Chạy trong RabbitMQ B, vhost /.
# Credential LAB_ONLY_PASSWORD chỉ dành cho môi trường thử nghiệm.
rabbitmqctl set_parameter -p / federation-upstream source-A \
  '{"uri":"amqp://fed_link_lab:LAB_ONLY_PASSWORD@rabbit-a:5672/%2F","ack-mode":"on-confirm","reconnect-delay":3}'
```

`uri` chỉ đến **A**. `ack-mode=on-confirm` khiến link ACK message ở upstream sau khi nhận publisher confirm ở downstream; đây là chế độ mặc định và là lựa chọn thận trọng cho nhiều use case. `reconnect-delay` có đơn vị **giây**.

### 9.3. Áp policy cho **exchange** phía B

```bash
rabbitmqctl set_policy -p / fed-orders-exchange \
  '^fed\.orders\.events$' \
  '{"federation-upstream":"source-A"}' \
  --apply-to exchanges --priority 10

# Kiểm tra đã gắn policy và link hoạt động.
rabbitmqctl list_policies -p /
rabbitmqctl list_exchanges -p / name type policy
rabbitmqctl federation_status
```

**Không dùng `--apply-to queues`** cho exchange federation. Nếu pattern không khớp exchange B hoặc exchange chưa được tạo, **link tương ứng không xuất hiện**. Nếu chính sách khác match exchange B với priority cao hơn, federation policy có thể không là policy hiệu lực.

### 9.4. Tạo binding trên B rồi mới publish

Vì upstream link sẽ nhận nhu cầu routing từ bindings B **bất đồng bộ**, phải chờ binding `order.created.v1` được đồng bộ trước khi bắt đầu gửi event test. Gửi message ngay sau khi declare binding có thể tạo một race; không dùng kết quả của một message đầu tiên để suy ra toàn bộ link lỗi.

Test đề nghị:

1. Tạo/upsert exchange A, exchange B, queue B và binding B.
2. Đợi `federation_status` báo link running và các chỉ báo routing/binding ổn định.
3. Publish `OrderCreated(eventId=E1)` vào **exchange A** với routing `order.created.v1`.
4. Kiểm tra **queue B** nhận E1 và consumer B xử lý.
5. Publish `order.cancelled.v1` khi B **chỉ** có binding cho `order.created.v1`; không giả định B cần nhận event bị loại khỏi nhu cầu routing.
6. Tạo thêm binding `order.cancelled.v1` ở B, chờ propagation, publish E2 và xác minh được chuyển.

**Không mặc định replay:** E0 phát trước khi link/binding upstream sẵn sàng có thể không tới B. Nếu business cần backfill, phải có event store/outbox, stream retention hoặc pipeline replay riêng.

## 10. Cấu hình queue federation từng bước

Lab thứ hai **độc lập** với lab exchange federation. Chỉ liên kết hai queue `fed.image.jobs.q`, không áp exchange federation lên luồng job này để tránh nhân bản.

### 10.1. Tạo queue ở cả A và B

```text
A:
    queue fed.image.jobs.q
    publisher -> default exchange "" + routing key fed.image.jobs.q
    CHƯA chạy consumer A

B:
    queue fed.image.jobs.q
    chạy consumer B bằng basic.consume hoặc @RabbitListener
```

Queue federation sẽ **không tự propagate binding** từ B về A. Ví dụ sử dụng **default exchange cục bộ** với routing key là tên queue, nên mỗi broker phải có queue cùng tên để publish local.

### 10.2. Tạo upstream parameter và policy trên **B**

```bash
# Chạy tại broker B.
rabbitmqctl set_parameter -p / federation-upstream jobs-from-A \
  '{"uri":"amqp://fed_link_lab:LAB_ONLY_PASSWORD@rabbit-a:5672/%2F","queue":"fed.image.jobs.q","ack-mode":"on-confirm","reconnect-delay":3}'

rabbitmqctl set_policy -p / fed-jobs-queue \
  '^fed\.image\.jobs\.q$' \
  '{"federation-upstream":"jobs-from-A"}' \
  --apply-to queues --priority 10

rabbitmqctl list_policies -p /
rabbitmqctl list_queues -p / name consumers messages_ready policy
rabbitmqctl federation_status
```

Lệnh `--apply-to queues` làm **queue B** trở thành federated queue. Đích cần một consumer **đăng ký lâu dài** để kéo việc qua federation. Không dùng `basic.get` polling trên queue B đang trống rồi kết luận link không hoạt động: RabbitMQ **không kích hoạt remote pull từ queue federation** chỉ vì một lời gọi `basic.get`.

### 10.3. Thử consumer locality

**Case A — không có local consumer ở A:** publish E1/E2/E3 vào queue A, chạy consumer B. Sau khi link sẵn sàng và B cần việc, message có thể được chuyển A → B để worker B xử lý.

**Case B — có consumer đang xử lý ở A:** bật consumer A trước khi publish E4/E5. Queue federation ưu tiên consumer địa phương ở A, nên không kỳ vọng message được chia đều theo tỷ lệ 50/50 cho B. Kết quả còn tùy backlog/spare capacity và thời điểm liên kết.

**Case C — B dùng `basic.get`:** dừng consumer B, publish E6 chỉ ở A rồi gọi `basic.get` lên queue B. Kỳ vọng không tự sinh một remote fetch chỉ vì polling; điều đó là giới hạn cố ý của queue federation.

**Case D — đổi chiều:** muốn A cũng có thể kéo việc từ B, phải cấu hình upstream/policy phù hợp **trên A** trỏ ngược tới B, sau đó kiểm thử loop/ordering/TTL/idempotency. Link một chiều B ← A không tự biến thành hai chiều.

## 11. Java Client: producer và consumer trong bài lab

### 11.1. Publisher gửi vào exchange A

```java
package com.example.federation;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;

public final class OrderEventPublisher {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("rabbit-a");  // DNS của môi trường lab
        factory.setPort(5672);
        factory.setVirtualHost("/");
        factory.setUsername("orders_pub");
        factory.setPassword(System.getenv("RABBITMQ_A_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            String eventId = "E1001";
            String payload =
                    "{\"eventId\":\"" + eventId + "\","
                    + "\"eventType\":\"order.created.v1\","
                    + "\"orderId\":\"DH-1001\"}";

            channel.confirmSelect();
            channel.basicPublish(
                    "fed.orders.events",
                    "order.created.v1",
                    true,
                    new AMQP.BasicProperties.Builder()
                            .messageId(eventId)
                            .contentType("application/json")
                            .deliveryMode(2)
                            .build(),
                    payload.getBytes(StandardCharsets.UTF_8));
            channel.waitForConfirmsOrDie(10_000);
        }
    }
}
```

**Quan trọng:** ACK của publisher **ở A** xác nhận broker A xử lý publish theo publisher-confirm semantics. Nó **không** đồng nghĩa event đã được chuyển tới exchange B hoặc consumer B đã xử lý. Với message bắt buộc đến B, cần theo dõi downstream delivery/processing và đối soát bằng `eventId`.

Ví dụ đặt `contentType=application/json`, `messageId=eventId` và `deliveryMode=2` (persistent). Consumer vẫn phải kiểm tra JSON schema và eventId; các thuộc tính này không tự bảo đảm downstream delivery hoặc nghiệp vụ exactly-once.

### 11.2. Consumer nhận tại queue B

```java
package com.example.federation;

import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;

public final class AnalyticsConsumer {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("rabbit-b");
        factory.setUsername("analytics_consumer");
        factory.setPassword(System.getenv("RABBITMQ_B_PASSWORD"));

        Connection connection = factory.newConnection();
        Channel channel = connection.createChannel();
        channel.basicQos(10);

        DeliverCallback onDelivery = (consumerTag, delivery) -> {
            long tag = delivery.getEnvelope().getDeliveryTag();
            String event = new String(
                    delivery.getBody(), StandardCharsets.UTF_8);
            try {
                // Lưu eventId và side effect trong cùng DB transaction
                // để không xử lý lặp sau reconnect/federation retry.
                System.out.println("Received from B: " + event);
                channel.basicAck(tag, false);
            }
            catch (Exception failure) {
                channel.basicNack(tag, false, false);
            }
        };

        channel.basicConsume(
                "analytics.orders.q", false, onDelivery,
                consumerTag -> {});
        new CountDownLatch(1).await();
        // Ứng dụng thật cần shutdown hook / đóng channel, connection.
    }
}
```

Đây là **consumer minh họa**, không phải template triển khai production: code thực tế cần parser JSON/schema validation, inbox/idempotency, retry/DLX, log không lộ dữ liệu và graceful shutdown. Lệnh `basicAck` chỉ được gửi **sau khi nghiệp vụ đã commit**, còn `basicNack(requeue=false)` yêu cầu queue có DLX nếu muốn giữ message lỗi.

Nếu áp dụng cho **queue federation**, chỉ cần consumer đăng ký `basicConsume("fed.image.jobs.q", ...)` tại B. Nó khác với `basicGet` ở điểm broker biết **có consumer đang chờ** và queue federation có thể yêu cầu upstream chuyển việc.

## 12. Spring Boot / Spring AMQP: cấu hình ứng dụng đúng vai trò

**Federation là cấu hình broker**, không phải feature mà một annotation `@RabbitListener` tự bật. Ứng dụng Java/Spring chỉ publish vào exchange hoặc consume từ queue **tại broker mà nó kết nối**; federation link riêng làm nhiệm vụ truyền giữa brokers.

### Dependency

```xml
<!-- Spring Boot 3.x / 4.0 - 4.1 -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

```xml
<!-- Spring Boot 4.2+: RabbitMQ AMQP 0-9-1 -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-rabbitmq</artifactId>
</dependency>
```

Trong mỗi project chỉ chọn starter đúng theo nhánh Spring Boot đang dùng; để Spring Boot BOM quản lý phiên bản Spring AMQP/Java Client.

### Cấu hình Analytics consumer tại B

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:rabbit-b}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME:analytics_consumer}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: /
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
```

Với `acknowledge-mode: auto`, Spring container ACK **sau khi listener chạy thành công**; không nhầm với broker `autoAck=true` của Java Client. Nếu listener lỗi, policy retry/requeue/DLX cần được đặt rõ, tránh poison loop.

### Topology B thuộc quyền của downstream service

```java
package com.example.analytics;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class AnalyticsTopology {
    @Bean
    TopicExchange federatedOrdersExchange() {
        return new TopicExchange("fed.orders.events", true, false);
    }

    @Bean
    Queue analyticsQueue() {
        return QueueBuilder.durable("analytics.orders.q").build();
    }

    @Bean
    Binding analyticsBinding(
            Queue analyticsQueue,
            TopicExchange federatedOrdersExchange) {
        return BindingBuilder.bind(analyticsQueue)
                .to(federatedOrdersExchange)
                .with("order.created.v1");
    }
}
```

Spring `RabbitAdmin` có thể tự declare exchange/queue/binding khi service có quyền. Nếu platform/IaC quản lý exchange tập trung, cần tách shared exchange provisioning khỏi runtime hoặc cấp quyền đúng, tránh `ACCESS_REFUSED` lúc khởi động.

### Listener B

```java
package com.example.analytics;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class AnalyticsOrderListener {
    private final AnalyticsOrderService service;

    public AnalyticsOrderListener(AnalyticsOrderService service) {
        this.service = service;
    }

    @RabbitListener(queues = "analytics.orders.q")
    public void onOrderCreated(String payload) {
        // Parse/validate JSON và ghi idempotency theo eventId.
        // Không ACK trước khi DB transaction thành công.
        service.handleOnce(payload);
    }
}
```

`AnalyticsOrderService` là bean nghiệp vụ cần triển khai. Vì exchange federation copy một event từ A sang nhiều site, **cùng `eventId` có thể xuất hiện ở nhiều queue hợp lệ**, và trong **một queue** còn có thể bị redeliver khi retry. Dùng inbox theo từng consumer/domain để tránh side effect trùng tại chính consumer đó.

### Spring Boot worker B cho queue federation

Với queue federation, listener đăng ký trực tiếp vào **queue ở B**:

```java
@RabbitListener(queues = "fed.image.jobs.q")
public void handleImageJob(String json) {
    imageJobService.processOnce(json);
}
```

Không cần khai báo exchange federation để câu lệnh trên hoạt động. Phải provision queue B và **queue A** (cùng tên hoặc cấu hình `queue` upstream), áp policy queue federation ở B và bảo đảm link đã hoạt động. Queue federation chỉ giúp B nhận job khi có nhu cầu, không thay xử lý idempotent.

## 13. Độ tin cậy của federation link: ACK mode, reconnect, duplicate

Federation link cũng là một **AMQP client**: nó consume tại upstream rồi publish tới downstream. Mọi failure mode của consumer/producer đều có thể xuất hiện tại link.

| `ack-mode` | Thời điểm ACK tại upstream | Đánh đổi |
| --- | --- | --- |
| `on-confirm` (**mặc định**) | Chỉ ACK upstream **sau khi** downstream broker confirm publish | An toàn hơn khi link/network lỗi; chậm hơn, vẫn có thể duplicate nếu confirm bị mất |
| `on-publish` | ACK upstream sau khi đã gửi publish tới downstream, không chờ confirm | Nhanh hơn nhưng có thể mất message khi broker/connection lỗi |
| `no-ack` | Không dùng consumer acknowledgement upstream | Nhanh nhất nhưng có nguy cơ mất message cao hơn |

### Vì sao on-confirm vẫn có duplicate?

```mermaid
sequenceDiagram
    autonumber
    participant A as Upstream queue A
    participant F as Federation link
    participant B as Downstream broker B
    A->>F: Deliver E42
    F->>B: Publish E42
    B-->>F: Publisher confirm ACK
    F--xA: ACK upstream bị mất do lỗi mạng
    Note over A: E42 có thể được redeliver
    A->>F: Deliver E42 lần nữa
    F->>B: Republish E42
    Note over B: Có thể có hai delivery vật lý
```

Do đó, `on-confirm` là lựa chọn hợp lý để giảm nguy cơ mất message trong lỗi liên broker nhưng **không phải exactly-once**. Các consumer và quá trình replay phải có **eventId/jobId** ổn định và idempotent.

### Reconnect và backlog

- `reconnect-delay` điều khiển khoảng đợi giữa lần thử kết nối lại (giây), không phải một cam kết SLA của federation.
- `prefetch-count` giới hạn số delivery chưa ACK trong link (mặc định theo Federation Reference là `1000`); quá cao có thể làm tăng memory và số message in-flight.
- Với **exchange federation**, message đang đợi ở **internal upstream queue** có thể tồn tại khi link mất mạng theo queue type/TTL/expiry và resource lifecycle đã cấu hình.
- Thay loại **internal upstream queue** từ classic sang quorum, thay `resource-cleanup-mode` hoặc xóa policy/link có thể ảnh hưởng tới backlog; đừng làm trong một đợt lỗi mạng khi chưa có kế hoạch.
- Với **queue federation**, backlog ban đầu tồn tại trong queue A; B không thể lấy thêm khi đường kết nối A↔B lỗi. Consumer B vẫn có thể xử lý công việc đã chuyển tới B trước đó.

**Publisher A đã confirm chưa chắc B đã nhận**, vì các xác nhận ở từng hop là riêng biệt. Nếu nghiệp vụ đòi B bắt buộc nhận event cuối cùng, cần một **nguồn sự kiện bền vững** ở application (outbox/event log), phép đối soát theo event ID và runbook backfill.

## 14. Routing, ordering, TTL và giới hạn của federation

### 14.1. Exchange federation không copy mọi event “vô điều kiện”

Nếu exchange B chỉ bind `order.created.v1`, link có thể tối ưu để upstream chỉ lưu/chuyển những event theo nhu cầu này. Việc cập nhật binding là **eventually propagated**: không có cam kết mọi event được gửi ngay lúc policy vừa bật sẽ tới B.

Nếu business cần bản sao **toàn bộ** sự kiện, hãy khai báo rõ binding phù hợp (ví dụ `#` cho topic exchange), chấp nhận chi phí băng thông, storage, ACL và kiểm thử dữ liệu nhạy cảm. Không mặc định chọn `#` chỉ để “dễ cấu hình” khi B chỉ cần một loại event.

### 14.2. Queue federation có thể thay đổi thứ tự

Hai job E1 và E2 được publish liên tiếp ở A nhưng có thể đi qua đường khác nhau: E1 xử lý local A, E2 chuyển sang B. Không có thứ tự hoàn tất **toàn cục** giữa A/B. Nếu một business key yêu cầu tuần tự, hãy:

- Gắn `aggregateId` và `eventVersion` để consumer phát hiện thứ tự.
- Phân vùng xử lý theo key hoặc buộc một nơi xử lý cho cùng aggregate.
- Có logic kiểm tra/đệm/out-of-order khi cần, thay vì hy vọng federation bảo đảm FIFO cross-site.

### 14.3. TTL và các policy được áp theo từng queue

Queue A và queue B có thể có TTL, DLX, max-length và overflow khác nhau. Khi message **chuyển qua queue federation**, TTL per-message/per-queue có thể bị **reset**. Để enforce deadline nghiệp vụ xuyên site, chứa `expiresAtEpochMs` hoặc timestamp sự kiện được ký/validate trong payload và kiểm tra trong consumer, thay vì chỉ dùng queue TTL.

### 14.4. Không tùy tiện kết hợp hai loại federation trên cùng luồng

Giả sử exchange federation **copy** event từ A sang B, **đồng thời** queue federation **move** message giữa các queue nhận event. Một event có thể được copy tại hai site trước, rồi một bản lại được queue federation chuyển tiếp, dẫn tới **hai bản trên cùng site** ngoài mong muốn.

Không chọn cùng lúc cả hai chỉ để “tăng độ tin cậy”. Phân biệt domain event cần fanout với work queue cần load sharing; nếu thật sự phối hợp, vẽ đầy đủ đồ thị, đo duplicates, áp routing/queue names độc lập và có idempotency.

### 14.5. Multi-hop và topology vòng

Exchange federation giới hạn số hop thông qua `max-hops`, mặc định `1`, nhưng nhiều đường đến cùng downstream vẫn có thể tạo duplicate. Queue federation không có cơ chế loop/hop limit tương tự và không tự mang message qua nhiều hop nếu node trung gian không có consumer demand.

Thay vì federation graph nhiều tầng khó kiểm soát, ưu tiên topology **đơn giản**, mỗi link có owner, mục đích, data classification, giới hạn tải và runbook riêng.

## 15. An toàn thông tin khi liên kết nhiều hệ thống

Federation nối các **miền tin cậy** khác nhau. Một user federation có thể đọc message ở upstream và publish vào downstream, vì vậy quyền của nó cần được review như một service account có khả năng di chuyển dữ liệu.

### Kiểm soát tối thiểu

1. Mỗi upstream link có **credential riêng**, vhost và scope tài nguyên cụ thể, không dùng administrator/guest trong production.
2. Dùng `amqps://` và certificate verification phù hợp, kiểm tra hostname và TLS version/cipher được tổ chức chấp thuận.
3. Hạn chế `configure/write/read` cần thiết để federation tạo internal resources và consume/publish theo thiết kế. Kiểm tra broker logs nếu `ACCESS_REFUSED`.
4. Chỉ federation những exchange/queue có dữ liệu được phép đi tới site B; data residency/PII có thể cấm replicate một số event.
5. Không đặt full credential trong shell history, IaC plaintext, URLs hiển thị ở dashboards hoặc ticket.
6. Lưu runtime parameters và policies bằng IaC/secrets pipeline có quyền hạn phù hợp.
7. `trust-user-id` mặc định false giúp không tin user ID được upstream cung cấp; chỉ bật khi đã xác minh đầy đủ miền tin cậy của upstream và các nguồn của nó.
8. Validate schema, size, event type, message ID ở consumer. Federation không tự kiểm tra body để bảo vệ ứng dụng khỏi dữ liệu không tin cậy.

**Không cấp quyền topic `#`/`.*` quá rộng** chỉ vì link cần nhiều routing keys. Thiết kế allowlist theo danh sách event được phép truyền liên vùng, và bảo vệ queue downstream khỏi các bindings vô ý làm rò dữ liệu.

## 16. Theo dõi tình trạng link và chẩn đoán

### CLI phía downstream

```bash
# Plugin phải đang bật và user CLI có quyền truy vấn.
rabbitmqctl federation_status
rabbitmqctl list_parameters -p /
rabbitmqctl list_policies -p /

# Exchange federation:
rabbitmqctl list_exchanges -p / name type policy

# Queue federation:
rabbitmqctl list_queues -p / name consumers messages_ready policy
```

Trong Management UI có plugin federation management, xem **Admin → Federation Status → Running Links** và **Federation Upstreams**. Khi link không chạy, kiểm tra: upstream URI, DNS/port, TLS, vhost, quyền user, source exchange/queue có tồn tại không, policy có thực sự match resource downstream không và plugin trên node có bật không.

### Những metric nên quan sát

| Metric/tín hiệu | Câu hỏi cần trả lời |
| --- | --- |
| Link status / reconnect count | Đường AMQP liên cluster có kết nối ổn định không? |
| Throughput và link latency | Lượng message truyền qua mỗi link và độ trễ bao nhiêu? |
| Internal upstream queue depth (exchange federation) | Backlog phía nguồn đang tích lũy khi WAN lỗi không? |
| Queue ready/unacked ở A/B | Công việc nằm ở đâu, có consumer nào đang xử lý không? |
| Binding/routing changes | Downstream vừa thêm binding đã được propagate chưa? |
| Publisher confirm/NACK/return | Broker có ghi nhận publish và route hợp lệ không? |
| DLQ, expired, rejected messages | Có mất message do TTL, overflow, missing routing không? |
| Duplicate eventId/jobId | Retry/federation transfer có làm phát sinh xử lý lặp không? |
| Oldest pending event / outbox age | RPO/lag có vượt SLA khi link ngừng không? |

**Không chỉ theo dõi “link green”.** Link chạy không bảo đảm exchange/queue đã có binding đúng, message trước khi bật federation được backfill hay consumer xử lý thành công. Cần một **canary event có eventId** được publish tại A rồi xác minh nhận/xử lý tại B theo routing contract.

### Những lỗi cấu hình điển hình

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Không thấy federation link | Plugin chưa bật; policy không match; không có downstream resource | Kiểm tra plugin, `set_parameter`, `list_policies`, resource names |
| Link không kết nối upstream | DNS, port, URI vhost, auth/TLS sai | Dùng kết nối AMQP từ môi trường B tới A; xem logs và permissions |
| E1 có ở A nhưng B không nhận | Binding B chưa có hoặc chưa propagate; event gửi trước link ready | Kiểm tra binding và internal upstream queue, thử event mới sau ổn định |
| Message xuất hiện tại B nhưng không ở queue mong đợi | Sai exchange type/key/binding B | Kiểm tra routing thật trên B, mandatory returns và queue binding |
| Queue federation không kéo message | Consumer B không online, queue B còn việc, A có consumer local | Dùng `basic.consume`; kiểm tra spare demand; không dùng `basic.get` |
| Job chuyển quá nhiều lần | Queue federation đồ thị nhiều chiều/consumer demand thay đổi | Đơn giản hóa topology, giám sát movement và duplicate |
| Message bị duplicate | Confirm/ACK thất lạc, multi-path federation | Event ID + idempotent processing; không hứa exactly-once |
| Khi WAN lỗi B vẫn xử lý event cũ nhưng không có event mới | Link ngắt, dữ liệu chưa đến B | Theo dõi backlog, reconnect, SLA và outbox |
| Tăng `max-hops` gây duplicate | Nhiều route dẫn cùng một event tới B | Giới hạn graph, dedup theo event ID |
| Queue B hết TTL sớm hoặc muộn khác A | Per-queue policies riêng, TTL reset khi move | Deadline trong payload, kiểm thử TTL thực tế |
| Thay federation upstream policy làm backlog biến mất | Internal upstream queue bị cleanup/recreate | Review `resource-cleanup-mode`, retention và kế hoạch migration |
| Startup Spring lỗi declare exchange | Runtime app không có `configure`, topology do platform sở hữu | Tách provisioning khỏi runtime application |

## 17. Runbook khi federation link bị gián đoạn

### Bước 1 — Xác nhận phạm vi và tác động nghiệp vụ

- Link A→B có đang down hay chỉ queue B không có consumer?
- Exchange federation có backlog ở internal upstream queue A không?
- Queue federation có jobs chưa được xử lý ở A, tại B hay cả hai?
- Publisher A có outbox source of truth và confirmed messages không?
- Event nào có thời hạn nghiệp vụ, loại nào được phép chậm?

### Bước 2 — Không phá hủy dữ liệu khi sửa

- Không `clear_policy`/`clear_parameter` trong lúc chưa biết tác động với **internal upstream queue** và backlog.
- Không xóa/redeclare queue chỉ để “reset federation”; có thể làm mất message chưa chuyển.
- Không chuyển `ack-mode` sang `no-ack` để che giấu timeout trên link quan trọng.
- Không bật thêm exchange federation vào job queues đang queue-federated vì có thể nhân bản công việc.
- Không thay version/schema hai phía khi chưa kiểm tra consumer compatibility.

### Bước 3 — Phục hồi kết nối

1. Kiểm tra DNS, firewall, TLS certificate, credential và upstream vhost.
2. Kiểm tra plugin và policy trên **downstream**, account permission trên upstream.
3. Cho federation tự reconnect theo `reconnect-delay`; theo dõi logs/metrics.
4. Xác minh link running và thử canary message **mới** đúng routing key.
5. Đo backlog drain và tránh flood retry khi WAN vừa trở lại.

### Bước 4 — Đối soát cuối cùng

- Đếm distinct `eventId` giữa source outbox và downstream inbox/store theo khoảng thời gian lỗi.
- Nếu có gap, dùng replay/backfill từ nguồn dữ liệu bền vững sau khi xem contract và DLQ.
- Nếu có duplicate, xác nhận idempotency tránh side effect trùng.
- Cập nhật SLO/RPO thực tế, postmortem, runbook và capacity planning.

**Không coi federation link reconnect thành công là bằng chứng không mất event** nếu dữ liệu nguồn đã từng bị drop, expired, không route vào internal queue hoặc cấu hình cleanup không giữ backlog.

## 18. Bài thực hành so sánh hai phương án

### Bài 1 — Exchange federation: sự kiện đến cả hai site

1. Dựng RabbitMQ A/B độc lập, không join cluster.
2. Tạo topic exchange `fed.orders.events` tại cả A/B, queue Billing tại A và Analytics tại B.
3. Bật plugin trên B, tạo upstream source-A và policy `--apply-to exchanges`.
4. Bind `order.created.v1` ở B và đợi propagation.
5. Publish một event có `eventId=E001` vào A, assert Billing A và Analytics B đều nhận đúng event.

**Kỳ vọng:** hai queue ứng dụng có bản copy của cùng business event. Đây là fanout theo business use case, không phải duplicate side effect trong cùng một consumer.

### Bài 2 — Exchange federation: selective binding

1. B chỉ bind `order.created.v1`, chưa bind `order.cancelled.v1`.
2. Publish event Cancelled ở A; kiểm tra B không có nhu cầu routing này.
3. Thêm binding Cancelled tại B, đợi propagation rồi publish event mới.
4. Chứng minh event mới có thể tới B; event cũ không tự replay vì thêm binding.

### Bài 3 — Queue federation: worker B lấy việc từ A

1. Tạo queue `fed.image.jobs.q` tại A/B.
2. Set upstream/policy `--apply-to queues` tại B.
3. Dừng consumer A, bật `basic.consume`/`@RabbitListener` tại B.
4. Publish ba jobs ở A, chờ B xử lý.
5. Xác minh business `jobId` xử lý một lần và backlog A giảm theo link.

### Bài 4 — Queue federation: local consumers được ưu tiên

1. Bật consumer tại A, không thay policy federation.
2. Publish thêm job ở A.
3. Quan sát job được xử lý tại A theo locality; không đặt assertion cứng là B phải nhận đúng 50%.
4. Dừng consumer A và quan sát B có thể kéo spare messages khi cần.

### Bài 5 — Queue federation và basic.get

1. Dừng consumer B để queue B không có active consumer.
2. Gửi job vào queue A nhưng không gửi local B.
3. Dùng `basic.get` polling tại B.
4. Giải thích tại sao kết quả có thể rỗng mà federation không bị lỗi.

### Bài 6 — Mất mạng A↔B rồi phục hồi

1. Dùng Toxiproxy/firewall trong **lab** để ngắt liên lạc federation nhưng giữ hai broker đang hoạt động.
2. Publish event mới ở A khi link down; theo dõi nguồn/outbox và internal upstream queue đối với exchange federation.
3. Ở queue federation, kiểm tra B chỉ xử lý jobs đã có local trong thời gian ngắt.
4. Khôi phục link, theo dõi reconnect và backlog drain; không assert một timing cố định.

### Bài 7 — ACK bị mất và consumer idempotency

1. Mô phỏng downstream publish đã confirm nhưng link mất kết nối trước khi upstream ACK.
2. Quan sát message có thể được chuyển lại.
3. Dùng unique `eventId` hoặc `jobId` để không tạo invoice/job side effect hai lần.

### Bài 8 — TTL, max-length và policy ưu tiên

1. Đặt TTL/limit khác nhau cho queue A và B trong lab.
2. Với queue federation, di chuyển job và quan sát TTL bắt đầu theo cơ chế từng queue.
3. Thử hai regular policies cùng match queue B, xác minh chỉ policy ưu tiên cao được áp dụng.
4. Đề xuất policy tổng hợp và thời hạn nghiệp vụ bằng timestamp trong payload.

### Bài 9 — Không tùy tiện kết hợp hai federation

1. Trên broker lab, dựng một exchange federation và queue federation cùng miền message (chỉ nếu có dữ liệu thử nghiệm).
2. Phân tích đường đi và nguy cơ event bị copy rồi lại move khiến một site thấy hai bản.
3. Thiết kế lại thành hai luồng riêng: event fanout và jobs load-sharing.

### Bài 10 — Blue–green migration

1. Cụm A là “blue”, B là “green”, cùng tồn tại queue logical.
2. Tạo queue federation theo hướng cần thiết và cân nhắc consumer locality.
3. Di chuyển traffic/worker từng giai đoạn, quan sát lag/backlog và event IDs.
4. Chỉ ngừng A sau khi đã đối soát; nếu cần copy tất cả backlog bất kể consumer demand, đánh giá Shovel thay vì queue federation.

### Ma trận kết quả

| Kịch bản | Exchange federation | Queue federation |
| --- | --- | --- |
| B có queue/consumer cần loại sự kiện | Copy event phù hợp tới B | Chuyển job khi B có consumer cần và A còn spare |
| B không có binding/nhu cầu routing | Có thể không forward event | Không liên quan binding propagation |
| B dùng `basic.get` trên queue rỗng | Có thể đọc event đã đến queue B | Không kích hoạt kéo job từ A |
| A có nhiều local consumers | Không ảnh hưởng mục tiêu copy event theo binding B | Ưu tiên consumers A; B có thể không được chia việc |
| WAN mất kết nối | Link ngắt; backlog phụ thuộc internal queue và lifecycle | B xử lý local jobs, không kéo thêm từ A |
| ACK liên broker thất lạc | Có thể resend bản copy | Có thể chuyển lại job |
| Multi-hop và loop | `max-hops` giới hạn; multiple-path vẫn có thể duplicate | Không có loop-control tương đương; nên hạn chế graph |

## 19. Checklist triển khai production

- [ ] Đã xác định bài toán: **copy event** (exchange) hay **move job** (queue).
- [ ] Không nhầm federation với clustering/quorum replication hoặc exactly-once.
- [ ] Upstream URI, credential, TLS, vhost và quyền account được quản lý riêng từng link.
- [ ] Plugin federation bật đúng ở mọi node downstream cần thiết; upstream parameters và policies đặt tại downstream.
- [ ] `--apply-to exchanges` hay `--apply-to queues` đúng loại tài nguyên.
- [ ] Regex policy hẹp, priority rõ ràng, không vô tình áp lên mọi exchange/queue.
- [ ] Exchange types tương thích; internal upstream queue và binding propagation được kiểm tra.
- [ ] Với queue federation, có **active consumer** downstream; không dùng `basic.get` để thử remote pull.
- [ ] Không giả định global ordering giữa các site; có event ID và version khi cần.
- [ ] Dùng `ack-mode=on-confirm` nếu cần giảm nguy cơ mất dữ liệu ở link, hiểu duplicate vẫn có thể xảy ra.
- [ ] Có publisher confirms/returns tại producer, outbox/source replay và consumer inbox/idempotency.
- [ ] Theo dõi link status, internal backlog, retry/reconnect, DLQ và age của event chưa nhận.
- [ ] Kiểm tra queue TTL/limit/DLX ở từng site; có deadline nghiệp vụ riêng nếu cần.
- [ ] Không xóa policy/link hoặc đổi queue-type của internal upstream queue khi chưa đánh giá backlog/cleanup.
- [ ] Thử link outage, routing mới, duplicate và blue–green rollback trên **hai broker thật** ở lab.
- [ ] Có kế hoạch đối soát sau WAN outage, audit và quyền xử lý dữ liệu xuyên khu vực.

## Câu hỏi tự kiểm tra

1. Exchange federation giải quyết nhu cầu nào khác với queue federation?
2. Vì sao không thể dùng queue federation để bảo đảm hai site đều xử lý bản copy của một sự kiện?
3. Upstream parameter và federation policy phải đặt trên broker nào để B nhận message từ A?
4. Khi nào exchange federation tạo internal upstream queue, và binding B ảnh hưởng tới nó như thế nào?
5. Thêm binding ở B rồi publish ngay ở A có chắc event đến B không? Vì sao?
6. Vì sao default exchange không phải đối tượng exchange federation?
7. Queue federation kéo message từ A sang B trong điều kiện nào? `basic.get` có kích hoạt quá trình này không?
8. Khi A có consumer local, queue federation có tự chia 50/50 việc cho B không?
9. Vì sao queue federation có thể làm message reorder hoặc reset TTL khi chuyển queue?
10. `ack-mode=on-confirm` tốt hơn `on-publish` ở điểm nào, và tại sao vẫn có thể duplicate?
11. Federation link bị đứt rồi reconnect có đồng nghĩa tất cả event đã tới B không?
12. Exchange federation và queue federation cùng bật trên một luồng có thể gây tác động nào?
13. `max-hops` của exchange federation khác gì xử lý loop của queue federation?
14. Khi cần di chuyển toàn bộ backlog A sang B bất kể B có consumer không, vì sao có thể nên dùng Shovel?
15. Một quorum queue trong A khác gì một federated queue nối A và B?
16. Với dữ liệu quan trọng, những cơ chế nào bảo vệ khỏi mất event/duplicate ngoài federation?

## Tài liệu tham khảo

- [RabbitMQ — Federation Plugin: Overview, Setup, Security, Monitoring](https://www.rabbitmq.com/docs/federation)
- [RabbitMQ — Federated Exchanges: Routing, Use Cases, Limitations](https://www.rabbitmq.com/docs/federated-exchanges)
- [RabbitMQ — Federated Queues: Workload Locality, basic.get, TTL and Ordering](https://www.rabbitmq.com/docs/federated-queues)
- [RabbitMQ — Federation Reference: ack-mode, upstreams, max-hops, queue-type](https://www.rabbitmq.com/docs/federation-reference)
- [RabbitMQ — Distributed RabbitMQ: Clustering, Federation, Shovel](https://www.rabbitmq.com/docs/distributed)
- [RabbitMQ — Policies and Priority Rules](https://www.rabbitmq.com/docs/policies)
- [RabbitMQ — Shovel Plugin](https://www.rabbitmq.com/docs/shovel)
- [RabbitMQ — Blue Green Deployment and Migration](https://www.rabbitmq.com/docs/blue-green-deployment)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Queues and Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — TLS Support for Connections](https://www.rabbitmq.com/docs/ssl)
- [Spring Boot — RabbitMQ AMQP 0-9-1 Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
