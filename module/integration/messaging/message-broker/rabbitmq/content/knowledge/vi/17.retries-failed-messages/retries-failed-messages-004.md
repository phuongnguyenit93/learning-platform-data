# Nhiều tầng queue thử lại và thời gian chờ tăng dần trong RabbitMQ

## 1. Bối cảnh: thử lại ngay có thể khiến hệ thống thất bại lâu hơn

Một ứng dụng thương mại điện tử nhận `order.created` qua RabbitMQ. Billing Service cần gọi cổng thanh toán, nhưng API downstream đang trả HTTP 503. Consumer gọi:

~~~java
channel.basicNack(deliveryTag, false, true);
~~~

RabbitMQ đưa message trở lại queue, consumer nhận gần như ngay lập tức, gọi API và lại thất bại. Chỉ một message có thể tạo hàng trăm lần thử mỗi giây; khi hàng nghìn messages cùng bị lỗi, vòng lặp làm quá tải downstream, tăng số unacked/redelivered và có thể gây memory/disk alarms ở broker.

Một cách khác là **thử lại có trì hoãn, và thời gian chờ tăng theo số lần thất bại**:

~~~text
Lần xử lý 1: lỗi tạm thời -> chờ   5 giây
Lần xử lý 2: lỗi tạm thời -> chờ  30 giây
Lần xử lý 3: lỗi tạm thời -> chờ 120 giây
Lần xử lý 4: vẫn lỗi      -> parking-lot / DLQ để điều tra
~~~

Đây là mô hình **multi-tier retry queues**. Mỗi tầng retry có khoảng chờ riêng; sau một khoảng chờ, message mới quay lại một work stage. Mục tiêu không phải bảo đảm mọi message sẽ thành công, mà là **giới hạn số lần thử, bảo vệ downstream, giữ dấu vết và kết thúc hữu hạn**.

Bài thuộc chương **Thử lại và thông điệp lỗi**, trong module thực hành RabbitMQ gồm exchange, queue, binding, routing, Java Client/Spring AMQP, publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queues, giới hạn tải, bảo mật và vận hành cluster.

### Mục tiêu học tập

Học xong bài này, bạn sẽ:

1. Phân biệt retry ngay (`requeue=true`), delayed retry và parking/DLQ.
2. Thiết kế nhiều retry tiers với delay tăng dần và điểm dừng rõ ràng.
3. Giải thích `x-message-ttl` cùng DLX đưa message từ retry queue trở lại work stage như thế nào.
4. Phân biệt cách **DAG nhiều work queues** với cách **một work queue và dispatcher chọn bucket**.
5. Tính linear/exponential backoff, cap, retry budget và jitter.
6. Hiểu vì sao TTL của queue không phải một scheduler chính xác và vì sao per-message TTL có nguy cơ head-of-line blocking.
7. Phân loại lỗi transient/permanent, tránh poison-message loop và retry storm.
8. Triển khai và kiểm tra ví dụ Java Client và Spring AMQP với manual ACK/reject, publisher confirms.
9. Phân biệt `x-death`/`redelivered`/`x-delivery-count` với số lần xử lý nghiệp vụ.
10. Kết hợp outbox/inbox, monitoring, DLQ và hướng dẫn replay an toàn.

> **Thông điệp chính:** Retry là một **state machine có giới hạn** chứ không chỉ là một đường routing đưa message vòng quanh RabbitMQ.

## 2. Vì sao cần tăng thời gian chờ giữa các lần retry?

Có ba nhóm lỗi phổ biến:

| Nhóm | Ví dụ | Có nên retry? |
| --- | --- | --- |
| **Tạm thời** | HTTP 503, database connection pool exhausted, downstream maintenance | Có, với backoff và budget |
| **Vĩnh viễn** | Schema sai, thiếu trường bắt buộc, chữ ký không hợp lệ, lệnh vi phạm business rule | Thường không: parking/DLQ hoặc business rejection |
| **Không rõ outcome** | Timeout sau khi cổng thanh toán có thể đã xử lý yêu cầu | Cần reconciliation/idempotency trước khi retry side effect |

Khi downstream đang thiếu tài nguyên, retry ngay tạo **positive feedback loop**: lỗi khiến retry, retry khiến downstream càng lỗi. Backoff tăng dần làm giảm áp lực và dành thời gian cho hệ thống phục hồi.

### 2.1. Trường hợp minh họa

Giả sử một cổng thanh toán chỉ xử lý được 100 requests/giây trong sự cố, nhưng 1.000 events lỗi được đưa trở lại mỗi 100 ms. Consumer có thể tạo hàng nghìn requests/giây chỉ để nhận thêm 503. Nếu mỗi event chờ 5 giây rồi 30 giây, lượng attempt trong một cửa sổ ngắn được giảm đáng kể.

**Tuy nhiên:** Backoff không tạo ra thêm capacity. Khi downstream mất nhiều giờ, retry tiers vẫn cần terminal state, circuit breaker, DLQ và quy trình can thiệp.

## 3. Ba lựa chọn retry trên RabbitMQ

| Cách | Cơ chế | Delay | Điểm yếu |
| --- | --- | --- | --- |
| **Immediate requeue** | `basicNack(tag,false,true)` | Không có delay được bảo đảm | Hot loop, thứ tự và tải khó kiểm soát |
| **Multi-tier TTL/DLX** | NACK không requeue → retry queue có message TTL → DLX về work stage kế tiếp | Delay cố định cho từng tier | Nhiều queue, DLX transfer failure, timing không tuyệt đối |
| **Application retry scheduler** | Lưu nextAttemptAt trong DB/outbox, publish khi đến hạn | Tùy ý, có jitter/tính theo lỗi | Cần durable store, worker, lease/fencing |
| **Quorum native delayed retry** | Quorum queue giữ returned message và delay theo policy (RabbitMQ 4.3+) | Linear backoff, giới hạn min/max | Phụ thuộc version, delivery-count semantics và vẫn cần terminal |

Bài này tập trung vào **multi-tier retry queues**, sau đó đối chiếu với scheduler và native quorum retries.

### 3.1. Hai điều không giống nhau

- **NACK requeue=true**: broker đưa delivery hiện tại trở lại **cùng queue**, không đi qua DLX và không tạo một delay theo ý ứng dụng.
- **NACK requeue=false / basicReject(requeue=false)**: nếu source queue có DLX, broker dead-letter message sang exchange đích; từ đó nó có thể đi vào một retry queue.

~~~mermaid
flowchart LR
    Q["Work queue"] --> C["Consumer"]
    C -->|"ACK success"| OK["Hoàn tất"]
    C -->|"NACK requeue=true"| Q
    C -->|"Reject requeue=false"| DX["DLX"]
    DX --> R["Retry queue TTL"]
    R -->|"Message expire"| BX["Work exchange"]
    BX --> W2["Work stage kế tiếp"]
~~~

**Không** dùng `x-expires` cho retry delay. `x-expires` là **queue TTL**, có thể xóa toàn bộ queue khi unused và **không dead-letter contents**. Delay queue đúng dùng `x-message-ttl`, tức **message TTL**.

## 4. Kiến trúc một tuyến retry hữu hạn với ba mức chờ

Một cách dễ kiểm chứng nhất là mô hình **DAG**: mỗi lần xử lý đi sang một work stage mới; nếu lỗi, dead-letter sang retry tier kế tiếp. Sau tầng cuối, message đi tới parking và không quay lại.

~~~mermaid
flowchart LR
    P["Publisher"] --> W0["work.0<br/>attempt 1"]
    W0 -->|"Reject"| R1["retry.1<br/>TTL 5s"]
    R1 -->|"Expired"| W1["work.1<br/>attempt 2"]
    W1 -->|"Reject"| R2["retry.2<br/>TTL 30s"]
    R2 -->|"Expired"| W2["work.2<br/>attempt 3"]
    W2 -->|"Reject"| R3["retry.3<br/>TTL 120s"]
    R3 -->|"Expired"| W3["work.3<br/>attempt 4"]
    W3 -->|"Reject"| PK["parking-lot<br/>terminal"]
~~~

Nếu bất kỳ work stage nào xử lý thành công, consumer **ACK** và message không đi tiếp. Nếu tất cả đều thất bại, DLX chuyển message vào parking sau tối đa ba khoảng delay trong sơ đồ.

### 4.1. Bảng routing chính xác

Một `direct exchange` `orders.route` có các bindings:

| Routing key | Queue nhận | Vai trò |
| --- | --- | --- |
| `work.0` | `orders.work.0` | Lần xử lý đầu |
| `retry.1` | `orders.retry.1` | Chờ 5 giây |
| `work.1` | `orders.work.1` | Lần xử lý thứ hai |
| `retry.2` | `orders.retry.2` | Chờ 30 giây |
| `work.2` | `orders.work.2` | Lần xử lý thứ ba |
| `retry.3` | `orders.retry.3` | Chờ 120 giây |
| `work.3` | `orders.work.3` | Lần xử lý thứ tư |
| `parking` | `orders.parking` | Terminal, không tự retry |

Effective DLX của từng queue:

| Source queue | DLX | DL routing key | TTL |
| --- | --- | --- | --- |
| `work.0` | `orders.route` | `retry.1` | Không đặt |
| `retry.1` | `orders.route` | `work.1` | `5000ms` |
| `work.1` | `orders.route` | `retry.2` | Không đặt |
| `retry.2` | `orders.route` | `work.2` | `30000ms` |
| `work.2` | `orders.route` | `retry.3` | Không đặt |
| `retry.3` | `orders.route` | `work.3` | `120000ms` |
| `work.3` | `orders.route` | `parking` | Không đặt |
| `parking` | **Không có** | — | Không đặt retry TTL |

Khi một queue có cả `x-dead-letter-exchange` và `x-dead-letter-routing-key`, broker dùng exchange và key đã cấu hình để route message dead-letter. Không cần publisher application tự republish sau mỗi retry tier.

### 4.2. Vì sao DAG này hữu hạn?

Đánh số `stage(work.0)=0`, `stage(retry.1)=1`, `stage(work.1)=2` ... `stage(parking)=7`. Mọi DLX edge đi tới **stage lớn hơn**. Không có cạnh quay lại stage thấp hơn. Do đó **không có DLX cycle** nếu effective bindings đúng như thiết kế.

Lưu ý: **Số DLX hops hữu hạn không đồng nghĩa mọi consumer callback chạy tối đa bốn lần**. Channel crash trước ACK có thể tạo redelivery trong cùng work stage; publisher có thể republish duplicate. Cần idempotency và giới hạn cấp ứng dụng cho những sự cố đó.

### 4.3. Tại sao không dùng một work queue rồi NACK để broker tự chọn retry.1/2/3?

