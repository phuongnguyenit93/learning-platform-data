# Thay đổi binding và chuyển topology mà không làm gián đoạn xử lý trong RabbitMQ

## 1. Bối cảnh và kết quả cần đạt

Một hệ thống RabbitMQ thường phát triển theo thời gian. Ban đầu Billing Service chỉ nghe sự kiện `order.created` qua một **direct exchange** và queue `billing.orders`. Sau vài tháng, hệ thống cần thêm nhóm event `order.payment.*`, chuẩn hóa routing key mới, chuyển queue sang quorum hoặc tách subscriber theo miền nghiệp vụ.

Nếu thao tác vội vàng — xóa binding cũ trước khi tạo binding mới, đổi publisher trước khi consumer sẵn sàng hoặc xóa queue cũ khi còn message chưa ACK — ứng dụng có thể **bỏ lỡ message**, gây xử lý lặp hoặc ngừng xử lý trong thời gian triển khai.

Bài thuộc chương **Topology và định tuyến** trong module xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ. Mục tiêu là xây dựng quy trình **thay đổi binding và di chuyển topology từng bước**, giảm khoảng trống nhận message, tiếp tục xử lý backlog và có đường rollback khi xảy ra lỗi. Nội dung sử dụng cả RabbitMQ Java Client và Spring AMQP; đồng thời liên hệ publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

Sau bài học, bạn có thể:

1. Phân biệt thay **binding** với chuyển **queue**, **exchange**, **routing key** và **queue type**.
2. Dùng chiến lược **bind-before-unbind** để tránh khoảng trống routing khi đổi binding.
3. Chuẩn bị topology mới và consumer mới trước khi chuyển publisher.
4. Giải thích rủi ro **duplicate**, **split traffic** và **in-flight messages** trong giai đoạn song song.
5. Xác định khi nào được dừng consumer cũ, bỏ binding cũ và xóa queue cũ.
6. Tổ chức rollout/rollback có publisher confirms, mandatory returns, ACK/NACK và idempotency.
7. Theo dõi hiệu quả migration bằng số liệu RabbitMQ và log ứng dụng.

> **Phạm vi của “không gián đoạn”:** Mục tiêu là duy trì đường đi hợp lệ và khả năng xử lý trong quá trình chuyển đổi. Không có một lệnh đổi binding nào tự bảo đảm *zero loss, zero duplication, exactly-once business processing* trong mọi sự cố mạng hoặc tiến trình. Các bảo đảm thực tế phải được thiết kế và kiểm chứng ở nhiều lớp.

## 2. Topology RabbitMQ gồm những tài nguyên nào?

Topology là tập các **exchange, queue, binding và policy/arguments** cho phép broker định tuyến message.

~~~mermaid
flowchart LR
    P["Order Service<br/>publisher"] -->|"exchange=orders.events<br/>routingKey=order.created"| EX["Exchange<br/>orders.events"]
    EX -->|"binding: order.created"| Q["Queue<br/>billing.orders"]
    Q --> C["Billing consumer"]
    Q -.->|"DLX khi lỗi theo cấu hình"| DX["Dead-letter exchange"]
    DX --> DQ["Dead-letter queue"]
~~~

| Tài nguyên | Khi thay đổi | Rủi ro điển hình |
| --- | --- | --- |
| **Binding** | Thêm/bỏ quy tắc nối exchange với queue | Message mới không còn được route, hoặc nhận nhiều loại message hơn |
| **Routing key publisher** | `order.created` thành `order.v2.created` | Consumer/topology chưa hỗ trợ key mới |
| **Queue name** | `billing.orders` thành `billing.orders.v2` | Backlog cũ không tự chuyển, hai queue có thể cùng xử lý một event |
| **Exchange name/type** | Đổi từ `orders.events` sang `commerce.events` hoặc direct sang topic | Producer và consumer chuyển lệch thời điểm; exchange type không đổi tại chỗ |
| **Queue type** | Classic sang quorum | Không thể tùy tiện sửa type của queue đã tồn tại |
| **DLX/retry policy** | Thay đường đi của message lỗi | Retry đang chờ có thể quay lại topology cũ hoặc bị route sai |
| **Consumer group** | Nhiều consumer cùng queue thành các queue riêng | Khác biệt giữa competing consumers và mỗi subscriber nhận một bản |

### 2.1. Routing key không phải binding key

Publisher truyền **routing key ở mỗi lần publish**:

~~~java
channel.basicPublish(
    "orders.events",
    "order.created",  // routing key trong lần publish này
    properties,
    body
);
~~~

Binding key được khai báo trong topology:

~~~java
channel.queueBind(
    "billing.orders",
    "orders.events",
    "order.created"  // binding key
);
~~~

Với direct exchange, hai key phải bằng nhau; với topic exchange, binding có thể dùng pattern như `order.*` hoặc `order.#`. Thay một phía mà bỏ quên phía kia là nguyên nhân quen thuộc của message không vào queue.

## 3. Phân loại thay đổi trước khi chọn chiến lược

Không nên gọi mọi công việc là “đổi binding”, bởi các kịch bản có mức rủi ro khác nhau.

| Kịch bản | Tài nguyên đích thay đổi? | Có backlog cũ cần xử lý? | Chiến lược nền |
| --- | --- | --- | --- |
| **A. Đổi binding key, giữ nguyên queue** | Không | Backlog vẫn ở cùng queue | **Add new binding → kiểm tra → remove old binding** |
| **B. Đổi routing key producer** | Thường không | Có thể còn producer gửi key cũ | Consumer tương thích cả hai → binding cả hai → chuyển producer |
| **C. Đổi tên queue** | Có | **Có**, queue cũ giữ message cũ | Tạo queue mới → consumer mới → chuyển routing → drain queue cũ |
| **D. Đổi exchange** | Có | Phụ thuộc queue đích | Dựng exchange mới → bridge/dual publish có kiểm soát → chuyển producer |
| **E. Chuyển classic sang quorum** | Có | **Có** | Tạo quorum queue mới → chuyển đường nhận → drain/cutover |
| **F. Thay retry/DLX** | Có thể nhiều chặng | **Có**, kể cả message đang chờ TTL | Chuyển cả tuyến normal/retry/DLQ có thứ tự |

Trước khi thực hiện, cần trả lời:

- Message nào **bắt buộc phải được xử lý**?
- Có chấp nhận xử lý lặp không, hay có thể làm side effect idempotent?
- Có thể tạm dừng producer không? Nếu không, cần một đường nhận **liên tục** trong rollout.
- Có đủ dung lượng cho hai queue/consumer chạy song song không?
- DLX, delayed retry, alternate exchange, policy và scheduler có phụ thuộc tên cũ không?
- Có thể rollback nếu một phần topology đã thay đổi không?

## 4. Năm bất biến an toàn trong migration

### Bất biến 1 — Không để khoảng trống routing

Với message quan trọng, tại mỗi thời điểm rollout phải có **ít nhất một đường đi hợp lệ** từ exchange đang nhận publish tới queue có thể xử lý. Ví dụ, thêm binding mới **trước** khi xóa binding cũ.

### Bất biến 2 — Có consumer tương thích trước khi có message mới

Đừng phát `order.v2.created` nếu consumer đang chạy chỉ parse được payload v1. Consumer phiên bản mới cần hỗ trợ cả định dạng cũ và mới trong giai đoạn chuyển tiếp; sau khi producer cũ được rút và backlog cũ đã hết, mới bỏ hỗ trợ cũ.

### Bất biến 3 — Không coi binding là lệnh chuyển dữ liệu

`queueBind` và `queueUnbind` chỉ tác động tới **message được định tuyến sau thời điểm thay đổi có hiệu lực**. Chúng **không di chuyển** message đã nằm trong queue cũ sang queue mới và **không tự ACK** backlog.

