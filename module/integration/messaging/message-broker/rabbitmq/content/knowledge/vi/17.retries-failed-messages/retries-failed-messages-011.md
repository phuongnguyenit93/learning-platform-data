# Xem xét tính tương thích trước khi dùng plugin trì hoãn

Một dự án RabbitMQ muốn thử lại thông điệp lỗi sau 30 giây thường tìm thấy ví dụ khai báo exchange loại `x-delayed-message`, đặt header `x-delay=30000`, rồi cài plugin `rabbitmq_delayed_message_exchange`. Ví dụ có vẻ ngắn gọn: không cần hàng loạt retry queues có TTL khác nhau, mỗi thông điệp tự mang thời gian chờ. Nhưng câu hỏi quan trọng hơn là **plugin ấy có thực sự tương thích với broker, cluster, client, cách lưu trữ và yêu cầu chịu lỗi của hệ thống đang vận hành không?**

**Lưu ý thời điểm biên soạn (28/11/2026):** dự án [rabbitmq-delayed-message-exchange](https://github.com/rabbitmq/rabbitmq-delayed-message-exchange) **đã ngừng được RabbitMQ Team duy trì** và repository được **archive ngày 24/09/2026**. Plugin phụ thuộc Mnesia, trong khi RabbitMQ 4.3 đã loại bỏ Mnesia khỏi broker. RabbitMQ **4.4** (ra mắt 20/10/2026) cung cấp **delayed messages tích hợp cho quorum queues**, không cần plugin; từ RabbitMQ **4.3**, quorum queues đã hỗ trợ **delayed retry**. Vì vậy, plugin cũ nên được xem là **một giải pháp legacy có giới hạn phiên bản**, không phải lựa chọn mặc định cho dự án mới. Các mốc và điều kiện trên dựa vào [README chính thức của plugin](https://github.com/rabbitmq/rabbitmq-delayed-message-exchange/blob/main/README.md), [RabbitMQ 4.4 Highlights](https://www.rabbitmq.com/blog/2026/10/20/rabbitmq-4.4-release) và [Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues).

Bài thuộc chương **Thử lại và thông điệp lỗi** trong module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Module tập trung xây dựng hệ thống nhắn tin bất đồng bộ bằng RabbitMQ, hiểu exchange, queue, binding, routing; thực hành với Java Client hoặc Spring AMQP; sử dụng publisher confirms, consumer acknowledgements, retry, dead-lettering, quorum queue, giới hạn tải, bảo mật và vận hành cụm. Nội dung này đưa ra một **quy trình kiểm tra tương thích và ra quyết định trước khi dùng cơ chế trì hoãn**, đặc biệt khi có yêu cầu không mất message sau node failure hoặc nâng cấp phiên bản.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **legacy Delayed Message Exchange Plugin**, **quorum delayed retry** (RabbitMQ 4.3+), **quorum delayed messages** (RabbitMQ 4.4+), **TTL + DLX** và **durable scheduler**.
2. Kiểm tra ma trận **RabbitMQ server version – plugin release – Erlang/OTP – Mnesia/Khepri – runtime/cluster – Java/Spring AMQP** trước khi triển khai.
3. Giải thích `x-delayed-message`, `x-delayed-type`, `x-delay`, thời điểm routing và giới hạn `mandatory` của plugin cũ.
4. Phân tích rủi ro node-local Mnesia storage, broker restart, node mất vĩnh viễn, tắt plugin, và nâng cấp RabbitMQ 4.3+.
5. Hiểu sự khác nhau giữa **publisher-scheduled delay** và **consumer-triggered delayed retry**.
6. Viết ví dụ Java Client cho plugin legacy (chỉ dùng trên môi trường tương thích) và ví dụ **native delay** trên RabbitMQ 4.4+.
7. Dùng Spring AMQP cũ với `setDelay`, đồng thời nhận biết API `setDeliveryTime` của Spring AMQP 4.2+ và trạng thái deprecated của API plugin cũ.
8. Xây dựng checklist rollout, diễn tập lỗi/rollback, chỉ số quan sát và tiêu chí chọn giải pháp an toàn theo hợp đồng nghiệp vụ.

## 2. “Trì hoãn” có ba nghĩa khác nhau

Không nên gọi chung mọi cơ chế là “delay” rồi thay thế chúng như nhau:

| Cơ chế | Ai quyết định thời gian? | Lúc nào? | Message chờ ở đâu? | Phiên bản/điều kiện |
| --- | --- | --- | --- | --- |
| **Legacy delayed exchange plugin** | Publisher qua header `x-delay` | Trước khi exchange định tuyến tới queue đích | Plugin giữ message trước lúc route | Plugin tương thích RabbitMQ release cũ (tối đa bản upstream 4.2.x) |
| **Native delayed message** | Publisher qua `x-opt-delivery-time` | Khi publish | **Trong quorum queue** đã được route và replicate | RabbitMQ **4.4+**, quorum queue |
| **Native delayed retry** | Consumer/broker retry policy | Sau khi delivery xử lý không thành công và message được return | **Trong quorum queue** | RabbitMQ **4.3+**, policy/config tương ứng |
| **TTL + DLX retry queue** | Topology/producer thông qua TTL và queue chờ | Khi message được đưa vào retry queue | Retry queue, sau đó dead-letter quay về work | Nhiều RabbitMQ releases, cần kiểm tra semantics và DLX |
| **Durable job scheduler** | Ứng dụng | Commit `nextAttemptAt`/deadline vào DB | Database/job store đến thời điểm được claim | Do ứng dụng triển khai, độc lập plugin |

Nhận xét:

- **Delayed message**: “Đừng giao message này cho consumer trước 10:05.”
- **Delayed retry**: “Consumer vừa thất bại, đừng giao lại message này trước khi cooldown hoàn tất.”
- **TTL + DLX**: “Giữ message trong retry queue một thời gian rồi dùng dead-letter exchange để route trở lại.”
- **Scheduler bền vững**: “Công việc có hạn thực hiện tuyệt đối, cần tra cứu/hủy/điều chỉnh và đối soát sau outage.”

Một producer hẹn giờ gửi email sau 2 giờ và một consumer cần tránh requeue nóng sau HTTP 503 là **hai bài toán khác nhau**. RabbitMQ 4.4 có cách giải native cho bài thứ nhất trên quorum queue; RabbitMQ 4.3 đã có delayed retry native cho bài thứ hai. Xem [RabbitMQ 4.4 — Three Kinds of Message Delays](https://www.rabbitmq.com/blog/2026/10/20/rabbitmq-4.4-release).

### Vị trí message trong kiến trúc

```mermaid
flowchart TD
    P["Publisher / Outbox"] --> DECIDE{"Broker capability + business needs"}
    DECIDE -->|"Legacy plugin, release compatible"| X["x-delayed-message exchange"]
    X -->|"Sau x-delay mới định tuyến"| Q1[("Target queue")]
    DECIDE -->|"RabbitMQ 4.4+ / quorum"| E["Regular exchange"]
    E -->|"Route/replicate ngay"| Q2[("Quorum queue: delayed until x-opt-delivery-time")]
    Q2 -->|"Đến hạn"| C["Consumer"]
    DECIDE -->|"Delay theo retry policy / 4.3+ quorum"| QR[("Quorum work queue")]
    QR -->|"Delivery fail / delayed retry"| QR
    DECIDE -->|"Cần lịch bền vững và quản trị"| DB[("Durable scheduler / nextAttemptAt")]
    DB -->|"Đến lịch, publish có confirm"| E
```

Sơ đồ không hàm ý các phiên bản RabbitMQ cũ có đủ cả bốn lựa chọn. Trước tiên phải xác nhận **cụm broker thực tế** có hỗ trợ tính năng nào, không chỉ code client có method liên quan.

## 3. Tình trạng tương thích tính đến tháng 11/2026

| RabbitMQ | Plugin delayed exchange upstream | Native delayed retry trên quorum | Native delayed messages trên quorum | Hướng chọn |
| --- | --- | --- | --- | --- |
| **3.13.x** | Có các release plugin dành riêng cho nhánh 3.13 | Không phải tính năng native 4.3 | Không | Chỉ duy trì plugin legacy nếu đã đánh giá rủi ro, hoặc TTL+DLX/scheduler |
| **4.0.x** | Có release plugin tương ứng 4.0.x, ràng buộc Mnesia/Khepri | Chưa | Chưa | Cân nhắc nâng cấp, tránh phát triển mới phụ thuộc plugin |
| **4.1.x** | Có release plugin 4.1.x | Chưa | Chưa | Kiểm tra chính xác broker/OTP/plugin build |
| **4.2.x** | **Release upstream cuối thuộc 4.2.x** | Chưa có cơ chế native 4.3 | Chưa | Nếu đã dùng plugin: lập kế hoạch drain/migration trước nâng cấp |
| **4.3.x** | **Plugin upstream cũ không còn tương thích theo thiết kế Mnesia** | **Có**, quorum queues | Chưa có native publisher delay OSS 4.4 | Dùng native delayed retry, TTL+DLX hoặc scheduler |
| **4.4.x** | **Không dùng plugin upstream cũ** | **Có**, quorum queues | **Có**, quorum queues | Ưu tiên native delayed messages/retry hoặc scheduler tùy contract |

**Lưu ý nguồn và phạm vi:** bảng mô tả **RabbitMQ open-source và plugin upstream đã archive**. Một bản fork cộng đồng hoặc sản phẩm thương mại có thể công bố giải pháp khác, nhưng phải đánh giá riêng về nguồn gốc, support, security, dữ liệu và điều kiện cấp phép; **đừng tự suy fork “4.3 compatible” có bảo đảm như RabbitMQ core**. Đối với [VMware Tanzu RabbitMQ](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release), một số cơ chế delayed queue thương mại có đặc điểm khác bản OSS. Tình trạng hỗ trợ của cloud provider/managed RabbitMQ cũng có thể khác bản tự vận hành.

Các mốc tham chiếu: [plugin releases](https://github.com/rabbitmq/rabbitmq-delayed-message-exchange/releases), [repository archive](https://github.com/rabbitmq/rabbitmq-delayed-message-exchange), [RabbitMQ 4.3 Highlights](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release), [RabbitMQ 4.4 Highlights](https://www.rabbitmq.com/blog/2026/10/20/rabbitmq-4.4-release), [release information](https://www.rabbitmq.com/release-information).

### Kết luận quan trọng về compatibility

**Đừng chọn plugin chỉ vì code mẫu vẫn biên dịch.** Một thư viện Java vẫn có thể gửi header `x-delay` vào RabbitMQ 4.4; điều đó **không tạo ra delayed semantics** khi không có exchange type plugin. Ngược lại, một app Spring AMQP 4.2 có method `setDeliveryTime` vẫn cần **broker 4.4+ và quorum queue** để chức năng native hoạt động đúng.

## 4. Plugin legacy hoạt động như thế nào?

Trên một phiên bản broker có plugin được bật, ứng dụng khai báo:

```text
exchange:
    name = "orders.delay.legacy"
    type = "x-delayed-message"
    durable = true
    args:
        x-delayed-type = "direct"

publisher:
    exchange = "orders.delay.legacy"
    routingKey = "orders.remind"
    header:
        x-delay = 30000  // mili-giây

binding:
    exchange "orders.delay.legacy" --[orders.remind]--> queue "orders.reminders"
```

**`x-delayed-type` là exchange type thực sự dùng để routing** khi đến hạn: thường là `direct`, `topic` hoặc `fanout`. Plugin bao bên ngoài exchange đó và trì hoãn quyết định định tuyến của lần publish tới thời điểm tương lai. Việc queue target tồn tại tại lúc publisher gửi **không đảm bảo queue/binding vẫn còn nguyên sau 30 giây**.

### Các bước phát một message

```mermaid
sequenceDiagram
    participant P as Java/Spring Publisher
    participant X as x-delayed-message Exchange
    participant S as Plugin Storage / Timer
    participant Q as Target Queue
    participant C as Consumer
    P->>X: basic.publish(x-delay=30000, key=orders.remind)
    X->>S: Lưu message chờ và lập timer
    Note over X,Q: Chưa route vào queue đích
    Note over S: Chờ khoảng 30 giây
    S->>X: Đến hạn phát message
    X->>Q: Định tuyến qua x-delayed-type
    Q->>C: basic.deliver (khi consumer sẵn sàng)
```

**Không đọc sơ đồ như lời hứa callback xuất hiện đúng 30.000 ms.** Timer, scheduler, node restart, queue backlog và consumer availability làm thời gian quan sát dài hơn.

### `x-delay` phải có kiểu và đơn vị đúng

- Header `x-delay` là **số mili-giây** (ví dụ Java `Integer.valueOf(30000)`), không phải chuỗi `"30s"`.
- Plugin có giới hạn timer của Erlang, về kỹ thuật khoảng `(2^32 - 1)` mili-giây (~49,7 ngày), **nhưng README chỉ định use case thực tế là vài giây, phút, giờ; một hoặc hai ngày là nhiều**.
- Không nên coi giới hạn số học là khuyến nghị lưu hàng triệu job trong hơn một tháng.
- Giá trị `x-delay≤0` không được trì hoãn như positive delay.
- Ở message nhận qua plugin, header `x-delay` có thể được trả về với **giá trị âm** biểu thị message từng được trì hoãn; không lấy giá trị âm đó để tự lên lịch lại.

### Delayed exchange không phải queue delay

Trước khi đến hạn, message **không ở target queue như một entry ready/unacked thông thường**. Vì vậy:

1. Queue depth của `orders.reminders` có thể bằng 0 dù plugin còn một lượng lớn delayed messages.
2. Các công cụ quản trị queue quen thuộc không cung cấp cùng khả năng xem/purge/selectively remove messages đang nằm trong plugin.
3. Queue target có thể bị xóa trong lúc chờ và message trở thành **unroutable** khi đến hạn.
4. Nếu cần hủy lịch theo `eventId`, sửa thời điểm gửi hay xem danh sách toàn bộ job, plugin legacy không cung cấp một scheduler API có các cam kết cần thiết.

## 5. Rủi ro lưu trữ: Mnesia node-local không phải quorum replication

Theo README upstream, delayed messages được lưu trong **bảng Mnesia với một disk replica trên node hiện tại**. Timer sẽ được khởi tạo lại sau khi node/plugin khởi động phù hợp, nên **restart node thông thường** khác **mất hoàn toàn node/disk**.

```mermaid
flowchart LR
    LB["Client / load balancer"] --> N1["RabbitMQ Node A"]
    LB --> N2["RabbitMQ Node B"]
    N1 --> S1[("Mnesia delayed data A / 1 disk copy")]
    N2 --> S2[("Mnesia delayed data B / 1 disk copy")]
    N1 -->|"Delay hết mới route"| Q[("Quorum target queue")]
    N2 -->|"Delay hết mới route"| Q
    S1 -.->|"Mất vĩnh viễn Node A hoặc disable plugin"| LOSS["Delayed messages trên A có thể mất"]
```

**Một quorum queue ở đích không cứu được message vẫn đang chờ trong plugin.** Đến khi delay kết thúc và message được route vào target quorum, replication mới bảo vệ **bản queue**. Trước thời điểm đó, plugin lưu bản đang hẹn giờ theo cơ chế riêng.

| Sự cố | Có thể kỳ vọng gì? | Không thể khẳng định |
| --- | --- | --- |
| Restart node sạch, giữ nguyên disk/data và enable plugin trở lại | Plugin có thể phục hồi bảng delayed messages và tái lập timers | Giao đúng mili-giây; không trễ khi restart |
| Node tạm disconnect nhưng disk vẫn nguyên | Có thể tiếp tục khi node hồi phục đúng điều kiện | Cluster member khác tự giữ bản replicated của plugin |
| Node/disk chứa Mnesia delayed table mất vĩnh viễn | Delayed messages node-local **có thể mất** | Quorum target tự lấy được khi chúng chưa vào queue |
| Disable plugin trên node có delayed pending | **README cảnh báo delayed messages chưa giao sẽ mất** | Disable là thao tác rollback vô hại |
| Đổi schema Mnesia → Khepri khi plugin đang bật | Phải xử lý lại lifecycle plugin phù hợp release | Chỉ bật Khepri là plugin luôn tiếp tục bình thường |
| Nâng broker từ 4.2 lên 4.3+ | Plugin Mnesia cũ không có compatibility upstream | File `.ez` cũ tự nạp trên bản mới |

**Đây là một điểm rủi ro về data safety, không chỉ performance.** Nếu nghiệp vụ yêu cầu job đặt lịch không thể mất qua node failure, cơ chế một disk replica trên một node thường không đáp ứng. Cần dùng quorum 4.4+ hoặc durable scheduler phù hợp, kết hợp outbox và kiểm soát deadline.

## 6. Mnesia, Khepri và thứ tự kích hoạt plugin ở RabbitMQ 4.0–4.2

Plugin legacy phụ thuộc **Mnesia** ngay cả khi metadata schema store chính của RabbitMQ dùng **Khepri**. Upstream mô tả ba tình huống:

1. Cluster chạy Mnesia: plugin tiếp tục dùng cơ chế Mnesia như các phiên bản cũ.
2. Cluster chạy Khepri **trước khi enable plugin**: plugin khởi tạo một bản Mnesia node-local riêng cho delayed message storage.
3. Plugin được enable khi cluster còn Mnesia, **sau đó mới bật Khepri**: cần **disable/re-enable plugin hoặc restart node** theo hướng dẫn tương ứng để plugin khởi tạo lưu trữ phù hợp.

Vì disable plugin có thể làm mất delayed pending, kịch bản thứ ba **phải được đánh giá dữ liệu trước khi thao tác**, chứ không máy móc chạy disable/re-enable trên production. Cần kiểm tra chính xác plugin release, RabbitMQ release, phương án drain và backup/khôi phục.

RabbitMQ 4.3 đã loại bỏ Mnesia khỏi broker, vì vậy các giải pháp legacy nói trên **không thể tự được mang sang 4.3/4.4** bằng cách chỉ copy file `.ez`.

### Đừng nhầm “Erlang/OTP hợp lệ” với “plugin hợp lệ”

Một tổ hợp phiên bản phải đồng thời đạt:

\[
\operatorname{Supported}
=\operatorname{BrokerPluginMatch}
\land\operatorname{BrokerOtpMatch}
\land\operatorname{PluginOtpMatch}
\land\operatorname{ClusterCompatibility}
\land\operatorname{OperationalAcceptance}
\]

Release plugin cuối cho RabbitMQ **4.2.x** được xây dựng cho RabbitMQ 4.2.0 với Erlang/OTP **26.2.5.15** theo release note. README mô tả **Erlang 26.2 trở lên** cho plugin release cuối, nhưng dải OTP hợp lệ của **RabbitMQ server cụ thể** mới là một ràng buộc độc lập. Một OTP quá mới/chưa hỗ trợ bởi broker cũng có thể khiến tổ hợp thất bại, dù plugin docs ghi “26.2+”.

Không suy rằng vì RabbitMQ CLI khởi động được thì mọi plugin third-party cùng build API đều dùng được. Mỗi release plugin nhắm tới **một RabbitMQ release series**, và thay đổi API nội bộ hoặc database schema có thể phá compatibility.

## 7. Checklist tương thích trước khi cài plugin

| Mục cần xác minh | Câu hỏi bắt buộc | Nếu FAIL |
| --- | --- | --- |
| **RabbitMQ version** | Cluster là 3.13/4.0/4.1/4.2 hay 4.3/4.4? | Không dùng binary plugin không hỗ trợ |
| **Plugin version** | Release tag có ghi hỗ trợ chính xác series broker? | Chọn cách khác hoặc pin release tương ứng |
| **Erlang/OTP** | OTP có nằm trong tập được broker và plugin release hỗ trợ? | Chỉnh môi trường trước deploy |
| **Mnesia/Khepri** | Metadata store hiện tại; plugin enable trước hay sau Khepri? | Không tự restart/disable khi còn pending |
| **Cluster nodes** | Từng node mà publisher có thể kết nối có plugin enabled? | Tách traffic/không deploy chưa đồng bộ |
| **Managed service** | Provider có cho thêm file `.ez`/enable plugin không? | Chọn native features hoặc scheduler |
| **Exchange type** | `x-delayed-message` đã được đăng ký trên node xử lý declaration/publish? | Deployment fail hoặc channel close |
| **Routing contract** | `x-delayed-type`, bindings, vhost, permissions đúng? | Message có thể unroutable khi delay hết |
| **Durability** | Mất một node có được phép mất delayed pending không? | Chọn replicated native queue/durable store |
| **Scheduling horizon** | Chỉ phút/giờ hay nhiều ngày/tháng? | Long-term scheduler nếu quá dài |
| **Backlog volume** | Sẽ giữ bao nhiêu delayed messages/payload bytes trên mỗi node? | Không dùng thiết kế không chịu được hundreds of thousands/millions |
| **Publisher semantics** | `mandatory` và publisher confirms được hiểu đúng trên delayed exchange chưa? | Không tuyên bố route guaranteed |
| **Security/ops** | Plugin source provenance, CVE/support/rollback được duyệt? | Không cho triển khai production |
| **Upgrade path** | Khi lên 4.3/4.4, pending plugin được drain/migrate thế nào? | Block upgrade hoặc chọn kiến trúc khác |

### Ví dụ kiểm tra node qua CLI

```bash
# Chạy trên từng node được phép publish, kiểm tra kết quả/versions.
rabbitmq-diagnostics status
rabbitmqctl cluster_status
rabbitmq-plugins list -e
rabbitmq-plugins directories -s

# Quan sát exchange type và topology trong vhost tương ứng:
rabbitmqctl list_exchanges -p / name type durable arguments
rabbitmqctl list_bindings -p / source_name destination_name routing_key
rabbitmqctl list_queues -p / name type durable messages_ready messages_unacknowledged
```

CLI trên chỉ **đọc trạng thái**, không tải/cài plugin. Các cột/cú pháp có thể thay đổi theo release; máy chạy công cụ có thể dùng alias hoặc package layout khác. `rabbitmq-plugins list -e` kiểm tra enabled plugins; **một node khác trong cluster có thể có trạng thái khác**, nên phải kiểm tra mọi node mà publisher có thể kết nối.

Đối với hệ thống trên Kubernetes, Docker, VM hoặc managed RabbitMQ, cần kiểm chứng **image tag, plugin file được đóng gói vào image, persistent volume, account permissions, Erlang/OTP runtime và rollout order**. Việc copy file `.ez` vào một pod đang chạy không bảo đảm các pod tái tạo sau autoscaling cũng có plugin.

## 8. Thử plugin cũ trên broker tương thích: chỉ trong lab

**Điều kiện:** broker thuộc release series mà plugin upstream tương ứng còn hỗ trợ (ví dụ RabbitMQ 4.2.x với plugin release 4.2.x), tài khoản có quyền quản trị plugin trên node được cấp phép và **không có delayed messages production đang chờ**. **Không chạy bước enable/disable này trên RabbitMQ 4.3/4.4**, cũng không coi đây là hướng dẫn bắt buộc cho mọi dự án.

Ví dụ thao tác do **nhân sự vận hành được ủy quyền** thực hiện sau khi kiểm tra binary:

```bash
# Tham khảo cách xác định plugin directory; không cần chạy nếu
# broker hiện tại không thuộc nhánh hỗ trợ plugin legacy.
rabbitmq-plugins directories -s

# Sau khi cài đúng binary plugin .ez được xác minh:
rabbitmq-plugins enable rabbitmq_delayed_message_exchange

# Kiểm tra đã enable trên node này:
rabbitmq-plugins list -e
```

Đây là các câu lệnh mô tả lifecycle; **không tự download binary từ nguồn ngẫu nhiên**, không bỏ qua quy trình supply-chain security và không chạy `rabbitmq-plugins disable` để “test” trên một node có delayed data quan trọng.

### Java Client: ví dụ `x-delayed-message` legacy

Chương trình sau dành **riêng cho lab có plugin tương thích**. Nó dùng tên exchange/queue có hậu tố riêng và chờ một message synthetic trong khoảng thời gian giới hạn.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

public final class LegacyDelayedExchangeLab {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        String suffix = UUID.randomUUID().toString().substring(0, 8);
        String exchange = "legacy.delay." + suffix;
        String queue = "legacy.delay.target." + suffix;
        String key = "remind";

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // Chỉ thành công khi exchange type do plugin đã đăng ký.
            Map<String, Object> exchangeArgs = new HashMap<>();
            exchangeArgs.put("x-delayed-type", "direct");
            channel.exchangeDeclare(
                    exchange, "x-delayed-message",
                    true, false, exchangeArgs);

            channel.queueDeclare(queue, true, false, false, null);
            channel.queueBind(queue, exchange, key);

            Map<String, Object> headers = new HashMap<>();
            headers.put("x-delay", Integer.valueOf(3_000));
            String eventId = "evt-legacy-" + suffix;
            byte[] body = ("{\"eventId\":\"" + eventId + "\"}")
                    .getBytes(StandardCharsets.UTF_8);

            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .messageId(eventId)
                            .contentType("application/json")
                            .deliveryMode(2)
                            .headers(headers)
                            .build();

            channel.confirmSelect();
            long started = System.nanoTime();

            // Legacy plugin KHÔNG hỗ trợ mandatory theo ý nghĩa
            // bảo đảm binding còn tồn tại ở thời điểm giao tương lai.
            channel.basicPublish(exchange, key, false, props, body);
            channel.waitForConfirmsOrDie(5_000L);

            GetResponse received = null;
            for (int n = 0; n < 50; n++) {
                received = channel.basicGet(queue, false);
                if (received != null) {
                    break;
                }
                Thread.sleep(200L);
            }

            if (received == null) {
                System.err.println(
                        "Not observed: inspect plugin, bindings, node, logs");
                // Không xóa exchange/queue ở đây: có thể vẫn đang chờ!
                return;
            }

            long elapsedMs =
                    (System.nanoTime() - started) / 1_000_000L;
            System.out.println("Received " + eventId
                    + " after " + elapsedMs + " ms");
            System.out.println("x-delay header="
                    + received.getProps().getHeaders().get("x-delay"));

            channel.basicAck(
                    received.getEnvelope().getDeliveryTag(), false);
            // Lab cleanup chỉ sau khi đã xử lý message synthetic.
            channel.queueDelete(queue);
            channel.exchangeDelete(exchange);
        }
    }
}
```

**Đọc đúng kết quả:**

1. `basicPublish` với `x-delay=3000` không chứng minh receiver sẽ chạy **đúng 3.000 ms**. Thời gian thực còn gồm timer scheduling, routing, queue delivery và polling.
2. `waitForConfirmsOrDie` không phải bằng chứng queue đích sẽ tồn tại **sau 3 giây**. Plugin chỉ thực hiện một lần routing về sau và **không hỗ trợ `mandatory` như exchange thường** trong trường hợp future routing.
3. Nếu exchange type `x-delayed-message` chưa được đăng ký, khai báo có thể đóng channel với lỗi broker. Không retry nóng tạo thêm exchanges cùng tên.
4. Nếu có exception giữa chừng, phải kiểm tra các topology lab còn sót; không làm cleanup mù có thể xóa delayed data đang chờ.
5. Ví dụ không thay thế transactional outbox, event ID idempotent, access controls và kiểm tra multi-node compatibility.

### Thử “route thay đổi khi đang chờ”

Trên vhost lab với một message delay dài hơn (ví dụ 15 giây), xuất bản message rồi **gỡ binding của queue test** trước khi hết delay. Sau đó quan sát:

- Message có route vào target nữa không?
- Publisher gốc có tự nhận `basic.return` vào lúc future routing fail không?
- Có cơ chế nào trong plugin lưu lại để tự retry routing không?

Theo README legacy, plugin chỉ thử route một lần ở thời điểm delay kết thúc và **không hỗ trợ mandatory semantics tương đương routing tức thì**. Vì vậy, cần một nguồn business event có thể replay nếu muốn phát hiện/hồi phục tình huống này.

## 9. Những semantics làm plugin legacy khó thay thế exchange thường

| Trường hợp | Exchange thông thường | Legacy delayed exchange |
| --- | --- | --- |
| Thời điểm routing | Ngay khi publish | Sau `x-delay` nếu delay dương |
| Có queue đích tại thời điểm publish | Có thể biết bằng `mandatory` và return | Chưa biết queue sẽ tồn tại sau delay |
| `mandatory` | Có ý nghĩa với routing tức thì | **Không được plugin hỗ trợ như lời hứa cho thời điểm tương lai** |
| Publisher confirm | Xác nhận publish theo broker/queue semantics | Không suy được future target đã lưu |
| Message storage khi chờ | Queue đã được route có thể durable/replicated | Plugin lưu **Mnesia node-local** trước khi route |
| Bảo vệ node failure | Phụ thuộc queue type (quorum có replication) | Chưa có replication giữa nodes cho delayed pending |
| Giới hạn delayed backlog | Giới hạn queue depth/bytes cụ thể | Plugin legacy không thích hợp hàng trăm nghìn/hàng triệu delayed |
| Xem/purge một message đang chờ | Có queue management API tùy loại queue | Không có khả năng vận hành tương đương queue thông thường |
| Disable plugin | Không liên quan tới exchange core | **Delayed messages chưa giao có thể mất** |
| Upgrade 4.3/4.4 | Core broker tiếp tục hỗ trợ các exchange chuẩn | Không có compatibility upstream cho plugin cũ |

Một exchange legacy có thể **nhận publish và confirm ở thời điểm hiện tại**, nhưng việc đích nhận tương lai phụ thuộc **bindings/topology và node plugin** tại lúc timer kích hoạt. Đó là lý do không dùng confirm ACK ban đầu để đánh dấu nghiệp vụ `DELIVERED_TO_CONSUMER`.

## 10. Spring AMQP legacy: `setDelayed(true)` và `setDelay(...)`

Các phiên bản Spring AMQP trước khi có native support có API cho delayed-message plugin:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class LegacySpringDelayTopology {

    @Bean
    DirectExchange legacyDelayExchange() {
        DirectExchange exchange =
                new DirectExchange("legacy.spring.delay", true, false);
        exchange.setDelayed(true);
        // RabbitAdmin khai báo thành x-delayed-message
        // và x-delayed-type=direct (khi plugin đã có).
        return exchange;
    }

    @Bean
    Queue legacyDelayQueue() {
        return new Queue("legacy.spring.target", true);
    }

    @Bean
    Binding legacyDelayBinding(
            DirectExchange legacyDelayExchange,
            Queue legacyDelayQueue) {
        return BindingBuilder.bind(legacyDelayQueue)
                .to(legacyDelayExchange)
                .with("remind");
    }
}
```

Gửi message trì hoãn:

```java
import java.nio.charset.StandardCharsets;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class LegacySpringDelayPublisher {
    private final RabbitTemplate rabbitTemplate;

    public LegacySpringDelayPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void scheduleReminder(String eventId) {
        byte[] body = ("{\"eventId\":\"" + eventId + "\"}")
                .getBytes(StandardCharsets.UTF_8);

        rabbitTemplate.convertAndSend(
                "legacy.spring.delay", "remind", body, message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    message.getMessageProperties().setContentType(
                            "application/json");
                    message.getMessageProperties().setDelay(15_000);
                    return message;
                });
    }
}
```

**Giới hạn:** ví dụ phụ thuộc plugin legacy trên broker tương thích. `setDelayed(true)` không tự cài plugin. `setDelay(15000)` đặt **`x-delay` (relative delay)**, không phải `x-opt-delivery-time`. Với Spring AMQP **4.2.0**, API dành cho plugin cũ được **deprecated for removal** theo [thông báo phát hành 19/11/2026](https://spring.io/blog/2026/11/19/spring-amqp-4-2-0-available/). Không dùng nó làm lựa chọn dài hạn cho dự án Spring mới.

Spring `RabbitTemplate` và `RabbitAdmin` có thể khởi chạy nhiều instance; nếu broker không có delayed exchange type, topology declaration có thể thất bại trong lúc khởi động. Cần feature-flag riêng cho từng môi trường, kiểm tra plugin availability **trước khi deploy** và không để một pod tự khai báo exchange khác type so với pod còn lại.

## 11. RabbitMQ 4.4+: native delayed messages trên quorum queue

Từ RabbitMQ **4.4**, publisher có thể đặt header **`x-opt-delivery-time`** bằng **Unix timestamp tuyệt đối theo mili-giây**. Message được **route và replicate vào quorum queue ngay khi publish**, nhưng chỉ **trở thành available cho consumer tại hoặc sau deadline**. Đây là thay đổi kiến trúc quan trọng:

```mermaid
sequenceDiagram
    participant P as Producer
    participant E as Direct Exchange
    participant Q as Quorum Queue (RabbitMQ 4.4+)
    participant C as Consumer
    P->>E: Publish header x-opt-delivery-time=T
    E->>Q: Route ngay
    Q->>Q: Replicate và giữ dưới trạng thái delayed
    Q-->>P: Publisher confirm sau khi safely replicated
    Note over Q,C: Trước T: không available cho consumer
    Note over Q: T đến, message eligible
    Q->>C: Deliver khi consumer credit/scheduling phù hợp
```

**Không có bước plugin republish tới queue trong tương lai.** Do binding được xét ngay khi publish và quorum queue xác nhận dữ liệu sau replication, kiến trúc này có đường data safety rõ hơn và ít phụ thuộc topology tương lai hơn legacy delayed exchange. Tuy nhiên:

- Producer vẫn cần publisher confirms/returns và retry cho trạng thái **UNKNOWN**.
- Message **có thể được giao sau T**, không bảo đảm thực hiện chính xác tại T.
- Nếu queue target bị delete/purge, consumer ACK sai hoặc app bỏ qua deadline, native delay không tự sửa được.
- **Delayed messages tính vào queue length limits** và có thể được hiển thị trong cột Delayed của Management UI.
- Tính năng native là **đặc tính của quorum queue**; classic target không tự có delayed behavior tương đương.
- Với exchange route tới nhiều queues, phải **kiểm tra queue type của mọi đích** và hợp đồng mỗi subscriber. Không cho rằng một classic queue khác cũng trì hoãn như quorum queue.

### Java Client AMQP 0-9-1: native `x-opt-delivery-time`

Ví dụ chạy trên **RabbitMQ 4.4+**, không yêu cầu `rabbitmq_delayed_message_exchange`:

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;

public final class NativeQuorumDelayLab {

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        String id = UUID.randomUUID().toString().substring(0, 8);
        String exchange = "native.delay.exchange." + id;
        String queue = "native.delay.quorum." + id;
        String key = "remind";

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                    exchange, BuiltinExchangeType.DIRECT, true);
            Map<String, Object> queueArgs = new HashMap<>();
            queueArgs.put("x-queue-type", "quorum");
            channel.queueDeclare(
                    queue, true, false, false, queueArgs);
            channel.queueBind(queue, exchange, key);

            long deliverAt = Instant.now()
                    .plusSeconds(5).toEpochMilli();
            Map<String, Object> headers = new HashMap<>();
            // AMQP 0-9-1 field-table long: Java Long (không phải String).
            headers.put("x-opt-delivery-time", Long.valueOf(deliverAt));

            String eventId = "evt-native-" + id;
            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .messageId(eventId)
                            .deliveryMode(2)
                            .contentType("application/json")
                            .headers(headers)
                            .build();

            byte[] body = ("{\"eventId\":\"" + eventId + "\"}")
                    .getBytes(StandardCharsets.UTF_8);
            AtomicBoolean returned = new AtomicBoolean(false);
            channel.addReturnListener(
                    (replyCode, replyText, ex, routingKey,
                     p, bytes) -> returned.set(true));
            channel.confirmSelect();

            channel.basicPublish(
                    exchange, key, true, props, body);
            channel.waitForConfirmsOrDie(10_000L);
            if (returned.get()) {
                throw new IllegalStateException(
                        "Unroutable at initial publish");
            }

            System.out.println(
                    "Broker confirmed; delivery deadline=" + deliverAt);

            // Không đọc trước hạn để "bắt ép" message ra ngoài.
            GetResponse delivered = null;
            for (int i = 0; i < 80; i++) {
                delivered = channel.basicGet(queue, false);
                if (delivered != null) {
                    break;
                }
                Thread.sleep(250L);
            }

            if (delivered == null) {
                System.err.println(
                        "No delivery observed: inspect 4.4+, quorum, logs");
                // Không xóa queue có event chưa điều tra!
                return;
            }

            System.out.println(
                    "Delivered at " + Instant.now()
                    + ", messageId=" + delivered.getProps().getMessageId());
            channel.basicAck(
                    delivered.getEnvelope().getDeliveryTag(), false);

            // Chỉ cleanup topology synthetic sau khi đã ACK.
            channel.queueDelete(queue);
            channel.exchangeDelete(exchange);
        }
    }
}
```

**Điểm so sánh với legacy code:**

| Legacy plugin | Native quorum 4.4+ |
| --- | --- |
| Exchange type `x-delayed-message` | Exchange chuẩn `direct` |
| Header `x-delay=5000` **relative** | Header `x-opt-delivery-time=epochMillis` **absolute** |
| Bản chờ nằm ở Mnesia trên node plugin | Bản chờ nằm trong quorum queue |
| Route sau timer | Route ngay, chỉ trì hoãn **delivery** |
| `mandatory` không có cam kết cho future route | `mandatory`/return có ý nghĩa ở thời điểm route ban đầu |
| Disable plugin có thể mất pending | Không có plugin để disable |
| Không tự có quorum replication cho pending | Quorum replication bảo vệ bản đã được xác nhận |

### Thời gian tuyệt đối cần kỷ luật đồng hồ

Với `x-opt-delivery-time`, giá trị là mốc Unix time milliseconds. Publisher, broker và consumer cần được đồng bộ giờ hợp lý bằng cơ chế vận hành; nếu đồng hồ publisher lệch 10 phút, message sẽ được trì hoãn sai 10 phút. Cần tách **business deadline** (`expiresAt`) khỏi **earliest delivery time** (`deliverAt`): một thông điệp được giao muộn nhưng đã quá business deadline vẫn phải được ứng dụng xác minh trước side effect.

Nếu cần “nhắc khách hàng sau 15 phút trừ khi đơn đã thanh toán”, delivery được hẹn không đủ để tự hủy công việc. Consumer vẫn phải đọc trạng thái đơn hàng và bỏ qua công việc khi không còn hợp lệ.

## 12. Spring AMQP 4.2+: `setDeliveryTime(Instant)` cho native delay

Spring AMQP **4.2.0** (19/11/2026) đưa vào API `MessageProperties.setDeliveryTime(Instant)` và `setDeliveryTime(long)`, phát header `x-opt-delivery-time` để dùng với RabbitMQ 4.4+ quorum queues. **Không cần** `DirectExchange.setDelayed(true)` cho native delayed messages.

Ví dụ publisher Spring cho một exchange chuẩn đã được provision và route **chỉ vào quorum queue phù hợp**:

```java
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.time.temporal.ChronoUnit;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public final class NativeSpringReminderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public NativeSpringReminderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishReminder(String eventId) {
        Instant readyAt = Instant.now().plus(15, ChronoUnit.MINUTES);
        byte[] body = ("{\"eventId\":\"" + eventId + "\"}")
                .getBytes(StandardCharsets.UTF_8);

        rabbitTemplate.convertAndSend(
                "orders.events", "orders.remind", body, message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    message.getMessageProperties()
                            .setContentType("application/json");
                    message.getMessageProperties()
                            .setDeliveryTime(readyAt);
                    return message;
                });
    }
}
```

**Yêu cầu kết hợp:** Spring AMQP 4.2+ API mới **và** RabbitMQ 4.4+ quorum destination. Trong Spring AMQP 4.1 trở xuống, `setDeliveryTime` có thể chưa tồn tại; RabbitMQ 4.2/4.3 không có tính năng native delayed message tương đương. Code cần được biên dịch/test với dependencies thực tế thay vì sao chép một method mà chưa kiểm tra version.

Với sản phẩm cần độ tin cậy cao, bổ sung `RabbitTemplate` correlated publisher confirms/returns, transactional outbox, event ID/idempotency, retention và giám sát. `convertAndSend` trả về bình thường **không tự chứng minh business event sẽ được consumer xử lý**.

### Cấu hình native exchange/queue ở Spring

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class NativeReminderTopology {

    @Bean
    DirectExchange nativeReminderExchange() {
        // Không setDelayed(true): dùng exchange chuẩn.
        return new DirectExchange("orders.events", true, false);
    }

    @Bean
    Queue nativeReminderQueue() {
        return QueueBuilder.durable("orders.reminders")
                .quorum()
                .build();
    }

    @Bean
    Binding nativeReminderBinding(
            @Qualifier("nativeReminderExchange") DirectExchange exchange,
            @Qualifier("nativeReminderQueue") Queue queue) {
        return BindingBuilder.bind(queue)
                .to(exchange)
                .with("orders.remind");
    }
}
```