DLX của một queue được xác định từ **queue arguments/policy**, không tự đọc business attempt number để thay routing key cho mỗi message. Một work queue đặt DLX cố định thường chỉ đi tới **một tuyến** cho các rejection giống nhau. Muốn tự chuyển từ 5s → 30s → 120s, phải:

- Dùng **các work stages riêng** như DAG ở trên; hoặc
- Cho **consumer/dispatcher** lưu attempt state, chọn retry bucket và publish lại với confirms; hoặc
- Dùng cơ chế broker phù hợp phiên bản, ví dụ quorum native delayed retry.

## 5. Tính delay tăng dần: linear, exponential, capped và jitter

### 5.1. Linear backoff

\[
d_n = \min(d_{base}\times n,\ d_{max})
\]

Nếu base=5s, max=30s: 5s, 10s, 15s, 20s, 25s, 30s...

### 5.2. Exponential backoff

\[
d_n = \min(d_{base}\times 2^{n-1},\ d_{max})
\]

Nếu base=5s, max=120s:

| Retry index `n` | Delay toán học |
| ---: | ---: |
| 1 | 5s |
| 2 | 10s |
| 3 | 20s |
| 4 | 40s |
| 5 | 80s |
| 6+ | 120s (cap) |

Topology ba tiers 5s/30s/120s là **lịch tăng dần tùy chỉnh**, không phải một cấp số nhân chuẩn. Đừng gọi mọi lịch tăng dần là exponential backoff.

### 5.3. Jitter để tránh retry đồng loạt

Nếu 10.000 messages cùng fail lúc 10:00 và đều chờ đúng 30 giây, chúng có thể đồng loạt quay lại lúc khoảng 10:00:30. **Jitter** làm phân tán thời điểm thử:

\[
d_{jitter} \sim Uniform(0, d_{cap})
\]

hoặc equal jitter:

\[
d_{jitter} = \frac{d_{cap}}{2} + Uniform(0, \frac{d_{cap}}{2})
\]

Dùng jitter cho application scheduler hoặc chọn một trong nhiều **TTL buckets**. Với chỉ ba retry queues TTL cố định, **không có jitter theo từng message** nếu mọi message trong cùng tier đều được enqueue cùng lúc.

### 5.4. Budget gồm cả số lần thử và thời gian

Đặt riêng:

- `MAX_ATTEMPTS=4` — số business handler attempts tối đa.
- `MAX_TOTAL_RETRY_AGE=10m` — event không được thử lại sau deadline.
- `MAX_INFLIGHT_PER_WORKER=50` — số công việc đồng thời.
- `MAX_RETRY_RATE=200/s` — hạn mức retry trong incident.

Một event có thể chưa đạt 4 attempts nhưng đã quá business deadline. Chính sách phải có **terminal path** cho tình huống này.

## 6. TTL của retry queue không phải timer chính xác

Queue `orders.retry.1` có `x-message-ttl=5000`:

~~~text
00:00.000  Message được enqueue vào retry.1
00:05.000  Message đủ điều kiện expired theo TTL
00:05.xxx  RabbitMQ cleanup/dead-letter sang work.1 (thực tế có thể muộn)
00:05.yyy  Consumer work.1 nhận message nếu có credit/khả dụng
~~~

RabbitMQ đảm bảo **expired messages không được deliver từ queue chứa chúng**; nhưng thời điểm xử lý cleanup và dead-letter không phải hard real-time. Độ trễ thực tế gồm:

\[
d_{observed} = d_{TTL} + d_{cleanup} + d_{DLX} + d_{queue\ wait} + d_{consumer\ dispatch}
\]

### 6.1. Head-of-line blocking với per-message TTL

~~~text
Một retry queue, hai messages:
[A: TTL=120s] [B: TTL=5s]
~~~

Sau 5 giây B hết hạn về logic, nhưng nếu A vẫn đứng đầu chưa expired, B có thể **chưa được dead-letter vật lý** cho tới khi tiến lên đầu queue hoặc các điều kiện cleanup khác xảy ra. Vì vậy dùng **một retry queue chứa per-message TTL rất khác nhau** có thể khiến “5s retry” trễ đáng kể.

**Giải pháp:** Phân tầng theo **một queue với TTL cố định cho từng delay bucket** (5s/30s/120s) hoặc scheduler có durable nextAttemptAt. Đây là lý do thiết kế **nhiều tầng queues** có giá trị thực tế.

### 6.2. Các khác biệt quan trọng

| Khái niệm | Có phải delay cho retry? | Vì sao |
| --- | --- | --- |
| `x-message-ttl=30000` | Có thể | Message đợi 30s trong retry queue trước DLX |
| Per-message `expiration="30000"` | Có thể | Nhưng TTL hỗn hợp một queue có HOL risk |
| `x-expires=30000` | **Không** | Xóa queue unused, không DLX contents |
| Consumer sleep 30s trước NACK | Không khuyến khích | Giữ delivery unacked/consumer slot, timeout/ACK issues |
| `basicNack(requeue=true)` | **Không** | Requeue gần như ngay, không bảo đảm backoff |
| `notBeforeUtc` ở DB + scheduler | Có | App quyết định readiness; cần scheduler/worker |
| Quorum delayed retry 4.3+ | Có | Cơ chế broker native, semantics khác DLX TTL |

## 7. Không phải mọi lỗi đều được chuyển qua đầy đủ các tiers

Nếu message thiếu trường bắt buộc hoặc chữ ký không hợp lệ, thử lại sau 5s, 30s, 120s sẽ không tự sửa payload. Một **error classifier** nên phân biệt:

~~~mermaid
flowchart TD
    IN["Consumer nhận event"] --> V{"Message valid?"}
    V -->|"Không"| PARK["Parking ngay / business reject"]
    V -->|"Có"| DO["Thực hiện handler"]
    DO --> S{"Kết quả?"}
    S -->|"Thành công"| ACK["Commit + ACK"]
    S -->|"Transient + còn budget"| RET["Retry stage kế tiếp"]
    S -->|"Permanent / hết budget"| PARK
    S -->|"UNKNOWN external outcome"| REC["Reconcile / idempotent retry"]
~~~

### 7.1. Các loại lỗi cần policy riêng

| Lỗi | Ví dụ | Chiến lược |
| --- | --- | --- |
| Transient | HTTP 503, DB deadlock | Backoff tăng dần, tối đa N attempts |
| Rate limit | HTTP 429 với `Retry-After` | Tôn trọng Retry-After khi hợp đồng cho phép, giới hạn cap |
| Permanent validation | Schema sai, enum không hợp lệ | Parking ngay + alert |
| Permanent business | Order đã hủy, quyền không đủ | Business rejection/compensation |
| Ambiguous | Payment gateway request timeout sau khi có thể charge | Query transaction status hoặc idempotency key trước retry |
| Systemic | Downstream unavailable toàn vùng | Circuit breaker, pause intake/retries |

**Hạn chế của DAG tĩnh:** Nếu `work.0` có DLX trỏ cố định tới `retry.1`, `basicReject(tag,false)` ở work.0 sẽ đi tới retry.1 **ngay cả với permanent error**. Muốn parking ngay, ứng dụng cần một tuyến **handoff khác** (durable outbox/confirm-then-ACK) hoặc topology/flow coordinator riêng; không giả định RabbitMQ tự suy luận loại exception.

## 8. Thế nào là “terminal” và vì sao cần parking-lot?

Sau retries, event phải vào một trạng thái cuối có thể giải thích:

~~~text
SUCCEEDED    - Business side effect đã commit, delivery ACK.
PARKED       - Đã hết budget / permanent error, giữ bằng chứng.
EXPIRED      - Business deadline quá hạn; chuyển thành kết quả nghiệp vụ rõ.
CANCELLED    - Workflow được hủy theo business rules.
UNKNOWN      - Publish/side effect chưa rõ, đang reconciliation; KHÔNG terminal.
~~~

**Parking-lot queue** thường là durable queue có consumer/monitor riêng hoặc retention policy đủ cho việc điều tra. Nó không nên có DLX tự quay lại work, nếu không terminal chỉ là một tên khác của retry loop.

### 8.1. Trách nhiệm của parking handler

- Lưu event ID, loại lỗi, stage cuối, timestamps và trace IDs.
- Gửi alert hoặc tạo ticket cho sự cố có SLA.
- Quy định retention, access controls và audit.
- Cho phép replay **có phê duyệt và rate limit**, không tự động replay vô hạn.
- Kiểm tra idempotency và business state trước khi replay.
- Không log PII/payload nhạy cảm đầy đủ.

## 9. Đồ thị nhiều tầng và luồng thực thi cần quan sát

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant W0 as Work 0
    participant R1 as Retry 1 (5s)
    participant W1 as Work 1
    participant R2 as Retry 2 (30s)
    participant W2 as Work 2
    participant PK as Parking
    P->>W0: Publish eventId=evt-42
    W0-->>P: Publisher confirm ACK
    Note over W0: Consumer attempt 1 transient failure
    W0->>R1: Reject false -> DLX
    Note over R1: Chờ message TTL 5s
    R1->>W1: Expired -> DLX
    Note over W1: Consumer attempt 2 fails
    W1->>R2: Reject false -> DLX
    Note over R2: Chờ message TTL 30s
    R2->>W2: Expired -> DLX
    Note over W2: Consumer attempt 3 succeeds
    W2-->>W2: Commit DB then ACK
    Note over PK: Không nhận nếu success ở attempt 3
~~~

Publisher confirm ở đây chỉ xác nhận publication ban đầu; nó **không** xác nhận từng DLX hop hoặc business commit. Broker default DLX transfer có failure windows riêng (xem phần sau).
## 10. Java Client: dựng multi-tier retry topology

Chúng ta sử dụng một `direct exchange` duy nhất và **tám queues**:

~~~text
work.0 -> retry.1(1s) -> work.1 -> retry.2(3s)
       -> work.2 -> retry.3(6s) -> work.3 -> parking
~~~

Lịch **1s/3s/6s chỉ dành cho lab** để không cần đợi nhiều phút; khi deploy thật có thể thay thành 5s/30s/120s dựa trên SLA/capacity.

### 10.1. Cấu hình queue cho mỗi stage

| Stage | Queue name suffix | TTL (lab) | DLX route sang |
| ---: | --- | ---: | --- |
| 0 | `work.0` | Không | `retry.1` |
| 1 | `retry.1` | 1000 ms | `work.1` |
| 2 | `work.1` | Không | `retry.2` |
| 3 | `retry.2` | 3000 ms | `work.2` |
| 4 | `work.2` | Không | `retry.3` |
| 5 | `retry.3` | 6000 ms | `work.3` |
| 6 | `work.3` | Không | `parking` |
| 7 | `parking` | Không | **Không DLX** |