### Bất biến 4 — Chấp nhận khả năng message lặp và xử lý an toàn

Giai đoạn dual-route hoặc producer retry có thể tạo thêm bản xử lý. Consumer nên có **idempotency key** như event ID hoặc business operation ID. Không dựa riêng vào delivery tag, vì tag chỉ có ý nghĩa trong channel giao message.

### Bất biến 5 — Quan sát và rollback được

Phải có dấu hiệu rõ ràng để quyết định **tiếp tục / tạm dừng / rollback**: tốc độ publish, queue ready/unacked, consumer ack, publisher returns, lỗi parse, DLQ và lag. Lưu cấu hình topology/version để có thể phục hồi đường cũ.

## 5. Chiến lược A: bind-before-unbind trên cùng queue

Giả sử Billing Service đang dùng **topic exchange** `orders.events` và queue `billing.orders`:

~~~text
Ban đầu:
orders.events --[order.created]--> billing.orders

Đích:
orders.events --[order.v2.created]--> billing.orders
~~~

Nếu chạy `queueUnbind` trước rồi mới chạy `queueBind`, sẽ có khoảng thời gian **không binding nào khớp** với key mà publisher đang sử dụng. Message ở khoảng đó có thể bị trả về hoặc không vào queue nào, tùy `mandatory` và alternate exchange.

### 5.1. Các giai đoạn an toàn

~~~mermaid
flowchart TB
    A["T0 — Chỉ binding cũ<br/>order.created"] --> B["T1 — Add binding mới<br/>order.created + order.v2.created"]
    B --> C["T2 — Deploy consumer tương thích<br/>và xác minh key mới"]
    C --> D["T3 — Publisher chuyển dần<br/>sang order.v2.created"]
    D --> E["T4 — Giám sát, hết producer key cũ<br/>và thời gian retry còn liên quan"]
    E --> F["T5 — Unbind key cũ<br/>chỉ giữ order.v2.created"]
~~~

**Quy tắc:** Giữ binding cũ cho tới khi không còn producer/đường retry nào dự kiến gửi key cũ. Nếu có thể deploy consumer tương thích trước bước thêm binding mới, nên làm trước để tránh message v2 được xử lý bởi code cũ.

Bảng trạng thái:

| Giai đoạn | Binding `order.created` | Binding `order.v2.created` | Producer | Consumer |
| --- | :---: | :---: | --- | --- |
| T0 | Có | Không | Old key | V1 |
| T1 | Có | Có | Old key | Đã sẵn sàng V1/V2 |
| T2 | Có | Có | Old/new để thử | V1/V2 |
| T3 | Có | Có | New key tăng dần | V1/V2 |
| T4 | Có | Có | New key chính thức | V1/V2 |
| T5 | Không | Có | New key | Có thể bỏ V1 theo kế hoạch |

### 5.2. Nhiều binding khớp **cùng queue** có bị trùng không?

Giả sử queue `billing.orders` có cả binding `order.#` và `order.created`. Một lần publish `order.created` khớp cả hai, nhưng RabbitMQ định tuyến **một bản logic vào cùng queue** cho lần publish đó, không hai bản chỉ vì hai binding cùng khớp.

Điều này **khác** với publisher gọi `basicPublish` hai lần hoặc một message được route tới **hai queue riêng**. Những trường hợp đó có thể tạo hai lần xử lý nghiệp vụ.

### 5.3. Lợi ích và giới hạn

Ưu điểm:

- Không cần tạo queue mới hay chuyển backlog.
- Consumer tiếp tục đọc cùng queue.
- Dễ rollback: binding cũ vẫn tồn tại trong giai đoạn song song.

Giới hạn:

- Nếu binding mới quá rộng, queue có thể nhận nhiều message hơn dự kiến và consumer phải hiểu schema mới.
- Thêm binding không phải bước atomically cập nhật đồng thời mọi publisher/consumer.
- Nếu producer mới được bật trước khi binding mới đã có hiệu lực, vẫn có khoảng trống.
- Nếu topology cũ chỉ là **direct exchange** và binding mới cần wildcard, không thể dùng `*`/`#` như topic wildcard; cần đổi exchange strategy.

## 6. Chiến lược B: đổi routing key và hợp đồng event

Ví dụ thay `order.created` bằng `order.v2.created` để thể hiện schema mới.

**Không đánh đồng đổi routing key với đổi payload schema.** Bạn có thể đổi key nhưng giữ body cũ, hoặc giữ key nhưng thay body. Nếu schema breaking change, cần có cách version rõ ràng và rollout consumer-first.

### 6.1. Kế hoạch consumer-first

1. Consumer triển khai bản hiểu được **cả v1 và v2** hoặc xử lý theo `type`/`schemaVersion`.
2. Tạo binding cho `order.created` và `order.v2.created` trên cùng queue nếu phù hợp.
3. Kiểm thử publish v2 bằng message mẫu, đọc đúng body và ACK.
4. Chuyển từng nhóm publisher sang key mới; giám sát returns, confirms, lỗi consumer.
5. Chờ publisher cũ, outbox cũ và các lần retry cũ không còn tạo key cũ.
6. Bỏ binding cũ, sau đó mới bỏ code parse schema cũ.

### 6.2. Đừng nhầm “hỗ trợ hai key” với “gửi hai bản”

Đối với **cùng queue**, giữ hai binding không tự gây trùng khi publisher chỉ gửi **một message với một routing key**.

Nhưng nếu publisher tự **dual-publish** cùng logical event dưới cả `order.created` và `order.v2.created`, consumer đọc cùng queue có thể nhận **hai message**. Cần xác định dual-publish có thật sự cần thiết và bảo vệ bằng event ID không đổi.

### 6.3. Khi nào sử dụng event version?

Có thể dùng:

~~~text
routing key = order.created
type        = order.created.v2
headers     = schemaVersion: 2
~~~

hoặc:

~~~text
routing key = order.v2.created
type        = order.created.v2
~~~

Cả hai đều có thể hợp lệ nếu **hợp đồng giữa các service thống nhất**. Nên ưu tiên duy trì ý nghĩa ổn định của routing key và thay đổi schema tương thích ngược khi có thể, thay vì bắt mọi subscriber sửa binding cho mỗi lần thêm trường.

## 7. Chiến lược C: chuyển từ queue cũ sang queue mới

Ví dụ Billing Service đang consume `billing.orders.v1` và cần chuyển sang `billing.orders.v2`.

~~~mermaid
flowchart LR
    P["Publisher"] --> EX["Topic exchange<br/>orders.events"]
    EX -->|"binding cũ"| O["billing.orders.v1"]
    EX -->|"binding mới"| N["billing.orders.v2"]
    O --> C1["Consumer V1<br/>drain backlog"]
    N --> C2["Consumer V2<br/>sẵn sàng"]
~~~

Đây là trường hợp khó hơn đổi binding trên cùng queue, bởi **queue mới rỗng không đồng nghĩa backlog cũ đã được xử lý**.

### 7.1. Các bước chuyển

1. **Prepare:** Khai báo queue mới có tên, type, durable, arguments và policy phù hợp; tạo binding mới.
2. **Consumer readiness:** Khởi chạy consumer V2, xác nhận kết nối, permissions, ACK và schema.
3. **Cutover:** Bảo đảm mọi publish mới có đường đến queue mới (theo binding hoặc chuyển routing/exchange).
4. **Observe:** Theo dõi cả queue cũ và mới, và phân biệt message nhận song song có phải cùng event không.
5. **Drain:** Giữ consumer V1 hoạt động cho tới khi backlog V1 và các tác vụ in-flight hoàn tất.
6. **Finalize:** Bỏ binding cũ sau khi producer/retry không còn dùng đường cũ; chỉ xóa queue V1 khi đã kiểm tra không còn message cần giữ.
7. **Cleanup:** Gỡ consumer/config/policy cũ, cập nhật dashboard, runbook và DLX/retry.