Các bean là ví dụ topology **cho một vhost lab hoặc topology mới**. Nếu `orders.events` đang là topic exchange, redeclare thành direct exchange sẽ gây `PRECONDITION_FAILED`; phải dùng exchange type thực tế hoặc đặt tên exchange riêng. Nếu `orders.reminders` đã tồn tại kiểu classic, thêm `.quorum()` vào code **không chuyển đổi queue đã tồn tại**; cần migration dữ liệu và policy đúng.

## 13. RabbitMQ 4.3+: native delayed retry là một tính năng khác

Từ RabbitMQ **4.3**, quorum queues có **delayed retry** để giảm vòng lặp requeue nóng khi consumer xử lý message thất bại. Nó **không phải** một plugin cài thêm và không cần dùng `x-delayed-message` exchange.

Với queue bật delayed retry, broker giữ message đã được return ở trạng thái trì hoãn rồi giao lại theo policy. Backoff cơ bản là **tuyến tính**:

\[
\operatorname{delay} =
\min(\operatorname{minDelay}\times \operatorname{deliveryCount},
\operatorname{maxDelay})
\]

Ví dụ `minDelay=1000 ms` và `maxDelay=30000 ms`: các lần return có `delivery-count` tăng phù hợp có thể được delay 1 s, 2 s, 3 s… đến trần 30 s. **Đừng gọi đây là exponential backoff**. Xem [Quorum Queues — Delayed Retry](https://www.rabbitmq.com/docs/quorum-queues#delayed-retry).

### Chọn loại retry là một phần của tính tương thích

| `delayed-retry-type` | Ý nghĩa | Ghi chú |
| --- | --- | --- |
| `disabled` | Không áp delayed retry | Mặc định |
| `all` | Delay tất cả message được return | Phù hợp để tránh hot loop phổ biến |
| `failed` | Delay những message return có tăng `delivery-count` | Liên quan lỗi thực sự, ví dụ reject/failure |
| `returned` | Delay những message return không tăng `delivery-count` | Có thể bao gồm explicit nack trong 4.3+ |

Policy keys: `delayed-retry-type`, `delayed-retry-min`, `delayed-retry-max`. Queue declaration arguments tương ứng có prefix `x-`: `x-delayed-retry-type`, `x-delayed-retry-min`, `x-delayed-retry-max`.

Ví dụ chính sách **dành cho quorum queue lab** trên RabbitMQ 4.3+:

```bash
rabbitmqctl set_policy -p / lab_native_retry \
  '^native\.retry\.work$' \
  '{"delayed-retry-type":"all","delayed-retry-min":1000,"delayed-retry-max":30000}' \
  --priority 10 \
  --apply-to quorum_queues
```

Đây là **policy**, không tự tạo queue, không chuyển classic queue thành quorum và không thay thế retry budget nghiệp vụ. Hãy tạo queue nguồn kiểu quorum trong vhost lab trước và kiểm tra chính sách thực sự có hiệu lực.

### Điểm đặc biệt khi nâng 4.2 → 4.3: `basic.nack`

RabbitMQ 4.3 thay đổi cách đếm unsuccessful deliveries của quorum queue:

- Trước 4.3, requeue bằng `basic.nack` có thể làm tăng bộ đếm dùng cho delivery limit.
- Từ 4.3, explicit `basic.nack` không còn làm tăng `delivery-count` theo logic mới; `basic.reject` biểu thị một failure và có thể tăng delivery count.
- Vì vậy, ứng dụng **dựa vào delivery limit để tự động dead-letter sau N lần `basic.nack(requeue=true)`** có thể không còn hoạt động như kỳ vọng; message có thể được giao lại lâu hơn hoặc vô hạn.
- `delayed-retry-type=all` giúp áp dụng độ trễ cho các returns, nhưng **không tự tạo một max business attempts**. Vẫn cần phân loại lỗi và quarantine.

Xem phần [Poison Message Handling của Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues#poison-message-handling). Đây là ví dụ điển hình của **compatibility không chỉ nằm ở việc code có compile hay không, mà nằm ở ngữ nghĩa broker khi nâng cấp**.

### 4.3 delayed retry khác 4.4 delayed message thế nào?

```text
RabbitMQ 4.3 / delayed retry:
    Consumer nhận event -> xử lý lỗi -> return delivery
    Quorum queue giữ và trì hoãn redelivery theo retry policy.

RabbitMQ 4.4 / delayed message:
    Producer publish một message mới với x-opt-delivery-time.
    Quorum queue nhận và replicate ngay, nhưng chỉ cho consumer
    nhận message từ mốc thời gian tương lai.
```

Không nên dùng `x-opt-delivery-time` của **publisher delayed message** như phép thay thế trực tiếp cho **consumer retry outcome**; chúng có hai vòng đời và hợp đồng khác nhau. Trong RabbitMQ 4.4, một consumer dùng **AMQP 1.0** còn có thể cung cấp thời điểm delivery tường minh khi settle với `modified` outcome; việc này cần protocol/library hỗ trợ tương ứng, không phải tự xuất hiện ở Java Client AMQP 0-9-1.

## 14. TTL + DLX vẫn là phương án thay thế, nhưng không hoàn toàn tương đương

TTL + dead-lettering là mô hình lâu đời:

```mermaid
flowchart LR
    P["Publisher"] --> W[("Work queue")]
    W -->|"Transient failure -> dead-letter"| RE["Retry exchange"]
    RE --> R[("Retry queue / TTL=30s")]
    R -->|"Expired -> DLX route"| W
    W -->|"Quá retry budget"| D[("Quarantine / DLQ")]
```

Nếu cần delay 30 giây, một retry queue có `x-message-ttl=30000` có thể giữ message chờ rồi dead-letter về work queue. Không cần plugin `x-delayed-message`, và retry queue có thể được thiết kế bền vững/replicated. Tuy nhiên:

- Dead-letter mặc định có **rủi ro mất dữ liệu** khi republish không được target xác nhận.
- Nếu dùng source quorum queue, cần đánh giá điều kiện `dead-letter-strategy=at-least-once`, `overflow=reject-publish` và target health theo RabbitMQ release.
- TTL expiration/cleanup có thể **trễ**; nhiều per-message TTL khác nhau trong cùng queue có thể gặp head-of-line effects.
- Mỗi chặng DLX cần binding/routing chính xác; sửa binding sau khi một message đã bị discard không tự khôi phục message.
- Một retry cycle có thể chạy vô hạn nếu không có **attempt budget**.
- Retry message V2 có thể quay về sau V3; nếu cần strict per-key ordering, phải có version gate hoặc pause/reconcile.

**Ưu điểm so với legacy plugin:** queue chờ có cơ chế quản trị, metrics, policy retention và tùy queue type có replication tốt hơn; không phụ thuộc một delayed Mnesia table node-local. **Nhược điểm:** thêm topology và dead-letter transfers, cần đánh giá ordering và reliability ở cả đường đi lẫn đường về.

## 15. Durable scheduler khi lịch là dữ liệu nghiệp vụ quan trọng

Đối với job đặt lịch **ngày, tuần, tháng**, cần huỷ/đổi lịch theo order ID, hoặc có hợp đồng audit chặt, một durable scheduler DB thường phù hợp hơn plugin legacy.

Ví dụ schema minh họa:

```sql
CREATE TABLE scheduled_jobs (
    job_id           VARCHAR(100) PRIMARY KEY,
    event_id         VARCHAR(100) NOT NULL,
    aggregate_id     VARCHAR(100) NOT NULL,
    execute_after    TIMESTAMP NOT NULL,
    business_deadline TIMESTAMP NULL,
    status           VARCHAR(30) NOT NULL,
    attempt_count    INTEGER NOT NULL DEFAULT 0,
    next_attempt_at  TIMESTAMP NULL,
    locked_until     TIMESTAMP NULL,
    updated_at       TIMESTAMP NOT NULL
);

CREATE UNIQUE INDEX scheduled_jobs_event_unique
    ON scheduled_jobs (event_id);
```

Database/scheduler flow:

```text
Business transaction:
  COMMIT business state + scheduled_jobs(eventId, executeAfter)

Scheduler worker:
  claim jobs where executeAfter <= now AND status=READY
  with lease/fencing to prevent two workers owning same job
  verify businessDeadline, cancellation, latest business state
  publish with publisher confirms/returns
  set state CONFIRMED / RETRY_WAIT / UNKNOWN accordingly

Consumer:
  process idempotently using (subscriber, eventId)
  ACK only after business commit
```

**Đây là kiến trúc mẫu, không phải SQL transaction hoàn chỉnh.** Cần thiết kế DB locks, unique constraints, lease expiry, timezone UTC, cleanup policy và việc atomically lưu event/job trong cùng transaction. Sau publisher confirm UNKNOWN, scheduler có thể retry cùng event ID → **duplicate delivery hợp lệ**, phải có consumer idempotency.

Durable scheduler thêm thành phần vận hành, nhưng cung cấp khả năng **tìm job, hủy/đổi lịch, replay và lập báo cáo** rõ hơn so với node-local delayed plugin. Những thứ đó có thể quan trọng hơn tiết kiệm vài queue hoặc một đoạn code.

## 16. Ma trận lựa chọn thực tế

| Hợp đồng/điều kiện | Legacy `x-delayed-message` | Native quorum 4.4+ | Native retry 4.3+ | TTL + DLX | Durable scheduler |
| --- | --- | --- | --- | --- | --- |
| Producer hẹn giao trong phút/giờ | Có trên broker cũ tương thích | **Phù hợp** | Không phải bài toán chính | Có thể, nhưng thêm chặng | Có |
| Consumer xử lý lỗi cần cooldown | Có nếu republish theo thiết kế | Có thể tạo attempt mới, nhưng không phải retry policy | **Phù hợp** | Phù hợp nếu thiết kế đủ | Phù hợp |
| Bảo toàn delayed pending qua mất một node | **Không đảm bảo** | Quorum replication | Quorum replication | Tùy queue type/DLX strategy | Tùy DB HA |
| Tương thích RabbitMQ 4.4 OSS | **Không** với upstream plugin cũ | **Có** | **Có** | Có | Có |
| Không cài third-party plugin | Không | Có | Có | Có | Có |
| Cần hủy/sửa lịch từng business ID | Không có native scheduler API phù hợp | Cần design bổ sung | Không phải use case này | Khó quản trị | **Phù hợp** |
| Nhiều tháng/năm | Không được khuyến nghị | Cần xem retention/limits, không mặc nhiên là scheduler năm dài | Không | Không khuyến nghị tùy ý | **Phù hợp** |
| Dễ xem queue depth/delayed state | Hạn chế | Delayed column của quorum queue | Có monitoring native | Có queue riêng | Có bảng job |
| Multi-tenant fairness/quotas | Cần tự thiết kế | Cần thiết kế | Cần thiết kế | Cần thiết kế | Có thể quản lý ở scheduler |
| Phụ thuộc client `x-delay` | Có | Không | Không | Không | Không |

**Quy tắc khởi đầu:**

1. **RabbitMQ 4.4+, quorum queue, publisher-scheduled delay:** ưu tiên **native `x-opt-delivery-time`**.
2. **RabbitMQ 4.3+, quorum queue, consumer failures:** xem **native delayed retry** trước.
3. **Broker cũ hoặc cần retry qua queue độc lập:** TTL + DLX với reliability review, hoặc scheduler.
4. **Job cần giữ lâu/hủy/sửa lịch/đối soát:** dùng durable scheduler dù broker đã có native delay.
5. **Hệ thống legacy còn dùng plugin:** xem đó là technical debt cần migration plan; không bật plugin cũ trên cụm 4.3/4.4.

Không có một cơ chế phù hợp mọi hệ thống. Một trò chơi hoặc cache notification có thể chấp nhận mất một số delayed messages, trong khi payment reservation timeout hay legal notification có thể **không cho phép**. Hãy viết SLO về **khả năng không mất, giao không sớm, giao trễ cho phép bao nhiêu, và duplicate handling** trước khi chọn plugin.

## 17. Rollout plugin: khi buộc phải duy trì legacy

Nếu đang duy trì RabbitMQ 4.2.x và không thể nâng cấp ngay, checklist triển khai tối thiểu:

1. **Pin broker image tag, Erlang/OTP và plugin release chính xác** trên toàn bộ môi trường.
2. Lấy binary từ release upstream đã được kiểm tra checksum/signature và security approval; không cài bản build không rõ nguồn.
3. Dùng **một môi trường thử nghiệm cùng loại cluster/schema store** để kiểm tra plugin activation, exchange declaration và mã Java/Spring.
4. Triển khai enable trên **từng node được phép nhận publish**, kiểm tra trạng thái enabled và node startup logs trước khi điều hướng traffic.
5. Kiểm tra cùng một exchange declaration **không bị khai báo khác type/arguments** từ hai phiên bản service.
6. Thực hiện synthetic publish có `x-delay` ở từng node; xác minh thời điểm giao, routing và consumer idempotency.
7. Kiểm tra mất TCP, graceful restart, **node mất disk** và failure của future binding trên lab.
8. Kiểm tra bất kỳ thay đổi Khepri/Mnesia nào cùng plugin lifecycle có thể làm mất pending.
9. Đặt giới hạn lưu message/bytes, scheduling horizon và theo dõi event age ở **ứng dụng**, vì plugin không cung cấp queue management tương đương.
10. Có kế hoạch upgrade/cutover sang native 4.4 hoặc scheduler; **không để phụ thuộc này tồn tại vô hạn trong roadmap**.

### Tại sao không enable plugin ở một node rồi cho load balancer chạy mọi node?

Nếu service publish qua một node có `x-delayed-message` type nhưng một node khác **không có plugin**, kết quả có thể khác nhau hoặc declaration/publish bị broker từ chối. Hệ thống có thể chạy “ổn” vài phút rồi lỗi khi load balancer đưa connection đến node khác. Thêm health check chỉ kiểm tra TCP/5672 là **không đủ** để chứng minh plugin capability đồng đều.

## 18. Migration an toàn từ plugin cũ sang native delayed messages

Thay đổi không chỉ là thay tên header:

```text
Legacy:
  Producer -> x-delayed-message exchange
    -> Mnesia node-local pending
    -> sau delay mới route tới target queue

Native RabbitMQ 4.4+:
  Producer -> exchange chuẩn
    -> route và replicate ngay vào quorum queue
    -> đến delivery time mới available cho consumer
```

Vì storage, routing time và semantics khác nhau, **đừng đổi plugin exchange thành regular exchange với cùng tên rồi rolling restart**. Exchange type/arguments bất tương thích có thể gây lỗi declaration `PRECONDITION_FAILED`, và delayed messages cũ còn pending sẽ không tự được chuyển.

### Phương án cutover có cửa sổ đóng băng ngắn

1. **Liệt kê event types** còn dùng `x-delay`, scheduling horizon, retention, business deadlines và nguồn replay/outbox.
2. **Thêm event ID/scheduled ID bền vững** vào nguồn producer nếu chưa có; xác định ai chịu trách nhiệm đối soát event chưa giao.
3. **Provision topology mới**: exchange chuẩn và target quorum queue trên RabbitMQ 4.4+; bảo đảm đúng routing keys, permissions, publishers/consumers compatibility.
4. **Dừng tạo delayed messages mới vào plugin** trong một thời điểm cutover đã xác định; ghi watermark và lưu event mới vào outbox/scheduler trong thời gian dừng.
5. **Drain những delayed messages cũ** trong plugin trên broker cũ. Tối thiểu phải chờ hết scheduling horizon dài nhất cộng dư địa cho node restart/queue backlog, nhưng **chờ thời gian đơn thuần không đủ**: cần đối soát danh sách scheduled event IDs với business outcomes.
6. **Đối soát mọi job** từ nguồn dự kiến tới consumer DB/quarantine, xử lý duplicate hoặc UNKNOWN. Plugin không có API đầy đủ tương đương queue để liệt kê và dọn chọn lọc từng pending.
7. **Mở publisher mới với header `x-opt-delivery-time`** và chỉ route tới quorum queues. Không cho cùng event vừa đi legacy vừa đi native mà không có dedup.
8. **Theo dõi delayed counts, publisher confirms, latency và business completion** khi mở traffic từng phần.
9. **Chỉ disable/loại plugin khi đã có bằng chứng không còn delayed pending cần giữ**. Nếu không thể chứng minh, cần backup/replay strategy và quyết định rủi ro của owner dữ liệu.
10. **Không dùng rollback tùy tiện về broker major version cũ** sau khi hệ thống đã ghi metadata/dữ liệu theo release mới. Rollback phải theo hướng dẫn nâng cấp/khôi phục chính thức.

Nếu business có hàng triệu jobs delay nhiều ngày và không có registry/outbox để đối soát, **việc nâng cấp có rủi ro mất dữ liệu lịch**, không nên coi “đợi vài phút” là đủ. Cần thiết kế một **migration ledger** và các phép kiểm reconciliation trước cutover.

### Migrate mã Spring

| Trước | Sau |
| --- | --- |
| `DirectExchange.setDelayed(true)` | Direct/topic exchange chuẩn, không bật delayed |
| `MessageProperties.setDelay(15000)` | `setDeliveryTime(Instant)` trên Spring AMQP 4.2+ |
| Header `x-delay=15000` | `x-opt-delivery-time=Unix milliseconds` |
| Routing tới queue sau delay | Route ngay vào quorum queue |
| Plugin file trong broker image | Không yêu cầu plugin |
| Không có native delayed queue visibility | Management delayed count trên quorum queue |

Nếu event được gửi qua AMQP 0-9-1 Java Client, phải dùng Java `Long` trong field-table header `x-opt-delivery-time`; nếu dùng AMQP 1.0, sử dụng **message annotation** tương ứng. Cần có integration tests trên **đúng RabbitMQ release** vì method/annotation có thể tồn tại ở client nhưng broker cũ không hiểu như mong đợi.

## 19. Rollback và những thao tác nguy hiểm

| Thao tác | Có thể gây hậu quả gì? | Quy tắc an toàn |
| --- | --- | --- |
| `rabbitmq-plugins disable` khi còn pending | **Mất delayed messages legacy chưa giao** | Không disable trước khi drain/đối soát |
| Delete exchange legacy khi timer còn pending | Future routing không còn hợp lệ; nguy cơ mất | Chỉ xóa sau migration verified |
| Rolling broker upgrade 4.2→4.3 mà không migration | Plugin Mnesia cũ không tương thích | Block upgrade, drain/migrate sang native/TTL/scheduler |
| Mất node/disk chứa pending | Mnesia node-local mất dữ liệu | Chọn replicated mechanism hoặc durable source |
| Chuyển classic target → quorum bằng redeclare | Channel close `406 PRECONDITION_FAILED` | Tạo queue mới, migration có kiểm soát |
| Dùng `setDeliveryTime` nhưng target classic | Không có native delayed delivery tương đương | Kiểm tra target queue type |
| Dùng `setDelay` trên 4.4 không có plugin | Không tạo delay bằng magic header | Chuyển API native rõ ràng |
| Cho publisher cũ/mới phát cùng event | Trùng hoặc đảo thứ tự | Event ID ổn định, fencing/feature flag và idempotency |
| Tắt node có pending để thử HA trên production | Có thể mất dữ liệu không thể phục hồi | Chỉ failure injection trên cluster lab |

Một “rollback” an toàn không phải cứ disable plugin cho broker khởi động lại được. Nếu delayed data là **business obligation**, phải chứng minh kết quả cuối hoặc còn khả năng replay trước khi thay đổi cấu hình hủy bỏ storage cũ.

## 20. Monitoring: đo công việc hẹn giờ, không chỉ queue depth

| Metric/tín hiệu | Nguồn | Ý nghĩa |
| --- | --- | --- |
| `scheduled_jobs_pending` | Ứng dụng/scheduler | Số business obligations đang chờ |
| `scheduled_job_oldest_age_seconds` | Ứng dụng | Job quá hạn hoặc bị kẹt |
| `scheduled_delivery_lag_seconds` | Subscriber | `actualDeliveryAt - deliverAt`; xem p50/p95/p99 |
| `scheduled_publish_confirm_seconds` | Publisher | Latency của publisher confirms |
| `scheduled_unknown_attempts_total` | Outbox | Số lần publish chưa biết chắc kết quả |
| `scheduled_business_completion_total` | Subscriber DB | Số obligations đã hoàn tất thật |
| `scheduled_duplicate_effect_total` | Subscriber DB | Phải bằng 0 với idempotency đúng |
| Delayed count trên quorum queue | RabbitMQ 4.4+/Management UI | Message đang chờ native delivery time |
| Delayed retry count | RabbitMQ 4.3+/Management UI | Message đang cooldown sau return |
| `legacy_plugin_pending_estimate` | App registry/custom metrics | Không có queue-like pending list hoàn chỉnh |
| Node plugin enabled/health | RabbitMQ | Khác biệt khả năng giữa các nodes |
| Disk/memory alarm, queue limits | RabbitMQ | Tác động của backlog/trì hoãn |

Các tên metrics có prefix `scheduled_` hoặc `legacy_` là **đề xuất cho ứng dụng**, không mặc nhiên tồn tại trong exporter RabbitMQ. Với legacy plugin, `messages_ready=0` trên target queue **không phải** bằng chứng không còn delayed messages: chúng đang nằm ở plugin storage trước khi routing.

Một SLI quan trọng là độ trễ sau hạn:

\[
\operatorname{deliveryLateness} =
\max(0,\operatorname{observedAt}-\operatorname{requestedDeliveryAt})
\]

Với mỗi cohort scheduled event IDs, tính tỷ lệ đã **hoàn tất nghiệp vụ**:

\[
\operatorname{completionRate} =
\frac{\#\text{IDs đã xử lý/giải quyết hợp lệ}}
{\#\text{IDs đã đến hạn cần được giải quyết}}
\]

Đừng nhầm **scheduled delivery** với **business completion**: broker có thể giao đúng lúc nhưng service đích lỗi nhiều phút. Nếu hệ thống không có event registry/processed-event DB để tính completion, một queue depth bằng 0 không chứng minh không mất dữ liệu.

### Dấu hiệu cần cảnh báo

- Một node có publisher connections nhưng plugin bị disabled/missing.
- Broker đã nâng lên 4.3+ trong khi deployment vẫn khai báo `x-delayed-message`.
- Node/disk đang giữ pending legacy bị lỗi hoặc restart bất thường.
- Event quá `deliverAt` nhưng vẫn chưa có kết quả nghiệp vụ sau ngưỡng SLO.
- Publisher confirm NACK/UNKNOWN tăng hoặc khai báo exchange bị lỗi.
- Binding/queue đích đổi trong lúc còn legacy delayed messages.
- Quorum delayed count tăng đến queue limits hay tài nguyên broker thiếu.
- Spring pods khác nhau gửi `x-delay` và `x-opt-delivery-time` cho cùng event type.

Nhãn metrics nên là nhóm hữu hạn như `service`, `queue_class`, `routing_version`, `broker_release` và `status`. Không đặt `eventId`, email hoặc thông tin khách hàng làm Prometheus label vì cardinality và dữ liệu nhạy cảm.

## 21. Runbook: message trễ/mất hoặc broker từ chối exchange

### A. `x-delayed-message` không được broker nhận diện

1. Xác minh **RabbitMQ release** và Erlang/OTP đang chạy.
2. Nếu là 4.3/4.4, **không copy upstream plugin 4.2 vào broker mới**. Chọn native delay/retry, TTL+DLX hoặc scheduler.
3. Với broker 4.0–4.2 legacy, kiểm tra plugin release tương ứng, enabled state **trên từng node** và startup logs.
4. Kiểm tra Mnesia/Khepri cùng thứ tự enable plugin; không disable/re-enable khi còn pending chưa đối soát.
5. Đối chiếu exchange type và arguments thực tế; redeclare khác type có thể gây `PRECONDITION_FAILED` và channel close.
6. Sửa trong staging trước khi mở lại production traffic.

### B. Publisher nhận confirm nhưng không thấy message sau delay

1. Ghi `eventId`, node nhận publisher connection, thời điểm gửi, `x-delay` hoặc `deliverAt`.
2. Nếu là **legacy plugin**, kiểm tra message đã đến thời điểm plugin routing chưa, binding có tồn tại lúc đó không, node chứa Mnesia delayed data có còn nguyên không.
3. Nếu là **native 4.4**, kiểm tra quorum queue, loại/giá trị `x-opt-delivery-time`, clock synchronization và queue delayed count.
4. Kiểm tra target consumer có ACK rất nhanh làm queue depth 0 không.
5. Kiểm tra business DB/processed event marker, không suy kết quả từ queue depth.
6. Phân loại `NOT_DUE`, `IN_QUEUE_DELAYED`, `PROCESSED`, `UNKNOWN`, `REPLAYABLE`, `UNRECOVERABLE` bằng chứng cứ.
7. Khi replay, dùng **event ID cũ, attempt ID mới** và consumer idempotent.

### C. Native delayed retry 4.3+ vẫn chạy hot loop

1. Queue có đúng type `quorum` và broker 4.3+ không?
2. `delayed-retry-type` có bị `disabled` hoặc policy không áp dụng không?
3. `delayed-retry-min`/`max` có đúng **mili-giây** không?
4. Phân biệt `basic.nack` với `basic.reject` và chính sách `all/failed/returned`.
5. Lưu ý 4.3 thay đổi `delivery-count`: `basic.nack` không tăng count như trước.
6. Xác định có phải Spring retry xảy ra **bên trong listener**, không đi qua broker.
7. Đặt finite attempts, business deadline, circuit breaker và quarantine; delay không tự sửa poison payload.

## 22. Bảo mật và tính tin cậy của plugin binary

Một plugin chạy **trong tiến trình RabbitMQ**, cùng runtime Erlang với broker, nên yêu cầu đánh giá security/supply-chain nghiêm túc:

| Rủi ro | Biện pháp |
| --- | --- |
| Binary `.ez` lấy từ nguồn không xác minh | Pin release, checksum/provenance, artifact registry được duyệt |
| Plugin đã archive/ngừng bảo trì | Không giả định có security patches tiếp theo; lên kế hoạch thay thế |
| Broker/Erlang/OTP mismatch | Kiểm tra ma trận release, test startup trên staging |
| Node cluster có plugin khác nhau | Dùng immutable images, kiểm tra mọi node trước rollout |
| Plugin permission quá rộng | Giới hạn quyền vận hành, secret management, change approval |
| Delayed payload chứa PII lâu ngày | Data minimization, encryption/retention phù hợp |
| Không xem/purge chọn lọc pending | Dùng business registry/scheduler nếu cần huỷ/sửa lịch |
| Tắt plugin khi còn pending | Có thể mất những messages chưa giao; chặn trong runbook |

Không gắn credentials thật vào mã ví dụ. Trong hệ thống quan trọng, review cả permissions của vhost/exchange/queue, TLS, chính sách truy cập data at rest và khả năng đối soát sau sự cố.

## 23. Ma trận kiểm thử bắt buộc trước production

| Kiểm thử | Legacy plugin 4.2 | Native quorum 4.4 | Native retry 4.3+ | Kết quả phải được chứng minh |
| --- | --- | --- | --- | --- |
| Broker/OTP/client version | Bắt buộc | Bắt buộc | Bắt buộc | Đúng tổ hợp hỗ trợ |
| Khai báo exchange | `x-delayed-message` | Direct/topic chuẩn | Direct/topic chuẩn | Không có `PRECONDITION_FAILED` |
| Delay 5s | `x-delay=5000` | `x-opt-delivery-time` | Return + retry policy | Không giao sớm |
| Wrong-type header | Kiểm thử fail/không-delay | Validate Java Long epoch ms | Không dùng publisher delay header | Không silent misschedule |
| Đổi binding trong lúc chờ | **Rủi ro future routing** | Queue được route từ đầu | Không có future exchange routing | Đối soát kết quả |
| Restart node giữ disk | Kiểm thử Mnesia recovery | Quorum replication/recovery | Quorum recovery | Trạng thái scheduled có thể khôi phục |
| Mất disk/node chứa pending | **Có thể mất** | Phụ thuộc quorum majority | Phụ thuộc quorum majority | Xác định data-safety boundary |
| Disable plugin khi còn pending | **Có thể mất dữ liệu** | Không áp dụng | Không áp dụng | Không thực hiện trên production |
| 10.000–100.000 delayed jobs | Không mặc định được thiết kế cho số lớn | Benchmark queue/limits | Benchmark limits | Không OOM; p99 phù hợp |
| Message lớn | Mnesia node-local storage | Queue byte limits | Queue byte limits | Có byte/size budget |
| Consumer crash/ACK mất | Idempotency cần thiết | Idempotency cần thiết | Idempotency cần thiết | Business effect không trùng |
| Nhiều publisher pods/nodes | Plugin enabled đồng đều | Header/client/config đồng nhất | Policy đồng nhất | Không lệch semantics theo node |
| Rollback major upgrade | Drain trước | Theo broker upgrade guide | Theo broker upgrade guide | Không bỏ rơi scheduled IDs |

Điều kiện **PASS của nghiệp vụ**: mọi event ID đến hạn đều có trạng thái terminal hoặc còn khả năng phục hồi, không có side effect trước `deliverAt`, tỷ lệ hoàn thành và p99 lateness đạt SLO, không tạo duplicate business effects. Đừng chỉ kiểm tra exit code của `basic.publish` hoặc việc bật plugin thành công.

## 24. Bài thực hành

### Lab A — Lập compatibility matrix thực tế

Ghi RabbitMQ server release, Erlang/OTP, metadata store, plugin release, Java Client, Spring AMQP, queue type và managed-provider restrictions của **một môi trường lab**. Đối chiếu release notes rồi đưa ra quyết định: plugin legacy, native, TTL+DLX hay durable scheduler.

### Lab B — Exchange type không được đăng ký

Trên broker lab tương thích legacy nhưng chưa enable plugin, thử khai báo `x-delayed-message`; quan sát channel exception. Sau đó, **chỉ trong lab**, enable đúng plugin release và thử lại. Giải thích vì sao thao tác này không áp dụng cho RabbitMQ 4.4.

### Lab C — Trì hoãn legacy 3 giây

Chạy `LegacyDelayedExchangeLab`, ghi `sentAt/receivedAt`, `x-delay`, exchange type và target queue depth trước/sau delay. Kiểm tra vì sao target có thể trống dù delayed message vẫn còn ở plugin.

### Lab D — Xóa binding trước khi delay kết thúc

Trên vhost lab, publish message có delay 15 giây rồi gỡ binding. Quan sát kết quả, logs, `mandatory` và khả năng replay. Chứng minh routing vào target **chưa xảy ra** khi publish legacy.

### Lab E — Restart node so với mất volume

Ở cluster lab, so sánh graceful restart giữ nguyên storage và mất vĩnh viễn volume chứa legacy delayed data synthetic. Ghi rõ **node-local một bản copy** khác quorum replication thế nào. Không thực hiện trên production.

### Lab F — Native delayed message 5 giây

Chạy `NativeQuorumDelayLab` trên RabbitMQ 4.4+, xác minh header `x-opt-delivery-time` là Java `Long`, queue type quorum, publisher confirm và Management delayed count. Không bật legacy plugin.

### Lab G — Hai loại queue cùng nhận

Trong vhost lab, bind một classic queue và một quorum queue tới cùng exchange, publish message với `x-opt-delivery-time`. Quan sát semantics riêng từng đích; giải thích vì sao không thể giả định tất cả subscribers đều trì hoãn giống nhau.

### Lab H — Native delayed retry

Trên RabbitMQ 4.3+, tạo quorum queue và áp policy `delayed-retry-type=all` với min 1s/max 10s. Cho consumer return message, đo redelivery intervals và so sánh với chính sách `disabled`.

### Lab I — `basic.reject` và `basic.nack` sau nâng cấp 4.3

Kiểm thử trên quorum queue lab, quan sát `x-delivery-count`/`x-acquired-count` khi có và delivery limit. Chứng minh code cũ dùng `basic.nack` để tăng delivery count cần xem lại.

### Lab J — Spring API versions

Biên dịch ví dụ `setDelay` trong Spring AMQP hỗ trợ plugin; với Spring 4.2+ quan sát deprecation. Biên dịch `setDeliveryTime(Instant)` trên Spring 4.2+ và xác minh môi trường broker 4.4/quorum để thực thi đúng.

### Lab K — TTL + DLX thay thế

Tạo work → retry.30s → work với bindings, manual acknowledgements và retry budget. So sánh hiệu năng, khả năng quan sát và rủi ro dead-letter transfer với native quorum delayed retry.

### Lab L — Delayed backlog/capacity

Tạo một tập synthetic messages tăng dần 100, 1.000, 10.000; đo memory/disk, publish confirms, queue delayed counts và p99 lateness. Không đẩy broker lab dùng chung đến disk/memory alarms.

### Lab M — Cutover theo event ID

Dùng 100 scheduled event IDs và hai topology legacy/native riêng. Freeze legacy, drain và đối soát, chuyển routing version; kiểm tra business effect mỗi ID nhiều nhất một lần và không bỏ sót event còn hạn.

### Lab N — Hủy một lịch nghiệp vụ

Thiết kế job hẹn nhắc khách hàng sau 2 ngày nhưng đơn được thanh toán sau 1 giờ. So sánh khả năng hủy, tra cứu, audit của plugin legacy, native delayed queue và durable scheduler. Consumer phải kiểm tra business state trước side effect.

### Lab O — Outage ở downstream

Mô phỏng Billing HTTP 503, so sánh immediate requeue, TTL+DLX và native delayed retry 4.3. Đo actual downstream calls, circuit breaker, duplicate effects và completion rate. Chứng minh delay tự nó không chữa được poison payload.

## 25. Câu hỏi tự kiểm tra

1. Plugin truyền thống khai báo exchange type và header trì hoãn nào?
2. `x-delayed-type` khác `x-delay` ở vai trò gì?
3. Khi legacy plugin nhận delay dương, exchange định tuyến lúc publish hay lúc delay hết?
4. Repository upstream đã ngừng bảo trì từ khi nào?
5. Vì sao không cài plugin upstream 4.2 vào RabbitMQ 4.3/4.4?
6. Mỗi plugin release nhắm đến một RabbitMQ release series nghĩa là gì?
7. Một phiên bản Erlang/OTP thỏa yêu cầu plugin có đủ để kết luận thỏa yêu cầu RabbitMQ server chưa?
8. Vì sao bật Khepri không tự biến delayed messages Mnesia node-local thành quorum replicated?
9. Graceful node restart và mất hoàn toàn disk chứa pending khác nhau như thế nào?
10. Điều gì có thể xảy ra khi disable plugin với delayed messages chưa giao?
11. Tại sao plugin legacy không thích hợp để hẹn hàng triệu message hoặc công việc dài nhiều tháng?
12. `mandatory=true` có bảo đảm binding còn tồn tại ở future routing time không?
13. Publisher confirm ACK chứng minh điều gì, và chưa chứng minh điều gì?
14. RabbitMQ 4.4 có native delayed message trên queue type nào?
15. Header `x-opt-delivery-time` là relative milliseconds hay absolute Unix timestamp?
16. Java Client AMQP 0-9-1 cần kiểu gì cho header native delay?
17. Native 4.4 route và replicate message vào quorum queue lúc nào?
18. Nếu exchange route tới classic và quorum queues, delay có tự giống nhau ở mọi đích không?
19. Spring AMQP version nào có `setDeliveryTime(Instant)`?
20. Vì sao `setDelay` của legacy plugin và `setDeliveryTime` native không phải hai tên cho cùng một header?
21. Delayed retry 4.3 khác publisher-scheduled delay 4.4 ở ai quyết định và thời điểm nào?
22. Backoff native delayed retry 4.3 tuyến tính hay cấp số nhân?
23. `delayed-retry-type=all` có tự giới hạn max attempts nghiệp vụ không?
24. Ngữ nghĩa `basic.nack` và `delivery-count` thay đổi gì ở quorum queue từ 4.3?
25. TTL+DLX giải quyết được điểm gì của plugin cũ và mang thêm rủi ro nào?
26. Một công việc cần sửa/hủy lịch theo `orderId` nên ưu tiên cơ chế gì?
27. Tại sao redeclare một exchange `x-delayed-message` thành `direct` cùng tên có thể thất bại?
28. Trước khi disable plugin để upgrade, cần những bằng chứng nào ngoài target queue depth bằng 0?
29. Khi publisher legacy/native cùng tồn tại, vì sao event ID/idempotency quan trọng?
30. Clock skew gây tác động gì với `x-opt-delivery-time`?
31. Khi deadline đã đến nhưng consumer bận, native delay có buộc callback chạy đúng mili-giây không?
32. SLI nào chứng minh scheduled business event đã hoàn tất chứ không chỉ được broker confirm?

## 26. Tài liệu tham khảo chính thức (xác minh tháng 11/2026)

- [RabbitMQ Delayed Message Exchange Plugin — README (archived)](https://github.com/rabbitmq/rabbitmq-delayed-message-exchange/blob/main/README.md): tình trạng maintenance, Mnesia storage, routing, mandatory, timer và giới hạn.
- [RabbitMQ Delayed Message Exchange Plugin — Releases](https://github.com/rabbitmq/rabbitmq-delayed-message-exchange/releases): plugin build dành riêng cho từng release series.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): native delayed message 4.4+, delayed retry 4.3+, delivery count và quorum replication.
- [RabbitMQ 4.4 Highlights (20/10/2026)](https://www.rabbitmq.com/blog/2026/10/20/rabbitmq-4.4-release): phân biệt delayed messages, delayed retry và deferred messages.
- [RabbitMQ 4.3 Highlights (23/04/2026)](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release): quorum improvements và trạng thái legacy plugin.
- [RabbitMQ — Release Information](https://www.rabbitmq.com/release-information): releases, patches và support periods.
- [RabbitMQ — Plugins](https://www.rabbitmq.com/docs/plugins): cách cài/kiểm tra plugin và quản trị cluster.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): TTL+DLX, routing và at-most-once/at-least-once transfers.
- [RabbitMQ — Time-to-Live](https://www.rabbitmq.com/docs/ttl): expiration và delayed retry queue caveats.
- [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability): recovery, confirms và redelivery/duplicates.
- [Spring AMQP 4.2.0 Released (19/11/2026)](https://spring.io/blog/2026/11/19/spring-amqp-4-2-0-available/): native `setDeliveryTime`, deprecation của plugin APIs.
- [Spring AMQP — What's New](https://docs.spring.io/spring-amqp/reference/whats-new.html): các API native delayed messages.
- [Spring AMQP — Delayed Message Exchange (legacy)](https://docs.spring.io/spring-amqp/reference/4.2/amqp/delayed-message-exchange.html): `setDelayed`, `setDelay` và `getReceivedDelay`.

## 27. Ghi nhớ

**Có ví dụ `x-delayed-message` không đồng nghĩa plugin còn phù hợp cho production.** Phải kiểm tra RabbitMQ release, plugin binary, Erlang/OTP, Mnesia/Khepri, cluster nodes, queue type, failure semantics và upgrade path. Plugin `rabbitmq_delayed_message_exchange` đã **ngừng được duy trì và được archive từ năm 2026**; bản upstream lưu delayed messages bằng **Mnesia node-local**, không replicate pending theo quorum; mất node hoặc disable plugin khi còn pending có thể làm mất lịch chưa giao.

**Với RabbitMQ 4.4+**, producer-scheduled delays nên ưu tiên **native `x-opt-delivery-time` trên quorum queues**: message route/replicate ngay, nhưng chỉ được giao khi đến hạn. **Với RabbitMQ 4.3+**, consumer failures có thể dùng **native delayed retry** và phải hiểu thay đổi `basic.nack`/`delivery-count`. Các hệ thống cũ hoặc có nhu cầu riêng có thể dùng TTL+DLX hay durable scheduler, nhưng phải đánh giá tính bền vững và thời gian chờ thực tế; với lịch dài hạn/cần huỷ/sửa, scheduler có nguồn sự thật rõ ràng thường phù hợp hơn.

Cuối cùng, **delay không đồng nghĩa reliability**. Producer vẫn cần publisher confirms/returns, outbox và xử lý UNKNOWN; consumer vẫn cần ACK sau transaction, idempotency theo event ID, retry budget và business deadline. Một lần migration được coi là an toàn khi **mọi scheduled obligation đã được thực hiện hoặc giải quyết đúng hợp đồng**, không phải chỉ khi plugin đã bị tắt hay queue nhìn thấy trống.