Điểm cốt lõi là **work queues không có TTL**; chỉ retry queues có `x-message-ttl`. Khi work consumer thất bại, nó gọi `basicReject(tag,false)`. Retry queue **không có consumer**: message nằm đó cho đến khi TTL hết và được broker DLX qua stage kế tiếp.

### 10.2. Java Client full lab

Mẫu dưới đây yêu cầu Java 11+, thư viện `com.rabbitmq:amqp-client` và RabbitMQ lab ở `localhost:5672`. Nó không cần quyền quản trị policy, nhưng user phải có quyền declare/bind/publish/consume trong vhost được chọn.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class MultiTierRetryLab {

    private static final String[] KEYS = {
        "work.0", "retry.1", "work.1", "retry.2",
        "work.2", "retry.3", "work.3", "parking"
    };

    private static final String[] NEXT = {
        "retry.1", "work.1", "retry.2", "work.2",
        "retry.3", "work.3", "parking", null
    };

    // null = không có message TTL trên work/parking.
    private static final Integer[] TTL_MILLIS = {
        null, 1_000, null, 3_000,
        null, 6_000, null, null
    };

    public static void main(String[] args) throws Exception {
        String user = System.getenv("RABBITMQ_USER");
        String password = System.getenv("RABBITMQ_PASSWORD");

        if (user == null || password == null) {
            throw new IllegalStateException(
                "Set RABBITMQ_USER and RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername(user);
        factory.setPassword(password);

        String suffix = UUID.randomUUID()
            .toString().replace("-", "");
        String exchange = "lab.tier." + suffix + ".route";
        String[] queues = new String[KEYS.length];

        // Tách connection publisher và consumer.
        try (Connection publisherConnection =
                 factory.newConnection("tier-lab-publisher");
             Connection consumerConnection =
                 factory.newConnection("tier-lab-consumer");
             Channel publisher =
                 publisherConnection.createChannel();
             Channel consumer =
                 consumerConnection.createChannel()) {

            publisher.exchangeDeclare(
                exchange, BuiltinExchangeType.DIRECT, true);

            for (int i = 0; i < KEYS.length; i++) {
                String queue =
                    "lab.tier." + suffix + "." + KEYS[i];
                queues[i] = queue;

                Map<String, Object> options = new HashMap<>();
                options.put("x-queue-type", "classic");

                if (TTL_MILLIS[i] != null) {
                    options.put(
                        "x-message-ttl", TTL_MILLIS[i]);
                }

                if (NEXT[i] != null) {
                    options.put(
                        "x-dead-letter-exchange", exchange);
                    options.put(
                        "x-dead-letter-routing-key", NEXT[i]);
                }

                publisher.queueDeclare(
                    queue, true, false, false, options);
                publisher.queueBind(queue, exchange, KEYS[i]);
            }

            // Bốn work stage consumers; không có consumer
            // trên retry queues hoặc terminal parking.
            consumer.basicQos(1);
            for (int index : new int[]{0, 2, 4, 6}) {
                String stage = KEYS[index];
                String queue = queues[index];

                consumer.basicConsume(
                    queue,
                    false, // manual ACK
                    (tag, delivery) -> {
                        String event = new String(
                            delivery.getBody(),
                            StandardCharsets.UTF_8);
                        System.out.println(
                            "ATTEMPT stage=" + stage
                            + " event=" + event
                            + " redelivered="
                            + delivery.getEnvelope().isRedeliver());

                        // Mô phỏng lỗi transient ở mọi stage.
                        // NACK(requeue=true) sẽ bỏ qua DLX route,
                        // nên dùng reject(requeue=false).
                        consumer.basicReject(
                            delivery.getEnvelope()
                                .getDeliveryTag(), false);
                    },
                    tag -> System.err.println(
                        "Consumer cancelled: " + tag)
                );
            }

            publisher.confirmSelect();

            AtomicBoolean returned = new AtomicBoolean(false);
            publisher.addReturnListener(ret -> {
                returned.set(true);
                System.err.println(
                    "PUBLISH RETURN: " + ret.getReplyText());
            });

            String eventId = "evt-" + UUID.randomUUID();
            AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                    .deliveryMode(2)
                    .messageId(eventId)
                    .contentType("text/plain")
                    .build();

            publisher.basicPublish(
                exchange, "work.0", true, properties,
                eventId.getBytes(StandardCharsets.UTF_8));

            publisher.waitForConfirmsOrDie(10_000);
            if (returned.get()) {
                throw new IllegalStateException(
                    "Initial event was unroutable");
            }

            long deadline = System.nanoTime()
                + TimeUnit.SECONDS.toNanos(45);

            GetResponse terminal = null;
            while (System.nanoTime() < deadline) {
                terminal = publisher.basicGet(
                    queues[7], false);
                if (terminal != null) {
                    break;
                }
                Thread.sleep(200L);
            }

            if (terminal == null) {
                // Giữ tài nguyên lab để người học điều tra.
                throw new IllegalStateException(
                    "No parking event observed; suffix="
                    + suffix);
            }

            String body = new String(
                terminal.getBody(),
                StandardCharsets.UTF_8);

            System.out.println("PARKED event=" + body);
            System.out.println(
                "x-death="
                + terminal.getProps()
                    .getHeaders().get("x-death"));

            publisher.basicAck(
                terminal.getEnvelope()
                    .getDeliveryTag(), false);

            // Chỉ xóa các resources UUID của CHÍNH lab này
            // sau khi terminal đã được ACK thành công.
            for (String queue : queues) {
                publisher.queueDelete(queue);
            }
            publisher.exchangeDelete(exchange);

            System.out.println(
                "PASS: four attempts, three retry tiers, parked");
        }
    }
}
~~~

### 10.3. Tại sao chương trình kiểm tra parking bằng `basicGet`?

Đây là cách thuận tiện để kiểm tra kết quả trong lab mà không cần tạo một parking consumer chạy lâu dài. Parking queue **không có `x-expires`**, nên polling `basicGet` không gây sai phép đo queue TTL.

Trong production, parking thường có consumer/monitor chuyên trách, retention và quy trình replay. Không nên poll một queue với hàng triệu messages qua `basicGet` từng message để làm dashboard.

### 10.4. Tại sao cần hai connections?

Publisher có confirm callback và đọc parking bằng một connection. Consumer handlers dùng channel riêng cho `basicReject`. Trong resource alarms, publishing connection có thể bị broker chặn, trong khi consumer-only connection có thể tiếp tục ACK/NACK và giảm backlog.

Một Java Client Channel **không nên được chia sẻ tùy ý giữa nhiều publishing threads**. Ví dụ dùng một thread publisher và callbacks theo client library để tránh frame interleaving.

### 10.5. Đầu ra dự kiến

~~~text
ATTEMPT stage=work.0 event=evt-... redelivered=false
ATTEMPT stage=work.1 event=evt-... redelivered=false
ATTEMPT stage=work.2 event=evt-... redelivered=false
ATTEMPT stage=work.3 event=evt-... redelivered=false
PARKED event=evt-...
x-death=[..., reason=expired, reason=rejected, ...]
PASS: four attempts, three retry tiers, parked
~~~

Mốc delay thường gần khoảng 1s, sau đó 3s rồi 6s, nhưng **có thể trễ hơn** vì RabbitMQ cleanup, CPU, I/O và consumer dispatch. Không khẳng định rằng callback xuất hiện chính xác tại mốc `1.000 ms`.

### 10.6. Giới hạn và an toàn lab

- Chỉ tạo **một** event nhỏ, không dùng load generator.
- Các messages và queues là durable/persistent để minh họa, nhưng **không** kiểm thử mất node hay DLX transfer guarantees.
- App không có database/outbox/idempotency; vì vậy đây là **lab routing**, không phải hệ thống giao nhận production.
- Một timeout khiến chương trình giữ queue UUID để điều tra; không xóa các queues còn pending.
- Đọc terminal bằng `basicGet` rồi ACK chỉ thể hiện việc kết thúc lab, không chứng minh external business effect.
- Với business event quan trọng, cần transaction state và reconciliation nếu một DLX hop thất bại.
- Có thể dùng script/tool quản trị trong lab để xem effective bindings, nhưng không dùng các lệnh xóa queue trên vhost production.

## 11. Java Client: xử lý thành công ở một stage bất kỳ

Trong lab, mọi callback cố ý reject để message đi hết tuyến. Trong thực tế, bất kỳ work stage nào có thể thành công:

~~~java
long tag = delivery.getEnvelope().getDeliveryTag();

try {
    // Business transaction có inbox/idempotency.
    billingService.applyOnce(
        delivery.getProperties().getMessageId(),
        delivery.getBody());

    // Chỉ ACK sau khi giao dịch đã COMMIT.
    channel.basicAck(tag, false);
} catch (RetryableBusinessException retryable) {
    // Chuyển sang retry tier kế tiếp theo
    // DLX của queue work stage hiện tại.
    channel.basicReject(tag, false);
}
~~~

Đoạn trên là **callback skeleton**: `billingService` và `RetryableBusinessException` cần được định nghĩa. Không bắt mọi exception rồi tự reject mà không suy xét; lỗi permanent cần tuyến parking riêng.

### 11.1. Nếu success ở work.1 thì sao?

Sau khi `work.0` reject, message đi `retry.1`. Sau TTL, message tới `work.1`; consumer commit và ACK. Nó **không tới retry.2**. Total waits chỉ có 1 tier: 5 giây trong cấu hình production minh họa.

### 11.2. Chỉ reject để retry khi source queue có DLX hợp lệ

Nếu queue work chưa có effective DLX, `basicReject(tag,false)` có thể dẫn tới **drop** message. Vì vậy topology phải được provision/validated trước khi consumer nhận traffic. Một unit test chỉ mock handler exception mà không kiểm tra broker bindings có thể bỏ sót lỗi nghiêm trọng này.

## 12. Spring AMQP: khai báo topology nhiều tầng

Spring Boot dùng `spring-boot-starter-amqp` có thể tạo exchange, queues, bindings qua `Declarables`. Ví dụ giữ cùng DAG 8 queues; dùng delay ngắn 1s/3s/6s **chỉ cho lab**.

~~~java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MultiTierRetryTopology {

    @Bean
    Declarables retryTopology() {
        String name = "lab.spring.retry.route";
        DirectExchange route =
            new DirectExchange(name, true, false);

        Queue w0 = QueueBuilder
            .durable("lab.spring.retry.work.0")
            .deadLetterExchange(name)
            .deadLetterRoutingKey("retry.1")
            .build();

        Queue r1 = QueueBuilder
            .durable("lab.spring.retry.retry.1")
            .ttl(1_000)
            .deadLetterExchange(name)
            .deadLetterRoutingKey("work.1")
            .build();

        Queue w1 = QueueBuilder
            .durable("lab.spring.retry.work.1")
            .deadLetterExchange(name)
            .deadLetterRoutingKey("retry.2")
            .build();

        Queue r2 = QueueBuilder
            .durable("lab.spring.retry.retry.2")
            .ttl(3_000)
            .deadLetterExchange(name)
            .deadLetterRoutingKey("work.2")
            .build();

        Queue w2 = QueueBuilder
            .durable("lab.spring.retry.work.2")
            .deadLetterExchange(name)
            .deadLetterRoutingKey("retry.3")
            .build();

        Queue r3 = QueueBuilder
            .durable("lab.spring.retry.retry.3")
            .ttl(6_000)
            .deadLetterExchange(name)
            .deadLetterRoutingKey("work.3")
            .build();

        Queue w3 = QueueBuilder
            .durable("lab.spring.retry.work.3")
            .deadLetterExchange(name)
            .deadLetterRoutingKey("parking")
            .build();

        Queue parking = QueueBuilder
            .durable("lab.spring.retry.parking")
            .build();  // Không deadLetterExchange.

        return new Declarables(
            route, w0, r1, w1, r2, w2, r3, w3, parking,
            BindingBuilder.bind(w0)
                .to(route).with("work.0"),
            BindingBuilder.bind(r1)
                .to(route).with("retry.1"),
            BindingBuilder.bind(w1)
                .to(route).with("work.1"),
            BindingBuilder.bind(r2)
                .to(route).with("retry.2"),
            BindingBuilder.bind(w2)
                .to(route).with("work.2"),
            BindingBuilder.bind(r3)
                .to(route).with("retry.3"),
            BindingBuilder.bind(w3)
                .to(route).with("work.3"),
            BindingBuilder.bind(parking)
                .to(route).with("parking")
        );
    }
}
~~~

### 12.1. Tại sao Spring `QueueBuilder.ttl()` không giống `expires()`?

- `QueueBuilder.ttl(3000)` đặt `x-message-ttl=3000`: message ở retry queue đủ thời gian thì expired rồi dead-letter.
- `QueueBuilder.expires(3000)` đặt `x-expires=3000`: **queue không được sử dụng** có thể bị xóa, **không dead-letter contents**.

Đây là lỗi cấu hình rất dễ khiến retry queue bị xóa cùng các messages còn chờ.

### 12.2. Lưu ý khi khai báo lại resources

`x-message-ttl`, `x-dead-letter-exchange` và routing key là optional queue arguments. Nếu queue đã tồn tại với arguments khác, `queueDeclare`/RabbitAdmin có thể gặp `PRECONDITION_FAILED`. Không xóa queue đang có backlog chỉ để sửa số giây retry; production nên quản lý TTL/DLX bằng **policies** có owner, canary và migration plan.

### 12.3. Tách topology và deployment khỏi business handler

Để thay delay 1s/3s/6s thành 5s/30s/120s, không chỉ sửa Java constant nếu queues đã tồn tại. Cần tính đến effective policies, versioning queue names hoặc migration; sửa x-arguments không tự động thay được queue đang chạy.

## 13. Spring AMQP: consumer manual ACK/reject theo stage

Spring Boot YAML cho lab:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    password: change-in-lab
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: manual
        concurrency: 1
        max-concurrency: 1
        prefetch: 1
~~~

**Không dùng credentials ví dụ trong production**; dùng secrets/TLS và permissions theo vhost.

### 13.1. Listener minh họa

~~~java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

import java.io.IOException;

@Component
public class RetryStageListener {

    private final OrderProcessor processor;

    public RetryStageListener(OrderProcessor processor) {
        this.processor = processor;
    }

    @RabbitListener(
        queues = {
            "lab.spring.retry.work.0",
            "lab.spring.retry.work.1",
            "lab.spring.retry.work.2",
            "lab.spring.retry.work.3"
        },
        ackMode = "MANUAL",
        concurrency = "1"
    )
    public void handle(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties()
            .getDeliveryTag();

        String eventId = message.getMessageProperties()
            .getMessageId();

        try {
            processor.applyOnce(eventId, message.getBody());
            channel.basicAck(tag, false);
        } catch (RetryableException transientFailure) {
            // Đường retry phụ thuộc QUEUE đã nhận:
            // work.0 -> retry.1 ... work.3 -> parking.
            channel.basicReject(tag, false);
        } catch (PermanentException permanentFailure) {
            // Chính sách bảo thủ của DEMO: vẫn đi qua DAG
            // hữu hạn để tới parking, không bị unacked.
            // Production nên parking ngay qua handoff bền.
            System.err.println(
                "PERMANENT eventId=" + eventId
                + " reason=" + permanentFailure.getMessage());
            channel.basicReject(tag, false);
        }
    }

    public interface OrderProcessor {
        void applyOnce(String eventId, byte[] body);
    }

    public static class RetryableException
            extends RuntimeException {
        public RetryableException(String detail) {
            super(detail);
        }
    }

    public static class PermanentException
            extends RuntimeException {
        public PermanentException(String detail) {
            super(detail);
        }
    }
}
~~~

### 13.2. Chú ý về nhánh permanent exception

Code trên dùng **chính sách bảo thủ cho lab**: ngay cả lỗi vĩnh viễn cũng được `basicReject(false)` vào DAG cố định để cuối cùng tới parking. Nó không xử lý lỗi permanent tối ưu, nhưng **settle delivery** rõ ràng và tránh giả vờ rằng một lệnh reject ở `work.0` có thể tự nhảy đến parking. Production nên parking ngay bằng một terminal handoff có kiểm chứng.

Hai hướng triển khai an toàn hơn:

1. **Static DAG đơn giản**: mọi lỗi đều reject qua các tiers đến parking; permanent lỗi cũng đi qua tiers (kém tối ưu nhưng finite, dễ làm lab).
2. **Durable terminal handoff**: consumer ghi parking/outbox state, dispatcher publish vào parking với confirm/return, sau khi handoff bền mới ACK original. Khi có exception không rõ outcome, giữ/đối soát state thay vì drop.

### 13.3. Spring `AUTO` không đồng nghĩa AMQP `autoAck=true`

Spring listener `AcknowledgeMode.AUTO` ACK sau khi listener xử lý thành công theo container semantics. AMQP `autoAck=true` thì broker coi delivery được chấp nhận trước khi handler chứng minh hoàn tất. Ví dụ dùng `MANUAL` để minh họa ACK/reject chính xác sau business action.

Nếu service dispatch async rồi trả về ngay, phải dùng async acknowledgement semantics phù hợp với framework; đừng ACK trước transaction commit.
## 14. Phương án khác: một work queue và các retry buckets

Trong thực tế, một số đội muốn **một work queue** thay vì `work.0`/`work.1`/`work.2`/`work.3`. Khi đó consumer phải dựa trên **attempt state** để chọn tầng chờ tiếp theo.

~~~mermaid
flowchart LR
    P["Publisher"] --> W["orders.work"]
    W --> C["Consumer + Retry policy"]
    C -->|"Lỗi retryable lần 1"| B1["retry.5s"]
    C -->|"Lỗi retryable lần 2"| B2["retry.30s"]
    C -->|"Lỗi retryable lần 3"| B3["retry.120s"]
    B1 -->|"TTL -> DLX"| W
    B2 -->|"TTL -> DLX"| W
    B3 -->|"TTL -> DLX"| W
    C -->|"Success"| A["Commit + ACK"]
    C -->|"Permanent / hết budget"| PK["Parking"]
~~~

### 14.1. Ưu điểm

- Chỉ một queue chứa **work deliveries**: dễ quản lý consumers, prefetch và concurrency.
- Có thể chọn bucket theo exception type, `Retry-After` hoặc remaining deadline.
- Retry budget có thể được thay đổi bởi policy/business logic mà không cần thêm work queues.

### 14.2. Nhược điểm

- `orders.work ↔ retry.*` là **DLX cycle có chủ đích**; phải có **budget** và terminal route được xác minh.
- Consumer **không thể chỉ gọi `basicReject(tag,false)` rồi mong static DLX của work queue chọn các buckets khác nhau**.
- Muốn chọn bucket, application phải **republish** event qua exchange/routing key tương ứng, hoặc ghi một durable retry intent và giao cho dispatcher.
- Republish + consumer ACK không atomic: có loss/duplicate windows.
- Đổi payload/headers hoặc `messageId` không được làm hỏng business event identity.

### 14.3. Bảng lựa chọn

| Yêu cầu | DAG nhiều work stages | Một work queue + retry buckets |
| --- | --- | --- |
| Hữu hạn từ topology | **Có** (nếu bindings đúng) | Không, cần business state |
| Ít queues | Không | **Có**, nếu 1 work + N retries |
| Dynamic delay theo lỗi | Hạn chế | Linh hoạt |
| Đơn giản cho demo | **Có** | Cần thêm dispatcher/outbox |
| Parking ngay permanent error | Cần tuyến khác | Có thể cho coordinator chọn |
| Đổi max attempts runtime | Thường đổi graph | Có thể đổi app policy |
| Rủi ro DLX cycle | Thấp khi graph là DAG | **Cần kiểm soát rõ** |

## 15. Dispatcher chọn retry tier dựa trên business attempts

Một cách an toàn là lưu **trạng thái attempt** trong database, không dùng chỉ header của RabbitMQ.

### 15.1. Schema tham khảo

~~~sql
CREATE TABLE event_processing_state (
    consumer_name      VARCHAR(100) NOT NULL,
    event_id           VARCHAR(100) NOT NULL,
    attempt_count      INTEGER NOT NULL,
    status             VARCHAR(30) NOT NULL,
    next_attempt_at    TIMESTAMP NULL,
    last_error_class   VARCHAR(100) NULL,
    updated_at         TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE retry_outbox (
    id                 VARCHAR(100) PRIMARY KEY,
    event_id           VARCHAR(100) NOT NULL,
    destination        VARCHAR(120) NOT NULL,
    payload_ref        VARCHAR(250) NOT NULL,
    status             VARCHAR(30) NOT NULL,
    created_at         TIMESTAMP NOT NULL
);
~~~

`event_processing_state` là durable source of truth cho budget, `retry_outbox` giữ ý định chuyển tiếp an toàn qua process crash. Trong ứng dụng thật, cần index `status/next_attempt_at`, retention, leases/fencing và payload encryption nếu dữ liệu nhạy cảm.

### 15.2. State machine có upper bound

~~~text
MAX_ATTEMPTS = 4
RETRY_DELAYS = [5s, 30s, 120s]

OnDelivery(eventId):
  BEGIN DB TRANSACTION
    lock state by (consumerName, eventId)
    if already SUCCEEDED/PARKED:
      COMMIT
      ACK duplicate
      return

    if businessDeadlineExpired:
      persist terminal EXPIRED + outbox notification
      COMMIT
      ACK after durable handoff
      return

    increment durable attempt_count under lock
    state = PROCESSING
  COMMIT

  try business operation with idempotency:
    persist SUCCEEDED durably
    ACK
  catch Transient:
    if attempt_count < MAX_ATTEMPTS:
      tier = RETRY_DELAYS[attempt_count - 1]
      durably persist WAITING + nextAttemptAt
      insert retry_outbox(destination=retryBucket(tier))
    else:
      durably persist PARK_PENDING
      insert retry_outbox(destination=parking)
    COMMIT
    ACK original only after durable ownership has moved
  catch Permanent:
    durably create PARK_PENDING + outbox intent
    ACK after durable handoff
~~~

Đây là **pseudocode về trách nhiệm**, không phải toàn bộ atomic algorithm production. Cần thiết kế rõ lúc nào đóng DB transaction, cách nhận lại event nếu crash ở `PROCESSING`, cách cấp lease cho dispatcher và cách đánh dấu intent `CONFIRMED`.

**Một điểm đặc biệt:** Nếu consumer ACK original sau khi DB đã ghi retry intent, nhưng dispatcher mất kết nối RabbitMQ, event **chưa mất** vì durable outbox tiếp tục giữ trách nhiệm chuyển tiếp. Nếu chỉ đưa event vào một `LinkedBlockingQueue` trong RAM rồi ACK thì crash có thể làm mất event.

### 15.3. Chọn bucket bằng hàm rõ ràng

~~~java
import java.time.Duration;

public final class RetrySchedule {
    public static Duration delayAfterFailure(int attempt) {
        switch (attempt) {
            case 1: return Duration.ofSeconds(5);
            case 2: return Duration.ofSeconds(30);
            case 3: return Duration.ofSeconds(120);
            default:
                throw new IllegalArgumentException(
                    "No retry after attempt " + attempt);
        }
    }

    public static String retryRoutingKey(int attempt) {
        switch (attempt) {
            case 1: return "retry.5s";
            case 2: return "retry.30s";
            case 3: return "retry.120s";
            default: return "parking";
        }
    }
}
~~~

Hàm này minh họa **3 retry tiers sau 3 attempts thất bại**. Với attempt=4 thất bại, terminal parking. Nếu API downstream trả `Retry-After=60s`, cần contract rõ: chọn bucket 120s, thêm dynamic scheduler, hay trì hoãn đến thời điểm yêu cầu — không âm thầm chọn 30s rồi vi phạm rate limit.

### 15.4. Mẫu handoff bằng RabbitTemplate với publisher confirms

Một dispatcher có outbox durable có thể publish **một intent** tới retry exchange:

~~~java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

public final class RetryIntentSender {

    private final RabbitTemplate template;

    public RetryIntentSender(RabbitTemplate template) {
        this.template = template;
    }

    public void sendAttempt(
            String eventId,
            String json,
            String destinationKey) throws Exception {

        MessageProperties props = new MessageProperties();
        props.setMessageId(eventId);
        props.setContentType(
            MessageProperties.CONTENT_TYPE_JSON);
        props.setDeliveryMode(
            org.springframework.amqp.core.MessageDeliveryMode.PERSISTENT);

        Message message = new Message(
            json.getBytes(StandardCharsets.UTF_8), props);

        CorrelationData correlation = new CorrelationData(
            UUID.randomUUID().toString());

        template.send(
            "orders.retry.entry", destinationKey,
            message, correlation);

        var confirm = correlation.getFuture()
            .get(5, TimeUnit.SECONDS);

        if (!confirm.isAck()) {
            throw new IllegalStateException(
                "Retry publication NACK: " + confirm.getReason());
        }
        if (correlation.getReturn() != null) {
            throw new IllegalStateException(
                "Retry publication returned / unroutable");
        }
    }
}
~~~

**Giới hạn:** Đây là một **helper minh họa** dựa trên Spring AMQP configured `publisher-confirm-type=correlated`, `publisher-returns=true` và `mandatory=true`. Chưa có DB outbox transaction hay quản lý `UNKNOWN`. Nếu future timeout hoặc method ném exception, **không tự kết luận broker chắc chắn chưa nhận**: giữ intent và retry bằng stable event ID. Với publisher rate cao, không dùng synchronous wait mỗi message trong consumer handler; dispatcher cần bounded asynchronous confirms, correlation, timeouts và backpressure.

`orders.retry.entry` trong mẫu là một exchange ứng dụng phải tạo/bind tới `retry.5s`, `retry.30s`, `retry.120s` và `parking` bằng routing keys tương ứng. **Không** nhầm tên exchange này với DLX của các retry queues (là exchange đưa message trở về work queue).

## 16. Retry queues dạng bucket: topology cần chuẩn bị

Một work queue và ba retry queues có thể được provision:

~~~text
orders.work.exchange -- key work --> orders.work

orders.retry.entry -- key retry.5s   --> orders.retry.5s
orders.retry.entry -- key retry.30s  --> orders.retry.30s
orders.retry.entry -- key retry.120s --> orders.retry.120s
orders.retry.entry -- key parking    --> orders.parking

orders.retry.5s:
  x-message-ttl=5000
  x-dead-letter-exchange=orders.work.exchange
  x-dead-letter-routing-key=work

orders.retry.30s:
  x-message-ttl=30000
  x-dead-letter-exchange=orders.work.exchange
  x-dead-letter-routing-key=work

orders.retry.120s:
  x-message-ttl=120000
  x-dead-letter-exchange=orders.work.exchange
  x-dead-letter-routing-key=work

orders.parking:
  durable, no retry DLX
~~~

Consumer của work queue **không cần NACK non-requeue để chọn bucket**. Nó viết durable retry intent, ACK original sau handoff, và dispatcher publish intent tới `orders.retry.entry`. Retry queue **không có consumers** để message chờ TTL.

### 16.1. Đừng đồng thời cấu hình hai cơ chế quyết định retry

Nếu work queue có static DLX tới `orders.retry.5s` **và** consumer vừa republish tới `orders.retry.30s` rồi NACK non-requeue original, bạn có thể vô tình tạo **hai copies**. Một message nên có **một owner của retry decision** cho mỗi failure:

- **Broker-managed DAG**: consumer reject false, broker DLX stage kế tiếp.
- **Application-managed dispatcher**: consumer ghi retry intent, sau durable handoff ACK original; không đồng thời reject để broker dead-letter.

Hai cách có thể tồn tại trong hệ thống lớn với **các message classes khác nhau**, nhưng phải được định nghĩa rõ, tránh double-dispatch cho cùng event.

## 17. Số lần thử: đừng dựa duy nhất vào `x-death`

RabbitMQ ghi `x-death` trên AMQP 0-9-1 message khi message được dead-letter. Lịch sử được nén theo cặp **queue/reason**.

Với DAG nhiều tầng:

~~~text
work.0 reject => {queue=work.0, reason=rejected}
retry.1 TTL  => {queue=retry.1, reason=expired}
work.1 reject => {queue=work.1, reason=rejected}
retry.2 TTL  => {queue=retry.2, reason=expired}
...
~~~

Nếu có **4 business attempts**, `x-death` có thể chứa tới **7 events** (4 rejected ở các work queues + 3 expired ở retry queues), không phải attempts=7.

### 17.1. Headers cần quan sát

| Field | Ý nghĩa |
| --- | --- |
| `x-death[].queue` | Queue nơi death event xảy ra |
| `x-death[].reason` | `rejected`, `expired`, `maxlen`, `delivery_limit` |
| `x-death[].count` | Số death events cho cùng queue + reason |
| `x-first-death-*` | Lần dead-letter đầu tiên |
| `x-last-death-*` | Lần dead-letter gần nhất |
| `original-expiration` | TTL per-message gốc nếu có, theo metadata phù hợp |
| `redelivered` | Broker đánh dấu delivery lại của message |
| `messageId`/business event ID | Khóa tương quan nghiệp vụ do ứng dụng quản lý |

`x-death` **không** đếm lần consumer process chết trước ACK, `basicNack(requeue=true)` hoặc publication mới do publisher retry. Vì vậy không dùng `x-death[0].count` làm toàn bộ retry budget. Một message đi qua DLX cũng có thể được broker **gỡ property `expiration`** để tránh TTL gốc expire lại ở queue tiếp theo.

### 17.2. `redelivered` không chứng minh attempt nào

Tại `work.1`, delivery đầu của **cùng broker message** đi qua DLX có thể có flag khác với kỳ vọng của application. Nói chung, `redelivered` là metadata delivery/requeue, **không** phải business attempts. Log stage/routing key và event ID của ứng dụng mới là cách đáng tin để xác định attempts.

## 18. Publisher confirms, consumer ACK và DLX không tạo một transaction

Giả sử consumer xử lý event A thất bại và chọn retry bucket 30s:

~~~text
Consumer nhận A
  -> publish A vào retry.30s
  -> publisher confirm ACK
  -> ACK original work delivery
~~~

Có hai cửa sổ quan trọng:

| Cửa sổ | Khả năng | Hệ quả |
| --- | --- | --- |
| Retry đã được broker nhận nhưng confirm thất lạc | Publisher cho là UNKNOWN rồi retry | Có thể có **duplicate retry message** |
| Retry được confirm nhưng original ACK thất lạc | Original redeliver, retry copy cũng có | Có thể **hai consumers xử lý cùng event** |
| Original được ACK trước khi retry bền vững | Process crash giữa hai bước | **Mất event** |
| Retry DLX at-most-once gặp target unavailable | Message có thể bị loại ở hop nội bộ | **Mất event** dù publish đầu đã ACK |

**Kết luận:** Confirm + ACK không phải two-phase commit xuyên hai queues. Với giao dịch nghiệp vụ quan trọng, dùng **transactional outbox + inbox/idempotency** hoặc hệ thống điều phối bền tương đương.

### 18.1. Consumer inbox

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Trong transaction handler, kiểm tra/insert unique key và cập nhật business state. Nếu event được redeliver hoặc retry tạo bản mới cùng event ID, consumer không lặp side effect. Với external payment API, cần idempotency key của downstream và reconciliation vì DB inbox không tự atomically bao gồm side effect ngoài DB.

### 18.2. “Unknown” không phải “NACK”

Nếu một confirm timeout, message **có thể đã được broker nhận**. Không xóa outbox row và cũng không tự chuyển trạng thái SENT; lưu UNKNOWN/RETRYABLE, retry với **cùng business event ID**, attempt ID mới, bounded backoff.

## 19. Độ an toàn của dead-letter transfers

RabbitMQ dead-lettering là republish **nội bộ broker**. Mặc định nguồn classic hoặc quorum với `at-most-once` DLX có thể mất message khi destination exchange/queue unavailable, unroutable hoặc thiếu quorum. Một **DAG retry đúng logic** không tự giải quyết lỗi vận chuyển giữa các hops.

### 19.1. Quorum at-least-once dead-lettering

Quorum queues có lựa chọn `at-least-once` DLX: source giữ dead-letter message và worker nội bộ publish tới target bằng confirms, chỉ loại khỏi source khi được xác nhận. Cần cấu hình phiên bản phù hợp:

- `dead-letter-strategy=at-least-once`.
- `overflow=reject-publish` (thay vì default `drop-head`).
- `dead-letter-exchange` hợp lệ, bindings tới queue đích.
- `stream_queue` feature flag nếu phiên bản yêu cầu.
- Dung lượng source/target và monitoring pending dead letters.

Ví dụ policy phạm vi riêng cho **quorum**:

~~~bash
rabbitmqctl set_policy qq-reliable-dlx \
  '^orders[.]qq[.]' \
  '{"dead-letter-strategy":"at-least-once","overflow":"reject-publish","dead-letter-exchange":"orders.retry.dlx"}' \
  --apply-to quorum_queues \
  --priority 10
~~~

Không áp dụng policy này cho toàn bộ cluster khi chưa đánh giá chính xác exchange/routing key. Đổi strategy hoặc overflow trong khi còn unconfirmed dead letters có thể làm mất dữ liệu đang chờ; cần runbook và canary.

### 19.2. At-least-once có thể duplicate

Nếu source đã publish tới target và target xác nhận nhưng xác nhận thất lạc, source có thể retry. Vì thế **at-least-once** giảm nguy cơ mất message ở hop nhưng **không** biến hệ thống thành exactly-once; target consumer vẫn cần idempotency.

### 19.3. Capacity khi target unavailable

Source quorum at-least-once DLX có thể giữ expired/rejected messages khi target không confirm; disk/memory tăng. Theo dõi pending count, DLX target availability, resource alarms và length/overflow policies; không dùng thay đổi strategy một cách vội vàng để “xả queue”.

## 20. RabbitMQ 4.3+: quorum native delayed retry thay cho nhiều TTL queues

RabbitMQ **4.3** bổ sung **native delayed retry** cho quorum queues: message được return có thể nằm trong delayed state nội bộ thay vì bị đẩy qua nhiều queue TTL/DLX. Đây là một lựa chọn tốt cho nhiều tình huống retry transient.

Một policy ví dụ:

~~~bash
rabbitmqctl set_policy qq-delayed-retry \
  '^orders[.]qq[.]' \
  '{"delayed-retry-type":"all","delayed-retry-min":1000,"delayed-retry-max":30000}' \
  --apply-to quorum_queues \
  --priority 10
~~~

Các giá trị tính theo **milliseconds**. Broker dùng **linear backoff** theo `delivery-count`:

\[
delay = \min(minDelay \times deliveryCount,\ maxDelay)
\]

Với `minDelay=1000ms`, `maxDelay=30000ms`: 1s, 2s, 3s... và cap 30s khi delivery-count tăng.

### 20.1. Cạm bẫy quan trọng của `basic.nack` từ 4.3+

Từ RabbitMQ 4.3:

| Hành động | `x-acquired-count` | `x-delivery-count` |
| --- | :---: | :---: |
| Message được giao / acquired | Tăng | Không nhất thiết |
| AMQP 0-9-1 `basic.nack` | Tăng | **Không tăng** |
| AMQP 0-9-1 `basic.reject` | Tăng | **Tăng** |
| Consumer crash / connection loss | Tăng | **Tăng** |

Từ 4.3, quorum `delivery-limit` dựa trên **delivery-count**, nên `basicNack(requeue=true)` có thể lặp lại mà không làm bộ đếm failure tăng. Delayed retry loại `all` vẫn có thể trì hoãn những returned messages, nhưng **không thể giả định delay sẽ tăng tuyến tính qua mỗi `basic.nack`** nếu `delivery-count` không tăng.

RabbitMQ 4.0+ có default quorum delivery limit **20**. Phiên bản cũ hơn cần đọc đúng tài liệu của phiên bản đang deploy, không copy logic counters 4.3 vào 4.2.

### 20.2. Vì sao native delayed retry không loại bỏ retry budget?

- Permanent invalid payload vẫn cần parking hoặc business rejection.
- Hết deadline nghiệp vụ vẫn phải terminal.
- Publisher retry có thể tạo logical duplicate.
- Consumer side effect cần idempotency.
- Một message returned nhiều lần vẫn gây chi phí, dù không qua DLX.
- Cần cân nhắc quorum queue requirements và resource constraints.

### 20.3. Khi nên chọn multi-tier TTL/DLX?

- Cần tương thích classic queues hoặc RabbitMQ trước 4.3.
- Muốn **delay tiers cố định** độc lập với quorum `delivery-count`.
- Muốn các stage queues tường minh để audit/quan sát.
- Muốn finite DAG được chứng minh bằng topology.

Native quorum retry thường đơn giản, tránh DLX rewrite và một số failure windows; không nên tạo thêm hàng loạt TTL queues khi cơ chế native đã đáp ứng đầy đủ yêu cầu.
## 21. Retry làm thay đổi thứ tự xử lý sự kiện như thế nào?

Giả sử event A rồi B của cùng `orderId` được enqueue vào work queue:

~~~text
A = OrderCreated(orderId=O-10, version=1)
B = OrderPaid(orderId=O-10, version=2)
~~~

A thất bại và vào retry queue chờ 30 giây; B vẫn có thể được consumer xử lý ngay.

~~~mermaid
sequenceDiagram
    participant Q as Work queue
    participant C as Consumer
    participant R as Retry tier 30s
    participant DB as Business DB
    Q-->>C: A(version=1)
    C->>R: A transient failure -> retry
    Q-->>C: B(version=2)
    C->>DB: Nếu không kiểm tra version, B có thể commit trước A
    Note over R: Message TTL 30s
    R->>Q: A quay lại sau delay
    Q-->>C: A(version=1) nhận lại
    C->>DB: Version validation + idempotency
~~~

**Multi-tier retries không giữ global FIFO hoặc commit order.** Một event bị delay có thể bị các events mới vượt qua. Không nên dùng retry queue cho strict per-aggregate ordering mà không có business version gate.

### 21.1. Các phương án khi ordering quan trọng

- **Version guard:** chỉ apply event có `aggregateVersion` hợp lệ; event đến sớm được defer bền vững.
- **Per-key serial worker:** mọi event cùng entity key đi cùng partition/queue, nhưng vẫn cần xử lý tình huống retry.
- **Single Active Consumer + prefetch=1:** giảm cạnh tranh; vẫn không tự giải quyết khi A rời work queue chờ retry và B ở lại.
- **Durable parked predecessor state:** tạm giữ B cho tới khi A thành công hoặc workflow quyết định skip/cancel A.
- **Compensation/business reconciliation:** nếu yêu cầu eventual consistency thay vì strict seriality.

Không dùng priority values để thay business version: priority scheduler không tạo invariant “version 1 phải commit trước version 2”.

## 22. Capacity planning cho các retry tiers

Retry queues có thể trở thành kho chứa message lớn hơn cả work queue. Khi incident kéo dài, mọi event thất bại được đưa vào tầng 5s, rồi 30s, rồi 120s; **số messages đang đợi** có thể tăng mạnh.

### 22.1. Ước lượng backlog

Nếu có `λ=200 events/s` vào retry tier 120 giây và không có consumer (đúng thiết kế delay), số messages trung bình trong điều kiện ổn định có thể xấp xỉ:

\[
N \approx \lambda \times d = 200 \times 120 = 24{,}000
\]

Nếu body trung bình 16 KiB, chỉ riêng payload logic gần:

\[
24{,}000 \times 16\ \text{KiB} = 375\ \text{MiB}
\]

Chưa tính metadata, disk write amplification, quorum replicas, indices, headers, queue overhead và burst. Đây là ước lượng để sizing, **không phải con số dung lượng broker thực tế**.

### 22.2. Chỉ số để chọn TTL và số tiers

| Yếu tố | Câu hỏi |
| --- | --- |
| Downstream recovery time | 503 thường kéo dài 2s hay 10 phút? |
| Rate limit | Có `Retry-After` hoặc request budget không? |
| Payload bytes | Mỗi event 1 KiB hay 10 MiB? |
| Max retry age | Business command còn ý nghĩa sau 15 phút không? |
| Failure rate | 0,1% hay 100% events có thể retry khi outage? |
| Quorum replica count | Tổng disk writes phải nhân theo replica/storage cost nào? |
| DLX throughput | Mỗi hop route có thể đi chậm khi broker quá tải không? |
| Parking retention | Có ai xử lý DLQ sau sự cố không? |
| Duplicate sensitivity | Có idempotency key/inbox không? |

### 22.3. Giảm retry storm

- Giới hạn consumer concurrency và prefetch theo downstream capacity.
- Có circuit breaker tạm ngừng calls khi lỗi hệ thống diện rộng.
- Dispatcher publish attempts theo token bucket và bounded in-flight confirms.
- Sử dụng jitter hoặc chọn buckets được phân tán theo event ID.
- Khi broker `connection.blocked`, tạm dừng dispatcher và giữ attempts trong outbox.
- Không xả mọi retry queue cùng lúc sau khi downstream phục hồi.
- Có giới hạn tổng age và terminal parking nếu event không còn hợp lệ.

### 22.4. Khi retry tiers là hàng đợi chờ nhưng không có consumer

Không thấy consumer trên `retry.30s` là **đúng**, vì message phải chờ TTL rồi chuyển theo DLX. Nhưng không thấy consumer trên `orders.work` hoặc `orders.parking` trong thời gian dài có thể là sự cố vận hành (tùy policy). Monitoring cần phân biệt vai trò queue để tránh cảnh báo sai.

## 23. Quan sát: không chỉ đếm số message trong retry queue

| Metric/tín hiệu | Vai trò |
| --- | --- |
| `retry_enqueued_total{tier}` | Bao nhiêu events vào từng tầng |
| `retry_expired_total{tier}` | Bao nhiêu expired/dead-letter sang tầng tiếp |
| `work_attempts_total{stage,result}` | Xử lý thành công/thất bại theo stage |
| `retry_oldest_age_seconds{tier}` | Event chờ lâu hơn mong đợi |
| `parking_ready` / `parking_oldest_age` | Backlog cần can thiệp |
| `outbox_pending_count` | Intent chưa được broker confirm |
| `outbox_unknown_count` | Publish outcome chưa rõ |
| `publisher_confirm_latency_seconds` | Broker acceptance chậm |
| `consumer_redelivered_total` | Broker giao lại do requeue/crash |
| `inbox_duplicate_total` | Logical events đã xử lý bị gửi lại |
| `dlx_transfer_failures_total` | Đích DLX không khả dụng/routing sai |
| `quorum_dead_letter_pending` | Source vẫn giữ dead letters chưa confirm |
| `broker_memory_used` / `disk_free` | Resource pressure do backlog |

Tên metrics ở bảng này **là gợi ý thiết kế**, không khẳng định RabbitMQ xuất mọi tên như built-in. Có thể kết hợp broker Prometheus plugin/Management API với application OpenTelemetry, logging và metrics.

### 23.1. Structured log nên có gì?

~~~text
service=billing
eventId=evt-123
attemptId=attempt-03
queue=orders.work.2
logicalAttempt=3
retryTier=retry.120s
lastErrorCategory=DOWNSTREAM_503
redelivered=false
xLastDeathReason=expired
decision=RETRY_OR_PARK
~~~

`eventId` tốt cho tracing nhưng **không dùng làm label Prometheus** (cardinality lớn). Không log payment token, credentials hoặc toàn bộ payload chứa dữ liệu cá nhân vào DLQ telemetry.

### 23.2. Cảnh báo nên phân tầng

- Warning khi retry tiers tăng nhưng success rate giảm.
- Critical khi oldest retry age vượt SLA hoặc business deadlines.
- Critical khi parking queue tăng nhanh và không có owner xử lý.
- Alert về outbox UNKNOWN/pending quá lâu.
- Alert về DLX target missing, queue quorum unavailable hoặc publisher blocked.
- Alert khi retry/parking chiếm disk gần `disk_free_limit`.
- Alert khi retry attempt count vượt policy hoặc có hot requeue loop.

## 24. Runbook khi retries đang làm hệ thống quá tải

### Bước 1 — Nhận diện loại lỗi

Có phải HTTP 503/429, database timeout, lỗi schema, hay permanent business violation? Nếu mọi event đều 503, đây có thể là outage chứ không phải nhiều message độc lập bị hỏng.

### Bước 2 — Giảm tốc tại nguồn

Tạm giảm publisher/dispatcher rate, concurrency/prefetch. Không bật requeue=true vô hạn để “đẩy lỗi quay lại queue”. Nếu đã nhận event nghiệp vụ, giữ nó trong durable outbox.

### Bước 3 — Quan sát từng tier

Xem message count/age, ingress/egress, queue TTL, DLX routing, work consumer count và ACK rates. So sánh số events từ work.0 sang retry.1, retry.2, retry.3 và parking.

### Bước 4 — Kiểm tra effective topology

Rà exchange type, bindings, queue arguments, effective policies, vhost và target queue existence. Một typo `retry.3` → `retry.2` có thể tạo đường quay lại, làm số lần thử không còn hữu hạn.

### Bước 5 — Kiểm tra DLX delivery safety

Nếu một retry tier không thoát sau TTL, kiểm tra head-of-line cleanup, DLX target, quorum availability và broker alarms. Không giả định mọi DLX hop thành công chỉ vì đầu vào publisher đã ACK.

### Bước 6 — Tạm dừng retry có kiểm soát

Khi downstream outage dài, có thể pause **outbox dispatcher** hoặc giảm publisher intake. Đối với TTL/DLX đã enqueue sẵn, không thể “tắt thời gian” của mọi message bằng một cờ trong app; cần lập kế hoạch trước để tránh burst khi message đồng loạt expired.

### Bước 7 — Phục hồi

Khi downstream khỏe lại, cho dispatcher resume từng phần, giữ bounded in-flight và circuit breaker half-open. Nếu queues đã có backlog, giới hạn consumer throughput để bảo vệ downstream.

### Bước 8 — Xử lý parking

Phân loại messages permanent/expired/ambiguous, đối soát business state, replay khi có approval; luôn giữ stable event ID và idempotency.

### Bước 9 — Ngăn tái diễn

Đánh giá delay tiers từ SLO/MTTR thực tế, thêm jitter/rate limits, test misrouting, DLX failure và alarm thresholds.

## 25. Lab A: ba tầng chờ, hữu hạn và có kết quả terminal

Thực hiện `MultiTierRetryLab` ở mục 10 trên **broker lab riêng**.

1. Khởi động RabbitMQ local với user/vhost có quyền declare/bind/publish/consume.
2. Truyền `RABBITMQ_USER`, `RABBITMQ_PASSWORD` qua environment.
3. Chạy Java Client program, tạo direct exchange và 8 queues với UUID.
4. Publisher gửi một event persistent và đợi publisher confirm.
5. Quan sát consumer `work.0` reject và message tới `retry.1`.
6. Sau khoảng 1 giây, event tới `work.1`; tiếp tục reject.
7. Sau khoảng 3 giây, event tới `work.2`; tiếp tục reject.
8. Sau khoảng 6 giây, event tới `work.3` rồi parking.
9. Kiểm tra `x-death` trong terminal copy, đối chiếu reasons `rejected`/`expired`.
10. Xác nhận message không quay về work.0.

Bảng kết quả:

| Stage | Chờ lý thuyết | Thời điểm observed | Outcome |
| --- | ---: | --- | --- |
| work.0 | 0 | … | Reject |
| retry.1 | 1s | … | Expire → work.1 |
| work.1 | 0 | … | Reject |
| retry.2 | 3s | … | Expire → work.2 |
| work.2 | 0 | … | Reject |
| retry.3 | 6s | … | Expire → work.3 |
| work.3 | 0 | … | Reject |
| parking | 0 | … | Terminal |

**Đừng đánh giá test bằng mốc thời gian chính xác từng mili giây.** Quan trọng là thứ tự stages, khoảng delay tăng dần và terminal message có thể quan sát.

## 26. Lab B: xử lý thành công ở một trong các work stages

Chỉnh trong môi trường lab để consumer `work.2` giả lập thành công thay vì reject:

~~~java
if ("work.2".equals(stage)) {
    // Lab: giả lập business transaction thành công.
    System.out.println("SUCCESS at " + stage);
    consumer.basicAck(
        delivery.getEnvelope().getDeliveryTag(), false);
    return;
}
consumer.basicReject(
    delivery.getEnvelope().getDeliveryTag(), false);
~~~

Điều cần kiểm chứng:

1. Event đi qua `work.0 → retry.1 → work.1 → retry.2 → work.2`.
2. `work.2` ACK nên **không** xuất hiện `retry.3` hay parking.
3. Tổng thời gian chờ chỉ gồm retry.1 và retry.2.
4. Retry counter/metrics không tăng thêm sau success.
5. Nếu consumer ACK thất lạc, idempotency cần chặn duplicate side effect.

Mã trên là **đoạn thay thế callback trong chương trình lab**, không phải một class độc lập.

## 27. Lab C: chọn bucket bằng attempt state và kiểm thử jitter

Một bài unit-test với `RetrySchedule` ở mục 15:

~~~text
MAX_ATTEMPTS=4

Failure after attempt 1 -> key retry.5s,   delay 5s
Failure after attempt 2 -> key retry.30s,  delay 30s
Failure after attempt 3 -> key retry.120s, delay 120s
Failure after attempt 4 -> key parking,    no further retry
~~~

Các assertions:

- Không có key retry tương ứng attempt 4.
- Unknown publish outcome không đánh dấu intent `SENT`.
- Duplicate event ID không tạo double charge hoặc double inventory decrement.
- Counter attempts được lưu bền và tăng atomically dưới concurrency.
- Business deadline hết trước tầng 120s thì park/expire thay vì retry vô nghĩa.
- Khi áp dụng jitter, mọi delay vẫn thuộc khoảng đã thiết kế, không tạo negative delay.
- Retry queue có TTL cố định không phải scheduler cho per-message jitter chính xác.

Nếu muốn mô phỏng retry storm, dùng workload **có giới hạn số message/bytes/thời gian** trên môi trường disposable, không tạo vòng vô hạn trên RabbitMQ production.

## 28. Lab D: fault injection và độ an toàn của DLX

| Case | Cách thử trên lab | Kỳ vọng |
| --- | --- | --- |
| DLX exchange missing | Đổi DLX của queue lab tới exchange chưa tạo | Detect missing hop, không tuyên bố đã park |
| DLX binding sai | Route `retry.2` sang key không có queue | Alert, kiểm tra resource/data loss |
| Retry queue có consumer | Thêm một consumer trái thiết kế | Message có thể bị lấy **trước TTL**, làm hỏng delay |
| Queue TTL nhầm message TTL | Dùng `x-expires` thay `x-message-ttl` trên disposable queue | Queue có thể bị xóa và contents **không DLX** |
| Consumer crash trước ACK | Đóng channel sau DB commit giả lập | Redelivery, yêu cầu inbox |
| Publisher confirm timeout | Mô phỏng UNKNOWN trong dispatcher | Outbox retry stable event ID |
| DLQ không terminal | Bind parking key quay về work.0 | Graph audit phát hiện vòng |
| Quorum target unavailable | Tạo cluster lab có quorum bị mất majority | DLX at-least-once giữ pending và cảnh báo |
| Memory/disk alarm | Thử trong lab riêng hoặc mô phỏng state | Backpressure, bounded dispatcher |
| Per-message TTL hỗn hợp | A TTL dài đứng trước B TTL ngắn | Cleanup B có thể trễ |

Chỉ thực hiện trên resources **do lab tạo**. Nếu muốn thử target quorum majority failure, cần cluster disposable riêng, không ảnh hưởng cluster dùng chung.

## 29. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Message về work liên tục không có delay | `basicNack(requeue=true)` | Reject false tới DLX hoặc native delay |
| Retry luôn chờ 5s, không tăng lên 30s | Một work queue có DLX cố định về retry.5s | Stage queues hoặc dispatcher attempt state |
| Retry sau 5s nhưng thực tế 20s | TTL cleanup chậm, queue backlog, broker I/O | Kiểm tra head-of-line và disk/alarm |
| Message vào retry.30s rồi không quay lại | Thiếu DLX binding/target, no quorum | Topology, logs, pending DLX |
| Queue retry bị xóa cùng messages | Đặt `x-expires` thay `x-message-ttl` | Sửa thiết kế, đánh giá mất dữ liệu |
| DLQ không có message sau nhiều retries | Vòng work↔retry không có terminal | Thêm budget/parking |
| `x-death.count` không bằng attempts | Đếm theo queue+reason, cả TTL/rejected | Dùng durable attempt state |
| Retry lần 4 vẫn đi tier đầu | Counter RAM reset sau restart | DB state/outbox |
| Message redelivered=false nhưng đã xử lý rồi | Publisher republish logical duplicate | Inbox theo event ID |
| Quorum 4.3 NACK không làm tăng delivery limit | `basic.nack` không tăng delivery-count | Version-aware policy/app budget |
| Parking bị ngập sau outage | Permanent errors hoặc quá nhiều retries | Rate-limit, classify, ownership |
| Work B commit trước A đang retry | Retry thay đổi business order | Version guard/partition |
| Publisher ACK nhưng event vẫn mất | Expiration/DLX data-loss window | At-least-once DLX phù hợp, reconciliation |
| ACK lỗi unknown delivery tag | Double-ACK hoặc tag từ channel khác | Ack đúng channel/tag |
| Spring queue declaration bị `PRECONDITION_FAILED` | x-arguments khác queue hiện có | Policies/migration, không xóa backlog |
| Retry sau unblock gây traffic spike | Resume không throttle, expiry tiers đồng loạt | Jitter/buckets/tokens |
| Disk free giảm nhanh | DLQ và multi-tier retries giữ backlog | Capacity/retention/alarms |
| Retry message priority cao không tới ngay | Đã prefetch những messages khác | Giảm prefetch, tách queues khi cần |

### 29.1. Chẩn đoán theo một event ID

1. Tìm publisher attempts và publisher confirms của `eventId`.
2. Xác định work stage đầu và thời điểm enqueue.
3. Đọc `x-death` ở DLQ nếu có, phân biệt `rejected` với `expired`.
4. Đối chiếu queue TTLs và DLX routing keys thực tế.
5. Kiểm tra consumer log, business attempt count và DB inbox.
6. Xem errors class/transient/permanent/UNKNOWN.
7. Xem outbox pending/unknown; đảm bảo không có event copy chưa xử lý.
8. Reconcile/park/replay theo policy thay vì publish tay cùng payload không có event ID.

## 30. Các hiểu nhầm cần tránh

| Nhận định | Vì sao sai? |
| --- | --- |
| “NACK true giúp retry sau 5s.” | Requeue không có delay mặc định |
| “Một DLX cố định sẽ tự tăng delay theo retryCount.” | DLX là queue configuration, không đọc business counter |
| “x-expires=30000 cho message retry sau 30s.” | Xóa queue unused, không dead-letter contents |
| “Expiration chính xác vào 30.000 ms.” | Cleanup/DLX/consumer dispatch có độ trễ |
| “Dùng một queue và per-message expiration tùy ý luôn chính xác hơn.” | Head-of-line blocking có thể làm TTL ngắn chậm |
| “Retry 5s/30s/120s là exponential.” | Đó là lịch tăng dần tùy chỉnh |
| “Chỉ cần x-death để có max attempts chính xác.” | Death entries nén theo queue/reason và không đếm mọi failure |
| “Publisher confirm ACK bảo đảm end-to-end processed.” | Chỉ xác nhận broker publication |
| “DLX luôn at-least-once.” | Mặc định at-most-once; quorum có cấu hình bổ sung |
| “At-least-once DLX ngăn duplicate.” | Có thể retry nội bộ, duplicate ở target |
| “Quorum delivery-limit sẽ chặn mọi basic.nack từ 4.3.” | basic.nack không tăng delivery-count ở 4.3+ |
| “Backoff đủ để sửa payload invalid.” | Permanent errors cần terminal |
| “Một queue SAC bảo đảm thứ tự qua các retry tiers.” | Message A rời work queue, B có thể đi trước |
| “Có parking queue là có chủ sở hữu xử lý lỗi.” | Cần alert, SLA, retention và runbook |
| “Đổi policy TTL lập tức dời toàn bộ messages.” | Có retroactive cleanup/queue head semantics |
| “Republish rồi ACK là atomic.” | Có loss/duplicate windows |
| “Một retry tier bị đầy cứ nâng memory watermark.” | Cần sizing, throttling, retention và root cause |

## 31. Câu hỏi tự kiểm tra

1. Vì sao `basicNack(requeue=true)` có thể tạo hot loop?
2. Bốn loại kết quả xử lý nào nên được phân biệt?
3. Tại sao multi-tier retries cần terminal parking?
4. Trong DAG có ba retry tiers, bạn cần bao nhiêu work stages để có bốn lần xử lý?
5. `x-message-ttl` khác `x-expires` thế nào?
6. TTL trong retry queue có phải một deadline chính xác tuyệt đối không?
7. Per-message TTL hỗn hợp có rủi ro head-of-line nào?
8. Linear backoff khác exponential backoff ra sao?
9. Jitter giải quyết retry storm như thế nào?
10. Vì sao 5s/30s/120s không phải exponential chuẩn?
11. Khi nào một 503 nên đi retry, khi nào 422 nên parking?
12. HTTP 429 `Retry-After` ảnh hưởng cách chọn tier thế nào?
13. Vì sao một work queue có static DLX không tự chọn tier theo attempt?
14. Ưu điểm lớn nhất của DAG nhiều work stages là gì?
15. Một work queue + retry buckets cần trách nhiệm gì ở application?
16. Vì sao không republish retry và đồng thời NACK original để đi DLX?
17. `x-death.count` có phải là business attempt count không?
18. Vì sao consumer crash có thể tạo redelivery ngoài DAG?
19. Publisher confirm ACK bị thất lạc gây duplicate như thế nào?
20. Retry publish confirm rồi ACK original có atomic không?
21. Quorum at-least-once DLX yêu cầu những điều kiện chính nào?
22. Vì sao at-least-once DLX có thể làm source queue giữ message lâu?
23. RabbitMQ 4.3+ native delayed retry dùng linear hay exponential backoff?
24. `basic.nack` thay đổi `delivery-count` thế nào từ 4.3?
25. Default quorum delivery limit từ 4.0 là bao nhiêu?
26. Vì sao retry có thể làm event B commit trước A?
27. Những metrics nào cần cảnh báo DLQ/parking quá tuổi?
28. Điều gì xảy ra khi retry queue không có consumer?
29. Tại sao cần durable outbox nếu consumer ACK original trước retry publish?
30. Tại sao stable event ID và inbox vẫn cần dù DAG không cycle?
31. Nếu production outage kéo dài hơn tổng retry delays thì nên làm gì?
32. Làm thế nào kiểm thử một retry flow **không mất message** dưới failure windows?

## 32. Checklist trước production

- [ ] Phân loại retryable/permanent/UNKNOWN errors rõ ràng.
- [ ] Có stable business `eventId` và idempotency key với side effect bên ngoài.
- [ ] Có `MAX_ATTEMPTS`, `MAX_TOTAL_RETRY_AGE` và điểm terminal.
- [ ] Có lịch delay theo SLO/MTTR (linear/exponential/custom), không chọn tùy tiện.
- [ ] Có backoff cap và jitter/rate control phù hợp.
- [ ] Đã quyết định **DAG stages** hay **dispatcher chọn retry bucket**, không trộn gây double-dispatch.
- [ ] Retry queues dùng `x-message-ttl`, không dùng `x-expires`.
- [ ] Retry queues không có consumers thông thường phá delay.
- [ ] Có effective DLX exchange, routing keys, bindings và policy audit.
- [ ] Không có self-loop/back-edge vô ý; parking không tự DLX về work.
- [ ] Có publisher confirms/mandatory returns cho application republish.
- [ ] Có durable outbox/intents cho handoff quan trọng.
- [ ] Consumer ACK sau transaction/handoff; không ACK chỉ vì đưa task vào queue RAM.
- [ ] Có inbox/unique key/transactional state chống logical duplicates.
- [ ] Không dùng `x-death[0].count` thay durable business attempt state.
- [ ] Đã tính retry queue bytes theo peak failure rates và TTL.
- [ ] DLQ retention, alerting, SLO/owner và replay procedure được xác định.
- [ ] Có monitoring retry attempts, TTL expired hops, parking age, outbox UNKNOWN.
- [ ] Cảnh báo broker memory/disk alarms và quorum transfer pending.
- [ ] Đã xác minh RabbitMQ version/queue type và dead-letter guarantees.
- [ ] Với quorum 4.3+, không phụ thuộc `basic.nack` tăng delivery-count.
- [ ] Nếu dùng at-least-once DLX, cấu hình đúng `overflow=reject-publish` và destination.
- [ ] Khi thay x-arguments/policies, có canary, migration plan và rollback.
- [ ] Có version check/per-key ordering nếu nghiệp vụ yêu cầu.
- [ ] Có circuit breaker, bounded inflight và throttle lúc downstream outage.
- [ ] Đã chạy lab finite 3 tiers, success ở tier giữa và missing binding.
- [ ] Đã kiểm thử consumer crash, lost ACK, publisher confirm timeout và duplicate handling.
- [ ] Không chạy fault injection/flood tests trên broker production.
- [ ] Credentials qua secrets, vhost permissions tối thiểu, TLS nếu phù hợp.
- [ ] Không log nội dung thanh toán nhạy cảm/PII trong DLQ hoặc metrics.

## 33. Tổng kết

**Nhiều tầng retry queue** cho phép tăng thời gian chờ giữa các lần xử lý và giảm áp lực khi downstream lỗi tạm thời. Trong RabbitMQ, pattern thường dùng là **consumer reject không requeue → DLX → retry queue có message TTL → DLX về work stage tiếp theo**.

Để thiết kế đúng, hãy nhớ:

1. **Backoff** giúp tránh hot loop; số attempts và tổng retry age vẫn phải có giới hạn.
2. **Multi-tier DAG** làm đường đi hữu hạn, nhưng không loại bỏ redelivery do connection crash hoặc duplicates do publisher retry.
3. **Một work queue + retry buckets** linh hoạt hơn, nhưng cần durable attempt state và dispatcher; static DLX không tự chọn tier theo custom counter.
4. **Message TTL** là cơ chế giữ message trong retry queue; **queue TTL** không dùng làm delayed retry.
5. TTL/DLX có **cleanup/routing delay** và các failure windows; không coi đây là real-time scheduler hay giao dịch chuyển message nguyên tử.
6. **Publisher confirms, manual ACK, outbox/inbox/idempotency** bảo vệ tính đúng đắn khi retries hoặc lost acknowledgements.
7. **Quorum queue 4.3+** có native delayed retry tuyến tính, còn `basic.nack` không tăng delivery-count; chọn cơ chế theo phiên bản và yêu cầu.
8. **Parking-lot/DLQ là điểm kết thúc có trách nhiệm**, phải có alert, retention, người xử lý và quy trình replay.

Một retry workflow tốt không phải workflow thử lại nhiều nhất, mà là workflow **thử lại vừa đủ, không khuếch đại sự cố, và đưa mọi event đến trạng thái thành công hoặc kết thúc có thể điều tra**.

### Tài liệu tham khảo chính thức

- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl)
- [RabbitMQ — Quorum Queues and Native Delayed Retry](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Publishers and Publishing](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Flow Control](https://www.rabbitmq.com/docs/flow-control)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Spring AMQP — Configuring the Broker / Declarables](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [Spring AMQP — Message Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring AMQP — RabbitTemplate, Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html)