**Thứ tự chính xác của các bước sẽ thay đổi theo cách cutover**. Nếu cùng một exchange và cùng một routing key được bind vào **cả hai queue**, **mỗi publish mới có thể vào hai queue** cho tới khi bỏ binding cũ. Điều đó tạo hai bản phân phối và có thể tạo **hai lần xử lý nghiệp vụ**.

### 7.2. Hai mô hình chuyển an toàn tương đối

| Mô hình | Đường message mới khi chuyển | Ưu điểm | Đổi lại |
| --- | --- | --- | --- |
| **Dual-route tạm thời** | Mỗi publish vào queue cũ **và** queue mới | Cả hai đường đều nhận; test đầy đủ end-to-end | Duplicate processing nếu cả hai consumer thực thi side effect |
| **Cutover có điều phối** | Tạo queue mới, consumer sẵn sàng, rồi chuyển đích nhận; queue cũ chỉ drain | Hạn chế trùng message mới | Cần kiểm soát thời điểm binding/producer switch và sự cố ngay tại ranh giới |
| **Shadow consumer** | Queue mới nhận message nhưng chỉ validate/log, không tạo side effect | Dễ kiểm chứng schema và throughput | Vẫn tiêu tốn queue/storage/network; không thay việc chuyển consumer chính thức |

Khi dùng dual-route, có thể chạy V2 ở **shadow mode** và chỉ bật thực thi side effect sau cutover. Hoặc cả V1/V2 cùng xử lý nhưng **idempotency** đảm bảo cùng event ID chỉ tạo một thay đổi nghiệp vụ. Không đơn giản cho hai hệ thống tính tiền/gửi email độc lập rồi mong broker chỉ chọn một.

### 7.3. Message đã nằm trong queue cũ đi đâu?

Không có lệnh `queueBind` nào tự “copy backlog từ V1 sang V2”. Các message ấy tiếp tục chờ ở `billing.orders.v1` cho tới khi consumer V1 xử lý và ACK, hoặc được di chuyển bằng một quy trình **consume–republish có kiểm soát**.

Nếu dùng một migration consumer để republish message cũ:

1. Đọc message cũ với **manual acknowledgement**.
2. Publish sang đích mới bằng routing key và properties phù hợp.
3. **Chờ publisher confirm** cho bản publish mới và kiểm tra tình huống unroutable.
4. Chỉ ACK message cũ khi bản publish mới được xác nhận theo chính sách tin cậy.
5. Nếu mất kết nối sau confirm nhưng trước ACK cũ, message có thể được giao lại: cần idempotency/deduplication.

Mẫu này có ngữ nghĩa **at-least-once trong các điều kiện vận hành đã kiểm soát**, không tự tạo giao dịch nguyên tử giữa hai queue. Phải xét retry, DLX, TTL, ordering và tính bền vững của đích mới.

## 8. Chiến lược D: chuyển exchange hoặc exchange type

### 8.1. Không đổi type của exchange tại chỗ

RabbitMQ không cho khai báo lại một exchange **cùng tên** nhưng với type/thuộc tính không tương thích. Ví dụ chuyển `orders.events` từ direct sang topic bằng cách `exchangeDeclare` lại cùng tên có thể gây `PRECONDITION_FAILED` và đóng channel.

Cách thông thường:

1. Tạo **exchange mới** `commerce.events.v2` kiểu topic.
2. Khai báo/bind các queue cần nhận từ exchange mới.
3. Đảm bảo consumer sẵn sàng và publisher có quyền write exchange mới.
4. Chuyển producer theo từng đợt hoặc cấu hình bridge/dual publish đã được đánh giá.
5. Xác nhận không còn publish qua exchange cũ rồi mới bỏ exchange/binding cũ.

### 8.2. Hai cơ chế hỗ trợ giai đoạn song song

**Producer dual-publish:** producer phát cùng logical event vào exchange cũ và mới.

~~~text
Producer
  ├── basic.publish(orders.events, "order.created")
  └── basic.publish(commerce.events.v2, "order.created")
~~~

Điều này có thể khiến cùng event vào **cùng queue hoặc hai queue**, tùy topology. Mỗi publish là operation riêng với confirm riêng; một lần thành công, một lần thất bại là trạng thái có thể xảy ra. Khi cần phối hợp với database, cân nhắc outbox và dispatcher quản lý nhiều đích, đồng thời lưu event ID ổn định.

**Exchange-to-exchange binding (E2E):** RabbitMQ hỗ trợ bind một exchange đích với exchange nguồn trong topology được quản lý. Ví dụ Java Client:

~~~java
// destination, source, routingKey
channel.exchangeBind(
    "commerce.events.v2",
    "orders.events",
    "order.#"
);
~~~

Với binding phù hợp và loại exchange tương ứng, message publish vào exchange nguồn có thể được route qua exchange đích. Cần kiểm tra topology graph, khả năng trùng khi cùng queue có nhiều đường và tính năng E2E theo RabbitMQ hiện hành. **Không đồng thời bật dual-publish và bridge một cách tùy tiện**, vì chúng có thể làm tăng số lần nhận và khó đối soát.

### 8.3. Chú ý với default exchange

Default exchange có tên `""` và các queue tự động có binding theo tên queue. Nó hữu ích khi publish command trực tiếp tới queue, nhưng không thay thế một topology exchange riêng có quản lý.

Khi chuyển từ publish qua default exchange sang topic/direct exchange riêng:

- Khai báo exchange và binding mới **trước**.
- Chuyển dần publisher sang exchange mới.
- Giữ queue cũ hoặc chuyển queue theo kế hoạch riêng.
- Kiểm tra mandatory returns cho routing key không khớp.
- Không giả định đổi `exchange=""` thành `exchange="orders.commands"` sẽ tự tạo tuyến đích.

## 9. Chuyển queue type: classic sang quorum

Quorum queue có cơ chế replicated log và điều kiện vận hành khác classic queue. **Không thể chuyển một queue classic hiện hữu thành quorum bằng cách sửa `x-queue-type` khi declare lại cùng tên.** Kiểu queue là phần của hợp đồng khai báo không được thay đổi như một flag đơn giản.

Một kế hoạch hợp lý:

| Bước | Thực hiện |
| --- | --- |
| Chuẩn bị | Kiểm tra phiên bản RabbitMQ, cluster node count, disk, quotas, loại message và chính sách replication |
| Tạo mới | Khai báo `billing.orders.quorum` với `x-queue-type=quorum`, durable, non-exclusive |
| Route | Tạo binding đến queue mới; chọn cutover hoặc dual-route có idempotency |
| Consumer | Khởi chạy listener mới, kiểm tra prefetch, ack, poison messages và DLQ |
| Drain | Tiếp tục tiêu thụ dữ liệu từ classic queue cũ |
| Xác minh | Theo dõi confirm latency, follower/leader health, disk, ready/unacked và backlog bytes |
| Hoàn tất | Bỏ binding cũ và xóa classic queue **chỉ sau khi dữ liệu đã được xử lý/đối soát** |

Ví dụ Java Client tạo quorum queue mới:

~~~java
Map<String, Object> args = new HashMap<>();
args.put("x-queue-type", "quorum");

channel.queueDeclare(
    "billing.orders.quorum",
    true,   // durable
    false,  // exclusive
    false,  // autoDelete
    args
);
~~~

Các đoạn mã đầy đủ cần import `java.util.Map` và `java.util.HashMap`. Quorum queue phải được triển khai trên cluster với số replica và tài nguyên phù hợp nếu yêu cầu chịu lỗi node. Tạo một quorum queue trên broker một node không tự tạo khả năng chịu lỗi node.

Không chỉ thay tên queue mà bỏ quên dead-letter, retry, delivery-limit, security permissions hay resource limits; chính sách của loại queue mới có thể khác queue cũ.

## 10. Quy trình rollout tổng quát: expand → migrate → contract

Một quy trình có thể áp dụng cho nhiều kịch bản:

### Giai đoạn 0 — Khảo sát trạng thái hiện tại

Thu thập:

- Danh sách exchange, queue, binding, virtual host, queue type và arguments.
- Danh sách publisher đang dùng exchange/routing key cũ, kể cả batch jobs/outbox/retry dispatcher.
- Danh sách consumer đang đọc queue cũ; trạng thái ready/unacked và tần suất redelivery.
- DLX, retry queues, queue TTL, max-length, alternate exchanges, policy và permissions.
- Consumer hiện tại có hỗ trợ schema mới không; mức độ idempotency và các side effect.
- Baseline throughput, publish confirms latency, queue depth, disk và memory.

### Giai đoạn 1 — Expand

Khai báo topology mới **mà chưa xóa topology cũ**. Triển khai consumer mới có thể xử lý cả v1/v2 nếu cần. Kiểm tra queue mới tồn tại, binding hợp lệ và consumer bắt đầu nhận/ACK message test.

### Giai đoạn 2 — Migrate

Chuyển publisher hoặc binding **từng bước**, giám sát liên tục. Nếu hai đường cùng hoạt động, dùng shadow processing hoặc idempotency và kiểm soát tải. Ghi rõ mốc bắt đầu/cắt hoàn toàn luồng cũ.

### Giai đoạn 3 — Drain

Tiếp tục vận hành consumer cũ để xử lý message đang chờ và unacked. Kiểm tra retry có thể quay về đường cũ không; giám sát queue ổn định, không chỉ nhìn một snapshot.

### Giai đoạn 4 — Contract

Sau khi đủ điều kiện:

- Bỏ binding cũ.
- Bỏ publisher/consumer code cũ.
- Cập nhật policies và dashboards.
- Xóa queue/exchange cũ theo change ticket riêng, có kiểm tra retention/backups.
- Theo dõi sát trong giai đoạn sau cutover.

**Không có yêu cầu tất cả giai đoạn phải xong trong một deployment.** Với hệ thống nhiều instance, tách các bước giúp quan sát và rollback an toàn hơn.

## 11. Java Client: công cụ đổi binding theo giai đoạn

Đây là một ví dụ dành cho **kịch bản A/B: cùng queue nhưng đổi binding key**, không phải tool tự động migrate queue hoặc di chuyển backlog. Chạy trên broker lab và chỉ thực hiện `finalize` khi đã xác minh điều kiện.

Giả sử:

- Topic exchange: `lab.orders.events`.
- Queue: `lab.billing.orders`.
- Binding cũ: `order.created`.
- Binding mới: `order.v2.created`.

~~~java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public final class BindingMigrationTool {
    private static final String EXCHANGE = "lab.orders.events";
    private static final String QUEUE = "lab.billing.orders";
    private static final String OLD_KEY = "order.created";
    private static final String NEW_KEY = "order.v2.created";

    public static void main(String[] args) throws Exception {
        if (args.length != 1 ||
                !("prepare".equals(args[0]) ||
                  "verify".equals(args[0]) ||
                  "finalize".equals(args[0]))) {
            throw new IllegalArgumentException(
                "Usage: BindingMigrationTool prepare|verify|finalize");
        }

        String user = System.getenv("RABBITMQ_USER");
        String pass = System.getenv("RABBITMQ_PASSWORD");
        if (user == null || pass == null) {
            throw new IllegalStateException(
                "Set RABBITMQ_USER and RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername(user);
        factory.setPassword(pass);

        try (Connection connection = factory.newConnection("binding-migrator");
             Channel channel = connection.createChannel()) {

            String phase = args[0];

            if ("prepare".equals(phase)) {
                channel.exchangeDeclare(
                    EXCHANGE, BuiltinExchangeType.TOPIC, true);
                channel.queueDeclare(
                    QUEUE, true, false, false, null);

                // Add old + new bindings; KHONG xoa old.
                channel.queueBind(QUEUE, EXCHANGE, OLD_KEY);
                channel.queueBind(QUEUE, EXCHANGE, NEW_KEY);
                System.out.println("PREPARED: both bindings present");

            } else if ("verify".equals(phase)) {
                // Passive declare: kiem tra queue dang ton tai,
                // khong tao queue moi neu no khong ton tai.
                channel.queueDeclarePassive(QUEUE);
                System.out.println(
                    "Queue exists. Inspect bindings and consumers separately.");

            } else {
                // NGUY HIEM NEU CHUA DRAIN/VERIFY:
                // chi chay sau khi moi producer/retry da bo old key.
                channel.queueUnbind(QUEUE, EXCHANGE, OLD_KEY);
                System.out.println("FINALIZED: old binding removed");
            }
        }
    }
}
~~~

### 11.1. Thực thi theo quy trình

1. **Deploy consumer hiểu cả hai loại event trước.**
2. Chạy `BindingMigrationTool prepare` và kiểm tra binding trên Management UI.
3. Publish message test với **cả hai routing key**; xác minh message tới queue và consumer ACK.
4. Chuyển publisher dần sang key mới, theo dõi confirms/returns.
5. Chờ outbox/retry/publisher cũ hoàn tất; nhìn metrics ít nhất qua cửa sổ thời gian phù hợp với hệ thống.
6. Chạy `verify` để xác nhận queue còn tồn tại; **vẫn phải kiểm tra binding bằng UI/CLI**.
7. Chỉ khi đủ điều kiện, chạy `finalize` để xóa binding cũ.
8. Nếu cần rollback trước khi `finalize`, chỉ cần chuyển publisher về key cũ khi consumer còn hỗ trợ nó. Sau `finalize`, phải **tạo lại binding cũ trước khi publisher rollback**.

### 11.2. Những giới hạn của công cụ

- `queueDeclarePassive` chỉ kiểm tra sự tồn tại/thuộc tính cơ bản của queue; **không xác minh** binding đã đúng hay consumer có xử lý thành công.
- `queueBind`/`queueUnbind` là lệnh quản lý topology, không di chuyển/ACK message cũ.
- Không có **transaction toàn cục** bao trùm đổi binding, deploy producer, deploy consumer và cơ sở dữ liệu nghiệp vụ.
- Việc remove binding có thể bị tự động **tái tạo** nếu ứng dụng khác dùng RabbitAdmin/topology recovery vẫn khai báo binding cũ. Phải đồng bộ cấu hình chủ sở hữu topology.
- Ví dụ không tự giới hạn quyền thay đổi binding; tài khoản thực hiện migration phải được cấp quyền phù hợp và được audit.

## 12. Java Client: kiểm chứng publish sang key mới

Sau khi `prepare`, có thể phát một message thử với `mandatory=true` và publisher confirms:

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;

// Chay trong context da co Channel hop le va topology da prepare.
channel.addReturnListener(returned -> {
    System.err.println("UNROUTABLE key=" +
        returned.getRoutingKey() +
        ", reason=" + returned.getReplyText());
});

channel.confirmSelect();

byte[] payload = """
    {"eventId":"evt-migration-42","schemaVersion":2}
    """.getBytes(StandardCharsets.UTF_8);

channel.basicPublish(
    "lab.orders.events",
    "order.v2.created",
    true,  // mandatory: can xem return neu khong co route
    MessageProperties.PERSISTENT_TEXT_PLAIN,
    payload
);

channel.waitForConfirmsOrDie(5_000);
~~~

Đây là **đoạn minh họa**, yêu cầu Java 15+ cho text block; có thể thay payload bằng chuỗi JSON thông thường khi dùng Java cũ hơn. Trong ứng dụng thật:

- Nên dùng `content_type=application/json` thay vì `PERSISTENT_TEXT_PLAIN` khi body là JSON.
- Cần quản lý return/confirm **theo từng message ID hoặc correlation ID**, không chỉ ghi log.
- Một confirm ACK không chứng minh message đã được consumer xử lý.
- Timeout hoặc mất kết nối sau publish có thể để trạng thái **không chắc chắn**; retry phải giữ event ID ổn định.
- Chỉ kiểm tra “không có return” là chưa đủ nếu callback bất đồng bộ chưa được xử lý hoàn tất; cần theo dõi kết quả qua cơ chế publisher returns/confirms đúng API.

Nếu message được gửi vào exchange hợp lệ nhưng không match queue nào, `mandatory` giúp broker có thể trả về unroutable theo cơ chế tương ứng; cần xét cả alternate exchange nếu được cấu hình.

## 13. Spring AMQP: chuyển topology bằng nhiều lần triển khai

Trong Spring Boot với `spring-boot-starter-amqp`, `RabbitAdmin` có thể khai báo topology từ các bean khi kết nối.

### 13.1. Phiên bản chuẩn bị — giữ cả hai binding

~~~java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class BillingRoutingConfiguration {

    @Bean
    Declarables billingTopology() {
        TopicExchange events =
            new TopicExchange("lab.orders.events", true, false);
        Queue billing = new Queue("lab.billing.orders", true);

        return new Declarables(
            events,
            billing,
            BindingBuilder.bind(billing).to(events)
                .with("order.created"),
            BindingBuilder.bind(billing).to(events)
                .with("order.v2.created")
        );
    }
}
~~~

Đây là cấu hình cho giai đoạn **expand**. Cả hai routing key sẽ đưa message vào cùng queue nếu producer dùng đúng exchange.

### 13.2. Consumer hỗ trợ schema trong thời gian chuyển

~~~java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;
import java.nio.charset.StandardCharsets;

@Component
class BillingEventsListener {

    @RabbitListener(queues = "lab.billing.orders")
    public void handle(Message message) {
        String routingKey = message.getMessageProperties()
            .getReceivedRoutingKey();
        String json = new String(
            message.getBody(), StandardCharsets.UTF_8);

        if ("order.created".equals(routingKey)) {
            // TODO: parse v1, validate, process idempotently
            processV1(json);
        } else if ("order.v2.created".equals(routingKey)) {
            // TODO: parse v2, validate, process idempotently
            processV2(json);
        } else {
            throw new IllegalArgumentException(
                "Unsupported routing key: " + routingKey);
        }
    }

    private void processV1(String json) { /* business implementation */ }
    private void processV2(String json) { /* business implementation */ }
}
~~~

Đoạn trên là skeleton, các method xử lý **chưa có nghiệp vụ thực**. Khi listener trả về bình thường, Spring listener container ở `acknowledge-mode=AUTO` thường gửi consumer ACK theo cấu hình; nếu ném exception, hành vi requeue/DLX phụ thuộc loại exception và listener container policy. Không để lỗi dữ liệu không thể sửa quay vòng vô hạn.

Trong production, nên phân biệt version qua hợp đồng `type`/`schemaVersion`, validate payload, đảm bảo idempotency và tách parse lỗi khỏi lỗi tạm thời của database/API.

### 13.3. Finalize: remove bean không đồng nghĩa unbind trên broker

Sau cutover, có thể cập nhật `Declarables` để **chỉ khai báo binding mới**. Tuy nhiên:

**Xóa một bean `Binding` khỏi mã Spring không tự gửi lệnh `queue.unbind` để gỡ binding đã tồn tại trên broker.**

Vì vậy cần:

1. Deploy mọi instance của ứng dụng với cấu hình **không còn khai báo binding cũ**, nếu đây là topology owner.
2. Gỡ binding cũ trên broker bằng RabbitAdmin/management CLI/API hoặc automation được kiểm soát.
3. Xác minh binding cũ không bị instance vẫn chạy phiên bản cũ **khai báo lại** trong quá trình reconnect/restart.
4. Kiểm tra dashboard, chính sách DLX/retry và rollback path.

**Tránh xóa trực tiếp binding trên broker khi nhiều instance Spring cũ còn chạy**, vì chúng có thể tái khai báo và khiến migration liên tục “đổi qua đổi lại”.

### 13.4. Publisher đổi routing key

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class OrderPublisher {
    private final RabbitTemplate rabbit;

    OrderPublisher(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    void publishCreatedV2(String json) {
        rabbit.convertAndSend(
            "lab.orders.events",
            "order.v2.created",
            json
        );
    }
}
~~~

Cấu hình publisher confirms/returns trong Spring cần được bật và kết quả phải được xử lý khi nghiệp vụ đòi hỏi. Chỉ đổi chuỗi routing key trong method không bảo đảm consumer đang sẵn sàng hay schema v2 hợp lệ.

## 14. Quản lý message đang xử lý: ACK, drain và graceful shutdown

Trong lúc migrate, một queue có thể có:

- `messages_ready`: message còn chờ giao.
- `messages_unacknowledged`: đã giao cho consumer nhưng broker chưa nhận ACK.
- `consumers`: số subscription đang nhận message.
- Message còn nằm trong **retry queue**, delayed message system hoặc outbox chưa được publish.

**Không xóa queue cũ chỉ vì `messages_ready=0`.** Có thể còn message đang `unacknowledged` hoặc retry sẽ quay lại sau.

### 14.1. Tiêu chí drain thực tế

Đối với queue `billing.orders.v1`, nên:

1. Xác nhận publisher mới không còn route thêm message vào V1.
2. Xác nhận các publisher/outbox/cron jobs/consumer DLX có thể gửi theo tuyến cũ đã được xử lý.
3. Chờ `messages_ready=0` và `messages_unacknowledged=0`.
4. Theo dõi trạng thái ổn định trong **khoảng thời gian đủ dài** để bao phủ retry/backoff và batch lịch sử quan trọng.
5. Đối soát số message nghiệp vụ hoặc event IDs đã xử lý với nguồn authoritative khi yêu cầu.
6. Dừng consumer V1 theo cơ chế graceful shutdown; kiểm tra không còn in-flight xử lý.
7. Giữ queue cũ ở trạng thái quan sát thêm nếu chính sách cho phép, rồi mới xóa.

Các con số Ready/Unacked chỉ là snapshot tại broker, không tự chứng minh không còn producer nào đang chuẩn bị publish.

### 14.2. Khi shutdown consumer

Consumer manual ACK nên:

- Ngừng nhận nhiệm vụ mới (`basicCancel` hoặc listener container stop).
- Chờ các handler đang chạy hoàn tất trong timeout phù hợp.
- Gửi ACK/NACK trên **channel hợp lệ** trước khi đóng channel.
- Nếu không thể xử lý xong, chấp nhận broker có thể **redeliver** delivery chưa ACK sau connection loss và thiết kế idempotency.

Đóng connection đột ngột có thể làm message đang unacked được giao lại; đó không phải lý do để đặt auto-ack cho toàn bộ consumer.

### 14.3. Giữ thứ tự message trong quá trình chuyển

Nếu hai queue V1 và V2 đồng thời hoạt động, **không có bảo đảm thứ tự xử lý toàn cục giữa hai queue**. V2 có thể xử lý một event mới trước khi V1 xử lý event cũ của cùng aggregate.

Nếu nghiệp vụ cần ordering theo `orderId`, hãy đánh giá:

- Giữ một queue duy nhất trong quá trình đổi binding nếu có thể.
- Chọn thời điểm cutover có điều phối và drain nhóm message liên quan.
- Ghi version/sequence trong payload và kiểm tra tại consumer.
- Dùng optimistic concurrency/aggregate version trong database.
- Tách partition/key-based ordering theo thiết kế riêng.

Binding migration không tự duy trì thứ tự xuyên các queue hay across competing consumers.

## 15. Idempotency: chìa khóa khi có thời gian dual-route

RabbitMQ cung cấp cơ chế delivery và acknowledgement, nhưng không tự thực thi **exactly-once business processing**. Khi một event đi vào hai queue hoặc publisher retry sau mất confirm, side effect có thể được thực hiện nhiều lần.

### 15.1. Dùng event ID ổn định

Ví dụ body:

~~~json
{
  "eventId": "evt-2026-0042",
  "eventType": "OrderCreated",
  "schemaVersion": 2,
  "orderId": "O-1042"
}
~~~

Với cùng một **logical event**, publisher retry/dual-publish nên giữ `eventId` nhất quán. Không tạo event ID hoàn toàn mới chỉ vì gửi lại.

### 15.2. Consumer ghi dấu idempotency

Một cách phổ biến trong hệ thống có database:

~~~text
Trong transaction:
  1. INSERT (consumer_name, event_id) vào bảng processed_events
     có UNIQUE constraint.
  2. Nếu đã tồn tại: không thực hiện lại side effect.
  3. Nếu insert thành công: cập nhật nghiệp vụ tương ứng.
  4. COMMIT transaction.
Sau khi transaction thành công:
  5. ACK delivery RabbitMQ.
~~~

**Quan trọng:** Bước ghi dấu và cập nhật nghiệp vụ phải nằm trong transaction phù hợp để tránh “đã đánh dấu nhưng nghiệp vụ chưa chạy”. Nếu side effect là gửi email hoặc gọi API ngoài database transaction, cần thêm outbox/định danh yêu cầu và cách đối soát tương ứng.

### 15.3. Hai queue cùng nhận event nhưng khác service

Idempotency key phải xét **phạm vi consumer nghiệp vụ**. Billing Service và Audit Service đều phải xử lý event của mình; không thể dùng một bảng dedupe toàn hệ thống làm một service đánh dấu event khiến service kia bỏ qua. Thường dùng khóa kết hợp `consumer_name + event_id` hoặc một business operation ID có phạm vi rõ ràng.

## 16. Publisher confirms, returns và định tuyến trong migration

### 16.1. Ba loại xác nhận cần phân biệt

| Cơ chế | Ai xác nhận? | Cho biết gì? | Không cho biết gì? |
| --- | --- | --- | --- |
| **Publisher confirm** | Broker → publisher | Publish đã được broker xác nhận theo loại queue/cơ chế tương ứng | Consumer đã xử lý nghiệp vụ |
| **Publisher return** khi `mandatory=true` | Broker → publisher | Message **không được route** tới queue theo quy tắc applicable | Consumer xử lý thành công |
| **Consumer ACK** | Consumer → broker | Delivery được consumer xác nhận trên channel | Giao dịch nghiệp vụ ngoài broker chắc chắn thành công nếu code sai |

Một publish không có queue đích vẫn có thể nhận **publisher confirm ACK** trong một số trường hợp. Vì vậy, khi đổi binding hãy theo dõi cả **returns** chứ không chỉ confirm latency.

### 16.2. Những tình huống khó nhận biết

| Tình huống | Rủi ro |
| --- | --- |
| Publisher chuyển key mới trước khi binding mới được tạo | Unroutable, message bị drop/return tùy cấu hình |
| Broker confirm ACK nhưng consumer lỗi parse schema mới | Message vào queue nhưng có thể bị requeue/DLQ |
| Publisher timeout sau khi gửi | Không rõ broker đã nhận chưa; retry có thể gây trùng |
| Dual-route đến hai queue, một queue bị overflow/reject | Kết quả không đồng nhất giữa hai đích; cần quan sát từng queue và confirms |
| Binding mới có nhưng queue mới không có consumer | Backlog tăng, không phải migration thành công |
| Alternate exchange nhận message khi key không match | Không thấy publisher return như kỳ vọng dù message không tới queue nghiệp vụ |

Khi dùng **alternate exchange**, một message không khớp binding ở exchange chính có thể được route sang exchange thay thế. Điều này có thể che đi lỗ hổng routing nếu chỉ nhìn số return. Hãy kiểm tra cả alternate queue và khả năng xử lý thực tế.

## 17. Retry và dead-letter trong thời gian chuyển topology

Khi một message bị dead-letter, RabbitMQ publish nó tới **dead-letter exchange** theo các quy tắc và policy liên quan. Routing key của lần dead-letter có thể là key gốc hoặc key được override, ví dụ bằng `x-dead-letter-routing-key`.

~~~text
Normal path:
  order.commands --[order.reserve]--> inventory.work.v1

Failure path:
  inventory.work.v1
      --DLX inventory.errors-->
  inventory.dlq

Retry path:
  inventory.retry
      --TTL / DLX inventory.commands-->
  inventory.work.v1
~~~

Nếu chỉ chuyển publisher/normal binding sang `inventory.work.v2` nhưng quên sửa retry DLX, message đã từng lỗi có thể **quay lại V1 sau vài phút hoặc vài giờ**.

### 17.1. Checklist cho retry topology

- Queue nào phát dead-letter? DLX name và routing key nào được dùng?
- Queue nào đang chứa message chờ TTL/delay?
- Retry consumer/dispatcher dùng exchange và routing key cũ hay mới?
- Có message được quản lý bởi plugin delayed exchange, scheduler hoặc outbox không?
- DLQ cũ còn message phải xử lý/replay không?
- Có loop dead-letter giữa hai topology không?
- Quorum queue dùng delivery limit và metadata redelivery như thế nào?
- Policies có áp dụng đúng queue mới chưa?

Đừng xóa DLQ/retry queue cũ như một “bước vệ sinh” trước khi xác định retention và khả năng replay.

## 18. Giới hạn tải trong thời gian chạy song song

Dual-route có thể khiến số bản phân phối và dung lượng queue tăng đáng kể. Ví dụ một event body 1 MiB được route đến **cả V1 và V2**:

~~~text
100 event/s × 1 MiB × 2 queue = 200 MiB/s body delivery logic
~~~

Đó là ước tính dữ liệu logic, chưa tính headers, framing, lưu đĩa, replication hoặc retry. Với quorum queue, chi phí replication có thể tăng thêm.

Các biện pháp:

1. Giữ cửa sổ dual-route **ngắn vừa đủ** để test/cutover; không duy trì vô thời hạn.
2. Chạy V2 ở shadow mode nếu muốn tránh side effect trùng.
3. Có hạn mức queue depth/bytes và chính sách overflow đã được phê duyệt.
4. Điều chỉnh consumer `prefetch` và concurrency theo bộ nhớ/CPU/downstream.
5. Theo dõi publisher blocked/flow state, memory/disk alarms và confirm latency.
6. Duy trì đủ disk để chứa backlog V1 **và** V2 trong lúc migration.
7. Khi rollback, tránh để producer đồng thời phát lại event lịch sử mà không có deduplication.

Không chỉnh `max_message_size`, RAM watermark hoặc prefetch quá cao chỉ để che đi việc binding mới đang nhận quá rộng.

## 19. Bảo mật và vận hành cụm

### 19.1. Phân quyền thay đổi topology

Người dùng RabbitMQ có quyền **configure**, **write**, **read** theo vhost/resource. Không phải publisher nào cũng nên được phép tự tạo/xóa queue hoặc binding production.

Một kế hoạch migration nên:

- Dùng identity riêng cho tác vụ quản lý topology, với quyền tối thiểu đủ dùng.
- Hạn chế số nhóm/người có thể xóa queue/exchange hoặc chỉnh DLX.
- Không ghi password/secret vào file migration hay log công khai.
- Bật TLS cho các kết nối qua mạng không tin cậy.
- Audit thay đổi topology và có change record/rollback instructions.

### 19.2. Cluster và quorum

Trong cluster RabbitMQ, thay đổi topology có thể có hiệu lực và quan sát theo thời điểm khác nhau ở các client/nodes trong lúc có sự cố hoặc partition; ứng dụng không nên giả định mọi thành phần nhìn thấy chuyển đổi tức thời tuyệt đối.

Với quorum queue, ngoài queue depth cần quan sát **leader/replica health**, replication, disk I/O và publisher confirm latency. Migration queue type có thể tăng chi phí khi V1/V2 cùng sống.

### 19.3. Không dùng queue auto-delete làm nơi chuyển backlog

Queue **exclusive/auto-delete** gắn với vòng đời consumer/connection, không phù hợp để giữ message quan trọng trong lúc chuyển topology dài. Dùng queue có tên ổn định và properties phù hợp cho work queue, retry queue và DLQ.

## 20. Giám sát từ Management UI, CLI và ứng dụng

### 20.1. Management UI

Nếu broker bật Management Plugin:

1. Mở `http://localhost:15672`.
2. Tại **Exchanges**, kiểm tra exchange type và tất cả bindings trước/sau đổi.
3. Tại **Queues and Streams**, theo dõi cả queue V1/V2: Ready, Unacked, consumer count, publish/deliver/ack rate.
4. Kiểm tra **Connections/Channels**: application name, blocked/flow, số channel, lỗi.
5. Kiểm tra DLQ/retry/alternate queue; không chỉ nhìn queue chính.
6. Ghi lại snapshot hoặc các metrics trước khi remove binding cũ.

### 20.2. Lệnh RabbitMQ CLI

Nếu service tên `rabbitmq` trong Docker Compose:

~~~bash
docker compose exec rabbitmq rabbitmqctl list_exchanges name type durable
docker compose exec rabbitmq rabbitmqctl list_bindings source_name destination_name routing_key
docker compose exec rabbitmq rabbitmqctl list_queues name messages_ready messages_unacknowledged consumers
docker compose exec rabbitmq rabbitmq-diagnostics status
~~~

Đảm bảo lệnh đang chạy trên **đúng virtual host**; một service dùng vhost khác có thể nhìn thấy topology hoàn toàn khác. Một số cột/lệnh có thể khác tùy phiên bản, xem trợ giúp của CLI broker đang chạy.

### 20.3. Các chỉ số quan trọng

| Nhóm | Metric / tín hiệu | Dùng để quyết định |
| --- | --- | --- |
| Publisher | Publish rate theo old/new exchange/key, confirms/returns/nacks | Producer đã thật sự cutover chưa? |
| Routing | Số binding, queue đích thực tế, alternate route | Message có đường đi phù hợp không? |
| Queue V1 | `messages_ready`, `messages_unacknowledged`, queue bytes | Đã drain chưa? |
| Queue V2 | Ingress/delivery rate, lag, consumer count | Đường mới có xử lý tốt không? |
| Consumer | ACK rate, failures, parse errors, processing latency | Có xử lý message đúng không? |
| Reliability | Redelivery, dedup hits, DLQ size/age, retry attempts | Có message trùng hoặc poison không? |
| Broker | CPU, RAM/disk alarms, network, confirm latency | Dual-route có gây quá tải không? |
| Application | Event ID, schema version, routing key, service version | Có thể đối soát theo từng event không? |

**Lưu ý về return:** Khi bạn đã gắn alternate exchange, việc không thấy `basic.return` có thể do message được route sang exchange thay thế. Phải theo dõi **đích nghiệp vụ**, không chỉ một chỉ số đơn lẻ.

## 21. Rollback: chuẩn bị trước khi remove binding

### 21.1. Rollback theo giai đoạn

| Giai đoạn đang chạy | Cách rollback có thể thực hiện | Điều kiện |
| --- | --- | --- |
| Chỉ vừa add binding mới | Gỡ binding mới nếu chưa có producer cần nó | Consumer cũ vẫn hoạt động |
| Đã chuyển một phần publisher | Chuyển publisher về key cũ | Binding cũ và schema consumer cũ vẫn được hỗ trợ |
| Đã chuyển toàn bộ publisher nhưng chưa xóa binding cũ | Đổi feature flag/cấu hình publisher về cũ | Có test confirm/return và idempotency |
| Đã unbind key cũ | **Re-bind key cũ trước**, rồi rollback publisher | Topology owner không tự xóa/recreate sai |
| Đang dual-route V1/V2 | Ngừng tăng traffic V2, giữ V1 xử lý | Có cách tránh side effect trùng và đối soát |
| Queue V1 đã bị xóa | Không thể chỉ rollback binding để lấy lại message V1 | Cần recovery/backup/replay/outbox tùy hệ thống |

### 21.2. Khi nào nên dừng rollout?

Ví dụ các điều kiện **stop/rollback**:

- Publisher returns hoặc NACK tăng vượt ngưỡng đã định.
- Consumer V2 lỗi parse/validation, số redelivery hoặc DLQ tăng bất thường.
- Ready/Unacked V2 tăng liên tục dù V1 vẫn ổn.
- Backend downstream quá tải, trùng side effect vượt khả năng idempotency.
- Publisher confirm latency tăng mạnh hoặc RabbitMQ có memory/disk alarms.
- Một phần cluster/consumer không có quyền truy cập topology mới.

Ngưỡng cụ thể cần dựa trên SLO của hệ thống, không có một con số chung cho mọi RabbitMQ deployment.

## 22. Bài lab: đổi binding không ngắt xử lý

Thực hành trên broker RabbitMQ **cục bộ**, không dùng dữ liệu production. Chạy RabbitMQ có Management Plugin bằng Docker/Compose, có user có quyền quản lý topology.

### 22.1. Dựng topology ban đầu

- Exchange: `lab.orders.events`, loại **topic**, durable.
- Queue: `lab.billing.orders`, durable, non-exclusive, non-auto-delete.
- Binding cũ: `order.created`.
- Consumer V1 đọc queue với manual ACK hoặc Spring listener ACK theo kết quả xử lý.
- Publisher phát 5 message dạng `{"eventId":"evt-old-N","schemaVersion":1}` với routing key `order.created`.

Kiểm tra tất cả 5 message được consumer xử lý đúng và ACK, hoặc còn trong Ready/Unacked nếu bạn cố ý làm chậm consumer.

### 22.2. Expand binding và thử message mới

1. Deploy consumer xử lý được schema 1 và schema 2.
2. Thêm binding `order.v2.created` mà **không bỏ `order.created`**.
3. Publish ba message mẫu qua key mới, body có `schemaVersion=2`.
4. Xác minh Management UI cho thấy queue vẫn chỉ có **một** tên, với **hai binding**.
5. Confirm mọi message test đến queue và consumer đã xử lý đúng.

### 22.3. Chuyển publisher

1. Bật feature flag/config cho một phần publisher gửi key mới.
2. Theo dõi `messageId/eventId`, publish confirms, returns và lỗi consumer.
3. Khi mọi instance publisher đã cập nhật, kiểm tra còn outbox/retry nào phát key cũ không.
4. Chờ cửa sổ đủ dài cho các tác vụ lịch cũ; không dựa vào một snapshot Ready=0.

### 22.4. Finalize có kiểm soát

1. Gỡ khai báo binding cũ khỏi **mọi** instance Spring/RabbitAdmin (nếu có).
2. Gỡ binding cũ `order.created` ở broker bằng automation/CLI/API hoặc `BindingMigrationTool finalize`.
3. Publish một message test với key mới; kiểm tra routing và consumer ACK.
4. Publish key cũ với `mandatory=true` trong **lab** để quan sát nó không tới queue nghiệp vụ (trừ khi có một binding khác hoặc alternate exchange).
5. Cập nhật tài liệu, dashboard, feature flags và rollback plan.

### 22.5. Lab mở rộng: chuyển queue

1. Tạo `lab.billing.orders.v2` (classic hoặc quorum phù hợp).
2. Tạo consumer V2, bind queue mới và chạy **shadow mode** trước.
3. Giữ consumer V1 xử lý backlog trong khi producer chuyển dần.
4. Quan sát việc dual binding tới hai queue làm **hai queue cùng nhận** một event.
5. Bật side effect V2 chỉ khi đã có idempotency hoặc đã chuyển hẳn đường xử lý.
6. Chờ V1 ready/unacked về 0 ổn định, kiểm tra retry/outbox.
7. Chỉ xóa queue V1 khi đã đối soát xong.

### 22.6. Phiếu ghi kết quả

| Thời điểm | Binding cũ? | Binding mới? | Key publish | Queue đích | Return? | Consumer ACK? |
| --- | :---: | :---: | --- | --- | --- | --- |
| T0 | Có | Không | `order.created` | `lab.billing.orders` | … | … |
| T1 | Có | Có | `order.created` | `lab.billing.orders` | … | … |
| T2 | Có | Có | `order.v2.created` | `lab.billing.orders` | … | … |
| T3 | Không | Có | `order.v2.created` | `lab.billing.orders` | … | … |
| T4 thử key cũ | Không | Có | `order.created` | Không có nếu không binding khác | … | — |

Các cột cần được ghi từ **kết quả thật**, không tự điền rằng tất cả test đều thành công. Nếu có lỗi, ghi cả exchange, routing key, binding, trạng thái queue và exception.

## 23. Các sai lầm cần tránh

| Sai lầm | Tác động | Cách đúng |
| --- | --- | --- |
| Unbind cũ rồi mới bind mới | Có cửa sổ unroutable | **Bind trước, unbind sau** |
| Chuyển publisher trước khi consumer hỗ trợ schema mới | Lỗi deserialize, requeue/DLQ | **Consumer-first** và thử v2 |
| Đổi tên queue rồi xóa queue cũ ngay | Mất backlog/unacked | **Drain** và đối soát |
| Tin rằng `queueBind` chuyển message cũ sang queue mới | Backlog vẫn mắc ở V1 | Giữ V1 consumer hoặc re-publish có kiểm soát |
| Dual-route hai queue mà không có idempotency | Có thể tính tiền/gửi email hai lần | Shadow mode/dedupe/business key |
| Tự dual-publish hai lần vào cùng queue rồi nghĩ broker loại trùng | Hai message riêng được nhận | Giữ event ID, consumer dedupe |
| Chỉ nhìn publisher confirm ACK | Không biết consumer có xử lý không | Quan sát returns, queue, ACK |
| Chỉ nhìn Ready=0 trước khi xóa | Bỏ qua Unacked/retry/outbox | Kiểm tra đầy đủ và ổn định |
| Remove Spring Binding bean rồi nghĩ broker tự unbind | Binding cũ còn tồn tại | Thực hiện explicit unbind |
| Gỡ binding thủ công khi app cũ tự khai báo lại | Topology đổi đi đổi lại | Đồng bộ topology owner/deploy order |
| Declare classic queue cùng tên thành quorum | `PRECONDITION_FAILED` | Tạo queue mới, migrate |
| Bỏ quên DLX/retry routing key | Message quay lại tuyến cũ hoặc mất đường đi | Migrate cả retry/DLQ topology |
| Dùng `#` để “khỏi lo thiếu binding” | Fanout quá rộng, tải tăng | Pattern đúng phạm vi |
| Dùng routing key để phân quyền tenant | Không có isolation bảo mật | Authn/authz/vhost/identity riêng |
| Xóa exchange/queue để “dọn” khi chưa audit | Không thể rollback backlog | Đợi retention, backup/replay plan |

## 24. Câu hỏi ôn tập và checklist

### 24.1. Câu hỏi

1. Vì sao `queueBind` phải diễn ra trước `queueUnbind` trong một thay đổi binding liên tục?
2. Hai binding trên **cùng queue** đều khớp một publish có tạo hai message không? Vậy hai queue cùng khớp thì sao?
3. Vì sao chuyển publisher sang key mới trước khi consumer hỗ trợ v2 có thể làm ứng dụng gián đoạn?
4. Khi đổi từ queue V1 sang queue V2, message đã nằm trong V1 có tự di chuyển không?
5. Tại sao chỉ thấy `messages_ready=0` là chưa đủ để xóa queue cũ?
6. Trong giai đoạn dual-route, làm thế nào ngăn Billing Service tính phí hai lần?
7. Publisher confirm ACK có chứng minh message vào queue nghiệp vụ và consumer ACK không?
8. Vì sao một ứng dụng Spring vẫn có thể khai báo lại binding cũ dù người vận hành đã xóa nó?
9. Có thể đổi classic thành quorum tại chỗ bằng `queueDeclare` với `x-queue-type=quorum` không?
10. Khi message retry qua DLX có key khác với key ban đầu, binding đích cần kiểm tra gì?
11. Nếu source exchange có alternate exchange, làm sao biết message đã tới queue nghiệp vụ thật?
12. Nếu phải rollback sau khi đã xóa queue V1, những dữ liệu và cơ chế phục hồi nào cần có?

### 24.2. Checklist trước cutover

- [ ] Đã ghi rõ topology **trước** và **sau**: exchange, queue, binding, type, vhost, policies.
- [ ] Consumer có thể xử lý schema cũ/mới; đã kiểm tra idempotency.
- [ ] Binding/queue/exchange mới được khai báo và xác nhận có hiệu lực **trước** khi producer đổi.
- [ ] Có test publish–route–consume–ACK, không chỉ kiểm tra exchange tồn tại.
- [ ] Publisher xử lý confirms, returns, timeout và retry theo hợp đồng.
- [ ] Có kế hoạch chống trùng khi chạy dual-route/dual-publish.
- [ ] Có đủ disk/RAM/network cho cả topology cũ và mới hoạt động song song.
- [ ] Theo dõi Ready/Unacked, DLQ/retry, outbox và message age của queue cũ.
- [ ] Đã tính tới topology được RabbitAdmin/client tự khai báo lại.
- [ ] Có feature flag hoặc kế hoạch rollback publisher và binding.
- [ ] Chỉ bỏ/xóa tài nguyên cũ khi backlog và in-flight đã được đối soát.
- [ ] Có quyền tối thiểu, audit trail và kế hoạch backup/replay cho dữ liệu quan trọng.
- [ ] Đã đánh giá riêng các ràng buộc của quorum queue/cluster.

## 25. Kết luận

Thay đổi binding và chuyển topology RabbitMQ **không chỉ là sửa một chuỗi routing key**. Đó là việc chuyển một hệ thống đang có publisher, queue lưu message, consumer đang xử lý, retry/DLQ và các phụ thuộc vận hành.

Một quy trình đáng tin cậy gồm:

1. **Expand:** tạo đường mới trong khi giữ đường cũ.
2. **Migrate:** triển khai consumer tương thích và chuyển publisher có kiểm soát.
3. **Drain:** xử lý hết backlog/unacked và các đường retry/outbox liên quan.
4. **Contract:** gỡ binding, consumer và queue cũ sau khi xác minh; luôn chuẩn bị rollback.

Với **cùng queue**, `bind-before-unbind` giảm nguy cơ khoảng trống routing. Với **queue/exchange mới**, phải đối diện với split traffic, message lặp và backlog không tự di chuyển. Publisher confirms, mandatory returns, consumer acknowledgements, idempotency, monitoring và chính sách bảo mật/bảo vệ tải là những điều kiện giúp migration an toàn hơn — không phải tính năng mà một lệnh `queueBind` có thể thay thế.

### Tài liệu tham khảo chính thức

- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — AMQP 0-9-1 Model](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Publishers and Publishing](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Spring AMQP — Broker Configuration](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [Spring AMQP — RabbitAdmin](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html)
